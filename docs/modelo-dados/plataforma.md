# Plataforma (parâmetros, regras e tabelas)

5 tabelas, 47 colunas, 5 chaves estrangeiras, em 3 diagramas. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#PLATAFORMA)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`plt_parametros_alteracoes`](#plt-parametros-alteracoes) | Cada mudança feita pela central de parâmetros: | 9 |
| [`plt_regras`](#plt-regras) | Regra de negócio configurável: | 15 |
| [`plt_regras_execucoes`](#plt-regras-execucoes) | Toda vez que uma regra disparou: | 7 |
| [`plt_tabela_itens`](#plt-tabela-itens) | Plt tabela itens | 8 |
| [`plt_tabelas`](#plt-tabelas) | Tabela de domínio (códigos oficiais ou da empresa) com colunas livres e vigência por item. | 8 |

## Diagramas de entidades e relacionamentos

O módulo está dividido em grupos: uma tabela central e as que dependem dela. Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário. As ligações com tabelas de fora do grupo vêm listadas abaixo de cada diagrama. Linha `||--o{`: ligação obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

As ligações com `usuarios` (quem criou, aprovou ou é responsável), `coligadas` (empresa) e `filiais` ficam fora dos desenhos, porque quase toda tabela tem; elas aparecem como FK na caixa e no dicionário.

### 1. plt_regras e as tabelas que dependem dela

![plt_regras e as tabelas que dependem dela](diagramas/plataforma-1.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    plt_regras {
        int id PK
        int coligada_id FK
    }
    plt_regras_execucoes {
        int id PK
        int regra_id FK
    }
    plt_regras ||--o{ plt_regras_execucoes : "regra_id"
```

</details>

### 2. plt_tabelas e as tabelas que dependem dela

![plt_tabelas e as tabelas que dependem dela](diagramas/plataforma-2.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    plt_tabelas {
        int id PK
        varchar codigo UK
    }
    plt_tabela_itens {
        int id PK
        int tabela_id FK
    }
    plt_tabelas ||--o{ plt_tabela_itens : "tabela_id"
```

</details>

### 3. Tabelas sem ligação direta entre si: plt_parametros_alteracoes

![Tabelas sem ligação direta entre si: plt_parametros_alteracoes](diagramas/plataforma-3.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    plt_parametros_alteracoes {
        int id PK
        int coligada_id FK
        int usuario_id FK
    }
```

</details>

## Dicionário das tabelas

### plt_parametros_alteracoes

Cada mudança feita pela central de parâmetros:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `secao` | VARCHAR(20) | sim |  |  | Secao |
| `chave` | VARCHAR(60) | sim |  |  | Chave |
| `valor_anterior` | TEXT | não |  |  | Valor anterior |
| `valor_novo` | TEXT | não |  |  | Valor novo |
| `motivo` | VARCHAR(300) | não |  |  | Motivo |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `data_hora` | DATETIME | sim | · índice |  | Data hora |

### plt_regras

Regra de negócio configurável:

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(30) | sim |  |  | Código |
| `descricao` | VARCHAR(160) | sim |  |  | Descrição |
| `evento` | VARCHAR(30) | sim | · índice |  | Evento. TITULO_INCLUIR / BAIXA_INCLUIR / LANCAMENTO_MANUAL |
| `condicoes` | TEXT | sim |  |  | Condições. JSON [{campo, operador, valor}] |
| `combinacao` | VARCHAR(7) | sim |  | TODAS | Combinacao. TODAS / QUALQUER |
| `acao` | VARCHAR(16) | sim |  |  | Acao. BLOQUEAR / AVISAR / EXIGIR_APROVACAO |
| `mensagem` | VARCHAR(300) | sim |  |  | Mensagem |
| `prioridade` | INTEGER | sim |  | 0 | Prioridade |
| `vigencia_inicio` | DATE | não |  |  | Vigência início |
| `vigencia_fim` | DATE | não |  |  | Vigência fim |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### plt_regras_execucoes

Toda vez que uma regra disparou:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `regra_id` | INTEGER | sim | FK → `plt_regras.id` (ao excluir: CASCADE) · índice |  | Regra → plt_regras.id |
| `evento` | VARCHAR(30) | sim |  |  | Evento |
| `acao` | VARCHAR(16) | sim |  |  | Acao |
| `contexto` | TEXT | sim |  |  | Contexto |
| `usuario_id` | INTEGER | não |  |  | Usuário (vw_usuarios.id) |
| `data_hora` | DATETIME | sim | · índice |  | Data hora |

### plt_tabela_itens

Plt tabela itens

Únicas em conjunto: (tabela_id, chave, vigencia_inicio)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `tabela_id` | INTEGER | sim | FK → `plt_tabelas.id` (ao excluir: CASCADE) · índice |  | Tabela → plt_tabelas.id |
| `chave` | VARCHAR(40) | sim |  |  | Chave |
| `descricao` | VARCHAR(300) | sim |  |  | Descrição |
| `valores` | TEXT | sim |  | {} | Valores |
| `vigencia_inicio` | DATE | sim |  | 2000-01-01 | Vigência início |
| `vigencia_fim` | DATE | não |  |  | Vigência fim |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |

### plt_tabelas

Tabela de domínio (códigos oficiais ou da empresa) com colunas livres e vigência por item.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(30) | sim | UK |  | Código |
| `descricao` | VARCHAR(160) | sim |  |  | Descrição |
| `colunas` | TEXT | sim |  | [] | Colunas. JSON: nomes das colunas extras |
| `sistema` | BOOLEAN | sim |  | False | Sistema. oficial: não se exclui |
| `fonte` | VARCHAR(160) | não |  |  | Fonte |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
