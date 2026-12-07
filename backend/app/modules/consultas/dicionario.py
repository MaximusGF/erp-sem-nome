"""Dicionário de dados das Consultas SQL e montagem de JOIN pelo caminho das chaves estrangeiras (claude-1 — dicionário).

O catálogo sai do `Base.metadata` (modelos SQLAlchemy) mais as visões seguras e é montado uma vez por processo.
Por usuário, filtra:
- tabelas protegidas e catálogos do banco nunca entram (nem colunas sensíveis, como `senha_hash`);
- cada tabela pertence a um módulo (pelo pacote do modelo); o módulo só aparece se o usuário tem alguma permissão
  num recurso daquele sistema (`seguranca/recursos.py`) ou é supervisor dele;
- as visões seguras só aparecem para quem pode consultar a segurança;
- se existir a tabela `coligada_modulos` (módulos ativos por empresa), o módulo desligado na coligada sai.

Descrições em português, nesta ordem: mapa curado abaixo → `comment` da coluna → comentário na linha do modelo
→ nomes genéricos (`coligada_id`, `criado_em`...) → nome da coluna humanizado.
"""
import functools
import re
import sys
from pathlib import Path

from sqlalchemy import inspect as sa_inspect
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import Base
from app.modules.consultas.executor import COLUNA_SENSIVEL, tabelas_protegidas
from app.modules.consultas.visoes import VISOES, VISOES_DICIONARIO
from app.modules.seguranca.recursos import RECURSOS

# ---- Módulos -------------------------------------------------------------------------------------
# chave: (nome, regras de acesso). Regra "S:SISTEMA" = alguma permissão num recurso do sistema (ou supervisor);
# "R:PREFIXO" = alguma permissão num recurso com esse prefixo; "*" = todos; "SEG" = pode consultar a segurança.
MODULOS: dict[str, tuple[str, tuple[str, ...]]] = {
    "NUCLEO": ("Empresas e filiais", ("*",)),
    "CADASTROS": ("Cadastros", ("S:CADASTROS",)),
    "COMERCIAL": ("Comercial, CRM e serviços", ("S:COMERCIAL",)),
    "COMPRAS": ("Compras e portal do solicitante", ("S:COMPRAS", "R:POR_")),
    "ESTOQUE": ("Estoque e logística", ("S:ESTOQUE",)),
    "FISCAL": ("Fiscal", ("S:FISCAL",)),
    "FINANCEIRO": ("Financeiro, tesouraria e cobrança", ("S:FINANCEIRO",)),
    "CONTABIL": ("Contábil e controladoria", ("S:CONTABIL",)),
    "PATRIMONIO": ("Patrimônio", ("S:PATRIMONIO",)),
    "RH": ("RH e folha", ("S:RH",)),
    "QUALIDADE": ("Qualidade", ("S:QUALIDADE",)),
    "PROJETOS": ("Projetos e obras", ("S:PROJETOS",)),
    "PRODUCAO": ("Produção e MRP", ("S:PRODUCAO",)),
    "MANUTENCAO": ("Manutenção e facilities", ("S:MANUTENCAO",)),
    "JURIDICO": ("Contratos e jurídico", ("S:JURIDICO",)),
    "CORPORATIVO": ("Administração corporativa", ("R:CORP_",)),
    "WORKFLOW": ("Workflow e aprovações", ("R:WKF_",)),
    "PLATAFORMA": ("Plataforma (parâmetros, regras e tabelas)", ("R:PLT_",)),
    "DOCUMENTOS": ("Documentos", ("R:DOC_",)),
    "LGPD": ("LGPD e compliance", ("R:LGPD_",)),
    "ADMINISTRACAO": ("Administração técnica", ("R:ADM_",)),
    "INTEGRACOES": ("Integrações e importações", ("R:INT_", "R:INTEGRACOES", "R:IMP_")),
    "BI": ("BI", ("R:BI_",)),
    "ANALISE": ("Análise (consultas, cubos e Atlas)", ("R:CONSULTAS_SQL", "R:CUBOS", "R:ATLAS")),
    "SEGURANCA": ("Segurança (perfis e governança de acessos)", ("R:SEG_",)),
    "VISOES": ("Segurança — visões seguras", ("SEG",)),
}

