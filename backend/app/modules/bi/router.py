"""Rotas do BI analytics e inteligência (Atlas ERP-0384 a ERP-0396) — claude-1.

Cada rota exige o recurso da tela; o número de cada métrica exige, além disso, a permissão de consulta do
módulo de origem (ex.: faturamento exige MOV_VENDA). Tudo é limitado à coligada ativa e às filiais permitidas.
"""
import json
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.bi import inteligencia as intel, metricas as mt, service as bi
from app.modules.bi.models import (
    AgendamentoBI, AlertaBI, AnomaliaBI, AuditoriaDadosBI, CardDashboard, DashboardBI, ExecucaoRelatorioBI,
    IndicadorBI, InconsistenciaBI, NotificacaoAlertaBI, PrevisaoBI, RegraAnomaliaBI, RelatorioBI,
)
from app.modules.core.models import Usuario
from app.modules.seguranca.service import Contexto, coligadas_permitidas, perm

router = APIRouter(prefix="/bi", tags=["BI analytics e inteligência"])

PAINEL, IND, REL, DASH = "BI_PAINEL", "BI_INDICADORES", "BI_RELATORIOS", "BI_DASHBOARDS"
AGING, MARGEM, FLUXO, PREV = "BI_AGING", "BI_MARGEM", "BI_FLUXO", "BI_PREVISOES"
ANOM, ALER, AGEN, AUD = "BI_ANOMALIAS", "BI_ALERTAS", "BI_AGENDADOS", "BI_AUDITORIA"


def _periodo(inicio: date | None, fim: date | None) -> tuple[date, date]:
    hoje = date.today()
    ini, fim = inicio or hoje.replace(day=1), fim or hoje
    if fim < ini:
        raise RegraNegocio("Data final anterior à inicial")
    if (fim - ini).days > 3660:
        raise RegraNegocio("Período máximo de 10 anos")
    return ini, fim


def _da_coligada(db: Session, modelo, id: int, ctx: Contexto, nome: str):
    obj = db.get(modelo, id)
    if obj is None or obj.coligada_id != ctx.coligada.id:
        raise HTTPException(404, f"{nome} não encontrado")
    return obj


# ---- catálogo, painel executivo e rastreio (ERP-0384) ---------------------------------------------------------

@router.get("/metricas")
def listar_metricas(ctx: Contexto = Depends(perm(PAINEL, "consultar"))):
    return bi.catalogo(ctx)


@router.get("/metricas/{codigo}/documentos")
def rastrear_metrica(codigo: str, inicio: date | None = None, fim: date | None = None,
                     ctx: Contexto = Depends(perm(PAINEL, "consultar")), db: Session = Depends(get_db)):
    ini, fim = _periodo(inicio, fim)
    return bi.rastrear(db, ctx, codigo.upper(), ini, fim)


@router.get("/metricas/{codigo}/serie")
def serie_metrica(codigo: str, meses: int = 12, ctx: Contexto = Depends(perm(PAINEL, "consultar")),
                  db: Session = Depends(get_db)):
    return bi.serie(db, ctx, codigo.upper(), meses)


@router.get("/executivo")
def painel_executivo(inicio: date | None = None, fim: date | None = None, modulo: str | None = None,
                     ctx: Contexto = Depends(perm(PAINEL, "consultar")), db: Session = Depends(get_db)):
    ini, fim = _periodo(inicio, fim)
    from app.modules.bi import cache  # claude-2 — V10-BI-02: cache por escopo do usuário, com horário do snapshot
    return cache.painel_executivo(db, ctx, ini, fim, modulo)


@router.get("/usuarios")
def usuarios_da_coligada(ctx: Contexto = Depends(perm(PAINEL, "consultar")), db: Session = Depends(get_db)):
    """Usuários ativos com acesso à coligada (destinatários de alertas e relatórios)."""
    return [{"id": u.id, "nome": u.nome, "email": u.email}
            for u in db.scalars(select(Usuario).where(Usuario.ativo).order_by(Usuario.nome))
            if ctx.coligada.id in {c.id for c in coligadas_permitidas(db, u)}]


# ---- indicadores com metas e desvios -------------------------------------------------------------------------

class IndicadorIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=30)
    nome: str = Field(min_length=2, max_length=120)
    modulo: str = Field(default="GERAL", max_length=20)
    formula: str = Field(min_length=1, max_length=500)
    unidade: Literal["MOEDA", "PERCENTUAL", "NUMERO", "DIAS"] = "MOEDA"
    meta: Decimal | None = None
    sentido: Literal["MAIOR", "MENOR"] = "MAIOR"
    tolerancia_percentual: Decimal = Field(default=Decimal(10), ge=0, le=100)
    responsavel_id: int | None = None
    exibir_painel: bool = True
    ativo: bool = True


def _indicador_out(i: IndicadorBI) -> dict:
    return {"id": i.id, "codigo": i.codigo, "nome": i.nome, "modulo": i.modulo, "formula": i.formula,
            "unidade": i.unidade, "meta": float(i.meta) if i.meta is not None else None, "sentido": i.sentido,
            "tolerancia_percentual": float(i.tolerancia_percentual), "responsavel_id": i.responsavel_id,
            "exibir_painel": i.exibir_painel, "ativo": i.ativo}


@router.get("/indicadores")
def listar_indicadores(ctx: Contexto = Depends(perm(IND, "consultar")), db: Session = Depends(get_db)):
    return [_indicador_out(i) for i in db.scalars(select(IndicadorBI).where(
        IndicadorBI.coligada_id == ctx.coligada.id).order_by(IndicadorBI.codigo))]


@router.get("/indicadores/desvios")
def desvios(inicio: date | None = None, fim: date | None = None, ctx: Contexto = Depends(perm(IND, "consultar")),
            db: Session = Depends(get_db)):
    ini, fim = _periodo(inicio, fim)
    return {"inicio": ini, "fim": fim, "indicadores": bi.desvios(db, ctx, ini, fim)}


class TesteFormulaIn(BaseModel):
    formula: str = Field(min_length=1, max_length=500)
    inicio: date | None = None
    fim: date | None = None


