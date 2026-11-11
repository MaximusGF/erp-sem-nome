# V10 pacote C (comercial) - execução

| id | situação | o que mudou | arquivos | testes | commit |
|---|---|---|---|---|---|
| AUT-007 | FEITO | preço de tabela do corpo é ignorado; aceitar e converter revalidam preço vigente e alçada | comercial/service.py, schemas.py | tests/test_v10_C_orcamento.py (3) | ddc61c4 |
| AUT-006, V10-MKT-01, V10-MKT-02 (parte), AUT-036 (parte), F06 | PARCIAL | reação `crm_lead_de_marketing`: lead qualificado de campanha/evento vira lead (origem CAMPANHA/EVENTO, tag do registro na observação, duplicata por e-mail vincula ao lead existente, idempotente). Presenças ganham e-mail/telefone. Falta: QR/check-in, coluna campanha_id/evento_id no lead, formulário público, distribuição a consultor | comercial/reacoes.py, expansao/definicoes_comercial.py, expansao/motor.py | test_lead_qualificado_da_campanha... | 282e7c9 |
| V10-MKT-03, F07 | FEITO | reação `crm_oportunidade_de_showroom`: visita com cliente vira oportunidade (origem SHOWROOM, briefing e interesses na observação), sem duplicar | comercial/reacoes.py, expansao/motor.py | test_visita_de_showroom... | ver git log |
| AUT-008, V10-COM-01, V10-COM-05, V10-COM-02 | NÃO FEITO | sem tempo/limite | - | - | - |
