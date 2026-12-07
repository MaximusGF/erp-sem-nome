# Contratos e jurídico

27 tabelas, 355 colunas, 64 chaves estrangeiras, em 8 diagramas. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#JURIDICO)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`ctr_aditivos`](#ctr-aditivos) | Ctr aditivos | 17 |
| [`ctr_alertas`](#ctr-alertas) | Ctr alertas | 10 |
| [`ctr_aprovacoes`](#ctr-aprovacoes) | Ctr aprovacoes | 8 |
| [`ctr_clausulas`](#ctr-clausulas) | Ctr clausulas | 6 |
| [`ctr_clausulas_modelo`](#ctr-clausulas-modelo) | Ctr clausulas modelo | 15 |
| [`ctr_contratos`](#ctr-contratos) | Contratos (minuta, aprovação, assinatura, vigência e faturamento recorrente). | 48 |
| [`ctr_eventos`](#ctr-eventos) | Ctr eventos | 8 |
| [`ctr_garantia_coberturas`](#ctr-garantia-coberturas) | Ctr garantia coberturas | 5 |
| [`ctr_garantias`](#ctr-garantias) | Ctr garantias | 15 |
| [`ctr_medicao_itens`](#ctr-medicao-itens) | Ctr medicao itens | 6 |
| [`ctr_medicoes`](#ctr-medicoes) | Ctr medicoes | 17 |
| [`ctr_obrigacao_entregas`](#ctr-obrigacao-entregas) | Ctr obrigação entregas | 7 |
| [`ctr_obrigacoes`](#ctr-obrigacoes) | Ctr obrigações | 18 |
| [`ctr_parcelas`](#ctr-parcelas) | Ctr parcelas | 8 |
| [`ctr_partes`](#ctr-partes) | Ctr partes | 6 |
| [`ctr_reajustes`](#ctr-reajustes) | Ctr reajustes | 17 |
| [`ctr_renovacoes`](#ctr-renovacoes) | Ctr renovacoes | 13 |
| [`ctr_rescisoes`](#ctr-rescisoes) | Ctr rescisoes | 21 |
| [`ctr_signatarios`](#ctr-signatarios) | Ctr signatarios | 10 |
| [`ctr_versoes`](#ctr-versoes) | Snapshot imutável do contrato (cabeçalho, partes, cláusulas) com hash SHA-256. | 8 |
| [`jur_andamentos`](#jur-andamentos) | Jur andamentos | 7 |
| [`jur_audiencias`](#jur-audiencias) | Jur audiencias | 9 |
| [`jur_partes`](#jur-partes) | Jur partes | 7 |
| [`jur_prazos`](#jur-prazos) | Jur prazos | 13 |
| [`jur_processos`](#jur-processos) | Jur processos | 27 |
| [`jur_procuracoes`](#jur-procuracoes) | Jur procuracoes | 19 |
| [`jur_provisoes`](#jur-provisoes) | Histórico da provisão (CPC 25 / NBC TG 25): | 10 |

## Diagramas de entidades e relacionamentos

O módulo está dividido em grupos: uma tabela central e as que dependem dela. Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário. As ligações com tabelas de fora do grupo vêm listadas abaixo de cada diagrama. Linha `||--o{`: ligação obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

As ligações com `usuarios` (quem criou, aprovou ou é responsável), `coligadas` (empresa) e `filiais` ficam fora dos desenhos, porque quase toda tabela tem; elas aparecem como FK na caixa e no dicionário.

### 1. ctr_contratos e as tabelas que dependem dela

![ctr_contratos e as tabelas que dependem dela](diagramas/juridico-1.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ctr_contratos {
        int id PK
        int coligada_id FK
        int filial_id FK
        int contraparte_id FK
        int gestor_id FK
        int responsavel_juridico_id FK
        int natureza_financeira_id FK
        int centro_custo_id FK
        int envelope_id FK
        int formalizacao_id FK
    }
    jur_processos {
        int id PK
        int coligada_id FK
        int filial_id FK
        int conta_despesa_id FK
        int conta_provisao_id FK
        int contrato_id FK
        int responsavel_id FK
    }
    ctr_garantias {
        int id PK
        int contrato_id FK
        int titulo_id FK
    }
    ctr_medicoes {
        int id PK
        int contrato_id FK
        int aceite_gestor_id FK
        int titulo_id FK
    }
    ctr_obrigacoes {
        int id PK
        int contrato_id FK
        int responsavel_id FK
    }
    ctr_aditivos {
        int id PK
        int contrato_id FK
        int aprovado_por FK
    }
    ctr_alertas {
        int id PK
        int coligada_id FK
        int contrato_id FK
        int destinatario_id FK
    }
    ctr_aprovacoes {
        int id PK
        int contrato_id FK
        int usuario_id FK
    }
    ctr_contratos |o--o{ jur_processos : "contrato_id"
    ctr_contratos ||--o{ ctr_garantias : "contrato_id"
    ctr_contratos ||--o{ ctr_medicoes : "contrato_id"
    ctr_contratos ||--o{ ctr_obrigacoes : "contrato_id"
    ctr_contratos ||--o{ ctr_aditivos : "contrato_id"
    ctr_contratos |o--o{ ctr_alertas : "contrato_id"
    ctr_contratos ||--o{ ctr_aprovacoes : "contrato_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ctr_contratos.centro_custo_id` → `centros_custo` (Contábil e controladoria); `ctr_contratos.contraparte_id` → `parceiros` (Cadastros); `ctr_contratos.envelope_id` → `doc_envelopes` (Documentos); `ctr_contratos.formalizacao_id` → `cml_formalizacoes` (Comercial, CRM e serviços); `ctr_contratos.natureza_financeira_id` → `naturezas_financeiras` (Cadastros); `ctr_garantias.titulo_id` → `titulos` (Financeiro, tesouraria e cobrança); `ctr_medicoes.titulo_id` → `titulos` (Financeiro, tesouraria e cobrança); `jur_processos.conta_despesa_id` → `plano_contas` (Contábil e controladoria); `jur_processos.conta_provisao_id` → `plano_contas` (Contábil e controladoria).

### 2. ctr_contratos e as tabelas que dependem dela

![ctr_contratos e as tabelas que dependem dela](diagramas/juridico-2.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ctr_contratos {
        int id PK
        int coligada_id FK
        int filial_id FK
        int contraparte_id FK
        int gestor_id FK
        int responsavel_juridico_id FK
        int natureza_financeira_id FK
        int centro_custo_id FK
        int envelope_id FK
        int formalizacao_id FK
    }
    ctr_clausulas {
        int id PK
        int contrato_id FK
        int modelo_id FK
    }
    ctr_eventos {
        int id PK
        int contrato_id FK
        int usuario_id FK
    }
    ctr_parcelas {
        int id PK
        int contrato_id FK
        int titulo_id FK
    }
    ctr_partes {
        int id PK
        int contrato_id FK
        int parceiro_id FK
    }
    ctr_reajustes {
        int id PK
        int contrato_id FK
        int autorizado_por FK
    }
    ctr_renovacoes {
        int id PK
        int contrato_id FK
        int decidido_por FK
    }
    ctr_rescisoes {
        int id PK
        int contrato_id FK
        int aprovado_por FK
        int titulo_id FK
    }
    ctr_contratos ||--o{ ctr_clausulas : "contrato_id"
    ctr_contratos ||--o{ ctr_eventos : "contrato_id"
    ctr_contratos ||--o{ ctr_parcelas : "contrato_id"
    ctr_contratos ||--o{ ctr_partes : "contrato_id"
    ctr_contratos ||--o{ ctr_reajustes : "contrato_id"
    ctr_contratos ||--o{ ctr_renovacoes : "contrato_id"
    ctr_contratos ||--o{ ctr_rescisoes : "contrato_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ctr_clausulas.modelo_id` → `ctr_clausulas_modelo` (Contratos e jurídico); `ctr_contratos.centro_custo_id` → `centros_custo` (Contábil e controladoria); `ctr_contratos.contraparte_id` → `parceiros` (Cadastros); `ctr_contratos.envelope_id` → `doc_envelopes` (Documentos); `ctr_contratos.formalizacao_id` → `cml_formalizacoes` (Comercial, CRM e serviços); `ctr_contratos.natureza_financeira_id` → `naturezas_financeiras` (Cadastros); `ctr_parcelas.titulo_id` → `titulos` (Financeiro, tesouraria e cobrança); `ctr_partes.parceiro_id` → `parceiros` (Cadastros); `ctr_rescisoes.titulo_id` → `titulos` (Financeiro, tesouraria e cobrança).

### 3. ctr_contratos e as tabelas que dependem dela

![ctr_contratos e as tabelas que dependem dela](diagramas/juridico-3.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ctr_contratos {
        int id PK
        int coligada_id FK
        int filial_id FK
        int contraparte_id FK
        int gestor_id FK
        int responsavel_juridico_id FK
        int natureza_financeira_id FK
        int centro_custo_id FK
        int envelope_id FK
        int formalizacao_id FK
    }
    ctr_signatarios {
        int id PK
        int contrato_id FK
    }
    ctr_versoes {
        int id PK
        int contrato_id FK
        int usuario_id FK
    }
    jur_procuracoes {
        int id PK
        int coligada_id FK
        int processo_id FK
        int contrato_id FK
    }
    ctr_contratos ||--o{ ctr_signatarios : "contrato_id"
    ctr_contratos ||--o{ ctr_versoes : "contrato_id"
    ctr_contratos |o--o{ jur_procuracoes : "contrato_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ctr_contratos.centro_custo_id` → `centros_custo` (Contábil e controladoria); `ctr_contratos.contraparte_id` → `parceiros` (Cadastros); `ctr_contratos.envelope_id` → `doc_envelopes` (Documentos); `ctr_contratos.formalizacao_id` → `cml_formalizacoes` (Comercial, CRM e serviços); `ctr_contratos.natureza_financeira_id` → `naturezas_financeiras` (Cadastros); `jur_procuracoes.processo_id` → `jur_processos` (Contratos e jurídico).

### 4. jur_processos e as tabelas que dependem dela

![jur_processos e as tabelas que dependem dela](diagramas/juridico-4.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    jur_processos {
        int id PK
        int coligada_id FK
        int filial_id FK
        int conta_despesa_id FK
        int conta_provisao_id FK
        int contrato_id FK
        int responsavel_id FK
    }
    jur_andamentos {
        int id PK
        int processo_id FK
        int usuario_id FK
    }
    jur_audiencias {
        int id PK
        int processo_id FK
    }
    jur_partes {
        int id PK
        int processo_id FK
        int parceiro_id FK
    }
    jur_prazos {
        int id PK
        int processo_id FK
        int responsavel_id FK
    }
    jur_provisoes {
        int id PK
        int processo_id FK
        int lancamento_id FK
        int usuario_id FK
    }
    jur_processos ||--o{ jur_andamentos : "processo_id"
    jur_processos ||--o{ jur_audiencias : "processo_id"
    jur_processos ||--o{ jur_partes : "processo_id"
    jur_processos ||--o{ jur_prazos : "processo_id"
    jur_processos ||--o{ jur_provisoes : "processo_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `jur_partes.parceiro_id` → `parceiros` (Cadastros); `jur_processos.conta_despesa_id` → `plano_contas` (Contábil e controladoria); `jur_processos.conta_provisao_id` → `plano_contas` (Contábil e controladoria); `jur_processos.contrato_id` → `ctr_contratos` (Contratos e jurídico); `jur_provisoes.lancamento_id` → `lancamentos_contabeis` (Contábil e controladoria).

### 5. ctr_garantias e as tabelas que dependem dela

![ctr_garantias e as tabelas que dependem dela](diagramas/juridico-5.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ctr_garantias {
        int id PK
        int contrato_id FK
        int titulo_id FK
    }
    ctr_garantia_coberturas {
        int id PK
        int garantia_id FK
    }
    ctr_garantias ||--o{ ctr_garantia_coberturas : "garantia_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ctr_garantias.contrato_id` → `ctr_contratos` (Contratos e jurídico); `ctr_garantias.titulo_id` → `titulos` (Financeiro, tesouraria e cobrança).

### 6. ctr_medicoes e as tabelas que dependem dela

![ctr_medicoes e as tabelas que dependem dela](diagramas/juridico-6.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ctr_medicoes {
        int id PK
        int contrato_id FK
        int aceite_gestor_id FK
        int titulo_id FK
    }
    ctr_medicao_itens {
        int id PK
        int medicao_id FK
    }
    ctr_medicoes ||--o{ ctr_medicao_itens : "medicao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ctr_medicoes.contrato_id` → `ctr_contratos` (Contratos e jurídico); `ctr_medicoes.titulo_id` → `titulos` (Financeiro, tesouraria e cobrança).

### 7. ctr_obrigacoes e as tabelas que dependem dela

![ctr_obrigacoes e as tabelas que dependem dela](diagramas/juridico-7.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ctr_obrigacoes {
        int id PK
        int contrato_id FK
        int responsavel_id FK
    }
    ctr_obrigacao_entregas {
        int id PK
        int obrigacao_id FK
    }
    ctr_obrigacoes ||--o{ ctr_obrigacao_entregas : "obrigacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ctr_obrigacoes.contrato_id` → `ctr_contratos` (Contratos e jurídico).

### 8. Tabelas sem ligação direta entre si: ctr_clausulas_modelo

![Tabelas sem ligação direta entre si: ctr_clausulas_modelo](diagramas/juridico-8.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ctr_clausulas_modelo {
        int id PK
        int coligada_id FK
    }
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `ctr_contratos` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `ctr_contratos` | `contraparte_id` | `parceiros` | Cadastros |
| `ctr_contratos` | `envelope_id` | `doc_envelopes` | Documentos |
| `ctr_contratos` | `formalizacao_id` | `cml_formalizacoes` | Comercial, CRM e serviços |
| `ctr_contratos` | `natureza_financeira_id` | `naturezas_financeiras` | Cadastros |
| `ctr_garantias` | `titulo_id` | `titulos` | Financeiro, tesouraria e cobrança |
| `ctr_medicoes` | `titulo_id` | `titulos` | Financeiro, tesouraria e cobrança |
| `ctr_parcelas` | `titulo_id` | `titulos` | Financeiro, tesouraria e cobrança |
| `ctr_partes` | `parceiro_id` | `parceiros` | Cadastros |
| `ctr_rescisoes` | `titulo_id` | `titulos` | Financeiro, tesouraria e cobrança |
| `jur_partes` | `parceiro_id` | `parceiros` | Cadastros |
| `jur_processos` | `conta_despesa_id` | `plano_contas` | Contábil e controladoria |
| `jur_processos` | `conta_provisao_id` | `plano_contas` | Contábil e controladoria |
| `jur_provisoes` | `lancamento_id` | `lancamentos_contabeis` | Contábil e controladoria |
| `prj_projeto_contratos` | `contrato_id` | `ctr_contratos` | Projetos e obras (entra) |

## Dicionário das tabelas

### ctr_aditivos

Ctr aditivos

Únicas em conjunto: (contrato_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `ctr_contratos.id` · índice |  | Contrato → ctr_contratos.id |
| `numero` | INTEGER | sim |  |  | Número |
| `tipo_aditivo` | VARCHAR(10) | sim |  |  | Tipo aditivo. PRAZO / VALOR / ESCOPO / CLAUSULA / MISTO |
| `novo_prazo` | DATE | não |  |  | Novo prazo |
| `novo_valor` | NUMERIC(15, 2) | não |  |  | Novo valor |
| `alteracao_clausula` | TEXT | não |  |  | Alteracao clausula |
| `justificativa` | TEXT | sim |  |  | Justificativa |
| `autorizacao_excepcional` | BOOLEAN | sim |  | False | Autorizacao excepcional. acima do limite de 25% |
| `estado` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação no fluxo. RASCUNHO/APROVADO/CANCELADO |
| `aprovacao` | VARCHAR(255) | não |  |  | Aprovação. parecer de quem aprovou |
| `aprovado_por` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `versao_resultante` | INTEGER | não |  |  | Versão resultante |
| `alteracoes` | TEXT | sim |  | [] | Alteracoes. [{campo, anterior, novo, data_vigencia}] |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctr_alertas

Ctr alertas

Únicas em conjunto: (tipo, referencia, prazo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `contrato_id` | INTEGER | não | FK → `ctr_contratos.id` · índice |  | Contrato → ctr_contratos.id |
| `tipo` | VARCHAR(14) | sim |  |  | Tipo. VENCIMENTO/AVISO/OBRIGACAO/GARANTIA/PROCURACAO/PRAZO_PROCESSUAL |
| `referencia` | VARCHAR(40) | sim |  |  | Referência. chave do objeto de origem (ex.: OBR:12) |
| `prazo` | DATE | sim |  |  | Prazo |
| `destinatario_id` | INTEGER | não | FK → `usuarios.id` |  | Destinatario → usuarios.id |
| `descricao` | VARCHAR(300) | sim |  |  | Descrição |
| `estado` | VARCHAR(10) | sim | · índice | ABERTO | Situação no fluxo. ABERTO/CIENTE/RESOLVIDO |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### ctr_aprovacoes

Ctr aprovacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `ctr_contratos.id` (ao excluir: CASCADE) · índice |  | Contrato → ctr_contratos.id |
| `versao` | INTEGER | sim |  |  | Versão |
| `area` | VARCHAR(12) | sim |  |  | Area. JURIDICO / FINANCEIRO / COMERCIAL / DIRETORIA / COMPLIANCE |
| `decisao` | VARCHAR(10) | sim |  | PENDENTE | Decisao. PENDENTE / APROVADO / REPROVADO |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `data` | DATETIME | não |  |  | Data |
| `parecer` | VARCHAR(500) | não |  |  | Parecer |

### ctr_clausulas

Ctr clausulas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `ctr_contratos.id` (ao excluir: CASCADE) · índice |  | Contrato → ctr_contratos.id |
| `ordem` | INTEGER | sim |  |  | Ordem |
| `modelo_id` | INTEGER | não | FK → `ctr_clausulas_modelo.id` |  | Modelo → ctr_clausulas_modelo.id |
| `titulo` | VARCHAR(120) | sim |  |  | Título |
| `texto` | TEXT | sim |  |  | Texto |

### ctr_clausulas_modelo

Ctr clausulas modelo

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `titulo` | VARCHAR(120) | sim |  |  | Título |
| `categoria` | VARCHAR(20) | sim |  | GERAL | Categoria. GERAL/PAGAMENTO/RESCISAO/LGPD/FORO/... |
| `texto` | TEXT | sim |  |  | Texto |
| `tipos_contrato` | VARCHAR(200) | não |  |  | Tipos contrato. vazio = todos; CSV dos tipos |
| `obrigatoria` | BOOLEAN | sim |  | False | Obrigatoria. entra obrigatoriamente nos tipos indicados |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `gera_obrigacao` | BOOLEAN | sim |  | False | Gera obrigação |
| `obrigacao_prazo_dias` | INTEGER | não |  |  | Obrigação prazo dias. prazo = início da vigência + N dias |
| `obrigacao_recorrencia` | VARCHAR(10) | sim |  | UNICA | Obrigação recorrencia |
| `obrigacao_texto` | VARCHAR(500) | não |  |  | Obrigação texto |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctr_contratos

Contratos (minuta, aprovação, assinatura, vigência e faturamento recorrente).

Únicas em conjunto: (coligada_id, numero_interno)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `numero_interno` | VARCHAR(40) | sim |  |  | Número interno do contrato |
| `tipo_contrato` | VARCHAR(24) | sim |  |  | Tipo contrato |
| `natureza` | VARCHAR(8) | sim |  | RECEITA | RECEITA, DESPESA ou SEM_VALOR |
| `objeto` | TEXT | sim |  |  | Objeto do contrato |
| `contraparte_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Contraparte (parceiros.id) |
| `contratante` | VARCHAR(150) | sim |  |  | Contratante |
| `contratado` | VARCHAR(150) | sim |  |  | Contratado |
| `gestor_id` | INTEGER | sim | FK → `usuarios.id` |  | Gestor → usuarios.id |
| `responsavel_juridico_id` | INTEGER | sim | FK → `usuarios.id` |  | Responsável juridico → usuarios.id |
| `vigencia_inicio` | DATE | sim |  |  | Início da vigência |
| `vigencia_fim` | DATE | não |  |  | Fim da vigência |
| `prazo_indeterminado` | BOOLEAN | sim |  | False | Prazo indeterminado |
| `valor_contrato` | NUMERIC(15, 2) | sim |  | 0 | Valor contrato. valor original |
| `valor_atual` | NUMERIC(15, 2) | sim |  | 0 | Valor atual (após aditivos e reajustes) |
| `moeda` | VARCHAR(3) | sim |  | BRL | Moeda |
| `lei_aplicavel` | VARCHAR(120) | não |  |  | Lei aplicavel |
| `foro` | VARCHAR(120) | não |  |  | Foro |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `versao_minuta` | VARCHAR(20) | sim |  | 1 | Versão minuta |
| `anexo_minuta` | VARCHAR(500) | não |  |  | Anexo minuta |
| `estado` | VARCHAR(16) | sim | · índice | MINUTA | Situação do contrato |
| `periodicidade_faturamento` | VARCHAR(10) | sim |  | MENSAL | Periodicidade faturamento. MENSAL/TRIMESTRAL/.../UNICA/MEDICAO |
| `dia_vencimento` | INTEGER | sim |  | 10 | Dia vencimento |
| `natureza_financeira_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira → naturezas_financeiras.id |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `indice_reajuste` | VARCHAR(10) | não |  |  | Índice reajuste. IPCA / IGPM / INPC / FIXO |
| `percentual_fixo_reajuste` | NUMERIC(7, 4) | não |  |  | Percentual fixo reajuste |
| `periodicidade_reajuste_meses` | INTEGER | sim |  | 12 | Periodicidade reajuste meses |
| `data_base_reajuste` | DATE | não |  |  | Data base reajuste |
| `renovacao_automatica` | BOOLEAN | sim |  | False | Renovacao automatica |
| `prazo_aviso_dias` | INTEGER | sim |  | 30 | Prazo aviso dias |
| `multa_rescisoria_percentual` | NUMERIC(7, 4) | sim |  | 0 | Multa rescisoria percentual |
| `areas_aprovadoras` | VARCHAR(120) | sim |  | JURIDICO,FINANCEIRO | Areas aprovadoras. assinatura |
| `ordem_assinatura` | VARCHAR(10) | sim |  | SEQUENCIAL | Ordem assinatura. SEQUENCIAL / PARALELO |
| `fornecedor_assinatura` | VARCHAR(12) | sim |  | MANUAL | Fornecedor assinatura. MANUAL / ENVELOPE_ERP / EXTERNO |
| `envelope_id` | INTEGER | não | FK → `doc_envelopes.id` |  | Envelope → doc_envelopes.id |
| `hash_documento` | VARCHAR(64) | não |  |  | Hash documento |
| `versao_final` | INTEGER | não |  |  | Versão final |
| `data_assinatura` | DATE | não |  |  | Data assinatura |
| `formalizacao_id` | INTEGER | não | FK → `cml_formalizacoes.id` |  | Formalizacao → cml_formalizacoes.id. vínculos |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `encerrado_em` | DATE | não |  |  | Encerrado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctr_eventos

Ctr eventos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `ctr_contratos.id` (ao excluir: CASCADE) · índice |  | Contrato → ctr_contratos.id |
| `data` | DATETIME | sim |  |  | Data |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `acao` | VARCHAR(30) | sim |  |  | Acao |
| `estado_anterior` | VARCHAR(16) | não |  |  | Estado anterior |
| `estado_posterior` | VARCHAR(16) | não |  |  | Estado posterior |
| `descricao` | VARCHAR(500) | sim |  |  | Descrição |

### ctr_garantia_coberturas

Ctr garantia coberturas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `garantia_id` | INTEGER | sim | FK → `ctr_garantias.id` (ao excluir: CASCADE) · índice |  | Garantia → ctr_garantias.id |
| `risco` | VARCHAR(120) | sim |  |  | Risco |
| `limite` | NUMERIC(15, 2) | sim |  |  | Limite |
| `vigencia` | DATE | sim |  |  | Vigência |

### ctr_garantias

Ctr garantias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `ctr_contratos.id` · índice |  | Contrato → ctr_contratos.id |
| `tipo_garantia` | VARCHAR(16) | sim |  |  | Tipo garantia. CAUCAO/SEGURO_GARANTIA/FIANCA_BANCARIA/TITULO_PUBLICO/SEGURO_RC/SEGURO_RISCO |
| `sentido` | VARCHAR(9) | sim |  | RECEBIDA | Sentido. RECEBIDA / PRESTADA |
| `emissor` | VARCHAR(150) | sim |  |  | Emissor. seguradora, banco ou próprio contratado |
| `numero_apolice` | VARCHAR(40) | não |  |  | Número apolice |
| `data_inicio` | DATE | sim |  |  | Data início |
| `vencimento` | DATE | sim |  |  | Vencimento |
| `valor_garantia` | NUMERIC(15, 2) | sim |  |  | Valor garantia |
| `arquivo_garantia` | VARCHAR(500) | não |  |  | Arquivo garantia |
| `estado` | VARCHAR(10) | sim | · índice | ATIVA | Situação no fluxo. ATIVA/LIBERADA/EXECUTADA/SUBSTITUIDA |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `titulo_id` | INTEGER | não | FK → `titulos.id` |  | Título (titulos.id). execução da garantia |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctr_medicao_itens

Ctr medicao itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `medicao_id` | INTEGER | sim | FK → `ctr_medicoes.id` (ao excluir: CASCADE) · índice |  | Medicao → ctr_medicoes.id |
| `servico` | VARCHAR(160) | sim |  |  | Serviço |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `preco` | NUMERIC(15, 4) | sim |  |  | Preço |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |

### ctr_medicoes

Ctr medicoes

Únicas em conjunto: (contrato_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `ctr_contratos.id` · índice |  | Contrato → ctr_contratos.id |
| `numero` | INTEGER | sim |  |  | Número |
| `competencia` | VARCHAR(7) | sim |  |  | Competencia |
| `entregavel` | VARCHAR(200) | sim |  |  | Entregavel |
| `valor_medido` | NUMERIC(15, 2) | sim |  | 0 | Valor medido |
| `desconto_penalidade` | NUMERIC(15, 2) | sim |  | 0 | Desconto penalidade |
| `retencao` | NUMERIC(15, 2) | sim |  | 0 | Retencao. ISS/INSS/caução retidos |
| `valor_liquido` | NUMERIC(15, 2) | sim |  | 0 | Valor líquido |
| `nota_fiscal` | VARCHAR(40) | não |  |  | Nota fiscal |
| `vencimento` | DATE | não |  |  | Vencimento |
| `estado` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação no fluxo. RASCUNHO/APROVADA/FATURADA/CANCELADA |
| `aceite_gestor_id` | INTEGER | não | FK → `usuarios.id` |  | Aceite gestor → usuarios.id |
| `aceite_em` | DATETIME | não |  |  | Aceite em |
| `titulo_id` | INTEGER | não | FK → `titulos.id` |  | Título (titulos.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctr_obrigacao_entregas

Ctr obrigação entregas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `obrigacao_id` | INTEGER | sim | FK → `ctr_obrigacoes.id` (ao excluir: CASCADE) · índice |  | Obrigação → ctr_obrigacoes.id |
| `entregavel` | VARCHAR(160) | sim |  |  | Entregavel |
| `prazo` | DATE | sim |  |  | Prazo |
| `condicao_aceite` | VARCHAR(255) | sim |  |  | Condição aceite |
| `aceita` | BOOLEAN | sim |  | False | Aceita |
| `aceita_em` | DATE | não |  |  | Aceita em |

### ctr_obrigacoes

Ctr obrigações

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `ctr_contratos.id` · índice |  | Contrato → ctr_contratos.id |
| `clausula` | VARCHAR(40) | sim |  |  | Clausula. referência à cláusula (ex.: 5.2) |
| `versao` | INTEGER | sim |  | 1 | Versão. versão do contrato em que nasceu |
| `obrigacao` | TEXT | sim |  |  | Obrigação |
| `parte` | VARCHAR(12) | sim |  | CONTRATADO | Parte. CONTRATANTE / CONTRATADO |
| `responsavel_id` | INTEGER | sim | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `prazo` | DATE | sim |  |  | Prazo |
| `recorrencia` | VARCHAR(10) | sim |  | UNICA | Recorrencia. UNICA/MENSAL/TRIMESTRAL/ANUAL |
| `evidencia_prevista` | VARCHAR(200) | não |  |  | Evidencia prevista |
| `multa_por_descumprimento` | NUMERIC(15, 2) | sim |  | 0 | Multa por descumprimento |
| `estado` | VARCHAR(12) | sim | · índice | PENDENTE | Situação no fluxo. PENDENTE/CUMPRIDA/DESCUMPRIDA/DISPENSADA |
| `evidencia` | VARCHAR(500) | não |  |  | Evidencia |
| `cumprida_em` | DATE | não |  |  | Cumprida em |
| `multa_aplicada` | NUMERIC(15, 2) | sim |  | 0 | Multa aplicada |
| `observacao` | VARCHAR(500) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctr_parcelas

Ctr parcelas

Únicas em conjunto: (contrato_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `ctr_contratos.id` · índice |  | Contrato → ctr_contratos.id |
| `numero` | INTEGER | sim |  |  | Número |
| `competencia` | VARCHAR(7) | sim |  |  | Competencia |
| `vencimento` | DATE | sim |  |  | Vencimento |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `estado` | VARCHAR(10) | sim | · índice | PREVISTA | Situação no fluxo. PREVISTA/FATURADA/CANCELADA |
| `titulo_id` | INTEGER | não | FK → `titulos.id` |  | Título (titulos.id) |

### ctr_partes

Ctr partes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `ctr_contratos.id` (ao excluir: CASCADE) · índice |  | Contrato → ctr_contratos.id |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `papel` | VARCHAR(14) | sim |  |  | Papel. CONTRATANTE/CONTRATADO/INTERVENIENTE/FIADOR/TESTEMUNHA |
| `representante` | VARCHAR(120) | sim |  |  | Representante |
| `documento` | VARCHAR(20) | não |  |  | Documento. CPF do representante |

### ctr_reajustes

Ctr reajustes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `ctr_contratos.id` · índice |  | Contrato → ctr_contratos.id |
| `indice` | VARCHAR(10) | sim |  |  | Índice |
| `data_base` | DATE | sim |  |  | Data base |
| `periodicidade` | INTEGER | sim |  | 12 | Periodicidade. meses |
| `competencia_inicio` | VARCHAR(7) | sim |  |  | Competencia início |
| `competencia_fim` | VARCHAR(7) | sim |  |  | Competencia fim |
| `indice_realizado` | NUMERIC(10, 6) | sim |  |  | Índice realizado. % acumulado no período |
| `valor_anterior` | NUMERIC(15, 2) | sim |  |  | Valor anterior |
| `valor_novo` | NUMERIC(15, 2) | sim |  |  | Valor novo |
| `itens` | TEXT | sim |  | [] | Itens. [{item, valor_base, indice, novo_valor}] |
| `estado` | VARCHAR(10) | sim | · índice | CALCULADO | Situação no fluxo. CALCULADO/APLICADO/CANCELADO |
| `autorizacao` | VARCHAR(255) | não |  |  | Autorizacao |
| `autorizado_por` | INTEGER | não | FK → `usuarios.id` |  | Autorizado por → usuarios.id |
| `aplicado_em` | DATETIME | não |  |  | Aplicado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctr_renovacoes

Ctr renovacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `ctr_contratos.id` · índice |  | Contrato → ctr_contratos.id |
| `fim_atual` | DATE | sim |  |  | Fim atual |
| `prazo_aviso` | DATE | sim |  |  | Prazo aviso. último dia para manifestar a não renovação |
| `renovacao_automatica` | BOOLEAN | sim |  | False | Renovacao automatica |
| `decisao` | VARCHAR(12) | sim |  | PENDENTE | Decisao. PENDENTE/RENOVAR/NAO_RENOVAR/RENEGOCIAR |
| `nova_vigencia` | DATE | não |  |  | Nova vigência |
| `negociacao` | TEXT | não |  |  | Negociacao |
| `estado` | VARCHAR(10) | sim | · índice | ABERTA | Situação no fluxo. ABERTA/APLICADA/ENCERRADA |
| `decidido_por` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctr_rescisoes

Ctr rescisoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `ctr_contratos.id` · índice |  | Contrato → ctr_contratos.id |
| `data_efetiva` | DATE | sim |  |  | Data efetiva |
| `motivo_rescisao` | VARCHAR(26) | sim |  |  | Motivo rescisão. AMIGAVEL/INADIMPLEMENTO_CONTRAPARTE/INADIMPLEMENTO_PROPRIO/UNILATERAL/... |
| `iniciativa` | VARCHAR(12) | sim |  | EMPRESA | Iniciativa. EMPRESA / CONTRAPARTE / COMUM |
| `descricao` | TEXT | não |  |  | Descrição |
| `base_multa` | NUMERIC(15, 2) | sim |  | 0 | Base multa. valor não executado |
| `percentual_multa` | NUMERIC(7, 4) | sim |  | 0 | Percentual multa |
| `multas` | NUMERIC(15, 2) | sim |  | 0 | Multas |
| `devedor_multa` | VARCHAR(12) | não |  |  | Devedor multa. EMPRESA / CONTRAPARTE |
| `pendencias_financeiras` | NUMERIC(15, 2) | sim |  | 0 | Pendencias financeiras |
| `devolucoes` | VARCHAR(500) | não |  |  | Devolucoes. garantias a liberar, bens a devolver |
| `pendencias` | TEXT | sim |  | [] | Pendencias. [{obrigacao, valor, responsavel, prazo}] |
| `documento_rescisao` | VARCHAR(500) | não |  |  | Documento rescisão |
| `aprovacao_juridica` | VARCHAR(255) | não |  |  | Aprovação juridica |
| `aprovado_por` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `estado` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação no fluxo. RASCUNHO/APROVADA/EFETIVADA/CANCELADA |
| `titulo_id` | INTEGER | não | FK → `titulos.id` |  | Título (titulos.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctr_signatarios

Ctr signatarios

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `ctr_contratos.id` (ao excluir: CASCADE) · índice |  | Contrato → ctr_contratos.id |
| `ordem` | INTEGER | sim |  | 1 | Ordem |
| `nome` | VARCHAR(150) | sim |  |  | Nome |
| `email` | VARCHAR(160) | sim |  |  | E-mail |
| `documento` | VARCHAR(14) | não |  |  | Documento |
| `papel` | VARCHAR(14) | sim |  | PARTE | Papel. PARTE / TESTEMUNHA / REPRESENTANTE |
| `assinou` | BOOLEAN | sim |  | False | Assinou |
| `assinado_em` | DATETIME | não |  |  | Assinado em |
| `evidencia` | VARCHAR(300) | não |  |  | Evidencia. IP, protocolo do provedor, hash conferido |

### ctr_versoes

Snapshot imutável do contrato (cabeçalho, partes, cláusulas) com hash SHA-256.

Únicas em conjunto: (contrato_id, versao, origem)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `ctr_contratos.id` (ao excluir: CASCADE) · índice |  | Contrato → ctr_contratos.id |
| `versao` | INTEGER | sim |  |  | Versão |
| `origem` | VARCHAR(12) | sim |  |  | Origem. APROVACAO/ASSINATURA/ADITIVO/REAJUSTE/RENOVACAO/RESCISAO |
| `snapshot` | TEXT | sim |  |  | Snapshot |
| `sha256` | VARCHAR(64) | sim |  |  | Sha256 |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `data` | DATETIME | sim |  |  | Data |

### jur_andamentos

Jur andamentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `processo_id` | INTEGER | sim | FK → `jur_processos.id` (ao excluir: CASCADE) · índice |  | Processo → jur_processos.id |
| `data` | DATE | sim |  |  | Data |
| `tipo` | VARCHAR(16) | sim |  |  | Tipo. ANDAMENTO/INSTANCIA/SENTENCA/RECURSO/ACORDO/REAVALIACAO/ENCERRAMENTO |
| `instancia` | VARCHAR(10) | sim |  |  | Instancia |
| `descricao` | VARCHAR(1000) | sim |  |  | Descrição |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |

### jur_audiencias

Jur audiencias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `processo_id` | INTEGER | sim | FK → `jur_processos.id` (ao excluir: CASCADE) · índice |  | Processo → jur_processos.id |
| `data_hora` | DATETIME | sim | · índice |  | Data hora |
| `tipo` | VARCHAR(12) | sim |  |  | Tipo. CONCILIACAO/INSTRUCAO/JULGAMENTO/UNA/MEDIACAO |
| `local` | VARCHAR(200) | não |  |  | Local. sala ou link da audiência telepresencial |
| `responsavel` | VARCHAR(120) | não |  |  | Responsável |
| `preposto` | VARCHAR(120) | não |  |  | Preposto |
| `estado` | VARCHAR(11) | sim |  | AGENDADA | Situação no fluxo. AGENDADA/REALIZADA/REDESIGNADA/CANCELADA |
| `resultado` | VARCHAR(1000) | não |  |  | Resultado |

### jur_partes

Jur partes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `processo_id` | INTEGER | sim | FK → `jur_processos.id` (ao excluir: CASCADE) · índice |  | Processo → jur_processos.id |
| `polo` | VARCHAR(8) | sim |  |  | Polo. AUTOR / REU / TERCEIRO |
| `nome` | VARCHAR(150) | sim |  |  | Nome |
| `documento` | VARCHAR(14) | não |  |  | Documento |
| `parceiro_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `advogado` | VARCHAR(120) | não |  |  | Advogado |

### jur_prazos

Jur prazos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `processo_id` | INTEGER | sim | FK → `jur_processos.id` (ao excluir: CASCADE) · índice |  | Processo → jur_processos.id |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `data_intimacao` | DATE | sim |  |  | Data intimacao |
| `dias` | INTEGER | sim |  |  | Dias |
| `contagem` | VARCHAR(8) | sim |  | UTEIS | Contagem. UTEIS (CPC art. 219) / CORRIDOS |
| `em_dobro` | BOOLEAN | sim |  | False | Em dobro. litisconsortes com procuradores distintos (art. 229) |
| `inicio_contagem` | DATE | sim |  |  | Início contagem |
| `vencimento` | DATE | sim |  |  | Vencimento |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `estado` | VARCHAR(8) | sim | · índice | ABERTO | Situação no fluxo. ABERTO/CUMPRIDO/PERDIDO |
| `cumprido_em` | DATE | não |  |  | Cumprido em |
| `protocolo` | VARCHAR(60) | não |  |  | Protocolo |

### jur_processos

Jur processos

Únicas em conjunto: (coligada_id, numero_cnj)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero_cnj` | VARCHAR(25) | sim |  |  | Número cnj. NNNNNNN-DD.AAAA.J.TR.OOOO |
| `tipo` | VARCHAR(14) | sim |  |  | Tipo. CIVEL/TRABALHISTA/TRIBUTARIO/CONSUMIDOR/ADMINISTRATIVO/AMBIENTAL |
| `polo` | VARCHAR(7) | sim |  |  | Polo. ATIVO / PASSIVO (posição da empresa) |
| `objeto` | TEXT | sim |  |  | Objeto |
| `tribunal` | VARCHAR(60) | não |  |  | Tribunal |
| `vara_comarca` | VARCHAR(120) | não |  |  | Vara comarca |
| `instancia` | VARCHAR(10) | sim |  | PRIMEIRA | Instancia. PRIMEIRA/SEGUNDA/SUPERIOR/STF |
| `fase` | VARCHAR(14) | sim |  | CONHECIMENTO | Fase. CONHECIMENTO/RECURSAL/EXECUCAO/ACORDO |
| `data_distribuicao` | DATE | sim |  |  | Data distribuicao |
| `valor_causa` | NUMERIC(15, 2) | sim |  | 0 | Valor causa |
| `valor_estimado_perda` | NUMERIC(15, 2) | sim |  | 0 | Valor estimado perda |
| `probabilidade_perda` | VARCHAR(8) | sim |  | POSSIVEL | Probabilidade perda. PROVAVEL/POSSIVEL/REMOTA |
| `valor_provisionado` | NUMERIC(15, 2) | sim |  | 0 | Valor provisionado |
| `conta_despesa_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta despesa → plano_contas.id |
| `conta_provisao_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta provisao → plano_contas.id |
| `contrato_id` | INTEGER | não | FK → `ctr_contratos.id` |  | Contrato → ctr_contratos.id |
| `advogado` | VARCHAR(120) | não |  |  | Advogado |
| `escritorio` | VARCHAR(120) | não |  |  | Escritorio |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `estado` | VARCHAR(10) | sim | · índice | ATIVO | Situação no fluxo. ATIVO/SUSPENSO/ENCERRADO |
| `resultado` | VARCHAR(20) | não |  |  | Resultado. PROCEDENTE/IMPROCEDENTE/ACORDO/PARCIAL/EXTINTO |
| `encerrado_em` | DATE | não |  |  | Encerrado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### jur_procuracoes

Jur procuracoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `tipo` | VARCHAR(10) | sim |  |  | Tipo. AD_JUDICIA / AD_NEGOTIA / ESPECIFICA |
| `outorgante` | VARCHAR(150) | sim |  |  | Outorgante |
| `outorgado_nome` | VARCHAR(150) | sim |  |  | Outorgado nome |
| `outorgado_documento` | VARCHAR(14) | sim |  |  | Outorgado documento |
| `poderes` | TEXT | sim |  |  | Poderes |
| `data_emissao` | DATE | sim |  |  | Data emissão |
| `validade` | DATE | não |  |  | Validade. vazio = prazo indeterminado |
| `substabelecimento` | BOOLEAN | sim |  | False | Substabelecimento |
| `cartorio` | VARCHAR(120) | não |  |  | Cartorio |
| `arquivo` | VARCHAR(500) | não |  |  | Arquivo |
| `processo_id` | INTEGER | não | FK → `jur_processos.id` |  | Processo → jur_processos.id |
| `contrato_id` | INTEGER | não | FK → `ctr_contratos.id` |  | Contrato → ctr_contratos.id |
| `estado` | VARCHAR(9) | sim | · índice | VIGENTE | Situação no fluxo. VIGENTE/REVOGADA |
| `revogada_em` | DATE | não |  |  | Revogada em |
| `motivo_revogacao` | VARCHAR(255) | não |  |  | Motivo revogacao |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### jur_provisoes

Histórico da provisão (CPC 25 / NBC TG 25):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `processo_id` | INTEGER | sim | FK → `jur_processos.id` (ao excluir: CASCADE) · índice |  | Processo → jur_processos.id |
| `data` | DATE | sim |  |  | Data |
| `probabilidade` | VARCHAR(8) | sim |  |  | Probabilidade |
| `valor_estimado` | NUMERIC(15, 2) | sim |  |  | Valor estimado |
| `valor_anterior` | NUMERIC(15, 2) | sim |  |  | Valor anterior |
| `valor_novo` | NUMERIC(15, 2) | sim |  |  | Valor novo |
| `lancamento_id` | INTEGER | não | FK → `lancamentos_contabeis.id` |  | Lancamento → lancamentos_contabeis.id |
| `justificativa` | VARCHAR(500) | sim |  |  | Justificativa |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
