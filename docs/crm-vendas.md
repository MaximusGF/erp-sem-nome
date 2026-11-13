# Comercial, CRM e vendas

Do lead ao pós-venda, acima do motor de movimentos. O funil termina num **pedido de venda real** criado por
`movimentos.service.salvar` (crédito, preço, desconto do vendedor e impostos validados lá), e o pós-pedido age só
pelos serviços dos donos: estoque (`estoque.service`), notas e devoluções (`movimentos.service`), títulos
(`financeiro.service`), índices (`tesouraria.service`) e garantias (`servicos.service`).

Código em `backend/app/modules/comercial/`, API em `/api/crm`, telas no grupo **CRM e vendas** do menu
(`frontend/src/pages/crm.tsx`), 27 testes em `backend/tests/test_comercial_crm.py`. A Central de Formalizações
IJP (`/comercial/...`, `docs/comercial-ijp.md`) continua sendo o fluxo das vendas multimarca.

## 1. Estrutura do módulo

| Arquivo | Conteúdo |
|---|---|
| `models.py` | tabelas `crm_*` |
| `schemas.py` | entradas Pydantic |
| `service.py` | estrutura (canais, equipes, carteira), funil (leads, atividades, estágios, oportunidades) e preço (política de descontos, alçadas, orçamento com versões, simulador) |
| `operacao.py` | reserva com prazo, separação, faturamento agrupado, carga/romaneio, trocas, contratos (reajuste e renovação), garantia por item |
| `analise.py` | metas, visão de carteira, comissões (apuração, extrato, pagamento), catálogo B2B, RevOps e relatórios |
| `router.py` | rotas `/crm/...`, permissão, escopo de coligada/filial (fora dele, 404) e commit |

## 2. Telas e regras

| Atlas | Rota | O que faz | Regras principais |
|---|---|---|---|
| ERP-0181 Leads | `/crm/leads` | cadastro, atividades, qualificação, conversão | e-mail ou telefone obrigatório; lead aberto com o mesmo e-mail/documento é recusado; qualificar exige contato **realizado** e interesse ou valor; converter exige cliente cadastrado e cria a oportunidade |
| ERP-0182 Oportunidades | `/crm/oportunidades` | kanban por estágio (arrastar) | funil padrão criado na primeira consulta (Prospecção 10% … Negociação 75%, Ganha, Perdida); mover só entre estágios de trabalho; **ganhar** exige produtos e gera o pedido de venda; perder exige motivo |
| ERP-0183 Carteira | `/crm/carteira` | carteira do vendedor | um dono vigente por cliente (troca = transferência com motivo); faturamento e margem 12 meses, dias sem compra (ATENÇÃO > 60, INATIVO > 90), pipeline e orçamentos abertos |
| ERP-0184 Orçamento | `/crm/orcamentos` | orçamento interno com versões | preço pela tabela; desconto avaliado na política (livre → ENVIADO; acima do livre → EM_APROVACAO na alçada; acima do máximo → recusado); edição só em rascunho; **nova versão** a partir de enviado/recusado/em aprovação (a anterior fica SUBSTITUIDO); aceite dentro da validade; conversão só de ACEITO, em pedido de venda; reserva de estoque pelo orçamento |
| ERP-0185 Simulador | `/crm/simulador` | cenários avulsos de margem | tributos pela regra fiscal (ICMS, PIS, COFINS, DIFAL, FCP) ou alíquota informada; comissão do vendedor; custo do produto; preço zero recusado; cenário acima do máximo da política não pode ser escolhido |
| ERP-0189 Reserva | `/crm/reservas` | reserva comercial com prazo | validade de até 30 dias; até 2 prorrogações; expira sozinha; quantidade ≤ disponível (ver seção 4); consumida pela nota do mesmo cliente; reserva do orçamento passa para o pedido na conversão e é consumida no faturamento |
| ERP-0190 Separação | `/crm/separacao` | picking do pedido aprovado | uma separação ativa por pedido; separado ≤ pedido e ≤ disponível no local; a menor exige divergência; **conferente diferente do separador**; fatura só o conferido (`movimentos.atender`) |
| ERP-0191 Faturamento | `/crm/faturamento` | vários pedidos numa nota | mesmo cliente, condição, tipo, local e modalidade de frete; pedidos aprovados; cancelar a nota devolve o saldo a **todos** os pedidos |
| ERP-0192 Expedição | `/crm/expedicao` | carga e romaneio | só notas de venda concluídas; nota em uma carga ativa por vez; peso ≤ capacidade do veículo; expedir exige veículo, motorista e volumes conferidos = volumes; entrega por nota com recebedor |
| ERP-0193 Trocas | `/crm/trocas` | troca com nova entrega | até 30 dias da emissão; quantidade ≤ faturado − devolvido − em outras trocas; aprovação antes de executar; executar = devolução da nota (crédito ao cliente pelo financeiro) + pedido e nota nova |
| ERP-0195 Contratos | `/crm/contratos` | reajuste e renovação | reajuste só a partir da data devida e dentro da vigência; índice acumulado da Tesouraria (IPCA/IGPM/INPC), fixo, ou manual com justificativa; renovação na janela do aviso prévio gera nova versão (anterior RENOVADO); renovação automática dos vencidos |
| ERP-0196 Pós-venda e garantia | `/crm/garantias` | garantia por item da nota | política por produto ou grupo (prazo, base EMISSÃO ou ENTREGA, cobertura); sem política, garantia legal de 90 dias; não gera duas vezes; acionamento registra ocorrência na garantia de Serviços |

