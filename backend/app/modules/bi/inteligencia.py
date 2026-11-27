"""Inteligência do BI: previsão estatística, detecção de anomalias, alertas gerenciais, relatórios agendados e
auditoria de dados. As rotinas do agendador rodam com o contexto (coligada, filiais e permissões) do usuário
que criou a regra ou a agenda — nunca enxergam mais do que ele enxergaria na tela.
"""
import json
import secrets
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from statistics import mean, pstdev

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, cnpj_valido, cpf_valido, q
from app.modules.bi import expressoes, previsao
from app.modules.bi import metricas as mt
from app.modules.bi import service as bi
from app.modules.bi.models import (
    AgendamentoBI, AlertaBI, AnomaliaBI, AuditoriaDadosBI, ExecucaoRelatorioBI, InconsistenciaBI,
    NotificacaoAlertaBI, PontoPrevisaoBI, PrevisaoBI, RegraAnomaliaBI, RelatorioBI,
)
from app.modules.core.models import Coligada, Usuario
from app.modules.seguranca.service import Contexto, coligadas_permitidas, filiais_permitidas, permissoes


def contexto_de(db: Session, usuario_id: int, coligada_id: int) -> Contexto:
    """Contexto equivalente ao da tela, para rotinas sem requisição (agendador)."""
    usuario = db.get(Usuario, usuario_id)
    coligada = db.get(Coligada, coligada_id)
    if usuario is None or not usuario.ativo or coligada is None:
        raise RegraNegocio("Usuário responsável inativo ou coligada inexistente")
    if coligada.id not in {c.id for c in coligadas_permitidas(db, usuario)}:
        raise RegraNegocio(f"{usuario.nome} não tem mais acesso à coligada")
    filiais = filiais_permitidas(db, usuario, coligada_id)
    perms, supervisor = permissoes(db, usuario, coligada_id)
    return Contexto(usuario, coligada, None, filiais, perms, supervisor)


def validar_destinatarios(db: Session, coligada_id: int, ids: list[int], recurso: str | None = None) -> list[int]:
    """Destinatário autorizado: usuário ativo, com acesso à coligada e (se pedido) à consulta do recurso."""
    if not ids:
        raise RegraNegocio("Informe ao menos um destinatário")
    for uid in ids:
        u = db.get(Usuario, uid)
        if u is None or not u.ativo:
            raise RegraNegocio(f"Destinatário inexistente ou inativo: {uid}")
        if coligada_id not in {c.id for c in coligadas_permitidas(db, u)}:
            raise RegraNegocio(f"Destinatário sem acesso à coligada: {u.nome}")
        if recurso and not u.admin and "consultar" not in permissoes(db, u, coligada_id)[0].get(recurso, set()):
            raise RegraNegocio(f"Destinatário sem permissão para consultar o resultado: {u.nome}")
    return sorted(set(ids))


def _notificar(db: Session, uid: int, tipo: str, titulo: str, mensagem: str, link: str, chave: str | None) -> bool:
    from app.modules.workflow import notificacoes
    return notificacoes.notificar(db, uid, tipo, titulo, mensagem, link, chave) is not None


def valor_referencia(db: Session, ctx: Contexto, ref: str, ini: date, fim: date) -> tuple[Decimal | None, str]:
    """Valor de uma métrica do catálogo ou de um KPI ("KPI:<código>") no período, com o nome para exibição."""
    if ref.startswith("KPI:"):
        ind = bi.indicador_da_coligada(db, ctx, ref[4:])
        r = bi.avaliar_indicador(db, ctx, ind, ini, fim)
        return (None if r["valor"] is None else Decimal(str(r["valor"]))), ind.nome
    m = mt.metrica(ref)
    if not bi.pode_metrica(ctx, m):
        return None, m.nome
    return m.valor(db, bi.escopo(ctx), ini, fim), m.nome


def validar_referencia(db: Session, ctx: Contexto, ref: str) -> None:
    if ref.startswith("KPI:"):
        bi.indicador_da_coligada(db, ctx, ref[4:])
    else:
        bi.exigir_metrica(ctx, ref)


# ---- previsão estatística ----------------------------------------------------------------------------------

def calcular_previsao(db: Session, ctx: Contexto, p: PrevisaoBI) -> PrevisaoBI:
    m = bi.exigir_metrica(ctx, p.variavel_alvo)
    if m.posicao:
        raise RegraNegocio(f"{m.nome} é posição atual, sem histórico mensal: escolha uma métrica de fluxo")
    if not 3 <= p.janela_treinamento <= 60:
        raise RegraNegocio("Janela de treinamento entre 3 e 60 meses")
    if not 1 <= p.horizonte <= 24:
        raise RegraNegocio("Horizonte entre 1 e 24 meses")
    hoje = date.today()
    ultimo = mt.somar_meses(hoje.year, hoje.month, -1)  # o mês corrente está incompleto: fica fora do treino
    meses = mt.competencias(*ultimo, p.janela_treinamento)
    pontos = mt.serie_mensal(db, p.variavel_alvo, bi.escopo(ctx), meses)
    historico = [(mm, float(pt["valor"])) for (_, mm), pt in zip(meses, pontos)]
    r = previsao.prever(p.metodo, historico, p.horizonte, p.confianca)
    p.pontos.clear()
    for pt, aj in zip(pontos, r["ajustados"]):
        p.pontos.append(PontoPrevisaoBI(competencia=pt["competencia"], tipo="HISTORICO", valor=q(pt["valor"]),
                                        ajustado=None if aj is None else q(Decimal(str(aj)))))
    for h, prev in enumerate(r["previsoes"], start=1):
        a, mm = mt.somar_meses(*ultimo, h)
        p.pontos.append(PontoPrevisaoBI(competencia=f"{a:04d}-{mm:02d}", tipo="PREVISTO",
                                        valor=q(Decimal(str(prev["valor"]))),
                                        inferior=q(Decimal(str(prev["inferior"]))),
                                        superior=q(Decimal(str(prev["superior"])))))
    p.periodos_usados, p.validacao = r["periodos"], r["validacao"]
    p.mape = None if r["mape"] is None else Decimal(str(r["mape"]))
    p.parametros_modelo = json.dumps({**r["parametros"], "z": r["z"]})
    p.filiais = json.dumps(ctx.filiais_ids)
    p.dataset_versao = datetime.now()
    db.flush()
    return p


