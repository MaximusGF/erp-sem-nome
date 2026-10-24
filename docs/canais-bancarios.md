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

Testes: `backend/tests/test_bancario_canais.py`.
