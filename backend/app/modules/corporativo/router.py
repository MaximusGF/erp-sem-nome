import json
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.core.models import SequenciaConfig, SequenciaDocumento
from app.modules.core.service import reservas_vigentes
from app.modules.corporativo import service
from app.modules.corporativo.models import (
    VisualizacaoPolitica,
    CentroResultado, CentroResultadoCusto, CentroResultadoIndicador, Cotacao, DataEspecial, ExpedienteFilial,
    GrupoEconomico, Moeda, ParticipacaoGrupo, Politica, UnidadeEmpresa, UnidadeNegocio, VersaoPolitica,
)
from app.modules.seguranca.service import Contexto, coligadas_permitidas, get_ctx, perm

router = APIRouter(prefix="/corporativo", tags=["Administração corporativa"])
GRP, UNI, MOE, CAL, SEQ, POL = ("CORP_GRUPOS", "CORP_UNIDADES", "CORP_MOEDAS", "CORP_CALENDARIO", "CORP_SEQUENCIAS",
                                "CORP_POLITICAS")


def _obter(db: Session, model, id: int, nome: str):
    obj = db.get(model, id)
    if obj is None:
        raise HTTPException(404, f"{nome} não encontrado(a)")
    return obj


def _linha(obj, *excluir: str) -> dict:
    return {c.key: getattr(obj, c.key) for c in obj.__mapper__.column_attrs if c.key not in excluir}


# ---- grupo econômico (ERP-0001) ------------------------------------------------------------------

class IntegranteIn(BaseModel):
    coligada_id: int
    percentual: Decimal = Field(gt=0, le=100)
    entrada: date
    saida: date | None = None


class GrupoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=30)
    razao_social: str = Field(min_length=3, max_length=150)
    controladora_id: int
    responsavel_legal: str | None = Field(default=None, max_length=120)
    moeda_funcional: str = Field(default="BRL", min_length=3, max_length=3)
    fuso_horario: str = Field(default="America/Sao_Paulo", max_length=40)
    segmento: str | None = Field(default=None, max_length=80)
    data_constituicao: date | None = None
    consolidacao_ativa: bool = True
    regra_intercompany: str | None = None
    conselho: str | None = None
    situacao: Literal["ATIVO", "INATIVO"] = "ATIVO"
    integrantes: list[IntegranteIn] = Field(min_length=1)


def _grupo_out(g: GrupoEconomico) -> dict:
    return {**_linha(g), "integrantes": [_linha(i) for i in g.integrantes],
            "integrantes_hoje": len(service.integrantes_em(g, date.today()))}


@router.get("/grupos")
def listar_grupos(ctx: Contexto = Depends(perm(GRP, "consultar")), db: Session = Depends(get_db)):
    return [_grupo_out(g) for g in db.scalars(select(GrupoEconomico).order_by(GrupoEconomico.codigo))]


def _salvar_grupo(db: Session, g: GrupoEconomico, dados: GrupoIn) -> dict:
    for campo, valor in dados.model_dump(exclude={"integrantes"}).items():
        setattr(g, campo, valor.upper() if campo == "moeda_funcional" else valor)
    g.integrantes = [ParticipacaoGrupo(**i.model_dump()) for i in dados.integrantes]
    if g.id is None:
        db.add(g)
    db.flush()
    service.validar_grupo(db, g)
    db.commit()
    return _grupo_out(g)


@router.post("/grupos", status_code=201)
def criar_grupo(dados: GrupoIn, ctx: Contexto = Depends(perm(GRP, "incluir")), db: Session = Depends(get_db)):
    return _salvar_grupo(db, GrupoEconomico(), dados)


@router.put("/grupos/{id}")
def alterar_grupo(id: int, dados: GrupoIn, ctx: Contexto = Depends(perm(GRP, "alterar")), db: Session = Depends(get_db)):
    return _salvar_grupo(db, _obter(db, GrupoEconomico, id, "Grupo"), dados)


@router.get("/grupos/{id}/consolidacao")
def consolidar_grupo(id: int, data_base: date, ctx: Contexto = Depends(perm(GRP, "consultar")),
                     db: Session = Depends(get_db)):
    g = _obter(db, GrupoEconomico, id, "Grupo")
    permitidas = {c.id for c in coligadas_permitidas(db, ctx.usuario)}
    if not {m.coligada_id for m in service.integrantes_em(g, data_base)} <= permitidas:
        raise HTTPException(403, "Sem acesso a todas as empresas do grupo")
    return service.consolidar_grupo(db, g, data_base)


# ---- unidades de negócio (ERP-0004) --------------------------------------------------------------

class EmpresaUnidadeIn(BaseModel):
    coligada_id: int
    percentual_rateio: Decimal = Field(gt=0, le=100)
    vigencia_inicio: date
    vigencia_fim: date | None = None


class UnidadeIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    nome: str = Field(min_length=2, max_length=120)
    responsavel: str | None = Field(default=None, max_length=120)
    area_funcional: str | None = Field(default=None, max_length=60)
    orcamento_anual: Decimal | None = Field(default=None, ge=0)
    meta_operacional: str | None = Field(default=None, max_length=300)
    situacao: Literal["ATIVA", "INATIVA"] = "ATIVA"
    empresas: list[EmpresaUnidadeIn] = []


def _unidade_out(u: UnidadeNegocio) -> dict:
    return {**_linha(u), "empresas": [_linha(e) for e in u.empresas]}


@router.get("/unidades")
def listar_unidades(ctx: Contexto = Depends(perm(UNI, "consultar")), db: Session = Depends(get_db)):
    return [_unidade_out(u) for u in db.scalars(select(UnidadeNegocio).order_by(UnidadeNegocio.codigo))]


def _salvar_unidade(db: Session, u: UnidadeNegocio, dados: UnidadeIn) -> dict:
    for campo, valor in dados.model_dump(exclude={"empresas"}).items():
        setattr(u, campo, valor)
    u.empresas = [UnidadeEmpresa(**e.model_dump()) for e in dados.empresas]
    service.validar_unidade(u)
    if u.id is None:
        db.add(u)
    db.commit()
    return _unidade_out(u)


@router.post("/unidades", status_code=201)
def criar_unidade(dados: UnidadeIn, ctx: Contexto = Depends(perm(UNI, "incluir")), db: Session = Depends(get_db)):
    return _salvar_unidade(db, UnidadeNegocio(), dados)


@router.put("/unidades/{id}")
def alterar_unidade(id: int, dados: UnidadeIn, ctx: Contexto = Depends(perm(UNI, "alterar")), db: Session = Depends(get_db)):
    return _salvar_unidade(db, _obter(db, UnidadeNegocio, id, "Unidade"), dados)


# ---- centros de resultado (ERP-0007) -------------------------------------------------------------

class IndicadorCrIn(BaseModel):
    indicador_id: int
    meta: Decimal
    responsavel: str | None = Field(default=None, max_length=120)


class CentroResultadoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    nome: str = Field(min_length=2, max_length=120)
    unidade_id: int | None = None
    pai_id: int | None = None
    conta_gerencial: str | None = Field(default=None, max_length=60)
    meta_receita: Decimal | None = Field(default=None, ge=0)
    meta_margem: Decimal | None = Field(default=None, ge=-100, le=100)
    periodo_inicial: date | None = None
    periodo_final: date | None = None
    ativo: bool = True
    centros_custo: list[int] = []
    indicadores: list[IndicadorCrIn] = []


def _cr_out(db: Session, c: CentroResultado) -> dict:
    return {**_linha(c),
            "centros_custo": list(db.scalars(select(CentroResultadoCusto.centro_custo_id).where(
                CentroResultadoCusto.centro_resultado_id == c.id))),
            "indicadores": [_linha(i) for i in db.scalars(select(CentroResultadoIndicador).where(
                CentroResultadoIndicador.centro_resultado_id == c.id))]}


@router.get("/centros-resultado")
def listar_centros_resultado(ctx: Contexto = Depends(perm(UNI, "consultar")), db: Session = Depends(get_db)):
    return [_cr_out(db, c) for c in db.scalars(select(CentroResultado).order_by(CentroResultado.codigo))]


def _salvar_cr(db: Session, c: CentroResultado, dados: CentroResultadoIn) -> dict:
    for campo, valor in dados.model_dump(exclude={"centros_custo", "indicadores"}).items():
        setattr(c, campo, valor)
    if c.id is None:
        db.add(c)
    db.flush()
    service.validar_centro_resultado(db, c)
    outros = db.execute(select(CentroResultadoCusto.centro_custo_id, CentroResultado.codigo).join(
        CentroResultado, CentroResultado.id == CentroResultadoCusto.centro_resultado_id).where(
        CentroResultadoCusto.centro_custo_id.in_(dados.centros_custo or [0]),
        CentroResultadoCusto.centro_resultado_id != c.id)).first()
    if outros:
        raise RegraNegocio(f"Centro de custo já pertence ao centro de resultado {outros[1]}")
    service.registrar_vigencia_cr(db, c.id, set(dados.centros_custo))  # v5 12-03: atribuição com vigência histórica
    for antigo in db.scalars(select(CentroResultadoCusto).where(CentroResultadoCusto.centro_resultado_id == c.id)):
        db.delete(antigo)
    for antigo in db.scalars(select(CentroResultadoIndicador).where(CentroResultadoIndicador.centro_resultado_id == c.id)):
        db.delete(antigo)
    db.flush()
    for cc in set(dados.centros_custo):
        db.add(CentroResultadoCusto(centro_resultado_id=c.id, centro_custo_id=cc))
    for i in dados.indicadores:
        db.add(CentroResultadoIndicador(centro_resultado_id=c.id, **i.model_dump()))
    db.commit()
    return _cr_out(db, c)


