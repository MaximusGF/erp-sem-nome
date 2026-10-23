# Módulos transversais e portal: workflow, integrações, importações, bancário e solicitante

Estes cinco módulos são as fases 2, 3, 5 e 7 da ordem de implementação do briefing — as camadas que todos os
outros usam. Antes deles, cada módulo teria o seu próprio motor de aprovação, a sua própria importação e o
seu próprio jeito de falar com o banco.

| Módulo | Pasta | Telas do Atlas | Testes |
|---|---|---|---|
| Workflow e aprovações | `backend/app/modules/workflow/` | ERP-0343 a ERP-0354 | `tests/test_workflow.py` (12) |
| Integrações e APIs | `backend/app/modules/integracoes/` | ERP-0328 a ERP-0342 | `tests/test_integracoes.py` (13) |
| Central de importações | `backend/app/modules/importacao/` | ERP-0312 a ERP-0327 | `tests/test_importacao.py` (13) |
| Central bancária | `backend/app/modules/bancario/` | ERP-0116 a ERP-0131 | `tests/test_bancario.py` (13) |
| Portal do solicitante | `backend/app/modules/portal/` | ERP-0025 a ERP-0036 | `tests/test_portal.py` (12) |

## 1. Workflow: um motor de aprovação para o ERP inteiro

`ProcessoWorkflow` (versionado) → `NivelAlcada` (faixa de valor, centro de custo, natureza, SLA) →
`InstanciaWorkflow` (documento em tramitação) → `TarefaWorkflow` (uma por etapa) → `EventoWorkflow` (trilha).

- **Alçadas em sequência:** o valor do documento escolhe os níveis; a etapa seguinte só abre quando a anterior
  é aprovada. Sem nível aplicável, a instância nasce `SEM_ALCADA` e registra o motivo — nada fica preso.
- **Segregação de funções:** o solicitante não aprova o próprio documento. Para furar a regra é preciso uma
  `ExcecaoWorkflow` com justificativa, prazo e uso registrado.
- **Delegação:** substituto decide no lugar do titular dentro do período e do limite de valor, e a decisão
  guarda os dois nomes (`por_delegacao_de_id`).
- **Escalonamento:** etapa com prazo vencido passa ao nível seguinte (`POST /api/workflow/escalonar`);
  sem nível superior, fica registrada como atrasada.
- **Simulador:** `POST /api/workflow/simular` diz quais níveis um valor acionaria, sem criar nada.

Quem abre instância hoje: Portal (um processo por tipo de solicitação), Bancário (`LOTE_PAGAMENTO`) e a API
inbound de títulos (`TITULO_INBOUND`, quando o processo existe). O módulo de Compras mantém a sua própria
release strategy (`alcadas_aprovacao`); migrá-la para cá é o próximo passo natural e está anotado no Atlas.

## 2. Integrações: o ERP como plataforma

`SistemaExterno` → `ChaveApi` (hash do segredo, escopos, coligada, IP, vigência) → `OperacaoIntegracao`
(idempotência + payload + resultado) → `EventoSaida` (outbox) → `AssinaturaWebhook`/`EntregaWebhook`.

API pública, autenticada por `X-API-Key` (formato `erp_<prefixo>_<segredo>`; a credencial aparece uma única
vez na criação):

```
POST /api/v1/financeiro/titulos-pagar      POST /api/v1/compras/requisicoes
POST /api/v1/financeiro/titulos-receber    GET  /api/v1/integracoes/operacoes/{id}
GET  /api/v1/financeiro/titulos/{id}       GET  /api/v1/financeiro/titulos?externalId=EXT-98271
```

O contrato JSON é o do briefing (`externalId`, `filialId`, `parcelas[]`, `rateios[]`, `aprovacaoOrigem`). As
sete regras valem no código:

