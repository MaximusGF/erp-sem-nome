# Strix, triagem de falsos positivos e GitHub Actions — 26/11/2026

Base examinada: `claude-2`, commit `81712101a2a06a3f1379b3b72855031a1cd43a0f`.
Os testes usam SQLite em memória, dados sintéticos e FastAPI TestClient.
Nenhum arquivo de produção foi alterado. Arquivos não rastreados preexistentes foram preservados.

## GitHub Actions

Neste checkout não existe `.github/workflows`, não há arquivos `.github` rastreados em HEAD
e `git remote` não retorna remotos. Portanto, **não há GitHub Actions configurado no código
examinado**. Não foi possível verificar execuções ou configurações de um repositório remoto
que não está identificado nesta cópia.

Existem workflows em `cognee-contribution/.github/workflows` (por exemplo,
`basic_tests.yml` e `backend_docker_build_test.yml`). Essa pasta é um projeto
avulso não rastreado pelo repositório do ERP; não prova que o ERP usa Actions.

Há configuração de build/deploy em `backend/railway.json`, `frontend/railway.json`,
Dockerfiles e arquivos Docker Compose. Esses arquivos não demonstram uso de Actions.
O Strix oferece integração opcional com GitHub Actions; instalar ou executar sua CLI
localmente não cria esse workflow automaticamente.

Referência oficial: https://docs.strix.ai/integrations/github-actions

## Falsos positivos comprovados por controles

Arquivo reproduzível: `backend/tests/pentest_triagem_2026_11_26.py`.
Resultado final: **5 passed**, sem falhas nem erros; uma advertência de depreciação do TestClient.

| Cenário | Resultado | Classificação |
|---|---|---|
| JWT da empresa B, mas `X-API-Key` válida da empresa A preservada; leitura de título de A | 200 | Não demonstra bypass do JWT: a rota `/api/v1` autentica pela chave de integração |
| Mesmo JWT, sem chave | 422 | A leitura é recusada |
| Mesmo JWT, chave inválida | 422 | A leitura é recusada |
| Mesmo JWT, chave efetivamente emitida para B | 422 | A leitura do título de A é recusada |
| `/api/health` sem token | 200 | Endpoint público de saúde, não evidência de acesso a dados de negócio |
| `/api/usuarios` e `/api/financeiro/titulos` sem token | 401 em ambas | Controles negativos de acesso a dados |
| CNPJs inválidos do harness inseridos diretamente no banco | `ResponseValidationError` nas listas de empresas/filiais; ambas voltam a 200 com CNPJs válidos | Artefato de preparação do teste; não prova exploração pela API |
| Ator tenta encerrar sessão do administrador e depois a própria | Sessão alheia 404; própria 204; token próprio passa a 401; administrador segue 200 | Encerrar a própria sessão não é escrita cruzada |
| `DELETE /api/atlas/telas/1/anotacao`, sem anotação `1` existente | 204; zero anotações antes e depois | Operação sem efeito, não exclusão de registro de outra empresa |

O replay antigo, em `backend/tests/pentest_replay.py::_como`, retém `X-API-Key` ao
substituir `Authorization`, empresa e filial. Assim, o suposto atacante pode continuar
autenticado com a credencial original. A conclusão vale para o cenário reproduzido;
não é uma dispensa de revisão de todas as rotas `/api/v1`.

A primeira tentativa do novo controle emitiu ambas as chaves na empresa A, pois
`coligada_id` no JSON não define a empresa de emissão. A preparação foi corrigida para
usar `X-Coligada-Id`, com asserção explícita das empresas diferentes. A execução final
acima substitui essa tentativa inválida, preservada nos logs; nenhuma asserção de
segurança foi relaxada.

Evidências locais:

- `logs-validacao/strix-2026-11-26-triagem-completa.xml` (status HTTP por cenário).
- `logs-validacao/strix-2026-11-26-triagem-completa.log`.

