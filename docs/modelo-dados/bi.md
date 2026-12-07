# BI

15 tabelas, 212 colunas, 33 chaves estrangeiras. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#BI)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`bi_agendamentos`](#bi-agendamentos) | Relatório agendado: gera o arquivo pelo cron, guarda a execução e avisa os destinatários. | 16 |
| [`bi_alerta_notificacoes`](#bi-alerta-notificacoes) | Bi alerta notificacoes | 13 |
| [`bi_alertas`](#bi-alertas) | Alerta gerencial: compara um indicador/métrica com um limite e notifica (com escalonamento). | 18 |
| [`bi_anomalias`](#bi-anomalias) | Bi anomalias | 19 |
| [`bi_auditorias`](#bi-auditorias) | Bi auditorias | 13 |
| [`bi_dashboard_cards`](#bi-dashboard-cards) | Bi dashboard cards | 8 |
| [`bi_dashboards`](#bi-dashboards) | Bi dashboards | 12 |
| [`bi_execucoes`](#bi-execucoes) | Bi execucoes | 17 |
| [`bi_inconsistencias`](#bi-inconsistencias) | Bi inconsistencias | 13 |
| [`bi_indicador_catalogo`](#bi-indicador-catalogo) | Bi indicador catalogo | 11 |
| [`bi_indicadores`](#bi-indicadores) | KPI com fórmula sobre as métricas do catálogo, meta do período e tolerância do desvio. | 15 |
| [`bi_previsao_pontos`](#bi-previsao-pontos) | Bi previsão pontos | 8 |
| [`bi_previsoes`](#bi-previsoes) | Previsão estatística de uma métrica mensal (média móvel, tendência linear ou tendência com sazonalidade). | 18 |
| [`bi_regras_anomalia`](#bi-regras-anomalia) | Bi regras anomalia | 12 |
| [`bi_relatorios`](#bi-relatorios) | Modelo de relatório gerencial: | 19 |

## Diagrama de entidades e relacionamentos

Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário abaixo. Caixas com `externa` são tabelas de outro módulo. Linha `||--o{`: a ligação é obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

![Diagrama ER: BI](diagramas/bi.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    bi_agendamentos {
        int id PK
        int coligada_id FK
        int relatorio_id FK
        int criado_por FK
    }
    bi_alerta_notificacoes {
        int id PK
        int alerta_id FK
        int reconhecido_por FK
    }
    bi_alertas {
        int id PK
        int coligada_id FK
        int escalonar_para_id FK
        int criado_por FK
    }
    bi_anomalias {
        int id PK
        int coligada_id FK
        int regra_id FK
        int filial_id FK
        int revisado_por FK
    }
    bi_auditorias {
        int id PK
        int coligada_id FK
        int executado_por FK
    }
    bi_dashboard_cards {
        int id PK
        int dashboard_id FK
    }
    bi_dashboards {
        int id PK
        int coligada_id FK
        int proprietario_id FK
    }
    bi_execucoes {
        int id PK
        int coligada_id FK
        int agendamento_id FK
        int relatorio_id FK
        int executado_por FK
    }
    bi_inconsistencias {
        int id PK
        int auditoria_id FK
        int tratada_por FK
    }
    bi_indicador_catalogo {
        int id PK
        int indicador_id FK,UK
    }
    bi_indicadores {
        int id PK
        int coligada_id FK
        int responsavel_id FK
    }
    bi_previsao_pontos {
        int id PK
        int previsao_id FK
    }
    bi_previsoes {
        int id PK
        int coligada_id FK
        int criado_por FK
    }
    bi_regras_anomalia {
        int id PK
        int coligada_id FK
        int responsavel_id FK
    }
    bi_relatorios {
        int id PK
        int coligada_id FK
        int proprietario_id FK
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
    coligadas ||--o{ bi_agendamentos : "coligada_id"
    usuarios ||--o{ bi_agendamentos : "criado_por"
    bi_relatorios ||--o{ bi_agendamentos : "relatorio_id"
    bi_alertas ||--o{ bi_alerta_notificacoes : "alerta_id"
    usuarios |o--o{ bi_alerta_notificacoes : "reconhecido_por"
    coligadas ||--o{ bi_alertas : "coligada_id"
    usuarios ||--o{ bi_alertas : "criado_por"
    usuarios |o--o{ bi_alertas : "escalonar_para_id"
    coligadas ||--o{ bi_anomalias : "coligada_id"
    filiais ||--o{ bi_anomalias : "filial_id"
    bi_regras_anomalia ||--o{ bi_anomalias : "regra_id"
    usuarios |o--o{ bi_anomalias : "revisado_por"
    coligadas ||--o{ bi_auditorias : "coligada_id"
    usuarios ||--o{ bi_auditorias : "executado_por"
    bi_dashboards ||--o{ bi_dashboard_cards : "dashboard_id"
    coligadas ||--o{ bi_dashboards : "coligada_id"
    usuarios ||--o{ bi_dashboards : "proprietario_id"
    bi_agendamentos |o--o{ bi_execucoes : "agendamento_id"
    coligadas ||--o{ bi_execucoes : "coligada_id"
    usuarios |o--o{ bi_execucoes : "executado_por"
    bi_relatorios ||--o{ bi_execucoes : "relatorio_id"
    bi_auditorias ||--o{ bi_inconsistencias : "auditoria_id"
    usuarios |o--o{ bi_inconsistencias : "tratada_por"
    bi_indicadores ||--o{ bi_indicador_catalogo : "indicador_id"
    coligadas ||--o{ bi_indicadores : "coligada_id"
    usuarios |o--o{ bi_indicadores : "responsavel_id"
    bi_previsoes ||--o{ bi_previsao_pontos : "previsao_id"
    coligadas ||--o{ bi_previsoes : "coligada_id"
    usuarios ||--o{ bi_previsoes : "criado_por"
    coligadas ||--o{ bi_regras_anomalia : "coligada_id"
    usuarios ||--o{ bi_regras_anomalia : "responsavel_id"
    coligadas ||--o{ bi_relatorios : "coligada_id"
    usuarios ||--o{ bi_relatorios : "proprietario_id"
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `bi_agendamentos` | `coligada_id` | `coligadas` | Empresas e filiais |
| `bi_agendamentos` | `criado_por` | `usuarios` | Empresas e filiais |
| `bi_alerta_notificacoes` | `reconhecido_por` | `usuarios` | Empresas e filiais |
| `bi_alertas` | `coligada_id` | `coligadas` | Empresas e filiais |
| `bi_alertas` | `criado_por` | `usuarios` | Empresas e filiais |
| `bi_alertas` | `escalonar_para_id` | `usuarios` | Empresas e filiais |
| `bi_anomalias` | `coligada_id` | `coligadas` | Empresas e filiais |
| `bi_anomalias` | `filial_id` | `filiais` | Empresas e filiais |
| `bi_anomalias` | `revisado_por` | `usuarios` | Empresas e filiais |
| `bi_auditorias` | `coligada_id` | `coligadas` | Empresas e filiais |
| `bi_auditorias` | `executado_por` | `usuarios` | Empresas e filiais |
| `bi_dashboards` | `coligada_id` | `coligadas` | Empresas e filiais |
| `bi_dashboards` | `proprietario_id` | `usuarios` | Empresas e filiais |
| `bi_execucoes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `bi_execucoes` | `executado_por` | `usuarios` | Empresas e filiais |
| `bi_inconsistencias` | `tratada_por` | `usuarios` | Empresas e filiais |
| `bi_indicadores` | `coligada_id` | `coligadas` | Empresas e filiais |
| `bi_indicadores` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `bi_previsoes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `bi_previsoes` | `criado_por` | `usuarios` | Empresas e filiais |
| `bi_regras_anomalia` | `coligada_id` | `coligadas` | Empresas e filiais |
| `bi_regras_anomalia` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `bi_relatorios` | `coligada_id` | `coligadas` | Empresas e filiais |
| `bi_relatorios` | `proprietario_id` | `usuarios` | Empresas e filiais |

## Dicionário das tabelas

### bi_agendamentos

Relatório agendado: gera o arquivo pelo cron, guarda a execução e avisa os destinatários.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `relatorio_id` | INTEGER | sim | FK → `bi_relatorios.id` · índice |  | Relatório → bi_relatorios.id |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `destinatarios` | VARCHAR(500) | sim |  |  | Destinatarios. ids de usuários, JSON |
| `formato` | VARCHAR(4) | sim |  | xlsx | Formato. xlsx / pdf / csv |
| `periodicidade` | VARCHAR(8) | sim |  | DIARIA | Periodicidade. DIARIA/SEMANAL/MENSAL/CRON |
| `cron` | VARCHAR(80) | sim |  |  | Cron |
| `fuso` | VARCHAR(40) | sim |  | America/Sao_Paulo | Fuso |
| `validade_link_dias` | INTEGER | sim |  | 7 | Validade link dias |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `proxima_execucao` | DATETIME | não | · índice |  | Proxima execucao |
| `ultima_execucao` | DATETIME | não |  |  | Última execucao |
| `criado_por` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### bi_alerta_notificacoes

Bi alerta notificacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `alerta_id` | INTEGER | sim | FK → `bi_alertas.id` (ao excluir: CASCADE) · índice |  | Alerta → bi_alertas.id |
| `data` | DATETIME | sim |  |  | Data |
| `indicador` | VARCHAR(40) | sim |  |  | Indicador |
| `valor_observado` | NUMERIC(15, 2) | sim |  |  | Valor observado |
| `valor_limite` | NUMERIC(15, 2) | sim |  |  | Valor limite |
| `status` | VARCHAR(11) | sim |  | DISPARADO | Situação. DISPARADO / RECONHECIDO / RESOLVIDO |
| `escalonado` | BOOLEAN | sim |  | False | Escalonado |
| `destinatarios` | INTEGER | sim |  | 0 | Destinatarios |
| `reconhecido_por` | INTEGER | não | FK → `usuarios.id` |  | Reconhecido por → usuarios.id |
| `reconhecido_em` | DATETIME | não |  |  | Reconhecido em |
| `falso_positivo` | BOOLEAN | sim |  | False | Falso positivo |
| `motivo_falso_positivo` | VARCHAR(255) | não |  |  | Motivo falso positivo |

### bi_alertas

Alerta gerencial: compara um indicador/métrica com um limite e notifica (com escalonamento).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `evento` | VARCHAR(120) | sim |  |  | Evento |
| `indicador` | VARCHAR(40) | sim |  |  | Indicador. código da métrica ou "KPI:<código>" |
| `operador` | VARCHAR(2) | sim |  |  | Operador. > >= < <= = != |
| `valor_limite` | NUMERIC(15, 2) | sim |  |  | Valor limite |
| `janela_avaliacao` | VARCHAR(14) | sim |  | MES_ATUAL | Janela avaliacao |
| `destinatarios` | VARCHAR(500) | sim |  |  | Destinatarios. ids de usuários, JSON |
| `canal` | VARCHAR(7) | sim |  | SISTEMA | Canal. SISTEMA / EMAIL (e-mail com SMTP) |
| `escalonar_para_id` | INTEGER | não | FK → `usuarios.id` |  | Escalonar para → usuarios.id |
| `escalonar_apos_horas` | INTEGER | sim |  | 0 | Escalonar apos horas. aviso sem reconhecimento; 0 = não escalona |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `disparos` | INTEGER | sim |  | 0 | Disparos |
| `ultimo_valor` | NUMERIC(15, 2) | não |  |  | Último valor |
| `ultima_avaliacao` | DATETIME | não |  |  | Última avaliacao |
| `criado_por` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### bi_anomalias

Bi anomalias

Únicas em conjunto: (regra_id, documento_tipo, documento_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `regra_id` | INTEGER | sim | FK → `bi_regras_anomalia.id` (ao excluir: CASCADE) · índice |  | Regra → bi_regras_anomalia.id |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `documento_tipo` | VARCHAR(10) | sim |  |  | Documento tipo. TITULO / MOVIMENTO |
| `documento_id` | INTEGER | sim |  |  | Documento |
| `documento` | VARCHAR(120) | sim |  |  | Documento |
| `parceiro` | VARCHAR(150) | não |  |  | Parceiro |
| `data_documento` | DATE | sim |  |  | Data documento |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `score` | NUMERIC(9, 2) | sim |  |  | Score |
| `motivo` | VARCHAR(14) | sim |  |  | Motivo. VALOR_ATIPICO / DUPLICIDADE |
| `explicacao` | VARCHAR(300) | sim |  |  | Explicacao |
| `estado` | VARCHAR(10) | sim | · índice | ABERTO | Situação no fluxo. ABERTO/EM_REVISAO/ENCERRADO |
| `decisao` | VARCHAR(12) | não |  |  | Decisao. PROCEDENTE / IMPROCEDENTE |
| `justificativa` | VARCHAR(500) | não |  |  | Justificativa |
| `detectado_em` | DATETIME | sim |  |  | Detectado em |
| `revisado_por` | INTEGER | não | FK → `usuarios.id` |  | Revisado por → usuarios.id |
| `revisado_em` | DATETIME | não |  |  | Revisado em |

### bi_auditorias

Bi auditorias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `entidade` | VARCHAR(12) | sim |  |  | Entidade |
| `regra` | VARCHAR(30) | sim |  |  | Regra |
| `data_de` | DATE | não |  |  | Data de |
| `data_ate` | DATE | não |  |  | Data ate |
| `severidade` | VARCHAR(8) | sim |  | MEDIA | Severidade. BAIXA / MEDIA / ALTA / CRITICA |
| `origem_dataset` | DATETIME | sim |  |  | Origem dataset. momento da leitura dos dados |
| `registros_analisados` | INTEGER | sim |  | 0 | Registros analisados |
| `registros_invalidos` | INTEGER | sim |  | 0 | Registros invalidos |
| `divergencia_monetaria` | NUMERIC(15, 2) | sim |  | 0 | Divergencia monetaria |
| `estado` | VARCHAR(12) | sim |  | ABERTA | Situação no fluxo. ABERTA / TRATADA / SEM_ACHADO |
| `executado_por` | INTEGER | sim | FK → `usuarios.id` |  | Executado por → usuarios.id |

### bi_dashboard_cards

Bi dashboard cards

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `dashboard_id` | INTEGER | sim | FK → `bi_dashboards.id` (ao excluir: CASCADE) · índice |  | Dashboard → bi_dashboards.id |
| `titulo` | VARCHAR(80) | sim |  |  | Título |
| `tipo_grafico` | VARCHAR(8) | sim |  |  | Tipo grafico. NUMERO / BARRAS / LINHA / MEDIDOR / TABELA |
| `metrica` | VARCHAR(40) | sim |  |  | Metrica. código da métrica, "KPI:<código>" ou "REL:<id>" |
| `filtros` | TEXT | sim |  | {} | Filtros. {"periodo": ..., "meses": ...} |
| `posicao` | INTEGER | sim |  | 1 | Posicao |
| `largura` | INTEGER | sim |  | 1 | Largura |

### bi_dashboards

Bi dashboards

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `proprietario_id` | INTEGER | sim | FK → `usuarios.id` |  | Proprietario → usuarios.id |
| `fonte_dados` | VARCHAR(12) | sim |  | METRICAS | Fonte dados. METRICAS / INDICADORES / MISTA |
| `layout` | INTEGER | sim |  | 3 | Layout. colunas da grade |
| `periodicidade_atualizacao` | VARCHAR(8) | sim |  | MANUAL | Periodicidade atualizacao. MANUAL/5MIN/15MIN/HORA |
| `periodo` | VARCHAR(14) | sim |  | MES_ATUAL | Período |
| `compartilhamento` | VARCHAR(8) | sim |  | PRIVADO | Compartilhamento. PRIVADO / COLIGADA / PERFIS |
| `perfis` | VARCHAR(300) | não |  |  | Perfis. ids, quando PERFIS |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### bi_execucoes

Bi execucoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `agendamento_id` | INTEGER | não | FK → `bi_agendamentos.id` · índice |  | Agendamento → bi_agendamentos.id |
| `relatorio_id` | INTEGER | sim | FK → `bi_relatorios.id` · índice |  | Relatório → bi_relatorios.id |
| `data` | DATETIME | sim |  |  | Data |
| `origem` | VARCHAR(6) | sim |  | AGENDA | Origem. AGENDA / MANUAL |
| `status` | VARCHAR(7) | sim |  |  | Situação. SUCESSO / ERRO |
| `linhas` | INTEGER | sim |  | 0 | Linhas |
| `formato` | VARCHAR(4) | sim |  |  | Formato |
| `nome_arquivo` | VARCHAR(120) | não |  |  | Nome arquivo |
| `conteudo` | BLOB | não |  |  | Conteudo |
| `tipo_conteudo` | VARCHAR(100) | não |  |  | Tipo conteudo |
| `token` | VARCHAR(64) | não | · índice |  | Token |
| `expira_em` | DATETIME | não |  |  | Expira em |
| `mensagem` | VARCHAR(500) | não |  |  | Mensagem |
| `notificados` | INTEGER | sim |  | 0 | Notificados |
| `executado_por` | INTEGER | não | FK → `usuarios.id` |  | Executado por → usuarios.id |

### bi_inconsistencias

Bi inconsistencias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `auditoria_id` | INTEGER | sim | FK → `bi_auditorias.id` (ao excluir: CASCADE) · índice |  | Auditoria → bi_auditorias.id |
| `documento_tipo` | VARCHAR(12) | sim |  |  | Documento tipo |
| `documento_id` | INTEGER | não |  |  | Documento |
| `documento` | VARCHAR(150) | sim |  |  | Documento |
| `campo` | VARCHAR(60) | sim |  |  | Campo |
| `encontrado` | VARCHAR(150) | sim |  |  | Encontrado |
| `esperado` | VARCHAR(150) | sim |  |  | Esperado |
| `diferenca` | NUMERIC(15, 2) | sim |  | 0 | Diferenca |
| `link` | VARCHAR(120) | não |  |  | Link |
| `tratada` | BOOLEAN | sim |  | False | Tratada |
| `observacao` | VARCHAR(300) | não |  |  | Observação |
| `tratada_por` | INTEGER | não | FK → `usuarios.id` |  | Tratada por → usuarios.id |

### bi_indicador_catalogo

Bi indicador catalogo

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `indicador_id` | INTEGER | sim | FK UK → `bi_indicadores.id` |  | Indicador → bi_indicadores.id |
| `pergunta` | TEXT | sim |  |  | Pergunta |
| `grao` | VARCHAR(10) | sim |  |  | Grao |
| `dimensoes_autorizadas` | JSON | sim |  | list | Dimensoes autorizadas |
| `origem` | VARCHAR(200) | sim |  |  | Origem |
| `frescor_horas` | INTEGER | sim |  | 24 | Frescor horas |
| `perfis_permitidos` | JSON | sim |  | list | Perfis permitidos. vazio = quem tem BI_INDICADORES |
| `versao_formula` | INTEGER | sim |  | 1 | Versão formula |
| `historico_formulas` | JSON | sim |  | list | Histórico formulas |
| `atualizado_em` | DATETIME | sim |  |  | Data e hora da última alteração |

### bi_indicadores

KPI com fórmula sobre as métricas do catálogo, meta do período e tolerância do desvio.

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(30) | sim |  |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `modulo` | VARCHAR(20) | sim |  | GERAL | Modulo |
| `formula` | VARCHAR(500) | sim |  |  | Formula |
| `unidade` | VARCHAR(10) | sim |  | MOEDA | Unidade. MOEDA / PERCENTUAL / NUMERO / DIAS |
| `meta` | NUMERIC(15, 2) | não |  |  | Meta |
| `sentido` | VARCHAR(5) | sim |  | MAIOR | Sentido. MAIOR é melhor / MENOR é melhor |
| `tolerancia_percentual` | NUMERIC(7, 2) | sim |  | 10 | Tolerancia percentual |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `exibir_painel` | BOOLEAN | sim |  | True | Exibir painel |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### bi_previsao_pontos

Bi previsão pontos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `previsao_id` | INTEGER | sim | FK → `bi_previsoes.id` (ao excluir: CASCADE) · índice |  | Previsão → bi_previsoes.id |
| `competencia` | VARCHAR(7) | sim |  |  | Competencia |
| `tipo` | VARCHAR(9) | sim |  |  | Tipo. HISTORICO / PREVISTO |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `ajustado` | NUMERIC(15, 2) | não |  |  | Ajustado. valor do modelo no histórico |
| `inferior` | NUMERIC(15, 2) | não |  |  | Inferior |
| `superior` | NUMERIC(15, 2) | não |  |  | Superior |

### bi_previsoes

Previsão estatística de uma métrica mensal (média móvel, tendência linear ou tendência com sazonalidade).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `variavel_alvo` | VARCHAR(40) | sim |  |  | Variavel alvo |
| `metodo` | VARCHAR(17) | sim |  |  | Metodo. MEDIA_MOVEL / TENDENCIA_LINEAR / SAZONAL |
| `janela_treinamento` | INTEGER | sim |  | 12 | Janela treinamento. meses de histórico |
| `horizonte` | INTEGER | sim |  | 3 | Horizonte. meses previstos |
| `confianca` | INTEGER | sim |  | 95 | Confianca. 80 / 90 / 95 |
| `premissas` | TEXT | não |  |  | Premissas |
| `filiais` | VARCHAR(300) | sim |  |  | Filiais. escopo usado no cálculo, JSON |
| `dataset_versao` | DATETIME | não |  |  | Dataset versão |
| `periodos_usados` | INTEGER | sim |  | 0 | Periodos usados |
| `mape` | NUMERIC(9, 2) | não |  |  | Mape. erro percentual absoluto médio (validação) |
| `validacao` | VARCHAR(200) | não |  |  | Validacao |
| `parametros_modelo` | TEXT | sim |  | {} | Parâmetros modelo |
| `criado_por` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### bi_regras_anomalia

Bi regras anomalia

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `processo` | VARCHAR(12) | sim |  |  | Processo. PAGAMENTOS / RECEBIMENTOS / VENDAS / COMPRAS |
| `metodo` | VARCHAR(11) | sim |  |  | Metodo. ZSCORE / DUPLICIDADE |
| `limite_sensibilidade` | NUMERIC(7, 2) | sim |  | 3 | Limite sensibilidade |
| `janela_dias` | INTEGER | sim |  | 90 | Janela dias |
| `responsavel_id` | INTEGER | sim | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |
| `ultima_execucao` | DATETIME | não |  |  | Última execucao |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### bi_relatorios

Modelo de relatório gerencial:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `tipo` | VARCHAR(12) | sim |  | CONSULTA | Tipo. CONSULTA/AGING/MARGEM/FLUXO/INDICADORES/EXECUTIVO |
| `dataset` | VARCHAR(40) | não |  |  | Dataset. chave do cubo (CONSULTA) |
| `campos` | TEXT | sim |  | [] | Campos. dimensões (agrupamentos), JSON |
| `metricas` | TEXT | sim |  | [] | Metricas. medidas, JSON |
| `filtros` | TEXT | sim |  | [] | Filtros. [{campo, operador, valor, tipo}] |
| `ordenacao` | VARCHAR(60) | não |  |  | Ordenacao. "campo" ou "-campo" |
| `limite_linhas` | INTEGER | sim |  | 1000 | Limite linhas |
| `periodo` | VARCHAR(14) | sim |  | MES_ATUAL | Período |
| `data_de` | DATE | não |  |  | Data de |
| `data_ate` | DATE | não |  |  | Data ate |
| `parametros` | TEXT | sim |  | {} | Parâmetros. relatórios prontos |
| `exportacao_autorizada` | BOOLEAN | sim |  | True | Exportacao autorizada |
| `compartilhado` | BOOLEAN | sim |  | False | Compartilhado |
| `proprietario_id` | INTEGER | sim | FK → `usuarios.id` |  | Proprietario → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
