# ERP — Documento de engenharia para desenvolvedores

Como o sistema foi construído, por que foi construído assim e como mantê-lo e estendê-lo sem quebrar o que existe.
Público: desenvolvedores e arquitetos que vão manter, auditar ou evoluir o ERP.

| Item | Valor |
|---|---|
| Repositório | `totvs-eng-revers` (branch de integração `main`) |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2 |
| Banco | PostgreSQL 16 em produção; SQLite em memória nos testes |
| Interface | React 18, TypeScript 5, Vite 5, React Router 6 (sem biblioteca de componentes) |
| Execução | Docker Compose: `db`, `backend` (uvicorn :8000), `frontend` (nginx :8080 com proxy `/api`) |
| Documentos de apoio | [padroes-desenvolvimento.md](../padroes-desenvolvimento.md), [arquitetura-modulos.md](../arquitetura-modulos.md), [referencia/](../referencia/) |

---

## 1. Origem dos requisitos e processo de engenharia

### 1.1 De onde vêm os requisitos

O ERP foi construído do zero. Não houve engenharia reversa de código: a organização segue a linha RM (coligada e
filial, tipos de movimento, eventos contábeis, perfis por sistema), mas as regras vêm da legislação brasileira, das
normas contábeis e da documentação pública.

A especificação funcional é o **Atlas ERP 360**, carregado dentro do próprio sistema:

| Artefato | Conteúdo | Onde está no código |
|---|---|---|
| Catálogo de telas | 415 telas em 30 domínios, cada uma com objetivo, campos, regras e integrações | `app/modules/atlas/catalogo.py` (gerado por `tools/gerar_catalogo_atlas.py` a partir das planilhas `Atlas_ERP_*.xlsx`) |
| Contrato de campos | 9.330 ocorrências de campo com obrigatoriedade, condição, validação, origem e efeito | idem |
| Matriz de regras | regra × entidade × estado × ação × efeito, com casos de teste | idem |
| Cadernos do briefing | linhas de conexão entre setores, importações, integração bancária, contratos de API | `app/modules/atlas/cobertura_cadernos.py` |

### 1.2 Rastreabilidade

Cada tela do catálogo tem situação (`implementado`, `parcial`, `nao_iniciado`), rota da interface e observação de
lacuna, em `app/modules/atlas/cobertura.py`. Cada linha dos cadernos tem situação (I, P, N), lane responsável, rota e
observação em `cobertura_cadernos.py`.

- **No sistema:** o menu **Atlas do ERP** mostra a cobertura ao vivo.
- **Em documento:** `docs/referencia/telas.md` lista a mesma cobertura, gerada pelo código.
- **Teste:** `tests/test_atlas.py` garante que toda tela marcada como implementada aponta para uma rota existente.

### 1.3 Organização do trabalho

O desenvolvimento foi dividido em **lanes** (frentes) por domínio, documentadas em
[divisao-trabalho.md](../divisao-trabalho.md):

| Lane | Escopo |
|---|---|
| A | Núcleo: cadastros, financeiro, contábil, fiscal, bancário, cobrança, workflow, integrações, importação, plataforma |
| B | Pessoas e governança: RH/folha, ponto, segurança, documentos, LGPD |
| C | Operações: compras, estoque/WMS, produção, qualidade, manutenção, patrimônio |
| D | Relacionamento: comercial/CRM, logística, serviços, contratos, projetos, portais, BI |

As frentes rodaram em paralelo, cada uma num `git worktree` próprio (`.claude/worktrees/`), e foram integradas
por merge na branch `lane-a`, que avança a `main` por fast-forward. Os conflitos ficam quase só nos pontos de
registro compartilhados (seção 4.4), porque cada domínio mora na sua pasta.

### 1.4 Definição de pronto

Uma tela só é marcada como `implementado` quando:

1. as regras do contrato de campos e da matriz de regras estão no `service.py` (e não só na interface);
2. a rota tem permissão (`perm(RECURSO, acao)`) e respeita o escopo de coligada e filial;
3. há teste automatizado do fluxo feliz **e** das recusas de regra (422);
4. a interface existe no menu e na rota indicada na cobertura;
5. o Atlas e o documento do domínio (`docs/<dominio>.md`) foram atualizados, incluindo as lacunas conhecidas.

Quando falta algum desses pontos, a tela fica `parcial` e a observação diz o que falta.

---

## 2. Requisitos não funcionais e como são atendidos