| Regra | Como aparece |
|---|---|
| Idempotência | `Idempotency-Key` (ou `externalId`); mesma chave e mesmo conteúdo devolve a operação original |
| Conflito | Mesma chave com conteúdo diferente → **409**, sem tocar no documento já criado |
| Isolamento por empresa | A credencial vale para uma coligada; filial de outra coligada não é sequer visível |
| Estados consistentes | A API monta a entrada dos serviços de domínio — parceiro bloqueado, natureza incompatível e período fechado continuam barrando |
| Confirmação explícita | Resposta com `estado`, `documentoIds`, `correlationId` e rota de consulta |
| Atualização controlada | Documento com baixa ou remessa não é sobrescrito por sincronização |
| Falhas recuperáveis | Falta de cadastro vira `PENDENTE` (resolução cadastral) e reprocessa idempotente depois do mapeamento |

Saída por **transactional outbox**: o evento (`titulo.criado`, `requisicao.criada`, `remessa.transmitida`,
`pagamento.liquidado`, `solicitacao.enviada`) é gravado na mesma transação do documento e entregue depois,
com HMAC, backoff e dead-letter.

## 3. Central de importações

Assistente na ordem do briefing: origem → mapeamento → pré-validação → simulação → execução → reconciliação.
Oito entidades, cada uma delegando ao serviço de domínio:

`USUARIOS`, `PARCEIROS`, `PRODUTOS`, `TITULOS`, `BAIXAS`, `LANCAMENTOS`, `SALDOS_ESTOQUE`, `FUNCIONARIOS`.

- **Três tipos de carga:** `OPERACIONAL` (cria documento a processar), `HISTORICA` (preserva o passado sem
  movimentar o extrato) e `ABERTURA` (saldo em aberto na data de corte, sem recriar as baixas antigas).
- **Linha é a unidade:** cada linha tem savepoint próprio; a que falha é rejeitada com o motivo e as outras
  entram. O job termina `CONCLUIDO` ou `PARCIAL`.
- **Idempotência:** chave por carga, mais aviso quando o mesmo arquivo (checksum) já foi importado.
- **Reversão:** compensa o que foi criado — cancela título, estorna lançamento, inativa cadastro — e recusa
  reverter o que já tem baixa ativa.
- **Regras de usuário:** nunca importa senha, nunca concede administrador, não reativa conta desativada.
- **Reconciliação:** contagem e valor origem × destino, com as divergências linha a linha.

## 4. Central bancária

`ConvenioBancario` → `Favorecido` → `LotePagamento` → `OrdemBancaria` → `RemessaBancaria` →
`RetornoBancario`, com `EventoOrdem` guardando cada mudança de estado e sua origem (ERP ou banco).

**A regra que organiza tudo: enviar remessa não é pagar.** Os estados são os sete do briefing mais as
exceções: `PREPARADA → AGUARDANDO_AUTORIZACAO → AUTORIZADA → ENVIADA → RECEBIDA_BANCO → ACEITA → LIQUIDADA →
CONCILIADA`, e ainda `REJEITADA`, `CANCELAMENTO_SOLICITADO`, `CANCELADA`, `DEVOLVIDA`,
`RESULTADO_DESCONHECIDO`, `LIQUIDADA_PARCIAL`. A baixa do título acontece **somente** na confirmação de
liquidação (retorno com ocorrência de efetivação, ou confirmação manual com evidência).

- **CNAB 240 de verdade** (`cnab240.py`): header de arquivo, header de lote, segmento A, segmento B (Pix por
  chave), trailer de lote e trailer de arquivo, todos com 240 posições — o módulo falha alto se alguma linha
  sair diferente. Forma de lançamento por meio: 01 crédito em conta, 03 DOC, 41 TED, 45 Pix, 31 boleto.
- **Leitura do retorno:** extrai nosso número, valor efetivado, data e ocorrência; a tabela de ocorrências
  cobre as mais comuns (`00` efetivado, `BD`/`AE`/`AG` agendado, `AI`/`BC`/`BE`/`CI` rejeições, `DV` devolução).
- **Invariantes:** uma ordem não origina duas baixas (`baixa_id`); um título não entra em duas ordens abertas;
  retorno repetido é recusado pelo hash do arquivo.
