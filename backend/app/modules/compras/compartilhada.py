"""Compras compartilhadas: uma compra para várias filiais da mesma coligada. Sem commit; a rota confirma.

- **Criação:** a filial compradora junta requisições aprovadas de duas ou mais filiais numa requisição consolidada
  (`sourcing.criar_consolidada`). Dali segue o fluxo de sempre: uma RFQ ou cotação e uma OC por fornecedor,
  emitidas na filial compradora. A distribuição guarda produto × filial, com local e data de entrega.
- **Recebimento por filial:** cada filial recebe a sua parte (`execucao.registrar_recebimento` com a filial de
  destino). O recebimento, o local e a entrada no estoque são da filial que recebe, pelo custo da OC.
- **Título por filial:** a nota liberada gera um título a pagar em cada filial, rateado pela quantidade aceita em
  cada uma × preço da nota (`partes_da_nota`, chamada por `execucao.liberar_nota`).
"""
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q, ratear
from app.modules.compras import execucao, sourcing
from app.modules.compras import service as base
from app.modules.compras.models import APROVADA, CONSOLIDADA, OC_CANCELADA, OrdemCompra, Requisicao
from app.modules.compras.models_compartilhada import CompraCompartilhada, CompraCompartilhadaItem, RateioCompartilhado
from app.modules.compras.models_p2p import NotaFornecedor, Recebimento, RecebimentoItem
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero_coligada


def _chave(produto_id: int | None, descricao: str) -> tuple:
    return (produto_id,) if produto_id else (None, descricao.strip().lower())


def criar(db: Session, filial: Filial, ids: list[int], titulo: str, destinos: dict[int, dict], usuario_id: int,
          filiais_permitidas: list[int]) -> CompraCompartilhada:
    """`destinos`: filial → {local_id, data_entrega} (opcionais; sem local, ele é informado no recebimento)."""
    from app.modules.estoque import service as estoque
    if len(set(ids)) < 2:
        raise RegraNegocio("Selecione ao menos duas requisições para a compra compartilhada")
    reqs = [db.get(Requisicao, i) for i in sorted(set(ids))]
    if any(r is None or r.filial_id not in filiais_permitidas for r in reqs):
        raise RegraNegocio("Requisição não encontrada nas filiais permitidas ao usuário")
    filiais = {r.filial_id for r in reqs}
    for f in filiais:
        if db.get(Filial, f).coligada_id != filial.coligada_id:
            raise RegraNegocio("A compra compartilhada só junta filiais da mesma coligada")
    if len(filiais) < 2:
        raise RegraNegocio("Requisições de uma só filial: use a consolidação da fila de requisições")
    for f, d in destinos.items():
        if f not in filiais:
            raise RegraNegocio(f"Filial {f} não tem requisição nesta compra compartilhada")
        if d.get("local_id"):
            estoque.validar_local(db, d["local_id"], f)
    numeros = ", ".join(f"{r.numero} (filial {r.filial_id})" for r in reqs)
    consolidada = sourcing.criar_consolidada(db, filial, reqs, titulo, usuario_id,
                                             justificativa=f"Compra compartilhada das requisições {numeros}")
    comp = CompraCompartilhada(coligada_id=filial.coligada_id, filial_compradora_id=filial.id,
                               numero=proximo_numero_coligada(db, filial.coligada_id, "CMP_COMPARTILHADA"),
                               titulo=titulo[:150], requisicao_id=consolidada.id, criado_por=usuario_id)
    for r in reqs:
        d = destinos.get(r.filial_id, {})
        for i in r.itens:
            if i.quantidade_comprar <= 0:
                continue
            comp.itens.append(CompraCompartilhadaItem(
                filial_id=r.filial_id, requisicao_origem_id=r.id, produto_id=i.produto_id, descricao=i.descricao,
                unidade=i.unidade, quantidade=i.quantidade_comprar, local_id=d.get("local_id"),
                data_entrega=d.get("data_entrega") or r.data_necessidade))
    db.add(comp)
    db.flush()
    base.evento(db, "REQUISICAO", consolidada.id, "Compra compartilhada",
                f"Compra compartilhada {comp.numero} para as filiais {sorted(filiais)}", filial_id=filial.id,
                requisicao_id=consolidada.id, usuario_id=usuario_id)
    return comp


def da_oc(db: Session, oc: OrdemCompra) -> CompraCompartilhada | None:
    return db.scalar(select(CompraCompartilhada).where(CompraCompartilhada.requisicao_id == oc.requisicao_id,
                                                       CompraCompartilhada.status == "ATIVA"))


def ordens(db: Session, comp: CompraCompartilhada) -> list[OrdemCompra]:
    return list(db.scalars(select(OrdemCompra).where(OrdemCompra.requisicao_id == comp.requisicao_id,
                                                     OrdemCompra.status != OC_CANCELADA).order_by(OrdemCompra.id)))


