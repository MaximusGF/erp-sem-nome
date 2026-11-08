# Matriz de permissões

387 recursos. Cada perfil recebe, por recurso, as ações abaixo. O administrador tem todas.

## CADASTROS

| Recurso | Descrição | Ações |
|---|---|---|
| `CAD_AUXILIARES` | Cadastros auxiliares (grupos, regiões, condições, naturezas, vendedores) | consultar, incluir, alterar, excluir |
| `CAD_CREDITO` | Crédito de clientes: perfil, limites e bloqueios | consultar, incluir, alterar, excluir, aprovar |
| `CAD_GOVERNANCA` | Governança de dados mestres: caixa de entrada, duplicidades, conflitos e regras de qualidade | consultar, incluir, validar, homologar, publicar, regras |
| `CAD_HOMOLOGACAO` | Homologação, documentos e avaliação de fornecedores | consultar, incluir, alterar, excluir, aprovar |
| `CAD_PARCEIROS` | Clientes e fornecedores | consultar, incluir, alterar, excluir |
| `CAD_PRODUTOS` | Produtos | consultar, incluir, alterar, excluir |

## COMERCIAL

| Recurso | Descrição | Ações |
|---|---|---|
| `CML_DOSSIES` | Dossiês de projeto (One Stop Shop) | consultar, incluir, alterar, excluir |
| `CML_ESTRUTURA` | Marcas, lojas e políticas de comissão do grupo | consultar, incluir, alterar, excluir |
| `CML_FORMALIZACOES` | Formalização de vendas | consultar, incluir, alterar, enviar, conferir, aprovar, liberar, revisar, faturar, importar, cancelar |
| `CML_PENDENCIAS` | Pendências entre setores da formalização | consultar, incluir, alterar |
| `COM_COMISSOES` | Comissões de vendedores | consultar, calcular |
| `COM_TABELAS` | Tabelas de preço | consultar, incluir, alterar, excluir |
| `CRM_CARTEIRA` | Carteira de clientes por vendedor | consultar, incluir, alterar, excluir |
| `CRM_CATALOGO` | Catálogo B2B e pedidos do catálogo | consultar, incluir, alterar, excluir, publicar |
| `CRM_COMISSOES` | Extrato e pagamento de comissões | consultar, incluir, pagar, cancelar |
| `CRM_CONTRATOS` | Contratos comerciais: reajuste e renovação | consultar, incluir, alterar, excluir, reajustar, renovar, cancelar |
| `CRM_DESCONTOS` | Política de descontos e alçadas | consultar, incluir, alterar, excluir |
| `CRM_EQUIPES` | Canais de venda e equipes comerciais | consultar, incluir, alterar, excluir |
| `CRM_EXPEDICAO` | Expedição comercial: carga e romaneio | consultar, incluir, alterar, excluir, expedir, cancelar |
| `CRM_FATURAMENTO` | Faturamento agrupado de pedidos | consultar, faturar |
| `CRM_GARANTIAS` | Pós-venda e garantia por item | consultar, incluir, alterar, excluir |
| `CRM_LEADS` | Leads e atividades de prospecção | consultar, incluir, alterar, excluir, converter |
| `CRM_METAS` | Metas de vendas | consultar, incluir, alterar, excluir |
| `CRM_OPORTUNIDADES` | Oportunidades (kanban por estágio) | consultar, incluir, alterar, excluir, converter |
| `CRM_ORCAMENTOS` | Orçamento de vendas (interno, com versões) | consultar, incluir, alterar, excluir, enviar, aprovar, converter, cancelar |
| `CRM_RESERVAS` | Reserva comercial com prazo | consultar, incluir, alterar, excluir, cancelar |
| `CRM_REVOPS` | Revenue operations e relatórios comerciais | consultar |
| `CRM_SEPARACAO` | Separação de vendas | consultar, incluir, alterar, excluir, conferir, faturar, cancelar |
| `CRM_SIMULADOR` | Simulador de margem | consultar, incluir, alterar, excluir |
| `CRM_TROCAS` | Trocas com nova entrega | consultar, incluir, alterar, excluir, aprovar, executar, cancelar |
| `MOV_VENDA` | Pedidos e notas de venda | consultar, incluir, alterar, excluir, aprovar, reabrir, concluir, faturar, encerrar, devolver, cancelar |
| `PTL_CLIENTE` | Retaguarda do e-commerce: configuração, cupons, pedidos, devoluções e avaliações | consultar, incluir, alterar, excluir, aprovar, responder |
| `PTL_PAGAMENTOS` | Gateway de cartão e pagamentos do checkout do portal | consultar, alterar, conciliar |
| `SRV_AGENDA` | Técnicos e agenda de visitas | consultar, incluir, alterar, excluir |
| `SRV_CATALOGO` | Catálogo de serviços e checklists | consultar, incluir, alterar, excluir |
| `SRV_CHAMADOS` | Chamados de assistência e triagem técnica | consultar, incluir, alterar, excluir, encerrar, cancelar |
| `SRV_FATURAMENTO` | Faturamento de serviços | consultar, incluir, alterar, excluir, faturar, cancelar |
| `SRV_GARANTIAS` | Garantias de serviços | consultar, incluir, alterar, excluir |
| `SRV_ORCAMENTOS` | Orçamentos de serviço | consultar, incluir, alterar, excluir, aprovar, cancelar |
| `SRV_ORDENS` | Ordens de serviço, execução e aceite | consultar, incluir, alterar, excluir, executar, aprovar, cancelar |
| `SRV_PORTAL` | Portal de atendimento ao cliente | consultar, incluir |
| `SRV_SLA` | Políticas de SLA e escalonamento | consultar, incluir, alterar, excluir |

## COMPRAS

