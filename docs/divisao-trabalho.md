# Divisão de trabalho — fechamento do sistema (Claude 1 × Claude 2)

Fonte de verdade para as duas frentes trabalharem **ao mesmo tempo** sem se atropelar nem gastar token
fazendo a mesma coisa. A seção 0 é a divisão vigente; as seções 1 a 9 são a divisão original (Claude × Codex,
2026-10-22) e continuam valendo no que a seção 0 não muda: critério de pronto (5), regras de arquivos
compartilhados (6) e ciclo de entrega (7).

## 0. Divisão vigente — Claude 1 × Claude 2 (2026-10-28)

### 0.1 Onde estamos

Medido em 2026-10-28 com `catalogo.telas()` e `catalogo.cobertura_referencias()` na branch `lane-a`:

| Lane do código | Telas em aberto (parcial + não iniciada) | Itens de caderno em aberto |
|---|---:|---:|
| A | 0 — fechada | 0 — fechada |
| B | 24 (4 + 20) | 12 (7 + 5) |
| C | 60 (10 + 50) | 32 (8 + 24) |
| D | 65 (20 + 45) | 31 (16 + 15) |
| **Total** | **149** | **75** |

Já fechados desde a divisão original: RH/folha, LGPD, gestão documental, compras, logística, serviços (falta 1
parcial) e toda a lane A.

### 0.2 Quem faz o quê

As letras A–D continuam no código (`LANE_POR_DOMINIO`, `cobertura_cadernos.py`) e servem de medição. A
única exceção é **Projetos e obras**, que é `D` no código mas fica com o Claude 2 (depende de compras e
estoque).

| | Claude 1 — pessoas, cliente e análise + integração | Claude 2 — operação, suprimento e obra |
|---|---|---|
| Lanes do código | B inteira + D sem Projetos | C inteira + Projetos e obras |
| Telas em aberto | **77** | **72** |
| Itens de caderno | **38** | **37** |
| Branch | `claude-1` (pasta principal) | `claude-2` (worktree `.worktrees/claude-2`) |

**Claude 1 — telas, na ordem:**
1. Segurança e identidades (3 parciais + 7) — escopo por registro, matriz de conflitos, permissão temporária,
   histórico de concessões, SSO/SCIM, provisionamento automático.
2. Administração técnica (1 parcial + 13) — extensões, execuções de rotinas, central de configurações,
   operação (filas, agendamentos, saúde), incidentes, gestão de configurações.
3. Comercial, CRM e vendas (9 parciais + 3) — leads, oportunidades (kanban), orçamento interno, política de
   descontos, simulador de margem, trocas, metas, extrato e pagamento de comissão, catálogo B2B, RevOps.
4. Contratos e jurídico (4 parciais + 6) — inclui contrato recorrente e importação de contratos.
5. Portal do cliente e e-commerce (11).
6. Portal de fornecedores (8) — lê cotações e pedidos por `compras.service`, **não edita** `compras`.
7. Serviços e assistência técnica (1 parcial).
8. BI analytics (1 parcial + 10) — **por último**, porque lê todos os módulos: painéis executivos,
   relatórios gerenciais e agendados, construtor visual, desvios, auditoria de dados, rastreio até o
   documento, previsão.

**Claude 2 — telas, na ordem:**
1. Estoque e WMS (7 parciais + 8) — primeiro, porque produção e qualidade dependem: separação, expedição,
   saldo bloqueado e bloqueio de consumo do reservado, inventário com recontagem, lotes e séries, trânsito,
   abastecimento, consignação, containers, rastreio por lote, **disponível a prometer** (interface que o
   Claude 1 usa no comercial).
2. Patrimônio (3 parciais + 7) — aquisição pela nota, incorporação por obra, amortização e exaustão,
   transferências, benfeitorias, reavaliações, inventário patrimonial, seguros, relatórios.
