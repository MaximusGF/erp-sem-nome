"""Solicitações de vistoria e medição: regras de agenda, decisões da gerência, confirmação, remarcação e execução.

Estados da solicitação (possíveis, não uma sequência obrigatória): aguardando_gerente (exceção a autorizar) →
aguardando_lider → confirmada / reagendada → em_execucao → concluida; ou cancelada / recusada. Concluída quer dizer
que todos os ambientes da visita tiveram desfecho — não que todos foram aprovados.
"""
import hashlib
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.core.models import Usuario
from app.modules.engenharia import contratos as ctr
from app.modules.engenharia import regras
from app.modules.engenharia.models import (
    AGUARDANDO_GERENTE, AGUARDANDO_LIDER, AMB_APROVADO, AMB_NOVA_MEDICAO, AMB_PASSADO, AMB_REVISAO_COMERCIAL,
    AMB_VISTORIA_APROVADA, CANCELADA, CATEGORIAS_REAGENDAMENTO, COMPLETA, CONCLUIDA, CONFIRMADA, CONFORME, Desvio,
    EM_EXECUCAO, MEDICAO, NAO_CONFORME, NAO_REALIZADO, PARCIAL, PENDENTE, PENDENTES, REAGENDADA, RECUSADA,
    SOLICITACAO_ATIVA, VISTORIA, AmbienteEngenharia, ArquivoExecucao, ContratoEngenharia, ExecucaoAmbiente,
    ItemTecnico, MedidaAmbiente, Reagendamento, SolicitacaoAmbiente, SolicitacaoVisita,
)

OCUPA_AGENDA = (CONFIRMADA, REAGENDADA, EM_EXECUCAO)
DESVIOS_DE_AGENDA = ("ANTECIPACAO_MEDICAO", "ANTECIPACAO_CONFERENCIA", "ATENDIMENTO_PRIORITARIO",
                     "MEDICAO_FORA_CALENDARIO", "EXCECAO_PRAZO", "OUTRO")
MAX_MEDIDAS_POR_ITEM = 30
MAX_VIDEOS = 5


# ---- calendário ---------------------------------------------------------------------------------------------------

def dias_regulares(cfg) -> set[int]:
    return {int(x) for x in cfg.dias_regulares.split(",") if x.strip().isdigit()}


def dias_uteis_ate(db: Session, filial_id: int | None, alvo: date) -> int:
    """Dias úteis contados de amanhã até a data alvo (calendário corporativo: fins de semana e feriados)."""
    from app.modules.corporativo.service import nao_uteis
    cache: dict[int, set[date]] = {}
    n, d = 0, date.today()
    while d < alvo:
        d += timedelta(days=1)
        if d.year not in cache:
            cache[d.year] = nao_uteis(db, filial_id, d.year)
        if d not in cache[d.year]:
            n += 1
    return n


def conferentes_ativos(db: Session, coligada_id: int) -> list[Usuario]:
    return regras.usuarios_com(db, coligada_id, "ENG_EXECUCAO", "executar")


def _ocupacao(db: Session, coligada_id: int, dia: date, etapa: str, ignorar: int | None = None):
    stmt = (select(SolicitacaoVisita).join(ContratoEngenharia, ContratoEngenharia.id == SolicitacaoVisita.contrato_id)
            .where(ContratoEngenharia.coligada_id == coligada_id, SolicitacaoVisita.data_confirmada == dia,
                   SolicitacaoVisita.estado.in_(OCUPA_AGENDA)))
    if ignorar:
        stmt = stmt.where(SolicitacaoVisita.id != ignorar)
    return [s for s in db.scalars(stmt) if s.etapa == etapa], list(db.scalars(stmt))


def verificar_vaga(db: Session, coligada_id: int, dia: date, hora: time, etapa: str, conferente_id: int,
                   ignorar: int | None = None) -> None:
    """Conferente ativo, sem passar da capacidade dele e do dia, e sem outra visita no mesmo horário."""
    cfg = regras.configuracao(db, coligada_id)
    if dia < date.today():
        raise RegraNegocio("A data da visita não pode estar no passado")
    ativos = {u.id for u in conferentes_ativos(db, coligada_id)}
    u = db.get(Usuario, conferente_id)
    if u is None or not u.ativo or (conferente_id not in ativos and not u.admin):
        raise RegraNegocio("Conferente inativo ou sem permissão de executar visitas")
    # claude-2 — V10 pacote D2 (V10-PES-05): agenda verifica SST sem expor laudos.
    from app.modules.folha.v10_sst import exigir_usuario
    exigir_usuario(db, coligada_id, conferente_id, [f"PAPEL:CONFERENTE_{etapa}"], dia)
    capacidade = cfg.capacidade_medicao if etapa == MEDICAO else cfg.capacidade_vistoria
    mesma_etapa, todas = _ocupacao(db, coligada_id, dia, etapa, ignorar)
    do_conferente = [s for s in mesma_etapa if s.conferente_id == conferente_id]
    if len(do_conferente) >= capacidade:
        raise RegraNegocio(f"{u.nome} já tem {capacidade} {etapa.lower()}(ões) em {dia:%d/%m/%Y} (capacidade do dia)")
    if len(mesma_etapa) >= capacidade * max(len(ativos), 1):
        raise RegraNegocio(f"Capacidade da equipe para {etapa.lower()} em {dia:%d/%m/%Y} esgotada")
    if any(s.conferente_id == conferente_id and (s.hora_confirmada == hora) for s in todas):
        raise RegraNegocio(f"{u.nome} já tem outra visita em {dia:%d/%m/%Y} às {hora:%H:%M}")


