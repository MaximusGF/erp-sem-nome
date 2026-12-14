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
    "QUALIDADE": "Qualidade",  # claude-2
    "PROJETOS": "Projetos e obras",  # claude-2
    "PRODUCAO": "Produção e MRP",  # claude-2
    "MANUTENCAO": "Manutenção e facilities",  # claude-2
}

# recurso: (sistema, descrição, ações)
RECURSOS: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "PAINEL": ("GLOBAIS", "Painel inicial", ("consultar",)),
    "SEG_USUARIOS": ("GLOBAIS", "Usuários e acessos", CRUD),
    "SEG_PERFIS": ("GLOBAIS", "Perfis de acesso", CRUD),
    "SEG_POLITICA": ("GLOBAIS", "Política de senhas", ("consultar", "alterar")),
    "SEG_AUDITORIA": ("GLOBAIS", "Auditoria e log de alterações", ("consultar",)),
    "SEG_VIGILANCIA": ("GLOBAIS", "Vigilância e logs: erros do sistema, IPs bloqueados por enxurrada ou varredura "
                       "('bloquear': bloquear e liberar IPs)", ("consultar", "bloquear")),  # claude-2 — 07/12/2026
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
    "WKF_DELEGACOES": ("GLOBAIS", "Delegação de aprovação", CRUD + ("aprovar",)),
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
    "CAD_CREDITO": ("CADASTROS", "Crédito de clientes: perfil, limites e bloqueios", CRUD + ("aprovar",)),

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
    # lane C — compras
    "CMP_PAINEL": ("COMPRAS", "Painel de compras e metas", ("consultar", "alterar")),
    "CMP_TRIAGEM": ("COMPRAS", "Fila, triagem e consolidação de requisições",
                    ("consultar", "alterar", "triar", "consolidar")),
    "CMP_CATEGORIAS": ("COMPRAS", "Categorias de compra", CRUD),
    "CMP_RFQ": ("COMPRAS", "Solicitação de cotação, propostas, mapa e negociação",
                CRUD + ("enviar", "adjudicar", "negociar", "cancelar")),
    "CMP_CONTRATOS": ("COMPRAS", "Contratos de fornecimento e catálogo",
                      CRUD + ("ativar", "liberar", "reajustar", "encerrar")),
    "CMP_EMERGENCIAIS": ("COMPRAS", "Compras emergenciais", ("consultar", "incluir", "alterar", "aprovar", "emitir")),
    "CMP_ORDENS": ("COMPRAS", "Acompanhamento de OCs, follow-up e custos adicionais",
                   ("consultar", "alterar", "confirmar", "encerrar")),
    "CMP_RECEBIMENTOS": ("COMPRAS", "Conferência de recebimento", ("consultar", "incluir", "aceitar", "estornar")),
    "CMP_NOTAS": ("COMPRAS", "Notas do fornecedor, três vias e divergências",
                  ("consultar", "incluir", "decidir", "liberar", "cancelar")),
    "CMP_DEVOLUCOES": ("COMPRAS", "Devolução ao fornecedor",
                       ("consultar", "incluir", "inspecionar", "autorizar", "expedir", "cancelar")),
    "CMP_HOMOLOGACAO": ("COMPRAS", "Homologação de fornecedores por categoria", CRUD + ("aprovar",)),
    "CMP_AVALIACAO": ("COMPRAS", "Avaliação de fornecedores", CRUD + ("concluir",)),
    "CMP_SAVINGS": ("COMPRAS", "Savings e resultados", ("consultar", "apurar", "validar")),

    "MOV_ESTOQUE": ("ESTOQUE", "Ajustes, transferências e inventário", MOV),
    "EST_CONSULTAS": ("ESTOQUE", "Saldos e kardex", ("consultar",)),
    "EST_LOCAIS": ("ESTOQUE", "Locais de estoque", CRUD),
    # claude-2 — estoque e WMS
    "EST_PAINEL": ("ESTOQUE", "Painel de estoque", ("consultar",)),
    "EST_PARAMETROS": ("ESTOQUE", "Parâmetros do estoque e controles do produto (lote, série, inspeção)",
                       ("consultar", "alterar")),
    "EST_ENDERECOS": ("ESTOQUE", "Endereçamento (posições e zonas)", CRUD + ("bloquear", "movimentar")),
    "EST_LOTES": ("ESTOQUE", "Lotes e rastreabilidade", ("consultar", "incluir", "alterar", "bloquear")),
    "EST_SERIES": ("ESTOQUE", "Números de série", ("consultar", "incluir", "alterar", "bloquear")),
    "EST_RESERVAS": ("ESTOQUE", "Reservas de estoque", ("consultar", "incluir", "alterar", "liberar")),
    "EST_ENTRADAS": ("ESTOQUE", "Entrada de materiais (pré-recebimento e armazenagem)",
                     ("consultar", "incluir", "alterar", "conferir", "armazenar", "cancelar", "estornar")),
    "EST_REQUISICOES": ("ESTOQUE", "Requisição de consumo interno",
                        ("consultar", "incluir", "alterar", "aprovar", "atender", "cancelar", "estornar")),
    "EST_CONFERENCIAS": ("ESTOQUE", "Conferência física cega",
                         ("consultar", "incluir", "contar", "finalizar", "aceitar")),
    "EST_SEPARACAO": ("ESTOQUE", "Separação (picking)", ("consultar", "incluir", "alterar", "separar", "cancelar")),
    "EST_EXPEDICAO": ("ESTOQUE", "Packing e expedição",
                      ("consultar", "incluir", "alterar", "fechar", "expedir", "cancelar")),
    "EST_TRANSFERENCIAS": ("ESTOQUE", "Transferência entre filiais com trânsito",
                           ("consultar", "incluir", "alterar", "autorizar", "expedir", "receber", "cancelar")),
    "EST_INVENTARIO": ("ESTOQUE", "Inventário com contagem e recontagem",
                       ("consultar", "incluir", "alterar", "contar", "encerrar", "cancelar")),
    "EST_AJUSTES": ("ESTOQUE", "Ajuste de inventário", ("consultar", "incluir", "alterar", "aprovar")),
    "EST_QUALIDADE": ("ESTOQUE", "Qualidade de recebimento e quarentena",
                      ("consultar", "incluir", "alterar", "inspecionar", "decidir")),
    "EST_REPOSICAO": ("ESTOQUE", "Reposição (mínimo/máximo e ponto de pedido)",
                      ("consultar", "incluir", "alterar", "calcular", "requisitar")),
    "EST_VALORIZACAO": ("ESTOQUE", "Valorização e reavaliação de custo", ("consultar", "incluir", "alterar", "aprovar")),
    # claude-2 — qualidade
    "QUA_PAINEL": ("QUALIDADE", "Painel da qualidade", ("consultar",)),
    "QUA_PLANOS": ("QUALIDADE", "Plano de controle da qualidade", ("consultar", "incluir", "alterar", "aprovar", "revisar")),
    "QUA_INSPECOES": ("QUALIDADE", "Inspeção em estoque, em processo e final",
                      ("consultar", "incluir", "alterar", "inspecionar", "concluir", "cancelar")),
    "QUA_NC": ("QUALIDADE", "Não conformidades", ("consultar", "incluir", "alterar", "analisar", "encerrar", "cancelar")),
    "QUA_QUARENTENA": ("QUALIDADE", "Quarentena e liberação de lotes",
                       ("consultar", "incluir", "alterar", "decidir", "cancelar")),
    "QUA_CAPA": ("QUALIDADE", "Ação corretiva e preventiva (CAPA)",
                 ("consultar", "incluir", "alterar", "executar", "verificar", "cancelar")),
    "QUA_AUDITORIAS": ("QUALIDADE", "Auditorias internas",
                       ("consultar", "incluir", "alterar", "executar", "concluir", "encerrar", "cancelar")),
    "QUA_HOMOLOGACAO": ("QUALIDADE", "Homologação de fornecedores (qualidade)",
                        ("consultar", "incluir", "alterar", "avaliar", "suspender")),
    "QUA_CALIBRACAO": ("QUALIDADE", "Instrumentos, certificações e calibrações",
                       ("consultar", "incluir", "alterar", "efetivar", "bloquear")),
    "QUA_RECLAMACOES": ("QUALIDADE", "Reclamações de cliente e garantia",
                        ("consultar", "incluir", "alterar", "analisar", "responder", "encerrar", "cancelar")),
    "QUA_INDICADORES": ("QUALIDADE", "Indicadores da qualidade e planos de melhoria",
                        ("consultar", "incluir", "alterar", "apurar")),
    # claude-2 — projetos e obras
    "PRJ_PORTFOLIO": ("PROJETOS", "Portfólio de projetos", ("consultar",)),
    "PRJ_PARAMETROS": ("PROJETOS", "Parâmetros de projetos", ("consultar", "alterar")),
    "PRJ_PROJETOS": ("PROJETOS", "Cadastro do projeto", CRUD + ("iniciar", "suspender", "cancelar")),
    "PRJ_EAP": ("PROJETOS", "Estrutura analítica (EAP)", CRUD + ("executar", "cancelar")),
    "PRJ_CRONOGRAMA": ("PROJETOS", "Cronograma e marcos", ("consultar", "incluir", "alterar", "atingir", "cancelar")),
    "PRJ_ALOCACOES": ("PROJETOS", "Alocação de recursos",
                      ("consultar", "incluir", "alterar", "confirmar", "encerrar", "cancelar")),
    "PRJ_APONTAMENTOS": ("PROJETOS", "Apontamento de horas",
                         ("consultar", "incluir", "alterar", "enviar", "aprovar", "reprovar", "estornar")),
    "PRJ_DESPESAS": ("PROJETOS", "Despesas do projeto", ("consultar", "incluir", "alterar", "aprovar", "lancar", "cancelar")),
    "PRJ_CONSUMOS": ("PROJETOS", "Consumo de material da obra",
                     ("consultar", "incluir", "alterar", "baixar", "estornar", "cancelar")),
    "PRJ_REQUISICOES": ("PROJETOS", "Requisição de compra do projeto", ("consultar", "incluir")),
    "PRJ_MEDICOES": ("PROJETOS", "Medição de obra e contrato",
                     ("consultar", "incluir", "alterar", "enviar", "aprovar", "reprovar", "faturar", "cancelar")),
    "PRJ_MUDANCAS": ("PROJETOS", "Mudança de escopo",
                     ("consultar", "incluir", "alterar", "submeter", "aprovar", "reprovar", "cancelar")),
    "PRJ_RISCOS": ("PROJETOS", "Riscos e impedimentos", ("consultar", "incluir", "alterar", "tratar", "encerrar")),
    "PRJ_ENTREGAS": ("PROJETOS", "Entrega e aceite",
                     ("consultar", "incluir", "alterar", "registrar", "aceitar", "recusar", "cancelar")),
    "PRJ_ENCERRAMENTO": ("PROJETOS", "Encerramento do projeto",
                         ("consultar", "incluir", "alterar", "submeter", "aprovar", "reprovar")),
    "PRJ_IMPORTACAO": ("PROJETOS", "Importação de projetos e EAP", ("consultar", "executar")),
    # claude-2 — produção e MRP
    "PRD_PAINEL": ("PRODUCAO", "Painel da produção", ("consultar",)),
    "PRD_PARAMETROS": ("PRODUCAO", "Parâmetros da produção (contas e tolerâncias)", ("consultar", "alterar")),
    "PRD_CENTROS": ("PRODUCAO", "Centros de trabalho", ("consultar", "incluir", "alterar")),
    "PRD_FICHAS": ("PRODUCAO", "Ficha técnica (BOM)", CRUD + ("ativar",)),
    "PRD_ROTEIROS": ("PRODUCAO", "Roteiro de fabricação", CRUD + ("ativar",)),
    "PRD_CUSTEIO": ("PRODUCAO", "Custeio industrial, custo padrão e custos adicionais",
                    ("consultar", "incluir", "alterar", "aprovar", "estornar")),
    "PRD_MRP": ("PRODUCAO", "Planejamento de materiais (MRP) e parâmetros de planejamento",
                ("consultar", "alterar", "calcular", "converter", "cancelar")),
    "PRD_MPS": ("PRODUCAO", "Plano mestre de produção (MPS)",
                ("consultar", "incluir", "alterar", "firmar", "encerrar", "cancelar")),
    "PRD_ORDENS": ("PRODUCAO", "Ordem de produção",
                   ("consultar", "incluir", "alterar", "firmar", "liberar", "concluir", "cancelar")),
    "PRD_REQUISICOES": ("PRODUCAO", "Requisição de materiais da produção",
                        ("consultar", "incluir", "alterar", "atender", "cancelar", "estornar")),
    "PRD_APONTAMENTOS": ("PRODUCAO", "Apontamento de produção", ("consultar", "incluir", "alterar", "estornar")),
    "PRD_PARADAS": ("PRODUCAO", "Paradas e perdas",
                    ("consultar", "incluir", "alterar", "encerrar", "tratar", "cancelar")),
    "PRD_INSPECOES": ("PRODUCAO", "Inspeção em processo", ("consultar", "incluir", "alterar", "registrar", "cancelar")),
    "PRD_ENTRADAS": ("PRODUCAO", "Entrada do produto acabado", ("consultar", "incluir", "estornar")),
    "PRD_RETRABALHO": ("PRODUCAO", "Reprocessamento e retrabalho",
                       ("consultar", "incluir", "alterar", "aprovar", "executar", "cancelar")),
    "PRD_ENCERRAMENTO": ("PRODUCAO", "Encerramento da ordem de produção", ("consultar", "encerrar", "reabrir")),
    # claude-2 — patrimônio (gestão; PAT_BENS, PAT_DEPRECIACAO e PAT_GRUPOS ficam no bloco original)
    "PAT_PAINEL": ("PATRIMONIO", "Painel patrimonial", ("consultar",)),
    "PAT_PARAMETROS": ("PATRIMONIO", "Parâmetros do patrimônio (contas e segregação)", ("consultar", "alterar")),
    "PAT_AQUISICOES": ("PATRIMONIO", "Aquisição e incorporação (nota, avulsa e obra)",
                       ("consultar", "incluir", "alterar", "enviar", "aprovar", "rejeitar", "cancelar", "estornar")),
    "PAT_PLANOS": ("PATRIMONIO", "Plano de depreciação, amortização e exaustão",
                   ("consultar", "incluir", "alterar", "encerrar", "apontar")),
    "PAT_TRANSFERENCIAS": ("PATRIMONIO", "Transferência patrimonial com aceite",
                           ("consultar", "incluir", "alterar", "enviar", "aceitar", "recusar", "cancelar")),
    "PAT_INVENTARIO": ("PATRIMONIO", "Inventário patrimonial",
                       ("consultar", "incluir", "alterar", "contar", "concluir", "cancelar")),
    "PAT_AJUSTES": ("PATRIMONIO", "Ajustes, reavaliações e benfeitorias",
                    ("consultar", "incluir", "alterar", "enviar", "aprovar", "rejeitar", "cancelar")),
    "PAT_BAIXAS": ("PATRIMONIO", "Baixa e alienação de ativo",
                   ("consultar", "incluir", "alterar", "enviar", "aprovar", "rejeitar", "cancelar", "estornar")),
    "PAT_MANUTENCAO": ("PATRIMONIO", "Manutenção do patrimônio",
                       ("consultar", "incluir", "alterar", "executar", "cancelar")),
    "PAT_SEGUROS": ("PATRIMONIO", "Seguros patrimoniais",
                    ("consultar", "incluir", "alterar", "ativar", "renovar", "cancelar")),
    "PAT_RELATORIOS": ("PATRIMONIO", "Relatórios patrimoniais", ("consultar",)),
    "PAT_IMPORTACAO": ("PATRIMONIO", "Importação de bens com saldo de abertura", ("consultar", "executar")),
    # claude-2 — manutenção e facilities
    "MAN_PARAMETROS": ("MANUTENCAO", "Parâmetros da manutenção (custo da hora e contas)", ("consultar", "alterar")),
    "MAN_EQUIPAMENTOS": ("MANUTENCAO", "Cadastro de equipamentos", ("consultar", "incluir", "alterar", "inativar")),
    "MAN_PLANOS": ("MANUTENCAO", "Planos preventivos e calendário",
                   ("consultar", "incluir", "alterar", "ativar", "suspender", "encerrar", "gerar")),
    "MAN_SOLICITACOES": ("MANUTENCAO", "Solicitação de manutenção",
                         ("consultar", "incluir", "alterar", "aprovar", "rejeitar", "cancelar")),
    "MAN_ORDENS": ("MANUTENCAO", "Ordem de manutenção",
                   ("consultar", "incluir", "alterar", "liberar", "concluir", "cancelar")),
    "MAN_EXECUCAO": ("MANUTENCAO", "Execução da OS (apontamento e consumo de peças)",
                     ("consultar", "executar", "estornar")),
    "MAN_PARADAS": ("MANUTENCAO", "Paradas de equipamento", ("consultar", "incluir", "alterar", "encerrar", "cancelar")),
    "MAN_PECAS": ("MANUTENCAO", "Peças e ferramentas da manutenção", ("consultar", "incluir", "alterar", "requisitar")),
    "MAN_CONTRATOS": ("MANUTENCAO", "Contratos de manutenção",
                      ("consultar", "incluir", "alterar", "ativar", "encerrar", "cancelar", "medir")),
    "MAN_INSPECOES": ("MANUTENCAO", "Inspeção de facilities", ("consultar", "incluir", "alterar", "concluir", "cancelar")),
    "MAN_INDICADORES": ("MANUTENCAO", "Indicadores da manutenção", ("consultar",)),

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
    # lane D — contratos e jurídico  # claude-1
    "CTR_CONTRATOS": ("JURIDICO", "Contratos: minuta, aprovação, assinatura e faturamento recorrente",
                      CRUD + ("aprovar", "assinar", "faturar", "cancelar", "encerrar")),
    "CTR_CLAUSULAS": ("JURIDICO", "Biblioteca de cláusulas e obrigações contratuais", CRUD),
    "CTR_ADITIVOS": ("JURIDICO", "Aditivos e reajustes por índice", CRUD + ("aprovar",)),
    "CTR_MEDICOES": ("JURIDICO", "Medições contratuais", CRUD + ("aprovar", "faturar")),
    "CTR_RENOVACOES": ("JURIDICO", "Renovações, vencimentos e alertas", CRUD),
    "CTR_GARANTIAS": ("JURIDICO", "Garantias e seguros contratuais", CRUD + ("executar",)),
    "CTR_RESCISOES": ("JURIDICO", "Rescisão contratual e multa", CRUD + ("aprovar", "efetivar")),
    "JUR_PROCESSOS": ("JURIDICO", "Processos judiciais, prazos, audiências e provisão", CRUD + ("provisionar", "encerrar")),
    "JUR_PROCURACOES": ("JURIDICO", "Procurações", CRUD + ("revogar",)),
    # claude-1 — portais
    "PTL_CONTAS": ("GLOBAIS", "Contas externas dos portais (clientes e fornecedores), autocadastro e alterações",
                   CRUD + ("bloquear", "redefinir", "aprovar")),
    "PTL_CLIENTE": ("COMERCIAL", "Retaguarda do e-commerce: configuração, cupons, pedidos, devoluções e avaliações",
                    CRUD + ("aprovar", "responder")),
    "PTL_FORNECEDOR": ("COMPRAS", "Retaguarda do portal de fornecedores: documentos, esclarecimentos e ocorrências",
                       ("consultar", "aprovar", "responder")),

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
    # lane B — documentos e LGPD
    "DOC_MODELOS": ("GLOBAIS", "Modelos e templates de documentos", CRUD + ("aprovar",)),
    "DOC_GERACAO": ("GLOBAIS", "Geração automática de documentos", ("consultar", "gerar")),
    "DOC_ASSINATURAS": ("GLOBAIS", "Assinaturas eletrônicas",
                        ("consultar", "incluir", "alterar", "enviar", "assinar", "cancelar")),
    "DOC_TEMPORALIDADE": ("GLOBAIS", "Tabela de temporalidade, guarda e descarte", CRUD + ("aprovar",)),
    "DOC_AUDITORIA": ("GLOBAIS", "Pesquisa e auditoria documental", ("consultar",)),
    "DOC_FISCAL": ("GLOBAIS", "Repositório fiscal eletrônico", ("consultar", "baixar")),
    "LGPD_BASES": ("GLOBAIS", "Bases legais e finalidades", ("consultar", "incluir", "alterar", "validar")),
    "LGPD_OPERADORES": ("GLOBAIS", "Operadores e suboperadores", ("consultar", "incluir", "alterar", "ativar")),
    "LGPD_RETENCAO": ("GLOBAIS", "Retenção e anonimização",
                      ("consultar", "incluir", "alterar", "ativar", "executar")),
    "LGPD_RIPD": ("GLOBAIS", "Relatórios de impacto à proteção de dados (RIPD)",
                  ("consultar", "incluir", "alterar", "parecer", "aprovar")),
    "LGPD_AUDITORIAS": ("GLOBAIS", "Auditoria de compliance",
                        ("consultar", "incluir", "alterar", "executar", "concluir")),
    "LGPD_TERCEIROS": ("GLOBAIS", "Due diligence de terceiros (anticorrupção)",
                       ("consultar", "incluir", "alterar", "aprovar")),
    "RH_CADASTROS": ("RH", "Cargos, departamentos, eventos e feriados", CRUD),
    "RH_LANCAMENTOS": ("RH", "Lançamentos variáveis", ("consultar", "incluir", "excluir")),
    "RH_FOLHA": ("RH", "Cálculo da folha", ("consultar", "calcular", "fechar", "reabrir")),
    "RH_FERIAS": ("RH", "Férias", ("consultar", "incluir", "cancelar")),
    "RH_RESCISOES": ("RH", "Rescisões", ("consultar", "incluir", "excluir")),
    "RH_TABELAS": ("RH", "Tabelas legais (INSS/IRRF)", ("consultar", "alterar")),
    # lane B — RH
    "RH_PAINEL": ("RH", "Painel de RH", ("consultar",)),
    "RH_VAGAS": ("RH", "Quadro de lotação e requisições de vaga", CRUD + ("enviar", "aprovar", "cancelar")),
    "RH_RECRUTAMENTO": ("RH", "Recrutamento e seleção", CRUD + ("avancar", "reprovar", "contratar")),
    "RH_ADMISSOES": ("RH", "Admissões", CRUD + ("efetivar", "cancelar")),
    "RH_REMUNERACAO": ("RH", "Cargos, faixas salariais, sindicatos e organograma", CRUD),
    "RH_ESCALAS": ("RH", "Escalas e jornadas", CRUD),
    "RH_PONTO": ("RH", "Ponto eletrônico: marcações e ajustes", ("consultar", "incluir", "aprovar")),
    "RH_APURACAO": ("RH", "Tratamento de ponto e banco de horas",
                    ("consultar", "calcular", "aprovar", "integrar", "reabrir")),
    "RH_AFASTAMENTOS": ("RH", "Afastamentos e licenças", CRUD + ("encerrar", "cancelar")),
    "RH_BENEFICIOS": ("RH", "Benefícios", CRUD + ("encerrar",)),
    "RH_ESOCIAL": ("RH", "Eventos do eSocial", ("consultar", "transmitir", "retificar")),
    "RH_SST": ("RH", "SST e medicina do trabalho", CRUD),
    "RH_TREINAMENTOS": ("RH", "Treinamentos", CRUD + ("concluir", "cancelar")),
    "RH_DESEMPENHO": ("RH", "Avaliação de desempenho", CRUD + ("concluir", "cancelar")),
    "RH_PORTAL": ("RH", "Portal do colaborador (autoatendimento)", ("consultar", "incluir")),
    "RH_ATENDIMENTO": ("RH", "Atendimento do portal e comunicados", ("consultar", "incluir", "atender")),
    "RH_INTEGRACAO": ("RH", "Integração da folha com o contas a pagar", ("consultar", "alterar")),
    "RH_AUDITORIA": ("RH", "Auditoria trabalhista", ("consultar",)),
    # lane B — segurança e administração técnica (claude-1)
    "SEG_SOD": ("GLOBAIS", "Matriz de segregação de funções e exceções", CRUD + ("ativar", "aprovar")),
    "SEG_SSO": ("GLOBAIS", "Login SSO (OIDC) e provisionamento", CRUD + ("ativar",)),
    "SEG_DISPOSITIVOS": ("GLOBAIS", "Dispositivos e histórico de sessões", ("consultar", "alterar", "excluir")),
    "SEG_CREDENCIAIS": ("GLOBAIS", "Credenciais técnicas (SCIM, OIDC, cofre) e rotação",
                        CRUD + ("rotacionar", "revogar")),
    "SEG_SOLICITACOES": ("GLOBAIS", "Solicitação e aprovação de acessos",
                         ("consultar", "incluir", "alterar", "enviar", "aprovar", "cancelar")),
    "SEG_CONCESSOES": ("GLOBAIS", "Acessos temporários e histórico de concessões", ("consultar", "incluir", "revogar")),
    "SEG_REVISOES": ("GLOBAIS", "Revisão periódica de acessos (recertificação)",
                     CRUD + ("iniciar", "revisar", "concluir", "cancelar")),
    "SEG_LOGS": ("GLOBAIS", "Logs imutáveis (livro encadeado)", ("consultar", "incluir", "selar", "verificar")),
    "SEG_INCIDENTES": ("GLOBAIS", "Incidentes de segurança",
                       CRUD + ("investigar", "conter", "erradicar", "encerrar", "cancelar")),
    "SEG_DESLIGAMENTOS": ("GLOBAIS", "Desligamento e revogação de acessos",
                          ("consultar", "incluir", "alterar", "conferir", "executar", "cancelar")),
    "ADM_MONITOR": ("GLOBAIS", "Saúde dos serviços, banco de dados e storage", ("consultar", "alterar", "executar")),
    "ADM_CONFIG": ("GLOBAIS", "Configurações globais e parâmetros por empresa/filial",
                   ("consultar", "incluir", "alterar", "restaurar")),
    "ADM_FLAGS": ("GLOBAIS", "Feature flags", CRUD + ("ativar",)),
    "ADM_OPERACAO": ("GLOBAIS", "Filas, tarefas agendadas e histórico de execução",
                     ("consultar", "alterar", "executar", "reprocessar")),
    "ADM_BACKUP": ("GLOBAIS", "Plano de backup e restauração", CRUD + ("executar", "restaurar")),
    "ADM_VERSOES": ("GLOBAIS", "Gerenciamento de versões (releases)",
                    CRUD + ("aprovar", "implantar", "reverter", "cancelar")),
    "ADM_INTEGRACAO": ("GLOBAIS", "Parâmetros técnicos de integração", CRUD + ("testar", "ativar")),
    "ADM_LOGS": ("GLOBAIS", "Gerenciamento e consulta de logs", ("consultar", "alterar", "exportar")),
    "ADM_HOMOLOGACAO": ("GLOBAIS", "Homologação e dados fictícios", CRUD + ("executar", "concluir")),
    "ADM_ITSM": ("GLOBAIS", "Incidentes de TI, problemas, mudanças e itens de configuração",
                 CRUD + ("aprovar", "resolver", "encerrar", "implantar", "cancelar")),
    "ADM_EXTENSOES": ("GLOBAIS", "Extensões e licenças", CRUD + ("ativar",)),
    "ADM_MANUTENCAO": ("GLOBAIS", "Modo de manutenção", ("consultar", "alterar")),
    # claude-1 — comercial
    "CRM_EQUIPES": ("COMERCIAL", "Canais de venda e equipes comerciais", CRUD),
    "CRM_CARTEIRA": ("COMERCIAL", "Carteira de clientes por vendedor", CRUD),
    "CRM_LEADS": ("COMERCIAL", "Leads e atividades de prospecção", CRUD + ("converter",)),
    "CRM_OPORTUNIDADES": ("COMERCIAL", "Oportunidades (kanban por estágio)", CRUD + ("converter",)),
    "CRM_DESCONTOS": ("COMERCIAL", "Política de descontos e alçadas", CRUD),
    "CRM_ORCAMENTOS": ("COMERCIAL", "Orçamento de vendas (interno, com versões)",
                       CRUD + ("enviar", "aprovar", "converter", "cancelar")),
    "CRM_SIMULADOR": ("COMERCIAL", "Simulador de margem", CRUD),
    "CRM_METAS": ("COMERCIAL", "Metas de vendas", CRUD),
    "CRM_RESERVAS": ("COMERCIAL", "Reserva comercial com prazo", CRUD + ("cancelar",)),
    "CRM_SEPARACAO": ("COMERCIAL", "Separação de vendas", CRUD + ("conferir", "faturar", "cancelar")),
    "CRM_FATURAMENTO": ("COMERCIAL", "Faturamento agrupado de pedidos", ("consultar", "faturar")),
    "CRM_EXPEDICAO": ("COMERCIAL", "Expedição comercial: carga e romaneio", CRUD + ("expedir", "cancelar")),
    "CRM_TROCAS": ("COMERCIAL", "Trocas com nova entrega", CRUD + ("aprovar", "executar", "cancelar")),
    "CRM_CONTRATOS": ("COMERCIAL", "Contratos comerciais: reajuste e renovação",
                      CRUD + ("reajustar", "renovar", "cancelar")),
    "CRM_GARANTIAS": ("COMERCIAL", "Pós-venda e garantia por item", CRUD),
    "CRM_COMISSOES": ("COMERCIAL", "Extrato e pagamento de comissões", ("consultar", "incluir", "pagar", "cancelar")),
    "CRM_CATALOGO": ("COMERCIAL", "Catálogo B2B e pedidos do catálogo", CRUD + ("publicar",)),
    "CRM_REVOPS": ("COMERCIAL", "Revenue operations e relatórios comerciais", ("consultar",)),
    # claude-1 — BI
    "BI_PAINEL": ("GLOBAIS", "BI — painel executivo e rastreio até o documento", ("consultar",)),
    "BI_INDICADORES": ("GLOBAIS", "BI — indicadores com metas e desvios", CRUD),
    "BI_RELATORIOS": ("GLOBAIS", "BI — construtor de relatórios gerenciais", CRUD + ("executar", "exportar")),
    "BI_DASHBOARDS": ("GLOBAIS", "BI — dashboards configuráveis", CRUD),
    "BI_AGING": ("GLOBAIS", "BI — relatório de aging", ("consultar",)),
    "BI_MARGEM": ("GLOBAIS", "BI — margem e rentabilidade", ("consultar",)),
    "BI_FLUXO": ("GLOBAIS", "BI — projeção de fluxo de caixa", ("consultar",)),
    "BI_PREVISOES": ("GLOBAIS", "BI — previsão estatística", CRUD + ("executar",)),
    "BI_ANOMALIAS": ("GLOBAIS", "BI — detecção de anomalias", CRUD + ("executar", "decidir")),
    "BI_ALERTAS": ("GLOBAIS", "BI — alertas gerenciais", CRUD + ("executar", "reconhecer")),
    "BI_AGENDADOS": ("GLOBAIS", "BI — relatórios agendados", CRUD + ("executar",)),
    "BI_AUDITORIA": ("GLOBAIS", "BI — auditoria de dados", ("consultar", "executar", "alterar")),
    # claude-1 — fechamento
    "PTL_PAGAMENTOS": ("COMERCIAL", "Gateway de cartão e pagamentos do checkout do portal",
                       ("consultar", "alterar", "conciliar")),
    "CMP_COMPARTILHADAS": ("COMPRAS", "Compras compartilhadas entre filiais (distribuição, recebimento e rateio)",
                           ("consultar", "incluir", "receber", "cancelar")),
    "EST_CONSIGNACAO": ("ESTOQUE", "Consignação recebida e enviada: remessa, retorno, faturamento, compra e saldos",
                        ("consultar", "incluir", "movimentar", "alterar")),
    "LOG_ROTAS": ("ESTOQUE", "Transportadoras (cadastro logístico) e rotas de expedição e transferência", CRUD),
    "SEG_ESCOPOS": ("GLOBAIS", "Escopo por registro: quais registros cada usuário ou perfil enxerga", CRUD),
    "BAN_OPEN_FINANCE": ("FINANCEIRO", "Conexão bancária por Open Finance (agregador): consentimento, contas, extrato e Pix",
                         ("consultar", "alterar", "conectar", "pagar")),
    # claude-1 — dicionário
    "CONSULTAS_SEGURANCA": ("GLOBAIS", "Consultas SQL sobre as visões seguras de usuários, acessos e perfis",
                            ("consultar",)),
    # claude-1 — produção
    "SEG_RETENCAO": ("GLOBAIS", "Retenção da auditoria: arquivamento comprimido com hash e exclusão em lotes",
                     ("consultar", "executar")),
}

