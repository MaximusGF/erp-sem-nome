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

## Demais telas do domínio 14

| Tela | Regra principal | Onde |
|---|---|---|
| 14-06 Universidade corporativa + trilhas (IJPX-002) | Certificado só com frequência **e** nota mínimas do curso, com código de verificação e SHA-256. Trilha publicada não muda: alteração é nova versão; matrículas seguem na versão em que entraram. Etapa com dependência fica bloqueada até a anterior ser aprovada ou dispensada. Concluir trilha publica `learning_completed` e não muda nível. | RH → Universidade corporativa e trilhas |
| Planejamento de capacidade (IJPX-003) | Simular → validar → publicar → replanejar. Oferta é só contagem de pessoas com a competência comprovada (sem avaliações). Publicar gera `staffing_requirement_published` com as lacunas. | RH → Planejamento de capacidade |
| 14-08 Carreira | Trilha de carreira (cargo de origem → destino, requisitos e tempo mínimo). Prontidão é calculada pelo nível comprovado. Interesse e parecer **não** promovem: a mudança de cargo é movimentação do DP. O colaborador não avalia a própria mobilidade. | RH → Carreira; Meu espaço → Minha carreira |
| 14-03 Onboarding | Modelo com itens por área, prazo, item crítico e evidência. Só conclui com todos os críticos entregues; item crítico não é dispensado. O colaborador avalia a integração (1 a 5) depois de concluída. | RH → Onboarding; Meu espaço → Meu onboarding |
| 14-07 Ciclo de desempenho | Critérios com peso (soma 100) que congelam ao abrir o ciclo. Autoavaliação → avaliação do gestor → devolutiva (30+ caracteres) → ciência. Nota final ponderada. Privada: RH (ver todos), gestor e colaborador. Ciclo só encerra sem avaliações pendentes. | RH → Ciclos de desempenho; Meu espaço → Minhas avaliações |
| 14-01 Pessoas 360 | Visão consolidada; cada bloco (PDI, universidade, desempenho, SST) só aparece com a permissão da sua finalidade, e a tela diz quais ficaram ocultos. Vínculos (principal sem sobreposição) e papéis com vigência. | RH → Pessoas 360 |
| 14-02 Vagas | Perfil de competências da vaga (nível mínimo, eliminatória) e base legal LGPD de cada candidato: banco de talentos exige consentimento; retenção máxima de 24 meses. | RH → Vagas: competências e LGPD |
| 14-10 SST | CAT (S-2210) com prazo legal (primeiro dia útil seguinte; óbito, de imediato) e justificativa obrigatória se emitida fora do prazo; reabertura e óbito ligados à CAT inicial. Dados médicos (CID, diagnóstico, atendimento) só com `RH_SST_MEDICO`. Exposição a agentes (S-2240) com código da tabela 24, avaliação quantitativa exigindo intensidade, limite e unidade, EPI exigindo CA; evento no início e no fim; retificação substitui a vigente. | RH → CAT e exposições |
| 14-09 DP | Já existia (cálculo, fechamento e integração da folha); sem mudança. | RH → Folha |

Permissões novas: `RH_UNIVERSIDADE`, `RH_CAPACIDADE`, `RH_CARREIRA`, `RH_ONBOARDING`, `RH_CICLO_DESEMPENHO`,
`RH_PESSOAS360` e `RH_SST_MEDICO`. O perfil **RH — Desenvolvimento de pessoas** recebe todas (exceto SST médico) e a
rotina de padrões completa perfis já existentes sem remover nada.

## V10 — Caixa única e avisos (pacote D)

`GET /api/workflow/caixa` reúne as tarefas do workflow e as pendências de ponto, PDI (proposto), chamados, políticas e NC num contrato só (`tipo, ref, titulo, link, prazo, versao`), sem duplicar; cada módulo expõe `pendencias_da_caixa(db, ctx)` em `<modulo>/caixa.py` e a falha de um módulo não derruba a caixa. `POST /workflow/tarefas/{id}/decidir` aceita `versao_documento` e devolve 409 se a instância guarda `doc_versao` diferente. Avisos (`wkf_notificacoes`) ganham `severidade`, `origem_tipo/origem_id` e `resolvida_em` (encerrados quando a origem é resolvida) e há preferências por tipo (`wkf_preferencias_notificacao`; críticos nunca silenciam). Telas: `/meu-espaco/caixa`, `/meu-espaco/avisos`.
## V10 — pacote D2 (lacunas, calibração, sucessão)

Para quem usa:

- **Lacunas com sugestão** — `/rh/lacunas-sugestoes`: para cada lacuna, os cursos e trilhas publicados da mesma competência e o botão
  *Criar PDI*, que cria o PDI em **rascunho** já preenchido (ciclo aberto, objetivo, indicador e ações de curso).
  `GET /api/desenvolvimento/pdi-sugestoes?competencia_id=` devolve só as sugestões.
- **Rotina diária** `d2_pessoas_diaria`: avisa o gestor do PDI sem check-in há mais de 30 dias, avisa colaborador (e gestor) de
  competência/certificado a vencer em 30 dias e marca a proficiência vencida como `VENCIDA` (deixa de comprovar).
- **Calibração** — `/rh/calibracao-sucessao`: o ciclo pode exigir calibração (`POST /desempenho/ciclos/{id}/calibracao`).
  Depois da avaliação do gestor a avaliação fica em `CALIBRACAO`: o colaborador não vê a nota provisória; o comitê (recurso
  `RH_CALIBRACAO`) ajusta com justificativa de 30+ caracteres, a nota original fica guardada e a devolutiva só vem depois de
  concluir a calibração. O gestor avaliador e o avaliado não calibram. Ninguém avalia a si mesmo. Ciclo sem a opção segue como antes.
- **Sucessão** — indicação de sucessor por cargo crítico (`RH_SUCESSAO`), só com trilha de carreira coerente e prontidão simulada;
  "imediato" exige 100%. Não promove: a mudança de cargo continua sendo movimentação do DP.

Para quem desenvolve: `desenvolvimento/v10_d2.py` (sugestões, avisos, vencimentos), `v10_calibracao.py` (calibração e
`rh_sucessoes`), `v10_router_d2.py`. Colunas novas: `rh_ciclos_desempenho.calibracao`,
`rh_desempenho_participacoes.nota_original/calibracoes`. Testes: `test_v10_D2_desenvolvimento.py`, `test_v10_D2_calibracao.py`.
Pendente: 9-box (falta o eixo de potencial) e declaração de impedimento por parentesco.