def _desvio_autoriza(db: Session, desvio_id: int | None, contrato_id: int) -> Desvio | None:
    if not desvio_id:
        return None
    d = db.get(Desvio, desvio_id)
    if d is None or d.contrato_id != contrato_id or d.estado != "ABERTO" or d.tipo not in DESVIOS_DE_AGENDA:
        raise RegraNegocio("Desvio informado não autoriza esta visita (precisa estar aberto e ser deste contrato)")
    return d


# ---- elegibilidade e criação -------------------------------------------------------------------------------------

def pendentes_da_etapa(c: ContratoEngenharia, etapa: str) -> list[AmbienteEngenharia]:
    if etapa == VISTORIA:
        return [a for a in c.ambientes if a.situacao not in (AMB_VISTORIA_APROVADA, AMB_APROVADO, AMB_PASSADO)]
    return [a for a in c.ambientes if a.situacao not in (AMB_APROVADO, AMB_PASSADO)]


def impedimento_ambiente(a: AmbienteEngenharia, etapa: str) -> str | None:
    if a.situacao in (AMB_APROVADO, AMB_PASSADO):
        return "já aprovado"
    if etapa == VISTORIA and a.situacao == AMB_VISTORIA_APROVADA:
        return "já tem vistoria aprovada (siga para a medição)"
    if a.solicitacao_ativa_id:
        return "já está em outra solicitação ativa"
    if a.precisa_revisao or a.situacao == AMB_REVISAO_COMERCIAL:
        return "precisa de revisão comercial antes de nova visita"
    if not a.apto:
        return "não apto (há requisito do checklist respondido Não)"
    return None


