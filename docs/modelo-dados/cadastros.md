# Cadastros

44 tabelas, 423 colunas, 80 chaves estrangeiras. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#CADASTROS)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`cad_aliases_parceiro`](#cad-aliases-parceiro) | Cad aliases parceiro | 7 |
| [`cad_avaliacoes_qualidade`](#cad-avaliacoes-qualidade) | Cad avaliacoes qualidade | 7 |
| [`cad_bloqueios_credito`](#cad-bloqueios-credito) | Bloqueio manual com motivo e período; o desbloqueio fica registrado. | 9 |
| [`cad_casos`](#cad-casos) | Cad casos | 17 |
| [`cad_classificacao_uf`](#cad-classificacao-uf) | Cad classificacao uf | 8 |
| [`cad_classificacoes_fiscais`](#cad-classificacoes-fiscais) | NCM com descrição, CEST, CFOP sugeridos, benefício e vigência; uma por NCM em cada período. | 17 |
| [`cad_cliente_perfil`](#cad-cliente-perfil) | Cad cliente perfil | 10 |
| [`cad_colecoes`](#cad-colecoes) | Cad colecoes | 9 |
| [`cad_conflitos_dados`](#cad-conflitos-dados) | Cad conflitos dados | 12 |
| [`cad_contatos`](#cad-contatos) | Cad contatos | 13 |
| [`cad_conversoes_unidade`](#cad-conversoes-unidade) | origem × fator = destino. | 5 |
| [`cad_enderecos`](#cad-enderecos) | Cad enderecos | 16 |
| [`cad_falsos_positivos`](#cad-falsos-positivos) | Cad falsos positivos | 6 |
| [`cad_familias`](#cad-familias) | Árvore família → grupo → subgrupo → linha. | 9 |
| [`cad_fornecedor_avaliacoes`](#cad-fornecedor-avaliacoes) | Cad fornecedor avaliacoes | 10 |
| [`cad_fornecedor_documentos`](#cad-fornecedor-documentos) | Cad fornecedor documentos | 12 |
| [`cad_fornecedor_homologacao`](#cad-fornecedor-homologacao) | Cad fornecedor homologacao | 16 |
| [`cad_homologacoes_registro`](#cad-homologacoes-registro) | Registro mestre homologado: | 6 |
| [`cad_limites_condicao`](#cad-limites-condicao) | Limite do cliente para vendas numa condição de pagamento (além do limite geral do parceiro). | 4 |
| [`cad_limites_grupo`](#cad-limites-grupo) | Limite consolidado do grupo de clientes (todas as empresas do mesmo grupo somadas). | 3 |
| [`cad_marcas`](#cad-marcas) | Cad marcas | 12 |
| [`cad_parametros_credito`](#cad-parametros-credito) | Regras de bloqueio automático aplicadas a todos os clientes (uma linha). | 4 |
| [`cad_produto_atributos`](#cad-produto-atributos) | Linha da ficha técnica: | 7 |
| [`cad_produto_classificacao`](#cad-produto-classificacao) | Cad produto classificacao | 8 |
| [`cad_produto_complemento`](#cad-produto-complemento) | Cad produto complemento | 11 |
| [`cad_produto_imagens`](#cad-produto-imagens) | Cad produto imagens | 7 |
| [`cad_produto_variantes`](#cad-produto-variantes) | SKU que é variação de um produto modelo (cor, tamanho, voltagem): | 4 |
| [`cad_propostas_saneamento`](#cad-propostas-saneamento) | Cad propostas saneamento | 16 |
| [`cad_regras_qualidade`](#cad-regras-qualidade) | Cad regras qualidade | 14 |
| [`cad_template_ficha_grupo`](#cad-template-ficha-grupo) | Cad template ficha grupo | 6 |
| [`cad_unidades`](#cad-unidades) | Cad unidades | 10 |
| [`condicoes_pagamento`](#condicoes-pagamento) | Condições pagamento | 9 |
| [`corp_filial_marcas`](#corp-filial-marcas) | Corp filial marcas | 5 |
| [`corp_filial_perfil`](#corp-filial-perfil) | Corp filial perfil | 7 |
| [`corp_filial_regimes`](#corp-filial-regimes) | Corp filial regimes | 7 |
| [`fin_titulo_bloqueios`](#fin-titulo-bloqueios) | Fin título bloqueios | 8 |
| [`grupos_estoque`](#grupos-estoque) | Grupos estoque | 6 |
| [`grupos_parceiro`](#grupos-parceiro) | Grupos parceiro | 6 |
| [`naturezas_financeiras`](#naturezas-financeiras) | Naturezas financeiras (classificação de receitas e despesas). | 9 |
| [`parceiros`](#parceiros) | Clientes e fornecedores (cadastro único de pessoas físicas e jurídicas). | 30 |
| [`produtos`](#produtos) | Produtos e serviços (código, descrição, unidade, NCM, preço e custo). | 21 |
| [`produtos_fornecedor`](#produtos-fornecedor) | Amarração código do fornecedor x produto (usada na importação de XML de NF-e). | 5 |
| [`regioes`](#regioes) | Regioes | 6 |
| [`vendedores`](#vendedores) | Vendedores. | 9 |

## Diagrama de entidades e relacionamentos

Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário abaixo. Caixas com `externa` são tabelas de outro módulo. Linha `||--o{`: a ligação é obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

![Diagrama ER: Cadastros](diagramas/cadastros.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cad_aliases_parceiro {
        int id PK
        int principal_id FK
        int alias_id FK
    }
    cad_avaliacoes_qualidade {
        int id PK
        int regra_id FK
        int usuario_id FK
    }
    cad_bloqueios_credito {
        int id PK
        int parceiro_id FK
        int usuario_id FK
        int desbloqueado_por FK
    }
    cad_casos {
        int id PK
        int coligada_id FK
        int responsavel_id FK
        int solicitante_id FK
        int homologado_por_id FK
        int publicado_por_id FK
    }
    cad_classificacao_uf {
        int id PK
        int classificacao_id FK
    }
    cad_classificacoes_fiscais {
        int id PK
        varchar codigo UK
    }
    cad_cliente_perfil {
        int id PK
        int parceiro_id FK,UK
        int vendedor_id FK
        int condicao_id FK
    }
    cad_colecoes {
        int id PK
        int coligada_id FK
        varchar codigo UK
        int marca_id FK
    }
    cad_conflitos_dados {
        int id PK
        int decidido_por_id FK
    }
    cad_contatos {
        int id PK
        int parceiro_id FK
    }
    cad_conversoes_unidade {
        int id PK
        int produto_id FK
    }
    cad_enderecos {
        int id PK
        int parceiro_id FK
    }
    cad_falsos_positivos {
        int id PK
        int a_id FK
        int b_id FK
        int usuario_id FK
    }
    cad_familias {
        int id PK
        int coligada_id FK
        varchar codigo UK
        int pai_id FK
    }
    cad_fornecedor_avaliacoes {
        int id PK
        int parceiro_id FK
        int avaliador_id FK
    }
    cad_fornecedor_documentos {
        int id PK
        int parceiro_id FK
    }
    cad_fornecedor_homologacao {
        int id PK
        int parceiro_id FK,UK
        int condicao_id FK
        int homologado_por FK
    }
    cad_homologacoes_registro {
        int id PK
        int homologado_por_id FK
    }
    cad_limites_condicao {
        int id PK
        int parceiro_id FK
        int condicao_id FK
    }
    cad_limites_grupo {
        int id PK
        int grupo_id FK,UK
    }
    cad_marcas {
        int id PK
        int coligada_id FK
        varchar codigo UK
        int fabricante_id FK
    }
    cad_parametros_credito {
        int id PK
    }
    cad_produto_atributos {
        int id PK
        int produto_id FK
    }
    cad_produto_classificacao {
        int id PK
        int produto_id FK,UK
        int marca_id FK
        int familia_id FK
        int colecao_id FK
    }
    cad_produto_complemento {
        int id PK
        int produto_id FK,UK
    }
    cad_produto_imagens {
        int id PK
        int produto_id FK
    }
    cad_produto_variantes {
        int id PK
        int produto_pai_id FK
        int produto_id FK,UK
    }
    cad_propostas_saneamento {
        int id PK
        int coligada_id FK
        int parceiro_id FK
        int principal_id FK
        int sistema_id FK
        int solicitante_id FK
        int decidido_por_id FK
    }
    cad_regras_qualidade {
        int id PK
        int criada_por_id FK
        int publicada_por_id FK
    }
    cad_template_ficha_grupo {
        int id PK
        int grupo_id FK
    }
    cad_unidades {
        int id PK
        varchar sigla UK
    }
    condicoes_pagamento {
        int id PK
        int coligada_id FK
        varchar codigo UK
    }
    corp_filial_marcas {
        int id PK
        int filial_id FK
        int marca_id FK
    }
    corp_filial_perfil {
        int id PK
        int filial_id FK,UK
        int conta_bancaria_padrao_id FK
    }
    corp_filial_regimes {
        int id PK
        int filial_id FK
        int registrado_por_id FK
    }
    fin_titulo_bloqueios {
        int id PK
        int titulo_id FK
        int bloqueado_por_id FK
        int liberado_por_id FK
    }
    grupos_estoque {
        int id PK
        int coligada_id FK
        varchar codigo UK
    }
    grupos_parceiro {
        int id PK
        int coligada_id FK
        varchar codigo UK
    }
    naturezas_financeiras {
        int id PK
        int coligada_id FK
        varchar codigo UK
        int conta_contabil_id FK
    }
    parceiros {
        int id PK
        int coligada_id FK
        varchar cpf_cnpj UK
        int grupo_id FK
        int regiao_id FK
    }
    produtos {
        int id PK
        int coligada_id FK
        varchar codigo UK
        int grupo_id FK
    }
    produtos_fornecedor {
        int id PK
        int parceiro_id FK
        int produto_id FK
    }
    regioes {
        int id PK
        int coligada_id FK
        varchar codigo UK
    }
    vendedores {
        int id PK
        int coligada_id FK
    }
    cml_marcas {
        externa comercial
    }
    coligadas {
        externa nucleo
    }
    contas_bancarias {
        externa financeiro
    }
    filiais {
        externa nucleo
    }
    int_sistemas {
        externa integracoes
    }
    plano_contas {
        externa contabil
    }
    titulos {
        externa financeiro
    }
    usuarios {
        externa nucleo
    }
    parceiros ||--o{ cad_aliases_parceiro : "alias_id"
    parceiros ||--o{ cad_aliases_parceiro : "principal_id"
    cad_regras_qualidade ||--o{ cad_avaliacoes_qualidade : "regra_id"
    usuarios |o--o{ cad_avaliacoes_qualidade : "usuario_id"
    usuarios |o--o{ cad_bloqueios_credito : "desbloqueado_por"
    parceiros ||--o{ cad_bloqueios_credito : "parceiro_id"
    usuarios |o--o{ cad_bloqueios_credito : "usuario_id"
    coligadas ||--o{ cad_casos : "coligada_id"
    usuarios |o--o{ cad_casos : "homologado_por_id"
    usuarios |o--o{ cad_casos : "publicado_por_id"
    usuarios |o--o{ cad_casos : "responsavel_id"
    usuarios ||--o{ cad_casos : "solicitante_id"
    cad_classificacoes_fiscais ||--o{ cad_classificacao_uf : "classificacao_id"
    condicoes_pagamento |o--o{ cad_cliente_perfil : "condicao_id"
    parceiros ||--o{ cad_cliente_perfil : "parceiro_id"
    vendedores |o--o{ cad_cliente_perfil : "vendedor_id"
    coligadas |o--o{ cad_colecoes : "coligada_id"
    cad_marcas |o--o{ cad_colecoes : "marca_id"
    usuarios |o--o{ cad_conflitos_dados : "decidido_por_id"
    parceiros ||--o{ cad_contatos : "parceiro_id"
    produtos |o--o{ cad_conversoes_unidade : "produto_id"
    parceiros ||--o{ cad_enderecos : "parceiro_id"
    parceiros ||--o{ cad_falsos_positivos : "a_id"
    parceiros ||--o{ cad_falsos_positivos : "b_id"
    usuarios ||--o{ cad_falsos_positivos : "usuario_id"
    coligadas |o--o{ cad_familias : "coligada_id"
    cad_familias |o--o{ cad_familias : "pai_id"
    usuarios |o--o{ cad_fornecedor_avaliacoes : "avaliador_id"
    parceiros ||--o{ cad_fornecedor_avaliacoes : "parceiro_id"
    parceiros ||--o{ cad_fornecedor_documentos : "parceiro_id"
    condicoes_pagamento |o--o{ cad_fornecedor_homologacao : "condicao_id"
    usuarios |o--o{ cad_fornecedor_homologacao : "homologado_por"
    parceiros ||--o{ cad_fornecedor_homologacao : "parceiro_id"
    usuarios |o--o{ cad_homologacoes_registro : "homologado_por_id"
    condicoes_pagamento ||--o{ cad_limites_condicao : "condicao_id"
    parceiros ||--o{ cad_limites_condicao : "parceiro_id"
    grupos_parceiro ||--o{ cad_limites_grupo : "grupo_id"
    coligadas |o--o{ cad_marcas : "coligada_id"
    parceiros |o--o{ cad_marcas : "fabricante_id"
    produtos ||--o{ cad_produto_atributos : "produto_id"
    cad_colecoes |o--o{ cad_produto_classificacao : "colecao_id"
    cad_familias |o--o{ cad_produto_classificacao : "familia_id"
    cad_marcas |o--o{ cad_produto_classificacao : "marca_id"
    produtos ||--o{ cad_produto_classificacao : "produto_id"
    produtos ||--o{ cad_produto_complemento : "produto_id"
    produtos ||--o{ cad_produto_imagens : "produto_id"
    produtos ||--o{ cad_produto_variantes : "produto_id"
    produtos ||--o{ cad_produto_variantes : "produto_pai_id"
    coligadas ||--o{ cad_propostas_saneamento : "coligada_id"
    usuarios |o--o{ cad_propostas_saneamento : "decidido_por_id"
    parceiros ||--o{ cad_propostas_saneamento : "parceiro_id"
    parceiros |o--o{ cad_propostas_saneamento : "principal_id"
    int_sistemas |o--o{ cad_propostas_saneamento : "sistema_id"
    usuarios ||--o{ cad_propostas_saneamento : "solicitante_id"
    usuarios ||--o{ cad_regras_qualidade : "criada_por_id"
    usuarios |o--o{ cad_regras_qualidade : "publicada_por_id"
    grupos_estoque ||--o{ cad_template_ficha_grupo : "grupo_id"
    coligadas |o--o{ condicoes_pagamento : "coligada_id"
    filiais ||--o{ corp_filial_marcas : "filial_id"
    cml_marcas ||--o{ corp_filial_marcas : "marca_id"
    contas_bancarias |o--o{ corp_filial_perfil : "conta_bancaria_padrao_id"
    filiais ||--o{ corp_filial_perfil : "filial_id"
    filiais ||--o{ corp_filial_regimes : "filial_id"
    usuarios ||--o{ corp_filial_regimes : "registrado_por_id"
    usuarios ||--o{ fin_titulo_bloqueios : "bloqueado_por_id"
    usuarios |o--o{ fin_titulo_bloqueios : "liberado_por_id"
    titulos ||--o{ fin_titulo_bloqueios : "titulo_id"
    coligadas |o--o{ grupos_estoque : "coligada_id"
    coligadas |o--o{ grupos_parceiro : "coligada_id"
    coligadas |o--o{ naturezas_financeiras : "coligada_id"
    plano_contas |o--o{ naturezas_financeiras : "conta_contabil_id"
    coligadas |o--o{ parceiros : "coligada_id"
    grupos_parceiro |o--o{ parceiros : "grupo_id"
    regioes |o--o{ parceiros : "regiao_id"
    coligadas |o--o{ produtos : "coligada_id"
    grupos_estoque |o--o{ produtos : "grupo_id"
    parceiros ||--o{ produtos_fornecedor : "parceiro_id"
    produtos ||--o{ produtos_fornecedor : "produto_id"
    coligadas |o--o{ regioes : "coligada_id"
    coligadas |o--o{ vendedores : "coligada_id"
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `cad_avaliacoes_qualidade` | `usuario_id` | `usuarios` | Empresas e filiais |
| `cad_bloqueios_credito` | `desbloqueado_por` | `usuarios` | Empresas e filiais |
| `cad_bloqueios_credito` | `usuario_id` | `usuarios` | Empresas e filiais |
| `cad_casos` | `coligada_id` | `coligadas` | Empresas e filiais |
| `cad_casos` | `homologado_por_id` | `usuarios` | Empresas e filiais |
| `cad_casos` | `publicado_por_id` | `usuarios` | Empresas e filiais |
| `cad_casos` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `cad_casos` | `solicitante_id` | `usuarios` | Empresas e filiais |
| `cad_colecoes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `cad_conflitos_dados` | `decidido_por_id` | `usuarios` | Empresas e filiais |
| `cad_falsos_positivos` | `usuario_id` | `usuarios` | Empresas e filiais |
| `cad_familias` | `coligada_id` | `coligadas` | Empresas e filiais |
| `cad_fornecedor_avaliacoes` | `avaliador_id` | `usuarios` | Empresas e filiais |
| `cad_fornecedor_homologacao` | `homologado_por` | `usuarios` | Empresas e filiais |
| `cad_homologacoes_registro` | `homologado_por_id` | `usuarios` | Empresas e filiais |
| `cad_marcas` | `coligada_id` | `coligadas` | Empresas e filiais |
| `cad_propostas_saneamento` | `coligada_id` | `coligadas` | Empresas e filiais |
| `cad_propostas_saneamento` | `decidido_por_id` | `usuarios` | Empresas e filiais |
| `cad_propostas_saneamento` | `sistema_id` | `int_sistemas` | Integrações e importações |
| `cad_propostas_saneamento` | `solicitante_id` | `usuarios` | Empresas e filiais |
| `cad_regras_qualidade` | `criada_por_id` | `usuarios` | Empresas e filiais |
| `cad_regras_qualidade` | `publicada_por_id` | `usuarios` | Empresas e filiais |
| `condicoes_pagamento` | `coligada_id` | `coligadas` | Empresas e filiais |
| `corp_filial_marcas` | `filial_id` | `filiais` | Empresas e filiais |
| `corp_filial_marcas` | `marca_id` | `cml_marcas` | Comercial, CRM e serviços |
| `corp_filial_perfil` | `conta_bancaria_padrao_id` | `contas_bancarias` | Financeiro, tesouraria e cobrança |
| `corp_filial_perfil` | `filial_id` | `filiais` | Empresas e filiais |
| `corp_filial_regimes` | `filial_id` | `filiais` | Empresas e filiais |
| `corp_filial_regimes` | `registrado_por_id` | `usuarios` | Empresas e filiais |
| `fin_titulo_bloqueios` | `bloqueado_por_id` | `usuarios` | Empresas e filiais |
| `fin_titulo_bloqueios` | `liberado_por_id` | `usuarios` | Empresas e filiais |
| `fin_titulo_bloqueios` | `titulo_id` | `titulos` | Financeiro, tesouraria e cobrança |
| `grupos_estoque` | `coligada_id` | `coligadas` | Empresas e filiais |
| `grupos_parceiro` | `coligada_id` | `coligadas` | Empresas e filiais |
| `naturezas_financeiras` | `coligada_id` | `coligadas` | Empresas e filiais |
| `naturezas_financeiras` | `conta_contabil_id` | `plano_contas` | Contábil e controladoria |
| `parceiros` | `coligada_id` | `coligadas` | Empresas e filiais |
| `produtos` | `coligada_id` | `coligadas` | Empresas e filiais |
| `regioes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `vendedores` | `coligada_id` | `coligadas` | Empresas e filiais |
| `acordos` | `parceiro_id` | `parceiros` | Financeiro, tesouraria e cobrança (entra) |
| `ban_favorecidos` | `parceiro_id` | `parceiros` | Financeiro, tesouraria e cobrança (entra) |
| `bens` | `fornecedor_id` | `parceiros` | Patrimônio (entra) |
| `cml_dossie_especificadores` | `parceiro_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `cml_dossies` | `arquiteto_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `cml_dossies` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `cml_execucoes` | `transportadora_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `cml_formalizacao_itens` | `fornecedor_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `cml_formalizacao_itens` | `produto_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `cml_formalizacoes` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `cml_formalizacoes` | `condicao_pagamento_id` | `condicoes_pagamento` | Comercial, CRM e serviços (entra) |
| `cml_formalizacoes` | `contratante_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `cml_formalizacoes` | `destinatario_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `cml_formalizacoes` | `responsavel_financeiro_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `cml_marcas` | `fornecedor_padrao_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `cml_orcamentos_externos` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `cml_participantes` | `parceiro_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `cmp_avaliacoes` | `fornecedor_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `cmp_ciclos_fornecedor` | `fornecedor_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `cmp_compartilhada_itens` | `produto_id` | `produtos` | Compras e portal do solicitante (entra) |
| `cmp_contrato_itens` | `produto_id` | `produtos` | Compras e portal do solicitante (entra) |
| `cmp_contratos` | `condicao_pagamento_id` | `condicoes_pagamento` | Compras e portal do solicitante (entra) |
| `cmp_contratos` | `fornecedor_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `cmp_custos_adicionais` | `fornecedor_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `cmp_devolucao_itens` | `produto_id` | `produtos` | Compras e portal do solicitante (entra) |
| `cmp_devolucoes` | `fornecedor_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `cmp_emergenciais` | `condicao_pagamento_id` | `condicoes_pagamento` | Compras e portal do solicitante (entra) |
| `cmp_emergenciais` | `fornecedor_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `cmp_homologacoes` | `fornecedor_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `cmp_nc_fornecimento` | `fornecedor_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `cmp_negociacoes` | `fornecedor_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `cmp_notas` | `condicao_pagamento_id` | `condicoes_pagamento` | Compras e portal do solicitante (entra) |
| `cmp_notas` | `fornecedor_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `cmp_notas` | `natureza_id` | `naturezas_financeiras` | Compras e portal do solicitante (entra) |
| `cmp_oc_itens` | `produto_id` | `produtos` | Compras e portal do solicitante (entra) |
| `cmp_rfq_convidados` | `fornecedor_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `cob_adquirentes` | `parceiro_id` | `parceiros` | Financeiro, tesouraria e cobrança (entra) |
| `cotacoes` | `condicao_pagamento_id` | `condicoes_pagamento` | Compras e portal do solicitante (entra) |
| `cotacoes` | `fornecedor_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `crm_cargas` | `transportadora_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `crm_carteiras` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `crm_carteiras` | `vendedor_id` | `vendedores` | Comercial, CRM e serviços (entra) |
| `crm_catalogo_clientes` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `crm_catalogo_itens` | `produto_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `crm_catalogos` | `condicao_pagamento_id` | `condicoes_pagamento` | Comercial, CRM e serviços (entra) |
| `crm_comissao_pagamentos` | `favorecido_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `crm_contratos` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `crm_equipe_membros` | `vendedor_id` | `vendedores` | Comercial, CRM e serviços (entra) |
| `crm_equipes` | `regiao_id` | `regioes` | Comercial, CRM e serviços (entra) |
| `crm_faturamentos` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `crm_fichas_arquiteto` | `parceiro_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `crm_leads` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `crm_leads` | `vendedor_id` | `vendedores` | Comercial, CRM e serviços (entra) |
| `crm_metas` | `vendedor_id` | `vendedores` | Comercial, CRM e serviços (entra) |
| `crm_oportunidade_produtos` | `produto_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `crm_oportunidades` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `crm_oportunidades` | `vendedor_id` | `vendedores` | Comercial, CRM e serviços (entra) |
| `crm_orcamento_itens` | `produto_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `crm_orcamentos` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `crm_orcamentos` | `condicao_pagamento_id` | `condicoes_pagamento` | Comercial, CRM e serviços (entra) |
| `crm_orcamentos` | `vendedor_id` | `vendedores` | Comercial, CRM e serviços (entra) |
| `crm_pedidos_b2b` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `crm_politicas_desconto` | `grupo_estoque_id` | `grupos_estoque` | Comercial, CRM e serviços (entra) |
| `crm_politicas_desconto` | `produto_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `crm_politicas_garantia` | `grupo_estoque_id` | `grupos_estoque` | Comercial, CRM e serviços (entra) |
| `crm_politicas_garantia` | `produto_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `crm_reservas` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `crm_reservas` | `produto_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `crm_separacao_itens` | `produto_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `crm_simulacao_cenarios` | `produto_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `crm_simulacoes` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `crm_troca_itens` | `produto_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `crm_troca_itens` | `produto_novo_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `crm_trocas` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `ctb_contratos_receita` | `parceiro_id` | `parceiros` | Contábil e controladoria (entra) |
| `ctb_eventos_baixa` | `natureza_id` | `naturezas_financeiras` | Contábil e controladoria (entra) |
| `ctl_capex` | `natureza_id` | `naturezas_financeiras` | Contábil e controladoria (entra) |
| `ctl_linhas` | `natureza_id` | `naturezas_financeiras` | Contábil e controladoria (entra) |
| `ctl_proposta_itens` | `natureza_id` | `naturezas_financeiras` | Contábil e controladoria (entra) |
| `ctl_remanejamentos` | `natureza_destino_id` | `naturezas_financeiras` | Contábil e controladoria (entra) |
| `ctl_remanejamentos` | `natureza_origem_id` | `naturezas_financeiras` | Contábil e controladoria (entra) |
| `ctr_contratos` | `contraparte_id` | `parceiros` | Contratos e jurídico (entra) |
| `ctr_contratos` | `natureza_financeira_id` | `naturezas_financeiras` | Contratos e jurídico (entra) |
| `ctr_partes` | `parceiro_id` | `parceiros` | Contratos e jurídico (entra) |
| `eng_contratos` | `cliente_id` | `parceiros` | Engenharia (projetos executivos e obras) (entra) |
| `est_agenda_doca_v10` | `fornecedor_id` | `parceiros` | Estoque e logística (entra) |
| `est_ajuste_itens` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_amostras_v10` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_conferencia_bipagens_v10` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_conferencia_itens` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_consignacao_itens` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_consignacoes` | `condicao_pagamento_id` | `condicoes_pagamento` | Estoque e logística (entra) |
| `est_consignacoes` | `parceiro_id` | `parceiros` | Estoque e logística (entra) |
| `est_enderecos` | `produto_fixo_id` | `produtos` | Estoque e logística (entra) |
| `est_entrada_linhas` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_entradas` | `fornecedor_id` | `parceiros` | Estoque e logística (entra) |
| `est_expedicoes` | `transportadora_id` | `parceiros` | Estoque e logística (entra) |
| `est_inspecoes_retorno` | `parceiro_id` | `parceiros` | Estoque e logística (entra) |
| `est_inspecoes_retorno` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_inventario_itens` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_lotes` | `fornecedor_id` | `parceiros` | Estoque e logística (entra) |
| `est_lotes` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_posicoes` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_produtos_wms` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_rastreio` | `parceiro_id` | `parceiros` | Estoque e logística (entra) |
| `est_rastreio` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_reavaliacoes` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_reposicao_parametros` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_reposicao_sugestoes` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_requisicao_linhas` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_reserva_itens` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_reservas` | `parceiro_id` | `parceiros` | Estoque e logística (entra) |
| `est_separacao_linhas` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_separacoes` | `parceiro_id` | `parceiros` | Estoque e logística (entra) |
| `est_series` | `cliente_id` | `parceiros` | Estoque e logística (entra) |
| `est_series` | `fornecedor_id` | `parceiros` | Estoque e logística (entra) |
| `est_series` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_transferencia_itens` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `est_transferencias` | `transportadora_id` | `parceiros` | Estoque e logística (entra) |
| `est_volume_itens` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `fg_emprestimos` | `credor_id` | `parceiros` | Financeiro, tesouraria e cobrança (entra) |
| `fg_emprestimos` | `natureza_id` | `naturezas_financeiras` | Financeiro, tesouraria e cobrança (entra) |
| `fg_encontros` | `parceiro_id` | `parceiros` | Financeiro, tesouraria e cobrança (entra) |
| `fg_fluxo_itens` | `natureza_id` | `naturezas_financeiras` | Financeiro, tesouraria e cobrança (entra) |
| `fg_fluxo_itens` | `parceiro_id` | `parceiros` | Financeiro, tesouraria e cobrança (entra) |
| `fg_recorrentes` | `natureza_id` | `naturezas_financeiras` | Financeiro, tesouraria e cobrança (entra) |
| `fg_recorrentes` | `parceiro_id` | `parceiros` | Financeiro, tesouraria e cobrança (entra) |
| `fin_excecoes_credito` | `parceiro_id` | `parceiros` | Financeiro, tesouraria e cobrança (entra) |
| `fin_solicitacoes_limite` | `parceiro_id` | `parceiros` | Financeiro, tesouraria e cobrança (entra) |
| `fis_config_nfce` | `condicao_id` | `condicoes_pagamento` | Fiscal (entra) |
| `fis_config_nfce` | `parceiro_consumidor_id` | `parceiros` | Fiscal (entra) |
| `fis_cte` | `destinatario_id` | `parceiros` | Fiscal (entra) |
| `fis_cte` | `remetente_id` | `parceiros` | Fiscal (entra) |
| `fis_entradas_xml` | `parceiro_id` | `parceiros` | Fiscal (entra) |
| `fis_nfse` | `natureza_id` | `naturezas_financeiras` | Fiscal (entra) |
| `fis_nfse` | `tomador_id` | `parceiros` | Fiscal (entra) |
| `fis_regras_entrada` | `condicao_id` | `condicoes_pagamento` | Fiscal (entra) |
| `fis_regras_entrada` | `natureza_id` | `naturezas_financeiras` | Fiscal (entra) |
| `fis_regras_entrada` | `parceiro_id` | `parceiros` | Fiscal (entra) |
| `fis_regras_retencao` | `natureza_id` | `naturezas_financeiras` | Fiscal (entra) |
| `fis_regras_retencao` | `natureza_recolhimento_id` | `naturezas_financeiras` | Fiscal (entra) |
| `fis_regras_retencao` | `orgao_parceiro_id` | `parceiros` | Fiscal (entra) |
| `fis_remessas` | `parceiro_id` | `parceiros` | Fiscal (entra) |
| `funcionarios` | `parceiro_id` | `parceiros` | RH e folha (entra) |
| `int_comunicados_prazo` | `cliente_id` | `parceiros` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_configuracoes` | `produto_base_id` | `produtos` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_passaportes` | `cliente_id` | `parceiros` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_passaportes` | `fornecedor_id` | `parceiros` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_passaportes` | `produto_id` | `produtos` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_promessas` | `produto_id` | `produtos` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_regras_configurador` | `marca_id` | `cad_marcas` | Inteligência (compromissos, riscos e promessas) (entra) |
| `itens_tabela_preco` | `produto_id` | `produtos` | Movimentos (pedidos e notas de venda e compra) (entra) |
| `jur_partes` | `parceiro_id` | `parceiros` | Contratos e jurídico (entra) |
| `kardex` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `lgpd_due_diligences` | `parceiro_id` | `parceiros` | LGPD e compliance (entra) |
| `lgpd_operadores` | `parceiro_id` | `parceiros` | LGPD e compliance (entra) |
| `log_agendamentos` | `parceiro_id` | `parceiros` | Estoque e logística (entra) |
| `log_consolidacao_itens` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `log_container_cargas` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `log_containers` | `fornecedor_id` | `parceiros` | Estoque e logística (entra) |
| `log_contratacoes` | `transportadora_id` | `parceiros` | Estoque e logística (entra) |
| `log_cotacoes` | `transportadora_id` | `parceiros` | Estoque e logística (entra) |
| `log_custos` | `natureza_id` | `naturezas_financeiras` | Estoque e logística (entra) |
| `log_custos` | `transportadora_id` | `parceiros` | Estoque e logística (entra) |
| `log_entrega_itens` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `log_ocorrencias` | `transportadora_id` | `parceiros` | Estoque e logística (entra) |
| `log_ordens` | `transportadora_id` | `parceiros` | Estoque e logística (entra) |
| `log_paradas` | `parceiro_id` | `parceiros` | Estoque e logística (entra) |
| `log_romaneios` | `transportadora_id` | `parceiros` | Estoque e logística (entra) |
| `log_rotas` | `transportadora_id` | `parceiros` | Estoque e logística (entra) |
| `log_roteiro_paradas` | `parceiro_id` | `parceiros` | Estoque e logística (entra) |
| `log_tabelas_frete` | `transportadora_id` | `parceiros` | Estoque e logística (entra) |
| `log_transportadoras` | `parceiro_id` | `parceiros` | Estoque e logística (entra) |
| `man_consumos` | `produto_id` | `produtos` | Manutenção e facilities (entra) |
| `man_contratos` | `natureza_id` | `naturezas_financeiras` | Manutenção e facilities (entra) |
| `man_contratos` | `prestador_id` | `parceiros` | Manutenção e facilities (entra) |
| `man_equipamento_pecas` | `produto_id` | `produtos` | Manutenção e facilities (entra) |
| `man_ordem_pecas` | `produto_id` | `produtos` | Manutenção e facilities (entra) |
| `man_ordens` | `fornecedor_id` | `parceiros` | Manutenção e facilities (entra) |
| `man_parametros` | `natureza_pagar_id` | `naturezas_financeiras` | Manutenção e facilities (entra) |
| `man_pecas` | `produto_id` | `produtos` | Manutenção e facilities (entra) |
| `movimento_itens` | `produto_id` | `produtos` | Movimentos (pedidos e notas de venda e compra) (entra) |
| `movimentos` | `condicao_pagamento_id` | `condicoes_pagamento` | Movimentos (pedidos e notas de venda e compra) (entra) |
| `movimentos` | `natureza_id` | `naturezas_financeiras` | Movimentos (pedidos e notas de venda e compra) (entra) |
| `movimentos` | `parceiro_id` | `parceiros` | Movimentos (pedidos e notas de venda e compra) (entra) |
| `movimentos` | `vendedor_id` | `vendedores` | Movimentos (pedidos e notas de venda e compra) (entra) |
| `movimentos_bancarios` | `natureza_id` | `naturezas_financeiras` | Financeiro, tesouraria e cobrança (entra) |
| `ordens_compra` | `condicao_pagamento_id` | `condicoes_pagamento` | Compras e portal do solicitante (entra) |
| `ordens_compra` | `fornecedor_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `ordens_compra` | `natureza_id` | `naturezas_financeiras` | Compras e portal do solicitante (entra) |
| `pat_aquisicoes` | `fornecedor_id` | `parceiros` | Patrimônio (entra) |
| `pat_baixas` | `comprador_id` | `parceiros` | Patrimônio (entra) |
| `pat_seguros` | `seguradora_id` | `parceiros` | Patrimônio (entra) |
| `por_carrinho_itens` | `produto_id` | `produtos` | Compras e portal do solicitante (entra) |
| `por_solicitacao_itens` | `produto_id` | `produtos` | Compras e portal do solicitante (entra) |
| `por_solicitacoes` | `fornecedor_sugerido_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `por_solicitacoes` | `natureza_id` | `naturezas_financeiras` | Compras e portal do solicitante (entra) |
| `prd_apontamento_consumos` | `produto_id` | `produtos` | Produção e MRP (entra) |
| `prd_custos_padrao` | `produto_id` | `produtos` | Produção e MRP (entra) |
| `prd_entradas` | `produto_id` | `produtos` | Produção e MRP (entra) |
| `prd_ficha_itens` | `componente_id` | `produtos` | Produção e MRP (entra) |
| `prd_ficha_itens` | `substituto_id` | `produtos` | Produção e MRP (entra) |
| `prd_fichas` | `produto_id` | `produtos` | Produção e MRP (entra) |
| `prd_mps` | `produto_id` | `produtos` | Produção e MRP (entra) |
| `prd_mrp_demandas` | `produto_id` | `produtos` | Produção e MRP (entra) |
| `prd_mrp_recomendacoes` | `produto_id` | `produtos` | Produção e MRP (entra) |
| `prd_ordem_componentes` | `produto_id` | `produtos` | Produção e MRP (entra) |
| `prd_ordens` | `produto_id` | `produtos` | Produção e MRP (entra) |
| `prd_param_planejamento` | `produto_id` | `produtos` | Produção e MRP (entra) |
| `prd_planos_amostragem` | `produto_id` | `produtos` | Produção e MRP (entra) |
| `prd_requisicao_itens` | `produto_id` | `produtos` | Produção e MRP (entra) |
| `prd_retrabalhos` | `produto_id` | `produtos` | Produção e MRP (entra) |
| `prd_roteiros` | `produto_id` | `produtos` | Produção e MRP (entra) |
| `prj_consumo_linhas` | `produto_id` | `produtos` | Projetos e obras (entra) |
| `prj_despesas` | `fornecedor_id` | `parceiros` | Projetos e obras (entra) |
| `prj_parametros` | `natureza_pagar_id` | `naturezas_financeiras` | Projetos e obras (entra) |
| `prj_parametros` | `natureza_receber_id` | `naturezas_financeiras` | Projetos e obras (entra) |
| `prj_projeto_empresas` | `parceiro_id` | `parceiros` | Projetos e obras (entra) |
| `prj_projetos` | `cliente_id` | `parceiros` | Projetos e obras (entra) |
| `ptl_alteracoes_cadastro` | `parceiro_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `ptl_avaliacoes` | `parceiro_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `ptl_avisos_embarque` | `parceiro_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `ptl_carrinho_itens` | `produto_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `ptl_carrinhos` | `endereco_entrega_id` | `cad_enderecos` | Comercial, CRM e serviços (entra) |
| `ptl_contas` | `parceiro_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `ptl_devolucoes` | `parceiro_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `ptl_documentos` | `documento_cadastro_id` | `cad_fornecedor_documentos` | Compras e portal do solicitante (entra) |
| `ptl_documentos` | `parceiro_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `ptl_fornecedor_perfis` | `parceiro_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `ptl_mensagens` | `parceiro_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `ptl_notas_enviadas` | `parceiro_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `ptl_ocorrencias` | `parceiro_id` | `parceiros` | Compras e portal do solicitante (entra) |
| `ptl_pedidos` | `transportadora_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `ptl_pre_cadastros` | `parceiro_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `qua_homologacoes` | `fornecedor_id` | `parceiros` | Qualidade (entra) |
| `qua_inspecoes` | `produto_id` | `produtos` | Qualidade (entra) |
| `qua_nao_conformidades` | `cliente_id` | `parceiros` | Qualidade (entra) |
| `qua_nao_conformidades` | `fornecedor_id` | `parceiros` | Qualidade (entra) |
| `qua_nao_conformidades` | `produto_id` | `produtos` | Qualidade (entra) |
| `qua_nc_itens` | `produto_id` | `produtos` | Qualidade (entra) |
| `qua_planos` | `produto_id` | `produtos` | Qualidade (entra) |
| `qua_reclamacoes` | `cliente_id` | `parceiros` | Qualidade (entra) |
| `qua_reclamacoes` | `produto_id` | `produtos` | Qualidade (entra) |
| `regras_fiscais` | `grupo_estoque_id` | `grupos_estoque` | Fiscal (entra) |
| `requisicao_itens` | `produto_id` | `produtos` | Compras e portal do solicitante (entra) |
| `requisicoes` | `natureza_id` | `naturezas_financeiras` | Compras e portal do solicitante (entra) |
| `rh_integracao_folha` | `natureza_id` | `naturezas_financeiras` | RH e folha (entra) |
| `rh_integracao_folha` | `parceiro_fgts_id` | `parceiros` | RH e folha (entra) |
| `rh_integracao_folha` | `parceiro_inss_id` | `parceiros` | RH e folha (entra) |
| `rh_integracao_folha` | `parceiro_irrf_id` | `parceiros` | RH e folha (entra) |
| `rh_integracao_folha` | `parceiro_salarios_id` | `parceiros` | RH e folha (entra) |
| `rh_treinamentos` | `fornecedor_id` | `parceiros` | RH e folha (entra) |
| `saldos_estoque` | `produto_id` | `produtos` | Estoque e logística (entra) |
| `srv_catalogo_componentes` | `produto_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `srv_chamados` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `srv_chamados` | `produto_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `srv_faturamento_itens` | `produto_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `srv_faturamentos` | `condicao_pagamento_id` | `condicoes_pagamento` | Comercial, CRM e serviços (entra) |
| `srv_faturamentos` | `natureza_id` | `naturezas_financeiras` | Comercial, CRM e serviços (entra) |
| `srv_faturamentos` | `tomador_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `srv_garantias` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `srv_garantias` | `produto_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `srv_orcamento_itens` | `produto_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `srv_orcamentos` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `srv_ordens` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `srv_os_materiais` | `produto_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `srv_os_materiais` | `substitui_produto_id` | `produtos` | Comercial, CRM e serviços (entra) |
| `srv_pesquisas_satisfacao` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `srv_sla_politicas` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `srv_visitas` | `cliente_id` | `parceiros` | Comercial, CRM e serviços (entra) |
| `tes_aplicacoes` | `instituicao_id` | `parceiros` | Financeiro, tesouraria e cobrança (entra) |
| `tes_contratos_cambio` | `banco_id` | `parceiros` | Financeiro, tesouraria e cobrança (entra) |
| `tes_garantias` | `parceiro_id` | `parceiros` | Financeiro, tesouraria e cobrança (entra) |
| `tes_operacoes_recebiveis` | `contraparte_id` | `parceiros` | Financeiro, tesouraria e cobrança (entra) |
| `tes_reguas` | `grupo_parceiro_id` | `grupos_parceiro` | Financeiro, tesouraria e cobrança (entra) |
| `tipos_movimento` | `natureza_id` | `naturezas_financeiras` | Movimentos (pedidos e notas de venda e compra) (entra) |
| `titulo_complementos` | `vendedor_id` | `vendedores` | Financeiro, tesouraria e cobrança (entra) |
| `titulos` | `natureza_id` | `naturezas_financeiras` | Financeiro, tesouraria e cobrança (entra) |
| `titulos` | `parceiro_id` | `parceiros` | Financeiro, tesouraria e cobrança (entra) |
| `wkf_instancias` | `natureza_id` | `naturezas_financeiras` | Workflow e aprovações (entra) |
| `wkf_niveis_alcada` | `natureza_id` | `naturezas_financeiras` | Workflow e aprovações (entra) |

## Dicionário das tabelas

### cad_aliases_parceiro

Cad aliases parceiro

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `principal_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Principal → parceiros.id |
| `alias_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Alias → parceiros.id |
| `nome` | VARCHAR(150) | sim |  |  | Nome |
| `documento` | VARCHAR(14) | sim |  |  | Documento |
| `proposta_id` | INTEGER | não |  |  | Proposta |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### cad_avaliacoes_qualidade

Cad avaliacoes qualidade

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `regra_id` | INTEGER | sim | FK → `cad_regras_qualidade.id` · índice |  | Regra → cad_regras_qualidade.id |
| `executada_em` | DATETIME | sim |  |  | Executada em |
| `total` | INTEGER | sim |  |  | Total |
| `falhas` | INTEGER | sim |  |  | Falhas |
| `amostra` | JSON | sim |  | list | Amostra |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |

### cad_bloqueios_credito

Bloqueio manual com motivo e período; o desbloqueio fica registrado.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `motivo` | VARCHAR(300) | sim |  |  | Motivo |
| `inicio` | DATE | sim |  |  | Início |
| `fim` | DATE | não |  |  | Fim |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `desbloqueado_por` | INTEGER | não | FK → `usuarios.id` |  | Desbloqueado por → usuarios.id |
| `desbloqueado_em` | DATETIME | não |  |  | Desbloqueado em |

### cad_casos

Cad casos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `entidade` | VARCHAR(8) | sim |  |  | Entidade |
| `origem` | VARCHAR(12) | sim |  | MANUAL | Origem. MANUAL / PORTAL / INTEGRACAO / IMPORTACAO |
| `dados` | JSON | sim |  | dict | Dados |
| `estado` | VARCHAR(14) | sim |  | RECEBIDO | Situação no fluxo |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `verificacao` | JSON | não |  |  | Verificacao |
| `decisao_conciliacao` | TEXT | não |  |  | Decisao conciliacao |
| `registro_id` | INTEGER | não |  |  | Registro |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `homologado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Homologado por → usuarios.id |
| `publicado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Publicado por → usuarios.id |
| `motivo` | TEXT | não |  |  | Motivo |
| `historico` | JSON | sim |  | list | Histórico |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |
| `versao` | INTEGER | sim |  | 1 | Versão |

### cad_classificacao_uf

Cad classificacao uf

Únicas em conjunto: (classificacao_id, uf_origem, uf_destino)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `classificacao_id` | INTEGER | sim | FK → `cad_classificacoes_fiscais.id` (ao excluir: CASCADE) · índice |  | Classificacao → cad_classificacoes_fiscais.id |
| `uf_origem` | VARCHAR(2) | sim |  |  | Uf origem |
| `uf_destino` | VARCHAR(2) | sim |  |  | Uf destino |
| `aliquota_icms` | NUMERIC(7, 4) | sim |  |  | Alíquota icms |
| `mva` | NUMERIC(7, 4) | não |  |  | Mva |
| `fcp` | NUMERIC(7, 4) | não |  |  | Fcp |
| `excecao` | VARCHAR(200) | não |  |  | Excecao |

### cad_classificacoes_fiscais

NCM com descrição, CEST, CFOP sugeridos, benefício e vigência; uma por NCM em cada período.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(20) | sim | UK |  | Código |
| `ncm` | VARCHAR(8) | sim | · índice |  | Ncm |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `cest` | VARCHAR(7) | não |  |  | Cest |
| `regime` | VARCHAR(10) | sim |  | TODOS | Regime. TODOS / NORMAL / SIMPLES |
| `operacao` | VARCHAR(8) | sim |  | AMBAS | Operação. AMBAS / ENTRADA / SAIDA |
| `cfop_interno` | VARCHAR(4) | não |  |  | Cfop interno |
| `cfop_interestadual` | VARCHAR(4) | não |  |  | Cfop interestadual |
| `beneficio_fiscal` | VARCHAR(10) | não |  |  | Beneficio fiscal. cBenef |
| `natureza_economica` | VARCHAR(60) | não |  |  | Natureza economica |
| `tipo_documento` | VARCHAR(10) | não |  |  | Tipo documento. NFE / NFCE / NFSE |
| `aliquota_ipi` | NUMERIC(7, 4) | não |  |  | Alíquota ipi |
| `vigencia_inicio` | DATE | sim |  |  | Vigência início |
| `vigencia_fim` | DATE | não |  |  | Vigência fim |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cad_cliente_perfil

Cad cliente perfil

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `parceiro_id` | INTEGER | sim | FK UK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `vendedor_id` | INTEGER | não | FK → `vendedores.id` |  | Vendedor (vendedores.id) |
| `tabela_preco_id` | INTEGER | não |  |  | Tabela preço. tabela de preços de vendas (movimentos) |
| `condicao_id` | INTEGER | não | FK → `condicoes_pagamento.id` |  | Condição → condicoes_pagamento.id |
| `canal` | VARCHAR(30) | não |  |  | Canal. LOJA / ARQUITETO / CONSTRUTORA / ONLINE / ... |
| `segmento` | VARCHAR(60) | não |  |  | Segmento |
| `observacao` | TEXT | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cad_colecoes

Cad colecoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim | UK |  | Código |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `marca_id` | INTEGER | não | FK → `cad_marcas.id` |  | Marca → cad_marcas.id |
| `lancamento` | DATE | não |  |  | Lancamento |
| `descontinuacao` | DATE | não |  |  | Descontinuacao |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cad_conflitos_dados

Cad conflitos dados

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `entidade` | VARCHAR(8) | sim |  |  | Entidade |
| `registro_id` | INTEGER | sim | · índice |  | Registro |
| `campo` | VARCHAR(40) | sim |  |  | Campo |
| `valor_atual` | TEXT | não |  |  | Valor atual |
| `valor_recebido` | TEXT | não |  |  | Valor recebido |
| `origem` | VARCHAR(60) | sim |  |  | Origem |
| `estado` | VARCHAR(10) | sim |  | PENDENTE | Situação no fluxo. PENDENTE / MANTIDO / ACEITO / SUPERADO |
| `decidido_por_id` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `justificativa` | TEXT | não |  |  | Justificativa |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### cad_contatos

Cad contatos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `papel` | VARCHAR(14) | sim |  | COMERCIAL | Papel |
| `cargo` | VARCHAR(80) | não |  |  | Cargo. COMERCIAL / FINANCEIRO / FISCAL / COBRANCA / ENTREGA / COMPRAS / DIRETORIA |
| `email` | VARCHAR(160) | não |  |  | E-mail |
| `telefone` | VARCHAR(30) | não |  |  | Telefone |
| `principal` | BOOLEAN | sim |  | False | Principal |
| `inicio_vigencia` | DATE | não |  |  | Início vigência |
| `fim_vigencia` | DATE | não |  |  | Fim vigência |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cad_conversoes_unidade

origem × fator = destino.

Únicas em conjunto: (origem, destino, produto_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `origem` | VARCHAR(6) | sim |  |  | Origem |
| `destino` | VARCHAR(6) | sim |  |  | Destino |
| `fator` | NUMERIC(18, 8) | sim |  |  | Fator |
| `produto_id` | INTEGER | não | FK → `produtos.id` · índice |  | Produto (produtos.id) |

### cad_enderecos

Cad enderecos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `tipo` | VARCHAR(12) | sim |  | ENTREGA | Tipo. ENTREGA / COBRANCA / FATURAMENTO / RETIRADA / OBRA |
| `descricao` | VARCHAR(80) | não |  |  | Descrição |
| `cep` | VARCHAR(8) | não |  |  | Cep |
| `logradouro` | VARCHAR(150) | sim |  |  | Logradouro |
| `numero` | VARCHAR(20) | não |  |  | Número |
| `complemento` | VARCHAR(80) | não |  |  | Complemento |
| `bairro` | VARCHAR(80) | não |  |  | Bairro |
| `cidade` | VARCHAR(80) | sim |  |  | Cidade |
| `uf` | VARCHAR(2) | sim |  |  | UF |
| `codigo_ibge` | VARCHAR(7) | não |  |  | Código ibge |
| `principal` | BOOLEAN | sim |  | False | Principal |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cad_falsos_positivos

Cad falsos positivos

Únicas em conjunto: (a_id, b_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `a_id` | INTEGER | sim | FK → `parceiros.id` |  | A → parceiros.id |
| `b_id` | INTEGER | sim | FK → `parceiros.id` |  | B → parceiros.id |
| `motivo` | TEXT | sim |  |  | Motivo |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### cad_familias

Árvore família → grupo → subgrupo → linha.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim | UK |  | Código |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `nivel` | VARCHAR(8) | sim |  | FAMILIA | Nivel. FAMILIA / GRUPO / SUBGRUPO / LINHA |
| `pai_id` | INTEGER | não | FK → `cad_familias.id` |  | Pai → cad_familias.id |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cad_fornecedor_avaliacoes

Cad fornecedor avaliacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `data` | DATE | sim |  |  | Data |
| `qualidade` | INTEGER | sim |  |  | Qualidade. notas de 1 a 5 |
| `prazo` | INTEGER | sim |  |  | Prazo |
| `preco` | INTEGER | sim |  |  | Preço |
| `atendimento` | INTEGER | sim |  |  | Atendimento |
| `nota` | NUMERIC(4, 2) | sim |  |  | Nota |
| `comentario` | VARCHAR(500) | não |  |  | Comentario |
| `avaliador_id` | INTEGER | não | FK → `usuarios.id` |  | Avaliador → usuarios.id |

### cad_fornecedor_documentos

Cad fornecedor documentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `tipo` | VARCHAR(20) | sim |  |  | Tipo |
| `numero` | VARCHAR(60) | não |  |  | Número. CND_FEDERAL / FGTS / TRABALHISTA / ESTADUAL / MUNICIPAL / CONTRATO_SOCIAL / ALVARA / OUTRO |
| `emissao` | DATE | não |  |  | Emissão |
| `validade` | DATE | não |  |  | Validade |
| `obrigatorio` | BOOLEAN | sim |  | True | Obrigatorio |
| `arquivo_nome` | VARCHAR(150) | não |  |  | Arquivo nome |
| `arquivo_tipo` | VARCHAR(80) | não |  |  | Arquivo tipo |
| `arquivo` | BLOB | não |  |  | Arquivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cad_fornecedor_homologacao

Cad fornecedor homologacao

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `parceiro_id` | INTEGER | sim | FK UK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `categoria` | VARCHAR(60) | não |  |  | Categoria. categoria de fornecimento |
| `situacao` | VARCHAR(16) | sim |  | EM_HOMOLOGACAO | Situação |
| `risco_compliance` | VARCHAR(6) | sim |  | MEDIO | Risco compliance. BAIXO / MEDIO / ALTO |
| `bloqueio_compra` | BOOLEAN | sim |  | False | Bloqueio compra |
| `bloqueio_pagamento` | BOOLEAN | sim |  | False | Bloqueio pagamento |
| `motivo_bloqueio` | VARCHAR(300) | não |  |  | Motivo bloqueio |
| `moeda` | VARCHAR(3) | sim |  | BRL | Moeda |
| `condicao_id` | INTEGER | não | FK → `condicoes_pagamento.id` |  | Condição → condicoes_pagamento.id. prazo de pagamento |
| `homologado_em` | DATE | não |  |  | Homologado em |
| `homologado_por` | INTEGER | não | FK → `usuarios.id` |  | Homologado por → usuarios.id |
| `validade` | DATE | não |  |  | Validade. revisão periódica da homologação |
| `observacao` | TEXT | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cad_homologacoes_registro

Registro mestre homologado:

Únicas em conjunto: (entidade, registro_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `entidade` | VARCHAR(8) | sim |  |  | Entidade |
| `registro_id` | INTEGER | sim | · índice |  | Registro |
| `homologado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Homologado por → usuarios.id |
| `homologado_em` | DATETIME | sim |  |  | Homologado em |
| `origem` | VARCHAR(20) | sim |  |  | Origem. CAIXA_ENTRADA / SANEAMENTO / CADASTRO_360 |

### cad_limites_condicao

Limite do cliente para vendas numa condição de pagamento (além do limite geral do parceiro).

Únicas em conjunto: (parceiro_id, condicao_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `condicao_id` | INTEGER | sim | FK → `condicoes_pagamento.id` |  | Condição → condicoes_pagamento.id |
| `limite` | NUMERIC(15, 2) | sim |  |  | Limite |

### cad_limites_grupo

Limite consolidado do grupo de clientes (todas as empresas do mesmo grupo somadas).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `grupo_id` | INTEGER | sim | FK UK → `grupos_parceiro.id` |  | Grupo → grupos_parceiro.id |
| `limite` | NUMERIC(15, 2) | sim |  |  | Limite |

### cad_marcas

Cad marcas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim | UK |  | Código |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `fabricante_id` | INTEGER | não | FK → `parceiros.id` |  | Fabricante → parceiros.id |
| `pais_origem` | VARCHAR(40) | não |  |  | Pais origem |
| `situacao` | VARCHAR(8) | sim |  | ATIVA | Situação. ATIVA / INATIVA |
| `imagem_nome` | VARCHAR(150) | não |  |  | Imagem nome |
| `imagem_tipo` | VARCHAR(80) | não |  |  | Imagem tipo |
| `imagem` | BLOB | não |  |  | Imagem |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cad_parametros_credito

Regras de bloqueio automático aplicadas a todos os clientes (uma linha).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `bloquear_com_vencido_dias` | INTEGER | não |  |  | Bloquear com vencido dias. vale quando o parceiro não tem tolerância própria |
| `bloquear_risco_alto` | BOOLEAN | sim |  | False | Bloquear risco alto |
| `exigir_limite` | BOOLEAN | sim |  | False | Exigir limite. venda a prazo sem limite cadastrado é recusada |

### cad_produto_atributos

Linha da ficha técnica:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `produto_id` | INTEGER | sim | FK → `produtos.id` (ao excluir: CASCADE) · índice |  | Produto (produtos.id) |
| `grupo` | VARCHAR(60) | não |  |  | Grupo |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `valor` | VARCHAR(200) | sim |  |  | Valor |
| `unidade` | VARCHAR(20) | não |  |  | Unidade |
| `ordem` | INTEGER | sim |  | 0 | Ordem |

### cad_produto_classificacao

Cad produto classificacao

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `produto_id` | INTEGER | sim | FK UK → `produtos.id` |  | Produto (produtos.id) |
| `marca_id` | INTEGER | não | FK → `cad_marcas.id` · índice |  | Marca → cad_marcas.id |
| `familia_id` | INTEGER | não | FK → `cad_familias.id` · índice |  | Familia → cad_familias.id |
| `colecao_id` | INTEGER | não | FK → `cad_colecoes.id` |  | Colecao → cad_colecoes.id |
| `codigo_legado` | VARCHAR(40) | não |  |  | Código legado |
| `vigencia_inicio` | DATE | não |  |  | Vigência início |
| `vigencia_fim` | DATE | não |  |  | Vigência fim |

### cad_produto_complemento

Cad produto complemento

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `produto_id` | INTEGER | sim | FK UK → `produtos.id` |  | Produto (produtos.id) |
| `categoria_atendimento` | VARCHAR(11) | sim |  | ESTOQUE | Categoria atendimento. ESTOQUE/ENCOMENDA/FABRICACAO/SERVICO/MOSTRUARIO |
| `unidade_venda` | VARCHAR(6) | não |  |  | Unidade venda |
| `dimensoes` | JSON | sim |  | dict | Dimensoes. {largura, altura, profundidade, unidade} |
| `volume_m3` | NUMERIC(12, 6) | não |  |  | Volume m3 |
| `acabamento` | VARCHAR(60) | não |  |  | Acabamento |
| `configuravel` | BOOLEAN | sim |  | False | Configuravel |
| `rastreia_lote_tonalidade` | BOOLEAN | sim |  | False | Rastreia lote tonalidade |
| `anexos` | JSON | sim |  | list | Anexos |
| `atualizado_em` | DATETIME | sim |  |  | Data e hora da última alteração |

### cad_produto_imagens

Cad produto imagens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `nome` | VARCHAR(150) | sim |  |  | Nome |
| `tipo` | VARCHAR(80) | sim |  |  | Tipo |
| `conteudo` | BLOB | sim |  |  | Conteudo |
| `principal` | BOOLEAN | sim |  | False | Principal |
| `criada_em` | DATETIME | sim |  | now | Criada em |

### cad_produto_variantes

SKU que é variação de um produto modelo (cor, tamanho, voltagem):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `produto_pai_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto pai → produtos.id |
| `produto_id` | INTEGER | sim | FK UK → `produtos.id` |  | Produto (produtos.id) |
| `atributos` | VARCHAR(500) | sim |  |  | Atributos. JSON {"cor": "azul", "voltagem": "220V"} |

### cad_propostas_saneamento

Cad propostas saneamento

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `tipo` | VARCHAR(20) | sim |  |  | Tipo. ALTERACAO / VINCULO_EXTERNO / INATIVAR_DUPLICADO |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `principal_id` | INTEGER | não | FK → `parceiros.id` |  | Principal → parceiros.id. para duplicado |
| `sistema_id` | INTEGER | não | FK → `int_sistemas.id` |  | Sistema → int_sistemas.id |
| `id_externo` | VARCHAR(80) | não |  |  | Id externo |
| `documento_externo` | VARCHAR(14) | não |  |  | Documento externo |
| `alteracoes` | JSON | sim |  | dict | Alteracoes. campo: {anterior, novo} |
| `justificativa` | TEXT | sim |  |  | Justificativa |
| `status` | VARCHAR(9) | sim |  | PROPOSTA | Situação. PROPOSTA / APROVADA / RECUSADA |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `decidido_por_id` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `parecer` | TEXT | não |  |  | Parecer |
| `criada_em` | DATETIME | sim |  |  | Criada em |

### cad_regras_qualidade

Cad regras qualidade

Únicas em conjunto: (codigo, versao)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(30) | sim | · índice |  | Código |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `entidade` | VARCHAR(8) | sim |  |  | Entidade |
| `campo` | VARCHAR(40) | sim |  |  | Campo |
| `tipo` | VARCHAR(12) | sim |  |  | Tipo. OBRIGATORIO / REGEX / TAMANHO_MIN / DOMINIO |
| `parametro` | VARCHAR(200) | não |  |  | Parâmetro |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `severidade` | VARCHAR(7) | sim |  | MEDIA | Severidade. BAIXA / MEDIA / ALTA |
| `estado` | VARCHAR(11) | sim |  | RASCUNHO | Situação no fluxo. RASCUNHO / PUBLICADA / SUBSTITUIDA / DESATIVADA |
| `criada_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Criada por → usuarios.id |
| `publicada_por_id` | INTEGER | não | FK → `usuarios.id` |  | Publicada por → usuarios.id |
| `publicada_em` | DATETIME | não |  |  | Publicada em |
| `criada_em` | DATETIME | sim |  |  | Criada em |

### cad_template_ficha_grupo

Cad template ficha grupo

Únicas em conjunto: (grupo_id, nome)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `grupo_id` | INTEGER | sim | FK → `grupos_estoque.id` (ao excluir: CASCADE) · índice |  | Grupo → grupos_estoque.id |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `obrigatorio` | BOOLEAN | sim |  | True | Obrigatorio |
| `unidade` | VARCHAR(20) | não |  |  | Unidade |
| `dominio` | VARCHAR(500) | não |  |  | Dominio. valores permitidos separados por ";"; vazio = livre |

### cad_unidades

Cad unidades

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `sigla` | VARCHAR(6) | sim | UK |  | Sigla |
| `descricao` | VARCHAR(60) | sim |  |  | Descrição |
| `dimensao` | VARCHAR(12) | sim |  | QUANTIDADE | Dimensao |
| `casas_decimais` | INTEGER | sim |  | 0 | Casas decimais. QUANTIDADE / MASSA / VOLUME / COMPRIMENTO / AREA / TEMPO |
| `permite_fracao` | BOOLEAN | sim |  | False | Permite fracao |
| `unidade_tributavel` | VARCHAR(6) | não |  |  | Unidade tributavel. uTrib da NF-e quando difere |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### condicoes_pagamento

Condições pagamento

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` · índice |  | Empresa (coligadas.id). vazio = compartilhado |
| `codigo` | VARCHAR(10) | sim | UK |  | Código |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `dias` | VARCHAR(200) | sim |  | 0 | Dias. ex.: "0" ou "30,60,90" |
| `meio_pagamento` | VARCHAR(2) | sim |  | 15 | Meio pagamento. meio de pagamento da NF-e (tPag): 01 dinheiro, 03 cartão crédito, 04 débito, 15 boleto, 17 PIX, 90 sem pagamento... |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### corp_filial_marcas

Corp filial marcas

Únicas em conjunto: (filial_id, marca_id, vigente_desde)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `marca_id` | INTEGER | sim | FK → `cml_marcas.id` |  | Marca → cml_marcas.id |
| `vigente_desde` | DATE | sim |  |  | Vigente desde |
| `vigente_ate` | DATE | não |  |  | Vigente ate |

### corp_filial_perfil

Corp filial perfil

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK UK → `filiais.id` |  | Filial (filiais.id) |
| `moeda_funcional` | VARCHAR(3) | sim |  | BRL | Moeda funcional |
| `fuso_horario` | VARCHAR(40) | sim |  | America/Manaus | Fuso horario |
| `status_operacao` | VARCHAR(9) | sim |  | ATIVO | Status operação |
| `conta_bancaria_padrao_id` | INTEGER | não | FK → `contas_bancarias.id` |  | Conta bancaria padrao → contas_bancarias.id |
| `atualizado_em` | DATETIME | sim |  |  | Data e hora da última alteração |

### corp_filial_regimes

Corp filial regimes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `crt` | INTEGER | sim |  |  | Crt |
| `regime_pis_cofins` | VARCHAR(15) | sim |  |  | Regime pis cofins |
| `vigente_desde` | DATE | sim |  |  | Vigente desde |
| `vigente_ate` | DATE | não |  |  | Vigente ate |
| `registrado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Registrado por → usuarios.id |

### fin_titulo_bloqueios

Fin título bloqueios

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `titulo_id` | INTEGER | sim | FK → `titulos.id` · índice |  | Título (titulos.id) |
| `motivo` | TEXT | sim |  |  | Motivo |
| `bloqueado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Bloqueado por → usuarios.id |
| `bloqueado_em` | DATETIME | sim |  |  | Bloqueado em |
| `liberado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Liberado por → usuarios.id |
| `liberado_em` | DATETIME | não |  |  | Liberado em |
| `justificativa_liberacao` | TEXT | não |  |  | Justificativa liberacao |

### grupos_estoque

Grupos estoque

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(10) | sim | UK |  | Código |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### grupos_parceiro

Grupos parceiro

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(10) | sim | UK |  | Código |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### naturezas_financeiras

Naturezas financeiras (classificação de receitas e despesas).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` · índice |  | Empresa (coligadas.id). vazio = compartilhado |
| `codigo` | VARCHAR(15) | sim | UK |  | Código |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `tipo` | VARCHAR(7) | sim |  |  | Tipo. RECEITA / DESPESA |
| `conta_contabil_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta contábil → plano_contas.id |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### parceiros

Clientes e fornecedores (cadastro único de pessoas físicas e jurídicas).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` · índice |  | Empresa dona do cadastro (vazio = compartilhado) |
| `tipo_pessoa` | VARCHAR(1) | sim |  |  | Tipo de pessoa: F física, J jurídica |
| `cpf_cnpj` | VARCHAR(14) | sim | UK · índice |  | CPF ou CNPJ (só números) |
| `nome` | VARCHAR(150) | sim | · índice |  | Nome ou razão social |
| `nome_fantasia` | VARCHAR(150) | não |  |  | Nome fantasia |
| `contribuinte_icms` | INTEGER | sim |  | 9 | Contribuinte icms. indIEDest da NF-e: 1 = contribuinte ICMS, 2 = contribuinte isento, 9 = não contribuinte |
| `inscricao_estadual` | VARCHAR(20) | não |  |  | Inscrição estadual |
| `inscricao_suframa` | VARCHAR(9) | não |  |  | Inscrição suframa. inscrição SUFRAMA: habilita a desoneração do ICMS na ZFM / Áreas de Livre Comércio (ISUF da NF-e) |
| `consumidor_final` | BOOLEAN | sim |  | True | Consumidor final |
| `email` | VARCHAR(160) | não |  |  | E-mail |
| `telefone` | VARCHAR(30) | não |  |  | Telefone |
| `cep` | VARCHAR(8) | não |  |  | Cep |
| `logradouro` | VARCHAR(150) | não |  |  | Logradouro |
| `numero` | VARCHAR(20) | não |  |  | Número |
| `complemento` | VARCHAR(80) | não |  |  | Complemento |
| `bairro` | VARCHAR(80) | não |  |  | Bairro |
| `cidade` | VARCHAR(80) | não |  |  | Cidade |
| `uf` | VARCHAR(2) | sim |  |  | UF |
| `codigo_ibge` | VARCHAR(7) | não |  |  | Código ibge |
| `grupo_id` | INTEGER | não | FK → `grupos_parceiro.id` |  | Grupo de parceiro (grupos_parceiro.id) |
| `regiao_id` | INTEGER | não | FK → `regioes.id` |  | Região (regioes.id) |
| `eh_cliente` | BOOLEAN | sim |  | True | É cliente |
| `eh_fornecedor` | BOOLEAN | sim |  | False | É fornecedor |
| `limite_credito` | NUMERIC(15, 2) | sim |  | 0 | Limite de crédito |
| `dias_tolerancia_atraso` | INTEGER | sim |  | 0 | Dias tolerancia atraso. bloqueia vendas a prazo se houver título vencido há mais de N dias (0 = não bloqueia) |
| `bloqueado` | BOOLEAN | sim |  | False | Bloqueado para vendas |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### produtos

Produtos e serviços (código, descrição, unidade, NCM, preço e custo).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` · índice |  | Empresa (coligadas.id). vazio = compartilhado |
| `codigo` | VARCHAR(30) | sim | UK · índice |  | Código do produto |
| `descricao` | VARCHAR(120) | sim | · índice |  | Descrição do produto |
| `tipo` | VARCHAR(10) | sim |  | PRODUTO | PRODUTO ou SERVICO |
| `grupo_id` | INTEGER | não | FK → `grupos_estoque.id` |  | Grupo de estoque (grupos_estoque.id) |
| `unidade` | VARCHAR(6) | sim |  | UN | Unidade de medida |
| `ncm` | VARCHAR(8) | não |  |  | NCM (classificação fiscal) |
| `cest` | VARCHAR(7) | não |  |  | Cest |
| `origem` | INTEGER | sim |  | 0 | Origem. origem da mercadoria (tabela A do CST ICMS): 0 nacional ... 8 nacional com conteúdo de importação > 70% |
| `gtin` | VARCHAR(14) | não |  |  | Gtin |
| `peso_liquido` | NUMERIC(15, 4) | sim |  | 0 | Peso líquido |
| `peso_bruto` | NUMERIC(15, 4) | sim |  | 0 | Peso bruto |
| `preco_venda` | NUMERIC(15, 2) | sim |  | 0 | Preço de venda |
| `custo` | NUMERIC(15, 4) | sim |  | 0 | Último custo de compra |
| `controla_estoque` | BOOLEAN | sim |  | True | Controla estoque |
| `estoque_minimo` | NUMERIC(15, 4) | sim |  | 0 | Estoque mínimo |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `liberado_venda` | BOOLEAN | sim |  | True | Liberado venda |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### produtos_fornecedor

Amarração código do fornecedor x produto (usada na importação de XML de NF-e).

Únicas em conjunto: (parceiro_id, codigo_fornecedor)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `codigo_fornecedor` | VARCHAR(60) | sim |  |  | Código fornecedor |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `fator_conversao` | NUMERIC(15, 6) | sim |  | 1 | Fator conversao |

### regioes

Regioes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(10) | sim | UK |  | Código |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### vendedores

Vendedores.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` · índice |  | Empresa (coligadas.id). vazio = compartilhado |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `email` | VARCHAR(160) | não |  |  | E-mail |
| `comissao_percentual` | NUMERIC(5, 2) | sim |  | 0 | Comissão percentual |
| `desconto_maximo` | NUMERIC(5, 2) | sim |  | 100 | Desconto máximo |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