# pacote do modelo (app.modules.<pacote>) -> módulo
PACOTE_MODULO = {
    "core": "NUCLEO", "cadastros": "CADASTROS", "comercial": "COMERCIAL", "formalizacao": "COMERCIAL",
    "servicos": "COMERCIAL", "portal_cliente": "COMERCIAL", "compras": "COMPRAS", "portal_fornecedor": "COMPRAS",
    "portal": "COMPRAS", "estoque": "ESTOQUE", "logistica": "ESTOQUE", "fiscal": "FISCAL",
    "financeiro": "FINANCEIRO", "financeiro_gestao": "FINANCEIRO", "tesouraria": "FINANCEIRO",
    "bancario": "FINANCEIRO", "cobranca": "FINANCEIRO", "contabil": "CONTABIL", "controladoria": "CONTABIL",
    "patrimonio": "PATRIMONIO", "folha": "RH", "qualidade": "QUALIDADE", "projetos": "PROJETOS",
    "producao": "PRODUCAO", "manutencao": "MANUTENCAO", "contratos": "JURIDICO", "corporativo": "CORPORATIVO",
    "workflow": "WORKFLOW", "plataforma": "PLATAFORMA", "documentos": "DOCUMENTOS", "lgpd": "LGPD",
    "administracao": "ADMINISTRACAO", "integracoes": "INTEGRACOES", "importacao": "INTEGRACOES", "bi": "BI",
    "consultas": "ANALISE", "atlas": "ANALISE", "seguranca": "SEGURANCA",
}
# prefixo do nome da tabela -> módulo (tabelas sem modelo mapeado)
PREFIXO_MODULO = {
    "cad": "CADASTROS", "crm": "COMERCIAL", "cml": "COMERCIAL", "srv": "COMERCIAL", "ptl": "COMERCIAL",
    "cmp": "COMPRAS", "por": "COMPRAS", "est": "ESTOQUE", "log": "ESTOQUE", "fis": "FISCAL", "fg": "FINANCEIRO",
    "tes": "FINANCEIRO", "ban": "FINANCEIRO", "cob": "FINANCEIRO", "ctb": "CONTABIL", "ctl": "CONTABIL",
    "pat": "PATRIMONIO", "rh": "RH", "qua": "QUALIDADE", "prj": "PROJETOS", "prd": "PRODUCAO", "man": "MANUTENCAO",
    "ctr": "JURIDICO", "jur": "JURIDICO", "corp": "CORPORATIVO", "wkf": "WORKFLOW", "plt": "PLATAFORMA",
    "doc": "DOCUMENTOS", "lgpd": "LGPD", "adm": "ADMINISTRACAO", "int": "INTEGRACOES", "imp": "INTEGRACOES",
    "bi": "BI", "seg": "SEGURANCA",
}

# claude-2 — módulos que ficaram fora do dicionário (as tabelas caíam em "Análise" ou num prefixo errado: int_ é
# inteligência, não integrações). Cada módulo só aparece para quem tem permissão no sistema correspondente.
MODULOS.update({
    "MARKETING": ("Marketing, showroom e expansão", ("S:EXPANSAO",)),
    "ENGENHARIA": ("Engenharia (projetos executivos e obras)", ("S:ENGENHARIA",)),
    "INTELIGENCIA": ("Inteligência (compromissos, riscos e promessas)", ("S:INTELIGENCIA",)),
    "MOVIMENTOS": ("Movimentos (pedidos e notas de venda e compra)", ("S:COMERCIAL", "S:COMPRAS", "S:ESTOQUE", "S:FISCAL")),
})
PACOTE_MODULO.update({"expansao": "MARKETING", "engenharia": "ENGENHARIA", "inteligencia": "INTELIGENCIA",
                      "desenvolvimento": "RH", "movimentos": "MOVIMENTOS"})
PREFIXO_MODULO.update({"exp": "MARKETING", "eng": "ENGENHARIA"})

# ---- Descrições curadas --------------------------------------------------------------------------
TABELAS_DESC = {
    "coligadas": "Empresas (coligadas): pessoa jurídica que agrupa filiais, plano de contas e acessos.",
    "filiais": "Filiais (estabelecimentos com CNPJ próprio) de cada empresa.",
    "parceiros": "Clientes e fornecedores (cadastro único de pessoas físicas e jurídicas).",
    "produtos": "Produtos e serviços (código, descrição, unidade, NCM, preço e custo).",
    "titulos": "Títulos financeiros a receber e a pagar (uma linha por parcela).",
    "baixas": "Baixas (pagamentos e recebimentos) dos títulos.",
    "movimentos": "Movimentos: pedidos, notas de venda e compra, transferências e ajustes de estoque.",
    "movimento_itens": "Itens dos movimentos (produto, quantidade, preço e impostos).",
    "plano_contas": "Plano de contas contábil da empresa.",
    "lancamentos_contabeis": "Lançamentos contábeis (cabeçalho). Os valores ficam nas partidas.",
    "partidas_contabeis": "Partidas (débitos e créditos) dos lançamentos contábeis.",
    "centros_custo": "Centros de custo da empresa.",
    "funcionarios": "Funcionários (cadastro da folha).",
    "srv_chamados": "Chamados de assistência técnica e atendimento.",
    "ctr_contratos": "Contratos (minuta, aprovação, assinatura, vigência e faturamento recorrente).",
    "crm_oportunidades": "Oportunidades de venda do CRM (funil por estágio).",
    "saldos_estoque": "Saldo atual de cada produto por local de estoque.",
    "est_lotes": "Lotes de produtos (validade, fornecedor e situação).",
    "locais_estoque": "Locais (depósitos) de estoque.",
    "naturezas_financeiras": "Naturezas financeiras (classificação de receitas e despesas).",
    "contas_bancarias": "Contas bancárias e caixas.",
    "tipos_movimento": "Tipos de movimento (pedido de venda, nota de compra, transferência...).",
    "vendedores": "Vendedores.",
}

