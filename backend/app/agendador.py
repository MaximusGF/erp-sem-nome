"""Agendador interno de rotinas (ERP-0352 e operação da plataforma).

Roda dentro do processo da API, a cada AGENDADOR_INTERVALO segundos, e registra cada rodada em
`wkf_execucoes_rotina`. Cada rotina abre a própria sessão e confirma sozinha: uma falha não derruba as outras.

Vários processos (WEB_CONCURRENCY > 1, ou mais de uma réplica no mesmo banco): todos sobem o laço, mas só o líder
roda as rotinas. A liderança é um advisory lock de sessão do PostgreSQL (`pg_try_advisory_lock`), mantido numa
conexão própria enquanto o processo vive; se o líder cair, o lock solta e outro processo assume na rodada seguinte.
No SQLite (desenvolvimento e testes) o processo é sempre líder, como antes.

Cada rotina respeita a configuração da tela Tarefas agendadas (`adm_tarefas`): desabilitada não roda, e o cron
(no fuso da tarefa) decide se ela está devida na rodada. Sem configuração, roda a cada rodada.
"""
import asyncio
import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app import relogio
from app.config import settings
from app.database import SessionLocal, engine

log = logging.getLogger(__name__)


def _escalonar_workflow(db: Session) -> str:
    from app.modules.core.models import Coligada
    from app.modules.workflow import service as wkf
    total = 0
    for coligada_id in db.scalars(select(Coligada.id)):
        total += sum(1 for r in wkf.escalonar_vencidas(db, coligada_id) if r["resultado"] == "ESCALONADA")
    return f"{total} etapa(s) escalonada(s)"


def _avisar_atrasos(db: Session) -> str:
    from app.modules.workflow import notificacoes
    from app.modules.workflow.models import EM_APROVACAO, PENDENTE, InstanciaWorkflow, TarefaWorkflow
    agora = datetime.now()
    enviados = 0
    for tarefa, inst in db.execute(select(TarefaWorkflow, InstanciaWorkflow).join(
            InstanciaWorkflow, InstanciaWorkflow.id == TarefaWorkflow.instancia_id).where(
            InstanciaWorkflow.estado == EM_APROVACAO, TarefaWorkflow.estado == PENDENTE,
            TarefaWorkflow.prazo.is_not(None), TarefaWorkflow.prazo < agora)):
        for uid in notificacoes.destinatarios_da_tarefa(db, tarefa, inst.coligada_id):
            if notificacoes.notificar(db, uid, "PRAZO", f"Prazo vencido: {inst.descricao}"[:150],
                                      f"A etapa {tarefa.sequencia} venceu em {tarefa.prazo:%d/%m/%Y %H:%M}.",
                                      "/workflow/tarefas", f"atraso:{tarefa.id}"):
                enviados += 1
    return f"{enviados} aviso(s) de prazo"


def _entregar_outbox(db: Session) -> str:
    from app.modules.integracoes import service as integracoes
    r = integracoes.entregar_pendentes(db, 100)
    return f"outbox: {r}"


def _reacoes_internas(db: Session) -> str:  # claude-2 — V10
    from app.modules.integracoes import reacoes
    r = reacoes.processar_reacoes(db)
    return f"reações internas: {r['OK']} ok, {r['IGNORADO']} ignorada(s), {r['ERRO']} com erro"


def _expirar_pix(db: Session) -> str:
    from app.modules.cobranca.models import ATIVA, CobrancaPix
    expiradas = 0
    for cob in db.scalars(select(CobrancaPix).where(CobrancaPix.estado == ATIVA,
                                                    CobrancaPix.expira_em < datetime.now())):
        cob.estado = "EXPIRADA"
        expiradas += 1
    return f"{expiradas} cobrança(s) Pix expirada(s)"


def _regua_cobranca(db: Session) -> str:
    from datetime import date

    from app.modules.tesouraria import service as tesouraria
    r = tesouraria.executar_reguas(db, date.today())
    return f"régua de cobrança: {sum(r.values())} ação(ões) {r}" if r else "régua de cobrança: nada a fazer"


def _coletar_retornos(db: Session) -> str:
    from app.modules.bancario import integracao
    r = integracao.coletar_todos(db)
    return f"retornos bancários: {r['processados']} processado(s), {r['erros']} erro(s)"