SISTEMAS["QUALIDADE"] = "Qualidade e conformidade"  # claude-2 — qualidade
SISTEMAS["JURIDICO"] = "Jurídico e contratos"  # CTR_* (contratos, aditivos, medições, rescisões)

# Engenharia Bontempo: contrato → ambientes → vistoria/medição → passagem de pasta
SISTEMAS["ENGENHARIA"] = "Engenharia de projetos (Bontempo)"
from app.modules.engenharia.regras import RECURSOS as _RECURSOS_ENGENHARIA  # noqa: E402
RECURSOS.update({r: ("ENGENHARIA", d, a) for r, (d, a) in _RECURSOS_ENGENHARIA.items()})
RECURSOS["ENG_CONVERSAS"] = ("ENGENHARIA", "Engenharia: conversas por contrato (chat com menções)", ("consultar", "incluir"))
RECURSOS["CHAT_INTERNO"] = ("GLOBAIS", "Chat interno com menções por @email", ("consultar", "incluir"))

# Desenvolvimento de pessoas (IJP One v5/v6 — 14-04 Competências, 14-05 PDI, fluxo F01)
from app.modules.desenvolvimento.padroes import RECURSOS as _RECURSOS_DESENVOLVIMENTO  # noqa: E402
RECURSOS.update(_RECURSOS_DESENVOLVIMENTO)
RECURSOS["CMP_DESENV_FORNECEDOR"] = ("COMPRAS", "Desenvolvimento de fornecedor: convite, documentos, qualificação, scorecard e bloqueio",
                                     ("consultar", "convidar", "revisar", "avaliar", "aprovar", "scorecard", "bloquear"))
