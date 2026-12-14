import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app import agendador, seed
from app.auditoria import AuditoriaMiddleware, instalar_log_alteracoes
from app.common import RegraNegocio
from app.config import settings
from app.database import Base, SessionLocal, engine
from app.instalacao import ConfiguracaoInsegura, verificar_instalacao
from app.modules import dashboard
from app.modules.atlas.router import router as atlas_router
from app.modules.bancario.integracao_router import router as bancario_canais_router
from app.modules.bancario.router import router as bancario_router
from app.modules.cadastros.router import router as cadastros_router
from app.modules.cobranca.router import publica as cobranca_publica
from app.modules.cobranca.router import router as cobranca_router
from app.modules.compras.router import router as compras_router
from app.modules.compras.router_compartilhada import router as compras_compartilhada_router  # claude-1 — fechamento
from app.modules.estoque.router_consignacao import router as estoque_consignacao_router  # claude-1 — fechamento
from app.modules.logistica.router_rotas import router as logistica_rotas_router  # claude-1 — fechamento
from app.modules.seguranca.escopo_router import router as seguranca_escopo_router  # claude-1 — fechamento
from app.modules.bancario import openfinance_router  # claude-1 — fechamento
from app.modules.seguranca.retencao_router import router as seguranca_retencao_router  # claude-1 — produção
from app.modules.consultas.router import router as consultas_router
from app.modules.contabil.avancado_router import router as contabil_avancado_router  # lane A
from app.modules.contabil.router import router as contabil_router
from app.modules.cadastros.mestres_router import router as mestres_router
from app.modules.controladoria.router import router as controladoria_router
from app.modules.tesouraria.router import router as tesouraria_router
from app.modules.corporativo.router import router as corporativo_router
from app.modules.core.router import router as core_router
from app.modules.documentos.router import router as documentos_router  # lane B
from app.modules.documentos.router_gestao import router as documentos_gestao_router  # lane B
from app.modules.documentos.router_publico import router as documentos_publico_router  # lane B
from app.modules.estoque.router import router as estoque_router
from app.modules.estoque.router_wms import router as estoque_wms_router  # claude-2 — estoque e WMS
from app.modules.financeiro.router import router as financeiro_router
from app.modules.financeiro_gestao.router import router as financeiro_gestao_router
from app.modules.fiscal.apuracao_router import router as fiscal_apuracao_router  # lane A
from app.modules.fiscal.documentos_router import router as fiscal_documentos_router
from app.modules.fiscal.router import router as fiscal_router
from app.modules.folha.router import router as folha_router
from app.modules.folha.dp_router import router as folha_dp_router  # lane B — RH
from app.modules.folha.ponto_router import router as folha_ponto_router  # lane B — RH
from app.modules.folha.portal_ponto import router as v10d_portal_ponto_router  # claude-2 — V10 pacote D
from app.modules.folha.dossie import router as v10d_dossie_router  # claude-2 — V10 pacote D
from app.modules.folha.rh_router import router as folha_rh_router  # lane B — RH
from app.modules.formalizacao.router import router as formalizacao_router
from app.modules.engenharia.router import router as engenharia_router
from app.modules.engenharia.tecnico_router import router as engenharia_tecnico_router
from app.modules.desenvolvimento.router import router as desenvolvimento_router
from app.modules.desenvolvimento.router_extra import router as desenvolvimento_extra_router
from app.modules.folha.sst_router import router as sst_registros_router
from app.modules.projetos.extensoes import router as projetos_extensoes_router
from app.modules.qualidade.tratamento import router as qualidade_tratamento_router
from app.modules.compras.fornecedor_ciclo import router as fornecedor_ciclo_router
from app.modules.servicos.campo import router as servicos_campo_router
from app.modules.expansao.router import router as expansao_router
from app.modules.integracoes.fluxos import router as fluxos_router
from app.modules.cadastros.saneamento import router as saneamento_router
from app.modules.corporativo.estrutura import router as estrutura_org_router
from app.modules.cadastros.governanca import router as governanca_cad_router
from app.modules.portal.servicos import router as portal_servicos_router
from app.modules.compras.dominio04 import router as compras_d04_router
from app.modules.estoque.retorno import router as retorno_router
from app.modules.financeiro.credito_v5 import router as credito_v5_router
from app.modules.fiscal.dominio10 import router as fiscal_d10_router
from app.modules.producao.capacidade_v5 import router as capacidade_v5_router
from app.modules.inteligencia.router import router as inteligencia_router, publico as passaporte_publico
from app.modules.integracoes.identidades import router as identidades_router
from app.modules.fiscal.regras_escopo import router as regras_escopo_router
from app.modules.cadastros.complementos_one import router as complementos_one_router
from app.modules.bi.catalogo_v5 import router as catalogo_bi_router
from app.modules.portal_fornecedor.dominio05 import router_interno as envelope_router, router_portal as portal_forn_d05_router
from app.modules.comunicacao.router import router as chat_router
from app.modules.importacao.extra_router import router as importacao_extra_router  # lane A
from app.modules.importacao.router import router as importacao_router
from app.modules.integracoes.router import publica as integracoes_publica
from app.modules.integracoes.resolucao_router import router as integracoes_resolucao_router  # lane A
from app.modules.integracoes.router import router as integracoes_router
from app.modules.lgpd.router import router as lgpd_router  # lane B
from app.modules.movimentos.router import router as movimentos_router
from app.modules.patrimonio.router import router as patrimonio_router
from app.modules.plataforma.router import router as plataforma_router  # lane A
from app.modules.portal.router import router as portal_router
from app.modules.portal_cliente import router as portal_cliente  # claude-1 — portais
from app.modules.portal_fornecedor import router as portal_fornecedor  # claude-1 — portais
from app.modules.seguranca.router import router as seguranca_router
from app.modules.workflow.router import router as workflow_router
from app.modules.logistica.router import router as logistica_router  # lane D
from app.modules.servicos.router import router as servicos_router  # lane D
from app.modules.contratos.router import router as contratos_router  # lane D  # claude-1
# claude-1 — lane B: segurança e identidades e administração técnica
from app.modules.administracao.router import router as administracao_router  # claude-1
from app.modules.administracao.router_gestao import router as administracao_gestao_router  # claude-1
from app.modules.seguranca.identidades_router import router as seguranca_identidades_router  # claude-1
from app.modules.seguranca.scim_router import router as seguranca_scim_router  # claude-1
from app.modules.comercial.router import router as comercial_router  # claude-1 — comercial
from app.modules.bi.router import router as bi_router  # claude-1 — BI
from app.modules.qualidade.router import router as qualidade_router  # claude-2 — qualidade
from app.modules.projetos.router import router as projetos_router  # claude-2 — projetos e obras
from app.modules.producao.router import router as producao_router  # claude-2 — produção e MRP
from app.modules.patrimonio.router_gestao import router as patrimonio_gestao_router  # claude-2 — patrimônio
from app.modules.manutencao.router import router as manutencao_router  # claude-2 — manutenção e facilities