def _sincronizar_agregadores(db: Session) -> str:
    from app.modules.bancario import integracao
    r = integracao.sincronizar_todos_agregadores(db)
    return f"Open Finance: {r['importadas']} transação(ões), {r['erros']} erro(s)"


def _importacoes_agendadas(db: Session) -> str:
    from app.modules.importacao import extra
    r = extra.executar_agendados(db)
    return f"importações agendadas: {r['conectores']} conector(es), {r['erros']} erro(s)"


def _verificar_sla_chamados(db: Session) -> str:
    from app.modules.core.models import Coligada, Filial
    from app.modules.servicos import service as servicos
    total = 0
    for coligada_id in db.scalars(select(Coligada.id)):
        filiais = list(db.scalars(select(Filial.id).where(Filial.coligada_id == coligada_id)))
        if filiais:
            total += len(servicos.verificar_sla(db, coligada_id, filiais))
    return f"{total} chamado(s) escalonado(s) por SLA"


# claude-1 — lane B: segurança e administração técnica
def _seguranca_expirar_acessos(db: Session) -> str:
    from app.modules.seguranca import governanca
    r = governanca.expirar_vencidos(db)
    incidentes = governanca.detectar_forca_bruta(db)
    return (f"{r['temporarios']} acesso(s) temporário(s), {r['excecoes_sod']} exceção(ões) SoD e "
            f"{r['credenciais']} credencial(is) expirado(s); {incidentes} incidente(s) de força bruta")


def _seguranca_selar_logs(db: Session) -> str:
    from app.modules.seguranca import governanca
    r = governanca.selar(db)
    return f"{r['eventos_selados']} evento(s) selado(s) no log imutável"


def _administracao_operacao(db: Session) -> str:
    from app.modules.administracao import service as adm
    metricas = len(adm.coletar_metricas(db))
    adm.garantir_plano_padrao(db)  # claude-1 — produção: plano diário no volume de backups (BACKUP_AUTOMATICO)
    backups = adm.backups_vencidos(db)
    licencas = adm.expirar_licencas(db)
    return f"{metricas} métrica(s) do banco, {backups} backup(s) executado(s), {licencas} licença(s) expirada(s)"


# claude-1 — produção
def _auditoria_retencao(db: Session) -> str:
    from app.modules.seguranca import retencao
    r = retencao.arquivar(db)
    return (f"retenção da auditoria: {r['auditoria']} requisição(ões) e {r['auditoria_alteracoes']} alteração(ões) "
            f"arquivada(s) em {len(r['arquivos'])} arquivo(s)")


# claude-1 — BI
def _bi_relatorios_agendados(db: Session) -> str:
    from app.modules.bi import inteligencia
    r = inteligencia.executar_pendentes(db)
    return f"relatórios agendados: {r['executados']} gerado(s), {r['erros']} com erro"


def _bi_alertas(db: Session) -> str:
    from app.modules.bi import inteligencia
    r = inteligencia.avaliar_alertas_ativos(db)
    return f"alertas gerenciais: {r['avaliados']} avaliado(s), {r['disparados']} disparado(s), {r['erros']} erro(s)"


def _amostras_atrasadas(db: Session) -> str:
    from app.modules.expansao.definicoes_comercial import amostras_atrasadas
    return f"amostras atrasadas: {amostras_atrasadas(db)} aviso(s)"


def _mudancas_org(db: Session) -> str:
    from app.modules.corporativo.estrutura import rotina_efetivar
    return rotina_efetivar(db)


# claude-1 — fechamento
def _portal_pagamentos(db: Session) -> str:
    from app.modules.portal_cliente import pagamentos
    r = pagamentos.rotina(db)
    return (f"checkout do portal: {r['confirmados']} pagamento(s) confirmado(s), {r['compensado']} compensado(s) "
            f"nas NFs, {r['erros']} erro(s)")



# claude-2 — V10 pacote A: rotinas de suprimento (idempotentes pelos próprios dados)
def _v10a_scorecards_mensais(db: Session) -> str:
    from app.modules.compras import rotinas_v10
    r = rotinas_v10.scorecards_mensais(db)
    return f"scorecards de fornecedor {r['periodo']}: {r['criados']} calculado(s), {r['existentes']} já existente(s)"


