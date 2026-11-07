"""Crédito (v5 IJPN-08-03): o limite não se eleva sozinho e ninguém aprova a própria exceção.

- Aumento do limite geral do cliente só por **solicitação** decidida por outra pessoa (redução é direta);
- **Exceção de crédito** para um valor, com validade, pedida por um e aprovada por outro; consumida uma vez pela
  análise de crédito quando o motivo de bloqueio é limite/vencidos;
- quem solicitou não decide; o cadastro do parceiro recusa subir o limite por edição direta.
"""
from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, get_db
from app.modules.cadastros.models import Parceiro
from app.modules.core.models import Usuario
from app.modules.seguranca.service import Contexto, perm

RECURSO = "CAD_CREDITO"


class SolicitacaoLimite(Base):
    __tablename__ = "fin_solicitacoes_limite"

    id: Mapped[int] = mapped_column(primary_key=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    limite_atual: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    limite_novo: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    justificativa: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(9), default="PENDENTE")  # PENDENTE | APROVADA | RECUSADA
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    decidido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    parecer: Mapped[str | None] = mapped_column(Text)
    criada_em: Mapped[datetime] = mapped_column(DateTime)
    decidida_em: Mapped[datetime | None] = mapped_column(DateTime)


class ExcecaoCredito(Base):
    __tablename__ = "fin_excecoes_credito"

    id: Mapped[int] = mapped_column(primary_key=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    validade: Mapped[date] = mapped_column(Date)
    motivo: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(9), default="PENDENTE")  # PENDENTE | APROVADA | RECUSADA | USADA
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    decidido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    usada_em: Mapped[datetime | None] = mapped_column(DateTime)
    criada_em: Mapped[datetime] = mapped_column(DateTime)


def validar_parceiro_limite(db: Session, ctx, obj: Parceiro) -> None:
    """Validador do cadastro: subir o limite por edição direta não é permitido (só por solicitação aprovada)."""
    from sqlalchemy import inspect
    hist = inspect(obj).attrs.limite_credito.history
    if obj.id is None or not hist.deleted:
        return  # cadastro novo: o limite inicial segue o processo de crédito do cadastro
    antes = Decimal(str(hist.deleted[0] or 0))
    if Decimal(str(obj.limite_credito or 0)) > antes:
        raise RegraNegocio("Aumento de limite de crédito só por solicitação aprovada por outra pessoa (Crédito → Solicitações de limite)")


def excecao_disponivel(db: Session, parceiro_id: int, valor: Decimal) -> ExcecaoCredito | None:
    return db.scalar(select(ExcecaoCredito).where(ExcecaoCredito.parceiro_id == parceiro_id, ExcecaoCredito.estado == "APROVADA",
                                                  ExcecaoCredito.validade >= date.today(), ExcecaoCredito.valor >= valor)
                     .order_by(ExcecaoCredito.valor))


router = APIRouter(prefix="/cadastros", tags=["Crédito — solicitações de limite e exceções (v5 08-03)"])


class LimiteIn(BaseModel):
    parceiro_id: int
    limite_novo: Decimal = Field(ge=0)
    justificativa: str = Field(min_length=15)


class ExcecaoIn(BaseModel):
    parceiro_id: int
    valor: Decimal = Field(gt=0)
    validade: date
    motivo: str = Field(min_length=15)


class DecisaoIn(BaseModel):
    aprovar: bool
    parecer: str = Field(min_length=10)


def _nome(db, uid):
    u = db.get(Usuario, uid) if uid else None
    return u.nome if u else None


def _parceiro(db, ctx, pid) -> Parceiro:
    p = db.get(Parceiro, pid)
    if p is None or p.coligada_id not in (None, ctx.coligada.id) or not p.eh_cliente:
        raise HTTPException(404, "Cliente não encontrado")
    return p