# domínios de expansão (31 a 35, BPM e TI): motor comum em app/modules/expansao
SISTEMAS["EXPANSAO"] = "Marketing, showroom, PLM, PMO, inovação, BPM e TI"
for _rec, _nome in (("EXP_MARKETING", "Marketing e eventos"), ("EXP_SHOWROOM", "Operação de showroom"),
                    ("EXP_PLM", "Desenvolvimento de produtos e PLM"), ("EXP_PMO", "PMO e estratégia"),
                    ("EXP_INOVACAO", "Inovação e melhoria contínua"), ("EXP_BPM", "Redesenho de processos (BPM)"),
                    ("EXP_TI", "Mudança e liberação de TI")):
    RECURSOS[_rec] = ("EXPANSAO", _nome, ("consultar", "incluir", "alterar", "aprovar", "executar"))
RECURSOS["PRJ_ACEITE_TECNICO"] = ("PROJETOS", "Aceite técnico do entregável (por versão do arquivo, antes do cliente)",
                                  ("consultar", "aprovar"))

RECURSO_MOVIMENTO = {"VENDA": "MOV_VENDA", "COMPRA": "MOV_COMPRA", "ESTOQUE": "MOV_ESTOQUE"}


def recursos_do_sistema(sistema: str) -> dict[str, tuple[str, ...]]:
    return {r: v[2] for r, v in RECURSOS.items() if v[0] == sistema}
