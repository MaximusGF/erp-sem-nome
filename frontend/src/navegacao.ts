// Arquitetura de navegação do ERP: áreas → submódulos → telas.
// Cada tela é [rota, nome, recurso de permissão] e aparece uma única vez. A lista completa é a mesma do menu
// anterior (35 grupos), reorganizada por tarefa do usuário; nenhuma rota, nome ou permissão foi removida.

export type Tela = [string, string, string]
export type Submodulo = { nome: string; telas: Tela[] }
export type Area = { id: string; nome: string; resumo: string; secao: 'pessoal' | 'operacao' | 'gestao' | 'base'; icone: string; subs: Submodulo[] }

export const SECOES: Record<Area['secao'], string> = { pessoal: '', operacao: 'Operação', gestao: 'Gestão', base: 'Base' }

/** Nome curto de cada área para o trilho de navegação (o nome completo aparece no painel, na trilha e na dica). */
export const NOME_CURTO: Record<string, string> = {
  meu: 'Meu espaço', comercial: 'Comercial', servicos: 'Serviços', compras: 'Compras', estoque: 'Estoque', producao: 'Produção',
  projetos: 'Projetos', financeiro: 'Financeiro', contabil: 'Contábil', fiscal: 'Fiscal', pessoas: 'Pessoas',
  conformidade: 'Documentos', ti: 'TI', analise: 'Análise e BI', cadastros: 'Cadastros', sistema: 'Sistema',
}

