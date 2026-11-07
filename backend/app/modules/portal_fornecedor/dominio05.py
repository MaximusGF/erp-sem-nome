"""Portal de fornecedores — complementos da v5 domínio 05 (IJPN-05-01 a 05-07).

- 05-02: documento exigido pela categoria da compra, vencido ou ausente, impede responder RFQ e confirmar pedido
  pelo portal (política da categoria: `CategoriaCompra.documentos_exigidos`);
- 05-03: RFQ com **envelope fechado**: até a abertura autorizada (depois do prazo de resposta, ou antes com
  justificativa de quem aprova), o comprador não vê preços das propostas; o fornecedor nunca vê as dos outros;
- 05-06: contestação da NC de fornecimento e informe da correção pelo fornecedor (a alteração de preço ou
  quantidade não é feita por contestação: exige novo pedido ou aditivo);
- 05-07: indicadores só do próprio fornecedor; métrica sem base aparece como "sem base", nunca como nota inferida.
(05-01, 05-04 e 05-05 já eram atendidos: o fornecedor só pede alteração cadastral; confirmar não muda preço; aviso
de embarque não dá entrada física.)
"""
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Text, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, get_db
from app.modules.portal_cliente.contas import ContextoPortal, exigir_portal
from app.modules.seguranca.service import Contexto, perm

FOR = exigir_portal("FORNECEDOR")


