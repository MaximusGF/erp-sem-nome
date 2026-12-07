# Engenharia de Sistemas (módulo TI)

Módulo do ERP para o Setor de Dados e Sistemas. Ele cobre o caminho inteiro de um pedido, da abertura pela área até o
uso em produção:

- **gestão de demandas**;
- **ITSM**: incidentes, problemas, conhecimento e SLA;
- **ALM**: requisitos, testes, revisões e releases;
- **ágil**: Scrum, Kanban e fluxo emergencial.

O módulo segue o fluxo do documento *Processo_dados_sistemas.pdf* e a especificação do módulo de 04/12/2026.

- Backend: `backend/app/modules/ti_projetos/`, rotas sob `/api/ti`.
- Frontend: `frontend/src/pages/ti_portal.tsx`, `ti_agil.tsx` e `ti_comum.tsx`.
- Testes: `backend/tests/test_ti_projetos.py`.

## Fluxo

```
Qualquer colaborador abre a demanda (portal, sem precisar de perfil) ──► sugere artigos e pedidos parecidos
   │  tipo exige gestor? ──► gestor da área aprova ou recusa
   ▼
Triagem (quem tem o perfil de triagem): classifica (criticidade × urgência × impacto × risco × pessoas → Extra alto/Alto/Médio/Baixo)
   │  avaliação técnica (problema existe? já há sistema? corrigir ou construir? integrações, custo, riscos, benefício)
   ▼  uma das 8 decisões
   ├─ aprovar para planejamento ─► projeto (Scrum) ou sustentação (Kanban contínuo)
   │     └─ destino é projeto (novo ou existente)? a triagem só recomenda ─► GESTOR DE TI aprova ou devolve
   ├─ aprovar para estudo técnico ─► conclusão do estudo volta à triagem
   ├─ pedir informações / devolver para complementar ─► solicitante responde ou complementa
   ├─ duplicada (solicitante passa a acompanhar a original) / rejeitada / transformada em outro tipo
   └─ vinculada a projeto existente (também passa pelo gestor de TI)
   ▼
Backlog equilibrado 1 · 2 · 1 · 3 (com envelhecimento) ─► Sprint (até 1 mês)
   Planejamento (meta + Sprint Backlog sugerido pela capacidade) · Daily 15 min
   Desenvolvimento em 5 etapas: Discussão → Imaginar → Criar → Testar (Ajustes) → Compartilhar
   Quadro com WIP e gates: revisão de código aprovada por outra pessoa → testes aprovados → homologação pela área
   Incremento pronto ─► Release (commit, rollback, checklist) ─► mudança na administração técnica ─► publicado
   Revisão da sprint · Retrospectiva (ações de melhoria com responsável e prazo)
   ▼
Demanda implantada ─► solicitante confirma se resolveu (satisfação 1–5) ou reabre / reporta defeito
```

Emergencial (parada de operação, risco legal, financeiro ou de segurança):

- passa à frente da fila e não respeita o limite de WIP;
- pode ir dos testes direto para "pronto para publicar" com justificativa registrada, dispensando a homologação.

## Regras de negócio principais

| Regra | Onde |
|---|---|
| A recomendação de prioridade guarda a memória do cálculo. Mudar o nível recomendado exige `TIP_TRIAGEM priorizar` e uma justificativa. | `regras.sugerir_prioridade`, `demandas.classificar` |
| SLA de 1ª resposta e de solução. A regra do tipo + criticidade vence a regra geral. O prazo pausa enquanto aguarda o solicitante. | `regras.situacao_sla`, `/ti/sla` |
| A fila segue a proporção configurável (padrão 1 · 2 · 1 · 3). Cada `envelhecimento_dias` de espera sobe o item um nível. Os emergenciais vêm primeiro. | `regras.fila_equilibrada` |
| Limite de WIP por coluna: o do projeto vence o da empresa. | `regras.wip_e_rotulos`, `agil.mover` |
| Os gates do quadro valem para todo item, menos estudo e subtarefa: (1) revisão aprovada por outra pessoa; (2) casos de teste com última execução "passou"; (3) critérios de aceite escritos; (4) Definição de Pronto completa. | `agil.mover` |
| Quem desenvolveu não homologa a própria entrega. | `agil.homologar` |
| Quem aprova projeto é o gestor de TI (`TIP_APROVACAO aprovar`). Quando a triagem decide levar a demanda a um projeto novo ou existente, a decisão fica guardada como recomendação ("Aguardando o gestor de TI"); ao aprovar, ela é aplicada como foi montada; ao devolver, volta à triagem com o motivo. Correção e melhoria no fluxo contínuo (Kanban de sustentação) seguem com a equipe, como a mudança padrão do ITIL. | `demandas.decidir`, `demandas.decidir_aprovacao` |
| Projeto proposto no portfólio por quem não aprova fica "aguardando aprovação": dá para montar o backlog, mas o quadro, as sprints e o "iniciar" só andam depois da aprovação. Projeto criado pelo próprio gestor de TI já nasce aprovado. Sem gestor de TI cadastrado, os avisos vão aos administradores. | `agil.aprovar_projeto`, `agil.exigir_aprovado`, `regras.aprovadores` |
| Todo colaborador, sem perfil, abre e acompanha as próprias demandas, homologa o que pediu e lê a base de conhecimento. Aprovar as da área continua no perfil `TI_GESTOR_AREA`. | `seguranca.service.ACESSO_DE_TODOS` |
| Publicação só com release ou mudança já implantada na administração técnica. | `agil.publicar`, `agil.sincronizar_release` |
| Com o projeto em andamento, escopo, prazo e orçamento mudam só por solicitação de mudança aprovada. | `agil.alterar_projeto`, `/mudancas` |
| Sprint de até `sprint_max_dias` (padrão 31). Para iniciar, precisa de meta e de itens. O que não ficou pronto volta ao backlog. | `agil.iniciar_iteracao`, `agil.encerrar_iteracao` |
| Timebox das cerimônias, em minutos: planejamento 480, daily 15, revisão 240, retrospectiva 180. | `agil.TIMEBOX_MIN` |
| Tipos restritos: o título fica oculto na fila pública e nas sugestões para quem não é do setor nem o solicitante. | `demandas.fila_publica`, `/demandas/similares` |
| Dados isolados por empresa. Cada nova empresa recebe tipos, SLA, configuração e o quadro de sustentação. | `regras.garantir_empresa` |

