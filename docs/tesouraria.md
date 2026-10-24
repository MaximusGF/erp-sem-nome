# Tesouraria

Arquivos em `backend/app/modules/tesouraria`:

- `calculos.py`: cálculos puros (IR, IOF, deságio, índices);
- `service.py`: as operações;
- `router.py`: as rotas, em `/api/tesouraria`.

O módulo usa os títulos, as baixas e os movimentos do Financeiro e lança na Contabilidade por
`contabil.service.lancar`. Menu: **Tesouraria**.

| Tela | Rotas | Permissão |
|---|---|---|
| Posição e fluxo projetado | `GET /intradia`, `GET /fluxo-projetado` | `TES_POSICAO` |
| Aplicações financeiras | `/aplicacoes`, `/{id}/rendimento`, `/{id}/simular-resgate`, `/{id}/resgatar` | `TES_APLICACOES` |
| Câmbio e variação cambial | `/titulos/{id}/moeda`, `/cambio/titulos`, `/cambio/ajuste-mensal`, `/cambio/contratos`, `/{id}/liquidar` | `TES_CAMBIO` |
| Cessão e antecipação | `/recebiveis/simular`, `/recebiveis`, `/recebiveis/itens/{id}/liquidar`, `/recomprar` | `TES_RECEBIVEIS` |
| Intercompany e pooling | `/intercompany/pagar`, `/pooling`, `/pooling/{id}/executar` | `TES_INTERCOMPANY` |
| Garantias | `/garantias`, `/garantias/vencendo` | `TES_GARANTIAS` |
| Fechamento financeiro | `/fechamento/checklist`, `/fechamentos`, `/{id}/reabrir`, `/fechamento-diario/{conta}` | `TES_FECHAMENTO` |
| Índices, pós-fixado e reajuste | `/indices`, `/indices/importar`, `/indices/{codigo}/bcb`, `/emprestimos/{id}/pos-fixado`, `/corrigir`, `/recorrentes/{id}/reajuste`, `/agenda` | `TES_INDICES` |
| Régua de cobrança | `/reguas`, `/reguas/executar`, `/reguas/fila-manual` | `TES_REGUA` |

Parâmetros contábeis opcionais, configurados em Contábil → Parâmetros de integração. Sem eles, o sistema usa a conta
genérica da última coluna.

| Chave | Uso | Sem a chave, usa |
|---|---|---|
| `RENDIMENTOS_APLICACOES` | Rendimento das aplicações | `JUROS_RECEBIDOS` |
| `DESPESA_IOF` | IOF do resgate e do câmbio | `JUROS_PAGOS` |
| `IRRF_A_COMPENSAR` | IR retido no resgate | `JUROS_PAGOS` |
| `VARIACAO_CAMBIAL_ATIVA` | Ganho de variação cambial | `JUROS_RECEBIDOS` |
| `VARIACAO_CAMBIAL_PASSIVA` | Perda de variação cambial | `JUROS_PAGOS` |
| `DESAGIO_RECEBIVEIS` | Deságio de cessão e antecipação | `JUROS_PAGOS` |

## Regras

- **Índices:** guardam a variação mensal (%) de CDI, SELIC, IPCA, IGP-M, INPC, TR, poupança ou um índice próprio.
  - Entram por digitação, arquivo ("AAAA-MM;percentual") ou direto do Bacen (API pública SGS, sem credencial).
- **Empréstimo pós-fixado:** a configuração monta o cronograma (amortização, juros e valor de cada parcela).
  - A correção do mês aplica `índice × percentual do índice` ao saldo das parcelas que vencem depois da
    competência, recalcula essas parcelas e reajusta os títulos com uma versão nova, refazendo a provisão.
  - Cada competência é corrigida uma vez. Parcela futura com pagamento parcial impede a correção.
- **Reajuste de recorrente:** índice, mês de aniversário, adicional em pontos percentuais e piso zero.
  - Ao gerar os títulos do mês de aniversário (a partir do 12º mês), o valor é corrigido pela variação
    acumulada dos 12 meses anteriores.
  - Se faltar algum mês do índice, a geração é recusada e a mensagem diz quais competências faltam.
- **Aplicação:** sai da conta corrente para uma conta do tipo `APLICACAO`, por transferência.
  - O rendimento do mês é apropriado uma vez por competência, proporcional aos dias:
    - CDI/SELIC: índice × percentual;
    - IPCA: índice composto com o spread;
    - pré-fixado: taxa anual convertida para o mês.
  - No resgate, IOF regressivo antes de 30 dias e IR regressivo de 22,5% a 15% sobre o rendimento, exceto em
    LCI/LCA isentas. Só o líquido volta à conta corrente.
  - Aplicação sem liquidez não resgata antes do vencimento. Aplicação dada em garantia ativa não resgata.