class EnvelopeRfq(Base):
    __tablename__ = "cmp_rfq_envelopes"
    __table_args__ = (UniqueConstraint("rfq_id", name="uq_envelope_rfq"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    rfq_id: Mapped[int] = mapped_column(ForeignKey("cmp_rfqs.id"))
    fechado: Mapped[bool] = mapped_column(Boolean, default=True)
    aberto_em: Mapped[datetime | None] = mapped_column(DateTime)
    aberto_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    justificativa_abertura: Mapped[str | None] = mapped_column(Text)
    criado_em: Mapped[datetime] = mapped_column(DateTime)


# ---- 05-02 documentos exigidos ------------------------------------------------------------------------------

def documentos_pendentes_categoria(db: Session, fornecedor_id: int, categoria_id: int | None, hoje: date | None = None) -> list[str]:
    from app.modules.compras.models_p2p import CategoriaCompra, HomologacaoCategoria, HomologacaoDocumento
    from app.modules.compras.sourcing import documentos_da_categoria
    from app.modules.portal_fornecedor.models import DocumentoEnviado
    hoje = hoje or date.today()
    exigidos = documentos_da_categoria(db.get(CategoriaCompra, categoria_id)) if categoria_id else []
    if not exigidos:
        return []
    validos = {d.tipo.upper() for d in db.scalars(select(DocumentoEnviado).where(
        DocumentoEnviado.parceiro_id == fornecedor_id, DocumentoEnviado.status == "APROVADO")) if d.validade is None or d.validade >= hoje}
    validos |= {d.tipo.upper() for d, _ in db.execute(select(HomologacaoDocumento, HomologacaoCategoria).join(
        HomologacaoCategoria, HomologacaoCategoria.id == HomologacaoDocumento.homologacao_id).where(
        HomologacaoCategoria.fornecedor_id == fornecedor_id)) if d.status == "VALIDO" and (d.validade is None or d.validade >= hoje)}
    return [t for t in exigidos if t not in validos]


def exigir_documentos(db: Session, fornecedor_id: int, categoria_id: int | None) -> None:
    faltam = documentos_pendentes_categoria(db, fornecedor_id, categoria_id)
    if faltam:
        raise RegraNegocio("Documento exigido pela categoria vencido ou não aprovado: " + ", ".join(faltam)
                           + " — envie a versão vigente em Documentos")


# ---- 05-03 envelope fechado ---------------------------------------------------------------------------------

def envelope(db: Session, rfq_id: int) -> EnvelopeRfq | None:
    return db.scalar(select(EnvelopeRfq).where(EnvelopeRfq.rfq_id == rfq_id))


def envelope_fechado(db: Session, rfq_id: int) -> bool:
    e = envelope(db, rfq_id)
    return bool(e and e.fechado)


def mascarar_mapa(m: dict) -> dict:
    """Mapa do RFQ com envelope fechado: sem preços nem pontuação (só quem respondeu)."""
    sigilo = ("preco_base", "ipi", "frete", "credito_icms", "preco_liquido", "preco_liquido_comparado", "pontuacao", "prazo_pagamento_dias")
    m = {**m, "envelope_fechado": True, "melhor_cotacao_id": None, "menor_preco": None, "economia_potencial": None,
         "economia_sobre_estimado": None}
    m["propostas"] = [{k: (None if k in sigilo else v) for k, v in l.items()} for l in m["propostas"]]
    m["itens"] = [{**i, "menor_preco": None, "propostas": [{"cotacao_id": p["cotacao_id"], "fornecedor_id": p["fornecedor_id"]} for p in i["propostas"]]}
                  for i in m["itens"]]
    return m


# ---- API interna (comprador) ----------------------------------------------------------------------------------

router_interno = APIRouter(prefix="/compras", tags=["Compras — envelope fechado (v5 05-03)"])


class AberturaIn(BaseModel):
    justificativa: str | None = None


def _rfq(db, ctx, id):
    from app.modules.compras.models_p2p import Rfq
    r = db.get(Rfq, id)
    if r is None or r.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "RFQ não encontrada")
    return r


@router_interno.post("/rfqs/{id}/envelope-fechado")
def fechar_envelope(id: int, ctx: Contexto = Depends(perm("CMP_RFQ", "alterar")), db: Session = Depends(get_db)):
    from app.modules.compras.sourcing import propostas
    r = _rfq(db, ctx, id)
    if propostas(db, r):
        raise RegraNegocio("O envelope é fechado antes de chegar a primeira proposta")
    if envelope(db, r.id) is None:
        db.add(EnvelopeRfq(rfq_id=r.id, fechado=True, criado_em=datetime.now()))
    db.commit()
    return {"rfq_id": r.id, "envelope_fechado": True}


@router_interno.post("/rfqs/{id}/abrir-envelope")
def abrir_envelope(id: int, dados: AberturaIn, ctx: Contexto = Depends(perm("CMP_RFQ", "alterar")), db: Session = Depends(get_db)):
    r = _rfq(db, ctx, id)
    e = envelope(db, r.id)
    if e is None or not e.fechado:
        raise RegraNegocio("RFQ sem envelope fechado")
    if date.today() <= r.prazo_resposta:
        if not ctx.pode("CMP_RFQ", "aprovar") or len((dados.justificativa or "").strip()) < 20:
            raise RegraNegocio("Antes do prazo de resposta, a abertura exige quem aprova RFQ e justificativa (20+ caracteres)")
    e.fechado, e.aberto_em, e.aberto_por_id, e.justificativa_abertura = False, datetime.now(), ctx.usuario.id, (dados.justificativa or "").strip() or None
    db.commit()
    return {"rfq_id": r.id, "envelope_fechado": False, "aberto_em": e.aberto_em}


# ---- API do portal (fornecedor) -----------------------------------------------------------------------------

router_portal = APIRouter(prefix="/portal-fornecedor", tags=["Portal de fornecedores — NC e indicadores (v5 05-06/05-07)"])


class AcaoNcPortalIn(BaseModel):
    versao: int
    texto: str = Field(min_length=15)


@router_portal.get("/nao-conformidades")
def minhas_nc(ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    from app.modules.compras.dominio04 import NcFornecimento, nc_saida
    return [nc_saida(db, n, para_fornecedor=True) for n in db.scalars(select(NcFornecimento).where(
        NcFornecimento.fornecedor_id == ctx.parceiro.id).order_by(NcFornecimento.id.desc()).limit(300))]


@router_portal.post("/nao-conformidades/{id}/{acao}")
def agir_nc(id: int, acao: str, dados: AcaoNcPortalIn, ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    from app.modules.compras.dominio04 import NcFornecimento, agir_nc as agir, nc_saida
    n = db.get(NcFornecimento, id)
    if n is None or n.fornecedor_id != ctx.parceiro.id:
        raise HTTPException(404, "Não conformidade não encontrada")
    if dados.versao != n.versao:
        raise HTTPException(409, "A não conformidade foi atualizada: recarregue")
    if acao not in ("contestar", "informar-correcao"):
        raise HTTPException(403, "Ação não permitida ao fornecedor")
    agir(db, n, acao, dados, 0, f"Fornecedor ({ctx.conta.email})", pelo_fornecedor=True)
    db.commit()
    return nc_saida(db, n, para_fornecedor=True)


@router_portal.get("/indicadores")
def meus_indicadores(ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    """Só os scorecards publicados do próprio fornecedor; métrica sem base aparece como tal (sem nota inferida)."""
    from app.modules.compras.fornecedor_ciclo import CicloFornecedor, Scorecard
    from app.modules.compras.dominio04 import NcFornecimento
    saida = []
    for s, _c in db.execute(select(Scorecard, CicloFornecedor).join(CicloFornecedor, CicloFornecedor.id == Scorecard.ciclo_id)
                            .where(CicloFornecedor.fornecedor_id == ctx.parceiro.id, Scorecard.estado.in_(("PUBLICADO", "SEM_BASE")))
                            .order_by(Scorecard.periodo_fim.desc())):
        saida.append({"periodo_inicio": s.periodo_inicio, "periodo_fim": s.periodo_fim, "regra": s.regra_numero, "estado": s.estado,
                      "nota": s.nota if s.estado == "PUBLICADO" else None,
                      "metricas": [{"indicador": m.get("indicador"), "resultado": m.get("resultado"), "peso": m.get("peso"),
                                    "formula": m.get("formula"), "base": m.get("base"),
                                    "sem_base": m.get("resultado") is None} for m in (s.metricas or [])]})
    abertas = db.scalars(select(NcFornecimento).where(NcFornecimento.fornecedor_id == ctx.parceiro.id, NcFornecimento.estado != "ENCERRADA")).all()
    return {"scorecards": saida, "nao_conformidades_abertas": len(abertas),
            "observacao": "Indicadores calculados só com os seus fornecimentos; nada de outros fornecedores é exibido."}