@router.post("/centros-resultado", status_code=201)
def criar_centro_resultado(dados: CentroResultadoIn, ctx: Contexto = Depends(perm(UNI, "incluir")),
                           db: Session = Depends(get_db)):
    return _salvar_cr(db, CentroResultado(), dados)


@router.put("/centros-resultado/{id}")
def alterar_centro_resultado(id: int, dados: CentroResultadoIn, ctx: Contexto = Depends(perm(UNI, "alterar")),
                             db: Session = Depends(get_db)):
    return _salvar_cr(db, _obter(db, CentroResultado, id, "Centro de resultado"), dados)


@router.get("/centros-resultado/atribuicao")
def atribuicao_em(data: date, ctx: Contexto = Depends(perm(UNI, "consultar")), db: Session = Depends(get_db)):
    """A qual centro de resultado cada centro de custo pertencia na data (relatórios históricos)."""
    linhas = service.atribuicao_cr(db, data)
    if ctx.usuario.admin:
        return linhas
    meus = _centros_custo_permitidos(db, ctx, [l["centro_custo_id"] for l in linhas])  # claude-2 — pentest PT19
    return [l for l in linhas if l["centro_custo_id"] in meus]


@router.get("/centros-resultado/{id}/desempenho")
def desempenho_centro(id: int, ano: int, ctx: Contexto = Depends(perm(UNI, "consultar")), db: Session = Depends(get_db)):
    c = _obter(db, CentroResultado, id, "Centro de resultado")
    if not ctx.usuario.admin:  # claude-2 — pentest PT19: receita e margem de centros de custo de outra empresa
        from app.modules.corporativo.models import CentroResultadoCusto
        ccs = list(db.scalars(select(CentroResultadoCusto.centro_custo_id).where(
            CentroResultadoCusto.centro_resultado_id.in_(service._descendentes(db, c)))))
        if len(_centros_custo_permitidos(db, ctx, ccs)) != len(set(ccs)):
            raise HTTPException(404, "Centro de resultado não encontrado")
    return service.desempenho_centro(db, c, ano)


def _centros_custo_permitidos(db: Session, ctx: Contexto, ids) -> set[int]:
    from app.modules.contabil.models import CentroCusto
    from app.modules.seguranca.service import coligadas_permitidas
    minhas = {col.id for col in coligadas_permitidas(db, ctx.usuario)}
    ids = list(set(ids))
    return set(db.scalars(select(CentroCusto.id).where(CentroCusto.id.in_(ids or [0]),
                                                       CentroCusto.coligada_id.in_(minhas)))) if ids else set()


# ---- moedas e câmbio (ERP-0008) ------------------------------------------------------------------

class MoedaIn(BaseModel):
    codigo: str = Field(pattern=r"^[A-Za-z]{3}$")
    nome: str = Field(min_length=2, max_length=60)
    simbolo: str = Field(min_length=1, max_length=6)
    casas_decimais: int = Field(default=2, ge=0, le=8)
    arredondamento: Literal["NORMAL", "TRUNCAR"] = "NORMAL"
    dias_validade_cotacao: int = Field(default=5, ge=0, le=60)
    ativa: bool = True


class CotacaoIn(BaseModel):
    moeda_origem: str = Field(pattern=r"^[A-Za-z]{3}$")
    moeda_destino: str = Field(default="BRL", pattern=r"^[A-Za-z]{3}$")
    data: date
    tipo: Literal["PTAX", "COMPRA", "VENDA", "MEDIA", "FISCAL"] = "PTAX"
    valor: Decimal = Field(gt=0)


@router.get("/moedas")
def listar_moedas(ctx: Contexto = Depends(perm(MOE, "consultar")), db: Session = Depends(get_db)):
    saida = []
    for m in db.scalars(select(Moeda).order_by(Moeda.codigo)):
        ultima = db.scalar(select(Cotacao).where(Cotacao.moeda_origem == m.codigo).order_by(Cotacao.data.desc()))
        saida.append({**_linha(m), "ultima_cotacao": _linha(ultima) if ultima else None})
    return saida


@router.post("/moedas", status_code=201)
def criar_moeda(dados: MoedaIn, ctx: Contexto = Depends(perm(MOE, "incluir")), db: Session = Depends(get_db)):
    if db.scalar(select(Moeda.id).where(Moeda.codigo == dados.codigo.upper())):
        raise RegraNegocio("Moeda já cadastrada")
    m = Moeda(**{**dados.model_dump(), "codigo": dados.codigo.upper()})
    db.add(m)
    db.commit()
    return _linha(m)


@router.put("/moedas/{id}")
def alterar_moeda(id: int, dados: MoedaIn, ctx: Contexto = Depends(perm(MOE, "alterar")), db: Session = Depends(get_db)):
    m = _obter(db, Moeda, id, "Moeda")
    if dados.codigo.upper() != m.codigo:
        raise RegraNegocio("O código ISO da moeda não muda")
    for campo, valor in dados.model_dump(exclude={"codigo"}).items():
        setattr(m, campo, valor)
    db.commit()
    return _linha(m)


