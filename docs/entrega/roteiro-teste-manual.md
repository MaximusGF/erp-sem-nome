# Roteiro de teste manual de ponta a ponta

Ordem para testar o ERP inteiro à mão, do zero até o fechamento do mês. Cada fase usa o que a anterior criou, então
siga na ordem. Em cada passo há o caminho no menu, o que fazer e o que deve acontecer. Marque ✅ ou ❌ e, no ❌,
anote a mensagem e o print.

Os casos feitos para tentar quebrar o sistema estão em [casos-de-teste.md](casos-de-teste.md). Rode-os ao fim de
cada fase, depois que o caminho feliz passar.

---

## Fase 0 — Preparação (15 min)

| # | Passo | Resultado esperado |
|---|---|---|
| 0.1 | Abra `http://localhost:8080` (ou o endereço da nuvem) | Tela de login |
| 0.2 | Entre com o seu usuário administrador | Painel inicial; no topo, a coligada e a filial ativas |
| 0.3 | Troque a filial no seletor do topo e volte | Os dados das telas mudam com a filial |
| 0.4 | Abra **Atlas do ERP → Telas e campos** | Contagem de telas implementadas, parciais e não iniciadas. Anote os números: servem de linha de base |

Use a empresa de demonstração. Ela já traz:

| Dado | Exemplo |
|---|---|
| Fornecedor | Distribuidora Beta Ltda (CNPJ 12.345.678/0001-95) |
| Clientes | Construtora Alfa Ltda; Maria da Silva (pessoa física) |
| Produtos | 1001 Cimento CP II 50kg; 2001 Tinta |
| Condições de pagamento | 002 à vista; 003 30 dias; 004 3 parcelas |
| Tipos de movimento | 1.1.01 pedido de compra; 1.2.01 nota de compra; 2.1.01 pedido de venda; 2.2.01 nota de venda |
| Conta bancária | Banco do Brasil |
| Funcionários | 0001 Carlos Pereira; 0002 Ana Souza |

> Não teste num banco com dados reais da empresa: as fases criam, cancelam e estornam documentos.

---

## Fase 1 — Segurança e acessos (30 min)

Objetivo: provar que cada pessoa só vê e faz o que o perfil permite.

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 1.1 | Segurança → Política de senhas | Confira tamanho mínimo 8, maiúscula, minúscula, número, 5 tentativas, 60 min de inatividade | Valores salvos |
| 1.2 | Segurança → Usuários e acessos | Crie o usuário "Vendedor Teste" com e-mail próprio e senha `Teste@1234`, com o perfil VENDEDOR no sistema COMERCIAL | Usuário criado |
| 1.3 | (janela anônima) | Entre como Vendedor Teste | Pede a troca de senha (primeiro acesso) |
| 1.4 | | Troque para uma senha fraca, `abc` | Recusa, dizendo a regra que faltou |
| 1.5 | | Troque para uma senha válida | Entra. O menu mostra **só** Vendas e o que o perfil libera |
| 1.6 | Vendas → Pedidos | Crie um pedido e tente aprová-lo | Cria; **não** aprova (o perfil VENDEDOR não tem aprovar) |
| 1.7 | (administrador) Segurança → Usuários conectados | Encerre a sessão do Vendedor Teste | Na janela anônima, o próximo clique volta ao login |
| 1.8 | Segurança → Auditoria | Filtre pelo Vendedor Teste | Aparecem o login, a criação do pedido e a tentativa de aprovação |
| 1.9 | (janela anônima) | Erre a senha 5 vezes | Usuário bloqueado por 15 min, com mensagem clara |

---

## Fase 2 — Estrutura e cadastros (40 min)

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 2.1 | Configurações → Filiais | Confira CNPJ, endereço e código IBGE da filial | Dados completos (a NF-e depende disso) |
| 2.2 | Corporativo → Calendário corporativo | Confira os feriados nacionais do ano | Feriados listados |
| 2.3 | Cadastros → Clientes e fornecedores | Crie uma PJ contribuinte do ICMS **sem** inscrição estadual | Recusa: contribuinte exige IE |
| 2.4 | | Crie com CNPJ alfanumérico `12.ABC.345/01DE-35`, UF SP, IE `110.042.490.114` | Cria e grava o CNPJ sem máscara |
| 2.5 | Cadastros → Produtos | Crie um produto sem NCM | Recusa |
| 2.6 | | Crie um produto com NCM `25232910` e preço de venda | Cria |
| 2.7 | Cadastros → Condições de pagamento | Abra a 004 | 3 parcelas com dias e percentuais |
| 2.8 | Fiscal → Regras de tributação | Abra a regra de saída interna | CFOP 5102 interno, 6102 interestadual |
| 2.9 | Contábil → Plano de contas | Tente criar a conta `6.1.05.001` debaixo da conta analítica 6.1.05 | Recusa: conta analítica não tem filha |

---

## Fase 3 — Compra até o estoque e o contas a pagar (45 min)

Fluxo: pedido de compra → aprovação → nota do fornecedor → estoque, título e contabilidade.

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 3.1 | Compras → Pedidos e notas de compra | Novo pedido tipo 1.1.01, fornecedor Distribuidora Beta, condição 003, 200 × produto 1001 a R$ 30,00 | Pedido ABERTO; ICMS de prévia R$ 1.080,00 |
| 3.2 | | Tente faturar antes de aprovar | Recusa: exige aprovação |
| 3.3 | | Aprove e fature informando número 123, série 1 e a chave de acesso da nota do fornecedor | Nota CONCLUÍDA de R$ 6.000,00; pedido ATENDIDO |
| 3.4 | Estoque → Saldos | Procure o produto 1001 | 200 unidades; custo médio = (6.000 − 1.080 ICMS − 81,18 PIS − 373,92 COFINS) ÷ 200 = **R$ 22,3245** |
| 3.5 | Estoque → Kardex | Produto 1001 | Uma entrada de 200 com o custo acima |
| 3.6 | Financeiro → Contas a pagar | Título da Distribuidora Beta | R$ 6.000,00 vencendo em 30 dias |
| 3.7 | Contábil → Lançamentos | Filtre a origem MOVIMENTO | Lançamento com débitos de R$ 6.000,00 e partidas que fecham |
| 3.8 | Compras → Pedidos e notas | Lance outra nota com a **mesma** chave | Recusa: "já foi lançada" |
| 3.9 | | Lance a nota número 124 com a chave da 123 | Recusa: chave inconsistente com o número |