| Recurso | Descrição | Ações |
|---|---|---|
| `CMP_ALCADAS` | Alçadas de aprovação de compras | consultar, incluir, alterar, excluir |
| `CMP_AVALIACAO` | Avaliação de fornecedores | consultar, incluir, alterar, excluir, concluir |
| `CMP_CATEGORIAS` | Categorias de compra | consultar, incluir, alterar, excluir |
| `CMP_COMPARTILHADAS` | Compras compartilhadas entre filiais (distribuição, recebimento e rateio) | consultar, incluir, receber, cancelar |
| `CMP_CONTRATOS` | Contratos de fornecimento e catálogo | consultar, incluir, alterar, excluir, ativar, liberar, reajustar, encerrar |
| `CMP_COTACOES` | Requisições, cotações e ordens de compra | consultar, incluir, alterar, excluir, aprovar, reabrir, cancelar, concluir, emitir |
| `CMP_DESENV_FORNECEDOR` | Desenvolvimento de fornecedor: convite, documentos, qualificação, scorecard e bloqueio | consultar, convidar, revisar, avaliar, aprovar, scorecard, bloquear |
| `CMP_DEVOLUCOES` | Devolução ao fornecedor | consultar, incluir, inspecionar, autorizar, expedir, cancelar |
| `CMP_EMERGENCIAIS` | Compras emergenciais | consultar, incluir, alterar, aprovar, emitir |
| `CMP_HOMOLOGACAO` | Homologação de fornecedores por categoria | consultar, incluir, alterar, excluir, aprovar |
| `CMP_IMPORTAR_XML` | Importação de XML de NF-e | consultar, importar |
| `CMP_NOTAS` | Notas do fornecedor, três vias e divergências | consultar, incluir, decidir, liberar, cancelar |
| `CMP_ORDENS` | Acompanhamento de OCs, follow-up e custos adicionais | consultar, alterar, confirmar, encerrar |
| `CMP_PAINEL` | Painel de compras e metas | consultar, alterar |
| `CMP_RECEBIMENTOS` | Conferência de recebimento | consultar, incluir, aceitar, estornar |
| `CMP_RFQ` | Solicitação de cotação, propostas, mapa e negociação | consultar, incluir, alterar, excluir, enviar, adjudicar, negociar, cancelar |
| `CMP_SAVINGS` | Savings e resultados | consultar, apurar, validar |
| `CMP_TRIAGEM` | Fila, triagem e consolidação de requisições | consultar, alterar, triar, consolidar |
| `MOV_COMPRA` | Pedidos e notas de compra | consultar, incluir, alterar, excluir, aprovar, reabrir, concluir, faturar, encerrar, devolver, cancelar |
| `PTL_FORNECEDOR` | Retaguarda do portal de fornecedores: documentos, esclarecimentos e ocorrências | consultar, aprovar, responder |

## CONTABIL

| Recurso | Descrição | Ações |
|---|---|---|
| `CTB_DIMENSOES` | Dimensões livres de análise | consultar, incluir, alterar, excluir |
| `CTB_LANCAMENTOS` | Lançamentos contábeis | consultar, incluir, estornar |
| `CTB_ORCAMENTO` | Orçamento contábil | consultar, alterar |
| `CTB_PARAMETROS` | Parâmetros e eventos de integração | consultar, incluir, alterar, excluir |
| `CTB_PERIODOS` | Períodos e apuração do resultado | consultar, alterar, apurar |
| `CTB_PLANO` | Plano de contas, centros de custo e históricos | consultar, incluir, alterar, excluir |
| `CTB_RECEITAS` | Reconhecimento de receita (CPC 47) | consultar, incluir, alterar, excluir |
| `CTB_RELATORIOS` | Balancete, razão, DRE e balanço | consultar |
| `CTL_CAPEX` | Planejamento de CAPEX | consultar, incluir, alterar, excluir, aprovar |
| `CTL_INDICADORES` | Metas e indicadores | consultar, incluir, alterar, excluir |
| `CTL_ORCAMENTO` | Orçamento empresarial, propostas, remanejamentos e forecast | consultar, incluir, alterar, excluir, aprovar |
| `CTL_RATEIOS` | Custos e rateios entre centros | consultar, incluir, alterar, excluir |

## ENGENHARIA

| Recurso | Descrição | Ações |
|---|---|---|
| `ENG_AGENDA` | Engenharia: agenda e painel da conferência | consultar, confirmar, reagendar |
| `ENG_ALTERACOES` | Engenharia: alterações de projeto | consultar, incluir, alterar |
| `ENG_AMBIENTES` | Engenharia: ambientes, checklist e aptidão | consultar, alterar, reabrir |
| `ENG_AUDITORIA` | Engenharia: auditoria completa | consultar |
| `ENG_BRIEFING` | Engenharia: briefing versionado do contrato | consultar, alterar, aprovar |
| `ENG_CADASTROS` | Engenharia: projetistas, eletrodomésticos e checklist | consultar, incluir, alterar |
| `ENG_CONFIG` | Engenharia: configurações da agenda | consultar, alterar |
| `ENG_CONTRATOS` | Engenharia: contratos (cadastro comercial) | consultar, incluir, alterar, ver_todos |
| `ENG_CONVERSAS` | Engenharia: conversas por contrato (chat com menções) | consultar, incluir |
| `ENG_DESVIOS` | Engenharia: desvios de processo | consultar, incluir, alterar |
| `ENG_DOCUMENTOS` | Engenharia: documentação do contrato | consultar, incluir, excluir, validar |
| `ENG_EXCECOES` | Engenharia: aprovações gerenciais (exceções, liberações e lotes) | consultar, aprovar |
| `ENG_EXECUCAO` | Engenharia: execução técnica das visitas | consultar, executar |
| `ENG_INDICADORES` | Engenharia: indicadores | consultar |
| `ENG_PASSAGEM` | Engenharia: liberação de etapas e passagem de pasta | consultar, incluir, realizar |
| `ENG_SOLICITACOES` | Engenharia: solicitações de vistoria e medição | consultar, incluir, cancelar |
| `ENG_TECNICO` | Engenharia: desenvolvimento técnico, revisões, liberação e aceite | consultar, desenvolver, conferir, liberar, aceite |

## ESTOQUE