- **Câmbio:** o título em moeda estrangeira guarda o valor na moeda e a taxa de emissão.
  - O ajuste do mês aplica a PTAX da data. A PTAX vem de Corporativo → Moedas, que agora busca a PTAX
    oficial no Bacen.
  - A diferença altera o saldo em reais e é contabilizada como variação ativa ou passiva, contra clientes ou
    fornecedores.
  - O contrato de câmbio liquida o título: ajusta pela taxa contratada e baixa. IOF e tarifa saem como
    movimento à parte.
- **Pagamento intercompany:** a coligada A paga um título a pagar da coligada B.
  - Em B, o título é baixado por substituição e nasce a dívida com A.
  - Em A, sai o dinheiro e nasce o crédito com B.
  - Os parceiros que representam as coligadas são criados pelo CNPJ da filial, se ainda não existirem.
- **Cash pooling:** concentra na conta master o que passa do saldo-alvo de cada conta e cobre as contas abaixo
  do alvo (até o saldo da master). Roda uma vez por data. Entre coligadas diferentes, usa mútuo.
- **Cessão:** os títulos saem da carteira por baixa de substituição.
  - O líquido entra no banco e o deságio (composto pelos dias até o vencimento) mais as tarifas vão para
    despesa.
  - Com coobrigação, o título cedido que o cliente não pagou pode ser recomprado: ele volta a ser nosso e nasce
    a dívida com o cessionário.
- **Antecipação (desconto):** os títulos continuam na carteira. Entra o líquido e nasce a dívida com o banco
  pelo valor de face. Quando o cliente paga o banco, o recebível e a dívida se compensam, sem caixa.
- **Garantias:** prestadas ou recebidas, de vários tipos (fiança, aval, alienação, caução, CDB vinculado…).
  - Podem se vincular a empréstimo, aplicação ou contrato.
  - As que vencem em 30 dias são listadas à parte.
- **Fechamento do período:** o checklist lista as pendências da data. São bloqueantes os movimentos não
  compensados, o extrato sem conciliar e as ordens com resultado desconhecido; com pendência bloqueante, o
  fechamento exige justificativa.
  - Depois de fechado, nenhum movimento, baixa, estorno ou título manual com data até a data do fechamento é
    aceito (`financeiro.exigir_periodo_aberto`).
  - A reabertura vai do fechamento mais recente para o mais antigo, com motivo, e quem fechou não reabre.
- **Fechamento diário:** confere a conta no dia. Mostra o saldo do sistema, os movimentos não compensados e o
  extrato pendente.
  - O caixa exige o saldo contado.
  - Diferença ou pendência exige justificativa.
  - Fechado o dia, a conta trava até aquela data.
- **Posição intradia:** por conta, mostra o saldo inicial do dia, o que entrou e saiu, e o previsto.
  - O previsto soma títulos com previsão no dia, programações de pagamento e ordens bancárias agendadas.
  - Saldo projetado negativo gera alerta.
- **Fluxo projetado:** dia a dia, soma três fontes:
  - os títulos, pela previsão;
  - os pedidos aprovados ainda não faturados: a parte pendente dos itens, dividida pelos prazos da condição
    de pagamento;
  - os pagamentos recorrentes ainda não gerados.
- **Régua de cobrança:** as etapas são relativas ao vencimento (D−3, D+1, D+5…). Roda todo dia pelo agendador
  (rotina `regua_cobranca`) e cada etapa age uma vez por título.
  - Uma etapa atrasada ainda roda até 7 dias depois.
  - Cada ação registra uma ocorrência de cobrança.
  - O e-mail sai pelo SMTP configurado.
  - O bloqueio de crédito entra no cadastro do cliente.
  - Negativação e protesto (só depois do vencimento), SMS, WhatsApp, carta e ligação vão para a fila manual,
    com os dados de contato.

## Limites conhecidos

- **Negativação e protesto:** não há envio automático ao bureau nem ao cartório. Isso depende de convênio e
  credencial com o bureau ou com a CRA; a fila manual traz tudo pronto para envio.
- **SMS e WhatsApp:** dependem de um provedor contratado (ex.: o conector do WhatsApp do Grupo IJP); até lá vão
  para a fila manual.

Testes: `backend/tests/test_tesouraria.py` e, para a PTAX, `test_corporativo.py`.