### Itens de caderno

| Item | Rota | Regras |
|---|---|---|
| Política de descontos com alçada | `/crm/politicas-desconto` | escopo produto > grupo > canal > geral, vigência sem sobreposição; livre = mín(política, máximo do vendedor); alçadas com limite crescente por nível; margem abaixo da mínima pede o último nível; aprovador do nível (ou admin) aprova |
| Metas de vendas | `/crm/metas` | vendedor **ou** equipe; faturamento, margem, pedidos ou novos clientes; realizado pelas notas menos devoluções; projeção linear no mês; meta repetida é recusada |
| Extrato e pagamento de comissão | `/crm/comissoes` | apuração por competência: notas × % do vendedor, devoluções negativas, comissões apuradas na Central de Formalizações; reapurar não duplica; nota cancelada estorna o que está a pagar; pagamento de um beneficiário, saldo positivo, favorecido fornecedor → título a pagar origem `COMISSAO`; cancelamento só sem baixa |
| Catálogo B2B | `/crm/catalogo-b2b` | publicar exige item ativo com preço, condição e cliente habilitado; vitrine com disponível; pedido respeita mínimo, múltiplo e pedido mínimo e vira pedido de venda |
| RevOps e relatórios | `/crm/revops` | funil, conversão de leads e orçamentos, taxa de ganho, ciclo, ticket, pipeline ponderado, previsão no período, cobertura da meta; margem consolidada das vendas e das formalizações por marca; relatórios por vendedor, cliente, produto e curva ABC; período até 366 dias |
| Equipes e canais | `/crm/equipes` | vendedor em uma equipe ativa por vez; um líder por equipe |

## 3. Tabelas (todas novas)

`crm_canais`, `crm_equipes`, `crm_equipe_membros`, `crm_carteiras`, `crm_eventos`, `crm_leads`, `crm_atividades`,
`crm_estagios`, `crm_oportunidades`, `crm_oportunidade_produtos`, `crm_politicas_desconto`, `crm_alcadas_desconto`,
`crm_orcamentos`, `crm_orcamento_itens`, `crm_simulacoes`, `crm_simulacao_cenarios`, `crm_metas`, `crm_reservas`,
`crm_separacoes`, `crm_separacao_itens`, `crm_faturamentos`, `crm_cargas`, `crm_carga_notas`, `crm_trocas`,
`crm_troca_itens`, `crm_contratos`, `crm_contrato_reajustes`, `crm_politicas_garantia`, `crm_garantias_item`,
`crm_comissoes`, `crm_comissao_pagamentos`, `crm_catalogos`, `crm_catalogo_itens`, `crm_catalogo_clientes`,
`crm_pedidos_b2b`.

Nenhuma coluna nova em tabela existente. `movimentos.service` ganhou `atender_agrupado` e o cancelamento de nota
passou a devolver o saldo a cada item de origem (antes, só aos itens do primeiro pedido) — comportamento igual
para notas de um pedido só.

## 4. Disponível

`operacao.disponibilidade` usa `estoque.service.disponivel_a_prometer(db, produto_id, local_id)` quando o
estoque o oferece (o campo `disponivel` dele já desconta o reservado e o bloqueado do próprio estoque) e, sem
ele, o saldo físico (`quantidade_disponivel`). Do resultado desconta as reservas comerciais vigentes. A chamada é
opcional (`getattr`), então o módulo funciona antes e depois do merge do estoque.

## 5. Permissões

`CRM_EQUIPES`, `CRM_CARTEIRA`, `CRM_LEADS` (+converter), `CRM_OPORTUNIDADES` (+converter), `CRM_DESCONTOS`,
`CRM_ORCAMENTOS` (+enviar, aprovar, converter, cancelar), `CRM_SIMULADOR`, `CRM_METAS`, `CRM_RESERVAS` (+cancelar),
`CRM_SEPARACAO` (+conferir, faturar, cancelar), `CRM_FATURAMENTO` (consultar, faturar), `CRM_EXPEDICAO` (+expedir,
cancelar), `CRM_TROCAS` (+aprovar, executar, cancelar), `CRM_CONTRATOS` (+reajustar, renovar, cancelar),
`CRM_GARANTIAS`, `CRM_COMISSOES` (consultar, incluir, pagar, cancelar), `CRM_CATALOGO` (+publicar), `CRM_REVOPS`.
Ações que criam ou faturam documentos também exigem `MOV_VENDA` (incluir, faturar, devolver).