| Requisito | Decisão de projeto |
|---|---|
| Integridade transacional | Serviços só dão `flush`; a rota confirma (`commit`). Uma operação composta (nota → estoque → título → contabilidade) grava tudo ou nada. Importação usa savepoint por linha. |
| Multiempresa | Todo dado operacional tem `coligada_id` e, quando fiscal ou operacional, `filial_id`. O contexto da requisição resolve o escopo; fora dele a resposta é 404. |
| Segurança | Sessão em tabela (revogável), senha com bcrypt, política de senha configurável, bloqueio por tentativas, inatividade, permissão por ação, auditoria de requisições e de alterações de dados. |
| Rastreabilidade | Log de alterações campo a campo (`auditoria_alteracoes`), log de requisições (`auditoria`), trilhas de eventos por domínio (ex.: eventos de requisição de compra, de chamado). |
| Precisão monetária | `Numeric(15,2)` para valores e `Numeric(15,4)` para preços e quantidades; `Decimal` em todo cálculo; `app.common.q()` arredonda meio-para-cima. |
| Idempotência | API pública com `Idempotency-Key`; importação deduplica por hash do arquivo e por chave externa da linha; rotinas do agendador não repetem o que já fizeram. |
| Operação sem rede externa | NF-e em modo `SIMULADO` assina de verdade e autoriza localmente; SMTP opcional; conectores e bancos são configuráveis. |
| Evolução de esquema sem perda | `tools/sincronizar_esquema.py` só acrescenta (tabela nova e `ADD COLUMN`); nunca remove nem troca tipo. |
| Testabilidade | Regras puras isoladas (motores de cálculo fiscal e de folha); banco SQLite em memória restaurado de um modelo por teste. |

---

## 3. Arquitetura

### 3.1 Estilo

**Monólito modular.** Um único processo de API com módulos de domínio isolados por pasta, que se falam **pela
camada de serviço**, nunca por SQL direto na tabela de outro módulo. É um único banco, então não há transação
distribuída, e os limites de módulo ficam claros o bastante para extrair um serviço no futuro se for preciso.

```
 Navegador ──HTTPS──▶ nginx (frontend :8080)
                        │  /            → SPA React (arquivos estáticos)
                        │  /api/*       → proxy
                        ▼
                     FastAPI (backend :8000)
                        ├─ middlewares: CORS · auditoria de requisições · trace da API pública
                        ├─ /api/auth, /api/...   → routers dos módulos (JWT + sessão)
                        ├─ /api/v1/...           → API pública (X-API-Key)
                        ├─ /api/publico/...      → links públicos (assinatura, verificação, cobrança)
                        ├─ agendador interno (asyncio) → rotinas periódicas
                        ▼
                     PostgreSQL 16 (volume pgdata)
```

### 3.2 Visão de componentes

| Camada | Responsabilidade | Exemplos |
|---|---|---|
| Interface | Telas, formulários, tabelas; nenhuma regra de negócio que não esteja também no backend | `frontend/src/pages/*.tsx` |
| HTTP | Validação de entrada (Pydantic), permissão, escopo, commit, tradução de erro | `modules/*/router*.py` |
| Serviço | Regras de negócio, orquestração entre módulos, `RegraNegocio` → 422 | `modules/*/service.py` e arquivos de domínio |
| Motores puros | Cálculo sem banco: tributos, folha, SLA, CNAB | `fiscal/calculo.py`, `folha/calculo.py`, `bancario/cnab*.py` |
| Persistência | Modelos SQLAlchemy, sessão, eventos de auditoria | `modules/*/models*.py`, `app/database.py`, `app/auditoria.py` |
| Transversal | Segurança, workflow/alçadas, integrações, importação, documentos, notificações | `seguranca`, `workflow`, `integracoes`, `importacao`, `documentos` |

### 3.3 Mapa de módulos

```
backend/app/
  main.py            criação do app, middlewares, tratamento de erro, registro de todos os routers
  config.py          configuração por variável de ambiente
  database.py        engine, SessionLocal, Base, Timestamped
  security.py        senha (bcrypt), sessão + JWT, usuário corrente
  auditoria.py       log de requisições e de alterações
  agendador.py       rotinas periódicas
  common.py          validadores (CPF, CNPJ alfanumérico, PIS, IE, GTIN, CFOP, chave NF-e), arredondamento, rateio
  seed.py            empresa de demonstração (SEED_DEMO=true)
  modules/<dominio>/ models · service · router · schemas
backend/tools/       sincronizar_esquema, gerar_referencia, gerar_catalogo_atlas, especificacao_dominio
backend/tests/       pytest (SQLite em memória)
frontend/src/
  App.tsx            ROTAS (carregamento preguiçoso)
  navegacao.ts       menu: áreas, grupos e telas com o recurso de permissão
  api.ts             cliente HTTP (token, coligada, filial, tratamento de 401)
  auth.tsx           contexto de login, troca de senha, seleção de empresa e filial
  components/        componentes compartilhados
  pages/             uma página (ou grupo de páginas) por domínio
```

O fluxo entre módulos (movimento → estoque, financeiro, contábil, fiscal; folha → contábil; patrimônio → contábil)
está desenhado em [arquitetura-modulos.md](../arquitetura-modulos.md), com a tabela "quem chama quem".

---

## 4. Backend em detalhe

### 4.1 Padrão de um módulo