RECURSOS["CORP_MUDANCA_ORG"] = ("GLOBAIS", "Mudança organizacional e societária (versões do organograma)",
                                ("consultar", "incluir", "aprovar", "revalidar"))
RECURSOS["CAD_GOVERNANCA"] = ("CADASTROS", "Governança de dados mestres: caixa de entrada, duplicidades, conflitos e regras de qualidade",
                              ("consultar", "incluir", "validar", "homologar", "publicar", "regras"))
RECURSOS["POR_SERVICOS"] = ("GLOBAIS", "Portal do solicitante: catálogo de serviços internos (fila de atendimento e administração)",
                            ("consultar", "atender", "administrar"))
# IJP Intelligence (IJP_One_Novas_Telas_Campos INT-001..008, COM-005)
SISTEMAS["INTELIGENCIA"] = "IJP Intelligence: compromissos, riscos, promessas, mineração, configurador e passaporte"
RECURSOS["INT_COMPROMISSOS"] = ("INTELIGENCIA", "Compromissos, dependências e simulações", ("consultar", "incluir", "alterar"))
RECURSOS["INT_RISCOS"] = ("INTELIGENCIA", "Radar de riscos", ("consultar", "incluir", "alterar"))
RECURSOS["INT_PROMESSAS"] = ("INTELIGENCIA", "Promessa de entrega ATP/CTP", ("consultar", "incluir", "aprovar"))
RECURSOS["INT_MINERACAO"] = ("INTELIGENCIA", "Mineração de processos", ("consultar",))
RECURSOS["INT_CONFIGURADOR"] = ("INTELIGENCIA", "Configurador técnico multimarcas", ("consultar", "incluir", "regras", "custo"))
RECURSOS["INT_PASSAPORTE"] = ("INTELIGENCIA", "Passaporte digital do produto", ("consultar", "incluir"))

