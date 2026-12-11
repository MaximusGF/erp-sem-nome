import { lazy, Suspense } from 'react'
import { Navigate, Outlet, Route, Routes } from 'react-router-dom'
import { getToken } from './api'
import { AuthProvider } from './auth'
import Casca, { Carregando } from './components/Casca'
import { Dialogos } from './components/Dialogo'

// Cada arquivo de página vira um pedaço próprio do build, baixado só quando uma tela dele é aberta.
// `modulo` devolve o módulo com cada componente exportado já preguiçoso (React.lazy), com os mesmos tipos de props.
function modulo<T extends object>(carregar: () => Promise<T>): T {
  let promessa: Promise<T> | undefined
  const cache: Record<string, unknown> = {}
  return new Proxy({}, {
    get: (_alvo, nome) => {
      if (typeof nome !== 'string') return undefined
      return cache[nome] ??= lazy(() => (promessa ??= carregar()).then(m => ({ default: (m as Record<string, any>)[nome] })))
    },
  }) as T
}

const Area = lazy(() => import('./pages/Area'))
const Login = lazy(() => import('./pages/Login'))
const RedefinirSenha = lazy(() => import('./pages/Login').then(m => ({ default: m.RedefinirSenha })))  // claude-2 — esqueci minha senha
const TotemPonto = lazy(() => import('./pages/ponto_facial').then(m => ({ default: m.TotemPonto })))  // claude-2 — tablet do ponto facial
const FluxoDiario = lazy(() => import('./pages/fluxo_diario'))  // claude-2 — fluxo de caixa diário
const Dashboard = lazy(() => import('./pages/Dashboard'))
const C = modulo(() => import('./pages/cadastros'))
const Movimentos = lazy(() => import('./pages/Movimentos'))
const MovimentoForm = lazy(() => import('./pages/MovimentoForm'))
const ImportarXml = lazy(() => import('./pages/ImportarXml'))
const { Requisicoes, Alcadas } = modulo(() => import('./pages/compras'))
const CmpS = modulo(() => import('./pages/compras_sourcing')) // lane C
const CmpE = modulo(() => import('./pages/compras_execucao')) // lane C
const { ComprasCompartilhadas } = modulo(() => import('./pages/compras_compartilhadas')) // claude-1 — fechamento
const { MonitorNFe, Inutilizacoes } = modulo(() => import('./pages/nfe'))
const TabelasPreco = lazy(() => import('./pages/TabelasPreco'))
const { Kardex, Saldos } = modulo(() => import('./pages/estoque'))
const Wms = modulo(() => import('./pages/estoque_wms')) // claude-2
const EstV10 = modulo(() => import('./pages/estoque_v10')) // claude-2 — V10 pacote A
const CmpV10 = modulo(() => import('./pages/compras_v10')) // claude-2 — V10 pacote A
const { Consignacoes } = modulo(() => import('./pages/estoque_consignacao')) // claude-1 — fechamento
const { TransportadorasRotas } = modulo(() => import('./pages/logistica_rotas')) // claude-1 — fechamento
const { AgendaEntrega } = modulo(() => import('./pages/logistica_agenda')) // claude-2 — V10 pacote A2
const { LeituraQR } = modulo(() => import('./pages/patrimonio_qr')) // claude-2 — V10 pacote A2
const { RetencaoAuditoria } = modulo(() => import('./pages/implantacao')) // claude-1 — produção
const Eng = modulo(() => import('./pages/engenharia')) // engenharia Bontempo
const EngOp = modulo(() => import('./pages/engenharia_operacao'))
const EngTec = modulo(() => import('./pages/engenharia_tecnico'))
const PrjC = modulo(() => import('./pages/projetos_complementos')) // domínio 16: linha de base, versões, vínculos
const QuaT = modulo(() => import('./pages/qualidade_tratamento')) // WF-06: tratamento da NC e eficácia da CAPA
const CmpF = modulo(() => import('./pages/compras_fornecedor_ciclo')) // WF-05: desenvolvimento de fornecedor
const SrvC = modulo(() => import('./pages/servicos_campo')) // WF-10: OS em campo e aceite
const Exp = modulo(() => import('./pages/expansao')) // domínios 31 a 35, BPM e TI
const FlS = modulo(() => import('./pages/fluxos_saneamento')) // fluxos F01–F18 e saneamento (F17)
const CorpMud = modulo(() => import('./pages/corporativo_mudancas')) // v5 01-01/01-05
const Gov = modulo(() => import('./pages/cadastros_governanca')) // v5 domínio 02
const PorS = modulo(() => import('./pages/portal_servicos')) // v5 domínio 03
const CmpV5 = modulo(() => import('./pages/compras_v5')) // v5 domínio 04
const OpV5 = modulo(() => import('./pages/v5_operacoes')) // v5 domínios 07/08
const Intel = modulo(() => import('./pages/inteligencia')) // IJP Intelligence
const CompOne = modulo(() => import('./pages/complementos_one')) // campos IJP One
const Dsv = modulo(() => import('./pages/desenvolvimento')) // RH — competências e PDI (v5/v6)
const DsvRH = modulo(() => import('./pages/desenvolvimento_rh')) // RH — domínio 14 completo
const Chat = lazy(() => import('./pages/chat'))
const { EscoposRegistro } = modulo(() => import('./pages/seguranca_escopo')) // claude-1 — fechamento
const Qua = modulo(() => import('./pages/qualidade')) // claude-2
const Man = modulo(() => import('./pages/manutencao')) // claude-2
const Prj = modulo(() => import('./pages/projetos')) // claude-2
const Prd = modulo(() => import('./pages/producao')) // claude-2
const PrdPosto = modulo(() => import('./pages/producao_posto')) // claude-2 — V10 pacote B
const { Apuracao, Difal, Livros, AliquotasUF } = modulo(() => import('./pages/fiscal'))
const Titulos = lazy(() => import('./pages/Titulos'))
const Extrato = lazy(() => import('./pages/Extrato'))
const FluxoCaixa = lazy(() => import('./pages/FluxoCaixa'))
const Ct = modulo(() => import('./pages/contabil'))
const CtA = modulo(() => import('./pages/contabil_avancado')) // lane A
const Pat = modulo(() => import('./pages/patrimonio')) // claude-2
const F = modulo(() => import('./pages/folha'))
const RH = modulo(() => import('./pages/rh')) // lane B — RH
const Cubos = lazy(() => import('./pages/Cubos'))
const ConsultasSQL = lazy(() => import('./pages/ConsultasSQL'))
const Certificados = lazy(() => import('./pages/Certificados'))
const Seg = modulo(() => import('./pages/seguranca'))
const At = modulo(() => import('./pages/atlas'))
const Wkf = modulo(() => import('./pages/workflow'))
const MeuV10 = modulo(() => import('./pages/meu_espaco_v10')) // claude-2 — V10 pacote D
const WkfEd = modulo(() => import('./pages/workflow_editor'))
const Int = modulo(() => import('./pages/integracoes'))
const IntA = modulo(() => import('./pages/integracoes_avancada')) // lane A
const Plt = modulo(() => import('./pages/plataforma')) // lane A
const PorC = modulo(() => import('./pages/portal_carrinho')) // lane A
const FichaTecnicaProdutos = lazy(() => import('./pages/produto_ficha')) // lane A
const Importacao = lazy(() => import('./pages/importacao'))
const ImpA = modulo(() => import('./pages/importacao_avancada')) // lane A
const Ban = modulo(() => import('./pages/bancario'))
const Portal = lazy(() => import('./pages/portal'))
const Cml = modulo(() => import('./pages/comercial'))
const Fg = modulo(() => import('./pages/financeiro_gestao'))
const Cob = modulo(() => import('./pages/cobranca'))
const FisG = modulo(() => import('./pages/fiscal_gestao'))
const CtG = modulo(() => import('./pages/contabil_gestao'))
const Ctl = modulo(() => import('./pages/controladoria'))
const Tes = modulo(() => import('./pages/tesouraria'))
const CanaisBancarios = lazy(() => import('./pages/bancario_canais'))
const BancosConectados = lazy(() => import('./pages/bancario_open_finance'))
const FDoc = modulo(() => import('./pages/fiscal_documentos'))
const FAp = modulo(() => import('./pages/fiscal_apuracao')) // lane A
const Corp = modulo(() => import('./pages/corporativo'))
const Mst = modulo(() => import('./pages/cadastros_mestres'))
const ConciliacaoBancaria = lazy(() => import('./pages/conciliacao'))
// lane B
const { Documentos } = modulo(() => import('./pages/documentos'))
const { LGPD } = modulo(() => import('./pages/lgpd'))
const DocG = modulo(() => import('./pages/documentos_gestao')) // lane B
const { AuditoriaCompliance, BasesLegais, Operadores, RelatorioImpacto, RetencaoAnonimizacao, TerceirosAnticorrupcao } = modulo(() => import('./pages/lgpd_compliance')) // lane B
// lane D
const Log = modulo(() => import('./pages/logistica'))
const Srv = modulo(() => import('./pages/servicos'))
const SrvV10 = modulo(() => import('./pages/servicos_v10')) // claude-2 — V10 pacote C2
const Ctr = modulo(() => import('./pages/contratos')) // claude-1
// claude-1 — lane B: segurança e identidades e administração técnica
const SegI = modulo(() => import('./pages/seguranca_identidades'))
const Adm = modulo(() => import('./pages/administracao'))
const Crm = modulo(() => import('./pages/crm')) // claude-1 — comercial
const Bi = modulo(() => import('./pages/bi')) // claude-1 — BI
// claude-1 — portais
const Ptl = modulo(() => import('./pages/portais'))
const D2 = modulo(() => import('./pages/rh_v10_d2')) // claude-2 — V10 pacote D2
const PF = modulo(() => import('./pages/ponto_facial')) // claude-2 — ponto facial (piloto)
const GestorImediato = lazy(() => import('./pages/gestor_imediato'))  // claude-2 — gestor imediato
const ModulosEmpresa = lazy(() => import('./pages/modulos_empresa'))  // claude-2 — módulos em uso por empresa
const CadastrosGrupo = lazy(() => import('./pages/cadastros_grupo'))  // claude-2 — PT10 (27/11): distribuição pelo administrador
const ENT = modulo(() => import('./pages/entregas')) // claude-2 — entregas por módulo (07/12/2026)
const RST = modulo(() => import('./pages/rastreio')) // claude-2 — rastreio do pedido e pós-venda (11/12/2026)
const TIP = modulo(() => import('./pages/ti_portal')) // claude-2 — Engenharia de Sistemas: portal, triagem, conhecimento
const TIA = modulo(() => import('./pages/ti_agil')) // claude-2 — Engenharia de Sistemas: portfólio, ágil, qualidade, releases, painéis
const V10E = modulo(() => import('./pages/v10_pacote_e')) // claude-2 — V10 pacote E
const PortalCliente = lazy(() => import('./pages/portal_cliente'))
const PortalFornecedor = lazy(() => import('./pages/portal_fornecedor'))

