# Inteligência (compromissos, riscos e promessas)

11 tabelas, 162 colunas, 34 chaves estrangeiras, em 4 diagramas. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#INTELIGENCIA)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`int_compromissos`](#int-compromissos) | Int compromissos | 19 |
| [`int_comunicados_prazo`](#int-comunicados-prazo) | Aviso ao cliente de que o prazo prometido mudou, com origem, motivo e a ciência/concordância dele. | 17 |
| [`int_configuracoes`](#int-configuracoes) | Int configuracoes | 14 |
| [`int_dependencias`](#int-dependencias) | Int dependencias | 10 |
| [`int_grafo_versoes`](#int-grafo-versoes) | Snapshot imutável do grafo do dossiê a cada mudança (base das simulações). | 8 |
| [`int_passaportes`](#int-passaportes) | Int passaportes | 15 |
| [`int_promessas`](#int-promessas) | Int promessas | 18 |
| [`int_promessas_versoes`](#int-promessas-versoes) | Foto de cada versão da promessa (o recálculo não apaga a anterior). | 8 |
| [`int_regras_configurador`](#int-regras-configurador) | Int regras configurador | 20 |
| [`int_riscos`](#int-riscos) | Int riscos | 18 |
| [`int_simulacoes`](#int-simulacoes) | Int simulacoes | 15 |

## Diagramas de entidades e relacionamentos

O módulo está dividido em grupos: uma tabela central e as que dependem dela. Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário. As ligações com tabelas de fora do grupo vêm listadas abaixo de cada diagrama. Linha `||--o{`: ligação obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

As ligações com `usuarios` (quem criou, aprovou ou é responsável), `coligadas` (empresa) e `filiais` ficam fora dos desenhos, porque quase toda tabela tem; elas aparecem como FK na caixa e no dicionário.

### 1. int_promessas e as tabelas que dependem dela

![int_promessas e as tabelas que dependem dela](diagramas/inteligencia-1.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    int_promessas {
        int id PK
        int coligada_id FK
        int filial_id FK
        int produto_id FK
        int local_id FK
        int aprovada_por_id FK
        int criado_por_id FK
    }
    int_comunicados_prazo {
        int id PK
        int coligada_id FK
        int promessa_id FK
        int cliente_id FK
    }
    int_promessas_versoes {
        int id PK
        int promessa_id FK
    }
    int_promessas ||--o{ int_comunicados_prazo : "promessa_id"
    int_promessas ||--o{ int_promessas_versoes : "promessa_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `int_comunicados_prazo.cliente_id` → `parceiros` (Cadastros); `int_promessas.local_id` → `locais_estoque` (Estoque e logística); `int_promessas.produto_id` → `produtos` (Cadastros).

### 2. int_compromissos e as tabelas que dependem dela

![int_compromissos e as tabelas que dependem dela](diagramas/inteligencia-2.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    int_compromissos {
        int id PK
        varchar uuid UK
        int coligada_id FK
        int dossie_id FK
        int executor_id FK
    }
    int_dependencias {
        int id PK
        int predecessor_id FK
        int sucessor_id FK
        int criado_por_id FK
    }
    int_compromissos ||--o{ int_dependencias : "predecessor_id"
    int_compromissos ||--o{ int_dependencias : "sucessor_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `int_compromissos.dossie_id` → `cml_dossies` (Comercial, CRM e serviços).

### 3. int_regras_configurador e as tabelas que dependem dela

![int_regras_configurador e as tabelas que dependem dela](diagramas/inteligencia-3.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    int_regras_configurador {
        int id PK
        int coligada_id FK
        int marca_id FK
        int publicada_por_id FK
        int criada_por_id FK
    }
    int_configuracoes {
        int id PK
        int coligada_id FK
        int regra_id FK
        int produto_base_id FK
        int criada_por_id FK
    }
    int_regras_configurador ||--o{ int_configuracoes : "regra_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `int_configuracoes.produto_base_id` → `produtos` (Cadastros); `int_regras_configurador.marca_id` → `cad_marcas` (Cadastros).

### 4. Tabelas sem ligação direta entre si: int_grafo_versoes, int_passaportes, int_riscos…

![Tabelas sem ligação direta entre si: int_grafo_versoes, int_passaportes, int_riscos…](diagramas/inteligencia-4.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    int_grafo_versoes {
        int id PK
        int dossie_id FK
        int criado_por_id FK
    }
    int_passaportes {
        int id PK
        varchar token UK
        int coligada_id FK
        int produto_id FK
        int fornecedor_id FK
        int cliente_id FK
    }
    int_riscos {
        int id PK
        varchar uuid UK
        int coligada_id FK
        int responsavel_id FK
    }
    int_simulacoes {
        int id PK
        varchar uuid UK
        int dossie_id FK
        int criado_por_id FK
    }
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `int_grafo_versoes.dossie_id` → `cml_dossies` (Comercial, CRM e serviços); `int_passaportes.cliente_id` → `parceiros` (Cadastros); `int_passaportes.fornecedor_id` → `parceiros` (Cadastros); `int_passaportes.produto_id` → `produtos` (Cadastros); `int_simulacoes.dossie_id` → `cml_dossies` (Comercial, CRM e serviços).

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `int_compromissos` | `dossie_id` | `cml_dossies` | Comercial, CRM e serviços |
| `int_comunicados_prazo` | `cliente_id` | `parceiros` | Cadastros |
| `int_configuracoes` | `produto_base_id` | `produtos` | Cadastros |
| `int_grafo_versoes` | `dossie_id` | `cml_dossies` | Comercial, CRM e serviços |
| `int_passaportes` | `cliente_id` | `parceiros` | Cadastros |
| `int_passaportes` | `fornecedor_id` | `parceiros` | Cadastros |
| `int_passaportes` | `produto_id` | `produtos` | Cadastros |
| `int_promessas` | `local_id` | `locais_estoque` | Estoque e logística |
| `int_promessas` | `produto_id` | `produtos` | Cadastros |
| `int_regras_configurador` | `marca_id` | `cad_marcas` | Cadastros |
| `int_simulacoes` | `dossie_id` | `cml_dossies` | Comercial, CRM e serviços |
| `crm_orcamento_itens` | `configuracao_id` | `int_configuracoes` | Comercial, CRM e serviços (entra) |

## Dicionário das tabelas

### int_compromissos

Int compromissos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `uuid` | VARCHAR(36) | sim | UK |  | Uuid |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `dossie_id` | INTEGER | sim | FK → `cml_dossies.id` · índice |  | Dossie → cml_dossies.id |
| `origem` | JSON | sim |  | dict | Origem. {tipo, id, versao, item_id} |
| `tipo` | VARCHAR(10) | sim |  |  | Tipo. ENTREGA / PAGAMENTO / REVISAO / APROVACAO / INSTALACAO |
| `descricao` | TEXT | sim |  |  | Descrição |
| `area_responsavel` | VARCHAR(40) | sim |  |  | Area responsável |
| `executor_id` | INTEGER | não | FK → `usuarios.id` |  | Executor → usuarios.id |
| `prazo_original` | DATETIME | não |  |  | Prazo original |
| `prazo_vigente` | DATETIME | não |  |  | Prazo vigente |
| `baselinado` | BOOLEAN | sim |  | False | Baselinado |
| `regra_cumprimento` | VARCHAR(40) | sim |  |  | Regra cumprimento |
| `status` | VARCHAR(12) | sim |  | PLANEJADO | Situação |
| `criticidade` | VARCHAR(7) | sim |  | MEDIA | Criticidade. BAIXA / MEDIA / ALTA / CRITICA |
| `evidencia` | VARCHAR(300) | não |  |  | Evidencia |
| `historico` | JSON | sim |  | list | Histórico |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |
| `versao` | INTEGER | sim |  | 1 | Versão |

### int_comunicados_prazo

Aviso ao cliente de que o prazo prometido mudou, com origem, motivo e a ciência/concordância dele.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `promessa_id` | INTEGER | sim | FK → `int_promessas.id` · índice |  | Promessa → int_promessas.id |
| `versao_promessa` | INTEGER | sim |  |  | Versão promessa |
| `cliente_id` | INTEGER | não | FK → `parceiros.id` · índice |  | Cliente (parceiros.id) |
| `formalizacao_id` | INTEGER | não | · índice |  | Formalizacao |
| `data_anterior` | DATE | não |  |  | Data anterior |
| `data_nova` | DATE | não |  |  | Data nova |
| `origem` | VARCHAR(60) | sim |  |  | Origem |
| `motivo` | VARCHAR(300) | sim |  |  | Motivo |
| `canais` | JSON | sim |  | list | Canais. PORTAL / EMAIL (simulado: sem envio real) |
| `estado` | VARCHAR(10) | sim | · índice | PENDENTE | Situação no fluxo. PENDENTE / CIENTE / CONCORDOU / DISCORDOU |
| `ciencia_em` | DATETIME | não |  |  | Ciencia em |
| `ciencia_versao` | INTEGER | não |  |  | Ciencia versão |
| `ciencia_por` | VARCHAR(150) | não |  |  | Ciencia por |
| `resposta` | VARCHAR(300) | não |  |  | Resposta |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### int_configuracoes

Int configuracoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `regra_id` | INTEGER | sim | FK → `int_regras_configurador.id` |  | Regra → int_regras_configurador.id |
| `produto_base_id` | INTEGER | sim | FK → `produtos.id` |  | Produto base → produtos.id |
| `escolhas` | JSON | sim |  | dict | Escolhas |
| `validacao` | JSON | sim |  | dict | Validacao |
| `quantidade_tecnica` | NUMERIC(18, 6) | não |  |  | Quantidade tecnica |
| `memoria_calculo` | TEXT | não |  |  | Memoria calculo |
| `preco` | NUMERIC(18, 2) | não |  |  | Preço |
| `custo` | NUMERIC(18, 2) | não |  |  | Custo |
| `hash_snapshot` | VARCHAR(64) | não |  |  | Hash snapshot |
| `estado` | VARCHAR(8) | sim |  | RASCUNHO | Situação no fluxo. RASCUNHO / FECHADA |
| `criada_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Criada por → usuarios.id |
| `criada_em` | DATETIME | sim |  |  | Criada em |

### int_dependencias

Int dependencias

Únicas em conjunto: (predecessor_id, sucessor_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `predecessor_id` | INTEGER | sim | FK → `int_compromissos.id` · índice |  | Predecessor → int_compromissos.id |
| `sucessor_id` | INTEGER | sim | FK → `int_compromissos.id` · índice |  | Sucessor → int_compromissos.id |
| `tipo` | VARCHAR(11) | sim |  | FS | Tipo. FS / SS / FF / CONDICIONAL |
| `espera_minutos` | INTEGER | sim |  | 0 | Espera minutos |
| `condicao` | VARCHAR(200) | não |  |  | Condição |
| `bloqueante` | BOOLEAN | sim |  | True | Bloqueante |
| `escopo_item` | JSON | não |  |  | Escopo item |
| `criado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### int_grafo_versoes

Snapshot imutável do grafo do dossiê a cada mudança (base das simulações).

Únicas em conjunto: (dossie_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `dossie_id` | INTEGER | sim | FK → `cml_dossies.id` · índice |  | Dossie → cml_dossies.id |
| `numero` | INTEGER | sim |  |  | Número |
| `compromissos` | JSON | sim |  | list | Compromissos |
| `dependencias` | JSON | sim |  | list | Dependencias |
| `estado_validacao` | VARCHAR(8) | sim |  | VALIDO | Estado validacao |
| `criado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### int_passaportes

Int passaportes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `token` | VARCHAR(40) | sim | UK |  | Token. vai no QR; sem dado pessoal |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `gtin` | VARCHAR(20) | não |  |  | Gtin |
| `rastreio` | JSON | sim |  | dict | Rastreio. {lote, serie} |
| `variante` | JSON | sim |  | dict | Variante |
| `documentos` | JSON | sim |  | list | Documentos. [{tipo, titulo, url}] |
| `fornecedor_id` | INTEGER | não | FK → `parceiros.id` |  | Fornecedor (parceiros.id) |
| `referencias_comerciais` | JSON | sim |  | dict | Referencias comerciais. {pedido, nf} |
| `servicos` | JSON | sim |  | list | Serviços. instalação/entrega/OS |
| `garantia` | JSON | sim |  | dict | Garantia. {inicio, fim, politica} |
| `visibilidade` | JSON | sim |  | dict | Visibilidade. campo -> PUBLICO / CLIENTE / INTERNO |
| `cliente_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente (parceiros.id) |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### int_promessas

Int promessas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `item_venda` | JSON | sim |  | dict | Item venda. {formalizacao_id, item_id} |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `quantidade` | NUMERIC(18, 6) | sim |  |  | Quantidade |
| `uf_entrega` | VARCHAR(2) | não |  |  | Uf entrega |
| `com_instalacao` | BOOLEAN | sim |  | False | Com instalacao |
| `calculo` | JSON | sim |  | dict | Calculo |
| `data_estimada` | DATE | não |  |  | Data estimada |
| `faixa` | JSON | sim |  | dict | Faixa |
| `alternativas` | JSON | sim |  | list | Alternativas |
| `data_prometida` | DATE | não |  |  | Data prometida |
| `aprovada_por_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovada por → usuarios.id |
| `versao_promessa` | INTEGER | sim |  | 0 | Versão promessa |
| `atualizado_em` | DATETIME | sim |  |  | Data e hora da última alteração |
| `criado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |

### int_promessas_versoes

Foto de cada versão da promessa (o recálculo não apaga a anterior).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `promessa_id` | INTEGER | sim | FK → `int_promessas.id` · índice |  | Promessa → int_promessas.id |
| `versao` | INTEGER | sim |  |  | Versão |
| `data_estimada` | DATE | não |  |  | Data estimada |
| `data_prometida` | DATE | não |  |  | Data prometida |
| `calculo` | JSON | sim |  | dict | Calculo |
| `motivo` | VARCHAR(200) | sim |  |  | Motivo |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### int_regras_configurador

Int regras configurador

Únicas em conjunto: (coligada_id, familia, versao)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `familia` | VARCHAR(14) | sim |  |  | Familia. MODULO / REVESTIMENTO / PERSIANA / MOBILIARIO |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `marca_id` | INTEGER | não | FK → `cad_marcas.id` |  | Marca → cad_marcas.id |
| `modelos` | JSON | sim |  | list | Modelos. [{produto_id, colecoes:[...]}] |
| `dimensoes` | JSON | sim |  | dict | Dimensoes. {largura:{min,max}, altura:{min,max}, unidade, tolerancia_mm} |
| `acabamentos` | JSON | sim |  | dict | Acabamentos. {colecao: [acabamentos]} |
| `acessorios` | JSON | sim |  | list | Acessorios. [{codigo, preco, custo, exige:[codigos]}] |
| `acionamentos` | JSON | sim |  | list | Acionamentos. MANUAL / MOTOR_RF / MOTOR_WIFI |
| `preco_m2` | NUMERIC(15, 2) | sim |  | 0 | Preço m2 |
| `custo_m2` | NUMERIC(15, 2) | sim |  | 0 | Custo m2 |
| `desperdicio_percentual` | NUMERIC(5, 2) | sim |  | 0 | Desperdicio percentual |
| `embalagem_m2` | NUMERIC(10, 4) | não |  |  | Embalagem m2. arredonda a quantidade técnica |
| `estado` | VARCHAR(9) | sim |  | RASCUNHO | Situação no fluxo. RASCUNHO / PUBLICADA / SUBSTITUIDA |
| `vigencia_inicio` | DATE | não |  |  | Vigência início. V10-COM-02: preço da regra só vale dentro da vigência |
| `vigencia_fim` | DATE | não |  |  | Vigência fim |
| `publicada_por_id` | INTEGER | não | FK → `usuarios.id` |  | Publicada por → usuarios.id |
| `criada_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Criada por → usuarios.id |
| `criada_em` | DATETIME | sim |  |  | Criada em |

### int_riscos

Int riscos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `uuid` | VARCHAR(36) | sim | UK |  | Uuid |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `referencia` | JSON | sim |  | dict | Referência. {dossie_id, compromisso_id} |
| `chave_deteccao` | VARCHAR(80) | não | · índice |  | Chave deteccao. evita duplicar a detecção automática |
| `categoria` | VARCHAR(11) | sim |  |  | Categoria. PRAZO / MARGEM / CAIXA / CREDITO / SUPRIMENTO / QUALIDADE |
| `sinais` | JSON | sim |  | list | Sinais |
| `severidade` | VARCHAR(7) | sim |  |  | Severidade |
| `probabilidade` | NUMERIC(5, 4) | não |  |  | Probabilidade |
| `fonte_probabilidade` | VARCHAR(200) | não |  |  | Fonte probabilidade |
| `impacto` | JSON | sim |  | dict | Impacto |
| `confianca` | VARCHAR(11) | sim |  | MEDIA | Confianca. ALTA / MEDIA / BAIXA / DESCONHECIDA |
| `detectado_em` | DATETIME | sim |  |  | Detectado em |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `acoes` | JSON | sim |  | list | Acoes |
| `status` | VARCHAR(9) | sim |  | ABERTO | Situação. ABERTO / MITIGANDO / ACEITO / ENCERRADO |
| `motivo_encerramento` | TEXT | não |  |  | Motivo encerramento |
| `versao` | INTEGER | sim |  | 1 | Versão |

### int_simulacoes

Int simulacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `uuid` | VARCHAR(36) | sim | UK |  | Uuid |
| `dossie_id` | INTEGER | sim | FK → `cml_dossies.id` · índice |  | Dossie → cml_dossies.id |
| `versao_grafo` | INTEGER | sim |  |  | Versão grafo |
| `tipo_mudanca` | VARCHAR(10) | sim |  |  | Tipo mudanca. PRODUTO / PRAZO / FORNECEDOR / PRECO / PAGAMENTO |
| `alteracoes` | JSON | sim |  | list | Alteracoes |
| `premissas` | JSON | sim |  | list | Premissas |
| `resultado` | JSON | sim |  | dict | Resultado |
| `documentos_atingidos` | JSON | sim |  | list | Documentos atingidos |
| `restricoes` | JSON | sim |  | list | Restricoes |
| `qualidade_dados` | VARCHAR(11) | sim |  | ALTA | Qualidade dados. ALTA / MEDIA / BAIXA / DESCONHECIDA |
| `revisao` | VARCHAR(10) | sim |  | SIMULADA | Revisao. SIMULADA / REVISADA / DESCARTADA |
| `solicitacao_alteracao` | JSON | não |  |  | Solicitação alteracao. criada só por ação explícita |
| `criado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |
