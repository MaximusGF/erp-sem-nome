# Fluxo de caixa diário

Onde fica: **Financeiro › Caixa e bancos › Fluxo de caixa diário**. Substitui a planilha diária de pagamentos
(uma aba por dia). Tudo o que é decidido aqui vira baixa, lançamento ou transferência no financeiro — não existe
dinheiro paralelo.

## Quem faz o quê (permissão `FIN_FLUXO_DIARIO`, por empresa)

| Quem | Ações |
|---|---|
| Equipe do financeiro (`consultar`, `incluir`, `alterar`) | Monta o dia, inclui pagamento ainda não lançado, escolhe a conta, conversa |
| Diretor financeiro (`aprovar`) | Autoriza, paga, adia, retira, transfere e fecha o dia |

## O dia, passo a passo

1. **Montar o dia**: traz todos os títulos a pagar que vencem até a data (os atrasados aparecem marcados) e os
   previstos para ela. "Atualizar títulos" traz os que entraram depois, sem duplicar.
2. **A grade**: categorias (naturezas financeiras) nas linhas, empresas nas colunas. Clique na célula para ver os
   pagamentos dela. Célula com borda vermelha tem atraso; verde, já está tudo pago.
3. **Pagamento ainda não lançado** (boleto que chegou hoje): inclua com empresa/filial, categoria, fornecedor, valor
   e conta. Quando o diretor paga, ele vira título a pagar e baixa — nada pago fica fora do financeiro.
4. **Autorizar e pagar**: o diretor autoriza o que sai hoje e paga. O pagamento de um título é a baixa normal na
   conta escolhida. Se a conta for de outra empresa do grupo, o sistema registra o pagamento entre coligadas (nasce
   a dívida entre elas).
5. **Adiar ou retirar**: adiar pede a nova data e o motivo; o pagamento não lançado reaparece no dia escolhido, o
   título volta sozinho enquanto estiver em aberto.
6. **Transferência**: na mesma empresa, é a transferência bancária. Entre empresas, escolha o que está sendo feito:
   - **Movimentação de caixa** — só move o dinheiro; cada empresa lança contra a conta contábil de transferências
     entre coligadas (parâmetro contábil `TRANSFERENCIAS_COLIGADAS`, a cadastrar em cada empresa);
   - **Empréstimo entre coligadas** — além do dinheiro, nasce o a receber na empresa que empresta e o a pagar na
     que recebe (mútuo), eliminados na consolidação.
7. **Conversa do dia**: a equipe e o diretor combinam o fluxo ali; `@email` avisa a pessoa.
8. **Fechar o dia**: só com todos os autorizados pagos ou adiados. O fechamento grava o histórico (quanto foi pago,
   por empresa, filial, categoria e conta; as transferências; os saldos) e o dia não muda mais.
9. **Histórico**: lista os dias com o valor pago, transferências e o que ficou em aberto; clique para abrir o dia.

"Copiar de outro dia" traz os pagamentos não lançados de um dia anterior como sugestão. A exportação para o TOTVS da
planilha antiga não existe mais: empresas, filiais, categorias e contas vêm dos cadastros do ERP.

Técnico: módulo `backend/app/modules/fluxo_diario` (tabelas `fg_fluxo_dias`, `fg_fluxo_itens`, `fg_fluxo_mensagens`),
API `/api/financeiro/fluxo-diario`, tela `frontend/src/pages/fluxo_diario.tsx`, testes `tests/test_fluxo_diario.py`.