def solicitar(db: Session, ctx, c: ContratoEngenharia, dados) -> SolicitacaoVisita:
    if dados.etapa not in (VISTORIA, MEDICAO):
        raise RegraNegocio("Escolha vistoria ou medição")
    if not dados.ambiente_ids:
        raise RegraNegocio("Selecione ao menos um ambiente")
    meus = {a.id: a for a in c.ambientes}
    escolhidos = []
    for aid in dict.fromkeys(dados.ambiente_ids):
        a = meus.get(aid)
        if a is None:
            raise RegraNegocio("Ambiente não pertence a este contrato")
        motivo = impedimento_ambiente(a, dados.etapa)
        if motivo:
            raise RegraNegocio(f"{a.nome}: {motivo}")
        escolhidos.append(a)
    comp = ctr.completude(db, c)
    if not comp["pronto_medicao"]:
        raise RegraNegocio(f"Documentos exigidos para a visita: {', '.join(comp['faltam_para_visita'])}")
    if dados.data_desejada < date.today() or (dados.data_desejada == date.today()
                                               and dados.hora_desejada <= datetime.now().time()):
        raise RegraNegocio("Data e horário não podem estar no passado")
    origem = None
    if dados.origem_id:  # pendentes de uma visita concluída
        origem = db.get(SolicitacaoVisita, dados.origem_id)
        if origem is None or origem.contrato_id != c.id or origem.estado != CONCLUIDA:
            raise RegraNegocio("Os pendentes só saem de uma visita concluída deste contrato")
        da_origem = {sa.ambiente_id for sa in origem.ambientes}
        if any(a.id not in da_origem for a in escolhidos):
            raise RegraNegocio("Reagendamento dos pendentes só inclui ambientes daquela visita")
        tipo = PENDENTES
    else:
        faltando = {a.id for a in pendentes_da_etapa(c, dados.etapa)} - {a.id for a in escolhidos}
        contratados_ok = c.quantidade_ambientes is None or len(c.ambientes) >= c.quantidade_ambientes
        tipo = COMPLETA if not faltando and contratados_ok else PARCIAL
    cfg = regras.configuracao(db, c.coligada_id)
    desvio = _desvio_autoriza(db, dados.desvio_id, c.id)
    fora = dados.data_desejada.weekday() not in dias_regulares(cfg)
    curta = dias_uteis_ate(db, ctx.filial.id if ctx.filial else None, dados.data_desejada) < cfg.antecedencia_dias_uteis
    exc_parcial = tipo == PARCIAL
    exc_calendario = fora and desvio is None
    exc_antecedencia = curta and desvio is None
    precisa_gerente = exc_parcial or exc_calendario or exc_antecedencia
    if precisa_gerente and len((dados.justificativa or "").strip()) < 10:
        motivos = [m for m, v in (("visita parcial", exc_parcial), ("fora dos dias regulares", exc_calendario),
                                  (f"antecedência menor que {cfg.antecedencia_dias_uteis} dias úteis", exc_antecedencia))
                   if v]
        raise RegraNegocio(f"Exceção ({', '.join(motivos)}): justifique com pelo menos 10 caracteres")
    s = SolicitacaoVisita(contrato_id=c.id, numero=regras.proximo_numero(db, SolicitacaoVisita, "SOL"),
                          etapa=dados.etapa, etapa_solicitada=dados.etapa, tipo=tipo,
                          estado=AGUARDANDO_GERENTE if precisa_gerente else AGUARDANDO_LIDER,
                          data_desejada=dados.data_desejada, hora_desejada=dados.hora_desejada,
                          excecao_parcial=exc_parcial, excecao_calendario=fora, excecao_antecedencia=curta,
                          justificativa=dados.justificativa, desvio_id=desvio.id if desvio else None,
                          origem_id=origem.id if origem else None, solicitante_id=ctx.usuario.id,
                          observacao=dados.observacao)
    s.ambientes = [SolicitacaoAmbiente(ambiente_id=a.id) for a in escolhidos]
    db.add(s)
    db.flush()
    for a in escolhidos:
        a.solicitacao_ativa_id = s.id
    nomes = ", ".join(a.nome for a in escolhidos)
    regras.evento(db, c.id, ctx, "SOLICITACAO", s.id, "SOLICITADA",
                  f"{s.numero} {s.etapa.lower()} {s.tipo.lower()} para {s.data_desejada:%d/%m/%Y}: {nomes}")
    if precisa_gerente:
        regras.avisar(db, [u.id for u in regras.usuarios_com(db, c.coligada_id, "ENG_EXCECOES", "aprovar")],
                      f"{c.numero_cadastro}: exceção de visita para aprovar", f"{s.numero} — {s.justificativa}",
                      "/engenharia/aprovacoes")
    else:
        regras.avisar(db, [u.id for u in regras.usuarios_com(db, c.coligada_id, "ENG_AGENDA", "confirmar")],
                      f"{c.numero_cadastro}: nova solicitação de {s.etapa.lower()}", f"{s.numero} — {nomes}",
                      "/engenharia/conferencia")
    return s


def _liberar_ambientes(db: Session, s: SolicitacaoVisita) -> None:
    for sa in s.ambientes:
        a = db.get(AmbienteEngenharia, sa.ambiente_id)
        if a.solicitacao_ativa_id == s.id:
            a.solicitacao_ativa_id = None


def decidir_excecao(db: Session, ctx, s: SolicitacaoVisita, aprovar: bool, parecer: str | None, versao: int):
    regras.conferir_versao(s, versao)
    if s.estado != AGUARDANDO_GERENTE:
        raise RegraNegocio("Esta solicitação não está aguardando a gerência")
    if not aprovar and len((parecer or "").strip()) < 10:
        raise RegraNegocio("Informe o motivo da recusa (mínimo 10 caracteres)")
    s.decisao_por_id, s.decisao_em, s.parecer = ctx.usuario.id, regras.agora(), parecer
    c = db.get(ContratoEngenharia, s.contrato_id)
    if aprovar:
        s.estado = AGUARDANDO_LIDER
        regras.avisar(db, [u.id for u in regras.usuarios_com(db, c.coligada_id, "ENG_AGENDA", "confirmar")],
                      f"{c.numero_cadastro}: exceção aprovada", f"{s.numero} segue para a agenda", "/engenharia/conferencia")
    else:
        s.estado = RECUSADA
        _liberar_ambientes(db, s)
    regras.evento(db, c.id, ctx, "SOLICITACAO", s.id, "EXCECAO_APROVADA" if aprovar else "RECUSADA", parecer)
    regras.avisar(db, [s.solicitante_id, c.consultor_id], f"{c.numero_cadastro}: exceção {'aprovada' if aprovar else 'recusada'}",
                  f"{s.numero}: {parecer or ''}")
    db.flush()
    return s


# ---- agenda: confirmar e remarcar -----------------------------------------------------------------------------------

def _autorizado_fora_do_calendario(db: Session, s: SolicitacaoVisita) -> bool:
    if s.excecao_calendario and s.decisao_por_id and s.estado != RECUSADA:
        return True
    d = db.get(Desvio, s.desvio_id) if s.desvio_id else None
    return bool(d and d.estado == "ABERTO")


