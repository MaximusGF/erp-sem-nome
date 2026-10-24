# Apuração e conciliação fiscal: EFD-Reinf, reforma tributária, créditos, conciliações, malha e entrada de XML

Arquivos em `backend/app/modules/fiscal`:

| Arquivo | Conteúdo |
|---|---|
| `reinf_envio.py` | Eventos assinados, lote, envio, consulta do protocolo e retificação da EFD-Reinf |
| `reforma.py` | CBS, IBS e Imposto Seletivo: parâmetros do ano, classificação por NCM e grupos do XML |
| `creditos.py` | Créditos por origem, base de crédito de PIS/COFINS e benefícios fruídos |
| `conciliacao.py` | Conciliações fiscal × contábil e fiscal × financeiro, livros, estado integrado e malha |
| `entradas_xml.py` | Fila de XML de entrada com as regras por fornecedor |
| `apuracao_router.py` | Rotas, em `/api/fiscal` |
| `apuracao_models.py` | Tabelas |

Menu: Fiscal.

## EFD-Reinf (ERP-0151) — Fiscal → EFD-Reinf (envio), permissão `FIS_SPED`

- **Eventos:**
  - R-2010 e R-4020 saem das retenções da competência.
  - R-1000 (cadastro do contribuinte) entra quando pedido.
  - O fechamento usa R-2099 e/ou R-4099, conforme as séries enviadas.
- **Assinatura:** cada evento é assinado em **RSA-SHA256** com o certificado A1 da filial, no elemento `evt*`
  (atributo `id`).
  - O Id é único (ID + CNPJ + data-hora + sequencial), mesmo entre lotes enviados no mesmo segundo.
- **Lote:** os eventos vão num `envioLoteEventosAssincrono` de até 50 eventos.
- **Modo REAL:**
  - Envio: `POST /recepcao/lotes` na API da Reinf, com TLS mútuo. A resposta devolve o protocolo.
  - Consulta: `GET /consulta/lotes/{protocolo}` traz o recibo dos aceitos e as ocorrências dos rejeitados.
- **Modo SIMULADO:** protocolo e recibos são locais; a assinatura é real.
- **Envio repetido:** a mesma competência não sai duas vezes. Um lote rejeitado libera um novo envio.
- **Retificação** (só com o lote processado):
  1. Reabre as séries com R-2098 e/ou R-4098.
  2. Reenvia os periódicos com `indRetif` 2 e o `nrRecibo` do evento original.

## Reforma tributária — Fiscal → Reforma tributária, permissão `FIS_REFORMA`

- **Alíquotas por ano:** CBS e IBS (UF + município), com o CST e o cClassTrib padrão.
  - Sem cadastro, vale o ano-teste 2026 (CBS 0,9% e IBS 0,1%).
  - Para anos seguintes sem cadastro, vale o último ano cadastrado.
- **Classificação por NCM:** o prefixo mais longo vigente define CST, cClassTrib e redução.
  - CST 200 exige redução entre 0 e 100%.
  - Isenção e imunidade (400 e 410) exigem 100%.
- **Cálculo do item:** usa a alíquota do ano e a redução do NCM. Os valores são informativos e não entram no total
  da nota.
- **NF-e/NFC-e (regime normal):**
  - Grupo `IBSCBS` por item: `gIBSUF`, `gIBSMun` e `gCBS`, com `gRed` quando há redução.
  - Grupo `IBSCBSTot` no total.
  - Com o Imposto Seletivo ativo no ano: `IS` por item e `ISTot` no total.
  - A observação "informativa" em `infCpl` só aparece quando o grupo não vai no XML.
- **Apuração do mês:** débitos das saídas, créditos das entradas e saldo de CBS, IBS UF e IBS município, além do
  IS.

## Benefícios fiscais (cBenef) — Fiscal → Créditos e benefícios, permissão `FIS_CONCILIACAO`

- **No XML:** o `cBenef` sai da classificação fiscal vigente do NCM (Cadastros mestres) e vai na NF-e, depois do
  NCM/CEST e antes do CFOP.
- **Relatório de benefícios fruídos:** agrupa por cBenef e operação, com valor da operação, ICMS desonerado,
  redução de base (CST 20/70) e total do benefício.

## Créditos por origem e base de crédito (ERP-0146)

