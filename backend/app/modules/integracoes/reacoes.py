"""Reações internas aos eventos do outbox (V10 — "o evento publicado não dispara nada dentro do ERP").

O outbox (`int_eventos_saida`) já recebe os eventos de domínio na mesma transação do agregado, mas a entrega só
conhecia webhooks externos: sem assinante, o evento era descartado e nenhum módulo do ERP reagia (lead qualificado
que não vira lead no CRM, ETA do fornecedor que não recalcula a promessa, liberação técnica que não cria tarefa…).

Aqui cada módulo registra o que faz quando um tipo de evento acontece:

    from app.modules.integracoes.reacoes import reage

    @reage("qualified_lead_created", "crm_criar_lead")
    def criar_lead(db, evento: dict) -> str | None:
        ...  # grava no próprio módulo; devolve um resumo (ou None)

A rotina `processar_reacoes` (agendador, a cada rodada) executa cada reação **uma única vez por evento**
(`int_reacoes_execucoes`, único por evento + reação), cada uma num savepoint próprio: a falha de uma não desfaz as
outras nem o evento. Erro é repetido com espera crescente até `MAX_TENTATIVAS`; depois fica em ERRO para tratativa
no monitor (reprocessar manualmente). A entrega aos webhooks externos continua independente.

Regras para quem escreve uma reação: ser idempotente também do lado do módulo (procurar pela referência do evento
antes de criar), nunca chamar serviço externo, e gravar só no próprio módulo — a reação é o "dono da gravação".
Lançar `IgnorarReacao("motivo")` quando o evento não se aplica (registra IGNORADO, não repete).
"""
from __future__ import annotations

import importlib
import json
import logging
import pkgutil
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, and_, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.database import Base
from app.modules.integracoes.models import EventoSaida

log = logging.getLogger("erp.reacoes")

MAX_TENTATIVAS = 5
R_OK, R_ERRO, R_IGNORADO = "OK", "ERRO", "IGNORADO"