def confirmar(db: Session, ctx, s: SolicitacaoVisita, dados, versao: int):
    """A conferência confirma data, horário, natureza e conferente. Data fora dos dias regulares sem autorização vira
    proposta para a gerência, sem confirmar."""
    regras.conferir_versao(s, versao)
    if s.estado != AGUARDANDO_LIDER:
        raise RegraNegocio("Só solicitação aguardando a conferência é confirmada (remarcações usam Reagendar)")
    c = db.get(ContratoEngenharia, s.contrato_id)
    etapa = dados.etapa or s.etapa
    if etapa != s.etapa:
        _converter(db, ctx, c, s, etapa)
    cfg = regras.configuracao(db, c.coligada_id)
    verificar_vaga(db, c.coligada_id, dados.data, dados.hora, etapa, dados.conferente_id, ignorar=s.id)
    if dados.data.weekday() not in dias_regulares(cfg) and not _autorizado_fora_do_calendario(db, s):
        return _propor_ao_gerente(db, ctx, c, s, dados, "OUTRO", "Confirmação fora dos dias regulares")
    s.data_confirmada, s.hora_confirmada, s.conferente_id = dados.data, dados.hora, dados.conferente_id
    s.estado, s.confirmada_por_id = CONFIRMADA, ctx.usuario.id
    regras.evento(db, c.id, ctx, "SOLICITACAO", s.id, "CONFIRMADA",
                  f"{s.numero} {etapa.lower()} em {dados.data:%d/%m/%Y} {dados.hora:%H:%M}")
    regras.avisar(db, [dados.conferente_id], f"Visita designada: {c.numero_cadastro}",
                  f"{s.numero} — {etapa.lower()} em {dados.data:%d/%m/%Y} às {dados.hora:%H:%M}", "/engenharia/execucao")
    regras.avisar(db, [c.consultor_id], f"{c.numero_cadastro}: visita confirmada",
                  f"{s.numero} em {dados.data:%d/%m/%Y} às {dados.hora:%H:%M}")
    db.flush()
    return s


def _converter(db: Session, ctx, c: ContratoEngenharia, s: SolicitacaoVisita, etapa: str) -> None:
    """Vistoria pode virar medição (sem vistoria aprovada, o checklist técnico é feito junto da medição)."""
    if etapa not in (VISTORIA, MEDICAO):
        raise RegraNegocio("Natureza inválida")
    if etapa == VISTORIA:
        for sa in s.ambientes:
            a = db.get(AmbienteEngenharia, sa.ambiente_id)
            if a.situacao == AMB_VISTORIA_APROVADA:
                raise RegraNegocio(f"{a.nome} já tem vistoria aprovada: a visita só pode ser de medição")
    regras.evento(db, c.id, ctx, "SOLICITACAO", s.id, "NATUREZA_ALTERADA", f"{s.etapa} → {etapa}")
    s.etapa = etapa


def _propor_ao_gerente(db: Session, ctx, c, s, dados, categoria, motivo):
    r = Reagendamento(solicitacao_id=s.id, categoria=categoria, motivo=motivo, data_anterior=s.data_confirmada,
                      hora_anterior=s.hora_confirmada, nova_data=dados.data, nova_hora=dados.hora,
                      conferente_id=dados.conferente_id, situacao=AGUARDANDO_GERENTE, proposto_por_id=ctx.usuario.id,
                      proposto_em=regras.agora())
    db.add(r)
    db.flush()
    regras.evento(db, c.id, ctx, "SOLICITACAO", s.id, "DATA_PROPOSTA_GERENCIA",
                  f"{s.numero}: {dados.data:%d/%m/%Y} {dados.hora:%H:%M} fora dos dias regulares")
    regras.avisar(db, [u.id for u in regras.usuarios_com(db, c.coligada_id, "ENG_EXCECOES", "aprovar")],
                  f"{c.numero_cadastro}: data fora do calendário para aprovar",
                  f"{s.numero} — {dados.data:%d/%m/%Y} {dados.hora:%H:%M}", "/engenharia/aprovacoes")
    return s


