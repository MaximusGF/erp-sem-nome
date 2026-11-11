# V10 — execução do pacote A (suprimento)

Branch `v10-a`. Itens do CSV não listados abaixo: NÃO FEITO (parada por limite de uso, em estado consistente).

| id | situação | o que mudou | arquivos | testes | commit |
|---|---|---|---|---|---|
| AUT-025 | FEITO | reserva comercial entra no disponível; reservar trava saldo | ver commit | agente anterior | 17785fb |
| AUT-009, F13 | FEITO | reprogramar OC recalcula promessas e avisa | ver commit | agente anterior | 808f75f |
| AUT-020, F05 | FEITO | scorecard mensal, indicador de resposta, reavaliação periódica | ver commit | agente anterior | 43cbe03 |
| AUT-018 | FEITO | SLA de confirmação da OC, cobrança diária, proposta de nova data aceita/recusada pelo comprador | `compras/confirmacao_v10.py`, `agendador.py`, `main.py` | `test_v10_A_confirmacao_oc.py` (2) | 7803fd6 |
| AUT-016 | FEITO | reposição diária automática com teto de valor; `requisicoes.origem` para rastreio inverso (também na geração manual) | `estoque/reposicao_v10.py`, `estoque/controle.py`, `compras/models.py`, `agendador.py`, `main.py` | `test_v10_A_reposicao_auto.py` (2) | ver git log |
| AUT-021, AUT-022, AUT-023, AUT-024, V10-CPR-01/03/04/05, V10-EST-01..05, V10-LOG-01/02, V10-SUP-04, F21 | NÃO FEITO | não iniciados (limite de uso) | | | |

Sem dependência externa nos itens feitos. Sem tela nova (APIs prontas; a tela de reposição pode consumir `/estoque/reposicao/automatica`).