3. Manutenção e facilities (10) — padrão de tela **calendário** (preventiva); conexão Patrimônio → Manutenção.
4. Qualidade e conformidade (11).
5. Produção e MRP (14).
6. Projetos e obras (5 parciais + 7) — conexões Projetos → Compras e Projetos → Financeiro, importação de
   projetos.

**Itens de caderno:** cada um fica com quem é dono da tela/domínio. Em `cobertura_cadernos.py`, o Claude 1
edita as linhas `"B"` e `"D"`; o Claude 2 edita as linhas `"C"` **e** as linhas `"D"` de projetos (submódulo
"projetos", conexões "projetos → compras" e "projetos → financeiro", importação "projetos") e a de
"saldo; falta disponível a prometer".

### 0.3 Pastas de cada um

- **Claude 1:** `seguranca` (telas novas), `movimentos` (só vendas), `consultas`, `formalizacao`, `servicos`,
  e as novas `administracao`, `comercial`, `contratos`, `portal_cliente`, `portal_fornecedor`, `bi`.
  Também é dono da plataforma e dos módulos da antiga lane A (fechados): `core`, `security.py`,
  `database.py`, `crud.py`, `common.py`, `financeiro`, `fiscal`, `contabil`, `bancario`, `integracoes`,
  `workflow`, `atlas`.
- **Claude 2:** `compras`, `estoque`, `patrimonio`, `logistica`, e as novas `producao`, `qualidade`,
  `manutencao`, `projetos`.

Se o Claude 2 precisar mudar algo da plataforma ou de `financeiro`/`contabil`, usa o serviço existente; se
não houver, deixa a necessidade escrita na observação da cobertura e avisa no fim do bloco. O Claude 1 só
mexe em `estoque.service` pedindo ao Claude 2.

### 0.4 Regras para não gastar token em dobro

- **Um só integra.** Só o Claude 1 faz merge na `main`, sobe o Docker e roda a validação ponta a ponta. O
  Claude 2 não sobe Docker (evita portas em conflito e build repetido).
- **Teste no tamanho certo.** Durante o trabalho, cada um roda só os testes do próprio módulo
  (`pytest tests/test_<modulo>*.py`). Suíte completa e `npm run build` só no fim de cada bloco.
- **Não reler o que não é seu.** Cada um lê esta seção, `docs/padroes-desenvolvimento.md` e o doc do módulo
  em que está. Não abrir os módulos do outro além da assinatura do serviço que vai usar.
- **Um bloco por vez, commit no fim.** Um domínio da lista por vez; commit na própria branch quando o bloco
  passar no critério de pronto (seção 5). O Claude 1 faz merge do `claude-2` quando receber o aviso.
- **Arquivos compartilhados** seguem a seção 6, com o comentário `# claude-1` ou `# claude-2` no bloco.

### 0.5 Preparação (uma vez)

```
git add -A && git commit -m "Divisão Claude 1 × Claude 2"   # na lane-a
git branch claude-1 lane-a
git worktree add .worktrees/claude-2 -b claude-2 lane-a
git checkout claude-1                                        # pasta principal
```

Os worktrees antigos do Codex (`.worktrees/codex-*`) e dos agentes (`.claude/worktrees/agent-*`) estão
parados, sem alteração pendente, e podem ser removidos com `git worktree remove`.

### 0.6 Briefing para colar no Claude 2

> Você é o Claude 2 do repositório `C:\Users\admin\Downloads\totvs-eng-revers`. Trabalhe **só** no worktree
> `.worktrees\claude-2`, branch `claude-2`. Leia a seção 0 de `docs/divisao-trabalho.md` (o que é seu, o que
> não é e as regras para não gastar token em dobro), depois `docs/padroes-desenvolvimento.md`. Siga a sua
> ordem: Estoque e WMS → Patrimônio → Manutenção → Qualidade → Produção e MRP → Projetos e obras. Para cada
> tela e item de caderno seu, entregue rota, permissão, tela, teste e a linha em `atlas/cobertura.py` ou
> `atlas/cobertura_cadernos.py` (critério de pronto, seção 5). Só escreva nas suas pastas; nos arquivos
> compartilhados, só blocos marcados `# claude-2`. Não suba Docker e não faça merge na `main`. Durante o
> trabalho rode só os testes do módulo; no fim de cada bloco, `pytest` completo e `npm run build`, commit e
> um resumo de quantas telas e itens fecharam.

### 0.7 Briefing para o Claude 1

> Você é o Claude 1 do mesmo repositório, na pasta principal, branch `claude-1`. Mesmo procedimento, na sua
> ordem: Segurança e identidades → Administração técnica → Comercial/CRM → Contratos → Portal do cliente →
> Portal de fornecedores → Serviços → BI. Você também integra: a cada aviso do Claude 2, merge do `claude-2`,
> suíte completa, Docker e `GET /api/atlas/resumo` com o número subindo.

### 0.8 Duas contas (2026-10-29) — onde o Claude 2 parou

O Claude 1 e o Claude 2 rodavam na mesma conta e dividiam o mesmo limite de uso. A partir daqui, o
**Claude 2 roda em outra conta**, com pasta de configuração própria (`CLAUDE_CONFIG_DIR`); ver 0.9.

| Bloco do Claude 2 | Branch / worktree | Situação |
|---|---|---|
| Estoque e WMS (ERP-0063 a 0079) | `claude-2` → já na `claude-1` | **pronto**, 17 telas implementado |
| Qualidade e conformidade (11 telas) | `c2-qualidade` / `.worktrees/c2-qualidade` | WIP `4e1113e`: backend + `tests/test_qualidade.py`; falta rodar testes, tela, Atlas e doc |
| Projetos e obras (12 telas) | `c2-projetos` / `.worktrees/c2-projetos` | WIP `8ed54c3`: backend (~3.900 linhas); falta registro no `main.py`, permissões, testes, tela, Atlas e doc |
| Produção e MRP (14 telas) | `c2-producao` / `.worktrees/c2-producao` | WIP `fc29e5f`: models + backend (~2.600 linhas); falta registro, permissões, testes, tela, Atlas e doc |
| Patrimônio (10 telas) | `c2-patrimonio` / `.worktrees/c2-patrimonio` | WIP `00a56f0`: backend de gestão (~2.900 linhas); falta registro, permissões, testes, tela, Atlas e doc |
| Manutenção e facilities (10 telas) | `c2-patrimonio` (mesma branch, depois de Patrimônio) | não iniciado |

Os commits WIP **não** passaram pelo critério de pronto e não entram na `claude-1` até fecharem.

**Ordem para a outra conta (um bloco por vez, para não estourar o limite):** Qualidade → Projetos →
Produção → Patrimônio → Manutenção. Em cada um: `git merge claude-1` na branch antes de começar, terminar o
que falta, commit, `git merge <branch>` na `claude-2` e avisar o Claude 1 com o hash.

### 0.9 Como abrir o Claude 2 na outra conta

Cada conta precisa de uma pasta de configuração própria; senão as duas sessões usam o mesmo login.

**Pelo VS Code (recomendado):**

