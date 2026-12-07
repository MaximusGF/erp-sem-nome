# LGPD e compliance

13 tabelas, 237 colunas, 40 chaves estrangeiras. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#LGPD)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`lgpd_auditorias`](#lgpd-auditorias) | Plano de auditoria de compliance com testes de controle, achados, evidências e remediação. | 18 |
| [`lgpd_bases`](#lgpd-bases) | Base legal e finalidade por tratamento (LGPD art. | 23 |
| [`lgpd_consentimentos`](#lgpd-consentimentos) | Lgpd consentimentos | 15 |
| [`lgpd_due_diligences`](#lgpd-due-diligences) | Due diligence anticorrupção de terceiro (Lei 12.846/2013): | 25 |
| [`lgpd_eventos`](#lgpd-eventos) | Lgpd eventos | 12 |
| [`lgpd_evidencias`](#lgpd-evidencias) | Arquivo de evidência anexado a incidente, RIPD, auditoria, terceiro ou operador (hash conferido). | 12 |
| [`lgpd_execucoes_retencao`](#lgpd-execucoes-retencao) | Log de simulação (dry-run) ou execução de uma regra, com referência mascarada e hash do log. | 14 |
| [`lgpd_incidentes`](#lgpd-incidentes) | Lgpd incidentes | 15 |
| [`lgpd_operadores`](#lgpd-operadores) | Operador (art. 39) contratado, com DPA, local de armazenamento e cadeia de suboperadores. | 23 |
| [`lgpd_regras_retencao`](#lgpd-regras-retencao) | Regra de guarda de dados pessoais e ação ao expirar (anonimização irreversível). | 18 |
| [`lgpd_ripds`](#lgpd-ripds) | Relatório de impacto à proteção de dados (art. | 21 |
| [`lgpd_solicitacoes`](#lgpd-solicitacoes) | Lgpd solicitacoes | 22 |
| [`lgpd_tratamentos`](#lgpd-tratamentos) | Lgpd tratamentos | 19 |

## Diagrama de entidades e relacionamentos

Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário abaixo. Caixas com `externa` são tabelas de outro módulo. Linha `||--o{`: a ligação é obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

![Diagrama ER: LGPD e compliance](diagramas/lgpd.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    lgpd_auditorias {
        int id PK
        int coligada_id FK
        int responsavel_id FK
        int criado_por FK
    }
    lgpd_bases {
        int id PK
        int coligada_id FK
        int tratamento_id FK
        int responsavel_validacao_id FK
        int criado_por FK
        int validado_por FK
    }
    lgpd_consentimentos {
        int id PK
        int coligada_id FK
        int tratamento_id FK
        varchar chave_vigente UK
    }
    lgpd_due_diligences {
        int id PK
        int coligada_id FK
        int parceiro_id FK
        int decidido_por FK
        int criado_por FK
    }
    lgpd_eventos {
        int id PK
        int coligada_id FK
        int usuario_id FK
    }
    lgpd_evidencias {
        int id PK
        int coligada_id FK
        int responsavel_id FK
    }
    lgpd_execucoes_retencao {
        int id PK
        int coligada_id FK
        int regra_id FK
        int simulacao_id FK
        int executado_por FK
    }
    lgpd_incidentes {
        int id PK
        int coligada_id FK
        int tratamento_id FK
    }
    lgpd_operadores {
        int id PK
        int coligada_id FK
        int parceiro_id FK
        int criado_por FK
    }
    lgpd_regras_retencao {
        int id PK
        int coligada_id FK
        int tratamento_id FK
        int criado_por FK
    }
    lgpd_ripds {
        int id PK
        int coligada_id FK
        int tratamento_id FK
        int responsavel_id FK
        int encarregado_id FK
        int aprovado_por FK
        int criado_por FK
    }
    lgpd_solicitacoes {
        int id PK
        int coligada_id FK
        int tratamento_id FK
        varchar protocolo UK
        int responsavel_id FK
    }
    lgpd_tratamentos {
        int id PK
        int coligada_id FK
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
    coligadas ||--o{ lgpd_auditorias : "coligada_id"
    usuarios ||--o{ lgpd_auditorias : "criado_por"
    usuarios |o--o{ lgpd_auditorias : "responsavel_id"
    coligadas ||--o{ lgpd_bases : "coligada_id"
    usuarios ||--o{ lgpd_bases : "criado_por"
    usuarios |o--o{ lgpd_bases : "responsavel_validacao_id"
    lgpd_tratamentos ||--o{ lgpd_bases : "tratamento_id"
    usuarios |o--o{ lgpd_bases : "validado_por"
    coligadas ||--o{ lgpd_consentimentos : "coligada_id"
    lgpd_tratamentos ||--o{ lgpd_consentimentos : "tratamento_id"
    coligadas ||--o{ lgpd_due_diligences : "coligada_id"
    usuarios ||--o{ lgpd_due_diligences : "criado_por"
    usuarios |o--o{ lgpd_due_diligences : "decidido_por"
    parceiros |o--o{ lgpd_due_diligences : "parceiro_id"
    coligadas ||--o{ lgpd_eventos : "coligada_id"
    usuarios ||--o{ lgpd_eventos : "usuario_id"
    coligadas ||--o{ lgpd_evidencias : "coligada_id"
    usuarios ||--o{ lgpd_evidencias : "responsavel_id"
    coligadas ||--o{ lgpd_execucoes_retencao : "coligada_id"
    usuarios ||--o{ lgpd_execucoes_retencao : "executado_por"
    lgpd_regras_retencao ||--o{ lgpd_execucoes_retencao : "regra_id"
    lgpd_execucoes_retencao |o--o{ lgpd_execucoes_retencao : "simulacao_id"
    coligadas ||--o{ lgpd_incidentes : "coligada_id"
    lgpd_tratamentos ||--o{ lgpd_incidentes : "tratamento_id"
    coligadas ||--o{ lgpd_operadores : "coligada_id"
    usuarios ||--o{ lgpd_operadores : "criado_por"
    parceiros |o--o{ lgpd_operadores : "parceiro_id"
    coligadas ||--o{ lgpd_regras_retencao : "coligada_id"
    usuarios ||--o{ lgpd_regras_retencao : "criado_por"
    lgpd_tratamentos |o--o{ lgpd_regras_retencao : "tratamento_id"
    usuarios |o--o{ lgpd_ripds : "aprovado_por"
    coligadas ||--o{ lgpd_ripds : "coligada_id"
    usuarios ||--o{ lgpd_ripds : "criado_por"
    usuarios |o--o{ lgpd_ripds : "encarregado_id"
    usuarios |o--o{ lgpd_ripds : "responsavel_id"
    lgpd_tratamentos ||--o{ lgpd_ripds : "tratamento_id"
    coligadas ||--o{ lgpd_solicitacoes : "coligada_id"
    usuarios |o--o{ lgpd_solicitacoes : "responsavel_id"
    lgpd_tratamentos ||--o{ lgpd_solicitacoes : "tratamento_id"
    coligadas ||--o{ lgpd_tratamentos : "coligada_id"
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `lgpd_auditorias` | `coligada_id` | `coligadas` | Empresas e filiais |
| `lgpd_auditorias` | `criado_por` | `usuarios` | Empresas e filiais |
| `lgpd_auditorias` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `lgpd_bases` | `coligada_id` | `coligadas` | Empresas e filiais |
| `lgpd_bases` | `criado_por` | `usuarios` | Empresas e filiais |
| `lgpd_bases` | `responsavel_validacao_id` | `usuarios` | Empresas e filiais |
| `lgpd_bases` | `validado_por` | `usuarios` | Empresas e filiais |
| `lgpd_consentimentos` | `coligada_id` | `coligadas` | Empresas e filiais |
| `lgpd_due_diligences` | `coligada_id` | `coligadas` | Empresas e filiais |
| `lgpd_due_diligences` | `criado_por` | `usuarios` | Empresas e filiais |
| `lgpd_due_diligences` | `decidido_por` | `usuarios` | Empresas e filiais |
| `lgpd_due_diligences` | `parceiro_id` | `parceiros` | Cadastros |
| `lgpd_eventos` | `coligada_id` | `coligadas` | Empresas e filiais |
| `lgpd_eventos` | `usuario_id` | `usuarios` | Empresas e filiais |
| `lgpd_evidencias` | `coligada_id` | `coligadas` | Empresas e filiais |
| `lgpd_evidencias` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `lgpd_execucoes_retencao` | `coligada_id` | `coligadas` | Empresas e filiais |
| `lgpd_execucoes_retencao` | `executado_por` | `usuarios` | Empresas e filiais |
| `lgpd_incidentes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `lgpd_operadores` | `coligada_id` | `coligadas` | Empresas e filiais |
| `lgpd_operadores` | `criado_por` | `usuarios` | Empresas e filiais |
| `lgpd_operadores` | `parceiro_id` | `parceiros` | Cadastros |
| `lgpd_regras_retencao` | `coligada_id` | `coligadas` | Empresas e filiais |
| `lgpd_regras_retencao` | `criado_por` | `usuarios` | Empresas e filiais |
| `lgpd_ripds` | `aprovado_por` | `usuarios` | Empresas e filiais |
| `lgpd_ripds` | `coligada_id` | `coligadas` | Empresas e filiais |
| `lgpd_ripds` | `criado_por` | `usuarios` | Empresas e filiais |
| `lgpd_ripds` | `encarregado_id` | `usuarios` | Empresas e filiais |
| `lgpd_ripds` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `lgpd_solicitacoes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `lgpd_solicitacoes` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `lgpd_tratamentos` | `coligada_id` | `coligadas` | Empresas e filiais |

## Dicionário das tabelas

### lgpd_auditorias

Plano de auditoria de compliance com testes de controle, achados, evidências e remediação.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(30) | sim |  |  | Código |
| `titulo` | VARCHAR(180) | sim |  |  | Título |
| `normativo` | VARCHAR(20) | sim |  |  | Normativo |
| `escopo` | TEXT | sim |  |  | Escopo |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `data_inicio` | DATE | sim |  |  | Data início |
| `data_fim` | DATE | não |  |  | Data fim |
| `testes` | JSON | sim |  | list | Testes |
| `resultado` | VARCHAR(30) | não |  |  | Resultado |
| `parecer_final` | TEXT | não |  |  | Parecer final |
| `concluida_em` | DATETIME | não |  |  | Concluida em |
| `criado_por` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `estado` | VARCHAR(20) | sim |  | PLANEJADA | Situação no fluxo |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### lgpd_bases

Base legal e finalidade por tratamento (LGPD art.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `tratamento_id` | INTEGER | sim | FK → `lgpd_tratamentos.id` · índice |  | Tratamento → lgpd_tratamentos.id |
| `processo` | VARCHAR(180) | sim |  |  | Processo |
| `finalidade_especifica` | TEXT | sim |  |  | Finalidade especifica |
| `base_legal` | VARCHAR(30) | sim |  |  | Base legal |
| `dados_sensiveis` | BOOLEAN | sim |  | False | Dados sensiveis |
| `necessidade_dados` | TEXT | sim |  |  | Necessidade dados |
| `avaliacao_legitimo_interesse` | TEXT | sim |  |  | Avaliacao legitimo interesse |
| `transferencia_internacional` | BOOLEAN | sim |  | False | Transferência internacional |
| `paises` | VARCHAR(255) | sim |  |  | Paises |
| `mecanismo_transferencia` | VARCHAR(30) | sim |  |  | Mecanismo transferência |
| `responsavel_validacao_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável validacao → usuarios.id |
| `prazo_retencao` | VARCHAR(255) | sim |  |  | Prazo retencao |
| `campos` | JSON | sim |  | list | Campos |
| `criado_por` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `validado_por` | INTEGER | não | FK → `usuarios.id` |  | Validado por → usuarios.id |
| `validado_em` | DATETIME | não |  |  | Validado em |
| `parecer_validacao` | TEXT | não |  |  | Parecer validacao |
| `estado` | VARCHAR(20) | sim |  | RASCUNHO | Situação no fluxo |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### lgpd_consentimentos

Lgpd consentimentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `tratamento_id` | INTEGER | sim | FK → `lgpd_tratamentos.id` · índice |  | Tratamento → lgpd_tratamentos.id |
| `titular_identificado` | VARCHAR(180) | sim | · índice |  | Titular identificado |
| `finalidade` | TEXT | sim |  |  | Finalidade |
| `versao_aviso` | VARCHAR(80) | sim |  |  | Versão aviso |
| `meio_captura` | VARCHAR(100) | sim |  |  | Meio captura |
| `evidencia` | VARCHAR(500) | sim |  |  | Evidencia |
| `data_consentimento` | DATETIME | não |  |  | Data consentimento |
| `data_revogacao` | DATETIME | não |  |  | Data revogacao |
| `chave_vigente` | VARCHAR(64) | não | UK |  | Chave vigente |
| `estado` | VARCHAR(20) | sim |  | PENDENTE | Situação no fluxo |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### lgpd_due_diligences

Due diligence anticorrupção de terceiro (Lei 12.846/2013):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `terceiro` | VARCHAR(180) | sim |  |  | Terceiro |
| `cnpj_cpf` | VARCHAR(14) | sim | · índice |  | Cnpj cpf |
| `parceiro_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `tipo_relacao` | VARCHAR(25) | sim |  |  | Tipo relacao |
| `beneficiario_final` | TEXT | sim |  |  | Beneficiario final |
| `declaracoes` | JSON | sim |  | dict | Declaracoes |
| `listas_restricao` | JSON | sim |  | list | Listas restricao |
| `avaliacoes` | JSON | sim |  | list | Avaliacoes |
| `score` | INTEGER | sim |  | 0 | Score |
| `risco_terceiro` | VARCHAR(10) | sim |  | BAIXO | Risco terceiro |
| `ressalvas` | TEXT | não |  |  | Ressalvas |
| `ciencia_nome` | VARCHAR(180) | não |  |  | Ciencia nome |
| `ciencia_em` | DATETIME | não |  |  | Ciencia em |
| `ciencia_evidencia` | VARCHAR(500) | não |  |  | Ciencia evidencia |
| `parecer` | TEXT | não |  |  | Parecer |
| `decidido_por` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `validade` | DATE | não |  |  | Validade |
| `criado_por` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `estado` | VARCHAR(25) | sim |  | RASCUNHO | Situação no fluxo |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### lgpd_eventos

Lgpd eventos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `entidade` | VARCHAR(30) | sim | · índice |  | Entidade |
| `entidade_id` | INTEGER | sim | · índice |  | Entidade |
| `acao` | VARCHAR(30) | sim |  |  | Acao |
| `estado_anterior` | VARCHAR(20) | não |  |  | Estado anterior |
| `estado_posterior` | VARCHAR(30) | sim |  |  | Estado posterior |
| `versao` | INTEGER | sim |  |  | Versão |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `ocorrido_em` | DATETIME | sim |  |  | Ocorrido em |
| `motivo` | TEXT | sim |  |  | Motivo |
| `evidencia` | VARCHAR(500) | não |  |  | Evidencia |

### lgpd_evidencias

Arquivo de evidência anexado a incidente, RIPD, auditoria, terceiro ou operador (hash conferido).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `entidade` | VARCHAR(30) | sim | · índice |  | Entidade |
| `entidade_id` | INTEGER | sim | · índice |  | Entidade |
| `evento` | VARCHAR(160) | sim |  |  | Evento |
| `nome` | VARCHAR(180) | sim |  |  | Nome |
| `mime` | VARCHAR(100) | sim |  |  | Mime |
| `tamanho` | INTEGER | sim |  |  | Tamanho |
| `sha256` | VARCHAR(64) | sim |  |  | Sha256 |
| `conteudo` | BLOB | não |  |  | Conteudo |
| `responsavel_id` | INTEGER | sim | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `data` | DATETIME | sim |  |  | Data |

### lgpd_execucoes_retencao

Log de simulação (dry-run) ou execução de uma regra, com referência mascarada e hash do log.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `regra_id` | INTEGER | sim | FK → `lgpd_regras_retencao.id` · índice |  | Regra → lgpd_regras_retencao.id |
| `modo` | VARCHAR(10) | sim |  |  | Modo |
| `simulacao_id` | INTEGER | não | FK → `lgpd_execucoes_retencao.id` |  | Simulacao → lgpd_execucoes_retencao.id |
| `candidatos` | INTEGER | sim |  | 0 | Candidatos |
| `elegiveis` | INTEGER | sim |  | 0 | Elegiveis |
| `anonimizados` | INTEGER | sim |  | 0 | Anonimizados |
| `bloqueados` | INTEGER | sim |  | 0 | Bloqueados |
| `itens` | JSON | sim |  | list | Itens |
| `hash_log` | VARCHAR(64) | sim |  |  | Hash log |
| `motivo` | TEXT | sim |  |  | Motivo |
| `executado_por` | INTEGER | sim | FK → `usuarios.id` |  | Executado por → usuarios.id |
| `data` | DATETIME | sim |  |  | Data |

### lgpd_incidentes

Lgpd incidentes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `tratamento_id` | INTEGER | sim | FK → `lgpd_tratamentos.id` · índice |  | Tratamento → lgpd_tratamentos.id |
| `incidente` | VARCHAR(200) | sim |  |  | Incidente |
| `data_ciencia` | DATE | sim |  |  | Data ciencia |
| `tipo_exposicao` | VARCHAR(160) | sim |  |  | Tipo exposicao |
| `titulares_potencialmente_afetados` | INTEGER | não |  |  | Titulares potencialmente afetados |
| `risco_relevante` | TEXT | sim |  | A avaliar | Risco relevante |
| `medidas_contencao` | TEXT | sim |  |  | Medidas contencao |
| `avaliacao_comunicacao` | TEXT | sim |  |  | Avaliacao comunicacao |
| `evidencia` | VARCHAR(500) | sim |  |  | Evidencia |
| `estado` | VARCHAR(20) | sim |  | ABERTO | Situação no fluxo |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### lgpd_operadores

Operador (art. 39) contratado, com DPA, local de armazenamento e cadeia de suboperadores.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `prestador` | VARCHAR(180) | sim |  |  | Prestador |
| `cnpj` | VARCHAR(14) | sim |  |  | CNPJ (só números) |
| `parceiro_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `tratamento_contratado` | TEXT | sim |  |  | Tratamento contratado |
| `categoria_dados` | TEXT | sim |  |  | Categoria dados |
| `contrato_dpa` | VARCHAR(255) | sim |  |  | Contrato dpa |
| `documento_id` | INTEGER | não |  |  | Documento. documento da biblioteca (conferido no serviço, sem acoplar as tabelas) |
| `dpa_vigencia_fim` | DATE | não |  |  | Dpa vigência fim |
| `local_armazenamento` | VARCHAR(255) | sim |  |  | Local armazenamento |
| `pais` | VARCHAR(60) | sim |  | Brasil | Pais |
| `transferencia_internacional` | BOOLEAN | sim |  | False | Transferência internacional |
| `mecanismo_transferencia` | VARCHAR(30) | sim |  |  | Mecanismo transferência |
| `suboperadores` | JSON | sim |  | list | Suboperadores |
| `medidas_seguranca` | TEXT | sim |  |  | Medidas seguranca |
| `tratamentos` | JSON | sim |  | list | Tratamentos |
| `data_revisao` | DATE | não |  |  | Data revisao |
| `criado_por` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `estado` | VARCHAR(20) | sim |  | RASCUNHO | Situação no fluxo |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### lgpd_regras_retencao

Regra de guarda de dados pessoais e ação ao expirar (anonimização irreversível).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `tratamento_id` | INTEGER | não | FK → `lgpd_tratamentos.id` |  | Tratamento → lgpd_tratamentos.id |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `entidade` | VARCHAR(15) | sim |  |  | Entidade |
| `classificacao_dado` | VARCHAR(120) | sim |  |  | Classificacao dado |
| `base_guarda` | VARCHAR(255) | sim |  |  | Base guarda |
| `prazo_meses` | INTEGER | sim |  |  | Prazo meses |
| `evento_inicio` | VARCHAR(30) | sim |  |  | Evento início |
| `acao_expirado` | VARCHAR(12) | sim |  | ANONIMIZAR | Acao expirado |
| `anonimizacao_tecnica` | VARCHAR(40) | sim |  | PSEUDONIMIZACAO_IRREVERSIVEL | Anonimizacao tecnica |
| `campos` | JSON | sim |  | list | Campos |
| `exclusao_permitida` | BOOLEAN | sim |  | False | Exclusao permitida |
| `criado_por` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `estado` | VARCHAR(20) | sim |  | RASCUNHO | Situação no fluxo |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### lgpd_ripds

Relatório de impacto à proteção de dados (art.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `tratamento_id` | INTEGER | sim | FK → `lgpd_tratamentos.id` · índice |  | Tratamento → lgpd_tratamentos.id |
| `processo` | VARCHAR(180) | sim |  |  | Processo |
| `dados_tratados` | TEXT | sim |  |  | Dados tratados |
| `necessidade` | TEXT | sim |  |  | Necessidade |
| `riscos` | JSON | sim |  | list | Riscos |
| `mitigacao` | TEXT | sim |  |  | Mitigacao |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `encarregado_id` | INTEGER | não | FK → `usuarios.id` |  | Encarregado → usuarios.id |
| `parecer_encarregado` | TEXT | não |  |  | Parecer encarregado |
| `parecer_em` | DATETIME | não |  |  | Parecer em |
| `nivel_residual` | VARCHAR(15) | não |  |  | Nivel residual |
| `decisao` | TEXT | não |  |  | Decisao |
| `aprovado_por` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `criado_por` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `estado` | VARCHAR(25) | sim |  | RASCUNHO | Situação no fluxo |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### lgpd_solicitacoes

Lgpd solicitacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `tratamento_id` | INTEGER | sim | FK → `lgpd_tratamentos.id` · índice |  | Tratamento → lgpd_tratamentos.id |
| `protocolo` | VARCHAR(40) | sim | UK |  | Protocolo |
| `titular_identificado` | VARCHAR(180) | sim |  |  | Titular identificado |
| `tipo_solicitacao` | VARCHAR(30) | sim |  |  | Tipo solicitação |
| `canal` | VARCHAR(100) | sim |  |  | Canal |
| `descricao` | TEXT | sim |  |  | Descrição |
| `data_recebimento` | DATE | sim |  |  | Data recebimento |
| `prazo_resposta` | DATE | não |  |  | Prazo resposta |
| `sistema_envolvido` | VARCHAR(100) | sim |  |  | Sistema envolvido |
| `identidade_validada` | BOOLEAN | sim |  | False | Identidade validada |
| `evidencia_identidade` | VARCHAR(500) | não |  |  | Evidencia identidade |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `providencias` | JSON | sim |  | list | Providencias |
| `resultado` | TEXT | não |  |  | Resultado |
| `evidencia_resposta` | VARCHAR(500) | não |  |  | Evidencia resposta |
| `encerrada_em` | DATETIME | não |  |  | Encerrada em |
| `estado` | VARCHAR(20) | sim |  | RECEBIDA | Situação no fluxo |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### lgpd_tratamentos

Lgpd tratamentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `processo_tratamento` | VARCHAR(180) | sim |  |  | Processo tratamento |
| `area_responsavel` | VARCHAR(120) | sim |  |  | Area responsável |
| `classificacao_risco` | VARCHAR(15) | sim |  | NAO_AVALIADO | Classificacao risco |
| `data_revisao` | DATE | não |  |  | Data revisao |
| `sistema` | VARCHAR(100) | sim |  |  | Sistema |
| `categoria_titulares` | VARCHAR(255) | sim |  |  | Categoria titulares |
| `categoria_dados` | TEXT | sim |  |  | Categoria dados |
| `finalidade` | TEXT | sim |  |  | Finalidade |
| `base_legal` | VARCHAR(255) | sim |  |  | Base legal |
| `compartilhamentos` | TEXT | sim |  |  | Compartilhamentos |
| `medidas_protecao` | TEXT | sim |  |  | Medidas protecao |
| `retencao` | TEXT | sim |  |  | Retencao |
| `campos_pessoais` | JSON | sim |  | list | Campos pessoais |
| `estado` | VARCHAR(20) | sim |  | RASCUNHO | Situação no fluxo |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