def _v10a_reavaliar_fornecedores(db: Session) -> str:
    from app.modules.compras import rotinas_v10
    return f"reavaliação de fornecedores: {rotinas_v10.reavaliar_fornecedores(db)['reavaliacoes']} aberta(s)"


def _v10a_cobrar_confirmacoes(db: Session) -> str:
    from app.modules.compras import confirmacao_v10
    return f"confirmação de OC: {confirmacao_v10.cobrar_confirmacoes(db)['cobradas']} cobrança(s)"


def _v10a_inventario_ciclico(db: Session) -> str:
    from app.modules.estoque import inventario_ciclico_v10
    r = inventario_ciclico_v10.rotina_semanal(db)
    return "inventário cíclico: já rodou nesta semana" if r["ja_rodou"] else f"inventário cíclico: {r['inventarios']} criado(s)"


def _v10a_reposicao_diaria(db: Session) -> str:
    from app.modules.estoque import reposicao_v10
    r = reposicao_v10.reposicao_diaria(db)
    return "reposição automática: já rodou hoje" if r["ja_rodou"] else (
        f"reposição automática: {r['requisicoes']} requisição(ões), {r['acima_do_teto']} sugestão(ões) acima do teto")

# claude-2 — V10 pacote A2
def _patrimonio_manutencao_vencida(db: Session) -> str:
    from app.modules.patrimonio import qr
    return qr.avisar_manutencoes_vencidas(db)

# claude-2 — V10 pacote B: rotinas da fábrica e da obra
def _b_eficacia_capa(db: Session) -> str:
    from app.modules.qualidade import eficacia_v10
    return eficacia_v10.cobrar_eficacia_vencida(db)


def _ja_rodou_hoje(db: Session, rotina: str) -> bool:
    from app.modules.workflow.models import ExecucaoRotina  # claude-2: faltava (NameError nas rotinas diárias)
    hoje = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    return db.scalar(select(ExecucaoRotina.id).where(ExecucaoRotina.rotina == rotina, ExecucaoRotina.sucesso.is_(True),
                                                     ExecucaoRotina.inicio >= hoje).limit(1)) is not None


def _b_reincidencia(db: Session) -> str:
    if _ja_rodou_hoje(db, "detectar_reincidencia"):
        return "já executada hoje"
    from app.modules.qualidade import reincidencia_v10
    r = reincidencia_v10.detectar(db)
    return (f"{r['ncs_abertas']} NC(s) de investigação, {r['ncs_atualizadas']} atualizada(s), "
            f"{r['ncs_fornecedor']} de fornecimento, {r['capas_reabertas']} CAPA(s) reaberta(s)")


def _b_incidentes_manutencao(db: Session) -> str:
    from app.modules.manutencao import gatilhos_v10
    return f"{len(gatilhos_v10.gerar_por_incidentes(db))} OS preditiva(s) por incidentes"


def _b_mrp_simulacao(db: Session) -> str:
    """MRP noturno em modo simulação: calcula (sem converter em OP/requisição) e deixa a rodada para o planejador."""
    if _ja_rodou_hoje(db, "mrp_simulacao"):
        return "já executada hoje"
    from app.common import RegraNegocio
    from app.modules.core.models import Filial
    from app.modules.estoque.models import LocalEstoque
    from app.modules.producao.planejamento import calcular_mrp
    from app.modules.producao.schemas import MrpIn
    from app.modules.core.models import Usuario
    uid = db.scalar(select(Usuario.id).where(Usuario.ativo.is_(True)).order_by(Usuario.admin.desc(), Usuario.id).limit(1))
    feitos = 0
    for f in db.scalars(select(Filial)):
        local = db.scalar(select(LocalEstoque.id).where(LocalEstoque.filial_id == f.id).order_by(LocalEstoque.id).limit(1))
        if local is None:
            continue
        try:
            with db.begin_nested():
                calcular_mrp(db, f, MrpIn(local_id=local, considerar_formalizacoes=True,
                                          observacao="Simulação noturna (não converte em OP nem requisição)"), uid)
            feitos += 1
        except RegraNegocio:
            continue  # sem demanda no horizonte
    return f"{feitos} simulação(ões) de MRP"

