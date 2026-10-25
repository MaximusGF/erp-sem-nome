from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.crud import crud_router
from app.database import get_db
from app.modules.cadastros.models import CondicaoPagamento, Parceiro
from app.modules.compras import service
from app.modules.compras.models import (
    RASCUNHO, AlcadaAprovacao, Cotacao, OrdemCompra, Requisicao, RequisicaoItem,
)
from app.modules.compras.schemas import (
    AlcadaIn, AlcadaOut, CancelamentoIn, CotacaoIn, CotacaoOut, DecisaoIn, EmitirOrdemIn, OrdemCompraOut,
    RequisicaoDetalhe, RequisicaoIn, RequisicaoOut, VotoOut,
)
from app.modules.consultas import exportacao
from app.modules.core.models import Filial, Usuario
from app.modules.seguranca.models import Perfil
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/compras", tags=["Compras"])
REQ, ALC = "CMP_COTACOES", "CMP_ALCADAS"


# ---- Alçadas de aprovação (parametrização, por coligada) ---------------------

def _validar_alcada(db: Session, ctx: Contexto, obj: AlcadaAprovacao) -> None:
    dup = db.scalar(select(AlcadaAprovacao).where(
        AlcadaAprovacao.coligada_id == ctx.coligada.id, AlcadaAprovacao.ordem == obj.ordem,
        AlcadaAprovacao.id != obj.id))
    if dup is not None:
        raise RegraNegocio(f"Já existe uma alçada com a ordem {obj.ordem} nesta coligada")
    if obj.perfil_id is not None and db.get(Perfil, obj.perfil_id) is None:
        raise RegraNegocio("Perfil informado não existe")
    if obj.aprovador_id is not None and db.get(Usuario, obj.aprovador_id) is None:
        raise RegraNegocio("Aprovador informado não existe")
    if obj.perfil_id is None and obj.aprovador_id is None:
        raise RegraNegocio("Informe um perfil ou um aprovador para a alçada")
    if obj.substituto_id is not None:
        if db.get(Usuario, obj.substituto_id) is None:
            raise RegraNegocio("Substituto informado não existe")
        if obj.substituto_id == obj.aprovador_id:
            raise RegraNegocio("O substituto deve ser diferente do aprovador")
        if obj.aprovador_id is None:
            raise RegraNegocio("Substituto vale para alçada com aprovador específico")


router.include_router(crud_router(
    model=AlcadaAprovacao, schema_in=AlcadaIn, schema_out=AlcadaOut, prefix="/alcadas", tag="Compras",
    recurso=ALC, coligada_exclusiva=True, ordem=AlcadaAprovacao.ordem, validar=_validar_alcada))


# ---- Helpers -----------------------------------------------------------------

def _req(db: Session, id: int, ctx: Contexto) -> Requisicao:
    r = db.get(Requisicao, id)
    if r is None or r.filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise HTTPException(404, "Requisição não encontrada nas filiais permitidas")
    return r


def _cotacao(db: Session, req: Requisicao, cotacao_id: int) -> Cotacao:
    c = db.get(Cotacao, cotacao_id)
    if c is None or c.requisicao_id != req.id:
        raise HTTPException(404, "Cotação não encontrada para esta requisição")
    return c


def _detalhe(db: Session, req: Requisicao) -> RequisicaoDetalhe:
    out = RequisicaoDetalhe.model_validate(req)
    out.votos = [VotoOut.model_validate(v) for v in service.votos(db, req)]
    out.ordens = [OrdemCompraOut.model_validate(o) for o in service.ordens_da_requisicao(db, req)]
    out.cotacoes = [CotacaoOut.model_validate(c) for c in db.scalars(
        select(Cotacao).where(Cotacao.requisicao_id == req.id).order_by(Cotacao.valor_total))]
    if req.ordem_compra_id:
        out.ordem_compra = OrdemCompraOut.model_validate(db.get(OrdemCompra, req.ordem_compra_id))
    return out


# ---- Requisições -------------------------------------------------------------

@router.get("/requisicoes", response_model=list[RequisicaoOut])
def listar_requisicoes(status: str | None = None, q: str | None = None, limit: int = Query(500, le=2000),
                       triagem: str | None = None, categoria_id: int | None = None, comprador_id: int | None = None,
                       ctx: Contexto = Depends(perm(REQ, "consultar")), db: Session = Depends(get_db)):
    stmt = select(Requisicao).where(Requisicao.filial_id.in_(ctx.filiais_ids))
    if status:
        stmt = stmt.where(Requisicao.status.in_(status.split(",")))
    if triagem:
        stmt = stmt.where(Requisicao.triagem == triagem)
    if categoria_id:
        stmt = stmt.where(Requisicao.categoria_id == categoria_id)
    if comprador_id:
        stmt = stmt.where(Requisicao.comprador_id == comprador_id)
    if q:
        stmt = stmt.where(Requisicao.titulo.ilike(f"%{q}%"))
    return db.scalars(stmt.order_by(Requisicao.id.desc()).limit(limit)).all()


