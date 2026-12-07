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

O desenho mostra só as ligações fortes (5 chaves estrangeiras ou mais, sem contar Núcleo, Segurança e Cadastros, que quase todo módulo usa). A lista completa está na tabela logo abaixo.

![Como os módulos se ligam](diagramas/visao-geral.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
flowchart LR
    ADMINISTRACAO["Administração técnica"]
    COMERCIAL["Comercial, CRM e serviços"]
    COMPRAS["Compras e portal do solicitante"]
    CONTABIL["Contábil e controladoria"]
    ESTOQUE["Estoque e logística"]
    FINANCEIRO["Financeiro, tesouraria e cobrança"]
    FISCAL["Fiscal"]
    MOVIMENTOS["Movimentos (pedidos e notas de venda e compra)"]
    PATRIMONIO["Patrimônio"]
    PRODUCAO["Produção e MRP"]
    PROJETOS["Projetos e obras"]
    QUALIDADE["Qualidade"]
    TI["Engenharia de Sistemas (TI)"]
    COMERCIAL -->|30| MOVIMENTOS
    ESTOQUE -->|21| MOVIMENTOS
    PATRIMONIO -->|18| CONTABIL
    FISCAL -->|12| MOVIMENTOS
    PRODUCAO -->|12| ESTOQUE
    ESTOQUE -->|11| CONTABIL
    PRODUCAO -->|10| CONTABIL
    PROJETOS -->|9| CONTABIL
    FISCAL -->|7| FINANCEIRO
    FINANCEIRO -->|6| CONTABIL
    COMERCIAL -->|6| FINANCEIRO
    QUALIDADE -->|6| ESTOQUE
    TI -->|6| ADMINISTRACAO
    COMPRAS -->|5| ESTOQUE
    COMERCIAL -->|5| ESTOQUE
    ESTOQUE -->|5| COMPRAS
```

</details>

O documento completo para ler ou imprimir está em [Modelo-de-dados-do-ERP.pdf](Modelo-de-dados-do-ERP.pdf) (visão geral, o diagrama de cada módulo e o dicionário de todas as tabelas).

### Todas as ligações entre módulos

| De | Para | Chaves estrangeiras |
|---|---|---|
| RH e folha | Empresas e filiais | 110 |
| Comercial, CRM e serviços | Empresas e filiais | 93 |
| Compras e portal do solicitante | Empresas e filiais | 87 |
| Estoque e logística | Empresas e filiais | 81 |
| Comercial, CRM e serviços | Cadastros | 74 |
| Financeiro, tesouraria e cobrança | Empresas e filiais | 74 |
| Estoque e logística | Cadastros | 54 |
| Segurança (perfis e governança de acessos) | Empresas e filiais | 49 |
| Engenharia (projetos executivos e obras) | Empresas e filiais | 44 |
| Engenharia de Sistemas (TI) | Empresas e filiais | 43 |
| Contábil e controladoria | Empresas e filiais | 40 |
| Compras e portal do solicitante | Cadastros | 37 |
| Cadastros | Empresas e filiais | 35 |
| Produção e MRP | Empresas e filiais | 34 |
| Documentos | Empresas e filiais | 31 |
| Patrimônio | Empresas e filiais | 31 |
| Workflow e aprovações | Empresas e filiais | 31 |
| Comercial, CRM e serviços | Movimentos (pedidos e notas de venda e compra) | 30 |
| LGPD e compliance | Empresas e filiais | 30 |
| Projetos e obras | Empresas e filiais | 29 |
| Fiscal | Empresas e filiais | 26 |
| Qualidade | Empresas e filiais | 26 |
| BI | Empresas e filiais | 24 |
| Contratos e jurídico | Empresas e filiais | 23 |
| Integrações e importações | Empresas e filiais | 22 |
| Estoque e logística | Movimentos (pedidos e notas de venda e compra) | 21 |
| Financeiro, tesouraria e cobrança | Cadastros | 21 |
| Manutenção e facilities | Empresas e filiais | 21 |
| Administração corporativa | Empresas e filiais | 20 |
| Administração técnica | Empresas e filiais | 18 |
| Inteligência (compromissos, riscos e promessas) | Empresas e filiais | 18 |
| Patrimônio | Contábil e controladoria | 18 |
| Produção e MRP | Cadastros | 16 |
| Fiscal | Cadastros | 15 |
| Fiscal | Movimentos (pedidos e notas de venda e compra) | 12 |
| Produção e MRP | Estoque e logística | 12 |
| Entregas por setor | Empresas e filiais | 11 |
| Estoque e logística | Contábil e controladoria | 11 |
| Produção e MRP | Contábil e controladoria | 10 |
| Projetos e obras | Contábil e controladoria | 9 |
| Qualidade | Cadastros | 9 |
| Manutenção e facilities | Cadastros | 8 |
| Contábil e controladoria | Cadastros | 7 |
| Fiscal | Financeiro, tesouraria e cobrança | 7 |
| Inteligência (compromissos, riscos e promessas) | Cadastros | 7 |
| Marketing, showroom e expansão | Empresas e filiais | 7 |
| Movimentos (pedidos e notas de venda e compra) | Cadastros | 7 |
| RH e folha | Cadastros | 7 |
| Comercial, CRM e serviços | Financeiro, tesouraria e cobrança | 6 |
| Financeiro, tesouraria e cobrança | Contábil e controladoria | 6 |
| Projetos e obras | Cadastros | 6 |
| Qualidade | Estoque e logística | 6 |
| Engenharia de Sistemas (TI) | Administração técnica | 6 |
| Comercial, CRM e serviços | Estoque e logística | 5 |
| Compras e portal do solicitante | Estoque e logística | 5 |
| Estoque e logística | Compras e portal do solicitante | 5 |
| Workflow e aprovações | Segurança (perfis e governança de acessos) | 5 |
| Análise (consultas, cubos e Atlas) | Empresas e filiais | 4 |
| Compras e portal do solicitante | Comercial, CRM e serviços | 4 |
| Compras e portal do solicitante | Contábil e controladoria | 4 |
| Administração corporativa | Contábil e controladoria | 4 |
| Contratos e jurídico | Cadastros | 4 |
| Contratos e jurídico | Contábil e controladoria | 4 |
| Contratos e jurídico | Financeiro, tesouraria e cobrança | 4 |
| Manutenção e facilities | Estoque e logística | 4 |
| Patrimônio | Cadastros | 4 |
| Engenharia (projetos executivos e obras) | Comercial, CRM e serviços | 3 |
| Inteligência (compromissos, riscos e promessas) | Comercial, CRM e serviços | 3 |
| Manutenção e facilities | Contábil e controladoria | 3 |
| Patrimônio | Movimentos (pedidos e notas de venda e compra) | 3 |
| Plataforma (parâmetros, regras e tabelas) | Empresas e filiais | 3 |
| Projetos e obras | RH e folha | 3 |
| Cadastros | Financeiro, tesouraria e cobrança | 2 |
| Estoque e logística | Engenharia (projetos executivos e obras) | 2 |
| Estoque e logística | Financeiro, tesouraria e cobrança | 2 |
| Estoque e logística | Fiscal | 2 |
| LGPD e compliance | Cadastros | 2 |
| Movimentos (pedidos e notas de venda e compra) | Estoque e logística | 2 |
| Movimentos (pedidos e notas de venda e compra) | Empresas e filiais | 2 |
| Produção e MRP | Compras e portal do solicitante | 2 |
| Produção e MRP | Manutenção e facilities | 2 |
| Projetos e obras | Estoque e logística | 2 |
| RH e folha | Contábil e controladoria | 2 |
| RH e folha | Integrações e importações | 2 |
| RH e folha | Segurança (perfis e governança de acessos) | 2 |
| Workflow e aprovações | Cadastros | 2 |
| Workflow e aprovações | Contábil e controladoria | 2 |
| Administração técnica | Integrações e importações | 1 |
| Administração técnica | Workflow e aprovações | 1 |
| Cadastros | Comercial, CRM e serviços | 1 |
| Cadastros | Contábil e controladoria | 1 |
| Cadastros | Integrações e importações | 1 |
| Comercial, CRM e serviços | Fiscal | 1 |
| Comercial, CRM e serviços | Integrações e importações | 1 |
| Comercial, CRM e serviços | Inteligência (compromissos, riscos e promessas) | 1 |
| Comercial, CRM e serviços | RH e folha | 1 |
| Compras e portal do solicitante | Financeiro, tesouraria e cobrança | 1 |
| Compras e portal do solicitante | Fiscal | 1 |
| Compras e portal do solicitante | RH e folha | 1 |
| Compras e portal do solicitante | Segurança (perfis e governança de acessos) | 1 |
| Contábil e controladoria | Financeiro, tesouraria e cobrança | 1 |
| Contábil e controladoria | Movimentos (pedidos e notas de venda e compra) | 1 |
| Administração corporativa | Documentos | 1 |
| Administração corporativa | RH e folha | 1 |
| Engenharia (projetos executivos e obras) | Cadastros | 1 |
| Financeiro, tesouraria e cobrança | RH e folha | 1 |
| Integrações e importações | RH e folha | 1 |
| Integrações e importações | Segurança (perfis e governança de acessos) | 1 |
| Inteligência (compromissos, riscos e promessas) | Estoque e logística | 1 |
| Contratos e jurídico | Comercial, CRM e serviços | 1 |
| Contratos e jurídico | Documentos | 1 |
| Manutenção e facilities | Patrimônio | 1 |
| Patrimônio | Estoque e logística | 1 |
| Produção e MRP | Projetos e obras | 1 |
| Produção e MRP | RH e folha | 1 |
| Projetos e obras | Comercial, CRM e serviços | 1 |
| Projetos e obras | Compras e portal do solicitante | 1 |
| Projetos e obras | Contratos e jurídico | 1 |
| RH e folha | Documentos | 1 |
| RH e folha | Projetos e obras | 1 |
| Engenharia de Sistemas (TI) | RH e folha | 1 |
| Workflow e aprovações | Comercial, CRM e serviços | 1 |
| Workflow e aprovações | Engenharia (projetos executivos e obras) | 1 |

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