```python
# models.py
class Chamado(Timestamped, Base):          # id, criado_em, atualizado_em
    __tablename__ = "srv_chamados"
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    ...

# service.py
def mover(db: Session, c: Chamado, estado: str) -> Chamado:
    if estado not in TRANSICOES[c.estado]:
        raise RegraNegocio(f"Transição {c.estado} → {estado} não permitida")   # → HTTP 422
    c.estado = estado
    db.flush()                                                                  # nunca commit aqui
    return c

# router.py
@router.post("/chamados/{id}/mover")
def mover(id: int, dados: MoverIn, ctx: Contexto = Depends(perm("SRV_CHAMADOS", "alterar")),
          db: Session = Depends(get_db)):
    c = _chamado(db, id, ctx)              # 404 se fora da coligada/filiais do usuário
    service.mover(db, c, dados.estado)
    db.commit()
    return saida(c)
```

### 4.2 Erros

| Situação | Exceção | HTTP |
|---|---|---|
| Regra de negócio violada | `RegraNegocio("mensagem para o usuário")` | 422 `{"detail": "..."}` |
| Entrada mal formada | validação Pydantic | 422 com a lista de campos |
| Violação de unicidade ou chave estrangeira | `IntegrityError`, traduzido por handler em `main.py` | 409 com mensagem legível |
| Registro fora do escopo ou inexistente | `HTTPException(404)` | 404 |
| Sem permissão | `perm()` | 403 |
| Sessão inválida, expirada ou inativa | `security._sessao` | 401 |

As mensagens de `RegraNegocio` são escritas para o usuário final, em português, dizendo o que fazer.

### 4.3 Contexto, escopo e usuário

`perm(recurso, acao)` devolve um `Contexto` com `usuario`, `coligada` (cabeçalho `X-Coligada-Id`), `filial`
(`X-Filial-Id`, opcional), `filiais_ids` (as permitidas ao usuário) e `exigir_filial()`. O id do usuário também vai
para `db.info["usuario_id"]`, de onde serviços e auditoria o leem sem receber parâmetro.

### 4.4 Pontos de registro compartilhados

| O que registrar | Arquivo |
|---|---|
| Router novo | tupla de routers em `app/main.py` |
| Recurso de permissão | `RECURSOS` em `app/modules/seguranca/recursos.py`, num bloco comentado do domínio |
| Menu e rota da interface | `MENU` e `ROTAS` em `frontend/src/App.tsx` |
| Cobertura do Atlas | `atlas/cobertura.py` (telas) e `atlas/cobertura_cadernos.py` (linhas dos cadernos) |
| Rotina periódica | `ROTINAS` em `app/agendador.py` |
| Entidade de importação | `ENTIDADES` (arquivos `importacao/entidades*.py`) |

### 4.5 Transações compostas e integração entre módulos

A rota abre uma transação; o serviço do domínio chama os serviços dos outros domínios, que também só fazem
`flush`. Exemplos:

- **Conclusão de movimento:** `movimentos.concluir` chama estoque (custo médio, kardex), financeiro (parcelas),
  contábil (eventos do tipo de movimento) e fiscal (livros). Se a contabilização falhar, nada é gravado.
- **Recebimento de compras:** o aceite lança o estoque uma vez; a liberação da nota em três vias gera o título. A
  mesma NF-e não pode também ser escriturada na fila do Fiscal com efeito de estoque ou financeiro, e vice-versa
  (`compras.execucao._exigir_xml_nao_escriturado_com_estoque` e `fiscal.entradas_xml._exigir_fora_do_compras`).
- **Importação:** cada linha roda num `begin_nested()` (savepoint): a linha inválida volta sozinha e as outras
  seguem.

### 4.6 Agendador

`app/agendador.py` roda dentro do processo da API a cada `AGENDADOR_INTERVALO` segundos (padrão 300). Cada rotina
abre a própria sessão, confirma sozinha e registra a execução em `wkf_execucoes_rotina`; uma falha não derruba as
outras. Com vários workers ou réplicas, só o líder (advisory lock do PostgreSQL) roda as rotinas, e cada rotina
respeita a habilitação e o cron da tela Tarefas agendadas ([implantacao-producao.md](../implantacao-producao.md)).

| Rotina | O que faz |
|---|---|
| `escalonar_workflow` | Escala etapas de aprovação vencidas |
| `avisar_atrasos` | Notifica aprovadores de prazos vencidos |
| `entregar_outbox` | Entrega eventos e webhooks pendentes |
| `expirar_pix` | Expira cobranças Pix vencidas |
| `regua_cobranca` | Executa a régua de cobrança do dia |
| `coletar_retornos` | Coleta retornos bancários (pasta/SFTP) |
| `sincronizar_agregadores` | Busca extrato pelo agregador de Open Finance |
| `importacoes_agendadas` | Roda conectores de importação agendados |
| `sla_chamados` | Escala chamados de serviço pelo SLA |
| `auditoria_retencao` | Arquiva (gzip + SHA-256) e exclui em lotes a auditoria além da retenção, só o que já foi selado |

Qualquer rotina pode ser disparada manualmente por `POST /api/workflow/rotinas/{nome}/executar`, e o histórico
fica em `GET /api/workflow/rotinas/execucoes`.

---

## 5. Segurança

### 5.1 Autenticação

- **Senha:** bcrypt com sal por usuário. A política de senha (`politica_senha`) define tamanho mínimo,
  maiúscula, minúscula, número, especial, validade (90 dias), histórico (5 senhas que não podem se repetir),
  tentativas antes do bloqueio (5) e tempo de bloqueio (15 min).