@router.get("/credito/solicitacoes-limite")
def listar_limites(ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    return [{"id": s.id, "parceiro_id": s.parceiro_id, "parceiro": db.get(Parceiro, s.parceiro_id).nome, "limite_atual": s.limite_atual,
             "limite_novo": s.limite_novo, "justificativa": s.justificativa, "estado": s.estado, "solicitante": _nome(db, s.solicitante_id),
             "solicitante_id": s.solicitante_id, "decidido_por": _nome(db, s.decidido_por_id), "parecer": s.parecer, "criada_em": s.criada_em}
            for s in db.scalars(select(SolicitacaoLimite).order_by(SolicitacaoLimite.id.desc()).limit(300))]


@router.post("/credito/solicitacoes-limite", status_code=201)
def solicitar_limite(dados: LimiteIn, ctx: Contexto = Depends(perm(RECURSO, "alterar")), db: Session = Depends(get_db)):
    p = _parceiro(db, ctx, dados.parceiro_id)
    atual = Decimal(str(p.limite_credito or 0))
    if dados.limite_novo <= atual:
        p.limite_credito = dados.limite_novo  # redução não precisa de aprovação
        db.commit()
        return {"id": None, "estado": "APLICADA", "limite_credito": p.limite_credito}
    if db.scalar(select(SolicitacaoLimite.id).where(SolicitacaoLimite.parceiro_id == p.id, SolicitacaoLimite.estado == "PENDENTE")):
        raise RegraNegocio("Já há uma solicitação de limite pendente para este cliente")
    s = SolicitacaoLimite(parceiro_id=p.id, limite_atual=atual, limite_novo=dados.limite_novo, justificativa=dados.justificativa.strip(),
                          estado="PENDENTE", solicitante_id=ctx.usuario.id, criada_em=datetime.now())
    db.add(s)
    db.commit()
    return {"id": s.id, "estado": s.estado}


@router.post("/credito/solicitacoes-limite/{id}/decidir")
def decidir_limite(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(RECURSO, "aprovar")), db: Session = Depends(get_db)):
    s = db.get(SolicitacaoLimite, id)
    if s is None:
        raise HTTPException(404, "Solicitação não encontrada")
    if s.estado != "PENDENTE":
        raise RegraNegocio("Solicitação já decidida")
    if ctx.usuario.id == s.solicitante_id:
        raise HTTPException(403, "Quem pediu o limite não o aprova")
    p = db.get(Parceiro, s.parceiro_id)
    if Decimal(str(p.limite_credito or 0)) != s.limite_atual:
        raise RegraNegocio("O limite mudou desde a solicitação: recuse e peça de novo")
    s.estado, s.decidido_por_id, s.parecer, s.decidida_em = ("APROVADA" if dados.aprovar else "RECUSADA"), ctx.usuario.id, dados.parecer.strip(), datetime.now()
    if dados.aprovar:
        p.limite_credito = s.limite_novo
    db.commit()
    return {"id": s.id, "estado": s.estado, "limite_credito": p.limite_credito}


@router.get("/credito/excecoes")
def listar_excecoes(ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    return [{"id": e.id, "parceiro_id": e.parceiro_id, "parceiro": db.get(Parceiro, e.parceiro_id).nome, "valor": e.valor, "validade": e.validade,
             "motivo": e.motivo, "estado": e.estado, "solicitante": _nome(db, e.solicitante_id), "solicitante_id": e.solicitante_id,
             "decidido_por": _nome(db, e.decidido_por_id), "usada_em": e.usada_em, "criada_em": e.criada_em}
            for e in db.scalars(select(ExcecaoCredito).order_by(ExcecaoCredito.id.desc()).limit(300))]


@router.post("/credito/excecoes", status_code=201)
def pedir_excecao(dados: ExcecaoIn, ctx: Contexto = Depends(perm(RECURSO, "incluir")), db: Session = Depends(get_db)):
    p = _parceiro(db, ctx, dados.parceiro_id)
    if dados.validade < date.today() or (dados.validade - date.today()).days > 30:
        raise RegraNegocio("Validade da exceção: de hoje até 30 dias")
    e = ExcecaoCredito(parceiro_id=p.id, valor=dados.valor, validade=dados.validade, motivo=dados.motivo.strip(), estado="PENDENTE",
                       solicitante_id=ctx.usuario.id, criada_em=datetime.now())
    db.add(e)
    db.commit()
    return {"id": e.id, "estado": e.estado}


@router.post("/credito/excecoes/{id}/decidir")
def decidir_excecao(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(RECURSO, "aprovar")), db: Session = Depends(get_db)):
    e = db.get(ExcecaoCredito, id)
    if e is None:
        raise HTTPException(404, "Exceção não encontrada")
    if e.estado != "PENDENTE":
        raise RegraNegocio("Exceção já decidida")
    if ctx.usuario.id == e.solicitante_id:
        raise HTTPException(403, "Quem pediu a exceção não a aprova")
    e.estado, e.decidido_por_id = ("APROVADA" if dados.aprovar else "RECUSADA"), ctx.usuario.id
    db.commit()
    return {"id": e.id, "estado": e.estado}
