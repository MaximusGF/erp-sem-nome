# Segurança (perfis e governança de acessos)

39 tabelas, 412 colunas, 70 chaves estrangeiras. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#SEGURANCA)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`auditoria`](#auditoria) | Trilha de acesso: logins e toda requisição que altera dados ou executa consultas. | 10 |
| [`auditoria_alteracoes`](#auditoria-alteracoes) | Log de alterações de dados (valor anterior x novo), por tabela e registro. | 9 |
| [`perfil_permissoes`](#perfil-permissoes) | Perfil permissoes | 4 |
| [`perfis`](#perfis) | Grupo de permissões de um sistema (módulo). | 9 |
| [`politica_senha`](#politica-senha) | Politica senha | 12 |
| [`seg_acessos_temporarios`](#seg-acessos-temporarios) | Perfil concedido por prazo determinado; soma às permissões até `fim` e expira pela rotina. | 16 |
| [`seg_auditoria_arquivos`](#seg-auditoria-arquivos) | claude-1 — produção: lote de linhas antigas de auditoria movido para arquivo comprimido (retenção). A faixa de ids e o SHA-256 permitem verificar a cadeia do log imutável contra a origem arquivada. | 12 |
| [`seg_bloqueios_ip`](#seg-bloqueios-ip) | claude-2 — 07/12/2026: | 11 |
| [`seg_campanhas_revisao`](#seg-campanhas-revisao) | Recertificação periódica: | 14 |
| [`seg_credenciais_tecnicas`](#seg-credenciais-tecnicas) | Credencial de integração técnica gerida pela segurança: | 20 |
| [`seg_credencial_rotacoes`](#seg-credencial-rotacoes) | Seg credencial rotacoes | 6 |
| [`seg_desligamento_sistemas`](#seg-desligamento-sistemas) | Seg desligamento sistemas | 6 |
| [`seg_desligamentos`](#seg-desligamentos) | Seg desligamentos | 16 |
| [`seg_dispositivos`](#seg-dispositivos) | Seg dispositivos | 9 |
| [`seg_erros`](#seg-erros) | claude-2 — 07/12/2026: | 12 |
| [`seg_escopos_registro`](#seg-escopos-registro) | Seg escopos registro | 12 |
| [`seg_historico_concessoes`](#seg-historico-concessoes) | Trilha de concessões e revogações de acesso, de qualquer origem. | 13 |
| [`seg_identidades_externas`](#seg-identidades-externas) | Vínculo do usuário com a identidade num IdP (sub do OIDC) ou num cliente SCIM (externalId). | 6 |
| [`seg_incidente_acoes`](#seg-incidente-acoes) | Seg incidente acoes | 7 |
| [`seg_incidentes`](#seg-incidentes) | Seg incidentes | 20 |
| [`seg_log_imutavel`](#seg-log-imutavel) | Livro encadeado por SHA-256: | 17 |
| [`seg_mfa`](#seg-mfa) | Segundo fator TOTP (RFC 6238) do usuário: | 9 |
| [`seg_politica_acesso`](#seg-politica-acesso) | Complemento da política de senha: | 10 |
| [`seg_politica_excecoes`](#seg-politica-excecoes) | Usuário dispensado temporariamente do MFA obrigatório. | 7 |
| [`seg_provedores_identidade`](#seg-provedores-identidade) | Seg provedores identidade | 23 |
| [`seg_revisao_itens`](#seg-revisao-itens) | Seg revisao itens | 13 |
| [`seg_senha_redefinicoes`](#seg-senha-redefinicoes) | Seg senha redefinicoes | 8 |
| [`seg_sessao_detalhes`](#seg-sessao-detalhes) | Dados da sessão além do token: | 9 |
| [`seg_sod_conflitos`](#seg-sod-conflitos) | Seg sod conflitos | 6 |
| [`seg_sod_excecoes`](#seg-sod-excecoes) | Exceção aprovada para um usuário acumular as funções de uma regra, com vigência obrigatória. | 13 |
| [`seg_sod_regras`](#seg-sod-regras) | Regra da matriz de segregação: | 15 |
| [`seg_solicitacao_etapas`](#seg-solicitacao-etapas) | Seg solicitação etapas | 7 |
| [`seg_solicitacoes_acesso`](#seg-solicitacoes-acesso) | Seg solicitacoes acesso | 17 |
| [`seg_sso_estados`](#seg-sso-estados) | Estado do fluxo authorization code + PKCE: | 7 |
| [`seg_sso_mapeamentos`](#seg-sso-mapeamentos) | Seg sso mapeamentos | 5 |
| [`senha_historico`](#senha-historico) | Senha histórico | 4 |
| [`sessoes`](#sessoes) | Sessoes | 9 |
| [`usuario_acessos`](#usuario-acessos) | Acesso do usuário a um sistema numa coligada: | 6 |
| [`usuario_filiais`](#usuario-filiais) | Segurança estendida: se houver registros para a coligada, o usuário só enxerga essas filiais. | 3 |

## Diagrama de entidades e relacionamentos

Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário abaixo. Caixas com `externa` são tabelas de outro módulo. Linha `||--o{`: a ligação é obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

![Diagrama ER: Segurança (perfis e governança de acessos)](diagramas/seguranca.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    auditoria {
        int id PK
    }
    auditoria_alteracoes {
        int id PK
    }
    perfil_permissoes {
        int id PK
        int perfil_id FK
    }
    perfis {
        int id PK
        int coligada_id FK
    }
    politica_senha {
        int id PK
    }
    seg_acessos_temporarios {
        int id PK
        int usuario_id FK
        int coligada_id FK
        int perfil_id FK
        int solicitacao_id FK
        int concedido_por FK
    }
    seg_auditoria_arquivos {
        int id PK
    }
    seg_bloqueios_ip {
        int id PK
    }
    seg_campanhas_revisao {
        int id PK
        int coligada_id FK
        int gestor_revisor_id FK
    }
    seg_credenciais_tecnicas {
        int id PK
        int coligada_id FK
        varchar id_credencial UK
        int provedor_id FK
        int responsavel_id FK
        int perfil_padrao_id FK
    }
    seg_credencial_rotacoes {
        int id PK
        int credencial_id FK
        int operador_id FK
    }
    seg_desligamento_sistemas {
        int id PK
        int desligamento_id FK
    }
    seg_desligamentos {
        int id PK
        int coligada_id FK
        int usuario_id FK
        int transferir_tarefas_para_id FK
        int conferente_rh_gestor_id FK
        int solicitante_id FK
    }
    seg_dispositivos {
        int id PK
        int usuario_id FK
    }
    seg_erros {
        int id PK
    }
    seg_escopos_registro {
        int id PK
        int coligada_id FK
        int perfil_id FK
        int usuario_id FK
    }
    seg_historico_concessoes {
        int id PK
        int usuario_id FK
        int coligada_id FK
        int perfil_id FK
        int autor_id FK
    }
    seg_identidades_externas {
        int id PK
        int usuario_id FK
    }
    seg_incidente_acoes {
        int id PK
        int incidente_id FK
        int responsavel_id FK
    }
    seg_incidentes {
        int id PK
        int coligada_id FK
        varchar id_incidente UK
        int responsavel_investigacao_id FK
    }
    seg_log_imutavel {
        int id PK
        int sequencia UK
    }
    seg_mfa {
        int id PK
        int usuario_id FK,UK
    }
    seg_politica_acesso {
        int id PK
        int alterado_por FK
    }
    seg_politica_excecoes {
        int id PK
        int usuario_id FK
        int autor_id FK
    }
    seg_provedores_identidade {
        int id PK
        varchar codigo UK
    }
    seg_revisao_itens {
        int id PK
        int campanha_id FK
        int usuario_id FK
        int perfil_id FK
        int decidido_por FK
    }
    seg_senha_redefinicoes {
        int id PK
        int usuario_id FK
        varchar token_hash UK
    }
    seg_sessao_detalhes {
        int id PK
        int sessao_id FK,UK
        int dispositivo_id FK
        int revogada_por FK
    }
    seg_sod_conflitos {
        int id PK
        int regra_id FK
    }
    seg_sod_excecoes {
        int id PK
        int regra_id FK
        int usuario_id FK
        int solicitante_id FK
        int aprovador_id FK
    }
    seg_sod_regras {
        int id PK
        int coligada_id FK
        int responsavel_id FK
    }
    seg_solicitacao_etapas {
        int id PK
        int solicitacao_id FK
        int aprovador_id FK
    }
    seg_solicitacoes_acesso {
        int id PK
        int coligada_id FK
        int solicitante_id FK
        int beneficiario_id FK
        int perfil_id FK
        int gestor_aprovador_id FK
        int seguranca_aprovador_id FK
    }
    seg_sso_estados {
        int id PK
        varchar state UK
        int provedor_id FK
    }
    seg_sso_mapeamentos {
        int id PK
        int provedor_id FK
    }
    senha_historico {
        int id PK
        int usuario_id FK
    }
    sessoes {
        int id PK
        varchar jti UK
        int usuario_id FK
    }
    usuario_acessos {
        int id PK
        int usuario_id FK
        int coligada_id FK
        int perfil_id FK
    }
    usuario_filiais {
        int id PK
        int usuario_id FK
        int filial_id FK
    }
    coligadas {
        externa nucleo
    }
    filiais {
        externa nucleo
    }
    usuarios {
        externa nucleo
    }
    perfis ||--o{ perfil_permissoes : "perfil_id"
    coligadas |o--o{ perfis : "coligada_id"
    coligadas ||--o{ seg_acessos_temporarios : "coligada_id"
    usuarios |o--o{ seg_acessos_temporarios : "concedido_por"
    perfis ||--o{ seg_acessos_temporarios : "perfil_id"
    seg_solicitacoes_acesso |o--o{ seg_acessos_temporarios : "solicitacao_id"
    usuarios ||--o{ seg_acessos_temporarios : "usuario_id"
    coligadas ||--o{ seg_campanhas_revisao : "coligada_id"
    usuarios ||--o{ seg_campanhas_revisao : "gestor_revisor_id"
    coligadas ||--o{ seg_credenciais_tecnicas : "coligada_id"
    perfis |o--o{ seg_credenciais_tecnicas : "perfil_padrao_id"
    seg_provedores_identidade |o--o{ seg_credenciais_tecnicas : "provedor_id"
    usuarios ||--o{ seg_credenciais_tecnicas : "responsavel_id"
    seg_credenciais_tecnicas ||--o{ seg_credencial_rotacoes : "credencial_id"
    usuarios ||--o{ seg_credencial_rotacoes : "operador_id"
    seg_desligamentos ||--o{ seg_desligamento_sistemas : "desligamento_id"
    coligadas ||--o{ seg_desligamentos : "coligada_id"
    usuarios |o--o{ seg_desligamentos : "conferente_rh_gestor_id"
    usuarios ||--o{ seg_desligamentos : "solicitante_id"
    usuarios |o--o{ seg_desligamentos : "transferir_tarefas_para_id"
    usuarios ||--o{ seg_desligamentos : "usuario_id"
    usuarios ||--o{ seg_dispositivos : "usuario_id"
    coligadas ||--o{ seg_escopos_registro : "coligada_id"
    perfis |o--o{ seg_escopos_registro : "perfil_id"
    usuarios |o--o{ seg_escopos_registro : "usuario_id"
    usuarios |o--o{ seg_historico_concessoes : "autor_id"
    coligadas |o--o{ seg_historico_concessoes : "coligada_id"
    perfis |o--o{ seg_historico_concessoes : "perfil_id"
    usuarios ||--o{ seg_historico_concessoes : "usuario_id"
    usuarios ||--o{ seg_identidades_externas : "usuario_id"
    seg_incidentes ||--o{ seg_incidente_acoes : "incidente_id"
    usuarios |o--o{ seg_incidente_acoes : "responsavel_id"
    coligadas ||--o{ seg_incidentes : "coligada_id"
    usuarios ||--o{ seg_incidentes : "responsavel_investigacao_id"
    usuarios ||--o{ seg_mfa : "usuario_id"
    usuarios |o--o{ seg_politica_acesso : "alterado_por"
    usuarios |o--o{ seg_politica_excecoes : "autor_id"
    usuarios ||--o{ seg_politica_excecoes : "usuario_id"
    seg_campanhas_revisao ||--o{ seg_revisao_itens : "campanha_id"
    usuarios |o--o{ seg_revisao_itens : "decidido_por"
    perfis |o--o{ seg_revisao_itens : "perfil_id"
    usuarios ||--o{ seg_revisao_itens : "usuario_id"
    usuarios ||--o{ seg_senha_redefinicoes : "usuario_id"
    seg_dispositivos |o--o{ seg_sessao_detalhes : "dispositivo_id"
    usuarios |o--o{ seg_sessao_detalhes : "revogada_por"
    sessoes ||--o{ seg_sessao_detalhes : "sessao_id"
    seg_sod_regras ||--o{ seg_sod_conflitos : "regra_id"
    usuarios |o--o{ seg_sod_excecoes : "aprovador_id"
    seg_sod_regras ||--o{ seg_sod_excecoes : "regra_id"
    usuarios ||--o{ seg_sod_excecoes : "solicitante_id"
    usuarios ||--o{ seg_sod_excecoes : "usuario_id"
    coligadas ||--o{ seg_sod_regras : "coligada_id"
    usuarios |o--o{ seg_sod_regras : "responsavel_id"
    usuarios ||--o{ seg_solicitacao_etapas : "aprovador_id"
    seg_solicitacoes_acesso ||--o{ seg_solicitacao_etapas : "solicitacao_id"
    usuarios ||--o{ seg_solicitacoes_acesso : "beneficiario_id"
    coligadas ||--o{ seg_solicitacoes_acesso : "coligada_id"
    usuarios ||--o{ seg_solicitacoes_acesso : "gestor_aprovador_id"
    perfis ||--o{ seg_solicitacoes_acesso : "perfil_id"
    usuarios ||--o{ seg_solicitacoes_acesso : "seguranca_aprovador_id"
    usuarios ||--o{ seg_solicitacoes_acesso : "solicitante_id"
    seg_provedores_identidade ||--o{ seg_sso_estados : "provedor_id"
    seg_provedores_identidade ||--o{ seg_sso_mapeamentos : "provedor_id"
    usuarios ||--o{ senha_historico : "usuario_id"
    usuarios ||--o{ sessoes : "usuario_id"
    coligadas ||--o{ usuario_acessos : "coligada_id"
    perfis |o--o{ usuario_acessos : "perfil_id"
    usuarios ||--o{ usuario_acessos : "usuario_id"
    filiais ||--o{ usuario_filiais : "filial_id"
    usuarios ||--o{ usuario_filiais : "usuario_id"
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `perfis` | `coligada_id` | `coligadas` | Empresas e filiais |
| `seg_acessos_temporarios` | `coligada_id` | `coligadas` | Empresas e filiais |
| `seg_acessos_temporarios` | `concedido_por` | `usuarios` | Empresas e filiais |
| `seg_acessos_temporarios` | `usuario_id` | `usuarios` | Empresas e filiais |
| `seg_campanhas_revisao` | `coligada_id` | `coligadas` | Empresas e filiais |
| `seg_campanhas_revisao` | `gestor_revisor_id` | `usuarios` | Empresas e filiais |
| `seg_credenciais_tecnicas` | `coligada_id` | `coligadas` | Empresas e filiais |
| `seg_credenciais_tecnicas` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `seg_credencial_rotacoes` | `operador_id` | `usuarios` | Empresas e filiais |
| `seg_desligamentos` | `coligada_id` | `coligadas` | Empresas e filiais |
| `seg_desligamentos` | `conferente_rh_gestor_id` | `usuarios` | Empresas e filiais |
| `seg_desligamentos` | `solicitante_id` | `usuarios` | Empresas e filiais |
| `seg_desligamentos` | `transferir_tarefas_para_id` | `usuarios` | Empresas e filiais |
| `seg_desligamentos` | `usuario_id` | `usuarios` | Empresas e filiais |
| `seg_dispositivos` | `usuario_id` | `usuarios` | Empresas e filiais |
| `seg_escopos_registro` | `coligada_id` | `coligadas` | Empresas e filiais |
| `seg_escopos_registro` | `usuario_id` | `usuarios` | Empresas e filiais |
| `seg_historico_concessoes` | `autor_id` | `usuarios` | Empresas e filiais |
| `seg_historico_concessoes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `seg_historico_concessoes` | `usuario_id` | `usuarios` | Empresas e filiais |
| `seg_identidades_externas` | `usuario_id` | `usuarios` | Empresas e filiais |
| `seg_incidente_acoes` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `seg_incidentes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `seg_incidentes` | `responsavel_investigacao_id` | `usuarios` | Empresas e filiais |
| `seg_mfa` | `usuario_id` | `usuarios` | Empresas e filiais |
| `seg_politica_acesso` | `alterado_por` | `usuarios` | Empresas e filiais |
| `seg_politica_excecoes` | `autor_id` | `usuarios` | Empresas e filiais |
| `seg_politica_excecoes` | `usuario_id` | `usuarios` | Empresas e filiais |
| `seg_revisao_itens` | `decidido_por` | `usuarios` | Empresas e filiais |
| `seg_revisao_itens` | `usuario_id` | `usuarios` | Empresas e filiais |
| `seg_senha_redefinicoes` | `usuario_id` | `usuarios` | Empresas e filiais |
| `seg_sessao_detalhes` | `revogada_por` | `usuarios` | Empresas e filiais |
| `seg_sod_excecoes` | `aprovador_id` | `usuarios` | Empresas e filiais |
| `seg_sod_excecoes` | `solicitante_id` | `usuarios` | Empresas e filiais |
| `seg_sod_excecoes` | `usuario_id` | `usuarios` | Empresas e filiais |
| `seg_sod_regras` | `coligada_id` | `coligadas` | Empresas e filiais |
| `seg_sod_regras` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `seg_solicitacao_etapas` | `aprovador_id` | `usuarios` | Empresas e filiais |
| `seg_solicitacoes_acesso` | `beneficiario_id` | `usuarios` | Empresas e filiais |
| `seg_solicitacoes_acesso` | `coligada_id` | `coligadas` | Empresas e filiais |
| `seg_solicitacoes_acesso` | `gestor_aprovador_id` | `usuarios` | Empresas e filiais |
| `seg_solicitacoes_acesso` | `seguranca_aprovador_id` | `usuarios` | Empresas e filiais |
| `seg_solicitacoes_acesso` | `solicitante_id` | `usuarios` | Empresas e filiais |
| `senha_historico` | `usuario_id` | `usuarios` | Empresas e filiais |
| `sessoes` | `usuario_id` | `usuarios` | Empresas e filiais |
| `usuario_acessos` | `coligada_id` | `coligadas` | Empresas e filiais |
| `usuario_acessos` | `usuario_id` | `usuarios` | Empresas e filiais |
| `usuario_filiais` | `filial_id` | `filiais` | Empresas e filiais |
| `usuario_filiais` | `usuario_id` | `usuarios` | Empresas e filiais |
| `alcadas_aprovacao` | `perfil_id` | `perfis` | Compras e portal do solicitante (entra) |
| `cargos` | `perfil_padrao_id` | `perfis` | RH e folha (entra) |
| `imp_regras_aprovacao` | `perfil_id` | `perfis` | Integrações e importações (entra) |
| `rh_admissoes` | `perfil_acesso_id` | `perfis` | RH e folha (entra) |
| `wkf_estados` | `responsavel_perfil_id` | `perfis` | Workflow e aprovações (entra) |
| `wkf_niveis_alcada` | `perfil_id` | `perfis` | Workflow e aprovações (entra) |
| `wkf_tarefas` | `perfil_id` | `perfis` | Workflow e aprovações (entra) |
| `wkf_tarefas` | `perfil_origem_id` | `perfis` | Workflow e aprovações (entra) |
| `wkf_transicoes` | `perfil_id` | `perfis` | Workflow e aprovações (entra) |

## Dicionário das tabelas

### auditoria

Trilha de acesso: logins e toda requisição que altera dados ou executa consultas.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `data_hora` | DATETIME | sim | · índice |  | Data hora |
| `usuario_id` | INTEGER | não | · índice |  | Usuário (vw_usuarios.id) |
| `usuario_email` | VARCHAR(160) | não |  |  | Usuário email |
| `ip` | VARCHAR(45) | não |  |  | Ip |
| `metodo` | VARCHAR(8) | sim |  |  | Metodo |
| `rota` | VARCHAR(250) | sim |  |  | Rota |
| `status` | INTEGER | sim |  |  | Situação |
| `duracao_ms` | INTEGER | sim |  | 0 | Duracao ms |
| `detalhe` | TEXT | não |  |  | Detalhe |

### auditoria_alteracoes

Log de alterações de dados (valor anterior x novo), por tabela e registro.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `data_hora` | DATETIME | sim | · índice |  | Data hora |
| `usuario_id` | INTEGER | não | · índice |  | Usuário (vw_usuarios.id) |
| `tabela` | VARCHAR(60) | sim | · índice |  | Tabela |
| `registro_id` | VARCHAR(40) | não | · índice |  | Registro |
| `operacao` | VARCHAR(6) | sim |  |  | Operação. INSERT / UPDATE / DELETE |
| `campo` | VARCHAR(60) | não |  |  | Campo |
| `valor_anterior` | TEXT | não |  |  | Valor anterior |
| `valor_novo` | TEXT | não |  |  | Valor novo |

### perfil_permissoes

Perfil permissoes

Únicas em conjunto: (perfil_id, recurso)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `perfil_id` | INTEGER | sim | FK → `perfis.id` (ao excluir: CASCADE) |  | Perfil → perfis.id |
| `recurso` | VARCHAR(30) | sim |  |  | Recurso |
| `acoes` | VARCHAR(300) | sim |  |  | Acoes. separadas por vírgula |

### perfis

Grupo de permissões de um sistema (módulo).

Únicas em conjunto: (sistema, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `sistema` | VARCHAR(12) | sim |  |  | Sistema |
| `codigo` | VARCHAR(15) | sim |  |  | Código |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `privilegiado` | BOOLEAN | sim |  | False | Privilegiado |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### politica_senha

Politica senha

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `tamanho_minimo` | INTEGER | sim |  | 8 | Tamanho mínimo |
| `exige_maiuscula` | BOOLEAN | sim |  | True | Exige maiuscula |
| `exige_minuscula` | BOOLEAN | sim |  | True | Exige minuscula |
| `exige_numero` | BOOLEAN | sim |  | True | Exige número |
| `exige_especial` | BOOLEAN | sim |  | False | Exige especial |
| `validade_dias` | INTEGER | sim |  | 90 | Validade dias. 0 = não expira |
| `historico` | INTEGER | sim |  | 5 | Histórico. senhas anteriores que não podem ser repetidas |
| `tentativas` | INTEGER | sim |  | 5 | Tentativas |
| `bloqueio_minutos` | INTEGER | sim |  | 15 | Bloqueio minutos |
| `sessao_minutos` | INTEGER | sim |  | 480 | Sessao minutos |
| `inatividade_minutos` | INTEGER | sim |  | 60 | Inatividade minutos |

### seg_acessos_temporarios

Perfil concedido por prazo determinado; soma às permissões até `fim` e expira pela rotina.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Usuário (vw_usuarios.id) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `sistema` | VARCHAR(12) | sim |  |  | Sistema |
| `perfil_id` | INTEGER | sim | FK → `perfis.id` |  | Perfil → perfis.id |
| `inicio` | DATETIME | sim |  |  | Início |
| `fim` | DATETIME | sim | · índice |  | Fim |
| `motivo` | TEXT | sim |  |  | Motivo |
| `origem` | VARCHAR(20) | sim |  | MANUAL | Origem. MANUAL / SOLICITACAO |
| `solicitacao_id` | INTEGER | não | FK → `seg_solicitacoes_acesso.id` |  | Solicitação → seg_solicitacoes_acesso.id |
| `concedido_por` | INTEGER | não | FK → `usuarios.id` |  | Concedido por → usuarios.id |
| `status` | VARCHAR(10) | sim | · índice | ATIVO | Situação. ATIVO / EXPIRADO / REVOGADO |
| `revogado_em` | DATETIME | não |  |  | Revogado em |
| `motivo_revogacao` | VARCHAR(255) | não |  |  | Motivo revogacao |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### seg_auditoria_arquivos

claude-1 — produção: lote de linhas antigas de auditoria movido para arquivo comprimido (retenção). A faixa de ids e o SHA-256 permitem verificar a cadeia do log imutável contra a origem arquivada.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `tabela` | VARCHAR(30) | sim | · índice |  | Tabela. auditoria / auditoria_alteracoes |
| `arquivo` | VARCHAR(400) | sim |  |  | Arquivo |
| `sha256` | VARCHAR(64) | sim |  |  | Sha256 |
| `tamanho` | INTEGER | sim |  |  | Tamanho |
| `linhas` | INTEGER | sim |  |  | Linhas |
| `id_inicial` | INTEGER | sim | · índice |  | Id inicial |
| `id_final` | INTEGER | sim | · índice |  | Id final |
| `data_inicial` | DATETIME | sim |  |  | Data inicial |
| `data_final` | DATETIME | sim |  |  | Data final |
| `corte` | DATETIME | sim |  |  | Corte. linhas anteriores a esta data/hora saíram da tabela |
| `gerado_em` | DATETIME | sim | · índice |  | Gerado em |

### seg_bloqueios_ip

claude-2 — 07/12/2026:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ip` | VARCHAR(45) | sim | · índice |  | Ip |
| `motivo` | VARCHAR(12) | sim |  |  | Motivo. ENXURRADA / VARREDURA / MANUAL |
| `detalhe` | TEXT | não |  |  | Detalhe |
| `inicio` | DATETIME | sim | · índice |  | Início |
| `fim` | DATETIME | sim | · índice |  | Fim |
| `recusadas` | INTEGER | sim |  | 0 | Recusadas. requisições recusadas enquanto bloqueado |
| `criado_por_id` | INTEGER | não |  |  | Criado por |
| `liberado_em` | DATETIME | não |  |  | Liberado em |
| `liberado_por_id` | INTEGER | não |  |  | Liberado por |
| `incidente_id` | VARCHAR(20) | não |  |  | Incidente |

### seg_campanhas_revisao

Recertificação periódica:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `campanha` | VARCHAR(120) | sim |  |  | Campanha |
| `escopo` | VARCHAR(12) | sim |  | TODOS | Escopo. sistema ou TODOS |
| `gestor_revisor_id` | INTEGER | sim | FK → `usuarios.id` |  | Gestor revisor → usuarios.id |
| `prazo` | DATE | sim |  |  | Prazo |
| `ambiente` | VARCHAR(12) | sim |  | PRODUCAO | Ambiente |
| `escopo_governanca` | TEXT | não |  |  | Escopo governanca |
| `status` | VARCHAR(12) | sim | · índice | RASCUNHO | Situação |
| `iniciada_em` | DATETIME | não |  |  | Iniciada em. RASCUNHO / EM_ANDAMENTO / CONCLUIDA / CANCELADA |
| `data_conclusao` | DATETIME | não |  |  | Data conclusão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### seg_credenciais_tecnicas

Credencial de integração técnica gerida pela segurança:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `tipo` | VARCHAR(10) | sim |  |  | Tipo. SCIM / OIDC / EXTERNA |
| `aplicativo` | VARCHAR(80) | sim |  |  | Aplicativo |
| `id_credencial` | VARCHAR(40) | sim | UK |  | Id credencial. prefixo público |
| `segredo_hash` | VARCHAR(64) | não |  |  | Segredo hash |
| `cofre_segredo` | VARCHAR(200) | não |  |  | Cofre segredo. referência vault:// ou env: |
| `provedor_id` | INTEGER | não | FK → `seg_provedores_identidade.id` |  | Provedor → seg_provedores_identidade.id |
| `escopos` | VARCHAR(200) | sim |  |  | Escopos |
| `vigencia_inicio` | DATE | sim |  |  | Vigência início |
| `vigencia_fim` | DATE | não |  |  | Vigência fim |
| `periodicidade_dias` | INTEGER | sim |  | 90 | Periodicidade dias |
| `proxima_rotacao` | DATE | sim |  |  | Proxima rotacao |
| `ultimo_uso` | DATETIME | não |  |  | Último uso |
| `responsavel_id` | INTEGER | sim | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `perfil_padrao_id` | INTEGER | não | FK → `perfis.id` |  | Perfil padrao → perfis.id. SCIM: perfil dos novos |
| `ambiente` | VARCHAR(12) | sim |  | PRODUCAO | Ambiente |
| `status` | VARCHAR(10) | sim | · índice | ATIVA | Situação. ATIVA / REVOGADA / EXPIRADA |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### seg_credencial_rotacoes

Seg credencial rotacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `credencial_id` | INTEGER | sim | FK → `seg_credenciais_tecnicas.id` (ao excluir: CASCADE) · índice |  | Credencial → seg_credenciais_tecnicas.id |
| `data` | DATETIME | sim |  |  | Data |
| `operador_id` | INTEGER | sim | FK → `usuarios.id` |  | Operador → usuarios.id |
| `resultado` | VARCHAR(200) | sim |  |  | Resultado |
| `revogada` | BOOLEAN | sim |  | True | Revogada. segredo anterior revogado |

### seg_desligamento_sistemas

Seg desligamento sistemas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `desligamento_id` | INTEGER | sim | FK → `seg_desligamentos.id` (ao excluir: CASCADE) · índice |  | Desligamento → seg_desligamentos.id |
| `aplicacao` | VARCHAR(80) | sim |  |  | Aplicacao |
| `acesso_antigo` | VARCHAR(200) | sim |  |  | Acesso antigo |
| `acao` | VARCHAR(20) | sim |  |  | Acao. REVOGAR / INATIVAR / TRANSFERIR / MANTER |
| `resultado` | VARCHAR(300) | não |  |  | Resultado |

### seg_desligamentos

Seg desligamentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Usuário (vw_usuarios.id) |
| `data_efetiva` | DATE | sim |  |  | Data efetiva |
| `motivo_alteracao` | TEXT | sim |  |  | Motivo alteracao |
| `revogar_sessoes` | BOOLEAN | sim |  | True | Revogar sessoes |
| `revogar_tokens` | BOOLEAN | sim |  | True | Revogar tokens |
| `transferir_tarefas_para_id` | INTEGER | não | FK → `usuarios.id` |  | Transferir tarefas para → usuarios.id |
| `conferente_rh_gestor_id` | INTEGER | não | FK → `usuarios.id` |  | Conferente rh gestor → usuarios.id |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `ambiente` | VARCHAR(12) | sim |  | PRODUCAO | Ambiente |
| `status` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação |
| `conferido_em` | DATETIME | não |  |  | Conferido em. RASCUNHO / CONFERIDO / EXECUTADO / CANCELADO |
| `executado_em` | DATETIME | não |  |  | Executado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### seg_dispositivos

Seg dispositivos

Únicas em conjunto: (usuario_id, impressao)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` (ao excluir: CASCADE) · índice |  | Usuário (vw_usuarios.id) |
| `impressao` | VARCHAR(64) | sim |  |  | Impressao. sha256 do agente de usuário |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `primeiro_acesso` | DATETIME | sim |  |  | Primeiro acesso |
| `ultimo_acesso` | DATETIME | sim |  |  | Último acesso |
| `ultimo_ip` | VARCHAR(45) | não |  |  | Último ip. truncado (LGPD) |
| `confiavel_ate` | DATETIME | não |  |  | Confiavel ate |
| `bloqueado` | BOOLEAN | sim |  | False | Bloqueado |

### seg_erros

claude-2 — 07/12/2026:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `data_hora` | DATETIME | sim | · índice |  | Data hora |
| `codigo` | VARCHAR(16) | sim | · índice |  | Código. mostrado ao usuário: "Código do erro: E-…" |
| `assinatura` | VARCHAR(64) | sim | · índice |  | Assinatura. agrupa o mesmo erro (tipo + rota + local) |
| `usuario_id` | INTEGER | não | · índice |  | Usuário (vw_usuarios.id) |
| `usuario_email` | VARCHAR(160) | não |  |  | Usuário email |
| `ip` | VARCHAR(45) | não |  |  | Ip |
| `metodo` | VARCHAR(8) | sim |  |  | Metodo |
| `rota` | VARCHAR(250) | sim |  |  | Rota |
| `tipo` | VARCHAR(120) | sim |  |  | Tipo |
| `mensagem` | TEXT | não |  |  | Mensagem |
| `rastro` | TEXT | não |  |  | Rastro |

### seg_escopos_registro

Seg escopos registro

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `recurso` | VARCHAR(20) | sim | · índice |  | Recurso |
| `perfil_id` | INTEGER | não | FK → `perfis.id` |  | Perfil → perfis.id |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `campo` | VARCHAR(30) | sim |  |  | Campo |
| `valores` | VARCHAR(500) | não |  |  | Valores. ids separados por vírgula |
| `proprio_usuario` | BOOLEAN | sim |  | False | Proprio usuário |
| `descricao` | VARCHAR(200) | não |  |  | Descrição |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### seg_historico_concessoes

Trilha de concessões e revogações de acesso, de qualquer origem.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `data_hora` | DATETIME | sim | · índice |  | Data hora |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Usuário (vw_usuarios.id) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` |  | Empresa (coligadas.id) |
| `sistema` | VARCHAR(12) | não |  |  | Sistema |
| `perfil_id` | INTEGER | não | FK → `perfis.id` |  | Perfil → perfis.id |
| `supervisor` | BOOLEAN | sim |  | False | Supervisor |
| `operacao` | VARCHAR(12) | sim |  |  | Operação. CONCEDIDO / REVOGADO / ALTERADO / EXPIRADO |
| `origem` | VARCHAR(14) | sim |  |  | Origem |
| `referencia` | VARCHAR(60) | não |  |  | Referência. MANUAL / SOLICITACAO / TEMPORARIO / SCIM / REVISAO / DESLIGAMENTO / SSO |
| `temporario_ate` | DATETIME | não |  |  | Temporario ate |
| `autor_id` | INTEGER | não | FK → `usuarios.id` |  | Autor → usuarios.id |
| `motivo` | VARCHAR(500) | não |  |  | Motivo |

### seg_identidades_externas

Vínculo do usuário com a identidade num IdP (sub do OIDC) ou num cliente SCIM (externalId).

Únicas em conjunto: (origem, id_externo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` (ao excluir: CASCADE) · índice |  | Usuário (vw_usuarios.id) |
| `origem` | VARCHAR(30) | sim |  |  | Origem. OIDC:<codigo> / SCIM:<credencial> |
| `id_externo` | VARCHAR(200) | sim |  |  | Id externo |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |
| `ultimo_uso` | DATETIME | não |  |  | Último uso |

### seg_incidente_acoes

Seg incidente acoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `incidente_id` | INTEGER | sim | FK → `seg_incidentes.id` (ao excluir: CASCADE) · índice |  | Incidente → seg_incidentes.id |
| `descricao` | VARCHAR(300) | sim |  |  | Descrição |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `prazo` | DATE | não |  |  | Prazo |
| `evidencia` | VARCHAR(500) | não |  |  | Evidencia |
| `concluida` | BOOLEAN | sim |  | False | Concluida |

### seg_incidentes

Seg incidentes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `id_incidente` | VARCHAR(20) | sim | UK |  | Id incidente. SEC-AAAA-NNNN |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `origem_deteccao` | VARCHAR(14) | sim |  |  | Origem deteccao. MONITORAMENTO / USUARIO / AUDITORIA / TERCEIRO / AUTOMATICO |
| `severidade` | VARCHAR(8) | sim |  |  | Severidade. BAIXA / MEDIA / ALTA / CRITICA |
| `data_descoberta` | DATETIME | sim |  |  | Data descoberta |
| `ativos_afetados` | TEXT | sim |  |  | Ativos afetados |
| `responsavel_investigacao_id` | INTEGER | sim | FK → `usuarios.id` |  | Responsável investigacao → usuarios.id |
| `medidas_contencao` | TEXT | não |  |  | Medidas contencao |
| `envolve_dados_pessoais` | BOOLEAN | sim |  | False | Envolve dados pessoais |
| `causa_raiz` | TEXT | não |  |  | Causa raiz |
| `licoes_aprendidas` | TEXT | não |  |  | Licoes aprendidas |
| `chave_deteccao` | VARCHAR(80) | não | · índice |  | Chave deteccao. evita duplicar o automático |
| `ambiente` | VARCHAR(12) | sim |  | PRODUCAO | Ambiente |
| `status` | VARCHAR(16) | sim | · índice | ABERTO | Situação |
| `contido_em` | DATETIME | não |  |  | Contido em. ABERTO / EM_INVESTIGACAO / CONTIDO / ERRADICADO / ENCERRADO / CANCELADO |
| `encerrado_em` | DATETIME | não |  |  | Encerrado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### seg_log_imutavel

Livro encadeado por SHA-256:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `sequencia` | INTEGER | sim | UK |  | Sequencia |
| `entidade` | VARCHAR(60) | sim | · índice |  | Entidade |
| `registro_id` | VARCHAR(40) | não | · índice |  | Registro |
| `tipo_evento` | VARCHAR(20) | sim |  |  | Tipo evento |
| `usuario_id` | INTEGER | não |  |  | Usuário (vw_usuarios.id) |
| `timestamp_utc` | DATETIME | sim | · índice |  | Timestamp utc |
| `justificativa` | TEXT | não |  |  | Justificativa |
| `valor_antes` | TEXT | não |  |  | Valor antes. JSON |
| `valor_depois` | TEXT | não |  |  | Valor depois. JSON |
| `campos_alterados` | TEXT | não |  |  | Campos alterados. JSON [{campo, anterior, novo, sensivel}] |
| `documento_id` | VARCHAR(60) | não |  |  | Documento |
| `origem_ids` | TEXT | não |  |  | Origem ids. ids de auditoria_alteracoes selados |
| `origem_ate` | INTEGER | não | · índice |  | Origem ate. maior id de auditoria_alteracoes selado |
| `origem_hash` | VARCHAR(64) | não |  |  | Origem hash. hash do conteúdo de origem |
| `hash_anterior` | VARCHAR(64) | sim |  |  | Hash anterior |
| `hash_evento` | VARCHAR(64) | sim |  |  | Hash evento |

### seg_mfa

Segundo fator TOTP (RFC 6238) do usuário:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `usuario_id` | INTEGER | sim | FK UK → `usuarios.id` (ao excluir: CASCADE) |  | Usuário (vw_usuarios.id) |
| `tipo` | VARCHAR(8) | sim |  | TOTP | Tipo |
| `segredo` | BLOB | sim |  |  | Segredo |
| `ativo` | BOOLEAN | sim |  | False | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |
| `confirmado_em` | DATETIME | não |  |  | Confirmado em |
| `ultimo_passo` | INTEGER | sim |  | 0 | Último passo. janela TOTP já usada (não aceita repetição) |
| `codigos_recuperacao` | TEXT | sim |  |  | Codigos recuperacao. sha256 separados por vírgula |

### seg_politica_acesso

Complemento da política de senha:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `metodo` | VARCHAR(12) | sim |  | SENHA | Metodo. SENHA / SSO / SENHA_E_SSO |
| `mfa_obrigatorio` | BOOLEAN | sim |  | False | Mfa obrigatorio |
| `mfa_admin_obrigatorio` | BOOLEAN | sim |  | False | Mfa admin obrigatorio |
| `mfa_tipos` | VARCHAR(40) | sim |  | TOTP | Mfa tipos |
| `recuperacao_conta` | VARCHAR(20) | sim |  | CODIGOS | Recuperacao conta. CODIGOS / ADMINISTRADOR |
| `dispositivo_confiavel_dias` | INTEGER | sim |  | 0 | Dispositivo confiavel dias. dispositivo confiável dispensa o código |
| `escopo_governanca` | TEXT | não |  |  | Escopo governanca |
| `alterado_por` | INTEGER | não | FK → `usuarios.id` |  | Alterado por → usuarios.id |
| `alterado_em` | DATETIME | não |  |  | Alterado em |

### seg_politica_excecoes

Usuário dispensado temporariamente do MFA obrigatório.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Usuário (vw_usuarios.id) |
| `motivo` | VARCHAR(500) | sim |  |  | Motivo |
| `vigencia` | DATE | sim |  |  | Vigência |
| `autor_id` | INTEGER | não | FK → `usuarios.id` |  | Autor → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### seg_provedores_identidade

Seg provedores identidade

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(20) | sim | UK |  | Código |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `protocolo` | VARCHAR(6) | sim |  | OIDC | Protocolo. OIDC / SAML |
| `emissor` | VARCHAR(300) | sim |  |  | Emissor |
| `client_id` | VARCHAR(200) | sim |  |  | Client |
| `client_secret` | BLOB | não |  |  | Client secret. Fernet |
| `authorization_endpoint` | VARCHAR(300) | sim |  |  | Authorization endpoint |
| `token_endpoint` | VARCHAR(300) | sim |  |  | Token endpoint |
| `userinfo_endpoint` | VARCHAR(300) | não |  |  | Userinfo endpoint |
| `jwks_uri` | VARCHAR(300) | não |  |  | Jwks uri |
| `algoritmo` | VARCHAR(8) | sim |  | RS256 | Algoritmo. RS256 (JWKS) / HS256 (client_secret) |
| `escopos` | VARCHAR(200) | sim |  | openid email profile | Escopos |
| `redirect_uri` | VARCHAR(300) | sim |  |  | Redirect uri |
| `dominios_permitidos` | VARCHAR(300) | não |  |  | Dominios permitidos. separados por vírgula |
| `tempo_sessao` | INTEGER | sim |  | 480 | Tempo sessao |
| `mfa_politica` | VARCHAR(10) | sim |  | IDP | Mfa politica. IDP / ERP |
| `provisionamento` | VARCHAR(8) | sim |  | NENHUM | Provisionamento. NENHUM / JIT / SCIM |
| `ambiente` | VARCHAR(12) | sim |  | PRODUCAO | Ambiente |
| `escopo_governanca` | TEXT | não |  |  | Escopo governanca |
| `estado_conector` | VARCHAR(10) | sim | · índice | RASCUNHO | Estado conector |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### seg_revisao_itens

Seg revisao itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `campanha_id` | INTEGER | sim | FK → `seg_campanhas_revisao.id` (ao excluir: CASCADE) · índice |  | Campanha → seg_campanhas_revisao.id |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `sistema` | VARCHAR(12) | sim |  |  | Sistema |
| `perfil_id` | INTEGER | não | FK → `perfis.id` |  | Perfil → perfis.id |
| `supervisor` | BOOLEAN | sim |  | False | Supervisor |
| `ultimo_acesso` | DATETIME | não |  |  | Último acesso |
| `alerta` | VARCHAR(200) | não |  |  | Alerta. conflito SoD, sem uso há 90 dias |
| `decisao` | VARCHAR(8) | sim |  | PENDENTE | Decisao. PENDENTE / MANTER / REVOGAR |
| `motivo` | VARCHAR(500) | não |  |  | Motivo |
| `decidido_por` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `aplicado` | BOOLEAN | sim |  | False | Aplicado |

### seg_senha_redefinicoes

Seg senha redefinicoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` (ao excluir: CASCADE) · índice |  | Usuário (vw_usuarios.id) |
| `token_hash` | VARCHAR(64) | sim | UK · índice |  | Token hash |
| `canal` | VARCHAR(14) | sim |  |  | Canal. EMAIL / ADMINISTRADOR |
| `criada_em` | DATETIME | sim |  |  | Criada em |
| `expira_em` | DATETIME | sim |  |  | Expira em |
| `usada_em` | DATETIME | não |  |  | Usada em |
| `ip` | VARCHAR(64) | não |  |  | Ip |

### seg_sessao_detalhes

Dados da sessão além do token:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `sessao_id` | INTEGER | sim | FK UK → `sessoes.id` (ao excluir: CASCADE) |  | Sessao → sessoes.id |
| `dispositivo_id` | INTEGER | não | FK → `seg_dispositivos.id` |  | Dispositivo → seg_dispositivos.id |
| `token_id_hash` | VARCHAR(16) | sim |  |  | Token id hash |
| `local_aproximado` | VARCHAR(45) | não |  |  | Local aproximado |
| `metodo` | VARCHAR(10) | sim |  | SENHA | Metodo. SENHA / SENHA_MFA / SSO |
| `revogada_por` | INTEGER | não | FK → `usuarios.id` |  | Revogada por → usuarios.id |
| `revogada_em` | DATETIME | não |  |  | Revogada em |
| `motivo_revogacao` | VARCHAR(255) | não |  |  | Motivo revogacao |

### seg_sod_conflitos

Seg sod conflitos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `regra_id` | INTEGER | sim | FK → `seg_sod_regras.id` (ao excluir: CASCADE) · índice |  | Regra → seg_sod_regras.id |
| `papel_a` | VARCHAR(60) | sim |  |  | Papel a. RECURSO:acao |
| `papel_b` | VARCHAR(60) | sim |  |  | Papel b |
| `motivo` | VARCHAR(255) | sim |  |  | Motivo |
| `mitigacao` | VARCHAR(255) | não |  |  | Mitigacao |

### seg_sod_excecoes

Exceção aprovada para um usuário acumular as funções de uma regra, com vigência obrigatória.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `regra_id` | INTEGER | sim | FK → `seg_sod_regras.id` · índice |  | Regra → seg_sod_regras.id |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Usuário (vw_usuarios.id) |
| `motivo` | TEXT | sim |  |  | Motivo |
| `vigencia_inicio` | DATE | sim |  |  | Vigência início |
| `vigencia_fim` | DATE | sim |  |  | Vigência fim |
| `status` | VARCHAR(10) | sim | · índice | SOLICITADA | Situação |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id. SOLICITADA / APROVADA / REPROVADA / REVOGADA / EXPIRADA |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `parecer` | VARCHAR(500) | não |  |  | Parecer |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### seg_sod_regras

Regra da matriz de segregação:

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `par_operacoes` | VARCHAR(200) | sim |  |  | Par operações. descrição do par incompatível |
| `risco` | TEXT | sim |  |  | Risco |
| `gravidade` | VARCHAR(8) | sim |  | ALTA | Gravidade. BAIXA / MEDIA / ALTA / CRITICA |
| `controle_compensatorio` | TEXT | não |  |  | Controle compensatorio |
| `excecao_permitida` | BOOLEAN | sim |  | True | Excecao permitida |
| `aprovacao_compliance` | BOOLEAN | sim |  | True | Aprovação compliance. exceção exige aprovador diferente |
| `ambiente` | VARCHAR(12) | sim |  | PRODUCAO | Ambiente |
| `escopo_governanca` | TEXT | não |  |  | Escopo governanca |
| `status` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação. RASCUNHO / ATIVA / INATIVA |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### seg_solicitacao_etapas

Seg solicitação etapas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `solicitacao_id` | INTEGER | sim | FK → `seg_solicitacoes_acesso.id` (ao excluir: CASCADE) · índice |  | Solicitação → seg_solicitacoes_acesso.id |
| `etapa` | VARCHAR(10) | sim |  |  | Etapa. GESTOR / SEGURANCA |
| `aprovador_id` | INTEGER | sim | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `decisao` | VARCHAR(10) | sim |  |  | Decisao. APROVADO / REPROVADO |
| `data` | DATETIME | sim |  |  | Data |
| `justificativa` | VARCHAR(500) | não |  |  | Justificativa |

### seg_solicitacoes_acesso

Seg solicitacoes acesso

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `beneficiario_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Beneficiario → usuarios.id |
| `sistema` | VARCHAR(12) | sim |  |  | Sistema |
| `perfil_id` | INTEGER | sim | FK → `perfis.id` |  | Perfil → perfis.id |
| `justificativa` | TEXT | sim |  |  | Justificativa |
| `prazo_acesso` | DATE | não |  |  | Prazo acesso. vazio = acesso permanente |
| `gestor_aprovador_id` | INTEGER | sim | FK → `usuarios.id` |  | Gestor aprovador → usuarios.id |
| `seguranca_aprovador_id` | INTEGER | sim | FK → `usuarios.id` |  | Seguranca aprovador → usuarios.id |
| `ambiente` | VARCHAR(12) | sim |  | PRODUCAO | Ambiente |
| `status` | VARCHAR(16) | sim | · índice | RASCUNHO | Situação |
| `conflito_sod` | VARCHAR(500) | não |  |  | Conflito sod. RASCUNHO / APROVACAO_GESTOR / APROVACAO_SEG / CONCEDIDA / REPROVADA / CANCELADA |
| `concedida_em` | DATETIME | não |  |  | Concedida em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### seg_sso_estados

Estado do fluxo authorization code + PKCE:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `state` | VARCHAR(64) | sim | UK |  | State |
| `provedor_id` | INTEGER | sim | FK → `seg_provedores_identidade.id` (ao excluir: CASCADE) |  | Provedor → seg_provedores_identidade.id |
| `code_verifier` | VARCHAR(128) | sim |  |  | Code verifier |
| `nonce` | VARCHAR(64) | sim |  |  | Nonce |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |
| `usado_em` | DATETIME | não |  |  | Usado em |

### seg_sso_mapeamentos

Seg sso mapeamentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `provedor_id` | INTEGER | sim | FK → `seg_provedores_identidade.id` (ao excluir: CASCADE) · índice |  | Provedor → seg_provedores_identidade.id |
| `claim` | VARCHAR(60) | sim |  |  | Claim |
| `campo_usuario` | VARCHAR(20) | sim |  |  | Campo usuário. email / nome / id_externo |
| `transformacao` | VARCHAR(14) | sim |  | NENHUMA | Transformacao. NENHUMA / MINUSCULAS / MAIUSCULAS |

### senha_historico

Senha histórico

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` (ao excluir: CASCADE) · índice |  | Usuário (vw_usuarios.id) |
| `senha_hash` | VARCHAR(200) | sim |  |  | Senha hash |
| `criada_em` | DATETIME | sim |  |  | Criada em |

### sessoes

Sessoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `jti` | VARCHAR(40) | sim | UK |  | Jti |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` (ao excluir: CASCADE) · índice |  | Usuário (vw_usuarios.id) |
| `escopo` | VARCHAR(12) | sim |  | COMPLETO | Escopo. COMPLETO / TROCAR_SENHA |
| `criada_em` | DATETIME | sim |  |  | Criada em |
| `expira_em` | DATETIME | sim |  |  | Expira em |
| `ultimo_uso` | DATETIME | sim |  |  | Último uso |
| `ip` | VARCHAR(45) | não |  |  | Ip |
| `revogada` | BOOLEAN | sim |  | False | Revogada |

### usuario_acessos

Acesso do usuário a um sistema numa coligada:

Únicas em conjunto: (usuario_id, coligada_id, sistema)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` (ao excluir: CASCADE) · índice |  | Usuário (vw_usuarios.id) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` |  | Empresa (coligadas.id) |
| `sistema` | VARCHAR(12) | sim |  |  | Sistema |
| `perfil_id` | INTEGER | não | FK → `perfis.id` |  | Perfil → perfis.id |
| `supervisor` | BOOLEAN | sim |  | False | Supervisor |

### usuario_filiais

Segurança estendida: se houver registros para a coligada, o usuário só enxerga essas filiais.

Únicas em conjunto: (usuario_id, filial_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` (ao excluir: CASCADE) · índice |  | Usuário (vw_usuarios.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