@router.get("/cotacoes")
def listar_cotacoes(moeda: str, de: date | None = None, ate: date | None = None,
                    ctx: Contexto = Depends(perm(MOE, "consultar")), db: Session = Depends(get_db)):
    st = select(Cotacao).where(Cotacao.moeda_origem == moeda.upper())
    if de:
        st = st.where(Cotacao.data >= de)
    if ate:
        st = st.where(Cotacao.data <= ate)
    return [_linha(c) for c in db.scalars(st.order_by(Cotacao.data.desc()).limit(500))]


@router.post("/cotacoes", status_code=201)
def registrar_cotacao(dados: CotacaoIn, ctx: Contexto = Depends(perm(MOE, "incluir")), db: Session = Depends(get_db)):
    c = service.registrar_cotacao(db, dados.moeda_origem, dados.moeda_destino, dados.data, dados.tipo, dados.valor,
                                  "MANUAL", ctx.usuario.id)
    db.commit()
    return _linha(c)


@router.post("/cotacoes/importar")
async def importar_cotacoes(moeda: str = Form(..., pattern=r"^[A-Za-z]{3}$"), tipo: str = Form("PTAX"),
                            arquivo: UploadFile = File(...), ctx: Contexto = Depends(perm(MOE, "incluir")),
                            db: Session = Depends(get_db)):
    if tipo not in ("PTAX", "COMPRA", "VENDA", "MEDIA", "FISCAL"):
        raise RegraNegocio("Tipo de taxa inválido")
    bruto = await arquivo.read()
    texto = bruto.decode("utf-8", errors="replace") if bruto[:3] != b"\xef\xbb\xbf" else bruto[3:].decode("utf-8")
    r = service.importar_cotacoes(db, moeda, texto, tipo, ctx.usuario.id)
    db.commit()
    return r


@router.post("/cotacoes/{moeda}/bcb")
def buscar_ptax(moeda: str, de: date, ate: date, ctx: Contexto = Depends(perm(MOE, "incluir")),
                db: Session = Depends(get_db)):
    if (ate - de).days > 366:
        raise RegraNegocio("Busque até um ano por vez")
    r = service.buscar_ptax(db, moeda, de, ate, ctx.usuario.id)
    db.commit()
    return r


@router.get("/cambio/converter")
def converter(valor: Decimal, origem: str, destino: str = "BRL", data: date | None = None, tipo: str = "PTAX",
              ctx: Contexto = Depends(perm(MOE, "consultar")), db: Session = Depends(get_db)):
    return service.converter(db, valor, origem, destino, data or date.today(), tipo)


# ---- calendário corporativo (ERP-0009) -----------------------------------------------------------

class DataEspecialIn(BaseModel):
    data: date
    descricao: str = Field(min_length=2, max_length=100)
    natureza: Literal["FERIADO", "PONTO_FACULTATIVO", "EXPEDIENTE_EXTRA"] = "FERIADO"
    abrangencia: Literal["NACIONAL", "ESTADUAL", "MUNICIPAL", "FILIAL"] = "NACIONAL"
    uf: str | None = Field(default=None, pattern=r"^[A-Za-z]{2}$")
    codigo_ibge: str | None = Field(default=None, pattern=r"^\d{7}$")
    filial_id: int | None = None
    recorrente: bool = False
    bancario: bool = False
    compensacao: str | None = Field(default=None, max_length=200)


class ExpedienteIn(BaseModel):
    sabado_util: bool = False
    domingo_util: bool = False
    ponto_facultativo_util: bool = False


def _validar_data(d: DataEspecialIn) -> None:
    exigido = {"ESTADUAL": d.uf, "MUNICIPAL": d.codigo_ibge, "FILIAL": d.filial_id}
    if d.abrangencia in exigido and not exigido[d.abrangencia]:
        campo = {"ESTADUAL": "a UF", "MUNICIPAL": "o código IBGE do município", "FILIAL": "a filial"}[d.abrangencia]
        raise RegraNegocio(f"Abrangência {d.abrangencia.lower()} exige {campo}")
    if d.bancario and d.natureza != "FERIADO":
        raise RegraNegocio("Exceção bancária é um fechamento: use a natureza FERIADO")


def _filial_permitida(ctx: Contexto, filial_id: int | None) -> int | None:
    """claude-2 — pentest PT06: filial informada pelo caminho/consulta precisa estar no alcance do usuário (antes, um
    usuário de outra empresa mudava os dias úteis de qualquer filial e, com isso, prazos e SLAs dela)."""
    if filial_id is None:
        return ctx.filial.id if ctx.filial else None
    if not ctx.usuario.admin and filial_id not in {f.id for f in ctx.filiais_permitidas}:
        raise HTTPException(404, "Filial não encontrada")
    return filial_id


