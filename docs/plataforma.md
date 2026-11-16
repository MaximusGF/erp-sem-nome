# Plataforma: parâmetros, regras, tabelas, linha do tempo, resolução cadastral, trace, organograma, sequências e portal

## Central de parâmetros — Configurações → Central de parâmetros (`PLT_PARAMETROS`)

Mostra todos os parâmetros da coligada numa tela (`backend/app/modules/plataforma`):

- **Editáveis:** financeiro, contábil (contas da integração) e crédito.
  - Cada alteração tem o tipo conferido, motivo e histórico (de → para, quem, quando).
- **Só leitura:** fiscal (modo e ambiente da SEFAZ, autorizador, alíquotas da reforma do ano) e sistema (agendador).
  Vêm do ambiente ou de tela própria.
- **Pendentes:** um parâmetro contábil sem conta aparece destacado.

## Motor de regras — Configurações → Regras de negócio (`PLT_REGRAS`)

- **O que faz:** regra configurável por evento que **bloqueia** (com mensagem), **avisa** ou **exige aprovação**.
- **Eventos e onde atua:**
  - inclusão de título (`TITULO_INCLUIR`, em `financeiro.criar_titulo`);
  - baixa (`BAIXA_INCLUIR`, em `financeiro.baixar`);
  - lançamento contábil manual (`LANCAMENTO_MANUAL`).
- **Condições:** campo, operador e valor, combinadas por TODAS ou QUALQUER.
  - Operadores: `=`, `!=`, `>`, `>=`, `<`, `<=`, `contem`, `comeca_com`, `em`/`nao_em` (lista), `vazio`/`nao_vazio`
    e `em_tabela`/`fora_tabela`, que consulta uma tabela de referência.
- **Vigência e prioridade:** cada regra tem as suas.
- **Exigir aprovação:** coloca o título em APROVACAO, como o limite do parâmetro financeiro.
- **Simulador:** testa um contexto sem gravar.
- **Trilha:** avisos e aprovações ficam na trilha de disparos da regra. O bloqueio desfaz a transação e fica na
  auditoria da requisição (422 com o código da regra).

## Tabelas de referência — Configurações → Tabelas de referência (`PLT_TABELAS`)

- **Estrutura:** domínios de códigos com colunas extras e vigência por item. Itens da mesma chave não podem ter
  vigências sobrepostas.
- **Tabelas oficiais:** vêm prontas e não se excluem:
  - natureza da base de crédito de PIS/COFINS;
  - CST do IBS/CBS;
  - meio de pagamento da NF-e (tPag);
  - motivo da desoneração do ICMS.
- **Uso:** as regras de negócio consultam qualquer tabela.

## Linha do tempo (`PLT_LINHA_TEMPO`)

- **Rota:** `GET /plataforma/linha-do-tempo/{entidade}/{id}`.
- **Entidades:** TITULO, MOVIMENTO, CONTRATO_RECEITA, ENTRADA_XML, SOLICITACAO e REQUISICAO.
- **Fontes, numa só sequência:**
  - alterações auditadas, campo a campo;
  - aprovações do workflow;
  - lançamentos contábeis;
  - operações de integração;
  - os eventos do próprio documento: baixas e versões do título, etapas do portal, faturamento e reconhecimento do
    contrato.
- **Na tela:** o componente `LinhaDoTempo` está na ficha do título (aba "Linha do tempo").

## Resolução cadastral das integrações — Integrações → Resolução cadastral

Quando o documento externo cita um código que o ERP não reconhece (parceiro, natureza, centro de custo, filial):

1. A operação fica **PENDENTE**.
2. O código entra na fila, uma vez por sistema e código, com as operações que esperam por ele.
3. Para resolver, há três caminhos:
   - **Mapear** para um cadastro existente: grava a referência externa, que vale daí em diante, e reprocessa as
     operações.
   - **Cadastrar** o parceiro com o CPF/CNPJ que veio da origem.
   - **Descartar** com motivo: as operações são rejeitadas.

Natureza e centro de custo agora também passam pelo mapeamento antes do código.

## Trace distribuído — Integrações → Trace das integrações (ERP-0340)

- **Entrada:** a API pública (`/api/v1`) lê o `traceparent` W3C de quem chama, ou abre um trace novo.
- **Resposta:** devolve `traceparent` e `X-Trace-Id`.
- **Na operação:** a operação usa o trace como `correlationId`.
- **Saída:** o evento publicado leva o `traceId`. Cada entrega de webhook é um trecho filho, com o `traceparent` no
  cabeçalho para o assinante continuar o trace.
- **Na tela:** a árvore requisição → operação → evento → webhook, com duração e erro de cada trecho.

