"""Saldos e custo médio ponderado móvel."""
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import Produto
from app.modules.estoque.models import Kardex, LocalEstoque, SaldoEstoque


def _saldo(db: Session, produto_id: int, local_id: int) -> SaldoEstoque:
    saldo = db.scalar(select(SaldoEstoque).where(
        SaldoEstoque.produto_id == produto_id, SaldoEstoque.local_id == local_id).with_for_update(of=SaldoEstoque))
    if saldo is None:
        saldo = SaldoEstoque(produto_id=produto_id, local_id=local_id, quantidade=ZERO, custo_medio=ZERO)
        db.add(saldo)
        db.flush()
    return saldo


def quantidade_disponivel(db: Session, produto_id: int, local_id: int) -> Decimal:
    return db.scalar(select(SaldoEstoque.quantidade).where(
        SaldoEstoque.produto_id == produto_id, SaldoEstoque.local_id == local_id)) or ZERO


def custo_medio(db: Session, produto_id: int, local_id: int) -> Decimal:
    return db.scalar(select(SaldoEstoque.custo_medio).where(
        SaldoEstoque.produto_id == produto_id, SaldoEstoque.local_id == local_id)) or ZERO


def validar_local(db: Session, local_id: int, filial_id: int) -> LocalEstoque:
    local = db.get(LocalEstoque, local_id)
    if local is None or not local.ativo:
        raise RegraNegocio("Local de estoque não encontrado ou inativo")
    if local.filial_id != filial_id:
        raise RegraNegocio("Local de estoque pertence a outra filial")
    return local


def entrada(db: Session, *, produto: Produto, local_id: int, data: date, quantidade: Decimal, custo_unitario: Decimal,
            historico: str, movimento_id: int | None = None, item_id: int | None = None,
            estorno: bool = False) -> Kardex:
    if not produto.controla_estoque:
        raise RegraNegocio(f"Produto {produto.codigo} não controla estoque")
    if quantidade <= 0:
        raise RegraNegocio("Quantidade de entrada deve ser positiva")
    saldo = _saldo(db, produto.id, local_id)
    nova_qtd = saldo.quantidade + quantidade
    if saldo.quantidade <= 0 or nova_qtd <= 0:
        # saldo anterior zerado/negativo: o custo médio passa a ser o da entrada
        saldo.custo_medio = q(custo_unitario, 4)
    else:
        saldo.custo_medio = q((saldo.quantidade * saldo.custo_medio + quantidade * custo_unitario) / nova_qtd, 4)
    saldo.quantidade = nova_qtd
    k = Kardex(produto_id=produto.id, local_id=local_id, data=data, tipo="E", quantidade=quantidade,
               custo_unitario=q(custo_unitario, 4), valor=q(quantidade * custo_unitario), saldo_quantidade=nova_qtd,
               custo_medio=saldo.custo_medio, movimento_id=movimento_id, movimento_item_id=item_id, estorno=estorno,
               historico=historico[:200])
    db.add(k)
    return k


def saida(db: Session, *, produto: Produto, local_id: int, data: date, quantidade: Decimal, historico: str,
          permite_negativo: bool = False, movimento_id: int | None = None, item_id: int | None = None,
          custo_unitario: Decimal | None = None, estorno: bool = False) -> Kardex:
    """Baixa pelo custo médio vigente (ou pelo custo informado, nos estornos de entrada)."""
    if not produto.controla_estoque:
        raise RegraNegocio(f"Produto {produto.codigo} não controla estoque")
    if quantidade <= 0:
        raise RegraNegocio("Quantidade de saída deve ser positiva")
    saldo = _saldo(db, produto.id, local_id)
    if not permite_negativo and saldo.quantidade < quantidade:
        raise RegraNegocio(f"Estoque insuficiente de {produto.codigo} - {produto.descricao}: "
                           f"disponível {q(saldo.quantidade, 4).normalize()}, solicitado {q(quantidade, 4).normalize()}")
    custo = saldo.custo_medio if custo_unitario is None else custo_unitario
    nova_qtd = saldo.quantidade - quantidade
    if custo_unitario is not None and nova_qtd > 0:
        # estorno de entrada: retira o valor exato que entrou
        saldo.custo_medio = q(max(ZERO, saldo.quantidade * saldo.custo_medio - quantidade * custo_unitario) / nova_qtd, 4)
    saldo.quantidade = nova_qtd
    k = Kardex(produto_id=produto.id, local_id=local_id, data=data, tipo="S", quantidade=quantidade,
               custo_unitario=q(custo, 4), valor=q(quantidade * custo), saldo_quantidade=nova_qtd,
               custo_medio=saldo.custo_medio, movimento_id=movimento_id, movimento_item_id=item_id, estorno=estorno,
               historico=historico[:200])
    db.add(k)
    return k


def estornar_movimento(db: Session, movimento_id: int, data: date, historico: str) -> None:
    """Desfaz no estoque tudo o que um movimento fez (ordem inversa)."""
    registros = list(db.scalars(select(Kardex).where(Kardex.movimento_id == movimento_id, Kardex.estorno.is_(False))
                                .order_by(Kardex.id.desc())))
    for k in registros:
        produto = db.get(Produto, k.produto_id)
        if k.tipo == "E":
            saida(db, produto=produto, local_id=k.local_id, data=data, quantidade=k.quantidade,
                  custo_unitario=k.custo_unitario, permite_negativo=False, historico=historico,
                  movimento_id=movimento_id, item_id=k.movimento_item_id, estorno=True)
        else:
            entrada(db, produto=produto, local_id=k.local_id, data=data, quantidade=k.quantidade,
                    custo_unitario=k.custo_unitario, historico=historico, movimento_id=movimento_id,
                    item_id=k.movimento_item_id, estorno=True)
        k.estorno = True