COLUNAS_GENERICAS = {
    "id": "Identificador (chave primária)",
    "coligada_id": "Empresa (coligadas.id)",
    "filial_id": "Filial (filiais.id)",
    "parceiro_id": "Cliente ou fornecedor (parceiros.id)",
    "cliente_id": "Cliente (parceiros.id)",
    "fornecedor_id": "Fornecedor (parceiros.id)",
    "produto_id": "Produto (produtos.id)",
    "movimento_id": "Movimento (movimentos.id)",
    "titulo_id": "Título (titulos.id)",
    "usuario_id": "Usuário (vw_usuarios.id)",
    "vendedor_id": "Vendedor (vendedores.id)",
    "local_id": "Local de estoque (locais_estoque.id)",
    "natureza_id": "Natureza financeira (naturezas_financeiras.id)",
    "centro_custo_id": "Centro de custo (centros_custo.id)",
    "conta_bancaria_id": "Conta bancária ou caixa (contas_bancarias.id)",
    "criado_em": "Data e hora da inclusão",
    "atualizado_em": "Data e hora da última alteração",
    "codigo": "Código",
    "descricao": "Descrição",
    "nome": "Nome",
    "ativo": "Ativo (sim/não)",
    "ativa": "Ativa (sim/não)",
    "status": "Situação",
    "estado": "Situação no fluxo",
    "observacao": "Observação",
    "historico": "Histórico",
    "numero": "Número",
    "data": "Data",
    "valor": "Valor",
    "cnpj": "CNPJ (só números)",
    "uf": "UF",
    "email": "E-mail",
    "telefone": "Telefone",
}