- **Sessão:** o login cria um registro em `sessoes` (com `jti`, IP, expiração e último uso) e devolve um JWT HS256
  que carrega só `sub`, `jti`, escopo e expiração. Toda requisição confere a sessão no banco, então logout e
  revogação valem na hora.
- **Expiração:** a sessão dura `sessao_minutos` (480) e cai por inatividade depois de `inatividade_minutos` (60),
  com a mensagem "Sessão encerrada por inatividade".
- **Troca obrigatória:** usuário com senha expirada ou marcada para troca recebe um token de escopo restrito, que
  só serve para trocar a senha (403 "Troque a senha para continuar" no resto).

### 5.2 Autorização

- **Recursos e ações:** cada recurso pertence a um **sistema** (módulo) e admite um conjunto de ações
  (`consultar`, `incluir`, `alterar`, `excluir`, `aprovar`, `baixar`, `estornar`, ...).
- **Perfis:** um perfil pertence a um sistema e concede, por recurso, um subconjunto das ações. O usuário recebe
  um perfil por coligada e sistema. O administrador tem tudo.
- **Matriz completa:** [referencia/permissoes.md](../referencia/permissoes.md).
- **Segregação de funções:** quando o processo exige segregação, o workflow impede que quem solicitou aprove a
  própria solicitação, salvo exceção autorizada e registrada. Na alçada de compras, o mesmo usuário não vota duas
  vezes.

### 5.3 Isolamento entre empresas

Toda consulta filtra por `coligada_id` do contexto, ou por `filial_id in ctx.filiais_ids`. Acessar um registro de
outra coligada pelo id devolve 404, nunca o dado. Há testes de isolamento por domínio (ex.: `test_lgpd.py`).

Desde 27/11/2026, por decisão da diretoria, cada empresa vê e mexe só nos próprios dados. São três camadas:

1. **Regra de cada rota:** continua como acima. Ela é a regra fina: empresa atual, filial e escopo por registro.
2. **Filtro central (`app/isolamento.py`):**
   - Ao montar o contexto de um usuário não administrador, `get_ctx` chama `isolamento.ativar`.
   - Daí em diante, a sessão do banco esconde, em **toda** consulta do ORM (inclusive `db.get` e relacionamentos), as linhas de empresas fora do acesso dele.
   - Tabela com `coligada_id`: só as empresas do usuário, mais as linhas vazias ("do grupo"). Tabela só com `filial_id`: só as filiais dessas empresas.
   - Ficam de fora: o administrador, as rotinas automáticas, o portal externo, a API `/v1` e as tabelas que decidem permissão (`isolamento.ISENTAS`).
   - Para ver tudo de propósito: `.execution_options(todas_empresas=True)`, com justificativa no código.
3. **Cadastros do grupo (`app/grupo.py`):**
   - `coligada_id` vazio = do grupo: todas as empresas veem e usam, só o administrador altera, exclui ou distribui.
   - Preenchido = da empresa. O cadastro novo nasce na empresa de quem cria; o administrador pode escolher.
   - No CRUD genérico: `crud_router(..., grupo=True)`. Em rota própria: `grupo.clausula_visivel`, `grupo.exigir_alteravel` e `grupo.coligada_do_novo`.
   - A distribuição fica em `/api/grupo/distribuicao`, só para o administrador, e na tela `/config/cadastros-grupo`.

Ao criar um cadastro novo, use `app/grupo.py`; nunca deixe um cadastro compartilhado sem decisão explícita.
O dossiê comercial é exceção documentada: ele aparece para a empresa dona e para as empresas que têm formalização
nele, e cada uma vê só as próprias formalizações. Crédito do cliente e visão 360 contam só os títulos da empresa
(`cadastros/mestres.da_empresa`).

`tests/test_isolamento_empresas.py` percorre as 396 tabelas com empresa ou filial e todas as rotas GET sem parâmetro.
Ele precisa continuar passando a cada mudança. Relatório do pentest que originou a regra: `docs/v10/strix_triagem_2026-11-26.md`.

### 5.4 Auditoria

- **Requisições:** `AuditoriaMiddleware` grava toda mutação (POST, PUT, PATCH, DELETE, exceto login) e toda
  execução sensível (consultas SQL, cubos, exportações) em `auditoria`, com usuário, IP, rota, status, duração,
  coligada e filial.
- **Alterações de dados:** um evento `before_flush` do SQLAlchemy grava em `auditoria_alteracoes` o valor
  anterior e o novo de cada campo alterado. Campos sensíveis (`senha_hash`, certificados, segredos, XML) não são
  gravados, e tabelas de alto volume (kardex, saldos, sessões) ficam de fora.
- **Retenção:** as duas tabelas têm prazo em meses (`AUDITORIA_RETENCAO_MESES` 24, `AUDITORIA_ALTERACOES_RETENCAO_MESES`
  72); o excedente vai para arquivos comprimidos com hash e a cadeia do log imutável continua verificável
  ([implantacao-producao.md](../implantacao-producao.md)).

