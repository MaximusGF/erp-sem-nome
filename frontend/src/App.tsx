import { useEffect, useState } from 'react'
import { NavLink, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { getFilial, getToken, sair } from './api'
import { AuthProvider, trocarColigada, trocarFilial, useAuth } from './auth'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import * as C from './pages/cadastros'
import Movimentos from './pages/Movimentos'
import MovimentoForm from './pages/MovimentoForm'
import ImportarXml from './pages/ImportarXml'
import { Requisicoes, Alcadas } from './pages/compras'
import * as CmpS from './pages/compras_sourcing' // lane C
import * as CmpE from './pages/compras_execucao' // lane C
import { ComprasCompartilhadas } from './pages/compras_compartilhadas' // claude-1 — fechamento
import { MonitorNFe, Inutilizacoes } from './pages/nfe'
import TabelasPreco from './pages/TabelasPreco'
import { Kardex, Saldos } from './pages/estoque'
import * as Wms from './pages/estoque_wms' // claude-2
import { Consignacoes } from './pages/estoque_consignacao' // claude-1 — fechamento
import { TransportadorasRotas } from './pages/logistica_rotas' // claude-1 — fechamento
import { EscoposRegistro } from './pages/seguranca_escopo' // claude-1 — fechamento
import * as Qua from './pages/qualidade' // claude-2
import * as Man from './pages/manutencao' // claude-2
import * as Prj from './pages/projetos' // claude-2
import * as Prd from './pages/producao' // claude-2
import { Apuracao, Difal, Livros, AliquotasUF } from './pages/fiscal'
import Titulos from './pages/Titulos'
import Extrato from './pages/Extrato'
import FluxoCaixa from './pages/FluxoCaixa'
import * as Ct from './pages/contabil'
import * as CtA from './pages/contabil_avancado' // lane A
import * as Pat from './pages/patrimonio' // claude-2
import * as F from './pages/folha'
import * as RH from './pages/rh' // lane B — RH
import Cubos from './pages/Cubos'
import ConsultasSQL from './pages/ConsultasSQL'
import Certificados from './pages/Certificados'
import * as Seg from './pages/seguranca'
import * as At from './pages/atlas'
import * as Wkf from './pages/workflow'
import * as WkfEd from './pages/workflow_editor'
import Notificacoes from './components/Notificacoes'
import * as Int from './pages/integracoes'
import * as IntA from './pages/integracoes_avancada' // lane A
import * as Plt from './pages/plataforma' // lane A
import * as PorC from './pages/portal_carrinho' // lane A
import FichaTecnicaProdutos from './pages/produto_ficha' // lane A
import Importacao from './pages/importacao'
import * as ImpA from './pages/importacao_avancada' // lane A
import * as Ban from './pages/bancario'
import Portal from './pages/portal'
import * as Cml from './pages/comercial'
import * as Fg from './pages/financeiro_gestao'
import * as Cob from './pages/cobranca'
import * as FisG from './pages/fiscal_gestao'
import * as CtG from './pages/contabil_gestao'
import * as Ctl from './pages/controladoria'
import * as Tes from './pages/tesouraria'
import CanaisBancarios from './pages/bancario_canais'
import * as FDoc from './pages/fiscal_documentos'
import * as FAp from './pages/fiscal_apuracao' // lane A
import * as Corp from './pages/corporativo'
import * as Mst from './pages/cadastros_mestres'
import ConciliacaoBancaria from './pages/conciliacao'
// lane B
import { Documentos } from './pages/documentos'
import { LGPD } from './pages/lgpd'
import * as DocG from './pages/documentos_gestao' // lane B
import { AuditoriaCompliance, BasesLegais, Operadores, RelatorioImpacto, RetencaoAnonimizacao, TerceirosAnticorrupcao } from './pages/lgpd_compliance' // lane B
// lane D
import * as Log from './pages/logistica'
import * as Srv from './pages/servicos'
import * as Ctr from './pages/contratos' // claude-1
// claude-1 — lane B: segurança e identidades e administração técnica
import * as SegI from './pages/seguranca_identidades'
import * as Adm from './pages/administracao'
import * as Crm from './pages/crm' // claude-1 — comercial
import * as Bi from './pages/bi' // claude-1 — BI
// claude-1 — portais
import * as Ptl from './pages/portais'
import PortalCliente from './pages/portal_cliente'
import PortalFornecedor from './pages/portal_fornecedor'
import { RetencaoAuditoria } from './pages/implantacao' // claude-1 — produção

// [rota, nome, recurso]
type Item = [string, string, string]
const MENU: [string, Item[]][] = [
  ['Cadastros', [['/cadastros/parceiros', 'Clientes e fornecedores', 'CAD_PARCEIROS'],
    ['/cadastros/fornecedores', 'Fornecedores — homologação', 'CAD_HOMOLOGACAO'], ['/cadastros/credito', 'Crédito de clientes', 'CAD_CREDITO'],
    ['/cadastros/contatos', 'Contatos e endereços', 'CAD_PARCEIROS'], ['/cadastros/marcas', 'Marcas e famílias', 'CAD_PRODUTOS'],
    ['/cadastros/unidades', 'Unidades de medida', 'CAD_PRODUTOS'], ['/cadastros/classificacoes-fiscais', 'Classificações fiscais', 'FIS_REGRAS'],
    ['/cadastros/produtos', 'Produtos', 'CAD_PRODUTOS'], ['/cadastros/ficha-tecnica', 'Ficha técnica e variantes', 'CAD_PRODUTOS'], ['/cadastros/grupos-estoque', 'Grupos de estoque', 'CAD_PRODUTOS'],
    ['/cadastros/grupos-parceiro', 'Grupos de clientes/fornec.', 'CAD_AUXILIARES'],
    ['/cadastros/regioes', 'Regiões', 'CAD_AUXILIARES'], ['/cadastros/produto-fornecedor', 'Produto x fornecedor', 'CAD_PRODUTOS'],
    ['/cadastros/vendedores', 'Vendedores', 'CAD_AUXILIARES'], ['/cadastros/condicoes', 'Condições de pagamento', 'CAD_AUXILIARES'],
    ['/cadastros/naturezas', 'Naturezas financeiras', 'CAD_AUXILIARES']]],
  ['Compras', [['/compras', 'Pedidos e notas de compra', 'MOV_COMPRA'],
    ['/compras/requisicoes', 'Requisições de compra', 'CMP_COTACOES'],
    ['/compras/alcadas', 'Alçadas de aprovação', 'CMP_ALCADAS'],
    ['/compras/importar-xml', 'Importar XML de NF-e', 'CMP_IMPORTAR_XML'],
    // lane C — compras
    ['/compras/painel', 'Painel de compras', 'CMP_PAINEL'], ['/compras/fila', 'Fila de requisições', 'CMP_TRIAGEM'],
    ['/compras/triagem', 'Triagem e validação', 'CMP_TRIAGEM'], ['/compras/categorias', 'Categorias de compra', 'CMP_CATEGORIAS'],
    ['/compras/rfq', 'Solicitação de cotação (RFQ)', 'CMP_RFQ'], ['/compras/propostas', 'Propostas recebidas', 'CMP_RFQ'],
    ['/compras/mapa', 'Mapa comparativo', 'CMP_RFQ'], ['/compras/negociacao', 'Negociação e rodadas', 'CMP_RFQ'],
    ['/compras/aprovacao', 'Aprovação da compra', 'CMP_COTACOES'], ['/compras/ordens', 'Acompanhamento de OCs', 'CMP_ORDENS'],
    ['/compras/contratos', 'Compras por contrato', 'CMP_CONTRATOS'], ['/compras/emergenciais', 'Compras emergenciais', 'CMP_EMERGENCIAIS'],
    ['/compras/recebimentos', 'Conferência de recebimento', 'CMP_RECEBIMENTOS'], ['/compras/notas', 'Notas do fornecedor (três vias)', 'CMP_NOTAS'],
    ['/compras/divergencias', 'Gestão de divergências', 'CMP_NOTAS'], ['/compras/devolucoes', 'Devolução ao fornecedor', 'CMP_DEVOLUCOES'],
    ['/compras/homologacao', 'Homologação de fornecedores', 'CMP_HOMOLOGACAO'], ['/compras/avaliacao', 'Avaliação de fornecedores', 'CMP_AVALIACAO'],
    ['/compras/savings', 'Savings e resultados', 'CMP_SAVINGS'], ['/compras/p2p', 'Visão P2P', 'CMP_COTACOES'],
    ['/compras/compartilhadas', 'Compras compartilhadas', 'CMP_COMPARTILHADAS']]],  // claude-1 — fechamento
  ['Comercial IJP', [['/comercial/painel', 'Carteira e pendências', 'CML_FORMALIZACOES'],
    ['/comercial/formalizacoes', 'Formalização de vendas', 'CML_FORMALIZACOES'],
    ['/comercial/dossies', 'Dossiês de projeto', 'CML_DOSSIES'],
    ['/comercial/orcamentos', 'Orçamentos Salesforce/Focco', 'CML_FORMALIZACOES'],
    ['/comercial/marcas', 'Marcas e fluxos', 'CML_ESTRUTURA']]],
  ['Vendas', [['/vendas', 'Pedidos e notas de venda', 'MOV_VENDA'], ['/vendas/tabelas', 'Tabelas de preço', 'COM_TABELAS']]],
  // claude-1 — comercial
  ['CRM e vendas', [['/crm/leads', 'Leads', 'CRM_LEADS'], ['/crm/oportunidades', 'Oportunidades (kanban)', 'CRM_OPORTUNIDADES'],
    ['/crm/carteira', 'Carteira de clientes', 'CRM_CARTEIRA'], ['/crm/orcamentos', 'Orçamentos de venda', 'CRM_ORCAMENTOS'],
    ['/crm/politicas-desconto', 'Política de descontos', 'CRM_DESCONTOS'], ['/crm/simulador', 'Simulador de margem', 'CRM_SIMULADOR'],
    ['/crm/metas', 'Metas de vendas', 'CRM_METAS'], ['/crm/reservas', 'Reserva e disponibilidade', 'CRM_RESERVAS'],
    ['/crm/separacao', 'Separação de vendas', 'CRM_SEPARACAO'], ['/crm/faturamento', 'Faturamento agrupado', 'CRM_FATURAMENTO'],
    ['/crm/expedicao', 'Expedição comercial', 'CRM_EXPEDICAO'], ['/crm/trocas', 'Devoluções e trocas', 'CRM_TROCAS'],
    ['/crm/contratos', 'Contratos comerciais', 'CRM_CONTRATOS'], ['/crm/garantias', 'Pós-venda e garantia', 'CRM_GARANTIAS'],
    ['/crm/comissoes', 'Extrato de comissões', 'CRM_COMISSOES'], ['/crm/catalogo-b2b', 'Catálogo B2B', 'CRM_CATALOGO'],
    ['/crm/revops', 'Revenue operations', 'CRM_REVOPS'], ['/crm/equipes', 'Equipes e canais', 'CRM_EQUIPES']]],
  ['Estoque', [['/estoque/saldos', 'Saldos', 'EST_CONSULTAS'], ['/estoque/kardex', 'Kardex', 'EST_CONSULTAS'],
    ['/estoque/movimentos', 'Ajustes e transferências', 'MOV_ESTOQUE'], ['/estoque/locais', 'Locais de estoque', 'EST_LOCAIS'],
    // claude-2 — estoque e WMS
    ['/estoque/painel', 'Painel de estoque', 'EST_PAINEL'], ['/estoque/parametros', 'Parâmetros do estoque', 'EST_PARAMETROS'],
    ['/estoque/enderecos', 'Endereçamento', 'EST_ENDERECOS'], ['/estoque/reservas', 'Reservas', 'EST_RESERVAS'],
    ['/estoque/entradas', 'Entrada de materiais', 'EST_ENTRADAS'], ['/estoque/requisicoes', 'Requisição de consumo', 'EST_REQUISICOES'],
    ['/estoque/conferencias', 'Conferência física', 'EST_CONFERENCIAS'], ['/estoque/separacao', 'Separação (picking)', 'EST_SEPARACAO'],
    ['/estoque/expedicao', 'Packing e expedição', 'EST_EXPEDICAO'], ['/estoque/transferencias-filiais', 'Transferência entre filiais', 'EST_TRANSFERENCIAS'],
    ['/estoque/consignacoes', 'Consignação', 'EST_CONSIGNACAO'],  // claude-1 — fechamento
    ['/estoque/inventarios', 'Inventário', 'EST_INVENTARIO'], ['/estoque/ajustes', 'Ajuste de inventário', 'EST_AJUSTES'],
    ['/estoque/lotes', 'Lotes e rastreabilidade', 'EST_LOTES'], ['/estoque/series', 'Números de série', 'EST_SERIES'],
    ['/estoque/qualidade', 'Qualidade de recebimento', 'EST_QUALIDADE'], ['/estoque/reposicao', 'Reposição', 'EST_REPOSICAO'],
    ['/estoque/valorizacao', 'Valorização', 'EST_VALORIZACAO']]],
  // claude-2 — qualidade
  ['Qualidade', [['/qualidade/painel', 'Painel da qualidade', 'QUA_PAINEL'], ['/qualidade/planos', 'Plano de controle', 'QUA_PLANOS'],
    ['/qualidade/recebimento', 'Inspeção de recebimento', 'EST_QUALIDADE'], ['/qualidade/inspecoes', 'Inspeção em estoque', 'QUA_INSPECOES'],
    ['/qualidade/nao-conformidades', 'Não conformidades', 'QUA_NC'], ['/qualidade/quarentenas', 'Quarentena e liberação', 'QUA_QUARENTENA'],
    ['/qualidade/capas', 'Ação corretiva (CAPA)', 'QUA_CAPA'], ['/qualidade/auditorias', 'Auditorias internas', 'QUA_AUDITORIAS'],
    ['/qualidade/homologacoes', 'Homologação de fornecedores', 'QUA_HOMOLOGACAO'], ['/qualidade/calibracoes', 'Certificações e calibrações', 'QUA_CALIBRACAO'],
    ['/qualidade/reclamacoes', 'Reclamações e garantia', 'QUA_RECLAMACOES'], ['/qualidade/indicadores', 'Indicadores e melhorias', 'QUA_INDICADORES']]],
  // claude-2 — manutenção e facilities
  ['Manutenção', [['/manutencao/equipamentos', 'Equipamentos', 'MAN_EQUIPAMENTOS'], ['/manutencao/planos', 'Planos preventivos e calendário', 'MAN_PLANOS'],
    ['/manutencao/solicitacoes', 'Solicitações', 'MAN_SOLICITACOES'], ['/manutencao/ordens', 'Ordens de manutenção', 'MAN_ORDENS'],
    ['/manutencao/execucao', 'Execução da OS', 'MAN_EXECUCAO'], ['/manutencao/paradas', 'Paradas de equipamento', 'MAN_PARADAS'],
    ['/manutencao/pecas', 'Peças e ferramentas', 'MAN_PECAS'], ['/manutencao/contratos', 'Contratos de manutenção', 'MAN_CONTRATOS'],
    ['/manutencao/inspecoes', 'Inspeção de facilities', 'MAN_INSPECOES'], ['/manutencao/indicadores', 'Indicadores', 'MAN_INDICADORES'],
    ['/manutencao/parametros', 'Parâmetros', 'MAN_PARAMETROS']]],
  // claude-2 — projetos e obras
  ['Projetos e obras', [['/projetos/portfolio', 'Portfólio de projetos', 'PRJ_PORTFOLIO'], ['/projetos/cadastro', 'Cadastro do projeto', 'PRJ_PROJETOS'],
    ['/projetos/eap', 'Estrutura analítica (EAP)', 'PRJ_EAP'], ['/projetos/cronograma', 'Cronograma e marcos', 'PRJ_CRONOGRAMA'],
    ['/projetos/alocacoes', 'Alocação de recursos', 'PRJ_ALOCACOES'], ['/projetos/apontamentos', 'Apontamento de horas', 'PRJ_APONTAMENTOS'],
    ['/projetos/despesas', 'Despesas do projeto', 'PRJ_DESPESAS'], ['/projetos/consumos', 'Consumo de material', 'PRJ_CONSUMOS'],
    ['/projetos/medicoes', 'Medição de obra e contrato', 'PRJ_MEDICOES'], ['/projetos/mudancas', 'Mudança de escopo', 'PRJ_MUDANCAS'],
    ['/projetos/riscos', 'Riscos e impedimentos', 'PRJ_RISCOS'], ['/projetos/entregas', 'Entrega e aceite', 'PRJ_ENTREGAS'],
    ['/projetos/encerramento', 'Encerramento do projeto', 'PRJ_ENCERRAMENTO'], ['/projetos/parametros', 'Parâmetros e importação', 'PRJ_PARAMETROS']]],
  // claude-2 — produção e MRP
  ['Produção e MRP', [['/producao/painel', 'Painel da produção', 'PRD_PAINEL'], ['/producao/centros', 'Centros de trabalho', 'PRD_CENTROS'],
    ['/producao/fichas', 'Ficha técnica (BOM)', 'PRD_FICHAS'], ['/producao/roteiros', 'Roteiro de fabricação', 'PRD_ROTEIROS'],
    ['/producao/mps', 'Plano mestre (MPS)', 'PRD_MPS'], ['/producao/mrp', 'Planejamento de materiais (MRP)', 'PRD_MRP'],
    ['/producao/ordens', 'Ordem de produção', 'PRD_ORDENS'], ['/producao/requisicoes', 'Requisição de materiais', 'PRD_REQUISICOES'],
    ['/producao/apontamentos', 'Apontamento de produção', 'PRD_APONTAMENTOS'], ['/producao/paradas', 'Paradas e perdas', 'PRD_PARADAS'],
    ['/producao/inspecoes', 'Inspeção em processo', 'PRD_INSPECOES'], ['/producao/entradas', 'Produto acabado e entrada', 'PRD_ENTRADAS'],
    ['/producao/custeio', 'Custeio industrial', 'PRD_CUSTEIO'], ['/producao/retrabalhos', 'Reprocessamento e retrabalho', 'PRD_RETRABALHO'],
    ['/producao/encerramento', 'Encerramento da OP', 'PRD_ENCERRAMENTO'], ['/producao/parametros', 'Parâmetros da produção', 'PRD_PARAMETROS']]],
  // lane D — logística e serviços
  ['Logística', [['/logistica/painel', 'Painel logístico', 'LOG_INDICADORES'],
    ['/logistica/rotas', 'Transportadoras, rotas e trânsito', 'LOG_ROTAS'],  // claude-1 — fechamento
    ['/logistica/fretes', 'Contratação de frete', 'LOG_FRETES'], ['/logistica/ordens', 'Ordens de transporte', 'LOG_TRANSPORTES'],
    ['/logistica/roteirizacao', 'Roteirização', 'LOG_TRANSPORTES'], ['/logistica/romaneios', 'Romaneio de carga', 'LOG_TRANSPORTES'],
    ['/logistica/rastreamento', 'Rastreamento de cargas', 'LOG_TRANSPORTES'], ['/logistica/consolidacao', 'Consolidação de cargas', 'LOG_TRANSPORTES'],
    ['/logistica/containers', 'Containers', 'LOG_CONTAINERS'], ['/logistica/ocorrencias', 'Ocorrências de transporte', 'LOG_ENTREGAS'],
    ['/logistica/comprovantes', 'Comprovantes de entrega', 'LOG_ENTREGAS'], ['/logistica/custos', 'Fretes e custos', 'LOG_CUSTOS'],
    ['/logistica/indicadores', 'Indicadores de entrega', 'LOG_INDICADORES']]],
  ['Serviços', [['/servicos/chamados', 'Chamados (kanban)', 'SRV_CHAMADOS'], ['/servicos/triagem', 'Triagem técnica', 'SRV_CHAMADOS'],
    ['/servicos/orcamentos', 'Orçamentos de serviço', 'SRV_ORCAMENTOS'], ['/servicos/ordens', 'Ordens de serviço', 'SRV_ORDENS'],
    ['/servicos/agenda', 'Agenda de técnicos', 'SRV_AGENDA'], ['/servicos/execucao', 'Execução e checklist', 'SRV_ORDENS'],
    ['/servicos/faturamento', 'Faturamento de serviços', 'SRV_FATURAMENTO'], ['/servicos/garantias', 'Garantias', 'SRV_GARANTIAS'],
    ['/servicos/sla', 'SLA e escalonamento', 'SRV_SLA'], ['/servicos/catalogo', 'Catálogo de serviços', 'SRV_CATALOGO'],
    ['/servicos/portal', 'Portal de atendimento', 'SRV_PORTAL']]],
  // lane D — contratos e jurídico  // claude-1
  ['Contratos e jurídico', [['/contratos/central', 'Central de contratos', 'CTR_CONTRATOS'],
    ['/contratos/contratos', 'Cadastro e minuta', 'CTR_CONTRATOS'], ['/contratos/obrigacoes', 'Cláusulas e obrigações', 'CTR_CLAUSULAS'],
    ['/contratos/assinaturas', 'Aprovação e assinatura', 'CTR_CONTRATOS'], ['/contratos/aditivos', 'Aditivos', 'CTR_ADITIVOS'],
    ['/contratos/reajustes', 'Reajuste e indexadores', 'CTR_ADITIVOS'], ['/contratos/medicoes', 'Medições contratuais', 'CTR_MEDICOES'],
    ['/contratos/renovacoes', 'Renovações e vencimentos', 'CTR_RENOVACOES'], ['/contratos/garantias', 'Garantias e seguros', 'CTR_GARANTIAS'],
    ['/contratos/rescisoes', 'Rescisão contratual', 'CTR_RESCISOES'], ['/juridico/processos', 'Processos judiciais', 'JUR_PROCESSOS'],
    ['/juridico/procuracoes', 'Procurações', 'JUR_PROCURACOES']]],
  // claude-1 — portais (retaguarda; o acesso externo é /portal-cliente e /portal-fornecedor)
  ['Portais externos', [['/portais/contas', 'Contas dos portais', 'PTL_CONTAS'],
    ['/portais/cadastros', 'Autocadastro e alterações', 'PTL_CONTAS'], ['/portais/ecommerce', 'E-commerce: configuração e pedidos', 'PTL_CLIENTE'],
    ['/portais/pagamentos', 'Pagamentos do checkout', 'PTL_PAGAMENTOS'],  // claude-1 — fechamento
    ['/portais/devolucoes', 'Devoluções do portal', 'PTL_CLIENTE'], ['/portais/avaliacoes', 'Avaliações dos clientes', 'PTL_CLIENTE'],
    ['/portais/fornecedores', 'Portal de fornecedores', 'PTL_FORNECEDOR']]],
  ['Fiscal', [['/fiscal/painel', 'Painel fiscal', 'FIS_LIVROS'], ['/fiscal/nfe', 'Monitor de NF-e', 'FIS_NFE'],
    ['/fiscal/nfce', 'NFC-e (PDV)', 'FIS_NFCE'], ['/fiscal/nfse', 'NFS-e', 'FIS_NFSE'], ['/fiscal/cte', 'CT-e', 'FIS_CTE'],
    ['/fiscal/mdfe', 'MDF-e', 'FIS_MDFE'], ['/fiscal/complementares', 'NF-e complementar', 'FIS_COMPLEMENTAR'],
    ['/fiscal/devolucoes', 'Devoluções fiscais', 'FIS_DEVOLUCOES'], ['/fiscal/remessas', 'Remessas e retornos', 'FIS_REMESSAS'], ['/fiscal/inutilizacoes', 'Inutilização de numeração', 'FIS_NFE'],
    ['/fiscal/livros', 'Livros fiscais', 'FIS_LIVROS'], ['/fiscal/apuracao', 'Apuração de impostos', 'FIS_APURACAO'],
    ['/fiscal/difal', 'DIFAL por UF', 'FIS_LIVROS'], ['/fiscal/regras', 'Regras de tributação', 'FIS_REGRAS'],
    ['/fiscal/aliquotas', 'Alíquotas por UF', 'FIS_REGRAS'],
    ['/fiscal/certificados', 'Certificados digitais', 'FIS_CERTIFICADOS'],
    ['/fiscal/simulador', 'Simulador tributário', 'FIS_REGRAS'], ['/fiscal/auditoria', 'Auditoria fiscal', 'FIS_LIVROS'],
    ['/fiscal/retencoes', 'Retenções na fonte', 'FIS_RETENCOES'], ['/fiscal/obrigacoes', 'SPED e EFD-Reinf', 'FIS_SPED'],
    ['/fiscal/recebidos', 'Documentos recebidos (DF-e)', 'FIS_RECEBIDOS'],
    ['/fiscal/entradas-xml', 'Entrada de XML', 'FIS_ENTRADAS_XML'], ['/fiscal/reinf-envio', 'EFD-Reinf (envio)', 'FIS_SPED'],
    ['/fiscal/reforma', 'Reforma tributária (CBS/IBS)', 'FIS_REFORMA'], ['/fiscal/creditos', 'Créditos e benefícios', 'FIS_CONCILIACAO'],
    ['/fiscal/conciliacao', 'Conciliação fiscal', 'FIS_CONCILIACAO'], ['/fiscal/malha', 'Malha fiscal', 'FIS_CONCILIACAO'],
    ['/fiscal/obrigacoes-acessorias', 'Obrigações acessórias', 'FIS_OBRIGACOES']]],
  ['Financeiro', [['/financeiro/painel', 'Painel financeiro', 'FIN_TITULOS'],
    ['/financeiro/receber', 'Contas a receber', 'FIN_TITULOS'], ['/financeiro/pagar', 'Contas a pagar', 'FIN_TITULOS'],
    ['/financeiro/alocacao', 'Baixa com alocação', 'FIN_TITULOS'], ['/financeiro/encontros', 'Encontro de contas', 'FIN_TITULOS'],
    ['/financeiro/adiantamentos', 'Adiantamentos', 'FIN_TITULOS'], ['/financeiro/renegociacao', 'Renegociação', 'FIN_TITULOS'],
    ['/financeiro/caixa', 'Caixa e tesouraria', 'FIN_EXTRATO'],
    ['/financeiro/aprovacoes', 'Aprovações financeiras', 'FIN_TITULOS'],
    ['/financeiro/programacao', 'Programação de pagamentos', 'FIN_PROGRAMACAO'],
    ['/financeiro/cobranca', 'Cobrança e inadimplência', 'FIN_COBRANCA'], ['/financeiro/aging', 'Aging', 'FIN_TITULOS'],
    ['/financeiro/recorrentes', 'Pagamentos recorrentes', 'FIN_RECORRENTES'],
    ['/financeiro/emprestimos', 'Empréstimos e financiamentos', 'FIN_EMPRESTIMOS'],
    ['/financeiro/prestacoes', 'Prestação de contas', 'FIN_PRESTACAO'],
    ['/financeiro/extrato', 'Extrato de caixa', 'FIN_EXTRATO'], ['/financeiro/fluxo', 'Fluxo de caixa', 'FIN_FLUXO'],
    ['/financeiro/contas', 'Contas bancárias', 'FIN_CONTAS'], ['/financeiro/tipos-documento', 'Tipos de documento', 'FIN_PARAMETROS'],
    ['/financeiro/parametros', 'Parâmetros', 'FIN_PARAMETROS']]],
  ['Bancário', [['/bancario/pagamentos', 'Fábrica de pagamentos', 'BAN_PAGAMENTOS'],
    ['/bancario/retornos', 'Retornos e conciliação', 'BAN_PAGAMENTOS'],
    ['/bancario/convenios', 'Convênios e favorecidos', 'BAN_CONVENIOS'],
    ['/bancario/conciliacao', 'Conciliação bancária (OFX)', 'FIN_EXTRATO'], ['/bancario/canais', 'Canais com o banco (SFTP, API, Open Finance)', 'BAN_CANAIS']]],
  ['Cobrança', [['/cobranca/boletos', 'Boletos', 'COB_BOLETOS'], ['/cobranca/pix', 'Recebimento Pix', 'COB_PIX'],
    ['/cobranca/cartoes', 'Cartões e adquirentes', 'COB_CARTOES'],
    ['/cobranca/convenios', 'Convênios de cobrança', 'COB_CONVENIOS']]],
  ['Contábil', [['/contabil/painel', 'Painel contábil', 'CTB_RELATORIOS'], ['/contabil/lancamentos', 'Lançamentos', 'CTB_LANCAMENTOS'],
    ['/contabil/lotes', 'Lotes de contabilização', 'CTB_LANCAMENTOS'], ['/contabil/competencia', 'Provisões e competência', 'CTB_LANCAMENTOS'],
    ['/contabil/conciliacao', 'Conciliação contábil', 'CTB_RELATORIOS'], ['/contabil/fechamento', 'Fechamento contábil', 'CTB_PERIODOS'],
    ['/contabil/demonstracoes', 'DFC, DMPL, Diário e ECD', 'CTB_RELATORIOS'], ['/contabil/consolidacao', 'Consolidação', 'CTB_RELATORIOS'], ['/contabil/balancete', 'Balancete', 'CTB_RELATORIOS'],
    ['/contabil/razao', 'Razão', 'CTB_RELATORIOS'], ['/contabil/dre', 'DRE', 'CTB_RELATORIOS'],
    ['/contabil/receitas', 'Reconhecimento de receita', 'CTB_RECEITAS'], ['/contabil/dimensoes', 'Dimensões de análise', 'CTB_DIMENSOES'],
    ['/contabil/eventos-baixa', 'Eventos de baixa e encargos', 'CTB_PARAMETROS'], ['/contabil/espelhos', 'Espelhos intercompany', 'CTB_RELATORIOS'],
    ['/contabil/balanco', 'Balanço patrimonial', 'CTB_RELATORIOS'], ['/contabil/orcamento', 'Orçado x realizado', 'CTB_ORCAMENTO'],
    ['/contabil/periodos', 'Períodos e apuração', 'CTB_PERIODOS'], ['/contabil/plano', 'Plano de contas', 'CTB_PLANO'],
    ['/contabil/centros-custo', 'Centros de custo', 'CTB_PLANO'], ['/contabil/historicos', 'Históricos padrão', 'CTB_PLANO'],
    ['/contabil/eventos', 'Eventos de integração', 'CTB_PARAMETROS'], ['/contabil/parametros', 'Parâmetros de integração', 'CTB_PARAMETROS']]],
  ['Tesouraria', [['/tesouraria/posicao', 'Posição e fluxo projetado', 'TES_POSICAO'], ['/tesouraria/aplicacoes', 'Aplicações financeiras', 'TES_APLICACOES'],
    ['/tesouraria/cambio', 'Câmbio e variação cambial', 'TES_CAMBIO'], ['/tesouraria/recebiveis', 'Cessão e antecipação', 'TES_RECEBIVEIS'],
    ['/tesouraria/intercompany', 'Intercompany e pooling', 'TES_INTERCOMPANY'], ['/tesouraria/garantias', 'Garantias', 'TES_GARANTIAS'],
    ['/tesouraria/fechamento', 'Fechamento financeiro', 'TES_FECHAMENTO'], ['/tesouraria/indices', 'Índices, pós-fixado e reajuste', 'TES_INDICES'],
    ['/tesouraria/regua', 'Régua de cobrança', 'TES_REGUA']]],
  ['Controladoria', [['/controladoria/orcamento', 'Orçamento empresarial', 'CTL_ORCAMENTO'],
    ['/controladoria/propostas', 'Propostas orçamentárias', 'CTL_ORCAMENTO'], ['/controladoria/rentabilidade', 'Rentabilidade por segmento', 'CTL_ORCAMENTO'],
    ['/controladoria/capex', 'CAPEX', 'CTL_CAPEX'], ['/controladoria/rateios', 'Custos e rateios', 'CTL_RATEIOS'],
    ['/controladoria/indicadores', 'Metas e indicadores', 'CTL_INDICADORES']]],
  // claude-2 — patrimônio e ativo imobilizado
  ['Patrimônio', [['/patrimonio/painel', 'Painel patrimonial', 'PAT_PAINEL'], ['/patrimonio/bens', 'Bens', 'PAT_BENS'],
    ['/patrimonio/aquisicoes', 'Aquisição e incorporação', 'PAT_AQUISICOES'], ['/patrimonio/planos', 'Plano de depreciação', 'PAT_PLANOS'],
    ['/patrimonio/depreciacao', 'Cálculo de depreciação', 'PAT_DEPRECIACAO'], ['/patrimonio/transferencias', 'Transferências', 'PAT_TRANSFERENCIAS'],
    ['/patrimonio/inventarios', 'Inventário patrimonial', 'PAT_INVENTARIO'], ['/patrimonio/ajustes', 'Ajustes e reavaliações', 'PAT_AJUSTES'],
    ['/patrimonio/baixas', 'Baixa e alienação', 'PAT_BAIXAS'], ['/patrimonio/manutencoes', 'Manutenção do patrimônio', 'PAT_MANUTENCAO'],
    ['/patrimonio/seguros', 'Seguros', 'PAT_SEGUROS'], ['/patrimonio/relatorios', 'Relatórios', 'PAT_RELATORIOS'],
    ['/patrimonio/grupos', 'Grupos patrimoniais', 'PAT_GRUPOS'], ['/patrimonio/parametros', 'Parâmetros e importação', 'PAT_PARAMETROS']]],
  ['RH / Folha', [['/folha/funcionarios', 'Funcionários', 'RH_FUNCIONARIOS'], ['/folha/lancamentos', 'Lançamentos do mês', 'RH_LANCAMENTOS'],
    ['/folha/calculo', 'Cálculo da folha', 'RH_FOLHA'], ['/folha/ferias', 'Férias', 'RH_FERIAS'], ['/folha/rescisoes', 'Rescisões', 'RH_RESCISOES'],
    ['/folha/cargos', 'Cargos e remuneração', 'RH_REMUNERACAO'], ['/folha/departamentos', 'Departamentos', 'RH_CADASTROS'],
    ['/folha/eventos', 'Eventos (verbas)', 'RH_CADASTROS'], ['/folha/feriados', 'Feriados', 'RH_CADASTROS'],
    ['/folha/tabelas', 'Tabelas INSS/IRRF', 'RH_TABELAS'],
    // lane B
    ['/folha/movimentacoes', 'Movimentações e histórico', 'RH_MOVIMENTACOES'],
    ['/folha/identidades', 'Identidades e desligamento', 'RH_IDENTIDADES'],
    // lane B — RH
    ['/folha/painel', 'Painel de RH', 'RH_PAINEL'], ['/folha/auditoria', 'Auditoria trabalhista', 'RH_AUDITORIA'],
    ['/folha/vagas', 'Requisição de vaga', 'RH_VAGAS'], ['/folha/recrutamento', 'Recrutamento e seleção', 'RH_RECRUTAMENTO'],
    ['/folha/admissoes', 'Admissão', 'RH_ADMISSOES'], ['/folha/escalas', 'Escalas e jornadas', 'RH_ESCALAS'],
    ['/folha/ponto', 'Ponto eletrônico', 'RH_PONTO'], ['/folha/ponto/apuracao', 'Tratamento de ponto', 'RH_APURACAO'],
    ['/folha/afastamentos', 'Afastamentos e licenças', 'RH_AFASTAMENTOS'], ['/folha/beneficios', 'Benefícios', 'RH_BENEFICIOS'],
    ['/folha/decimo-terceiro', '13º salário', 'RH_FOLHA'], ['/folha/esocial', 'Eventos eSocial', 'RH_ESOCIAL'],
    ['/folha/sst', 'SST e medicina', 'RH_SST'], ['/folha/treinamentos', 'Treinamentos', 'RH_TREINAMENTOS'],
    ['/folha/desempenho', 'Avaliação de desempenho', 'RH_DESEMPENHO'], ['/folha/portal', 'Portal do colaborador', 'RH_PORTAL'],
    ['/folha/atendimento', 'Atendimento do RH', 'RH_ATENDIMENTO']]],
  // lane B
  ['Documentos', [['/documentos', 'Biblioteca documental', 'DOC_DOCUMENTOS'],
    ['/documentos/modelos', 'Modelos e templates', 'DOC_MODELOS'],
    ['/documentos/geracao', 'Geração automática', 'DOC_GERACAO'],
    ['/documentos/assinaturas', 'Assinaturas eletrônicas', 'DOC_ASSINATURAS'],
    ['/documentos/versoes', 'Gestão de versões', 'DOC_DOCUMENTOS'],
    ['/documentos/temporalidade', 'Prazo de guarda e descarte', 'DOC_TEMPORALIDADE'],
    ['/documentos/pesquisa', 'Pesquisa e auditoria', 'DOC_AUDITORIA'],
    ['/documentos/fiscal', 'Repositório fiscal eletrônico', 'DOC_FISCAL']]],
  ['Privacidade', [['/lgpd', 'Tratamentos de dados', 'LGPD_TRATAMENTOS'],
    ['/lgpd/consentimentos', 'Consentimentos', 'LGPD_CONSENTIMENTOS'],
    ['/lgpd/solicitacoes', 'Solicitações de titulares', 'LGPD_SOLICITACOES'],
    ['/lgpd/incidentes', 'Incidentes', 'LGPD_INCIDENTES'],
    ['/lgpd/bases', 'Bases legais e finalidades', 'LGPD_BASES'],
    ['/lgpd/operadores', 'Operadores', 'LGPD_OPERADORES'],
    ['/lgpd/retencao', 'Retenção e anonimização', 'LGPD_RETENCAO'],
    ['/lgpd/ripd', 'Relatório de impacto (RIPD)', 'LGPD_RIPD'],
    ['/lgpd/auditorias', 'Auditoria de compliance', 'LGPD_AUDITORIAS'],
    ['/lgpd/terceiros', 'Anticorrupção e terceiros', 'LGPD_TERCEIROS']]],
  ['Análise', [['/cubos', 'Cubos', 'CUBOS'], ['/consultas-sql', 'Consultas SQL', 'CONSULTAS_SQL']]],
  // claude-1 — BI
  ['BI e inteligência', [['/bi/executivo', 'Painel executivo', 'BI_PAINEL'], ['/bi/indicadores', 'Indicadores e desvios', 'BI_INDICADORES'],
    ['/bi/dashboards', 'Dashboards', 'BI_DASHBOARDS'], ['/bi/construtor', 'Construtor de relatórios', 'BI_RELATORIOS'],
    ['/bi/aging', 'Aging gerencial', 'BI_AGING'], ['/bi/margem', 'Margem e rentabilidade', 'BI_MARGEM'],
    ['/bi/fluxo', 'Projeção de caixa', 'BI_FLUXO'], ['/bi/previsoes', 'Previsão estatística', 'BI_PREVISOES'],
    ['/bi/anomalias', 'Detecção de anomalias', 'BI_ANOMALIAS'], ['/bi/alertas', 'Alertas gerenciais', 'BI_ALERTAS'],
    ['/bi/agendados', 'Relatórios agendados', 'BI_AGENDADOS'], ['/bi/auditoria', 'Auditoria de dados', 'BI_AUDITORIA']]],
  ['Portal', [['/portal', 'Minhas solicitações', 'POR_SOLICITACOES'], ['/portal/carrinho', 'Catálogo e carrinho', 'POR_SOLICITACOES'], ['/portal/politicas', 'Políticas da empresa', 'PAINEL']]],
  ['Aprovações', [['/workflow/tarefas', 'Central de tarefas', 'WKF_TAREFAS'],
    ['/workflow/processos', 'Processos e alçadas', 'WKF_PROCESSOS'],
    ['/workflow/delegacoes', 'Delegações', 'WKF_DELEGACOES'],
    ['/workflow/fluxos', 'Editor de fluxos', 'WKF_PROCESSOS'], ['/workflow/formularios', 'Formulários', 'WKF_PROCESSOS'],
    ['/workflow/excecoes', 'Exceções autorizadas', 'WKF_PROCESSOS'], ['/workflow/rotinas', 'Rotinas agendadas', 'WKF_PROCESSOS']]],
  ['Integrações', [['/integracoes/sistemas', 'Sistemas e credenciais', 'INT_SISTEMAS'],
    ['/integracoes/monitor', 'Monitor de integrações', 'INT_MONITOR'], ['/integracoes/resolucao', 'Resolução cadastral', 'INT_MONITOR'],
    ['/integracoes/traces', 'Trace das integrações', 'INT_MONITOR'],
    ['/integracoes/catalogo', 'Catálogo de APIs', 'INT_SISTEMAS'], ['/integracoes/mapeamentos', 'Mapeamentos', 'INT_SISTEMAS'],
    ['/integracoes/webhooks', 'Webhooks', 'INT_SISTEMAS'],
    ['/importacao', 'Central de importações', 'IMP_CARGAS'], ['/importacao/conectores', 'Conectores e agendamentos', 'IMP_CONECTORES'],
    ['/importacao/pendencias', 'Pendências e de-para', 'IMP_CARGAS'], ['/importacao/aprovacoes', 'Aprovação de cargas', 'IMP_CARGAS'],
    ['/importacao/historico', 'Histórico do legado', 'IMP_CARGAS'], ['/importacao/ponto', 'Marcações de ponto', 'IMP_CARGAS']]],
  ['Atlas do ERP', [['/atlas/telas', 'Telas e campos', 'ATLAS'],
    ['/atlas/campos', 'Contrato de campos', 'ATLAS'],
    ['/atlas/regras', 'Regras e integrações', 'ATLAS']]],
  ['Segurança', [['/seguranca/usuarios', 'Usuários e acessos', 'SEG_USUARIOS'], ['/seguranca/perfis', 'Perfis', 'SEG_PERFIS'],
    ['/seguranca/politica', 'Política de senha e MFA', 'SEG_POLITICA'], ['/seguranca/sessoes', 'Dispositivos e sessões', 'SEG_SESSOES'],
    ['/seguranca/auditoria', 'Auditoria', 'SEG_AUDITORIA'],
    ['/seguranca/escopos', 'Escopo por registro', 'SEG_ESCOPOS'],  // claude-1 — fechamento
    // claude-1 — lane B: segurança e identidades
    ['/seguranca/sod', 'Segregação de funções', 'SEG_SOD'], ['/seguranca/solicitacoes', 'Aprovação de acessos', 'SEG_SOLICITACOES'],
    ['/seguranca/concessoes', 'Acessos temporários e concessões', 'SEG_CONCESSOES'], ['/seguranca/revisoes', 'Revisão periódica de acesso', 'SEG_REVISOES'],
    ['/seguranca/desligamentos', 'Recertificação e desligamento', 'SEG_DESLIGAMENTOS'], ['/seguranca/sso', 'Login e SSO', 'SEG_SSO'],
    ['/seguranca/credenciais', 'Credenciais técnicas', 'SEG_CREDENCIAIS'], ['/seguranca/logs-imutaveis', 'Logs imutáveis', 'SEG_LOGS'],
    ['/seguranca/incidentes', 'Incidentes de segurança', 'SEG_INCIDENTES'], ['/seguranca/mfa', 'Meu MFA', 'PAINEL']]],
  // claude-1 — lane B: administração técnica
  ['Administração técnica', [['/administracao/saude', 'Saúde dos serviços', 'ADM_MONITOR'], ['/administracao/configuracoes', 'Configurações globais', 'ADM_CONFIG'],
    ['/administracao/parametros-filial', 'Parâmetros por empresa/filial', 'ADM_CONFIG'], ['/administracao/feature-flags', 'Feature flags', 'ADM_FLAGS'],
    ['/administracao/filas', 'Filas de processamento', 'ADM_OPERACAO'], ['/administracao/tarefas', 'Tarefas agendadas', 'ADM_OPERACAO'],
    ['/administracao/execucoes', 'Histórico de execução', 'ADM_OPERACAO'], ['/administracao/banco', 'Monitor do banco', 'ADM_MONITOR'],
    ['/administracao/backups', 'Backup e restauração', 'ADM_BACKUP'], ['/administracao/versoes', 'Versões', 'ADM_VERSOES'],
    ['/administracao/parametros-integracao', 'Parâmetros de integração', 'ADM_INTEGRACAO'], ['/administracao/storage', 'Storage de documentos', 'ADM_MONITOR'],
    ['/administracao/logs', 'Gerenciamento de logs', 'ADM_LOGS'], ['/administracao/homologacao', 'Homologação', 'ADM_HOMOLOGACAO'],
    ['/administracao/incidentes', 'Incidentes, problemas e mudanças', 'ADM_ITSM'], ['/administracao/extensoes', 'Extensões e licenças', 'ADM_EXTENSOES'],
    ['/administracao/retencao-auditoria', 'Retenção da auditoria', 'SEG_RETENCAO']]],
  ['Corporativo', [['/corporativo/grupos', 'Grupo econômico', 'CORP_GRUPOS'], ['/corporativo/unidades', 'Unidades de negócio', 'CORP_UNIDADES'],
    ['/corporativo/centros-resultado', 'Centros de resultado', 'CORP_UNIDADES'], ['/corporativo/moedas', 'Moedas e câmbio', 'CORP_MOEDAS'],
    ['/corporativo/calendario', 'Calendário corporativo', 'CORP_CALENDARIO'], ['/corporativo/sequencias', 'Central de sequências', 'CORP_SEQUENCIAS'], ['/corporativo/organograma', 'Organograma', 'CORP_ORGANOGRAMA'],
    ['/corporativo/politicas', 'Políticas corporativas', 'CORP_POLITICAS']]],
  ['Configurações', [['/config/coligadas', 'Coligadas', 'CFG_COLIGADAS'], ['/config/filiais', 'Filiais', 'CFG_FILIAIS'],
    ['/config/tipos-movimento', 'Tipos de movimento', 'CFG_TIPOS_MOV'], ['/config/parametros', 'Central de parâmetros', 'PLT_PARAMETROS'],
    ['/config/regras', 'Regras de negócio', 'PLT_REGRAS'], ['/config/tabelas', 'Tabelas de referência', 'PLT_TABELAS']]],
]

function Layout({ children }: { children: React.ReactNode }) {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const { me, pode } = useAuth()
  const [abertos, setAbertos] = useState<Record<string, boolean>>({})
  useEffect(() => {
    const grupo = MENU.find(([, itens]) => itens.some(([rota]) => pathname.startsWith(rota)))?.[0]
    if (grupo) setAbertos(a => ({ ...a, [grupo]: true }))
  }, [pathname])

  const visiveis = MENU.map(([g, itens]) => [g, itens.filter(([, , r]) => pode(r))] as [string, Item[]])
    .filter(([, itens]) => itens.length)

  return (
    <div className="layout">
      <nav className="sidebar">
        <div className="marca">ERP</div>
        {me.coligadas.length > 1 && (
          <select className="filial" value={me.coligada.id} onChange={e => trocarColigada(e.target.value)} aria-label="Coligada">
            {me.coligadas.map(c => <option key={c.id} value={c.id}>{c.codigo} - {c.nome}</option>)}
          </select>
        )}
        <select className="filial" value={getFilial() ?? ''} onChange={e => trocarFilial(e.target.value)} aria-label="Filial">
          <option value="">Todas as filiais</option>
          {me.filiais.map(f => <option key={f.id} value={f.id}>{f.codigo} - {f.nome}</option>)}
        </select>
        <Notificacoes />
        <NavLink to="/" end>Início</NavLink>
        {visiveis.map(([grupo, itens]) => (
          <div key={grupo}>
            <button className="grupo" onClick={() => setAbertos(a => ({ ...a, [grupo]: !a[grupo] }))}>
              {grupo}<span>{abertos[grupo] ? '−' : '+'}</span>
            </button>
            {abertos[grupo] && itens.map(([rota, nome]) => <NavLink key={rota} to={rota} end>{nome}</NavLink>)}
          </div>
        ))}
        <div className="usuario-rodape">{me.usuario.nome}{me.usuario.admin ? ' (admin)' : ''}</div>
        <button className="grupo" onClick={() => { sair(); navigate('/login') }}>Sair</button>
      </nav>
      <main className="conteudo">{children}</main>
    </div>
  )
}

function Protegido({ children }: { children: React.ReactNode }) {
  if (!getToken()) return <Navigate to="/login" replace />
  return <AuthProvider><Layout>{children}</Layout></AuthProvider>
}

const ROTAS: [string, React.ReactNode][] = [
  ['/', <Dashboard />],
  // claude-1 — comercial
  ['/crm/leads', <Crm.Leads />], ['/crm/oportunidades', <Crm.Oportunidades />], ['/crm/carteira', <Crm.Carteira />],
  ['/crm/orcamentos', <Crm.Orcamentos />], ['/crm/politicas-desconto', <Crm.PoliticasDesconto />],
  ['/crm/simulador', <Crm.SimuladorMargem />], ['/crm/metas', <Crm.Metas />], ['/crm/reservas', <Crm.Reservas />],
  ['/crm/separacao', <Crm.SeparacaoVendas />], ['/crm/faturamento', <Crm.FaturamentoAgrupado />],
  ['/crm/expedicao', <Crm.Expedicao />], ['/crm/trocas', <Crm.Trocas />], ['/crm/contratos', <Crm.ContratosComerciais />],
  ['/crm/garantias', <Crm.GarantiasItem />], ['/crm/comissoes', <Crm.ComissoesExtrato />],
  ['/crm/catalogo-b2b', <Crm.CatalogoB2B />], ['/crm/revops', <Crm.RevOps />], ['/crm/equipes', <Crm.EquipesCanais />],
  ['/cadastros/fornecedores', <Mst.Fornecedores />], ['/cadastros/credito', <Mst.CreditoClientes />],
  ['/cadastros/contatos', <Mst.ContatosEnderecos />], ['/cadastros/marcas', <Mst.MarcasFamilias />],
  ['/cadastros/unidades', <Mst.Unidades />], ['/cadastros/classificacoes-fiscais', <Mst.ClassificacoesFiscais />],
  ['/cadastros/parceiros', <C.Parceiros />], ['/cadastros/produtos', <C.Produtos />],
  ['/cadastros/grupos-estoque', <C.GruposEstoque />], ['/cadastros/grupos-parceiro', <C.GruposParceiro />],
  ['/cadastros/regioes', <C.Regioes />], ['/cadastros/produto-fornecedor', <C.ProdutoFornecedor />],
  ['/cadastros/vendedores', <C.Vendedores />], ['/cadastros/condicoes', <C.Condicoes />],
  ['/cadastros/naturezas', <C.Naturezas />],
  ['/compras', <Movimentos key="COMPRA" classe="COMPRA" titulo="Compras" />],
  ['/compras/requisicoes', <Requisicoes />],
  ['/compras/alcadas', <Alcadas />],
  ['/compras/compartilhadas', <ComprasCompartilhadas />],  // claude-1 — fechamento
  ['/compras/importar-xml', <ImportarXml />],
  // lane C — compras
  ['/compras/painel', <CmpS.PainelCompras />], ['/compras/fila', <CmpS.FilaRequisicoes />], ['/compras/triagem', <CmpS.Triagem />],
  ['/compras/categorias', <CmpS.CategoriasCompra />], ['/compras/rfq', <CmpS.Rfqs />], ['/compras/propostas', <CmpS.Propostas />],
  ['/compras/mapa', <CmpS.MapaComparativo />], ['/compras/negociacao', <CmpS.Negociacao />], ['/compras/aprovacao', <CmpE.AprovacaoCompra />],
  ['/compras/ordens', <CmpE.AcompanhamentoOcs />], ['/compras/contratos', <CmpS.ContratosFornecimento />],
  ['/compras/emergenciais', <CmpS.ComprasEmergenciais />], ['/compras/recebimentos', <CmpE.Recebimentos />],
  ['/compras/notas', <CmpE.NotasFornecedor />], ['/compras/divergencias', <CmpE.Divergencias />], ['/compras/devolucoes', <CmpE.Devolucoes />],
  ['/compras/homologacao', <CmpE.Homologacoes />], ['/compras/avaliacao', <CmpE.AvaliacoesFornecedor />], ['/compras/savings', <CmpE.Savings />],
  ['/compras/p2p', <CmpE.VisaoP2P />],
  ['/comercial/painel', <Cml.PainelComercial />],
  ['/comercial/formalizacoes', <Cml.Formalizacoes />], ['/comercial/dossies', <Cml.Dossies />],
  ['/comercial/orcamentos', <Cml.OrcamentosExternos />], ['/comercial/marcas', <Cml.Marcas />],
  ['/vendas', <Movimentos key="VENDA" classe="VENDA" titulo="Vendas" />],
  ['/vendas/tabelas', <TabelasPreco />],
  ['/estoque/movimentos', <Movimentos key="ESTOQUE" classe="ESTOQUE" titulo="Ajustes e transferências de estoque" />],
  ['/movimentos/:id', <MovimentoForm />],
  ['/estoque/saldos', <Saldos />], ['/estoque/kardex', <Kardex />], ['/estoque/locais', <C.Locais />],
  // claude-2 — estoque e WMS
  ['/estoque/painel', <Wms.PainelEstoque />], ['/estoque/parametros', <Wms.ParametrosEstoque />], ['/estoque/enderecos', <Wms.Enderecos />],
  ['/estoque/reservas', <Wms.Reservas />], ['/estoque/entradas', <Wms.EntradasMateriais />], ['/estoque/requisicoes', <Wms.RequisicoesConsumo />],
  ['/estoque/conferencias', <Wms.ConferenciasFisicas />], ['/estoque/separacao', <Wms.Separacoes />], ['/estoque/expedicao', <Wms.Expedicoes />],
  ['/estoque/consignacoes', <Consignacoes />],  // claude-1 — fechamento
  ['/logistica/rotas', <TransportadorasRotas />],  // claude-1 — fechamento
  ['/seguranca/escopos', <EscoposRegistro />],  // claude-1 — fechamento
  ['/estoque/transferencias-filiais', <Wms.TransferenciasFiliais />], ['/estoque/inventarios', <Wms.Inventarios />],
  ['/estoque/ajustes', <Wms.AjustesInventario />], ['/estoque/lotes', <Wms.Lotes />], ['/estoque/series', <Wms.NumerosSerie />],
  ['/estoque/qualidade', <Wms.QualidadeRecebimento />], ['/estoque/reposicao', <Wms.Reposicao />], ['/estoque/valorizacao', <Wms.Valorizacao />],
  // claude-2 — qualidade
  ['/qualidade/painel', <Qua.PainelQualidade />], ['/qualidade/planos', <Qua.PlanosControle />], ['/qualidade/recebimento', <Qua.InspecaoRecebimento />],
  ['/qualidade/inspecoes', <Qua.InspecoesEstoque />], ['/qualidade/nao-conformidades', <Qua.NaoConformidades />], ['/qualidade/quarentenas', <Qua.Quarentenas />],
  ['/qualidade/capas', <Qua.Capas />], ['/qualidade/auditorias', <Qua.AuditoriasInternas />], ['/qualidade/homologacoes', <Qua.HomologacaoQualidade />],
  ['/qualidade/calibracoes', <Qua.Calibracoes />], ['/qualidade/reclamacoes', <Qua.Reclamacoes />], ['/qualidade/indicadores', <Qua.IndicadoresQualidade />],
  // claude-2 — manutenção e facilities
  ['/manutencao/equipamentos', <Man.Equipamentos />], ['/manutencao/planos', <Man.PlanosPreventivos />], ['/manutencao/calendario', <Man.PlanosPreventivos />],
  ['/manutencao/solicitacoes', <Man.SolicitacoesManutencao />], ['/manutencao/ordens', <Man.OrdensManutencao />], ['/manutencao/execucao', <Man.ExecucaoOS />],
  ['/manutencao/paradas', <Man.ParadasEquipamento />], ['/manutencao/pecas', <Man.PecasManutencao />], ['/manutencao/contratos', <Man.ContratosManutencao />],
  ['/manutencao/inspecoes', <Man.InspecoesFacilities />], ['/manutencao/indicadores', <Man.IndicadoresManutencao />], ['/manutencao/parametros', <Man.ParametrosManutencao />],
  // claude-2 — projetos e obras
  ['/projetos/portfolio', <Prj.PortfolioProjetos />], ['/projetos/cadastro', <Prj.CadastroProjetos />], ['/projetos/eap', <Prj.EapProjeto />],
  ['/projetos/cronograma', <Prj.CronogramaProjeto />], ['/projetos/alocacoes', <Prj.AlocacoesProjeto />], ['/projetos/apontamentos', <Prj.ApontamentosProjeto />],
  ['/projetos/despesas', <Prj.DespesasProjeto />], ['/projetos/consumos', <Prj.ConsumosProjeto />], ['/projetos/medicoes', <Prj.MedicoesProjeto />],
  ['/projetos/mudancas', <Prj.MudancasEscopo />], ['/projetos/riscos', <Prj.RiscosProjeto />], ['/projetos/entregas', <Prj.EntregasProjeto />],
  ['/projetos/encerramento', <Prj.EncerramentoProjeto />], ['/projetos/parametros', <Prj.ParametrosProjetos />],
  // claude-2 — produção e MRP
  ['/producao/painel', <Prd.PainelProducao />], ['/producao/centros', <Prd.CentrosTrabalho />], ['/producao/fichas', <Prd.FichasTecnicas />],
  ['/producao/roteiros', <Prd.RoteirosFabricacao />], ['/producao/mps', <Prd.PlanoMestre />], ['/producao/mrp', <Prd.PlanejamentoMrp />],
  ['/producao/ordens', <Prd.OrdensProducao />], ['/producao/requisicoes', <Prd.RequisicoesMateriais />], ['/producao/apontamentos', <Prd.ApontamentosProducao />],
  ['/producao/paradas', <Prd.ParadasProducao />], ['/producao/inspecoes', <Prd.InspecoesProcesso />], ['/producao/entradas', <Prd.EntradasProducao />],
  ['/producao/custeio', <Prd.CusteioIndustrial />], ['/producao/retrabalhos', <Prd.RetrabalhosProducao />], ['/producao/encerramento', <Prd.EncerramentoOrdens />],
  ['/producao/parametros', <Prd.ParametrosProducao />],
  ['/fiscal/nfe', <MonitorNFe />], ['/fiscal/inutilizacoes', <Inutilizacoes />],
  ['/fiscal/livros', <Livros />], ['/fiscal/apuracao', <Apuracao />], ['/fiscal/difal', <Difal />],
  ['/fiscal/regras', <C.RegrasFiscais />], ['/fiscal/aliquotas', <AliquotasUF />],
  ['/fiscal/certificados', <Certificados />], ['/fiscal/painel', <FisG.PainelFiscal />],
  ['/fiscal/simulador', <FisG.SimuladorTributario />], ['/fiscal/auditoria', <FisG.AuditoriaFiscal />],
  ['/fiscal/retencoes', <FisG.Retencoes />], ['/fiscal/obrigacoes', <FisG.Obrigacoes />],
  ['/fiscal/recebidos', <FisG.DocumentosRecebidos />],
  ['/financeiro/receber', <Titulos key="R" tipo="RECEBER" />], ['/financeiro/pagar', <Titulos key="P" tipo="PAGAR" />],
  ['/financeiro/extrato', <Extrato />], ['/financeiro/fluxo', <FluxoCaixa />], ['/financeiro/contas', <C.ContasBancarias />],
  ['/financeiro/tipos-documento', <C.TiposDocumento />], ['/financeiro/parametros', <C.ParametrosFinanceiros />],
  ['/financeiro/programacao', <Fg.ProgramacaoPagamentos />], ['/financeiro/cobranca', <Fg.Cobranca />],
  ['/financeiro/aging', <Fg.Aging />], ['/financeiro/recorrentes', <Fg.Recorrentes />],
  ['/financeiro/emprestimos', <Fg.Emprestimos />], ['/financeiro/prestacoes', <Fg.PrestacaoContas />],
  ['/financeiro/painel', <Fg.PainelFinanceiro />], ['/financeiro/alocacao', <Fg.AlocacaoBaixa />],
  ['/financeiro/encontros', <Fg.EncontroContas />], ['/financeiro/adiantamentos', <Fg.Adiantamentos />],
  ['/financeiro/renegociacao', <Fg.Renegociacao />], ['/financeiro/caixa', <Fg.Caixa />],
  ['/financeiro/aprovacoes', <Fg.AprovacoesFinanceiras />],
  ['/contabil/receitas', <CtA.Receitas />], ['/contabil/dimensoes', <CtA.Dimensoes />], ['/contabil/eventos-baixa', <CtA.EventosBaixa />],
  ['/contabil/espelhos', <CtA.EspelhosConsolidacao />],
  ['/contabil/lancamentos', <Ct.Lancamentos />], ['/contabil/balancete', <Ct.Balancete />], ['/contabil/razao', <Ct.Razao />],
  ['/contabil/dre', <Ct.Dre />], ['/contabil/balanco', <Ct.Balanco />], ['/contabil/orcamento', <Ct.Orcamento />],
  ['/contabil/periodos', <Ct.Periodos />], ['/contabil/plano', <C.PlanoContas />],
  ['/contabil/centros-custo', <C.CentrosCusto />], ['/contabil/historicos', <C.Historicos />],
  ['/contabil/eventos', <C.EventosContabeis />], ['/contabil/parametros', <Ct.Parametros />],
  ['/bancario/canais', <CanaisBancarios />],
  ['/fiscal/nfce', <FDoc.NFCe />], ['/fiscal/nfse', <FDoc.NFSe />], ['/fiscal/cte', <FDoc.CTe />], ['/fiscal/mdfe', <FDoc.MDFe />],
  ['/fiscal/entradas-xml', <FAp.EntradasXml />], ['/fiscal/reinf-envio', <FAp.ReinfEnvio />], ['/fiscal/reforma', <FAp.Reforma />],
  ['/fiscal/creditos', <FAp.Creditos />], ['/fiscal/conciliacao', <FAp.ConciliacaoFiscal />], ['/fiscal/malha', <FAp.MalhaFiscal />],
  ['/fiscal/obrigacoes-acessorias', <FAp.ObrigacoesAcessorias />],
  ['/fiscal/complementares', <FDoc.Complementares />], ['/fiscal/devolucoes', <FDoc.Devolucoes />], ['/fiscal/remessas', <FDoc.Remessas />],
  ['/tesouraria/posicao', <Tes.Posicao />], ['/tesouraria/aplicacoes', <Tes.Aplicacoes />], ['/tesouraria/cambio', <Tes.Cambio />],
  ['/tesouraria/recebiveis', <Tes.Recebiveis />], ['/tesouraria/intercompany', <Tes.Intercompany />], ['/tesouraria/garantias', <Tes.Garantias />],
  ['/tesouraria/fechamento', <Tes.Fechamentos />], ['/tesouraria/indices', <Tes.Indices />], ['/tesouraria/regua', <Tes.Regua />],
  ['/controladoria/orcamento', <Ctl.Orcamento />], ['/controladoria/propostas', <Ctl.Propostas />],
  ['/controladoria/rentabilidade', <Ctl.Rentabilidade />], ['/controladoria/capex', <Ctl.Capex />],
  ['/controladoria/rateios', <Ctl.Rateios />], ['/controladoria/indicadores', <Ctl.Indicadores />],
  ['/contabil/painel', <CtG.PainelContabil />], ['/contabil/lotes', <CtG.Lotes />], ['/contabil/competencia', <CtG.Competencia />],
  ['/contabil/conciliacao', <CtG.ConciliacaoContabil />], ['/contabil/fechamento', <CtG.FechamentoContabil />],
  ['/contabil/demonstracoes', <CtG.Demonstracoes />], ['/contabil/consolidacao', <CtG.Consolidacao />],
  // claude-2 — patrimônio e ativo imobilizado
  ['/patrimonio/painel', <Pat.PainelPatrimonio />], ['/patrimonio/bens', <Pat.Bens />], ['/patrimonio/aquisicoes', <Pat.AquisicoesPatrimonio />],
  ['/patrimonio/planos', <Pat.PlanosDepreciacao />], ['/patrimonio/depreciacao', <Pat.Depreciacao />],
  ['/patrimonio/transferencias', <Pat.TransferenciasPatrimonio />], ['/patrimonio/inventarios', <Pat.InventariosPatrimonio />],
  ['/patrimonio/ajustes', <Pat.AjustesPatrimonio />], ['/patrimonio/baixas', <Pat.BaixasPatrimonio />],
  ['/patrimonio/manutencoes', <Pat.ManutencoesPatrimonio />], ['/patrimonio/seguros', <Pat.SegurosPatrimonio />],
  ['/patrimonio/relatorios', <Pat.RelatoriosPatrimonio />], ['/patrimonio/parametros', <Pat.ParametrosPatrimonio />],
  ['/patrimonio/grupos', <C.GruposPatrimoniais />],
  ['/folha/funcionarios', <C.Funcionarios />], ['/folha/lancamentos', <F.Lancamentos />], ['/folha/calculo', <F.Calculo />],
  ['/folha/ferias', <F.FeriasPage />], ['/folha/rescisoes', <F.Rescisoes />], ['/folha/cargos', <RH.CargosRemuneracao />],
  ['/folha/departamentos', <C.Departamentos />], ['/folha/eventos', <C.EventosFolha />], ['/folha/feriados', <C.Feriados />],
  ['/folha/tabelas', <F.TabelasLegais />],
  // lane B
  ['/folha/movimentacoes', <F.MovimentacoesRH />], ['/folha/identidades', <F.IdentidadesRH />],
  // lane B — RH
  ['/folha/painel', <RH.PainelRH />], ['/folha/auditoria', <RH.AuditoriaTrabalhista />], ['/folha/vagas', <RH.Vagas />],
  ['/folha/recrutamento', <RH.Recrutamento />], ['/folha/admissoes', <RH.Admissoes />], ['/folha/escalas', <RH.Escalas />],
  ['/folha/ponto', <RH.PontoEletronico />], ['/folha/ponto/apuracao', <RH.TratamentoPonto />], ['/folha/afastamentos', <RH.Afastamentos />],
  ['/folha/beneficios', <RH.Beneficios />], ['/folha/decimo-terceiro', <RH.DecimoTerceiro />], ['/folha/esocial', <RH.ESocial />],
  ['/folha/sst', <RH.SST />], ['/folha/treinamentos', <RH.Treinamentos />], ['/folha/desempenho', <RH.Desempenho />],
  ['/folha/portal', <RH.PortalColaborador />], ['/folha/atendimento', <RH.AtendimentoRH />],
  ['/documentos', <Documentos />],
  ['/lgpd', <LGPD />], ['/lgpd/consentimentos', <LGPD />],
  ['/lgpd/solicitacoes', <LGPD />], ['/lgpd/incidentes', <LGPD />],
  ['/documentos/modelos', <DocG.Modelos />], ['/documentos/geracao', <DocG.GeracaoDocumentos />],
  ['/documentos/assinaturas', <DocG.Assinaturas />], ['/documentos/versoes', <DocG.VersoesDocumentos />],
  ['/documentos/temporalidade', <DocG.Temporalidade />], ['/documentos/pesquisa', <DocG.PesquisaDocumental />],
  ['/documentos/fiscal', <DocG.RepositorioFiscal />],
  ['/lgpd/bases', <BasesLegais />], ['/lgpd/operadores', <Operadores />], ['/lgpd/retencao', <RetencaoAnonimizacao />],
  ['/lgpd/ripd', <RelatorioImpacto />], ['/lgpd/auditorias', <AuditoriaCompliance />], ['/lgpd/terceiros', <TerceirosAnticorrupcao />],
  // lane D — logística e serviços
  ['/logistica/painel', <Log.PainelLogistico />], ['/logistica/fretes', <Log.ContratacaoFrete />],
  ['/logistica/ordens', <Log.OrdensTransporte />], ['/logistica/roteirizacao', <Log.Roteirizacao />],
  ['/logistica/romaneios', <Log.Romaneios />], ['/logistica/rastreamento', <Log.Rastreamento />],
  ['/logistica/containers', <Log.Containers />], ['/logistica/consolidacao', <Log.Consolidacao />],
  ['/logistica/ocorrencias', <Log.Ocorrencias />], ['/logistica/comprovantes', <Log.Comprovantes />],
  ['/logistica/custos', <Log.CustosFrete />], ['/logistica/indicadores', <Log.IndicadoresEntrega />],
  ['/servicos/catalogo', <Srv.CatalogoServicos />], ['/servicos/chamados', <Srv.Chamados />],
  ['/servicos/triagem', <Srv.Triagem />], ['/servicos/orcamentos', <Srv.OrcamentosServico />],
  ['/servicos/ordens', <Srv.OrdensServico />], ['/servicos/agenda', <Srv.AgendaTecnicos />],
  ['/servicos/execucao', <Srv.ExecucaoChecklist />], ['/servicos/faturamento', <Srv.FaturamentoServicos />],
  ['/servicos/garantias', <Srv.Garantias />], ['/servicos/sla', <Srv.SlaEscalonamento />],
  ['/servicos/portal', <Srv.PortalAtendimento />],
  // lane D — contratos e jurídico  // claude-1
  ['/contratos/central', <Ctr.CentralContratos />], ['/contratos/contratos', <Ctr.CadastroContratos />],
  ['/contratos/obrigacoes', <Ctr.ClausulasObrigacoes />], ['/contratos/assinaturas', <Ctr.AprovacaoAssinatura />],
  ['/contratos/aditivos', <Ctr.Aditivos />], ['/contratos/reajustes', <Ctr.Reajustes />],
  ['/contratos/medicoes', <Ctr.MedicoesContratuais />], ['/contratos/renovacoes', <Ctr.RenovacoesVencimentos />],
  ['/contratos/garantias', <Ctr.GarantiasSeguros />], ['/contratos/rescisoes', <Ctr.RescisaoContratual />],
  ['/juridico/processos', <Ctr.ProcessosJudiciais />], ['/juridico/procuracoes', <Ctr.Procuracoes />],
  // claude-1 — portais
  ['/portais/contas', <Ptl.Contas />], ['/portais/cadastros', <Ptl.Cadastros />], ['/portais/ecommerce', <Ptl.Ecommerce />], ['/portais/pagamentos', <Ptl.PagamentosPortal />],
  ['/portais/devolucoes', <Ptl.DevolucoesPortal />], ['/portais/avaliacoes', <Ptl.AvaliacoesPortal />],
  ['/portais/fornecedores', <Ptl.FornecedoresPortal />],
  ['/cubos', <Cubos />], ['/consultas-sql', <ConsultasSQL />],
  // claude-1 — BI
  ['/bi/executivo', <Bi.PainelExecutivo />], ['/bi/indicadores', <Bi.Indicadores />], ['/bi/dashboards', <Bi.Dashboards />],
  ['/bi/construtor', <Bi.ConstrutorRelatorios />], ['/bi/aging', <Bi.AgingBI />], ['/bi/margem', <Bi.MargemBI />],
  ['/bi/fluxo', <Bi.FluxoBI />], ['/bi/previsoes', <Bi.Previsoes />], ['/bi/anomalias', <Bi.Anomalias />],
  ['/bi/alertas', <Bi.AlertasGerenciais />], ['/bi/agendados', <Bi.RelatoriosAgendados />], ['/bi/auditoria', <Bi.AuditoriaDados />],
  ['/portal', <Portal />], ['/portal/carrinho', <PorC.Carrinho />], ['/cadastros/ficha-tecnica', <FichaTecnicaProdutos />], ['/portal/politicas', <Corp.MinhasPoliticas />],
  ['/corporativo/grupos', <Corp.Grupos />], ['/corporativo/unidades', <Corp.Unidades />],
  ['/corporativo/centros-resultado', <Corp.CentrosResultado />], ['/corporativo/moedas', <Corp.Moedas />],
  ['/corporativo/calendario', <Corp.Calendario />], ['/corporativo/sequencias', <Corp.Sequencias />], ['/corporativo/organograma', <Corp.Organograma />],
  ['/corporativo/politicas', <Corp.Politicas />],
  ['/workflow/tarefas', <Wkf.Tarefas />], ['/workflow/processos', <Wkf.Processos />],
  ['/workflow/delegacoes', <Wkf.Delegacoes />],
  ['/workflow/fluxos', <WkfEd.EditorFluxos />], ['/workflow/formularios', <WkfEd.DesignerFormularios />],
  ['/workflow/excecoes', <WkfEd.Excecoes />], ['/workflow/rotinas', <WkfEd.Rotinas />],
  ['/integracoes/sistemas', <Int.Sistemas />], ['/integracoes/monitor', <Int.Monitor />],
  ['/integracoes/resolucao', <IntA.ResolucaoCadastral />], ['/integracoes/traces', <IntA.Traces />],
  ['/config/parametros', <Plt.CentralParametros />], ['/config/regras', <Plt.MotorRegras />], ['/config/tabelas', <Plt.TabelasReferencia />],
  ['/integracoes/catalogo', <Int.CatalogoApis />], ['/integracoes/mapeamentos', <Int.Mapeamentos />],
  ['/integracoes/webhooks', <Int.Webhooks />],
  ['/importacao', <Importacao />], ['/importacao/conectores', <ImpA.Conectores />], ['/importacao/pendencias', <ImpA.PendenciasImportacao />],
  ['/importacao/aprovacoes', <ImpA.AprovacoesCarga />], ['/importacao/historico', <ImpA.HistoricoLegado />], ['/importacao/ponto', <ImpA.MarcacoesPonto />],
  ['/bancario/convenios', <Ban.Convenios />], ['/bancario/pagamentos', <Ban.Pagamentos />],
  ['/bancario/retornos', <Ban.Retornos />], ['/bancario/conciliacao', <ConciliacaoBancaria />],
  ['/cobranca/boletos', <Cob.Boletos />], ['/cobranca/pix', <Cob.PixCobranca />], ['/cobranca/cartoes', <Cob.Cartoes />],
  ['/cobranca/convenios', <Cob.ConveniosCobranca />],
  ['/atlas/telas', <At.AtlasTelas />], ['/atlas/campos', <At.AtlasCampos />],
  ['/atlas/regras', <At.AtlasRegras />],
  ['/seguranca/usuarios', <Seg.Usuarios />], ['/seguranca/perfis', <Seg.Perfis />], ['/seguranca/politica', <><Seg.Politica /><SegI.PoliticaAcesso /></>],
  ['/seguranca/sessoes', <SegI.DispositivosSessoes />], ['/seguranca/auditoria', <Seg.Auditoria />],
  // claude-1 — lane B: segurança e identidades
  ['/seguranca/sod', <SegI.SegregacaoFuncoes />], ['/seguranca/solicitacoes', <SegI.AprovacaoAcessos />], ['/seguranca/concessoes', <SegI.AcessosConcessoes />],
  ['/seguranca/revisoes', <SegI.RevisaoAcessos />], ['/seguranca/desligamentos', <SegI.Desligamentos />], ['/seguranca/sso', <SegI.LoginSso />],
  ['/seguranca/credenciais', <SegI.CredenciaisTecnicas />], ['/seguranca/logs-imutaveis', <SegI.LogsImutaveis />], ['/seguranca/incidentes', <SegI.IncidentesSeguranca />],
  ['/seguranca/mfa', <SegI.MfaUsuario />],
  // claude-1 — lane B: administração técnica
  ['/administracao/saude', <Adm.SaudeServicos />], ['/administracao/configuracoes', <Adm.ConfiguracoesGlobais />], ['/administracao/parametros-filial', <Adm.ParametrosFilial />],
  ['/administracao/feature-flags', <Adm.FeatureFlags />], ['/administracao/filas', <Adm.FilasProcessamento />], ['/administracao/tarefas', <Adm.TarefasAgendadas />],
  ['/administracao/execucoes', <Adm.HistoricoExecucao />], ['/administracao/banco', <Adm.MonitorBanco />], ['/administracao/backups', <Adm.Backups />],
  ['/administracao/versoes', <Adm.Versoes />], ['/administracao/parametros-integracao', <Adm.ParametrosIntegracao />], ['/administracao/storage', <Adm.StorageDocumentos />],
  ['/administracao/logs', <Adm.GerenciamentoLogs />], ['/administracao/homologacao', <Adm.Homologacao />], ['/administracao/incidentes', <Adm.Itsm />],
  ['/administracao/extensoes', <Adm.Extensoes />],
  ['/administracao/retencao-auditoria', <RetencaoAuditoria />],  // claude-1 — produção
  ['/config/coligadas', <Seg.Coligadas />], ['/config/filiais', <C.Filiais />], ['/config/tipos-movimento', <C.TiposMovimento />],
]

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/assinar/:token" element={<DocG.AssinaturaPublica />} />{/* lane B: páginas públicas */}
      <Route path="/verificar-assinatura/:codigo" element={<DocG.VerificacaoAssinatura />} />
      <Route path="/sso/callback" element={<SegI.SsoCallback />} />{/* claude-1: retorno do SSO */}
      <Route path="/portal-cliente/*" element={<PortalCliente />} />{/* claude-1 — portais: acesso externo, fora do layout interno */}
      <Route path="/portal-fornecedor/*" element={<PortalFornecedor />} />
      {ROTAS.map(([rota, el]) => <Route key={rota} path={rota} element={<Protegido>{el}</Protegido>} />)}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
