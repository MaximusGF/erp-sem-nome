# V10 — execução do pacote A (suprimento)

Branch `v10-a`. V10-LOG-01, V10-LOG-02 e V10-SUP-04 foram reatribuídos ao worktree `v10-a2` (fora deste documento).

| id | situação | o que mudou | arquivos | testes | commit |
|---|---|---|---|---|---|
| AUT-025 | FEITO | reserva comercial entra no disponível; reservar trava saldo | `estoque/nucleo.py`, `estoque/service.py`, `estoque/wms.py`, `comercial/operacao.py` | `test_v10_A_reserva_comercial.py` | 17785fb |
| AUT-009, F13 | FEITO | reprogramar OC recalcula promessas em proposta e avisa | `compras/execucao.py`, `compras/reacoes.py`, `inteligencia/reacoes.py` | `test_v10_A_eta_promessas.py` | 808f75f |
| AUT-020, F05 | FEITO | scorecard mensal, indicador de resposta, reavaliação periódica | `compras/rotinas_v10.py`, `fornecedor_ciclo.py`, `gestao.py`, `agendador.py` | `test_v10_A_fornecedores.py` | 43cbe03 |
| AUT-018 | FEITO | SLA de confirmação da OC, cobrança diária, proposta de data | `compras/confirmacao_v10.py` | `test_v10_A_confirmacao_oc.py` | 7803fd6 |
| AUT-016 | FEITO | reposição diária automática com teto; `requisicoes.origem` | `estoque/reposicao_v10.py`, `estoque/controle.py` | `test_v10_A_reposicao_auto.py` | a00add4 |
| V10-EST-02, AUT-022 | FEITO | classe de armazenagem x classes do endereço, sequência de rota, confirmação por leitura, movimentação dirigida | `estoque/enderecamento_v10.py`, `leitura_v10.py`, `nucleo.py`, `models_wms.py` | `test_v10_A_enderecamento.py` (3) | 0aba7f1 |
| AUT-023, V10-EST-03 | FEITO | inventário cíclico semanal por risco; conferência de movimentos pós-congelamento | `estoque/inventario_ciclico_v10.py`, `agendador.py` | `test_v10_A_inventario_ciclico.py` (3) | e32671b |
| AUT-021, V10-EST-01, F21 | PARCIAL | bipagem GTIN/volume na conferência cega (sem dobro, lote misto), entrada prevista do ASN por volume, evento `stock.receipt.accepted` + aviso ao solicitante. Falta: agenda de doca e recebimento provisório sem NF; tela com câmera | `estoque/recebimento_v10.py`, `compras/reacoes.py`, `compras/execucao.py` | `test_v10_A_recebimento.py` (3) | 3a88e73 |
| V10-CPR-04 | FEITO | estado PILOTO com teto e nº de OCs; conclusão exige scorecard publicado | `compras/piloto_v10.py`, `fornecedor_ciclo.py`, `service.py` | `test_v10_A_piloto_fornecedor.py` | c871b9e |
| V10-CPR-01 | FEITO | `criteria_version` na RFQ, invalida propostas e reconvida; plano/revisão vencida da categoria | `compras/sourcing_v10.py`, `models_p2p.py` | `test_v10_A_rfq_criterios.py` (2) | c871b9e |
| V10-CPR-05 | PARCIAL | autorizar devolução com REPOSICAO cria follow-up com prazo e avisa solicitante/comprador/donos de promessas. Não recalcula ATP | `compras/devolucao_v10.py`, `execucao.py` | `test_v10_A_devolucao_reposicao.py` (2) | 9d12f3d |
| V10-CPR-03 | PARCIAL | confirmação por linha, remessas parciais, ETA com fonte (estimado não é firme), remessa pelo portal. Aviso de embarque (ASN) ainda não cria remessa sozinho | `compras/remessas_v10.py` | `test_v10_A_remessas_oc.py` | d8d7ce7 |
| V10-EST-05 | FEITO | tonalidade/calibre no lote, separação num só tom, calibre divergente bloqueia lote, amostra de showroom reserva o saldo | `estoque/tonalidade_v10.py`, `nucleo.py`, `models_wms.py` | `test_v10_A_tonalidade_amostra.py` (2) | aadc18b |
| AUT-024, V10-EST-04 | FEITO | onda por rota (pedido sem saldo fica fora), tarefas por operador com coleta por leitura, dupla conferência do volume no fechamento do packing | `estoque/ondas_v10.py`, `operacoes.py` | `test_v10_A_ondas.py` | 1869ebe |

Sem tela nova no frontend (APIs prontas, incluindo `/estoque/movimentacao-dirigida`, `/estoque/ondas`, `/estoque/entradas-previstas`). Seções "V10" em `docs/<modulo>.md` não escritas. Sem dependência externa: leitor/câmera é opcional (teclado-cunha envia o texto à API).
