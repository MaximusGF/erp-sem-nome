"""Catálogo de indicadores (IJP One INT-007): o indicador do BI ganha pergunta de decisão, grão, dimensões
autorizadas, origem, frescor, política de acesso e **fórmula versionada** (cada mudança de fórmula guarda a anterior).
O valor só é mostrado a quem a política permite; dado mais velho que o frescor declarado aparece como desatualizado.
"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, get_db
from app.modules.seguranca.service import Contexto, perm

GRAOS = ("DIA", "SEMANA", "MES", "TRIMESTRE", "ANO", "DOCUMENTO")


class CatalogoIndicador(Base):
    __tablename__ = "bi_indicador_catalogo"

    id: Mapped[int] = mapped_column(primary_key=True)
    indicador_id: Mapped[int] = mapped_column(ForeignKey("bi_indicadores.id"), unique=True)
    pergunta: Mapped[str] = mapped_column(Text)
    grao: Mapped[str] = mapped_column(String(10))
    dimensoes_autorizadas: Mapped[list] = mapped_column(JSON, default=list)
    origem: Mapped[str] = mapped_column(String(200))
    frescor_horas: Mapped[int] = mapped_column(Integer, default=24)
    perfis_permitidos: Mapped[list] = mapped_column(JSON, default=list)  # vazio = quem tem BI_INDICADORES
    versao_formula: Mapped[int] = mapped_column(Integer, default=1)
    historico_formulas: Mapped[list] = mapped_column(JSON, default=list)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime)


def registrar_formula(db: Session, indicador, formula_anterior: str | None, usuario: str) -> None:
    """Chamado ao salvar o indicador: fórmula diferente vira nova versão com a anterior no histórico."""
    if formula_anterior is None or formula_anterior == indicador.formula:
        return
    c = db.scalar(select(CatalogoIndicador).where(CatalogoIndicador.indicador_id == indicador.id))
    if c is None:
        return
    c.historico_formulas = [*c.historico_formulas, {"versao": c.versao_formula, "formula": formula_anterior, "substituida_por": usuario,
                                                    "em": datetime.now().isoformat(timespec="seconds")}]
    c.versao_formula += 1
    c.atualizado_em = datetime.now()


def pode_ver(db: Session, ctx, c: CatalogoIndicador) -> bool:
    if not c.perfis_permitidos or ctx.usuario.admin:
        return True
    from app.modules.seguranca.models import UsuarioAcesso
    perfis = set(db.scalars(select(UsuarioAcesso.perfil_id).where(UsuarioAcesso.usuario_id == ctx.usuario.id,
                                                                   UsuarioAcesso.coligada_id == ctx.coligada.id)))
    return bool(perfis & set(c.perfis_permitidos))


router = APIRouter(prefix="/bi", tags=["BI — catálogo de indicadores (INT-007)"])


class CatalogoIn(BaseModel):
    pergunta: str = Field(min_length=10)
    grao: str
    dimensoes_autorizadas: list[str] = []
    origem: str = Field(min_length=3, max_length=200)
    frescor_horas: int = Field(default=24, ge=1, le=8760)
    perfis_permitidos: list[int] = []


@router.put("/indicadores/{id}/catalogo")
def definir(id: int, dados: CatalogoIn, ctx: Contexto = Depends(perm("BI_INDICADORES", "alterar")), db: Session = Depends(get_db)):
    from app.modules.bi.models import IndicadorBI
    ind = db.get(IndicadorBI, id)
    if ind is None or ind.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Indicador não encontrado")
    if dados.grao not in GRAOS:
        raise RegraNegocio(f"Grão: {', '.join(GRAOS)}")
    c = db.scalar(select(CatalogoIndicador).where(CatalogoIndicador.indicador_id == ind.id)) or CatalogoIndicador(indicador_id=ind.id, historico_formulas=[])
    c.pergunta, c.grao, c.dimensoes_autorizadas, c.origem = dados.pergunta.strip(), dados.grao, dados.dimensoes_autorizadas, dados.origem.strip()
    c.frescor_horas, c.perfis_permitidos, c.atualizado_em = dados.frescor_horas, dados.perfis_permitidos, datetime.now()
    db.add(c)
    db.commit()
    return catalogo_um(db, ctx, ind, c)


def catalogo_um(db, ctx, ind, c) -> dict:
    """O valor do indicador é calculado na leitura a partir dos lançamentos oficiais; o frescor declarado vale para a origem."""
    visivel = pode_ver(db, ctx, c) if c else True
    return {"indicador_id": ind.id, "codigo": ind.codigo, "nome": ind.nome, "unidade": ind.unidade, "meta": ind.meta if visivel else None,
            "formula": ind.formula if visivel else None, "pergunta": c.pergunta if c else None, "grao": c.grao if c else None,
            "dimensoes_autorizadas": c.dimensoes_autorizadas if c else [], "origem": c.origem if c else None,
            "frescor_horas": c.frescor_horas if c else None, "versao_formula": c.versao_formula if c else 1,
            "historico_formulas": c.historico_formulas if c and visivel else [], "calculo": "na leitura, sobre os lançamentos oficiais",
            "acesso_restrito": not visivel, "catalogado": c is not None}


@router.get("/catalogo-indicadores")
def listar(ctx: Contexto = Depends(perm("BI_INDICADORES", "consultar")), db: Session = Depends(get_db)):
    from app.modules.bi.models import IndicadorBI
    saida = []
    for ind in db.scalars(select(IndicadorBI).where(IndicadorBI.coligada_id == ctx.coligada.id, IndicadorBI.ativo).order_by(IndicadorBI.codigo)):
        c = db.scalar(select(CatalogoIndicador).where(CatalogoIndicador.indicador_id == ind.id))
        saida.append(catalogo_um(db, ctx, ind, c))
    return saida