### Fase 3B — Compras com requisição, cotação e três vias

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 3B.1 | Compras → Requisições de compra | Crie a requisição "Cimento para obra", 100 sacos, valor estimado R$ 30,00; submeta | Vai para aprovação conforme as alçadas |
| 3B.2 | Aprovações → Central de tarefas | Aprove (com outro usuário, se houver segregação) | Requisição APROVADA |
| 3B.3 | Compras → Solicitação de cotação (RFQ) | Cote com 2 fornecedores; abra o Mapa comparativo | Mapa mostra o menor preço total e o prazo |
| 3B.4 | | Escolha a vencedora e gere a OC sem título na emissão | OC emitida |
| 3B.5 | Compras → Conferência de recebimento | Receba 100, aceite 95 (5 avariados) | Estoque entra com 95 **uma única vez** |
| 3B.6 | Compras → Notas do fornecedor (três vias) | Registre a nota com 100 unidades | Divergência: faturado 100 × aceito 95 |
| 3B.7 | Compras → Gestão de divergências | Trate (recusar ou cobrar o fornecedor) e libere | Título a pagar gerado só depois da liberação |
| 3B.8 | Fiscal → Entrada de XML | Escriture com tipo que movimenta estoque o XML da nota que você registrou na OC | Recusa: a NF-e está na OC do Compras (evita estoque em dobro) |

---

## Fase 4 — Venda, NF-e, devolução e cancelamento (45 min)

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 4.1 | Vendas → Pedidos e notas de venda | Pedido 2.1.01 para Construtora Alfa, condição 004, frete R$ 30,00, 100 × 1001 com 5% de desconto | Produtos R$ 4.290,00; desconto R$ 214,50 |
| 4.2 | | Aprove e fature **60** das 100 unidades | NF nº 1 com chave de 44 dígitos, CFOP 5102, frete proporcional R$ 18,00; pedido ATENDIDO_PARCIAL |
| 4.3 | Financeiro → Contas a receber | Títulos da NF | 3 parcelas |
| 4.4 | Estoque → Saldos | Produto 1001 | 140 (200 − 60) |
| 4.5 | Vendas → (NF) → XML | Baixe o XML | Contém a chave, `<CFOP>5102</CFOP>` e `<indIEDest>1</indIEDest>` |
| 4.6 | Vendas → Pedido | Tente faturar mais 41 | Recusa: acima do saldo pendente (40) |
| 4.7 | Vendas → NF → Devolver | Devolva 10 unidades | Devolução com CFOP 1202; estoque volta a 150; 1ª parcela fica PARCIAL |
| 4.8 | | Cancele a NF com a devolução ativa | Recusa |
| 4.9 | | Cancele a devolução com o motivo "curto" | Recusa: motivo curto demais |
| 4.10 | | Cancele a devolução e depois a NF, com motivo de 15+ caracteres | Estoque volta a 200; títulos CANCELADOS; pedido volta a APROVADO; 2 estornos contábeis |
| 4.11 | Fiscal → Monitor de NF-e | Emita uma NF-e (modo SIMULADO) e gere o DANFE | Autorizada; DANFE em PDF |
| 4.12 | Fiscal → Monitor de NF-e | Carta de correção e cancelamento | Eventos registrados com protocolo |

### Bloqueios de venda

| # | Passo | Resultado esperado |
|---|---|---|
| 4.13 | Nota de venda direta (2.2.01) de 5 unidades de um produto **sem** estoque; concluir | Recusa: "Estoque insuficiente" |
| 4.14 | Pedido de 2.500 unidades para Construtora Alfa; aprovar | Recusa: "Limite de crédito" |
| 4.15 | Pedido com vendedor e 15% de desconto | Recusa: desconto acima do permitido ao vendedor |

---

## Fase 5 — Fiscal: DIFAL, livros e apuração (30 min)

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 5.1 | Fiscal → Alíquotas por UF | MG: alíquota interna 18%, FCP 2% | Salvo |
| 5.2 | Cadastros → Clientes | Pessoa física "João de Minas", CPF 123.456.789-09, Belo Horizonte/MG (IBGE 3106200) | Criado |
| 5.3 | Vendas | Nota 2.2.01 para João, 10 × 1001 a R$ 100,00, à vista; concluir | CFOP 6102, ICMS 12% = R$ 120,00, DIFAL R$ 73,17, FCP R$ 21,46 |
| 5.4 | Fiscal → DIFAL por UF | Mês atual | MG: DIFAL 73,17 e FCP 21,46 |
| 5.5 | Fiscal → Livros fiscais | Livro de saídas | Resumo por CFOP com 6102 e ICMS 120 |
| 5.6 | Fiscal → Apuração de impostos | ICMS do mês | Débitos 120, créditos 1.080 (da compra), saldo credor a transportar 960 |
| 5.7 | | Feche a apuração e tente cancelar a NF do João | Recusa: período fiscal fechado |
| 5.8 | | Reabra a apuração | Volta a permitir |
| 5.9 | Fiscal → Regras de tributação | Regra de SAÍDA com CFOP 1102 | Recusa: CFOP de entrada numa saída |
| 5.10 | | Regra com CST 20 sem percentual de redução | Recusa: CST 20 exige redução |
| 5.11 | Fiscal → Entrada de XML | Suba um XML de fornecedor; crie a regra de entrada; amarre o produto; escriture | RECEBIDA → CLASSIFICADA → ESCRITURADA; o mesmo XML de novo é recusado |

---

## Fase 6 — Financeiro, bancos e cobrança (45 min)

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 6.1 | Financeiro → Contas a pagar | Baixe R$ 1.000,00 com R$ 10,00 de juros do título de R$ 6.000,00, pelo Banco do Brasil | Saldo R$ 5.000,00; lançamento D fornecedores 1.000, D juros 10, C banco 1.010 |
| 6.2 | | Estorne a baixa com motivo | Saldo volta a 6.000; lançamento estornado |
| 6.3 | | Título manual "ALUGUEL" R$ 2.500,00 com natureza 2.02 (despesa) | Criado, com provisão contábil |
| 6.4 | | Título a pagar com natureza 1.01 (de receita) | Recusa: natureza incompatível |
| 6.5 | Financeiro → Renegociação | Junte 2 títulos do **mesmo** cliente num acordo de 3 parcelas | Originais baixados; 3 parcelas novas |
| 6.6 | | Junte títulos de clientes diferentes | Recusa |
| 6.7 | Financeiro → Adiantamentos | Adiantamento recebido de R$ 500,00; compense um título | Saldo do título cai R$ 500,00 |
| 6.8 | Financeiro → Extrato de caixa | Lançamento manual, conciliação e estorno | Saldo do extrato bate |
| 6.9 | Financeiro → Fluxo de caixa | Próximos 90 dias | Entradas e saídas dos títulos criados |
| 6.10 | Bancário → Convênios e favorecidos | Convênio de pagamento; favorecido com conta | Favorecido exige aprovação |
| 6.11 | Bancário → Fábrica de pagamentos | Lote com o título da Beta; autorize e gere o CNAB 240 | Arquivo gerado; lote TRANSMITIDO |
| 6.12 | Bancário → Retornos e conciliação | Importe o retorno com liquidação | Título baixado pelo retorno |
| 6.13 | Bancário → Conciliação bancária (OFX) | Importe um OFX do banco | Lançamentos casados com o extrato |
| 6.14 | Cobrança → Boletos | Boleto de um título a receber; gere a remessa | Nosso número e linha digitável |
| 6.15 | Cobrança → Recebimento Pix | Cobrança Pix | QR Code; expira no prazo (rotina `expirar_pix`) |