COLUNAS_DESC: dict[str, dict[str, str]] = {
    "coligadas": {"codigo": "Código da empresa", "razao_social": "Razão social", "nome_fantasia": "Nome fantasia",
                  "cnpj": "CNPJ da empresa (só números)", "ativa": "Empresa ativa"},
    "filiais": {"coligada_id": "Empresa da filial (coligadas.id)", "codigo": "Código da filial na empresa",
                "razao_social": "Razão social da filial", "cnpj": "CNPJ do estabelecimento",
                "cidade": "Cidade", "uf": "UF", "crt": "Regime tributário da NF-e (1 Simples, 3 Normal)",
                "ativa": "Filial ativa"},
    "parceiros": {"coligada_id": "Empresa dona do cadastro (vazio = compartilhado)",
                  "tipo_pessoa": "Tipo de pessoa: F física, J jurídica", "cpf_cnpj": "CPF ou CNPJ (só números)",
                  "nome": "Nome ou razão social", "nome_fantasia": "Nome fantasia",
                  "eh_cliente": "É cliente", "eh_fornecedor": "É fornecedor",
                  "limite_credito": "Limite de crédito", "bloqueado": "Bloqueado para vendas",
                  "cidade": "Cidade", "uf": "UF", "grupo_id": "Grupo de parceiro (grupos_parceiro.id)",
                  "regiao_id": "Região (regioes.id)"},
    "produtos": {"codigo": "Código do produto", "descricao": "Descrição do produto",
                 "tipo": "PRODUTO ou SERVICO", "unidade": "Unidade de medida", "ncm": "NCM (classificação fiscal)",
                 "preco_venda": "Preço de venda", "custo": "Último custo de compra",
                 "controla_estoque": "Controla estoque", "estoque_minimo": "Estoque mínimo",
                 "grupo_id": "Grupo de estoque (grupos_estoque.id)"},
    "titulos": {"filial_id": "Filial do título (filiais.id)", "tipo": "RECEBER ou PAGAR",
                "numero": "Número do documento", "parcela": "Número da parcela",
                "parceiro_id": "Cliente ou fornecedor (parceiros.id)", "emissao": "Data de emissão",
                "vencimento": "Data de vencimento", "data_baixa": "Data da última baixa (quando quitado)",
                "valor": "Valor original", "saldo": "Saldo em aberto", "valor_baixado": "Valor já baixado",
                "status": "Situação: ABERTO, PARCIAL, BAIXADO, CANCELADO...",
                "natureza_id": "Natureza financeira (naturezas_financeiras.id)",
                "centro_custo_id": "Centro de custo (centros_custo.id)",
                "origem": "Origem: MANUAL, MOVIMENTO, ACORDO, IMPORTACAO", "origem_id": "Id do documento de origem"},
    "baixas": {"titulo_id": "Título baixado (titulos.id)", "data": "Data do pagamento ou recebimento",
               "valor": "Principal abatido do saldo", "juros": "Juros", "multa": "Multa", "desconto": "Desconto",
               "valor_movimento": "Valor movimentado (valor + juros + multa - desconto)",
               "conta_bancaria_id": "Conta ou caixa da baixa (contas_bancarias.id)",
               "forma_pagamento": "Forma de pagamento", "estornada": "Baixa estornada"},
    "movimentos": {"filial_id": "Filial (filiais.id)", "tipo_id": "Tipo de movimento (tipos_movimento.id)",
                   "numero": "Número do documento", "serie": "Série", "data_emissao": "Data de emissão",
                   "parceiro_id": "Cliente ou fornecedor (parceiros.id)", "status": "Situação do movimento",
                   "valor_produtos": "Total dos produtos", "valor_total": "Valor total do documento",
                   "chave_acesso": "Chave de acesso da NF-e"},
    "movimento_itens": {"movimento_id": "Movimento (movimentos.id)", "item": "Número do item",
                        "produto_id": "Produto (produtos.id)", "quantidade": "Quantidade",
                        "preco_unitario": "Preço unitário", "valor_bruto": "Valor bruto (quantidade × preço)",
                        "valor_desconto": "Desconto", "cfop": "CFOP"},
    "plano_contas": {"codigo": "Código da conta (ex.: 1.1.01.001)", "descricao": "Nome da conta",
                     "tipo": "SINTETICA ou ANALITICA", "natureza": "DEVEDORA ou CREDORA",
                     "grupo": "Grupo (ativo, passivo, receita...)", "grupo_dre": "Linha da DRE"},
    "lancamentos_contabeis": {"numero": "Número do lançamento", "data": "Data do lançamento",
                              "historico": "Histórico", "origem": "Origem: MANUAL, MOVIMENTO, BAIXA, FOLHA...",
                              "estornado": "Lançamento estornado"},
    "partidas_contabeis": {"lancamento_id": "Lançamento (lancamentos_contabeis.id)",
                           "conta_id": "Conta contábil (plano_contas.id)", "tipo": "D débito, C crédito",
                           "valor": "Valor da partida", "centro_custo_id": "Centro de custo (centros_custo.id)"},
    "funcionarios": {"filial_id": "Filial de lotação (filiais.id)", "matricula": "Matrícula",
                     "nome": "Nome do funcionário", "data_admissao": "Data de admissão",
                     "cargo_id": "Cargo (cargos.id)", "departamento_id": "Departamento (departamentos.id)",
                     "salario": "Salário (mensal ou valor-hora)", "situacao": "ATIVO ou DEMITIDO",
                     "data_demissao": "Data de demissão"},
    "srv_chamados": {"numero": "Número do chamado", "cliente_id": "Cliente (parceiros.id)",
                     "assunto": "Assunto", "prioridade": "Prioridade", "estado": "Situação do chamado",
                     "aberto_em": "Aberto em", "resolvido_em": "Resolvido em",
                     "responsavel_id": "Responsável (vw_usuarios.id)"},
    "ctr_contratos": {"numero_interno": "Número interno do contrato", "objeto": "Objeto do contrato",
                      "contraparte_id": "Contraparte (parceiros.id)", "natureza": "RECEITA, DESPESA ou SEM_VALOR",
                      "vigencia_inicio": "Início da vigência", "vigencia_fim": "Fim da vigência",
                      "valor_atual": "Valor atual (após aditivos e reajustes)", "estado": "Situação do contrato"},
    "crm_oportunidades": {"titulo": "Título da oportunidade", "cliente_id": "Cliente (parceiros.id)",
                          "estagio_id": "Estágio do funil (crm_estagios.id)",
                          "valor_estimado": "Valor estimado", "probabilidade": "Probabilidade de ganho (%)",
                          "data_fechamento_prevista": "Previsão de fechamento",
                          "estado": "ABERTA, GANHA ou PERDIDA"},
    "saldos_estoque": {"produto_id": "Produto (produtos.id)", "local_id": "Local de estoque (locais_estoque.id)",
                       "quantidade": "Quantidade em estoque", "custo_medio": "Custo médio unitário"},
    "est_lotes": {"numero": "Número do lote", "data_fabricacao": "Data de fabricação",
                  "data_validade": "Data de validade", "fornecedor_id": "Fornecedor (parceiros.id)",
                  "status": "LIBERADO, QUARENTENA, BLOQUEADO ou REJEITADO"},
}

