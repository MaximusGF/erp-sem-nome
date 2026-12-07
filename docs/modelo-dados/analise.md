# Análise (consultas, cubos e Atlas)

5 tabelas, 42 colunas, 4 chaves estrangeiras. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#ANALISE)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`atlas_anotacoes`](#atlas-anotacoes) | Decisão da equipe sobre uma tela do catálogo: | 9 |
| [`consultas_sql`](#consultas-sql) | Sentença SQL salva (somente leitura), com parâmetros `:nome` e variáveis `:$CODCOLIGADA`, `:$CODFILIAL`. | 10 |
| [`cubo_visoes`](#cubo-visoes) | Visão salva de um cubo (dimensões, medidas e filtros escolhidos). | 9 |
| [`dic_colunas`](#dic-colunas) | Dicionário de dados: coluna de uma tabela consultável (sem colunas sensíveis). | 8 |
| [`dic_tabelas`](#dic-tabelas) | Dicionário de dados: tabela ou visão consultável (regenerado na subida a partir dos modelos). | 6 |

## Diagrama de entidades e relacionamentos

Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário abaixo. Caixas com `externa` são tabelas de outro módulo. Linha `||--o{`: a ligação é obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

![Diagrama ER: Análise (consultas, cubos e Atlas)](diagramas/analise.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    atlas_anotacoes {
        int id PK
        varchar tela_id UK
        int usuario_id FK
    }
    consultas_sql {
        int id PK
        int coligada_id FK
        varchar codigo UK
    }
    cubo_visoes {
        int id PK
        int usuario_id FK
        int coligada_id FK
    }
    dic_colunas {
        int id PK
    }
    dic_tabelas {
        varchar tabela PK
    }
    coligadas {
        externa nucleo
    }
    usuarios {
        externa nucleo
    }
    usuarios |o--o{ atlas_anotacoes : "usuario_id"
    coligadas |o--o{ consultas_sql : "coligada_id"
    coligadas ||--o{ cubo_visoes : "coligada_id"
    usuarios ||--o{ cubo_visoes : "usuario_id"
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `atlas_anotacoes` | `usuario_id` | `usuarios` | Empresas e filiais |
| `consultas_sql` | `coligada_id` | `coligadas` | Empresas e filiais |
| `cubo_visoes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `cubo_visoes` | `usuario_id` | `usuarios` | Empresas e filiais |

## Dicionário das tabelas

### atlas_anotacoes

Decisão da equipe sobre uma tela do catálogo:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `tela_id` | VARCHAR(12) | sim | UK · índice |  | Tela |
| `situacao` | VARCHAR(20) | não |  |  | Situação. implementado, parcial, nao_iniciado, descartado |
| `responsavel` | VARCHAR(80) | não |  |  | Responsável |
| `prioridade` | INTEGER | não |  |  | Prioridade. 1 = primeiro |
| `observacao` | TEXT | não |  |  | Observação |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### consultas_sql

Sentença SQL salva (somente leitura), com parâmetros `:nome` e variáveis `:$CODCOLIGADA`, `:$CODFILIAL`.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` |  | Empresa (coligadas.id). vazio = todas |
| `codigo` | VARCHAR(30) | sim | UK |  | Código |
| `titulo` | VARCHAR(120) | sim |  |  | Título |
| `sistema` | VARCHAR(12) | sim |  | GLOBAIS | Sistema |
| `sentenca` | TEXT | sim |  |  | Sentenca |
| `perfis` | VARCHAR(500) | não |  |  | Perfis. ids de perfis autorizados (vazio = quem tem permissão) |
| `criado_por` | INTEGER | não |  |  | Criado por |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cubo_visoes

Visão salva de um cubo (dimensões, medidas e filtros escolhidos).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` |  | Empresa (coligadas.id) |
| `cubo` | VARCHAR(40) | sim |  |  | Cubo |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `configuracao` | TEXT | sim |  |  | Configuracao. JSON |
| `compartilhada` | BOOLEAN | sim |  | False | Compartilhada |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### dic_colunas

Dicionário de dados: coluna de uma tabela consultável (sem colunas sensíveis).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `tabela` | VARCHAR(80) | sim | · índice |  | Tabela |
| `ordem` | INTEGER | sim |  | 0 | Ordem |
| `coluna` | VARCHAR(80) | sim |  |  | Coluna |
| `tipo` | VARCHAR(60) | sim |  |  | Tipo |
| `aceita_nulo` | BOOLEAN | sim |  | True | Aceita nulo |
| `descricao` | VARCHAR(500) | sim |  |  | Descrição |
| `referencia` | VARCHAR(120) | não |  |  | Referência. tabela.coluna da chave estrangeira |

### dic_tabelas

Dicionário de dados: tabela ou visão consultável (regenerado na subida a partir dos modelos).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `tabela` | VARCHAR(80) | sim | PK |  | Tabela |
| `modulo` | VARCHAR(20) | sim | · índice |  | Modulo. sistema/módulo (FINANCEIRO, ESTOQUE...) |
| `descricao` | VARCHAR(500) | sim |  |  | Descrição |
| `colunas` | INTEGER | sim |  | 0 | Colunas |
| `registros_aprox` | INTEGER | não |  |  | Registros aprox |
| `visao` | BOOLEAN | sim |  | False | Visao |
