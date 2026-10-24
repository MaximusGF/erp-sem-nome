"""Plataforma: central de parâmetros, motor de regras genérico, tabelas de referência e linha do tempo.

- Central de parâmetros: todos os parâmetros da coligada num lugar (financeiro, contábil, crédito; fiscal e sistema
  só leitura, pois vêm do ambiente), com tipo conferido e histórico de cada alteração.
- Motor de regras: condições sobre os campos do evento (TITULO_INCLUIR, BAIXA_INCLUIR, LANCAMENTO_MANUAL) que
  bloqueiam, avisam ou exigem aprovação; cada disparo fica registrado.
- Tabelas de referência: domínios com vigência por item; o motor usa com o operador `em_tabela`.
- Linha do tempo: o que aconteceu com um documento, de todas as fontes (alterações, workflow, contabilidade,
  integrações e eventos próprios), em ordem.
"""
import json
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.plataforma.models import (
    AlteracaoParametro, ExecucaoRegra, ItemTabela, RegraGenerica, TabelaReferencia,
)

# ---- central de parâmetros ------------------------------------------------------------------------

FINANCEIRO = {
    "juros_mes_padrao": "Juros de mora ao mês (%), pro rata dia",
    "multa_padrao": "Multa por atraso (%)",
    "dias_carencia_padrao": "Dias de carência antes de cobrar encargos",
    "calcula_encargos": "Sugerir juros, multa e desconto na baixa",
    "fluxo_por_previsao": "Fluxo de caixa pela data de previsão (não pelo vencimento)",
    "contabiliza_baixa_por": "Data da contabilização da baixa (DATA_BAIXA ou DATA_ATUAL)",
    "permite_baixa_futura": "Permitir baixa com data futura",
    "exige_natureza": "Exigir natureza financeira no título",
    "aprova_estorno": "Estorno de baixa exige aprovação",
    "aprova_acordo": "Acordo exige aprovação",
    "aprova_baixa_lote": "Baixa em lote exige aprovação",
    "aprova_titulo_acima": "Título manual acima deste valor vai para aprovação (vazio = não exige)",
    "bloquear_duplicidade": "Bloquear título possivelmente duplicado (falso = só alerta)",
}
CONTABIL = {
    "CLIENTES": "Clientes (contas a receber)", "FORNECEDORES": "Fornecedores (contas a pagar)",
    "JUROS_RECEBIDOS": "Juros e multas recebidos", "JUROS_PAGOS": "Juros e multas pagos",
    "DESCONTOS_CONCEDIDOS": "Descontos concedidos", "DESCONTOS_OBTIDOS": "Descontos obtidos",
    "RESULTADO_EXERCICIO": "Resultado do exercício (apuração)", "ADIANTAMENTO_CLIENTES": "Adiantamentos de clientes",
    "ADIANTAMENTO_FORNECEDORES": "Adiantamentos a fornecedores", "CUSTO_BAIXA_ATIVO": "Custo da baixa de ativo",
    "DESPESA_SALARIOS": "Despesa com salários", "SALARIOS_A_PAGAR": "Salários a pagar",
    "INSS_A_RECOLHER": "INSS a recolher", "IRRF_A_RECOLHER": "IRRF a recolher", "FGTS_A_RECOLHER": "FGTS a recolher",
    "DESPESA_FGTS": "Despesa com FGTS", "DESPESA_INSS_PATRONAL": "Despesa com INSS patronal",
    "OUTROS_DESCONTOS_FOLHA": "Outros descontos da folha",
}
CREDITO = {
    "bloquear_com_vencido_dias": "Bloquear cliente com título vencido há mais de N dias (vazio = não bloqueia)",
    "bloquear_risco_alto": "Bloquear cliente de risco alto",
    "exigir_limite": "Venda a prazo exige limite de crédito cadastrado",
}


def _tipo_coluna(modelo, campo) -> type:
    return modelo.__table__.columns[campo].type.python_type


