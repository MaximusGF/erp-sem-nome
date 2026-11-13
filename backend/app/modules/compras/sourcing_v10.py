"""Versão de critérios da RFQ e plano da categoria (V10 pacote A — V10-CPR-01).

- Mudar a especificação/condições/pesos de uma RFQ já enviada gera nova versão (`rfq.criteria_version`), guarda a
  anterior (`cmp_rfq_versoes_v10`), reabre o convite dos que já tinham respondido e invalida as propostas da versão
  anterior (situação SUBSTITUIDA): preço cotado sobre outra especificação não pode ganhar o mapa.
- A categoria ganha plano: risco, tipo de estratégia e revisão periódica; `revisoes-vencidas` alimenta o painel.
"""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.compras import service as base
from app.modules.compras.models import Cotacao
from app.modules.compras.models_p2p import CategoriaCompra, Rfq
from app.modules.seguranca.service import Contexto, perm

RFQ, CAT = "CMP_RFQ", "CMP_CATEGORIAS"


class RfqVersao(Timestamped, Base):
    __tablename__ = "cmp_rfq_versoes_v10"

    rfq_id: Mapped[int] = mapped_column(ForeignKey("cmp_rfqs.id", ondelete="CASCADE"), index=True)
    versao: Mapped[int]
    especificacao_tecnica: Mapped[str] = mapped_column(Text)
    condicoes_comerciais: Mapped[str | None] = mapped_column(Text)
    pesos: Mapped[str] = mapped_column(String(30))  # preço/prazo/qualidade
    motivo: Mapped[str | None] = mapped_column(String(255))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    propostas_invalidadas: Mapped[int] = mapped_column(default=0)


def alterar_criterios(db: Session, rfq: Rfq, dados, usuario_id: int) -> Rfq:
    if rfq.status not in ("ENVIADA", "EM_NEGOCIACAO"):
        raise RegraNegocio("Só RFQ enviada (em andamento) tem critérios versionados; em rascunho edite direto")
    novos = {"especificacao_tecnica": dados.especificacao_tecnica, "condicoes_comerciais": dados.condicoes_comerciais,
             "peso_preco": dados.peso_preco, "peso_prazo": dados.peso_prazo, "peso_qualidade": dados.peso_qualidade}
    novos = {k: v for k, v in novos.items() if v is not None and v != getattr(rfq, k)}
    if not novos:
        raise RegraNegocio("Nada mudou nos critérios")
    pesos = (novos.get("peso_preco", rfq.peso_preco), novos.get("peso_prazo", rfq.peso_prazo),
             novos.get("peso_qualidade", rfq.peso_qualidade))
    if sum(pesos) != 100:
        raise RegraNegocio("Os pesos de preço, prazo e qualidade devem somar 100")
    invalidadas = list(db.scalars(select(Cotacao).where(Cotacao.rfq_id == rfq.id, Cotacao.situacao == "VALIDA")))
    db.add(RfqVersao(rfq_id=rfq.id, versao=rfq.criteria_version, especificacao_tecnica=rfq.especificacao_tecnica,
                     condicoes_comerciais=rfq.condicoes_comerciais,
                     pesos=f"{rfq.peso_preco}/{rfq.peso_prazo}/{rfq.peso_qualidade}", motivo=dados.motivo,
                     usuario_id=usuario_id, propostas_invalidadas=len(invalidadas)))
    for k, v in novos.items():
        setattr(rfq, k, v)
    rfq.criteria_version += 1
    for c in invalidadas:
        c.situacao = "SUBSTITUIDA"
    for conv in rfq.convidados:
        if conv.status_resposta in ("RESPONDIDA", "CONVIDADO"):
            conv.status_resposta, conv.data_convite = "CONVIDADO", date.today()
    if rfq.status == "EM_NEGOCIACAO":
        rfq.status = "ENVIADA"
    base.evento(db, "RFQ", rfq.id, f"Critérios alterados (versão {rfq.criteria_version})",
                f"{dados.motivo}. {len(invalidadas)} proposta(s) da versão anterior invalidada(s); "
                f"{len(rfq.convidados)} convidado(s) reconvidado(s)", filial_id=rfq.filial_id,
                requisicao_id=rfq.requisicao_id, usuario_id=usuario_id)
    db.flush()
    return rfq


router = APIRouter(prefix="/compras", tags=["Compras — critérios da RFQ e plano da categoria (V10)"])