def reagendar(db: Session, ctx, s: SolicitacaoVisita, dados, versao: int):
    regras.conferir_versao(s, versao)
    if s.estado not in (CONFIRMADA, REAGENDADA):
        raise RegraNegocio("Só visita confirmada pode ser remarcada")
    if dados.categoria not in CATEGORIAS_REAGENDAMENTO:
        raise RegraNegocio("Escolha a categoria do reagendamento")
    if len((dados.motivo or "").strip()) < 5:
        raise RegraNegocio("Informe o motivo do reagendamento")
    c = db.get(ContratoEngenharia, s.contrato_id)
    conferente = dados.conferente_id or s.conferente_id
    etapa = dados.etapa or s.etapa
    if etapa != s.etapa:
        _converter(db, ctx, c, s, etapa)
    verificar_vaga(db, c.coligada_id, dados.data, dados.hora, etapa, conferente, ignorar=s.id)
    cfg = regras.configuracao(db, c.coligada_id)
    dados.conferente_id = conferente
    if dados.data.weekday() not in dias_regulares(cfg) and not _autorizado_fora_do_calendario(db, s):
        return _propor_ao_gerente(db, ctx, c, s, dados, dados.categoria, dados.motivo)
    db.add(Reagendamento(solicitacao_id=s.id, categoria=dados.categoria, motivo=dados.motivo,
                         data_anterior=s.data_confirmada, hora_anterior=s.hora_confirmada, nova_data=dados.data,
                         nova_hora=dados.hora, conferente_id=conferente, situacao="APLICADO",
                         proposto_por_id=ctx.usuario.id, proposto_em=regras.agora()))
    _aplicar_data(db, ctx, c, s, dados.data, dados.hora, conferente, CATEGORIAS_REAGENDAMENTO[dados.categoria])
    return s


def _aplicar_data(db, ctx, c, s, dia, hora, conferente, motivo):
    anterior = s.conferente_id
    s.data_confirmada, s.hora_confirmada, s.conferente_id = dia, hora, conferente
    s.estado = REAGENDADA if s.confirmada_por_id else CONFIRMADA
    s.confirmada_por_id = s.confirmada_por_id or ctx.usuario.id
    if s.estado == REAGENDADA:
        s.reagendamentos += 1
    regras.evento(db, c.id, ctx, "SOLICITACAO", s.id, s.estado, f"{s.numero} → {dia:%d/%m/%Y} {hora:%H:%M} ({motivo})")
    regras.avisar(db, [conferente, anterior, c.consultor_id], f"{c.numero_cadastro}: visita {s.estado.lower()}",
                  f"{s.numero} em {dia:%d/%m/%Y} às {hora:%H:%M} — {motivo}")
    db.flush()


def decidir_proposta(db: Session, ctx, r: Reagendamento, aprovar: bool, parecer: str | None):
    """Gerência decide a data fora do calendário. Recusar devolve ao agendamento anterior (não recusa a visita)."""
    if r.situacao != AGUARDANDO_GERENTE:
        raise RegraNegocio("Esta proposta de data já foi decidida")
    s = db.get(SolicitacaoVisita, r.solicitacao_id)
    c = db.get(ContratoEngenharia, s.contrato_id)
    r.decidido_por_id, r.decidido_em = ctx.usuario.id, regras.agora()
    if not aprovar:
        r.situacao = "RECUSADO"
        regras.evento(db, c.id, ctx, "SOLICITACAO", s.id, "DATA_RECUSADA", parecer)
        regras.avisar(db, [r.proposto_por_id], f"{c.numero_cadastro}: data fora do calendário recusada",
                      f"{s.numero}: mantido o agendamento anterior. {parecer or ''}")
        db.flush()
        return s
    if s.estado not in (AGUARDANDO_LIDER, CONFIRMADA, REAGENDADA):
        raise RegraNegocio("A visita mudou de situação; a proposta não pode mais ser aplicada")
    verificar_vaga(db, c.coligada_id, r.nova_data, r.nova_hora, s.etapa, r.conferente_id, ignorar=s.id)
    r.situacao = "APLICADO"
    _aplicar_data(db, ctx, c, s, r.nova_data, r.nova_hora, r.conferente_id, "data fora do calendário autorizada")
    return s


def cancelar(db: Session, ctx, s: SolicitacaoVisita, motivo: str, versao: int):
    regras.conferir_versao(s, versao)
    if s.estado not in SOLICITACAO_ATIVA or s.estado == EM_EXECUCAO:
        raise RegraNegocio("Só solicitação ainda não iniciada pode ser cancelada")
    if len((motivo or "").strip()) < 10:
        raise RegraNegocio("Justifique o cancelamento (mínimo 10 caracteres)")
    s.estado, s.motivo_cancelamento = CANCELADA, motivo
    _liberar_ambientes(db, s)
    c = db.get(ContratoEngenharia, s.contrato_id)
    regras.evento(db, c.id, ctx, "SOLICITACAO", s.id, "CANCELADA", motivo)
    regras.avisar(db, [s.conferente_id, c.consultor_id], f"{c.numero_cadastro}: visita cancelada", f"{s.numero}: {motivo}")
    db.flush()
    return s


# ---- execução ----------------------------------------------------------------------------------------------------------

