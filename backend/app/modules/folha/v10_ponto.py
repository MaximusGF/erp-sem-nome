"""V10 pacote D2 — ponto: apuração automática após a importação do AFD, espelho do colaborador, cadastro de
registradores (REP) e canal de marcação com adaptador SIMULADO.

Princípios (Portaria MTP 671/2021): a marcação original nunca é alterada; a hora legal vem do registrador, nunca do
navegador; sem ACK do registrador não há sucesso nem comprovante; em timeout consulta-se o provedor antes de repetir.
O adaptador real (REP-P/REP-C homologado) depende de contratação externa: aqui só a interface e a implementação
simulada, selecionada pelo `endpoint` do registrador (`simulado://ok`, `simulado://recusa`, `simulado://timeout`,
`simulado://timeout-efetivada`, `simulado://offline`, `simulado://degradado`).
"""
from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Protocol

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped
from app.modules.folha.models import Funcionario, IdentidadeFuncionario
from app.modules.folha.rh_comum import folha_fechada
from app.modules.folha.rh_models import ApuracaoPonto, EscalaFuncionario
from app.modules.importacao.extra_models import MarcacaoPonto

MODALIDADES = ("REP-C", "REP-P", "REP-A", "SIMULADO")
TOLERANCIA_HORA = timedelta(minutes=5)
# ocorrências que o colaborador precisa saber (as demais, como hora extra autorizada, não geram aviso)
TIPOS_AVISO = ("FALTA", "MARCACAO_IMPAR", "ATRASO", "INTERJORNADA", "HE_ACIMA_LIMITE", "INTERVALO_SUPRIMIDO")


class RegistradorPonto(Timestamped, Base):
    """REP autorizado a enviar marcações de uma filial (cadastro de registradores)."""
    __tablename__ = "rh_registradores_ponto"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    modalidade: Mapped[str] = mapped_column(String(10))
    identificador: Mapped[str] = mapped_column(String(17), unique=True)  # nº de fabricação / registro no INPI
    endpoint: Mapped[str | None] = mapped_column(String(200))
    ativo: Mapped[bool] = mapped_column(default=True)


class AvisoPonto(Timestamped, Base):
    """Aviso de divergência já enviado ao colaborador (um por funcionário + dia + tipo: a rotina é idempotente)."""
    __tablename__ = "rh_avisos_ponto"
    __table_args__ = (UniqueConstraint("funcionario_id", "data", "tipo"),)

    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    apuracao_id: Mapped[int | None] = mapped_column(ForeignKey("rh_apuracoes_ponto.id", ondelete="SET NULL"))
    data: Mapped[date]
    tipo: Mapped[str] = mapped_column(String(20))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class TentativaPonto(Timestamped, Base):
    """Tentativa de marcação pelo canal online: chave idempotente por usuário e estado conforme o ACK do REP."""
    __tablename__ = "rh_ponto_tentativas"
    __table_args__ = (UniqueConstraint("usuario_id", "chave"),)

    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    registrador_id: Mapped[int] = mapped_column(ForeignKey("rh_registradores_ponto.id"))
    chave: Mapped[str] = mapped_column(String(64))
    estado: Mapped[str] = mapped_column(String(15), default="PENDENTE")
    # PENDENTE | CONFIRMADA | INDETERMINADA (sem ACK) | RECUSADA | NAO_EFETIVADA
    nsr: Mapped[str | None] = mapped_column(String(9))
    hora_rep: Mapped[datetime | None]
    comprovante_ref: Mapped[str | None] = mapped_column(String(120))
    mensagem: Mapped[str | None] = mapped_column(Text)


class PendenciaPonto(Timestamped, Base):
    """Marcação recebida que não entrou na base do ponto: estabelecimento diferente ou hora divergente."""
    __tablename__ = "rh_ponto_pendencias"

    rep: Mapped[str] = mapped_column(String(17), index=True)
    nsr: Mapped[str | None] = mapped_column(String(9))
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    data_hora: Mapped[datetime]
    motivo: Mapped[str] = mapped_column(String(25))  # ESTABELECIMENTO_DIFERENTE | HORA_DIVERGENTE
    comprovante_ref: Mapped[str | None] = mapped_column(String(120))
    estado: Mapped[str] = mapped_column(String(10), default="ABERTA")  # ABERTA | DESCARTADA | ACEITA
    decidido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


# ---- adaptador do registrador ------------------------------------------------------------------------

@dataclass
class RespostaRep:
    nsr: str
    hora: datetime
    comprovante: str


class AdaptadorRep(Protocol):
    def saude(self, reg: RegistradorPonto) -> str: ...      # ONLINE | DEGRADED | OFFLINE
    def marcar(self, reg: RegistradorPonto, chave: str, funcionario: Funcionario) -> RespostaRep: ...  # TimeoutError
    def consultar(self, reg: RegistradorPonto, chave: str) -> RespostaRep | None: ...


class RecusaRep(Exception):
    pass


class AdaptadorSimulado:
    """Registrador de homologação: nada sai do ERP. O comportamento vem do endpoint do cadastro."""
    _efetivadas: dict[tuple[str, str], RespostaRep] = {}
    _seq = 0

    def _modo(self, reg: RegistradorPonto) -> str:
        return (reg.endpoint or "simulado://ok").replace("simulado://", "")

    def saude(self, reg):
        m = self._modo(reg)
        return "OFFLINE" if m == "offline" else "DEGRADED" if m == "degradado" else "ONLINE"

    def marcar(self, reg, chave, funcionario):
        m = self._modo(reg)
        if m == "recusa":
            raise RecusaRep("Registrador recusou a marcação (simulado)")
        if m == "timeout":
            raise TimeoutError("sem resposta do registrador (simulado)")
        AdaptadorSimulado._seq += 1
        n = AdaptadorSimulado._seq
        resp = RespostaRep(nsr=f"{n:09d}"[-9:], hora=datetime.now().replace(microsecond=0),
                           comprovante=f"SIM-{reg.identificador}-{n:09d}")
        AdaptadorSimulado._efetivadas[(reg.identificador, chave)] = resp
        if m == "timeout-efetivada":
            raise TimeoutError("resposta perdida após gravar (simulado)")
        return resp

    def consultar(self, reg, chave):
        return AdaptadorSimulado._efetivadas.get((reg.identificador, chave))


def adaptador(reg: RegistradorPonto) -> AdaptadorRep:
    if reg.modalidade == "SIMULADO" or (reg.endpoint or "").startswith("simulado://"):
        return AdaptadorSimulado()
    raise RegraNegocio("Conector do registrador ainda não contratado: use um registrador SIMULADO para homologar")


# ---- cadastro ----------------------------------------------------------------------------------------

def salvar_registrador(db: Session, dados: dict, reg: RegistradorPonto | None = None) -> RegistradorPonto:
    if dados["modalidade"] not in MODALIDADES:
        raise RegraNegocio(f"Modalidade deve ser uma de: {', '.join(MODALIDADES)}")
    ident = (dados.get("identificador") or "").strip()
    if not ident and dados["modalidade"] == "SIMULADO":  # claude-2 — piloto: o RH não precisa inventar um número
        n = 1
        while db.scalar(select(RegistradorPonto.id).where(RegistradorPonto.identificador == f"PILOTO-{dados['filial_id']}-{n}")):
            n += 1
        ident = f"PILOTO-{dados['filial_id']}-{n}"
    if not ident:
        raise RegraNegocio("Informe o número de fabricação do relógio (está na etiqueta do aparelho ou no contrato do REP-P)")
    if len(ident) > 17:
        raise RegraNegocio("Identificador do registrador: até 17 caracteres")
    dup = db.scalar(select(RegistradorPonto.id).where(RegistradorPonto.identificador == ident,
                                                      RegistradorPonto.id != (reg.id if reg else 0)))
    if dup:
        raise RegraNegocio("Já existe registrador com este identificador")
    if reg is None:
        reg = RegistradorPonto(**{**dados, "identificador": ident})
        db.add(reg)
    else:
        for k, v in {**dados, "identificador": ident}.items():
            setattr(reg, k, v)
    db.flush()
    return reg