# claude-2 — V10 pacote C2
def _detectar_riscos(db: Session) -> str:
    from app.modules.inteligencia import prazos
    return prazos.rotina_riscos(db)


def _recalcular_promessas(db: Session) -> str:
    from app.modules.inteligencia import prazos
    return prazos.rotina_promessas(db)
# claude-2 — V10 pacote C3
def _lembrete_visitas(db: Session) -> str:
    from app.modules.expansao import c3
    return f"visitas do showroom: {c3.lembrar_visitas(db)} lembrete(s) enviado(s)"
# claude-2 — V10 pacote D2
def _d2_apurar_ponto(db: Session) -> str:
    from app.modules.folha import v10_ponto
    r = v10_ponto.apurar_importadas(db)
    return f"ponto: {r['apuracoes']} apuração(ões), {r['avisos']} aviso(s) ao colaborador"


def _d2_pessoas_diaria(db: Session) -> str:
    from app.modules.desenvolvimento import v10_d2
    return v10_d2.rotina_diaria(db)
# claude-2 — V10 pacote E2
def _tarefas_fechamento_atrasadas(db: Session) -> str:
    from app import rotinas_v10_e2
    return rotinas_v10_e2.tarefas_fechamento_atrasadas(db)


def _nfe_retentativas(db: Session) -> str:
    from app import rotinas_v10_e2
    return rotinas_v10_e2.nfe_retentativas(db)


def _dfe_distribuicao(db: Session) -> str:
    from app import rotinas_v10_e2
    return rotinas_v10_e2.dfe_distribuicao(db)