@router.post("/indicadores/testar")
def testar_formula(dados: TesteFormulaIn, ctx: Contexto = Depends(perm(IND, "consultar")),
                   db: Session = Depends(get_db)):
    ini, fim = _periodo(dados.inicio, dados.fim)
    teste = IndicadorBI(id=0, codigo="TESTE", nome="Teste", modulo="GERAL", formula=dados.formula, unidade="NUMERO",
                        sentido="MAIOR", tolerancia_percentual=Decimal(0), exibir_painel=False, ativo=True)
    return bi.avaliar_indicador(db, ctx, teste, ini, fim)


def _salvar_indicador(db: Session, ctx: Contexto, dados: IndicadorIn, ind: IndicadorBI | None) -> IndicadorBI:
    d = dados.model_dump()
    bi.validar_indicador(db, ctx.coligada.id, d, ind)
    if d["responsavel_id"]:
        intel.validar_destinatarios(db, ctx.coligada.id, [d["responsavel_id"]])
    formula_anterior = ind.formula if ind is not None else None
    ind = ind or IndicadorBI(coligada_id=ctx.coligada.id)
    for k, v in d.items():
        setattr(ind, k, v)
    db.add(ind)
    db.flush()
    from app.modules.bi.catalogo_v5 import registrar_formula
    registrar_formula(db, ind, formula_anterior, ctx.usuario.nome)  # INT-007: fórmula versionada
    db.commit()
    return ind


@router.post("/indicadores", status_code=201)
def criar_indicador(dados: IndicadorIn, ctx: Contexto = Depends(perm(IND, "incluir")), db: Session = Depends(get_db)):
    return _indicador_out(_salvar_indicador(db, ctx, dados, None))


@router.put("/indicadores/{id}")
def alterar_indicador(id: int, dados: IndicadorIn, ctx: Contexto = Depends(perm(IND, "alterar")),
                      db: Session = Depends(get_db)):
    return _indicador_out(_salvar_indicador(db, ctx, dados, _da_coligada(db, IndicadorBI, id, ctx, "Indicador")))


@router.delete("/indicadores/{id}", status_code=204)
def excluir_indicador(id: int, ctx: Contexto = Depends(perm(IND, "excluir")), db: Session = Depends(get_db)):
    ind = _da_coligada(db, IndicadorBI, id, ctx, "Indicador")
    ref = f"KPI:{ind.codigo}"
    em_uso = db.scalar(select(CardDashboard.id).join(DashboardBI).where(
        DashboardBI.coligada_id == ctx.coligada.id, CardDashboard.metrica == ref)) or db.scalar(
        select(AlertaBI.id).where(AlertaBI.coligada_id == ctx.coligada.id, AlertaBI.indicador == ref))
    if em_uso:
        raise RegraNegocio("Indicador em uso em dashboard ou alerta: inative-o em vez de excluir")
    db.delete(ind)
    db.commit()


@router.post("/indicadores/padrao")
def carregar_padrao(ctx: Contexto = Depends(perm(IND, "incluir")), db: Session = Depends(get_db)):
    criados = bi.carregar_padrao(db, ctx.coligada.id)
    db.commit()
    return {"criados": criados}


@router.get("/indicadores/{id}/rastreio")
def rastreio_indicador(id: int, inicio: date | None = None, fim: date | None = None,
                       ctx: Contexto = Depends(perm(IND, "consultar")), db: Session = Depends(get_db)):
    ini, fim = _periodo(inicio, fim)
    return bi.rastreio_indicador(db, ctx, _da_coligada(db, IndicadorBI, id, ctx, "Indicador"), ini, fim)


@router.get("/indicadores/{id}/historico")
def historico_indicador(id: int, meses: int = 6, ctx: Contexto = Depends(perm(IND, "consultar")),
                        db: Session = Depends(get_db)):
    return bi.historico_indicador(db, ctx, _da_coligada(db, IndicadorBI, id, ctx, "Indicador"), meses)


# ---- construtor de relatórios e relatórios gerenciais (ERP-0385) --------------------------------------------

@router.get("/datasets")
def datasets(ctx: Contexto = Depends(perm(REL, "consultar"))):
    from app.modules.consultas import cubos as cb
    return [{"chave": c.chave, "nome": c.nome, "descricao": c.descricao, "tem_periodo": c.data is not None,
             "dimensoes": [{"chave": k, "rotulo": v[0]} for k, v in c.dimensoes.items()],
             "medidas": [{"chave": k, "rotulo": v[0], "formato": v[2]} for k, v in c.medidas.items()]}
            for c in cb.CUBOS.values() if ctx.pode(c.recurso, "consultar")]


class FiltroIn(BaseModel):
    campo: str
    operador: str = "="
    valor: str | float | int
    tipo: Literal["TEXTO", "NUMERO", "DATA"] = "TEXTO"


class RelatorioIn(BaseModel):
    nome: str = Field(min_length=2, max_length=120)
    tipo: Literal["CONSULTA", "AGING", "MARGEM", "FLUXO", "INDICADORES", "EXECUTIVO"] = "CONSULTA"
    dataset: str | None = None
    campos: list[str] = []
    metricas: list[str] = []
    filtros: list[FiltroIn] = []
    ordenacao: str | None = None
    limite_linhas: int = 1000
    periodo: str = "MES_ATUAL"
    data_de: date | None = None
    data_ate: date | None = None
    parametros: dict = {}
    exportacao_autorizada: bool = True
    compartilhado: bool = False


@router.get("/relatorios")
def listar_relatorios(tipo: str | None = None, ctx: Contexto = Depends(perm(REL, "consultar")),
                      db: Session = Depends(get_db)):
    stmt = select(RelatorioBI).where(RelatorioBI.coligada_id == ctx.coligada.id,
                                     or_(RelatorioBI.compartilhado, RelatorioBI.proprietario_id == ctx.usuario.id))
    if tipo:
        stmt = stmt.where(RelatorioBI.tipo == tipo)
    return [bi.relatorio_out(r) for r in db.scalars(stmt.order_by(RelatorioBI.nome))]