- **Natureza do crédito:** a natureza da base de crédito (tabela 4.3.7) é deduzida do CFOP de entrada:
  - 1102 → 01 (revenda);
  - 1101 → 02 (insumo);
  - 1933 → 03 (serviço);
  - 1253 → 04 (energia);
  - 1551 → 10 (ativo);
  - 1202 → 12 (devolução);
  - o resto → 13.

  Na fila de XML, a regra de entrada pode fixar a natureza.
- **Conferência:** os créditos de ICMS, IPI, PIS e COFINS são somados por origem e conferidos com a apuração.
- **Alerta:** crédito tomado em compra para uso e consumo (1556/2556/1407).
- **EFD-Contribuições:**
  - Créditos: M100/M105 e M500/M505, por alíquota, natureza e CST.
  - Detalhamento da contribuição: M210/M610.
  - O crédito descontado no mês é limitado à contribuição. O excedente fica em `SLD_CRED` e vira saldo credor.

## Conciliações e estado integrado — Fiscal → Conciliação fiscal

- **Fiscal × contábil:** cada documento escriturado precisa do lançamento dos eventos contábeis do seu tipo, com as
  mesmas contas e valores.
  - Também aponta tipo sem evento, documento sem lançamento e cancelado com lançamento vivo.
- **Fiscal × financeiro:** os títulos, mais as compensações nas devoluções, somam a nota.
  - Também aponta documento sem título, título indevido e cancelado com título vivo.
- **Livros × apuração × XML:** compara o débito e o crédito de ICMS/IPI do livro com a apuração, e os totais de cada
  NF-e autorizada com o XML.
- **Estado integrado:** por documento, mostra a situação fiscal, financeira, contábil e da apuração, e a lista de
  pendências. Sem pendência, o documento está INTEGRADO.

## Malha fiscal — Fiscal → Malha fiscal

São os cruzamentos de fiscalização eletrônica:

- NF-e emitida contra a filial e não escriturada (exceto desconhecida ou não realizada).
- Entrada escriturada de nota cancelada pelo emitente.
- Retenção sem EFD-Reinf processada. A severidade passa a alta depois do dia 15 do mês seguinte.
- Apuração de mês vencido ainda aberta.
- Crédito de ICMS em uso e consumo.
- Crédito de PIS/COFINS no regime cumulativo.
- As divergências contábeis e financeiras.
- A auditoria de documentos e regras.

## Fila de XML de entrada — Fiscal → Entrada de XML, permissão `FIS_ENTRADAS_XML`

- **Entradas:**
  - XML avulso;
  - ZIP com até 500 XML e 100 MB descompactados;
  - NF-e completas da distribuição DF-e ainda não escrituradas.

  São recusados: destinatário diferente da filial, chave duplicada, nota já escriturada e NF-e não autorizada.
- **Classificação:**
  - A regra de entrada (por fornecedor e CFOP do emitente; a maior prioridade vence e, no empate, a mais
    específica) dá o tipo de movimento, a condição, a natureza financeira e a natureza da base de crédito.
  - Os itens usam a amarração código do fornecedor × produto.
  - O que falta vira pendência: fornecedor, regra, condição ou produto.
  - A amarração pode ser feita na própria fila.
- **Estados:** RECEBIDA (com pendência) → CLASSIFICADA → ESCRITURADA; ou REJEITADA, com motivo, que pode ser
  reaberta.
- **Escrituração:** grava e conclui o movimento de entrada pelo serviço de movimentos, que lança estoque,
  financeiro, contábil e livro.
  - Confere o total com o XML.
  - Liga a NF-e recebida da DF-e ao movimento.
  - Com "escriturar automático" na regra, a entrada sem pendência é escriturada ao chegar. Se falhar, fica
    classificada com o motivo.

## O que depende de credenciais

- **Envio real:** com `FISCAL_SEFAZ_MODO=REAL`, o envio vai à API da Reinf com o certificado A1 da filial.
  - Homologação: `pre-reinf.receita.economia.gov.br`.
  - Produção: `reinf.receita.economia.gov.br`.
- **Contribuinte:** o R-1000 precisa da classificação tributária correta (`classTrib`) e do contato responsável;
  revise antes do primeiro envio em produção.

Testes: `backend/tests/test_apuracao_fiscal.py`.
