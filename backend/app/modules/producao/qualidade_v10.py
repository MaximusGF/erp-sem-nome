"""V10 AUT-029 / V10-PROD-03 — inspeção reprovada abre NC e suspende a OP; refugo/medição fora abre inspeção e retém.

* Reprovação: abre 1 NC na Qualidade (origem PROCESSO, uma por inspeção) e coloca a OP em SUSPENSA (guarda o estado
  anterior). Nova inspeção aprovada da mesma operação devolve a OP ao estado anterior.
* Apontamento com refugo acima do limite de `LIMITE_REFUGO_PERCENTUAL` (padrão 5%) da quantidade total apontada abre
  uma inspeção pendente na operação e retém a OP (SUSPENSA) até a inspeção ser aprovada.
"""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.producao.models import InspecaoProcesso, OP_EXECUCAO, OrdemProducao

LIMITE_REFUGO_PERCENTUAL = Decimal(5)


def suspender(op: OrdemProducao) -> bool:
    if op.status in OP_EXECUCAO:
        op.status_antes_suspensao, op.status = op.status, "SUSPENSA"
        return True
    return False


def liberar(db: Session, op: OrdemProducao, operacao_id: int) -> None:
    if op.status != "SUSPENSA":
        return
    pendentes = db.scalar(select(InspecaoProcesso.id).where(
        InspecaoProcesso.ordem_id == op.id, InspecaoProcesso.resultado.in_(("PENDENTE", "REPROVADO")),
        InspecaoProcesso.operacao_id != operacao_id).limit(1))
    reprovada_aberta = db.scalar(select(InspecaoProcesso.id).where(
        InspecaoProcesso.ordem_id == op.id, InspecaoProcesso.operacao_id == operacao_id,
        InspecaoProcesso.resultado == "PENDENTE").limit(1))
    if pendentes or reprovada_aberta:
        return
    op.status, op.status_antes_suspensao = op.status_antes_suspensao or "LIBERADA", None


def apos_inspecao(db: Session, insp: InspecaoProcesso, op: OrdemProducao, fora: list[str], usuario_id: int) -> None:
    from app.modules.core.models import Filial
    from app.modules.qualidade import service as qua
    from app.modules.qualidade.models import NaoConformidade
    if insp.resultado == "REPROVADO":
        if db.scalar(select(NaoConformidade.id).where(NaoConformidade.origem_tipo == "INSPECAO_PRD",
                                                      NaoConformidade.origem_id == insp.id)) is None:
            nc = qua.abrir_nao_conformidade(
                db, db.get(Filial, insp.filial_id), origem="PROCESSO", severidade="ALTA", responsavel_id=usuario_id,
                usuario_id=usuario_id, produto_id=op.produto_id, origem_tipo="INSPECAO_PRD", origem_id=insp.id,
                servico_afetado=f"OP {op.numero}",
                descricao=(f"Inspeção {insp.numero} reprovada na OP {op.numero} ({insp.ponto_controle})"
                           + (f": fora de especificação em {', '.join(fora)}" if fora else ""))[:1000])
            qua.evento(db, "NC", nc.id, "Origem", f"Inspeção em processo {insp.numero}", usuario_id)
        from app.modules.producao import amostragem_v10
        amostragem_v10.bloquear_lotes(db, op, insp, usuario_id)
        if suspender(op):
            from app.modules.producao.service import evento
            evento(db, "ORDEM", op.id, "Suspensa", f"Inspeção {insp.numero} reprovada: NC aberta", filial_id=op.filial_id,
                   usuario_id=usuario_id)
    elif insp.resultado == "APROVADO":
        liberar(db, op, insp.operacao_id)
        from app.modules.producao import amostragem_v10
        if op.status != "SUSPENSA":
            amostragem_v10.liberar_lotes(db, op, usuario_id)
    db.flush()


def refugo_acima_do_limite(db: Session, filial, op: OrdemProducao, operacao, ap, usuario_id: int):
    """Refugo do apontamento acima do limite abre inspeção pendente na operação e retém a OP até a aprovação."""
    from app.common import q
    from app.modules.core.service import proximo_numero
    from app.modules.producao.models import InspecaoMedicao
    from app.modules.producao.service import evento
    total = Decimal(ap.quantidade_boa) + Decimal(ap.quantidade_refugo)
    if operacao is None or ap.quantidade_refugo <= 0 or total <= 0:
        return None
    pct = q(Decimal(ap.quantidade_refugo) * 100 / total, 2)
    if pct <= LIMITE_REFUGO_PERCENTUAL:
        return None
    insp = InspecaoProcesso(filial_id=filial.id, numero=proximo_numero(db, filial.id, "PRD-INS"), ordem_id=op.id,
                            operacao_id=operacao.id, ponto_controle="Refugo acima do limite", amostra=1,
                            parametro_medido="Refugo (%)", limite_especificacao=f"até {LIMITE_REFUGO_PERCENTUAL}%",
                            resultado="PENDENTE",
                            observacao=f"Aberta pelo apontamento {ap.id}: refugo de {pct}%"[:500])
    insp.medicoes.append(InspecaoMedicao(caracteristica="Refugo (%)", limite_superior=LIMITE_REFUGO_PERCENTUAL))
    db.add(insp)
    db.flush()
    suspender(op)
    evento(db, "INSPECAO", insp.id, "Aberta", f"Refugo de {pct}% na OP {op.numero}: retida até a inspeção",
           filial_id=filial.id, usuario_id=usuario_id)
    return insp


def publicar_op_concluida(db: Session, op: OrdemProducao) -> None:
    """F22: o encerramento da OP vira evento `workorder.completed` (Projetos reage quando a OP atende uma obra)."""
    from app.modules.core.models import Filial
    from app.modules.integracoes.dominio import publicar_evento
    try:
        publicar_evento(db, "workorder.completed", "production_order", op.id, 1,
                        coligada_id=db.get(Filial, op.filial_id).coligada_id, filial_id=op.filial_id,
                        dados={"ordem": op.numero, "produto_id": op.produto_id, "projeto_id": op.projeto_id,
                               "quantidade": str(op.quantidade_produzida)})
    except Exception:  # noqa: BLE001 — o fato de origem não falha por causa do aviso
        import logging
        logging.getLogger(__name__).exception("falha ao publicar workorder.completed")