| Recurso | Descrição | Ações |
|---|---|---|
| `EST_AJUSTES` | Ajuste de inventário | consultar, incluir, alterar, aprovar |
| `EST_CONFERENCIAS` | Conferência física cega | consultar, incluir, contar, finalizar, aceitar |
| `EST_CONSIGNACAO` | Consignação recebida e enviada: remessa, retorno, faturamento, compra e saldos | consultar, incluir, movimentar, alterar |
| `EST_CONSULTAS` | Saldos e kardex | consultar |
| `EST_ENDERECOS` | Endereçamento (posições e zonas) | consultar, incluir, alterar, excluir, bloquear, movimentar |
| `EST_ENTRADAS` | Entrada de materiais (pré-recebimento e armazenagem) | consultar, incluir, alterar, conferir, armazenar, cancelar, estornar |
| `EST_EXPEDICAO` | Packing e expedição | consultar, incluir, alterar, fechar, expedir, cancelar |
| `EST_INVENTARIO` | Inventário com contagem e recontagem | consultar, incluir, alterar, contar, encerrar, cancelar |
| `EST_LOCAIS` | Locais de estoque | consultar, incluir, alterar, excluir |
| `EST_LOTES` | Lotes e rastreabilidade | consultar, incluir, alterar, bloquear |
| `EST_PAINEL` | Painel de estoque | consultar |
| `EST_PARAMETROS` | Parâmetros do estoque e controles do produto (lote, série, inspeção) | consultar, alterar |
| `EST_QUALIDADE` | Qualidade de recebimento e quarentena | consultar, incluir, alterar, inspecionar, decidir |
| `EST_REPOSICAO` | Reposição (mínimo/máximo e ponto de pedido) | consultar, incluir, alterar, calcular, requisitar |
| `EST_REQUISICOES` | Requisição de consumo interno | consultar, incluir, alterar, aprovar, atender, cancelar, estornar |
| `EST_RESERVAS` | Reservas de estoque | consultar, incluir, alterar, liberar |
| `EST_SEPARACAO` | Separação (picking) | consultar, incluir, alterar, separar, cancelar |
| `EST_SERIES` | Números de série | consultar, incluir, alterar, bloquear |
| `EST_TRANSFERENCIAS` | Transferência entre filiais com trânsito | consultar, incluir, alterar, autorizar, expedir, receber, cancelar |
| `EST_VALORIZACAO` | Valorização e reavaliação de custo | consultar, incluir, alterar, aprovar |
| `LOG_CONTAINERS` | Containers e cargas internacionais | consultar, incluir, alterar, excluir |
| `LOG_CUSTOS` | Fretes e custos logísticos | consultar, incluir, alterar, excluir, aprovar, cancelar |
| `LOG_ENTREGAS` | Comprovantes de entrega e ocorrências de transporte | consultar, incluir, alterar, excluir, encerrar |
| `LOG_FRETES` | Tabelas de frete e contratação de frete | consultar, incluir, alterar, excluir, aprovar, cancelar |
| `LOG_INDICADORES` | Painel e indicadores de entrega | consultar |
| `LOG_ROTAS` | Transportadoras (cadastro logístico) e rotas de expedição e transferência | consultar, incluir, alterar, excluir |
| `LOG_TRANSPORTES` | Ordens de transporte, roteirização, romaneio, rastreio e consolidação | consultar, incluir, alterar, excluir, aprovar, despachar, cancelar |
| `MOV_ESTOQUE` | Ajustes, transferências e inventário | consultar, incluir, alterar, excluir, aprovar, reabrir, concluir, faturar, encerrar, devolver, cancelar |

## EXPANSAO

| Recurso | Descrição | Ações |
|---|---|---|
| `EXP_BPM` | Redesenho de processos (BPM) | consultar, incluir, alterar, aprovar, executar |
| `EXP_INOVACAO` | Inovação e melhoria contínua | consultar, incluir, alterar, aprovar, executar |
| `EXP_MARKETING` | Marketing e eventos | consultar, incluir, alterar, aprovar, executar |
| `EXP_PLM` | Desenvolvimento de produtos e PLM | consultar, incluir, alterar, aprovar, executar |
| `EXP_PMO` | PMO e estratégia | consultar, incluir, alterar, aprovar, executar |
| `EXP_SHOWROOM` | Operação de showroom | consultar, incluir, alterar, aprovar, executar |
| `EXP_TI` | Mudança e liberação de TI | consultar, incluir, alterar, aprovar, executar |

## FINANCEIRO

| Recurso | Descrição | Ações |
|---|---|---|
| `BAN_CANAIS` | Canais com o banco: SFTP/VAN, API e Open Finance | consultar, incluir, alterar, excluir |
| `BAN_CONVENIOS` | Convênios bancários e favorecidos | consultar, incluir, alterar, excluir, aprovar |
| `BAN_OPEN_FINANCE` | Conexão bancária por Open Finance (agregador): consentimento, contas, extrato e Pix | consultar, alterar, conectar, pagar |
| `BAN_PAGAMENTOS` | Fábrica de pagamentos, remessas e retornos bancários | consultar, incluir, aprovar, transmitir, importar, cancelar, conciliar |
| `COB_BOLETOS` | Boletos, remessas e retornos de cobrança | consultar, incluir, cancelar, transmitir, importar |
| `COB_CARTOES` | Cartões e adquirentes | consultar, incluir, alterar, cancelar, baixar |
| `COB_CONVENIOS` | Convênios de cobrança | consultar, incluir, alterar, excluir |
| `COB_PIX` | Cobrança Pix | consultar, incluir, cancelar, baixar |
| `FIN_APROVACOES` | Aprovação de estornos, acordos e baixas em lote | consultar, aprovar |
| `FIN_COBRANCA` | Cobrança e inadimplência | consultar, incluir |
| `FIN_CONTAS` | Contas/caixas | consultar, incluir, alterar, excluir, fechar |
| `FIN_EMPRESTIMOS` | Empréstimos e financiamentos | consultar, incluir, cancelar |
| `FIN_EXTRATO` | Extrato de caixa | consultar, incluir, estornar, conciliar, transferir |
| `FIN_FLUXO` | Fluxo de caixa | consultar |
| `FIN_PARAMETROS` | Parâmetros e tipos de documento | consultar, incluir, alterar, excluir |
| `FIN_PRESTACAO` | Prestação de contas de adiantamentos | consultar, incluir, aprovar |
| `FIN_PROGRAMACAO` | Programação de pagamentos | consultar, incluir, cancelar, executar |
| `FIN_RECORRENTES` | Pagamentos recorrentes | consultar, incluir, alterar, gerar |
| `FIN_TITULOS` | Contas a pagar e a receber | consultar, incluir, alterar, cancelar, baixar, estornar, importar, acordo, aprovar |
| `TES_APLICACOES` | Aplicações financeiras | consultar, incluir, alterar, excluir |
| `TES_CAMBIO` | Contratos de câmbio e variação cambial | consultar, incluir, alterar, excluir |
| `TES_FECHAMENTO` | Fechamento financeiro diário e do período | consultar, incluir, alterar, excluir, reabrir |
| `TES_GARANTIAS` | Garantias prestadas e recebidas | consultar, incluir, alterar, excluir |
| `TES_INDICES` | Índices econômicos, empréstimo pós-fixado e reajuste de recorrentes | consultar, incluir, alterar, excluir |
| `TES_INTERCOMPANY` | Pagamentos entre coligadas e cash pooling | consultar, incluir, alterar, excluir |
| `TES_POSICAO` | Tesouraria intradia e fluxo projetado | consultar |
| `TES_RECEBIVEIS` | Cessão e antecipação de recebíveis | consultar, incluir, alterar, excluir |
| `TES_REGUA` | Régua de cobrança | consultar, incluir, alterar, excluir |

