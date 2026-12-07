# Modelo de dados do ERP (entidades e relacionamentos)

995 tabelas, 12450 colunas e 2721 chaves estrangeiras em 31 grupos. Tudo é gerado do código (`backend/tools/gerar_modelo_dados.py`), então reflete exatamente o banco que o sistema cria. Para atualizar, rode o script de `backend/` e faça commit junto com a mudança de modelo.

- **Por módulo:** um arquivo por grupo, com o diagrama ER (chaves e relacionamentos), as ligações com outros módulos e o dicionário de cada tabela (todas as colunas: tipo, obrigatória, chave, padrão e descrição).
- **Visualizador:** [visualizador.html](visualizador.html) abre no navegador; procure qualquer tabela e veja ela com as vizinhas, ou o módulo inteiro com todas as colunas.

## Módulos

| Módulo | Tabelas | Colunas | Chaves estrangeiras |
|---|---|---|---|
| [RH e folha](rh.md) | 104 | 1221 | 274 |
| [Comercial, CRM e serviços](comercial.md) | 101 | 1373 | 331 |
| [Estoque e logística](estoque.md) | 81 | 1027 | 287 |
| [Financeiro, tesouraria e cobrança](financeiro.md) | 74 | 1012 | 220 |
| [Compras e portal do solicitante](compras.md) | 74 | 955 | 234 |
| [Cadastros](cadastros.md) | 44 | 423 | 80 |
| [Segurança (perfis e governança de acessos)](seguranca.md) | 39 | 412 | 70 |
| [Produção e MRP](producao.md) | 36 | 481 | 125 |
| [Contábil e controladoria](contabil.md) | 35 | 344 | 96 |
| [Fiscal](fiscal.md) | 34 | 502 | 67 |
| [Projetos e obras](projetos.md) | 34 | 377 | 97 |
| [Administração técnica](administracao.md) | 29 | 321 | 35 |
| [Engenharia (projetos executivos e obras)](engenharia.md) | 29 | 374 | 88 |
| [Qualidade](qualidade.md) | 29 | 352 | 68 |
| [Contratos e jurídico](juridico.md) | 27 | 355 | 64 |
| [Integrações e importações](integracoes.md) | 26 | 311 | 47 |
| [Patrimônio](patrimonio.md) | 25 | 317 | 81 |
| [Engenharia de Sistemas (TI)](ti.md) | 25 | 363 | 86 |
| [Manutenção e facilities](manutencao.md) | 23 | 277 | 63 |
| [Workflow e aprovações](workflow.md) | 20 | 228 | 58 |
| [Administração corporativa](corporativo.md) | 19 | 176 | 38 |
| [Documentos](documentos.md) | 17 | 215 | 47 |
| [BI](bi.md) | 15 | 212 | 33 |
| [LGPD e compliance](lgpd.md) | 13 | 237 | 40 |
| [Inteligência (compromissos, riscos e promessas)](inteligencia.md) | 11 | 162 | 34 |
| [Empresas e filiais](nucleo.md) | 7 | 76 | 4 |
| [Análise (consultas, cubos e Atlas)](analise.md) | 5 | 42 | 4 |
| [Entregas por setor](entregas.md) | 5 | 80 | 16 |
| [Movimentos (pedidos e notas de venda e compra)](movimentos.md) | 5 | 142 | 19 |
| [Plataforma (parâmetros, regras e tabelas)](plataforma.md) | 5 | 47 | 5 |
| [Marketing, showroom e expansão](marketing.md) | 4 | 36 | 10 |

## Como os módulos se ligam

Cada seta é um conjunto de chaves estrangeiras de um módulo para outro (o número é quantas). Ligações com Núcleo, Segurança e Cadastros com menos de 3 chaves ficam de fora do desenho para ele ser legível; estão nos arquivos de cada módulo.

