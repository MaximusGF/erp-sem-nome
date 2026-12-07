# Integrações e importações

26 tabelas, 311 colunas, 47 chaves estrangeiras. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#INTEGRACOES)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`imp_aprovacoes`](#imp-aprovacoes) | Imp aprovacoes | 10 |
| [`imp_conector_execucoes`](#imp-conector-execucoes) | Imp conector execucoes | 9 |
| [`imp_conectores`](#imp-conectores) | De onde vêm as linhas quando não é arquivo: | 25 |
| [`imp_de_para`](#imp-de-para) | Valor da origem que o ERP não reconhece → valor que ele reconhece (código de cliente, conta, natureza...). | 9 |
| [`imp_historico_legado`](#imp-historico-legado) | Registro do sistema antigo guardado só para consulta (não vira movimento no ERP). | 11 |
| [`imp_jobs`](#imp-jobs) | Uma carga: arquivo, modo, estado e totais (ERP-0312, ERP-0314, ERP-0316). | 28 |
| [`imp_linhas`](#imp-linhas) | Linha do arquivo com o que foi lido, o resultado e o registro que ela criou (ERP-0316/0326). | 11 |
| [`imp_marcacoes_ponto`](#imp-marcacoes-ponto) | Marcação importada do relógio (AFD da Portaria 671 ou da 1510) ou de planilha; a apuração da jornada é da folha. | 8 |
| [`imp_modelos`](#imp-modelos) | Mapeamento salvo coluna de origem → campo do ERP, por entidade (ERP-0315). | 10 |
| [`imp_regras_aprovacao`](#imp-regras-aprovacao) | Carga que precisa de aprovação de outra pessoa antes de executar (entidade, valor mínimo ou linhas). | 9 |
| [`int_chaves_api`](#int-chaves-api) | Credencial de um sistema externo, com escopo de coligada e de operações. | 17 |
| [`int_entregas_webhook`](#int-entregas-webhook) | Tentativa de entrega de um evento a um assinante (ERP-0336: | 9 |
| [`int_eventos_saida`](#int-eventos-saida) | Outbox: evento publicado pelo ERP, entregue aos assinantes depois (ERP-0332/0334/0336). | 10 |
| [`int_incidentes`](#int-incidentes) | Int incidentes | 16 |
| [`int_mapeamentos`](#int-mapeamentos) | De-para de campos de um sistema externo para o contrato do ERP, com transformação. | 11 |
| [`int_operacao_pendencias`](#int-operacao-pendencias) | Int operação pendencias | 3 |
| [`int_operacoes`](#int-operacoes) | Uma requisição inbound: | 22 |
| [`int_pendencias_cadastrais`](#int-pendencias-cadastrais) | Referência que o sistema de origem mandou e o ERP não reconhece (parceiro, natureza, centro de custo, filial). | 13 |
| [`int_reacoes_execucoes`](#int-reacoes-execucoes) | Uma reação interna executada (ou tentada) para um evento do outbox. | 10 |
| [`int_referencias_externas`](#int-referencias-externas) | Ponte entre o identificador do sistema de origem e o registro interno (ERP-0315/Odoo external id). | 6 |
| [`int_referencias_meta`](#int-referencias-meta) | Int referencias meta | 11 |
| [`int_sistemas`](#int-sistemas) | Aplicação que troca dados com o ERP (ERP-0329: | 10 |
| [`int_spans`](#int-spans) | Trecho de um trace W3C (traceparent): | 12 |
| [`int_versoes_api`](#int-versoes-api) | Ciclo de vida de uma rota da API pública: | 10 |
| [`int_webhooks`](#int-webhooks) | Assinatura de eventos por um sistema externo, com HMAC e política de retentativa (ERP-0332). | 10 |
| [`int_webhooks_recebidos`](#int-webhooks-recebidos) | Evento que chegou de fora (banco/PSP/provedor), com idempotência própria (ERP-0337/0342). | 11 |

## Diagrama de entidades e relacionamentos

Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário abaixo. Caixas com `externa` são tabelas de outro módulo. Linha `||--o{`: a ligação é obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

![Diagrama ER: Integrações e importações](diagramas/integracoes.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    imp_aprovacoes {
        int id PK
        int job_id FK,UK
        int regra_id FK
        int solicitado_por FK
        int decidido_por FK
    }
    imp_conector_execucoes {
        int id PK
        int conector_id FK
        int job_id FK
    }
    imp_conectores {
        int id PK
        int coligada_id FK
        int filial_id FK
        int sistema_id FK
        int usuario_id FK
    }
    imp_de_para {
        int id PK
        int coligada_id FK
        int usuario_id FK
    }
    imp_historico_legado {
        int id PK
        int coligada_id FK
        int job_id FK
    }
    imp_jobs {
        int id PK
        int coligada_id FK
        int filial_id FK
        int sistema_id FK
        int usuario_id FK
    }
    imp_linhas {
        int id PK
        int job_id FK
    }
    imp_marcacoes_ponto {
        int id PK
        int filial_id FK
        int funcionario_id FK
        int job_id FK
    }
    imp_modelos {
        int id PK
    }
    imp_regras_aprovacao {
        int id PK
        int coligada_id FK
        int perfil_id FK
    }
    int_chaves_api {
        int id PK
        int sistema_id FK
        varchar prefixo UK
        int coligada_id FK
        int filial_id FK
    }
    int_entregas_webhook {
        int id PK
        int evento_id FK
        int assinatura_id FK
    }
    int_eventos_saida {
        int id PK
    }
    int_incidentes {
        int id PK
        int coligada_id FK
        int fechado_por FK
    }
    int_mapeamentos {
        int id PK
        int sistema_id FK
    }
    int_operacao_pendencias {
        int id PK
        int operacao_id FK
        int pendencia_id FK
    }
    int_operacoes {
        int id PK
        int sistema_id FK
        int chave_id FK
        int coligada_id FK
    }
    int_pendencias_cadastrais {
        int id PK
        int sistema_id FK
        int coligada_id FK
        int resolvido_por FK
    }
    int_reacoes_execucoes {
        int id PK
        int evento_id FK
    }
    int_referencias_externas {
        int id PK
        int sistema_id FK
    }
    int_referencias_meta {
        int id PK
        int referencia_id FK,UK
        int empresa_origem_id FK
        int verificado_por_id FK
    }
    int_sistemas {
        int id PK
        varchar codigo UK
    }
    int_spans {
        int id PK
    }
    int_versoes_api {
        int id PK
    }
    int_webhooks {
        int id PK
        int sistema_id FK
    }
    int_webhooks_recebidos {
        int id PK
        int sistema_id FK
    }
    coligadas {
        externa nucleo
    }
    filiais {
        externa nucleo
    }
    funcionarios {
        externa rh
    }
    perfis {
        externa seguranca
    }
    usuarios {
        externa nucleo
    }
    usuarios |o--o{ imp_aprovacoes : "decidido_por"
    imp_jobs ||--o{ imp_aprovacoes : "job_id"
    imp_regras_aprovacao |o--o{ imp_aprovacoes : "regra_id"
    usuarios |o--o{ imp_aprovacoes : "solicitado_por"
    imp_conectores ||--o{ imp_conector_execucoes : "conector_id"
    imp_jobs |o--o{ imp_conector_execucoes : "job_id"
    coligadas ||--o{ imp_conectores : "coligada_id"
    filiais |o--o{ imp_conectores : "filial_id"
    int_sistemas |o--o{ imp_conectores : "sistema_id"
    usuarios |o--o{ imp_conectores : "usuario_id"
    coligadas ||--o{ imp_de_para : "coligada_id"
    usuarios |o--o{ imp_de_para : "usuario_id"
    coligadas ||--o{ imp_historico_legado : "coligada_id"
    imp_jobs |o--o{ imp_historico_legado : "job_id"
    coligadas ||--o{ imp_jobs : "coligada_id"
    filiais |o--o{ imp_jobs : "filial_id"
    int_sistemas |o--o{ imp_jobs : "sistema_id"
    usuarios |o--o{ imp_jobs : "usuario_id"
    imp_jobs ||--o{ imp_linhas : "job_id"
    filiais ||--o{ imp_marcacoes_ponto : "filial_id"
    funcionarios ||--o{ imp_marcacoes_ponto : "funcionario_id"
    imp_jobs |o--o{ imp_marcacoes_ponto : "job_id"
    coligadas ||--o{ imp_regras_aprovacao : "coligada_id"
    perfis |o--o{ imp_regras_aprovacao : "perfil_id"
    coligadas ||--o{ int_chaves_api : "coligada_id"
    filiais |o--o{ int_chaves_api : "filial_id"
    int_sistemas ||--o{ int_chaves_api : "sistema_id"
    int_webhooks ||--o{ int_entregas_webhook : "assinatura_id"
    int_eventos_saida ||--o{ int_entregas_webhook : "evento_id"
    coligadas ||--o{ int_incidentes : "coligada_id"
    usuarios |o--o{ int_incidentes : "fechado_por"
    int_sistemas ||--o{ int_mapeamentos : "sistema_id"
    int_operacoes ||--o{ int_operacao_pendencias : "operacao_id"
    int_pendencias_cadastrais ||--o{ int_operacao_pendencias : "pendencia_id"
    int_chaves_api |o--o{ int_operacoes : "chave_id"
    coligadas ||--o{ int_operacoes : "coligada_id"
    int_sistemas ||--o{ int_operacoes : "sistema_id"
    coligadas ||--o{ int_pendencias_cadastrais : "coligada_id"
    usuarios |o--o{ int_pendencias_cadastrais : "resolvido_por"
    int_sistemas ||--o{ int_pendencias_cadastrais : "sistema_id"
    int_eventos_saida ||--o{ int_reacoes_execucoes : "evento_id"
    int_sistemas ||--o{ int_referencias_externas : "sistema_id"
    coligadas |o--o{ int_referencias_meta : "empresa_origem_id"
    int_referencias_externas ||--o{ int_referencias_meta : "referencia_id"
    usuarios |o--o{ int_referencias_meta : "verificado_por_id"
    int_sistemas ||--o{ int_webhooks : "sistema_id"
    int_sistemas ||--o{ int_webhooks_recebidos : "sistema_id"
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `imp_aprovacoes` | `decidido_por` | `usuarios` | Empresas e filiais |
| `imp_aprovacoes` | `solicitado_por` | `usuarios` | Empresas e filiais |
| `imp_conectores` | `coligada_id` | `coligadas` | Empresas e filiais |
| `imp_conectores` | `filial_id` | `filiais` | Empresas e filiais |
| `imp_conectores` | `usuario_id` | `usuarios` | Empresas e filiais |
| `imp_de_para` | `coligada_id` | `coligadas` | Empresas e filiais |
| `imp_de_para` | `usuario_id` | `usuarios` | Empresas e filiais |
| `imp_historico_legado` | `coligada_id` | `coligadas` | Empresas e filiais |
| `imp_jobs` | `coligada_id` | `coligadas` | Empresas e filiais |
| `imp_jobs` | `filial_id` | `filiais` | Empresas e filiais |
| `imp_jobs` | `usuario_id` | `usuarios` | Empresas e filiais |
| `imp_marcacoes_ponto` | `filial_id` | `filiais` | Empresas e filiais |
| `imp_marcacoes_ponto` | `funcionario_id` | `funcionarios` | RH e folha |
| `imp_regras_aprovacao` | `coligada_id` | `coligadas` | Empresas e filiais |
| `imp_regras_aprovacao` | `perfil_id` | `perfis` | Segurança (perfis e governança de acessos) |
| `int_chaves_api` | `coligada_id` | `coligadas` | Empresas e filiais |
| `int_chaves_api` | `filial_id` | `filiais` | Empresas e filiais |
| `int_incidentes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `int_incidentes` | `fechado_por` | `usuarios` | Empresas e filiais |
| `int_operacoes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `int_pendencias_cadastrais` | `coligada_id` | `coligadas` | Empresas e filiais |
| `int_pendencias_cadastrais` | `resolvido_por` | `usuarios` | Empresas e filiais |
| `int_referencias_meta` | `empresa_origem_id` | `coligadas` | Empresas e filiais |
| `int_referencias_meta` | `verificado_por_id` | `usuarios` | Empresas e filiais |
| `adm_parametros_integracao` | `sistema_externo_id` | `int_sistemas` | Administração técnica (entra) |
| `cad_propostas_saneamento` | `sistema_id` | `int_sistemas` | Cadastros (entra) |
| `cml_orcamentos_externos` | `sistema_id` | `int_sistemas` | Comercial, CRM e serviços (entra) |
| `rh_justificativas_ponto` | `marcacao_importada_id` | `imp_marcacoes_ponto` | RH e folha (entra) |
| `rh_marcacoes` | `marcacao_importada_id` | `imp_marcacoes_ponto` | RH e folha (entra) |

## Dicionário das tabelas

### imp_aprovacoes

Imp aprovacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `job_id` | INTEGER | sim | FK UK → `imp_jobs.id` (ao excluir: CASCADE) |  | Job → imp_jobs.id |
| `regra_id` | INTEGER | não | FK → `imp_regras_aprovacao.id` |  | Regra → imp_regras_aprovacao.id |
| `estado` | VARCHAR(10) | sim |  | PENDENTE | Situação no fluxo. PENDENTE / APROVADA / REJEITADA |
| `solicitado_por` | INTEGER | não | FK → `usuarios.id` |  | Solicitado por → usuarios.id |
| `solicitado_em` | DATETIME | sim |  |  | Solicitado em |
| `decidido_por` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `comentario` | VARCHAR(300) | não |  |  | Comentario |
| `checksum_aprovado` | VARCHAR(64) | não |  |  | Checksum aprovado. linhas que foram aprovadas |

### imp_conector_execucoes

Imp conector execucoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `conector_id` | INTEGER | sim | FK → `imp_conectores.id` (ao excluir: CASCADE) · índice |  | Conector → imp_conectores.id |
| `origem` | VARCHAR(8) | sim |  |  | Origem. MANUAL / AGENDA |
| `inicio` | DATETIME | sim |  |  | Início |
| `fim` | DATETIME | não |  |  | Fim |
| `linhas` | INTEGER | sim |  | 0 | Linhas |
| `job_id` | INTEGER | não | FK → `imp_jobs.id` |  | Job → imp_jobs.id |
| `sucesso` | BOOLEAN | sim |  | False | Sucesso |
| `mensagem` | TEXT | não |  |  | Mensagem |

### imp_conectores

De onde vêm as linhas quando não é arquivo:

Únicas em conjunto: (coligada_id, nome)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | não | FK → `filiais.id` |  | Filial (filiais.id) |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `tipo` | VARCHAR(5) | sim |  |  | Tipo. BANCO / API |
| `entidade` | VARCHAR(30) | sim |  |  | Entidade |
| `modo` | VARCHAR(12) | sim |  | OPERACIONAL | Modo |
| `sistema_id` | INTEGER | não | FK → `int_sistemas.id` |  | Sistema → int_sistemas.id |
| `endereco_cifrado` | BLOB | sim |  |  | Endereço cifrado. DSN do banco ou URL da API (cifrado: pode ter senha) |
| `consulta` | TEXT | não |  |  | Consulta. SELECT (banco) ou caminho da lista no JSON (API) |
| `cabecalhos_cifrados` | BLOB | não |  |  | Cabecalhos cifrados. API: JSON de cabeçalhos (token) |
| `campo_proxima_pagina` | VARCHAR(80) | não |  |  | Campo proxima pagina. API paginada: caminho da próxima URL |
| `mapeamento` | TEXT | não |  |  | Mapeamento. JSON {coluna_origem: campo} |
| `padroes` | TEXT | não |  |  | Padroes |
| `limite_linhas` | INTEGER | sim |  | 5000 | Limite linhas |
| `executar_automatico` | BOOLEAN | sim |  | False | Executar automatico. sem pendência e sem aprovação, já executa |
| `atualizar_existentes` | BOOLEAN | sim |  | False | Atualizar existentes |
| `frequencia` | VARCHAR(8) | sim |  | MANUAL | Frequência. MANUAL / HORARIA / DIARIA / SEMANAL |
| `hora` | INTEGER | sim |  | 2 | Hora |
| `dia_semana` | INTEGER | sim |  | 0 | Dia semana. 0 = segunda |
| `proxima_execucao` | DATETIME | não |  |  | Proxima execucao |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id). dono das cargas agendadas |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### imp_de_para

Valor da origem que o ERP não reconhece → valor que ele reconhece (código de cliente, conta, natureza...).

Únicas em conjunto: (coligada_id, entidade, campo, valor_origem)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `entidade` | VARCHAR(30) | sim |  |  | Entidade. "*" = todas |
| `campo` | VARCHAR(60) | sim |  |  | Campo |
| `valor_origem` | VARCHAR(200) | sim |  |  | Valor origem |
| `valor_destino` | VARCHAR(200) | sim |  |  | Valor destino |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### imp_historico_legado

Registro do sistema antigo guardado só para consulta (não vira movimento no ERP).

Únicas em conjunto: (coligada_id, sistema, entidade, chave_externa)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `sistema` | VARCHAR(40) | sim |  |  | Sistema |
| `entidade` | VARCHAR(40) | sim | · índice |  | Entidade. PEDIDO, NOTA, TITULO, OCORRENCIA... |
| `chave_externa` | VARCHAR(80) | sim |  |  | Chave externa |
| `referencia` | VARCHAR(80) | não | · índice |  | Referência. CPF/CNPJ, código do produto... |
| `data` | DATE | não | · índice |  | Data |
| `descricao` | VARCHAR(300) | sim |  |  | Descrição |
| `valor` | NUMERIC(15, 2) | não |  |  | Valor |
| `dados` | TEXT | sim |  | {} | Dados |
| `job_id` | INTEGER | não | FK → `imp_jobs.id` |  | Job → imp_jobs.id |

### imp_jobs

Uma carga: arquivo, modo, estado e totais (ERP-0312, ERP-0314, ERP-0316).

Únicas em conjunto: (coligada_id, idempotency_key)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | não | FK → `filiais.id` |  | Filial (filiais.id) |
| `entidade` | VARCHAR(30) | sim | · índice |  | Entidade |
| `modo` | VARCHAR(12) | sim |  | OPERACIONAL | Modo |
| `sistema_id` | INTEGER | não | FK → `int_sistemas.id` |  | Sistema → int_sistemas.id. origem, quando houver |
| `arquivo_nome` | VARCHAR(200) | sim |  |  | Arquivo nome |
| `formato` | VARCHAR(6) | sim |  |  | Formato. CSV / XLSX |
| `checksum` | VARCHAR(64) | sim |  |  | Checksum |
| `tamanho_bytes` | INTEGER | sim |  | 0 | Tamanho bytes |
| `idempotency_key` | VARCHAR(80) | sim | · índice |  | Idempotency key |
| `competencia` | DATE | não |  |  | Competencia |
| `mapeamento` | TEXT | não |  |  | Mapeamento |
| `estado` | VARCHAR(12) | sim | · índice | CARREGADO | Situação no fluxo |
| `total_linhas` | INTEGER | sim |  | 0 | Total linhas |
| `validas` | INTEGER | sim |  | 0 | Validas |
| `invalidas` | INTEGER | sim |  | 0 | Invalidas |
| `criadas` | INTEGER | sim |  | 0 | Criadas |
| `atualizadas` | INTEGER | sim |  | 0 | Atualizadas |
| `ignoradas` | INTEGER | sim |  | 0 | Ignoradas |
| `valor_total` | NUMERIC(15, 2) | sim |  | 0 | Valor total |
| `erro` | TEXT | não |  |  | Erro |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `executado_em` | DATETIME | não |  |  | Executado em |
| `revertido_em` | DATETIME | não |  |  | Revertido em |
| `motivo_reversao` | VARCHAR(255) | não |  |  | Motivo reversao |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### imp_linhas

Linha do arquivo com o que foi lido, o resultado e o registro que ela criou (ERP-0316/0326).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `job_id` | INTEGER | sim | FK → `imp_jobs.id` (ao excluir: CASCADE) · índice |  | Job → imp_jobs.id |
| `numero` | INTEGER | sim |  |  | Número. linha do arquivo (1 = primeira após o cabeçalho) |
| `dados` | TEXT | sim |  |  | Dados. JSON da linha, já mapeada |
| `chave_externa` | VARCHAR(80) | não | · índice |  | Chave externa |
| `estado` | VARCHAR(10) | sim | · índice | VALIDA | Situação no fluxo |
| `erros` | TEXT | não |  |  | Erros |
| `registro_id` | INTEGER | não |  |  | Registro |
| `registro_tipo` | VARCHAR(30) | não |  |  | Registro tipo |
| `valor` | NUMERIC(15, 2) | não |  |  | Valor |
| `observacao` | VARCHAR(255) | não |  |  | Observação |

### imp_marcacoes_ponto

Marcação importada do relógio (AFD da Portaria 671 ou da 1510) ou de planilha; a apuração da jornada é da folha.

Únicas em conjunto: (funcionario_id, data_hora); (rep, nsr)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `data_hora` | DATETIME | sim | · índice |  | Data hora |
| `nsr` | VARCHAR(9) | não |  |  | Nsr |
| `rep` | VARCHAR(17) | não |  |  | Rep. número de fabricação do REP |
| `origem` | VARCHAR(5) | sim |  | CSV | Origem. AFD / CSV |
| `job_id` | INTEGER | não | FK → `imp_jobs.id` |  | Job → imp_jobs.id |

### imp_modelos

Mapeamento salvo coluna de origem → campo do ERP, por entidade (ERP-0315).

Únicas em conjunto: (entidade, nome)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `entidade` | VARCHAR(30) | sim | · índice |  | Entidade |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `mapeamento` | TEXT | sim |  |  | Mapeamento. JSON {coluna_origem: campo_destino} |
| `transformacoes` | TEXT | não |  |  | Transformacoes. JSON {campo: regra} |
| `valores_padrao` | TEXT | não |  |  | Valores padrao. JSON {campo: valor} |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### imp_regras_aprovacao

Carga que precisa de aprovação de outra pessoa antes de executar (entidade, valor mínimo ou linhas).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `entidade` | VARCHAR(30) | sim |  |  | Entidade. "*" = todas |
| `valor_minimo` | NUMERIC(15, 2) | sim |  | 0 | Valor mínimo |
| `linhas_minimas` | INTEGER | sim |  | 0 | Linhas minimas |
| `perfil_id` | INTEGER | não | FK → `perfis.id` |  | Perfil → perfis.id. quem pode aprovar (vazio = IMP executar) |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### int_chaves_api

Credencial de um sistema externo, com escopo de coligada e de operações.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `sistema_id` | INTEGER | sim | FK → `int_sistemas.id` · índice |  | Sistema → int_sistemas.id |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `prefixo` | VARCHAR(12) | sim | UK · índice |  | Prefixo |
| `segredo_hash` | VARCHAR(200) | sim |  |  | Segredo hash |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id). isolamento por empresa |
| `filial_id` | INTEGER | não | FK → `filiais.id` |  | Filial (filiais.id) |
| `escopos` | VARCHAR(300) | sim |  |  | Escopos. operações autorizadas, separadas por vírgula |
| `ip_allowlist` | VARCHAR(300) | não |  |  | Ip allowlist |
| `vigencia_inicio` | DATE | não |  |  | Vigência início |
| `vigencia_fim` | DATE | não |  |  | Vigência fim |
| `limite_por_minuto` | INTEGER | sim |  | 120 | Limite por minuto |
| `ultimo_uso` | DATETIME | não |  |  | Último uso |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |
| `revogada_em` | DATETIME | não |  |  | Revogada em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### int_entregas_webhook

Tentativa de entrega de um evento a um assinante (ERP-0336:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `evento_id` | INTEGER | sim | FK → `int_eventos_saida.id` (ao excluir: CASCADE) · índice |  | Evento → int_eventos_saida.id |
| `assinatura_id` | INTEGER | sim | FK → `int_webhooks.id` · índice |  | Assinatura → int_webhooks.id |
| `tentativa` | INTEGER | sim |  |  | Tentativa |
| `data` | DATETIME | sim |  |  | Data |
| `sucesso` | BOOLEAN | sim |  | False | Sucesso |
| `http_status` | INTEGER | não |  |  | Http status |
| `resposta` | TEXT | não |  |  | Resposta |
| `assinatura_hmac` | VARCHAR(80) | não |  |  | Assinatura hmac |

### int_eventos_saida

Outbox: evento publicado pelo ERP, entregue aos assinantes depois (ERP-0332/0334/0336).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `tipo` | VARCHAR(50) | sim | · índice |  | Tipo. ex.: titulo.criado, pagamento.liquidado |
| `chave_agregado` | VARCHAR(80) | sim | · índice |  | Chave agregado. documento_tipo:id |
| `payload` | TEXT | sim |  |  | Payload |
| `estado` | VARCHAR(12) | sim | · índice | PENDENTE | Situação no fluxo |
| `tentativas` | INTEGER | sim |  | 0 | Tentativas |
| `proxima_tentativa` | DATETIME | não |  |  | Proxima tentativa |
| `ultima_resposta` | TEXT | não |  |  | Última resposta |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |
| `entregue_em` | DATETIME | não |  |  | Entregue em |

### int_incidentes

Int incidentes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `integracao` | VARCHAR(40) | sim | · índice |  | Integração |
| `origem_tipo` | VARCHAR(30) | sim | · índice |  | Origem tipo. OPERACAO / EVENTO / ... |
| `origem_id` | INTEGER | sim | · índice |  | Origem |
| `estado` | VARCHAR(14) | sim | · índice | ABERTO | Situação no fluxo |
| `classificacao` | VARCHAR(18) | sim |  | OUTRO | Classificacao |
| `descricao` | TEXT | sim |  |  | Descrição |
| `consultado_em` | DATETIME | não |  |  | Consultado em |
| `resultado_consulta` | VARCHAR(14) | não |  |  | Resultado consulta |
| `detalhe_consulta` | VARCHAR(255) | não |  |  | Detalhe consulta |
| `fechado_em` | DATETIME | não |  |  | Fechado em |
| `fechado_por` | INTEGER | não | FK → `usuarios.id` |  | Fechado por → usuarios.id |
| `resolucao` | VARCHAR(255) | não |  |  | Resolucao |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### int_mapeamentos

De-para de campos de um sistema externo para o contrato do ERP, com transformação.

Únicas em conjunto: (sistema_id, entidade, campo_destino)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `sistema_id` | INTEGER | sim | FK → `int_sistemas.id` · índice |  | Sistema → int_sistemas.id |
| `entidade` | VARCHAR(30) | sim | · índice |  | Entidade. TITULO_PAGAR, TITULO_RECEBER, SOLICITACAO... |
| `campo_origem` | VARCHAR(120) | não |  |  | Campo origem. caminho no JSON de origem: a.b.c |
| `campo_destino` | VARCHAR(80) | sim |  |  | Campo destino |
| `transformacao` | VARCHAR(12) | sim |  | NENHUMA | Transformacao |
| `parametro` | VARCHAR(500) | não |  |  | Parâmetro. valor fixo, tabela de-para "A=1;B=2", formato |
| `obrigatorio` | BOOLEAN | sim |  | False | Obrigatorio |
| `ordem` | INTEGER | sim |  | 0 | Ordem |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### int_operacao_pendencias

Int operação pendencias

Únicas em conjunto: (operacao_id, pendencia_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `operacao_id` | INTEGER | sim | FK → `int_operacoes.id` (ao excluir: CASCADE) · índice |  | Operação → int_operacoes.id |
| `pendencia_id` | INTEGER | sim | FK → `int_pendencias_cadastrais.id` (ao excluir: CASCADE) · índice |  | Pendencia → int_pendencias_cadastrais.id |

### int_operacoes

Uma requisição inbound:

Únicas em conjunto: (sistema_id, idempotency_key)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `sistema_id` | INTEGER | sim | FK → `int_sistemas.id` · índice |  | Sistema → int_sistemas.id |
| `chave_id` | INTEGER | não | FK → `int_chaves_api.id` |  | Chave → int_chaves_api.id |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `tipo` | VARCHAR(25) | sim | · índice |  | Tipo |
| `idempotency_key` | VARCHAR(80) | sim | · índice |  | Idempotency key |
| `external_id` | VARCHAR(80) | não | · índice |  | External |
| `correlation_id` | VARCHAR(40) | sim | · índice |  | Correlation |
| `payload_hash` | VARCHAR(64) | sim |  |  | Payload hash |
| `payload` | TEXT | sim |  |  | Payload |
| `estado` | VARCHAR(10) | sim | · índice | RECEBIDA | Situação no fluxo |
| `documento_tipo` | VARCHAR(40) | não |  |  | Documento tipo |
| `documento_id` | INTEGER | não |  |  | Documento |
| `documento_ids` | VARCHAR(300) | não |  |  | Documento ids. quando a operação cria várias parcelas |
| `resultado` | TEXT | não |  |  | Resultado |
| `erro` | TEXT | não |  |  | Erro |
| `tentativas` | INTEGER | sim |  | 1 | Tentativas |
| `duracao_ms` | INTEGER | não |  |  | Duracao ms |
| `recebida_em` | DATETIME | sim |  |  | Recebida em |
| `concluida_em` | DATETIME | não |  |  | Concluida em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### int_pendencias_cadastrais

Referência que o sistema de origem mandou e o ERP não reconhece (parceiro, natureza, centro de custo, filial).

Únicas em conjunto: (sistema_id, entidade, id_externo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `sistema_id` | INTEGER | sim | FK → `int_sistemas.id` · índice |  | Sistema → int_sistemas.id |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `entidade` | VARCHAR(30) | sim |  |  | Entidade. PARCEIRO / NATUREZA / CENTRO_CUSTO / FILIAL |
| `id_externo` | VARCHAR(80) | sim |  |  | Id externo |
| `mensagem` | VARCHAR(300) | sim |  |  | Mensagem |
| `sugestao` | TEXT | sim |  | {} | Sugestao. o que se sabe da origem (documento, papel) |
| `estado` | VARCHAR(10) | sim | · índice | ABERTA | Situação no fluxo. ABERTA / RESOLVIDA / DESCARTADA |
| `registro_id` | INTEGER | não |  |  | Registro |
| `resolvido_por` | INTEGER | não | FK → `usuarios.id` |  | Resolvido por → usuarios.id |
| `resolvido_em` | DATETIME | não |  |  | Resolvido em |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  |  | Data e hora da última alteração |

### int_reacoes_execucoes

Uma reação interna executada (ou tentada) para um evento do outbox.

Únicas em conjunto: (evento_id, reacao)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `evento_id` | INTEGER | sim | FK → `int_eventos_saida.id` · índice |  | Evento → int_eventos_saida.id |
| `evento_tipo` | VARCHAR(50) | sim | · índice |  | Evento tipo |
| `reacao` | VARCHAR(80) | sim | · índice |  | Reacao |
| `estado` | VARCHAR(10) | sim | · índice |  | Situação no fluxo |
| `tentativas` | INTEGER | sim |  | 0 | Tentativas |
| `proxima_tentativa` | DATETIME | não |  |  | Proxima tentativa |
| `resultado` | TEXT | não |  |  | Resultado |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  |  | Data e hora da última alteração |

### int_referencias_externas

Ponte entre o identificador do sistema de origem e o registro interno (ERP-0315/Odoo external id).

Únicas em conjunto: (sistema_id, entidade, id_externo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `sistema_id` | INTEGER | sim | FK → `int_sistemas.id` · índice |  | Sistema → int_sistemas.id |
| `entidade` | VARCHAR(30) | sim | · índice |  | Entidade. PARCEIRO, PRODUTO, FILIAL, CENTRO_CUSTO... |
| `id_externo` | VARCHAR(80) | sim | · índice |  | Id externo |
| `registro_id` | INTEGER | sim |  |  | Registro |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### int_referencias_meta

Int referencias meta

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `referencia_id` | INTEGER | sim | FK UK → `int_referencias_externas.id` |  | Referência → int_referencias_externas.id |
| `tenant_externo` | VARCHAR(80) | não |  |  | Tenant externo |
| `empresa_origem_id` | INTEGER | não | FK → `coligadas.id` |  | Empresa origem → coligadas.id |
| `estado` | VARCHAR(10) | sim |  | PENDENTE | Situação no fluxo |
| `criterio` | VARCHAR(80) | não |  |  | Criterio. DOCUMENTO / CODIGO_LEGADO / MANUAL / NOME_SIMILAR |
| `confianca` | NUMERIC(5, 4) | não |  |  | Confianca |
| `verificado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Verificado por → usuarios.id |
| `ultimo_hash` | VARCHAR(64) | não |  |  | Último hash |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `atualizado_em` | DATETIME | sim |  |  | Data e hora da última alteração |

### int_sistemas

Aplicação que troca dados com o ERP (ERP-0329:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(30) | sim | UK · índice |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `tipo` | VARCHAR(20) | sim |  | OUTRO | Tipo. ERP / CRM / FISCAL / RH / BANCO / OUTRO |
| `responsavel` | VARCHAR(120) | não |  |  | Responsável |
| `observacao` | TEXT | não |  |  | Observação |
| `segredo_webhook` | VARCHAR(120) | não |  |  | Segredo webhook. HMAC dos webhooks que o sistema nos envia |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### int_spans

Trecho de um trace W3C (traceparent):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `trace_id` | VARCHAR(32) | sim | · índice |  | Trace |
| `span_id` | VARCHAR(16) | sim | · índice |  | Span |
| `parent_span_id` | VARCHAR(16) | não |  |  | Parent span |
| `nome` | VARCHAR(200) | sim |  |  | Nome |
| `tipo` | VARCHAR(14) | sim |  |  | Tipo. HTTP_ENTRADA / OPERACAO / EVENTO / WEBHOOK / HTTP_SAIDA |
| `inicio` | DATETIME | sim | · índice |  | Início |
| `fim` | DATETIME | não |  |  | Fim |
| `duracao_ms` | INTEGER | não |  |  | Duracao ms |
| `status` | VARCHAR(5) | sim |  | OK | Situação. OK / ERRO |
| `atributos` | TEXT | sim |  | {} | Atributos |
| `referencia` | VARCHAR(60) | não | · índice |  | Referência. OPERACAO:12, EVENTO:3... |

### int_versoes_api

Ciclo de vida de uma rota da API pública:

Únicas em conjunto: (metodo, rota)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `metodo` | VARCHAR(7) | sim |  |  | Metodo |
| `rota` | VARCHAR(200) | sim |  |  | Rota |
| `versao` | VARCHAR(10) | sim |  | v1 | Versão |
| `estado` | VARCHAR(12) | sim |  | ATIVA | Situação no fluxo. ATIVA / DEPRECIADA / DESATIVADA |
| `desligar_em` | DATE | não |  |  | Desligar em |
| `substituta` | VARCHAR(200) | não |  |  | Substituta |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### int_webhooks

Assinatura de eventos por um sistema externo, com HMAC e política de retentativa (ERP-0332).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `sistema_id` | INTEGER | sim | FK → `int_sistemas.id` · índice |  | Sistema → int_sistemas.id |
| `url` | VARCHAR(300) | sim |  |  | Url |
| `eventos` | VARCHAR(300) | sim |  |  | Eventos. tipos assinados, separados por vírgula ("*" = todos) |
| `segredo` | VARCHAR(120) | sim |  |  | Segredo. usado no HMAC da entrega |
| `timeout_segundos` | INTEGER | sim |  | 10 | Timeout segundos |
| `max_tentativas` | INTEGER | sim |  | 5 | Max tentativas |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### int_webhooks_recebidos

Evento que chegou de fora (banco/PSP/provedor), com idempotência própria (ERP-0337/0342).

Únicas em conjunto: (sistema_id, evento_externo_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `sistema_id` | INTEGER | sim | FK → `int_sistemas.id` · índice |  | Sistema → int_sistemas.id |
| `evento_externo_id` | VARCHAR(80) | sim | · índice |  | Evento externo |
| `tipo` | VARCHAR(50) | sim |  |  | Tipo |
| `assinatura_valida` | BOOLEAN | sim |  | False | Assinatura valida |
| `payload` | TEXT | sim |  |  | Payload |
| `recebido_em` | DATETIME | sim |  |  | Recebido em |
| `processado_em` | DATETIME | não |  |  | Processado em |
| `estado` | VARCHAR(12) | sim |  | RECEBIDA | Situação no fluxo |
| `efeito` | TEXT | não |  |  | Efeito |
| `valor` | NUMERIC(15, 2) | não |  |  | Valor |
