# Financeiro — gestão complementar

Módulo `backend/app/modules/financeiro_gestao`. Cobre as telas do Atlas ERP-0092, 0096, 0098, 0100 a 0105,
0109 e 0112 a 0115. Não tem tabela de saldo própria: tudo que mexe em dinheiro passa pelo `financeiro.service` (título,
baixa, compensação de adiantamento, movimento do extrato). Este módulo decide **quando** e **quanto**.

| Tela | Rota (API) | Menu |
|---|---|---|
| Programação de pagamentos | `/api/financeiro/programacoes` | Financeiro → Programação de pagamentos |
| Cobrança e inadimplência | `/api/financeiro/cobranca/*` | Financeiro → Cobrança e inadimplência |
| Aging | `/api/financeiro/aging` | Financeiro → Aging |
| Pagamentos recorrentes | `/api/financeiro/recorrentes` | Financeiro → Pagamentos recorrentes |
| Empréstimos e financiamentos | `/api/financeiro/emprestimos` | Financeiro → Empréstimos e financiamentos |
| Prestação de contas | `/api/financeiro/prestacoes` | Financeiro → Prestação de contas |
| Painel financeiro | `/api/financeiro/painel` | Financeiro → Painel financeiro |
| Encontro de contas | `/api/financeiro/encontros` | Financeiro → Encontro de contas |
| Baixa com alocação | `/api/financeiro/alocacoes` | Financeiro → Baixa com alocação |
| Adiantamentos | `/api/financeiro/adiantamentos` | Financeiro → Adiantamentos |
| Renegociação | `/api/financeiro/renegociacoes/simular` + `/api/financeiro/acordos` | Financeiro → Renegociação |
| Caixa e tesouraria | `/api/financeiro/caixa/*` | Financeiro → Caixa e tesouraria |
| Aprovações financeiras | `/api/financeiro/aprovacoes` | Financeiro → Aprovações financeiras |

Permissões: `FIN_PROGRAMACAO`, `FIN_COBRANCA`, `FIN_RECORRENTES`, `FIN_EMPRESTIMOS`, `FIN_PRESTACAO` e
`FIN_APROVACOES`. Aging, encontro, alocação, adiantamentos, renegociação e painel usam `FIN_TITULOS`; caixa usa
`FIN_EXTRATO`.

## Regras

**Programação de pagamentos**
- Só título a pagar pendente, de fornecedor não bloqueado, em data não passada.
- A soma das programações ativas de um título nunca passa do saldo.
- Reprogramar cria uma nova versão; a anterior fica `SUBSTITUIDA` e aponta para a nova.
- Programar não paga. A execução (`/executar` ou `/executar-do-dia`) confere o título de novo: se foi pago,
  cancelado ou teve o saldo reduzido, a programação volta rejeitada com o motivo e as outras seguem.
- A agenda mostra o total por dia, ordenado por prioridade (1 = paga primeiro).

**Cobrança**
- Ocorrências só em título a receber pendente. Promessa exige valor e data. Protesto e negativação só em
  título vencido.
- A carteira lista vencidos com saldo atualizado (juros e multa do título), última ação, próxima ação e
  promessa quebrada.

**Aging**
- Faixas: a vencer, 1–30, 31–60, 61–90, 91–180, acima de 180 dias, por parceiro e no total.
- `pdd=0;5;10;30;50;100` calcula a provisão para perdas por faixa. Os percentuais são política da empresa.

**Recorrentes**
- Gera um título por competência (`AAAA-MM`). Gerar de novo não duplica.
- Periodicidade mensal a anual, contada a partir do mês de início.
- Vencimento em fim de semana ou feriado (nacional ou cadastrado no RH) posterga, antecipa ou mantém.
- Título gerado só se altera ou cancela pela recorrência.
- Lacuna: o indexador é só informativo. O reajuste do valor ainda é manual.

**Empréstimos**
- Simulação sem gravar. Price (parcela constante) ou SAC (amortização constante). A última parcela absorve o
  arredondamento.
- Cada parcela vira título a pagar `EMP/<contrato>`, com amortização e juros no histórico. O principal
  entra no extrato da conta informada.
- O mesmo contrato do mesmo credor não entra duas vezes. Cancelar só sem parcela paga: cancela as parcelas e
  lança o estorno da entrada.
- Lacuna: índice pós-fixado é informativo e não recalcula as parcelas.

**Prestação de contas**
- Abre sobre um adiantamento a pagar já pago, uma por vez. Cada despesa exige comprovante.
- Quem presta contas não aprova nem reprova a própria prestação.
- Na aprovação as despesas viram um título `PC/<id>` compensado com o adiantamento:
  - gasto menor deixa saldo a devolver; a devolução entra no extrato e consome o resto do adiantamento;
  - gasto maior deixa o título em aberto pela diferença (reembolso ao responsável).

**Encontro de contas**
- Título a receber × título a pagar do **mesmo parceiro**, mesma coligada, ambos pendentes.
- Gera duas baixas `ENCONTRO` sem caixa. Contábil: débito fornecedores, crédito clientes.
- As duas pontas só se estornam juntas, pelo encontro.

**Baixa com alocação**
- Um valor distribuído entre títulos do mesmo parceiro, do vencimento mais antigo para o mais novo.
- Juros e multa do atraso entram junto. O pagamento parcial leva encargos proporcionais.
- Um único lançamento no extrato.
- Valor maior que a dívida é recusado: a sobra precisa virar adiantamento antes.

**Adiantamentos**
- A lista mostra o saldo não alocado: pago menos o já compensado com títulos.
- Devolução: um título-espelho `DEV` é compensado com o adiantamento e o dinheiro entra (fornecedor devolveu)
  ou sai (empresa devolveu ao cliente) do extrato.

**Renegociação**
- A simulação não grava. Mostra saldo, encargos do atraso (opcional), desconto, juros do parcelamento (Price)
  e as parcelas.
- O corpo `acordo_in` vai direto para `POST /financeiro/acordos` ou para a aprovação.

**Caixa**
- Suprimento e sangria só em conta tipo CAIXA. A sangria não passa do saldo do caixa.
- Fechamento por operador no dia: entradas, saídas, suprimentos e sangrias.

**Aprovações financeiras**
- Parâmetros do financeiro: `aprova_estorno`, `aprova_acordo` e `aprova_baixa_lote`. Ligados, a rota direta
  recusa a operação e ela só sai por solicitação.
- Com processo de workflow ativo (`FIN_ESTORNO`, `FIN_ACORDO`, `FIN_BAIXA_LOTE`), valem as alçadas. Sem
  processo, outro usuário com `FIN_APROVACOES/aprovar` aprova.
- Quem pede nunca aprova o próprio pedido.
- A operação roda na execução exatamente como foi pedida, com as validações do momento.

## V10

Pacote E. Título em disputa sai da régua e fica sem juros e multa até a decisão; a fila manual de cobrança é ordenada por prioridade (V10-FIN-04, AUT-048). Conciliação bancária automática só aceita candidato único (AUT-046). Código: `tesouraria/disputa.py`, `bancario/conciliacao.py`.
