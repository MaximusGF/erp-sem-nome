# Documentos

17 tabelas, 215 colunas, 47 chaves estrangeiras. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#DOCUMENTOS)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`doc_acessos`](#doc-acessos) | Doc acessos | 4 |
| [`doc_ciencias`](#doc-ciencias) | Doc ciencias | 6 |
| [`doc_classes`](#doc-classes) | Doc classes | 13 |
| [`doc_descartes`](#doc-descartes) | Descarte em lote: pedido, aprovação por outra pessoa e termo de eliminação com os hashes. | 15 |
| [`doc_documento_classes`](#doc-documento-classes) | Doc documento classes | 5 |
| [`doc_documentos`](#doc-documentos) | Doc documentos | 24 |
| [`doc_envelopes`](#doc-envelopes) | Doc envelopes | 22 |
| [`doc_eventos`](#doc-eventos) | Doc eventos | 7 |
| [`doc_geracoes`](#doc-geracoes) | Doc geracoes | 16 |
| [`doc_modelo_revisoes`](#doc-modelo-revisoes) | Fotografia imutável de cada revisão aprovada; a geração sempre usa uma delas. | 11 |
| [`doc_modelos`](#doc-modelos) | Doc modelos | 23 |
| [`doc_regras_classificacao`](#doc-regras-classificacao) | Doc regras classificacao | 7 |
| [`doc_signatarios`](#doc-signatarios) | Doc signatarios | 19 |
| [`doc_textos`](#doc-textos) | Texto extraído de cada versão (PDF via pypdf, texto/XML/CSV decodificado) e a categoria do motivo. | 7 |
| [`doc_trilha`](#doc-trilha) | Quem consultou, baixou ou tentou acessar um documento (inclusive negado), com IP mascarado. | 13 |
| [`doc_versoes`](#doc-versoes) | Doc versoes | 13 |
| [`doc_vinculos`](#doc-vinculos) | Doc vinculos | 10 |

## Diagrama de entidades e relacionamentos

Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário abaixo. Caixas com `externa` são tabelas de outro módulo. Linha `||--o{`: a ligação é obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

![Diagrama ER: Documentos](diagramas/documentos.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    doc_acessos {
        int id PK
        int documento_id FK
        int usuario_id FK
    }
    doc_ciencias {
        int id PK
        int documento_id FK
        int usuario_id FK
    }
    doc_classes {
        int id PK
        int coligada_id FK
    }
    doc_descartes {
        int id PK
        int coligada_id FK
        int classe_id FK
        int solicitante_id FK
        int aprovador_id FK
    }
    doc_documento_classes {
        int id PK
        int documento_id FK,UK
        int classe_id FK
        int vinculado_por FK
    }
    doc_documentos {
        int id PK
        int coligada_id FK
        int filial_id FK
        int proprietario_id FK
        int descarte_solicitado_por FK
    }
    doc_envelopes {
        int id PK
        int coligada_id FK
        int filial_id FK
        int documento_id FK
        varchar codigo_verificacao UK
        int criado_por FK
    }
    doc_eventos {
        int id PK
        int documento_id FK
        int usuario_id FK
    }
    doc_geracoes {
        int id PK
        int coligada_id FK
        int filial_id FK
        int modelo_id FK
        int documento_id FK
        int responsavel_id FK
    }
    doc_modelo_revisoes {
        int id PK
        int modelo_id FK
        int aprovado_por FK
    }
    doc_modelos {
        int id PK
        int coligada_id FK
        int classe_id FK
        int criado_por FK
        int enviado_por FK
        int aprovado_por FK
    }
    doc_regras_classificacao {
        int id PK
        int coligada_id FK
    }
    doc_signatarios {
        int id PK
        int envelope_id FK
        int usuario_id FK
        varchar token_hash UK
    }
    doc_textos {
        int id PK
        int versao_id FK,UK
        int documento_id FK
    }
    doc_trilha {
        int id PK
        int coligada_id FK
        int usuario_id FK
    }
    doc_versoes {
        int id PK
        int documento_id FK
        int editor_id FK
        int aprovado_por FK
    }
    doc_vinculos {
        int id PK
        int coligada_id FK
        int documento_id FK
        varchar codigo UK
        int criado_por FK
    }
    coligadas {
        externa nucleo
    }
    filiais {
        externa nucleo
    }
    usuarios {
        externa nucleo
    }
    doc_documentos ||--o{ doc_acessos : "documento_id"
    usuarios ||--o{ doc_acessos : "usuario_id"
    doc_documentos ||--o{ doc_ciencias : "documento_id"
    usuarios ||--o{ doc_ciencias : "usuario_id"
    coligadas ||--o{ doc_classes : "coligada_id"
    usuarios |o--o{ doc_descartes : "aprovador_id"
    doc_classes |o--o{ doc_descartes : "classe_id"
    coligadas ||--o{ doc_descartes : "coligada_id"
    usuarios ||--o{ doc_descartes : "solicitante_id"
    doc_classes ||--o{ doc_documento_classes : "classe_id"
    doc_documentos ||--o{ doc_documento_classes : "documento_id"
    usuarios ||--o{ doc_documento_classes : "vinculado_por"
    coligadas ||--o{ doc_documentos : "coligada_id"
    usuarios |o--o{ doc_documentos : "descarte_solicitado_por"
    filiais ||--o{ doc_documentos : "filial_id"
    usuarios ||--o{ doc_documentos : "proprietario_id"
    coligadas ||--o{ doc_envelopes : "coligada_id"
    usuarios ||--o{ doc_envelopes : "criado_por"
    doc_documentos ||--o{ doc_envelopes : "documento_id"
    filiais ||--o{ doc_envelopes : "filial_id"
    doc_documentos ||--o{ doc_eventos : "documento_id"
    usuarios ||--o{ doc_eventos : "usuario_id"
    coligadas ||--o{ doc_geracoes : "coligada_id"
    doc_documentos |o--o{ doc_geracoes : "documento_id"
    filiais ||--o{ doc_geracoes : "filial_id"
    doc_modelos ||--o{ doc_geracoes : "modelo_id"
    usuarios ||--o{ doc_geracoes : "responsavel_id"
    usuarios ||--o{ doc_modelo_revisoes : "aprovado_por"
    doc_modelos ||--o{ doc_modelo_revisoes : "modelo_id"
    usuarios |o--o{ doc_modelos : "aprovado_por"
    doc_classes |o--o{ doc_modelos : "classe_id"
    coligadas ||--o{ doc_modelos : "coligada_id"
    usuarios ||--o{ doc_modelos : "criado_por"
    usuarios |o--o{ doc_modelos : "enviado_por"
    coligadas ||--o{ doc_regras_classificacao : "coligada_id"
    doc_envelopes ||--o{ doc_signatarios : "envelope_id"
    usuarios |o--o{ doc_signatarios : "usuario_id"
    doc_documentos ||--o{ doc_textos : "documento_id"
    doc_versoes ||--o{ doc_textos : "versao_id"
    coligadas ||--o{ doc_trilha : "coligada_id"
    usuarios |o--o{ doc_trilha : "usuario_id"
    usuarios |o--o{ doc_versoes : "aprovado_por"
    doc_documentos ||--o{ doc_versoes : "documento_id"
    usuarios ||--o{ doc_versoes : "editor_id"
    coligadas ||--o{ doc_vinculos : "coligada_id"
    usuarios |o--o{ doc_vinculos : "criado_por"
    doc_documentos ||--o{ doc_vinculos : "documento_id"
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `doc_acessos` | `usuario_id` | `usuarios` | Empresas e filiais |
| `doc_ciencias` | `usuario_id` | `usuarios` | Empresas e filiais |
| `doc_classes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `doc_descartes` | `aprovador_id` | `usuarios` | Empresas e filiais |
| `doc_descartes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `doc_descartes` | `solicitante_id` | `usuarios` | Empresas e filiais |
| `doc_documento_classes` | `vinculado_por` | `usuarios` | Empresas e filiais |
| `doc_documentos` | `coligada_id` | `coligadas` | Empresas e filiais |
| `doc_documentos` | `descarte_solicitado_por` | `usuarios` | Empresas e filiais |
| `doc_documentos` | `filial_id` | `filiais` | Empresas e filiais |
| `doc_documentos` | `proprietario_id` | `usuarios` | Empresas e filiais |
| `doc_envelopes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `doc_envelopes` | `criado_por` | `usuarios` | Empresas e filiais |
| `doc_envelopes` | `filial_id` | `filiais` | Empresas e filiais |
| `doc_eventos` | `usuario_id` | `usuarios` | Empresas e filiais |
| `doc_geracoes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `doc_geracoes` | `filial_id` | `filiais` | Empresas e filiais |
| `doc_geracoes` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `doc_modelo_revisoes` | `aprovado_por` | `usuarios` | Empresas e filiais |
| `doc_modelos` | `aprovado_por` | `usuarios` | Empresas e filiais |
| `doc_modelos` | `coligada_id` | `coligadas` | Empresas e filiais |
| `doc_modelos` | `criado_por` | `usuarios` | Empresas e filiais |
| `doc_modelos` | `enviado_por` | `usuarios` | Empresas e filiais |
| `doc_regras_classificacao` | `coligada_id` | `coligadas` | Empresas e filiais |
| `doc_signatarios` | `usuario_id` | `usuarios` | Empresas e filiais |
| `doc_trilha` | `coligada_id` | `coligadas` | Empresas e filiais |
| `doc_trilha` | `usuario_id` | `usuarios` | Empresas e filiais |
| `doc_versoes` | `aprovado_por` | `usuarios` | Empresas e filiais |
| `doc_versoes` | `editor_id` | `usuarios` | Empresas e filiais |
| `doc_vinculos` | `coligada_id` | `coligadas` | Empresas e filiais |
| `doc_vinculos` | `criado_por` | `usuarios` | Empresas e filiais |
| `corp_politica_ciencias` | `documento_id` | `doc_documentos` | Administração corporativa (entra) |
| `ctr_contratos` | `envelope_id` | `doc_envelopes` | Contratos e jurídico (entra) |
| `rh_dossie_documentos` | `documento_id` | `doc_documentos` | RH e folha (entra) |

## Dicionário das tabelas

### doc_acessos

Doc acessos

Únicas em conjunto: (documento_id, usuario_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `documento_id` | INTEGER | sim | FK → `doc_documentos.id` · índice |  | Documento → doc_documentos.id |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `papel` | VARCHAR(10) | sim |  |  | Papel |

### doc_ciencias

Doc ciencias

Únicas em conjunto: (documento_id, versao, usuario_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `documento_id` | INTEGER | sim | FK → `doc_documentos.id` · índice |  | Documento → doc_documentos.id |
| `versao` | INTEGER | sim |  |  | Versão |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Usuário (vw_usuarios.id) |
| `origem` | VARCHAR(10) | sim |  | MANUAL | Origem. MANUAL / QR |
| `em` | DATETIME | sim |  |  | Em |

### doc_classes

Doc classes

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `descricao` | TEXT | sim |  |  | Descrição |
| `prazo_anos` | INTEGER | sim |  | 5 | Prazo anos |
| `evento_inicial` | VARCHAR(12) | sim |  | CRIACAO | Evento inicial. CRIACAO / VALIDADE |
| `destinacao` | VARCHAR(18) | sim |  | ELIMINAR | Destinacao. ELIMINAR / GUARDA_PERMANENTE |
| `base_legal` | VARCHAR(255) | sim |  |  | Base legal |
| `fiscal` | BOOLEAN | sim |  | False | Fiscal |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### doc_descartes

Descarte em lote: pedido, aprovação por outra pessoa e termo de eliminação com os hashes.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `numero` | VARCHAR(20) | sim | · índice |  | Número |
| `classe_id` | INTEGER | não | FK → `doc_classes.id` |  | Classe → doc_classes.id |
| `justificativa` | TEXT | sim |  |  | Justificativa |
| `estado` | VARCHAR(14) | sim | · índice | RASCUNHO | Situação no fluxo |
| `itens` | JSON | sim |  | list | Itens. RASCUNHO / EM_APROVACAO / EXECUTADO / REPROVADO / CANCELADO |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `parecer` | TEXT | sim |  |  | Parecer |
| `termo` | BLOB | não |  |  | Termo |
| `termo_sha256` | VARCHAR(64) | não |  |  | Termo sha256 |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### doc_documento_classes

Doc documento classes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `documento_id` | INTEGER | sim | FK UK → `doc_documentos.id` |  | Documento → doc_documentos.id |
| `classe_id` | INTEGER | sim | FK → `doc_classes.id` · índice |  | Classe → doc_classes.id |
| `vinculado_por` | INTEGER | sim | FK → `usuarios.id` |  | Vinculado por → usuarios.id |
| `vinculado_em` | DATETIME | sim |  |  | Vinculado em |

### doc_documentos

Doc documentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `proprietario_id` | INTEGER | sim | FK → `usuarios.id` |  | Proprietario → usuarios.id |
| `titulo` | VARCHAR(180) | sim |  |  | Título |
| `tipo` | VARCHAR(60) | sim |  |  | Tipo |
| `area` | VARCHAR(80) | sim |  |  | Area |
| `tags` | VARCHAR(255) | sim |  |  | Tags |
| `classificacao` | VARCHAR(12) | sim |  | RESTRITO | Classificacao |
| `estado` | VARCHAR(16) | sim | · índice | RASCUNHO | Situação no fluxo |
| `versao_atual` | INTEGER | sim |  | 0 | Versão atual |
| `versao_publicada` | INTEGER | não |  |  | Versão publicada |
| `validade` | DATE | não |  |  | Validade |
| `reter_ate` | DATE | sim |  |  | Reter ate |
| `base_retencao` | VARCHAR(255) | sim |  |  | Base retencao |
| `legal_hold` | BOOLEAN | sim |  | False | Legal hold |
| `descarte_solicitado_por` | INTEGER | não | FK → `usuarios.id` |  | Descarte solicitado por → usuarios.id |
| `entidade_origem` | VARCHAR(40) | não | · índice |  | Entidade origem |
| `registro_id` | INTEGER | não | · índice |  | Registro |
| `exige_ciencia` | BOOLEAN | sim |  | False | Exige ciencia |
| `tipo_sugerido` | VARCHAR(60) | não |  |  | Tipo sugerido |
| `a_classificar` | BOOLEAN | sim | · índice | False | A classificar |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### doc_envelopes

Doc envelopes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `documento_id` | INTEGER | sim | FK → `doc_documentos.id` · índice |  | Documento → doc_documentos.id |
| `versao` | INTEGER | sim |  |  | Versão |
| `nome_arquivo` | VARCHAR(180) | sim |  |  | Nome arquivo |
| `sha256` | VARCHAR(64) | sim |  |  | Sha256 |
| `titulo` | VARCHAR(180) | sim |  |  | Título |
| `mensagem` | TEXT | sim |  |  | Mensagem |
| `fluxo` | VARCHAR(10) | sim |  | SEQUENCIAL | Fluxo. SEQUENCIAL / PARALELO |
| `metodo_verificacao` | VARCHAR(16) | sim |  | LOGIN | Metodo verificacao. LOGIN / LINK_CPF / CERTIFICADO_ICP |
| `prazo` | DATE | sim |  |  | Prazo |
| `estado` | VARCHAR(14) | sim | · índice | RASCUNHO | Situação no fluxo |
| `codigo_verificacao` | VARCHAR(24) | não | UK |  | Código verificacao. RASCUNHO / EM_ASSINATURA / CONCLUIDO / RECUSADO / CANCELADO |
| `criado_por` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `enviado_em` | DATETIME | não |  |  | Enviado em |
| `concluido_em` | DATETIME | não |  |  | Concluido em |
| `motivo_encerramento` | TEXT | sim |  |  | Motivo encerramento |
| `manifesto` | BLOB | não |  |  | Manifesto |
| `manifesto_sha256` | VARCHAR(64) | não |  |  | Manifesto sha256 |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### doc_eventos

Doc eventos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `documento_id` | INTEGER | sim | FK → `doc_documentos.id` · índice |  | Documento → doc_documentos.id |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `acao` | VARCHAR(35) | sim |  |  | Acao |
| `versao` | INTEGER | sim |  |  | Versão |
| `mensagem` | TEXT | sim |  |  | Mensagem |
| `data` | DATETIME | sim |  |  | Data |

### doc_geracoes

Doc geracoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `modelo_id` | INTEGER | sim | FK → `doc_modelos.id` · índice |  | Modelo → doc_modelos.id |
| `revisao` | INTEGER | sim |  |  | Revisao |
| `entidade_origem` | VARCHAR(12) | sim |  |  | Entidade origem |
| `origem_id` | INTEGER | não |  |  | Origem |
| `lote` | VARCHAR(32) | não | · índice |  | Lote |
| `dados_entrada` | JSON | sim |  | dict | Dados entrada |
| `documento_id` | INTEGER | não | FK → `doc_documentos.id` |  | Documento → doc_documentos.id |
| `arquivo_nome` | VARCHAR(180) | não |  |  | Arquivo nome |
| `sha256` | VARCHAR(64) | não |  |  | Sha256 |
| `resultado` | VARCHAR(8) | sim |  |  | Resultado. GERADO / ERRO |
| `mensagem` | TEXT | sim |  |  | Mensagem |
| `responsavel_id` | INTEGER | sim | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `data` | DATETIME | sim | · índice |  | Data |

### doc_modelo_revisoes

Fotografia imutável de cada revisão aprovada; a geração sempre usa uma delas.

Únicas em conjunto: (modelo_id, revisao)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `modelo_id` | INTEGER | sim | FK → `doc_modelos.id` · índice |  | Modelo → doc_modelos.id |
| `revisao` | INTEGER | sim |  |  | Revisao |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `corpo` | TEXT | sim |  |  | Corpo |
| `variaveis` | JSON | sim |  | list | Variaveis |
| `tipo_saida` | VARCHAR(4) | sim |  |  | Tipo saída |
| `usar_logo` | BOOLEAN | sim |  |  | Usar logo |
| `sha256` | VARCHAR(64) | sim |  |  | Sha256 |
| `aprovado_por` | INTEGER | sim | FK → `usuarios.id` |  | Aprovado por → usuarios.id |
| `aprovado_em` | DATETIME | sim |  |  | Aprovado em |

### doc_modelos

Doc modelos

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(30) | sim |  |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `documento_tipo` | VARCHAR(30) | sim |  |  | Documento tipo |
| `entidade_origem` | VARCHAR(12) | sim |  | LIVRE | Entidade origem |
| `tipo_saida` | VARCHAR(4) | sim |  | PDF | Tipo saída. PDF / TXT |
| `idioma` | VARCHAR(5) | sim |  | pt-BR | Idioma |
| `usar_logo` | BOOLEAN | sim |  | True | Usar logo. cabeçalho com razão social e CNPJ da empresa |
| `classificacao` | VARCHAR(12) | sim |  | RESTRITO | Classificacao |
| `classe_id` | INTEGER | não | FK → `doc_classes.id` |  | Classe → doc_classes.id |
| `corpo` | TEXT | sim |  |  | Corpo |
| `variaveis` | JSON | sim |  | list | Variaveis |
| `revisao` | INTEGER | sim |  | 1 | Revisao |
| `revisao_aprovada` | INTEGER | não |  |  | Revisao aprovada |
| `estado` | VARCHAR(14) | sim | · índice | RASCUNHO | Situação no fluxo |
| `criado_por` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id. RASCUNHO / EM_APROVACAO / APROVADO / INATIVO |
| `enviado_por` | INTEGER | não | FK → `usuarios.id` |  | Enviado por → usuarios.id |
| `aprovado_por` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `observacao` | TEXT | sim |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### doc_regras_classificacao

Doc regras classificacao

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `padrao_nome` | VARCHAR(120) | não |  |  | Padrao nome. trecho do nome do arquivo (sem diferenciar caixa) |
| `mime` | VARCHAR(100) | não |  |  | Mime |
| `area` | VARCHAR(80) | não |  |  | Area |
| `tipo_sugerido` | VARCHAR(60) | sim |  |  | Tipo sugerido |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |

### doc_signatarios

Doc signatarios

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `envelope_id` | INTEGER | sim | FK → `doc_envelopes.id` · índice |  | Envelope → doc_envelopes.id |
| `ordem` | INTEGER | sim |  |  | Ordem |
| `nome` | VARCHAR(150) | sim |  |  | Nome |
| `email` | VARCHAR(160) | sim |  |  | E-mail |
| `cpf` | VARCHAR(11) | não |  |  | Cpf |
| `papel` | VARCHAR(20) | sim |  | PARTE | Papel |
| `canal` | VARCHAR(8) | sim |  | INTERNO | Canal. INTERNO / LINK |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `token_hash` | VARCHAR(64) | não | UK |  | Token hash |
| `estado` | VARCHAR(10) | sim |  | PENDENTE | Situação no fluxo. PENDENTE / ASSINADO / RECUSADO |
| `data` | DATETIME | não |  |  | Data |
| `ip` | VARCHAR(45) | não |  |  | Ip |
| `user_agent` | VARCHAR(255) | não |  |  | User agent |
| `hash_documento` | VARCHAR(64) | não |  |  | Hash documento |
| `metodo` | VARCHAR(16) | não |  |  | Metodo |
| `certificado` | JSON | não |  |  | Certificado |
| `assinatura_cms` | TEXT | não |  |  | Assinatura cms. PKCS#7 destacado (base64) quando ICP-Brasil |
| `motivo_recusa` | TEXT | não |  |  | Motivo recusa |

### doc_textos

Texto extraído de cada versão (PDF via pypdf, texto/XML/CSV decodificado) e a categoria do motivo.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `versao_id` | INTEGER | sim | FK UK → `doc_versoes.id` |  | Versão → doc_versoes.id |
| `documento_id` | INTEGER | sim | FK → `doc_documentos.id` · índice |  | Documento → doc_documentos.id |
| `categoria_motivo` | VARCHAR(20) | sim |  | OUTRO | Categoria motivo |
| `texto` | TEXT | sim |  |  | Texto |
| `paginas` | INTEGER | não |  |  | Paginas |
| `extraido_em` | DATETIME | sim |  |  | Extraido em |

### doc_trilha

Quem consultou, baixou ou tentou acessar um documento (inclusive negado), com IP mascarado.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `recurso` | VARCHAR(12) | sim |  |  | Recurso. DOCUMENTO / FISCAL / ASSINATURA / PESQUISA |
| `documento_id` | INTEGER | não | · índice |  | Documento |
| `referencia` | VARCHAR(160) | sim |  |  | Referência |
| `operacao` | VARCHAR(30) | sim |  |  | Operação |
| `versao` | INTEGER | não |  |  | Versão |
| `download` | BOOLEAN | sim |  | False | Download |
| `resultado` | VARCHAR(10) | sim |  | PERMITIDO | Resultado. PERMITIDO / NEGADO |
| `motivo` | VARCHAR(255) | sim |  |  | Motivo |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` · índice |  | Usuário (vw_usuarios.id) |
| `ip_mascarado` | VARCHAR(60) | sim |  |  | Ip mascarado |
| `data` | DATETIME | sim | · índice |  | Data |

### doc_versoes

Doc versoes

Únicas em conjunto: (documento_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `documento_id` | INTEGER | sim | FK → `doc_documentos.id` · índice |  | Documento → doc_documentos.id |
| `numero` | INTEGER | sim |  |  | Número |
| `nome` | VARCHAR(180) | sim |  |  | Nome |
| `mime` | VARCHAR(100) | sim |  |  | Mime |
| `tamanho` | INTEGER | sim |  |  | Tamanho |
| `sha256` | VARCHAR(64) | sim |  |  | Sha256 |
| `conteudo` | BLOB | não |  |  | Conteudo |
| `motivo` | VARCHAR(255) | sim |  |  | Motivo |
| `editor_id` | INTEGER | sim | FK → `usuarios.id` |  | Editor → usuarios.id |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |
| `aprovado_por` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |

### doc_vinculos

Doc vinculos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `documento_id` | INTEGER | sim | FK → `doc_documentos.id` · índice |  | Documento → doc_documentos.id |
| `entidade` | VARCHAR(40) | sim | · índice |  | Entidade. OS / APONTAMENTO / EQUIPAMENTO / AMBIENTE / RECEBIMENTO |
| `entidade_id` | INTEGER | sim | · índice |  | Entidade |
| `etapa` | VARCHAR(60) | não |  |  | Etapa |
| `codigo` | VARCHAR(20) | sim | UK |  | Código. lido pelo QR: /p/{codigo} |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_por` | INTEGER | não | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |
