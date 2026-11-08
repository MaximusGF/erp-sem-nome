# IJP One v5 — Fase zero (somente leitura)

Reconciliação da especificação v5 (251 telas em 35 domínios) com o ERP que existe hoje. Nenhum código foi
alterado nesta fase. Arquivos de apoio, preenchidos:

- [matriz-integracao-telas.csv](matriz-integracao-telas.csv): as 251 telas com decisão, arquivo frontend real,
  endpoint e tabelas reais.
- [matriz-estados-acoes.csv](matriz-estados-acoes.csv): as 98 transições dos 16 processos do Anexo A, com o arquivo
  backend real de cada processo.

## 1. O que existe hoje

| Item | Quantidade |
|---|---|
| Stack | FastAPI + SQLAlchemy 2 + PostgreSQL 16; React 18 + TypeScript + Vite; Docker; Railway |
| Módulos de backend | 40 |
| Tabelas | 752 |
| Rotas de tela no frontend | ~437 (navegação do redesign) |
| Arquivos de teste | 76 (cerca de 600 testes) |
| Padrão de módulo | `models` → `service` (regra, `RegraNegocio` = 422) → `router` (`perm(recurso, ação)`) |
| Multiempresa | `X-Coligada-Id` / `X-Filial-Id`, escopo por coligada, filial e registro |

## 2. Resumo da reconciliação por domínio

Domínios 14 e 16: auditoria manual, tela a tela. Demais: **pré-auditoria** automática (telas candidatas do Atlas
citadas na própria v5 × mapa real de cobertura). "ESTENDER" na pré-auditoria quer dizer "o processo-base existe";
os deltas exatos serão confirmados quando o domínio entrar num corte.

| # | Domínio | Telas | REUSAR | ESTENDER | CRIAR |
|---|---|---|---|---|---|
| 01 | Administração corporativa | 5 | 0 | 5 | 0 |
| 02 | Cadastros mestres | 6 | 0 | 6 | 0 |
| 03 | Portal do solicitante | 5 | 0 | 5 | 0 |
| 04 | Compras e suprimentos | 7 | 0 | 7 | 0 |
| 05 | Portal de fornecedores | 7 | 0 | 7 | 0 |
| 06 | Estoque e WMS | 8 | 0 | 8 | 0 |
| 07 | Logística e transportes | 8 | 0 | 8 | 0 |
| 08 | Financeiro | 7 | 0 | 7 | 0 |
| 09 | Bancário e pagamentos | 8 | 0 | 7 | 1 |
| 10 | Fiscal brasileiro | 7 | 0 | 7 | 0 |
| 11 | Contabilidade | 7 | 0 | 7 | 0 |
| 12 | Controladoria e orçamento | 7 | 0 | 7 | 0 |
| 13 | Comercial, CRM e vendas | 8 | 0 | 7 | 1 |
| **14** | **RH, DP e folha** | **10** | **2** | **5** | **3** |
| 15 | Patrimônio | 6 | 0 | 6 | 0 |
| **16** | **Projetos e obras** | **11** | **5** | **4** | **2** |
| 17 | Produção e MRP | 8 | 0 | 7 | 1 |
| 18 | Qualidade | 7 | 0 | 7 | 0 |
| 19 | Manutenção e facilities | 7 | 0 | 6 | 1 |
| 20 | Serviços e assistência técnica | 7 | 0 | 5 | 2 |
| 21 | Portal do cliente e e-commerce | 8 | 0 | 8 | 0 |
| 22 | Contratos e jurídico | 9 | 0 | 9 | 0 |
| 23 | Importação e saneamento | 7 | 0 | 6 | 1 |
| 24 | Integrações, APIs e eventos | 7 | 0 | 7 | 0 |
| 25 | Workflow, BPM e aprovações | 8 | 0 | 7 | 1 |
| 26 | Segurança e identidades | 8 | 0 | 7 | 1 |
| 27 | Administração técnica | 8 | 0 | 7 | 1 |
| 28 | BI e analytics | 7 | 0 | 7 | 0 |
| 29 | Gestão documental | 7 | 0 | 7 | 0 |
| 30 | LGPD e compliance | 7 | 0 | 7 | 0 |
| 31 | Marketing e Eventos | 6 | 0 | 0 | 6 |
| 32 | Operação de Showroom | 6 | 0 | 0 | 6 |
| 33 | Desenvolvimento de Produtos e PLM | 6 | 0 | 0 | 6 |
| 34 | PMO e Estratégia | 5 | 0 | 0 | 5 |
| 35 | Inovação e Melhoria Contínua | 6 | 0 | 0 | 6 |
| | **Total** | **251** | **7** | **197** | **47** |

Os domínios 31 a 35 não têm módulo no ERP: são 29 telas novas, com dados e máquinas de estado próprios.

## 3. Domínio 14 — RH, DP e folha (auditoria manual)

Módulo real: `backend/app/modules/folha` (rotas `/api/folha/*`), telas em `frontend/src/pages/rh*.tsx`.

