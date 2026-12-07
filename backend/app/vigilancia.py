"""Vigilância de requisições (claude-2 — 07/12/2026).

Conta, por IP, as requisições à API numa janela deslizante e reage ao abuso:

- ENXURRADA: mais de VIGILANCIA_POR_SEGUNDO em 1 s ou VIGILANCIA_POR_MINUTO em 60 s vindas do mesmo IP;
- VARREDURA: mais de VIGILANCIA_VARREDURA respostas 401/403/404 em 60 s para o mesmo IP (procura de rotas, de ids
  ou de senhas);
- volume GLOBAL acima de VIGILANCIA_GLOBAL_POR_SEGUNDO (vários IPs juntos, sinal de ataque distribuído): só alerta.

O IP abusivo fica bloqueado (429 com Retry-After) por VIGILANCIA_BLOQUEIO_MIN; o bloqueio é gravado em
`seg_bloqueios_ip`, abre um incidente de segurança e avisa os administradores (no sistema e por e-mail, quando há SMTP).
Os workers leem os bloqueios do banco a cada SINCRONIA_S segundos, então um bloqueio (ou a liberação manual na tela)
vale para todos. O que já está bloqueado não grava uma linha por requisição: só soma em `recusadas`.

Limite honesto: isto protege a aplicação de um cliente abusivo ou de uma varredura. Um ataque volumétrico de verdade
(milhões de requisições por segundo, DDoS) precisa ser barrado antes de chegar ao servidor, num proxy de borda com
proteção contra DDoS (Cloudflare, WAF); a vigilância continua avisando que ele está acontecendo.
"""
import ipaddress
import logging
import threading
import time
from collections import deque
from datetime import datetime, timedelta

from sqlalchemy import select

from app.config import settings

log = logging.getLogger(__name__)
SINCRONIA_S = 15
MAX_IPS = 50000  # teto de IPs acompanhados em memória (spray de IPs não esgota a memória)
IGNORAR = ("/api/health",)


class Vigia:
    def __init__(self):
        self.trava = threading.Lock()
        self.janelas: dict[str, deque] = {}
        self.negadas: dict[str, deque] = {}
        self.bloqueados: dict[str, float] = {}  # ip -> instante (time.time) em que termina
        self.recusadas: dict[str, int] = {}
        self.segundo_atual, self.no_segundo = 0, 0
        self.ultimo_alerta_global = 0.0
        self.ultima_sincronia = 0.0
        self.ultima_limpeza = time.time()

    def limpar(self) -> None:
        with self.trava:
            self.janelas.clear(), self.negadas.clear(), self.bloqueados.clear(), self.recusadas.clear()
            self.no_segundo = 0
            self.ultima_sincronia = 0.0

    # ---- consulta rápida (sem banco) -------------------------------------------------------------------------------

    def bloqueado(self, ip: str, agora: float) -> float | None:
        fim = self.bloqueados.get(ip)
        if fim is None:
            return None
        if fim <= agora:
            self.bloqueados.pop(ip, None)
            return None
        self.recusadas[ip] = self.recusadas.get(ip, 0) + 1
        return fim

    def registrar(self, ip: str, agora: float) -> str | None:
        """Conta a requisição; devolve o motivo se o IP passou do limite."""
        with self.trava:
            seg = int(agora)
            if seg != self.segundo_atual:
                self.segundo_atual, self.no_segundo = seg, 0
            self.no_segundo += 1
            if len(self.janelas) >= MAX_IPS and ip not in self.janelas:
                self._limpar_velhos(agora)
                if len(self.janelas) >= MAX_IPS:
                    return None
            j = self.janelas.setdefault(ip, deque())
            j.append(agora)
            while j and j[0] < agora - 60:
                j.popleft()
            ultimo_segundo = sum(1 for t in reversed(j) if t >= agora - 1)
            if ultimo_segundo > settings.vigilancia_por_segundo:
                return "ENXURRADA"
            if len(j) > settings.vigilancia_por_minuto:
                return "ENXURRADA"
        return None

    def negada(self, ip: str, agora: float) -> bool:
        """Conta 401/403/404; True quando passou do limite de varredura."""
        with self.trava:
            j = self.negadas.setdefault(ip, deque())
            j.append(agora)
            while j and j[0] < agora - 60:
                j.popleft()
            return len(j) > settings.vigilancia_varredura

    def global_alto(self, agora: float) -> bool:
        if self.no_segundo > settings.vigilancia_global_por_segundo and agora - self.ultimo_alerta_global > 600:
            self.ultimo_alerta_global = agora
            return True
        return False

    def _limpar_velhos(self, agora: float) -> None:
        for d in (self.janelas, self.negadas):
            for ip in [ip for ip, j in d.items() if not j or j[-1] < agora - 60]:
                d.pop(ip, None)
        self.ultima_limpeza = agora


