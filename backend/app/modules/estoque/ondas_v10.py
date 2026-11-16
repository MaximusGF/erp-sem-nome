"""Onda de separação, tarefas por operador e dupla conferência do volume (V10 pacote A — AUT-024 e V10-EST-04).

- Onda (`est_ondas_v10`): agrupa pedidos liberados de uma mesma rota/data de entrega. Cada pedido vira a separação de
  sempre (`operacoes.criar_separacao`: reserva transacional e FEFO). Pedido sem saldo disponível para todos os itens
  fica FORA da onda (com o motivo) — nunca entra parcial nem derruba os demais. Lote em quarentena/bloqueado já fica
  fora do disponível e do plano FEFO.
- Distribuição: as linhas da onda viram tarefas (`est_onda_tarefas_v10`) ordenadas pelo endereço (sequência de rota
  e código) e repartidas em blocos contíguos entre os operadores informados; a coleta registra por leitura do código
  do endereço/produto (`/ondas/tarefas/{id}/coletar`).
- Dupla conferência: volume de expedição que nasceu de uma onda só fecha o packing depois de conferido, por leitura do
  identificador do volume, por usuário diferente de quem separou as linhas.
"""
from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, Numeric, String, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.estoque import operacoes
from app.modules.estoque import service as estoque
from app.modules.estoque.leitura_v10 import endereco_por_leitura, produto_por_leitura
from app.modules.estoque.models_wms import (
    Endereco, Expedicao, ExpedicaoVolume, Separacao, SeparacaoLinha,
)
from app.modules.estoque.schemas_wms import ColetaIn
from app.modules.seguranca.service import Contexto, perm

SEP, EXP = "EST_SEPARACAO", "EST_EXPEDICAO"


