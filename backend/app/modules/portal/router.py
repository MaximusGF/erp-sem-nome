from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import Money
from app.database import get_db
from app.modules.portal import service
from app.modules.portal.models import Solicitacao
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/portal", tags=["Portal do solicitante"])
POR = "POR_SOLICITACOES"


class ItemIn(BaseModel):
    produto_id: int | None = None
    descricao: str | None = Field(default=None, max_length=200)
    unidade: str | None = Field(default=None, max_length=6)
    quantidade: Money = Field(gt=0)
    valor_estimado: Money = Field(default=Decimal(0), ge=0)
    centro_custo_id: int | None = None
    data_necessidade: date | None = None
    marca_preferida: str | None = Field(default=None, max_length=60)
    aceita_substituto: bool = True
    observacao: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def _validar(self):
        if not self.produto_id and not (self.descricao or "").strip():
            raise ValueError("Informe o produto do catálogo ou descreva o item")
        return self


class RateioIn(BaseModel):
    centro_custo_id: int
    percentual: Money = Field(gt=0, le=100)


class SolicitacaoIn(BaseModel):
    tipo: Literal["COMPRA", "DESPESA", "PAGAMENTO", "REEMBOLSO"]
    titulo: str = Field(min_length=3, max_length=150)
    justificativa: str = Field(min_length=10)
    prioridade: Literal["NORMAL", "URGENTE", "EMERGENCIA"] = "NORMAL"
    motivo_urgencia: str | None = Field(default=None, max_length=255)
    risco_nao_atendimento: str | None = Field(default=None, max_length=255)
    departamento_id: int | None = None
    centro_custo_id: int | None = None
    natureza_id: int | None = None
    data_necessidade: date | None = None
    endereco_entrega: str | None = Field(default=None, max_length=200)
    local_entrega_id: int | None = None
    fornecedor_sugerido_id: int | None = None
    favorecido_nome: str | None = Field(default=None, max_length=120)
    favorecido_documento: str | None = Field(default=None, max_length=14)
    documento_numero: str | None = Field(default=None, max_length=30)
    vencimento: date | None = None
    data_ocorrencia: date | None = None
    comprovante: str | None = Field(default=None, max_length=255)
    valor_estimado: Money = Field(default=Decimal(0), ge=0)
    observacao: str | None = None
    itens: list[ItemIn] = []
    rateios: list[RateioIn] = []

    @model_validator(mode="after")
    def _validar(self):
        if self.rateios:
            if sum((r.percentual for r in self.rateios), Decimal(0)) != 100:
                raise ValueError("O rateio por centro de custo deve somar 100%")
            if len({r.centro_custo_id for r in self.rateios}) != len(self.rateios):
                raise ValueError("Centro de custo repetido no rateio")
        return self


class RecebimentoIn(BaseModel):
    item: int = Field(ge=1)
    data_recebimento: date = Field(default_factory=date.today)
    quantidade_entregue: Money = Field(gt=0)
    quantidade_aceita: Money = Field(ge=0)
    quantidade_avariada: Money = Field(default=Decimal(0), ge=0)
    observacao_divergencia: str | None = Field(default=None, max_length=255)
    evidencia: str | None = Field(default=None, max_length=255)


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=255)


class GerarTituloIn(BaseModel):
    parceiro_id: int | None = None
    vencimento: date | None = None


