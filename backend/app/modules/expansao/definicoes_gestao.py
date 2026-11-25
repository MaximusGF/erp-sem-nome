"""Domínios 33 (PLM), 34 (PMO e estratégia), 35 (Inovação e melhoria contínua), BPM (redesenho de processos, IJPX-019)
e TI (mudança e liberação, IJPX-020): entidades, regras e efeitos."""
import re
from datetime import date, datetime, timedelta

from app.common import RegraNegocio
from app.modules.expansao.definicoes_comercial import exigir, ref, tem_anexo, periodo_valido
from app.modules.expansao.motor import Campo, Entidade, Grade, Transicao, itens, registrar, registros

PLM, PMO, INO, BPM, TI = "EXP_PLM", "EXP_PMO", "EXP_INOVACAO", "EXP_BPM", "EXP_TI"
PRIORIDADES = ("BAIXA", "MEDIA", "ALTA", "CRITICA")


def _c3():
    from app.modules.expansao import c3  # claude-2 — V10 pacote C3 (import tardio: c3 usa o motor e as definições)
    return c3


def _tipo(db, rid, tipo, rot):
    r = ref(db, rid)
    exigir(r is not None and r.tipo == tipo, f"{rot}: registro inválido")
    return r


# ==== 33 — Desenvolvimento de produtos e PLM =====================================================

registrar(Entidade(
    tipo="portfolio_produto", dominio=PLM, nome="Portfólio de desenvolvimento", prefixo="PDP",
    descricao="Ideias de produto capturadas, avaliadas e priorizadas; descartes ficam no histórico.",
    regra_texto="Não lançar produto sem passar pelo funil (briefing, protótipo, homologação).",
    campos=[Campo("titulo", "Produto/linha", obrigatorio=True, minimo=3), Campo("marca", "Marca", obrigatorio=True),
            Campo("categoria", "Categoria", obrigatorio=True), Campo("racional", "Racional de mercado", "textarea", True, minimo=10),
            Campo("potencial", "Potencial de receita (R$/ano)", "decimal", minimo=0), Campo("prioridade", "Prioridade", "opcao", True, PRIORIDADES)],
    estados=("CAPTURADO", "EM_AVALIACAO", "PRIORIZADO", "DESCARTADO"), inicial="CAPTURADO", finais=("DESCARTADO",),
    editavel_em=("CAPTURADO", "EM_AVALIACAO"),
    transicoes=[
        Transicao("avaliar", "Avaliar", ("CAPTURADO",), "EM_AVALIACAO",
                  campos=[Campo("nota_mercado", "Nota de mercado (0–10)", "decimal", True, minimo=0, maximo=10),
                          Campo("nota_viabilidade", "Nota de viabilidade (0–10)", "decimal", True, minimo=0, maximo=10)]),
        Transicao("priorizar", "Priorizar", ("EM_AVALIACAO",), "PRIORIZADO", "aprovar",
                  guarda=lambda db, ctx, r, e: exigir(r.dados.get("nota_mercado") is not None, "Avalie antes de priorizar")),
        Transicao("descartar", "Descartar", ("CAPTURADO", "EM_AVALIACAO", "PRIORIZADO"), "DESCARTADO", "aprovar", exige_motivo=True, perigo=True),
    ]))


def _val_briefing(db, ctx, r, d, novo):
    p = _tipo(db, d.get("portfolio_id"), "portfolio_produto", "Portfólio")
    exigir(p.estado == "PRIORIZADO", "O briefing nasce de item priorizado no portfólio")
    if novo:
        r.dados = {**r.dados, "versao_requisitos": 1}


def _ef_revisar_briefing(db, ctx, r, e):
    r.dados = {**r.dados, "versao_requisitos": int(r.dados.get("versao_requisitos") or 1) + 1}


registrar(Entidade(
    tipo="briefing_produto", dominio=PLM, nome="Briefing de produto", prefixo="BRP",
    descricao="Requisitos versionados; aprovado, mudança abre nova versão de requisitos.",
    regra_texto="Alteração do briefing versiona requisitos.",
    campos=[Campo("titulo", "Produto", obrigatorio=True), Campo("portfolio_id", "Item do portfólio", "registro", True, ref_tipo="portfolio_produto"),
            Campo("publico", "Público", obrigatorio=True), Campo("requisitos", "Requisitos", "textarea", True, minimo=20),
            Campo("restricoes", "Restrições", "textarea"), Campo("custo_alvo", "Custo-alvo (R$)", "decimal", minimo=0)],
    estados=("RASCUNHO", "EM_VALIDACAO", "APROVADO"), inicial="RASCUNHO", finais=(), editavel_em=("RASCUNHO",), validar=_val_briefing,
    transicoes=[
        Transicao("validar", "Enviar para validação", ("RASCUNHO",), "EM_VALIDACAO"),
        Transicao("devolver", "Devolver", ("EM_VALIDACAO",), "RASCUNHO", "aprovar", exige_motivo=True),
        Transicao("aprovar", "Aprovar briefing", ("EM_VALIDACAO",), "APROVADO", "aprovar",
                  guarda=lambda db, ctx, r, e: exigir(ctx.usuario.id != r.criado_por_id, "Quem escreveu não aprova o próprio briefing")),
        Transicao("revisar", "Revisar requisitos (nova versão)", ("APROVADO",), "RASCUNHO", exige_motivo=True, efeito=_ef_revisar_briefing),
    ]))


def _val_prototipo(db, ctx, r, d, novo):
    b = _tipo(db, d.get("briefing_id"), "briefing_produto", "Briefing")
    exigir(b.estado == "APROVADO", "Protótipo exige briefing aprovado")


def _g_aprovar_prototipo(db, ctx, r, e):
    t = itens(r, "testes")
    exigir(t, "Registre os ensaios")
    falhas = [x.get("criterio") for x in t if x.get("resultado") != "APROVADO"]
    exigir(not falhas, f"Ensaios reprovados ou pendentes: {', '.join(map(str, falhas))}")


registrar(Entidade(
    tipo="prototipo", dominio=PLM, nome="Protótipo e ensaios", prefixo="PRT",
    descricao="Construção, ensaios com evidência, aprovação ou retrabalho.",
    regra_texto="Protótipo reprovado não vai a lançamento.",
    campos=[Campo("titulo", "Protótipo", obrigatorio=True), Campo("briefing_id", "Briefing", "registro", True, ref_tipo="briefing_produto"),
            Campo("versao_prototipo", "Versão", "inteiro", True, minimo=1), Campo("descricao", "Descrição", "textarea"),
            # claude-2 — V10 pacote C3 (AUT-043): quem responde tecnicamente pela aprovação
            Campo("responsavel_tecnico_id", "Responsável técnico", "usuario")],
    estados=("EM_CONSTRUCAO", "EM_ENSAIO", "APROVADO", "REPROVADO"), inicial="EM_CONSTRUCAO", finais=(),
    editavel_em=("EM_CONSTRUCAO",), validar=_val_prototipo,
    grades=[Grade("testes", "Ensaios", [Campo("metodo", "Método", obrigatorio=True), Campo("criterio", "Critério", obrigatorio=True),
                                        Campo("resultado", "Resultado", "opcao", True, ("PENDENTE", "APROVADO", "REPROVADO")),
                                        Campo("evidencia", "Evidência", obrigatorio=True)], editavel_em=("EM_ENSAIO",)),
            Grade("materiais", "Materiais usados (produto e lote)", [Campo("produto_id", "Produto", "produto", True),
                                                                      Campo("lote", "Lote"), Campo("quantidade", "Quantidade", "decimal", minimo=0)],
                  editavel_em=("EM_CONSTRUCAO", "EM_ENSAIO"))],
    transicoes=[
        Transicao("ensaiar", "Iniciar ensaios", ("EM_CONSTRUCAO",), "EM_ENSAIO"),
        Transicao("aprovar", "Aprovar", ("EM_ENSAIO",), "APROVADO", "aprovar",
                  guarda=lambda db, ctx, r, e: (_g_aprovar_prototipo(db, ctx, r, e), _c3().guarda_aprovar_prototipo(db, ctx, r, e))),
        Transicao("reprovar", "Reprovar", ("EM_ENSAIO",), "REPROVADO", "aprovar", exige_motivo=True),
        Transicao("retrabalho", "Solicitar retrabalho", ("REPROVADO", "EM_ENSAIO"), "EM_CONSTRUCAO", exige_motivo=True),
    ]))