const ROTAS: [string, React.ReactNode][] = [
  ['/financeiro/fluxo-diario', <FluxoDiario />],  // claude-2 — fluxo de caixa diário
  ['/meu-espaco/ponto-facial', <PF.MeuPontoFacial />], ['/folha/ponto-facial', <PF.GestaoPontoFacial />], ['/folha/ponto-facial/minha-area', <PF.MinhaAreaPonto />], ['/folha/gestores', <GestorImediato />], ['/config/modulos', <ModulosEmpresa />], ['/config/cadastros-grupo', <CadastrosGrupo />],  // claude-2 — ponto facial (piloto), gestor, módulos em uso
  ['/comercial/rastreio', <RST.VendasRastreio />], ['/comercial/rastreio/whatsapp', <RST.WhatsAppRastreio />], ['/comercial/rastreio/pesquisas', <RST.PesquisasRastreio />], ['/comercial/rastreio/configuracao', <RST.ConfiguracaoRastreio />], ['/comercial/rastreio/:id', <RST.VendaRastreio />], ['/comercial/pos-venda', <RST.PosVenda />],  // claude-2 — rastreio e pós-venda
  ['/entregas', <ENT.CentralPedidos />], ['/entregas/:modulo', <ENT.PedidosSetor />], ['/entregas/:modulo/pedidos/:id', <ENT.PedidoDetalhe />], ['/entregas/:modulo/quadro', <ENT.QuadroSetor />], ['/entregas/:modulo/aprovacoes', <ENT.AprovacoesSetor />], ['/entregas/:modulo/painel', <ENT.PainelSetor />], ['/entregas/:modulo/configuracao', <ENT.ConfiguracaoSetor />],  // claude-2 — entregas por módulo
  ['/ti/portal', <TIP.PortalDemandas />], ['/ti/demandas/:id', <TIP.DemandaDetalhe />], ['/ti/triagem', <TIP.TriagemTI />], ['/ti/aprovacoes', <TIP.AprovacoesTI />], ['/ti/homologacoes', <TIP.HomologacoesTI />], ['/ti/conhecimento', <TIP.ConhecimentoTI />], ['/ti/incidentes', <TIP.IncidentesTI />],  // claude-2 — Engenharia de Sistemas
  ['/ti/portfolio', <TIA.PortfolioTI />], ['/ti/projetos/:id', <TIA.ProjetoDetalhe />], ['/ti/fila', <TIA.FilaTI />], ['/ti/sprints', <TIA.SprintsTI />], ['/ti/equipe', <TIA.EquipeTI />], ['/ti/revisoes', <TIA.RevisoesTI />], ['/ti/releases', <TIA.ReleasesTI />], ['/ti/painel', <TIA.PainelTI />], ['/ti/configuracao', <TIA.ConfiguracaoTI />],
  ['/', <Dashboard />], ['/area/:id', <Area />],
  // claude-1 — comercial
  ['/crm/leads', <Crm.Leads />], ['/crm/oportunidades', <Crm.Oportunidades />], ['/crm/carteira', <Crm.Carteira />], ['/crm/arquitetos', <Crm.FichaArquiteto />], ['/crm/qr-evento', <Crm.QrEvento />], // claude-2 — V10 pacote C
 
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
  ['/engenharia', <EngOp.InicioEngenharia />], ['/engenharia/contratos', <Eng.ContratosEngenharia />],
  ['/engenharia/contratos/:id', <Eng.ContratoEngenharia />], ['/engenharia/contratos/:id/relatorio', <Eng.RelatorioContrato />],
  ['/engenharia/agenda', <EngOp.AgendaEngenharia />], ['/engenharia/conferencia', <EngOp.ConferenciaEngenharia />],
  ['/engenharia/minhas-visitas', <EngOp.MinhasVisitas />], ['/engenharia/execucao', <EngOp.MinhasVisitas />],
  ['/engenharia/visitas/:id', <EngOp.VisitaEngenharia />], ['/engenharia/desenvolvimento', <EngTec.FilaDesenvolvimento />], ['/engenharia/aprovacoes', <EngOp.AprovacoesEngenharia />],
  ['/engenharia/alteracoes', <EngOp.AlteracoesEngenharia />], ['/engenharia/desvios', <EngOp.DesviosEngenharia />],
  ['/engenharia/indicadores', <EngOp.IndicadoresEngenharia />], ['/engenharia/cadastros', <EngOp.CadastrosEngenharia />],
  ['/engenharia/configuracoes', <EngOp.ConfiguracaoEngenharia />], ['/engenharia/auditoria', <EngOp.AuditoriaEngenharia />],
  ['/chat', <Chat />],
  ['/comercial/orcamentos', <Cml.OrcamentosExternos />], ['/comercial/marcas', <Cml.Marcas />],
  ['/vendas', <Movimentos key="VENDA" classe="VENDA" titulo="Vendas" />],
  ['/fiscal/notas-saida', <Movimentos key="VENDA-F" classe="VENDA" titulo="Notas fiscais de saída" />], ['/fiscal/notas-entrada', <Movimentos key="COMPRA-F" classe="COMPRA" titulo="Notas fiscais de entrada" />],  // claude-2 — Fiscal sozinho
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
  // claude-2 — V10 pacote A
  ['/estoque/agenda-doca', <EstV10.AgendaDoca />], ['/estoque/recebimento-bipagem', <EstV10.RecebimentoBipagem />], ['/estoque/ondas', <EstV10.Ondas />],
  ['/estoque/reposicao-automatica', <EstV10.ReposicaoAutomatica />], ['/estoque/inventario-ciclico', <EstV10.InventarioCiclico />],
  ['/compras/remessas', <CmpV10.RemessasOc />], ['/compras/recebimentos-provisorios', <CmpV10.RecebimentosProvisorios />],

  ['/logistica/agenda', <AgendaEntrega />], ['/patrimonio/leitura', <LeituraQR />],  // claude-2 — V10 pacote A2
  ['/seguranca/escopos', <EscoposRegistro />],  // claude-1 — fechamento
  ['/estoque/transferencias-filiais', <Wms.TransferenciasFiliais />], ['/estoque/inventarios', <Wms.Inventarios />],
  ['/estoque/ajustes', <Wms.AjustesInventario />], ['/estoque/lotes', <Wms.Lotes />], ['/estoque/series', <Wms.NumerosSerie />],
  ['/estoque/qualidade', <Wms.QualidadeRecebimento />], ['/estoque/reposicao', <Wms.Reposicao />], ['/estoque/valorizacao', <Wms.Valorizacao />],
  // claude-2 — qualidade
  ['/qualidade/painel', <Qua.PainelQualidade />], ['/qualidade/planos', <Qua.PlanosControle />], ['/qualidade/recebimento', <Qua.InspecaoRecebimento />],
  ['/qualidade/inspecoes', <Qua.InspecoesEstoque />], ['/qualidade/nao-conformidades', <Qua.NaoConformidades />], ['/qualidade/quarentenas', <Qua.Quarentenas />],
  ['/qualidade/capas', <Qua.Capas />], ['/qualidade/tratamento-nc', <QuaT.TratamentoNC />], ['/compras/desenvolvimento-fornecedores', <CmpF.DesenvolvimentoFornecedores />], ['/qualidade/eficacia-capa', <QuaT.EficaciaCapa />], ['/qualidade/auditorias', <Qua.AuditoriasInternas />], ['/qualidade/homologacoes', <Qua.HomologacaoQualidade />],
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
  ['/projetos/mudancas', <Prj.MudancasEscopo />], ['/projetos/riscos', <Prj.RiscosProjeto />], ['/projetos/entregas', <Prj.EntregasProjeto />], ['/projetos/linha-base', <PrjC.LinhaBaseProjeto />], ['/projetos/entregas-versoes', <PrjC.EntregasVersoes />], ['/projetos/vinculos', <PrjC.VinculosProjeto />],
  ['/projetos/encerramento', <Prj.EncerramentoProjeto />], ['/projetos/parametros', <Prj.ParametrosProjetos />],
  // claude-2 — produção e MRP
  ['/producao/painel', <Prd.PainelProducao />], ['/producao/centros', <Prd.CentrosTrabalho />], ['/producao/fichas', <Prd.FichasTecnicas />],
  ['/producao/roteiros', <Prd.RoteirosFabricacao />], ['/producao/mps', <Prd.PlanoMestre />], ['/producao/mrp', <Prd.PlanejamentoMrp />],
  ['/producao/ordens', <Prd.OrdensProducao />], ['/producao/requisicoes', <Prd.RequisicoesMateriais />], ['/producao/apontamentos', <Prd.ApontamentosProducao />],
  ['/producao/paradas', <Prd.ParadasProducao />], ['/producao/inspecoes', <Prd.InspecoesProcesso />], ['/producao/entradas', <Prd.EntradasProducao />],
  ['/producao/custeio', <Prd.CusteioIndustrial />], ['/producao/retrabalhos', <Prd.RetrabalhosProducao />], ['/producao/encerramento', <Prd.EncerramentoOrdens />],
  ['/producao/parametros', <Prd.ParametrosProducao />],
  ['/producao/posto', <PrdPosto.PostoProducao />], // claude-2 — V10 pacote B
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
  ['/bancario/canais', <CanaisBancarios />], ['/bancario/open-finance', <BancosConectados />],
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
  ['/rh/desenvolvimento', <Dsv.PainelDesenvolvimento />], ['/rh/competencias', <Dsv.Competencias />],
  ['/rh/pdi', <Dsv.ListaPDI />], ['/rh/pdi/:id', <Dsv.FichaPDI />], ['/rh/avaliacoes-competencia', <Dsv.AvaliacoesCompetencia />],
  ['/rh/meu-desenvolvimento', <Dsv.MeuDesenvolvimento />], ['/rh/requisitos-projetos', <Dsv.RequisitosProjetos />],
  ['/projetos/requisitos-competencia', <Dsv.RequisitosProjetos />],
  ['/rh/universidade', <DsvRH.Universidade />], ['/rh/capacidade', <DsvRH.Capacidade />], ['/rh/carreira', <DsvRH.Carreira />],
  ['/rh/minha-carreira', <DsvRH.MinhaCarreira />], ['/rh/onboarding', <DsvRH.OnboardingRH />], ['/rh/meu-onboarding', <DsvRH.OnboardingRH />],
  ['/rh/ciclos-desempenho', <DsvRH.CiclosDesempenho />], ['/rh/minhas-avaliacoes', <DsvRH.MinhasAvaliacoes />],
  ['/rh/pessoas-360', <DsvRH.Pessoas360 />], ['/rh/vagas-competencias', <DsvRH.VagasCompetencias />], ['/folha/sst-registros', <DsvRH.SSTRegistros />],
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
  ['/servicos/ordens', <Srv.OrdensServico />], ['/servicos/campo', <SrvC.CampoServicos />], ['/expansao', <Exp.IndiceExpansao />], ['/integracoes/fluxos', <FlS.MonitorFluxos />], ['/cadastros/saneamento', <FlS.SaneamentoCadastral />], ['/cadastros/governanca', <Gov.GovernancaCadastros />], ['/cadastros/parceiros/:id/360', <Gov.Cadastro360 />], ['/expansao/:tipo', <Exp.ListaExpansao />], ['/expansao/:tipo/:id', <Exp.FichaExpansao />], ['/servicos/agenda', <Srv.AgendaTecnicos />],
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
  ['/portal', <Portal />], ['/portal/carrinho', <PorC.Carrinho />], ['/portal/servicos', <PorS.default />], ['/compras/nc-fornecimento', <CmpV5.NcFornecimento />], ['/estoque/inspecao-retorno', <OpV5.InspecoesRetorno />], ['/cadastros/credito-aprovacoes', <OpV5.CreditoAprovacoes />], ['/fiscal/rejeicoes', <OpV5.RejeicoesNFe />], ['/inteligencia', <Intel.default />], ['/integracoes/identidades', <CompOne.Identidades />], ['/fiscal/regras-publicacao', <CompOne.RegrasFiscaisVersionadas />], ['/corporativo/perfil-filial', <CompOne.PerfilFilial />], ['/cadastros/produto-complemento', <CompOne.ComplementoProdutos />], ['/financeiro/bloqueios-pagamento', <CompOne.BloqueiosPagamento />], ['/bi/catalogo-indicadores', <CompOne.CatalogoIndicadores />], ['/fiscal/regras-versoes', <OpV5.VersoesRegrasFiscais />], ['/compras/ordens-versoes', <CmpV5.VersoesOrdem />], ['/cadastros/ficha-tecnica', <FichaTecnicaProdutos />], ['/portal/politicas', <Corp.MinhasPoliticas />],
  ['/corporativo/grupos', <Corp.Grupos />], ['/corporativo/unidades', <Corp.Unidades />],
  ['/corporativo/centros-resultado', <Corp.CentrosResultado />], ['/corporativo/moedas', <Corp.Moedas />],
  ['/corporativo/calendario', <Corp.Calendario />], ['/corporativo/sequencias', <Corp.Sequencias />], ['/corporativo/organograma', <Corp.Organograma />],
  ['/corporativo/politicas', <Corp.Politicas />], ['/corporativo/mudancas-organizacionais', <CorpMud.default />],
  ['/meu-espaco/ponto', <MeuV10.MeuPonto />], ['/folha/ponto/justificativas', <MeuV10.JustificativasPonto />], ['/meu-espaco/caixa', <MeuV10.CaixaUnica />], ['/meu-espaco/avisos', <MeuV10.CentralAvisos />], ['/meu-espaco/dossie', <MeuV10.MeuDossie />], ['/folha/dossie', <MeuV10.DossieFuncionario />], // claude-2 — V10 pacote D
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
  ['/seguranca/sessoes', <SegI.DispositivosSessoes />], ['/seguranca/auditoria', <Seg.Auditoria />], ['/seguranca/vigilancia', <Seg.VigilanciaLogs />],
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
  ['/administracao/retencao-auditoria', <RetencaoAuditoria />],  // claude-1 — produção
  // claude-2 — V10 pacote C2
  ['/servicos/pos-venda', <SrvV10.PosVenda />],
  ['/meu-espaco', <D2.MeuEspacoInicio />], ['/meu-espaco/jornada', <D2.MinhaJornada />], ['/meu-espaco/documentos', <D2.MeusDocumentos />], ['/meu-espaco/perfil', <D2.MeuPerfil />], // claude-2 — V10 pacote D2
  ['/folha/ponto-rep', <D2.PontoRep />], ['/folha/propostas-escala', <D2.PropostasEscala />], ['/rh/lacunas-sugestoes', <D2.LacunasSugestoes />], ['/rh/calibracao-sucessao', <D2.CalibracaoSucessao />], // claude-2 — V10 pacote D2
  ['/folha/elegibilidade-sst', <D2.ElegibilidadeSST />], ['/config/filiais-impacto', <D2.ImpactoFilial />], // claude-2 — V10 pacote D2
  ['/config/coligadas', <Seg.Coligadas />], ['/config/filiais', <C.Filiais />], ['/config/tipos-movimento', <C.TiposMovimento />],
  // claude-2 — V10 pacote E
  ['/documentos/classificacao', <V10E.ClassificacaoDocumentos />], ['/integracoes/incidentes', <V10E.IncidentesIntegracao />], ['/p/:codigo', <V10E.AbrirPorQr />],
]

