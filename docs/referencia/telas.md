# Telas do Atlas e onde estão no sistema

Situação de cada tela do catálogo funcional e a rota da interface que a implementa.

Totais: implementado 415

## Administração corporativa

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0001 | Grupo econômico | implementado | `/corporativo/grupos` | integrantes com participação; consolidação com não controladores |
| ERP-0002 | Empresas e coligadas | implementado | `/config/coligadas` |  |
| ERP-0003 | Filiais e estabelecimentos | implementado | `/config/filiais` |  |
| ERP-0004 | Unidades de negócio | implementado | `/corporativo/unidades` | empresas vinculadas com rateio e vigência |
| ERP-0005 | Departamentos e organograma | implementado | `/corporativo/organograma` | organograma com chefe, substituto, quadro e cadeia de chefia |
| ERP-0006 | Centros de custo | implementado | `/contabil/centros-custo` |  |
| ERP-0007 | Centros de resultado | implementado | `/corporativo/centros-resultado` | hierarquia, centros de custo, metas e desempenho pela rentabilidade |
| ERP-0008 | Moedas e câmbio | implementado | `/corporativo/moedas` | cotações por tipo, validade, conversão direta/inversa/triangulada |
| ERP-0009 | Calendários e feriados | implementado | `/corporativo/calendario` | nacionais calculados, RH, estaduais, municipais e da filial; expediente e exceção bancária |
| ERP-0010 | Sequências de documentos | implementado | `/corporativo/sequencias` | formato, avanço auditado, faixas reservadas e reinício anual ou mensal (documento fiscal não reinicia) |
| ERP-0011 | Políticas corporativas | implementado | `/corporativo/politicas` | revisões com aprovação segregada, anexo e ciência |

## Administração técnica

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0369 | Painel saúde serviços | implementado | `/administracao/saude` | API, banco, agendador, outbox e backup com p95 e taxa de erro da auditoria, limites de alerta, instância, ambiente e modo de manutenção |
| ERP-0370 | Configurações globais | implementado | `/administracao/configuracoes` | chaves tipadas com versões, alçada, restauração e leitura pelos módulos |
| ERP-0371 | Empresas e parâmetros por filial | implementado | `/administracao/parametros-filial` | valor efetivo filial > empresa > grupo > padrão com vigência sem sobreposição |
| ERP-0372 | Filas de processamento | implementado | `/administracao/filas` | outbox, webhooks recebidos, operações da API e e-mails em leitura; DLQ e reprocessamento do outbox |
| ERP-0373 | Tarefas agendadas | implementado | `/administracao/tarefas` | cron validado com próxima execução, tempo máximo, retentativas, habilitação e execução manual; o laço do agendador ainda roda tudo a cada intervalo |
| ERP-0374 | Histórico de execução | implementado | `/administracao/execucoes` | run id, correlation id, itens processados e rejeitados, erro sanitizado, tratativa, reexecução e CSV |
| ERP-0375 | Monitor banco de dados | implementado | `/administracao/banco` | tamanho, conexões, somente leitura, p95, requisições lentas, contagem de tabelas, métricas e dicionário de dados |
| ERP-0376 | Plano backup e restauração | implementado | `/administracao/backups` | backup SQLite on-line ou pg_dump, cifrado e com SHA-256, retenção, RPO/RTO e teste de restauração isolado |
| ERP-0377 | Gerenciamento de versões | implementado | `/administracao/versoes` | release com commit, checklist, rollback, aprovação segregada e homologação antes da produção |
| ERP-0378 | Feature flags | implementado | `/administracao/feature-flags` | rollout percentual determinístico, alvos por perfil e empresa, vigência e avaliação por usuário |
| ERP-0379 | Certificados digitais | implementado | `/fiscal/certificados` |  |
| ERP-0380 | Parâmetros de integração | implementado | `/administracao/parametros-integracao` | endpoint HTTPS em produção, timeout, retentativas, taxa, cofre, roteamentos e ativação após teste |
| ERP-0381 | Monitor de storage documentos | implementado | `/administracao/storage` | uso e objetos dos documentos e backups, acessos, falhas de upload e verificação de integridade por hash |
| ERP-0382 | Gerenciamento de logs | implementado | `/administracao/logs` | nível aplicado ao logger, PII mascarado e retenção mínima em produção, busca por correlation id e CSV |
| ERP-0383 | Homologação e dados fictícios | implementado | `/administracao/homologacao` | suítes fora da produção, dados sintéticos com CPF/CNPJ válidos e mascarados, casos e critério de aceite |

## BI analytics e inteligência

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0384 | Home executiva | implementado | `/bi/executivo` | painel por módulo com período anterior, KPIs com meta e desvio e rastreio de cada número até o documento |
| ERP-0385 | Construtor relatórios | implementado | `/bi/construtor` | dataset (cubo), campos, métricas, filtros, ordenação, limite, prévia, compartilhamento e exportação |
| ERP-0386 | Cubos analíticos | implementado | `/cubos` |  |
| ERP-0387 | Consultas SQL somente leitura | implementado | `/consultas-sql` |  |
| ERP-0388 | Dashboards configuráveis | implementado | `/bi/dashboards` | widgets de métrica, KPI e relatório (número, colunas, linha, medidor, tabela), layout, atualização e partilha |
| ERP-0389 | Relatórios financeiros aging | implementado | `/bi/aging` | saldo na data de corte pelas baixas, faixas configuráveis, juros, multa e desconto, por parceiro |
| ERP-0390 | Margem e rentabilidade | implementado | `/bi/margem` | margem de contribuição por SKU, marca, canal, vendedor, cliente ou nota: impostos, CMV, frete e comissão |
| ERP-0391 | Projeção de fluxo de caixa | implementado | `/bi/fluxo` | projeção diária com pedidos e recorrências, cenário e probabilidade de recebimento, saldo mínimo e alertas |
| ERP-0392 | Previsão estatística e IA | implementado | `/bi/previsoes` | média móvel, tendência linear e sazonal mensal com intervalo, MAPE fora da amostra e previsto × realizado |
| ERP-0393 | Detecção anomalias | implementado | `/bi/anomalias` | regras de valor atípico (z-score) e duplicidade por processo, alertas com revisão e decisão justificada |
| ERP-0394 | Alertas gerenciais | implementado | `/bi/alertas` | gatilho sobre métrica ou KPI na janela, notificação aos destinatários, reconhecimento e escalonamento |
| ERP-0395 | Relatórios agendados | implementado | `/bi/agendados` | cron/periodicidade com fuso, arquivo xlsx/pdf/csv por rotina, link protegido com validade e aviso |
| ERP-0396 | Auditoria de dados | implementado | `/bi/auditoria` | regras de integridade por entidade, inconsistências com encontrado × esperado, divergência e tratamento |

## Bancário e pagamentos

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0116 | Cadastro de convênios | implementado | `/bancario/convenios` |  |
| ERP-0117 | Cadastro de favorecidos | implementado | `/bancario/convenios` |  |
| ERP-0118 | Fábrica de pagamentos | implementado | `/bancario/pagamentos` |  |
| ERP-0119 | Central de remessas | implementado | `/bancario/pagamentos` |  |
| ERP-0120 | Geração de CNAB 240 | implementado | `/bancario/pagamentos` |  |
| ERP-0121 | Transmissão Host-to-Host | implementado | `/bancario/canais` | SFTP (chave/senha, impressão digital do servidor) e VAN por pasta; remessa entregue e retornos coletados pelo agendador |
| ERP-0122 | APIs bancárias | implementado | `/bancario/canais` | OAuth2 client credentials com mTLS, mapeamento configurável por operação e trilha de chamadas |
| ERP-0123 | Central de retornos | implementado | `/bancario/retornos` |  |
| ERP-0124 | Ordens bancárias | implementado | `/bancario/retornos` |  |
| ERP-0125 | Pagamento Pix empresarial | implementado | `/bancario/pagamentos` | Pix por CNAB (forma 45) ou por API com E2E; consulta confirma a liquidação |
| ERP-0126 | Pagamentos boleto | implementado | `/bancario/pagamentos` | código de barras da ficha do título ou do PDF; CNAB segmento J ou API |
| ERP-0127 | Conciliação bancária | implementado | `/bancario/retornos` |  |
| ERP-0128 | Extratos e transações | implementado | `/bancario/conciliacao` | importação OFX; extrato por API depende do banco |
| ERP-0129 | Monitor de pagamentos | implementado | `/bancario/retornos` |  |
| ERP-0130 | Rejeições e reprocessamentos | implementado | `/bancario/retornos` |  |
| ERP-0131 | Comprovantes bancários | implementado | `/bancario/pagamentos` | comprovante PDF da ordem liquidada |