## Organograma — Administração corporativa → Organograma (ERP-0005, `CORP_ORGANOGRAMA`)

- **Áreas:** presidência, diretoria, gerência, coordenação, setor, equipe.
  - Cada área tem área superior, chefe e substituto, departamento da folha (que dá o quadro de pessoas), centro de
    custo e ordem.
- **Validações:**
  - um só topo;
  - sem ciclo;
  - chefe ≠ substituto;
  - não se inativa área com subordinadas ativas.
- **Cadeia de chefia:** sobe até o topo.
- **Superior imediato:** do chefe de uma área, é o responsável pela área de cima (o substituto, se ela estiver sem
  chefe).

## Reinício de sequência por exercício (ERP-0010)

- **Configuração:** na central de sequências, a sequência base pode reiniciar a cada ano ou mês.
- **Numeração:** fica em `escopo#AAAA` (ou `#AAAA-MM`), a partir de 1.
- **Reservas:** as faixas reservadas valem para a base e para o exercício.
- **Documento fiscal** (NF-e, NFC-e, CT-e, MDF-e, NFS-e) não reinicia: a numeração é contínua por série.

## Portal: ficha técnica, variantes e carrinho (ERP-0027 e ERP-0028)

- **Ficha técnica:** Cadastros → Ficha técnica e variantes. Características agrupadas, sem repetir no mesmo grupo.
- **Variantes:** produtos (SKUs) ligados a um modelo, com os mesmos eixos (cor, tamanho, embalagem...).
  - Uma variante não é modelo, e a mesma combinação não se repete.
- **Catálogo do portal:** mostra ficha, variantes com saldo e preço, e imagens.
- **Carrinho:** fica guardado por usuário até virar solicitação de compra.
  - O mesmo produto soma a quantidade.
  - Aceita item não cadastrado.
  - Ao finalizar, pode já enviar para aprovação.

Testes: `backend/tests/test_plataforma.py`.

## Consultas SQL: dicionário de dados, visões seguras e Montar JOIN — Análise → Consultas SQL

Código em `backend/app/modules/consultas` (`executor.py`, `dicionario.py`, `visoes.py`). Testes em
`backend/tests/test_consultas_dicionario.py`.

### Proteções (valem para Executar, prévia, Testar e Salvar)

- Só um comando `SELECT`/`WITH`; `;` com segundo comando, escrita, travas e funções perigosas são recusados.
- **Catálogos:** qualquer identificador `pg_*` ou `sqlite_*` e o `information_schema` dão "Consulta a catálogos do
  banco não é permitida" (`pg_tables`, `pg_class`, `pg_stat_user_tables`, `pg_roles`, `sqlite_master`...).
- **Tabelas protegidas** para todos, inclusive o administrador: a lista fixa (`usuarios`, `usuario_acessos`,
  `sessoes`, `certificados_digitais`...) mais toda tabela com coluna de segredo (senha, hash de login, token,
  chave cifrada, `segredo*`...), como `ptl_contas`, `seg_mfa` e `int_chaves_api`.
- **Visões seguras** só para quem pode consultar a segurança; para os demais, "Tabela protegida: vw_...". A regra
  vale para quem executa: uma consulta salva com a visão não roda para quem não tem a permissão.

### Visões seguras

| Visão | Colunas | Quem consulta |
|---|---|---|
| `vw_usuarios` | id, nome, email, ativo, admin, ultimo_acesso, criado_em | `SEG_USUARIOS` consultar ou `CONSULTAS_SEGURANCA` consultar |
| `vw_usuario_acessos` | usuario_id, usuario, email, coligada_id, empresa, sistema, perfil_id, perfil, supervisor | idem |
| `vw_perfis_permissoes` | perfil_id, codigo, perfil, sistema, ativo, recurso, acoes | idem |
| `vw_dicionario_tabelas` | modulo, tabela, descricao, colunas, registros_aprox | quem usa as Consultas SQL |
| `vw_dicionario_colunas` | modulo, tabela, coluna, tipo, aceita_nulo, descricao, referencia | quem usa as Consultas SQL |

- Nenhuma visão traz senha, hash, tentativas, bloqueio ou tokens.
- As de segurança leem as tabelas base; as do dicionário leem `dic_tabelas`/`dic_colunas`, tabelas reais
  regeneradas a partir dos modelos e das descrições curadas — não dependem do `information_schema`.
- `registros_aprox`: no PostgreSQL, a estimativa do planejador; no SQLite, a contagem. Vale da última regeneração.
- **Banco existente:** a subida da API (`create_all`) cria/atualiza as visões e regenera o dicionário; o
  `tools/sincronizar_esquema.py --aplicar` faz o mesmo. `POST /api/consultas/dicionario/regenerar`
  (`CONSULTAS_SQL` alterar) regrava o dicionário com as contagens atuais.