# claude-2 — V10 pacote A2
RECURSOS["LOG_AGENDA"] = ("ESTOQUE", "Agenda de entrega: slots por equipe, prontidão da obra e confirmação do cliente", CRUD + ("cancelar",))
# claude-2 — V10 pacote D2
RECURSOS["RH_CALIBRACAO"] = ("RH", "Calibração de notas do desempenho (comitê)", ("consultar", "calibrar"))
RECURSOS["RH_SUCESSAO"] = ("RH", "Plano de sucessão de posições críticas", ("consultar", "incluir", "alterar"))
RECURSOS["RH_ELEGIBILIDADE"] = ("RH", "Elegibilidade SST para campo, projeto e agenda (sim/não)", ("consultar",))
RECURSOS["RH_SST_LIBERACAO"] = ("RH", "Liberação crítica de exceção de SST", ("consultar", "liberar"))
RECURSOS["RH_REGISTRADOR"] = ("RH", "Registradores de ponto (REP) autorizados por filial", ("consultar", "incluir", "alterar"))

# claude-2 — fluxo de caixa diário: 'aprovar' é do diretor financeiro (autoriza, paga, transfere e fecha o dia)
RECURSOS["FIN_FLUXO_DIARIO"] = ("FINANCEIRO", "Fluxo de caixa diário (mesa do diretor financeiro e conversa do dia)",
                                ("consultar", "incluir", "alterar", "aprovar"))

