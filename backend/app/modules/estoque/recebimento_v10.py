"""Recebimento por leitura de código e entrada prevista pelo aviso de embarque (V10 pacote A —
AUT-021, V10-EST-01, F21).

- Bipagem na conferência cega: o leitor (teclado-cunha ou câmera) manda o GTIN/código do produto e, se houver, a
  etiqueta do volume. Produto fora da conferência é recusado; o mesmo volume bipado duas vezes não soma em dobro;
  o conferente não vê a quantidade esperada (só o que já bipou, por lote). `concluir` transforma as bipagens do item
  numa contagem normal (`operacoes.registrar_contagens`), mantendo recontagem por outro conferente e a divergência.
- Entrada prevista (`est_entradas_previstas_v10`): nasce do aviso de embarque (ASN) do portal do fornecedor — uma por
  aviso, com os volumes esperados. A chegada é conferida bipando a etiqueta de cada volume; volume desconhecido é
  recusado; ao fechar, o que não chegou vira divergência registrada (nada é lançado no estoque aqui: o estoque só entra
  no aceite do recebimento de Compras).
"""
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, Numeric, String, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.estoque.leitura_v10 import produto_por_leitura
from app.modules.estoque.models_wms import Conferencia
from app.modules.estoque.schemas_wms import ContagemIn
from app.modules.seguranca.service import Contexto, perm

CONF = "EST_CONFERENCIAS"
ENT = "EST_ENTRADAS"


