"""Domínios 31 (Marketing e eventos) e 32 (Operação de showroom): entidades, regras e efeitos."""
import re
from datetime import date, datetime, timedelta

from sqlalchemy import select

from app.common import RegraNegocio
from app.modules.expansao.motor import (
    AnexoExpansao, Campo, Entidade, Grade, RegistroExpansao, Transicao, itens, registrar, registros,
)

MK, SR = "EXP_MARKETING", "EXP_SHOWROOM"
CANAIS = ("EMAIL", "WHATSAPP", "SMS", "REDES_SOCIAIS", "MIDIA", "EVENTO", "SITE")
BASES = ("CONSENTIMENTO", "LEGITIMO_INTERESSE", "EXECUCAO_CONTRATO")


def exigir(cond, msg: str) -> None:
    if not cond:
        raise RegraNegocio(msg)


def _c3():
    from app.modules.expansao import c3  # claude-2 — V10 pacote C3 (import tardio: c3 usa o motor e as definições)
    return c3


def ref(db, rid) -> RegistroExpansao | None:
    return db.get(RegistroExpansao, rid) if rid else None


def _d(v) -> date | None:
    return date.fromisoformat(v[:10]) if v else None


def _dt(v) -> datetime | None:
    return datetime.fromisoformat(v) if v else None


def periodo_valido(dados, ini="inicio", fim="fim", rot="Período"):
    if dados.get(ini) and dados.get(fim):
        exigir(dados[fim] >= dados[ini], f"{rot}: o fim deve ser depois do início")


def tem_anexo(db, r) -> bool:
    return bool(db.scalar(select(AnexoExpansao.id).where(AnexoExpansao.registro_id == r.id)))


# ==== 31 — Marketing e eventos ===================================================================

def _val_material(db, ctx, r, d, novo):
    exigir((d.get("marca") or "").strip(), "Informe a marca do material")


registrar(Entidade(
    tipo="material_marca", dominio=MK, nome="Material e identidade de marca", prefixo="MAT",
    descricao="Peças e artes por marca, com revisão e aprovação antes de qualquer publicação.",
    regra_texto="Uma marca não usa arte de outra; só material aprovado entra em campanha ou pauta.",
    campos=[Campo("titulo", "Título", obrigatorio=True, minimo=3), Campo("marca", "Marca", obrigatorio=True),
            Campo("tipo_peca", "Tipo de peça", "opcao", True, ("ARTE", "VIDEO", "TEXTO", "CATALOGO", "APRESENTACAO")),
            Campo("versao_peca", "Versão", "inteiro", minimo=1), Campo("observacoes", "Observações", "textarea")],
    estados=("RASCUNHO", "EM_REVISAO", "APROVADO", "PUBLICADO", "OBSOLETO"), inicial="RASCUNHO", finais=("OBSOLETO",),
    editavel_em=("RASCUNHO",), validar=_val_material,
    transicoes=[
        Transicao("revisar", "Enviar para revisão", ("RASCUNHO",), "EM_REVISAO",
                  guarda=lambda db, ctx, r, e: exigir(tem_anexo(db, r), "Anexe o arquivo da peça antes da revisão")),
        Transicao("devolver", "Devolver", ("EM_REVISAO",), "RASCUNHO", "aprovar", exige_motivo=True),
        Transicao("aprovar", "Aprovar", ("EM_REVISAO",), "APROVADO", "aprovar",
                  guarda=lambda db, ctx, r, e: exigir(ctx.usuario.id != r.criado_por_id, "Quem criou a peça não a aprova")),
        Transicao("publicar", "Publicar", ("APROVADO",), "PUBLICADO", "executar"),
        Transicao("obsoletar", "Tornar obsoleto", ("APROVADO", "PUBLICADO"), "OBSOLETO", "aprovar", exige_motivo=True, perigo=True),
    ]))


def _material_ok(db, mid, marca: str | None, rot: str):
    m = ref(db, mid)
    exigir(m is not None and m.tipo == "material_marca", f"{rot}: material inválido")
    exigir(m.estado in ("APROVADO", "PUBLICADO"), f"{rot}: material '{m.titulo}' não está aprovado")
    if marca:
        exigir((m.dados.get("marca") or "").strip().lower() == marca.strip().lower(),
               f"{rot}: a arte é da marca {m.dados.get('marca')}; uma marca não usa arte de outra")


def _val_segmento(db, ctx, r, d, novo):
    exigir(d.get("canais_permitidos"), "Informe os canais permitidos do segmento")


registrar(Entidade(
    tipo="segmento", dominio=MK, nome="Segmento e jornada", prefixo="SEG",
    descricao="Público por critérios, com base legal e consentimento; simular antes de ativar.",
    regra_texto="Consentimento e preferências respeitados: só ativa com base legal e contagem de quem consentiu.",
    campos=[Campo("titulo", "Nome do segmento", obrigatorio=True, minimo=3), Campo("criterios", "Critérios", "textarea", True, minimo=10),
            Campo("base_legal", "Base legal", "opcao", True, BASES), Campo("canais_permitidos", "Canais permitidos", "lista", True),
            Campo("jornada", "Jornada (etapas)", "textarea")],
    estados=("RASCUNHO", "SIMULADO", "ATIVO", "PAUSADO", "ENCERRADO"), inicial="RASCUNHO", finais=("ENCERRADO",),
    editavel_em=("RASCUNHO", "SIMULADO", "PAUSADO"), validar=_val_segmento,
    transicoes=[
        Transicao("simular", "Simular público", ("RASCUNHO", "SIMULADO", "PAUSADO"), "SIMULADO",
                  campos=[Campo("tamanho_estimado", "Tamanho estimado", "inteiro", True, minimo=0),
                          Campo("com_consentimento", "Com consentimento/base válida", "inteiro", True, minimo=0)],
                  guarda=lambda db, ctx, r, e: exigir(e["com_consentimento"] <= e["tamanho_estimado"],
                                                      "Com consentimento não pode passar do tamanho estimado")),
        Transicao("ativar", "Ativar", ("SIMULADO", "PAUSADO"), "ATIVO", "aprovar",
                  guarda=lambda db, ctx, r, e: exigir((r.dados.get("com_consentimento") or 0) > 0,
                                                      "Nenhum contato com consentimento/base válida: não ativa")),
        Transicao("pausar", "Pausar", ("ATIVO",), "PAUSADO", exige_motivo=True),
        Transicao("encerrar", "Encerrar", ("RASCUNHO", "SIMULADO", "ATIVO", "PAUSADO"), "ENCERRADO", exige_motivo=True, perigo=True),
    ]))


