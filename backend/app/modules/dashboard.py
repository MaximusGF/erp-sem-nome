"""Painel inicial: cada bloco só é calculado e devolvido para quem tem permissão na área.

Antes o painel mostrava vendas, compras e financeiro a qualquer usuário (bastava o PAINEL). Agora quem é do RH vê o
bloco de pessoas, quem é do financeiro vê títulos e saldos, e todos veem as próprias pendências.
"""
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import q
from app.database import get_db
from app.modules.cadastros.models import Produto
from app.modules.seguranca.service import Contexto, perm
from app.modules.estoque.models import LocalEstoque, SaldoEstoque
from app.modules.financeiro.models import ABERTO, PAGAR, PARCIAL, RECEBER, ContaBancaria, Titulo
from app.modules.financeiro.service import saldos_contas
from app.modules.movimentos.models import (
    ABERTO as MOV_ABERTO, APROVADO, ATENDIDO_PARCIAL, CONCLUIDO, Movimento, TipoMovimento,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("")
def resumo(ctx: Contexto = Depends(perm("PAINEL", "consultar")), db: Session = Depends(get_db)):
    hoje = date.today()
    inicio_mes = hoje.replace(day=1)
    blocos: dict[str, dict] = {}

    def soma(stmt) -> float:
        return float(q(Decimal(db.scalar(stmt) or 0)))

    def notas(classe: str, efeito: str) -> float:
        return soma(select(func.sum(Movimento.valor_total)).join(TipoMovimento, Movimento.tipo_id == TipoMovimento.id)
                    .where(Movimento.filial_id.in_(ctx.filiais_ids), TipoMovimento.classe == classe,
                           TipoMovimento.efeito_fiscal == efeito, TipoMovimento.devolucao.is_(False),
                           Movimento.status == CONCLUIDO, Movimento.data_emissao >= inicio_mes))

    def pedidos_pendentes(classe: str) -> int:
        return db.scalar(select(func.count()).select_from(Movimento).join(
            TipoMovimento, Movimento.tipo_id == TipoMovimento.id).where(
            Movimento.filial_id.in_(ctx.filiais_ids), TipoMovimento.classe == classe,
            TipoMovimento.tipo_destino_id.is_not(None),
            Movimento.status.in_([MOV_ABERTO, APROVADO, ATENDIDO_PARCIAL]))) or 0

    def titulos(tipo: str, vencidos: bool) -> float:
        stmt = select(func.sum(Titulo.saldo)).where(Titulo.filial_id.in_(ctx.filiais_ids), Titulo.tipo == tipo,
                                                    Titulo.status.in_([ABERTO, PARCIAL]))
        if vencidos:
            stmt = stmt.where(Titulo.vencimento < hoje)
        return soma(stmt)

    # pendências de cada pessoa: sempre
    from app.modules.workflow.service import minhas_tarefas
    blocos["voce"] = {"tarefas_pendentes": len(minhas_tarefas(db, ctx.usuario, ctx.coligada.id))}

    if ctx.pode("MOV_VENDA", "consultar"):
        blocos["vendas"] = {"vendas_mes": notas("VENDA", "SAIDA"), "pedidos_pendentes": pedidos_pendentes("VENDA")}
    if ctx.pode("MOV_COMPRA", "consultar"):
        blocos["compras"] = {"compras_mes": notas("COMPRA", "ENTRADA"), "pedidos_pendentes": pedidos_pendentes("COMPRA")}
    if ctx.pode("EST_CONSULTAS", "consultar"):
        blocos["estoque"] = {"produtos_abaixo_minimo": db.scalar(
            select(func.count()).select_from(SaldoEstoque).join(LocalEstoque).join(Produto).where(
                LocalEstoque.filial_id.in_(ctx.filiais_ids), Produto.estoque_minimo > 0,
                SaldoEstoque.quantidade < Produto.estoque_minimo)) or 0}
    if ctx.pode("FIN_TITULOS", "consultar"):
        fin = {"receber_aberto": titulos(RECEBER, False), "receber_vencido": titulos(RECEBER, True),
               "pagar_aberto": titulos(PAGAR, False), "pagar_vencido": titulos(PAGAR, True)}
        if ctx.pode("FIN_CONTAS", "consultar"):
            contas = {c.id for c in db.scalars(select(ContaBancaria).where(
                ContaBancaria.ativa, ContaBancaria.coligada_id == ctx.coligada.id))}
            fin["saldo_bancos"] = float(sum((v["saldo"] for k, v in saldos_contas(db).items() if k in contas), Decimal(0)))
        blocos["financeiro"] = fin
    if ctx.pode("RH_PAINEL", "consultar"):
        from app.modules.folha.portal import painel
        p = painel(db, ctx.filiais_ids, hoje.year, hoje.month)
        blocos["pessoas"] = {k: p[k] for k in ("headcount", "admissoes_mes", "desligamentos", "ferias_previstas",
                                               "afastamentos", "vagas_abertas")}
    if ctx.pode("RH_PDI", "ver_todos") or ctx.pode("RH_PDI", "consultar"):
        from app.modules.desenvolvimento.service import resumo_pdis
        blocos["desenvolvimento"] = resumo_pdis(db, ctx)
    return {"blocos": blocos}