| Tela v5 | Decisão | Onde está hoje | O que falta (delta v5) |
|---|---|---|---|
| 14-01 Pessoas 360 | ESTENDER | `/folha/funcionarios`, histórico funcional, movimentações (`funcionarios`, `rh_movimentacoes`) | vínculos múltiplos, papéis com vigência, competências publicáveis |
| 14-02 Vagas e seleção | REUSAR | `/folha/vagas`, `/folha/recrutamento` (`rh_requisicoes_vaga`, `rh_candidaturas`, `rh_entrevistas`) | perfil de competências da vaga; base legal do candidato |
| 14-03 Onboarding | ESTENDER | `/folha/admissoes` (`rh_admissoes`, documentos, provisionamento de acesso) | trilha de integração (etapas, responsável, prazo, evidência); concluir só com itens críticos |
| 14-04 Competências | **CRIAR** | não existe: a competência é texto livre em `rh_avaliacao_competencias` | taxonomia versionada, escala, níveis observáveis, avaliações históricas preservadas |
| 14-05 PDI | **CRIAR** | não existe: é o campo texto `rh_avaliacoes.plano_desenvolvimento` | máquina do Anexo A (rascunho → proposto → pactuado → em andamento → em revisão → concluído/replanejado), metas, ações, check-ins, evidências |
| 14-06 Universidade corporativa | ESTENDER | `/folha/treinamentos` (`rh_treinamentos`, presenças, resultados) | catálogo de cursos (aulas, critérios, nota mínima); certificado por frequência + avaliação |
| 14-07 Desempenho | ESTENDER | `/folha/desempenho` (`rh_avaliacoes` + competências) | ciclo, critérios versionados com peso, autoavaliação, devolutiva; privacidade |
| 14-08 Carreira | **CRIAR** | base: cargos e faixas salariais (`/remuneracao/cargos`) | trilhas, requisitos por competência, interesse; sem promoção automática |
| 14-09 DP | REUSAR | `/folha/calculo` (`folhas`, `holerites`, integração contábil/financeira, fechamento) | — |
| 14-10 SST | ESTENDER | `/folha/sst` (`rh_exames`, `rh_exame_riscos`, eventos eSocial) | CAT (S-2210) e exposições a agentes nocivos (S-2240) como registros próprios |

## 4. Domínio 16 — Projetos e obras (auditoria manual)

Módulos reais: `backend/app/modules/projetos` (`/api/projetos/*`) e, para a engenharia de planejados,
`backend/app/modules/formalizacao` (`/api/comercial/*`: dossiê, ambientes, medição, revisão técnica).

| Tela v5 | Decisão | Onde está hoje | O que falta (delta v5) |
|---|---|---|---|
| 16-01 Projeto 360 | REUSAR | `/projetos/cadastro` (`prj_projetos`, marcos, entregas, riscos, eventos) | vários contratos e empresas por projeto |
| 16-02 Briefing | **CRIAR** | não existe | briefing versionado ligado ao dossiê e ao projeto; stakeholders e documentos |
| 16-03 Ambientes | ESTENDER | `/comercial/dossies` (`cml_ambientes`: nome, área) | dimensões em mm, "apto para medição", itens |
| 16-04 Medição | ESTENDER | formalização (`cml_medicoes`, cotas em JSON livre) | medidas estruturadas, acesso, regra Bontempo (seg–qua; exceção do gerente), medição parcial com alçada |
| 16-05 Desenvolvimento técnico | **CRIAR** | não existe | itens técnicos (material, acabamento, mm, elétrica, versão) e pendências |
| 16-06 Revisões | ESTENDER | formalização (`cml_revisoes_tecnicas`, sem versão) | aprovar a versão exata; observações por item |
| 16-07 Gantt | REUSAR | `/projetos/cronograma` (dependências com bloqueio de ciclo, caminho crítico) | baseline para comparar |
| 16-08 Entregáveis | REUSAR | `/projetos/entregas` (checkpoints, termo) | arquivos com versão e hash |
| 16-09 Riscos | REUSAR | `/projetos/riscos` (planos, mitigação) | — |
| 16-10 Mudanças | REUSAR | `/projetos/mudancas` | conferir: mudança após aceite gera revisão |
| 16-11 Aceite | ESTENDER | `/projetos/entregas` (aceitar, termo) | aceite técnico separado do aceite do cliente, por versão |

O patch salvo em `C:\Users\admin\Downloads\agenda-campo-e-chat.patch` (agenda de vistoria/medição, ambientes com
tipo e valor, checklist, passagem de pasta e revisões Rev. 0/Rev. 1) cobre boa parte de 16-03, 16-04 e 16-06 e pode
ser reaproveitado no corte de Engenharia Bontempo.

## 5. Inconsistências encontradas (com evidência)