def _salvar_relatorio(db: Session, ctx: Contexto, dados: RelatorioIn, r: RelatorioBI | None) -> RelatorioBI:
    d = dados.model_dump()
    bi.validar_relatorio(ctx, d)
    if r is not None and r.proprietario_id != ctx.usuario.id and not ctx.usuario.admin:
        raise HTTPException(403, "Somente o autor altera o relatório")
    r = r or RelatorioBI(coligada_id=ctx.coligada.id, proprietario_id=ctx.usuario.id)
    bi.aplicar_relatorio(r, d)
    db.add(r)
    db.commit()
    return r


@router.post("/relatorios", status_code=201)
def criar_relatorio(dados: RelatorioIn, ctx: Contexto = Depends(perm(REL, "incluir")), db: Session = Depends(get_db)):
    return bi.relatorio_out(_salvar_relatorio(db, ctx, dados, None))


@router.put("/relatorios/{id}")
def alterar_relatorio(id: int, dados: RelatorioIn, ctx: Contexto = Depends(perm(REL, "alterar")),
                      db: Session = Depends(get_db)):
    return bi.relatorio_out(_salvar_relatorio(db, ctx, dados, bi.relatorio_visivel(db, ctx, id)))


@router.delete("/relatorios/{id}", status_code=204)
def excluir_relatorio(id: int, ctx: Contexto = Depends(perm(REL, "excluir")), db: Session = Depends(get_db)):
    r = bi.relatorio_visivel(db, ctx, id)
    if r.proprietario_id != ctx.usuario.id and not ctx.usuario.admin:
        raise HTTPException(403, "Somente o autor exclui o relatório")
    if db.scalar(select(AgendamentoBI.id).where(AgendamentoBI.relatorio_id == r.id)) or db.scalar(
            select(ExecucaoRelatorioBI.id).where(ExecucaoRelatorioBI.relatorio_id == r.id)):
        raise RegraNegocio("Relatório com agendamento ou execuções: exclua o agendamento antes")
    if db.scalar(select(CardDashboard.id).where(CardDashboard.metrica == f"REL:{r.id}")):
        raise RegraNegocio("Relatório usado em dashboard")
    db.delete(r)
    db.commit()


@router.post("/relatorios/previa")
def previa_relatorio(dados: RelatorioIn, ctx: Contexto = Depends(perm(REL, "executar")), db: Session = Depends(get_db)):
    d = dados.model_dump()
    bi.validar_relatorio(ctx, d)
    r = RelatorioBI(coligada_id=ctx.coligada.id, proprietario_id=ctx.usuario.id)
    bi.aplicar_relatorio(r, d)
    return bi.executar_relatorio(db, ctx, r)


@router.post("/relatorios/{id}/executar")
def executar_relatorio(id: int, ctx: Contexto = Depends(perm(REL, "executar")), db: Session = Depends(get_db)):
    return bi.executar_relatorio(db, ctx, bi.relatorio_visivel(db, ctx, id))


@router.post("/relatorios/{id}/exportar")
def exportar_relatorio(id: int, formato: Literal["xlsx", "pdf", "csv"] = "xlsx",
                       ctx: Contexto = Depends(perm(REL, "exportar")), db: Session = Depends(get_db)):
    conteudo, nome, tipo = bi.exportar_relatorio(db, ctx, bi.relatorio_visivel(db, ctx, id), formato)
    return Response(conteudo, media_type=tipo, headers={"Content-Disposition": f'attachment; filename="{nome}"'})


# ---- dashboards configuráveis (ERP-0388) -------------------------------------------------------------------

class CardIn(BaseModel):
    titulo: str = Field(min_length=1, max_length=80)
    tipo_grafico: str
    metrica: str = Field(min_length=2, max_length=40)
    filtros: dict = {}
    posicao: int = Field(ge=1, le=99)
    largura: int = Field(default=1, ge=1, le=4)


class DashboardIn(BaseModel):
    nome: str = Field(min_length=2, max_length=120)
    fonte_dados: Literal["METRICAS", "INDICADORES", "MISTA"] = "MISTA"
    layout: int = 3
    periodicidade_atualizacao: str = "MANUAL"
    periodo: str = "MES_ATUAL"
    compartilhamento: str = "PRIVADO"
    perfis: list[int] = []
    cards: list[CardIn] = []


@router.get("/dashboards")
def listar_dashboards(ctx: Contexto = Depends(perm(DASH, "consultar")), db: Session = Depends(get_db)):
    return [bi.dashboard_out(d, ctx) for d in db.scalars(select(DashboardBI).where(
        DashboardBI.coligada_id == ctx.coligada.id).order_by(DashboardBI.nome)) if bi.dashboard_visivel(db, ctx, d)]


def _dashboard(db: Session, ctx: Contexto, id: int, dono: bool = False) -> DashboardBI:
    d = db.get(DashboardBI, id)
    if d is None or not bi.dashboard_visivel(db, ctx, d):
        raise HTTPException(404, "Dashboard não encontrado")
    if dono and d.proprietario_id != ctx.usuario.id and not ctx.usuario.admin:
        raise HTTPException(403, "Somente o proprietário altera o dashboard")
    return d


def _salvar_dashboard(db: Session, ctx: Contexto, dados: DashboardIn, d: DashboardBI | None) -> DashboardBI:
    corpo = dados.model_dump()
    bi.validar_dashboard(db, ctx, corpo)
    d = d or DashboardBI(coligada_id=ctx.coligada.id, proprietario_id=ctx.usuario.id)
    bi.aplicar_dashboard(d, corpo)
    db.add(d)
    db.commit()
    db.refresh(d)
    return d


@router.post("/dashboards", status_code=201)
def criar_dashboard(dados: DashboardIn, ctx: Contexto = Depends(perm(DASH, "incluir")), db: Session = Depends(get_db)):
    return bi.dashboard_out(_salvar_dashboard(db, ctx, dados, None), ctx)


@router.put("/dashboards/{id}")
def alterar_dashboard(id: int, dados: DashboardIn, ctx: Contexto = Depends(perm(DASH, "alterar")),
                      db: Session = Depends(get_db)):
    return bi.dashboard_out(_salvar_dashboard(db, ctx, dados, _dashboard(db, ctx, id, True)), ctx)