def _converter(valor, tipo: type, anulavel: bool):
    if valor in (None, ""):
        if not anulavel:
            raise RegraNegocio("Valor obrigatório")
        return None
    texto = str(valor).strip()
    if tipo is bool:
        if texto.lower() in ("true", "1", "sim", "s"):
            return True
        if texto.lower() in ("false", "0", "nao", "não", "n"):
            return False
        raise RegraNegocio("Use sim ou não")
    if tipo is int:
        try:
            return int(texto)
        except ValueError as exc:
            raise RegraNegocio("Número inteiro inválido") from exc
    if tipo is Decimal:
        try:
            v = Decimal(texto.replace(",", "."))
        except InvalidOperation as exc:
            raise RegraNegocio("Número inválido") from exc
        if v < 0:
            raise RegraNegocio("Não pode ser negativo")
        return v
    return texto


def central(db: Session, coligada_id: int) -> list[dict]:
    from app.config import settings
    from app.modules.cadastros.mestres_models import ParametroCredito
    from app.modules.contabil.models import ParametroContabil, PlanoConta
    from app.modules.financeiro import service as financeiro
    from app.modules.financeiro.models import ParametroFinanceiro
    secoes = []
    pf = financeiro.parametros(db, coligada_id)
    secoes.append({"secao": "FINANCEIRO", "titulo": "Financeiro", "link": "/financeiro/parametros", "itens": [
        {"chave": k, "descricao": d, "valor": getattr(pf, k), "tipo": _tipo_coluna(ParametroFinanceiro, k).__name__,
         "editavel": True, "origem": "BANCO"} for k, d in FINANCEIRO.items()]})
    contas = {p.chave: p.conta_id for p in db.scalars(select(ParametroContabil).where(ParametroContabil.coligada_id == coligada_id))}
    codigos = {c.id: f"{c.codigo} - {c.descricao}" for c in db.scalars(select(PlanoConta).where(
        PlanoConta.id.in_(list(contas.values()) or [0])))}
    chaves = list(CONTABIL) + sorted(k for k in contas if k not in CONTABIL)
    secoes.append({"secao": "CONTABIL", "titulo": "Contábil (contas da integração)", "link": "/contabil/parametros", "itens": [
        {"chave": k, "descricao": CONTABIL.get(k, k), "valor": codigos.get(contas.get(k)), "tipo": "conta",
         "editavel": True, "origem": "BANCO", "pendente": k not in contas} for k in chaves]})
    pc = db.scalar(select(ParametroCredito)) or ParametroCredito()
    secoes.append({"secao": "CREDITO", "titulo": "Crédito de clientes", "link": "/cadastros/credito", "itens": [
        {"chave": k, "descricao": d, "valor": getattr(pc, k), "tipo": _tipo_coluna(ParametroCredito, k).__name__,
         "editavel": True, "origem": "BANCO"} for k, d in CREDITO.items()]})
    from app.modules.fiscal import reforma
    rf = reforma.parametro(db, date.today().year)
    secoes.append({"secao": "FISCAL", "titulo": "Fiscal", "link": "/fiscal/reforma", "itens": [
        {"chave": "FISCAL_SEFAZ_MODO", "descricao": "Transmissão à SEFAZ (SIMULADO ou REAL)", "valor": settings.fiscal_sefaz_modo,
         "tipo": "str", "editavel": False, "origem": "AMBIENTE"},
        {"chave": "FISCAL_AMBIENTE", "descricao": "Ambiente da SEFAZ (1 produção, 2 homologação)", "valor": settings.fiscal_ambiente,
         "tipo": "int", "editavel": False, "origem": "AMBIENTE"},
        {"chave": "FISCAL_UF_AUTORIZADOR", "descricao": "Autorizador forçado", "valor": settings.fiscal_uf_autorizador or None,
         "tipo": "str", "editavel": False, "origem": "AMBIENTE"},
        {"chave": "CBS_IBS_ANO", "descricao": f"CBS e IBS de {rf.ano}", "valor": f"CBS {rf.aliquota_cbs}% · IBS {rf.aliquota_ibs}%",
         "tipo": "str", "editavel": False, "origem": "TELA", "link": "/fiscal/reforma"}]})
    secoes.append({"secao": "SISTEMA", "titulo": "Sistema", "link": "/workflow/rotinas", "itens": [
        {"chave": "AGENDADOR_ATIVO", "descricao": "Agendador de rotinas ligado neste servidor", "valor": settings.agendador_ativo,
         "tipo": "bool", "editavel": False, "origem": "AMBIENTE"},
        {"chave": "AGENDADOR_INTERVALO", "descricao": "Intervalo do agendador (segundos)", "valor": settings.agendador_intervalo,
         "tipo": "int", "editavel": False, "origem": "AMBIENTE"}]})
    return secoes