def _g_eco_analise(db, ctx, r, e):
    exigir(itens(r, "alteracoes"), "Descreva as alterações (componente, antes, depois, justificativa)")
    from app.modules.expansao import v10_gestao  # claude-2 — V10-PROD-04: sem impactos digitados, calcula do ERP
    v10_gestao.preencher_impactos(db, ctx, r)
    exigir(itens(r, "impactos"), "Simule os impactos (pedidos, estoque, custo, prazo)")


def _g_eco_aprovar(db, ctx, r, e):
    t = itens(r, "testes")
    exigir(t and all(x.get("resultado") == "APROVADO" for x in t), "Todos os testes da ECO precisam estar aprovados")
    exigir(ctx.usuario.id != r.criado_por_id, "Quem solicitou a ECO não a aprova")


def _ef_publicar_eco(db, ctx, r, e):
    r.dados = {**r.dados, "nota_pedidos": "Pedidos já contratados mantêm a versão base; mudança neles exige processo formal (aditivo)."}
    # claude-2 — V10 pacote B (F08): a ECO publicada gera a nova versão da ficha e lista as OPs abertas na versão anterior
    from app.modules.modulos_empresa import service as modulos  # claude-2 — produção desligada: ECO só registra
    if not modulos.ativo_na_coligada(db, r.coligada_id, "PRODUCAO"):  # claude-2
        return  # claude-2
    from app.modules.producao import eco_v10
    r.dados = {**r.dados, **eco_v10.aplicar(db, ctx, r, e)}
    _c3().efeito_publicar_eco(db, ctx, r, e)  # claude-2 — V10 pacote C3 (AUT-042): nova versão da ficha técnica
    from app.modules.expansao import v10_gestao  # claude-2 — V10-PROD-04: rascunho da ficha nova e aviso a Produção/Compras
    v10_gestao.criar_ficha_rascunho(db, ctx, r)


registrar(Entidade(
    tipo="eco", dominio=PLM, nome="Mudança de engenharia (ECO)", prefixo="ECO",
    descricao="Proposta → impacto → desenvolvimento → homologação → aprovação → publicação com vigência.",
    regra_texto="Revisão nova não altera pedidos com versão contratada sem processo formal; produção e estoque preservam a revisão.",
    campos=[Campo("titulo", "Título", obrigatorio=True), Campo("produto_id", "Produto", "produto", True),
            Campo("versao_base", "Versão base", obrigatorio=True),
            Campo("motivo", "Motivo", "opcao", True, ("CUSTO", "QUALIDADE", "FORNECIMENTO", "NORMA", "MELHORIA", "SEGURANCA")),
            Campo("descricao", "Descrição", "textarea", True, minimo=10),
            Campo("impacto", "Impacto", "opcao", True, ("BAIXO", "MEDIO", "ALTO"))],
    estados=("PROPOSTA", "IMPACTO_ANALISADO", "EM_DESENVOLVIMENTO", "EM_HOMOLOGACAO", "APROVADA", "PUBLICADA", "REVOGADA"),
    inicial="PROPOSTA", finais=("REVOGADA",), editavel_em=("PROPOSTA",),
    grades=[Grade("alteracoes", "Alterações", [Campo("componente", "Componente", obrigatorio=True), Campo("antes", "Antes", obrigatorio=True),
                                               Campo("depois", "Depois", obrigatorio=True), Campo("justificativa", "Justificativa", obrigatorio=True),
                                               # claude-2 — V10 pacote C3 (AUT-042): estrutura da alteração, para calcular o impacto e versionar a ficha
                                               Campo("componente_id", "Componente (produto)", "produto"), Campo("novo_componente_id", "Novo componente", "produto"),
                                               Campo("nova_quantidade", "Nova quantidade por unidade (0 remove)", "decimal", minimo=0)],
                  editavel_em=("PROPOSTA", "IMPACTO_ANALISADO", "EM_DESENVOLVIMENTO")),
            Grade("impactos", "Impactos", [Campo("pedido", "Pedidos afetados"), Campo("estoque", "Estoque afetado"),
                                           Campo("custo", "Variação de custo (R$)", "decimal"), Campo("prazo", "Variação de prazo (dias)", "inteiro")],
                  editavel_em=("PROPOSTA", "IMPACTO_ANALISADO")),
            Grade("testes", "Testes", [Campo("metodo", "Método", obrigatorio=True),
                                       Campo("resultado", "Resultado", "opcao", True, ("PENDENTE", "APROVADO", "REPROVADO")),
                                       Campo("evidencia", "Evidência", obrigatorio=True)], editavel_em=("EM_HOMOLOGACAO",))],
    transicoes=[
        Transicao("calcular_impacto", "Calcular impacto (OPs, estoque, OCs)", ("PROPOSTA",), "PROPOSTA",
                  guarda=lambda db, ctx, r, e: _c3().guarda_calcular_impacto(db, ctx, r, e),
                  efeito=lambda db, ctx, r, e: _c3().efeito_calcular_impacto(db, ctx, r, e)),
        Transicao("analisar", "Analisar impacto", ("PROPOSTA",), "IMPACTO_ANALISADO", guarda=_g_eco_analise,
                  evento="engineering_change_requested"),
        Transicao("desenvolver", "Desenvolver", ("IMPACTO_ANALISADO",), "EM_DESENVOLVIMENTO", "aprovar"),
        Transicao("testar", "Enviar para homologação", ("EM_DESENVOLVIMENTO",), "EM_HOMOLOGACAO"),
        Transicao("aprovar", "Aprovar", ("EM_HOMOLOGACAO",), "APROVADA", "aprovar", guarda=_g_eco_aprovar),
        Transicao("publicar", "Publicar revisão", ("APROVADA",), "PUBLICADA", "aprovar",
                  campos=[Campo("nova_versao", "Nova versão", obrigatorio=True), Campo("vigencia", "Vigência a partir de", "data", True)],
                  guarda=lambda db, ctx, r, e: exigir(e["nova_versao"] != r.dados.get("versao_base"), "A nova versão deve ser diferente da base"),
                  efeito=_ef_publicar_eco, evento="engineering_change_published"),
        Transicao("revogar", "Revogar", ("PROPOSTA", "IMPACTO_ANALISADO", "EM_DESENVOLVIMENTO", "EM_HOMOLOGACAO", "APROVADA", "PUBLICADA"),
                  "REVOGADA", "aprovar", exige_motivo=True, perigo=True),
    ]))


