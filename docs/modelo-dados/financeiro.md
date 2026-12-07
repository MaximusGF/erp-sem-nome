# Financeiro, tesouraria e cobrança

74 tabelas, 1012 colunas, 220 chaves estrangeiras, em 21 diagramas. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#FINANCEIRO)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`acordos`](#acordos) | Renegociação: títulos originais baixados por acordo e substituídos por novas parcelas. | 13 |
| [`baixas`](#baixas) | Baixas (pagamentos e recebimentos) dos títulos. | 24 |
| [`ban_chamadas_api`](#ban-chamadas-api) | Trilha de cada chamada de API ao banco (sem segredos): | 7 |
| [`ban_convenios`](#ban-convenios) | Contrato com o banco para um produto de pagamento (ERP-0116). | 28 |
| [`ban_credenciais`](#ban-credenciais) | Canal de um convênio de pagamento, de cobrança ou de uma conta (agregador). | 27 |
| [`ban_eventos_ordem`](#ban-eventos-ordem) | Histórico de estados da ordem, com a origem (nós ou o banco) e a mensagem (ERP-0129). | 8 |
| [`ban_extrato_linhas`](#ban-extrato-linhas) | Uma transação do banco. | 16 |
| [`ban_extratos`](#ban-extratos) | Arquivo de extrato (OFX) recebido do banco para uma conta do ERP. | 14 |
| [`ban_favorecidos`](#ban-favorecidos) | Quem recebe: dados bancários ou chave Pix, com titularidade conferida (ERP-0117). | 23 |
| [`ban_lotes`](#ban-lotes) | Conjunto de ordens montado pela fábrica de pagamentos (ERP-0118). | 16 |
| [`ban_of_agregadores`](#ban-of-agregadores) | Ban of agregadores | 12 |
| [`ban_of_conexoes`](#ban-of-conexoes) | Um item do agregador: | 17 |
| [`ban_of_contas`](#ban-of-contas) | Conta do item no agregador, vinculada (ou não) a uma conta bancária do ERP. | 11 |
| [`ban_of_pagamentos`](#ban-of-pagamentos) | Pix iniciado pelo Open Finance para pagar um título: | 15 |
| [`ban_ordens`](#ban-ordens) | Uma instrução de pagamento ao banco (ERP-0124). | 26 |
| [`ban_remessas`](#ban-remessas) | Arquivo enviado ao banco, com hash e protocolo da transmissão (ERP-0119/0120/0121). | 22 |
| [`ban_retornos`](#ban-retornos) | Arquivo de retorno processado, com os totais do que o banco confirmou (ERP-0123). | 18 |
| [`ban_trocas_arquivo`](#ban-trocas-arquivo) | Cada arquivo enviado ou recebido por um canal, com hash e resultado do processamento. | 9 |
| [`cob_adquirentes`](#cob-adquirentes) | Credenciadora de cartões: | 13 |
| [`cob_boletos`](#cob-boletos) | Cob boletos | 22 |
| [`cob_convenios`](#cob-convenios) | Carteira de cobrança contratada no banco: | 27 |
| [`cob_pix`](#cob-pix) | Cobrança Pix de um título (BR Code com txid). | 16 |
| [`cob_remessas`](#cob-remessas) | Cob remessas | 11 |
| [`cob_retornos`](#cob-retornos) | Cob retornos | 14 |
| [`cob_vendas_cartao`](#cob-vendas-cartao) | Venda no cartão: o título do cliente é substituído por recebíveis contra a adquirente (um por parcela). | 20 |
| [`contas_bancarias`](#contas-bancarias) | Contas bancárias e caixas. | 15 |
| [`fg_cobranca`](#fg-cobranca) | Registro de cobrança de um título a receber: | 13 |
| [`fg_comprovantes_recebidos`](#fg-comprovantes-recebidos) | Fg comprovantes recebidos | 16 |
| [`fg_emprestimos`](#fg-emprestimos) | Empréstimo ou financiamento tomado; cada parcela vira um título a pagar. | 21 |
| [`fg_encontros`](#fg-encontros) | Compensação entre um título a receber e um a pagar do mesmo parceiro (ERP-0103). | 14 |
| [`fg_fluxo_dias`](#fg-fluxo-dias) | Fg fluxo dias | 9 |
| [`fg_fluxo_itens`](#fg-fluxo-itens) | Fg fluxo itens | 23 |
| [`fg_fluxo_mensagens`](#fg-fluxo-mensagens) | Conversa do dia entre o diretor financeiro e a equipe (todos com acesso ao fluxo veem; @email avisa). | 6 |
| [`fg_prestacao_itens`](#fg-prestacao-itens) | Fg prestacao itens | 7 |
| [`fg_prestacoes`](#fg-prestacoes) | Prestação de contas de um adiantamento: | 16 |
| [`fg_programacoes`](#fg-programacoes) | Agendamento de pagamento de um título a pagar, executado pelo Financeiro na data programada. | 16 |
| [`fg_recorrentes`](#fg-recorrentes) | Modelo de lançamento que se repete todo mês (aluguel, contrato, mensalidade). | 18 |
| [`fg_solicitacoes_aprovacao`](#fg-solicitacoes-aprovacao) | Operação financeira sensível aguardando aprovação: | 15 |
| [`fin_excecoes_credito`](#fin-excecoes-credito) | Fin excecoes crédito | 10 |
| [`fin_solicitacoes_limite`](#fin-solicitacoes-limite) | Fin solicitacoes limite | 11 |
| [`lotes_baixa`](#lotes-baixa) | Lotes baixa | 5 |
| [`movimentos_bancarios`](#movimentos-bancarios) | Item do extrato de caixa. | 19 |
| [`parametros_financeiros`](#parametros-financeiros) | Parâmetros do financeiro por coligada. | 14 |
| [`tes_ajustes_cambiais`](#tes-ajustes-cambiais) | Tes ajustes cambiais | 9 |
| [`tes_aplicacao_movimentos`](#tes-aplicacao-movimentos) | Tes aplicacao movimentos | 8 |
| [`tes_aplicacoes`](#tes-aplicacoes) | Tes aplicacoes | 20 |
| [`tes_config_pos_fixado`](#tes-config-pos-fixado) | Tes config pos fixado | 4 |
| [`tes_config_reajuste`](#tes-config-reajuste) | Data-base e índice de reajuste de um pagamento recorrente (o modelo do Financeiro não muda). | 6 |
| [`tes_contratos_cambio`](#tes-contratos-cambio) | Tes contratos câmbio | 19 |
| [`tes_correcoes_emprestimo`](#tes-correcoes-emprestimo) | Correção mensal do empréstimo pós-fixado: | 9 |
| [`tes_cronograma_emprestimo`](#tes-cronograma-emprestimo) | Cronograma vivo do empréstimo pós-fixado: | 8 |
| [`tes_fechamentos`](#tes-fechamentos) | Período financeiro fechado: | 11 |
| [`tes_fechamentos_diarios`](#tes-fechamentos-diarios) | Tes fechamentos diarios | 10 |
| [`tes_garantias`](#tes-garantias) | Tes garantias | 17 |
| [`tes_indices`](#tes-indices) | Variação mensal de um índice (CDI, SELIC, IPCA, IGP-M, INPC, TR ou um índice próprio), em % no mês. | 5 |
| [`tes_intercompany`](#tes-intercompany) | Uma coligada paga a conta de outra: | 12 |
| [`tes_operacao_titulos`](#tes-operacao-titulos) | Tes operação títulos | 7 |
| [`tes_operacoes_recebiveis`](#tes-operacoes-recebiveis) | Tes operações recebiveis | 19 |
| [`tes_pooling`](#tes-pooling) | Tes pooling | 7 |
| [`tes_pooling_execucoes`](#tes-pooling-execucoes) | Tes pooling execucoes | 7 |
| [`tes_reajustes_recorrente`](#tes-reajustes-recorrente) | Tes reajustes recorrente | 8 |
| [`tes_regua_atribuicoes`](#tes-regua-atribuicoes) | Tes regua atribuicoes | 7 |
| [`tes_regua_etapas`](#tes-regua-etapas) | Tes regua etapas | 5 |
| [`tes_regua_execucoes`](#tes-regua-execucoes) | Tes regua execucoes | 6 |
| [`tes_reguas`](#tes-reguas) | Tes reguas | 7 |
| [`tes_titulos_moeda`](#tes-titulos-moeda) | Título em moeda estrangeira: | 6 |
| [`tipos_documento`](#tipos-documento) | Tipo de documento financeiro (duplicata, boleto, nota promissória, aluguel...). | 8 |
| [`titulo_alertas_duplicidade`](#titulo-alertas-duplicidade) | Título parecido com outro já existente (mesmo parceiro, valor e vencimento próximo ou mesmo documento). | 7 |
| [`titulo_anexos`](#titulo-anexos) | Título anexos | 10 |
| [`titulo_complementos`](#titulo-complementos) | Abas de integração bancária, fiscal e folha, dados adicionais, campos opcionais e LCDPR do título. | 32 |
| [`titulo_rateios`](#titulo-rateios) | Rateio do título por centro de custo (soma = 100%). | 5 |
| [`titulo_relacoes`](#titulo-relacoes) | Vínculo entre títulos: | 7 |
| [`titulo_versoes`](#titulo-versoes) | Fotografia do título antes de cada alteração, com o motivo. | 8 |
| [`titulos`](#titulos) | Títulos financeiros a receber e a pagar (uma linha por parcela). | 41 |

## Diagramas de entidades e relacionamentos

O módulo está dividido em grupos: uma tabela central e as que dependem dela. Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário. As ligações com tabelas de fora do grupo vêm listadas abaixo de cada diagrama. Linha `||--o{`: ligação obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

As ligações com `usuarios` (quem criou, aprovou ou é responsável), `coligadas` (empresa) e `filiais` ficam fora dos desenhos, porque quase toda tabela tem; elas aparecem como FK na caixa e no dicionário.

### 1. titulos e as tabelas que dependem dela

![titulos e as tabelas que dependem dela](diagramas/financeiro-1.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    titulos {
        int id PK
        int filial_id FK
        int tipo_documento_id FK
        int parceiro_id FK
        int natureza_id FK
        int centro_custo_id FK
        int conta_prevista_id FK
        int acordo_id FK
        int responsavel_disputa_id FK
    }
    baixas {
        int id PK
        int titulo_id FK
        int conta_bancaria_id FK
        int lote_id FK
        int acordo_id FK
        int adiantamento_id FK
    }
    fg_prestacoes {
        int id PK
        int filial_id FK
        int adiantamento_id FK
        int responsavel_id FK
        int titulo_despesa_id FK
        int aprovador_id FK
    }
    ban_ordens {
        int id PK
        int coligada_id FK
        int convenio_id FK
        int lote_id FK
        int titulo_id FK
        int favorecido_id FK
        int baixa_id FK
        int movimento_id FK
    }
    fg_fluxo_itens {
        int id PK
        int dia_id FK
        int coligada_id FK
        int filial_id FK
        int natureza_id FK
        int titulo_id FK
        int parceiro_id FK
        int conta_bancaria_id FK
        int conta_destino_id FK
        int incluido_por_id FK
        int decidido_por_id FK
    }
    tes_operacoes_recebiveis {
        int id PK
        int coligada_id FK
        int filial_id FK
        int contraparte_id FK
        int conta_bancaria_id FK
        int titulo_passivo_id FK
        int movimento_id FK
        int lancamento_id FK
    }
    tes_regua_execucoes {
        int id PK
        int etapa_id FK
        int titulo_id FK
    }
    ban_of_pagamentos {
        int id PK
        int coligada_id FK
        int conta_id FK
        int titulo_id FK
        varchar id_externo UK
        int baixa_id FK
        int usuario_id FK
    }
    titulos |o--o{ baixas : "adiantamento_id"
    titulos ||--o{ baixas : "titulo_id"
    titulos ||--o{ fg_prestacoes : "adiantamento_id"
    titulos |o--o{ fg_prestacoes : "titulo_despesa_id"
    baixas |o--o{ ban_ordens : "baixa_id"
    titulos |o--o{ ban_ordens : "titulo_id"
    titulos |o--o{ fg_fluxo_itens : "titulo_id"
    titulos |o--o{ tes_operacoes_recebiveis : "titulo_passivo_id"
    titulos ||--o{ tes_regua_execucoes : "titulo_id"
    baixas |o--o{ ban_of_pagamentos : "baixa_id"
    titulos ||--o{ ban_of_pagamentos : "titulo_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `baixas.acordo_id` → `acordos` (Financeiro, tesouraria e cobrança); `baixas.conta_bancaria_id` → `contas_bancarias` (Financeiro, tesouraria e cobrança); `baixas.lote_id` → `lotes_baixa` (Financeiro, tesouraria e cobrança); `ban_of_pagamentos.conta_id` → `ban_of_contas` (Financeiro, tesouraria e cobrança); `ban_ordens.convenio_id` → `ban_convenios` (Financeiro, tesouraria e cobrança); `ban_ordens.favorecido_id` → `ban_favorecidos` (Financeiro, tesouraria e cobrança); `ban_ordens.lote_id` → `ban_lotes` (Financeiro, tesouraria e cobrança); `ban_ordens.movimento_id` → `movimentos_bancarios` (Financeiro, tesouraria e cobrança); `fg_fluxo_itens.conta_bancaria_id` → `contas_bancarias` (Financeiro, tesouraria e cobrança); `fg_fluxo_itens.conta_destino_id` → `contas_bancarias` (Financeiro, tesouraria e cobrança); `fg_fluxo_itens.dia_id` → `fg_fluxo_dias` (Financeiro, tesouraria e cobrança); `fg_fluxo_itens.natureza_id` → `naturezas_financeiras` (Cadastros); `fg_fluxo_itens.parceiro_id` → `parceiros` (Cadastros); `tes_operacoes_recebiveis.conta_bancaria_id` → `contas_bancarias` (Financeiro, tesouraria e cobrança); `tes_operacoes_recebiveis.contraparte_id` → `parceiros` (Cadastros); `tes_operacoes_recebiveis.lancamento_id` → `lancamentos_contabeis` (Contábil e controladoria); `tes_operacoes_recebiveis.movimento_id` → `movimentos_bancarios` (Financeiro, tesouraria e cobrança); `tes_regua_execucoes.etapa_id` → `tes_regua_etapas` (Financeiro, tesouraria e cobrança); `titulos.acordo_id` → `acordos` (Financeiro, tesouraria e cobrança); `titulos.centro_custo_id` → `centros_custo` (Contábil e controladoria); `titulos.conta_prevista_id` → `contas_bancarias` (Financeiro, tesouraria e cobrança); `titulos.natureza_id` → `naturezas_financeiras` (Cadastros); `titulos.parceiro_id` → `parceiros` (Cadastros); `titulos.tipo_documento_id` → `tipos_documento` (Financeiro, tesouraria e cobrança).

### 2. titulos e as tabelas que dependem dela

![titulos e as tabelas que dependem dela](diagramas/financeiro-2.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    titulos {
        int id PK
        int filial_id FK
        int tipo_documento_id FK
        int parceiro_id FK
        int natureza_id FK
        int centro_custo_id FK
        int conta_prevista_id FK
        int acordo_id FK
        int responsavel_disputa_id FK
    }
    cob_boletos {
        int id PK
        int convenio_id FK
        int titulo_id FK
        int remessa_id FK
        int remessa_baixa_id FK
        int baixa_id FK
        int usuario_id FK
    }
    cob_pix {
        int id PK
        int convenio_id FK
        int titulo_id FK
        varchar txid UK
        varchar e2e_id UK
        int baixa_id FK
        int usuario_id FK
    }
    cob_vendas_cartao {
        int id PK
        int adquirente_id FK
        int titulo_id FK
        int filial_id FK
        int baixa_id FK
        int usuario_id FK
    }
    fg_cobranca {
        int id PK
        int titulo_id FK
        int acordo_id FK
        int usuario_id FK
    }
    fg_encontros {
        int id PK
        int filial_id FK
        int parceiro_id FK
        int receber_id FK
        int pagar_id FK
        int baixa_receber_id FK
        int baixa_pagar_id FK
        int usuario_id FK
    }
    fg_programacoes {
        int id PK
        int titulo_id FK
        int filial_id FK
        int conta_bancaria_id FK
        int substituida_por_id FK
        int baixa_id FK
        int usuario_id FK
    }
    tes_ajustes_cambiais {
        int id PK
        int titulo_id FK
        int lancamento_id FK
    }
    titulos ||--o{ cob_boletos : "titulo_id"
    titulos ||--o{ cob_pix : "titulo_id"
    titulos ||--o{ cob_vendas_cartao : "titulo_id"
    titulos ||--o{ fg_cobranca : "titulo_id"
    titulos ||--o{ fg_encontros : "pagar_id"
    titulos ||--o{ fg_encontros : "receber_id"
    fg_programacoes |o--o{ fg_programacoes : "substituida_por_id"
    titulos ||--o{ fg_programacoes : "titulo_id"
    titulos ||--o{ tes_ajustes_cambiais : "titulo_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cob_boletos.baixa_id` → `baixas` (Financeiro, tesouraria e cobrança); `cob_boletos.convenio_id` → `cob_convenios` (Financeiro, tesouraria e cobrança); `cob_boletos.remessa_baixa_id` → `cob_remessas` (Financeiro, tesouraria e cobrança); `cob_boletos.remessa_id` → `cob_remessas` (Financeiro, tesouraria e cobrança); `cob_pix.baixa_id` → `baixas` (Financeiro, tesouraria e cobrança); `cob_pix.convenio_id` → `cob_convenios` (Financeiro, tesouraria e cobrança); `cob_vendas_cartao.adquirente_id` → `cob_adquirentes` (Financeiro, tesouraria e cobrança); `cob_vendas_cartao.baixa_id` → `baixas` (Financeiro, tesouraria e cobrança); `fg_cobranca.acordo_id` → `acordos` (Financeiro, tesouraria e cobrança); `fg_encontros.baixa_pagar_id` → `baixas` (Financeiro, tesouraria e cobrança); `fg_encontros.baixa_receber_id` → `baixas` (Financeiro, tesouraria e cobrança); `fg_encontros.parceiro_id` → `parceiros` (Cadastros); `fg_programacoes.baixa_id` → `baixas` (Financeiro, tesouraria e cobrança); `fg_programacoes.conta_bancaria_id` → `contas_bancarias` (Financeiro, tesouraria e cobrança); `tes_ajustes_cambiais.lancamento_id` → `lancamentos_contabeis` (Contábil e controladoria); `titulos.acordo_id` → `acordos` (Financeiro, tesouraria e cobrança); `titulos.centro_custo_id` → `centros_custo` (Contábil e controladoria); `titulos.conta_prevista_id` → `contas_bancarias` (Financeiro, tesouraria e cobrança); `titulos.natureza_id` → `naturezas_financeiras` (Cadastros); `titulos.parceiro_id` → `parceiros` (Cadastros); `titulos.tipo_documento_id` → `tipos_documento` (Financeiro, tesouraria e cobrança).

### 3. titulos e as tabelas que dependem dela

![titulos e as tabelas que dependem dela](diagramas/financeiro-3.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    titulos {
        int id PK
        int filial_id FK
        int tipo_documento_id FK
        int parceiro_id FK
        int natureza_id FK
        int centro_custo_id FK
        int conta_prevista_id FK
        int acordo_id FK
        int responsavel_disputa_id FK
    }
    tes_contratos_cambio {
        int id PK
        int coligada_id FK
        int banco_id FK
        int titulo_id FK
        int conta_bancaria_id FK
        int baixa_id FK
    }
    tes_cronograma_emprestimo {
        int id PK
        int emprestimo_id FK
        int titulo_id FK
    }
    tes_intercompany {
        int id PK
        int coligada_pagadora_id FK
        int conta_bancaria_id FK
        int titulo_id FK
        int titulo_receber_id FK
        int titulo_pagar_id FK
        int movimento_id FK
    }
    tes_operacao_titulos {
        int id PK
        int operacao_id FK
        int titulo_id FK
    }
    tes_titulos_moeda {
        int id PK
        int titulo_id FK,UK
    }
    titulo_alertas_duplicidade {
        int id PK
        int titulo_id FK
        int semelhante_id FK
    }
    titulo_anexos {
        int id PK
        int titulo_id FK
    }
    titulos |o--o{ tes_contratos_cambio : "titulo_id"
    titulos |o--o{ tes_cronograma_emprestimo : "titulo_id"
    titulos ||--o{ tes_intercompany : "titulo_id"
    titulos |o--o{ tes_intercompany : "titulo_pagar_id"
    titulos |o--o{ tes_intercompany : "titulo_receber_id"
    titulos ||--o{ tes_operacao_titulos : "titulo_id"
    titulos ||--o{ tes_titulos_moeda : "titulo_id"
    titulos ||--o{ titulo_alertas_duplicidade : "semelhante_id"
    titulos ||--o{ titulo_alertas_duplicidade : "titulo_id"
    titulos ||--o{ titulo_anexos : "titulo_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `tes_contratos_cambio.baixa_id` → `baixas` (Financeiro, tesouraria e cobrança); `tes_contratos_cambio.banco_id` → `parceiros` (Cadastros); `tes_contratos_cambio.conta_bancaria_id` → `contas_bancarias` (Financeiro, tesouraria e cobrança); `tes_cronograma_emprestimo.emprestimo_id` → `fg_emprestimos` (Financeiro, tesouraria e cobrança); `tes_intercompany.conta_bancaria_id` → `contas_bancarias` (Financeiro, tesouraria e cobrança); `tes_intercompany.movimento_id` → `movimentos_bancarios` (Financeiro, tesouraria e cobrança); `tes_operacao_titulos.operacao_id` → `tes_operacoes_recebiveis` (Financeiro, tesouraria e cobrança); `titulos.acordo_id` → `acordos` (Financeiro, tesouraria e cobrança); `titulos.centro_custo_id` → `centros_custo` (Contábil e controladoria); `titulos.conta_prevista_id` → `contas_bancarias` (Financeiro, tesouraria e cobrança); `titulos.natureza_id` → `naturezas_financeiras` (Cadastros); `titulos.parceiro_id` → `parceiros` (Cadastros); `titulos.tipo_documento_id` → `tipos_documento` (Financeiro, tesouraria e cobrança).

### 4. titulos e as tabelas que dependem dela

![titulos e as tabelas que dependem dela](diagramas/financeiro-4.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    titulos {
        int id PK
        int filial_id FK
        int tipo_documento_id FK
        int parceiro_id FK
        int natureza_id FK
        int centro_custo_id FK
        int conta_prevista_id FK
        int acordo_id FK
        int responsavel_disputa_id FK
    }
    titulo_complementos {
        int id PK
        int titulo_id FK,UK
        int vendedor_id FK
    }
    titulo_rateios {
        int id PK
        int titulo_id FK
        int centro_custo_id FK
    }
    titulo_relacoes {
        int id PK
        int origem_id FK
        int destino_id FK
    }
    titulo_versoes {
        int id PK
        int titulo_id FK
    }
    titulos ||--o{ titulo_complementos : "titulo_id"
    titulos ||--o{ titulo_rateios : "titulo_id"
    titulos ||--o{ titulo_relacoes : "destino_id"
    titulos ||--o{ titulo_relacoes : "origem_id"
    titulos ||--o{ titulo_versoes : "titulo_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `titulo_complementos.vendedor_id` → `vendedores` (Cadastros); `titulo_rateios.centro_custo_id` → `centros_custo` (Contábil e controladoria); `titulos.acordo_id` → `acordos` (Financeiro, tesouraria e cobrança); `titulos.centro_custo_id` → `centros_custo` (Contábil e controladoria); `titulos.conta_prevista_id` → `contas_bancarias` (Financeiro, tesouraria e cobrança); `titulos.natureza_id` → `naturezas_financeiras` (Cadastros); `titulos.parceiro_id` → `parceiros` (Cadastros); `titulos.tipo_documento_id` → `tipos_documento` (Financeiro, tesouraria e cobrança).

### 5. contas_bancarias e as tabelas que dependem dela

![contas_bancarias e as tabelas que dependem dela](diagramas/financeiro-5.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    contas_bancarias {
        int id PK
        int coligada_id FK
        int filial_id FK
        int conta_contabil_id FK
    }
    ban_convenios {
        int id PK
        int coligada_id FK
        int filial_id FK
        int conta_bancaria_id FK
    }
    cob_convenios {
        int id PK
        int coligada_id FK
        int filial_id FK
        int conta_bancaria_id FK
        varchar codigo UK
    }
    movimentos_bancarios {
        int id PK
        int conta_bancaria_id FK
        int natureza_id FK
        int baixa_id FK
        int lote_id FK
        int estorno_de_id FK
    }
    fg_emprestimos {
        int id PK
        int filial_id FK
        int credor_id FK
        int natureza_id FK
        int conta_bancaria_id FK
        int movimento_entrada_id FK
        int usuario_id FK
    }
    ban_credenciais {
        int id PK
        int coligada_id FK
        int convenio_id FK,UK
        int convenio_cobranca_id FK,UK
        int conta_bancaria_id FK,UK
    }
    tes_aplicacoes {
        int id PK
        int coligada_id FK
        int conta_origem_id FK
        int conta_aplicacao_id FK
        int instituicao_id FK
    }
    ban_extratos {
        int id PK
        int conta_bancaria_id FK
        varchar hash_arquivo UK
        int usuario_id FK
    }
    contas_bancarias ||--o{ ban_convenios : "conta_bancaria_id"
    contas_bancarias ||--o{ cob_convenios : "conta_bancaria_id"
    contas_bancarias ||--o{ movimentos_bancarios : "conta_bancaria_id"
    movimentos_bancarios |o--o{ movimentos_bancarios : "estorno_de_id"
    contas_bancarias |o--o{ fg_emprestimos : "conta_bancaria_id"
    movimentos_bancarios |o--o{ fg_emprestimos : "movimento_entrada_id"
    contas_bancarias |o--o{ ban_credenciais : "conta_bancaria_id"
    cob_convenios |o--o{ ban_credenciais : "convenio_cobranca_id"
    ban_convenios |o--o{ ban_credenciais : "convenio_id"
    contas_bancarias ||--o{ tes_aplicacoes : "conta_aplicacao_id"
    contas_bancarias ||--o{ tes_aplicacoes : "conta_origem_id"
    contas_bancarias ||--o{ ban_extratos : "conta_bancaria_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `contas_bancarias.conta_contabil_id` → `plano_contas` (Contábil e controladoria); `fg_emprestimos.credor_id` → `parceiros` (Cadastros); `fg_emprestimos.natureza_id` → `naturezas_financeiras` (Cadastros); `movimentos_bancarios.baixa_id` → `baixas` (Financeiro, tesouraria e cobrança); `movimentos_bancarios.lote_id` → `lotes_baixa` (Financeiro, tesouraria e cobrança); `movimentos_bancarios.natureza_id` → `naturezas_financeiras` (Cadastros); `tes_aplicacoes.instituicao_id` → `parceiros` (Cadastros).

### 6. contas_bancarias e as tabelas que dependem dela

![contas_bancarias e as tabelas que dependem dela](diagramas/financeiro-6.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    contas_bancarias {
        int id PK
        int coligada_id FK
        int filial_id FK
        int conta_contabil_id FK
    }
    ban_of_contas {
        int id PK
        int conexao_id FK
        int conta_bancaria_id FK,UK
    }
    cob_adquirentes {
        int id PK
        int coligada_id FK
        int parceiro_id FK
        int conta_bancaria_id FK
    }
    tes_pooling {
        int id PK
        int conta_master_id FK
    }
    ban_extrato_linhas {
        int id PK
        int extrato_id FK
        int conta_bancaria_id FK
        int conciliado_por FK
    }
    tes_fechamentos_diarios {
        int id PK
        int conta_bancaria_id FK
    }
    contas_bancarias |o--o{ ban_of_contas : "conta_bancaria_id"
    contas_bancarias ||--o{ cob_adquirentes : "conta_bancaria_id"
    contas_bancarias ||--o{ tes_pooling : "conta_master_id"
    contas_bancarias ||--o{ ban_extrato_linhas : "conta_bancaria_id"
    contas_bancarias ||--o{ tes_fechamentos_diarios : "conta_bancaria_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ban_extrato_linhas.extrato_id` → `ban_extratos` (Financeiro, tesouraria e cobrança); `ban_of_contas.conexao_id` → `ban_of_conexoes` (Financeiro, tesouraria e cobrança); `cob_adquirentes.parceiro_id` → `parceiros` (Cadastros); `contas_bancarias.conta_contabil_id` → `plano_contas` (Contábil e controladoria).

### 7. ban_convenios e as tabelas que dependem dela

![ban_convenios e as tabelas que dependem dela](diagramas/financeiro-7.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ban_convenios {
        int id PK
        int coligada_id FK
        int filial_id FK
        int conta_bancaria_id FK
    }
    ban_lotes {
        int id PK
        int coligada_id FK
        int convenio_id FK
        int criado_por FK
        int aprovado_por FK
    }
    ban_remessas {
        int id PK
        int coligada_id FK
        int convenio_id FK
        int lote_id FK
        int gerada_por FK
    }
    ban_retornos {
        int id PK
        int coligada_id FK
        int convenio_id FK
        int remessa_id FK
        int usuario_id FK
    }
    ban_convenios ||--o{ ban_lotes : "convenio_id"
    ban_convenios ||--o{ ban_remessas : "convenio_id"
    ban_lotes ||--o{ ban_remessas : "lote_id"
    ban_convenios ||--o{ ban_retornos : "convenio_id"
    ban_remessas |o--o{ ban_retornos : "remessa_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ban_convenios.conta_bancaria_id` → `contas_bancarias` (Financeiro, tesouraria e cobrança).

### 8. cob_convenios e as tabelas que dependem dela

![cob_convenios e as tabelas que dependem dela](diagramas/financeiro-8.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cob_convenios {
        int id PK
        int coligada_id FK
        int filial_id FK
        int conta_bancaria_id FK
        varchar codigo UK
    }
    cob_remessas {
        int id PK
        int convenio_id FK
        int usuario_id FK
    }
    cob_retornos {
        int id PK
        int convenio_id FK
        varchar hash_conteudo UK
        int usuario_id FK
    }
    cob_convenios ||--o{ cob_remessas : "convenio_id"
    cob_convenios ||--o{ cob_retornos : "convenio_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cob_convenios.conta_bancaria_id` → `contas_bancarias` (Financeiro, tesouraria e cobrança).

### 9. movimentos_bancarios e as tabelas que dependem dela

![movimentos_bancarios e as tabelas que dependem dela](diagramas/financeiro-9.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    movimentos_bancarios {
        int id PK
        int conta_bancaria_id FK
        int natureza_id FK
        int baixa_id FK
        int lote_id FK
        int estorno_de_id FK
    }
    tes_aplicacao_movimentos {
        int id PK
        int aplicacao_id FK
        int movimento_bancario_id FK
    }
    movimentos_bancarios |o--o{ movimentos_bancarios : "estorno_de_id"
    movimentos_bancarios |o--o{ tes_aplicacao_movimentos : "movimento_bancario_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `movimentos_bancarios.baixa_id` → `baixas` (Financeiro, tesouraria e cobrança); `movimentos_bancarios.conta_bancaria_id` → `contas_bancarias` (Financeiro, tesouraria e cobrança); `movimentos_bancarios.lote_id` → `lotes_baixa` (Financeiro, tesouraria e cobrança); `movimentos_bancarios.natureza_id` → `naturezas_financeiras` (Cadastros); `tes_aplicacao_movimentos.aplicacao_id` → `tes_aplicacoes` (Financeiro, tesouraria e cobrança).

### 10. fg_emprestimos e as tabelas que dependem dela

![fg_emprestimos e as tabelas que dependem dela](diagramas/financeiro-10.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    fg_emprestimos {
        int id PK
        int filial_id FK
        int credor_id FK
        int natureza_id FK
        int conta_bancaria_id FK
        int movimento_entrada_id FK
        int usuario_id FK
    }
    tes_config_pos_fixado {
        int id PK
        int emprestimo_id FK,UK
    }
    tes_correcoes_emprestimo {
        int id PK
        int emprestimo_id FK
    }
    tes_garantias {
        int id PK
        int coligada_id FK
        int parceiro_id FK
        int emprestimo_id FK
        int aplicacao_id FK
    }
    fg_emprestimos ||--o{ tes_config_pos_fixado : "emprestimo_id"
    fg_emprestimos ||--o{ tes_correcoes_emprestimo : "emprestimo_id"
    fg_emprestimos |o--o{ tes_garantias : "emprestimo_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `fg_emprestimos.conta_bancaria_id` → `contas_bancarias` (Financeiro, tesouraria e cobrança); `fg_emprestimos.credor_id` → `parceiros` (Cadastros); `fg_emprestimos.movimento_entrada_id` → `movimentos_bancarios` (Financeiro, tesouraria e cobrança); `fg_emprestimos.natureza_id` → `naturezas_financeiras` (Cadastros); `tes_garantias.aplicacao_id` → `tes_aplicacoes` (Financeiro, tesouraria e cobrança); `tes_garantias.parceiro_id` → `parceiros` (Cadastros).

### 11. ban_credenciais e as tabelas que dependem dela

![ban_credenciais e as tabelas que dependem dela](diagramas/financeiro-11.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ban_credenciais {
        int id PK
        int coligada_id FK
        int convenio_id FK,UK
        int convenio_cobranca_id FK,UK
        int conta_bancaria_id FK,UK
    }
    ban_chamadas_api {
        int id PK
        int credencial_id FK
    }
    ban_trocas_arquivo {
        int id PK
        int credencial_id FK
    }
    ban_credenciais ||--o{ ban_chamadas_api : "credencial_id"
    ban_credenciais ||--o{ ban_trocas_arquivo : "credencial_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ban_credenciais.conta_bancaria_id` → `contas_bancarias` (Financeiro, tesouraria e cobrança); `ban_credenciais.convenio_cobranca_id` → `cob_convenios` (Financeiro, tesouraria e cobrança); `ban_credenciais.convenio_id` → `ban_convenios` (Financeiro, tesouraria e cobrança).

### 12. fg_fluxo_dias e as tabelas que dependem dela

![fg_fluxo_dias e as tabelas que dependem dela](diagramas/financeiro-12.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    fg_fluxo_dias {
        int id PK
        date data UK
        int aberto_por_id FK
        int fechado_por_id FK
    }
    fg_fluxo_mensagens {
        int id PK
        int dia_id FK
        int item_id FK
        int autor_id FK
    }
    fg_fluxo_dias ||--o{ fg_fluxo_mensagens : "dia_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `fg_fluxo_mensagens.item_id` → `fg_fluxo_itens` (Financeiro, tesouraria e cobrança).

### 13. fg_prestacoes e as tabelas que dependem dela

![fg_prestacoes e as tabelas que dependem dela](diagramas/financeiro-13.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    fg_prestacoes {
        int id PK
        int filial_id FK
        int adiantamento_id FK
        int responsavel_id FK
        int titulo_despesa_id FK
        int aprovador_id FK
    }
    fg_comprovantes_recebidos {
        int id PK
        int filial_id FK
        int usuario_id FK
        int prestacao_id FK
    }
    fg_prestacao_itens {
        int id PK
        int prestacao_id FK
    }
    fg_prestacoes |o--o{ fg_comprovantes_recebidos : "prestacao_id"
    fg_prestacoes ||--o{ fg_prestacao_itens : "prestacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `fg_prestacoes.adiantamento_id` → `titulos` (Financeiro, tesouraria e cobrança); `fg_prestacoes.titulo_despesa_id` → `titulos` (Financeiro, tesouraria e cobrança).

### 14. fg_recorrentes e as tabelas que dependem dela

![fg_recorrentes e as tabelas que dependem dela](diagramas/financeiro-14.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    fg_recorrentes {
        int id PK
        int filial_id FK
        int parceiro_id FK
        int natureza_id FK
        int centro_custo_id FK
    }
    tes_config_reajuste {
        int id PK
        int recorrente_id FK,UK
    }
    tes_reajustes_recorrente {
        int id PK
        int recorrente_id FK
    }
    fg_recorrentes ||--o{ tes_config_reajuste : "recorrente_id"
    fg_recorrentes ||--o{ tes_reajustes_recorrente : "recorrente_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `fg_recorrentes.centro_custo_id` → `centros_custo` (Contábil e controladoria); `fg_recorrentes.natureza_id` → `naturezas_financeiras` (Cadastros); `fg_recorrentes.parceiro_id` → `parceiros` (Cadastros).

### 15. ban_of_agregadores e as tabelas que dependem dela

![ban_of_agregadores e as tabelas que dependem dela](diagramas/financeiro-15.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ban_of_agregadores {
        int id PK
        int coligada_id FK,UK
    }
    ban_of_conexoes {
        int id PK
        int coligada_id FK
        int agregador_id FK
        int conectado_por FK
    }
    ban_of_agregadores ||--o{ ban_of_conexoes : "agregador_id"
```

</details>

### 16. ban_ordens e as tabelas que dependem dela

![ban_ordens e as tabelas que dependem dela](diagramas/financeiro-16.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ban_ordens {
        int id PK
        int coligada_id FK
        int convenio_id FK
        int lote_id FK
        int titulo_id FK
        int favorecido_id FK
        int baixa_id FK
        int movimento_id FK
    }
    ban_eventos_ordem {
        int id PK
        int ordem_id FK
        int usuario_id FK
    }
    ban_ordens ||--o{ ban_eventos_ordem : "ordem_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ban_ordens.baixa_id` → `baixas` (Financeiro, tesouraria e cobrança); `ban_ordens.convenio_id` → `ban_convenios` (Financeiro, tesouraria e cobrança); `ban_ordens.favorecido_id` → `ban_favorecidos` (Financeiro, tesouraria e cobrança); `ban_ordens.lote_id` → `ban_lotes` (Financeiro, tesouraria e cobrança); `ban_ordens.movimento_id` → `movimentos_bancarios` (Financeiro, tesouraria e cobrança); `ban_ordens.titulo_id` → `titulos` (Financeiro, tesouraria e cobrança).

### 17. tes_pooling e as tabelas que dependem dela

![tes_pooling e as tabelas que dependem dela](diagramas/financeiro-17.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    tes_pooling {
        int id PK
        int conta_master_id FK
    }
    tes_pooling_execucoes {
        int id PK
        int regra_id FK
    }
    tes_pooling ||--o{ tes_pooling_execucoes : "regra_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `tes_pooling.conta_master_id` → `contas_bancarias` (Financeiro, tesouraria e cobrança).

### 18. tes_regua_execucoes e as tabelas que dependem dela

![tes_regua_execucoes e as tabelas que dependem dela](diagramas/financeiro-18.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    tes_regua_execucoes {
        int id PK
        int etapa_id FK
        int titulo_id FK
    }
    tes_regua_atribuicoes {
        int id PK
        int execucao_id FK,UK
        int responsavel_id FK
        int atribuida_por_id FK
    }
    tes_regua_execucoes ||--o{ tes_regua_atribuicoes : "execucao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `tes_regua_execucoes.etapa_id` → `tes_regua_etapas` (Financeiro, tesouraria e cobrança); `tes_regua_execucoes.titulo_id` → `titulos` (Financeiro, tesouraria e cobrança).

### 19. tes_reguas e as tabelas que dependem dela

![tes_reguas e as tabelas que dependem dela](diagramas/financeiro-19.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    tes_reguas {
        int id PK
        int grupo_parceiro_id FK
    }
    tes_regua_etapas {
        int id PK
        int regua_id FK
    }
    tes_reguas ||--o{ tes_regua_etapas : "regua_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `tes_reguas.grupo_parceiro_id` → `grupos_parceiro` (Cadastros).

### 20. Tabelas sem ligação direta entre si: acordos, ban_favorecidos, fg_solicitacoes_aprovacao…

![Tabelas sem ligação direta entre si: acordos, ban_favorecidos, fg_solicitacoes_aprovacao…](diagramas/financeiro-20.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    acordos {
        int id PK
        int filial_id FK
        int parceiro_id FK
    }
    ban_favorecidos {
        int id PK
        int coligada_id FK
        int parceiro_id FK
        int funcionario_id FK
        int aprovado_por FK
    }
    fg_solicitacoes_aprovacao {
        int id PK
        int coligada_id FK
        int filial_id FK
        int solicitante_id FK
        int decisor_id FK
    }
    fin_excecoes_credito {
        int id PK
        int parceiro_id FK
        int solicitante_id FK
        int decidido_por_id FK
    }
    fin_solicitacoes_limite {
        int id PK
        int parceiro_id FK
        int solicitante_id FK
        int decidido_por_id FK
    }
    lotes_baixa {
        int id PK
    }
    parametros_financeiros {
        int coligada_id PK,FK
    }
    tes_fechamentos {
        int id PK
        int coligada_id FK
    }
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `acordos.parceiro_id` → `parceiros` (Cadastros); `ban_favorecidos.funcionario_id` → `funcionarios` (RH e folha); `ban_favorecidos.parceiro_id` → `parceiros` (Cadastros); `fin_excecoes_credito.parceiro_id` → `parceiros` (Cadastros); `fin_solicitacoes_limite.parceiro_id` → `parceiros` (Cadastros).

### 21. Tabelas sem ligação direta entre si: tes_indices, tipos_documento

![Tabelas sem ligação direta entre si: tes_indices, tipos_documento](diagramas/financeiro-21.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    tes_indices {
        int id PK
    }
    tipos_documento {
        int id PK
        int coligada_id FK
        varchar codigo UK
    }
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `acordos` | `parceiro_id` | `parceiros` | Cadastros |
| `ban_favorecidos` | `funcionario_id` | `funcionarios` | RH e folha |
| `ban_favorecidos` | `parceiro_id` | `parceiros` | Cadastros |
| `cob_adquirentes` | `parceiro_id` | `parceiros` | Cadastros |
| `contas_bancarias` | `conta_contabil_id` | `plano_contas` | Contábil e controladoria |
| `fg_emprestimos` | `credor_id` | `parceiros` | Cadastros |
| `fg_emprestimos` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `fg_encontros` | `parceiro_id` | `parceiros` | Cadastros |
| `fg_fluxo_itens` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `fg_fluxo_itens` | `parceiro_id` | `parceiros` | Cadastros |
| `fg_recorrentes` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `fg_recorrentes` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `fg_recorrentes` | `parceiro_id` | `parceiros` | Cadastros |
| `fin_excecoes_credito` | `parceiro_id` | `parceiros` | Cadastros |
| `fin_solicitacoes_limite` | `parceiro_id` | `parceiros` | Cadastros |
| `movimentos_bancarios` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `tes_ajustes_cambiais` | `lancamento_id` | `lancamentos_contabeis` | Contábil e controladoria |
| `tes_aplicacoes` | `instituicao_id` | `parceiros` | Cadastros |
| `tes_contratos_cambio` | `banco_id` | `parceiros` | Cadastros |
| `tes_garantias` | `parceiro_id` | `parceiros` | Cadastros |
| `tes_operacoes_recebiveis` | `contraparte_id` | `parceiros` | Cadastros |
| `tes_operacoes_recebiveis` | `lancamento_id` | `lancamentos_contabeis` | Contábil e controladoria |
| `tes_reguas` | `grupo_parceiro_id` | `grupos_parceiro` | Cadastros |
| `titulo_complementos` | `vendedor_id` | `vendedores` | Cadastros |
| `titulo_rateios` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `titulos` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `titulos` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `titulos` | `parceiro_id` | `parceiros` | Cadastros |
| `corp_filial_perfil` | `conta_bancaria_padrao_id` | `contas_bancarias` | Cadastros (entra) |
| `ctb_reconhecimentos_receita` | `titulo_id` | `titulos` | Contábil e controladoria (entra) |
| `ctr_garantias` | `titulo_id` | `titulos` | Contratos e jurídico (entra) |
| `ctr_medicoes` | `titulo_id` | `titulos` | Contratos e jurídico (entra) |
| `ctr_parcelas` | `titulo_id` | `titulos` | Contratos e jurídico (entra) |
| `ctr_rescisoes` | `titulo_id` | `titulos` | Contratos e jurídico (entra) |
| `fin_titulo_bloqueios` | `titulo_id` | `titulos` | Cadastros (entra) |
| `fis_config_nfce` | `conta_caixa_id` | `contas_bancarias` | Fiscal (entra) |
| `fis_cte` | `titulo_id` | `titulos` | Fiscal (entra) |
| `fis_nfe_complementar` | `titulo_id` | `titulos` | Fiscal (entra) |
| `fis_nfse` | `titulo_id` | `titulos` | Fiscal (entra) |
| `fis_retencoes` | `baixa_id` | `baixas` | Fiscal (entra) |
| `fis_retencoes` | `titulo_id` | `titulos` | Fiscal (entra) |
| `fis_retencoes` | `titulo_recolhimento_id` | `titulos` | Fiscal (entra) |
| `log_custos` | `titulo_id` | `titulos` | Estoque e logística (entra) |
| `log_ocorrencias` | `titulo_id` | `titulos` | Estoque e logística (entra) |
| `por_solicitacoes` | `titulo_financeiro_id` | `titulos` | Compras e portal do solicitante (entra) |
| `ptl_config` | `convenio_id` | `cob_convenios` | Comercial, CRM e serviços (entra) |
| `ptl_gateways` | `conta_bancaria_id` | `contas_bancarias` | Comercial, CRM e serviços (entra) |
| `ptl_pagamentos` | `baixa_id` | `baixas` | Comercial, CRM e serviços (entra) |
| `ptl_pagamentos` | `boleto_id` | `cob_boletos` | Comercial, CRM e serviços (entra) |
| `ptl_pagamentos` | `cobranca_pix_id` | `cob_pix` | Comercial, CRM e serviços (entra) |
| `ptl_pagamentos` | `titulo_id` | `titulos` | Comercial, CRM e serviços (entra) |

## Dicionário das tabelas

### acordos

Renegociação: títulos originais baixados por acordo e substituídos por novas parcelas.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `tipo` | VARCHAR(7) | sim |  |  | Tipo |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `data` | DATE | sim |  |  | Data |
| `valor_original` | NUMERIC(15, 2) | sim |  |  | Valor original |
| `juros` | NUMERIC(15, 2) | sim |  | 0 | Juros |
| `desconto` | NUMERIC(15, 2) | sim |  | 0 | Desconto |
| `valor_total` | NUMERIC(15, 2) | sim |  |  | Valor total |
| `status` | VARCHAR(9) | sim |  | ATIVO | Situação. ATIVO / CANCELADO |
| `observacao` | VARCHAR(250) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### baixas

Baixas (pagamentos e recebimentos) dos títulos.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `titulo_id` | INTEGER | sim | FK → `titulos.id` · índice |  | Título baixado (titulos.id) |
| `tipo` | VARCHAR(12) | sim |  | NORMAL | Tipo. NORMAL / COMPENSACAO / ACORDO / ADIANTAMENTO |
| `forma_pagamento` | VARCHAR(18) | sim |  | OUTROS | Forma de pagamento |
| `numero_documento` | VARCHAR(30) | não |  |  | Número documento. cheque, comprovante, autenticação |
| `conta_bancaria_id` | INTEGER | não | FK → `contas_bancarias.id` |  | Conta ou caixa da baixa (contas_bancarias.id) |
| `lote_id` | INTEGER | não | FK → `lotes_baixa.id` |  | Lote → lotes_baixa.id |
| `movimento_id` | INTEGER | não |  |  | Movimento (movimentos.id). documento que originou a compensação |
| `acordo_id` | INTEGER | não | FK → `acordos.id` |  | Acordo → acordos.id |
| `adiantamento_id` | INTEGER | não | FK → `titulos.id` |  | Adiantamento → titulos.id |
| `data` | DATE | sim |  |  | Data do pagamento ou recebimento |
| `data_contabilizacao` | DATE | não |  |  | Data contabilizacao |
| `valor` | NUMERIC(15, 2) | sim |  |  | Principal abatido do saldo |
| `juros` | NUMERIC(15, 2) | sim |  | 0 | Juros |
| `multa` | NUMERIC(15, 2) | sim |  | 0 | Multa |
| `desconto` | NUMERIC(15, 2) | sim |  | 0 | Desconto |
| `valor_movimento` | NUMERIC(15, 2) | sim |  |  | Valor movimentado (valor + juros + multa - desconto) |
| `historico` | VARCHAR(200) | não |  |  | Histórico |
| `estornada` | BOOLEAN | sim |  | False | Baixa estornada |
| `data_estorno` | DATE | não |  |  | Data estorno |
| `motivo_estorno` | VARCHAR(200) | não |  |  | Motivo estorno |
| `usuario_id` | INTEGER | não |  |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ban_chamadas_api

Trilha de cada chamada de API ao banco (sem segredos):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `credencial_id` | INTEGER | sim | FK → `ban_credenciais.id` · índice |  | Credencial → ban_credenciais.id |
| `operacao` | VARCHAR(30) | sim |  |  | Operação |
| `referencia` | VARCHAR(60) | não | · índice |  | Referência. ordem, txid |
| `sucesso` | BOOLEAN | sim |  |  | Sucesso |
| `resposta` | TEXT | não |  |  | Resposta |
| `em` | DATETIME | sim |  |  | Em |

### ban_convenios

Contrato com o banco para um produto de pagamento (ERP-0116).

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id). CNPJ pagador |
| `conta_bancaria_id` | INTEGER | sim | FK → `contas_bancarias.id` |  | Conta bancária ou caixa (contas_bancarias.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código. código interno do convênio |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `codigo_banco` | VARCHAR(3) | sim |  |  | Código banco |
| `banco_ispb` | VARCHAR(8) | não |  |  | Banco ispb |
| `nome_banco` | VARCHAR(30) | sim |  |  | Nome banco |
| `agencia` | VARCHAR(5) | sim |  |  | Agência |
| `agencia_dv` | VARCHAR(1) | sim |  |  | Agência dv |
| `conta` | VARCHAR(12) | sim |  |  | Conta |
| `conta_dv` | VARCHAR(1) | sim |  |  | Conta dv |
| `convenio_banco` | VARCHAR(20) | sim |  |  | Convenio banco. código do convênio no banco |
| `modalidade` | VARCHAR(22) | sim |  | PAGAMENTO_FORNECEDOR | Modalidade |
| `layout` | VARCHAR(8) | sim |  | CNAB240 | Layout |
| `versao_layout` | VARCHAR(3) | sim |  | 103 | Versão layout |
| `versao_lote` | VARCHAR(3) | sim |  | 046 | Versão lote |
| `tipo_servico` | VARCHAR(2) | sim |  | 20 | Tipo serviço. 20 fornecedor, 30 salário, 22 tributo |
| `ambiente` | VARCHAR(12) | sim |  | HOMOLOGACAO | Ambiente |
| `canal` | VARCHAR(8) | sim |  | ARQUIVO | Canal |
| `endpoint` | VARCHAR(300) | não |  |  | Endpoint |
| `sequencial_remessa` | INTEGER | sim |  | 0 | Sequencial remessa |
| `limite_lote` | NUMERIC(15, 2) | não |  |  | Limite lote. teto de valor por lote |
| `exige_aprovacao` | BOOLEAN | sim |  | True | Exige aprovação |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ban_credenciais

Canal de um convênio de pagamento, de cobrança ou de uma conta (agregador).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `convenio_id` | INTEGER | não | FK UK → `ban_convenios.id` |  | Convenio → ban_convenios.id |
| `convenio_cobranca_id` | INTEGER | não | FK UK → `cob_convenios.id` |  | Convenio cobranca → cob_convenios.id |
| `conta_bancaria_id` | INTEGER | não | FK UK → `contas_bancarias.id` |  | Conta bancária ou caixa (contas_bancarias.id) |
| `canal` | VARCHAR(10) | sim |  |  | Canal. PASTA / SFTP / API / AGREGADOR |
| `ambiente` | VARCHAR(12) | sim |  | HOMOLOGACAO | Ambiente. HOMOLOGACAO / PRODUCAO |
| `host` | VARCHAR(200) | não |  |  | Host |
| `porta` | INTEGER | não |  |  | Porta |
| `usuario` | VARCHAR(120) | não |  |  | Usuário |
| `impressao_servidor` | VARCHAR(120) | não |  |  | Impressao servidor |
| `diretorio_remessa` | VARCHAR(300) | não |  |  | Diretorio remessa |
| `diretorio_retorno` | VARCHAR(300) | não |  |  | Diretorio retorno |
| `base_url` | VARCHAR(300) | não |  |  | Base url |
| `token_url` | VARCHAR(300) | não |  |  | Token url |
| `client_id` | VARCHAR(200) | não |  |  | Client |
| `escopos` | VARCHAR(300) | não |  |  | Escopos |
| `conta_externa` | VARCHAR(120) | não |  |  | Conta externa. id da conta no agregador |
| `mapeamentos` | TEXT | sim |  | {} | Mapeamentos. JSON: operação → método, caminho, corpo, campos |
| `segredos` | BLOB | não |  |  | Segredos. Fernet: senha, chave privada, client_secret, PEMs |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `testado_em` | DATETIME | não |  |  | Testado em |
| `teste_ok` | BOOLEAN | não |  |  | Teste ok |
| `ultima_mensagem` | VARCHAR(500) | não |  |  | Última mensagem |
| `sincronizado_ate` | DATE | não |  |  | Sincronizado ate. agregador: última data de transações lida |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ban_eventos_ordem

Histórico de estados da ordem, com a origem (nós ou o banco) e a mensagem (ERP-0129).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ordem_id` | INTEGER | sim | FK → `ban_ordens.id` (ao excluir: CASCADE) · índice |  | Ordem → ban_ordens.id |
| `data` | DATETIME | sim |  |  | Data |
| `origem` | VARCHAR(6) | sim |  | ERP | Origem. ERP / BANCO |
| `estado` | VARCHAR(24) | sim |  |  | Situação no fluxo |
| `mensagem` | VARCHAR(255) | não |  |  | Mensagem |
| `protocolo` | VARCHAR(40) | não |  |  | Protocolo |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |

### ban_extrato_linhas

Uma transação do banco.

Únicas em conjunto: (conta_bancaria_id, fitid)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `extrato_id` | INTEGER | sim | FK → `ban_extratos.id` · índice |  | Extrato → ban_extratos.id |
| `conta_bancaria_id` | INTEGER | sim | FK → `contas_bancarias.id` · índice |  | Conta bancária ou caixa (contas_bancarias.id) |
| `fitid` | VARCHAR(80) | sim |  |  | Fitid |
| `data` | DATE | sim |  |  | Data |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor. com sinal: + crédito, - débito |
| `tipo` | VARCHAR(20) | sim |  |  | Tipo |
| `documento` | VARCHAR(40) | não |  |  | Documento |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `estado` | VARCHAR(10) | sim | · índice | PENDENTE | Situação no fluxo |
| `movimentos` | VARCHAR(255) | não |  |  | Movimentos. ids dos movimentos conciliados |
| `conciliado_por` | INTEGER | não | FK → `usuarios.id` |  | Conciliado por → usuarios.id |
| `conciliado_em` | DATETIME | não |  |  | Conciliado em |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ban_extratos

Arquivo de extrato (OFX) recebido do banco para uma conta do ERP.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `conta_bancaria_id` | INTEGER | sim | FK → `contas_bancarias.id` · índice |  | Conta bancária ou caixa (contas_bancarias.id) |
| `nome_arquivo` | VARCHAR(120) | sim |  |  | Nome arquivo |
| `hash_arquivo` | VARCHAR(64) | sim | UK |  | Hash arquivo |
| `formato` | VARCHAR(8) | sim |  | OFX | Formato |
| `inicio` | DATE | não |  |  | Início |
| `fim` | DATE | não |  |  | Fim |
| `saldo_banco` | NUMERIC(15, 2) | não |  |  | Saldo banco |
| `data_saldo` | DATE | não |  |  | Data saldo |
| `transacoes` | INTEGER | sim |  | 0 | Transacoes |
| `duplicadas` | INTEGER | sim |  | 0 | Duplicadas |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ban_favorecidos

Quem recebe: dados bancários ou chave Pix, com titularidade conferida (ERP-0117).

Únicas em conjunto: (coligada_id, cpf_cnpj, codigo_banco, agencia, conta)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `parceiro_id` | INTEGER | não | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `funcionario_id` | INTEGER | não | FK → `funcionarios.id` |  | Funcionário → funcionarios.id |
| `tipo` | VARCHAR(12) | sim |  | FORNECEDOR | Tipo. FORNECEDOR / FUNCIONARIO / OUTRO |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `cpf_cnpj` | VARCHAR(14) | sim | · índice |  | Cpf cnpj |
| `codigo_banco` | VARCHAR(3) | não |  |  | Código banco |
| `agencia` | VARCHAR(5) | não |  |  | Agência |
| `agencia_dv` | VARCHAR(1) | não |  |  | Agência dv |
| `conta` | VARCHAR(12) | não |  |  | Conta |
| `conta_dv` | VARCHAR(1) | não |  |  | Conta dv |
| `tipo_conta` | VARCHAR(10) | sim |  | CORRENTE | Tipo conta. CORRENTE/POUPANCA/PAGAMENTO |
| `tipo_chave_pix` | VARCHAR(10) | não |  |  | Tipo chave pix. CPF/CNPJ/EMAIL/TELEFONE/ALEATORIA |
| `chave_pix` | VARCHAR(80) | não |  |  | Chave pix |
| `titularidade_conferida` | BOOLEAN | sim |  | False | Titularidade conferida |
| `status_aprovacao` | VARCHAR(10) | sim |  | PENDENTE | Status aprovação. PENDENTE/APROVADO/BLOQUEADO |
| `aprovado_por` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ban_lotes

Conjunto de ordens montado pela fábrica de pagamentos (ERP-0118).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `convenio_id` | INTEGER | sim | FK → `ban_convenios.id` · índice |  | Convenio → ban_convenios.id |
| `numero` | INTEGER | sim | · índice |  | Número |
| `data_alvo` | DATE | sim |  |  | Data alvo |
| `estado` | VARCHAR(22) | sim | · índice | PREPARADO | Situação no fluxo |
| `quantidade` | INTEGER | sim |  | 0 | Quantidade |
| `valor_total` | NUMERIC(15, 2) | sim |  | 0 | Valor total |
| `criado_por` | INTEGER | não | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `aprovado_por` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `motivo_cancelamento` | VARCHAR(255) | não |  |  | Motivo cancelamento |
| `hash_aprovado` | VARCHAR(64) | não |  |  | Hash aprovado. v5 09-03: conteúdo aprovado |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ban_of_agregadores

Ban of agregadores

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK UK → `coligadas.id` |  | Empresa (coligadas.id) |
| `provedor` | VARCHAR(10) | sim |  | PLUGGY | Provedor |
| `ambiente` | VARCHAR(12) | sim |  | SANDBOX | Ambiente. SANDBOX / PRODUCAO |
| `base_url` | VARCHAR(300) | sim |  | https://api.pluggy.ai | Base url |
| `connect_script_url` | VARCHAR(300) | não |  |  | Connect script url. widget oficial (carregado só na tela) |
| `connect_url` | VARCHAR(300) | não |  |  | Connect url. alternativa: Connect hospedado (redirect) |
| `client_id` | VARCHAR(200) | sim |  |  | Client |
| `segredos` | BLOB | não |  |  | Segredos. client_secret e segredo do webhook |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ban_of_conexoes

Um item do agregador:

Únicas em conjunto: (agregador_id, item_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `agregador_id` | INTEGER | sim | FK → `ban_of_agregadores.id` |  | Agregador → ban_of_agregadores.id |
| `item_id` | VARCHAR(60) | sim | · índice |  | Item |
| `conector_id` | VARCHAR(30) | não |  |  | Conector |
| `banco` | VARCHAR(120) | sim |  |  | Banco |
| `status` | VARCHAR(24) | sim | · índice | CONECTADA | Situação. CONECTADA / ATUALIZANDO / LOGIN_ERRO / AGUARDANDO_USUARIO / CONSENTIMENTO_EXPIRADO / REVOGADA / DESCONECTADA / ERRO |
| `status_externo` | VARCHAR(40) | não |  |  | Status externo |
| `consentimento_ate` | DATETIME | não |  |  | Consentimento ate |
| `ultima_sincronizacao` | DATETIME | não |  |  | Última sincronizacao |
| `mensagem` | VARCHAR(500) | não |  |  | Mensagem |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `conectado_por` | INTEGER | não | FK → `usuarios.id` |  | Conectado por → usuarios.id |
| `logo_url` | VARCHAR(300) | não |  |  | Logo url. imagem do banco (conector do agregador) |
| `cor` | VARCHAR(9) | não |  |  | Cor. cor principal do banco, para o cartão da conexão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ban_of_contas

Conta do item no agregador, vinculada (ou não) a uma conta bancária do ERP.

Únicas em conjunto: (conexao_id, conta_externa)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `conexao_id` | INTEGER | sim | FK → `ban_of_conexoes.id` · índice |  | Conexao → ban_of_conexoes.id |
| `conta_externa` | VARCHAR(60) | sim |  |  | Conta externa |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `numero` | VARCHAR(40) | não |  |  | Número |
| `tipo` | VARCHAR(30) | não |  |  | Tipo |
| `saldo` | NUMERIC(15, 2) | não |  |  | Saldo |
| `conta_bancaria_id` | INTEGER | não | FK UK → `contas_bancarias.id` |  | Conta bancária ou caixa (contas_bancarias.id) |
| `sincronizado_ate` | DATE | não |  |  | Sincronizado ate |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ban_of_pagamentos

Pix iniciado pelo Open Finance para pagar um título:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `conta_id` | INTEGER | sim | FK → `ban_of_contas.id` |  | Conta → ban_of_contas.id |
| `titulo_id` | INTEGER | sim | FK → `titulos.id` · índice |  | Título (titulos.id) |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `chave_pix` | VARCHAR(80) | sim |  |  | Chave pix |
| `id_externo` | VARCHAR(60) | não | UK |  | Id externo |
| `url_autorizacao` | VARCHAR(500) | não |  |  | Url autorizacao |
| `status` | VARCHAR(12) | sim | · índice | PENDENTE | Situação. PENDENTE/CONFIRMADO/RECUSADO |
| `status_externo` | VARCHAR(40) | não |  |  | Status externo |
| `confirmado_em` | DATETIME | não |  |  | Confirmado em |
| `baixa_id` | INTEGER | não | FK → `baixas.id` |  | Baixa → baixas.id |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ban_ordens

Uma instrução de pagamento ao banco (ERP-0124).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `convenio_id` | INTEGER | sim | FK → `ban_convenios.id` · índice |  | Convenio → ban_convenios.id |
| `lote_id` | INTEGER | não | FK → `ban_lotes.id` · índice |  | Lote → ban_lotes.id |
| `titulo_id` | INTEGER | não | FK → `titulos.id` · índice |  | Título (titulos.id) |
| `favorecido_id` | INTEGER | sim | FK → `ban_favorecidos.id` |  | Favorecido → ban_favorecidos.id |
| `meio` | VARCHAR(14) | sim |  | TED | Meio |
| `data_agendada` | DATE | sim | · índice |  | Data agendada |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `valor_efetivado` | NUMERIC(15, 2) | não |  |  | Valor efetivado |
| `estado` | VARCHAR(24) | sim | · índice | PREPARADA | Situação no fluxo |
| `sequencial_cnab` | INTEGER | não |  |  | Sequencial cnab |
| `seu_numero` | VARCHAR(20) | sim | · índice |  | Seu número. nosso identificador no arquivo |
| `protocolo_banco` | VARCHAR(40) | não |  |  | Protocolo banco |
| `e2e_id` | VARCHAR(40) | não |  |  | E2e. EndToEnd do Pix |
| `codigo_barras` | VARCHAR(48) | não |  |  | Código barras |
| `linha_digitavel` | VARCHAR(54) | não |  |  | Linha digitavel |
| `ocorrencia_codigo` | VARCHAR(10) | não |  |  | Ocorrencia código |
| `ocorrencia_mensagem` | VARCHAR(255) | não |  |  | Ocorrencia mensagem |
| `data_liquidacao` | DATE | não |  |  | Data liquidacao |
| `baixa_id` | INTEGER | não | FK → `baixas.id` |  | Baixa → baixas.id. invariante: uma baixa por ordem |
| `movimento_id` | INTEGER | não | FK → `movimentos_bancarios.id` |  | Movimento (movimentos.id) |
| `motivo_cancelamento` | VARCHAR(255) | não |  |  | Motivo cancelamento |
| `historico` | VARCHAR(200) | não |  |  | Histórico |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ban_remessas

Arquivo enviado ao banco, com hash e protocolo da transmissão (ERP-0119/0120/0121).

Únicas em conjunto: (convenio_id, sequencial)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `convenio_id` | INTEGER | sim | FK → `ban_convenios.id` · índice |  | Convenio → ban_convenios.id |
| `lote_id` | INTEGER | sim | FK → `ban_lotes.id` · índice |  | Lote → ban_lotes.id |
| `sequencial` | INTEGER | sim |  |  | Sequencial |
| `nome_arquivo` | VARCHAR(60) | sim |  |  | Nome arquivo |
| `layout` | VARCHAR(8) | sim |  | CNAB240 | Layout |
| `conteudo` | TEXT | sim |  |  | Conteudo |
| `hash_arquivo` | VARCHAR(64) | sim |  |  | Hash arquivo |
| `quantidade_registros` | INTEGER | sim |  | 0 | Quantidade registros |
| `quantidade_lotes` | INTEGER | sim |  | 1 | Quantidade lotes |
| `valor_total` | NUMERIC(15, 2) | sim |  | 0 | Valor total |
| `estado` | VARCHAR(14) | sim |  | GERADA | Situação no fluxo. GERADA/ENVIADA/REJEITADA/PROCESSADA |
| `canal` | VARCHAR(8) | sim |  | ARQUIVO | Canal |
| `gerada_por` | INTEGER | não | FK → `usuarios.id` |  | Gerada por → usuarios.id |
| `transmitida_em` | DATETIME | não |  |  | Transmitida em |
| `protocolo` | VARCHAR(40) | não |  |  | Protocolo |
| `tentativas` | INTEGER | sim |  | 0 | Tentativas |
| `idempotency_key` | VARCHAR(80) | não |  |  | Idempotency key |
| `ultima_resposta` | TEXT | não |  |  | Última resposta |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ban_retornos

Arquivo de retorno processado, com os totais do que o banco confirmou (ERP-0123).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `convenio_id` | INTEGER | sim | FK → `ban_convenios.id` · índice |  | Convenio → ban_convenios.id |
| `remessa_id` | INTEGER | não | FK → `ban_remessas.id` |  | Remessa → ban_remessas.id |
| `nome_arquivo` | VARCHAR(60) | sim |  |  | Nome arquivo |
| `hash_arquivo` | VARCHAR(64) | sim | · índice |  | Hash arquivo |
| `conteudo` | TEXT | sim |  |  | Conteudo |
| `processado_em` | DATETIME | sim |  |  | Processado em |
| `quantidade_itens` | INTEGER | sim |  | 0 | Quantidade itens |
| `aceitas` | INTEGER | sim |  | 0 | Aceitas |
| `liquidadas` | INTEGER | sim |  | 0 | Liquidadas |
| `rejeitadas` | INTEGER | sim |  | 0 | Rejeitadas |
| `nao_identificadas` | INTEGER | sim |  | 0 | Nao identificadas |
| `valor_liquidado` | NUMERIC(15, 2) | sim |  | 0 | Valor liquidado |
| `valor_rejeitado` | NUMERIC(15, 2) | sim |  | 0 | Valor rejeitado |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ban_trocas_arquivo

Cada arquivo enviado ou recebido por um canal, com hash e resultado do processamento.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `credencial_id` | INTEGER | sim | FK → `ban_credenciais.id` · índice |  | Credencial → ban_credenciais.id |
| `sentido` | VARCHAR(8) | sim |  |  | Sentido. ENVIO / RETORNO |
| `nome_arquivo` | VARCHAR(160) | sim |  |  | Nome arquivo |
| `hash_sha256` | VARCHAR(64) | sim | · índice |  | Hash sha256 |
| `protocolo` | VARCHAR(80) | não |  |  | Protocolo |
| `sucesso` | BOOLEAN | sim |  | True | Sucesso |
| `mensagem` | VARCHAR(500) | não |  |  | Mensagem |
| `em` | DATETIME | sim |  |  | Em |

### cob_adquirentes

Credenciadora de cartões:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id). contra quem ficam os recebíveis |
| `conta_bancaria_id` | INTEGER | sim | FK → `contas_bancarias.id` |  | Conta bancária ou caixa (contas_bancarias.id) |
| `nome` | VARCHAR(60) | sim |  |  | Nome |
| `taxa_debito` | NUMERIC(7, 4) | sim |  | 0 | Taxa débito |
| `taxa_credito` | NUMERIC(7, 4) | sim |  | 0 | Taxa crédito |
| `taxa_parcelado` | NUMERIC(7, 4) | sim |  | 0 | Taxa parcelado |
| `prazo_debito` | INTEGER | sim |  | 1 | Prazo débito |
| `prazo_credito` | INTEGER | sim |  | 30 | Prazo crédito |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cob_boletos

Cob boletos

Únicas em conjunto: (convenio_id, nosso_numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `convenio_id` | INTEGER | sim | FK → `cob_convenios.id` · índice |  | Convenio → cob_convenios.id |
| `titulo_id` | INTEGER | sim | FK → `titulos.id` · índice |  | Título (titulos.id) |
| `nosso_numero` | VARCHAR(20) | sim |  |  | Nosso número |
| `codigo_barras` | VARCHAR(44) | sim |  |  | Código barras |
| `linha_digitavel` | VARCHAR(60) | sim |  |  | Linha digitavel |
| `pix_copia_cola` | TEXT | não |  |  | Pix copia cola. boleto híbrido |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `vencimento` | DATE | sim |  |  | Vencimento |
| `estado` | VARCHAR(12) | sim | · índice | EMITIDO | Situação no fluxo |
| `remessa_id` | INTEGER | não | FK → `cob_remessas.id` |  | Remessa → cob_remessas.id |
| `remessa_baixa_id` | INTEGER | não | FK → `cob_remessas.id` |  | Remessa baixa → cob_remessas.id |
| `data_registro` | DATE | não |  |  | Data registro |
| `data_liquidacao` | DATE | não |  |  | Data liquidacao |
| `valor_pago` | NUMERIC(15, 2) | não |  |  | Valor pago |
| `juros_pagos` | NUMERIC(15, 2) | não |  |  | Juros pagos |
| `tarifa` | NUMERIC(15, 2) | não |  |  | Tarifa |
| `baixa_id` | INTEGER | não | FK → `baixas.id` |  | Baixa → baixas.id |
| `ocorrencia` | VARCHAR(120) | não |  |  | Ocorrencia |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cob_convenios

Carteira de cobrança contratada no banco:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `conta_bancaria_id` | INTEGER | sim | FK → `contas_bancarias.id` |  | Conta bancária ou caixa (contas_bancarias.id) |
| `codigo` | VARCHAR(20) | sim | UK |  | Código |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `codigo_banco` | VARCHAR(3) | sim |  |  | Código banco |
| `nome_banco` | VARCHAR(30) | sim |  |  | Nome banco |
| `agencia` | VARCHAR(5) | sim |  |  | Agência |
| `conta` | VARCHAR(12) | sim |  |  | Conta |
| `conta_dv` | VARCHAR(1) | sim |  |  | Conta dv |
| `carteira` | VARCHAR(3) | sim |  |  | Carteira |
| `convenio_banco` | VARCHAR(20) | sim |  |  | Convenio banco. código do beneficiário |
| `layout` | VARCHAR(8) | sim |  | CNAB400 | Layout |
| `ambiente` | VARCHAR(12) | sim |  | HOMOLOGACAO | Ambiente |
| `nosso_numero_atual` | INTEGER | sim |  | 0 | Nosso número atual |
| `sequencial_remessa` | INTEGER | sim |  | 0 | Sequencial remessa |
| `juros_mes` | NUMERIC(7, 4) | sim |  | 0 | Juros mes |
| `multa_percentual` | NUMERIC(7, 4) | sim |  | 0 | Multa percentual |
| `dias_protesto` | INTEGER | sim |  | 0 | Dias protesto |
| `chave_pix` | VARCHAR(77) | não |  |  | Chave pix |
| `nome_recebedor` | VARCHAR(25) | não |  |  | Nome recebedor |
| `cidade_recebedor` | VARCHAR(15) | não |  |  | Cidade recebedor |
| `instrucoes` | VARCHAR(255) | não |  |  | Instrucoes |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cob_pix

Cobrança Pix de um título (BR Code com txid).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `convenio_id` | INTEGER | sim | FK → `cob_convenios.id` · índice |  | Convenio → cob_convenios.id |
| `titulo_id` | INTEGER | sim | FK → `titulos.id` · índice |  | Título (titulos.id) |
| `txid` | VARCHAR(35) | sim | UK |  | Txid |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `copia_cola` | TEXT | sim |  |  | Copia cola |
| `expira_em` | DATETIME | sim |  |  | Expira em |
| `estado` | VARCHAR(10) | sim | · índice | ATIVA | Situação no fluxo |
| `e2e_id` | VARCHAR(40) | não | UK |  | E2e |
| `valor_recebido` | NUMERIC(15, 2) | não |  |  | Valor recebido |
| `pago_em` | DATETIME | não |  |  | Pago em |
| `baixa_id` | INTEGER | não | FK → `baixas.id` |  | Baixa → baixas.id |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cob_remessas

Cob remessas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `convenio_id` | INTEGER | sim | FK → `cob_convenios.id` · índice |  | Convenio → cob_convenios.id |
| `sequencial` | INTEGER | sim |  |  | Sequencial |
| `nome_arquivo` | VARCHAR(60) | sim |  |  | Nome arquivo |
| `conteudo` | TEXT | sim |  |  | Conteudo |
| `quantidade` | INTEGER | sim |  |  | Quantidade |
| `valor_total` | NUMERIC(15, 2) | sim |  |  | Valor total |
| `estado` | VARCHAR(12) | sim |  | GERADA | Situação no fluxo. GERADA / TRANSMITIDA |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cob_retornos

Cob retornos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `convenio_id` | INTEGER | sim | FK → `cob_convenios.id` · índice |  | Convenio → cob_convenios.id |
| `nome_arquivo` | VARCHAR(120) | sim |  |  | Nome arquivo |
| `hash_conteudo` | VARCHAR(64) | sim | UK |  | Hash conteudo |
| `conteudo` | TEXT | sim |  |  | Conteudo |
| `registros` | INTEGER | sim |  | 0 | Registros |
| `liquidados` | INTEGER | sim |  | 0 | Liquidados |
| `valor_liquidado` | NUMERIC(15, 2) | sim |  | 0 | Valor liquidado |
| `rejeitados` | INTEGER | sim |  | 0 | Rejeitados |
| `nao_localizados` | INTEGER | sim |  | 0 | Nao localizados |
| `detalhes` | TEXT | sim |  | [] | Detalhes |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cob_vendas_cartao

Venda no cartão: o título do cliente é substituído por recebíveis contra a adquirente (um por parcela).

Únicas em conjunto: (adquirente_id, nsu)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `adquirente_id` | INTEGER | sim | FK → `cob_adquirentes.id` · índice |  | Adquirente → cob_adquirentes.id |
| `titulo_id` | INTEGER | sim | FK → `titulos.id` · índice |  | Título (titulos.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `baixa_id` | INTEGER | não | FK → `baixas.id` |  | Baixa → baixas.id |
| `data_venda` | DATE | sim |  |  | Data venda |
| `bandeira` | VARCHAR(20) | sim |  |  | Bandeira |
| `modalidade` | VARCHAR(10) | sim |  |  | Modalidade. DEBITO / CREDITO |
| `parcelas` | INTEGER | sim |  | 1 | Parcelas |
| `nsu` | VARCHAR(20) | sim |  |  | Nsu |
| `autorizacao` | VARCHAR(20) | sim |  |  | Autorizacao |
| `valor_bruto` | NUMERIC(15, 2) | sim |  |  | Valor bruto |
| `taxa_percentual` | NUMERIC(7, 4) | sim |  |  | Taxa percentual |
| `valor_taxa` | NUMERIC(15, 2) | sim |  |  | Valor taxa |
| `valor_liquido` | NUMERIC(15, 2) | sim |  |  | Valor líquido |
| `estado` | VARCHAR(10) | sim |  | ATIVA | Situação no fluxo. ATIVA / LIQUIDADA / CANCELADA |
| `motivo_cancelamento` | VARCHAR(255) | não |  |  | Motivo cancelamento |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### contas_bancarias

Contas bancárias e caixas.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | não | FK → `filiais.id` |  | Filial (filiais.id) |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `tipo` | VARCHAR(15) | sim |  | CONTA_CORRENTE | Tipo. CAIXA / CONTA_CORRENTE / APLICACAO |
| `codigo_banco` | VARCHAR(3) | não |  |  | Código banco |
| `agencia` | VARCHAR(10) | não |  |  | Agência |
| `conta` | VARCHAR(20) | não |  |  | Conta |
| `saldo_inicial` | NUMERIC(15, 2) | sim |  | 0 | Saldo inicial |
| `data_saldo_inicial` | DATE | não |  |  | Data saldo inicial |
| `data_fechamento` | DATE | não |  |  | Data fechamento. trava: nada pode ser lançado/estornado até esta data |
| `conta_contabil_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta contábil → plano_contas.id |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fg_cobranca

Registro de cobrança de um título a receber:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `titulo_id` | INTEGER | sim | FK → `titulos.id` · índice |  | Título (titulos.id) |
| `data` | DATE | sim |  |  | Data |
| `tipo` | VARCHAR(12) | sim |  |  | Tipo |
| `descricao` | VARCHAR(255) | sim |  |  | Descrição |
| `contato` | VARCHAR(120) | não |  |  | Contato |
| `valor_prometido` | NUMERIC(15, 2) | não |  |  | Valor prometido |
| `data_promessa` | DATE | não |  |  | Data promessa |
| `proxima_acao` | DATE | não | · índice |  | Proxima acao |
| `acordo_id` | INTEGER | não | FK → `acordos.id` |  | Acordo → acordos.id |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fg_comprovantes_recebidos

Fg comprovantes recebidos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Usuário (vw_usuarios.id) |
| `nome_arquivo` | VARCHAR(200) | sim |  |  | Nome arquivo |
| `tipo_arquivo` | VARCHAR(60) | sim |  |  | Tipo arquivo |
| `sha256` | VARCHAR(64) | sim | · índice |  | Sha256 |
| `conteudo` | BLOB | sim |  |  | Conteudo |
| `cnpj` | VARCHAR(14) | não |  |  | CNPJ (só números) |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `data` | DATE | sim |  |  | Data |
| `descricao` | VARCHAR(200) | não |  |  | Descrição |
| `estado` | VARCHAR(10) | sim | · índice | RECEBIDO | Situação no fluxo. RECEBIDO / VINCULADO / DESCARTADO |
| `prestacao_id` | INTEGER | não | FK → `fg_prestacoes.id` |  | Prestacao → fg_prestacoes.id |
| `vinculado_em` | DATETIME | não |  |  | Vinculado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fg_emprestimos

Empréstimo ou financiamento tomado; cada parcela vira um título a pagar.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `credor_id` | INTEGER | sim | FK → `parceiros.id` |  | Credor → parceiros.id |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `conta_bancaria_id` | INTEGER | não | FK → `contas_bancarias.id` |  | Conta bancária ou caixa (contas_bancarias.id) |
| `contrato` | VARCHAR(30) | sim |  |  | Contrato |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `sistema` | VARCHAR(5) | sim |  | PRICE | Sistema. PRICE / SAC |
| `indice_correcao` | VARCHAR(20) | não |  |  | Índice correcao. pré-fixado quando vazio |
| `garantias` | VARCHAR(255) | não |  |  | Garantias |
| `valor_principal` | NUMERIC(15, 2) | sim |  |  | Valor principal |
| `taxa_mensal` | NUMERIC(9, 6) | sim |  |  | Taxa mensal. percentual ao mês: 1,5 = 1,5% |
| `parcelas` | INTEGER | sim |  |  | Parcelas |
| `data_contratacao` | DATE | sim |  |  | Data contratacao |
| `primeiro_vencimento` | DATE | sim |  |  | Primeiro vencimento |
| `estado` | VARCHAR(10) | sim | · índice | ATIVO | Situação no fluxo |
| `movimento_entrada_id` | INTEGER | não | FK → `movimentos_bancarios.id` |  | Movimento entrada → movimentos_bancarios.id |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `motivo_cancelamento` | VARCHAR(255) | não |  |  | Motivo cancelamento |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fg_encontros

Compensação entre um título a receber e um a pagar do mesmo parceiro (ERP-0103).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `receber_id` | INTEGER | sim | FK → `titulos.id` |  | Receber → titulos.id |
| `pagar_id` | INTEGER | sim | FK → `titulos.id` |  | Pagar → titulos.id |
| `baixa_receber_id` | INTEGER | não | FK → `baixas.id` |  | Baixa receber → baixas.id |
| `baixa_pagar_id` | INTEGER | não | FK → `baixas.id` |  | Baixa pagar → baixas.id |
| `data` | DATE | sim |  |  | Data |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `estado` | VARCHAR(10) | sim |  | ATIVO | Situação no fluxo |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `motivo_estorno` | VARCHAR(255) | não |  |  | Motivo estorno |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fg_fluxo_dias

Fg fluxo dias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `data` | DATE | sim | UK · índice |  | Data |
| `estado` | VARCHAR(10) | sim |  | ABERTO | Situação no fluxo |
| `aberto_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Aberto por → usuarios.id |
| `aberto_em` | DATETIME | sim |  |  | Aberto em |
| `fechado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Fechado por → usuarios.id |
| `fechado_em` | DATETIME | não |  |  | Fechado em |
| `observacao` | TEXT | não |  |  | Observação |
| `resumo` | TEXT | não |  |  | Resumo. JSON gravado no fechamento (histórico do dia) |

### fg_fluxo_itens

Fg fluxo itens

Únicas em conjunto: (dia_id, titulo_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `dia_id` | INTEGER | sim | FK → `fg_fluxo_dias.id` (ao excluir: CASCADE) · índice |  | Dia → fg_fluxo_dias.id |
| `tipo` | VARCHAR(14) | sim |  |  | Tipo |
| `situacao` | VARCHAR(12) | sim |  | PENDENTE | Situação |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `titulo_id` | INTEGER | não | FK → `titulos.id` |  | Título (titulos.id) |
| `parceiro_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `conta_bancaria_id` | INTEGER | não | FK → `contas_bancarias.id` |  | Conta bancária ou caixa (contas_bancarias.id) |
| `conta_destino_id` | INTEGER | não | FK → `contas_bancarias.id` |  | Conta destino → contas_bancarias.id |
| `modalidade` | VARCHAR(12) | não |  |  | Modalidade. transferência entre empresas: CAIXA / EMPRESTIMO |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `documento` | VARCHAR(40) | não |  |  | Documento |
| `vencimento` | DATE | não |  |  | Vencimento |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `observacao` | VARCHAR(500) | não |  |  | Observação |
| `adiado_para` | DATE | não |  |  | Adiado para |
| `resultado` | TEXT | não |  |  | Resultado. JSON com os ids gerados (baixa, título, movimentos) |
| `incluido_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Incluido por → usuarios.id |
| `incluido_em` | DATETIME | sim |  |  | Incluido em |
| `decidido_por_id` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |

### fg_fluxo_mensagens

Conversa do dia entre o diretor financeiro e a equipe (todos com acesso ao fluxo veem; @email avisa).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `dia_id` | INTEGER | sim | FK → `fg_fluxo_dias.id` (ao excluir: CASCADE) · índice |  | Dia → fg_fluxo_dias.id |
| `item_id` | INTEGER | não | FK → `fg_fluxo_itens.id` |  | Item → fg_fluxo_itens.id |
| `autor_id` | INTEGER | sim | FK → `usuarios.id` |  | Autor → usuarios.id |
| `texto` | TEXT | sim |  |  | Texto |
| `criada_em` | DATETIME | sim |  |  | Criada em |

### fg_prestacao_itens

Fg prestacao itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `prestacao_id` | INTEGER | sim | FK → `fg_prestacoes.id` (ao excluir: CASCADE) · índice |  | Prestacao → fg_prestacoes.id |
| `data` | DATE | sim |  |  | Data |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `categoria` | VARCHAR(30) | sim |  | OUTROS | Categoria |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `comprovante` | VARCHAR(255) | sim |  |  | Comprovante |

### fg_prestacoes

Prestação de contas de um adiantamento:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `adiantamento_id` | INTEGER | sim | FK → `titulos.id` · índice |  | Adiantamento → titulos.id |
| `responsavel_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Responsável → usuarios.id |
| `estado` | VARCHAR(10) | sim | · índice | ABERTA | Situação no fluxo |
| `valor_adiantado` | NUMERIC(15, 2) | sim |  |  | Valor adiantado |
| `valor_gasto` | NUMERIC(15, 2) | sim |  | 0 | Valor gasto |
| `valor_compensado` | NUMERIC(15, 2) | sim |  | 0 | Valor compensado |
| `saldo_devolver` | NUMERIC(15, 2) | sim |  | 0 | Saldo devolver |
| `saldo_reembolsar` | NUMERIC(15, 2) | sim |  | 0 | Saldo reembolsar |
| `titulo_despesa_id` | INTEGER | não | FK → `titulos.id` |  | Título despesa → titulos.id |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `motivo_reprovacao` | VARCHAR(255) | não |  |  | Motivo reprovacao |
| `observacao` | TEXT | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fg_programacoes

Agendamento de pagamento de um título a pagar, executado pelo Financeiro na data programada.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `titulo_id` | INTEGER | sim | FK → `titulos.id` · índice |  | Título (titulos.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `conta_bancaria_id` | INTEGER | sim | FK → `contas_bancarias.id` |  | Conta bancária ou caixa (contas_bancarias.id) |
| `data_programada` | DATE | sim | · índice |  | Data programada |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `forma_pagamento` | VARCHAR(20) | sim |  | TED | Forma pagamento |
| `prioridade` | INTEGER | sim |  | 3 | Prioridade. 1 = paga primeiro quando falta caixa |
| `estado` | VARCHAR(12) | sim | · índice | PROGRAMADA | Situação no fluxo |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `substituida_por_id` | INTEGER | não | FK → `fg_programacoes.id` |  | Substituida por → fg_programacoes.id |
| `baixa_id` | INTEGER | não | FK → `baixas.id` |  | Baixa → baixas.id |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fg_recorrentes

Modelo de lançamento que se repete todo mês (aluguel, contrato, mensalidade).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `tipo` | VARCHAR(7) | sim |  | PAGAR | Tipo |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `dia_vencimento` | INTEGER | sim |  |  | Dia vencimento |
| `periodicidade` | VARCHAR(10) | sim |  | MENSAL | Periodicidade |
| `regra_feriado` | VARCHAR(10) | sim |  | POSTERGAR | Regra feriado. POSTERGAR / ANTECIPAR / MANTER |
| `indexador` | VARCHAR(20) | não |  |  | Indexador. informativo: IPCA, IGP-M... |
| `inicio` | DATE | sim |  |  | Início |
| `fim` | DATE | não |  |  | Fim |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |
| `ultima_competencia` | VARCHAR(7) | não |  |  | Última competencia. AAAA-MM já gerada |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fg_solicitacoes_aprovacao

Operação financeira sensível aguardando aprovação:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `tipo` | VARCHAR(12) | sim | · índice |  | Tipo. ESTORNO / ACORDO / BAIXA_LOTE |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `dados` | TEXT | sim |  |  | Dados |
| `justificativa` | VARCHAR(255) | sim |  |  | Justificativa |
| `estado` | VARCHAR(10) | sim | · índice | PENDENTE | Situação no fluxo |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `decisor_id` | INTEGER | não | FK → `usuarios.id` |  | Decisor → usuarios.id |
| `motivo_decisao` | VARCHAR(255) | não |  |  | Motivo decisao |
| `resultado` | VARCHAR(255) | não |  |  | Resultado |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### fin_excecoes_credito

Fin excecoes crédito

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `validade` | DATE | sim |  |  | Validade |
| `motivo` | TEXT | sim |  |  | Motivo |
| `estado` | VARCHAR(9) | sim |  | PENDENTE | Situação no fluxo. PENDENTE / APROVADA / RECUSADA / USADA |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `decidido_por_id` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `usada_em` | DATETIME | não |  |  | Usada em |
| `criada_em` | DATETIME | sim |  |  | Criada em |

### fin_solicitacoes_limite

Fin solicitacoes limite

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `limite_atual` | NUMERIC(15, 2) | sim |  |  | Limite atual |
| `limite_novo` | NUMERIC(15, 2) | sim |  |  | Limite novo |
| `justificativa` | TEXT | sim |  |  | Justificativa |
| `estado` | VARCHAR(9) | sim |  | PENDENTE | Situação no fluxo. PENDENTE / APROVADA / RECUSADA |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `decidido_por_id` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `parecer` | TEXT | não |  |  | Parecer |
| `criada_em` | DATETIME | sim |  |  | Criada em |
| `decidida_em` | DATETIME | não |  |  | Decidida em |

### lotes_baixa

Lotes baixa

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |
| `usuario_id` | INTEGER | não |  |  | Usuário (vw_usuarios.id) |
| `quantidade` | INTEGER | sim |  |  | Quantidade |
| `valor_total` | NUMERIC(15, 2) | sim |  |  | Valor total |

### movimentos_bancarios

Item do extrato de caixa.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `conta_bancaria_id` | INTEGER | sim | FK → `contas_bancarias.id` · índice |  | Conta bancária ou caixa (contas_bancarias.id) |
| `data` | DATE | sim | · índice |  | Data |
| `tipo` | VARCHAR(7) | sim |  |  | Tipo. CREDITO / DEBITO |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `historico` | VARCHAR(200) | sim |  |  | Histórico |
| `numero_documento` | VARCHAR(30) | não |  |  | Número documento |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `origem` | VARCHAR(15) | sim |  | MANUAL | Origem. MANUAL / BAIXA / ESTORNO / TRANSFERENCIA |
| `baixa_id` | INTEGER | não | FK → `baixas.id` |  | Baixa → baixas.id |
| `lote_id` | INTEGER | não | FK → `lotes_baixa.id` |  | Lote → lotes_baixa.id |
| `estorno_de_id` | INTEGER | não | FK → `movimentos_bancarios.id` |  | Estorno de → movimentos_bancarios.id |
| `estornado` | BOOLEAN | sim |  | False | Estornado |
| `compensado` | BOOLEAN | sim |  | True | Compensado |
| `data_compensacao` | DATE | não |  |  | Data compensacao |
| `conciliado` | BOOLEAN | sim |  | False | Conciliado |
| `usuario_id` | INTEGER | não |  |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### parametros_financeiros

Parâmetros do financeiro por coligada.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `coligada_id` | INTEGER | sim | PK FK → `coligadas.id` |  | Empresa (coligadas.id) |
| `juros_mes_padrao` | NUMERIC(7, 4) | sim |  | 0 | Juros mes padrao. % ao mês, pro rata dia |
| `multa_padrao` | NUMERIC(7, 4) | sim |  | 0 | Multa padrao. % sobre o saldo |
| `dias_carencia_padrao` | INTEGER | sim |  | 0 | Dias carencia padrao |
| `calcula_encargos` | BOOLEAN | sim |  | True | Calcula encargos. sugere juros/multa/desconto na baixa |
| `fluxo_por_previsao` | BOOLEAN | sim |  | True | Fluxo por previsão. fluxo de caixa usa previsão de baixa |
| `contabiliza_baixa_por` | VARCHAR(12) | sim |  | DATA_BAIXA | Contabiliza baixa por. DATA_BAIXA / DATA_ATUAL |
| `permite_baixa_futura` | BOOLEAN | sim |  | False | Permite baixa futura |
| `exige_natureza` | BOOLEAN | sim |  | False | Exige natureza |
| `aprova_estorno` | BOOLEAN | sim |  | False | Aprova estorno. operações sensíveis que só passam por solicitação aprovada (workflow ou segregação de funções) |
| `aprova_acordo` | BOOLEAN | sim |  | False | Aprova acordo |
| `aprova_baixa_lote` | BOOLEAN | sim |  | False | Aprova baixa lote |
| `aprova_titulo_acima` | NUMERIC(15, 2) | não |  |  | Aprova título acima. título manual acima do valor fica em APROVACAO até outro usuário (ou o workflow) liberar; vazio = não exige |
| `bloquear_duplicidade` | BOOLEAN | sim |  | False | Bloquear duplicidade. falso = só alerta |

### tes_ajustes_cambiais

Tes ajustes cambiais

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `titulo_id` | INTEGER | sim | FK → `titulos.id` · índice |  | Título (titulos.id) |
| `data` | DATE | sim |  |  | Data |
| `motivo` | VARCHAR(14) | sim |  |  | Motivo. FECHAMENTO_MES / LIQUIDACAO |
| `taxa_anterior` | NUMERIC(18, 8) | sim |  |  | Taxa anterior |
| `taxa_nova` | NUMERIC(18, 8) | sim |  |  | Taxa nova |
| `saldo_moeda` | NUMERIC(15, 2) | sim |  |  | Saldo moeda |
| `variacao` | NUMERIC(15, 2) | sim |  |  | Variacao. + aumenta o saldo em reais |
| `lancamento_id` | INTEGER | não | FK → `lancamentos_contabeis.id` |  | Lancamento → lancamentos_contabeis.id |

### tes_aplicacao_movimentos

Tes aplicacao movimentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `aplicacao_id` | INTEGER | sim | FK → `tes_aplicacoes.id` (ao excluir: CASCADE) · índice |  | Aplicacao → tes_aplicacoes.id |
| `tipo` | VARCHAR(12) | sim |  |  | Tipo. APLICACAO / RENDIMENTO / RESGATE / IR / IOF |
| `data` | DATE | sim |  |  | Data |
| `competencia` | VARCHAR(7) | não |  |  | Competencia |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `movimento_bancario_id` | INTEGER | não | FK → `movimentos_bancarios.id` |  | Movimento bancario → movimentos_bancarios.id |
| `detalhe` | VARCHAR(200) | não |  |  | Detalhe |

### tes_aplicacoes

Tes aplicacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `conta_origem_id` | INTEGER | sim | FK → `contas_bancarias.id` |  | Conta origem → contas_bancarias.id. conta corrente |
| `conta_aplicacao_id` | INTEGER | sim | FK → `contas_bancarias.id` |  | Conta aplicacao → contas_bancarias.id. conta do tipo APLICACAO |
| `instituicao_id` | INTEGER | não | FK → `parceiros.id` |  | Instituicao → parceiros.id |
| `produto` | VARCHAR(12) | sim |  |  | Produto. CDB / LCI / LCA / FUNDO / TESOURO / POUPANCA / COMPROMISSADA |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `indexador` | VARCHAR(10) | sim |  | CDI | Indexador. CDI / SELIC / IPCA / PRE |
| `percentual_indexador` | NUMERIC(7, 3) | sim |  | 100 | Percentual indexador |
| `taxa_pre_anual` | NUMERIC(7, 4) | sim |  | 0 | Taxa pre anual. pré ou spread do IPCA (% a.a.) |
| `isento_ir` | BOOLEAN | sim |  | False | Isento ir |
| `data_aplicacao` | DATE | sim |  |  | Data aplicacao |
| `vencimento` | DATE | não |  |  | Vencimento |
| `liquidez_diaria` | BOOLEAN | sim |  | True | Liquidez diaria |
| `valor_aplicado` | NUMERIC(15, 2) | sim |  |  | Valor aplicado |
| `saldo_bruto` | NUMERIC(15, 2) | sim |  |  | Saldo bruto. principal remanescente + rendimento apropriado |
| `principal_remanescente` | NUMERIC(15, 2) | sim |  |  | Principal remanescente |
| `estado` | VARCHAR(10) | sim |  | ATIVA | Situação no fluxo. ATIVA / RESGATADA |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### tes_config_pos_fixado

Tes config pos fixado

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `emprestimo_id` | INTEGER | sim | FK UK → `fg_emprestimos.id` |  | Emprestimo → fg_emprestimos.id |
| `indice` | VARCHAR(10) | sim |  |  | Índice |
| `percentual_indice` | NUMERIC(7, 3) | sim |  | 100 | Percentual índice. 120 = 120% do CDI |

### tes_config_reajuste

Data-base e índice de reajuste de um pagamento recorrente (o modelo do Financeiro não muda).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `recorrente_id` | INTEGER | sim | FK UK → `fg_recorrentes.id` |  | Recorrente → fg_recorrentes.id |
| `indice` | VARCHAR(10) | sim |  |  | Índice |
| `mes_reajuste` | INTEGER | sim |  |  | Mes reajuste. mês do aniversário do contrato |
| `percentual_adicional` | NUMERIC(7, 4) | sim |  | 0 | Percentual adicional. spread sobre o índice |
| `piso_zero` | BOOLEAN | sim |  | True | Piso zero. índice negativo não reduz o valor |

### tes_contratos_cambio

Tes contratos câmbio

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `numero` | VARCHAR(30) | sim |  |  | Número |
| `tipo` | VARCHAR(12) | sim |  |  | Tipo. IMPORTACAO / EXPORTACAO / FINANCEIRO |
| `banco_id` | INTEGER | não | FK → `parceiros.id` |  | Banco → parceiros.id |
| `titulo_id` | INTEGER | não | FK → `titulos.id` · índice |  | Título (titulos.id) |
| `conta_bancaria_id` | INTEGER | sim | FK → `contas_bancarias.id` |  | Conta bancária ou caixa (contas_bancarias.id) |
| `moeda` | VARCHAR(3) | sim |  |  | Moeda |
| `valor_moeda` | NUMERIC(15, 2) | sim |  |  | Valor moeda |
| `taxa` | NUMERIC(18, 8) | sim |  |  | Taxa |
| `data_contratacao` | DATE | sim |  |  | Data contratacao |
| `data_liquidacao_prevista` | DATE | sim |  |  | Data liquidacao prevista |
| `iof` | NUMERIC(15, 2) | sim |  | 0 | Iof |
| `tarifa` | NUMERIC(15, 2) | sim |  | 0 | Tarifa |
| `estado` | VARCHAR(10) | sim |  | ABERTO | Situação no fluxo. ABERTO / LIQUIDADO / CANCELADO |
| `data_liquidacao` | DATE | não |  |  | Data liquidacao |
| `baixa_id` | INTEGER | não | FK → `baixas.id` |  | Baixa → baixas.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### tes_correcoes_emprestimo

Correção mensal do empréstimo pós-fixado:

Únicas em conjunto: (emprestimo_id, competencia)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `emprestimo_id` | INTEGER | sim | FK → `fg_emprestimos.id` · índice |  | Emprestimo → fg_emprestimos.id |
| `competencia` | VARCHAR(7) | sim |  |  | Competencia |
| `indice` | VARCHAR(10) | sim |  |  | Índice |
| `percentual_aplicado` | NUMERIC(10, 6) | sim |  |  | Percentual aplicado |
| `saldo_antes` | NUMERIC(15, 2) | sim |  |  | Saldo antes |
| `saldo_depois` | NUMERIC(15, 2) | sim |  |  | Saldo depois |
| `parcelas_recalculadas` | INTEGER | sim |  |  | Parcelas recalculadas |
| `criada_em` | DATETIME | sim |  |  | Criada em |

### tes_cronograma_emprestimo

Cronograma vivo do empréstimo pós-fixado:

Únicas em conjunto: (emprestimo_id, parcela)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `emprestimo_id` | INTEGER | sim | FK → `fg_emprestimos.id` · índice |  | Emprestimo → fg_emprestimos.id |
| `parcela` | INTEGER | sim |  |  | Parcela |
| `vencimento` | DATE | sim |  |  | Vencimento |
| `amortizacao` | NUMERIC(15, 2) | sim |  |  | Amortizacao |
| `juros` | NUMERIC(15, 2) | sim |  |  | Juros |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `titulo_id` | INTEGER | não | FK → `titulos.id` |  | Título (titulos.id) |

### tes_fechamentos

Período financeiro fechado:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `data_ate` | DATE | sim |  |  | Data ate |
| `estado` | VARCHAR(10) | sim |  | FECHADO | Situação no fluxo. FECHADO / REABERTO |
| `pendencias` | TEXT | sim |  |  | Pendencias. JSON do checklist no fechamento |
| `justificativa` | VARCHAR(500) | não |  |  | Justificativa |
| `usuario_id` | INTEGER | não |  |  | Usuário (vw_usuarios.id) |
| `fechado_em` | DATETIME | sim |  |  | Fechado em |
| `reaberto_por` | INTEGER | não |  |  | Reaberto por |
| `reaberto_em` | DATETIME | não |  |  | Reaberto em |
| `motivo_reabertura` | VARCHAR(500) | não |  |  | Motivo reabertura |

### tes_fechamentos_diarios

Tes fechamentos diarios

Únicas em conjunto: (conta_bancaria_id, data)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `conta_bancaria_id` | INTEGER | sim | FK → `contas_bancarias.id` · índice |  | Conta bancária ou caixa (contas_bancarias.id) |
| `data` | DATE | sim |  |  | Data |
| `saldo_sistema` | NUMERIC(15, 2) | sim |  |  | Saldo sistema |
| `saldo_informado` | NUMERIC(15, 2) | não |  |  | Saldo informado. contagem do caixa ou extrato |
| `diferenca` | NUMERIC(15, 2) | sim |  | 0 | Diferenca |
| `pendencias` | TEXT | sim |  |  | Pendencias |
| `justificativa` | VARCHAR(500) | não |  |  | Justificativa |
| `usuario_id` | INTEGER | não |  |  | Usuário (vw_usuarios.id) |
| `fechado_em` | DATETIME | sim |  |  | Fechado em |

### tes_garantias

Tes garantias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `sentido` | VARCHAR(9) | sim |  | PRESTADA | Sentido. PRESTADA (damos) / RECEBIDA |
| `tipo` | VARCHAR(16) | sim |  |  | Tipo |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição. FIANCA / AVAL / ALIENACAO / HIPOTECA / CAUCAO / SEGURO_GARANTIA / CDB_VINCULADO / CARTA_FIANCA / PENHOR |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `parceiro_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id). beneficiário ou garantidor |
| `emprestimo_id` | INTEGER | não | FK → `fg_emprestimos.id` |  | Emprestimo → fg_emprestimos.id |
| `aplicacao_id` | INTEGER | não | FK → `tes_aplicacoes.id` |  | Aplicacao → tes_aplicacoes.id |
| `contrato` | VARCHAR(60) | não |  |  | Contrato |
| `inicio` | DATE | sim |  |  | Início |
| `vencimento` | DATE | não |  |  | Vencimento |
| `custo_anual` | NUMERIC(7, 4) | não |  |  | Custo anual. comissão de fiança/seguro |
| `estado` | VARCHAR(10) | sim |  | ATIVA | Situação no fluxo. ATIVA / LIBERADA / EXECUTADA |
| `observacao` | TEXT | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### tes_indices

Variação mensal de um índice (CDI, SELIC, IPCA, IGP-M, INPC, TR ou um índice próprio), em % no mês.

Únicas em conjunto: (codigo, competencia)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(10) | sim | · índice |  | Código |
| `competencia` | VARCHAR(7) | sim |  |  | Competencia. AAAA-MM |
| `percentual` | NUMERIC(10, 6) | sim |  |  | Percentual. 0,85 = 0,85% no mês |
| `fonte` | VARCHAR(20) | sim |  | MANUAL | Fonte |

### tes_intercompany

Uma coligada paga a conta de outra:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_pagadora_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Coligada pagadora → coligadas.id |
| `conta_bancaria_id` | INTEGER | sim | FK → `contas_bancarias.id` |  | Conta bancária ou caixa (contas_bancarias.id) |
| `titulo_id` | INTEGER | sim | FK → `titulos.id` · índice |  | Título (titulos.id). título a pagar da devedora |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `data` | DATE | sim |  |  | Data |
| `titulo_receber_id` | INTEGER | não | FK → `titulos.id` |  | Título receber → titulos.id. na pagadora |
| `titulo_pagar_id` | INTEGER | não | FK → `titulos.id` |  | Título pagar → titulos.id. na devedora |
| `movimento_id` | INTEGER | não | FK → `movimentos_bancarios.id` |  | Movimento (movimentos.id) |
| `estado` | VARCHAR(10) | sim |  | ATIVO | Situação no fluxo. ATIVO / ESTORNADO |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### tes_operacao_titulos

Tes operação títulos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `operacao_id` | INTEGER | sim | FK → `tes_operacoes_recebiveis.id` (ao excluir: CASCADE) · índice |  | Operação → tes_operacoes_recebiveis.id |
| `titulo_id` | INTEGER | sim | FK → `titulos.id` · índice |  | Título (titulos.id) |
| `valor_face` | NUMERIC(15, 2) | sim |  |  | Valor face |
| `desagio` | NUMERIC(15, 2) | sim |  |  | Desagio |
| `dias` | INTEGER | sim |  |  | Dias |
| `estado` | VARCHAR(10) | sim |  | CEDIDO | Situação no fluxo. CEDIDO / LIQUIDADO / RECOMPRADO |

### tes_operacoes_recebiveis

Tes operações recebiveis

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `tipo` | VARCHAR(12) | sim |  |  | Tipo. CESSAO / ANTECIPACAO |
| `contraparte_id` | INTEGER | sim | FK → `parceiros.id` |  | Contraparte → parceiros.id. banco, FIDC, factoring |
| `conta_bancaria_id` | INTEGER | sim | FK → `contas_bancarias.id` |  | Conta bancária ou caixa (contas_bancarias.id) |
| `data` | DATE | sim |  |  | Data |
| `taxa_mensal` | NUMERIC(9, 6) | sim |  |  | Taxa mensal |
| `valor_face` | NUMERIC(15, 2) | sim |  |  | Valor face |
| `desagio` | NUMERIC(15, 2) | sim |  |  | Desagio |
| `tarifas` | NUMERIC(15, 2) | sim |  | 0 | Tarifas |
| `valor_liquido` | NUMERIC(15, 2) | sim |  |  | Valor líquido |
| `coobrigacao` | BOOLEAN | sim |  | False | Coobrigacao |
| `estado` | VARCHAR(10) | sim |  | ATIVA | Situação no fluxo. ATIVA / LIQUIDADA / ESTORNADA |
| `titulo_passivo_id` | INTEGER | não | FK → `titulos.id` |  | Título passivo → titulos.id. antecipação: dívida com o banco |
| `movimento_id` | INTEGER | não | FK → `movimentos_bancarios.id` |  | Movimento (movimentos.id) |
| `lancamento_id` | INTEGER | não | FK → `lancamentos_contabeis.id` |  | Lancamento → lancamentos_contabeis.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### tes_pooling

Tes pooling

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `conta_master_id` | INTEGER | sim | FK → `contas_bancarias.id` |  | Conta master → contas_bancarias.id |
| `participantes` | TEXT | sim |  |  | Participantes. JSON: [{"conta_id": n, "saldo_alvo": x}] |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### tes_pooling_execucoes

Tes pooling execucoes

Únicas em conjunto: (regra_id, data)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `regra_id` | INTEGER | sim | FK → `tes_pooling.id` · índice |  | Regra → tes_pooling.id |
| `data` | DATE | sim |  |  | Data |
| `transferencias` | TEXT | sim |  |  | Transferencias. JSON |
| `total_concentrado` | NUMERIC(15, 2) | sim |  |  | Total concentrado |
| `total_coberto` | NUMERIC(15, 2) | sim |  |  | Total coberto |
| `executada_em` | DATETIME | sim |  |  | Executada em |

### tes_reajustes_recorrente

Tes reajustes recorrente

Únicas em conjunto: (recorrente_id, competencia)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `recorrente_id` | INTEGER | sim | FK → `fg_recorrentes.id` · índice |  | Recorrente → fg_recorrentes.id |
| `competencia` | VARCHAR(7) | sim |  |  | Competencia |
| `indice` | VARCHAR(10) | sim |  |  | Índice |
| `percentual_acumulado` | NUMERIC(10, 6) | sim |  |  | Percentual acumulado |
| `valor_antes` | NUMERIC(15, 2) | sim |  |  | Valor antes |
| `valor_depois` | NUMERIC(15, 2) | sim |  |  | Valor depois |
| `criada_em` | DATETIME | sim |  |  | Criada em |

### tes_regua_atribuicoes

Tes regua atribuicoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `execucao_id` | INTEGER | sim | FK UK → `tes_regua_execucoes.id` (ao excluir: CASCADE) |  | Execucao → tes_regua_execucoes.id |
| `responsavel_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Responsável → usuarios.id |
| `prazo` | DATE | sim |  |  | Prazo |
| `atribuida_por_id` | INTEGER | não | FK → `usuarios.id` |  | Atribuida por → usuarios.id |
| `concluida_em` | DATE | não |  |  | Concluida em |
| `resultado` | VARCHAR(120) | não |  |  | Resultado |

### tes_regua_etapas

Tes regua etapas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `regua_id` | INTEGER | sim | FK → `tes_reguas.id` (ao excluir: CASCADE) · índice |  | Regua → tes_reguas.id |
| `dias` | INTEGER | sim |  |  | Dias. relativo ao vencimento: -3 = três dias antes; 5 = cinco dias depois |
| `acao` | VARCHAR(16) | sim |  |  | Acao |
| `mensagem` | TEXT | sim |  |  | Mensagem. {cliente} {documento} {valor} {vencimento} {dias} |

### tes_regua_execucoes

Tes regua execucoes

Únicas em conjunto: (etapa_id, titulo_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `etapa_id` | INTEGER | sim | FK → `tes_regua_etapas.id` (ao excluir: CASCADE) · índice |  | Etapa → tes_regua_etapas.id |
| `titulo_id` | INTEGER | sim | FK → `titulos.id` · índice |  | Título (titulos.id) |
| `data` | DATE | sim |  |  | Data |
| `resultado` | VARCHAR(200) | sim |  |  | Resultado |
| `ocorrencia_id` | INTEGER | não |  |  | Ocorrencia |

### tes_reguas

Tes reguas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |
| `valor_minimo` | NUMERIC(15, 2) | sim |  | 0 | Valor mínimo |
| `grupo_parceiro_id` | INTEGER | não | FK → `grupos_parceiro.id` |  | Grupo parceiro → grupos_parceiro.id. vazio = todos |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### tes_titulos_moeda

Título em moeda estrangeira:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `titulo_id` | INTEGER | sim | FK UK → `titulos.id` (ao excluir: CASCADE) |  | Título (titulos.id) |
| `moeda` | VARCHAR(3) | sim |  |  | Moeda |
| `valor_moeda` | NUMERIC(15, 2) | sim |  |  | Valor moeda |
| `taxa_emissao` | NUMERIC(18, 8) | sim |  |  | Taxa emissão |
| `taxa_atual` | NUMERIC(18, 8) | sim |  |  | Taxa atual |

### tipos_documento

Tipo de documento financeiro (duplicata, boleto, nota promissória, aluguel...).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(10) | sim | UK |  | Código |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `aplicacao` | VARCHAR(7) | sim |  | AMBOS | Aplicacao. PAGAR / RECEBER / AMBOS |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### titulo_alertas_duplicidade

Título parecido com outro já existente (mesmo parceiro, valor e vencimento próximo ou mesmo documento).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `titulo_id` | INTEGER | sim | FK → `titulos.id` (ao excluir: CASCADE) · índice |  | Título (titulos.id) |
| `semelhante_id` | INTEGER | sim | FK → `titulos.id` |  | Semelhante → titulos.id |
| `motivo` | VARCHAR(120) | sim |  |  | Motivo |
| `resolvido` | BOOLEAN | sim |  | False | Resolvido |
| `resolucao` | VARCHAR(200) | não |  |  | Resolucao |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### titulo_anexos

Título anexos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `titulo_id` | INTEGER | sim | FK → `titulos.id` (ao excluir: CASCADE) · índice |  | Título (titulos.id) |
| `tipo` | VARCHAR(20) | sim |  | OUTRO | Tipo. NOTA / BOLETO / COMPROVANTE / CONTRATO / OUTRO |
| `nome` | VARCHAR(150) | sim |  |  | Nome |
| `conteudo_tipo` | VARCHAR(80) | não |  |  | Conteudo tipo |
| `hash_sha256` | VARCHAR(64) | sim | · índice |  | Hash sha256 |
| `tamanho` | INTEGER | sim |  |  | Tamanho |
| `conteudo` | BLOB | sim |  |  | Conteudo |
| `usuario_id` | INTEGER | não |  |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### titulo_complementos

Abas de integração bancária, fiscal e folha, dados adicionais, campos opcionais e LCDPR do título.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `titulo_id` | INTEGER | sim | FK UK → `titulos.id` (ao excluir: CASCADE) |  | Título (titulos.id) |
| `codigo_barras` | VARCHAR(44) | não |  |  | Código barras. integração bancária |
| `linha_digitavel` | VARCHAR(48) | não |  |  | Linha digitavel |
| `pix_copia_cola` | VARCHAR(500) | não |  |  | Pix copia cola |
| `pix_e2e_id` | VARCHAR(40) | não |  |  | Pix e2e |
| `instrucao_bancaria` | VARCHAR(30) | não |  |  | Instrucao bancaria |
| `autenticacao_bancaria` | VARCHAR(60) | não |  |  | Autenticacao bancaria |
| `codigo_retorno_bancario` | VARCHAR(10) | não |  |  | Código retorno bancario |
| `remessa_externa` | VARCHAR(40) | não |  |  | Remessa externa |
| `classificacao_fiscal` | VARCHAR(40) | não |  |  | Classificacao fiscal. integração fiscal |
| `natureza_receita` | VARCHAR(10) | não |  |  | Natureza receita. tabela 4.3.x da EFD-Contribuições |
| `classificacao_pagamento` | VARCHAR(40) | não |  |  | Classificacao pagamento |
| `funcionario_id` | INTEGER | não |  |  | Funcionário. integração folha |
| `tomador` | VARCHAR(120) | não |  |  | Tomador |
| `cei_obra` | VARCHAR(14) | não |  |  | Cei obra |
| `contrato` | VARCHAR(40) | não |  |  | Contrato. dados adicionais |
| `tipo_contabil` | VARCHAR(30) | não |  |  | Tipo contábil |
| `reembolsavel` | BOOLEAN | sim |  | False | Reembolsavel |
| `vendedor_id` | INTEGER | não | FK → `vendedores.id` |  | Vendedor (vendedores.id) |
| `departamento` | VARCHAR(60) | não |  |  | Departamento |
| `competencia` | VARCHAR(7) | não |  |  | Competencia |
| `moeda` | VARCHAR(3) | sim |  | BRL | Moeda |
| `indexador` | VARCHAR(10) | não |  |  | Indexador |
| `data_opcional` | DATE | não |  |  | Data opcional |
| `alfa_opcional` | VARCHAR(60) | não |  |  | Alfa opcional |
| `tabela_opcional` | VARCHAR(30) | não |  |  | Tabela opcional |
| `data_baixa_externa` | DATE | não |  |  | Data baixa externa |
| `lcdpr_classificacao` | VARCHAR(3) | não |  |  | Lcdpr classificacao. LCDPR (livro caixa digital do produtor rural) |
| `lcdpr_participante` | VARCHAR(14) | não |  |  | Lcdpr participante |
| `lcdpr_tipo_lancamento` | VARCHAR(1) | não |  |  | Lcdpr tipo lancamento. 1 receita / 2 despesa / 3 receita da atividade... |
| `lcdpr_modalidade` | VARCHAR(2) | não |  |  | Lcdpr modalidade |

### titulo_rateios

Rateio do título por centro de custo (soma = 100%).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `titulo_id` | INTEGER | sim | FK → `titulos.id` (ao excluir: CASCADE) · índice |  | Título (titulos.id) |
| `centro_custo_id` | INTEGER | sim | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `percentual` | NUMERIC(7, 4) | sim |  |  | Percentual |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |

### titulo_relacoes

Vínculo entre títulos:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `origem_id` | INTEGER | sim | FK → `titulos.id` · índice |  | Origem → titulos.id |
| `destino_id` | INTEGER | sim | FK → `titulos.id` · índice |  | Destino → titulos.id |
| `tipo` | VARCHAR(14) | sim |  |  | Tipo. DUPLICADO / DESMEMBRADO / AGRUPADO |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `criada_em` | DATETIME | sim |  |  | Criada em |
| `usuario_id` | INTEGER | não |  |  | Usuário (vw_usuarios.id) |

### titulo_versoes

Fotografia do título antes de cada alteração, com o motivo.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `titulo_id` | INTEGER | sim | FK → `titulos.id` (ao excluir: CASCADE) · índice |  | Título (titulos.id) |
| `versao` | INTEGER | sim |  |  | Versão |
| `operacao` | VARCHAR(20) | sim |  |  | Operação. ALTERACAO / DATAS / CANCELAMENTO / APROVACAO |
| `motivo` | VARCHAR(250) | não |  |  | Motivo |
| `dados` | TEXT | sim |  |  | Dados. JSON dos campos antes da operação |
| `usuario_id` | INTEGER | não |  |  | Usuário (vw_usuarios.id) |
| `criada_em` | DATETIME | sim |  |  | Criada em |

### titulos

Títulos financeiros a receber e a pagar (uma linha por parcela).

Únicas em conjunto: (filial_id, tipo, prefixo, numero, parcela, parceiro_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial do título (filiais.id) |
| `tipo` | VARCHAR(7) | sim | · índice |  | RECEBER ou PAGAR |
| `tipo_documento_id` | INTEGER | não | FK → `tipos_documento.id` |  | Tipo documento → tipos_documento.id |
| `prefixo` | VARCHAR(5) | sim |  |  | Prefixo |
| `numero` | VARCHAR(20) | sim |  |  | Número do documento |
| `parcela` | INTEGER | sim |  | 1 | Número da parcela |
| `numero_bancario` | VARCHAR(30) | não |  |  | Número bancario. nosso número |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `conta_prevista_id` | INTEGER | não | FK → `contas_bancarias.id` |  | Conta prevista → contas_bancarias.id |
| `emissao` | DATE | sim |  |  | Data de emissão |
| `vencimento` | DATE | sim | · índice |  | Data de vencimento |
| `data_previsao_baixa` | DATE | sim | · índice |  | Data previsão baixa |
| `data_baixa` | DATE | não | · índice |  | Data da última baixa (quando quitado) |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor original |
| `saldo` | NUMERIC(15, 2) | sim |  |  | Saldo em aberto |
| `valor_baixado` | NUMERIC(15, 2) | sim |  | 0 | Valor já baixado |
| `juros_baixados` | NUMERIC(15, 2) | sim |  | 0 | Juros baixados |
| `multa_baixada` | NUMERIC(15, 2) | sim |  | 0 | Multa baixada |
| `desconto_baixado` | NUMERIC(15, 2) | sim |  | 0 | Desconto baixado |
| `juros_mes` | NUMERIC(7, 4) | sim |  | 0 | Juros mes |
| `multa_percentual` | NUMERIC(7, 4) | sim |  | 0 | Multa percentual |
| `dias_carencia` | INTEGER | sim |  | 0 | Dias carencia |
| `desconto_antecipacao` | NUMERIC(15, 2) | sim |  | 0 | Desconto antecipacao |
| `data_limite_desconto` | DATE | não |  |  | Data limite desconto |
| `adiantamento` | BOOLEAN | sim |  | False | Adiantamento |
| `status` | VARCHAR(9) | sim | · índice | ABERTO | Situação: ABERTO, PARCIAL, BAIXADO, CANCELADO... |
| `origem` | VARCHAR(20) | sim |  | MANUAL | Origem: MANUAL, MOVIMENTO, ACORDO, IMPORTACAO |
| `origem_id` | INTEGER | não |  |  | Id do documento de origem |
| `acordo_id` | INTEGER | não | FK → `acordos.id` |  | Acordo → acordos.id |
| `historico` | VARCHAR(200) | não |  |  | Histórico |
| `data_cancelamento` | DATE | não |  |  | Data cancelamento |
| `motivo_cancelamento` | VARCHAR(200) | não |  |  | Motivo cancelamento |
| `em_disputa` | BOOLEAN | sim | · índice | False | Em disputa |
| `motivo_disputa` | VARCHAR(255) | não |  |  | Motivo disputa |
| `responsavel_disputa_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável disputa → usuarios.id |
| `disputa_desde` | DATE | não |  |  | Disputa desde |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