def _val_campanha(db, ctx, r, d, novo):
    periodo_valido(d, rot="Campanha")
    seg = ref(db, d.get("segmento_id"))
    exigir(seg is not None and seg.tipo == "segmento", "Segmento inválido")


def _g_revisar_campanha(db, ctx, r, e):
    canais = itens(r, "canais")
    exigir(canais, "Inclua ao menos um canal com a peça")
    for c in canais:
        _material_ok(db, c.get("material_id"), r.dados.get("marca"), f"Canal {c.get('canal')}")


def _g_publicar_campanha(db, ctx, r, e):
    _g_revisar_campanha(db, ctx, r, e)
    seg = ref(db, r.dados.get("segmento_id"))
    exigir(seg.estado == "ATIVO", f"O segmento '{seg.titulo}' não está ativo")
    for c in itens(r, "canais"):
        exigir(c.get("canal") in seg.dados.get("canais_permitidos", []) or not seg.dados.get("canais_permitidos"),
               f"O canal {c.get('canal')} não é permitido no segmento")


def _ef_executar_campanha(db, ctx, r, e):
    leads = itens(r, "leads")
    elegiveis = [l for l in leads if l.get("consentimento") and l.get("base_legal")]
    r.dados = {**r.dados, "disparo_elegiveis": len(elegiveis), "disparo_excluidos_sem_consentimento": len(leads) - len(elegiveis)}


def _g_medir(db, ctx, r, e):
    res = itens(r, "resultados")
    exigir(res, "Registre os resultados (indicador, fórmula, numerador, denominador e janela)")
    for x in res:
        exigir((x.get("denominador") or 0) > 0, f"Indicador {x.get('indicador')}: denominador zero — não se calcula")
        exigir(x.get("janela_dias"), f"Indicador {x.get('indicador')}: informe a janela de atribuição")


def _g_encaminhar(db, ctx, r, e):
    q = [l for l in itens(r, "leads") if l.get("status") == "QUALIFICADO"]
    exigir(q, "Nenhum lead qualificado")
    sem = [l.get("nome") for l in q if not l.get("consentimento")]
    exigir(not sem, f"Leads sem consentimento não vão ao CRM: {', '.join(map(str, sem))}")


def _val_item_campanha(db, ctx, r, grade, it):
    if grade == "canais" and it.dados.get("material_id"):
        _material_ok(db, it.dados["material_id"], r.dados.get("marca"), f"Canal {it.dados.get('canal')}")
    if grade == "resultados" and it.dados.get("denominador") not in (None, 0):
        it.dados = {**it.dados, "valor": round(float(it.dados.get("numerador") or 0) / float(it.dados["denominador"]), 4)}


registrar(Entidade(
    tipo="campanha", dominio=MK, nome="Campanha multimarcas", prefixo="CMP",
    descricao="Planejar → revisar → publicar → executar → medir → encerrar, com canais, peças aprovadas, leads e resultados.",
    regra_texto="Contatos sem consentimento ou base legal adequada não entram em disparos; medir exige denominador e janela.",
    campos=[Campo("codigo", "Código", obrigatorio=True), Campo("titulo", "Título", obrigatorio=True, minimo=3),
            Campo("objetivo", "Objetivo", "textarea", True, minimo=10), Campo("marca", "Marca (vazio = multimarca)"),
            Campo("segmento_id", "Segmento", "registro", True, ref_tipo="segmento"),
            Campo("inicio", "Início", "data", True), Campo("fim", "Fim", "data", True),
            Campo("orcamento_referencia", "Orçamento de referência (R$)", "decimal", minimo=0)],
    estados=("PLANEJAMENTO", "EM_REVISAO", "PUBLICADA", "EM_EXECUCAO", "MEDICAO", "ENCERRADA", "CANCELADA"),
    inicial="PLANEJAMENTO", finais=("ENCERRADA", "CANCELADA"), editavel_em=("PLANEJAMENTO",), validar=_val_campanha,
    validar_item=_val_item_campanha,
    grades=[Grade("canais", "Canais e peças", [Campo("canal", "Canal", "opcao", True, CANAIS),
                                                Campo("material_id", "Peça aprovada", "registro", True, ref_tipo="material_marca"),
                                                Campo("versao", "Versão", "inteiro")], editavel_em=("PLANEJAMENTO", "EM_REVISAO")),
            Grade("leads", "Leads", [Campo("nome", "Nome", obrigatorio=True), Campo("contato", "Contato"),
                                     Campo("origem", "Origem", "opcao", True, ("FORMULARIO", "EVENTO", "SHOWROOM", "INDICACAO", "REDES")),
                                     Campo("consentimento", "Consentimento", "bool"), Campo("base_legal", "Base legal", "opcao", opcoes=BASES),
                                     Campo("status", "Situação", "opcao", True, ("NOVO", "QUALIFICADO", "DESCARTADO", "ENCAMINHADO"))]),
            Grade("resultados", "Resultados", [Campo("indicador", "Indicador", obrigatorio=True), Campo("formula", "Fórmula", obrigatorio=True),
                                               Campo("numerador", "Numerador", "decimal", True), Campo("denominador", "Denominador", "decimal", True),
                                               Campo("janela_dias", "Janela de atribuição (dias)", "inteiro", True, minimo=1)],
                  editavel_em=("EM_EXECUCAO", "MEDICAO"))],
    transicoes=[
        Transicao("revisar", "Enviar para revisão", ("PLANEJAMENTO",), "EM_REVISAO", guarda=_g_revisar_campanha),
        Transicao("devolver", "Devolver ao planejamento", ("EM_REVISAO",), "PLANEJAMENTO", "aprovar", exige_motivo=True),
        Transicao("publicar", "Publicar", ("EM_REVISAO",), "PUBLICADA", "aprovar", guarda=_g_publicar_campanha,
                  evento="campaign_published"),
        Transicao("executar", "Executar (disparo)", ("PUBLICADA",), "EM_EXECUCAO", "executar", efeito=_ef_executar_campanha),
        Transicao("encaminhar_leads", "Encaminhar leads qualificados ao CRM", ("EM_EXECUCAO", "MEDICAO"), "MEDICAO", "executar",
                  guarda=_g_encaminhar, evento="qualified_lead_created"),
        Transicao("medir", "Medir resultados", ("EM_EXECUCAO", "MEDICAO"), "MEDICAO", "executar", guarda=_g_medir),
        Transicao("encerrar", "Encerrar", ("MEDICAO",), "ENCERRADA", "aprovar", guarda=_g_medir),
        Transicao("cancelar", "Cancelar", ("PLANEJAMENTO", "EM_REVISAO", "PUBLICADA"), "CANCELADA", "aprovar", exige_motivo=True, perigo=True),
    ]))