def _out(s: Solicitacao, detalhe: bool = False) -> dict:
    dados = {
        "id": s.id, "numero": s.numero, "tipo": s.tipo, "estado": s.estado, "titulo": s.titulo,
        "prioridade": s.prioridade, "solicitante_id": s.solicitante_id, "filial_id": s.filial_id,
        "departamento_id": s.departamento_id, "centro_custo_id": s.centro_custo_id,
        "natureza_id": s.natureza_id, "valor_estimado": s.valor_estimado,
        "valor_aprovado": s.valor_aprovado, "data_necessidade": s.data_necessidade,
        "requisicao_id": s.requisicao_id, "titulo_financeiro_id": s.titulo_financeiro_id,
        "atendida_por_estoque": s.atendida_por_estoque, "motivo_recusa": s.motivo_recusa,
        "enviada_em": s.enviada_em, "encerrada_em": s.encerrada_em, "criado_em": s.criado_em,
    }
    if detalhe:
        dados.update({
            "justificativa": s.justificativa, "motivo_urgencia": s.motivo_urgencia,
            "risco_nao_atendimento": s.risco_nao_atendimento, "endereco_entrega": s.endereco_entrega,
            "local_entrega_id": s.local_entrega_id, "fornecedor_sugerido_id": s.fornecedor_sugerido_id,
            "favorecido_nome": s.favorecido_nome, "favorecido_documento": s.favorecido_documento,
            "documento_numero": s.documento_numero, "vencimento": s.vencimento,
            "data_ocorrencia": s.data_ocorrencia, "comprovante": s.comprovante,
            "observacao": s.observacao,
            "itens": [{"item": i.item, "produto_id": i.produto_id, "descricao": i.descricao,
                       "unidade": i.unidade, "quantidade": i.quantidade,
                       "valor_estimado": i.valor_estimado, "centro_custo_id": i.centro_custo_id,
                       "data_necessidade": i.data_necessidade, "marca_preferida": i.marca_preferida,
                       "aceita_substituto": i.aceita_substituto, "observacao": i.observacao,
                       "saldo_disponivel": i.saldo_disponivel,
                       "quantidade_recebida": i.quantidade_recebida,
                       "quantidade_aceita": i.quantidade_aceita,
                       "quantidade_avariada": i.quantidade_avariada} for i in s.itens],
            "rateios": [{"centro_custo_id": r.centro_custo_id, "percentual": r.percentual,
                         "valor": r.valor} for r in s.rateios],
        })
    return dados


def _solicitacao(db: Session, id: int, ctx: Contexto, exigir_dono: bool = False) -> Solicitacao:
    s = db.get(Solicitacao, id)
    if s is None or s.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Solicitação não encontrada")
    if exigir_dono and s.solicitante_id != ctx.usuario.id and not ctx.usuario.admin:
        raise HTTPException(403, "Somente o solicitante pode alterar esta solicitação")
    return s


@router.get("/painel")
def painel(ctx: Contexto = Depends(perm(POR, "consultar")), db: Session = Depends(get_db)):
    """Página inicial do colaborador: o que está em aprovação, em compras e a receber."""
    return service.painel(db, ctx.coligada.id, ctx.usuario.id)


@router.get("/catalogo")
def catalogo(q: str | None = None, limite: int = Query(100, le=500),
             ctx: Contexto = Depends(perm(POR, "consultar")), db: Session = Depends(get_db)):
    """Catálogo corporativo com saldo disponível e preço de referência."""
    return service.catalogo(db, ctx.coligada.id, ctx.exigir_filial().id, q, limite)


@router.get("/catalogo/{produto_id}")
def detalhe_catalogo(produto_id: int, ctx: Contexto = Depends(perm(POR, "consultar")), db: Session = Depends(get_db)):
    """Ficha técnica, variantes com saldo e imagens (ERP-0027)."""
    return service.detalhe_catalogo(db, ctx.exigir_filial().id, produto_id)


class ItemCarrinhoIn(BaseModel):
    produto_id: int | None = None
    descricao: str | None = Field(default=None, max_length=200)
    unidade: str | None = Field(default=None, max_length=6)
    quantidade: Money = Field(gt=0)
    valor_estimado: Money | None = Field(default=None, ge=0)
    observacao: str | None = Field(default=None, max_length=255)


class QuantidadeIn(BaseModel):
    quantidade: Money = Field(gt=0)
    observacao: str | None = Field(default=None, max_length=255)


class FinalizarCarrinhoIn(BaseModel):
    titulo: str = Field(min_length=3, max_length=150)
    justificativa: str = Field(min_length=10)
    prioridade: Literal["NORMAL", "URGENTE", "EMERGENCIA"] = "NORMAL"
    motivo_urgencia: str | None = Field(default=None, max_length=255)
    centro_custo_id: int | None = None
    data_necessidade: date | None = None
    endereco_entrega: str | None = Field(default=None, max_length=200)
    enviar: bool = False