## FISCAL

| Recurso | Descrição | Ações |
|---|---|---|
| `FIS_APURACAO` | Apuração de impostos | consultar, incluir, excluir, fechar, reabrir |
| `FIS_CERTIFICADOS` | Certificados digitais | consultar, incluir, excluir |
| `FIS_COMPLEMENTAR` | NF-e complementar | consultar, incluir, alterar, excluir |
| `FIS_CONCILIACAO` | Créditos, benefícios, conciliações e malha fiscal | consultar |
| `FIS_CTE` | CT-e (conhecimento de transporte) | consultar, incluir, alterar, excluir |
| `FIS_DEVOLUCOES` | Devoluções fiscais | consultar, incluir, alterar, excluir |
| `FIS_ENTRADAS_XML` | Fila de XML de entrada e regras por fornecedor | consultar, incluir, alterar, excluir, escriturar |
| `FIS_LIVROS` | Livros fiscais | consultar |
| `FIS_MDFE` | MDF-e (manifesto de documentos) | consultar, incluir, alterar, excluir |
| `FIS_NFCE` | NFC-e (PDV, contingência e DANFE NFC-e) | consultar, incluir, alterar, excluir |
| `FIS_NFE` | NF-e (transmissão, cancelamento, inutilização) | consultar, transmitir, cancelar, inutilizar |
| `FIS_NFSE` | NFS-e padrão nacional | consultar, incluir, alterar, excluir |
| `FIS_OBRIGACOES` | Calendário de obrigações acessórias | consultar, incluir, alterar, excluir |
| `FIS_RECEBIDOS` | Documentos recebidos (DF-e) e manifestação do destinatário | consultar, incluir |
| `FIS_REFORMA` | Reforma tributária: CBS, IBS e Imposto Seletivo | consultar, incluir, alterar, excluir |
| `FIS_REGRAS` | Regras de tributação e alíquotas | consultar, incluir, alterar, excluir |
| `FIS_REMESSAS` | Controle de remessas e retornos | consultar, incluir, alterar, excluir |
| `FIS_RETENCOES` | Retenções na fonte (IRRF, PCC, INSS, ISS) | consultar, incluir, alterar, excluir, estornar |
| `FIS_SPED` | SPED (EFD ICMS/IPI, EFD-Contribuições) e EFD-Reinf | consultar, incluir |

## GLOBAIS

