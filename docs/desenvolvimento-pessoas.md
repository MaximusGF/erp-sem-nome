# RH — Competências e PDI

Corte vertical 1 da IJP One v5/v6: telas **14-04 Competências** e **14-05 PDI**, ligadas a **14-06 Treinamentos** e
**14-07 Desempenho**, e o fluxo **F01** (o projeto pede uma competência e o RH responde só com a elegibilidade).
Módulo `backend/app/modules/desenvolvimento` (rotas `/api/desenvolvimento/*`), telas em
`frontend/src/pages/desenvolvimento.tsx`. Não mexe na folha, no fiscal nem no financeiro: nada aqui gera valor,
evento trabalhista ou título.

## Regras que não podem ser quebradas

1. **Curso concluído não é competência.** A ação de curso ligada a um treinamento do RH só conclui com o colaborador
   aprovado nele (frequência e nota mínimas), e vira evidência textual. A proficiência só muda por **avaliação
   válida**: método, avaliador habilitado (permissão `avaliar`) que não seja o próprio colaborador, e evidências
   (20+ caracteres).
2. **A escala vigente não reescreve o histórico.** Cada proficiência guarda a versão da escala usada. Publicar uma versão
   nova substitui a vigente; a nova não pode ter menos níveis se houver proficiência válida acima do novo topo.
3. **Projetos recebem só elegibilidade.** A resposta ao pedido do projeto traz nome, cargo e "elegível"; nunca nível,
   nota, avaliação, feedback ou PDI. Competência marcada como não publicável não pode ser pedida por projetos.
4. **PDI é privado.** Veem o PDI: RH com "ver todos", o gestor, o próprio colaborador (usuário vinculado ao
   funcionário), os responsáveis por ações e o avaliador. Os responsáveis por ações não veem as avaliações. Quem não
   tem relação recebe "não encontrado".
5. **Nada é apagado.** Cancelar, suspender, devolver, reabrir o pacto e replanejar exigem motivo e ficam no histórico;
   correção de evidência guarda a anterior. Só o rascunho de escala nunca usado pode ser descartado.
6. **Concorrência.** O PDI e a competência têm versão: a segunda gravação sobre a mesma versão recebe 409
   ("alterado por outra pessoa").

## Estados do PDI

| De | Comando | Para | Quem | Guarda |
|---|---|---|---|---|
| — | criar | Rascunho | RH (`incluir`) | funcionário ativo, gestor ativo (não o próprio colaborador), ciclo aberto, competência ativa, alvo acima do nível comprovado, período dentro do ciclo, um PDI aberto por funcionário + competência + ciclo |
| Rascunho | propor | Proposto | gestor, colaborador ou RH | ao menos uma ação, com responsável e prazo dentro do período |
| Proposto | pactuar | Pactuado | gestor (ou RH) **e** colaborador | cada parte registra a sua; colaborador sem acesso ao sistema: ciência presencial registrada pelo RH com justificativa |
| Pactuado | iniciar | Em andamento | gestor ou RH | ciclo vigente hoje e ação pendente |
| Pactuado / Em andamento / Suspenso | reabrir pacto | Proposto (revisão + 1) | gestor ou RH | motivo de 15+ caracteres |
| Pactuado / Em andamento | suspender | Suspenso | gestor ou RH | motivo; retomar volta ao estado anterior |
| Em andamento | concluir ação | Em andamento | colaborador, gestor, RH ou responsável | evidência de 15+ caracteres ou arquivo; curso exige aprovação no treinamento |
| Em andamento | solicitar avaliação | Em revisão | colaborador, gestor ou RH | ações obrigatórias concluídas ou canceladas, e ao menos uma concluída |
| Em revisão | devolver | Em andamento | gestor, RH ou avaliador | motivo |
| Em revisão | avaliar (atingiu) | Concluído | avaliador habilitado | grava a proficiência e publica `competency_validated` |
| Em revisão | avaliar (não atingiu) | Em revisão | avaliador habilitado | nível observado acima do atual já fica comprovado |
| Em revisão / Em andamento / Suspenso | replanejar | Replanejado + novo Rascunho | gestor ou RH | motivo (lacuna) e novo prazo dentro de ciclo aberto; o novo PDI leva as ações pendentes |
| qualquer não final | cancelar | Cancelado | gestor ou RH com `cancelar` | motivo |

## Eventos de domínio (outbox)

Gravados em `int_eventos_saida` na mesma transação, com o envelope da v6 (`event_id`, `event_type`,
`schema_version`, `aggregate_type`, `aggregate_id`, `aggregate_version`, `correlation_id`, `causation_id`,
`actor_ref`, `classification`). A chave inclui a versão do agregado, então repetir o comando não duplica o evento.
O payload leva só referências.

| Evento | Quando | Dados |
|---|---|---|
| `project_skill_requirement` | projeto pede competência | projeto, competência, nível mínimo, quantidade |
| `competency_validated` | proficiência gravada (competência publicável) | funcionário, competência |
| `skill_requirement_fulfilled` | elegíveis atingem a quantidade pedida | projeto, competência (mesmo `correlation_id` do pedido) |

## Permissões e perfis padrão

| Recurso | Ações |
|---|---|
| `RH_COMPETENCIAS` | consultar, incluir, alterar, publicar |
| `RH_PROFICIENCIAS` | consultar, incluir, revogar |
| `RH_PDI` | consultar, incluir, alterar, pactuar, avaliar, cancelar, ver_todos |
| `PRJ_REQUISITOS_COMPETENCIA` (sistema Projetos) | consultar, incluir, cancelar |

Perfis criados na subida: **RH — Desenvolvimento de pessoas**, **RH — Avaliador de competência** e **Projetos —
requisitos de competência**. Gestor e colaborador não precisam de perfil de RH: o acesso deles vem do vínculo com o
PDI (o colaborador, pelo vínculo de identidade do funcionário).

## Telas

| Menu | Tela |
|---|---|
| RH → Competências e PDI | Painel de desenvolvimento e lacunas; Competências (catálogo, escalas, perfil do cargo, proficiências); PDI; Avaliações de competência; Competências pedidas pelos projetos |
| Meu espaço → Autoatendimento | Meu desenvolvimento (minhas competências comprovadas e os PDIs em que participo) |
| Projetos e obras → Execução e custos | Competências da equipe (pedido e elegibilidade) |

A ficha do PDI tem as abas Visão geral, Ações, Check-ins, Avaliações, Documentos (com SHA-256) e Histórico.

## Fora deste corte

Trilhas de aprendizagem (IJPX-002), planejamento de capacidade (IJPX-003), carreira (14-08), onboarding com trilha
(14-03) e os registros próprios de CAT/S-2240 (14-10) ficam para os próximos blocos do domínio 14.