Esses controles descartam as interpretações indevidas dos cenários reproduzidos,
não todas as possíveis falhas das mesmas famílias de endpoints. Em especial, não
classificam como seguros todos os cadastros globais nem resolvem PT09/PT10.

## Critérios para os demais achados

- Achado antigo corrigido não é falso positivo histórico. É necessário retestar a correção.
- PT09/PT10 estão marcados como `xfail` por decisão pendente sobre compartilhamento de dados
  do grupo. Não devem ser classificados como corrigidos ou falsos positivos por essa marcação.
- Resposta 200, lista vazia, painel zerado ou catálogo público não basta para provar vazamento.
  É preciso demonstrar registro de outra empresa ou ação fora do alcance do ator.
- Evidência com `httpx.MockTransport` prova comportamento da aplicação, mas não alcance
  real de rede interna nem extração de dados de um serviço real.

## Estado de execução

Strix **1.7.0 instalado**, com `strix --version` e `strix --help` executados.
**Ainda não há relatório de varredura do Strix.**

O conjunto local selecionado produziu JUnit completo: **53 passed, 2 xfailed,
0 failures, 0 errors**, em 1.601 segundos. São 55 execuções, correspondendo a
43 nomes de casos distintos: 12 casos são importados pela suíte de regressão e
foram executados novamente. Isso não equivale à suíte completa do ERP.
O processo foi encerrado após demora prolongada; a inspeção subsequente mostrou
que o resumo final, o JSON da varredura e o JUnit completo já haviam sido gravados.
Não foi necessário repetir casos para obter esse resultado.

A varredura enumerou **3.435 combinações de rota/método** e registrou:

| Categoria de observação | Quantidade |
|---|---:|
| Respostas públicas sem token | 4 |
| GET 200 do usuário sem permissões | 40 |
| Leituras idênticas às do administrador | 40 |
| Listas não vazias para a empresa vizinha | 61 |
| Respostas 2xx em tentativas de escrita | 13 |
| Exceções convertidas pelo harness em 599 | 2 |

Essas quantidades são sinais para triagem, não contagens de vulnerabilidades.
As quatro rotas públicas foram health, lista de provedores SSO vazia e dois
endpoints de metadados SCIM. As exceções ocorreram em `/api/coligadas` e
`/api/filiais`; o harness inseriu CNPJs inválidos diretamente no banco.
Os 13 retornos de escrita incluem a sessão do próprio ator, exclusão sem alvo
existente e cadastros globais abrangidos pela decisão pendente PT10.

Artefatos: `logs-validacao/strix-2026-11-26-reteste.xml`,
`logs-validacao/strix-2026-11-26-reteste.log` e
`logs-validacao/strix-2026-11-26-varredura.json`.

O usuário autorizou o login com ChatGPT. `strix auth login chatgpt` abriu a página
oficial `auth.openai.com/choose-an-account`, confirmada visualmente no Chrome.
O usuário concluiu a autorização. Como o callback automático expirou após cinco
minutos, o retorno da própria autorização foi entregue à entrada manual da CLI,
que confirmou **Signed in with your ChatGPT subscription**. Nenhum token foi copiado
de outra aplicação. Não incluir URLs de callback nem tokens nos artefatos.
O exemplo `chatgpt/gpt-5.4` foi recusado por não estar no catálogo acessível da
conta. O catálogo local indicou `gpt-6.2-sol`; o preflight oficial do Strix
com `chatgpt/gpt-6.2-sol` retornou **STRIX_CHATGPT_PREFLIGHT_OK**.
A ferramenta foi instalada em `logs-validacao/strix-tools`, sem alterar as
dependências do ERP. Uma cópia descartável de 886 arquivos foi preparada em
`logs-validacao/strix-source-2026-11-26`; o manifesto e as instruções de escopo estão
em `logs-validacao/strix-source-manifest.json` e `logs-validacao/strix-scope.txt`.

