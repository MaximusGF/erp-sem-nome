"""Motor de regras fiscais versionadas (IJP One FIS-002): escopo, vigência, publicação e casos de regressão.

Uma regra com escopo só vale quando PUBLICADA, dentro da vigência e no escopo (filial, UF de origem, CRT).
Publicar exige casos de regressão executados com sucesso (CFOP/CST esperados) e nenhum conflito com outra regra
publicada de mesmo filtro, prioridade e vigência sobreposta. Regra sem escopo segue o comportamento anterior.
Estados: RASCUNHO → TESTE → PUBLICADO → INATIVO.
"""
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import JSON, Date, DateTime, ForeignKey, Integer, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, get_db
from app.modules.seguranca.service import Contexto, perm


class EscopoRegraFiscal(Base):
    __tablename__ = "fis_regras_escopo"

    id: Mapped[int] = mapped_column(primary_key=True)
    regra_id: Mapped[int] = mapped_column(ForeignKey("regras_fiscais.id"), unique=True)
    codigo: Mapped[str] = mapped_column(String(30))
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))
    uf_origem: Mapped[str | None] = mapped_column(String(2))
    crt: Mapped[int | None] = mapped_column(Integer)
    vigencia_inicio: Mapped[date] = mapped_column(Date)
    vigencia_fim: Mapped[date | None] = mapped_column(Date)
    estado: Mapped[str] = mapped_column(String(9), default="RASCUNHO")
    casos_teste: Mapped[list] = mapped_column(JSON, default=list)  # [{uf_destino, ncm, contribuinte, esperado:{cfop, cst_icms}}]
    resultado_testes: Mapped[dict | None] = mapped_column(JSON)
    publicada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    publicada_em: Mapped[datetime | None] = mapped_column(DateTime)


def aplicavel(db: Session, regra, data: date | None = None, filial=None) -> bool:
    e = db.scalar(select(EscopoRegraFiscal).where(EscopoRegraFiscal.regra_id == regra.id))
    if e is None:
        return True
    data = data or date.today()
    if e.estado != "PUBLICADO" or e.vigencia_inicio > data or (e.vigencia_fim and e.vigencia_fim < data):
        return False
    if filial is not None:
        if e.filial_id and e.filial_id != filial.id:
            return False
        if e.uf_origem and e.uf_origem != filial.uf:
            return False
        if e.crt and e.crt != filial.crt:
            return False
    return True


def _cfop(r, uf_origem: str, uf_destino: str) -> str:
    return r.cfop_interno if uf_origem == uf_destino else r.cfop_interestadual


def executar_casos(db: Session, regra, e: EscopoRegraFiscal) -> dict:
    if not e.casos_teste:
        raise RegraNegocio("Cadastre ao menos um caso de regressão antes de testar")
    resultados, falhas = [], 0
    for i, c in enumerate(e.casos_teste, 1):
        uf_o = e.uf_origem or c.get("uf_origem") or "AM"
        obtido = {"cfop": _cfop(regra, uf_o, c.get("uf_destino", uf_o)), "cst_icms": regra.cst_icms}
        filtros_ok = (not regra.ncm_prefixo or (c.get("ncm") or "").startswith(regra.ncm_prefixo)) and \
                     (not regra.uf_destino or regra.uf_destino == c.get("uf_destino")) and \
                     (regra.contribuinte is None or regra.contribuinte == c.get("contribuinte"))
        esperado = c.get("esperado") or {}
        ok = filtros_ok and all(str(obtido.get(k)) == str(v) for k, v in esperado.items())
        falhas += 0 if ok else 1
        resultados.append({"caso": i, "entrada": {k: v for k, v in c.items() if k != "esperado"}, "esperado": esperado, "obtido": obtido,
                           "aplica_filtros": filtros_ok, "ok": ok})
    return {"executado_em": datetime.now().isoformat(timespec="seconds"), "casos": len(resultados), "falhas": falhas, "resultados": resultados}


def _sobrepoe(a_ini, a_fim, b_ini, b_fim) -> bool:
    return a_ini <= (b_fim or date.max) and b_ini <= (a_fim or date.max)


def conflitos(db: Session, regra, e: EscopoRegraFiscal) -> list[str]:
    from app.modules.fiscal.models import RegraFiscal
    saida = []
    for outra, oe in db.execute(select(RegraFiscal, EscopoRegraFiscal).join(EscopoRegraFiscal, EscopoRegraFiscal.regra_id == RegraFiscal.id).where(
            EscopoRegraFiscal.estado == "PUBLICADO", RegraFiscal.id != regra.id, RegraFiscal.operacao == regra.operacao,
            RegraFiscal.prioridade == regra.prioridade, RegraFiscal.ativo)):
        mesmos = all(getattr(outra, k) == getattr(regra, k) for k in ("tipo_movimento_id", "uf_destino", "ncm_prefixo", "grupo_estoque_id", "contribuinte"))
        escopo = (oe.filial_id == e.filial_id) and (oe.uf_origem == e.uf_origem) and (oe.crt == e.crt)
        if mesmos and escopo and _sobrepoe(e.vigencia_inicio, e.vigencia_fim, oe.vigencia_inicio, oe.vigencia_fim):
            saida.append(f"{oe.codigo} ({outra.descricao})")
    return saida


