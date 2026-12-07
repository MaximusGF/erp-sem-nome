# Marketing, showroom e expansão

4 tabelas, 36 colunas, 10 chaves estrangeiras. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#MARKETING)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`exp_anexos`](#exp-anexos) | Exp anexos | 9 |
| [`exp_eventos`](#exp-eventos) | Exp eventos | 8 |
| [`exp_itens`](#exp-itens) | Exp itens | 6 |
| [`exp_registros`](#exp-registros) | Exp registros | 13 |

## Diagrama de entidades e relacionamentos

Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário abaixo. Caixas com `externa` são tabelas de outro módulo. Linha `||--o{`: a ligação é obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

![Diagrama ER: Marketing, showroom e expansão](diagramas/marketing.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    exp_anexos {
        int id PK
        int registro_id FK
        int enviado_por_id FK
    }
    exp_eventos {
        int id PK
        int registro_id FK
        int usuario_id FK
    }
    exp_itens {
        int id PK
        int registro_id FK
        int criado_por_id FK
    }
    exp_registros {
        int id PK
        int coligada_id FK
        int filial_id FK
        int responsavel_id FK
        int criado_por_id FK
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
    usuarios ||--o{ exp_anexos : "enviado_por_id"
    exp_registros ||--o{ exp_anexos : "registro_id"
    exp_registros ||--o{ exp_eventos : "registro_id"
    usuarios |o--o{ exp_eventos : "usuario_id"
    usuarios ||--o{ exp_itens : "criado_por_id"
    exp_registros ||--o{ exp_itens : "registro_id"
    coligadas ||--o{ exp_registros : "coligada_id"
    usuarios ||--o{ exp_registros : "criado_por_id"
    filiais |o--o{ exp_registros : "filial_id"
    usuarios |o--o{ exp_registros : "responsavel_id"
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `exp_anexos` | `enviado_por_id` | `usuarios` | Empresas e filiais |
| `exp_eventos` | `usuario_id` | `usuarios` | Empresas e filiais |
| `exp_itens` | `criado_por_id` | `usuarios` | Empresas e filiais |
| `exp_registros` | `coligada_id` | `coligadas` | Empresas e filiais |
| `exp_registros` | `criado_por_id` | `usuarios` | Empresas e filiais |
| `exp_registros` | `filial_id` | `filiais` | Empresas e filiais |
| `exp_registros` | `responsavel_id` | `usuarios` | Empresas e filiais |

## Dicionário das tabelas

### exp_anexos

Exp anexos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `registro_id` | INTEGER | sim | FK → `exp_registros.id` (ao excluir: CASCADE) · índice |  | Registro → exp_registros.id |
| `nome` | VARCHAR(200) | sim |  |  | Nome |
| `tipo` | VARCHAR(100) | sim |  |  | Tipo |
| `tamanho` | INTEGER | sim |  |  | Tamanho |
| `sha256` | VARCHAR(64) | sim |  |  | Sha256 |
| `conteudo` | BLOB | sim |  |  | Conteudo |
| `enviado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Enviado por → usuarios.id |
| `enviado_em` | DATETIME | sim |  |  | Enviado em |

### exp_eventos

Exp eventos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `registro_id` | INTEGER | sim | FK → `exp_registros.id` (ao excluir: CASCADE) · índice |  | Registro → exp_registros.id |
| `em` | DATETIME | sim |  |  | Em |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `acao` | VARCHAR(40) | sim |  |  | Acao |
| `de` | VARCHAR(24) | não |  |  | De |
| `para` | VARCHAR(24) | não |  |  | Para |
| `detalhe` | TEXT | não |  |  | Detalhe |

### exp_itens

Exp itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `registro_id` | INTEGER | sim | FK → `exp_registros.id` (ao excluir: CASCADE) · índice |  | Registro → exp_registros.id |
| `grade` | VARCHAR(30) | sim | · índice |  | Grade |
| `dados` | JSON | sim |  | dict | Dados |
| `criado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### exp_registros

Exp registros

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `tipo` | VARCHAR(30) | sim | · índice |  | Tipo |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | não | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | VARCHAR(24) | sim | · índice |  | Número |
| `titulo` | VARCHAR(200) | sim |  |  | Título |
| `estado` | VARCHAR(24) | sim | · índice |  | Situação no fluxo |
| `dados` | JSON | sim |  | dict | Dados |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` · índice |  | Responsável → usuarios.id |
| `criado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
