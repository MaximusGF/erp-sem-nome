"""Piloto de fornecedor: compra experimental limitada antes da homologação plena (V10 pacote A — V10-CPR-04).

- Estado `PILOTO` no ciclo do fornecedor (a partir de EM_ANALISE) com teto de valor por OC e número máximo de OCs.
- A OC acima do teto, ou além do número de OCs, é recusada (`conferir_oc`, chamado na emissão da OC).
- Enquanto está em piloto, a qualificação não pode ser aprovada para homologação plena; o piloto só é concluído
  quando há scorecard PUBLICADO com nota calculada no período do piloto — aí o ciclo volta para EM_ANALISE e a
  aprovação segue o caminho de sempre.
"""
from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, Numeric, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.compras.fornecedor_ciclo import CicloFornecedor, RECURSO, Scorecard, _c, _hist, texto
from app.modules.seguranca.service import Contexto, perm


class PilotoFornecedor(Timestamped, Base):
    __tablename__ = "cmp_pilotos_fornecedor_v10"

    ciclo_id: Mapped[int] = mapped_column(ForeignKey("cmp_ciclos_fornecedor.id"), index=True)
    teto_valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    max_ocs: Mapped[int]
    ocs_emitidas: Mapped[int] = mapped_column(default=0)
    inicio: Mapped[date]
    status: Mapped[str] = mapped_column(String(10), default="ATIVO")  # ATIVO | CONCLUIDO
    parecer: Mapped[str | None] = mapped_column(String(500))
    concluido_em: Mapped[datetime | None]


def piloto_ativo(db: Session, fornecedor_id: int, coligada_id: int) -> PilotoFornecedor | None:
    return db.scalar(select(PilotoFornecedor).join(CicloFornecedor, CicloFornecedor.id == PilotoFornecedor.ciclo_id)
                     .where(CicloFornecedor.fornecedor_id == fornecedor_id, CicloFornecedor.coligada_id == coligada_id,
                            CicloFornecedor.estado == "PILOTO", PilotoFornecedor.status == "ATIVO"))


def conferir_oc(db: Session, fornecedor_id: int, coligada_id: int, valor: Decimal) -> None:
    """Chamada na emissão da OC: fornecedor em piloto respeita teto de valor e número de OCs; conta a OC."""
    p = piloto_ativo(db, fornecedor_id, coligada_id)
    if p is None:
        return
    if valor > p.teto_valor:
        raise RegraNegocio(f"Fornecedor em piloto: OC de {valor:.2f} excede o teto de {p.teto_valor:.2f} do piloto")
    if p.ocs_emitidas >= p.max_ocs:
        raise RegraNegocio(f"Fornecedor em piloto: limite de {p.max_ocs} OC(s) do piloto já utilizado — "
                           "conclua o piloto com o scorecard para seguir")
    p.ocs_emitidas += 1


def iniciar(db: Session, ctx, c: CicloFornecedor, teto: Decimal, max_ocs: int) -> PilotoFornecedor:
    if c.estado != "EM_ANALISE":
        raise RegraNegocio("O piloto começa com o fornecedor em análise (documentos revisados, antes da homologação)")
    if teto <= 0 or max_ocs < 1:
        raise RegraNegocio("Informe o teto de valor e o número de OCs do piloto")
    c.estado = "PILOTO"
    p = PilotoFornecedor(ciclo_id=c.id, teto_valor=teto, max_ocs=max_ocs, inicio=date.today())
    db.add(p)
    _hist(c, ctx.usuario.id, "PILOTO_INICIADO", f"teto {teto}, até {max_ocs} OC(s)")
    db.flush()
    return p


def concluir(db: Session, ctx, c: CicloFornecedor, parecer: str) -> PilotoFornecedor:
    p = db.scalar(select(PilotoFornecedor).where(PilotoFornecedor.ciclo_id == c.id, PilotoFornecedor.status == "ATIVO"))
    if c.estado != "PILOTO" or p is None:
        raise RegraNegocio("Fornecedor não está em piloto")
    base = db.scalar(select(func.count(Scorecard.id)).where(
        Scorecard.ciclo_id == c.id, Scorecard.estado == "PUBLICADO", Scorecard.nota.is_not(None)))
    if not base:
        raise RegraNegocio("Conclusão do piloto exige scorecard publicado com base (nota calculada) do período do piloto")
    p.status, p.parecer, p.concluido_em = "CONCLUIDO", texto(parecer, "Parecer do piloto", 15)[:500], datetime.now()
    c.estado = "EM_ANALISE"
    _hist(c, ctx.usuario.id, "PILOTO_CONCLUIDO", p.parecer[:200])
    db.flush()
    return p


router = APIRouter(prefix="/compras/fornecedores-ciclo", tags=["Compras — piloto de fornecedor (V10)"])


class PilotoIn(BaseModel):
    teto_valor: Decimal = Field(gt=0, le=100_000_000)
    max_ocs: int = Field(ge=1, le=20)


class ConcluirIn(BaseModel):
    parecer: str = Field(min_length=1, max_length=500)


def _out(p: PilotoFornecedor) -> dict:
    return {"id": p.id, "ciclo_id": p.ciclo_id, "teto_valor": p.teto_valor, "max_ocs": p.max_ocs,
            "ocs_emitidas": p.ocs_emitidas, "status": p.status, "inicio": p.inicio, "parecer": p.parecer}


@router.post("/{id}/piloto", status_code=201)
def iniciar_rota(id: int, dados: PilotoIn, ctx: Contexto = Depends(perm(RECURSO, "avaliar")),
                 db: Session = Depends(get_db)):
    p = iniciar(db, ctx, _c(db, ctx, id), dados.teto_valor, dados.max_ocs)
    db.commit()
    return _out(p)


@router.get("/{id}/piloto")
def obter_rota(id: int, ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    _c(db, ctx, id)
    return [_out(p) for p in db.scalars(select(PilotoFornecedor).where(PilotoFornecedor.ciclo_id == id)
                                        .order_by(PilotoFornecedor.id))]


@router.post("/{id}/piloto/concluir")
def concluir_rota(id: int, dados: ConcluirIn, ctx: Contexto = Depends(perm(RECURSO, "aprovar")),
                  db: Session = Depends(get_db)):
    p = concluir(db, ctx, _c(db, ctx, id), dados.parecer)
    db.commit()
    return _out(p)