@router.get("/calendario")
def ver_calendario(ano: int, filial_id: int | None = None, ctx: Contexto = Depends(perm(CAL, "consultar")),
                   db: Session = Depends(get_db)):
    return service.calendario(db, _filial_permitida(ctx, filial_id), ano)


@router.get("/calendario/dia-util")
def dia_util(data: date, filial_id: int | None = None, bancario: bool = False, regra: str = "POSTERGAR",
             ctx: Contexto = Depends(perm(CAL, "consultar")), db: Session = Depends(get_db)):
    f = _filial_permitida(ctx, filial_id)
    return {"data": data, "util": service.eh_dia_util(db, f, data, bancario),
            "ajustada": service.ajustar_dia_util(db, f, data, regra, bancario)}


@router.post("/calendario/datas", status_code=201)
def criar_data(dados: DataEspecialIn, ctx: Contexto = Depends(perm(CAL, "incluir")), db: Session = Depends(get_db)):
    _validar_data(dados)
    if dados.filial_id:
        _filial_permitida(ctx, dados.filial_id)
    d = DataEspecial(**{**dados.model_dump(), "uf": dados.uf.upper() if dados.uf else None})
    db.add(d)
    db.commit()
    return _linha(d)


@router.delete("/calendario/datas/{id}", status_code=204)
def excluir_data(id: int, ctx: Contexto = Depends(perm(CAL, "excluir")), db: Session = Depends(get_db)):
    d = _obter(db, DataEspecial, id, "Data")
    if d.filial_id:
        _filial_permitida(ctx, d.filial_id)
    db.delete(d)
    db.commit()


@router.get("/calendario/expediente/{filial_id}")
def ver_expediente(filial_id: int, ctx: Contexto = Depends(perm(CAL, "consultar")), db: Session = Depends(get_db)):
    _filial_permitida(ctx, filial_id)
    e = db.scalar(select(ExpedienteFilial).where(ExpedienteFilial.filial_id == filial_id))
    return _linha(e) if e else {"filial_id": filial_id, "sabado_util": False, "domingo_util": False,
                                "ponto_facultativo_util": False}


@router.put("/calendario/expediente/{filial_id}")
def definir_expediente(filial_id: int, dados: ExpedienteIn, ctx: Contexto = Depends(perm(CAL, "alterar")),
                       db: Session = Depends(get_db)):
    _filial_permitida(ctx, filial_id)
    e = db.scalar(select(ExpedienteFilial).where(ExpedienteFilial.filial_id == filial_id))
    if e is None:
        e = ExpedienteFilial(filial_id=filial_id)
        db.add(e)
    for campo, valor in dados.model_dump().items():
        setattr(e, campo, valor)
    db.commit()
    return _linha(e)


# ---- central de sequências (ERP-0010) ------------------------------------------------------------

class SequenciaConfigIn(BaseModel):
    descricao: str | None = Field(default=None, max_length=120)
    prefixo: str = Field(default="", max_length=10)
    sufixo: str = Field(default="", max_length=10)
    tamanho: int = Field(default=0, ge=0, le=15)
    reinicio: Literal["NUNCA", "ANUAL", "MENSAL"] = "NUNCA"


class AvancoIn(BaseModel):
    novo_ultimo: int = Field(gt=0)
    motivo: str = Field(min_length=10, max_length=200)


class ReservaIn(BaseModel):
    inicio: int = Field(gt=0)
    fim: int = Field(gt=0)
    motivo: str = Field(min_length=5, max_length=200)
    expira_em: date | None = None


def _seq(db: Session, escopo: str, ctx: Contexto) -> SequenciaDocumento:
    seq = db.scalar(select(SequenciaDocumento).where(SequenciaDocumento.escopo == escopo))
    permitidas = {c.id for c in coligadas_permitidas(db, ctx.usuario)}
    if seq is None or not service.escopo_visivel(db, escopo, permitidas):
        raise HTTPException(404, "Sequência não encontrada")
    return seq


@router.get("/sequencias")
def listar_sequencias(ctx: Contexto = Depends(perm(SEQ, "consultar")), db: Session = Depends(get_db)):
    permitidas = {c.id for c in coligadas_permitidas(db, ctx.usuario)}
    cfgs = {c.escopo: c for c in db.scalars(select(SequenciaConfig))}
    saida = []
    for s in db.scalars(select(SequenciaDocumento).order_by(SequenciaDocumento.escopo)):
        desc = service.descrever_escopo(db, s.escopo)
        if desc.get("coligada_id") not in permitidas:
            continue
        cfg = cfgs.get(s.escopo.split("#")[0])
        reservas = reservas_vigentes(db, s.escopo)
        proximo = s.ultimo + 1
        for r in reservas:
            if r.inicio <= proximo <= r.fim:
                proximo = r.fim + 1
        saida.append({"escopo": s.escopo, **desc, "descricao": cfg.descricao if cfg else None, "ultimo": s.ultimo,
                      "proximo": proximo, "proximo_formatado": service.formatar(cfg, proximo),
                      "prefixo": cfg.prefixo if cfg else "", "sufixo": cfg.sufixo if cfg else "",
                      "tamanho": cfg.tamanho if cfg else 0, "reinicio": cfg.reinicio if cfg else "NUNCA",
                      "periodo": desc.get("periodo"),
                      "reservas": [_linha(r) for r in reservas]})
    return saida


