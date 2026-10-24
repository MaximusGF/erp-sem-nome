# Telas do Atlas e onde estão no sistema

Situação de cada tela do catálogo funcional e a rota da interface que a implementa.

Totais: implementado 191, nao_iniciado 176, parcial 48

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
| ERP-0369 | Painel saúde serviços | nao_iniciado | `` |  |
| ERP-0370 | Configurações globais | nao_iniciado | `` |  |
| ERP-0371 | Empresas e parâmetros por filial | parcial | `/financeiro/parametros` | parâmetros do financeiro por coligada |
| ERP-0372 | Filas de processamento | nao_iniciado | `` |  |
| ERP-0373 | Tarefas agendadas | nao_iniciado | `` |  |
| ERP-0374 | Histórico de execução | nao_iniciado | `` |  |
| ERP-0375 | Monitor banco de dados | nao_iniciado | `` |  |
| ERP-0376 | Plano backup e restauração | nao_iniciado | `` |  |
| ERP-0377 | Gerenciamento de versões | nao_iniciado | `` |  |
| ERP-0378 | Feature flags | nao_iniciado | `` |  |
| ERP-0379 | Certificados digitais | implementado | `/fiscal/certificados` |  |
| ERP-0380 | Parâmetros de integração | nao_iniciado | `` |  |
| ERP-0381 | Monitor de storage documentos | nao_iniciado | `` |  |
| ERP-0382 | Gerenciamento de logs | nao_iniciado | `` |  |
| ERP-0383 | Homologação e dados fictícios | nao_iniciado | `` |  |

## BI analytics e inteligência

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0384 | Home executiva | parcial | `/` | painel inicial com indicadores |
| ERP-0385 | Construtor relatórios | nao_iniciado | `` |  |
| ERP-0386 | Cubos analíticos | implementado | `/cubos` |  |
| ERP-0387 | Consultas SQL somente leitura | implementado | `/consultas-sql` |  |
| ERP-0388 | Dashboards configuráveis | nao_iniciado | `` |  |
| ERP-0389 | Relatórios financeiros aging | nao_iniciado | `` |  |
| ERP-0390 | Margem e rentabilidade | nao_iniciado | `` |  |
| ERP-0391 | Projeção de fluxo de caixa | nao_iniciado | `` |  |
| ERP-0392 | Previsão estatística e IA | nao_iniciado | `` |  |
| ERP-0393 | Detecção anomalias | nao_iniciado | `` |  |
| ERP-0394 | Alertas gerenciais | nao_iniciado | `` |  |
| ERP-0395 | Relatórios agendados | nao_iniciado | `` |  |
| ERP-0396 | Auditoria de dados | nao_iniciado | `` |  |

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
| ERP-0181 | Leads | nao_iniciado | `` |  |
| ERP-0182 | Oportunidades | nao_iniciado | `` |  |
| ERP-0183 | Carteira de clientes | parcial | `/comercial/dossies` | carteira por projeto e cliente; falta visão de carteira do vendedor |
| ERP-0184 | Orçamento de vendas | parcial | `/comercial/orcamentos` | orçamento importado de Salesforce/Focco com versões; falta orçamento próprio |
| ERP-0185 | Simulador de margem | parcial | `/comercial/formalizacoes` | margem por item e total (custo, tributos, comissão, frete); falta simulação avulsa |
| ERP-0186 | Tabelas e políticas de preço | implementado | `/vendas/tabelas` |  |
| ERP-0187 | Aprovação de desconto | implementado | `/comercial/formalizacoes` |  |
| ERP-0188 | Pedidos de venda | implementado | `/vendas` |  |
| ERP-0189 | Reserva e disponibilidade | parcial | `/comercial/formalizacoes` | reserva comercial por item; falta reserva física com expiração |
| ERP-0190 | Separação de vendas | nao_iniciado | `` |  |
| ERP-0191 | Faturamento de vendas | parcial | `/vendas` | faturamento parcial e NF-e; falta faturamento agrupado |
| ERP-0192 | Expedição comercial | parcial | `/comercial/formalizacoes` | agendamento, execução por etapa e aceite; falta romaneio e carga |
| ERP-0193 | Devoluções e trocas | parcial | `/vendas` | devolução de venda; falta troca com nova entrega |
| ERP-0194 | Comissões | implementado | `/comercial/formalizacoes` |  |
| ERP-0195 | Contratos comerciais | parcial | `/comercial/formalizacoes` | contrato, assinatura, aditivo e distrato; falta reajuste e renovação |
| ERP-0196 | Pós-venda e garantia | parcial | `/comercial/formalizacoes` | assistência e ocorrência; falta controle de garantia por item |