VIGIA = Vigia()


def liberado(ip: str | None) -> bool:
    """IPs que nunca são bloqueados (VIGILANCIA_IPS_LIBERADOS: IPs ou redes)."""
    if not ip:
        return True
    try:
        endereco = ipaddress.ip_address(ip)
    except ValueError:
        return False
    for item in settings.vigilancia_ips_liberados:
        try:
            if endereco in ipaddress.ip_network(item, strict=False):
                return True
        except ValueError:
            continue
    return False


# ---- banco: bloqueio, incidente, avisos e sincronia entre workers ----------------------------------------------------

def _admins(db) -> list[int]:
    from app.modules.core.models import Usuario
    return list(db.scalars(select(Usuario.id).where(Usuario.admin.is_(True), Usuario.ativo.is_(True))))


def alertar_admins(db, titulo: str, mensagem: str, chave: str, link: str = "/seguranca/vigilancia",
                   severidade: str = "CRITICA") -> None:
    from app.modules.workflow.notificacoes import notificar
    for uid in _admins(db):
        try:
            notificar(db, uid, "SEGURANCA", titulo, mensagem, link=link, chave=chave, severidade=severidade)
        except Exception:  # noqa: BLE001 — o aviso nunca derruba a requisição
            log.exception("Falha ao avisar o administrador %s", uid)


def abrir_incidente(db, titulo: str, ativos: str, chave: str, severidade: str = "ALTA",
                    contencao: str | None = None) -> str | None:
    from app.modules.core.models import Coligada
    from app.modules.seguranca.governanca import novo_id_incidente
    from app.modules.seguranca.identidades_models import IncidenteSeguranca
    existente = db.scalar(select(IncidenteSeguranca.id_incidente).where(IncidenteSeguranca.chave_deteccao == chave[:80]))
    if existente:
        return existente
    coligada_id = db.scalar(select(Coligada.id).order_by(Coligada.id))
    responsavel = next(iter(_admins(db)), None)
    if coligada_id is None or responsavel is None:
        return None
    inc = IncidenteSeguranca(coligada_id=coligada_id, id_incidente=novo_id_incidente(db, coligada_id), titulo=titulo[:150],
                             origem_deteccao="AUTOMATICO", severidade=severidade, data_descoberta=datetime.now(),
                             ativos_afetados=ativos, responsavel_investigacao_id=responsavel, chave_deteccao=chave[:80],
                             medidas_contencao=contencao)
    db.add(inc)
    db.flush()
    return inc.id_incidente