class Onda(Timestamped, Base):
    __tablename__ = "est_ondas_v10"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    rota: Mapped[str] = mapped_column(String(60))
    data_entrega: Mapped[date]
    prioridade: Mapped[int] = mapped_column(default=3)
    status: Mapped[str] = mapped_column(String(12), default="ABERTA", index=True)  # ABERTA | DISTRIBUIDA
    fora: Mapped[str | None] = mapped_column(String(1000))  # pedidos que ficaram fora e por quê
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class OndaSeparacao(Base):
    __tablename__ = "est_onda_separacoes_v10"
    __table_args__ = (UniqueConstraint("separacao_id", name="uq_onda_separacao"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    onda_id: Mapped[int] = mapped_column(ForeignKey("est_ondas_v10.id", ondelete="CASCADE"), index=True)
    separacao_id: Mapped[int] = mapped_column(ForeignKey("est_separacoes.id"))


class OndaTarefa(Base):
    __tablename__ = "est_onda_tarefas_v10"

    id: Mapped[int] = mapped_column(primary_key=True)
    onda_id: Mapped[int] = mapped_column(ForeignKey("est_ondas_v10.id", ondelete="CASCADE"), index=True)
    linha_id: Mapped[int] = mapped_column(ForeignKey("est_separacao_linhas.id"), unique=True)
    operador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    ordem: Mapped[int] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | COLETADA


class ConferenciaVolume(Base):
    __tablename__ = "est_volume_conferencias_v10"

    id: Mapped[int] = mapped_column(primary_key=True)
    volume_id: Mapped[int] = mapped_column(ForeignKey("est_expedicao_volumes.id", ondelete="CASCADE"), unique=True)
    conferente_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    conferido_em: Mapped[datetime] = mapped_column(default=datetime.now)


# ---- onda ---------------------------------------------------------------------------------------

def _falta(db: Session, mov, local_id: int) -> str | None:
    from app.modules.cadastros.models import Produto
    for it in mov.itens:
        faltante = it.quantidade - (it.quantidade_atendida or Decimal(0))
        produto = db.get(Produto, it.produto_id)
        if faltante > 0 and produto.controla_estoque:
            disp = estoque.quantidade_disponivel(db, it.produto_id, local_id, movimentos={mov.id})
            if disp < faltante:
                return f"{produto.codigo}: disponível {disp.normalize()} de {faltante.normalize()}"
    return None


def gerar_onda(db: Session, filial, dados, usuario_id: int) -> tuple[Onda, list[dict]]:
    from app.modules.core.service import proximo_numero
    from app.modules.movimentos.models import Movimento
    if dados.data_entrega < date.today():
        raise RegraNegocio("Data de entrega da onda no passado")
    onda = Onda(filial_id=filial.id, numero=proximo_numero(db, filial.id, "EST-ONDA"), rota=dados.rota.strip(),
                data_entrega=dados.data_entrega, prioridade=dados.prioridade, usuario_id=usuario_id)
    db.add(onda)
    db.flush()
    fora, dentro = [], 0
    for mid in dict.fromkeys(dados.movimento_ids):
        mov = db.get(Movimento, mid)
        if mov is None or mov.filial_id != filial.id:
            fora.append({"movimento_id": mid, "motivo": "Pedido não encontrado na filial"})
            continue
        local_id = mov.local_id
        if not local_id:
            fora.append({"movimento_id": mid, "motivo": "Pedido sem local de separação"})
            continue
        falta = _falta(db, mov, local_id)
        if falta:
            fora.append({"movimento_id": mid, "motivo": f"Sem saldo — {falta}"})
            continue
        try:
            with db.begin_nested():
                sep = operacoes.criar_separacao(db, filial, SimpleNamespace(
                    origem_tipo="PEDIDO_VENDA", movimento_id=mid, reserva_id=None, documento_ref=None,
                    local_id=None, prioridade=dados.prioridade, operador_id=None, linhas=[]), usuario_id)
                db.add(OndaSeparacao(onda_id=onda.id, separacao_id=sep.id))
                db.flush()
            dentro += 1
        except RegraNegocio as e:
            fora.append({"movimento_id": mid, "motivo": str(e)})
    if not dentro:
        raise RegraNegocio("Nenhum pedido pôde entrar na onda: " + "; ".join(f["motivo"] for f in fora))
    onda.fora = "; ".join(f"pedido {f['movimento_id']}: {f['motivo']}" for f in fora)[:1000] or None
    db.flush()
    return onda, fora


def _linhas(db: Session, onda: Onda) -> list[SeparacaoLinha]:
    ids = list(db.scalars(select(OndaSeparacao.separacao_id).where(OndaSeparacao.onda_id == onda.id)))
    return list(db.scalars(select(SeparacaoLinha).where(SeparacaoLinha.separacao_id.in_(ids))
                           .order_by(SeparacaoLinha.id)))


def distribuir(db: Session, onda: Onda, operadores: list[int]) -> list[OndaTarefa]:
    if onda.status != "ABERTA":
        raise RegraNegocio("Onda já distribuída")
    ops = list(dict.fromkeys(operadores))
    if not ops:
        raise RegraNegocio("Informe ao menos um operador")

    def chave(l: SeparacaoLinha):
        e = db.get(Endereco, l.endereco_id) if l.endereco_id else None
        return (e is None, (e.sequencia_rota is None, e.sequencia_rota or 0, e.codigo) if e else (True, 0, ""))

    linhas = sorted(_linhas(db, onda), key=chave)
    bloco = -(-len(linhas) // len(ops)) if linhas else 1
    tarefas = []
    for n, l in enumerate(linhas):
        t = OndaTarefa(onda_id=onda.id, linha_id=l.id, operador_id=ops[min(n // bloco, len(ops) - 1)], ordem=n + 1)
        db.add(t)
        tarefas.append(t)
    onda.status = "DISTRIBUIDA"
    db.flush()
    return tarefas


def coletar(db: Session, t: OndaTarefa, endereco_lido: str, produto_lido: str, quantidade: Decimal, usuario_id: int):
    if t.status == "COLETADA":
        raise RegraNegocio("Tarefa já coletada")
    if t.operador_id != usuario_id:
        raise RegraNegocio("Tarefa atribuída a outro operador")
    l = db.get(SeparacaoLinha, t.linha_id)
    sep = db.get(Separacao, l.separacao_id)
    if sep.status == "ABERTA":
        operacoes.iniciar_separacao(db, sep, usuario_id)
    produto = produto_por_leitura(db, produto_lido)
    if produto.id != l.produto_id:
        raise RegraNegocio(f"Produto lido ({produto.codigo}) não é o da tarefa")
    end = endereco_por_leitura(db, sep.local_id, endereco_lido)
    if l.endereco_id and end.id != l.endereco_id:
        raise RegraNegocio(f"Endereço lido ({end.codigo}) diferente do sugerido para a coleta")
    operacoes.registrar_coletas(db, sep, SimpleNamespace(coletas=[ColetaIn(
        linha_id=l.id, quantidade_separada=quantidade, lote_coletado_id=None)]), usuario_id)
    t.status = "COLETADA"
    db.flush()
    return t


# ---- dupla conferência do volume ---------------------------------------------------------------

def _da_onda(db: Session, separacao_id: int) -> bool:
    return db.scalar(select(OndaSeparacao.id).where(OndaSeparacao.separacao_id == separacao_id)) is not None


def conferir_volume(db: Session, v: ExpedicaoVolume, leitura: str, usuario_id: int) -> ConferenciaVolume:
    exp = db.get(Expedicao, v.expedicao_id)
    if (leitura or "").strip().upper() != v.id_volume.strip().upper():
        raise RegraNegocio(f"Leitura '{leitura}' não corresponde ao volume {v.id_volume}")
    separadores = set(db.scalars(select(OndaTarefa.operador_id).join(
        SeparacaoLinha, SeparacaoLinha.id == OndaTarefa.linha_id).where(
        SeparacaoLinha.separacao_id == exp.separacao_id)))
    sep = db.get(Separacao, exp.separacao_id)
    if sep.operador_id:
        separadores.add(sep.operador_id)
    if usuario_id in separadores:
        raise RegraNegocio("O volume deve ser conferido por outra pessoa, diferente de quem separou")
    if db.scalar(select(ConferenciaVolume.id).where(ConferenciaVolume.volume_id == v.id)):
        raise RegraNegocio(f"Volume {v.id_volume} já conferido")
    c = ConferenciaVolume(volume_id=v.id, conferente_id=usuario_id)
    db.add(c)
    db.flush()
    return c


def exigir_conferencia(db: Session, exp: Expedicao) -> None:
    """Chamada no fechamento do packing: volumes de expedição vindos de onda precisam da dupla conferência."""
    if not _da_onda(db, exp.separacao_id):
        return
    nao = [v.id_volume for v in exp.volumes
           if not db.scalar(select(ConferenciaVolume.id).where(ConferenciaVolume.volume_id == v.id))]
    if nao:
        raise RegraNegocio(f"Volume(s) sem conferência por outra pessoa: {', '.join(nao)}")


# ---- rotas --------------------------------------------------------------------------------------

router = APIRouter(prefix="/estoque", tags=["Estoque — ondas de separação (V10)"])


class OndaIn(BaseModel):
    rota: str = Field(min_length=2, max_length=60)
    data_entrega: date
    prioridade: int = Field(default=3, ge=1, le=5)
    movimento_ids: list[int] = Field(min_length=1, max_length=200)


class DistribuirIn(BaseModel):
    operadores: list[int] = Field(min_length=1, max_length=50)


class ColetarIn(BaseModel):
    endereco_lido: str = Field(min_length=1, max_length=40)
    produto_lido: str = Field(min_length=1, max_length=40)
    quantidade: Decimal = Field(ge=0)


class LeituraIn(BaseModel):
    leitura: str = Field(min_length=1, max_length=40)


def _onda(db: Session, ctx: Contexto, id: int) -> Onda:
    o = db.get(Onda, id)
    if o is None or o.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Onda não encontrada")
    return o


def _out(db: Session, o: Onda) -> dict:
    seps = list(db.scalars(select(OndaSeparacao.separacao_id).where(OndaSeparacao.onda_id == o.id)))
    tarefas = list(db.scalars(select(OndaTarefa).where(OndaTarefa.onda_id == o.id).order_by(OndaTarefa.ordem)))
    return {"id": o.id, "numero": o.numero, "rota": o.rota, "data_entrega": o.data_entrega, "status": o.status,
            "prioridade": o.prioridade, "fora": o.fora, "separacoes": seps,
            "tarefas": [{"id": t.id, "linha_id": t.linha_id, "operador_id": t.operador_id, "ordem": t.ordem,
                         "status": t.status} for t in tarefas]}


@router.post("/ondas", status_code=201)
def gerar_rota(dados: OndaIn, ctx: Contexto = Depends(perm(SEP, "incluir")), db: Session = Depends(get_db)):
    onda, fora = gerar_onda(db, ctx.exigir_filial(), dados, ctx.usuario.id)
    db.commit()
    return _out(db, onda) | {"pedidos_fora": fora}


@router.get("/ondas")
def listar(ctx: Contexto = Depends(perm(SEP, "consultar")), db: Session = Depends(get_db)):
    return [_out(db, o) for o in db.scalars(select(Onda).where(Onda.filial_id.in_(ctx.filiais_ids))
                                            .order_by(Onda.id.desc()).limit(100))]


@router.get("/ondas/{id}")
def obter(id: int, ctx: Contexto = Depends(perm(SEP, "consultar")), db: Session = Depends(get_db)):
    return _out(db, _onda(db, ctx, id))


@router.post("/ondas/{id}/distribuir")
def distribuir_rota(id: int, dados: DistribuirIn, ctx: Contexto = Depends(perm(SEP, "alterar")),
                    db: Session = Depends(get_db)):
    o = _onda(db, ctx, id)
    distribuir(db, o, dados.operadores)
    db.commit()
    return _out(db, o)


@router.post("/ondas/tarefas/{id}/coletar")
def coletar_rota(id: int, dados: ColetarIn, ctx: Contexto = Depends(perm(SEP, "separar")),
                 db: Session = Depends(get_db)):
    t = db.get(OndaTarefa, id)
    if t is None:
        raise HTTPException(404, "Tarefa não encontrada")
    _onda(db, ctx, t.onda_id)
    coletar(db, t, dados.endereco_lido, dados.produto_lido, dados.quantidade, ctx.usuario.id)
    db.commit()
    return {"id": t.id, "status": t.status}


@router.post("/expedicoes/volumes/{id}/conferir")
def conferir_rota(id: int, dados: LeituraIn, ctx: Contexto = Depends(perm(EXP, "alterar")),
                  db: Session = Depends(get_db)):
    v = db.get(ExpedicaoVolume, id)
    exp = db.get(Expedicao, v.expedicao_id) if v else None
    if v is None or exp is None or exp.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Volume não encontrado")
    conferir_volume(db, v, dados.leitura, ctx.usuario.id)
    db.commit()
    return {"volume": v.id_volume, "conferido": True}
