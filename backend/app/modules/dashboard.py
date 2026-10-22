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

    def soma(stmt) -> float:
        return float(q(Decimal(db.scalar(stmt) or 0)))

    def notas(classe: str, efeito: str) -> float:
        return soma(select(func.sum(Movimento.valor_total)).join(TipoMovimento, Movimento.tipo_id == TipoMovimento.id)
                    .where(Movimento.filial_id.in_(ctx.filiais_ids), TipoMovimento.classe == classe,
                           TipoMovimento.efeito_fiscal == efeito, TipoMovimento.devolucao.is_(False),
                           Movimento.status == CONCLUIDO, Movimento.data_emissao >= inicio_mes))

    def titulos(tipo: str, vencidos: bool) -> float:
        stmt = select(func.sum(Titulo.saldo)).where(Titulo.filial_id.in_(ctx.filiais_ids), Titulo.tipo == tipo,
                                                    Titulo.status.in_([ABERTO, PARCIAL]))
        if vencidos:
            stmt = stmt.where(Titulo.vencimento < hoje)
        return soma(stmt)

    pedidos = db.scalar(select(func.count()).select_from(Movimento).join(
        TipoMovimento, Movimento.tipo_id == TipoMovimento.id).where(
        Movimento.filial_id.in_(ctx.filiais_ids), TipoMovimento.tipo_destino_id.is_not(None),
        Movimento.status.in_([MOV_ABERTO, APROVADO, ATENDIDO_PARCIAL])))
    abaixo_minimo = db.scalar(select(func.count()).select_from(SaldoEstoque).join(LocalEstoque).join(Produto).where(
        LocalEstoque.filial_id.in_(ctx.filiais_ids), Produto.estoque_minimo > 0,
        SaldoEstoque.quantidade < Produto.estoque_minimo))
    contas = {c.id for c in db.scalars(select(ContaBancaria).where(
        ContaBancaria.ativa, ContaBancaria.coligada_id == ctx.coligada.id))}
    return {
        "vendas_mes": notas("VENDA", "SAIDA"),
        "compras_mes": notas("COMPRA", "ENTRADA"),
        "pedidos_pendentes": pedidos,
        "produtos_abaixo_minimo": abaixo_minimo,
        "receber_aberto": titulos(RECEBER, False),
        "receber_vencido": titulos(RECEBER, True),
        "pagar_aberto": titulos(PAGAR, False),
        "pagar_vencido": titulos(PAGAR, True),
        "saldo_bancos": float(sum((v["saldo"] for k, v in saldos_contas(db).items() if k in contas), Decimal(0))),
    }