export const AREAS: Area[] = [
  {
    id: 'meu', nome: 'Meu espaço', secao: 'pessoal', icone: 'pessoa',
    resumo: 'Suas tarefas, aprovações, solicitações internas e segurança da conta.',
    subs: [
      { nome: 'Tarefas e aprovações', telas: [['/workflow/tarefas', 'Central de tarefas', 'WKF_TAREFAS'], ['/workflow/delegacoes', 'Delegações', 'WKF_DELEGACOES']] },
      { nome: 'Autoatendimento', telas: [['/portal', 'Minhas solicitações', 'POR_SOLICITACOES'], ['/portal/carrinho', 'Catálogo e carrinho', 'POR_SOLICITACOES'], ['/portal/servicos', 'Serviços internos (TI, RH, Facilities…)', 'POR_SOLICITACOES'],
        ['/folha/portal', 'Portal do colaborador', 'RH_PORTAL'], ['/rh/meu-desenvolvimento', 'Meu desenvolvimento (PDI)', 'PAINEL'],
        ['/rh/minha-carreira', 'Minha carreira', 'PAINEL'], ['/rh/minhas-avaliacoes', 'Minhas avaliações de desempenho', 'PAINEL'],
        ['/rh/meu-onboarding', 'Meu onboarding e tarefas de integração', 'PAINEL']] },
      { nome: 'Empresa e conta', telas: [['/portal/politicas', 'Políticas da empresa', 'PAINEL'], ['/seguranca/mfa', 'Meu MFA', 'PAINEL']] },
      { nome: 'Comunicação', telas: [['/chat', 'Chat interno', 'CHAT_INTERNO']] },
      { nome: 'Caixa e avisos', telas: [['/meu-espaco/caixa', 'Minha caixa', 'PAINEL'], ['/meu-espaco/avisos', 'Avisos', 'PAINEL'], ['/meu-espaco/ponto', 'Meu ponto', 'RH_PORTAL'], ['/meu-espaco/dossie', 'Meu dossiê', 'RH_PORTAL']] }, // claude-2 — V10 pacote D
      { nome: 'Meu espaço (início, jornada, documentos)', telas: [['/meu-espaco', 'Início', 'PAINEL'], ['/meu-espaco/jornada', 'Minha jornada e ponto', 'RH_PORTAL'], ['/meu-espaco/documentos', 'Meus documentos', 'PAINEL'], ['/meu-espaco/perfil', 'Meu perfil e acessos', 'PAINEL']] }, // claude-2 — V10 pacote D2
      { nome: 'Ponto facial (piloto)', telas: [['/meu-espaco/ponto-facial', 'Bater ponto com o rosto', 'RH_PORTAL'], ['/folha/ponto-facial/minha-area', 'Ponto da minha equipe (gestor)', 'RH_PORTAL']] }, // claude-2 — ponto facial (piloto)
    ],
  },
  // ---- Operação ------------------------------------------------------------------------------------------------
  {
    id: 'comercial', nome: 'Comercial e vendas', secao: 'operacao', icone: 'comercial',
    resumo: 'Formalização IJP, funil, preço e margem, pedido até a entrega, pós-venda e portais.',
    subs: [
      { nome: 'Comercial IJP', telas: [['/comercial/painel', 'Carteira e pendências', 'CML_FORMALIZACOES'],
        ['/comercial/formalizacoes', 'Formalização de vendas', 'CML_FORMALIZACOES'], ['/comercial/dossies', 'Dossiês de projeto', 'CML_DOSSIES'],
        ['/comercial/orcamentos', 'Orçamentos Salesforce/Focco', 'CML_FORMALIZACOES'], ['/comercial/marcas', 'Marcas e fluxos', 'CML_ESTRUTURA']] },
      // claude-2 — 11/12/2026: rastreio do pedido do cliente e pós-venda
      { nome: 'Rastreio e pós-venda', telas: [['/comercial/rastreio', 'Rastreio dos pedidos', 'CML_RASTREIO'], ['/comercial/pos-venda', 'Pós-venda (reclamações)', 'SRV_POSVENDA'],
        ['/comercial/rastreio/whatsapp', 'Avisos por WhatsApp', 'CML_RASTREIO'], ['/comercial/rastreio/pesquisas', 'Pesquisa de satisfação', 'SRV_POSVENDA'],
        ['/comercial/rastreio/configuracao', 'Configuração do rastreio', 'CML_RASTREIO_CONFIG']] },
      { nome: 'Funil e carteira', telas: [['/crm/leads', 'Leads', 'CRM_LEADS'], ['/crm/oportunidades', 'Oportunidades (kanban)', 'CRM_OPORTUNIDADES'],
        ['/crm/carteira', 'Carteira de clientes', 'CRM_CARTEIRA'], ['/crm/arquitetos', 'Ficha do arquiteto', 'CRM_CARTEIRA'], ['/crm/qr-evento', 'QR do evento (check-in)', 'CRM_LEADS'], // claude-2 — V10 pacote C
         ['/crm/orcamentos', 'Orçamentos de venda', 'CRM_ORCAMENTOS'],
        ['/crm/metas', 'Metas de vendas', 'CRM_METAS'], ['/crm/equipes', 'Equipes e canais', 'CRM_EQUIPES'], ['/crm/revops', 'Revenue operations', 'CRM_REVOPS']] },
      { nome: 'Preço e margem', telas: [['/vendas/tabelas', 'Tabelas de preço', 'COM_TABELAS'], ['/crm/politicas-desconto', 'Política de descontos', 'CRM_DESCONTOS'],
        ['/crm/simulador', 'Simulador de margem', 'CRM_SIMULADOR'], ['/crm/catalogo-b2b', 'Catálogo B2B', 'CRM_CATALOGO']] },
      { nome: 'Pedido, faturamento e entrega', telas: [['/vendas', 'Pedidos e notas de venda', 'MOV_VENDA|COMERCIAL'],  // claude-2 — '|módulo': tela compartilhada com o Fiscal
       
        ['/crm/reservas', 'Reserva e disponibilidade', 'CRM_RESERVAS'], ['/crm/separacao', 'Separação de vendas', 'CRM_SEPARACAO'],
        ['/crm/faturamento', 'Faturamento agrupado', 'CRM_FATURAMENTO'], ['/crm/expedicao', 'Expedição comercial', 'CRM_EXPEDICAO']] },
      { nome: 'Pós-venda e comissões', telas: [['/crm/trocas', 'Devoluções e trocas', 'CRM_TROCAS'], ['/crm/garantias', 'Pós-venda e garantia', 'CRM_GARANTIAS'],
        ['/crm/contratos', 'Contratos comerciais', 'CRM_CONTRATOS'], ['/crm/comissoes', 'Extrato de comissões', 'CRM_COMISSOES']] },
      { nome: 'Portais e e-commerce', telas: [['/portais/contas', 'Contas dos portais', 'PTL_CONTAS'],
        ['/portais/cadastros', 'Autocadastro e alterações', 'PTL_CONTAS'], ['/portais/ecommerce', 'E-commerce: configuração e pedidos', 'PTL_CLIENTE'],
        ['/portais/pagamentos', 'Pagamentos do checkout', 'PTL_PAGAMENTOS'], ['/portais/devolucoes', 'Devoluções do portal', 'PTL_CLIENTE'],
        ['/portais/avaliacoes', 'Avaliações dos clientes', 'PTL_CLIENTE'], ['/portais/fornecedores', 'Portal de fornecedores', 'PTL_FORNECEDOR']] },
    ],
  },
  {
    id: 'servicos', nome: 'Serviços e contratos', secao: 'operacao', icone: 'servicos',
    resumo: 'Chamados e ordens de serviço, ciclo dos contratos e jurídico.',
    subs: [
      { nome: 'Atendimento', telas: [['/servicos/chamados', 'Chamados (kanban)', 'SRV_CHAMADOS'], ['/servicos/triagem', 'Triagem técnica', 'SRV_CHAMADOS'],
        ['/servicos/sla', 'SLA e escalonamento', 'SRV_SLA'], ['/servicos/portal', 'Portal de atendimento', 'SRV_PORTAL']] },
      { nome: 'Ordens de serviço', telas: [['/servicos/orcamentos', 'Orçamentos de serviço', 'SRV_ORCAMENTOS'], ['/servicos/ordens', 'Ordens de serviço', 'SRV_ORDENS'], ['/servicos/campo', 'Serviço em campo e aceite do cliente', 'SRV_ORDENS'],
        ['/servicos/agenda', 'Agenda de técnicos', 'SRV_AGENDA'], ['/servicos/execucao', 'Execução e checklist', 'SRV_ORDENS'],
        ['/servicos/faturamento', 'Faturamento de serviços', 'SRV_FATURAMENTO'], ['/servicos/garantias', 'Garantias', 'SRV_GARANTIAS'],
        ['/servicos/catalogo', 'Catálogo de serviços', 'SRV_CATALOGO']] },
      // claude-2 — V10 pacote C2
      { nome: 'Pós-venda e planejamento', telas: [['/servicos/pos-venda', 'Satisfação, reincidência e liberação técnica', 'SRV_ORDENS']] },
      { nome: 'Contratos', telas: [['/contratos/central', 'Central de contratos', 'CTR_CONTRATOS'],
        ['/contratos/contratos', 'Cadastro e minuta', 'CTR_CONTRATOS'], ['/contratos/obrigacoes', 'Cláusulas e obrigações', 'CTR_CLAUSULAS'],
        ['/contratos/assinaturas', 'Aprovação e assinatura', 'CTR_CONTRATOS'], ['/contratos/aditivos', 'Aditivos', 'CTR_ADITIVOS'],
        ['/contratos/reajustes', 'Reajuste e indexadores', 'CTR_ADITIVOS'], ['/contratos/medicoes', 'Medições contratuais', 'CTR_MEDICOES'],
        ['/contratos/renovacoes', 'Renovações e vencimentos', 'CTR_RENOVACOES'], ['/contratos/garantias', 'Garantias e seguros', 'CTR_GARANTIAS'],
        ['/contratos/rescisoes', 'Rescisão contratual', 'CTR_RESCISOES']] },
      { nome: 'Jurídico', telas: [['/juridico/processos', 'Processos judiciais', 'JUR_PROCESSOS'], ['/juridico/procuracoes', 'Procurações', 'JUR_PROCURACOES']] },
    ],
  },
  {
    id: 'compras', nome: 'Compras', secao: 'operacao', icone: 'compras',
    resumo: 'Da requisição à nota do fornecedor: cotação, aprovação, pedido, recebimento e fornecedores.',
    subs: [
      { nome: 'Requisição e cotação', telas: [['/compras/requisicoes', 'Requisições de compra', 'CMP_COTACOES'],
        ['/compras/fila', 'Fila de requisições', 'CMP_TRIAGEM'], ['/compras/triagem', 'Triagem e validação', 'CMP_TRIAGEM'],
        ['/compras/rfq', 'Solicitação de cotação (RFQ)', 'CMP_RFQ'], ['/compras/propostas', 'Propostas recebidas', 'CMP_RFQ'],
        ['/compras/mapa', 'Mapa comparativo', 'CMP_RFQ'], ['/compras/negociacao', 'Negociação e rodadas', 'CMP_RFQ'],
        ['/compras/aprovacao', 'Aprovação da compra', 'CMP_COTACOES'], ['/compras/emergenciais', 'Compras emergenciais', 'CMP_EMERGENCIAIS'],
        ['/compras/compartilhadas', 'Compras compartilhadas', 'CMP_COMPARTILHADAS']] },
      { nome: 'Pedido e recebimento', telas: [['/compras', 'Pedidos e notas de compra', 'MOV_COMPRA|COMPRAS'],  // claude-2
       
        ['/compras/ordens', 'Acompanhamento de OCs', 'CMP_ORDENS'], ['/compras/ordens-versoes', 'Versões e revisão de OC', 'CMP_ORDENS'], ['/compras/contratos', 'Compras por contrato', 'CMP_CONTRATOS'],
        ['/compras/recebimentos', 'Conferência de recebimento', 'CMP_RECEBIMENTOS'], ['/compras/nc-fornecimento', 'Não conformidade de fornecimento', 'CMP_RECEBIMENTOS'], ['/compras/notas', 'Notas do fornecedor (três vias)', 'CMP_NOTAS'],
        ['/compras/divergencias', 'Gestão de divergências', 'CMP_NOTAS'], ['/compras/devolucoes', 'Devolução ao fornecedor', 'CMP_DEVOLUCOES'],
        ['/compras/importar-xml', 'Importar XML de NF-e', 'CMP_IMPORTAR_XML']] },
      { nome: 'Fornecedores e resultados', telas: [['/compras/painel', 'Painel de compras', 'CMP_PAINEL'],
        ['/compras/desenvolvimento-fornecedores', 'Desenvolvimento de fornecedores (convite, scorecard, bloqueio)', 'CMP_DESENV_FORNECEDOR'], ['/compras/homologacao', 'Homologação de fornecedores', 'CMP_HOMOLOGACAO'], ['/compras/avaliacao', 'Avaliação de fornecedores', 'CMP_AVALIACAO'],
        ['/compras/p2p', 'Visão P2P', 'CMP_COTACOES'], ['/compras/savings', 'Savings e resultados', 'CMP_SAVINGS'],
        ['/compras/categorias', 'Categorias de compra', 'CMP_CATEGORIAS'], ['/compras/alcadas', 'Alçadas de aprovação', 'CMP_ALCADAS']] },
      // claude-2 — V10 pacote A
      { nome: 'Prazos e recebimento sem nota', telas: [['/compras/remessas', 'Remessas e previsão de entrega', 'CMP_ORDENS'],
        ['/compras/recebimentos-provisorios', 'Recebimentos provisórios (sem nota)', 'CMP_RECEBIMENTOS']] },
    ],
  },
  {
    id: 'estoque', nome: 'Estoque e logística', secao: 'operacao', icone: 'estoque',
    resumo: 'Saldos e movimentação, armazém (WMS), inventário, reposição e transporte.',
    subs: [
      { nome: 'Consultas', telas: [['/estoque/painel', 'Painel de estoque', 'EST_PAINEL'], ['/estoque/saldos', 'Saldos', 'EST_CONSULTAS'],
        ['/estoque/kardex', 'Kardex', 'EST_CONSULTAS'], ['/estoque/valorizacao', 'Valorização', 'EST_VALORIZACAO'],
        ['/estoque/lotes', 'Lotes e rastreabilidade', 'EST_LOTES'], ['/estoque/series', 'Números de série', 'EST_SERIES']] },
      { nome: 'Movimentação', telas: [['/estoque/entradas', 'Entrada de materiais', 'EST_ENTRADAS'],
        ['/estoque/requisicoes', 'Requisição de consumo', 'EST_REQUISICOES'], ['/estoque/movimentos', 'Ajustes e transferências', 'MOV_ESTOQUE'],
        ['/estoque/transferencias-filiais', 'Transferência entre filiais', 'EST_TRANSFERENCIAS'], ['/estoque/reservas', 'Reservas', 'EST_RESERVAS'],
        ['/estoque/consignacoes', 'Consignação', 'EST_CONSIGNACAO']] },
      { nome: 'Armazém (WMS)', telas: [['/estoque/enderecos', 'Endereçamento', 'EST_ENDERECOS'], ['/estoque/conferencias', 'Conferência física', 'EST_CONFERENCIAS'],
        ['/estoque/separacao', 'Separação (picking)', 'EST_SEPARACAO'], ['/estoque/expedicao', 'Packing e expedição', 'EST_EXPEDICAO'],
        ['/estoque/qualidade', 'Qualidade de recebimento', 'EST_QUALIDADE'], ['/estoque/locais', 'Locais de estoque', 'EST_LOCAIS']] },
      { nome: 'Inventário e reposição', telas: [['/estoque/inventarios', 'Inventário', 'EST_INVENTARIO'], ['/estoque/ajustes', 'Ajuste de inventário', 'EST_AJUSTES'],
        ['/estoque/reposicao', 'Reposição', 'EST_REPOSICAO'], ['/estoque/parametros', 'Parâmetros do estoque', 'EST_PARAMETROS']] },
      // claude-2 — V10 pacote A
      { nome: 'Recebimento e rotinas automáticas', telas: [['/estoque/agenda-doca', 'Agenda de doca', 'EST_ENTRADAS'],
        ['/estoque/recebimento-bipagem', 'Recebimento com leitura de código', 'EST_CONFERENCIAS'], ['/estoque/ondas', 'Ondas de separação', 'EST_SEPARACAO'],
        ['/estoque/reposicao-automatica', 'Reposição automática', 'EST_REPOSICAO'], ['/estoque/inventario-ciclico', 'Inventário cíclico', 'EST_INVENTARIO']] },
      { nome: 'Logística e transporte', telas: [['/logistica/painel', 'Painel logístico', 'LOG_INDICADORES'],
        ['/logistica/rotas', 'Transportadoras, rotas e trânsito', 'LOG_ROTAS'], ['/logistica/fretes', 'Contratação de frete', 'LOG_FRETES'],
        ['/logistica/ordens', 'Ordens de transporte', 'LOG_TRANSPORTES'], ['/logistica/roteirizacao', 'Roteirização', 'LOG_TRANSPORTES'],
        ['/logistica/romaneios', 'Romaneio de carga', 'LOG_TRANSPORTES'], ['/logistica/rastreamento', 'Rastreamento de cargas', 'LOG_TRANSPORTES'],
        ['/logistica/consolidacao', 'Consolidação de cargas', 'LOG_TRANSPORTES'], ['/logistica/containers', 'Containers', 'LOG_CONTAINERS'],
        ['/logistica/ocorrencias', 'Ocorrências de transporte', 'LOG_ENTREGAS'], ['/logistica/comprovantes', 'Comprovantes de entrega', 'LOG_ENTREGAS'],
        ['/logistica/custos', 'Fretes e custos', 'LOG_CUSTOS'], ['/logistica/indicadores', 'Indicadores de entrega', 'LOG_INDICADORES'],
        ['/logistica/agenda', 'Agenda de entrega', 'LOG_AGENDA']] },  // claude-2 — V10 pacote A2
    ],
  },
  {
    id: 'producao', nome: 'Produção e qualidade', secao: 'operacao', icone: 'producao',
    resumo: 'Engenharia e MRP, chão de fábrica, qualidade e manutenção de equipamentos.',
    subs: [
      { nome: 'Engenharia e planejamento', telas: [['/producao/painel', 'Painel da produção', 'PRD_PAINEL'],
        ['/producao/centros', 'Centros de trabalho', 'PRD_CENTROS'], ['/producao/fichas', 'Ficha técnica (BOM)', 'PRD_FICHAS'],
        ['/producao/roteiros', 'Roteiro de fabricação', 'PRD_ROTEIROS'], ['/producao/mps', 'Plano mestre (MPS)', 'PRD_MPS'],
        ['/producao/mrp', 'Planejamento de materiais (MRP)', 'PRD_MRP'], ['/producao/parametros', 'Parâmetros da produção', 'PRD_PARAMETROS']] },
      { nome: 'Chão de fábrica e custos', telas: [['/producao/ordens', 'Ordem de produção', 'PRD_ORDENS'],
        ['/producao/requisicoes', 'Requisição de materiais', 'PRD_REQUISICOES'], ['/producao/apontamentos', 'Apontamento de produção', 'PRD_APONTAMENTOS'],
        ['/producao/paradas', 'Paradas e perdas', 'PRD_PARADAS'], ['/producao/inspecoes', 'Inspeção em processo', 'PRD_INSPECOES'],
        ['/producao/entradas', 'Produto acabado e entrada', 'PRD_ENTRADAS'], ['/producao/retrabalhos', 'Reprocessamento e retrabalho', 'PRD_RETRABALHO'],
        ['/producao/custeio', 'Custeio industrial', 'PRD_CUSTEIO'], ['/producao/encerramento', 'Encerramento da OP', 'PRD_ENCERRAMENTO'],
        ['/producao/posto', 'Posto de trabalho', 'PRD_APONTAMENTOS']] }, // claude-2 — V10 pacote B
      { nome: 'Qualidade', telas: [['/qualidade/painel', 'Painel da qualidade', 'QUA_PAINEL'], ['/qualidade/planos', 'Plano de controle', 'QUA_PLANOS'],
        ['/qualidade/recebimento', 'Inspeção de recebimento', 'EST_QUALIDADE'], ['/qualidade/inspecoes', 'Inspeção em estoque', 'QUA_INSPECOES'], ['/estoque/inspecao-retorno', 'Inspeção de retorno (devoluções)', 'QUA_INSPECOES'],
        ['/qualidade/nao-conformidades', 'Não conformidades', 'QUA_NC'], ['/qualidade/quarentenas', 'Quarentena e liberação', 'QUA_QUARENTENA'],
        ['/qualidade/tratamento-nc', 'Tratamento da NC (contenção, causa, eficácia)', 'QUA_NC'], ['/qualidade/capas', 'Ação corretiva (CAPA)', 'QUA_CAPA'], ['/qualidade/eficacia-capa', 'Eficácia da CAPA', 'QUA_CAPA'], ['/qualidade/auditorias', 'Auditorias internas', 'QUA_AUDITORIAS'],
        ['/qualidade/homologacoes', 'Homologação de fornecedores', 'QUA_HOMOLOGACAO'], ['/qualidade/calibracoes', 'Certificações e calibrações', 'QUA_CALIBRACAO'],
        ['/qualidade/reclamacoes', 'Reclamações e garantia', 'QUA_RECLAMACOES'], ['/qualidade/indicadores', 'Indicadores e melhorias', 'QUA_INDICADORES']] },
      { nome: 'Manutenção e facilities', telas: [['/manutencao/equipamentos', 'Equipamentos', 'MAN_EQUIPAMENTOS'],
        ['/manutencao/planos', 'Planos preventivos e calendário', 'MAN_PLANOS'], ['/manutencao/solicitacoes', 'Solicitações', 'MAN_SOLICITACOES'],
        ['/manutencao/ordens', 'Ordens de manutenção', 'MAN_ORDENS'], ['/manutencao/execucao', 'Execução da OS', 'MAN_EXECUCAO'],
        ['/manutencao/paradas', 'Paradas de equipamento', 'MAN_PARADAS'], ['/manutencao/pecas', 'Peças e ferramentas', 'MAN_PECAS'],
        ['/manutencao/contratos', 'Contratos de manutenção', 'MAN_CONTRATOS'], ['/manutencao/inspecoes', 'Inspeção de facilities', 'MAN_INSPECOES'],
        ['/manutencao/indicadores', 'Indicadores', 'MAN_INDICADORES'], ['/manutencao/parametros', 'Parâmetros', 'MAN_PARAMETROS']] },
    ],
  },
  {
    id: 'projetos', nome: 'Projetos e obras', secao: 'operacao', icone: 'projetos',
    resumo: 'Planejamento do projeto, execução com custos e medições, entrega e encerramento.',
    subs: [
      { nome: 'Planejamento', telas: [['/projetos/portfolio', 'Portfólio de projetos', 'PRJ_PORTFOLIO'], ['/projetos/cadastro', 'Cadastro do projeto', 'PRJ_PROJETOS'],
        ['/projetos/eap', 'Estrutura analítica (EAP)', 'PRJ_EAP'], ['/projetos/cronograma', 'Cronograma e marcos', 'PRJ_CRONOGRAMA'], ['/projetos/linha-base', 'Linha de base do cronograma', 'PRJ_CRONOGRAMA'], ['/projetos/vinculos', 'Contratos e empresas do projeto', 'PRJ_PROJETOS'],
        ['/projetos/alocacoes', 'Alocação de recursos', 'PRJ_ALOCACOES'], ['/projetos/riscos', 'Riscos e impedimentos', 'PRJ_RISCOS'],
        ['/projetos/mudancas', 'Mudança de escopo', 'PRJ_MUDANCAS']] },
      { nome: 'Execução e custos', telas: [['/projetos/apontamentos', 'Apontamento de horas', 'PRJ_APONTAMENTOS'],
        ['/projetos/despesas', 'Despesas do projeto', 'PRJ_DESPESAS'], ['/projetos/consumos', 'Consumo de material', 'PRJ_CONSUMOS'],
        ['/projetos/medicoes', 'Medição de obra e contrato', 'PRJ_MEDICOES'],
        ['/projetos/requisitos-competencia', 'Competências da equipe (elegibilidade)', 'PRJ_REQUISITOS_COMPETENCIA']] },
      { nome: 'Engenharia Bontempo', telas: [['/engenharia', 'Início da engenharia', 'ENG_CONTRATOS'],
        ['/engenharia/contratos', 'Contratos e ambientes', 'ENG_CONTRATOS'], ['/engenharia/agenda', 'Agenda de vistorias e medições', 'ENG_AGENDA'],
        ['/engenharia/conferencia', 'Conferência (painel do líder)', 'ENG_AGENDA'], ['/engenharia/minhas-visitas', 'Minhas visitas (execução)', 'ENG_EXECUCAO'],
        ['/engenharia/desenvolvimento', 'Desenvolvimento técnico e revisões', 'ENG_TECNICO'], ['/engenharia/aprovacoes', 'Aprovações da gerência', 'ENG_EXCECOES'], ['/engenharia/alteracoes', 'Alterações de projeto', 'ENG_ALTERACOES'],
        ['/engenharia/desvios', 'Desvios de processo', 'ENG_DESVIOS'], ['/engenharia/indicadores', 'Indicadores da engenharia', 'ENG_INDICADORES'],
        ['/engenharia/cadastros', 'Projetistas, eletros e checklist', 'ENG_CADASTROS'], ['/engenharia/configuracoes', 'Configurações da agenda', 'ENG_CONFIG'],
        ['/engenharia/auditoria', 'Auditoria da engenharia', 'ENG_AUDITORIA']] },
      { nome: 'Entrega e encerramento', telas: [['/projetos/entregas', 'Entrega e aceite', 'PRJ_ENTREGAS'], ['/projetos/entregas-versoes', 'Entregáveis: versões e aceite técnico', 'PRJ_ENTREGAS'],
        ['/projetos/encerramento', 'Encerramento do projeto', 'PRJ_ENCERRAMENTO'], ['/projetos/parametros', 'Parâmetros e importação', 'PRJ_PARAMETROS']] },
    ],
  },
  {
    id: 'expansao', nome: 'Marketing, showroom e inovação', secao: 'operacao', icone: 'estrela',
    resumo: 'Marketing e eventos, showroom e amostras, desenvolvimento de produtos, PMO, inovação, processos e mudanças de TI.',
    subs: [
      { nome: 'Visão geral', telas: [['/expansao', 'Todas as telas da expansão', 'EXP_MARKETING']] },
      { nome: 'Marketing e eventos', telas: [['/expansao/campanha', 'Campanhas multimarcas', 'EXP_MARKETING'], ['/expansao/pauta_editorial', 'Calendário editorial', 'EXP_MARKETING'], ['/expansao/evento_marketing', 'Eventos para arquitetos', 'EXP_MARKETING'], ['/expansao/segmento', 'Segmentos e jornadas', 'EXP_MARKETING'], ['/expansao/material_marca', 'Materiais e identidade', 'EXP_MARKETING'], ['/expansao/analise_campanha', 'Análise de campanha', 'EXP_MARKETING']] },
      { nome: 'Operação de showroom', telas: [['/expansao/agenda_showroom', 'Agenda do showroom', 'EXP_SHOWROOM'], ['/expansao/peca_showroom', 'Mapa do showroom', 'EXP_SHOWROOM'], ['/expansao/amostra', 'Amostras', 'EXP_SHOWROOM'], ['/expansao/emprestimo_amostra', 'Empréstimo de amostras', 'EXP_SHOWROOM'], ['/expansao/atendimento_consultivo', 'Atendimento consultivo', 'EXP_SHOWROOM'], ['/expansao/inspecao_loja', 'Inspeção de loja', 'EXP_SHOWROOM'], ['/expansao/experiencia_presencial', 'Experiência presencial', 'EXP_SHOWROOM']] },
      { nome: 'Produtos e PLM', telas: [['/expansao/portfolio_produto', 'Portfólio de desenvolvimento', 'EXP_PLM'], ['/expansao/briefing_produto', 'Briefing de produto', 'EXP_PLM'], ['/expansao/prototipo', 'Protótipos e ensaios', 'EXP_PLM'], ['/expansao/eco', 'Mudança de engenharia (ECO)', 'EXP_PLM'], ['/expansao/homologacao_solucao', 'Homologação de solução', 'EXP_PLM'], ['/expansao/lancamento', 'Lançamento e portfólio', 'EXP_PLM']] },
      { nome: 'PMO e estratégia', telas: [['/expansao/iniciativa', 'Portfólio estratégico', 'EXP_PMO'], ['/expansao/metodologia_pmo', 'Escritório de projetos', 'EXP_PMO'], ['/expansao/capacidade_equipe', 'Capacidade de equipes', 'EXP_PMO'], ['/expansao/risco_portfolio', 'Riscos de portfólio', 'EXP_PMO'], ['/expansao/beneficio', 'Benefícios e resultados', 'EXP_PMO']] },
      { nome: 'Inovação e melhoria', telas: [['/expansao/ideia', 'Banco de ideias', 'EXP_INOVACAO'], ['/expansao/experimento', 'Experimentos', 'EXP_INOVACAO'], ['/expansao/piloto', 'Pilotos e validação', 'EXP_INOVACAO'], ['/expansao/mudanca_interna', 'Gestão de mudanças internas', 'EXP_INOVACAO'], ['/expansao/melhoria', 'Melhoria contínua', 'EXP_INOVACAO'], ['/expansao/licao_aprendida', 'Lições aprendidas', 'EXP_INOVACAO']] },
      { nome: 'Processos e TI', telas: [['/expansao/redesenho_processo', 'Redesenho de processos (BPM)', 'EXP_BPM'], ['/expansao/mudanca_ti', 'Mudança e liberação de TI', 'EXP_TI']] },
    ],
  },
  // ---- Gestão --------------------------------------------------------------------------------------------------
  {
    id: 'financeiro', nome: 'Financeiro', secao: 'gestao', icone: 'financeiro',
    resumo: 'Contas a pagar e a receber, caixa e bancos, cobrança e tesouraria.',
    subs: [
      { nome: 'Contas a pagar e receber', telas: [['/financeiro/painel', 'Painel financeiro', 'FIN_TITULOS'],
        ['/financeiro/receber', 'Contas a receber', 'FIN_TITULOS'], ['/financeiro/pagar', 'Contas a pagar', 'FIN_TITULOS'], ['/financeiro/bloqueios-pagamento', 'Bloqueio de pagamento de título', 'FIN_TITULOS'],
        ['/financeiro/aprovacoes', 'Aprovações financeiras', 'FIN_TITULOS'], ['/financeiro/alocacao', 'Baixa com alocação', 'FIN_TITULOS'],
        ['/financeiro/encontros', 'Encontro de contas', 'FIN_TITULOS'], ['/financeiro/adiantamentos', 'Adiantamentos', 'FIN_TITULOS'],
        ['/financeiro/renegociacao', 'Renegociação', 'FIN_TITULOS'], ['/financeiro/aging', 'Aging', 'FIN_TITULOS'],
        ['/financeiro/recorrentes', 'Pagamentos recorrentes', 'FIN_RECORRENTES'], ['/financeiro/prestacoes', 'Prestação de contas', 'FIN_PRESTACAO'],
        ['/financeiro/emprestimos', 'Empréstimos e financiamentos', 'FIN_EMPRESTIMOS']] },
      { nome: 'Caixa e bancos', telas: [['/financeiro/caixa', 'Caixa e tesouraria', 'FIN_EXTRATO'],
        ['/financeiro/fluxo-diario', 'Fluxo de caixa diário', 'FIN_FLUXO_DIARIO'], // claude-2 — fluxo de caixa diário
        ['/financeiro/programacao', 'Programação de pagamentos', 'FIN_PROGRAMACAO'], ['/financeiro/extrato', 'Extrato de caixa', 'FIN_EXTRATO'],
        ['/financeiro/fluxo', 'Fluxo de caixa', 'FIN_FLUXO'], ['/financeiro/contas', 'Contas bancárias', 'FIN_CONTAS'],
        ['/bancario/pagamentos', 'Fábrica de pagamentos', 'BAN_PAGAMENTOS'], ['/bancario/retornos', 'Retornos e conciliação', 'BAN_PAGAMENTOS'],
        ['/bancario/conciliacao', 'Conciliação bancária (OFX)', 'FIN_EXTRATO'], ['/bancario/convenios', 'Convênios e favorecidos', 'BAN_CONVENIOS'],
        ['/bancario/open-finance', 'Bancos conectados (Open Finance)', 'BAN_OPEN_FINANCE'], ['/bancario/canais', 'Canais com o banco (SFTP, API)', 'BAN_CANAIS']] },
      { nome: 'Cobrança', telas: [['/financeiro/cobranca', 'Cobrança e inadimplência', 'FIN_COBRANCA'],
        ['/cobranca/boletos', 'Boletos', 'COB_BOLETOS'], ['/cobranca/pix', 'Recebimento Pix', 'COB_PIX'],
        ['/cobranca/cartoes', 'Cartões e adquirentes', 'COB_CARTOES'], ['/cobranca/convenios', 'Convênios de cobrança', 'COB_CONVENIOS']] },
      { nome: 'Tesouraria', telas: [['/tesouraria/posicao', 'Posição e fluxo projetado', 'TES_POSICAO'],
        ['/tesouraria/aplicacoes', 'Aplicações financeiras', 'TES_APLICACOES'], ['/tesouraria/cambio', 'Câmbio e variação cambial', 'TES_CAMBIO'],
        ['/tesouraria/recebiveis', 'Cessão e antecipação', 'TES_RECEBIVEIS'], ['/tesouraria/intercompany', 'Intercompany e pooling', 'TES_INTERCOMPANY'],
        ['/tesouraria/garantias', 'Garantias', 'TES_GARANTIAS'], ['/tesouraria/indices', 'Índices, pós-fixado e reajuste', 'TES_INDICES'],
        ['/tesouraria/regua', 'Régua de cobrança', 'TES_REGUA'], ['/tesouraria/fechamento', 'Fechamento financeiro', 'TES_FECHAMENTO']] },
      { nome: 'Parâmetros financeiros', telas: [['/financeiro/tipos-documento', 'Tipos de documento', 'FIN_PARAMETROS'],
        ['/financeiro/parametros', 'Parâmetros', 'FIN_PARAMETROS']] },
    ],
  },
  {
    id: 'contabil', nome: 'Contabilidade e controladoria', secao: 'gestao', icone: 'contabil',
    resumo: 'Lançamentos e fechamento, relatórios contábeis, orçamento, custos e patrimônio.',
    subs: [
      { nome: 'Lançamentos e fechamento', telas: [['/contabil/painel', 'Painel contábil', 'CTB_RELATORIOS'],
        ['/contabil/lancamentos', 'Lançamentos', 'CTB_LANCAMENTOS'], ['/contabil/lotes', 'Lotes de contabilização', 'CTB_LANCAMENTOS'],
        ['/contabil/competencia', 'Provisões e competência', 'CTB_LANCAMENTOS'], ['/contabil/conciliacao', 'Conciliação contábil', 'CTB_RELATORIOS'],
        ['/contabil/fechamento', 'Fechamento contábil', 'CTB_PERIODOS'], ['/contabil/periodos', 'Períodos e apuração', 'CTB_PERIODOS']] },
      { nome: 'Relatórios contábeis', telas: [['/contabil/balancete', 'Balancete', 'CTB_RELATORIOS'], ['/contabil/razao', 'Razão', 'CTB_RELATORIOS'],
        ['/contabil/dre', 'DRE', 'CTB_RELATORIOS'], ['/contabil/balanco', 'Balanço patrimonial', 'CTB_RELATORIOS'],
        ['/contabil/demonstracoes', 'DFC, DMPL, Diário e ECD', 'CTB_RELATORIOS'], ['/contabil/consolidacao', 'Consolidação', 'CTB_RELATORIOS'],
        ['/contabil/espelhos', 'Espelhos intercompany', 'CTB_RELATORIOS'], ['/contabil/orcamento', 'Orçado x realizado', 'CTB_ORCAMENTO']] },
      { nome: 'Plano de contas e integração', telas: [['/contabil/plano', 'Plano de contas', 'CTB_PLANO'],
        ['/contabil/centros-custo', 'Centros de custo', 'CTB_PLANO'], ['/contabil/historicos', 'Históricos padrão', 'CTB_PLANO'],
        ['/contabil/dimensoes', 'Dimensões de análise', 'CTB_DIMENSOES'], ['/contabil/receitas', 'Reconhecimento de receita', 'CTB_RECEITAS'],
        ['/contabil/eventos-baixa', 'Eventos de baixa e encargos', 'CTB_PARAMETROS'], ['/contabil/eventos', 'Eventos de integração', 'CTB_PARAMETROS'],
        ['/contabil/parametros', 'Parâmetros de integração', 'CTB_PARAMETROS']] },
      { nome: 'Controladoria', telas: [['/controladoria/orcamento', 'Orçamento empresarial', 'CTL_ORCAMENTO'],
        ['/controladoria/propostas', 'Propostas orçamentárias', 'CTL_ORCAMENTO'], ['/controladoria/rentabilidade', 'Rentabilidade por segmento', 'CTL_ORCAMENTO'],
        ['/controladoria/capex', 'CAPEX', 'CTL_CAPEX'], ['/controladoria/rateios', 'Custos e rateios', 'CTL_RATEIOS'],
        ['/controladoria/indicadores', 'Metas e indicadores', 'CTL_INDICADORES']] },
      { nome: 'Patrimônio', telas: [['/patrimonio/painel', 'Painel patrimonial', 'PAT_PAINEL'], ['/patrimonio/bens', 'Bens', 'PAT_BENS'],
        ['/patrimonio/aquisicoes', 'Aquisição e incorporação', 'PAT_AQUISICOES'], ['/patrimonio/planos', 'Plano de depreciação', 'PAT_PLANOS'],
        ['/patrimonio/depreciacao', 'Cálculo de depreciação', 'PAT_DEPRECIACAO'], ['/patrimonio/transferencias', 'Transferências', 'PAT_TRANSFERENCIAS'],
        ['/patrimonio/inventarios', 'Inventário patrimonial', 'PAT_INVENTARIO'], ['/patrimonio/ajustes', 'Ajustes e reavaliações', 'PAT_AJUSTES'],
        ['/patrimonio/baixas', 'Baixa e alienação', 'PAT_BAIXAS'], ['/patrimonio/manutencoes', 'Manutenção do patrimônio', 'PAT_MANUTENCAO'],
        ['/patrimonio/seguros', 'Seguros', 'PAT_SEGUROS'], ['/patrimonio/relatorios', 'Relatórios', 'PAT_RELATORIOS'],
        ['/patrimonio/grupos', 'Grupos patrimoniais', 'PAT_GRUPOS'], ['/patrimonio/parametros', 'Parâmetros e importação', 'PAT_PARAMETROS'],
        ['/patrimonio/leitura', 'Leitura de etiqueta (QR)', 'PAT_INVENTARIO']] },  // claude-2 — V10 pacote A2
    ],
  },
  {
    id: 'fiscal', nome: 'Fiscal', secao: 'gestao', icone: 'fiscal',
    resumo: 'Documentos fiscais emitidos e recebidos, apuração, obrigações, conferência e regras.',
    subs: [
      { nome: 'Documentos emitidos', telas: [['/fiscal/painel', 'Painel fiscal', 'FIS_LIVROS'], ['/fiscal/nfe', 'Monitor de NF-e', 'FIS_NFE'], ['/fiscal/rejeicoes', 'Painel de rejeições da NF-e', 'FIS_NFE'],
        ['/fiscal/nfce', 'NFC-e (PDV)', 'FIS_NFCE'], ['/fiscal/nfse', 'NFS-e', 'FIS_NFSE'], ['/fiscal/cte', 'CT-e', 'FIS_CTE'],
        ['/fiscal/mdfe', 'MDF-e', 'FIS_MDFE'], ['/fiscal/complementares', 'NF-e complementar', 'FIS_COMPLEMENTAR'],
        ['/fiscal/devolucoes', 'Devoluções fiscais', 'FIS_DEVOLUCOES'], ['/fiscal/remessas', 'Remessas e retornos', 'FIS_REMESSAS'],
        ['/fiscal/inutilizacoes', 'Inutilização de numeração', 'FIS_NFE'], ['/fiscal/certificados', 'Certificados digitais', 'FIS_CERTIFICADOS'],
        ['/fiscal/notas-saida', 'Emitir nota fiscal de saída', 'MOV_VENDA|FISCAL'], ['/fiscal/notas-entrada', 'Notas fiscais de entrada', 'MOV_COMPRA|FISCAL']] }, // claude-2 — o Fiscal emite sozinho
      { nome: 'Documentos recebidos', telas: [['/fiscal/recebidos', 'Documentos recebidos (DF-e)', 'FIS_RECEBIDOS'],
        ['/fiscal/entradas-xml', 'Entrada de XML', 'FIS_ENTRADAS_XML']] },
      { nome: 'Apuração e obrigações', telas: [['/fiscal/livros', 'Livros fiscais', 'FIS_LIVROS'], ['/fiscal/apuracao', 'Apuração de impostos', 'FIS_APURACAO'],
        ['/fiscal/difal', 'DIFAL por UF', 'FIS_LIVROS'], ['/fiscal/retencoes', 'Retenções na fonte', 'FIS_RETENCOES'],
        ['/fiscal/obrigacoes', 'SPED e EFD-Reinf', 'FIS_SPED'], ['/fiscal/reinf-envio', 'EFD-Reinf (envio)', 'FIS_SPED'],
        ['/fiscal/obrigacoes-acessorias', 'Obrigações acessórias', 'FIS_OBRIGACOES']] },
      { nome: 'Conferência e auditoria', telas: [['/fiscal/auditoria', 'Auditoria fiscal', 'FIS_LIVROS'], ['/fiscal/conciliacao', 'Conciliação fiscal', 'FIS_CONCILIACAO'],
        ['/fiscal/malha', 'Malha fiscal', 'FIS_CONCILIACAO'], ['/fiscal/creditos', 'Créditos e benefícios', 'FIS_CONCILIACAO']] },
      { nome: 'Regras e reforma tributária', telas: [['/fiscal/regras', 'Regras de tributação', 'FIS_REGRAS'], ['/fiscal/regras-versoes', 'Versões das regras de tributação', 'FIS_REGRAS'], ['/fiscal/regras-publicacao', 'Regras fiscais: escopo, testes e publicação', 'FIS_REGRAS'],
        ['/fiscal/aliquotas', 'Alíquotas por UF', 'FIS_REGRAS'], ['/fiscal/simulador', 'Simulador tributário', 'FIS_REGRAS'],
        ['/fiscal/reforma', 'Reforma tributária (CBS/IBS)', 'FIS_REFORMA']] },
    ],
  },
  {
    id: 'pessoas', nome: 'Pessoas', secao: 'gestao', icone: 'pessoas',
    resumo: 'Colaboradores, recrutamento, jornada e ponto, folha de pagamento e desenvolvimento.',
    subs: [
      { nome: 'Colaboradores', telas: [['/folha/painel', 'Painel de RH', 'RH_PAINEL'], ['/folha/funcionarios', 'Funcionários', 'RH_FUNCIONARIOS'],
        ['/folha/movimentacoes', 'Movimentações e histórico', 'RH_MOVIMENTACOES'], ['/folha/identidades', 'Identidades e desligamento', 'RH_IDENTIDADES'],
        ['/folha/cargos', 'Cargos e remuneração', 'RH_REMUNERACAO'], ['/folha/departamentos', 'Departamentos', 'RH_CADASTROS'],
        ['/folha/dossie', 'Dossiê do funcionário', 'RH_FUNCIONARIOS']] }, // claude-2 — V10 pacote D
      { nome: 'Recrutamento e admissão', telas: [['/folha/vagas', 'Requisição de vaga', 'RH_VAGAS'],
        ['/folha/recrutamento', 'Recrutamento e seleção', 'RH_RECRUTAMENTO'], ['/folha/admissoes', 'Admissão', 'RH_ADMISSOES']] },
      { nome: 'Jornada e ponto', telas: [['/folha/escalas', 'Escalas e jornadas', 'RH_ESCALAS'], ['/folha/ponto', 'Ponto eletrônico', 'RH_PONTO'],
        ['/folha/ponto/apuracao', 'Tratamento de ponto', 'RH_APURACAO'], ['/folha/afastamentos', 'Afastamentos e licenças', 'RH_AFASTAMENTOS'],
        ['/folha/feriados', 'Feriados', 'RH_CADASTROS']] },
      { nome: 'Folha de pagamento', telas: [['/folha/lancamentos', 'Lançamentos do mês', 'RH_LANCAMENTOS'],
        ['/folha/calculo', 'Cálculo da folha', 'RH_FOLHA'], ['/folha/ferias', 'Férias', 'RH_FERIAS'], ['/folha/decimo-terceiro', '13º salário', 'RH_FOLHA'],
        ['/folha/rescisoes', 'Rescisões', 'RH_RESCISOES'], ['/folha/beneficios', 'Benefícios', 'RH_BENEFICIOS'],
        ['/folha/eventos', 'Eventos (verbas)', 'RH_CADASTROS'], ['/folha/tabelas', 'Tabelas INSS/IRRF', 'RH_TABELAS'],
        ['/folha/esocial', 'Eventos eSocial', 'RH_ESOCIAL']] },
      { nome: 'Desenvolvimento e saúde', telas: [['/folha/sst', 'SST e medicina', 'RH_SST'], ['/folha/treinamentos', 'Treinamentos', 'RH_TREINAMENTOS'],
        ['/folha/desempenho', 'Avaliação de desempenho', 'RH_DESEMPENHO']] },
      { nome: 'Competências e PDI', telas: [['/rh/desenvolvimento', 'Painel de desenvolvimento e lacunas', 'RH_PDI'],
        ['/rh/competencias', 'Competências, escalas e proficiências', 'RH_COMPETENCIAS'], ['/rh/pdi', 'PDI — planos de desenvolvimento', 'RH_PDI'],
        ['/rh/avaliacoes-competencia', 'Avaliações de competência', 'RH_PDI'], ['/rh/requisitos-projetos', 'Competências pedidas pelos projetos', 'RH_PDI'],
        ['/rh/universidade', 'Universidade corporativa e trilhas', 'RH_UNIVERSIDADE'], ['/rh/capacidade', 'Planejamento de capacidade', 'RH_CAPACIDADE'],
        ['/rh/carreira', 'Carreira e mobilidade', 'RH_CARREIRA'], ['/rh/ciclos-desempenho', 'Ciclos de desempenho', 'RH_CICLO_DESEMPENHO']] },
      { nome: 'Pessoas, integração e SST', telas: [['/rh/pessoas-360', 'Pessoas 360', 'RH_PESSOAS360'], ['/rh/onboarding', 'Onboarding', 'RH_ONBOARDING'],
        ['/rh/vagas-competencias', 'Vagas: competências e LGPD', 'RH_VAGAS'], ['/folha/sst-registros', 'CAT e exposições (S-2210/S-2240)', 'RH_SST']] },
      { nome: 'Atendimento e auditoria', telas: [['/folha/atendimento', 'Atendimento do RH', 'RH_ATENDIMENTO'],
        ['/folha/auditoria', 'Auditoria trabalhista', 'RH_AUDITORIA']] },
      { nome: 'Ponto, escala, sucessão e SST (V10)', telas: [['/folha/ponto-rep', 'Relógios de ponto (REP)', 'RH_REGISTRADOR'], ['/folha/propostas-escala', 'Propostas de escala', 'RH_ESCALAS'], ['/rh/lacunas-sugestoes', 'Lacunas e sugestões de curso', 'RH_PDI'], ['/rh/calibracao-sucessao', 'Calibração e sucessão', 'RH_CALIBRACAO'], ['/folha/elegibilidade-sst', 'Elegibilidade SST', 'RH_SST']] }, // claude-2 — V10 pacote D2
      { nome: 'Ponto facial (piloto)', telas: [['/folha/ponto-facial', 'Ponto facial: indicadores, almoço e cadastros', 'RH_PONTO']] }, // claude-2 — ponto facial (piloto)
      { nome: 'Gestão de equipes', telas: [['/folha/gestores', 'Gestor imediato', 'RH_FUNCIONARIOS']] }, // claude-2 — gestor imediato
    ],
  },
  {
    id: 'conformidade', nome: 'Documentos e conformidade', secao: 'gestao', icone: 'documentos',
    resumo: 'Biblioteca e assinaturas, privacidade (LGPD) e os fluxos de aprovação da empresa.',
    subs: [
      { nome: 'Documentos', telas: [['/documentos', 'Biblioteca documental', 'DOC_DOCUMENTOS'], ['/documentos/modelos', 'Modelos e templates', 'DOC_MODELOS'],
        ['/documentos/geracao', 'Geração automática', 'DOC_GERACAO'], ['/documentos/assinaturas', 'Assinaturas eletrônicas', 'DOC_ASSINATURAS'],
        ['/documentos/versoes', 'Gestão de versões', 'DOC_DOCUMENTOS'], ['/documentos/temporalidade', 'Prazo de guarda e descarte', 'DOC_TEMPORALIDADE'],
        ['/documentos/pesquisa', 'Pesquisa e auditoria', 'DOC_AUDITORIA'], ['/documentos/fiscal', 'Repositório fiscal eletrônico', 'DOC_FISCAL'], ['/documentos/classificacao', 'Classificação de documentos', 'DOC_DOCUMENTOS']] },
      { nome: 'Privacidade (LGPD)', telas: [['/lgpd', 'Tratamentos de dados', 'LGPD_TRATAMENTOS'], ['/lgpd/consentimentos', 'Consentimentos', 'LGPD_CONSENTIMENTOS'],
        ['/lgpd/solicitacoes', 'Solicitações de titulares', 'LGPD_SOLICITACOES'], ['/lgpd/incidentes', 'Incidentes', 'LGPD_INCIDENTES'],
        ['/lgpd/bases', 'Bases legais e finalidades', 'LGPD_BASES'], ['/lgpd/operadores', 'Operadores', 'LGPD_OPERADORES'],
        ['/lgpd/retencao', 'Retenção e anonimização', 'LGPD_RETENCAO'], ['/lgpd/ripd', 'Relatório de impacto (RIPD)', 'LGPD_RIPD'],
        ['/lgpd/auditorias', 'Auditoria de compliance', 'LGPD_AUDITORIAS'], ['/lgpd/terceiros', 'Anticorrupção e terceiros', 'LGPD_TERCEIROS']] },
      { nome: 'Fluxos de aprovação', telas: [['/workflow/processos', 'Processos e alçadas', 'WKF_PROCESSOS'],
        ['/workflow/fluxos', 'Editor de fluxos', 'WKF_PROCESSOS'], ['/workflow/formularios', 'Formulários', 'WKF_PROCESSOS'],
        ['/workflow/excecoes', 'Exceções autorizadas', 'WKF_PROCESSOS'], ['/workflow/rotinas', 'Rotinas agendadas', 'WKF_PROCESSOS']] },
    ],
  },
  {  // claude-2 — Engenharia de Sistemas (04/12/2026): demandas, ITSM, ALM e ágil do setor de dados e sistemas
    id: 'ti', nome: 'Engenharia de Sistemas', secao: 'gestao', icone: 'tela',
    resumo: 'Demandas das áreas, triagem e priorização, portfólio, Scrum e Kanban, qualidade, releases e indicadores do setor.',
    subs: [
      { nome: 'Portal de demandas', telas: [['/ti/portal', 'Demandas ao setor de sistemas', 'TIP_DEMANDAS'], ['/ti/homologacoes', 'Homologar entregas', 'TIP_HOMOLOGACAO'],
        ['/ti/conhecimento', 'Base de conhecimento', 'TIP_CONHECIMENTO']] },
      { nome: 'Triagem e priorização', telas: [['/ti/triagem', 'Central de triagem', 'TIP_TRIAGEM'], ['/ti/aprovacoes', 'Aprovações do gestor de TI', 'TIP_APROVACAO'], ['/ti/fila', 'Fila equilibrada (1 · 2 · 1 · 3)', 'TIP_BACKLOG'],
        ['/ti/incidentes', 'Incidentes e problemas', 'TIP_TRIAGEM']] },
      { nome: 'Portfólio e ágil', telas: [['/ti/portfolio', 'Projetos e sistemas', 'TIP_PORTFOLIO'], ['/ti/sprints', 'Sprints e cerimônias', 'TIP_SPRINTS'],
        ['/ti/equipe', 'Painel da equipe', 'TIP_BACKLOG']] },
      { nome: 'Engenharia e qualidade', telas: [['/ti/revisoes', 'Revisões de código', 'TIP_QUALIDADE'], ['/ti/releases', 'Releases', 'TIP_RELEASES']] },
      { nome: 'Indicadores e setor', telas: [['/ti/painel', 'Painel gerencial', 'TIP_PAINEL'], ['/ti/configuracao', 'Configuração', 'TIP_CONFIG']] },
    ],
  },
  {
    id: 'analise', nome: 'Análise e BI', secao: 'gestao', icone: 'analise',
    resumo: 'Painéis, indicadores, análises e relatórios gerenciais, exploração de dados e o Atlas do ERP.',
    subs: [
      { nome: 'Painéis e alertas', telas: [['/bi/executivo', 'Painel executivo', 'BI_PAINEL'], ['/bi/indicadores', 'Indicadores e desvios', 'BI_INDICADORES'], ['/bi/catalogo-indicadores', 'Catálogo de indicadores', 'BI_INDICADORES'],
        ['/bi/dashboards', 'Dashboards', 'BI_DASHBOARDS'], ['/bi/alertas', 'Alertas gerenciais', 'BI_ALERTAS']] },
      { nome: 'Análises', telas: [['/bi/aging', 'Aging gerencial', 'BI_AGING'], ['/bi/margem', 'Margem e rentabilidade', 'BI_MARGEM'],
        ['/bi/fluxo', 'Projeção de caixa', 'BI_FLUXO'], ['/bi/previsoes', 'Previsão estatística', 'BI_PREVISOES'],
        ['/bi/anomalias', 'Detecção de anomalias', 'BI_ANOMALIAS']] },
      { nome: 'Relatórios e dados', telas: [['/bi/construtor', 'Construtor de relatórios', 'BI_RELATORIOS'],
        ['/bi/agendados', 'Relatórios agendados', 'BI_AGENDADOS'], ['/bi/auditoria', 'Auditoria de dados', 'BI_AUDITORIA'],
        ['/cubos', 'Cubos', 'CUBOS'], ['/consultas-sql', 'Consultas SQL', 'CONSULTAS_SQL']] },
      { nome: 'Atlas do ERP', telas: [['/atlas/telas', 'Telas e campos', 'ATLAS'], ['/atlas/campos', 'Contrato de campos', 'ATLAS'],
        ['/atlas/regras', 'Regras e integrações', 'ATLAS']] },
    ],
  },
  // ---- Base ----------------------------------------------------------------------------------------------------
  {
    id: 'cadastros', nome: 'Cadastros', secao: 'base', icone: 'cadastros',
    resumo: 'Clientes e fornecedores, produtos e os cadastros financeiros usados em todo o sistema.',
    subs: [
      { nome: 'Clientes e fornecedores', telas: [['/cadastros/parceiros', 'Clientes e fornecedores', 'CAD_PARCEIROS'],
        ['/cadastros/fornecedores', 'Fornecedores — homologação', 'CAD_HOMOLOGACAO'], ['/cadastros/credito', 'Crédito de clientes', 'CAD_CREDITO'], ['/cadastros/credito-aprovacoes', 'Crédito — limites e exceções', 'CAD_CREDITO'],
        ['/cadastros/contatos', 'Contatos e endereços', 'CAD_PARCEIROS'], ['/cadastros/saneamento', 'Saneamento cadastral (multissistema)', 'CAD_PARCEIROS'], ['/cadastros/governanca', 'Governança de dados mestres', 'CAD_GOVERNANCA'], ['/cadastros/produto-complemento', 'Complemento do produto', 'CAD_PRODUTOS'], ['/cadastros/grupos-parceiro', 'Grupos de clientes/fornec.', 'CAD_AUXILIARES'],
        ['/cadastros/regioes', 'Regiões', 'CAD_AUXILIARES'], ['/cadastros/vendedores', 'Vendedores', 'CAD_AUXILIARES']] },
      { nome: 'Produtos', telas: [['/cadastros/produtos', 'Produtos', 'CAD_PRODUTOS'], ['/cadastros/ficha-tecnica', 'Ficha técnica e variantes', 'CAD_PRODUTOS'],
        ['/cadastros/marcas', 'Marcas e famílias', 'CAD_PRODUTOS'], ['/cadastros/unidades', 'Unidades de medida', 'CAD_PRODUTOS'],
        ['/cadastros/grupos-estoque', 'Grupos de estoque', 'CAD_PRODUTOS'], ['/cadastros/produto-fornecedor', 'Produto x fornecedor', 'CAD_PRODUTOS'],
        ['/cadastros/classificacoes-fiscais', 'Classificações fiscais', 'FIS_REGRAS']] },
      { nome: 'Cadastros financeiros', telas: [['/cadastros/condicoes', 'Condições de pagamento', 'CAD_AUXILIARES'],
        ['/cadastros/naturezas', 'Naturezas financeiras', 'CAD_AUXILIARES']] },
    ],
  },
  {
    id: 'sistema', nome: 'Administração do sistema', secao: 'base', icone: 'sistema',
    resumo: 'Empresa e parâmetros, usuários e acessos, segurança, integrações e operação técnica.',
    subs: [
      { nome: 'Empresa e estrutura', telas: [['/config/coligadas', 'Coligadas', 'CFG_COLIGADAS'], ['/config/filiais', 'Filiais', 'CFG_FILIAIS'],
        ['/corporativo/grupos', 'Grupo econômico', 'CORP_GRUPOS'], ['/corporativo/unidades', 'Unidades de negócio', 'CORP_UNIDADES'],
        ['/corporativo/centros-resultado', 'Centros de resultado', 'CORP_UNIDADES'], ['/corporativo/organograma', 'Organograma', 'CORP_ORGANOGRAMA'], ['/corporativo/mudancas-organizacionais', 'Mudanças organizacionais e societárias', 'CORP_MUDANCA_ORG'], ['/corporativo/perfil-filial', 'Perfil corporativo da filial', 'CORP_UNIDADES'],
        ['/corporativo/calendario', 'Calendário corporativo', 'CORP_CALENDARIO'], ['/corporativo/moedas', 'Moedas e câmbio', 'CORP_MOEDAS'],
        ['/corporativo/sequencias', 'Central de sequências', 'CORP_SEQUENCIAS'], ['/corporativo/politicas', 'Políticas corporativas', 'CORP_POLITICAS']] },
      { nome: 'Parâmetros e regras', telas: [['/config/parametros', 'Central de parâmetros', 'PLT_PARAMETROS'],
        ['/config/tipos-movimento', 'Tipos de movimento', 'CFG_TIPOS_MOV'], ['/config/regras', 'Regras de negócio', 'PLT_REGRAS'],
        ['/config/tabelas', 'Tabelas de referência', 'PLT_TABELAS']] },
      { nome: 'Usuários e acessos', telas: [['/seguranca/usuarios', 'Usuários e acessos', 'SEG_USUARIOS'], ['/seguranca/perfis', 'Perfis', 'SEG_PERFIS'],
        ['/seguranca/escopos', 'Escopo por registro', 'SEG_ESCOPOS'], ['/seguranca/sod', 'Segregação de funções', 'SEG_SOD'],
        ['/seguranca/solicitacoes', 'Aprovação de acessos', 'SEG_SOLICITACOES'], ['/seguranca/concessoes', 'Acessos temporários e concessões', 'SEG_CONCESSOES'],
        ['/seguranca/revisoes', 'Revisão periódica de acesso', 'SEG_REVISOES'], ['/seguranca/desligamentos', 'Recertificação e desligamento', 'SEG_DESLIGAMENTOS']] },
      { nome: 'Segurança', telas: [['/seguranca/politica', 'Política de senha e MFA', 'SEG_POLITICA'], ['/seguranca/sso', 'Login e SSO', 'SEG_SSO'],
        ['/seguranca/sessoes', 'Dispositivos e sessões', 'SEG_SESSOES'], ['/seguranca/credenciais', 'Credenciais técnicas', 'SEG_CREDENCIAIS'],
        ['/seguranca/auditoria', 'Auditoria', 'SEG_AUDITORIA'], ['/seguranca/vigilancia', 'Vigilância e logs (erros, bloqueios, requisições)', 'SEG_VIGILANCIA'], ['/seguranca/logs-imutaveis', 'Logs imutáveis', 'SEG_LOGS'],
        ['/seguranca/incidentes', 'Incidentes de segurança', 'SEG_INCIDENTES']] },
      { nome: 'Integrações e importação', telas: [['/integracoes/sistemas', 'Sistemas e credenciais', 'INT_SISTEMAS'],
        ['/integracoes/monitor', 'Monitor de integrações', 'INT_MONITOR'], ['/integracoes/fluxos', 'Fluxos de integração F01–F18', 'INT_MONITOR'], ['/integracoes/identidades', 'Identidade entre sistemas', 'INT_SISTEMAS'], ['/inteligencia', 'IJP Intelligence (compromissos, riscos, promessas, configurador)', 'INT_COMPROMISSOS'], ['/integracoes/resolucao', 'Resolução cadastral', 'INT_MONITOR'],
        ['/integracoes/traces', 'Trace das integrações', 'INT_MONITOR'], ['/integracoes/incidentes', 'Incidentes de integração', 'INT_MONITOR'], ['/integracoes/catalogo', 'Catálogo de APIs', 'INT_SISTEMAS'],
        ['/integracoes/mapeamentos', 'Mapeamentos', 'INT_SISTEMAS'], ['/integracoes/webhooks', 'Webhooks', 'INT_SISTEMAS'],
        ['/importacao', 'Central de importações', 'IMP_CARGAS'], ['/importacao/conectores', 'Conectores e agendamentos', 'IMP_CONECTORES'],
        ['/importacao/pendencias', 'Pendências e de-para', 'IMP_CARGAS'], ['/importacao/aprovacoes', 'Aprovação de cargas', 'IMP_CARGAS'],
        ['/importacao/historico', 'Histórico do legado', 'IMP_CARGAS'], ['/importacao/ponto', 'Marcações de ponto', 'IMP_CARGAS']] },
      { nome: 'Administração técnica', telas: [['/administracao/saude', 'Saúde dos serviços', 'ADM_MONITOR'],
        ['/administracao/configuracoes', 'Configurações globais', 'ADM_CONFIG'], ['/administracao/parametros-filial', 'Parâmetros por empresa/filial', 'ADM_CONFIG'],
        ['/administracao/feature-flags', 'Feature flags', 'ADM_FLAGS'], ['/administracao/filas', 'Filas de processamento', 'ADM_OPERACAO'],
        ['/administracao/tarefas', 'Tarefas agendadas', 'ADM_OPERACAO'], ['/administracao/execucoes', 'Histórico de execução', 'ADM_OPERACAO'],
        ['/administracao/banco', 'Monitor do banco', 'ADM_MONITOR'], ['/administracao/backups', 'Backup e restauração', 'ADM_BACKUP'],
        ['/administracao/versoes', 'Versões', 'ADM_VERSOES'], ['/administracao/parametros-integracao', 'Parâmetros de integração', 'ADM_INTEGRACAO'],
        ['/administracao/storage', 'Storage de documentos', 'ADM_MONITOR'], ['/administracao/logs', 'Gerenciamento de logs', 'ADM_LOGS'],
        ['/administracao/homologacao', 'Homologação', 'ADM_HOMOLOGACAO'], ['/administracao/incidentes', 'Incidentes, problemas e mudanças', 'ADM_ITSM'],
        ['/administracao/extensoes', 'Extensões e licenças', 'ADM_EXTENSOES'],
        ['/administracao/retencao-auditoria', 'Retenção da auditoria', 'SEG_RETENCAO']] },  // claude-1 — produção
      { nome: 'Impacto de inativar filial', telas: [['/config/filiais-impacto', 'Impacto de inativar filial', 'CFG_FILIAIS']] }, // claude-2 — V10 pacote D2
      { nome: 'Módulos em uso', telas: [['/config/modulos', 'Módulos em uso por empresa', 'CFG_FILIAIS']] }, // claude-2 — módulos em uso
      { nome: 'Cadastros do grupo', telas: [['/config/cadastros-grupo', 'Distribuir cadastros entre as empresas', 'CFG_FILIAIS']] }, // claude-2 — PT10 (27/11)
    ],
  },
]