@router.delete("/dashboards/{id}", status_code=204)
def excluir_dashboard(id: int, ctx: Contexto = Depends(perm(DASH, "excluir")), db: Session = Depends(get_db)):
    db.delete(_dashboard(db, ctx, id, True))
    db.commit()


@router.get("/dashboards/{id}/dados")
def dados_dashboard(id: int, ctx: Contexto = Depends(perm(DASH, "consultar")), db: Session = Depends(get_db)):
    return bi.dados_dashboard(db, ctx, _dashboard(db, ctx, id))


# ---- relatórios financeiros: aging, margem e projeção de caixa (ERP-0389 a ERP-0391) -------------------------

@router.get("/aging")
def aging(tipo: Literal["RECEBER", "PAGAR"] = "RECEBER", data_corte: date | None = None, faixas: str = "30,60,90,180",
          encargos: bool = True, parceiro_id: int | None = None, ctx: Contexto = Depends(perm(AGING, "consultar")),
          db: Session = Depends(get_db)):
    try:
        limites = [int(x) for x in faixas.split(",") if x.strip()]
    except ValueError:
        raise RegraNegocio("Faixas de atraso: números inteiros separados por vírgula") from None
    return bi.aging(db, ctx, tipo, data_corte or date.today(), limites, encargos, parceiro_id)


@router.get("/margem")
def margem(inicio: date | None = None, fim: date | None = None, agrupar: str = "SKU", canal_id: int | None = None,
           marca_id: int | None = None, produto_id: int | None = None, vendedor_id: int | None = None,
           ctx: Contexto = Depends(perm(MARGEM, "consultar")), db: Session = Depends(get_db)):
    ini, fim = _periodo(inicio, fim)
    return bi.margem(db, ctx, ini, fim, agrupar.upper(), canal_id, marca_id, produto_id, vendedor_id)


@router.get("/margem/filtros")
def filtros_margem(ctx: Contexto = Depends(perm(MARGEM, "consultar")), db: Session = Depends(get_db)):
    from app.modules.cadastros.mestres_models import Marca
    from app.modules.comercial.models import Canal
    return {"canais": [{"id": c.id, "nome": c.nome} for c in db.scalars(
                select(Canal).where(Canal.coligada_id == ctx.coligada.id).order_by(Canal.nome))],
            "marcas": [{"id": m.id, "nome": m.nome} for m in db.scalars(select(Marca).order_by(Marca.nome))]}


class FluxoIn(BaseModel):
    horizonte_dias: int = 30
    cenario: str = "REALISTA"
    probabilidade_recebimento: Decimal | None = None
    saldo_minimo: Decimal = Decimal(0)
    conta_bancaria_id: int | None = None
    incluir_pedidos: bool = True
    incluir_recorrentes: bool = True


@router.post("/fluxo/projecao")
def projecao_fluxo(dados: FluxoIn, ctx: Contexto = Depends(perm(FLUXO, "consultar")), db: Session = Depends(get_db)):
    return bi.projecao_fluxo(db, ctx, **dados.model_dump())


# ---- previsão estatística (ERP-0392) -------------------------------------------------------------------------

class PrevisaoIn(BaseModel):
    nome: str = Field(min_length=2, max_length=120)
    variavel_alvo: str = Field(min_length=2, max_length=40)
    metodo: Literal["MEDIA_MOVEL", "TENDENCIA_LINEAR", "SAZONAL"] = "TENDENCIA_LINEAR"
    janela_treinamento: int = 12
    horizonte: int = 3
    confianca: Literal[80, 90, 95] = 95
    premissas: str | None = Field(default=None, max_length=2000)


def _previsao_out(db: Session, ctx: Contexto, p: PrevisaoBI, detalhe: bool = False) -> dict:
    out = {"id": p.id, "nome": p.nome, "variavel_alvo": p.variavel_alvo,
           "variavel_nome": mt.METRICAS[p.variavel_alvo].nome if p.variavel_alvo in mt.METRICAS else p.variavel_alvo,
           "metodo": p.metodo, "janela_treinamento": p.janela_treinamento, "horizonte": p.horizonte,
           "confianca": p.confianca, "premissas": p.premissas, "dataset_versao": p.dataset_versao,
           "periodos_usados": p.periodos_usados, "mape": float(p.mape) if p.mape is not None else None,
           "validacao": p.validacao, "parametros": json.loads(p.parametros_modelo or "{}")}
    if detalhe:
        out["pontos"] = [{"competencia": x.competencia, "tipo": x.tipo, "valor": float(x.valor),
                          "ajustado": float(x.ajustado) if x.ajustado is not None else None,
                          "inferior": float(x.inferior) if x.inferior is not None else None,
                          "superior": float(x.superior) if x.superior is not None else None} for x in p.pontos]
        out["acuracia"] = intel.acuracia(db, ctx, p)
    return out


@router.get("/previsoes")
def listar_previsoes(ctx: Contexto = Depends(perm(PREV, "consultar")), db: Session = Depends(get_db)):
    return [_previsao_out(db, ctx, p) for p in db.scalars(select(PrevisaoBI).where(
        PrevisaoBI.coligada_id == ctx.coligada.id).order_by(PrevisaoBI.id.desc()))]


@router.get("/previsoes/{id}")
def obter_previsao(id: int, ctx: Contexto = Depends(perm(PREV, "consultar")), db: Session = Depends(get_db)):
    return _previsao_out(db, ctx, _da_coligada(db, PrevisaoBI, id, ctx, "Previsão"), True)


def _salvar_previsao(db: Session, ctx: Contexto, dados: PrevisaoIn, p: PrevisaoBI | None) -> PrevisaoBI:
    p = p or PrevisaoBI(coligada_id=ctx.coligada.id, criado_por=ctx.usuario.id, filiais="[]")
    for k, v in dados.model_dump().items():
        setattr(p, k, v.upper() if k == "variavel_alvo" else v)
    db.add(p)
    intel.calcular_previsao(db, ctx, p)
    db.commit()
    return p


@router.post("/previsoes", status_code=201)
def criar_previsao(dados: PrevisaoIn, ctx: Contexto = Depends(perm(PREV, "incluir")), db: Session = Depends(get_db)):
    return _previsao_out(db, ctx, _salvar_previsao(db, ctx, dados, None), True)