---

## Fase 7 — Contabilidade e fechamento (30 min)

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 7.1 | Contábil → Lançamentos | Manual: D 6.1.05 R$ 100,00 / C 1.1.01.001 R$ 90,00 | Recusa: desbalanceado |
| 7.2 | | D na conta sintética 6.1 | Recusa: conta sintética |
| 7.3 | | D 6.1.05 / C 1.1.01.001, R$ 100,00, "Material de escritório" | Lançado |
| 7.4 | Contábil → Balancete | 1º de janeiro até hoje | A soma das contas de nível 1 dá **zero** |
| 7.5 | Contábil → DRE e Balanço | Mesmo período | DRE com o resultado; balanço fechado (ativo = passivo + PL) |
| 7.6 | Contábil → Períodos e apuração | Apuração do resultado | Resultado não apurado = 0 |
| 7.7 | | Feche o mês atual com meses anteriores abertos | Recusa: fechamento sequencial |
| 7.8 | | Feche em ordem e tente lançar no mês fechado | Recusa: período fechado |
| 7.9 | Contábil → Orçado x realizado | Orçamento de uma conta de despesa | Mostra o realizado contra o orçado |

---

## Fase 8 — Patrimônio (15 min)

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 8.1 | Patrimônio → Bens | Bem "Balcão", plaqueta PAT-001, grupo 01 (10% a.a.), R$ 12.000,00, adquirido no dia 1º do mês passado | Criado |
| 8.2 | Patrimônio → Cálculo de depreciação | Calcule o mês passado | R$ 100,00 (12.000 × 10% ÷ 12) |
| 8.3 | | Calcule janeiro do ano que vem | Recusa: cálculo sequencial |
| 8.4 | Patrimônio → Bens → Baixar | Venda por R$ 11.000,00 | Valor contábil 11.900; resultado −900; lançamento BAIXA_BEM |

---

## Fase 9 — RH e folha (60 min)

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 9.1 | RH / Folha → Funcionários | Admissão com PIS de dígito errado (12052235674) | Recusa |
| 9.2 | | Salário abaixo do mínimo; nascimento há 15 anos; insalubridade + periculosidade; experiência de 95 dias | Cada um é recusado com a regra (CLT) |
| 9.3 | | Admissão válida: CPF 529.982.247-25, PIS 120.52235.67-3, salário R$ 2.000,00 | Criada |
| 9.4 | RH / Folha → Lançamentos do mês | 10 horas extras (evento 002) para o Carlos (0001) | Lançado |
| 9.5 | RH / Folha → Cálculo da folha | Calcule o ADIANTAMENTO; tente a MENSAL antes de fechá-lo | Recusa: adiantamento aberto |
| 9.6 | | Feche o adiantamento e calcule a mensal | Carlos: salário 3.000, HE 204,55, DSR, adiantamento 1.200, VT 180; Ana: INSS 711,51 |
| 9.7 | | Feche a folha | FECHADA; 1 lançamento contábil de folha |
| 9.8 | RH / Folha → Férias | Início numa sexta | Recusa: art. 134 (não pode começar 2 dias antes de feriado ou DSR) |
| 9.9 | | 10 dias + 10 de abono | Recusa: um período precisa ter 14 dias ou mais |
| 9.10 | | 20 dias + 10 de abono, começando numa segunda | Criadas; pagamento 2 dias antes; recibo com 1/3 |
| 9.11 | RH / Folha → Rescisões | Ana, sem justa causa, aviso indenizado | Aviso de 30 + 3 por ano; multa FGTS de 40%; Ana DEMITIDA |
| 9.12 | RH / Folha → Ponto eletrônico / Tratamento de ponto | Importe marcações (Integrações → Marcações de ponto) e apure | Horas extras e faltas apuradas |
| 9.13 | RH / Folha → Eventos eSocial | Gere os eventos da admissão | Evento S-2200 validado (o envio ao governo é lacuna conhecida) |

---

## Fase 10 — Logística e serviços (40 min)

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 10.1 | Logística → Contratação de frete | Cote o frete de uma NF de venda | Transportadoras comparadas |
| 10.2 | Logística → Ordens de transporte / Romaneio | Crie a ordem e o romaneio; despache | Carga em trânsito |
| 10.3 | Logística → Comprovantes de entrega | Registre a entrega com comprovante | Entrega concluída; indicador de prazo atualizado |
| 10.4 | Serviços → Chamados (kanban) | Abra um chamado de cliente com política de SLA | Prazos de resposta e solução calculados em horas úteis |
| 10.5 | | Mova de ABERTO direto para RESOLVIDO | Recusa: transição não permitida |
| 10.6 | Aprovações → Rotinas agendadas | Execute `sla_chamados` com o chamado vencido | Chamado escalonado para o nível 1 |
| 10.7 | Serviços → Orçamentos → Ordens → Execução → Faturamento | Orçamento aprovado → OS → checklist → faturamento | Título a receber gerado |

---

## Fase 11 — Documentos, LGPD, aprovações, integrações e importação (45 min)

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 11.1 | Documentos → Biblioteca | Suba um contrato; gere nova versão | Versões com hash |
| 11.2 | Documentos → Assinaturas eletrônicas | Envie para assinatura; abra o link público | Assinatura registrada; código de verificação válido |
| 11.3 | Privacidade → Solicitações de titulares | Pedido de acesso a dados: triar, registrar providências, concluí-las e atender | Cada etapa fica no histórico; não atende com providência em aberto |
| 11.4 | Aprovações → Processos e alçadas | Processo com segregação; o solicitante tenta aprovar | Recusa: quem solicita não aprova |
| 11.5 | Integrações → Sistemas e credenciais | Crie um sistema externo; guarde a chave | A chave aparece uma única vez |
| 11.6 | Integrações → Central de importações | Importe parceiros por CSV (com 1 linha de CNPJ inválido) | Linha inválida rejeitada sozinha; as outras entram |
| 11.7 | | Simule; execute; reverta com motivo | Simulação não grava; reversão desfaz o que a carga criou |
| 11.8 | | Importe "Tabelas de preço" e depois a mesma com preço novo e "atualizar existentes"; reverta | Preço volta ao anterior |