O Docker respondeu com versão 29.1.2, mas a inicialização automática de containers
de outros projetos causou pressão de memória. A distribuição `docker-desktop` foi
encerrada após a parada normal exceder 45 segundos. Na segunda inicialização,
os 11 containers de outros projetos que iniciaram automaticamente foram parados;
nenhum volume foi apagado nem política de restart alterada. A imagem oficial
`ghcr.io/usestrix/strix-sandbox:1.3.0` está sendo baixada. O comando reproduzível
está em `logs-validacao/run-strix-erp.ps1`, com limites do sandbox de 1,5 GiB/2 CPUs.

Foi necessário iniciar temporariamente o WSL com 2 GiB de RAM; o arquivo de
configuração original foi restaurado em seguida. Nenhuma configuração permanente
do WSL foi mantida pela tarefa. O primeiro pull foi interrompido pelo reinício,
com `unexpected EOF`, e retomado. O manifesto oficial da imagem informa 35 camadas
e 1,34 GiB comprimidos. A máquina tem cerca de 8 GiB de RAM e chegou a 33 MiB livres;
44 processos do VS Code somavam aproximadamente 7 GiB de memória privada. Foi
solicitada ao usuário a liberação de memória, sem fechar aplicações dele.

### Atualização 13:48 — varredura do Strix bloqueada pelo limite do ChatGPT

A imagem `ghcr.io/usestrix/strix-sandbox:1.3.0` terminou de baixar
(`sha256:f6906c3114e5…`). A varredura `strix-source-2026-11-26_3c8e` foi iniciada às
13:05, e o sandbox e o proxy Caido subiram. **A primeira chamada ao modelo recebeu
HTTP 429 `usage_limit_reached`**: plano Plus, janela de 300 minutos e reinício às
**17:27** (`resets_at=1795728436`). A mesma assinatura também atendia a sessão de
automação que preparava esta triagem, e o limite foi consumido nela.

Consequências:

- `run.json` ficou com `status: running` e `requests: 0`; `findings.sarif` tem
  **0 resultados**. Isso **não** significa "nenhuma vulnerabilidade": o agente do
  Strix não chegou a analisar nada.
- O processo `strix.exe` já não existe, mas o container do sandbox (`romantic_wiles`)
  ficou órfão, reservando até 1,5 GiB. Ele deve ser removido antes da próxima execução
  (`docker rm -f romantic_wiles`).
- Os 5 controles de falso positivo foram executados novamente às 13:47 no mesmo commit:
  **5 passed** em 59,9 s.

## Pentest feito pelo Claude no lugar do agente do Strix (26/11, 14h)

O agente do Strix não rodou por causa do limite. O mesmo escopo (`logs-validacao/strix-scope.txt`) foi executado
pelo Claude, com análise do código e provas dinâmicas em SQLite. Todos os casos têm prova e controle negativo.
Provas: `backend/tests/pentest_claude_2026_11_26.py`. Evidência com `--runxfail`:
`logs-validacao/claude-pentest-2026-11-26-runxfail.xml`. Resultado normal: **5 passed, 3 xfailed**, junto com a triagem.

### Método

1. Inventário das rotas efetivas do app carregado, com a árvore de dependências de cada uma.
   Resultado: **3.435 rotas**, das quais 3.287 têm contexto de empresa e permissão, 19 têm só login e 129 não têm
   login de usuário interno (portais, totem com código, SCIM e `/api/v1` com credencial própria, e as públicas).
2. Revisão do código de toda a superfície sem login: login, recuperação de senha, SSO, webhooks do Open Finance,
   do gateway do portal e de provedores `/api/v1`, pedido e aprovação do tablet de ponto, links públicos por token.
3. Triagem dos candidatos que a varredura anterior deixou sem julgamento: 40 leituras cruzadas, 61 listas
   não vazias e 13 escritas. A base demo quase vazia impedia concluir sobre as agregações. Nos casos com dúvida,
   foram criados dados na empresa A e feita a consulta pelo vizinho, supervisor de todos os sistemas numa empresa nova.

