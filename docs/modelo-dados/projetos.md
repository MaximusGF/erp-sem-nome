# Projetos e obras

34 tabelas, 377 colunas, 97 chaves estrangeiras, em 13 diagramas. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#PROJETOS)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`prj_aceites_tecnicos`](#prj-aceites-tecnicos) | Prj aceites tecnicos | 8 |
| [`prj_alocacao_semanas`](#prj-alocacao-semanas) | Prj alocacao semanas | 5 |
| [`prj_alocacoes`](#prj-alocacoes) | Prj alocacoes | 11 |
| [`prj_apontamento_eventos`](#prj-apontamento-eventos) | Prj apontamento eventos | 5 |
| [`prj_apontamentos`](#prj-apontamentos) | Prj apontamentos | 19 |
| [`prj_atividades`](#prj-atividades) | Item da EAP; com datas, vira tarefa do cronograma. | 20 |
| [`prj_consumo_linhas`](#prj-consumo-linhas) | Prj consumo linhas | 7 |
| [`prj_consumos`](#prj-consumos) | Prj consumos | 14 |
| [`prj_dependencias`](#prj-dependencias) | Prj dependencias | 5 |
| [`prj_despesa_itens`](#prj-despesa-itens) | Prj despesa itens | 7 |
| [`prj_despesas`](#prj-despesas) | Prj despesas | 19 |
| [`prj_encerramentos`](#prj-encerramentos) | Prj encerramentos | 16 |
| [`prj_entrega_arquivos`](#prj-entrega-arquivos) | Prj entrega arquivos | 10 |
| [`prj_entrega_checkpoints`](#prj-entrega-checkpoints) | Prj entrega checkpoints | 5 |
| [`prj_entrega_ressalvas`](#prj-entrega-ressalvas) | Prj entrega ressalvas | 10 |
| [`prj_entrega_revisoes`](#prj-entrega-revisoes) | Elo entre a entrega aceita e a nova revisão aberta por mudança aprovada. | 6 |
| [`prj_entregas`](#prj-entregas) | Prj entregas | 17 |
| [`prj_equipe`](#prj-equipe) | Prj equipe | 7 |
| [`prj_eventos`](#prj-eventos) | Trilha dos documentos do projeto (linha do tempo). | 8 |
| [`prj_importacoes`](#prj-importacoes) | Registro de cada carga de projetos/atividades (simulação ou execução) com o resultado por linha. | 11 |
| [`prj_licoes`](#prj-licoes) | Prj licoes | 5 |
| [`prj_linhas_base`](#prj-linhas-base) | Prj linhas base | 10 |
| [`prj_marcos`](#prj-marcos) | Prj marcos | 11 |
| [`prj_medicao_itens`](#prj-medicao-itens) | Prj medicao itens | 8 |
| [`prj_medicoes`](#prj-medicoes) | Prj medicoes | 24 |
| [`prj_mudanca_itens`](#prj-mudanca-itens) | Prj mudanca itens | 6 |
| [`prj_mudancas`](#prj-mudancas) | Prj mudancas | 18 |
| [`prj_parametros`](#prj-parametros) | Parâmetros por coligada: | 14 |
| [`prj_projeto_contratos`](#prj-projeto-contratos) | Prj projeto contratos | 5 |
| [`prj_projeto_empresas`](#prj-projeto-empresas) | Prj projeto empresas | 6 |
| [`prj_projetos`](#prj-projetos) | Prj projetos | 31 |
| [`prj_requisicoes`](#prj-requisicoes) | Vínculo da requisição de compra (módulo compras) com o projeto e a atividade. | 6 |
| [`prj_risco_planos`](#prj-risco-planos) | Prj risco planos | 7 |
| [`prj_riscos`](#prj-riscos) | Prj riscos | 16 |

## Diagramas de entidades e relacionamentos

O módulo está dividido em grupos: uma tabela central e as que dependem dela. Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário. As ligações com tabelas de fora do grupo vêm listadas abaixo de cada diagrama. Linha `||--o{`: ligação obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

As ligações com `usuarios` (quem criou, aprovou ou é responsável), `coligadas` (empresa) e `filiais` ficam fora dos desenhos, porque quase toda tabela tem; elas aparecem como FK na caixa e no dicionário.

### 1. prj_projetos e as tabelas que dependem dela

![prj_projetos e as tabelas que dependem dela](diagramas/projetos-1.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prj_projetos {
        int id PK
        int coligada_id FK
        int filial_id FK
        int cliente_id FK
        int gerente_id FK
        int centro_custo_id FK
        int local_estoque_id FK
        int criado_por FK
    }
    prj_atividades {
        int id PK
        int projeto_id FK
        int pai_id FK
    }
    prj_entregas {
        int id PK
        int projeto_id FK
        int atividade_id FK
        int responsavel_entrega_id FK
    }
    prj_mudancas {
        int id PK
        int projeto_id FK
        int aprovador_id FK
        int criado_por FK
    }
    prj_alocacoes {
        int id PK
        int projeto_id FK
        int atividade_id FK
        int funcionario_id FK
    }
    prj_apontamentos {
        int id PK
        int projeto_id FK
        int atividade_id FK
        int funcionario_id FK
        int aprovador_id FK
        int criado_por FK
    }
    prj_consumos {
        int id PK
        int projeto_id FK
        int atividade_id FK
        int local_id FK
        int criado_por FK
    }
    prj_despesas {
        int id PK
        int projeto_id FK
        int atividade_id FK
        int fornecedor_id FK
        int aprovador_id FK
        int criado_por FK
    }
    prj_atividades |o--o{ prj_atividades : "pai_id"
    prj_projetos ||--o{ prj_atividades : "projeto_id"
    prj_atividades |o--o{ prj_entregas : "atividade_id"
    prj_projetos ||--o{ prj_entregas : "projeto_id"
    prj_projetos ||--o{ prj_mudancas : "projeto_id"
    prj_atividades |o--o{ prj_alocacoes : "atividade_id"
    prj_projetos ||--o{ prj_alocacoes : "projeto_id"
    prj_atividades ||--o{ prj_apontamentos : "atividade_id"
    prj_projetos ||--o{ prj_apontamentos : "projeto_id"
    prj_atividades |o--o{ prj_consumos : "atividade_id"
    prj_projetos ||--o{ prj_consumos : "projeto_id"
    prj_atividades |o--o{ prj_despesas : "atividade_id"
    prj_projetos ||--o{ prj_despesas : "projeto_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prj_alocacoes.funcionario_id` → `funcionarios` (RH e folha); `prj_apontamentos.funcionario_id` → `funcionarios` (RH e folha); `prj_consumos.local_id` → `locais_estoque` (Estoque e logística); `prj_despesas.fornecedor_id` → `parceiros` (Cadastros); `prj_projetos.centro_custo_id` → `centros_custo` (Contábil e controladoria); `prj_projetos.cliente_id` → `parceiros` (Cadastros); `prj_projetos.local_estoque_id` → `locais_estoque` (Estoque e logística).

### 2. prj_projetos e as tabelas que dependem dela

![prj_projetos e as tabelas que dependem dela](diagramas/projetos-2.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prj_projetos {
        int id PK
        int coligada_id FK
        int filial_id FK
        int cliente_id FK
        int gerente_id FK
        int centro_custo_id FK
        int local_estoque_id FK
        int criado_por FK
    }
    prj_encerramentos {
        int id PK
        int projeto_id FK,UK
        int aprovador_id FK
        int criado_por FK
    }
    prj_medicoes {
        int id PK
        int projeto_id FK
        int atividade_id FK
        int fiscal_responsavel_id FK
        int aprovador_id FK
        int criado_por FK
    }
    prj_riscos {
        int id PK
        int projeto_id FK
        int responsavel_id FK
    }
    prj_equipe {
        int id PK
        int projeto_id FK
        int funcionario_id FK
    }
    prj_eventos {
        int id PK
        int projeto_id FK
        int usuario_id FK
    }
    prj_linhas_base {
        int id PK
        int projeto_id FK
        int criada_por_id FK
    }
    prj_marcos {
        int id PK
        int projeto_id FK
        int atividade_id FK
    }
    prj_projetos ||--o{ prj_encerramentos : "projeto_id"
    prj_projetos ||--o{ prj_medicoes : "projeto_id"
    prj_projetos ||--o{ prj_riscos : "projeto_id"
    prj_projetos ||--o{ prj_equipe : "projeto_id"
    prj_projetos ||--o{ prj_eventos : "projeto_id"
    prj_projetos ||--o{ prj_linhas_base : "projeto_id"
    prj_projetos ||--o{ prj_marcos : "projeto_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prj_equipe.funcionario_id` → `funcionarios` (RH e folha); `prj_marcos.atividade_id` → `prj_atividades` (Projetos e obras); `prj_medicoes.atividade_id` → `prj_atividades` (Projetos e obras); `prj_projetos.centro_custo_id` → `centros_custo` (Contábil e controladoria); `prj_projetos.cliente_id` → `parceiros` (Cadastros); `prj_projetos.local_estoque_id` → `locais_estoque` (Estoque e logística).

### 3. prj_projetos e as tabelas que dependem dela

![prj_projetos e as tabelas que dependem dela](diagramas/projetos-3.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prj_projetos {
        int id PK
        int coligada_id FK
        int filial_id FK
        int cliente_id FK
        int gerente_id FK
        int centro_custo_id FK
        int local_estoque_id FK
        int criado_por FK
    }
    prj_projeto_contratos {
        int id PK
        int projeto_id FK
        int contrato_id FK
    }
    prj_projeto_empresas {
        int id PK
        int projeto_id FK
        int parceiro_id FK
    }
    prj_requisicoes {
        int id PK
        int projeto_id FK
        int atividade_id FK
        int requisicao_id FK,UK
        int criado_por FK
    }
    prj_projetos ||--o{ prj_projeto_contratos : "projeto_id"
    prj_projetos ||--o{ prj_projeto_empresas : "projeto_id"
    prj_projetos ||--o{ prj_requisicoes : "projeto_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prj_projeto_contratos.contrato_id` → `ctr_contratos` (Contratos e jurídico); `prj_projeto_empresas.parceiro_id` → `parceiros` (Cadastros); `prj_projetos.centro_custo_id` → `centros_custo` (Contábil e controladoria); `prj_projetos.cliente_id` → `parceiros` (Cadastros); `prj_projetos.local_estoque_id` → `locais_estoque` (Estoque e logística); `prj_requisicoes.atividade_id` → `prj_atividades` (Projetos e obras); `prj_requisicoes.requisicao_id` → `requisicoes` (Compras e portal do solicitante).

### 4. prj_atividades e as tabelas que dependem dela

![prj_atividades e as tabelas que dependem dela](diagramas/projetos-4.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prj_atividades {
        int id PK
        int projeto_id FK
        int pai_id FK
    }
    prj_dependencias {
        int id PK
        int atividade_id FK
        int antecessora_id FK
    }
    prj_mudanca_itens {
        int id PK
        int mudanca_id FK
        int atividade_id FK
    }
    prj_atividades |o--o{ prj_atividades : "pai_id"
    prj_atividades ||--o{ prj_dependencias : "antecessora_id"
    prj_atividades ||--o{ prj_dependencias : "atividade_id"
    prj_atividades |o--o{ prj_mudanca_itens : "atividade_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prj_atividades.projeto_id` → `prj_projetos` (Projetos e obras); `prj_mudanca_itens.mudanca_id` → `prj_mudancas` (Projetos e obras).

### 5. prj_entregas e as tabelas que dependem dela

![prj_entregas e as tabelas que dependem dela](diagramas/projetos-5.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prj_entregas {
        int id PK
        int projeto_id FK
        int atividade_id FK
        int responsavel_entrega_id FK
    }
    prj_entrega_arquivos {
        int id PK
        int entrega_id FK
        int enviado_por_id FK
    }
    prj_aceites_tecnicos {
        int id PK
        int entrega_id FK
        int arquivo_id FK
        int avaliador_id FK
    }
    prj_entrega_checkpoints {
        int id PK
        int entrega_id FK
    }
    prj_entrega_ressalvas {
        int id PK
        int entrega_id FK
        int responsavel_id FK
        int chamado_id FK
    }
    prj_entrega_revisoes {
        int id PK
        int entrega_origem_id FK
        int entrega_nova_id FK,UK
        int mudanca_id FK
        int criada_por_id FK
    }
    prj_entregas ||--o{ prj_entrega_arquivos : "entrega_id"
    prj_entrega_arquivos |o--o{ prj_aceites_tecnicos : "arquivo_id"
    prj_entregas ||--o{ prj_aceites_tecnicos : "entrega_id"
    prj_entregas ||--o{ prj_entrega_checkpoints : "entrega_id"
    prj_entregas ||--o{ prj_entrega_ressalvas : "entrega_id"
    prj_entregas ||--o{ prj_entrega_revisoes : "entrega_nova_id"
    prj_entregas ||--o{ prj_entrega_revisoes : "entrega_origem_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prj_entrega_ressalvas.chamado_id` → `srv_chamados` (Comercial, CRM e serviços); `prj_entrega_revisoes.mudanca_id` → `prj_mudancas` (Projetos e obras); `prj_entregas.atividade_id` → `prj_atividades` (Projetos e obras); `prj_entregas.projeto_id` → `prj_projetos` (Projetos e obras).

### 6. prj_alocacoes e as tabelas que dependem dela

![prj_alocacoes e as tabelas que dependem dela](diagramas/projetos-6.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prj_alocacoes {
        int id PK
        int projeto_id FK
        int atividade_id FK
        int funcionario_id FK
    }
    prj_alocacao_semanas {
        int id PK
        int alocacao_id FK
        int centro_custo_id FK
    }
    prj_alocacoes ||--o{ prj_alocacao_semanas : "alocacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prj_alocacao_semanas.centro_custo_id` → `centros_custo` (Contábil e controladoria); `prj_alocacoes.atividade_id` → `prj_atividades` (Projetos e obras); `prj_alocacoes.funcionario_id` → `funcionarios` (RH e folha); `prj_alocacoes.projeto_id` → `prj_projetos` (Projetos e obras).

### 7. prj_apontamentos e as tabelas que dependem dela

![prj_apontamentos e as tabelas que dependem dela](diagramas/projetos-7.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prj_apontamentos {
        int id PK
        int projeto_id FK
        int atividade_id FK
        int funcionario_id FK
        int aprovador_id FK
        int criado_por FK
    }
    prj_apontamento_eventos {
        int id PK
        int apontamento_id FK
        int conta_custo_id FK
    }
    prj_apontamentos ||--o{ prj_apontamento_eventos : "apontamento_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prj_apontamento_eventos.conta_custo_id` → `plano_contas` (Contábil e controladoria); `prj_apontamentos.atividade_id` → `prj_atividades` (Projetos e obras); `prj_apontamentos.funcionario_id` → `funcionarios` (RH e folha); `prj_apontamentos.projeto_id` → `prj_projetos` (Projetos e obras).

### 8. prj_consumos e as tabelas que dependem dela

![prj_consumos e as tabelas que dependem dela](diagramas/projetos-8.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prj_consumos {
        int id PK
        int projeto_id FK
        int atividade_id FK
        int local_id FK
        int criado_por FK
    }
    prj_consumo_linhas {
        int id PK
        int consumo_id FK
        int produto_id FK
    }
    prj_consumos ||--o{ prj_consumo_linhas : "consumo_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prj_consumo_linhas.produto_id` → `produtos` (Cadastros); `prj_consumos.atividade_id` → `prj_atividades` (Projetos e obras); `prj_consumos.local_id` → `locais_estoque` (Estoque e logística); `prj_consumos.projeto_id` → `prj_projetos` (Projetos e obras).

### 9. prj_despesas e as tabelas que dependem dela

![prj_despesas e as tabelas que dependem dela](diagramas/projetos-9.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prj_despesas {
        int id PK
        int projeto_id FK
        int atividade_id FK
        int fornecedor_id FK
        int aprovador_id FK
        int criado_por FK
    }
    prj_despesa_itens {
        int id PK
        int despesa_id FK
    }
    prj_despesas ||--o{ prj_despesa_itens : "despesa_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prj_despesas.atividade_id` → `prj_atividades` (Projetos e obras); `prj_despesas.fornecedor_id` → `parceiros` (Cadastros); `prj_despesas.projeto_id` → `prj_projetos` (Projetos e obras).

### 10. prj_encerramentos e as tabelas que dependem dela

![prj_encerramentos e as tabelas que dependem dela](diagramas/projetos-10.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prj_encerramentos {
        int id PK
        int projeto_id FK,UK
        int aprovador_id FK
        int criado_por FK
    }
    prj_licoes {
        int id PK
        int encerramento_id FK
    }
    prj_encerramentos ||--o{ prj_licoes : "encerramento_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prj_encerramentos.projeto_id` → `prj_projetos` (Projetos e obras).

### 11. prj_medicoes e as tabelas que dependem dela

![prj_medicoes e as tabelas que dependem dela](diagramas/projetos-11.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prj_medicoes {
        int id PK
        int projeto_id FK
        int atividade_id FK
        int fiscal_responsavel_id FK
        int aprovador_id FK
        int criado_por FK
    }
    prj_medicao_itens {
        int id PK
        int medicao_id FK
    }
    prj_medicoes ||--o{ prj_medicao_itens : "medicao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prj_medicoes.atividade_id` → `prj_atividades` (Projetos e obras); `prj_medicoes.projeto_id` → `prj_projetos` (Projetos e obras).

### 12. prj_riscos e as tabelas que dependem dela

![prj_riscos e as tabelas que dependem dela](diagramas/projetos-12.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prj_riscos {
        int id PK
        int projeto_id FK
        int responsavel_id FK
    }
    prj_risco_planos {
        int id PK
        int risco_id FK
        int responsavel_id FK
    }
    prj_riscos ||--o{ prj_risco_planos : "risco_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prj_riscos.projeto_id` → `prj_projetos` (Projetos e obras).

### 13. Tabelas sem ligação direta entre si: prj_importacoes, prj_parametros

![Tabelas sem ligação direta entre si: prj_importacoes, prj_parametros](diagramas/projetos-13.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    prj_importacoes {
        int id PK
        int coligada_id FK
        int usuario_id FK
    }
    prj_parametros {
        int coligada_id PK,FK
        int conta_custo_id FK
        int conta_mao_obra_id FK
        int conta_estoque_id FK
        int conta_fornecedores_id FK
        int conta_clientes_id FK
        int conta_receita_id FK
        int natureza_receber_id FK
        int natureza_pagar_id FK
    }
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `prj_parametros.conta_clientes_id` → `plano_contas` (Contábil e controladoria); `prj_parametros.conta_custo_id` → `plano_contas` (Contábil e controladoria); `prj_parametros.conta_estoque_id` → `plano_contas` (Contábil e controladoria); `prj_parametros.conta_fornecedores_id` → `plano_contas` (Contábil e controladoria); `prj_parametros.conta_mao_obra_id` → `plano_contas` (Contábil e controladoria); `prj_parametros.conta_receita_id` → `plano_contas` (Contábil e controladoria); `prj_parametros.natureza_pagar_id` → `naturezas_financeiras` (Cadastros); `prj_parametros.natureza_receber_id` → `naturezas_financeiras` (Cadastros).

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `prj_alocacao_semanas` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `prj_alocacoes` | `funcionario_id` | `funcionarios` | RH e folha |
| `prj_apontamento_eventos` | `conta_custo_id` | `plano_contas` | Contábil e controladoria |
| `prj_apontamentos` | `funcionario_id` | `funcionarios` | RH e folha |
| `prj_consumo_linhas` | `produto_id` | `produtos` | Cadastros |
| `prj_consumos` | `local_id` | `locais_estoque` | Estoque e logística |
| `prj_despesas` | `fornecedor_id` | `parceiros` | Cadastros |
| `prj_entrega_ressalvas` | `chamado_id` | `srv_chamados` | Comercial, CRM e serviços |
| `prj_equipe` | `funcionario_id` | `funcionarios` | RH e folha |
| `prj_parametros` | `conta_clientes_id` | `plano_contas` | Contábil e controladoria |
| `prj_parametros` | `conta_custo_id` | `plano_contas` | Contábil e controladoria |
| `prj_parametros` | `conta_estoque_id` | `plano_contas` | Contábil e controladoria |
| `prj_parametros` | `conta_fornecedores_id` | `plano_contas` | Contábil e controladoria |
| `prj_parametros` | `conta_mao_obra_id` | `plano_contas` | Contábil e controladoria |
| `prj_parametros` | `conta_receita_id` | `plano_contas` | Contábil e controladoria |
| `prj_parametros` | `natureza_pagar_id` | `naturezas_financeiras` | Cadastros |
| `prj_parametros` | `natureza_receber_id` | `naturezas_financeiras` | Cadastros |
| `prj_projeto_contratos` | `contrato_id` | `ctr_contratos` | Contratos e jurídico |
| `prj_projeto_empresas` | `parceiro_id` | `parceiros` | Cadastros |
| `prj_projetos` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `prj_projetos` | `cliente_id` | `parceiros` | Cadastros |
| `prj_projetos` | `local_estoque_id` | `locais_estoque` | Estoque e logística |
| `prj_requisicoes` | `requisicao_id` | `requisicoes` | Compras e portal do solicitante |
| `prd_ordens` | `projeto_id` | `prj_projetos` | Produção e MRP (entra) |
| `rh_requisitos_competencia` | `projeto_id` | `prj_projetos` | RH e folha (entra) |

## Dicionário das tabelas

### prj_aceites_tecnicos

Prj aceites tecnicos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `entrega_id` | INTEGER | sim | FK → `prj_entregas.id` · índice |  | Entrega → prj_entregas.id |
| `arquivo_id` | INTEGER | não | FK → `prj_entrega_arquivos.id` |  | Arquivo → prj_entrega_arquivos.id |
| `sha256` | VARCHAR(64) | não |  |  | Sha256 |
| `resultado` | VARCHAR(10) | sim |  |  | Resultado. APROVADO / REPROVADO |
| `parecer` | TEXT | sim |  |  | Parecer |
| `avaliador_id` | INTEGER | sim | FK → `usuarios.id` |  | Avaliador → usuarios.id |
| `data` | DATETIME | sim |  |  | Data |

### prj_alocacao_semanas

Prj alocacao semanas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `alocacao_id` | INTEGER | sim | FK → `prj_alocacoes.id` · índice |  | Alocacao → prj_alocacoes.id |
| `semana` | DATE | sim |  |  | Semana. segunda-feira da semana |
| `horas` | NUMERIC(7, 2) | sim |  |  | Horas |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |

### prj_alocacoes

Prj alocacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `prj_projetos.id` · índice |  | Projeto → prj_projetos.id |
| `atividade_id` | INTEGER | não | FK → `prj_atividades.id` |  | Atividade → prj_atividades.id |
| `papel` | VARCHAR(60) | sim |  |  | Papel |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `horas_previstas` | NUMERIC(15, 2) | sim |  |  | Horas previstas |
| `taxa_custo` | NUMERIC(15, 2) | sim |  | 0 | Taxa custo |
| `status` | VARCHAR(10) | sim |  | RASCUNHO | Situação. RASCUNHO / CONFIRMADA / ENCERRADA / CANCELADA |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prj_apontamento_eventos

Prj apontamento eventos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `apontamento_id` | INTEGER | sim | FK → `prj_apontamentos.id` · índice |  | Apontamento → prj_apontamentos.id |
| `horas` | NUMERIC(7, 2) | sim |  |  | Horas |
| `descricao` | VARCHAR(255) | sim |  |  | Descrição |
| `conta_custo_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta custo → plano_contas.id |

### prj_apontamentos

Prj apontamentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `prj_projetos.id` · índice |  | Projeto → prj_projetos.id |
| `numero` | INTEGER | sim |  |  | Número |
| `atividade_id` | INTEGER | sim | FK → `prj_atividades.id` |  | Atividade → prj_atividades.id |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `data_trabalho` | DATE | sim |  |  | Data trabalho |
| `horas_efetivas` | NUMERIC(7, 2) | sim |  |  | Horas efetivas |
| `tipo_apontamento` | VARCHAR(12) | sim |  | NORMAL | Tipo apontamento. NORMAL / EXTRA / DESLOCAMENTO / RETRABALHO |
| `atividade_executada` | VARCHAR(255) | sim |  |  | Atividade executada |
| `taxa_aprovada` | NUMERIC(15, 2) | sim |  | 0 | Taxa aprovada |
| `valor` | NUMERIC(15, 2) | sim |  | 0 | Valor |
| `status` | VARCHAR(10) | sim |  | RASCUNHO | Situação. RASCUNHO / ENVIADO / APROVADO / REPROVADO / ESTORNADO |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `contabilizado` | BOOLEAN | sim |  | False | Contabilizado |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_por` | INTEGER | não | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prj_atividades

Item da EAP; com datas, vira tarefa do cronograma.

Únicas em conjunto: (projeto_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `prj_projetos.id` · índice |  | Projeto → prj_projetos.id |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `pai_id` | INTEGER | não | FK → `prj_atividades.id` |  | Pai → prj_atividades.id |
| `descricao` | TEXT | sim |  |  | Descrição |
| `marco` | BOOLEAN | sim |  | False | Marco |
| `entregavel` | VARCHAR(150) | sim |  |  | Entregavel |
| `esforco_previsto` | NUMERIC(15, 2) | sim |  | 0 | Esforco previsto. horas |
| `custo_previsto` | NUMERIC(15, 2) | sim |  | 0 | Custo previsto |
| `inicio_previsto` | DATE | não |  |  | Início previsto |
| `fim_previsto` | DATE | não |  |  | Fim previsto |
| `inicio_real` | DATE | não |  |  | Início real |
| `fim_real` | DATE | não |  |  | Fim real |
| `percentual_concluido` | NUMERIC(5, 2) | sim |  | 0 | Percentual concluido |
| `status` | VARCHAR(12) | sim |  | PLANEJADA | Situação. PLANEJADA / EM_EXECUCAO / CONCLUIDA / CANCELADA |
| `origem_tipo` | VARCHAR(30) | não | · índice |  | Origem tipo. ex.: ORDEM_COMPRA, ORDEM_SERVICO |
| `origem_id` | INTEGER | não | · índice |  | Origem |
| `previsao_estimada` | BOOLEAN | sim |  | False | Previsão estimada. data movida por evento, ainda não confirmada |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prj_consumo_linhas

Prj consumo linhas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `consumo_id` | INTEGER | sim | FK → `prj_consumos.id` · índice |  | Consumo → prj_consumos.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `lote_id` | INTEGER | não |  |  | Lote |
| `custo_unitario` | NUMERIC(15, 4) | sim |  | 0 | Custo unitário |
| `valor` | NUMERIC(15, 2) | sim |  | 0 | Valor |

### prj_consumos

Prj consumos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `prj_projetos.id` · índice |  | Projeto → prj_projetos.id |
| `numero` | INTEGER | sim |  |  | Número |
| `atividade_id` | INTEGER | não | FK → `prj_atividades.id` |  | Atividade → prj_atividades.id |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `data` | DATE | sim |  |  | Data |
| `responsavel` | VARCHAR(120) | sim |  |  | Responsável |
| `valor_total` | NUMERIC(15, 2) | sim |  | 0 | Valor total |
| `status` | VARCHAR(10) | sim |  | RASCUNHO | Situação. RASCUNHO / BAIXADO / ESTORNADO / CANCELADO |
| `contabilizado` | BOOLEAN | sim |  | False | Contabilizado |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_por` | INTEGER | não | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prj_dependencias

Prj dependencias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `atividade_id` | INTEGER | sim | FK → `prj_atividades.id` · índice |  | Atividade → prj_atividades.id |
| `antecessora_id` | INTEGER | sim | FK → `prj_atividades.id` |  | Antecessora → prj_atividades.id |
| `tipo` | VARCHAR(2) | sim |  | FS | Tipo. FS / SS / FF / SF |
| `defasagem_dias` | INTEGER | sim |  | 0 | Defasagem dias |

### prj_despesa_itens

Prj despesa itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `despesa_id` | INTEGER | sim | FK → `prj_despesas.id` · índice |  | Despesa → prj_despesas.id |
| `documento` | VARCHAR(60) | sim |  |  | Documento |
| `tipo` | VARCHAR(12) | sim |  |  | Tipo |
| `descricao` | VARCHAR(200) | não |  |  | Descrição |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `status` | VARCHAR(12) | sim |  | PREVISTO | Situação. PREVISTO / COMPROMETIDO / INCORRIDO / CANCELADO |

### prj_despesas

Prj despesas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `prj_projetos.id` · índice |  | Projeto → prj_projetos.id |
| `numero` | INTEGER | sim |  |  | Número |
| `atividade_id` | INTEGER | não | FK → `prj_atividades.id` |  | Atividade → prj_atividades.id |
| `origem` | VARCHAR(80) | sim |  |  | Origem. solicitação/lançamento de origem |
| `categoria` | VARCHAR(12) | sim |  |  | Categoria. MATERIAL / SERVICO / VIAGEM / EQUIPAMENTO / TERCEIROS / OUTROS |
| `fornecedor_id` | INTEGER | não | FK → `parceiros.id` |  | Fornecedor (parceiros.id) |
| `documento_fiscal` | VARCHAR(60) | não |  |  | Documento fiscal |
| `data_competencia` | DATE | sim |  |  | Data competencia |
| `vencimento` | DATE | não |  |  | Vencimento |
| `valor_total` | NUMERIC(15, 2) | sim |  | 0 | Valor total |
| `status` | VARCHAR(10) | sim |  | RASCUNHO | Situação. RASCUNHO / APROVADA / LANCADA / CANCELADA |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `titulo_id` | INTEGER | não |  |  | Título (titulos.id) |
| `contabilizado` | BOOLEAN | sim |  | False | Contabilizado |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_por` | INTEGER | não | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prj_encerramentos

Prj encerramentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK UK → `prj_projetos.id` |  | Projeto → prj_projetos.id |
| `receitas_finais` | NUMERIC(15, 2) | sim |  | 0 | Receitas finais |
| `custos_finais` | NUMERIC(15, 2) | sim |  | 0 | Custos finais |
| `margem` | NUMERIC(15, 2) | sim |  | 0 | Margem |
| `pendencias` | TEXT | sim |  |  | Pendencias |
| `termo_encerramento` | VARCHAR(255) | sim |  |  | Termo encerramento |
| `data_encerramento` | DATE | sim |  |  | Data encerramento |
| `resultados_entregues` | TEXT | sim |  |  | Resultados entregues |
| `aprovador_id` | INTEGER | sim | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `status` | VARCHAR(12) | sim |  | RASCUNHO | Situação. RASCUNHO / EM_APROVACAO / APROVADO / REPROVADO |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_por` | INTEGER | não | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prj_entrega_arquivos

Prj entrega arquivos

Únicas em conjunto: (entrega_id, versao_arquivo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `entrega_id` | INTEGER | sim | FK → `prj_entregas.id` · índice |  | Entrega → prj_entregas.id |
| `versao_arquivo` | INTEGER | sim |  |  | Versão arquivo |
| `nome` | VARCHAR(200) | sim |  |  | Nome |
| `tipo` | VARCHAR(100) | sim |  |  | Tipo |
| `tamanho` | INTEGER | sim |  |  | Tamanho |
| `sha256` | VARCHAR(64) | sim |  |  | Sha256 |
| `conteudo` | BLOB | sim |  |  | Conteudo |
| `enviado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Enviado por → usuarios.id |
| `enviado_em` | DATETIME | sim |  |  | Enviado em |

### prj_entrega_checkpoints

Prj entrega checkpoints

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `entrega_id` | INTEGER | sim | FK → `prj_entregas.id` · índice |  | Entrega → prj_entregas.id |
| `criterio` | VARCHAR(200) | sim |  |  | Criterio |
| `evidencia` | VARCHAR(255) | sim |  |  | Evidencia |
| `resultado` | VARCHAR(12) | sim |  | PENDENTE | Resultado. PENDENTE / CONFORME / NAO_CONFORME |

### prj_entrega_ressalvas

Prj entrega ressalvas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `entrega_id` | INTEGER | sim | FK → `prj_entregas.id` · índice |  | Entrega → prj_entregas.id |
| `descricao` | VARCHAR(255) | sim |  |  | Descrição |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `prazo` | DATE | sim |  |  | Prazo |
| `estado` | VARCHAR(12) | sim |  | ABERTA | Situação no fluxo. ABERTA / RESOLVIDA / TRANSFERIDA |
| `chamado_id` | INTEGER | não | FK → `srv_chamados.id` · índice |  | Chamado → srv_chamados.id. destino no pós-venda |
| `resolvida_em` | DATE | não |  |  | Resolvida em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prj_entrega_revisoes

Elo entre a entrega aceita e a nova revisão aberta por mudança aprovada.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `entrega_origem_id` | INTEGER | sim | FK → `prj_entregas.id` · índice |  | Entrega origem → prj_entregas.id |
| `entrega_nova_id` | INTEGER | sim | FK UK → `prj_entregas.id` |  | Entrega nova → prj_entregas.id |
| `mudanca_id` | INTEGER | sim | FK → `prj_mudancas.id` |  | Mudanca → prj_mudancas.id |
| `criada_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Criada por → usuarios.id |
| `criada_em` | DATETIME | sim |  |  | Criada em |

### prj_entregas

Prj entregas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `prj_projetos.id` · índice |  | Projeto → prj_projetos.id |
| `numero` | INTEGER | sim |  |  | Número |
| `atividade_id` | INTEGER | não | FK → `prj_atividades.id` |  | Atividade → prj_atividades.id |
| `entregavel` | VARCHAR(150) | sim |  |  | Entregavel |
| `versao` | VARCHAR(20) | sim |  |  | Versão |
| `data_entrega` | DATE | sim |  |  | Data entrega |
| `responsavel_entrega_id` | INTEGER | sim | FK → `usuarios.id` |  | Responsável entrega → usuarios.id |
| `aceitador` | VARCHAR(120) | sim |  |  | Aceitador |
| `criterio_aceite` | VARCHAR(255) | sim |  |  | Criterio aceite |
| `termo_assinado` | VARCHAR(255) | não |  |  | Termo assinado |
| `pendencias` | TEXT | não |  |  | Pendencias |
| `status` | VARCHAR(20) | sim |  | RASCUNHO | Situação |
| `data_aceite` | DATE | não |  |  | Data aceite. RASCUNHO / ENTREGUE / ACEITA / ACEITA_COM_RESSALVA / RECUSADA / CANCELADA |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prj_equipe

Prj equipe

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `prj_projetos.id` · índice |  | Projeto → prj_projetos.id |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` |  | Funcionário → funcionarios.id |
| `funcao` | VARCHAR(60) | sim |  |  | Funcao |
| `dedicacao_percentual` | NUMERIC(5, 2) | sim |  | 100 | Dedicacao percentual |
| `inicio` | DATE | sim |  |  | Início |
| `fim` | DATE | não |  |  | Fim |

### prj_eventos

Trilha dos documentos do projeto (linha do tempo).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `prj_projetos.id` · índice |  | Projeto → prj_projetos.id |
| `documento_tipo` | VARCHAR(20) | sim |  |  | Documento tipo |
| `documento_id` | INTEGER | sim |  |  | Documento |
| `acao` | VARCHAR(40) | sim |  |  | Acao |
| `descricao` | VARCHAR(500) | sim |  |  | Descrição |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `data_hora` | DATETIME | sim | · índice |  | Data hora |

### prj_importacoes

Registro de cada carga de projetos/atividades (simulação ou execução) com o resultado por linha.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `entidade` | VARCHAR(12) | sim |  |  | Entidade. PROJETOS / ATIVIDADES |
| `arquivo` | VARCHAR(120) | sim |  |  | Arquivo |
| `simulacao` | BOOLEAN | sim |  | True | Simulacao |
| `linhas` | INTEGER | sim |  | 0 | Linhas |
| `criadas` | INTEGER | sim |  | 0 | Criadas |
| `rejeitadas` | INTEGER | sim |  | 0 | Rejeitadas |
| `resultado` | TEXT | sim |  | [] | Resultado |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `data_hora` | DATETIME | sim | · índice |  | Data hora |

### prj_licoes

Prj licoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `encerramento_id` | INTEGER | sim | FK → `prj_encerramentos.id` · índice |  | Encerramento → prj_encerramentos.id |
| `tema` | VARCHAR(120) | sim |  |  | Tema |
| `ocorrencia` | TEXT | sim |  |  | Ocorrencia |
| `acao_futura` | TEXT | sim |  |  | Acao futura |

### prj_linhas_base

Prj linhas base

Únicas em conjunto: (projeto_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `prj_projetos.id` · índice |  | Projeto → prj_projetos.id |
| `numero` | INTEGER | sim |  |  | Número |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `motivo` | TEXT | sim |  |  | Motivo |
| `atividades` | JSON | sim |  | list | Atividades. [{id, codigo, inicio, fim, custo, esforco}] |
| `orcamento` | VARCHAR(30) | não |  |  | Orçamento |
| `fim_previsto` | DATE | não |  |  | Fim previsto |
| `criada_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Criada por → usuarios.id |
| `criada_em` | DATETIME | sim |  |  | Criada em |

### prj_marcos

Prj marcos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `prj_projetos.id` · índice |  | Projeto → prj_projetos.id |
| `atividade_id` | INTEGER | não | FK → `prj_atividades.id` |  | Atividade → prj_atividades.id |
| `descricao` | TEXT | sim |  |  | Descrição |
| `data_alvo` | DATE | sim |  |  | Data alvo |
| `criterio_aceite` | VARCHAR(255) | sim |  |  | Criterio aceite |
| `status` | VARCHAR(10) | sim |  | PENDENTE | Situação. PENDENTE / ATINGIDO / CANCELADO |
| `data_atingido` | DATE | não |  |  | Data atingido |
| `evidencia` | VARCHAR(255) | não |  |  | Evidencia |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prj_medicao_itens

Prj medicao itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `medicao_id` | INTEGER | sim | FK → `prj_medicoes.id` · índice |  | Medicao → prj_medicoes.id |
| `servico` | VARCHAR(120) | sim |  |  | Serviço |
| `unidade` | VARCHAR(6) | sim |  | UN | Unidade |
| `qtd_contratada` | NUMERIC(15, 4) | sim |  |  | Qtd contratada |
| `qtd_medida` | NUMERIC(15, 4) | sim |  |  | Qtd medida |
| `preco_unitario` | NUMERIC(15, 4) | sim |  |  | Preço unitário |
| `valor` | NUMERIC(15, 2) | sim |  | 0 | Valor |

### prj_medicoes

Prj medicoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `prj_projetos.id` · índice |  | Projeto → prj_projetos.id |
| `numero` | INTEGER | sim |  |  | Número |
| `contrato_id` | INTEGER | não |  |  | Contrato. contrato do módulo contratos (referência opcional) |
| `atividade_id` | INTEGER | não | FK → `prj_atividades.id` |  | Atividade → prj_atividades.id. etapa |
| `periodo_inicio` | DATE | sim |  |  | Período início |
| `periodo_fim` | DATE | sim |  |  | Período fim |
| `percentual_fisico_medido` | NUMERIC(5, 2) | sim |  |  | Percentual fisico medido. acumulado da obra |
| `quantidade_medida` | NUMERIC(15, 4) | sim |  | 0 | Quantidade medida |
| `unidade` | VARCHAR(6) | sim |  | UN | Unidade |
| `preco_unitario` | NUMERIC(15, 4) | sim |  | 0 | Preço unitário |
| `valor_medicao` | NUMERIC(15, 2) | sim |  | 0 | Valor medicao |
| `evidencia` | VARCHAR(255) | não |  |  | Evidencia |
| `fiscal_responsavel_id` | INTEGER | sim | FK → `usuarios.id` |  | Fiscal responsável → usuarios.id |
| `status` | VARCHAR(12) | sim |  | RASCUNHO | Situação |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id. RASCUNHO / EM_APROVACAO / APROVADA / REPROVADA / FATURADA / CANCELADA |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `vencimento` | DATE | não |  |  | Vencimento |
| `titulo_id` | INTEGER | não |  |  | Título (titulos.id) |
| `contabilizado` | BOOLEAN | sim |  | False | Contabilizado |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_por` | INTEGER | não | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prj_mudanca_itens

Prj mudanca itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `mudanca_id` | INTEGER | sim | FK → `prj_mudancas.id` · índice |  | Mudanca → prj_mudancas.id |
| `entregavel` | VARCHAR(150) | sim |  |  | Entregavel |
| `atividade_id` | INTEGER | não | FK → `prj_atividades.id` |  | Atividade → prj_atividades.id |
| `custo_delta` | NUMERIC(15, 2) | sim |  |  | Custo delta |
| `prazo_delta` | INTEGER | sim |  | 0 | Prazo delta |

### prj_mudancas

Prj mudancas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `prj_projetos.id` · índice |  | Projeto → prj_projetos.id |
| `numero` | INTEGER | sim |  |  | Número |
| `solicitante` | VARCHAR(120) | sim |  |  | Solicitante |
| `descricao` | TEXT | sim |  |  | Descrição |
| `justificativa` | TEXT | sim |  |  | Justificativa |
| `risco` | VARCHAR(255) | não |  |  | Risco |
| `aprovacao_patrocinador` | VARCHAR(120) | não |  |  | Aprovação patrocinador |
| `impacto_custo` | NUMERIC(15, 2) | sim |  | 0 | Impacto custo |
| `impacto_prazo` | INTEGER | sim |  | 0 | Impacto prazo. dias |
| `orcamento_anterior` | NUMERIC(15, 2) | não |  |  | Orçamento anterior |
| `fim_anterior` | DATE | não |  |  | Fim anterior |
| `status` | VARCHAR(10) | sim |  | RASCUNHO | Situação. RASCUNHO / EM_ANALISE / APROVADA / REPROVADA / CANCELADA |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_por` | INTEGER | não | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prj_parametros

Parâmetros por coligada:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `coligada_id` | INTEGER | sim | PK FK → `coligadas.id` |  | Empresa (coligadas.id) |
| `conta_custo_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta custo → plano_contas.id. custo de obras/projetos (D) |
| `conta_mao_obra_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta mao obra → plano_contas.id. mão de obra apropriada (C) |
| `conta_estoque_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta estoque → plano_contas.id. estoque consumido (C) |
| `conta_fornecedores_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta fornecedores → plano_contas.id. despesa (C) |
| `conta_clientes_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta clientes → plano_contas.id. medição faturada (D) |
| `conta_receita_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta receita → plano_contas.id. receita de obras (C) |
| `natureza_receber_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza receber → naturezas_financeiras.id |
| `natureza_pagar_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza pagar → naturezas_financeiras.id |
| `prazo_faturamento_dias` | INTEGER | sim |  | 30 | Prazo faturamento dias |
| `capacidade_semanal_horas` | NUMERIC(7, 2) | sim |  | 44 | Capacidade semanal horas |
| `limite_risco_alto` | INTEGER | sim |  | 15 | Limite risco alto. exposição (probabilidade × impacto) a partir da qual é alto |
| `taxa_hora_padrao` | NUMERIC(15, 2) | sim |  | 0 | Taxa hora padrao |
| `permite_estouro_orcamento` | BOOLEAN | sim |  | False | Permite estouro orçamento |

### prj_projeto_contratos

Prj projeto contratos

Únicas em conjunto: (projeto_id, contrato_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `prj_projetos.id` · índice |  | Projeto → prj_projetos.id |
| `contrato_id` | INTEGER | sim | FK → `ctr_contratos.id` |  | Contrato → ctr_contratos.id |
| `papel` | VARCHAR(14) | sim |  |  | Papel. PRINCIPAL / ADITIVO / FORNECIMENTO / SUBCONTRATO |
| `observacao` | VARCHAR(255) | não |  |  | Observação |

### prj_projeto_empresas

Prj projeto empresas

Únicas em conjunto: (projeto_id, parceiro_id, papel)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `prj_projetos.id` · índice |  | Projeto → prj_projetos.id |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `papel` | VARCHAR(14) | sim |  |  | Papel. CONTRATANTE / EXECUTORA / PARCEIRA / FISCALIZADORA |
| `inicio` | DATE | sim |  |  | Início |
| `fim` | DATE | não |  |  | Fim |

### prj_projetos

Prj projetos

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `nome` | VARCHAR(150) | sim |  |  | Nome |
| `tipo_projeto` | VARCHAR(12) | sim |  |  | Tipo projeto. OBRA / IMPLANTACAO / SERVICO / INTERNO / PD |
| `cliente_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente (parceiros.id) |
| `area_solicitante` | VARCHAR(80) | não |  |  | Area solicitante |
| `patrocinador` | VARCHAR(120) | sim |  |  | Patrocinador |
| `gerente_id` | INTEGER | sim | FK → `usuarios.id` |  | Gerente → usuarios.id |
| `objetivo` | TEXT | sim |  |  | Objetivo |
| `data_inicio` | DATE | sim |  |  | Data início |
| `fim_previsto` | DATE | sim |  |  | Fim previsto |
| `local_execucao` | VARCHAR(200) | não |  |  | Local execucao |
| `orcamento` | NUMERIC(15, 2) | sim |  |  | Orçamento |
| `orcamento_original` | NUMERIC(15, 2) | sim |  | 0 | Orçamento original. linha de base no início |
| `fim_previsto_original` | DATE | não |  |  | Fim previsto original |
| `valor_contratado` | NUMERIC(15, 2) | sim |  | 0 | Valor contratado. receita prevista |
| `prioridade` | VARCHAR(8) | sim |  | MEDIA | Prioridade. BAIXA / MEDIA / ALTA / CRITICA |
| `moeda` | VARCHAR(3) | sim |  | BRL | Moeda |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `centro_resultado` | VARCHAR(60) | não |  |  | Centro resultado |
| `contrato_id` | INTEGER | não |  |  | Contrato. referência opcional ao contrato do módulo contratos (sem FK) |
| `local_estoque_id` | INTEGER | não | FK → `locais_estoque.id` |  | Local estoque → locais_estoque.id. almoxarifado da obra |
| `status` | VARCHAR(12) | sim | · índice | PLANEJAMENTO | Situação |
| `data_inicio_real` | DATE | não |  |  | Data início real. PLANEJAMENTO / EM_ANDAMENTO / SUSPENSO / ENCERRADO / CANCELADO |
| `data_encerramento` | DATE | não |  |  | Data encerramento |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_por` | INTEGER | não | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### prj_requisicoes

Vínculo da requisição de compra (módulo compras) com o projeto e a atividade.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `prj_projetos.id` · índice |  | Projeto → prj_projetos.id |
| `atividade_id` | INTEGER | não | FK → `prj_atividades.id` |  | Atividade → prj_atividades.id |
| `requisicao_id` | INTEGER | sim | FK UK → `requisicoes.id` |  | Requisição → requisicoes.id |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |
| `criado_por` | INTEGER | não | FK → `usuarios.id` |  | Criado por → usuarios.id |

### prj_risco_planos

Prj risco planos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `risco_id` | INTEGER | sim | FK → `prj_riscos.id` · índice |  | Risco → prj_riscos.id |
| `acao` | VARCHAR(200) | sim |  |  | Acao |
| `responsavel_id` | INTEGER | sim | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `prazo` | DATE | sim |  |  | Prazo |
| `evidencia` | VARCHAR(255) | não |  |  | Evidencia |
| `concluido` | BOOLEAN | sim |  | False | Concluido |

### prj_riscos

Prj riscos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `prj_projetos.id` · índice |  | Projeto → prj_projetos.id |
| `numero` | INTEGER | sim |  |  | Número |
| `tipo` | VARCHAR(11) | sim |  | RISCO | Tipo. RISCO / IMPEDIMENTO |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `categoria` | VARCHAR(12) | sim |  |  | Categoria |
| `probabilidade` | INTEGER | sim |  |  | Probabilidade. 1 a 5 |
| `impacto` | INTEGER | sim |  |  | Impacto. 1 a 5 |
| `exposicao` | INTEGER | sim |  | 0 | Exposicao |
| `responsavel_id` | INTEGER | sim | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `plano_resposta` | TEXT | sim |  |  | Plano resposta |
| `prazo_acao` | DATE | sim |  |  | Prazo acao |
| `status` | VARCHAR(14) | sim |  | ABERTO | Situação. ABERTO / EM_TRATAMENTO / MITIGADO / ENCERRADO |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