def _g_programar_pauta(db, ctx, r, e):
    _material_ok(db, r.dados.get("material_id"), r.dados.get("marca"), "Pauta")
    exigir(r.dados.get("data_publicacao") and r.dados["data_publicacao"] >= date.today().isoformat(), "Data de publicação deve ser hoje ou depois")


registrar(Entidade(
    tipo="pauta_editorial", dominio=MK, nome="Calendário editorial", prefixo="PAU",
    descricao="Pautas por canal e marca, revisadas e programadas com material aprovado.",
    regra_texto="Publicação usa material aprovado e da mesma marca.",
    campos=[Campo("titulo", "Pauta", obrigatorio=True, minimo=3), Campo("canal", "Canal", "opcao", True, CANAIS),
            Campo("marca", "Marca", obrigatorio=True), Campo("data_publicacao", "Data de publicação", "data", True),
            Campo("material_id", "Material", "registro", ref_tipo="material_marca"), Campo("texto", "Texto", "textarea")],
    estados=("RASCUNHO", "EM_REVISAO", "PROGRAMADA", "PUBLICADA", "CANCELADA"), inicial="RASCUNHO", finais=("PUBLICADA", "CANCELADA"),
    editavel_em=("RASCUNHO",),
    transicoes=[
        Transicao("revisar", "Enviar para revisão", ("RASCUNHO",), "EM_REVISAO"),
        Transicao("devolver", "Devolver", ("EM_REVISAO",), "RASCUNHO", "aprovar", exige_motivo=True),
        Transicao("programar", "Programar", ("EM_REVISAO",), "PROGRAMADA", "aprovar", guarda=_g_programar_pauta),
        Transicao("publicar", "Marcar como publicada", ("PROGRAMADA",), "PUBLICADA", "executar"),
        Transicao("cancelar", "Cancelar", ("RASCUNHO", "EM_REVISAO", "PROGRAMADA"), "CANCELADA", exige_motivo=True, perigo=True),
    ]))


def _val_evento(db, ctx, r, d, novo):
    exigir((d.get("capacidade") or 0) >= 1, "Capacidade mínima 1")


def _g_convidar(db, ctx, r, e):
    conv = itens(r, "convidados")
    exigir(conv, "Inclua os convidados")
    sem = [c.get("nome") for c in conv if not (c.get("consentimento") or c.get("base_legal") == "LEGITIMO_INTERESSE")]
    exigir(not sem, f"Convidados sem consentimento/base legal: {', '.join(map(str, sem))}")
    exigir(len(conv) <= int(r.dados.get("capacidade") or 0) * 2, "Convites acima do dobro da capacidade")


def _g_qualificar(db, ctx, r, e):
    p = [x for x in itens(r, "presencas") if x.get("presente")]
    exigir(p, "Registre as presenças")
    conv = [x for x in p if x.get("converter")]
    sem = [x.get("nome") for x in conv if not x.get("consentimento_contato")]
    exigir(not sem, f"Só quem consentiu vira lead (participação não cria oportunidade sozinha): {', '.join(map(str, sem))}")