router = APIRouter(prefix="/fiscal", tags=["Fiscal — regras versionadas (FIS-002)"])


class EscopoIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=30)
    filial_id: int | None = None
    uf_origem: str | None = Field(default=None, min_length=2, max_length=2)
    crt: int | None = Field(default=None, ge=1, le=3)
    vigencia_inicio: date
    vigencia_fim: date | None = None
    casos_teste: list[dict] = []


def _regra(db, id):
    from app.modules.fiscal.models import RegraFiscal
    r = db.get(RegraFiscal, id)
    if r is None:
        raise HTTPException(404, "Regra não encontrada")
    return r


def _out(e: EscopoRegraFiscal | None) -> dict | None:
    if e is None:
        return None
    return {"codigo": e.codigo, "filial_id": e.filial_id, "uf_origem": e.uf_origem, "crt": e.crt, "vigencia_inicio": e.vigencia_inicio,
            "vigencia_fim": e.vigencia_fim, "estado": e.estado, "casos_teste": e.casos_teste, "resultado_testes": e.resultado_testes,
            "publicada_em": e.publicada_em}


@router.get("/regras/{id}/escopo")
def ver_escopo(id: int, ctx: Contexto = Depends(perm("FIS_REGRAS", "consultar")), db: Session = Depends(get_db)):
    _regra(db, id)
    return _out(db.scalar(select(EscopoRegraFiscal).where(EscopoRegraFiscal.regra_id == id)))


@router.put("/regras/{id}/escopo")
def definir_escopo(id: int, dados: EscopoIn, ctx: Contexto = Depends(perm("FIS_REGRAS", "alterar")), db: Session = Depends(get_db)):
    r = _regra(db, id)
    if dados.vigencia_fim and dados.vigencia_fim < dados.vigencia_inicio:
        raise RegraNegocio("Fim da vigência anterior ao início")
    e = db.scalar(select(EscopoRegraFiscal).where(EscopoRegraFiscal.regra_id == r.id))
    if e is not None and e.estado == "PUBLICADO":
        raise RegraNegocio("Regra publicada não é editada: crie uma nova versão (nova regra) e inative esta")
    e = e or EscopoRegraFiscal(regra_id=r.id)
    e.codigo, e.filial_id, e.uf_origem, e.crt = dados.codigo.strip().upper(), dados.filial_id, (dados.uf_origem or None) and dados.uf_origem.upper(), dados.crt
    e.vigencia_inicio, e.vigencia_fim, e.casos_teste, e.estado, e.resultado_testes = dados.vigencia_inicio, dados.vigencia_fim, dados.casos_teste, "RASCUNHO", None
    db.add(e)
    db.commit()
    return _out(e)


@router.post("/regras/{id}/testar")
def testar(id: int, ctx: Contexto = Depends(perm("FIS_REGRAS", "alterar")), db: Session = Depends(get_db)):
    r = _regra(db, id)
    e = db.scalar(select(EscopoRegraFiscal).where(EscopoRegraFiscal.regra_id == r.id))
    if e is None:
        raise RegraNegocio("Defina o escopo e os casos de regressão")
    if e.estado == "PUBLICADO":
        raise RegraNegocio("Regra publicada: os testes já foram aprovados")
    e.resultado_testes = executar_casos(db, r, e)
    e.estado = "TESTE"
    db.commit()
    return _out(e)


@router.post("/regras/{id}/publicar")
def publicar(id: int, ctx: Contexto = Depends(perm("FIS_REGRAS", "alterar")), db: Session = Depends(get_db)):
    r = _regra(db, id)
    e = db.scalar(select(EscopoRegraFiscal).where(EscopoRegraFiscal.regra_id == r.id))
    if e is None or e.estado != "TESTE" or not e.resultado_testes:
        raise RegraNegocio("Execute os casos de regressão antes de publicar")
    if e.resultado_testes["falhas"]:
        raise RegraNegocio(f"{e.resultado_testes['falhas']} caso(s) de regressão falharam: corrija a regra")
    c = conflitos(db, r, e)
    if c:
        raise RegraNegocio("Conflito com regra publicada de mesmo filtro, prioridade e vigência: " + ", ".join(c))
    e.estado, e.publicada_por_id, e.publicada_em = "PUBLICADO", ctx.usuario.id, datetime.now()
    db.commit()
    return _out(e)


@router.post("/regras/{id}/inativar")
def inativar(id: int, ctx: Contexto = Depends(perm("FIS_REGRAS", "alterar")), db: Session = Depends(get_db)):
    r = _regra(db, id)
    e = db.scalar(select(EscopoRegraFiscal).where(EscopoRegraFiscal.regra_id == r.id))
    if e is None:
        raise RegraNegocio("Regra sem escopo versionado")
    e.estado = "INATIVO"
    db.commit()
    return _out(e)