### 5.5 Segredos e dados pessoais

- **Segredos:** certificados A1 e segredos de integração são criptografados com `ENCRYPTION_KEY`. Sem a chave, o
  sistema não decifra os certificados, então guarde-a fora do banco.
- **API pública:** autentica por `X-API-Key`. O segredo não é guardado, só o hash, e a chave é mostrada uma única
  vez, na criação. Webhooks de entrada conferem HMAC-SHA256 no
  cabeçalho `X-Assinatura`, com comparação em tempo constante.
- **LGPD:** inventário de tratamento, bases legais, consentimentos, pedidos do titular com prazo, anonimização e
  relatório de impacto ficam no módulo LGPD ([lgpd.md](../lgpd.md)).
- **Swagger:** a documentação interativa da API só abre com `ENABLE_DOCS=true`.

---

## 6. Dados

### 6.1 Convenções

| Convenção | Regra |
|---|---|
| Nome de tabela | português, plural; domínios novos usam prefixo (`cmp_`, `rh_`, `log_`, `srv_`, `doc_`, `lgpd_`, `imp_`, `wkf_`, `fis_`) |
| Chave primária | `id` inteiro; `Timestamped` acrescenta `criado_em` e `atualizado_em` |
| Dinheiro | `Numeric(15,2)`; preço e quantidade `Numeric(15,4)` |
| Situação | `String` curta com valores documentados no comentário da coluna (ex.: `ABERTO | APROVADO | CONCLUIDO`) |
| Unicidade de negócio | `UniqueConstraint` explícita (ex.: perfil por sistema e código, preço por tabela e produto) |
| Exclusão | dado com histórico não é excluído: é inativado, cancelado ou estornado |

O dicionário completo (299+ tabelas, colunas, tipos, chaves e únicos compostos) é gerado do código em
[referencia/modelo-dados.md](../referencia/modelo-dados.md).

### 6.2 Evolução do esquema

Não há migrações versionadas. O esquema nasce do `Base.metadata.create_all` e evolui com
`tools/sincronizar_esquema.py`, que compara os modelos com o banco e:

- sem argumento, mostra as diferenças (tabelas e colunas que faltam);
- com `--aplicar`, cria tabelas novas e faz `ADD COLUMN` (colunas novas entram como anuláveis ou com padrão).

Ele **nunca** remove coluna, troca tipo ou apaga dado. Mudança destrutiva (renomear, trocar tipo) exige script
manual revisado e backup antes.

```bash
docker compose exec -T backend python tools/sincronizar_esquema.py            # simulação
docker compose exec -T backend python tools/sincronizar_esquema.py --aplicar  # aplica só adições
```

### 6.3 Dados de demonstração

Com `SEED_DEMO=true`, a primeira subida num banco vazio cria uma empresa fictícia completa: coligada, filiais,
plano de contas, parceiros, produtos, tipos de movimento, regras fiscais, funcionários, perfis de exemplo e alçadas.
Os valores fiscais de exemplo (MVA, alíquotas) precisam ser conferidos com a contabilidade antes do uso real.

---

## 7. Integrações

| Integração | Como funciona | Documento |
|---|---|---|
| API pública v1 | `/api/v1`, `X-API-Key` por sistema externo, `Idempotency-Key`, 409 em conflito de versão, trace distribuído | [modulos-transversais.md](../modulos-transversais.md), [plataforma.md](../plataforma.md) |
| Outbox e webhooks de saída | evento gravado na mesma transação do negócio; entrega assíncrona com assinatura HMAC, nova tentativa e dead-letter | idem |
| Central de importações | CSV/XLSX/ZIP, mapeamento de colunas, de-para, pré-validação, simulação, execução por linha, reversão, reconciliação, aprovação de carga, conectores agendados (Oracle, SQL Server, MySQL, PostgreSQL) | [importacao-migracao.md](../importacao-migracao.md) |
| NF-e / SEFAZ | XML 4.00, XMLDSig com o A1 da filial, autorização, cancelamento, CC-e, inutilização, DANFE; `FISCAL_SEFAZ_MODO=SIMULADO` ou `REAL` | [documentos-fiscais.md](../documentos-fiscais.md) |
| Bancos | CNAB 240/400 de pagamento e cobrança, retornos, OFX, Pix; API bancária e Open Finance por configuração | [canais-bancarios.md](../canais-bancarios.md), [cobranca-bancaria.md](../cobranca-bancaria.md) |
| E-mail | SMTP opcional (`SMTP_HOST`); sem SMTP, o aviso fica só na central de notificações | — |
| eSocial | eventos gerados e validados; assinatura A1 e envio ao webservice são lacuna conhecida | [folha-rh.md](../folha-rh.md) |

A referência de todas as rotas, com a permissão exigida por cada uma, está em
[referencia/api.md](../referencia/api.md) (mais de mil rotas).

---

## 8. Interface (frontend)

- **SPA** em React com TypeScript estrito. Não há biblioteca de componentes: o visual vem de `styles.css` e de
  componentes próprios em `components/`.