| Recurso | Descrição | Ações |
|---|---|---|
| `ADM_BACKUP` | Plano de backup e restauração | consultar, incluir, alterar, excluir, executar, restaurar |
| `ADM_CONFIG` | Configurações globais e parâmetros por empresa/filial | consultar, incluir, alterar, restaurar |
| `ADM_EXTENSOES` | Extensões e licenças | consultar, incluir, alterar, excluir, ativar |
| `ADM_FLAGS` | Feature flags | consultar, incluir, alterar, excluir, ativar |
| `ADM_HOMOLOGACAO` | Homologação e dados fictícios | consultar, incluir, alterar, excluir, executar, concluir |
| `ADM_INTEGRACAO` | Parâmetros técnicos de integração | consultar, incluir, alterar, excluir, testar, ativar |
| `ADM_ITSM` | Incidentes de TI, problemas, mudanças e itens de configuração | consultar, incluir, alterar, excluir, aprovar, resolver, encerrar, implantar, cancelar |
| `ADM_LOGS` | Gerenciamento e consulta de logs | consultar, alterar, exportar |
| `ADM_MANUTENCAO` | Modo de manutenção | consultar, alterar |
| `ADM_MONITOR` | Saúde dos serviços, banco de dados e storage | consultar, alterar, executar |
| `ADM_OPERACAO` | Filas, tarefas agendadas e histórico de execução | consultar, alterar, executar, reprocessar |
| `ADM_VERSOES` | Gerenciamento de versões (releases) | consultar, incluir, alterar, excluir, aprovar, implantar, reverter, cancelar |
| `ATLAS` | Atlas do ERP (catálogo funcional de telas, campos e regras) | consultar, alterar, exportar |
| `BI_AGENDADOS` | BI — relatórios agendados | consultar, incluir, alterar, excluir, executar |
| `BI_AGING` | BI — relatório de aging | consultar |
| `BI_ALERTAS` | BI — alertas gerenciais | consultar, incluir, alterar, excluir, executar, reconhecer |
| `BI_ANOMALIAS` | BI — detecção de anomalias | consultar, incluir, alterar, excluir, executar, decidir |
| `BI_AUDITORIA` | BI — auditoria de dados | consultar, executar, alterar |
| `BI_DASHBOARDS` | BI — dashboards configuráveis | consultar, incluir, alterar, excluir |
| `BI_FLUXO` | BI — projeção de fluxo de caixa | consultar |
| `BI_INDICADORES` | BI — indicadores com metas e desvios | consultar, incluir, alterar, excluir |
| `BI_MARGEM` | BI — margem e rentabilidade | consultar |
| `BI_PAINEL` | BI — painel executivo e rastreio até o documento | consultar |
| `BI_PREVISOES` | BI — previsão estatística | consultar, incluir, alterar, excluir, executar |
| `BI_RELATORIOS` | BI — construtor de relatórios gerenciais | consultar, incluir, alterar, excluir, executar, exportar |
| `CFG_COLIGADAS` | Coligadas | consultar, incluir, alterar, excluir |
| `CFG_FILIAIS` | Filiais | consultar, incluir, alterar, excluir |
| `CFG_TIPOS_MOV` | Tipos de movimento | consultar, incluir, alterar, excluir |
| `CHAT_INTERNO` | Chat interno com menções por @email | consultar, incluir |
| `CONSULTAS_SEGURANCA` | Consultas SQL sobre as visões seguras de usuários, acessos e perfis | consultar |
| `CONSULTAS_SQL` | Consultas SQL | consultar, incluir, alterar, excluir, executar |
| `CORP_CALENDARIO` | Calendário corporativo e feriados | consultar, incluir, alterar, excluir |
| `CORP_GRUPOS` | Grupo econômico e consolidação do grupo | consultar, incluir, alterar, excluir |
| `CORP_MOEDAS` | Moedas e câmbio | consultar, incluir, alterar, excluir |
| `CORP_MUDANCA_ORG` | Mudança organizacional e societária (versões do organograma) | consultar, incluir, aprovar, revalidar |
| `CORP_ORGANOGRAMA` | Organograma e hierarquia de chefias | consultar, incluir, alterar, excluir |
| `CORP_POLITICAS` | Políticas corporativas | consultar, incluir, alterar, excluir, aprovar |
| `CORP_SEQUENCIAS` | Central de sequências e reservas de numeração | consultar, incluir, alterar, excluir |
| `CORP_UNIDADES` | Unidades de negócio e centros de resultado | consultar, incluir, alterar, excluir |
| `CUBOS` | Cubos (análise) | consultar, incluir, alterar, excluir, executar |
| `DOC_ASSINATURAS` | Assinaturas eletrônicas | consultar, incluir, alterar, enviar, assinar, cancelar |
| `DOC_AUDITORIA` | Pesquisa e auditoria documental | consultar |
| `DOC_DOCUMENTOS` | Biblioteca documental, versões e retenção | consultar, incluir, alterar, baixar, aprovar, gerenciar |
| `DOC_FISCAL` | Repositório fiscal eletrônico | consultar, baixar |
| `DOC_GERACAO` | Geração automática de documentos | consultar, gerar |
| `DOC_MODELOS` | Modelos e templates de documentos | consultar, incluir, alterar, excluir, aprovar |
| `DOC_TEMPORALIDADE` | Tabela de temporalidade, guarda e descarte | consultar, incluir, alterar, excluir, aprovar |
| `IMP_CARGAS` | Central de importações e migrações | consultar, incluir, validar, executar, reverter, aprovar |
| `IMP_CONECTORES` | Conectores de importação (banco legado e API) e agendamentos | consultar, incluir, alterar, excluir, executar |
| `INTEGRACOES` | Integrações (fórmula visual) e chaves de API | consultar, incluir, alterar, excluir, executar |
| `INT_MONITOR` | Monitor de integrações, fila de eventos e reprocessamento | consultar, reprocessar |
| `INT_SISTEMAS` | Sistemas externos, credenciais de API e webhooks | consultar, incluir, alterar, excluir |
| `LGPD_AUDITORIAS` | Auditoria de compliance | consultar, incluir, alterar, executar, concluir |
| `LGPD_BASES` | Bases legais e finalidades | consultar, incluir, alterar, validar |
| `LGPD_CONSENTIMENTOS` | Consentimentos de titulares | consultar, incluir, alterar, conceder, revogar |
| `LGPD_INCIDENTES` | Incidentes de privacidade | consultar, incluir, alterar, conter, encerrar |
| `LGPD_OPERADORES` | Operadores e suboperadores | consultar, incluir, alterar, ativar |
| `LGPD_RETENCAO` | Retenção e anonimização | consultar, incluir, alterar, ativar, executar |
| `LGPD_RIPD` | Relatórios de impacto à proteção de dados (RIPD) | consultar, incluir, alterar, parecer, aprovar |
| `LGPD_SOLICITACOES` | Solicitações de titulares | consultar, incluir, alterar, triar, atender |
| `LGPD_TERCEIROS` | Due diligence de terceiros (anticorrupção) | consultar, incluir, alterar, aprovar |
| `LGPD_TRATAMENTOS` | Inventário de tratamentos de dados | consultar, incluir, alterar, ativar |
| `PAINEL` | Painel inicial | consultar |
| `PLT_LINHA_TEMPO` | Linha do tempo dos documentos | consultar |
| `PLT_PARAMETROS` | Central de parâmetros | consultar, alterar |
| `PLT_REGRAS` | Motor de regras de negócio | consultar, incluir, alterar, excluir |
| `PLT_TABELAS` | Tabelas de referência | consultar, incluir, alterar, excluir |
| `POR_SERVICOS` | Portal do solicitante: catálogo de serviços internos (fila de atendimento e administração) | consultar, atender, administrar |
| `POR_SOLICITACOES` | Portal do solicitante (compras, despesas, reembolsos) | consultar, incluir, alterar, excluir, enviar, cancelar, receber |
| `PTL_CONTAS` | Contas externas dos portais (clientes e fornecedores), autocadastro e alterações | consultar, incluir, alterar, excluir, bloquear, redefinir, aprovar |
| `RELATORIOS` | Exportação de relatórios (PDF/Excel) | consultar, exportar |
| `SEG_AUDITORIA` | Auditoria e log de alterações | consultar |
| `SEG_CONCESSOES` | Acessos temporários e histórico de concessões | consultar, incluir, revogar |
| `SEG_CREDENCIAIS` | Credenciais técnicas (SCIM, OIDC, cofre) e rotação | consultar, incluir, alterar, excluir, rotacionar, revogar |
| `SEG_DESLIGAMENTOS` | Desligamento e revogação de acessos | consultar, incluir, alterar, conferir, executar, cancelar |
| `SEG_DISPOSITIVOS` | Dispositivos e histórico de sessões | consultar, alterar, excluir |
| `SEG_ESCOPOS` | Escopo por registro: quais registros cada usuário ou perfil enxerga | consultar, incluir, alterar, excluir |
| `SEG_INCIDENTES` | Incidentes de segurança | consultar, incluir, alterar, excluir, investigar, conter, erradicar, encerrar, cancelar |
| `SEG_LOGS` | Logs imutáveis (livro encadeado) | consultar, incluir, selar, verificar |
| `SEG_PERFIS` | Perfis de acesso | consultar, incluir, alterar, excluir |
| `SEG_POLITICA` | Política de senhas | consultar, alterar |
| `SEG_RETENCAO` | Retenção da auditoria: arquivamento comprimido com hash e exclusão em lotes | consultar, executar |
| `SEG_REVISOES` | Revisão periódica de acessos (recertificação) | consultar, incluir, alterar, excluir, iniciar, revisar, concluir, cancelar |
| `SEG_SESSOES` | Usuários conectados | consultar, excluir |
| `SEG_SOD` | Matriz de segregação de funções e exceções | consultar, incluir, alterar, excluir, ativar, aprovar |
| `SEG_SOLICITACOES` | Solicitação e aprovação de acessos | consultar, incluir, alterar, enviar, aprovar, cancelar |
| `SEG_SSO` | Login SSO (OIDC) e provisionamento | consultar, incluir, alterar, excluir, ativar |
| `SEG_USUARIOS` | Usuários e acessos | consultar, incluir, alterar, excluir |
| `WKF_DELEGACOES` | Delegação de aprovação | consultar, incluir, alterar, excluir, aprovar |
| `WKF_PROCESSOS` | Processos e alçadas de aprovação (workflow) | consultar, incluir, alterar, excluir |
| `WKF_TAREFAS` | Central de tarefas e aprovação de documentos | consultar, aprovar, escalonar |