---

## Fase 12 — Módulos novos

### 12.A — Engenharia Bontempo (contratos, vistorias, medições e passagem de pasta)

Usuários da carga de testes (senha `Teste@2026`): eng.consultor@, eng.lider@, eng.conferente@, eng.conferente2@ e
eng.gerente@teste.local. Os contratos `TST-ENG-01` a `TST-ENG-12` já estão em cada etapa. Regras completas em
[engenharia-bontempo.md](../engenharia-bontempo.md).

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 12.A.1 | Engenharia Bontempo → Contratos → Novo contrato (consultor) | Salve sem cliente; depois sem "Em obra?" | Recusas com a regra |
| 12.A.2 | | Salve com o número de contrato de outro | "Já existe contrato com o número…" |
| 12.A.3 | Contrato → Ambientes | Marque um requisito "Não" | Ambiente não apto, com o impedimento listado; em branco não impede |
| 12.A.4 | | Contrato em obra × sem obra | 8 requisitos (em obra) × 6 (sem obra, com Iluminação Bontempo) |
| 12.A.5 | Contrato → Visitas → Solicitar | Sem os 3 documentos obrigatórios | "Documentos exigidos para a visita" |
| 12.A.6 | | Selecione só parte dos ambientes, sem justificativa | Pede justificativa de 10+ caracteres (parcial) |
| 12.A.7 | | Data numa quinta-feira, com justificativa | Vai para "Aprovações da gerência" (fora do calendário) |
| 12.A.8 | (eng.gerente) Aprovações | Recuse sem parecer; depois recuse com parecer | Primeiro recusa a ação; depois a visita fica Recusada e os ambientes liberados |
| 12.A.9 | (eng.lider) Conferência → Confirmar | Converta vistoria em medição | Etapa Medição, "pedida como vistoria" |
| 12.A.10 | | Terceira medição do mesmo conferente no dia; ou mesmo horário | Recusa por capacidade / horário ocupado |
| 12.A.11 | | Confirme numa quinta-feira | Não confirma: vai para a gerência como data proposta |
| 12.A.12 | (eng.conferente) Minhas visitas → visita → Iniciar | Finalize a medição sem arquivo de medidas | "Anexe o arquivo de medidas" |
| 12.A.13 | | Requisito técnico "Não" sem motivo/foto | "Requisito marcado Não exige motivo e foto" |
| 12.A.14 | | Resultados: conforme, não conforme, pendente, não realizado | Visita Concluída; ambientes Aprovado / Revisão comercial / Nova medição / pendente |
| 12.A.15 | Contrato → Visitas | Reagendar pendentes | Nova solicitação tipo Pendentes só com os que sobraram |
| 12.A.16 | Contrato → Pasta | Liberação antecipada com parte aprovada | LIB + DSV; após aprovar, etapas Antecipada e nova medição gerada; pendentes continuam pendentes |
| 12.A.17 | | Lote parcial com ambiente não aprovado; depois com aprovado | Recusa; depois lote aguardando a gerência; um lote ativo por vez |
| 12.A.18 | | Passagem integral com documentação incompleta | Recusa listando o que falta |
| 12.A.19 | Contrato → Ambientes → Reabrir | Ambiente passado; depois aprovado | Recusa; depois reabre guardando a aprovação anterior |
| 12.A.20 | Contrato → Alterações | Registre uma alteração | R0 → R1 com responsabilidade pela categoria |
| 12.A.21 | Contrato → Desvios | Antecipação com prazo especial depois do normal | Recusa |
| 12.A.22 | Duas abas no mesmo contrato | Salve numa, depois na outra | A segunda recebe "alterado por outra pessoa" |
| 12.A.23 | Contrato → Relatório A4 → Imprimir | | Página A4 com ambientes, visitas, medidas e evidências |
| 12.A.24 | Indicadores | Troque período e filtros | Sete painéis atualizam |
| 12.A.25 | Contrato → Conversa | Mencione @eng.lider@teste.local; saia sem motivo | Só o mencionado vê; sair exige motivo |

### 12.B — RH: competências e PDI (com o pedido de competência dos projetos)

Usuários da carga de testes (senha `Teste@2026`): rh.desenvolvimento@ (RH), avaliador@ (avalia competência),
gestor.obra@ (gestor dos PDIs e do projeto `TST-OB1`) e carina@teste.local (colaboradora Carina Projetista, vinculada
ao funcionário T102). Os PDIs da carga estão em cada estado: rascunho, proposto, pactuado, em andamento, em revisão,
concluído e replanejado. Regras completas em [desenvolvimento-pessoas.md](../desenvolvimento-pessoas.md).

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 12.B.1 | RH → Competências e PDI → Competências → Escalas | Crie uma versão nova da escala PADRAO com níveis 1, 2 e 4 | Recusa: níveis sequenciais |
| 12.B.2 | | Crie a versão com 3 níveis e publique | Recusa: há proficiência válida no nível 4 (Elisa); descarte o rascunho |
| 12.B.3 | Competências → Proficiências | Registre uma certificação com evidência curta | Recusa: evidências de 20+ caracteres |
| 12.B.4 | PDI → Novo PDI (rh.desenvolvimento) | Alvo menor ou igual ao nível comprovado (Elisa em Medição técnica) | "O nível comprovado já é 4: o alvo deve ser maior" |
| 12.B.5 | | Fim do PDI depois do fim do ciclo | "O PDI deve caber no ciclo" |
| 12.B.6 | PDI em rascunho → Propor | Sem nenhuma ação | "Proponha o PDI com ao menos uma ação" |
| 12.B.7 | PDI proposto do Bruno (sem acesso ao sistema) | Pactue como rh.desenvolvimento informando a ata | Ciência presencial registrada; PDI pactuado |
| 12.B.8 | PDI pactuado → Editar | Tente alterar o objetivo | "PDI pactuado não é editado: reabra o pacto"; Reabrir pacto → proposto, revisão 1 |
| 12.B.9 | (carina) Meu desenvolvimento → PDI em andamento | Veja a ação de curso concluída | Evidência "aprovado, frequência 100%", e a competência **não** aparece como comprovada |
| 12.B.10 | | Conclua a ação de projeto com evidência "ok" | Recusa: texto de 15+ caracteres ou arquivo |
| 12.B.11 | | Anexe um PDF à ação e conclua | Documento com SHA-256; ação concluída |
| 12.B.12 | | Solicitar avaliação | PDI em revisão; avaliador e gestor avisados no sino |
| 12.B.13 | (carina ou gestor.obra) Avaliar | Tente avaliar | Recusa: colaborador não avalia o próprio PDI; gestor sem habilitação |
| 12.B.14 | (avaliador) Avaliações de competência → PDI do Bruno | Avalie nível 3 com portfólio | PDI concluído; proficiência nível 3 em Competências → Proficiências |
| 12.B.15 | (gestor.obra) Projetos → Competências da equipe → Elegibilidade | Pedido do TST-OB1 (Medição técnica, 2 pessoas) | Lista só nome, cargo e "Sim": sem nível, nota ou avaliação; ao chegar a 2, Atendido |
| 12.B.16 | (gestor.obra) | Abra Competências → Proficiências pela URL | Sem permissão (o projeto não lê dados do RH) |
| 12.B.17 | PDI replanejado da Elisa | Abra o PDI anterior e o novo | Anterior "Replanejado" com motivo; novo em rascunho com as ações e o nível atual 2 |
| 12.B.18 | Duas abas no mesmo PDI | Pactue numa, depois na outra | A segunda recebe "alterado por outra pessoa" |
| 12.B.19 | (usuário sem relação com o PDI) | Abra /rh/pdi/{id} | "PDI não encontrado" (não revela que existe) |
| 12.B.20 | Painel de desenvolvimento | Confira lacunas do cargo | Funcionários abaixo do esperado no perfil do cargo, com ou sem PDI aberto |