## Cadastros mestres

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0012 | Pessoas e parceiros | implementado | `/cadastros/parceiros` |  |
| ERP-0013 | Fornecedores | implementado | `/cadastros/fornecedores` | homologação, certidões com validade, avaliação, bloqueio de compra/pagamento e bancos |
| ERP-0014 | Clientes | implementado | `/cadastros/credito` | perfil, limite por condição e por grupo, bloqueios manuais e regras, risco |
| ERP-0015 | Contatos e endereços | implementado | `/cadastros/contatos` | contatos por papel e endereços por tipo com principal e endereço fiscal |
| ERP-0016 | Produtos e serviços | implementado | `/cadastros/produtos` |  |
| ERP-0017 | Marcas e famílias | implementado | `/cadastros/marcas` | marca, família/grupo/subgrupo/linha, coleção, código legado e imagens |
| ERP-0018 | Unidades de medida | implementado | `/cadastros/unidades` | dimensão, fração, conversão geral e por produto |
| ERP-0019 | Condições de pagamento | implementado | `/cadastros/condicoes` |  |
| ERP-0020 | Tabelas de preço | implementado | `/vendas/tabelas` |  |
| ERP-0021 | Naturezas financeiras | implementado | `/cadastros/naturezas` |  |
| ERP-0022 | Plano de contas referencial | implementado | `/contabil/plano` |  |
| ERP-0023 | Classificações fiscais | implementado | `/cadastros/classificacoes-fiscais` | NCM com vigência, CFOP, CEST, cBenef e regras por UF |
| ERP-0024 | Contas bancárias mestres | implementado | `/financeiro/contas` |  |

## Comercial, CRM e vendas

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0180 | Dashboard comercial | implementado | `/comercial/painel` |  |
| ERP-0181 | Leads | implementado | `/crm/leads` | lead com pontuação, atividades, qualificação exige contato realizado, duplicidade por e-mail/documento e conversão em oportunidade |
| ERP-0182 | Oportunidades | implementado | `/crm/oportunidades` | kanban por estágio com probabilidade e ponderado; ganho gera o pedido de venda real e perda exige motivo |
| ERP-0183 | Carteira de clientes | implementado | `/crm/carteira` | carteira por vendedor (um dono por cliente, transferência com motivo), faturamento e margem 12 meses, dias sem compra, pipeline e orçamentos abertos; carteira por projeto em /comercial/dossies |
| ERP-0184 | Orçamento de vendas | implementado | `/crm/orcamentos` | orçamento próprio com versões, alçada de desconto, aceite, reserva com prazo e conversão em pedido de venda; importados de Salesforce/Focco seguem em /comercial/orcamentos |
| ERP-0185 | Simulador de margem | implementado | `/crm/simulador` | simulação avulsa por cenários: tributos pela regra fiscal ou alíquota, comissão, frete, custo, margem e avaliação na política de descontos |
| ERP-0186 | Tabelas e políticas de preço | implementado | `/vendas/tabelas` |  |
| ERP-0187 | Aprovação de desconto | implementado | `/comercial/formalizacoes` |  |
| ERP-0188 | Pedidos de venda | implementado | `/vendas` |  |
| ERP-0189 | Reserva e disponibilidade | implementado | `/crm/reservas` | reserva comercial com validade de até 30 dias, prorrogação limitada, expiração automática e consumo pela nota; disponível = disponível a prometer do estoque (ou saldo físico) − reservas comerciais. Lacuna: a reserva não bloqueia o saldo dentro do estoque |
| ERP-0190 | Separação de vendas | implementado | `/crm/separacao` | picking do pedido aprovado: apontamento com divergência, conferência por outra pessoa e faturamento do conferido |
| ERP-0191 | Faturamento de vendas | implementado | `/crm/faturamento` | faturamento parcial e NF-e em /vendas; agrupado: vários pedidos do mesmo cliente e condição numa nota, com o saldo devolvido a todos no cancelamento |
| ERP-0192 | Expedição comercial | implementado | `/crm/expedicao` | carga com notas, volumes, peso × capacidade, conferência de volumes, lacre, romaneio e entrega por nota; agenda e aceite por etapa em /comercial/formalizacoes |
| ERP-0193 | Devoluções e trocas | implementado | `/crm/trocas` | troca em 30 dias: devolução da nota de origem e nova entrega faturada, com aprovação e diferença de valor |
| ERP-0194 | Comissões | implementado | `/comercial/formalizacoes` |  |
| ERP-0195 | Contratos comerciais | implementado | `/crm/contratos` | contrato com reajuste por índice (Tesouraria), fixo ou manual justificado na data devida e renovação em nova versão na janela do aviso prévio (manual ou automática) |
| ERP-0196 | Pós-venda e garantia | implementado | `/crm/garantias` | garantia por item da nota pela política do produto/grupo (emissão ou entrega), acionamento com ocorrência; assistência em /servicos/chamados |

## Compras e suprimentos

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0037 | Painel de compras | implementado | `/compras/painel` | KPIs de fila, cotações, OCs, atrasos, savings, aprovações e contratado com metas por período |
| ERP-0038 | Fila de requisições | implementado | `/compras/fila` | fila priorizada com prazo, pendência e aprovador; atribuição de comprador e consolidação |
| ERP-0039 | Triagem e validação | implementado | `/compras/triagem` | checklist, saldo em estoque, contrato vigente, orçamento; comprar, atender pelo estoque, contrato ou devolver |
| ERP-0040 | Solicitação de cotação RFQ | implementado | `/compras/rfq` | convidados com e-mail, critérios ponderados, mínimo da categoria e homologação |
| ERP-0041 | Propostas recebidas | implementado | `/compras/propostas` | proposta por convidado com validade, frete, IPI/ICMS, desclassificação |
| ERP-0042 | Mapa comparativo | implementado | `/compras/mapa` | preço líquido normalizado (IPI, frete, crédito ICMS, valor presente), pontuação e escolha por item |
| ERP-0043 | Negociação e rodadas | implementado | `/compras/negociacao` | rodadas com lista curta, contraproposta que não piora e histórico |
| ERP-0044 | Aprovação da compra | implementado | `/compras/aprovacao` | alçadas por valor com quórum (aprovação paralela), substituto, delegação do workflow e parecer |
| ERP-0045 | Pedido de compra OC | implementado | `/compras` |  |
| ERP-0046 | Acompanhamento de OCs | implementado | `/compras/ordens` | confirmação do fornecedor, follow-up, reprogramação, atraso, saldo por item e encerramento de saldo |
| ERP-0047 | Compras por contrato | implementado | `/compras/contratos` | contrato com saldo, tolerância, reajuste, catálogo corporativo e liberação que gera a OC |
| ERP-0048 | Compras emergenciais | implementado | `/compras/emergenciais` | justificativa, evidências, cotação dispensada e aprovação extraordinária segregada com trilha |
| ERP-0049 | Conferência de recebimento | implementado | `/compras/recebimentos` | pré-recebimento, conferência por item, avaria, lote, aceite idempotente com entrada no estoque |
| ERP-0050 | Gestão de divergências | implementado | `/compras/divergencias` | três vias por item (quantidade, preço, IPI/ICMS) com decisão; nota conferida gera o título |
| ERP-0051 | Devolução ao fornecedor | implementado | `/compras/devolucoes` | inspeção segregada, RMA do fornecedor, NF de retorno, saída do estoque e crédito ou reposição |
| ERP-0052 | Homologação de fornecedores | implementado | `/compras/homologacao` | homologação por categoria com documentos e validade, bancos confirmados e risco |
| ERP-0053 | Avaliação de fornecedores | implementado | `/compras/avaliacao` | métricas apuradas (prazo, qualidade, reincidência, preço), pesos, plano de ação e suspensão |
| ERP-0054 | Savings e resultados | implementado | `/compras/savings` | saving negociado e realizado por item com validação segregada |