## Compras e suprimentos

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0037 | Painel de compras | parcial | `/` | indicadores de compras no painel inicial |
| ERP-0038 | Fila de requisições | parcial | `/compras/requisicoes` | fila de requisições; falta triagem e consolidação |
| ERP-0039 | Triagem e validação | nao_iniciado | `` |  |
| ERP-0040 | Solicitação de cotação RFQ | nao_iniciado | `` |  |
| ERP-0041 | Propostas recebidas | nao_iniciado | `` |  |
| ERP-0042 | Mapa comparativo | nao_iniciado | `` |  |
| ERP-0043 | Negociação e rodadas | nao_iniciado | `` |  |
| ERP-0044 | Aprovação da compra | parcial | `/compras/alcadas` | alçadas por valor; falta aprovação paralela e substituto |
| ERP-0045 | Pedido de compra OC | implementado | `/compras` |  |
| ERP-0046 | Acompanhamento de OCs | parcial | `/compras` | acompanhamento pela lista; falta follow-up e previsão de entrega |
| ERP-0047 | Compras por contrato | nao_iniciado | `` |  |
| ERP-0048 | Compras emergenciais | nao_iniciado | `` |  |
| ERP-0049 | Conferência de recebimento | parcial | `/compras` | recebimento com nota do fornecedor; falta conferência física por item e avaria |
| ERP-0050 | Gestão de divergências | parcial | `/compras` | divergência de chave/duplicidade; falta gestão de divergência de preço e quantidade |
| ERP-0051 | Devolução ao fornecedor | parcial | `/compras` | devolução com tributos proporcionais; falta autorização e inspeção |
| ERP-0052 | Homologação de fornecedores | nao_iniciado | `` |  |
| ERP-0053 | Avaliação de fornecedores | nao_iniciado | `` |  |
| ERP-0054 | Savings e resultados | nao_iniciado | `` |  |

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
| ERP-0302 | Central de contratos | parcial | `/comercial/formalizacoes` | contratos vinculados por formalização, com o dono do documento |
| ERP-0303 | Cadastro e minuta | nao_iniciado | `` |  |
| ERP-0304 | Cláusulas e obrigações | nao_iniciado | `` |  |
| ERP-0305 | Aprovação e assinatura | parcial | `/comercial/formalizacoes` | registro de assinatura e signatários; falta assinatura eletrônica |
| ERP-0306 | Aditivos | parcial | `/comercial/formalizacoes` | aditivo como nova versão vinculada; falta cálculo de reajuste |
| ERP-0307 | Reajuste e indexadores | nao_iniciado | `` |  |
| ERP-0308 | Medições contratuais | nao_iniciado | `` |  |
| ERP-0309 | Renovações e vencimentos | nao_iniciado | `` |  |
| ERP-0310 | Garantias e seguros | nao_iniciado | `` |  |
| ERP-0311 | Rescisão contratual | parcial | `/comercial/formalizacoes` | distrato com estorno de comissão; falta apuração de multa |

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
| ERP-0063 | Dashboard de estoque | parcial | `/` | saldos no painel inicial |
| ERP-0064 | Consulta de saldo | implementado | `/estoque/saldos` |  |
| ERP-0065 | Entrada de materiais | parcial | `/estoque/movimentos` | entrada por movimento; falta pré-recebimento e armazenagem |
| ERP-0066 | Saída e consumo | parcial | `/estoque/movimentos` | saída por movimento; falta requisição de consumo |
| ERP-0067 | Transferência interna | implementado | `/estoque/movimentos` |  |
| ERP-0068 | Reservas de estoque | parcial | `/comercial/formalizacoes` | reserva comercial da formalização; falta reserva com saldo bloqueado |
| ERP-0069 | Conferência física | nao_iniciado | `` |  |
| ERP-0070 | Endereçamento | parcial | `/estoque/locais` | locais de estoque; falta endereçamento por posição/zona |
| ERP-0071 | Picking | nao_iniciado | `` |  |
| ERP-0072 | Packing e expedição | nao_iniciado | `` |  |
| ERP-0073 | Inventário rotativo | nao_iniciado | `` |  |
| ERP-0074 | Ajuste de inventário | parcial | `/estoque/movimentos` | ajuste por movimento; falta contagem, recontagem e aprovação |
| ERP-0075 | Lotes e rastreabilidade | nao_iniciado | `` |  |
| ERP-0076 | Números de série | nao_iniciado | `` |  |
| ERP-0077 | Qualidade de recebimento | nao_iniciado | `` |  |
| ERP-0078 | Reposição e MRP | nao_iniciado | `` |  |
| ERP-0079 | Valorização estoque | parcial | `/estoque/kardex` | custo médio e kardex; falta reavaliação e métodos alternativos |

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
| ERP-0397 | Biblioteca documental | nao_iniciado | `` |  |
| ERP-0398 | Upload e classificação | nao_iniciado | `` |  |
| ERP-0399 | Modelos e templates | nao_iniciado | `` |  |
| ERP-0400 | Geração automática | nao_iniciado | `` |  |
| ERP-0401 | Assinaturas eletrônicas | nao_iniciado | `` |  |
| ERP-0402 | Gestão de versões | nao_iniciado | `` |  |
| ERP-0403 | Prazo de guarda e descarte | nao_iniciado | `` |  |
| ERP-0404 | Pesquisa e auditoria documental | nao_iniciado | `` |  |
| ERP-0405 | Repositório fiscal eletrônico | nao_iniciado | `` |  |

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
| ERP-0406 | Inventário dados pessoais | nao_iniciado | `` |  |
| ERP-0407 | Solicitações dos titulares | nao_iniciado | `` |  |
| ERP-0408 | Gestão consentimentos | nao_iniciado | `` |  |
| ERP-0409 | Bases legais e finalidade | nao_iniciado | `` |  |
| ERP-0410 | Mapeamento de operadores | nao_iniciado | `` |  |
| ERP-0411 | Registro incidentes pessoais | nao_iniciado | `` |  |
| ERP-0412 | Retenção e anonimização | nao_iniciado | `` |  |
| ERP-0413 | Relatório impacto privacidade | nao_iniciado | `` |  |
| ERP-0414 | Auditoria compliance | nao_iniciado | `` |  |
| ERP-0415 | Política anticorrupção e terceiros | nao_iniciado | `` |  |

