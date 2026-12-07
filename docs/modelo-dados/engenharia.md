# Engenharia (projetos executivos e obras)

29 tabelas, 374 colunas, 88 chaves estrangeiras. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#ENGENHARIA)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`eng_alteracoes`](#eng-alteracoes) | Mudança técnica em ambiente aprovado, depois da liberação das próximas etapas. | 19 |
| [`eng_ambiente_eletros`](#eng-ambiente-eletros) | Eng ambiente eletros | 4 |
| [`eng_ambiente_respostas`](#eng-ambiente-respostas) | Eng ambiente respostas | 5 |
| [`eng_ambientes`](#eng-ambientes) | Ambiente do contrato, com checklist comercial, aptidão e situação técnica própria. | 21 |
| [`eng_apontamentos`](#eng-apontamentos) | Eng apontamentos | 13 |
| [`eng_briefings`](#eng-briefings) | Eng briefings | 18 |
| [`eng_checklist_itens`](#eng-checklist-itens) | Requisito do checklist comercial (contrato em obra ou sem obra) — a gerência cria, ordena e desativa. | 6 |
| [`eng_configuracoes`](#eng-configuracoes) | Parâmetros da agenda por empresa (o MASTER ajusta). | 10 |
| [`eng_contratos`](#eng-contratos) | Cadastro comercial do contrato: | 28 |
| [`eng_desenvolvimentos`](#eng-desenvolvimentos) | Eng desenvolvimentos | 21 |
| [`eng_desvios`](#eng-desvios) | Exceção de processo autorizada pela gerência, com prazo, impacto e cumprimento. | 23 |
| [`eng_documentos`](#eng-documentos) | Anexo do contrato. Presença do arquivo ≠ validação de conteúdo (registrada à parte). | 14 |
| [`eng_envios_offline`](#eng-envios-offline) | Eng envios offline | 7 |
| [`eng_eventos`](#eng-eventos) | Histórico do contrato: | 9 |
| [`eng_execucao_arquivos`](#eng-execucao-arquivos) | Arquivo de medidas, foto ou vídeo da visita (foto pode ser de um item técnico). | 11 |
| [`eng_execucao_itens`](#eng-execucao-itens) | Item do checklist técnico conferido na visita (Não exige motivo e foto). | 6 |
| [`eng_execucoes`](#eng-execucoes) | Registro técnico do conferente para um ambiente numa visita. | 19 |
| [`eng_liberacoes`](#eng-liberacoes) | Pedido de liberação antecipada das próximas etapas (LIB), com o desvio que a acompanha. | 14 |
| [`eng_medidas`](#eng-medidas) | Linha de medida: título até 80 caracteres e valor em milímetros (até 30 por item). | 8 |
| [`eng_passagem_ambientes`](#eng-passagem-ambientes) | Eng passagem ambientes | 3 |
| [`eng_passagens`](#eng-passagens) | Passagem de pasta para a conferência técnica: | 18 |
| [`eng_pendencias_tecnicas`](#eng-pendencias-tecnicas) | Eng pendencias tecnicas | 11 |
| [`eng_projetistas`](#eng-projetistas) | Projetista do contrato (independente do cadastro de usuário). | 7 |
| [`eng_reaberturas`](#eng-reaberturas) | Reabertura de ambiente aprovado: | 9 |
| [`eng_reagendamentos`](#eng-reagendamentos) | Remarcação: aplicada na hora, ou aguardando a gerência quando a nova data foge do calendário regular. | 14 |
| [`eng_revisoes`](#eng-revisoes) | technical_reviews: revisão N. Submetida, não muda mais (documento, itens e hash congelados). | 18 |
| [`eng_solicitacao_ambientes`](#eng-solicitacao-ambientes) | Eng solicitação ambientes | 3 |
| [`eng_solicitacoes`](#eng-solicitacoes) | Pedido de vistoria ou medição para um conjunto de ambientes. | 31 |
| [`eng_tipos_eletro`](#eng-tipos-eletro) | Eng tipos eletro | 4 |

## Diagrama de entidades e relacionamentos

Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário abaixo. Caixas com `externa` são tabelas de outro módulo. Linha `||--o{`: a ligação é obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

![Diagrama ER: Engenharia (projetos executivos e obras)](diagramas/engenharia.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    eng_alteracoes {
        int id PK
        int contrato_id FK
        int ambiente_id FK
        int responsavel_id FK
        int estado_por_id FK
    }
    eng_ambiente_eletros {
        int id PK
        int ambiente_id FK
        int tipo_eletro_id FK
    }
    eng_ambiente_respostas {
        int id PK
        int ambiente_id FK
        int item_id FK
    }
    eng_ambientes {
        int id PK
        int contrato_id FK
        int alterado_por_id FK
        int ambiente_comercial_id FK
    }
    eng_apontamentos {
        int id PK
        int revisao_id FK
        int responsavel_id FK
        int tratado_por_id FK
        int registrado_por_id FK
    }
    eng_briefings {
        int id PK
        int contrato_id FK
        int aprovado_por_id FK
        int criado_por_id FK
    }
    eng_checklist_itens {
        int id PK
        int coligada_id FK
    }
    eng_configuracoes {
        int id PK
        int coligada_id FK,UK
        int atualizado_por_id FK
    }
    eng_contratos {
        int id PK
        int coligada_id FK
        int cliente_id FK
        int consultor_id FK
        int projetista_id FK
        int dossie_id FK
        int formalizacao_id FK
        int criado_por_id FK
        int atualizado_por_id FK
    }
    eng_desenvolvimentos {
        int id PK
        int contrato_id FK
        int ambiente_id FK
        int briefing_id FK
        int projetista_id FK
        int liberado_por_id FK
        int aceite_registrado_por_id FK
    }
    eng_desvios {
        int id PK
        int contrato_id FK
        int responsavel_id FK
        int criado_por_id FK
    }
    eng_documentos {
        int id PK
        int contrato_id FK
        int enviado_por_id FK
        int validado_por_id FK
    }
    eng_envios_offline {
        int id PK
        int solicitacao_id FK
        int ambiente_id FK
        int usuario_id FK
    }
    eng_eventos {
        int id PK
        int contrato_id FK
        int usuario_id FK
    }
    eng_execucao_arquivos {
        int id PK
        int execucao_id FK
        int item_id FK
    }
    eng_execucao_itens {
        int id PK
        int execucao_id FK
        int item_id FK
    }
    eng_execucoes {
        int id PK
        int solicitacao_id FK
        int ambiente_id FK
        int conferente_id FK
    }
    eng_liberacoes {
        int id PK
        int contrato_id FK
        int desvio_id FK
        int solicitante_id FK
        int decisao_por_id FK
    }
    eng_medidas {
        int id PK
        int execucao_id FK
        int item_id FK
    }
    eng_passagem_ambientes {
        int id PK
        int passagem_id FK
        int ambiente_id FK
    }
    eng_passagens {
        int id PK
        int contrato_id FK
        int desvio_id FK
        int solicitante_id FK
        int decisao_por_id FK
        int realizada_por_id FK
    }
    eng_pendencias_tecnicas {
        int id PK
        int desenvolvimento_id FK
        int registrada_por_id FK
        int resolvida_por_id FK
    }
    eng_projetistas {
        int id PK
        int coligada_id FK
    }
    eng_reaberturas {
        int id PK
        int ambiente_id FK
        int reaberto_por_id FK
    }
    eng_reagendamentos {
        int id PK
        int solicitacao_id FK
        int conferente_id FK
        int proposto_por_id FK
        int decidido_por_id FK
    }
    eng_revisoes {
        int id PK
        int desenvolvimento_id FK
        int autor_id FK
        int revisor_id FK
    }
    eng_solicitacao_ambientes {
        int id PK
        int solicitacao_id FK
        int ambiente_id FK
    }
    eng_solicitacoes {
        int id PK
        int contrato_id FK
        int conferente_id FK
        int decisao_por_id FK
        int origem_id FK
        int solicitante_id FK
        int confirmada_por_id FK
    }
    eng_tipos_eletro {
        int id PK
        int coligada_id FK
    }
    cml_ambientes {
        externa comercial
    }
    cml_dossies {
        externa comercial
    }
    cml_formalizacoes {
        externa comercial
    }
    coligadas {
        externa nucleo
    }
    parceiros {
        externa cadastros
    }
    usuarios {
        externa nucleo
    }
    eng_ambientes ||--o{ eng_alteracoes : "ambiente_id"
    eng_contratos ||--o{ eng_alteracoes : "contrato_id"
    usuarios |o--o{ eng_alteracoes : "estado_por_id"
    usuarios ||--o{ eng_alteracoes : "responsavel_id"
    eng_ambientes ||--o{ eng_ambiente_eletros : "ambiente_id"
    eng_tipos_eletro ||--o{ eng_ambiente_eletros : "tipo_eletro_id"
    eng_ambientes ||--o{ eng_ambiente_respostas : "ambiente_id"
    eng_checklist_itens ||--o{ eng_ambiente_respostas : "item_id"
    usuarios |o--o{ eng_ambientes : "alterado_por_id"
    cml_ambientes |o--o{ eng_ambientes : "ambiente_comercial_id"
    eng_contratos ||--o{ eng_ambientes : "contrato_id"
    usuarios ||--o{ eng_apontamentos : "registrado_por_id"
    usuarios |o--o{ eng_apontamentos : "responsavel_id"
    eng_revisoes ||--o{ eng_apontamentos : "revisao_id"
    usuarios |o--o{ eng_apontamentos : "tratado_por_id"
    usuarios |o--o{ eng_briefings : "aprovado_por_id"
    eng_contratos ||--o{ eng_briefings : "contrato_id"
    usuarios ||--o{ eng_briefings : "criado_por_id"
    coligadas ||--o{ eng_checklist_itens : "coligada_id"
    usuarios |o--o{ eng_configuracoes : "atualizado_por_id"
    coligadas ||--o{ eng_configuracoes : "coligada_id"
    usuarios |o--o{ eng_contratos : "atualizado_por_id"
    parceiros ||--o{ eng_contratos : "cliente_id"
    coligadas ||--o{ eng_contratos : "coligada_id"
    usuarios ||--o{ eng_contratos : "consultor_id"
    usuarios ||--o{ eng_contratos : "criado_por_id"
    cml_dossies |o--o{ eng_contratos : "dossie_id"
    cml_formalizacoes |o--o{ eng_contratos : "formalizacao_id"
    eng_projetistas |o--o{ eng_contratos : "projetista_id"
    usuarios |o--o{ eng_desenvolvimentos : "aceite_registrado_por_id"
    eng_ambientes ||--o{ eng_desenvolvimentos : "ambiente_id"
    eng_briefings ||--o{ eng_desenvolvimentos : "briefing_id"
    eng_contratos ||--o{ eng_desenvolvimentos : "contrato_id"
    usuarios |o--o{ eng_desenvolvimentos : "liberado_por_id"
    usuarios ||--o{ eng_desenvolvimentos : "projetista_id"
    eng_contratos ||--o{ eng_desvios : "contrato_id"
    usuarios ||--o{ eng_desvios : "criado_por_id"
    usuarios |o--o{ eng_desvios : "responsavel_id"
    eng_contratos ||--o{ eng_documentos : "contrato_id"
    usuarios ||--o{ eng_documentos : "enviado_por_id"
    usuarios |o--o{ eng_documentos : "validado_por_id"
    eng_ambientes ||--o{ eng_envios_offline : "ambiente_id"
    eng_solicitacoes ||--o{ eng_envios_offline : "solicitacao_id"
    usuarios ||--o{ eng_envios_offline : "usuario_id"
    eng_contratos ||--o{ eng_eventos : "contrato_id"
    usuarios |o--o{ eng_eventos : "usuario_id"
    eng_execucoes ||--o{ eng_execucao_arquivos : "execucao_id"
    eng_checklist_itens |o--o{ eng_execucao_arquivos : "item_id"
    eng_execucoes ||--o{ eng_execucao_itens : "execucao_id"
    eng_checklist_itens ||--o{ eng_execucao_itens : "item_id"
    eng_ambientes ||--o{ eng_execucoes : "ambiente_id"
    usuarios ||--o{ eng_execucoes : "conferente_id"
    eng_solicitacoes ||--o{ eng_execucoes : "solicitacao_id"
    eng_contratos ||--o{ eng_liberacoes : "contrato_id"
    usuarios |o--o{ eng_liberacoes : "decisao_por_id"
    eng_desvios |o--o{ eng_liberacoes : "desvio_id"
    usuarios ||--o{ eng_liberacoes : "solicitante_id"
    eng_execucoes ||--o{ eng_medidas : "execucao_id"
    eng_checklist_itens |o--o{ eng_medidas : "item_id"
    eng_ambientes ||--o{ eng_passagem_ambientes : "ambiente_id"
    eng_passagens ||--o{ eng_passagem_ambientes : "passagem_id"
    eng_contratos ||--o{ eng_passagens : "contrato_id"
    usuarios |o--o{ eng_passagens : "decisao_por_id"
    eng_desvios |o--o{ eng_passagens : "desvio_id"
    usuarios |o--o{ eng_passagens : "realizada_por_id"
    usuarios ||--o{ eng_passagens : "solicitante_id"
    eng_desenvolvimentos ||--o{ eng_pendencias_tecnicas : "desenvolvimento_id"
    usuarios ||--o{ eng_pendencias_tecnicas : "registrada_por_id"
    usuarios |o--o{ eng_pendencias_tecnicas : "resolvida_por_id"
    coligadas ||--o{ eng_projetistas : "coligada_id"
    eng_ambientes ||--o{ eng_reaberturas : "ambiente_id"
    usuarios ||--o{ eng_reaberturas : "reaberto_por_id"
    usuarios |o--o{ eng_reagendamentos : "conferente_id"
    usuarios |o--o{ eng_reagendamentos : "decidido_por_id"
    usuarios ||--o{ eng_reagendamentos : "proposto_por_id"
    eng_solicitacoes ||--o{ eng_reagendamentos : "solicitacao_id"
    usuarios ||--o{ eng_revisoes : "autor_id"
    eng_desenvolvimentos ||--o{ eng_revisoes : "desenvolvimento_id"
    usuarios |o--o{ eng_revisoes : "revisor_id"
    eng_ambientes ||--o{ eng_solicitacao_ambientes : "ambiente_id"
    eng_solicitacoes ||--o{ eng_solicitacao_ambientes : "solicitacao_id"
    usuarios |o--o{ eng_solicitacoes : "conferente_id"
    usuarios |o--o{ eng_solicitacoes : "confirmada_por_id"
    eng_contratos ||--o{ eng_solicitacoes : "contrato_id"
    usuarios |o--o{ eng_solicitacoes : "decisao_por_id"
    eng_solicitacoes |o--o{ eng_solicitacoes : "origem_id"
    usuarios ||--o{ eng_solicitacoes : "solicitante_id"
    coligadas ||--o{ eng_tipos_eletro : "coligada_id"
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `eng_alteracoes` | `estado_por_id` | `usuarios` | Empresas e filiais |
| `eng_alteracoes` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `eng_ambientes` | `alterado_por_id` | `usuarios` | Empresas e filiais |
| `eng_ambientes` | `ambiente_comercial_id` | `cml_ambientes` | Comercial, CRM e serviços |
| `eng_apontamentos` | `registrado_por_id` | `usuarios` | Empresas e filiais |
| `eng_apontamentos` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `eng_apontamentos` | `tratado_por_id` | `usuarios` | Empresas e filiais |
| `eng_briefings` | `aprovado_por_id` | `usuarios` | Empresas e filiais |
| `eng_briefings` | `criado_por_id` | `usuarios` | Empresas e filiais |
| `eng_checklist_itens` | `coligada_id` | `coligadas` | Empresas e filiais |
| `eng_configuracoes` | `atualizado_por_id` | `usuarios` | Empresas e filiais |
| `eng_configuracoes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `eng_contratos` | `atualizado_por_id` | `usuarios` | Empresas e filiais |
| `eng_contratos` | `cliente_id` | `parceiros` | Cadastros |
| `eng_contratos` | `coligada_id` | `coligadas` | Empresas e filiais |
| `eng_contratos` | `consultor_id` | `usuarios` | Empresas e filiais |
| `eng_contratos` | `criado_por_id` | `usuarios` | Empresas e filiais |
| `eng_contratos` | `dossie_id` | `cml_dossies` | Comercial, CRM e serviços |
| `eng_contratos` | `formalizacao_id` | `cml_formalizacoes` | Comercial, CRM e serviços |
| `eng_desenvolvimentos` | `aceite_registrado_por_id` | `usuarios` | Empresas e filiais |
| `eng_desenvolvimentos` | `liberado_por_id` | `usuarios` | Empresas e filiais |
| `eng_desenvolvimentos` | `projetista_id` | `usuarios` | Empresas e filiais |
| `eng_desvios` | `criado_por_id` | `usuarios` | Empresas e filiais |
| `eng_desvios` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `eng_documentos` | `enviado_por_id` | `usuarios` | Empresas e filiais |
| `eng_documentos` | `validado_por_id` | `usuarios` | Empresas e filiais |
| `eng_envios_offline` | `usuario_id` | `usuarios` | Empresas e filiais |
| `eng_eventos` | `usuario_id` | `usuarios` | Empresas e filiais |
| `eng_execucoes` | `conferente_id` | `usuarios` | Empresas e filiais |
| `eng_liberacoes` | `decisao_por_id` | `usuarios` | Empresas e filiais |
| `eng_liberacoes` | `solicitante_id` | `usuarios` | Empresas e filiais |
| `eng_passagens` | `decisao_por_id` | `usuarios` | Empresas e filiais |
| `eng_passagens` | `realizada_por_id` | `usuarios` | Empresas e filiais |
| `eng_passagens` | `solicitante_id` | `usuarios` | Empresas e filiais |
| `eng_pendencias_tecnicas` | `registrada_por_id` | `usuarios` | Empresas e filiais |
| `eng_pendencias_tecnicas` | `resolvida_por_id` | `usuarios` | Empresas e filiais |
| `eng_projetistas` | `coligada_id` | `coligadas` | Empresas e filiais |
| `eng_reaberturas` | `reaberto_por_id` | `usuarios` | Empresas e filiais |
| `eng_reagendamentos` | `conferente_id` | `usuarios` | Empresas e filiais |
| `eng_reagendamentos` | `decidido_por_id` | `usuarios` | Empresas e filiais |
| `eng_reagendamentos` | `proposto_por_id` | `usuarios` | Empresas e filiais |
| `eng_revisoes` | `autor_id` | `usuarios` | Empresas e filiais |
| `eng_revisoes` | `revisor_id` | `usuarios` | Empresas e filiais |
| `eng_solicitacoes` | `conferente_id` | `usuarios` | Empresas e filiais |
| `eng_solicitacoes` | `confirmada_por_id` | `usuarios` | Empresas e filiais |
| `eng_solicitacoes` | `decisao_por_id` | `usuarios` | Empresas e filiais |
| `eng_solicitacoes` | `solicitante_id` | `usuarios` | Empresas e filiais |
| `eng_tipos_eletro` | `coligada_id` | `coligadas` | Empresas e filiais |
| `chat_conversas` | `eng_contrato_id` | `eng_contratos` | Workflow e aprovações (entra) |
| `log_agendamentos` | `ambiente_id` | `eng_ambientes` | Estoque e logística (entra) |
| `log_agendamentos` | `contrato_id` | `eng_contratos` | Estoque e logística (entra) |

## Dicionário das tabelas

### eng_alteracoes

Mudança técnica em ambiente aprovado, depois da liberação das próximas etapas.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `eng_contratos.id` · índice |  | Contrato → eng_contratos.id |
| `ambiente_id` | INTEGER | sim | FK → `eng_ambientes.id` · índice |  | Ambiente → eng_ambientes.id |
| `data` | DATE | sim |  |  | Data |
| `responsavel_id` | INTEGER | sim | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `perfil` | VARCHAR(12) | sim |  |  | Perfil |
| `categoria` | VARCHAR(22) | sim |  |  | Categoria |
| `responsabilidade` | VARCHAR(12) | sim |  |  | Responsabilidade |
| `descricao` | TEXT | sim |  |  | Descrição |
| `evidencia` | VARCHAR(255) | não |  |  | Evidencia |
| `versao_anterior` | VARCHAR(20) | sim |  |  | Versão anterior |
| `versao_nova` | VARCHAR(20) | sim |  |  | Versão nova |
| `impacto` | TEXT | não |  |  | Impacto |
| `estado` | VARCHAR(12) | sim | · índice | REGISTRADA | Situação no fluxo. EM_ANALISE / APLICADA / DESCARTADA |
| `estado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Estado por → usuarios.id |
| `estado_em` | DATETIME | não |  |  | Estado em |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### eng_ambiente_eletros

Eng ambiente eletros

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ambiente_id` | INTEGER | sim | FK → `eng_ambientes.id` (ao excluir: CASCADE) · índice |  | Ambiente → eng_ambientes.id |
| `tipo_eletro_id` | INTEGER | sim | FK → `eng_tipos_eletro.id` |  | Tipo eletro → eng_tipos_eletro.id |
| `modelo` | VARCHAR(120) | não |  |  | Modelo |

### eng_ambiente_respostas

Eng ambiente respostas

Únicas em conjunto: (ambiente_id, item_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ambiente_id` | INTEGER | sim | FK → `eng_ambientes.id` (ao excluir: CASCADE) · índice |  | Ambiente → eng_ambientes.id |
| `item_id` | INTEGER | sim | FK → `eng_checklist_itens.id` |  | Item → eng_checklist_itens.id |
| `resposta` | VARCHAR(3) | não |  |  | Resposta. SIM / NAO / vazio (o checklist comercial é opcional) |
| `observacao` | VARCHAR(255) | não |  |  | Observação |

### eng_ambientes

Ambiente do contrato, com checklist comercial, aptidão e situação técnica própria.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `eng_contratos.id` (ao excluir: CASCADE) · índice |  | Contrato → eng_contratos.id |
| `ordem` | INTEGER | sim |  | 1 | Ordem |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `valor` | NUMERIC(15, 2) | não |  |  | Valor |
| `previsao` | DATE | não |  |  | Previsão |
| `observacao` | TEXT | não |  |  | Observação |
| `reaproveitamento` | VARCHAR(250) | não |  |  | Reaproveitamento. móveis, eletros e bancadas reaproveitados |
| `apto` | BOOLEAN | sim |  | True | Apto |
| `impedimentos` | TEXT | não |  |  | Impedimentos. requisitos respondidos "Não", um por linha |
| `situacao` | VARCHAR(18) | sim | · índice | CADASTRADO | Situação |
| `solicitacao_ativa_id` | INTEGER | não | · índice |  | Solicitação ativa. eng_solicitacoes.id |
| `precisa_revisao` | BOOLEAN | sim |  | False | Precisa revisao. não conformidade: o comercial revisa antes |
| `motivo_revisao` | TEXT | não |  |  | Motivo revisao |
| `vistoria_aprovada_em` | DATETIME | não |  |  | Vistoria aprovada em |
| `medicao_aprovada_em` | DATETIME | não |  |  | Medicao aprovada em |
| `passado_em` | DATETIME | não |  |  | Passado em |
| `passagem_id` | INTEGER | não |  |  | Passagem. eng_passagens.id do lote em que foi passado |
| `alterado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Alterado por → usuarios.id |
| `alterado_em` | DATETIME | não |  |  | Alterado em |
| `ambiente_comercial_id` | INTEGER | não | FK → `cml_ambientes.id` · índice |  | Ambiente comercial → cml_ambientes.id |

### eng_apontamentos

Eng apontamentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `revisao_id` | INTEGER | sim | FK → `eng_revisoes.id` (ao excluir: CASCADE) · índice |  | Revisao → eng_revisoes.id |
| `item` | VARCHAR(120) | sim |  |  | Item |
| `gravidade` | VARCHAR(8) | sim |  |  | Gravidade. CRITICA / MAIOR / MENOR |
| `localizacao` | VARCHAR(150) | sim |  |  | Localizacao |
| `descricao` | TEXT | sim |  |  | Descrição |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `estado` | VARCHAR(15) | sim |  | ABERTO | Situação no fluxo. ABERTO / CORRIGIDO / ACEITO_RESSALVA |
| `tratativa` | TEXT | não |  |  | Tratativa |
| `tratado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Tratado por → usuarios.id |
| `tratado_em` | DATETIME | não |  |  | Tratado em |
| `registrado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Registrado por → usuarios.id |
| `registrado_em` | DATETIME | sim |  |  | Registrado em |

### eng_briefings

Eng briefings

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `eng_contratos.id` · índice |  | Contrato → eng_contratos.id |
| `numero` | INTEGER | sim |  | 1 | Número. versão do briefing |
| `estilo` | VARCHAR(120) | sim |  |  | Estilo |
| `moradores` | TEXT | sim |  |  | Moradores. quem usa os ambientes, rotina, necessidades especiais |
| `necessidades` | TEXT | sim |  |  | Necessidades |
| `restricoes` | TEXT | não |  |  | Restricoes |
| `orcamento_referencia` | NUMERIC(15, 2) | não |  |  | Orçamento referência |
| `prazo_desejado` | DATE | não |  |  | Prazo desejado |
| `stakeholders` | JSON | sim |  | list | Stakeholders. [{nome, papel, contato, decisor}] |
| `status` | VARCHAR(11) | sim |  | RASCUNHO | Situação. RASCUNHO / APROVADO / SUBSTITUIDO |
| `aprovado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `evidencia_aprovacao` | TEXT | não |  |  | Evidencia aprovação |
| `criado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### eng_checklist_itens

Requisito do checklist comercial (contrato em obra ou sem obra) — a gerência cria, ordena e desativa.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `contexto` | VARCHAR(10) | sim | · índice |  | Contexto. EM_OBRA / SEM_OBRA |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `ordem` | INTEGER | sim |  | 1 | Ordem |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |

### eng_configuracoes

Parâmetros da agenda por empresa (o MASTER ajusta).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK UK → `coligadas.id` |  | Empresa (coligadas.id) |
| `dias_regulares` | VARCHAR(20) | sim |  | 0,1,2 | Dias regulares. weekday(): 0 = segunda |
| `capacidade_medicao` | INTEGER | sim |  | 2 | Capacidade medicao. por conferente por dia |
| `capacidade_vistoria` | INTEGER | sim |  | 2 | Capacidade vistoria |
| `antecedencia_dias_uteis` | INTEGER | sim |  | 3 | Antecedencia dias uteis |
| `documentos_visita` | VARCHAR(200) | sim |  | CONTRATO_ASSINADO,CADERNO_VENDAS,FOLHAS_ | Documentos visita |
| `emails_habilitados` | BOOLEAN | sim |  | True | Emails habilitados |
| `atualizado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Atualizado por → usuarios.id |
| `atualizado_em` | DATETIME | não |  |  | Data e hora da última alteração |

### eng_contratos

Cadastro comercial do contrato:

Únicas em conjunto: (coligada_id, numero_cadastro)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `numero_cadastro` | VARCHAR(20) | sim | · índice |  | Número cadastro. gerado: ENG-2026-00001 |
| `numero_contrato` | VARCHAR(40) | não | · índice |  | Número contrato. único quando informado |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente (parceiros.id) |
| `tipo_venda` | VARCHAR(8) | sim |  | NORMAL | Tipo venda. NORMAL / FUTURA |
| `quantidade_ambientes` | INTEGER | não |  |  | Quantidade ambientes |
| `consultor_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Consultor → usuarios.id |
| `projetista_id` | INTEGER | não | FK → `eng_projetistas.id` |  | Projetista → eng_projetistas.id |
| `especificador` | VARCHAR(120) | não |  |  | Especificador |
| `em_obra` | BOOLEAN | sim |  |  | Em obra |
| `endereco_montagem` | VARCHAR(250) | não |  |  | Endereço montagem |
| `responsavel_obra` | VARCHAR(120) | não |  |  | Responsável obra |
| `contato_obra` | VARCHAR(80) | não |  |  | Contato obra |
| `reaproveitamento` | VARCHAR(250) | não |  |  | Reaproveitamento |
| `fechamento_outras_lojas` | VARCHAR(250) | não |  |  | Fechamento outras lojas |
| `espessura_bancada` | VARCHAR(40) | não |  |  | Espessura bancada. substitui o anexo de bancadas na completude |
| `observacao` | TEXT | não |  |  | Observação |
| `dossie_id` | INTEGER | não | FK → `cml_dossies.id` |  | Dossie → cml_dossies.id. vínculo opcional com o Comercial IJP |
| `formalizacao_id` | INTEGER | não | FK → `cml_formalizacoes.id` · índice |  | Formalizacao → cml_formalizacoes.id |
| `liberacao_etapas` | VARCHAR(10) | não |  |  | Liberacao etapas. liberação das etapas seguintes: INTEGRAL quando todos os ambientes estão aprovados; ANTECIPADA por decisão da gerência |
| `liberacao_em` | DATETIME | não |  |  | Liberacao em |
| `situacao_pasta` | VARCHAR(12) | sim |  | NAO_INICIADA | Situação pasta. passagem de pasta: NAO_INICIADA / PARCIAL / AGENDADA / REALIZADA |
| `criado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `atualizado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Atualizado por → usuarios.id |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### eng_desenvolvimentos

Eng desenvolvimentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `eng_contratos.id` · índice |  | Contrato → eng_contratos.id |
| `ambiente_id` | INTEGER | sim | FK → `eng_ambientes.id` · índice |  | Ambiente → eng_ambientes.id |
| `briefing_id` | INTEGER | sim | FK → `eng_briefings.id` |  | Briefing → eng_briefings.id |
| `projetista_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Projetista → usuarios.id |
| `status` | VARCHAR(18) | sim | · índice | EM_DESENVOLVIMENTO | Situação |
| `revisao_atual` | INTEGER | sim |  | 0 | Revisao atual. EM_DESENVOLVIMENTO / EM_CONFERENCIA / REVISAO_REQUERIDA / APROVADO / LIBERADO / AGUARDANDO_ACEITE / ACEITO / CANCELADO |
| `aprovada_numero` | INTEGER | não |  |  | Aprovada número |
| `aprovada_hash` | VARCHAR(64) | não |  |  | Aprovada hash |
| `liberado_em` | DATETIME | não |  |  | Liberado em |
| `liberado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Liberado por → usuarios.id |
| `entregue_em` | DATETIME | não |  |  | Entregue em |
| `aceito_em` | DATETIME | não |  |  | Aceito em |
| `aceite_cliente_nome` | VARCHAR(120) | não |  |  | Aceite cliente nome |
| `aceite_evidencia` | TEXT | não |  |  | Aceite evidencia |
| `aceite_registrado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Aceite registrado por → usuarios.id |
| `ressalvas` | JSON | sim |  | list | Ressalvas |
| `motivo` | TEXT | não |  |  | Motivo |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### eng_desvios

Exceção de processo autorizada pela gerência, com prazo, impacto e cumprimento.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `eng_contratos.id` · índice |  | Contrato → eng_contratos.id |
| `numero` | VARCHAR(20) | sim | · índice |  | Número. DSV-2026-00001 |
| `tipo` | VARCHAR(26) | sim |  |  | Tipo |
| `motivo` | TEXT | sim |  |  | Motivo |
| `justificativa` | TEXT | sim |  |  | Justificativa |
| `prioridade` | VARCHAR(8) | sim |  | MEDIA | Prioridade. MEDIA / ALTA / CRITICA |
| `prazo_normal` | DATE | não |  |  | Prazo normal |
| `prazo_especial` | DATE | não |  |  | Prazo especial |
| `dias_antecipados` | INTEGER | não |  |  | Dias antecipados |
| `ambientes_afetados` | TEXT | não |  |  | Ambientes afetados |
| `etapa_afetada` | VARCHAR(14) | sim |  | OUTRA | Etapa afetada |
| `impacto_agenda` | TEXT | não |  |  | Impacto agenda |
| `fila_ultrapassada` | INTEGER | sim |  | 0 | Fila ultrapassada. quantas solicitações ficaram para trás |
| `impacto_avaliado` | BOOLEAN | sim |  | False | Impacto avaliado |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `estado` | VARCHAR(12) | sim | · índice | ABERTO | Situação no fluxo. ABERTO / CONCLUIDO / CANCELADO |
| `cumpriu_prazo` | BOOLEAN | não |  |  | Cumpriu prazo |
| `concluido_em` | DATETIME | não |  |  | Concluido em |
| `criado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### eng_documentos

Anexo do contrato. Presença do arquivo ≠ validação de conteúdo (registrada à parte).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `eng_contratos.id` (ao excluir: CASCADE) · índice |  | Contrato → eng_contratos.id |
| `categoria` | VARCHAR(20) | sim | · índice |  | Categoria |
| `nome` | VARCHAR(200) | sim |  |  | Nome |
| `tipo` | VARCHAR(80) | sim |  |  | Tipo |
| `tamanho` | INTEGER | sim |  |  | Tamanho |
| `sha256` | VARCHAR(64) | sim |  |  | Sha256 |
| `conteudo` | BLOB | sim |  |  | Conteudo |
| `enviado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Enviado por → usuarios.id |
| `enviado_em` | DATETIME | sim |  |  | Enviado em |
| `validacao` | VARCHAR(10) | sim |  | PENDENTE | Validacao. PENDENTE / VALIDADO / REJEITADO |
| `validado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Validado por → usuarios.id |
| `validado_em` | DATETIME | não |  |  | Validado em |
| `observacao_validacao` | VARCHAR(255) | não |  |  | Observação validacao |

### eng_envios_offline

Eng envios offline

Únicas em conjunto: (solicitacao_id, chave_envio)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `solicitacao_id` | INTEGER | sim | FK → `eng_solicitacoes.id` · índice |  | Solicitação → eng_solicitacoes.id |
| `ambiente_id` | INTEGER | sim | FK → `eng_ambientes.id` |  | Ambiente → eng_ambientes.id |
| `chave_envio` | VARCHAR(60) | sim |  |  | Chave envio |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `recebido_em` | DATETIME | sim |  |  | Recebido em |
| `medidas_aplicadas` | INTEGER | sim |  | 0 | Medidas aplicadas |

### eng_eventos

Histórico do contrato:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `eng_contratos.id` · índice |  | Contrato → eng_contratos.id |
| `data` | DATETIME | sim | · índice |  | Data |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `perfil` | VARCHAR(12) | não |  |  | Perfil |
| `entidade` | VARCHAR(20) | sim |  |  | Entidade |
| `entidade_id` | INTEGER | não |  |  | Entidade |
| `acao` | VARCHAR(40) | sim |  |  | Acao |
| `detalhe` | TEXT | não |  |  | Detalhe |

### eng_execucao_arquivos

Arquivo de medidas, foto ou vídeo da visita (foto pode ser de um item técnico).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `execucao_id` | INTEGER | sim | FK → `eng_execucoes.id` (ao excluir: CASCADE) · índice |  | Execucao → eng_execucoes.id |
| `tipo` | VARCHAR(8) | sim |  |  | Tipo. MEDIDAS / FOTO / VIDEO |
| `item_id` | INTEGER | não | FK → `eng_checklist_itens.id` |  | Item → eng_checklist_itens.id |
| `nome` | VARCHAR(200) | sim |  |  | Nome |
| `mime` | VARCHAR(80) | sim |  |  | Mime |
| `tamanho` | INTEGER | sim |  |  | Tamanho |
| `sha256` | VARCHAR(64) | sim |  |  | Sha256 |
| `conteudo` | BLOB | sim |  |  | Conteudo |
| `enviado_em` | DATETIME | sim |  |  | Enviado em |
| `medida_chave` | VARCHAR(40) | não | · índice |  | Medida chave |

### eng_execucao_itens

Item do checklist técnico conferido na visita (Não exige motivo e foto).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `execucao_id` | INTEGER | sim | FK → `eng_execucoes.id` (ao excluir: CASCADE) · índice |  | Execucao → eng_execucoes.id |
| `item_id` | INTEGER | sim | FK → `eng_checklist_itens.id` |  | Item → eng_checklist_itens.id |
| `resposta` | VARCHAR(3) | não |  |  | Resposta. SIM / NAO |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `motivo_reprovacao` | VARCHAR(255) | não |  |  | Motivo reprovacao |

### eng_execucoes

Registro técnico do conferente para um ambiente numa visita.

Únicas em conjunto: (solicitacao_id, ambiente_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `solicitacao_id` | INTEGER | sim | FK → `eng_solicitacoes.id` · índice |  | Solicitação → eng_solicitacoes.id |
| `ambiente_id` | INTEGER | sim | FK → `eng_ambientes.id` · índice |  | Ambiente → eng_ambientes.id |
| `etapa` | VARCHAR(10) | sim |  |  | Etapa |
| `conferente_id` | INTEGER | sim | FK → `usuarios.id` |  | Conferente → usuarios.id |
| `resultado` | VARCHAR(14) | não |  |  | Resultado. CONFORME / NAO_CONFORME / PENDENTE / NAO_REALIZADO |
| `motivo_nao_realizado` | TEXT | não |  |  | Motivo nao realizado |
| `pendencias` | TEXT | não |  |  | Pendencias |
| `pendencia_impeditiva` | BOOLEAN | sim |  | False | Pendencia impeditiva |
| `observacao` | TEXT | não |  |  | Observação |
| `acesso_tipo` | VARCHAR(20) | não |  |  | Acesso tipo. CASA / APARTAMENTO / SALA_COMERCIAL / OUTRO |
| `acesso_pavimento` | VARCHAR(20) | não |  |  | Acesso pavimento |
| `acesso_elevador` | BOOLEAN | não |  |  | Acesso elevador |
| `acesso_escada` | BOOLEAN | não |  |  | Acesso escada |
| `acesso_porta_largura_mm` | INTEGER | não |  |  | Acesso porta largura mm |
| `acesso_observacao` | VARCHAR(255) | não |  |  | Acesso observação |
| `finalizado_em` | DATETIME | não |  |  | Finalizado em |
| `atualizado_em` | DATETIME | sim |  |  | Data e hora da última alteração |
| `versao` | INTEGER | sim |  | 1 | Versão |

### eng_liberacoes

Pedido de liberação antecipada das próximas etapas (LIB), com o desvio que a acompanha.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `eng_contratos.id` · índice |  | Contrato → eng_contratos.id |
| `numero` | VARCHAR(20) | sim |  |  | Número. LIB-2026-00001 |
| `aprovados` | TEXT | sim |  |  | Aprovados. nomes, no momento do pedido |
| `pendentes` | TEXT | sim |  |  | Pendentes |
| `justificativa` | TEXT | sim |  |  | Justificativa |
| `estado` | VARCHAR(18) | sim | · índice | AGUARDANDO_GERENTE | Situação no fluxo. APROVADA / RECUSADA |
| `desvio_id` | INTEGER | não | FK → `eng_desvios.id` |  | Desvio → eng_desvios.id |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `decisao_por_id` | INTEGER | não | FK → `usuarios.id` |  | Decisao por → usuarios.id |
| `decisao_em` | DATETIME | não |  |  | Decisao em |
| `parecer` | TEXT | não |  |  | Parecer |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### eng_medidas

Linha de medida: título até 80 caracteres e valor em milímetros (até 30 por item).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `execucao_id` | INTEGER | sim | FK → `eng_execucoes.id` (ao excluir: CASCADE) · índice |  | Execucao → eng_execucoes.id |
| `item_id` | INTEGER | não | FK → `eng_checklist_itens.id` |  | Item → eng_checklist_itens.id. medida complementar do item |
| `ordem` | INTEGER | sim |  | 1 | Ordem |
| `titulo` | VARCHAR(80) | sim |  |  | Título |
| `valor_mm` | NUMERIC(10, 1) | sim |  |  | Valor mm |
| `chave` | VARCHAR(40) | não | · índice |  | Chave |
| `parede` | VARCHAR(40) | não |  |  | Parede. parede, vão ou ponto medido |

### eng_passagem_ambientes

Eng passagem ambientes

Únicas em conjunto: (passagem_id, ambiente_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `passagem_id` | INTEGER | sim | FK → `eng_passagens.id` (ao excluir: CASCADE) · índice |  | Passagem → eng_passagens.id |
| `ambiente_id` | INTEGER | sim | FK → `eng_ambientes.id` · índice |  | Ambiente → eng_ambientes.id |

### eng_passagens

Passagem de pasta para a conferência técnica:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `eng_contratos.id` · índice |  | Contrato → eng_contratos.id |
| `numero` | VARCHAR(20) | sim |  |  | Número. PAS-2026-00001 |
| `tipo` | VARCHAR(8) | sim |  |  | Tipo. INTEGRAL / PARCIAL |
| `estado` | VARCHAR(18) | sim | · índice |  | Situação no fluxo. PARCIAL: AGUARDANDO_GERENTE → APROVADA → AGENDADA → REALIZADA; INTEGRAL: AGENDADA → REALIZADA |
| `data_agendada` | DATE | não |  |  | Data agendada |
| `observacao` | TEXT | não |  |  | Observação |
| `justificativa` | TEXT | não |  |  | Justificativa |
| `desvio_id` | INTEGER | não | FK → `eng_desvios.id` |  | Desvio → eng_desvios.id |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `decisao_por_id` | INTEGER | não | FK → `usuarios.id` |  | Decisao por → usuarios.id |
| `decisao_em` | DATETIME | não |  |  | Decisao em |
| `parecer` | TEXT | não |  |  | Parecer |
| `realizada_em` | DATETIME | não |  |  | Realizada em |
| `realizada_por_id` | INTEGER | não | FK → `usuarios.id` |  | Realizada por → usuarios.id |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### eng_pendencias_tecnicas

Eng pendencias tecnicas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `desenvolvimento_id` | INTEGER | sim | FK → `eng_desenvolvimentos.id` (ao excluir: CASCADE) · índice |  | Desenvolvimento → eng_desenvolvimentos.id |
| `descricao` | TEXT | sim |  |  | Descrição |
| `prazo` | DATE | sim |  |  | Prazo |
| `critica` | BOOLEAN | sim |  | False | Critica |
| `estado` | VARCHAR(9) | sim |  | ABERTA | Situação no fluxo. ABERTA / RESOLVIDA / CANCELADA |
| `evidencia` | TEXT | não |  |  | Evidencia |
| `registrada_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Registrada por → usuarios.id |
| `registrada_em` | DATETIME | sim |  |  | Registrada em |
| `resolvida_por_id` | INTEGER | não | FK → `usuarios.id` |  | Resolvida por → usuarios.id |
| `resolvida_em` | DATETIME | não |  |  | Resolvida em |

### eng_projetistas

Projetista do contrato (independente do cadastro de usuário).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `email` | VARCHAR(160) | não |  |  | E-mail |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### eng_reaberturas

Reabertura de ambiente aprovado:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ambiente_id` | INTEGER | sim | FK → `eng_ambientes.id` (ao excluir: CASCADE) · índice |  | Ambiente → eng_ambientes.id |
| `tipo` | VARCHAR(22) | sim |  |  | Tipo. MEDICAO / VISTORIA_E_MEDICAO |
| `motivo` | TEXT | sim |  |  | Motivo |
| `situacao_anterior` | VARCHAR(18) | sim |  |  | Situação anterior |
| `vistoria_aprovada_em` | DATETIME | não |  |  | Vistoria aprovada em |
| `medicao_aprovada_em` | DATETIME | não |  |  | Medicao aprovada em |
| `reaberto_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Reaberto por → usuarios.id |
| `reaberto_em` | DATETIME | sim |  |  | Reaberto em |

### eng_reagendamentos

Remarcação: aplicada na hora, ou aguardando a gerência quando a nova data foge do calendário regular.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `solicitacao_id` | INTEGER | sim | FK → `eng_solicitacoes.id` (ao excluir: CASCADE) · índice |  | Solicitação → eng_solicitacoes.id |
| `categoria` | VARCHAR(28) | sim |  |  | Categoria |
| `motivo` | TEXT | sim |  |  | Motivo |
| `data_anterior` | DATE | não |  |  | Data anterior |
| `hora_anterior` | TIME | não |  |  | Hora anterior |
| `nova_data` | DATE | sim |  |  | Nova data |
| `nova_hora` | TIME | sim |  |  | Nova hora |
| `conferente_id` | INTEGER | não | FK → `usuarios.id` |  | Conferente → usuarios.id |
| `situacao` | VARCHAR(18) | sim |  | APLICADO | Situação. APLICADO / AGUARDANDO_GERENTE / RECUSADO |
| `proposto_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Proposto por → usuarios.id |
| `proposto_em` | DATETIME | sim |  |  | Proposto em |
| `decidido_por_id` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |

### eng_revisoes

technical_reviews: revisão N. Submetida, não muda mais (documento, itens e hash congelados).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `desenvolvimento_id` | INTEGER | sim | FK → `eng_desenvolvimentos.id` (ao excluir: CASCADE) · índice |  | Desenvolvimento → eng_desenvolvimentos.id |
| `numero` | INTEGER | sim |  |  | Número |
| `versao_descritivo` | VARCHAR(120) | não |  |  | Versão descritivo |
| `motivo` | TEXT | não |  |  | Motivo. por que esta revisão existe (correção, mudança após aceite) |
| `documento_nome` | VARCHAR(200) | não |  |  | Documento nome |
| `documento_tipo` | VARCHAR(100) | não |  |  | Documento tipo |
| `documento_tamanho` | INTEGER | não |  |  | Documento tamanho |
| `documento_sha256` | VARCHAR(64) | não |  |  | Documento sha256 |
| `documento` | BLOB | não |  |  | Documento |
| `itens` | JSON | sim |  | list | Itens |
| `autor_id` | INTEGER | sim | FK → `usuarios.id` |  | Autor → usuarios.id. [{codigo, descricao, material, acabamento, largura_mm, altura_mm, profundidade_mm, eletrica, observacao}] |
| `status` | VARCHAR(10) | sim |  | ELABORACAO | Situação. ELABORACAO / SUBMETIDA / DEVOLVIDA / APROVADA / SUPERADA |
| `submetida_em` | DATETIME | não |  |  | Submetida em |
| `revisor_id` | INTEGER | não | FK → `usuarios.id` |  | Revisor → usuarios.id |
| `decidida_em` | DATETIME | não |  |  | Decidida em |
| `parecer` | TEXT | não |  |  | Parecer |
| `hash_aprovado` | VARCHAR(64) | não |  |  | Hash aprovado |

### eng_solicitacao_ambientes

Eng solicitação ambientes

Únicas em conjunto: (solicitacao_id, ambiente_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `solicitacao_id` | INTEGER | sim | FK → `eng_solicitacoes.id` (ao excluir: CASCADE) · índice |  | Solicitação → eng_solicitacoes.id |
| `ambiente_id` | INTEGER | sim | FK → `eng_ambientes.id` · índice |  | Ambiente → eng_ambientes.id |

### eng_solicitacoes

Pedido de vistoria ou medição para um conjunto de ambientes.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `eng_contratos.id` · índice |  | Contrato → eng_contratos.id |
| `numero` | VARCHAR(20) | sim | · índice |  | Número. SOL-2026-00001 |
| `etapa` | VARCHAR(10) | sim | · índice |  | Etapa. VISTORIA / MEDICAO (a conferência pode converter) |
| `etapa_solicitada` | VARCHAR(10) | sim |  |  | Etapa solicitada |
| `tipo` | VARCHAR(10) | sim |  |  | Tipo. COMPLETA / PARCIAL / PENDENTES |
| `estado` | VARCHAR(20) | sim | · índice | AGUARDANDO_LIDER | Situação no fluxo |
| `data_desejada` | DATE | sim |  |  | Data desejada |
| `hora_desejada` | TIME | sim |  |  | Hora desejada |
| `data_confirmada` | DATE | não | · índice |  | Data confirmada |
| `hora_confirmada` | TIME | não |  |  | Hora confirmada |
| `conferente_id` | INTEGER | não | FK → `usuarios.id` · índice |  | Conferente → usuarios.id |
| `excecao_parcial` | BOOLEAN | sim |  | False | Excecao parcial. exceções que pedem a gerência |
| `excecao_calendario` | BOOLEAN | sim |  | False | Excecao calendario |
| `excecao_antecedencia` | BOOLEAN | sim |  | False | Excecao antecedencia |
| `justificativa` | TEXT | não |  |  | Justificativa |
| `desvio_id` | INTEGER | não |  |  | Desvio. eng_desvios.id que autoriza a exceção (autorização prévia) |
| `decisao_por_id` | INTEGER | não | FK → `usuarios.id` |  | Decisao por → usuarios.id |
| `decisao_em` | DATETIME | não |  |  | Decisao em |
| `parecer` | TEXT | não |  |  | Parecer |
| `origem_id` | INTEGER | não | FK → `eng_solicitacoes.id` |  | Origem → eng_solicitacoes.id. "pendentes" de uma visita |
| `reagendamentos` | INTEGER | sim |  | 0 | Reagendamentos |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `confirmada_por_id` | INTEGER | não | FK → `usuarios.id` |  | Confirmada por → usuarios.id |
| `iniciada_em` | DATETIME | não |  |  | Iniciada em |
| `concluida_em` | DATETIME | não |  |  | Concluida em |
| `motivo_cancelamento` | TEXT | não |  |  | Motivo cancelamento |
| `observacao` | TEXT | não |  |  | Observação |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### eng_tipos_eletro

Eng tipos eletro

Únicas em conjunto: (coligada_id, nome)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