- Com o usuário de banco só-leitura (`CONSULTA_DB_USER`), as visões recebem `GRANT SELECT` ao serem criadas.

Exemplo — usuários × empresas × títulos:

```sql
SELECT a.usuario, a.empresa, COUNT(t.id) AS titulos, SUM(t.saldo) AS saldo
FROM vw_usuario_acessos a
JOIN filiais f ON f.coligada_id = a.coligada_id
JOIN titulos t ON t.filial_id = f.id
WHERE a.sistema = 'FINANCEIRO'
GROUP BY a.usuario, a.empresa
```

Exemplo — procurar colunas por SQL:

```sql
SELECT tabela, coluna, descricao FROM vw_dicionario_colunas
WHERE modulo = 'FINANCEIRO' AND referencia = 'parceiros.id'
```

### Dicionário de dados — `GET /api/consultas/dicionario`

- Devolve, por módulo, as tabelas e visões que **o usuário** pode consultar. Cada uma tem nome, descrição, colunas
  (nome, tipo, aceita nulo, descrição) e relações (coluna → tabela.coluna).
- **Módulo:** sai do pacote do modelo (ou do prefixo da tabela) e do sistema em `seguranca/recursos.py`. O módulo só
  aparece se o usuário tem alguma permissão num recurso daquele sistema (ou é supervisor). Se existir a tabela
  `coligada_modulos`, o módulo desligado na coligada sai; sem ela, nada muda.
- Tabelas protegidas, catálogos e colunas sensíveis nunca entram. Relação para `usuarios` aparece como
  `vw_usuarios.id`, só para quem pode consultar a visão.
- **Descrições:** mapa curado (parceiros, produtos, títulos, baixas, movimentos e itens, filiais, coligadas, plano de
  contas, lançamentos e partidas, funcionários, chamados, contratos, oportunidades, saldos e lotes, visões) →
  `comment` da coluna → comentário na linha do modelo → nomes genéricos → nome humanizado.

### Montar JOIN — `GET /api/consultas/dicionario/juncao?de=titulos&para=coligadas`

- Usa a chave estrangeira direta; sem ela, um caminho por uma tabela intermediária.
- Entre caminhos possíveis, prefere o que segue chaves de saída obrigatórias (não multiplica linhas):
  `titulos → filiais → coligadas`.
- Devolve `clausula` (os `JOIN ... ON ...`), `caminho` e `alternativas`.
- 422 quando não há caminho, as tabelas são iguais ou uma delas não é permitida ao usuário.

### A tela

- **Lista** à esquerda; **editor** no centro, com código, título, sistema, SQL e os parâmetros `:nome`
  detectados enquanto se digita; **dicionário** à direita.
- **Dicionário:** árvore módulo → tabela → colunas com busca por nome ou descrição. O tipo e a descrição aparecem na
  linha e no *hover*. Clicar numa tabela ou coluna insere o nome no cursor do editor.
- **Montar JOIN:** duas tabelas (com sugestões) e o botão insere a cláusula no cursor.
- **Exemplos:** títulos × empresa × parceiro, usuários × empresas (só para quem pode consultar a visão), saldo em
  aberto por empresa e tabelas de um módulo.
- **Executar:**
  - sem alteração, roda a versão salva (`POST /api/consultas-sql/{id}/executar`);
  - com alteração não salva, roda o texto do editor pela prévia (`POST /api/consultas-sql/previa`,
    `CONSULTAS_SQL` executar), com as mesmas validações, limite de linhas e variáveis de contexto. Aparece o aviso
    "alterações não salvas — executando o texto do editor", com Salvar ao lado.
- **Salvar** atualiza o mesmo registro e o mesmo código (`PUT`). A lista e a consulta são relidas do servidor
  (`GET /api/consultas-sql/{id}`), então Executar em seguida roda o SQL novo.
- **Salvar como nova:** opcional, pede outro código.
- Resultado e erro anteriores somem ao editar, ao salvar e ao trocar de consulta.

## V10

Pacote E, agendador: novas rotinas em `app/rotinas_v10_e.py` registradas em `agendador.ROTINAS` (riscos de compromissos, reposição, vencimentos de contratos, provisões, conciliação, prazos de assinatura). Cada uma confere se já rodou hoje e sai sem efeito. Novo: tela "Incidentes de integração" em Integrações (F27): timeout fica indeterminado, exige consulta ao destino (simulada até haver conector) antes de reprocessar ou fechar.