## INTELIGENCIA

| Recurso | Descrição | Ações |
|---|---|---|
| `INT_COMPROMISSOS` | Compromissos, dependências e simulações | consultar, incluir, alterar |
| `INT_CONFIGURADOR` | Configurador técnico multimarcas | consultar, incluir, regras, custo |
| `INT_MINERACAO` | Mineração de processos | consultar |
| `INT_PASSAPORTE` | Passaporte digital do produto | consultar, incluir |
| `INT_PROMESSAS` | Promessa de entrega ATP/CTP | consultar, incluir, aprovar |
| `INT_RISCOS` | Radar de riscos | consultar, incluir, alterar |

## JURIDICO

| Recurso | Descrição | Ações |
|---|---|---|
| `CTR_ADITIVOS` | Aditivos e reajustes por índice | consultar, incluir, alterar, excluir, aprovar |
| `CTR_CLAUSULAS` | Biblioteca de cláusulas e obrigações contratuais | consultar, incluir, alterar, excluir |
| `CTR_CONTRATOS` | Contratos: minuta, aprovação, assinatura e faturamento recorrente | consultar, incluir, alterar, excluir, aprovar, assinar, faturar, cancelar, encerrar |
| `CTR_GARANTIAS` | Garantias e seguros contratuais | consultar, incluir, alterar, excluir, executar |
| `CTR_MEDICOES` | Medições contratuais | consultar, incluir, alterar, excluir, aprovar, faturar |
| `CTR_RENOVACOES` | Renovações, vencimentos e alertas | consultar, incluir, alterar, excluir |
| `CTR_RESCISOES` | Rescisão contratual e multa | consultar, incluir, alterar, excluir, aprovar, efetivar |
| `JUR_PROCESSOS` | Processos judiciais, prazos, audiências e provisão | consultar, incluir, alterar, excluir, provisionar, encerrar |
| `JUR_PROCURACOES` | Procurações | consultar, incluir, alterar, excluir, revogar |

## MANUTENCAO

| Recurso | Descrição | Ações |
|---|---|---|
| `MAN_CONTRATOS` | Contratos de manutenção | consultar, incluir, alterar, ativar, encerrar, cancelar, medir |
| `MAN_EQUIPAMENTOS` | Cadastro de equipamentos | consultar, incluir, alterar, inativar |
| `MAN_EXECUCAO` | Execução da OS (apontamento e consumo de peças) | consultar, executar, estornar |
| `MAN_INDICADORES` | Indicadores da manutenção | consultar |
| `MAN_INSPECOES` | Inspeção de facilities | consultar, incluir, alterar, concluir, cancelar |
| `MAN_ORDENS` | Ordem de manutenção | consultar, incluir, alterar, liberar, concluir, cancelar |
| `MAN_PARADAS` | Paradas de equipamento | consultar, incluir, alterar, encerrar, cancelar |
| `MAN_PARAMETROS` | Parâmetros da manutenção (custo da hora e contas) | consultar, alterar |
| `MAN_PECAS` | Peças e ferramentas da manutenção | consultar, incluir, alterar, requisitar |
| `MAN_PLANOS` | Planos preventivos e calendário | consultar, incluir, alterar, ativar, suspender, encerrar, gerar |
| `MAN_SOLICITACOES` | Solicitação de manutenção | consultar, incluir, alterar, aprovar, rejeitar, cancelar |

## PATRIMONIO