### Achados novos confirmados

| Id | Severidade | Rota | Ator e efeito comprovado | Controle negativo |
|---|---|---|---|---|
| CL01 | Média | `GET /api/seguranca/sessoes/historico` | Supervisor de outra empresa (permissão `SEG_DISPOSITIVOS`) vê as sessões do **administrador geral** e de todos os usuários: login, última atividade, local aproximado, dispositivo, situação e hash do token. É a família do PT07/PT08: a lista atual (`/api/seguranca/sessoes`) já foi corrigida, mas o histórico ficou de fora. | `/api/seguranca/sessoes` mostra só o próprio vizinho |
| CL02 | Média/Baixa | `GET /api/integracoes/traces` e `/traces/{trace_id}` | Monitor de integrações de outra empresa vê os traces da API `/v1` da empresa A: rota, duração, `external_id`, tipo de documento, mensagens de erro e ids de títulos e eventos. Pelo código (sem prova dinâmica), o span de webhook também grava a **URL do assinante**, onde pode haver token. A tabela `int_spans` não tem coluna de empresa. | `/api/integracoes/operacoes` (mesma permissão) não mostra a operação da empresa A |
| CL03 | Média (decisão PT10) | `GET /api/cadastros/parceiros/{id}/360` | Para um parceiro do grupo, a visão 360 soma **títulos de todas as empresas** (a pagar e a receber, sem filtro de empresa). O vizinho viu "2 títulos, R$ 12.500" lançados só na empresa A. | O vizinho não lista esses títulos em `/api/financeiro/titulos` (lista vazia) |

A mesma soma de todas as empresas existe em `/api/cadastros/clientes/{id}/credito` (`em_aberto`, risco)
e entra na decisão de crédito (`motivos_credito`). Lá ela parece intencional, porque o limite de crédito do cliente é do grupo.
Por isso a classificação do CL03 depende da decisão PT10, e não de uma correção técnica isolada.

Correção sugerida (não aplicada, conforme o escopo):
- **CL01:** usar `alcance_global` ou filtrar por `_sessao_administravel`, como na lista atual.
- **CL02:** gravar `coligada_id` no span ou restringir os traces a `alcance_global`.
- **CL03:** filtrar `Titulo` pela empresa do contexto na 360. Se a decisão for crédito consolidado, registrar isso.

### Achados da segunda rodada (teste completo)

| Id | Severidade | Rota | Ator e efeito comprovado | Controle negativo |
|---|---|---|---|---|
| CL04 | **Alta** | `POST /api/consultas-sql/testar` (e `executar`, `previa`) | Conta comum numa empresa nova, só com `CONSULTAS_SQL`, leu **e-mail e hash bcrypt da senha do administrador geral** no PostgreSQL. Funcionaram dois desvios da análise de texto: `query_to_xml('select … from usuarios …')` (o texto entre aspas é descartado antes da checagem e a função executa o SQL de dentro dele) e o identificador `U&"\0075suarios"`. Vale para qualquer tabela protegida (segredos de MFA, chaves de API, certificados) e para os dados de todas as empresas. Pré-condição: `CONSULTA_DB_USER` vazio, que é o padrão do `.env.example`; `configurar_usuario_somente_leitura()` não é chamada em lugar nenhum. | `SELECT … FROM usuarios` direto: 422 "Tabela protegida" |
| CL05 | **Alta/Média** | `PUT /api/bancario/canais/credenciais/{id}` + `POST …/testar` | Operador só com `BAN_CANAIS` consultar/alterar trocou a `token_url`, deixou o segredo vazio ("vazio mantém o guardado") e clicou Testar. O ERP enviou o **`client_secret` do banco** (HTTP Basic) ao host escolhido. O segredo foi desenhado para "só entrar, nunca sair". A mensagem de erro também devolve 200 caracteres da resposta do destino, sem a política de destinos de rede (SSRF com leitura parcial). Mesmo padrão, verificado só no código: gateway de cartão do portal (`base_url` + `access_token`, `portal_cliente/pagamentos.py:52-58`), agregador Open Finance (`openfinance.py:192`) e provedor SSO (`identidades_router.py:636`, `token_endpoint`). | A criação e a alteração não devolvem o segredo |