- **Segregação:** quem monta o lote não autoriza (quando o convênio exige), e com processo de workflow
  cadastrado a autorização exige a instância aprovada.
- **Favorecido:** nasce `PENDENTE`; sem aprovação e titularidade conferida não entra em lote. Trocar dados
  bancários derruba a aprovação.
- **Transmissão:** `FISCAL_SEFAZ_MODO=SIMULADO` (padrão) devolve protocolo local; `REAL` exige canal
  bancário homologado (SFTP/API) e recusa a operação enquanto não houver credencial contratada.
- **Conciliação:** ordens liquidadas × extrato da conta, casando por baixa ou por valor e data, marcando
  `CONCILIADA` e listando os dois lados sem correspondência.

## 5. Portal do solicitante

Quatro tipos de solicitação — `COMPRA`, `DESPESA`, `PAGAMENTO`, `REEMBOLSO` — com itens, rateio, prioridade e
justificativa. O envio **não** cria pedido: ele valida, consulta o estoque item a item, identifica a alçada e
encaminha para aprovação.

Depois de aprovada, a solicitação toma um de três caminhos:

1. **Requisição de compra** (`compras`), que segue para cotação, mapa comparativo e pedido;
2. **Título a pagar** (`financeiro`), para despesa, pagamento e reembolso — nunca pagamento automático;
3. **Atendimento pelo estoque**, com saída do almoxarifado e sem compra nenhuma.

O acompanhamento (`GET /api/portal/solicitacoes/{id}/acompanhamento`) monta a linha do tempo que o briefing
pedia, em linguagem de quem pediu: registro → aprovação por etapa → requisição → cotação → pedido → título →
pagamento. O recebimento é confirmado pelo próprio solicitante, com quantidade entregue, aceita e avariada —
divergência exige observação e não vira aceite.

## Permissões novas

| Recurso | Sistema | Ações |
|---|---|---|
| `WKF_PROCESSOS` | GLOBAIS | consultar, incluir, alterar, excluir |
| `WKF_TAREFAS` | GLOBAIS | consultar, aprovar, escalonar |
| `WKF_DELEGACOES` | GLOBAIS | CRUD |
| `INT_SISTEMAS` | GLOBAIS | CRUD |
| `INT_MONITOR` | GLOBAIS | consultar, reprocessar |
| `IMP_CARGAS` | GLOBAIS | consultar, incluir, validar, executar, reverter |
| `POR_SOLICITACOES` | GLOBAIS | CRUD, enviar, cancelar, receber |
| `BAN_CONVENIOS` | FINANCEIRO | CRUD, aprovar |
| `BAN_PAGAMENTOS` | FINANCEIRO | consultar, incluir, aprovar, transmitir, importar, cancelar, conciliar |

## O que ainda precisa de homologação externa

- **Layout CNAB por banco e convênio:** posições, versão do leiaute e códigos de ocorrência variam por
  contrato. O que está implementado é o padrão Febraban e precisa ser conferido no manual do banco.
- **Canal de transmissão:** SFTP/host-to-host e API bancária exigem credencial, certificado e homologação.
- **API Pix e Open Finance:** fora do escopo entregue; o Pix sai hoje pela forma 45 do CNAB.
- **Notificação de workflow:** o SLA é calculado e o atraso é visível, mas não há envio de e-mail/push.

## Plataforma da API pública (governança)

Arquivo `backend/app/modules/integracoes/plataforma.py`. Telas em Integrações → Catálogo de APIs,
Mapeamentos e Webhooks.

- **Solicitação de pagamento:** `POST /api/v1/financeiro/solicitacoes-pagamento`, escopo
  `financeiro.solicitacoes`.
  - Entra como solicitação de pagamento do portal, assinada pela conta técnica do sistema (usuário
    inativo `api.<código>@integracao.local`), e segue a alçada.
  - O título só nasce quando a solicitação for aprovada.
  - A situação é consultada em `GET /api/v1/financeiro/solicitacoes-pagamento/{id}`.
