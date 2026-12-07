# Engenharia de Sistemas (TI)

25 tabelas, 363 colunas, 86 chaves estrangeiras. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#TI)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`ti_acoes_melhoria`](#ti-acoes-melhoria) | Melhoria definida na retrospectiva (acompanhada até concluir). | 8 |
| [`ti_anexos`](#ti-anexos) | Arquivo anexado a uma demanda, item ou artigo da Engenharia de Sistemas. | 11 |
| [`ti_apontamentos`](#ti-apontamentos) | Horas trabalhadas (capacidade planejada × realizada). | 8 |
| [`ti_artigos`](#ti-artigos) | Base de conhecimento: | 19 |
| [`ti_casos_teste`](#ti-casos-teste) | Caso de teste de um requisito ou item, com passos e resultado esperado. | 14 |
| [`ti_cerimonias`](#ti-cerimonias) | Cerimônia ágil registrada (planejamento, daily, revisão ou retrospectiva), com duração e anotações. | 13 |
| [`ti_comentarios`](#ti-comentarios) | Conversa na demanda ou no item. | 8 |
| [`ti_configuracao`](#ti-configuracao) | Política de capacidade (proporção do PDF), envelhecimento, WIP padrão, sprint e pós-implantação. | 13 |
| [`ti_demandas`](#ti-demandas) | Solicitação de qualquer setor: | 72 |
| [`ti_dependencias`](#ti-dependencias) | O item só começa quando o outro (de qualquer projeto da empresa) estiver pronto. | 3 |
| [`ti_epicos`](#ti-epicos) | Épico do projeto, que agrupa itens do backlog de uma mesma entrega grande. | 8 |
| [`ti_execucoes_teste`](#ti-execucoes-teste) | Execução de um caso de teste, com resultado (passou, falhou, bloqueado), quem executou e evidência. | 10 |
| [`ti_historico`](#ti-historico) | Trilha de cada mudança de etapa, com quem moveu e o comentário (os campos também vão à auditoria geral). | 9 |
| [`ti_item_requisitos`](#ti-item-requisitos) | Rastreabilidade: o item implementa o requisito. | 3 |
| [`ti_itens`](#ti-itens) | Item de trabalho (história, tarefa, subtarefa, bug, defeito, dívida técnica, estudo, incidente). | 35 |
| [`ti_iteracoes`](#ti-iteracoes) | Sprint (Scrum, até 1 mês) — meta, capacidade e resultado. | 15 |
| [`ti_membros`](#ti-membros) | Papel de cada pessoa no projeto (uma pessoa pode acumular papéis) e a capacidade semanal em horas. | 5 |
| [`ti_mudancas_escopo`](#ti-mudancas-escopo) | Mudança de escopo, prazo ou orçamento técnico do projeto, com aprovação formal. | 16 |
| [`ti_observadores`](#ti-observadores) | Quem acompanha a demanda (o solicitante de uma duplicada passa a acompanhar a original). | 3 |
| [`ti_produtos`](#ti-produtos) | Produto ou sistema mantido pelo setor (ERP, app, integração, automação), ligado ao CMDB. | 13 |
| [`ti_projetos`](#ti-projetos) | Projeto ou sistema da Engenharia de Sistemas, com método, equipe, prazo, orçamento e aprovação do gestor de TI. | 29 |
| [`ti_requisitos`](#ti-requisitos) | Requisito funcional ou não funcional de um projeto, ligado aos itens e aos testes (rastreabilidade). | 13 |
| [`ti_revisoes_codigo`](#ti-revisoes-codigo) | Revisão de código de um item, com quem revisa, se aprovou e o comentário. | 12 |
| [`ti_sla`](#ti-sla) | SLA dinâmico: primeira resposta e solução por criticidade, opcionalmente por tipo (o específico vence). | 8 |
| [`ti_tipos_demanda`](#ti-tipos-demanda) | Tipo de demanda e o fluxo que ele segue (configurável): | 15 |

## Diagrama de entidades e relacionamentos

Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário abaixo. Caixas com `externa` são tabelas de outro módulo. Linha `||--o{`: a ligação é obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

![Diagrama ER: Engenharia de Sistemas (TI)](diagramas/ti.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ti_acoes_melhoria {
        int id PK
        int cerimonia_id FK
        int responsavel_id FK
    }
    ti_anexos {
        int id PK
        int coligada_id FK
        int enviado_por_id FK
    }
    ti_apontamentos {
        int id PK
        int coligada_id FK
        int item_id FK
        int usuario_id FK
    }
    ti_artigos {
        int id PK
        int coligada_id FK
        int produto_id FK
        int problema_id FK
        int demanda_id FK
        int autor_id FK
    }
    ti_casos_teste {
        int id PK
        int projeto_id FK
        int requisito_id FK
        int item_id FK
    }
    ti_cerimonias {
        int id PK
        int coligada_id FK
        int projeto_id FK
        int iteracao_id FK
        int registrado_por_id FK
    }
    ti_comentarios {
        int id PK
        int coligada_id FK
        int usuario_id FK
    }
    ti_configuracao {
        int id PK
        int coligada_id FK,UK
    }
    ti_demandas {
        int id PK
        int coligada_id FK
        int solicitante_id FK
        int departamento_id FK
        int produto_id FK
        int classificado_por_id FK
        int gestor_aprovador_id FK
        int triador_id FK
        int pedido_aprovacao_por_id FK
        int aprovador_ti_id FK
        int duplicada_de_id FK
        int transformada_em_id FK
        int origem_id FK
        int projeto_id FK
        int incidente_id FK
    }
    ti_dependencias {
        int id PK
        int item_id FK
        int depende_de_id FK
    }
    ti_epicos {
        int id PK
        int projeto_id FK
    }
    ti_execucoes_teste {
        int id PK
        int caso_id FK
        int item_id FK
        int defeito_id FK
        int executado_por_id FK
    }
    ti_historico {
        int id PK
        int coligada_id FK
        int usuario_id FK
    }
    ti_item_requisitos {
        int id PK
        int item_id FK
        int requisito_id FK
    }
    ti_itens {
        int id PK
        int projeto_id FK
        int demanda_id FK
        int epico_id FK
        int pai_id FK
        int iteracao_id FK
        int responsavel_id FK
        int suite_teste_id FK
        int mudanca_id FK
        int release_id FK
        int aceito_por_id FK
    }
    ti_iteracoes {
        int id PK
        int projeto_id FK
    }
    ti_membros {
        int id PK
        int projeto_id FK
        int usuario_id FK
    }
    ti_mudancas_escopo {
        int id PK
        int projeto_id FK
        int solicitante_id FK
        int decidido_por_id FK
    }
    ti_observadores {
        int id PK
        int demanda_id FK
        int usuario_id FK
    }
    ti_produtos {
        int id PK
        int coligada_id FK
        int dono_id FK
        int tech_lead_id FK
        int item_configuracao_id FK
    }
    ti_projetos {
        int id PK
        int coligada_id FK
        int produto_id FK
        int patrocinador_id FK
        int responsavel_id FK
        int po_id FK
        int scrum_master_id FK
        int tech_lead_id FK
        int aprovado_por_id FK
    }
    ti_requisitos {
        int id PK
        int projeto_id FK
        int epico_id FK
        int demanda_id FK
        int aprovado_por_id FK
    }
    ti_revisoes_codigo {
        int id PK
        int item_id FK
        int autor_id FK
        int revisor_id FK
    }
    ti_sla {
        int id PK
        int coligada_id FK
    }
    ti_tipos_demanda {
        int id PK
        int coligada_id FK
    }
    adm_incidentes_ti {
        externa administracao
    }
    adm_itens_configuracao {
        externa administracao
    }
    adm_mudancas {
        externa administracao
    }
    adm_problemas {
        externa administracao
    }
    adm_releases {
        externa administracao
    }
    adm_suites_teste {
        externa administracao
    }
    coligadas {
        externa nucleo
    }
    departamentos {
        externa rh
    }
    usuarios {
        externa nucleo
    }
    ti_cerimonias ||--o{ ti_acoes_melhoria : "cerimonia_id"
    usuarios |o--o{ ti_acoes_melhoria : "responsavel_id"
    coligadas ||--o{ ti_anexos : "coligada_id"
    usuarios ||--o{ ti_anexos : "enviado_por_id"
    coligadas ||--o{ ti_apontamentos : "coligada_id"
    ti_itens |o--o{ ti_apontamentos : "item_id"
    usuarios ||--o{ ti_apontamentos : "usuario_id"
    usuarios ||--o{ ti_artigos : "autor_id"
    coligadas ||--o{ ti_artigos : "coligada_id"
    ti_demandas |o--o{ ti_artigos : "demanda_id"
    adm_problemas |o--o{ ti_artigos : "problema_id"
    ti_produtos |o--o{ ti_artigos : "produto_id"
    ti_itens |o--o{ ti_casos_teste : "item_id"
    ti_projetos ||--o{ ti_casos_teste : "projeto_id"
    ti_requisitos |o--o{ ti_casos_teste : "requisito_id"
    coligadas ||--o{ ti_cerimonias : "coligada_id"
    ti_iteracoes |o--o{ ti_cerimonias : "iteracao_id"
    ti_projetos |o--o{ ti_cerimonias : "projeto_id"
    usuarios ||--o{ ti_cerimonias : "registrado_por_id"
    coligadas ||--o{ ti_comentarios : "coligada_id"
    usuarios ||--o{ ti_comentarios : "usuario_id"
    coligadas ||--o{ ti_configuracao : "coligada_id"
    usuarios |o--o{ ti_demandas : "aprovador_ti_id"
    usuarios |o--o{ ti_demandas : "classificado_por_id"
    coligadas ||--o{ ti_demandas : "coligada_id"
    departamentos |o--o{ ti_demandas : "departamento_id"
    ti_demandas |o--o{ ti_demandas : "duplicada_de_id"
    usuarios |o--o{ ti_demandas : "gestor_aprovador_id"
    adm_incidentes_ti |o--o{ ti_demandas : "incidente_id"
    ti_demandas |o--o{ ti_demandas : "origem_id"
    usuarios |o--o{ ti_demandas : "pedido_aprovacao_por_id"
    ti_produtos |o--o{ ti_demandas : "produto_id"
    ti_projetos |o--o{ ti_demandas : "projeto_id"
    usuarios ||--o{ ti_demandas : "solicitante_id"
    ti_demandas |o--o{ ti_demandas : "transformada_em_id"
    usuarios |o--o{ ti_demandas : "triador_id"
    ti_itens ||--o{ ti_dependencias : "depende_de_id"
    ti_itens ||--o{ ti_dependencias : "item_id"
    ti_projetos ||--o{ ti_epicos : "projeto_id"
    ti_casos_teste ||--o{ ti_execucoes_teste : "caso_id"
    ti_itens |o--o{ ti_execucoes_teste : "defeito_id"
    usuarios ||--o{ ti_execucoes_teste : "executado_por_id"
    ti_itens |o--o{ ti_execucoes_teste : "item_id"
    coligadas ||--o{ ti_historico : "coligada_id"
    usuarios ||--o{ ti_historico : "usuario_id"
    ti_itens ||--o{ ti_item_requisitos : "item_id"
    ti_requisitos ||--o{ ti_item_requisitos : "requisito_id"
    usuarios |o--o{ ti_itens : "aceito_por_id"
    ti_demandas |o--o{ ti_itens : "demanda_id"
    ti_epicos |o--o{ ti_itens : "epico_id"
    ti_iteracoes |o--o{ ti_itens : "iteracao_id"
    adm_mudancas |o--o{ ti_itens : "mudanca_id"
    ti_itens |o--o{ ti_itens : "pai_id"
    ti_projetos ||--o{ ti_itens : "projeto_id"
    adm_releases |o--o{ ti_itens : "release_id"
    usuarios |o--o{ ti_itens : "responsavel_id"
    adm_suites_teste |o--o{ ti_itens : "suite_teste_id"
    ti_projetos ||--o{ ti_iteracoes : "projeto_id"
    ti_projetos ||--o{ ti_membros : "projeto_id"
    usuarios ||--o{ ti_membros : "usuario_id"
    usuarios |o--o{ ti_mudancas_escopo : "decidido_por_id"
    ti_projetos ||--o{ ti_mudancas_escopo : "projeto_id"
    usuarios ||--o{ ti_mudancas_escopo : "solicitante_id"
    ti_demandas ||--o{ ti_observadores : "demanda_id"
    usuarios ||--o{ ti_observadores : "usuario_id"
    coligadas ||--o{ ti_produtos : "coligada_id"
    usuarios |o--o{ ti_produtos : "dono_id"
    adm_itens_configuracao |o--o{ ti_produtos : "item_configuracao_id"
    usuarios |o--o{ ti_produtos : "tech_lead_id"
    usuarios |o--o{ ti_projetos : "aprovado_por_id"
    coligadas ||--o{ ti_projetos : "coligada_id"
    usuarios |o--o{ ti_projetos : "patrocinador_id"
    usuarios |o--o{ ti_projetos : "po_id"
    ti_produtos |o--o{ ti_projetos : "produto_id"
    usuarios |o--o{ ti_projetos : "responsavel_id"
    usuarios |o--o{ ti_projetos : "scrum_master_id"
    usuarios |o--o{ ti_projetos : "tech_lead_id"
    usuarios |o--o{ ti_requisitos : "aprovado_por_id"
    ti_demandas |o--o{ ti_requisitos : "demanda_id"
    ti_epicos |o--o{ ti_requisitos : "epico_id"
    ti_projetos ||--o{ ti_requisitos : "projeto_id"
    usuarios ||--o{ ti_revisoes_codigo : "autor_id"
    ti_itens ||--o{ ti_revisoes_codigo : "item_id"
    usuarios |o--o{ ti_revisoes_codigo : "revisor_id"
    coligadas ||--o{ ti_sla : "coligada_id"
    coligadas ||--o{ ti_tipos_demanda : "coligada_id"
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `ti_acoes_melhoria` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `ti_anexos` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ti_anexos` | `enviado_por_id` | `usuarios` | Empresas e filiais |
| `ti_apontamentos` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ti_apontamentos` | `usuario_id` | `usuarios` | Empresas e filiais |
| `ti_artigos` | `autor_id` | `usuarios` | Empresas e filiais |
| `ti_artigos` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ti_artigos` | `problema_id` | `adm_problemas` | Administração técnica |
| `ti_cerimonias` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ti_cerimonias` | `registrado_por_id` | `usuarios` | Empresas e filiais |
| `ti_comentarios` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ti_comentarios` | `usuario_id` | `usuarios` | Empresas e filiais |
| `ti_configuracao` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ti_demandas` | `aprovador_ti_id` | `usuarios` | Empresas e filiais |
| `ti_demandas` | `classificado_por_id` | `usuarios` | Empresas e filiais |
| `ti_demandas` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ti_demandas` | `departamento_id` | `departamentos` | RH e folha |
| `ti_demandas` | `gestor_aprovador_id` | `usuarios` | Empresas e filiais |
| `ti_demandas` | `incidente_id` | `adm_incidentes_ti` | Administração técnica |
| `ti_demandas` | `pedido_aprovacao_por_id` | `usuarios` | Empresas e filiais |
| `ti_demandas` | `solicitante_id` | `usuarios` | Empresas e filiais |
| `ti_demandas` | `triador_id` | `usuarios` | Empresas e filiais |
| `ti_execucoes_teste` | `executado_por_id` | `usuarios` | Empresas e filiais |
| `ti_historico` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ti_historico` | `usuario_id` | `usuarios` | Empresas e filiais |
| `ti_itens` | `aceito_por_id` | `usuarios` | Empresas e filiais |
| `ti_itens` | `mudanca_id` | `adm_mudancas` | Administração técnica |
| `ti_itens` | `release_id` | `adm_releases` | Administração técnica |
| `ti_itens` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `ti_itens` | `suite_teste_id` | `adm_suites_teste` | Administração técnica |
| `ti_membros` | `usuario_id` | `usuarios` | Empresas e filiais |
| `ti_mudancas_escopo` | `decidido_por_id` | `usuarios` | Empresas e filiais |
| `ti_mudancas_escopo` | `solicitante_id` | `usuarios` | Empresas e filiais |
| `ti_observadores` | `usuario_id` | `usuarios` | Empresas e filiais |
| `ti_produtos` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ti_produtos` | `dono_id` | `usuarios` | Empresas e filiais |
| `ti_produtos` | `item_configuracao_id` | `adm_itens_configuracao` | Administração técnica |
| `ti_produtos` | `tech_lead_id` | `usuarios` | Empresas e filiais |
| `ti_projetos` | `aprovado_por_id` | `usuarios` | Empresas e filiais |
| `ti_projetos` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ti_projetos` | `patrocinador_id` | `usuarios` | Empresas e filiais |
| `ti_projetos` | `po_id` | `usuarios` | Empresas e filiais |
| `ti_projetos` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `ti_projetos` | `scrum_master_id` | `usuarios` | Empresas e filiais |
| `ti_projetos` | `tech_lead_id` | `usuarios` | Empresas e filiais |
| `ti_requisitos` | `aprovado_por_id` | `usuarios` | Empresas e filiais |
| `ti_revisoes_codigo` | `autor_id` | `usuarios` | Empresas e filiais |
| `ti_revisoes_codigo` | `revisor_id` | `usuarios` | Empresas e filiais |
| `ti_sla` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ti_tipos_demanda` | `coligada_id` | `coligadas` | Empresas e filiais |

## Dicionário das tabelas

### ti_acoes_melhoria

Melhoria definida na retrospectiva (acompanhada até concluir).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `cerimonia_id` | INTEGER | sim | FK → `ti_cerimonias.id` (ao excluir: CASCADE) · índice |  | Cerimonia → ti_cerimonias.id |
| `descricao` | VARCHAR(300) | sim |  |  | Descrição |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `prazo` | DATE | não |  |  | Prazo |
| `status` | VARCHAR(10) | sim |  | ABERTA | Situação. ABERTA / CONCLUIDA / CANCELADA |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ti_anexos

Arquivo anexado a uma demanda, item ou artigo da Engenharia de Sistemas.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `entidade` | VARCHAR(12) | sim |  |  | Entidade. DEMANDA / ITEM / ARTIGO |
| `entidade_id` | INTEGER | sim | · índice |  | Entidade |
| `nome` | VARCHAR(200) | sim |  |  | Nome |
| `tipo` | VARCHAR(100) | sim |  |  | Tipo |
| `tamanho` | INTEGER | sim |  |  | Tamanho |
| `sha256` | VARCHAR(64) | sim |  |  | Sha256 |
| `conteudo` | BLOB | sim |  |  | Conteudo |
| `enviado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Enviado por → usuarios.id |
| `enviado_em` | DATETIME | sim |  |  | Enviado em |

### ti_apontamentos

Horas trabalhadas (capacidade planejada × realizada).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `item_id` | INTEGER | não | FK → `ti_itens.id` (ao excluir: CASCADE) · índice |  | Item → ti_itens.id |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Usuário (vw_usuarios.id) |
| `data` | DATE | sim | · índice |  | Data |
| `horas` | FLOAT | sim |  |  | Horas |
| `atividade` | VARCHAR(14) | sim |  | DESENVOLVIMENTO | Atividade |
| `descricao` | VARCHAR(300) | não |  |  | Descrição. DESENVOLVIMENTO / REUNIAO / ESTUDO / SUPORTE |

### ti_artigos

Base de conhecimento:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código. KB-NNNN |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `categoria` | VARCHAR(14) | sim |  | SOLUCAO | Categoria. SOLUCAO / PROCEDIMENTO / COMO_USAR / ERRO_CONHECIDO |
| `sintomas` | TEXT | não |  |  | Sintomas |
| `causa` | TEXT | não |  |  | Causa |
| `solucao` | TEXT | sim |  |  | Solucao |
| `tags` | VARCHAR(200) | não |  |  | Tags |
| `produto_id` | INTEGER | não | FK → `ti_produtos.id` |  | Produto (produtos.id) |
| `problema_id` | INTEGER | não | FK → `adm_problemas.id` |  | Problema → adm_problemas.id |
| `demanda_id` | INTEGER | não | FK → `ti_demandas.id` |  | Demanda → ti_demandas.id |
| `publico` | BOOLEAN | sim |  | False | Publico. aparece para todos no portal |
| `status` | VARCHAR(10) | sim |  | RASCUNHO | Situação. RASCUNHO / PUBLICADO / ARQUIVADO |
| `autor_id` | INTEGER | sim | FK → `usuarios.id` |  | Autor → usuarios.id |
| `util_sim` | INTEGER | sim |  | 0 | Util sim |
| `util_nao` | INTEGER | sim |  | 0 | Util nao |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ti_casos_teste

Caso de teste de um requisito ou item, com passos e resultado esperado.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `ti_projetos.id` (ao excluir: CASCADE) · índice |  | Projeto → ti_projetos.id |
| `requisito_id` | INTEGER | não | FK → `ti_requisitos.id` |  | Requisito → ti_requisitos.id |
| `item_id` | INTEGER | não | FK → `ti_itens.id` |  | Item → ti_itens.id |
| `codigo` | VARCHAR(20) | sim |  |  | Código. CT-NNN |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `tipo` | VARCHAR(12) | sim |  | ACEITE | Tipo |
| `pre_condicoes` | TEXT | não |  |  | Pre condições. UNITARIO / INTEGRACAO / REGRESSAO / SEGURANCA / ACEITE / DESEMPENHO |
| `passos` | TEXT | sim |  |  | Passos |
| `resultado_esperado` | TEXT | sim |  |  | Resultado esperado |
| `automatizado` | BOOLEAN | sim |  | False | Automatizado |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ti_cerimonias

Cerimônia ágil registrada (planejamento, daily, revisão ou retrospectiva), com duração e anotações.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `projeto_id` | INTEGER | não | FK → `ti_projetos.id` (ao excluir: CASCADE) · índice |  | Projeto → ti_projetos.id |
| `iteracao_id` | INTEGER | não | FK → `ti_iteracoes.id` (ao excluir: CASCADE) · índice |  | Iteracao → ti_iteracoes.id |
| `tipo` | VARCHAR(22) | sim |  |  | Tipo |
| `data` | DATE | sim |  |  | Data |
| `duracao_min` | INTEGER | sim |  |  | Duracao min |
| `participantes` | TEXT | não |  |  | Participantes |
| `notas` | TEXT | não |  |  | Notas |
| `impedimentos` | TEXT | não |  |  | Impedimentos |
| `registrado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Registrado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ti_comentarios

Conversa na demanda ou no item.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `entidade` | VARCHAR(10) | sim |  |  | Entidade. DEMANDA / ITEM / PROJETO |
| `entidade_id` | INTEGER | sim | · índice |  | Entidade |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `texto` | TEXT | sim |  |  | Texto |
| `interno` | BOOLEAN | sim |  | False | Interno |
| `em` | DATETIME | sim |  |  | Em |

### ti_configuracao

Política de capacidade (proporção do PDF), envelhecimento, WIP padrão, sprint e pós-implantação.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK UK → `coligadas.id` |  | Empresa (coligadas.id) |
| `proporcao_extra_alto` | INTEGER | sim |  | 1 | Proporcao extra alto |
| `proporcao_alto` | INTEGER | sim |  | 2 | Proporcao alto |
| `proporcao_medio` | INTEGER | sim |  | 1 | Proporcao médio |
| `proporcao_baixo` | INTEGER | sim |  | 3 | Proporcao baixo |
| `envelhecimento_dias` | INTEGER | sim |  | 30 | Envelhecimento dias. a cada N dias esperando, sobe um nível na fila |
| `wip_padrao` | TEXT | sim |  | {"EM_DESENVOLVIMENTO": 5, "EM_REVISAO":  | Wip padrao |
| `sprint_max_dias` | INTEGER | sim |  | 31 | Sprint max dias. Scrum: ciclo de até 1 mês |
| `dias_verificacao_pos` | INTEGER | sim |  | 15 | Dias verificacao pos. confirmar com o solicitante se resolveu |
| `definicao_pronto` | TEXT | sim |  | Critérios de aceite atendidos
Código rev | Definicao pronto |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ti_demandas

Solicitação de qualquer setor:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `numero` | VARCHAR(20) | sim | · índice |  | Número. DEM-AAAA-NNNN |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Solicitante → usuarios.id |
| `departamento_id` | INTEGER | não | FK → `departamentos.id` · índice |  | Departamento → departamentos.id |
| `area` | VARCHAR(80) | sim |  |  | Area. texto livre (setor, loja) |
| `tipo_codigo` | VARCHAR(20) | sim | · índice |  | Tipo código |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `descricao` | TEXT | sim |  |  | Descrição |
| `resultado_esperado` | TEXT | não |  |  | Resultado esperado |
| `beneficio` | TEXT | não |  |  | Beneficio |
| `modulo_erp` | VARCHAR(14) | não |  |  | Modulo erp |
| `sistema_origem` | VARCHAR(60) | não |  |  | Sistema origem |
| `produto_id` | INTEGER | não | FK → `ti_produtos.id` |  | Produto (produtos.id) |
| `pessoas_afetadas` | INTEGER | sim |  | 1 | Pessoas afetadas |
| `prazo_desejado` | DATE | não |  |  | Prazo desejado |
| `criticidade` | VARCHAR(8) | sim |  | MEDIA | Criticidade. classificação (o solicitante sugere criticidade e urgência; a triagem confirma) |
| `urgencia` | VARCHAR(9) | sim |  | PLANEJADA | Urgencia |
| `impacto_negocio` | INTEGER | sim |  | 3 | Impacto negocio. 1 … 5 |
| `risco` | INTEGER | sim |  | 2 | Risco. 1 … 5 (segurança, legal, operação) |
| `prioridade` | VARCHAR(10) | não | · índice |  | Prioridade |
| `prioridade_score` | FLOAT | não |  |  | Prioridade score |
| `prioridade_sugerida` | VARCHAR(10) | não |  |  | Prioridade sugerida |
| `justificativa_prioridade` | TEXT | não |  |  | Justificativa prioridade. memória auditável da classificação |
| `classificado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Classificado por → usuarios.id |
| `classificado_em` | DATETIME | não |  |  | Classificado em |
| `status` | VARCHAR(22) | sim | · índice | ABERTA | Situação. fluxo |
| `gestor_aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Gestor aprovador → usuarios.id |
| `gestor_aprovado_em` | DATETIME | não |  |  | Gestor aprovado em |
| `gestor_parecer` | TEXT | não |  |  | Gestor parecer |
| `triador_id` | INTEGER | não | FK → `usuarios.id` |  | Triador → usuarios.id |
| `triado_em` | DATETIME | não |  |  | Triado em |
| `decisao` | VARCHAR(24) | não |  |  | Decisao |
| `parecer` | TEXT | não |  |  | Parecer |
| `aprovada_automaticamente` | BOOLEAN | sim |  | False | Aprovada automaticamente |
| `pedido_aprovacao` | TEXT | não |  |  | Pedido aprovação. decisão recomendada pela triagem que leva a projeto: espera o gestor de TI (JSON com os dados da decisão) |
| `pedido_aprovacao_por_id` | INTEGER | não | FK → `usuarios.id` |  | Pedido aprovação por → usuarios.id |
| `pedido_aprovacao_em` | DATETIME | não |  |  | Pedido aprovação em |
| `aprovador_ti_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador ti → usuarios.id |
| `aprovado_ti_em` | DATETIME | não |  |  | Aprovado ti em |
| `parecer_aprovacao_ti` | TEXT | não |  |  | Parecer aprovação ti |
| `av_problema_existe` | BOOLEAN | não |  |  | Av problema existe. avaliação técnica da triagem |
| `av_sistema_existente` | TEXT | não |  |  | Av sistema existente |
| `av_corrigir_existente` | BOOLEAN | não |  |  | Av corrigir existente |
| `av_nova_aplicacao` | BOOLEAN | não |  |  | Av nova aplicacao |
| `av_integracoes` | TEXT | não |  |  | Av integracoes |
| `av_setores_afetados` | TEXT | não |  |  | Av setores afetados |
| `av_custo_horas` | INTEGER | não |  |  | Av custo horas |
| `av_riscos_seguranca` | TEXT | não |  |  | Av riscos seguranca |
| `av_dependencias` | TEXT | não |  |  | Av dependencias |
| `av_beneficio` | TEXT | não |  |  | Av beneficio |
| `duplicada_de_id` | INTEGER | não | FK → `ti_demandas.id` |  | Duplicada de → ti_demandas.id. ligações |
| `transformada_em_id` | INTEGER | não | FK → `ti_demandas.id` |  | Transformada em → ti_demandas.id |
| `origem_id` | INTEGER | não | FK → `ti_demandas.id` |  | Origem → ti_demandas.id. veio de uma transformação |
| `projeto_id` | INTEGER | não | FK → `ti_projetos.id` · índice |  | Projeto → ti_projetos.id |
| `incidente_id` | INTEGER | não | FK → `adm_incidentes_ti.id` |  | Incidente → adm_incidentes_ti.id |
| `prazo_primeira_resposta` | DATETIME | não |  |  | Prazo primeira resposta. SLA |
| `primeira_resposta_em` | DATETIME | não |  |  | Primeira resposta em |
| `prazo_solucao` | DATETIME | não |  |  | Prazo solucao |
| `prazo_compromisso` | DATE | não |  |  | Prazo compromisso. data assumida na triagem (trabalho planejado) |
| `pausado_em` | DATETIME | não |  |  | Pausado em |
| `horas_pausadas` | FLOAT | sim |  | 0 | Horas pausadas |
| `implantada_em` | DATETIME | não |  |  | Implantada em. encerramento |
| `verificacao_prevista` | DATE | não |  |  | Verificacao prevista |
| `resolveu` | BOOLEAN | não |  |  | Resolveu |
| `verificacao_comentario` | TEXT | não |  |  | Verificacao comentario |
| `satisfacao` | INTEGER | não |  |  | Satisfacao. 1 … 5 |
| `satisfacao_comentario` | TEXT | não |  |  | Satisfacao comentario |
| `concluida_em` | DATETIME | não |  |  | Concluida em |
| `reaberta_vezes` | INTEGER | sim |  | 0 | Reaberta vezes |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ti_dependencias

O item só começa quando o outro (de qualquer projeto da empresa) estiver pronto.

Únicas em conjunto: (item_id, depende_de_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `item_id` | INTEGER | sim | FK → `ti_itens.id` (ao excluir: CASCADE) · índice |  | Item → ti_itens.id |
| `depende_de_id` | INTEGER | sim | FK → `ti_itens.id` (ao excluir: CASCADE) · índice |  | Depende de → ti_itens.id |

### ti_epicos

Épico do projeto, que agrupa itens do backlog de uma mesma entrega grande.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `ti_projetos.id` (ao excluir: CASCADE) · índice |  | Projeto → ti_projetos.id |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `descricao` | TEXT | não |  |  | Descrição |
| `status` | VARCHAR(10) | sim |  | ABERTO | Situação. ABERTO / CONCLUIDO / CANCELADO |
| `ordem` | INTEGER | sim |  | 0 | Ordem |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ti_execucoes_teste

Execução de um caso de teste, com resultado (passou, falhou, bloqueado), quem executou e evidência.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `caso_id` | INTEGER | sim | FK → `ti_casos_teste.id` (ao excluir: CASCADE) · índice |  | Caso → ti_casos_teste.id |
| `item_id` | INTEGER | não | FK → `ti_itens.id` · índice |  | Item → ti_itens.id |
| `versao` | VARCHAR(40) | não |  |  | Versão |
| `resultado` | VARCHAR(10) | sim |  |  | Resultado. PASSOU / FALHOU / BLOQUEADO |
| `observacao` | TEXT | não |  |  | Observação |
| `evidencia` | VARCHAR(300) | não |  |  | Evidencia |
| `defeito_id` | INTEGER | não | FK → `ti_itens.id` |  | Defeito → ti_itens.id |
| `executado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Executado por → usuarios.id |
| `executado_em` | DATETIME | sim |  |  | Executado em |

### ti_historico

Trilha de cada mudança de etapa, com quem moveu e o comentário (os campos também vão à auditoria geral).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `entidade` | VARCHAR(12) | sim |  |  | Entidade. DEMANDA / PROJETO / ITEM / ITERACAO / MUDANCA |
| `entidade_id` | INTEGER | sim | · índice |  | Entidade |
| `de` | VARCHAR(24) | não |  |  | De |
| `para` | VARCHAR(24) | sim |  |  | Para |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `em` | DATETIME | sim |  |  | Em |
| `comentario` | TEXT | não |  |  | Comentario |

### ti_item_requisitos

Rastreabilidade: o item implementa o requisito.

Únicas em conjunto: (item_id, requisito_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `item_id` | INTEGER | sim | FK → `ti_itens.id` (ao excluir: CASCADE) · índice |  | Item → ti_itens.id |
| `requisito_id` | INTEGER | sim | FK → `ti_requisitos.id` (ao excluir: CASCADE) · índice |  | Requisito → ti_requisitos.id |

### ti_itens

Item de trabalho (história, tarefa, subtarefa, bug, defeito, dívida técnica, estudo, incidente).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `ti_projetos.id` (ao excluir: CASCADE) · índice |  | Projeto → ti_projetos.id |
| `demanda_id` | INTEGER | não | FK → `ti_demandas.id` · índice |  | Demanda → ti_demandas.id |
| `epico_id` | INTEGER | não | FK → `ti_epicos.id` |  | Epico → ti_epicos.id |
| `pai_id` | INTEGER | não | FK → `ti_itens.id` |  | Pai → ti_itens.id |
| `iteracao_id` | INTEGER | não | FK → `ti_iteracoes.id` · índice |  | Iteracao → ti_iteracoes.id |
| `tipo` | VARCHAR(14) | sim |  | HISTORIA | Tipo |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `descricao` | TEXT | não |  |  | Descrição |
| `criterios_aceite` | TEXT | não |  |  | Criterios aceite |
| `prioridade` | VARCHAR(10) | sim |  | MEDIO | Prioridade. nível da fila (herda da demanda) |
| `prioridade_score` | FLOAT | sim |  | 0 | Prioridade score |
| `emergencial` | BOOLEAN | sim |  | False | Emergencial. fura a fila e o WIP, com registro |
| `origem_defeito` | VARCHAR(16) | não |  |  | Origem defeito. TESTE / POS_IMPLANTACAO / REVISAO |
| `esforco` | INTEGER | não |  |  | Esforco. pontos |
| `estimativa_horas` | FLOAT | não |  |  | Estimativa horas |
| `ordem` | INTEGER | sim |  | 0 | Ordem |
| `status` | VARCHAR(22) | sim | · índice | BACKLOG | Situação |
| `etapa_dev` | VARCHAR(12) | não |  |  | Etapa dev. DISCUSSAO … COMPARTILHAR |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `bloqueado` | BOOLEAN | sim |  | False | Bloqueado |
| `motivo_bloqueio` | VARCHAR(300) | não |  |  | Motivo bloqueio |
| `bloqueado_em` | DATETIME | não |  |  | Bloqueado em |
| `pronto_confirmado` | TEXT | não |  |  | Pronto confirmado. JSON: linhas da Definição de Pronto conferidas |
| `suite_teste_id` | INTEGER | não | FK → `adm_suites_teste.id` |  | Suite teste → adm_suites_teste.id |
| `mudanca_id` | INTEGER | não | FK → `adm_mudancas.id` |  | Mudanca → adm_mudancas.id |
| `release_id` | INTEGER | não | FK → `adm_releases.id` |  | Release → adm_releases.id |
| `aceito_por_id` | INTEGER | não | FK → `usuarios.id` |  | Aceito por → usuarios.id |
| `aceito_em` | DATETIME | não |  |  | Aceito em |
| `parecer_aceite` | TEXT | não |  |  | Parecer aceite |
| `homologacao_dispensada` | VARCHAR(300) | não |  |  | Homologacao dispensada. emergencial: justificativa |
| `iniciado_em` | DATETIME | não |  |  | Iniciado em. entrou em desenvolvimento (cycle time) |
| `publicado_em` | DATETIME | não |  |  | Publicado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ti_iteracoes

Sprint (Scrum, até 1 mês) — meta, capacidade e resultado.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `ti_projetos.id` (ao excluir: CASCADE) · índice |  | Projeto → ti_projetos.id |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `objetivo` | VARCHAR(300) | não |  |  | Objetivo. Meta da Sprint |
| `inicio` | DATE | sim |  |  | Início |
| `fim` | DATE | sim |  |  | Fim |
| `capacidade_pontos` | INTEGER | não |  |  | Capacidade pontos |
| `capacidade_horas` | FLOAT | não |  |  | Capacidade horas |
| `status` | VARCHAR(12) | sim | · índice | PLANEJADA | Situação |
| `encerrada_em` | DATETIME | não |  |  | Encerrada em |
| `meta_atingida` | BOOLEAN | não |  |  | Meta atingida |
| `pontos_comprometidos` | INTEGER | não |  |  | Pontos comprometidos |
| `pontos_entregues` | INTEGER | não |  |  | Pontos entregues |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ti_membros

Papel de cada pessoa no projeto (uma pessoa pode acumular papéis) e a capacidade semanal em horas.

Únicas em conjunto: (projeto_id, usuario_id, papel)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `ti_projetos.id` (ao excluir: CASCADE) · índice |  | Projeto → ti_projetos.id |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `papel` | VARCHAR(14) | sim |  |  | Papel |
| `horas_semana` | INTEGER | sim |  | 40 | Horas semana |

### ti_mudancas_escopo

Mudança de escopo, prazo ou orçamento técnico do projeto, com aprovação formal.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `ti_projetos.id` (ao excluir: CASCADE) · índice |  | Projeto → ti_projetos.id |
| `numero` | VARCHAR(20) | sim |  |  | Número |
| `tipo` | VARCHAR(10) | sim |  |  | Tipo. ESCOPO / PRAZO / ORCAMENTO |
| `descricao` | TEXT | sim |  |  | Descrição |
| `valor_anterior` | VARCHAR(120) | não |  |  | Valor anterior |
| `valor_novo` | VARCHAR(120) | não |  |  | Valor novo |
| `impacto` | TEXT | não |  |  | Impacto |
| `justificativa` | TEXT | sim |  |  | Justificativa |
| `status` | VARCHAR(10) | sim |  | SOLICITADA | Situação. SOLICITADA / APROVADA / REJEITADA |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `decidido_por_id` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `parecer` | TEXT | não |  |  | Parecer |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ti_observadores

Quem acompanha a demanda (o solicitante de uma duplicada passa a acompanhar a original).

Únicas em conjunto: (demanda_id, usuario_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `demanda_id` | INTEGER | sim | FK → `ti_demandas.id` (ao excluir: CASCADE) · índice |  | Demanda → ti_demandas.id |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |

### ti_produtos

Produto ou sistema mantido pelo setor (ERP, app, integração, automação), ligado ao CMDB.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `descricao` | TEXT | não |  |  | Descrição |
| `dono_id` | INTEGER | não | FK → `usuarios.id` |  | Dono → usuarios.id. Product Owner |
| `tech_lead_id` | INTEGER | não | FK → `usuarios.id` |  | Tech lead → usuarios.id |
| `item_configuracao_id` | INTEGER | não | FK → `adm_itens_configuracao.id` |  | Item configuracao → adm_itens_configuracao.id |
| `repositorio_url` | VARCHAR(300) | não |  |  | Repositorio url |
| `meta_produto` | TEXT | não |  |  | Meta produto. Product Goal |
| `status` | VARCHAR(14) | sim |  | ATIVO | Situação. EM_CONSTRUCAO / ATIVO / DESCONTINUADO |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ti_projetos

Projeto ou sistema da Engenharia de Sistemas, com método, equipe, prazo, orçamento e aprovação do gestor de TI.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim | · índice |  | Código. PTI-AAAA-NNN |
| `nome` | VARCHAR(150) | sim |  |  | Nome |
| `objetivo` | TEXT | sim |  |  | Objetivo |
| `produto_id` | INTEGER | não | FK → `ti_produtos.id` · índice |  | Produto (produtos.id) |
| `categoria` | VARCHAR(12) | sim |  | PROJETO | Categoria. PROJETO / INICIATIVA / SUSTENTACAO |
| `metodo` | VARCHAR(8) | sim |  | SCRUM | Metodo |
| `modulo_erp` | VARCHAR(14) | não |  |  | Modulo erp |
| `patrocinador_id` | INTEGER | não | FK → `usuarios.id` |  | Patrocinador → usuarios.id. dono do resultado na área |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id. gestor do projeto no TI |
| `po_id` | INTEGER | não | FK → `usuarios.id` |  | Po → usuarios.id |
| `scrum_master_id` | INTEGER | não | FK → `usuarios.id` |  | Scrum master → usuarios.id |
| `tech_lead_id` | INTEGER | não | FK → `usuarios.id` |  | Tech lead → usuarios.id |
| `inicio` | DATE | não |  |  | Início |
| `previsao_fim` | DATE | não |  |  | Previsão fim |
| `orcamento_horas` | INTEGER | não |  |  | Orçamento horas |
| `exige_revisao_codigo` | BOOLEAN | sim |  | True | Exige revisao código |
| `exige_testes` | BOOLEAN | sim |  | True | Exige testes |
| `definicao_pronto` | TEXT | não |  |  | Definicao pronto. vazio: a da empresa |
| `colunas` | TEXT | não |  |  | Colunas. JSON {status: {"rotulo": .., "wip": n}} |
| `status` | VARCHAR(14) | sim | · índice | PROPOSTO | Situação |
| `encerrado_em` | DATETIME | não |  |  | Encerrado em |
| `observacao` | TEXT | não |  |  | Observação |
| `aprovado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id. aprovação do projeto pelo gestor de TI (04/12/2026); sem ela o projeto proposto não anda |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `parecer_aprovacao` | TEXT | não |  |  | Parecer aprovação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ti_requisitos

Requisito funcional ou não funcional de um projeto, ligado aos itens e aos testes (rastreabilidade).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `projeto_id` | INTEGER | sim | FK → `ti_projetos.id` (ao excluir: CASCADE) · índice |  | Projeto → ti_projetos.id |
| `epico_id` | INTEGER | não | FK → `ti_epicos.id` |  | Epico → ti_epicos.id |
| `demanda_id` | INTEGER | não | FK → `ti_demandas.id` |  | Demanda → ti_demandas.id |
| `codigo` | VARCHAR(20) | sim |  |  | Código. REQ-NNN |
| `tipo` | VARCHAR(14) | sim |  |  | Tipo. FUNCIONAL / NAO_FUNCIONAL / REGRA_NEGOCIO / PERMISSAO / SEGURANCA |
| `titulo` | VARCHAR(150) | sim |  |  | Título |
| `descricao` | TEXT | sim |  |  | Descrição |
| `prioridade` | VARCHAR(8) | sim |  | DEVE | Prioridade. DEVE / DEVERIA / PODERIA (MoSCoW) |
| `status` | VARCHAR(12) | sim |  | RASCUNHO | Situação |
| `aprovado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id. RASCUNHO / APROVADO / IMPLEMENTADO / VALIDADO / DESCARTADO |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ti_revisoes_codigo

Revisão de código de um item, com quem revisa, se aprovou e o comentário.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `item_id` | INTEGER | sim | FK → `ti_itens.id` (ao excluir: CASCADE) · índice |  | Item → ti_itens.id |
| `repositorio` | VARCHAR(200) | não |  |  | Repositorio |
| `branch` | VARCHAR(120) | não |  |  | Branch |
| `pull_request` | VARCHAR(300) | não |  |  | Pull request |
| `commit` | VARCHAR(64) | não |  |  | Commit |
| `autor_id` | INTEGER | sim | FK → `usuarios.id` |  | Autor → usuarios.id |
| `revisor_id` | INTEGER | não | FK → `usuarios.id` |  | Revisor → usuarios.id |
| `status` | VARCHAR(22) | sim |  | PENDENTE | Situação. PENDENTE / APROVADA / ALTERACOES_SOLICITADAS |
| `comentario` | TEXT | não |  |  | Comentario |
| `solicitada_em` | DATETIME | sim |  |  | Solicitada em |
| `revisada_em` | DATETIME | não |  |  | Revisada em |

### ti_sla

SLA dinâmico: primeira resposta e solução por criticidade, opcionalmente por tipo (o específico vence).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `tipo_codigo` | VARCHAR(20) | não |  |  | Tipo código |
| `criticidade` | VARCHAR(8) | sim |  |  | Criticidade |
| `primeira_resposta_horas` | INTEGER | sim |  |  | Primeira resposta horas |
| `solucao_horas` | INTEGER | não |  |  | Solucao horas. vazio: o prazo é o compromisso da triagem (trabalho planejado) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ti_tipos_demanda

Tipo de demanda e o fluxo que ele segue (configurável):

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `ajuda` | VARCHAR(300) | não |  |  | Ajuda. texto para o solicitante escolher sem saber engenharia |
| `fluxo` | VARCHAR(12) | sim |  | KANBAN | Fluxo |
| `restrito` | BOOLEAN | sim |  | False | Restrito |
| `exige_gestor_area` | BOOLEAN | sim |  | False | Exige gestor area |
| `aprovacao_automatica` | BOOLEAN | sim |  | False | Aprovação automatica |
| `criticidade_max_automatica` | VARCHAR(8) | sim |  | MEDIA | Criticidade max automatica. até esta, aprova sozinha |
| `gera_incidente` | BOOLEAN | sim |  | False | Gera incidente. registra também o incidente na administração |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `ordem` | INTEGER | sim |  | 0 | Ordem |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
