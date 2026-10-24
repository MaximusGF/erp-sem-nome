# Documentos fiscais: NFC-e, NFS-e, CT-e, MDF-e, complementar, devoluções e remessas

Arquivos em `backend/app/modules/fiscal`:

| Arquivo | Conteúdo |
|---|---|
| `nfce.py` | PDV, QR Code, contingência e DANFE NFC-e |
| `documentos.py` | XML, assinatura e transmissão de NFS-e, CT-e, MDF-e e complementar |
| `documentos_service.py` | Numeração, títulos, livros, devoluções e remessas |
| `documentos_pdf.py` | DACTE, DAMDFE, DANFSe e DANFE complementar |
| `documentos_router.py` | Rotas, em `/api/fiscal` |
| `documentos_models.py` | Tabelas |

Menu: Fiscal.

Os documentos seguem os mesmos dois modos da NF-e (`FISCAL_SEFAZ_MODO`):

- **SIMULADO (padrão):** assina de verdade com o certificado A1 da filial e devolve a autorização localmente.
- **REAL:**
  - CT-e e MDF-e vão ao SVRS por SOAP 1.2 com TLS mútuo, com o XML em GZip/Base64 (recepção síncrona).
  - A NFS-e vai ao Ambiente Nacional (Sefin Nacional) por REST com TLS mútuo.
  - A NFC-e vai aos webservices próprios de NFC-e da UF; o Amazonas está configurado.
  - A complementar usa o webservice da NF-e.

## NFC-e (ERP-0135) — Fiscal → NFC-e (PDV), permissão `FIS_NFCE`

**Configuração por filial:**

- tipo de movimento com modelo 65;
- condição à vista;
- caixa do PDV;
- consumidor genérico, cadastrado com o endereço da loja (o movimento exige o endereço, mas a NFC-e não o
  imprime);
- CSC (cifrado) e URLs do QR Code e da consulta. O padrão do Amazonas entra sozinho.

**Venda:**

- **Movimento:** `POST /fiscal/nfce/vendas` gera o movimento do tipo NFC-e, que movimenta estoque, financeiro,
  impostos e o XML.
- **Pagamentos:** a venda registra as formas de pagamento (tPag, bandeira, autorização).
  - O troco só é aceito em dinheiro.
  - O título é baixado no caixa na hora.
- **Consumidor:**
  - Identificado: o XML leva só o CPF/CNPJ e o nome, sem endereço.
  - Não identificado: o XML não tem destinatário.
- **Homologação:** a descrição do primeiro item é a exigida pela SEFAZ.
- **QR Code:** depois da assinatura entra o `infNFeSupl`, entre a `infNFe` e a `Signature`.
  - Versão 2: `chave|2|tpAmb|cIdToken|hash`, com hash = SHA-1 + CSC.
  - Versão 3 (NT 2025.001, on-line, sem CSC): `chave|3|tpAmb`.
- **Contingência off-line:**
  - A chave sai com tpEmis 9 e o XML leva `dhCont` e `xJust`.
  - O QR Code leva dia, valor e digest.
  - "Transmitir contingência" envia as pendentes (prazo legal: 24 horas).
- **DANFE NFC-e:** bobina de 80 mm com itens, totais, pagamentos, troco, chave, consumidor, protocolo e QR Code.

## NFS-e padrão nacional (ERP-0136) — permissão `FIS_NFSE`

- **ISS:** a base é serviço − deduções − desconto incondicionado.
  - A alíquota vai de 2% a 5% (LC 116/2003 e LC 157/2016); abaixo de 2%, só no Simples Nacional.
  - O ISS pode ser retido pelo tomador.
- **Valor líquido:** serviço − descontos − retenções federais (PIS, COFINS, CSLL, IRRF, INSS) − ISS retido.
- **DPS:** leiaute nacional 1.00, com código de tributação nacional, NBS e regime especial.
  - É assinada com **RSA-SHA256** e enviada compactada (`dpsXmlGZipB64`).
  - A NFS-e volta com a chave de 50 posições.
- **Autorização:** gera o título a receber pelo valor líquido (origem `NFSE`).
- **Cancelamento:** evento e101101, que também cancela o título se ele não tiver baixa. Há também o DANFSe.

## CT-e 4.00 (ERP-0137) e MDF-e 3.00 (ERP-0138) — permissões `FIS_CTE` e `FIS_MDFE`

- **CT-e rodoviário:** remetente, destinatário, tomador, trajeto, componentes (que devem somar a prestação),
  ICMS (CST 00, 40/41/51 ou Simples), carga, NF-e transportadas e RNTRC.
  - Leva o QR Code obrigatório (`infCTeSupl`).
  - Autorizado, gera o frete a receber do tomador.
  - Tem cancelamento (110111) e DACTE.
- **MDF-e:** carregamento, percurso, descarregamentos com as NF-e/CT-e, veículo de tração, condutores e
  RNTRC.
  - Leva o QR Code obrigatório (`infMDFeSupl`).
  - Só um MDF-e aberto por veículo no mesmo trajeto.
  - Tem encerramento (110112), cancelamento e DAMDFE.

## NF-e complementar — permissão `FIS_COMPLEMENTAR`

- **Tipos:** complemento de preço, ICMS, IPI ou ICMS-ST de uma NF-e autorizada.
- **XML:** finNFe 2, com `NFref`, e usa a **mesma numeração da série da NF-e**.
- **Livros e apuração:** entra no livro de saídas e na apuração do imposto.
- **Título:** quando há valor a cobrar do cliente (preço, IPI, ST), gera o título.

## Devoluções fiscais (ERP-0141) — permissão `FIS_DEVOLUCOES`

- **Busca:** pela chave da NF-e de origem, com o saldo a devolver por item.
- **Prévia:** valores e tributos proporcionais, e o CFOP de devolução sugerido (5102→1202, 1102→5202, 5405→1411…).
- **Gravação:** usa o fluxo de devolução do movimento (estoque, financeiro, contábil).
  - A NF-e própria referencia a original.
  - O motivo vai nas informações complementares.
  - Se o tipo de devolução não emitir NF-e própria, a devolução é recusada com orientação.

## Remessas e retornos — permissão `FIS_REMESSAS`

- **Controle:** cada saída com CFOP de remessa abre um controle, com o prazo padrão do tipo.

  | Tipo | CFOP de remessa | Prazo padrão |
  |---|---|---|
  | Conserto | 5/6915 | 180 dias |
  | Demonstração | 5/6912 | 60 dias |
  | Industrialização | 5/6901 | 180 dias |
  | Consignação | 5/6917 | — |
  | Armazém | 5/6905 | — |
  | Comodato | 5/6908 | — |

- **Retornos:** as entradas com CFOP de retorno (1/2916, 1913, 1902/1903, 1918/1919, 1906, 1909) do mesmo
  parceiro baixam o saldo por produto, da remessa mais antiga para a mais nova.
- **Painel:** mostra saldo por item, valor em poder de terceiros, prazo e as remessas vencidas.

Testes: `backend/tests/test_documentos_fiscais.py`.