@router.put("/previsoes/{id}")
def alterar_previsao(id: int, dados: PrevisaoIn, ctx: Contexto = Depends(perm(PREV, "alterar")),
                     db: Session = Depends(get_db)):
    p = _da_coligada(db, PrevisaoBI, id, ctx, "Previsão")
    return _previsao_out(db, ctx, _salvar_previsao(db, ctx, dados, p), True)


@router.post("/previsoes/{id}/recalcular")
def recalcular_previsao(id: int, ctx: Contexto = Depends(perm(PREV, "executar")), db: Session = Depends(get_db)):
    p = intel.calcular_previsao(db, ctx, _da_coligada(db, PrevisaoBI, id, ctx, "Previsão"))
    db.commit()
    return _previsao_out(db, ctx, p, True)


@router.delete("/previsoes/{id}", status_code=204)
def excluir_previsao(id: int, ctx: Contexto = Depends(perm(PREV, "excluir")), db: Session = Depends(get_db)):
    db.delete(_da_coligada(db, PrevisaoBI, id, ctx, "Previsão"))
    db.commit()


# ---- detecção de anomalias (ERP-0393) ------------------------------------------------------------------------

class RegraAnomaliaIn(BaseModel):
    nome: str = Field(min_length=2, max_length=120)
    processo: str
    metodo: str
    limite_sensibilidade: Decimal = Decimal(3)
    janela_dias: int = 90
    responsavel_id: int
    ativa: bool = True


def _regra_out(r: RegraAnomaliaBI, db: Session) -> dict:
    abertos = db.scalar(select(func.count()).select_from(AnomaliaBI).where(
        AnomaliaBI.regra_id == r.id, AnomaliaBI.estado != "ENCERRADO"))
    return {"id": r.id, "nome": r.nome, "processo": r.processo, "metodo": r.metodo,
            "limite_sensibilidade": float(r.limite_sensibilidade), "janela_dias": r.janela_dias,
            "responsavel_id": r.responsavel_id, "ativa": r.ativa, "ultima_execucao": r.ultima_execucao,
            "alertas_abertos": abertos}


@router.get("/anomalias/regras")
def listar_regras_anomalia(ctx: Contexto = Depends(perm(ANOM, "consultar")), db: Session = Depends(get_db)):
    return [_regra_out(r, db) for r in db.scalars(select(RegraAnomaliaBI).where(
        RegraAnomaliaBI.coligada_id == ctx.coligada.id).order_by(RegraAnomaliaBI.nome))]


def _salvar_regra(db: Session, ctx: Contexto, dados: RegraAnomaliaIn, r: RegraAnomaliaBI | None) -> RegraAnomaliaBI:
    d = dados.model_dump()
    intel.validar_regra_anomalia(d)
    intel.validar_destinatarios(db, ctx.coligada.id, [d["responsavel_id"]])
    r = r or RegraAnomaliaBI(coligada_id=ctx.coligada.id)
    for k, v in d.items():
        setattr(r, k, v)
    db.add(r)
    db.commit()
    return r


@router.post("/anomalias/regras", status_code=201)
def criar_regra_anomalia(dados: RegraAnomaliaIn, ctx: Contexto = Depends(perm(ANOM, "incluir")),
                         db: Session = Depends(get_db)):
    return _regra_out(_salvar_regra(db, ctx, dados, None), db)


@router.put("/anomalias/regras/{id}")
def alterar_regra_anomalia(id: int, dados: RegraAnomaliaIn, ctx: Contexto = Depends(perm(ANOM, "alterar")),
                           db: Session = Depends(get_db)):
    return _regra_out(_salvar_regra(db, ctx, dados, _da_coligada(db, RegraAnomaliaBI, id, ctx, "Regra")), db)


@router.delete("/anomalias/regras/{id}", status_code=204)
def excluir_regra_anomalia(id: int, ctx: Contexto = Depends(perm(ANOM, "excluir")), db: Session = Depends(get_db)):
    r = _da_coligada(db, RegraAnomaliaBI, id, ctx, "Regra")
    if db.scalar(select(AnomaliaBI.id).where(AnomaliaBI.regra_id == r.id)):
        raise RegraNegocio("Regra com alertas registrados: inative-a em vez de excluir")
    db.delete(r)
    db.commit()


@router.post("/anomalias/regras/{id}/executar")
def executar_regra_anomalia(id: int, ctx: Contexto = Depends(perm(ANOM, "executar")), db: Session = Depends(get_db)):
    r = _da_coligada(db, RegraAnomaliaBI, id, ctx, "Regra")
    if not r.ativa:
        raise RegraNegocio("Regra inativa")
    res = intel.executar_regra(db, ctx, r)
    db.commit()
    return res


def _anomalia_out(a: AnomaliaBI) -> dict:
    return {"id": a.id, "regra_id": a.regra_id, "documento_tipo": a.documento_tipo, "documento_id": a.documento_id,
            "documento": a.documento, "parceiro": a.parceiro, "data_documento": a.data_documento,
            "valor": float(a.valor), "score": float(a.score), "motivo": a.motivo, "explicacao": a.explicacao,
            "estado": a.estado, "decisao": a.decisao, "justificativa": a.justificativa, "detectado_em": a.detectado_em,
            "revisado_por": a.revisado_por, "revisado_em": a.revisado_em,
            "link": intel.link_documento(a.documento_tipo, a.documento_id, a.documento)}


@router.get("/anomalias")
def listar_anomalias(estado: str | None = None, regra_id: int | None = None,
                     ctx: Contexto = Depends(perm(ANOM, "consultar")), db: Session = Depends(get_db)):
    stmt = select(AnomaliaBI).where(AnomaliaBI.coligada_id == ctx.coligada.id,
                                    AnomaliaBI.filial_id.in_(ctx.filiais_ids or [0]))
    if estado:
        stmt = stmt.where(AnomaliaBI.estado == estado)
    if regra_id:
        stmt = stmt.where(AnomaliaBI.regra_id == regra_id)
    return [_anomalia_out(a) for a in db.scalars(stmt.order_by(AnomaliaBI.id.desc()).limit(1000))]