_ACENTOS = {
    "previsao": "previsão", "emissao": "emissão", "descricao": "descrição", "codigo": "código", "numero": "número",
    "razao": "razão", "situacao": "situação", "observacao": "observação", "historico": "histórico",
    "credito": "crédito", "debito": "débito", "inicio": "início", "referencia": "referência",
    "conclusao": "conclusão", "aprovacao": "aprovação", "versao": "versão", "periodo": "período", "saida": "saída",
    "endereco": "endereço", "transferencia": "transferência", "cotacao": "cotação", "comissao": "comissão",
    "unitario": "unitário", "liquido": "líquido", "minimo": "mínimo", "maximo": "máximo", "aliq": "alíquota",
    "responsavel": "responsável", "usuario": "usuário", "usuarios": "usuários", "orcamento": "orçamento",
    "servico": "serviço", "servicos": "serviços", "preco": "preço", "ultimo": "último", "ultima": "última",
    "medio": "médio", "media": "média", "contabil": "contábil", "contabeis": "contábeis", "fiscal": "fiscal",
    "titulo": "título", "titulos": "títulos", "estagio": "estágio", "relatorio": "relatório", "analise": "análise",
    "agencia": "agência", "inscricao": "inscrição", "regiao": "região", "condicao": "condição",
    "condicoes": "condições", "obrigacao": "obrigação", "obrigacoes": "obrigações", "aquisicao": "aquisição",
    "depreciacao": "depreciação", "apuracao": "apuração", "solicitacao": "solicitação", "requisicao": "requisição",
    "requisicoes": "requisições", "manutencao": "manutenção", "producao": "produção", "inspecao": "inspeção",
    "operacao": "operação", "operacoes": "operações", "integracao": "integração", "importacao": "importação",
    "movimentacao": "movimentação", "rescisao": "rescisão", "ferias": "férias", "salario": "salário",
    "funcionario": "funcionário", "funcionarios": "funcionários", "cartao": "cartão", "cambio": "câmbio",
    "proximo": "próximo", "logistica": "logística", "veiculo": "veículo", "numeros": "números",
    "frequencia": "frequência", "vigencia": "vigência", "tributacao": "tributação", "aliquota": "alíquota",
    "parametro": "parâmetro", "parametros": "parâmetros", "indice": "índice", "indices": "índices",
}


def humanizar(nome: str) -> str:
    partes = [p for p in nome.split("_") if p]
    if partes and partes[-1] == "id" and len(partes) > 1:
        partes = partes[:-1]
    texto = " ".join(_ACENTOS.get(p, p) for p in partes)
    return texto[:1].upper() + texto[1:] if texto else nome


# ---- Comentários nos modelos ---------------------------------------------------------------------

_ATRIBUTO = re.compile(r"^\s{4}(\w+)\s*:\s*Mapped\[")
_COMENTARIO_FINAL = re.compile(r"\s{2}#\s?(.+)$")
_IGNORAR = ("noqa", "type:", "claude", "lane ")


@functools.cache
def _comentarios_do_arquivo(caminho: str) -> dict[tuple[str, str], str]:
    """(classe, atributo) -> comentário da linha (ou da linha de comentário logo acima)."""
    saida: dict[tuple[str, str], str] = {}
    try:
        linhas = Path(caminho).read_text(encoding="utf-8").splitlines()
    except OSError:
        return saida
    classe, acima = None, []
    for linha in linhas:
        m = re.match(r"^class (\w+)\b", linha)
        if m:
            classe, acima = m.group(1), []
            continue
        if classe is None:
            continue
        despida = linha.strip()
        if despida.startswith("#"):
            acima.append(despida.lstrip("#").strip())
            continue
        m = _ATRIBUTO.match(linha)
        if m:
            comentario = ""
            final = _COMENTARIO_FINAL.search(linha)
            if final and not final.group(1).lower().startswith(_IGNORAR):
                comentario = final.group(1).strip()
            elif acima and not acima[-1].lower().startswith(_IGNORAR):
                comentario = acima[-1]
            if comentario:
                saida[(classe, m.group(1))] = comentario[:200]
        acima = []
    return saida


def _info_modelos() -> dict[str, dict]:
    """tabela -> {pacote, docstring, comentarios {coluna: texto}}."""
    info: dict[str, dict] = {}
    for mapper in Base.registry.mappers:
        cls = mapper.class_
        tabela = getattr(mapper.local_table, "name", None)
        if not tabela or tabela in info:
            continue
        modulo = cls.__module__
        pacote = modulo.split(".")[2] if modulo.startswith("app.modules.") else modulo.split(".")[-1]
        doc = (cls.__dict__.get("__doc__") or "").strip()
        comentarios: dict[str, str] = {}
        arquivo = getattr(sys.modules.get(modulo), "__file__", None)
        if arquivo:
            por_attr = _comentarios_do_arquivo(arquivo)
            for prop in mapper.column_attrs:
                texto = por_attr.get((cls.__name__, prop.key))
                if texto and prop.columns:
                    comentarios[prop.columns[0].name] = texto
        info[tabela] = {"pacote": pacote, "doc": doc, "comentarios": comentarios}
    return info


