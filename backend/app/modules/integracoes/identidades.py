"""Identidade corporativa entre sistemas (IJP One MDM-001): metadados de cada vínculo de chave externa.

- estado do vínculo PENDENTE → CONFIRMADO (exige revisor), SUSPEITO ou BLOQUEADO; nome parecido não confirma;
- confiança da associação é sinal de revisão, nunca fusão automática;
- organização externa (tenant) e empresa de origem evitam colisão entre instâncias;
- o hash da origem identifica mudança: chegou hash diferente → vínculo SUSPEITO para revisão, sem atualizar às cegas.
"""
import hashlib
import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, get_db
from app.modules.seguranca.service import Contexto, perm

ESTADOS = ("PENDENTE", "CONFIRMADO", "SUSPEITO", "BLOQUEADO")


class MetaReferencia(Base):
    __tablename__ = "int_referencias_meta"

    id: Mapped[int] = mapped_column(primary_key=True)
    referencia_id: Mapped[int] = mapped_column(ForeignKey("int_referencias_externas.id"), unique=True)
    tenant_externo: Mapped[str | None] = mapped_column(String(80))
    empresa_origem_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"))
    estado: Mapped[str] = mapped_column(String(10), default="PENDENTE")
    criterio: Mapped[str | None] = mapped_column(String(80))  # DOCUMENTO | CODIGO_LEGADO | MANUAL | NOME_SIMILAR
    confianca: Mapped[float | None] = mapped_column(Numeric(5, 4))
    verificado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    ultimo_hash: Mapped[str | None] = mapped_column(String(64))
    motivo: Mapped[str | None] = mapped_column(String(255))
    atualizado_em: Mapped[datetime] = mapped_column(DateTime)


def hash_origem(payload) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def meta_de(db: Session, referencia_id: int) -> MetaReferencia:
    m = db.scalar(select(MetaReferencia).where(MetaReferencia.referencia_id == referencia_id))
    if m is None:
        m = MetaReferencia(referencia_id=referencia_id, estado="PENDENTE", atualizado_em=datetime.now())
        db.add(m)
        db.flush()
    return m


def registrar_hash(db: Session, referencia_id: int, payload) -> str:
    """Chamado ao receber dados da origem: hash diferente do conhecido deixa o vínculo SUSPEITO (revisar antes de usar)."""
    m = meta_de(db, referencia_id)
    h = hash_origem(payload)
    if m.ultimo_hash and m.ultimo_hash != h and m.estado == "CONFIRMADO":
        m.estado, m.motivo = "SUSPEITO", "Dados da origem mudaram desde a confirmação"
    m.ultimo_hash, m.atualizado_em = h, datetime.now()
    return m.estado


router = APIRouter(prefix="/integracoes", tags=["Integrações — identidade entre sistemas (MDM-001)"])


class MetaIn(BaseModel):
    estado: str
    tenant_externo: str | None = Field(default=None, max_length=80)
    empresa_origem_id: int | None = None
    criterio: str | None = Field(default=None, max_length=80)
    confianca: float | None = Field(default=None, ge=0, le=1)
    motivo: str | None = Field(default=None, max_length=255)


@router.get("/identidades")
def listar(sistema_id: int | None = None, estado: str | None = None, ctx: Contexto = Depends(perm("INT_SISTEMAS", "consultar")),
           db: Session = Depends(get_db)):
    from app.modules.core.models import Usuario
    from app.modules.integracoes.models import ReferenciaExterna, SistemaExterno
    st = select(ReferenciaExterna, SistemaExterno).join(SistemaExterno, SistemaExterno.id == ReferenciaExterna.sistema_id)
    if sistema_id:
        st = st.where(ReferenciaExterna.sistema_id == sistema_id)
    saida = []
    for r, s in db.execute(st.order_by(ReferenciaExterna.id.desc()).limit(1000)):
        m = db.scalar(select(MetaReferencia).where(MetaReferencia.referencia_id == r.id))
        e = m.estado if m else "PENDENTE"
        if estado and e != estado:
            continue
        u = db.get(Usuario, m.verificado_por_id) if m and m.verificado_por_id else None
        saida.append({"id": r.id, "sistema": s.nome, "entidade": r.entidade, "id_externo": r.id_externo, "registro_id": r.registro_id, "estado": e,
                      "tenant_externo": m.tenant_externo if m else None, "criterio": m.criterio if m else None,
                      "confianca": float(m.confianca) if m and m.confianca is not None else None, "verificado_por": u.nome if u else None,
                      "ultimo_hash": m.ultimo_hash if m else None, "motivo": m.motivo if m else None})
    return saida


@router.put("/identidades/{id}")
def atualizar(id: int, dados: MetaIn, ctx: Contexto = Depends(perm("INT_SISTEMAS", "alterar")), db: Session = Depends(get_db)):
    from app.modules.integracoes.models import ReferenciaExterna
    r = db.get(ReferenciaExterna, id)
    if r is None:
        raise HTTPException(404, "Vínculo não encontrado")
    if dados.estado not in ESTADOS:
        raise RegraNegocio(f"Estado: {', '.join(ESTADOS)}")
    m = meta_de(db, r.id)
    if dados.estado == "CONFIRMADO":
        if (dados.criterio or m.criterio or "").upper() == "NOME_SIMILAR":
            raise RegraNegocio("Nome similar não confirma identidade: use documento, código legado ou revisão manual com evidência")
        m.verificado_por_id = ctx.usuario.id
    if dados.estado in ("SUSPEITO", "BLOQUEADO") and len((dados.motivo or "").strip()) < 10:
        raise RegraNegocio("Informe o motivo (10+ caracteres)")
    m.estado = dados.estado
    m.tenant_externo = dados.tenant_externo if dados.tenant_externo is not None else m.tenant_externo
    m.empresa_origem_id = dados.empresa_origem_id or m.empresa_origem_id
    m.criterio = (dados.criterio or m.criterio)
    m.confianca = dados.confianca if dados.confianca is not None else m.confianca
    m.motivo, m.atualizado_em = dados.motivo, datetime.now()
    db.commit()
    return {"id": r.id, "estado": m.estado}