A rotina `ti_prazos` do agendador avisa sobre:

- SLA em risco ou vencido;
- confirmações de entrega pendentes.

O aprendizado contínuo (fichas mensais, regras A1–A8 do PDF) foi retirado do módulo em 04/12/2026, a pedido do usuário. Não há tela, tabela, permissão nem cerimônia de aprendizado.

## Telas

| Caminho | Tela | Recurso |
|---|---|---|
| `/ti/portal` | Demandas (minhas, do departamento, todas, fila do setor) e nova demanda | `TIP_DEMANDAS` |
| `/ti/demandas/:id` | Detalhe com ações por papel, conversa (comentário interno do setor), anexos, histórico | `TIP_DEMANDAS` |
| `/ti/homologacoes` | Homologar entregas | `TIP_HOMOLOGACAO` |
| `/ti/conhecimento` | Base de conhecimento (artigo útil / não útil) | `TIP_CONHECIMENTO` |
| `/ti/triagem` | Central de triagem ordenada pelo prazo de 1ª resposta, com possíveis duplicadas | `TIP_TRIAGEM` |
| `/ti/aprovacoes` | Aprovações do gestor de TI: demandas recomendadas para projeto e projetos propostos | `TIP_APROVACAO` |
| `/ti/fila` | Fila equilibrada de todos os projetos | `TIP_BACKLOG` |
| `/ti/incidentes` | Incidentes abertos pelo portal, agrupados em problema | `TIP_TRIAGEM` |
| `/ti/portfolio` | Projetos e sistemas (produtos ligados ao CMDB) | `TIP_PORTFOLIO` |
| `/ti/projetos/:id` | Quadro, backlog, sprints, qualidade, mudanças, time e configuração, demandas, histórico | `TIP_PORTFOLIO` |
| `/ti/sprints` | Sprints, cerimônias e ações de melhoria | `TIP_SPRINTS` |
| `/ti/equipe` | Painel técnico: minha fila, WIP × limite, impedimentos, burndown, apontamentos | `TIP_BACKLOG` |
| `/ti/revisoes` | Revisões de código | `TIP_QUALIDADE` |
| `/ti/releases` | Itens prontos, pacote de release, sincronização com a administração técnica | `TIP_RELEASES` |
| `/ti/painel` | Painel gerencial: SLA, lead/cycle time, capacidade, satisfação, reabertura, bugs pós-implantação, demandas por mês | `TIP_PAINEL gerencial` |
| `/ti/configuracao` | Proporção, envelhecimento, WIP, DoD, tipos, SLA, perfis | `TIP_CONFIG` |

## Perfis prontos (Segurança → Perfis, sistema "Engenharia de Sistemas")

Em todos os perfis, "CRUD" significa consultar, incluir, alterar e excluir. Os papéis foram conferidos em 04/12/2026
com os perfis do GLPI (Self-Service, Observer, Hotliner, Technician, Supervisor), do iTop (Portal user, Service Desk
Agent, Support Agent, Change Approver), os papéis do OpenProject, Redmine e Taiga e os níveis de acesso do Znuny.
Os usuários e os perfis são criados pelo administrador principal do ERP.