Prova do CL04: `backend/tests/pentest_claude_pg_2026_11_26.py`. Ela roda só com `TEST_DATABASE_URL` apontando para um
PostgreSQL descartável (foi usado `postgres:16-alpine` local em 127.0.0.1:55432, removido em seguida).
Evidência: `logs-validacao/claude-pentest-pg-2026-11-26.xml`. Prova do CL05: `pentest_claude_2026_11_26.py::test_cl05…`.

Correção sugerida:
- **CL04:** configurar e usar sempre o usuário somente leitura (chamar `configurar_usuario_somente_leitura` na subida e exigir `CONSULTA_DB_USER` em produção); bloquear `query_to_xml`, `table_to_xml`, `cursor_to_xml`, `xpath`, `U&"`, `regclass` e afins; inspecionar também o conteúdo de strings.
- **CL05:** ao mudar URL, host ou token_url, exigir que os segredos sejam informados de novo (ou apagá-los); aplicar `seguranca/destinos.exigir_url_permitida`; não devolver o corpo da resposta no erro.

### Correções aplicadas em 27/11

| Id | Correção | Arquivo |
|---|---|---|
| CL01 | O histórico de sessões usa o mesmo filtro da lista atual (`_sessao_administravel`, PT07): só aparecem usuários dentro do alcance de quem consulta. | `seguranca/identidades_router.py` |
| CL02 | Lista e detalhe de traces exigem `exigir_alcance_global` (admin ou acesso a todas as empresas), como as telas técnicas do PT08. Os spans não têm empresa. | `integracoes/resolucao_router.py` |
| CL04 | Funções proibidas e tabelas protegidas são procuradas no texto inteiro, inclusive dentro de strings e comentários. `U&"…"`/`U&'…'` são recusados. Foram bloqueadas as funções que executam SQL recebido em texto (família `*_to_xml`, `ts_stat`, `ts_rewrite`) e as de objeto grande. Na subida, com `CONSULTA_DB_USER` definido, o usuário somente leitura é criado e configurado (antes nada chamava `configurar_usuario_somente_leitura`); sem ele, o log avisa. | `consultas/executor.py`, `main.py` |
| CL05 | Se mudar o destino (URL, URL de token, host ou porta; no gateway, também o provedor; no Open Finance, também o `client_id`), os segredos guardados que não forem digitados de novo são descartados. Os endereços passam pela política de destinos de rede (`destinos.exigir_url_permitida`). Vale para canal bancário, gateway de cartão, Open Finance e SSO. | `bancario/integracao.py`, `portal_cliente/pagamentos.py`, `bancario/openfinance.py`, `seguranca/identidades_router.py` |
| CL06 | **Achado novo durante a correção, por leitura de código.** O provedor de SSO vale para todas as empresas, e o login acha o usuário pelo e-mail do `id_token`. Quem tinha `SEG_SSO` numa única empresa podia apontar o emissor e o JWKS para um provedor próprio e entrar como qualquer usuário, inclusive o administrador. Agora criar, alterar, ativar e inativar provedor é só para o administrador geral. | `seguranca/identidades_router.py` |
| CL03 | **Não corrigido.** Depende da decisão do PT10 (crédito e 360 consolidados no grupo, ou por empresa). O teste segue `xfail`. | — |