def _pode_executar(ctx, s: SolicitacaoVisita) -> None:
    if s.conferente_id != ctx.usuario.id and not (ctx.usuario.admin or ctx.pode("ENG_AGENDA", "confirmar")):
        raise RegraNegocio("Esta visita está designada a outro conferente")


def iniciar(db: Session, ctx, s: SolicitacaoVisita) -> SolicitacaoVisita:
    _pode_executar(ctx, s)
    if s.estado not in (CONFIRMADA, REAGENDADA):
        raise RegraNegocio("A visita precisa estar confirmada para iniciar")
    s.estado, s.iniciada_em = EM_EXECUCAO, regras.agora()
    regras.evento(db, s.contrato_id, ctx, "SOLICITACAO", s.id, "EM_EXECUCAO", s.numero)
    db.flush()
    return s


def checklist_tecnico_aplicavel(s: SolicitacaoVisita, a: AmbienteEngenharia) -> bool:
    """Vistoria sempre confere o checklist; a medição confere quando o ambiente não tem vistoria aprovada."""
    return s.etapa == VISTORIA or not a.vistoria_aprovada_em


def execucao(db: Session, s: SolicitacaoVisita, ambiente_id: int, criar: bool = True) -> ExecucaoAmbiente | None:
    if ambiente_id not in {sa.ambiente_id for sa in s.ambientes}:
        raise RegraNegocio("Ambiente não faz parte desta visita")
    e = db.scalar(select(ExecucaoAmbiente).where(ExecucaoAmbiente.solicitacao_id == s.id,
                                                 ExecucaoAmbiente.ambiente_id == ambiente_id))
    if e is None and criar:
        e = ExecucaoAmbiente(solicitacao_id=s.id, ambiente_id=ambiente_id, etapa=s.etapa,
                             conferente_id=s.conferente_id, atualizado_em=regras.agora())
        db.add(e)
        db.flush()
    return e


def salvar_rascunho(db: Session, ctx, s: SolicitacaoVisita, ambiente_id: int, dados) -> ExecucaoAmbiente:
    _pode_executar(ctx, s)
    if s.estado != EM_EXECUCAO:
        raise RegraNegocio("Inicie a visita antes de registrar")
    e = execucao(db, s, ambiente_id)
    if e.finalizado_em:
        raise RegraNegocio("Registro finalizado não é reeditado; use as alterações de projeto")
    regras.conferir_versao(e, dados.versao)
    por_item: dict[int | None, int] = {}
    for m in dados.medidas:
        por_item[m.item_id] = por_item.get(m.item_id, 0) + 1
        if por_item[m.item_id] > MAX_MEDIDAS_POR_ITEM:
            raise RegraNegocio(f"Até {MAX_MEDIDAS_POR_ITEM} linhas de medida por item")
        if not m.titulo.strip():
            raise RegraNegocio("Toda medida precisa de título")
    for k in ("resultado", "motivo_nao_realizado", "pendencias", "pendencia_impeditiva", "observacao", "acesso_tipo",
              "acesso_pavimento", "acesso_elevador", "acesso_escada", "acesso_porta_largura_mm", "acesso_observacao"):
        setattr(e, k, getattr(dados, k))
    e.itens = [ItemTecnico(item_id=i.item_id, resposta=i.resposta or None, observacao=i.observacao,
                           motivo_reprovacao=i.motivo_reprovacao) for i in dados.itens]
    e.medidas = [MedidaAmbiente(item_id=m.item_id, ordem=n, titulo=m.titulo.strip()[:80], valor_mm=m.valor_mm)
                 for n, m in enumerate(dados.medidas, start=1)]
    e.conferente_id, e.atualizado_em = ctx.usuario.id, regras.agora()
    db.flush()
    return e