registrar(Entidade(
    tipo="evento_marketing", dominio=MK, nome="Evento para arquitetos", prefixo="EVT",
    descricao="Planejamento → preparação → comunicação autorizada → inscrições → realizado → leads → avaliação de eficácia.",
    regra_texto="Participação não cria oportunidade automaticamente: só quem consentiu e foi marcado para conversão.",
    campos=[Campo("titulo", "Evento", obrigatorio=True, minimo=3), Campo("marca", "Marca", obrigatorio=True),
            Campo("publico", "Público", "opcao", True, ("ARQUITETOS", "DESIGNERS", "CLIENTES", "PARCEIROS")),
            Campo("local", "Local", obrigatorio=True), Campo("data", "Data e hora", "datahora", True),
            Campo("capacidade", "Capacidade", "inteiro", True, minimo=1), Campo("orcamento_referencia", "Orçamento (R$)", "decimal", True, minimo=0),
            Campo("objetivo", "Objetivo", "textarea", True, minimo=10), Campo("material_id", "Convite (material)", "registro", ref_tipo="material_marca")],
    estados=("PLANEJAMENTO", "EM_PREPARACAO", "PUBLICACAO_AUTORIZADA", "INSCRICOES_ABERTAS", "REALIZADO", "LEADS_ENCAMINHADOS", "ENCERRADO", "CANCELADO"),
    inicial="PLANEJAMENTO", finais=("ENCERRADO", "CANCELADO"), editavel_em=("PLANEJAMENTO", "EM_PREPARACAO"), validar=_val_evento,
    grades=[Grade("convidados", "Convidados", [Campo("nome", "Nome", obrigatorio=True), Campo("email", "E-mail"),
                                               Campo("consentimento", "Consentimento", "bool"), Campo("base_legal", "Base legal", "opcao", opcoes=BASES)]),
            Grade("presencas", "Presenças", [Campo("nome", "Nome", obrigatorio=True), Campo("presente", "Presente", "bool"),
                                             Campo("interesse", "Interesse"), Campo("email", "E-mail"), Campo("telefone", "Telefone"), Campo("consentimento_contato", "Consente contato comercial", "bool"),
                                             Campo("converter", "Converter em lead", "bool")], editavel_em=("INSCRICOES_ABERTAS", "REALIZADO"))],
    transicoes=[
        Transicao("montar", "Montar evento", ("PLANEJAMENTO",), "EM_PREPARACAO"),
        Transicao("validar_comunicacao", "Validar comunicação", ("EM_PREPARACAO",), "PUBLICACAO_AUTORIZADA", "aprovar",
                  guarda=lambda db, ctx, r, e: _material_ok(db, r.dados.get("material_id"), r.dados.get("marca"), "Convite")),
        Transicao("convidar", "Abrir inscrições", ("PUBLICACAO_AUTORIZADA",), "INSCRICOES_ABERTAS", "executar", guarda=_g_convidar),
        Transicao("realizar", "Registrar realização", ("INSCRICOES_ABERTAS",), "REALIZADO", "executar",
                  guarda=lambda db, ctx, r, e: exigir(any(x.get("presente") for x in itens(r, "presencas")), "Registre ao menos uma presença")),
        Transicao("qualificar", "Qualificar interesses", ("REALIZADO",), "LEADS_ENCAMINHADOS", "executar", guarda=_g_qualificar,
                  evento="qualified_lead_created"),
        Transicao("avaliar", "Avaliar eficácia", ("LEADS_ENCAMINHADOS",), "ENCERRADO", "aprovar",
                  campos=[Campo("fonte", "Fonte dos dados", obrigatorio=True), Campo("janela_dias", "Janela (dias)", "inteiro", True, minimo=1),
                          Campo("denominador", "Denominador (presentes)", "inteiro", True, minimo=1),
                          Campo("convertidos", "Convertidos", "inteiro", True, minimo=0)]),
        Transicao("cancelar", "Cancelar", ("PLANEJAMENTO", "EM_PREPARACAO", "PUBLICACAO_AUTORIZADA", "INSCRICOES_ABERTAS"), "CANCELADO",
                  "aprovar", exige_motivo=True, perigo=True),
    ]))


def _val_analise(db, ctx, r, d, novo):
    periodo_valido(d, "janela_inicio", "janela_fim", "Janela de atribuição")
    c = ref(db, d.get("campanha_id"))
    exigir(c is not None and c.tipo == "campanha", "Campanha inválida")


registrar(Entidade(
    tipo="analise_campanha", dominio=MK, nome="Análise de campanha", prefixo="ANC",
    descricao="Comparar resultados com denominador, janela e modelo de atribuição explícitos.",
    regra_texto="Sem denominador e janela explícitos não há análise.",
    campos=[Campo("titulo", "Título", obrigatorio=True), Campo("campanha_id", "Campanha", "registro", True, ref_tipo="campanha"),
            Campo("indicador", "Indicador", obrigatorio=True), Campo("numerador", "Numerador", "decimal", True, minimo=0),
            Campo("denominador", "Denominador", "decimal", True), Campo("janela_inicio", "Janela de", "data", True),
            Campo("janela_fim", "Janela até", "data", True),
            Campo("modelo_atribuicao", "Modelo de atribuição", "opcao", True, ("PRIMEIRO_TOQUE", "ULTIMO_TOQUE", "LINEAR")),
            Campo("conclusao", "Conclusão", "textarea")],
    estados=("RASCUNHO", "ANALISADA", "ESTRATEGIA_AJUSTADA"), inicial="RASCUNHO", finais=("ESTRATEGIA_AJUSTADA",),
    editavel_em=("RASCUNHO",), validar=_val_analise,
    transicoes=[
        Transicao("analisar", "Analisar", ("RASCUNHO",), "ANALISADA",
                  guarda=lambda db, ctx, r, e: (exigir((r.dados.get("denominador") or 0) > 0, "Denominador zero: não se analisa"),
                                                exigir((r.dados.get("conclusao") or "").strip(), "Registre a conclusão"),
                                                exigir(ref(db, r.dados["campanha_id"]).estado in ("MEDICAO", "ENCERRADA"),
                                                       "A campanha precisa estar medida"))),
        Transicao("ajustar", "Ajustar estratégia", ("ANALISADA",), "ESTRATEGIA_AJUSTADA", "aprovar",
                  campos=[Campo("ajuste", "Ajuste de estratégia", "textarea", True, minimo=10)]),
    ]))


# ==== 32 — Operação de showroom ==================================================================