def acuracia(db: Session, ctx: Contexto, p: PrevisaoBI) -> list[dict]:
    """Previsto × realizado dos meses previstos que já fecharam (análise de desvio da previsão)."""
    hoje = date.today()
    saida = []
    for pt in p.pontos:
        if pt.tipo != "PREVISTO":
            continue
        a, mm = (int(x) for x in pt.competencia.split("-"))
        if (a, mm) >= (hoje.year, hoje.month):
            continue
        real = mt.calcular(db, p.variavel_alvo, bi.escopo(ctx), date(a, mm, 1), mt.ultimo_dia(a, mm))
        saida.append({"competencia": pt.competencia, "previsto": float(pt.valor), "realizado": float(real),
                      "desvio": float(q(real - pt.valor)),
                      "dentro_intervalo": pt.inferior <= real <= pt.superior})
    return saida


# ---- detecção de anomalias -----------------------------------------------------------------------------------

PROCESSOS = ("PAGAMENTOS", "RECEBIMENTOS", "VENDAS", "COMPRAS")
METODOS_ANOMALIA = ("ZSCORE", "DUPLICIDADE")


def validar_regra_anomalia(dados: dict) -> None:
    if dados["processo"] not in PROCESSOS:
        raise RegraNegocio(f"Processo inválido: use {', '.join(PROCESSOS)}")
    if dados["metodo"] not in METODOS_ANOMALIA:
        raise RegraNegocio("Método inválido: ZSCORE ou DUPLICIDADE")
    lim = Decimal(str(dados["limite_sensibilidade"]))
    if dados["metodo"] == "ZSCORE" and not Decimal(1) <= lim <= 10:
        raise RegraNegocio("Sensibilidade do z-score entre 1 e 10 desvios-padrão")
    if dados["metodo"] == "DUPLICIDADE" and not (ZERO <= lim <= 30 and lim == lim.to_integral_value()):
        raise RegraNegocio("Na duplicidade, a sensibilidade é a distância em dias: inteiro de 0 a 30")
    if not 7 <= int(dados["janela_dias"]) <= 730:
        raise RegraNegocio("Janela entre 7 e 730 dias")


def _documentos_processo(db: Session, ctx: Contexto, processo: str, ini: date, fim: date) -> list[dict]:
    from app.modules.cadastros.models import Parceiro
    from app.modules.financeiro.models import Titulo
    from app.modules.movimentos.models import Movimento, TipoMovimento
    filiais = ctx.filiais_ids or [0]
    if processo in ("PAGAMENTOS", "RECEBIMENTOS"):
        ctx.exigir("FIN_TITULOS", "consultar")
        tipo = "PAGAR" if processo == "PAGAMENTOS" else "RECEBER"
        rows = db.execute(select(Titulo.id, Titulo.filial_id, Titulo.prefixo, Titulo.numero, Titulo.parcela,
                                 Titulo.parceiro_id, Parceiro.nome, Titulo.emissao, Titulo.valor)
                          .join(Parceiro, Titulo.parceiro_id == Parceiro.id)
                          .where(Titulo.filial_id.in_(filiais), Titulo.tipo == tipo, Titulo.status != "CANCELADO",
                                 Titulo.adiantamento.is_(False), Titulo.emissao >= ini, Titulo.emissao <= fim)
                          .order_by(Titulo.emissao, Titulo.id))
        return [{"tipo": "TITULO", "id": i, "filial_id": f, "documento": f"Título {pf}{n}/{pc}", "parceiro_id": pid,
                 "parceiro": pn, "data": d, "valor": Decimal(v)} for i, f, pf, n, pc, pid, pn, d, v in rows]
    classe, efeito = ("VENDA", "SAIDA") if processo == "VENDAS" else ("COMPRA", "ENTRADA")
    ctx.exigir("MOV_VENDA" if processo == "VENDAS" else "MOV_COMPRA", "consultar")
    M, T = Movimento, TipoMovimento
    rows = db.execute(select(M.id, M.filial_id, M.numero, M.parceiro_id, Parceiro.nome, M.data_emissao, M.valor_total)
                      .join(T, M.tipo_id == T.id).outerjoin(Parceiro, M.parceiro_id == Parceiro.id)
                      .where(M.filial_id.in_(filiais), T.classe == classe, T.efeito_fiscal == efeito,
                             T.devolucao.is_(False), M.status == "CONCLUIDO", M.data_emissao >= ini,
                             M.data_emissao <= fim).order_by(M.data_emissao, M.id))
    return [{"tipo": "MOVIMENTO", "id": i, "filial_id": f, "documento": f"NF {n or i}", "parceiro_id": pid,
             "parceiro": pn, "data": d, "valor": Decimal(v)} for i, f, n, pid, pn, d, v in rows]


