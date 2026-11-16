# Gestão documental e assinaturas

Arquivos em `backend/app/modules/documentos`:

| Arquivo | Conteúdo |
|---|---|
| `models.py` | Tabelas do domínio. |
| `service.py` | Biblioteca: ACL, versões, revisão, retenção e descarte individual. |
| `pesquisa.py` | Índice textual, comparação de versões e trilha. |
| `modelos.py` | Modelos e geração. |
| `assinaturas.py` | Envelopes e evidências. |
| `temporalidade.py` | Classes e descarte em lote. |
| `fiscal_repo.py` | Repositório fiscal. |
| `pdf.py` | PDFs com reportlab. |
| `router.py` | Rotas da biblioteca. |
| `router_gestao.py` | Rotas das demais telas. |
| `router_publico.py` | Rotas sem login. |

Cobre as telas do Atlas ERP-0397 a ERP-0405. A tela é `frontend/src/pages/documentos.tsx`, com a biblioteca e a carga
em lote. As demais ficam em `frontend/src/pages/documentos_gestao.tsx`.

| Tela | Menu | API | Permissão |
|---|---|---|---|
| Biblioteca documental (0397) e upload/classificação (0398) | Documentos → Biblioteca documental | `/api/documentos` (`versoes`, `revisar`, `decisao/{publicar,devolver,descartar}`, `gestao/...`, `retencao`, `acessos`), `POST /api/documentos/lote` (ZIP) | `DOC_DOCUMENTOS` |
| Modelos e templates (0399) | Documentos → Modelos e templates | `/api/documentos/modelos`, `/modelos/fontes`, `/modelos/{id}/{enviar,nova-revisao,inativar,reativar}`, `/modelos/{id}/decisao/{aprovar,devolver}` | `DOC_MODELOS` |
| Geração automática (0400) | Documentos → Geração automática | `/api/documentos/geracoes`, `/geracoes/previa`, `/geracoes/lote`, `/geracoes/origens` | `DOC_GERACAO` |
| Assinaturas eletrônicas (0401) | Documentos → Assinaturas eletrônicas | `/api/documentos/assinaturas` (`enviar`, `assinar`, `recusar`, `cancelar`, `manifesto`, `signatarios/{id}/p7s`); públicas: `/api/publico/assinaturas/{token}` (`documento`, `assinar`, `recusar`) e `/api/publico/verificacao/{codigo}` | `DOC_ASSINATURAS` |
| Gestão de versões (0402) | Documentos → Gestão de versões | `GET /api/documentos/versoes`, `/{id}/versoes/comparar?de=&para=`, `/{id}/versoes/{n}/restaurar` | `DOC_DOCUMENTOS` |
| Prazo de guarda e descarte (0403) | Documentos → Prazo de guarda e descarte | `/api/documentos/temporalidade/classes`, `/temporalidade/painel`, `PUT /{id}/classe`, `/temporalidade/descartes` (`enviar`, `cancelar`, `decisao/{aprovar,reprovar}`, `termo`) | `DOC_TEMPORALIDADE` |
| Pesquisa e auditoria documental (0404) | Documentos → Pesquisa e auditoria | `GET /api/documentos/pesquisa`, `GET /api/documentos/auditoria/trilha` | `DOC_AUDITORIA` |
| Repositório fiscal eletrônico (0405) | Documentos → Repositório fiscal eletrônico | `GET /api/documentos/fiscal`, `/fiscal/{tipo}/{id}` (`xml`, `pdf`, `eventos/{id}/xml`) | `DOC_FISCAL` |

As páginas públicas são `/assinar/:token` (signatário externo) e `/verificar-assinatura/:codigo`. Elas ficam fora do
login.

## Regras