class ExecucaoReacao(Base):
    """Uma reação interna executada (ou tentada) para um evento do outbox."""
    __tablename__ = "int_reacoes_execucoes"
    __table_args__ = (UniqueConstraint("evento_id", "reacao"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    evento_id: Mapped[int] = mapped_column(ForeignKey("int_eventos_saida.id"), index=True)
    evento_tipo: Mapped[str] = mapped_column(String(50), index=True)
    reacao: Mapped[str] = mapped_column(String(80), index=True)
    estado: Mapped[str] = mapped_column(String(10), index=True)
    tentativas: Mapped[int] = mapped_column(default=0)
    proxima_tentativa: Mapped[datetime | None] = mapped_column(DateTime)
    resultado: Mapped[str | None] = mapped_column(Text)
    criado_em: Mapped[datetime] = mapped_column(DateTime)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime)


class IgnorarReacao(Exception):
    """O evento não se aplica a esta reação (ex.: empresa sem o módulo configurado). Não é repetido."""


@dataclass(frozen=True)
class Reacao:
    evento: str
    nome: str
    funcao: Callable[[Session, dict], str | None]
    descricao: str


_REGISTRO: dict[str, Reacao] = {}
_carregado = False


def reage(evento: str, nome: str, descricao: str = ""):
    """Registra `funcao(db, envelope)` como reação interna ao tipo de evento."""
    def registrar(funcao):
        if nome in _REGISTRO and _REGISTRO[nome].funcao is not funcao:
            raise ValueError(f"Reação {nome} registrada duas vezes")
        _REGISTRO[nome] = Reacao(evento, nome, funcao, descricao or (funcao.__doc__ or "").strip().split("\n")[0])
        return funcao
    return registrar


def carregar() -> dict[str, Reacao]:
    """Importa `app.modules.<modulo>.reacoes` de todos os módulos (uma vez) e devolve o registro."""
    global _carregado
    if not _carregado:
        import app.modules as pacote
        for m in pkgutil.iter_modules(pacote.__path__):
            if m.ispkg and m.name != "integracoes":
                try:
                    importlib.import_module(f"app.modules.{m.name}.reacoes")
                except ModuleNotFoundError as e:
                    if e.name != f"app.modules.{m.name}.reacoes":
                        raise
        _carregado = True
    return dict(_REGISTRO)


def _espera(tentativas: int) -> timedelta:
    return timedelta(minutes=min(60, 2 ** tentativas))


def executar(db: Session, evento: EventoSaida, r: Reacao, ex: ExecucaoReacao | None = None) -> ExecucaoReacao:
    agora = datetime.now()
    if ex is None:
        ex = ExecucaoReacao(evento_id=evento.id, evento_tipo=evento.tipo, reacao=r.nome, estado=R_ERRO, tentativas=0,
                            criado_em=agora, atualizado_em=agora)
        db.add(ex)
        db.flush()
    ex.tentativas += 1
    ex.atualizado_em = agora
    envelope = json.loads(evento.payload)
    from app.modules.modulos_empresa import service as modulos  # claude-2 — módulos em uso: ponte só com os dois ligados
    destino = modulos.modulo_do_pacote(r.funcao.__module__)  # claude-2
    if destino and not modulos.ativo_no_evento(db, envelope, destino):  # claude-2
        ex.estado, ex.proxima_tentativa = R_IGNORADO, None  # claude-2
        ex.resultado = f"Módulo {modulos.MODULOS[destino].nome} não está em uso nesta empresa"  # claude-2
        db.flush()  # claude-2
        return ex  # claude-2
    try:
        with db.begin_nested():
            resumo = r.funcao(db, envelope)
        ex.estado, ex.resultado, ex.proxima_tentativa = R_OK, (str(resumo)[:2000] if resumo else None), None
    except IgnorarReacao as e:
        ex.estado, ex.resultado, ex.proxima_tentativa = R_IGNORADO, str(e)[:2000], None
    except Exception as e:  # noqa: BLE001 — registra e segue; a próxima rodada tenta de novo
        ex.estado, ex.resultado = R_ERRO, f"{type(e).__name__}: {e}"[:2000]
        ex.proxima_tentativa = agora + _espera(ex.tentativas) if ex.tentativas < MAX_TENTATIVAS else None
        log.warning("Reação %s ao evento %s falhou: %s", r.nome, evento.id, e)
    db.flush()
    return ex


def processar_reacoes(db: Session, limite: int = 200) -> dict:
    """Executa as reações devidas: eventos sem execução para a reação e erros cuja nova tentativa venceu."""
    registro = carregar()
    feitos = {R_OK: 0, R_ERRO: 0, R_IGNORADO: 0}
    if not registro:
        return feitos
    agora = datetime.now()
    restante = limite
    for r in registro.values():
        if restante <= 0:
            break
        novos = db.scalars(
            select(EventoSaida).outerjoin(ExecucaoReacao, and_(ExecucaoReacao.evento_id == EventoSaida.id,
                                                              ExecucaoReacao.reacao == r.nome))
            .where(EventoSaida.tipo == r.evento, ExecucaoReacao.id.is_(None))
            .order_by(EventoSaida.id).limit(restante)).all()
        for ev in novos:
            feitos[executar(db, ev, r).estado] += 1
        restante -= len(novos)
        repetir = db.scalars(select(ExecucaoReacao).where(
            ExecucaoReacao.reacao == r.nome, ExecucaoReacao.estado == R_ERRO,
            ExecucaoReacao.proxima_tentativa.is_not(None), ExecucaoReacao.proxima_tentativa <= agora)
            .limit(max(restante, 0))).all()
        for ex in repetir:
            feitos[executar(db, db.get(EventoSaida, ex.evento_id), r, ex).estado] += 1
        restante -= len(repetir)
    return feitos


def reprocessar(db: Session, execucao_id: int) -> ExecucaoReacao:
    """Tratativa manual do monitor: roda de novo uma reação em ERRO (mesmo depois do limite de tentativas)."""
    from app.common import RegraNegocio
    ex = db.get(ExecucaoReacao, execucao_id)
    if ex is None:
        raise RegraNegocio("Execução não encontrada")
    if ex.estado == R_OK:
        raise RegraNegocio("Reação já executada com sucesso")
    r = carregar().get(ex.reacao)
    if r is None:
        raise RegraNegocio(f"Reação {ex.reacao} não está mais registrada")
    return executar(db, db.get(EventoSaida, ex.evento_id), r, ex)


def processar_agora(db: Session, tipo: str) -> None:
    """Executa já, na transação corrente, as reações aos eventos `tipo` ainda não processados.

    Para telas em que o usuário espera ver o efeito na hora (ex.: encaminhar lead e abrir o CRM em seguida). O
    agendador continua sendo a garantia: o que falhar aqui é repetido por ele.
    """
    for r in carregar().values():
        if r.evento != tipo:
            continue
        for ev in db.scalars(select(EventoSaida).outerjoin(
                ExecucaoReacao, and_(ExecucaoReacao.evento_id == EventoSaida.id, ExecucaoReacao.reacao == r.nome))
                .where(EventoSaida.tipo == tipo, ExecucaoReacao.id.is_(None)).order_by(EventoSaida.id).limit(50)):
            executar(db, ev, r)