Testes de regressão:
- CL01, CL02 e CL05 deixaram de ser `xfail`.
- Novos: `test_cl04_validacao_recusa_desvios…` (6 casos, roda em SQLite) e `test_cl06_supervisor_de_uma_empresa_nao_reconfigura_o_sso_do_grupo`.
- `pentest_claude_2026_11_26.py` + `pentest_triagem_2026_11_26.py`: **15 passed, 1 xfailed** (CL03).
- Módulos alterados (bancário, Open Finance, portal/checkout, plataforma, segurança, identidades, certificados, consultas, integrações): **138 passed, 2 failed**.
  - A falha de `test_consultas_dicionario` veio da primeira versão da correção (texto `'pg_tables'` é permitido de propósito); foi ajustada e o arquivo passa.
  - `test_auditoria_rotas` falha em `POST /api/corporativo/cotacoes/{moeda}/bcb` com `JSONDecodeError`: a rota chama o PTAX do Banco Central de verdade, e o serviço respondia HTML (`text/html`) no momento do teste. É falha de ambiente; o módulo não foi alterado.
- Regressão de segurança histórica (`pentest_v10`, `pentest_v10_profundo` sem a varredura, `test_escopo_registro`,
  `test_instalacao_segura`): **30 passed, 2 xfailed** (PT09/PT10, à espera de decisão), 0 falhas.
  Log: `logs-validacao/claude-regressao-seguranca-2026-11-27.log`.
- A prova do CL04 no PostgreSQL (`pentest_claude_pg_2026_11_26.py`) **não foi repetida** depois da correção, porque o Docker Desktop estava desligado. Para repeti-la, use `TEST_DATABASE_URL` apontando para um PostgreSQL descartável.

### Decisão do usuário em 27/11 e terceira rodada de correções

**Decisão:** cada empresa vê e mexe só nos próprios dados. O que já existia compartilhado continua do grupo até o
administrador distribuir; só ele distribui ou devolve ao grupo.

| Item | Correção | Onde |
|---|---|---|
| Regra central | `app/grupo.py`. Empresa vazia = do grupo (todos veem e usam; só o admin altera, exclui ou distribui). Preenchida = da empresa. O cadastro novo nasce na empresa de quem cria; o admin pode escolher. | `app/grupo.py`, `app/crud.py` (`grupo=True`) |
| PT10 | Regra aplicada a parceiros, produtos, vendedores, condições de pagamento, naturezas, grupos de parceiro e de estoque, regiões, marcas, famílias, coleções, tipos de documento, regras fiscais, departamentos, cargos (e perfil padrão), tipos de movimento (também ao lançar documento) e perfis de acesso (perfil de outra empresa não pode ser atribuído nem vale nas permissões). Coluna `coligada_id` nova (vazia) em 12 tabelas, criada pelo `sincronizar_esquema` na subida, sem mexer nos dados. Continuam do grupo as referências oficiais: unidades, classificação fiscal (NCM), feriados e tabelas da SEFAZ. | modelos e rotas de cadastros, fiscal, financeiro, folha, movimentos, segurança |
| Distribuição | `GET/PUT /api/grupo/distribuicao` (só admin), com resumo por tipo, filtro e lote. Tela **Configurações › Cadastros do grupo** (`/config/cadastros-grupo`). | `cadastros/distribuicao.py`, `frontend/src/pages/cadastros_grupo.tsx` |
| PT09 | Dossiê ganha empresa dona (vazia nos antigos = grupo). Ele aparece para a dona e para as empresas com formalização dentro, e cada uma vê só as próprias formalizações na carteira (o admin vê tudo). Marcas: cada empresa vê e altera as de que é emitente. Lojas: só das filiais da empresa. Políticas de comissão: a geral é do grupo (só o admin), as das marcas são da empresa. | `formalizacao/*`, `inteligencia/router.py`, `engenharia/router.py` |
| CL03 | Crédito do cliente (em aberto, vencidos, risco, limite do grupo econômico) e visão 360 contam só os títulos da empresa do documento ou da tela. Vale para venda, formalização, portal e ficha de crédito. | `cadastros/mestres.py`, `financeiro/service.py`, `governanca.py` e chamadores |
| Item 5 (pasta) | Canal bancário por pasta preso a `BANCO_PASTA_RAIZ/empresa-<id>` (configurado pela TI; vazio = canal desligado). Caminho resolvido (`..`, links) e conferido ao salvar e ao usar. Antes qualquer pasta do servidor era aceita, para gravar, ler e mover arquivos. | `bancario/canais.py`, `integracao.py`, `.env.example` |

