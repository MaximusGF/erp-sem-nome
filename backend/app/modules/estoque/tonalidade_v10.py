"""Tonalidade/calibre do lote e amostra de showroom ligada ao saldo (V10 pacote A — V10-EST-05).

- `est_lotes.tonalidade/calibre`: produto que rastreia tonalidade (cadastro do produto) só vende lote com os dois
  informados, e a separação sai de um único tom/calibre (`nucleo.sugerir_fefo`). Informar calibre diferente do de outro
  lote do mesmo tom bloqueia o lote para conferência (nunca mistura calibres no mesmo tom).
- Amostra de showroom (`est_amostras_v10`): peça emprestada/exposta gera uma reserva do produto/lote/local que tira a
  quantidade do disponível; a devolução libera a reserva. Peça em empréstimo não pode ser vendida.
"""
from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, Numeric, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.estoque import wms
from app.modules.estoque.models import LocalEstoque
from app.modules.estoque.models_wms import Lote, Reserva
from app.modules.estoque.schemas_wms import ReservaIn, ReservaItemIn
from app.modules.seguranca.service import Contexto, perm

LOTES, RESERVAS = "EST_LOTES", "EST_RESERVAS"


class AmostraShowroom(Timestamped, Base):
    __tablename__ = "est_amostras_v10"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("est_lotes.id"))
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    reserva_id: Mapped[int | None] = mapped_column(ForeignKey("est_reservas.id"))
    responsavel: Mapped[str] = mapped_column(String(80))
    devolucao_prevista: Mapped[date | None]
    status: Mapped[str] = mapped_column(String(10), default="EMPRESTADA", index=True)  # EMPRESTADA | DEVOLVIDA
    devolvida_em: Mapped[datetime | None]


def definir_tonalidade(db: Session, lote: Lote, tonalidade: str, calibre: str) -> Lote:
    t, c = tonalidade.strip().upper(), calibre.strip().upper()
    if not t or not c:
        raise RegraNegocio("Informe tonalidade e calibre do lote")
    outro = db.scalar(select(Lote).where(Lote.produto_id == lote.produto_id, Lote.id != lote.id,
                                         Lote.tonalidade == t, Lote.calibre != c, Lote.calibre.is_not(None)))
    lote.tonalidade, lote.calibre = t, c
    if outro is not None and lote.status == "LIBERADO":
        lote.status = "BLOQUEADO"
        lote.motivo_bloqueio = (f"Calibre {c} diverge do calibre {outro.calibre} do lote {outro.numero} "
                                f"no mesmo tom {t}: conferir")[:255]
    db.flush()
    return lote


def emprestar(db: Session, filial, dados, usuario_id: int) -> AmostraShowroom:
    local = wms.local_valido(db, dados.local_id, [filial.id])
    r = wms.criar_reserva(db, filial, ReservaIn(
        origem_tipo="MANUAL", local_id=local.id, documento_ref=f"Amostra showroom: {dados.responsavel}"[:80],
        data_expiracao=dados.devolucao_prevista, liberacao_automatica=False,
        itens=[ReservaItemIn(produto_id=dados.produto_id, quantidade=dados.quantidade, lote_id=dados.lote_id)]),
        usuario_id, origem_tipo="MANUAL")
    if any(i.quantidade < dados.quantidade for i in r.itens):
        raise RegraNegocio("Saldo disponível insuficiente para retirar a amostra do estoque")
    a = AmostraShowroom(filial_id=filial.id, produto_id=dados.produto_id, lote_id=dados.lote_id, local_id=local.id,
                        quantidade=dados.quantidade, reserva_id=r.id, responsavel=dados.responsavel,
                        devolucao_prevista=dados.devolucao_prevista)
    db.add(a)
    db.flush()
    return a


def devolver(db: Session, a: AmostraShowroom, usuario_id: int) -> AmostraShowroom:
    if a.status != "EMPRESTADA":
        raise RegraNegocio("Amostra já devolvida")
    r = db.get(Reserva, a.reserva_id)
    if r is not None and r.status == "ATIVA":
        wms.liberar_reserva(db, r, "Amostra devolvida ao estoque", usuario_id)
    a.status, a.devolvida_em = "DEVOLVIDA", datetime.now()
    db.flush()
    return a


router = APIRouter(prefix="/estoque", tags=["Estoque — tonalidade e amostras (V10)"])


class TomIn(BaseModel):
    tonalidade: str = Field(min_length=1, max_length=20)
    calibre: str = Field(min_length=1, max_length=20)


@router.put("/lotes/{id}/tonalidade")
def tonalidade_rota(id: int, dados: TomIn, ctx: Contexto = Depends(perm(LOTES, "alterar")),
                    db: Session = Depends(get_db)):
    lote = db.get(Lote, id)
    if lote is None or lote.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Lote não encontrado")
    definir_tonalidade(db, lote, dados.tonalidade, dados.calibre)
    db.commit()
    return {"id": lote.id, "numero": lote.numero, "tonalidade": lote.tonalidade, "calibre": lote.calibre,
            "status": lote.status, "motivo_bloqueio": lote.motivo_bloqueio}


class AmostraIn(BaseModel):
    produto_id: int
    lote_id: int | None = None
    local_id: int
    quantidade: Decimal = Field(gt=0)
    responsavel: str = Field(min_length=3, max_length=80)
    devolucao_prevista: date | None = None


def _out(a: AmostraShowroom) -> dict:
    return {c.key: getattr(a, c.key) for c in a.__table__.columns}


@router.post("/amostras-showroom", status_code=201)
def emprestar_rota(dados: AmostraIn, ctx: Contexto = Depends(perm(RESERVAS, "incluir")),
                   db: Session = Depends(get_db)):
    a = emprestar(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _out(a)


@router.get("/amostras-showroom")
def listar(status: str | None = None, ctx: Contexto = Depends(perm(RESERVAS, "consultar")),
           db: Session = Depends(get_db)):
    st = select(AmostraShowroom).where(AmostraShowroom.filial_id.in_(ctx.filiais_ids))
    if status:
        st = st.where(AmostraShowroom.status == status.upper())
    return [_out(a) for a in db.scalars(st.order_by(AmostraShowroom.id.desc()).limit(200))]


@router.post("/amostras-showroom/{id}/devolver")
def devolver_rota(id: int, ctx: Contexto = Depends(perm(RESERVAS, "liberar")), db: Session = Depends(get_db)):
    a = db.get(AmostraShowroom, id)
    if a is None or a.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Amostra não encontrada")
    devolver(db, a, ctx.usuario.id)
    db.commit()
    return _out(a)
