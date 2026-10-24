# Matriz de permissões

127 recursos. Cada perfil recebe, por recurso, as ações abaixo. O administrador tem todas.

## CADASTROS

| Recurso | Descrição | Ações |
|---|---|---|
| `CAD_AUXILIARES` | Cadastros auxiliares (grupos, regiões, condições, naturezas, vendedores) | consultar, incluir, alterar, excluir |
| `CAD_CREDITO` | Crédito de clientes: perfil, limites e bloqueios | consultar, incluir, alterar, excluir |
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
| `MOV_VENDA` | Pedidos e notas de venda | consultar, incluir, alterar, excluir, aprovar, reabrir, concluir, faturar, encerrar, devolver, cancelar |

## COMPRAS

| Recurso | Descrição | Ações |
|---|---|---|
| `CMP_ALCADAS` | Alçadas de aprovação de compras | consultar, incluir, alterar, excluir |
| `CMP_COTACOES` | Requisições, cotações e ordens de compra | consultar, incluir, alterar, excluir, aprovar, reabrir, cancelar, concluir, emitir |
| `CMP_IMPORTAR_XML` | Importação de XML de NF-e | consultar, importar |
| `MOV_COMPRA` | Pedidos e notas de compra | consultar, incluir, alterar, excluir, aprovar, reabrir, concluir, faturar, encerrar, devolver, cancelar |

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

## ESTOQUE

| Recurso | Descrição | Ações |
|---|---|---|
| `EST_CONSULTAS` | Saldos e kardex | consultar |
| `EST_LOCAIS` | Locais de estoque | consultar, incluir, alterar, excluir |
| `MOV_ESTOQUE` | Ajustes, transferências e inventário | consultar, incluir, alterar, excluir, aprovar, reabrir, concluir, faturar, encerrar, devolver, cancelar |

## FINANCEIRO

