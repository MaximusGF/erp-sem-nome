# Redesign UX/UI do ERP — divisão Claude 1 × Claude 2 (2026-10-29)

> **Atualização 2026-11-03 — o Claude 2 faz todas as telas.** O usuário pediu que o redesign do sistema inteiro
> fique com o Claude 2, agrupando os submódulos e sem deixar nenhuma funcionalidade de fora. A divisão por metades
> das seções 2 a 7 fica como histórico. **O Claude 1 não mexe no frontend do redesign** enquanto a branch
> `redesign` (worktree `.worktrees/redesign`) não for aprovada e integrada por ele.
>
> **Feito na `redesign`:**
> - Design System da marca e casca do app com navegação por 15 áreas e submódulos (as 426 telas preservadas);
> - busca rápida, favoritos e recentes, Início e visões gerais de área em bento;
> - páginas sob demanda (JavaScript inicial de 2.853 KB para 250 KB) e cache de cadastros;
> - Modal e Cadastro acessíveis, e os 252 `confirm`/`prompt`/`alert` trocados por diálogos acessíveis;
> - piloto: Formalização de vendas com etapas, próxima ação e bloqueios explicados;
> - pedidos e notas (compra, venda e estoque — `MovimentoForm`/`Movimentos`): resumo, etapas conforme o tipo
>   (pedido × documento com efeitos), próxima ação com os botões do passo, campos agrupados, frete recolhido,
>   impostos por item sob demanda, barra de salvar fixa e aviso de alteração não salva; na lista, o pedido fica
>   à mostra e os demais tipos vão para "Outro documento";
> - contas a pagar e a receber (`Titulos`): atalhos de vencimento, status legível, linha abre a ficha, barra de
>   seleção para agrupar, e agrupar/estornar em formulário com campo de data (antes eram caixas de texto
>   "AAAA-MM-DD");
> - selos de status legíveis em 39 telas (`rotuloCodigo`: `EM_COTACAO` → "Em cotação"); filtros e classes
>   continuam no código;
> - trilha "onde estou" também nas telas de detalhe fora do menu (`useTelaPai`);
> - requisições de compra: etapas (rascunho → aprovação → cotação → ordem → concluída), próxima ação com os botões
>   do passo e formulário em blocos;
> - 45 formulários em janela de estoque/WMS, manutenção, produção, projetos e qualidade deixaram de picar os campos
>   em abas (havia campo obrigatório escondido em aba, ex.: "Documento de origem *" na entrada de materiais): agora
>   são seções empilhadas com título; as telas de consulta continuam com abas;
> - `Cadastro` aceita `grupo` por campo; Clientes e fornecedores e Produtos em blocos (mesmos 41 campos).
>
> **Redesign global (briefing "REDESIGN GLOBAL UX/UI", 2026-11-03):**
> - inventário de cobertura a partir do código: 437 rotas (430 internas, 6 páginas públicas e o redirecionamento `*`), 426 telas no menu, todas com
>   rota e com recurso de permissão existente no backend (338); 4 rotas internas fora do menu por natureza (Início,
>   visão da área, detalhe do documento, atalho do calendário de manutenção);
> - casca com **navegação híbrida**: trilho fixo das 15 áreas + painel contextual da área (submódulos e telas, filtro
>   na área), sem submenu em cascata; computador, notebook/tablet (painel por cima) e celular (gaveta);
> - topo com busca **universal** (telas + clientes/fornecedores, produtos, pedidos e notas — só o que o perfil pode
>   consultar), atalhos (favoritos e recentes), avisos e **perfil** com **preferências** (densidade, texto grande,
>   painel fixo ou recolhido, vidro ou opaco, animações reduzidas);
> - padrões globais: indicador de carregamento em todas as telas (barra no topo e "carregando" no lugar de "nenhum
>   registro"), validação junto ao campo, proteção contra perda de dados (janela com algo digitado, documento com
>   alteração não salva, sair, fechar/recarregar a aba), gaveta lateral, coluna de ações presa à direita nas tabelas,
>   rótulo automático para campo sem nome;
> - cores fora dos tokens zeradas (kanban do CRM e de serviços, editor de fluxos, comparação de versões, linha do
>   tempo, calendário de manutenção, rastreio de integrações); exceções justificadas: código de barras e assinatura;
> - varredura automática das rotas internas no navegador (1440 px e 390 px) e matriz rota → componentes → status →
>   testes em `docs/matriz-rotas.md`;
> - defeito de backend achado pela varredura e corrigido na `claude-2` (`d010e70`): parâmetros do estoque criados
>   por duas requisições ao mesmo tempo davam 500.
>
> Detalhes em `docs/design-system.md` e `docs/matriz-rotas.md`.
>
> **Próximas fases:**
> 1. trocar o rótulo automático por `<label>` na própria tela nas telas apontadas pela matriz;
> 2. seguir a reorganização por tarefa (etapas e próxima ação) nos demais documentos com fluxo (serviços, contratos,
>    fiscal), com o inventário antes × depois;
> 3. aprovação do usuário e integração da `redesign` pelo Claude 1.