def _anomalia(db: Session, ctx: Contexto, id: int) -> AnomaliaBI:
    a = _da_coligada(db, AnomaliaBI, id, ctx, "Alerta de anomalia")
    if a.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Alerta de anomalia não encontrado")
    return a


@router.post("/anomalias/{id}/revisar")
def revisar_anomalia(id: int, ctx: Contexto = Depends(perm(ANOM, "decidir")), db: Session = Depends(get_db)):
    a = _anomalia(db, ctx, id)
    if a.estado != "ABERTO":
        raise RegraNegocio("Só um alerta aberto entra em revisão")
    a.estado = "EM_REVISAO"
    db.commit()
    return _anomalia_out(a)


class DecisaoIn(BaseModel):
    decisao: str
    justificativa: str = Field(default="", max_length=500)


@router.post("/anomalias/{id}/decidir")
def decidir_anomalia(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(ANOM, "decidir")),
                     db: Session = Depends(get_db)):
    a = intel.decidir_anomalia(db, ctx, _anomalia(db, ctx, id), dados.decisao, dados.justificativa)
    db.commit()
    return _anomalia_out(a)


# ---- alertas gerenciais (ERP-0394) ---------------------------------------------------------------------------

class AlertaIn(BaseModel):
    evento: str = Field(min_length=2, max_length=120)
    indicador: str = Field(min_length=2, max_length=40)
    operador: str
    valor_limite: Decimal
    janela_avaliacao: str = "MES_ATUAL"
    destinatarios: list[int] = []
    canal: str = "SISTEMA"
    escalonar_para_id: int | None = None
    escalonar_apos_horas: int = Field(default=0, ge=0, le=720)
    ativo: bool = True


def _alerta_out(a: AlertaBI) -> dict:
    return {"id": a.id, "evento": a.evento, "indicador": a.indicador, "operador": a.operador,
            "valor_limite": float(a.valor_limite), "janela_avaliacao": a.janela_avaliacao,
            "destinatarios": json.loads(a.destinatarios), "canal": a.canal, "escalonar_para_id": a.escalonar_para_id,
            "escalonar_apos_horas": a.escalonar_apos_horas, "ativo": a.ativo, "disparos": a.disparos,
            "ultimo_valor": float(a.ultimo_valor) if a.ultimo_valor is not None else None,
            "ultima_avaliacao": a.ultima_avaliacao}


@router.get("/alertas")
def listar_alertas(ctx: Contexto = Depends(perm(ALER, "consultar")), db: Session = Depends(get_db)):
    return [_alerta_out(a) for a in db.scalars(select(AlertaBI).where(
        AlertaBI.coligada_id == ctx.coligada.id).order_by(AlertaBI.evento))]


def _salvar_alerta(db: Session, ctx: Contexto, dados: AlertaIn, a: AlertaBI | None) -> AlertaBI:
    d = dados.model_dump()
    d["indicador"] = d["indicador"].strip()
    if not d["indicador"].startswith("KPI:"):
        d["indicador"] = d["indicador"].upper()
    intel.validar_alerta(db, ctx, d)
    a = a or AlertaBI(coligada_id=ctx.coligada.id, criado_por=ctx.usuario.id)
    for k, v in d.items():
        setattr(a, k, json.dumps(v) if k == "destinatarios" else v)
    db.add(a)
    db.commit()
    return a


@router.post("/alertas", status_code=201)
def criar_alerta(dados: AlertaIn, ctx: Contexto = Depends(perm(ALER, "incluir")), db: Session = Depends(get_db)):
    return _alerta_out(_salvar_alerta(db, ctx, dados, None))


@router.put("/alertas/{id}")
def alterar_alerta(id: int, dados: AlertaIn, ctx: Contexto = Depends(perm(ALER, "alterar")),
                   db: Session = Depends(get_db)):
    return _alerta_out(_salvar_alerta(db, ctx, dados, _da_coligada(db, AlertaBI, id, ctx, "Alerta")))


@router.delete("/alertas/{id}", status_code=204)
def excluir_alerta(id: int, ctx: Contexto = Depends(perm(ALER, "excluir")), db: Session = Depends(get_db)):
    a = _da_coligada(db, AlertaBI, id, ctx, "Alerta")
    if db.scalar(select(NotificacaoAlertaBI.id).where(NotificacaoAlertaBI.alerta_id == a.id)):
        raise RegraNegocio("Alerta com notificações registradas: inative-o em vez de excluir")
    db.delete(a)
    db.commit()


@router.post("/alertas/{id}/avaliar")
def avaliar_alerta(id: int, ctx: Contexto = Depends(perm(ALER, "executar")), db: Session = Depends(get_db)):
    a = _da_coligada(db, AlertaBI, id, ctx, "Alerta")
    res = intel.avaliar_alerta(db, a, ctx)
    db.commit()
    return res


@router.get("/alertas/notificacoes")
def notificacoes_alerta(alerta_id: int | None = None, ctx: Contexto = Depends(perm(ALER, "consultar")),
                        db: Session = Depends(get_db)):
    stmt = (select(NotificacaoAlertaBI, AlertaBI.evento).join(AlertaBI, NotificacaoAlertaBI.alerta_id == AlertaBI.id)
            .where(AlertaBI.coligada_id == ctx.coligada.id))
    if alerta_id:
        stmt = stmt.where(NotificacaoAlertaBI.alerta_id == alerta_id)
    return [{"id": n.id, "alerta_id": n.alerta_id, "evento": ev, "data": n.data, "indicador": n.indicador,
             "valor_observado": float(n.valor_observado), "valor_limite": float(n.valor_limite), "status": n.status,
             "escalonado": n.escalonado, "destinatarios": n.destinatarios, "reconhecido_em": n.reconhecido_em,
             "falso_positivo": n.falso_positivo}
            for n, ev in db.execute(stmt.order_by(NotificacaoAlertaBI.id.desc()).limit(500))]


@router.post("/alertas/notificacoes/{id}/reconhecer")
def reconhecer_notificacao(id: int, ctx: Contexto = Depends(perm(ALER, "reconhecer")), db: Session = Depends(get_db)):
    n = db.get(NotificacaoAlertaBI, id)
    if n is None or db.get(AlertaBI, n.alerta_id).coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Notificação não encontrada")
    intel.reconhecer(db, ctx, n)
    db.commit()
    return {"id": n.id, "status": n.status}