## Logística e transportes

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0080 | Painel logístico | nao_iniciado | `` |  |
| ERP-0081 | Contratação de frete | nao_iniciado | `` |  |
| ERP-0082 | Ordens de transporte | nao_iniciado | `` |  |
| ERP-0083 | Roteirização | nao_iniciado | `` |  |
| ERP-0084 | Romaneio de carga | nao_iniciado | `` |  |
| ERP-0085 | Rastreamento de cargas | nao_iniciado | `` |  |
| ERP-0086 | Containers | nao_iniciado | `` |  |
| ERP-0087 | Consolidação de cargas | nao_iniciado | `` |  |
| ERP-0088 | Ocorrências de transporte | parcial | `/comercial/formalizacoes` | ocorrência registrada na execução; falta tratativa com transportadora |
| ERP-0089 | Comprovante de entrega POD | parcial | `/comercial/formalizacoes` | aceite com evidência; falta POD assinado digitalmente |
| ERP-0090 | Fretes e custos logísticos | nao_iniciado | `` |  |
| ERP-0091 | Indicadores de entrega | nao_iniciado | `` |  |

## Manutenção e facilities

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0269 | Cadastro de equipamentos | nao_iniciado | `` |  |
| ERP-0270 | Planos preventivos | nao_iniciado | `` |  |
| ERP-0271 | Solicitação de manutenção | nao_iniciado | `` |  |
| ERP-0272 | Ordem de manutenção | nao_iniciado | `` |  |
| ERP-0273 | Execução da OS | nao_iniciado | `` |  |
| ERP-0274 | Paradas de equipamento | nao_iniciado | `` |  |
| ERP-0275 | Gestão peças e ferramentas | nao_iniciado | `` |  |
| ERP-0276 | Contratos de manutenção | nao_iniciado | `` |  |
| ERP-0277 | Inspeção de facilities | nao_iniciado | `` |  |
| ERP-0278 | Indicadores manutenção | nao_iniciado | `` |  |