def _val_agenda(db, ctx, r, d, novo):
    exigir(_dt(d["fim"]) > _dt(d["inicio"]), "O fim deve ser depois do início")


def _g_confirmar_agenda(db, ctx, r, e):
    from app.modules.integracoes.fluxos import local_interditado
    interdito = local_interditado(db, r.coligada_id, r.dados["espaco"])
    exigir(not interdito, f"Espaço {r.dados['espaco']} interditado pela manutenção ({interdito}): não fica disponível para atendimento")
    ini, fim = _dt(r.dados["inicio"]), _dt(r.dados["fim"])
    for o in registros(db, r.coligada_id, "agenda_showroom"):
        if o.id == r.id or o.estado not in ("AGENDADA", "EM_ATENDIMENTO") or o.dados.get("espaco", "").lower() != r.dados["espaco"].lower():
            continue
        if _dt(o.dados["inicio"]) < fim and ini < _dt(o.dados["fim"]):
            exigir(e.get("autorizar_sobreposicao") and ctx.pode(SR, "aprovar"),
                   f"Espaço {r.dados['espaco']} já reservado ({o.numero}); sobreposição só com autorização")


registrar(Entidade(
    tipo="agenda_showroom", dominio=SR, nome="Agenda do showroom", prefixo="AGS", por_filial=True,
    descricao="Solicitação → agendada → em atendimento → concluída; um espaço não é reservado duas vezes sem autorização.",
    regra_texto="Não reservar espaço duas vezes sem autorização.",
    campos=[Campo("titulo", "Visita", obrigatorio=True), Campo("espaco", "Espaço", obrigatorio=True),
            Campo("inicio", "Início", "datahora", True), Campo("fim", "Fim", "datahora", True),
            Campo("consultor_id", "Consultor", "usuario", True), Campo("cliente_id", "Cliente", "parceiro"),
            Campo("visitante", "Visitante (sem cadastro)"),
            Campo("finalidade", "Finalidade", "opcao", True, ("APRESENTACAO", "PROJETO", "ASSINATURA", "ENTREGA_AMOSTRA", "OUTRA"))],
    estados=("SOLICITADA", "AGENDADA", "EM_ATENDIMENTO", "CONCLUIDA", "NAO_COMPARECEU", "CANCELADA"), inicial="SOLICITADA",
    finais=("CONCLUIDA", "NAO_COMPARECEU", "CANCELADA"), editavel_em=("SOLICITADA",), validar=_val_agenda,
    transicoes=[
        Transicao("confirmar", "Confirmar agenda", ("SOLICITADA",), "AGENDADA", campos=[Campo("autorizar_sobreposicao", "Autorizar sobreposição", "bool")],
                  guarda=_g_confirmar_agenda),
        # claude-2 — V10 pacote C3 (AUT-037): visita reagendada gera novo aviso e cancela o anterior
        Transicao("reagendar", "Reagendar", ("AGENDADA",), "AGENDADA", exige_motivo=True,
                  campos=[Campo("inicio", "Novo início", "datahora", True), Campo("fim", "Novo fim", "datahora", True)],
                  guarda=lambda db, ctx, r, e: _c3().guarda_reagendar_visita(db, ctx, r, e),
                  efeito=lambda db, ctx, r, e: _c3().efeito_reagendar_visita(db, ctx, r, e)),
        Transicao("receber", "Receber visitante", ("AGENDADA",), "EM_ATENDIMENTO", "executar"),
        Transicao("registrar_visita", "Registrar visita", ("EM_ATENDIMENTO",), "CONCLUIDA", "executar",
                  campos=[Campo("resumo", "Resumo e próxima ação", "textarea", True, minimo=10)]),
        Transicao("nao_compareceu", "Não compareceu", ("AGENDADA",), "NAO_COMPARECEU", "executar"),
        Transicao("cancelar", "Cancelar", ("SOLICITADA", "AGENDADA"), "CANCELADA", exige_motivo=True, perigo=True),
    ]))


registrar(Entidade(
    tipo="peca_showroom", dominio=SR, nome="Mapa do showroom (peças expostas)", prefixo="PSH", por_filial=True,
    descricao="Peças expostas por ambiente; inspeção, alteração de exposição e avaria. Não é estoque vendável.",
    regra_texto="Peça de showroom não é confundida com estoque vendável: venda de mostruário é processo próprio e aprovado.",
    campos=[Campo("titulo", "Peça", obrigatorio=True), Campo("produto_id", "Produto de referência", "produto"),
            Campo("ambiente", "Ambiente/posição", obrigatorio=True), Campo("numero_serie", "Número de série"),
            Campo("condicao", "Condição", "opcao", True, ("PERFEITA", "AVARIA_LEVE", "AVARIA_GRAVE"))],
    estados=("EXPOSTA", "EM_INSPECAO", "AVARIADA", "RETIRADA", "VENDIDA_MOSTRUARIO"), inicial="EXPOSTA",
    finais=("RETIRADA", "VENDIDA_MOSTRUARIO"), editavel_em=("EXPOSTA",),
    transicoes=[
        Transicao("inspecionar", "Inspecionar", ("EXPOSTA", "AVARIADA"), "EM_INSPECAO", "executar"),
        Transicao("aprovar_inspecao", "Inspeção aprovada", ("EM_INSPECAO",), "EXPOSTA", "executar",
                  campos=[Campo("parecer", "Parecer", "textarea", True, minimo=5)]),
        Transicao("reportar_avaria", "Reportar avaria", ("EXPOSTA", "EM_INSPECAO"), "AVARIADA", "executar",
                  campos=[Campo("avaria", "Descrição da avaria", "textarea", True, minimo=10)],
                  guarda=lambda db, ctx, r, e: exigir(tem_anexo(db, r), "Anexe a foto da avaria")),
        Transicao("alterar_exposicao", "Alterar exposição", ("EXPOSTA",), "EXPOSTA", campos=[Campo("ambiente", "Novo ambiente/posição", obrigatorio=True)]),
        Transicao("retirar", "Retirar da exposição", ("EXPOSTA", "AVARIADA"), "RETIRADA", exige_motivo=True),
        Transicao("vender_mostruario", "Vender como mostruário", ("EXPOSTA", "AVARIADA"), "VENDIDA_MOSTRUARIO", "aprovar",
                  exige_motivo=True, campos=[Campo("preco", "Preço de mostruário (R$)", "decimal", True, minimo=0.01)], perigo=True),
    ]))


