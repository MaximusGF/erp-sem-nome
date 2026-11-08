# IJP One — 30 telas com contrato de campos e backlog de implementação

Conferência de `IJP_One_Novas_Telas_Campos.csv` (30 telas, 403 campos) e `IJP_One_Backlog_Implementacao.csv`
(9 épicos, 30 histórias, 18 testes de aceite) contra o sistema. As 415 telas do Atlas estão em
[matriz-415-reconciliada.csv](matriz-415-reconciliada.csv) (todas com rota, arquivo e endpoint reais).

## Telas

| Tela | Onde está | Acrescentado nesta conferência |
|---|---|---|
| COR-001 Empresa e filial | Configurações → Filiais; Corporativo → Perfil corporativo da filial | Moeda funcional, fuso horário, status de operação, conta padrão, regime tributário com vigência, marcas com vigência (`cadastros/complementos_one.py`) |
| MDM-001 Identidade entre sistemas | Integrações → Identidade entre sistemas | Estado do vínculo, organização externa, critério, confiança, revisor e hash da origem; nome similar não confirma; mudança na origem deixa suspeito (`integracoes/identidades.py`) |
| MDM-002 Produto, variantes e configurações | Cadastros → Produtos; Complemento do produto | Categoria de atendimento, unidade de venda com conversão exata, dimensões com unidade, acabamento obrigatório no configurável, rastreio de tonalidade |
| COM-001 Dossiê da obra | Comercial → Dossiês | Saúde derivada dos compromissos (IJP Intelligence) |
| COM-002/003 Formalização e itens | Comercial → Central de formalizações | — (versão, aditivo, ambientes, medidas já existentes) |
| COM-004 Aprovação comercial e alçadas | Workflow → Central de tarefas | Delegação limitada à alçada (domínio 01) |
| COM-005 Configurador técnico multimarcas | IJP Intelligence → Configurador | Regra por família e versão publicada por outra pessoa, compatibilidade (modelo/coleção/acabamento/acessório/acionamento), quantidade técnica com memória, preço sem override, custo restrito, snapshot com hash |
| INT-001 Compromissos | IJP Intelligence → Compromissos | Descrição verificável, área única, baseline imutável, reprogramação com justificativa e evidência, conclusão com evidência por tipo |
| INT-002 Dependências | IJP Intelligence → Compromissos | FS/SS/FF/condicional, espera não negativa, sem ciclo bloqueante, grafo versionado a cada mudança |
| INT-003 Simulador de impactos | IJP Intelligence → Simulador | Propagação pela versão do grafo, documentos atingidos com causa, restrições, qualidade dos dados; nunca grava; pedido de alteração só por ação explícita |
| INT-004 Promessa ATP/CTP | IJP Intelligence → Promessa | Estoque elegível, recebimento só de OC confirmada, capacidade de instalação, transporte por UF, calendário, faixa de incerteza, alternativas, aprovação versionada, cálculo de mais de 24 h não é prometido |
| INT-005 Radar de riscos | IJP Intelligence → Radar | Detecção automática sem duplicar, probabilidade só com fonte, mitigação com responsável/prazo/evidência, encerramento com motivo e evidência |
| INT-006 Mineração de processos | IJP Intelligence → Mineração | Casos P2P e de domínio, variantes, tempos em horas corridas e úteis, desvios do modelo aprovado, viés de casos abertos |
| INT-007 Catálogo de indicadores | BI → Catálogo de indicadores | Pergunta de decisão, grão, dimensões autorizadas, origem, frescor, política de acesso, fórmula versionada (`bi/catalogo_v5.py`) |
| INT-008 Passaporte digital | IJP Intelligence → Passaporte; `/passaporte/{token}` público | Variante congelada, GTIN validado, documentos, garantia, serviços; QR só com token; vista pública segmentada (fornecedor, pedido e NF nunca públicos) |
| PUR-001 Solicitação e cotação vinculadas à venda | Compras (requisição/RFQ/triagem) | Avaliação técnica no mapa e consolidação por unidade (domínio 04) |
| WMS-001 Reserva e disponibilidade real | Estoque → Reservas | Quarentena fora do disponível (domínio 06) |
| LOG-001 Entrega, montagem e prova | Logística → Ordens de transporte | Devolução retida até inspeção (domínio 07) |
| FIN-001 Título e vínculo comercial | Financeiro → Contas a pagar/receber; Bloqueio de pagamento | Bloqueio de pagamento com motivo, liberação por outra pessoa, barra baixa e lote bancário |
| BNK-001 Lote bancário e remessa | Bancário → Lotes | Hash do conteúdo aprovado (domínio 09) |
| FIS-001 Recepção de documento fiscal | Fiscal → DF-e/entrada XML | — |
| FIS-002 Regras fiscais versionadas | Fiscal → Regras fiscais: escopo, testes e publicação | Escopo (filial, UF origem, CRT), vigência, estados RASCUNHO→TESTE→PUBLICADO→INATIVO, casos de regressão, conflito de sobreposição, regra publicada imutável; o cálculo respeita vigência e escopo (`fiscal/regras_escopo.py`) |
| ACC-001 Evento contábil | Contábil → Eventos/lotes | Conciliação obrigatória no fechamento (domínio 11) |
| HR-001 Capacidade, competências e escalas | RH → Capacidade | — (domínio 14) |
| CON-001/002/003 Monitor, importação e divergências | Integrações → Monitor; Importação; Cadastros → Conflitos de dados | Conflitos de dados e chave externa sem re-apontar (domínio 02) |
| PORT-001 Portal do cliente | `/portal-cliente` | — |
| SEC-001 Acesso e segregação | Segurança → Perfis, identidades, SoD | — |