### 12.C — RH: universidade, capacidade, carreira, onboarding, desempenho, Pessoas 360 e SST

Mesmos usuários da 12.B. Dados da carga: trilha `TST-TR-MONT` (Bruno com etapa 1 aprovada, Diego reprovado, Elisa
concluída), planos de capacidade simulado e publicado, onboarding do Diego em andamento e da Carina concluído, ciclo
`TST-D26` aberto, CAT do Bruno emitida, CAT do Diego em rascunho e exposição do Diego ao ruído vigente.

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 12.C.1 | RH → Universidade → Matrículas | Registre nota 6 com 100% de frequência | Reprovado, sem certificado |
| 12.C.2 | | Registre a etapa 2 do Bruno antes da 1 (Diego) | "Etapa bloqueada" |
| 12.C.3 | Universidade → Certificados | Verifique o código do certificado do Bruno | Dados do curso, nota, frequência e SHA-256 |
| 12.C.4 | Universidade → Trilhas | Nova versão da TST-TR-MONT e publique | v1 encerrada; matrículas antigas seguem na v1 |
| 12.C.5 | Competências → Proficiências | Confira a Elisa após concluir a trilha | Nenhum nível novo por causa da trilha |
| 12.C.6 | Planejamento de capacidade | Abra o plano simulado | Demanda, oferta (só números), em desenvolvimento, lacuna e ação |
| 12.C.7 | | Publique sem validar | "Publique depois de validar" |
| 12.C.8 | (carina) Meu espaço → Minha carreira | Simule e registre interesse | Prontidão em %, aviso de que não promove |
| 12.C.9 | (rh.desenvolvimento) Carreira → Interesses | Avalie como Apto | Parecer registrado; cargo da Carina não muda |
| 12.C.10 | Onboarding → Diego | Conclua o onboarding com crítico pendente | Lista dos itens críticos pendentes |
| 12.C.11 | | Dispense o item crítico | "Item crítico não pode ser dispensado" |
| 12.C.12 | (carina) Meu onboarding | Avalie com estrelas | Avaliação gravada |
| 12.C.13 | (carina) Minhas avaliações | Autoavalie o ciclo TST-D26 | Vai para a avaliação do gestor |
| 12.C.14 | (gestor.obra) Minhas avaliações | Avalie o Bruno e registre a devolutiva | Nota final ponderada; concluída |
| 12.C.15 | Ciclos de desempenho | Encerre o ciclo com avaliação pendente | Recusa; um usuário sem relação não abre a avaliação |
| 12.C.16 | Pessoas 360 | Abra o Bruno com perfil só de Pessoas 360 | Blocos ocultos listados (PDI, desempenho, SST…) |
| 12.C.17 | | Segundo vínculo principal no mesmo período | "Já há vínculo principal no período" |
| 12.C.18 | Vagas: competências e LGPD | Banco de talentos com base "pré-contratual" | "Banco de talentos exige consentimento" |
| 12.C.19 | CAT e exposições → CAT do Diego | Emita com o acidente de ontem após o prazo | Pede justificativa do atraso; depois S-2210 pendente no eSocial |
| 12.C.20 | | Abra a CAT com usuário sem SST médico | CID e diagnóstico ocultos |
| 12.C.21 | Exposições | Ruído quantitativo sem limite; EPI sem CA | Recusas com a regra |
| 12.C.22 | | Encerre a exposição do Diego | Segundo S-2240 (fim da condição) |

### 12.D — Engenharia técnica (briefing, revisões, liberação e aceite) e Projetos (linha de base e aceite técnico)

Usuários eng.* da 12.A. A carga deixa um ambiente com R1 liberada aguardando o aceite do cliente e outro com R0 em
conferência com apontamento crítico; no projeto `TST-OB1`, linha de base e entrega com arquivo aguardando aceite técnico.

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 12.D.1 | Contrato → Briefing | Crie sem decisor; depois aprove | Recusa; aprovado com evidência e imutável |
| 12.D.2 | Contrato → Desenvolvimento técnico | Inicie em ambiente sem medição aprovada | "O desenvolvimento começa depois da medição aprovada" |
| 12.D.3 | | Submeta sem documento; item sem mm | Recusas com a regra |
| 12.D.4 | (eng.consultor) Revisão submetida | Tente trocar o documento | "Revisão submetida está congelada" |
| 12.D.5 | (eng.lider) R0 em conferência | Aprove com o apontamento crítico aberto | "apontamento(s) crítico(s) … bloqueiam" |
| 12.D.6 | | Devolva; abra a R1; veja Diferenças | Itens e campos alterados, documento mudou |
| 12.D.7 | | Aprove digitando o hash da R0 | 409: hash não é o da revisão em conferência |
| 12.D.8 | | Pendência crítica aberta e aprovar | Recusa até resolver a pendência |
| 12.D.9 | (eng.gerente) Liberar | | Liberado; evento `technical_revision_released` uma vez |
| 12.D.10 | (eng.consultor) Aceite do cliente | Registre com ressalva | Aceito na revisão exata; outra revisão recebe 409 |
| 12.D.11 | Mudança técnica | Depois do aceite | Nova revisão; a aceita fica no histórico |
| 12.D.12 | Projetos → TST-OB1 → linha de base | Altere uma data e compare | Desvio em dias e atividades atrasadas |
| 12.D.13 | Entrega com arquivo | Aceite do cliente sem aceite técnico | "Falta o aceite técnico aprovado da versão…" |
| 12.D.14 | | Aceite técnico pelo próprio responsável; com hash antigo | 403; 409 |
| 12.D.15 | Mudança aprovada → Revisar entrega aceita | Duas vezes | Nova versão em rascunho; a segunda é recusada |