## Contabilidade

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0154 | Painel contábil | implementado | `/contabil/painel` |  |
| ERP-0155 | Plano de contas contábil | implementado | `/contabil/plano` |  |
| ERP-0156 | Lançamento contábil | implementado | `/contabil/lancamentos` |  |
| ERP-0157 | Lotes de contabilização | implementado | `/contabil/lotes` | conferência sem gravar e efetivação tudo ou nada |
| ERP-0158 | Regras de contabilização | implementado | `/contabil/eventos` |  |
| ERP-0159 | Livro Diário | implementado | `/contabil/demonstracoes` | diário em tela e ECD com termos; autenticação pelo recibo do SPED (validar no PGE) |
| ERP-0160 | Livro Razão | implementado | `/contabil/razao` |  |
| ERP-0161 | Balancete | implementado | `/contabil/balancete` |  |
| ERP-0162 | Balanço patrimonial | implementado | `/contabil/balanco` |  |
| ERP-0163 | DRE | implementado | `/contabil/dre` |  |
| ERP-0164 | DFC | implementado | `/contabil/demonstracoes` | método direto pela contrapartida do caixa |
| ERP-0165 | Conciliação contábil | implementado | `/contabil/conciliacao` | clientes, fornecedores, adiantamentos, bancos e estoque |
| ERP-0166 | Provisões e competência | implementado | `/contabil/competencia` | provisão e apropriação mensal sem duplicar |
| ERP-0167 | Consolidação societária | implementado | `/contabil/consolidacao` | eliminação intercompany automática e ajustes manuais |
| ERP-0168 | Fechamento contábil | implementado | `/contabil/periodos` |  |
| ERP-0169 | Reabertura e ajustes | implementado | `/contabil/fechamento` | reabertura com motivo e lançamentos feitos enquanto aberto |

## Contratos e jurídico

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0302 | Central de contratos | implementado | `/contratos/central` | vigentes, vencimentos, reajustes previstos, assinaturas pendentes, comprometido e contratos das formalizações |
| ERP-0303 | Cadastro e minuta | implementado | `/contratos/contratos` | minuta com partes, cláusulas da biblioteca (obrigatórias por tipo), revisão jurídica e versões com SHA-256 |
| ERP-0304 | Cláusulas e obrigações | implementado | `/contratos/obrigacoes` | obrigações por cláusula com responsável, prazo, recorrência, entregas com aceite, evidência e multa |
| ERP-0305 | Aprovação e assinatura | implementado | `/contratos/assinaturas` | aprovação por áreas, signatários sequenciais/paralelos, hash conferido e envelope do módulo Documentos |
| ERP-0306 | Aditivos | implementado | `/contratos/aditivos` | aditivo de prazo/valor/escopo com limite de 25%, nova versão e cronograma redistribuído |
| ERP-0307 | Reajuste e indexadores | implementado | `/contratos/reajustes` | índice acumulado da Tesouraria (IPCA/IGP-M/INPC) ou fixo, anualidade e parcelas reajustadas |
| ERP-0308 | Medições contratuais | implementado | `/contratos/medicoes` | boletim com itens, retenções e penalidades, saldo contratual, aceite do gestor e título no Financeiro |
| ERP-0309 | Renovações e vencimentos | implementado | `/contratos/renovacoes` | prazo de aviso, renovação automática ou decidida, alertas de vencimento, obrigações e garantias |
| ERP-0310 | Garantias e seguros | implementado | `/contratos/garantias` | caução, seguro-garantia e fiança com coberturas, validade, substituição, liberação e execução |
| ERP-0311 | Rescisão contratual | implementado | `/contratos/rescisoes` | multa sobre o saldo não executado (CC art. 412), pendências, aprovação jurídica e títulos |

## Controladoria e orçamento

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0170 | Orçamento empresarial | implementado | `/controladoria/orcamento` | versões por ano, cenário e premissas; grade natureza × centro × mês |
| ERP-0171 | Propostas orçamentárias | implementado | `/controladoria/propostas` | pedido de verba do centro de custo com itens e justificativa |
| ERP-0172 | Aprovação orçamentária | implementado | `/controladoria/propostas` | decisão com segregação, aprovação parcial e parecer obrigatório |
| ERP-0173 | Remanejamento de verbas | implementado | `/controladoria/orcamento` | limitado ao disponível (orçado − realizado − comprometido) |
| ERP-0174 | Orçado versus realizado | implementado | `/controladoria/orcamento` | realizado pelas baixas e comprometido pelos títulos em aberto |
| ERP-0175 | Forecast financeiro | implementado | `/controladoria/orcamento` | realizado até o corte e projeção por cenário; cópia de versão |
| ERP-0176 | Rentabilidade por segmento | implementado | `/controladoria/rentabilidade` | margem por centro de custo com rateio do indireto pela receita |
| ERP-0177 | Planejamento de CAPEX | implementado | `/controladoria/capex` | VPL, TIR, payback, fases e realizado pelos pagamentos |
| ERP-0178 | Custos e rateios | implementado | `/controladoria/rateios` | rateio percentual lançado na contabilidade, uma vez por competência |
| ERP-0179 | Metas e indicadores | implementado | `/controladoria/indicadores` | meta mensal com tolerância; fontes DRE, inadimplência ou manual |

## Estoque e WMS

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0063 | Dashboard de estoque | implementado | `/estoque/painel` | saldo, reservado, bloqueado, validade a vencer, abaixo do mínimo, trânsito e pendências do WMS |
| ERP-0064 | Consulta de saldo | implementado | `/estoque/saldos` | físico, reservado, bloqueado e disponível; ATP em /estoque/disponivel-a-prometer |
| ERP-0065 | Entrada de materiais | implementado | `/estoque/entradas` | pré-recebimento avulso ou do recebimento de compras, conferência cega, lote/série e armazenagem por endereço |
| ERP-0066 | Saída e consumo | implementado | `/estoque/requisicoes` | requisição de consumo com aprovação segregada, reserva, baixa por centro de custo, contábil e estorno |
| ERP-0067 | Transferência interna | implementado | `/estoque/movimentos` | transferência interna; entre endereços em /estoque/enderecos |
| ERP-0068 | Reservas de estoque | implementado | `/estoque/reservas` | reserva com saldo bloqueado, parcial, prioridade, expiração automática e consumo pelo pedido |
| ERP-0069 | Conferência física | implementado | `/estoque/conferencias` | contagem cega, divergência, recontagem e aceite segregado |
| ERP-0070 | Endereçamento | implementado | `/estoque/enderecos` | zonas e posições com capacidade, bloqueio e movimentação |
| ERP-0071 | Picking | implementado | `/estoque/separacao` | picking com sugestão FEFO, coleta por endereço e divergência |
| ERP-0072 | Packing e expedição | implementado | `/estoque/expedicao` | volumes, fechamento, expedição com baixa e ocorrências de entrega |
| ERP-0073 | Inventário rotativo | implementado | `/estoque/inventarios` | inventário rotativo ou geral com contagem, recontagem e tolerância |
| ERP-0074 | Ajuste de inventário | implementado | `/estoque/ajustes` | ajuste do inventário aprovado por outro usuário, com lançamento contábil |
| ERP-0075 | Lotes e rastreabilidade | implementado | `/estoque/lotes` | lote com validade, bloqueio, FEFO e rastreio de origem e destino |
| ERP-0076 | Números de série | implementado | `/estoque/series` | série única por produto, situação, garantia e histórico |
| ERP-0077 | Qualidade de recebimento | implementado | `/estoque/qualidade` | plano de inspeção, quarentena que bloqueia o disponível e decisão |
| ERP-0078 | Reposição e MRP | implementado | `/estoque/reposicao` | mínimo/máximo e ponto de pedido; sugestão gera requisição de compra (MRP fica em Produção) |
| ERP-0079 | Valorização estoque | implementado | `/estoque/valorizacao` | valorização por local e reavaliação de custo aprovada e contabilizada |