ROTINAS: dict[str, tuple[str, Callable[[Session], str]]] = {
    "escalonar_workflow": ("Escalonar etapas de aprovação vencidas", _escalonar_workflow),
    "avisar_atrasos": ("Avisar aprovadores de prazos vencidos", _avisar_atrasos),
    "entregar_outbox": ("Entregar eventos e webhooks pendentes", _entregar_outbox),
    # claude-2 — V10: reações internas aos eventos e rotinas que só rodavam no clique
    "reacoes_internas": ("Executar as reações internas aos eventos (lead no CRM, tarefas, recálculos)",
                         _reacoes_internas),
    "expirar_pix": ("Expirar cobranças Pix vencidas", _expirar_pix),
    "regua_cobranca": ("Executar a régua de cobrança do dia", _regua_cobranca),
    "coletar_retornos": ("Coletar retornos bancários nas pastas/SFTP", _coletar_retornos),
    "sincronizar_agregadores": ("Buscar extrato pelo agregador de Open Finance", _sincronizar_agregadores),
    "importacoes_agendadas": ("Rodar os conectores de importação agendados", _importacoes_agendadas),
    "sla_chamados": ("Escalonar chamados de serviço pelo SLA", _verificar_sla_chamados),
    # claude-1 — lane B: segurança e administração técnica
    "seguranca_expirar_acessos": ("Expirar acessos temporários, exceções e credenciais; detectar força bruta",
                                  _seguranca_expirar_acessos),
    "seguranca_selar_logs": ("Selar alterações de dados no log imutável encadeado", _seguranca_selar_logs),
    "administracao_operacao": ("Coletar métricas do banco, rodar backups vencidos e expirar licenças",
                               _administracao_operacao),
    # claude-1 — BI
    "bi_relatorios_agendados": ("Gerar os relatórios agendados do BI e avisar os destinatários",
                                _bi_relatorios_agendados),
    "bi_alertas": ("Avaliar os alertas gerenciais do BI e escalonar os não reconhecidos", _bi_alertas),
    "mudancas_org": ("Efetivar mudanças organizacionais agendadas cuja vigência chegou (com acessos revalidados)", _mudancas_org),
    "amostras_atrasadas": ("Avisar responsáveis por amostras do showroom com devolução vencida", _amostras_atrasadas),
    # claude-1 — produção
    "auditoria_retencao": ("Arquivar e excluir em lotes a auditoria além da retenção (só o que já foi selado)",
                           _auditoria_retencao),
    # claude-1 — fechamento
    "portal_pagamentos": ("Confirmar pagamentos do checkout do portal e compensar as NFs faturadas",
                          _portal_pagamentos),

    # claude-2 — V10 pacote A
    "v10a_scorecards_mensais": ("Calcular o scorecard do mês anterior de cada fornecedor habilitado (AUT-020)",
                                _v10a_scorecards_mensais),
    "v10a_reavaliar_fornecedores": ("Abrir reavaliação de fornecedor com homologação perto do vencimento (F05)",
                                    _v10a_reavaliar_fornecedores),
    "v10a_cobrar_confirmacoes": ("Cobrar a confirmação de OC vencida no SLA (follow-up, comprador e portal) (AUT-018)",
                                 _v10a_cobrar_confirmacoes),
    "v10a_reposicao_diaria": ("Calcular a reposição e gerar requisição de compra dentro do teto (AUT-016)",
                              _v10a_reposicao_diaria),
    "v10a_inventario_ciclico": ("Criar o inventário cíclico semanal pelos itens de maior risco (AUT-023)",
                                _v10a_inventario_ciclico),

    # claude-2 — V10 pacote A2
    "patrimonio_manutencao_vencida": ("Avisar o responsável de bem com manutenção vencida sem retorno",
                                      _patrimonio_manutencao_vencida),

    # claude-2 — V10 pacote B
    "detectar_reincidencia": ("Agrupar chamados reincidentes por produto, abrir NC e reabrir CAPA após recorrência",
                              _b_reincidencia),
    "manutencao_incidentes": ("Abrir OS preditiva para equipamento com paradas por falha repetidas",
                              _b_incidentes_manutencao),
    "mrp_simulacao": ("Rodar o MRP em modo simulação (sem converter) para o planejador conferir de manhã",
                      _b_mrp_simulacao),
    "cobrar_eficacia_capa": ("Cobrar a verificação de eficácia das CAPAs cuja data prevista venceu", _b_eficacia_capa),

    # claude-2 — V10 pacote C2
    "detectar_riscos": ("Detectar riscos de prazo dos compromissos (inclusive os que vencem em 3 dias) e avisar os donos",
                        _detectar_riscos),
    "recalcular_promessas": ("Recalcular as promessas de entrega aprovadas e abrir risco quando a OC atrasa",
                             _recalcular_promessas),
    # claude-2 — V10 pacote C3
    "lembrete_visitas": ("Avisar consultor e recepção das visitas do showroom nas próximas horas", _lembrete_visitas),
    # claude-2 — V10 pacote D2
    "d2_apurar_ponto": ("Apurar o ponto após a importação do AFD e avisar o colaborador das divergências",
                        _d2_apurar_ponto),
    "d2_pessoas_diaria": ("Avisar check-ins de PDI vencidos e competências/certificados a vencer, e marcar as vencidas",
                          _d2_pessoas_diaria),
    # claude-2 — V10 pacote E: rotinas prontas que só rodavam no clique (guarda diária em rotinas_v10_e)
    "riscos_compromissos": ("Detectar compromissos atrasados ou reprogramados e abrir o risco (diária)",
                            lambda db: __import__("app.rotinas_v10_e", fromlist=["x"]).riscos_compromissos(db)),
    "reposicao_estoque": ("Calcular as sugestões de reposição de estoque por filial (diária)",
                          lambda db: __import__("app.rotinas_v10_e", fromlist=["x"]).reposicao_estoque(db)),
    "vencimentos_contratos": ("Abrir renovações e alertar vencimentos, obrigações e garantias de contratos (diária)",
                              lambda db: __import__("app.rotinas_v10_e", fromlist=["x"]).vencimentos_contratos(db)),
    "provisoes_mensais": ("Preparar o lote aberto de provisões e apropriações do mês para conferência",
                          lambda db: __import__("app.rotinas_v10_e", fromlist=["x"]).provisoes_mensais(db)),
    "assinaturas_prazos": ("Lembrar assinaturas que vencem em até 2 dias e expirar envelopes vencidos (diária)",
                           lambda db: __import__("app.rotinas_v10_e", fromlist=["x"]).assinaturas_prazos(db)),
    "conciliacao_automatica": ("Conciliar sozinha as linhas do extrato com candidato único",
                               lambda db: __import__("app.rotinas_v10_e", fromlist=["x"]).conciliacao_automatica(db)),
    # claude-2 — V10 pacote E2
    "tarefas_fechamento_atrasadas": ("Avisar responsáveis por tarefas de fechamento contábil atrasadas",
                                     _tarefas_fechamento_atrasadas),
    "nfe_retentativas": ("Avaliar quais rejeições transitórias da NF-e já podem ser reenviadas (backoff e limite)",
                         _nfe_retentativas),
    "dfe_distribuicao": ("Consultar a distribuição DF-e por filial (respeitando o intervalo do NSU)", _dfe_distribuicao),
    # claude-2 — Engenharia de Sistemas (04/12/2026)
    "ti_prazos": ("Avisar SLA em risco, verificação pós-implantação, impedimentos e sprints vencidas",
                  lambda db: __import__("app.modules.ti_projetos.painel", fromlist=["x"]).verificar_prazos(db)),
    # claude-2 — entregas por módulo (07/12/2026)
    "entregas_prazos": ("Avisar prazos em risco ou vencidos das entregas de cada setor e concluir o aceite automático",
                        lambda db: __import__("app.modules.entregas.service", fromlist=["x"]).verificar_prazos(db)),
    # claude-2 — tributos aproximados (Lei 12.741) pela API do IBPT (11/12/2026)
    "ibpt_atualizar": ("Renovar a tabela do IBPT (tributos aproximados) pela API: o que vence e os NCMs dos produtos ativos",
                       lambda db: __import__("app.modules.fiscal.ibpt", fromlist=["x"]).rotina(db)),
    # claude-2 — rastreio do pedido do cliente (11/12/2026)
    "rastreio_pedidos": ("Atualizar as etapas dos pedidos dos clientes, avisar a etapa nova e mandar os e-mails de aviso",
                         lambda db: __import__("app.modules.rastreio.service", fromlist=["x"]).sincronizar_abertas(db)),
}