| Perfil | Para quem | O que libera, além de consultar |
|---|---|---|
| (sem perfil) | Qualquer colaborador | Abrir e acompanhar as próprias demandas, homologar o que pediu, ler a base de conhecimento. |
| `TI_SOLICITANTE` | Colaborador (opcional) | O mesmo, mais o painel próprio. |
| `TI_ATENDENTE` | Atendente de 1º nível | Registrar, assumir, classificar e encaminhar (triagem), sem aprovar projeto. Escrever artigos. |
| `TI_OBSERVADOR` | Diretoria ou auditoria | Só consulta, em todos os recursos, inclusive o painel gerencial. |
| `TI_GESTOR_AREA` | Gestor de departamento | Abrir demandas, inclusive restritas. Aprovar ou recusar as demandas do seu departamento. |
| `TI_ANALISTA` | Analista de sistemas | Triar. CRUD em backlog e qualidade. Publicar artigos. |
| `TI_PO` | Product Owner | Triar e priorizar. Portfólio, backlog e sprints. Aceitar entregas. Painel gerencial. |
| `TI_SCRUM_MAST` | Scrum Master | Sprints e cerimônias. Mover itens. |
| `TI_DEV` | Desenvolvedor | Backlog. Revisar código e executar testes. Conhecimento. |
| `TI_QA` | Testes | CRUD em qualidade. Revisar e executar testes. Aceitar entregas. |
| `TI_TECH_LEAD` | Tech Lead / arquiteto | Triar. Publicar. Montar e sincronizar releases. Painel gerencial. |
| `TI_APROVADOR` | Quem o setor promove a aprovar junto com o gestor de TI | **Aprovar projetos**, sem os demais poderes do gestor. Consulta demandas, portfólio e painel gerencial. |
| `TI_GESTOR` | Gestor de TI | **Aprovar projetos.** Triar e priorizar. Encerrar projetos e aprovar mudanças de escopo/prazo. Releases. Ver a configuração. |
| `TI_ADMIN` | Administrador do setor | Todas as ações de todos os recursos `TIP_`, inclusive alterar a configuração. |

A matriz completa por ação está em `regras.PAPEIS`. A tela de configuração também a mostra.

Nenhuma pessoa é fixa no código. Quem tria e quem aprova é definido só pelos perfis: para promover alguém a aprovar junto
com o gestor de TI, dê `TI_APROVADOR` (ou `TI_GESTOR`); para tirar, remova o perfil. Vale na hora, sem nova publicação.
Basta um aprovador para aprovar. A tela `/ti/aprovacoes` mostra quem aprova hoje; os administradores também aprovam.

## Integrações com o que já existe no ERP

O módulo reaproveita o ERP em vez de duplicar:

| Recurso do ERP | Como o módulo usa |
|---|---|
| Administração técnica (`app.modules.administracao`) | O incidente abre no ITSM existente (tipos com `gera_incidente`). O problema agrupa incidentes. A release e a mudança aprovadas e implantadas lá liberam a publicação. A suíte de teste aprovada lá é exigida quando está ligada ao item. O sistema (produto) se liga ao item de configuração do CMDB. |
| RH (`folha`) | O departamento do solicitante vem do vínculo funcionário ↔ usuário. O gestor da área é o responsável pelo departamento. |
| Notificações | Avisos ao solicitante, ao gestor, ao triador e ao revisor, deduplicados por chave. |
| Agendador | Rotina `ti_prazos`. |
| Módulos por empresa | O módulo "Engenharia de Sistemas" pode ser desligado por empresa. As telas somem e nenhum outro módulo depende dele. |

## Referências de mercado

O desenho funcional segue padrões consolidados em ferramentas abertas de ITSM e ALM. Nenhum código foi copiado.

| Ferramenta | Padrão aproveitado |
|---|---|
| **GLPI** e **iTop** (ITSM/ITIL) | Catálogo de tipos de chamado, SLA de 1ª resposta e de solução com pausa, incidente × problema, base de conhecimento com avaliação de utilidade, pesquisa de satisfação no encerramento, CMDB. |
| **Taiga** e **Plane** (ágil) | Histórias com pontos (Fibonacci), épicos, sprints com burndown, Kanban com limite de WIP, sugestão de Sprint Backlog pela capacidade e velocidade. |
| **OpenProject** e **Redmine** (gestão de projetos) | Portfólio, relações entre itens (dependência com detecção de ciclo), apontamento de horas por item, solicitação de mudança, histórico de cada transição. |
| Práticas de ALM | Rastreabilidade demanda → requisito → item → teste → release, revisão de código obrigatória, Definição de Pronto, plano de rollback. Essas práticas também aparecem em Azure DevOps, Jira e GitLab, que são produtos fechados e foram usados só como referência de comportamento. |

## Decisões tomadas como padrão configurável

Os três pontos em aberto da especificação ficaram como padrão, e cada um pode ser alterado em `/ti/configuracao`:

1. Proporção 1 · 2 · 1 · 3.
2. Envelhecimento de 30 dias.
3. Confirmação da entrega em 15 dias.
