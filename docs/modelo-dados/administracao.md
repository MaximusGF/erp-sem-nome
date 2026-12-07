# Administração técnica

29 tabelas, 321 colunas, 35 chaves estrangeiras, em 10 diagramas. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#ADMINISTRACAO)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`adm_casos_teste`](#adm-casos-teste) | Adm casos teste | 7 |
| [`adm_config_logs`](#adm-config-logs) | Adm config logs | 11 |
| [`adm_configuracao_valores`](#adm-configuracao-valores) | Valor próprio de uma empresa (coligada) ou filial; sem ele vale o do grupo (herdado). | 11 |
| [`adm_configuracao_versoes`](#adm-configuracao-versoes) | Adm configuracao versoes | 9 |
| [`adm_configuracoes`](#adm-configuracoes) | Adm configuracoes | 17 |
| [`adm_execucao_tratativas`](#adm-execucao-tratativas) | Adm execucao tratativas | 8 |
| [`adm_execucoes_backup`](#adm-execucoes-backup) | Adm execucoes backup | 11 |
| [`adm_extensoes`](#adm-extensoes) | Adm extensoes | 17 |
| [`adm_feature_alvos`](#adm-feature-alvos) | Adm feature alvos | 5 |
| [`adm_feature_flags`](#adm-feature-flags) | Adm feature flags | 13 |
| [`adm_filas`](#adm-filas) | Adm filas | 13 |
| [`adm_incidentes_ti`](#adm-incidentes-ti) | Adm incidentes ti | 16 |
| [`adm_integracao_roteamentos`](#adm-integracao-roteamentos) | Adm integração roteamentos | 5 |
| [`adm_itens_configuracao`](#adm-itens-configuracao) | CMDB: item de configuração (servidor, banco, aplicação, integração, certificado) e dependências. | 12 |
| [`adm_limites_alerta`](#adm-limites-alerta) | Adm limites alerta | 9 |
| [`adm_log_indices`](#adm-log-indices) | Adm log índices | 5 |
| [`adm_manutencao`](#adm-manutencao) | Modo de manutenção (linha única id=1): | 8 |
| [`adm_metricas_banco`](#adm-metricas-banco) | Adm metricas banco | 5 |
| [`adm_mudancas`](#adm-mudancas) | Adm mudancas | 20 |
| [`adm_parametros_integracao`](#adm-parametros-integracao) | Adm parâmetros integração | 16 |
| [`adm_planos_backup`](#adm-planos-backup) | Adm planos backup | 16 |
| [`adm_problemas`](#adm-problemas) | Adm problemas | 10 |
| [`adm_release_itens`](#adm-release-itens) | Adm release itens | 6 |
| [`adm_releases`](#adm-releases) | Adm releases | 15 |
| [`adm_repositorios_storage`](#adm-repositorios-storage) | Adm repositorios storage | 13 |
| [`adm_restauracoes`](#adm-restauracoes) | Adm restauracoes | 9 |
| [`adm_suites_teste`](#adm-suites-teste) | Adm suites teste | 14 |
| [`adm_tarefas`](#adm-tarefas) | Configuração de uma rotina do agendador (ROTINAS): | 14 |
| [`adm_verificacoes_saude`](#adm-verificacoes-saude) | Adm verificacoes saude | 6 |

## Diagramas de entidades e relacionamentos

O módulo está dividido em grupos: uma tabela central e as que dependem dela. Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário. As ligações com tabelas de fora do grupo vêm listadas abaixo de cada diagrama. Linha `||--o{`: ligação obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

As ligações com `usuarios` (quem criou, aprovou ou é responsável), `coligadas` (empresa) e `filiais` ficam fora dos desenhos, porque quase toda tabela tem; elas aparecem como FK na caixa e no dicionário.

### 1. adm_configuracoes e as tabelas que dependem dela

![adm_configuracoes e as tabelas que dependem dela](diagramas/administracao-1.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    adm_configuracoes {
        int id PK
        varchar chave UK
        int responsavel_id FK
    }
    adm_configuracao_valores {
        int id PK
        int configuracao_id FK
        int coligada_id FK
        int filial_id FK
    }
    adm_configuracao_versoes {
        int id PK
        int configuracao_id FK
        int autor_id FK
    }
    adm_configuracoes ||--o{ adm_configuracao_valores : "configuracao_id"
    adm_configuracoes ||--o{ adm_configuracao_versoes : "configuracao_id"
```

</details>

### 2. adm_itens_configuracao e as tabelas que dependem dela

![adm_itens_configuracao e as tabelas que dependem dela](diagramas/administracao-2.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    adm_itens_configuracao {
        int id PK
        varchar codigo UK
    }
    adm_incidentes_ti {
        int id PK
        varchar numero UK
        int item_configuracao_id FK
        int responsavel_id FK
        int problema_id FK
    }
    adm_mudancas {
        int id PK
        varchar numero UK
        int problema_id FK
        int item_configuracao_id FK
        int release_id FK
        int solicitante_id FK
        int aprovador_id FK
    }
    adm_itens_configuracao |o--o{ adm_incidentes_ti : "item_configuracao_id"
    adm_itens_configuracao |o--o{ adm_mudancas : "item_configuracao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `adm_incidentes_ti.problema_id` → `adm_problemas` (Administração técnica); `adm_mudancas.problema_id` → `adm_problemas` (Administração técnica); `adm_mudancas.release_id` → `adm_releases` (Administração técnica).

### 3. adm_planos_backup e as tabelas que dependem dela

![adm_planos_backup e as tabelas que dependem dela](diagramas/administracao-3.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    adm_planos_backup {
        int id PK
        varchar nome UK
    }
    adm_execucoes_backup {
        int id PK
        int plano_id FK
    }
    adm_restauracoes {
        int id PK
        int plano_id FK
        int execucao_id FK
        int responsavel_id FK
    }
    adm_planos_backup ||--o{ adm_execucoes_backup : "plano_id"
    adm_execucoes_backup ||--o{ adm_restauracoes : "execucao_id"
    adm_planos_backup ||--o{ adm_restauracoes : "plano_id"
```

</details>

### 4. adm_releases e as tabelas que dependem dela

![adm_releases e as tabelas que dependem dela](diagramas/administracao-4.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    adm_releases {
        int id PK
        int solicitante_id FK
        int responsavel_aprovacao_id FK
    }
    adm_release_itens {
        int id PK
        int release_id FK
    }
    adm_releases ||--o{ adm_release_itens : "release_id"
```

</details>

### 5. adm_config_logs e as tabelas que dependem dela

![adm_config_logs e as tabelas que dependem dela](diagramas/administracao-5.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    adm_config_logs {
        int id PK
        varchar servico UK
    }
    adm_log_indices {
        int id PK
        int config_id FK
    }
    adm_config_logs ||--o{ adm_log_indices : "config_id"
```

</details>

### 6. adm_feature_flags e as tabelas que dependem dela

![adm_feature_flags e as tabelas que dependem dela](diagramas/administracao-6.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    adm_feature_flags {
        int id PK
        varchar chave_feature UK
        int responsavel_id FK
    }
    adm_feature_alvos {
        int id PK
        int flag_id FK
        int coligada_id FK
    }
    adm_feature_flags ||--o{ adm_feature_alvos : "flag_id"
```

</details>

### 7. adm_parametros_integracao e as tabelas que dependem dela

![adm_parametros_integracao e as tabelas que dependem dela](diagramas/administracao-7.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    adm_parametros_integracao {
        int id PK
        int sistema_externo_id FK
    }
    adm_integracao_roteamentos {
        int id PK
        int parametro_id FK
    }
    adm_parametros_integracao ||--o{ adm_integracao_roteamentos : "parametro_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `adm_parametros_integracao.sistema_externo_id` → `int_sistemas` (Integrações e importações).

### 8. adm_suites_teste e as tabelas que dependem dela

![adm_suites_teste e as tabelas que dependem dela](diagramas/administracao-8.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    adm_suites_teste {
        int id PK
        int responsavel_id FK
    }
    adm_casos_teste {
        int id PK
        int suite_id FK
    }
    adm_suites_teste ||--o{ adm_casos_teste : "suite_id"
```

</details>

### 9. Tabelas sem ligação direta entre si: adm_execucao_tratativas, adm_extensoes, adm_filas…

![Tabelas sem ligação direta entre si: adm_execucao_tratativas, adm_extensoes, adm_filas…](diagramas/administracao-9.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    adm_execucao_tratativas {
        int id PK
        int execucao_id FK
        int responsavel_id FK
    }
    adm_extensoes {
        int id PK
        varchar codigo UK
    }
    adm_filas {
        int id PK
        varchar nome_fila UK
    }
    adm_limites_alerta {
        int id PK
    }
    adm_manutencao {
        int id PK
        int alterado_por FK
    }
    adm_metricas_banco {
        int id PK
    }
    adm_problemas {
        int id PK
        varchar numero UK
        int responsavel_id FK
    }
    adm_repositorios_storage {
        int id PK
        varchar repositorio UK
    }
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `adm_execucao_tratativas.execucao_id` → `wkf_execucoes_rotina` (Workflow e aprovações).

### 10. Tabelas sem ligação direta entre si: adm_tarefas, adm_verificacoes_saude

![Tabelas sem ligação direta entre si: adm_tarefas, adm_verificacoes_saude](diagramas/administracao-10.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    adm_tarefas {
        int id PK
        varchar nome_job UK
        int responsavel_id FK
    }
    adm_verificacoes_saude {
        int id PK
        int usuario_id FK
    }
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `adm_execucao_tratativas` | `execucao_id` | `wkf_execucoes_rotina` | Workflow e aprovações |
| `adm_parametros_integracao` | `sistema_externo_id` | `int_sistemas` | Integrações e importações |
| `ti_artigos` | `problema_id` | `adm_problemas` | Engenharia de Sistemas (TI) (entra) |
| `ti_demandas` | `incidente_id` | `adm_incidentes_ti` | Engenharia de Sistemas (TI) (entra) |
| `ti_itens` | `mudanca_id` | `adm_mudancas` | Engenharia de Sistemas (TI) (entra) |
| `ti_itens` | `release_id` | `adm_releases` | Engenharia de Sistemas (TI) (entra) |
| `ti_itens` | `suite_teste_id` | `adm_suites_teste` | Engenharia de Sistemas (TI) (entra) |
| `ti_produtos` | `item_configuracao_id` | `adm_itens_configuracao` | Engenharia de Sistemas (TI) (entra) |

## Dicionário das tabelas

### adm_casos_teste

Adm casos teste

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `suite_id` | INTEGER | sim | FK → `adm_suites_teste.id` (ao excluir: CASCADE) · índice |  | Suite → adm_suites_teste.id |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `passos` | TEXT | sim |  |  | Passos |
| `esperado` | TEXT | sim |  |  | Esperado |
| `realizado` | TEXT | não |  |  | Realizado |
| `resultado` | VARCHAR(8) | sim |  | PENDENTE | Resultado. PENDENTE / OK / FALHA |

### adm_config_logs

Adm config logs

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `servico` | VARCHAR(60) | sim | UK |  | Serviço. nome do logger Python (app, app.agendador...) |
| `nivel_log` | VARCHAR(8) | sim |  | INFO | Nivel log |
| `mascaramento_pii` | BOOLEAN | sim |  | True | Mascaramento pii |
| `destino` | VARCHAR(10) | sim |  | STDOUT | Destino. STDOUT / ARQUIVO / BANCO / SYSLOG |
| `retencao` | INTEGER | sim |  | 180 | Retencao. dias |
| `responsavel` | VARCHAR(120) | não |  |  | Responsável |
| `ambiente` | VARCHAR(12) | sim |  | PRODUCAO | Ambiente |
| `aplicado_em` | DATETIME | não |  |  | Aplicado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### adm_configuracao_valores

Valor próprio de uma empresa (coligada) ou filial; sem ele vale o do grupo (herdado).

Únicas em conjunto: (configuracao_id, coligada_id, filial_id, vigencia_inicio)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `configuracao_id` | INTEGER | sim | FK → `adm_configuracoes.id` · índice |  | Configuracao → adm_configuracoes.id |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | não | FK → `filiais.id` |  | Filial (filiais.id) |
| `valor` | TEXT | sim |  |  | Valor |
| `vigencia_inicio` | DATE | sim |  |  | Vigência início |
| `vigencia_fim` | DATE | não |  |  | Vigência fim |
| `motivo` | VARCHAR(300) | sim |  |  | Motivo |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### adm_configuracao_versoes

Adm configuracao versoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `configuracao_id` | INTEGER | sim | FK → `adm_configuracoes.id` (ao excluir: CASCADE) · índice |  | Configuracao → adm_configuracoes.id |
| `numero` | INTEGER | sim |  |  | Número |
| `escopo_ref` | VARCHAR(20) | sim |  | GLOBAL | Escopo ref. GLOBAL / C<id> / F<id> |
| `valor_anterior` | TEXT | não |  |  | Valor anterior |
| `valor_novo` | TEXT | não |  |  | Valor novo |
| `autor_id` | INTEGER | não | FK → `usuarios.id` |  | Autor → usuarios.id |
| `data` | DATETIME | sim |  |  | Data |
| `motivo` | VARCHAR(300) | sim |  |  | Motivo |

### adm_configuracoes

Adm configuracoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `chave` | VARCHAR(80) | sim | UK |  | Chave |
| `descricao` | VARCHAR(255) | sim |  |  | Descrição |
| `modulo` | VARCHAR(30) | sim |  | GERAL | Modulo |
| `tipo` | VARCHAR(10) | sim |  |  | Tipo. TEXTO / INTEIRO / DECIMAL / BOOLEANO / LISTA / JSON |
| `opcoes` | VARCHAR(500) | não |  |  | Opcoes. LISTA: valores separados por vírgula |
| `escopo` | VARCHAR(8) | sim |  | GLOBAL | Escopo. GLOBAL / COLIGADA / FILIAL |
| `valor_atual` | TEXT | não |  |  | Valor atual |
| `valor_padrao` | TEXT | não |  |  | Valor padrao |
| `vigencia_inicio` | DATE | não |  |  | Vigência início |
| `alcada_alteracao` | VARCHAR(12) | sim |  | ADMIN | Alcada alteracao. ADMIN / RESPONSAVEL |
| `permite_sobrescrever` | BOOLEAN | sim |  | True | Permite sobrescrever. empresa/filial podem divergir do grupo |
| `ambiente` | VARCHAR(12) | sim |  | PRODUCAO | Ambiente |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### adm_execucao_tratativas

Adm execucao tratativas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `execucao_id` | INTEGER | sim | FK → `wkf_execucoes_rotina.id` · índice |  | Execucao → wkf_execucoes_rotina.id |
| `status` | VARCHAR(12) | sim |  | EM_ANALISE | Situação. EM_ANALISE / RESOLVIDO / IGNORADO |
| `observacao` | TEXT | sim |  |  | Observação |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `resolvido_em` | DATETIME | não |  |  | Resolvido em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### adm_execucoes_backup

Adm execucoes backup

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `plano_id` | INTEGER | sim | FK → `adm_planos_backup.id` · índice |  | Plano → adm_planos_backup.id |
| `inicio` | DATETIME | sim | · índice |  | Início |
| `fim` | DATETIME | não |  |  | Fim |
| `status` | VARCHAR(18) | sim |  |  | Situação. SUCESSO / FALHA / COMANDO_GERADO / EXPURGADO |
| `arquivo` | VARCHAR(400) | não |  |  | Arquivo |
| `tamanho` | INTEGER | não |  |  | Tamanho |
| `sha256` | VARCHAR(64) | não |  |  | Sha256 |
| `comando` | TEXT | não |  |  | Comando. comando com a senha mascarada |
| `mensagem` | TEXT | não |  |  | Mensagem |
| `origem` | VARCHAR(8) | sim |  | MANUAL | Origem. MANUAL / AGENDA |

### adm_extensoes

Adm extensoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(40) | sim | UK |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `tipo` | VARCHAR(12) | sim |  |  | Tipo. MODULO / INTEGRACAO / RELATORIO / SCRIPT |
| `versao` | VARCHAR(20) | sim |  |  | Versão |
| `versao_minima_erp` | VARCHAR(20) | sim |  | 0.0.0 | Versão minima erp |
| `fornecedor` | VARCHAR(120) | sim |  |  | Fornecedor |
| `hash_pacote` | VARCHAR(64) | não |  |  | Hash pacote |
| `licenca_tipo` | VARCHAR(12) | sim |  | SUBSCRICAO | Licenca tipo. PERPETUA / SUBSCRICAO / GRATUITA |
| `licenca_chave_hash` | VARCHAR(64) | não |  |  | Licenca chave hash |
| `licenca_validade` | DATE | não |  |  | Licenca validade |
| `usuarios_max` | INTEGER | não |  |  | Usuários max |
| `status` | VARCHAR(10) | sim | · índice | INSTALADA | Situação |
| `ativada_em` | DATETIME | não |  |  | Ativada em. INSTALADA / ATIVA / INATIVA / EXPIRADA |
| `observacao` | TEXT | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### adm_feature_alvos

Adm feature alvos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `flag_id` | INTEGER | sim | FK → `adm_feature_flags.id` (ao excluir: CASCADE) · índice |  | Flag → adm_feature_flags.id |
| `grupo` | VARCHAR(20) | sim |  | * | Grupo. código do perfil, ADMIN ou * (todos) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` |  | Empresa (coligadas.id) |
| `habilitado` | BOOLEAN | sim |  | True | Habilitado |

### adm_feature_flags

Adm feature flags

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `chave_feature` | VARCHAR(60) | sim | UK |  | Chave feature |
| `descricao` | VARCHAR(255) | sim |  |  | Descrição |
| `modulos_afetados` | VARCHAR(200) | sim |  |  | Modulos afetados |
| `valor_habilitada` | BOOLEAN | sim |  | False | Valor habilitada |
| `percentual_rollout` | INTEGER | sim |  | 0 | Percentual rollout |
| `data_vigencia_inicio` | DATE | não |  |  | Data vigência início |
| `data_vigencia_fim` | DATE | não |  |  | Data vigência fim |
| `ambiente` | VARCHAR(12) | sim |  | PRODUCAO | Ambiente |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `status` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação. RASCUNHO / ATIVA / ENCERRADA |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### adm_filas

Adm filas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `nome_fila` | VARCHAR(40) | sim | UK |  | Nome fila |
| `origem` | VARCHAR(20) | sim |  |  | Origem. OUTBOX / WEBHOOK_RECEBIDO / OPERACAO_API / NOTIFICACAO |
| `prioridade` | INTEGER | sim |  | 5 | Prioridade |
| `consumidor` | VARCHAR(40) | não |  |  | Consumidor. rotina do agendador que consome |
| `dlq_configurada` | BOOLEAN | sim |  | True | Dlq configurada |
| `max_tentativas` | INTEGER | sim |  | 5 | Max tentativas |
| `retencao` | INTEGER | sim |  | 90 | Retencao. dias |
| `alerta_limite` | INTEGER | sim |  | 100 | Alerta limite |
| `ambiente` | VARCHAR(12) | sim |  | PRODUCAO | Ambiente |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### adm_incidentes_ti

Adm incidentes ti

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `numero` | VARCHAR(20) | sim | UK |  | Número. INC-AAAA-NNNN |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `descricao` | TEXT | sim |  |  | Descrição |
| `item_configuracao_id` | INTEGER | não | FK → `adm_itens_configuracao.id` |  | Item configuracao → adm_itens_configuracao.id |
| `impacto` | INTEGER | sim |  | 3 | Impacto. 1 alto … 3 baixo |
| `urgencia` | INTEGER | sim |  | 3 | Urgencia |
| `prioridade` | VARCHAR(2) | sim |  |  | Prioridade. P1..P4 (matriz impacto × urgência) |
| `prazo` | DATETIME | sim |  |  | Prazo. SLA de solução pela prioridade |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `problema_id` | INTEGER | não | FK → `adm_problemas.id` |  | Problema → adm_problemas.id |
| `status` | VARCHAR(14) | sim | · índice | ABERTO | Situação |
| `solucao` | TEXT | não |  |  | Solucao. ABERTO / EM_ATENDIMENTO / RESOLVIDO / FECHADO / CANCELADO |
| `resolvido_em` | DATETIME | não |  |  | Resolvido em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### adm_integracao_roteamentos

Adm integração roteamentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `parametro_id` | INTEGER | sim | FK → `adm_parametros_integracao.id` (ao excluir: CASCADE) · índice |  | Parâmetro → adm_parametros_integracao.id |
| `evento` | VARCHAR(60) | sim |  |  | Evento |
| `destino` | VARCHAR(200) | sim |  |  | Destino |
| `versao` | VARCHAR(10) | sim |  | v1 | Versão |

### adm_itens_configuracao

CMDB: item de configuração (servidor, banco, aplicação, integração, certificado) e dependências.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(30) | sim | UK |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `tipo` | VARCHAR(12) | sim |  |  | Tipo. SERVIDOR / BANCO / APLICACAO / INTEGRACAO / CERTIFICADO / REDE |
| `ambiente` | VARCHAR(12) | sim |  | PRODUCAO | Ambiente |
| `versao` | VARCHAR(40) | não |  |  | Versão |
| `criticidade` | VARCHAR(8) | sim |  | MEDIA | Criticidade. BAIXA / MEDIA / ALTA |
| `responsavel` | VARCHAR(120) | não |  |  | Responsável |
| `dependencias` | VARCHAR(300) | não |  |  | Dependencias. códigos separados por vírgula |
| `status` | VARCHAR(10) | sim |  | ATIVO | Situação. ATIVO / MANUTENCAO / DESATIVADO |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### adm_limites_alerta

Adm limites alerta

Únicas em conjunto: (servico, metrica)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `servico` | VARCHAR(40) | sim |  |  | Serviço |
| `metrica` | VARCHAR(30) | sim |  |  | Metrica |
| `limite` | NUMERIC(15, 4) | sim |  |  | Limite |
| `severidade` | VARCHAR(8) | sim |  | ALTA | Severidade. MEDIA / ALTA / CRITICA |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `responsavel_tecnico` | VARCHAR(120) | não |  |  | Responsável tecnico |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### adm_log_indices

Adm log índices

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `config_id` | INTEGER | sim | FK → `adm_config_logs.id` (ao excluir: CASCADE) · índice |  | Config → adm_config_logs.id |
| `campo` | VARCHAR(40) | sim |  |  | Campo |
| `frequencia` | VARCHAR(10) | sim |  | DIARIO | Frequência |
| `status` | VARCHAR(10) | sim |  | ATIVO | Situação |

### adm_manutencao

Modo de manutenção (linha única id=1):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ativo` | BOOLEAN | sim |  | False | Ativo (sim/não) |
| `mensagem` | VARCHAR(300) | sim |  | Sistema em manutenção. Tente novamente e | Mensagem |
| `motivo` | VARCHAR(300) | não |  |  | Motivo |
| `inicio` | DATETIME | não |  |  | Início |
| `fim_previsto` | DATETIME | não |  |  | Fim previsto |
| `alterado_por` | INTEGER | não | FK → `usuarios.id` |  | Alterado por → usuarios.id |
| `alterado_em` | DATETIME | não |  |  | Alterado em |

### adm_metricas_banco

Adm metricas banco

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `data` | DATETIME | sim | · índice |  | Data |
| `metrica` | VARCHAR(40) | sim | · índice |  | Metrica |
| `valor` | NUMERIC(18, 4) | sim |  |  | Valor |
| `unidade` | VARCHAR(10) | sim |  |  | Unidade |

### adm_mudancas

Adm mudancas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `numero` | VARCHAR(20) | sim | UK |  | Número. MUD-AAAA-NNNN |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `tipo` | VARCHAR(12) | sim |  | NORMAL | Tipo. PADRAO / NORMAL / EMERGENCIAL |
| `risco` | VARCHAR(8) | sim |  | MEDIO | Risco. BAIXO / MEDIO / ALTO |
| `problema_id` | INTEGER | não | FK → `adm_problemas.id` |  | Problema → adm_problemas.id |
| `item_configuracao_id` | INTEGER | não | FK → `adm_itens_configuracao.id` |  | Item configuracao → adm_itens_configuracao.id |
| `release_id` | INTEGER | não | FK → `adm_releases.id` |  | Release → adm_releases.id |
| `plano_implantacao` | TEXT | sim |  |  | Plano implantacao |
| `plano_rollback` | TEXT | não |  |  | Plano rollback |
| `janela_inicio` | DATETIME | não |  |  | Janela início |
| `janela_fim` | DATETIME | não |  |  | Janela fim |
| `solicitante_id` | INTEGER | não | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `parecer` | VARCHAR(500) | não |  |  | Parecer |
| `status` | VARCHAR(12) | sim | · índice | RASCUNHO | Situação |
| `implantada_em` | DATETIME | não |  |  | Implantada em. RASCUNHO / EM_APROVACAO / APROVADA / REPROVADA / IMPLANTADA / ENCERRADA / CANCELADA |
| `resultado` | TEXT | não |  |  | Resultado |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### adm_parametros_integracao

Adm parâmetros integração

Únicas em conjunto: (sistema, ambiente)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `sistema` | VARCHAR(60) | sim |  |  | Sistema |
| `sistema_externo_id` | INTEGER | não | FK → `int_sistemas.id` |  | Sistema externo → int_sistemas.id |
| `endpoint` | VARCHAR(300) | sim |  |  | Endpoint |
| `timeout` | INTEGER | sim |  | 30 | Timeout |
| `retry_max` | INTEGER | sim |  | 3 | Retry max |
| `retry_backoff_segundos` | INTEGER | sim |  | 30 | Retry backoff segundos |
| `limite_rate` | INTEGER | sim |  | 60 | Limite rate. requisições por minuto |
| `cofre_credencial` | VARCHAR(200) | não |  |  | Cofre credencial |
| `ambiente` | VARCHAR(12) | sim |  | PRODUCAO | Ambiente |
| `monitor_alerta` | VARCHAR(200) | não |  |  | Monitor alerta. e-mail ou canal |
| `status` | VARCHAR(10) | sim |  | RASCUNHO | Situação. RASCUNHO / ATIVO / INATIVO |
| `ultimo_teste` | DATETIME | não |  |  | Último teste |
| `ultimo_teste_resultado` | VARCHAR(300) | não |  |  | Último teste resultado |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### adm_planos_backup

Adm planos backup

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `nome` | VARCHAR(80) | sim | UK |  | Nome |
| `ambiente` | VARCHAR(12) | sim |  | PRODUCAO | Ambiente |
| `fonte_dados` | VARCHAR(200) | sim |  |  | Fonte dados. banco (URL sem senha) |
| `frequencia` | VARCHAR(8) | sim |  | DIARIO | Frequência. HORARIO / DIARIO / SEMANAL |
| `criptografia` | BOOLEAN | sim |  | True | Criptografia |
| `local_backup` | VARCHAR(300) | sim |  |  | Local backup |
| `retencao` | INTEGER | sim |  | 30 | Retencao. dias |
| `rpo_horas` | INTEGER | sim |  | 24 | Rpo horas |
| `rto_horas` | INTEGER | sim |  | 4 | Rto horas |
| `responsavel_tecnico` | VARCHAR(120) | não |  |  | Responsável tecnico |
| `teste_restore_ultimo` | DATETIME | não |  |  | Teste restore último |
| `hora_inicio` | INTEGER | não |  |  | Hora início |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### adm_problemas

Adm problemas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `numero` | VARCHAR(20) | sim | UK |  | Número. PRB-AAAA-NNNN |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `causa_raiz` | TEXT | não |  |  | Causa raiz |
| `solucao_contorno` | TEXT | não |  |  | Solucao contorno |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `status` | VARCHAR(14) | sim | · índice | ABERTO | Situação |
| `resolvido_em` | DATETIME | não |  |  | Resolvido em. ABERTO / EM_ANALISE / ERRO_CONHECIDO / RESOLVIDO / CANCELADO |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### adm_release_itens

Adm release itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `release_id` | INTEGER | sim | FK → `adm_releases.id` (ao excluir: CASCADE) · índice |  | Release → adm_releases.id |
| `item` | VARCHAR(200) | sim |  |  | Item |
| `ticket` | VARCHAR(40) | não |  |  | Ticket |
| `tipo` | VARCHAR(10) | sim |  |  | Tipo. FUNCAO / CORRECAO / MIGRACAO / SEGURANCA / CONFIG |
| `status` | VARCHAR(10) | sim |  | PRONTO | Situação. PRONTO / PENDENTE / REMOVIDO |

### adm_releases

Adm releases

Únicas em conjunto: (release, ambiente_destino)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `release` | VARCHAR(20) | sim |  |  | Release |
| `commit_hash` | VARCHAR(40) | sim |  |  | Commit hash |
| `ambiente_destino` | VARCHAR(12) | sim |  |  | Ambiente destino |
| `data_implantacao` | DATETIME | não |  |  | Data implantacao. planejada; real ao implantar |
| `checklist_migracao` | TEXT | não |  |  | Checklist migracao |
| `plano_rollback` | TEXT | não |  |  | Plano rollback |
| `solicitante_id` | INTEGER | não | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `responsavel_aprovacao_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável aprovação → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `implantado_em` | DATETIME | não |  |  | Implantado em |
| `status` | VARCHAR(10) | sim | · índice | PLANEJADA | Situação |
| `observacao` | TEXT | não |  |  | Observação. PLANEJADA / APROVADA / IMPLANTADA / REVERTIDA / CANCELADA |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### adm_repositorios_storage

Adm repositorios storage

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `repositorio` | VARCHAR(60) | sim | UK |  | Repositorio |
| `tipo` | VARCHAR(10) | sim |  | BANCO | Tipo. BANCO / DISCO / OBJETO |
| `origem` | VARCHAR(30) | sim |  | DOCUMENTOS | Origem. DOCUMENTOS / BACKUPS |
| `criptografia` | VARCHAR(30) | sim |  | EM_REPOUSO_BANCO | Criptografia |
| `retencao_politica` | VARCHAR(200) | não |  |  | Retencao politica |
| `limite_gb` | NUMERIC(12, 3) | sim |  | 10 | Limite gb |
| `responsavel_tecnico` | VARCHAR(120) | não |  |  | Responsável tecnico |
| `ambiente` | VARCHAR(12) | sim |  | PRODUCAO | Ambiente |
| `ultima_verificacao` | DATETIME | não |  |  | Última verificacao |
| `ultima_verificacao_resultado` | VARCHAR(300) | não |  |  | Última verificacao resultado |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### adm_restauracoes

Adm restauracoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `plano_id` | INTEGER | sim | FK → `adm_planos_backup.id` (ao excluir: CASCADE) · índice |  | Plano → adm_planos_backup.id |
| `execucao_id` | INTEGER | sim | FK → `adm_execucoes_backup.id` |  | Execucao → adm_execucoes_backup.id |
| `data` | DATETIME | sim |  |  | Data |
| `ambiente_isolado` | BOOLEAN | sim |  | True | Ambiente isolado |
| `resultado` | VARCHAR(10) | sim |  |  | Resultado. OK / FALHA |
| `detalhe` | TEXT | não |  |  | Detalhe |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `duracao_segundos` | INTEGER | não |  |  | Duracao segundos |

### adm_suites_teste

Adm suites teste

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `suite_testes` | VARCHAR(120) | sim |  |  | Suite testes |
| `ambiente` | VARCHAR(12) | sim |  | HOMOLOGACAO | Ambiente |
| `ambiente_isolado` | BOOLEAN | sim |  | True | Ambiente isolado |
| `conjunto_dados_sinteticos` | TEXT | não |  |  | Conjunto dados sinteticos. JSON {entidade: quantidade} |
| `mascara_sensiveis` | BOOLEAN | sim |  | True | Mascara sensiveis |
| `criterios_aceite` | TEXT | sim |  |  | Criterios aceite |
| `versao_aplicacao` | VARCHAR(20) | não |  |  | Versão aplicacao |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `status` | VARCHAR(12) | sim | · índice | RASCUNHO | Situação |
| `resultados` | TEXT | não |  |  | Resultados. RASCUNHO / EM_EXECUCAO / APROVADA / REPROVADA |
| `concluida_em` | DATETIME | não |  |  | Concluida em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### adm_tarefas

Configuração de uma rotina do agendador (ROTINAS):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `nome_job` | VARCHAR(40) | sim | UK |  | Nome job |
| `cron` | VARCHAR(60) | sim |  | */5 * * * * | Cron |
| `timezone` | VARCHAR(40) | sim |  | calculado | Timezone. fuso de operação (TZ) |
| `servico_executor` | VARCHAR(40) | sim |  | backend | Serviço executor |
| `parametros` | TEXT | não |  |  | Parâmetros. JSON |
| `tempo_maximo` | INTEGER | sim |  | 300 | Tempo máximo. segundos |
| `retry_policy` | VARCHAR(12) | sim |  | NENHUMA | Retry policy. NENHUMA / 1X / 3X |
| `habilitado` | BOOLEAN | sim |  | True | Habilitado |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `minutos_padrao_item` | DOUBLE | não |  |  | Minutos padrao item |
| `linha_base_minutos_mes` | INTEGER | não |  |  | Linha base minutos mes |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### adm_verificacoes_saude

Adm verificacoes saude

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `data_execucao` | DATETIME | sim | · índice |  | Data execucao |
| `status_operacional` | VARCHAR(10) | sim |  |  | Status operacional. OK / ALERTA / CRITICO |
| `alertas` | INTEGER | sim |  | 0 | Alertas |
| `detalhe` | TEXT | sim |  |  | Detalhe. JSON do painel no momento |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