def registrar_bloqueio(ip: str, motivo: str, detalhe: str, minutos: int | None = None,
                       criado_por_id: int | None = None) -> None:
    from app.database import SessionLocal
    from app.modules.seguranca.models import BloqueioIP
    minutos = minutos or settings.vigilancia_bloqueio_min
    inicio = datetime.now()
    fim = inicio + timedelta(minutes=minutos)
    VIGIA.bloqueados[ip] = time.time() + minutos * 60
    try:
        with SessionLocal() as db:
            ativo = db.scalar(select(BloqueioIP).where(BloqueioIP.ip == ip, BloqueioIP.fim > inicio,
                                                       BloqueioIP.liberado_em.is_(None)))
            if ativo:  # outro worker já bloqueou: só estende
                ativo.fim = max(ativo.fim, fim)
                db.commit()
                return
            nomes = {"ENXURRADA": "enxurrada de requisições", "VARREDURA": "varredura (muitos acessos negados)",
                     "MANUAL": "bloqueio manual"}
            chave = f"VIG:{motivo}:{ip}:{inicio:%Y%m%d%H}"
            incidente = None if motivo == "MANUAL" else abrir_incidente(
                db, f"Possível ataque: {nomes[motivo]} vinda de {ip}", f"API do ERP; origem {ip}", chave,
                contencao=f"IP bloqueado automaticamente por {minutos} min ({detalhe})")
            db.add(BloqueioIP(ip=ip, motivo=motivo, detalhe=detalhe, inicio=inicio, fim=fim, criado_por_id=criado_por_id,
                              incidente_id=incidente))
            if motivo != "MANUAL":
                alertar_admins(db, f"Possível ataque: {nomes[motivo]} de {ip}",
                               f"{detalhe}. O IP ficou bloqueado por {minutos} min"
                               f"{f' (incidente {incidente})' if incidente else ''}. Veja em Segurança → Vigilância e logs.",
                               chave)
            db.commit()
    except Exception:  # noqa: BLE001 — o bloqueio em memória já vale; o registro tenta de novo na próxima vez
        log.exception("Falha ao registrar o bloqueio do IP %s", ip)


def alerta_global(total: int) -> None:
    from app.database import SessionLocal
    try:
        with SessionLocal() as db:
            chave = f"VIG:GLOBAL:{datetime.now():%Y%m%d%H}"
            incidente = abrir_incidente(db, "Possível ataque distribuído: volume anormal de requisições",
                                        "API do ERP (vários IPs)", chave, severidade="CRITICA",
                                        contencao="Avaliar bloqueio na borda (Cloudflare/WAF)")
            alertar_admins(db, "Possível ataque distribuído: volume anormal de requisições",
                           f"{total} requisições em 1 segundo num único servidor (limite {settings.vigilancia_global_por_segundo}). "
                           f"Incidente {incidente or '—'}. Um ataque desse tipo precisa ser barrado na borda (Cloudflare/WAF).",
                           chave)
            db.commit()
    except Exception:  # noqa: BLE001
        log.exception("Falha ao registrar o alerta de volume global")


def sincronizar(forcar: bool = False) -> None:
    """Traz do banco os bloqueios ativos (de outros workers ou manuais) e tira os liberados; grava as recusas."""
    agora = time.time()
    if not forcar and agora - VIGIA.ultima_sincronia < SINCRONIA_S:
        return
    VIGIA.ultima_sincronia = agora
    from app.database import SessionLocal
    from app.modules.seguranca.models import BloqueioIP
    try:
        with SessionLocal() as db:
            momento = datetime.now()
            ativos = {b.ip: b for b in db.scalars(select(BloqueioIP).where(BloqueioIP.fim > momento,
                                                                          BloqueioIP.liberado_em.is_(None)))}
            with VIGIA.trava:
                for ip in [ip for ip in VIGIA.bloqueados if ip not in ativos]:
                    VIGIA.bloqueados.pop(ip, None)  # liberado na tela ou vencido
                for ip, b in ativos.items():
                    VIGIA.bloqueados[ip] = agora + (b.fim - momento).total_seconds()
                recusadas, VIGIA.recusadas = VIGIA.recusadas, {}
            for ip, n in recusadas.items():
                if ip in ativos:
                    ativos[ip].recusadas = (ativos[ip].recusadas or 0) + n
            if recusadas:
                db.commit()
            if agora - VIGIA.ultima_limpeza > 120:
                with VIGIA.trava:
                    VIGIA._limpar_velhos(agora)
    except Exception:  # noqa: BLE001
        log.exception("Falha ao sincronizar os bloqueios")