def anexar(db: Session, ctx, s: SolicitacaoVisita, ambiente_id: int, tipo: str, item_id: int | None, nome: str,
           mime: str, conteudo: bytes,
           medida_chave: str | None = None) -> ArquivoExecucao:
    _pode_executar(ctx, s)
    if s.estado != EM_EXECUCAO:
        raise RegraNegocio("Inicie a visita antes de anexar evidências")
    e = execucao(db, s, ambiente_id)
    if e.finalizado_em:
        raise RegraNegocio("Registro finalizado não recebe novos arquivos")
    ext = ctr.extensao(nome)
    if tipo == "VIDEO":
        if ext not in ctr.EXT_VIDEO:
            raise RegraNegocio("Vídeo em formato não aceito (MP4, MOV, WEBM)")
        if len(conteudo) > ctr.LIMITE_VIDEO:
            raise RegraNegocio("Vídeo acima de 30 MB")
        if sum(1 for a in e.arquivos if a.tipo == "VIDEO") >= MAX_VIDEOS:
            raise RegraNegocio(f"Até {MAX_VIDEOS} vídeos por ambiente")
    elif tipo == "FOTO":
        if ext not in ctr.EXT_IMAGEM:
            raise RegraNegocio("Foto em formato não aceito (JPG, PNG, WEBP, HEIC)")
        if len(conteudo) > ctr.LIMITE_ARQUIVO:
            raise RegraNegocio("Foto acima de 15 MB")
    elif tipo == "MEDIDAS":
        if ext not in ctr.EXT_DOCUMENTO:
            raise RegraNegocio("Arquivo de medidas em formato não aceito (PDF, imagem, DWG, DXF)")
        if len(conteudo) > ctr.LIMITE_ARQUIVO:
            raise RegraNegocio("Arquivo acima de 15 MB")
    else:
        raise RegraNegocio("Tipo de arquivo inválido")
    if not conteudo:
        raise RegraNegocio("Arquivo vazio")
    arq = ArquivoExecucao(execucao_id=e.id, tipo=tipo, item_id=item_id, nome=nome[:200], mime=(mime or "")[:80],
                          tamanho=len(conteudo), sha256=hashlib.sha256(conteudo).hexdigest(), conteudo=conteudo,
                          enviado_em=regras.agora(), medida_chave=(medida_chave or None) and medida_chave[:40])
    e.arquivos.append(arq)
    db.flush()
    return arq


def finalizar(db: Session, ctx, s: SolicitacaoVisita, ambiente_id: int, versao: int) -> ExecucaoAmbiente:
    _pode_executar(ctx, s)
    if s.estado != EM_EXECUCAO:
        raise RegraNegocio("A visita não está em execução")
    e = execucao(db, s, ambiente_id, criar=False)
    if e is None:
        raise RegraNegocio("Registre o ambiente antes de finalizar")
    regras.conferir_versao(e, versao)
    if e.finalizado_em:
        raise RegraNegocio("Ambiente já finalizado nesta visita")
    a = db.get(AmbienteEngenharia, ambiente_id)
    c = db.get(ContratoEngenharia, s.contrato_id)
    if e.resultado not in (CONFORME, NAO_CONFORME, PENDENTE, NAO_REALIZADO):
        raise RegraNegocio("Informe o resultado do ambiente")
    if e.resultado == NAO_REALIZADO:
        if len((e.motivo_nao_realizado or "").strip()) < 5:
            raise RegraNegocio(f"Informe por que {a.nome} não foi {'medido' if s.etapa == MEDICAO else 'vistoriado'}")
    else:
        if checklist_tecnico_aplicavel(s, a):
            fotos_item = {f.item_id for f in e.arquivos if f.tipo == "FOTO" and f.item_id}
            for i in e.itens:
                if i.resposta == "NAO" and (not (i.motivo_reprovacao or "").strip() or i.item_id not in fotos_item):
                    raise RegraNegocio("Requisito marcado Não exige motivo e foto")
        if s.etapa == MEDICAO:
            if not any(f.tipo == "MEDIDAS" for f in e.arquivos):
                raise RegraNegocio("Anexe o arquivo de medidas")
            if not any(f.tipo == "FOTO" for f in e.arquivos):
                raise RegraNegocio("Anexe ao menos uma fotografia")
            if not (e.acesso_tipo and e.acesso_pavimento):
                raise RegraNegocio("Informe as condições de acesso ao imóvel (tipo e pavimento)")
        if e.resultado == PENDENTE and not (e.pendencias or "").strip():
            raise RegraNegocio("Descreva a pendência encontrada")
    e.finalizado_em = regras.agora()
    _aplicar_resultado(db, ctx, c, s, a, e)
    if all(execucao(db, s, sa.ambiente_id, criar=False) is not None
           and execucao(db, s, sa.ambiente_id, criar=False).finalizado_em for sa in s.ambientes):
        s.estado, s.concluida_em = CONCLUIDA, regras.agora()
        regras.evento(db, c.id, ctx, "SOLICITACAO", s.id, "CONCLUIDA", s.numero)
        regras.avisar(db, [c.consultor_id, s.solicitante_id], f"{c.numero_cadastro}: visita concluída",
                      f"{s.numero}: veja o resultado de cada ambiente.")
    ctr.atualizar_liberacao_integral(db, ctx, c)
    db.flush()
    return e