def executar(nome: str, origem: str = "AGENDA") -> dict:
    """Roda uma rotina em sessão própria e registra o resultado (sucesso ou erro)."""
    from app.modules.workflow.models import ExecucaoRotina
    if nome not in ROTINAS:
        raise KeyError(nome)
    with SessionLocal() as db:
        execucao = ExecucaoRotina(rotina=nome, inicio=datetime.now(), origem=origem)
        db.add(execucao)
        db.commit()
        from app import eficacia_rotinas  # claude-2 — V10 AUT-075
        eficacia_rotinas.iniciar()
        try:
            resultado = ROTINAS[nome][1](db)
            db.commit()
            execucao = db.get(ExecucaoRotina, execucao.id)
            execucao.sucesso, execucao.resultado = True, resultado
            eficacia_rotinas.registrar(db, execucao, nome, resultado, False)
        except Exception as exc:  # noqa: BLE001 — a rodada registra qualquer falha e segue para a próxima rotina
            db.rollback()
            execucao = db.get(ExecucaoRotina, execucao.id)
            execucao.sucesso, execucao.resultado = False, f"{type(exc).__name__}: {exc}"[:2000]
            eficacia_rotinas.registrar(db, execucao, nome, None, True)  # claude-2 — V10 AUT-075
            log.exception("Rotina %s falhou", nome)
        execucao.fim = datetime.now()
        db.commit()
        return {"id": execucao.id, "rotina": nome, "sucesso": execucao.sucesso, "resultado": execucao.resultado}


# ---- liderança entre processos (claude-1 — produção) ---------------------------------------------------------

CHAVE_LIDERANCA = 720_261_101  # identificador do advisory lock do agendador (qualquer inteiro fixo)


def _conexao_lideranca():
    """Conexão dedicada, fora do pool da aplicação: o advisory lock de sessão vale enquanto ela estiver aberta."""
    from sqlalchemy import create_engine
    from sqlalchemy.pool import NullPool
    return create_engine(engine.url, poolclass=NullPool, connect_args={"options": f"-c timezone={settings.tz}"}
                         ).connect()


