"""Fiscal — complementos da v5 domínio 10 (IJPN-10-03, 10-05 e 10-07).

- 10-03: cada alteração de regra de tributação guarda a versão anterior (quem, quando, valores) — a seleção continua
  determinística (prioridade, especificidade, id) e o documento emitido guarda o cálculo da época;
- 10-05: entrega de obrigação acessória só é confirmada com recibo (ver `obrigacoes.registrar_entrega`);
- 10-07: **painel de rejeições**: cada rejeição da SEFAZ fica registrada com o hash do XML; NF-e rejeitada só é
  retransmitida depois de mudar o XML (corrigir a causa), salvo rejeição transitória do serviço.
"""
import hashlib
from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, get_db
from app.modules.seguranca.service import Contexto, perm

TRANSITORIAS = {"108", "109", "999"}  # serviço paralisado / erro não catalogado: pode tentar de novo sem mudar o XML
CAMPOS_REGRA = ("descricao", "operacao", "prioridade", "tipo_movimento_id", "uf_destino", "ncm_prefixo", "grupo_estoque_id",
                "contribuinte", "cfop_interno", "cfop_interestadual", "cst_icms", "aliq_icms", "red_bc_icms", "mva_st",
                "aliq_icms_st", "red_bc_st", "ajusta_mva", "cst_ipi", "aliq_ipi", "cst_pis", "ativo")