def alterar_parametro(db: Session, coligada_id: int, secao: str, chave: str, valor, motivo: str | None,
                      usuario_id: int | None) -> AlteracaoParametro:
    from app.modules.cadastros.mestres_models import ParametroCredito
    from app.modules.contabil.models import ParametroContabil, PlanoConta
    from app.modules.financeiro import service as financeiro
    from app.modules.financeiro.models import ParametroFinanceiro
    secao = secao.upper()
    if secao == "FINANCEIRO":
        if chave not in FINANCEIRO:
            raise RegraNegocio(f"'{chave}' não é parâmetro financeiro")
        col = ParametroFinanceiro.__table__.columns[chave]
        novo = _converter(valor, col.type.python_type, col.nullable)
        if chave == "contabiliza_baixa_por" and novo not in ("DATA_BAIXA", "DATA_ATUAL"):
            raise RegraNegocio("Use DATA_BAIXA ou DATA_ATUAL")
        p = financeiro.parametros(db, coligada_id)
        anterior = getattr(p, chave)
        setattr(p, chave, novo)
    elif secao == "CONTABIL":
        chave = chave.upper()
        conta = db.scalar(select(PlanoConta).where(PlanoConta.coligada_id == coligada_id, PlanoConta.codigo == str(valor or "")))
        if conta is None or conta.tipo != "ANALITICA":
            raise RegraNegocio(f"Conta '{valor}' não encontrada ou sintética")
        p = db.get(ParametroContabil, (coligada_id, chave))
        anterior = None
        if p is None:
            db.add(ParametroContabil(coligada_id=coligada_id, chave=chave, conta_id=conta.id))
        else:
            anterior = db.get(PlanoConta, p.conta_id).codigo
            p.conta_id = conta.id
        novo = conta.codigo
    elif secao == "CREDITO":
        if chave not in CREDITO:
            raise RegraNegocio(f"'{chave}' não é parâmetro de crédito")
        col = ParametroCredito.__table__.columns[chave]
        novo = _converter(valor, col.type.python_type, col.nullable)
        p = db.scalar(select(ParametroCredito))
        if p is None:
            p = ParametroCredito()
            db.add(p)
        anterior = getattr(p, chave)
        setattr(p, chave, novo)
    else:
        raise RegraNegocio("Seção sem edição pela central (fiscal e sistema vêm do ambiente ou têm tela própria)")
    if anterior == novo or str(anterior) == str(novo):
        raise RegraNegocio("Valor igual ao atual")
    alt = AlteracaoParametro(coligada_id=coligada_id, secao=secao, chave=chave, valor_anterior=None if anterior is None else str(anterior),
                             valor_novo=None if novo is None else str(novo), motivo=motivo, usuario_id=usuario_id,
                             data_hora=datetime.now())
    db.add(alt)
    db.flush()
    return alt


# ---- motor de regras ------------------------------------------------------------------------------

EVENTOS = {
    "TITULO_INCLUIR": ("tipo", "valor", "parceiro_documento", "parceiro_nome", "natureza", "centro_custo", "dias_ate_vencimento",
                       "historico", "origem", "filial"),
    "BAIXA_INCLUIR": ("tipo", "valor", "juros", "multa", "desconto", "forma_pagamento", "dias_atraso", "parceiro_documento",
                      "natureza", "conta"),
    "LANCAMENTO_MANUAL": ("valor", "contas", "historico", "data", "filial"),
}
OPERADORES = ("=", "!=", ">", ">=", "<", "<=", "contem", "comeca_com", "em", "nao_em", "vazio", "nao_vazio", "em_tabela",
              "fora_tabela")
ACOES = ("BLOQUEAR", "AVISAR", "EXIGIR_APROVACAO")