def executar_regra(db: Session, ctx: Contexto, regra: RegraAnomaliaBI) -> dict:
    """Roda a regra na janela e registra os documentos sinalizados (sem repetir os já sinalizados)."""
    fim = date.today()
    ini = fim - timedelta(days=regra.janela_dias - 1)
    docs = _documentos_processo(db, ctx, regra.processo, ini, fim)
    achados: list[tuple[dict, Decimal, str, str]] = []
    if regra.metodo == "ZSCORE":
        if len(docs) < 5:
            raise RegraNegocio(f"Poucos documentos na janela para a estatística: mínimo 5, encontrados {len(docs)}")
        valores = [float(d["valor"]) for d in docs]
        media, desvio = mean(valores), pstdev(valores)
        if desvio > 0:
            for d in docs:
                z = (float(d["valor"]) - media) / desvio
                if z >= float(regra.limite_sensibilidade):
                    achados.append((d, q(Decimal(str(z))), "VALOR_ATIPICO",
                                    f"Valor {z:.2f} desvios-padrão acima da média de {media:,.2f} "
                                    f"({len(docs)} documentos em {regra.janela_dias} dias)"))
    else:
        dias = int(regra.limite_sensibilidade)
        ultimos: dict[tuple, dict] = {}
        for d in docs:  # já em ordem de data
            chave = (d["parceiro_id"], d["valor"])
            anterior = ultimos.get(chave)
            if anterior and (d["data"] - anterior["data"]).days <= dias:
                achados.append((d, Decimal(100), "DUPLICIDADE",
                                f"Mesmo parceiro e valor de {anterior['documento']} de {anterior['data']:%d/%m/%Y}"))
            ultimos[chave] = d
    novos = 0
    for d, score, motivo, explicacao in achados:
        if db.scalar(select(AnomaliaBI.id).where(AnomaliaBI.regra_id == regra.id, AnomaliaBI.documento_tipo == d["tipo"],
                                                 AnomaliaBI.documento_id == d["id"])):
            continue
        db.add(AnomaliaBI(coligada_id=regra.coligada_id, regra_id=regra.id, filial_id=d["filial_id"],
                          documento_tipo=d["tipo"], documento_id=d["id"], documento=d["documento"][:120],
                          parceiro=d["parceiro"], data_documento=d["data"], valor=q(d["valor"]), score=score,
                          motivo=motivo, explicacao=explicacao[:300], detectado_em=datetime.now()))
        novos += 1
    regra.ultima_execucao = datetime.now()
    db.flush()
    if novos:
        _notificar(db, regra.responsavel_id, "ANOMALIA", f"{novos} anomalia(s): {regra.nome}"[:150],
                   f"A regra {regra.nome} sinalizou {novos} documento(s) para revisão.", "/bi/anomalias",
                   f"bi-anomalia:{regra.id}")
    return {"analisados": len(docs), "sinalizados": len(achados), "novos": novos}


def decidir_anomalia(db: Session, ctx: Contexto, a: AnomaliaBI, decisao: str, justificativa: str) -> AnomaliaBI:
    if a.estado == "ENCERRADO":
        raise RegraNegocio("Alerta já encerrado")
    if decisao not in ("PROCEDENTE", "IMPROCEDENTE"):
        raise RegraNegocio("Decisão inválida: PROCEDENTE ou IMPROCEDENTE")
    if len((justificativa or "").strip()) < 10:
        raise RegraNegocio("Justifique a decisão (mínimo de 10 caracteres)")
    a.estado, a.decisao, a.justificativa = "ENCERRADO", decisao, justificativa.strip()[:500]
    a.revisado_por, a.revisado_em = ctx.usuario.id, datetime.now()
    db.flush()
    return a


def link_documento(tipo: str, id_: int, documento: str) -> str:
    if tipo == "MOVIMENTO":
        return f"/movimentos/{id_}"
    return "/financeiro/pagar" if documento.startswith("Título") else "/financeiro/receber"


# ---- alertas gerenciais ------------------------------------------------------------------------------------

OPERADORES = {">": lambda a, b: a > b, ">=": lambda a, b: a >= b, "<": lambda a, b: a < b,
              "<=": lambda a, b: a <= b, "=": lambda a, b: a == b, "!=": lambda a, b: a != b}


def validar_alerta(db: Session, ctx: Contexto, dados: dict) -> None:
    validar_referencia(db, ctx, dados["indicador"])
    if dados["operador"] not in OPERADORES:
        raise RegraNegocio("Operador do gatilho inválido: > >= < <= = !=")
    if dados["janela_avaliacao"] not in mt.PERIODOS or dados["janela_avaliacao"] == "PERSONALIZADO":
        raise RegraNegocio("Janela de avaliação inválida")
    if dados["canal"] not in ("SISTEMA", "EMAIL"):
        raise RegraNegocio("Canal inválido: SISTEMA ou EMAIL")
    dados["destinatarios"] = validar_destinatarios(db, ctx.coligada.id, dados.get("destinatarios") or [])
    if dados.get("escalonar_apos_horas") and not dados.get("escalonar_para_id"):
        raise RegraNegocio("Escalonamento exige o usuário que recebe o aviso escalonado")
    if dados.get("escalonar_para_id"):
        validar_destinatarios(db, ctx.coligada.id, [dados["escalonar_para_id"]])
        if not dados.get("escalonar_apos_horas"):
            raise RegraNegocio("Informe em quantas horas sem reconhecimento o alerta escala")