- **`api.ts`:** cliente HTTP único. Ele põe o token e os cabeçalhos de coligada e filial, converte erro 422 em
  mensagem e, no 401, volta ao login.
- **`auth.tsx`:** login, troca de senha obrigatória, seleção de coligada e filial.
- **`App.tsx`:** `MENU` (grupos e itens) e `ROTAS`. O menu mostra só o que as permissões do usuário liberam.
- **Páginas:** uma ou mais por domínio. Toda regra que a página aplica (habilitar botão, campo obrigatório)
  também existe no backend, e a página serve só de conforto.

Build: `npm run build` (`tsc -b && vite build`). O build falha com qualquer erro de tipo.

---

## 9. Testes

### 9.1 Estratégia

| Nível | O que cobre | Exemplo |
|---|---|---|
| Unidade (motores puros) | validadores (CPF, CNPJ alfanumérico, PIS, IE, GTIN, chave NF-e), cálculo de tributos e de juros | `test_validadores.py`, partes de `test_tesouraria.py` |
| Integração de API | rota → serviço → banco, com permissões e regras, fluxo feliz e recusas | quase todos os `test_<dominio>.py` |
| Fluxo ponta a ponta | processos que atravessam módulos (compra → estoque → título → contabilidade) | `test_fluxos.py`, `test_compras_p2p.py::test_ciclo_p2p_completo` |
| Contrato e cobertura | rotas do Atlas existem; toda rota tem permissão | `test_atlas.py`, `test_auditoria_rotas.py` |
| Isolamento | dado de uma coligada não aparece em outra | testes de isolamento por domínio |

### 9.2 Infraestrutura de teste

- `tests/conftest.py` sobe o app com SQLite em memória e cria a empresa de demonstração uma única vez.
- O banco pronto é copiado para um **modelo** (`sqlite3.backup`) e restaurado antes de cada teste. Isso levou a
  preparação de cerca de 6,5 s para 1,3 s por teste, e cada teste ainda começa de um banco limpo.
- Com o modelo restaurado, `app.state.banco_pronto = True` faz o `lifespan` pular `create_all` e o seed.
- A fixture `client` já vem autenticada como administrador (`admin@erp.local` / `Teste@1234`).

```bash
cd backend
.venv/Scripts/python -m pytest -q                      # tudo (SQLite)
.venv/Scripts/python -m pytest -q tests/test_compras_p2p.py -k dobro
TEST_DATABASE_URL=postgresql+psycopg://... pytest      # contra PostgreSQL
```

### 9.3 Regras para escrever teste

- Teste o comportamento pela API, como a interface usa, e não a função interna, salvo em motores puros.
- Para cada regra de negócio, teste também a recusa: status 422 e um trecho da mensagem.
- Datas relativas a `date.today()`. Quando a regra depende de calendário (feriado, dia útil), fixe a data no teste.
- Não dependa da ordem dos testes: cada um começa do banco modelo.

---

## 10. Implantação e operação

### 10.1 Subir

```bash
docker compose up -d --build
# Sistema: http://localhost:8080    API: http://localhost:8080/api/docs (com ENABLE_DOCS=true)
```

### 10.2 Variáveis de ambiente

| Variável | Padrão | Uso |
|---|---|---|
| `TZ` | `America/Manaus` | fuso de operação da aplicação, do contêiner e do PostgreSQL ([implantacao-producao.md](../implantacao-producao.md)) |
| `DATABASE_URL` | Postgres do compose | conexão do banco |
| `SECRET_KEY` | (troque) | assinatura do JWT |
| `ENCRYPTION_KEY` | (troque) | criptografia de certificados e segredos |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | `admin@erp.local` / `Admin@2026` | administrador criado na primeira subida |
| `SEED_DEMO` | `true` no compose | empresa de demonstração |
| `ENABLE_DOCS` | `true` no compose | Swagger |
| `TOKEN_MINUTES` | 480 | validade do token |
| `CORS_ORIGINS` | `http://localhost:5173` | origens permitidas (desenvolvimento com Vite) |
| `FISCAL_SEFAZ_MODO` / `FISCAL_AMBIENTE` | `SIMULADO` / 2 | NF-e real ou simulada; produção (1) ou homologação (2) |
| `SMTP_*` | vazio | envio de e-mail |
| `AGENDADOR_ATIVO` / `AGENDADOR_INTERVALO` | `true` / 300 | rotinas periódicas |
| `WEB_CONCURRENCY` | 2 | workers do uvicorn (o agendador roda só no líder) |
| `DB_POOL_SIZE` / `DB_MAX_OVERFLOW` / `DB_POOL_RECYCLE` / `DB_POOL_TIMEOUT` | 5 / 10 / 1800 / 30 | pool de conexões por worker |
| `CONSULTA_DB_USER` / `CONSULTA_DB_PASSWORD` | — | usuário somente leitura das consultas SQL e cubos |

Em produção, troque `SECRET_KEY`, `ENCRYPTION_KEY`, `ADMIN_PASSWORD` e `DB_PASSWORD`, desligue `SEED_DEMO` e
`ENABLE_DOCS`, e use HTTPS na frente do nginx.