registrar(Entidade(
    tipo="amostra", dominio=SR, nome="Amostra", prefixo="AMS", por_filial=True,
    descricao="Amostras com disponibilidade controlada pelos empréstimos.",
    regra_texto="Amostra emprestada não figura como disponível para nova retirada.",
    campos=[Campo("titulo", "Amostra", obrigatorio=True), Campo("codigo", "Código", obrigatorio=True), Campo("marca", "Marca"),
            Campo("numero_serie", "Número de série"), Campo("condicao", "Condição", "opcao", True, ("NOVA", "BOA", "DESGASTADA")),
            # claude-2 — V10 pacote C3 (V10-MKT-04, AUT-038): ligação com o produto e o local do estoque
            Campo("produto_id", "Produto de referência", "produto"), Campo("lote_id", "Lote (id)", "inteiro", minimo=1),
            Campo("local_estoque_id", "Local de estoque (id)", "inteiro", minimo=1)],
    estados=("DISPONIVEL", "EMPRESTADA", "EM_INSPECAO", "AVARIADA", "BAIXADA"), inicial="DISPONIVEL", finais=("BAIXADA",),
    editavel_em=("DISPONIVEL",),
    transicoes=[
        Transicao("liberar_reparo", "Liberar após reparo", ("AVARIADA",), "DISPONIVEL", "aprovar", exige_motivo=True),
        Transicao("baixar", "Baixar", ("DISPONIVEL", "AVARIADA"), "BAIXADA", "aprovar", exige_motivo=True, perigo=True),
    ]))


def _amostras(db, r):
    return [ref(db, i.get("amostra_id")) for i in itens(r, "itens")]


def _g_emprestar(db, ctx, r, e):
    exigir(itens(r, "itens"), "Inclua as amostras")
    exigir(r.dados["data_prevista_retorno"] >= r.dados["data_retirada"], "Retorno previsto antes da retirada")
    for a in _amostras(db, r):
        exigir(a is not None and a.tipo == "amostra", "Amostra inválida")
        exigir(a.estado == "DISPONIVEL", f"Amostra {a.dados.get('codigo')} não está disponível ({a.estado.lower()})")


def _ef_estado_amostras(estado):
    def ef(db, ctx, r, e):
        for a in _amostras(db, r):
            a.estado = estado
    return ef


def _g_prorrogar(db, ctx, r, e):
    exigir(int(r.dados.get("prorrogacoes") or 0) < 2, "Limite de 2 prorrogações: devolva ou abra novo empréstimo")
    exigir(e["data_prevista_retorno"] > r.dados["data_prevista_retorno"], "O novo retorno deve ser depois do atual")


def _ef_prorrogar(db, ctx, r, e):
    r.dados = {**r.dados, "prorrogacoes": int(r.dados.get("prorrogacoes") or 0) + 1}
    _c3().termo_emprestimo(db, ctx, r, f"Prorrogação até {r.dados['data_prevista_retorno']}")  # claude-2 — V10 pacote C3 (AUT-039)


def _ef_emprestar(db, ctx, r, e):
    _ef_estado_amostras("EMPRESTADA")(db, ctx, r, e)
    _c3().termo_emprestimo(db, ctx, r, "Termo gerado na saída das amostras")  # claude-2 — V10 pacote C3 (AUT-039)


def amostras_atrasadas(db) -> int:
    """F07: amostra não fica indefinidamente sem responsável — avisa o responsável e marca o atraso (rotina diária)."""
    from datetime import date as _date
    from app.modules.workflow.notificacoes import notificar
    from app.modules.integracoes.dominio import publicar_evento
    n = 0
    for emp in db.scalars(select(RegistroExpansao).where(RegistroExpansao.tipo == "emprestimo_amostra",
                                                         RegistroExpansao.estado == "EMPRESTADO")):
        if (emp.dados.get("data_prevista_retorno") or "9999") < _date.today().isoformat():
            uid = emp.dados.get("responsavel_id") or emp.responsavel_id
            notificar(db, uid, "SHOWROOM", f"Amostra atrasada: {emp.numero}", "Devolva ou prorrogue o empréstimo.",
                      link=f"/expansao/emprestimo_amostra/{emp.id}", chave=f"amostra-atraso:{emp.id}:{_date.today()}")
            publicar_evento(db, "sample_overdue", "exp_emprestimo_amostra_atraso", emp.id, int(_date.today().strftime("%Y%m%d")),
                            coligada_id=emp.coligada_id, filial_id=emp.filial_id, dados={"numero": emp.numero})
            n += 1
    n += _c3().avisos_prazo_amostras(db)  # claude-2 — V10 pacote C3 (AUT-039): aviso D-2 e D+1, uma vez cada
    return n


def _g_liberar_amostras(db, ctx, r, e):
    insp = itens(r, "inspecoes")
    exigir(insp, "Registre a inspeção de retorno (data, estado e fotos)")


