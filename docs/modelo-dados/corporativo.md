# Administração corporativa

19 tabelas, 176 colunas, 38 chaves estrangeiras. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#CORPORATIVO)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`corp_centros_resultado`](#corp-centros-resultado) | Corp centros resultado | 13 |
| [`corp_cotacoes`](#corp-cotacoes) | Corp cotacoes | 8 |
| [`corp_cr_centros_custo`](#corp-cr-centros-custo) | Um centro de custo pertence a um único centro de resultado. | 3 |
| [`corp_cr_historico`](#corp-cr-historico) | Vigência da atribuição de um centro de custo a um centro de resultado (v5 IJPN-12-03). | 5 |
| [`corp_cr_indicadores`](#corp-cr-indicadores) | Corp cr indicadores | 5 |
| [`corp_datas_especiais`](#corp-datas-especiais) | Feriado, ponto facultativo ou expediente extra, com abrangência nacional, estadual, municipal ou da filial. | 13 |
| [`corp_expedientes`](#corp-expedientes) | Corp expedientes | 5 |
| [`corp_grupo_integrantes`](#corp-grupo-integrantes) | Corp grupo integrantes | 6 |
| [`corp_grupos`](#corp-grupos) | Corp grupos | 15 |
| [`corp_moedas`](#corp-moedas) | Corp moedas | 10 |
| [`corp_organograma`](#corp-organograma) | Caixa do organograma: | 15 |
| [`corp_organograma_versoes`](#corp-organograma-versoes) | Corp organograma versoes | 9 |
| [`corp_politica_ciencias`](#corp-politica-ciencias) | Corp politica ciencias | 5 |
| [`corp_politica_versoes`](#corp-politica-versoes) | Corp politica versoes | 14 |
| [`corp_politica_visualizacoes`](#corp-politica-visualizacoes) | V10 F25: o usuário abriu a versão antes de dar ciência. | 4 |
| [`corp_politicas`](#corp-politicas) | Corp politicas | 14 |
| [`corp_propostas_org`](#corp-propostas-org) | Corp propostas org | 16 |
| [`corp_unidade_empresas`](#corp-unidade-empresas) | Corp unidade empresas | 6 |
| [`corp_unidades`](#corp-unidades) | Corp unidades | 10 |

## Diagrama de entidades e relacionamentos

Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário abaixo. Caixas com `externa` são tabelas de outro módulo. Linha `||--o{`: a ligação é obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

![Diagrama ER: Administração corporativa](diagramas/corporativo.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    corp_centros_resultado {
        int id PK
        varchar codigo UK
        int unidade_id FK
        int pai_id FK
    }
    corp_cotacoes {
        int id PK
        int usuario_id FK
    }
    corp_cr_centros_custo {
        int id PK
        int centro_resultado_id FK
        int centro_custo_id FK,UK
    }
    corp_cr_historico {
        int id PK
        int centro_custo_id FK
        int centro_resultado_id FK
    }
    corp_cr_indicadores {
        int id PK
        int centro_resultado_id FK
        int indicador_id FK
    }
    corp_datas_especiais {
        int id PK
        int filial_id FK
    }
    corp_expedientes {
        int id PK
        int filial_id FK,UK
    }
    corp_grupo_integrantes {
        int id PK
        int grupo_id FK
        int coligada_id FK
    }
    corp_grupos {
        int id PK
        varchar codigo UK
        int controladora_id FK
    }
    corp_moedas {
        int id PK
        varchar codigo UK
    }
    corp_organograma {
        int id PK
        int coligada_id FK
        int pai_id FK
        int chefe_id FK
        int substituto_id FK
        int departamento_id FK
        int centro_custo_id FK
        int filial_id FK
    }
    corp_organograma_versoes {
        int id PK
        int coligada_id FK
        int proposta_id FK
        int publicada_por_id FK
    }
    corp_politica_ciencias {
        int id PK
        int versao_id FK
        int usuario_id FK
        int documento_id FK
    }
    corp_politica_versoes {
        int id PK
        int politica_id FK
        int autor_id FK
        int aprovador_id FK
    }
    corp_politica_visualizacoes {
        int id PK
        int versao_id FK
        int usuario_id FK
    }
    corp_politicas {
        int id PK
        varchar codigo UK
        int aprovador_id FK
    }
    corp_propostas_org {
        int id PK
        int coligada_id FK
        int solicitante_id FK
        int aprovador_id FK
    }
    corp_unidade_empresas {
        int id PK
        int unidade_id FK
        int coligada_id FK
    }
    corp_unidades {
        int id PK
        varchar codigo UK
    }
    centros_custo {
        externa contabil
    }
    coligadas {
        externa nucleo
    }
    ctl_indicadores {
        externa contabil
    }
    departamentos {
        externa rh
    }
    doc_documentos {
        externa documentos
    }
    filiais {
        externa nucleo
    }
    usuarios {
        externa nucleo
    }
    corp_centros_resultado |o--o{ corp_centros_resultado : "pai_id"
    corp_unidades |o--o{ corp_centros_resultado : "unidade_id"
    usuarios |o--o{ corp_cotacoes : "usuario_id"
    centros_custo ||--o{ corp_cr_centros_custo : "centro_custo_id"
    corp_centros_resultado ||--o{ corp_cr_centros_custo : "centro_resultado_id"
    centros_custo ||--o{ corp_cr_historico : "centro_custo_id"
    corp_centros_resultado ||--o{ corp_cr_historico : "centro_resultado_id"
    corp_centros_resultado ||--o{ corp_cr_indicadores : "centro_resultado_id"
    ctl_indicadores ||--o{ corp_cr_indicadores : "indicador_id"
    filiais |o--o{ corp_datas_especiais : "filial_id"
    filiais ||--o{ corp_expedientes : "filial_id"
    coligadas ||--o{ corp_grupo_integrantes : "coligada_id"
    corp_grupos ||--o{ corp_grupo_integrantes : "grupo_id"
    coligadas ||--o{ corp_grupos : "controladora_id"
    centros_custo |o--o{ corp_organograma : "centro_custo_id"
    usuarios |o--o{ corp_organograma : "chefe_id"
    coligadas ||--o{ corp_organograma : "coligada_id"
    departamentos |o--o{ corp_organograma : "departamento_id"
    filiais |o--o{ corp_organograma : "filial_id"
    corp_organograma |o--o{ corp_organograma : "pai_id"
    usuarios |o--o{ corp_organograma : "substituto_id"
    coligadas ||--o{ corp_organograma_versoes : "coligada_id"
    corp_propostas_org |o--o{ corp_organograma_versoes : "proposta_id"
    usuarios |o--o{ corp_organograma_versoes : "publicada_por_id"
    doc_documentos |o--o{ corp_politica_ciencias : "documento_id"
    usuarios ||--o{ corp_politica_ciencias : "usuario_id"
    corp_politica_versoes ||--o{ corp_politica_ciencias : "versao_id"
    usuarios |o--o{ corp_politica_versoes : "aprovador_id"
    usuarios |o--o{ corp_politica_versoes : "autor_id"
    corp_politicas ||--o{ corp_politica_versoes : "politica_id"
    usuarios ||--o{ corp_politica_visualizacoes : "usuario_id"
    corp_politica_versoes ||--o{ corp_politica_visualizacoes : "versao_id"
    usuarios |o--o{ corp_politicas : "aprovador_id"
    usuarios |o--o{ corp_propostas_org : "aprovador_id"
    coligadas ||--o{ corp_propostas_org : "coligada_id"
    usuarios ||--o{ corp_propostas_org : "solicitante_id"
    coligadas ||--o{ corp_unidade_empresas : "coligada_id"
    corp_unidades ||--o{ corp_unidade_empresas : "unidade_id"
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `corp_cotacoes` | `usuario_id` | `usuarios` | Empresas e filiais |
| `corp_cr_centros_custo` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `corp_cr_historico` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `corp_cr_indicadores` | `indicador_id` | `ctl_indicadores` | Contábil e controladoria |
| `corp_datas_especiais` | `filial_id` | `filiais` | Empresas e filiais |
| `corp_expedientes` | `filial_id` | `filiais` | Empresas e filiais |
| `corp_grupo_integrantes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `corp_grupos` | `controladora_id` | `coligadas` | Empresas e filiais |
| `corp_organograma` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `corp_organograma` | `chefe_id` | `usuarios` | Empresas e filiais |
| `corp_organograma` | `coligada_id` | `coligadas` | Empresas e filiais |
| `corp_organograma` | `departamento_id` | `departamentos` | RH e folha |
| `corp_organograma` | `filial_id` | `filiais` | Empresas e filiais |
| `corp_organograma` | `substituto_id` | `usuarios` | Empresas e filiais |
| `corp_organograma_versoes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `corp_organograma_versoes` | `publicada_por_id` | `usuarios` | Empresas e filiais |
| `corp_politica_ciencias` | `documento_id` | `doc_documentos` | Documentos |
| `corp_politica_ciencias` | `usuario_id` | `usuarios` | Empresas e filiais |
| `corp_politica_versoes` | `aprovador_id` | `usuarios` | Empresas e filiais |
| `corp_politica_versoes` | `autor_id` | `usuarios` | Empresas e filiais |
| `corp_politica_visualizacoes` | `usuario_id` | `usuarios` | Empresas e filiais |
| `corp_politicas` | `aprovador_id` | `usuarios` | Empresas e filiais |
| `corp_propostas_org` | `aprovador_id` | `usuarios` | Empresas e filiais |
| `corp_propostas_org` | `coligada_id` | `coligadas` | Empresas e filiais |
| `corp_propostas_org` | `solicitante_id` | `usuarios` | Empresas e filiais |
| `corp_unidade_empresas` | `coligada_id` | `coligadas` | Empresas e filiais |

## Dicionário das tabelas

### corp_centros_resultado

Corp centros resultado

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(20) | sim | UK |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `unidade_id` | INTEGER | não | FK → `corp_unidades.id` |  | Unidade → corp_unidades.id |
| `pai_id` | INTEGER | não | FK → `corp_centros_resultado.id` |  | Pai → corp_centros_resultado.id |
| `conta_gerencial` | VARCHAR(60) | não |  |  | Conta gerencial |
| `meta_receita` | NUMERIC(15, 2) | não |  |  | Meta receita. meta anual |
| `meta_margem` | NUMERIC(7, 2) | não |  |  | Meta margem. % sobre a receita |
| `periodo_inicial` | DATE | não |  |  | Período inicial |
| `periodo_final` | DATE | não |  |  | Período final |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### corp_cotacoes

Corp cotacoes

Únicas em conjunto: (moeda_origem, moeda_destino, data, tipo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `moeda_origem` | VARCHAR(3) | sim | · índice |  | Moeda origem |
| `moeda_destino` | VARCHAR(3) | sim |  | BRL | Moeda destino |
| `data` | DATE | sim | · índice |  | Data |
| `tipo` | VARCHAR(8) | sim |  | PTAX | Tipo. PTAX / COMPRA / VENDA / MEDIA / FISCAL |
| `valor` | NUMERIC(18, 8) | sim |  |  | Valor. 1 unidade da origem = valor na destino |
| `fonte` | VARCHAR(30) | sim |  | MANUAL | Fonte. MANUAL / BCB_PTAX / ARQUIVO |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |

### corp_cr_centros_custo

Um centro de custo pertence a um único centro de resultado.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `centro_resultado_id` | INTEGER | sim | FK → `corp_centros_resultado.id` (ao excluir: CASCADE) · índice |  | Centro resultado → corp_centros_resultado.id |
| `centro_custo_id` | INTEGER | sim | FK UK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |

### corp_cr_historico

Vigência da atribuição de um centro de custo a um centro de resultado (v5 IJPN-12-03).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `centro_custo_id` | INTEGER | sim | FK → `centros_custo.id` · índice |  | Centro de custo (centros_custo.id) |
| `centro_resultado_id` | INTEGER | sim | FK → `corp_centros_resultado.id` · índice |  | Centro resultado → corp_centros_resultado.id |
| `vigente_desde` | DATE | sim |  |  | Vigente desde |
| `vigente_ate` | DATE | não |  |  | Vigente ate |

### corp_cr_indicadores

Corp cr indicadores

Únicas em conjunto: (centro_resultado_id, indicador_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `centro_resultado_id` | INTEGER | sim | FK → `corp_centros_resultado.id` (ao excluir: CASCADE) · índice |  | Centro resultado → corp_centros_resultado.id |
| `indicador_id` | INTEGER | sim | FK → `ctl_indicadores.id` |  | Indicador → ctl_indicadores.id |
| `meta` | NUMERIC(15, 2) | sim |  |  | Meta |
| `responsavel` | VARCHAR(120) | não |  |  | Responsável |

### corp_datas_especiais

Feriado, ponto facultativo ou expediente extra, com abrangência nacional, estadual, municipal ou da filial.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `data` | DATE | sim | · índice |  | Data |
| `descricao` | VARCHAR(100) | sim |  |  | Descrição |
| `natureza` | VARCHAR(18) | sim |  | FERIADO | Natureza. FERIADO / PONTO_FACULTATIVO / EXPEDIENTE_EXTRA |
| `abrangencia` | VARCHAR(10) | sim |  | NACIONAL | Abrangencia. NACIONAL / ESTADUAL / MUNICIPAL / FILIAL |
| `uf` | VARCHAR(2) | não |  |  | UF |
| `codigo_ibge` | VARCHAR(7) | não |  |  | Código ibge |
| `filial_id` | INTEGER | não | FK → `filiais.id` |  | Filial (filiais.id) |
| `recorrente` | BOOLEAN | sim |  | False | Recorrente. repete todo ano no mesmo dia e mês |
| `bancario` | BOOLEAN | sim |  | False | Bancario. só os bancos fecham (não afeta o expediente) |
| `compensacao` | VARCHAR(200) | não |  |  | Compensacao |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### corp_expedientes

Corp expedientes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK UK → `filiais.id` |  | Filial (filiais.id) |
| `sabado_util` | BOOLEAN | sim |  | False | Sabado util |
| `domingo_util` | BOOLEAN | sim |  | False | Domingo util |
| `ponto_facultativo_util` | BOOLEAN | sim |  | False | Ponto facultativo util |

### corp_grupo_integrantes

Corp grupo integrantes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `grupo_id` | INTEGER | sim | FK → `corp_grupos.id` (ao excluir: CASCADE) · índice |  | Grupo → corp_grupos.id |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `percentual` | NUMERIC(7, 4) | sim |  |  | Percentual. participação da controladora |
| `entrada` | DATE | sim |  |  | Entrada |
| `saida` | DATE | não |  |  | Saída |

### corp_grupos

Corp grupos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(30) | sim | UK |  | Código. também é o "grupo" da consolidação contábil |
| `razao_social` | VARCHAR(150) | sim |  |  | Razão social |
| `controladora_id` | INTEGER | sim | FK → `coligadas.id` |  | Controladora → coligadas.id |
| `responsavel_legal` | VARCHAR(120) | não |  |  | Responsável legal |
| `moeda_funcional` | VARCHAR(3) | sim |  | BRL | Moeda funcional |
| `fuso_horario` | VARCHAR(40) | sim |  | America/Sao_Paulo | Fuso horario |
| `segmento` | VARCHAR(80) | não |  |  | Segmento |
| `data_constituicao` | DATE | não |  |  | Data constituicao |
| `consolidacao_ativa` | BOOLEAN | sim |  | True | Consolidacao ativa |
| `regra_intercompany` | TEXT | não |  |  | Regra intercompany |
| `conselho` | TEXT | não |  |  | Conselho |
| `situacao` | VARCHAR(10) | sim |  | ATIVO | Situação. ATIVO / INATIVO |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### corp_moedas

Corp moedas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(3) | sim | UK |  | Código. ISO 4217 |
| `nome` | VARCHAR(60) | sim |  |  | Nome |
| `simbolo` | VARCHAR(6) | sim |  |  | Simbolo |
| `casas_decimais` | INTEGER | sim |  | 2 | Casas decimais |
| `arredondamento` | VARCHAR(10) | sim |  | NORMAL | Arredondamento. NORMAL / TRUNCAR |
| `dias_validade_cotacao` | INTEGER | sim |  | 5 | Dias validade cotação. cotação mais antiga aceita na conversão |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### corp_organograma

Caixa do organograma:

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `tipo` | VARCHAR(12) | sim |  |  | Tipo |
| `pai_id` | INTEGER | não | FK → `corp_organograma.id` · índice |  | Pai → corp_organograma.id |
| `chefe_id` | INTEGER | não | FK → `usuarios.id` |  | Chefe → usuarios.id |
| `substituto_id` | INTEGER | não | FK → `usuarios.id` |  | Substituto → usuarios.id |
| `departamento_id` | INTEGER | não | FK → `departamentos.id` |  | Departamento → departamentos.id |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `filial_id` | INTEGER | não | FK → `filiais.id` |  | Filial (filiais.id) |
| `ordem` | INTEGER | sim |  | 0 | Ordem |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### corp_organograma_versoes

Corp organograma versoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `estrutura` | JSON | sim |  | list | Estrutura |
| `vigente_desde` | DATE | sim |  |  | Vigente desde |
| `vigente_ate` | DATE | não |  |  | Vigente ate |
| `proposta_id` | INTEGER | não | FK → `corp_propostas_org.id` |  | Proposta → corp_propostas_org.id |
| `publicada_por_id` | INTEGER | não | FK → `usuarios.id` |  | Publicada por → usuarios.id |
| `publicada_em` | DATETIME | sim |  |  | Publicada em |

### corp_politica_ciencias

Corp politica ciencias

Únicas em conjunto: (versao_id, usuario_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `versao_id` | INTEGER | sim | FK → `corp_politica_versoes.id` (ao excluir: CASCADE) · índice |  | Versão → corp_politica_versoes.id |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `em` | DATETIME | sim |  | now | Em |
| `documento_id` | INTEGER | não | FK → `doc_documentos.id` |  | Documento → doc_documentos.id. V10 F25: registro no DMS |

### corp_politica_versoes

Corp politica versoes

Únicas em conjunto: (politica_id, revisao)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `politica_id` | INTEGER | sim | FK → `corp_politicas.id` (ao excluir: CASCADE) · índice |  | Politica → corp_politicas.id |
| `revisao` | INTEGER | sim |  |  | Revisao |
| `alteracao` | VARCHAR(500) | sim |  |  | Alteracao |
| `texto` | TEXT | sim |  |  | Texto |
| `anexo_nome` | VARCHAR(150) | não |  |  | Anexo nome |
| `anexo_tipo` | VARCHAR(80) | não |  |  | Anexo tipo |
| `anexo` | BLOB | não |  |  | Anexo |
| `autor_id` | INTEGER | não | FK → `usuarios.id` |  | Autor → usuarios.id |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `estado` | VARCHAR(12) | sim |  | RASCUNHO | Situação no fluxo |
| `parecer` | VARCHAR(500) | não |  |  | Parecer. RASCUNHO / EM_APROVACAO / APROVADA / REPROVADA / SUBSTITUIDA |
| `criada_em` | DATETIME | sim |  | now | Criada em |
| `aprovada_em` | DATETIME | não |  |  | Aprovada em |

### corp_politica_visualizacoes

V10 F25: o usuário abriu a versão antes de dar ciência.

Únicas em conjunto: (versao_id, usuario_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `versao_id` | INTEGER | sim | FK → `corp_politica_versoes.id` (ao excluir: CASCADE) · índice |  | Versão → corp_politica_versoes.id |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `em` | DATETIME | sim |  | now | Em |

### corp_politicas

Corp politicas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(30) | sim | UK |  | Código |
| `tipo` | VARCHAR(30) | sim |  |  | Tipo. COMPRAS / ALCADAS / VIAGENS / TI / COMPLIANCE / LGPD / ... |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `vigencia_inicial` | DATE | não |  |  | Vigência inicial |
| `vigencia_final` | DATE | não |  |  | Vigência final |
| `unidades` | TEXT | sim |  | [] | Unidades. JSON: ids de corp_unidades (vazio = todas) |
| `perfis` | TEXT | sim |  | [] | Perfis. V10 F25: JSON ids de perfis do público (vazio = todos) |
| `excecoes_permitidas` | TEXT | não |  |  | Excecoes permitidas |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `exige_ciencia` | BOOLEAN | sim |  | True | Exige ciencia |
| `estado` | VARCHAR(10) | sim |  | RASCUNHO | Situação no fluxo. RASCUNHO / VIGENTE / REVOGADA |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### corp_propostas_org

Corp propostas org

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `tipo` | VARCHAR(14) | sim |  |  | Tipo. ORGANIZACIONAL / SOCIETARIA |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `justificativa` | TEXT | sim |  |  | Justificativa |
| `vigencia` | DATE | sim |  |  | Vigência |
| `mudancas` | JSON | sim |  | list | Mudancas |
| `simulacao` | JSON | não |  |  | Simulacao |
| `pareceres` | JSON | sim |  | list | Pareceres |
| `acessos_revalidados` | JSON | sim |  | list | Acessos revalidados |
| `estado` | VARCHAR(10) | sim |  | RASCUNHO | Situação no fluxo |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `historico` | JSON | sim |  | list | Histórico |
| `criada_em` | DATETIME | sim |  |  | Criada em |
| `versao` | INTEGER | sim |  | 1 | Versão |

### corp_unidade_empresas

Corp unidade empresas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `unidade_id` | INTEGER | sim | FK → `corp_unidades.id` (ao excluir: CASCADE) · índice |  | Unidade → corp_unidades.id |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` |  | Empresa (coligadas.id) |
| `percentual_rateio` | NUMERIC(7, 4) | sim |  |  | Percentual rateio |
| `vigencia_inicio` | DATE | sim |  |  | Vigência início |
| `vigencia_fim` | DATE | não |  |  | Vigência fim |

### corp_unidades

Corp unidades

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(20) | sim | UK |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `responsavel` | VARCHAR(120) | não |  |  | Responsável |
| `area_funcional` | VARCHAR(60) | não |  |  | Area funcional |
| `orcamento_anual` | NUMERIC(15, 2) | não |  |  | Orçamento anual |
| `meta_operacional` | VARCHAR(300) | não |  |  | Meta operacional |
| `situacao` | VARCHAR(10) | sim |  | ATIVA | Situação. ATIVA / INATIVA |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