### 10.3 Atualizar uma instalação com dados

1. Backup do banco (`pg_dump`).
2. `git pull` e `docker compose build backend frontend`.
3. `docker compose up -d --force-recreate backend frontend`. Recrie o frontend junto, porque o nginx guarda o
   endereço do backend antigo e responde 502 se só o backend mudar.
4. `docker compose exec -T backend python tools/sincronizar_esquema.py` (confira) e depois `--aplicar`.
5. `GET /api/health` e um login de teste.

Nunca use `docker compose down -v` num banco com dados: o `-v` apaga o volume.

### 10.4 Rede com inspeção HTTPS

Antivírus ou proxy que inspecionam HTTPS quebram o `pip` e o `npm` no build. Coloque o certificado raiz em
`certs/*.crt`: os dois Dockerfiles o instalam antes de baixar dependências.

---

## 11. Como acrescentar um domínio (checklist)

1. Leia a especificação do domínio: `python tools/especificacao_dominio.py "<Domínio>"` mostra campos, regras e
   integrações das telas em aberto. `--cadernos <lane>` mostra as linhas dos cadernos.
2. Crie `app/modules/<dominio>/` com `models.py`, `service.py`, `router.py`.
3. Acrescente os recursos em `seguranca/recursos.py` e o router em `main.py`.
4. Escreva os testes (fluxo feliz, recusas, isolamento) antes de marcar a tela como implementada.
5. Faça a página em `frontend/src/pages/`, registre a rota em `App.tsx` e o item de menu em `navegacao.ts`; rode `npx tsc --noEmit -p .`.
6. Atualize `atlas/cobertura.py`, `atlas/cobertura_cadernos.py` e `docs/<dominio>.md`, com as lacunas.
7. Rode a suíte inteira, regenere a referência (`python tools/gerar_referencia.py`) e, na instalação, rode o
   `sincronizar_esquema`.

Padrões completos de código e de escrita: [padroes-desenvolvimento.md](../padroes-desenvolvimento.md).

---

## 12. Catálogo de módulos

44 módulos em `backend/app/modules/`, cerca de 890 tabelas e 390 recursos de permissão em 17 sistemas de acesso.

| Área | Módulos | Destaques |
|---|---|---|
| Plataforma | `core`, `seguranca`, `administracao`, `plataforma`, `atlas`, `consultas`, `comunicacao`, `workflow` | Empresas/filiais, usuários, perfis, MFA, SoD, sessões; administração técnica e backups; Atlas (cobertura das 415 telas); motor de aprovação com delegação e SLA em dias úteis; chat |
| Corporativo e cadastros | `corporativo`, `cadastros`, `importacao`, `integracoes` | Organograma com versões e mudanças organizacionais (`estrutura.py`); políticas; governança de dados mestres (`governanca.py`), saneamento F17, complementos IJP One; importação idempotente; integrações, outbox, eventos de domínio, fluxos F01–F18, identidade entre sistemas |
| Comercial e serviços | `comercial`, `formalizacao`, `portal`, `portal_cliente`, `portal_fornecedor`, `servicos`, `contratos` | CRM, preço, carteira; dossiê e formalização IJP; portal do solicitante e catálogo de serviços internos; portais externos; OS em campo e aceite (WF-10); contratos e jurídico |
| Suprimentos | `compras`, `estoque`, `logistica` | P2P completo, sourcing, desenvolvimento de fornecedor (WF-05), complementos v5 (`dominio04.py`); WMS, inspeção de retorno; transporte, roteiros, containers |
| Produção e qualidade | `producao`, `qualidade`, `manutencao`, `patrimonio` | BOM, MRP, capacidade com manutenção (`capacidade_v5.py`); NC/CAPA (WF-06); manutenção e facilities; patrimônio |
| Projetos e engenharia | `projetos`, `engenharia` | Cronograma, linha de base, entregáveis; Engenharia Bontempo (IJPX-004 a 006) |
| Finanças | `financeiro`, `financeiro_gestao`, `tesouraria`, `bancario`, `cobranca`, `contabil`, `controladoria`, `fiscal` | Títulos, crédito (`credito_v5.py`), conciliação, lotes CNAB/API com hash, cobrança; contabilidade e fechamento; orçamento e rateio; NF-e, SPED, apuração, regras versionadas (`regras_escopo.py`, `dominio10.py`) |
| Pessoas | `folha`, `desenvolvimento` | Folha, ponto, eSocial, SST; competências, PDI, universidade, capacidade, carreira, desempenho |
| Conformidade e análise | `documentos`, `lgpd`, `bi` | Gestão documental com retenção e legal hold; LGPD; BI, alertas, catálogo de indicadores (`catalogo_v5.py`) |
| Expansão e inteligência | `expansao`, `inteligencia` | Motor comum dos domínios 31–35 (marketing, showroom, PLM, PMO, inovação, BPM, TI); IJP Intelligence (compromissos, simulação, riscos, CTP, mineração, configurador, passaporte) |