def validar_regra(dados: dict) -> None:
    if dados["evento"] not in EVENTOS:
        raise RegraNegocio(f"Evento deve ser um de {', '.join(EVENTOS)}")
    if dados["acao"] not in ACOES:
        raise RegraNegocio(f"Ação deve ser {', '.join(ACOES)}")
    if dados["acao"] == "EXIGIR_APROVACAO" and dados["evento"] != "TITULO_INCLUIR":
        raise RegraNegocio("Exigir aprovação só se aplica à inclusão de título")
    condicoes = dados["condicoes"]
    if not condicoes:
        raise RegraNegocio("Informe ao menos uma condição")
    for c in condicoes:
        if c.get("campo") not in EVENTOS[dados["evento"]]:
            raise RegraNegocio(f"Campo '{c.get('campo')}' não existe no evento {dados['evento']} "
                               f"({', '.join(EVENTOS[dados['evento']])})")
        if c.get("operador") not in OPERADORES:
            raise RegraNegocio(f"Operador '{c.get('operador')}' inválido")
        if c["operador"] in (">", ">=", "<", "<="):
            try:
                Decimal(str(c.get("valor")).replace(",", "."))
            except InvalidOperation as exc:
                raise RegraNegocio(f"Condição {c['campo']} {c['operador']}: valor deve ser número") from exc


def _em_tabela(db: Session, codigo: str, chave, quando: date) -> bool:
    t = db.scalar(select(TabelaReferencia).where(TabelaReferencia.codigo == str(codigo).upper()))
    if t is None:
        return False
    return any(i.chave == str(chave) and i.ativo and i.vigencia_inicio <= quando and (i.vigencia_fim is None or i.vigencia_fim >= quando)
               for i in t.itens)


def _condicao(db: Session, c: dict, contexto: dict, quando: date) -> bool:
    atual = contexto.get(c["campo"])
    alvo = c.get("valor")
    op = c["operador"]
    if op == "vazio":
        return atual in (None, "", [])
    if op == "nao_vazio":
        return atual not in (None, "", [])
    if op in ("em_tabela", "fora_tabela"):
        valores = atual if isinstance(atual, list) else [atual]
        dentro = any(_em_tabela(db, alvo, v, quando) for v in valores if v not in (None, ""))
        return dentro if op == "em_tabela" else not dentro
    if atual is None:
        return False
    if op in (">", ">=", "<", "<="):
        try:
            a, b = Decimal(str(atual)), Decimal(str(alvo).replace(",", "."))
        except InvalidOperation:
            return False
        return {">": a > b, ">=": a >= b, "<": a < b, "<=": a <= b}[op]
    lista = [x.strip().upper() for x in str(alvo or "").split(",")]
    valores = [str(v).upper() for v in (atual if isinstance(atual, list) else [atual])]
    if op == "=":
        return any(v == str(alvo).upper() for v in valores)
    if op == "!=":
        return all(v != str(alvo).upper() for v in valores)
    if op == "contem":
        return any(str(alvo).upper() in v for v in valores)
    if op == "comeca_com":
        return any(v.startswith(str(alvo).upper()) for v in valores)
    if op == "em":
        return any(v in lista for v in valores)
    if op == "nao_em":
        return all(v not in lista for v in valores)
    return False


def avaliar(db: Session, coligada_id: int, evento: str, contexto: dict, quando: date | None = None) -> list[RegraGenerica]:
    quando = quando or date.today()
    disparadas = []
    for r in db.scalars(select(RegraGenerica).where(RegraGenerica.coligada_id == coligada_id, RegraGenerica.evento == evento,
                                                    RegraGenerica.ativo.is_(True)).order_by(RegraGenerica.prioridade.desc(),
                                                                                            RegraGenerica.id)):
        if (r.vigencia_inicio and quando < r.vigencia_inicio) or (r.vigencia_fim and quando > r.vigencia_fim):
            continue
        resultados = [_condicao(db, c, contexto, quando) for c in json.loads(r.condicoes)]
        if (all(resultados) if r.combinacao == "TODAS" else any(resultados)):
            disparadas.append(r)
    return disparadas


def aplicar(db: Session, coligada_id: int, evento: str, contexto: dict, usuario_id: int | None = None) -> dict:
    """Bloqueia (RegraNegocio) se alguma regra de bloqueio disparar; devolve avisos e se exige aprovação."""
    disparadas = avaliar(db, coligada_id, evento, contexto)
    if not disparadas:
        return {"avisos": [], "exige_aprovacao": False}
    agora = datetime.now()
    for r in disparadas:
        db.add(ExecucaoRegra(regra_id=r.id, evento=evento, acao=r.acao, usuario_id=usuario_id, data_hora=agora,
                             contexto=json.dumps(contexto, ensure_ascii=False, default=str)[:4000]))
    db.flush()
    bloqueios = [r for r in disparadas if r.acao == "BLOQUEAR"]
    if bloqueios:
        raise RegraNegocio("; ".join(f"[{r.codigo}] {r.mensagem}" for r in bloqueios))
    return {"avisos": [f"[{r.codigo}] {r.mensagem}" for r in disparadas if r.acao == "AVISAR"],
            "exige_aprovacao": any(r.acao == "EXIGIR_APROVACAO" for r in disparadas)}


