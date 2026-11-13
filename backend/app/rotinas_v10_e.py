"""claude-2 — V10 pacote E: rotinas que já existiam no código mas só rodavam no clique.

Cada função só registra e protege (guarda diária / por coligada); a regra de negócio continua nos módulos de origem.
Rotina diária: sai sem efeito se já houve execução com sucesso hoje (a execução em curso ainda não tem sucesso).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session


def ja_rodou_hoje(db: Session, rotina: str) -> bool:
    from app.modules.workflow.models import ExecucaoRotina
    inicio = datetime.combine(date.today(), datetime.min.time())
    return bool(db.scalar(select(ExecucaoRotina.id).where(
        ExecucaoRotina.rotina == rotina, ExecucaoRotina.sucesso.is_(True), ExecucaoRotina.inicio >= inicio).limit(1)))


def _coligadas(db: Session) -> list[int]:
    from app.modules.core.models import Coligada
    return list(db.scalars(select(Coligada.id)))


def riscos_compromissos(db: Session) -> str:
    if ja_rodou_hoje(db, "riscos_compromissos"):
        return "já executada hoje"
    from app.modules.inteligencia import compromissos
    return f"riscos de compromissos: {sum(compromissos.detectar_riscos(db, c) for c in _coligadas(db))} novo(s)"


def reposicao_estoque(db: Session) -> str:
    if ja_rodou_hoje(db, "reposicao_estoque"):
        return "já executada hoje"
    from app.modules.core.models import Filial
    from app.modules.estoque import controle
    total = 0
    for filial in db.scalars(select(Filial)):
        total += len(controle.calcular_reposicao(db, filial, None))
    return f"reposição: {total} sugestão(ões) pendente(s)"


def vencimentos_contratos(db: Session) -> str:
    if ja_rodou_hoje(db, "vencimentos_contratos"):
        return "já executada hoje"
    from app.modules.contratos import service
    r = [service.verificar_vencimentos(db, c) for c in _coligadas(db)]
    chaves = list(r[0]) if r else []
    return "contratos: " + ", ".join(f"{k} {sum(x.get(k, 0) for x in r)}" for k in chaves)


def provisoes_mensais(db: Session) -> str:
    """Mês corrente: um lote ABERTO por coligada (a parcela já registrada não gera outro)."""
    from app.modules.contabil import gestao
    competencia = f"{date.today():%Y-%m}"
    lotes = sum(1 for c in _coligadas(db) if gestao.gerar_competencia_em_lote(db, c, competencia))
    return f"provisões {competencia}: {lotes} lote(s) aberto(s) para conferência"


def conciliacao_automatica(db: Session) -> str:
    from app.modules.bancario.conciliacao import conciliar_automatico
    from app.modules.financeiro.models import ContaBancaria
    ate = date.today()
    feitos = ambiguas = 0
    for conta in db.scalars(select(ContaBancaria).where(ContaBancaria.ativa.is_(True))):
        f, a = conciliar_automatico(db, conta, ate - timedelta(days=30), ate)
        feitos, ambiguas = feitos + f, ambiguas + a
    return f"conciliação: {feitos} linha(s) conciliada(s) (candidato único), {ambiguas} ambígua(s) na fila"


def assinaturas_prazos(db: Session) -> str:
    if ja_rodou_hoje(db, "assinaturas_prazos"):
        return "já executada hoje"
    from app.modules.documentos import v10
    r = v10.rotina_prazos(db)
    return f"assinaturas: {r['expirados']} envelope(s) expirado(s), {r['lembretes']} lembrete(s)"