@router.get("/carrinho")
def ver_carrinho(ctx: Contexto = Depends(perm(POR, "incluir")), db: Session = Depends(get_db)):
    return service.carrinho(db, ctx.coligada.id, ctx.usuario.id)


@router.post("/carrinho/itens", status_code=201)
def adicionar_carrinho(dados: ItemCarrinhoIn, ctx: Contexto = Depends(perm(POR, "incluir")), db: Session = Depends(get_db)):
    service.adicionar_ao_carrinho(db, ctx.coligada.id, ctx.usuario.id, dados)
    db.commit()
    return service.carrinho(db, ctx.coligada.id, ctx.usuario.id)


@router.put("/carrinho/itens/{item_id}")
def alterar_carrinho(item_id: int, dados: QuantidadeIn, ctx: Contexto = Depends(perm(POR, "incluir")),
                     db: Session = Depends(get_db)):
    from datetime import datetime
    i = service.item_do_carrinho(db, ctx.coligada.id, ctx.usuario.id, item_id)
    i.quantidade, i.atualizado_em = dados.quantidade, datetime.now()
    if dados.observacao is not None:
        i.observacao = dados.observacao
    db.commit()
    return service.carrinho(db, ctx.coligada.id, ctx.usuario.id)


@router.delete("/carrinho/itens/{item_id}")
def remover_carrinho(item_id: int, ctx: Contexto = Depends(perm(POR, "incluir")), db: Session = Depends(get_db)):
    db.delete(service.item_do_carrinho(db, ctx.coligada.id, ctx.usuario.id, item_id))
    db.commit()
    return service.carrinho(db, ctx.coligada.id, ctx.usuario.id)


@router.delete("/carrinho")
def esvaziar_carrinho(ctx: Contexto = Depends(perm(POR, "incluir")), db: Session = Depends(get_db)):
    n = service.esvaziar_carrinho(db, ctx.coligada.id, ctx.usuario.id)
    db.commit()
    return {"removidos": n}


@router.post("/carrinho/finalizar", status_code=201)
def finalizar_carrinho(dados: FinalizarCarrinhoIn, ctx: Contexto = Depends(perm(POR, "incluir")), db: Session = Depends(get_db)):
    cab = dados.model_dump(exclude={"enviar"})
    s = service.finalizar_carrinho(db, ctx.coligada.id, ctx.exigir_filial(), ctx.usuario.id, cab)
    if dados.enviar:
        service.enviar(db, s, ctx.usuario.id)
    db.commit()
    db.refresh(s)
    return _out(s, detalhe=True)


@router.get("/solicitacoes")
def listar(minhas: bool = True, estado: str | None = None, tipo: str | None = None,
           limit: int = Query(200, le=2000), ctx: Contexto = Depends(perm(POR, "consultar")),
           db: Session = Depends(get_db)):
    stmt = select(Solicitacao).where(Solicitacao.coligada_id == ctx.coligada.id)
    if minhas:
        stmt = stmt.where(Solicitacao.solicitante_id == ctx.usuario.id)
    if estado:
        stmt = stmt.where(Solicitacao.estado == estado.upper())
    if tipo:
        stmt = stmt.where(Solicitacao.tipo == tipo.upper())
    solicitacoes = list(db.scalars(stmt.order_by(Solicitacao.id.desc()).limit(limit)))
    for s in solicitacoes:
        service.sincronizar_aprovacao(db, s)
    db.commit()
    return [_out(s) for s in solicitacoes]


@router.get("/solicitacoes/{id}")
def obter(id: int, ctx: Contexto = Depends(perm(POR, "consultar")), db: Session = Depends(get_db)):
    s = service.sincronizar_aprovacao(db, _solicitacao(db, id, ctx))
    db.commit()
    return _out(s, detalhe=True)


@router.get("/solicitacoes/{id}/acompanhamento")
def acompanhamento(id: int, ctx: Contexto = Depends(perm(POR, "consultar")), db: Session = Depends(get_db)):
    """A linha do tempo completa: aprovação, cotação, pedido, entrega, título e pagamento."""
    s = _solicitacao(db, id, ctx)
    linha = service.timeline(db, s)
    db.commit()
    return {"solicitacao": _out(s), "timeline": linha}