# claude-2 — Engenharia de Sistemas (03-04/12/2026): Demand Management · ITSM · ALM · gestão ágil. Segue o fluxo do
# Setor de Dados e Sistemas: solicitação → classificação → fila equilibrada → sprint → homologação → release.
SISTEMAS["TI"] = "Engenharia de Sistemas"
RECURSOS["TIP_DEMANDAS"] = ("TI", "Portal de demandas ('abrir_restrito': tipos restritos; 'gerir_area': aprova e vê as do "
                            "departamento; 'ver_todas': o setor vê todas)",
                            ("consultar", "incluir", "abrir_restrito", "gerir_area", "ver_todas"))
RECURSOS["TIP_TRIAGEM"] = ("TI", "Triagem técnica e classificação ('priorizar': muda a prioridade recomendada, com "
                           "justificativa)", ("consultar", "triar", "priorizar"))
RECURSOS["TIP_APROVACAO"] = ("TI", "Aprovação de projetos pelo gestor de TI (demanda que vira ou entra em projeto e "
                             "projeto proposto)", ("consultar", "aprovar"))
RECURSOS["TIP_PORTFOLIO"] =("TI", "Sistemas e projetos ('aprovar_mudanca': mudanças de escopo, prazo e orçamento)",
                             CRUD + ("encerrar", "aprovar_mudanca"))