## Testes de aceite do backlog

| Teste | Coberto por |
|---|---|
| TEST-MDM-001 segundo lote não duplica | `test_importacao::test_parceiros_deduplica_por_documento_e_atualiza_so_quando_pedido` e `test_cadastros_mestres_v5` |
| TEST-FORM-001/002 rascunho e aditivo | `test_formalizacao` |
| TEST-FOCCO-001 pedido de fábrica bloqueado sem revisão | `test_engenharia_tecnico` (liberação presa ao hash da revisão) |
| TEST-STOCK-001 saldo recusado sem reserva inconsistente | `test_estoque_wms` (reserva acima do disponível) |
| TEST-PROC-001 dependentes recalculados e riscos | `test_inteligencia::test_compromissos_*`, `test_radar_*` |
| TEST-SIM-001 simulação não altera transação | `test_inteligencia::test_compromissos_dependencias_e_simulacao` |
| TEST-FIN-001 vincular sem título repetido | `test_integracoes` (entrada idempotente) |
| TEST-BANK-001 retorno não baixa por envio | `test_bancario::test_fluxo_completo_*` |
| TEST-BANK-002 resultado desconhecido → consulta | `test_aceite_ijp_one::test_bank_002_*` |
| TEST-FISCAL-001 chave duplicada | `test_apuracao_fiscal`, `test_importacao` |
| TEST-FISCAL-002 casos por data; regra antiga preservada | `test_complementos_one::test_regra_fiscal_versionada_*`, `test_fiscal_v5` |
| TEST-ACC-001 um lote, partidas equilibradas | `test_contabil_gestao`, `test_contabil_avancado` |
| TEST-RH-001 negado no backend | `test_desenvolvimento`, `test_rh_dominio14` |
| TEST-PORT-001 negado por URL | `test_portais` |
| TEST-BI-001 métricas conciliadas | `test_bi` (rastreio do indicador) |
| TEST-CON-001 fila reprocessa sem duplicar | `test_integracoes` |
| TEST-SEC-001 SoD no servidor | `test_seguranca_identidades`, `test_workflow` |

Épicos P0 a P8: P0–P4 e P6 estão cobertos pelos módulos de cadastro, formalização, operação, integrações e BI;
P5 (compromissos e promessas) e P7 (simulação) pelo IJP Intelligence; P8 (experiência premium) pelos portais e pelo
passaporte digital.