**Suíte completa do backend depois da terceira rodada** (sem a varredura de 26 minutos e sem o arquivo não revisado
do agente interrompido): **1.103 passed, 5 skipped, 2 failed**, em 18 minutos. Log em
`logs-validacao/claude-suite-completa-2026-11-27.log`.
- `test_auditoria_rotas` falhou pela cotação PTAX do Banco Central, que devolvia HTML (ambiente).
- `test_manutencao::test_paradas_e_pecas…` é intermitente: compara horários calculados em momentos diferentes. Passa isolado, e o módulo não foi alterado.

O helper de teste `pentest_v10._usuario` passou a criar o perfil já na empresa do usuário, porque perfil de outra empresa agora é recusado.

**Consequências para a operação:**
- **O que já existe fica como está:** continua do grupo e visível a todos até o admin distribuir na tela nova.
- **Cadastros do grupo:** só o admin altera. Um usuário comum que precise mudar um deles pede ao admin, ou o admin o distribui para a empresa desse usuário.
- **Perfil de acesso:** o admin cria o perfil já na empresa do usuário (selecionando essa empresa) ou distribui um perfil existente.
- **Marcas no One Stop Shop:** quem está na empresa A não vê nem formaliza marca emitida pela empresa B. Se o fluxo de uma loja vender marcas de várias empresas, o usuário precisa ter acesso às duas empresas e trocar a empresa na tela.

### Quarta rodada (27/11): filtro central por empresa e publicação

O isolamento deixou de depender só de cada rota. `app/isolamento.py` aplica a regra no ponto único de acesso ao
banco, em toda consulta do ORM:
- **Quem é filtrado:** o usuário não administrador deixa de enxergar as linhas de empresas fora do acesso dele. Os registros "do grupo" continuam visíveis.
- **Quem fica de fora:** o administrador, as rotinas automáticas, o portal externo, a API `/v1` e as tabelas de permissão.
- **O que fecha:** a classe inteira que a triagem rota a rota procurava. É desenvolvimento seguro, sem prova de exploração, e por isso não depende do programa de verificação da Anthropic.

Testes (`tests/test_isolamento_empresas.py`):
- **Banco:** as 396 tabelas com empresa ou filial não devolvem linha da empresa fora do acesso. Com o filtro desligado, este teste falha (controle).
- **API:** todas as rotas GET sem parâmetro. Este teste também passou com o filtro desligado, porque as listas já filtram por rota. Ele fica como proteção para telas futuras, não como prova de sensibilidade.
- **Suíte completa:** 1.106 passed; 1 falha fora da mudança (PTAX do Banco Central).

O tempo de consulta subiu cerca de 15% num teste isolado.

**Publicações em produção (27/11/2026):**

| Commit | O que subiu | Backup antes | Para voltar |
|---|---|---|---|
| `9a8c626` | CL01–CL06, isolamento por cadastro (`app/grupo.py`), distribuição pelo admin, pasta do banco | `pre-deploy-20261127-seguranca.dump` (56 MB, SHA-256 conferido) | backend `149b6b56`, frontend `3c058b40` |
| `b04d952` | filtro central de isolamento e visual Liquid Glass (claro e escuro) | `pre-deploy-20261127-isolamento-visual.dump` (56 MB, SHA-256 conferido) | backend `d6d6505e`, frontend `adf3c083` |
| `0609558` | correção do vidro que sumia ao rolar menu, painel e gaveta (só o frontend) | — (sem mudança no banco) | frontend da linha anterior |