## Financeiro

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0092 | Painel financeiro | implementado | `/financeiro/painel` |  |
| ERP-0093 | Lançamento financeiro | implementado | `/financeiro/receber` | ficha com 8 abas: integração bancária/fiscal/folha, LCDPR, parcelas, cobrança, contábil, documentos, auditoria e relacionamentos |
| ERP-0094 | Títulos a pagar | implementado | `/financeiro/pagar` |  |
| ERP-0095 | Títulos a receber | implementado | `/financeiro/receber` |  |
| ERP-0096 | Programação de pagamentos | implementado | `/financeiro/programacao` | prioridade, versão e execução; lote bancário e alçada seguem na fábrica de pagamentos |
| ERP-0097 | Solicitações financeiras | implementado | `/portal` |  |
| ERP-0098 | Baixa de título | implementado | `/financeiro/alocacao` | baixa individual e alocação de um valor em vários títulos com documento |
| ERP-0099 | Baixa parcial | implementado | `/financeiro/pagar` |  |
| ERP-0100 | Baixas em lote | implementado | `/financeiro/aprovacoes` | baixa em lote com aprovação opcional por parâmetro |
| ERP-0101 | Estorno financeiro | implementado | `/financeiro/aprovacoes` | estorno com data, motivo obrigatório e aprovação por workflow ou segregação |
| ERP-0102 | Adiantamentos | implementado | `/financeiro/adiantamentos` | saldo não alocado, compensação e devolução |
| ERP-0103 | Compensação de créditos | implementado | `/financeiro/encontros` |  |
| ERP-0104 | Renegociação de títulos | implementado | `/financeiro/renegociacao` | simulação, aprovação e gravação do acordo |
| ERP-0105 | Cobrança e inadimplência | implementado | `/financeiro/cobranca` |  |
| ERP-0106 | Boletos de cobrança | implementado | `/cobranca/boletos` | BB (001) e Bradesco (237) com CNAB 400; outros bancos exigem campo livre e leiaute homologados |
| ERP-0107 | Recebimento Pix | implementado | `/cobranca/pix` | BR Code com txid e webhook idempotente; COB dinâmica via API depende do PSP contratado |
| ERP-0108 | Cartões e adquirentes | implementado | `/cobranca/cartoes` |  |
| ERP-0109 | Caixa e tesouraria | implementado | `/financeiro/caixa` | suprimento, sangria e fechamento por operador |
| ERP-0110 | Conciliação financeira | implementado | `/bancario/conciliacao` | OFX, sugestão por valor/data/documento e um-para-muitos |
| ERP-0111 | Fluxo de caixa | implementado | `/financeiro/fluxo` |  |
| ERP-0112 | Empréstimos e financiamentos | implementado | `/financeiro/emprestimos` | Price e SAC; pós-fixado corrige o saldo pelo índice e recalcula as parcelas |
| ERP-0113 | Prestação de contas | implementado | `/financeiro/prestacoes` |  |
| ERP-0114 | Pagamentos recorrentes | implementado | `/financeiro/recorrentes` | periodicidade, dia útil e reajuste automático pelo índice acumulado no aniversário |
| ERP-0115 | Aging financeiro | implementado | `/financeiro/aging` |  |

## Fiscal brasileiro

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0132 | Painel fiscal | implementado | `/fiscal/painel` |  |
| ERP-0133 | Emissão NF-e | implementado | `/fiscal/nfe` |  |
| ERP-0134 | Entrada NF-e / XML | implementado | `/fiscal/recebidos` | XML importado, chave e distribuição DF-e com manifestação |
| ERP-0135 | NFC-e | implementado | `/fiscal/nfce` | venda do PDV com troco, QR Code, contingência off-line e DANFE NFC-e |
| ERP-0136 | NFS-e | implementado | `/fiscal/nfse` | NFS-e padrão nacional com ISS e retenções, título a receber e cancelamento |
| ERP-0137 | CT-e | implementado | `/fiscal/cte` | CT-e rodoviário com NF-e vinculadas, ICMS, DACTE e cancelamento |
| ERP-0138 | MDF-e | implementado | `/fiscal/mdfe` | MDF-e com veículo, condutores, documentos, encerramento e DAMDFE |
| ERP-0139 | Distribuição DF-e | implementado | `/fiscal/recebidos` | consulta por NSU e leitura de resNFe/procNFe/resEvento; chamada real exige certificado e modo REAL |
| ERP-0140 | Manifestação do destinatário | implementado | `/fiscal/recebidos` | ciência, confirmação, desconhecimento e não realizada |
| ERP-0141 | Devoluções fiscais | implementado | `/fiscal/devolucoes` | prévia proporcional, CFOP de devolução, motivo e NF-e própria referenciando a original |
| ERP-0142 | Cancelamento e CC-e | implementado | `/fiscal/nfe` |  |
| ERP-0143 | Motor de regras fiscais | implementado | `/fiscal/regras` |  |
| ERP-0144 | Simulador tributário | implementado | `/fiscal/simulador` | mesma regra e mesmo motor da nota, sem gravar |
| ERP-0145 | Apuração ICMS/IPI | implementado | `/fiscal/apuracao` |  |
| ERP-0146 | Apuração PIS/Cofins | implementado | `/fiscal/creditos` | créditos por natureza da base (M105/M505), M100/M500 no SPED e conferência com a apuração |
| ERP-0147 | Retenções fiscais | implementado | `/fiscal/retencoes` | IRRF, PCC, INSS e ISS com guia ao órgão e dispensa por mínimo |
| ERP-0148 | Escrituração fiscal | implementado | `/fiscal/livros` |  |
| ERP-0149 | SPED EFD ICMS/IPI | implementado | `/fiscal/obrigacoes` | arquivo com bloco 9 conferido; validar no PVA (inventário, CIAP e produção não são gerados) |
| ERP-0150 | EFD-Contribuições | implementado | `/fiscal/obrigacoes` | blocos 0, C, M e 9 a partir da apuração; validar no PVA |
| ERP-0151 | EFD-Reinf | implementado | `/fiscal/reinf-envio` | R-1000, R-2010, R-4020 e fechamentos assinados em SHA-256, lote, protocolo, recibos e retificação |
| ERP-0152 | Auditoria fiscal | implementado | `/fiscal/auditoria` | regras e documentos do período, sem alterar nada |
| ERP-0153 | Monitor SEFAZ | implementado | `/fiscal/nfe` |  |