## Patrimônio e ativo imobilizado

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0220 | Painel patrimonial | parcial | `/patrimonio/bens` | lista de bens como painel patrimonial |
| ERP-0221 | Cadastro do bem | implementado | `/patrimonio/bens` |  |
| ERP-0222 | Aquisição e incorporação | nao_iniciado | `` |  |
| ERP-0223 | Plano de depreciação | parcial | `/patrimonio/grupos` | taxa por grupo; falta plano por bem com valor residual |
| ERP-0224 | Cálculo e contabilização da depreciação | implementado | `/patrimonio/depreciacao` |  |
| ERP-0225 | Transferência patrimonial | nao_iniciado | `` |  |
| ERP-0226 | Inventário patrimonial | nao_iniciado | `` |  |
| ERP-0227 | Ajustes e reavaliações | nao_iniciado | `` |  |
| ERP-0228 | Baixa e alienação de ativo | parcial | `/patrimonio/bens` | baixa por valor contábil; falta alienação com documento fiscal |
| ERP-0229 | Manutenção do patrimônio | nao_iniciado | `` |  |
| ERP-0230 | Seguros patrimoniais | nao_iniciado | `` |  |
| ERP-0231 | Relatórios patrimônio | nao_iniciado | `` |  |

## Portal de fornecedores

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0055 | Cadastro e onboarding | nao_iniciado | `` |  |
| ERP-0056 | RFQs recebidas | nao_iniciado | `` |  |
| ERP-0057 | Enviar proposta | nao_iniciado | `` |  |
| ERP-0058 | Pedidos recebidos | nao_iniciado | `` |  |
| ERP-0059 | Confirmar entrega | nao_iniciado | `` |  |
| ERP-0060 | Documentos e NF-e do fornecedor | nao_iniciado | `` |  |
| ERP-0061 | Ocorrências de fornecimento | nao_iniciado | `` |  |
| ERP-0062 | Consulta de pagamentos | nao_iniciado | `` |  |

## Portal do cliente e e-commerce

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0291 | Área do cliente | nao_iniciado | `` |  |
| ERP-0292 | Cadastro e onboarding cliente | nao_iniciado | `` |  |
| ERP-0293 | Catálogo online | nao_iniciado | `` |  |
| ERP-0294 | Produto detalhado | nao_iniciado | `` |  |
| ERP-0295 | Carrinho de vendas | nao_iniciado | `` |  |
| ERP-0296 | Checkout e pagamento | nao_iniciado | `` |  |
| ERP-0297 | Meus pedidos | nao_iniciado | `` |  |
| ERP-0298 | Solicitação de devolução | nao_iniciado | `` |  |
| ERP-0299 | Meus pagamentos e faturas | nao_iniciado | `` |  |
| ERP-0300 | Minhas entregas | nao_iniciado | `` |  |
| ERP-0301 | Avaliações e atendimento | nao_iniciado | `` |  |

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
| ERP-0244 | Painel produção | nao_iniciado | `` |  |
| ERP-0245 | Ficha técnica BOM | nao_iniciado | `` |  |
| ERP-0246 | Roteiro de fabricação | nao_iniciado | `` |  |
| ERP-0247 | Planejamento de materiais MRP | nao_iniciado | `` |  |
| ERP-0248 | Plano mestre MPS | nao_iniciado | `` |  |
| ERP-0249 | Ordem de produção | nao_iniciado | `` |  |
| ERP-0250 | Requisição de materiais produção | nao_iniciado | `` |  |
| ERP-0251 | Apontamento de produção | nao_iniciado | `` |  |
| ERP-0252 | Paradas e perdas | nao_iniciado | `` |  |
| ERP-0253 | Inspeção em processo | nao_iniciado | `` |  |
| ERP-0254 | Produto acabado e entrada estoque | nao_iniciado | `` |  |
| ERP-0255 | Custeio industrial | nao_iniciado | `` |  |
| ERP-0256 | Reprocessamento e retrabalho | nao_iniciado | `` |  |
| ERP-0257 | Encerramento OP | nao_iniciado | `` |  |