- **Biblioteca e upload:**
  - Cada versão é imutável e guarda o SHA-256. O download confere o hash antes de entregar o arquivo.
  - Formatos aceitos: PDF, TXT, CSV, XML, PNG, JPG, DOCX e XLSX, até 10 MB.
  - Publicar e descartar exigem outra pessoa, diferente do editor da versão.
  - A carga em lote aceita um ZIP com até 50 arquivos e 50 MB descompactados. Cada arquivo vira um documento em
    rascunho, opcionalmente já com a classe de temporalidade. Os arquivos recusados aparecem com o motivo, sem
    desfazer os aceitos.
  - No envio, o texto de PDF (pypdf), TXT, CSV e XML é indexado para a pesquisa, junto com a categoria do motivo da
    versão.
- **Modelos:**
  - O corpo usa `{{ variavel }}`. Cada variável declara:
    - a fonte: um campo da origem (`parceiro.*`, `funcionario.*`, `titulo.*`, `movimento.*`, `empresa.*`,
      `filial.*`, `sistema.*`) ou `MANUAL`;
    - se é obrigatória;
    - o formato: `TEXTO`, `MAIUSCULO`, `DATA`, `MOEDA`, `MOEDA_EXTENSO`, `NUMERO` ou `CPF_CNPJ`.
  - Todo campo usado no corpo precisa estar declarado, e toda variável declarada precisa ser usada. A fonte precisa
    existir para a origem do modelo.
  - Estados: rascunho → em aprovação → aprovado → inativo.
    - Quem elaborou ou enviou não aprova.
    - A aprovação grava uma fotografia imutável da revisão, com hash da definição.
    - "Nova revisão" volta a rascunho. Enquanto isso, a geração continua usando a última revisão aprovada.
- **Geração:**
  - Os dados da origem são só lidos, nos modelos dos outros módulos, e respeitam as filiais do usuário.
  - O PDF (reportlab) ou o TXT vira um documento da biblioteca em rascunho, com versão e hash.
    - Prazo de guarda: o da classe do modelo, ou 5 anos por padrão.
  - Variável obrigatória sem valor dá erro 422.
  - Na geração em lote, cada origem roda num savepoint próprio. Uma falha vira execução com resultado `ERRO` e não
    desfaz as outras.
- **Assinaturas:**
  - O envelope congela uma versão pelo SHA-256 e define:
    - o fluxo: sequencial (por ordem) ou paralelo;
    - o método:
      - `LOGIN`: interno autenticado, ou externo por link secreto com confirmação do nome;
      - `LINK_CPF`: o externo também confirma o CPF;
      - `CERTIFICADO_ICP`: todos internos, com o A1 ativo da filial (`fiscal.certificados`).
  - No envio são gerados:
    - o código público de verificação;
    - um token de 192 bits por signatário externo. Só o hash do token fica no banco, e o link aparece uma única vez.
  - Cada assinatura:
    - confere de novo o hash do arquivo guardado;
    - registra data/hora UTC, IP, navegador e método;
    - no ICP-Brasil, registra também o certificado e uma assinatura PKCS#7 destacada (.p7s) sobre os bytes.
  - Restrições:
    - no fluxo sequencial, ninguém assina antes dos anteriores;
    - assinatura com prazo vencido é recusada;
    - uma recusa encerra o envelope;
    - só quem criou o envelope o cancela, e o cancelamento invalida os links.
  - Quando todos assinam, sai um manifesto de evidências em PDF, com hash. A verificação pública mostra a situação,
    os signatários (e-mail mascarado) e confere um arquivo pelo hash, calculado no navegador.
- **Versões:**
  - A lista traz o hash antes e depois, o editor, o aprovador e a categoria do motivo.
  - A comparação mostra as diferenças de texto por trecho (difflib), quando há texto extraível. Sem texto, a
    comparação é pelos hashes.
  - Restaurar cria uma nova versão com o conteúdo antigo. O histórico não é reescrito.
- **Temporalidade e descarte:**
  - A classe documental define:
    - prazo em anos, contado da criação ou da validade;
    - destinação: eliminar ou guarda permanente;
    - base legal.
  - Classe fiscal eliminável exige ao menos 5 anos. O prazo de uma classe com documentos vinculados não diminui.
  - Vincular uma classe recalcula o "guardar até", que nunca diminui.
  - O lote de descarte só aceita documentos que atendam a todas as condições:
    - arquivados;
    - com prazo vencido;
    - sem legal hold;
    - de classe eliminável;
    - fora de outro lote aberto.
  - Na aprovação:
    - quem pediu não aprova;
    - tudo é revalidado (um legal hold posto depois do pedido bloqueia o descarte);
    - bytes e texto indexado são apagados;
    - é emitido o termo de eliminação em PDF, com os hashes de cada versão e o próprio hash.