/** Telas internas: exige login; a casca (menu, barra e usuário) fica montada enquanto se navega entre as telas. */
function Protegido() {
  if (!getToken()) return <Navigate to="/login" replace />
  return <AuthProvider><Casca><Outlet /></Casca></AuthProvider>
}

export default function App() {
  return (
    <Suspense fallback={<div className="carregando"><Carregando /></div>}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/redefinir-senha" element={<RedefinirSenha />} />{/* claude-2 — esqueci minha senha (pública) */}
        <Route path="/totem" element={<TotemPonto />} />{/* claude-2 — tablet do ponto facial (sem login: código do tablet) */}
        <Route path="/assinar/:token" element={<DocG.AssinaturaPublica />} />{/* lane B: páginas públicas */}
        <Route path="/verificar-assinatura/:codigo" element={<DocG.VerificacaoAssinatura />} />
        <Route path="/passaporte/:token" element={<Intel.PassaportePublico />} />{/* passaporte digital: página pública do QR */}
        <Route path="/evento/:token" element={<Crm.EventoPublico />} />{/* claude-2 — V10 pacote C: check-in público do QR do evento */}
        <Route path="/sso/callback" element={<SegI.SsoCallback />} />{/* claude-1: retorno do SSO */}
        <Route path="/portal-cliente/*" element={<PortalCliente />} />{/* claude-1 — portais: acesso externo, fora do layout interno */}
        <Route path="/portal-fornecedor/*" element={<PortalFornecedor />} />
        <Route element={<Protegido />}>
          {ROTAS.map(([rota, el]) => <Route key={rota} path={rota} element={el} />)}
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <Dialogos />
    </Suspense>
  )
}