## Gestão documental e assinaturas

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0397 | Biblioteca documental | implementado | `/documentos` | biblioteca com sigilo, acesso por papel, revisão segregada, publicação, arquivo e trilha |
| ERP-0398 | Upload e classificação | implementado | `/documentos` | upload com hash SHA-256, formato e tamanho validados, classificação, tags e carga em lote por ZIP |
| ERP-0399 | Modelos e templates | implementado | `/documentos/modelos` | campos de mesclagem com fonte, obrigatoriedade e formato; revisões aprovadas por outra pessoa |
| ERP-0400 | Geração automática | implementado | `/documentos/geracao` | PDF/TXT a partir de parceiro, funcionário, título ou movimento; prévia, lote e execuções com hash |
| ERP-0401 | Assinaturas eletrônicas | implementado | `/documentos/assinaturas` | fluxo sequencial/paralelo, link externo com CPF, ICP-Brasil A1 (PKCS#7), manifesto e verificação pública |
| ERP-0402 | Gestão de versões | implementado | `/documentos/versoes` | hash antes/depois, motivo por categoria, diferenças de texto, restauração e aprovação |
| ERP-0403 | Prazo de guarda e descarte | implementado | `/documentos/temporalidade` | tabela de temporalidade, legal hold, descarte em lote com aprovação segregada e termo de eliminação |
| ERP-0404 | Pesquisa e auditoria documental | implementado | `/documentos/pesquisa` | busca por metadados e conteúdo (PDF/texto/XML) e trilha de acesso com negados e IP mascarado |
| ERP-0405 | Repositório fiscal eletrônico | implementado | `/documentos/fiscal` | índice de NF-e, NFC-e, recebidas, NFS-e, CT-e, MDF-e e complementar; XML, eventos e guarda de 5 anos |

## Importação migração e saneamento

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0312 | Central de importações | implementado | `/importacao` |  |
| ERP-0313 | Conectores e fontes | implementado | `/importacao/conectores` | arquivo, banco legado (SELECT somente leitura) e API com paginação |
| ERP-0314 | Upload arquivo e lote | implementado | `/importacao` |  |
| ERP-0315 | Mapeamento de campos | implementado | `/importacao` |  |
| ERP-0316 | Validação e simulação | implementado | `/importacao` |  |
| ERP-0317 | Importação de usuários | implementado | `/importacao` |  |
| ERP-0318 | Importação de parceiros | implementado | `/importacao` |  |
| ERP-0319 | Importação de produtos | implementado | `/importacao` |  |
| ERP-0320 | Importação de saldos estoque | implementado | `/importacao` |  |
| ERP-0321 | Importação de títulos financeiros | implementado | `/importacao` |  |
| ERP-0322 | Importação de baixas históricas | implementado | `/importacao` |  |
| ERP-0323 | Importação de lançamentos contábeis | implementado | `/importacao` |  |
| ERP-0324 | Importação de documentos fiscais | implementado | `/importacao` | NF-e de entrada (XML ou ZIP) pela central: fila, escrituração e reversão com cancelamento |
| ERP-0325 | Importação de funcionários e ponto | implementado | `/importacao/ponto` | funcionários e marcações de ponto (AFD 671/1510 ou planilha); a apuração da jornada é da folha |
| ERP-0326 | Reprocessamento e reversão carga | implementado | `/importacao` |  |
| ERP-0327 | Relatório reconciliação de migração | implementado | `/importacao` |  |

## Integrações APIs e eventos

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0328 | Catálogo de APIs | implementado | `/integracoes/catalogo` | catálogo com versão, escopo, contrato e cota |
| ERP-0329 | Cadastro de aplicativos clientes | implementado | `/integracoes/sistemas` |  |
| ERP-0330 | Contrato financeiro inbound | implementado | `/integracoes/monitor` |  |
| ERP-0331 | Contrato de compra inbound | implementado | `/integracoes/monitor` |  |
| ERP-0332 | Webhook subscriptions | implementado | `/integracoes/webhooks` |  |
| ERP-0333 | Mapeamentos e transformações | implementado | `/integracoes/mapeamentos` | de-para e transformações por sistema e entidade |
| ERP-0334 | Fila de mensagens | implementado | `/integracoes/monitor` |  |
| ERP-0335 | Monitor de integrações | implementado | `/integracoes/monitor` |  |
| ERP-0336 | Dead-letter e reprocessamento | implementado | `/integracoes/monitor` |  |
| ERP-0337 | Webhooks recebidos | implementado | `/integracoes/webhooks` | POST /api/v1/webhooks/{código} com HMAC e deduplicação |
| ERP-0338 | Conciliação entre sistemas | implementado | `/integracoes/monitor` |  |
| ERP-0339 | Versionamento e depreciação de APIs | implementado | `/integracoes/catalogo` | depreciação com Deprecation/Sunset e desligamento (410) |
| ERP-0340 | Logs de execução integrados | implementado | `/integracoes/traces` | trace W3C (traceparent) da requisição à operação, eventos e webhooks, com duração e erro |
| ERP-0341 | Teste de contratos de API | implementado | `/integracoes/catalogo` | valida o corpo contra o contrato sem executar |
| ERP-0342 | Webhooks de bancos e PSP | implementado | `/cobranca/pix` | webhook Pix do PSP e webhook genérico por provedor com HMAC |

## LGPD governança e compliance

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0406 | Inventário dados pessoais | implementado | `/lgpd` | inventário por processo com campos pessoais, risco, revisão e ativação com histórico |
| ERP-0407 | Solicitações dos titulares | implementado | `/lgpd/solicitacoes` | protocolo, identidade validada, providências por sistema com evidência e resposta final |
| ERP-0408 | Gestão consentimentos | implementado | `/lgpd/consentimentos` | concessão com evidência, revogação e unicidade por titular e finalidade; uma finalidade por registro |
| ERP-0409 | Bases legais e finalidade | implementado | `/lgpd/bases` | art. 7º/11 com LIA, transferência internacional art. 33, campos e validação segregada |
| ERP-0410 | Mapeamento de operadores | implementado | `/lgpd/operadores` | DPA com vigência, suboperadores autorizados, transferência internacional e tratamentos |
| ERP-0411 | Registro incidentes pessoais | implementado | `/lgpd/incidentes` | contenção, avaliação de comunicação, prazo de 3 dias úteis para a ANPD e evidências com hash |
| ERP-0412 | Retenção e anonimização | implementado | `/lgpd/retencao` | regras de guarda, simulação obrigatória e pseudonimização irreversível de parceiro PF e funcionário |
| ERP-0413 | Relatório impacto privacidade | implementado | `/lgpd/ripd` | riscos probabilidade×impacto, parecer do encarregado e aprovação segregada que atualiza o risco |
| ERP-0414 | Auditoria compliance | implementado | `/lgpd/auditorias` | plano, testes, achados, remediação com evidência e parecer final |
| ERP-0415 | Política anticorrupção e terceiros | implementado | `/lgpd/terceiros` | questionário, listas CEIS/CNEP, score de risco, ciência, aprovação com ressalvas e validade |

## Logística e transportes

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0080 | Painel logístico | implementado | `/logistica/painel` | entregas programadas e atrasadas, containers em trânsito, OTIF, ocorrências e custo do mês |
| ERP-0081 | Contratação de frete | implementado | `/logistica/fretes` | tabelas por faixa de peso, cubagem, ad valorem, GRIS, pedágio e km; cotação e contratação justificada |
| ERP-0082 | Ordens de transporte | implementado | `/logistica/ordens` | paradas por NF/pedido com saldo e entrega parcial; vínculo de CT-e/MDF-e; despacho com capacidade |
| ERP-0083 | Roteirização | implementado | `/logistica/roteirizacao` | sequência por vizinho mais próximo com janelas e capacidade; aprovação e geração da ordem |
| ERP-0084 | Romaneio de carga | implementado | `/logistica/romaneios` | volumes etiquetados, conferência por bipagem, lacre e assinatura antes da expedição |
| ERP-0085 | Rastreamento de cargas | implementado | `/logistica/rastreamento` | eventos cronológicos por código de rastreio, última posição e previsão; sem API de transportadora |
| ERP-0086 | Containers | implementado | `/logistica/containers` | código ISO 6346, capacidade e ocupação, ciclo até a liberação com DI e eventos |
| ERP-0087 | Consolidação de cargas | implementado | `/logistica/consolidacao` | pedidos do mesmo destino, capacidade, rateio do custo por peso/valor/volume e programação |
| ERP-0088 | Ocorrências de transporte | implementado | `/logistica/ocorrencias` | tratativa com ações, impacto no prazo, foto e cobrança do prejuízo da transportadora |
| ERP-0089 | Comprovante de entrega POD | implementado | `/logistica/comprovantes` | POD com conferência por item, assinatura, geolocalização consentida e selo SHA-256/HMAC |
| ERP-0090 | Fretes e custos logísticos | implementado | `/logistica/custos` | CT-e conferido contra o previsto, tolerância com segregação, rateio entre pedidos e título a pagar |
| ERP-0091 | Indicadores de entrega | implementado | `/logistica/indicadores` | entregas, no prazo, OTIF, avarias, devoluções e custo por kg, séries mensais e por transportadora |

## Manutenção e facilities

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0269 | Cadastro de equipamentos | implementado | `/manutencao/equipamentos` | equipamento ligado ao bem patrimonial (contexto propagado), criticidade, garantia e peças compatíveis |
| ERP-0270 | Planos preventivos | implementado | `/manutencao/planos` | plano com tarefas somando o tempo padrão, calendário da manutenção e geração das OS preventivas |
| ERP-0271 | Solicitação de manutenção | implementado | `/manutencao/solicitacoes` | solicitação com evidências, triagem, parada aberta quando o equipamento está parado e geração da OS |
| ERP-0272 | Ordem de manutenção | implementado | `/manutencao/ordens` | OS com operações, peças reservadas no estoque na liberação, contrato ou terceiro e cancelamento |
| ERP-0273 | Execução da OS | implementado | `/manutencao/execucao` | check-in/out, consumo de peças pelo estoque com apropriação contábil, bem em manutenção e custo real |
| ERP-0274 | Paradas de equipamento | implementado | `/manutencao/paradas` | parada planejada ou falha, sem sobreposição, eventos dentro da duração e produção perdida |
| ERP-0275 | Gestão peças e ferramentas | implementado | `/manutencao/pecas` | mínimo por local, disponível e reservado pelo estoque, saídas por OS e reposição pelo serviço de compras |
| ERP-0276 | Contratos de manutenção | implementado | `/manutencao/contratos` | contrato fixo, por chamado ou misto, cobertura por equipamento, SLA dos chamados e medição a pagar |
| ERP-0277 | Inspeção de facilities | implementado | `/manutencao/inspecoes` | checklist com foto na não conformidade, risco, plano de adequação e solicitação no risco alto |
| ERP-0278 | Indicadores manutenção | implementado | `/manutencao/indicadores` | MTBF, MTTR, disponibilidade, backlog, preventivas vencidas e custo por equipamento |

## Patrimônio e ativo imobilizado

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0220 | Painel patrimonial | implementado | `/patrimonio/painel` | valor bruto, depreciação, residual, em uso × ociosos, seguros a vencer, manutenções e pendências |
| ERP-0221 | Cadastro do bem | implementado | `/patrimonio/bens` | ficha com responsável, situação de uso, histórico de valor, parcelas, seguros e manutenções |
| ERP-0222 | Aquisição e incorporação | implementado | `/patrimonio/aquisicoes` | pela nota de entrada (custos do item, baixa do estoque), avulsa e por obra, com aprovação segregada |
| ERP-0223 | Plano de depreciação | implementado | `/patrimonio/planos` | depreciação, amortização e exaustão; linear, soma dos dígitos ou unidades; periodicidade e contas |
| ERP-0224 | Cálculo e contabilização da depreciação | implementado | `/patrimonio/depreciacao` | cálculo sequencial pelo plano com lançamento contábil |
| ERP-0225 | Transferência patrimonial | implementado | `/patrimonio/transferencias` | filial, local, centro de custo e responsável com aceite assinado da origem e do destino |
| ERP-0226 | Inventário patrimonial | implementado | `/patrimonio/inventarios` | campanha, coleta por tombo, divergências, avaria com evidência e ajuste da localização |
| ERP-0227 | Ajustes e reavaliações | implementado | `/patrimonio/ajustes` | benfeitoria, reavaliação, redução ao valor recuperável e reversão, revisão de vida útil e residual |
| ERP-0228 | Baixa e alienação de ativo | implementado | `/patrimonio/baixas` | venda com documento fiscal e título a receber, doação, sinistro e perdas; aprovação e estorno |
| ERP-0229 | Manutenção do patrimônio | implementado | `/patrimonio/manutencoes` | preventiva com periodicidade e corretiva; serviços, custo real e melhoria levada a benfeitoria |
| ERP-0230 | Seguros patrimoniais | implementado | `/patrimonio/seguros` | apólice com coberturas por bem e risco, prêmio em títulos, conflito de vigência e renovação |
| ERP-0231 | Relatórios patrimônio | implementado | `/patrimonio/relatorios` | posição na data de corte (CSV), conciliação com a contabilidade, movimentação e mapa anual |

## Portal de fornecedores

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0055 | Cadastro e onboarding | implementado | `/portal-fornecedor/cadastro` | perfil, contato, NDA e conflito; razão/IE/banco por alteração aprovada; certidões validadas viram documento do cadastro |
| ERP-0056 | RFQs recebidas | implementado | `/portal-fornecedor/rfqs` | RFQs do convidado com itens, termos, esclarecimentos e declínio (sourcing.declinar) |
| ERP-0057 | Enviar proposta | implementado | `/portal-fornecedor/rfqs` | proposta registrada por compras.sourcing.registrar_proposta, com desconto, IPI/ICMS, frete e validade; prazo é por proposta, não por item |
| ERP-0058 | Pedidos recebidos | implementado | `/portal-fornecedor/pedidos` | OCs do fornecedor com linhas e local de entrega; confirmação/recusa por compras.execucao.confirmar |
| ERP-0059 | Confirmar entrega | implementado | `/portal-fornecedor/pedidos` | aviso de embarque com volumes, peso, CT-e e rastreio; vira follow-up/reprogramação da OC (execucao.registrar_followup) |
| ERP-0060 | Documentos e NF-e do fornecedor | implementado | `/portal-fornecedor/notas` | NF-e com chave, itens, XML e DANFE anexado entra na conferência em três vias (execucao.registrar_nota); status de integração |
| ERP-0061 | Ocorrências de fornecimento | implementado | `/portal-fornecedor/ocorrencias` | ocorrência por OC com mensagens, resposta e solução da retaguarda; atraso reprograma a OC |
| ERP-0062 | Consulta de pagamentos | implementado | `/portal-fornecedor/pagamentos` | títulos a pagar com nota/OC, valor pago, baixas e aviso de bloqueio ou divergência |

## Portal do cliente e e-commerce

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0291 | Área do cliente | implementado | `/portal-cliente` | pedidos, entregas em trânsito, faturas, chamados, créditos e notificações do cliente |
| ERP-0292 | Cadastro e onboarding cliente | implementado | `/portal-cliente/cadastro` | autocadastro público analisado pela retaguarda; contato e endereços pelo cliente; dados fiscais por alteração aprovada |
| ERP-0293 | Catálogo online | implementado | `/portal-cliente/catalogo` | busca por categoria e marca, preço da tabela do cliente/portal, estoque e prazo |
| ERP-0294 | Produto detalhado | implementado | `/portal-cliente/catalogo` | ficha técnica, galeria, variações com preço, disponibilidade e frete estimado pelas tabelas de frete |
| ERP-0295 | Carrinho de vendas | implementado | `/portal-cliente/carrinho` | itens, cupom, frete estimado e tributos estimados pelo simulador fiscal |
| ERP-0296 | Checkout e pagamento | implementado | `/portal-cliente/checkout` | pedido de venda por movimentos.service; Pix e boleto à vista pela cobrança sobre um adiantamento do cliente; cartão no gateway Mercado Pago/Asaas com webhook idempotente; adiantamento compensa a NF; antifraude pelo crédito |
| ERP-0297 | Meus pedidos | implementado | `/portal-cliente/pedidos` | pedido com status comercial, pagamento e entrega, NF-e vinculada, rastreio e cancelamento em aberto |
| ERP-0298 | Solicitação de devolução | implementado | `/portal-cliente/devolucoes` | solicitação por item da NF, inspeção na retaguarda e devolução de venda por movimentos.service.devolver; reembolso segue no financeiro |
| ERP-0299 | Meus pagamentos e faturas | implementado | `/portal-cliente/pagamentos` | títulos com 2ª via de boleto e Pix pela cobrança, baixas alocadas e créditos |
| ERP-0300 | Minhas entregas | implementado | `/portal-cliente/entregas` | eventos de rastreio, comprovante (POD com integridade) e pedido de reagendamento como chamado |
| ERP-0301 | Avaliações e atendimento | implementado | `/portal-cliente/avaliacoes` | nota de pedido ou chamado, resposta da empresa; nota baixa abre chamado |

## Portal do solicitante

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0025 | Página inicial do colaborador | implementado | `/portal` |  |
| ERP-0026 | Catálogo corporativo | implementado | `/portal` |  |
| ERP-0027 | Detalhe do produto interno | implementado | `/portal/carrinho` | catálogo com saldo, preço, ficha técnica e variantes |
| ERP-0028 | Carrinho de solicitações | implementado | `/portal/carrinho` | carrinho persistente por usuário que vira solicitação de compra |
| ERP-0029 | Nova requisição de compra | implementado | `/portal` |  |
| ERP-0030 | Solicitação de despesa | implementado | `/portal` |  |
| ERP-0031 | Solicitação de pagamento | implementado | `/portal` |  |
| ERP-0032 | Solicitação urgente | implementado | `/portal` |  |
| ERP-0033 | Minhas solicitações | implementado | `/portal` |  |
| ERP-0034 | Acompanhamento da compra | implementado | `/portal` |  |
| ERP-0035 | Confirmar recebimento | implementado | `/portal` |  |
| ERP-0036 | Meus reembolsos | implementado | `/portal` |  |

## Produção e MRP

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0244 | Painel produção | implementado | `/producao/painel` | ordens abertas e atrasadas, sucata, eficiência, paradas, custo industrial e carga × capacidade por centro |
| ERP-0245 | Ficha técnica BOM | implementado | `/producao/fichas` | BOM multinível por versão com perda, substituto, explosão e bloqueio de estrutura circular |
| ERP-0246 | Roteiro de fabricação | implementado | `/producao/roteiros` | operações por centro com setup e ciclo, ponto de controle com inspeção e versões |
| ERP-0247 | Planejamento de materiais MRP | implementado | `/producao/mrp` | MRP por nível com lote, lead time e segurança; converte em OP planejada e requisição de compra |
| ERP-0248 | Plano mestre MPS | implementado | `/producao/mps` | plano semanal com demanda confirmada, estoque projetado e carga × capacidade do gargalo |
| ERP-0249 | Ordem de produção | implementado | `/producao/ordens` | OP planejada → firme (custo padrão) → liberada (reserva no estoque) → concluída |
| ERP-0250 | Requisição de materiais produção | implementado | `/producao/requisicoes` | requisição e devolução pelo estoque consumindo a reserva da OP, excesso com justificativa |
| ERP-0251 | Apontamento de produção | implementado | `/producao/apontamentos` | apontamento por operação com horas, refugo justificado, consumo real e custo MO/CIF |
| ERP-0252 | Paradas e perdas | implementado | `/producao/paradas` | paradas com ocorrências, custo pelo centro, encerramento e tratativa |
| ERP-0253 | Inspeção em processo | implementado | `/producao/inspecoes` | inspeção em processo com medições × limites; libera o ponto de controle do roteiro |
| ERP-0254 | Produto acabado e entrada estoque | implementado | `/producao/entradas` | entrada do acabado no estoque pelo custo padrão com lote/validade e estorno |
| ERP-0255 | Custeio industrial | implementado | `/producao/custeio` | custo padrão por roll-up aprovado, custeio real × padrão da OP, custos adicionais e rateio |
| ERP-0256 | Reprocessamento e retrabalho | implementado | `/producao/retrabalhos` | retrabalho com aprovação segregada, etapas pelo custo do centro, inspeção final e baixa da sucata |
| ERP-0257 | Encerramento OP | implementado | `/producao/encerramento` | encerramento com pendências bloqueantes, saldo aberto justificado, variação contabilizada e reabertura |

## Projetos e obras

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0232 | Portfólio de projetos | implementado | `/projetos/portfolio` | orçamento × realizado × comprometido, desvio, avanço, margem e riscos altos por projeto e no total |
| ERP-0233 | Cadastro do projeto | implementado | `/projetos/cadastro` | cadastro com equipe, ciclo planejamento → andamento → suspenso/encerrado e custos por categoria |
| ERP-0234 | Estrutura analítica EAP | implementado | `/projetos/eap` | EAP hierárquica com dependências FS/SS/FF/SF, detecção de ciclo e custo dentro do orçamento |
| ERP-0235 | Cronograma e marcos | implementado | `/projetos/cronograma` | datas cedo/tarde, folga, caminho crítico e marcos com evidência |
| ERP-0236 | Alocação de recursos | implementado | `/projetos/alocacoes` | alocação semanal com capacidade do colaborador e bloqueio de conflito na confirmação |
| ERP-0237 | Apontamento horas | implementado | `/projetos/apontamentos` | apontamento com eventos, aprovação segregada e apropriação do custo (contábil se parametrizado) |
| ERP-0238 | Despesas do projeto | implementado | `/projetos/despesas` | despesa comprometida e lançada com título a pagar; consumo de material com baixa no estoque |
| ERP-0239 | Medição de obra e contrato | implementado | `/projetos/medicoes` | medição por boletim com acumulado e saldo, aprovação do fiscal e título a receber |
| ERP-0240 | Mudança de escopo | implementado | `/projetos/mudancas` | mudança com análise de impacto em custo, prazo e margem e aprovação segregada do patrocinador |
| ERP-0241 | Riscos e impedimentos | implementado | `/projetos/riscos` | riscos e impedimentos com exposição, plano de ação com evidência e mitigação |
| ERP-0242 | Entrega e aceite | implementado | `/projetos/entregas` | entrega com checkpoints, aceite com termo assinado ou ressalva e termo de entrega |
| ERP-0243 | Encerramento do projeto | implementado | `/projetos/encerramento` | encerramento com receita, custo e margem finais, pendências bloqueantes e lições aprendidas |

## Qualidade e conformidade

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0258 | Plano de controle qualidade | implementado | `/qualidade/planos` | plano por produto/processo com parâmetros e limites, aprovação segregada e revisão versionada |
| ERP-0259 | Inspeção de recebimento | implementado | `/qualidade/recebimento` | inspeção da quarentena de recebimento por pedido, recebimento e fornecedor, com NC do lote reprovado |
| ERP-0260 | Inspeção em estoque | implementado | `/qualidade/inspecoes` | inspeção em estoque/processo/final com amostras contra o plano, bloqueio do lote e NC + quarentena |
| ERP-0261 | Não conformidades | implementado | `/qualidade/nao-conformidades` | NC com severidade, bloqueio do estoque, evidências, análise e encerramento condicionado à CAPA |
| ERP-0262 | Quarentena e liberação | implementado | `/qualidade/quarentenas` | retenção de lotes pelo estoque e decisão por item com laudo e autorização segregada |
| ERP-0263 | Ação corretiva CAPA | implementado | `/qualidade/capas` | CAPA com causa raiz, ações com evidência e verificação de eficácia por outro usuário |
| ERP-0264 | Auditorias internas | implementado | `/qualidade/auditorias` | programa, execução com achados, NC automática por achado e encerramento com NC tratadas |
| ERP-0265 | Homologação de fornecedores | implementado | `/qualidade/homologacoes` | critérios ponderados, pontuação, decisão com validade e situação do fornecedor em compras |
| ERP-0266 | Certificações e calibrações | implementado | `/qualidade/calibracoes` | instrumentos, calibração por pontos com desvio, aprovação/reprovação e bloqueio do instrumento |
| ERP-0267 | Reclamações e garantia qualidade | implementado | `/qualidade/reclamacoes` | reclamação com prazo por severidade, procedência com NC, tratativa e aceite do cliente |
| ERP-0268 | Indicadores e melhorias | implementado | `/qualidade/indicadores` | métricas apuradas por competência, variação, custo da não qualidade e plano de melhoria/CAPA |

## RH, DP e folha

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0197 | Painel RH | implementado | `/folha/painel` | headcount, admissões, desligamentos, férias previstas, afastamentos, horas extras, folha prevista e indicadores de 6 meses com turnover |
| ERP-0198 | Requisição de vaga | implementado | `/folha/vagas` | requisição contra o quadro de lotação e a faixa do cargo, aprovação em níveis segregados ou workflow |
| ERP-0199 | Recrutamento e seleção | implementado | `/folha/recrutamento` | candidaturas, etapas, entrevistas com nota mínima, proposta na faixa e contratação que abre a admissão |
| ERP-0200 | Admissão | implementado | `/folha/admissoes` | documentos obrigatórios validados, reservista, readmissão em 90 dias, S-2200 e acesso provisionado |
| ERP-0201 | Cadastro do funcionário | implementado | `/folha/funcionarios` |  |
| ERP-0202 | Contratos e movimentações | implementado | `/folha/movimentacoes` | movimentação com vigência, aprovação segregada, faixa salarial, S-2206 e histórico funcional |
| ERP-0203 | Cargos e remuneração | implementado | `/folha/cargos` | faixas salariais por nível e vigência, sindicato com piso, organograma de departamentos |
| ERP-0204 | Escalas e jornadas | implementado | `/folha/escalas` | jornada semanal, parcial e 12x36 com limites da CLT, tolerâncias, banco de horas e atribuição |
| ERP-0205 | Ponto eletrônico | implementado | `/folha/ponto` | espelho com marcações do REP, inclusão e desconsideração justificadas com aprovação segregada |
| ERP-0206 | Tratamento de ponto | implementado | `/folha/ponto/apuracao` | faltas, atrasos, extras 50/100%, noturno reduzido, intervalo, interjornada, DSR, banco e integração |
| ERP-0207 | Férias | implementado | `/folha/ferias` | adiantamento da 1ª parcela do 13º e bloqueio com afastamento |
| ERP-0208 | Afastamentos e licenças | implementado | `/folha/afastamentos` | licenças legais com limite, 15 dias da empresa, maternidade, S-2230, ASO de retorno e estabilidade |
| ERP-0209 | Benefícios | implementado | `/folha/beneficios` | VT com teto de 6%, PAT até 20%, planos com dependentes e desconto automático na folha |
| ERP-0210 | Rubricas e incidências | implementado | `/folha/eventos` |  |
| ERP-0211 | Movimento da folha | implementado | `/folha/lancamentos` |  |
| ERP-0212 | Cálculo da folha | implementado | `/folha/calculo` | fechamento gera títulos a pagar e S-1200/S-1299 |
| ERP-0213 | 13º salário | implementado | `/folha/decimo-terceiro` | parcelas por funcionário, adiantamento nas férias e folha complementar de janeiro |
| ERP-0214 | Rescisão | implementado | `/folha/rescisoes` | estabilidade provisória, S-2299 e revogação de acesso |
| ERP-0215 | Eventos eSocial | implementado | `/folha/esocial` | XML S-1.3, ordem de envio, lote, retorno, retificação e exclusão; envio ao webservice pelo lote |
| ERP-0216 | SST e medicina | implementado | `/folha/sst` | ASO com periodicidade da NR-7, riscos e EPI, S-2220/S-2240 e exame de retorno exigido |
| ERP-0217 | Treinamentos | implementado | `/folha/treinamentos` | turmas, presenças, frequência e nota mínima, certificado com validade |
| ERP-0218 | Avaliação desempenho | implementado | `/folha/desempenho` | competências com pesos somando 100, nota ponderada, PDI obrigatório abaixo de 7 e ciência |
| ERP-0219 | Portal do colaborador | implementado | `/folha/portal` | holerites publicados, saldo de férias, benefícios, comunicados, solicitações e ciência |

## Segurança e identidades

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0355 | Cadastro de usuários | implementado | `/seguranca/usuarios` |  |
| ERP-0356 | Grupos e perfis de acesso | implementado | `/seguranca/perfis` |  |
| ERP-0357 | Permissões por operação | implementado | `/seguranca/perfis` |  |
| ERP-0358 | Matriz segregação de funções | implementado | `/seguranca/sod` | pares RECURSO:acao por coligada; bloqueia acesso, perfil, temporário, solicitação e SCIM; exceção com vigência aprovada por outra pessoa; análise de conflitos |
| ERP-0359 | Login e SSO | implementado | `/seguranca/sso` | OIDC authorization code + PKCE S256, id_token RS256 (JWKS) ou HS256, nonce, domínios, mapeamento de claims e JIT; SAML só cadastro |
| ERP-0360 | Dispositivos e sessões | implementado | `/seguranca/sessoes` | dispositivos por agente, IP truncado, hash do token, histórico e eventos da sessão, revogação com motivo, bloqueio e dispositivo confiável |
| ERP-0361 | Rotação de credenciais técnicas | implementado | `/seguranca/credenciais` | tokens SCIM com hash, client secret OIDC, referência de cofre, rotação registrada e expiração pela rotina; chaves de API das integrações em leitura |
| ERP-0362 | Aprovação de acessos | implementado | `/seguranca/solicitacoes` | dupla aprovação gestor e segurança com segregação, prévia de SoD e concessão permanente ou temporária |
| ERP-0363 | Revisão periódica de acesso | implementado | `/seguranca/revisoes` | campanha fotografa acessos, alerta SoD e sem uso há 90 dias, decisão com motivo e revogação na conclusão |
| ERP-0364 | Política de senha/MFA | implementado | `/seguranca/politica` | política de senha, método senha/SSO, MFA TOTP RFC 6238 obrigatório, códigos de recuperação e exceções |
| ERP-0365 | Auditoria de acesso | implementado | `/seguranca/auditoria` |  |
| ERP-0366 | Logs imutáveis operacionais | implementado | `/seguranca/logs-imutaveis` | livro encadeado SHA-256 com gatilho que barra UPDATE/DELETE, selagem das alterações, campos sensíveis mascarados e verificação da origem |
| ERP-0367 | Gestão incidentes segurança | implementado | `/seguranca/incidentes` | ciclo aberto → investigação → contenção → erradicação → encerramento, ações com evidência e detecção automática de força bruta |
| ERP-0368 | Recertificação e desligamento | implementado | `/seguranca/desligamentos` | fotografia dos acessos, conferência por RH/gestor e execução que revoga acessos, sessões, MFA, SSO e inativa o usuário |

## Serviços e assistência técnica

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0279 | Catálogo de serviços | implementado | `/servicos/catalogo` | componentes com custo, preço mínimo, cTribNac/NBS e ISS, garantia e checklist padrão |
| ERP-0280 | Chamados de assistência | implementado | `/servicos/chamados` | fila kanban com SLA por prioridade, eventos, NF de origem conferida e formalização |
| ERP-0281 | Triagem técnica | implementado | `/servicos/triagem` | critérios, elegibilidade de garantia (registrada ou legal de 90 dias) e decisão garantia/orçamento |
| ERP-0282 | Orçamento de serviços | implementado | `/servicos/orcamentos` | itens de serviço e material, desconto, ISS estimado, validade e aprovação gerando a OS |
| ERP-0283 | Ordem de serviço | implementado | `/servicos/ordens` | kanban, atividades com apontamento, materiais com saldo e consumo no estoque, aceite |
| ERP-0284 | Agenda de técnicos | implementado | `/servicos/agenda` | jornada, deslocamento, região, habilidades, dia útil e conflito de visitas; janelas livres |
| ERP-0285 | Execução e checklist | implementado | `/servicos/execucao` | checklist configurável com medição em faixa, evidência obrigatória e peças consumidas |
| ERP-0286 | Aceite de serviço | implementado | `/comercial/formalizacoes` |  |
| ERP-0287 | Faturamento de serviços | implementado | `/servicos/faturamento` | OS aceita sem garantia; NFS-e pelo Fiscal ou recibo com parcelas; retenções sugeridas |
| ERP-0288 | Garantias de serviços | implementado | `/servicos/garantias` | garantia no aceite pelo prazo do serviço, vigência calculada e ocorrências com decisão |
| ERP-0289 | SLA e escalonamento | implementado | `/servicos/sla` | prazos em horas úteis pelo calendário da filial, pausa aguardando cliente e níveis de escalonamento |
| ERP-0290 | Portal atendimento cliente | implementado | `/portal-cliente/chamados` | cliente abre e acompanha os próprios chamados com login externo, responde e confirma a solução; visão do atendimento em /servicos/portal |

## Workflow BPM e aprovações

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0343 | Construtor de processos | implementado | `/workflow/fluxos` | alçadas + máquina de estados desenhada no editor visual |
| ERP-0344 | Designer de formulários | implementado | `/workflow/formularios` | campos, validação no servidor e versão por publicação |
| ERP-0345 | Editor de alçadas | implementado | `/workflow/processos` |  |
| ERP-0346 | Central de tarefas | implementado | `/workflow/tarefas` |  |
| ERP-0347 | Aprovação de documentos | implementado | `/workflow/tarefas` |  |
| ERP-0348 | Delegação de aprovação | implementado | `/workflow/delegacoes` |  |
| ERP-0349 | Notificações e SLAs | implementado | `/workflow/tarefas` | aviso no ERP e e-mail quando SMTP configurado; sem push móvel |
| ERP-0350 | Exceções e overrides | implementado | `/workflow/excecoes` |  |
| ERP-0351 | Instâncias de processo | implementado | `/workflow/tarefas` |  |
| ERP-0352 | Escalonamento automático | implementado | `/workflow/rotinas` | agendador interno com histórico de execuções |
| ERP-0353 | Histórico e auditoria BPM | implementado | `/workflow/tarefas` |  |
| ERP-0354 | Simulador de regras | implementado | `/workflow/processos` |  |