def contexto_titulo(db: Session, titulo) -> dict:
    from app.modules.cadastros.models import NaturezaFinanceira
    from app.modules.contabil.models import CentroCusto
    from app.modules.core.models import Filial
    natureza = db.get(NaturezaFinanceira, titulo.natureza_id) if titulo.natureza_id else None
    cc = db.get(CentroCusto, titulo.centro_custo_id) if titulo.centro_custo_id else None
    filial = db.get(Filial, titulo.filial_id)
    return {"tipo": titulo.tipo, "valor": titulo.valor, "parceiro_documento": titulo.parceiro.cpf_cnpj if titulo.parceiro else None,
            "parceiro_nome": titulo.parceiro.nome if titulo.parceiro else None, "natureza": natureza.codigo if natureza else None,
            "centro_custo": cc.codigo if cc else None, "dias_ate_vencimento": (titulo.vencimento - date.today()).days,
            "historico": titulo.historico, "origem": titulo.origem, "filial": filial.codigo if filial else None}


def contexto_baixa(db: Session, titulo, dados, conta) -> dict:
    from app.modules.cadastros.models import NaturezaFinanceira
    natureza = db.get(NaturezaFinanceira, titulo.natureza_id) if titulo.natureza_id else None
    return {"tipo": titulo.tipo, "valor": dados.valor, "juros": dados.juros, "multa": dados.multa, "desconto": dados.desconto,
            "forma_pagamento": dados.forma_pagamento, "dias_atraso": max(0, (dados.data - titulo.vencimento).days),
            "parceiro_documento": titulo.parceiro.cpf_cnpj if titulo.parceiro else None,
            "natureza": natureza.codigo if natureza else None, "conta": conta.descricao if conta else None}


# ---- tabelas de referência ------------------------------------------------------------------------

TABELAS_PADRAO = {
    "NAT_BC_CRED": ("Natureza da base de crédito de PIS/COFINS (EFD-Contribuições, tabela 4.3.7)", "Receita Federal"),
    "CST_IBS_CBS": ("CST do IBS e da CBS (NT 2025.002)", "Comitê Gestor / RFB"),
    "MEIO_PAGAMENTO": ("Meio de pagamento da NF-e (tPag)", "NT 2020.006"),
    "MOTIVO_DESONERACAO": ("Motivo da desoneração do ICMS (motDesICMS)", "Manual da NF-e"),
}


def _itens_padrao(codigo: str) -> list[tuple[str, str]]:
    if codigo == "NAT_BC_CRED":
        from app.modules.fiscal.creditos import NATUREZAS
        return sorted(NATUREZAS.items())
    if codigo == "CST_IBS_CBS":
        return [("000", "Tributação integral"), ("200", "Alíquota reduzida"), ("400", "Isenção"), ("410", "Imunidade e não incidência"),
                ("510", "Diferimento"), ("550", "Suspensão"), ("620", "Tributação monofásica"), ("800", "Transferência de crédito"),
                ("810", "Ajustes"), ("820", "Tributação em declaração de regime específico")]
    if codigo == "MEIO_PAGAMENTO":
        return [("01", "Dinheiro"), ("02", "Cheque"), ("03", "Cartão de crédito"), ("04", "Cartão de débito"), ("05", "Crédito loja"),
                ("10", "Vale alimentação"), ("11", "Vale refeição"), ("12", "Vale presente"), ("13", "Vale combustível"),
                ("15", "Boleto bancário"), ("16", "Depósito bancário"), ("17", "Pix dinâmico"), ("18", "Transferência bancária"),
                ("19", "Programa de fidelidade"), ("20", "Pix estático"), ("21", "Crédito em loja"), ("22", "Pagamento eletrônico não informado"),
                ("90", "Sem pagamento"), ("99", "Outros")]
    return [("1", "Táxi"), ("3", "Produtor agropecuário"), ("4", "Frotista/locadora"), ("5", "Diplomático/consular"),
            ("6", "Utilitários e motocicletas da Amazônia Ocidental e Áreas de Livre Comércio"), ("7", "SUFRAMA"),
            ("8", "Venda a órgão público"), ("9", "Outros"), ("10", "Deficiente condutor"), ("11", "Deficiente não condutor"),
            ("12", "Órgão de fomento e desenvolvimento agropecuário"), ("16", "Olimpíadas Rio 2016"), ("90", "Solicitado pelo fisco")]


