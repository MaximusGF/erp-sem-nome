# Entregas por setor

5 tabelas, 80 colunas, 16 chaves estrangeiras. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#ENTREGAS)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`ent_comentarios`](#ent-comentarios) | Conversa do pedido ao setor; o comentário interno só o setor vê. | 6 |
| [`ent_configuracao`](#ent-configuracao) | Configuração das entregas de um setor na empresa, com limite em andamento, aceite automático e orientação. | 6 |
| [`ent_historico`](#ent-historico) | Histórico de situação do pedido ao setor, com de, para, quem e quando. | 7 |
| [`ent_pedidos`](#ent-pedidos) | Pedido de um colaborador a um setor, com triagem, aprovações, execução no quadro, entrega e aceite com nota. | 47 |
| [`ent_tipos`](#ent-tipos) | Tipo de pedido que um setor recebe, com campos, prazos de resposta e solução, checklist e quem aprova. | 14 |

## Diagrama de entidades e relacionamentos

Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário abaixo. Caixas com `externa` são tabelas de outro módulo. Linha `||--o{`: a ligação é obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

![Diagrama ER: Entregas por setor](diagramas/entregas.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ent_comentarios {
        int id PK
        int pedido_id FK
        int usuario_id FK
    }
    ent_configuracao {
        int id PK
        int coligada_id FK
    }
    ent_historico {
        int id PK
        int pedido_id FK
        int usuario_id FK
    }
    ent_pedidos {
        int id PK
        int coligada_id FK
        int solicitante_id FK
        int filial_id FK
        int gestor_id FK
        int triador_id FK
        int aprovador_id FK
        int duplicado_de_id FK
        int encaminhado_para_id FK
        int origem_id FK
        int responsavel_id FK
    }
    ent_tipos {
        int id PK
        int coligada_id FK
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
    ent_pedidos ||--o{ ent_comentarios : "pedido_id"
    usuarios ||--o{ ent_comentarios : "usuario_id"
    coligadas ||--o{ ent_configuracao : "coligada_id"
    ent_pedidos ||--o{ ent_historico : "pedido_id"
    usuarios ||--o{ ent_historico : "usuario_id"
    usuarios |o--o{ ent_pedidos : "aprovador_id"
    coligadas ||--o{ ent_pedidos : "coligada_id"
    ent_pedidos |o--o{ ent_pedidos : "duplicado_de_id"
    ent_pedidos |o--o{ ent_pedidos : "encaminhado_para_id"
    filiais |o--o{ ent_pedidos : "filial_id"
    usuarios |o--o{ ent_pedidos : "gestor_id"
    ent_pedidos |o--o{ ent_pedidos : "origem_id"
    usuarios |o--o{ ent_pedidos : "responsavel_id"
    usuarios ||--o{ ent_pedidos : "solicitante_id"
    usuarios |o--o{ ent_pedidos : "triador_id"
    coligadas ||--o{ ent_tipos : "coligada_id"
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `ent_comentarios` | `usuario_id` | `usuarios` | Empresas e filiais |
| `ent_configuracao` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ent_historico` | `usuario_id` | `usuarios` | Empresas e filiais |
| `ent_pedidos` | `aprovador_id` | `usuarios` | Empresas e filiais |
| `ent_pedidos` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ent_pedidos` | `filial_id` | `filiais` | Empresas e filiais |
| `ent_pedidos` | `gestor_id` | `usuarios` | Empresas e filiais |
| `ent_pedidos` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `ent_pedidos` | `solicitante_id` | `usuarios` | Empresas e filiais |
| `ent_pedidos` | `triador_id` | `usuarios` | Empresas e filiais |
| `ent_tipos` | `coligada_id` | `coligadas` | Empresas e filiais |

## Dicionário das tabelas

### ent_comentarios

Conversa do pedido ao setor; o comentário interno só o setor vê.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `pedido_id` | INTEGER | sim | FK → `ent_pedidos.id` (ao excluir: CASCADE) · índice |  | Pedido → ent_pedidos.id |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `texto` | TEXT | sim |  |  | Texto |
| `interno` | BOOLEAN | sim |  | False | Interno. só o setor vê |
| `em` | DATETIME | sim |  |  | Em |

### ent_configuracao

Configuração das entregas de um setor na empresa, com limite em andamento, aceite automático e orientação.

Únicas em conjunto: (coligada_id, modulo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `modulo` | VARCHAR(12) | sim |  |  | Modulo |
| `wip_andamento` | INTEGER | sim |  | 10 | Wip andamento. limite de pedidos em andamento ao mesmo tempo |
| `dias_aceite_automatico` | INTEGER | sim |  | 5 | Dias aceite automatico. sem resposta de quem pediu: concluído |
| `orientacao` | TEXT | não |  |  | Orientacao. texto que aparece para quem vai pedir |

### ent_historico

Histórico de situação do pedido ao setor, com de, para, quem e quando.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `pedido_id` | INTEGER | sim | FK → `ent_pedidos.id` (ao excluir: CASCADE) · índice |  | Pedido → ent_pedidos.id |
| `de` | VARCHAR(24) | não |  |  | De |
| `para` | VARCHAR(24) | sim |  |  | Para |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `em` | DATETIME | sim |  |  | Em |
| `comentario` | TEXT | não |  |  | Comentario |

### ent_pedidos

Pedido de um colaborador a um setor, com triagem, aprovações, execução no quadro, entrega e aceite com nota.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `modulo` | VARCHAR(12) | sim | · índice |  | Modulo |
| `numero` | VARCHAR(24) | sim | · índice |  | Número. ENT-FIN-2026-0001 |
| `tipo_codigo` | VARCHAR(24) | sim |  |  | Tipo código |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Solicitante → usuarios.id |
| `filial_id` | INTEGER | não | FK → `filiais.id` |  | Filial (filiais.id) |
| `area` | VARCHAR(80) | não |  |  | Area |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `descricao` | TEXT | sim |  |  | Descrição |
| `campos_valores` | JSON | sim |  | dict | Campos valores |
| `criticidade` | VARCHAR(8) | sim |  | MEDIA | Criticidade |
| `urgencia` | VARCHAR(9) | sim |  | PLANEJADA | Urgencia |
| `prioridade` | VARCHAR(10) | sim |  | MEDIA | Prioridade. URGENTE / ALTA / MEDIA / BAIXA |
| `prazo_desejado` | DATE | não |  |  | Prazo desejado |
| `status` | VARCHAR(24) | sim | · índice |  | Situação |
| `gestor_id` | INTEGER | não | FK → `usuarios.id` |  | Gestor → usuarios.id. gestor imediato de quem pediu |
| `gestor_decidido_em` | DATETIME | não |  |  | Gestor decidido em |
| `gestor_parecer` | TEXT | não |  |  | Gestor parecer |
| `triador_id` | INTEGER | não | FK → `usuarios.id` |  | Triador → usuarios.id. triagem e aprovação do gestor do setor |
| `triado_em` | DATETIME | não |  |  | Triado em |
| `parecer` | TEXT | não |  |  | Parecer |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `parecer_aprovacao` | TEXT | não |  |  | Parecer aprovação |
| `duplicado_de_id` | INTEGER | não | FK → `ent_pedidos.id` |  | Duplicado de → ent_pedidos.id |
| `encaminhado_para_id` | INTEGER | não | FK → `ent_pedidos.id` |  | Encaminhado para → ent_pedidos.id |
| `origem_id` | INTEGER | não | FK → `ent_pedidos.id` |  | Origem → ent_pedidos.id |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` · índice |  | Responsável → usuarios.id. execução |
| `iniciado_em` | DATETIME | não |  |  | Iniciado em |
| `checklist_feito` | JSON | sim |  | list | Checklist feito. índices do checklist do tipo |
| `entrega_descricao` | TEXT | não |  |  | Entrega descrição |
| `entregue_em` | DATETIME | não |  |  | Entregue em |
| `pergunta` | TEXT | não |  |  | Pergunta. o que o setor perguntou a quem pediu |
| `status_antes_pausa` | VARCHAR(24) | não |  |  | Status antes pausa |
| `concluido_em` | DATETIME | não |  |  | Concluido em. aceite |
| `satisfacao` | INTEGER | não |  |  | Satisfacao |
| `comentario_aceite` | TEXT | não |  |  | Comentario aceite |
| `aceite_automatico` | BOOLEAN | sim |  | False | Aceite automatico |
| `reaberto_vezes` | INTEGER | sim |  | 0 | Reaberto vezes |
| `prazo_resposta` | DATETIME | não |  |  | Prazo resposta. prazos (horas úteis não; corridas, como o SLA do portal de serviços) |
| `prazo_solucao` | DATETIME | não |  |  | Prazo solucao |
| `primeira_resposta_em` | DATETIME | não |  |  | Primeira resposta em |
| `pausado_em` | DATETIME | não |  |  | Pausado em |
| `servico_portal_id` | INTEGER | não |  |  | Serviço portal. aberto pelo catálogo do Portal de serviços |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ent_tipos

Tipo de pedido que um setor recebe, com campos, prazos de resposta e solução, checklist e quem aprova.

Únicas em conjunto: (coligada_id, modulo, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `modulo` | VARCHAR(12) | sim | · índice |  | Modulo |
| `codigo` | VARCHAR(24) | sim |  |  | Código |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `ajuda` | VARCHAR(300) | não |  |  | Ajuda |
| `exige_gestor` | BOOLEAN | sim |  | False | Exige gestor. gestor imediato de quem pede |
| `exige_aprovacao` | BOOLEAN | sim |  | False | Exige aprovação. gestor do setor |
| `sla_resposta_horas` | INTEGER | sim |  | 8 | Sla resposta horas |
| `sla_solucao_horas` | INTEGER | sim |  | 72 | Sla solucao horas |
| `campos` | JSON | sim |  | list | Campos |
| `checklist` | JSON | sim |  | list | Checklist |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `ordem` | INTEGER | sim |  | 0 | Ordem |