| Recurso | Descrição | Ações |
|---|---|---|
| `BAN_CANAIS` | Canais com o banco: SFTP/VAN, API e Open Finance | consultar, incluir, alterar, excluir |
| `BAN_CONVENIOS` | Convênios bancários e favorecidos | consultar, incluir, alterar, excluir, aprovar |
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
| `ATLAS` | Atlas do ERP (catálogo funcional de telas, campos e regras) | consultar, alterar, exportar |
| `CFG_COLIGADAS` | Coligadas | consultar, incluir, alterar, excluir |
| `CFG_FILIAIS` | Filiais | consultar, incluir, alterar, excluir |
| `CFG_TIPOS_MOV` | Tipos de movimento | consultar, incluir, alterar, excluir |
| `CONSULTAS_SQL` | Consultas SQL | consultar, incluir, alterar, excluir, executar |
| `CORP_CALENDARIO` | Calendário corporativo e feriados | consultar, incluir, alterar, excluir |
| `CORP_GRUPOS` | Grupo econômico e consolidação do grupo | consultar, incluir, alterar, excluir |
| `CORP_MOEDAS` | Moedas e câmbio | consultar, incluir, alterar, excluir |
| `CORP_ORGANOGRAMA` | Organograma e hierarquia de chefias | consultar, incluir, alterar, excluir |
| `CORP_POLITICAS` | Políticas corporativas | consultar, incluir, alterar, excluir, aprovar |
| `CORP_SEQUENCIAS` | Central de sequências e reservas de numeração | consultar, incluir, alterar, excluir |
| `CORP_UNIDADES` | Unidades de negócio e centros de resultado | consultar, incluir, alterar, excluir |
| `CUBOS` | Cubos (análise) | consultar, incluir, alterar, excluir, executar |
| `DOC_DOCUMENTOS` | Biblioteca documental, versões e retenção | consultar, incluir, alterar, baixar, aprovar, gerenciar |
| `IMP_CARGAS` | Central de importações e migrações | consultar, incluir, validar, executar, reverter, aprovar |
| `IMP_CONECTORES` | Conectores de importação (banco legado e API) e agendamentos | consultar, incluir, alterar, excluir, executar |
| `INTEGRACOES` | Integrações (fórmula visual) e chaves de API | consultar, incluir, alterar, excluir, executar |
| `INT_MONITOR` | Monitor de integrações, fila de eventos e reprocessamento | consultar, reprocessar |
| `INT_SISTEMAS` | Sistemas externos, credenciais de API e webhooks | consultar, incluir, alterar, excluir |
| `LGPD_CONSENTIMENTOS` | Consentimentos de titulares | consultar, incluir, alterar, conceder, revogar |
| `LGPD_INCIDENTES` | Incidentes de privacidade | consultar, incluir, alterar, conter, encerrar |
| `LGPD_SOLICITACOES` | Solicitações de titulares | consultar, incluir, alterar, triar, atender |
| `LGPD_TRATAMENTOS` | Inventário de tratamentos de dados | consultar, incluir, alterar, ativar |
| `PAINEL` | Painel inicial | consultar |
| `PLT_LINHA_TEMPO` | Linha do tempo dos documentos | consultar |
| `PLT_PARAMETROS` | Central de parâmetros | consultar, alterar |
| `PLT_REGRAS` | Motor de regras de negócio | consultar, incluir, alterar, excluir |
| `PLT_TABELAS` | Tabelas de referência | consultar, incluir, alterar, excluir |
| `POR_SOLICITACOES` | Portal do solicitante (compras, despesas, reembolsos) | consultar, incluir, alterar, excluir, enviar, cancelar, receber |
| `RELATORIOS` | Exportação de relatórios (PDF/Excel) | consultar, exportar |
| `SEG_AUDITORIA` | Auditoria e log de alterações | consultar |
| `SEG_PERFIS` | Perfis de acesso | consultar, incluir, alterar, excluir |
| `SEG_POLITICA` | Política de senhas | consultar, alterar |
| `SEG_SESSOES` | Usuários conectados | consultar, excluir |
| `SEG_USUARIOS` | Usuários e acessos | consultar, incluir, alterar, excluir |
| `WKF_DELEGACOES` | Delegação de aprovação | consultar, incluir, alterar, excluir |
| `WKF_PROCESSOS` | Processos e alçadas de aprovação (workflow) | consultar, incluir, alterar, excluir |
| `WKF_TAREFAS` | Central de tarefas e aprovação de documentos | consultar, aprovar, escalonar |

## PATRIMONIO

| Recurso | Descrição | Ações |
|---|---|---|
| `PAT_BENS` | Bens patrimoniais | consultar, incluir, alterar, baixar, estornar |
| `PAT_DEPRECIACAO` | Cálculo de depreciação | consultar, calcular, estornar |
| `PAT_GRUPOS` | Grupos patrimoniais | consultar, incluir, alterar, excluir |

## RH

| Recurso | Descrição | Ações |
|---|---|---|
| `RH_CADASTROS` | Cargos, departamentos, eventos e feriados | consultar, incluir, alterar, excluir |
| `RH_FERIAS` | Férias | consultar, incluir, cancelar |
| `RH_FOLHA` | Cálculo da folha | consultar, calcular, fechar, reabrir |
| `RH_FUNCIONARIOS` | Funcionários | consultar, incluir, alterar, excluir |
| `RH_IDENTIDADES` | Identidades e desligamento de funcionários | consultar, incluir, revogar |
| `RH_LANCAMENTOS` | Lançamentos variáveis | consultar, incluir, excluir |
| `RH_MOVIMENTACOES` | Movimentações e histórico funcional | consultar, incluir, alterar, aprovar, executar, cancelar |
| `RH_RESCISOES` | Rescisões | consultar, incluir, excluir |
| `RH_TABELAS` | Tabelas legais (INSS/IRRF) | consultar, alterar |