// claude-2 — 07/12/2026: entregas por módulo. Cada área ganha "Entregas do setor" para quem é do setor (atendente,
// gestor, configuração); os demais colaboradores pedem pela central em Meu espaço (/entregas).
const ENTREGAS_POR_AREA: [string, string, string][] = [['comercial', 'comercial', 'CML'], ['servicos', 'servicos', 'SRV'],
  ['compras', 'compras', 'CMP'], ['estoque', 'estoque', 'EST'], ['producao', 'producao', 'PRD'], ['projetos', 'projetos', 'PRJ'],
  ['expansao', 'expansao', 'EXP'], ['financeiro', 'financeiro', 'FIN'], ['contabil', 'contabil', 'CTB'], ['fiscal', 'fiscal', 'FIS'],
  ['pessoas', 'rh', 'RH'], ['analise', 'bi', 'BI']]
for (const [areaId, mod, p] of ENTREGAS_POR_AREA) {
  const area = AREAS.find(a => a.id === areaId)
  if (!area) continue
  area.subs.push({ nome: 'Entregas do setor', telas: [[`/entregas/${mod}/quadro`, 'Triagem e quadro de entregas', `${p}_ENT_ATENDER`],
    [`/entregas/${mod}`, 'Pedidos recebidos pelo setor', `${p}_ENT_ATENDER`], [`/entregas/${mod}/aprovacoes`, 'Aprovações do gestor do setor', `${p}_ENT_APROVAR`],
    [`/entregas/${mod}/painel`, 'Painel de entregas', `${p}_ENT_ATENDER`], [`/entregas/${mod}/configuracao`, 'Configuração das entregas', `${p}_ENT_CONFIG`]] })
}
const autoatendimento = AREAS.find(a => a.id === 'meu')?.subs.find(s => s.nome === 'Autoatendimento')
autoatendimento?.telas.unshift(['/entregas', 'Pedir a um setor (entregas)', 'PAINEL'])

export type Local = { area: Area; sub: Submodulo; tela: Tela }

const INDICE: Local[] = AREAS.flatMap(area => area.subs.flatMap(sub => sub.telas.map(tela => ({ area, sub, tela }))))

/** Todas as telas do menu, com a área e o submódulo de cada uma. */
export const todasTelas = () => INDICE

/** Tela do menu para o caminho atual: a rota exata ou, para detalhes (ex.: /movimentos/12), a mais longa que é prefixo. */
export function localizar(caminho: string): Local | null {
  const exata = INDICE.find(l => l.tela[0] === caminho)
  if (exata) return exata
  let melhor: Local | null = null
  for (const l of INDICE) {
    const r = l.tela[0]
    if (r !== '/' && caminho.startsWith(r + '/') && (!melhor || r.length > melhor.tela[0].length)) melhor = l
  }
  return melhor
}

/** Texto sem acentos e em minúsculas, para a busca. */
export const normalizar = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