- **Catálogo e versões:** `GET /api/integracoes/catalogo` lista cada rota com escopo, contrato (campos e
  obrigatórios) e estado.
  - Rota depreciada responde com os cabeçalhos `Deprecation`, `Sunset` e `Link`.
  - Rota desativada (ou depreciada com a data vencida) responde 410.
- **Teste de contrato:** `POST /api/integracoes/contratos/testar` valida um corpo contra o contrato sem
  executar nada.
- **Cota:** `limite_por_minuto` por credencial, em janela de 60 s. Responde com `X-RateLimit-Limit` e
  `X-RateLimit-Remaining`; ao exceder, 429 com `Retry-After`.
  - A contagem é por processo. Com mais de uma réplica do backend, a cota vale por réplica.
- **Rotação:** `POST /api/integracoes/chaves/{id}/rotacionar` gera uma credencial nova com o mesmo escopo.
  A antiga vale até o fim da transição.
- **Mapeamento de campos:** `POST /api/v1/entrada/{ENTIDADE}` recebe o JSON no leiaute do sistema de
  origem. Os mapeamentos montam o contrato do ERP.
  - Transformações: maiúscula, minúscula, dígitos, data brasileira, decimal brasileiro, fixo, de-para e
    padrão.
  - `POST /api/integracoes/mapeamentos/testar` mostra o corpo resultante e a validação.
- **Webhook genérico de provedor:** `POST /api/v1/webhooks/{código}`, autenticado pelo HMAC-SHA256 do
  corpo no cabeçalho `X-Assinatura`, com o segredo de entrada do sistema.
  - Cada evento (`X-Evento-Id` ou campo `id`) é registrado uma única vez.
  - A lista fica em Integrações → Webhooks → Recebidos.
- **Rastreabilidade:** títulos e requisições criados pela API também passaram a ser assinados pela conta
  técnica do sistema (antes ficavam no usuário 1).

## Workflow: fluxos desenhados, formulários, avisos e rotinas

- **Editor de fluxos** (Aprovações → Editor de fluxos, `PUT /api/workflow/processos/{id}/fluxo`): cada
  processo pode ter estados e transições.
  - Cada transição tem ação, condição sobre os dados do documento, perfil, motivo obrigatório e
    formulário exigido.
  - O desenho só é publicado válido: um estado inicial, ao menos um final, todos os estados alcançáveis,
    nenhum estado sem saída que não seja final e condições bem formadas.
  - Com documento em andamento, não se remove estado em uso; para isso, crie uma nova versão do
    processo.
- **Condição:** `campo operador valor` ligados por ` e `. Operadores: `>`, `>=`, `<`, `<=`, `==`, `!=` e
  `em` (lista `A|B`). Interpretada sem `eval`.
- **Documento no fluxo:** `POST /api/workflow/fluxos/documentos` inicia o documento; `/transicionar`
  executa uma ação.
  - Cada passo fica registrado com origem, destino, usuário, motivo e resposta de formulário.
- **Formulários:** `POST /api/workflow/formularios` publica uma versão nova.
  - As respostas são validadas no servidor: obrigatório, mínimo e máximo, lista, data, e-mail e CPF/CNPJ.
  - Resposta à versão substituída é recusada.
- **Avisos:** tarefa pendente, prazo vencido e documento decidido geram aviso no sino do menu.
  - Com `SMTP_HOST` configurado, também por e-mail.
  - A mesma tarefa não gera aviso repetido enquanto o anterior não for lido.
- **Rotinas agendadas:** `app/agendador.py` roda a cada `AGENDADOR_INTERVALO` segundos (padrão 300):
  escalonar etapas vencidas, avisar atrasos, entregar o outbox e expirar Pix.
  - Cada rodada fica em `wkf_execucoes_rotina`. Execução manual em Aprovações → Rotinas agendadas.
  - Com mais de uma réplica do backend, ligue o agendador em uma só (`AGENDADOR_ATIVO=false` nas demais).