def _recebido(db: Session, comp: CompraCompartilhada, status: tuple[str, ...]) -> dict[tuple, Decimal]:
    """(filial, chave do produto) → quantidade aceita nos recebimentos das OCs da compra."""
    ocs = {o.id: o for o in ordens(db, comp)}
    if not ocs:
        return {}
    itens_oc = {i.id: i for o in ocs.values() for i in o.itens}
    saida: dict[tuple, Decimal] = defaultdict(lambda: ZERO)
    for rec, ri in db.execute(select(Recebimento, RecebimentoItem).join(
            RecebimentoItem, RecebimentoItem.recebimento_id == Recebimento.id).where(
            Recebimento.ordem_id.in_(ocs), Recebimento.status.in_(status))):
        oi = itens_oc[ri.oc_item_id]
        saida[(rec.filial_id, _chave(oi.produto_id, oi.descricao))] += ri.quantidade_aceita
    return saida


def receber(db: Session, comp: CompraCompartilhada, oc: OrdemCompra, filial_id: int, dados, usuario_id: int):
    """Recebimento da parte de uma filial: não passa do que foi destinado a ela (menos o já recebido/em conferência)."""
    if comp.status != "ATIVA":
        raise RegraNegocio("Compra compartilhada cancelada")
    if oc.requisicao_id != comp.requisicao_id:
        raise RegraNegocio(f"OC {oc.numero} não é desta compra compartilhada")
    destino = [i for i in comp.itens if i.filial_id == filial_id]
    if not destino:
        raise RegraNegocio("A filial não participa desta compra compartilhada")
    pedido: dict[tuple, Decimal] = defaultdict(lambda: ZERO)
    for i in destino:
        pedido[_chave(i.produto_id, i.descricao)] += i.quantidade
    ja = _recebido(db, comp, ("ACEITO", "EM_CONFERENCIA"))
    itens_oc = {i.id: i for i in oc.itens}
    for it in dados.itens:
        oi = itens_oc.get(it.oc_item_id)
        if oi is None:
            raise RegraNegocio(f"Item {it.oc_item_id} não pertence à OC {oc.numero}")
        chave = _chave(oi.produto_id, oi.descricao)
        saldo = pedido.get(chave, ZERO) - ja.get((filial_id, chave), ZERO)
        if it.quantidade_aceita > saldo:
            raise RegraNegocio(f"Item {oi.item}: aceita {q(it.quantidade_aceita, 4).normalize()} excede a quantidade "
                               f"destinada à filial ({max(saldo, ZERO).normalize()})")
    if not dados.local_id:
        dados.local_id = next((i.local_id for i in destino if i.local_id), None)
    return execucao.registrar_recebimento(db, oc, dados, usuario_id, filial_destino_id=filial_id)


def partes_da_nota(db: Session, oc: OrdemCompra, nota: NotaFornecedor, total: Decimal) -> list[tuple[int, Decimal]] | None:
    """Rateio do título da nota por filial: valor de cada item × participação da filial na quantidade aceita do
    produto (sem recebimento ainda, pela distribuição). None se a OC não é de compra compartilhada."""
    comp = da_oc(db, oc)
    if comp is None:
        return None
    aceito = _recebido(db, comp, ("ACEITO",))
    distribuido: dict[tuple, Decimal] = defaultdict(lambda: ZERO)
    for i in comp.itens:
        distribuido[(i.filial_id, _chave(i.produto_id, i.descricao))] += i.quantidade
    filiais = sorted({i.filial_id for i in comp.itens})
    itens_oc = {i.id: i for i in oc.itens}
    pesos: dict[int, Decimal] = defaultdict(lambda: ZERO)
    for ni in nota.itens:
        oi = itens_oc[ni.oc_item_id]
        chave = _chave(oi.produto_id, oi.descricao)
        base_qtd = {f: aceito.get((f, chave), ZERO) for f in filiais}
        if not sum(base_qtd.values(), ZERO):
            base_qtd = {f: distribuido.get((f, chave), ZERO) for f in filiais}
        soma = sum(base_qtd.values(), ZERO)
        for f, qtd in base_qtd.items():
            if soma:
                pesos[f] += (ni.valor_total + ni.valor_ipi) * qtd / soma
    lista = [f for f in filiais if pesos[f] > 0]
    if not lista:
        return None
    return list(zip(lista, ratear(total, [pesos[f] for f in lista])))