def avaliar_alerta(db: Session, alerta: AlertaBI, ctx: Contexto | None = None) -> dict:
    """Avalia o gatilho; abre (ou atualiza) a notificação, avisa os destinatários e escala se ninguém reconhecer."""
    ctx = ctx or contexto_de(db, alerta.criado_por, alerta.coligada_id)
    ini, fim = mt.resolver_periodo(alerta.janela_avaliacao)
    valor, nome = valor_referencia(db, ctx, alerta.indicador, ini, fim)
    agora = datetime.now()
    alerta.ultima_avaliacao = agora
    if valor is None:
        raise RegraNegocio(f"Sem valor para {nome}: o responsável pelo alerta não tem permissão ou a fórmula não fecha")
    alerta.ultimo_valor = q(valor)
    aberta = db.scalar(select(NotificacaoAlertaBI).where(
        NotificacaoAlertaBI.alerta_id == alerta.id, NotificacaoAlertaBI.status.in_(("DISPARADO", "RECONHECIDO")))
        .order_by(NotificacaoAlertaBI.id.desc()))
    disparou = OPERADORES[alerta.operador](q(valor), alerta.valor_limite)
    if not disparou:
        if aberta:
            aberta.status = "RESOLVIDO"
            from app.modules.workflow import caixa  # claude-2 — V10: alerta normalizado encerra a tarefa
            caixa.encerrar_por_origem(db, "bi_alerta", aberta.id, caixa.CONCLUIDA, "Indicador normalizado")
            caixa.resolver_avisos(db, chave=f"bi-alerta:{aberta.id}")
        db.flush()
        return {"disparou": False, "valor": float(q(valor)), "notificacao_id": None}
    if aberta is None:
        alerta.disparos += 1
        aberta = NotificacaoAlertaBI(alerta_id=alerta.id, data=agora, indicador=alerta.indicador,
                                     valor_observado=q(valor), valor_limite=alerta.valor_limite)
        db.add(aberta)
        db.flush()
        titulo = f"Alerta: {alerta.evento}"[:150]
        msg = (f"{nome} = {q(valor):,.2f} ({alerta.operador} {alerta.valor_limite:,.2f}) na janela "
               f"{ini:%d/%m/%Y} a {fim:%d/%m/%Y}.")
        aberta.destinatarios = sum(_notificar(db, uid, "ALERTA", titulo, msg, "/bi/alertas", f"bi-alerta:{aberta.id}")
                                   for uid in json.loads(alerta.destinatarios))
        from app.modules.integracoes import fluxos
        fluxos.f18_kpi(db, alerta, aberta)
        _abrir_tarefa_do_alerta(db, alerta, aberta, nome)  # claude-2 — V10 (AUT-072, V10-BI-03)
    else:
        aberta.valor_observado = q(valor)
    if (aberta.status == "DISPARADO" and not aberta.escalonado and alerta.escalonar_para_id and
            alerta.escalonar_apos_horas and agora - aberta.data >= timedelta(hours=alerta.escalonar_apos_horas)):
        aberta.escalonado = True
        _notificar(db, alerta.escalonar_para_id, "ALERTA", f"Escalonado: {alerta.evento}"[:150],
                   f"{nome} = {q(valor):,.2f} sem reconhecimento há {alerta.escalonar_apos_horas} h.", "/bi/alertas",
                   f"bi-alerta-esc:{aberta.id}")
    db.flush()
    return {"disparou": True, "valor": float(q(valor)), "notificacao_id": aberta.id}


def reconhecer(db: Session, ctx: Contexto, n: NotificacaoAlertaBI) -> NotificacaoAlertaBI:
    if n.status != "DISPARADO":
        raise RegraNegocio("Só se reconhece uma notificação disparada")
    n.status, n.reconhecido_por, n.reconhecido_em = "RECONHECIDO", ctx.usuario.id, datetime.now()
    db.flush()
    return n


def avaliar_alertas_ativos(db: Session, intervalo_minutos: int = 15) -> dict:
    limite = datetime.now() - timedelta(minutes=intervalo_minutos)
    r = {"avaliados": 0, "disparados": 0, "erros": 0}
    for alerta in db.scalars(select(AlertaBI).where(AlertaBI.ativo).order_by(AlertaBI.id)):
        if alerta.ultima_avaliacao and alerta.ultima_avaliacao > limite:
            continue
        try:
            with db.begin_nested():
                res = avaliar_alerta(db, alerta)
            r["avaliados"] += 1
            r["disparados"] += res["disparou"]
        except (RegraNegocio, HTTPException):
            r["erros"] += 1
            alerta.ultima_avaliacao = datetime.now()
    return r


# ---- relatórios agendados ----------------------------------------------------------------------------------

