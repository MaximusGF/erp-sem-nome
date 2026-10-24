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