## 6. Lacunas conhecidas

1. **Reserva não bloqueia o saldo no estoque.** A reserva comercial é descontada no disponível do comercial
   (orçamento, separação, catálogo), mas uma saída feita direto pelo estoque não a enxerga. O bloqueio físico é do
   estoque (Claude 2); quando houver um serviço de reserva lá, `criar_reserva` deve chamá-lo.
2. **Separação não movimenta endereço/WMS.** O picking registra quantidades e conferência; endereçamento,
   onda de separação e etiqueta de volume ficam com o WMS do estoque.
3. **Expedição comercial é paralela à logística.** A carga daqui não abre ordem de transporte em `/logistica`
   (módulo do Claude 2); frete, roteirização e CT-e seguem lá.
4. **Lead não cria cliente.** A conversão exige o cliente já cadastrado (cadastro com validação fiscal fica em
   Cadastros).
5. **Desconto aprovado por alçada acima do máximo do vendedor** vai para o pedido embutido no preço (desconto 0),
   porque o pedido recusa desconto acima do limite do vendedor; a observação do pedido registra a alçada.
6. **Comissão por vendedor** usa o percentual único do cadastro (`vendedores.comissao_percentual`); faixas por
   produto, meta ou margem não existem. O pagamento exige um favorecido cadastrado como fornecedor.
7. **Contrato recorrente com faturamento mensal** (geração de títulos/NFS-e por competência) é do domínio
   Contratos e jurídico; aqui o contrato tem valor, reajuste e renovação.
8. **Catálogo B2B sem portal.** Vitrine e pedido são feitos pelo usuário interno em nome do cliente; o acesso do
   próprio cliente vem com o Portal do cliente.
9. **Previsão** do RevOps é o pipeline ponderado pela probabilidade do estágio; não há modelo estatístico.

## V10 (pacote C)

**Para o usuário**
- **Preço de tabela sempre do servidor (AUT-007).** O preço enviado no orçamento é ignorado; ao aceitar e ao converter o sistema confere o preço vigente e a alçada. Preço mudou: gere nova versão.
- **Configuração do configurador no orçamento (V10-COM-02).** No orçamento em rascunho, "Levar configuração" traz a configuração FECHADA como item (quantidade 1, preço e custo da regra, hash do snapshot e memória de cálculo). Alterar a regra depois não muda o orçamento. Regra com vigência (`vigencia_inicio`/`vigencia_fim`) recusa o cálculo fora do prazo.
- **Formalizar (AUT-008).** Orçamento ACEITO ganha "Formalizar": cria o rascunho na Central de Formalizações com os itens e preços da versão aceita, travada por hash. A mesma versão não formaliza duas vezes; versão nova exige nova formalização. Alçadas e conferência da Central continuam valendo.
- **Contato novo (V10-COM-01).** Ao salvar o lead sem cliente, o sistema procura o parceiro por documento, e-mail ou telefone, vincula o cliente e usa o vendedor da carteira vigente. Vendedor diferente do da carteira gera `avisos` no lead. Titular com consentimento LGPD revogado não recebe atividade de LIGACAO/EMAIL/WHATSAPP. `GET /crm/leads/sugestao-cliente`.
- **Ficha do arquiteto (V10-COM-05).** `GET/PUT /crm/arquitetos/{parceiro}/ficha` (obras, visitas, preferências, próximo contato; aviso quando vencido) e `POST /crm/arquitetos/{parceiro}/visitas` (visita repetida no mesmo dia é recusada). Preferências só com autorização do parceiro e só visíveis a quem tem o parceiro na carteira.
- **Lead de marketing (AUT-006/036, F06/F07).** Lead qualificado de campanha/evento vira lead no CRM com `campanha_id`/`evento_id` e consultor distribuído (menos leads abertos); visita de showroom com cliente vira oportunidade.

**Para dev**: reações em `comercial/reacoes.py`; `formalizacao/do_crm.py`; `service.sugerir_cliente/distribuir_lead/ficha_arquiteto`; colunas novas declaradas nos modelos (`crm_orcamento_itens.configuracao_id/hash_configuracao/memoria_calculo`, `crm_leads.campanha_id/evento_id`, `cml_formalizacoes.orcamento_crm_id/hash_orcamento`, `int_regras_configurador.vigencia_*`); tabela nova `crm_fichas_arquiteto`. Testes: `tests/test_v10_C_orcamento.py`.
