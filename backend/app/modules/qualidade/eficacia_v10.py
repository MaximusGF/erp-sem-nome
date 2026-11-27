"""V10 AUT-081 — a verificação de eficácia da CAPA é agendada e cobrada.

Ao concluir a última ação (CAPA em EM_VERIFICACAO) grava-se `data_verificacao_prevista` = hoje + período mínimo de
observação (14 dias para gravidade alta/crítica, 1 dia nos demais — os mesmos mínimos de `verificar_eficacia`) e os
verificadores elegíveis (permissão `verificar` em QUA_CAPA, exceto o dono e, nas graves, o responsável da NC) são avisados.
A rotina diária cobra, no máximo uma vez por dia, a CAPA cuja data já passou e continua sem verificação.
"""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.core.models import Coligada, Filial
from app.modules.qualidade.models import Capa, NaoConformidade

DIAS_MINIMOS_GRAVE, DIAS_MINIMOS = 14, 1


def _grave(db: Session, capa: Capa) -> bool:
    from app.modules.qualidade.tratamento import tratamento
    nc = db.get(NaoConformidade, capa.nao_conformidade_id) if capa.nao_conformidade_id else None
    if nc is None:
        return False
    t = tratamento(db, nc)
    return (t.gravidade if t else nc.severidade) in ("ALTA", "CRITICA")


def verificadores(db: Session, capa: Capa) -> list[int]:
    from app.modules.engenharia.regras import usuarios_com
    nc = db.get(NaoConformidade, capa.nao_conformidade_id) if capa.nao_conformidade_id else None
    coligada_id = db.get(Filial, capa.filial_id).coligada_id
    excluidos = {capa.dono_id} | ({nc.responsavel_id} if nc and _grave(db, capa) else set())
    return [u.id for u in usuarios_com(db, coligada_id, "QUA_CAPA", "verificar") if u.id not in excluidos]


def agendar_verificacao(db: Session, capa: Capa) -> None:
    from app.modules.workflow.notificacoes import notificar
    ultima = max((a.concluida_em for a in capa.acoes if a.concluida_em), default=date.today())
    capa.data_verificacao_prevista = ultima + timedelta(days=DIAS_MINIMOS_GRAVE if _grave(db, capa) else DIAS_MINIMOS)
    for uid in verificadores(db, capa):
        notificar(db, uid, "QUALIDADE", f"CAPA {capa.numero}: eficácia a verificar em {capa.data_verificacao_prevista:%d/%m/%Y}"[:150],
                  f"Todas as ações foram concluídas. A verificação de eficácia pode ser feita a partir de "
                  f"{capa.data_verificacao_prevista:%d/%m/%Y}.", link="/qualidade/eficacia-capa",
                  chave=f"capa-eficacia-agendada-{capa.id}")


def cobrar_eficacia_vencida(db: Session) -> str:
    """Rotina diária: cobra (1 vez por dia) a verificação de eficácia cuja data prevista venceu."""
    from app.modules.workflow.notificacoes import notificar
    hoje = date.today()
    n = 0
    for capa in db.scalars(select(Capa).where(
            Capa.status == "EM_VERIFICACAO", Capa.data_verificacao_prevista.is_not(None),
            Capa.data_verificacao_prevista <= hoje)):
        if capa.ultima_cobranca_eficacia == hoje:
            continue
        capa.ultima_cobranca_eficacia = hoje
        atraso = (hoje - capa.data_verificacao_prevista).days
        for uid in verificadores(db, capa):
            notificar(db, uid, "QUALIDADE", f"CAPA {capa.numero}: verificação de eficácia pendente"[:150],
                      f"A verificação estava prevista para {capa.data_verificacao_prevista:%d/%m/%Y}"
                      + (f" ({atraso} dia(s) de atraso)." if atraso else " e pode ser feita hoje."),
                      link="/qualidade/eficacia-capa", chave=f"capa-eficacia-cobranca-{capa.id}-{hoje}")
        n += 1
    return f"{n} CAPA(s) cobradas por verificação de eficácia pendente"
