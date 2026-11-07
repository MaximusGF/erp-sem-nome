# Serviços — OS em campo e aceite do cliente (v6 IJPX-011/012, WF-10)

Extensão do módulo de Serviços (`backend/app/modules/servicos/campo.py`, rotas `/api/servicos/ordens/{id}/campo/*` e
`/api/servicos/ordens/{id}/aceites/*`), tela **Serviços → Serviço em campo e aceite do cliente**.

| Etapa | Regra |
|---|---|
| Tarefas | Cada atividade da OS pode ter habilidade e tempo previsto; definidas antes do despacho. |
| Despacho | OS agendada com técnico; o técnico precisa ter as habilidades das tarefas (técnico sem habilidades cadastradas atende tudo). |
| Visitas | Entrada e saída por visita, várias visitas por OS; localização opcional (latitude e longitude juntas, válidas); uma visita aberta por vez. A primeira entrada inicia a execução (checklist do catálogo). |
| Pausas | Com motivo; não se conclui com a OS pausada. |
| Peças por lote | Lote ou número de série por material consumido, sem passar do consumido. |
| Conclusão | Regras originais (chegada/saída, procedimentos, checklist) + saída registrada. **Não encerra o chamado**: pede a validação do pós-venda e publica `service_work_completed`. |
| Validação | Pós-venda (não o próprio técnico). Reprovada, a OS volta a agendada para nova ida a campo; a execução anterior fica registrada. |
| Aceite do cliente | Só depois da validação. Responsável, documento, data, assinatura (com SHA-256), checklist (item reprovado exige foto), documentos com versão e hash. Aceito (sem item reprovado) ou aceito com ressalva (ressalvas com ação, prazo e quem assumiu) aceita a OS e publica `service_accepted`. **Rejeitado** abre pendências: a OS continua concluída, nada é apagado; resolvidas as ressalvas e encerradas as pendências, pede-se novo aceite (nova tentativa). |
