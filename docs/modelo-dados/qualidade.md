# Qualidade

29 tabelas, 352 colunas, 68 chaves estrangeiras, em 12 diagramas. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#QUALIDADE)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`qua_auditoria_achados`](#qua-auditoria-achados) | Qua auditoria achados | 7 |
| [`qua_auditorias`](#qua-auditorias) | Qua auditorias | 16 |
| [`qua_calibracao_pontos`](#qua-calibracao-pontos) | Qua calibracao pontos | 6 |
| [`qua_calibracoes`](#qua-calibracoes) | Qua calibracoes | 15 |
| [`qua_capa_acao_tipos`](#qua-capa-acao-tipos) | Classificação corretiva/preventiva de cada ação da CAPA (sem alterar a tabela original). | 3 |
| [`qua_capa_acoes`](#qua-capa-acoes) | Qua capa acoes | 8 |
| [`qua_capa_reaberturas`](#qua-capa-reaberturas) | Qua capa reaberturas | 5 |
| [`qua_capa_verificacoes`](#qua-capa-verificacoes) | Qua capa verificacoes | 10 |
| [`qua_capas`](#qua-capas) | Qua capas | 23 |
| [`qua_eventos`](#qua-eventos) | Trilha dos documentos da qualidade (linha do tempo). | 7 |
| [`qua_homologacao_criterios`](#qua-homologacao-criterios) | Qua homologacao criterios | 6 |
| [`qua_homologacoes`](#qua-homologacoes) | Qua homologacoes | 19 |
| [`qua_indicador_serie`](#qua-indicador-serie) | Qua indicador serie | 11 |
| [`qua_indicadores`](#qua-indicadores) | Qua indicadores | 12 |
| [`qua_inspecao_amostras`](#qua-inspecao-amostras) | Qua inspeção amostras | 7 |
| [`qua_inspecoes`](#qua-inspecoes) | Qua inspecoes | 24 |
| [`qua_instrumentos`](#qua-instrumentos) | Qua instrumentos | 16 |
| [`qua_nao_conformidades`](#qua-nao-conformidades) | Qua nao conformidades | 26 |
| [`qua_nc_causas`](#qua-nc-causas) | Qua nc causas | 8 |
| [`qua_nc_contencoes`](#qua-nc-contencoes) | Qua nc contencoes | 8 |
| [`qua_nc_evidencias`](#qua-nc-evidencias) | Qua nc evidencias | 6 |
| [`qua_nc_itens`](#qua-nc-itens) | Qua nc itens | 9 |
| [`qua_nc_tratamentos`](#qua-nc-tratamentos) | Qua nc tratamentos | 17 |
| [`qua_plano_parametros`](#qua-plano-parametros) | Qua plano parâmetros | 7 |
| [`qua_planos`](#qua-planos) | Qua planos | 21 |
| [`qua_quarentena_itens`](#qua-quarentena-itens) | Qua quarentena itens | 6 |
| [`qua_quarentenas`](#qua-quarentenas) | Qua quarentenas | 18 |
| [`qua_reclamacao_evidencias`](#qua-reclamacao-evidencias) | Qua reclamacao evidencias | 5 |
| [`qua_reclamacoes`](#qua-reclamacoes) | Qua reclamacoes | 26 |

## Diagramas de entidades e relacionamentos

O módulo está dividido em grupos: uma tabela central e as que dependem dela. Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário. As ligações com tabelas de fora do grupo vêm listadas abaixo de cada diagrama. Linha `||--o{`: ligação obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

As ligações com `usuarios` (quem criou, aprovou ou é responsável), `coligadas` (empresa) e `filiais` ficam fora dos desenhos, porque quase toda tabela tem; elas aparecem como FK na caixa e no dicionário.

### 1. qua_nao_conformidades e as tabelas que dependem dela

![qua_nao_conformidades e as tabelas que dependem dela](diagramas/qualidade-1.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    qua_nao_conformidades {
        int id PK
        int filial_id FK
        int produto_id FK
        int lote_id FK
        int responsavel_id FK
        int fornecedor_id FK
        int cliente_id FK
    }
    qua_capas {
        int id PK
        int filial_id FK
        int nao_conformidade_id FK
        int dono_id FK
        int verificado_por FK
    }
    qua_nc_tratamentos {
        int id PK
        int nao_conformidade_id FK,UK
        int capa_id FK
    }
    qua_inspecoes {
        int id PK
        int filial_id FK
        int plano_id FK
        int produto_id FK
        int local_id FK
        int lote_id FK
        int instrumento_id FK
        int inspetor_id FK
        int nao_conformidade_id FK
    }
    qua_quarentenas {
        int id PK
        int filial_id FK
        int nao_conformidade_id FK
        int retido_por FK
        int autorizado_por FK
    }
    qua_reclamacoes {
        int id PK
        int filial_id FK
        int cliente_id FK
        int produto_id FK
        int lote_id FK
        int nao_conformidade_id FK
    }
    qua_auditoria_achados {
        int id PK
        int auditoria_id FK
        int nao_conformidade_id FK
    }
    qua_nc_evidencias {
        int id PK
        int nao_conformidade_id FK
    }
    qua_nao_conformidades |o--o{ qua_capas : "nao_conformidade_id"
    qua_capas |o--o{ qua_nc_tratamentos : "capa_id"
    qua_nao_conformidades ||--o{ qua_nc_tratamentos : "nao_conformidade_id"
    qua_nao_conformidades |o--o{ qua_inspecoes : "nao_conformidade_id"
    qua_nao_conformidades |o--o{ qua_quarentenas : "nao_conformidade_id"
    qua_nao_conformidades |o--o{ qua_reclamacoes : "nao_conformidade_id"
    qua_nao_conformidades |o--o{ qua_auditoria_achados : "nao_conformidade_id"
    qua_nao_conformidades ||--o{ qua_nc_evidencias : "nao_conformidade_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `qua_auditoria_achados.auditoria_id` → `qua_auditorias` (Qualidade); `qua_inspecoes.instrumento_id` → `qua_instrumentos` (Qualidade); `qua_inspecoes.local_id` → `locais_estoque` (Estoque e logística); `qua_inspecoes.lote_id` → `est_lotes` (Estoque e logística); `qua_inspecoes.plano_id` → `qua_planos` (Qualidade); `qua_inspecoes.produto_id` → `produtos` (Cadastros); `qua_nao_conformidades.cliente_id` → `parceiros` (Cadastros); `qua_nao_conformidades.fornecedor_id` → `parceiros` (Cadastros); `qua_nao_conformidades.lote_id` → `est_lotes` (Estoque e logística); `qua_nao_conformidades.produto_id` → `produtos` (Cadastros); `qua_reclamacoes.cliente_id` → `parceiros` (Cadastros); `qua_reclamacoes.lote_id` → `est_lotes` (Estoque e logística); `qua_reclamacoes.produto_id` → `produtos` (Cadastros).

### 2. qua_capas e as tabelas que dependem dela

![qua_capas e as tabelas que dependem dela](diagramas/qualidade-2.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    qua_capas {
        int id PK
        int filial_id FK
        int nao_conformidade_id FK
        int dono_id FK
        int verificado_por FK
    }
    qua_capa_acoes {
        int id PK
        int capa_id FK
        int responsavel_id FK
    }
    qua_capa_reaberturas {
        int id PK
        int capa_id FK
        int por_id FK
    }
    qua_capa_verificacoes {
        int id PK
        int capa_id FK
        int avaliador_id FK
    }
    qua_indicador_serie {
        int id PK
        int indicador_id FK
        int capa_id FK
    }
    qua_capas ||--o{ qua_capa_acoes : "capa_id"
    qua_capas ||--o{ qua_capa_reaberturas : "capa_id"
    qua_capas ||--o{ qua_capa_verificacoes : "capa_id"
    qua_capas |o--o{ qua_indicador_serie : "capa_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `qua_capas.nao_conformidade_id` → `qua_nao_conformidades` (Qualidade); `qua_indicador_serie.indicador_id` → `qua_indicadores` (Qualidade).

### 3. qua_nc_tratamentos e as tabelas que dependem dela

![qua_nc_tratamentos e as tabelas que dependem dela](diagramas/qualidade-3.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    qua_nc_tratamentos {
        int id PK
        int nao_conformidade_id FK,UK
        int capa_id FK
    }
    qua_nc_causas {
        int id PK
        int tratamento_id FK
        int avaliada_por_id FK
    }
    qua_nc_contencoes {
        int id PK
        int tratamento_id FK
        int responsavel_id FK
    }
    qua_nc_itens {
        int id PK
        int tratamento_id FK
        int produto_id FK
        int lote_id FK
    }
    qua_nc_tratamentos ||--o{ qua_nc_causas : "tratamento_id"
    qua_nc_tratamentos ||--o{ qua_nc_contencoes : "tratamento_id"
    qua_nc_tratamentos ||--o{ qua_nc_itens : "tratamento_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `qua_nc_itens.lote_id` → `est_lotes` (Estoque e logística); `qua_nc_itens.produto_id` → `produtos` (Cadastros); `qua_nc_tratamentos.capa_id` → `qua_capas` (Qualidade); `qua_nc_tratamentos.nao_conformidade_id` → `qua_nao_conformidades` (Qualidade).

### 4. qua_instrumentos e as tabelas que dependem dela

![qua_instrumentos e as tabelas que dependem dela](diagramas/qualidade-4.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    qua_instrumentos {
        int id PK
        int coligada_id FK
    }
    qua_calibracoes {
        int id PK
        int instrumento_id FK
        int efetivado_por FK
    }
    qua_instrumentos ||--o{ qua_calibracoes : "instrumento_id"
```

</details>

### 5. qua_planos e as tabelas que dependem dela

![qua_planos e as tabelas que dependem dela](diagramas/qualidade-5.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    qua_planos {
        int id PK
        int coligada_id FK
        int produto_id FK
        int criado_por FK
        int aprovado_por FK
    }
    qua_plano_parametros {
        int id PK
        int plano_id FK
    }
    qua_planos ||--o{ qua_plano_parametros : "plano_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `qua_planos.produto_id` → `produtos` (Cadastros).

### 6. qua_calibracoes e as tabelas que dependem dela

![qua_calibracoes e as tabelas que dependem dela](diagramas/qualidade-6.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    qua_calibracoes {
        int id PK
        int instrumento_id FK
        int efetivado_por FK
    }
    qua_calibracao_pontos {
        int id PK
        int calibracao_id FK
    }
    qua_calibracoes ||--o{ qua_calibracao_pontos : "calibracao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `qua_calibracoes.instrumento_id` → `qua_instrumentos` (Qualidade).

### 7. qua_capa_acoes e as tabelas que dependem dela

![qua_capa_acoes e as tabelas que dependem dela](diagramas/qualidade-7.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    qua_capa_acoes {
        int id PK
        int capa_id FK
        int responsavel_id FK
    }
    qua_capa_acao_tipos {
        int id PK
        int acao_id FK,UK
    }
    qua_capa_acoes ||--o{ qua_capa_acao_tipos : "acao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `qua_capa_acoes.capa_id` → `qua_capas` (Qualidade).

### 8. qua_homologacoes e as tabelas que dependem dela

![qua_homologacoes e as tabelas que dependem dela](diagramas/qualidade-8.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    qua_homologacoes {
        int id PK
        int coligada_id FK
        int fornecedor_id FK
        int avaliado_por FK
    }
    qua_homologacao_criterios {
        int id PK
        int homologacao_id FK
    }
    qua_homologacoes ||--o{ qua_homologacao_criterios : "homologacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `qua_homologacoes.fornecedor_id` → `parceiros` (Cadastros).

### 9. qua_inspecoes e as tabelas que dependem dela

![qua_inspecoes e as tabelas que dependem dela](diagramas/qualidade-9.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    qua_inspecoes {
        int id PK
        int filial_id FK
        int plano_id FK
        int produto_id FK
        int local_id FK
        int lote_id FK
        int instrumento_id FK
        int inspetor_id FK
        int nao_conformidade_id FK
    }
    qua_inspecao_amostras {
        int id PK
        int inspecao_id FK
    }
    qua_inspecoes ||--o{ qua_inspecao_amostras : "inspecao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `qua_inspecoes.instrumento_id` → `qua_instrumentos` (Qualidade); `qua_inspecoes.local_id` → `locais_estoque` (Estoque e logística); `qua_inspecoes.lote_id` → `est_lotes` (Estoque e logística); `qua_inspecoes.nao_conformidade_id` → `qua_nao_conformidades` (Qualidade); `qua_inspecoes.plano_id` → `qua_planos` (Qualidade); `qua_inspecoes.produto_id` → `produtos` (Cadastros).

### 10. qua_quarentenas e as tabelas que dependem dela

![qua_quarentenas e as tabelas que dependem dela](diagramas/qualidade-10.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    qua_quarentenas {
        int id PK
        int filial_id FK
        int nao_conformidade_id FK
        int retido_por FK
        int autorizado_por FK
    }
    qua_quarentena_itens {
        int id PK
        int quarentena_id FK
        int lote_id FK
    }
    qua_quarentenas ||--o{ qua_quarentena_itens : "quarentena_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `qua_quarentena_itens.lote_id` → `est_lotes` (Estoque e logística); `qua_quarentenas.nao_conformidade_id` → `qua_nao_conformidades` (Qualidade).

### 11. qua_reclamacoes e as tabelas que dependem dela

![qua_reclamacoes e as tabelas que dependem dela](diagramas/qualidade-11.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    qua_reclamacoes {
        int id PK
        int filial_id FK
        int cliente_id FK
        int produto_id FK
        int lote_id FK
        int nao_conformidade_id FK
    }
    qua_reclamacao_evidencias {
        int id PK
        int reclamacao_id FK
    }
    qua_reclamacoes ||--o{ qua_reclamacao_evidencias : "reclamacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `qua_reclamacoes.cliente_id` → `parceiros` (Cadastros); `qua_reclamacoes.lote_id` → `est_lotes` (Estoque e logística); `qua_reclamacoes.nao_conformidade_id` → `qua_nao_conformidades` (Qualidade); `qua_reclamacoes.produto_id` → `produtos` (Cadastros).

### 12. Tabelas sem ligação direta entre si: qua_auditorias, qua_eventos, qua_indicadores

![Tabelas sem ligação direta entre si: qua_auditorias, qua_eventos, qua_indicadores](diagramas/qualidade-12.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    qua_auditorias {
        int id PK
        int filial_id FK
    }
    qua_eventos {
        int id PK
        int usuario_id FK
    }
    qua_indicadores {
        int id PK
        int coligada_id FK
    }
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `qua_homologacoes` | `fornecedor_id` | `parceiros` | Cadastros |
| `qua_inspecoes` | `local_id` | `locais_estoque` | Estoque e logística |
| `qua_inspecoes` | `lote_id` | `est_lotes` | Estoque e logística |
| `qua_inspecoes` | `produto_id` | `produtos` | Cadastros |
| `qua_nao_conformidades` | `cliente_id` | `parceiros` | Cadastros |
| `qua_nao_conformidades` | `fornecedor_id` | `parceiros` | Cadastros |
| `qua_nao_conformidades` | `lote_id` | `est_lotes` | Estoque e logística |
| `qua_nao_conformidades` | `produto_id` | `produtos` | Cadastros |
| `qua_nc_itens` | `lote_id` | `est_lotes` | Estoque e logística |
| `qua_nc_itens` | `produto_id` | `produtos` | Cadastros |
| `qua_planos` | `produto_id` | `produtos` | Cadastros |
| `qua_quarentena_itens` | `lote_id` | `est_lotes` | Estoque e logística |
| `qua_reclamacoes` | `cliente_id` | `parceiros` | Cadastros |
| `qua_reclamacoes` | `lote_id` | `est_lotes` | Estoque e logística |
| `qua_reclamacoes` | `produto_id` | `produtos` | Cadastros |

## Dicionário das tabelas

### qua_auditoria_achados

Qua auditoria achados

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `auditoria_id` | INTEGER | sim | FK → `qua_auditorias.id` (ao excluir: CASCADE) · índice |  | Auditoria → qua_auditorias.id |
| `requisito` | VARCHAR(120) | sim |  |  | Requisito |
| `descricao` | VARCHAR(500) | sim |  |  | Descrição |
| `evidencia` | VARCHAR(300) | sim |  |  | Evidencia |
| `gravidade` | VARCHAR(10) | sim |  |  | Gravidade. OBSERVACAO / MELHORIA / NC_MENOR / NC_MAIOR |
| `nao_conformidade_id` | INTEGER | não | FK → `qua_nao_conformidades.id` |  | Nao conformidade → qua_nao_conformidades.id |

### qua_auditorias

Qua auditorias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `programa_auditoria` | VARCHAR(80) | sim |  |  | Programa auditoria |
| `norma_criterio` | VARCHAR(120) | sim |  |  | Norma criterio |
| `processo` | VARCHAR(80) | sim |  |  | Processo |
| `auditor` | VARCHAR(120) | sim |  |  | Auditor |
| `auditado` | VARCHAR(120) | sim |  |  | Auditado |
| `data_prevista` | DATE | sim |  |  | Data prevista |
| `data_realizada` | DATE | não |  |  | Data realizada |
| `escopo` | VARCHAR(500) | sim |  |  | Escopo |
| `achados_resumo` | VARCHAR(1000) | não |  |  | Achados resumo |
| `plano_tratamento` | VARCHAR(1000) | não |  |  | Plano tratamento |
| `status` | VARCHAR(12) | sim | · índice | PLANEJADA | Situação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### qua_calibracao_pontos

Qua calibracao pontos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `calibracao_id` | INTEGER | sim | FK → `qua_calibracoes.id` (ao excluir: CASCADE) · índice |  | Calibracao → qua_calibracoes.id |
| `grandeza` | VARCHAR(60) | sim |  |  | Grandeza |
| `valor_padrao` | NUMERIC(15, 6) | sim |  |  | Valor padrao |
| `valor_medido` | NUMERIC(15, 6) | sim |  |  | Valor medido |
| `desvio` | NUMERIC(15, 6) | sim |  | 0 | Desvio |

### qua_calibracoes

Qua calibracoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `instrumento_id` | INTEGER | sim | FK → `qua_instrumentos.id` · índice |  | Instrumento → qua_instrumentos.id |
| `numero` | INTEGER | sim | · índice |  | Número |
| `tipo_calibracao` | VARCHAR(12) | sim |  |  | Tipo calibracao. INTERNA / EXTERNA / VERIFICACAO |
| `laboratorio` | VARCHAR(120) | sim |  |  | Laboratorio |
| `acreditacao` | VARCHAR(40) | não |  |  | Acreditacao. nº de acreditação RBC |
| `data_execucao` | DATE | sim |  |  | Data execucao |
| `proxima_validade` | DATE | sim |  |  | Proxima validade |
| `incerteza` | NUMERIC(15, 6) | não |  |  | Incerteza |
| `certificado` | VARCHAR(300) | não |  |  | Certificado |
| `resultado` | VARCHAR(10) | não |  |  | Resultado. APROVADO / REPROVADO |
| `status` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação |
| `efetivado_por` | INTEGER | não | FK → `usuarios.id` |  | Efetivado por → usuarios.id. RASCUNHO / APROVADA / REPROVADA / CANCELADA |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### qua_capa_acao_tipos

Classificação corretiva/preventiva de cada ação da CAPA (sem alterar a tabela original).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `acao_id` | INTEGER | sim | FK UK → `qua_capa_acoes.id` |  | Acao → qua_capa_acoes.id |
| `tipo` | VARCHAR(10) | sim |  |  | Tipo. CORRETIVA / PREVENTIVA |

### qua_capa_acoes

Qua capa acoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `capa_id` | INTEGER | sim | FK → `qua_capas.id` (ao excluir: CASCADE) · índice |  | Capa → qua_capas.id |
| `descricao` | VARCHAR(300) | sim |  |  | Descrição |
| `responsavel_id` | INTEGER | sim | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `prazo` | DATE | sim |  |  | Prazo |
| `evidencia` | VARCHAR(300) | não |  |  | Evidencia |
| `status` | VARCHAR(10) | sim |  | PENDENTE | Situação. PENDENTE / CONCLUIDA |
| `concluida_em` | DATE | não |  |  | Concluida em |

### qua_capa_reaberturas

Qua capa reaberturas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `capa_id` | INTEGER | sim | FK → `qua_capas.id` · índice |  | Capa → qua_capas.id |
| `motivo` | TEXT | sim |  |  | Motivo |
| `data` | DATETIME | sim |  |  | Data |
| `por_id` | INTEGER | sim | FK → `usuarios.id` |  | Por → usuarios.id |

### qua_capa_verificacoes

Qua capa verificacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `capa_id` | INTEGER | sim | FK → `qua_capas.id` · índice |  | Capa → qua_capas.id |
| `data` | DATE | sim |  |  | Data |
| `periodo_inicio` | DATE | sim |  |  | Período início |
| `periodo_fim` | DATE | sim |  |  | Período fim |
| `amostra` | INTEGER | sim |  |  | Amostra |
| `ocorrencias` | INTEGER | sim |  | 0 | Ocorrencias |
| `resultado` | VARCHAR(9) | sim |  |  | Resultado. EFICAZ / INEFICAZ |
| `evidencia` | TEXT | sim |  |  | Evidencia |
| `avaliador_id` | INTEGER | sim | FK → `usuarios.id` |  | Avaliador → usuarios.id |

### qua_capas

Qua capas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `tipo` | VARCHAR(10) | sim |  |  | Tipo. CORRETIVA / PREVENTIVA |
| `nao_conformidade_id` | INTEGER | não | FK → `qua_nao_conformidades.id` · índice |  | Nao conformidade → qua_nao_conformidades.id |
| `titulo` | VARCHAR(200) | sim |  |  | Título |
| `causa_raiz` | VARCHAR(1000) | sim |  |  | Causa raiz |
| `metodo_analise` | VARCHAR(14) | sim |  |  | Metodo análise. CINCO_PORQUES / ISHIKAWA / PDCA / A3 / OITO_D / FMEA |
| `acao_imediata` | VARCHAR(500) | sim |  |  | Acao imediata |
| `acao_corretiva` | VARCHAR(1000) | sim |  |  | Acao corretiva |
| `dono_id` | INTEGER | sim | FK → `usuarios.id` |  | Dono → usuarios.id |
| `data_limite` | DATE | sim |  |  | Data limite |
| `criterio_eficacia` | VARCHAR(500) | sim |  |  | Criterio eficacia |
| `status` | VARCHAR(14) | sim | · índice | ABERTA | Situação |
| `eficaz` | BOOLEAN | não |  |  | Eficaz. ABERTA / EM_EXECUCAO / EM_VERIFICACAO / ENCERRADA / CANCELADA |
| `verificacao` | VARCHAR(500) | não |  |  | Verificacao |
| `verificado_por` | INTEGER | não | FK → `usuarios.id` |  | Verificado por → usuarios.id |
| `verificado_em` | DATE | não |  |  | Verificado em |
| `motivo_cancelamento` | VARCHAR(300) | não |  |  | Motivo cancelamento |
| `data_verificacao_prevista` | DATE | não |  |  | Data verificacao prevista |
| `ultima_cobranca_eficacia` | DATE | não |  |  | Última cobranca eficacia |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### qua_eventos

Trilha dos documentos da qualidade (linha do tempo).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `documento_tipo` | VARCHAR(20) | sim | · índice |  | Documento tipo |
| `documento_id` | INTEGER | sim | · índice |  | Documento |
| `acao` | VARCHAR(40) | sim |  |  | Acao |
| `descricao` | VARCHAR(500) | sim |  |  | Descrição |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `data_hora` | DATETIME | sim | · índice |  | Data hora |

### qua_homologacao_criterios

Qua homologacao criterios

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `homologacao_id` | INTEGER | sim | FK → `qua_homologacoes.id` (ao excluir: CASCADE) · índice |  | Homologacao → qua_homologacoes.id |
| `criterio` | VARCHAR(80) | sim |  |  | Criterio |
| `peso` | NUMERIC(6, 2) | sim |  |  | Peso |
| `nota` | NUMERIC(5, 2) | sim |  |  | Nota. 0 a 10 |
| `evidencia` | VARCHAR(300) | não |  |  | Evidencia |

### qua_homologacoes

Qua homologacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `fornecedor_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Fornecedor (parceiros.id) |
| `categoria` | VARCHAR(14) | sim |  |  | Categoria |
| `avaliacao_capacidade` | VARCHAR(500) | não |  |  | Avaliacao capacidade. MATERIA_PRIMA / MATERIAL / SERVICO / EMBALAGEM / LOGISTICA / EQUIPAMENTO |
| `questionario` | VARCHAR(1000) | não |  |  | Questionario |
| `certificacao` | VARCHAR(120) | não |  |  | Certificacao |
| `certificacao_validade` | DATE | não |  |  | Certificacao validade |
| `criticidade` | VARCHAR(6) | sim |  |  | Criticidade. BAIXA / MEDIA / ALTA |
| `documentos_legais` | VARCHAR(500) | não |  |  | Documentos legais |
| `pontuacao` | NUMERIC(6, 2) | sim |  | 0 | Pontuacao. 0 a 100 |
| `status` | VARCHAR(22) | sim | · índice | EM_AVALIACAO | Situação |
| `validade` | DATE | não |  |  | Validade. EM_AVALIACAO / HOMOLOGADO / HOMOLOGADO_CONDICIONAL / REPROVADO / SUSPENSO |
| `justificativa` | VARCHAR(500) | não |  |  | Justificativa |
| `avaliado_por` | INTEGER | não | FK → `usuarios.id` |  | Avaliado por → usuarios.id |
| `avaliado_em` | DATE | não |  |  | Avaliado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### qua_indicador_serie

Qua indicador serie

Únicas em conjunto: (indicador_id, competencia)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `indicador_id` | INTEGER | sim | FK → `qua_indicadores.id` (ao excluir: CASCADE) · índice |  | Indicador → qua_indicadores.id |
| `competencia` | DATE | sim |  |  | Competencia. primeiro dia do mês |
| `valor` | NUMERIC(15, 4) | sim |  |  | Valor |
| `meta` | NUMERIC(15, 4) | sim |  |  | Meta |
| `variacao` | NUMERIC(15, 4) | sim |  |  | Variacao |
| `resultado` | VARCHAR(14) | sim |  |  | Resultado. ATINGIDO / NAO_ATINGIDO |
| `origem` | VARCHAR(10) | sim |  |  | Origem. AUTOMATICA / MANUAL |
| `custo_nao_qualidade` | NUMERIC(15, 2) | sim |  | 0 | Custo nao qualidade |
| `plano_melhoria` | TEXT | não |  |  | Plano melhoria |
| `capa_id` | INTEGER | não | FK → `qua_capas.id` |  | Capa → qua_capas.id |

### qua_indicadores

Qua indicadores

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `indicador` | VARCHAR(120) | sim |  |  | Indicador |
| `processo` | VARCHAR(80) | sim |  |  | Processo |
| `metrica` | VARCHAR(30) | sim |  |  | Metrica. fonte automática (ver service.METRICAS) ou MANUAL |
| `unidade` | VARCHAR(10) | sim |  |  | Unidade |
| `sentido` | VARCHAR(14) | sim |  |  | Sentido. MAIOR_MELHOR / MENOR_MELHOR |
| `meta` | NUMERIC(15, 4) | sim |  |  | Meta |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### qua_inspecao_amostras

Qua inspeção amostras

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `inspecao_id` | INTEGER | sim | FK → `qua_inspecoes.id` (ao excluir: CASCADE) · índice |  | Inspeção → qua_inspecoes.id |
| `codigo_amostra` | VARCHAR(30) | sim |  |  | Código amostra |
| `parametro` | VARCHAR(80) | não |  |  | Parâmetro |
| `medida` | NUMERIC(15, 4) | não |  |  | Medida |
| `observacao` | VARCHAR(200) | não |  |  | Observação |
| `status` | VARCHAR(14) | sim |  |  | Situação. CONFORME / NAO_CONFORME |

### qua_inspecoes

Qua inspecoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `tipo` | VARCHAR(10) | sim |  | ESTOQUE | Tipo. ESTOQUE / PROCESSO / FINAL |
| `plano_id` | INTEGER | não | FK → `qua_planos.id` |  | Plano → qua_planos.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `local_id` | INTEGER | não | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `localizacao` | VARCHAR(60) | não |  |  | Localizacao |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` · índice |  | Lote → est_lotes.id |
| `ordem_ref` | VARCHAR(60) | não |  |  | Ordem ref. ordem de produção (processo/final) |
| `etapa` | VARCHAR(60) | não |  |  | Etapa |
| `motivo` | VARCHAR(14) | sim |  |  | Motivo |
| `plano_amostragem` | VARCHAR(120) | sim |  |  | Plano amostragem |
| `tamanho_amostra` | INTEGER | sim |  | 1 | Tamanho amostra |
| `instrumento_id` | INTEGER | não | FK → `qua_instrumentos.id` |  | Instrumento → qua_instrumentos.id |
| `inspetor_id` | INTEGER | não | FK → `usuarios.id` |  | Inspetor → usuarios.id |
| `data_analise` | DATE | não |  |  | Data análise |
| `status` | VARCHAR(12) | sim | · índice | ABERTA | Situação |
| `bloquear_lote` | BOOLEAN | sim |  | True | Bloquear lote. ABERTA / EM_INSPECAO / APROVADA / REPROVADA / CANCELADA |
| `bloqueou_lote` | BOOLEAN | sim |  | False | Bloqueou lote |
| `resultado` | VARCHAR(500) | não |  |  | Resultado |
| `nao_conformidade_id` | INTEGER | não | FK → `qua_nao_conformidades.id` |  | Nao conformidade → qua_nao_conformidades.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### qua_instrumentos

Qua instrumentos

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `tipo` | VARCHAR(40) | não |  |  | Tipo |
| `fabricante` | VARCHAR(60) | não |  |  | Fabricante |
| `numero_serie` | VARCHAR(40) | não |  |  | Número serie |
| `faixa` | VARCHAR(60) | não |  |  | Faixa |
| `tolerancia` | NUMERIC(15, 6) | sim |  |  | Tolerancia. erro máximo admissível |
| `periodicidade_meses` | INTEGER | sim |  | 12 | Periodicidade meses |
| `localizacao` | VARCHAR(60) | não |  |  | Localizacao |
| `status` | VARCHAR(10) | sim |  | ATIVO | Situação. ATIVO / BLOQUEADO / INATIVO |
| `proxima_validade` | DATE | não |  |  | Proxima validade |
| `motivo_bloqueio` | VARCHAR(300) | não |  |  | Motivo bloqueio |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### qua_nao_conformidades

Qua nao conformidades

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `origem` | VARCHAR(14) | sim | · índice |  | Origem |
| `origem_tipo` | VARCHAR(20) | não |  |  | Origem tipo. documento que originou (INSPECAO_EST, ...) |
| `origem_id` | INTEGER | não |  |  | Origem |
| `data` | DATE | sim |  |  | Data |
| `descricao` | VARCHAR(1000) | sim |  |  | Descrição |
| `severidade` | VARCHAR(8) | sim |  |  | Severidade. BAIXA / MEDIA / ALTA / CRITICA |
| `produto_id` | INTEGER | não | FK → `produtos.id` |  | Produto (produtos.id) |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` · índice |  | Lote → est_lotes.id |
| `servico_afetado` | VARCHAR(120) | não |  |  | Serviço afetado |
| `quantidade` | NUMERIC(15, 4) | sim |  | 0 | Quantidade |
| `responsavel_id` | INTEGER | sim | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `fornecedor_id` | INTEGER | não | FK → `parceiros.id` |  | Fornecedor (parceiros.id) |
| `cliente_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente (parceiros.id) |
| `bloqueio_estoque` | BOOLEAN | sim |  | False | Bloqueio estoque |
| `quarentena_id` | INTEGER | não |  |  | Quarentena. qua_quarentenas.id (sem FK: a quarentena já aponta para a NC) |
| `causa_provavel` | VARCHAR(500) | não |  |  | Causa provavel |
| `disposicao` | VARCHAR(16) | não |  |  | Disposicao |
| `custo` | NUMERIC(15, 2) | sim |  | 0 | Custo. custo da não qualidade |
| `status` | VARCHAR(14) | sim | · índice | ABERTA | Situação |
| `encerrada_em` | DATE | não |  |  | Encerrada em. ABERTA / EM_ANALISE / EM_TRATAMENTO / ENCERRADA / CANCELADA |
| `motivo_cancelamento` | VARCHAR(300) | não |  |  | Motivo cancelamento |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### qua_nc_causas

Qua nc causas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `tratamento_id` | INTEGER | sim | FK → `qua_nc_tratamentos.id` (ao excluir: CASCADE) · índice |  | Tratamento → qua_nc_tratamentos.id |
| `metodo` | VARCHAR(14) | sim |  |  | Metodo |
| `hipotese` | TEXT | sim |  |  | Hipotese |
| `prova` | TEXT | sim |  |  | Prova |
| `status` | VARCHAR(10) | sim |  | HIPOTESE | Situação. HIPOTESE / CONFIRMADA / DESCARTADA |
| `avaliada_por_id` | INTEGER | não | FK → `usuarios.id` |  | Avaliada por → usuarios.id |
| `avaliada_em` | DATETIME | não |  |  | Avaliada em |

### qua_nc_contencoes

Qua nc contencoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `tratamento_id` | INTEGER | sim | FK → `qua_nc_tratamentos.id` (ao excluir: CASCADE) · índice |  | Tratamento → qua_nc_tratamentos.id |
| `acao` | VARCHAR(300) | sim |  |  | Acao |
| `responsavel_id` | INTEGER | sim | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `prazo` | DATE | sim |  |  | Prazo |
| `status` | VARCHAR(9) | sim |  | PENDENTE | Situação. PENDENTE / CONCLUIDA |
| `evidencia` | TEXT | não |  |  | Evidencia |
| `concluida_em` | DATETIME | não |  |  | Concluida em |

### qua_nc_evidencias

Qua nc evidencias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `nao_conformidade_id` | INTEGER | sim | FK → `qua_nao_conformidades.id` (ao excluir: CASCADE) · índice |  | Nao conformidade → qua_nao_conformidades.id |
| `arquivo` | VARCHAR(300) | sim |  |  | Arquivo. nome/URL/hash do arquivo na gestão documental |
| `tipo` | VARCHAR(10) | sim |  |  | Tipo. FOTO / LAUDO / DOCUMENTO / VIDEO / OUTRO |
| `coletado_em` | DATE | sim |  |  | Coletado em |
| `descricao` | VARCHAR(200) | não |  |  | Descrição |

### qua_nc_itens

Qua nc itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `tratamento_id` | INTEGER | sim | FK → `qua_nc_tratamentos.id` (ao excluir: CASCADE) · índice |  | Tratamento → qua_nc_tratamentos.id |
| `produto_id` | INTEGER | não | FK → `produtos.id` |  | Produto (produtos.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  | 0 | Quantidade |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` · índice |  | Lote → est_lotes.id |
| `serie` | VARCHAR(60) | não |  |  | Serie |
| `atividade` | VARCHAR(150) | não |  |  | Atividade. serviço/atividade afetada |
| `bloqueou` | BOOLEAN | sim |  | False | Bloqueou |
| `liberado_em` | DATETIME | não |  |  | Liberado em |

### qua_nc_tratamentos

Qua nc tratamentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `nao_conformidade_id` | INTEGER | sim | FK UK → `qua_nao_conformidades.id` |  | Nao conformidade → qua_nao_conformidades.id |
| `fase` | VARCHAR(20) | sim | · índice | REGISTRADA | Fase |
| `detectado_em` | DATETIME | sim |  |  | Detectado em |
| `gravidade` | VARCHAR(8) | sim |  |  | Gravidade |
| `reclassificacoes` | JSON | sim |  | list | Reclassificacoes |
| `capa_id` | INTEGER | não | FK → `qua_capas.id` |  | Capa → qua_capas.id |
| `contida_em` | DATETIME | não |  |  | Contida em |
| `investigacao_em` | DATETIME | não |  |  | Investigacao em |
| `correcao_em` | DATETIME | não |  |  | Correcao em |
| `eficacia_em` | DATETIME | não |  |  | Eficacia em |
| `encerrada_em` | DATETIME | não |  |  | Encerrada em |
| `reaberturas` | INTEGER | sim |  | 0 | Reaberturas |
| `liberacao_autorizada` | BOOLEAN | sim |  | False | Liberacao autorizada |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### qua_plano_parametros

Qua plano parâmetros

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `plano_id` | INTEGER | sim | FK → `qua_planos.id` (ao excluir: CASCADE) · índice |  | Plano → qua_planos.id |
| `variavel` | VARCHAR(80) | sim |  |  | Variavel |
| `unidade` | VARCHAR(10) | sim |  |  | Unidade |
| `nominal` | NUMERIC(15, 4) | não |  |  | Nominal |
| `limite_inferior` | NUMERIC(15, 4) | não |  |  | Limite inferior |
| `limite_superior` | NUMERIC(15, 4) | não |  |  | Limite superior |

### qua_planos

Qua planos

Únicas em conjunto: (coligada_id, codigo, versao)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `tipo` | VARCHAR(12) | sim |  |  | Tipo. RECEBIMENTO / PROCESSO / FINAL / ESTOQUE |
| `produto_id` | INTEGER | não | FK → `produtos.id` |  | Produto (produtos.id) |
| `processo_origem` | VARCHAR(80) | não |  |  | Processo origem |
| `norma_aplicavel` | VARCHAR(80) | não |  |  | Norma aplicavel |
| `etapa_inspecao` | VARCHAR(60) | sim |  |  | Etapa inspeção |
| `caracteristica` | VARCHAR(120) | sim |  |  | Caracteristica |
| `metodo_ensaio` | VARCHAR(14) | sim |  |  | Metodo ensaio |
| `tamanho_amostra` | INTEGER | sim |  | 1 | Tamanho amostra |
| `criterio_aceite` | VARCHAR(200) | sim |  |  | Criterio aceite |
| `frequencia` | VARCHAR(12) | sim |  |  | Frequência |
| `status` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação. RASCUNHO / VIGENTE / OBSOLETO |
| `criado_por` | INTEGER | não | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `aprovado_por` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### qua_quarentena_itens

Qua quarentena itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `quarentena_id` | INTEGER | sim | FK → `qua_quarentenas.id` (ao excluir: CASCADE) · índice |  | Quarentena → qua_quarentenas.id |
| `lote_id` | INTEGER | sim | FK → `est_lotes.id` · índice |  | Lote → est_lotes.id |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `destino` | VARCHAR(12) | não |  |  | Destino. LIBERAR / RETRABALHAR / DEVOLVER / SUCATEAR |
| `bloqueou` | BOOLEAN | sim |  | False | Bloqueou. o bloqueio do lote foi feito por esta quarentena |

### qua_quarentenas

Qua quarentenas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `origem` | VARCHAR(22) | sim |  |  | Origem. NAO_CONFORMIDADE / INSPECAO / MANUAL |
| `nao_conformidade_id` | INTEGER | não | FK → `qua_nao_conformidades.id` |  | Nao conformidade → qua_nao_conformidades.id |
| `local_quarentena` | VARCHAR(60) | sim |  |  | Local quarentena |
| `motivo` | VARCHAR(300) | sim |  |  | Motivo |
| `quantidade_bloqueada` | NUMERIC(15, 4) | sim |  | 0 | Quantidade bloqueada |
| `liberacao_permitida` | VARCHAR(300) | não |  |  | Liberacao permitida. condição para liberar |
| `laudo` | VARCHAR(300) | não |  |  | Laudo |
| `documento_qualidade` | VARCHAR(120) | sim |  |  | Documento qualidade |
| `retido_por` | INTEGER | não | FK → `usuarios.id` |  | Retido por → usuarios.id |
| `autorizado_por` | INTEGER | não | FK → `usuarios.id` |  | Autorizado por → usuarios.id |
| `data_decisao` | DATE | não |  |  | Data decisao |
| `observacao_decisao` | VARCHAR(500) | não |  |  | Observação decisao |
| `status` | VARCHAR(16) | sim | · índice | RETIDA | Situação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### qua_reclamacao_evidencias

Qua reclamacao evidencias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `reclamacao_id` | INTEGER | sim | FK → `qua_reclamacoes.id` (ao excluir: CASCADE) · índice |  | Reclamacao → qua_reclamacoes.id |
| `tipo` | VARCHAR(10) | sim |  |  | Tipo. FOTO / DOCUMENTO / TESTE |
| `referencia` | VARCHAR(300) | sim |  |  | Referência |
| `descricao` | VARCHAR(200) | não |  |  | Descrição |

### qua_reclamacoes

Qua reclamacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente (parceiros.id) |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `nota_venda` | VARCHAR(20) | sim |  |  | Nota venda |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` |  | Lote → est_lotes.id |
| `serie` | VARCHAR(60) | não |  |  | Serie |
| `data_abertura` | DATE | sim |  |  | Data abertura |
| `descricao_falha` | VARCHAR(1000) | sim |  |  | Descrição falha |
| `severidade` | VARCHAR(8) | sim |  |  | Severidade |
| `prazo_resposta` | DATE | sim |  |  | Prazo resposta |
| `procedente` | BOOLEAN | não |  |  | Procedente |
| `analise` | VARCHAR(1000) | não |  |  | Análise |
| `em_garantia` | BOOLEAN | não |  |  | Em garantia |
| `tratativa` | VARCHAR(12) | não |  |  | Tratativa. REPARO / TROCA / DEVOLUCAO / CREDITO / IMPROCEDENTE |
| `tratativa_descricao` | VARCHAR(500) | não |  |  | Tratativa descrição |
| `custo` | NUMERIC(15, 2) | sim |  | 0 | Custo |
| `respondida_em` | DATE | não |  |  | Respondida em |
| `aceite_cliente` | BOOLEAN | não |  |  | Aceite cliente |
| `aceite_em` | DATE | não |  |  | Aceite em |
| `aceite_observacao` | VARCHAR(300) | não |  |  | Aceite observação |
| `nao_conformidade_id` | INTEGER | não | FK → `qua_nao_conformidades.id` |  | Nao conformidade → qua_nao_conformidades.id |
| `status` | VARCHAR(12) | sim | · índice | ABERTA | Situação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