Plano para executar o briefing "REDESIGN UX/UI — ERP GRUPO IJP" (auditoria → Design System → componentes →
reorganização por tela → piloto → regressão → migração gradual) com as duas frentes ao mesmo tempo, mais o pedido
de **sistema rápido**.

**Restrição principal (vale para os dois):** não reescrever o ERP inteiro e não mudar regra de negócio, fluxo entre
setores, campo obrigatório, permissão, cálculo, contrato de API ou persistência. Campo não some por estética:
é reorganizado. Nada do redesign entra na `claude-1` ou na `main` sem aprovação do usuário (seção 4).

## 1. Ponto de partida (medido em 2026-10-29, branch `claude-1` em `219e2df`)

| Item | Hoje |
|---|---|
| Rotas de tela no `App.tsx` | 428 |
| Itens de menu | 426, em 35 grupos |
| Arquivos de página | 76 (`frontend/src/pages`, ~32,3 mil linhas) |
| Estilo | um CSS global (`styles.css`, 207 linhas), sem tokens nem biblioteca de UI |
| Componentes compartilhados | 7 (`Cadastro`, `Modal`, `FichaDominio`, `TituloFicha`, `LinhaDoTempo`, `DrillConta`, `Notificacoes`) e os helpers de tela em `pages/estoque_wms.tsx` |
| JavaScript do build | **um arquivo só, 2,66 MB (549 KB com gzip)**: o primeiro acesso baixa as 428 telas |

A auditoria completa (Etapa 1) ainda não foi feita: é a primeira tarefa do Claude 2 (seção 3).

## 2. Quem redesenha o quê

A divisão do redesign é por **grupo do menu**, para cada um ficar com áreas inteiras do ponto de vista do usuário.
Ela vale só para as telas (frontend). **A posse do backend não muda** (seção 0.3 de `divisao-trabalho.md`).

| Claude 1 — cliente, pessoas e plataforma | Itens | Claude 2 — operação, suprimento e finanças | Itens |
|---|---:|---|---:|
| Cadastros | 16 | Compras | 25 |
| Comercial IJP e Vendas (inclui o **piloto**) | 7 | Estoque | 22 |
| CRM e vendas | 18 | Logística | 13 |
| Serviços | 11 | Produção e MRP | 16 |
| Contratos e jurídico | 12 | Qualidade | 12 |
| Portais externos e Portal | 10 | Manutenção | 11 |
| RH / Folha | 29 | Projetos e obras | 14 |
| Documentos e Privacidade | 18 | Patrimônio | 14 |
| Aprovações | 7 | Financeiro | 20 |
| Análise e BI e inteligência | 14 | Bancário e Cobrança | 9 |
| Integrações e Atlas do ERP | 16 | Tesouraria e Controladoria | 15 |
| Segurança e Administração técnica | 32 | Contábil | 23 |
| Corporativo e Configurações | 14 | Fiscal | 28 |
| **Total** | **204** | **Total** | **222** |

Exceções, para não haver duas versões do mesmo componente:

- **Telas feitas com o componente genérico `Cadastro`** (arquivos `cadastros.tsx` e `cadastros_mestres.tsx`) ficam com
  o Claude 1 mesmo quando aparecem em grupo do Claude 2: 10 delas estão em Fiscal, Financeiro, Contábil, Estoque e
  Patrimônio. O redesign é feito uma vez, no componente.