### 12.E — Qualidade: tratamento da NC e eficácia da CAPA (WF-06)

A carga deixa três NCs "TESTE WF06": alta em investigação, média contida e baixa só registrada.

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 12.E.1 | Qualidade → Tratamento da NC → NC baixa | Conter | Contida sem bloquear lote |
| 12.E.2 | NC média | Reclassificar para alta sem justificativa; com justificativa | Recusa; depois os lotes afetados são bloqueados |
| 12.E.3 | NC alta (em investigação) | Aprovar plano sem confirmar a causa | "Confirme a causa raiz" |
| 12.E.4 | | Crie a CAPA, confirme a causa e aprove o plano | Em correção; CAPA em execução |
| 12.E.5 | | Retirar bloqueio antes da eficácia | "só com a CAPA comprovada eficaz" |
| 12.E.6 | Qualidade → Eficácia da CAPA | Verifique como dono da CAPA | Recusa: verificador independente |
| 12.E.7 | | Amostra 2 em 3 dias na NC alta | "Amostra e período insuficientes" |
| 12.E.8 | | Eficaz com ocorrência na amostra | Recusa |
| 12.E.9 | Tratamento → Retirar bloqueio; encerrar a NC | | Lote liberado; NC encerrada |
| 12.E.10 | Reabrir (recorrência) | | CAPA volta à execução, lote volta a ser contido |

### 12.F — Compras: desenvolvimento e homologação de fornecedor (WF-05)

A carga deixa a Madeireira Amazonas aguardando a Qualidade (risco alto), a Ferragens Norte habilitada com scorecard
calculado e a Iluminação LED só convidada, na categoria "Teste — Chapas e painéis".

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 12.F.1 | Compras → Desenvolvimento de fornecedores → Convidar | | Código exibido uma vez; situação "cadastro solicitado" |
| 12.F.2 | Iluminação LED → Concluir envio sem a certidão | | "Documentos exigidos ainda não enviados" |
| 12.F.3 | Anexar documento com validade vencida | | "Documento já vencido" |
| 12.F.4 | Madeireira → Aprovar (Qualidade) com o mesmo usuário que aprovou por Compras | | Recusa: outra pessoa |
| 12.F.5 | Aprovar (Qualidade) com outro usuário | | Habilitado; homologação da categoria criada com validade da certidão |
| 12.F.6 | Ferragens → Calcular scorecard num período sem recebimentos | | "Sem base"; publicar é recusado (não presume nota) |
| 12.F.7 | Contestar e responder (manter/recalcular) | | Contestação e resposta ficam registradas |
| 12.F.8 | Publicar nota abaixo do limite | | Sob acompanhamento; abrir plano de melhoria |
| 12.F.9 | Bloquear sem falha recorrente | | Botão desabilitado / recusa |
| 12.F.10 | Fornecedor bloqueado em nova RFQ ou OC | | "bloqueado pela política de fornecedores" |

### 12.G — Serviços: OS em campo e aceite do cliente (WF-10)

A carga deixa uma OS "TESTE CAMPO" despachada e outra concluída aguardando a validação do pós-venda.

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 12.G.1 | Serviços → Serviço em campo → OS despachada | Registrar entrada (com ou sem localização) | OS em execução; visita aberta |
| 12.G.2 | | Pausar e tentar concluir | "Retome a OS antes de concluir" |
| 12.G.3 | | Concluir com visita aberta | "Registre a saída da visita" |
| 12.G.4 | OS concluída | Solicitar aceite antes de validar | "O pós-venda valida o serviço antes" |
| 12.G.5 | | Reprovar a validação | OS volta a agendada (nova ida a campo), reabertura contada |
| 12.G.6 | | Validar e solicitar aceite; rejeitar sem ressalvas | Recusa: registre as ressalvas |
| 12.G.7 | | Rejeitar com ressalva | Pendências; OS continua concluída |
| 12.G.8 | | Novo aceite com pendência aberta | Recusa; resolva e encerre as pendências |
| 12.G.9 | | Aceite com item NOK sem foto | Recusa |
| 12.G.10 | | Aceito | OS aceita; tentativa 2; assinatura com hash |

### 12.H — Marketing, showroom, PLM, PMO, inovação, BPM e TI (domínios de expansão)

Usuários: marketing@teste.local (gestor) e showroom@teste.local (operador), senha Teste@2026. A carga deixa campanha
em execução, material aprovado, segmento ativo, evento em planejamento, agenda confirmada, amostra emprestada,
atendimento concluído, ECO em homologação, iniciativa priorizada, risco, ideia, melhoria implantada, mudança de TI
testada e redesenho registrado.

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 12.H.1 | Marketing → Campanhas → nova | Canal com arte de outra marca | "uma marca não usa arte de outra" |
| 12.H.2 | Campanha da carga | Encaminhar ao CRM com lead qualificado sem consentimento | Recusa |
| 12.H.3 | | Medir com denominador 0 | "denominador zero" |
| 12.H.4 | Materiais → aprovar o próprio material | | Recusa: quem criou não aprova |
| 12.H.5 | Showroom → Agenda | Confirmar outra visita no mesmo espaço e horário | "já reservado"; com autorização (gestor) passa |
| 12.H.6 | Empréstimo de amostras | Emprestar a amostra já emprestada | "não está disponível" |
| 12.H.7 | | Receber com inspeção "avariada" sem ocorrência | Recusa; com ocorrência a amostra fica avariada |
| 12.H.8 | Inspeção de loja | Concluir com item de segurança sem evidência | Recusa |
| 12.H.9 | PLM → ECO da carga | Aprovar com quem criou | Recusa; publicar exige nova versão e vigência |
| 12.H.10 | Lançamento sem homologação liberada | | Recusa |
| 12.H.11 | PMO → Iniciativa | Medir benefício sem realizado | Recusa: entrega não comprova benefício |
| 12.H.12 | Riscos de portfólio | Cadastrar o mesmo risco com outra área | Recusa: incluir a área no existente |
| 12.H.13 | Inovação → Piloto | Autorizar sem consentimento ou pelo responsável | Recusa |
| 12.H.14 | Melhoria implantada hoje | Verificar eficácia hoje | "7 dias" |
| 12.H.15 | Lições aprendidas | Publicar para a empresa com e-mail no texto | Recusa |
| 12.H.16 | TI → Mudança da carga | Publicar sem backup validado | Recusa; autorizar pelo solicitante também |
| 12.H.17 | Qualquer ficha em duas abas | Agir numa e depois na outra | 409: alterado por outra pessoa |