@router.post("/solicitacoes", status_code=201)
def criar(dados: SolicitacaoIn, ctx: Contexto = Depends(perm(POR, "incluir")),
          db: Session = Depends(get_db)):
    s = service.salvar(db, coligada_id=ctx.coligada.id, filial=ctx.exigir_filial(), dados=dados,
                       usuario_id=ctx.usuario.id)
    db.commit()
    db.refresh(s)
    return _out(s, detalhe=True)


@router.put("/solicitacoes/{id}")
def atualizar(id: int, dados: SolicitacaoIn, ctx: Contexto = Depends(perm(POR, "alterar")),
              db: Session = Depends(get_db)):
    s = _solicitacao(db, id, ctx, exigir_dono=True)
    s = service.salvar(db, coligada_id=ctx.coligada.id, filial=ctx.exigir_filial(), dados=dados,
                       usuario_id=ctx.usuario.id, s=s)
    db.commit()
    db.refresh(s)
    return _out(s, detalhe=True)


@router.post("/solicitacoes/{id}/enviar")
def enviar(id: int, ctx: Contexto = Depends(perm(POR, "enviar")), db: Session = Depends(get_db)):
    """Envia para aprovação: valida, consulta o estoque e identifica a alçada."""
    s = _solicitacao(db, id, ctx, exigir_dono=True)
    resultado = service.enviar(db, s, ctx.usuario.id)
    db.commit()
    db.refresh(s)
    return {**resultado, "solicitacao": _out(s, detalhe=True)}


@router.post("/solicitacoes/{id}/atender-estoque")
def atender_estoque(id: int, local_id: int, ctx: Contexto = Depends(perm(POR, "alterar")),
                    db: Session = Depends(get_db)):
    """Atende pelo almoxarifado, sem gerar compra."""
    s = service.atender_por_estoque(db, _solicitacao(db, id, ctx), local_id, ctx.usuario.id)
    db.commit()
    db.refresh(s)
    return _out(s, detalhe=True)


@router.post("/solicitacoes/{id}/gerar-requisicao", status_code=201)
def gerar_requisicao(id: int, ctx: Contexto = Depends(perm(POR, "alterar")),
                     db: Session = Depends(get_db)):
    req = service.gerar_requisicao(db, _solicitacao(db, id, ctx), ctx.usuario.id)
    db.commit()
    return {"requisicao_id": req.id, "numero": req.numero, "status": req.status,
            "valor_estimado": req.valor_estimado}


@router.post("/solicitacoes/{id}/gerar-titulo", status_code=201)
def gerar_titulo(id: int, dados: GerarTituloIn, ctx: Contexto = Depends(perm(POR, "alterar")),
                 db: Session = Depends(get_db)):
    titulo = service.gerar_titulo(db, _solicitacao(db, id, ctx), ctx.usuario.id, dados.parceiro_id,
                                  dados.vencimento)
    db.commit()
    return {"titulo_id": titulo.id, "numero": titulo.numero, "parcela": titulo.parcela,
            "vencimento": titulo.vencimento, "valor": titulo.valor, "status": titulo.status}


@router.post("/solicitacoes/{id}/recebimento", status_code=201)
def confirmar_recebimento(id: int, dados: RecebimentoIn, ctx: Contexto = Depends(perm(POR, "receber")),
                          db: Session = Depends(get_db)):
    """ERP-0035: confere quantidade entregue, aceita e avariada; divergência exige observação."""
    s = _solicitacao(db, id, ctx)
    confirmacao = service.confirmar_recebimento(db, s, dados, ctx.usuario.id)
    db.commit()
    db.refresh(s)
    return {"confirmacao_id": confirmacao.id, "resultado": confirmacao.resultado,
            "solicitacao": _out(s, detalhe=True)}


@router.post("/solicitacoes/{id}/cancelar")
def cancelar(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(POR, "cancelar")),
             db: Session = Depends(get_db)):
    s = service.cancelar(db, _solicitacao(db, id, ctx, exigir_dono=True), dados.motivo, ctx.usuario.id)
    db.commit()
    db.refresh(s)
    return _out(s, detalhe=True)