| Recurso | Descrição | Ações |
|---|---|---|
| `PAT_AJUSTES` | Ajustes, reavaliações e benfeitorias | consultar, incluir, alterar, enviar, aprovar, rejeitar, cancelar |
| `PAT_AQUISICOES` | Aquisição e incorporação (nota, avulsa e obra) | consultar, incluir, alterar, enviar, aprovar, rejeitar, cancelar, estornar |
| `PAT_BAIXAS` | Baixa e alienação de ativo | consultar, incluir, alterar, enviar, aprovar, rejeitar, cancelar, estornar |
| `PAT_BENS` | Bens patrimoniais | consultar, incluir, alterar, baixar, estornar |
| `PAT_DEPRECIACAO` | Cálculo de depreciação | consultar, calcular, estornar |
| `PAT_GRUPOS` | Grupos patrimoniais | consultar, incluir, alterar, excluir |
| `PAT_IMPORTACAO` | Importação de bens com saldo de abertura | consultar, executar |
| `PAT_INVENTARIO` | Inventário patrimonial | consultar, incluir, alterar, contar, concluir, cancelar |
| `PAT_MANUTENCAO` | Manutenção do patrimônio | consultar, incluir, alterar, executar, cancelar |
| `PAT_PAINEL` | Painel patrimonial | consultar |
| `PAT_PARAMETROS` | Parâmetros do patrimônio (contas e segregação) | consultar, alterar |
| `PAT_PLANOS` | Plano de depreciação, amortização e exaustão | consultar, incluir, alterar, encerrar, apontar |
| `PAT_RELATORIOS` | Relatórios patrimoniais | consultar |
| `PAT_SEGUROS` | Seguros patrimoniais | consultar, incluir, alterar, ativar, renovar, cancelar |
| `PAT_TRANSFERENCIAS` | Transferência patrimonial com aceite | consultar, incluir, alterar, enviar, aceitar, recusar, cancelar |

## PRODUCAO

| Recurso | Descrição | Ações |
|---|---|---|
| `PRD_APONTAMENTOS` | Apontamento de produção | consultar, incluir, alterar, estornar |
| `PRD_CENTROS` | Centros de trabalho | consultar, incluir, alterar |
| `PRD_CUSTEIO` | Custeio industrial, custo padrão e custos adicionais | consultar, incluir, alterar, aprovar, estornar |
| `PRD_ENCERRAMENTO` | Encerramento da ordem de produção | consultar, encerrar, reabrir |
| `PRD_ENTRADAS` | Entrada do produto acabado | consultar, incluir, estornar |
| `PRD_FICHAS` | Ficha técnica (BOM) | consultar, incluir, alterar, excluir, ativar |
| `PRD_INSPECOES` | Inspeção em processo | consultar, incluir, alterar, registrar, cancelar |
| `PRD_MPS` | Plano mestre de produção (MPS) | consultar, incluir, alterar, firmar, encerrar, cancelar |
| `PRD_MRP` | Planejamento de materiais (MRP) e parâmetros de planejamento | consultar, alterar, calcular, converter, cancelar |
| `PRD_ORDENS` | Ordem de produção | consultar, incluir, alterar, firmar, liberar, concluir, cancelar |
| `PRD_PAINEL` | Painel da produção | consultar |
| `PRD_PARADAS` | Paradas e perdas | consultar, incluir, alterar, encerrar, tratar, cancelar |
| `PRD_PARAMETROS` | Parâmetros da produção (contas e tolerâncias) | consultar, alterar |
| `PRD_REQUISICOES` | Requisição de materiais da produção | consultar, incluir, alterar, atender, cancelar, estornar |
| `PRD_RETRABALHO` | Reprocessamento e retrabalho | consultar, incluir, alterar, aprovar, executar, cancelar |
| `PRD_ROTEIROS` | Roteiro de fabricação | consultar, incluir, alterar, excluir, ativar |

## PROJETOS

| Recurso | Descrição | Ações |
|---|---|---|
| `PRJ_ACEITE_TECNICO` | Aceite técnico do entregável (por versão do arquivo, antes do cliente) | consultar, aprovar |
| `PRJ_ALOCACOES` | Alocação de recursos | consultar, incluir, alterar, confirmar, encerrar, cancelar |
| `PRJ_APONTAMENTOS` | Apontamento de horas | consultar, incluir, alterar, enviar, aprovar, reprovar, estornar |
| `PRJ_CONSUMOS` | Consumo de material da obra | consultar, incluir, alterar, baixar, estornar, cancelar |
| `PRJ_CRONOGRAMA` | Cronograma e marcos | consultar, incluir, alterar, atingir, cancelar |
| `PRJ_DESPESAS` | Despesas do projeto | consultar, incluir, alterar, aprovar, lancar, cancelar |
| `PRJ_EAP` | Estrutura analítica (EAP) | consultar, incluir, alterar, excluir, executar, cancelar |
| `PRJ_ENCERRAMENTO` | Encerramento do projeto | consultar, incluir, alterar, submeter, aprovar, reprovar |
| `PRJ_ENTREGAS` | Entrega e aceite | consultar, incluir, alterar, registrar, aceitar, recusar, cancelar |
| `PRJ_IMPORTACAO` | Importação de projetos e EAP | consultar, executar |
| `PRJ_MEDICOES` | Medição de obra e contrato | consultar, incluir, alterar, enviar, aprovar, reprovar, faturar, cancelar |
| `PRJ_MUDANCAS` | Mudança de escopo | consultar, incluir, alterar, submeter, aprovar, reprovar, cancelar |
| `PRJ_PARAMETROS` | Parâmetros de projetos | consultar, alterar |
| `PRJ_PORTFOLIO` | Portfólio de projetos | consultar |
| `PRJ_PROJETOS` | Cadastro do projeto | consultar, incluir, alterar, excluir, iniciar, suspender, cancelar |
| `PRJ_REQUISICOES` | Requisição de compra do projeto | consultar, incluir |
| `PRJ_REQUISITOS_COMPETENCIA` | Requisitos de competência do projeto (só elegibilidade) | consultar, incluir, cancelar |
| `PRJ_RISCOS` | Riscos e impedimentos | consultar, incluir, alterar, tratar, encerrar |

