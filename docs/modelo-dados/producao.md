# Produção e MRP

36 tabelas, 481 colunas, 125 chaves estrangeiras, em 12 diagramas. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#PRODUCAO)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`prd_apontamento_consumos`](#prd-apontamento-consumos) | Prd apontamento consumos | 8 |
| [`prd_apontamentos`](#prd-apontamentos) | Apontamento de produção: | 24 |
| [`prd_centro_equipamentos`](#prd-centro-equipamentos) | Prd centro equipamentos | 3 |
| [`prd_centros_trabalho`](#prd-centros-trabalho) | Posto/centro de trabalho com capacidade: | 15 |
| [`prd_custos_adicionais`](#prd-custos-adicionais) | Custo apropriado à OP fora do consumo e do apontamento (energia, terceiros...), direto ou por rateio. | 14 |
| [`prd_custos_padrao`](#prd-custos-padrao) | Custo padrão por roll-up multinível: | 17 |
| [`prd_encerramento_pendencias`](#prd-encerramento-pendencias) | Pendência registrada no fechamento (as automáticas bloqueantes impedem o encerramento). | 6 |
| [`prd_encerramentos`](#prd-encerramentos) | Fechamento da OP: quantidades, custo real × padrão absorvido e o lançamento da variação. | 24 |
| [`prd_entradas`](#prd-entradas) | Entrada do produto acabado no estoque pelo custo padrão da OP. | 18 |
| [`prd_eventos`](#prd-eventos) | Trilha dos documentos da produção (linha do tempo). | 8 |
| [`prd_ficha_itens`](#prd-ficha-itens) | Prd ficha itens | 8 |
| [`prd_fichas`](#prd-fichas) | Ficha técnica (BOM) por produto e versão, com vigência, quantidade base e rendimento. | 15 |
| [`prd_impedimentos`](#prd-impedimentos) | Prd impedimentos | 11 |
| [`prd_inspecao_medicoes`](#prd-inspecao-medicoes) | Prd inspeção medicoes | 7 |
| [`prd_inspecoes`](#prd-inspecoes) | Inspeção em processo num ponto de controle da OP; operação com inspeção só conclui com resultado aprovado. | 17 |
| [`prd_mps`](#prd-mps) | Plano mestre de produção (MPS) semanal por produto acabado. | 13 |
| [`prd_mps_semanas`](#prd-mps-semanas) | Prd mps semanas | 9 |
| [`prd_mrp`](#prd-mrp) | Uma rodada do MRP: explosão bruta → líquida com lotes e lead time. | 16 |
| [`prd_mrp_demandas`](#prd-mrp-demandas) | Demanda independente da rodada: | 7 |
| [`prd_mrp_recomendacoes`](#prd-mrp-recomendacoes) | Prd mrp recomendacoes | 23 |
| [`prd_ordem_componentes`](#prd-ordem-componentes) | Componente previsto da OP: | 10 |
| [`prd_ordem_operacoes`](#prd-ordem-operacoes) | Prd ordem operações | 11 |
| [`prd_ordens`](#prd-ordens) | Prd ordens | 36 |
| [`prd_parada_ocorrencias`](#prd-parada-ocorrencias) | Prd parada ocorrencias | 5 |
| [`prd_paradas`](#prd-paradas) | Parada de centro de trabalho (perda de disponibilidade) com motivo, custo e tratativa. | 21 |
| [`prd_param_planejamento`](#prd-param-planejamento) | Política de planejamento do produto no MRP: | 12 |
| [`prd_parametros`](#prd-parametros) | Contas da contabilização da produção e tolerâncias, por coligada (sem conta, não contabiliza). | 12 |
| [`prd_planos_amostragem`](#prd-planos-amostragem) | Prd planos amostragem | 9 |
| [`prd_posto_sessoes`](#prd-posto-sessoes) | Prd posto sessoes | 16 |
| [`prd_requisicao_itens`](#prd-requisicao-itens) | Prd requisição itens | 9 |
| [`prd_requisicoes`](#prd-requisicoes) | Requisição (ou devolução) de materiais ao almoxarifado para uma OP. | 17 |
| [`prd_retrabalho_etapas`](#prd-retrabalho-etapas) | Prd retrabalho etapas | 10 |
| [`prd_retrabalhos`](#prd-retrabalhos) | Reprocessamento/retrabalho de lote com aprovação segregada, etapas e inspeção final. | 24 |
| [`prd_roteiro_operacoes`](#prd-roteiro-operacoes) | Prd roteiro operações | 8 |
| [`prd_roteiros`](#prd-roteiros) | Roteiro de fabricação por produto e versão: | 10 |
| [`prd_sequencias`](#prd-sequencias) | Prd sequencias | 8 |

## Diagramas de entidades e relacionamentos

O módulo está dividido em grupos: uma tabela central e as que dependem dela. Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário. As ligações com tabelas de fora do grupo vêm listadas abaixo de cada diagrama. Linha `||--o{`: ligação obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

As ligações com `usuarios` (quem criou, aprovou ou é responsável), `coligadas` (empresa) e `filiais` ficam fora dos desenhos, porque quase toda tabela tem; elas aparecem como FK na caixa e no dicionário.

### 1. prd_ordens e as tabelas que dependem dela

![prd_ordens e as tabelas que dependem dela](diagramas/producao-1.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prd_ordens {
        int id PK
        int filial_id FK
        int produto_id FK
        int ficha_id FK
        int roteiro_id FK
        int local_origem_id FK
        int local_destino_id FK
        int centro_custo_id FK
        int mrp_id FK
        int reserva_id FK
        int projeto_id FK
    }
    prd_ordem_operacoes {
        int id PK
        int ordem_id FK
        int centro_trabalho_id FK
    }
    prd_apontamentos {
        int id PK
        int filial_id FK
        int ordem_id FK
        int operacao_id FK
        int centro_trabalho_id FK
        int funcionario_id FK
    }
    prd_ordem_componentes {
        int id PK
        int ordem_id FK
        int produto_id FK
        int lote_id FK
    }
    prd_paradas {
        int id PK
        int filial_id FK
        int centro_trabalho_id FK
        int ordem_id FK
        int equipamento_id FK
    }
    prd_encerramentos {
        int id PK
        int filial_id FK
        int ordem_id FK
        int lancamento_id FK
        int aprovado_por FK
    }
    prd_inspecoes {
        int id PK
        int filial_id FK
        int ordem_id FK
        int operacao_id FK
        int registrada_por FK
    }
    prd_requisicoes {
        int id PK
        int filial_id FK
        int ordem_id FK
        int local_id FK
        int atendida_por FK
    }
    prd_ordens ||--o{ prd_ordem_operacoes : "ordem_id"
    prd_ordem_operacoes |o--o{ prd_apontamentos : "operacao_id"
    prd_ordens ||--o{ prd_apontamentos : "ordem_id"
    prd_ordens ||--o{ prd_ordem_componentes : "ordem_id"
    prd_ordens |o--o{ prd_paradas : "ordem_id"
    prd_ordens ||--o{ prd_encerramentos : "ordem_id"
    prd_ordem_operacoes ||--o{ prd_inspecoes : "operacao_id"
    prd_ordens ||--o{ prd_inspecoes : "ordem_id"
    prd_ordens ||--o{ prd_requisicoes : "ordem_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prd_apontamentos.centro_trabalho_id` → `prd_centros_trabalho` (Produção e MRP); `prd_apontamentos.funcionario_id` → `funcionarios` (RH e folha); `prd_encerramentos.lancamento_id` → `lancamentos_contabeis` (Contábil e controladoria); `prd_ordem_componentes.lote_id` → `est_lotes` (Estoque e logística); `prd_ordem_componentes.produto_id` → `produtos` (Cadastros); `prd_ordem_operacoes.centro_trabalho_id` → `prd_centros_trabalho` (Produção e MRP); `prd_ordens.centro_custo_id` → `centros_custo` (Contábil e controladoria); `prd_ordens.ficha_id` → `prd_fichas` (Produção e MRP); `prd_ordens.local_destino_id` → `locais_estoque` (Estoque e logística); `prd_ordens.local_origem_id` → `locais_estoque` (Estoque e logística); `prd_ordens.mrp_id` → `prd_mrp` (Produção e MRP); `prd_ordens.produto_id` → `produtos` (Cadastros); `prd_ordens.projeto_id` → `prj_projetos` (Projetos e obras); `prd_ordens.reserva_id` → `est_reservas` (Estoque e logística); `prd_ordens.roteiro_id` → `prd_roteiros` (Produção e MRP); `prd_paradas.centro_trabalho_id` → `prd_centros_trabalho` (Produção e MRP); `prd_paradas.equipamento_id` → `man_equipamentos` (Manutenção e facilities); `prd_requisicoes.local_id` → `locais_estoque` (Estoque e logística).

### 2. prd_ordens e as tabelas que dependem dela

![prd_ordens e as tabelas que dependem dela](diagramas/producao-2.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prd_ordens {
        int id PK
        int filial_id FK
        int produto_id FK
        int ficha_id FK
        int roteiro_id FK
        int local_origem_id FK
        int local_destino_id FK
        int centro_custo_id FK
        int mrp_id FK
        int reserva_id FK
        int projeto_id FK
    }
    prd_retrabalhos {
        int id PK
        int filial_id FK
        int ordem_origem_id FK
        int produto_id FK
        int local_id FK
        int solicitante_id FK
        int aprovador_id FK
    }
    prd_custos_adicionais {
        int id PK
        int filial_id FK
        int ordem_id FK
        int conta_credito_id FK
    }
    prd_entradas {
        int id PK
        int filial_id FK
        int ordem_id FK
        int produto_id FK
        int lote_id FK
        int local_id FK
    }
    prd_impedimentos {
        int id PK
        int filial_id FK
        int operacao_id FK
        int ordem_id FK
        int aberto_por FK
        int resolvido_por FK
    }
    prd_mrp_recomendacoes {
        int id PK
        int mrp_id FK
        int produto_id FK
        int ficha_id FK
        int ordem_id FK
        int requisicao_id FK
    }
    prd_posto_sessoes {
        int id PK
        int filial_id FK
        int ordem_id FK
        int operacao_id FK
        int centro_trabalho_id FK
        int usuario_id FK
        int parada_id FK
        int apontamento_id FK
        varchar chave_conclusao UK
    }
    prd_ordens ||--o{ prd_retrabalhos : "ordem_origem_id"
    prd_ordens ||--o{ prd_custos_adicionais : "ordem_id"
    prd_ordens ||--o{ prd_entradas : "ordem_id"
    prd_ordens ||--o{ prd_impedimentos : "ordem_id"
    prd_ordens |o--o{ prd_mrp_recomendacoes : "ordem_id"
    prd_ordens ||--o{ prd_posto_sessoes : "ordem_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prd_custos_adicionais.conta_credito_id` → `plano_contas` (Contábil e controladoria); `prd_entradas.local_id` → `locais_estoque` (Estoque e logística); `prd_entradas.lote_id` → `est_lotes` (Estoque e logística); `prd_entradas.produto_id` → `produtos` (Cadastros); `prd_impedimentos.operacao_id` → `prd_ordem_operacoes` (Produção e MRP); `prd_mrp_recomendacoes.ficha_id` → `prd_fichas` (Produção e MRP); `prd_mrp_recomendacoes.mrp_id` → `prd_mrp` (Produção e MRP); `prd_mrp_recomendacoes.produto_id` → `produtos` (Cadastros); `prd_mrp_recomendacoes.requisicao_id` → `requisicoes` (Compras e portal do solicitante); `prd_ordens.centro_custo_id` → `centros_custo` (Contábil e controladoria); `prd_ordens.ficha_id` → `prd_fichas` (Produção e MRP); `prd_ordens.local_destino_id` → `locais_estoque` (Estoque e logística); `prd_ordens.local_origem_id` → `locais_estoque` (Estoque e logística); `prd_ordens.mrp_id` → `prd_mrp` (Produção e MRP); `prd_ordens.produto_id` → `produtos` (Cadastros); `prd_ordens.projeto_id` → `prj_projetos` (Projetos e obras); `prd_ordens.reserva_id` → `est_reservas` (Estoque e logística); `prd_ordens.roteiro_id` → `prd_roteiros` (Produção e MRP); `prd_posto_sessoes.apontamento_id` → `prd_apontamentos` (Produção e MRP); `prd_posto_sessoes.centro_trabalho_id` → `prd_centros_trabalho` (Produção e MRP); `prd_posto_sessoes.operacao_id` → `prd_ordem_operacoes` (Produção e MRP); `prd_posto_sessoes.parada_id` → `prd_paradas` (Produção e MRP); `prd_retrabalhos.local_id` → `locais_estoque` (Estoque e logística); `prd_retrabalhos.produto_id` → `produtos` (Cadastros).

### 3. prd_centros_trabalho e as tabelas que dependem dela

![prd_centros_trabalho e as tabelas que dependem dela](diagramas/producao-3.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prd_centros_trabalho {
        int id PK
        int filial_id FK
        int centro_custo_id FK
    }
    prd_mps {
        int id PK
        int filial_id FK
        int produto_id FK
        int local_id FK
        int centro_gargalo_id FK
    }
    prd_centro_equipamentos {
        int id PK
        int centro_trabalho_id FK
        int equipamento_id FK
    }
    prd_retrabalho_etapas {
        int id PK
        int retrabalho_id FK
        int centro_trabalho_id FK
    }
    prd_roteiro_operacoes {
        int id PK
        int roteiro_id FK
        int centro_trabalho_id FK
    }
    prd_sequencias {
        int id PK
        int filial_id FK
        int centro_trabalho_id FK
        int aceita_por FK
    }
    prd_centros_trabalho |o--o{ prd_mps : "centro_gargalo_id"
    prd_centros_trabalho ||--o{ prd_centro_equipamentos : "centro_trabalho_id"
    prd_centros_trabalho |o--o{ prd_retrabalho_etapas : "centro_trabalho_id"
    prd_centros_trabalho ||--o{ prd_roteiro_operacoes : "centro_trabalho_id"
    prd_centros_trabalho ||--o{ prd_sequencias : "centro_trabalho_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prd_centro_equipamentos.equipamento_id` → `man_equipamentos` (Manutenção e facilities); `prd_centros_trabalho.centro_custo_id` → `centros_custo` (Contábil e controladoria); `prd_mps.local_id` → `locais_estoque` (Estoque e logística); `prd_mps.produto_id` → `produtos` (Cadastros); `prd_retrabalho_etapas.retrabalho_id` → `prd_retrabalhos` (Produção e MRP); `prd_roteiro_operacoes.roteiro_id` → `prd_roteiros` (Produção e MRP).

### 4. prd_fichas e as tabelas que dependem dela

![prd_fichas e as tabelas que dependem dela](diagramas/producao-4.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prd_fichas {
        int id PK
        int coligada_id FK
        int produto_id FK
    }
    prd_custos_padrao {
        int id PK
        int coligada_id FK
        int produto_id FK
        int ficha_id FK
        int roteiro_id FK
        int aprovado_por FK
    }
    prd_ficha_itens {
        int id PK
        int ficha_id FK
        int componente_id FK
        int substituto_id FK
    }
    prd_fichas |o--o{ prd_custos_padrao : "ficha_id"
    prd_fichas ||--o{ prd_ficha_itens : "ficha_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prd_custos_padrao.produto_id` → `produtos` (Cadastros); `prd_custos_padrao.roteiro_id` → `prd_roteiros` (Produção e MRP); `prd_ficha_itens.componente_id` → `produtos` (Cadastros); `prd_ficha_itens.substituto_id` → `produtos` (Cadastros); `prd_fichas.produto_id` → `produtos` (Cadastros).

### 5. prd_mrp e as tabelas que dependem dela

![prd_mrp e as tabelas que dependem dela](diagramas/producao-5.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prd_mrp {
        int id PK
        int filial_id FK
        int local_id FK
        int usuario_id FK
        int requisicao_id FK
    }
    prd_mrp_demandas {
        int id PK
        int mrp_id FK
        int produto_id FK
    }
    prd_mrp ||--o{ prd_mrp_demandas : "mrp_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prd_mrp.local_id` → `locais_estoque` (Estoque e logística); `prd_mrp.requisicao_id` → `requisicoes` (Compras e portal do solicitante); `prd_mrp_demandas.produto_id` → `produtos` (Cadastros).

### 6. prd_apontamentos e as tabelas que dependem dela

![prd_apontamentos e as tabelas que dependem dela](diagramas/producao-6.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prd_apontamentos {
        int id PK
        int filial_id FK
        int ordem_id FK
        int operacao_id FK
        int centro_trabalho_id FK
        int funcionario_id FK
    }
    prd_apontamento_consumos {
        int id PK
        int apontamento_id FK
        int componente_id FK
        int produto_id FK
        int lote_id FK
    }
    prd_apontamentos ||--o{ prd_apontamento_consumos : "apontamento_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prd_apontamento_consumos.componente_id` → `prd_ordem_componentes` (Produção e MRP); `prd_apontamento_consumos.lote_id` → `est_lotes` (Estoque e logística); `prd_apontamento_consumos.produto_id` → `produtos` (Cadastros); `prd_apontamentos.centro_trabalho_id` → `prd_centros_trabalho` (Produção e MRP); `prd_apontamentos.funcionario_id` → `funcionarios` (RH e folha); `prd_apontamentos.operacao_id` → `prd_ordem_operacoes` (Produção e MRP); `prd_apontamentos.ordem_id` → `prd_ordens` (Produção e MRP).

### 7. prd_ordem_componentes e as tabelas que dependem dela

![prd_ordem_componentes e as tabelas que dependem dela](diagramas/producao-7.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prd_ordem_componentes {
        int id PK
        int ordem_id FK
        int produto_id FK
        int lote_id FK
    }
    prd_requisicao_itens {
        int id PK
        int requisicao_id FK
        int componente_id FK
        int produto_id FK
        int lote_id FK
    }
    prd_ordem_componentes ||--o{ prd_requisicao_itens : "componente_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prd_ordem_componentes.lote_id` → `est_lotes` (Estoque e logística); `prd_ordem_componentes.ordem_id` → `prd_ordens` (Produção e MRP); `prd_ordem_componentes.produto_id` → `produtos` (Cadastros); `prd_requisicao_itens.lote_id` → `est_lotes` (Estoque e logística); `prd_requisicao_itens.produto_id` → `produtos` (Cadastros); `prd_requisicao_itens.requisicao_id` → `prd_requisicoes` (Produção e MRP).

### 8. prd_paradas e as tabelas que dependem dela

![prd_paradas e as tabelas que dependem dela](diagramas/producao-8.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prd_paradas {
        int id PK
        int filial_id FK
        int centro_trabalho_id FK
        int ordem_id FK
        int equipamento_id FK
    }
    prd_parada_ocorrencias {
        int id PK
        int parada_id FK
    }
    prd_paradas ||--o{ prd_parada_ocorrencias : "parada_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prd_paradas.centro_trabalho_id` → `prd_centros_trabalho` (Produção e MRP); `prd_paradas.equipamento_id` → `man_equipamentos` (Manutenção e facilities); `prd_paradas.ordem_id` → `prd_ordens` (Produção e MRP).

### 9. prd_encerramentos e as tabelas que dependem dela

![prd_encerramentos e as tabelas que dependem dela](diagramas/producao-9.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prd_encerramentos {
        int id PK
        int filial_id FK
        int ordem_id FK
        int lancamento_id FK
        int aprovado_por FK
    }
    prd_encerramento_pendencias {
        int id PK
        int encerramento_id FK
    }
    prd_encerramentos ||--o{ prd_encerramento_pendencias : "encerramento_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prd_encerramentos.lancamento_id` → `lancamentos_contabeis` (Contábil e controladoria); `prd_encerramentos.ordem_id` → `prd_ordens` (Produção e MRP).

### 10. prd_inspecoes e as tabelas que dependem dela

![prd_inspecoes e as tabelas que dependem dela](diagramas/producao-10.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prd_inspecoes {
        int id PK
        int filial_id FK
        int ordem_id FK
        int operacao_id FK
        int registrada_por FK
    }
    prd_inspecao_medicoes {
        int id PK
        int inspecao_id FK
    }
    prd_inspecoes ||--o{ prd_inspecao_medicoes : "inspecao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prd_inspecoes.operacao_id` → `prd_ordem_operacoes` (Produção e MRP); `prd_inspecoes.ordem_id` → `prd_ordens` (Produção e MRP).

### 11. prd_mps e as tabelas que dependem dela

![prd_mps e as tabelas que dependem dela](diagramas/producao-11.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prd_mps {
        int id PK
        int filial_id FK
        int produto_id FK
        int local_id FK
        int centro_gargalo_id FK
    }
    prd_mps_semanas {
        int id PK
        int mps_id FK
    }
    prd_mps ||--o{ prd_mps_semanas : "mps_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prd_mps.centro_gargalo_id` → `prd_centros_trabalho` (Produção e MRP); `prd_mps.local_id` → `locais_estoque` (Estoque e logística); `prd_mps.produto_id` → `produtos` (Cadastros).

### 12. Tabelas sem ligação direta entre si: prd_eventos, prd_param_planejamento, prd_parametros…

![Tabelas sem ligação direta entre si: prd_eventos, prd_param_planejamento, prd_parametros…](diagramas/producao-12.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prd_eventos {
        int id PK
        int filial_id FK
        int usuario_id FK
    }
    prd_param_planejamento {
        int id PK
        int coligada_id FK
        int produto_id FK
    }
    prd_parametros {
        int id PK
        int coligada_id FK,UK
        int conta_materiais_id FK
        int conta_processo_id FK
        int conta_acabados_id FK
        int conta_mao_obra_id FK
        int conta_indiretos_id FK
        int conta_variacao_id FK
    }
    prd_planos_amostragem {
        int id PK
        int coligada_id FK
        int produto_id FK
    }
    prd_roteiros {
        int id PK
        int coligada_id FK
        int produto_id FK
    }
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prd_param_planejamento.produto_id` → `produtos` (Cadastros); `prd_parametros.conta_acabados_id` → `plano_contas` (Contábil e controladoria); `prd_parametros.conta_indiretos_id` → `plano_contas` (Contábil e controladoria); `prd_parametros.conta_mao_obra_id` → `plano_contas` (Contábil e controladoria); `prd_parametros.conta_materiais_id` → `plano_contas` (Contábil e controladoria); `prd_parametros.conta_processo_id` → `plano_contas` (Contábil e controladoria); `prd_parametros.conta_variacao_id` → `plano_contas` (Contábil e controladoria); `prd_planos_amostragem.produto_id` → `produtos` (Cadastros); `prd_roteiros.produto_id` → `produtos` (Cadastros).

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `prd_apontamento_consumos` | `lote_id` | `est_lotes` | Estoque e logística |
| `prd_apontamento_consumos` | `produto_id` | `produtos` | Cadastros |
| `prd_apontamentos` | `funcionario_id` | `funcionarios` | RH e folha |
| `prd_centro_equipamentos` | `equipamento_id` | `man_equipamentos` | Manutenção e facilities |
| `prd_centros_trabalho` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `prd_custos_adicionais` | `conta_credito_id` | `plano_contas` | Contábil e controladoria |
| `prd_custos_padrao` | `produto_id` | `produtos` | Cadastros |
| `prd_encerramentos` | `lancamento_id` | `lancamentos_contabeis` | Contábil e controladoria |
| `prd_entradas` | `local_id` | `locais_estoque` | Estoque e logística |
| `prd_entradas` | `lote_id` | `est_lotes` | Estoque e logística |
| `prd_entradas` | `produto_id` | `produtos` | Cadastros |
| `prd_ficha_itens` | `componente_id` | `produtos` | Cadastros |
| `prd_ficha_itens` | `substituto_id` | `produtos` | Cadastros |
| `prd_fichas` | `produto_id` | `produtos` | Cadastros |
| `prd_mps` | `local_id` | `locais_estoque` | Estoque e logística |
| `prd_mps` | `produto_id` | `produtos` | Cadastros |
| `prd_mrp` | `local_id` | `locais_estoque` | Estoque e logística |
| `prd_mrp` | `requisicao_id` | `requisicoes` | Compras e portal do solicitante |
| `prd_mrp_demandas` | `produto_id` | `produtos` | Cadastros |
| `prd_mrp_recomendacoes` | `produto_id` | `produtos` | Cadastros |
| `prd_mrp_recomendacoes` | `requisicao_id` | `requisicoes` | Compras e portal do solicitante |
| `prd_ordem_componentes` | `lote_id` | `est_lotes` | Estoque e logística |
| `prd_ordem_componentes` | `produto_id` | `produtos` | Cadastros |
| `prd_ordens` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `prd_ordens` | `local_destino_id` | `locais_estoque` | Estoque e logística |
| `prd_ordens` | `local_origem_id` | `locais_estoque` | Estoque e logística |
| `prd_ordens` | `produto_id` | `produtos` | Cadastros |
| `prd_ordens` | `projeto_id` | `prj_projetos` | Projetos e obras |
| `prd_ordens` | `reserva_id` | `est_reservas` | Estoque e logística |
| `prd_paradas` | `equipamento_id` | `man_equipamentos` | Manutenção e facilities |
| `prd_param_planejamento` | `produto_id` | `produtos` | Cadastros |
| `prd_parametros` | `conta_acabados_id` | `plano_contas` | Contábil e controladoria |
| `prd_parametros` | `conta_indiretos_id` | `plano_contas` | Contábil e controladoria |
| `prd_parametros` | `conta_mao_obra_id` | `plano_contas` | Contábil e controladoria |
| `prd_parametros` | `conta_materiais_id` | `plano_contas` | Contábil e controladoria |
| `prd_parametros` | `conta_processo_id` | `plano_contas` | Contábil e controladoria |
| `prd_parametros` | `conta_variacao_id` | `plano_contas` | Contábil e controladoria |
| `prd_planos_amostragem` | `produto_id` | `produtos` | Cadastros |
| `prd_requisicao_itens` | `lote_id` | `est_lotes` | Estoque e logística |
| `prd_requisicao_itens` | `produto_id` | `produtos` | Cadastros |
| `prd_requisicoes` | `local_id` | `locais_estoque` | Estoque e logística |
| `prd_retrabalhos` | `local_id` | `locais_estoque` | Estoque e logística |
| `prd_retrabalhos` | `produto_id` | `produtos` | Cadastros |
| `prd_roteiros` | `produto_id` | `produtos` | Cadastros |

## Dicionário das tabelas

### prd_apontamento_consumos

Prd apontamento consumos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `apontamento_id` | INTEGER | sim | FK → `prd_apontamentos.id` (ao excluir: CASCADE) · índice |  | Apontamento → prd_apontamentos.id |
| `componente_id` | INTEGER | sim | FK → `prd_ordem_componentes.id` |  | Componente → prd_ordem_componentes.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` |  | Lote → est_lotes.id |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `custo_unitario` | NUMERIC(15, 4) | sim |  | 0 | Custo unitário |
| `valor` | NUMERIC(15, 2) | sim |  | 0 | Valor |

### prd_apontamentos

Apontamento de produção:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `ordem_id` | INTEGER | sim | FK → `prd_ordens.id` · índice |  | Ordem → prd_ordens.id |
| `operacao_id` | INTEGER | não | FK → `prd_ordem_operacoes.id` |  | Operação → prd_ordem_operacoes.id |
| `centro_trabalho_id` | INTEGER | sim | FK → `prd_centros_trabalho.id` · índice |  | Centro trabalho → prd_centros_trabalho.id |
| `operador` | VARCHAR(80) | sim |  |  | Operador |
| `funcionario_id` | INTEGER | não | FK → `funcionarios.id` |  | Funcionário → funcionarios.id. V10 D2 |
| `data_inicio` | DATETIME | sim |  |  | Data início |
| `data_fim` | DATETIME | sim |  |  | Data fim |
| `horas` | NUMERIC(15, 4) | sim |  | 0 | Horas. duração líquida (mão de obra) |
| `horas_maquina` | NUMERIC(15, 4) | sim |  | 0 | Horas maquina |
| `quantidade_boa` | NUMERIC(15, 4) | sim |  | 0 | Quantidade boa |
| `quantidade_refugo` | NUMERIC(15, 4) | sim |  | 0 | Quantidade refugo |
| `parada_minutos` | INTEGER | sim |  | 0 | Parada minutos |
| `justificativa_perda` | VARCHAR(255) | não |  |  | Justificativa perda |
| `custo_mao_obra` | NUMERIC(15, 2) | sim |  | 0 | Custo mao obra |
| `custo_indireto` | NUMERIC(15, 2) | sim |  | 0 | Custo indireto |
| `finaliza_operacao` | BOOLEAN | sim |  | False | Finaliza operação |
| `status` | VARCHAR(10) | sim | · índice | ATIVO | Situação. ATIVO / ESTORNADO |
| `motivo_estorno` | VARCHAR(255) | não |  |  | Motivo estorno |
| `observacao` | VARCHAR(500) | não |  |  | Observação |
| `numero_serie` | VARCHAR(60) | não | · índice |  | Número serie |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_centro_equipamentos

Prd centro equipamentos

Únicas em conjunto: (centro_trabalho_id, equipamento_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `centro_trabalho_id` | INTEGER | sim | FK → `prd_centros_trabalho.id` · índice |  | Centro trabalho → prd_centros_trabalho.id |
| `equipamento_id` | INTEGER | sim | FK → `man_equipamentos.id` · índice |  | Equipamento → man_equipamentos.id |

### prd_centros_trabalho

Posto/centro de trabalho com capacidade:

Únicas em conjunto: (filial_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `planta` | VARCHAR(40) | não |  |  | Planta |
| `horas_dia` | NUMERIC(7, 2) | sim |  | 8 | Horas dia |
| `recursos` | INTEGER | sim |  | 1 | Recursos. máquinas/postos em paralelo |
| `eficiencia` | NUMERIC(7, 2) | sim |  | 100 | Eficiencia. % |
| `dias_semana` | VARCHAR(7) | sim |  | 12345 | Dias semana. 1=segunda ... 7=domingo |
| `custo_hora` | NUMERIC(15, 4) | sim |  | 0 | Custo hora. mão de obra |
| `custo_indireto_hora` | NUMERIC(15, 4) | sim |  | 0 | Custo indireto hora. CIF por hora |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_custos_adicionais

Custo apropriado à OP fora do consumo e do apontamento (energia, terceiros...), direto ou por rateio.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `ordem_id` | INTEGER | sim | FK → `prd_ordens.id` · índice |  | Ordem → prd_ordens.id |
| `natureza` | VARCHAR(20) | sim |  |  | Natureza. ENERGIA / TERCEIROS / DEPRECIACAO / MANUTENCAO / OUTROS |
| `base_rateio` | VARCHAR(10) | sim |  | DIRETO | Base rateio. DIRETO / HORAS / QUANTIDADE |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `data` | DATE | sim |  |  | Data |
| `conta_credito_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta crédito → plano_contas.id |
| `historico` | VARCHAR(255) | não |  |  | Histórico |
| `lote_rateio` | VARCHAR(20) | não |  |  | Lote rateio. identifica as linhas de um mesmo rateio |
| `status` | VARCHAR(10) | sim | · índice | ATIVO | Situação. ATIVO / ESTORNADO |
| `motivo_estorno` | VARCHAR(255) | não |  |  | Motivo estorno |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_custos_padrao

Custo padrão por roll-up multinível:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `ficha_id` | INTEGER | não | FK → `prd_fichas.id` |  | Ficha → prd_fichas.id |
| `roteiro_id` | INTEGER | não | FK → `prd_roteiros.id` |  | Roteiro → prd_roteiros.id |
| `data_calculo` | DATE | sim |  |  | Data calculo |
| `custo_material` | NUMERIC(15, 4) | sim |  | 0 | Custo material. por unidade |
| `custo_mao_obra` | NUMERIC(15, 4) | sim |  | 0 | Custo mao obra |
| `custo_indireto` | NUMERIC(15, 4) | sim |  | 0 | Custo indireto |
| `custo_unitario` | NUMERIC(15, 4) | sim |  | 0 | Custo unitário |
| `horas_unitarias` | NUMERIC(15, 6) | sim |  | 0 | Horas unitarias |
| `detalhes` | TEXT | não |  |  | Detalhes. JSON com a composição |
| `status` | VARCHAR(12) | sim | · índice | RASCUNHO | Situação |
| `aprovado_por` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id. RASCUNHO / VIGENTE / SUBSTITUIDO |
| `observacao` | VARCHAR(500) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_encerramento_pendencias

Pendência registrada no fechamento (as automáticas bloqueantes impedem o encerramento).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `encerramento_id` | INTEGER | sim | FK → `prd_encerramentos.id` (ao excluir: CASCADE) · índice |  | Encerramento → prd_encerramentos.id |
| `tipo` | VARCHAR(20) | sim |  |  | Tipo. SALDO_ABERTO / RESERVA / APONTADO_SEM_ENTRADA / DOCUMENTO / OUTRA |
| `descricao` | VARCHAR(500) | sim |  |  | Descrição |
| `responsavel` | VARCHAR(80) | sim |  |  | Responsável |
| `automatica` | BOOLEAN | sim |  | False | Automatica |

### prd_encerramentos

Fechamento da OP: quantidades, custo real × padrão absorvido e o lançamento da variação.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `ordem_id` | INTEGER | sim | FK → `prd_ordens.id` · índice |  | Ordem → prd_ordens.id |
| `data_fechamento` | DATE | sim |  |  | Data fechamento |
| `aprovacao_producao` | VARCHAR(80) | sim |  |  | Aprovação produção. responsável da produção que aprova o fechamento |
| `quantidade_planejada` | NUMERIC(15, 4) | sim |  |  | Quantidade planejada |
| `quantidade_produzida` | NUMERIC(15, 4) | sim |  |  | Quantidade produzida |
| `quantidade_refugo` | NUMERIC(15, 4) | sim |  | 0 | Quantidade refugo |
| `saldo_aberto` | NUMERIC(15, 4) | sim |  | 0 | Saldo aberto |
| `diferencas` | VARCHAR(255) | não |  |  | Diferencas |
| `lotes_gerados` | VARCHAR(255) | não |  |  | Lotes gerados |
| `custo_material` | NUMERIC(15, 2) | sim |  | 0 | Custo material |
| `custo_mao_obra` | NUMERIC(15, 2) | sim |  | 0 | Custo mao obra |
| `custo_indireto` | NUMERIC(15, 2) | sim |  | 0 | Custo indireto |
| `custo_final` | NUMERIC(15, 2) | sim |  | 0 | Custo final. real |
| `custo_padrao_absorvido` | NUMERIC(15, 2) | sim |  | 0 | Custo padrao absorvido. entrada no estoque |
| `variacao` | NUMERIC(15, 2) | sim |  | 0 | Variacao. real − padrão (+ desfavorável) |
| `lancamento_id` | INTEGER | não | FK → `lancamentos_contabeis.id` |  | Lancamento → lancamentos_contabeis.id |
| `aprovado_por` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id |
| `status` | VARCHAR(10) | sim | · índice | ENCERRADO | Situação. ENCERRADO / ESTORNADO |
| `observacao` | VARCHAR(500) | não |  |  | Observação |
| `motivo_reabertura` | VARCHAR(255) | não |  |  | Motivo reabertura |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_entradas

Entrada do produto acabado no estoque pelo custo padrão da OP.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `ordem_id` | INTEGER | sim | FK → `prd_ordens.id` · índice |  | Ordem → prd_ordens.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `lote` | VARCHAR(40) | não |  |  | Lote |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` |  | Lote → est_lotes.id. lote criado no estoque |
| `data_producao` | DATE | sim |  |  | Data produção |
| `data_validade` | DATE | não |  |  | Data validade |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `custo_unitario` | NUMERIC(15, 4) | sim |  |  | Custo unitário |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `status` | VARCHAR(10) | sim | · índice | ATIVA | Situação. ATIVA / ESTORNADA |
| `motivo_estorno` | VARCHAR(255) | não |  |  | Motivo estorno |
| `observacao` | VARCHAR(500) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_eventos

Trilha dos documentos da produção (linha do tempo).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | não | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `documento_tipo` | VARCHAR(20) | sim | · índice |  | Documento tipo |
| `documento_id` | INTEGER | sim | · índice |  | Documento |
| `acao` | VARCHAR(40) | sim |  |  | Acao |
| `descricao` | VARCHAR(500) | sim |  |  | Descrição |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `data_hora` | DATETIME | sim | · índice | now | Data hora |

### prd_ficha_itens

Prd ficha itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ficha_id` | INTEGER | sim | FK → `prd_fichas.id` (ao excluir: CASCADE) · índice |  | Ficha → prd_fichas.id |
| `sequencia` | INTEGER | sim |  |  | Sequencia |
| `componente_id` | INTEGER | sim | FK → `produtos.id` |  | Componente → produtos.id |
| `quantidade` | NUMERIC(15, 6) | sim |  |  | Quantidade. por quantidade base do pai (coeficiente) |
| `unidade` | VARCHAR(6) | sim |  | UN | Unidade |
| `perda_percentual` | NUMERIC(7, 2) | sim |  | 0 | Perda percentual. sucata/perda esperada |
| `substituto_id` | INTEGER | não | FK → `produtos.id` |  | Substituto → produtos.id |

### prd_fichas

Ficha técnica (BOM) por produto e versão, com vigência, quantidade base e rendimento.

Únicas em conjunto: (coligada_id, produto_id, versao)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `validade_inicio` | DATE | sim |  |  | Validade início |
| `validade_fim` | DATE | não |  |  | Validade fim |
| `quantidade_base` | NUMERIC(15, 4) | sim |  | 1 | Quantidade base |
| `unidade` | VARCHAR(6) | sim |  | UN | Unidade |
| `rendimento_esperado` | NUMERIC(7, 2) | sim |  | 100 | Rendimento esperado. % |
| `metodo_producao` | VARCHAR(10) | sim |  | DISCRETA | Metodo produção. DISCRETA / LOTE / CONTINUA |
| `planta` | VARCHAR(40) | não |  |  | Planta |
| `status` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação. RASCUNHO / ATIVA / OBSOLETA |
| `observacao` | TEXT | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_impedimentos

Prd impedimentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `operacao_id` | INTEGER | sim | FK → `prd_ordem_operacoes.id` · índice |  | Operação → prd_ordem_operacoes.id |
| `ordem_id` | INTEGER | sim | FK → `prd_ordens.id` · índice |  | Ordem → prd_ordens.id |
| `tipo` | VARCHAR(16) | sim |  |  | Tipo. MATERIAL / FERRAMENTA / PROJETO / EQUIPAMENTO / OUTRO |
| `descricao` | VARCHAR(255) | sim |  |  | Descrição |
| `aberto_por` | INTEGER | não | FK → `usuarios.id` |  | Aberto por → usuarios.id |
| `resolvido_em` | DATETIME | não |  |  | Resolvido em |
| `resolvido_por` | INTEGER | não | FK → `usuarios.id` |  | Resolvido por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_inspecao_medicoes

Prd inspeção medicoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `inspecao_id` | INTEGER | sim | FK → `prd_inspecoes.id` (ao excluir: CASCADE) · índice |  | Inspeção → prd_inspecoes.id |
| `caracteristica` | VARCHAR(80) | sim |  |  | Caracteristica |
| `valor` | NUMERIC(15, 6) | não |  |  | Valor |
| `limite_inferior` | NUMERIC(15, 6) | não |  |  | Limite inferior |
| `limite_superior` | NUMERIC(15, 6) | não |  |  | Limite superior |
| `conforme` | BOOLEAN | não |  |  | Conforme |

### prd_inspecoes

Inspeção em processo num ponto de controle da OP; operação com inspeção só conclui com resultado aprovado.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `ordem_id` | INTEGER | sim | FK → `prd_ordens.id` · índice |  | Ordem → prd_ordens.id |
| `operacao_id` | INTEGER | sim | FK → `prd_ordem_operacoes.id` |  | Operação → prd_ordem_operacoes.id |
| `ponto_controle` | VARCHAR(80) | sim |  |  | Ponto controle |
| `amostra` | INTEGER | sim |  | 1 | Amostra |
| `parametro_medido` | VARCHAR(80) | não |  |  | Parâmetro medido |
| `limite_especificacao` | VARCHAR(80) | não |  |  | Limite especificacao |
| `inspetor` | VARCHAR(80) | não |  |  | Inspetor |
| `evidencia` | VARCHAR(255) | não |  |  | Evidencia |
| `resultado` | VARCHAR(12) | sim | · índice | PENDENTE | Resultado |
| `registrada_em` | DATETIME | não |  |  | Registrada em. PENDENTE / APROVADO / REPROVADO / CANCELADO |
| `registrada_por` | INTEGER | não | FK → `usuarios.id` |  | Registrada por → usuarios.id |
| `observacao` | VARCHAR(500) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_mps

Plano mestre de produção (MPS) semanal por produto acabado.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id). estoque do acabado |
| `familia` | VARCHAR(40) | não |  |  | Familia |
| `planta` | VARCHAR(40) | não |  |  | Planta |
| `estoque_inicial` | NUMERIC(15, 4) | sim |  | 0 | Estoque inicial |
| `status` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação |
| `centro_gargalo_id` | INTEGER | não | FK → `prd_centros_trabalho.id` |  | Centro gargalo → prd_centros_trabalho.id. RASCUNHO / FIRME / ENCERRADO / CANCELADO |
| `observacao` | TEXT | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_mps_semanas

Prd mps semanas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `mps_id` | INTEGER | sim | FK → `prd_mps.id` (ao excluir: CASCADE) · índice |  | Mps → prd_mps.id |
| `semana` | DATE | sim |  |  | Semana. segunda-feira |
| `demanda_prevista` | NUMERIC(15, 4) | sim |  | 0 | Demanda prevista |
| `demanda_confirmada` | NUMERIC(15, 4) | sim |  | 0 | Demanda confirmada. pedidos de venda abertos |
| `quantidade_fabricar` | NUMERIC(15, 4) | sim |  | 0 | Quantidade fabricar |
| `estoque_projetado` | NUMERIC(15, 4) | sim |  | 0 | Estoque projetado |
| `carga_horas` | NUMERIC(15, 4) | sim |  | 0 | Carga horas |
| `capacidade_disponivel` | NUMERIC(15, 4) | sim |  | 0 | Capacidade disponivel |

### prd_mrp

Uma rodada do MRP: explosão bruta → líquida com lotes e lead time.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id). estoque considerado |
| `data_base` | DATE | sim |  |  | Data base |
| `horizonte_dias` | INTEGER | sim |  | 30 | Horizonte dias |
| `considerar_pedidos` | BOOLEAN | sim |  | True | Considerar pedidos |
| `considerar_mps` | BOOLEAN | sim |  | True | Considerar mps |
| `considerar_ordens` | BOOLEAN | sim |  | True | Considerar ordens |
| `considerar_compras` | BOOLEAN | sim |  | True | Considerar compras |
| `status` | VARCHAR(10) | sim | · índice | CALCULADO | Situação |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id). CALCULADO / CONVERTIDO / CANCELADO |
| `requisicao_id` | INTEGER | não | FK → `requisicoes.id` |  | Requisição → requisicoes.id |
| `observacao` | TEXT | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_mrp_demandas

Demanda independente da rodada:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `mrp_id` | INTEGER | sim | FK → `prd_mrp.id` (ao excluir: CASCADE) · índice |  | Mrp → prd_mrp.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `origem` | VARCHAR(10) | sim |  |  | Origem. PEDIDO / PREVISAO |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `data` | DATE | sim |  |  | Data |
| `referencia` | VARCHAR(60) | não |  |  | Referência |

### prd_mrp_recomendacoes

Prd mrp recomendacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `mrp_id` | INTEGER | sim | FK → `prd_mrp.id` (ao excluir: CASCADE) · índice |  | Mrp → prd_mrp.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `nivel` | INTEGER | sim |  | 0 | Nivel. código de nível mais baixo |
| `origem` | VARCHAR(8) | sim |  |  | Origem. FABRICAR / COMPRAR |
| `fonte` | VARCHAR(10) | sim |  | MRP | Fonte. MRP / MPS |
| `politica_lote` | VARCHAR(6) | sim |  | L4L | Politica lote |
| `necessidade_bruta` | NUMERIC(15, 4) | sim |  | 0 | Necessidade bruta |
| `estoque_disponivel` | NUMERIC(15, 4) | sim |  | 0 | Estoque disponivel |
| `recebimento_planejado` | NUMERIC(15, 4) | sim |  | 0 | Recebimento planejado |
| `estoque_seguranca` | NUMERIC(15, 4) | sim |  | 0 | Estoque seguranca |
| `necessidade_liquida` | NUMERIC(15, 4) | sim |  | 0 | Necessidade liquida |
| `quantidade_sugerida` | NUMERIC(15, 4) | sim |  | 0 | Quantidade sugerida |
| `data_necessaria` | DATE | sim |  |  | Data necessaria |
| `data_liberacao` | DATE | sim |  |  | Data liberacao |
| `lead_time_dias` | INTEGER | sim |  | 0 | Lead time dias |
| `atrasada` | BOOLEAN | sim |  | False | Atrasada. liberação antes da data base |
| `ficha_id` | INTEGER | não | FK → `prd_fichas.id` |  | Ficha → prd_fichas.id |
| `ficha_versao` | INTEGER | não |  |  | Ficha versão |
| `aviso_capacidade` | VARCHAR(250) | não |  |  | Aviso capacidade |
| `status` | VARCHAR(10) | sim |  | SUGERIDA | Situação |
| `ordem_id` | INTEGER | não | FK → `prd_ordens.id` |  | Ordem → prd_ordens.id. SUGERIDA / SEM_ACAO / CONVERTIDA / DESCARTADA |
| `requisicao_id` | INTEGER | não | FK → `requisicoes.id` |  | Requisição → requisicoes.id |

### prd_ordem_componentes

Componente previsto da OP:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ordem_id` | INTEGER | sim | FK → `prd_ordens.id` (ao excluir: CASCADE) · índice |  | Ordem → prd_ordens.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `quantidade_prevista` | NUMERIC(15, 4) | sim |  |  | Quantidade prevista |
| `quantidade_reservada` | NUMERIC(15, 4) | sim |  | 0 | Quantidade reservada |
| `quantidade_consumida` | NUMERIC(15, 4) | sim |  | 0 | Quantidade consumida |
| `custo_padrao_unitario` | NUMERIC(15, 4) | sim |  | 0 | Custo padrao unitário |
| `custo_real` | NUMERIC(15, 2) | sim |  | 0 | Custo real. valor baixado do estoque (líquido) |
| `perda_percentual` | NUMERIC(7, 2) | sim |  | 0 | Perda percentual |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` |  | Lote → est_lotes.id. lote preferido na reserva |

### prd_ordem_operacoes

Prd ordem operações

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ordem_id` | INTEGER | sim | FK → `prd_ordens.id` (ao excluir: CASCADE) · índice |  | Ordem → prd_ordens.id |
| `sequencia` | INTEGER | sim |  |  | Sequencia |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `centro_trabalho_id` | INTEGER | sim | FK → `prd_centros_trabalho.id` |  | Centro trabalho → prd_centros_trabalho.id |
| `horas_previstas` | NUMERIC(15, 4) | sim |  | 0 | Horas previstas |
| `horas_realizadas` | NUMERIC(15, 4) | sim |  | 0 | Horas realizadas |
| `quantidade_boa` | NUMERIC(15, 4) | sim |  | 0 | Quantidade boa |
| `quantidade_refugo` | NUMERIC(15, 4) | sim |  | 0 | Quantidade refugo |
| `inspecao` | BOOLEAN | sim |  | False | Inspeção |
| `status` | VARCHAR(12) | sim |  | PENDENTE | Situação. PENDENTE / EM_ANDAMENTO / CONCLUIDA |

### prd_ordens

Prd ordens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `unidade` | VARCHAR(6) | sim |  | UN | Unidade |
| `ficha_id` | INTEGER | não | FK → `prd_fichas.id` |  | Ficha → prd_fichas.id |
| `roteiro_id` | INTEGER | não | FK → `prd_roteiros.id` |  | Roteiro → prd_roteiros.id |
| `planta` | VARCHAR(40) | não |  |  | Planta |
| `data_inicio_prevista` | DATE | sim |  |  | Data início prevista |
| `data_fim_prevista` | DATE | sim |  |  | Data fim prevista |
| `local_origem_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local origem → locais_estoque.id. almoxarifado de insumos |
| `local_destino_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local destino → locais_estoque.id. depósito do acabado |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `prioridade` | VARCHAR(8) | sim |  | NORMAL | Prioridade. BAIXA / NORMAL / ALTA / URGENTE |
| `tipo` | VARCHAR(10) | sim |  | NORMAL | Tipo. NORMAL / RETRABALHO |
| `origem` | VARCHAR(10) | sim |  | MANUAL | Origem. MANUAL / MRP |
| `mrp_id` | INTEGER | não | FK → `prd_mrp.id` |  | Mrp → prd_mrp.id |
| `reserva_id` | INTEGER | não | FK → `est_reservas.id` |  | Reserva → est_reservas.id. reserva dos componentes |
| `status` | VARCHAR(12) | sim | · índice | PLANEJADA | Situação |
| `status_antes_suspensao` | VARCHAR(12) | não |  |  | Status antes suspensao |
| `projeto_id` | INTEGER | não | FK → `prj_projetos.id` · índice |  | Projeto → prj_projetos.id |
| `quantidade_apontada` | NUMERIC(15, 4) | sim |  | 0 | Quantidade apontada. boa na última operação |
| `quantidade_produzida` | NUMERIC(15, 4) | sim |  | 0 | Quantidade produzida. entrada no estoque |
| `quantidade_refugo` | NUMERIC(15, 4) | sim |  | 0 | Quantidade refugo |
| `custo_padrao_material` | NUMERIC(15, 2) | sim |  | 0 | Custo padrao material. custo padrão (roll-up na firmação) |
| `custo_padrao_mao_obra` | NUMERIC(15, 2) | sim |  | 0 | Custo padrao mao obra |
| `custo_padrao_indireto` | NUMERIC(15, 2) | sim |  | 0 | Custo padrao indireto |
| `custo_padrao_unitario` | NUMERIC(15, 4) | sim |  | 0 | Custo padrao unitário |
| `liberada_em` | DATETIME | não |  |  | Liberada em |
| `iniciada_em` | DATETIME | não |  |  | Iniciada em |
| `concluida_em` | DATETIME | não |  |  | Concluida em |
| `motivo_cancelamento` | VARCHAR(255) | não |  |  | Motivo cancelamento |
| `observacao` | TEXT | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_parada_ocorrencias

Prd parada ocorrencias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `parada_id` | INTEGER | sim | FK → `prd_paradas.id` (ao excluir: CASCADE) · índice |  | Parada → prd_paradas.id |
| `motivo` | VARCHAR(120) | sim |  |  | Motivo |
| `duracao_minutos` | INTEGER | sim |  | 0 | Duracao minutos |
| `custo` | NUMERIC(15, 2) | sim |  | 0 | Custo |

### prd_paradas

Parada de centro de trabalho (perda de disponibilidade) com motivo, custo e tratativa.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `centro_trabalho_id` | INTEGER | sim | FK → `prd_centros_trabalho.id` · índice |  | Centro trabalho → prd_centros_trabalho.id |
| `ordem_id` | INTEGER | não | FK → `prd_ordens.id` |  | Ordem → prd_ordens.id |
| `equipamento` | VARCHAR(80) | não |  |  | Equipamento |
| `equipamento_id` | INTEGER | não | FK → `man_equipamentos.id` · índice |  | Equipamento → man_equipamentos.id |
| `solicitacao_manutencao_id` | INTEGER | não | · índice |  | Solicitação manutenção |
| `inicio` | DATETIME | sim |  |  | Início |
| `fim` | DATETIME | não |  |  | Fim |
| `duracao_minutos` | INTEGER | sim |  | 0 | Duracao minutos |
| `planejada` | BOOLEAN | sim |  | False | Planejada. setup programado / manutenção preventiva |
| `categoria_perda` | VARCHAR(15) | sim |  | DISPONIBILIDADE | Categoria perda |
| `motivo_parada` | VARCHAR(20) | sim |  |  | Motivo parada. DISPONIBILIDADE / PERFORMANCE / QUALIDADE |
| `responsavel_tratamento` | VARCHAR(80) | não |  |  | Responsável tratamento |
| `tratativa` | TEXT | não |  |  | Tratativa |
| `custo` | NUMERIC(15, 2) | sim |  | 0 | Custo |
| `status` | VARCHAR(10) | sim | · índice | ABERTA | Situação |
| `motivo_cancelamento` | VARCHAR(255) | não |  |  | Motivo cancelamento. ABERTA / ENCERRADA / TRATADA / CANCELADA |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_param_planejamento

Política de planejamento do produto no MRP:

Únicas em conjunto: (coligada_id, produto_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `origem` | VARCHAR(8) | sim |  | AUTO | Origem. AUTO / FABRICAR / COMPRAR |
| `politica_lote` | VARCHAR(6) | sim |  | L4L | Politica lote. L4L / FIXO / MINIMO |
| `lote` | NUMERIC(15, 4) | sim |  | 0 | Lote. lote fixo ou mínimo |
| `lote_multiplo` | NUMERIC(15, 4) | sim |  | 0 | Lote multiplo |
| `lead_time_dias` | INTEGER | sim |  | 0 | Lead time dias. prazo de fabricação ou do fornecedor |
| `estoque_seguranca` | NUMERIC(15, 4) | sim |  | 0 | Estoque seguranca |
| `familia` | VARCHAR(40) | não |  |  | Familia |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_parametros

Contas da contabilização da produção e tolerâncias, por coligada (sem conta, não contabiliza).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK UK → `coligadas.id` |  | Empresa (coligadas.id) |
| `conta_materiais_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta materiais → plano_contas.id. estoque de insumos |
| `conta_processo_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta processo → plano_contas.id. produção em elaboração |
| `conta_acabados_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta acabados → plano_contas.id. estoque de acabados |
| `conta_mao_obra_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta mao obra → plano_contas.id. MO aplicada (crédito) |
| `conta_indiretos_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta indiretos → plano_contas.id. CIF aplicado (crédito) |
| `conta_variacao_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta variacao → plano_contas.id. variação de produção |
| `tolerancia_consumo` | NUMERIC(7, 2) | sim |  | 10 | Tolerancia consumo. % acima do previsto |
| `tolerancia_producao` | NUMERIC(7, 2) | sim |  | 10 | Tolerancia produção. % acima da quantidade da OP |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_planos_amostragem

Prd planos amostragem

Únicas em conjunto: (coligada_id, produto_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `criticidade` | VARCHAR(8) | sim |  | MEDIA | Criticidade. BAIXA / MEDIA / ALTA / CRITICA |
| `percentual` | NUMERIC(7, 2) | sim |  | 10 | Percentual. % da quantidade da OP a inspecionar |
| `minimo_amostra` | INTEGER | sim |  | 1 | Mínimo amostra |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_posto_sessoes

Prd posto sessoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `ordem_id` | INTEGER | sim | FK → `prd_ordens.id` · índice |  | Ordem → prd_ordens.id |
| `operacao_id` | INTEGER | sim | FK → `prd_ordem_operacoes.id` · índice |  | Operação → prd_ordem_operacoes.id |
| `centro_trabalho_id` | INTEGER | sim | FK → `prd_centros_trabalho.id` · índice |  | Centro trabalho → prd_centros_trabalho.id |
| `operador` | VARCHAR(80) | sim |  |  | Operador |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `inicio` | DATETIME | sim |  |  | Início. carimbo do servidor |
| `fim` | DATETIME | não |  |  | Fim |
| `status` | VARCHAR(12) | sim | · índice | EM_ANDAMENTO | Situação |
| `parada_id` | INTEGER | não | FK → `prd_paradas.id` |  | Parada → prd_paradas.id. pausa em curso |
| `minutos_pausa` | INTEGER | sim |  | 0 | Minutos pausa |
| `apontamento_id` | INTEGER | não | FK → `prd_apontamentos.id` |  | Apontamento → prd_apontamentos.id |
| `chave_conclusao` | VARCHAR(60) | não | UK |  | Chave conclusão. idempotência do duplo clique |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_requisicao_itens

Prd requisição itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `requisicao_id` | INTEGER | sim | FK → `prd_requisicoes.id` (ao excluir: CASCADE) · índice |  | Requisição → prd_requisicoes.id |
| `componente_id` | INTEGER | sim | FK → `prd_ordem_componentes.id` |  | Componente → prd_ordem_componentes.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `quantidade_requerida` | NUMERIC(15, 4) | sim |  |  | Quantidade requerida |
| `quantidade_liberada` | NUMERIC(15, 4) | sim |  | 0 | Quantidade liberada |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` |  | Lote → est_lotes.id |
| `custo_unitario` | NUMERIC(15, 4) | sim |  | 0 | Custo unitário |
| `valor` | NUMERIC(15, 2) | sim |  | 0 | Valor |

### prd_requisicoes

Requisição (ou devolução) de materiais ao almoxarifado para uma OP.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `ordem_id` | INTEGER | sim | FK → `prd_ordens.id` · índice |  | Ordem → prd_ordens.id |
| `tipo` | VARCHAR(10) | sim |  | REQUISICAO | Tipo. REQUISICAO / DEVOLUCAO |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id). almoxarifado |
| `local_aplicacao` | VARCHAR(80) | não |  |  | Local aplicacao. posto/linha onde o material é aplicado |
| `data_retirada` | DATE | sim |  |  | Data retirada |
| `operador` | VARCHAR(80) | não |  |  | Operador |
| `justificativa_excesso` | VARCHAR(255) | não |  |  | Justificativa excesso |
| `valor_total` | NUMERIC(15, 2) | sim |  | 0 | Valor total |
| `status` | VARCHAR(10) | sim | · índice | ABERTA | Situação |
| `atendida_em` | DATETIME | não |  |  | Atendida em. ABERTA / ATENDIDA / ESTORNADA / CANCELADA |
| `atendida_por` | INTEGER | não | FK → `usuarios.id` |  | Atendida por → usuarios.id |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_retrabalho_etapas

Prd retrabalho etapas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `retrabalho_id` | INTEGER | sim | FK → `prd_retrabalhos.id` (ao excluir: CASCADE) · índice |  | Retrabalho → prd_retrabalhos.id |
| `sequencia` | INTEGER | sim |  |  | Sequencia |
| `etapa` | VARCHAR(80) | sim |  |  | Etapa |
| `data_prevista` | DATE | não |  |  | Data prevista |
| `equipe` | VARCHAR(80) | sim |  |  | Equipe |
| `centro_trabalho_id` | INTEGER | não | FK → `prd_centros_trabalho.id` |  | Centro trabalho → prd_centros_trabalho.id |
| `horas_previstas` | NUMERIC(15, 4) | sim |  | 0 | Horas previstas |
| `horas_realizadas` | NUMERIC(15, 4) | sim |  | 0 | Horas realizadas |
| `resultado` | VARCHAR(120) | não |  |  | Resultado |

### prd_retrabalhos

Reprocessamento/retrabalho de lote com aprovação segregada, etapas e inspeção final.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `ordem_origem_id` | INTEGER | sim | FK → `prd_ordens.id` · índice |  | Ordem origem → prd_ordens.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id). onde está o lote afetado |
| `lote_afetado` | VARCHAR(40) | não |  |  | Lote afetado |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `motivo_retrabalho` | VARCHAR(255) | sim |  |  | Motivo retrabalho |
| `plano_correcao` | TEXT | sim |  |  | Plano correcao |
| `custo_extra_estimado` | NUMERIC(15, 2) | sim |  | 0 | Custo extra estimado |
| `custo_real` | NUMERIC(15, 2) | sim |  | 0 | Custo real |
| `exige_inspecao_final` | BOOLEAN | sim |  | True | Exige inspeção final |
| `resultado_inspecao` | VARCHAR(10) | não |  |  | Resultado inspeção. APROVADO / REPROVADO |
| `quantidade_recuperada` | NUMERIC(15, 4) | sim |  | 0 | Quantidade recuperada |
| `quantidade_sucata` | NUMERIC(15, 4) | sim |  | 0 | Quantidade sucata |
| `valor_sucata` | NUMERIC(15, 2) | sim |  | 0 | Valor sucata |
| `solicitante_id` | INTEGER | não | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `aprovador_id` | INTEGER | sim | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `status` | VARCHAR(12) | sim | · índice | SOLICITADO | Situação |
| `motivo_decisao` | VARCHAR(255) | não |  |  | Motivo decisao. SOLICITADO / APROVADO / EM_EXECUCAO / CONCLUIDO / REPROVADO / CANCELADO |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_roteiro_operacoes

Prd roteiro operações

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `roteiro_id` | INTEGER | sim | FK → `prd_roteiros.id` (ao excluir: CASCADE) · índice |  | Roteiro → prd_roteiros.id |
| `sequencia` | INTEGER | sim |  |  | Sequencia |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `centro_trabalho_id` | INTEGER | sim | FK → `prd_centros_trabalho.id` |  | Centro trabalho → prd_centros_trabalho.id |
| `tempo_setup` | NUMERIC(15, 4) | sim |  | 0 | Tempo setup. horas por lote |
| `tempo_ciclo` | NUMERIC(15, 4) | sim |  | 0 | Tempo ciclo. horas por quantidade de referência |
| `inspecao` | BOOLEAN | sim |  | False | Inspeção. ponto de controle: exige inspeção aprovada |

### prd_roteiros

Roteiro de fabricação por produto e versão:

Únicas em conjunto: (coligada_id, produto_id, versao)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `quantidade_referencia` | NUMERIC(15, 4) | sim |  | 1 | Quantidade referência |
| `validade_inicio` | DATE | sim |  |  | Validade início |
| `status` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação. RASCUNHO / ATIVO / OBSOLETO |
| `observacao` | TEXT | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prd_sequencias

Prd sequencias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `centro_trabalho_id` | INTEGER | sim | FK → `prd_centros_trabalho.id` · índice |  | Centro trabalho → prd_centros_trabalho.id |
| `status` | VARCHAR(10) | sim | · índice | ACEITA | Situação. ACEITA / SUBSTITUIDA |
| `itens` | JSON | sim |  | list | Itens. [{ordem, operacao, posicao, inicio, fim, motivo}] |
| `aceita_por` | INTEGER | não | FK → `usuarios.id` |  | Aceita por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