- **`Movimentos.tsx` e `MovimentoForm.tsx`** (documento de compra e de venda) ficam com o Claude 1.
- Com isso a carga efetiva fica em ~216 telas para o Claude 1, que também faz a fundação e o piloto, e ~210 para o
  Claude 2, que também faz a auditoria, a medição de desempenho e a regressão.

Além das telas:

| Claude 1 | Claude 2 |
|---|---|
| Fundação: tokens, componentes, casca do app (menu, cabeçalho, navegação) | Etapa 1 — auditoria completa das 428 telas |
| Desempenho da plataforma: carregamento sob demanda, cache de cadastros | Medição de desempenho (frontend e backend) e lista de gargalos por dono |
| Piloto: Formalização de vendas (`/comercial/formalizacoes`, arquivo do Claude 1) | Ferramenta de regressão visual, funcional e de acessibilidade (e2e) |
| Painel inicial (`/`) em bento grid e tela de login | Comparação antes × depois e regressão do piloto (Etapa 6) |

## 3. Fases e portões de aprovação

### Fase 1 — auditoria e fundação (em paralelo)

**Claude 1 — Etapas 2 e 3 e a parte de plataforma do "sistema rápido":**

1. **Tokens** em `frontend/src/design/tokens.css` (propriedades CSS):
   - cores: neutros, marca do Grupo IJP e semânticas de sucesso, aviso, erro e informação, cada uma com o par
     texto/fundo validado em 4.5:1;
   - tipografia: família, escala, peso e altura de linha;
   - espaçamento em escala de 4 px, raios e elevação;
   - **transparência só em dois níveis** (barra fixa de navegação e sobreposições como modal e popover), nunca em
     tabela, formulário ou texto longo; precisa de alternativa sem `backdrop-filter` e respeitar
     `prefers-reduced-transparency`;
   - estados: hover, foco visível ≥ 3:1, ativo, desabilitado e erro;
   - movimento com `prefers-reduced-motion`.
2. **Componentes** em `frontend/src/design/`:
   - estrutura da tela: `PageHeader` (título, contexto e uma ação primária), `ActionBar` (ações secundárias e
     perigosas em menu), `Tabs` acessíveis;
   - dados: `DataTable` (ordenação, paginação, linha clicável por teclado, estados vazio, carregando e erro),
     `FilterBar` (filtros principais à vista e "mais filtros" recolhido);
   - formulário: `Form`, `FormSection`, `Field` (rótulo, ajuda, erro no campo e obrigatório escrito, não só com
     "*"), `Stepper` e `Wizard`;
   - situação e indicadores: `StatusBadge` (cor + texto), `KpiTile` e `BentoGrid`;
   - fluxo: `Timeline` (substitui `Eventos` e `LinhaDoTempo`), `ApprovalPanel` (quem aprova, segregação, motivo),
     `BlockedNotice` (por que está bloqueado e o que fazer);
   - mensagens: `ValidationSummary` (o 422 do backend levado ao campo), `Toast`, `Skeleton`, `EmptyState`;
   - diálogos: `Modal` e `Drawer` com foco preso, Esc e retorno do foco, `ConfirmDialog` e `PromptDialog` (substituem
     `confirm()` e `prompt()`).
3. **Casca do app:**
   - menu lateral com busca, recentes e grupos recolhíveis;
   - breadcrumb e cabeçalho com coligada e filial;
   - contexto preservado: filtros e seleção na URL, então voltar não perde o lugar.
4. **Convivência:** o visual novo vale só dentro da classe raiz `.ds`, que a tela migrada aplica. O `styles.css`
   antigo fica intocado até a última tela migrar; as telas não migradas não mudam de aparência.
5. **Desempenho da plataforma** (sem mudar contrato de API):
   - `React.lazy` por arquivo de página no `App.tsx`, com `Suspense` e `Skeleton`, e um chunk por grupo;
   - cache com deduplicação e validade curta no `api.ts` para os cadastros que quase toda tela busca (produtos,
     parceiros, contas, usuários, locais);
   - pré-carregamento do grupo ao passar o mouse no menu;
   - **meta: JavaScript inicial ≤ 200 KB com gzip (hoje 549 KB)**, e nenhuma tela baixa código de outro grupo.
6. **Catálogo vivo** na rota `/design-system` (só para administrador), com todos os componentes e estados, e
   `docs/design-system.md`.

**Claude 2 — Etapa 1 e as ferramentas de medição** (nenhum código de tela é alterado nesta fase):

