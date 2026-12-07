
## V10 — Serviços internos (pacote D)

AUT-002: `GET /api/portal/servicos/sugerir?texto=` devolve até 3 serviços por palavra-chave (campo `palavras_chave` do serviço) e `triagem: true` quando nada casa (usar o serviço da área OUTRA, que cai na triagem); `GET /portal/servicos/prefill` traz filial, departamento e cargo do vínculo. V10-MEU-04: chamado com `prioridade` NORMAL/URGENTE (urgente exige justificativa de 10+ caracteres e usa metade do prazo); o executor reclassifica (`/chamados/{id}/reclassificar`, justificativa obrigatória, prazo recalculado, histórico). MEU-T08: `chave_idempotencia` no POST devolve o mesmo chamado; pedido igual em andamento gera `aviso_duplicado`. MEU-T09: pergunta ao solicitante pausa o prazo e a resposta retoma de onde parou; `GET /portal/solicitacoes-unificadas` lista serviços, compras e pedidos de RH do próprio usuário.

## Porta de entrada das entregas por setor (07/12/2026)

O catálogo do Portal de serviços (`/portal/servicos`) mostra primeiro o bloco "Pedir a um setor". Cada cartão leva ao pedido na área de entregas do setor (`/entregas?setor=…`), com os tipos, prazos e checklist daquele setor. Os serviços internos que já estavam cadastrados continuam abaixo, em "Outros serviços internos". Detalhes em [entregas-por-modulo.md](entregas-por-modulo.md).