@router.get("/requisicoes/{id}", response_model=RequisicaoDetalhe)
def obter_requisicao(id: int, ctx: Contexto = Depends(perm(REQ, "consultar")), db: Session = Depends(get_db)):
    return _detalhe(db, _req(db, id, ctx))


@router.post("/requisicoes", response_model=RequisicaoDetalhe, status_code=201)
def criar_requisicao(dados: RequisicaoIn, ctx: Contexto = Depends(perm(REQ, "incluir")),
                     db: Session = Depends(get_db)):
    req = service.salvar(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _detalhe(db, req)


@router.put("/requisicoes/{id}", response_model=RequisicaoDetalhe)
def editar_requisicao(id: int, dados: RequisicaoIn, ctx: Contexto = Depends(perm(REQ, "alterar")),
                      db: Session = Depends(get_db)):
    req = _req(db, id, ctx)
    service.salvar(db, db.get(Filial, req.filial_id), dados, ctx.usuario.id, req)
    db.commit()
    return _detalhe(db, req)


@router.delete("/requisicoes/{id}", status_code=204)
def excluir_requisicao(id: int, ctx: Contexto = Depends(perm(REQ, "excluir")), db: Session = Depends(get_db)):
    req = _req(db, id, ctx)
    if req.status != RASCUNHO:
        raise RegraNegocio("Somente requisições em rascunho podem ser excluídas")
    db.delete(req)
    db.commit()


@router.post("/requisicoes/{id}/submeter", response_model=RequisicaoDetalhe)
def submeter_requisicao(id: int, ctx: Contexto = Depends(perm(REQ, "incluir")), db: Session = Depends(get_db)):
    req = _req(db, id, ctx)
    service.submeter(db, req)
    db.commit()
    return _detalhe(db, req)


@router.post("/requisicoes/{id}/aprovar", response_model=RequisicaoDetalhe)
def aprovar_requisicao(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(REQ, "aprovar")),
                       db: Session = Depends(get_db)):
    req = _req(db, id, ctx)
    service.decidir(db, req, ctx.usuario, aprovado=True, observacao=dados.observacao)
    db.commit()
    return _detalhe(db, req)


@router.post("/requisicoes/{id}/reprovar", response_model=RequisicaoDetalhe)
def reprovar_requisicao(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(REQ, "aprovar")),
                        db: Session = Depends(get_db)):
    req = _req(db, id, ctx)
    service.decidir(db, req, ctx.usuario, aprovado=False, observacao=dados.observacao)
    db.commit()
    return _detalhe(db, req)


@router.post("/requisicoes/{id}/reabrir", response_model=RequisicaoDetalhe)
def reabrir_requisicao(id: int, ctx: Contexto = Depends(perm(REQ, "reabrir")), db: Session = Depends(get_db)):
    req = _req(db, id, ctx)
    service.reabrir(db, req)
    db.commit()
    return _detalhe(db, req)


@router.post("/requisicoes/{id}/cancelar", response_model=RequisicaoDetalhe)
def cancelar_requisicao(id: int, dados: CancelamentoIn, ctx: Contexto = Depends(perm(REQ, "cancelar")),
                        db: Session = Depends(get_db)):
    req = _req(db, id, ctx)
    service.cancelar(db, req, dados.motivo)
    db.commit()
    return _detalhe(db, req)


@router.post("/requisicoes/{id}/concluir", response_model=RequisicaoDetalhe)
def concluir_requisicao(id: int, ctx: Contexto = Depends(perm(REQ, "concluir")), db: Session = Depends(get_db)):
    req = _req(db, id, ctx)
    service.concluir(db, req)
    db.commit()
    return _detalhe(db, req)


# ---- Cotações ----------------------------------------------------------------

@router.post("/requisicoes/{id}/cotacoes", response_model=RequisicaoDetalhe, status_code=201)
def adicionar_cotacao(id: int, dados: CotacaoIn, ctx: Contexto = Depends(perm(REQ, "alterar")),
                      db: Session = Depends(get_db)):
    req = _req(db, id, ctx)
    service.adicionar_cotacao(db, req, dados)
    db.commit()
    return _detalhe(db, req)