## QUALIDADE

| Recurso | Descrição | Ações |
|---|---|---|
| `QUA_AUDITORIAS` | Auditorias internas | consultar, incluir, alterar, executar, concluir, encerrar, cancelar |
| `QUA_CALIBRACAO` | Instrumentos, certificações e calibrações | consultar, incluir, alterar, efetivar, bloquear |
| `QUA_CAPA` | Ação corretiva e preventiva (CAPA) | consultar, incluir, alterar, executar, verificar, cancelar |
| `QUA_HOMOLOGACAO` | Homologação de fornecedores (qualidade) | consultar, incluir, alterar, avaliar, suspender |
| `QUA_INDICADORES` | Indicadores da qualidade e planos de melhoria | consultar, incluir, alterar, apurar |
| `QUA_INSPECOES` | Inspeção em estoque, em processo e final | consultar, incluir, alterar, inspecionar, concluir, cancelar |
| `QUA_NC` | Não conformidades | consultar, incluir, alterar, analisar, encerrar, cancelar |
| `QUA_PAINEL` | Painel da qualidade | consultar |
| `QUA_PLANOS` | Plano de controle da qualidade | consultar, incluir, alterar, aprovar, revisar |
| `QUA_QUARENTENA` | Quarentena e liberação de lotes | consultar, incluir, alterar, decidir, cancelar |
| `QUA_RECLAMACOES` | Reclamações de cliente e garantia | consultar, incluir, alterar, analisar, responder, encerrar, cancelar |

## RH

| Recurso | Descrição | Ações |
|---|---|---|
| `RH_ADMISSOES` | Admissões | consultar, incluir, alterar, excluir, efetivar, cancelar |
| `RH_AFASTAMENTOS` | Afastamentos e licenças | consultar, incluir, alterar, excluir, encerrar, cancelar |
| `RH_APURACAO` | Tratamento de ponto e banco de horas | consultar, calcular, aprovar, integrar, reabrir |
| `RH_ATENDIMENTO` | Atendimento do portal e comunicados | consultar, incluir, atender |
| `RH_AUDITORIA` | Auditoria trabalhista | consultar |
| `RH_BENEFICIOS` | Benefícios | consultar, incluir, alterar, excluir, encerrar |
| `RH_CADASTROS` | Cargos, departamentos, eventos e feriados | consultar, incluir, alterar, excluir |
| `RH_CAPACIDADE` | Planejamento de capacidade e competências | consultar, incluir, alterar, validar, publicar |
| `RH_CARREIRA` | Carreira: trilhas, interesse e avaliação de mobilidade | consultar, incluir, alterar, avaliar |
| `RH_CICLO_DESEMPENHO` | Ciclo de desempenho: critérios, autoavaliação, avaliação e devolutiva | consultar, incluir, alterar, ver_todos |
| `RH_COMPETENCIAS` | Competências: escalas versionadas, catálogo e perfil do cargo | consultar, incluir, alterar, publicar |
| `RH_DESEMPENHO` | Avaliação de desempenho | consultar, incluir, alterar, excluir, concluir, cancelar |
| `RH_ESCALAS` | Escalas e jornadas | consultar, incluir, alterar, excluir |
| `RH_ESOCIAL` | Eventos do eSocial | consultar, transmitir, retificar |
| `RH_FERIAS` | Férias | consultar, incluir, cancelar |
| `RH_FOLHA` | Cálculo da folha | consultar, calcular, fechar, reabrir |
| `RH_FUNCIONARIOS` | Funcionários | consultar, incluir, alterar, excluir |
| `RH_IDENTIDADES` | Identidades e desligamento de funcionários | consultar, incluir, revogar |
| `RH_INTEGRACAO` | Integração da folha com o contas a pagar | consultar, alterar |
| `RH_LANCAMENTOS` | Lançamentos variáveis | consultar, incluir, excluir |
| `RH_MOVIMENTACOES` | Movimentações e histórico funcional | consultar, incluir, alterar, aprovar, executar, cancelar |
| `RH_ONBOARDING` | Onboarding: modelos, itens críticos e conclusão | consultar, incluir, alterar, concluir, cancelar |
| `RH_PAINEL` | Painel de RH | consultar |
| `RH_PDI` | PDI: plano de desenvolvimento, pacto, avaliação de competência | consultar, incluir, alterar, pactuar, avaliar, cancelar, ver_todos |
| `RH_PESSOAS360` | Pessoas 360: visão consolidada, vínculos e papéis com vigência | consultar, alterar |
| `RH_PONTO` | Ponto eletrônico: marcações e ajustes | consultar, incluir, aprovar |
| `RH_PORTAL` | Portal do colaborador (autoatendimento) | consultar, incluir |
| `RH_PROFICIENCIAS` | Proficiência comprovada (nível inicial, certificação e revogação) | consultar, incluir, revogar |
| `RH_RECRUTAMENTO` | Recrutamento e seleção | consultar, incluir, alterar, excluir, avancar, reprovar, contratar |
| `RH_REMUNERACAO` | Cargos, faixas salariais, sindicatos e organograma | consultar, incluir, alterar, excluir |
| `RH_RESCISOES` | Rescisões | consultar, incluir, excluir |
| `RH_SST` | SST e medicina do trabalho | consultar, incluir, alterar, excluir |
| `RH_SST_MEDICO` | SST: dados médicos (CID, diagnóstico e atendimento da CAT) | consultar |
| `RH_TABELAS` | Tabelas legais (INSS/IRRF) | consultar, alterar |
| `RH_TREINAMENTOS` | Treinamentos | consultar, incluir, alterar, excluir, concluir, cancelar |
| `RH_UNIVERSIDADE` | Universidade corporativa: cursos, trilhas, matrículas e certificados | consultar, incluir, alterar, publicar, matricular, avaliar |
| `RH_VAGAS` | Quadro de lotação e requisições de vaga | consultar, incluir, alterar, excluir, enviar, aprovar, cancelar |