## Projetos e obras

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0232 | Portfólio de projetos | parcial | `/comercial/dossies` | portfólio pelos dossiês; falta visão de rentabilidade por projeto |
| ERP-0233 | Cadastro do projeto | parcial | `/comercial/dossies` | obra, ambientes, arquiteto e especificadores; falta EAP e cronograma |
| ERP-0234 | Estrutura analítica EAP | nao_iniciado | `` |  |
| ERP-0235 | Cronograma e marcos | nao_iniciado | `` |  |
| ERP-0236 | Alocação de recursos | nao_iniciado | `` |  |
| ERP-0237 | Apontamento horas | nao_iniciado | `` |  |
| ERP-0238 | Despesas do projeto | nao_iniciado | `` |  |
| ERP-0239 | Medição de obra e contrato | parcial | `/comercial/formalizacoes` | medição em obra com aprovação; falta medição contratual por boletim |
| ERP-0240 | Mudança de escopo | parcial | `/comercial/formalizacoes` | mudança de escopo por aditivo com recálculo; falta análise de impacto formal |
| ERP-0241 | Riscos e impedimentos | nao_iniciado | `` |  |
| ERP-0242 | Entrega e aceite | parcial | `/comercial/formalizacoes` | entrega e aceite do cliente com evidência; falta termo de entrega |
| ERP-0243 | Encerramento do projeto | nao_iniciado | `` |  |

## Qualidade e conformidade

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0258 | Plano de controle qualidade | nao_iniciado | `` |  |
| ERP-0259 | Inspeção de recebimento | nao_iniciado | `` |  |
| ERP-0260 | Inspeção em estoque | nao_iniciado | `` |  |
| ERP-0261 | Não conformidades | nao_iniciado | `` |  |
| ERP-0262 | Quarentena e liberação | nao_iniciado | `` |  |
| ERP-0263 | Ação corretiva CAPA | nao_iniciado | `` |  |
| ERP-0264 | Auditorias internas | nao_iniciado | `` |  |
| ERP-0265 | Homologação de fornecedores | nao_iniciado | `` |  |
| ERP-0266 | Certificações e calibrações | nao_iniciado | `` |  |
| ERP-0267 | Reclamações e garantia qualidade | nao_iniciado | `` |  |
| ERP-0268 | Indicadores e melhorias | nao_iniciado | `` |  |

