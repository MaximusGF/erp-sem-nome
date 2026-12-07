# Patrimônio

25 tabelas, 317 colunas, 81 chaves estrangeiras, em 7 diagramas. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#PATRIMONIO)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`bens`](#bens) | Bens | 20 |
| [`calculos_depreciacao`](#calculos-depreciacao) | Calculos depreciação | 5 |
| [`depreciacoes`](#depreciacoes) | Depreciacoes | 6 |
| [`grupos_patrimoniais`](#grupos-patrimoniais) | Grupos patrimoniais | 10 |
| [`pat_ajustes`](#pat-ajustes) | Pat ajustes | 22 |
| [`pat_apontamentos_uso`](#pat-apontamentos-uso) | Unidades produzidas/extraídas no mês (método UNIDADES — exaustão e depreciação por uso). | 5 |
| [`pat_aquisicao_custos`](#pat-aquisicao-custos) | Pat aquisição custos | 9 |
| [`pat_aquisicoes`](#pat-aquisicoes) | Pat aquisicoes | 34 |
| [`pat_baixas`](#pat-baixas) | Pat baixas | 23 |
| [`pat_bens_info`](#pat-bens-info) | Complemento do bem sem mexer na tabela `bens`: | 5 |
| [`pat_eventos`](#pat-eventos) | Trilha dos documentos patrimoniais (linha do tempo). | 8 |
| [`pat_historicos_valor`](#pat-historicos-valor) | Linha do tempo do valor do bem. | 11 |
| [`pat_importacoes`](#pat-importacoes) | Registro de cada carga de bens (simulação ou execução) com o resultado por linha. | 11 |
| [`pat_inventario_itens`](#pat-inventario-itens) | Pat inventario itens | 14 |
| [`pat_inventarios`](#pat-inventarios) | Pat inventarios | 16 |
| [`pat_manutencao_servicos`](#pat-manutencao-servicos) | Pat manutenção serviços | 7 |
| [`pat_manutencoes`](#pat-manutencoes) | Manutenção do patrimônio (ERP-0229): | 24 |
| [`pat_parametros`](#pat-parametros) | Pat parâmetros | 8 |
| [`pat_planos`](#pat-planos) | Pat planos | 16 |
| [`pat_saldos_iniciais`](#pat-saldos-iniciais) | Depreciação acumulada trazida do sistema anterior (importação de abertura). | 3 |
| [`pat_seguro_coberturas`](#pat-seguro-coberturas) | Pat seguro coberturas | 6 |
| [`pat_seguros`](#pat-seguros) | Pat seguros | 20 |
| [`pat_transferencia_aceites`](#pat-transferencia-aceites) | Pat transferência aceites | 10 |
| [`pat_transferencia_itens`](#pat-transferencia-itens) | Pat transferência itens | 7 |
| [`pat_transferencias`](#pat-transferencias) | Pat transferencias | 17 |

## Diagramas de entidades e relacionamentos

O módulo está dividido em grupos: uma tabela central e as que dependem dela. Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário. As ligações com tabelas de fora do grupo vêm listadas abaixo de cada diagrama. Linha `||--o{`: ligação obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

As ligações com `usuarios` (quem criou, aprovou ou é responsável), `coligadas` (empresa) e `filiais` ficam fora dos desenhos, porque quase toda tabela tem; elas aparecem como FK na caixa e no dicionário.

### 1. bens e as tabelas que dependem dela

![bens e as tabelas que dependem dela](diagramas/patrimonio-1.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    bens {
        int id PK
        int filial_id FK
        varchar plaqueta UK
        int grupo_id FK
        int fornecedor_id FK
        int centro_custo_id FK
    }
    pat_ajustes {
        int id PK
        int filial_id FK
        int bem_id FK
        int conta_contrapartida_id FK
        int solicitante_id FK
        int aprovador_id FK
    }
    pat_manutencoes {
        int id PK
        int filial_id FK
        int bem_id FK
        int anterior_id FK
        int ajuste_id FK
        int usuario_id FK
    }
    depreciacoes {
        int id PK
        int bem_id FK
        int calculo_id FK
    }
    pat_apontamentos_uso {
        int id PK
        int bem_id FK
    }
    pat_baixas {
        int id PK
        int filial_id FK
        int bem_id FK
        int comprador_id FK
        int movimento_id FK
        int solicitante_id FK
        int aprovador_id FK
    }
    pat_bens_info {
        int bem_id PK,FK
    }
    pat_historicos_valor {
        int id PK
        int bem_id FK
        int conta_id FK
        int usuario_id FK
    }
    bens ||--o{ pat_ajustes : "bem_id"
    pat_ajustes |o--o{ pat_manutencoes : "ajuste_id"
    pat_manutencoes |o--o{ pat_manutencoes : "anterior_id"
    bens ||--o{ pat_manutencoes : "bem_id"
    bens ||--o{ depreciacoes : "bem_id"
    bens ||--o{ pat_apontamentos_uso : "bem_id"
    bens ||--o{ pat_baixas : "bem_id"
    bens ||--o{ pat_bens_info : "bem_id"
    bens ||--o{ pat_historicos_valor : "bem_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `bens.centro_custo_id` → `centros_custo` (Contábil e controladoria); `bens.fornecedor_id` → `parceiros` (Cadastros); `bens.grupo_id` → `grupos_patrimoniais` (Patrimônio); `depreciacoes.calculo_id` → `calculos_depreciacao` (Patrimônio); `pat_ajustes.conta_contrapartida_id` → `plano_contas` (Contábil e controladoria); `pat_baixas.comprador_id` → `parceiros` (Cadastros); `pat_baixas.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `pat_historicos_valor.conta_id` → `plano_contas` (Contábil e controladoria).

### 2. bens e as tabelas que dependem dela

![bens e as tabelas que dependem dela](diagramas/patrimonio-2.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    bens {
        int id PK
        int filial_id FK
        varchar plaqueta UK
        int grupo_id FK
        int fornecedor_id FK
        int centro_custo_id FK
    }
    pat_inventario_itens {
        int id PK
        int inventario_id FK
        int bem_id FK
        int coletado_por_id FK
    }
    pat_planos {
        int id PK
        int bem_id FK,UK
        int conta_despesa_id FK
        int conta_acumulada_id FK
    }
    pat_saldos_iniciais {
        int bem_id PK,FK
    }
    pat_seguro_coberturas {
        int id PK
        int seguro_id FK
        int bem_id FK
    }
    pat_transferencia_itens {
        int id PK
        int transferencia_id FK
        int bem_id FK
        int filial_anterior_id FK
        int centro_custo_anterior_id FK
    }
    bens |o--o{ pat_inventario_itens : "bem_id"
    bens ||--o{ pat_planos : "bem_id"
    bens ||--o{ pat_saldos_iniciais : "bem_id"
    bens ||--o{ pat_seguro_coberturas : "bem_id"
    bens ||--o{ pat_transferencia_itens : "bem_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `bens.centro_custo_id` → `centros_custo` (Contábil e controladoria); `bens.fornecedor_id` → `parceiros` (Cadastros); `bens.grupo_id` → `grupos_patrimoniais` (Patrimônio); `pat_inventario_itens.inventario_id` → `pat_inventarios` (Patrimônio); `pat_planos.conta_acumulada_id` → `plano_contas` (Contábil e controladoria); `pat_planos.conta_despesa_id` → `plano_contas` (Contábil e controladoria); `pat_seguro_coberturas.seguro_id` → `pat_seguros` (Patrimônio); `pat_transferencia_itens.centro_custo_anterior_id` → `centros_custo` (Contábil e controladoria); `pat_transferencia_itens.transferencia_id` → `pat_transferencias` (Patrimônio).

### 3. grupos_patrimoniais e as tabelas que dependem dela

![grupos_patrimoniais e as tabelas que dependem dela](diagramas/patrimonio-3.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    grupos_patrimoniais {
        int id PK
        int coligada_id FK
        int conta_ativo_id FK
        int conta_depreciacao_acumulada_id FK
        int conta_despesa_id FK
    }
    pat_aquisicoes {
        int id PK
        int filial_id FK
        int grupo_id FK
        int conta_patrimonial_id FK
        int fornecedor_id FK
        int movimento_id FK
        int movimento_item_id FK
        int centro_custo_id FK
        int local_id FK
        int solicitante_id FK
        int aprovador_id FK
    }
    grupos_patrimoniais ||--o{ pat_aquisicoes : "grupo_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `grupos_patrimoniais.conta_ativo_id` → `plano_contas` (Contábil e controladoria); `grupos_patrimoniais.conta_depreciacao_acumulada_id` → `plano_contas` (Contábil e controladoria); `grupos_patrimoniais.conta_despesa_id` → `plano_contas` (Contábil e controladoria); `pat_aquisicoes.centro_custo_id` → `centros_custo` (Contábil e controladoria); `pat_aquisicoes.conta_patrimonial_id` → `plano_contas` (Contábil e controladoria); `pat_aquisicoes.fornecedor_id` → `parceiros` (Cadastros); `pat_aquisicoes.local_id` → `locais_estoque` (Estoque e logística); `pat_aquisicoes.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `pat_aquisicoes.movimento_item_id` → `movimento_itens` (Movimentos (pedidos e notas de venda e compra)).

### 4. pat_transferencias e as tabelas que dependem dela

![pat_transferencias e as tabelas que dependem dela](diagramas/patrimonio-4.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    pat_transferencias {
        int id PK
        int filial_id FK
        int filial_destino_id FK
        int centro_custo_destino_id FK
        int solicitante_id FK
    }
    pat_transferencia_aceites {
        int id PK
        int transferencia_id FK
        int usuario_id FK
    }
    pat_transferencias ||--o{ pat_transferencia_aceites : "transferencia_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `pat_transferencias.centro_custo_destino_id` → `centros_custo` (Contábil e controladoria).

### 5. pat_aquisicoes e as tabelas que dependem dela

![pat_aquisicoes e as tabelas que dependem dela](diagramas/patrimonio-5.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    pat_aquisicoes {
        int id PK
        int filial_id FK
        int grupo_id FK
        int conta_patrimonial_id FK
        int fornecedor_id FK
        int movimento_id FK
        int movimento_item_id FK
        int centro_custo_id FK
        int local_id FK
        int solicitante_id FK
        int aprovador_id FK
    }
    pat_aquisicao_custos {
        int id PK
        int aquisicao_id FK
    }
    pat_aquisicoes ||--o{ pat_aquisicao_custos : "aquisicao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `pat_aquisicoes.centro_custo_id` → `centros_custo` (Contábil e controladoria); `pat_aquisicoes.conta_patrimonial_id` → `plano_contas` (Contábil e controladoria); `pat_aquisicoes.fornecedor_id` → `parceiros` (Cadastros); `pat_aquisicoes.grupo_id` → `grupos_patrimoniais` (Patrimônio); `pat_aquisicoes.local_id` → `locais_estoque` (Estoque e logística); `pat_aquisicoes.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `pat_aquisicoes.movimento_item_id` → `movimento_itens` (Movimentos (pedidos e notas de venda e compra)).

### 6. pat_manutencoes e as tabelas que dependem dela

![pat_manutencoes e as tabelas que dependem dela](diagramas/patrimonio-6.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    pat_manutencoes {
        int id PK
        int filial_id FK
        int bem_id FK
        int anterior_id FK
        int ajuste_id FK
        int usuario_id FK
    }
    pat_manutencao_servicos {
        int id PK
        int manutencao_id FK
    }
    pat_manutencoes |o--o{ pat_manutencoes : "anterior_id"
    pat_manutencoes ||--o{ pat_manutencao_servicos : "manutencao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `pat_manutencoes.ajuste_id` → `pat_ajustes` (Patrimônio); `pat_manutencoes.bem_id` → `bens` (Patrimônio).

### 7. Tabelas sem ligação direta entre si: calculos_depreciacao, pat_eventos, pat_importacoes…

![Tabelas sem ligação direta entre si: calculos_depreciacao, pat_eventos, pat_importacoes…](diagramas/patrimonio-7.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    calculos_depreciacao {
        int id PK
        int filial_id FK
    }
    pat_eventos {
        int id PK
        int filial_id FK
        int usuario_id FK
    }
    pat_importacoes {
        int id PK
        int coligada_id FK
        int filial_id FK
        int usuario_id FK
    }
    pat_inventarios {
        int id PK
        int filial_id FK
        int centro_custo_id FK
        int usuario_id FK
    }
    pat_parametros {
        int coligada_id PK,FK
        int conta_contrapartida_aquisicao_id FK
        int conta_obras_andamento_id FK
        int conta_reserva_reavaliacao_id FK
        int conta_perda_valor_id FK
        int conta_receita_alienacao_id FK
    }
    pat_seguros {
        int id PK
        int coligada_id FK
        int filial_id FK
        int seguradora_id FK
        int apolice_anterior_id FK
    }
    pat_seguros |o--o{ pat_seguros : "apolice_anterior_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `pat_inventarios.centro_custo_id` → `centros_custo` (Contábil e controladoria); `pat_parametros.conta_contrapartida_aquisicao_id` → `plano_contas` (Contábil e controladoria); `pat_parametros.conta_obras_andamento_id` → `plano_contas` (Contábil e controladoria); `pat_parametros.conta_perda_valor_id` → `plano_contas` (Contábil e controladoria); `pat_parametros.conta_receita_alienacao_id` → `plano_contas` (Contábil e controladoria); `pat_parametros.conta_reserva_reavaliacao_id` → `plano_contas` (Contábil e controladoria); `pat_seguros.seguradora_id` → `parceiros` (Cadastros).

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `bens` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `bens` | `fornecedor_id` | `parceiros` | Cadastros |
| `grupos_patrimoniais` | `conta_ativo_id` | `plano_contas` | Contábil e controladoria |
| `grupos_patrimoniais` | `conta_depreciacao_acumulada_id` | `plano_contas` | Contábil e controladoria |
| `grupos_patrimoniais` | `conta_despesa_id` | `plano_contas` | Contábil e controladoria |
| `pat_ajustes` | `conta_contrapartida_id` | `plano_contas` | Contábil e controladoria |
| `pat_aquisicoes` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `pat_aquisicoes` | `conta_patrimonial_id` | `plano_contas` | Contábil e controladoria |
| `pat_aquisicoes` | `fornecedor_id` | `parceiros` | Cadastros |
| `pat_aquisicoes` | `local_id` | `locais_estoque` | Estoque e logística |
| `pat_aquisicoes` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `pat_aquisicoes` | `movimento_item_id` | `movimento_itens` | Movimentos (pedidos e notas de venda e compra) |
| `pat_baixas` | `comprador_id` | `parceiros` | Cadastros |
| `pat_baixas` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `pat_historicos_valor` | `conta_id` | `plano_contas` | Contábil e controladoria |
| `pat_inventarios` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `pat_parametros` | `conta_contrapartida_aquisicao_id` | `plano_contas` | Contábil e controladoria |
| `pat_parametros` | `conta_obras_andamento_id` | `plano_contas` | Contábil e controladoria |
| `pat_parametros` | `conta_perda_valor_id` | `plano_contas` | Contábil e controladoria |
| `pat_parametros` | `conta_receita_alienacao_id` | `plano_contas` | Contábil e controladoria |
| `pat_parametros` | `conta_reserva_reavaliacao_id` | `plano_contas` | Contábil e controladoria |
| `pat_planos` | `conta_acumulada_id` | `plano_contas` | Contábil e controladoria |
| `pat_planos` | `conta_despesa_id` | `plano_contas` | Contábil e controladoria |
| `pat_seguros` | `seguradora_id` | `parceiros` | Cadastros |
| `pat_transferencia_itens` | `centro_custo_anterior_id` | `centros_custo` | Contábil e controladoria |
| `pat_transferencias` | `centro_custo_destino_id` | `centros_custo` | Contábil e controladoria |
| `man_equipamentos` | `bem_id` | `bens` | Manutenção e facilities (entra) |

## Dicionário das tabelas

### bens

Bens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `plaqueta` | VARCHAR(20) | sim | UK |  | Plaqueta |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `grupo_id` | INTEGER | sim | FK → `grupos_patrimoniais.id` |  | Grupo → grupos_patrimoniais.id |
| `data_aquisicao` | DATE | sim |  |  | Data aquisição |
| `data_inicio_depreciacao` | DATE | sim |  |  | Data início depreciação |
| `valor_aquisicao` | NUMERIC(15, 2) | sim |  |  | Valor aquisição |
| `valor_residual` | NUMERIC(15, 2) | sim |  | 0 | Valor residual |
| `taxa_anual` | NUMERIC(5, 2) | não |  |  | Taxa anual. sobrepõe a do grupo |
| `fornecedor_id` | INTEGER | não | FK → `parceiros.id` |  | Fornecedor (parceiros.id) |
| `numero_nota` | VARCHAR(20) | não |  |  | Número nota |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `localizacao` | VARCHAR(80) | não |  |  | Localizacao |
| `status` | VARCHAR(8) | sim |  | ATIVO | Situação. ATIVO / BAIXADO |
| `data_baixa` | DATE | não |  |  | Data baixa |
| `valor_venda` | NUMERIC(15, 2) | não |  |  | Valor venda |
| `motivo_baixa` | VARCHAR(200) | não |  |  | Motivo baixa |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### calculos_depreciacao

Calculos depreciação

Únicas em conjunto: (filial_id, ano, mes)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `ano` | INTEGER | sim |  |  | Ano |
| `mes` | INTEGER | sim |  |  | Mes |
| `valor_total` | NUMERIC(15, 2) | sim |  |  | Valor total |

### depreciacoes

Depreciacoes

Únicas em conjunto: (bem_id, ano, mes)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `bem_id` | INTEGER | sim | FK → `bens.id` · índice |  | Bem → bens.id |
| `calculo_id` | INTEGER | sim | FK → `calculos_depreciacao.id` (ao excluir: CASCADE) · índice |  | Calculo → calculos_depreciacao.id |
| `ano` | INTEGER | sim |  |  | Ano |
| `mes` | INTEGER | sim |  |  | Mes |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |

### grupos_patrimoniais

Grupos patrimoniais

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(10) | sim |  |  | Código |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `taxa_anual` | NUMERIC(5, 2) | sim |  |  | Taxa anual. ex.: 10% móveis, 20% veículos (IN RFB 1.700 anexo III) |
| `conta_ativo_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta ativo → plano_contas.id |
| `conta_depreciacao_acumulada_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta depreciação acumulada → plano_contas.id |
| `conta_despesa_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta despesa → plano_contas.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### pat_ajustes

Pat ajustes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `bem_id` | INTEGER | sim | FK → `bens.id` · índice |  | Bem → bens.id |
| `tipo_alteracao` | VARCHAR(20) | sim |  |  | Tipo alteracao |
| `data_vigencia` | DATE | sim |  |  | Data vigência. BENFEITORIA / REAVALIACAO / IMPAIRMENT / REVERSAO_IMPAIRMENT / REVISAO_VIDA_UTIL / REVISAO_RESIDUAL |
| `laudo` | VARCHAR(255) | não |  |  | Laudo |
| `justificativa` | TEXT | sim |  |  | Justificativa |
| `valor_anterior` | NUMERIC(15, 2) | sim |  | 0 | Valor anterior. valor contábil líquido |
| `valor_proposto` | NUMERIC(15, 2) | sim |  | 0 | Valor proposto. novo valor contábil líquido |
| `nova_vida_util_meses` | INTEGER | não |  |  | Nova vida util meses |
| `novo_valor_residual` | NUMERIC(15, 2) | não |  |  | Novo valor residual |
| `conta_contrapartida_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta contrapartida → plano_contas.id |
| `origem` | VARCHAR(12) | sim |  | MANUAL | Origem. MANUAL / MANUTENCAO |
| `origem_id` | INTEGER | não |  |  | Origem |
| `status` | VARCHAR(12) | sim | · índice | RASCUNHO | Situação |
| `solicitante_id` | INTEGER | não | FK → `usuarios.id` |  | Solicitante → usuarios.id. RASCUNHO / EM_APROVACAO / APROVADO / REJEITADO / CANCELADO |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### pat_apontamentos_uso

Unidades produzidas/extraídas no mês (método UNIDADES — exaustão e depreciação por uso).

Únicas em conjunto: (bem_id, ano, mes)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `bem_id` | INTEGER | sim | FK → `bens.id` · índice |  | Bem → bens.id |
| `ano` | INTEGER | sim |  |  | Ano |
| `mes` | INTEGER | sim |  |  | Mes |
| `unidades` | NUMERIC(15, 4) | sim |  |  | Unidades |

### pat_aquisicao_custos

Pat aquisição custos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `aquisicao_id` | INTEGER | sim | FK → `pat_aquisicoes.id` (ao excluir: CASCADE) · índice |  | Aquisição → pat_aquisicoes.id |
| `tipo` | VARCHAR(24) | sim |  |  | Tipo |
| `documento` | VARCHAR(60) | sim |  |  | Documento. MATERIAL / SERVICO / OUTROS |
| `data` | DATE | não |  |  | Data |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `elegivel` | BOOLEAN | sim |  | True | Elegivel |
| `observacao` | VARCHAR(200) | não |  |  | Observação |
| `lancado` | BOOLEAN | sim |  | False | Lancado. obra: custo já levado a obras em andamento |

### pat_aquisicoes

Pat aquisicoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `tipo` | VARCHAR(8) | sim |  |  | Tipo. NOTA / AVULSA / OBRA |
| `status` | VARCHAR(14) | sim | · índice | RASCUNHO | Situação |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição. RASCUNHO / EM_ANDAMENTO (obra) / EM_APROVACAO / INCORPORADA / CANCELADA / ESTORNADA |
| `plaqueta` | VARCHAR(20) | sim |  |  | Plaqueta |
| `quantidade` | INTEGER | sim |  | 1 | Quantidade. lote: gera um bem por unidade |
| `grupo_id` | INTEGER | sim | FK → `grupos_patrimoniais.id` |  | Grupo → grupos_patrimoniais.id |
| `conta_patrimonial_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta patrimonial → plano_contas.id |
| `fornecedor_id` | INTEGER | não | FK → `parceiros.id` |  | Fornecedor (parceiros.id) |
| `pedido_compra` | VARCHAR(30) | não |  |  | Pedido compra |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` |  | Movimento (movimentos.id) |
| `movimento_item_id` | INTEGER | não | FK → `movimento_itens.id` · índice |  | Movimento item → movimento_itens.id |
| `nota_fiscal` | VARCHAR(20) | não |  |  | Nota fiscal |
| `data_incorporacao` | DATE | sim |  |  | Data incorporacao |
| `data_inicio_depreciacao` | DATE | não |  |  | Data início depreciação |
| `valor_residual` | NUMERIC(15, 2) | sim |  | 0 | Valor residual |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `localizacao` | VARCHAR(80) | não |  |  | Localizacao |
| `responsavel` | VARCHAR(80) | não |  |  | Responsável |
| `baixar_estoque` | BOOLEAN | sim |  | False | Baixar estoque |
| `local_id` | INTEGER | não | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `custo_estoque_unitario` | NUMERIC(15, 4) | não |  |  | Custo estoque unitário. da saída do estoque |
| `gerar_titulo` | BOOLEAN | sim |  | False | Gerar título |
| `vencimento` | DATE | não |  |  | Vencimento |
| `titulo_id` | INTEGER | não |  |  | Título (titulos.id) |
| `observacao` | TEXT | não |  |  | Observação |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `solicitante_id` | INTEGER | não | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### pat_baixas

Pat baixas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `bem_id` | INTEGER | sim | FK → `bens.id` · índice |  | Bem → bens.id |
| `tipo_baixa` | VARCHAR(14) | sim |  |  | Tipo baixa |
| `data_baixa` | DATE | sim |  |  | Data baixa. VENDA / DOACAO / SINISTRO / FURTO / PERDA / OBSOLESCENCIA / SUCATA |
| `comprador_id` | INTEGER | não | FK → `parceiros.id` |  | Comprador → parceiros.id |
| `preco_venda` | NUMERIC(15, 2) | sim |  | 0 | Preço venda |
| `documento_fiscal` | VARCHAR(44) | não |  |  | Documento fiscal |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` |  | Movimento (movimentos.id) |
| `gerar_titulo` | BOOLEAN | sim |  | False | Gerar título |
| `vencimento` | DATE | não |  |  | Vencimento |
| `titulo_id` | INTEGER | não |  |  | Título (titulos.id) |
| `motivo` | VARCHAR(255) | sim |  |  | Motivo |
| `valor_contabil_liquido` | NUMERIC(15, 2) | não |  |  | Valor contábil líquido |
| `depreciacao_acumulada` | NUMERIC(15, 2) | não |  |  | Depreciação acumulada |
| `resultado` | NUMERIC(15, 2) | não |  |  | Resultado |
| `status` | VARCHAR(12) | sim | · índice | RASCUNHO | Situação |
| `solicitante_id` | INTEGER | não | FK → `usuarios.id` |  | Solicitante → usuarios.id. RASCUNHO / EM_APROVACAO / BAIXADA / CANCELADA / ESTORNADA |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### pat_bens_info

Complemento do bem sem mexer na tabela `bens`:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `bem_id` | INTEGER | sim | PK FK → `bens.id` (ao excluir: CASCADE) |  | Bem → bens.id |
| `responsavel` | VARCHAR(80) | não |  |  | Responsável |
| `situacao_uso` | VARCHAR(14) | sim |  | EM_USO | Situação uso. EM_USO / OCIOSO / EM_MANUTENCAO / CEDIDO |
| `numero_serie` | VARCHAR(60) | não |  |  | Número serie |
| `observacao` | VARCHAR(255) | não |  |  | Observação |

### pat_eventos

Trilha dos documentos patrimoniais (linha do tempo).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `documento_tipo` | VARCHAR(20) | sim | · índice |  | Documento tipo |
| `documento_id` | INTEGER | sim | · índice |  | Documento |
| `acao` | VARCHAR(40) | sim |  |  | Acao |
| `descricao` | VARCHAR(500) | sim |  |  | Descrição |
| `filial_id` | INTEGER | não | FK → `filiais.id` |  | Filial (filiais.id) |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `data_hora` | DATETIME | sim | · índice | now | Data hora |

### pat_historicos_valor

Linha do tempo do valor do bem.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `bem_id` | INTEGER | sim | FK → `bens.id` (ao excluir: CASCADE) · índice |  | Bem → bens.id |
| `data` | DATE | sim |  |  | Data |
| `tipo` | VARCHAR(20) | sim |  |  | Tipo |
| `delta` | NUMERIC(15, 2) | sim |  | 0 | Delta. AQUISICAO / BENFEITORIA / REAVALIACAO / IMPAIRMENT / REVERSAO_IMPAIRMENT / REVISAO_VIDA_UTIL / REVISAO_RESIDUAL |
| `conta_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta → plano_contas.id |
| `documento` | VARCHAR(80) | não |  |  | Documento |
| `origem` | VARCHAR(20) | sim |  |  | Origem |
| `origem_id` | INTEGER | não |  |  | Origem |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | now | Data e hora da inclusão |

### pat_importacoes

Registro de cada carga de bens (simulação ou execução) com o resultado por linha.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `arquivo` | VARCHAR(120) | sim |  |  | Arquivo |
| `simulacao` | BOOLEAN | sim |  | True | Simulacao |
| `linhas` | INTEGER | sim |  | 0 | Linhas |
| `criadas` | INTEGER | sim |  | 0 | Criadas |
| `rejeitadas` | INTEGER | sim |  | 0 | Rejeitadas |
| `resultado` | TEXT | sim |  | [] | Resultado |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `data_hora` | DATETIME | sim | · índice | now | Data hora |

### pat_inventario_itens

Pat inventario itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `inventario_id` | INTEGER | sim | FK → `pat_inventarios.id` (ao excluir: CASCADE) · índice |  | Inventario → pat_inventarios.id |
| `bem_id` | INTEGER | não | FK → `bens.id` |  | Bem → bens.id |
| `tombo` | VARCHAR(20) | sim |  |  | Tombo |
| `esperado` | BOOLEAN | sim |  | True | Esperado. veio do cadastro no início da contagem |
| `descricao` | VARCHAR(120) | não |  |  | Descrição |
| `local_esperado` | VARCHAR(80) | não |  |  | Local esperado |
| `local_fisico` | VARCHAR(80) | não |  |  | Local fisico |
| `situacao` | VARCHAR(16) | sim |  | PENDENTE | Situação |
| `responsavel` | VARCHAR(80) | não |  |  | Responsável. PENDENTE / LOCALIZADO / LOCAL_DIVERGENTE / NAO_LOCALIZADO / NAO_CADASTRADO / AVARIADO |
| `evidencia` | VARCHAR(255) | não |  |  | Evidencia |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `coletado_em` | DATETIME | não |  |  | Coletado em |
| `coletado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Coletado por → usuarios.id |

### pat_inventarios

Pat inventarios

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `campanha` | VARCHAR(80) | sim |  |  | Campanha |
| `data_corte` | DATE | sim |  |  | Data corte |
| `metodo_coleta` | VARCHAR(14) | sim |  | PLAQUETA | Metodo coleta |
| `equipe_conferente` | VARCHAR(200) | sim |  |  | Equipe conferente. PLAQUETA / CODIGO_BARRAS / QRCODE / RFID / MANUAL |
| `localizacao_filtro` | VARCHAR(80) | não |  |  | Localizacao filtro |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `status` | VARCHAR(12) | sim | · índice | ABERTO | Situação |
| `aplicou_localizacao` | BOOLEAN | sim |  | False | Aplicou localizacao. ABERTO / EM_CONTAGEM / CONCLUIDO / CANCELADO |
| `concluido_em` | DATETIME | não |  |  | Concluido em |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### pat_manutencao_servicos

Pat manutenção serviços

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `manutencao_id` | INTEGER | sim | FK → `pat_manutencoes.id` (ao excluir: CASCADE) · índice |  | Manutenção → pat_manutencoes.id |
| `tarefa` | VARCHAR(200) | sim |  |  | Tarefa |
| `responsavel` | VARCHAR(80) | sim |  |  | Responsável |
| `prazo` | DATE | não |  |  | Prazo |
| `status` | VARCHAR(10) | sim |  | PENDENTE | Situação. PENDENTE / CONCLUIDO / CANCELADO |
| `observacao` | VARCHAR(255) | não |  |  | Observação |

### pat_manutencoes

Manutenção do patrimônio (ERP-0229):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `bem_id` | INTEGER | sim | FK → `bens.id` · índice |  | Bem → bens.id |
| `tipo` | VARCHAR(10) | sim |  |  | Tipo. PREVENTIVA / CORRETIVA |
| `periodicidade` | VARCHAR(10) | sim |  | NENHUMA | Periodicidade |
| `equipe` | VARCHAR(120) | sim |  |  | Equipe. NENHUMA / MENSAL / BIMESTRAL / TRIMESTRAL / SEMESTRAL / ANUAL |
| `data_programada` | DATE | sim |  |  | Data programada |
| `pecas_previstas` | TEXT | não |  |  | Pecas previstas |
| `custo_estimado` | NUMERIC(15, 2) | sim |  | 0 | Custo estimado |
| `custo_real` | NUMERIC(15, 2) | não |  |  | Custo real |
| `valor_capitalizar` | NUMERIC(15, 2) | sim |  | 0 | Valor capitalizar. melhoria → benfeitoria |
| `resultado` | TEXT | não |  |  | Resultado |
| `proxima_execucao` | DATE | não |  |  | Proxima execucao |
| `status` | VARCHAR(12) | sim | · índice | PROGRAMADA | Situação |
| `situacao_anterior` | VARCHAR(14) | não |  |  | Situação anterior. situação de uso antes da execução |
| `iniciada_em` | DATETIME | não |  |  | Iniciada em |
| `concluida_em` | DATE | não |  |  | Concluida em |
| `anterior_id` | INTEGER | não | FK → `pat_manutencoes.id` |  | Anterior → pat_manutencoes.id. preventiva que gerou esta |
| `ajuste_id` | INTEGER | não | FK → `pat_ajustes.id` |  | Ajuste → pat_ajustes.id |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### pat_parametros

Pat parâmetros

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `coligada_id` | INTEGER | sim | PK FK → `coligadas.id` |  | Empresa (coligadas.id) |
| `conta_contrapartida_aquisicao_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta contrapartida aquisição → plano_contas.id |
| `conta_obras_andamento_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta obras andamento → plano_contas.id |
| `conta_reserva_reavaliacao_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta reserva reavaliacao → plano_contas.id |
| `conta_perda_valor_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta perda valor → plano_contas.id |
| `conta_receita_alienacao_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta receita alienacao → plano_contas.id |
| `dias_alerta_seguro` | INTEGER | sim |  | 30 | Dias alerta seguro |
| `exige_segregacao` | BOOLEAN | sim |  | True | Exige segregacao. aprovador diferente do solicitante |

### pat_planos

Pat planos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `bem_id` | INTEGER | sim | FK UK → `bens.id` |  | Bem → bens.id |
| `natureza` | VARCHAR(12) | sim |  | DEPRECIACAO | Natureza. DEPRECIACAO / AMORTIZACAO / EXAUSTAO |
| `metodo` | VARCHAR(12) | sim |  | LINEAR | Metodo. LINEAR / SOMA_DIGITOS / UNIDADES |
| `data_inicio` | DATE | sim |  |  | Data início |
| `vida_util_meses` | INTEGER | sim |  |  | Vida util meses |
| `periodicidade` | VARCHAR(10) | sim |  | MENSAL | Periodicidade. MENSAL / TRIMESTRAL / ANUAL |
| `valor_residual` | NUMERIC(15, 2) | sim |  | 0 | Valor residual |
| `unidades_totais` | NUMERIC(15, 4) | não |  |  | Unidades totais. unidades / reserva estimada |
| `conta_despesa_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta despesa → plano_contas.id |
| `conta_acumulada_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta acumulada → plano_contas.id |
| `livro_contabil` | VARCHAR(12) | sim |  | SOCIETARIO | Livro contábil. SOCIETARIO / FISCAL / GERENCIAL |
| `status` | VARCHAR(10) | sim |  | ATIVO | Situação. ATIVO / ENCERRADO |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### pat_saldos_iniciais

Depreciação acumulada trazida do sistema anterior (importação de abertura).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `bem_id` | INTEGER | sim | PK FK → `bens.id` (ao excluir: CASCADE) |  | Bem → bens.id |
| `data_corte` | DATE | sim |  |  | Data corte |
| `depreciacao_acumulada` | NUMERIC(15, 2) | sim |  |  | Depreciação acumulada |

### pat_seguro_coberturas

Pat seguro coberturas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `seguro_id` | INTEGER | sim | FK → `pat_seguros.id` (ao excluir: CASCADE) · índice |  | Seguro → pat_seguros.id |
| `bem_id` | INTEGER | sim | FK → `bens.id` · índice |  | Bem → bens.id |
| `valor_segurado` | NUMERIC(15, 2) | sim |  |  | Valor segurado |
| `risco` | VARCHAR(40) | sim |  |  | Risco |
| `franquia` | NUMERIC(15, 2) | sim |  | 0 | Franquia |

### pat_seguros

Pat seguros

Únicas em conjunto: (coligada_id, apolice)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `apolice` | VARCHAR(30) | sim |  |  | Apolice |
| `seguradora` | VARCHAR(120) | sim |  |  | Seguradora |
| `seguradora_id` | INTEGER | não | FK → `parceiros.id` |  | Seguradora → parceiros.id |
| `inicio_vigencia` | DATE | sim |  |  | Início vigência |
| `fim_vigencia` | DATE | sim |  |  | Fim vigência |
| `franquia` | NUMERIC(15, 2) | sim |  | 0 | Franquia |
| `premio_total` | NUMERIC(15, 2) | sim |  |  | Premio total |
| `parcelas` | INTEGER | sim |  | 1 | Parcelas |
| `cobertura` | VARCHAR(200) | sim |  |  | Cobertura |
| `beneficiario` | VARCHAR(120) | não |  |  | Beneficiario |
| `gerar_titulos` | BOOLEAN | sim |  | False | Gerar títulos |
| `primeiro_vencimento` | DATE | não |  |  | Primeiro vencimento |
| `status` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação |
| `apolice_anterior_id` | INTEGER | não | FK → `pat_seguros.id` |  | Apolice anterior → pat_seguros.id. RASCUNHO / VIGENTE / CANCELADA / RENOVADA |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### pat_transferencia_aceites

Pat transferência aceites

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `transferencia_id` | INTEGER | sim | FK → `pat_transferencias.id` (ao excluir: CASCADE) · índice |  | Transferência → pat_transferencias.id |
| `papel` | VARCHAR(8) | sim |  |  | Papel. ORIGEM / DESTINO |
| `decisao` | VARCHAR(8) | sim |  | ACEITE | Decisao. ACEITE / RECUSA |
| `origem` | VARCHAR(120) | sim |  |  | Origem |
| `destino` | VARCHAR(120) | sim |  |  | Destino |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `data` | DATETIME | sim |  | now | Data |
| `assinatura` | VARCHAR(64) | sim |  |  | Assinatura. SHA-256 do termo + usuário + instante |

### pat_transferencia_itens

Pat transferência itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `transferencia_id` | INTEGER | sim | FK → `pat_transferencias.id` (ao excluir: CASCADE) · índice |  | Transferência → pat_transferencias.id |
| `bem_id` | INTEGER | sim | FK → `bens.id` · índice |  | Bem → bens.id |
| `filial_anterior_id` | INTEGER | não | FK → `filiais.id` |  | Filial anterior → filiais.id |
| `localizacao_anterior` | VARCHAR(80) | não |  |  | Localizacao anterior |
| `centro_custo_anterior_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro custo anterior → centros_custo.id |
| `responsavel_anterior` | VARCHAR(80) | não |  |  | Responsável anterior |

### pat_transferencias

Pat transferencias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `data_efetiva` | DATE | sim |  |  | Data efetiva |
| `filial_destino_id` | INTEGER | não | FK → `filiais.id` |  | Filial destino → filiais.id |
| `local_origem` | VARCHAR(80) | não |  |  | Local origem |
| `local_destino` | VARCHAR(80) | não |  |  | Local destino |
| `responsavel_origem` | VARCHAR(80) | não |  |  | Responsável origem |
| `responsavel_destino` | VARCHAR(80) | não |  |  | Responsável destino |
| `centro_custo_destino_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro custo destino → centros_custo.id |
| `termo_transferencia` | TEXT | não |  |  | Termo transferência |
| `motivo` | VARCHAR(255) | sim |  |  | Motivo |
| `status` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação |
| `solicitante_id` | INTEGER | não | FK → `usuarios.id` |  | Solicitante → usuarios.id. RASCUNHO / ENVIADA / EFETIVADA / RECUSADA / CANCELADA |
| `motivo_recusa` | VARCHAR(255) | não |  |  | Motivo recusa |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