def _primeira_frase(doc: str) -> str:
    texto = " ".join(doc.split())
    corte = re.search(r"(?<=[.:])\s", texto)
    texto = texto[:corte.start()] if corte and corte.start() > 20 else texto
    return texto[:220]


def _tipo(coluna) -> str:
    try:
        return str(coluna.type)
    except Exception:  # noqa: BLE001 - tipo sem compilação genérica
        return type(coluna.type).__name__.upper()


def _modulo_da_tabela(nome: str, pacote: str | None) -> str:
    if pacote in PACOTE_MODULO:
        return PACOTE_MODULO[pacote]
    return PREFIXO_MODULO.get(nome.split("_")[0], "NUCLEO" if pacote == "core" else "ANALISE")


@functools.cache
def catalogo() -> dict[str, dict]:
    """Catálogo completo (sem filtro de usuário): tabelas permitidas em geral + visões seguras."""
    protegidas = tabelas_protegidas()
    info = _info_modelos()
    tabelas: dict[str, dict] = {}
    for t in sorted(Base.metadata.tables.values(), key=lambda t: t.name):
        if t.name in protegidas or t.name.startswith("dic_"):  # dic_*: consultado pelas visões vw_dicionario_*
            continue
        meta = info.get(t.name, {"pacote": None, "doc": "", "comentarios": {}})
        curadas = COLUNAS_DESC.get(t.name, {})
        colunas = []
        for c in t.columns:
            if COLUNA_SENSIVEL.match(c.name):
                continue
            fk = next(iter(c.foreign_keys), None)
            alvo = f"{fk.column.table.name}.{fk.column.name}" if fk is not None else None
            if c.name in curadas:
                desc = curadas[c.name]
            elif c.comment:
                desc = c.comment
            else:
                base = COLUNAS_GENERICAS.get(c.name) or (f"{humanizar(c.name)} ({alvo})" if alvo else humanizar(c.name))
                comentario = meta["comentarios"].get(c.name)
                desc = f"{base} — {comentario}" if comentario else base
            colunas.append({"nome": c.name, "tipo": _tipo(c), "nulo": bool(c.nullable), "descricao": desc})
        relacoes = []
        for fk in sorted(t.foreign_keys, key=lambda f: f.parent.name):
            destino, col_destino = fk.column.table.name, fk.column.name
            if destino == "usuarios":  # a tabela é protegida: o caminho seguro é a visão
                destino = "vw_usuarios"
            elif destino in protegidas:
                continue
            relacoes.append({"coluna": fk.parent.name, "tabela": destino, "coluna_destino": col_destino})
        tabelas[t.name] = {
            "nome": t.name, "visao": False, "modulo": _modulo_da_tabela(t.name, meta["pacote"]),
            "descricao": TABELAS_DESC.get(t.name) or t.comment or _primeira_frase(meta["doc"]) or humanizar(t.name),
            "colunas": colunas, "relacoes": relacoes,
        }
    for nome, (descricao, _, colunas_visao, relacoes_visao) in VISOES.items():
        tabelas[nome] = _entrada_visao(nome, "VISOES", descricao, colunas_visao, relacoes_visao)
    for nome, (descricao, _, colunas_visao, relacoes_visao) in VISOES_DICIONARIO.items():
        tabelas[nome] = _entrada_visao(nome, "ANALISE", descricao, colunas_visao, relacoes_visao)
    return tabelas


def _entrada_visao(nome: str, modulo: str, descricao: str, colunas_visao: dict, relacoes_visao: dict) -> dict:
    """Entrada do catálogo para uma visão: tipo e nulidade vêm da coluna de origem."""
    colunas = []
    for col, (desc, origem) in colunas_visao.items():
        tab, _, c = origem.partition(".")
        base = Base.metadata.tables.get(tab)
        coluna_base = base.columns.get(c) if base is not None else None
        colunas.append({"nome": col, "tipo": _tipo(coluna_base) if coluna_base is not None else "",
                        "nulo": bool(coluna_base.nullable) if coluna_base is not None else True,
                        "descricao": desc})
    relacoes = [{"coluna": col, "tabela": alvo.partition(".")[0], "coluna_destino": alvo.partition(".")[2]}
                for col, alvo in relacoes_visao.items()]
    return {"nome": nome, "visao": True, "modulo": modulo, "descricao": descricao,
            "colunas": colunas, "relacoes": relacoes}