class Lideranca:
    def __init__(self, dialeto: str | None = None, conectar: Callable | None = None) -> None:
        self.dialeto = dialeto or engine.dialect.name
        self._conectar = conectar or _conexao_lideranca
        self._conexao = None

    @property
    def lider(self) -> bool:
        return self.dialeto != "postgresql" or self._conexao is not None

    def garantir(self) -> bool:
        """Confirma ou tenta obter a liderança. Falso: outro processo é o líder (ou o banco está fora)."""
        if self.dialeto != "postgresql":
            return True
        if self._conexao is not None:
            try:
                self._conexao.execute(text("SELECT 1"))
                return True
            except Exception:  # noqa: BLE001 — conexão perdida: o lock caiu junto, tenta de novo abaixo
                log.warning("Agendador: conexão da liderança perdida; disputando de novo")
                self.liberar()
        try:
            conexao = self._conectar()
            obtido = bool(conexao.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": CHAVE_LIDERANCA}).scalar())
            conexao.commit()
        except Exception:  # noqa: BLE001 — banco indisponível: não roda nesta rodada
            log.exception("Agendador: não foi possível disputar a liderança")
            return False
        if not obtido:
            conexao.close()
            return False
        log.info("Agendador: este processo é o líder (advisory lock %s)", CHAVE_LIDERANCA)
        self._conexao = conexao
        return True

    def liberar(self) -> None:
        if self._conexao is not None:
            try:
                self._conexao.close()  # fechar a sessão solta o advisory lock
            except Exception:  # noqa: BLE001
                pass
            self._conexao = None


# ---- habilitação e cron por rotina (adm_tarefas) ------------------------------------------------------------

def _no_fuso(local: datetime, fuso: str | None) -> datetime:
    """Converte hora local (fuso de operação) para o fuso da tarefa, sem tzinfo."""
    if not fuso or fuso == settings.tz:
        return local
    try:
        return relogio.para_utc(local).astimezone(ZoneInfo(fuso)).replace(tzinfo=None)
    except Exception:  # noqa: BLE001 — fuso inválido gravado: usa o local
        return local


def rotinas_devidas(db: Session, agora: datetime | None = None) -> list[str]:
    """Rotinas que devem rodar nesta rodada, pela configuração de `adm_tarefas` (habilitação e cron)."""
    from app.modules.administracao import service as adm
    from app.modules.administracao.models import TarefaAgendada
    from app.modules.workflow.models import ExecucaoRotina
    agora = agora or datetime.now()
    tarefas = {t.nome_job: t for t in db.scalars(select(TarefaAgendada))}
    devidas = []
    for nome in ROTINAS:
        t = tarefas.get(nome)
        if t is None:
            devidas.append(nome)  # sem configuração: toda rodada, como sempre foi
            continue
        if not t.habilitado:
            continue
        if adm.execucao_em_andamento(db, nome, t.tempo_maximo or 300):
            continue
        if not t.cron:
            devidas.append(nome)
            continue
        ultima = db.scalar(select(ExecucaoRotina.inicio).where(ExecucaoRotina.rotina == nome)
                           .order_by(ExecucaoRotina.inicio.desc()).limit(1))
        base = ultima or (agora - timedelta(seconds=settings.agendador_intervalo))
        try:
            proxima = adm.proxima_execucao(t.cron, _no_fuso(base, t.timezone))
        except Exception:  # noqa: BLE001 — cron inválido gravado: não roda e fica no log
            log.warning("Rotina %s com cron inválido: %s", nome, t.cron)
            continue
        if proxima is not None and proxima <= _no_fuso(agora, t.timezone):
            devidas.append(nome)
    return devidas


def _rodada() -> list[str]:
    with SessionLocal() as db:
        return rotinas_devidas(db)


async def laco(lideranca: Lideranca | None = None) -> None:
    lideranca = lideranca or Lideranca()
    try:
        while True:
            await asyncio.sleep(settings.agendador_intervalo)
            if not await asyncio.to_thread(lideranca.garantir):
                continue  # outro processo é o líder
            try:
                nomes = await asyncio.to_thread(_rodada)
            except Exception:  # noqa: BLE001 — sem a configuração, a rodada é pulada (tenta na próxima)
                log.exception("Agendador: não foi possível ler a configuração das tarefas")
                continue
            for nome in nomes:
                await asyncio.to_thread(executar, nome)
    finally:
        lideranca.liberar()
