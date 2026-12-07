# Empresas e filiais

7 tabelas, 76 colunas, 4 chaves estrangeiras, em 3 diagramas. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#NUCLEO)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`cfg_modulos_filial`](#cfg-modulos-filial) | Cfg modulos filial | 9 |
| [`coligadas`](#coligadas) | Empresas (coligadas): pessoa jurídica que agrupa filiais, plano de contas e acessos. | 8 |
| [`filiais`](#filiais) | Filiais (estabelecimentos com CNPJ próprio) de cada empresa. | 25 |
| [`sequencias_config`](#sequencias-config) | Apresentação da sequência na central de numeração (ERP-0010): | 7 |
| [`sequencias_documento`](#sequencias-documento) | Último número usado por escopo: | 3 |
| [`sequencias_reservas`](#sequencias-reservas) | Faixa reservada (contingência, talão manual, migração): | 9 |
| [`usuarios`](#usuarios) | Usuários | 15 |

## Diagramas de entidades e relacionamentos

O módulo está dividido em grupos: uma tabela central e as que dependem dela. Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário. As ligações com tabelas de fora do grupo vêm listadas abaixo de cada diagrama. Linha `||--o{`: ligação obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

As ligações com `usuarios` (quem criou, aprovou ou é responsável), `coligadas` (empresa) e `filiais` ficam fora dos desenhos, porque quase toda tabela tem; elas aparecem como FK na caixa e no dicionário.

### 1. usuarios e as tabelas que dependem dela

![usuarios e as tabelas que dependem dela](diagramas/nucleo-1.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    usuarios {
        int id PK
        varchar email UK
    }
    cfg_modulos_filial {
        int id PK
        int filial_id FK
        int alterado_por_id FK
    }
    sequencias_reservas {
        int id PK
        int usuario_id FK
    }
    usuarios |o--o{ cfg_modulos_filial : "alterado_por_id"
    usuarios |o--o{ sequencias_reservas : "usuario_id"
```

</details>

### 2. coligadas e as tabelas que dependem dela

![coligadas e as tabelas que dependem dela](diagramas/nucleo-2.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    coligadas {
        int id PK
        int codigo UK
        varchar cnpj UK
    }
    filiais {
        int id PK
        int coligada_id FK
        varchar cnpj UK
    }
    coligadas ||--o{ filiais : "coligada_id"
```

</details>

### 3. Tabelas sem ligação direta entre si: sequencias_config, sequencias_documento

![Tabelas sem ligação direta entre si: sequencias_config, sequencias_documento](diagramas/nucleo-3.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    sequencias_config {
        int id PK
        varchar escopo UK
    }
    sequencias_documento {
        int id PK
        varchar escopo UK
    }
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `acordos` | `filial_id` | `filiais` | Financeiro, tesouraria e cobrança (entra) |
| `adm_configuracao_valores` | `coligada_id` | `coligadas` | Administração técnica (entra) |
| `adm_configuracao_valores` | `filial_id` | `filiais` | Administração técnica (entra) |
| `adm_configuracao_versoes` | `autor_id` | `usuarios` | Administração técnica (entra) |
| `adm_configuracoes` | `responsavel_id` | `usuarios` | Administração técnica (entra) |
| `adm_execucao_tratativas` | `responsavel_id` | `usuarios` | Administração técnica (entra) |
| `adm_feature_alvos` | `coligada_id` | `coligadas` | Administração técnica (entra) |
| `adm_feature_flags` | `responsavel_id` | `usuarios` | Administração técnica (entra) |
| `adm_incidentes_ti` | `responsavel_id` | `usuarios` | Administração técnica (entra) |
| `adm_manutencao` | `alterado_por` | `usuarios` | Administração técnica (entra) |
| `adm_mudancas` | `aprovador_id` | `usuarios` | Administração técnica (entra) |
| `adm_mudancas` | `solicitante_id` | `usuarios` | Administração técnica (entra) |
| `adm_problemas` | `responsavel_id` | `usuarios` | Administração técnica (entra) |
| `adm_releases` | `responsavel_aprovacao_id` | `usuarios` | Administração técnica (entra) |
| `adm_releases` | `solicitante_id` | `usuarios` | Administração técnica (entra) |
| `adm_restauracoes` | `responsavel_id` | `usuarios` | Administração técnica (entra) |
| `adm_suites_teste` | `responsavel_id` | `usuarios` | Administração técnica (entra) |
| `adm_tarefas` | `responsavel_id` | `usuarios` | Administração técnica (entra) |
| `adm_verificacoes_saude` | `usuario_id` | `usuarios` | Administração técnica (entra) |
| `ajustes_apuracao` | `filial_id` | `filiais` | Fiscal (entra) |
| `alcadas_aprovacao` | `aprovador_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `alcadas_aprovacao` | `coligada_id` | `coligadas` | Compras e portal do solicitante (entra) |
| `alcadas_aprovacao` | `substituto_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `apuracoes_fiscais` | `filial_id` | `filiais` | Fiscal (entra) |
| `atlas_anotacoes` | `usuario_id` | `usuarios` | Análise (consultas, cubos e Atlas) (entra) |
| `ban_convenios` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `ban_convenios` | `filial_id` | `filiais` | Financeiro, tesouraria e cobrança (entra) |
| `ban_credenciais` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `ban_eventos_ordem` | `usuario_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `ban_extrato_linhas` | `conciliado_por` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `ban_extratos` | `usuario_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `ban_favorecidos` | `aprovado_por` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `ban_favorecidos` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `ban_lotes` | `aprovado_por` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `ban_lotes` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `ban_lotes` | `criado_por` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `ban_of_agregadores` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `ban_of_conexoes` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `ban_of_conexoes` | `conectado_por` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `ban_of_pagamentos` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `ban_of_pagamentos` | `usuario_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `ban_ordens` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `ban_remessas` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `ban_remessas` | `gerada_por` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `ban_retornos` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `ban_retornos` | `usuario_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `bens` | `filial_id` | `filiais` | Patrimônio (entra) |
| `bi_agendamentos` | `coligada_id` | `coligadas` | BI (entra) |
| `bi_agendamentos` | `criado_por` | `usuarios` | BI (entra) |
| `bi_alerta_notificacoes` | `reconhecido_por` | `usuarios` | BI (entra) |
| `bi_alertas` | `coligada_id` | `coligadas` | BI (entra) |
| `bi_alertas` | `criado_por` | `usuarios` | BI (entra) |
| `bi_alertas` | `escalonar_para_id` | `usuarios` | BI (entra) |
| `bi_anomalias` | `coligada_id` | `coligadas` | BI (entra) |
| `bi_anomalias` | `filial_id` | `filiais` | BI (entra) |
| `bi_anomalias` | `revisado_por` | `usuarios` | BI (entra) |
| `bi_auditorias` | `coligada_id` | `coligadas` | BI (entra) |
| `bi_auditorias` | `executado_por` | `usuarios` | BI (entra) |
| `bi_dashboards` | `coligada_id` | `coligadas` | BI (entra) |
| `bi_dashboards` | `proprietario_id` | `usuarios` | BI (entra) |
| `bi_execucoes` | `coligada_id` | `coligadas` | BI (entra) |
| `bi_execucoes` | `executado_por` | `usuarios` | BI (entra) |
| `bi_inconsistencias` | `tratada_por` | `usuarios` | BI (entra) |
| `bi_indicadores` | `coligada_id` | `coligadas` | BI (entra) |
| `bi_indicadores` | `responsavel_id` | `usuarios` | BI (entra) |
| `bi_previsoes` | `coligada_id` | `coligadas` | BI (entra) |
| `bi_previsoes` | `criado_por` | `usuarios` | BI (entra) |
| `bi_regras_anomalia` | `coligada_id` | `coligadas` | BI (entra) |
| `bi_regras_anomalia` | `responsavel_id` | `usuarios` | BI (entra) |
| `bi_relatorios` | `coligada_id` | `coligadas` | BI (entra) |
| `bi_relatorios` | `proprietario_id` | `usuarios` | BI (entra) |
| `cad_avaliacoes_qualidade` | `usuario_id` | `usuarios` | Cadastros (entra) |
| `cad_bloqueios_credito` | `desbloqueado_por` | `usuarios` | Cadastros (entra) |
| `cad_bloqueios_credito` | `usuario_id` | `usuarios` | Cadastros (entra) |
| `cad_casos` | `coligada_id` | `coligadas` | Cadastros (entra) |
| `cad_casos` | `homologado_por_id` | `usuarios` | Cadastros (entra) |
| `cad_casos` | `publicado_por_id` | `usuarios` | Cadastros (entra) |
| `cad_casos` | `responsavel_id` | `usuarios` | Cadastros (entra) |
| `cad_casos` | `solicitante_id` | `usuarios` | Cadastros (entra) |
| `cad_colecoes` | `coligada_id` | `coligadas` | Cadastros (entra) |
| `cad_conflitos_dados` | `decidido_por_id` | `usuarios` | Cadastros (entra) |
| `cad_falsos_positivos` | `usuario_id` | `usuarios` | Cadastros (entra) |
| `cad_familias` | `coligada_id` | `coligadas` | Cadastros (entra) |
| `cad_fornecedor_avaliacoes` | `avaliador_id` | `usuarios` | Cadastros (entra) |
| `cad_fornecedor_homologacao` | `homologado_por` | `usuarios` | Cadastros (entra) |
| `cad_homologacoes_registro` | `homologado_por_id` | `usuarios` | Cadastros (entra) |
| `cad_marcas` | `coligada_id` | `coligadas` | Cadastros (entra) |
| `cad_propostas_saneamento` | `coligada_id` | `coligadas` | Cadastros (entra) |
| `cad_propostas_saneamento` | `decidido_por_id` | `usuarios` | Cadastros (entra) |
| `cad_propostas_saneamento` | `solicitante_id` | `usuarios` | Cadastros (entra) |
| `cad_regras_qualidade` | `criada_por_id` | `usuarios` | Cadastros (entra) |
| `cad_regras_qualidade` | `publicada_por_id` | `usuarios` | Cadastros (entra) |
| `calculos_depreciacao` | `filial_id` | `filiais` | Patrimônio (entra) |
| `cargos` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `centros_custo` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `certificados_digitais` | `filial_id` | `filiais` | Fiscal (entra) |
| `chat_conversas` | `criada_por_id` | `usuarios` | Workflow e aprovações (entra) |
| `chat_mensagens` | `autor_id` | `usuarios` | Workflow e aprovações (entra) |
| `chat_participantes` | `adicionado_por_id` | `usuarios` | Workflow e aprovações (entra) |
| `chat_participantes` | `usuario_id` | `usuarios` | Workflow e aprovações (entra) |
| `cml_dossies` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `cml_dossies` | `responsavel_comercial_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `cml_eventos` | `usuario_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `cml_formalizacoes` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `cml_formalizacoes` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `cml_formalizacoes` | `liberacao_comercial_por` | `usuarios` | Comercial, CRM e serviços (entra) |
| `cml_formalizacoes` | `liberacao_financeira_por` | `usuarios` | Comercial, CRM e serviços (entra) |
| `cml_formalizacoes` | `margem_aprovada_por` | `usuarios` | Comercial, CRM e serviços (entra) |
| `cml_formalizacoes` | `vendedor_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `cml_lojas` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `cml_lojas` | `responsavel_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `cml_marcas` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `cml_medicoes` | `aprovada_por` | `usuarios` | Comercial, CRM e serviços (entra) |
| `cml_participantes` | `usuario_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `cml_pendencias` | `assumida_por_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `cml_pendencias` | `resolvida_por_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `cml_pendencias` | `responsavel_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `cml_revisoes_tecnicas` | `revisor_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `cmp_aprovacao_votos` | `substituindo_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_aprovacao_votos` | `usuario_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_avaliacoes` | `avaliador_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_avaliacoes` | `coligada_id` | `coligadas` | Compras e portal do solicitante (entra) |
| `cmp_avaliacoes_tecnicas` | `avaliador_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_categorias` | `coligada_id` | `coligadas` | Compras e portal do solicitante (entra) |
| `cmp_categorias` | `comprador_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_ciclos_fornecedor` | `coligada_id` | `coligadas` | Compras e portal do solicitante (entra) |
| `cmp_ciclos_fornecedor` | `responsavel_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_compartilhada_itens` | `filial_id` | `filiais` | Compras e portal do solicitante (entra) |
| `cmp_compartilhada_rateios` | `filial_id` | `filiais` | Compras e portal do solicitante (entra) |
| `cmp_compartilhadas` | `coligada_id` | `coligadas` | Compras e portal do solicitante (entra) |
| `cmp_compartilhadas` | `criado_por` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_compartilhadas` | `filial_compradora_id` | `filiais` | Compras e portal do solicitante (entra) |
| `cmp_contrato_liberacoes` | `usuario_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_contrato_reajustes` | `usuario_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_contratos` | `ativado_por` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_contratos` | `coligada_id` | `coligadas` | Compras e portal do solicitante (entra) |
| `cmp_devolucoes` | `filial_id` | `filiais` | Compras e portal do solicitante (entra) |
| `cmp_devolucoes` | `inspecionado_por` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_devolucoes` | `solicitante_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_divergencias` | `filial_id` | `filiais` | Compras e portal do solicitante (entra) |
| `cmp_divergencias` | `resolvida_por` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_emergenciais` | `aprovador_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_emergenciais` | `filial_id` | `filiais` | Compras e portal do solicitante (entra) |
| `cmp_emergenciais` | `solicitante_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_eventos` | `filial_id` | `filiais` | Compras e portal do solicitante (entra) |
| `cmp_eventos` | `usuario_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_excecoes_fornecedor` | `aprovado_por_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_excecoes_fornecedor` | `solicitante_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_fornecedor_documentos` | `revisado_por_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_homologacoes` | `aprovado_por` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_homologacoes` | `coligada_id` | `coligadas` | Compras e portal do solicitante (entra) |
| `cmp_homologacoes` | `solicitante_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_metas` | `coligada_id` | `coligadas` | Compras e portal do solicitante (entra) |
| `cmp_nc_fornecimento` | `aberta_por_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_nc_fornecimento` | `correcao_verificada_por_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_nc_fornecimento` | `filial_id` | `filiais` | Compras e portal do solicitante (entra) |
| `cmp_negociacoes` | `usuario_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_notas` | `filial_id` | `filiais` | Compras e portal do solicitante (entra) |
| `cmp_notas` | `liberada_por` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_oc_followups` | `escalonado_para` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_oc_followups` | `usuario_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_oc_propostas_data` | `decidido_por_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_oc_revisoes` | `usuario_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_parametros_v10` | `coligada_id` | `coligadas` | Compras e portal do solicitante (entra) |
| `cmp_planos_melhoria` | `validado_por_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_qualificacoes` | `aprovado_compras_por_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_qualificacoes` | `aprovado_qualidade_por_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_recebimentos` | `conferente_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_recebimentos` | `filial_id` | `filiais` | Compras e portal do solicitante (entra) |
| `cmp_recebimentos_provisorios_v10` | `criado_por` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_regras_scorecard` | `coligada_id` | `coligadas` | Compras e portal do solicitante (entra) |
| `cmp_rfq_envelopes` | `aberto_por_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_rfq_versoes_v10` | `usuario_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_rfqs` | `adjudicada_por` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_rfqs` | `comprador_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_rfqs` | `filial_id` | `filiais` | Compras e portal do solicitante (entra) |
| `cmp_savings` | `comprador_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_savings` | `filial_id` | `filiais` | Compras e portal do solicitante (entra) |
| `cmp_savings` | `validado_por` | `usuarios` | Compras e portal do solicitante (entra) |
| `cmp_scorecards` | `publicado_por_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `cob_adquirentes` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `cob_boletos` | `usuario_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `cob_convenios` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `cob_convenios` | `filial_id` | `filiais` | Financeiro, tesouraria e cobrança (entra) |
| `cob_pix` | `usuario_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `cob_remessas` | `usuario_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `cob_retornos` | `usuario_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `cob_vendas_cartao` | `filial_id` | `filiais` | Financeiro, tesouraria e cobrança (entra) |
| `cob_vendas_cartao` | `usuario_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `condicoes_pagamento` | `coligada_id` | `coligadas` | Cadastros (entra) |
| `consultas_sql` | `coligada_id` | `coligadas` | Análise (consultas, cubos e Atlas) (entra) |
| `contas_bancarias` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `contas_bancarias` | `filial_id` | `filiais` | Financeiro, tesouraria e cobrança (entra) |
| `corp_cotacoes` | `usuario_id` | `usuarios` | Administração corporativa (entra) |
| `corp_datas_especiais` | `filial_id` | `filiais` | Administração corporativa (entra) |
| `corp_expedientes` | `filial_id` | `filiais` | Administração corporativa (entra) |
| `corp_filial_marcas` | `filial_id` | `filiais` | Cadastros (entra) |
| `corp_filial_perfil` | `filial_id` | `filiais` | Cadastros (entra) |
| `corp_filial_regimes` | `filial_id` | `filiais` | Cadastros (entra) |
| `corp_filial_regimes` | `registrado_por_id` | `usuarios` | Cadastros (entra) |
| `corp_grupo_integrantes` | `coligada_id` | `coligadas` | Administração corporativa (entra) |
| `corp_grupos` | `controladora_id` | `coligadas` | Administração corporativa (entra) |
| `corp_organograma` | `chefe_id` | `usuarios` | Administração corporativa (entra) |
| `corp_organograma` | `coligada_id` | `coligadas` | Administração corporativa (entra) |
| `corp_organograma` | `filial_id` | `filiais` | Administração corporativa (entra) |
| `corp_organograma` | `substituto_id` | `usuarios` | Administração corporativa (entra) |
| `corp_organograma_versoes` | `coligada_id` | `coligadas` | Administração corporativa (entra) |
| `corp_organograma_versoes` | `publicada_por_id` | `usuarios` | Administração corporativa (entra) |
| `corp_politica_ciencias` | `usuario_id` | `usuarios` | Administração corporativa (entra) |
| `corp_politica_versoes` | `aprovador_id` | `usuarios` | Administração corporativa (entra) |
| `corp_politica_versoes` | `autor_id` | `usuarios` | Administração corporativa (entra) |
| `corp_politica_visualizacoes` | `usuario_id` | `usuarios` | Administração corporativa (entra) |
| `corp_politicas` | `aprovador_id` | `usuarios` | Administração corporativa (entra) |
| `corp_propostas_org` | `aprovador_id` | `usuarios` | Administração corporativa (entra) |
| `corp_propostas_org` | `coligada_id` | `coligadas` | Administração corporativa (entra) |
| `corp_propostas_org` | `solicitante_id` | `usuarios` | Administração corporativa (entra) |
| `corp_unidade_empresas` | `coligada_id` | `coligadas` | Administração corporativa (entra) |
| `crm_alcadas_desconto` | `aprovador_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `crm_alcadas_desconto` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_atividades` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_atividades` | `usuario_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `crm_canais` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_cargas` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `crm_carteiras` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_catalogos` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_comissao_pagamentos` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_comissao_pagamentos` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `crm_comissao_pagamentos` | `usuario_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `crm_comissoes` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_comissoes` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `crm_contrato_reajustes` | `usuario_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `crm_contratos` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_contratos` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `crm_equipes` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_equipes` | `gerente_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `crm_estagios` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_eventos` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_eventos` | `usuario_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `crm_faturamentos` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `crm_faturamentos` | `usuario_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `crm_fichas_arquiteto` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_garantias_item` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_leads` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_leads` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `crm_metas` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_oportunidades` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_oportunidades` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `crm_orcamentos` | `aprovado_por` | `usuarios` | Comercial, CRM e serviços (entra) |
| `crm_orcamentos` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_orcamentos` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `crm_pedidos_b2b` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `crm_politicas_desconto` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_politicas_garantia` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_reservas` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_reservas` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `crm_separacoes` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `crm_simulacoes` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `crm_simulacoes` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `crm_simulacoes` | `usuario_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `crm_trocas` | `aprovado_por` | `usuarios` | Comercial, CRM e serviços (entra) |
| `crm_trocas` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `ctb_conciliacoes` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `ctb_conciliacoes` | `usuario_id` | `usuarios` | Contábil e controladoria (entra) |
| `ctb_contratos_receita` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `ctb_contratos_receita` | `filial_id` | `filiais` | Contábil e controladoria (entra) |
| `ctb_dimensoes` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `ctb_eliminacoes` | `usuario_id` | `usuarios` | Contábil e controladoria (entra) |
| `ctb_espelhos_consolidacao` | `coligada_credora_id` | `coligadas` | Contábil e controladoria (entra) |
| `ctb_espelhos_consolidacao` | `coligada_devedora_id` | `coligadas` | Contábil e controladoria (entra) |
| `ctb_eventos_baixa` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `ctb_lote_itens` | `filial_id` | `filiais` | Contábil e controladoria (entra) |
| `ctb_lotes` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `ctb_lotes` | `conferido_por` | `usuarios` | Contábil e controladoria (entra) |
| `ctb_lotes` | `criado_por` | `usuarios` | Contábil e controladoria (entra) |
| `ctb_lotes` | `efetivado_por` | `usuarios` | Contábil e controladoria (entra) |
| `ctb_programacoes_competencia` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `ctb_programacoes_competencia` | `filial_id` | `filiais` | Contábil e controladoria (entra) |
| `ctb_reaberturas` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `ctb_reaberturas` | `usuario_id` | `usuarios` | Contábil e controladoria (entra) |
| `ctb_tarefas_fechamento` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `ctb_tarefas_fechamento` | `concluida_por_id` | `usuarios` | Contábil e controladoria (entra) |
| `ctb_tarefas_fechamento` | `responsavel_id` | `usuarios` | Contábil e controladoria (entra) |
| `ctl_capex` | `aprovador_id` | `usuarios` | Contábil e controladoria (entra) |
| `ctl_capex` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `ctl_indicadores` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `ctl_propostas` | `decisor_id` | `usuarios` | Contábil e controladoria (entra) |
| `ctl_propostas` | `solicitante_id` | `usuarios` | Contábil e controladoria (entra) |
| `ctl_regras_rateio` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `ctl_remanejamentos` | `decisor_id` | `usuarios` | Contábil e controladoria (entra) |
| `ctl_remanejamentos` | `solicitante_id` | `usuarios` | Contábil e controladoria (entra) |
| `ctl_versoes` | `aprovado_por` | `usuarios` | Contábil e controladoria (entra) |
| `ctl_versoes` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `ctr_aditivos` | `aprovado_por` | `usuarios` | Contratos e jurídico (entra) |
| `ctr_alertas` | `coligada_id` | `coligadas` | Contratos e jurídico (entra) |
| `ctr_alertas` | `destinatario_id` | `usuarios` | Contratos e jurídico (entra) |
| `ctr_aprovacoes` | `usuario_id` | `usuarios` | Contratos e jurídico (entra) |
| `ctr_clausulas_modelo` | `coligada_id` | `coligadas` | Contratos e jurídico (entra) |
| `ctr_contratos` | `coligada_id` | `coligadas` | Contratos e jurídico (entra) |
| `ctr_contratos` | `filial_id` | `filiais` | Contratos e jurídico (entra) |
| `ctr_contratos` | `gestor_id` | `usuarios` | Contratos e jurídico (entra) |
| `ctr_contratos` | `responsavel_juridico_id` | `usuarios` | Contratos e jurídico (entra) |
| `ctr_eventos` | `usuario_id` | `usuarios` | Contratos e jurídico (entra) |
| `ctr_medicoes` | `aceite_gestor_id` | `usuarios` | Contratos e jurídico (entra) |
| `ctr_obrigacoes` | `responsavel_id` | `usuarios` | Contratos e jurídico (entra) |
| `ctr_reajustes` | `autorizado_por` | `usuarios` | Contratos e jurídico (entra) |
| `ctr_renovacoes` | `decidido_por` | `usuarios` | Contratos e jurídico (entra) |
| `ctr_rescisoes` | `aprovado_por` | `usuarios` | Contratos e jurídico (entra) |
| `ctr_versoes` | `usuario_id` | `usuarios` | Contratos e jurídico (entra) |
| `cubo_visoes` | `coligada_id` | `coligadas` | Análise (consultas, cubos e Atlas) (entra) |
| `cubo_visoes` | `usuario_id` | `usuarios` | Análise (consultas, cubos e Atlas) (entra) |
| `departamentos` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `doc_acessos` | `usuario_id` | `usuarios` | Documentos (entra) |
| `doc_ciencias` | `usuario_id` | `usuarios` | Documentos (entra) |
| `doc_classes` | `coligada_id` | `coligadas` | Documentos (entra) |
| `doc_descartes` | `aprovador_id` | `usuarios` | Documentos (entra) |
| `doc_descartes` | `coligada_id` | `coligadas` | Documentos (entra) |
| `doc_descartes` | `solicitante_id` | `usuarios` | Documentos (entra) |
| `doc_documento_classes` | `vinculado_por` | `usuarios` | Documentos (entra) |
| `doc_documentos` | `coligada_id` | `coligadas` | Documentos (entra) |
| `doc_documentos` | `descarte_solicitado_por` | `usuarios` | Documentos (entra) |
| `doc_documentos` | `filial_id` | `filiais` | Documentos (entra) |
| `doc_documentos` | `proprietario_id` | `usuarios` | Documentos (entra) |
| `doc_envelopes` | `coligada_id` | `coligadas` | Documentos (entra) |
| `doc_envelopes` | `criado_por` | `usuarios` | Documentos (entra) |
| `doc_envelopes` | `filial_id` | `filiais` | Documentos (entra) |
| `doc_eventos` | `usuario_id` | `usuarios` | Documentos (entra) |
| `doc_geracoes` | `coligada_id` | `coligadas` | Documentos (entra) |
| `doc_geracoes` | `filial_id` | `filiais` | Documentos (entra) |
| `doc_geracoes` | `responsavel_id` | `usuarios` | Documentos (entra) |
| `doc_modelo_revisoes` | `aprovado_por` | `usuarios` | Documentos (entra) |
| `doc_modelos` | `aprovado_por` | `usuarios` | Documentos (entra) |
| `doc_modelos` | `coligada_id` | `coligadas` | Documentos (entra) |
| `doc_modelos` | `criado_por` | `usuarios` | Documentos (entra) |
| `doc_modelos` | `enviado_por` | `usuarios` | Documentos (entra) |
| `doc_regras_classificacao` | `coligada_id` | `coligadas` | Documentos (entra) |
| `doc_signatarios` | `usuario_id` | `usuarios` | Documentos (entra) |
| `doc_trilha` | `coligada_id` | `coligadas` | Documentos (entra) |
| `doc_trilha` | `usuario_id` | `usuarios` | Documentos (entra) |
| `doc_versoes` | `aprovado_por` | `usuarios` | Documentos (entra) |
| `doc_versoes` | `editor_id` | `usuarios` | Documentos (entra) |
| `doc_vinculos` | `coligada_id` | `coligadas` | Documentos (entra) |
| `doc_vinculos` | `criado_por` | `usuarios` | Documentos (entra) |
| `eng_alteracoes` | `estado_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_alteracoes` | `responsavel_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_ambientes` | `alterado_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_apontamentos` | `registrado_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_apontamentos` | `responsavel_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_apontamentos` | `tratado_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_briefings` | `aprovado_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_briefings` | `criado_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_checklist_itens` | `coligada_id` | `coligadas` | Engenharia (projetos executivos e obras) (entra) |
| `eng_configuracoes` | `atualizado_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_configuracoes` | `coligada_id` | `coligadas` | Engenharia (projetos executivos e obras) (entra) |
| `eng_contratos` | `atualizado_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_contratos` | `coligada_id` | `coligadas` | Engenharia (projetos executivos e obras) (entra) |
| `eng_contratos` | `consultor_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_contratos` | `criado_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_desenvolvimentos` | `aceite_registrado_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_desenvolvimentos` | `liberado_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_desenvolvimentos` | `projetista_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_desvios` | `criado_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_desvios` | `responsavel_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_documentos` | `enviado_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_documentos` | `validado_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_envios_offline` | `usuario_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_eventos` | `usuario_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_execucoes` | `conferente_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_liberacoes` | `decisao_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_liberacoes` | `solicitante_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_passagens` | `decisao_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_passagens` | `realizada_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_passagens` | `solicitante_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_pendencias_tecnicas` | `registrada_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_pendencias_tecnicas` | `resolvida_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_projetistas` | `coligada_id` | `coligadas` | Engenharia (projetos executivos e obras) (entra) |
| `eng_reaberturas` | `reaberto_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_reagendamentos` | `conferente_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_reagendamentos` | `decidido_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_reagendamentos` | `proposto_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_revisoes` | `autor_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_revisoes` | `revisor_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_solicitacoes` | `conferente_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_solicitacoes` | `confirmada_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_solicitacoes` | `decisao_por_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_solicitacoes` | `solicitante_id` | `usuarios` | Engenharia (projetos executivos e obras) (entra) |
| `eng_tipos_eletro` | `coligada_id` | `coligadas` | Engenharia (projetos executivos e obras) (entra) |
| `ent_comentarios` | `usuario_id` | `usuarios` | Entregas por setor (entra) |
| `ent_configuracao` | `coligada_id` | `coligadas` | Entregas por setor (entra) |
| `ent_historico` | `usuario_id` | `usuarios` | Entregas por setor (entra) |
| `ent_pedidos` | `aprovador_id` | `usuarios` | Entregas por setor (entra) |
| `ent_pedidos` | `coligada_id` | `coligadas` | Entregas por setor (entra) |
| `ent_pedidos` | `filial_id` | `filiais` | Entregas por setor (entra) |
| `ent_pedidos` | `gestor_id` | `usuarios` | Entregas por setor (entra) |
| `ent_pedidos` | `responsavel_id` | `usuarios` | Entregas por setor (entra) |
| `ent_pedidos` | `solicitante_id` | `usuarios` | Entregas por setor (entra) |
| `ent_pedidos` | `triador_id` | `usuarios` | Entregas por setor (entra) |
| `ent_tipos` | `coligada_id` | `coligadas` | Entregas por setor (entra) |
| `est_agenda_doca_v10` | `criado_por` | `usuarios` | Estoque e logística (entra) |
| `est_agenda_doca_v10` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_ajustes` | `aprovador_id` | `usuarios` | Estoque e logística (entra) |
| `est_ajustes` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_ajustes` | `solicitante_id` | `usuarios` | Estoque e logística (entra) |
| `est_amostras_v10` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_conferencia_bipagens_v10` | `operador_id` | `usuarios` | Estoque e logística (entra) |
| `est_conferencia_contagens` | `operador_id` | `usuarios` | Estoque e logística (entra) |
| `est_conferencias` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_conferencias` | `responsavel_id` | `usuarios` | Estoque e logística (entra) |
| `est_consignacao_config` | `coligada_id` | `coligadas` | Estoque e logística (entra) |
| `est_consignacao_eventos` | `usuario_id` | `usuarios` | Estoque e logística (entra) |
| `est_consignacoes` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_entrada_prevista_volumes_v10` | `recebido_por` | `usuarios` | Estoque e logística (entra) |
| `est_entradas` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_entradas` | `usuario_id` | `usuarios` | Estoque e logística (entra) |
| `est_entradas_previstas_v10` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_eventos` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_eventos` | `usuario_id` | `usuarios` | Estoque e logística (entra) |
| `est_eventos_serie` | `usuario_id` | `usuarios` | Estoque e logística (entra) |
| `est_expedicao_ocorrencias` | `usuario_id` | `usuarios` | Estoque e logística (entra) |
| `est_expedicoes` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_inspecoes` | `decidido_por` | `usuarios` | Estoque e logística (entra) |
| `est_inspecoes` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_inspecoes` | `responsavel_id` | `usuarios` | Estoque e logística (entra) |
| `est_inspecoes_retorno` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_inspecoes_retorno` | `inspetor_id` | `usuarios` | Estoque e logística (entra) |
| `est_inventario_ciclico_v10` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_inventario_itens` | `operador_1_id` | `usuarios` | Estoque e logística (entra) |
| `est_inventario_itens` | `operador_2_id` | `usuarios` | Estoque e logística (entra) |
| `est_inventarios` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_inventarios` | `responsavel_id` | `usuarios` | Estoque e logística (entra) |
| `est_lotes` | `coligada_id` | `coligadas` | Estoque e logística (entra) |
| `est_onda_tarefas_v10` | `operador_id` | `usuarios` | Estoque e logística (entra) |
| `est_ondas_v10` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_ondas_v10` | `usuario_id` | `usuarios` | Estoque e logística (entra) |
| `est_parametros` | `coligada_id` | `coligadas` | Estoque e logística (entra) |
| `est_planos_inspecao` | `coligada_id` | `coligadas` | Estoque e logística (entra) |
| `est_reavaliacoes` | `aprovador_id` | `usuarios` | Estoque e logística (entra) |
| `est_reavaliacoes` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_reavaliacoes` | `solicitante_id` | `usuarios` | Estoque e logística (entra) |
| `est_reposicao_auto_v10` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_reposicao_auto_v10` | `usuario_id` | `usuarios` | Estoque e logística (entra) |
| `est_reposicao_parametros` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_reposicao_sugestoes` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_requisicoes` | `aprovador_id` | `usuarios` | Estoque e logística (entra) |
| `est_requisicoes` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_requisicoes` | `solicitante_id` | `usuarios` | Estoque e logística (entra) |
| `est_reservas` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_reservas` | `usuario_id` | `usuarios` | Estoque e logística (entra) |
| `est_separacoes` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `est_separacoes` | `operador_id` | `usuarios` | Estoque e logística (entra) |
| `est_series` | `coligada_id` | `coligadas` | Estoque e logística (entra) |
| `est_transferencias` | `autorizador_id` | `usuarios` | Estoque e logística (entra) |
| `est_transferencias` | `coligada_id` | `coligadas` | Estoque e logística (entra) |
| `est_transferencias` | `filial_destino_id` | `filiais` | Estoque e logística (entra) |
| `est_transferencias` | `filial_origem_id` | `filiais` | Estoque e logística (entra) |
| `est_transferencias` | `solicitante_id` | `usuarios` | Estoque e logística (entra) |
| `est_volume_conferencias_v10` | `conferente_id` | `usuarios` | Estoque e logística (entra) |
| `eventos_contabeis` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `eventos_nfe` | `filial_id` | `filiais` | Fiscal (entra) |
| `exp_anexos` | `enviado_por_id` | `usuarios` | Marketing, showroom e expansão (entra) |
| `exp_eventos` | `usuario_id` | `usuarios` | Marketing, showroom e expansão (entra) |
| `exp_itens` | `criado_por_id` | `usuarios` | Marketing, showroom e expansão (entra) |
| `exp_registros` | `coligada_id` | `coligadas` | Marketing, showroom e expansão (entra) |
| `exp_registros` | `criado_por_id` | `usuarios` | Marketing, showroom e expansão (entra) |
| `exp_registros` | `filial_id` | `filiais` | Marketing, showroom e expansão (entra) |
| `exp_registros` | `responsavel_id` | `usuarios` | Marketing, showroom e expansão (entra) |
| `fg_cobranca` | `usuario_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `fg_comprovantes_recebidos` | `filial_id` | `filiais` | Financeiro, tesouraria e cobrança (entra) |
| `fg_comprovantes_recebidos` | `usuario_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `fg_emprestimos` | `filial_id` | `filiais` | Financeiro, tesouraria e cobrança (entra) |
| `fg_emprestimos` | `usuario_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `fg_encontros` | `filial_id` | `filiais` | Financeiro, tesouraria e cobrança (entra) |
| `fg_encontros` | `usuario_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `fg_fluxo_dias` | `aberto_por_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `fg_fluxo_dias` | `fechado_por_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `fg_fluxo_itens` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `fg_fluxo_itens` | `decidido_por_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `fg_fluxo_itens` | `filial_id` | `filiais` | Financeiro, tesouraria e cobrança (entra) |
| `fg_fluxo_itens` | `incluido_por_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `fg_fluxo_mensagens` | `autor_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `fg_prestacoes` | `aprovador_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `fg_prestacoes` | `filial_id` | `filiais` | Financeiro, tesouraria e cobrança (entra) |
| `fg_prestacoes` | `responsavel_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `fg_programacoes` | `filial_id` | `filiais` | Financeiro, tesouraria e cobrança (entra) |
| `fg_programacoes` | `usuario_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `fg_recorrentes` | `filial_id` | `filiais` | Financeiro, tesouraria e cobrança (entra) |
| `fg_solicitacoes_aprovacao` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `fg_solicitacoes_aprovacao` | `decisor_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `fg_solicitacoes_aprovacao` | `filial_id` | `filiais` | Financeiro, tesouraria e cobrança (entra) |
| `fg_solicitacoes_aprovacao` | `solicitante_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `fin_excecoes_credito` | `decidido_por_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `fin_excecoes_credito` | `solicitante_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `fin_solicitacoes_limite` | `decidido_por_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `fin_solicitacoes_limite` | `solicitante_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `fin_titulo_bloqueios` | `bloqueado_por_id` | `usuarios` | Cadastros (entra) |
| `fin_titulo_bloqueios` | `liberado_por_id` | `usuarios` | Cadastros (entra) |
| `fis_config_nfce` | `filial_id` | `filiais` | Fiscal (entra) |
| `fis_controle_nsu` | `filial_id` | `filiais` | Fiscal (entra) |
| `fis_cte` | `filial_id` | `filiais` | Fiscal (entra) |
| `fis_documentos_recebidos` | `filial_id` | `filiais` | Fiscal (entra) |
| `fis_entradas_xml` | `filial_id` | `filiais` | Fiscal (entra) |
| `fis_liberacoes_geracao` | `filial_id` | `filiais` | Fiscal (entra) |
| `fis_liberacoes_geracao` | `usuario_id` | `usuarios` | Fiscal (entra) |
| `fis_mdfe` | `filial_id` | `filiais` | Fiscal (entra) |
| `fis_nfe_complementar` | `filial_id` | `filiais` | Fiscal (entra) |
| `fis_nfse` | `filial_id` | `filiais` | Fiscal (entra) |
| `fis_obrigacoes` | `filial_id` | `filiais` | Fiscal (entra) |
| `fis_obrigacoes` | `responsavel_id` | `usuarios` | Fiscal (entra) |
| `fis_regras_escopo` | `filial_id` | `filiais` | Fiscal (entra) |
| `fis_regras_escopo` | `publicada_por_id` | `usuarios` | Fiscal (entra) |
| `fis_regras_retencao` | `coligada_id` | `coligadas` | Fiscal (entra) |
| `fis_regras_versoes` | `alterada_por_id` | `usuarios` | Fiscal (entra) |
| `fis_reinf_lotes` | `filial_id` | `filiais` | Fiscal (entra) |
| `fis_rejeicoes_nfe` | `filial_id` | `filiais` | Fiscal (entra) |
| `fis_remessas` | `filial_id` | `filiais` | Fiscal (entra) |
| `fis_retentativas_nfe` | `filial_id` | `filiais` | Fiscal (entra) |
| `folhas` | `filial_id` | `filiais` | RH e folha (entra) |
| `funcionarios` | `filial_id` | `filiais` | RH e folha (entra) |
| `grupos_estoque` | `coligada_id` | `coligadas` | Cadastros (entra) |
| `grupos_parceiro` | `coligada_id` | `coligadas` | Cadastros (entra) |
| `grupos_patrimoniais` | `coligada_id` | `coligadas` | Patrimônio (entra) |
| `historicos_padrao` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `imp_aprovacoes` | `decidido_por` | `usuarios` | Integrações e importações (entra) |
| `imp_aprovacoes` | `solicitado_por` | `usuarios` | Integrações e importações (entra) |
| `imp_conectores` | `coligada_id` | `coligadas` | Integrações e importações (entra) |
| `imp_conectores` | `filial_id` | `filiais` | Integrações e importações (entra) |
| `imp_conectores` | `usuario_id` | `usuarios` | Integrações e importações (entra) |
| `imp_de_para` | `coligada_id` | `coligadas` | Integrações e importações (entra) |
| `imp_de_para` | `usuario_id` | `usuarios` | Integrações e importações (entra) |
| `imp_historico_legado` | `coligada_id` | `coligadas` | Integrações e importações (entra) |
| `imp_jobs` | `coligada_id` | `coligadas` | Integrações e importações (entra) |
| `imp_jobs` | `filial_id` | `filiais` | Integrações e importações (entra) |
| `imp_jobs` | `usuario_id` | `usuarios` | Integrações e importações (entra) |
| `imp_marcacoes_ponto` | `filial_id` | `filiais` | Integrações e importações (entra) |
| `imp_regras_aprovacao` | `coligada_id` | `coligadas` | Integrações e importações (entra) |
| `int_chaves_api` | `coligada_id` | `coligadas` | Integrações e importações (entra) |
| `int_chaves_api` | `filial_id` | `filiais` | Integrações e importações (entra) |
| `int_compromissos` | `coligada_id` | `coligadas` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_compromissos` | `executor_id` | `usuarios` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_comunicados_prazo` | `coligada_id` | `coligadas` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_configuracoes` | `coligada_id` | `coligadas` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_configuracoes` | `criada_por_id` | `usuarios` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_dependencias` | `criado_por_id` | `usuarios` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_grafo_versoes` | `criado_por_id` | `usuarios` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_incidentes` | `coligada_id` | `coligadas` | Integrações e importações (entra) |
| `int_incidentes` | `fechado_por` | `usuarios` | Integrações e importações (entra) |
| `int_operacoes` | `coligada_id` | `coligadas` | Integrações e importações (entra) |
| `int_passaportes` | `coligada_id` | `coligadas` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_pendencias_cadastrais` | `coligada_id` | `coligadas` | Integrações e importações (entra) |
| `int_pendencias_cadastrais` | `resolvido_por` | `usuarios` | Integrações e importações (entra) |
| `int_promessas` | `aprovada_por_id` | `usuarios` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_promessas` | `coligada_id` | `coligadas` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_promessas` | `criado_por_id` | `usuarios` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_promessas` | `filial_id` | `filiais` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_referencias_meta` | `empresa_origem_id` | `coligadas` | Integrações e importações (entra) |
| `int_referencias_meta` | `verificado_por_id` | `usuarios` | Integrações e importações (entra) |
| `int_regras_configurador` | `coligada_id` | `coligadas` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_regras_configurador` | `criada_por_id` | `usuarios` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_regras_configurador` | `publicada_por_id` | `usuarios` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_riscos` | `coligada_id` | `coligadas` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_riscos` | `responsavel_id` | `usuarios` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_simulacoes` | `criado_por_id` | `usuarios` | Inteligência (compromissos, riscos e promessas) (entra) |
| `inutilizacoes_nfe` | `filial_id` | `filiais` | Fiscal (entra) |
| `jur_andamentos` | `usuario_id` | `usuarios` | Contratos e jurídico (entra) |
| `jur_prazos` | `responsavel_id` | `usuarios` | Contratos e jurídico (entra) |
| `jur_processos` | `coligada_id` | `coligadas` | Contratos e jurídico (entra) |
| `jur_processos` | `filial_id` | `filiais` | Contratos e jurídico (entra) |
| `jur_processos` | `responsavel_id` | `usuarios` | Contratos e jurídico (entra) |
| `jur_procuracoes` | `coligada_id` | `coligadas` | Contratos e jurídico (entra) |
| `jur_provisoes` | `usuario_id` | `usuarios` | Contratos e jurídico (entra) |
| `lancamentos_contabeis` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `lancamentos_contabeis` | `filial_id` | `filiais` | Contábil e controladoria (entra) |
| `lgpd_auditorias` | `coligada_id` | `coligadas` | LGPD e compliance (entra) |
| `lgpd_auditorias` | `criado_por` | `usuarios` | LGPD e compliance (entra) |
| `lgpd_auditorias` | `responsavel_id` | `usuarios` | LGPD e compliance (entra) |
| `lgpd_bases` | `coligada_id` | `coligadas` | LGPD e compliance (entra) |
| `lgpd_bases` | `criado_por` | `usuarios` | LGPD e compliance (entra) |
| `lgpd_bases` | `responsavel_validacao_id` | `usuarios` | LGPD e compliance (entra) |
| `lgpd_bases` | `validado_por` | `usuarios` | LGPD e compliance (entra) |
| `lgpd_consentimentos` | `coligada_id` | `coligadas` | LGPD e compliance (entra) |
| `lgpd_due_diligences` | `coligada_id` | `coligadas` | LGPD e compliance (entra) |
| `lgpd_due_diligences` | `criado_por` | `usuarios` | LGPD e compliance (entra) |
| `lgpd_due_diligences` | `decidido_por` | `usuarios` | LGPD e compliance (entra) |
| `lgpd_eventos` | `coligada_id` | `coligadas` | LGPD e compliance (entra) |
| `lgpd_eventos` | `usuario_id` | `usuarios` | LGPD e compliance (entra) |
| `lgpd_evidencias` | `coligada_id` | `coligadas` | LGPD e compliance (entra) |
| `lgpd_evidencias` | `responsavel_id` | `usuarios` | LGPD e compliance (entra) |
| `lgpd_execucoes_retencao` | `coligada_id` | `coligadas` | LGPD e compliance (entra) |
| `lgpd_execucoes_retencao` | `executado_por` | `usuarios` | LGPD e compliance (entra) |
| `lgpd_incidentes` | `coligada_id` | `coligadas` | LGPD e compliance (entra) |
| `lgpd_operadores` | `coligada_id` | `coligadas` | LGPD e compliance (entra) |
| `lgpd_operadores` | `criado_por` | `usuarios` | LGPD e compliance (entra) |
| `lgpd_regras_retencao` | `coligada_id` | `coligadas` | LGPD e compliance (entra) |
| `lgpd_regras_retencao` | `criado_por` | `usuarios` | LGPD e compliance (entra) |
| `lgpd_ripds` | `aprovado_por` | `usuarios` | LGPD e compliance (entra) |
| `lgpd_ripds` | `coligada_id` | `coligadas` | LGPD e compliance (entra) |
| `lgpd_ripds` | `criado_por` | `usuarios` | LGPD e compliance (entra) |
| `lgpd_ripds` | `encarregado_id` | `usuarios` | LGPD e compliance (entra) |
| `lgpd_ripds` | `responsavel_id` | `usuarios` | LGPD e compliance (entra) |
| `lgpd_solicitacoes` | `coligada_id` | `coligadas` | LGPD e compliance (entra) |
| `lgpd_solicitacoes` | `responsavel_id` | `usuarios` | LGPD e compliance (entra) |
| `lgpd_tratamentos` | `coligada_id` | `coligadas` | LGPD e compliance (entra) |
| `locais_estoque` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `log_agenda_equipes` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `log_agendamentos` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `log_comprovantes` | `registrado_por` | `usuarios` | Estoque e logística (entra) |
| `log_consolidacoes` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `log_containers` | `coligada_id` | `coligadas` | Estoque e logística (entra) |
| `log_contratacoes` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `log_contratacoes` | `responsavel_id` | `usuarios` | Estoque e logística (entra) |
| `log_custos` | `aprovado_por` | `usuarios` | Estoque e logística (entra) |
| `log_custos` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `log_custos` | `lancado_por` | `usuarios` | Estoque e logística (entra) |
| `log_eventos` | `usuario_id` | `usuarios` | Estoque e logística (entra) |
| `log_ocorrencias` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `log_ordens` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `log_romaneios` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `log_rotas` | `coligada_id` | `coligadas` | Estoque e logística (entra) |
| `log_rotas` | `filial_destino_id` | `filiais` | Estoque e logística (entra) |
| `log_rotas` | `filial_origem_id` | `filiais` | Estoque e logística (entra) |
| `log_roteiros` | `aprovado_por` | `usuarios` | Estoque e logística (entra) |
| `log_roteiros` | `filial_id` | `filiais` | Estoque e logística (entra) |
| `log_tabelas_frete` | `coligada_id` | `coligadas` | Estoque e logística (entra) |
| `log_transportadoras` | `coligada_id` | `coligadas` | Estoque e logística (entra) |
| `man_apontamentos` | `usuario_id` | `usuarios` | Manutenção e facilities (entra) |
| `man_consumos` | `usuario_id` | `usuarios` | Manutenção e facilities (entra) |
| `man_contrato_medicoes` | `usuario_id` | `usuarios` | Manutenção e facilities (entra) |
| `man_contratos` | `filial_id` | `filiais` | Manutenção e facilities (entra) |
| `man_equipamentos` | `filial_id` | `filiais` | Manutenção e facilities (entra) |
| `man_equipamentos` | `responsavel_id` | `usuarios` | Manutenção e facilities (entra) |
| `man_eventos` | `filial_id` | `filiais` | Manutenção e facilities (entra) |
| `man_eventos` | `usuario_id` | `usuarios` | Manutenção e facilities (entra) |
| `man_inspecoes` | `filial_id` | `filiais` | Manutenção e facilities (entra) |
| `man_leituras` | `registrado_por` | `usuarios` | Manutenção e facilities (entra) |
| `man_ordens` | `criado_por` | `usuarios` | Manutenção e facilities (entra) |
| `man_ordens` | `filial_id` | `filiais` | Manutenção e facilities (entra) |
| `man_paradas` | `filial_id` | `filiais` | Manutenção e facilities (entra) |
| `man_paradas` | `responsavel_id` | `usuarios` | Manutenção e facilities (entra) |
| `man_parametros` | `coligada_id` | `coligadas` | Manutenção e facilities (entra) |
| `man_pecas` | `filial_id` | `filiais` | Manutenção e facilities (entra) |
| `man_planos` | `criado_por` | `usuarios` | Manutenção e facilities (entra) |
| `man_planos` | `filial_id` | `filiais` | Manutenção e facilities (entra) |
| `man_solicitacoes` | `filial_id` | `filiais` | Manutenção e facilities (entra) |
| `man_solicitacoes` | `solicitante_id` | `usuarios` | Manutenção e facilities (entra) |
| `man_solicitacoes` | `triado_por` | `usuarios` | Manutenção e facilities (entra) |
| `movimentos` | `filial_id` | `filiais` | Movimentos (pedidos e notas de venda e compra) (entra) |
| `naturezas_financeiras` | `coligada_id` | `coligadas` | Cadastros (entra) |
| `orcamentos_contabeis` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `ordens_compra` | `emitida_por` | `usuarios` | Compras e portal do solicitante (entra) |
| `ordens_compra` | `filial_id` | `filiais` | Compras e portal do solicitante (entra) |
| `parametros_contabeis` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `parametros_financeiros` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `parceiros` | `coligada_id` | `coligadas` | Cadastros (entra) |
| `pat_ajustes` | `aprovador_id` | `usuarios` | Patrimônio (entra) |
| `pat_ajustes` | `filial_id` | `filiais` | Patrimônio (entra) |
| `pat_ajustes` | `solicitante_id` | `usuarios` | Patrimônio (entra) |
| `pat_aquisicoes` | `aprovador_id` | `usuarios` | Patrimônio (entra) |
| `pat_aquisicoes` | `filial_id` | `filiais` | Patrimônio (entra) |
| `pat_aquisicoes` | `solicitante_id` | `usuarios` | Patrimônio (entra) |
| `pat_baixas` | `aprovador_id` | `usuarios` | Patrimônio (entra) |
| `pat_baixas` | `filial_id` | `filiais` | Patrimônio (entra) |
| `pat_baixas` | `solicitante_id` | `usuarios` | Patrimônio (entra) |
| `pat_eventos` | `filial_id` | `filiais` | Patrimônio (entra) |
| `pat_eventos` | `usuario_id` | `usuarios` | Patrimônio (entra) |
| `pat_historicos_valor` | `usuario_id` | `usuarios` | Patrimônio (entra) |
| `pat_importacoes` | `coligada_id` | `coligadas` | Patrimônio (entra) |
| `pat_importacoes` | `filial_id` | `filiais` | Patrimônio (entra) |
| `pat_importacoes` | `usuario_id` | `usuarios` | Patrimônio (entra) |
| `pat_inventario_itens` | `coletado_por_id` | `usuarios` | Patrimônio (entra) |
| `pat_inventarios` | `filial_id` | `filiais` | Patrimônio (entra) |
| `pat_inventarios` | `usuario_id` | `usuarios` | Patrimônio (entra) |
| `pat_manutencoes` | `filial_id` | `filiais` | Patrimônio (entra) |
| `pat_manutencoes` | `usuario_id` | `usuarios` | Patrimônio (entra) |
| `pat_parametros` | `coligada_id` | `coligadas` | Patrimônio (entra) |
| `pat_seguros` | `coligada_id` | `coligadas` | Patrimônio (entra) |
| `pat_seguros` | `filial_id` | `filiais` | Patrimônio (entra) |
| `pat_transferencia_aceites` | `usuario_id` | `usuarios` | Patrimônio (entra) |
| `pat_transferencia_itens` | `filial_anterior_id` | `filiais` | Patrimônio (entra) |
| `pat_transferencias` | `filial_destino_id` | `filiais` | Patrimônio (entra) |
| `pat_transferencias` | `filial_id` | `filiais` | Patrimônio (entra) |
| `pat_transferencias` | `solicitante_id` | `usuarios` | Patrimônio (entra) |
| `perfis` | `coligada_id` | `coligadas` | Segurança (perfis e governança de acessos) (entra) |
| `periodos_contabeis` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `plano_contas` | `coligada_id` | `coligadas` | Contábil e controladoria (entra) |
| `plt_parametros_alteracoes` | `coligada_id` | `coligadas` | Plataforma (parâmetros, regras e tabelas) (entra) |
| `plt_parametros_alteracoes` | `usuario_id` | `usuarios` | Plataforma (parâmetros, regras e tabelas) (entra) |
| `plt_regras` | `coligada_id` | `coligadas` | Plataforma (parâmetros, regras e tabelas) (entra) |
| `por_carrinho_itens` | `coligada_id` | `coligadas` | Compras e portal do solicitante (entra) |
| `por_carrinho_itens` | `usuario_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `por_chamados` | `coligada_id` | `coligadas` | Compras e portal do solicitante (entra) |
| `por_chamados` | `executor_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `por_chamados` | `filial_id` | `filiais` | Compras e portal do solicitante (entra) |
| `por_chamados` | `solicitante_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `por_pendencias_chamado` | `perguntado_por_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `por_recebimentos` | `usuario_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `por_servicos` | `coligada_id` | `coligadas` | Compras e portal do solicitante (entra) |
| `por_solicitacao_eventos` | `usuario_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `por_solicitacoes` | `coligada_id` | `coligadas` | Compras e portal do solicitante (entra) |
| `por_solicitacoes` | `filial_id` | `filiais` | Compras e portal do solicitante (entra) |
| `por_solicitacoes` | `solicitante_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `prd_apontamentos` | `filial_id` | `filiais` | Produção e MRP (entra) |
| `prd_centros_trabalho` | `filial_id` | `filiais` | Produção e MRP (entra) |
| `prd_custos_adicionais` | `filial_id` | `filiais` | Produção e MRP (entra) |
| `prd_custos_padrao` | `aprovado_por` | `usuarios` | Produção e MRP (entra) |
| `prd_custos_padrao` | `coligada_id` | `coligadas` | Produção e MRP (entra) |
| `prd_encerramentos` | `aprovado_por` | `usuarios` | Produção e MRP (entra) |
| `prd_encerramentos` | `filial_id` | `filiais` | Produção e MRP (entra) |
| `prd_entradas` | `filial_id` | `filiais` | Produção e MRP (entra) |
| `prd_eventos` | `filial_id` | `filiais` | Produção e MRP (entra) |
| `prd_eventos` | `usuario_id` | `usuarios` | Produção e MRP (entra) |
| `prd_fichas` | `coligada_id` | `coligadas` | Produção e MRP (entra) |
| `prd_impedimentos` | `aberto_por` | `usuarios` | Produção e MRP (entra) |
| `prd_impedimentos` | `filial_id` | `filiais` | Produção e MRP (entra) |
| `prd_impedimentos` | `resolvido_por` | `usuarios` | Produção e MRP (entra) |
| `prd_inspecoes` | `filial_id` | `filiais` | Produção e MRP (entra) |
| `prd_inspecoes` | `registrada_por` | `usuarios` | Produção e MRP (entra) |
| `prd_mps` | `filial_id` | `filiais` | Produção e MRP (entra) |
| `prd_mrp` | `filial_id` | `filiais` | Produção e MRP (entra) |
| `prd_mrp` | `usuario_id` | `usuarios` | Produção e MRP (entra) |
| `prd_ordens` | `filial_id` | `filiais` | Produção e MRP (entra) |
| `prd_paradas` | `filial_id` | `filiais` | Produção e MRP (entra) |
| `prd_param_planejamento` | `coligada_id` | `coligadas` | Produção e MRP (entra) |
| `prd_parametros` | `coligada_id` | `coligadas` | Produção e MRP (entra) |
| `prd_planos_amostragem` | `coligada_id` | `coligadas` | Produção e MRP (entra) |
| `prd_posto_sessoes` | `filial_id` | `filiais` | Produção e MRP (entra) |
| `prd_posto_sessoes` | `usuario_id` | `usuarios` | Produção e MRP (entra) |
| `prd_requisicoes` | `atendida_por` | `usuarios` | Produção e MRP (entra) |
| `prd_requisicoes` | `filial_id` | `filiais` | Produção e MRP (entra) |
| `prd_retrabalhos` | `aprovador_id` | `usuarios` | Produção e MRP (entra) |
| `prd_retrabalhos` | `filial_id` | `filiais` | Produção e MRP (entra) |
| `prd_retrabalhos` | `solicitante_id` | `usuarios` | Produção e MRP (entra) |
| `prd_roteiros` | `coligada_id` | `coligadas` | Produção e MRP (entra) |
| `prd_sequencias` | `aceita_por` | `usuarios` | Produção e MRP (entra) |
| `prd_sequencias` | `filial_id` | `filiais` | Produção e MRP (entra) |
| `prj_aceites_tecnicos` | `avaliador_id` | `usuarios` | Projetos e obras (entra) |
| `prj_apontamentos` | `aprovador_id` | `usuarios` | Projetos e obras (entra) |
| `prj_apontamentos` | `criado_por` | `usuarios` | Projetos e obras (entra) |
| `prj_consumos` | `criado_por` | `usuarios` | Projetos e obras (entra) |
| `prj_despesas` | `aprovador_id` | `usuarios` | Projetos e obras (entra) |
| `prj_despesas` | `criado_por` | `usuarios` | Projetos e obras (entra) |
| `prj_encerramentos` | `aprovador_id` | `usuarios` | Projetos e obras (entra) |
| `prj_encerramentos` | `criado_por` | `usuarios` | Projetos e obras (entra) |
| `prj_entrega_arquivos` | `enviado_por_id` | `usuarios` | Projetos e obras (entra) |
| `prj_entrega_ressalvas` | `responsavel_id` | `usuarios` | Projetos e obras (entra) |
| `prj_entrega_revisoes` | `criada_por_id` | `usuarios` | Projetos e obras (entra) |
| `prj_entregas` | `responsavel_entrega_id` | `usuarios` | Projetos e obras (entra) |
| `prj_eventos` | `usuario_id` | `usuarios` | Projetos e obras (entra) |
| `prj_importacoes` | `coligada_id` | `coligadas` | Projetos e obras (entra) |
| `prj_importacoes` | `usuario_id` | `usuarios` | Projetos e obras (entra) |
| `prj_linhas_base` | `criada_por_id` | `usuarios` | Projetos e obras (entra) |
| `prj_medicoes` | `aprovador_id` | `usuarios` | Projetos e obras (entra) |
| `prj_medicoes` | `criado_por` | `usuarios` | Projetos e obras (entra) |
| `prj_medicoes` | `fiscal_responsavel_id` | `usuarios` | Projetos e obras (entra) |
| `prj_mudancas` | `aprovador_id` | `usuarios` | Projetos e obras (entra) |
| `prj_mudancas` | `criado_por` | `usuarios` | Projetos e obras (entra) |
| `prj_parametros` | `coligada_id` | `coligadas` | Projetos e obras (entra) |
| `prj_projetos` | `coligada_id` | `coligadas` | Projetos e obras (entra) |
| `prj_projetos` | `criado_por` | `usuarios` | Projetos e obras (entra) |
| `prj_projetos` | `filial_id` | `filiais` | Projetos e obras (entra) |
| `prj_projetos` | `gerente_id` | `usuarios` | Projetos e obras (entra) |
| `prj_requisicoes` | `criado_por` | `usuarios` | Projetos e obras (entra) |
| `prj_risco_planos` | `responsavel_id` | `usuarios` | Projetos e obras (entra) |
| `prj_riscos` | `responsavel_id` | `usuarios` | Projetos e obras (entra) |
| `produtos` | `coligada_id` | `coligadas` | Cadastros (entra) |
| `ptl_alteracoes_cadastro` | `decidido_por` | `usuarios` | Comercial, CRM e serviços (entra) |
| `ptl_avaliacoes` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `ptl_config` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `ptl_config` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `ptl_contas` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `ptl_contas` | `convidado_por` | `usuarios` | Comercial, CRM e serviços (entra) |
| `ptl_contas` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `ptl_cupons` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `ptl_devolucoes` | `decidido_por` | `usuarios` | Comercial, CRM e serviços (entra) |
| `ptl_documentos` | `decidido_por` | `usuarios` | Compras e portal do solicitante (entra) |
| `ptl_gateways` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `ptl_ocorrencias` | `coligada_id` | `coligadas` | Compras e portal do solicitante (entra) |
| `ptl_pagamentos` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `ptl_pre_cadastros` | `decidido_por` | `usuarios` | Comercial, CRM e serviços (entra) |
| `qua_auditorias` | `filial_id` | `filiais` | Qualidade (entra) |
| `qua_calibracoes` | `efetivado_por` | `usuarios` | Qualidade (entra) |
| `qua_capa_acoes` | `responsavel_id` | `usuarios` | Qualidade (entra) |
| `qua_capa_reaberturas` | `por_id` | `usuarios` | Qualidade (entra) |
| `qua_capa_verificacoes` | `avaliador_id` | `usuarios` | Qualidade (entra) |
| `qua_capas` | `dono_id` | `usuarios` | Qualidade (entra) |
| `qua_capas` | `filial_id` | `filiais` | Qualidade (entra) |
| `qua_capas` | `verificado_por` | `usuarios` | Qualidade (entra) |
| `qua_eventos` | `usuario_id` | `usuarios` | Qualidade (entra) |
| `qua_homologacoes` | `avaliado_por` | `usuarios` | Qualidade (entra) |
| `qua_homologacoes` | `coligada_id` | `coligadas` | Qualidade (entra) |
| `qua_indicadores` | `coligada_id` | `coligadas` | Qualidade (entra) |
| `qua_inspecoes` | `filial_id` | `filiais` | Qualidade (entra) |
| `qua_inspecoes` | `inspetor_id` | `usuarios` | Qualidade (entra) |
| `qua_instrumentos` | `coligada_id` | `coligadas` | Qualidade (entra) |
| `qua_nao_conformidades` | `filial_id` | `filiais` | Qualidade (entra) |
| `qua_nao_conformidades` | `responsavel_id` | `usuarios` | Qualidade (entra) |
| `qua_nc_causas` | `avaliada_por_id` | `usuarios` | Qualidade (entra) |
| `qua_nc_contencoes` | `responsavel_id` | `usuarios` | Qualidade (entra) |
| `qua_planos` | `aprovado_por` | `usuarios` | Qualidade (entra) |
| `qua_planos` | `coligada_id` | `coligadas` | Qualidade (entra) |
| `qua_planos` | `criado_por` | `usuarios` | Qualidade (entra) |
| `qua_quarentenas` | `autorizado_por` | `usuarios` | Qualidade (entra) |
| `qua_quarentenas` | `filial_id` | `filiais` | Qualidade (entra) |
| `qua_quarentenas` | `retido_por` | `usuarios` | Qualidade (entra) |
| `qua_reclamacoes` | `filial_id` | `filiais` | Qualidade (entra) |
| `regioes` | `coligada_id` | `coligadas` | Cadastros (entra) |
| `regras_fiscais` | `coligada_id` | `coligadas` | Fiscal (entra) |
| `requisicao_aprovacoes` | `usuario_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `requisicoes` | `comprador_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `requisicoes` | `filial_id` | `filiais` | Compras e portal do solicitante (entra) |
| `requisicoes` | `solicitante_id` | `usuarios` | Compras e portal do solicitante (entra) |
| `requisicoes` | `triado_por` | `usuarios` | Compras e portal do solicitante (entra) |
| `rh_admissoes` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_admissoes` | `responsavel_rh_id` | `usuarios` | RH e folha (entra) |
| `rh_admissoes` | `usuario_id` | `usuarios` | RH e folha (entra) |
| `rh_afastamentos` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_apuracoes_ponto` | `aprovador_id` | `usuarios` | RH e folha (entra) |
| `rh_apuracoes_ponto` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_avaliacoes` | `avaliador_id` | `usuarios` | RH e folha (entra) |
| `rh_avaliacoes` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_avisos_ponto` | `usuario_id` | `usuarios` | RH e folha (entra) |
| `rh_beneficios` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_biometrias_faciais` | `cadastrado_por_id` | `usuarios` | RH e folha (entra) |
| `rh_biometrias_faciais` | `revogada_por_id` | `usuarios` | RH e folha (entra) |
| `rh_biometrias_faciais` | `usuario_id` | `usuarios` | RH e folha (entra) |
| `rh_candidato_bases_legais` | `registrado_por_id` | `usuarios` | RH e folha (entra) |
| `rh_candidaturas` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_cats` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_ciclos_desempenho` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_ciclos_desenvolvimento` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_competencias` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_comunicado_ciencias` | `usuario_id` | `usuarios` | RH e folha (entra) |
| `rh_comunicados` | `autor_id` | `usuarios` | RH e folha (entra) |
| `rh_comunicados` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_comunicados` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_controle_folha` | `usuario_id` | `usuarios` | RH e folha (entra) |
| `rh_cursos` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_desempenho_participacoes` | `gestor_id` | `usuarios` | RH e folha (entra) |
| `rh_dossie_documentos` | `enviado_por_id` | `usuarios` | RH e folha (entra) |
| `rh_escalas_proficiencia` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_esocial_eventos` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_esocial_eventos` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_exames` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_exposicoes` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_gestores_imediatos` | `definido_por_id` | `usuarios` | RH e folha (entra) |
| `rh_gestores_imediatos` | `encerrado_por_id` | `usuarios` | RH e folha (entra) |
| `rh_identidades` | `revogado_por_id` | `usuarios` | RH e folha (entra) |
| `rh_identidades` | `usuario_id` | `usuarios` | RH e folha (entra) |
| `rh_identidades` | `vinculado_por_id` | `usuarios` | RH e folha (entra) |
| `rh_integracao_folha` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_interesses_carreira` | `avaliado_por_id` | `usuarios` | RH e folha (entra) |
| `rh_interesses_carreira` | `registrado_por_id` | `usuarios` | RH e folha (entra) |
| `rh_justificativa_anexos` | `enviado_por_id` | `usuarios` | RH e folha (entra) |
| `rh_justificativas_ponto` | `decisor_id` | `usuarios` | RH e folha (entra) |
| `rh_justificativas_ponto` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_justificativas_ponto` | `gestor_id` | `usuarios` | RH e folha (entra) |
| `rh_justificativas_ponto` | `solicitante_id` | `usuarios` | RH e folha (entra) |
| `rh_liberacoes_sst` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_liberacoes_sst` | `concedida_por_id` | `usuarios` | RH e folha (entra) |
| `rh_marcacoes` | `aprovador_id` | `usuarios` | RH e folha (entra) |
| `rh_marcacoes` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_marcacoes` | `solicitante_id` | `usuarios` | RH e folha (entra) |
| `rh_matricula_etapas` | `registrado_por_id` | `usuarios` | RH e folha (entra) |
| `rh_movimentacoes` | `aplicado_por_id` | `usuarios` | RH e folha (entra) |
| `rh_movimentacoes` | `aprovador_id` | `usuarios` | RH e folha (entra) |
| `rh_movimentacoes` | `cancelado_por_id` | `usuarios` | RH e folha (entra) |
| `rh_movimentacoes` | `filial_origem_id` | `filiais` | RH e folha (entra) |
| `rh_movimentacoes` | `solicitante_id` | `usuarios` | RH e folha (entra) |
| `rh_onboarding_itens` | `concluido_por_id` | `usuarios` | RH e folha (entra) |
| `rh_onboarding_itens` | `responsavel_id` | `usuarios` | RH e folha (entra) |
| `rh_onboarding_modelos` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_onboardings` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_onboardings` | `padrinho_id` | `usuarios` | RH e folha (entra) |
| `rh_pdi_acoes` | `responsavel_id` | `usuarios` | RH e folha (entra) |
| `rh_pdi_avaliacoes` | `avaliador_id` | `usuarios` | RH e folha (entra) |
| `rh_pdi_checkins` | `autor_id` | `usuarios` | RH e folha (entra) |
| `rh_pdi_documentos` | `enviado_por_id` | `usuarios` | RH e folha (entra) |
| `rh_pdi_eventos` | `usuario_id` | `usuarios` | RH e folha (entra) |
| `rh_pdis` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_pdis` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_pdis` | `gestor_id` | `usuarios` | RH e folha (entra) |
| `rh_pdis` | `pacto_gestor_id` | `usuarios` | RH e folha (entra) |
| `rh_planos_capacidade` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_planos_capacidade` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_planos_capacidade` | `responsavel_id` | `usuarios` | RH e folha (entra) |
| `rh_planos_capacidade` | `validado_por_id` | `usuarios` | RH e folha (entra) |
| `rh_ponto_facial_desafios` | `usuario_id` | `usuarios` | RH e folha (entra) |
| `rh_ponto_facial_tentativas` | `usuario_id` | `usuarios` | RH e folha (entra) |
| `rh_ponto_pedidos_tablet` | `decidido_por_id` | `usuarios` | RH e folha (entra) |
| `rh_ponto_pendencias` | `decidido_por_id` | `usuarios` | RH e folha (entra) |
| `rh_ponto_regras_intervalo` | `decisor_id` | `usuarios` | RH e folha (entra) |
| `rh_ponto_regras_intervalo` | `proponente_id` | `usuarios` | RH e folha (entra) |
| `rh_ponto_tentativas` | `usuario_id` | `usuarios` | RH e folha (entra) |
| `rh_ponto_totens` | `criado_por_id` | `usuarios` | RH e folha (entra) |
| `rh_ponto_totens` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_proficiencias` | `avaliador_id` | `usuarios` | RH e folha (entra) |
| `rh_propostas_escala` | `decisor_id` | `usuarios` | RH e folha (entra) |
| `rh_propostas_escala` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_propostas_escala` | `proponente_id` | `usuarios` | RH e folha (entra) |
| `rh_quadro_lotacao` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_registradores_ponto` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_requisicoes_vaga` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_requisicoes_vaga` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_requisicoes_vaga` | `responsavel_rh_id` | `usuarios` | RH e folha (entra) |
| `rh_requisicoes_vaga` | `solicitante_id` | `usuarios` | RH e folha (entra) |
| `rh_requisitos_competencia` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_requisitos_competencia` | `solicitante_id` | `usuarios` | RH e folha (entra) |
| `rh_requisitos_sst` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_solicitacoes` | `atendente_id` | `usuarios` | RH e folha (entra) |
| `rh_solicitacoes` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_sucessoes` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_sucessoes` | `registrada_por_id` | `usuarios` | RH e folha (entra) |
| `rh_treinamentos` | `filial_id` | `filiais` | RH e folha (entra) |
| `rh_trilhas` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_trilhas_carreira` | `coligada_id` | `coligadas` | RH e folha (entra) |
| `rh_vaga_etapas` | `responsavel_id` | `usuarios` | RH e folha (entra) |
| `rh_vinculos` | `filial_id` | `filiais` | RH e folha (entra) |
| `seg_acessos_temporarios` | `coligada_id` | `coligadas` | Segurança (perfis e governança de acessos) (entra) |
| `seg_acessos_temporarios` | `concedido_por` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_acessos_temporarios` | `usuario_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_campanhas_revisao` | `coligada_id` | `coligadas` | Segurança (perfis e governança de acessos) (entra) |
| `seg_campanhas_revisao` | `gestor_revisor_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_credenciais_tecnicas` | `coligada_id` | `coligadas` | Segurança (perfis e governança de acessos) (entra) |
| `seg_credenciais_tecnicas` | `responsavel_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_credencial_rotacoes` | `operador_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_desligamentos` | `coligada_id` | `coligadas` | Segurança (perfis e governança de acessos) (entra) |
| `seg_desligamentos` | `conferente_rh_gestor_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_desligamentos` | `solicitante_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_desligamentos` | `transferir_tarefas_para_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_desligamentos` | `usuario_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_dispositivos` | `usuario_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_escopos_registro` | `coligada_id` | `coligadas` | Segurança (perfis e governança de acessos) (entra) |
| `seg_escopos_registro` | `usuario_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_historico_concessoes` | `autor_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_historico_concessoes` | `coligada_id` | `coligadas` | Segurança (perfis e governança de acessos) (entra) |
| `seg_historico_concessoes` | `usuario_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_identidades_externas` | `usuario_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_incidente_acoes` | `responsavel_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_incidentes` | `coligada_id` | `coligadas` | Segurança (perfis e governança de acessos) (entra) |
| `seg_incidentes` | `responsavel_investigacao_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_mfa` | `usuario_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_politica_acesso` | `alterado_por` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_politica_excecoes` | `autor_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_politica_excecoes` | `usuario_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_revisao_itens` | `decidido_por` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_revisao_itens` | `usuario_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_senha_redefinicoes` | `usuario_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_sessao_detalhes` | `revogada_por` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_sod_excecoes` | `aprovador_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_sod_excecoes` | `solicitante_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_sod_excecoes` | `usuario_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_sod_regras` | `coligada_id` | `coligadas` | Segurança (perfis e governança de acessos) (entra) |
| `seg_sod_regras` | `responsavel_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_solicitacao_etapas` | `aprovador_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_solicitacoes_acesso` | `beneficiario_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_solicitacoes_acesso` | `coligada_id` | `coligadas` | Segurança (perfis e governança de acessos) (entra) |
| `seg_solicitacoes_acesso` | `gestor_aprovador_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_solicitacoes_acesso` | `seguranca_aprovador_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `seg_solicitacoes_acesso` | `solicitante_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `senha_historico` | `usuario_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `sessoes` | `usuario_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `srv_aceites` | `solicitado_por_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `srv_catalogo` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `srv_chamados` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `srv_chamados` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `srv_chamados` | `responsavel_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `srv_checklists` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `srv_faturamentos` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `srv_faturamentos` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `srv_garantias` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `srv_orcamentos` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `srv_orcamentos` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `srv_ordens` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `srv_ordens` | `filial_id` | `filiais` | Comercial, CRM e serviços (entra) |
| `srv_os_campo` | `despachada_por_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `srv_os_campo` | `validacao_por_id` | `usuarios` | Comercial, CRM e serviços (entra) |
| `srv_pesquisas_satisfacao` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `srv_sla_politicas` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `srv_tarefas_liberacao` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `srv_tecnicos` | `coligada_id` | `coligadas` | Comercial, CRM e serviços (entra) |
| `tes_aplicacoes` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `tes_contratos_cambio` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `tes_fechamentos` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `tes_garantias` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `tes_intercompany` | `coligada_pagadora_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `tes_operacoes_recebiveis` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `tes_operacoes_recebiveis` | `filial_id` | `filiais` | Financeiro, tesouraria e cobrança (entra) |
| `tes_regua_atribuicoes` | `atribuida_por_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `tes_regua_atribuicoes` | `responsavel_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `ti_acoes_melhoria` | `responsavel_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_anexos` | `coligada_id` | `coligadas` | Engenharia de Sistemas (TI) (entra) |
| `ti_anexos` | `enviado_por_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_apontamentos` | `coligada_id` | `coligadas` | Engenharia de Sistemas (TI) (entra) |
| `ti_apontamentos` | `usuario_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_artigos` | `autor_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_artigos` | `coligada_id` | `coligadas` | Engenharia de Sistemas (TI) (entra) |
| `ti_cerimonias` | `coligada_id` | `coligadas` | Engenharia de Sistemas (TI) (entra) |
| `ti_cerimonias` | `registrado_por_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_comentarios` | `coligada_id` | `coligadas` | Engenharia de Sistemas (TI) (entra) |
| `ti_comentarios` | `usuario_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_configuracao` | `coligada_id` | `coligadas` | Engenharia de Sistemas (TI) (entra) |
| `ti_demandas` | `aprovador_ti_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_demandas` | `classificado_por_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_demandas` | `coligada_id` | `coligadas` | Engenharia de Sistemas (TI) (entra) |
| `ti_demandas` | `gestor_aprovador_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_demandas` | `pedido_aprovacao_por_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_demandas` | `solicitante_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_demandas` | `triador_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_execucoes_teste` | `executado_por_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_historico` | `coligada_id` | `coligadas` | Engenharia de Sistemas (TI) (entra) |
| `ti_historico` | `usuario_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_itens` | `aceito_por_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_itens` | `responsavel_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_membros` | `usuario_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_mudancas_escopo` | `decidido_por_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_mudancas_escopo` | `solicitante_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_observadores` | `usuario_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_produtos` | `coligada_id` | `coligadas` | Engenharia de Sistemas (TI) (entra) |
| `ti_produtos` | `dono_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_produtos` | `tech_lead_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_projetos` | `aprovado_por_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_projetos` | `coligada_id` | `coligadas` | Engenharia de Sistemas (TI) (entra) |
| `ti_projetos` | `patrocinador_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_projetos` | `po_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_projetos` | `responsavel_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_projetos` | `scrum_master_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_projetos` | `tech_lead_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_requisitos` | `aprovado_por_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_revisoes_codigo` | `autor_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_revisoes_codigo` | `revisor_id` | `usuarios` | Engenharia de Sistemas (TI) (entra) |
| `ti_sla` | `coligada_id` | `coligadas` | Engenharia de Sistemas (TI) (entra) |
| `ti_tipos_demanda` | `coligada_id` | `coligadas` | Engenharia de Sistemas (TI) (entra) |
| `tipos_documento` | `coligada_id` | `coligadas` | Financeiro, tesouraria e cobrança (entra) |
| `tipos_movimento` | `coligada_id` | `coligadas` | Movimentos (pedidos e notas de venda e compra) (entra) |
| `titulos` | `filial_id` | `filiais` | Financeiro, tesouraria e cobrança (entra) |
| `titulos` | `responsavel_disputa_id` | `usuarios` | Financeiro, tesouraria e cobrança (entra) |
| `usuario_acessos` | `coligada_id` | `coligadas` | Segurança (perfis e governança de acessos) (entra) |
| `usuario_acessos` | `usuario_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `usuario_filiais` | `filial_id` | `filiais` | Segurança (perfis e governança de acessos) (entra) |
| `usuario_filiais` | `usuario_id` | `usuarios` | Segurança (perfis e governança de acessos) (entra) |
| `usuario_preferencias` | `usuario_id` | `usuarios` | RH e folha (entra) |
| `vendedores` | `coligada_id` | `coligadas` | Cadastros (entra) |
| `wkf_delegacoes` | `aprovada_por_id` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_delegacoes` | `coligada_id` | `coligadas` | Workflow e aprovações (entra) |
| `wkf_delegacoes` | `criada_por_id` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_delegacoes` | `revogada_por_id` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_delegacoes` | `substituto_id` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_delegacoes` | `usuario_origem_id` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_documentos_fluxo` | `coligada_id` | `coligadas` | Workflow e aprovações (entra) |
| `wkf_eventos` | `usuario_id` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_excecoes` | `aprovador_id` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_excecoes` | `coligada_id` | `coligadas` | Workflow e aprovações (entra) |
| `wkf_excecoes` | `solicitante_id` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_instancias` | `coligada_id` | `coligadas` | Workflow e aprovações (entra) |
| `wkf_instancias` | `filial_id` | `filiais` | Workflow e aprovações (entra) |
| `wkf_instancias` | `solicitante_id` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_niveis_alcada` | `aprovador_id` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_niveis_alcada` | `coligada_id` | `coligadas` | Workflow e aprovações (entra) |
| `wkf_notificacoes` | `usuario_id` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_passos_fluxo` | `usuario_id` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_pendencias` | `coligada_id` | `coligadas` | Workflow e aprovações (entra) |
| `wkf_pendencias` | `encerrada_por` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_pendencias` | `responsavel_id` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_preferencias_notificacao` | `usuario_id` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_respostas_formulario` | `usuario_id` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_tarefas` | `aprovador_id` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_tarefas` | `decidido_por_id` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_tarefas` | `por_delegacao_de_id` | `usuarios` | Workflow e aprovações (entra) |
| `wkf_tarefas` | `reivindicada_por_id` | `usuarios` | Workflow e aprovações (entra) |

## Dicionário das tabelas

### cfg_modulos_filial

Cfg modulos filial

Únicas em conjunto: (filial_id, modulo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `modulo` | VARCHAR(12) | sim |  |  | Modulo. ESTOQUE / FINANCEIRO / CONTABIL |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `desde` | DATE | não |  |  | Desde. quando passou ao estado atual |
| `motivo` | VARCHAR(300) | não |  |  | Motivo |
| `alterado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Alterado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### coligadas

Empresas (coligadas): pessoa jurídica que agrupa filiais, plano de contas e acessos.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | INTEGER | sim | UK |  | Código da empresa |
| `razao_social` | VARCHAR(150) | sim |  |  | Razão social |
| `nome_fantasia` | VARCHAR(150) | não |  |  | Nome fantasia |
| `cnpj` | VARCHAR(14) | sim | UK |  | CNPJ da empresa (só números) |
| `ativa` | BOOLEAN | sim |  | True | Empresa ativa |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### filiais

Filiais (estabelecimentos com CNPJ próprio) de cada empresa.

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa da filial (coligadas.id) |
| `codigo` | VARCHAR(4) | sim |  |  | Código da filial na empresa |
| `razao_social` | VARCHAR(150) | sim |  |  | Razão social da filial |
| `nome_fantasia` | VARCHAR(150) | não |  |  | Nome fantasia |
| `cnpj` | VARCHAR(14) | sim | UK |  | CNPJ do estabelecimento |
| `inscricao_estadual` | VARCHAR(20) | não |  |  | Inscrição estadual |
| `inscricao_municipal` | VARCHAR(20) | não |  |  | Inscrição municipal |
| `crt` | INTEGER | sim |  | 3 | Regime tributário da NF-e (1 Simples, 3 Normal) |
| `regime_pis_cofins` | VARCHAR(15) | sim |  | CUMULATIVO | Regime pis cofins. CUMULATIVO / NAO_CUMULATIVO |
| `contribuinte_ipi` | BOOLEAN | sim |  | False | Contribuinte ipi |
| `cep` | VARCHAR(8) | não |  |  | Cep |
| `logradouro` | VARCHAR(150) | não |  |  | Logradouro |
| `numero` | VARCHAR(20) | não |  |  | Número |
| `complemento` | VARCHAR(80) | não |  |  | Complemento |
| `bairro` | VARCHAR(80) | não |  |  | Bairro |
| `cidade` | VARCHAR(80) | sim |  |  | Cidade |
| `uf` | VARCHAR(2) | sim |  |  | UF |
| `codigo_ibge` | VARCHAR(7) | sim |  |  | Código ibge |
| `telefone` | VARCHAR(30) | não |  |  | Telefone |
| `email` | VARCHAR(160) | não |  |  | E-mail |
| `ambiente_nfe` | INTEGER | sim |  | 2 | Ambiente nfe. 1 produção, 2 homologação |
| `ativa` | BOOLEAN | sim |  | True | Filial ativa |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### sequencias_config

Apresentação da sequência na central de numeração (ERP-0010):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `escopo` | VARCHAR(40) | sim | UK |  | Escopo |
| `descricao` | VARCHAR(120) | não |  |  | Descrição |
| `prefixo` | VARCHAR(10) | sim |  |  | Prefixo |
| `sufixo` | VARCHAR(10) | sim |  |  | Sufixo |
| `tamanho` | INTEGER | sim |  | 0 | Tamanho. 0 = sem zeros à esquerda |
| `reinicio` | VARCHAR(7) | sim |  | NUNCA | Reinicio. NUNCA / ANUAL / MENSAL (por exercício) |

### sequencias_documento

Último número usado por escopo:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `escopo` | VARCHAR(40) | sim | UK |  | Escopo |
| `ultimo` | INTEGER | sim |  | 0 | Último |

### sequencias_reservas

Faixa reservada (contingência, talão manual, migração):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `escopo` | VARCHAR(40) | sim | · índice |  | Escopo |
| `inicio` | INTEGER | sim |  |  | Início |
| `fim` | INTEGER | sim |  |  | Fim |
| `motivo` | VARCHAR(200) | sim |  |  | Motivo |
| `expira_em` | DATE | não |  |  | Expira em |
| `cancelada` | BOOLEAN | sim |  | False | Cancelada |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criada_em` | DATETIME | sim |  | now | Criada em |

### usuarios

Usuários

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `email` | VARCHAR(160) | sim | UK · índice |  | E-mail |
| `senha_hash` | VARCHAR(200) | sim |  |  | Senha hash |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `admin` | BOOLEAN | sim |  | False | Admin. administrador geral ("mestre") |
| `trocar_senha` | BOOLEAN | sim |  | False | Trocar senha |
| `senha_alterada_em` | DATETIME | não |  |  | Senha alterada em |
| `tentativas_falhas` | INTEGER | sim |  | 0 | Tentativas falhas |
| `bloqueado_ate` | DATETIME | não |  |  | Bloqueado ate |
| `acesso_inicio` | DATE | não |  |  | Acesso início |
| `acesso_fim` | DATE | não |  |  | Acesso fim |
| `ultimo_acesso` | DATETIME | não |  |  | Último acesso |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