# claude-1 — produção: em AMBIENTE=producao, segredos padrão/fracos impedem a subida (mensagem clara no log)
try:
    verificar_instalacao(settings)
except ConfiguracaoInsegura as exc:
    raise SystemExit(f"ERRO DE CONFIGURAÇÃO\n{exc}") from None

instalar_log_alteracoes()
import app.isolamento  # noqa: E402,F401 — claude-2 (27/11): filtro central por empresa em toda consulta do ORM


CHAVE_SUBIDA = 720_261_102  # advisory lock da preparação do banco (vários workers sobem juntos)


def _usuario_das_consultas() -> None:
    """claude-2 — pentest CL04: as consultas SQL só ficam presas ao usuário somente leitura (sem SELECT nas tabelas de
    senha, sessão, segredo e certificado) se ele existir com as permissões certas; antes ninguém chamava a configuração.
    Sem CONSULTA_DB_USER a consulta roda com o usuário principal em transação READ ONLY (só a análise do texto protege)."""
    import logging
    from app.modules.consultas import executor
    log = logging.getLogger("erp.consultas")
    if engine.dialect.name != "postgresql":
        return
    if not settings.consulta_usuario:
        log.warning("CONSULTA_DB_USER não definido: consultas SQL usam o usuário principal do banco (READ ONLY). "
                    "Defina CONSULTA_DB_USER/CONSULTA_DB_PASSWORD para isolar tabelas de senha e segredos.")
        return
    try:
        executor.configurar_usuario_somente_leitura()
    except Exception as exc:  # noqa: BLE001 — a subida não cai por falta de permissão para criar o papel
        log.error("Não foi possível configurar o usuário somente leitura das consultas (%s): %s",
                  settings.consulta_usuario, exc)


def _preparar_banco() -> None:
    """create_all e carga inicial. Com vários workers no PostgreSQL, um de cada vez (advisory lock): o primeiro cria,
    os outros encontram tudo pronto."""
    def preparar():
        Base.metadata.create_all(engine)
        with SessionLocal() as db:
            seed.executar(db)
        _usuario_das_consultas()
    if engine.dialect.name != "postgresql":
        preparar()
        return
    with engine.connect() as trava:
        trava.execute(text("SELECT pg_advisory_lock(:k)"), {"k": CHAVE_SUBIDA})
        try:
            preparar()
        finally:
            trava.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": CHAVE_SUBIDA})