A reconciliação da especificação com o código está em `docs/ijp-one-v5/`: [fase-zero.md](../ijp-one-v5/fase-zero.md),
[corte7-estender.md](../ijp-one-v5/corte7-estender.md), [ijp-one-telas-backlog.md](../ijp-one-v5/ijp-one-telas-backlog.md)
e a [matriz das 415 telas](../ijp-one-v5/matriz-415-reconciliada.csv).

---

## 13. Referências geradas do código

Gere de novo depois de qualquer mudança de rota, modelo ou permissão: `python tools/gerar_referencia.py`.

| Documento | Conteúdo |
|---|---|
| [referencia/api.md](../referencia/api.md) | todas as rotas por módulo, com método, permissão e descrição |
| [referencia/modelo-dados.md](../referencia/modelo-dados.md) | todas as tabelas, colunas, tipos, chaves e únicos |
| [referencia/permissoes.md](../referencia/permissoes.md) | recursos por sistema e as ações de cada um |
| [referencia/telas.md](../referencia/telas.md) | cobertura do Atlas tela a tela, com rota e observação |

---

## 14. Extensões IJP One v5/v6 — padrões que se repetem

### 14.1 Eventos de domínio e fluxos

`integracoes/dominio.py::publicar_evento(db, tipo, agregado_tipo, agregado_id, versao, coligada_id=..., ...)` grava
no outbox existente (`int_eventos_saida`) com o envelope da v6 (`event_id`, versão do agregado, `correlation_id`,
`causation_id`, ator). A chave `agregado:id:vN` torna o evento idempotente. Publique **dentro da mesma transação**
do comando. `integracoes/fluxos.py` cataloga os 18 fluxos (F01–F18), com os ganchos nos pontos de origem e o
monitor em `GET /api/integracoes/fluxos`.

### 14.2 Regras de negócio recorrentes

| Regra | Como implementar | Exemplo |
|---|---|---|
| Quem pede não aprova | comparar `ctx.usuario.id` com o solicitante/criador e responder 403 | `cadastros/saneamento.py`, `financeiro/credito_v5.py` |
| Concorrência otimista | `versao` com `version_id_col`; a ação recebe `versao` e responde 409 se diferente | `inteligencia/models.py`, `corporativo/estrutura.py` |
| Mudança depois de aprovado = nova versão | estado imutável + registro novo com `versao` ou snapshot | `fiscal/regras_escopo.py`, `cadastros/governanca.py` (regras de qualidade) |
| Evidência para concluir | texto mínimo ou referência obrigatória na ação de concluir | compromissos, obrigações contratuais, NC de fornecimento |
| Histórico em vez de apagar | revogar/inativar/estornar; `DELETE` só para rascunho nunca usado | delegações, bloqueio de título |
| Simulação nunca grava | calcular sobre snapshot e gravar só o resultado da simulação | `inteligencia/compromissos.py::simular` |

### 14.3 Motor comum de expansão

`expansao/motor.py` define entidades por dados: `Campo`, `Grade`, `Transicao` (com guardas e efeitos) e
`Entidade`. Cada domínio novo é uma lista de definições (`definicoes_comercial.py`, `definicoes_gestao.py`) e
ganha automaticamente API (`/api/expansao/{tipo}`), validação, versão, anexos com hash, histórico, eventos e a tela
genérica `pages/expansao.tsx`.

### 14.4 Esquema e compatibilidade

- Mudanças de banco são **só aditivas**. Tabela nova nasce na subida (`create_all`); coluna nova ou alargada em
  tabela existente vai por `tools/sincronizar_esquema.py --aplicar` (adiciona e alarga, nunca remove).
- Colunas novas em tabela existente precisam de default ou aceitar nulo.
- Para estender uma tabela grande sem mexer nela, use tabela complementar 1:1 (ex.: `cad_produto_complemento`,
  `int_referencias_meta`, `fis_regras_escopo`).

### 14.5 Proteções da suíte de testes

- `tests/conftest.py` recusa no flush qualquer texto maior que o `VARCHAR` da coluna (o SQLite não recusa; o
  Postgres sim — foi isso que derrubou uma subida em 2026-11-06).
- `tests/test_integridade_modelos.py` recusa nome de classe de tabela repetido entre módulos (o registro do
  SQLAlchemy quebra relações por nome).
- `tests/test_auditoria_rotas.py` chama todas as rotas e falha em qualquer 5xx.
- Suíte atual: cerca de 740 testes; a completa leva de 13 a 15 minutos. Evite rodar perto da meia-noite: testes
  que fixam `HOJE` no carregamento do módulo falham se a data virar no meio da execução.

### 14.6 Frontend

- Rotas em `frontend/src/App.tsx` (`ROTAS`, carregamento preguiçoso por `modulo(() => import(...))`); menu em
  `frontend/src/navegacao.ts` (área → grupos → `[rota, rótulo, recurso]`).
- Páginas públicas (fora do login) ficam antes do `<Protegido />`: assinatura, verificação, portais e
  `/passaporte/:token`.
- Componentes de apoio: `Modal`, `Kpi`, `Situacao` (`components/FichaDominio`), `rotuloCodigo` (`rotulos.ts`).