# ---- Tabelas reais do dicionário (dic_tabelas / dic_colunas) -----------------------------------------

def _registros_aprox(conn, nomes: list[str]) -> dict[str, int | None]:
    """PostgreSQL: estimativa do planejador (pg_class.reltuples) lida aqui, pelo usuário principal — o usuário de
    consulta só lê o resultado gravado. SQLite: contagem exata (bases pequenas de teste)."""
    if conn.dialect.name == "postgresql":
        try:
            with conn.begin_nested():
                linhas = conn.execute(text(
                    "SELECT relname, reltuples::bigint FROM pg_class "
                    "WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace")).all()
            return {n: (int(r) if r is not None and r >= 0 else None) for n, r in linhas}
        except Exception:  # noqa: BLE001
            return {}
    saida: dict[str, int | None] = {}
    for nome in nomes:
        try:
            saida[nome] = conn.exec_driver_sql(f'SELECT COUNT(*) FROM "{nome}"').scalar()
        except Exception:  # noqa: BLE001 - tabela ainda não criada
            saida[nome] = None
    return saida


def regenerar(conn) -> int:
    """Regrava `dic_tabelas`/`dic_colunas` a partir do catálogo (sem tabelas protegidas, catálogos do banco,
    colunas sensíveis nem as visões de segurança). Devolve a quantidade de tabelas gravadas."""
    from app.modules.consultas.models import DicColuna, DicTabela
    try:
        entradas = [t for t in catalogo().values() if t["modulo"] != "VISOES"]
        contagem = _registros_aprox(conn, [t["nome"] for t in entradas if not t["visao"]])
        linhas_t, linhas_c = [], []
        for t in entradas:
            linhas_t.append({"tabela": t["nome"], "modulo": t["modulo"], "descricao": t["descricao"][:500],
                             "colunas": len(t["colunas"]), "visao": t["visao"],
                             "registros_aprox": None if t["visao"] else contagem.get(t["nome"])})
            refs = {r["coluna"]: f"{r['tabela']}.{r['coluna_destino']}" for r in t["relacoes"]}
            for i, c in enumerate(t["colunas"], 1):
                linhas_c.append({"tabela": t["nome"], "ordem": i, "coluna": c["nome"], "tipo": c["tipo"][:60],
                                 "aceita_nulo": c["nulo"], "descricao": c["descricao"][:500],
                                 "referencia": refs.get(c["nome"])})

        def gravar():
            conn.execute(DicColuna.__table__.delete())
            conn.execute(DicTabela.__table__.delete())
            if linhas_t:
                conn.execute(DicTabela.__table__.insert(), linhas_t)
            if linhas_c:
                conn.execute(DicColuna.__table__.insert(), linhas_c)

        if conn.dialect.name == "postgresql":
            with conn.begin_nested():
                gravar()
        else:
            gravar()
        return len(linhas_t)
    except Exception as exc:  # noqa: BLE001 - o dicionário nunca impede a subida
        import logging
        logging.getLogger(__name__).warning("Dicionário de dados não regenerado: %s", exc)
        return 0


# ---- Filtro por usuário --------------------------------------------------------------------------

def pode_consultar_seguranca(ctx) -> bool:
    return ctx.pode("SEG_USUARIOS", "consultar") or ctx.pode("CONSULTAS_SEGURANCA", "consultar")


def visoes_permitidas(ctx) -> frozenset[str]:
    return frozenset(VISOES) if pode_consultar_seguranca(ctx) else frozenset()


def _modulos_ativos(db: Session, coligada_id: int) -> set[str] | None:
    """Sistemas ativos na coligada, se a funcionalidade `coligada_modulos` existir; None quando não existe."""
    try:
        if not sa_inspect(db.get_bind()).has_table("coligada_modulos"):
            return None
        linhas = db.execute(text("SELECT * FROM coligada_modulos WHERE coligada_id = :c"),
                            {"c": coligada_id}).mappings().all()
    except Exception:  # noqa: BLE001 - estrutura desconhecida: não filtra
        return None
    if not linhas:
        return None
    ativos = set()
    for linha in linhas:
        sistema = linha.get("sistema") or linha.get("modulo")
        if sistema and linha.get("ativo", True) not in (False, 0):
            ativos.add(str(sistema).upper())
    return ativos