def registrador_da_filial(db: Session, filial_id: int) -> RegistradorPonto:
    reg = db.scalars(select(RegistradorPonto).where(RegistradorPonto.filial_id == filial_id,
                                                    RegistradorPonto.ativo.is_(True)).order_by(RegistradorPonto.id)).first()
    if reg is None:
        raise RegraNegocio("Nenhum registrador de ponto cadastrado para a sua filial")
    return reg


def estado_canal(db: Session, filial_id: int) -> dict:
    """Saúde do canal do registrador da filial + hora do servidor SÓ como referência (a hora legal é do REP)."""
    regs = list(db.scalars(select(RegistradorPonto).where(RegistradorPonto.filial_id == filial_id,
                                                          RegistradorPonto.ativo.is_(True))))
    canais = []
    for r in regs:
        try:
            est = adaptador(r).saude(r)
        except RegraNegocio:
            est = "OFFLINE"
        canais.append({"registrador_id": r.id, "identificador": r.identificador, "modalidade": r.modalidade,
                       "estado": est})
    geral = "OFFLINE" if not canais or all(c["estado"] == "OFFLINE" for c in canais) else \
        "ONLINE" if all(c["estado"] == "ONLINE" for c in canais) else "DEGRADED"
    return {"estado": geral, "canais": canais, "hora_servidor_referencia": datetime.now().replace(microsecond=0),
            "aviso": "Hora do servidor apenas como referência: a hora da marcação é a do registrador."}


# ---- recepção de marcação do REP (API/arquivo do conector) -------------------------------------------------

def receber_marcacao(db: Session, rep: str, nsr: str, funcionario_id: int, data_hora: datetime,
                     comprovante: str | None = None, tempo_real: bool = False, agora: datetime | None = None) -> dict:
    """Idempotente por (REP, NSR). REP não cadastrado é recusado; outro estabelecimento ou hora divergente vão para
    pendência (não entram na base do ponto até decisão)."""
    reg = db.scalar(select(RegistradorPonto).where(RegistradorPonto.identificador == rep,
                                                   RegistradorPonto.ativo.is_(True)))
    if reg is None:
        raise RegraNegocio(f"REP {rep} não está cadastrado (ou está inativo): marcação rejeitada")
    f = db.get(Funcionario, funcionario_id)
    if f is None:
        raise RegraNegocio("Funcionário não encontrado")
    ja = db.scalar(select(MarcacaoPonto.id).where(MarcacaoPonto.rep == rep, MarcacaoPonto.nsr == nsr)) or \
        db.scalar(select(MarcacaoPonto.id).where(MarcacaoPonto.funcionario_id == f.id,
                                                 MarcacaoPonto.data_hora == data_hora))
    if ja or db.scalar(select(PendenciaPonto.id).where(PendenciaPonto.rep == rep, PendenciaPonto.nsr == nsr)):
        return {"resultado": "DUPLICADA", "marcacao_id": ja}
    agora = agora or datetime.now()
    motivo = None
    if f.filial_id != reg.filial_id:
        motivo = "ESTABELECIMENTO_DIFERENTE"
    elif data_hora > agora + TOLERANCIA_HORA or (tempo_real and abs(agora - data_hora) > TOLERANCIA_HORA):
        motivo = "HORA_DIVERGENTE"
    if motivo:
        p = PendenciaPonto(rep=rep, nsr=nsr, funcionario_id=f.id, data_hora=data_hora, motivo=motivo,
                           comprovante_ref=comprovante)
        db.add(p)
        db.flush()
        return {"resultado": "PENDENCIA", "motivo": motivo, "pendencia_id": p.id}
    m = MarcacaoPonto(filial_id=f.filial_id, funcionario_id=f.id, data_hora=data_hora, nsr=nsr, rep=rep, origem="REP")
    db.add(m)
    db.flush()
    return {"resultado": "CRIADA", "marcacao_id": m.id}