def _g_homologar(db, ctx, r, e):
    p = _tipo(db, r.dados.get("prototipo_id"), "prototipo", "Protótipo")
    exigir(p.estado == "APROVADO", "O protótipo precisa estar aprovado (reprovado não vai a lançamento)")
    req = itens(r, "requisitos")
    exigir(req, "Liste os requisitos verificados")
    nao = [x.get("requisito") for x in req if not (x.get("verificado") and (x.get("evidencia") or "").strip())]
    exigir(not nao, f"Requisitos sem verificação/evidência: {', '.join(map(str, nao))}")


registrar(Entidade(
    tipo="homologacao_solucao", dominio=PLM, nome="Homologação de solução", prefixo="HMS",
    descricao="Inspeção dos requisitos do produto e liberação comercial.",
    regra_texto="Liberação depende de requisitos verificados com evidência e protótipo aprovado.",
    campos=[Campo("titulo", "Solução", obrigatorio=True), Campo("prototipo_id", "Protótipo", "registro", True, ref_tipo="prototipo")],
    estados=("EM_INSPECAO", "APROVADA", "LIBERADA_COMERCIAL", "REPROVADA"), inicial="EM_INSPECAO", finais=("LIBERADA_COMERCIAL", "REPROVADA"),
    editavel_em=("EM_INSPECAO",),
    grades=[Grade("requisitos", "Requisitos", [Campo("requisito", "Requisito", obrigatorio=True), Campo("verificado", "Verificado", "bool"),
                                               Campo("evidencia", "Evidência")], editavel_em=("EM_INSPECAO",))],
    transicoes=[
        Transicao("aprovar", "Aprovar", ("EM_INSPECAO",), "APROVADA", "aprovar", guarda=_g_homologar),
        Transicao("liberar", "Liberar comercialmente", ("APROVADA",), "LIBERADA_COMERCIAL", "aprovar", evento="solution_released"),
        Transicao("reprovar", "Reprovar", ("EM_INSPECAO",), "REPROVADA", "aprovar", exige_motivo=True),
    ]))


registrar(Entidade(
    tipo="lancamento", dominio=PLM, nome="Lançamento e portfólio", prefixo="LAN",
    descricao="Planejar, publicar e descontinuar produtos.",
    regra_texto="Produto não aparece disponível sem homologação liberada; descontinuação registra substituto e motivo.",
    campos=[Campo("titulo", "Lançamento", obrigatorio=True), Campo("produto_id", "Produto", "produto", True),
            Campo("homologacao_id", "Homologação", "registro", True, ref_tipo="homologacao_solucao"),
            Campo("data_lancamento", "Data de lançamento", "data", True), Campo("canais", "Canais", "lista")],
    estados=("PLANEJADO", "PUBLICADO", "DESCONTINUADO"), inicial="PLANEJADO", finais=("DESCONTINUADO",), editavel_em=("PLANEJADO",),
    transicoes=[
        Transicao("publicar", "Publicar", ("PLANEJADO",), "PUBLICADO", "aprovar",
                  guarda=lambda db, ctx, r, e: exigir(_tipo(db, r.dados["homologacao_id"], "homologacao_solucao", "Homologação").estado == "LIBERADA_COMERCIAL",
                                                      "A homologação ainda não foi liberada comercialmente"),
                  evento="product_launched"),
        Transicao("descontinuar", "Descontinuar", ("PUBLICADO",), "DESCONTINUADO", "aprovar", exige_motivo=True,
                  campos=[Campo("substituto", "Produto substituto"), Campo("compromissos", "Compromissos existentes avaliados", "bool", True)],
                  guarda=lambda db, ctx, r, e: exigir(e.get("compromissos"), "Avalie os compromissos existentes (pedidos e garantias) antes"),
                  perigo=True),
    ]))


# ==== 34 — PMO e estratégia ======================================================================

def _g_entregar_iniciativa(db, ctx, r, e):
    m = itens(r, "marcos")
    exigir(m, "Registre os marcos")
    exigir(all(x.get("aceite") for x in m), "Todos os marcos precisam de aceite")


def _g_medir_beneficio(db, ctx, r, e):
    b = itens(r, "beneficios")
    exigir(b, "Registre os benefícios (indicador, baseline e meta)")
    from app.modules.expansao import v10_gestao  # claude-2 — V10-PROJ-06: lê o realizado do indicador do BI
    v10_gestao.medir_beneficios_pelo_bi(db, ctx, r)
    b = itens(r, "beneficios")
    exigir(all(x.get("realizado") is not None for x in b), "Meça o realizado de todos os benefícios: projeto entregue não comprova benefício")


registrar(Entidade(
    tipo="iniciativa", dominio=PMO, nome="Portfólio estratégico e business case", prefixo="INI",
    descricao="Propor → avaliar → priorizar → aprovar → iniciar → entregar → medir benefício.",
    regra_texto="Iniciativa aprovada não gera projeto automaticamente; projeto concluído não significa benefício comprovado.",
    campos=[Campo("titulo", "Iniciativa", obrigatorio=True, minimo=3), Campo("objetivo", "Objetivo", "textarea", True, minimo=10),
            Campo("patrocinador_id", "Patrocinador", "usuario", True), Campo("dono_negocio_id", "Dono do negócio", "usuario", True),
            Campo("beneficio_esperado", "Benefício esperado", "textarea", True, minimo=10), Campo("prioridade", "Prioridade", "opcao", True, PRIORIDADES),
            Campo("investimento", "Investimento estimado (R$)", "decimal", minimo=0)],
    estados=("PROPOSTA", "EM_AVALIACAO", "PRIORIZADA", "APROVADA", "EM_EXECUCAO", "ENTREGUE", "BENEFICIO_MEDIDO", "REJEITADA"),
    inicial="PROPOSTA", finais=("BENEFICIO_MEDIDO", "REJEITADA"), editavel_em=("PROPOSTA", "EM_AVALIACAO"),
    grades=[Grade("alternativas", "Alternativas", [Campo("cenario", "Cenário", obrigatorio=True), Campo("beneficio", "Benefício"),
                                                   Campo("risco", "Risco"), Campo("dependencias", "Dependências")]),
            Grade("marcos", "Marcos", [Campo("nome", "Marco", obrigatorio=True), Campo("data", "Data", "data", True), Campo("aceite", "Aceito", "bool")]),
            Grade("recursos", "Recursos", [Campo("papel", "Papel", obrigatorio=True), Campo("capacidade", "Capacidade (h)", "decimal", minimo=0),
                                           Campo("periodo", "Período")]),
            Grade("beneficios", "Benefícios", [Campo("indicador", "Indicador", obrigatorio=True), Campo("baseline", "Baseline", "decimal", True),
                                               Campo("meta", "Meta", "decimal", True), Campo("realizado", "Realizado", "decimal"),
                                               Campo("indicador_codigo", "Indicador do BI (código)", ajuda="Se informado, o realizado é lido do BI ao medir"),
                                               Campo("data_medicao", "Data da medição", "data")])],
    transicoes=[
        Transicao("avaliar", "Avaliar", ("PROPOSTA",), "EM_AVALIACAO",
                  guarda=lambda db, ctx, r, e: exigir(itens(r, "alternativas"), "Descreva ao menos uma alternativa")),
        Transicao("priorizar", "Priorizar", ("EM_AVALIACAO",), "PRIORIZADA", "aprovar",
                  campos=[Campo("pontuacao", "Pontuação (0–100)", "decimal", True, minimo=0, maximo=100)]),
        Transicao("aprovar", "Aprovar no portfólio", ("PRIORIZADA",), "APROVADA", "aprovar",
                  guarda=lambda db, ctx, r, e: exigir(ctx.usuario.id != r.criado_por_id, "Quem propôs não aprova no portfólio"),
                  evento="initiative_approved"),
        Transicao("iniciar", "Iniciar execução", ("APROVADA",), "EM_EXECUCAO", "executar",
                  campos=[Campo("projeto_codigo", "Projeto/ação vinculada (código)", obrigatorio=True)]),
        Transicao("entregar", "Registrar entrega", ("EM_EXECUCAO",), "ENTREGUE", "executar", guarda=_g_entregar_iniciativa),
        Transicao("medir", "Medir benefício", ("ENTREGUE",), "BENEFICIO_MEDIDO", "aprovar", guarda=_g_medir_beneficio),
        Transicao("rejeitar", "Rejeitar", ("PROPOSTA", "EM_AVALIACAO", "PRIORIZADA"), "REJEITADA", "aprovar", exige_motivo=True, perigo=True),
    ]))