### 12.I — Fluxos de integração F01–F18 e saneamento cadastral (F17)

A carga deixa o sistema externo "TOTVS RM (legado)" e duas propostas de saneamento aguardando aprovação.

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 12.I.1 | Integrações → Fluxos de integração F01–F18 | Abrir | 18 linhas com emissor → receptor, invariante e contagem de eventos; clicar mostra os últimos eventos com correlation_id |
| 12.I.2 | Cadastros → Saneamento cadastral | Aprovar a proposta da carga com o mesmo usuário que propôs | Recusa: quem propôs não aprova |
| 12.I.3 | | Nova proposta de vínculo externo sem CPF/CNPJ do registro externo | "nunca é feito só pelo nome" |
| 12.I.4 | | Vínculo com documento diferente do parceiro | "não se vincula por nome parecido" |
| 12.I.5 | | Inativar duplicado de parceiro com outra raiz de CNPJ | "nunca só o nome parecido" |
| 12.I.6 | | Alteração do campo CPF/CNPJ | "processo próprio" |
| 12.I.7 | Outro usuário aprova a alteração de telefone | | Telefone muda; a proposta guarda o valor anterior; F17 conta o evento |
| 12.I.8 | Compras → Desenvolvimento de fornecedores → ciclo BLOQUEADO | Emitir OC para o fornecedor | Recusa: fornecedor bloqueado |
| 12.I.9 | | Pedir exceção (20+ caracteres, validade, usos) e aprovar com outra pessoa | OC passa enquanto houver uso; esgotado, volta a recusar |
| 12.I.10 | Manutenção → solicitação com impacto PARADO no local "Sala X" | Confirmar agenda do showroom no espaço "Sala X" | "interditado" |
| 12.I.11 | Showroom → Empréstimo de amostra | Prorrogar pela terceira vez | Recusa: no máximo duas prorrogações |
| 12.I.12 | Serviços → OS em campo de cliente com NC crítica aberta | Concluir | Recusa até a NC ser tratada |
| 12.I.13 | Estoque → inventário, compras → follow-up com nova previsão, contrato assinado, alerta de KPI | Executar | F12, F13, F16 e F18 passam a contar eventos; o prazo do cliente não muda sozinho |

### 12.J — Administração corporativa e cadastros mestres (domínios 01 e 02)

A carga deixa uma mudança organizacional em análise, uma delegação proposta (marketing → showroom), um pedido de
cadastro verificado e a regra de qualidade PAR-EMAIL em rascunho.

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 12.J.1 | Corporativo → Mudanças organizacionais | Nova proposta movendo a área do topo para baixo de uma subordinada; Enviar | "ciclo na hierarquia" |
| 12.J.2 | Proposta da carga | Aprovar com quem propôs | Recusa; outra pessoa aprova |
| 12.J.3 | | Efetivar com a vigência futura | "vigência ainda não chegou"; Agendar passa |
| 12.J.4 | Proposta com troca de chefia | Efetivar sem revalidar acessos | "Revalide os acessos"; depois de revalidar (outra pessoa), vigora e cria versão |
| 12.J.5 | Versões do organograma | Comparar com a anterior | Lista área criada e chefe trocado |
| 12.J.6 | Proposta societária (razão social) | Aprovar sem parecer | Exige Jurídico e Fiscal favoráveis |
| 12.J.7 | Políticas corporativas | Publicar política do mesmo tipo e unidade com vigência sobreposta | Decisão mostra o conflito e a aprovação é recusada |
| 12.J.8 | Tarefas → Delegações | Cadastrar delegação acima da alçada do titular | "não ultrapassa a alçada do titular" |
| 12.J.9 | | Delegação proposta da carga: aprovar como showroom@ (substituto) | Recusa; o titular ou quem aprova delegações ativa |
| 12.J.10 | | Excluir delegação ativa | "revogue"; Revogar mantém no histórico |
| 12.J.11 | Cadastros → Governança → Caixa de entrada | Homologar o pedido da carga com quem pediu | Recusa; outra pessoa homologa e publica; abre o Cadastro 360 |
| 12.J.12 | | Pedido com CPF/CNPJ já cadastrado; Validar | Vai para conciliação; não deixa criar outro (só vincular ao existente) |
| 12.J.13 | Duplicidades | Par só com nome igual | Sem "Propor fusão" (só nome não prova); marcar falso positivo tira da lista |
| 12.J.14 | Cadastro 360 → Homologar; importar o mesmo CNPJ com e-mail diferente e "atualizar" | | E-mail não muda; aparece em Conflitos de dados para manter/aceitar |
| 12.J.15 | Regras de qualidade | Publicar PAR-EMAIL com quem redigiu | Recusa; outra pessoa publica; nova versão substitui sem mudar a avaliação antiga |

### 12.K — Portal do solicitante: serviços internos (domínio 03)

A carga deixa os serviços TI-ACESSO, RH-DECL e FAC-REPARO e um chamado de acesso ao BI em triagem (fila:
showroom@teste.local).

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 12.K.1 | Autoatendimento → Serviços internos → Administrar | Restringir TI-ACESSO a um perfil; entrar com usuário sem esse perfil | O serviço some do catálogo e não pode ser aberto |
| 12.K.2 | Catálogo → Acesso a sistema | Enviar sem justificativa ou com sistema fora da lista | Recusa campo a campo |
| 12.K.3 | Fila (showroom@) | Assumir, anotação interna, perguntar | Solicitante vê a pergunta, não vê a anotação nem o campo "risco" |
| 12.K.4 | Minhas solicitações | Responder em duas abas, a segunda depois da primeira | 409: a solicitação mudou |
| 12.K.5 | Fila | Resolver; tentar confirmar como executor | Só o solicitante confirma |
| 12.K.6 | Minhas solicitações | Reabrir com motivo; depois confirmar com nota | Volta para atendimento; aceita com avaliação |
| 12.K.7 | Administrar | Mudar campos de RH-DECL | Versão do formulário sobe; pedidos antigos mostram os campos antigos |

