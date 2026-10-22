# Financeiro — gestão complementar

Módulo `backend/app/modules/financeiro_gestao`. Cobre as telas do Atlas ERP-0096, 0105, 0112, 0113, 0114 e
0115. Não tem tabela de saldo própria: tudo que mexe em dinheiro passa pelo `financeiro.service` (título,
baixa, compensação de adiantamento, movimento do extrato). Este módulo decide **quando** e **quanto**.

| Tela | Rota (API) | Menu |
|---|---|---|
| Programação de pagamentos | `/api/financeiro/programacoes` | Financeiro → Programação de pagamentos |
| Cobrança e inadimplência | `/api/financeiro/cobranca/*` | Financeiro → Cobrança e inadimplência |
| Aging | `/api/financeiro/aging` | Financeiro → Aging |
| Pagamentos recorrentes | `/api/financeiro/recorrentes` | Financeiro → Pagamentos recorrentes |
| Empréstimos e financiamentos | `/api/financeiro/emprestimos` | Financeiro → Empréstimos e financiamentos |
| Prestação de contas | `/api/financeiro/prestacoes` | Financeiro → Prestação de contas |

Permissões: `FIN_PROGRAMACAO`, `FIN_COBRANCA`, `FIN_RECORRENTES`, `FIN_EMPRESTIMOS`, `FIN_PRESTACAO` (aging usa
`FIN_TITULOS`).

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