FUSOS = {"America/Sao_Paulo": -3, "America/Bahia": -3, "America/Fortaleza": -3, "America/Recife": -3,
         "America/Belem": -3, "America/Manaus": -4, "America/Cuiaba": -4, "America/Porto_Velho": -4,
         "America/Boa_Vista": -4, "America/Rio_Branco": -5, "America/Noronha": -2, "UTC": 0}


def proxima_no_fuso(cron: str, fuso: str, depois_de: datetime | None = None) -> datetime:
    """Próxima execução do cron no relógio do fuso, devolvida no relógio local do servidor (naive)."""
    if fuso not in FUSOS:
        raise RegraNegocio(f"Fuso horário inválido: {fuso}")
    deslocamento = timedelta(hours=FUSOS[fuso])
    base_utc = (depois_de.astimezone(timezone.utc) if depois_de else datetime.now(timezone.utc))
    local_fuso = (base_utc + deslocamento).replace(tzinfo=None)
    prox = expressoes.proxima_execucao(cron, local_fuso)
    return (prox - deslocamento).replace(tzinfo=timezone.utc).astimezone().replace(tzinfo=None)


def validar_agendamento(db: Session, ctx: Contexto, dados: dict) -> None:
    r = bi.relatorio_visivel(db, ctx, dados["relatorio_id"])
    if not r.exportacao_autorizada:
        raise RegraNegocio("O relatório não autoriza exportação: não pode ser agendado")
    if dados["formato"] not in ("xlsx", "pdf", "csv"):
        raise RegraNegocio("Formato inválido: xlsx, pdf ou csv")
    if not 1 <= int(dados["validade_link_dias"]) <= 90:
        raise RegraNegocio("Validade do link entre 1 e 90 dias")
    dados["cron"] = expressoes.montar_cron(dados["periodicidade"], dados.get("horario") or "", dados.get("dia_semana"),
                                           dados.get("dia_mes"), dados.get("cron"))
    if dados.get("fuso", "America/Sao_Paulo") not in FUSOS:
        raise RegraNegocio(f"Fuso horário inválido: {dados.get('fuso')}")
    dados["destinatarios"] = validar_destinatarios(db, ctx.coligada.id, dados.get("destinatarios") or [],
                                                   "BI_AGENDADOS")


def executar_agendamento(db: Session, ag: AgendamentoBI | None, relatorio: RelatorioBI, formato: str,
                         origem: str, usuario_id: int, validade_dias: int = 7) -> ExecucaoRelatorioBI:
    """Gera o arquivo do relatório com o contexto de quem agendou, guarda a execução e avisa os destinatários."""
    from app.modules.consultas import exportacao
    agora = datetime.now()
    ex = ExecucaoRelatorioBI(coligada_id=relatorio.coligada_id, agendamento_id=ag.id if ag else None,
                             relatorio_id=relatorio.id, data=agora, origem=origem, formato=formato,
                             executado_por=usuario_id)
    destinatarios = json.loads(ag.destinatarios) if ag else [usuario_id]
    try:
        ctx = contexto_de(db, ag.criado_por if ag else usuario_id, relatorio.coligada_id)
        if not relatorio.exportacao_autorizada:
            raise RegraNegocio("O relatório não autoriza exportação")
        dados = bi.executar_relatorio(db, ctx, relatorio)
        conteudo, nome, tipo = exportacao.exportar(dados["titulo"], dados["subtitulo"], dados["colunas"],
                                                   dados["linhas"], formato, ctx.usuario.nome, dados["totais"])
        ex.status, ex.linhas, ex.conteudo, ex.nome_arquivo, ex.tipo_conteudo = "SUCESSO", len(dados["linhas"]), \
            conteudo, nome[:120], tipo
        ex.token, ex.expira_em = secrets.token_urlsafe(32), agora + timedelta(days=validade_dias)
        ex.mensagem = f"{len(dados['linhas'])} linha(s){' (truncado)' if dados.get('truncado') else ''}"
    except (RegraNegocio, HTTPException) as exc:
        ex.status, ex.mensagem = "ERRO", str(getattr(exc, "detail", exc))[:500]
        destinatarios = [ag.criado_por] if ag else [usuario_id]
    db.add(ex)
    db.flush()
    titulo = (f"Relatório disponível: {relatorio.nome}" if ex.status == "SUCESSO"
              else f"Falha no relatório agendado: {relatorio.nome}")[:150]
    ex.notificados = sum(_notificar(db, uid, "RELATORIO", titulo, ex.mensagem or "", f"/bi/agendados?execucao={ex.id}",
                                    f"bi-exec:{ex.id}") for uid in destinatarios)
    if ag:
        ag.ultima_execucao = agora
        ag.proxima_execucao = proxima_no_fuso(ag.cron, ag.fuso, agora)
    db.flush()
    return ex


def executar_pendentes(db: Session) -> dict:
    agora = datetime.now()
    r = {"executados": 0, "erros": 0}
    for ag in db.scalars(select(AgendamentoBI).where(AgendamentoBI.ativo, AgendamentoBI.proxima_execucao <= agora)
                         .order_by(AgendamentoBI.proxima_execucao)):
        rel = db.get(RelatorioBI, ag.relatorio_id)
        ex = executar_agendamento(db, ag, rel, ag.formato, "AGENDA", ag.criado_por, ag.validade_link_dias)
        r["executados" if ex.status == "SUCESSO" else "erros"] += 1
    return r


