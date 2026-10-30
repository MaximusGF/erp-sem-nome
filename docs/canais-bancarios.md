# Canais com o banco (ERP-0121, 0122, 0125, 0126)

Arquivos em `backend/app/modules/bancario`:

- `canais.py`: transportes e cliente de API;
- `integracao.py`: o uso dos canais;
- `integracao_models.py`: as tabelas;
- `integracao_router.py`: as rotas, em `/api/bancario/canais`.

Menu: Bancário → **Canais com o banco**. Permissão `BAN_CANAIS`.

Cada canal se vincula a um convênio de pagamento, a um convênio de cobrança ou a uma conta (Open Finance).
Senha, chave privada SSH, client secret e certificado mTLS ficam cifrados com a mesma chave dos certificados digitais
(`ENCRYPTION_KEY`) e nunca voltam pela API: a tela só mostra quais estão cadastrados.

| Canal | O que faz |
|---|---|
| `PASTA` | VAN (Nexxera, Finnet, Accesstage) ou diretório compartilhado. A remessa é gravada na pasta de saída (arquivo `.tmp` renomeado no fim) e os retornos são lidos da pasta de entrada e movidos para `processados/` |
| `SFTP` | Host-to-host com senha ou chave (Ed25519, ECDSA ou RSA). A conexão é recusada se a impressão digital SHA256 do servidor não conferir |
| `API` | REST com OAuth2 *client credentials* (o token fica em cache até expirar) e mTLS opcional |
| `AGREGADOR` | Open Finance por agregador contratado. As transações viram linhas de extrato pendentes na conciliação lado a lado |

Os canais `PASTA` e `SFTP` funcionam sozinhos:

- **Transmissão:** a remessa CNAB de um convênio com canal `PASTA` ou `SFTP` é entregue ao banco pelo próprio botão
  "Transmitir".
- **Coleta:** o agendador roda a rotina `coletar_retornos`.
  - Retornos de pagamento (CNAB 240) e de cobrança (CNAB 400) são processados.
  - O mesmo arquivo nunca é processado duas vezes (hash SHA-256).
  - Cada envio e cada retorno ficam na trilha.

## API

Cada banco tem o seu contrato. Por isso cada operação é um **mapeamento**: método, caminho, corpo com `{campos}` e
caminhos da resposta. O mapeamento padrão é um ponto de partida; ajuste-o ao manual do seu banco no campo
"Mapeamentos" do canal.

| Operação | Uso |
|---|---|
| `pix_pagar`, `pix_consultar` | Pagamento Pix por chave, com E2E |
| `boleto_pagar`, `boleto_consultar` | Pagamento de boleto pelo código de barras |
| `ted_pagar` | Transferência |
| `cob_criar`, `cob_consultar` | Cobrança Pix imediata no PSP: padrão do Banco Central (API Pix v2), `PUT /v2/cob/{txid}` e `GET /v2/cob/{txid}` |
| `auth`, `transacoes` | Agregador de Open Finance (modelo no formato do Pluggy) |

- **Lote pela API:** no lote autorizado, o botão "Transmitir pela API do banco" envia cada ordem.
  - O status devolvido pelo banco é traduzido para o estado da ordem.
  - Um Pix que volta concluído baixa o título na hora.
  - Agendado não é pago: o título continua em aberto até a confirmação.
- **Consulta:** "Consultar no banco" (`POST /bancario/canais/ordens/{id}/consultar`) pergunta o status. Se o banco
  confirma a liquidação, o título é baixado, uma única vez.
- **Cobrança Pix no PSP:** com canal de API no convênio de cobrança, toda cobrança Pix criada é registrada no PSP.
  - O copia-e-cola passa a ser o do PSP.
  - "Consultar no PSP" confirma o pagamento pelo mesmo caminho do webhook: o mesmo E2E nunca baixa duas vezes.

## Conexão por Open Finance (agregador Pluggy)

Arquivos `openfinance.py` (provedor e regras), `openfinance_models.py` e `openfinance_router.py`, com a API em
`/api/bancario/open-finance`. A tela é a seção "Open Finance (agregador)" em **Canais com o banco**
(`frontend/src/pages/bancario_open_finance.tsx`). Permissão `BAN_OPEN_FINANCE` (`consultar`, `alterar`,
`conectar`, `pagar`). Tudo é por coligada.

### Passo a passo do usuário