@router.put("/sequencias/{escopo}/config")
def configurar_sequencia(escopo: str, dados: SequenciaConfigIn, ctx: Contexto = Depends(perm(SEQ, "alterar")),
                         db: Session = Depends(get_db)):
    _seq(db, escopo, ctx)
    if "#" in escopo:
        raise RegraNegocio("Configure a sequência base (sem o exercício)")
    chave = escopo.split(":", 1)[-1]
    if dados.reinicio != "NUNCA" and chave.startswith(("NFE-", "NFCE", "CTE", "MDFE", "NFSE", "DPS")):
        raise RegraNegocio("Numeração de documento fiscal é contínua por série: não reinicia por exercício")
    cfg = db.scalar(select(SequenciaConfig).where(SequenciaConfig.escopo == escopo))
    if cfg is None:
        cfg = SequenciaConfig(escopo=escopo)
        db.add(cfg)
    for campo, valor in dados.model_dump().items():
        setattr(cfg, campo, valor)
    db.commit()
    return _linha(cfg)


@router.post("/sequencias/{escopo}/avancar")
def avancar_sequencia(escopo: str, dados: AvancoIn, ctx: Contexto = Depends(perm(SEQ, "alterar")),
                      db: Session = Depends(get_db)):
    from datetime import datetime

    from app.modules.seguranca.models import AuditoriaAlteracao
    anterior = _seq(db, escopo, ctx).ultimo
    seq = service.avancar_sequencia(db, escopo, dados.novo_ultimo)
    db.add(AuditoriaAlteracao(data_hora=datetime.now(), usuario_id=ctx.usuario.id, tabela="sequencias_documento",
                              registro_id=str(seq.id), operacao="UPDATE", campo="ultimo", valor_anterior=str(anterior),
                              valor_novo=f"{seq.ultimo} — {dados.motivo}"))
    db.commit()
    return {"escopo": escopo, "ultimo": seq.ultimo}


@router.post("/sequencias/{escopo}/reservas", status_code=201)
def reservar(escopo: str, dados: ReservaIn, ctx: Contexto = Depends(perm(SEQ, "incluir")), db: Session = Depends(get_db)):
    _seq(db, escopo, ctx)
    r = service.reservar_faixa(db, escopo, dados.inicio, dados.fim, dados.motivo, dados.expira_em, ctx.usuario.id)
    db.commit()
    return _linha(r)


@router.delete("/sequencias/reservas/{id}", status_code=204)
def cancelar_reserva(id: int, ctx: Contexto = Depends(perm(SEQ, "excluir")), db: Session = Depends(get_db)):
    from app.modules.core.models import ReservaNumeracao
    r = _obter(db, ReservaNumeracao, id, "Reserva")
    _seq(db, r.escopo, ctx)
    r.cancelada = True
    db.commit()


# ---- políticas corporativas (ERP-0011) -----------------------------------------------------------

class PoliticaIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=30)
    tipo: str = Field(min_length=2, max_length=30)
    titulo: str = Field(min_length=3, max_length=150)
    vigencia_inicial: date | None = None
    vigencia_final: date | None = None
    unidades: list[int] = []
    perfis: list[int] = []  # V10 F25: público-alvo por perfil (vazio = todos)
    excecoes_permitidas: str | None = None
    aprovador_id: int | None = None
    exige_ciencia: bool = True


class VersaoIn(BaseModel):
    alteracao: str = Field(min_length=3, max_length=500)
    texto: str = Field(min_length=10)


class DecisaoIn(BaseModel):
    aprovar: bool
    parecer: str | None = Field(default=None, max_length=500)


def _versao_out(v: VersaoPolitica) -> dict:
    return {**_linha(v, "anexo"), "tem_anexo": bool(v.anexo_nome)}


def _politica_out(p: Politica) -> dict:
    vig = service.versao_vigente(p)
    return {**_linha(p), "unidades": service.unidades_da_politica(p), "perfis": json.loads(p.perfis or "[]"),
            "revisao_vigente": vig.revisao if vig else None,
            "versoes": [_versao_out(v) for v in p.versoes]}


def _politica(db: Session, id: int) -> Politica:
    return _obter(db, Politica, id, "Política")


def _versao(p: Politica, revisao: int) -> VersaoPolitica:
    v = next((v for v in p.versoes if v.revisao == revisao), None)
    if v is None:
        raise HTTPException(404, "Revisão não encontrada")
    return v


