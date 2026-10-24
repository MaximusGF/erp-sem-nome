# Contabilidade avançada: dimensões, eventos de baixa, receita (CPC 47), espelhos intercompany e drill-down

Arquivos em `backend/app/modules/contabil`:

| Arquivo | Conteúdo |
|---|---|
| `avancado.py` | Regras |
| `avancado_router.py` | Rotas, em `/api/contabil` |
| `avancado_models.py` | Tabelas |

Pontos de integração:

- `contabil.service.lancar` valida e grava as dimensões de cada partida.
- `financeiro.service._contabilizar_baixa` usa os eventos de baixa.
- `contabil.gestao.consolidar` usa os espelhos gerados para a data.

Menu: Contábil.

## Dimensões de análise — permissão `CTB_DIMENSOES`

- **Para que servem:** eixos além do centro de custo (projeto, unidade de negócio, canal, contrato), cada um com os
  seus valores.
- **Na partida:** cada partida do lançamento pode levar um valor por dimensão. No lançamento manual, a dimensão
  aparece como coluna da partida.
- **Validação:**
  - o valor tem de pertencer à dimensão e à coligada, e estar ativo;
  - dimensão obrigatória: as contas cujo código começa pelos prefixos de "obrigatória em" não aceitam partida sem
    ela, valha para lançamento manual ou automático.
- **Saldos:** por valor da dimensão no período, com o detalhe por conta e a linha "(sem a dimensão)". O filtro por
  prefixo de conta é opcional.

## Eventos de baixa e encargos — permissão `CTB_PARAMETROS`

- **O que definem:** a conta de cada parte da baixa — principal, juros, multa e desconto — por tipo de título
  (receber/pagar), natureza financeira e forma de pagamento, com centro de custo e histórico próprios. O histórico
  aceita `{verbo} {titulo} {parceiro} {campo}`.
- **Escolha:** o evento mais específico vence: natureza + forma, depois natureza, depois forma, depois o geral.
- **Sem evento:** valem os parâmetros contábeis, como antes (JUROS_RECEBIDOS/PAGOS e DESCONTOS_CONCEDIDOS/OBTIDOS),
  e a multa vai junto com os juros.
- **Com evento de MULTA:** a multa ganha partida própria.

## Reconhecimento de receita (CPC 47) — permissão `CTB_RECEITAS`

- **Contrato:**
  - cliente, valor, conta de receita, conta de **passivo de contrato** e, opcionalmente, conta de **ativo de
    contrato** (receita reconhecida antes da fatura);
  - as **obrigações de desempenho**, cada uma com o preço de venda isolado.
- **Alocação:** o preço do contrato é rateado pelas obrigações na proporção do preço isolado. O arredondamento vai
  na última.
- **Métodos:**
  - LINEAR: ao longo do tempo, pro rata dia entre início e fim;
  - PERCENTUAL: pelo percentual concluído informado. Se o percentual baixa, a receita é estornada;
  - PONTO: tudo na data da entrega.
- **Faturamento:**
  - gera o título a receber (origem `CONTRATO_RECEITA`, baixado contra Clientes);
  - lança D Clientes;
  - credita primeiro o ativo de contrato (receita já reconhecida e não faturada) e, o resto, o passivo de
    contrato.
- **Reconhecimento:**
  - debita o passivo de contrato (o que já foi faturado) e, o excedente, o ativo de contrato;
  - credita a receita, com o centro de custo do contrato;
  - sem conta de ativo de contrato, a receita antes da fatura é recusada.
- **Reconhecer competência:** processa todos os contratos ativos até o fim do mês. O contrato com problema vai
  para a lista de falhas e não trava os outros.
- **Encerramento:** o contrato fica CONCLUIDO quando está todo faturado e reconhecido. Só se cancela sem
  faturamento nem receita.

## Espelhos intercompany — Contábil → Espelhos intercompany

- **Geração:** para as coligadas e a data-base, casa o saldo a receber da credora (títulos em aberto contra o CNPJ de
  filial da outra) com o a pagar da devedora.
- **Eliminação:** o menor valor elimina os dois lados juntos (Clientes da credora e Fornecedores da devedora).
- **Diferença:** o que sobra (nota em trânsito, título lançado de um lado só) fica DIVERGENTE, com os títulos de
  cada lado, e pode ser justificado.
- **Consolidação:** com espelhos gerados para a data, a consolidação usa os pares casados (origem `ESPELHO`) em vez da
  eliminação título a título. Gerar de novo substitui os espelhos da data.

## Drill-down do balancete

- **Navegação:**
  - Conta sintética: lista as analíticas, com saldo anterior e final.
  - Conta analítica: lista os lançamentos do período com saldo acumulado, dimensões e contrapartidas.
- **Documento de origem:** cada lançamento mostra o documento que o gerou:
  - movimento, com link para o movimento;
  - título ou baixa, que abre a ficha do título;
  - contrato de receita, provisão, lote, folha, acordo ou movimento bancário.
- **Rotas:**
  - `GET /contabil/drill?conta_id&inicio&fim`;
  - `GET /contabil/lancamentos/{id}/origem`.

Testes: `backend/tests/test_contabil_avancado.py`.