def garantir_tabelas_padrao(db: Session) -> None:
    for codigo, (descricao, fonte) in TABELAS_PADRAO.items():
        if db.scalar(select(TabelaReferencia.id).where(TabelaReferencia.codigo == codigo)):
            continue
        t = TabelaReferencia(codigo=codigo, descricao=descricao, fonte=fonte, sistema=True)
        for chave, desc in _itens_padrao(codigo):
            t.itens.append(ItemTabela(chave=chave, descricao=desc))
        db.add(t)
    db.flush()


def itens_vigentes(t: TabelaReferencia, quando: date | None = None) -> list[ItemTabela]:
    quando = quando or date.today()
    return [i for i in t.itens if i.ativo and i.vigencia_inicio <= quando and (i.vigencia_fim is None or i.vigencia_fim >= quando)]


def validar_item(t: TabelaReferencia, chave: str, inicio: date, fim: date | None, valores: dict, item_id: int | None = None) -> None:
    if fim and fim < inicio:
        raise RegraNegocio("Fim da vigência anterior ao início")
    colunas = set(json.loads(t.colunas or "[]"))
    extras = set(valores) - colunas
    if extras:
        raise RegraNegocio(f"Colunas não previstas na tabela: {', '.join(sorted(extras))}")
    for i in t.itens:
        if i.id != item_id and i.chave == chave and i.vigencia_inicio <= (fim or date.max) and inicio <= (i.vigencia_fim or date.max):
            raise RegraNegocio(f"Chave {chave} já vigente nesse período")


# ---- linha do tempo -------------------------------------------------------------------------------

DOCUMENTOS = {
    # entidade: (tabela auditada, tipos no workflow, origem contábil, tipo na integração)
    "TITULO": ("titulos", ("TITULO", "FIN_TITULO"), ("TITULO",), "TITULO"),
    "MOVIMENTO": ("movimentos", ("MOVIMENTO",), ("MOVIMENTO",), "MOVIMENTO"),
    "CONTRATO_RECEITA": ("ctb_contratos_receita", (), (), None),
    "ENTRADA_XML": ("fis_entradas_xml", (), (), None),
    "SOLICITACAO": ("por_solicitacoes", ("SOLICITACAO", "POR_SOLICITACAO"), (), None),
    "REQUISICAO": ("requisicoes", ("REQUISICAO", "REQUISICAO_COMPRA"), (), "REQUISICAO"),
}