class RejeicaoNFe(Base):
    __tablename__ = "fis_rejeicoes_nfe"

    id: Mapped[int] = mapped_column(primary_key=True)
    movimento_id: Mapped[int] = mapped_column(ForeignKey("movimentos.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    cstat: Mapped[str | None] = mapped_column(String(5))
    motivo: Mapped[str | None] = mapped_column(Text)
    hash_xml: Mapped[str] = mapped_column(String(64))
    em: Mapped[datetime] = mapped_column(DateTime)


class VersaoRegraFiscal(Base):
    __tablename__ = "fis_regras_versoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    regra_id: Mapped[int] = mapped_column(ForeignKey("regras_fiscais.id"), index=True)
    numero: Mapped[int] = mapped_column(Integer)
    valores: Mapped[dict] = mapped_column(JSON)
    alterada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    alterada_em: Mapped[datetime] = mapped_column(DateTime)


def hash_xml(xml: str | None) -> str:
    return hashlib.sha256((xml or "").encode()).hexdigest()


def exigir_causa_corrigida(db: Session, mov) -> None:
    if mov.status_nfe != "REJEITADA":
        return
    ultima = db.scalar(select(RejeicaoNFe).where(RejeicaoNFe.movimento_id == mov.id).order_by(RejeicaoNFe.id.desc()))
    if ultima and ultima.cstat not in TRANSITORIAS and ultima.hash_xml == hash_xml(mov.xml_nfe):
        raise RegraNegocio(f"NF-e rejeitada (cStat {ultima.cstat}: {ultima.motivo}) com o mesmo XML: corrija a causa e regere a NF-e "
                           "antes de retransmitir")


def registrar_rejeicao(db: Session, mov, cstat, motivo) -> None:
    db.add(RejeicaoNFe(movimento_id=mov.id, filial_id=mov.filial_id, cstat=str(cstat or "")[:5], motivo=(motivo or "")[:2000],
                       hash_xml=hash_xml(mov.xml_nfe), em=datetime.now()))
    db.flush()


def guardar_versao_regra(db: Session, ctx, obj) -> None:
    """Validador do CRUD de regras: na alteração, guarda os valores anteriores como versão."""
    from sqlalchemy import inspect
    if obj.id is None:
        return
    estado = inspect(obj)
    anteriores, mudou = {}, False
    for campo in CAMPOS_REGRA:
        h = estado.attrs[campo].history if campo in estado.attrs else None
        if h is not None and h.deleted:
            anteriores[campo], mudou = h.deleted[0], True
        else:
            anteriores[campo] = getattr(obj, campo, None)
    if not mudou:
        return
    numero = (db.scalar(select(VersaoRegraFiscal.numero).where(VersaoRegraFiscal.regra_id == obj.id).order_by(VersaoRegraFiscal.numero.desc())) or 0) + 1
    db.add(VersaoRegraFiscal(regra_id=obj.id, numero=numero, valores={k: (str(v) if v is not None else None) for k, v in anteriores.items()},
                             alterada_por_id=ctx.usuario.id, alterada_em=datetime.now()))


router = APIRouter(prefix="/fiscal", tags=["Fiscal — rejeições e versões de regras (v5 domínio 10)"])


@router.get("/rejeicoes")
def painel_rejeicoes(ctx: Contexto = Depends(perm("FIS_NFE", "consultar")), db: Session = Depends(get_db)):
    from app.modules.movimentos.models import Movimento
    saida = []
    for r in db.scalars(select(RejeicaoNFe).where(RejeicaoNFe.filial_id.in_(ctx.filiais_ids)).order_by(RejeicaoNFe.id.desc()).limit(500)):
        m = db.get(Movimento, r.movimento_id)
        saida.append({"id": r.id, "movimento_id": r.movimento_id, "numero": m.numero if m else None, "situacao_atual": m.status_nfe if m else None,
                      "cstat": r.cstat, "motivo": r.motivo, "em": r.em, "transitoria": r.cstat in TRANSITORIAS,
                      "xml_mudou": bool(m and hash_xml(m.xml_nfe) != r.hash_xml)})
    return saida


@router.get("/regras/{id}/versoes")
def versoes_regra(id: int, ctx: Contexto = Depends(perm("FIS_REGRAS", "consultar")), db: Session = Depends(get_db)):
    from app.modules.core.models import Usuario
    return [{"numero": v.numero, "valores": v.valores, "alterada_em": v.alterada_em,
             "alterada_por": (db.get(Usuario, v.alterada_por_id).nome if v.alterada_por_id else None)}
            for v in db.scalars(select(VersaoRegraFiscal).where(VersaoRegraFiscal.regra_id == id).order_by(VersaoRegraFiscal.numero.desc()))]


# claude-2 — V10 pacote E2 (AUT-059): causa/sugestão por cStat e fila de retentativa das transitórias
@router.get("/rejeicoes/classificadas")
def rejeicoes_classificadas(categoria: str | None = None, ctx: Contexto = Depends(perm("FIS_NFE", "consultar")),
                            db: Session = Depends(get_db)):
    from app.modules.fiscal.rejeicoes_causa import classificar
    saida = []
    for linha in painel_rejeicoes(ctx, db):
        c = classificar(linha["cstat"])
        if categoria and c["categoria"] != categoria.upper():
            continue
        saida.append({**linha, **c})
    return saida


@router.get("/rejeicoes/retentativas")
def rejeicoes_retentativas(ctx: Contexto = Depends(perm("FIS_NFE", "consultar")), db: Session = Depends(get_db)):
    from app.modules.fiscal.rejeicoes_causa import RetentativaNFe
    return [{"movimento_id": r.movimento_id, "tentativas": r.tentativas, "proxima_em": r.proxima_em, "estado": r.estado}
            for r in db.scalars(select(RetentativaNFe).where(RetentativaNFe.filial_id.in_(ctx.filiais_ids))
                                .order_by(RetentativaNFe.id.desc()))]


@router.post("/rejeicoes/retentativas/avaliar")
def avaliar_retentativas_nfe(ctx: Contexto = Depends(perm("FIS_NFE", "alterar")), db: Session = Depends(get_db)):
    from app.modules.fiscal.rejeicoes_causa import avaliar_retentativas
    r = avaliar_retentativas(db)
    db.commit()
    return r
from app.modules.fiscal import rejeicoes_causa  # noqa: E402,F401 — registra a tabela de retentativas