def decidir_pendencia(db: Session, ctx, p: PendenciaPonto, aceitar: bool) -> PendenciaPonto:
    if p.estado != "ABERTA":
        raise RegraNegocio("Pendência já decidida")
    if aceitar:
        f = db.get(Funcionario, p.funcionario_id)
        db.add(MarcacaoPonto(filial_id=f.filial_id, funcionario_id=f.id, data_hora=p.data_hora, nsr=p.nsr, rep=p.rep,
                             origem="REP"))
    p.estado, p.decidido_por_id = ("ACEITA" if aceitar else "DESCARTADA"), ctx.usuario.id
    db.flush()
    return p


# ---- marcação pelo colaborador (canal online) -------------------------------------------------------------

def _funcionario_do_usuario(db: Session, ctx) -> Funcionario:
    from app.modules.folha.portal import meu_funcionario
    return meu_funcionario(db, ctx)


def tentativa_out(t: TentativaPonto) -> dict:
    ok = t.estado == "CONFIRMADA"
    return {"id": t.id, "chave": t.chave, "estado": t.estado, "mensagem": t.mensagem,
            "nsr": t.nsr if ok else None, "hora_rep": t.hora_rep if ok else None,
            "comprovante_ref": t.comprovante_ref if ok else None}


def _confirmar(db: Session, t: TentativaPonto, reg: RegistradorPonto, f: Funcionario, resp: RespostaRep) -> None:
    t.estado, t.nsr, t.hora_rep, t.comprovante_ref = "CONFIRMADA", resp.nsr, resp.hora, resp.comprovante
    t.mensagem = "Marcação confirmada pelo registrador"
    if reg.modalidade != "SIMULADO":  # simulado é homologação: não entra na base legal do ponto
        receber_marcacao(db, reg.identificador, resp.nsr, f.id, resp.hora, resp.comprovante, tempo_real=True)
    else:
        t.mensagem += " (registrador simulado: não compõe a jornada)"


def registrar_marcacao(db: Session, ctx, chave: str, funcionario: Funcionario | None = None) -> TentativaPonto:
    """`funcionario`: claude-2 — ponto facial no tablet, quando o colaborador não tem usuário no ERP (identificado pelo
    rosto); `ctx.usuario` é então quem autorizou o tablet."""
    chave = (chave or "").strip()
    if not 8 <= len(chave) <= 64:
        raise RegraNegocio("Chave da tentativa deve ter de 8 a 64 caracteres (gere uma nova por clique do usuário)")
    f = funcionario or _funcionario_do_usuario(db, ctx)
    if f.situacao != "ATIVO":
        raise RegraNegocio("Funcionário desligado")
    t = db.scalar(select(TentativaPonto).where(TentativaPonto.usuario_id == ctx.usuario.id,
                                               TentativaPonto.chave == chave))
    if t is not None:  # duplo clique / reenvio: devolve a mesma tentativa (consultando se estiver indeterminada)
        return consultar_tentativa(db, ctx, t) if t.estado == "INDETERMINADA" else t
    reg = registrador_da_filial(db, f.filial_id)
    ad = adaptador(reg)
    if ad.saude(reg) == "OFFLINE":
        raise RegraNegocio("Canal do registrador offline: a marcação não foi enviada. Use o REP físico")
    t = TentativaPonto(usuario_id=ctx.usuario.id, funcionario_id=f.id, registrador_id=reg.id, chave=chave)
    db.add(t)
    db.flush()
    try:
        _confirmar(db, t, reg, f, ad.marcar(reg, chave, f))
    except RecusaRep as e:
        t.estado, t.mensagem = "RECUSADA", str(e)
    except TimeoutError:
        t.estado = "INDETERMINADA"
        t.mensagem = "Sem confirmação do registrador. Não repita: consulte o estado desta tentativa"
    db.flush()
    return t


def consultar_tentativa(db: Session, ctx, t: TentativaPonto) -> TentativaPonto:
    """Pergunta ao registrador antes de qualquer repetição (evita marcação em dobro)."""
    if t.usuario_id != ctx.usuario.id:
        raise RegraNegocio("Tentativa não encontrada")
    if t.estado != "INDETERMINADA":
        return t
    reg = db.get(RegistradorPonto, t.registrador_id)
    f = db.get(Funcionario, t.funcionario_id)
    try:
        resp = adaptador(reg).consultar(reg, t.chave)
    except TimeoutError:
        return t
    if resp is None:
        t.estado, t.mensagem = "NAO_EFETIVADA", "O registrador não gravou esta marcação: registre de novo"
    else:
        _confirmar(db, t, reg, f, resp)
    db.flush()
    return t


