# Estoque e logística

81 tabelas, 1027 colunas, 287 chaves estrangeiras, em 25 diagramas. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#ESTOQUE)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`est_agenda_doca_v10`](#est-agenda-doca-v10) | Est agenda doca v10 | 13 |
| [`est_ajuste_itens`](#est-ajuste-itens) | Est ajuste itens | 11 |
| [`est_ajustes`](#est-ajustes) | Ajuste de inventário: | 15 |
| [`est_amostras_v10`](#est-amostras-v10) | Est amostras v10 | 13 |
| [`est_conferencia_bipagens_v10`](#est-conferencia-bipagens-v10) | Est conferencia bipagens v10 | 11 |
| [`est_conferencia_contagens`](#est-conferencia-contagens) | Est conferencia contagens | 6 |
| [`est_conferencia_itens`](#est-conferencia-itens) | Est conferencia itens | 11 |
| [`est_conferencias`](#est-conferencias) | Conferência física cega de um documento (entrada avulsa, transferência recebida, expedição). | 13 |
| [`est_consignacao_config`](#est-consignacao-config) | Tipos de movimento de cada operação, por coligada. | 10 |
| [`est_consignacao_eventos`](#est-consignacao-eventos) | Cada operação com a quantidade e o documento fiscal (movimento) que a acompanhou. | 10 |
| [`est_consignacao_itens`](#est-consignacao-itens) | Est consignacao itens | 8 |
| [`est_consignacoes`](#est-consignacoes) | Est consignacoes | 13 |
| [`est_criterios_inspecao`](#est-criterios-inspecao) | Est criterios inspeção | 6 |
| [`est_enderecos`](#est-enderecos) | Endereço (posição) de armazenagem: | 20 |
| [`est_ensaios`](#est-ensaios) | Est ensaios | 7 |
| [`est_entrada_linhas`](#est-entrada-linhas) | Est entrada linhas | 12 |
| [`est_entrada_prevista_volumes_v10`](#est-entrada-prevista-volumes-v10) | Est entrada prevista volumes v10 | 6 |
| [`est_entradas`](#est-entradas) | Entrada de materiais: | 17 |
| [`est_entradas_previstas_v10`](#est-entradas-previstas-v10) | Est entradas previstas v10 | 10 |
| [`est_eventos`](#est-eventos) | Trilha dos documentos do estoque (linha do tempo e auditoria das ações de estado). | 8 |
| [`est_eventos_serie`](#est-eventos-serie) | Est eventos serie | 7 |
| [`est_expedicao_ocorrencias`](#est-expedicao-ocorrencias) | Est expedicao ocorrencias | 6 |
| [`est_expedicao_volumes`](#est-expedicao-volumes) | Est expedicao volumes | 8 |
| [`est_expedicoes`](#est-expedicoes) | Packing e expedição: volumes conferidos, romaneio, etiqueta, transportadora, ocorrências e entrega. | 24 |
| [`est_inspecoes`](#est-inspecoes) | Inspeção de recebimento: | 17 |
| [`est_inspecoes_retorno`](#est-inspecoes-retorno) | Est inspecoes retorno | 13 |
| [`est_inventario_ciclico_v10`](#est-inventario-ciclico-v10) | Est inventario ciclico v10 | 8 |
| [`est_inventario_itens`](#est-inventario-itens) | Est inventario itens | 12 |
| [`est_inventarios`](#est-inventarios) | Inventário geral ou rotativo: | 16 |
| [`est_lotes`](#est-lotes) | Lotes de produtos (validade, fornecedor e situação). | 17 |
| [`est_onda_separacoes_v10`](#est-onda-separacoes-v10) | Est onda separacoes v10 | 3 |
| [`est_onda_tarefas_v10`](#est-onda-tarefas-v10) | Est onda tarefas v10 | 6 |
| [`est_ondas_v10`](#est-ondas-v10) | Est ondas v10 | 11 |
| [`est_parametros`](#est-parametros) | Parâmetros do estoque por coligada: | 10 |
| [`est_planos_inspecao`](#est-planos-inspecao) | Est planos inspeção | 8 |
| [`est_posicoes`](#est-posicoes) | Saldo por endereço e lote dentro de um local. | 6 |
| [`est_produtos_wms`](#est-produtos-wms) | Controles de WMS do produto (rastreabilidade, inspeção, volume e garantia). | 9 |
| [`est_rastreio`](#est-rastreio) | Cada movimento de posição (lote/endereço/série): | 15 |
| [`est_reavaliacoes`](#est-reavaliacoes) | Reavaliação do custo médio com aprovação segregada, trilha e lançamento contábil da diferença. | 20 |
| [`est_reposicao_auto_v10`](#est-reposicao-auto-v10) | Est reposicao auto v10 | 7 |
| [`est_reposicao_parametros`](#est-reposicao-parametros) | Política de reposição por produto e local: | 12 |
| [`est_reposicao_sugestoes`](#est-reposicao-sugestoes) | Est reposicao sugestoes | 17 |
| [`est_requisicao_linhas`](#est-requisicao-linhas) | Est requisição linhas | 7 |
| [`est_requisicoes`](#est-requisicoes) | Requisição de consumo interno: | 19 |
| [`est_reserva_itens`](#est-reserva-itens) | Est reserva itens | 9 |
| [`est_reservas`](#est-reservas) | Reserva de estoque: bloqueia o disponível até ser consumida, liberada ou expirar. | 19 |
| [`est_separacao_linhas`](#est-separacao-linhas) | Est separacao linhas | 10 |
| [`est_separacoes`](#est-separacoes) | Ordem de separação (picking) com sugestão FEFO de lote e endereço. | 17 |
| [`est_series`](#est-series) | Est series | 16 |
| [`est_transferencia_itens`](#est-transferencia-itens) | Est transferência itens | 7 |
| [`est_transferencias`](#est-transferencias) | Transferência entre filiais: | 21 |
| [`est_volume_conferencias_v10`](#est-volume-conferencias-v10) | Est volume conferencias v10 | 4 |
| [`est_volume_itens`](#est-volume-itens) | Est volume itens | 5 |
| [`kardex`](#kardex) | Ficha de estoque: cada entrada/saída com saldo e custo médio resultantes. | 14 |
| [`locais_estoque`](#locais-estoque) | Locais (depósitos) de estoque. | 7 |
| [`log_agenda_equipes`](#log-agenda-equipes) | Equipe de entrega/montagem com a jornada e a capacidade diária (uma entrega por slot). | 10 |
| [`log_agendamentos`](#log-agendamentos) | Log agendamentos | 25 |
| [`log_comprovantes`](#log-comprovantes) | POD: recebedor, assinatura, imagens e conferência, selados por hash SHA-256 e assinatura HMAC do servidor. | 16 |
| [`log_consolidacao_itens`](#log-consolidacao-itens) | Log consolidacao itens | 11 |
| [`log_consolidacoes`](#log-consolidacoes) | Log consolidacoes | 14 |
| [`log_container_cargas`](#log-container-cargas) | Log container cargas | 10 |
| [`log_containers`](#log-containers) | Log containers | 21 |
| [`log_contratacoes`](#log-contratacoes) | Pedido de transporte: | 27 |
| [`log_cotacoes`](#log-cotacoes) | Log cotacoes | 11 |
| [`log_custo_rateios`](#log-custo-rateios) | Log custo rateios | 7 |
| [`log_custos`](#log-custos) | Fatura/CT-e da transportadora conferido contra o previsto, rateado entre pedidos e provisionado a pagar. | 32 |
| [`log_entrega_itens`](#log-entrega-itens) | Item do documento a entregar; a conferência do POD grava entregue, aceito e ocorrência por item. | 9 |
| [`log_eventos`](#log-eventos) | Evento de tracking de uma ordem de transporte ou de um container. | 11 |
| [`log_ocorrencia_acoes`](#log-ocorrencia-acoes) | Log ocorrencia acoes | 7 |
| [`log_ocorrencias`](#log-ocorrencias) | Log ocorrencias | 22 |
| [`log_ordens`](#log-ordens) | Log ordens | 30 |
| [`log_paradas`](#log-paradas) | Uma entrega (destinatário + documento) dentro da ordem de transporte. | 19 |
| [`log_romaneios`](#log-romaneios) | Log romaneios | 17 |
| [`log_rotas`](#log-rotas) | Log rotas | 15 |
| [`log_roteiro_paradas`](#log-roteiro-paradas) | Log roteiro paradas | 15 |
| [`log_roteiros`](#log-roteiros) | Log roteiros | 23 |
| [`log_tabela_faixas`](#log-tabela-faixas) | Log tabela faixas | 4 |
| [`log_tabelas_frete`](#log-tabelas-frete) | Tabela de preço de uma transportadora: | 20 |
| [`log_transportadoras`](#log-transportadoras) | Log transportadoras | 11 |
| [`log_volumes`](#log-volumes) | Log volumes | 8 |
| [`saldos_estoque`](#saldos-estoque) | Saldo atual de cada produto por local de estoque. | 5 |

## Diagramas de entidades e relacionamentos

O módulo está dividido em grupos: uma tabela central e as que dependem dela. Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário. As ligações com tabelas de fora do grupo vêm listadas abaixo de cada diagrama. Linha `||--o{`: ligação obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

As ligações com `usuarios` (quem criou, aprovou ou é responsável), `coligadas` (empresa) e `filiais` ficam fora dos desenhos, porque quase toda tabela tem; elas aparecem como FK na caixa e no dicionário.

### 1. locais_estoque e as tabelas que dependem dela

![locais_estoque e as tabelas que dependem dela](diagramas/estoque-1.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    locais_estoque {
        int id PK
        int filial_id FK
    }
    est_enderecos {
        int id PK
        int local_id FK
        int produto_fixo_id FK
    }
    est_reservas {
        int id PK
        int filial_id FK
        int movimento_id FK
        int parceiro_id FK
        int local_id FK
        int usuario_id FK
    }
    est_separacoes {
        int id PK
        int filial_id FK
        int movimento_id FK
        int reserva_id FK
        int parceiro_id FK
        int local_id FK
        int operador_id FK
    }
    est_consignacoes {
        int id PK
        int filial_id FK
        int parceiro_id FK
        int local_id FK
        int condicao_pagamento_id FK
    }
    est_entradas {
        int id PK
        int filial_id FK
        int fornecedor_id FK
        int local_id FK
        int conferencia_id FK
        int usuario_id FK
    }
    est_inventarios {
        int id PK
        int filial_id FK
        int local_id FK
        int responsavel_id FK
    }
    est_series {
        int id PK
        int coligada_id FK
        int produto_id FK
        int lote_id FK
        int fornecedor_id FK
        int cliente_id FK
        int local_id FK
        int endereco_id FK
    }
    locais_estoque ||--o{ est_enderecos : "local_id"
    locais_estoque ||--o{ est_reservas : "local_id"
    locais_estoque ||--o{ est_separacoes : "local_id"
    est_reservas |o--o{ est_separacoes : "reserva_id"
    locais_estoque ||--o{ est_consignacoes : "local_id"
    locais_estoque ||--o{ est_entradas : "local_id"
    locais_estoque ||--o{ est_inventarios : "local_id"
    est_enderecos |o--o{ est_series : "endereco_id"
    locais_estoque |o--o{ est_series : "local_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `est_consignacoes.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `est_consignacoes.parceiro_id` → `parceiros` (Cadastros); `est_enderecos.produto_fixo_id` → `produtos` (Cadastros); `est_entradas.conferencia_id` → `est_conferencias` (Estoque e logística); `est_entradas.fornecedor_id` → `parceiros` (Cadastros); `est_reservas.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `est_reservas.parceiro_id` → `parceiros` (Cadastros); `est_separacoes.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `est_separacoes.parceiro_id` → `parceiros` (Cadastros); `est_series.cliente_id` → `parceiros` (Cadastros); `est_series.fornecedor_id` → `parceiros` (Cadastros); `est_series.lote_id` → `est_lotes` (Estoque e logística); `est_series.produto_id` → `produtos` (Cadastros).

### 2. locais_estoque e as tabelas que dependem dela

![locais_estoque e as tabelas que dependem dela](diagramas/estoque-2.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    locais_estoque {
        int id PK
        int filial_id FK
    }
    est_ajustes {
        int id PK
        int filial_id FK
        int inventario_id FK
        int local_id FK
        int solicitante_id FK
        int aprovador_id FK
    }
    est_reposicao_parametros {
        int id PK
        int filial_id FK
        int produto_id FK
        int local_id FK
    }
    est_requisicoes {
        int id PK
        int filial_id FK
        int solicitante_id FK
        int local_id FK
        int centro_custo_id FK
        int conta_despesa_id FK
        int reserva_id FK
        int aprovador_id FK
    }
    est_transferencias {
        int id PK
        int coligada_id FK
        int filial_origem_id FK
        int local_origem_id FK
        int filial_destino_id FK
        int local_destino_id FK
        int solicitante_id FK
        int autorizador_id FK
        int transportadora_id FK
        int rota_id FK
        int conferencia_id FK
    }
    est_amostras_v10 {
        int id PK
        int filial_id FK
        int produto_id FK
        int lote_id FK
        int local_id FK
        int reserva_id FK
    }
    est_eventos_serie {
        int id PK
        int serie_id FK
        int local_id FK
        int usuario_id FK
    }
    est_inspecoes_retorno {
        int id PK
        int filial_id FK
        int local_id FK
        int produto_id FK
        int movimento_id FK
        int parceiro_id FK
        int inspetor_id FK
    }
    locais_estoque ||--o{ est_ajustes : "local_id"
    locais_estoque ||--o{ est_reposicao_parametros : "local_id"
    locais_estoque ||--o{ est_requisicoes : "local_id"
    locais_estoque ||--o{ est_transferencias : "local_destino_id"
    locais_estoque ||--o{ est_transferencias : "local_origem_id"
    locais_estoque ||--o{ est_amostras_v10 : "local_id"
    locais_estoque |o--o{ est_eventos_serie : "local_id"
    locais_estoque ||--o{ est_inspecoes_retorno : "local_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `est_ajustes.inventario_id` → `est_inventarios` (Estoque e logística); `est_amostras_v10.lote_id` → `est_lotes` (Estoque e logística); `est_amostras_v10.produto_id` → `produtos` (Cadastros); `est_amostras_v10.reserva_id` → `est_reservas` (Estoque e logística); `est_eventos_serie.serie_id` → `est_series` (Estoque e logística); `est_inspecoes_retorno.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `est_inspecoes_retorno.parceiro_id` → `parceiros` (Cadastros); `est_inspecoes_retorno.produto_id` → `produtos` (Cadastros); `est_reposicao_parametros.produto_id` → `produtos` (Cadastros); `est_requisicoes.centro_custo_id` → `centros_custo` (Contábil e controladoria); `est_requisicoes.conta_despesa_id` → `plano_contas` (Contábil e controladoria); `est_requisicoes.reserva_id` → `est_reservas` (Estoque e logística); `est_transferencias.conferencia_id` → `est_conferencias` (Estoque e logística); `est_transferencias.rota_id` → `log_rotas` (Estoque e logística); `est_transferencias.transportadora_id` → `parceiros` (Cadastros).

### 3. locais_estoque e as tabelas que dependem dela

![locais_estoque e as tabelas que dependem dela](diagramas/estoque-3.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    locais_estoque {
        int id PK
        int filial_id FK
    }
    est_inventario_ciclico_v10 {
        int id PK
        int filial_id FK,UK
        int local_id FK
    }
    est_posicoes {
        int id PK
        int produto_id FK
        int local_id FK
        int endereco_id FK
        int lote_id FK
    }
    est_rastreio {
        int id PK
        int produto_id FK
        int local_id FK
        int endereco_id FK
        int lote_id FK
        int serie_id FK
        int parceiro_id FK
    }
    est_reavaliacoes {
        int id PK
        int filial_id FK
        int produto_id FK
        int local_id FK
        int conta_contrapartida_id FK
        int solicitante_id FK
        int aprovador_id FK
    }
    est_reposicao_sugestoes {
        int id PK
        int filial_id FK
        int parametro_id FK
        int produto_id FK
        int local_id FK
        int requisicao_id FK
    }
    kardex {
        int id PK
        int produto_id FK
        int local_id FK
    }
    saldos_estoque {
        int id PK
        int produto_id FK
        int local_id FK
    }
    locais_estoque ||--o{ est_inventario_ciclico_v10 : "local_id"
    locais_estoque ||--o{ est_posicoes : "local_id"
    locais_estoque ||--o{ est_rastreio : "local_id"
    locais_estoque ||--o{ est_reavaliacoes : "local_id"
    locais_estoque ||--o{ est_reposicao_sugestoes : "local_id"
    locais_estoque ||--o{ kardex : "local_id"
    locais_estoque ||--o{ saldos_estoque : "local_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `est_posicoes.endereco_id` → `est_enderecos` (Estoque e logística); `est_posicoes.lote_id` → `est_lotes` (Estoque e logística); `est_posicoes.produto_id` → `produtos` (Cadastros); `est_rastreio.endereco_id` → `est_enderecos` (Estoque e logística); `est_rastreio.lote_id` → `est_lotes` (Estoque e logística); `est_rastreio.parceiro_id` → `parceiros` (Cadastros); `est_rastreio.produto_id` → `produtos` (Cadastros); `est_rastreio.serie_id` → `est_series` (Estoque e logística); `est_reavaliacoes.conta_contrapartida_id` → `plano_contas` (Contábil e controladoria); `est_reavaliacoes.produto_id` → `produtos` (Cadastros); `est_reposicao_sugestoes.parametro_id` → `est_reposicao_parametros` (Estoque e logística); `est_reposicao_sugestoes.produto_id` → `produtos` (Cadastros); `est_reposicao_sugestoes.requisicao_id` → `requisicoes` (Compras e portal do solicitante); `kardex.produto_id` → `produtos` (Cadastros); `saldos_estoque.produto_id` → `produtos` (Cadastros).

### 4. est_lotes e as tabelas que dependem dela

![est_lotes e as tabelas que dependem dela](diagramas/estoque-4.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    est_lotes {
        int id PK
        int coligada_id FK
        int produto_id FK
        int fornecedor_id FK
    }
    est_inspecoes {
        int id PK
        int filial_id FK
        int plano_id FK
        int lote_id FK
        int entrada_id FK
        int responsavel_id FK
        int decidido_por FK
    }
    est_separacao_linhas {
        int id PK
        int separacao_id FK
        int produto_id FK
        int endereco_id FK
        int lote_id FK
        int endereco_coletado_id FK
        int lote_coletado_id FK
    }
    est_ajuste_itens {
        int id PK
        int ajuste_id FK
        int produto_id FK
        int lote_id FK
        int endereco_id FK
        int conta_contabil_id FK
    }
    est_entrada_linhas {
        int id PK
        int entrada_id FK
        int produto_id FK
        int endereco_id FK
        int lote_id FK
    }
    est_inventario_itens {
        int id PK
        int inventario_id FK
        int endereco_id FK
        int produto_id FK
        int lote_id FK
        int operador_1_id FK
        int operador_2_id FK
    }
    est_requisicao_linhas {
        int id PK
        int requisicao_id FK
        int produto_id FK
        int lote_id FK
    }
    est_reserva_itens {
        int id PK
        int reserva_id FK
        int produto_id FK
        int lote_id FK
    }
    est_lotes ||--o{ est_inspecoes : "lote_id"
    est_lotes |o--o{ est_separacao_linhas : "lote_coletado_id"
    est_lotes |o--o{ est_separacao_linhas : "lote_id"
    est_lotes |o--o{ est_ajuste_itens : "lote_id"
    est_lotes |o--o{ est_entrada_linhas : "lote_id"
    est_lotes |o--o{ est_inventario_itens : "lote_id"
    est_lotes |o--o{ est_requisicao_linhas : "lote_id"
    est_lotes |o--o{ est_reserva_itens : "lote_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `est_ajuste_itens.ajuste_id` → `est_ajustes` (Estoque e logística); `est_ajuste_itens.conta_contabil_id` → `plano_contas` (Contábil e controladoria); `est_ajuste_itens.endereco_id` → `est_enderecos` (Estoque e logística); `est_ajuste_itens.produto_id` → `produtos` (Cadastros); `est_entrada_linhas.endereco_id` → `est_enderecos` (Estoque e logística); `est_entrada_linhas.entrada_id` → `est_entradas` (Estoque e logística); `est_entrada_linhas.produto_id` → `produtos` (Cadastros); `est_inspecoes.entrada_id` → `est_entradas` (Estoque e logística); `est_inspecoes.plano_id` → `est_planos_inspecao` (Estoque e logística); `est_inventario_itens.endereco_id` → `est_enderecos` (Estoque e logística); `est_inventario_itens.inventario_id` → `est_inventarios` (Estoque e logística); `est_inventario_itens.produto_id` → `produtos` (Cadastros); `est_lotes.fornecedor_id` → `parceiros` (Cadastros); `est_lotes.produto_id` → `produtos` (Cadastros); `est_requisicao_linhas.produto_id` → `produtos` (Cadastros); `est_requisicao_linhas.requisicao_id` → `est_requisicoes` (Estoque e logística); `est_reserva_itens.produto_id` → `produtos` (Cadastros); `est_reserva_itens.reserva_id` → `est_reservas` (Estoque e logística); `est_separacao_linhas.endereco_coletado_id` → `est_enderecos` (Estoque e logística); `est_separacao_linhas.endereco_id` → `est_enderecos` (Estoque e logística); `est_separacao_linhas.produto_id` → `produtos` (Cadastros); `est_separacao_linhas.separacao_id` → `est_separacoes` (Estoque e logística).

### 5. est_lotes e as tabelas que dependem dela

![est_lotes e as tabelas que dependem dela](diagramas/estoque-5.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    est_lotes {
        int id PK
        int coligada_id FK
        int produto_id FK
        int fornecedor_id FK
    }
    est_transferencia_itens {
        int id PK
        int transferencia_id FK
        int produto_id FK
        int lote_id FK
    }
    est_lotes |o--o{ est_transferencia_itens : "lote_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `est_lotes.fornecedor_id` → `parceiros` (Cadastros); `est_lotes.produto_id` → `produtos` (Cadastros); `est_transferencia_itens.produto_id` → `produtos` (Cadastros); `est_transferencia_itens.transferencia_id` → `est_transferencias` (Estoque e logística).

### 6. log_ordens e as tabelas que dependem dela

![log_ordens e as tabelas que dependem dela](diagramas/estoque-6.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    log_ordens {
        int id PK
        int filial_id FK
        varchar codigo_rastreio UK
        int contratacao_id FK
        int roteiro_id FK
        int consolidacao_id FK
        int transportadora_id FK
        int cte_id FK
        int mdfe_id FK
    }
    log_paradas {
        int id PK
        int ordem_id FK
        int parceiro_id FK
        int movimento_id FK
    }
    log_custos {
        int id PK
        int filial_id FK
        int ordem_id FK
        int consolidacao_id FK
        int transportadora_id FK
        int centro_custo_id FK
        int natureza_id FK
        int lancado_por FK
        int aprovado_por FK
        int titulo_id FK
    }
    log_ocorrencias {
        int id PK
        int filial_id FK
        int ordem_id FK
        int parada_id FK
        int transportadora_id FK
        int titulo_id FK
    }
    log_romaneios {
        int id PK
        int filial_id FK
        int ordem_id FK
        int transportadora_id FK
    }
    log_eventos {
        int id PK
        int ordem_id FK
        int container_id FK
        int parada_id FK
        int usuario_id FK
    }
    log_ordens ||--o{ log_paradas : "ordem_id"
    log_ordens |o--o{ log_custos : "ordem_id"
    log_ordens ||--o{ log_ocorrencias : "ordem_id"
    log_paradas |o--o{ log_ocorrencias : "parada_id"
    log_ordens ||--o{ log_romaneios : "ordem_id"
    log_ordens |o--o{ log_eventos : "ordem_id"
    log_paradas |o--o{ log_eventos : "parada_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `log_custos.centro_custo_id` → `centros_custo` (Contábil e controladoria); `log_custos.consolidacao_id` → `log_consolidacoes` (Estoque e logística); `log_custos.natureza_id` → `naturezas_financeiras` (Cadastros); `log_custos.titulo_id` → `titulos` (Financeiro, tesouraria e cobrança); `log_custos.transportadora_id` → `parceiros` (Cadastros); `log_eventos.container_id` → `log_containers` (Estoque e logística); `log_ocorrencias.titulo_id` → `titulos` (Financeiro, tesouraria e cobrança); `log_ocorrencias.transportadora_id` → `parceiros` (Cadastros); `log_ordens.consolidacao_id` → `log_consolidacoes` (Estoque e logística); `log_ordens.contratacao_id` → `log_contratacoes` (Estoque e logística); `log_ordens.cte_id` → `fis_cte` (Fiscal); `log_ordens.mdfe_id` → `fis_mdfe` (Fiscal); `log_ordens.roteiro_id` → `log_roteiros` (Estoque e logística); `log_ordens.transportadora_id` → `parceiros` (Cadastros); `log_paradas.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `log_paradas.parceiro_id` → `parceiros` (Cadastros); `log_romaneios.transportadora_id` → `parceiros` (Cadastros).

### 7. log_paradas e as tabelas que dependem dela

![log_paradas e as tabelas que dependem dela](diagramas/estoque-7.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    log_paradas {
        int id PK
        int ordem_id FK
        int parceiro_id FK
        int movimento_id FK
    }
    log_comprovantes {
        int id PK
        int parada_id FK,UK
        int registrado_por FK
    }
    log_entrega_itens {
        int id PK
        int parada_id FK
        int movimento_item_id FK
        int produto_id FK
    }
    log_volumes {
        int id PK
        int romaneio_id FK
        int parada_id FK
        int movimento_id FK
    }
    log_paradas ||--o{ log_comprovantes : "parada_id"
    log_paradas ||--o{ log_entrega_itens : "parada_id"
    log_paradas ||--o{ log_volumes : "parada_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `log_entrega_itens.movimento_item_id` → `movimento_itens` (Movimentos (pedidos e notas de venda e compra)); `log_entrega_itens.produto_id` → `produtos` (Cadastros); `log_paradas.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `log_paradas.ordem_id` → `log_ordens` (Estoque e logística); `log_paradas.parceiro_id` → `parceiros` (Cadastros); `log_volumes.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `log_volumes.romaneio_id` → `log_romaneios` (Estoque e logística).

### 8. est_conferencias e as tabelas que dependem dela

![est_conferencias e as tabelas que dependem dela](diagramas/estoque-8.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    est_conferencias {
        int id PK
        int filial_id FK
        int responsavel_id FK
    }
    est_conferencia_itens {
        int id PK
        int conferencia_id FK
        int produto_id FK
    }
    est_conferencia_bipagens_v10 {
        int id PK
        int conferencia_id FK
        int item_id FK
        int produto_id FK
        int operador_id FK
    }
    est_conferencias ||--o{ est_conferencia_itens : "conferencia_id"
    est_conferencias ||--o{ est_conferencia_bipagens_v10 : "conferencia_id"
    est_conferencia_itens ||--o{ est_conferencia_bipagens_v10 : "item_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `est_conferencia_bipagens_v10.produto_id` → `produtos` (Cadastros); `est_conferencia_itens.produto_id` → `produtos` (Cadastros).

### 9. est_planos_inspecao e as tabelas que dependem dela

![est_planos_inspecao e as tabelas que dependem dela](diagramas/estoque-9.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    est_planos_inspecao {
        int id PK
        int coligada_id FK
    }
    est_criterios_inspecao {
        int id PK
        int plano_id FK
    }
    est_produtos_wms {
        int produto_id PK,FK
        int plano_inspecao_id FK
    }
    est_planos_inspecao ||--o{ est_criterios_inspecao : "plano_id"
    est_planos_inspecao |o--o{ est_produtos_wms : "plano_inspecao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `est_produtos_wms.produto_id` → `produtos` (Cadastros).

### 10. est_separacoes e as tabelas que dependem dela

![est_separacoes e as tabelas que dependem dela](diagramas/estoque-10.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    est_separacoes {
        int id PK
        int filial_id FK
        int movimento_id FK
        int reserva_id FK
        int parceiro_id FK
        int local_id FK
        int operador_id FK
    }
    est_expedicoes {
        int id PK
        int filial_id FK
        int separacao_id FK,UK
        int movimento_id FK
        int transportadora_id FK
        int rota_id FK
    }
    est_onda_separacoes_v10 {
        int id PK
        int onda_id FK
        int separacao_id FK,UK
    }
    est_separacoes ||--o{ est_expedicoes : "separacao_id"
    est_separacoes ||--o{ est_onda_separacoes_v10 : "separacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `est_expedicoes.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `est_expedicoes.rota_id` → `log_rotas` (Estoque e logística); `est_expedicoes.transportadora_id` → `parceiros` (Cadastros); `est_onda_separacoes_v10.onda_id` → `est_ondas_v10` (Estoque e logística); `est_separacoes.local_id` → `locais_estoque` (Estoque e logística); `est_separacoes.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `est_separacoes.parceiro_id` → `parceiros` (Cadastros); `est_separacoes.reserva_id` → `est_reservas` (Estoque e logística).

### 11. log_consolidacoes e as tabelas que dependem dela

![log_consolidacoes e as tabelas que dependem dela](diagramas/estoque-11.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    log_consolidacoes {
        int id PK
        int filial_id FK
    }
    log_consolidacao_itens {
        int id PK
        int consolidacao_id FK
        int movimento_id FK
        int movimento_item_id FK
        int produto_id FK
    }
    log_consolidacoes ||--o{ log_consolidacao_itens : "consolidacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `log_consolidacao_itens.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `log_consolidacao_itens.movimento_item_id` → `movimento_itens` (Movimentos (pedidos e notas de venda e compra)); `log_consolidacao_itens.produto_id` → `produtos` (Cadastros).

### 12. log_roteiros e as tabelas que dependem dela

![log_roteiros e as tabelas que dependem dela](diagramas/estoque-12.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    log_roteiros {
        int id PK
        int filial_id FK
        int aprovado_por FK
    }
    log_agendamentos {
        int id PK
        int filial_id FK
        int movimento_id FK
        int parceiro_id FK
        int contrato_id FK
        int ambiente_id FK
        int equipe_id FK
        int roteiro_id FK
    }
    log_roteiro_paradas {
        int id PK
        int roteiro_id FK
        int movimento_id FK
        int parceiro_id FK
    }
    log_roteiros |o--o{ log_agendamentos : "roteiro_id"
    log_roteiros ||--o{ log_roteiro_paradas : "roteiro_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `log_agendamentos.ambiente_id` → `eng_ambientes` (Engenharia (projetos executivos e obras)); `log_agendamentos.contrato_id` → `eng_contratos` (Engenharia (projetos executivos e obras)); `log_agendamentos.equipe_id` → `log_agenda_equipes` (Estoque e logística); `log_agendamentos.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `log_agendamentos.parceiro_id` → `parceiros` (Cadastros); `log_roteiro_paradas.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `log_roteiro_paradas.parceiro_id` → `parceiros` (Cadastros).

### 13. est_conferencia_itens e as tabelas que dependem dela

![est_conferencia_itens e as tabelas que dependem dela](diagramas/estoque-13.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    est_conferencia_itens {
        int id PK
        int conferencia_id FK
        int produto_id FK
    }
    est_conferencia_contagens {
        int id PK
        int item_id FK
        int operador_id FK
    }
    est_conferencia_itens ||--o{ est_conferencia_contagens : "item_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `est_conferencia_itens.conferencia_id` → `est_conferencias` (Estoque e logística); `est_conferencia_itens.produto_id` → `produtos` (Cadastros).

### 14. est_consignacoes e as tabelas que dependem dela

![est_consignacoes e as tabelas que dependem dela](diagramas/estoque-14.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    est_consignacoes {
        int id PK
        int filial_id FK
        int parceiro_id FK
        int local_id FK
        int condicao_pagamento_id FK
    }
    est_consignacao_itens {
        int id PK
        int consignacao_id FK
        int produto_id FK
    }
    est_consignacao_eventos {
        int id PK
        int consignacao_id FK
        int item_id FK
        int movimento_id FK
        int usuario_id FK
    }
    est_consignacoes ||--o{ est_consignacao_itens : "consignacao_id"
    est_consignacoes ||--o{ est_consignacao_eventos : "consignacao_id"
    est_consignacao_itens |o--o{ est_consignacao_eventos : "item_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `est_consignacao_eventos.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `est_consignacao_itens.produto_id` → `produtos` (Cadastros); `est_consignacoes.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `est_consignacoes.local_id` → `locais_estoque` (Estoque e logística); `est_consignacoes.parceiro_id` → `parceiros` (Cadastros).

### 15. est_expedicao_volumes e as tabelas que dependem dela

![est_expedicao_volumes e as tabelas que dependem dela](diagramas/estoque-15.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    est_expedicao_volumes {
        int id PK
        int expedicao_id FK
    }
    est_volume_conferencias_v10 {
        int id PK
        int volume_id FK,UK
        int conferente_id FK
    }
    est_volume_itens {
        int id PK
        int volume_id FK
        int produto_id FK
    }
    est_expedicao_volumes ||--o{ est_volume_conferencias_v10 : "volume_id"
    est_expedicao_volumes ||--o{ est_volume_itens : "volume_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `est_expedicao_volumes.expedicao_id` → `est_expedicoes` (Estoque e logística); `est_volume_itens.produto_id` → `produtos` (Cadastros).

### 16. est_expedicoes e as tabelas que dependem dela

![est_expedicoes e as tabelas que dependem dela](diagramas/estoque-16.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    est_expedicoes {
        int id PK
        int filial_id FK
        int separacao_id FK,UK
        int movimento_id FK
        int transportadora_id FK
        int rota_id FK
    }
    est_expedicao_ocorrencias {
        int id PK
        int expedicao_id FK
        int usuario_id FK
    }
    est_expedicoes ||--o{ est_expedicao_ocorrencias : "expedicao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `est_expedicoes.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `est_expedicoes.rota_id` → `log_rotas` (Estoque e logística); `est_expedicoes.separacao_id` → `est_separacoes` (Estoque e logística); `est_expedicoes.transportadora_id` → `parceiros` (Cadastros).

### 17. est_ondas_v10 e as tabelas que dependem dela

![est_ondas_v10 e as tabelas que dependem dela](diagramas/estoque-17.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    est_ondas_v10 {
        int id PK
        int filial_id FK
        int usuario_id FK
    }
    est_onda_tarefas_v10 {
        int id PK
        int onda_id FK
        int linha_id FK,UK
        int operador_id FK
    }
    est_ondas_v10 ||--o{ est_onda_tarefas_v10 : "onda_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `est_onda_tarefas_v10.linha_id` → `est_separacao_linhas` (Estoque e logística).

### 18. log_containers e as tabelas que dependem dela

![log_containers e as tabelas que dependem dela](diagramas/estoque-18.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    log_containers {
        int id PK
        int coligada_id FK
        int fornecedor_id FK
    }
    log_container_cargas {
        int id PK
        int container_id FK
        int movimento_id FK
        int produto_id FK
        int ordem_compra_id FK
    }
    log_containers ||--o{ log_container_cargas : "container_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `log_container_cargas.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `log_container_cargas.ordem_compra_id` → `ordens_compra` (Compras e portal do solicitante); `log_container_cargas.produto_id` → `produtos` (Cadastros); `log_containers.fornecedor_id` → `parceiros` (Cadastros).

### 19. log_contratacoes e as tabelas que dependem dela

![log_contratacoes e as tabelas que dependem dela](diagramas/estoque-19.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    log_contratacoes {
        int id PK
        int filial_id FK
        int pedido_id FK
        int transportadora_id FK
        int responsavel_id FK
    }
    log_cotacoes {
        int id PK
        int contratacao_id FK
        int transportadora_id FK
        int tabela_id FK
    }
    log_contratacoes ||--o{ log_cotacoes : "contratacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `log_contratacoes.pedido_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `log_contratacoes.transportadora_id` → `parceiros` (Cadastros); `log_cotacoes.tabela_id` → `log_tabelas_frete` (Estoque e logística); `log_cotacoes.transportadora_id` → `parceiros` (Cadastros).

### 20. log_tabelas_frete e as tabelas que dependem dela

![log_tabelas_frete e as tabelas que dependem dela](diagramas/estoque-20.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    log_tabelas_frete {
        int id PK
        int coligada_id FK
        int transportadora_id FK
    }
    log_tabela_faixas {
        int id PK
        int tabela_id FK
    }
    log_tabelas_frete ||--o{ log_tabela_faixas : "tabela_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `log_tabelas_frete.transportadora_id` → `parceiros` (Cadastros).

### 21. est_entradas_previstas_v10 e as tabelas que dependem dela

![est_entradas_previstas_v10 e as tabelas que dependem dela](diagramas/estoque-21.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    est_entradas_previstas_v10 {
        int id PK
        int aviso_id FK,UK
        int ordem_id FK
        int filial_id FK
    }
    est_entrada_prevista_volumes_v10 {
        int id PK
        int entrada_id FK
        int recebido_por FK
    }
    est_entradas_previstas_v10 ||--o{ est_entrada_prevista_volumes_v10 : "entrada_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `est_entradas_previstas_v10.aviso_id` → `ptl_avisos_embarque` (Compras e portal do solicitante); `est_entradas_previstas_v10.ordem_id` → `ordens_compra` (Compras e portal do solicitante).

### 22. est_inspecoes e as tabelas que dependem dela

![est_inspecoes e as tabelas que dependem dela](diagramas/estoque-22.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    est_inspecoes {
        int id PK
        int filial_id FK
        int plano_id FK
        int lote_id FK
        int entrada_id FK
        int responsavel_id FK
        int decidido_por FK
    }
    est_ensaios {
        int id PK
        int inspecao_id FK
    }
    est_inspecoes ||--o{ est_ensaios : "inspecao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `est_inspecoes.entrada_id` → `est_entradas` (Estoque e logística); `est_inspecoes.lote_id` → `est_lotes` (Estoque e logística); `est_inspecoes.plano_id` → `est_planos_inspecao` (Estoque e logística).

### 23. log_custos e as tabelas que dependem dela

![log_custos e as tabelas que dependem dela](diagramas/estoque-23.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    log_custos {
        int id PK
        int filial_id FK
        int ordem_id FK
        int consolidacao_id FK
        int transportadora_id FK
        int centro_custo_id FK
        int natureza_id FK
        int lancado_por FK
        int aprovado_por FK
        int titulo_id FK
    }
    log_custo_rateios {
        int id PK
        int custo_id FK
        int movimento_id FK
    }
    log_custos ||--o{ log_custo_rateios : "custo_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `log_custo_rateios.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `log_custos.centro_custo_id` → `centros_custo` (Contábil e controladoria); `log_custos.consolidacao_id` → `log_consolidacoes` (Estoque e logística); `log_custos.natureza_id` → `naturezas_financeiras` (Cadastros); `log_custos.ordem_id` → `log_ordens` (Estoque e logística); `log_custos.titulo_id` → `titulos` (Financeiro, tesouraria e cobrança); `log_custos.transportadora_id` → `parceiros` (Cadastros).

### 24. log_ocorrencias e as tabelas que dependem dela

![log_ocorrencias e as tabelas que dependem dela](diagramas/estoque-24.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    log_ocorrencias {
        int id PK
        int filial_id FK
        int ordem_id FK
        int parada_id FK
        int transportadora_id FK
        int titulo_id FK
    }
    log_ocorrencia_acoes {
        int id PK
        int ocorrencia_id FK
    }
    log_ocorrencias ||--o{ log_ocorrencia_acoes : "ocorrencia_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `log_ocorrencias.ordem_id` → `log_ordens` (Estoque e logística); `log_ocorrencias.parada_id` → `log_paradas` (Estoque e logística); `log_ocorrencias.titulo_id` → `titulos` (Financeiro, tesouraria e cobrança); `log_ocorrencias.transportadora_id` → `parceiros` (Cadastros).

### 25. Tabelas sem ligação direta entre si: est_agenda_doca_v10, est_consignacao_config, est_eventos…

![Tabelas sem ligação direta entre si: est_agenda_doca_v10, est_consignacao_config, est_eventos…](diagramas/estoque-25.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    est_agenda_doca_v10 {
        int id PK
        int filial_id FK
        int fornecedor_id FK
        int ordem_id FK
        int criado_por FK
    }
    est_consignacao_config {
        int id PK
        int coligada_id FK,UK
        int tipo_remessa_id FK
        int tipo_retorno_id FK
        int tipo_venda_id FK
        int tipo_entrada_id FK
        int tipo_devolucao_id FK
        int tipo_compra_id FK
    }
    est_eventos {
        int id PK
        int filial_id FK
        int usuario_id FK
    }
    est_parametros {
        int coligada_id PK,FK
        int conta_estoque_id FK
        int conta_perdas_id FK
        int conta_sobras_id FK
        int conta_transito_id FK
        int conta_reavaliacao_id FK
        int conta_consumo_id FK
    }
    est_reposicao_auto_v10 {
        int id PK
        int filial_id FK,UK
        int usuario_id FK
    }
    log_agenda_equipes {
        int id PK
        int filial_id FK
    }
    log_rotas {
        int id PK
        int coligada_id FK
        int filial_origem_id FK
        int filial_destino_id FK
        int transportadora_id FK
    }
    log_transportadoras {
        int id PK
        int coligada_id FK
        int parceiro_id FK
    }
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `est_agenda_doca_v10.fornecedor_id` → `parceiros` (Cadastros); `est_agenda_doca_v10.ordem_id` → `ordens_compra` (Compras e portal do solicitante); `est_consignacao_config.tipo_compra_id` → `tipos_movimento` (Movimentos (pedidos e notas de venda e compra)); `est_consignacao_config.tipo_devolucao_id` → `tipos_movimento` (Movimentos (pedidos e notas de venda e compra)); `est_consignacao_config.tipo_entrada_id` → `tipos_movimento` (Movimentos (pedidos e notas de venda e compra)); `est_consignacao_config.tipo_remessa_id` → `tipos_movimento` (Movimentos (pedidos e notas de venda e compra)); `est_consignacao_config.tipo_retorno_id` → `tipos_movimento` (Movimentos (pedidos e notas de venda e compra)); `est_consignacao_config.tipo_venda_id` → `tipos_movimento` (Movimentos (pedidos e notas de venda e compra)); `est_parametros.conta_consumo_id` → `plano_contas` (Contábil e controladoria); `est_parametros.conta_estoque_id` → `plano_contas` (Contábil e controladoria); `est_parametros.conta_perdas_id` → `plano_contas` (Contábil e controladoria); `est_parametros.conta_reavaliacao_id` → `plano_contas` (Contábil e controladoria); `est_parametros.conta_sobras_id` → `plano_contas` (Contábil e controladoria); `est_parametros.conta_transito_id` → `plano_contas` (Contábil e controladoria); `log_rotas.transportadora_id` → `parceiros` (Cadastros); `log_transportadoras.parceiro_id` → `parceiros` (Cadastros).

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `est_agenda_doca_v10` | `fornecedor_id` | `parceiros` | Cadastros |
| `est_agenda_doca_v10` | `ordem_id` | `ordens_compra` | Compras e portal do solicitante |
| `est_ajuste_itens` | `conta_contabil_id` | `plano_contas` | Contábil e controladoria |
| `est_ajuste_itens` | `produto_id` | `produtos` | Cadastros |
| `est_amostras_v10` | `produto_id` | `produtos` | Cadastros |
| `est_conferencia_bipagens_v10` | `produto_id` | `produtos` | Cadastros |
| `est_conferencia_itens` | `produto_id` | `produtos` | Cadastros |
| `est_consignacao_config` | `tipo_compra_id` | `tipos_movimento` | Movimentos (pedidos e notas de venda e compra) |
| `est_consignacao_config` | `tipo_devolucao_id` | `tipos_movimento` | Movimentos (pedidos e notas de venda e compra) |
| `est_consignacao_config` | `tipo_entrada_id` | `tipos_movimento` | Movimentos (pedidos e notas de venda e compra) |
| `est_consignacao_config` | `tipo_remessa_id` | `tipos_movimento` | Movimentos (pedidos e notas de venda e compra) |
| `est_consignacao_config` | `tipo_retorno_id` | `tipos_movimento` | Movimentos (pedidos e notas de venda e compra) |
| `est_consignacao_config` | `tipo_venda_id` | `tipos_movimento` | Movimentos (pedidos e notas de venda e compra) |
| `est_consignacao_eventos` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `est_consignacao_itens` | `produto_id` | `produtos` | Cadastros |
| `est_consignacoes` | `condicao_pagamento_id` | `condicoes_pagamento` | Cadastros |
| `est_consignacoes` | `parceiro_id` | `parceiros` | Cadastros |
| `est_enderecos` | `produto_fixo_id` | `produtos` | Cadastros |
| `est_entrada_linhas` | `produto_id` | `produtos` | Cadastros |
| `est_entradas` | `fornecedor_id` | `parceiros` | Cadastros |
| `est_entradas_previstas_v10` | `aviso_id` | `ptl_avisos_embarque` | Compras e portal do solicitante |
| `est_entradas_previstas_v10` | `ordem_id` | `ordens_compra` | Compras e portal do solicitante |
| `est_expedicoes` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `est_expedicoes` | `transportadora_id` | `parceiros` | Cadastros |
| `est_inspecoes_retorno` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `est_inspecoes_retorno` | `parceiro_id` | `parceiros` | Cadastros |
| `est_inspecoes_retorno` | `produto_id` | `produtos` | Cadastros |
| `est_inventario_itens` | `produto_id` | `produtos` | Cadastros |
| `est_lotes` | `fornecedor_id` | `parceiros` | Cadastros |
| `est_lotes` | `produto_id` | `produtos` | Cadastros |
| `est_parametros` | `conta_consumo_id` | `plano_contas` | Contábil e controladoria |
| `est_parametros` | `conta_estoque_id` | `plano_contas` | Contábil e controladoria |
| `est_parametros` | `conta_perdas_id` | `plano_contas` | Contábil e controladoria |
| `est_parametros` | `conta_reavaliacao_id` | `plano_contas` | Contábil e controladoria |
| `est_parametros` | `conta_sobras_id` | `plano_contas` | Contábil e controladoria |
| `est_parametros` | `conta_transito_id` | `plano_contas` | Contábil e controladoria |
| `est_posicoes` | `produto_id` | `produtos` | Cadastros |
| `est_produtos_wms` | `produto_id` | `produtos` | Cadastros |
| `est_rastreio` | `parceiro_id` | `parceiros` | Cadastros |
| `est_rastreio` | `produto_id` | `produtos` | Cadastros |
| `est_reavaliacoes` | `conta_contrapartida_id` | `plano_contas` | Contábil e controladoria |
| `est_reavaliacoes` | `produto_id` | `produtos` | Cadastros |
| `est_reposicao_parametros` | `produto_id` | `produtos` | Cadastros |
| `est_reposicao_sugestoes` | `produto_id` | `produtos` | Cadastros |
| `est_reposicao_sugestoes` | `requisicao_id` | `requisicoes` | Compras e portal do solicitante |
| `est_requisicao_linhas` | `produto_id` | `produtos` | Cadastros |
| `est_requisicoes` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `est_requisicoes` | `conta_despesa_id` | `plano_contas` | Contábil e controladoria |
| `est_reserva_itens` | `produto_id` | `produtos` | Cadastros |
| `est_reservas` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `est_reservas` | `parceiro_id` | `parceiros` | Cadastros |
| `est_separacao_linhas` | `produto_id` | `produtos` | Cadastros |
| `est_separacoes` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `est_separacoes` | `parceiro_id` | `parceiros` | Cadastros |
| `est_series` | `cliente_id` | `parceiros` | Cadastros |
| `est_series` | `fornecedor_id` | `parceiros` | Cadastros |
| `est_series` | `produto_id` | `produtos` | Cadastros |
| `est_transferencia_itens` | `produto_id` | `produtos` | Cadastros |
| `est_transferencias` | `transportadora_id` | `parceiros` | Cadastros |
| `est_volume_itens` | `produto_id` | `produtos` | Cadastros |
| `kardex` | `produto_id` | `produtos` | Cadastros |
| `log_agendamentos` | `ambiente_id` | `eng_ambientes` | Engenharia (projetos executivos e obras) |
| `log_agendamentos` | `contrato_id` | `eng_contratos` | Engenharia (projetos executivos e obras) |
| `log_agendamentos` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `log_agendamentos` | `parceiro_id` | `parceiros` | Cadastros |
| `log_consolidacao_itens` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `log_consolidacao_itens` | `movimento_item_id` | `movimento_itens` | Movimentos (pedidos e notas de venda e compra) |
| `log_consolidacao_itens` | `produto_id` | `produtos` | Cadastros |
| `log_container_cargas` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `log_container_cargas` | `ordem_compra_id` | `ordens_compra` | Compras e portal do solicitante |
| `log_container_cargas` | `produto_id` | `produtos` | Cadastros |
| `log_containers` | `fornecedor_id` | `parceiros` | Cadastros |
| `log_contratacoes` | `pedido_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `log_contratacoes` | `transportadora_id` | `parceiros` | Cadastros |
| `log_cotacoes` | `transportadora_id` | `parceiros` | Cadastros |
| `log_custo_rateios` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `log_custos` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `log_custos` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `log_custos` | `titulo_id` | `titulos` | Financeiro, tesouraria e cobrança |
| `log_custos` | `transportadora_id` | `parceiros` | Cadastros |
| `log_entrega_itens` | `movimento_item_id` | `movimento_itens` | Movimentos (pedidos e notas de venda e compra) |
| `log_entrega_itens` | `produto_id` | `produtos` | Cadastros |
| `log_ocorrencias` | `titulo_id` | `titulos` | Financeiro, tesouraria e cobrança |
| `log_ocorrencias` | `transportadora_id` | `parceiros` | Cadastros |
| `log_ordens` | `cte_id` | `fis_cte` | Fiscal |
| `log_ordens` | `mdfe_id` | `fis_mdfe` | Fiscal |
| `log_ordens` | `transportadora_id` | `parceiros` | Cadastros |
| `log_paradas` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `log_paradas` | `parceiro_id` | `parceiros` | Cadastros |
| `log_romaneios` | `transportadora_id` | `parceiros` | Cadastros |
| `log_rotas` | `transportadora_id` | `parceiros` | Cadastros |
| `log_roteiro_paradas` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `log_roteiro_paradas` | `parceiro_id` | `parceiros` | Cadastros |
| `log_tabelas_frete` | `transportadora_id` | `parceiros` | Cadastros |
| `log_transportadoras` | `parceiro_id` | `parceiros` | Cadastros |
| `log_volumes` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `saldos_estoque` | `produto_id` | `produtos` | Cadastros |
| `cmp_compartilhada_itens` | `local_id` | `locais_estoque` | Compras e portal do solicitante (entra) |
| `cmp_devolucoes` | `local_id` | `locais_estoque` | Compras e portal do solicitante (entra) |
| `cmp_recebimentos` | `local_id` | `locais_estoque` | Compras e portal do solicitante (entra) |
| `crm_reservas` | `local_id` | `locais_estoque` | Comercial, CRM e serviços (entra) |
| `crm_separacoes` | `local_id` | `locais_estoque` | Comercial, CRM e serviços (entra) |
| `int_promessas` | `local_id` | `locais_estoque` | Inteligência (compromissos, riscos e promessas) (entra) |
| `man_consumos` | `local_id` | `locais_estoque` | Manutenção e facilities (entra) |
| `man_consumos` | `lote_id` | `est_lotes` | Manutenção e facilities (entra) |
| `man_ordem_pecas` | `local_id` | `locais_estoque` | Manutenção e facilities (entra) |
| `man_pecas` | `local_id` | `locais_estoque` | Manutenção e facilities (entra) |
| `movimentos` | `local_destino_id` | `locais_estoque` | Movimentos (pedidos e notas de venda e compra) (entra) |
| `movimentos` | `local_id` | `locais_estoque` | Movimentos (pedidos e notas de venda e compra) (entra) |
| `ordens_compra` | `local_id` | `locais_estoque` | Compras e portal do solicitante (entra) |
| `pat_aquisicoes` | `local_id` | `locais_estoque` | Patrimônio (entra) |
| `por_solicitacoes` | `local_entrega_id` | `locais_estoque` | Compras e portal do solicitante (entra) |
| `prd_apontamento_consumos` | `lote_id` | `est_lotes` | Produção e MRP (entra) |
| `prd_entradas` | `local_id` | `locais_estoque` | Produção e MRP (entra) |
| `prd_entradas` | `lote_id` | `est_lotes` | Produção e MRP (entra) |
| `prd_mps` | `local_id` | `locais_estoque` | Produção e MRP (entra) |
| `prd_mrp` | `local_id` | `locais_estoque` | Produção e MRP (entra) |
| `prd_ordem_componentes` | `lote_id` | `est_lotes` | Produção e MRP (entra) |
| `prd_ordens` | `local_destino_id` | `locais_estoque` | Produção e MRP (entra) |
| `prd_ordens` | `local_origem_id` | `locais_estoque` | Produção e MRP (entra) |
| `prd_ordens` | `reserva_id` | `est_reservas` | Produção e MRP (entra) |
| `prd_requisicao_itens` | `lote_id` | `est_lotes` | Produção e MRP (entra) |
| `prd_requisicoes` | `local_id` | `locais_estoque` | Produção e MRP (entra) |
| `prd_retrabalhos` | `local_id` | `locais_estoque` | Produção e MRP (entra) |
| `prj_consumos` | `local_id` | `locais_estoque` | Projetos e obras (entra) |
| `prj_projetos` | `local_estoque_id` | `locais_estoque` | Projetos e obras (entra) |
| `qua_inspecoes` | `local_id` | `locais_estoque` | Qualidade (entra) |
| `qua_inspecoes` | `lote_id` | `est_lotes` | Qualidade (entra) |
| `qua_nao_conformidades` | `lote_id` | `est_lotes` | Qualidade (entra) |
| `qua_nc_itens` | `lote_id` | `est_lotes` | Qualidade (entra) |
| `qua_quarentena_itens` | `lote_id` | `est_lotes` | Qualidade (entra) |
| `qua_reclamacoes` | `lote_id` | `est_lotes` | Qualidade (entra) |
| `srv_ordens` | `local_id` | `locais_estoque` | Comercial, CRM e serviços (entra) |
| `srv_os_material_lotes` | `lote_id` | `est_lotes` | Comercial, CRM e serviços (entra) |
| `srv_tecnicos` | `local_id` | `locais_estoque` | Comercial, CRM e serviços (entra) |

## Dicionário das tabelas

### est_agenda_doca_v10

Est agenda doca v10

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `doca` | VARCHAR(20) | sim | · índice |  | Doca |
| `inicio` | DATETIME | sim | · índice |  | Início |
| `fim` | DATETIME | sim |  |  | Fim |
| `fornecedor_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Fornecedor (parceiros.id) |
| `ordem_id` | INTEGER | não | FK → `ordens_compra.id` · índice |  | Ordem → ordens_compra.id |
| `status` | VARCHAR(10) | sim | · índice | AGENDADA | Situação |
| `chegada_em` | DATETIME | não |  |  | Chegada em |
| `observacao` | VARCHAR(200) | não |  |  | Observação |
| `criado_por` | INTEGER | não | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_ajuste_itens

Est ajuste itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ajuste_id` | INTEGER | sim | FK → `est_ajustes.id` (ao excluir: CASCADE) · índice |  | Ajuste → est_ajustes.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` |  | Lote → est_lotes.id |
| `endereco_id` | INTEGER | não | FK → `est_enderecos.id` |  | Endereço → est_enderecos.id |
| `qtd_sistema` | NUMERIC(15, 4) | sim |  |  | Qtd sistema |
| `qtd_aceita` | NUMERIC(15, 4) | sim |  |  | Qtd aceita |
| `diferenca` | NUMERIC(15, 4) | sim |  |  | Diferenca |
| `custo_unitario` | NUMERIC(15, 4) | sim |  | 0 | Custo unitário |
| `valor` | NUMERIC(15, 2) | sim |  | 0 | Valor |
| `conta_contabil_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta contábil → plano_contas.id |

### est_ajustes

Ajuste de inventário:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `inventario_id` | INTEGER | não | FK → `est_inventarios.id` |  | Inventario → est_inventarios.id |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `competencia_contabil` | DATE | sim |  |  | Competencia contábil |
| `motivo` | VARCHAR(255) | sim |  |  | Motivo |
| `status` | VARCHAR(12) | sim | · índice | RASCUNHO | Situação |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id. RASCUNHO / EM_APROVACAO / APROVADO / REJEITADO |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `parecer` | VARCHAR(255) | não |  |  | Parecer |
| `valor_total` | NUMERIC(15, 2) | sim |  | 0 | Valor total |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_amostras_v10

Est amostras v10

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` |  | Lote → est_lotes.id |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `reserva_id` | INTEGER | não | FK → `est_reservas.id` |  | Reserva → est_reservas.id |
| `responsavel` | VARCHAR(80) | sim |  |  | Responsável |
| `devolucao_prevista` | DATE | não |  |  | Devolucao prevista |
| `status` | VARCHAR(10) | sim | · índice | EMPRESTADA | Situação. EMPRESTADA / DEVOLVIDA |
| `devolvida_em` | DATETIME | não |  |  | Devolvida em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_conferencia_bipagens_v10

Est conferencia bipagens v10

Únicas em conjunto: (conferencia_id, volume)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `conferencia_id` | INTEGER | sim | FK → `est_conferencias.id` (ao excluir: CASCADE) · índice |  | Conferencia → est_conferencias.id |
| `item_id` | INTEGER | sim | FK → `est_conferencia_itens.id` (ao excluir: CASCADE) · índice |  | Item → est_conferencia_itens.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `volume` | VARCHAR(40) | não |  |  | Volume |
| `lote` | VARCHAR(40) | não |  |  | Lote |
| `quantidade` | NUMERIC(15, 4) | sim |  | 1 | Quantidade |
| `operador_id` | INTEGER | sim | FK → `usuarios.id` |  | Operador → usuarios.id |
| `consumida` | BOOLEAN | sim |  | False | Consumida |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_conferencia_contagens

Est conferencia contagens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `item_id` | INTEGER | sim | FK → `est_conferencia_itens.id` (ao excluir: CASCADE) · índice |  | Item → est_conferencia_itens.id |
| `operador_id` | INTEGER | sim | FK → `usuarios.id` |  | Operador → usuarios.id |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `data` | DATETIME | sim |  | now | Data |
| `foto` | VARCHAR(255) | não |  |  | Foto |

### est_conferencia_itens

Est conferencia itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `conferencia_id` | INTEGER | sim | FK → `est_conferencias.id` (ao excluir: CASCADE) · índice |  | Conferencia → est_conferencias.id |
| `documento_item_id` | INTEGER | não |  |  | Documento item |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `qtd_documental` | NUMERIC(15, 4) | sim |  |  | Qtd documental |
| `qtd_contada` | NUMERIC(15, 4) | não |  |  | Qtd contada |
| `lote_documental` | VARCHAR(40) | não |  |  | Lote documental |
| `lote_verificado` | VARCHAR(40) | não |  |  | Lote verificado |
| `serie_verificada` | TEXT | não |  |  | Serie verificada |
| `dano_identificado` | VARCHAR(255) | não |  |  | Dano identificado |
| `status` | VARCHAR(12) | sim |  | PENDENTE | Situação. PENDENTE / OK / RECONTAGEM / DIVERGENTE |

### est_conferencias

Conferência física cega de um documento (entrada avulsa, transferência recebida, expedição).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `documento_tipo` | VARCHAR(20) | sim |  |  | Documento tipo. ENTRADA / TRANSFERENCIA |
| `documento_id` | INTEGER | sim | · índice |  | Documento |
| `documento_ref` | VARCHAR(80) | sim |  |  | Documento ref |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `status` | VARCHAR(22) | sim | · índice | EM_CONFERENCIA | Situação |
| `justificativa` | VARCHAR(500) | não |  |  | Justificativa. EM_CONFERENCIA / CONFERIDA / DIVERGENTE / ACEITA_COM_DIVERGENCIA / CANCELADA |
| `comprovante` | VARCHAR(255) | não |  |  | Comprovante |
| `finalizada_em` | DATETIME | não |  |  | Finalizada em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_consignacao_config

Tipos de movimento de cada operação, por coligada.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK UK → `coligadas.id` |  | Empresa (coligadas.id) |
| `tipo_remessa_id` | INTEGER | não | FK → `tipos_movimento.id` |  | Tipo remessa → tipos_movimento.id. 5917/6917 |
| `tipo_retorno_id` | INTEGER | não | FK → `tipos_movimento.id` |  | Tipo retorno → tipos_movimento.id. 1918/2918 |
| `tipo_venda_id` | INTEGER | não | FK → `tipos_movimento.id` |  | Tipo venda → tipos_movimento.id. 5114/6114 |
| `tipo_entrada_id` | INTEGER | não | FK → `tipos_movimento.id` |  | Tipo entrada → tipos_movimento.id. 1917/2917 |
| `tipo_devolucao_id` | INTEGER | não | FK → `tipos_movimento.id` |  | Tipo devolucao → tipos_movimento.id. 5918/6918 |
| `tipo_compra_id` | INTEGER | não | FK → `tipos_movimento.id` |  | Tipo compra → tipos_movimento.id. 1113/2113 |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_consignacao_eventos

Cada operação com a quantidade e o documento fiscal (movimento) que a acompanhou.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `consignacao_id` | INTEGER | sim | FK → `est_consignacoes.id` (ao excluir: CASCADE) · índice |  | Consignacao → est_consignacoes.id |
| `item_id` | INTEGER | não | FK → `est_consignacao_itens.id` |  | Item → est_consignacao_itens.id |
| `operacao` | VARCHAR(10) | sim |  |  | Operação. REMESSA / RETORNO / VENDA / ENTRADA / DEVOLUCAO / COMPRA / CONSUMO |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `valor` | NUMERIC(15, 2) | sim |  | 0 | Valor |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` |  | Movimento (movimentos.id) |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `em` | DATETIME | sim |  |  | Em |
| `observacao` | VARCHAR(255) | não |  |  | Observação |

### est_consignacao_itens

Est consignacao itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `consignacao_id` | INTEGER | sim | FK → `est_consignacoes.id` (ao excluir: CASCADE) · índice |  | Consignacao → est_consignacoes.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade. remetida (enviada) ou recebida |
| `preco_unitario` | NUMERIC(15, 4) | sim |  |  | Preço unitário. valor da consignação |
| `custo_unitario` | NUMERIC(15, 4) | sim |  | 0 | Custo unitário. enviada: custo na remessa |
| `quantidade_devolvida` | NUMERIC(15, 4) | sim |  | 0 | Quantidade devolvida. retorno/devolução |
| `quantidade_faturada` | NUMERIC(15, 4) | sim |  | 0 | Quantidade faturada. vendida/usada/comprada |

### est_consignacoes

Est consignacoes

Únicas em conjunto: (filial_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `tipo` | VARCHAR(8) | sim |  |  | Tipo. ENVIADA / RECEBIDA |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id). ENVIADA: local de onde sai o nosso estoque; RECEBIDA: onde o material do terceiro fica guardado |
| `status` | VARCHAR(10) | sim | · índice | ABERTA | Situação. ABERTA / ENCERRADA |
| `data` | DATE | sim |  |  | Data |
| `prazo` | DATE | não |  |  | Prazo. prazo combinado para acerto/retorno |
| `condicao_pagamento_id` | INTEGER | não | FK → `condicoes_pagamento.id` |  | Condição pagamento → condicoes_pagamento.id |
| `observacao` | VARCHAR(500) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_criterios_inspecao

Est criterios inspeção

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `plano_id` | INTEGER | sim | FK → `est_planos_inspecao.id` (ao excluir: CASCADE) · índice |  | Plano → est_planos_inspecao.id |
| `criterio` | VARCHAR(80) | sim |  |  | Criterio |
| `unidade` | VARCHAR(10) | não |  |  | Unidade |
| `minimo` | NUMERIC(15, 4) | não |  |  | Mínimo |
| `maximo` | NUMERIC(15, 4) | não |  |  | Máximo |

### est_enderecos

Endereço (posição) de armazenagem:

Únicas em conjunto: (local_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` · índice |  | Local de estoque (locais_estoque.id) |
| `codigo` | VARCHAR(30) | sim |  |  | Código |
| `zona` | VARCHAR(20) | sim |  |  | Zona. depósito/zona |
| `rua` | VARCHAR(5) | sim |  |  | Rua |
| `modulo` | VARCHAR(5) | sim |  |  | Modulo |
| `nivel` | VARCHAR(5) | sim |  |  | Nivel |
| `posicao` | VARCHAR(5) | sim |  |  | Posicao |
| `tipo` | VARCHAR(12) | sim |  | PULMAO | Tipo |
| `capacidade_peso` | NUMERIC(15, 4) | sim |  | 0 | Capacidade peso. kg; 0 = sem limite |
| `capacidade_volume` | NUMERIC(15, 6) | sim |  | 0 | Capacidade volume. m³; 0 = sem limite |
| `bloqueado` | BOOLEAN | sim |  | False | Bloqueado |
| `motivo_bloqueio` | VARCHAR(255) | não |  |  | Motivo bloqueio |
| `estrategia_putaway` | VARCHAR(14) | sim |  | LIVRE | Estrategia putaway. LIVRE / FIXO / MESMO_PRODUTO |
| `produto_fixo_id` | INTEGER | não | FK → `produtos.id` |  | Produto fixo → produtos.id |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `classes_permitidas` | VARCHAR(120) | não |  |  | Classes permitidas. V10 AUT-022: "FRAGIL,PESADO"; vazio = qualquer |
| `sequencia_rota` | INTEGER | não |  |  | Sequencia rota. V10 EST-02: ordem na rota de coleta/armazenagem |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_ensaios

Est ensaios

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `inspecao_id` | INTEGER | sim | FK → `est_inspecoes.id` (ao excluir: CASCADE) · índice |  | Inspeção → est_inspecoes.id |
| `criterio` | VARCHAR(80) | sim |  |  | Criterio |
| `minimo` | NUMERIC(15, 4) | não |  |  | Mínimo |
| `maximo` | NUMERIC(15, 4) | não |  |  | Máximo |
| `valor_medido` | NUMERIC(15, 4) | não |  |  | Valor medido |
| `resultado` | VARCHAR(4) | não |  |  | Resultado. OK / NOK |

### est_entrada_linhas

Est entrada linhas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `entrada_id` | INTEGER | sim | FK → `est_entradas.id` (ao excluir: CASCADE) · índice |  | Entrada → est_entradas.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `recebimento_item_id` | INTEGER | não |  |  | Recebimento item. cmp_recebimento_itens |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `custo_unitario` | NUMERIC(15, 4) | sim |  | 0 | Custo unitário |
| `lote` | VARCHAR(40) | não |  |  | Lote |
| `data_fabricacao` | DATE | não |  |  | Data fabricacao |
| `data_validade` | DATE | não |  |  | Data validade |
| `series` | TEXT | não |  |  | Series. uma por linha |
| `endereco_id` | INTEGER | não | FK → `est_enderecos.id` |  | Endereço → est_enderecos.id |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` |  | Lote → est_lotes.id |

### est_entrada_prevista_volumes_v10

Est entrada prevista volumes v10

Únicas em conjunto: (entrada_id, identificador)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `entrada_id` | INTEGER | sim | FK → `est_entradas_previstas_v10.id` (ao excluir: CASCADE) · índice |  | Entrada → est_entradas_previstas_v10.id |
| `identificador` | VARCHAR(40) | sim |  |  | Identificador |
| `conteudo` | VARCHAR(200) | não |  |  | Conteudo |
| `recebido` | BOOLEAN | sim |  | False | Recebido |
| `recebido_por` | INTEGER | não | FK → `usuarios.id` |  | Recebido por → usuarios.id |

### est_entradas

Entrada de materiais:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `tipo_entrada` | VARCHAR(20) | sim |  |  | Tipo entrada |
| `fornecedor_id` | INTEGER | não | FK → `parceiros.id` |  | Fornecedor (parceiros.id). RECEBIMENTO_COMPRA / AVULSA / BONIFICACAO / DEVOLUCAO_INTERNA |
| `recebimento_id` | INTEGER | não | · índice |  | Recebimento. recebimento de compras: uma armazenagem ativa |
| `documento_origem` | VARCHAR(60) | não |  |  | Documento origem |
| `data` | DATE | sim |  |  | Data |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `status` | VARCHAR(14) | sim | · índice | RASCUNHO | Situação |
| `conferencia_id` | INTEGER | não | FK → `est_conferencias.id` |  | Conferencia → est_conferencias.id. RASCUNHO / EM_CONFERENCIA / CONFERIDA / ARMAZENADA / CANCELADA / ESTORNADA |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `anexos` | VARCHAR(500) | não |  |  | Anexos |
| `observacao` | VARCHAR(500) | não |  |  | Observação |
| `armazenada_em` | DATETIME | não |  |  | Armazenada em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_entradas_previstas_v10

Est entradas previstas v10

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `aviso_id` | INTEGER | sim | FK UK → `ptl_avisos_embarque.id` |  | Aviso → ptl_avisos_embarque.id |
| `ordem_id` | INTEGER | sim | FK → `ordens_compra.id` · índice |  | Ordem → ordens_compra.id |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `previsao` | VARCHAR(10) | não |  |  | Previsão |
| `status` | VARCHAR(12) | sim | · índice | PREVISTA | Situação. PREVISTA / CONFERIDA / DIVERGENTE |
| `volumes_esperados` | INTEGER | sim |  | 0 | Volumes esperados |
| `fechada_em` | DATETIME | não |  |  | Fechada em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_eventos

Trilha dos documentos do estoque (linha do tempo e auditoria das ações de estado).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `documento_tipo` | VARCHAR(20) | sim | · índice |  | Documento tipo |
| `documento_id` | INTEGER | sim | · índice |  | Documento |
| `filial_id` | INTEGER | não | FK → `filiais.id` |  | Filial (filiais.id) |
| `acao` | VARCHAR(40) | sim |  |  | Acao |
| `descricao` | VARCHAR(500) | sim |  |  | Descrição |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `data_hora` | DATETIME | sim | · índice | now | Data hora |

### est_eventos_serie

Est eventos serie

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `serie_id` | INTEGER | sim | FK → `est_series.id` (ao excluir: CASCADE) · índice |  | Serie → est_series.id |
| `evento` | VARCHAR(30) | sim |  |  | Evento |
| `documento` | VARCHAR(60) | não |  |  | Documento |
| `data` | DATETIME | sim |  | now | Data |
| `local_id` | INTEGER | não | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |

### est_expedicao_ocorrencias

Est expedicao ocorrencias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `expedicao_id` | INTEGER | sim | FK → `est_expedicoes.id` (ao excluir: CASCADE) · índice |  | Expedicao → est_expedicoes.id |
| `data` | DATETIME | sim |  | now | Data |
| `tipo` | VARCHAR(14) | sim |  |  | Tipo. COLETA / EM_TRANSITO / TENTATIVA / AVARIA / ENTREGUE / DEVOLVIDO |
| `descricao` | VARCHAR(255) | sim |  |  | Descrição |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |

### est_expedicao_volumes

Est expedicao volumes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `expedicao_id` | INTEGER | sim | FK → `est_expedicoes.id` (ao excluir: CASCADE) · índice |  | Expedicao → est_expedicoes.id |
| `id_volume` | VARCHAR(30) | sim |  |  | Id volume |
| `tipo_caixa` | VARCHAR(30) | sim |  |  | Tipo caixa |
| `peso` | NUMERIC(15, 4) | sim |  |  | Peso |
| `altura` | NUMERIC(10, 2) | sim |  |  | Altura. cm |
| `largura` | NUMERIC(10, 2) | sim |  |  | Largura |
| `comprimento` | NUMERIC(10, 2) | sim |  |  | Comprimento |

### est_expedicoes

Packing e expedição: volumes conferidos, romaneio, etiqueta, transportadora, ocorrências e entrega.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `separacao_id` | INTEGER | sim | FK UK → `est_separacoes.id` |  | Separacao → est_separacoes.id |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` |  | Movimento (movimentos.id) |
| `romaneio` | VARCHAR(20) | não |  |  | Romaneio |
| `embalagem` | VARCHAR(60) | não |  |  | Embalagem |
| `transportadora_id` | INTEGER | não | FK → `parceiros.id` |  | Transportadora → parceiros.id |
| `etiqueta_transporte` | VARCHAR(40) | não |  |  | Etiqueta transporte |
| `codigo_rastreio` | VARCHAR(40) | não |  |  | Código rastreio |
| `rota_id` | INTEGER | não | FK → `log_rotas.id` |  | Rota → log_rotas.id |
| `previsao_entrega` | DATE | não |  |  | Previsão entrega |
| `peso_bruto` | NUMERIC(15, 4) | sim |  | 0 | Peso bruto |
| `peso_liquido` | NUMERIC(15, 4) | sim |  | 0 | Peso líquido |
| `cubagem` | NUMERIC(15, 6) | sim |  | 0 | Cubagem. m³ |
| `comprovante_conferencia` | VARCHAR(255) | não |  |  | Comprovante conferencia |
| `status` | VARCHAR(12) | sim | · índice | EM_PACKING | Situação |
| `expedida_em` | DATETIME | não |  |  | Expedida em. EM_PACKING / FECHADA / EXPEDIDA / ENTREGUE / CANCELADA |
| `entregue_em` | DATETIME | não |  |  | Entregue em |
| `recebedor` | VARCHAR(80) | não |  |  | Recebedor |
| `comprovante_entrega` | VARCHAR(255) | não |  |  | Comprovante entrega |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_inspecoes

Inspeção de recebimento:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `plano_id` | INTEGER | não | FK → `est_planos_inspecao.id` |  | Plano → est_planos_inspecao.id |
| `lote_id` | INTEGER | sim | FK → `est_lotes.id` · índice |  | Lote → est_lotes.id |
| `entrada_id` | INTEGER | não | FK → `est_entradas.id` |  | Entrada → est_entradas.id |
| `recebimento_ref` | VARCHAR(60) | não |  |  | Recebimento ref |
| `quantidade_lote` | NUMERIC(15, 4) | sim |  | 0 | Quantidade lote |
| `amostra` | NUMERIC(15, 4) | sim |  | 0 | Amostra |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `status` | VARCHAR(20) | sim | · índice | PENDENTE | Situação |
| `nao_conformidade` | VARCHAR(500) | não |  |  | Nao conformidade. PENDENTE / EM_ANALISE / LIBERADA / LIBERADA_COM_DESVIO / REJEITADA |
| `resultado_medicao` | VARCHAR(10) | não |  |  | Resultado medicao. APROVADO / REPROVADO |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `decidido_por` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_inspecoes_retorno

Est inspecoes retorno

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` · índice |  | Local de estoque (locais_estoque.id) |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `movimento_id` | INTEGER | sim | FK → `movimentos.id` · índice |  | Movimento (movimentos.id) |
| `parceiro_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `motivo_devolucao` | TEXT | não |  |  | Motivo devolucao |
| `estado` | VARCHAR(10) | sim |  | PENDENTE | Situação no fluxo. PENDENTE / LIBERADO / BAIXADO |
| `laudo` | TEXT | não |  |  | Laudo |
| `inspetor_id` | INTEGER | não | FK → `usuarios.id` |  | Inspetor → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### est_inventario_ciclico_v10

Est inventario ciclico v10

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK UK → `filiais.id` |  | Filial (filiais.id) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `ativo` | BOOLEAN | sim |  | False | Ativo (sim/não) |
| `itens` | INTEGER | sim |  | 20 | Itens |
| `dias_sem_recontar` | INTEGER | sim |  | 30 | Dias sem recontar |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_inventario_itens

Est inventario itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `inventario_id` | INTEGER | sim | FK → `est_inventarios.id` (ao excluir: CASCADE) · índice |  | Inventario → est_inventarios.id |
| `endereco_id` | INTEGER | não | FK → `est_enderecos.id` |  | Endereço → est_enderecos.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` |  | Lote → est_lotes.id |
| `qtd_sistema` | NUMERIC(15, 4) | sim |  |  | Qtd sistema. congelada no início da contagem |
| `contagem_1` | NUMERIC(15, 4) | não |  |  | Contagem 1 |
| `operador_1_id` | INTEGER | não | FK → `usuarios.id` |  | Operador 1 → usuarios.id |
| `contagem_2` | NUMERIC(15, 4) | não |  |  | Contagem 2 |
| `operador_2_id` | INTEGER | não | FK → `usuarios.id` |  | Operador 2 → usuarios.id |
| `requer_recontagem` | BOOLEAN | sim |  | False | Requer recontagem |
| `qtd_final` | NUMERIC(15, 4) | não |  |  | Qtd final |

### est_inventarios

Inventário geral ou rotativo:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `tipo` | VARCHAR(10) | sim |  | ROTATIVO | Tipo. GERAL / ROTATIVO |
| `plano_contagem` | VARCHAR(120) | sim |  |  | Plano contagem |
| `data` | DATE | sim |  |  | Data |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `areas_incluidas` | VARCHAR(200) | não |  |  | Areas incluidas. zonas separadas por vírgula |
| `produtos_incluidos` | VARCHAR(500) | não |  |  | Produtos incluidos. ids separados por vírgula (rotativo) |
| `tolerancia_percentual` | NUMERIC(5, 2) | sim |  | 2 | Tolerancia percentual |
| `status` | VARCHAR(14) | sim | · índice | ABERTO | Situação |
| `ajuste_id` | INTEGER | não |  |  | Ajuste. ABERTO / EM_CONTAGEM / EM_RECONTAGEM / CONTADO / AJUSTADO / CANCELADO |
| `acuracidade` | NUMERIC(7, 2) | não |  |  | Acuracidade |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_lotes

Lotes de produtos (validade, fornecedor e situação).

Únicas em conjunto: (produto_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `numero` | VARCHAR(40) | sim |  |  | Número do lote |
| `data_fabricacao` | DATE | não |  |  | Data de fabricação |
| `data_validade` | DATE | não | · índice |  | Data de validade |
| `fornecedor_id` | INTEGER | não | FK → `parceiros.id` |  | Fornecedor (parceiros.id) |
| `nf_origem` | VARCHAR(20) | não |  |  | Nf origem |
| `recebimento_id` | INTEGER | não |  |  | Recebimento. recebimento de compras (cmp_recebimentos) |
| `documento_origem` | VARCHAR(60) | não |  |  | Documento origem |
| `controle_qualidade` | BOOLEAN | sim |  | False | Controle qualidade |
| `status` | VARCHAR(12) | sim | · índice | LIBERADO | LIBERADO, QUARENTENA, BLOQUEADO ou REJEITADO |
| `motivo_bloqueio` | VARCHAR(255) | não |  |  | Motivo bloqueio. LIBERADO / QUARENTENA / BLOQUEADO / REJEITADO |
| `tonalidade` | VARCHAR(20) | não |  |  | Tonalidade. V10 EST-05 |
| `calibre` | VARCHAR(20) | não |  |  | Calibre. V10 EST-05 |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_onda_separacoes_v10

Est onda separacoes v10

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `onda_id` | INTEGER | sim | FK → `est_ondas_v10.id` (ao excluir: CASCADE) · índice |  | Onda → est_ondas_v10.id |
| `separacao_id` | INTEGER | sim | FK UK → `est_separacoes.id` |  | Separacao → est_separacoes.id |

### est_onda_tarefas_v10

Est onda tarefas v10

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `onda_id` | INTEGER | sim | FK → `est_ondas_v10.id` (ao excluir: CASCADE) · índice |  | Onda → est_ondas_v10.id |
| `linha_id` | INTEGER | sim | FK UK → `est_separacao_linhas.id` |  | Linha → est_separacao_linhas.id |
| `operador_id` | INTEGER | não | FK → `usuarios.id` · índice |  | Operador → usuarios.id |
| `ordem` | INTEGER | sim |  | 0 | Ordem |
| `status` | VARCHAR(10) | sim |  | PENDENTE | Situação. PENDENTE / COLETADA |

### est_ondas_v10

Est ondas v10

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `rota` | VARCHAR(60) | sim |  |  | Rota |
| `data_entrega` | DATE | sim |  |  | Data entrega |
| `prioridade` | INTEGER | sim |  | 3 | Prioridade |
| `status` | VARCHAR(12) | sim | · índice | ABERTA | Situação. ABERTA / DISTRIBUIDA |
| `fora` | VARCHAR(1000) | não |  |  | Fora. pedidos que ficaram fora e por quê |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_parametros

Parâmetros do estoque por coligada:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `coligada_id` | INTEGER | sim | PK FK → `coligadas.id` |  | Empresa (coligadas.id) |
| `conta_estoque_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta estoque → plano_contas.id |
| `conta_perdas_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta perdas → plano_contas.id |
| `conta_sobras_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta sobras → plano_contas.id |
| `conta_transito_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta transito → plano_contas.id |
| `conta_reavaliacao_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta reavaliacao → plano_contas.id |
| `conta_consumo_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta consumo → plano_contas.id |
| `tolerancia_inventario` | NUMERIC(5, 2) | sim |  | 2 | Tolerancia inventario. % que dispara recontagem |
| `dias_alerta_validade` | INTEGER | sim |  | 30 | Dias alerta validade |
| `dias_reserva_padrao` | INTEGER | sim |  | 7 | Dias reserva padrao |

### est_planos_inspecao

Est planos inspeção

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `amostra_percentual` | NUMERIC(5, 2) | sim |  | 10 | Amostra percentual |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_posicoes

Saldo por endereço e lote dentro de um local.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` · índice |  | Local de estoque (locais_estoque.id) |
| `endereco_id` | INTEGER | não | FK → `est_enderecos.id` · índice |  | Endereço → est_enderecos.id |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` · índice |  | Lote → est_lotes.id |
| `quantidade` | NUMERIC(15, 4) | sim |  | 0 | Quantidade |

### est_produtos_wms

Controles de WMS do produto (rastreabilidade, inspeção, volume e garantia).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `produto_id` | INTEGER | sim | PK FK → `produtos.id` |  | Produto (produtos.id) |
| `controla_lote` | BOOLEAN | sim |  | False | Controla lote |
| `controla_validade` | BOOLEAN | sim |  | False | Controla validade |
| `controla_serie` | BOOLEAN | sim |  | False | Controla serie |
| `exige_inspecao` | BOOLEAN | sim |  | False | Exige inspeção. entrada vai para quarentena |
| `plano_inspecao_id` | INTEGER | não | FK → `est_planos_inspecao.id` |  | Plano inspeção → est_planos_inspecao.id |
| `volume_unitario` | NUMERIC(15, 6) | sim |  | 0 | Volume unitário. m³ por unidade |
| `dias_garantia` | INTEGER | sim |  | 0 | Dias garantia |
| `classe_armazenagem` | VARCHAR(20) | não |  |  | Classe armazenagem. V10 AUT-022: FRAGIL, PESADO, QUIMICO... |

### est_rastreio

Cada movimento de posição (lote/endereço/série):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `data` | DATETIME | sim | · índice | now | Data |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `endereco_id` | INTEGER | não | FK → `est_enderecos.id` |  | Endereço → est_enderecos.id |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` · índice |  | Lote → est_lotes.id |
| `serie_id` | INTEGER | não | FK → `est_series.id` · índice |  | Serie → est_series.id |
| `sentido` | VARCHAR(1) | sim |  |  | Sentido. E entrada / S saída / T transferência interna |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `documento_tipo` | VARCHAR(20) | sim | · índice |  | Documento tipo |
| `documento_id` | INTEGER | não | · índice |  | Documento |
| `documento_item` | INTEGER | não |  |  | Documento item |
| `documento_ref` | VARCHAR(80) | não |  |  | Documento ref |
| `parceiro_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `estornado` | BOOLEAN | sim |  | False | Estornado |

### est_reavaliacoes

Reavaliação do custo médio com aprovação segregada, trilha e lançamento contábil da diferença.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `metodo_custeio` | VARCHAR(20) | sim |  | MEDIO_PONDERADO | Metodo custeio |
| `quantidade` | NUMERIC(15, 4) | sim |  | 0 | Quantidade |
| `custo_medio_anterior` | NUMERIC(15, 4) | sim |  | 0 | Custo médio anterior |
| `custo_recalculado` | NUMERIC(15, 4) | sim |  |  | Custo recalculado |
| `valor_diferenca` | NUMERIC(15, 2) | sim |  | 0 | Valor diferenca |
| `conta_contrapartida_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta contrapartida → plano_contas.id |
| `competencia` | DATE | sim |  |  | Competencia |
| `motivo` | VARCHAR(255) | sim |  |  | Motivo |
| `status` | VARCHAR(12) | sim | · índice | EM_APROVACAO | Situação |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id. EM_APROVACAO / APLICADA / REJEITADA |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `parecer` | VARCHAR(255) | não |  |  | Parecer |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_reposicao_auto_v10

Est reposicao auto v10

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK UK → `filiais.id` |  | Filial (filiais.id) |
| `ativo` | BOOLEAN | sim |  | False | Ativo (sim/não) |
| `teto_valor` | NUMERIC(15, 2) | sim |  | 0 | Teto valor |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_reposicao_parametros

Política de reposição por produto e local:

Únicas em conjunto: (local_id, produto_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `estoque_minimo` | NUMERIC(15, 4) | sim |  | 0 | Estoque mínimo |
| `estoque_maximo` | NUMERIC(15, 4) | sim |  | 0 | Estoque máximo |
| `estoque_seguranca` | NUMERIC(15, 4) | sim |  | 0 | Estoque seguranca |
| `ponto_pedido` | NUMERIC(15, 4) | não |  |  | Ponto pedido. vazio = segurança + demanda no lead time |
| `lead_time_dias` | INTEGER | sim |  | 7 | Lead time dias |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_reposicao_sugestoes

Est reposicao sugestoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `parametro_id` | INTEGER | sim | FK → `est_reposicao_parametros.id` · índice |  | Parâmetro → est_reposicao_parametros.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `data` | DATE | sim |  |  | Data |
| `disponivel` | NUMERIC(15, 4) | sim |  |  | Disponivel |
| `pendente` | NUMERIC(15, 4) | sim |  |  | Pendente |
| `demanda_prevista` | NUMERIC(15, 4) | sim |  |  | Demanda prevista |
| `ponto_pedido` | NUMERIC(15, 4) | sim |  |  | Ponto pedido |
| `necessidade` | NUMERIC(15, 4) | sim |  |  | Necessidade |
| `qtd_sugerida` | NUMERIC(15, 4) | sim |  |  | Qtd sugerida |
| `status` | VARCHAR(12) | sim | · índice | PENDENTE | Situação |
| `requisicao_id` | INTEGER | não | FK → `requisicoes.id` |  | Requisição → requisicoes.id. PENDENTE / REQUISITADA / DESCARTADA |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_requisicao_linhas

Est requisição linhas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `requisicao_id` | INTEGER | sim | FK → `est_requisicoes.id` (ao excluir: CASCADE) · índice |  | Requisição → est_requisicoes.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` |  | Lote → est_lotes.id |
| `custo_unitario` | NUMERIC(15, 4) | sim |  | 0 | Custo unitário |
| `valor` | NUMERIC(15, 2) | sim |  | 0 | Valor |

### est_requisicoes

Requisição de consumo interno:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `data` | DATE | sim |  |  | Data |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `destino` | VARCHAR(80) | sim |  |  | Destino |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `conta_despesa_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta despesa → plano_contas.id. natureza da saída |
| `responsavel_retirada` | VARCHAR(80) | não |  |  | Responsável retirada |
| `ordem_producao` | VARCHAR(30) | não |  |  | Ordem produção |
| `reserva_id` | INTEGER | não | FK → `est_reservas.id` |  | Reserva → est_reservas.id |
| `status` | VARCHAR(12) | sim | · índice | RASCUNHO | Situação |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id. RASCUNHO / APROVADA / ATENDIDA / CANCELADA / ESTORNADA |
| `atendida_em` | DATETIME | não |  |  | Atendida em |
| `valor_total` | NUMERIC(15, 2) | sim |  | 0 | Valor total |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_reserva_itens

Est reserva itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `reserva_id` | INTEGER | sim | FK → `est_reservas.id` (ao excluir: CASCADE) · índice |  | Reserva → est_reservas.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` |  | Lote → est_lotes.id |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `quantidade_solicitada` | NUMERIC(15, 4) | sim |  | 0 | Quantidade solicitada |
| `quantidade_consumida` | NUMERIC(15, 4) | sim |  | 0 | Quantidade consumida |
| `data_expiracao` | DATE | não |  |  | Data expiracao |
| `status` | VARCHAR(12) | sim | · índice | ATIVA | Situação |

### est_reservas

Reserva de estoque: bloqueia o disponível até ser consumida, liberada ou expirar.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `origem_tipo` | VARCHAR(20) | sim |  | MANUAL | Origem tipo |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` · índice |  | Movimento (movimentos.id). pedido de origem |
| `documento_id` | INTEGER | não | · índice |  | Documento. documento interno de origem |
| `documento_ref` | VARCHAR(80) | não |  |  | Documento ref |
| `parceiro_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `prioridade` | INTEGER | sim |  | 3 | Prioridade. 1 (alta) a 5 (baixa) |
| `data_expiracao` | DATE | não |  |  | Data expiracao |
| `liberacao_automatica` | BOOLEAN | sim |  | True | Liberacao automatica |
| `parcial` | BOOLEAN | sim |  | False | Parcial. aceitou reservar só o disponível |
| `status` | VARCHAR(12) | sim | · índice | ATIVA | Situação |
| `motivo` | VARCHAR(255) | não |  |  | Motivo. ATIVA / ATENDIDA / LIBERADA / EXPIRADA |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `encerrada_em` | DATETIME | não |  |  | Encerrada em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_separacao_linhas

Est separacao linhas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `separacao_id` | INTEGER | sim | FK → `est_separacoes.id` (ao excluir: CASCADE) · índice |  | Separacao → est_separacoes.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `endereco_id` | INTEGER | não | FK → `est_enderecos.id` |  | Endereço → est_enderecos.id. sugerido |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` |  | Lote → est_lotes.id. sugerido (FEFO) |
| `quantidade_solicitada` | NUMERIC(15, 4) | sim |  |  | Quantidade solicitada |
| `quantidade_separada` | NUMERIC(15, 4) | sim |  | 0 | Quantidade separada |
| `endereco_coletado_id` | INTEGER | não | FK → `est_enderecos.id` |  | Endereço coletado → est_enderecos.id |
| `lote_coletado_id` | INTEGER | não | FK → `est_lotes.id` |  | Lote coletado → est_lotes.id |
| `motivo_falta` | VARCHAR(255) | não |  |  | Motivo falta |

### est_separacoes

Ordem de separação (picking) com sugestão FEFO de lote e endereço.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `origem_tipo` | VARCHAR(20) | sim |  | PEDIDO_VENDA | Origem tipo. PEDIDO_VENDA / RESERVA / MANUAL |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` · índice |  | Movimento (movimentos.id) |
| `reserva_id` | INTEGER | não | FK → `est_reservas.id` |  | Reserva → est_reservas.id |
| `documento_ref` | VARCHAR(80) | não |  |  | Documento ref |
| `parceiro_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `prioridade` | INTEGER | sim |  | 3 | Prioridade |
| `operador_id` | INTEGER | não | FK → `usuarios.id` |  | Operador → usuarios.id |
| `status` | VARCHAR(14) | sim | · índice | ABERTA | Situação |
| `inicio` | DATETIME | não |  |  | Início. ABERTA / EM_SEPARACAO / SEPARADA / EXPEDIDA / CANCELADA |
| `fim` | DATETIME | não |  |  | Fim |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_series

Est series

Únicas em conjunto: (produto_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `numero` | VARCHAR(60) | sim |  |  | Número |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` |  | Lote → est_lotes.id |
| `fornecedor_id` | INTEGER | não | FK → `parceiros.id` |  | Fornecedor (parceiros.id) |
| `nf_compra` | VARCHAR(20) | não |  |  | Nf compra |
| `cliente_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente (parceiros.id) |
| `garantia_inicio` | DATE | não |  |  | Garantia início |
| `garantia_fim` | DATE | não |  |  | Garantia fim |
| `situacao` | VARCHAR(12) | sim | · índice | EM_ESTOQUE | Situação |
| `local_id` | INTEGER | não | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id). EM_ESTOQUE / EXPEDIDO / CONSUMIDO / DEVOLVIDO / BLOQUEADO / BAIXADO |
| `endereco_id` | INTEGER | não | FK → `est_enderecos.id` |  | Endereço → est_enderecos.id |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_transferencia_itens

Est transferência itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `transferencia_id` | INTEGER | sim | FK → `est_transferencias.id` (ao excluir: CASCADE) · índice |  | Transferência → est_transferencias.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` |  | Lote → est_lotes.id |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `quantidade_recebida` | NUMERIC(15, 4) | não |  |  | Quantidade recebida |
| `custo_unitario` | NUMERIC(15, 4) | sim |  | 0 | Custo unitário |

### est_transferencias

Transferência entre filiais:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `filial_origem_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial origem → filiais.id |
| `local_origem_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local origem → locais_estoque.id |
| `filial_destino_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial destino → filiais.id |
| `local_destino_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local destino → locais_estoque.id |
| `status` | VARCHAR(24) | sim | · índice | SOLICITADA | Situação |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id. SOLICITADA / AUTORIZADA / EM_TRANSITO / RECEBIDA / RECEBIDA_COM_DIVERGENCIA / CANCELADA |
| `autorizador_id` | INTEGER | não | FK → `usuarios.id` |  | Autorizador → usuarios.id |
| `transportadora_id` | INTEGER | não | FK → `parceiros.id` |  | Transportadora → parceiros.id |
| `rota_id` | INTEGER | não | FK → `log_rotas.id` |  | Rota → log_rotas.id |
| `previsao_chegada` | DATE | não |  |  | Previsão chegada |
| `data_envio` | DATE | não |  |  | Data envio |
| `data_recebimento` | DATE | não |  |  | Data recebimento |
| `conferencia_id` | INTEGER | não | FK → `est_conferencias.id` |  | Conferencia → est_conferencias.id |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `valor_transito` | NUMERIC(15, 2) | sim |  | 0 | Valor transito |
| `valor_divergencia` | NUMERIC(15, 2) | sim |  | 0 | Valor divergencia |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### est_volume_conferencias_v10

Est volume conferencias v10

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `volume_id` | INTEGER | sim | FK UK → `est_expedicao_volumes.id` (ao excluir: CASCADE) |  | Volume → est_expedicao_volumes.id |
| `conferente_id` | INTEGER | sim | FK → `usuarios.id` |  | Conferente → usuarios.id |
| `conferido_em` | DATETIME | sim |  | now | Conferido em |

### est_volume_itens

Est volume itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `volume_id` | INTEGER | sim | FK → `est_expedicao_volumes.id` (ao excluir: CASCADE) · índice |  | Volume → est_expedicao_volumes.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `series` | TEXT | não |  |  | Series |

### kardex

Ficha de estoque: cada entrada/saída com saldo e custo médio resultantes.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` · índice |  | Local de estoque (locais_estoque.id) |
| `data` | DATE | sim | · índice |  | Data |
| `tipo` | VARCHAR(1) | sim |  |  | Tipo. E / S |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `custo_unitario` | NUMERIC(15, 4) | sim |  |  | Custo unitário |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `saldo_quantidade` | NUMERIC(15, 4) | sim |  |  | Saldo quantidade |
| `custo_medio` | NUMERIC(15, 4) | sim |  |  | Custo médio |
| `movimento_id` | INTEGER | não | · índice |  | Movimento (movimentos.id) |
| `movimento_item_id` | INTEGER | não |  |  | Movimento item |
| `estorno` | BOOLEAN | sim |  | False | Estorno |
| `historico` | VARCHAR(200) | sim |  |  | Histórico |

### locais_estoque

Locais (depósitos) de estoque.

Únicas em conjunto: (filial_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `codigo` | VARCHAR(10) | sim |  |  | Código |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### log_agenda_equipes

Equipe de entrega/montagem com a jornada e a capacidade diária (uma entrega por slot).

Únicas em conjunto: (filial_id, nome)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `hora_inicio` | VARCHAR(5) | sim |  | 08:00 | Hora início |
| `hora_fim` | VARCHAR(5) | sim |  | 17:00 | Hora fim |
| `duracao_slot_min` | INTEGER | sim |  | 120 | Duracao slot min |
| `capacidade_kg_dia` | NUMERIC(15, 4) | sim |  | 5000 | Capacidade kg dia |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### log_agendamentos

Log agendamentos

Únicas em conjunto: (filial_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `movimento_id` | INTEGER | sim | FK → `movimentos.id` · índice |  | Movimento (movimentos.id) |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `contrato_id` | INTEGER | não | FK → `eng_contratos.id` |  | Contrato → eng_contratos.id |
| `ambiente_id` | INTEGER | não | FK → `eng_ambientes.id` |  | Ambiente → eng_ambientes.id |
| `equipe_id` | INTEGER | sim | FK → `log_agenda_equipes.id` · índice |  | Equipe → log_agenda_equipes.id |
| `data` | DATE | sim | · índice |  | Data |
| `slot_inicio` | VARCHAR(5) | sim |  |  | Slot início |
| `slot_fim` | VARCHAR(5) | sim |  |  | Slot fim |
| `peso_kg` | NUMERIC(15, 4) | sim |  | 0 | Peso kg |
| `status` | VARCHAR(14) | sim | · índice | PROPOSTO | Situação. PROPOSTO / CONFIRMADO / OUTRA_JANELA / NO_ROTEIRO / CANCELADO |
| `prontidao_ok` | BOOLEAN | sim |  | True | Prontidao ok |
| `prontidao_obs` | TEXT | não |  |  | Prontidao obs |
| `cliente_resposta` | VARCHAR(20) | não |  |  | Cliente resposta. CONFIRMOU / PEDIU_OUTRA_JANELA |
| `cliente_resposta_em` | DATETIME | não |  |  | Cliente resposta em |
| `cliente_resposta_canal` | VARCHAR(10) | não |  |  | Cliente resposta canal. PORTAL / TELEFONE / EMAIL |
| `responsavel_recebimento` | VARCHAR(120) | não |  |  | Responsável recebimento. cliente presente |
| `janela_sugerida` | VARCHAR(120) | não |  |  | Janela sugerida |
| `cliente_observacao` | VARCHAR(255) | não |  |  | Cliente observação |
| `roteiro_id` | INTEGER | não | FK → `log_roteiros.id` |  | Roteiro → log_roteiros.id |
| `motivo_cancelamento` | VARCHAR(255) | não |  |  | Motivo cancelamento |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### log_comprovantes

POD: recebedor, assinatura, imagens e conferência, selados por hash SHA-256 e assinatura HMAC do servidor.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `parada_id` | INTEGER | sim | FK UK → `log_paradas.id` |  | Parada → log_paradas.id |
| `data_efetiva` | DATETIME | sim |  |  | Data efetiva |
| `recebedor_nome` | VARCHAR(120) | sim |  |  | Recebedor nome |
| `recebedor_documento` | VARCHAR(14) | sim |  |  | Recebedor documento |
| `assinatura` | TEXT | não |  |  | Assinatura. traço da assinatura (data URL) |
| `imagem_comprovante` | TEXT | não |  |  | Imagem comprovante |
| `documento_recebedor` | TEXT | não |  |  | Documento recebedor. imagem do documento |
| `ressalvas` | VARCHAR(500) | não |  |  | Ressalvas |
| `geolocalizacao_consentida` | BOOLEAN | sim |  | False | Geolocalizacao consentida |
| `latitude` | NUMERIC(10, 6) | não |  |  | Latitude |
| `longitude` | NUMERIC(10, 6) | não |  |  | Longitude |
| `hash_conteudo` | VARCHAR(64) | sim |  |  | Hash conteudo |
| `assinatura_digital` | VARCHAR(64) | sim |  |  | Assinatura digital |
| `registrado_por` | INTEGER | não | FK → `usuarios.id` |  | Registrado por → usuarios.id |
| `registrado_em` | DATETIME | sim |  |  | Registrado em |

### log_consolidacao_itens

Log consolidacao itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `consolidacao_id` | INTEGER | sim | FK → `log_consolidacoes.id` (ao excluir: CASCADE) · índice |  | Consolidacao → log_consolidacoes.id |
| `movimento_id` | INTEGER | sim | FK → `movimentos.id` |  | Movimento (movimentos.id) |
| `movimento_item_id` | INTEGER | sim | FK → `movimento_itens.id` |  | Movimento item → movimento_itens.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `peso` | NUMERIC(15, 4) | sim |  |  | Peso |
| `volume_m3` | NUMERIC(15, 4) | sim |  | 0 | Volume m3 |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `sequencia` | INTEGER | sim |  | 1 | Sequencia |
| `custo_rateado` | NUMERIC(15, 2) | sim |  | 0 | Custo rateado |

### log_consolidacoes

Log consolidacoes

Únicas em conjunto: (filial_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `origem` | VARCHAR(120) | sim |  |  | Origem |
| `destino_uf` | VARCHAR(2) | sim |  |  | Destino uf |
| `destino_cidade` | VARCHAR(80) | não |  |  | Destino cidade |
| `capacidade_kg` | NUMERIC(15, 4) | sim |  |  | Capacidade kg |
| `capacidade_m3` | NUMERIC(15, 4) | sim |  | 0 | Capacidade m3 |
| `criterio_rateio` | VARCHAR(6) | sim |  | PESO | Criterio rateio. PESO / VALOR / VOLUME |
| `custo_total` | NUMERIC(15, 2) | sim |  | 0 | Custo total |
| `estado` | VARCHAR(10) | sim | · índice | ABERTA | Situação no fluxo. ABERTA/FECHADA/PROGRAMADA/CANCELADA |
| `ordem_id` | INTEGER | não | · índice |  | Ordem. ordem gerada (sem FK: a ordem referencia esta tabela) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### log_container_cargas

Log container cargas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `container_id` | INTEGER | sim | FK → `log_containers.id` (ao excluir: CASCADE) · índice |  | Container → log_containers.id |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` |  | Movimento (movimentos.id). ordem de compra |
| `referencia_oc` | VARCHAR(40) | não |  |  | Referência oc |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `peso` | NUMERIC(15, 4) | sim |  |  | Peso |
| `volume_m3` | NUMERIC(15, 4) | sim |  | 0 | Volume m3 |
| `aviso_id` | INTEGER | não | · índice |  | Aviso. V10-LOG-01: carga criada a partir do aviso de embarque do fornecedor (uma vez por aviso) e a OC do portal |
| `ordem_compra_id` | INTEGER | não | FK → `ordens_compra.id` · índice |  | Ordem compra → ordens_compra.id |

### log_containers

Log containers

Únicas em conjunto: (coligada_id, codigo, etd)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(11) | sim |  |  | Código. ISO 6346, com dígito verificador |
| `tipo` | VARCHAR(4) | sim |  |  | Tipo. 20DC / 40DC / 40HC / 20RF / 40RF |
| `fornecedor_id` | INTEGER | sim | FK → `parceiros.id` |  | Fornecedor (parceiros.id) |
| `booking` | VARCHAR(40) | não |  |  | Booking |
| `navio` | VARCHAR(80) | não |  |  | Navio |
| `porto_embarque` | VARCHAR(80) | sim |  |  | Porto embarque |
| `porto_destino` | VARCHAR(80) | sim |  |  | Porto destino |
| `capacidade_kg` | NUMERIC(15, 4) | sim |  |  | Capacidade kg |
| `capacidade_m3` | NUMERIC(15, 4) | sim |  |  | Capacidade m3 |
| `etd` | DATE | sim |  |  | Etd |
| `eta` | DATE | sim |  |  | Eta |
| `status` | VARCHAR(12) | sim | · índice | PLANEJADO | Situação. PLANEJADO / EMBARCADO / EM_TRANSITO / NO_PORTO / LIBERADO / RECEBIDO / CANCELADO |
| `numero_di` | VARCHAR(20) | não |  |  | Número di. declaração de importação (DI/DUIMP) |
| `liberado_em` | DATETIME | não |  |  | Liberado em |
| `recebido_em` | DATETIME | não |  |  | Recebido em |
| `eta_fonte` | VARCHAR(20) | não |  |  | Eta fonte. V10-LOG-01: de onde veio a ETA (ARMADOR / TRANSPORTADORA / GPS / AVISO_FORNECEDOR / MANUAL / ESTIMADA); vazio = sem fonte |
| `eta_atualizada_em` | DATETIME | não |  |  | Eta atualizada em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### log_contratacoes

Pedido de transporte:

Únicas em conjunto: (filial_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `pedido_id` | INTEGER | não | FK → `movimentos.id` · índice |  | Pedido → movimentos.id |
| `referencia_pedido` | VARCHAR(40) | não |  |  | Referência pedido |
| `transportadora_id` | INTEGER | não | FK → `parceiros.id` |  | Transportadora → parceiros.id |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `origem` | VARCHAR(120) | sim |  |  | Origem |
| `destino` | VARCHAR(120) | sim |  |  | Destino |
| `uf_origem` | VARCHAR(2) | sim |  |  | Uf origem |
| `uf_destino` | VARCHAR(2) | sim |  |  | Uf destino |
| `distancia_km` | NUMERIC(15, 2) | sim |  | 0 | Distancia km |
| `modal` | VARCHAR(12) | sim |  | RODOVIARIO | Modal |
| `tipo_carga` | VARCHAR(12) | sim |  | FRACIONADA | Tipo carga |
| `peso_estimado` | NUMERIC(15, 4) | sim |  |  | Peso estimado |
| `volume_estimado` | NUMERIC(15, 4) | sim |  | 0 | Volume estimado. m³ |
| `valor_mercadoria` | NUMERIC(15, 2) | sim |  | 0 | Valor mercadoria |
| `seguro` | BOOLEAN | sim |  | False | Seguro |
| `apolice_seguro` | VARCHAR(40) | não |  |  | Apolice seguro |
| `prazo_contratado` | INTEGER | não |  |  | Prazo contratado. dias úteis |
| `valor_frete` | NUMERIC(15, 2) | sim |  | 0 | Valor frete |
| `data_coleta` | DATE | sim |  |  | Data coleta |
| `data_prevista` | DATE | não |  |  | Data prevista |
| `estado` | VARCHAR(12) | sim | · índice | RASCUNHO | Situação no fluxo. RASCUNHO/COTADA/CONTRATADA/CANCELADA |
| `motivo_cancelamento` | VARCHAR(255) | não |  |  | Motivo cancelamento |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### log_cotacoes

Log cotacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contratacao_id` | INTEGER | sim | FK → `log_contratacoes.id` (ao excluir: CASCADE) · índice |  | Contratacao → log_contratacoes.id |
| `transportadora_id` | INTEGER | sim | FK → `parceiros.id` |  | Transportadora → parceiros.id |
| `tabela_id` | INTEGER | não | FK → `log_tabelas_frete.id` |  | Tabela → log_tabelas_frete.id |
| `origem` | VARCHAR(8) | sim |  | TABELA | Origem. TABELA / MANUAL |
| `modal` | VARCHAR(12) | sim |  |  | Modal |
| `preco` | NUMERIC(15, 2) | sim |  |  | Preço |
| `prazo_dias` | INTEGER | sim |  |  | Prazo dias |
| `componentes` | TEXT | sim |  | [] | Componentes. [{"nome", "valor"}] |
| `escolhida` | BOOLEAN | sim |  | False | Escolhida |
| `observacao` | VARCHAR(255) | não |  |  | Observação |

### log_custo_rateios

Log custo rateios

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `custo_id` | INTEGER | sim | FK → `log_custos.id` (ao excluir: CASCADE) · índice |  | Custo → log_custos.id |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` |  | Movimento (movimentos.id) |
| `documento` | VARCHAR(60) | não |  |  | Documento |
| `base` | NUMERIC(15, 4) | sim |  |  | Base |
| `percentual` | NUMERIC(9, 4) | sim |  |  | Percentual |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |

### log_custos

Fatura/CT-e da transportadora conferido contra o previsto, rateado entre pedidos e provisionado a pagar.

Únicas em conjunto: (filial_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `ordem_id` | INTEGER | não | FK → `log_ordens.id` · índice |  | Ordem → log_ordens.id |
| `consolidacao_id` | INTEGER | não | FK → `log_consolidacoes.id` |  | Consolidacao → log_consolidacoes.id |
| `transportadora_id` | INTEGER | sim | FK → `parceiros.id` |  | Transportadora → parceiros.id |
| `chave_cte` | VARCHAR(44) | sim | · índice |  | Chave cte |
| `numero_cte` | VARCHAR(10) | sim |  |  | Número cte |
| `emissao` | DATE | sim |  |  | Emissão |
| `vencimento` | DATE | sim |  |  | Vencimento |
| `valor_frete` | NUMERIC(15, 2) | sim |  |  | Valor frete |
| `ad_valorem` | NUMERIC(15, 2) | sim |  | 0 | Ad valorem |
| `pedagio` | NUMERIC(15, 2) | sim |  | 0 | Pedagio |
| `seguro` | NUMERIC(15, 2) | sim |  | 0 | Seguro |
| `despesa_adicional` | NUMERIC(15, 2) | sim |  | 0 | Despesa adicional |
| `total` | NUMERIC(15, 2) | sim |  |  | Total |
| `valor_previsto` | NUMERIC(15, 2) | sim |  | 0 | Valor previsto |
| `divergencia` | NUMERIC(15, 2) | sim |  | 0 | Divergencia |
| `tolerancia_percentual` | NUMERIC(7, 2) | sim |  | 2 | Tolerancia percentual |
| `justificativa_divergencia` | VARCHAR(500) | não |  |  | Justificativa divergencia |
| `criterio_rateio` | VARCHAR(6) | sim |  | PESO | Criterio rateio. PESO / VALOR |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `documento_transporte` | TEXT | não |  |  | Documento transporte |
| `estado` | VARCHAR(10) | sim | · índice | LANCADO | Situação no fluxo. LANCADO / APROVADO / CANCELADO |
| `lancado_por` | INTEGER | não | FK → `usuarios.id` |  | Lancado por → usuarios.id |
| `aprovado_por` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `titulo_id` | INTEGER | não | FK → `titulos.id` |  | Título (titulos.id) |
| `motivo_cancelamento` | VARCHAR(255) | não |  |  | Motivo cancelamento |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### log_entrega_itens

Item do documento a entregar; a conferência do POD grava entregue, aceito e ocorrência por item.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `parada_id` | INTEGER | sim | FK → `log_paradas.id` (ao excluir: CASCADE) · índice |  | Parada → log_paradas.id |
| `movimento_item_id` | INTEGER | não | FK → `movimento_itens.id` · índice |  | Movimento item → movimento_itens.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `descricao` | VARCHAR(160) | sim |  |  | Descrição |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `quantidade_entregue` | NUMERIC(15, 4) | sim |  | 0 | Quantidade entregue |
| `quantidade_aceita` | NUMERIC(15, 4) | sim |  | 0 | Quantidade aceita |
| `ocorrencia` | VARCHAR(255) | não |  |  | Ocorrencia |

### log_eventos

Evento de tracking de uma ordem de transporte ou de um container.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ordem_id` | INTEGER | não | FK → `log_ordens.id` (ao excluir: CASCADE) · índice |  | Ordem → log_ordens.id |
| `container_id` | INTEGER | não | FK → `log_containers.id` (ao excluir: CASCADE) · índice |  | Container → log_containers.id |
| `parada_id` | INTEGER | não | FK → `log_paradas.id` |  | Parada → log_paradas.id |
| `data_hora` | DATETIME | sim | · índice |  | Data hora |
| `local` | VARCHAR(120) | sim |  |  | Local |
| `status` | VARCHAR(20) | sim |  |  | Situação |
| `descricao` | VARCHAR(255) | não |  |  | Descrição |
| `evidencia` | TEXT | não |  |  | Evidencia |
| `origem` | VARCHAR(14) | sim |  | MANUAL | Origem. MANUAL / SISTEMA / TRANSPORTADORA |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |

### log_ocorrencia_acoes

Log ocorrencia acoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ocorrencia_id` | INTEGER | sim | FK → `log_ocorrencias.id` (ao excluir: CASCADE) · índice |  | Ocorrencia → log_ocorrencias.id |
| `responsavel` | VARCHAR(120) | sim |  |  | Responsável |
| `acao` | VARCHAR(255) | sim |  |  | Acao |
| `prazo` | DATE | sim |  |  | Prazo |
| `status` | VARCHAR(10) | sim |  | PENDENTE | Situação. PENDENTE / CONCLUIDA |
| `concluida_em` | DATETIME | não |  |  | Concluida em |

### log_ocorrencias

Log ocorrencias

Únicas em conjunto: (filial_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `ordem_id` | INTEGER | sim | FK → `log_ordens.id` · índice |  | Ordem → log_ordens.id |
| `parada_id` | INTEGER | não | FK → `log_paradas.id` |  | Parada → log_paradas.id |
| `transportadora_id` | INTEGER | não | FK → `parceiros.id` |  | Transportadora → parceiros.id |
| `tipo` | VARCHAR(24) | sim |  |  | Tipo. ATRASO / AVARIA / EXTRAVIO / RECUSA / CLIENTE_AUSENTE / ENDERECO_NAO_LOCALIZADO / ROUBO / OUTRA |
| `data` | DATETIME | sim |  |  | Data |
| `local` | VARCHAR(120) | sim |  |  | Local |
| `descricao` | VARCHAR(500) | sim |  |  | Descrição |
| `impacto_prazo_horas` | INTEGER | sim |  | 0 | Impacto prazo horas |
| `responsavel_tratativa` | VARCHAR(120) | não |  |  | Responsável tratativa |
| `previsao_resolucao` | DATE | não |  |  | Previsão resolucao |
| `foto` | TEXT | não |  |  | Foto |
| `valor_prejuizo` | NUMERIC(15, 2) | sim |  | 0 | Valor prejuizo |
| `cobrar_transportadora` | BOOLEAN | sim |  | False | Cobrar transportadora |
| `titulo_id` | INTEGER | não | FK → `titulos.id` |  | Título (titulos.id) |
| `solucao` | VARCHAR(500) | não |  |  | Solucao |
| `estado` | VARCHAR(12) | sim | · índice | ABERTA | Situação no fluxo. ABERTA/EM_TRATATIVA/RESOLVIDA/CANCELADA |
| `resolvida_em` | DATETIME | não |  |  | Resolvida em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### log_ordens

Log ordens

Únicas em conjunto: (filial_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `codigo_rastreio` | VARCHAR(20) | sim | UK |  | Código rastreio |
| `contratacao_id` | INTEGER | não | FK → `log_contratacoes.id` |  | Contratacao → log_contratacoes.id |
| `roteiro_id` | INTEGER | não | FK → `log_roteiros.id` |  | Roteiro → log_roteiros.id |
| `consolidacao_id` | INTEGER | não | FK → `log_consolidacoes.id` |  | Consolidacao → log_consolidacoes.id |
| `transportadora_id` | INTEGER | não | FK → `parceiros.id` · índice |  | Transportadora → parceiros.id. vazio = frota própria |
| `modal` | VARCHAR(12) | sim |  | RODOVIARIO | Modal |
| `veiculo_placa` | VARCHAR(7) | não |  |  | Veículo placa |
| `capacidade_kg` | NUMERIC(15, 4) | sim |  | 0 | Capacidade kg |
| `motorista_nome` | VARCHAR(120) | não |  |  | Motorista nome |
| `motorista_cpf` | VARCHAR(11) | não |  |  | Motorista cpf |
| `cte_id` | INTEGER | não | FK → `fis_cte.id` |  | Cte → fis_cte.id |
| `chave_cte` | VARCHAR(44) | não |  |  | Chave cte |
| `mdfe_id` | INTEGER | não | FK → `fis_mdfe.id` |  | Mdfe → fis_mdfe.id |
| `chave_mdfe` | VARCHAR(44) | não |  |  | Chave mdfe |
| `origem` | VARCHAR(120) | não |  |  | Origem |
| `rota_prevista` | TEXT | não |  |  | Rota prevista |
| `entrega_prevista` | DATE | não |  |  | Entrega prevista |
| `valor_frete_previsto` | NUMERIC(15, 2) | sim |  | 0 | Valor frete previsto |
| `estado` | VARCHAR(16) | sim | · índice | ABERTA | Situação no fluxo. ABERTA / EM_TRANSITO / ENTREGUE / ENTREGUE_PARCIAL / CANCELADA |
| `data_saida` | DATETIME | não |  |  | Data saída |
| `concluida_em` | DATETIME | não |  |  | Concluida em |
| `ultimo_local` | VARCHAR(120) | não |  |  | Último local |
| `ultimo_evento_em` | DATETIME | não |  |  | Último evento em |
| `previsao_chegada` | DATETIME | não |  |  | Previsão chegada |
| `motivo_cancelamento` | VARCHAR(255) | não |  |  | Motivo cancelamento |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### log_paradas

Uma entrega (destinatário + documento) dentro da ordem de transporte.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ordem_id` | INTEGER | sim | FK → `log_ordens.id` (ao excluir: CASCADE) · índice |  | Ordem → log_ordens.id |
| `sequencia` | INTEGER | sim |  |  | Sequencia |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` · índice |  | Movimento (movimentos.id) |
| `documento` | VARCHAR(60) | não |  |  | Documento |
| `endereco` | VARCHAR(255) | não |  |  | Endereço |
| `cidade` | VARCHAR(80) | não |  |  | Cidade |
| `uf` | VARCHAR(2) | sim |  |  | UF |
| `latitude` | NUMERIC(10, 6) | não |  |  | Latitude |
| `longitude` | NUMERIC(10, 6) | não |  |  | Longitude |
| `janela_inicio` | VARCHAR(5) | não |  |  | Janela início. HH:MM |
| `janela_fim` | VARCHAR(5) | não |  |  | Janela fim |
| `previsao` | DATE | não |  |  | Previsão |
| `peso` | NUMERIC(15, 4) | sim |  | 0 | Peso |
| `volumes` | INTEGER | sim |  | 1 | Volumes |
| `valor` | NUMERIC(15, 2) | sim |  | 0 | Valor |
| `status` | VARCHAR(16) | sim | · índice | PENDENTE | Situação. PENDENTE / ENTREGUE / ENTREGUE_PARCIAL / RECUSADA / CANCELADA |
| `entregue_em` | DATETIME | não |  |  | Entregue em |

### log_romaneios

Log romaneios

Únicas em conjunto: (filial_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `ordem_id` | INTEGER | sim | FK → `log_ordens.id` · índice |  | Ordem → log_ordens.id |
| `veiculo_placa` | VARCHAR(7) | não |  |  | Veículo placa |
| `motorista_nome` | VARCHAR(120) | não |  |  | Motorista nome |
| `transportadora_id` | INTEGER | não | FK → `parceiros.id` |  | Transportadora → parceiros.id |
| `lacre` | VARCHAR(40) | não |  |  | Lacre |
| `conferente_nome` | VARCHAR(120) | não |  |  | Conferente nome |
| `assinatura_conferente` | TEXT | não |  |  | Assinatura conferente |
| `conferido_em` | DATETIME | não |  |  | Conferido em |
| `expedido_em` | DATETIME | não |  |  | Expedido em |
| `total_volumes` | INTEGER | sim |  | 0 | Total volumes |
| `peso_bruto` | NUMERIC(15, 4) | sim |  | 0 | Peso bruto |
| `estado` | VARCHAR(10) | sim | · índice | ABERTO | Situação no fluxo. ABERTO/CONFERIDO/EXPEDIDO/CANCELADO |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### log_rotas

Log rotas

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `filial_origem_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial origem → filiais.id |
| `filial_destino_id` | INTEGER | não | FK → `filiais.id` |  | Filial destino → filiais.id. transferência entre filiais |
| `uf_destino` | VARCHAR(2) | não |  |  | Uf destino. entrega a clientes |
| `cidade_destino` | VARCHAR(80) | não |  |  | Cidade destino |
| `transportadora_id` | INTEGER | não | FK → `parceiros.id` |  | Transportadora → parceiros.id. vazio = frota própria |
| `modal` | VARCHAR(12) | sim |  | RODOVIARIO | Modal |
| `prazo_dias` | INTEGER | sim |  | 1 | Prazo dias. dias úteis |
| `distancia_km` | NUMERIC(10, 1) | não |  |  | Distancia km |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### log_roteiro_paradas

Log roteiro paradas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `roteiro_id` | INTEGER | sim | FK → `log_roteiros.id` (ao excluir: CASCADE) · índice |  | Roteiro → log_roteiros.id |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` |  | Movimento (movimentos.id) |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `endereco` | VARCHAR(255) | não |  |  | Endereço |
| `latitude` | NUMERIC(10, 6) | sim |  |  | Latitude |
| `longitude` | NUMERIC(10, 6) | sim |  |  | Longitude |
| `janela_inicio` | VARCHAR(5) | não |  |  | Janela início |
| `janela_fim` | VARCHAR(5) | não |  |  | Janela fim |
| `peso` | NUMERIC(15, 4) | sim |  | 0 | Peso |
| `volume_m3` | NUMERIC(15, 4) | sim |  | 0 | Volume m3 |
| `sequencia` | INTEGER | não |  |  | Sequencia |
| `distancia_anterior_km` | NUMERIC(15, 2) | não |  |  | Distancia anterior km |
| `chegada_prevista` | VARCHAR(5) | não |  |  | Chegada prevista |
| `dentro_janela` | BOOLEAN | não |  |  | Dentro janela |

### log_roteiros

Log roteiros

Únicas em conjunto: (filial_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `data` | DATE | sim |  |  | Data |
| `centro_distribuicao` | VARCHAR(120) | sim |  |  | Centro distribuicao |
| `cd_latitude` | NUMERIC(10, 6) | sim |  |  | Cd latitude |
| `cd_longitude` | NUMERIC(10, 6) | sim |  |  | Cd longitude |
| `hora_saida` | VARCHAR(5) | sim |  | 08:00 | Hora saída |
| `velocidade_media_kmh` | NUMERIC(7, 2) | sim |  | 40 | Velocidade média kmh |
| `tempo_parada_min` | INTEGER | sim |  | 15 | Tempo parada min |
| `capacidade_kg` | NUMERIC(15, 4) | sim |  |  | Capacidade kg |
| `capacidade_m3` | NUMERIC(15, 4) | sim |  | 0 | Capacidade m3 |
| `retorna_cd` | BOOLEAN | sim |  | True | Retorna cd |
| `restricoes` | VARCHAR(500) | não |  |  | Restricoes |
| `distancia_prevista_km` | NUMERIC(15, 2) | sim |  | 0 | Distancia prevista km |
| `duracao_prevista_min` | INTEGER | sim |  | 0 | Duracao prevista min |
| `estado` | VARCHAR(12) | sim | · índice | RASCUNHO | Situação no fluxo. RASCUNHO/SUGERIDO/APROVADO/PROGRAMADO/CANCELADO |
| `justificativa_fora_janela` | VARCHAR(255) | não |  |  | Justificativa fora janela |
| `aprovado_por` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `ordem_id` | INTEGER | não | · índice |  | Ordem. ordem gerada (sem FK: a ordem referencia esta tabela) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### log_tabela_faixas

Log tabela faixas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `tabela_id` | INTEGER | sim | FK → `log_tabelas_frete.id` (ao excluir: CASCADE) · índice |  | Tabela → log_tabelas_frete.id |
| `peso_ate` | NUMERIC(15, 4) | sim |  |  | Peso ate |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |

### log_tabelas_frete

Tabela de preço de uma transportadora:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `transportadora_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Transportadora → parceiros.id |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `modal` | VARCHAR(12) | sim |  | RODOVIARIO | Modal |
| `uf_origem` | VARCHAR(2) | não |  |  | Uf origem. vazio = qualquer |
| `uf_destino` | VARCHAR(2) | não |  |  | Uf destino |
| `vigencia_inicio` | DATE | sim |  |  | Vigência início |
| `vigencia_fim` | DATE | não |  |  | Vigência fim |
| `prazo_dias` | INTEGER | sim |  | 1 | Prazo dias. dias úteis |
| `frete_minimo` | NUMERIC(15, 2) | sim |  | 0 | Frete mínimo |
| `ad_valorem_percentual` | NUMERIC(7, 4) | sim |  | 0 | Ad valorem percentual |
| `gris_percentual` | NUMERIC(7, 4) | sim |  | 0 | Gris percentual |
| `pedagio_fracao_100kg` | NUMERIC(15, 2) | sim |  | 0 | Pedagio fracao 100kg |
| `valor_km` | NUMERIC(15, 4) | sim |  | 0 | Valor km |
| `excedente_kg` | NUMERIC(15, 4) | sim |  | 0 | Excedente kg. acima da última faixa |
| `fator_cubagem` | NUMERIC(15, 4) | sim |  | 300 | Fator cubagem. kg por m³ |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### log_transportadoras

Log transportadoras

Únicas em conjunto: (coligada_id, parceiro_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `rntrc` | VARCHAR(12) | não |  |  | Rntrc. registro na ANTT (rodoviário) |
| `modais` | VARCHAR(80) | sim |  | RODOVIARIO | Modais. separados por vírgula |
| `apolice_seguro` | VARCHAR(40) | não |  |  | Apolice seguro |
| `validade_seguro` | DATE | não |  |  | Validade seguro |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### log_volumes

Log volumes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `romaneio_id` | INTEGER | sim | FK → `log_romaneios.id` (ao excluir: CASCADE) · índice |  | Romaneio → log_romaneios.id |
| `parada_id` | INTEGER | sim | FK → `log_paradas.id` |  | Parada → log_paradas.id |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` |  | Movimento (movimentos.id) |
| `etiqueta` | VARCHAR(30) | sim | · índice |  | Etiqueta |
| `peso` | NUMERIC(15, 4) | sim |  | 0 | Peso |
| `conferido` | BOOLEAN | sim |  | False | Conferido |
| `conferido_em` | DATETIME | não |  |  | Conferido em |

### saldos_estoque

Saldo atual de cada produto por local de estoque.

Únicas em conjunto: (produto_id, local_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` · índice |  | Local de estoque (locais_estoque.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  | 0 | Quantidade em estoque |
| `custo_medio` | NUMERIC(15, 4) | sim |  | 0 | Custo médio unitário |