def _ef_liberar(db, ctx, r, e):
    ultimo = itens(r, "inspecoes")[-1]
    avariada = ultimo.get("estado") == "AVARIADA"
    if avariada:
        exigir(itens(r, "ocorrencias"), "Amostra avariada: registre a ocorrência e o tratamento")
    for a in _amostras(db, r):
        a.estado = "AVARIADA" if avariada else "DISPONIVEL"
    _c3().tratar_perda_amostra(db, ctx, r)  # claude-2 — V10 pacote C3 (V10-MKT-04): NC e baixa quando avariada/extraviada


registrar(Entidade(
    tipo="emprestimo_amostra", dominio=SR, nome="Empréstimo de amostras", prefixo="EMP", por_filial=True,
    descricao="Emprestar → (prorrogar, transferir custódia) → receber → inspecionar → disponível ou avariada.",
    regra_texto="Amostra emprestada não aparece como disponível; devolução com inspeção e rastreio.",
    campos=[Campo("titulo", "Empréstimo", obrigatorio=True), Campo("responsavel_id", "Responsável", "usuario", True),
            Campo("cliente_id", "Cliente/arquiteto", "parceiro"), Campo("data_retirada", "Retirada", "data", True),
            Campo("data_prevista_retorno", "Retorno previsto", "data", True),
            Campo("condicao_saida", "Condição na saída", "opcao", True, ("NOVA", "BOA", "DESGASTADA"))],
    estados=("RASCUNHO", "EMPRESTADO", "EM_INSPECAO", "ENCERRADO", "CANCELADO"), inicial="RASCUNHO", finais=("ENCERRADO", "CANCELADO"),
    editavel_em=("RASCUNHO",),
    grades=[Grade("itens", "Amostras", [Campo("amostra_id", "Amostra", "registro", True, ref_tipo="amostra"),
                                        Campo("qtd", "Quantidade", "inteiro", True, minimo=1), Campo("serie", "Série")], editavel_em=("RASCUNHO",)),
            Grade("inspecoes", "Inspeções de retorno", [Campo("data", "Data", "data", True),
                                                       Campo("estado", "Estado", "opcao", True, ("PERFEITA", "AVARIADA")),
                                                       Campo("fotos", "Fotos (referência)")], editavel_em=("EM_INSPECAO",)),
            Grade("ocorrencias", "Ocorrências", [Campo("tipo", "Tipo", "opcao", True, ("ATRASO", "AVARIA", "EXTRAVIO")),
                                                 Campo("responsavel", "Responsável", obrigatorio=True), Campo("tratamento", "Tratamento", obrigatorio=True)])],
    transicoes=[
        Transicao("emprestar", "Emprestar", ("RASCUNHO",), "EMPRESTADO", "executar", guarda=_g_emprestar, efeito=_ef_emprestar),
        Transicao("prorrogar", "Prorrogar", ("EMPRESTADO",), "EMPRESTADO", campos=[Campo("data_prevista_retorno", "Novo retorno", "data", True)],
                  exige_motivo=True, guarda=_g_prorrogar, efeito=_ef_prorrogar),
        Transicao("transferir", "Transferir custódia", ("EMPRESTADO",), "EMPRESTADO", campos=[Campo("responsavel_id", "Novo responsável", "usuario", True)],
                  exige_motivo=True),
        Transicao("receber", "Receber de volta", ("EMPRESTADO",), "EM_INSPECAO", "executar",
                  campos=[Campo("evidencia_retorno", "Evidência do retorno", obrigatorio=True)], efeito=_ef_estado_amostras("EM_INSPECAO")),
        Transicao("encerrar", "Concluir inspeção", ("EM_INSPECAO",), "ENCERRADO", "executar", guarda=_g_liberar_amostras, efeito=_ef_liberar,
                  evento="sample_returned"),
        Transicao("cancelar", "Cancelar", ("RASCUNHO",), "CANCELADO", exige_motivo=True, perigo=True),
    ]))


def _val_atendimento(db, ctx, r, d, novo):
    exigir(d.get("cliente_id") or d.get("visitante"), "Informe o cliente ou o visitante")
    exigir(d["retencao_ate"] <= (date.today() + timedelta(days=730)).isoformat(), "Retenção máxima de 24 meses dos dados do visitante")
    exigir(d["retencao_ate"] > date.today().isoformat(), "Retenção deve terminar no futuro")


def _val_item_atend(db, ctx, r, grade, it):
    if grade == "preferencias" and it.dados.get("uso_marketing") and not it.dados.get("consentimento"):
        raise RegraNegocio("Preferência para marketing exige consentimento do visitante")