def _val_metodologia(db, ctx, r, d, novo):
    art, obr = set(d.get("artefatos") or []), set(d.get("obrigatorios") or [])
    exigir(art, "Liste os artefatos da metodologia")
    exigir(obr <= art, "Obrigatórios devem estar entre os artefatos")
    exigir(len(obr) < len(art) or len(art) <= 2, "Metodologia contextual: nem todos os artefatos podem ser obrigatórios")


registrar(Entidade(
    tipo="metodologia_pmo", dominio=PMO, nome="Escritório de projetos (metodologia)", prefixo="MET",
    descricao="Padrões por contexto, publicação e acompanhamento de conformidade.",
    regra_texto="Metodologia contextual sem forçar todos os artefatos.",
    campos=[Campo("titulo", "Metodologia", obrigatorio=True), Campo("contexto", "Contexto", "opcao", True, ("PREDITIVO", "AGIL", "HIBRIDO")),
            Campo("artefatos", "Artefatos", "lista", True), Campo("obrigatorios", "Obrigatórios", "lista"), Campo("orientacoes", "Orientações", "textarea")],
    estados=("RASCUNHO", "PUBLICADA", "OBSOLETA"), inicial="RASCUNHO", finais=("OBSOLETA",), editavel_em=("RASCUNHO",), validar=_val_metodologia,
    grades=[Grade("conformidade", "Conformidade dos projetos", [Campo("projeto", "Projeto", obrigatorio=True),
                                                                Campo("percentual", "Conformidade (%)", "decimal", True, minimo=0, maximo=100),
                                                                Campo("observacao", "Observação")], editavel_em=("PUBLICADA",))],
    transicoes=[
        Transicao("publicar", "Publicar", ("RASCUNHO",), "PUBLICADA", "aprovar"),
        Transicao("obsoletar", "Tornar obsoleta", ("PUBLICADA",), "OBSOLETA", "aprovar", exige_motivo=True),
    ]))