![Como os módulos se ligam](diagramas/visao-geral.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
flowchart LR
    ADMINISTRACAO["Administração técnica · 29 tabelas"]
    ANALISE["Análise (consultas, cubos e Atlas) · 5 tabelas"]
    BI["BI · 15 tabelas"]
    CADASTROS["Cadastros · 44 tabelas"]
    COMERCIAL["Comercial, CRM e serviços · 101 tabelas"]
    COMPRAS["Compras e portal do solicitante · 74 tabelas"]
    CONTABIL["Contábil e controladoria · 35 tabelas"]
    CORPORATIVO["Administração corporativa · 19 tabelas"]
    DOCUMENTOS["Documentos · 17 tabelas"]
    ENGENHARIA["Engenharia (projetos executivos e obras) · 29 tabelas"]
    ENTREGAS["Entregas por setor · 5 tabelas"]
    ESTOQUE["Estoque e logística · 81 tabelas"]
    FINANCEIRO["Financeiro, tesouraria e cobrança · 74 tabelas"]
    FISCAL["Fiscal · 34 tabelas"]
    INTEGRACOES["Integrações e importações · 26 tabelas"]
    INTELIGENCIA["Inteligência (compromissos, riscos e promessas) · 11 tabelas"]
    JURIDICO["Contratos e jurídico · 27 tabelas"]
    LGPD["LGPD e compliance · 13 tabelas"]
    MANUTENCAO["Manutenção e facilities · 23 tabelas"]
    MARKETING["Marketing, showroom e expansão · 4 tabelas"]
    MOVIMENTOS["Movimentos (pedidos e notas de venda e compra) · 5 tabelas"]
    NUCLEO["Empresas e filiais · 7 tabelas"]
    PATRIMONIO["Patrimônio · 25 tabelas"]
    PLATAFORMA["Plataforma (parâmetros, regras e tabelas) · 5 tabelas"]
    PRODUCAO["Produção e MRP · 36 tabelas"]
    PROJETOS["Projetos e obras · 34 tabelas"]
    QUALIDADE["Qualidade · 29 tabelas"]
    RH["RH e folha · 104 tabelas"]
    SEGURANCA["Segurança (perfis e governança de acessos) · 39 tabelas"]
    TI["Engenharia de Sistemas (TI) · 25 tabelas"]
    WORKFLOW["Workflow e aprovações · 20 tabelas"]
    RH -->|110| NUCLEO
    COMERCIAL -->|93| NUCLEO
    COMPRAS -->|87| NUCLEO
    ESTOQUE -->|81| NUCLEO
    FINANCEIRO -->|74| NUCLEO
    COMERCIAL -->|74| CADASTROS
    ESTOQUE -->|54| CADASTROS
    SEGURANCA -->|49| NUCLEO
    ENGENHARIA -->|44| NUCLEO
    TI -->|43| NUCLEO
    CONTABIL -->|40| NUCLEO
    COMPRAS -->|37| CADASTROS
    CADASTROS -->|35| NUCLEO
    PRODUCAO -->|34| NUCLEO
    PATRIMONIO -->|31| NUCLEO
    WORKFLOW -->|31| NUCLEO
    DOCUMENTOS -->|31| NUCLEO
    COMERCIAL -->|30| MOVIMENTOS
    LGPD -->|30| NUCLEO
    PROJETOS -->|29| NUCLEO
    FISCAL -->|26| NUCLEO
    QUALIDADE -->|26| NUCLEO
    BI -->|24| NUCLEO
    JURIDICO -->|23| NUCLEO
    INTEGRACOES -->|22| NUCLEO
    FINANCEIRO -->|21| CADASTROS
    ESTOQUE -->|21| MOVIMENTOS
    MANUTENCAO -->|21| NUCLEO
    CORPORATIVO -->|20| NUCLEO
    ADMINISTRACAO -->|18| NUCLEO
    PATRIMONIO -->|18| CONTABIL
    INTELIGENCIA -->|18| NUCLEO
    PRODUCAO -->|16| CADASTROS
    FISCAL -->|15| CADASTROS
    FISCAL -->|12| MOVIMENTOS
    PRODUCAO -->|12| ESTOQUE
    ENTREGAS -->|11| NUCLEO
    ESTOQUE -->|11| CONTABIL
    PRODUCAO -->|10| CONTABIL
    PROJETOS -->|9| CONTABIL
    QUALIDADE -->|9| CADASTROS
    MANUTENCAO -->|8| CADASTROS
    CONTABIL -->|7| CADASTROS
    MARKETING -->|7| NUCLEO
    FISCAL -->|7| FINANCEIRO
    RH -->|7| CADASTROS
    INTELIGENCIA -->|7| CADASTROS
    MOVIMENTOS -->|7| CADASTROS
    FINANCEIRO -->|6| CONTABIL
    PROJETOS -->|6| CADASTROS
    COMERCIAL -->|6| FINANCEIRO
    QUALIDADE -->|6| ESTOQUE
    TI -->|6| ADMINISTRACAO
    COMPRAS -->|5| ESTOQUE
    COMERCIAL -->|5| ESTOQUE
    ESTOQUE -->|5| COMPRAS
    WORKFLOW -->|5| SEGURANCA
    ANALISE -->|4| NUCLEO
    PATRIMONIO -->|4| CADASTROS
    CORPORATIVO -->|4| CONTABIL
    JURIDICO -->|4| CONTABIL
    JURIDICO -->|4| CADASTROS
    JURIDICO -->|4| FINANCEIRO
    MANUTENCAO -->|4| ESTOQUE
    COMPRAS -->|4| CONTABIL
    COMPRAS -->|4| COMERCIAL
    ENGENHARIA -->|3| COMERCIAL
    INTELIGENCIA -->|3| COMERCIAL
    MANUTENCAO -->|3| CONTABIL
    PATRIMONIO -->|3| MOVIMENTOS
    PLATAFORMA -->|3| NUCLEO
    PROJETOS -->|3| RH
    CADASTROS -->|2| FINANCEIRO
    RH -->|2| CONTABIL
    ESTOQUE -->|2| ENGENHARIA
    ESTOQUE -->|2| FINANCEIRO
    ESTOQUE -->|2| FISCAL
    MOVIMENTOS -->|2| ESTOQUE
    PRODUCAO -->|2| MANUTENCAO
    PRODUCAO -->|2| COMPRAS
    PROJETOS -->|2| ESTOQUE
    RH -->|2| INTEGRACOES
    WORKFLOW -->|2| CONTABIL
    ADMINISTRACAO -->|1| WORKFLOW
    ADMINISTRACAO -->|1| INTEGRACOES
    FINANCEIRO -->|1| RH
    CADASTROS -->|1| INTEGRACOES
    WORKFLOW -->|1| COMERCIAL
    WORKFLOW -->|1| ENGENHARIA
    COMERCIAL -->|1| INTEGRACOES
    COMPRAS -->|1| FISCAL
    CADASTROS -->|1| COMERCIAL
    CORPORATIVO -->|1| RH
    CORPORATIVO -->|1| DOCUMENTOS
    COMERCIAL -->|1| INTELIGENCIA
    CONTABIL -->|1| FINANCEIRO
    JURIDICO -->|1| DOCUMENTOS
    JURIDICO -->|1| COMERCIAL
    CONTABIL -->|1| MOVIMENTOS
    INTEGRACOES -->|1| RH
    INTELIGENCIA -->|1| ESTOQUE
    MANUTENCAO -->|1| PATRIMONIO
    CADASTROS -->|1| CONTABIL
    PATRIMONIO -->|1| ESTOQUE
    COMPRAS -->|1| RH
    COMPRAS -->|1| FINANCEIRO
    PRODUCAO -->|1| RH
    PRODUCAO -->|1| PROJETOS
    PROJETOS -->|1| COMERCIAL
    PROJETOS -->|1| JURIDICO
    PROJETOS -->|1| COMPRAS
    RH -->|1| DOCUMENTOS
    RH -->|1| PROJETOS
    COMERCIAL -->|1| FISCAL
    COMERCIAL -->|1| RH
    TI -->|1| RH
```

</details>

O documento completo para ler ou imprimir está em [Modelo-de-dados-do-ERP.pdf](Modelo-de-dados-do-ERP.pdf) (visão geral, o diagrama de cada módulo e o dicionário de todas as tabelas).

## Tabelas mais referenciadas

| Tabela | Módulo | Chaves que apontam para ela |
|---|---|---|
| `usuarios` | Empresas e filiais | 594 |
| `coligadas` | Empresas e filiais | 271 |
| `filiais` | Empresas e filiais | 206 |
| `parceiros` | Cadastros | 153 |
| `produtos` | Cadastros | 92 |
| `plano_contas` | Contábil e controladoria | 54 |
| `funcionarios` | RH e folha | 49 |
| `locais_estoque` | Estoque e logística | 48 |
| `titulos` | Financeiro, tesouraria e cobrança | 47 |
| `movimentos` | Movimentos (pedidos e notas de venda e compra) | 45 |
| `centros_custo` | Contábil e controladoria | 39 |
| `naturezas_financeiras` | Cadastros | 31 |

## Convenções do banco

- Toda tabela de negócio tem `id` inteiro como chave primária; as de cadastro e movimento herdam `criado_em` e `atualizado_em` (`Timestamped`).
- Dados por empresa: `coligada_id` (empresa) e, quando há, `filial_id`; o filtro central de isolamento usa essas colunas.
- Toda alteração de dado é registrada em `auditoria_alteracoes` (quem, quando, valor anterior e novo), exceto nas tabelas da própria auditoria.
- Nomes de tabela começam pelo prefixo do módulo (`fin_`, `cmp_`, `est_`, `ti_`, `ent_`…), com exceções históricas do núcleo (`coligadas`, `filiais`, `usuarios`, `parceiros`, `produtos`).