@asynccontextmanager
async def lifespan(aplicacao: FastAPI):
    if not getattr(aplicacao.state, "banco_pronto", False):  # os testes restauram um banco já montado
        _preparar_banco()
    tarefa = asyncio.create_task(agendador.laco()) if settings.agendador_ativo else None
    descarga = asyncio.create_task(_descarga_auditoria()) if settings.agendador_ativo else None  # claude-2 — 07/12
    yield
    for t in (tarefa, descarga):
        if t:
            t.cancel()
    from app.auditoria import descarregar
    descarregar()  # o que ainda estava na fila de consultas


async def _descarga_auditoria():
    """claude-2 — 07/12/2026: grava a fila de consultas da auditoria mesmo quando o sistema fica quieto."""
    from app.auditoria import descarregar
    while True:
        await asyncio.sleep(5)
        try:
            await asyncio.to_thread(descarregar)
        except Exception:  # noqa: BLE001
            logging.getLogger(__name__).exception("Falha na descarga da auditoria")


docs = settings.habilitar_docs
app = FastAPI(title="ERP", version="0.3.0", lifespan=lifespan, docs_url="/api/docs" if docs else None,
              redoc_url=None, openapi_url="/api/openapi.json" if docs else None)
app.add_middleware(AuditoriaMiddleware)


@app.middleware("http")
async def trace_api_publica(request, call_next):  # lane A — trace distribuído da API pública (ERP-0340)
    if not request.url.path.startswith("/api/v1/"):
        return await call_next(request)
    from datetime import datetime as _dt

    from app.database import SessionLocal
    from app.modules.integracoes import trace
    recebido = trace.ler_traceparent(request.headers.get("traceparent"))
    trace_id, pai = (recebido if recebido else (trace.novo_trace_id(), None))
    span_id = trace.novo_span_id()
    token = trace.definir(trace_id, span_id)
    inicio, status = _dt.now(), 500
    try:
        resposta = await call_next(request)
        status = resposta.status_code
        resposta.headers["traceparent"] = trace.montar_traceparent(trace_id, span_id)
        resposta.headers["X-Trace-Id"] = trace_id
        return resposta
    finally:
        trace.restaurar(token)
        with SessionLocal() as db:
            trace.registrar_span(db, nome=f"{request.method} {request.url.path}", tipo="HTTP_ENTRADA", inicio=inicio,
                                 status="OK" if status < 500 and status not in (401, 403, 409, 422) else "ERRO",
                                 trace_id=trace_id, span_id=span_id, parent_span_id=pai,
                                 atributos={"http_status": status, "origem_externa": bool(recebido)})
            db.commit()
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"], expose_headers=["X-Total-Count", "X-Limite", "X-Offset"])


@app.exception_handler(RegraNegocio)
async def _regra_negocio(_: Request, exc: RegraNegocio):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(Exception)
async def _erro_inesperado(request: Request, exc: Exception):  # claude-2 — 07/12/2026
    """Erro não tratado: o rastro já foi gravado em seg_erros pelo middleware; o usuário recebe só o código."""
    codigo = getattr(request.state, "erro_codigo", None)
    if codigo is None:
        from app.auditoria import registrar_erro
        from app.limite_login import ip_cliente
        codigo = registrar_erro(request, exc, ip_cliente(request))
    return JSONResponse(status_code=500, content={
        "detail": f"Erro inesperado no servidor. Código do erro: {codigo}. O administrador foi avisado.",
        "codigo_erro": codigo})


@app.exception_handler(IntegrityError)
async def _integridade(_: Request, exc: IntegrityError):
    return JSONResponse(status_code=409, content={
        "detail": "Operação viola a integridade dos dados: registro duplicado ou em uso por outro cadastro."})


