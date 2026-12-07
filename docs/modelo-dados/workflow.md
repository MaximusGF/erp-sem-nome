# Workflow e aprovações

20 tabelas, 228 colunas, 58 chaves estrangeiras. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#WORKFLOW)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`chat_conversas`](#chat-conversas) | Chat conversas | 7 |
| [`chat_mensagens`](#chat-mensagens) | Chat mensagens | 7 |
| [`chat_participantes`](#chat-participantes) | Chat participantes | 8 |
| [`wkf_delegacoes`](#wkf-delegacoes) | Substituto de um aprovador por período, com limite de valor e escopo (ERP-0348). | 18 |
| [`wkf_documentos_fluxo`](#wkf-documentos-fluxo) | Um documento governado por um fluxo desenhado: | 11 |
| [`wkf_estados`](#wkf-estados) | Estado de um fluxo desenhado no editor. | 9 |
| [`wkf_eventos`](#wkf-eventos) | Trilha imutável da instância (ERP-0353): | 9 |
| [`wkf_excecoes`](#wkf-excecoes) | Override autorizado de uma regra bloqueadora, com prazo, evidência e uso registrado (ERP-0350). | 15 |
| [`wkf_execucoes_rotina`](#wkf-execucoes-rotina) | Cada rodada de uma rotina agendada (escalonamento, outbox, expiração), com o resultado. | 10 |
| [`wkf_formularios`](#wkf-formularios) | Formulário montado no designer: | 9 |
| [`wkf_instancias`](#wkf-instancias) | Documento em tramitação (ERP-0351: | 20 |
| [`wkf_niveis_alcada`](#wkf-niveis-alcada) | Nível de aprovação do processo (ERP-0345: | 14 |
| [`wkf_notificacoes`](#wkf-notificacoes) | Aviso ao usuário (tarefa pendente, prazo vencido, documento decidido). | 14 |
| [`wkf_passos_fluxo`](#wkf-passos-fluxo) | Wkf passos fluxo | 9 |
| [`wkf_pendencias`](#wkf-pendencias) | Wkf pendencias | 16 |
| [`wkf_preferencias_notificacao`](#wkf-preferencias-notificacao) | V10-MEU-08: o usuário silencia um tipo de aviso ou pede resumo; aviso CRITICO nunca é silenciado. | 6 |
| [`wkf_processos`](#wkf-processos) | Fluxo versionado de um tipo de documento (ERP-0343: | 12 |
| [`wkf_respostas_formulario`](#wkf-respostas-formulario) | Wkf respostas formulario | 8 |
| [`wkf_tarefas`](#wkf-tarefas) | Uma etapa de aprovação da instância (ERP-0346/0347: | 17 |
| [`wkf_transicoes`](#wkf-transicoes) | Ação que leva de um estado a outro, com condição sobre os dados do documento e quem pode executá-la. | 9 |

## Diagrama de entidades e relacionamentos

Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário abaixo. Caixas com `externa` são tabelas de outro módulo. Linha `||--o{`: a ligação é obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

![Diagrama ER: Workflow e aprovações](diagramas/workflow.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    chat_conversas {
        int id PK
        int dossie_id FK
        int eng_contrato_id FK
        int criada_por_id FK
    }
    chat_mensagens {
        int id PK
        int conversa_id FK
        int autor_id FK
    }
    chat_participantes {
        int id PK
        int conversa_id FK
        int usuario_id FK
        int adicionado_por_id FK
    }
    wkf_delegacoes {
        int id PK
        int coligada_id FK
        int usuario_origem_id FK
        int substituto_id FK
        int processo_id FK
        int criada_por_id FK
        int aprovada_por_id FK
        int revogada_por_id FK
    }
    wkf_documentos_fluxo {
        int id PK
        int processo_id FK
        int coligada_id FK
    }
    wkf_estados {
        int id PK
        int processo_id FK
        int responsavel_perfil_id FK
    }
    wkf_eventos {
        int id PK
        int instancia_id FK
        int usuario_id FK
    }
    wkf_excecoes {
        int id PK
        int coligada_id FK
        int solicitante_id FK
        int aprovador_id FK
    }
    wkf_execucoes_rotina {
        int id PK
    }
    wkf_formularios {
        int id PK
    }
    wkf_instancias {
        int id PK
        int processo_id FK
        int coligada_id FK
        int filial_id FK
        int centro_custo_id FK
        int natureza_id FK
        int solicitante_id FK
    }
    wkf_niveis_alcada {
        int id PK
        int processo_id FK
        int coligada_id FK
        int perfil_id FK
        int aprovador_id FK
        int centro_custo_id FK
        int natureza_id FK
    }
    wkf_notificacoes {
        int id PK
        int usuario_id FK
    }
    wkf_passos_fluxo {
        int id PK
        int documento_fluxo_id FK
        int usuario_id FK
        int resposta_formulario_id FK
    }
    wkf_pendencias {
        int id PK
        int coligada_id FK
        int responsavel_id FK
        int encerrada_por FK
    }
    wkf_preferencias_notificacao {
        int id PK
        int usuario_id FK
    }
    wkf_processos {
        int id PK
    }
    wkf_respostas_formulario {
        int id PK
        int formulario_id FK
        int usuario_id FK
    }
    wkf_tarefas {
        int id PK
        int instancia_id FK
        int nivel_id FK
        int perfil_id FK
        int aprovador_id FK
        int decidido_por_id FK
        int por_delegacao_de_id FK
        int escalonada_de_id FK
        int reivindicada_por_id FK
        int perfil_origem_id FK
    }
    wkf_transicoes {
        int id PK
        int processo_id FK
        int perfil_id FK
        int formulario_id FK
    }
    centros_custo {
        externa contabil
    }
    cml_dossies {
        externa comercial
    }
    coligadas {
        externa nucleo
    }
    eng_contratos {
        externa engenharia
    }
    filiais {
        externa nucleo
    }
    naturezas_financeiras {
        externa cadastros
    }
    perfis {
        externa seguranca
    }
    usuarios {
        externa nucleo
    }
    usuarios ||--o{ chat_conversas : "criada_por_id"
    cml_dossies |o--o{ chat_conversas : "dossie_id"
    eng_contratos |o--o{ chat_conversas : "eng_contrato_id"
    usuarios ||--o{ chat_mensagens : "autor_id"
    chat_conversas ||--o{ chat_mensagens : "conversa_id"
    usuarios |o--o{ chat_participantes : "adicionado_por_id"
    chat_conversas ||--o{ chat_participantes : "conversa_id"
    usuarios ||--o{ chat_participantes : "usuario_id"
    usuarios |o--o{ wkf_delegacoes : "aprovada_por_id"
    coligadas ||--o{ wkf_delegacoes : "coligada_id"
    usuarios |o--o{ wkf_delegacoes : "criada_por_id"
    wkf_processos |o--o{ wkf_delegacoes : "processo_id"
    usuarios |o--o{ wkf_delegacoes : "revogada_por_id"
    usuarios ||--o{ wkf_delegacoes : "substituto_id"
    usuarios ||--o{ wkf_delegacoes : "usuario_origem_id"
    coligadas ||--o{ wkf_documentos_fluxo : "coligada_id"
    wkf_processos ||--o{ wkf_documentos_fluxo : "processo_id"
    wkf_processos ||--o{ wkf_estados : "processo_id"
    perfis |o--o{ wkf_estados : "responsavel_perfil_id"
    wkf_instancias ||--o{ wkf_eventos : "instancia_id"
    usuarios |o--o{ wkf_eventos : "usuario_id"
    usuarios |o--o{ wkf_excecoes : "aprovador_id"
    coligadas ||--o{ wkf_excecoes : "coligada_id"
    usuarios ||--o{ wkf_excecoes : "solicitante_id"
    centros_custo |o--o{ wkf_instancias : "centro_custo_id"
    coligadas ||--o{ wkf_instancias : "coligada_id"
    filiais |o--o{ wkf_instancias : "filial_id"
    naturezas_financeiras |o--o{ wkf_instancias : "natureza_id"
    wkf_processos ||--o{ wkf_instancias : "processo_id"
    usuarios ||--o{ wkf_instancias : "solicitante_id"
    usuarios |o--o{ wkf_niveis_alcada : "aprovador_id"
    centros_custo |o--o{ wkf_niveis_alcada : "centro_custo_id"
    coligadas ||--o{ wkf_niveis_alcada : "coligada_id"
    naturezas_financeiras |o--o{ wkf_niveis_alcada : "natureza_id"
    perfis |o--o{ wkf_niveis_alcada : "perfil_id"
    wkf_processos ||--o{ wkf_niveis_alcada : "processo_id"
    usuarios ||--o{ wkf_notificacoes : "usuario_id"
    wkf_documentos_fluxo ||--o{ wkf_passos_fluxo : "documento_fluxo_id"
    wkf_respostas_formulario |o--o{ wkf_passos_fluxo : "resposta_formulario_id"
    usuarios |o--o{ wkf_passos_fluxo : "usuario_id"
    coligadas ||--o{ wkf_pendencias : "coligada_id"
    usuarios |o--o{ wkf_pendencias : "encerrada_por"
    usuarios ||--o{ wkf_pendencias : "responsavel_id"
    usuarios ||--o{ wkf_preferencias_notificacao : "usuario_id"
    wkf_formularios ||--o{ wkf_respostas_formulario : "formulario_id"
    usuarios |o--o{ wkf_respostas_formulario : "usuario_id"
    usuarios |o--o{ wkf_tarefas : "aprovador_id"
    usuarios |o--o{ wkf_tarefas : "decidido_por_id"
    wkf_tarefas |o--o{ wkf_tarefas : "escalonada_de_id"
    wkf_instancias ||--o{ wkf_tarefas : "instancia_id"
    wkf_niveis_alcada |o--o{ wkf_tarefas : "nivel_id"
    perfis |o--o{ wkf_tarefas : "perfil_id"
    perfis |o--o{ wkf_tarefas : "perfil_origem_id"
    usuarios |o--o{ wkf_tarefas : "por_delegacao_de_id"
    usuarios |o--o{ wkf_tarefas : "reivindicada_por_id"
    wkf_formularios |o--o{ wkf_transicoes : "formulario_id"
    perfis |o--o{ wkf_transicoes : "perfil_id"
    wkf_processos ||--o{ wkf_transicoes : "processo_id"
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `chat_conversas` | `criada_por_id` | `usuarios` | Empresas e filiais |
| `chat_conversas` | `dossie_id` | `cml_dossies` | Comercial, CRM e serviços |
| `chat_conversas` | `eng_contrato_id` | `eng_contratos` | Engenharia (projetos executivos e obras) |
| `chat_mensagens` | `autor_id` | `usuarios` | Empresas e filiais |
| `chat_participantes` | `adicionado_por_id` | `usuarios` | Empresas e filiais |
| `chat_participantes` | `usuario_id` | `usuarios` | Empresas e filiais |
| `wkf_delegacoes` | `aprovada_por_id` | `usuarios` | Empresas e filiais |
| `wkf_delegacoes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `wkf_delegacoes` | `criada_por_id` | `usuarios` | Empresas e filiais |
| `wkf_delegacoes` | `revogada_por_id` | `usuarios` | Empresas e filiais |
| `wkf_delegacoes` | `substituto_id` | `usuarios` | Empresas e filiais |
| `wkf_delegacoes` | `usuario_origem_id` | `usuarios` | Empresas e filiais |
| `wkf_documentos_fluxo` | `coligada_id` | `coligadas` | Empresas e filiais |
| `wkf_estados` | `responsavel_perfil_id` | `perfis` | Segurança (perfis e governança de acessos) |
| `wkf_eventos` | `usuario_id` | `usuarios` | Empresas e filiais |
| `wkf_excecoes` | `aprovador_id` | `usuarios` | Empresas e filiais |
| `wkf_excecoes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `wkf_excecoes` | `solicitante_id` | `usuarios` | Empresas e filiais |
| `wkf_instancias` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `wkf_instancias` | `coligada_id` | `coligadas` | Empresas e filiais |
| `wkf_instancias` | `filial_id` | `filiais` | Empresas e filiais |
| `wkf_instancias` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `wkf_instancias` | `solicitante_id` | `usuarios` | Empresas e filiais |
| `wkf_niveis_alcada` | `aprovador_id` | `usuarios` | Empresas e filiais |
| `wkf_niveis_alcada` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `wkf_niveis_alcada` | `coligada_id` | `coligadas` | Empresas e filiais |
| `wkf_niveis_alcada` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `wkf_niveis_alcada` | `perfil_id` | `perfis` | Segurança (perfis e governança de acessos) |
| `wkf_notificacoes` | `usuario_id` | `usuarios` | Empresas e filiais |
| `wkf_passos_fluxo` | `usuario_id` | `usuarios` | Empresas e filiais |
| `wkf_pendencias` | `coligada_id` | `coligadas` | Empresas e filiais |
| `wkf_pendencias` | `encerrada_por` | `usuarios` | Empresas e filiais |
| `wkf_pendencias` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `wkf_preferencias_notificacao` | `usuario_id` | `usuarios` | Empresas e filiais |
| `wkf_respostas_formulario` | `usuario_id` | `usuarios` | Empresas e filiais |
| `wkf_tarefas` | `aprovador_id` | `usuarios` | Empresas e filiais |
| `wkf_tarefas` | `decidido_por_id` | `usuarios` | Empresas e filiais |
| `wkf_tarefas` | `perfil_id` | `perfis` | Segurança (perfis e governança de acessos) |
| `wkf_tarefas` | `perfil_origem_id` | `perfis` | Segurança (perfis e governança de acessos) |
| `wkf_tarefas` | `por_delegacao_de_id` | `usuarios` | Empresas e filiais |
| `wkf_tarefas` | `reivindicada_por_id` | `usuarios` | Empresas e filiais |
| `wkf_transicoes` | `perfil_id` | `perfis` | Segurança (perfis e governança de acessos) |
| `adm_execucao_tratativas` | `execucao_id` | `wkf_execucoes_rotina` | Administração técnica (entra) |

## Dicionário das tabelas

### chat_conversas

Chat conversas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `titulo` | VARCHAR(120) | sim |  |  | Título |
| `dossie_id` | INTEGER | não | FK → `cml_dossies.id` · índice |  | Dossie → cml_dossies.id. contexto opcional |
| `eng_contrato_id` | INTEGER | não | FK → `eng_contratos.id` · índice |  | Eng contrato → eng_contratos.id. chat por contrato |
| `criada_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Criada por → usuarios.id |
| `criada_em` | DATETIME | sim |  |  | Criada em |
| `ultima_mensagem_em` | DATETIME | sim | · índice |  | Última mensagem em |

### chat_mensagens

Chat mensagens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `conversa_id` | INTEGER | sim | FK → `chat_conversas.id` (ao excluir: CASCADE) · índice |  | Conversa → chat_conversas.id |
| `autor_id` | INTEGER | sim | FK → `usuarios.id` |  | Autor → usuarios.id |
| `tipo` | VARCHAR(10) | sim |  | MENSAGEM | Tipo. MENSAGEM / ENTRADA / SAIDA |
| `texto` | TEXT | sim |  |  | Texto |
| `mencoes` | VARCHAR(500) | não |  |  | Mencoes. e-mails mencionados, separados por vírgula |
| `criada_em` | DATETIME | sim |  |  | Criada em |

### chat_participantes

Chat participantes

Únicas em conjunto: (conversa_id, usuario_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `conversa_id` | INTEGER | sim | FK → `chat_conversas.id` (ao excluir: CASCADE) · índice |  | Conversa → chat_conversas.id |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Usuário (vw_usuarios.id) |
| `entrou_em` | DATETIME | sim |  |  | Entrou em |
| `adicionado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Adicionado por → usuarios.id |
| `saiu_em` | DATETIME | não |  |  | Saiu em. preenchido = fora da conversa |
| `motivo_saida` | VARCHAR(255) | não |  |  | Motivo saída |
| `lido_ate_id` | INTEGER | não |  |  | Lido ate. última mensagem lida |

### wkf_delegacoes

Substituto de um aprovador por período, com limite de valor e escopo (ERP-0348).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `usuario_origem_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Usuário origem → usuarios.id |
| `substituto_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Substituto → usuarios.id |
| `processo_id` | INTEGER | não | FK → `wkf_processos.id` |  | Processo → wkf_processos.id. vazio = todos os processos |
| `inicio` | DATE | sim |  |  | Início |
| `fim` | DATE | sim |  |  | Fim |
| `limite_valor` | NUMERIC(15, 2) | não |  |  | Limite valor |
| `justificativa` | VARCHAR(255) | sim |  |  | Justificativa |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |
| `estado` | VARCHAR(9) | sim |  | ATIVA | Situação no fluxo. PROPOSTA / ATIVA / REVOGADA |
| `criada_por_id` | INTEGER | não | FK → `usuarios.id` |  | Criada por → usuarios.id |
| `aprovada_por_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovada por → usuarios.id |
| `revogada_por_id` | INTEGER | não | FK → `usuarios.id` |  | Revogada por → usuarios.id |
| `revogada_em` | DATETIME | não |  |  | Revogada em |
| `motivo_revogacao` | VARCHAR(255) | não |  |  | Motivo revogacao |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### wkf_documentos_fluxo

Um documento governado por um fluxo desenhado:

Únicas em conjunto: (documento_tipo, documento_id, processo_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `processo_id` | INTEGER | sim | FK → `wkf_processos.id` · índice |  | Processo → wkf_processos.id |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `documento_tipo` | VARCHAR(40) | sim | · índice |  | Documento tipo |
| `documento_id` | INTEGER | sim | · índice |  | Documento |
| `estado` | VARCHAR(30) | sim |  |  | Situação no fluxo |
| `contexto` | TEXT | sim |  | {} | Contexto. dados usados nas condições |
| `prazo` | DATETIME | não |  |  | Prazo |
| `encerrado` | BOOLEAN | sim |  | False | Encerrado |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### wkf_estados

Estado de um fluxo desenhado no editor.

Únicas em conjunto: (processo_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `processo_id` | INTEGER | sim | FK → `wkf_processos.id` (ao excluir: CASCADE) · índice |  | Processo → wkf_processos.id |
| `codigo` | VARCHAR(30) | sim |  |  | Código |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `tipo` | VARCHAR(14) | sim |  | INTERMEDIARIO | Tipo |
| `responsavel_perfil_id` | INTEGER | não | FK → `perfis.id` |  | Responsável perfil → perfis.id |
| `sla_horas` | INTEGER | não |  |  | Sla horas |
| `x` | INTEGER | sim |  | 40 | X |
| `y` | INTEGER | sim |  | 40 | Y |

### wkf_eventos

Trilha imutável da instância (ERP-0353):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `instancia_id` | INTEGER | sim | FK → `wkf_instancias.id` (ao excluir: CASCADE) · índice |  | Instancia → wkf_instancias.id |
| `tarefa_id` | INTEGER | não |  |  | Tarefa |
| `data` | DATETIME | sim |  |  | Data |
| `estado_anterior` | VARCHAR(14) | não |  |  | Estado anterior |
| `acao` | VARCHAR(20) | sim |  |  | Acao |
| `estado_posterior` | VARCHAR(14) | sim |  |  | Estado posterior |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `motivo` | TEXT | não |  |  | Motivo |

### wkf_excecoes

Override autorizado de uma regra bloqueadora, com prazo, evidência e uso registrado (ERP-0350).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `regra` | VARCHAR(60) | sim | · índice |  | Regra. ex.: SEGREGACAO_SOLICITANTE |
| `documento_tipo` | VARCHAR(40) | não |  |  | Documento tipo |
| `documento_id` | INTEGER | não |  |  | Documento |
| `justificativa` | TEXT | sim |  |  | Justificativa |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `validade` | DATE | sim |  |  | Validade |
| `limite_valor` | NUMERIC(15, 2) | não |  |  | Limite valor |
| `evidencia` | VARCHAR(255) | não |  |  | Evidencia |
| `usada_em` | DATETIME | não |  |  | Usada em |
| `revogada` | BOOLEAN | sim |  | False | Revogada |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### wkf_execucoes_rotina

Cada rodada de uma rotina agendada (escalonamento, outbox, expiração), com o resultado.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `rotina` | VARCHAR(40) | sim | · índice |  | Rotina |
| `inicio` | DATETIME | sim | · índice |  | Início |
| `fim` | DATETIME | não |  |  | Fim |
| `sucesso` | BOOLEAN | sim |  | False | Sucesso |
| `origem` | VARCHAR(10) | sim |  | AGENDA | Origem. AGENDA / MANUAL |
| `resultado` | TEXT | não |  |  | Resultado |
| `itens_processados` | INTEGER | não |  |  | Itens processados |
| `excecoes` | INTEGER | não |  |  | Excecoes |
| `minutos_poupados` | DOUBLE | não |  |  | Minutos poupados |

### wkf_formularios

Formulário montado no designer:

Únicas em conjunto: (codigo, versao)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(30) | sim | · índice |  | Código |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `descricao` | VARCHAR(255) | não |  |  | Descrição |
| `campos` | TEXT | sim |  |  | Campos. JSON: [{nome, rotulo, tipo, obrigatorio, opcoes, minimo, maximo}] |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### wkf_instancias

Documento em tramitação (ERP-0351:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `processo_id` | INTEGER | sim | FK → `wkf_processos.id` · índice |  | Processo → wkf_processos.id |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | não | FK → `filiais.id` |  | Filial (filiais.id) |
| `documento_tipo` | VARCHAR(40) | sim | · índice |  | Documento tipo |
| `documento_id` | INTEGER | sim | · índice |  | Documento |
| `documento_numero` | VARCHAR(30) | não |  |  | Documento número |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `valor` | NUMERIC(15, 2) | sim |  | 0 | Valor |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `estado` | VARCHAR(14) | sim | · índice | EM_APROVACAO | Situação no fluxo |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Solicitante → usuarios.id |
| `sequencia_atual` | INTEGER | sim |  | 0 | Sequencia atual |
| `aberta_em` | DATETIME | sim |  |  | Aberta em |
| `encerrada_em` | DATETIME | não |  |  | Encerrada em |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `doc_versao` | VARCHAR(64) | não |  |  | Doc versão. V10-MEU-01: versão/hash do documento ao abrir |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### wkf_niveis_alcada

Nível de aprovação do processo (ERP-0345:

Únicas em conjunto: (processo_id, coligada_id, sequencia)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `processo_id` | INTEGER | sim | FK → `wkf_processos.id` (ao excluir: CASCADE) · índice |  | Processo → wkf_processos.id |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `sequencia` | INTEGER | sim |  |  | Sequencia |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `perfil_id` | INTEGER | não | FK → `perfis.id` |  | Perfil → perfis.id. qualquer usuário com o perfil decide |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id. ou um aprovador nominal |
| `chefe_area` | BOOLEAN | sim |  | False | Chefe area. ou o chefe da área de quem pede (organograma) |
| `valor_minimo` | NUMERIC(15, 2) | sim |  | 0 | Valor mínimo |
| `valor_limite` | NUMERIC(15, 2) | não |  |  | Valor limite. vazio = sem teto |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `sla_horas` | INTEGER | não |  |  | Sla horas |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |

### wkf_notificacoes

Aviso ao usuário (tarefa pendente, prazo vencido, documento decidido).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Usuário (vw_usuarios.id) |
| `tipo` | VARCHAR(30) | sim |  |  | Tipo |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `mensagem` | VARCHAR(500) | sim |  |  | Mensagem |
| `link` | VARCHAR(200) | não |  |  | Link |
| `criada_em` | DATETIME | sim | · índice |  | Criada em |
| `lida_em` | DATETIME | não |  |  | Lida em |
| `email_enviado` | BOOLEAN | sim |  | False | Email enviado |
| `chave` | VARCHAR(80) | não | · índice |  | Chave. evita repetir o mesmo aviso |
| `severidade` | VARCHAR(8) | sim |  | INFO | Severidade. INFO / AVISO / CRITICA |
| `origem_tipo` | VARCHAR(30) | não | · índice |  | Origem tipo |
| `origem_id` | INTEGER | não | · índice |  | Origem |
| `resolvida_em` | DATETIME | não |  |  | Resolvida em. a origem foi resolvida: aviso encerrado |

### wkf_passos_fluxo

Wkf passos fluxo

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `documento_fluxo_id` | INTEGER | sim | FK → `wkf_documentos_fluxo.id` (ao excluir: CASCADE) · índice |  | Documento fluxo → wkf_documentos_fluxo.id |
| `data` | DATETIME | sim |  |  | Data |
| `origem` | VARCHAR(30) | não |  |  | Origem |
| `destino` | VARCHAR(30) | sim |  |  | Destino |
| `acao` | VARCHAR(40) | sim |  |  | Acao |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `motivo` | TEXT | não |  |  | Motivo |
| `resposta_formulario_id` | INTEGER | não | FK → `wkf_respostas_formulario.id` |  | Resposta formulario → wkf_respostas_formulario.id |

### wkf_pendencias

Wkf pendencias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `tipo` | VARCHAR(30) | sim | · índice |  | Tipo |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `descricao` | TEXT | não |  |  | Descrição |
| `responsavel_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Responsável → usuarios.id |
| `prazo` | DATETIME | não |  |  | Prazo |
| `link` | VARCHAR(200) | não |  |  | Link |
| `origem_tipo` | VARCHAR(30) | não | · índice |  | Origem tipo |
| `origem_id` | INTEGER | não | · índice |  | Origem |
| `estado` | VARCHAR(14) | sim | · índice | ABERTA | Situação no fluxo |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `encerrada_em` | DATETIME | não |  |  | Encerrada em |
| `encerrada_por` | INTEGER | não | FK → `usuarios.id` |  | Encerrada por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### wkf_preferencias_notificacao

V10-MEU-08: o usuário silencia um tipo de aviso ou pede resumo; aviso CRITICO nunca é silenciado.

Únicas em conjunto: (usuario_id, tipo, canal)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Usuário (vw_usuarios.id) |
| `tipo` | VARCHAR(30) | sim |  |  | Tipo |
| `canal` | VARCHAR(7) | sim |  | TODOS | Canal |
| `silenciado` | BOOLEAN | sim |  | False | Silenciado |
| `resumo` | BOOLEAN | sim |  | False | Resumo. sem e-mail imediato (o aviso fica só no sino) |

### wkf_processos

Fluxo versionado de um tipo de documento (ERP-0343:

Únicas em conjunto: (codigo, versao)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(30) | sim | · índice |  | Código |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `entidade` | VARCHAR(40) | sim |  |  | Entidade. documento que o fluxo governa (ex.: SOLICITACAO_PAGAMENTO) |
| `exige_motivo_rejeicao` | BOOLEAN | sim |  | True | Exige motivo rejeicao |
| `segregacao_solicitante` | BOOLEAN | sim |  | True | Segregacao solicitante. solicitante não aprova o próprio documento |
| `sla_horas_padrao` | INTEGER | sim |  | 48 | Sla horas padrao |
| `escalonar_no_vencimento` | BOOLEAN | sim |  | True | Escalonar no vencimento |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### wkf_respostas_formulario

Wkf respostas formulario

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `formulario_id` | INTEGER | sim | FK → `wkf_formularios.id` · índice |  | Formulario → wkf_formularios.id |
| `documento_tipo` | VARCHAR(40) | não |  |  | Documento tipo |
| `documento_id` | INTEGER | não |  |  | Documento |
| `dados` | TEXT | sim |  |  | Dados |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### wkf_tarefas

Uma etapa de aprovação da instância (ERP-0346/0347:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `instancia_id` | INTEGER | sim | FK → `wkf_instancias.id` (ao excluir: CASCADE) · índice |  | Instancia → wkf_instancias.id |
| `nivel_id` | INTEGER | não | FK → `wkf_niveis_alcada.id` |  | Nivel → wkf_niveis_alcada.id |
| `sequencia` | INTEGER | sim |  |  | Sequencia |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `perfil_id` | INTEGER | não | FK → `perfis.id` |  | Perfil → perfis.id |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` · índice |  | Aprovador → usuarios.id |
| `estado` | VARCHAR(10) | sim | · índice | AGUARDANDO | Situação no fluxo |
| `prazo` | DATETIME | não |  |  | Prazo |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `decidido_por_id` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `por_delegacao_de_id` | INTEGER | não | FK → `usuarios.id` |  | Por delegacao de → usuarios.id |
| `comentario` | VARCHAR(255) | não |  |  | Comentario |
| `escalonada_de_id` | INTEGER | não | FK → `wkf_tarefas.id` |  | Escalonada de → wkf_tarefas.id |
| `reivindicada_por_id` | INTEGER | não | FK → `usuarios.id` |  | Reivindicada por → usuarios.id |
| `reivindicada_em` | DATETIME | não |  |  | Reivindicada em |
| `perfil_origem_id` | INTEGER | não | FK → `perfis.id` |  | Perfil origem → perfis.id |

### wkf_transicoes

Ação que leva de um estado a outro, com condição sobre os dados do documento e quem pode executá-la.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `processo_id` | INTEGER | sim | FK → `wkf_processos.id` (ao excluir: CASCADE) · índice |  | Processo → wkf_processos.id |
| `origem` | VARCHAR(30) | sim |  |  | Origem |
| `destino` | VARCHAR(30) | sim |  |  | Destino |
| `acao` | VARCHAR(40) | sim |  |  | Acao |
| `condicao` | VARCHAR(255) | não |  |  | Condição. ex.: "valor > 10000 e urgente == sim" |
| `perfil_id` | INTEGER | não | FK → `perfis.id` |  | Perfil → perfis.id |
| `exige_motivo` | BOOLEAN | sim |  | False | Exige motivo |
| `formulario_id` | INTEGER | não | FK → `wkf_formularios.id` |  | Formulario → wkf_formularios.id |