### 12.L — Compras e portal de fornecedores (domínios 04 e 05)

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 12.L.1 | Compras → Triagem → consolidar requisições do mesmo produto em unidades diferentes sem conversão | | "Unidades incompatíveis" |
| 12.L.2 | Compras → Mapa comparativo → Avaliação técnica "não conforme" na proposta mais barata | | Ela sai da pontuação; adjudicar recusa |
| 12.L.3 | RFQ nova → "Fechar envelope" antes da primeira proposta; proposta chega | Abrir o mapa | Preços ocultos; adjudicar recusa; abrir antes do prazo exige justificativa |
| 12.L.4 | Compras → Versões e revisão de OC → OC confirmada → Revisar com preço maior | | "aditivo"; redução com motivo cria a versão 2 e a 1 continua visível |
| 12.L.5 | Compras → Não conformidade de fornecimento (NC da carga) | Encerrar sem decidir | Não há encerrar; decidir exige destino da mercadoria, correção e prazo |
| 12.L.6 | Portal do fornecedor → Não conformidades | Contestar | Retaguarda responde antes de seguir; fornecedor informa a correção; retaguarda verifica e encerra |
| 12.L.7 | Categoria com documento exigido (ex.: CND_FEDERAL) → RFQ → proposta pelo portal sem o documento aprovado | | Recusa citando o documento; aprovado na retaguarda, a proposta passa |
| 12.L.8 | Portal do fornecedor → Indicadores | | Só os scorecards do próprio fornecedor; métrica sem dados aparece "sem base" |

### 12.M — Estoque, logística, financeiro e bancário (domínios 06 a 09)

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 12.M.1 | Estoque → Endereços → criar endereço QUARENTENA; entrada avulsa nele | Saldos | Físico sobe, disponível não |
| 12.M.2 | Mover do endereço de quarentena para picking | | "Saída da quarentena só pela decisão da inspeção" |
| 12.M.3 | Bloquear um endereço com saldo e tentar mover | | "bloqueado" |
| 12.M.4 | Fiscal → Devolução de venda de 2 peças | Qualidade → Inspeção de retorno | Pendente; saldo bloqueado +2 até o laudo |
| 12.M.5 | Inspecionar: rejeitar com laudo | | Sai do estoque como descarte (kardex com o laudo); liberar devolve ao disponível |
| 12.M.6 | Cadastros → Clientes → editar e subir o limite de crédito | | Recusa: só por solicitação |
| 12.M.7 | Crédito — limites e exceções → solicitar limite e aprovar com o mesmo usuário | | Recusa; outra pessoa aprova e o limite muda |
| 12.M.8 | Pedir exceção para um pedido acima do limite; aprovar (outra pessoa); faturar | | Passa uma vez; o segundo pedido acima do limite volta a ser barrado |
| 12.M.9 | Financeiro → Fluxo de caixa | | Quadro "Posição informada pelo banco" separado da projeção |
| 12.M.10 | Bancário → lote autorizado; alterar uma ordem (via banco de dados de homologação) e gerar remessa | | "O conteúdo do lote mudou depois da aprovação" |

### 12.N — Fiscal (domínio 10)

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 12.N.1 | Fiscal → Regras de tributação → alterar alíquota | Versões das regras | A versão anterior aparece com quem alterou |
| 12.N.2 | Fiscal → Obrigações acessórias → registrar entrega sem recibo | | Recusa: sem recibo não é entregue |
| 12.N.3 | NF-e rejeitada (homologação) → Transmitir de novo sem corrigir | | "corrija a causa"; Painel de rejeições mostra "não: corrija a causa" |
| 12.N.4 | Corrigir o cadastro, regerar a NF-e e transmitir | | Permitido; o painel mostra "XML corrigido" |

### 12.O — IJP Intelligence e campos das telas IJP One

A carga deixa dois compromissos (medição vencida → entrega dependente), um risco detectado, uma promessa CTP e um
passaporte digital.

| # | Caminho | Passo | Resultado esperado |
|---|---|---|---|
| 12.O.1 | IJP Intelligence → Compromissos | Novo compromisso com "entregar o mais rápido possível" | Recusa: promessa vaga |
| 12.O.2 | | Dependência que fecha ciclo | Recusa |
| 12.O.3 | | Iniciar a entrega com a medição aberta | Fica BLOQUEADO |
| 12.O.4 | | Baselinar e reprogramar sem evidência | Recusa; com evidência o prazo original fica intacto |
| 12.O.5 | Simulador de impactos | Atrasar a medição 10 dias | Entrega e instalação aparecem atingidas; nada muda nos compromissos |
| 12.O.6 | Radar de riscos | Detectar agora duas vezes | Segunda vez não duplica; encerrar exige evidência |
| 12.O.7 | Promessa ATP/CTP | Quantidade acima do estoque sem OC confirmada | Sem data firme; aprovar recusa; mostra alternativas |
| 12.O.8 | Configurador | Acabamento de outra coleção / motor sem controle | Erros por opção com sugestão; preço manual recusado; fechar grava o hash |
| 12.O.9 | Passaporte digital | Abrir o link público | Mostra produto, variante e manual; não mostra fornecedor, pedido nem NF |
| 12.O.10 | Integrações → Identidade entre sistemas | Confirmar vínculo com critério "nome similar" | Recusa |
| 12.O.11 | Fiscal → Regras fiscais: escopo, testes e publicação | Publicar sem executar casos / com caso falhando | Recusa; regra publicada não é editada |
| 12.O.12 | Corporativo → Perfil da filial | Nova vigência de regime anterior à atual | Recusa |
| 12.O.13 | Financeiro → Bloqueio de pagamento | Bloquear e tentar baixar; liberar com quem bloqueou | Baixa recusada; liberação só por outra pessoa |
| 12.O.14 | BI → Catálogo de indicadores | Alterar a fórmula de um indicador catalogado | Versão da fórmula sobe e a anterior fica no histórico |

<!-- ROTEIRO-NOVOS: fases dos módulos integrados no fechamento (segurança/identidades, administração técnica,
comercial/CRM, contratos, portais, BI, estoque/WMS, patrimônio, manutenção, qualidade, produção, projetos) -->

---

## Fase final — Conferência

| # | Passo | Resultado esperado |
|---|---|---|
| F.1 | Atlas do ERP → Telas e campos | Contagem subiu em relação à Fase 0 |
| F.2 | Segurança → Auditoria | Toda ação do roteiro está registrada com usuário e horário |
| F.3 | Aprovações → Rotinas agendadas → Execuções | Nenhuma rotina com erro |
| F.4 | Contábil → Balancete | Soma zero (partidas dobradas) depois de tudo |