api = APIRouter(prefix="/api")
for r in (seguranca_router, core_router, mestres_router, cadastros_router, movimentos_router, compras_router, estoque_router,
          fiscal_apuracao_router, fiscal_documentos_router, fiscal_router, financeiro_router, financeiro_gestao_router, tesouraria_router, contabil_avancado_router, contabil_router, controladoria_router, corporativo_router,
          patrimonio_router,
          folha_router, consultas_router, atlas_router, workflow_router, integracoes_resolucao_router, integracoes_router,
          plataforma_router, integracoes_publica,
          importacao_extra_router, importacao_router, bancario_canais_router, bancario_router, cobranca_router, cobranca_publica, portal_router, formalizacao_router, engenharia_router, engenharia_tecnico_router, chat_router, desenvolvimento_router, desenvolvimento_extra_router, sst_registros_router, projetos_extensoes_router, qualidade_tratamento_router, fornecedor_ciclo_router, servicos_campo_router, expansao_router, fluxos_router, saneamento_router, estrutura_org_router, governanca_cad_router, portal_servicos_router, compras_d04_router, retorno_router, credito_v5_router, fiscal_d10_router, capacidade_v5_router, inteligencia_router, passaporte_publico, identidades_router, regras_escopo_router, complementos_one_router, catalogo_bi_router, envelope_router, portal_forn_d05_router,
          dashboard.router,
          documentos_gestao_router, documentos_router, documentos_publico_router, lgpd_router,  # lane B
          folha_rh_router, folha_ponto_router, folha_dp_router,  # lane B — RH
          logistica_router, servicos_router,  # lane D
          contratos_router,  # lane D — contratos e jurídico  # claude-1
          seguranca_identidades_router, seguranca_scim_router,  # claude-1
          administracao_router, administracao_gestao_router,  # claude-1
          comercial_router,  # claude-1 — comercial
          bi_router,  # claude-1 — BI
          portal_cliente.publico, portal_cliente.router, portal_cliente.interno,  # claude-1 — portais
          portal_fornecedor.publico, portal_fornecedor.router, portal_fornecedor.interno,  # claude-1 — portais
          v10d_portal_ponto_router, v10d_dossie_router):  # claude-2 — V10 pacote D
    api.include_router(r)