RECURSOS["TIP_BACKLOG"] = ("TI", "Backlog, quadro e itens ('publicar' marca o item como em produção)", CRUD + ("publicar",))
RECURSOS["TIP_SPRINTS"] = ("TI", "Sprints, cerimônias e ações de melhoria", CRUD)
RECURSOS["TIP_QUALIDADE"] = ("TI", "Requisitos, casos de teste, execuções e revisão de código",
                             CRUD + ("revisar_codigo", "executar_testes"))
RECURSOS["TIP_HOMOLOGACAO"] = ("TI", "Homologar itens de qualquer demanda (qualidade e PO)", ("consultar", "aceitar"))
RECURSOS["TIP_RELEASES"] = ("TI", "Pacotes de release e sincronização com a implantação", ("consultar", "incluir", "publicar"))
RECURSOS["TIP_CONHECIMENTO"] = ("TI", "Base de conhecimento (soluções, procedimentos, erros conhecidos)", CRUD + ("publicar",))
RECURSOS["TIP_PAINEL"] = ("TI", "Painéis da Engenharia de Sistemas ('gerencial': indicadores do setor)",
                          ("consultar", "gerencial"))
RECURSOS["TIP_CONFIG"] = ("TI", "Configuração: tipos de demanda, SLA, proporção da fila, WIP e Definição de Pronto",
                          ("consultar", "alterar"))