1. Dar dois cliques em **Abrir VS Code - Claude 2.cmd**, na Área de Trabalho (cópia em `.worktrees\`). Ele
   abre uma **segunda janela do VS Code, independente**, no worktree `claude-2`, com
   `CLAUDE_CONFIG_DIR=C:\Users\admin\.claude-conta2` e perfil próprio
   (`--user-data-dir C:\Users\admin\.vscode-conta2`). Sem o perfil próprio, a janela nova seria só mais uma
   janela do VS Code já aberto e usaria o login da conta do Claude 1.
2. Na primeira vez, abrir o painel do Claude nessa janela e entrar com a **outra** conta.
3. Colar o briefing 0.10.

**Pelo terminal:** `.worktrees\abrir-claude-2.ps1` abre o Claude em modo texto com a mesma pasta de
configuração.

O Claude 1 continua na janela de sempre do VS Code, na pasta principal, com a conta atual. Não entrar com a
outra conta nessa janela: isso troca o login de todas as sessões que usam `C:\Users\admin\.claude`.

### 0.10 Briefing para colar no Claude 2 (outra conta)

> Você é o Claude 2 do repositório `C:\Users\admin\Downloads\totvs-eng-revers`. Leia a seção 0 inteira de
> `docs/divisao-trabalho.md` (principalmente 0.8) e `docs/padroes-desenvolvimento.md`; `docs/estoque-wms.md` é
> o exemplo de bloco pronto. Trabalhe um bloco por vez, na ordem Qualidade → Projetos → Produção →
> Patrimônio → Manutenção, cada um no próprio worktree (`.worktrees\c2-qualidade`, `c2-projetos`,
> `c2-producao`, `c2-patrimonio`), continuando o commit WIP que já está lá — leia o que existe antes de
> escrever. Antes de cada bloco, `git merge claude-1` na branch do bloco. Entregue cada tela e item de caderno
> pelo critério da seção 5: rota, permissão (`# claude-2 — <módulo>` em `seguranca/recursos.py`), registro
> no `main.py`, tela no `App.tsx`, teste com caminho feliz e erro 422, linha em `atlas/cobertura.py` /
> `cobertura_cadernos.py` e `docs/<modulo>.md`. Testes na pasta `backend` do worktree:
> `PYTHONIOENCODING=utf-8 ../../../backend/.venv/Scripts/python.exe -m pytest -q tests/test_<modulo>.py
> tests/test_atlas.py tests/test_auditoria_rotas.py`; tipos em `frontend`: `npx tsc --noEmit -p .`. Não
> suba Docker, não abra subagentes em paralelo e não escreva nas pastas do Claude 1. Ao fechar o bloco:
> descarte `frontend/tsconfig.tsbuildinfo`, commit (sem "WIP"), `git merge <branch>` no worktree
> `.worktrees\claude-2` e diga ao usuário o hash para ele repassar ao Claude 1.

### 0.11 Redesign UX/UI (2026-10-29)

Com os módulos fechados, a próxima frente é o redesign das telas e o desempenho. A divisão, as fases, os
portões de aprovação, as branches (`redesign` e `c2-redesign`), os arquivos de cada um e os briefings estão em
`docs/redesign-ux.md`. Em resumo: o Claude 1 faz a fundação do Design System, o piloto (Formalização de vendas)
e os grupos de cliente, pessoas e plataforma; o Claude 2 faz a auditoria, a medição de desempenho, a ferramenta
de regressão e os grupos de operação, suprimento e finanças.

## 1. O que já está feito

### 1.1 Módulos no ar

| Módulo | Pasta | O que cobre |
|---|---|---|
| Cadastros, Core, Segurança | `cadastros`, `core`, `seguranca` | parceiros, produtos, coligadas, filiais, usuários, perfis, política de senha, sessões, auditoria |
| Movimentos, Compras, Estoque | `movimentos`, `compras`, `estoque` | tipos de movimento, pedidos e notas, requisição → cotação → OC, custo médio, kardex |
| Fiscal | `fiscal` | regras de tributação, ICMS/ST/DIFAL/IPI/PIS/COFINS, livros, apuração, NF-e completa |
| Financeiro | `financeiro` | títulos, baixas, estorno, adiantamento, acordo, contas, extrato, fluxo de caixa |
| Contábil, Patrimônio, Folha | `contabil`, `patrimonio`, `folha` | plano, lançamentos, DRE/balanço; depreciação; INSS/IRRF, férias, 13º, rescisões |
| Consultas | `consultas` | consultas SQL, cubos, exportação |
| Atlas | `atlas` | catálogo de 415 telas, 9.330 campos, cadernos do briefing, cobertura |
| Workflow | `workflow` | alçadas, tarefas, delegação, escalonamento, exceção, trilha |
| Integrações | `integracoes` | API pública v1, idempotência, outbox, webhooks, monitor |
| Importação | `importacao` | central de cargas com 8 entidades, simulação, reversão, reconciliação |
| Bancário | `bancario` | convênios, favorecidos, lotes, CNAB 240, retorno, conciliação |
| Portal do solicitante | `portal` | compra, despesa, pagamento, reembolso, linha do tempo |
| Comercial IJP | `formalizacao` | dossiê, formalização multimarca, fluxos por marca, pendências, Salesforce/Focco |

187 testes passam. O sistema sobe com `docker compose up -d --build`.

### 1.2 O que está pela metade

`backend/app/modules/financeiro_gestao/models.py` existe com 6 tabelas (programação, cobrança,
recorrentes, empréstimos, prestação de contas), mas **sem** serviço, rota, teste nem registro no
`main.py`. É ponto de partida da lane A.

## 2. O que falta

### 2.1 Telas do Atlas

| Situação | Telas | Campos |
|---|---:|---:|
| Implementado | 101 | — |
| Parcial | 94 | 2.266 |
| Não iniciado | 220 | 4.659 |

### 2.2 Cadernos do briefing (`Atlas → Regras e integrações`)

Hoje a página só mostra o briefing; não diz o que está implementado. Itens a cobrir:

| Caderno | Itens |
|---|---:|
| Submódulos | 283 |
| Matriz de regras | 34 transições, 15 situações, 4 invariantes |
| Conexões entre setores | 23 conexões |
| Importações | 31 áreas (8 implementadas) |
| Integração bancária | 7 modelos de conexão, 7 submódulos |
| APIs e integrações | 12 submódulos, 6 rotas |
| Padrões de tela | 12 tipos de tela, 8 abas do documento financeiro |

## 3. Divisão

Regra: **cada lane é dona de pastas inteiras.** Duas lanes nunca escrevem no mesmo módulo. Itens dos
cadernos ficam com a lane dona do domínio. Telas parciais ficam com a lane da tela.

### Lane A — Claude: dinheiro, imposto, plataforma e integração final

**Telas (90 em aberto):** Financeiro (10 + 9 parciais), Fiscal (12 + 4), Contabilidade (5 + 3),
Controladoria (9), Administração corporativa (5 + 3), Workflow (1 + 5), Integrações (2 + 6) e as parciais de
Bancário, Importação e Cadastros mestres. Workflow e Integrações ficam na lane A porque são plataforma usada
por todas as lanes.

**Cadernos:**
- Integração bancária inteira: cobrança (boleto a receber), CNAB 400, OFX, Pix cobrança, SFTP/API
  configurável, comprovantes.
- APIs e integrações: rota `POST /v1/financeiro/solicitacoes-pagamento`, catálogo de APIs com versões,
  teste de contrato, recepção pública de webhook de banco/PSP.
- Importações financeiras, fiscais e contábeis: extratos, regras fiscais, XML em lote, saldos contábeis,
  configurações, histórico legado.
- Matriz de regras e conexões dos domínios financeiro, fiscal e contábil.
- Submódulos de financeiro, fiscal e contábil (cash pooling, cessão e antecipação de recebíveis,
  garantias, câmbio, aplicações, créditos fiscais, intercompany, consolidação, fechamento assistido).
- Padrões de tela: as 8 abas do título financeiro, tela de conciliação lado a lado, **editor visual de
  fluxos** (fica comigo porque mexe no motor de workflow que todas as lanes usam).

**Plataforma (só eu altero):** `core`, `security.py`, `database.py`, `crud.py`, `common.py`,
`financeiro`, `fiscal`, `contabil`, `bancario`, `integracoes`, `workflow`, `atlas`.

**Integração:** merge das branches, suíte completa, Docker e validação ponta a ponta a cada ciclo.

**Primeira entrega:** a coluna de situação nos cadernos (item 4), para que todo o resto seja medido.

### Lane B — Codex: pessoas, governança e infraestrutura

**Telas (60 em aberto):** RH/DP e folha (14 + 3), Administração técnica (13 + 1), Segurança e identidades
(7 + 3), LGPD (10), Gestão documental (9).

**Cadernos:** importações de perfis, ponto, férias e rescisões; conexão RH → Segurança (provisionar e
revogar acesso na admissão/desligamento); regras de funcionário transferido (histórico de lotação e
salário), folha fechada (reabertura controlada) e usuário desprovisionado; submódulos de RH, identidades,
consentimentos, auditoria, incidentes e configurações; padrão de tela **organizador de anexos**.

**Pastas da lane:** `folha`, `seguranca` (só telas novas, sem mexer em `security.py`), e as novas
`administracao`, `lgpd`, `documentos`.

### Lane C — Codex: operação e suprimento

**Telas (76):** Produção e MRP (14), Estoque e WMS (8 + 6), Compras (10 + 7), Qualidade (11),
Manutenção (10), Patrimônio (7 + 3).

**Cadernos:** importações de preços, compras, fornecedores e patrimônio; conexões Compras → Estoque,
Estoque → Contábil (usar `contabil.service`), Patrimônio → Manutenção; regras de cotação expirada,
fornecedor bloqueado, estoque reservado, inventário com contagem e recontagem, compra parcial com
encerramento de saldo; submódulos de compras, estoque, WMS e patrimônio; padrão de tela **calendário**
(manutenção preventiva).

**Pastas da lane:** `compras`, `estoque`, `patrimonio`, e as novas `producao`, `qualidade`, `manutencao`.

### Lane D — Codex: cliente, campo e análise

**Telas (86):** Logística (10), Serviços e assistência (8 + 3), Projetos e obras (7), Contratos e
jurídico (6 + 4), BI (10 + 1), Portal do cliente (11), Portal de fornecedores (8), Comercial/CRM (3).

**Cadernos:** importações de orçamentos, vendas, projetos e contratos; conexões Projetos → Compras,
Projetos → Financeiro, BI → todos; submódulos de comercial, logística, projetos, contratos e serviços;
padrão de tela **kanban** (oportunidades e chamados).

**Pastas da lane:** `movimentos` (só vendas), `consultas`, `formalizacao`, e as novas `logistica`,
`servicos`, `projetos`, `contratos`, `portal_cliente`, `portal_fornecedor`.

### Resumo

Medido pela coluna de situação (`GET /api/atlas/resumo` → `telas_por_lane` e `cadernos.por_lane`):

| Lane | Dono | Telas em aberto (parcial + não iniciada) | Itens de caderno em aberto |
|---|---|---:|---:|
| A | Claude | 90 (46 + 44) | 128 (54 + 74) |
| B | Codex | 60 (7 + 53) | 52 (15 + 37) |
| C | Codex | 77 (17 + 60) | 66 (23 + 43) |
| D | Codex | 87 (24 + 63) | 39 (19 + 20) |

A lane de cada tela vem de `LANE_POR_DOMINIO` em `atlas/cobertura.py`; a de cada item de caderno, da
própria linha em `atlas/cobertura_cadernos.py`.

## 4. Medição comum (entregue)

`backend/app/modules/atlas/cobertura_cadernos.py` tem uma linha por item de caderno, na ordem do JSON:
`(situação, lane, rota, o que falta)`. A página `Atlas → Regras e integrações` mostra a situação, a lane e a
lacuna de cada item, com filtros por situação e lane e o percentual por lane. `GET
/api/atlas/referencias/cobertura` devolve o mesmo dado. O teste `test_cobertura_dos_cadernos_alinha_...`
falha se uma lista ganhar item sem linha, se um item parcial não tiver lacuna escrita ou se um domínio
ficar sem dono. Cada lane atualiza **só as linhas dos seus itens**.

## 5. Critério de pronto

Uma tela ou item está pronto quando, cumulativamente:

1. **API** com a operação mínima: listar, consultar, incluir, alterar e a ação de estado do domínio.
2. **Permissão** registrada em `seguranca/recursos.py`.
3. **Tela** com lista, formulário na ordem das abas do contrato e ações de estado.
4. **Testes**: um caminho feliz e um erro de negócio por tela.
5. **Atlas**: linha em `cobertura.py` (ou `cobertura_cadernos.py`) como `implementado`. Se não cobre tudo,
   `parcial` com a lacuna escrita.
6. **Documentação** do módulo em `docs/`.

"Parcial com lacuna escrita" conta como entregue. "Não iniciado" não conta. Quando a lacuna depende de
terceiros (leiaute SPED vigente, credencial de banco, licença de API), escrever isso na observação.

## 6. Regras para trabalhar ao mesmo tempo

| Arquivo compartilhado | Regra |
|---|---|
| `seguranca/recursos.py` | cada lane só adiciona um bloco próprio com comentário `# lane X` |
| `main.py` | só adiciona o router do módulo, em ordem alfabética |
| `frontend/src/App.tsx` | só adiciona entradas em `MENU` e `ROTAS` no grupo da lane |
| `atlas/cobertura.py` e `cobertura_cadernos.py` | só edita as linhas dos itens da própria lane |
| `seed.py` | dados de demonstração em função própria (`demo_lane_x`) chamada no fim de `demo` |

- **Branches:** `lane-a`, `lane-b`, `lane-c`, `lane-d`. Merge na `main` a cada bloco entregue, com a
  suíte completa verde antes. **Pré-requisito:** a pasta ainda não é um repositório git. Antes de
  começar, `git init` e um commit inicial do estado atual; sem isso, as duas frentes editando a mesma
  pasta ao mesmo tempo sobrescrevem o trabalho uma da outra.
- **Esquema:** tabela nova pelo `create_all`. Coluna nova em tabela existente deve aparecer em
  `tools/sincronizar_esquema.py` antes do merge.
- **Dependências:** uma lane que precisa de regra de outra pede a interface, não reimplementa.
  Compras → títulos a pagar (C→A), folha → financeiro e contábil (B→A), contratos e comissões → títulos
  (D→A). Se a lane A mudar assinatura de `financeiro.service`, `contabil.service` ou `estoque.service`,
  avisa antes do merge.

## 7. Ciclo de entrega

A cada bloco (sugestão: um domínio por vez):

1. `pytest` completo verde na branch;
2. `npm run build` sem erro;
3. `docker compose up -d --build` e `GET /api/health` respondendo;
4. `GET /api/atlas/resumo` mostrando o número subindo.

Integração pela lane A: merge das quatro branches, suíte completa, Docker e
`tools/demo_formalizacao_ijp.py`.

## 8. Briefing para colar no Codex (histórico — substituído pela seção 0.6)

> Você é responsável pelas lanes B, C e D do repositório `C:\Users\admin\Downloads\totvs-eng-revers`.
> Leia primeiro `docs/divisao-trabalho.md` (o que é seu, o que não é, critério de pronto e regras de
> colisão), depois `docs/atlas-erp.md`, `docs/modulos-transversais.md` e `docs/comercial-ijp.md`.
> Trabalhe uma lane por vez, na ordem B → C → D, cada uma em sua branch. Para cada tela do Atlas e cada
> item de caderno da sua lane, entregue rota, permissão, tela, teste e a linha atualizada em
> `atlas/cobertura.py` ou `atlas/cobertura_cadernos.py`. Só escreva nas pastas da sua lane; nos arquivos
> compartilhados, só adicione blocos marcados com a sua lane. Não altere `core`, `security.py`,
> `database.py`, `crud.py`, `common.py`, `financeiro`, `fiscal`, `contabil`, `bancario`, `integracoes`,
> `workflow` nem `atlas` (fora das linhas de cobertura dos seus itens). Se precisar de uma regra desses
> módulos, use o serviço existente. Ao fim de cada bloco rode `pytest` completo e `npm run build`.

## 9. Tamanho real

São 314 telas e cerca de 360 itens de caderno. Com o critério mínimo acima, isso é trabalho de semanas
para as duas frentes juntas, não de um turno. Cada entrega vai dizer quantas telas e itens fecharam e
quantos faltam.