def arquivo_execucao(db: Session, ctx: Contexto, ex: ExecucaoRelatorioBI, token: str) -> ExecucaoRelatorioBI:
    """URL protegida: exige login, permissão, o token da execução, link dentro da validade e ser destinatário."""
    if ex.status != "SUCESSO" or not ex.conteudo:
        raise RegraNegocio("Execução sem arquivo (falhou)")
    if not ex.token or not secrets.compare_digest(ex.token, token or ""):
        raise HTTPException(403, "Link inválido")
    if ex.expira_em and ex.expira_em < datetime.now():
        raise RegraNegocio(f"Link expirado em {ex.expira_em:%d/%m/%Y %H:%M}")
    ag = db.get(AgendamentoBI, ex.agendamento_id) if ex.agendamento_id else None
    autorizados = set(json.loads(ag.destinatarios)) | {ag.criado_por} if ag else {ex.executado_por}
    if not ctx.usuario.admin and ctx.usuario.id not in autorizados:
        raise HTTPException(403, "Você não é destinatário deste relatório")
    return ex


# ---- auditoria de dados ------------------------------------------------------------------------------------

def _inc(tipo, id_, documento, campo, encontrado, esperado, diferenca=ZERO, link=None) -> dict:
    return {"documento_tipo": tipo, "documento_id": id_, "documento": str(documento)[:150], "campo": campo,
            "encontrado": str(encontrado)[:150], "esperado": str(esperado)[:150], "diferenca": q(diferenca),
            "link": link}


def _titulos(db, ctx, ini, fim):
    from app.modules.financeiro.models import Titulo
    stmt = select(Titulo).where(Titulo.filial_id.in_(ctx.filiais_ids or [0]),
                                Titulo.status.not_in(("CANCELADO", "ACORDO")))
    if ini:
        stmt = stmt.where(Titulo.emissao >= ini)
    if fim:
        stmt = stmt.where(Titulo.emissao <= fim)
    return list(db.scalars(stmt.order_by(Titulo.id)))


def _link_titulo(t) -> str:
    return "/financeiro/receber" if t.tipo == "RECEBER" else "/financeiro/pagar"


def _regra_saldo_titulo(db, ctx, ini, fim):
    from app.modules.financeiro.models import Baixa
    titulos = _titulos(db, ctx, ini, fim)
    pagos = dict(db.execute(select(Baixa.titulo_id, func.sum(Baixa.valor)).where(
        Baixa.titulo_id.in_([t.id for t in titulos] or [0]), Baixa.estornada.is_(False)).group_by(Baixa.titulo_id)).all())
    achados = []
    for t in titulos:
        esperado = q(t.valor - Decimal(pagos.get(t.id) or 0))
        if q(t.saldo) != esperado:
            achados.append(_inc("TITULO", t.id, f"Título {t.prefixo}{t.numero}/{t.parcela}", "saldo", q(t.saldo),
                                esperado, t.saldo - esperado, _link_titulo(t)))
    return len(titulos), achados


def _regra_status_titulo(db, ctx, ini, fim):
    titulos = _titulos(db, ctx, ini, fim)
    achados = []
    for t in titulos:
        esperado = "BAIXADO" if t.saldo == 0 else ("ABERTO" if t.saldo == t.valor else "PARCIAL")
        if t.status in ("ABERTO", "PARCIAL", "BAIXADO") and t.status != esperado:
            achados.append(_inc("TITULO", t.id, f"Título {t.prefixo}{t.numero}/{t.parcela}", "status", t.status,
                                f"{esperado} (saldo {q(t.saldo)})", ZERO, _link_titulo(t)))
    return len(titulos), achados


def _regra_vencimento(db, ctx, ini, fim):
    titulos = _titulos(db, ctx, ini, fim)
    return len(titulos), [_inc("TITULO", t.id, f"Título {t.prefixo}{t.numero}/{t.parcela}", "vencimento",
                               f"{t.vencimento:%d/%m/%Y}", f">= emissão {t.emissao:%d/%m/%Y}", ZERO, _link_titulo(t))
                          for t in titulos if t.vencimento < t.emissao]


def _movimentos(db, ctx, ini, fim, concluidos=False):
    from app.modules.movimentos.models import Movimento
    stmt = select(Movimento).where(Movimento.filial_id.in_(ctx.filiais_ids or [0]), Movimento.status != "CANCELADO")
    if concluidos:
        stmt = stmt.where(Movimento.status == "CONCLUIDO")
    if ini:
        stmt = stmt.where(Movimento.data_emissao >= ini)
    if fim:
        stmt = stmt.where(Movimento.data_emissao <= fim)
    return list(db.scalars(stmt.order_by(Movimento.id)))


def _regra_total_movimento(db, ctx, ini, fim):
    movs = _movimentos(db, ctx, ini, fim)
    achados = []
    for m in movs:
        esperado = q(sum((i.valor_bruto for i in m.itens), ZERO))
        if q(m.valor_produtos) != esperado:
            achados.append(_inc("MOVIMENTO", m.id, f"{m.tipo.descricao} {m.numero or m.id}", "valor_produtos",
                                q(m.valor_produtos), esperado, m.valor_produtos - esperado, f"/movimentos/{m.id}"))
    return len(movs), achados