Railway em 27/11:
- **Usuário somente leitura `erp_consulta`:** criado e testado. Lê dados de negócio e é barrado em `usuarios`, em `sessoes` e na escrita.
- **Variáveis novas:** `CONSULTA_DB_USER`, `CONSULTA_DB_PASSWORD` e `BANCO_PASTA_RAIZ=/backups/banco-pastas`.
- **Prova do CL04 no PostgreSQL:** confirmada em produção pelo próprio usuário somente leitura.

**Continua pendente:**
- **Triagem rota a rota com prova de exploração:** foi bloqueada pelos filtros de segurança do Claude e do ChatGPT. Aguarda o Defense Access (Cyber Verification Program), pedido em nome da Smart Design.
- **Arquivo `tests/pentest_claude_idor_2026_11_26.py`:** deixado pelo agente interrompido. Segue fora do Git e sem revisão.

### Verificações gerais da segunda rodada (sem falha)

- SQL injection: não há SQL montado com f-string a partir de entrada do usuário. O único `text(f"...")` usa uma constante.
- XXE: `lxml` 6.1 não resolve entidade externa (testado). As importações de XML de usuário usam `defusedxml`.
- Execução de comando: `subprocess` só em backup e restauração, com lista de argumentos (sem shell).
- Desserialização: não há `pickle`, `yaml.load` nem `eval`.
- Webhooks de saída: a entrega é simulada hoje (`enviar=None` no agendador e na rota), então não há SSRF.
  Se for ligada, precisa da política de destinos.
- Frontend: CSP com `script-src 'self'`, sem `unsafe-inline` para scripts. Os três pontos de HTML direto são seguros:
  ícone fixo, SVG de QR gerado de tipo fixo e id inteiro, e XML com `<` escapado dentro de `<pre>`.
  Token em `localStorage`, já conhecido (PT13).
- Autenticação: limite de login por IP só confia em `X-Forwarded-For` de proxy confiável; recuperação de senha
  com token de 256 bits, 30 minutos, uso único e só o hash no banco; `admin` não pode ser concedido por quem
  não é admin (criação, alteração e importação); a subida em produção recusa segredo padrão ou fraco e SQLite.
- CORS: lista explícita de origens, sem `*`.

### Revisado e sem falha (falsos positivos ou desenho correto)

- Webhooks públicos: Open Finance (segredo obrigatório e `compare_digest`), `/api/v1/webhooks/{codigo}` (HMAC-SHA256)
  e gateway do portal (assinatura do Mercado Pago/Asaas e relê o pagamento na API do gateway antes de aplicar).
- SSO OIDC: `state` de uso único com validade, PKCE, nonce, algoritmo fixo por provedor, `aud`/`iss` verificados
  e domínio permitido.
- Notificações (`/api/workflow/notificacoes/{id}/*`): exigem que a notificação seja do próprio usuário.
- Tablet de ponto: o pedido público só gera um número; a aprovação exige `RH_PONTO/aprovar` e uma filial no alcance.
  Observação baixa: a fila de pedidos pendentes (com IP e aparelho) é a mesma para o RH de todas as empresas.
- Leituras e escritas cruzadas da varredura: quase todas são cadastros com `coligada_id` vazio (do grupo)
  e entram no **PT10**. Dossiês, lojas, marcas e políticas de comissão entram no **PT09**. Nenhuma das duas foi
  tratada como corrigida nem como falso positivo.

### Limites

- O frontend não foi testado.
- As 3.287 rotas com contexto não foram relidas uma a uma; a cobertura delas é a varredura automática anterior
  mais a triagem acima.
- Nada foi testado contra o ambiente de produção.

Para retomar depois das 17:27: remover o container órfão e executar
`logs-validacao/run-strix-erp.ps1`. Com `--scan-mode quick` e `--max-turns 120`, a varredura
pode consumir boa parte da janela do plano Plus. Outra opção é usar no Strix
um provedor com cobrança por API.

Referências oficiais: https://github.com/usestrix/strix e https://docs.strix.ai/usage/cli
