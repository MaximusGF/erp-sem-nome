# Execução do pacote A2 (logística)

| id | situação | o que mudou | arquivos | testes | commit |
|---|---|---|---|---|---|
| V10-LOG-01 | FEITO (eventos automáticos de armador/GPS dependem de contratação) | aviso de embarque com container/booking vira carga no container (uma vez); ETA com fonte/confiança; mudança de ETA reprograma OCs e avisa Compras/Comercial | logistica/{models,service,router,reacoes}.py, compras/{models,reacoes}.py, portal_fornecedor/{models,router,service}.py | tests/test_v10_A2_logistica.py (3) | ver git log |
| V10-LOG-02 | FEITO | agenda de entrega: equipes, proposta de slot por capacidade, prontidão da obra, confirmação do cliente (portal), entrada no roteiro; recurso LOG_AGENDA | logistica/agenda.py, seguranca/recursos.py, main.py, frontend logistica_agenda.tsx, portal_cliente.tsx, App.tsx, navegacao.ts | tests/test_v10_A2_agenda.py (5) | ver git log |
| V10-SUP-04 | FEITO | etiqueta QR por bem, coleta de inventário por leitura, rotina de alerta de manutenção vencida | patrimonio/qr.py, agendador.py, main.py, frontend patrimonio_qr.tsx | tests/test_v10_A2_patrimonio_qr.py (3) | ver git log |