1. **Auditoria** em `docs/redesign/auditoria.md`, com `docs/redesign/inventario-telas.csv`. O inventário tem uma linha
   por rota: arquivo, componente, grupo, recurso de permissão, tarefa principal, padrão de tela, nº de campos, abas,
   campos condicionais e problemas. A auditoria cobre:
   - estilos inline e componentes reimplementados nas páginas;
   - navegação, formulários extensos, problemas visuais e pontos de confusão;
   - quantas vezes cada página usa `prompt()` e `confirm()`;
   - amostra WCAG 2.2 AA com contraste calculado nas cores reais.
2. **Desempenho:**
   - `tools/medir_desempenho.py`: sem Docker, no banco demo em memória como os testes, mede tempo e nº de queries
     dos GETs de cada tela;
   - `docs/redesign/desempenho.md`: gargalos (consultas linha a linha, listas sem paginação, painéis pesados,
     índices faltando) separados por dono da pasta. Cada um corrige no backend só o que é seu; as pastas da antiga
     lane A são do Claude 1.
3. **Ferramenta de regressão** em `frontend/e2e/`, com `package.json` próprio (Playwright + axe-core), sem mexer no
   `package.json` do frontend. Sobe o backend (uvicorn com banco demo) e o `vite preview` em portas próprias, e tem:
   - **smoke** de todas as rotas: sem erro de console nem HTTP 5xx;
   - **inventário de campos por tela** (nome, rótulo, obrigatório, tipo) em JSON, para provar que nenhum campo sumiu;
   - capturas em 1440, 1024 e 390 px;
   - axe WCAG 2.2 AA e o tempo até a tela ficar pronta;
   - o comando `comparar <branch-antes> <branch-depois>`, que gera o relatório antes × depois.

**Portão 1 (usuário):** aprova a auditoria, os tokens e o catálogo de componentes.

### Fase 2 — piloto (Formalização de vendas)

- **Claude 1:**
  - Etapa 4 da tela em `docs/redesign/telas/formalizacao.md`, com os 10 pontos do briefing (tarefa principal, campos
    preservados, agrupamento, condicionais no lugar certo, etapa atual e próxima ação, avançado para quem tem
    permissão, sem cartões repetidos, contexto preservado, bloqueios explicados, fluxo entre setores intacto);
  - implementação (Etapa 5) na branch `redesign`.
- **Claude 2:** Etapa 6 do piloto.
  - Roteiro e testes Playwright do fluxo ponta a ponta: todos os campos, eventos, validações, estados, APIs,
    permissões (perfil sem permissão incluído), cálculos, gravação, responsividade e acessibilidade.
  - Comparação `claude-1` × `redesign` em `docs/redesign/piloto-comparacao.md`, com capturas, campos, axe e tempo.

**Portão 2 (usuário):** aprova o piloto. Só então a `redesign` entra na `claude-1` e começa a migração.

### Fase 3 — migração gradual (em paralelo, um grupo por vez)

Ordem do Claude 1:
1. Cadastros (o componente `Cadastro` migra ~25 telas de uma vez)
2. Comercial IJP e Vendas
3. CRM
4. Serviços
5. Contratos
6. RH / Folha
7. Aprovações
8. Documentos e Privacidade
9. BI e Análise
10. Portais e Portal
11. Integrações e Atlas
12. Segurança, Administração, Configurações e Corporativo

Ordem do Claude 2:
1. Compras
2. Estoque
3. Financeiro
4. Fiscal
5. Contábil
6. Bancário, Cobrança, Tesouraria e Controladoria
7. Logística
8. Produção
9. Qualidade
10. Manutenção
11. Projetos
12. Patrimônio

Em cada grupo:

1. especificação da Etapa 4 em `docs/redesign/telas/<grupo>.md` (os 10 pontos, tela a tela);
2. migração usando só componentes do Design System. Se faltar componente, o pedido vai ao Claude 1 em
   `docs/redesign/pedidos.md`; não se cria variação local;
3. critério de pronto da seção 6;
4. commit do grupo na própria branch, comparação para o usuário (**portão por grupo**) e integração pelo Claude 1.

## 4. Branches