def modulos_permitidos(ctx, db: Session | None = None) -> set[str]:
    admin = ctx.usuario.admin
    # claude-2 — 07/12/2026: o acesso que todo colaborador tem (pedir a um setor, portal do TI) não abre as tabelas
    # do módulo; só conta o que vem de perfil além disso.
    from app.modules.seguranca.service import ACESSO_DE_TODOS
    com_acesso = {r for r, acoes in ctx.perms.items() if acoes and not set(acoes) <= set(ACESSO_DE_TODOS.get(r, ()))}
    ativos = _modulos_ativos(db, ctx.coligada.id) if db is not None else None
    saida = set()
    for chave, (_, regras) in MODULOS.items():
        ok = False
        for regra in regras:
            if regra == "*":
                ok = True
            elif regra == "SEG":
                ok = pode_consultar_seguranca(ctx)
            elif regra.startswith("S:"):
                sistema = regra[2:]
                ok = admin or sistema in ctx.supervisor or any(
                    RECURSOS.get(r, ("",))[0] == sistema for r in com_acesso)
                if ok and ativos is not None and sistema not in ativos:
                    ok = False
            elif regra.startswith("R:"):
                ok = admin or any(r.startswith(regra[2:]) for r in com_acesso)
            if ok:
                break
        if ok:
            saida.add(chave)
    return saida


def tabelas_permitidas(ctx, db: Session | None = None) -> dict[str, dict]:
    modulos = modulos_permitidos(ctx, db)
    return {n: t for n, t in catalogo().items() if t["modulo"] in modulos}


def dicionario(ctx, db: Session) -> dict:
    permitidas = tabelas_permitidas(ctx, db)
    por_modulo: dict[str, list] = {}
    for t in permitidas.values():
        relacoes = [r for r in t["relacoes"] if r["tabela"] in permitidas]
        por_modulo.setdefault(t["modulo"], []).append({**t, "relacoes": relacoes})
    ordem = list(MODULOS)
    return {
        "visoes_seguras": pode_consultar_seguranca(ctx),
        "total_tabelas": len(permitidas),
        "modulos": [{"chave": m, "nome": MODULOS[m][0], "tabelas": por_modulo[m]}
                    for m in ordem if m in por_modulo],
    }


# ---- Montar JOIN ---------------------------------------------------------------------------------

def _arestas(permitidas: dict[str, dict]) -> dict[str, list[tuple]]:
    """tabela -> [(vizinha, coluna_local, coluna_vizinha, sai_daqui, obrigatoria)] nos dois sentidos."""
    arestas: dict[str, list[tuple]] = {}
    for nome, t in permitidas.items():
        nulos = {c["nome"]: c["nulo"] for c in t["colunas"]}
        for r in t["relacoes"]:
            if r["tabela"] not in permitidas or r["tabela"] == nome:
                continue
            obrigatoria = not nulos.get(r["coluna"], True)
            arestas.setdefault(nome, []).append((r["tabela"], r["coluna"], r["coluna_destino"], True, obrigatoria))
            arestas.setdefault(r["tabela"], []).append((nome, r["coluna_destino"], r["coluna"], False, obrigatoria))
    return arestas


def _clausula(origem: str, passos: list[tuple]) -> str:
    linhas, atual = [], origem
    for vizinha, col_local, col_vizinha, _, _ in passos:
        linhas.append(f"JOIN {vizinha} ON {vizinha}.{col_vizinha} = {atual}.{col_local}")
        atual = vizinha
    return "\n".join(linhas)


def juncao(ctx, db: Session, de: str, para: str) -> dict:
    de, para = (de or "").strip().lower(), (para or "").strip().lower()
    permitidas = tabelas_permitidas(ctx, db)
    for nome in (de, para):
        if nome not in permitidas:
            raise RegraNegocio(f"Tabela não permitida ou inexistente: {nome or '(vazia)'}")
    if de == para:
        raise RegraNegocio("Escolha duas tabelas diferentes")
    arestas = _arestas(permitidas)
    caminhos: list[list[tuple]] = [[a] for a in arestas.get(de, []) if a[0] == para]
    if not caminhos:
        for a in arestas.get(de, []):
            meio = a[0]
            if meio in (de, para):
                continue
            caminhos += [[a, b] for b in arestas.get(meio, []) if b[0] == para]
    if not caminhos:
        raise RegraNegocio(f"Não há caminho de chave estrangeira entre {de} e {para} (direto ou por uma tabela)")

    def peso(caminho):  # menos saltos; prefere seguir FKs de saída (não multiplica linhas) e obrigatórias
        return (len(caminho), -sum(p[3] for p in caminho), -sum(p[4] for p in caminho), [p[0] for p in caminho],
                [p[1] for p in caminho])

    caminhos.sort(key=peso)
    melhor = caminhos[0]
    alternativas = []
    for c in caminhos[1:]:
        clausula = _clausula(de, c)
        if clausula not in alternativas and clausula != _clausula(de, melhor):
            alternativas.append(clausula)
    return {"de": de, "para": para, "caminho": [de] + [p[0] for p in melhor],
            "clausula": _clausula(de, melhor), "sql": f"FROM {de}\n{_clausula(de, melhor)}",
            "alternativas": alternativas[:5]}
