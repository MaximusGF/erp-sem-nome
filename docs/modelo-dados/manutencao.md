# Manutenção e facilities

23 tabelas, 277 colunas, 63 chaves estrangeiras, em 9 diagramas. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#MANUTENCAO)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`man_apontamentos`](#man-apontamentos) | Man apontamentos | 16 |
| [`man_consumos`](#man-consumos) | Man consumos | 11 |
| [`man_contrato_chamados`](#man-contrato-chamados) | Man contrato chamados | 10 |
| [`man_contrato_equipamentos`](#man-contrato-equipamentos) | Man contrato equipamentos | 3 |
| [`man_contrato_medicoes`](#man-contrato-medicoes) | Man contrato medicoes | 14 |
| [`man_contratos`](#man-contratos) | Man contratos | 19 |
| [`man_equipamento_pecas`](#man-equipamento-pecas) | Man equipamento pecas | 5 |
| [`man_equipamentos`](#man-equipamentos) | Man equipamentos | 20 |
| [`man_eventos`](#man-eventos) | Trilha dos documentos da manutenção (linha do tempo). | 8 |
| [`man_inspecao_itens`](#man-inspecao-itens) | Man inspeção itens | 6 |
| [`man_inspecoes`](#man-inspecoes) | Man inspecoes | 16 |
| [`man_leituras`](#man-leituras) | Man leituras | 9 |
| [`man_ordem_operacoes`](#man-ordem-operacoes) | Man ordem operações | 7 |
| [`man_ordem_pecas`](#man-ordem-pecas) | Peça prevista na OS: reservada no estoque na liberação (pelo serviço do estoque). | 6 |
| [`man_ordens`](#man-ordens) | Man ordens | 33 |
| [`man_parada_eventos`](#man-parada-eventos) | Man parada eventos | 5 |
| [`man_paradas`](#man-paradas) | Man paradas | 17 |
| [`man_parametros`](#man-parametros) | Parâmetros por coligada: | 7 |
| [`man_pecas`](#man-pecas) | Item do almoxarifado da manutenção: | 13 |
| [`man_plano_tarefas`](#man-plano-tarefas) | Man plano tarefas | 6 |
| [`man_planos`](#man-planos) | Man planos | 21 |
| [`man_solicitacao_evidencias`](#man-solicitacao-evidencias) | Man solicitação evidencias | 5 |
| [`man_solicitacoes`](#man-solicitacoes) | Man solicitacoes | 20 |

## Diagramas de entidades e relacionamentos

O módulo está dividido em grupos: uma tabela central e as que dependem dela. Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário. As ligações com tabelas de fora do grupo vêm listadas abaixo de cada diagrama. Linha `||--o{`: ligação obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

As ligações com `usuarios` (quem criou, aprovou ou é responsável), `coligadas` (empresa) e `filiais` ficam fora dos desenhos, porque quase toda tabela tem; elas aparecem como FK na caixa e no dicionário.

### 1. man_equipamentos e as tabelas que dependem dela

![man_equipamentos e as tabelas que dependem dela](diagramas/manutencao-1.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    man_equipamentos {
        int id PK
        int filial_id FK
        int bem_id FK,UK
        int centro_custo_id FK
        int responsavel_id FK
    }
    man_ordens {
        int id PK
        int filial_id FK
        int solicitacao_id FK
        int plano_id FK
        int equipamento_id FK
        int contrato_id FK
        int fornecedor_id FK
        int criado_por FK
    }
    man_planos {
        int id PK
        int filial_id FK
        int equipamento_id FK
        int criado_por FK
    }
    man_solicitacoes {
        int id PK
        int filial_id FK
        int solicitante_id FK
        int equipamento_id FK
        int triado_por FK
    }
    man_inspecoes {
        int id PK
        int filial_id FK
        int equipamento_id FK
    }
    man_paradas {
        int id PK
        int filial_id FK
        int equipamento_id FK
        int responsavel_id FK
        int ordem_id FK
    }
    man_contrato_equipamentos {
        int id PK
        int contrato_id FK
        int equipamento_id FK
    }
    man_equipamento_pecas {
        int id PK
        int equipamento_id FK
        int produto_id FK
    }
    man_equipamentos ||--o{ man_ordens : "equipamento_id"
    man_planos |o--o{ man_ordens : "plano_id"
    man_solicitacoes |o--o{ man_ordens : "solicitacao_id"
    man_equipamentos ||--o{ man_planos : "equipamento_id"
    man_equipamentos ||--o{ man_solicitacoes : "equipamento_id"
    man_equipamentos |o--o{ man_inspecoes : "equipamento_id"
    man_equipamentos ||--o{ man_paradas : "equipamento_id"
    man_ordens |o--o{ man_paradas : "ordem_id"
    man_equipamentos ||--o{ man_contrato_equipamentos : "equipamento_id"
    man_equipamentos ||--o{ man_equipamento_pecas : "equipamento_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `man_contrato_equipamentos.contrato_id` → `man_contratos` (Manutenção e facilities); `man_equipamento_pecas.produto_id` → `produtos` (Cadastros); `man_equipamentos.bem_id` → `bens` (Patrimônio); `man_equipamentos.centro_custo_id` → `centros_custo` (Contábil e controladoria); `man_ordens.contrato_id` → `man_contratos` (Manutenção e facilities); `man_ordens.fornecedor_id` → `parceiros` (Cadastros).

### 2. man_equipamentos e as tabelas que dependem dela

![man_equipamentos e as tabelas que dependem dela](diagramas/manutencao-2.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    man_equipamentos {
        int id PK
        int filial_id FK
        int bem_id FK,UK
        int centro_custo_id FK
        int responsavel_id FK
    }
    man_leituras {
        int id PK
        int equipamento_id FK
        int registrado_por FK
    }
    man_pecas {
        int id PK
        int filial_id FK
        int equipamento_id FK
        int produto_id FK
        int local_id FK
    }
    man_equipamentos ||--o{ man_leituras : "equipamento_id"
    man_equipamentos |o--o{ man_pecas : "equipamento_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `man_equipamentos.bem_id` → `bens` (Patrimônio); `man_equipamentos.centro_custo_id` → `centros_custo` (Contábil e controladoria); `man_pecas.local_id` → `locais_estoque` (Estoque e logística); `man_pecas.produto_id` → `produtos` (Cadastros).

### 3. man_ordens e as tabelas que dependem dela

![man_ordens e as tabelas que dependem dela](diagramas/manutencao-3.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    man_ordens {
        int id PK
        int filial_id FK
        int solicitacao_id FK
        int plano_id FK
        int equipamento_id FK
        int contrato_id FK
        int fornecedor_id FK
        int criado_por FK
    }
    man_apontamentos {
        int id PK
        int ordem_id FK
        int usuario_id FK
    }
    man_consumos {
        int id PK
        int apontamento_id FK
        int ordem_id FK
        int produto_id FK
        int lote_id FK
        int local_id FK
        int usuario_id FK
    }
    man_contrato_chamados {
        int id PK
        int contrato_id FK
        int ordem_id FK
    }
    man_ordem_operacoes {
        int id PK
        int ordem_id FK
    }
    man_ordem_pecas {
        int id PK
        int ordem_id FK
        int produto_id FK
        int local_id FK
    }
    man_ordens ||--o{ man_apontamentos : "ordem_id"
    man_apontamentos ||--o{ man_consumos : "apontamento_id"
    man_ordens ||--o{ man_consumos : "ordem_id"
    man_ordens |o--o{ man_contrato_chamados : "ordem_id"
    man_ordens ||--o{ man_ordem_operacoes : "ordem_id"
    man_ordens ||--o{ man_ordem_pecas : "ordem_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `man_consumos.local_id` → `locais_estoque` (Estoque e logística); `man_consumos.lote_id` → `est_lotes` (Estoque e logística); `man_consumos.produto_id` → `produtos` (Cadastros); `man_contrato_chamados.contrato_id` → `man_contratos` (Manutenção e facilities); `man_ordem_pecas.local_id` → `locais_estoque` (Estoque e logística); `man_ordem_pecas.produto_id` → `produtos` (Cadastros); `man_ordens.contrato_id` → `man_contratos` (Manutenção e facilities); `man_ordens.equipamento_id` → `man_equipamentos` (Manutenção e facilities); `man_ordens.fornecedor_id` → `parceiros` (Cadastros); `man_ordens.plano_id` → `man_planos` (Manutenção e facilities); `man_ordens.solicitacao_id` → `man_solicitacoes` (Manutenção e facilities).

### 4. man_contratos e as tabelas que dependem dela

![man_contratos e as tabelas que dependem dela](diagramas/manutencao-4.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    man_contratos {
        int id PK
        int filial_id FK
        int prestador_id FK
        int natureza_id FK
    }
    man_contrato_medicoes {
        int id PK
        int contrato_id FK
        int usuario_id FK
    }
    man_contratos ||--o{ man_contrato_medicoes : "contrato_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `man_contratos.natureza_id` → `naturezas_financeiras` (Cadastros); `man_contratos.prestador_id` → `parceiros` (Cadastros).

### 5. man_planos e as tabelas que dependem dela

![man_planos e as tabelas que dependem dela](diagramas/manutencao-5.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    man_planos {
        int id PK
        int filial_id FK
        int equipamento_id FK
        int criado_por FK
    }
    man_plano_tarefas {
        int id PK
        int plano_id FK
    }
    man_planos ||--o{ man_plano_tarefas : "plano_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `man_planos.equipamento_id` → `man_equipamentos` (Manutenção e facilities).

### 6. man_solicitacoes e as tabelas que dependem dela

![man_solicitacoes e as tabelas que dependem dela](diagramas/manutencao-6.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    man_solicitacoes {
        int id PK
        int filial_id FK
        int solicitante_id FK
        int equipamento_id FK
        int triado_por FK
    }
    man_solicitacao_evidencias {
        int id PK
        int solicitacao_id FK
    }
    man_solicitacoes ||--o{ man_solicitacao_evidencias : "solicitacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `man_solicitacoes.equipamento_id` → `man_equipamentos` (Manutenção e facilities).

### 7. man_inspecoes e as tabelas que dependem dela

![man_inspecoes e as tabelas que dependem dela](diagramas/manutencao-7.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    man_inspecoes {
        int id PK
        int filial_id FK
        int equipamento_id FK
    }
    man_inspecao_itens {
        int id PK
        int inspecao_id FK
    }
    man_inspecoes ||--o{ man_inspecao_itens : "inspecao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `man_inspecoes.equipamento_id` → `man_equipamentos` (Manutenção e facilities).

### 8. man_paradas e as tabelas que dependem dela

![man_paradas e as tabelas que dependem dela](diagramas/manutencao-8.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    man_paradas {
        int id PK
        int filial_id FK
        int equipamento_id FK
        int responsavel_id FK
        int ordem_id FK
    }
    man_parada_eventos {
        int id PK
        int parada_id FK
    }
    man_paradas ||--o{ man_parada_eventos : "parada_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `man_paradas.equipamento_id` → `man_equipamentos` (Manutenção e facilities); `man_paradas.ordem_id` → `man_ordens` (Manutenção e facilities).

### 9. Tabelas sem ligação direta entre si: man_eventos, man_parametros

![Tabelas sem ligação direta entre si: man_eventos, man_parametros](diagramas/manutencao-9.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    man_eventos {
        int id PK
        int filial_id FK
        int usuario_id FK
    }
    man_parametros {
        int coligada_id PK,FK
        int conta_despesa_id FK
        int conta_estoque_id FK
        int natureza_pagar_id FK
    }
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `man_parametros.conta_despesa_id` → `plano_contas` (Contábil e controladoria); `man_parametros.conta_estoque_id` → `plano_contas` (Contábil e controladoria); `man_parametros.natureza_pagar_id` → `naturezas_financeiras` (Cadastros).

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `man_consumos` | `local_id` | `locais_estoque` | Estoque e logística |
| `man_consumos` | `lote_id` | `est_lotes` | Estoque e logística |
| `man_consumos` | `produto_id` | `produtos` | Cadastros |
| `man_contratos` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `man_contratos` | `prestador_id` | `parceiros` | Cadastros |
| `man_equipamento_pecas` | `produto_id` | `produtos` | Cadastros |
| `man_equipamentos` | `bem_id` | `bens` | Patrimônio |
| `man_equipamentos` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `man_ordem_pecas` | `local_id` | `locais_estoque` | Estoque e logística |
| `man_ordem_pecas` | `produto_id` | `produtos` | Cadastros |
| `man_ordens` | `fornecedor_id` | `parceiros` | Cadastros |
| `man_parametros` | `conta_despesa_id` | `plano_contas` | Contábil e controladoria |
| `man_parametros` | `conta_estoque_id` | `plano_contas` | Contábil e controladoria |
| `man_parametros` | `natureza_pagar_id` | `naturezas_financeiras` | Cadastros |
| `man_pecas` | `local_id` | `locais_estoque` | Estoque e logística |
| `man_pecas` | `produto_id` | `produtos` | Cadastros |
| `prd_centro_equipamentos` | `equipamento_id` | `man_equipamentos` | Produção e MRP (entra) |
| `prd_paradas` | `equipamento_id` | `man_equipamentos` | Produção e MRP (entra) |

## Dicionário das tabelas

### man_apontamentos

Man apontamentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ordem_id` | INTEGER | sim | FK → `man_ordens.id` · índice |  | Ordem → man_ordens.id |
| `tecnico` | VARCHAR(80) | sim |  |  | Tecnico |
| `check_in` | DATETIME | sim |  |  | Check in |
| `check_out` | DATETIME | sim |  |  | Check out |
| `horas_trabalhadas` | NUMERIC(15, 2) | sim |  |  | Horas trabalhadas |
| `diagnostico` | TEXT | sim |  |  | Diagnostico |
| `servico_executado` | VARCHAR(255) | sim |  |  | Serviço executado |
| `pecas_utilizadas` | VARCHAR(500) | não |  |  | Pecas utilizadas |
| `evidencia_foto` | VARCHAR(255) | não |  |  | Evidencia foto |
| `valor_pecas` | NUMERIC(15, 2) | sim |  | 0 | Valor pecas |
| `contabilizado` | BOOLEAN | sim |  | False | Contabilizado |
| `status` | VARCHAR(10) | sim |  | REGISTRADO | Situação. REGISTRADO / ESTORNADO |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `registrado_em` | DATETIME | sim |  |  | Registrado em |

### man_consumos

Man consumos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `apontamento_id` | INTEGER | sim | FK → `man_apontamentos.id` (ao excluir: CASCADE) · índice |  | Apontamento → man_apontamentos.id |
| `ordem_id` | INTEGER | sim | FK → `man_ordens.id` · índice |  | Ordem → man_ordens.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` |  | Lote → est_lotes.id |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `custo_unitario` | NUMERIC(15, 4) | sim |  | 0 | Custo unitário |
| `valor` | NUMERIC(15, 2) | sim |  | 0 | Valor |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `data` | DATE | sim |  |  | Data |

### man_contrato_chamados

Man contrato chamados

Únicas em conjunto: (contrato_id, ticket)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `man_contratos.id` (ao excluir: CASCADE) · índice |  | Contrato → man_contratos.id |
| `ticket` | VARCHAR(40) | sim |  |  | Ticket |
| `ordem_id` | INTEGER | não | FK → `man_ordens.id` |  | Ordem → man_ordens.id |
| `abertura` | DATETIME | sim |  |  | Abertura |
| `prazo_resposta` | DATETIME | sim |  |  | Prazo resposta |
| `prazo_solucao` | DATETIME | sim |  |  | Prazo solucao |
| `resposta_em` | DATETIME | não |  |  | Resposta em |
| `solucao_em` | DATETIME | não |  |  | Solucao em |
| `medicao_id` | INTEGER | não |  |  | Medicao |

### man_contrato_equipamentos

Man contrato equipamentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `man_contratos.id` (ao excluir: CASCADE) · índice |  | Contrato → man_contratos.id |
| `equipamento_id` | INTEGER | sim | FK → `man_equipamentos.id` · índice |  | Equipamento → man_equipamentos.id |

### man_contrato_medicoes

Man contrato medicoes

Únicas em conjunto: (contrato_id, competencia)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `man_contratos.id` · índice |  | Contrato → man_contratos.id |
| `competencia` | VARCHAR(7) | sim |  |  | Competencia. AAAA-MM |
| `valor_fixo` | NUMERIC(15, 2) | sim |  | 0 | Valor fixo |
| `chamados` | INTEGER | sim |  | 0 | Chamados |
| `chamados_fora_sla` | INTEGER | sim |  | 0 | Chamados fora sla |
| `valor_chamados` | NUMERIC(15, 2) | sim |  | 0 | Valor chamados |
| `glosa` | NUMERIC(15, 2) | sim |  | 0 | Glosa |
| `valor_total` | NUMERIC(15, 2) | sim |  | 0 | Valor total |
| `vencimento` | DATE | sim |  |  | Vencimento |
| `titulo_id` | INTEGER | não |  |  | Título (titulos.id) |
| `status` | VARCHAR(10) | sim |  | LANCADA | Situação. LANCADA / CANCELADA |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### man_contratos

Man contratos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `prestador_id` | INTEGER | sim | FK → `parceiros.id` |  | Prestador → parceiros.id |
| `escopo` | TEXT | sim |  |  | Escopo |
| `unidades_cobertas` | VARCHAR(200) | sim |  |  | Unidades cobertas |
| `periodicidade` | VARCHAR(12) | sim |  |  | Periodicidade. MENSAL / TRIMESTRAL / SEMESTRAL / ANUAL |
| `modalidade` | VARCHAR(12) | sim |  | FIXO | Modalidade. FIXO / POR_CHAMADO / MISTO |
| `sla_resposta_horas` | INTEGER | sim |  |  | Sla resposta horas |
| `sla_solucao_horas` | INTEGER | sim |  |  | Sla solucao horas |
| `vigencia_inicio` | DATE | sim |  |  | Vigência início |
| `vigencia_fim` | DATE | sim |  |  | Vigência fim |
| `valor_fixo` | NUMERIC(15, 2) | não |  |  | Valor fixo |
| `valor_chamado` | NUMERIC(15, 2) | não |  |  | Valor chamado |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `status` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação |
| `motivo` | VARCHAR(255) | não |  |  | Motivo. RASCUNHO / VIGENTE / ENCERRADO / CANCELADO |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### man_equipamento_pecas

Man equipamento pecas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `equipamento_id` | INTEGER | sim | FK → `man_equipamentos.id` (ao excluir: CASCADE) · índice |  | Equipamento → man_equipamentos.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `quantidade_ideal` | NUMERIC(15, 4) | sim |  | 0 | Quantidade ideal |
| `lead_time_dias` | INTEGER | não |  |  | Lead time dias |

### man_equipamentos

Man equipamentos

Únicas em conjunto: (filial_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `tipo` | VARCHAR(12) | sim |  | EQUIPAMENTO | Tipo. EQUIPAMENTO / INSTALACAO |
| `bem_id` | INTEGER | não | FK UK → `bens.id` |  | Bem → bens.id. bem patrimonial |
| `unidade_fisica` | VARCHAR(80) | não |  |  | Unidade fisica |
| `localizacao` | VARCHAR(80) | sim |  |  | Localizacao |
| `fabricante` | VARCHAR(80) | não |  |  | Fabricante |
| `modelo` | VARCHAR(80) | não |  |  | Modelo |
| `numero_serie` | VARCHAR(60) | não |  |  | Número serie |
| `garantia_fim` | DATE | não |  |  | Garantia fim |
| `manual_tecnico` | VARCHAR(255) | não |  |  | Manual tecnico |
| `criticidade` | VARCHAR(1) | sim |  | B | Criticidade. A (crítico) / B / C |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `status` | VARCHAR(14) | sim | · índice | ATIVO | Situação |
| `motivo_inativacao` | VARCHAR(255) | não |  |  | Motivo inativacao. ATIVO / EM_MANUTENCAO / PARADO / INATIVO |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### man_eventos

Trilha dos documentos da manutenção (linha do tempo).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | não | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `documento_tipo` | VARCHAR(20) | sim | · índice |  | Documento tipo |
| `documento_id` | INTEGER | sim | · índice |  | Documento |
| `acao` | VARCHAR(40) | sim |  |  | Acao |
| `descricao` | VARCHAR(500) | sim |  |  | Descrição |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `data_hora` | DATETIME | sim | · índice |  | Data hora |

### man_inspecao_itens

Man inspeção itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `inspecao_id` | INTEGER | sim | FK → `man_inspecoes.id` (ao excluir: CASCADE) · índice |  | Inspeção → man_inspecoes.id |
| `criterio` | VARCHAR(200) | sim |  |  | Criterio |
| `resultado` | VARCHAR(14) | sim |  | PENDENTE | Resultado |
| `foto` | VARCHAR(255) | não |  |  | Foto. PENDENTE / CONFORME / NAO_CONFORME / NAO_APLICAVEL |
| `observacao` | VARCHAR(255) | não |  |  | Observação |

### man_inspecoes

Man inspecoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `unidade` | VARCHAR(80) | sim |  |  | Unidade |
| `local` | VARCHAR(80) | sim |  |  | Local |
| `equipamento_id` | INTEGER | não | FK → `man_equipamentos.id` |  | Equipamento → man_equipamentos.id |
| `checklist` | VARCHAR(120) | sim |  |  | Checklist |
| `tecnico` | VARCHAR(80) | sim |  |  | Tecnico |
| `data` | DATE | sim |  |  | Data |
| `risco_detectado` | VARCHAR(8) | não |  |  | Risco detectado. NENHUM / BAIXO / MEDIO / ALTO / CRITICO |
| `plano_de_adequacao` | TEXT | não |  |  | Plano de adequacao |
| `status` | VARCHAR(10) | sim | · índice | PROGRAMADA | Situação |
| `solicitacao_id` | INTEGER | não |  |  | Solicitação. PROGRAMADA / REALIZADA / CANCELADA |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### man_leituras

Man leituras

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `equipamento_id` | INTEGER | sim | FK → `man_equipamentos.id` · índice |  | Equipamento → man_equipamentos.id |
| `data` | DATE | sim |  |  | Data |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `unidade` | VARCHAR(12) | sim |  | HORAS | Unidade. HORAS / CICLOS / KM |
| `origem` | VARCHAR(10) | sim |  | MANUAL | Origem. MANUAL / IMPORTADA |
| `observacao` | VARCHAR(200) | não |  |  | Observação |
| `registrado_por` | INTEGER | não | FK → `usuarios.id` |  | Registrado por → usuarios.id |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### man_ordem_operacoes

Man ordem operações

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ordem_id` | INTEGER | sim | FK → `man_ordens.id` (ao excluir: CASCADE) · índice |  | Ordem → man_ordens.id |
| `atividade` | VARCHAR(200) | sim |  |  | Atividade |
| `tecnico` | VARCHAR(80) | sim |  |  | Tecnico |
| `horas` | NUMERIC(15, 2) | sim |  |  | Horas |
| `status` | VARCHAR(10) | sim |  | PENDENTE | Situação. PENDENTE / CONCLUIDA / CANCELADA |
| `observacao` | VARCHAR(255) | não |  |  | Observação |

### man_ordem_pecas

Peça prevista na OS: reservada no estoque na liberação (pelo serviço do estoque).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ordem_id` | INTEGER | sim | FK → `man_ordens.id` (ao excluir: CASCADE) · índice |  | Ordem → man_ordens.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `reserva_id` | INTEGER | não |  |  | Reserva. est_reservas (do estoque) |

### man_ordens

Man ordens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `tipo` | VARCHAR(10) | sim |  |  | Tipo. PREVENTIVA / CORRETIVA / PREDITIVA |
| `origem` | VARCHAR(11) | sim |  | AVULSA | Origem. AVULSA / SOLICITACAO / PLANO |
| `solicitacao_id` | INTEGER | não | FK → `man_solicitacoes.id` |  | Solicitação → man_solicitacoes.id |
| `plano_id` | INTEGER | não | FK → `man_planos.id` · índice |  | Plano → man_planos.id |
| `equipamento_id` | INTEGER | sim | FK → `man_equipamentos.id` · índice |  | Equipamento → man_equipamentos.id |
| `descricao_servico` | TEXT | sim |  |  | Descrição serviço |
| `equipe_designada` | VARCHAR(80) | sim |  |  | Equipe designada |
| `prioridade` | VARCHAR(10) | sim |  | MEDIA | Prioridade |
| `inicio_previsto` | DATETIME | sim |  |  | Início previsto |
| `fim_previsto` | DATETIME | sim |  |  | Fim previsto |
| `custo_estimado` | NUMERIC(15, 2) | não |  |  | Custo estimado |
| `contrato_id` | INTEGER | não | FK → `man_contratos.id` |  | Contrato → man_contratos.id |
| `fornecedor_id` | INTEGER | não | FK → `parceiros.id` |  | Fornecedor (parceiros.id). serviço de terceiro avulso |
| `status` | VARCHAR(12) | sim | · índice | ABERTA | Situação |
| `situacao_anterior` | VARCHAR(14) | não |  |  | Situação anterior. do equipamento, devolvida na conclusão |
| `situacao_bem_anterior` | VARCHAR(14) | não |  |  | Situação bem anterior |
| `iniciada_em` | DATETIME | não |  |  | Iniciada em |
| `concluida_em` | DATETIME | não |  |  | Concluida em |
| `resultado` | TEXT | não |  |  | Resultado |
| `valor_terceiros` | NUMERIC(15, 2) | sim |  | 0 | Valor terceiros |
| `vencimento_terceiros` | DATE | não |  |  | Vencimento terceiros |
| `documento_terceiros` | VARCHAR(40) | não |  |  | Documento terceiros |
| `custo_pecas` | NUMERIC(15, 2) | sim |  | 0 | Custo pecas |
| `custo_mao_obra` | NUMERIC(15, 2) | sim |  | 0 | Custo mao obra |
| `custo_total` | NUMERIC(15, 2) | sim |  | 0 | Custo total |
| `titulo_id` | INTEGER | não |  |  | Título (titulos.id) |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_por` | INTEGER | não | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### man_parada_eventos

Man parada eventos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `parada_id` | INTEGER | sim | FK → `man_paradas.id` (ao excluir: CASCADE) · índice |  | Parada → man_paradas.id |
| `data` | DATETIME | sim |  |  | Data |
| `descricao` | VARCHAR(500) | sim |  |  | Descrição |
| `tempo_minutos` | INTEGER | sim |  |  | Tempo minutos |

### man_paradas

Man paradas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `equipamento_id` | INTEGER | sim | FK → `man_equipamentos.id` · índice |  | Equipamento → man_equipamentos.id |
| `tipo` | VARCHAR(14) | sim |  | NAO_PLANEJADA | Tipo. NAO_PLANEJADA (falha) / PLANEJADA |
| `inicio` | DATETIME | sim |  |  | Início |
| `fim` | DATETIME | não |  |  | Fim |
| `causa_provavel` | TEXT | sim |  |  | Causa provavel |
| `impacto_servico` | VARCHAR(200) | sim |  |  | Impacto serviço |
| `producao_perdida` | NUMERIC(15, 4) | não |  |  | Produção perdida |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `ordem_id` | INTEGER | não | FK → `man_ordens.id` |  | Ordem → man_ordens.id |
| `status` | VARCHAR(10) | sim | · índice | ABERTA | Situação. ABERTA / ENCERRADA / CANCELADA |
| `situacao_anterior` | VARCHAR(14) | não |  |  | Situação anterior |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### man_parametros

Parâmetros por coligada:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `coligada_id` | INTEGER | sim | PK FK → `coligadas.id` |  | Empresa (coligadas.id) |
| `custo_hora_padrao` | NUMERIC(15, 2) | sim |  | 0 | Custo hora padrao |
| `conta_despesa_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta despesa → plano_contas.id. despesa de manutenção |
| `conta_estoque_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta estoque → plano_contas.id. sem ela, a do estoque |
| `natureza_pagar_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza pagar → naturezas_financeiras.id |
| `dias_antecedencia_preventiva` | INTEGER | sim |  | 7 | Dias antecedencia preventiva |
| `dias_alerta_garantia` | INTEGER | sim |  | 30 | Dias alerta garantia |

### man_pecas

Item do almoxarifado da manutenção:

Únicas em conjunto: (local_id, produto_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `tipo` | VARCHAR(10) | sim |  | PECA | Tipo. PECA / FERRAMENTA |
| `equipamento_id` | INTEGER | não | FK → `man_equipamentos.id` |  | Equipamento → man_equipamentos.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `estoque_minimo` | NUMERIC(15, 4) | sim |  |  | Estoque mínimo |
| `quantidade_reposicao` | NUMERIC(15, 4) | não |  |  | Quantidade reposicao |
| `reposicao_prevista` | DATE | não |  |  | Reposicao prevista |
| `requisicao_id` | INTEGER | não |  |  | Requisição. requisição de compra (compras) |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### man_plano_tarefas

Man plano tarefas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `plano_id` | INTEGER | sim | FK → `man_planos.id` (ao excluir: CASCADE) · índice |  | Plano → man_planos.id |
| `etapa` | INTEGER | sim |  |  | Etapa |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `tempo_horas` | NUMERIC(15, 2) | sim |  |  | Tempo horas |
| `criterio_aceite` | VARCHAR(200) | sim |  |  | Criterio aceite |

### man_planos

Man planos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `equipamento_id` | INTEGER | sim | FK → `man_equipamentos.id` · índice |  | Equipamento → man_equipamentos.id |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `periodicidade` | VARCHAR(12) | sim |  |  | Periodicidade |
| `proxima_execucao` | DATE | sim |  |  | Proxima execucao |
| `ultima_execucao` | DATE | não |  |  | Última execucao |
| `tempo_padrao_horas` | NUMERIC(15, 2) | sim |  |  | Tempo padrao horas |
| `tecnico_equipe` | VARCHAR(80) | sim |  |  | Tecnico equipe |
| `prioridade` | VARCHAR(10) | sim |  | MEDIA | Prioridade |
| `checklist` | TEXT | sim |  |  | Checklist |
| `materiais_estimados` | TEXT | não |  |  | Materiais estimados |
| `status` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação |
| `motivo` | VARCHAR(255) | não |  |  | Motivo. RASCUNHO / ATIVO / SUSPENSO / ENCERRADO |
| `criado_por` | INTEGER | não | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `gatilho_uso_intervalo` | NUMERIC(15, 2) | não |  |  | Gatilho uso intervalo |
| `gatilho_uso_unidade` | VARCHAR(12) | não |  |  | Gatilho uso unidade |
| `leitura_ultima_os` | NUMERIC(15, 2) | não |  |  | Leitura última os. contador quando a última OS por uso nasceu |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### man_solicitacao_evidencias

Man solicitação evidencias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `solicitacao_id` | INTEGER | sim | FK → `man_solicitacoes.id` (ao excluir: CASCADE) · índice |  | Solicitação → man_solicitacoes.id |
| `arquivo` | VARCHAR(255) | sim |  |  | Arquivo |
| `categoria` | VARCHAR(10) | sim |  |  | Categoria. FOTO / VIDEO / DOCUMENTO |
| `data` | DATE | sim |  |  | Data |

### man_solicitacoes

Man solicitacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `solicitante` | VARCHAR(80) | sim |  |  | Solicitante |
| `solicitante_id` | INTEGER | não | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `local` | VARCHAR(80) | sim |  |  | Local |
| `equipamento_id` | INTEGER | sim | FK → `man_equipamentos.id` · índice |  | Equipamento → man_equipamentos.id |
| `descricao_defeito` | TEXT | sim |  |  | Descrição defeito |
| `impacto_operacao` | VARCHAR(12) | sim |  |  | Impacto operação. SEM_IMPACTO / PARCIAL / PARADO |
| `prioridade` | VARCHAR(10) | sim |  |  | Prioridade. BAIXA / MEDIA / ALTA / EMERGENCIA |
| `prazo_desejado` | DATE | sim |  |  | Prazo desejado |
| `data_abertura` | DATETIME | sim |  |  | Data abertura |
| `status` | VARCHAR(10) | sim | · índice | ABERTA | Situação |
| `motivo` | VARCHAR(255) | não |  |  | Motivo. ABERTA / APROVADA / REJEITADA / ATENDIDA / CANCELADA |
| `triado_por` | INTEGER | não | FK → `usuarios.id` |  | Triado por → usuarios.id |
| `ordem_id` | INTEGER | não | · índice |  | Ordem |
| `parada_id` | INTEGER | não |  |  | Parada |
| `inspecao_id` | INTEGER | não |  |  | Inspeção |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