def _aplicar_resultado(db, ctx, c, s, a, e) -> None:
    agora = regras.agora()
    a.solicitacao_ativa_id = None
    if e.resultado == CONFORME:
        if s.etapa == VISTORIA:
            a.vistoria_aprovada_em, a.situacao = agora, AMB_VISTORIA_APROVADA
        else:
            a.medicao_aprovada_em, a.situacao = agora, AMB_APROVADO
            if not a.vistoria_aprovada_em:
                a.vistoria_aprovada_em = agora  # checklist conferido junto da medição
    elif e.resultado == NAO_CONFORME:
        a.precisa_revisao, a.situacao = True, AMB_REVISAO_COMERCIAL
        a.motivo_revisao = e.pendencias or e.observacao or "Não conforme na visita técnica"
        ctr.recalcular_aptidao(db, c, a)
        regras.avisar(db, [c.consultor_id], f"{c.numero_cadastro}: {a.nome} voltou para revisão comercial",
                      a.motivo_revisao)
    elif e.resultado == PENDENTE:
        a.situacao = AMB_NOVA_MEDICAO
        regras.avisar(db, [c.consultor_id], f"{c.numero_cadastro}: pendência técnica em {a.nome}",
                      e.pendencias or "")
    regras.evento(db, c.id, ctx, "EXECUCAO", e.id, e.resultado, f"{s.numero} — {a.nome}")


def pendentes_para_reagendar(db: Session, s: SolicitacaoVisita) -> list[AmbienteEngenharia]:
    """Ambientes de uma visita concluída que ficaram pendentes ou não realizados e ainda podem voltar à agenda."""
    if s.estado != CONCLUIDA:
        return []
    saida = []
    for sa in s.ambientes:
        e = execucao(db, s, sa.ambiente_id, criar=False)
        a = db.get(AmbienteEngenharia, sa.ambiente_id)
        if e and e.resultado in (PENDENTE, NAO_REALIZADO) and impedimento_ambiente(a, s.etapa) is None:
            saida.append(a)
    return saida


def agenda(db: Session, coligada_id: int, etapa: str, inicio: date, fim: date) -> list[SolicitacaoVisita]:
    return list(db.scalars(
        select(SolicitacaoVisita).join(ContratoEngenharia, ContratoEngenharia.id == SolicitacaoVisita.contrato_id)
        .where(ContratoEngenharia.coligada_id == coligada_id, SolicitacaoVisita.etapa == etapa,
               func.coalesce(SolicitacaoVisita.data_confirmada, SolicitacaoVisita.data_desejada) >= inicio,
               func.coalesce(SolicitacaoVisita.data_confirmada, SolicitacaoVisita.data_desejada) <= fim,
               SolicitacaoVisita.estado.notin_((CANCELADA, RECUSADA)))
        .order_by(func.coalesce(SolicitacaoVisita.data_confirmada, SolicitacaoVisita.data_desejada))))


def capacidade_da_equipe(db: Session, coligada_id: int, dia: date) -> list[dict]:
    cfg = regras.configuracao(db, coligada_id)
    _, todas = _ocupacao(db, coligada_id, dia, MEDICAO)
    saida = []
    for u in conferentes_ativos(db, coligada_id):
        minhas = [s for s in todas if s.conferente_id == u.id]
        saida.append({"conferente_id": u.id, "conferente": u.nome,
                      "medicoes": sum(1 for s in minhas if s.etapa == MEDICAO), "capacidade_medicao": cfg.capacidade_medicao,
                      "vistorias": sum(1 for s in minhas if s.etapa == VISTORIA),
                      "capacidade_vistoria": cfg.capacidade_vistoria,
                      "horarios": sorted(s.hora_confirmada.strftime("%H:%M") for s in minhas if s.hora_confirmada)})
    return saida


# ---- V10 pacote B2 (AUT-032): janelas livres --------------------------------------------------------------------------
HORARIOS_JANELA = (time(8, 0), time(10, 0), time(14, 0), time(16, 0))


def janelas_livres(db: Session, coligada_id: int, filial_id: int | None, etapa: str, dias: int = 14) -> list[dict]:
    """Oferece data, hora e conferente com vaga nos próximos dias regulares (respeita antecedência mínima).

    Só dias regulares aparecem; data fora do padrão continua exigindo exceção da gerência na solicitação.
    Reaproveita verificar_vaga, então capacidade, conflito de horário e conferente ativo valem igual à solicitação.
    """
    cfg = regras.configuracao(db, coligada_id)
    regulares = dias_regulares(cfg)
    conferentes = conferentes_ativos(db, coligada_id)
    saida, d, visto = [], date.today(), 0
    while visto < max(1, min(dias, 60)):
        d += timedelta(days=1)
        visto += 1
        if d.weekday() not in regulares:
            continue
        if dias_uteis_ate(db, filial_id, d) < cfg.antecedencia_dias_uteis:
            continue
        vagas = []
        for u in conferentes:
            for h in HORARIOS_JANELA:
                try:
                    verificar_vaga(db, coligada_id, d, h, etapa, u.id)
                except RegraNegocio:
                    continue
                vagas.append({"hora": h.strftime("%H:%M"), "conferente_id": u.id, "conferente": u.nome})
        if vagas:
            saida.append({"data": d.isoformat(), "dia_semana": d.weekday(), "vagas": vagas})
    return saida
