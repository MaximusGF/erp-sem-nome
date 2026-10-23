# Cobrança bancária, extrato OFX e comprovantes

Módulos `backend/app/modules/cobranca` e `backend/app/modules/bancario`. Cobre as telas do Atlas ERP-0106,
0107, 0108, 0110, 0128 e 0131, e parte da 0126.

Regra comum: **registrar não é receber**. Registrar um boleto, gerar um Pix ou passar um cartão não baixa o
título. A baixa só acontece com a liquidação: o retorno do banco, o Pix confirmado ou o repasse da
adquirente. A mesma liquidação nunca baixa duas vezes.

| Tela | Menu | API |
|---|---|---|
| Convênios de cobrança | Cobrança → Convênios de cobrança | `/api/cobranca/convenios` |
| Boletos | Cobrança → Boletos | `/api/cobranca/boletos`, `/convenios/{id}/remessa`, `/convenios/{id}/retorno` |
| Recebimento Pix | Cobrança → Recebimento Pix | `/api/cobranca/pix`, webhook `POST /api/v1/cobranca/pix/webhook` |
| Cartões e adquirentes | Cobrança → Cartões e adquirentes | `/api/cobranca/adquirentes`, `/cartoes/*` |
| Conciliação bancária | Bancário → Conciliação bancária (OFX) | `/api/bancario/extratos/ofx`, `/api/bancario/conciliacao` |
| Comprovante | Bancário → Fábrica de pagamentos → ordem | `GET /api/bancario/ordens/{id}/comprovante` |

Permissões: `COB_CONVENIOS`, `COB_BOLETOS`, `COB_PIX`, `COB_CARTOES`. Conciliação usa `FIN_EXTRATO`;
comprovante usa `BAN_PAGAMENTOS`.

## Boleto

- **Código de barras e linha digitável:** padrão Febraban, implementados em `cobranca/boleto.py`.
  - O fator de vencimento reinicia em 1000 a partir de 22/02/2025.
  - Campo livre pronto para Banco do Brasil (001, convênio de 7 dígitos) e Bradesco (237).
  - Outros bancos exigem o campo livre próprio, a homologar com o banco.
- **Emissão:** um boleto ativo por título. Título vencido precisa ser prorrogado antes.
- **Boleto híbrido:** a emissão pode incluir o Pix copia e cola.
- **Remessa CNAB 400:** leiaute de base Bradesco. As posições variam por banco: homologar antes da
  produção.
  - Ocorrência 01 registra o boleto; ocorrência 02 pede a baixa.
- **Retorno, por ocorrência:**

  | Ocorrência | Efeito |
  |---|---|
  | 02 | Registrado |
  | 03 | Rejeitado, com os motivos. Libera a emissão de outro boleto |
  | 06, 15, 17 | Liquidado: baixa o título na conta do convênio, com juros, e lança a tarifa no extrato |
  | 09, 10 | Baixado no banco sem pagamento |

  - O mesmo arquivo não é processado duas vezes.
  - O mesmo boleto não liquida duas vezes, mesmo vindo em outro arquivo.
- **Retorno simulado:** só em convênio de homologação. Monta o arquivo e o processa pelo mesmo caminho do
  retorno real.
- **Ler boleto a pagar:** confere os dígitos verificadores da linha digitável de um fornecedor e devolve
  banco, valor e vencimento.

## Pix

- **BR Code:** gera o payload EMV com chave, valor e txid, com CRC16-CCITT conferido.
  - A cobrança dinâmica (COB pela API do PSP) depende do PSP contratado.
- **Recebimento pelo webhook:** `POST /api/v1/cobranca/pix/webhook`, com credencial de integração no
  escopo `cobranca.pix`, no formato do webhook Pix do Bacen.
  - Cada endToEndId é processado uma única vez; uma notificação reenviada volta como "já processado".
- **Recebimento manual:** confirmação com o endToEndId do comprovante.
- **Valor acima do saldo:** baixa o saldo e registra o excedente para devolver ou alocar.

## Cartões

- **Na venda:** o título do cliente baixa por substituição (sem caixa). Nascem recebíveis `CRT` contra a
  adquirente, um por parcela, com vencimento pelo prazo de repasse.
- **Contabilização:** o recebível herda a provisão do título original e baixa contra Clientes.
- **Mesmo NSU:** não entra duas vezes na mesma adquirente.
- **Conciliar repasse:** baixa os recebíveis do dia com a taxa (MDR) como desconto.
  - Recusado quando o valor creditado não confere com o esperado (chargeback, cancelamento ou ajuste).
- **Cancelar a venda:** só antes de qualquer repasse. Cancela os recebíveis e devolve o título do cliente
  para aberto. Depois de um repasse, o caso é chargeback.

## Extrato OFX e conciliação lado a lado

- **Importação:** lê OFX 1.x (SGML) e 2.x (XML): conta, saldo e transações.
  - Recusa extrato de outra conta e arquivo já importado.
  - Transação repetida entre extratos sobrepostos entra uma só vez (pelo FITID).
- **Tela:** banco à esquerda, ERP à direita.
  - Sugestão por valor igual, data em ±3 dias e mesmo documento.
  - Conciliação um-para-um ou um-para-muitos; a soma tem que bater.
  - "Lançar" cria no ERP o que só existe no banco (tarifa, rendimento) e já concilia.
  - Desconciliar desfaz só o vínculo.
  - Um movimento não concilia com duas linhas.
- **Saldo:** compara o saldo do banco (LEDGERBAL) com o saldo do ERP na mesma data.

## Comprovante de pagamento

- PDF da ordem bancária liquidada ou conciliada: pagador, conta debitada, favorecido, destino, valor,
  data, protocolo e endToEndId.
- Ordem ainda no banco não tem comprovante.
