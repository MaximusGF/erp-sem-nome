# V10 — execução do pacote D (pessoas e Meu espaço)

| id | situação | o que mudou | arquivos | testes | commit |
|---|---|---|---|---|---|
| MEU-T04 | FEITO | colaborador vê só as próprias marcações e espelho, somente leitura; divergência abre justificativa | folha/portal_ponto.py, pages/meu_espaco_v10.tsx | test_v10_D_ponto | ver git log |
| MEU-T04.receipt_ref | NÃO FEITO | comprovante é do REP (DEPENDE_EXTERNO); campo `comprovante` fica nulo | - | - | - |
| MEU-T05 (+.occurrence_id, .type, .attachments) | FEITO | justificativa ligada à ocorrência/marcação, tipos, anexo com sha256 e sigilo, rascunho, complementação, duplicada recusada, aviso e fila do DP, deferimento gera ajuste PENDENTE (original intacta) | folha/portal_ponto.py | test_v10_D_ponto | ver git log |
| V10-MEU-03 | FEITO | espelho próprio no portal + justificativa gera ajuste ligado à ocorrência | idem | idem | ver git log |
| AUT-063 / V10-MEU-06 | PARCIAL | aprovação de férias programa (serviço do DP), confere saldo, alerta sobreposição no departamento; falta etapa do gestor no workflow, substituto e troca de escala | folha/portal.py | test_v10_D_ferias | ver git log |
| F25 | PARCIAL | público por unidades e perfis, aviso ao publicar, visualização antes da ciência; falta ciência no DMS (doc_documentos) | corporativo/{models,service,router}.py | test_v10_D_politicas, test_corporativo | ver git log |
| MEU-T02 / V10-MEU-01 | FEITO | `/workflow/caixa` com provedores (ponto, PDI, chamados, políticas, NC) + `versao_documento` em decidir (409); falta botão "reivindicar" tarefa de perfil | workflow/caixa.py, <modulo>/caixa.py | test_v10_D_caixa | ver git log |
| MEU-T11 | FEITO | severidade, origem, resolvida_em, página `/meu-espaco/avisos` | workflow/{models,notificacoes,router}.py | test_v10_D_caixa | ver git log |
| V10-MEU-08 | PARCIAL | preferências por tipo (silenciar/resumo); falta recheca de permissão ao abrir e agrupamento por objeto | workflow/* | test_v10_D_caixa | ver git log |
| AUT-002 | FEITO | sugestão por palavra-chave, prefill, triagem | portal/servicos.py | test_v10_D_portal_servicos | ver git log |
| V10-MEU-04 | FEITO | prioridade/urgência com justificativa e reclassificação | idem | idem | ver git log |
| MEU-T08 | PARCIAL | idempotência e aviso de duplicado; prefill só departamento/cargo (sem gestor/centro) | idem | idem | ver git log |
| MEU-T09 | FEITO | lista unificada e pausa do prazo | idem | idem | ver git log |
| MEU-T10 | NÃO FEITO | dossiê do funcionário (documentos) não iniciado | - | - | - |