# ---- relatórios agendados (ERP-0395) -------------------------------------------------------------------------

class AgendamentoIn(BaseModel):
    relatorio_id: int
    nome: str = Field(min_length=2, max_length=120)
    destinatarios: list[int] = []
    formato: str = "xlsx"
    periodicidade: Literal["DIARIA", "SEMANAL", "MENSAL", "CRON"] = "DIARIA"
    horario: str | None = "07:00"
    dia_semana: int | None = None
    dia_mes: int | None = None
    cron: str | None = None
    fuso: str = "America/Sao_Paulo"
    validade_link_dias: int = 7
    ativo: bool = True


def _agendamento_out(db: Session, a: AgendamentoBI) -> dict:
    rel = db.get(RelatorioBI, a.relatorio_id)
    return {"id": a.id, "relatorio_id": a.relatorio_id, "relatorio": rel.nome if rel else None, "nome": a.nome,
            "destinatarios": json.loads(a.destinatarios), "formato": a.formato, "periodicidade": a.periodicidade,
            "cron": a.cron, "fuso": a.fuso, "validade_link_dias": a.validade_link_dias, "ativo": a.ativo,
            "proxima_execucao": a.proxima_execucao, "ultima_execucao": a.ultima_execucao, "criado_por": a.criado_por}


@router.get("/agendamentos")
def listar_agendamentos(ctx: Contexto = Depends(perm(AGEN, "consultar")), db: Session = Depends(get_db)):
    return [_agendamento_out(db, a) for a in db.scalars(select(AgendamentoBI).where(
        AgendamentoBI.coligada_id == ctx.coligada.id).order_by(AgendamentoBI.nome))]


def _salvar_agendamento(db: Session, ctx: Contexto, dados: AgendamentoIn, a: AgendamentoBI | None) -> AgendamentoBI:
    d = dados.model_dump()
    intel.validar_agendamento(db, ctx, d)
    a = a or AgendamentoBI(coligada_id=ctx.coligada.id, criado_por=ctx.usuario.id)
    for k in ("relatorio_id", "nome", "formato", "periodicidade", "cron", "fuso", "validade_link_dias", "ativo"):
        setattr(a, k, d[k])
    a.destinatarios = json.dumps(d["destinatarios"])
    a.proxima_execucao = intel.proxima_no_fuso(a.cron, a.fuso) if a.ativo else None
    db.add(a)
    db.commit()
    return a


@router.post("/agendamentos", status_code=201)
def criar_agendamento(dados: AgendamentoIn, ctx: Contexto = Depends(perm(AGEN, "incluir")),
                      db: Session = Depends(get_db)):
    return _agendamento_out(db, _salvar_agendamento(db, ctx, dados, None))


@router.put("/agendamentos/{id}")
def alterar_agendamento(id: int, dados: AgendamentoIn, ctx: Contexto = Depends(perm(AGEN, "alterar")),
                        db: Session = Depends(get_db)):
    return _agendamento_out(db, _salvar_agendamento(db, ctx, dados, _da_coligada(db, AgendamentoBI, id, ctx,
                                                                                 "Agendamento")))


@router.delete("/agendamentos/{id}", status_code=204)
def excluir_agendamento(id: int, ctx: Contexto = Depends(perm(AGEN, "excluir")), db: Session = Depends(get_db)):
    a = _da_coligada(db, AgendamentoBI, id, ctx, "Agendamento")
    for ex in db.scalars(select(ExecucaoRelatorioBI).where(ExecucaoRelatorioBI.agendamento_id == a.id)):
        ex.agendamento_id = None  # o histórico de execuções fica
    db.delete(a)
    db.commit()


@router.post("/agendamentos/{id}/executar")
def executar_agendamento(id: int, ctx: Contexto = Depends(perm(AGEN, "executar")), db: Session = Depends(get_db)):
    a = _da_coligada(db, AgendamentoBI, id, ctx, "Agendamento")
    ex = intel.executar_agendamento(db, a, db.get(RelatorioBI, a.relatorio_id), a.formato, "MANUAL", ctx.usuario.id,
                                    a.validade_link_dias)
    db.commit()
    return _execucao_out(ex, ctx)


def _execucao_out(e: ExecucaoRelatorioBI, ctx: Contexto | None = None) -> dict:
    return {"id": e.id, "agendamento_id": e.agendamento_id, "relatorio_id": e.relatorio_id, "data": e.data,
            "origem": e.origem, "status": e.status, "linhas": e.linhas, "formato": e.formato,
            "nome_arquivo": e.nome_arquivo, "expira_em": e.expira_em, "mensagem": e.mensagem,
            "notificados": e.notificados, "expirado": bool(e.expira_em and e.expira_em < datetime.now()),
            "url_protegida": f"/bi/execucoes/{e.id}/arquivo?token={e.token}" if e.token else None}


@router.get("/execucoes")
def listar_execucoes(agendamento_id: int | None = None, ctx: Contexto = Depends(perm(AGEN, "consultar")),
                     db: Session = Depends(get_db)):
    stmt = select(ExecucaoRelatorioBI).where(ExecucaoRelatorioBI.coligada_id == ctx.coligada.id)
    if agendamento_id:
        stmt = stmt.where(ExecucaoRelatorioBI.agendamento_id == agendamento_id)
    saida = []
    for e in db.scalars(stmt.order_by(ExecucaoRelatorioBI.id.desc()).limit(300)):
        ag = db.get(AgendamentoBI, e.agendamento_id) if e.agendamento_id else None
        autorizados = (set(json.loads(ag.destinatarios)) | {ag.criado_por}) if ag else {e.executado_por}
        out = _execucao_out(e, ctx)
        if not (ctx.usuario.admin or ctx.usuario.id in autorizados):
            out["url_protegida"] = None  # só destinatários recebem o link
        saida.append(out)
    return saida