registrar(Entidade(
    tipo="atendimento_consultivo", dominio=SR, nome="Atendimento consultivo", prefixo="ATD", por_filial=True,
    descricao="Visita presencial com briefing, interesses, preferências e seguimentos; vira oportunidade no CRM.",
    regra_texto="Dados de visitantes sob finalidade legítima e retenção; preferências só para a finalidade consentida.",
    campos=[Campo("titulo", "Atendimento", obrigatorio=True), Campo("data_hora", "Data e hora", "datahora", True),
            Campo("consultor_id", "Consultor", "usuario"), Campo("cliente_id", "Cliente", "parceiro"), Campo("visitante", "Visitante"),
            Campo("origem", "Origem", "opcao", True, ("ESPONTANEA", "AGENDAMENTO", "ARQUITETO", "CAMPANHA", "EVENTO")),
            Campo("finalidade", "Finalidade", "opcao", True, ("CONHECER", "PROJETO", "ORCAMENTO", "POS_VENDA")),
            Campo("briefing", "Briefing", "textarea"), Campo("base_legal", "Base legal", "opcao", True, BASES),
            Campo("retencao_ate", "Reter dados até", "data", True)],
    estados=("EM_ATENDIMENTO", "CONCLUIDO", "OPORTUNIDADE_CRIADA", "ENCERRADO"), inicial="EM_ATENDIMENTO", finais=("ENCERRADO",),
    editavel_em=("EM_ATENDIMENTO", "CONCLUIDO"), validar=_val_atendimento, validar_item=_val_item_atend,
    grades=[Grade("interesses", "Interesses", [Campo("marca", "Marca"), Campo("categoria", "Categoria", obrigatorio=True),
                                               Campo("produto", "Produto"), Campo("ambiente", "Ambiente")]),
            Grade("preferencias", "Preferências", [Campo("tipo", "Tipo", obrigatorio=True), Campo("valor", "Valor", obrigatorio=True),
                                                   Campo("uso_marketing", "Usar em marketing", "bool"), Campo("consentimento", "Consentimento", "bool")]),
            Grade("seguimentos", "Seguimentos", [Campo("acao", "Ação", obrigatorio=True), Campo("responsavel_id", "Responsável", "usuario", True),
                                                 Campo("prazo", "Prazo", "data", True)])],
    transicoes=[
        Transicao("registrar_briefing", "Registrar briefing", ("EM_ATENDIMENTO",), "CONCLUIDO", "executar",
                  guarda=lambda db, ctx, r, e: (exigir((r.dados.get("briefing") or "").strip(), "Escreva o briefing"),
                                                exigir(itens(r, "interesses"), "Registre ao menos um interesse"),
                                                exigir(itens(r, "seguimentos"), "Defina a próxima ação (seguimento)"))),
        Transicao("criar_oportunidade", "Criar oportunidade no CRM", ("CONCLUIDO",), "OPORTUNIDADE_CRIADA", "executar",
                  guarda=lambda db, ctx, r, e: exigir(r.dados.get("cliente_id"), "Cadastre o cliente antes de criar a oportunidade"),
                  evento="showroom_visit_registered"),
        Transicao("encerrar", "Encerrar", ("CONCLUIDO", "OPORTUNIDADE_CRIADA"), "ENCERRADO", exige_motivo=True),
    ]))


def _g_concluir_verificacao(db, ctx, r, e):
    for i in itens(r, "itens"):
        if i.get("resultado") == "NOK":
            exigir(i.get("tarefa_concluida"), f"Item '{i.get('item')}' com pendência aberta")
            if i.get("seguranca"):
                exigir((i.get("evidencia_conclusao") or "").strip(), f"Pendência de segurança '{i.get('item')}' exige evidência da correção")


registrar(Entidade(
    tipo="inspecao_loja", dominio=SR, nome="Inspeção de loja", prefixo="INL", por_filial=True,
    descricao="Checklist de loja; itens reprovados abrem tarefa; segurança só encerra com evidência.",
    regra_texto="Pendência de segurança não é encerrada só marcando: exige evidência da correção.",
    campos=[Campo("titulo", "Inspeção", obrigatorio=True), Campo("data", "Data", "data", True),
            Campo("inspetor_id", "Inspetor", "usuario", True)],
    estados=("EM_INSPECAO", "TAREFAS_ABERTAS", "CONCLUIDA"), inicial="EM_INSPECAO", finais=("CONCLUIDA",),
    grades=[Grade("itens", "Itens", [Campo("item", "Item", obrigatorio=True), Campo("resultado", "Resultado", "opcao", True, ("OK", "NOK", "NA")),
                                     Campo("seguranca", "Item de segurança", "bool"), Campo("evidencia", "Evidência"),
                                     Campo("tarefa_concluida", "Tarefa concluída", "bool"), Campo("evidencia_conclusao", "Evidência da correção")])],
    transicoes=[
        Transicao("abrir_tarefas", "Concluir inspeção com pendências", ("EM_INSPECAO",), "TAREFAS_ABERTAS", "executar",
                  guarda=lambda db, ctx, r, e: exigir(any(i.get("resultado") == "NOK" for i in itens(r, "itens")), "Nenhum item reprovado")),
        Transicao("concluir", "Concluir verificação", ("EM_INSPECAO", "TAREFAS_ABERTAS"), "CONCLUIDA", "aprovar",
                  guarda=lambda db, ctx, r, e: (exigir(itens(r, "itens"), "Preencha o checklist"), _g_concluir_verificacao(db, ctx, r, e))),
    ]))


registrar(Entidade(
    tipo="experiencia_presencial", dominio=SR, nome="Experiência presencial", prefixo="EXP", por_filial=True,
    descricao="Registro agregado da experiência no showroom e encaminhamento de melhorias.",
    regra_texto="Relatórios agregados respeitam privacidade: mínimo de 5 respostas para analisar.",
    campos=[Campo("titulo", "Período/tema", obrigatorio=True), Campo("periodo_inicio", "De", "data", True), Campo("periodo_fim", "Até", "data", True),
            Campo("respostas", "Respostas", "inteiro", True, minimo=0), Campo("nps", "NPS", "decimal", minimo=-100, maximo=100),
            Campo("temas", "Temas recorrentes", "textarea")],
    estados=("REGISTRADA", "ANALISADA", "MELHORIA_ENCAMINHADA"), inicial="REGISTRADA", finais=("MELHORIA_ENCAMINHADA",),
    editavel_em=("REGISTRADA",), validar=lambda db, ctx, r, d, n: periodo_valido(d, "periodo_inicio", "periodo_fim"),
    transicoes=[
        Transicao("analisar", "Analisar", ("REGISTRADA",), "ANALISADA",
                  guarda=lambda db, ctx, r, e: exigir((r.dados.get("respostas") or 0) >= 5, "Menos de 5 respostas: o relatório identificaria pessoas")),
        Transicao("encaminhar", "Encaminhar melhoria", ("ANALISADA",), "MELHORIA_ENCAMINHADA",
                  campos=[Campo("melhoria", "Melhoria proposta", "textarea", True, minimo=10)], evento="improvement_requested"),
    ]))