## RH, DP e folha

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0197 | Painel RH | parcial | `/` | indicadores de RH no painel inicial |
| ERP-0198 | Requisição de vaga | nao_iniciado | `` |  |
| ERP-0199 | Recrutamento e seleção | nao_iniciado | `` |  |
| ERP-0200 | Admissão | nao_iniciado | `` |  |
| ERP-0201 | Cadastro do funcionário | implementado | `/folha/funcionarios` |  |
| ERP-0202 | Contratos e movimentações | nao_iniciado | `` |  |
| ERP-0203 | Cargos e remuneração | parcial | `/folha/cargos` | cargos e salário; falta faixa salarial e progressão |
| ERP-0204 | Escalas e jornadas | nao_iniciado | `` |  |
| ERP-0205 | Ponto eletrônico | nao_iniciado | `` |  |
| ERP-0206 | Tratamento de ponto | nao_iniciado | `` |  |
| ERP-0207 | Férias | implementado | `/folha/ferias` |  |
| ERP-0208 | Afastamentos e licenças | nao_iniciado | `` |  |
| ERP-0209 | Benefícios | nao_iniciado | `` |  |
| ERP-0210 | Rubricas e incidências | implementado | `/folha/eventos` |  |
| ERP-0211 | Movimento da folha | implementado | `/folha/lancamentos` |  |
| ERP-0212 | Cálculo da folha | implementado | `/folha/calculo` |  |
| ERP-0213 | 13º salário | parcial | `/folha/calculo` | 1ª e 2ª parcela do 13º; falta folha complementar |
| ERP-0214 | Rescisão | implementado | `/folha/rescisoes` |  |
| ERP-0215 | Eventos eSocial | nao_iniciado | `` |  |
| ERP-0216 | SST e medicina | nao_iniciado | `` |  |
| ERP-0217 | Treinamentos | nao_iniciado | `` |  |
| ERP-0218 | Avaliação desempenho | nao_iniciado | `` |  |
| ERP-0219 | Portal do colaborador | nao_iniciado | `` |  |

## Segurança e identidades

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0355 | Cadastro de usuários | implementado | `/seguranca/usuarios` |  |
| ERP-0356 | Grupos e perfis de acesso | implementado | `/seguranca/perfis` |  |
| ERP-0357 | Permissões por operação | implementado | `/seguranca/perfis` |  |
| ERP-0358 | Matriz segregação de funções | nao_iniciado | `` |  |
| ERP-0359 | Login e SSO | nao_iniciado | `` |  |
| ERP-0360 | Dispositivos e sessões | parcial | `/seguranca/sessoes` | sessões ativas; falta registro de dispositivos |
| ERP-0361 | Rotação de credenciais técnicas | nao_iniciado | `` |  |
| ERP-0362 | Aprovação de acessos | nao_iniciado | `` |  |
| ERP-0363 | Revisão periódica de acesso | nao_iniciado | `` |  |
| ERP-0364 | Política de senha/MFA | parcial | `/seguranca/politica` | política de senha e bloqueio; falta MFA |
| ERP-0365 | Auditoria de acesso | implementado | `/seguranca/auditoria` |  |
| ERP-0366 | Logs imutáveis operacionais | parcial | `/seguranca/auditoria` | log de alterações; falta imutabilidade garantida |
| ERP-0367 | Gestão incidentes segurança | nao_iniciado | `` |  |
| ERP-0368 | Recertificação e desligamento | nao_iniciado | `` |  |

## Serviços e assistência técnica

| Tela | Nome | Situação | Rota | Observação |
|---|---|---|---|---|
| ERP-0279 | Catálogo de serviços | nao_iniciado | `` |  |
| ERP-0280 | Chamados de assistência | parcial | `/comercial/formalizacoes` | assistência aberta na formalização; falta fila de chamados com SLA |
| ERP-0281 | Triagem técnica | nao_iniciado | `` |  |
| ERP-0282 | Orçamento de serviços | nao_iniciado | `` |  |
| ERP-0283 | Ordem de serviço | parcial | `/comercial/formalizacoes` | execução de montagem/instalação agendada; falta OS com apontamento |
| ERP-0284 | Agenda de técnicos | nao_iniciado | `` |  |
| ERP-0285 | Execução e checklist | parcial | `/comercial/formalizacoes` | execução com ocorrência e evidência; falta checklist configurável |
| ERP-0286 | Aceite de serviço | implementado | `/comercial/formalizacoes` |  |
| ERP-0287 | Faturamento de serviços | nao_iniciado | `` |  |
| ERP-0288 | Garantias de serviços | nao_iniciado | `` |  |
| ERP-0289 | SLA e escalonamento | nao_iniciado | `` |  |
| ERP-0290 | Portal atendimento cliente | nao_iniciado | `` |  |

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

