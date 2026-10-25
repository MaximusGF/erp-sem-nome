"""Catálogo de recursos (menus) por sistema e as ações que cada um admite.

Equivale à árvore de "Acesso a Menus" dos perfis do RM: cada perfil pertence a um sistema
e concede, para cada recurso desse sistema, um subconjunto das ações listadas.
"""
CRUD = ("consultar", "incluir", "alterar", "excluir")
MOV = CRUD + ("aprovar", "reabrir", "concluir", "faturar", "encerrar", "devolver", "cancelar")

SISTEMAS = {
    "GLOBAIS": "Serviços globais",
    "CADASTROS": "Cadastros",
    "COMERCIAL": "Comercial / Vendas",
    "COMPRAS": "Compras",
    "ESTOQUE": "Estoque",
    "FISCAL": "Fiscal",
    "FINANCEIRO": "Financeiro",
    "CONTABIL": "Contábil",
    "PATRIMONIO": "Patrimônio",
    "RH": "RH / Folha",
}

# recurso: (sistema, descrição, ações)
RECURSOS: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "PAINEL": ("GLOBAIS", "Painel inicial", ("consultar",)),
    "SEG_USUARIOS": ("GLOBAIS", "Usuários e acessos", CRUD),
    "SEG_PERFIS": ("GLOBAIS", "Perfis de acesso", CRUD),
    "SEG_POLITICA": ("GLOBAIS", "Política de senhas", ("consultar", "alterar")),
    "SEG_AUDITORIA": ("GLOBAIS", "Auditoria e log de alterações", ("consultar",)),
    "SEG_SESSOES": ("GLOBAIS", "Usuários conectados", ("consultar", "excluir")),
    "CFG_COLIGADAS": ("GLOBAIS", "Coligadas", CRUD),
    "CFG_FILIAIS": ("GLOBAIS", "Filiais", CRUD),
    "CFG_TIPOS_MOV": ("GLOBAIS", "Tipos de movimento", CRUD),
    # lane A — administração corporativa
    "CORP_GRUPOS": ("GLOBAIS", "Grupo econômico e consolidação do grupo", CRUD),
    "CORP_UNIDADES": ("GLOBAIS", "Unidades de negócio e centros de resultado", CRUD),
    "CORP_MOEDAS": ("GLOBAIS", "Moedas e câmbio", CRUD),
    "CORP_CALENDARIO": ("GLOBAIS", "Calendário corporativo e feriados", CRUD),
    "CORP_SEQUENCIAS": ("GLOBAIS", "Central de sequências e reservas de numeração", CRUD),
    "CORP_POLITICAS": ("GLOBAIS", "Políticas corporativas", CRUD + ("aprovar",)),
    "CORP_ORGANOGRAMA": ("GLOBAIS", "Organograma e hierarquia de chefias", CRUD),
    "CONSULTAS_SQL": ("GLOBAIS", "Consultas SQL", CRUD + ("executar",)),
    "CUBOS": ("GLOBAIS", "Cubos (análise)", CRUD + ("executar",)),
    "RELATORIOS": ("GLOBAIS", "Exportação de relatórios (PDF/Excel)", ("consultar", "exportar")),
    "INTEGRACOES": ("GLOBAIS", "Integrações (fórmula visual) e chaves de API", CRUD + ("executar",)),
    "ATLAS": ("GLOBAIS", "Atlas do ERP (catálogo funcional de telas, campos e regras)",
              ("consultar", "alterar", "exportar")),
    "WKF_PROCESSOS": ("GLOBAIS", "Processos e alçadas de aprovação (workflow)", CRUD),
    "WKF_TAREFAS": ("GLOBAIS", "Central de tarefas e aprovação de documentos",
                    ("consultar", "aprovar", "escalonar")),
    "WKF_DELEGACOES": ("GLOBAIS", "Delegação de aprovação", CRUD),
    "INT_SISTEMAS": ("GLOBAIS", "Sistemas externos, credenciais de API e webhooks", CRUD),
    "INT_MONITOR": ("GLOBAIS", "Monitor de integrações, fila de eventos e reprocessamento",
                    ("consultar", "reprocessar")),
    "IMP_CARGAS": ("GLOBAIS", "Central de importações e migrações",
                   ("consultar", "incluir", "validar", "executar", "reverter", "aprovar")),
    # lane A — plataforma
    "PLT_PARAMETROS": ("GLOBAIS", "Central de parâmetros", ("consultar", "alterar")),
    "PLT_REGRAS": ("GLOBAIS", "Motor de regras de negócio", CRUD),
    "PLT_TABELAS": ("GLOBAIS", "Tabelas de referência", CRUD),
    "PLT_LINHA_TEMPO": ("GLOBAIS", "Linha do tempo dos documentos", ("consultar",)),
    # lane A — conectores de origem e obrigações acessórias
    "IMP_CONECTORES": ("GLOBAIS", "Conectores de importação (banco legado e API) e agendamentos", CRUD + ("executar",)),
    "FIS_OBRIGACOES": ("FISCAL", "Calendário de obrigações acessórias", CRUD),
    "POR_SOLICITACOES": ("GLOBAIS", "Portal do solicitante (compras, despesas, reembolsos)",
                         CRUD + ("enviar", "cancelar", "receber")),

    "CAD_PARCEIROS": ("CADASTROS", "Clientes e fornecedores", CRUD),
    "CAD_PRODUTOS": ("CADASTROS", "Produtos", CRUD),
    "CAD_AUXILIARES": ("CADASTROS", "Cadastros auxiliares (grupos, regiões, condições, naturezas, vendedores)", CRUD),
    # lane A — cadastros mestres
    "CAD_HOMOLOGACAO": ("CADASTROS", "Homologação, documentos e avaliação de fornecedores", CRUD + ("aprovar",)),
    "CAD_CREDITO": ("CADASTROS", "Crédito de clientes: perfil, limites e bloqueios", CRUD),

    "MOV_VENDA": ("COMERCIAL", "Pedidos e notas de venda", MOV),
    "COM_TABELAS": ("COMERCIAL", "Tabelas de preço", CRUD),
    "COM_COMISSOES": ("COMERCIAL", "Comissões de vendedores", ("consultar", "calcular")),
    "CML_ESTRUTURA": ("COMERCIAL", "Marcas, lojas e políticas de comissão do grupo", CRUD),
    "CML_DOSSIES": ("COMERCIAL", "Dossiês de projeto (One Stop Shop)", CRUD),
    "CML_FORMALIZACOES": ("COMERCIAL", "Formalização de vendas",
                          ("consultar", "incluir", "alterar", "enviar", "conferir", "aprovar", "liberar",
                           "revisar", "faturar", "importar", "cancelar")),
    "CML_PENDENCIAS": ("COMERCIAL", "Pendências entre setores da formalização",
                       ("consultar", "incluir", "alterar")),

    "MOV_COMPRA": ("COMPRAS", "Pedidos e notas de compra", MOV),
    "CMP_IMPORTAR_XML": ("COMPRAS", "Importação de XML de NF-e", ("consultar", "importar")),
    "CMP_COTACOES": ("COMPRAS", "Requisições, cotações e ordens de compra",
                     CRUD + ("aprovar", "reabrir", "cancelar", "concluir", "emitir")),
    "CMP_ALCADAS": ("COMPRAS", "Alçadas de aprovação de compras", CRUD),

    "MOV_ESTOQUE": ("ESTOQUE", "Ajustes, transferências e inventário", MOV),
    "EST_CONSULTAS": ("ESTOQUE", "Saldos e kardex", ("consultar",)),
    "EST_LOCAIS": ("ESTOQUE", "Locais de estoque", CRUD),

    "FIS_REGRAS": ("FISCAL", "Regras de tributação e alíquotas", CRUD),
    "FIS_LIVROS": ("FISCAL", "Livros fiscais", ("consultar",)),
    "FIS_APURACAO": ("FISCAL", "Apuração de impostos", ("consultar", "incluir", "excluir", "fechar", "reabrir")),
    "FIS_NFE": ("FISCAL", "NF-e (transmissão, cancelamento, inutilização)",
                ("consultar", "transmitir", "cancelar", "inutilizar")),
    "FIS_CERTIFICADOS": ("FISCAL", "Certificados digitais", ("consultar", "incluir", "excluir")),
    # lane A — fiscal
    "FIS_RETENCOES": ("FISCAL", "Retenções na fonte (IRRF, PCC, INSS, ISS)", CRUD + ("estornar",)),
    "FIS_SPED": ("FISCAL", "SPED (EFD ICMS/IPI, EFD-Contribuições) e EFD-Reinf", ("consultar", "incluir")),
    "FIS_RECEBIDOS": ("FISCAL", "Documentos recebidos (DF-e) e manifestação do destinatário",
                      ("consultar", "incluir")),

    "FIN_TITULOS": ("FINANCEIRO", "Contas a pagar e a receber",
                    ("consultar", "incluir", "alterar", "cancelar", "baixar", "estornar", "importar", "acordo", "aprovar")),
    "FIN_CONTAS": ("FINANCEIRO", "Contas/caixas", CRUD + ("fechar",)),
    # lane A — apuração e conciliação fiscal
    "FIS_REFORMA": ("FISCAL", "Reforma tributária: CBS, IBS e Imposto Seletivo", CRUD),
    "FIS_CONCILIACAO": ("FISCAL", "Créditos, benefícios, conciliações e malha fiscal", ("consultar",)),
    "FIS_ENTRADAS_XML": ("FISCAL", "Fila de XML de entrada e regras por fornecedor", CRUD + ("escriturar",)),
    # lane A — documentos fiscais
    "FIS_NFCE": ("FISCAL", "NFC-e (PDV, contingência e DANFE NFC-e)", CRUD),
    "FIS_NFSE": ("FISCAL", "NFS-e padrão nacional", CRUD),
    "FIS_CTE": ("FISCAL", "CT-e (conhecimento de transporte)", CRUD),
    "FIS_MDFE": ("FISCAL", "MDF-e (manifesto de documentos)", CRUD),
    "FIS_COMPLEMENTAR": ("FISCAL", "NF-e complementar", CRUD),
    "FIS_DEVOLUCOES": ("FISCAL", "Devoluções fiscais", CRUD),
    "FIS_REMESSAS": ("FISCAL", "Controle de remessas e retornos", CRUD),
    # lane A — canais bancários
    "BAN_CANAIS": ("FINANCEIRO", "Canais com o banco: SFTP/VAN, API e Open Finance", CRUD),
    # lane A — tesouraria
    "TES_INDICES": ("FINANCEIRO", "Índices econômicos, empréstimo pós-fixado e reajuste de recorrentes", CRUD),
    "TES_APLICACOES": ("FINANCEIRO", "Aplicações financeiras", CRUD),
    "TES_CAMBIO": ("FINANCEIRO", "Contratos de câmbio e variação cambial", CRUD),
    "TES_INTERCOMPANY": ("FINANCEIRO", "Pagamentos entre coligadas e cash pooling", CRUD),
    "TES_RECEBIVEIS": ("FINANCEIRO", "Cessão e antecipação de recebíveis", CRUD),
    "TES_GARANTIAS": ("FINANCEIRO", "Garantias prestadas e recebidas", CRUD),
    "TES_FECHAMENTO": ("FINANCEIRO", "Fechamento financeiro diário e do período", CRUD + ("reabrir",)),
    "TES_POSICAO": ("FINANCEIRO", "Tesouraria intradia e fluxo projetado", ("consultar",)),
    "TES_REGUA": ("FINANCEIRO", "Régua de cobrança", CRUD),
    "FIN_EXTRATO": ("FINANCEIRO", "Extrato de caixa", ("consultar", "incluir", "estornar", "conciliar", "transferir")),
    "FIN_FLUXO": ("FINANCEIRO", "Fluxo de caixa", ("consultar",)),
    "FIN_PARAMETROS": ("FINANCEIRO", "Parâmetros e tipos de documento", CRUD),
    "BAN_CONVENIOS": ("FINANCEIRO", "Convênios bancários e favorecidos", CRUD + ("aprovar",)),
    "BAN_PAGAMENTOS": ("FINANCEIRO", "Fábrica de pagamentos, remessas e retornos bancários",
                       ("consultar", "incluir", "aprovar", "transmitir", "importar", "cancelar",
                        "conciliar")),
    # lane A — gestão financeira complementar
    "FIN_PROGRAMACAO": ("FINANCEIRO", "Programação de pagamentos", ("consultar", "incluir", "cancelar", "executar")),
    "FIN_COBRANCA": ("FINANCEIRO", "Cobrança e inadimplência", ("consultar", "incluir")),
    "FIN_RECORRENTES": ("FINANCEIRO", "Pagamentos recorrentes", ("consultar", "incluir", "alterar", "gerar")),
    "FIN_EMPRESTIMOS": ("FINANCEIRO", "Empréstimos e financiamentos", ("consultar", "incluir", "cancelar")),
    "FIN_PRESTACAO": ("FINANCEIRO", "Prestação de contas de adiantamentos", ("consultar", "incluir", "aprovar")),
    "FIN_APROVACOES": ("FINANCEIRO", "Aprovação de estornos, acordos e baixas em lote", ("consultar", "aprovar")),
    "COB_CONVENIOS": ("FINANCEIRO", "Convênios de cobrança", CRUD),
    "COB_BOLETOS": ("FINANCEIRO", "Boletos, remessas e retornos de cobrança",
                    ("consultar", "incluir", "cancelar", "transmitir", "importar")),
    "COB_PIX": ("FINANCEIRO", "Cobrança Pix", ("consultar", "incluir", "cancelar", "baixar")),
    "COB_CARTOES": ("FINANCEIRO", "Cartões e adquirentes", ("consultar", "incluir", "alterar", "cancelar", "baixar")),

    "CTB_PLANO": ("CONTABIL", "Plano de contas, centros de custo e históricos", CRUD),
    "CTB_LANCAMENTOS": ("CONTABIL", "Lançamentos contábeis", ("consultar", "incluir", "estornar")),
    "CTB_RELATORIOS": ("CONTABIL", "Balancete, razão, DRE e balanço", ("consultar",)),
    "CTB_PERIODOS": ("CONTABIL", "Períodos e apuração do resultado", ("consultar", "alterar", "apurar")),
    "CTB_PARAMETROS": ("CONTABIL", "Parâmetros e eventos de integração", CRUD),
    "CTB_ORCAMENTO": ("CONTABIL", "Orçamento contábil", ("consultar", "alterar")),
    # lane A — contabilidade avançada
    "CTB_DIMENSOES": ("CONTABIL", "Dimensões livres de análise", CRUD),
    "CTB_RECEITAS": ("CONTABIL", "Reconhecimento de receita (CPC 47)", CRUD),
    # lane A — controladoria
    "CTL_ORCAMENTO": ("CONTABIL", "Orçamento empresarial, propostas, remanejamentos e forecast", CRUD + ("aprovar",)),
    "CTL_CAPEX": ("CONTABIL", "Planejamento de CAPEX", CRUD + ("aprovar",)),
    "CTL_RATEIOS": ("CONTABIL", "Custos e rateios entre centros", CRUD),
    "CTL_INDICADORES": ("CONTABIL", "Metas e indicadores", CRUD),
    # lane D — logística e serviços
    "LOG_FRETES": ("ESTOQUE", "Tabelas de frete e contratação de frete", CRUD + ("aprovar", "cancelar")),
    "LOG_TRANSPORTES": ("ESTOQUE", "Ordens de transporte, roteirização, romaneio, rastreio e consolidação",
                        CRUD + ("aprovar", "despachar", "cancelar")),
    "LOG_ENTREGAS": ("ESTOQUE", "Comprovantes de entrega e ocorrências de transporte", CRUD + ("encerrar",)),
    "LOG_CONTAINERS": ("ESTOQUE", "Containers e cargas internacionais", CRUD),
    "LOG_CUSTOS": ("ESTOQUE", "Fretes e custos logísticos", CRUD + ("aprovar", "cancelar")),
    "LOG_INDICADORES": ("ESTOQUE", "Painel e indicadores de entrega", ("consultar",)),
    "SRV_CATALOGO": ("COMERCIAL", "Catálogo de serviços e checklists", CRUD),
    "SRV_CHAMADOS": ("COMERCIAL", "Chamados de assistência e triagem técnica", CRUD + ("encerrar", "cancelar")),
    "SRV_ORCAMENTOS": ("COMERCIAL", "Orçamentos de serviço", CRUD + ("aprovar", "cancelar")),
    "SRV_ORDENS": ("COMERCIAL", "Ordens de serviço, execução e aceite", CRUD + ("executar", "aprovar", "cancelar")),
    "SRV_AGENDA": ("COMERCIAL", "Técnicos e agenda de visitas", CRUD),
    "SRV_FATURAMENTO": ("COMERCIAL", "Faturamento de serviços", CRUD + ("faturar", "cancelar")),
    "SRV_GARANTIAS": ("COMERCIAL", "Garantias de serviços", CRUD),
    "SRV_SLA": ("COMERCIAL", "Políticas de SLA e escalonamento", CRUD),
    "SRV_PORTAL": ("COMERCIAL", "Portal de atendimento ao cliente", ("consultar", "incluir")),

    "PAT_BENS": ("PATRIMONIO", "Bens patrimoniais", ("consultar", "incluir", "alterar", "baixar", "estornar")),
    "PAT_DEPRECIACAO": ("PATRIMONIO", "Cálculo de depreciação", ("consultar", "calcular", "estornar")),
    "PAT_GRUPOS": ("PATRIMONIO", "Grupos patrimoniais", CRUD),

    "RH_FUNCIONARIOS": ("RH", "Funcionários", CRUD),
    # lane B — governança de pessoas e privacidade
    "DOC_DOCUMENTOS": ("GLOBAIS", "Biblioteca documental, versões e retenção",
                       ("consultar", "incluir", "alterar", "baixar", "aprovar", "gerenciar")),
    "RH_MOVIMENTACOES": ("RH", "Movimentações e histórico funcional",
                         ("consultar", "incluir", "alterar", "aprovar", "executar", "cancelar")),
    "RH_IDENTIDADES": ("RH", "Identidades e desligamento de funcionários",
                      ("consultar", "incluir", "revogar")),
    "LGPD_TRATAMENTOS": ("GLOBAIS", "Inventário de tratamentos de dados",
                         ("consultar", "incluir", "alterar", "ativar")),
    "LGPD_CONSENTIMENTOS": ("GLOBAIS", "Consentimentos de titulares",
                            ("consultar", "incluir", "alterar", "conceder", "revogar")),
    "LGPD_SOLICITACOES": ("GLOBAIS", "Solicitações de titulares",
                          ("consultar", "incluir", "alterar", "triar", "atender")),
    "LGPD_INCIDENTES": ("GLOBAIS", "Incidentes de privacidade",
                        ("consultar", "incluir", "alterar", "conter", "encerrar")),
    "RH_CADASTROS": ("RH", "Cargos, departamentos, eventos e feriados", CRUD),
    "RH_LANCAMENTOS": ("RH", "Lançamentos variáveis", ("consultar", "incluir", "excluir")),
    "RH_FOLHA": ("RH", "Cálculo da folha", ("consultar", "calcular", "fechar", "reabrir")),
    "RH_FERIAS": ("RH", "Férias", ("consultar", "incluir", "cancelar")),
    "RH_RESCISOES": ("RH", "Rescisões", ("consultar", "incluir", "excluir")),
    "RH_TABELAS": ("RH", "Tabelas legais (INSS/IRRF)", ("consultar", "alterar")),
}

RECURSO_MOVIMENTO = {"VENDA": "MOV_VENDA", "COMPRA": "MOV_COMPRA", "ESTOQUE": "MOV_ESTOQUE"}


def recursos_do_sistema(sistema: str) -> dict[str, tuple[str, ...]]:
    return {r: v[2] for r, v in RECURSOS.items() if v[0] == sistema}