@router.delete("/requisicoes/{id}/cotacoes/{cotacao_id}", response_model=RequisicaoDetalhe)
def remover_cotacao(id: int, cotacao_id: int, ctx: Contexto = Depends(perm(REQ, "alterar")),
                    db: Session = Depends(get_db)):
    req = _req(db, id, ctx)
    cot = _cotacao(db, req, cotacao_id)
    if cot.vencedora or req.cotacao_vencedora_id == cot.id:
        raise RegraNegocio("Cotação vencedora não pode ser removida; escolha outra antes")
    db.delete(cot)
    db.commit()
    return _detalhe(db, _req(db, id, ctx))


@router.post("/requisicoes/{id}/cotacoes/{cotacao_id}/vencedora", response_model=RequisicaoDetalhe)
def escolher_vencedora(id: int, cotacao_id: int, ctx: Contexto = Depends(perm(REQ, "alterar")),
                       db: Session = Depends(get_db)):
    req = _req(db, id, ctx)
    service.escolher_vencedora(db, req, _cotacao(db, req, cotacao_id))
    db.commit()
    return _detalhe(db, req)


# ---- Ordem de compra ---------------------------------------------------------

@router.post("/requisicoes/{id}/ordem", response_model=RequisicaoDetalhe, status_code=201)
def emitir_ordem(id: int, dados: EmitirOrdemIn, ctx: Contexto = Depends(perm(REQ, "emitir")),
                 db: Session = Depends(get_db)):
    req = _req(db, id, ctx)
    service.emitir_ordem(db, req, ctx.usuario.id, dados.data_emissao or date.today(), dados.natureza_id,
                         dados.condicao_pagamento_id, dados.gerar_titulo, dados.local_id, dados.taxa_cambio)
    db.commit()
    return _detalhe(db, req)


@router.get("/ordens/{id}/exportar")
def exportar_ordem(id: int, formato: str = "pdf", ctx: Contexto = Depends(perm(REQ, "consultar")),
                   db: Session = Depends(get_db)):
    oc = db.get(OrdemCompra, id)
    if oc is None or oc.filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise HTTPException(404, "Ordem de compra não encontrada")
    cot = db.get(Cotacao, oc.cotacao_id)
    req = db.get(Requisicao, oc.requisicao_id)
    fornecedor = db.get(Parceiro, oc.fornecedor_id)
    cond = db.get(CondicaoPagamento, oc.condicao_pagamento_id) if oc.condicao_pagamento_id else None
    itens_req = {i.id: i for i in db.scalars(select(RequisicaoItem).where(RequisicaoItem.requisicao_id == req.id))}
    colunas = [{"chave": "item", "rotulo": "Item"}, {"chave": "descricao", "rotulo": "Descrição"},
               {"chave": "unidade", "rotulo": "Un."}, {"chave": "quantidade", "rotulo": "Qtd.", "tipo": "numero"},
               {"chave": "preco", "rotulo": "Preço unit.", "tipo": "moeda"},
               {"chave": "total", "rotulo": "Total", "tipo": "moeda"}]
    linhas = []
    if oc.itens:
        for oi in oc.itens:
            linhas.append({"item": oi.item, "descricao": oi.descricao, "unidade": oi.unidade,
                           "quantidade": float(oi.quantidade), "preco": float(oi.preco_unitario),
                           "total": float(oi.quantidade * oi.preco_unitario)})
    else:
        for ci in cot.itens:
            ri = itens_req.get(ci.requisicao_item_id)
            linhas.append({"item": ri.item if ri else "", "descricao": ri.descricao if ri else "",
                           "unidade": ri.unidade if ri else "", "quantidade": float(ri.quantidade) if ri else None,
                           "preco": float(ci.preco_unitario), "total": float(ci.valor_total)})
    if oc.valor_frete:
        linhas.append({"item": "", "descricao": "Frete", "unidade": "", "quantidade": None, "preco": None,
                       "total": float(oc.valor_frete)})
    if oc.valor_ipi:
        linhas.append({"item": "", "descricao": "IPI", "unidade": "", "quantidade": None, "preco": None,
                       "total": float(oc.valor_ipi)})
    subtitulo = (f"Fornecedor: {fornecedor.nome} · Emissão: {oc.data_emissao:%d/%m/%Y} · "
                 f"Condição: {cond.descricao if cond else '-'} · Prazo entrega: {cot.prazo_entrega_dias} dias · "
                 f"Requisição nº {req.numero} ({req.titulo})")
    conteudo, nome, tipo = exportacao.exportar(
        f"Ordem de compra {oc.numero}", subtitulo, colunas, linhas, formato, ctx.usuario.nome,
        totais={"total": float(oc.valor_total)})
    return Response(conteudo, media_type=tipo, headers={"Content-Disposition": f'attachment; filename="{nome}"'})


# ---- Ciclo P2P (RFQ, contratos, recebimento, nota, gestão) ---------------------
from app.modules.compras.router_p2p import router as _p2p  # noqa: E402

router.include_router(_p2p)