def registrar_rateio(db: Session, oc: OrdemCompra, nota: NotaFornecedor, filial_id: int, valor: Decimal,
                     total: Decimal, titulos: list) -> None:
    comp = da_oc(db, oc)
    db.add(RateioCompartilhado(compartilhada_id=comp.id, nota_id=nota.id, filial_id=filial_id, valor=q(valor),
                               percentual=q(valor * 100 / total, 4) if total else ZERO,
                               titulos=",".join(str(t.id) for t in titulos)[:200]))
    db.flush()


def cancelar(db: Session, comp: CompraCompartilhada, motivo: str) -> CompraCompartilhada:
    """Antes da OC: cancela a consolidada e devolve as requisições de origem à fila (aprovadas)."""
    if comp.status != "ATIVA":
        raise RegraNegocio("Compra compartilhada já cancelada")
    if ordens(db, comp):
        raise RegraNegocio("Já há OC emitida: cancele a requisição consolidada pelo fluxo de compras")
    req = db.get(Requisicao, comp.requisicao_id)
    base.cancelar(db, req, f"Compra compartilhada cancelada: {motivo}")
    for r in db.scalars(select(Requisicao).where(Requisicao.consolidada_em_id == req.id,
                                                 Requisicao.status == CONSOLIDADA)):
        r.status, r.consolidada_em_id = APROVADA, None
        base.evento(db, "REQUISICAO", r.id, "Devolvida à fila", f"Compra compartilhada {comp.numero} cancelada",
                    filial_id=r.filial_id, requisicao_id=r.id)
    comp.status, comp.motivo_cancelamento = "CANCELADA", motivo[:255]
    db.flush()
    return comp


def visao(db: Session, comp: CompraCompartilhada, detalhe: bool = True) -> dict:
    req = db.get(Requisicao, comp.requisicao_id)
    filiais = {f.id: f for f in db.scalars(select(Filial).where(Filial.id.in_({i.filial_id for i in comp.itens})))}
    d = {"id": comp.id, "numero": comp.numero, "titulo": comp.titulo, "status": comp.status,
         "filial_compradora_id": comp.filial_compradora_id, "requisicao_id": req.id, "requisicao_numero": req.numero,
         "requisicao_status": req.status, "filiais": [{"id": f.id, "codigo": f.codigo, "nome": f.nome_fantasia
                                                      or f.razao_social} for f in filiais.values()],
         "valor_estimado": req.valor_estimado, "criado_em": comp.criado_em}
    if not detalhe:
        return d
    aceito = _recebido(db, comp, ("ACEITO",))
    conferencia = _recebido(db, comp, ("EM_CONFERENCIA",))
    d["distribuicao"] = []
    for i in comp.itens:
        chave = (i.filial_id, _chave(i.produto_id, i.descricao))
        # várias requisições da mesma filial com o mesmo produto dividem o recebido na ordem
        recebido = min(aceito.get(chave, ZERO), i.quantidade)
        aceito[chave] = aceito.get(chave, ZERO) - recebido
        d["distribuicao"].append({
            "id": i.id, "filial_id": i.filial_id, "filial": filiais[i.filial_id].codigo,
            "requisicao_origem_id": i.requisicao_origem_id, "produto_id": i.produto_id, "descricao": i.descricao,
            "unidade": i.unidade, "quantidade": i.quantidade, "local_id": i.local_id, "data_entrega": i.data_entrega,
            "recebido": recebido, "em_conferencia": conferencia.get(chave, ZERO),
            "pendente": i.quantidade - recebido})
    d["ordens"] = [{"id": o.id, "numero": o.numero, "fornecedor_id": o.fornecedor_id, "status": o.status,
                    "valor_total": o.valor_total, "itens": [{"id": x.id, "item": x.item, "produto_id": x.produto_id,
                                                             "descricao": x.descricao, "quantidade": x.quantidade}
                                                            for x in o.itens]} for o in ordens(db, comp)]
    d["recebimentos"] = [{"id": r.id, "numero": r.numero, "filial_id": r.filial_id, "ordem_id": r.ordem_id,
                          "status": r.status, "local_id": r.local_id}
                         for r in db.scalars(select(Recebimento).where(
                             Recebimento.ordem_id.in_([o["id"] for o in d["ordens"]] or [0]))
                             .order_by(Recebimento.id))]
    d["rateios"] = [{"nota_id": r.nota_id, "filial_id": r.filial_id, "percentual": r.percentual, "valor": r.valor,
                     "titulos": [int(x) for x in (r.titulos or "").split(",") if x]}
                    for r in db.scalars(select(RateioCompartilhado).where(
                        RateioCompartilhado.compartilhada_id == comp.id).order_by(RateioCompartilhado.id))]
    d["recebimentos_pendentes"] = int(db.scalar(select(func.count()).select_from(Recebimento).where(
        Recebimento.ordem_id.in_([o["id"] for o in d["ordens"]] or [0]),
        Recebimento.status == "EM_CONFERENCIA")) or 0)
    return d