class CriteriosIn(BaseModel):
    motivo: str = Field(min_length=10, max_length=255)
    especificacao_tecnica: str | None = Field(default=None, min_length=5, max_length=8000)
    condicoes_comerciais: str | None = Field(default=None, max_length=8000)
    peso_preco: int | None = Field(default=None, ge=0, le=100)
    peso_prazo: int | None = Field(default=None, ge=0, le=100)
    peso_qualidade: int | None = Field(default=None, ge=0, le=100)


def _rfq(db: Session, ctx: Contexto, id: int) -> Rfq:
    r = db.get(Rfq, id)
    if r is None or r.filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise HTTPException(404, "RFQ não encontrada")
    return r


@router.post("/rfqs/{id}/criterios")
def alterar_rota(id: int, dados: CriteriosIn, ctx: Contexto = Depends(perm(RFQ, "alterar")),
                 db: Session = Depends(get_db)):
    r = alterar_criterios(db, _rfq(db, ctx, id), dados, ctx.usuario.id)
    db.commit()
    return {"id": r.id, "criteria_version": r.criteria_version, "status": r.status}


@router.get("/rfqs/{id}/criterios")
def versoes(id: int, ctx: Contexto = Depends(perm(RFQ, "consultar")), db: Session = Depends(get_db)):
    r = _rfq(db, ctx, id)
    hist = [{"versao": v.versao, "especificacao_tecnica": v.especificacao_tecnica, "pesos": v.pesos,
             "motivo": v.motivo, "propostas_invalidadas": v.propostas_invalidadas}
            for v in db.scalars(select(RfqVersao).where(RfqVersao.rfq_id == id).order_by(RfqVersao.versao))]
    return {"atual": r.criteria_version, "historico": hist}


class PlanoIn(BaseModel):
    risco: str = Field(pattern="^(BAIXO|MEDIO|ALTO)$")
    tipo_estrategia: str = Field(pattern="^(ROTINA|ALAVANCAGEM|GARGALO|ESTRATEGICO)$")
    revisao_dias: int = Field(ge=30, le=730)
    estrategia: str | None = Field(default=None, max_length=4000)


def _cat(db: Session, ctx: Contexto, id: int) -> CategoriaCompra:
    c = db.get(CategoriaCompra, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Categoria não encontrada")
    return c


def _plano_out(c: CategoriaCompra) -> dict:
    prox = c.ultima_revisao + timedelta(days=c.revisao_dias) if c.ultima_revisao and c.revisao_dias else None
    return {"id": c.id, "codigo": c.codigo, "nome": c.nome, "risco": c.risco, "tipo_estrategia": c.tipo_estrategia,
            "revisao_dias": c.revisao_dias, "ultima_revisao": c.ultima_revisao, "proxima_revisao": prox,
            "vencida": bool(prox and prox < date.today())}


@router.put("/categorias/{id}/plano")
def salvar_plano(id: int, dados: PlanoIn, ctx: Contexto = Depends(perm(CAT, "alterar")), db: Session = Depends(get_db)):
    c = _cat(db, ctx, id)
    c.risco, c.tipo_estrategia, c.revisao_dias = dados.risco, dados.tipo_estrategia, dados.revisao_dias
    if dados.estrategia:
        c.estrategia = dados.estrategia
    if c.ultima_revisao is None:
        c.ultima_revisao = date.today()
    db.commit()
    return _plano_out(c)


@router.post("/categorias/{id}/revisar")
def revisar(id: int, ctx: Contexto = Depends(perm(CAT, "alterar")), db: Session = Depends(get_db)):
    c = _cat(db, ctx, id)
    if not c.revisao_dias:
        raise RegraNegocio("Defina o plano da categoria (risco, estratégia e periodicidade) antes de revisar")
    c.ultima_revisao = date.today()
    db.commit()
    return _plano_out(c)


@router.get("/categorias-revisoes-vencidas")
def vencidas(ctx: Contexto = Depends(perm(CAT, "consultar")), db: Session = Depends(get_db)):
    cats = db.scalars(select(CategoriaCompra).where(CategoriaCompra.coligada_id == ctx.coligada.id,
                                                    CategoriaCompra.ativo.is_(True),
                                                    CategoriaCompra.revisao_dias.is_not(None)))
    return [p for p in (_plano_out(c) for c in cats) if p["vencida"]]