def linha_do_tempo(db: Session, entidade: str, registro_id: int) -> list[dict]:
    from app.modules.contabil.models import Lancamento
    from app.modules.core.models import Usuario
    from app.modules.integracoes.models import OperacaoIntegracao
    from app.modules.seguranca.models import AuditoriaAlteracao
    from app.modules.workflow.models import EventoWorkflow, InstanciaWorkflow
    entidade = entidade.upper()
    if entidade not in DOCUMENTOS:
        raise RegraNegocio(f"Linha do tempo disponível para {', '.join(DOCUMENTOS)}")
    tabela, tipos_wkf, origens, tipo_int = DOCUMENTOS[entidade]
    eventos: list[dict] = []
    alteracoes: dict[tuple, list] = {}
    for a in db.scalars(select(AuditoriaAlteracao).where(AuditoriaAlteracao.tabela == tabela,
                                                         AuditoriaAlteracao.registro_id == str(registro_id))
                        .order_by(AuditoriaAlteracao.data_hora)):
        alteracoes.setdefault((a.data_hora.replace(microsecond=0), a.usuario_id, a.operacao), []).append(a)
    for (quando, usuario_id, operacao), itens in alteracoes.items():
        campos = [f"{i.campo}: {i.valor_anterior or '—'} → {i.valor_novo or '—'}" for i in itens if i.campo]
        eventos.append({"data": quando, "tipo": "ALTERACAO", "titulo": {"INSERT": "Criado", "UPDATE": "Alterado",
                                                                      "DELETE": "Excluído"}.get(operacao, operacao),
                        "detalhe": "; ".join(campos[:12]) or None, "usuario_id": usuario_id})
    if tipos_wkf:
        for ev, inst in db.execute(select(EventoWorkflow, InstanciaWorkflow).join(InstanciaWorkflow, InstanciaWorkflow.id == EventoWorkflow.instancia_id)
                                   .where(InstanciaWorkflow.documento_tipo.in_(tipos_wkf), InstanciaWorkflow.documento_id == registro_id)):
            eventos.append({"data": ev.data, "tipo": "WORKFLOW", "titulo": f"Aprovação: {ev.acao.lower()}",
                            "detalhe": f"{ev.estado_anterior or '—'} → {ev.estado_posterior}" + (f" · {ev.motivo}" if ev.motivo else ""),
                            "usuario_id": ev.usuario_id})
    if origens:
        for lanc in db.scalars(select(Lancamento).where(Lancamento.origem.in_(origens), Lancamento.origem_id == registro_id)):
            eventos.append({"data": datetime.combine(lanc.data, datetime.min.time()) if not lanc.criado_em else lanc.criado_em,
                            "tipo": "CONTABIL", "titulo": f"Lançamento contábil {lanc.numero}{' (estornado)' if lanc.estornado else ''}",
                            "detalhe": f"{lanc.historico} · {lanc.valor}", "usuario_id": None, "link": "/contabil/lancamentos"})
    if tipo_int:
        for op in db.scalars(select(OperacaoIntegracao).where(OperacaoIntegracao.documento_tipo == tipo_int)):
            ids = [int(i) for i in (op.documento_ids or str(op.documento_id or "")).split(",") if i]
            if registro_id in ids:
                eventos.append({"data": op.recebida_em, "tipo": "INTEGRACAO", "titulo": f"Recebido de integração ({op.tipo})",
                                "detalhe": f"externalId {op.external_id} · correlação {op.correlation_id}", "usuario_id": None,
                                "link": "/integracoes/monitor"})
    eventos += _eventos_proprios(db, entidade, registro_id)
    nomes = {u.id: u.nome for u in db.scalars(select(Usuario).where(Usuario.id.in_({e["usuario_id"] for e in eventos if e.get("usuario_id")} or {0})))}
    for e in eventos:
        e["usuario"] = nomes.get(e.get("usuario_id"))
    return sorted(eventos, key=lambda e: e["data"])


def _eventos_proprios(db: Session, entidade: str, registro_id: int) -> list[dict]:
    saida = []
    if entidade == "TITULO":
        from app.modules.financeiro.models import Baixa, Titulo, TituloVersao
        t = db.get(Titulo, registro_id)
        if t is None:
            return []
        for b in db.scalars(select(Baixa).where(Baixa.titulo_id == registro_id)):
            saida.append({"data": b.criado_em, "tipo": "BAIXA", "titulo": f"Baixa {b.tipo.lower()} de {b.valor}",
                          "detalhe": f"{b.forma_pagamento} em {b.data:%d/%m/%Y}" + (" · estornada" if b.estornada else ""),
                          "usuario_id": b.usuario_id})
        for v in db.scalars(select(TituloVersao).where(TituloVersao.titulo_id == registro_id)):
            saida.append({"data": v.criada_em, "tipo": "VERSAO", "titulo": f"Versão {v.versao} ({v.operacao.lower()})",
                          "detalhe": v.motivo, "usuario_id": v.usuario_id})
    elif entidade == "SOLICITACAO":
        from app.modules.portal.models import SolicitacaoEvento
        for e in db.scalars(select(SolicitacaoEvento).where(SolicitacaoEvento.solicitacao_id == registro_id)):
            saida.append({"data": e.data, "tipo": "PORTAL", "titulo": e.etapa, "detalhe": e.mensagem, "usuario_id": e.usuario_id})
    elif entidade == "CONTRATO_RECEITA":
        from app.modules.contabil.avancado_models import ReconhecimentoReceita
        for r in db.scalars(select(ReconhecimentoReceita).where(ReconhecimentoReceita.contrato_id == registro_id)):
            saida.append({"data": datetime.combine(r.data, datetime.min.time()), "tipo": r.tipo, "titulo": r.historico,
                          "detalhe": str(r.valor), "usuario_id": None})
    return saida