| # | Inconsistência | Evidência |
|---|---|---|
| 1 | PDI é um campo de texto dentro da avaliação de desempenho | `folha/rh_models.py` → `AvaliacaoDesempenho.plano_desenvolvimento: Text` |
| 2 | Avaliação de desempenho usa estados genéricos de aprovação | `status` RASCUNHO / CONCLUIDA / CIENTE / CANCELADA |
| 3 | Competência sem cadastro próprio nem escala versionada | `rh_avaliacao_competencias` guarda o nome da competência |
| 4 | Duas "medições" com significados diferentes | `prj_medicoes` = boletim financeiro; `cml_medicoes` = medição em obra |
| 5 | Medidas técnicas em JSON livre, sem mm nem tolerância | `cml_medicoes.medidas: Text` |
| 6 | Revisão técnica sem número de versão | `cml_revisoes_tecnicas` não tem `versao` |
| 7 | Sem controle de concorrência otimista (`row_version`) | nenhuma tabela, exceto uma do LGPD |
| 8 | Sem `correlation_id` nem outbox para eventos de domínio | eventos ficam em tabelas próprias (`prj_eventos`, `cml_eventos`) |
| 9 | Domínios 31–35 inexistentes | nenhum módulo de marketing, showroom, PLM, PMO ou inovação |

## 6. Proposta de cortes verticais (ordem)

Cada corte: migração aditiva → serviço com máquina de estados → permissões → tela → eventos → testes, num
worktree próprio, com `row_version` nas entidades novas.

1. **RH — Competências e PDI (WF-01; telas 14-04, 14-05, ligando 14-06 e 14-07).** É o primeiro corte: entidades novas, sem tocar folha nem
   fiscal, e entrega a regra "curso concluído não altera proficiência sem avaliação válida".
2. **Engenharia Bontempo — Medição, desenvolvimento, revisão e aceite (WF-03, WF-04; 16-02 a 16-06, 16-11)**,
   reaproveitando o patch salvo.
3. **Qualidade — NC, causa raiz e CAPA com eficácia (WF-06).**
4. **Compras — desenvolvimento e homologação de fornecedor (WF-05).**
5. **Serviços — chamado e ordem técnica (WF-10).**
6. **Showroom (WF-07)**, depois Marketing (WF-08), PLM (WF-09), PMO e Inovação (WF-16).
7. Demais domínios ESTENDER, na ordem de valor para a operação.

**Andamento dos cortes**

| Corte | Situação | Onde |
|---|---|---|
| 1. RH — Competências e PDI + F01 | feito | `modules/desenvolvimento`, [desenvolvimento-pessoas.md](../desenvolvimento-pessoas.md) |
| 1b. Domínio 14 completo (universidade, capacidade, carreira, onboarding, desempenho, Pessoas 360, vagas, SST) | feito | `modules/desenvolvimento`, `folha/sst_*` |
| 2. Engenharia Bontempo + briefing, desenvolvimento técnico, revisões presas ao hash, liberação e aceite (IJPX-006) | feito | `modules/engenharia` (`tecnico*`), [engenharia-bontempo.md](../engenharia-bontempo.md) |
| 2b. Projetos: linha de base, entregável versionado, aceite técnico, revisão por mudança, contratos/empresas | feito | `projetos/extensoes.py` |
| 3. Qualidade — tratamento da NC e eficácia da CAPA (WF-06) | feito | `qualidade/tratamento.py`, [qualidade-wf06.md](../qualidade-wf06.md) |
| 4. Compras — desenvolvimento e homologação de fornecedor (WF-05), exceção para bloqueado | feito | `compras/fornecedor_ciclo.py`, [compras-desenvolvimento-fornecedor.md](../compras-desenvolvimento-fornecedor.md) |
| 5. Serviços — OS em campo e aceite do cliente (WF-10) | feito | `servicos/campo.py`, [servicos-campo.md](../servicos-campo.md) |
| 6. Showroom, Marketing, PLM, PMO, Inovação, BPM e TI (31 a 35) | feito | `modules/expansao`, [expansao-dominios.md](../expansao-dominios.md) |
| 6b. Fluxos F01–F18 (eventos nos pontos de origem, invariantes de borda, monitor) e saneamento F17 | feito | `integracoes/fluxos.py`, `cadastros/saneamento.py`, [fluxos-integracao.md](../fluxos-integracao.md) |
| 7. Demais domínios ESTENDER | em andamento: 01 a 13 feitos | [corte7-estender.md](corte7-estender.md) |

Peça transversal entregue no corte 1: `integracoes/dominio.py` publica eventos de domínio no outbox existente com o
envelope da v6 (`event_id`, versão do agregado, `correlation_id`, `causation_id`), idempotente pela versão.

## 7. Riscos

- A v5 é proposta (tipos e rotas sugeridos); cada corte precisa de validação do setor dono antes de virar regra.
- `row_version` em tabelas já existentes muda contratos de API: será aplicado primeiro só nas entidades novas.
- Integrações de saída (eSocial, bancos, SEFAZ) seguem em homologação/simulado; nenhum teste dispara operação real.