registrar(Entidade(
    tipo="capacidade_equipe", dominio=PMO, nome="Capacidade de equipes", prefixo="CAP",
    descricao="Simulação de demanda × capacidade por papel; realocação ou pedido de desenvolvimento ao RH.",
    regra_texto="Não divulga avaliações confidenciais: só papéis, quantidades e horas.",
    campos=[Campo("titulo", "Área/período", obrigatorio=True), Campo("periodo", "Período (AAAA-MM)", obrigatorio=True),
            Campo("demanda_horas", "Demanda (h)", "decimal", True, minimo=0), Campo("capacidade_horas", "Capacidade (h)", "decimal", True, minimo=0)],
    estados=("SIMULADO", "REALOCADO", "DESENVOLVIMENTO_SOLICITADO"), inicial="SIMULADO", finais=(), editavel_em=("SIMULADO",),
    validar=lambda db, ctx, r, d, n: exigir(re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", d.get("periodo") or ""), "Período no formato AAAA-MM"),
    grades=[Grade("alocacoes", "Alocações por papel", [Campo("papel", "Papel", obrigatorio=True), Campo("pessoas", "Pessoas", "inteiro", True, minimo=0),
                                                       Campo("horas", "Horas", "decimal", True, minimo=0), Campo("projeto", "Projeto")])],
    transicoes=[
        Transicao("realocar", "Realocar", ("SIMULADO",), "REALOCADO", "aprovar", campos=[Campo("decisao", "Decisão de realocação", "textarea", True, minimo=10)]),
        Transicao("solicitar_rh", "Solicitar desenvolvimento ao RH", ("SIMULADO", "REALOCADO"), "DESENVOLVIMENTO_SOLICITADO", "aprovar",
                  campos=[Campo("competencia", "Competência necessária", obrigatorio=True), Campo("quantidade", "Pessoas", "inteiro", True, minimo=1)],
                  guarda=lambda db, ctx, r, e: exigir((r.dados.get("demanda_horas") or 0) > (r.dados.get("capacidade_horas") or 0),
                                                      "Sem lacuna de capacidade: demanda não supera a capacidade"),
                  evento="staffing_requirement_published"),
    ]))


def _norm(t: str) -> str:
    return re.sub(r"\W+", " ", (t or "").lower()).strip()


def _val_risco(db, ctx, r, d, novo):
    for o in registros(db, r.coligada_id, "risco_portfolio"):
        if o.id != r.id and o.estado != "ENCERRADO" and _norm(o.titulo) == _norm(d.get("titulo")):
            raise RegraNegocio(f"Risco compartilhado já registrado ({o.numero}): inclua sua área nele em vez de duplicar")
    r.dados = {**r.dados, "exposicao": int(d.get("probabilidade") or 0) * int(d.get("impacto") or 0)}


registrar(Entidade(
    tipo="risco_portfolio", dominio=PMO, nome="Riscos de portfólio", prefixo="RSP",
    descricao="Risco compartilhado entre iniciativas e áreas, com exposição, escalonamento e plano.",
    regra_texto="Risco compartilhado não é duplicado por área.",
    campos=[Campo("titulo", "Risco", obrigatorio=True, minimo=5), Campo("descricao", "Descrição", "textarea", True, minimo=10),
            Campo("probabilidade", "Probabilidade (1–5)", "inteiro", True, minimo=1, maximo=5),
            Campo("impacto", "Impacto (1–5)", "inteiro", True, minimo=1, maximo=5), Campo("areas", "Áreas afetadas", "lista", True),
            Campo("iniciativa_id", "Iniciativa", "registro", ref_tipo="iniciativa")],
    estados=("IDENTIFICADO", "ANALISADO", "ESCALADO", "EM_TRATAMENTO", "ENCERRADO"), inicial="IDENTIFICADO", finais=("ENCERRADO",),
    editavel_em=("IDENTIFICADO", "ANALISADO", "ESCALADO", "EM_TRATAMENTO"), validar=_val_risco,
    transicoes=[
        Transicao("analisar", "Analisar", ("IDENTIFICADO",), "ANALISADO"),
        Transicao("escalar", "Escalar", ("ANALISADO",), "ESCALADO", campos=[Campo("escalado_para", "Escalado para", "usuario", True)],
                  guarda=lambda db, ctx, r, e: exigir((r.dados.get("exposicao") or 0) >= 12, "Só se escala risco com exposição ≥ 12")),
        Transicao("abrir_plano", "Abrir plano de tratamento", ("ANALISADO", "ESCALADO"), "EM_TRATAMENTO",
                  campos=[Campo("plano", "Plano", "textarea", True, minimo=10), Campo("prazo", "Prazo", "data", True)]),
        Transicao("encerrar", "Encerrar", ("EM_TRATAMENTO", "ANALISADO"), "ENCERRADO", "aprovar", exige_motivo=True),
    ]))


def _g_encerrar_beneficio(db, ctx, r, e):
    exigir(r.dados.get("realizado") is not None and r.dados.get("data_medicao"), "Meça o realizado (valor e data) antes de encerrar")
    ini = _tipo(db, r.dados.get("iniciativa_id"), "iniciativa", "Iniciativa")
    exigir(ini.estado in ("ENTREGUE", "BENEFICIO_MEDIDO"), "O benefício é medido depois da entrega da iniciativa")


registrar(Entidade(
    tipo="beneficio", dominio=PMO, nome="Benefícios e resultados", prefixo="BEN",
    descricao="Benefício com baseline, meta e realizado medido depois da entrega.",
    regra_texto="Concluir o projeto não significa benefício comprovado.",
    campos=[Campo("titulo", "Benefício", obrigatorio=True), Campo("iniciativa_id", "Iniciativa", "registro", True, ref_tipo="iniciativa"),
            Campo("indicador", "Indicador", obrigatorio=True), Campo("baseline", "Baseline", "decimal", True), Campo("meta", "Meta", "decimal", True),
            Campo("realizado", "Realizado", "decimal"), Campo("data_medicao", "Data da medição", "data")],
    estados=("PLANEJADO", "EM_MEDICAO", "COMPROVADO", "NAO_ATINGIDO"), inicial="PLANEJADO", finais=("COMPROVADO", "NAO_ATINGIDO"),
    editavel_em=("PLANEJADO", "EM_MEDICAO"),
    transicoes=[
        Transicao("medir", "Iniciar medição", ("PLANEJADO",), "EM_MEDICAO"),
        Transicao("comprovar", "Encerrar como comprovado", ("EM_MEDICAO",), "COMPROVADO", "aprovar",
                  guarda=lambda db, ctx, r, e: (_g_encerrar_beneficio(db, ctx, r, e),
                                                exigir((r.dados["realizado"] >= r.dados["meta"]) == (r.dados["meta"] >= r.dados["baseline"]),
                                                       "O realizado não atingiu a meta: encerre como não atingido"))),
        Transicao("nao_atingido", "Encerrar como não atingido", ("EM_MEDICAO",), "NAO_ATINGIDO", "aprovar", guarda=_g_encerrar_beneficio,
                  exige_motivo=True),
    ]))


# ==== 35 — Inovação e melhoria contínua ==========================================================

registrar(Entidade(
    tipo="ideia", dominio=INO, nome="Banco de ideias", prefixo="IDE",
    descricao="Submissão, triagem e seleção; rejeitadas ficam guardadas conforme a política de retenção.",
    regra_texto="Não apagar ideias rejeitadas sem política de retenção.",
    campos=[Campo("titulo", "Ideia", obrigatorio=True, minimo=5), Campo("problema", "Problema", "textarea", True, minimo=10),
            Campo("proposta", "Proposta", "textarea", True, minimo=10), Campo("area", "Área"),
            # claude-2 — V10 pacote C3 (AUT-041): triagem com hipótese, esforço, custo e evidência
            Campo("hipotese", "Hipótese", "textarea", minimo=10), Campo("esforco", "Esforço", "opcao", opcoes=("P", "M", "G")),
            Campo("custo_estimado", "Custo estimado (R$)", "decimal", minimo=0), Campo("evidencia", "Evidência", "textarea")],
    estados=("SUBMETIDA", "EM_TRIAGEM", "SELECIONADA", "REJEITADA", "ARQUIVADA"), inicial="SUBMETIDA", finais=("ARQUIVADA",),
    editavel_em=("SUBMETIDA",),
    transicoes=[
        Transicao("triagem", "Iniciar triagem", ("SUBMETIDA",), "EM_TRIAGEM"),
        Transicao("selecionar", "Selecionar", ("EM_TRIAGEM",), "SELECIONADA", "aprovar",
                  guarda=lambda db, ctx, r, e: _c3().guarda_selecionar_ideia(db, ctx, r, e),
                  efeito=lambda db, ctx, r, e: _c3().efeito_selecionar_ideia(db, ctx, r, e)),
        Transicao("rejeitar", "Rejeitar", ("EM_TRIAGEM",), "REJEITADA", "aprovar", exige_motivo=True,
                  campos=[Campo("reter_ate", "Reter até", "data", True)]),
        Transicao("arquivar", "Arquivar (fim da retenção)", ("REJEITADA",), "ARQUIVADA", "aprovar",
                  guarda=lambda db, ctx, r, e: exigir((r.dados.get("reter_ate") or "9999") <= date.today().isoformat(),
                                                      "Ainda dentro do prazo de retenção")),
    ]))


def _g_decidir_exp(db, ctx, r, e):
    exigir(e.get("resultado") in ("POSITIVO", "NEGATIVO", "INCONCLUSIVO"), "Informe o resultado")
    exigir(itens(r, "grupos"), "Registre os grupos/métodos e resultados medidos")


def _g_executar_experimento(db, ctx, r, e):
    # claude-2 — V10 pacote C3 (AUT-044)
    exigir((r.dados.get("criterio_parada") or "").strip(), "Defina o critério de parada antes de executar")
    if r.dados.get("envolve_pessoas"):
        exigir((r.dados.get("avaliacao_risco_lgpd") or "").strip(),
               "Experimento com pessoas exige a avaliação de risco e privacidade (LGPD) antes de executar")


registrar(Entidade(
    tipo="experimento", dominio=INO, nome="Experimento", prefixo="EXE",
    descricao="Hipótese com métrica de sucesso e baseline; resultado (inclusive negativo) registrado.",
    regra_texto="Resultado negativo é registrado e não ocultado.",
    campos=[Campo("titulo", "Experimento", obrigatorio=True), Campo("ideia_id", "Ideia", "registro", ref_tipo="ideia"),
            Campo("problema", "Problema", "textarea", True, minimo=10), Campo("hipotese", "Hipótese", "textarea", True, minimo=10),
            Campo("metrica_sucesso", "Métrica de sucesso", obrigatorio=True), Campo("baseline", "Baseline", obrigatorio=True),
            Campo("limite_risco", "Limite de risco", "opcao", True, ("BAIXO", "MEDIO", "ALTO")),
            Campo("inicio", "Início", "data", True), Campo("fim", "Fim", "data", True),
            # claude-2 — V10 pacote C3 (AUT-044): quando parar e privacidade quando envolve pessoas
            Campo("criterio_parada", "Critério de parada", "textarea", minimo=10),
            Campo("envolve_pessoas", "Envolve pessoas (clientes, colaboradores)", "bool"),
            Campo("avaliacao_risco_lgpd", "Avaliação de risco e privacidade (LGPD)", "textarea", minimo=10)],
    estados=("PLANEJADO", "EM_EXECUCAO", "EM_ANALISE", "DECIDIDO"), inicial="PLANEJADO", finais=("DECIDIDO",),
    editavel_em=("PLANEJADO",), validar=lambda db, ctx, r, d, n: periodo_valido(d),
    grades=[Grade("grupos", "Grupos e resultados", [Campo("grupo", "Grupo", obrigatorio=True), Campo("metodo", "Método", obrigatorio=True),
                                                     Campo("resultado", "Resultado medido", obrigatorio=True)]),
            Grade("hipoteses", "Critérios da hipótese", [Campo("criterio", "Critério", obrigatorio=True), Campo("evidencia", "Evidência"),
                                                         Campo("decisao", "Decisão", "opcao", opcoes=("CONFIRMADA", "REFUTADA", "INCONCLUSIVA"))])],
    transicoes=[
        Transicao("executar", "Executar", ("PLANEJADO",), "EM_EXECUCAO", "executar", evento="innovation_experiment_requested",
                  guarda=lambda db, ctx, r, e: _g_executar_experimento(db, ctx, r, e)),
        Transicao("analisar", "Analisar", ("EM_EXECUCAO",), "EM_ANALISE", "executar"),
        Transicao("decidir", "Decidir", ("EM_ANALISE",), "DECIDIDO", "aprovar", guarda=_g_decidir_exp,
                  campos=[Campo("resultado", "Resultado", "opcao", True, ("POSITIVO", "NEGATIVO", "INCONCLUSIVO")),
                          Campo("aprendizado", "Aprendizado e próxima ação", "textarea", True, minimo=10)]),
    ]))


def _g_autorizar_piloto(db, ctx, r, e):
    exigir((r.dados.get("plano_rollback") or "").strip(), "Piloto exige plano de rollback")
    exigir(r.dados.get("consentimento_participantes"), "Registre o consentimento dos participantes")
    exigir(ctx.usuario.id != r.responsavel_id, "O responsável pelo piloto não o autoriza")
    # claude-2 — V10 pacote C3 (F10, V10-MKT-05): matriz de risco e dados reais
    riscos = itens(r, "riscos")
    exigir(riscos, "Preencha a matriz de riscos do piloto (risco, probabilidade, impacto e mitigação) antes de autorizar")
    exigir(all(x.get("mitigacao") for x in riscos), "Todo risco da matriz precisa de mitigação")
    if r.dados.get("dados_reais"):
        exigir((r.dados.get("autorizacao_dados") or "").strip(),
               "Piloto com dados reais exige a autorização do dono dos dados (registre quem autorizou)")


registrar(Entidade(
    tipo="piloto", dominio=INO, nome="Piloto e validação", prefixo="PIL",
    descricao="Piloto controlado com escopo, participantes, rollback e autorização.",
    regra_texto="Piloto não muda o ambiente real sem aprovação e rollback.",
    campos=[Campo("titulo", "Piloto", obrigatorio=True), Campo("experimento_id", "Experimento", "registro", True, ref_tipo="experimento"),
            Campo("area", "Área", obrigatorio=True), Campo("escopo", "Escopo", "textarea", True, minimo=10),
            Campo("participantes", "Participantes", "inteiro", True, minimo=1), Campo("consentimento_participantes", "Consentimento registrado", "bool"),
            Campo("plano_rollback", "Plano de rollback", "textarea", True, minimo=10),
            Campo("dados_reais", "Usa dados reais", "bool"), Campo("autorizacao_dados", "Autorização do dono dos dados")],
    grades=[Grade("riscos", "Matriz de riscos", [Campo("risco", "Risco", obrigatorio=True),
                                                  Campo("probabilidade", "Probabilidade (1–5)", "inteiro", True, minimo=1, maximo=5),
                                                  Campo("impacto", "Impacto (1–5)", "inteiro", True, minimo=1, maximo=5),
                                                  Campo("mitigacao", "Mitigação", obrigatorio=True)], editavel_em=("PLANEJADO",))],
    estados=("PLANEJADO", "AUTORIZADO", "EM_EXECUCAO", "PAUSADO", "EM_AVALIACAO", "VALIDADO", "REJEITADO"), inicial="PLANEJADO",
    finais=("VALIDADO", "REJEITADO"), editavel_em=("PLANEJADO",),
    transicoes=[
        Transicao("autorizar", "Autorizar", ("PLANEJADO",), "AUTORIZADO", "aprovar", guarda=_g_autorizar_piloto),
        Transicao("iniciar", "Iniciar", ("AUTORIZADO",), "EM_EXECUCAO", "executar"),
        Transicao("pausar", "Pausar", ("EM_EXECUCAO",), "PAUSADO", "executar", exige_motivo=True),
        Transicao("retomar", "Retomar", ("PAUSADO",), "EM_EXECUCAO", "executar"),
        Transicao("encerrar", "Encerrar e avaliar", ("EM_EXECUCAO", "PAUSADO"), "EM_AVALIACAO", "executar",
                  campos=[Campo("resultado_medido", "Resultado medido", "textarea", True, minimo=10)]),
        Transicao("validar", "Validar", ("EM_AVALIACAO",), "VALIDADO", "aprovar", evento="pilot_validated",
                  campos=[Campo("metrica_impacto", "Métrica de impacto", obrigatorio=True),
                          Campo("baseline_metrica", "Baseline da métrica", "decimal", True),
                          Campo("resultado_metrica", "Resultado medido no piloto", "decimal", True),
                          Campo("dono_operacional_id", "Dono operacional da implantação", "usuario", True)],
                  efeito=lambda db, ctx, r, e: _c3().efeito_validar_piloto(db, ctx, r, e)),
        Transicao("rejeitar", "Rejeitar (executar rollback)", ("EM_AVALIACAO",), "REJEITADO", "aprovar", exige_motivo=True,
                  campos=[Campo("rollback_executado", "Rollback executado", "bool", True)],
                  guarda=lambda db, ctx, r, e: exigir(e.get("rollback_executado"), "Confirme a execução do rollback")),
    ]))


registrar(Entidade(
    tipo="mudanca_interna", dominio=INO, nome="Gestão de mudanças internas", prefixo="MUI",
    descricao="Planejar → comunicar → treinar → homologar → vigente.",
    regra_texto="Mudança não vira vigente sem comunicação, treinamento concluído e homologação.",
    campos=[Campo("titulo", "Mudança", obrigatorio=True), Campo("processo", "Processo afetado", obrigatorio=True),
            Campo("publico", "Público", obrigatorio=True), Campo("data_vigencia", "Vigência", "data", True),
            # claude-2 — V10 pacote C3 (AUT-045): origem no piloto validado e aceite do dono operacional
            Campo("piloto_id", "Piloto de origem", "registro", ref_tipo="piloto"),
            Campo("dono_operacional_id", "Dono operacional", "usuario")],
    estados=("PLANEJADA", "COMUNICADA", "EM_TREINAMENTO", "HOMOLOGADA", "VIGENTE", "CANCELADA"), inicial="PLANEJADA",
    finais=("VIGENTE", "CANCELADA"), editavel_em=("PLANEJADA",),
    grades=[Grade("comunicacoes", "Comunicações", [Campo("canal", "Canal", obrigatorio=True), Campo("data", "Data", "data", True),
                                                   Campo("publico", "Público", obrigatorio=True)]),
            Grade("treinamentos", "Treinamentos", [Campo("publico", "Público", obrigatorio=True), Campo("concluido", "Concluído", "bool"),
                                                   Campo("evidencia", "Evidência")])],
    transicoes=[
        Transicao("comunicar", "Comunicar", ("PLANEJADA",), "COMUNICADA",
                  guarda=lambda db, ctx, r, e: exigir(itens(r, "comunicacoes"), "Registre as comunicações")),
        Transicao("treinar", "Iniciar treinamento", ("COMUNICADA",), "EM_TREINAMENTO"),
        Transicao("homologar", "Homologar", ("EM_TREINAMENTO",), "HOMOLOGADA", "aprovar",
                  guarda=lambda db, ctx, r, e: (exigir(itens(r, "treinamentos"), "Registre os treinamentos"),
                                                exigir(all(t.get("concluido") and t.get("evidencia") for t in itens(r, "treinamentos")),
                                                       "Treinamentos precisam estar concluídos com evidência"))),
        Transicao("aceitar_transicao", "Aceitar a transição (dono operacional)", ("HOMOLOGADA",), "HOMOLOGADA", "executar",
                  guarda=lambda db, ctx, r, e: (exigir(r.dados.get("dono_operacional_id"), "Mudança sem dono operacional nomeado"),
                                                exigir(ctx.usuario.id == r.dados.get("dono_operacional_id"),
                                                       "Só o dono operacional aceita a transição"))),
        Transicao("tornar_vigente", "Tornar vigente", ("HOMOLOGADA",), "VIGENTE", "aprovar",
                  guarda=lambda db, ctx, r, e: (exigir(r.dados["data_vigencia"] <= date.today().isoformat(), "Ainda antes da data de vigência"),
                                                exigir(not r.dados.get("dono_operacional_id") or r.dados.get("_aceitar_transicao_em"),
                                                       "O dono operacional ainda não aceitou a transição"))),
        Transicao("cancelar", "Cancelar", ("PLANEJADA", "COMUNICADA", "EM_TREINAMENTO"), "CANCELADA", exige_motivo=True, perigo=True),
    ]))


def _g_verificar_melhoria(db, ctx, r, e):
    impl = r.dados.get("_implantar_em")
    exigir(impl, "Melhoria sem data de implantação")
    exigir(e["data_avaliacao"] >= (datetime.fromisoformat(impl).date() + timedelta(days=7)).isoformat(),
           "Avaliação posterior: no mínimo 7 dias depois da implantação")
    _c3().guarda_verificar_melhoria(db, ctx, r, e)  # claude-2 — V10 pacote C3 (V10-BI-04)


registrar(Entidade(
    tipo="melhoria", dominio=INO, nome="Melhoria contínua", prefixo="MEL",
    descricao="Propor → implantar → verificar eficácia (depois de um período) → encerrar.",
    regra_texto="Não encerrar melhoria sem avaliação posterior.",
    campos=[Campo("titulo", "Melhoria", obrigatorio=True), Campo("problema", "Problema", "textarea", True, minimo=10),
            Campo("acao", "Ação", "textarea", True, minimo=10), Campo("indicador", "Indicador", obrigatorio=True),
            Campo("baseline", "Baseline", "decimal", True), Campo("meta", "Meta", "decimal", True),
            Campo("indicador_codigo", "Indicador do catálogo do BI (código)", ajuda="Quando informado, o resultado é lido do BI")],
    estados=("PROPOSTA", "IMPLANTADA", "ENCERRADA", "INEFICAZ"), inicial="PROPOSTA", finais=("ENCERRADA",), editavel_em=("PROPOSTA",),
    validar=lambda db, ctx, r, d, n: _c3().validar_melhoria(db, ctx, d),  # claude-2 — V10 pacote C3 (V10-BI-04)
    transicoes=[
        Transicao("implantar", "Implantar", ("PROPOSTA", "INEFICAZ"), "IMPLANTADA", "executar"),
        Transicao("verificar_eficaz", "Verificar: eficaz", ("IMPLANTADA",), "ENCERRADA", "aprovar", guarda=_g_verificar_melhoria,
                  campos=[Campo("data_avaliacao", "Data da avaliação", "data", True), Campo("resultado", "Resultado medido", "decimal")]),
        Transicao("verificar_ineficaz", "Verificar: ineficaz", ("IMPLANTADA",), "INEFICAZ", "aprovar", guarda=_g_verificar_melhoria,
                  campos=[Campo("data_avaliacao", "Data da avaliação", "data", True), Campo("resultado", "Resultado medido", "decimal")],
                  exige_motivo=True),
    ]))


PADROES_PESSOAIS = (r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b", r"[\w.+-]+@[\w-]+\.[\w.]+", r"\(?\d{2}\)?\s?9?\d{4}-?\d{4}")


def _g_publicar_licao(db, ctx, r, e):
    if r.dados.get("escopo") in ("EMPRESA", "PUBLICO"):
        exigir(r.dados.get("anonimizada"), "Para publicar fora da área, a lição precisa estar anonimizada")
        texto = " ".join(str(r.dados.get(k) or "") for k in ("contexto", "licao", "recomendacao"))
        exigir(not any(re.search(p, texto) for p in PADROES_PESSOAIS), "O texto ainda contém CPF, e-mail ou telefone")


registrar(Entidade(
    tipo="licao_aprendida", dominio=INO, nome="Lições aprendidas", prefixo="LIC",
    descricao="Registrar, validar e publicar com escopo e anonimização.",
    regra_texto="Conhecimento publicado com escopo e anonimização.",
    campos=[Campo("titulo", "Lição", obrigatorio=True), Campo("contexto", "Contexto", "textarea", True, minimo=10),
            Campo("licao", "Lição", "textarea", True, minimo=10), Campo("recomendacao", "Recomendação", "textarea", True, minimo=10),
            Campo("escopo", "Escopo", "opcao", True, ("AREA", "EMPRESA", "PUBLICO")), Campo("anonimizada", "Anonimizada", "bool")],
    estados=("RASCUNHO", "VALIDADA", "PUBLICADA"), inicial="RASCUNHO", finais=("PUBLICADA",), editavel_em=("RASCUNHO",),
    transicoes=[
        Transicao("validar", "Validar", ("RASCUNHO",), "VALIDADA", "aprovar"),
        Transicao("publicar", "Publicar", ("VALIDADA",), "PUBLICADA", "aprovar", guarda=_g_publicar_licao),
    ]))


# ==== BPM — redesenho de processos (IJPX-019) ====================================================

def _g_estabilizar(db, ctx, r, e):
    exigir(ctx.usuario.id == r.dados.get("dono_processo_id") or ctx.usuario.admin, "Só o dono do processo declara a estabilização")
    m = itens(r, "metricas")
    exigir(m and all(x.get("depois") is not None for x in m), "Meça os indicadores depois da implantação")
    impl = r.dados.get("_implantar_em")
    exigir(impl and (date.today() - datetime.fromisoformat(impl).date()).days >= 14, "Operação do dono por ao menos 14 dias antes de estabilizar")


registrar(Entidade(
    tipo="redesenho_processo", dominio=BPM, nome="Redesenho de processo", prefixo="RDP",
    descricao="Registrar → analisar → desenhar → validar → implantar → estabilizar → medir.",
    regra_texto="Processo só é estabilizado depois da operação do dono e de resultados medidos.",
    campos=[Campo("titulo", "Processo", obrigatorio=True), Campo("dono_processo_id", "Dono do processo", "usuario", True),
            Campo("problema", "Problema", "textarea", True, minimo=10), Campo("baseline", "Baseline", "textarea", True, minimo=5),
            Campo("objetivo", "Objetivo", "textarea", True, minimo=10)],
    estados=("REGISTRADO", "EM_ANALISE", "DESENHADO", "VALIDADO", "IMPLANTADO", "ESTABILIZADO"), inicial="REGISTRADO",
    finais=("ESTABILIZADO",), editavel_em=("REGISTRADO", "EM_ANALISE"),
    grades=[Grade("causas", "Causas", [Campo("hipotese", "Hipótese", obrigatorio=True), Campo("evidencia", "Evidência", obrigatorio=True),
                                       Campo("origem", "Origem")]),
            Grade("mudancas", "Mudanças", [Campo("versao", "Versão do processo", obrigatorio=True), Campo("impacto", "Impacto"),
                                           Campo("autorizacao", "Autorização")]),
            Grade("metricas", "Métricas", [Campo("indicador", "Indicador", obrigatorio=True), Campo("antes", "Antes", "decimal", True),
                                           Campo("depois", "Depois", "decimal")]),
            Grade("treinamentos", "Treinamentos", [Campo("publico", "Público", obrigatorio=True), Campo("conclusao", "Concluído", "bool")])],
    transicoes=[
        Transicao("analisar", "Analisar", ("REGISTRADO",), "EM_ANALISE"),
        Transicao("desenhar", "Desenhar", ("EM_ANALISE",), "DESENHADO",
                  guarda=lambda db, ctx, r, e: exigir(itens(r, "causas"), "Registre as causas com evidência")),
        Transicao("validar", "Validar (dono do processo)", ("DESENHADO",), "VALIDADO", "aprovar",
                  guarda=lambda db, ctx, r, e: exigir(ctx.usuario.id == r.dados.get("dono_processo_id") or ctx.usuario.admin,
                                                      "Só o dono do processo valida o desenho")),
        Transicao("implantar", "Implantar", ("VALIDADO",), "IMPLANTADO", "executar",
                  guarda=lambda db, ctx, r, e: (exigir(itens(r, "mudancas"), "Registre a versão do processo implantada"),
                                                exigir(all(t.get("conclusao") for t in itens(r, "treinamentos")) and itens(r, "treinamentos"),
                                                       "Treine o público antes de implantar"))),
        Transicao("estabilizar", "Estabilizar", ("IMPLANTADO",), "ESTABILIZADO", "aprovar", guarda=_g_estabilizar, evento="process_improved"),
    ]))


# ==== TI — mudança e liberação (IJPX-020) =========================================================

def _g_autorizar_ti(db, ctx, r, e):
    exigir(ctx.usuario.id != r.dados.get("solicitante_id"), "Quem solicitou não autoriza a própria mudança")
    t = itens(r, "testes")
    exigir(t and all(x.get("resultado") == "OK" for x in t), "Todos os testes precisam estar OK")
    if r.dados.get("risco") == "ALTO":
        exigir(r.dados.get("janela"), "Risco alto exige janela de mudança")


def _g_publicar_ti(db, ctx, r, e):
    if r.dados.get("envolve_banco"):
        exigir(r.dados.get("backup_validado") and r.dados.get("restauracao_testada"),
               "Mudança de banco exige backup validado e plano de restauração testado")
    exigir(any(d.get("ambiente") == "PRODUCAO" and d.get("resultado") == "SUCESSO" for d in itens(r, "deploys")),
           "Registre o deploy em produção com sucesso")


registrar(Entidade(
    tipo="mudanca_ti", dominio=TI, nome="Mudança e liberação de TI", prefixo="MTI",
    descricao="Analisar → testar → autorizar → publicar → monitorar → encerrar; reverter com incidente.",
    regra_texto="Mudança de banco exige backup e plano de restauração validados; quem solicita não autoriza.",
    campos=[Campo("titulo", "Mudança", obrigatorio=True), Campo("servico", "Serviço/sistema", obrigatorio=True),
            Campo("solicitante_id", "Solicitante", "usuario", True), Campo("impacto", "Impacto", "opcao", True, ("BAIXO", "MEDIO", "ALTO")),
            Campo("risco", "Risco", "opcao", True, ("BAIXO", "MEDIO", "ALTO")), Campo("plano_rollback", "Plano de rollback", "textarea", True, minimo=10),
            Campo("janela", "Janela", "datahora"), Campo("envolve_banco", "Envolve banco de dados", "bool"),
            Campo("backup_validado", "Backup validado", "bool"), Campo("restauracao_testada", "Restauração testada", "bool")],
    estados=("REGISTRADA", "EM_ANALISE", "TESTADA", "AUTORIZADA", "PUBLICADA", "EM_MONITORAMENTO", "ENCERRADA", "REVERTIDA"),
    inicial="REGISTRADA", finais=("ENCERRADA", "REVERTIDA"), editavel_em=("REGISTRADA", "EM_ANALISE", "TESTADA"),
    grades=[Grade("testes", "Testes", [Campo("caso", "Caso", obrigatorio=True), Campo("resultado", "Resultado", "opcao", True, ("OK", "FALHA")),
                                       Campo("evidencia", "Evidência", obrigatorio=True)]),
            Grade("deploys", "Deploys", [Campo("versao", "Versão", obrigatorio=True),
                                         Campo("ambiente", "Ambiente", "opcao", True, ("HOMOLOGACAO", "PRODUCAO")),
                                         Campo("resultado", "Resultado", "opcao", True, ("SUCESSO", "FALHA"))]),
            Grade("incidentes", "Incidentes", [Campo("referencia", "Referência", obrigatorio=True), Campo("causa", "Causa", obrigatorio=True),
                                               Campo("tratamento", "Tratamento", obrigatorio=True)])],
    transicoes=[
        Transicao("analisar", "Analisar", ("REGISTRADA",), "EM_ANALISE", evento="it_change_requested"),
        Transicao("testar", "Concluir testes", ("EM_ANALISE",), "TESTADA",
                  guarda=lambda db, ctx, r, e: exigir(itens(r, "testes"), "Registre os testes")),
        Transicao("autorizar", "Autorizar", ("TESTADA",), "AUTORIZADA", "aprovar", guarda=_g_autorizar_ti),
        Transicao("publicar", "Publicar", ("AUTORIZADA",), "PUBLICADA", "executar", guarda=_g_publicar_ti, evento="change_deployed"),
        Transicao("monitorar", "Monitorar", ("PUBLICADA",), "EM_MONITORAMENTO", "executar"),
        Transicao("encerrar", "Encerrar", ("EM_MONITORAMENTO",), "ENCERRADA", "aprovar"),
        Transicao("reverter", "Reverter", ("PUBLICADA", "EM_MONITORAMENTO"), "REVERTIDA", "executar", exige_motivo=True,
                  guarda=lambda db, ctx, r, e: exigir(itens(r, "incidentes"), "Registre o incidente que motivou a reversão"), perigo=True),
    ]))
