# Compras e portal do solicitante

74 tabelas, 955 colunas, 234 chaves estrangeiras, em 22 diagramas. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#COMPRAS)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`alcadas_aprovacao`](#alcadas-aprovacao) | Nível de aprovação por faixa de valor (release strategy). | 13 |
| [`cmp_aprovacao_votos`](#cmp-aprovacao-votos) | Decisão individual num nível de alçada (aprovação paralela com quórum e substituto). | 8 |
| [`cmp_avaliacao_metricas`](#cmp-avaliacao-metricas) | Cmp avaliacao metricas | 6 |
| [`cmp_avaliacoes`](#cmp-avaliacoes) | Avaliação periódica do fornecedor com métricas apuradas das compras, recebimentos e divergências. | 17 |
| [`cmp_avaliacoes_tecnicas`](#cmp-avaliacoes-tecnicas) | Cmp avaliacoes tecnicas | 7 |
| [`cmp_categorias`](#cmp-categorias) | Gestão de categorias: | 18 |
| [`cmp_ciclos_fornecedor`](#cmp-ciclos-fornecedor) | Cmp ciclos fornecedor | 14 |
| [`cmp_compartilhada_itens`](#cmp-compartilhada-itens) | Distribuição: produto × filial de destino, com o local e a data de entrega pedida. | 10 |
| [`cmp_compartilhada_rateios`](#cmp-compartilhada-rateios) | Parte de cada filial no título da nota do fornecedor (pela quantidade aceita na filial × preço). | 7 |
| [`cmp_compartilhadas`](#cmp-compartilhadas) | Cmp compartilhadas | 11 |
| [`cmp_contrato_itens`](#cmp-contrato-itens) | Cmp contrato itens | 9 |
| [`cmp_contrato_liberacoes`](#cmp-contrato-liberacoes) | Cmp contrato liberacoes | 9 |
| [`cmp_contrato_reajustes`](#cmp-contrato-reajustes) | Cmp contrato reajustes | 6 |
| [`cmp_contratos`](#cmp-contratos) | Contrato de fornecimento (source-to-contract): | 19 |
| [`cmp_custos_adicionais`](#cmp-custos-adicionais) | Frete, seguro e despesas de importação rateados no custo de entrada dos itens da OC. | 9 |
| [`cmp_devolucao_itens`](#cmp-devolucao-itens) | Cmp devolucao itens | 9 |
| [`cmp_devolucoes`](#cmp-devolucoes) | Devolução ao fornecedor: | 21 |
| [`cmp_divergencias`](#cmp-divergencias) | Ocorrência de divergência no recebimento ou na nota, com tratamento e decisão rastreados. | 19 |
| [`cmp_emergenciais`](#cmp-emergenciais) | Compra emergencial: justificativa, evidências e aprovação extraordinária segregada. | 19 |
| [`cmp_emergencial_evidencias`](#cmp-emergencial-evidencias) | Cmp emergencial evidencias | 5 |
| [`cmp_eventos`](#cmp-eventos) | Trilha de auditoria dos documentos de compras (linha do tempo da visão P2P). | 9 |
| [`cmp_excecoes_fornecedor`](#cmp-excecoes-fornecedor) | Exceção registrada para comprar de fornecedor bloqueado (F05): | 10 |
| [`cmp_fornecedor_documentos`](#cmp-fornecedor-documentos) | Cmp fornecedor documentos | 14 |
| [`cmp_homologacao_documentos`](#cmp-homologacao-documentos) | Cmp homologacao documentos | 6 |
| [`cmp_homologacoes`](#cmp-homologacoes) | Homologação do fornecedor numa categoria de compra, com documentos de conformidade. | 15 |
| [`cmp_metas`](#cmp-metas) | Cmp metas | 5 |
| [`cmp_nc_fornecimento`](#cmp-nc-fornecimento) | Cmp nc fornecimento | 22 |
| [`cmp_negociacoes`](#cmp-negociacoes) | Histórico de contrapropostas por fornecedor e rodada. | 16 |
| [`cmp_nota_itens`](#cmp-nota-itens) | Cmp nota itens | 10 |
| [`cmp_notas`](#cmp-notas) | Nota do fornecedor conferida em três vias (pedido × recebimento × nota) antes de virar título. | 22 |
| [`cmp_oc_followups`](#cmp-oc-followups) | Cmp oc followups | 8 |
| [`cmp_oc_itens`](#cmp-oc-itens) | Item da OC com as dimensões independentes: | 19 |
| [`cmp_oc_linhas_v10`](#cmp-oc-linhas-v10) | Cmp oc linhas v10 | 7 |
| [`cmp_oc_propostas_data`](#cmp-oc-propostas-data) | Cmp oc propostas data | 13 |
| [`cmp_oc_remessas_v10`](#cmp-oc-remessas-v10) | Cmp oc remessas v10 | 10 |
| [`cmp_oc_revisoes`](#cmp-oc-revisoes) | Cmp oc revisoes | 9 |
| [`cmp_parametros_v10`](#cmp-parametros-v10) | Cmp parâmetros v10 | 3 |
| [`cmp_pilotos_fornecedor_v10`](#cmp-pilotos-fornecedor-v10) | Cmp pilotos fornecedor v10 | 11 |
| [`cmp_planos_melhoria`](#cmp-planos-melhoria) | Cmp planos melhoria | 10 |
| [`cmp_qualificacoes`](#cmp-qualificacoes) | Cmp qualificacoes | 13 |
| [`cmp_recebimento_itens`](#cmp-recebimento-itens) | Cmp recebimento itens | 11 |
| [`cmp_recebimentos`](#cmp-recebimentos) | Recebimento físico: pré-recebimento (EM_CONFERENCIA) e aceite que lança o estoque uma única vez. | 15 |
| [`cmp_recebimentos_provisorios_v10`](#cmp-recebimentos-provisorios-v10) | Cmp recebimentos provisorios v10 | 7 |
| [`cmp_regras_scorecard`](#cmp-regras-scorecard) | Cmp regras scorecard | 9 |
| [`cmp_rfq_convidados`](#cmp-rfq-convidados) | Cmp rfq convidados | 7 |
| [`cmp_rfq_envelopes`](#cmp-rfq-envelopes) | Cmp rfq envelopes | 7 |
| [`cmp_rfq_versoes_v10`](#cmp-rfq-versoes-v10) | Cmp rfq versoes v10 | 11 |
| [`cmp_rfqs`](#cmp-rfqs) | Solicitação de cotação (RFQ) com convidados, critérios ponderados e rodadas. | 28 |
| [`cmp_saving_itens`](#cmp-saving-itens) | Cmp saving itens | 9 |
| [`cmp_savings`](#cmp-savings) | Saving apurado por OC: | 16 |
| [`cmp_scorecards`](#cmp-scorecards) | Cmp scorecards | 17 |
| [`cmp_triagem_checklist`](#cmp-triagem-checklist) | Cmp triagem checklist | 5 |
| [`cotacao_itens`](#cotacao-itens) | Cotação itens | 9 |
| [`cotacoes`](#cotacoes) | Cotacoes | 22 |
| [`ordens_compra`](#ordens-compra) | Ordens compra | 28 |
| [`por_carrinho_itens`](#por-carrinho-itens) | Carrinho do portal (ERP-0028): | 11 |
| [`por_chamados`](#por-chamados) | Por chamados | 26 |
| [`por_pendencias_chamado`](#por-pendencias-chamado) | Por pendencias chamado | 8 |
| [`por_recebimentos`](#por-recebimentos) | Confirmação do solicitante de que o material/serviço chegou (ERP-0035). | 13 |
| [`por_servicos`](#por-servicos) | Por serviços | 15 |
| [`por_solicitacao_eventos`](#por-solicitacao-eventos) | Linha do tempo que o solicitante vê (ERP-0033/0034): | 8 |
| [`por_solicitacao_itens`](#por-solicitacao-itens) | Por solicitação itens | 17 |
| [`por_solicitacao_rateios`](#por-solicitacao-rateios) | Por solicitação rateios | 5 |
| [`por_solicitacoes`](#por-solicitacoes) | Por solicitacoes | 37 |
| [`ptl_aviso_volumes`](#ptl-aviso-volumes) | Ptl aviso volumes | 6 |
| [`ptl_avisos_embarque`](#ptl-avisos-embarque) | Confirmação de entrega (ERP-0059): | 19 |
| [`ptl_documentos`](#ptl-documentos) | Certidão ou documento enviado pelo fornecedor; aprovado, entra no cadastro de documentos do fornecedor. | 17 |
| [`ptl_fornecedor_perfis`](#ptl-fornecedor-perfis) | Ptl fornecedor perfis | 14 |
| [`ptl_mensagens`](#ptl-mensagens) | Conversa entre fornecedor e empresa: | 9 |
| [`ptl_notas_enviadas`](#ptl-notas-enviadas) | NF-e enviada pelo fornecedor (ERP-0060): | 11 |
| [`ptl_ocorrencias`](#ptl-ocorrencias) | Ocorrência aberta pelo fornecedor (ERP-0061) sobre um pedido: | 17 |
| [`requisicao_aprovacoes`](#requisicao-aprovacoes) | Trilha de aprovação: uma linha por nível de alçada percorrido. | 8 |
| [`requisicao_itens`](#requisicao-itens) | Requisição itens | 10 |
| [`requisicoes`](#requisicoes) | Requisições | 35 |

## Diagramas de entidades e relacionamentos

O módulo está dividido em grupos: uma tabela central e as que dependem dela. Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário. As ligações com tabelas de fora do grupo vêm listadas abaixo de cada diagrama. Linha `||--o{`: ligação obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

As ligações com `usuarios` (quem criou, aprovou ou é responsável), `coligadas` (empresa) e `filiais` ficam fora dos desenhos, porque quase toda tabela tem; elas aparecem como FK na caixa e no dicionário.

### 1. ordens_compra e as tabelas que dependem dela

![ordens_compra e as tabelas que dependem dela](diagramas/compras-1.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ordens_compra {
        int id PK
        int filial_id FK
        int requisicao_id FK
        int cotacao_id FK
        int fornecedor_id FK
        int condicao_pagamento_id FK
        int natureza_id FK
        int emitida_por FK
        int local_id FK
    }
    cmp_oc_itens {
        int id PK
        int ordem_id FK
        int requisicao_item_id FK
        int cotacao_item_id FK
        int produto_id FK
    }
    cmp_notas {
        int id PK
        int filial_id FK
        int ordem_id FK
        int fornecedor_id FK
        int entrada_xml_id FK
        int condicao_pagamento_id FK
        int natureza_id FK
        int liberada_por FK
    }
    cmp_recebimentos {
        int id PK
        int filial_id FK
        int ordem_id FK
        int local_id FK
        varchar chave_idempotencia UK
        int conferente_id FK
    }
    ptl_avisos_embarque {
        int id PK
        int conta_id FK
        int parceiro_id FK
        int ordem_id FK
    }
    cmp_devolucoes {
        int id PK
        int filial_id FK
        int fornecedor_id FK
        int ordem_id FK
        int recebimento_id FK
        int local_id FK
        int solicitante_id FK
        int inspecionado_por FK
    }
    cmp_divergencias {
        int id PK
        int filial_id FK
        int ordem_id FK
        int recebimento_id FK
        int nota_id FK
        int oc_item_id FK
        int resolvida_por FK
    }
    cmp_savings {
        int id PK
        int filial_id FK
        int ordem_id FK,UK
        int rfq_id FK
        int comprador_id FK
        int validado_por FK
    }
    ordens_compra ||--o{ cmp_oc_itens : "ordem_id"
    ordens_compra ||--o{ cmp_notas : "ordem_id"
    ordens_compra ||--o{ cmp_recebimentos : "ordem_id"
    ordens_compra ||--o{ ptl_avisos_embarque : "ordem_id"
    ordens_compra ||--o{ cmp_devolucoes : "ordem_id"
    cmp_recebimentos ||--o{ cmp_devolucoes : "recebimento_id"
    cmp_notas |o--o{ cmp_divergencias : "nota_id"
    cmp_oc_itens |o--o{ cmp_divergencias : "oc_item_id"
    ordens_compra ||--o{ cmp_divergencias : "ordem_id"
    cmp_recebimentos |o--o{ cmp_divergencias : "recebimento_id"
    ordens_compra ||--o{ cmp_savings : "ordem_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cmp_devolucoes.fornecedor_id` → `parceiros` (Cadastros); `cmp_devolucoes.local_id` → `locais_estoque` (Estoque e logística); `cmp_notas.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `cmp_notas.entrada_xml_id` → `fis_entradas_xml` (Fiscal); `cmp_notas.fornecedor_id` → `parceiros` (Cadastros); `cmp_notas.natureza_id` → `naturezas_financeiras` (Cadastros); `cmp_oc_itens.cotacao_item_id` → `cotacao_itens` (Compras e portal do solicitante); `cmp_oc_itens.produto_id` → `produtos` (Cadastros); `cmp_oc_itens.requisicao_item_id` → `requisicao_itens` (Compras e portal do solicitante); `cmp_recebimentos.local_id` → `locais_estoque` (Estoque e logística); `cmp_savings.rfq_id` → `cmp_rfqs` (Compras e portal do solicitante); `ordens_compra.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `ordens_compra.cotacao_id` → `cotacoes` (Compras e portal do solicitante); `ordens_compra.fornecedor_id` → `parceiros` (Cadastros); `ordens_compra.local_id` → `locais_estoque` (Estoque e logística); `ordens_compra.natureza_id` → `naturezas_financeiras` (Cadastros); `ordens_compra.requisicao_id` → `requisicoes` (Compras e portal do solicitante); `ptl_avisos_embarque.conta_id` → `ptl_contas` (Comercial, CRM e serviços); `ptl_avisos_embarque.parceiro_id` → `parceiros` (Cadastros).

### 2. ordens_compra e as tabelas que dependem dela

![ordens_compra e as tabelas que dependem dela](diagramas/compras-2.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ordens_compra {
        int id PK
        int filial_id FK
        int requisicao_id FK
        int cotacao_id FK
        int fornecedor_id FK
        int condicao_pagamento_id FK
        int natureza_id FK
        int emitida_por FK
        int local_id FK
    }
    cmp_contrato_liberacoes {
        int id PK
        int contrato_id FK
        int requisicao_id FK
        int ordem_id FK
        int usuario_id FK
    }
    cmp_custos_adicionais {
        int id PK
        int ordem_id FK
        int fornecedor_id FK
    }
    cmp_nc_fornecimento {
        int id PK
        int filial_id FK
        int ordem_id FK
        int fornecedor_id FK
        int oc_item_id FK
        int divergencia_id FK
        int correcao_verificada_por_id FK
        int aberta_por_id FK
    }
    cmp_oc_followups {
        int id PK
        int ordem_id FK
        int escalonado_para FK
        int usuario_id FK
    }
    cmp_oc_propostas_data {
        int id PK
        int ordem_id FK
        int decidido_por_id FK
    }
    cmp_oc_revisoes {
        int id PK
        int ordem_id FK
        int usuario_id FK
    }
    ptl_notas_enviadas {
        int id PK
        int conta_id FK
        int parceiro_id FK
        int ordem_id FK
        int nota_id FK,UK
    }
    ordens_compra |o--o{ cmp_contrato_liberacoes : "ordem_id"
    ordens_compra ||--o{ cmp_custos_adicionais : "ordem_id"
    ordens_compra ||--o{ cmp_nc_fornecimento : "ordem_id"
    ordens_compra ||--o{ cmp_oc_followups : "ordem_id"
    ordens_compra ||--o{ cmp_oc_propostas_data : "ordem_id"
    ordens_compra ||--o{ cmp_oc_revisoes : "ordem_id"
    ordens_compra ||--o{ ptl_notas_enviadas : "ordem_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cmp_contrato_liberacoes.contrato_id` → `cmp_contratos` (Compras e portal do solicitante); `cmp_contrato_liberacoes.requisicao_id` → `requisicoes` (Compras e portal do solicitante); `cmp_custos_adicionais.fornecedor_id` → `parceiros` (Cadastros); `cmp_nc_fornecimento.divergencia_id` → `cmp_divergencias` (Compras e portal do solicitante); `cmp_nc_fornecimento.fornecedor_id` → `parceiros` (Cadastros); `cmp_nc_fornecimento.oc_item_id` → `cmp_oc_itens` (Compras e portal do solicitante); `ordens_compra.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `ordens_compra.cotacao_id` → `cotacoes` (Compras e portal do solicitante); `ordens_compra.fornecedor_id` → `parceiros` (Cadastros); `ordens_compra.local_id` → `locais_estoque` (Estoque e logística); `ordens_compra.natureza_id` → `naturezas_financeiras` (Cadastros); `ordens_compra.requisicao_id` → `requisicoes` (Compras e portal do solicitante); `ptl_notas_enviadas.conta_id` → `ptl_contas` (Comercial, CRM e serviços); `ptl_notas_enviadas.nota_id` → `cmp_notas` (Compras e portal do solicitante); `ptl_notas_enviadas.parceiro_id` → `parceiros` (Cadastros).

### 3. ordens_compra e as tabelas que dependem dela

![ordens_compra e as tabelas que dependem dela](diagramas/compras-3.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ordens_compra {
        int id PK
        int filial_id FK
        int requisicao_id FK
        int cotacao_id FK
        int fornecedor_id FK
        int condicao_pagamento_id FK
        int natureza_id FK
        int emitida_por FK
        int local_id FK
    }
    ptl_ocorrencias {
        int id PK
        int conta_id FK
        int parceiro_id FK
        int coligada_id FK
        int ordem_id FK
    }
    ordens_compra ||--o{ ptl_ocorrencias : "ordem_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ordens_compra.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `ordens_compra.cotacao_id` → `cotacoes` (Compras e portal do solicitante); `ordens_compra.fornecedor_id` → `parceiros` (Cadastros); `ordens_compra.local_id` → `locais_estoque` (Estoque e logística); `ordens_compra.natureza_id` → `naturezas_financeiras` (Cadastros); `ordens_compra.requisicao_id` → `requisicoes` (Compras e portal do solicitante); `ptl_ocorrencias.conta_id` → `ptl_contas` (Comercial, CRM e serviços); `ptl_ocorrencias.parceiro_id` → `parceiros` (Cadastros).

### 4. requisicoes e as tabelas que dependem dela

![requisicoes e as tabelas que dependem dela](diagramas/compras-4.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    requisicoes {
        int id PK
        int filial_id FK
        int solicitante_id FK
        int categoria_id FK
        int centro_custo_id FK
        int natureza_id FK
        int comprador_id FK
        int triado_por FK
    }
    cmp_rfqs {
        int id PK
        int filial_id FK
        int requisicao_id FK
        int categoria_id FK
        int comprador_id FK
        int adjudicada_por FK
    }
    cotacoes {
        int id PK
        int requisicao_id FK
        int fornecedor_id FK
        int condicao_pagamento_id FK
        int rfq_id FK
    }
    por_solicitacoes {
        int id PK
        int coligada_id FK
        int filial_id FK
        int solicitante_id FK
        int departamento_id FK
        int centro_custo_id FK
        int natureza_id FK
        int local_entrega_id FK
        int fornecedor_sugerido_id FK
        int requisicao_id FK
        int titulo_financeiro_id FK
    }
    cmp_compartilhadas {
        int id PK
        int coligada_id FK
        int filial_compradora_id FK
        int requisicao_id FK,UK
        int criado_por FK
    }
    requisicao_itens {
        int id PK
        int requisicao_id FK
        int produto_id FK
    }
    cmp_emergenciais {
        int id PK
        int filial_id FK
        int requisicao_id FK
        int fornecedor_id FK
        int condicao_pagamento_id FK
        int solicitante_id FK
        int aprovador_id FK
    }
    cmp_aprovacao_votos {
        int id PK
        int requisicao_id FK
        int usuario_id FK
        int substituindo_id FK
    }
    requisicoes ||--o{ cmp_rfqs : "requisicao_id"
    requisicoes ||--o{ cotacoes : "requisicao_id"
    cmp_rfqs |o--o{ cotacoes : "rfq_id"
    requisicoes |o--o{ por_solicitacoes : "requisicao_id"
    requisicoes ||--o{ cmp_compartilhadas : "requisicao_id"
    requisicoes ||--o{ requisicao_itens : "requisicao_id"
    requisicoes ||--o{ cmp_emergenciais : "requisicao_id"
    requisicoes ||--o{ cmp_aprovacao_votos : "requisicao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cmp_emergenciais.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `cmp_emergenciais.fornecedor_id` → `parceiros` (Cadastros); `cmp_rfqs.categoria_id` → `cmp_categorias` (Compras e portal do solicitante); `cotacoes.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `cotacoes.fornecedor_id` → `parceiros` (Cadastros); `por_solicitacoes.centro_custo_id` → `centros_custo` (Contábil e controladoria); `por_solicitacoes.departamento_id` → `departamentos` (RH e folha); `por_solicitacoes.fornecedor_sugerido_id` → `parceiros` (Cadastros); `por_solicitacoes.local_entrega_id` → `locais_estoque` (Estoque e logística); `por_solicitacoes.natureza_id` → `naturezas_financeiras` (Cadastros); `por_solicitacoes.titulo_financeiro_id` → `titulos` (Financeiro, tesouraria e cobrança); `requisicao_itens.produto_id` → `produtos` (Cadastros); `requisicoes.categoria_id` → `cmp_categorias` (Compras e portal do solicitante); `requisicoes.centro_custo_id` → `centros_custo` (Contábil e controladoria); `requisicoes.natureza_id` → `naturezas_financeiras` (Cadastros).

### 5. requisicoes e as tabelas que dependem dela

![requisicoes e as tabelas que dependem dela](diagramas/compras-5.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    requisicoes {
        int id PK
        int filial_id FK
        int solicitante_id FK
        int categoria_id FK
        int centro_custo_id FK
        int natureza_id FK
        int comprador_id FK
        int triado_por FK
    }
    cmp_compartilhada_itens {
        int id PK
        int compartilhada_id FK
        int filial_id FK
        int requisicao_origem_id FK
        int produto_id FK
        int local_id FK
    }
    cmp_triagem_checklist {
        int id PK
        int requisicao_id FK
    }
    requisicao_aprovacoes {
        int id PK
        int requisicao_id FK
        int usuario_id FK
    }
    requisicoes ||--o{ cmp_compartilhada_itens : "requisicao_origem_id"
    requisicoes ||--o{ cmp_triagem_checklist : "requisicao_id"
    requisicoes ||--o{ requisicao_aprovacoes : "requisicao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cmp_compartilhada_itens.compartilhada_id` → `cmp_compartilhadas` (Compras e portal do solicitante); `cmp_compartilhada_itens.local_id` → `locais_estoque` (Estoque e logística); `cmp_compartilhada_itens.produto_id` → `produtos` (Cadastros); `requisicoes.categoria_id` → `cmp_categorias` (Compras e portal do solicitante); `requisicoes.centro_custo_id` → `centros_custo` (Contábil e controladoria); `requisicoes.natureza_id` → `naturezas_financeiras` (Cadastros).

### 6. cmp_rfqs e as tabelas que dependem dela

![cmp_rfqs e as tabelas que dependem dela](diagramas/compras-6.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cmp_rfqs {
        int id PK
        int filial_id FK
        int requisicao_id FK
        int categoria_id FK
        int comprador_id FK
        int adjudicada_por FK
    }
    cmp_contratos {
        int id PK
        int coligada_id FK
        int fornecedor_id FK
        int categoria_id FK
        int condicao_pagamento_id FK
        int rfq_id FK
        int ativado_por FK
    }
    cmp_avaliacoes_tecnicas {
        int id PK
        int rfq_id FK
        int cotacao_id FK,UK
        int avaliador_id FK
    }
    cmp_negociacoes {
        int id PK
        int rfq_id FK
        int fornecedor_id FK
        int cotacao_anterior_id FK
        int cotacao_id FK
        int usuario_id FK
    }
    cmp_rfq_convidados {
        int id PK
        int rfq_id FK
        int fornecedor_id FK
    }
    cmp_rfq_envelopes {
        int id PK
        int rfq_id FK,UK
        int aberto_por_id FK
    }
    cmp_rfq_versoes_v10 {
        int id PK
        int rfq_id FK
        int usuario_id FK
    }
    cmp_rfqs |o--o{ cmp_contratos : "rfq_id"
    cmp_rfqs ||--o{ cmp_avaliacoes_tecnicas : "rfq_id"
    cmp_rfqs ||--o{ cmp_negociacoes : "rfq_id"
    cmp_rfqs ||--o{ cmp_rfq_convidados : "rfq_id"
    cmp_rfqs ||--o{ cmp_rfq_envelopes : "rfq_id"
    cmp_rfqs ||--o{ cmp_rfq_versoes_v10 : "rfq_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cmp_avaliacoes_tecnicas.cotacao_id` → `cotacoes` (Compras e portal do solicitante); `cmp_contratos.categoria_id` → `cmp_categorias` (Compras e portal do solicitante); `cmp_contratos.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `cmp_contratos.fornecedor_id` → `parceiros` (Cadastros); `cmp_negociacoes.cotacao_anterior_id` → `cotacoes` (Compras e portal do solicitante); `cmp_negociacoes.cotacao_id` → `cotacoes` (Compras e portal do solicitante); `cmp_negociacoes.fornecedor_id` → `parceiros` (Cadastros); `cmp_rfq_convidados.fornecedor_id` → `parceiros` (Cadastros); `cmp_rfqs.categoria_id` → `cmp_categorias` (Compras e portal do solicitante); `cmp_rfqs.requisicao_id` → `requisicoes` (Compras e portal do solicitante).

### 7. cmp_oc_itens e as tabelas que dependem dela

![cmp_oc_itens e as tabelas que dependem dela](diagramas/compras-7.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cmp_oc_itens {
        int id PK
        int ordem_id FK
        int requisicao_item_id FK
        int cotacao_item_id FK
        int produto_id FK
    }
    cmp_recebimento_itens {
        int id PK
        int recebimento_id FK
        int oc_item_id FK
    }
    cmp_nota_itens {
        int id PK
        int nota_id FK
        int oc_item_id FK
    }
    cmp_oc_linhas_v10 {
        int id PK
        int oc_item_id FK,UK
    }
    cmp_oc_remessas_v10 {
        int id PK
        int oc_item_id FK
        int aviso_id FK
    }
    cmp_saving_itens {
        int id PK
        int saving_id FK
        int oc_item_id FK
    }
    cmp_oc_itens ||--o{ cmp_recebimento_itens : "oc_item_id"
    cmp_oc_itens ||--o{ cmp_nota_itens : "oc_item_id"
    cmp_oc_itens ||--o{ cmp_oc_linhas_v10 : "oc_item_id"
    cmp_oc_itens ||--o{ cmp_oc_remessas_v10 : "oc_item_id"
    cmp_oc_itens ||--o{ cmp_saving_itens : "oc_item_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cmp_nota_itens.nota_id` → `cmp_notas` (Compras e portal do solicitante); `cmp_oc_itens.cotacao_item_id` → `cotacao_itens` (Compras e portal do solicitante); `cmp_oc_itens.ordem_id` → `ordens_compra` (Compras e portal do solicitante); `cmp_oc_itens.produto_id` → `produtos` (Cadastros); `cmp_oc_itens.requisicao_item_id` → `requisicao_itens` (Compras e portal do solicitante); `cmp_oc_remessas_v10.aviso_id` → `ptl_avisos_embarque` (Compras e portal do solicitante); `cmp_recebimento_itens.recebimento_id` → `cmp_recebimentos` (Compras e portal do solicitante); `cmp_saving_itens.saving_id` → `cmp_savings` (Compras e portal do solicitante).

### 8. cmp_ciclos_fornecedor e as tabelas que dependem dela

![cmp_ciclos_fornecedor e as tabelas que dependem dela](diagramas/compras-8.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cmp_ciclos_fornecedor {
        int id PK
        int coligada_id FK
        int fornecedor_id FK
        int responsavel_id FK
    }
    cmp_scorecards {
        int id PK
        int ciclo_id FK
        int regra_id FK
        int publicado_por_id FK
    }
    cmp_excecoes_fornecedor {
        int id PK
        int ciclo_id FK
        int solicitante_id FK
        int aprovado_por_id FK
    }
    cmp_fornecedor_documentos {
        int id PK
        int ciclo_id FK
        int revisado_por_id FK
    }
    cmp_pilotos_fornecedor_v10 {
        int id PK
        int ciclo_id FK
    }
    cmp_planos_melhoria {
        int id PK
        int ciclo_id FK
        int scorecard_id FK
        int validado_por_id FK
    }
    cmp_qualificacoes {
        int id PK
        int ciclo_id FK
        int categoria_id FK
        int aprovado_compras_por_id FK
        int aprovado_qualidade_por_id FK
        int homologacao_id FK
    }
    cmp_ciclos_fornecedor ||--o{ cmp_scorecards : "ciclo_id"
    cmp_ciclos_fornecedor ||--o{ cmp_excecoes_fornecedor : "ciclo_id"
    cmp_ciclos_fornecedor ||--o{ cmp_fornecedor_documentos : "ciclo_id"
    cmp_ciclos_fornecedor ||--o{ cmp_pilotos_fornecedor_v10 : "ciclo_id"
    cmp_ciclos_fornecedor ||--o{ cmp_planos_melhoria : "ciclo_id"
    cmp_scorecards |o--o{ cmp_planos_melhoria : "scorecard_id"
    cmp_ciclos_fornecedor ||--o{ cmp_qualificacoes : "ciclo_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cmp_ciclos_fornecedor.fornecedor_id` → `parceiros` (Cadastros); `cmp_qualificacoes.categoria_id` → `cmp_categorias` (Compras e portal do solicitante); `cmp_qualificacoes.homologacao_id` → `cmp_homologacoes` (Compras e portal do solicitante); `cmp_scorecards.regra_id` → `cmp_regras_scorecard` (Compras e portal do solicitante).

### 9. cmp_categorias e as tabelas que dependem dela

![cmp_categorias e as tabelas que dependem dela](diagramas/compras-9.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cmp_categorias {
        int id PK
        int coligada_id FK
        int comprador_id FK
    }
    cmp_homologacoes {
        int id PK
        int coligada_id FK
        int fornecedor_id FK
        int categoria_id FK
        int solicitante_id FK
        int aprovado_por FK
    }
    cmp_categorias ||--o{ cmp_homologacoes : "categoria_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cmp_homologacoes.fornecedor_id` → `parceiros` (Cadastros).

### 10. cmp_notas e as tabelas que dependem dela

![cmp_notas e as tabelas que dependem dela](diagramas/compras-10.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cmp_notas {
        int id PK
        int filial_id FK
        int ordem_id FK
        int fornecedor_id FK
        int entrada_xml_id FK
        int condicao_pagamento_id FK
        int natureza_id FK
        int liberada_por FK
    }
    cmp_compartilhada_rateios {
        int id PK
        int compartilhada_id FK
        int nota_id FK
        int filial_id FK
    }
    cmp_notas ||--o{ cmp_compartilhada_rateios : "nota_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cmp_compartilhada_rateios.compartilhada_id` → `cmp_compartilhadas` (Compras e portal do solicitante); `cmp_notas.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `cmp_notas.entrada_xml_id` → `fis_entradas_xml` (Fiscal); `cmp_notas.fornecedor_id` → `parceiros` (Cadastros); `cmp_notas.natureza_id` → `naturezas_financeiras` (Cadastros); `cmp_notas.ordem_id` → `ordens_compra` (Compras e portal do solicitante).

### 11. cmp_recebimentos e as tabelas que dependem dela

![cmp_recebimentos e as tabelas que dependem dela](diagramas/compras-11.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cmp_recebimentos {
        int id PK
        int filial_id FK
        int ordem_id FK
        int local_id FK
        varchar chave_idempotencia UK
        int conferente_id FK
    }
    cmp_recebimentos_provisorios_v10 {
        int id PK
        int recebimento_id FK,UK
        int criado_por FK
    }
    cmp_recebimentos ||--o{ cmp_recebimentos_provisorios_v10 : "recebimento_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cmp_recebimentos.local_id` → `locais_estoque` (Estoque e logística); `cmp_recebimentos.ordem_id` → `ordens_compra` (Compras e portal do solicitante).

### 12. cotacoes e as tabelas que dependem dela

![cotacoes e as tabelas que dependem dela](diagramas/compras-12.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cotacoes {
        int id PK
        int requisicao_id FK
        int fornecedor_id FK
        int condicao_pagamento_id FK
        int rfq_id FK
    }
    cotacao_itens {
        int id PK
        int cotacao_id FK
        int requisicao_item_id FK
    }
    cotacoes ||--o{ cotacao_itens : "cotacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cotacao_itens.requisicao_item_id` → `requisicao_itens` (Compras e portal do solicitante); `cotacoes.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `cotacoes.fornecedor_id` → `parceiros` (Cadastros); `cotacoes.requisicao_id` → `requisicoes` (Compras e portal do solicitante); `cotacoes.rfq_id` → `cmp_rfqs` (Compras e portal do solicitante).

### 13. por_solicitacoes e as tabelas que dependem dela

![por_solicitacoes e as tabelas que dependem dela](diagramas/compras-13.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    por_solicitacoes {
        int id PK
        int coligada_id FK
        int filial_id FK
        int solicitante_id FK
        int departamento_id FK
        int centro_custo_id FK
        int natureza_id FK
        int local_entrega_id FK
        int fornecedor_sugerido_id FK
        int requisicao_id FK
        int titulo_financeiro_id FK
    }
    por_solicitacao_itens {
        int id PK
        int solicitacao_id FK
        int produto_id FK
        int centro_custo_id FK
    }
    por_recebimentos {
        int id PK
        int solicitacao_id FK
        int item_id FK
        int usuario_id FK
    }
    por_solicitacao_eventos {
        int id PK
        int solicitacao_id FK
        int usuario_id FK
    }
    por_solicitacao_rateios {
        int id PK
        int solicitacao_id FK
        int centro_custo_id FK
    }
    por_solicitacoes ||--o{ por_solicitacao_itens : "solicitacao_id"
    por_solicitacao_itens |o--o{ por_recebimentos : "item_id"
    por_solicitacoes ||--o{ por_recebimentos : "solicitacao_id"
    por_solicitacoes ||--o{ por_solicitacao_eventos : "solicitacao_id"
    por_solicitacoes ||--o{ por_solicitacao_rateios : "solicitacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `por_solicitacao_itens.centro_custo_id` → `centros_custo` (Contábil e controladoria); `por_solicitacao_itens.produto_id` → `produtos` (Cadastros); `por_solicitacao_rateios.centro_custo_id` → `centros_custo` (Contábil e controladoria); `por_solicitacoes.centro_custo_id` → `centros_custo` (Contábil e controladoria); `por_solicitacoes.departamento_id` → `departamentos` (RH e folha); `por_solicitacoes.fornecedor_sugerido_id` → `parceiros` (Cadastros); `por_solicitacoes.local_entrega_id` → `locais_estoque` (Estoque e logística); `por_solicitacoes.natureza_id` → `naturezas_financeiras` (Cadastros); `por_solicitacoes.requisicao_id` → `requisicoes` (Compras e portal do solicitante); `por_solicitacoes.titulo_financeiro_id` → `titulos` (Financeiro, tesouraria e cobrança).

### 14. cmp_contratos e as tabelas que dependem dela

![cmp_contratos e as tabelas que dependem dela](diagramas/compras-14.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cmp_contratos {
        int id PK
        int coligada_id FK
        int fornecedor_id FK
        int categoria_id FK
        int condicao_pagamento_id FK
        int rfq_id FK
        int ativado_por FK
    }
    cmp_contrato_itens {
        int id PK
        int contrato_id FK
        int produto_id FK
    }
    cmp_contrato_reajustes {
        int id PK
        int contrato_id FK
        int usuario_id FK
    }
    cmp_contratos ||--o{ cmp_contrato_itens : "contrato_id"
    cmp_contratos ||--o{ cmp_contrato_reajustes : "contrato_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cmp_contrato_itens.produto_id` → `produtos` (Cadastros); `cmp_contratos.categoria_id` → `cmp_categorias` (Compras e portal do solicitante); `cmp_contratos.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `cmp_contratos.fornecedor_id` → `parceiros` (Cadastros); `cmp_contratos.rfq_id` → `cmp_rfqs` (Compras e portal do solicitante).

### 15. cmp_homologacoes e as tabelas que dependem dela

![cmp_homologacoes e as tabelas que dependem dela](diagramas/compras-15.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cmp_homologacoes {
        int id PK
        int coligada_id FK
        int fornecedor_id FK
        int categoria_id FK
        int solicitante_id FK
        int aprovado_por FK
    }
    cmp_homologacao_documentos {
        int id PK
        int homologacao_id FK
    }
    cmp_homologacoes ||--o{ cmp_homologacao_documentos : "homologacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cmp_homologacoes.categoria_id` → `cmp_categorias` (Compras e portal do solicitante); `cmp_homologacoes.fornecedor_id` → `parceiros` (Cadastros).

### 16. ptl_avisos_embarque e as tabelas que dependem dela

![ptl_avisos_embarque e as tabelas que dependem dela](diagramas/compras-16.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ptl_avisos_embarque {
        int id PK
        int conta_id FK
        int parceiro_id FK
        int ordem_id FK
    }
    ptl_aviso_volumes {
        int id PK
        int aviso_id FK
    }
    ptl_avisos_embarque ||--o{ ptl_aviso_volumes : "aviso_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ptl_avisos_embarque.conta_id` → `ptl_contas` (Comercial, CRM e serviços); `ptl_avisos_embarque.ordem_id` → `ordens_compra` (Compras e portal do solicitante); `ptl_avisos_embarque.parceiro_id` → `parceiros` (Cadastros).

### 17. cmp_avaliacoes e as tabelas que dependem dela

![cmp_avaliacoes e as tabelas que dependem dela](diagramas/compras-17.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cmp_avaliacoes {
        int id PK
        int coligada_id FK
        int fornecedor_id FK
        int avaliador_id FK
    }
    cmp_avaliacao_metricas {
        int id PK
        int avaliacao_id FK
    }
    cmp_avaliacoes ||--o{ cmp_avaliacao_metricas : "avaliacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cmp_avaliacoes.fornecedor_id` → `parceiros` (Cadastros).

### 18. cmp_devolucoes e as tabelas que dependem dela

![cmp_devolucoes e as tabelas que dependem dela](diagramas/compras-18.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cmp_devolucoes {
        int id PK
        int filial_id FK
        int fornecedor_id FK
        int ordem_id FK
        int recebimento_id FK
        int local_id FK
        int solicitante_id FK
        int inspecionado_por FK
    }
    cmp_devolucao_itens {
        int id PK
        int devolucao_id FK
        int recebimento_item_id FK
        int produto_id FK
    }
    cmp_devolucoes ||--o{ cmp_devolucao_itens : "devolucao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cmp_devolucao_itens.produto_id` → `produtos` (Cadastros); `cmp_devolucao_itens.recebimento_item_id` → `cmp_recebimento_itens` (Compras e portal do solicitante); `cmp_devolucoes.fornecedor_id` → `parceiros` (Cadastros); `cmp_devolucoes.local_id` → `locais_estoque` (Estoque e logística); `cmp_devolucoes.ordem_id` → `ordens_compra` (Compras e portal do solicitante); `cmp_devolucoes.recebimento_id` → `cmp_recebimentos` (Compras e portal do solicitante).

### 19. cmp_emergenciais e as tabelas que dependem dela

![cmp_emergenciais e as tabelas que dependem dela](diagramas/compras-19.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cmp_emergenciais {
        int id PK
        int filial_id FK
        int requisicao_id FK
        int fornecedor_id FK
        int condicao_pagamento_id FK
        int solicitante_id FK
        int aprovador_id FK
    }
    cmp_emergencial_evidencias {
        int id PK
        int emergencial_id FK
    }
    cmp_emergenciais ||--o{ cmp_emergencial_evidencias : "emergencial_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cmp_emergenciais.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `cmp_emergenciais.fornecedor_id` → `parceiros` (Cadastros); `cmp_emergenciais.requisicao_id` → `requisicoes` (Compras e portal do solicitante).

### 20. por_chamados e as tabelas que dependem dela

![por_chamados e as tabelas que dependem dela](diagramas/compras-20.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    por_chamados {
        int id PK
        int coligada_id FK
        int filial_id FK
        int servico_id FK
        int solicitante_id FK
        int executor_id FK
    }
    por_pendencias_chamado {
        int id PK
        int chamado_id FK
        int perguntado_por_id FK
    }
    por_chamados ||--o{ por_pendencias_chamado : "chamado_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `por_chamados.servico_id` → `por_servicos` (Compras e portal do solicitante).

### 21. Tabelas sem ligação direta entre si: alcadas_aprovacao, cmp_eventos, cmp_metas…

![Tabelas sem ligação direta entre si: alcadas_aprovacao, cmp_eventos, cmp_metas…](diagramas/compras-21.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    alcadas_aprovacao {
        int id PK
        int coligada_id FK
        int perfil_id FK
        int aprovador_id FK
        int substituto_id FK
    }
    cmp_eventos {
        int id PK
        int filial_id FK
        int usuario_id FK
    }
    cmp_metas {
        int id PK
        int coligada_id FK
    }
    cmp_parametros_v10 {
        int id PK
        int coligada_id FK,UK
    }
    cmp_regras_scorecard {
        int id PK
        int coligada_id FK
    }
    por_carrinho_itens {
        int id PK
        int usuario_id FK
        int coligada_id FK
        int produto_id FK
    }
    por_servicos {
        int id PK
        int coligada_id FK
    }
    ptl_documentos {
        int id PK
        int conta_id FK
        int parceiro_id FK
        int documento_cadastro_id FK
        int decidido_por FK
    }
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `alcadas_aprovacao.perfil_id` → `perfis` (Segurança (perfis e governança de acessos)); `por_carrinho_itens.produto_id` → `produtos` (Cadastros); `ptl_documentos.conta_id` → `ptl_contas` (Comercial, CRM e serviços); `ptl_documentos.documento_cadastro_id` → `cad_fornecedor_documentos` (Cadastros); `ptl_documentos.parceiro_id` → `parceiros` (Cadastros).

### 22. Tabelas sem ligação direta entre si: ptl_fornecedor_perfis, ptl_mensagens

![Tabelas sem ligação direta entre si: ptl_fornecedor_perfis, ptl_mensagens](diagramas/compras-22.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ptl_fornecedor_perfis {
        int id PK
        int parceiro_id FK,UK
    }
    ptl_mensagens {
        int id PK
        int parceiro_id FK
    }
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ptl_fornecedor_perfis.parceiro_id` → `parceiros` (Cadastros); `ptl_mensagens.parceiro_id` → `parceiros` (Cadastros).

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `alcadas_aprovacao` | `perfil_id` | `perfis` | Segurança (perfis e governança de acessos) |
| `cmp_avaliacoes` | `fornecedor_id` | `parceiros` | Cadastros |
| `cmp_ciclos_fornecedor` | `fornecedor_id` | `parceiros` | Cadastros |
| `cmp_compartilhada_itens` | `local_id` | `locais_estoque` | Estoque e logística |
| `cmp_compartilhada_itens` | `produto_id` | `produtos` | Cadastros |
| `cmp_contrato_itens` | `produto_id` | `produtos` | Cadastros |
| `cmp_contratos` | `condicao_pagamento_id` | `condicoes_pagamento` | Cadastros |
| `cmp_contratos` | `fornecedor_id` | `parceiros` | Cadastros |
| `cmp_custos_adicionais` | `fornecedor_id` | `parceiros` | Cadastros |
| `cmp_devolucao_itens` | `produto_id` | `produtos` | Cadastros |
| `cmp_devolucoes` | `fornecedor_id` | `parceiros` | Cadastros |
| `cmp_devolucoes` | `local_id` | `locais_estoque` | Estoque e logística |
| `cmp_emergenciais` | `condicao_pagamento_id` | `condicoes_pagamento` | Cadastros |
| `cmp_emergenciais` | `fornecedor_id` | `parceiros` | Cadastros |
| `cmp_homologacoes` | `fornecedor_id` | `parceiros` | Cadastros |
| `cmp_nc_fornecimento` | `fornecedor_id` | `parceiros` | Cadastros |
| `cmp_negociacoes` | `fornecedor_id` | `parceiros` | Cadastros |
| `cmp_notas` | `condicao_pagamento_id` | `condicoes_pagamento` | Cadastros |
| `cmp_notas` | `entrada_xml_id` | `fis_entradas_xml` | Fiscal |
| `cmp_notas` | `fornecedor_id` | `parceiros` | Cadastros |
| `cmp_notas` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `cmp_oc_itens` | `produto_id` | `produtos` | Cadastros |
| `cmp_recebimentos` | `local_id` | `locais_estoque` | Estoque e logística |
| `cmp_rfq_convidados` | `fornecedor_id` | `parceiros` | Cadastros |
| `cotacoes` | `condicao_pagamento_id` | `condicoes_pagamento` | Cadastros |
| `cotacoes` | `fornecedor_id` | `parceiros` | Cadastros |
| `ordens_compra` | `condicao_pagamento_id` | `condicoes_pagamento` | Cadastros |
| `ordens_compra` | `fornecedor_id` | `parceiros` | Cadastros |
| `ordens_compra` | `local_id` | `locais_estoque` | Estoque e logística |
| `ordens_compra` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `por_carrinho_itens` | `produto_id` | `produtos` | Cadastros |
| `por_solicitacao_itens` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `por_solicitacao_itens` | `produto_id` | `produtos` | Cadastros |
| `por_solicitacao_rateios` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `por_solicitacoes` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `por_solicitacoes` | `departamento_id` | `departamentos` | RH e folha |
| `por_solicitacoes` | `fornecedor_sugerido_id` | `parceiros` | Cadastros |
| `por_solicitacoes` | `local_entrega_id` | `locais_estoque` | Estoque e logística |
| `por_solicitacoes` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `por_solicitacoes` | `titulo_financeiro_id` | `titulos` | Financeiro, tesouraria e cobrança |
| `ptl_avisos_embarque` | `conta_id` | `ptl_contas` | Comercial, CRM e serviços |
| `ptl_avisos_embarque` | `parceiro_id` | `parceiros` | Cadastros |
| `ptl_documentos` | `conta_id` | `ptl_contas` | Comercial, CRM e serviços |
| `ptl_documentos` | `documento_cadastro_id` | `cad_fornecedor_documentos` | Cadastros |
| `ptl_documentos` | `parceiro_id` | `parceiros` | Cadastros |
| `ptl_fornecedor_perfis` | `parceiro_id` | `parceiros` | Cadastros |
| `ptl_mensagens` | `parceiro_id` | `parceiros` | Cadastros |
| `ptl_notas_enviadas` | `conta_id` | `ptl_contas` | Comercial, CRM e serviços |
| `ptl_notas_enviadas` | `parceiro_id` | `parceiros` | Cadastros |
| `ptl_ocorrencias` | `conta_id` | `ptl_contas` | Comercial, CRM e serviços |
| `ptl_ocorrencias` | `parceiro_id` | `parceiros` | Cadastros |
| `requisicao_itens` | `produto_id` | `produtos` | Cadastros |
| `requisicoes` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `requisicoes` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `est_agenda_doca_v10` | `ordem_id` | `ordens_compra` | Estoque e logística (entra) |
| `est_entradas_previstas_v10` | `aviso_id` | `ptl_avisos_embarque` | Estoque e logística (entra) |
| `est_entradas_previstas_v10` | `ordem_id` | `ordens_compra` | Estoque e logística (entra) |
| `est_reposicao_sugestoes` | `requisicao_id` | `requisicoes` | Estoque e logística (entra) |
| `log_container_cargas` | `ordem_compra_id` | `ordens_compra` | Estoque e logística (entra) |
| `prd_mrp` | `requisicao_id` | `requisicoes` | Produção e MRP (entra) |
| `prd_mrp_recomendacoes` | `requisicao_id` | `requisicoes` | Produção e MRP (entra) |
| `prj_requisicoes` | `requisicao_id` | `requisicoes` | Projetos e obras (entra) |

## Dicionário das tabelas

### alcadas_aprovacao

Nível de aprovação por faixa de valor (release strategy).

Únicas em conjunto: (coligada_id, ordem)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `ordem` | INTEGER | sim |  |  | Ordem. 1, 2, 3... sobe nessa sequência |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição. ex.: "Diretor", "CEO" |
| `valor_minimo` | NUMERIC(15, 2) | sim |  | 0 | Valor mínimo. exige este nível se total >= valor |
| `perfil_id` | INTEGER | não | FK → `perfis.id` |  | Perfil → perfis.id. quem pode aprovar neste nível |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id. ou um aprovador específico |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `quorum` | INTEGER | sim |  | 1 | Quorum. aprovação paralela: quantos aprovadores distintos o nível exige (1 = um só) |
| `substituto_id` | INTEGER | não | FK → `usuarios.id` |  | Substituto → usuarios.id. substituto do aprovador (férias, ausência) até a data; a delegação do workflow também vale |
| `substituto_ate` | DATE | não |  |  | Substituto ate |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_aprovacao_votos

Decisão individual num nível de alçada (aprovação paralela com quórum e substituto).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `requisicao_id` | INTEGER | sim | FK → `requisicoes.id` (ao excluir: CASCADE) · índice |  | Requisição → requisicoes.id |
| `ordem` | INTEGER | sim |  |  | Ordem |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `substituindo_id` | INTEGER | não | FK → `usuarios.id` |  | Substituindo → usuarios.id |
| `decisao` | VARCHAR(10) | sim |  |  | Decisao. APROVADO / REPROVADO |
| `parecer` | VARCHAR(255) | não |  |  | Parecer |
| `data_hora` | DATETIME | sim | · índice | now | Data hora |

### cmp_avaliacao_metricas

Cmp avaliacao metricas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `avaliacao_id` | INTEGER | sim | FK → `cmp_avaliacoes.id` (ao excluir: CASCADE) · índice |  | Avaliacao → cmp_avaliacoes.id |
| `metrica` | VARCHAR(20) | sim |  |  | Metrica. PRAZO / QUALIDADE / PRECO / REINCIDENCIA |
| `peso` | INTEGER | sim |  |  | Peso |
| `nota` | NUMERIC(5, 2) | não |  |  | Nota. 0 a 100; vazio = sem dado no período |
| `evidencia` | VARCHAR(255) | não |  |  | Evidencia |

### cmp_avaliacoes

Avaliação periódica do fornecedor com métricas apuradas das compras, recebimentos e divergências.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `fornecedor_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Fornecedor (parceiros.id) |
| `inicio` | DATE | sim |  |  | Início |
| `fim` | DATE | sim |  |  | Fim |
| `entrega_no_prazo` | NUMERIC(5, 2) | não |  |  | Entrega no prazo |
| `qualidade` | NUMERIC(5, 2) | não |  |  | Qualidade |
| `reincidencias` | INTEGER | sim |  | 0 | Reincidencias |
| `preco_competitivo` | NUMERIC(5, 2) | não |  |  | Preço competitivo |
| `nota_final` | NUMERIC(5, 2) | sim |  | 0 | Nota final |
| `plano_de_acao` | TEXT | não |  |  | Plano de acao |
| `situacao_homologacao` | VARCHAR(12) | sim |  | MANTER | Situação homologacao. MANTER / ACOMPANHAR / SUSPENDER |
| `status` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação. RASCUNHO / CONCLUIDA |
| `avaliador_id` | INTEGER | não | FK → `usuarios.id` |  | Avaliador → usuarios.id |
| `avaliacao_cadastro_id` | INTEGER | não |  |  | Avaliacao cadastro. avaliação gravada no cadastro do fornecedor (mestres) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_avaliacoes_tecnicas

Cmp avaliacoes tecnicas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `rfq_id` | INTEGER | sim | FK → `cmp_rfqs.id` · índice |  | Rfq → cmp_rfqs.id |
| `cotacao_id` | INTEGER | sim | FK UK → `cotacoes.id` |  | Cotação → cotacoes.id |
| `resultado` | VARCHAR(13) | sim |  |  | Resultado. CONFORME / NAO_CONFORME |
| `parecer` | TEXT | sim |  |  | Parecer |
| `avaliador_id` | INTEGER | sim | FK → `usuarios.id` |  | Avaliador → usuarios.id |
| `avaliado_em` | DATETIME | sim |  |  | Avaliado em |

### cmp_categorias

Gestão de categorias:

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `comprador_id` | INTEGER | não | FK → `usuarios.id` |  | Comprador → usuarios.id |
| `estrategia` | TEXT | não |  |  | Estrategia |
| `minimo_fornecedores` | INTEGER | sim |  | 1 | Mínimo fornecedores. convidados exigidos na RFQ |
| `exige_homologacao` | BOOLEAN | sim |  | False | Exige homologacao. só fornecedor homologado na categoria |
| `documentos_exigidos` | VARCHAR(300) | não |  |  | Documentos exigidos. tipos separados por vírgula |
| `tolerancia_preco` | NUMERIC(5, 2) | sim |  | 0 | Tolerancia preço. % aceito na nota × OC |
| `tolerancia_recebimento` | NUMERIC(5, 2) | sim |  | 0 | Tolerancia recebimento. % de excesso aceito |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `risco` | VARCHAR(6) | não |  |  | Risco. BAIXO / MEDIO / ALTO |
| `tipo_estrategia` | VARCHAR(14) | não |  |  | Tipo estrategia. ROTINA / ALAVANCAGEM / GARGALO / ESTRATEGICO |
| `revisao_dias` | INTEGER | não |  |  | Revisao dias |
| `ultima_revisao` | DATE | não |  |  | Última revisao |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_ciclos_fornecedor

Cmp ciclos fornecedor

Únicas em conjunto: (coligada_id, fornecedor_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `fornecedor_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Fornecedor (parceiros.id) |
| `estado` | VARCHAR(20) | sim | · índice | CANDIDATO | Situação no fluxo |
| `responsavel_id` | INTEGER | sim | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `risco` | VARCHAR(6) | sim |  | MEDIO | Risco. BAIXO / MEDIO / ALTO |
| `categorias` | JSON | sim |  | list | Categorias. escopo do convite (ids de cmp_categorias) |
| `convite_hash` | VARCHAR(64) | não | · índice |  | Convite hash |
| `convite_expira` | DATETIME | não |  |  | Convite expira |
| `motivo` | TEXT | não |  |  | Motivo |
| `historico` | JSON | sim |  | list | Histórico |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_compartilhada_itens

Distribuição: produto × filial de destino, com o local e a data de entrega pedida.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `compartilhada_id` | INTEGER | sim | FK → `cmp_compartilhadas.id` (ao excluir: CASCADE) · índice |  | Compartilhada → cmp_compartilhadas.id |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `requisicao_origem_id` | INTEGER | sim | FK → `requisicoes.id` |  | Requisição origem → requisicoes.id |
| `produto_id` | INTEGER | não | FK → `produtos.id` |  | Produto (produtos.id) |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `unidade` | VARCHAR(6) | sim |  | UN | Unidade |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `local_id` | INTEGER | não | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `data_entrega` | DATE | não |  |  | Data entrega |

### cmp_compartilhada_rateios

Parte de cada filial no título da nota do fornecedor (pela quantidade aceita na filial × preço).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `compartilhada_id` | INTEGER | sim | FK → `cmp_compartilhadas.id` · índice |  | Compartilhada → cmp_compartilhadas.id |
| `nota_id` | INTEGER | sim | FK → `cmp_notas.id` · índice |  | Nota → cmp_notas.id |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `percentual` | NUMERIC(9, 4) | sim |  |  | Percentual |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `titulos` | VARCHAR(200) | não |  |  | Títulos. ids dos títulos a pagar gerados na filial |

### cmp_compartilhadas

Cmp compartilhadas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_compradora_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial compradora → filiais.id |
| `numero` | INTEGER | sim | · índice |  | Número |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `requisicao_id` | INTEGER | sim | FK UK → `requisicoes.id` |  | Requisição → requisicoes.id. a consolidada |
| `status` | VARCHAR(10) | sim | · índice | ATIVA | Situação. ATIVA / CANCELADA |
| `motivo_cancelamento` | VARCHAR(255) | não |  |  | Motivo cancelamento |
| `criado_por` | INTEGER | não | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_contrato_itens

Cmp contrato itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `cmp_contratos.id` (ao excluir: CASCADE) · índice |  | Contrato → cmp_contratos.id |
| `produto_id` | INTEGER | não | FK → `produtos.id` |  | Produto (produtos.id) |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `unidade` | VARCHAR(6) | sim |  | UN | Unidade |
| `quantidade_contratada` | NUMERIC(15, 4) | sim |  |  | Quantidade contratada |
| `preco_negociado` | NUMERIC(15, 4) | sim |  |  | Preço negociado |
| `aliquota_ipi` | NUMERIC(7, 4) | sim |  | 0 | Alíquota ipi |
| `quantidade_consumida` | NUMERIC(15, 4) | sim |  | 0 | Quantidade consumida |

### cmp_contrato_liberacoes

Cmp contrato liberacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `cmp_contratos.id` (ao excluir: CASCADE) · índice |  | Contrato → cmp_contratos.id |
| `numero` | INTEGER | sim |  |  | Número |
| `requisicao_id` | INTEGER | sim | FK → `requisicoes.id` |  | Requisição → requisicoes.id |
| `ordem_id` | INTEGER | não | FK → `ordens_compra.id` |  | Ordem → ordens_compra.id |
| `data` | DATE | sim |  |  | Data |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |

### cmp_contrato_reajustes

Cmp contrato reajustes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `cmp_contratos.id` (ao excluir: CASCADE) · índice |  | Contrato → cmp_contratos.id |
| `data` | DATE | sim |  |  | Data |
| `percentual` | NUMERIC(7, 4) | sim |  |  | Percentual |
| `motivo` | VARCHAR(255) | sim |  |  | Motivo |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |

### cmp_contratos

Contrato de fornecimento (source-to-contract):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `fornecedor_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Fornecedor (parceiros.id) |
| `categoria_id` | INTEGER | não | FK → `cmp_categorias.id` |  | Categoria → cmp_categorias.id |
| `objeto` | VARCHAR(200) | sim |  |  | Objeto |
| `vigencia_inicio` | DATE | sim |  |  | Vigência início |
| `vigencia_fim` | DATE | sim |  |  | Vigência fim |
| `indice_reajuste` | VARCHAR(20) | não |  |  | Índice reajuste. IPCA / IGPM / INPC / FIXO |
| `data_reajuste` | DATE | não |  |  | Data reajuste |
| `tolerancia_consumo` | NUMERIC(5, 2) | sim |  | 0 | Tolerancia consumo. % acima do contratado |
| `condicao_pagamento_id` | INTEGER | não | FK → `condicoes_pagamento.id` |  | Condição pagamento → condicoes_pagamento.id |
| `prazo_entrega_dias` | INTEGER | sim |  | 0 | Prazo entrega dias |
| `rfq_id` | INTEGER | não | FK → `cmp_rfqs.id` |  | Rfq → cmp_rfqs.id |
| `status` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação |
| `ativado_por` | INTEGER | não | FK → `usuarios.id` |  | Ativado por → usuarios.id. RASCUNHO / VIGENTE / SUSPENSO / ENCERRADO |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_custos_adicionais

Frete, seguro e despesas de importação rateados no custo de entrada dos itens da OC.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ordem_id` | INTEGER | sim | FK → `ordens_compra.id` (ao excluir: CASCADE) · índice |  | Ordem → ordens_compra.id |
| `tipo` | VARCHAR(20) | sim |  |  | Tipo |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição. FRETE / SEGURO / IMPOSTO_IMPORTACAO / DESPESA_ADUANEIRA / ARMAZENAGEM / OUTROS |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor. em reais |
| `criterio` | VARCHAR(10) | sim |  | VALOR | Criterio. VALOR / QUANTIDADE |
| `fornecedor_id` | INTEGER | não | FK → `parceiros.id` |  | Fornecedor (parceiros.id). prestador (gera título) |
| `vencimento` | DATE | não |  |  | Vencimento |
| `gerou_titulo` | BOOLEAN | sim |  | False | Gerou título |

### cmp_devolucao_itens

Cmp devolucao itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `devolucao_id` | INTEGER | sim | FK → `cmp_devolucoes.id` (ao excluir: CASCADE) · índice |  | Devolucao → cmp_devolucoes.id |
| `recebimento_item_id` | INTEGER | sim | FK → `cmp_recebimento_itens.id` |  | Recebimento item → cmp_recebimento_itens.id |
| `produto_id` | INTEGER | não | FK → `produtos.id` |  | Produto (produtos.id) |
| `lote` | VARCHAR(40) | não |  |  | Lote |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `valor_unitario` | NUMERIC(15, 4) | sim |  |  | Valor unitário |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |

### cmp_devolucoes

Devolução ao fornecedor:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `fornecedor_id` | INTEGER | sim | FK → `parceiros.id` |  | Fornecedor (parceiros.id) |
| `ordem_id` | INTEGER | sim | FK → `ordens_compra.id` |  | Ordem → ordens_compra.id |
| `recebimento_id` | INTEGER | sim | FK → `cmp_recebimentos.id` |  | Recebimento → cmp_recebimentos.id |
| `local_id` | INTEGER | não | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `motivo` | VARCHAR(255) | sim |  |  | Motivo |
| `tratamento` | VARCHAR(10) | sim |  | CREDITO | Tratamento. CREDITO / REPOSICAO |
| `status` | VARCHAR(12) | sim | · índice | SOLICITADA | Situação |
| `solicitante_id` | INTEGER | não | FK → `usuarios.id` |  | Solicitante → usuarios.id. SOLICITADA / INSPECIONADA / AUTORIZADA / EXPEDIDA / CANCELADA |
| `inspecao_resultado` | VARCHAR(500) | não |  |  | Inspeção resultado |
| `inspecionado_por` | INTEGER | não | FK → `usuarios.id` |  | Inspecionado por → usuarios.id |
| `inspecionado_em` | DATETIME | não |  |  | Inspecionado em |
| `autorizacao_fornecedor` | VARCHAR(40) | não |  |  | Autorizacao fornecedor |
| `documento_fiscal_retorno` | VARCHAR(44) | não |  |  | Documento fiscal retorno |
| `data_expedicao` | DATE | não |  |  | Data expedicao |
| `credito_esperado` | NUMERIC(15, 2) | sim |  | 0 | Crédito esperado |
| `motivo_cancelamento` | VARCHAR(255) | não |  |  | Motivo cancelamento |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_divergencias

Ocorrência de divergência no recebimento ou na nota, com tratamento e decisão rastreados.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `ordem_id` | INTEGER | sim | FK → `ordens_compra.id` · índice |  | Ordem → ordens_compra.id |
| `recebimento_id` | INTEGER | não | FK → `cmp_recebimentos.id` |  | Recebimento → cmp_recebimentos.id |
| `nota_id` | INTEGER | não | FK → `cmp_notas.id` |  | Nota → cmp_notas.id |
| `oc_item_id` | INTEGER | não | FK → `cmp_oc_itens.id` |  | Oc item → cmp_oc_itens.id |
| `tipo` | VARCHAR(14) | sim |  |  | Tipo. QUANTIDADE / PRECO / TRIBUTO / AVARIA / FALTA |
| `campo` | VARCHAR(40) | sim |  |  | Campo |
| `valor_oc` | NUMERIC(15, 4) | sim |  | 0 | Valor oc |
| `valor_nf` | NUMERIC(15, 4) | sim |  | 0 | Valor nf. nota ou contado, conforme a origem |
| `diferenca` | NUMERIC(15, 4) | sim |  | 0 | Diferenca |
| `tratamento_proposto` | VARCHAR(255) | não |  |  | Tratamento proposto |
| `decisao` | VARCHAR(18) | sim |  | PENDENTE | Decisao |
| `status` | VARCHAR(10) | sim | · índice | ABERTA | Situação. ABERTA / RESOLVIDA |
| `observacao` | VARCHAR(500) | não |  |  | Observação |
| `resolvida_por` | INTEGER | não | FK → `usuarios.id` |  | Resolvida por → usuarios.id |
| `resolvida_em` | DATETIME | não |  |  | Resolvida em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_emergenciais

Compra emergencial: justificativa, evidências e aprovação extraordinária segregada.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `requisicao_id` | INTEGER | sim | FK → `requisicoes.id` · índice |  | Requisição → requisicoes.id |
| `justificativa` | TEXT | sim |  |  | Justificativa |
| `urgencia_maxima` | BOOLEAN | sim |  | False | Urgencia maxima |
| `risco_interrupcao` | VARCHAR(255) | sim |  |  | Risco interrupcao |
| `fornecedor_id` | INTEGER | sim | FK → `parceiros.id` |  | Fornecedor (parceiros.id) |
| `fornecedor_excepcional` | BOOLEAN | sim |  | False | Fornecedor excepcional. fora do cadastro habitual da categoria |
| `cotacao_dispensada` | BOOLEAN | sim |  | True | Cotação dispensada |
| `motivo_dispensa` | VARCHAR(255) | não |  |  | Motivo dispensa |
| `prazo_resposta_horas` | INTEGER | sim |  | 4 | Prazo resposta horas |
| `condicao_pagamento_id` | INTEGER | não | FK → `condicoes_pagamento.id` |  | Condição pagamento → condicoes_pagamento.id |
| `status` | VARCHAR(12) | sim | · índice | SOLICITADA | Situação |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id. SOLICITADA / APROVADA / REPROVADA / OC_EMITIDA |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `parecer` | VARCHAR(500) | não |  |  | Parecer |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_emergencial_evidencias

Cmp emergencial evidencias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `emergencial_id` | INTEGER | sim | FK → `cmp_emergenciais.id` (ao excluir: CASCADE) · índice |  | Emergencial → cmp_emergenciais.id |
| `documento` | VARCHAR(150) | sim |  |  | Documento |
| `motivo` | VARCHAR(255) | sim |  |  | Motivo |
| `responsavel` | VARCHAR(120) | sim |  |  | Responsável |

### cmp_eventos

Trilha de auditoria dos documentos de compras (linha do tempo da visão P2P).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | não | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `documento_tipo` | VARCHAR(14) | sim | · índice |  | Documento tipo |
| `documento_id` | INTEGER | sim | · índice |  | Documento. REQUISICAO / RFQ / OC / RECEBIMENTO / NOTA / DEVOLUCAO / CONTRATO / EMERGENCIAL / HOMOLOGACAO / SAVING |
| `requisicao_id` | INTEGER | não | · índice |  | Requisição |
| `acao` | VARCHAR(40) | sim |  |  | Acao |
| `descricao` | VARCHAR(500) | sim |  |  | Descrição |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `data_hora` | DATETIME | sim | · índice | now | Data hora |

### cmp_excecoes_fornecedor

Exceção registrada para comprar de fornecedor bloqueado (F05):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ciclo_id` | INTEGER | sim | FK → `cmp_ciclos_fornecedor.id` · índice |  | Ciclo → cmp_ciclos_fornecedor.id |
| `motivo` | TEXT | sim |  |  | Motivo |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `aprovado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id |
| `validade` | DATE | sim |  |  | Validade |
| `usos_maximos` | INTEGER | sim |  | 1 | Usos maximos |
| `usos` | INTEGER | sim |  | 0 | Usos |
| `status` | VARCHAR(10) | sim |  | SOLICITADA | Situação. SOLICITADA / APROVADA / RECUSADA / ESGOTADA |
| `criada_em` | DATETIME | sim |  |  | Criada em |

### cmp_fornecedor_documentos

Cmp fornecedor documentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ciclo_id` | INTEGER | sim | FK → `cmp_ciclos_fornecedor.id` (ao excluir: CASCADE) · índice |  | Ciclo → cmp_ciclos_fornecedor.id |
| `tipo` | VARCHAR(40) | sim |  |  | Tipo |
| `emissao` | DATE | sim |  |  | Emissão |
| `validade` | DATE | não |  |  | Validade |
| `nome` | VARCHAR(200) | sim |  |  | Nome |
| `tamanho` | INTEGER | sim |  |  | Tamanho |
| `sha256` | VARCHAR(64) | sim |  |  | Sha256 |
| `conteudo` | BLOB | sim |  |  | Conteudo |
| `origem` | VARCHAR(8) | sim |  |  | Origem. CONVITE / INTERNO |
| `enviado_em` | DATETIME | sim |  |  | Enviado em |
| `status` | VARCHAR(9) | sim |  | PENDENTE | Situação. PENDENTE / VALIDO / REJEITADO |
| `revisado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Revisado por → usuarios.id |
| `motivo` | VARCHAR(300) | não |  |  | Motivo |

### cmp_homologacao_documentos

Cmp homologacao documentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `homologacao_id` | INTEGER | sim | FK → `cmp_homologacoes.id` (ao excluir: CASCADE) · índice |  | Homologacao → cmp_homologacoes.id |
| `tipo` | VARCHAR(40) | sim |  |  | Tipo |
| `validade` | DATE | não |  |  | Validade |
| `arquivo_nome` | VARCHAR(150) | não |  |  | Arquivo nome |
| `status` | VARCHAR(10) | sim |  | PENDENTE | Situação. PENDENTE / VALIDO / VENCIDO / REJEITADO |

### cmp_homologacoes

Homologação do fornecedor numa categoria de compra, com documentos de conformidade.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `fornecedor_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Fornecedor (parceiros.id) |
| `categoria_id` | INTEGER | sim | FK → `cmp_categorias.id` · índice |  | Categoria → cmp_categorias.id |
| `risco_compliance` | VARCHAR(6) | sim |  | MEDIO | Risco compliance. BAIXO / MEDIO / ALTO |
| `avaliacao_qualidade` | INTEGER | não |  |  | Avaliacao qualidade. 0 a 100 |
| `dados_bancarios_confirmados` | BOOLEAN | sim |  | False | Dados bancarios confirmados |
| `status` | VARCHAR(12) | sim | · índice | EM_ANALISE | Situação |
| `validade` | DATE | não |  |  | Validade. EM_ANALISE / APROVADA / REPROVADA / SUSPENSA |
| `parecer` | VARCHAR(500) | não |  |  | Parecer |
| `solicitante_id` | INTEGER | não | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `aprovado_por` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_metas

Cmp metas

Únicas em conjunto: (coligada_id, indicador, periodo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `indicador` | VARCHAR(30) | sim |  |  | Indicador |
| `periodo` | VARCHAR(7) | sim |  |  | Período. AAAA-MM |
| `meta` | NUMERIC(15, 2) | sim |  |  | Meta |

### cmp_nc_fornecimento

Cmp nc fornecimento

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `ordem_id` | INTEGER | sim | FK → `ordens_compra.id` · índice |  | Ordem → ordens_compra.id |
| `fornecedor_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Fornecedor (parceiros.id) |
| `oc_item_id` | INTEGER | não | FK → `cmp_oc_itens.id` |  | Oc item → cmp_oc_itens.id |
| `divergencia_id` | INTEGER | não | FK → `cmp_divergencias.id` |  | Divergencia → cmp_divergencias.id |
| `tipo` | VARCHAR(14) | sim |  |  | Tipo. AVARIA / FALTA / QUALIDADE / ESPECIFICACAO / PRAZO / DOCUMENTO |
| `descricao` | TEXT | sim |  |  | Descrição |
| `quantidade` | NUMERIC(15, 4) | sim |  | 0 | Quantidade |
| `estado` | VARCHAR(20) | sim |  | ABERTA | Situação no fluxo |
| `decisao_mercadoria` | VARCHAR(22) | não |  |  | Decisao mercadoria. ABERTA / CONTESTADA / AGUARDANDO_CORRECAO / CORRECAO_INFORMADA / ENCERRADA |
| `valor_abatimento` | NUMERIC(15, 2) | não |  |  | Valor abatimento |
| `correcao_exigida` | TEXT | não |  |  | Correcao exigida |
| `prazo_correcao` | DATE | não |  |  | Prazo correcao |
| `correcao_informada` | TEXT | não |  |  | Correcao informada |
| `correcao_verificada_por_id` | INTEGER | não | FK → `usuarios.id` |  | Correcao verificada por → usuarios.id |
| `contestacao` | TEXT | não |  |  | Contestacao |
| `resposta_contestacao` | TEXT | não |  |  | Resposta contestacao |
| `aberta_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Aberta por → usuarios.id |
| `historico` | JSON | sim |  | list | Histórico |
| `criada_em` | DATETIME | sim |  |  | Criada em |
| `versao` | INTEGER | sim |  | 1 | Versão |

### cmp_negociacoes

Histórico de contrapropostas por fornecedor e rodada.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `rfq_id` | INTEGER | sim | FK → `cmp_rfqs.id` (ao excluir: CASCADE) · índice |  | Rfq → cmp_rfqs.id |
| `fornecedor_id` | INTEGER | sim | FK → `parceiros.id` |  | Fornecedor (parceiros.id) |
| `rodada` | INTEGER | sim |  |  | Rodada |
| `cotacao_anterior_id` | INTEGER | não | FK → `cotacoes.id` |  | Cotação anterior → cotacoes.id |
| `cotacao_id` | INTEGER | sim | FK → `cotacoes.id` |  | Cotação → cotacoes.id |
| `preco_inicial` | NUMERIC(15, 2) | sim |  |  | Preço inicial |
| `preco_anterior` | NUMERIC(15, 2) | sim |  |  | Preço anterior |
| `preco_atual` | NUMERIC(15, 2) | sim |  |  | Preço atual |
| `reducao` | NUMERIC(15, 2) | sim |  |  | Reducao |
| `novo_prazo_dias` | INTEGER | sim |  |  | Novo prazo dias |
| `concessoes` | VARCHAR(255) | não |  |  | Concessoes |
| `acordo_comercial` | VARCHAR(255) | não |  |  | Acordo comercial |
| `observacao` | VARCHAR(500) | sim |  |  | Observação |
| `data_negociacao` | DATE | sim |  |  | Data negociacao |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |

### cmp_nota_itens

Cmp nota itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `nota_id` | INTEGER | sim | FK → `cmp_notas.id` (ao excluir: CASCADE) · índice |  | Nota → cmp_notas.id |
| `oc_item_id` | INTEGER | sim | FK → `cmp_oc_itens.id` |  | Oc item → cmp_oc_itens.id |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `preco_unitario` | NUMERIC(15, 4) | sim |  |  | Preço unitário |
| `aliquota_ipi` | NUMERIC(7, 4) | sim |  | 0 | Alíquota ipi |
| `aliquota_icms` | NUMERIC(7, 4) | sim |  | 0 | Alíquota icms |
| `valor_total` | NUMERIC(15, 2) | sim |  |  | Valor total |
| `valor_ipi` | NUMERIC(15, 2) | sim |  | 0 | Valor ipi |
| `valor_icms` | NUMERIC(15, 2) | sim |  | 0 | Valor icms |

### cmp_notas

Nota do fornecedor conferida em três vias (pedido × recebimento × nota) antes de virar título.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `ordem_id` | INTEGER | sim | FK → `ordens_compra.id` · índice |  | Ordem → ordens_compra.id |
| `fornecedor_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Fornecedor (parceiros.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `serie` | VARCHAR(3) | sim |  | 1 | Serie |
| `chave` | VARCHAR(44) | não | · índice |  | Chave |
| `emissao` | DATE | sim |  |  | Emissão |
| `entrada_xml_id` | INTEGER | não | FK → `fis_entradas_xml.id` |  | Entrada xml → fis_entradas_xml.id |
| `condicao_pagamento_id` | INTEGER | não | FK → `condicoes_pagamento.id` |  | Condição pagamento → condicoes_pagamento.id |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `valor_produtos` | NUMERIC(15, 2) | sim |  | 0 | Valor produtos |
| `valor_ipi` | NUMERIC(15, 2) | sim |  | 0 | Valor ipi |
| `valor_icms` | NUMERIC(15, 2) | sim |  | 0 | Valor icms |
| `valor_frete` | NUMERIC(15, 2) | sim |  | 0 | Valor frete |
| `valor_total` | NUMERIC(15, 2) | sim |  | 0 | Valor total |
| `status` | VARCHAR(14) | sim | · índice | EM_CONFERENCIA | Situação |
| `liberada_em` | DATETIME | não |  |  | Liberada em. EM_CONFERENCIA / DIVERGENTE / CONFERIDA / LIBERADA / CANCELADA |
| `liberada_por` | INTEGER | não | FK → `usuarios.id` |  | Liberada por → usuarios.id |
| `motivo_cancelamento` | VARCHAR(255) | não |  |  | Motivo cancelamento |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_oc_followups

Cmp oc followups

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ordem_id` | INTEGER | sim | FK → `ordens_compra.id` (ao excluir: CASCADE) · índice |  | Ordem → ordens_compra.id |
| `data_hora` | DATETIME | sim | · índice | now | Data hora |
| `tipo` | VARCHAR(14) | sim |  |  | Tipo. CONTATO / REPROGRAMACAO / ATRASO / ESCALONAMENTO / CONFIRMACAO |
| `ocorrencia` | VARCHAR(500) | sim |  |  | Ocorrencia |
| `nova_previsao` | DATE | não |  |  | Nova previsão |
| `escalonado_para` | INTEGER | não | FK → `usuarios.id` |  | Escalonado para → usuarios.id |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |

### cmp_oc_itens

Item da OC com as dimensões independentes:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ordem_id` | INTEGER | sim | FK → `ordens_compra.id` (ao excluir: CASCADE) · índice |  | Ordem → ordens_compra.id |
| `item` | INTEGER | sim |  |  | Item |
| `requisicao_item_id` | INTEGER | não | FK → `requisicao_itens.id` |  | Requisição item → requisicao_itens.id |
| `cotacao_item_id` | INTEGER | não | FK → `cotacao_itens.id` |  | Cotação item → cotacao_itens.id |
| `produto_id` | INTEGER | não | FK → `produtos.id` |  | Produto (produtos.id) |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `unidade` | VARCHAR(6) | sim |  | UN | Unidade |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `preco_unitario` | NUMERIC(15, 4) | sim |  |  | Preço unitário |
| `aliquota_ipi` | NUMERIC(7, 4) | sim |  | 0 | Alíquota ipi |
| `aliquota_icms` | NUMERIC(7, 4) | sim |  | 0 | Alíquota icms |
| `data_prevista` | DATE | não |  |  | Data prevista |
| `quantidade_recebida` | NUMERIC(15, 4) | sim |  | 0 | Quantidade recebida. entregue fisicamente |
| `quantidade_aceita` | NUMERIC(15, 4) | sim |  | 0 | Quantidade aceita |
| `quantidade_rejeitada` | NUMERIC(15, 4) | sim |  | 0 | Quantidade rejeitada |
| `quantidade_faturada` | NUMERIC(15, 4) | sim |  | 0 | Quantidade faturada |
| `quantidade_devolvida` | NUMERIC(15, 4) | sim |  | 0 | Quantidade devolvida |
| `quantidade_encerrada` | NUMERIC(15, 4) | sim |  | 0 | Quantidade encerrada |

### cmp_oc_linhas_v10

Cmp oc linhas v10

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `oc_item_id` | INTEGER | sim | FK UK → `cmp_oc_itens.id` (ao excluir: CASCADE) |  | Oc item → cmp_oc_itens.id |
| `quantidade_confirmada` | NUMERIC(15, 4) | sim |  |  | Quantidade confirmada |
| `data_confirmada` | DATE | sim |  |  | Data confirmada |
| `fonte` | VARCHAR(14) | sim |  | FORNECEDOR | Fonte |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_oc_propostas_data

Cmp oc propostas data

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ordem_id` | INTEGER | sim | FK → `ordens_compra.id` (ao excluir: CASCADE) · índice |  | Ordem → ordens_compra.id |
| `data_atual` | DATE | não |  |  | Data atual |
| `data_proposta` | DATE | sim |  |  | Data proposta |
| `motivo` | VARCHAR(300) | sim |  |  | Motivo |
| `origem` | VARCHAR(10) | sim |  | PORTAL | Origem. PORTAL / INTERNO |
| `autor` | VARCHAR(120) | sim |  |  | Autor |
| `estado` | VARCHAR(10) | sim | · índice | PENDENTE | Situação no fluxo. PENDENTE / ACEITA / RECUSADA |
| `decidido_por_id` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `parecer` | VARCHAR(300) | não |  |  | Parecer |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_oc_remessas_v10

Cmp oc remessas v10

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `oc_item_id` | INTEGER | sim | FK → `cmp_oc_itens.id` (ao excluir: CASCADE) · índice |  | Oc item → cmp_oc_itens.id |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `eta` | DATE | sim |  |  | Eta |
| `fonte` | VARCHAR(14) | sim |  | ESTIMADA | Fonte |
| `firme` | BOOLEAN | sim |  | False | Firme |
| `aviso_id` | INTEGER | não | FK → `ptl_avisos_embarque.id` |  | Aviso → ptl_avisos_embarque.id |
| `origem` | VARCHAR(60) | sim |  | Compras | Origem |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_oc_revisoes

Cmp oc revisoes

Únicas em conjunto: (ordem_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ordem_id` | INTEGER | sim | FK → `ordens_compra.id` · índice |  | Ordem → ordens_compra.id |
| `numero` | INTEGER | sim |  |  | Número |
| `origem` | VARCHAR(12) | sim |  |  | Origem. CONFIRMACAO / REVISAO |
| `itens` | JSON | sim |  | list | Itens |
| `data_prometida` | DATE | não |  |  | Data prometida |
| `motivo` | TEXT | não |  |  | Motivo |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criada_em` | DATETIME | sim |  |  | Criada em |

### cmp_parametros_v10

Cmp parâmetros v10

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK UK → `coligadas.id` |  | Empresa (coligadas.id) |
| `horas_sla_confirmacao` | INTEGER | sim |  | 48 | Horas sla confirmacao |

### cmp_pilotos_fornecedor_v10

Cmp pilotos fornecedor v10

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ciclo_id` | INTEGER | sim | FK → `cmp_ciclos_fornecedor.id` · índice |  | Ciclo → cmp_ciclos_fornecedor.id |
| `teto_valor` | NUMERIC(15, 2) | sim |  |  | Teto valor |
| `max_ocs` | INTEGER | sim |  |  | Max ocs |
| `ocs_emitidas` | INTEGER | sim |  | 0 | Ocs emitidas |
| `inicio` | DATE | sim |  |  | Início |
| `status` | VARCHAR(10) | sim |  | ATIVO | Situação. ATIVO / CONCLUIDO |
| `parecer` | VARCHAR(500) | não |  |  | Parecer |
| `concluido_em` | DATETIME | não |  |  | Concluido em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_planos_melhoria

Cmp planos melhoria

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ciclo_id` | INTEGER | sim | FK → `cmp_ciclos_fornecedor.id` · índice |  | Ciclo → cmp_ciclos_fornecedor.id |
| `scorecard_id` | INTEGER | não | FK → `cmp_scorecards.id` |  | Scorecard → cmp_scorecards.id |
| `estado` | VARCHAR(10) | sim |  | ABERTO | Situação no fluxo. ABERTO / CONCLUIDO / VALIDADO / INEFICAZ |
| `acoes` | JSON | sim |  | list | Acoes. [{acao, responsavel, prazo, concluida, validacao}] |
| `prazo` | DATE | sim |  |  | Prazo |
| `validado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Validado por → usuarios.id |
| `parecer` | TEXT | não |  |  | Parecer |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_qualificacoes

Cmp qualificacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ciclo_id` | INTEGER | sim | FK → `cmp_ciclos_fornecedor.id` (ao excluir: CASCADE) · índice |  | Ciclo → cmp_ciclos_fornecedor.id |
| `categoria_id` | INTEGER | sim | FK → `cmp_categorias.id` |  | Categoria → cmp_categorias.id |
| `status` | VARCHAR(20) | sim |  | EM_AVALIACAO | Situação |
| `criterios` | JSON | sim |  | list | Criterios. [{criterio, peso, nota, evidencia}] |
| `visitas` | JSON | sim |  | list | Visitas. [{data, resultado, acoes}] |
| `pontuacao` | NUMERIC(6, 2) | não |  |  | Pontuacao |
| `validade` | DATE | não |  |  | Validade |
| `aprovado_compras_por_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovado compras por → usuarios.id |
| `aprovado_qualidade_por_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovado qualidade por → usuarios.id |
| `homologacao_id` | INTEGER | não | FK → `cmp_homologacoes.id` |  | Homologacao → cmp_homologacoes.id |
| `parecer` | TEXT | não |  |  | Parecer |
| `criada_em` | DATETIME | sim |  |  | Criada em |

### cmp_recebimento_itens

Cmp recebimento itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `recebimento_id` | INTEGER | sim | FK → `cmp_recebimentos.id` (ao excluir: CASCADE) · índice |  | Recebimento → cmp_recebimentos.id |
| `oc_item_id` | INTEGER | sim | FK → `cmp_oc_itens.id` |  | Oc item → cmp_oc_itens.id |
| `quantidade_enviada` | NUMERIC(15, 4) | sim |  |  | Quantidade enviada. o que a nota/romaneio diz |
| `quantidade_entregue` | NUMERIC(15, 4) | sim |  |  | Quantidade entregue. o que chegou (contado) |
| `quantidade_aceita` | NUMERIC(15, 4) | sim |  |  | Quantidade aceita |
| `quantidade_rejeitada` | NUMERIC(15, 4) | sim |  | 0 | Quantidade rejeitada |
| `lote` | VARCHAR(40) | não |  |  | Lote |
| `motivo_avaria` | VARCHAR(255) | não |  |  | Motivo avaria |
| `custo_unitario` | NUMERIC(15, 4) | não |  |  | Custo unitário. custo de entrada no estoque |
| `estoque_lancado` | BOOLEAN | sim |  | False | Estoque lancado |

### cmp_recebimentos

Recebimento físico: pré-recebimento (EM_CONFERENCIA) e aceite que lança o estoque uma única vez.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `ordem_id` | INTEGER | sim | FK → `ordens_compra.id` · índice |  | Ordem → ordens_compra.id |
| `local_id` | INTEGER | não | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `nota_fiscal` | VARCHAR(20) | não |  |  | Nota fiscal |
| `chave_idempotencia` | VARCHAR(60) | não | UK |  | Chave idempotencia |
| `data_conferencia` | DATE | sim |  |  | Data conferencia |
| `status` | VARCHAR(14) | sim | · índice | EM_CONFERENCIA | Situação |
| `conferente_id` | INTEGER | não | FK → `usuarios.id` |  | Conferente → usuarios.id. EM_CONFERENCIA / ACEITO / ESTORNADO |
| `motivo_avaria` | VARCHAR(255) | não |  |  | Motivo avaria |
| `observacao` | VARCHAR(500) | não |  |  | Observação |
| `aceito_em` | DATETIME | não |  |  | Aceito em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_recebimentos_provisorios_v10

Cmp recebimentos provisorios v10

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `recebimento_id` | INTEGER | sim | FK UK → `cmp_recebimentos.id` (ao excluir: CASCADE) |  | Recebimento → cmp_recebimentos.id |
| `motivo` | VARCHAR(200) | sim |  |  | Motivo |
| `criado_por` | INTEGER | não | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `nota_recebida_em` | DATETIME | não |  |  | Nota recebida em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_regras_scorecard

Cmp regras scorecard

Únicas em conjunto: (coligada_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `numero` | INTEGER | sim |  |  | Número. versão da regra |
| `indicadores` | JSON | sim |  | list | Indicadores. [{codigo, peso}] |
| `limite_acompanhamento` | NUMERIC(5, 2) | sim |  | 70 | Limite acompanhamento |
| `limite_critico` | NUMERIC(5, 2) | sim |  | 50 | Limite critico |
| `vigente` | BOOLEAN | sim |  | True | Vigente |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_rfq_convidados

Cmp rfq convidados

Únicas em conjunto: (rfq_id, fornecedor_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `rfq_id` | INTEGER | sim | FK → `cmp_rfqs.id` (ao excluir: CASCADE) · índice |  | Rfq → cmp_rfqs.id |
| `fornecedor_id` | INTEGER | sim | FK → `parceiros.id` |  | Fornecedor (parceiros.id) |
| `data_convite` | DATE | não |  |  | Data convite |
| `email` | VARCHAR(160) | não |  |  | E-mail |
| `status_resposta` | VARCHAR(12) | sim |  | CONVIDADO | Status resposta |
| `rodada` | INTEGER | sim |  | 1 | Rodada. última rodada para a qual está convidado |

### cmp_rfq_envelopes

Cmp rfq envelopes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `rfq_id` | INTEGER | sim | FK UK → `cmp_rfqs.id` |  | Rfq → cmp_rfqs.id |
| `fechado` | BOOLEAN | sim |  | True | Fechado |
| `aberto_em` | DATETIME | não |  |  | Aberto em |
| `aberto_por_id` | INTEGER | não | FK → `usuarios.id` |  | Aberto por → usuarios.id |
| `justificativa_abertura` | TEXT | não |  |  | Justificativa abertura |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### cmp_rfq_versoes_v10

Cmp rfq versoes v10

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `rfq_id` | INTEGER | sim | FK → `cmp_rfqs.id` (ao excluir: CASCADE) · índice |  | Rfq → cmp_rfqs.id |
| `versao` | INTEGER | sim |  |  | Versão |
| `especificacao_tecnica` | TEXT | sim |  |  | Especificacao tecnica |
| `condicoes_comerciais` | TEXT | não |  |  | Condições comerciais |
| `pesos` | VARCHAR(30) | sim |  |  | Pesos. preço/prazo/qualidade |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `propostas_invalidadas` | INTEGER | sim |  | 0 | Propostas invalidadas |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_rfqs

Solicitação de cotação (RFQ) com convidados, critérios ponderados e rodadas.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `requisicao_id` | INTEGER | sim | FK → `requisicoes.id` · índice |  | Requisição → requisicoes.id |
| `categoria_id` | INTEGER | não | FK → `cmp_categorias.id` |  | Categoria → cmp_categorias.id |
| `comprador_id` | INTEGER | não | FK → `usuarios.id` |  | Comprador → usuarios.id |
| `prazo_resposta` | DATE | sim |  |  | Prazo resposta |
| `especificacao_tecnica` | TEXT | sim |  |  | Especificacao tecnica |
| `condicoes_comerciais` | TEXT | não |  |  | Condições comerciais |
| `modelo_proposta` | VARCHAR(60) | não |  |  | Modelo proposta |
| `moeda` | VARCHAR(3) | sim |  | BRL | Moeda |
| `anexos` | VARCHAR(500) | não |  |  | Anexos |
| `peso_preco` | INTEGER | sim |  | 70 | Peso preço |
| `peso_prazo` | INTEGER | sim |  | 20 | Peso prazo |
| `peso_qualidade` | INTEGER | sim |  | 10 | Peso qualidade |
| `taxa_financeira_mensal` | NUMERIC(7, 4) | sim |  | 1 | Taxa financeira mensal. % a.m. para trazer a VP |
| `recupera_icms` | BOOLEAN | sim |  | True | Recupera icms |
| `max_rodadas` | INTEGER | sim |  | 3 | Max rodadas |
| `rodada_atual` | INTEGER | sim |  | 1 | Rodada atual |
| `status` | VARCHAR(14) | sim | · índice | RASCUNHO | Situação |
| `justificativa_escolha` | TEXT | não |  |  | Justificativa escolha. RASCUNHO / ENVIADA / EM_NEGOCIACAO / ADJUDICADA / CANCELADA |
| `adjudicada_em` | DATETIME | não |  |  | Adjudicada em |
| `adjudicada_por` | INTEGER | não | FK → `usuarios.id` |  | Adjudicada por → usuarios.id |
| `economia` | NUMERIC(15, 2) | sim |  | 0 | Economia |
| `motivo_cancelamento` | VARCHAR(255) | não |  |  | Motivo cancelamento |
| `criteria_version` | INTEGER | sim |  | 1 | Criteria version. V10 CPR-01: versão dos critérios/especificação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_saving_itens

Cmp saving itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `saving_id` | INTEGER | sim | FK → `cmp_savings.id` (ao excluir: CASCADE) · índice |  | Saving → cmp_savings.id |
| `oc_item_id` | INTEGER | sim | FK → `cmp_oc_itens.id` |  | Oc item → cmp_oc_itens.id |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `preco_historico` | NUMERIC(15, 4) | não |  |  | Preço histórico |
| `preco_referencia` | NUMERIC(15, 4) | sim |  |  | Preço referência |
| `preco_compra` | NUMERIC(15, 4) | sim |  |  | Preço compra |
| `economia` | NUMERIC(15, 2) | sim |  |  | Economia |

### cmp_savings

Saving apurado por OC:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `ordem_id` | INTEGER | sim | FK UK → `ordens_compra.id` |  | Ordem → ordens_compra.id |
| `rfq_id` | INTEGER | não | FK → `cmp_rfqs.id` |  | Rfq → cmp_rfqs.id |
| `comprador_id` | INTEGER | não | FK → `usuarios.id` |  | Comprador → usuarios.id |
| `valor_historico` | NUMERIC(15, 2) | sim |  | 0 | Valor histórico |
| `valor_referencia` | NUMERIC(15, 2) | sim |  | 0 | Valor referência |
| `valor_acordado` | NUMERIC(15, 2) | sim |  | 0 | Valor acordado |
| `saving_negociado` | NUMERIC(15, 2) | sim |  | 0 | Saving negociado |
| `saving_realizado` | NUMERIC(15, 2) | sim |  | 0 | Saving realizado |
| `status` | VARCHAR(10) | sim | · índice | APURADO | Situação. APURADO / VALIDADO / CONTESTADO |
| `validado_por` | INTEGER | não | FK → `usuarios.id` |  | Validado por → usuarios.id |
| `validado_em` | DATETIME | não |  |  | Validado em |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_scorecards

Cmp scorecards

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ciclo_id` | INTEGER | sim | FK → `cmp_ciclos_fornecedor.id` · índice |  | Ciclo → cmp_ciclos_fornecedor.id |
| `periodo_inicio` | DATE | sim |  |  | Período início |
| `periodo_fim` | DATE | sim |  |  | Período fim |
| `regra_id` | INTEGER | sim | FK → `cmp_regras_scorecard.id` |  | Regra → cmp_regras_scorecard.id |
| `regra_numero` | INTEGER | sim |  |  | Regra número |
| `estado` | VARCHAR(10) | sim |  | CALCULADO | Situação no fluxo. CALCULADO / CONTESTADO / PUBLICADO / SEM_BASE |
| `metricas` | JSON | sim |  | list | Metricas |
| `ocorrencias` | JSON | sim |  | list | Ocorrencias |
| `nota` | NUMERIC(6, 2) | não |  |  | Nota |
| `contestacao` | TEXT | não |  |  | Contestacao |
| `resposta_contestacao` | TEXT | não |  |  | Resposta contestacao |
| `publicado_em` | DATETIME | não |  |  | Publicado em |
| `publicado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Publicado por → usuarios.id |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cmp_triagem_checklist

Cmp triagem checklist

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `requisicao_id` | INTEGER | sim | FK → `requisicoes.id` (ao excluir: CASCADE) · índice |  | Requisição → requisicoes.id |
| `criterio` | VARCHAR(120) | sim |  |  | Criterio |
| `resultado` | VARCHAR(10) | sim |  |  | Resultado. OK / NOK / NA |
| `observacao` | VARCHAR(255) | não |  |  | Observação |

### cotacao_itens

Cotação itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `cotacao_id` | INTEGER | sim | FK → `cotacoes.id` (ao excluir: CASCADE) · índice |  | Cotação → cotacoes.id |
| `requisicao_item_id` | INTEGER | sim | FK → `requisicao_itens.id` |  | Requisição item → requisicao_itens.id |
| `preco_unitario` | NUMERIC(15, 4) | sim |  |  | Preço unitário |
| `valor_total` | NUMERIC(15, 2) | sim |  |  | Valor total |
| `aliquota_ipi` | NUMERIC(7, 4) | sim |  | 0 | Alíquota ipi |
| `aliquota_icms` | NUMERIC(7, 4) | sim |  | 0 | Alíquota icms |
| `frete_alocado` | NUMERIC(15, 2) | sim |  | 0 | Frete alocado |
| `adjudicado` | BOOLEAN | sim |  | False | Adjudicado. item ganho por esta proposta (divisão por item) |

### cotacoes

Cotacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `requisicao_id` | INTEGER | sim | FK → `requisicoes.id` · índice |  | Requisição → requisicoes.id |
| `fornecedor_id` | INTEGER | sim | FK → `parceiros.id` |  | Fornecedor (parceiros.id) |
| `condicao_pagamento_id` | INTEGER | não | FK → `condicoes_pagamento.id` |  | Condição pagamento → condicoes_pagamento.id |
| `prazo_entrega_dias` | INTEGER | sim |  | 0 | Prazo entrega dias |
| `valor_frete` | NUMERIC(15, 2) | sim |  | 0 | Valor frete |
| `valor_total` | NUMERIC(15, 2) | sim |  | 0 | Valor total |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `vencedora` | BOOLEAN | sim |  | False | Vencedora |
| `rfq_id` | INTEGER | não | FK → `cmp_rfqs.id` · índice |  | Rfq → cmp_rfqs.id. proposta de RFQ (ERP-0041) e rodadas de negociação (ERP-0043) |
| `rodada` | INTEGER | sim |  | 1 | Rodada |
| `tipo` | VARCHAR(12) | sim |  | COTACAO | Tipo. COTACAO / PROPOSTA / CONTRATO / EMERGENCIAL |
| `situacao` | VARCHAR(14) | sim |  | VALIDA | Situação. VALIDA / SUBSTITUIDA / DESCLASSIFICADA |
| `validade` | DATE | não |  |  | Validade |
| `moeda` | VARCHAR(3) | sim |  | BRL | Moeda |
| `forma_pagamento` | VARCHAR(40) | não |  |  | Forma pagamento |
| `condicoes_garantia` | VARCHAR(255) | não |  |  | Condições garantia |
| `arquivo_nome` | VARCHAR(150) | não |  |  | Arquivo nome |
| `valor_ipi` | NUMERIC(15, 2) | sim |  | 0 | Valor ipi |
| `valor_icms` | NUMERIC(15, 2) | sim |  | 0 | Valor icms |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ordens_compra

Ordens compra

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `requisicao_id` | INTEGER | sim | FK → `requisicoes.id` |  | Requisição → requisicoes.id |
| `cotacao_id` | INTEGER | sim | FK → `cotacoes.id` |  | Cotação → cotacoes.id |
| `fornecedor_id` | INTEGER | sim | FK → `parceiros.id` |  | Fornecedor (parceiros.id) |
| `condicao_pagamento_id` | INTEGER | não | FK → `condicoes_pagamento.id` |  | Condição pagamento → condicoes_pagamento.id |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `data_emissao` | DATE | sim |  |  | Data emissão |
| `valor_total` | NUMERIC(15, 2) | sim |  |  | Valor total |
| `status` | VARCHAR(12) | sim |  | EMITIDA | Situação. EMITIDA / CONFIRMADA / RECUSADA / PARCIAL / RECEBIDA / ENCERRADA / CANCELADA |
| `emitida_por` | INTEGER | não | FK → `usuarios.id` |  | Emitida por → usuarios.id |
| `confirmacao` | VARCHAR(10) | sim |  | PENDENTE | Confirmacao. PENDENTE / CONFIRMADA / RECUSADA |
| `confirmada_em` | DATETIME | não |  |  | Confirmada em |
| `data_prometida` | DATE | não |  |  | Data prometida |
| `local_id` | INTEGER | não | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id). almoxarifado de entrega |
| `modalidade` | VARCHAR(12) | sim |  | SPOT | Modalidade. SPOT / CONTRATO / EMERGENCIAL |
| `contrato_id` | INTEGER | não |  |  | Contrato |
| `moeda` | VARCHAR(3) | sim |  | BRL | Moeda. compra internacional: valores do pedido na moeda do fornecedor; título e custo de estoque saem em reais |
| `taxa_cambio` | NUMERIC(15, 6) | sim |  | 1 | Taxa câmbio |
| `valor_frete` | NUMERIC(15, 2) | sim |  | 0 | Valor frete |
| `valor_ipi` | NUMERIC(15, 2) | sim |  | 0 | Valor ipi |
| `motivo_encerramento` | VARCHAR(255) | não |  |  | Motivo encerramento |
| `titulo_na_emissao` | BOOLEAN | sim |  | False | Título na emissão. título gerado na emissão (sem três vias) |
| `eta_fonte` | VARCHAR(20) | não |  |  | Eta fonte. V10-LOG-01: fonte da data prometida vinda do transporte (AVISO_FORNECEDOR / ARMADOR / ... / ESTIMADA) |
| `eta_atualizada_em` | DATETIME | não |  |  | Eta atualizada em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### por_carrinho_itens

Carrinho do portal (ERP-0028):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Usuário (vw_usuarios.id) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `produto_id` | INTEGER | não | FK → `produtos.id` |  | Produto (produtos.id) |
| `descricao` | VARCHAR(200) | não |  |  | Descrição |
| `unidade` | VARCHAR(6) | não |  |  | Unidade |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `valor_estimado` | NUMERIC(15, 2) | sim |  | 0 | Valor estimado |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  |  | Data e hora da última alteração |

### por_chamados

Por chamados

Únicas em conjunto: (coligada_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | não | FK → `filiais.id` |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `servico_id` | INTEGER | sim | FK → `por_servicos.id` · índice |  | Serviço → por_servicos.id |
| `servico_versao` | INTEGER | sim |  |  | Serviço versão |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Solicitante → usuarios.id |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `respostas` | JSON | sim |  | dict | Respostas |
| `anotacoes_internas` | JSON | sim |  | list | Anotacoes internas |
| `estado` | VARCHAR(22) | sim |  | RASCUNHO | Situação no fluxo |
| `executor_id` | INTEGER | não | FK → `usuarios.id` |  | Executor → usuarios.id |
| `prazo` | DATETIME | não |  |  | Prazo |
| `resolucao` | TEXT | não |  |  | Resolucao |
| `resolvido_em` | DATETIME | não |  |  | Resolvido em |
| `nota` | INTEGER | não |  |  | Nota |
| `comentario_aceite` | TEXT | não |  |  | Comentario aceite |
| `aceito_em` | DATETIME | não |  |  | Aceito em |
| `reaberturas` | INTEGER | sim |  | 0 | Reaberturas |
| `historico` | JSON | sim |  | list | Histórico |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `prioridade` | VARCHAR(8) | sim |  | NORMAL | Prioridade. NORMAL / URGENTE |
| `justificativa_urgencia` | TEXT | não |  |  | Justificativa urgencia |
| `chave_idempotencia` | VARCHAR(64) | não | · índice |  | Chave idempotencia |
| `sla_restante_s` | INTEGER | não |  |  | Sla restante s. prazo pausado enquanto aguarda o solicitante |

### por_pendencias_chamado

Por pendencias chamado

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `chamado_id` | INTEGER | sim | FK → `por_chamados.id` · índice |  | Chamado → por_chamados.id |
| `pergunta` | TEXT | sim |  |  | Pergunta |
| `perguntado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Perguntado por → usuarios.id |
| `versao_chamado` | INTEGER | sim |  |  | Versão chamado |
| `resposta` | TEXT | não |  |  | Resposta |
| `respondido_em` | DATETIME | não |  |  | Respondido em |
| `criada_em` | DATETIME | sim |  |  | Criada em |

### por_recebimentos

Confirmação do solicitante de que o material/serviço chegou (ERP-0035).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `solicitacao_id` | INTEGER | sim | FK → `por_solicitacoes.id` · índice |  | Solicitação → por_solicitacoes.id |
| `item_id` | INTEGER | não | FK → `por_solicitacao_itens.id` |  | Item → por_solicitacao_itens.id |
| `data_recebimento` | DATE | sim |  |  | Data recebimento |
| `quantidade_entregue` | NUMERIC(15, 4) | sim |  |  | Quantidade entregue |
| `quantidade_aceita` | NUMERIC(15, 4) | sim |  |  | Quantidade aceita |
| `quantidade_avariada` | NUMERIC(15, 4) | sim |  | 0 | Quantidade avariada |
| `resultado` | VARCHAR(12) | sim |  | ACEITO | Resultado. ACEITO/DIVERGENTE/RECUSADO |
| `observacao_divergencia` | VARCHAR(255) | não |  |  | Observação divergencia |
| `evidencia` | VARCHAR(255) | não |  |  | Evidencia |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### por_servicos

Por serviços

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `area` | VARCHAR(10) | sim |  |  | Area |
| `descricao` | TEXT | sim |  |  | Descrição |
| `campos` | JSON | sim |  | list | Campos |
| `perfis_permitidos` | JSON | sim |  | list | Perfis permitidos. vazio = todos |
| `filiais_permitidas` | JSON | sim |  | list | Filiais permitidas. vazio = todas |
| `sla_horas` | INTEGER | sim |  | 48 | Sla horas |
| `executores` | JSON | sim |  | list | Executores. usuários que atendem a fila |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `versao_formulario` | INTEGER | sim |  | 1 | Versão formulario |
| `historico_formulario` | JSON | sim |  | list | Histórico formulario. versões anteriores dos campos |
| `palavras_chave` | JSON | sim |  | list | Palavras chave. V10 AUT-002: sinônimos para sugerir o serviço |

### por_solicitacao_eventos

Linha do tempo que o solicitante vê (ERP-0033/0034):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `solicitacao_id` | INTEGER | sim | FK → `por_solicitacoes.id` (ao excluir: CASCADE) · índice |  | Solicitação → por_solicitacoes.id |
| `data` | DATETIME | sim |  |  | Data |
| `estado` | VARCHAR(24) | sim |  |  | Situação no fluxo |
| `etapa` | VARCHAR(60) | sim |  |  | Etapa |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `mensagem` | VARCHAR(255) | não |  |  | Mensagem |
| `visivel_solicitante` | BOOLEAN | sim |  | True | Visivel solicitante |

### por_solicitacao_itens

Por solicitação itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `solicitacao_id` | INTEGER | sim | FK → `por_solicitacoes.id` (ao excluir: CASCADE) · índice |  | Solicitação → por_solicitacoes.id |
| `item` | INTEGER | sim |  |  | Item |
| `produto_id` | INTEGER | não | FK → `produtos.id` |  | Produto (produtos.id) |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição. obrigatória quando não há produto cadastrado |
| `unidade` | VARCHAR(6) | sim |  | UN | Unidade |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `valor_estimado` | NUMERIC(15, 2) | sim |  | 0 | Valor estimado |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `data_necessidade` | DATE | não |  |  | Data necessidade |
| `marca_preferida` | VARCHAR(60) | não |  |  | Marca preferida |
| `aceita_substituto` | BOOLEAN | sim |  | True | Aceita substituto |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `saldo_disponivel` | NUMERIC(15, 4) | não |  |  | Saldo disponivel. resultado da consulta de estoque feita no envio (informativo para o comprador) |
| `quantidade_recebida` | NUMERIC(15, 4) | sim |  | 0 | Quantidade recebida |
| `quantidade_aceita` | NUMERIC(15, 4) | sim |  | 0 | Quantidade aceita |
| `quantidade_avariada` | NUMERIC(15, 4) | sim |  | 0 | Quantidade avariada |

### por_solicitacao_rateios

Por solicitação rateios

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `solicitacao_id` | INTEGER | sim | FK → `por_solicitacoes.id` (ao excluir: CASCADE) · índice |  | Solicitação → por_solicitacoes.id |
| `centro_custo_id` | INTEGER | sim | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `percentual` | NUMERIC(7, 4) | sim |  |  | Percentual |
| `valor` | NUMERIC(15, 2) | sim |  | 0 | Valor |

### por_solicitacoes

Por solicitacoes

Únicas em conjunto: (coligada_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `tipo` | VARCHAR(10) | sim | · índice |  | Tipo |
| `estado` | VARCHAR(14) | sim | · índice | RASCUNHO | Situação no fluxo |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Solicitante → usuarios.id |
| `departamento_id` | INTEGER | não | FK → `departamentos.id` |  | Departamento → departamentos.id |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `justificativa` | TEXT | sim |  |  | Justificativa |
| `prioridade` | VARCHAR(11) | sim |  | NORMAL | Prioridade |
| `motivo_urgencia` | VARCHAR(255) | não |  |  | Motivo urgencia |
| `risco_nao_atendimento` | VARCHAR(255) | não |  |  | Risco nao atendimento |
| `data_necessidade` | DATE | não |  |  | Data necessidade |
| `endereco_entrega` | VARCHAR(200) | não |  |  | Endereço entrega |
| `local_entrega_id` | INTEGER | não | FK → `locais_estoque.id` |  | Local entrega → locais_estoque.id |
| `fornecedor_sugerido_id` | INTEGER | não | FK → `parceiros.id` |  | Fornecedor sugerido → parceiros.id |
| `favorecido_nome` | VARCHAR(120) | não |  |  | Favorecido nome. despesa / pagamento / reembolso |
| `favorecido_documento` | VARCHAR(14) | não |  |  | Favorecido documento |
| `documento_numero` | VARCHAR(30) | não |  |  | Documento número |
| `vencimento` | DATE | não |  |  | Vencimento |
| `data_ocorrencia` | DATE | não |  |  | Data ocorrencia |
| `comprovante` | VARCHAR(255) | não |  |  | Comprovante. referência/URI da evidência |
| `valor_estimado` | NUMERIC(15, 2) | sim |  | 0 | Valor estimado |
| `valor_aprovado` | NUMERIC(15, 2) | não |  |  | Valor aprovado |
| `moeda` | VARCHAR(3) | sim |  | BRL | Moeda |
| `requisicao_id` | INTEGER | não | FK → `requisicoes.id` |  | Requisição → requisicoes.id. resultados |
| `titulo_financeiro_id` | INTEGER | não | FK → `titulos.id` |  | Título financeiro → titulos.id |
| `atendida_por_estoque` | BOOLEAN | sim |  | False | Atendida por estoque |
| `observacao` | TEXT | não |  |  | Observação |
| `motivo_recusa` | VARCHAR(255) | não |  |  | Motivo recusa |
| `enviada_em` | DATETIME | não |  |  | Enviada em |
| `encerrada_em` | DATETIME | não |  |  | Encerrada em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ptl_aviso_volumes

Ptl aviso volumes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `aviso_id` | INTEGER | sim | FK → `ptl_avisos_embarque.id` (ao excluir: CASCADE) · índice |  | Aviso → ptl_avisos_embarque.id |
| `identificador` | VARCHAR(40) | sim |  |  | Identificador |
| `peso` | NUMERIC(15, 4) | sim |  |  | Peso |
| `dimensoes` | VARCHAR(40) | não |  |  | Dimensoes. C x L x A (cm) |
| `conteudo` | VARCHAR(200) | não |  |  | Conteudo |

### ptl_avisos_embarque

Confirmação de entrega (ERP-0059):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `conta_id` | INTEGER | sim | FK → `ptl_contas.id` · índice |  | Conta → ptl_contas.id |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `ordem_id` | INTEGER | sim | FK → `ordens_compra.id` · índice |  | Ordem → ordens_compra.id |
| `data_expedicao` | DATE | sim |  |  | Data expedicao |
| `previsao_chegada` | DATE | sim |  |  | Previsão chegada |
| `transportadora` | VARCHAR(120) | sim |  |  | Transportadora |
| `chave_cte` | VARCHAR(44) | não |  |  | Chave cte |
| `volumes` | INTEGER | sim |  |  | Volumes |
| `peso_bruto` | NUMERIC(15, 4) | sim |  |  | Peso bruto |
| `numero_rastreio` | VARCHAR(60) | não |  |  | Número rastreio |
| `chave_nfe` | VARCHAR(44) | não |  |  | Chave nfe |
| `nota_xml` | TEXT | não |  |  | Nota xml |
| `status` | VARCHAR(10) | sim |  | ENVIADO | Situação. ENVIADO / CANCELADO |
| `container_codigo` | VARCHAR(11) | não |  |  | Container código. V10-LOG-01: container/booking da carga e se a previsão de chegada é só uma estimativa |
| `booking` | VARCHAR(40) | não |  |  | Booking |
| `previsao_estimada` | BOOLEAN | sim |  | False | Previsão estimada |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ptl_documentos

Certidão ou documento enviado pelo fornecedor; aprovado, entra no cadastro de documentos do fornecedor.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `conta_id` | INTEGER | sim | FK → `ptl_contas.id` · índice |  | Conta → ptl_contas.id |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `tipo` | VARCHAR(20) | sim |  |  | Tipo. mesmos tipos de cad_fornecedor_documentos |
| `numero` | VARCHAR(60) | não |  |  | Número |
| `emissao` | DATE | não |  |  | Emissão |
| `validade` | DATE | não |  |  | Validade |
| `arquivo_nome` | VARCHAR(150) | sim |  |  | Arquivo nome |
| `arquivo_tipo` | VARCHAR(80) | sim |  |  | Arquivo tipo |
| `sha256` | VARCHAR(64) | sim |  |  | Sha256 |
| `arquivo` | BLOB | sim |  |  | Arquivo |
| `status` | VARCHAR(10) | sim | · índice | PENDENTE | Situação. PENDENTE / APROVADO / REJEITADO |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `documento_cadastro_id` | INTEGER | não | FK → `cad_fornecedor_documentos.id` |  | Documento cadastro → cad_fornecedor_documentos.id |
| `decidido_por` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ptl_fornecedor_perfis

Ptl fornecedor perfis

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `parceiro_id` | INTEGER | sim | FK UK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `segmento_atuacao` | VARCHAR(80) | não |  |  | Segmento atuacao |
| `representante` | VARCHAR(120) | não |  |  | Representante |
| `contato_autorizado` | VARCHAR(120) | não |  |  | Contato autorizado |
| `banco` | VARCHAR(3) | não |  |  | Banco. dados bancários: só mudam por alteração cadastral aprovada (fraude de troca de conta) |
| `agencia` | VARCHAR(10) | não |  |  | Agência |
| `conta` | VARCHAR(20) | não |  |  | Conta |
| `chave_pix` | VARCHAR(77) | não |  |  | Chave pix |
| `sem_conflito_interesse` | BOOLEAN | não |  |  | Sem conflito interesse |
| `declaracao_conflito` | VARCHAR(1000) | não |  |  | Declaracao conflito |
| `nda_aceito_em` | DATETIME | não |  |  | Nda aceito em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ptl_mensagens

Conversa entre fornecedor e empresa:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contexto` | VARCHAR(10) | sim | · índice |  | Contexto. RFQ / OCORRENCIA |
| `referencia_id` | INTEGER | sim | · índice |  | Referência |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `autor` | VARCHAR(10) | sim |  |  | Autor. FORNECEDOR / EMPRESA |
| `autor_nome` | VARCHAR(120) | sim |  |  | Autor nome |
| `data` | DATETIME | sim |  |  | Data |
| `conteudo` | VARCHAR(2000) | sim |  |  | Conteudo |
| `lida` | BOOLEAN | sim |  | False | Lida |

### ptl_notas_enviadas

NF-e enviada pelo fornecedor (ERP-0060):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `conta_id` | INTEGER | sim | FK → `ptl_contas.id` · índice |  | Conta → ptl_contas.id |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `ordem_id` | INTEGER | sim | FK → `ordens_compra.id` · índice |  | Ordem → ordens_compra.id |
| `nota_id` | INTEGER | sim | FK UK → `cmp_notas.id` |  | Nota → cmp_notas.id |
| `chave` | VARCHAR(44) | não |  |  | Chave |
| `xml` | TEXT | não |  |  | Xml |
| `danfe_nome` | VARCHAR(150) | não |  |  | Danfe nome |
| `danfe` | BLOB | não |  |  | Danfe |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ptl_ocorrencias

Ocorrência aberta pelo fornecedor (ERP-0061) sobre um pedido:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `conta_id` | INTEGER | sim | FK → `ptl_contas.id` · índice |  | Conta → ptl_contas.id |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `ordem_id` | INTEGER | sim | FK → `ordens_compra.id` · índice |  | Ordem → ordens_compra.id |
| `tipo` | VARCHAR(12) | sim |  |  | Tipo. ATRASO / FALTA / AVARIA / QUALIDADE / DOCUMENTO / OUTRO |
| `descricao` | VARCHAR(2000) | sim |  |  | Descrição |
| `data_ocorrencia` | DATE | sim |  |  | Data ocorrencia |
| `proposta_solucao` | VARCHAR(1000) | não |  |  | Proposta solucao |
| `responsavel_resolucao` | VARCHAR(120) | não |  |  | Responsável resolucao |
| `prazo` | DATE | não |  |  | Prazo |
| `fotos` | TEXT | não |  |  | Fotos. JSON com URLs |
| `status` | VARCHAR(12) | sim | · índice | ABERTA | Situação. ABERTA / EM_ANALISE / RESOLVIDA |
| `solucao` | VARCHAR(1000) | não |  |  | Solucao |
| `resolvida_em` | DATETIME | não |  |  | Resolvida em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### requisicao_aprovacoes

Trilha de aprovação: uma linha por nível de alçada percorrido.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `requisicao_id` | INTEGER | sim | FK → `requisicoes.id` (ao excluir: CASCADE) · índice |  | Requisição → requisicoes.id |
| `ordem` | INTEGER | sim |  |  | Ordem |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `decisao` | VARCHAR(10) | sim |  | PENDENTE | Decisao. PENDENTE / APROVADO / REPROVADO |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `data_hora` | DATETIME | não | · índice |  | Data hora |
| `observacao` | VARCHAR(255) | não |  |  | Observação |

### requisicao_itens

Requisição itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `requisicao_id` | INTEGER | sim | FK → `requisicoes.id` (ao excluir: CASCADE) · índice |  | Requisição → requisicoes.id |
| `item` | INTEGER | sim |  |  | Item |
| `produto_id` | INTEGER | não | FK → `produtos.id` |  | Produto (produtos.id). opcional (improdutivo pode ser livre) |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `unidade` | VARCHAR(6) | sim |  | UN | Unidade |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `valor_estimado` | NUMERIC(15, 2) | sim |  | 0 | Valor estimado |
| `quantidade_atendida_estoque` | NUMERIC(15, 4) | sim |  | 0 | Quantidade atendida estoque |
| `origem_requisicao_id` | INTEGER | não |  |  | Origem requisição. consolidação: requisição de onde o item veio |

### requisicoes

Requisições

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `setor` | VARCHAR(80) | não |  |  | Setor |
| `categoria` | VARCHAR(80) | não |  |  | Categoria |
| `justificativa` | TEXT | não |  |  | Justificativa |
| `urgente` | BOOLEAN | sim |  | False | Urgente |
| `data_necessidade` | DATE | não |  |  | Data necessidade |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `status` | VARCHAR(16) | sim | · índice | RASCUNHO | Situação |
| `nivel_atual` | INTEGER | sim |  | 0 | Nivel atual. próximo nível de alçada a aprovar |
| `valor_estimado` | NUMERIC(15, 2) | sim |  | 0 | Valor estimado |
| `cotacao_vencedora_id` | INTEGER | não |  |  | Cotação vencedora. a integridade reversa está em Cotacao.requisicao_id e OrdemCompra.requisicao_id. |
| `ordem_compra_id` | INTEGER | não |  |  | Ordem compra |
| `observacao` | TEXT | não |  |  | Observação |
| `motivo_reprovacao` | VARCHAR(255) | não |  |  | Motivo reprovacao |
| `origem` | VARCHAR(120) | não |  |  | Origem. V10 AUT-016: "SUGESTAO:12,13" / "MRP:7" (rastreio inverso) |
| `prioridade` | VARCHAR(10) | sim |  | MEDIA | Prioridade. BAIXA / MEDIA / ALTA / URGENTE |
| `tipo_necessidade` | VARCHAR(12) | sim |  | MATERIAL | Tipo necessidade. MATERIAL / SERVICO / ATIVO |
| `modalidade` | VARCHAR(12) | sim |  | SPOT | Modalidade. SPOT / CONTRATO / EMERGENCIAL |
| `categoria_id` | INTEGER | não | FK → `cmp_categorias.id` |  | Categoria → cmp_categorias.id |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `comprador_id` | INTEGER | não | FK → `usuarios.id` |  | Comprador → usuarios.id |
| `triagem` | VARCHAR(10) | sim |  | PENDENTE | Triagem. PENDENTE / TRIADA / DEVOLVIDA |
| `decisao_triagem` | VARCHAR(16) | não |  |  | Decisao triagem |
| `triado_por` | INTEGER | não | FK → `usuarios.id` |  | Triado por → usuarios.id |
| `triado_em` | DATETIME | não |  |  | Triado em |
| `motivo_devolucao` | VARCHAR(255) | não |  |  | Motivo devolucao |
| `alternativa_atendimento` | VARCHAR(255) | não |  |  | Alternativa atendimento |
| `consolidada_em_id` | INTEGER | não |  |  | Consolidada em. requisição que absorveu esta (consolidação) |
| `contrato_id` | INTEGER | não |  |  | Contrato. contrato de fornecimento que atende (compra por contrato) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