# ---- apuração automática + avisos --------------------------------------------------------------------------

def apurar_importadas(db: Session, dias: int = 3, hoje: date | None = None) -> dict:
    """Apura as competências com marcação recente e avisa o colaborador de cada divergência (uma vez por dia+tipo)."""
    from app.modules.folha import ponto
    from app.modules.workflow import notificacoes
    hoje = hoje or date.today()
    desde = datetime.combine(hoje - timedelta(days=dias), datetime.min.time())
    pares = {(m.funcionario_id, m.data_hora.year, m.data_hora.month) for m in db.scalars(
        select(MarcacaoPonto).where(MarcacaoPonto.data_hora >= desde))}
    com_escala = set(db.scalars(select(EscalaFuncionario.funcionario_id)))
    apuradas = avisos = 0
    for fid, ano, mes in sorted(pares):
        f = db.get(Funcionario, fid)
        if f is None or fid not in com_escala or folha_fechada(db, f.filial_id, ano, mes):
            continue
        ap0 = db.scalar(select(ApuracaoPonto).where(ApuracaoPonto.funcionario_id == fid, ApuracaoPonto.ano == ano,
                                                    ApuracaoPonto.mes == mes))
        if ap0 and ap0.status != "CALCULADA":
            continue
        try:
            with db.begin_nested():
                ap = ponto.calcular_apuracao(db, f, ano, mes)
        except RegraNegocio:
            continue
        apuradas += 1
        vinc = db.scalar(select(IdentidadeFuncionario.usuario_id).where(
            IdentidadeFuncionario.funcionario_id == fid, IdentidadeFuncionario.status == "VINCULADA"))
        for o in ap.ocorrencias:
            if o.tipo not in TIPOS_AVISO or o.data >= hoje or o.abonada:
                continue
            if db.scalar(select(AvisoPonto.id).where(AvisoPonto.funcionario_id == fid, AvisoPonto.data == o.data,
                                                     AvisoPonto.tipo == o.tipo)):
                continue
            db.add(AvisoPonto(funcionario_id=fid, apuracao_id=ap.id, data=o.data, tipo=o.tipo, usuario_id=vinc))
            avisos += 1
            if vinc:
                notificacoes.notificar(
                    db, vinc, "PONTO", f"Divergência no ponto de {o.data:%d/%m/%Y}",
                    f"{o.tipo.replace('_', ' ').capitalize()} em {o.data:%d/%m/%Y}. Confira o espelho e justifique "
                    "ou peça abono no portal.", "/folha/portal", chave=f"ponto:{fid}:{o.data}:{o.tipo}")
        db.flush()
    return {"apuracoes": apuradas, "avisos": avisos}


def espelho_do_colaborador(db: Session, ctx, ano: int, mes: int) -> dict:
    """Leitura própria: o colaborador só enxerga o espelho, os avisos e os comprovantes dele."""
    from app.modules.folha import ponto
    f = _funcionario_do_usuario(db, ctx)
    ini, fim = date(ano, mes, 1), date(ano, mes, monthrange(ano, mes)[1])
    avisos = [{"data": a.data, "tipo": a.tipo} for a in db.scalars(select(AvisoPonto).where(
        AvisoPonto.funcionario_id == f.id, AvisoPonto.data.between(ini, fim)).order_by(AvisoPonto.data))]
    comprovantes = [tentativa_out(t) for t in db.scalars(select(TentativaPonto).where(
        TentativaPonto.usuario_id == ctx.usuario.id, TentativaPonto.estado == "CONFIRMADA")
        .order_by(TentativaPonto.id.desc()).limit(30))]
    dias = ponto.espelho(db, f, ini, fim)
    return {"funcionario_id": f.id, "competencia": f"{mes:02d}/{ano}", "dias": dias, "avisos": avisos,
            "comprovantes": comprovantes}