class Bipagem(Timestamped, Base):
    __tablename__ = "est_conferencia_bipagens_v10"
    __table_args__ = (UniqueConstraint("conferencia_id", "volume", name="uq_est_bipagem_volume"),)

    conferencia_id: Mapped[int] = mapped_column(ForeignKey("est_conferencias.id", ondelete="CASCADE"), index=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("est_conferencia_itens.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    volume: Mapped[str | None] = mapped_column(String(40))
    lote: Mapped[str | None] = mapped_column(String(40))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=1)
    operador_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    consumida: Mapped[bool] = mapped_column(default=False)


class EntradaPrevista(Timestamped, Base):
    __tablename__ = "est_entradas_previstas_v10"

    aviso_id: Mapped[int] = mapped_column(ForeignKey("ptl_avisos_embarque.id"), unique=True)
    ordem_id: Mapped[int] = mapped_column(ForeignKey("ordens_compra.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    previsao: Mapped[str | None] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(12), default="PREVISTA", index=True)  # PREVISTA | CONFERIDA | DIVERGENTE
    volumes_esperados: Mapped[int] = mapped_column(default=0)
    fechada_em: Mapped[datetime | None]


class VolumePrevisto(Base):
    __tablename__ = "est_entrada_prevista_volumes_v10"
    __table_args__ = (UniqueConstraint("entrada_id", "identificador", name="uq_est_vol_previsto"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    entrada_id: Mapped[int] = mapped_column(ForeignKey("est_entradas_previstas_v10.id", ondelete="CASCADE"), index=True)
    identificador: Mapped[str] = mapped_column(String(40))
    conteudo: Mapped[str | None] = mapped_column(String(200))
    recebido: Mapped[bool] = mapped_column(default=False)
    recebido_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


# ---- bipagem na conferência ---------------------------------------------------------------

def _conferencia(db: Session, ctx: Contexto, id: int) -> Conferencia:
    c = db.get(Conferencia, id)
    if c is None or c.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Conferência não encontrada")
    return c


def resumo_bipagens(db: Session, conf: Conferencia) -> list[dict]:
    """O que já foi bipado por item e lote — sem a quantidade esperada (conferência cega)."""
    out = []
    for i in conf.itens:
        por_lote = {}
        for b in db.scalars(select(Bipagem).where(Bipagem.item_id == i.id, Bipagem.consumida.is_(False))):
            por_lote[b.lote or ""] = por_lote.get(b.lote or "", Decimal(0)) + b.quantidade
        out.append({"item_id": i.id, "produto_id": i.produto_id, "status": i.status,
                    "bipado": sum(por_lote.values(), Decimal(0)),
                    "por_lote": [{"lote": k or None, "quantidade": v} for k, v in sorted(por_lote.items())]})
    return out


class BiparIn(BaseModel):
    leitura: str = Field(min_length=1, max_length=40)
    volume: str | None = Field(default=None, max_length=40)
    lote: str | None = Field(default=None, max_length=40)
    quantidade: Decimal = Field(default=Decimal(1), gt=0)


def bipar(db: Session, conf: Conferencia, dados: BiparIn, usuario_id: int) -> dict:
    if conf.status != "EM_CONFERENCIA":
        raise RegraNegocio(f"Conferência {conf.status.lower()} não recebe leitura")
    produto = produto_por_leitura(db, dados.leitura)
    item = next((i for i in conf.itens if i.produto_id == produto.id and i.status in ("PENDENTE", "RECONTAGEM")), None)
    if item is None:
        raise RegraNegocio(f"O produto {produto.codigo} não faz parte desta conferência (ou já foi conferido)")
    volume = (dados.volume or "").strip().upper() or None
    if volume and db.scalar(select(Bipagem.id).where(Bipagem.conferencia_id == conf.id, Bipagem.volume == volume)):
        raise RegraNegocio(f"Volume {volume} já foi bipado nesta conferência: não soma em dobro")
    db.add(Bipagem(conferencia_id=conf.id, item_id=item.id, produto_id=produto.id, volume=volume,
                   lote=(dados.lote or "").strip().upper() or None, quantidade=dados.quantidade,
                   operador_id=usuario_id))
    db.flush()
    return next(r for r in resumo_bipagens(db, conf) if r["item_id"] == item.id)


def concluir_item(db: Session, conf: Conferencia, item_id: int, lote: str | None, usuario_id: int) -> dict:
    from app.modules.estoque import operacoes
    from app.modules.estoque.schemas_wms import ContagensIn
    item = next((i for i in conf.itens if i.id == item_id), None)
    if item is None:
        raise RegraNegocio("Item não pertence à conferência")
    bips = list(db.scalars(select(Bipagem).where(Bipagem.item_id == item.id, Bipagem.consumida.is_(False))))
    if not bips:
        raise RegraNegocio("Nenhuma leitura registrada para o item")
    lotes = {b.lote for b in bips}
    alvo = (lote or "").strip().upper() or None
    if len(lotes) > 1 and alvo is None:
        raise RegraNegocio("Lote misto: conclua informando o lote a contar (cada lote é contado separadamente)")
    if alvo is not None:
        bips = [b for b in bips if b.lote == alvo]
        if not bips:
            raise RegraNegocio(f"Nenhuma leitura do lote {alvo}")
    total = sum((b.quantidade for b in bips), Decimal(0))
    operacoes.registrar_contagens(db, conf, ContagensIn(contagens=[ContagemIn(
        item_id=item.id, quantidade=total, lote_verificado=next(iter(lotes)) if len(lotes) == 1 else alvo)]),
        usuario_id)
    for b in bips:
        b.consumida = True
    db.flush()
    return {"item_id": item.id, "contado": total, "status": item.status}


# ---- entrada prevista pelo aviso de embarque ---------------------------------------------

def sincronizar_avisos(db: Session, filial_id: int) -> int:
    """Cria a entrada prevista de cada aviso de embarque enviado (uma por aviso) das OCs da filial."""
    from app.modules.compras.models import OrdemCompra
    from app.modules.portal_fornecedor.models import AvisoEmbarque
    ja = select(EntradaPrevista.aviso_id)
    novas = 0
    for a in db.scalars(select(AvisoEmbarque).join(OrdemCompra, OrdemCompra.id == AvisoEmbarque.ordem_id).where(
            OrdemCompra.filial_id == filial_id, AvisoEmbarque.status == "ENVIADO", AvisoEmbarque.id.not_in(ja))):
        e = EntradaPrevista(aviso_id=a.id, ordem_id=a.ordem_id, filial_id=filial_id,
                            previsao=a.previsao_chegada.isoformat(), volumes_esperados=a.volumes)
        db.add(e)
        db.flush()
        ids = [v.identificador for v in a.itens_volume] or [f"{a.id}-{n}" for n in range(1, a.volumes + 1)]
        conteudo = {v.identificador: v.conteudo for v in a.itens_volume}
        for ident in ids:
            db.add(VolumePrevisto(entrada_id=e.id, identificador=ident.strip().upper(), conteudo=conteudo.get(ident)))
        novas += 1
    db.flush()
    return novas


def _prevista_out(db: Session, e: EntradaPrevista) -> dict:
    from app.modules.compras.models import OrdemCompra
    vols = list(db.scalars(select(VolumePrevisto).where(VolumePrevisto.entrada_id == e.id).order_by(VolumePrevisto.id)))
    oc = db.get(OrdemCompra, e.ordem_id)
    return {"id": e.id, "aviso_id": e.aviso_id, "ordem_id": e.ordem_id, "oc": oc.numero if oc else None,
            "previsao": e.previsao, "status": e.status, "volumes_esperados": e.volumes_esperados,
            "volumes_recebidos": sum(1 for v in vols if v.recebido),
            "volumes": [{"identificador": v.identificador, "conteudo": v.conteudo, "recebido": v.recebido}
                        for v in vols]}


def _prevista(db: Session, ctx: Contexto, id: int) -> EntradaPrevista:
    e = db.get(EntradaPrevista, id)
    if e is None or e.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Entrada prevista não encontrada")
    return e


def bipar_volume(db: Session, e: EntradaPrevista, leitura: str, usuario_id: int) -> VolumePrevisto:
    if e.status != "PREVISTA":
        raise RegraNegocio(f"Entrada prevista {e.status.lower()} não recebe leitura")
    ident = (leitura or "").strip().upper()
    v = db.scalar(select(VolumePrevisto).where(VolumePrevisto.entrada_id == e.id,
                                               VolumePrevisto.identificador == ident))
    if v is None:
        raise RegraNegocio(f"Volume '{ident}' não consta no aviso de embarque desta entrada")
    if v.recebido:
        raise RegraNegocio(f"Volume {ident} já foi lido: não conta duas vezes")
    v.recebido, v.recebido_por = True, usuario_id
    db.flush()
    return v


def fechar_prevista(db: Session, e: EntradaPrevista, usuario_id: int) -> dict:
    from app.modules.compras.models import OrdemCompra
    from app.modules.estoque import nucleo
    if e.status != "PREVISTA":
        raise RegraNegocio(f"Entrada prevista {e.status.lower()} já foi fechada")
    faltam = list(db.scalars(select(VolumePrevisto.identificador).where(
        VolumePrevisto.entrada_id == e.id, VolumePrevisto.recebido.is_(False))))
    e.status, e.fechada_em = ("DIVERGENTE" if faltam else "CONFERIDA"), datetime.now()
    oc = db.get(OrdemCompra, e.ordem_id)
    nucleo.evento(db, "ENTRADA_PREVISTA", e.id, "Volumes conferidos" if not faltam else "Divergência de volumes",
                  f"OC {oc.numero if oc else e.ordem_id}: {e.volumes_esperados - len(faltam)} de "
                  f"{e.volumes_esperados} volume(s) recebidos" + (f"; faltam {', '.join(faltam)}" if faltam else ""),
                  filial_id=e.filial_id, usuario_id=usuario_id)
    db.flush()
    return {"status": e.status, "faltantes": faltam}


router = APIRouter(prefix="/estoque", tags=["Estoque — recebimento por leitura (V10)"])


@router.post("/conferencias/{id}/bipar")
def rota_bipar(id: int, dados: BiparIn, ctx: Contexto = Depends(perm(CONF, "contar")), db: Session = Depends(get_db)):
    r = bipar(db, _conferencia(db, ctx, id), dados, ctx.usuario.id)
    db.commit()
    return r


@router.get("/conferencias/{id}/bipagens")
def rota_bipagens(id: int, ctx: Contexto = Depends(perm(CONF, "consultar")), db: Session = Depends(get_db)):
    return resumo_bipagens(db, _conferencia(db, ctx, id))


class ConcluirIn(BaseModel):
    item_id: int
    lote: str | None = Field(default=None, max_length=40)


@router.post("/conferencias/{id}/bipagem/concluir")
def rota_concluir(id: int, dados: ConcluirIn, ctx: Contexto = Depends(perm(CONF, "contar")),
                  db: Session = Depends(get_db)):
    r = concluir_item(db, _conferencia(db, ctx, id), dados.item_id, dados.lote, ctx.usuario.id)
    db.commit()
    return r


@router.get("/entradas-previstas")
def listar_previstas(status: str | None = None, ctx: Contexto = Depends(perm(ENT, "consultar")),
                     db: Session = Depends(get_db)):
    f = ctx.exigir_filial()
    if sincronizar_avisos(db, f.id):
        db.commit()
    st = select(EntradaPrevista).where(EntradaPrevista.filial_id == f.id)
    if status:
        st = st.where(EntradaPrevista.status == status.upper())
    return [_prevista_out(db, e) for e in db.scalars(st.order_by(EntradaPrevista.id.desc()).limit(200))]


class LeituraIn(BaseModel):
    leitura: str = Field(min_length=1, max_length=40)


@router.post("/entradas-previstas/{id}/bipar")
def bipar_prevista(id: int, dados: LeituraIn, ctx: Contexto = Depends(perm(CONF, "contar")),
                   db: Session = Depends(get_db)):
    e = _prevista(db, ctx, id)
    bipar_volume(db, e, dados.leitura, ctx.usuario.id)
    db.commit()
    return _prevista_out(db, e)


@router.post("/entradas-previstas/{id}/fechar")
def fechar(id: int, ctx: Contexto = Depends(perm(CONF, "finalizar")), db: Session = Depends(get_db)):
    e = _prevista(db, ctx, id)
    r = fechar_prevista(db, e, ctx.usuario.id)
    db.commit()
    return r | _prevista_out(db, e)