@router.get("/execucoes/{id}/arquivo")
def baixar_execucao(id: int, token: str, ctx: Contexto = Depends(perm(AGEN, "consultar")),
                    db: Session = Depends(get_db)):
    ex = intel.arquivo_execucao(db, ctx, _da_coligada(db, ExecucaoRelatorioBI, id, ctx, "Execução"), token)
    return Response(ex.conteudo, media_type=ex.tipo_conteudo or "application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="{ex.nome_arquivo}"'})


# ---- auditoria de dados (ERP-0396) ---------------------------------------------------------------------------

@router.get("/auditoria/regras")
def regras_auditoria(ctx: Contexto = Depends(perm(AUD, "consultar"))):
    return [{"entidade": e, "regras": [{"codigo": c, "descricao": d} for c, (d, _) in regras.items()],
             "recurso": intel.RECURSO_ENTIDADE[e], "permitida": ctx.pode(intel.RECURSO_ENTIDADE[e], "consultar")}
            for e, regras in intel.REGRAS_AUDITORIA.items()]


def _auditoria_out(a: AuditoriaDadosBI, detalhe: bool = False) -> dict:
    out = {"id": a.id, "entidade": a.entidade, "regra": a.regra,
           "descricao": intel.REGRAS_AUDITORIA[a.entidade][a.regra][0], "data_de": a.data_de, "data_ate": a.data_ate,
           "severidade": a.severidade, "origem_dataset": a.origem_dataset,
           "registros_analisados": a.registros_analisados, "registros_invalidos": a.registros_invalidos,
           "divergencia_monetaria": float(a.divergencia_monetaria), "estado": a.estado,
           "tratadas": sum(1 for i in a.inconsistencias if i.tratada)}
    if detalhe:
        out["inconsistencias"] = [{"id": i.id, "documento_tipo": i.documento_tipo, "documento_id": i.documento_id,
                                   "documento": i.documento, "campo": i.campo, "encontrado": i.encontrado,
                                   "esperado": i.esperado, "diferenca": float(i.diferenca), "link": i.link,
                                   "tratada": i.tratada, "observacao": i.observacao} for i in a.inconsistencias]
    return out


@router.get("/auditorias")
def listar_auditorias(ctx: Contexto = Depends(perm(AUD, "consultar")), db: Session = Depends(get_db)):
    return [_auditoria_out(a) for a in db.scalars(select(AuditoriaDadosBI).where(
        AuditoriaDadosBI.coligada_id == ctx.coligada.id).order_by(AuditoriaDadosBI.id.desc()).limit(300))]


class AuditoriaIn(BaseModel):
    entidade: str
    regra: str
    data_de: date | None = None
    data_ate: date | None = None
    severidade: str = "MEDIA"


@router.post("/auditorias", status_code=201)
def executar_auditoria(dados: AuditoriaIn, ctx: Contexto = Depends(perm(AUD, "executar")),
                       db: Session = Depends(get_db)):
    a = intel.executar_auditoria(db, ctx, dados.entidade, dados.regra, dados.data_de, dados.data_ate,
                                 dados.severidade)
    db.commit()
    return _auditoria_out(a, True)


@router.get("/auditorias/{id}")
def obter_auditoria(id: int, ctx: Contexto = Depends(perm(AUD, "consultar")), db: Session = Depends(get_db)):
    return _auditoria_out(_da_coligada(db, AuditoriaDadosBI, id, ctx, "Auditoria"), True)


class TratamentoIn(BaseModel):
    observacao: str = Field(default="", max_length=300)


@router.post("/inconsistencias/{id}/tratar")
def tratar_inconsistencia(id: int, dados: TratamentoIn, ctx: Contexto = Depends(perm(AUD, "alterar")),
                          db: Session = Depends(get_db)):
    i = db.get(InconsistenciaBI, id)
    if i is None or db.get(AuditoriaDadosBI, i.auditoria_id).coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Inconsistência não encontrada")
    intel.tratar_inconsistencia(db, ctx, i, dados.observacao)
    db.commit()
    return {"id": i.id, "tratada": i.tratada}


# claude-2 — V10 pacote E: falso positivo, ação corretiva ligada ao alerta e revisão de limiar
class FalsoPositivoIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=255)


class AcaoAlertaIn(BaseModel):
    titulo: str = Field(min_length=3, max_length=150)
    responsavel_id: int
    prazo_dias: int = Field(default=7, ge=1, le=90)


def _notificacao_da_coligada(db: Session, id: int, ctx: Contexto) -> NotificacaoAlertaBI:
    n = db.get(NotificacaoAlertaBI, id)
    if n is None or db.get(AlertaBI, n.alerta_id).coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Notificação não encontrada")
    return n


@router.post("/alertas/notificacoes/{id}/falso-positivo")
def falso_positivo(id: int, dados: FalsoPositivoIn, ctx: Contexto = Depends(perm(ALER, "reconhecer")),
                   db: Session = Depends(get_db)):
    n = intel.marcar_falso_positivo(db, ctx, _notificacao_da_coligada(db, id, ctx), dados.motivo)
    db.commit()
    return {"id": n.id, "status": n.status, "falso_positivo": n.falso_positivo}


@router.post("/alertas/notificacoes/{id}/acao", status_code=201)
def abrir_acao(id: int, dados: AcaoAlertaIn, ctx: Contexto = Depends(perm(ALER, "reconhecer")),
               db: Session = Depends(get_db)):
    """F18: ação corretiva ligada ao alerta (aparece na caixa do responsável, com prazo)."""
    from datetime import datetime as _dt, timedelta as _td
    from app.modules.workflow import caixa
    n = _notificacao_da_coligada(db, id, ctx)
    p, criada = caixa.abrir_pendencia(db, ctx.coligada.id, "ACAO_ALERTA_BI", dados.titulo, dados.responsavel_id,
                                      _dt.now() + _td(days=dados.prazo_dias), "/bi/alertas", "bi_alerta_acao", n.id)
    db.commit()
    return {"pendencia_id": p.id, "criada": criada}


@router.get("/alertas/revisao-limiar")
def revisao_limiar(minimo: int = 3, ctx: Contexto = Depends(perm(ALER, "consultar")), db: Session = Depends(get_db)):
    return intel.alertas_para_revisao_de_limiar(db, ctx.coligada.id, minimo)
