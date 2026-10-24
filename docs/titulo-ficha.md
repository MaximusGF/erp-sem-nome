# Ficha completa do título financeiro (ERP-0093)

Arquivo: `backend/app/modules/financeiro/ficha.py`. Para abrir a ficha: Financeiro → Contas a receber ou a pagar →
botão **Ficha** de cada linha.

| Aba | O que mostra |
|---|---|
| Identificação | Dados adicionais (contrato, competência, departamento, tipo contábil, moeda, indexador, campos opcionais, reembolsável) e o rateio |
| Parcelas | As parcelas irmãs do mesmo documento (tipo, prefixo, número e parceiro) |
| Baixas | Baixas com tipo, meio, conta e comprovante, inclusive as estornadas |
| Cobrança | Boletos, cobranças Pix e ocorrências de cobrança (contato, promessa) |
| Contábil | Lançamentos da provisão (`TITULO`) e das baixas (`BAIXA`), com as partidas |
| Integrações | Bancária (código de barras, linha digitável, Pix, E2E, autenticação, retorno, remessa externa), fiscal (classificação, natureza da receita), folha (funcionário, tomador, CEI/CNO) e LCDPR |
| Documentos | Anexos com hash SHA-256; o mesmo arquivo não entra duas vezes no título |
| Auditoria e versões | Versão a cada alteração, prorrogação, cancelamento, desmembramento ou aprovação (com o motivo e o que mudou) e a trilha campo a campo |
| Relacionamentos | De onde o título veio e o que ele gerou: duplicado, desmembrado, agrupado, acordo |

## Regras

- **Aprovação do título avulso:** com o parâmetro "Título manual acima deste valor exige aprovação", o título
  manual maior que o valor nasce em `APROVACAO`.
  - Nesse estado ele não baixa, não entra na programação de pagamento nem no fluxo, e não é provisionado.
  - Se houver o processo de workflow `FIN_TITULO`, vale a aprovação dele. Sem processo, outro usuário aprova
    (quem incluiu não aprova).
  - A provisão contábil sai na aprovação. A reprovação cancela o título com o motivo.
- **Duplicidade:** ao incluir, o título é comparado com os do mesmo parceiro e tipo. Conta como semelhante o que
  tem mesmo valor e vencimento até 5 dias de diferença, ou mesmo nosso número, ou mesmo código de barras.
  - Por padrão gera um alerta, que aparece na ficha e em `GET /financeiro/titulos/duplicidades` e se resolve
    com uma justificativa.
  - Com "Bloquear título possivelmente duplicado", a inclusão é recusada até vir `confirmar_duplicidade: true`.
- **Duplicar:** cria um título independente, que passa pelas mesmas validações. Sem número novo, vira a próxima
  parcela do mesmo documento. Os dados bancários não são copiados.
- **Desmembrar:** o saldo vira duas ou mais parcelas que somam exatamente o saldo.
  - O original é baixado por substituição (sem caixa nem contábil) e as parcelas novas (origem
    `DESMEMBRAMENTO`) herdam a provisão dele.
  - Por isso, receber uma parcela credita a conta de clientes, sem lançar a receita de novo.
- **Agrupar:** junta títulos pendentes do mesmo parceiro, tipo e filial num só (origem `AGRUPAMENTO`), pela soma
  dos saldos, com a mesma regra de provisão herdada.
- **Remessa enviada ao banco:** um título com boleto em remessa, registrado ou com baixa solicitada, ou com ordem
  de pagamento autorizada, enviada, aceita ou de resultado desconhecido, fica travado.
  - Não pode ser alterado, prorrogado, desmembrado, agrupado nem cancelado. A mensagem diz qual instrução enviar
    ao banco antes.
  - Título a pagar nessa situação também não recebe baixa manual, para não ser pago duas vezes.
- **Desconciliar:** a conciliação feita pelo extrato OFX se desfaz na própria linha (Bancário → Conciliação
  bancária). O "desconciliar" manual do extrato do Financeiro recusa movimento que está casado com o OFX.
- **Motivo:** `PUT /titulos/{id}?motivo=...` e `PATCH /titulos/{id}/datas?motivo=...` registram o motivo na
  versão.

## API

| Rota | O que faz |
|---|---|
| `GET /financeiro/titulos/{id}/ficha` | Todas as abas |
| `PUT /financeiro/titulos/{id}/complemento` | Integrações, dados adicionais e LCDPR |
| `POST /financeiro/titulos/{id}/duplicar` | Duplica o título |
| `POST /financeiro/titulos/{id}/desmembrar` | Desmembra o saldo em parcelas |
| `POST /financeiro/titulos/agrupar` | Agrupa títulos pendentes |
| `POST /financeiro/titulos/{id}/aprovar`, `/reprovar` | Decide o título em aprovação (ação `aprovar` de `FIN_TITULOS`) |
| `POST /financeiro/titulos/{id}/anexos`, `GET` e `DELETE /financeiro/titulos/anexos/{id}` | Anexos |
| `GET /financeiro/titulos/duplicidades`, `POST /financeiro/titulos/duplicidades/{id}/resolver` | Alertas de duplicidade |

Testes: `backend/tests/test_titulo_ficha.py`.