def _regra_nota_sem_titulo(db, ctx, ini, fim):
    from app.modules.financeiro.models import Titulo
    movs = [m for m in _movimentos(db, ctx, ini, fim, True)
            if m.tipo.efeito_financeiro != "NENHUM" and not m.tipo.devolucao and m.valor_total > 0]
    com_titulo = set(db.scalars(select(Titulo.origem_id).where(Titulo.origem == "MOVIMENTO",
                                                               Titulo.origem_id.in_([m.id for m in movs] or [0]))))
    return len(movs), [_inc("MOVIMENTO", m.id, f"{m.tipo.descricao} {m.numero or m.id}", "títulos", "nenhum",
                            f"títulos de {q(m.valor_total)}", m.valor_total, f"/movimentos/{m.id}")
                       for m in movs if m.id not in com_titulo]


def _regra_titulo_orfao(db, ctx, ini, fim):
    from app.modules.movimentos.models import Movimento
    titulos = [t for t in _titulos(db, ctx, ini, fim) if t.origem == "MOVIMENTO" and t.status in ("ABERTO", "PARCIAL")]
    achados = []
    for t in titulos:
        mov = db.get(Movimento, t.origem_id) if t.origem_id else None
        if mov is None or mov.status == "CANCELADO":
            achados.append(_inc("TITULO", t.id, f"Título {t.prefixo}{t.numero}/{t.parcela}", "origem",
                                "movimento cancelado" if mov else "movimento inexistente", "movimento válido",
                                t.saldo, _link_titulo(t)))
    return len(titulos), achados


def _regra_partidas(db, ctx, ini, fim):
    from sqlalchemy import case, or_

    from app.modules.contabil.models import Lancamento, Partida
    stmt = (select(Lancamento.id, Lancamento.numero, Lancamento.data,
                   func.sum(case((Partida.tipo == "D", Partida.valor), else_=0)),
                   func.sum(case((Partida.tipo == "C", Partida.valor), else_=0)))
            .join(Partida, Partida.lancamento_id == Lancamento.id)
            .where(Lancamento.coligada_id == ctx.coligada.id,
                   or_(Lancamento.filial_id.is_(None), Lancamento.filial_id.in_(ctx.filiais_ids or [0])))
            .group_by(Lancamento.id, Lancamento.numero, Lancamento.data))
    if ini:
        stmt = stmt.where(Lancamento.data >= ini)
    if fim:
        stmt = stmt.where(Lancamento.data <= fim)
    linhas = db.execute(stmt).all()
    return len(linhas), [_inc("LANCAMENTO", i, f"Lançamento {n} de {d:%d/%m/%Y}", "créditos", q(c), q(dbt),
                              Decimal(dbt) - Decimal(c), "/contabil/lancamentos")
                         for i, n, d, dbt, c in linhas if q(Decimal(dbt)) != q(Decimal(c))]


def _regra_estoque_negativo(db, ctx, ini, fim):
    from app.modules.estoque.models import LocalEstoque, SaldoEstoque
    saldos = list(db.scalars(select(SaldoEstoque).join(LocalEstoque, SaldoEstoque.local_id == LocalEstoque.id)
                             .where(LocalEstoque.filial_id.in_(ctx.filiais_ids or [0]))))
    return len(saldos), [_inc("SALDO", s.id, f"{s.produto.codigo} {s.produto.descricao} em {s.local.descricao}",
                              "quantidade", q(s.quantidade, 4), ">= 0", s.quantidade * s.custo_medio, "/estoque/saldos")
                         for s in saldos if s.quantidade < 0]


def _regra_documento_parceiro(db, ctx, ini, fim):
    from sqlalchemy import or_

    from app.modules.cadastros.models import Parceiro
    parceiros = list(db.scalars(select(Parceiro).where(or_(Parceiro.coligada_id.is_(None),
                                                           Parceiro.coligada_id == ctx.coligada.id))))
    achados = []
    for p in parceiros:
        doc = p.cpf_cnpj or ""
        valido = cpf_valido(doc) if p.tipo_pessoa == "F" else cnpj_valido(doc)
        if not valido and not doc.startswith("EX"):
            achados.append(_inc("PARCEIRO", p.id, p.nome, "cpf_cnpj", doc,
                                "CPF válido" if p.tipo_pessoa == "F" else "CNPJ válido", ZERO, "/cadastros/parceiros"))
    return len(parceiros), achados


REGRAS_AUDITORIA = {
    "TITULOS": {"SALDO_TITULO": ("Saldo = valor − baixas não estornadas", _regra_saldo_titulo),
                "STATUS_TITULO": ("Situação coerente com o saldo", _regra_status_titulo),
                "VENCIMENTO_EMISSAO": ("Vencimento não anterior à emissão", _regra_vencimento),
                "TITULO_ORFAO": ("Título em aberto de movimento cancelado ou inexistente", _regra_titulo_orfao)},
    "MOVIMENTOS": {"TOTAL_PRODUTOS": ("Total de produtos = soma dos itens", _regra_total_movimento),
                   "NOTA_SEM_TITULO": ("Nota concluída com efeito financeiro tem títulos", _regra_nota_sem_titulo)},
    "CONTABIL": {"PARTIDAS_DOBRADAS": ("Débitos = créditos em cada lançamento", _regra_partidas)},
    "ESTOQUE": {"SALDO_NEGATIVO": ("Saldo de estoque não negativo", _regra_estoque_negativo)},
    "PARCEIROS": {"DOCUMENTO_INVALIDO": ("CPF/CNPJ com dígitos verificadores válidos", _regra_documento_parceiro)},
}
RECURSO_ENTIDADE = {"TITULOS": "FIN_TITULOS", "MOVIMENTOS": "MOV_VENDA", "CONTABIL": "CTB_RELATORIOS",
                    "ESTOQUE": "EST_CONSULTAS", "PARCEIROS": "CAD_PARCEIROS"}