api.include_router(estoque_wms_router)  # claude-2 — estoque e WMS
api.include_router(qualidade_router)  # claude-2 — qualidade
api.include_router(projetos_router)  # claude-2 — projetos e obras
api.include_router(producao_router)  # claude-2 — produção e MRP
api.include_router(patrimonio_gestao_router)  # claude-2 — patrimônio
api.include_router(manutencao_router)  # claude-2 — manutenção e facilities
api.include_router(compras_compartilhada_router)  # claude-1 — fechamento
api.include_router(estoque_consignacao_router)  # claude-1 — fechamento
api.include_router(logistica_rotas_router)  # claude-1 — fechamento
api.include_router(seguranca_escopo_router)  # claude-1 — fechamento
api.include_router(openfinance_router.router)  # claude-1 — fechamento
api.include_router(openfinance_router.publico)  # claude-1 — fechamento
api.include_router(seguranca_retencao_router)  # claude-1 — produção
from app.modules.cadastros.cep import publico as cep_publico  # noqa: E402
api.include_router(cep_publico)  # CEP consultado pelo servidor (a CSP do site não deixa o navegador chamar o ViaCEP)
# claude-2 — V10 pacote A
from app.modules.compras import confirmacao_v10 as v10a_confirmacao  # noqa: E402
api.include_router(v10a_confirmacao.router)
api.include_router(v10a_confirmacao.portal)
from app.modules.estoque import reposicao_v10 as v10a_reposicao  # noqa: E402
api.include_router(v10a_reposicao.router)
from app.modules.estoque import enderecamento_v10 as v10a_endereco  # noqa: E402
api.include_router(v10a_endereco.router)
from app.modules.estoque import inventario_ciclico_v10 as v10a_ciclico  # noqa: E402
api.include_router(v10a_ciclico.router)
from app.modules.estoque import recebimento_v10 as v10a_receb  # noqa: E402
api.include_router(v10a_receb.router)
from app.modules.compras import piloto_v10 as v10a_piloto  # noqa: E402
api.include_router(v10a_piloto.router)
from app.modules.compras import sourcing_v10 as v10a_sourcing  # noqa: E402
api.include_router(v10a_sourcing.router)
from app.modules.compras import remessas_v10 as v10a_remessas  # noqa: E402
api.include_router(v10a_remessas.router)
api.include_router(v10a_remessas.portal)
from app.modules.estoque import tonalidade_v10 as v10a_tom  # noqa: E402
api.include_router(v10a_tom.router)
from app.modules.estoque import ondas_v10 as v10a_ondas  # noqa: E402
api.include_router(v10a_ondas.router)
from app.modules.estoque import doca_v10 as v10a_doca  # noqa: E402
api.include_router(v10a_doca.router)
from app.modules.compras import provisorio_v10 as v10a_provisorio  # noqa: E402
api.include_router(v10a_provisorio.router)
from app.modules.logistica import agenda as logistica_agenda  # noqa: E402  # claude-2 — V10 pacote A2
api.include_router(logistica_agenda.router)  # claude-2 — V10 pacote A2
api.include_router(logistica_agenda.portal)  # claude-2 — V10 pacote A2
from app.modules.patrimonio import qr as patrimonio_qr  # noqa: E402  # claude-2 — V10 pacote A2
api.include_router(patrimonio_qr.router)  # claude-2 — V10 pacote A2
from app.modules.comercial.captacao import publico as captacao_publico  # noqa: E402  # claude-2 — V10 pacote C
api.include_router(captacao_publico)  # claude-2 — V10 pacote C: check-in por QR do evento
# claude-2 — V10 pacote D2
from app.modules.folha.v10_router import router as folha_v10_d2_router  # noqa: E402
api.include_router(folha_v10_d2_router)
from app.modules.folha.v10_router import router_seg as folha_v10_d2_seg  # noqa: E402
api.include_router(folha_v10_d2_seg)
from app.modules.desenvolvimento.v10_router_d2 import router as desenvolvimento_v10_d2_router  # noqa: E402
api.include_router(desenvolvimento_v10_d2_router)
from app.modules.corporativo.v10_filial import router as corporativo_v10_d2_router  # noqa: E402
api.include_router(corporativo_v10_d2_router)
from app.modules.folha.v10_sst import router as folha_v10_sst_router  # noqa: E402
api.include_router(folha_v10_sst_router)
from app.modules.desenvolvimento.v10_calibracao import router as desenvolvimento_v10_cal_router  # noqa: E402
api.include_router(desenvolvimento_v10_cal_router)
from app.modules.workflow.caixa import router as workflow_caixa_router  # noqa: E402  # claude-2 — V10 pacote E
api.include_router(workflow_caixa_router)  # claude-2 — V10 pacote E
from app.modules.documentos.v10 import router as documentos_v10_router  # noqa: E402  # claude-2 — V10 pacote E
api.include_router(documentos_v10_router)  # claude-2 — V10 pacote E
from app.modules.integracoes.incidentes import router as integracoes_incidentes_router  # noqa: E402  # claude-2 — V10 pacote E
api.include_router(integracoes_incidentes_router)  # claude-2 — V10 pacote E
from app.modules.seguranca.recuperacao import router as recuperacao_senha_router  # noqa: E402  claude-2 — esqueci minha senha
api.include_router(recuperacao_senha_router)  # claude-2 — esqueci minha senha
from app.modules.fluxo_diario.router import router as fluxo_diario_router  # noqa: E402  claude-2 — fluxo de caixa diário
api.include_router(fluxo_diario_router)  # claude-2 — fluxo de caixa diário
from app.modules.ponto_facial.router import router as ponto_facial_router  # noqa: E402  claude-2 — ponto facial (piloto)
api.include_router(ponto_facial_router)  # claude-2 — ponto facial (piloto)
from app.modules.folha.gestor_imediato import router as gestor_imediato_router  # noqa: E402  claude-2 — gestor imediato
api.include_router(gestor_imediato_router)  # claude-2 — gestor imediato
from app.modules.modulos_empresa.service import router as modulos_empresa_router  # noqa: E402  claude-2 — módulos em uso
api.include_router(modulos_empresa_router)  # claude-2 — módulos em uso por filial
from app.modules.cadastros.distribuicao import router as distribuicao_router  # noqa: E402  claude-2 — PT10 (27/11)
api.include_router(distribuicao_router)  # claude-2 — o administrador distribui os cadastros do grupo entre as empresas
from app.modules.ti_projetos.router import router as ti_projetos_router  # noqa: E402  claude-2 — Engenharia de Sistemas
from app.modules.ti_projetos.router_agil import router as ti_agil_router  # noqa: E402  claude-2 — Engenharia de Sistemas
api.include_router(ti_projetos_router)  # claude-2 — portal de demandas, triagem, conhecimento e painéis
api.include_router(ti_agil_router)  # claude-2 — portfólio, quadro, sprints, qualidade e releases (04/12)
from app.modules.entregas.router import router as entregas_router  # noqa: E402  claude-2 — entregas por módulo (07/12)
api.include_router(entregas_router)
from app.modules.rastreio import router as rastreio_rotas  # noqa: E402  claude-2 — rastreio do pedido e pós-venda (11/12)
api.include_router(rastreio_rotas.portal)  # claude-2
api.include_router(rastreio_rotas.integracao)  # claude-2
api.include_router(rastreio_rotas.router)  # claude-2


@api.get("/health", tags=["Core"])
def health():
    return {"status": "ok"}


app.include_router(api)