- `redesign`: criada pelo Claude 1 a partir da `claude-1`. Fundação, piloto e migração do Claude 1.
- `c2-redesign`: do Claude 2, worktree `.worktrees/c2-redesign`, criada a partir da `redesign`. Antes de cada grupo,
  `git merge redesign`; no fim, commit e aviso com o hash. O Claude 1 faz o merge na `redesign`.
- A `redesign` só entra na `claude-1` (e daí na `main`) depois do Portão 2 e, na Fase 3, de cada portão de grupo.
  Até lá, `claude-1` e `claude-2` seguem recebendo só correções.

## 5. Regras para não se atropelar

| Arquivos | Quem mexe |
|---|---|
| `frontend/src/design/*`, `styles.css`, `components/*`, `App.tsx`, `api.ts`, `auth.tsx`, `main.tsx` | só o Claude 1 |
| `frontend/e2e/*`, `tools/medir_desempenho.py`, `docs/redesign/auditoria.md`, `inventario-telas.csv`, `desempenho.md`, `piloto-comparacao.md` | só o Claude 2 |
| páginas (`frontend/src/pages/*`) | cada um só as do seu grupo (seção 2) |
| `docs/redesign/pedidos.md` | os dois, cada pedido com `# claude-1` ou `# claude-2` |
| backend | ninguém muda contrato; correção de desempenho só nas próprias pastas |

- Os helpers de `pages/estoque_wms.tsx` (`Abas`, `Sel`, `Grade`, `Situacao`, `useCad`, `useLista`, `Eventos`) ficam
  como estão até o Claude 2 migrar as telas que os usam. Depois viram reexportação dos componentes do Design System.
- Os testes de backend existentes não mudam e continuam verdes: o redesign é só de frontend.
- Durante o trabalho, cada um roda só os e2e do próprio grupo; a suíte completa (pytest, build e smoke de todas as
  rotas) roda no fim de cada grupo.

## 6. Critério de pronto de cada grupo redesenhado (Etapa 6)

1. **Campos:** o inventário de campos depois é igual ao de antes (nenhum campo, obrigatoriedade ou opção a menos);
   qualquer diferença está justificada na especificação da tela.
2. **Funcional:** e2e do fluxo principal do grupo verde, incluindo um erro 422 mostrado no campo certo e um perfil
   sem permissão que não vê a ação.
3. **API:** nenhuma mudança de contrato (o diff do backend é vazio, salvo correção de desempenho do próprio dono);
   pytest completo verde.
4. **Acessibilidade:** axe WCAG 2.2 AA sem violação séria ou crítica; navegação por teclado no fluxo principal; nenhum
   `prompt()` ou `confirm()`.
5. **Responsivo:** capturas em 1440, 1024 e 390 px sem quebra e sem rolagem horizontal fora das tabelas.
6. **Desempenho:** o chunk do grupo é carregado só por ele; o tempo até a tela pronta não piora.
7. **Comparação** antes × depois anexada ao aviso do grupo.

## 7. Briefings

**Claude 1:**

> Leia `docs/redesign-ux.md` inteiro. Você faz a fundação do Design System (tokens, componentes, casca do app,
> carregamento sob demanda e cache de cadastros), o piloto da Formalização de vendas e, depois do Portão 2, a
> migração dos seus grupos, na ordem da seção 3. Trabalhe na branch `redesign`, criada a partir da `claude-1`. O
> visual novo vale só dentro da classe raiz `.ds`. Não mude contrato de API nem regra de negócio. Integre o
> `c2-redesign` quando o Claude 2 avisar. Nada entra na `claude-1` sem a aprovação do usuário.

**Claude 2:**

> Leia `docs/redesign-ux.md` inteiro. Crie o worktree `.worktrees/c2-redesign` (branch `c2-redesign`) a partir da
> `redesign`; enquanto ela não existir, parta da `claude-1`. Na Fase 1, sem alterar código de tela:
> - auditoria completa (`docs/redesign/auditoria.md` e `inventario-telas.csv`);
> - medição de desempenho (`tools/medir_desempenho.py` e `docs/redesign/desempenho.md`);
> - ferramenta de regressão em `frontend/e2e/`.
>
> Na Fase 2, regressão e comparação do piloto. Na Fase 3, migração dos seus grupos, na ordem da seção 3, com o
> critério de pronto da seção 6. Só escreva nos seus arquivos (seção 5); se faltar componente, peça ao Claude 1 em
> `docs/redesign/pedidos.md`.