SEVERIDADES = ("BAIXA", "MEDIA", "ALTA", "CRITICA")


def executar_auditoria(db: Session, ctx: Contexto, entidade: str, regra: str, ini: date | None, fim: date | None,
                       severidade: str) -> AuditoriaDadosBI:
    if entidade not in REGRAS_AUDITORIA:
        raise RegraNegocio(f"Entidade inválida: use {', '.join(REGRAS_AUDITORIA)}")
    if regra not in REGRAS_AUDITORIA[entidade]:
        raise RegraNegocio(f"A regra {regra} não se aplica a {entidade}: use {', '.join(REGRAS_AUDITORIA[entidade])}")
    if severidade not in SEVERIDADES:
        raise RegraNegocio("Severidade inválida")
    if ini and fim and fim < ini:
        raise RegraNegocio("Data final anterior à inicial")
    ctx.exigir(RECURSO_ENTIDADE[entidade], "consultar")
    lido_em = datetime.now()
    analisados, achados = REGRAS_AUDITORIA[entidade][regra][1](db, ctx, ini, fim)
    a = AuditoriaDadosBI(coligada_id=ctx.coligada.id, entidade=entidade, regra=regra, data_de=ini, data_ate=fim,
                         severidade=severidade, origem_dataset=lido_em, registros_analisados=analisados,
                         registros_invalidos=len(achados),
                         divergencia_monetaria=q(sum((abs(x["diferenca"]) for x in achados), ZERO)),
                         estado="ABERTA" if achados else "SEM_ACHADO", executado_por=ctx.usuario.id)
    for x in achados[:5000]:
        a.inconsistencias.append(InconsistenciaBI(**x))
    db.add(a)
    db.flush()
    return a


def tratar_inconsistencia(db: Session, ctx: Contexto, i: InconsistenciaBI, observacao: str) -> InconsistenciaBI:
    if i.tratada:
        raise RegraNegocio("Inconsistência já tratada")
    if len((observacao or "").strip()) < 5:
        raise RegraNegocio("Descreva o tratamento (mínimo de 5 caracteres)")
    i.tratada, i.observacao, i.tratada_por = True, observacao.strip()[:300], ctx.usuario.id
    db.flush()
    a = db.get(AuditoriaDadosBI, i.auditoria_id)
    if all(x.tratada for x in a.inconsistencias):
        a.estado = "TRATADA"
    db.flush()
    return i


# claude-2 — V10 pacote E: o alerta vira tarefa com dono e prazo (uma só por disparo) e pode ser falso positivo
PRAZO_TAREFA_ALERTA_DIAS = 2


def _abrir_tarefa_do_alerta(db: Session, alerta: AlertaBI, aberta: NotificacaoAlertaBI, nome: str) -> None:
    from app.modules.workflow import caixa
    donos = json.loads(alerta.destinatarios) or [alerta.criado_por]
    caixa.abrir_pendencia(
        db, alerta.coligada_id, "ALERTA_BI", f"Tratar alerta: {alerta.evento}"[:150], donos[0],
        datetime.now() + timedelta(days=PRAZO_TAREFA_ALERTA_DIAS), f"/bi/indicadores/{alerta.indicador}/rastreio",
        "bi_alerta", aberta.id, f"{nome} fora do limite ({alerta.operador} {alerta.valor_limite:,.2f}).")


def marcar_falso_positivo(db: Session, ctx: Contexto, n: NotificacaoAlertaBI, motivo: str) -> NotificacaoAlertaBI:
    from app.modules.workflow import caixa
    if n.status == "RESOLVIDO":
        raise RegraNegocio("Notificação já encerrada")
    if not (motivo or "").strip():
        raise RegraNegocio("Informe o motivo do falso positivo")
    n.status, n.falso_positivo, n.motivo_falso_positivo = "RESOLVIDO", True, motivo.strip()[:255]
    caixa.encerrar_por_origem(db, "bi_alerta", n.id, caixa.FALSO_POSITIVO, motivo, ctx.usuario.id)
    caixa.resolver_avisos(db, chave=f"bi-alerta:{n.id}")
    db.flush()
    return n


def alertas_para_revisao_de_limiar(db: Session, coligada_id: int, minimo: int = 3) -> list[dict]:
    """Alertas com `minimo` ou mais falsos positivos: candidatos a ajustar o limiar."""
    from sqlalchemy import func
    linhas = db.execute(select(AlertaBI, func.count(NotificacaoAlertaBI.id)).join(
        NotificacaoAlertaBI, NotificacaoAlertaBI.alerta_id == AlertaBI.id).where(
        AlertaBI.coligada_id == coligada_id, NotificacaoAlertaBI.falso_positivo.is_(True)).group_by(AlertaBI.id))
    return [{"alerta_id": a.id, "evento": a.evento, "limite": float(a.valor_limite), "falsos_positivos": n}
            for a, n in linhas if n >= minimo]
