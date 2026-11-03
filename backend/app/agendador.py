"""Agendador interno de rotinas (ERP-0352 e operação da plataforma).

Roda dentro do processo da API, a cada AGENDADOR_INTERVALO segundos, e registra cada rodada em
`wkf_execucoes_rotina`. Cada rotina abre a própria sessão e confirma sozinha: uma falha não derruba as outras.
Com mais de uma réplica do backend, ligue o agendador em apenas uma (AGENDADOR_ATIVO=false nas demais).
"""
import asyncio
import logging
from collections.abc import Callable
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal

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


# claude-1 — BI
def _bi_relatorios_agendados(db: Session) -> str:
    from app.modules.bi import inteligencia
    r = inteligencia.executar_pendentes(db)
    return f"relatórios agendados: {r['executados']} gerado(s), {r['erros']} com erro"


def _bi_alertas(db: Session) -> str:
    from app.modules.bi import inteligencia
    r = inteligencia.avaliar_alertas_ativos(db)
    return f"alertas gerenciais: {r['avaliados']} avaliado(s), {r['disparados']} disparado(s), {r['erros']} erro(s)"


# claude-1 — fechamento
def _portal_pagamentos(db: Session) -> str:
    from app.modules.portal_cliente import pagamentos
    r = pagamentos.rotina(db)
    return (f"checkout do portal: {r['confirmados']} pagamento(s) confirmado(s), {r['compensado']} compensado(s) "
            f"nas NFs, {r['erros']} erro(s)")


ROTINAS: dict[str, tuple[str, Callable[[Session], str]]] = {
    "escalonar_workflow": ("Escalonar etapas de aprovação vencidas", _escalonar_workflow),
    "avisar_atrasos": ("Avisar aprovadores de prazos vencidos", _avisar_atrasos),
    "entregar_outbox": ("Entregar eventos e webhooks pendentes", _entregar_outbox),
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
    # claude-1 — fechamento
    "portal_pagamentos": ("Confirmar pagamentos do checkout do portal e compensar as NFs faturadas",
                          _portal_pagamentos),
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
        try:
            resultado = ROTINAS[nome][1](db)
            db.commit()
            execucao = db.get(ExecucaoRotina, execucao.id)
            execucao.sucesso, execucao.resultado = True, resultado
        except Exception as exc:  # noqa: BLE001 — a rodada registra qualquer falha e segue para a próxima rotina
            db.rollback()
            execucao = db.get(ExecucaoRotina, execucao.id)
            execucao.sucesso, execucao.resultado = False, f"{type(exc).__name__}: {exc}"[:2000]
            log.exception("Rotina %s falhou", nome)
        execucao.fim = datetime.now()
        db.commit()
        return {"id": execucao.id, "rotina": nome, "sucesso": execucao.sucesso, "resultado": execucao.resultado}


async def laco() -> None:
    while True:
        await asyncio.sleep(settings.agendador_intervalo)
        for nome in ROTINAS:
            await asyncio.to_thread(executar, nome)