1. Crie uma conta no [Pluggy](https://pluggy.ai) e copie o **clientId** e o **clientSecret** do painel. Use as do
   sandbox para testar.
2. Em Bancário → Canais com o banco, clique em **Configurar Pluggy**.
   - Cole o clientId e o clientSecret.
   - Defina um **segredo do webhook**.
   - Informe a URL do **script do Pluggy Connect**, conforme a documentação do Pluggy, ou a URL do Connect
     hospedado.
   - Salve. Os segredos ficam cifrados e nunca voltam.
3. No painel do Pluggy, cadastre o webhook com a URL mostrada na tela
   (`/api/bancario/open-finance/webhook/{id}`) e o cabeçalho `X-Webhook-Secret` com o segredo do passo 2.
4. Clique em **Conectar banco (Open Finance)**. O widget do Pluggy abre na tela; ele é carregado só ali, sem
   dependência npm.
5. Escolha o banco. O Pluggy leva você ao app ou site do banco: faça o login e **autorize o compartilhamento**.
6. De volta ao ERP, a conexão aparece com o banco, a situação e a validade do consentimento. Vincule cada conta do
   banco a uma conta bancária do ERP.
7. Pronto. A rotina `sincronizar_agregadores` traz o extrato das conexões ativas para a conciliação, e
   "Sincronizar extrato" faz o mesmo na hora.

### Regras

- **Connect token** (`POST connect-token`):
  - Gerado pelo backend com `clientUserId = erp-coligada-<id>`.
  - "Reconectar" (`POST conexoes/{id}/reconectar`) gera o token do mesmo item, para renovar o consentimento ou
    corrigir o login.
- **Retorno do Connect:**
  - O widget devolve o `itemId`, e o Connect hospedado volta com `?itemId=`. A tela chama `POST conexoes`.
  - O ERP lê o item e grava a conexão: banco, status, `consentimento_ate` e as contas.
  - Item de outra coligada, já registrado nela ou com outro `clientUserId`, é recusado (422).
- **Vínculo** (`POST contas/{id}/vincular`): uma conta do ERP só se liga a uma conta do Open Finance. Uma conta já
  vinculada (ou com canal `AGREGADOR`) dá 422.
- **Sincronização:**
  - Só traz o extrato de conexões ativas, com status conectada ou atualizando e consentimento válido.
  - Consentimento vencido marca `CONSENTIMENTO_EXPIRADO` e dá 422 na sincronização manual. Na rotina, a conexão é
    pulada com a mensagem.
  - As transações viram linhas de extrato pendentes (`integracao.gravar_extrato`). O id da transação nunca entra
    duas vezes.
- **Webhook** (`POST webhook/{agregador}`, público):
  - Valida o segredo do cabeçalho `X-Webhook-Secret`; inválido dá 422 sem efeito.
  - `item/updated` relê o item (status e validade do consentimento).
  - `item/error` marca `LOGIN_ERRO` e `item/waiting_user_input` marca `AGUARDANDO_USUARIO`.
  - `item/deleted` e `item/consent_revoked` marcam `REVOGADA` e desativam a conexão; `item/consent_expired` marca
    `CONSENTIMENTO_EXPIRADO`.
  - Item desconhecido dá 422.
- **Desconectar:** apaga o item no agregador (revoga o consentimento), para a sincronização e desfaz os vínculos.
- **Pix iniciado pelo Open Finance** (`POST pagamentos`), para um título a pagar em aberto:
  - Usa a chave Pix informada ou a do favorecido do fornecedor.
  - Cria o destinatário e o pedido de pagamento no Pluggy (Payment Initiation) e devolve a `url_autorizacao`, onde
    o usuário autoriza no banco.
  - A confirmação vem pelo webhook (`payment_request/...`) ou por `POST pagamentos/{id}/consultar`. Ela baixa o
    título na conta vinculada **uma única vez**: o estado do pagamento é o guarda.
  - Só existe um pagamento pendente por título.

Tabelas novas: `ban_of_agregadores`, `ban_of_conexoes`, `ban_of_contas`, `ban_of_pagamentos`. Nenhuma coluna nova em
tabela existente.

## Boleto a pagar

- **Origem do código de barras:** o lote de pagamento com meio `BOLETO` pega o código de barras da ficha do título
  (aba Integrações) ou da linha informada no item, e confere o valor do boleto com o saldo do título.
- **CNAB 240:** os boletos vão no segmento **J** (código de barras de 44 posições, vencimento, valores) e o
  retorno lê o segmento J.
- **Ler boleto:** lê PDF ou texto (`POST /bancario/canais/boletos/ler`) e devolve banco, valor, vencimento e
  linha conferida.

## Produção

O código está completo e testado contra um banco simulado (`httpx.MockTransport` e pastas temporárias). Para ir a
produção com um banco real:

1. Peça ao banco a homologação do canal (usuário SFTP e impressão digital, ou client ID, secret e certificado da API).
2. Cadastre o canal em ambiente `HOMOLOGACAO` e clique em "Testar".
3. Para API, ajuste os mapeamentos ao manual do banco e faça os pagamentos de teste que o banco pedir.
4. Troque para `PRODUCAO`.

Testes: `backend/tests/test_bancario_canais.py` e `backend/tests/test_open_finance.py` (Pluggy simulado com
`httpx.MockTransport`).

## Lacunas conhecidas

- **Conta no Pluggy:** a conexão real exige contratar o Pluggy. Use as credenciais de sandbox para testar e as de
  produção depois da homologação, e pague o plano por item conectado.
- **URL do widget:** a URL do script do Pluggy Connect (ou do Connect hospedado) é configurada, não fixada no
  código. Confirme-a na documentação do Pluggy. O teste automático não roda o widget no navegador.
- **Iniciação de pagamento (Pix):** a interface e o fluxo estão prontos (`iniciar_pix`, `consultar_pagamento`),
  mas o contrato exato da API de Payment Initiation do Pluggy precisa de homologação:
  - os campos do destinatário e do pedido;
  - os estados aceitos como pago (`COMPLETED`/`PAYMENT_COMPLETED`/`SETTLED`) e como recusado;
  - o nome do evento de webhook.
  Ela também exige o produto de pagamentos habilitado na conta do Pluggy.
- **Validade do consentimento:** é lida de `consentExpiresAt` do item. Se o Pluggy não informar, a expiração só
  chega pelo webhook.
- **Assinatura do webhook:** é o segredo no cabeçalho `X-Webhook-Secret`, cadastrado junto com o webhook no
  Pluggy, e não uma assinatura criptográfica do provedor.
- **Outros agregadores:** só o Pluggy está implementado. Belvo ou Klavi exigem outra classe com a mesma interface
  (`ProvedorAgregador`).
