# V10 — execução do pacote D (pessoas e Meu espaço)

| id | situação | o que mudou | arquivos | testes | commit |
|---|---|---|---|---|---|
| MEU-T04 | FEITO | colaborador vê só as próprias marcações e espelho, somente leitura; divergência abre justificativa | folha/portal_ponto.py, pages/meu_espaco_v10.tsx | test_v10_D_ponto | ver git log |
| MEU-T04.receipt_ref | NÃO FEITO | comprovante é do REP (DEPENDE_EXTERNO); campo `comprovante` fica nulo | - | - | - |
| MEU-T05 (+.occurrence_id, .type, .attachments) | FEITO | justificativa ligada à ocorrência/marcação, tipos, anexo com sha256 e sigilo, rascunho, complementação, duplicada recusada, aviso e fila do DP, deferimento gera ajuste PENDENTE (original intacta) | folha/portal_ponto.py | test_v10_D_ponto | ver git log |
| V10-MEU-03 | FEITO | espelho próprio no portal + justificativa gera ajuste ligado à ocorrência | idem | idem | ver git log |
| AUT-063 / V10-MEU-06 | FEITO | aprovação de férias programa (serviço do DP), confere saldo, alerta sobreposição; etapa do gestor pelo workflow (processo RH_SOLICITACAO_GESTOR, nível chefe da área; DP só aprova depois do gestor), substituto obrigatório e válido, novo tipo TROCA_ESCALA que aplica a escala na aprovação | folha/portal.py | test_v10_D_ferias | 9ad05b3 |
| F25 | FEITO | público por unidades e perfis, aviso ao publicar, leitura antes da ciência; ciência gera documento no DMS (`registrar_do_sistema`, coluna `documento_id` em ciência) | corporativo/*, documentos/service.py | test_v10_D_politicas | 63acbef |
| MEU-T02 / V10-MEU-01 | FEITO | `/workflow/caixa` com provedores (ponto, PDI, chamados, políticas, NC) + `versao_documento` em decidir (409); `/workflow/tarefas/{id}/reivindicar` e `/liberar` (409 se outra pessoa reivindicou antes; segregação preservada) + botões na central de tarefas | workflow/{service,router,models}.py, pages/workflow.tsx | test_v10_D_caixa, test_v10_D_reivindicar | ver abaixo (último commit) |
| MEU-T11 | FEITO | severidade, origem, resolvida_em, página `/meu-espaco/avisos` | workflow/{models,notificacoes,router}.py | test_v10_D_caixa | ver git log |
| V10-MEU-08 | FEITO | preferências por tipo; `POST /notificacoes/{id}/abrir` reconfere permissão (403 e encerra o aviso); `GET /notificacoes/agrupadas` agrupa por objeto | workflow/router.py, pages/meu_espaco_v10.tsx | test_v10_D_caixa | 0ec2fbf |
| AUT-002 | FEITO | sugestão por palavra-chave, prefill, triagem | portal/servicos.py | test_v10_D_portal_servicos | ver git log |
| V10-MEU-04 | FEITO | prioridade/urgência com justificativa e reclassificação | idem | idem | ver git log |
| MEU-T08 | FEITO | idempotência e aviso de duplicado; prefill agora com gestor (organograma) e centro de custo | portal/servicos.py | test_v10_D_portal_servicos | 15614fe |
| MEU-T09 | FEITO | lista unificada e pausa do prazo | idem | idem | ver git log |
| MEU-T10 | FEITO | dossiê no DMS (tabela rh_dossie_documentos): DP anexa/vê (RH_FUNCIONARIOS), colaborador vê e baixa só os próprios; telas Meu dossiê e Dossiê do funcionário | folha/dossie.py, main.py, pages/meu_espaco_v10.tsx | test_v10_D_dossie | 683aef9 |