- **Pesquisa e auditoria:**
  - A pesquisa respeita a ACL do documento. Filtra por título, tag, área, tipo, sigilo, estado, proprietário, classe,
    período e conteúdo, e mostra um trecho do conteúdo encontrado.
  - A trilha (`doc_trilha`) registra:
    - consultas e downloads de documentos;
    - tentativas negadas, gravadas em transação própria;
    - pesquisas;
    - acessos ao repositório fiscal;
    - leitura e verificação pública de assinaturas.
  - A trilha guarda o IP mascarado (último octeto).
- **Repositório fiscal:**
  - Índice somente leitura sobre os XMLs que o módulo fiscal já guarda:
    - movimentos com NF-e 55 e NFC-e 65;
    - documentos recebidos via DF-e;
    - NFS-e, CT-e, MDF-e e NF-e complementar.
  - Filtra por tipo, chave, CNPJ/CPF (emitente ou contraparte), período e situação, sempre nas filiais do usuário.
  - O detalhe mostra os eventos (cancelamento, CC-e, manifestação), o vínculo com o movimento ou título e o SHA-256
    do XML.
  - A guarda vai até 31/12 do 5º ano após a emissão (CTN art. 173, I).
  - Download do XML, do XML de evento e do DANFE (NF-e e NFC-e, pelo gerador do fiscal). Todo download fica na
    trilha.

## Tabelas novas

`doc_textos`, `doc_trilha`, `doc_classes`, `doc_documento_classes`, `doc_descartes`, `doc_modelos`,
`doc_modelo_revisoes`, `doc_geracoes`, `doc_envelopes`, `doc_signatarios`. Nenhuma coluna nova em tabela existente:
basta a subida (`create_all`).

## Lacunas

- Não há envio de e-mail aos signatários: o link é copiado pela tela.
- A assinatura ICP-Brasil usa o certificado A1 da filial (e-CNPJ). Não há assinatura com A3 nem com o
  certificado pessoal (e-CPF) do signatário.
- O PDF gerado não é PAdES: a assinatura vai em .p7s destacado, junto do manifesto.
- O índice textual não faz OCR: imagens e PDFs digitalizados não têm o conteúdo pesquisável.

## V10

Pacote E. Para o usuário:
- **Procedimento vigente** (V10-DOC-04): nas telas de OS de serviço, apontamento de produção, OS de manutenção, equipamento e recebimento aparece a faixa "Procedimento vigente" com a versão publicada ligada àquela entidade (`/api/documentos-v10/vigente`). O botão "QR do equipamento" liga um documento publicado e gera o código; o QR abre `/p/<código>`, mostra sempre a versão em vigor, registra a ciência e aceita um aviso de "algo errado ou desatualizado".
- **Classificação** (AUT-066): tela "Classificação de documentos" com as regras (trecho do nome, tipo de arquivo, área) e a fila "a classificar", onde uma pessoa aceita a sugestão ou define o tipo. Sem OCR nem leitura de conteúdo.
- **Comprovantes do lançamento** (AUT-054): em Contabilidade > Lançamentos, ao abrir um lançamento, lista os documentos ligados e permite ligar outro (origem `LANCAMENTO`); o dossiê do fechamento (`/api/contabil/fechamento/{AAAA-MM}/dossie`) mostra os lançamentos sem comprovante.

Para dev: `documentos/v10.py`; novas rotas `GET /documentos-v10/regras-classificacao` e `PUT .../{id}/ativa`; componentes em `frontend/src/components/ProcedimentoVigente.tsx`, telas em `frontend/src/pages/v10_pacote_e.tsx`. Testes: `tests/test_v10_E_documentos.py`.
