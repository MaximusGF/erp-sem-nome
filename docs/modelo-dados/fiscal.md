# Fiscal

34 tabelas, 502 colunas, 67 chaves estrangeiras. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#FISCAL)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`ajustes_apuracao`](#ajustes-apuracao) | Outros débitos/créditos, estornos e deduções informados na apuração (ex.: | 10 |
| [`aliquotas_uf`](#aliquotas-uf) | Alíquota interna modal de ICMS e FCP por UF (cadastro obrigatório para cálculo interno, ST e DIFAL). | 4 |
| [`apuracoes_fiscais`](#apuracoes-fiscais) | Apuração fechada de um imposto no mês; bloqueia alterações em documentos do período. | 15 |
| [`certificados_digitais`](#certificados-digitais) | Certificado A1 (.pfx) da filial, usado para assinar a NF-e. | 15 |
| [`eventos_nfe`](#eventos-nfe) | Evento registrado na SEFAZ para uma NF-e (cancelamento 110111, carta de correção 110110). | 17 |
| [`fis_classificacao_reforma`](#fis-classificacao-reforma) | CST e cClassTrib do IBS/CBS por NCM (redução de alíquota, isenção, diferimento...). | 8 |
| [`fis_config_nfce`](#fis-config-nfce) | Por filial: CSC (código de segurança do contribuinte), URLs do QR Code e os padrões do PDV. | 13 |
| [`fis_controle_nsu`](#fis-controle-nsu) | Fis controle nsu | 4 |
| [`fis_cte`](#fis-cte) | CT-e 4.00, modal rodoviário. | 38 |
| [`fis_documentos_recebidos`](#fis-documentos-recebidos) | NF-e emitida contra a filial: | 19 |
| [`fis_entradas_xml`](#fis-entradas-xml) | XML de entrada na fila: | 20 |
| [`fis_eventos_documento`](#fis-eventos-documento) | Eventos de CT-e, MDF-e, NFS-e e complementar: | 11 |
| [`fis_imposto_seletivo`](#fis-imposto-seletivo) | Imposto Seletivo por NCM (bens prejudiciais à saúde ou ao meio ambiente). | 7 |
| [`fis_liberacoes_geracao`](#fis-liberacoes-geracao) | Fis liberacoes geracao | 7 |
| [`fis_mdfe`](#fis-mdfe) | MDF-e 3.00, modal rodoviário. | 33 |
| [`fis_nfce_pagamentos`](#fis-nfce-pagamentos) | Fis nfce pagamentos | 7 |
| [`fis_nfce_vendas`](#fis-nfce-vendas) | Dados da venda do PDV que não cabem no movimento: | 8 |
| [`fis_nfe_complementar`](#fis-nfe-complementar) | NF-e complementar (finNFe = 2) de preço/quantidade ou de imposto, referenciando a NF-e original. | 28 |
| [`fis_nfse`](#fis-nfse) | NFS-e no padrão nacional (DPS → NFS-e no Ambiente de Dados Nacional). | 41 |
| [`fis_obrigacoes`](#fis-obrigacoes) | Declaração a entregar (EFD, Reinf, DCTFWeb, GIA, DeSTDA, ECD, ECF...) com a regra do prazo. | 13 |
| [`fis_obrigacoes_entregas`](#fis-obrigacoes-entregas) | Fis obrigações entregas | 8 |
| [`fis_parametros_reforma`](#fis-parametros-reforma) | Alíquotas de CBS e IBS do ano (LC 214/2025): | 11 |
| [`fis_regras_entrada`](#fis-regras-entrada) | Como escriturar a nota de um fornecedor (ou de qualquer um) conforme o CFOP do emitente: | 13 |
| [`fis_regras_escopo`](#fis-regras-escopo) | Fis regras escopo | 13 |
| [`fis_regras_retencao`](#fis-regras-retencao) | Retenção na fonte sobre pagamento a prestador: | 17 |
| [`fis_regras_versoes`](#fis-regras-versoes) | Fis regras versoes | 6 |
| [`fis_reinf_eventos`](#fis-reinf-eventos) | Fis reinf eventos | 11 |
| [`fis_reinf_lotes`](#fis-reinf-lotes) | Fis reinf lotes | 12 |
| [`fis_rejeicoes_nfe`](#fis-rejeicoes-nfe) | Fis rejeicoes nfe | 7 |
| [`fis_remessas`](#fis-remessas) | Mercadoria nossa em poder de terceiro (ou de terceiro conosco), com saldo por item e prazo de retorno. | 14 |
| [`fis_retencoes`](#fis-retencoes) | Fis retencoes | 15 |
| [`fis_retentativas_nfe`](#fis-retentativas-nfe) | Fis retentativas nfe | 7 |
| [`inutilizacoes_nfe`](#inutilizacoes-nfe) | Faixa de numeração de NF-e inutilizada na SEFAZ (quebra de sequência). | 16 |
| [`regras_fiscais`](#regras-fiscais) | Regra de tributação. Filtros vazios valem para todos; vence a regra de maior prioridade e mais específica. | 34 |

## Diagrama de entidades e relacionamentos

Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário abaixo. Caixas com `externa` são tabelas de outro módulo. Linha `||--o{`: a ligação é obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

![Diagrama ER: Fiscal](diagramas/fiscal.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ajustes_apuracao {
        int id PK
        int filial_id FK
    }
    aliquotas_uf {
        varchar uf PK
    }
    apuracoes_fiscais {
        int id PK
        int filial_id FK
    }
    certificados_digitais {
        int id PK
        int filial_id FK
    }
    eventos_nfe {
        int id PK
        int filial_id FK
        int movimento_id FK
    }
    fis_classificacao_reforma {
        int id PK
    }
    fis_config_nfce {
        int id PK
        int filial_id FK,UK
        int tipo_movimento_id FK
        int condicao_id FK
        int conta_caixa_id FK
        int parceiro_consumidor_id FK
    }
    fis_controle_nsu {
        int filial_id PK,FK
    }
    fis_cte {
        int id PK
        int filial_id FK
        int remetente_id FK
        int destinatario_id FK
        int titulo_id FK
        varchar chave UK
    }
    fis_documentos_recebidos {
        int id PK
        int filial_id FK
        int movimento_id FK
    }
    fis_entradas_xml {
        int id PK
        int filial_id FK
        varchar chave UK
        int parceiro_id FK
        int regra_id FK
        int movimento_id FK
    }
    fis_eventos_documento {
        int id PK
    }
    fis_imposto_seletivo {
        int id PK
    }
    fis_liberacoes_geracao {
        int id PK
        int filial_id FK
        int usuario_id FK
    }
    fis_mdfe {
        int id PK
        int filial_id FK
        varchar chave UK
    }
    fis_nfce_pagamentos {
        int id PK
        int movimento_id FK
    }
    fis_nfce_vendas {
        int id PK
        int movimento_id FK,UK
    }
    fis_nfe_complementar {
        int id PK
        int filial_id FK
        int movimento_origem_id FK
        int titulo_id FK
        varchar chave UK
    }
    fis_nfse {
        int id PK
        int filial_id FK
        int tomador_id FK
        int natureza_id FK
        int titulo_id FK
        varchar chave UK
    }
    fis_obrigacoes {
        int id PK
        int filial_id FK
        int responsavel_id FK
    }
    fis_obrigacoes_entregas {
        int id PK
        int obrigacao_id FK
    }
    fis_parametros_reforma {
        int id PK
        int ano UK
    }
    fis_regras_entrada {
        int id PK
        int parceiro_id FK
        int tipo_movimento_id FK
        int natureza_id FK
        int condicao_id FK
    }
    fis_regras_escopo {
        int id PK
        int regra_id FK,UK
        int filial_id FK
        int publicada_por_id FK
    }
    fis_regras_retencao {
        int id PK
        int coligada_id FK
        int natureza_id FK
        int orgao_parceiro_id FK
        int natureza_recolhimento_id FK
    }
    fis_regras_versoes {
        int id PK
        int regra_id FK
        int alterada_por_id FK
    }
    fis_reinf_eventos {
        int id PK
        int lote_id FK
        varchar id_evento UK
    }
    fis_reinf_lotes {
        int id PK
        int filial_id FK
    }
    fis_rejeicoes_nfe {
        int id PK
        int movimento_id FK
        int filial_id FK
    }
    fis_remessas {
        int id PK
        int filial_id FK
        int movimento_id FK,UK
        int parceiro_id FK
    }
    fis_retencoes {
        int id PK
        int titulo_id FK
        int regra_id FK
        int titulo_recolhimento_id FK
        int baixa_id FK
    }
    fis_retentativas_nfe {
        int id PK
        int movimento_id FK,UK
        int filial_id FK
        int ultima_rejeicao_id FK
    }
    inutilizacoes_nfe {
        int id PK
        int filial_id FK
    }
    regras_fiscais {
        int id PK
        int coligada_id FK
        int tipo_movimento_id FK
        int grupo_estoque_id FK
    }
    baixas {
        externa financeiro
    }
    coligadas {
        externa nucleo
    }
    condicoes_pagamento {
        externa cadastros
    }
    contas_bancarias {
        externa financeiro
    }
    filiais {
        externa nucleo
    }
    grupos_estoque {
        externa cadastros
    }
    movimentos {
        externa movimentos
    }
    naturezas_financeiras {
        externa cadastros
    }
    parceiros {
        externa cadastros
    }
    tipos_movimento {
        externa movimentos
    }
    titulos {
        externa financeiro
    }
    usuarios {
        externa nucleo
    }
    filiais ||--o{ ajustes_apuracao : "filial_id"
    filiais ||--o{ apuracoes_fiscais : "filial_id"
    filiais ||--o{ certificados_digitais : "filial_id"
    filiais ||--o{ eventos_nfe : "filial_id"
    movimentos |o--o{ eventos_nfe : "movimento_id"
    condicoes_pagamento ||--o{ fis_config_nfce : "condicao_id"
    contas_bancarias ||--o{ fis_config_nfce : "conta_caixa_id"
    filiais ||--o{ fis_config_nfce : "filial_id"
    parceiros ||--o{ fis_config_nfce : "parceiro_consumidor_id"
    tipos_movimento ||--o{ fis_config_nfce : "tipo_movimento_id"
    filiais ||--o{ fis_controle_nsu : "filial_id"
    parceiros ||--o{ fis_cte : "destinatario_id"
    filiais ||--o{ fis_cte : "filial_id"
    parceiros ||--o{ fis_cte : "remetente_id"
    titulos |o--o{ fis_cte : "titulo_id"
    filiais ||--o{ fis_documentos_recebidos : "filial_id"
    movimentos |o--o{ fis_documentos_recebidos : "movimento_id"
    filiais ||--o{ fis_entradas_xml : "filial_id"
    movimentos |o--o{ fis_entradas_xml : "movimento_id"
    parceiros |o--o{ fis_entradas_xml : "parceiro_id"
    fis_regras_entrada |o--o{ fis_entradas_xml : "regra_id"
    filiais ||--o{ fis_liberacoes_geracao : "filial_id"
    usuarios |o--o{ fis_liberacoes_geracao : "usuario_id"
    filiais ||--o{ fis_mdfe : "filial_id"
    movimentos ||--o{ fis_nfce_pagamentos : "movimento_id"
    movimentos ||--o{ fis_nfce_vendas : "movimento_id"
    filiais ||--o{ fis_nfe_complementar : "filial_id"
    movimentos ||--o{ fis_nfe_complementar : "movimento_origem_id"
    titulos |o--o{ fis_nfe_complementar : "titulo_id"
    filiais ||--o{ fis_nfse : "filial_id"
    naturezas_financeiras |o--o{ fis_nfse : "natureza_id"
    titulos |o--o{ fis_nfse : "titulo_id"
    parceiros ||--o{ fis_nfse : "tomador_id"
    filiais ||--o{ fis_obrigacoes : "filial_id"
    usuarios |o--o{ fis_obrigacoes : "responsavel_id"
    fis_obrigacoes ||--o{ fis_obrigacoes_entregas : "obrigacao_id"
    condicoes_pagamento |o--o{ fis_regras_entrada : "condicao_id"
    naturezas_financeiras |o--o{ fis_regras_entrada : "natureza_id"
    parceiros |o--o{ fis_regras_entrada : "parceiro_id"
    tipos_movimento ||--o{ fis_regras_entrada : "tipo_movimento_id"
    filiais |o--o{ fis_regras_escopo : "filial_id"
    usuarios |o--o{ fis_regras_escopo : "publicada_por_id"
    regras_fiscais ||--o{ fis_regras_escopo : "regra_id"
    coligadas ||--o{ fis_regras_retencao : "coligada_id"
    naturezas_financeiras |o--o{ fis_regras_retencao : "natureza_id"
    naturezas_financeiras |o--o{ fis_regras_retencao : "natureza_recolhimento_id"
    parceiros ||--o{ fis_regras_retencao : "orgao_parceiro_id"
    usuarios |o--o{ fis_regras_versoes : "alterada_por_id"
    regras_fiscais ||--o{ fis_regras_versoes : "regra_id"
    fis_reinf_lotes ||--o{ fis_reinf_eventos : "lote_id"
    filiais ||--o{ fis_reinf_lotes : "filial_id"
    filiais ||--o{ fis_rejeicoes_nfe : "filial_id"
    movimentos ||--o{ fis_rejeicoes_nfe : "movimento_id"
    filiais ||--o{ fis_remessas : "filial_id"
    movimentos ||--o{ fis_remessas : "movimento_id"
    parceiros ||--o{ fis_remessas : "parceiro_id"
    baixas |o--o{ fis_retencoes : "baixa_id"
    fis_regras_retencao ||--o{ fis_retencoes : "regra_id"
    titulos ||--o{ fis_retencoes : "titulo_id"
    titulos |o--o{ fis_retencoes : "titulo_recolhimento_id"
    filiais ||--o{ fis_retentativas_nfe : "filial_id"
    movimentos ||--o{ fis_retentativas_nfe : "movimento_id"
    fis_rejeicoes_nfe ||--o{ fis_retentativas_nfe : "ultima_rejeicao_id"
    filiais ||--o{ inutilizacoes_nfe : "filial_id"
    coligadas |o--o{ regras_fiscais : "coligada_id"
    grupos_estoque |o--o{ regras_fiscais : "grupo_estoque_id"
    tipos_movimento |o--o{ regras_fiscais : "tipo_movimento_id"
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `ajustes_apuracao` | `filial_id` | `filiais` | Empresas e filiais |
| `apuracoes_fiscais` | `filial_id` | `filiais` | Empresas e filiais |
| `certificados_digitais` | `filial_id` | `filiais` | Empresas e filiais |
| `eventos_nfe` | `filial_id` | `filiais` | Empresas e filiais |
| `eventos_nfe` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `fis_config_nfce` | `condicao_id` | `condicoes_pagamento` | Cadastros |
| `fis_config_nfce` | `conta_caixa_id` | `contas_bancarias` | Financeiro, tesouraria e cobrança |
| `fis_config_nfce` | `filial_id` | `filiais` | Empresas e filiais |
| `fis_config_nfce` | `parceiro_consumidor_id` | `parceiros` | Cadastros |
| `fis_config_nfce` | `tipo_movimento_id` | `tipos_movimento` | Movimentos (pedidos e notas de venda e compra) |
| `fis_controle_nsu` | `filial_id` | `filiais` | Empresas e filiais |
| `fis_cte` | `destinatario_id` | `parceiros` | Cadastros |
| `fis_cte` | `filial_id` | `filiais` | Empresas e filiais |
| `fis_cte` | `remetente_id` | `parceiros` | Cadastros |
| `fis_cte` | `titulo_id` | `titulos` | Financeiro, tesouraria e cobrança |
| `fis_documentos_recebidos` | `filial_id` | `filiais` | Empresas e filiais |
| `fis_documentos_recebidos` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `fis_entradas_xml` | `filial_id` | `filiais` | Empresas e filiais |
| `fis_entradas_xml` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `fis_entradas_xml` | `parceiro_id` | `parceiros` | Cadastros |
| `fis_liberacoes_geracao` | `filial_id` | `filiais` | Empresas e filiais |
| `fis_liberacoes_geracao` | `usuario_id` | `usuarios` | Empresas e filiais |
| `fis_mdfe` | `filial_id` | `filiais` | Empresas e filiais |
| `fis_nfce_pagamentos` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `fis_nfce_vendas` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `fis_nfe_complementar` | `filial_id` | `filiais` | Empresas e filiais |
| `fis_nfe_complementar` | `movimento_origem_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `fis_nfe_complementar` | `titulo_id` | `titulos` | Financeiro, tesouraria e cobrança |
| `fis_nfse` | `filial_id` | `filiais` | Empresas e filiais |
| `fis_nfse` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `fis_nfse` | `titulo_id` | `titulos` | Financeiro, tesouraria e cobrança |
| `fis_nfse` | `tomador_id` | `parceiros` | Cadastros |
| `fis_obrigacoes` | `filial_id` | `filiais` | Empresas e filiais |
| `fis_obrigacoes` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `fis_regras_entrada` | `condicao_id` | `condicoes_pagamento` | Cadastros |
| `fis_regras_entrada` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `fis_regras_entrada` | `parceiro_id` | `parceiros` | Cadastros |
| `fis_regras_entrada` | `tipo_movimento_id` | `tipos_movimento` | Movimentos (pedidos e notas de venda e compra) |
| `fis_regras_escopo` | `filial_id` | `filiais` | Empresas e filiais |
| `fis_regras_escopo` | `publicada_por_id` | `usuarios` | Empresas e filiais |
| `fis_regras_retencao` | `coligada_id` | `coligadas` | Empresas e filiais |
| `fis_regras_retencao` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `fis_regras_retencao` | `natureza_recolhimento_id` | `naturezas_financeiras` | Cadastros |
| `fis_regras_retencao` | `orgao_parceiro_id` | `parceiros` | Cadastros |
| `fis_regras_versoes` | `alterada_por_id` | `usuarios` | Empresas e filiais |
| `fis_reinf_lotes` | `filial_id` | `filiais` | Empresas e filiais |
| `fis_rejeicoes_nfe` | `filial_id` | `filiais` | Empresas e filiais |
| `fis_rejeicoes_nfe` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `fis_remessas` | `filial_id` | `filiais` | Empresas e filiais |
| `fis_remessas` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `fis_remessas` | `parceiro_id` | `parceiros` | Cadastros |
| `fis_retencoes` | `baixa_id` | `baixas` | Financeiro, tesouraria e cobrança |
| `fis_retencoes` | `titulo_id` | `titulos` | Financeiro, tesouraria e cobrança |
| `fis_retencoes` | `titulo_recolhimento_id` | `titulos` | Financeiro, tesouraria e cobrança |
| `fis_retentativas_nfe` | `filial_id` | `filiais` | Empresas e filiais |
| `fis_retentativas_nfe` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `inutilizacoes_nfe` | `filial_id` | `filiais` | Empresas e filiais |
| `regras_fiscais` | `coligada_id` | `coligadas` | Empresas e filiais |
| `regras_fiscais` | `grupo_estoque_id` | `grupos_estoque` | Cadastros |
| `regras_fiscais` | `tipo_movimento_id` | `tipos_movimento` | Movimentos (pedidos e notas de venda e compra) |
| `cmp_notas` | `entrada_xml_id` | `fis_entradas_xml` | Compras e portal do solicitante (entra) |
| `log_ordens` | `cte_id` | `fis_cte` | Estoque e logística (entra) |
| `log_ordens` | `mdfe_id` | `fis_mdfe` | Estoque e logística (entra) |
| `srv_faturamentos` | `nfse_id` | `fis_nfse` | Comercial, CRM e serviços (entra) |

## Dicionário das tabelas

### ajustes_apuracao

Outros débitos/créditos, estornos e deduções informados na apuração (ex.:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `imposto` | VARCHAR(10) | sim |  |  | Imposto. ICMS / ICMS_ST / IPI / PIS / COFINS |
| `ano` | INTEGER | sim |  |  | Ano |
| `mes` | INTEGER | sim |  |  | Mes |
| `tipo` | VARCHAR(20) | sim |  |  | Tipo. OUTROS_DEBITOS / OUTROS_CREDITOS / ESTORNO_DEBITO / ESTORNO_CREDITO / DEDUCAO |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### aliquotas_uf

Alíquota interna modal de ICMS e FCP por UF (cadastro obrigatório para cálculo interno, ST e DIFAL).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `uf` | VARCHAR(2) | sim | PK |  | UF |
| `aliquota_interna` | NUMERIC(5, 2) | sim |  |  | Alíquota interna |
| `fcp` | NUMERIC(5, 2) | sim |  | 0 | Fcp |
| `difal_base_dupla` | BOOLEAN | sim |  | True | Difal base dupla |

### apuracoes_fiscais

Apuração fechada de um imposto no mês; bloqueia alterações em documentos do período.

Únicas em conjunto: (filial_id, imposto, ano, mes)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `imposto` | VARCHAR(10) | sim |  |  | Imposto |
| `ano` | INTEGER | sim |  |  | Ano |
| `mes` | INTEGER | sim |  |  | Mes |
| `debitos` | NUMERIC(15, 2) | sim |  |  | Debitos |
| `creditos` | NUMERIC(15, 2) | sim |  |  | Creditos |
| `saldo_credor_anterior` | NUMERIC(15, 2) | sim |  |  | Saldo credor anterior |
| `ajustes_debito` | NUMERIC(15, 2) | sim |  |  | Ajustes débito |
| `ajustes_credito` | NUMERIC(15, 2) | sim |  |  | Ajustes crédito |
| `a_recolher` | NUMERIC(15, 2) | sim |  |  | A recolher |
| `saldo_credor_transportar` | NUMERIC(15, 2) | sim |  |  | Saldo credor transportar |
| `data_fechamento` | DATE | sim |  |  | Data fechamento |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### certificados_digitais

Certificado A1 (.pfx) da filial, usado para assinar a NF-e.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `nome_arquivo` | VARCHAR(120) | sim |  |  | Nome arquivo |
| `titular` | VARCHAR(150) | sim |  |  | Titular |
| `cnpj` | VARCHAR(14) | não |  |  | CNPJ (só números) |
| `emissor` | VARCHAR(150) | sim |  |  | Emissor |
| `numero_serie` | VARCHAR(60) | sim |  |  | Número serie |
| `valido_de` | DATE | sim |  |  | Valido de |
| `valido_ate` | DATE | sim |  |  | Valido ate |
| `pfx_criptografado` | BLOB | sim |  |  | Pfx criptografado |
| `senha_criptografada` | BLOB | sim |  |  | Senha criptografada |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `enviado_por` | INTEGER | não |  |  | Enviado por |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### eventos_nfe

Evento registrado na SEFAZ para uma NF-e (cancelamento 110111, carta de correção 110110).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` · índice |  | Movimento (movimentos.id) |
| `chave` | VARCHAR(44) | sim | · índice |  | Chave |
| `tipo_evento` | VARCHAR(6) | sim |  |  | Tipo evento. 110111 / 110110 |
| `descricao` | VARCHAR(60) | sim |  |  | Descrição |
| `sequencia` | INTEGER | sim |  | 1 | Sequencia |
| `justificativa` | VARCHAR(1000) | não |  |  | Justificativa |
| `cstat` | VARCHAR(4) | não |  |  | Cstat |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `protocolo` | VARCHAR(20) | não |  |  | Protocolo |
| `ambiente` | INTEGER | sim |  | 2 | Ambiente |
| `data_registro` | DATETIME | não |  |  | Data registro |
| `xml` | TEXT | não |  |  | Xml |
| `enviado_por` | INTEGER | não |  |  | Enviado por |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fis_classificacao_reforma

CST e cClassTrib do IBS/CBS por NCM (redução de alíquota, isenção, diferimento...).

Únicas em conjunto: (ncm_prefixo, vigencia_inicio)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ncm_prefixo` | VARCHAR(8) | sim | · índice |  | Ncm prefixo |
| `cst` | VARCHAR(3) | sim |  |  | Cst. 000 tributada integral, 200 redução, 400 isenção, 510 diferimento... |
| `cclass_trib` | VARCHAR(6) | sim |  |  | Cclass trib |
| `reducao_percentual` | NUMERIC(7, 4) | sim |  | 0 | Reducao percentual. 60 = alíquota reduzida em 60% |
| `descricao` | VARCHAR(160) | sim |  |  | Descrição |
| `vigencia_inicio` | DATE | sim |  |  | Vigência início |
| `vigencia_fim` | DATE | não |  |  | Vigência fim |

### fis_config_nfce

Por filial: CSC (código de segurança do contribuinte), URLs do QR Code e os padrões do PDV.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK UK → `filiais.id` |  | Filial (filiais.id) |
| `tipo_movimento_id` | INTEGER | sim | FK → `tipos_movimento.id` |  | Tipo movimento → tipos_movimento.id. tipo com modelo 65 |
| `condicao_id` | INTEGER | sim | FK → `condicoes_pagamento.id` |  | Condição → condicoes_pagamento.id. à vista |
| `conta_caixa_id` | INTEGER | sim | FK → `contas_bancarias.id` |  | Conta caixa → contas_bancarias.id |
| `parceiro_consumidor_id` | INTEGER | sim | FK → `parceiros.id` |  | Parceiro consumidor → parceiros.id. consumidor não identificado |
| `csc_id` | VARCHAR(6) | sim |  |  | Csc. identificador do token (ex.: 000001) |
| `csc` | BLOB | sim |  |  | Csc. token cifrado |
| `versao_qrcode` | VARCHAR(1) | sim |  | 2 | Versão qrcode. 2 (com CSC) / 3 (NT 2025.001, online sem CSC) |
| `url_qrcode` | VARCHAR(200) | sim |  |  | Url qrcode |
| `url_consulta` | VARCHAR(200) | sim |  |  | Url consulta |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fis_controle_nsu

Fis controle nsu

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `filial_id` | INTEGER | sim | PK FK → `filiais.id` |  | Filial (filiais.id) |
| `ultimo_nsu` | VARCHAR(15) | sim |  | 000000000000000 | Último nsu |
| `ultima_consulta` | DATETIME | não |  |  | Última consulta |
| `ultimo_status` | VARCHAR(120) | não |  |  | Último status |

### fis_cte

CT-e 4.00, modal rodoviário.

Únicas em conjunto: (filial_id, serie, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `serie` | VARCHAR(3) | sim |  | 1 | Serie |
| `numero` | INTEGER | sim |  |  | Número |
| `cfop` | VARCHAR(4) | sim |  |  | Cfop |
| `natureza_operacao` | VARCHAR(60) | sim |  | PRESTACAO DE SERVICO DE TRANSPORTE | Natureza operação |
| `tipo_servico` | INTEGER | sim |  | 0 | Tipo serviço. 0 normal, 1 subcontratação, 2 redespacho |
| `remetente_id` | INTEGER | sim | FK → `parceiros.id` |  | Remetente → parceiros.id |
| `destinatario_id` | INTEGER | sim | FK → `parceiros.id` |  | Destinatario → parceiros.id |
| `tomador` | INTEGER | sim |  | 0 | Tomador. toma3: 0 remetente, 1 expedidor, 2 recebedor, 3 destinatário |
| `municipio_inicio` | VARCHAR(7) | sim |  |  | Municipio início |
| `uf_inicio` | VARCHAR(2) | sim |  |  | Uf início |
| `municipio_fim` | VARCHAR(7) | sim |  |  | Municipio fim |
| `uf_fim` | VARCHAR(2) | sim |  |  | Uf fim |
| `valor_prestacao` | NUMERIC(15, 2) | sim |  |  | Valor prestacao |
| `valor_receber` | NUMERIC(15, 2) | sim |  |  | Valor receber |
| `componentes` | TEXT | sim |  | [] | Componentes. [{"nome": "FRETE PESO", "valor": x}] |
| `cst_icms` | VARCHAR(2) | sim |  | 00 | Cst icms |
| `aliquota_icms` | NUMERIC(5, 2) | sim |  | 0 | Alíquota icms |
| `valor_icms` | NUMERIC(15, 2) | sim |  | 0 | Valor icms |
| `valor_carga` | NUMERIC(15, 2) | sim |  |  | Valor carga |
| `produto_predominante` | VARCHAR(60) | sim |  |  | Produto predominante |
| `peso_kg` | NUMERIC(15, 4) | sim |  | 0 | Peso kg |
| `documentos` | TEXT | sim |  | [] | Documentos. [{"chave": nf-e, "valor": x, "peso": y}] |
| `rntrc` | VARCHAR(8) | sim |  |  | Rntrc |
| `placa` | VARCHAR(7) | não |  |  | Placa |
| `titulo_id` | INTEGER | não | FK → `titulos.id` |  | Título (titulos.id) |
| `estado` | VARCHAR(12) | sim | · índice | RASCUNHO | Situação no fluxo |
| `chave` | VARCHAR(50) | não | UK |  | Chave |
| `protocolo` | VARCHAR(30) | não |  |  | Protocolo |
| `cstat` | VARCHAR(5) | não |  |  | Cstat |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `xml` | TEXT | não |  |  | Xml |
| `xml_autorizado` | TEXT | não |  |  | Xml autorizado |
| `autorizado_em` | DATETIME | não |  |  | Autorizado em |
| `usuario_id` | INTEGER | não |  |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fis_documentos_recebidos

NF-e emitida contra a filial:

Únicas em conjunto: (filial_id, chave)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `chave` | VARCHAR(44) | sim | · índice |  | Chave |
| `nsu` | VARCHAR(15) | não |  |  | Nsu |
| `origem` | VARCHAR(12) | sim |  | DFE | Origem. DFE / XML / MANUAL |
| `cnpj_emitente` | VARCHAR(14) | sim | · índice |  | Cnpj emitente |
| `nome_emitente` | VARCHAR(150) | não |  |  | Nome emitente |
| `ie_emitente` | VARCHAR(20) | não |  |  | Ie emitente |
| `data_emissao` | DATE | não |  |  | Data emissão |
| `valor` | NUMERIC(15, 2) | não |  |  | Valor |
| `situacao_sefaz` | VARCHAR(10) | sim |  | AUTORIZADA | Situação sefaz. AUTORIZADA / CANCELADA / DENEGADA |
| `xml` | TEXT | não |  |  | Xml. completo; vazio enquanto só há o resumo |
| `manifestacao` | VARCHAR(14) | sim | · índice | NENHUMA | Manifestacao |
| `data_manifestacao` | DATETIME | não |  |  | Data manifestacao |
| `protocolo_manifestacao` | VARCHAR(20) | não |  |  | Protocolo manifestacao |
| `justificativa` | VARCHAR(255) | não |  |  | Justificativa |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` |  | Movimento (movimentos.id). escriturada no ERP |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fis_entradas_xml

XML de entrada na fila:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `chave` | VARCHAR(44) | sim | UK |  | Chave |
| `emitente_cnpj` | VARCHAR(14) | sim |  |  | Emitente cnpj |
| `emitente_nome` | VARCHAR(150) | sim |  |  | Emitente nome |
| `parceiro_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `serie` | VARCHAR(3) | sim |  |  | Serie |
| `emissao` | DATE | sim |  |  | Emissão |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `origem` | VARCHAR(10) | sim |  | UPLOAD | Origem. UPLOAD / ZIP / DFE |
| `xml` | TEXT | sim |  |  | Xml |
| `estado` | VARCHAR(12) | sim | · índice | RECEBIDA | Situação no fluxo |
| `classificacao` | TEXT | sim |  | {} | Classificacao. JSON: tipo, natureza, condição, itens |
| `pendencias` | TEXT | sim |  | [] | Pendencias |
| `regra_id` | INTEGER | não | FK → `fis_regras_entrada.id` |  | Regra → fis_regras_entrada.id |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` |  | Movimento (movimentos.id) |
| `motivo` | VARCHAR(300) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fis_eventos_documento

Eventos de CT-e, MDF-e, NFS-e e complementar:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `documento` | VARCHAR(10) | sim |  |  | Documento. NFSE / CTE / MDFE / COMPLEMENTAR |
| `documento_id` | INTEGER | sim | · índice |  | Documento |
| `tipo_evento` | VARCHAR(8) | sim |  |  | Tipo evento |
| `descricao` | VARCHAR(60) | sim |  |  | Descrição |
| `justificativa` | VARCHAR(255) | não |  |  | Justificativa |
| `cstat` | VARCHAR(5) | não |  |  | Cstat |
| `protocolo` | VARCHAR(30) | não |  |  | Protocolo |
| `xml` | TEXT | não |  |  | Xml |
| `em` | DATETIME | sim |  |  | Em |
| `usuario_id` | INTEGER | não |  |  | Usuário (vw_usuarios.id) |

### fis_imposto_seletivo

Imposto Seletivo por NCM (bens prejudiciais à saúde ou ao meio ambiente).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ncm_prefixo` | VARCHAR(8) | sim | · índice |  | Ncm prefixo |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `aliquota` | NUMERIC(7, 4) | sim |  |  | Alíquota |
| `cclass_trib` | VARCHAR(6) | sim |  | 000001 | Cclass trib |
| `vigencia_inicio` | DATE | sim |  |  | Vigência início |
| `vigencia_fim` | DATE | não |  |  | Vigência fim |

### fis_liberacoes_geracao

Fis liberacoes geracao

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `competencia` | VARCHAR(7) | sim | · índice |  | Competencia |
| `motivo` | VARCHAR(300) | sim |  |  | Motivo |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `pendencias` | INTEGER | sim |  | 0 | Pendencias |
| `em` | DATETIME | sim |  |  | Em |

### fis_mdfe

MDF-e 3.00, modal rodoviário.

Únicas em conjunto: (filial_id, serie, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `serie` | VARCHAR(3) | sim |  | 1 | Serie |
| `numero` | INTEGER | sim |  |  | Número |
| `tipo_emitente` | INTEGER | sim |  | 2 | Tipo emitente. 1 prestador de serviço de transporte, 2 carga própria |
| `uf_inicio` | VARCHAR(2) | sim |  |  | Uf início |
| `uf_fim` | VARCHAR(2) | sim |  |  | Uf fim |
| `percurso` | TEXT | sim |  | [] | Percurso. UFs entre início e fim |
| `carregamento` | TEXT | sim |  |  | Carregamento. [{"codigo_ibge", "nome"}] |
| `descarregamento` | TEXT | sim |  |  | Descarregamento. [{"codigo_ibge", "nome", "nfe": [...], "cte": [...]}] |
| `placa` | VARCHAR(7) | sim |  |  | Placa |
| `renavam` | VARCHAR(11) | não |  |  | Renavam |
| `tara_kg` | INTEGER | sim |  | 0 | Tara kg |
| `uf_veiculo` | VARCHAR(2) | sim |  |  | Uf veículo |
| `tipo_rodado` | VARCHAR(2) | sim |  | 03 | Tipo rodado. 01 truck ... 03 cavalo mecânico |
| `tipo_carroceria` | VARCHAR(2) | sim |  | 02 | Tipo carroceria. 02 fechada/baú |
| `condutores` | TEXT | sim |  |  | Condutores. [{"nome", "cpf"}] |
| `rntrc` | VARCHAR(8) | não |  |  | Rntrc |
| `valor_carga` | NUMERIC(15, 2) | sim |  |  | Valor carga |
| `peso_kg` | NUMERIC(15, 4) | sim |  |  | Peso kg |
| `encerrado_em` | DATE | não |  |  | Encerrado em |
| `municipio_encerramento` | VARCHAR(7) | não |  |  | Municipio encerramento |
| `estado` | VARCHAR(12) | sim | · índice | RASCUNHO | Situação no fluxo |
| `chave` | VARCHAR(50) | não | UK |  | Chave |
| `protocolo` | VARCHAR(30) | não |  |  | Protocolo |
| `cstat` | VARCHAR(5) | não |  |  | Cstat |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `xml` | TEXT | não |  |  | Xml |
| `xml_autorizado` | TEXT | não |  |  | Xml autorizado |
| `autorizado_em` | DATETIME | não |  |  | Autorizado em |
| `usuario_id` | INTEGER | não |  |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fis_nfce_pagamentos

Fis nfce pagamentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `movimento_id` | INTEGER | sim | FK → `movimentos.id` · índice |  | Movimento (movimentos.id) |
| `forma` | VARCHAR(2) | sim |  |  | Forma. tPag: 01 dinheiro, 03 crédito, 04 débito, 17 Pix... |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `troco` | NUMERIC(15, 2) | sim |  | 0 | Troco |
| `bandeira` | VARCHAR(2) | não |  |  | Bandeira |
| `autorizacao` | VARCHAR(20) | não |  |  | Autorizacao |

### fis_nfce_vendas

Dados da venda do PDV que não cabem no movimento:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `movimento_id` | INTEGER | sim | FK UK → `movimentos.id` |  | Movimento (movimentos.id) |
| `pdv` | VARCHAR(20) | sim |  |  | Pdv |
| `cpf_cnpj` | VARCHAR(14) | não |  |  | Cpf cnpj. consumidor identificado (só documento e nome) |
| `nome` | VARCHAR(150) | não |  |  | Nome |
| `contingencia` | BOOLEAN | sim |  | False | Contingencia |
| `justificativa_contingencia` | VARCHAR(256) | não |  |  | Justificativa contingencia |
| `contingencia_em` | DATETIME | não |  |  | Contingencia em |

### fis_nfe_complementar

NF-e complementar (finNFe = 2) de preço/quantidade ou de imposto, referenciando a NF-e original.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `movimento_origem_id` | INTEGER | sim | FK → `movimentos.id` · índice |  | Movimento origem → movimentos.id |
| `chave_referenciada` | VARCHAR(44) | sim |  |  | Chave referenciada |
| `tipo` | VARCHAR(8) | sim |  |  | Tipo. PRECO / ICMS / IPI / ICMS_ST |
| `serie` | VARCHAR(3) | sim |  |  | Serie |
| `numero` | INTEGER | sim |  |  | Número |
| `cfop` | VARCHAR(4) | sim |  |  | Cfop |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `valor_produtos` | NUMERIC(15, 2) | sim |  | 0 | Valor produtos |
| `bc_icms` | NUMERIC(15, 2) | sim |  | 0 | Bc icms |
| `valor_icms` | NUMERIC(15, 2) | sim |  | 0 | Valor icms |
| `valor_ipi` | NUMERIC(15, 2) | sim |  | 0 | Valor ipi |
| `valor_icms_st` | NUMERIC(15, 2) | sim |  | 0 | Valor icms st |
| `valor_total` | NUMERIC(15, 2) | sim |  | 0 | Valor total |
| `justificativa` | VARCHAR(500) | sim |  |  | Justificativa |
| `titulo_id` | INTEGER | não | FK → `titulos.id` |  | Título (titulos.id) |
| `estado` | VARCHAR(12) | sim | · índice | RASCUNHO | Situação no fluxo |
| `chave` | VARCHAR(50) | não | UK |  | Chave |
| `protocolo` | VARCHAR(30) | não |  |  | Protocolo |
| `cstat` | VARCHAR(5) | não |  |  | Cstat |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `xml` | TEXT | não |  |  | Xml |
| `xml_autorizado` | TEXT | não |  |  | Xml autorizado |
| `autorizado_em` | DATETIME | não |  |  | Autorizado em |
| `usuario_id` | INTEGER | não |  |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fis_nfse

NFS-e no padrão nacional (DPS → NFS-e no Ambiente de Dados Nacional).

Únicas em conjunto: (filial_id, serie, numero_dps)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `serie` | VARCHAR(5) | sim |  | 1 | Serie |
| `numero_dps` | INTEGER | sim |  |  | Número dps |
| `competencia` | DATE | sim |  |  | Competencia |
| `tomador_id` | INTEGER | sim | FK → `parceiros.id` |  | Tomador → parceiros.id |
| `municipio_prestacao` | VARCHAR(7) | sim |  |  | Municipio prestacao. código IBGE |
| `codigo_tributacao_nacional` | VARCHAR(6) | sim |  |  | Código tributação nacional. cTribNac (item LC 116 + subitem + desdobro) |
| `codigo_tributacao_municipal` | VARCHAR(3) | não |  |  | Código tributação municipal |
| `codigo_nbs` | VARCHAR(9) | não |  |  | Código nbs |
| `discriminacao` | TEXT | sim |  |  | Discriminacao |
| `regime_especial` | INTEGER | sim |  | 0 | Regime especial. regEspTrib: 0 nenhum, 1 ato cooperado, ... 6 ME/EPP |
| `valor_servico` | NUMERIC(15, 2) | sim |  |  | Valor serviço |
| `deducoes` | NUMERIC(15, 2) | sim |  | 0 | Deducoes |
| `desconto_incondicionado` | NUMERIC(15, 2) | sim |  | 0 | Desconto incondicionado |
| `desconto_condicionado` | NUMERIC(15, 2) | sim |  | 0 | Desconto condicionado |
| `base_iss` | NUMERIC(15, 2) | sim |  | 0 | Base iss |
| `aliquota_iss` | NUMERIC(5, 2) | sim |  |  | Alíquota iss |
| `valor_iss` | NUMERIC(15, 2) | sim |  | 0 | Valor iss |
| `iss_retido` | BOOLEAN | sim |  | False | Iss retido |
| `retencao_pis` | NUMERIC(15, 2) | sim |  | 0 | Retencao pis |
| `retencao_cofins` | NUMERIC(15, 2) | sim |  | 0 | Retencao cofins |
| `retencao_csll` | NUMERIC(15, 2) | sim |  | 0 | Retencao csll |
| `retencao_irrf` | NUMERIC(15, 2) | sim |  | 0 | Retencao irrf |
| `retencao_inss` | NUMERIC(15, 2) | sim |  | 0 | Retencao inss |
| `valor_liquido` | NUMERIC(15, 2) | sim |  | 0 | Valor líquido |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `vencimento` | DATE | não |  |  | Vencimento |
| `titulo_id` | INTEGER | não | FK → `titulos.id` |  | Título (titulos.id) |
| `numero_nfse` | VARCHAR(15) | não |  |  | Número nfse |
| `estado` | VARCHAR(12) | sim | · índice | RASCUNHO | Situação no fluxo |
| `chave` | VARCHAR(50) | não | UK |  | Chave |
| `protocolo` | VARCHAR(30) | não |  |  | Protocolo |
| `cstat` | VARCHAR(5) | não |  |  | Cstat |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `xml` | TEXT | não |  |  | Xml |
| `xml_autorizado` | TEXT | não |  |  | Xml autorizado |
| `autorizado_em` | DATETIME | não |  |  | Autorizado em |
| `usuario_id` | INTEGER | não |  |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fis_obrigacoes

Declaração a entregar (EFD, Reinf, DCTFWeb, GIA, DeSTDA, ECD, ECF...) com a regra do prazo.

Únicas em conjunto: (filial_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `esfera` | VARCHAR(9) | sim |  |  | Esfera. FEDERAL / ESTADUAL / MUNICIPAL |
| `periodicidade` | VARCHAR(10) | sim |  |  | Periodicidade. MENSAL / TRIMESTRAL / ANUAL |
| `dia_vencimento` | INTEGER | sim |  |  | Dia vencimento |
| `meses_apos` | INTEGER | sim |  | 1 | Meses apos. prazo no mês seguinte (1) ou mais adiante |
| `mes_vencimento` | INTEGER | não |  |  | Mes vencimento. anual: mês do prazo (ex.: ECD em maio = 5) |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fis_obrigacoes_entregas

Fis obrigações entregas

Únicas em conjunto: (obrigacao_id, competencia)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `obrigacao_id` | INTEGER | sim | FK → `fis_obrigacoes.id` (ao excluir: CASCADE) · índice |  | Obrigação → fis_obrigacoes.id |
| `competencia` | VARCHAR(7) | sim |  |  | Competencia. AAAA-MM (anual: AAAA-12; trimestral: último mês) |
| `prazo` | DATE | sim |  |  | Prazo |
| `entregue_em` | DATE | não |  |  | Entregue em |
| `recibo` | VARCHAR(80) | não |  |  | Recibo |
| `observacao` | VARCHAR(300) | não |  |  | Observação |
| `usuario_id` | INTEGER | não |  |  | Usuário (vw_usuarios.id) |

### fis_parametros_reforma

Alíquotas de CBS e IBS do ano (LC 214/2025):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ano` | INTEGER | sim | UK |  | Ano |
| `aliquota_cbs` | NUMERIC(7, 4) | sim |  |  | Alíquota cbs |
| `aliquota_ibs_uf` | NUMERIC(7, 4) | sim |  |  | Alíquota ibs uf |
| `aliquota_ibs_mun` | NUMERIC(7, 4) | sim |  | 0 | Alíquota ibs mun |
| `informar_no_xml` | BOOLEAN | sim |  | True | Informar no xml. grupo IBSCBS na NF-e (NT 2025.002) |
| `cst_padrao` | VARCHAR(3) | sim |  | 000 | Cst padrao |
| `cclass_trib_padrao` | VARCHAR(6) | sim |  | 000001 | Cclass trib padrao |
| `imposto_seletivo_ativo` | BOOLEAN | sim |  | False | Imposto seletivo ativo. IS a partir de 2027 |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fis_regras_entrada

Como escriturar a nota de um fornecedor (ou de qualquer um) conforme o CFOP do emitente:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `parceiro_id` | INTEGER | não | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id). vazio = todos |
| `cfop_origem` | VARCHAR(4) | não |  |  | Cfop origem. CFOP do emitente; vazio = qualquer |
| `tipo_movimento_id` | INTEGER | sim | FK → `tipos_movimento.id` |  | Tipo movimento → tipos_movimento.id |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `condicao_id` | INTEGER | não | FK → `condicoes_pagamento.id` |  | Condição → condicoes_pagamento.id |
| `natureza_base_credito` | VARCHAR(2) | não |  |  | Natureza base crédito. NAT_BC_CRED da EFD-Contribuições |
| `escriturar_automatico` | BOOLEAN | sim |  | False | Escriturar automatico. sem pendências, escritura ao classificar |
| `prioridade` | INTEGER | sim |  | 0 | Prioridade |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fis_regras_escopo

Fis regras escopo

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `regra_id` | INTEGER | sim | FK UK → `regras_fiscais.id` |  | Regra → regras_fiscais.id |
| `codigo` | VARCHAR(30) | sim |  |  | Código |
| `filial_id` | INTEGER | não | FK → `filiais.id` |  | Filial (filiais.id) |
| `uf_origem` | VARCHAR(2) | não |  |  | Uf origem |
| `crt` | INTEGER | não |  |  | Crt |
| `vigencia_inicio` | DATE | sim |  |  | Vigência início |
| `vigencia_fim` | DATE | não |  |  | Vigência fim |
| `estado` | VARCHAR(9) | sim |  | RASCUNHO | Situação no fluxo |
| `casos_teste` | JSON | sim |  | list | Casos teste. [{uf_destino, ncm, contribuinte, esperado:{cfop, cst_icms}}] |
| `resultado_testes` | JSON | não |  |  | Resultado testes |
| `publicada_por_id` | INTEGER | não | FK → `usuarios.id` |  | Publicada por → usuarios.id |
| `publicada_em` | DATETIME | não |  |  | Publicada em |

### fis_regras_retencao

Retenção na fonte sobre pagamento a prestador:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `tributo` | VARCHAR(6) | sim |  |  | Tributo |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `aliquota` | NUMERIC(7, 4) | sim |  |  | Alíquota |
| `valor_minimo` | NUMERIC(15, 2) | sim |  | 0 | Valor mínimo. abaixo disso não retém (dispensa) |
| `codigo_receita` | VARCHAR(10) | não |  |  | Código receita. DARF / DCTFWeb / guia municipal |
| `codigo_reinf` | VARCHAR(9) | não |  |  | Código reinf. natRend (R-4020) ou tpServico (R-2010) |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id). aplica a esta despesa |
| `orgao_parceiro_id` | INTEGER | sim | FK → `parceiros.id` |  | Orgao parceiro → parceiros.id. Receita Federal, prefeitura... |
| `natureza_recolhimento_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza recolhimento → naturezas_financeiras.id |
| `dia_vencimento` | INTEGER | sim |  | 20 | Dia vencimento. do mês seguinte ao pagamento |
| `antecipa_dia_util` | BOOLEAN | sim |  | True | Antecipa dia util |
| `somente_pj` | BOOLEAN | sim |  | True | Somente pj |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fis_regras_versoes

Fis regras versoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `regra_id` | INTEGER | sim | FK → `regras_fiscais.id` · índice |  | Regra → regras_fiscais.id |
| `numero` | INTEGER | sim |  |  | Número |
| `valores` | JSON | sim |  |  | Valores |
| `alterada_por_id` | INTEGER | não | FK → `usuarios.id` |  | Alterada por → usuarios.id |
| `alterada_em` | DATETIME | sim |  |  | Alterada em |

### fis_reinf_eventos

Fis reinf eventos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `lote_id` | INTEGER | sim | FK → `fis_reinf_lotes.id` (ao excluir: CASCADE) · índice |  | Lote → fis_reinf_lotes.id |
| `evento` | VARCHAR(8) | sim |  |  | Evento. R-1000 / R-2010 / R-4020 / R-2098/2099 / R-4098/4099 |
| `id_evento` | VARCHAR(36) | sim | UK |  | Id evento |
| `referencia` | VARCHAR(150) | não |  |  | Referência. beneficiário / prestador |
| `valor_retido` | NUMERIC(15, 2) | sim |  | 0 | Valor retido |
| `xml_assinado` | TEXT | sim |  |  | Xml assinado |
| `estado` | VARCHAR(12) | sim |  | ENVIADO | Situação no fluxo. ENVIADO / ACEITO / REJEITADO |
| `recibo` | VARCHAR(60) | não |  |  | Recibo |
| `ocorrencias` | TEXT | não |  |  | Ocorrencias |
| `recibo_retificado` | VARCHAR(60) | não |  |  | Recibo retificado |

### fis_reinf_lotes

Fis reinf lotes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `competencia` | VARCHAR(7) | sim | · índice |  | Competencia |
| `protocolo` | VARCHAR(60) | não |  |  | Protocolo |
| `estado` | VARCHAR(12) | sim |  | GERADO | Situação no fluxo. GERADO / ENVIADO / PROCESSADO / REJEITADO |
| `xml_lote` | TEXT | sim |  |  | Xml lote |
| `retorno` | TEXT | não |  |  | Retorno |
| `enviado_em` | DATETIME | não |  |  | Enviado em |
| `retificacao` | BOOLEAN | sim |  | False | Retificacao |
| `usuario_id` | INTEGER | não |  |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fis_rejeicoes_nfe

Fis rejeicoes nfe

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `movimento_id` | INTEGER | sim | FK → `movimentos.id` · índice |  | Movimento (movimentos.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `cstat` | VARCHAR(5) | não |  |  | Cstat |
| `motivo` | TEXT | não |  |  | Motivo |
| `hash_xml` | VARCHAR(64) | sim |  |  | Hash xml |
| `em` | DATETIME | sim |  |  | Em |

### fis_remessas

Mercadoria nossa em poder de terceiro (ou de terceiro conosco), com saldo por item e prazo de retorno.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `movimento_id` | INTEGER | sim | FK UK → `movimentos.id` |  | Movimento (movimentos.id) |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `tipo` | VARCHAR(16) | sim |  |  | Tipo |
| `sentido` | VARCHAR(8) | sim |  | ENVIADA | Sentido. ENVIADA (nossa em terceiro) / RECEBIDA |
| `chave` | VARCHAR(44) | não |  |  | Chave |
| `data` | DATE | sim |  |  | Data |
| `prazo` | DATE | não |  |  | Prazo |
| `itens` | TEXT | sim |  |  | Itens. [{"item_id", "produto_id", "quantidade", "retornada", "valor_unitario"}] |
| `retornos` | TEXT | sim |  | [] | Retornos. [{"movimento_id", "chave", "data", "itens": [...]}] |
| `estado` | VARCHAR(10) | sim |  | ABERTA | Situação no fluxo. ABERTA / PARCIAL / ENCERRADA |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fis_retencoes

Fis retencoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `titulo_id` | INTEGER | sim | FK → `titulos.id` · índice |  | Título (titulos.id) |
| `regra_id` | INTEGER | sim | FK → `fis_regras_retencao.id` |  | Regra → fis_regras_retencao.id |
| `tributo` | VARCHAR(6) | sim | · índice |  | Tributo |
| `competencia` | VARCHAR(7) | sim | · índice |  | Competencia. AAAA-MM do fato gerador |
| `base` | NUMERIC(15, 2) | sim |  |  | Base |
| `aliquota` | NUMERIC(7, 4) | sim |  |  | Alíquota |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `dispensada` | BOOLEAN | sim |  | False | Dispensada |
| `codigo_receita` | VARCHAR(10) | não |  |  | Código receita |
| `titulo_recolhimento_id` | INTEGER | não | FK → `titulos.id` |  | Título recolhimento → titulos.id |
| `baixa_id` | INTEGER | não | FK → `baixas.id` |  | Baixa → baixas.id |
| `estornada` | BOOLEAN | sim |  | False | Estornada |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fis_retentativas_nfe

Fis retentativas nfe

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `movimento_id` | INTEGER | sim | FK UK → `movimentos.id` |  | Movimento (movimentos.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `ultima_rejeicao_id` | INTEGER | sim | FK → `fis_rejeicoes_nfe.id` |  | Última rejeicao → fis_rejeicoes_nfe.id |
| `tentativas` | INTEGER | sim |  | 0 | Tentativas |
| `proxima_em` | DATETIME | sim |  |  | Proxima em |
| `estado` | VARCHAR(12) | sim | · índice | AGUARDANDO | Situação no fluxo. AGUARDANDO/PRONTA/ESGOTADA |

### inutilizacoes_nfe

Faixa de numeração de NF-e inutilizada na SEFAZ (quebra de sequência).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `ano` | INTEGER | sim |  |  | Ano |
| `modelo` | VARCHAR(2) | sim |  | 55 | Modelo |
| `serie` | INTEGER | sim |  |  | Serie |
| `numero_inicial` | INTEGER | sim |  |  | Número inicial |
| `numero_final` | INTEGER | sim |  |  | Número final |
| `justificativa` | VARCHAR(255) | sim |  |  | Justificativa |
| `cstat` | VARCHAR(4) | não |  |  | Cstat |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `protocolo` | VARCHAR(20) | não |  |  | Protocolo |
| `ambiente` | INTEGER | sim |  | 2 | Ambiente |
| `xml` | TEXT | não |  |  | Xml |
| `enviado_por` | INTEGER | não |  |  | Enviado por |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### regras_fiscais

Regra de tributação. Filtros vazios valem para todos; vence a regra de maior prioridade e mais específica.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `operacao` | VARCHAR(7) | sim |  |  | Operação. ENTRADA / SAIDA |
| `prioridade` | INTEGER | sim |  | 0 | Prioridade |
| `tipo_movimento_id` | INTEGER | não | FK → `tipos_movimento.id` |  | Tipo movimento → tipos_movimento.id. filtros |
| `uf_destino` | VARCHAR(2) | não |  |  | Uf destino |
| `ncm_prefixo` | VARCHAR(8) | não |  |  | Ncm prefixo |
| `grupo_estoque_id` | INTEGER | não | FK → `grupos_estoque.id` |  | Grupo estoque → grupos_estoque.id |
| `contribuinte` | INTEGER | não |  |  | Contribuinte. 1, 2 ou 9 (indIEDest do parceiro) |
| `cfop_interno` | VARCHAR(4) | sim |  |  | Cfop interno. resultado |
| `cfop_interestadual` | VARCHAR(4) | sim |  |  | Cfop interestadual |
| `cst_icms` | VARCHAR(3) | sim |  |  | Cst icms |
| `aliq_icms` | NUMERIC(5, 2) | não |  |  | Alíquota icms |
| `red_bc_icms` | NUMERIC(5, 2) | sim |  | 0 | Red bc icms |
| `mva_st` | NUMERIC(7, 2) | sim |  | 0 | Mva st |
| `aliq_icms_st` | NUMERIC(5, 2) | não |  |  | Alíquota icms st |
| `red_bc_st` | NUMERIC(5, 2) | sim |  | 0 | Red bc st |
| `ajusta_mva` | BOOLEAN | sim |  | True | Ajusta mva |
| `cst_ipi` | VARCHAR(2) | não |  |  | Cst ipi |
| `aliq_ipi` | NUMERIC(5, 2) | sim |  | 0 | Alíquota ipi |
| `cst_pis` | VARCHAR(2) | não |  |  | Cst pis |
| `aliq_pis` | NUMERIC(5, 2) | não |  |  | Alíquota pis |
| `cst_cofins` | VARCHAR(2) | não |  |  | Cst cofins |
| `aliq_cofins` | NUMERIC(5, 2) | não |  |  | Alíquota cofins |
| `credita_icms` | BOOLEAN | sim |  | True | Credita icms |
| `credita_pis_cofins` | BOOLEAN | sim |  | True | Credita pis cofins |
| `p_cred_sn` | NUMERIC(5, 2) | sim |  | 0 | P cred sn |
| `desonera_icms` | BOOLEAN | sim |  | False | Desonera icms. ZFM/SUFRAMA e demais isenções com motivo (vICMSDeson + motDesICMS da NF-e) |
| `motivo_desoneracao` | VARCHAR(2) | não |  |  | Motivo desoneracao |
| `exige_suframa` | BOOLEAN | sim |  | False | Exige suframa. só vale p/ destinatário com SUFRAMA |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