@router.get("/politicas")
def listar_politicas(ctx: Contexto = Depends(perm(POL, "consultar")), db: Session = Depends(get_db)):
    return [_politica_out(p) for p in db.scalars(select(Politica).order_by(Politica.codigo))]


def _aplicar_politica(p: Politica, dados: PoliticaIn) -> None:
    if dados.vigencia_inicial and dados.vigencia_final and dados.vigencia_final < dados.vigencia_inicial:
        raise RegraNegocio("Vigência final antes da inicial")
    for campo, valor in dados.model_dump(exclude={"unidades", "perfis"}).items():
        setattr(p, campo, valor)
    p.unidades = json.dumps(sorted(set(dados.unidades)))
    p.perfis = json.dumps(sorted(set(dados.perfis)))


@router.post("/politicas", status_code=201)
def criar_politica(dados: PoliticaIn, ctx: Contexto = Depends(perm(POL, "incluir")), db: Session = Depends(get_db)):
    if db.scalar(select(Politica.id).where(Politica.codigo == dados.codigo)):
        raise RegraNegocio("Código de política já usado")
    p = Politica()
    _aplicar_politica(p, dados)
    db.add(p)
    db.commit()
    return _politica_out(p)


@router.put("/politicas/{id}")
def alterar_politica(id: int, dados: PoliticaIn, ctx: Contexto = Depends(perm(POL, "alterar")), db: Session = Depends(get_db)):
    p = _politica(db, id)
    if dados.codigo != p.codigo:
        raise RegraNegocio("O código da política não muda")
    _aplicar_politica(p, dados)
    db.commit()
    return _politica_out(p)


@router.post("/politicas/{id}/revogar")
def revogar_politica(id: int, ctx: Contexto = Depends(perm(POL, "aprovar")), db: Session = Depends(get_db)):
    p = _politica(db, id)
    p.estado = "REVOGADA"
    p.vigencia_final = p.vigencia_final or date.today()
    db.commit()
    return _politica_out(p)


@router.post("/politicas/{id}/versoes", status_code=201)
def criar_versao(id: int, dados: VersaoIn, ctx: Contexto = Depends(perm(POL, "alterar")), db: Session = Depends(get_db)):
    v = service.nova_versao(db, _politica(db, id), dados.alteracao, dados.texto, ctx.usuario.id)
    db.commit()
    return _versao_out(v)


@router.post("/politicas/{id}/versoes/{revisao}/anexo")
async def anexar(id: int, revisao: int, arquivo: UploadFile = File(...), ctx: Contexto = Depends(perm(POL, "alterar")),
                 db: Session = Depends(get_db)):
    v = _versao(_politica(db, id), revisao)
    if v.estado not in ("RASCUNHO", "REPROVADA"):
        raise RegraNegocio("Revisão enviada ou aprovada não muda o anexo")
    conteudo = await arquivo.read()
    if len(conteudo) > service.TAMANHO_ANEXO:
        raise RegraNegocio("Anexo maior que 5 MB")
    v.anexo, v.anexo_nome, v.anexo_tipo = conteudo, (arquivo.filename or "anexo")[:150], arquivo.content_type
    db.commit()
    return _versao_out(v)


