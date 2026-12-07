# Movimentos (pedidos e notas de venda e compra)

5 tabelas, 142 colunas, 19 chaves estrangeiras, em 3 diagramas. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#MOVIMENTOS)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`itens_tabela_preco`](#itens-tabela-preco) | Itens tabela preço | 4 |
| [`movimento_itens`](#movimento-itens) | Itens dos movimentos (produto, quantidade, preço e impostos). | 52 |
| [`movimentos`](#movimentos) | Movimentos: pedidos, notas de venda e compra, transferências e ajustes de estoque. | 50 |
| [`tabelas_preco`](#tabelas-preco) | Tabelas preço | 8 |
| [`tipos_movimento`](#tipos-movimento) | Tipos de movimento (pedido de venda, nota de compra, transferência...). | 28 |

## Diagramas de entidades e relacionamentos

O módulo está dividido em grupos: uma tabela central e as que dependem dela. Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário. As ligações com tabelas de fora do grupo vêm listadas abaixo de cada diagrama. Linha `||--o{`: ligação obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

As ligações com `usuarios` (quem criou, aprovou ou é responsável), `coligadas` (empresa) e `filiais` ficam fora dos desenhos, porque quase toda tabela tem; elas aparecem como FK na caixa e no dicionário.

### 1. tabelas_preco e as tabelas que dependem dela

![tabelas_preco e as tabelas que dependem dela](diagramas/movimentos-1.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    tabelas_preco {
        int id PK
        varchar codigo UK
    }
    movimentos {
        int id PK
        int filial_id FK
        int tipo_id FK
        int parceiro_id FK
        int vendedor_id FK
        int condicao_pagamento_id FK
        int tabela_preco_id FK
        int natureza_id FK
        int local_id FK
        int local_destino_id FK
        int movimento_origem_id FK
    }
    itens_tabela_preco {
        int id PK
        int tabela_id FK
        int produto_id FK
    }
    movimentos |o--o{ movimentos : "movimento_origem_id"
    tabelas_preco |o--o{ movimentos : "tabela_preco_id"
    tabelas_preco ||--o{ itens_tabela_preco : "tabela_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `itens_tabela_preco.produto_id` → `produtos` (Cadastros); `movimentos.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `movimentos.local_destino_id` → `locais_estoque` (Estoque e logística); `movimentos.local_id` → `locais_estoque` (Estoque e logística); `movimentos.natureza_id` → `naturezas_financeiras` (Cadastros); `movimentos.parceiro_id` → `parceiros` (Cadastros); `movimentos.tipo_id` → `tipos_movimento` (Movimentos (pedidos e notas de venda e compra)); `movimentos.vendedor_id` → `vendedores` (Cadastros).

### 2. movimentos e as tabelas que dependem dela

![movimentos e as tabelas que dependem dela](diagramas/movimentos-2.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    movimentos {
        int id PK
        int filial_id FK
        int tipo_id FK
        int parceiro_id FK
        int vendedor_id FK
        int condicao_pagamento_id FK
        int tabela_preco_id FK
        int natureza_id FK
        int local_id FK
        int local_destino_id FK
        int movimento_origem_id FK
    }
    movimento_itens {
        int id PK
        int movimento_id FK
        int produto_id FK
        int item_origem_id FK
    }
    movimentos |o--o{ movimentos : "movimento_origem_id"
    movimento_itens |o--o{ movimento_itens : "item_origem_id"
    movimentos ||--o{ movimento_itens : "movimento_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `movimento_itens.produto_id` → `produtos` (Cadastros); `movimentos.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `movimentos.local_destino_id` → `locais_estoque` (Estoque e logística); `movimentos.local_id` → `locais_estoque` (Estoque e logística); `movimentos.natureza_id` → `naturezas_financeiras` (Cadastros); `movimentos.parceiro_id` → `parceiros` (Cadastros); `movimentos.tabela_preco_id` → `tabelas_preco` (Movimentos (pedidos e notas de venda e compra)); `movimentos.tipo_id` → `tipos_movimento` (Movimentos (pedidos e notas de venda e compra)); `movimentos.vendedor_id` → `vendedores` (Cadastros).

### 3. Tabelas sem ligação direta entre si: tipos_movimento

![Tabelas sem ligação direta entre si: tipos_movimento](diagramas/movimentos-3.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    tipos_movimento {
        int id PK
        int coligada_id FK
        varchar codigo UK
        int tipo_origem_devolucao_id FK
        int tipo_destino_id FK
        int natureza_id FK
    }
    tipos_movimento |o--o{ tipos_movimento : "tipo_destino_id"
    tipos_movimento |o--o{ tipos_movimento : "tipo_origem_devolucao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `tipos_movimento.natureza_id` → `naturezas_financeiras` (Cadastros).

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `itens_tabela_preco` | `produto_id` | `produtos` | Cadastros |
| `movimento_itens` | `produto_id` | `produtos` | Cadastros |
| `movimentos` | `condicao_pagamento_id` | `condicoes_pagamento` | Cadastros |
| `movimentos` | `local_destino_id` | `locais_estoque` | Estoque e logística |
| `movimentos` | `local_id` | `locais_estoque` | Estoque e logística |
| `movimentos` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `movimentos` | `parceiro_id` | `parceiros` | Cadastros |
| `movimentos` | `vendedor_id` | `vendedores` | Cadastros |
| `tipos_movimento` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `cml_formalizacoes` | `movimento_id` | `movimentos` | Comercial, CRM e serviços (entra) |
| `cml_formalizacoes` | `tabela_preco_id` | `tabelas_preco` | Comercial, CRM e serviços (entra) |
| `crm_carga_notas` | `nota_id` | `movimentos` | Comercial, CRM e serviços (entra) |
| `crm_catalogos` | `tabela_preco_id` | `tabelas_preco` | Comercial, CRM e serviços (entra) |
| `crm_faturamentos` | `nota_id` | `movimentos` | Comercial, CRM e serviços (entra) |
| `crm_garantias_item` | `movimento_item_id` | `movimento_itens` | Comercial, CRM e serviços (entra) |
| `crm_garantias_item` | `nota_id` | `movimentos` | Comercial, CRM e serviços (entra) |
| `crm_oportunidades` | `movimento_id` | `movimentos` | Comercial, CRM e serviços (entra) |
| `crm_oportunidades` | `tabela_preco_id` | `tabelas_preco` | Comercial, CRM e serviços (entra) |
| `crm_orcamentos` | `movimento_id` | `movimentos` | Comercial, CRM e serviços (entra) |
| `crm_orcamentos` | `tabela_preco_id` | `tabelas_preco` | Comercial, CRM e serviços (entra) |
| `crm_pedidos_b2b` | `movimento_id` | `movimentos` | Comercial, CRM e serviços (entra) |
| `crm_reservas` | `movimento_id` | `movimentos` | Comercial, CRM e serviços (entra) |
| `crm_separacao_itens` | `movimento_item_id` | `movimento_itens` | Comercial, CRM e serviços (entra) |
| `crm_separacoes` | `movimento_id` | `movimentos` | Comercial, CRM e serviços (entra) |
| `crm_separacoes` | `nota_id` | `movimentos` | Comercial, CRM e serviços (entra) |
| `crm_simulacoes` | `tabela_preco_id` | `tabelas_preco` | Comercial, CRM e serviços (entra) |
| `crm_troca_itens` | `item_origem_id` | `movimento_itens` | Comercial, CRM e serviços (entra) |
| `crm_trocas` | `devolucao_id` | `movimentos` | Comercial, CRM e serviços (entra) |
| `crm_trocas` | `nota_nova_id` | `movimentos` | Comercial, CRM e serviços (entra) |
| `crm_trocas` | `nota_origem_id` | `movimentos` | Comercial, CRM e serviços (entra) |
| `crm_trocas` | `pedido_id` | `movimentos` | Comercial, CRM e serviços (entra) |
| `est_consignacao_config` | `tipo_compra_id` | `tipos_movimento` | Estoque e logística (entra) |
| `est_consignacao_config` | `tipo_devolucao_id` | `tipos_movimento` | Estoque e logística (entra) |
| `est_consignacao_config` | `tipo_entrada_id` | `tipos_movimento` | Estoque e logística (entra) |
| `est_consignacao_config` | `tipo_remessa_id` | `tipos_movimento` | Estoque e logística (entra) |
| `est_consignacao_config` | `tipo_retorno_id` | `tipos_movimento` | Estoque e logística (entra) |
| `est_consignacao_config` | `tipo_venda_id` | `tipos_movimento` | Estoque e logística (entra) |
| `est_consignacao_eventos` | `movimento_id` | `movimentos` | Estoque e logística (entra) |
| `est_expedicoes` | `movimento_id` | `movimentos` | Estoque e logística (entra) |
| `est_inspecoes_retorno` | `movimento_id` | `movimentos` | Estoque e logística (entra) |
| `est_reservas` | `movimento_id` | `movimentos` | Estoque e logística (entra) |
| `est_separacoes` | `movimento_id` | `movimentos` | Estoque e logística (entra) |
| `eventos_contabeis` | `tipo_movimento_id` | `tipos_movimento` | Contábil e controladoria (entra) |
| `eventos_nfe` | `movimento_id` | `movimentos` | Fiscal (entra) |
| `fis_config_nfce` | `tipo_movimento_id` | `tipos_movimento` | Fiscal (entra) |
| `fis_documentos_recebidos` | `movimento_id` | `movimentos` | Fiscal (entra) |
| `fis_entradas_xml` | `movimento_id` | `movimentos` | Fiscal (entra) |
| `fis_nfce_pagamentos` | `movimento_id` | `movimentos` | Fiscal (entra) |
| `fis_nfce_vendas` | `movimento_id` | `movimentos` | Fiscal (entra) |
| `fis_nfe_complementar` | `movimento_origem_id` | `movimentos` | Fiscal (entra) |
| `fis_regras_entrada` | `tipo_movimento_id` | `tipos_movimento` | Fiscal (entra) |
| `fis_rejeicoes_nfe` | `movimento_id` | `movimentos` | Fiscal (entra) |
| `fis_remessas` | `movimento_id` | `movimentos` | Fiscal (entra) |
| `fis_retentativas_nfe` | `movimento_id` | `movimentos` | Fiscal (entra) |
| `log_agendamentos` | `movimento_id` | `movimentos` | Estoque e logística (entra) |
| `log_consolidacao_itens` | `movimento_id` | `movimentos` | Estoque e logística (entra) |
| `log_consolidacao_itens` | `movimento_item_id` | `movimento_itens` | Estoque e logística (entra) |
| `log_container_cargas` | `movimento_id` | `movimentos` | Estoque e logística (entra) |
| `log_contratacoes` | `pedido_id` | `movimentos` | Estoque e logística (entra) |
| `log_custo_rateios` | `movimento_id` | `movimentos` | Estoque e logística (entra) |
| `log_entrega_itens` | `movimento_item_id` | `movimento_itens` | Estoque e logística (entra) |
| `log_paradas` | `movimento_id` | `movimentos` | Estoque e logística (entra) |
| `log_roteiro_paradas` | `movimento_id` | `movimentos` | Estoque e logística (entra) |
| `log_volumes` | `movimento_id` | `movimentos` | Estoque e logística (entra) |
| `pat_aquisicoes` | `movimento_id` | `movimentos` | Patrimônio (entra) |
| `pat_aquisicoes` | `movimento_item_id` | `movimento_itens` | Patrimônio (entra) |
| `pat_baixas` | `movimento_id` | `movimentos` | Patrimônio (entra) |
| `ptl_avaliacoes` | `movimento_id` | `movimentos` | Comercial, CRM e serviços (entra) |
| `ptl_config` | `tabela_preco_id` | `tabelas_preco` | Comercial, CRM e serviços (entra) |
| `ptl_config` | `tipo_pedido_id` | `tipos_movimento` | Comercial, CRM e serviços (entra) |
| `ptl_devolucao_itens` | `movimento_item_id` | `movimento_itens` | Comercial, CRM e serviços (entra) |
| `ptl_devolucoes` | `devolucao_movimento_id` | `movimentos` | Comercial, CRM e serviços (entra) |
| `ptl_devolucoes` | `movimento_id` | `movimentos` | Comercial, CRM e serviços (entra) |
| `ptl_pedidos` | `movimento_id` | `movimentos` | Comercial, CRM e serviços (entra) |
| `regras_fiscais` | `tipo_movimento_id` | `tipos_movimento` | Fiscal (entra) |
| `srv_chamados` | `nf_origem_id` | `movimentos` | Comercial, CRM e serviços (entra) |

## Dicionário das tabelas

### itens_tabela_preco

Itens tabela preço

Únicas em conjunto: (tabela_id, produto_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `tabela_id` | INTEGER | sim | FK → `tabelas_preco.id` (ao excluir: CASCADE) |  | Tabela → tabelas_preco.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `preco` | NUMERIC(15, 4) | sim |  |  | Preço |

### movimento_itens

Itens dos movimentos (produto, quantidade, preço e impostos).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `movimento_id` | INTEGER | sim | FK → `movimentos.id` (ao excluir: CASCADE) · índice |  | Movimento (movimentos.id) |
| `item` | INTEGER | sim |  |  | Número do item |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `item_origem_id` | INTEGER | não | FK → `movimento_itens.id` |  | Item origem → movimento_itens.id |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `quantidade_atendida` | NUMERIC(15, 4) | sim |  | 0 | Quantidade atendida |
| `quantidade_devolvida` | NUMERIC(15, 4) | sim |  | 0 | Quantidade devolvida |
| `preco_unitario` | NUMERIC(15, 4) | sim |  |  | Preço unitário |
| `valor_bruto` | NUMERIC(15, 2) | sim |  |  | Valor bruto (quantidade × preço) |
| `desconto_percentual` | NUMERIC(5, 2) | sim |  | 0 | Desconto percentual |
| `valor_desconto` | NUMERIC(15, 2) | sim |  | 0 | Desconto |
| `valor_frete` | NUMERIC(15, 2) | sim |  | 0 | Valor frete |
| `valor_seguro` | NUMERIC(15, 2) | sim |  | 0 | Valor seguro |
| `valor_outras` | NUMERIC(15, 2) | sim |  | 0 | Valor outras |
| `cfop` | VARCHAR(4) | não |  |  | CFOP |
| `cst_icms` | VARCHAR(3) | não |  |  | Cst icms |
| `origem` | INTEGER | sim |  | 0 | Origem |
| `bc_icms` | NUMERIC(15, 2) | sim |  | 0 | Bc icms |
| `aliq_icms` | NUMERIC(5, 2) | sim |  | 0 | Alíquota icms |
| `red_bc_icms` | NUMERIC(5, 2) | sim |  | 0 | Red bc icms |
| `valor_icms` | NUMERIC(15, 2) | sim |  | 0 | Valor icms |
| `credito_icms` | NUMERIC(15, 2) | sim |  | 0 | Crédito icms |
| `valor_icms_desonerado` | NUMERIC(15, 2) | sim |  | 0 | Valor icms desonerado |
| `motivo_desoneracao` | VARCHAR(2) | não |  |  | Motivo desoneracao |
| `mva_st` | NUMERIC(7, 2) | sim |  | 0 | Mva st |
| `bc_icms_st` | NUMERIC(15, 2) | sim |  | 0 | Bc icms st |
| `aliq_icms_st` | NUMERIC(5, 2) | sim |  | 0 | Alíquota icms st |
| `valor_icms_st` | NUMERIC(15, 2) | sim |  | 0 | Valor icms st |
| `cst_ipi` | VARCHAR(2) | não |  |  | Cst ipi |
| `bc_ipi` | NUMERIC(15, 2) | sim |  | 0 | Bc ipi |
| `aliq_ipi` | NUMERIC(5, 2) | sim |  | 0 | Alíquota ipi |
| `valor_ipi` | NUMERIC(15, 2) | sim |  | 0 | Valor ipi |
| `cst_pis` | VARCHAR(2) | não |  |  | Cst pis |
| `bc_pis` | NUMERIC(15, 2) | sim |  | 0 | Bc pis |
| `aliq_pis` | NUMERIC(5, 2) | sim |  | 0 | Alíquota pis |
| `valor_pis` | NUMERIC(15, 2) | sim |  | 0 | Valor pis |
| `cst_cofins` | VARCHAR(2) | não |  |  | Cst cofins |
| `bc_cofins` | NUMERIC(15, 2) | sim |  | 0 | Bc cofins |
| `aliq_cofins` | NUMERIC(5, 2) | sim |  | 0 | Alíquota cofins |
| `valor_cofins` | NUMERIC(15, 2) | sim |  | 0 | Valor cofins |
| `credito_pis_cofins` | BOOLEAN | sim |  | False | Crédito pis cofins |
| `bc_difal` | NUMERIC(15, 2) | sim |  | 0 | Bc difal |
| `aliq_interna_destino` | NUMERIC(5, 2) | sim |  | 0 | Alíquota interna destino |
| `valor_difal` | NUMERIC(15, 2) | sim |  | 0 | Valor difal |
| `valor_fcp_destino` | NUMERIC(15, 2) | sim |  | 0 | Valor fcp destino |
| `valor_cred_sn` | NUMERIC(15, 2) | sim |  | 0 | Valor cred sn |
| `bc_ibs_cbs` | NUMERIC(15, 2) | sim |  | 0 | Bc ibs cbs |
| `valor_cbs` | NUMERIC(15, 2) | sim |  | 0 | Valor cbs |
| `valor_ibs` | NUMERIC(15, 2) | sim |  | 0 | Valor ibs |
| `valor_total` | NUMERIC(15, 2) | sim |  |  | Valor total |
| `custo_unitario` | NUMERIC(15, 4) | sim |  | 0 | Custo unitário |

### movimentos

Movimentos: pedidos, notas de venda e compra, transferências e ajustes de estoque.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `tipo_id` | INTEGER | sim | FK → `tipos_movimento.id` · índice |  | Tipo de movimento (tipos_movimento.id) |
| `numero` | INTEGER | não | · índice |  | Número do documento |
| `serie` | VARCHAR(3) | não |  |  | Série |
| `chave_acesso` | VARCHAR(44) | não | · índice |  | Chave de acesso da NF-e |
| `data_emissao` | DATE | sim | · índice |  | Data de emissão |
| `data_entrada_saida` | DATE | sim |  |  | Data entrada saída |
| `parceiro_id` | INTEGER | não | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `vendedor_id` | INTEGER | não | FK → `vendedores.id` |  | Vendedor (vendedores.id) |
| `condicao_pagamento_id` | INTEGER | não | FK → `condicoes_pagamento.id` |  | Condição pagamento → condicoes_pagamento.id |
| `tabela_preco_id` | INTEGER | não | FK → `tabelas_preco.id` |  | Tabela preço → tabelas_preco.id |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `local_id` | INTEGER | não | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `local_destino_id` | INTEGER | não | FK → `locais_estoque.id` |  | Local destino → locais_estoque.id |
| `movimento_origem_id` | INTEGER | não | FK → `movimentos.id` · índice |  | Movimento origem → movimentos.id |
| `modalidade_frete` | INTEGER | sim |  | 9 | Modalidade frete. 0 emitente, 1 destinatário, 2 terceiros, 9 sem frete |
| `status` | VARCHAR(16) | sim | · índice | ABERTO | Situação do movimento |
| `observacao` | TEXT | não |  |  | Observação |
| `valor_produtos` | NUMERIC(15, 2) | sim |  | 0 | Total dos produtos |
| `valor_desconto` | NUMERIC(15, 2) | sim |  | 0 | Valor desconto |
| `valor_frete` | NUMERIC(15, 2) | sim |  | 0 | Valor frete |
| `valor_seguro` | NUMERIC(15, 2) | sim |  | 0 | Valor seguro |
| `valor_outras` | NUMERIC(15, 2) | sim |  | 0 | Valor outras |
| `bc_icms` | NUMERIC(15, 2) | sim |  | 0 | Bc icms |
| `valor_icms` | NUMERIC(15, 2) | sim |  | 0 | Valor icms |
| `bc_icms_st` | NUMERIC(15, 2) | sim |  | 0 | Bc icms st |
| `valor_icms_st` | NUMERIC(15, 2) | sim |  | 0 | Valor icms st |
| `valor_ipi` | NUMERIC(15, 2) | sim |  | 0 | Valor ipi |
| `valor_pis` | NUMERIC(15, 2) | sim |  | 0 | Valor pis |
| `valor_cofins` | NUMERIC(15, 2) | sim |  | 0 | Valor cofins |
| `valor_difal` | NUMERIC(15, 2) | sim |  | 0 | Valor difal |
| `valor_fcp_destino` | NUMERIC(15, 2) | sim |  | 0 | Valor fcp destino |
| `valor_cbs` | NUMERIC(15, 2) | sim |  | 0 | Valor cbs |
| `valor_ibs` | NUMERIC(15, 2) | sim |  | 0 | Valor ibs |
| `valor_total` | NUMERIC(15, 2) | sim |  | 0 | Valor total do documento |
| `valor_custo` | NUMERIC(15, 2) | sim |  | 0 | Valor custo. CMV das saídas |
| `xml_nfe` | TEXT | não |  |  | Xml nfe |
| `status_nfe` | VARCHAR(15) | sim |  | NAO_SE_APLICA | Status nfe. NF-e na SEFAZ: NAO_SE_APLICA / GERADA / AUTORIZADA / REJEITADA / DENEGADA / CANCELADA / INUTILIZADA |
| `protocolo_nfe` | VARCHAR(20) | não |  |  | Protocolo nfe |
| `cstat_nfe` | VARCHAR(4) | não |  |  | Cstat nfe |
| `motivo_nfe` | VARCHAR(255) | não |  |  | Motivo nfe |
| `data_autorizacao` | DATETIME | não |  |  | Data autorizacao |
| `xml_autorizado` | TEXT | não |  |  | Xml autorizado |
| `protocolo_cancelamento` | VARCHAR(20) | não |  |  | Protocolo cancelamento |
| `data_conclusao` | DATETIME | não |  |  | Data conclusão |
| `data_cancelamento` | DATETIME | não |  |  | Data cancelamento |
| `motivo_cancelamento` | VARCHAR(255) | não |  |  | Motivo cancelamento |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### tabelas_preco

Tabelas preço

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(10) | sim | UK |  | Código |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `vigencia_inicio` | DATE | não |  |  | Vigência início |
| `vigencia_fim` | DATE | não |  |  | Vigência fim |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### tipos_movimento

Tipos de movimento (pedido de venda, nota de compra, transferência...).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(10) | sim | UK |  | Código. ex.: 2.2.01 |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `classe` | VARCHAR(8) | sim |  |  | Classe. COMPRA / VENDA / ESTOQUE |
| `tipo_parceiro` | VARCHAR(10) | sim |  | CLIENTE | Tipo parceiro. CLIENTE / FORNECEDOR / NENHUM |
| `efeito_estoque` | VARCHAR(13) | sim |  | NENHUM | Efeito estoque. NENHUM/ENTRADA/SAIDA/TRANSFERENCIA |
| `efeito_financeiro` | VARCHAR(7) | sim |  | NENHUM | Efeito financeiro. NENHUM / RECEBER / PAGAR |
| `efeito_fiscal` | VARCHAR(7) | sim |  | NENHUM | Efeito fiscal. NENHUM / ENTRADA / SAIDA |
| `emite_nfe` | BOOLEAN | sim |  | False | Emite nfe |
| `modelo` | VARCHAR(2) | sim |  | 55 | Modelo |
| `serie` | VARCHAR(3) | sim |  | 1 | Serie |
| `documento_terceiro` | BOOLEAN | sim |  | False | Documento terceiro. nº/série/chave informados (NF do fornecedor) |
| `calcula_impostos` | BOOLEAN | sim |  | False | Calcula impostos |
| `devolucao` | BOOLEAN | sim |  | False | Devolucao |
| `tipo_origem_devolucao_id` | INTEGER | não | FK → `tipos_movimento.id` |  | Tipo origem devolucao → tipos_movimento.id |
| `tipo_destino_id` | INTEGER | não | FK → `tipos_movimento.id` |  | Tipo destino → tipos_movimento.id. faturamento |
| `exige_aprovacao` | BOOLEAN | sim |  | False | Exige aprovação |
| `verifica_credito` | BOOLEAN | sim |  | False | Verifica crédito |
| `permite_estoque_negativo` | BOOLEAN | sim |  | False | Permite estoque negativo |
| `usa_preco` | VARCHAR(5) | sim |  | VENDA | Usa preço. VENDA / CUSTO |
| `natureza_operacao` | VARCHAR(60) | sim |  |  | Natureza operação |
| `cfop_interno` | VARCHAR(4) | não |  |  | Cfop interno. usado em devoluções / sem regra fiscal |
| `cfop_interestadual` | VARCHAR(4) | não |  |  | Cfop interestadual |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