# claude-2 — 07/12/2026: entregas por módulo (app/modules/entregas). Quatro recursos por setor, com o prefixo do módulo
# (assim desligar o módulo na filial também esconde as entregas dele).
from app.modules.entregas.modulos import SETORES as _SETORES_ENTREGAS, recursos as _recursos_entregas  # noqa: E402
for _mod, (_pre, _nome, _sist) in _SETORES_ENTREGAS.items():
    _r = _recursos_entregas(_mod)
    RECURSOS[_r["pedidos"]] = (_sist, f"Entregas de {_nome}: pedidos ao setor (todo colaborador abre e acompanha)",
                               ("consultar", "incluir"))
    RECURSOS[_r["atender"]] = (_sist, f"Entregas de {_nome}: triagem e quadro de atendimento", ("consultar", "triar", "atender"))
    RECURSOS[_r["aprovar"]] = (_sist, f"Entregas de {_nome}: aprovação do gestor do setor", ("consultar", "aprovar"))
    RECURSOS[_r["config"]] = (_sist, f"Entregas de {_nome}: tipos de pedido, prazos, campos e checklists",
                              ("consultar", "alterar"))


# claude-2 — 11/12/2026: rastreio do pedido do cliente e pós-venda (app/modules/rastreio)
RECURSOS["CML_RASTREIO"] = ("COMERCIAL", "Rastreio do pedido do cliente: etapas, data prometida, avisos, WhatsApp e status da "
                            "fábrica ('comunicar': nova data ao cliente; 'importar': planilha de status e pacote do Promob)",
                            ("consultar", "comunicar", "importar"))
RECURSOS["CML_RASTREIO_CONFIG"] = ("COMERCIAL", "Rastreio: loja virtual no portal, avisos, prazos por marca, responsáveis do "
                                   "pós-venda e token da integração", ("consultar", "alterar"))
RECURSOS["SRV_POSVENDA"] = ("COMERCIAL", "Pós-venda: reclamações dos clientes por setor, fotos, garantia e reclamação à fábrica",
                            ("consultar", "atender", "encaminhar"))