@router.get("/politicas/{id}/versoes/{revisao}/anexo")
def baixar_anexo(id: int, revisao: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    v = _versao(_politica(db, id), revisao)
    if not v.anexo_nome:
        raise HTTPException(404, "Revisão sem anexo")
    return Response(v.anexo, media_type=v.anexo_tipo or "application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="{v.anexo_nome}"'})


@router.post("/politicas/{id}/versoes/{revisao}/enviar")
def enviar_versao(id: int, revisao: int, ctx: Contexto = Depends(perm(POL, "alterar")), db: Session = Depends(get_db)):
    v = service.enviar_versao(_versao(_politica(db, id), revisao))
    db.commit()
    return _versao_out(v)


@router.post("/politicas/{id}/versoes/{revisao}/decidir")
def decidir_versao(id: int, revisao: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(POL, "aprovar")),
                   db: Session = Depends(get_db)):
    p = _politica(db, id)
    v = service.decidir_versao(db, p, _versao(p, revisao), dados.aprovar, ctx.usuario.id, dados.parecer)
    db.commit()
    return _versao_out(v)


@router.get("/politicas/{id}/simular")
def simular_politica(id: int, ctx: Contexto = Depends(perm(POL, "consultar")), db: Session = Depends(get_db)):
    """Antes de publicar: políticas vigentes que conflitariam (mesmo tipo, unidade e vigência)."""
    return {"conflitos": service.conflitos_vigencia(db, _politica(db, id))}


@router.get("/politicas/{id}/ciencias")
def ciencias(id: int, ctx: Contexto = Depends(perm(POL, "consultar")), db: Session = Depends(get_db)):
    return service.ciencias(db, _politica(db, id))


# ciência: qualquer usuário autenticado lê a política vigente e registra que tomou conhecimento
@router.get("/minhas-politicas")
def minhas_politicas(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    pendentes = {x["politica_id"] for x in service.pendentes_do_usuario(db, ctx.usuario.id)}
    saida = []
    for p in db.scalars(select(Politica).where(Politica.estado == "VIGENTE").order_by(Politica.codigo)):
        if p.id not in pendentes and not service.no_publico(db, p, ctx.usuario.id) and not ctx.usuario.admin:
            continue
        v = service.versao_vigente(p)
        saida.append({"id": p.id, "codigo": p.codigo, "tipo": p.tipo, "titulo": p.titulo, "revisao": v.revisao,
                      "texto": v.texto, "tem_anexo": bool(v.anexo_nome), "aprovada_em": v.aprovada_em,
                      "pendente": p.id in pendentes and p.exige_ciencia,
                      "visualizada": bool(db.scalar(select(VisualizacaoPolitica.id).where(
                          VisualizacaoPolitica.versao_id == v.id, VisualizacaoPolitica.usuario_id == ctx.usuario.id)))})
    return saida


@router.post("/politicas/{id}/visualizar")
def visualizar_politica(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    x = service.registrar_visualizacao(db, _politica(db, id), ctx.usuario.id)
    db.commit()
    return {"versao_id": x.versao_id, "em": x.em}


@router.post("/politicas/{id}/ciencia")
def dar_ciencia(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    c = service.registrar_ciencia(db, _politica(db, id), ctx.usuario.id, ctx.coligada.id,
                                  ctx.filiais_ids[0] if ctx.filiais_ids else None)
    db.commit()
    return {"versao_id": c.versao_id, "em": c.em, "documento_id": c.documento_id}


# ---- organograma e hierarquia de chefias (ERP-0005) -----------------------------------------------

ORG = "CORP_ORGANOGRAMA"


class NoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    nome: str = Field(min_length=2, max_length=120)
    tipo: str = "SETOR"
    pai_id: int | None = None
    chefe_id: int | None = None
    substituto_id: int | None = None
    departamento_id: int | None = None
    centro_custo_id: int | None = None
    filial_id: int | None = None
    ordem: int = 0
    ativo: bool = True


def _no(db: Session, id: int, ctx: Contexto):
    from app.modules.corporativo.models import NoOrganograma
    n = db.get(NoOrganograma, id)
    if n is None or n.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Área não encontrada")
    return n


@router.get("/organograma")
def organograma(incluir_inativos: bool = False, ctx: Contexto = Depends(perm(ORG, "consultar")), db: Session = Depends(get_db)):
    return service.arvore_organograma(db, ctx.coligada.id, incluir_inativos)


@router.post("/organograma", status_code=201)
def criar_no(dados: NoIn, ctx: Contexto = Depends(perm(ORG, "incluir")), db: Session = Depends(get_db)):
    from app.modules.corporativo.models import NoOrganograma
    valores = {**dados.model_dump(), "codigo": dados.codigo.upper(), "tipo": dados.tipo.upper()}
    if db.scalar(select(NoOrganograma.id).where(NoOrganograma.coligada_id == ctx.coligada.id,
                                                NoOrganograma.codigo == valores["codigo"])):
        raise RegraNegocio("Já existe área com esse código")
    n = NoOrganograma(coligada_id=ctx.coligada.id)
    service.validar_no(db, n, valores)
    for k, v in valores.items():
        setattr(n, k, v)
    db.add(n)
    db.commit()
    return _linha(n)


@router.put("/organograma/{id}")
def alterar_no(id: int, dados: NoIn, ctx: Contexto = Depends(perm(ORG, "alterar")), db: Session = Depends(get_db)):
    from app.modules.corporativo.models import NoOrganograma
    n = _no(db, id, ctx)
    valores = {**dados.model_dump(), "codigo": n.codigo, "tipo": dados.tipo.upper()}
    service.validar_no(db, n, valores)
    if not dados.ativo and db.scalar(select(NoOrganograma.id).where(NoOrganograma.pai_id == n.id, NoOrganograma.ativo.is_(True))):
        raise RegraNegocio("Inative ou mova as áreas subordinadas antes")
    for k, v in valores.items():
        setattr(n, k, v)
    db.commit()
    return _linha(n)


@router.get("/organograma/{id}/cadeia")
def cadeia(id: int, ctx: Contexto = Depends(perm(ORG, "consultar")), db: Session = Depends(get_db)):
    return service.cadeia_de_chefia(db, _no(db, id, ctx).id)


@router.get("/organograma/superior/{usuario_id}")
def superior(usuario_id: int, ctx: Contexto = Depends(perm(ORG, "consultar")), db: Session = Depends(get_db)):
    return service.superior_imediato(db, ctx.coligada.id, usuario_id)
