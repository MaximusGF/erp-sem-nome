# Comercial, CRM e serviços

101 tabelas, 1373 colunas, 331 chaves estrangeiras, em 32 diagramas. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#COMERCIAL)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`cml_ambientes`](#cml-ambientes) | Ambiente da obra (cozinha, banheiro, varanda…). | 9 |
| [`cml_documentos`](#cml-documentos) | Documento que a formalização aponta — criado aqui ou **pertencente a outro sistema**. | 11 |
| [`cml_dossie_especificadores`](#cml-dossie-especificadores) | Arquitetos e especificadores envolvidos no projeto (entram na comissão quando a política prevê). | 5 |
| [`cml_dossies`](#cml-dossies) | Dossiê comercial do projeto: | 18 |
| [`cml_eventos`](#cml-eventos) | Trilha da formalização: | 10 |
| [`cml_execucoes`](#cml-execucoes) | Agenda e execução de entrega, montagem, instalação e assistência, com aceite do cliente. | 18 |
| [`cml_formalizacao_itens`](#cml-formalizacao-itens) | Item da venda, sempre ligado a um ambiente quando o fluxo trabalha por ambiente. | 40 |
| [`cml_formalizacoes`](#cml-formalizacoes) | A venda formalizada de **uma marca** por **uma empresa emitente**, dentro de um dossiê. | 60 |
| [`cml_lojas`](#cml-lojas) | Ponto de venda. Pertence a uma filial (CNPJ) e pode operar mais de uma marca. | 9 |
| [`cml_marcas`](#cml-marcas) | Marca do grupo (Portobello, Bontempo, Artefacto, Smart Design, Vallvé, Hunter Douglas…). | 21 |
| [`cml_medicoes`](#cml-medicoes) | Medição em obra (sob medida, planejados): | 12 |
| [`cml_orcamentos_externos`](#cml-orcamentos-externos) | Orçamento recebido de Salesforce, Focco ou outro sistema, preservado como veio (ERP-0303 do briefing). | 20 |
| [`cml_participantes`](#cml-participantes) | Quem participa da venda e entra na comissão (vendedor, gerente, equipe, especificador). | 14 |
| [`cml_pendencias`](#cml-pendencias) | Pendência entre setores: | 17 |
| [`cml_politicas_comissao`](#cml-politicas-comissao) | Política por marca e papel: | 10 |
| [`cml_revisoes_tecnicas`](#cml-revisoes-tecnicas) | Revisão de ambiente antes de liberar a fábrica (fluxo dos planejados / Focco Lojas). | 14 |
| [`crm_alcadas_desconto`](#crm-alcadas-desconto) | Nível de aprovação: até quanto de desconto o aprovador daquele nível libera. | 9 |
| [`crm_atividades`](#crm-atividades) | Ligação, e-mail, reunião, visita ou tarefa de um lead ou de uma oportunidade. | 16 |
| [`crm_canais`](#crm-canais) | Crm canais | 8 |
| [`crm_carga_notas`](#crm-carga-notas) | Crm carga notas | 10 |
| [`crm_cargas`](#crm-cargas) | Carga da expedição comercial (romaneio): | 16 |
| [`crm_carteiras`](#crm-carteiras) | Cliente na carteira de um vendedor. | 9 |
| [`crm_catalogo_clientes`](#crm-catalogo-clientes) | Crm catalogo clientes | 3 |
| [`crm_catalogo_itens`](#crm-catalogo-itens) | Crm catalogo itens | 8 |
| [`crm_catalogos`](#crm-catalogos) | Catálogo B2B: vitrine de produtos com preço por catálogo, mínimos e múltiplos, para clientes habilitados. | 14 |
| [`crm_comissao_pagamentos`](#crm-comissao-pagamentos) | Crm comissão pagamentos | 14 |
| [`crm_comissoes`](#crm-comissoes) | Linha do extrato de comissão (venda, devolução, formalização ou ajuste) de um beneficiário. | 17 |
| [`crm_contrato_reajustes`](#crm-contrato-reajustes) | Crm contrato reajustes | 9 |
| [`crm_contratos`](#crm-contratos) | Contrato comercial com reajuste por índice e renovação (cada renovação é uma versão nova). | 23 |
| [`crm_equipe_membros`](#crm-equipe-membros) | Crm equipe membros | 4 |
| [`crm_equipes`](#crm-equipes) | Crm equipes | 10 |
| [`crm_estagios`](#crm-estagios) | Coluna do kanban de oportunidades. | 9 |
| [`crm_eventos`](#crm-eventos) | Trilha comum do módulo: | 10 |
| [`crm_faturamentos`](#crm-faturamentos) | Registro do faturamento agrupado: | 9 |
| [`crm_fichas_arquiteto`](#crm-fichas-arquiteto) | V10-COM-05: relacionamento com o arquiteto/especificador (parceiro): preferências e próximo contato. As visitas ficam em crm_atividades (entidade PARCEIRO, tipo VISITA). | 8 |
| [`crm_garantias_item`](#crm-garantias-item) | Garantia de um item vendido: | 7 |
| [`crm_leads`](#crm-leads) | Crm leads | 27 |
| [`crm_metas`](#crm-metas) | Crm metas | 10 |
| [`crm_oportunidade_produtos`](#crm-oportunidade-produtos) | Crm oportunidade produtos | 7 |
| [`crm_oportunidades`](#crm-oportunidades) | Oportunidades de venda do CRM (funil por estágio). | 25 |
| [`crm_orcamento_itens`](#crm-orcamento-itens) | Crm orçamento itens | 15 |
| [`crm_orcamentos`](#crm-orcamentos) | Orçamento próprio, com versões: | 32 |
| [`crm_pedidos_b2b`](#crm-pedidos-b2b) | Crm pedidos b2b | 8 |
| [`crm_politicas_desconto`](#crm-politicas-desconto) | Desconto livre (sem aprovação), máximo (acima dele a venda é recusada) e margem mínima. | 15 |
| [`crm_politicas_garantia`](#crm-politicas-garantia) | Prazo e cobertura da garantia de produto, por produto ou grupo de estoque. | 11 |
| [`crm_reservas`](#crm-reservas) | Reserva comercial com prazo: | 17 |
| [`crm_separacao_itens`](#crm-separacao-itens) | Crm separacao itens | 8 |
| [`crm_separacoes`](#crm-separacoes) | Picking do pedido de venda: | 15 |
| [`crm_simulacao_cenarios`](#crm-simulacao-cenarios) | Crm simulacao cenarios | 21 |
| [`crm_simulacoes`](#crm-simulacoes) | Simulação avulsa de margem: | 13 |
| [`crm_troca_itens`](#crm-troca-itens) | Crm troca itens | 8 |
| [`crm_trocas`](#crm-trocas) | Troca: devolução da nota de origem + nova entrega (pedido e nota novos), com a diferença de valor. | 16 |
| [`ptl_alteracoes_cadastro`](#ptl-alteracoes-cadastro) | Mudança de dado sensível pedida pelo parceiro no portal (razão social, IE, endereço fiscal, dados bancários): | 11 |
| [`ptl_avaliacao_respostas`](#ptl-avaliacao-respostas) | Ptl avaliacao respostas | 6 |
| [`ptl_avaliacoes`](#ptl-avaliacoes) | Ptl avaliacoes | 14 |
| [`ptl_carrinho_itens`](#ptl-carrinho-itens) | Ptl carrinho itens | 4 |
| [`ptl_carrinhos`](#ptl-carrinhos) | Ptl carrinhos | 7 |
| [`ptl_config`](#ptl-config) | Parâmetros do e-commerce por coligada (canal PORTAL). | 14 |
| [`ptl_contas`](#ptl-contas) | Ptl contas | 20 |
| [`ptl_cupons`](#ptl-cupons) | Ptl cupons | 11 |
| [`ptl_devolucao_itens`](#ptl-devolucao-itens) | Ptl devolucao itens | 7 |
| [`ptl_devolucoes`](#ptl-devolucoes) | Ptl devolucoes | 15 |
| [`ptl_gateways`](#ptl-gateways) | Gateway de cartão da coligada (Mercado Pago ou Asaas). | 12 |
| [`ptl_pagamentos`](#ptl-pagamentos) | Cobrança do pedido feita no checkout: | 22 |
| [`ptl_pedidos`](#ptl-pedidos) | Checkout concluído: liga o pedido de venda (movimento) ao carrinho, ao pagamento escolhido e ao antifraude. | 20 |
| [`ptl_pre_cadastros`](#ptl-pre-cadastros) | Cadastro feito pelo próprio cliente na página pública; vira parceiro e conta após a análise interna. | 25 |
| [`ptl_sessoes`](#ptl-sessoes) | Ptl sessoes | 9 |
| [`srv_aceite_documentos`](#srv-aceite-documentos) | Srv aceite documentos | 8 |
| [`srv_aceite_ressalvas`](#srv-aceite-ressalvas) | Srv aceite ressalvas | 9 |
| [`srv_aceites`](#srv-aceites) | Aceite do cliente (IJPX-012). | 15 |
| [`srv_acoes_offline`](#srv-acoes-offline) | Ação do técnico enviada pela fila offline: | 7 |
| [`srv_catalogo`](#srv-catalogo) | Srv catalogo | 19 |
| [`srv_catalogo_componentes`](#srv-catalogo-componentes) | Srv catalogo componentes | 8 |
| [`srv_chamado_eventos`](#srv-chamado-eventos) | Srv chamado eventos | 7 |
| [`srv_chamados`](#srv-chamados) | Chamados de assistência técnica e atendimento. | 35 |
| [`srv_checklists`](#srv-checklists) | Checklist configurável: | 8 |
| [`srv_escalonamentos`](#srv-escalonamentos) | Srv escalonamentos | 8 |
| [`srv_execucao_itens`](#srv-execucao-itens) | Srv execucao itens | 12 |
| [`srv_execucoes`](#srv-execucoes) | Srv execucoes | 14 |
| [`srv_faturamento_itens`](#srv-faturamento-itens) | Srv faturamento itens | 8 |
| [`srv_faturamentos`](#srv-faturamentos) | Srv faturamentos | 30 |
| [`srv_garantia_ocorrencias`](#srv-garantia-ocorrencias) | Srv garantia ocorrencias | 7 |
| [`srv_garantias`](#srv-garantias) | Srv garantias | 16 |
| [`srv_orcamento_itens`](#srv-orcamento-itens) | Srv orçamento itens | 9 |
| [`srv_orcamentos`](#srv-orcamentos) | Srv orcamentos | 19 |
| [`srv_ordens`](#srv-ordens) | Srv ordens | 30 |
| [`srv_os_atividades`](#srv-os-atividades) | Srv os atividades | 10 |
| [`srv_os_campo`](#srv-os-campo) | Srv os campo | 15 |
| [`srv_os_materiais`](#srv-os-materiais) | Srv os materiais | 13 |
| [`srv_os_material_lotes`](#srv-os-material-lotes) | Srv os material lotes | 5 |
| [`srv_os_tarefas_campo`](#srv-os-tarefas-campo) | Srv os tarefas campo | 5 |
| [`srv_os_visitas_campo`](#srv-os-visitas-campo) | Srv os visitas campo | 8 |
| [`srv_pesquisas_satisfacao`](#srv-pesquisas-satisfacao) | Pesquisa de satisfação aberta no aceite da OS (V10-SER-05); a nota baixa vira alerta para a coordenação. | 10 |
| [`srv_previsitas`](#srv-previsitas) | Checklist de pré-visita (acesso, elevador, cliente presente, obra apta): | 8 |
| [`srv_relatorios_os`](#srv-relatorios-os) | Relatório da OS: rascunho montado do que foi registrado e versões revisadas pelo técnico (AUT-014 / SER-03). | 7 |
| [`srv_sla_politicas`](#srv-sla-politicas) | Prazos de primeira resposta e resolução por prioridade, contados em horas úteis do expediente. | 14 |
| [`srv_tarefas_liberacao`](#srv-tarefas-liberacao) | Tarefa de planejamento aberta pela liberação técnica da engenharia (F03): | 12 |
| [`srv_tecnicos`](#srv-tecnicos) | Srv tecnicos | 15 |
| [`srv_triagem_criterios`](#srv-triagem-criterios) | Srv triagem criterios | 5 |
| [`srv_triagens`](#srv-triagens) | Srv triagens | 18 |
| [`srv_visitas`](#srv-visitas) | Srv visitas | 13 |

## Diagramas de entidades e relacionamentos

O módulo está dividido em grupos: uma tabela central e as que dependem dela. Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário. As ligações com tabelas de fora do grupo vêm listadas abaixo de cada diagrama. Linha `||--o{`: ligação obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

As ligações com `usuarios` (quem criou, aprovou ou é responsável), `coligadas` (empresa) e `filiais` ficam fora dos desenhos, porque quase toda tabela tem; elas aparecem como FK na caixa e no dicionário.

### 1. srv_ordens e as tabelas que dependem dela

![srv_ordens e as tabelas que dependem dela](diagramas/comercial-1.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    srv_ordens {
        int id PK
        int coligada_id FK
        int filial_id FK
        int cliente_id FK
        int chamado_id FK
        int orcamento_id FK
        int servico_id FK
        int garantia_id FK
        int tecnico_id FK
        int local_id FK
    }
    srv_aceites {
        int id PK
        int os_id FK
        int solicitado_por_id FK
    }
    srv_execucoes {
        int id PK
        int os_id FK
        int tecnico_id FK
        int checklist_id FK
    }
    srv_faturamentos {
        int id PK
        int coligada_id FK
        int filial_id FK
        int os_id FK
        int tomador_id FK
        int condicao_pagamento_id FK
        int natureza_id FK
        int nfse_id FK
    }
    srv_os_atividades {
        int id PK
        int os_id FK
        int servico_id FK
    }
    srv_os_materiais {
        int id PK
        int os_id FK
        int produto_id FK
        int substitui_produto_id FK
    }
    srv_triagens {
        int id PK
        int chamado_id FK,UK
        int garantia_id FK
        int tecnico_id FK
        int orcamento_id FK
        int os_id FK
    }
    srv_acoes_offline {
        int id PK
        varchar chave UK
        int os_id FK
    }
    srv_ordens ||--o{ srv_aceites : "os_id"
    srv_ordens ||--o{ srv_execucoes : "os_id"
    srv_ordens ||--o{ srv_faturamentos : "os_id"
    srv_ordens ||--o{ srv_os_atividades : "os_id"
    srv_ordens ||--o{ srv_os_materiais : "os_id"
    srv_ordens |o--o{ srv_triagens : "os_id"
    srv_ordens ||--o{ srv_acoes_offline : "os_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `srv_execucoes.checklist_id` → `srv_checklists` (Comercial, CRM e serviços); `srv_execucoes.tecnico_id` → `srv_tecnicos` (Comercial, CRM e serviços); `srv_faturamentos.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `srv_faturamentos.natureza_id` → `naturezas_financeiras` (Cadastros); `srv_faturamentos.nfse_id` → `fis_nfse` (Fiscal); `srv_faturamentos.tomador_id` → `parceiros` (Cadastros); `srv_ordens.chamado_id` → `srv_chamados` (Comercial, CRM e serviços); `srv_ordens.cliente_id` → `parceiros` (Cadastros); `srv_ordens.garantia_id` → `srv_garantias` (Comercial, CRM e serviços); `srv_ordens.local_id` → `locais_estoque` (Estoque e logística); `srv_ordens.orcamento_id` → `srv_orcamentos` (Comercial, CRM e serviços); `srv_ordens.servico_id` → `srv_catalogo` (Comercial, CRM e serviços); `srv_ordens.tecnico_id` → `srv_tecnicos` (Comercial, CRM e serviços); `srv_os_atividades.servico_id` → `srv_catalogo` (Comercial, CRM e serviços); `srv_os_materiais.produto_id` → `produtos` (Cadastros); `srv_os_materiais.substitui_produto_id` → `produtos` (Cadastros); `srv_triagens.chamado_id` → `srv_chamados` (Comercial, CRM e serviços); `srv_triagens.garantia_id` → `srv_garantias` (Comercial, CRM e serviços); `srv_triagens.orcamento_id` → `srv_orcamentos` (Comercial, CRM e serviços); `srv_triagens.tecnico_id` → `srv_tecnicos` (Comercial, CRM e serviços).

### 2. srv_ordens e as tabelas que dependem dela

![srv_ordens e as tabelas que dependem dela](diagramas/comercial-2.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    srv_ordens {
        int id PK
        int coligada_id FK
        int filial_id FK
        int cliente_id FK
        int chamado_id FK
        int orcamento_id FK
        int servico_id FK
        int garantia_id FK
        int tecnico_id FK
        int local_id FK
    }
    srv_os_campo {
        int id PK
        int os_id FK,UK
        int despachada_por_id FK
        int validacao_por_id FK
    }
    srv_os_visitas_campo {
        int id PK
        int os_id FK
        int tecnico_id FK
    }
    srv_pesquisas_satisfacao {
        int id PK
        int coligada_id FK
        int os_id FK,UK
        int chamado_id FK
        int cliente_id FK
    }
    srv_previsitas {
        int id PK
        int os_id FK
    }
    srv_relatorios_os {
        int id PK
        int os_id FK
    }
    srv_visitas {
        int id PK
        int tecnico_id FK
        int os_id FK
        int cliente_id FK
    }
    srv_ordens ||--o{ srv_os_campo : "os_id"
    srv_ordens ||--o{ srv_os_visitas_campo : "os_id"
    srv_ordens ||--o{ srv_pesquisas_satisfacao : "os_id"
    srv_ordens ||--o{ srv_previsitas : "os_id"
    srv_ordens ||--o{ srv_relatorios_os : "os_id"
    srv_ordens |o--o{ srv_visitas : "os_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `srv_ordens.chamado_id` → `srv_chamados` (Comercial, CRM e serviços); `srv_ordens.cliente_id` → `parceiros` (Cadastros); `srv_ordens.garantia_id` → `srv_garantias` (Comercial, CRM e serviços); `srv_ordens.local_id` → `locais_estoque` (Estoque e logística); `srv_ordens.orcamento_id` → `srv_orcamentos` (Comercial, CRM e serviços); `srv_ordens.servico_id` → `srv_catalogo` (Comercial, CRM e serviços); `srv_ordens.tecnico_id` → `srv_tecnicos` (Comercial, CRM e serviços); `srv_os_visitas_campo.tecnico_id` → `srv_tecnicos` (Comercial, CRM e serviços); `srv_pesquisas_satisfacao.chamado_id` → `srv_chamados` (Comercial, CRM e serviços); `srv_pesquisas_satisfacao.cliente_id` → `parceiros` (Cadastros); `srv_visitas.cliente_id` → `parceiros` (Cadastros); `srv_visitas.tecnico_id` → `srv_tecnicos` (Comercial, CRM e serviços).

### 3. cml_formalizacoes e as tabelas que dependem dela

![cml_formalizacoes e as tabelas que dependem dela](diagramas/comercial-3.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cml_formalizacoes {
        int id PK
        int coligada_id FK
        int filial_id FK
        int dossie_id FK
        int marca_id FK
        int loja_id FK
        int cliente_id FK
        int contratante_id FK
        int responsavel_financeiro_id FK
        int destinatario_id FK
        int vendedor_id FK
        int orcamento_externo_id FK
        int orcamento_crm_id FK
        int tabela_preco_id FK
        int condicao_pagamento_id FK
        int margem_aprovada_por FK
        int liberacao_comercial_por FK
        int liberacao_financeira_por FK
        int movimento_id FK
        int formalizacao_origem_id FK
    }
    srv_chamados {
        int id PK
        int coligada_id FK
        int filial_id FK
        int cliente_id FK
        int produto_id FK
        int servico_id FK
        int nf_origem_id FK
        int formalizacao_id FK
        int responsavel_id FK
        int politica_id FK
        int chamado_anterior_id FK
    }
    crm_contratos {
        int id PK
        int coligada_id FK
        int filial_id FK
        int contrato_anterior_id FK
        int cliente_id FK
        int formalizacao_id FK
    }
    cml_documentos {
        int id PK
        int formalizacao_id FK
    }
    cml_eventos {
        int id PK
        int formalizacao_id FK
        int usuario_id FK
    }
    cml_execucoes {
        int id PK
        int formalizacao_id FK
        int ambiente_id FK
        int transportadora_id FK
    }
    cml_formalizacao_itens {
        int id PK
        int formalizacao_id FK
        int ambiente_id FK
        int produto_id FK
        int fornecedor_id FK
    }
    cml_medicoes {
        int id PK
        int formalizacao_id FK
        int ambiente_id FK
        int aprovada_por FK
    }
    cml_formalizacoes |o--o{ cml_formalizacoes : "formalizacao_origem_id"
    srv_chamados |o--o{ srv_chamados : "chamado_anterior_id"
    cml_formalizacoes |o--o{ srv_chamados : "formalizacao_id"
    crm_contratos |o--o{ crm_contratos : "contrato_anterior_id"
    cml_formalizacoes |o--o{ crm_contratos : "formalizacao_id"
    cml_formalizacoes ||--o{ cml_documentos : "formalizacao_id"
    cml_formalizacoes ||--o{ cml_eventos : "formalizacao_id"
    cml_formalizacoes ||--o{ cml_execucoes : "formalizacao_id"
    cml_formalizacoes ||--o{ cml_formalizacao_itens : "formalizacao_id"
    cml_formalizacoes ||--o{ cml_medicoes : "formalizacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cml_execucoes.ambiente_id` → `cml_ambientes` (Comercial, CRM e serviços); `cml_execucoes.transportadora_id` → `parceiros` (Cadastros); `cml_formalizacao_itens.ambiente_id` → `cml_ambientes` (Comercial, CRM e serviços); `cml_formalizacao_itens.fornecedor_id` → `parceiros` (Cadastros); `cml_formalizacao_itens.produto_id` → `produtos` (Cadastros); `cml_formalizacoes.cliente_id` → `parceiros` (Cadastros); `cml_formalizacoes.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `cml_formalizacoes.contratante_id` → `parceiros` (Cadastros); `cml_formalizacoes.destinatario_id` → `parceiros` (Cadastros); `cml_formalizacoes.dossie_id` → `cml_dossies` (Comercial, CRM e serviços); `cml_formalizacoes.loja_id` → `cml_lojas` (Comercial, CRM e serviços); `cml_formalizacoes.marca_id` → `cml_marcas` (Comercial, CRM e serviços); `cml_formalizacoes.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `cml_formalizacoes.orcamento_crm_id` → `crm_orcamentos` (Comercial, CRM e serviços); `cml_formalizacoes.orcamento_externo_id` → `cml_orcamentos_externos` (Comercial, CRM e serviços); `cml_formalizacoes.responsavel_financeiro_id` → `parceiros` (Cadastros); `cml_formalizacoes.tabela_preco_id` → `tabelas_preco` (Movimentos (pedidos e notas de venda e compra)); `cml_medicoes.ambiente_id` → `cml_ambientes` (Comercial, CRM e serviços); `crm_contratos.cliente_id` → `parceiros` (Cadastros); `srv_chamados.cliente_id` → `parceiros` (Cadastros); `srv_chamados.nf_origem_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `srv_chamados.politica_id` → `srv_sla_politicas` (Comercial, CRM e serviços); `srv_chamados.produto_id` → `produtos` (Cadastros); `srv_chamados.servico_id` → `srv_catalogo` (Comercial, CRM e serviços).

### 4. cml_formalizacoes e as tabelas que dependem dela

![cml_formalizacoes e as tabelas que dependem dela](diagramas/comercial-4.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cml_formalizacoes {
        int id PK
        int coligada_id FK
        int filial_id FK
        int dossie_id FK
        int marca_id FK
        int loja_id FK
        int cliente_id FK
        int contratante_id FK
        int responsavel_financeiro_id FK
        int destinatario_id FK
        int vendedor_id FK
        int orcamento_externo_id FK
        int orcamento_crm_id FK
        int tabela_preco_id FK
        int condicao_pagamento_id FK
        int margem_aprovada_por FK
        int liberacao_comercial_por FK
        int liberacao_financeira_por FK
        int movimento_id FK
        int formalizacao_origem_id FK
    }
    cml_participantes {
        int id PK
        int formalizacao_id FK
        int usuario_id FK
        int parceiro_id FK
    }
    cml_pendencias {
        int id PK
        int formalizacao_id FK
        int responsavel_id FK
        int assumida_por_id FK
        int resolvida_por_id FK
    }
    cml_revisoes_tecnicas {
        int id PK
        int formalizacao_id FK
        int ambiente_id FK
        int revisor_id FK
        int aditivo_id FK
    }
    cml_formalizacoes |o--o{ cml_formalizacoes : "formalizacao_origem_id"
    cml_formalizacoes ||--o{ cml_participantes : "formalizacao_id"
    cml_formalizacoes ||--o{ cml_pendencias : "formalizacao_id"
    cml_formalizacoes |o--o{ cml_revisoes_tecnicas : "aditivo_id"
    cml_formalizacoes ||--o{ cml_revisoes_tecnicas : "formalizacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cml_formalizacoes.cliente_id` → `parceiros` (Cadastros); `cml_formalizacoes.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `cml_formalizacoes.contratante_id` → `parceiros` (Cadastros); `cml_formalizacoes.destinatario_id` → `parceiros` (Cadastros); `cml_formalizacoes.dossie_id` → `cml_dossies` (Comercial, CRM e serviços); `cml_formalizacoes.loja_id` → `cml_lojas` (Comercial, CRM e serviços); `cml_formalizacoes.marca_id` → `cml_marcas` (Comercial, CRM e serviços); `cml_formalizacoes.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `cml_formalizacoes.orcamento_crm_id` → `crm_orcamentos` (Comercial, CRM e serviços); `cml_formalizacoes.orcamento_externo_id` → `cml_orcamentos_externos` (Comercial, CRM e serviços); `cml_formalizacoes.responsavel_financeiro_id` → `parceiros` (Cadastros); `cml_formalizacoes.tabela_preco_id` → `tabelas_preco` (Movimentos (pedidos e notas de venda e compra)); `cml_participantes.parceiro_id` → `parceiros` (Cadastros); `cml_revisoes_tecnicas.ambiente_id` → `cml_ambientes` (Comercial, CRM e serviços).

### 5. srv_chamados e as tabelas que dependem dela

![srv_chamados e as tabelas que dependem dela](diagramas/comercial-5.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    srv_chamados {
        int id PK
        int coligada_id FK
        int filial_id FK
        int cliente_id FK
        int produto_id FK
        int servico_id FK
        int nf_origem_id FK
        int formalizacao_id FK
        int responsavel_id FK
        int politica_id FK
        int chamado_anterior_id FK
    }
    srv_orcamentos {
        int id PK
        int coligada_id FK
        int filial_id FK
        int cliente_id FK
        int chamado_id FK
    }
    ptl_avaliacoes {
        int id PK
        int conta_id FK
        int parceiro_id FK
        int coligada_id FK
        int movimento_id FK
        int chamado_id FK
        int chamado_gerado_id FK
    }
    srv_chamado_eventos {
        int id PK
        int chamado_id FK
    }
    srv_escalonamentos {
        int id PK
        int chamado_id FK
    }
    srv_garantia_ocorrencias {
        int id PK
        int garantia_id FK
        int chamado_id FK
    }
    srv_chamados |o--o{ srv_chamados : "chamado_anterior_id"
    srv_chamados |o--o{ srv_orcamentos : "chamado_id"
    srv_chamados |o--o{ ptl_avaliacoes : "chamado_gerado_id"
    srv_chamados |o--o{ ptl_avaliacoes : "chamado_id"
    srv_chamados ||--o{ srv_chamado_eventos : "chamado_id"
    srv_chamados ||--o{ srv_escalonamentos : "chamado_id"
    srv_chamados |o--o{ srv_garantia_ocorrencias : "chamado_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ptl_avaliacoes.conta_id` → `ptl_contas` (Comercial, CRM e serviços); `ptl_avaliacoes.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `ptl_avaliacoes.parceiro_id` → `parceiros` (Cadastros); `srv_chamados.cliente_id` → `parceiros` (Cadastros); `srv_chamados.formalizacao_id` → `cml_formalizacoes` (Comercial, CRM e serviços); `srv_chamados.nf_origem_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `srv_chamados.politica_id` → `srv_sla_politicas` (Comercial, CRM e serviços); `srv_chamados.produto_id` → `produtos` (Cadastros); `srv_chamados.servico_id` → `srv_catalogo` (Comercial, CRM e serviços); `srv_garantia_ocorrencias.garantia_id` → `srv_garantias` (Comercial, CRM e serviços); `srv_orcamentos.cliente_id` → `parceiros` (Cadastros).

### 6. crm_canais e as tabelas que dependem dela

![crm_canais e as tabelas que dependem dela](diagramas/comercial-6.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    crm_canais {
        int id PK
        int coligada_id FK
    }
    crm_catalogos {
        int id PK
        int coligada_id FK
        int canal_id FK
        int tabela_preco_id FK
        int condicao_pagamento_id FK
    }
    crm_equipes {
        int id PK
        int coligada_id FK
        int canal_id FK
        int regiao_id FK
        int gerente_id FK
    }
    crm_oportunidades {
        int id PK
        int coligada_id FK
        int filial_id FK
        int cliente_id FK
        int lead_id FK
        int vendedor_id FK
        int equipe_id FK
        int canal_id FK
        int estagio_id FK
        int tabela_preco_id FK
        int movimento_id FK
    }
    crm_orcamentos {
        int id PK
        int coligada_id FK
        int filial_id FK
        int orcamento_anterior_id FK
        int oportunidade_id FK
        int cliente_id FK
        int vendedor_id FK
        int canal_id FK
        int tabela_preco_id FK
        int condicao_pagamento_id FK
        int aprovado_por FK
        int movimento_id FK
    }
    crm_leads {
        int id PK
        int coligada_id FK
        int filial_id FK
        int canal_id FK
        int vendedor_id FK
        int cliente_id FK
    }
    crm_simulacoes {
        int id PK
        int coligada_id FK
        int filial_id FK
        int cliente_id FK
        int canal_id FK
        int tabela_preco_id FK
        int usuario_id FK
    }
    crm_politicas_desconto {
        int id PK
        int coligada_id FK
        int produto_id FK
        int grupo_estoque_id FK
        int canal_id FK
    }
    crm_canais |o--o{ crm_catalogos : "canal_id"
    crm_canais |o--o{ crm_equipes : "canal_id"
    crm_canais |o--o{ crm_oportunidades : "canal_id"
    crm_equipes |o--o{ crm_oportunidades : "equipe_id"
    crm_leads |o--o{ crm_oportunidades : "lead_id"
    crm_canais |o--o{ crm_orcamentos : "canal_id"
    crm_oportunidades |o--o{ crm_orcamentos : "oportunidade_id"
    crm_orcamentos |o--o{ crm_orcamentos : "orcamento_anterior_id"
    crm_canais |o--o{ crm_leads : "canal_id"
    crm_canais |o--o{ crm_simulacoes : "canal_id"
    crm_canais |o--o{ crm_politicas_desconto : "canal_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `crm_catalogos.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `crm_catalogos.tabela_preco_id` → `tabelas_preco` (Movimentos (pedidos e notas de venda e compra)); `crm_equipes.regiao_id` → `regioes` (Cadastros); `crm_leads.cliente_id` → `parceiros` (Cadastros); `crm_leads.vendedor_id` → `vendedores` (Cadastros); `crm_oportunidades.cliente_id` → `parceiros` (Cadastros); `crm_oportunidades.estagio_id` → `crm_estagios` (Comercial, CRM e serviços); `crm_oportunidades.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `crm_oportunidades.tabela_preco_id` → `tabelas_preco` (Movimentos (pedidos e notas de venda e compra)); `crm_oportunidades.vendedor_id` → `vendedores` (Cadastros); `crm_orcamentos.cliente_id` → `parceiros` (Cadastros); `crm_orcamentos.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `crm_orcamentos.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `crm_orcamentos.tabela_preco_id` → `tabelas_preco` (Movimentos (pedidos e notas de venda e compra)); `crm_orcamentos.vendedor_id` → `vendedores` (Cadastros); `crm_politicas_desconto.grupo_estoque_id` → `grupos_estoque` (Cadastros); `crm_politicas_desconto.produto_id` → `produtos` (Cadastros); `crm_simulacoes.cliente_id` → `parceiros` (Cadastros); `crm_simulacoes.tabela_preco_id` → `tabelas_preco` (Movimentos (pedidos e notas de venda e compra)).

### 7. ptl_contas e as tabelas que dependem dela

![ptl_contas e as tabelas que dependem dela](diagramas/comercial-7.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ptl_contas {
        int id PK
        int parceiro_id FK
        int coligada_id FK
        int filial_id FK
        int convidado_por FK
    }
    ptl_carrinhos {
        int id PK
        int conta_id FK
        int cupom_id FK
        int endereco_entrega_id FK
    }
    ptl_devolucoes {
        int id PK
        int conta_id FK
        int parceiro_id FK
        int movimento_id FK
        int devolucao_movimento_id FK
        int decidido_por FK
    }
    ptl_pedidos {
        int id PK
        int conta_id FK
        int carrinho_id FK
        int movimento_id FK,UK
        int cupom_id FK
        int transportadora_id FK
    }
    ptl_alteracoes_cadastro {
        int id PK
        int conta_id FK
        int parceiro_id FK
        int decidido_por FK
    }
    ptl_pre_cadastros {
        int id PK
        int parceiro_id FK
        int conta_id FK
        int decidido_por FK
    }
    ptl_sessoes {
        int id PK
        varchar jti UK
        int conta_id FK
    }
    ptl_contas ||--o{ ptl_carrinhos : "conta_id"
    ptl_contas ||--o{ ptl_devolucoes : "conta_id"
    ptl_carrinhos ||--o{ ptl_pedidos : "carrinho_id"
    ptl_contas ||--o{ ptl_pedidos : "conta_id"
    ptl_contas ||--o{ ptl_alteracoes_cadastro : "conta_id"
    ptl_contas |o--o{ ptl_pre_cadastros : "conta_id"
    ptl_contas ||--o{ ptl_sessoes : "conta_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ptl_alteracoes_cadastro.parceiro_id` → `parceiros` (Cadastros); `ptl_carrinhos.cupom_id` → `ptl_cupons` (Comercial, CRM e serviços); `ptl_carrinhos.endereco_entrega_id` → `cad_enderecos` (Cadastros); `ptl_contas.parceiro_id` → `parceiros` (Cadastros); `ptl_devolucoes.devolucao_movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `ptl_devolucoes.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `ptl_devolucoes.parceiro_id` → `parceiros` (Cadastros); `ptl_pedidos.cupom_id` → `ptl_cupons` (Comercial, CRM e serviços); `ptl_pedidos.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `ptl_pedidos.transportadora_id` → `parceiros` (Cadastros); `ptl_pre_cadastros.parceiro_id` → `parceiros` (Cadastros).

### 8. srv_catalogo e as tabelas que dependem dela

![srv_catalogo e as tabelas que dependem dela](diagramas/comercial-8.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    srv_catalogo {
        int id PK
        int coligada_id FK
        int checklist_id FK
    }
    srv_garantias {
        int id PK
        int coligada_id FK
        int cliente_id FK
        int servico_id FK
        int produto_id FK
    }
    srv_catalogo_componentes {
        int id PK
        int servico_id FK
        int produto_id FK
    }
    srv_faturamento_itens {
        int id PK
        int faturamento_id FK
        int servico_id FK
        int produto_id FK
    }
    srv_orcamento_itens {
        int id PK
        int orcamento_id FK
        int servico_id FK
        int produto_id FK
    }
    srv_catalogo |o--o{ srv_garantias : "servico_id"
    srv_catalogo ||--o{ srv_catalogo_componentes : "servico_id"
    srv_catalogo |o--o{ srv_faturamento_itens : "servico_id"
    srv_catalogo |o--o{ srv_orcamento_itens : "servico_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `srv_catalogo.checklist_id` → `srv_checklists` (Comercial, CRM e serviços); `srv_catalogo_componentes.produto_id` → `produtos` (Cadastros); `srv_faturamento_itens.faturamento_id` → `srv_faturamentos` (Comercial, CRM e serviços); `srv_faturamento_itens.produto_id` → `produtos` (Cadastros); `srv_garantias.cliente_id` → `parceiros` (Cadastros); `srv_garantias.produto_id` → `produtos` (Cadastros); `srv_orcamento_itens.orcamento_id` → `srv_orcamentos` (Comercial, CRM e serviços); `srv_orcamento_itens.produto_id` → `produtos` (Cadastros).

### 9. cml_marcas e as tabelas que dependem dela

![cml_marcas e as tabelas que dependem dela](diagramas/comercial-9.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cml_marcas {
        int id PK
        varchar codigo UK
        int coligada_id FK
        int fornecedor_padrao_id FK
    }
    cml_ambientes {
        int id PK
        int dossie_id FK
        int marca_id FK
    }
    cml_orcamentos_externos {
        int id PK
        int sistema_id FK
        int cliente_id FK
        int marca_id FK
    }
    cml_politicas_comissao {
        int id PK
        int marca_id FK
    }
    cml_marcas |o--o{ cml_ambientes : "marca_id"
    cml_marcas |o--o{ cml_orcamentos_externos : "marca_id"
    cml_marcas |o--o{ cml_politicas_comissao : "marca_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cml_ambientes.dossie_id` → `cml_dossies` (Comercial, CRM e serviços); `cml_marcas.fornecedor_padrao_id` → `parceiros` (Cadastros); `cml_orcamentos_externos.cliente_id` → `parceiros` (Cadastros); `cml_orcamentos_externos.sistema_id` → `int_sistemas` (Integrações e importações).

### 10. srv_garantias e as tabelas que dependem dela

![srv_garantias e as tabelas que dependem dela](diagramas/comercial-10.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    srv_garantias {
        int id PK
        int coligada_id FK
        int cliente_id FK
        int servico_id FK
        int produto_id FK
    }
    crm_garantias_item {
        int id PK
        int coligada_id FK
        int nota_id FK
        int movimento_item_id FK,UK
        int garantia_id FK
        int politica_id FK
    }
    srv_garantias ||--o{ crm_garantias_item : "garantia_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `crm_garantias_item.movimento_item_id` → `movimento_itens` (Movimentos (pedidos e notas de venda e compra)); `crm_garantias_item.nota_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `crm_garantias_item.politica_id` → `crm_politicas_garantia` (Comercial, CRM e serviços); `srv_garantias.cliente_id` → `parceiros` (Cadastros); `srv_garantias.produto_id` → `produtos` (Cadastros); `srv_garantias.servico_id` → `srv_catalogo` (Comercial, CRM e serviços).

### 11. cml_dossies e as tabelas que dependem dela

![cml_dossies e as tabelas que dependem dela](diagramas/comercial-11.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cml_dossies {
        int id PK
        int coligada_id FK
        varchar codigo UK
        int cliente_id FK
        int arquiteto_id FK
        int responsavel_comercial_id FK
    }
    cml_dossie_especificadores {
        int id PK
        int dossie_id FK
        int parceiro_id FK
    }
    cml_dossies ||--o{ cml_dossie_especificadores : "dossie_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cml_dossie_especificadores.parceiro_id` → `parceiros` (Cadastros); `cml_dossies.arquiteto_id` → `parceiros` (Cadastros); `cml_dossies.cliente_id` → `parceiros` (Cadastros).

### 12. crm_catalogos e as tabelas que dependem dela

![crm_catalogos e as tabelas que dependem dela](diagramas/comercial-12.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    crm_catalogos {
        int id PK
        int coligada_id FK
        int canal_id FK
        int tabela_preco_id FK
        int condicao_pagamento_id FK
    }
    crm_catalogo_clientes {
        int id PK
        int catalogo_id FK
        int cliente_id FK
    }
    crm_catalogo_itens {
        int id PK
        int catalogo_id FK
        int produto_id FK
    }
    crm_pedidos_b2b {
        int id PK
        int catalogo_id FK
        int filial_id FK
        int cliente_id FK
        int movimento_id FK
    }
    crm_catalogos ||--o{ crm_catalogo_clientes : "catalogo_id"
    crm_catalogos ||--o{ crm_catalogo_itens : "catalogo_id"
    crm_catalogos ||--o{ crm_pedidos_b2b : "catalogo_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `crm_catalogo_clientes.cliente_id` → `parceiros` (Cadastros); `crm_catalogo_itens.produto_id` → `produtos` (Cadastros); `crm_catalogos.canal_id` → `crm_canais` (Comercial, CRM e serviços); `crm_catalogos.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `crm_catalogos.tabela_preco_id` → `tabelas_preco` (Movimentos (pedidos e notas de venda e compra)); `crm_pedidos_b2b.cliente_id` → `parceiros` (Cadastros); `crm_pedidos_b2b.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)).

### 13. crm_equipes e as tabelas que dependem dela

![crm_equipes e as tabelas que dependem dela](diagramas/comercial-13.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    crm_equipes {
        int id PK
        int coligada_id FK
        int canal_id FK
        int regiao_id FK
        int gerente_id FK
    }
    crm_equipe_membros {
        int id PK
        int equipe_id FK
        int vendedor_id FK
    }
    crm_metas {
        int id PK
        int coligada_id FK
        int vendedor_id FK
        int equipe_id FK
    }
    crm_equipes ||--o{ crm_equipe_membros : "equipe_id"
    crm_equipes |o--o{ crm_metas : "equipe_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `crm_equipe_membros.vendedor_id` → `vendedores` (Cadastros); `crm_equipes.canal_id` → `crm_canais` (Comercial, CRM e serviços); `crm_equipes.regiao_id` → `regioes` (Cadastros); `crm_metas.vendedor_id` → `vendedores` (Cadastros).

### 14. crm_oportunidades e as tabelas que dependem dela

![crm_oportunidades e as tabelas que dependem dela](diagramas/comercial-14.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    crm_oportunidades {
        int id PK
        int coligada_id FK
        int filial_id FK
        int cliente_id FK
        int lead_id FK
        int vendedor_id FK
        int equipe_id FK
        int canal_id FK
        int estagio_id FK
        int tabela_preco_id FK
        int movimento_id FK
    }
    crm_oportunidade_produtos {
        int id PK
        int oportunidade_id FK
        int produto_id FK
    }
    crm_oportunidades ||--o{ crm_oportunidade_produtos : "oportunidade_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `crm_oportunidade_produtos.produto_id` → `produtos` (Cadastros); `crm_oportunidades.canal_id` → `crm_canais` (Comercial, CRM e serviços); `crm_oportunidades.cliente_id` → `parceiros` (Cadastros); `crm_oportunidades.equipe_id` → `crm_equipes` (Comercial, CRM e serviços); `crm_oportunidades.estagio_id` → `crm_estagios` (Comercial, CRM e serviços); `crm_oportunidades.lead_id` → `crm_leads` (Comercial, CRM e serviços); `crm_oportunidades.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `crm_oportunidades.tabela_preco_id` → `tabelas_preco` (Movimentos (pedidos e notas de venda e compra)); `crm_oportunidades.vendedor_id` → `vendedores` (Cadastros).

### 15. crm_orcamentos e as tabelas que dependem dela

![crm_orcamentos e as tabelas que dependem dela](diagramas/comercial-15.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    crm_orcamentos {
        int id PK
        int coligada_id FK
        int filial_id FK
        int orcamento_anterior_id FK
        int oportunidade_id FK
        int cliente_id FK
        int vendedor_id FK
        int canal_id FK
        int tabela_preco_id FK
        int condicao_pagamento_id FK
        int aprovado_por FK
        int movimento_id FK
    }
    crm_orcamento_itens {
        int id PK
        int orcamento_id FK
        int produto_id FK
        int configuracao_id FK
    }
    crm_orcamentos |o--o{ crm_orcamentos : "orcamento_anterior_id"
    crm_orcamentos ||--o{ crm_orcamento_itens : "orcamento_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `crm_orcamento_itens.configuracao_id` → `int_configuracoes` (Inteligência (compromissos, riscos e promessas)); `crm_orcamento_itens.produto_id` → `produtos` (Cadastros); `crm_orcamentos.canal_id` → `crm_canais` (Comercial, CRM e serviços); `crm_orcamentos.cliente_id` → `parceiros` (Cadastros); `crm_orcamentos.condicao_pagamento_id` → `condicoes_pagamento` (Cadastros); `crm_orcamentos.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `crm_orcamentos.oportunidade_id` → `crm_oportunidades` (Comercial, CRM e serviços); `crm_orcamentos.tabela_preco_id` → `tabelas_preco` (Movimentos (pedidos e notas de venda e compra)); `crm_orcamentos.vendedor_id` → `vendedores` (Cadastros).

### 16. ptl_carrinhos e as tabelas que dependem dela

![ptl_carrinhos e as tabelas que dependem dela](diagramas/comercial-16.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ptl_carrinhos {
        int id PK
        int conta_id FK
        int cupom_id FK
        int endereco_entrega_id FK
    }
    ptl_carrinho_itens {
        int id PK
        int carrinho_id FK
        int produto_id FK
    }
    ptl_carrinhos ||--o{ ptl_carrinho_itens : "carrinho_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ptl_carrinho_itens.produto_id` → `produtos` (Cadastros); `ptl_carrinhos.conta_id` → `ptl_contas` (Comercial, CRM e serviços); `ptl_carrinhos.cupom_id` → `ptl_cupons` (Comercial, CRM e serviços); `ptl_carrinhos.endereco_entrega_id` → `cad_enderecos` (Cadastros).

### 17. srv_aceites e as tabelas que dependem dela

![srv_aceites e as tabelas que dependem dela](diagramas/comercial-17.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    srv_aceites {
        int id PK
        int os_id FK
        int solicitado_por_id FK
    }
    srv_aceite_documentos {
        int id PK
        int aceite_id FK
    }
    srv_aceite_ressalvas {
        int id PK
        int aceite_id FK
    }
    srv_aceites ||--o{ srv_aceite_documentos : "aceite_id"
    srv_aceites ||--o{ srv_aceite_ressalvas : "aceite_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `srv_aceites.os_id` → `srv_ordens` (Comercial, CRM e serviços).

### 18. crm_cargas e as tabelas que dependem dela

![crm_cargas e as tabelas que dependem dela](diagramas/comercial-18.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    crm_cargas {
        int id PK
        int filial_id FK
        int transportadora_id FK
    }
    crm_carga_notas {
        int id PK
        int carga_id FK
        int nota_id FK
    }
    crm_cargas ||--o{ crm_carga_notas : "carga_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `crm_carga_notas.nota_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `crm_cargas.transportadora_id` → `parceiros` (Cadastros).

### 19. crm_contratos e as tabelas que dependem dela

![crm_contratos e as tabelas que dependem dela](diagramas/comercial-19.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    crm_contratos {
        int id PK
        int coligada_id FK
        int filial_id FK
        int contrato_anterior_id FK
        int cliente_id FK
        int formalizacao_id FK
    }
    crm_contrato_reajustes {
        int id PK
        int contrato_id FK
        int usuario_id FK
    }
    crm_contratos |o--o{ crm_contratos : "contrato_anterior_id"
    crm_contratos ||--o{ crm_contrato_reajustes : "contrato_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `crm_contratos.cliente_id` → `parceiros` (Cadastros); `crm_contratos.formalizacao_id` → `cml_formalizacoes` (Comercial, CRM e serviços).

### 20. crm_separacoes e as tabelas que dependem dela

![crm_separacoes e as tabelas que dependem dela](diagramas/comercial-20.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    crm_separacoes {
        int id PK
        int filial_id FK
        int movimento_id FK
        int local_id FK
        int nota_id FK
    }
    crm_separacao_itens {
        int id PK
        int separacao_id FK
        int movimento_item_id FK
        int produto_id FK
    }
    crm_separacoes ||--o{ crm_separacao_itens : "separacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `crm_separacao_itens.movimento_item_id` → `movimento_itens` (Movimentos (pedidos e notas de venda e compra)); `crm_separacao_itens.produto_id` → `produtos` (Cadastros); `crm_separacoes.local_id` → `locais_estoque` (Estoque e logística); `crm_separacoes.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `crm_separacoes.nota_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)).

### 21. crm_simulacoes e as tabelas que dependem dela

![crm_simulacoes e as tabelas que dependem dela](diagramas/comercial-21.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    crm_simulacoes {
        int id PK
        int coligada_id FK
        int filial_id FK
        int cliente_id FK
        int canal_id FK
        int tabela_preco_id FK
        int usuario_id FK
    }
    crm_simulacao_cenarios {
        int id PK
        int simulacao_id FK
        int produto_id FK
    }
    crm_simulacoes ||--o{ crm_simulacao_cenarios : "simulacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `crm_simulacao_cenarios.produto_id` → `produtos` (Cadastros); `crm_simulacoes.canal_id` → `crm_canais` (Comercial, CRM e serviços); `crm_simulacoes.cliente_id` → `parceiros` (Cadastros); `crm_simulacoes.tabela_preco_id` → `tabelas_preco` (Movimentos (pedidos e notas de venda e compra)).

### 22. crm_trocas e as tabelas que dependem dela

![crm_trocas e as tabelas que dependem dela](diagramas/comercial-22.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    crm_trocas {
        int id PK
        int filial_id FK
        int nota_origem_id FK
        int cliente_id FK
        int devolucao_id FK
        int pedido_id FK
        int nota_nova_id FK
        int aprovado_por FK
    }
    crm_troca_itens {
        int id PK
        int troca_id FK
        int item_origem_id FK
        int produto_id FK
        int produto_novo_id FK
    }
    crm_trocas ||--o{ crm_troca_itens : "troca_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `crm_troca_itens.item_origem_id` → `movimento_itens` (Movimentos (pedidos e notas de venda e compra)); `crm_troca_itens.produto_id` → `produtos` (Cadastros); `crm_troca_itens.produto_novo_id` → `produtos` (Cadastros); `crm_trocas.cliente_id` → `parceiros` (Cadastros); `crm_trocas.devolucao_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `crm_trocas.nota_nova_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `crm_trocas.nota_origem_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `crm_trocas.pedido_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)).

### 23. ptl_avaliacoes e as tabelas que dependem dela

![ptl_avaliacoes e as tabelas que dependem dela](diagramas/comercial-23.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ptl_avaliacoes {
        int id PK
        int conta_id FK
        int parceiro_id FK
        int coligada_id FK
        int movimento_id FK
        int chamado_id FK
        int chamado_gerado_id FK
    }
    ptl_avaliacao_respostas {
        int id PK
        int avaliacao_id FK
    }
    ptl_avaliacoes ||--o{ ptl_avaliacao_respostas : "avaliacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ptl_avaliacoes.chamado_gerado_id` → `srv_chamados` (Comercial, CRM e serviços); `ptl_avaliacoes.chamado_id` → `srv_chamados` (Comercial, CRM e serviços); `ptl_avaliacoes.conta_id` → `ptl_contas` (Comercial, CRM e serviços); `ptl_avaliacoes.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `ptl_avaliacoes.parceiro_id` → `parceiros` (Cadastros).

### 24. ptl_devolucoes e as tabelas que dependem dela

![ptl_devolucoes e as tabelas que dependem dela](diagramas/comercial-24.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ptl_devolucoes {
        int id PK
        int conta_id FK
        int parceiro_id FK
        int movimento_id FK
        int devolucao_movimento_id FK
        int decidido_por FK
    }
    ptl_devolucao_itens {
        int id PK
        int devolucao_id FK
        int movimento_item_id FK
    }
    ptl_devolucoes ||--o{ ptl_devolucao_itens : "devolucao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ptl_devolucao_itens.movimento_item_id` → `movimento_itens` (Movimentos (pedidos e notas de venda e compra)); `ptl_devolucoes.conta_id` → `ptl_contas` (Comercial, CRM e serviços); `ptl_devolucoes.devolucao_movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `ptl_devolucoes.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `ptl_devolucoes.parceiro_id` → `parceiros` (Cadastros).

### 25. ptl_gateways e as tabelas que dependem dela

![ptl_gateways e as tabelas que dependem dela](diagramas/comercial-25.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    ptl_gateways {
        int id PK
        int coligada_id FK,UK
        int conta_bancaria_id FK
    }
    ptl_pagamentos {
        int id PK
        int pedido_id FK,UK
        int coligada_id FK
        int titulo_id FK
        int cobranca_pix_id FK
        int boleto_id FK
        int gateway_id FK
        int baixa_id FK
    }
    ptl_gateways |o--o{ ptl_pagamentos : "gateway_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `ptl_gateways.conta_bancaria_id` → `contas_bancarias` (Financeiro, tesouraria e cobrança); `ptl_pagamentos.baixa_id` → `baixas` (Financeiro, tesouraria e cobrança); `ptl_pagamentos.boleto_id` → `cob_boletos` (Financeiro, tesouraria e cobrança); `ptl_pagamentos.cobranca_pix_id` → `cob_pix` (Financeiro, tesouraria e cobrança); `ptl_pagamentos.pedido_id` → `ptl_pedidos` (Comercial, CRM e serviços); `ptl_pagamentos.titulo_id` → `titulos` (Financeiro, tesouraria e cobrança).

### 26. srv_execucoes e as tabelas que dependem dela

![srv_execucoes e as tabelas que dependem dela](diagramas/comercial-26.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    srv_execucoes {
        int id PK
        int os_id FK
        int tecnico_id FK
        int checklist_id FK
    }
    srv_execucao_itens {
        int id PK
        int execucao_id FK
    }
    srv_execucoes ||--o{ srv_execucao_itens : "execucao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `srv_execucoes.checklist_id` → `srv_checklists` (Comercial, CRM e serviços); `srv_execucoes.os_id` → `srv_ordens` (Comercial, CRM e serviços); `srv_execucoes.tecnico_id` → `srv_tecnicos` (Comercial, CRM e serviços).

### 27. srv_os_atividades e as tabelas que dependem dela

![srv_os_atividades e as tabelas que dependem dela](diagramas/comercial-27.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    srv_os_atividades {
        int id PK
        int os_id FK
        int servico_id FK
    }
    srv_os_tarefas_campo {
        int id PK
        int atividade_id FK,UK
    }
    srv_os_atividades ||--o{ srv_os_tarefas_campo : "atividade_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `srv_os_atividades.os_id` → `srv_ordens` (Comercial, CRM e serviços); `srv_os_atividades.servico_id` → `srv_catalogo` (Comercial, CRM e serviços).

### 28. srv_os_materiais e as tabelas que dependem dela

![srv_os_materiais e as tabelas que dependem dela](diagramas/comercial-28.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    srv_os_materiais {
        int id PK
        int os_id FK
        int produto_id FK
        int substitui_produto_id FK
    }
    srv_os_material_lotes {
        int id PK
        int material_id FK
        int lote_id FK
    }
    srv_os_materiais ||--o{ srv_os_material_lotes : "material_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `srv_os_materiais.os_id` → `srv_ordens` (Comercial, CRM e serviços); `srv_os_materiais.produto_id` → `produtos` (Cadastros); `srv_os_materiais.substitui_produto_id` → `produtos` (Cadastros); `srv_os_material_lotes.lote_id` → `est_lotes` (Estoque e logística).

### 29. srv_triagens e as tabelas que dependem dela

![srv_triagens e as tabelas que dependem dela](diagramas/comercial-29.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    srv_triagens {
        int id PK
        int chamado_id FK,UK
        int garantia_id FK
        int tecnico_id FK
        int orcamento_id FK
        int os_id FK
    }
    srv_triagem_criterios {
        int id PK
        int triagem_id FK
    }
    srv_triagens ||--o{ srv_triagem_criterios : "triagem_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `srv_triagens.chamado_id` → `srv_chamados` (Comercial, CRM e serviços); `srv_triagens.garantia_id` → `srv_garantias` (Comercial, CRM e serviços); `srv_triagens.orcamento_id` → `srv_orcamentos` (Comercial, CRM e serviços); `srv_triagens.os_id` → `srv_ordens` (Comercial, CRM e serviços); `srv_triagens.tecnico_id` → `srv_tecnicos` (Comercial, CRM e serviços).

### 30. Tabelas sem ligação direta entre si: cml_lojas, crm_alcadas_desconto, crm_atividades…

![Tabelas sem ligação direta entre si: cml_lojas, crm_alcadas_desconto, crm_atividades…](diagramas/comercial-30.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cml_lojas {
        int id PK
        varchar codigo UK
        int filial_id FK
        int responsavel_id FK
    }
    crm_alcadas_desconto {
        int id PK
        int coligada_id FK
        int aprovador_id FK
    }
    crm_atividades {
        int id PK
        int coligada_id FK
        int usuario_id FK
    }
    crm_carteiras {
        int id PK
        int coligada_id FK
        int vendedor_id FK
        int cliente_id FK
    }
    crm_comissao_pagamentos {
        int id PK
        int coligada_id FK
        int filial_id FK
        int favorecido_id FK
        int usuario_id FK
    }
    crm_comissoes {
        int id PK
        int coligada_id FK
        int filial_id FK
    }
    crm_estagios {
        int id PK
        int coligada_id FK
    }
    crm_eventos {
        int id PK
        int coligada_id FK
        int usuario_id FK
    }
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `crm_carteiras.cliente_id` → `parceiros` (Cadastros); `crm_carteiras.vendedor_id` → `vendedores` (Cadastros); `crm_comissao_pagamentos.favorecido_id` → `parceiros` (Cadastros).

### 31. Tabelas sem ligação direta entre si: crm_faturamentos, crm_fichas_arquiteto, crm_politicas_garantia…

![Tabelas sem ligação direta entre si: crm_faturamentos, crm_fichas_arquiteto, crm_politicas_garantia…](diagramas/comercial-31.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    crm_faturamentos {
        int id PK
        int filial_id FK
        int nota_id FK
        int cliente_id FK
        int usuario_id FK
    }
    crm_fichas_arquiteto {
        int id PK
        int coligada_id FK
        int parceiro_id FK
    }
    crm_politicas_garantia {
        int id PK
        int coligada_id FK
        int produto_id FK
        int grupo_estoque_id FK
    }
    crm_reservas {
        int id PK
        int coligada_id FK
        int filial_id FK
        int cliente_id FK
        int produto_id FK
        int local_id FK
        int movimento_id FK
    }
    ptl_config {
        int id PK
        int coligada_id FK,UK
        int filial_id FK
        int tipo_pedido_id FK
        int tabela_preco_id FK
        int convenio_id FK
    }
    ptl_cupons {
        int id PK
        int coligada_id FK
    }
    srv_checklists {
        int id PK
        int coligada_id FK
    }
    srv_sla_politicas {
        int id PK
        int coligada_id FK
        int cliente_id FK
    }
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `crm_faturamentos.cliente_id` → `parceiros` (Cadastros); `crm_faturamentos.nota_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `crm_fichas_arquiteto.parceiro_id` → `parceiros` (Cadastros); `crm_politicas_garantia.grupo_estoque_id` → `grupos_estoque` (Cadastros); `crm_politicas_garantia.produto_id` → `produtos` (Cadastros); `crm_reservas.cliente_id` → `parceiros` (Cadastros); `crm_reservas.local_id` → `locais_estoque` (Estoque e logística); `crm_reservas.movimento_id` → `movimentos` (Movimentos (pedidos e notas de venda e compra)); `crm_reservas.produto_id` → `produtos` (Cadastros); `ptl_config.convenio_id` → `cob_convenios` (Financeiro, tesouraria e cobrança); `ptl_config.tabela_preco_id` → `tabelas_preco` (Movimentos (pedidos e notas de venda e compra)); `ptl_config.tipo_pedido_id` → `tipos_movimento` (Movimentos (pedidos e notas de venda e compra)); `srv_sla_politicas.cliente_id` → `parceiros` (Cadastros).

### 32. Tabelas sem ligação direta entre si: srv_tarefas_liberacao, srv_tecnicos

![Tabelas sem ligação direta entre si: srv_tarefas_liberacao, srv_tecnicos](diagramas/comercial-32.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    srv_tarefas_liberacao {
        int id PK
        int coligada_id FK
    }
    srv_tecnicos {
        int id PK
        int coligada_id FK
        int funcionario_id FK
        int local_id FK
    }
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `srv_tecnicos.funcionario_id` → `funcionarios` (RH e folha); `srv_tecnicos.local_id` → `locais_estoque` (Estoque e logística).

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `cml_dossie_especificadores` | `parceiro_id` | `parceiros` | Cadastros |
| `cml_dossies` | `arquiteto_id` | `parceiros` | Cadastros |
| `cml_dossies` | `cliente_id` | `parceiros` | Cadastros |
| `cml_execucoes` | `transportadora_id` | `parceiros` | Cadastros |
| `cml_formalizacao_itens` | `fornecedor_id` | `parceiros` | Cadastros |
| `cml_formalizacao_itens` | `produto_id` | `produtos` | Cadastros |
| `cml_formalizacoes` | `cliente_id` | `parceiros` | Cadastros |
| `cml_formalizacoes` | `condicao_pagamento_id` | `condicoes_pagamento` | Cadastros |
| `cml_formalizacoes` | `contratante_id` | `parceiros` | Cadastros |
| `cml_formalizacoes` | `destinatario_id` | `parceiros` | Cadastros |
| `cml_formalizacoes` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `cml_formalizacoes` | `responsavel_financeiro_id` | `parceiros` | Cadastros |
| `cml_formalizacoes` | `tabela_preco_id` | `tabelas_preco` | Movimentos (pedidos e notas de venda e compra) |
| `cml_marcas` | `fornecedor_padrao_id` | `parceiros` | Cadastros |
| `cml_orcamentos_externos` | `cliente_id` | `parceiros` | Cadastros |
| `cml_orcamentos_externos` | `sistema_id` | `int_sistemas` | Integrações e importações |
| `cml_participantes` | `parceiro_id` | `parceiros` | Cadastros |
| `crm_carga_notas` | `nota_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `crm_cargas` | `transportadora_id` | `parceiros` | Cadastros |
| `crm_carteiras` | `cliente_id` | `parceiros` | Cadastros |
| `crm_carteiras` | `vendedor_id` | `vendedores` | Cadastros |
| `crm_catalogo_clientes` | `cliente_id` | `parceiros` | Cadastros |
| `crm_catalogo_itens` | `produto_id` | `produtos` | Cadastros |
| `crm_catalogos` | `condicao_pagamento_id` | `condicoes_pagamento` | Cadastros |
| `crm_catalogos` | `tabela_preco_id` | `tabelas_preco` | Movimentos (pedidos e notas de venda e compra) |
| `crm_comissao_pagamentos` | `favorecido_id` | `parceiros` | Cadastros |
| `crm_contratos` | `cliente_id` | `parceiros` | Cadastros |
| `crm_equipe_membros` | `vendedor_id` | `vendedores` | Cadastros |
| `crm_equipes` | `regiao_id` | `regioes` | Cadastros |
| `crm_faturamentos` | `cliente_id` | `parceiros` | Cadastros |
| `crm_faturamentos` | `nota_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `crm_fichas_arquiteto` | `parceiro_id` | `parceiros` | Cadastros |
| `crm_garantias_item` | `movimento_item_id` | `movimento_itens` | Movimentos (pedidos e notas de venda e compra) |
| `crm_garantias_item` | `nota_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `crm_leads` | `cliente_id` | `parceiros` | Cadastros |
| `crm_leads` | `vendedor_id` | `vendedores` | Cadastros |
| `crm_metas` | `vendedor_id` | `vendedores` | Cadastros |
| `crm_oportunidade_produtos` | `produto_id` | `produtos` | Cadastros |
| `crm_oportunidades` | `cliente_id` | `parceiros` | Cadastros |
| `crm_oportunidades` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `crm_oportunidades` | `tabela_preco_id` | `tabelas_preco` | Movimentos (pedidos e notas de venda e compra) |
| `crm_oportunidades` | `vendedor_id` | `vendedores` | Cadastros |
| `crm_orcamento_itens` | `configuracao_id` | `int_configuracoes` | Inteligência (compromissos, riscos e promessas) |
| `crm_orcamento_itens` | `produto_id` | `produtos` | Cadastros |
| `crm_orcamentos` | `cliente_id` | `parceiros` | Cadastros |
| `crm_orcamentos` | `condicao_pagamento_id` | `condicoes_pagamento` | Cadastros |
| `crm_orcamentos` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `crm_orcamentos` | `tabela_preco_id` | `tabelas_preco` | Movimentos (pedidos e notas de venda e compra) |
| `crm_orcamentos` | `vendedor_id` | `vendedores` | Cadastros |
| `crm_pedidos_b2b` | `cliente_id` | `parceiros` | Cadastros |
| `crm_pedidos_b2b` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `crm_politicas_desconto` | `grupo_estoque_id` | `grupos_estoque` | Cadastros |
| `crm_politicas_desconto` | `produto_id` | `produtos` | Cadastros |
| `crm_politicas_garantia` | `grupo_estoque_id` | `grupos_estoque` | Cadastros |
| `crm_politicas_garantia` | `produto_id` | `produtos` | Cadastros |
| `crm_reservas` | `cliente_id` | `parceiros` | Cadastros |
| `crm_reservas` | `local_id` | `locais_estoque` | Estoque e logística |
| `crm_reservas` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `crm_reservas` | `produto_id` | `produtos` | Cadastros |
| `crm_separacao_itens` | `movimento_item_id` | `movimento_itens` | Movimentos (pedidos e notas de venda e compra) |
| `crm_separacao_itens` | `produto_id` | `produtos` | Cadastros |
| `crm_separacoes` | `local_id` | `locais_estoque` | Estoque e logística |
| `crm_separacoes` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `crm_separacoes` | `nota_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `crm_simulacao_cenarios` | `produto_id` | `produtos` | Cadastros |
| `crm_simulacoes` | `cliente_id` | `parceiros` | Cadastros |
| `crm_simulacoes` | `tabela_preco_id` | `tabelas_preco` | Movimentos (pedidos e notas de venda e compra) |
| `crm_troca_itens` | `item_origem_id` | `movimento_itens` | Movimentos (pedidos e notas de venda e compra) |
| `crm_troca_itens` | `produto_id` | `produtos` | Cadastros |
| `crm_troca_itens` | `produto_novo_id` | `produtos` | Cadastros |
| `crm_trocas` | `cliente_id` | `parceiros` | Cadastros |
| `crm_trocas` | `devolucao_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `crm_trocas` | `nota_nova_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `crm_trocas` | `nota_origem_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `crm_trocas` | `pedido_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `ptl_alteracoes_cadastro` | `parceiro_id` | `parceiros` | Cadastros |
| `ptl_avaliacoes` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `ptl_avaliacoes` | `parceiro_id` | `parceiros` | Cadastros |
| `ptl_carrinho_itens` | `produto_id` | `produtos` | Cadastros |
| `ptl_carrinhos` | `endereco_entrega_id` | `cad_enderecos` | Cadastros |
| `ptl_config` | `convenio_id` | `cob_convenios` | Financeiro, tesouraria e cobrança |
| `ptl_config` | `tabela_preco_id` | `tabelas_preco` | Movimentos (pedidos e notas de venda e compra) |
| `ptl_config` | `tipo_pedido_id` | `tipos_movimento` | Movimentos (pedidos e notas de venda e compra) |
| `ptl_contas` | `parceiro_id` | `parceiros` | Cadastros |
| `ptl_devolucao_itens` | `movimento_item_id` | `movimento_itens` | Movimentos (pedidos e notas de venda e compra) |
| `ptl_devolucoes` | `devolucao_movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `ptl_devolucoes` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `ptl_devolucoes` | `parceiro_id` | `parceiros` | Cadastros |
| `ptl_gateways` | `conta_bancaria_id` | `contas_bancarias` | Financeiro, tesouraria e cobrança |
| `ptl_pagamentos` | `baixa_id` | `baixas` | Financeiro, tesouraria e cobrança |
| `ptl_pagamentos` | `boleto_id` | `cob_boletos` | Financeiro, tesouraria e cobrança |
| `ptl_pagamentos` | `cobranca_pix_id` | `cob_pix` | Financeiro, tesouraria e cobrança |
| `ptl_pagamentos` | `titulo_id` | `titulos` | Financeiro, tesouraria e cobrança |
| `ptl_pedidos` | `movimento_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `ptl_pedidos` | `transportadora_id` | `parceiros` | Cadastros |
| `ptl_pre_cadastros` | `parceiro_id` | `parceiros` | Cadastros |
| `srv_catalogo_componentes` | `produto_id` | `produtos` | Cadastros |
| `srv_chamados` | `cliente_id` | `parceiros` | Cadastros |
| `srv_chamados` | `nf_origem_id` | `movimentos` | Movimentos (pedidos e notas de venda e compra) |
| `srv_chamados` | `produto_id` | `produtos` | Cadastros |
| `srv_faturamento_itens` | `produto_id` | `produtos` | Cadastros |
| `srv_faturamentos` | `condicao_pagamento_id` | `condicoes_pagamento` | Cadastros |
| `srv_faturamentos` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `srv_faturamentos` | `nfse_id` | `fis_nfse` | Fiscal |
| `srv_faturamentos` | `tomador_id` | `parceiros` | Cadastros |
| `srv_garantias` | `cliente_id` | `parceiros` | Cadastros |
| `srv_garantias` | `produto_id` | `produtos` | Cadastros |
| `srv_orcamento_itens` | `produto_id` | `produtos` | Cadastros |
| `srv_orcamentos` | `cliente_id` | `parceiros` | Cadastros |
| `srv_ordens` | `cliente_id` | `parceiros` | Cadastros |
| `srv_ordens` | `local_id` | `locais_estoque` | Estoque e logística |
| `srv_os_materiais` | `produto_id` | `produtos` | Cadastros |
| `srv_os_materiais` | `substitui_produto_id` | `produtos` | Cadastros |
| `srv_os_material_lotes` | `lote_id` | `est_lotes` | Estoque e logística |
| `srv_pesquisas_satisfacao` | `cliente_id` | `parceiros` | Cadastros |
| `srv_sla_politicas` | `cliente_id` | `parceiros` | Cadastros |
| `srv_tecnicos` | `funcionario_id` | `funcionarios` | RH e folha |
| `srv_tecnicos` | `local_id` | `locais_estoque` | Estoque e logística |
| `srv_visitas` | `cliente_id` | `parceiros` | Cadastros |
| `chat_conversas` | `dossie_id` | `cml_dossies` | Workflow e aprovações (entra) |
| `corp_filial_marcas` | `marca_id` | `cml_marcas` | Cadastros (entra) |
| `ctr_contratos` | `formalizacao_id` | `cml_formalizacoes` | Contratos e jurídico (entra) |
| `eng_ambientes` | `ambiente_comercial_id` | `cml_ambientes` | Engenharia (projetos executivos e obras) (entra) |
| `eng_contratos` | `dossie_id` | `cml_dossies` | Engenharia (projetos executivos e obras) (entra) |
| `eng_contratos` | `formalizacao_id` | `cml_formalizacoes` | Engenharia (projetos executivos e obras) (entra) |
| `int_compromissos` | `dossie_id` | `cml_dossies` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_grafo_versoes` | `dossie_id` | `cml_dossies` | Inteligência (compromissos, riscos e promessas) (entra) |
| `int_simulacoes` | `dossie_id` | `cml_dossies` | Inteligência (compromissos, riscos e promessas) (entra) |
| `prj_entrega_ressalvas` | `chamado_id` | `srv_chamados` | Projetos e obras (entra) |
| `ptl_avisos_embarque` | `conta_id` | `ptl_contas` | Compras e portal do solicitante (entra) |
| `ptl_documentos` | `conta_id` | `ptl_contas` | Compras e portal do solicitante (entra) |
| `ptl_notas_enviadas` | `conta_id` | `ptl_contas` | Compras e portal do solicitante (entra) |
| `ptl_ocorrencias` | `conta_id` | `ptl_contas` | Compras e portal do solicitante (entra) |

## Dicionário das tabelas

### cml_ambientes

Ambiente da obra (cozinha, banheiro, varanda…).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `dossie_id` | INTEGER | sim | FK → `cml_dossies.id` (ao excluir: CASCADE) · índice |  | Dossie → cml_dossies.id |
| `ordem` | INTEGER | sim |  | 1 | Ordem |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `area_m2` | NUMERIC(15, 4) | não |  |  | Area m2 |
| `marca_id` | INTEGER | não | FK → `cml_marcas.id` |  | Marca → cml_marcas.id |
| `situacao` | VARCHAR(14) | sim |  | EM_PROJETO | Situação. EM_PROJETO/APROVADO/REVISAO/ENTREGUE |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `origem_externa_id` | VARCHAR(80) | não |  |  | Origem externa. ambiente no Focco |

### cml_documentos

Documento que a formalização aponta — criado aqui ou **pertencente a outro sistema**.

Únicas em conjunto: (formalizacao_id, tipo, identificador)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `formalizacao_id` | INTEGER | sim | FK → `cml_formalizacoes.id` (ao excluir: CASCADE) · índice |  | Formalizacao → cml_formalizacoes.id |
| `tipo` | VARCHAR(20) | sim | · índice |  | Tipo. CONTRATO/TITULO/PEDIDO_COMPRA/NFE/MOVIMENTO/ORCAMENTO |
| `sistema_dono` | VARCHAR(12) | sim |  | ERP | Sistema dono. ERP/FOCCO/SALESFORCE/OUTRO |
| `identificador` | VARCHAR(80) | sim |  |  | Identificador |
| `registro_id` | INTEGER | não |  |  | Registro. id interno quando o documento é nosso |
| `valor` | NUMERIC(15, 2) | não |  |  | Valor |
| `data` | DATE | não |  |  | Data |
| `situacao` | VARCHAR(20) | não |  |  | Situação |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### cml_dossie_especificadores

Arquitetos e especificadores envolvidos no projeto (entram na comissão quando a política prevê).

Únicas em conjunto: (dossie_id, parceiro_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `dossie_id` | INTEGER | sim | FK → `cml_dossies.id` (ao excluir: CASCADE) · índice |  | Dossie → cml_dossies.id |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `papel` | VARCHAR(20) | sim |  | ESPECIFICADOR | Papel. ARQUITETO/ESPECIFICADOR/ENGENHEIRO |
| `percentual_indicado` | NUMERIC(7, 4) | não |  |  | Percentual indicado |

### cml_dossies

Dossiê comercial do projeto:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` · índice |  | Empresa (coligadas.id). Também enxergam o dossiê as empresas que têm formalização nele — cada uma só com as próprias formalizações. |
| `codigo` | VARCHAR(24) | sim | UK · índice |  | Código. IJP-2026-00125 |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente (parceiros.id) |
| `nome_projeto` | VARCHAR(150) | sim |  |  | Nome projeto |
| `tipo_projeto` | VARCHAR(20) | sim |  | RESIDENCIAL | Tipo projeto. RESIDENCIAL/CORPORATIVO/REFORMA |
| `endereco_obra` | VARCHAR(200) | não |  |  | Endereço obra |
| `cidade` | VARCHAR(80) | não |  |  | Cidade |
| `uf` | VARCHAR(2) | não |  |  | UF |
| `arquiteto_id` | INTEGER | não | FK → `parceiros.id` |  | Arquiteto → parceiros.id |
| `responsavel_comercial_id` | INTEGER | sim | FK → `usuarios.id` |  | Responsável comercial → usuarios.id |
| `previsao_conclusao` | DATE | não |  |  | Previsão conclusão |
| `observacao` | TEXT | não |  |  | Observação |
| `origem` | VARCHAR(12) | sim |  | MANUAL | Origem |
| `origem_externa_id` | VARCHAR(80) | não | · índice |  | Origem externa |
| `encerrado_em` | DATETIME | não |  |  | Encerrado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cml_eventos

Trilha da formalização:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `formalizacao_id` | INTEGER | sim | FK → `cml_formalizacoes.id` (ao excluir: CASCADE) · índice |  | Formalizacao → cml_formalizacoes.id |
| `data` | DATETIME | sim |  |  | Data |
| `setor` | VARCHAR(16) | sim |  | COMERCIAL | Setor |
| `acao` | VARCHAR(30) | sim |  |  | Acao |
| `estado_anterior` | VARCHAR(24) | não |  |  | Estado anterior |
| `estado_posterior` | VARCHAR(24) | sim |  |  | Estado posterior |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `motivo` | TEXT | não |  |  | Motivo |
| `visivel_cliente` | BOOLEAN | sim |  | True | Visivel cliente |

### cml_execucoes

Agenda e execução de entrega, montagem, instalação e assistência, com aceite do cliente.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `formalizacao_id` | INTEGER | sim | FK → `cml_formalizacoes.id` · índice |  | Formalizacao → cml_formalizacoes.id |
| `ambiente_id` | INTEGER | não | FK → `cml_ambientes.id` |  | Ambiente → cml_ambientes.id |
| `tipo` | VARCHAR(12) | sim | · índice |  | Tipo. ENTREGA/MONTAGEM/INSTALACAO/ASSISTENCIA/RETIRADA |
| `etapa` | INTEGER | sim |  | 1 | Etapa. entrega por etapas |
| `data_prevista` | DATE | não |  |  | Data prevista |
| `janela` | VARCHAR(40) | não |  |  | Janela. manhã/tarde, horário combinado |
| `data_execucao` | DATE | não |  |  | Data execucao |
| `prestador` | VARCHAR(120) | não |  |  | Prestador |
| `transportadora_id` | INTEGER | não | FK → `parceiros.id` |  | Transportadora → parceiros.id |
| `situacao` | VARCHAR(12) | sim |  | AGENDADA | Situação. AGENDADA / EXECUTADA / ACEITA / REAGENDADA / CANCELADA |
| `aceite_cliente` | VARCHAR(120) | não |  |  | Aceite cliente |
| `aceite_em` | DATETIME | não |  |  | Aceite em |
| `evidencia` | VARCHAR(255) | não |  |  | Evidencia |
| `ocorrencia` | VARCHAR(255) | não |  |  | Ocorrencia |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cml_formalizacao_itens

Item da venda, sempre ligado a um ambiente quando o fluxo trabalha por ambiente.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `formalizacao_id` | INTEGER | sim | FK → `cml_formalizacoes.id` (ao excluir: CASCADE) · índice |  | Formalizacao → cml_formalizacoes.id |
| `item` | INTEGER | sim |  |  | Item |
| `ambiente_id` | INTEGER | não | FK → `cml_ambientes.id` |  | Ambiente → cml_ambientes.id |
| `produto_id` | INTEGER | não | FK → `produtos.id` |  | Produto (produtos.id) |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `acabamento` | VARCHAR(80) | não |  |  | Acabamento |
| `unidade` | VARCHAR(6) | sim |  | UN | Unidade |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `quantidade_por_embalagem` | NUMERIC(15, 4) | não |  |  | Quantidade por embalagem. revestimentos: conferência de embalagem, lote e tonalidade |
| `embalagens` | NUMERIC(15, 4) | não |  |  | Embalagens |
| `lote` | VARCHAR(30) | não |  |  | Lote |
| `tonalidade` | VARCHAR(30) | não |  |  | Tonalidade |
| `largura_cm` | NUMERIC(10, 2) | não |  |  | Largura cm. sob medida |
| `altura_cm` | NUMERIC(10, 2) | não |  |  | Altura cm |
| `profundidade_cm` | NUMERIC(10, 2) | não |  |  | Profundidade cm |
| `acionamento` | VARCHAR(40) | não |  |  | Acionamento |
| `medidas_aprovadas` | BOOLEAN | sim |  | False | Medidas aprovadas |
| `preco_tabela` | NUMERIC(15, 4) | sim |  | 0 | Preço tabela. preços e margem |
| `desconto_percentual` | NUMERIC(7, 4) | sim |  | 0 | Desconto percentual |
| `preco_negociado` | NUMERIC(15, 4) | sim |  | 0 | Preço negociado |
| `valor_total` | NUMERIC(15, 2) | sim |  | 0 | Valor total |
| `custo_unitario` | NUMERIC(15, 4) | não |  |  | Custo unitário |
| `tributos_estimados` | NUMERIC(15, 2) | sim |  | 0 | Tributos estimados |
| `frete_rateado` | NUMERIC(15, 2) | sim |  | 0 | Frete rateado |
| `comissao_estimada` | NUMERIC(15, 2) | sim |  | 0 | Comissão estimada |
| `margem_valor` | NUMERIC(15, 2) | sim |  | 0 | Margem valor |
| `margem_percentual` | NUMERIC(7, 4) | sim |  | 0 | Margem percentual |
| `origem_atendimento` | VARCHAR(11) | sim |  | ESTOQUE | Origem atendimento. atendimento |
| `fornecedor_id` | INTEGER | não | FK → `parceiros.id` |  | Fornecedor (parceiros.id) |
| `condicao_peca` | VARCHAR(40) | não |  |  | Condição peca. mostruário: estado da peça |
| `autorizacao_mostruario` | VARCHAR(120) | não |  |  | Autorizacao mostruario |
| `previsao_entrega` | DATE | não |  |  | Previsão entrega |
| `quantidade_reservada` | NUMERIC(15, 4) | sim |  | 0 | Quantidade reservada |
| `quantidade_comprada` | NUMERIC(15, 4) | sim |  | 0 | Quantidade comprada |
| `quantidade_entregue` | NUMERIC(15, 4) | sim |  | 0 | Quantidade entregue |
| `quantidade_aceita` | NUMERIC(15, 4) | sim |  | 0 | Quantidade aceita |
| `quantidade_avariada` | NUMERIC(15, 4) | sim |  | 0 | Quantidade avariada |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `external_quote_line_id` | VARCHAR(80) | não |  |  | External quote line |

### cml_formalizacoes

A venda formalizada de **uma marca** por **uma empresa emitente**, dentro de um dossiê.

Únicas em conjunto: (coligada_id, numero, versao)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id). empresa emitente |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `dossie_id` | INTEGER | sim | FK → `cml_dossies.id` · índice |  | Dossie → cml_dossies.id |
| `marca_id` | INTEGER | sim | FK → `cml_marcas.id` · índice |  | Marca → cml_marcas.id |
| `loja_id` | INTEGER | não | FK → `cml_lojas.id` |  | Loja → cml_lojas.id |
| `estado` | VARCHAR(24) | sim | · índice | RASCUNHO | Situação no fluxo |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente (parceiros.id). partes |
| `contratante_id` | INTEGER | não | FK → `parceiros.id` |  | Contratante → parceiros.id |
| `responsavel_financeiro_id` | INTEGER | não | FK → `parceiros.id` |  | Responsável financeiro → parceiros.id |
| `destinatario_id` | INTEGER | não | FK → `parceiros.id` |  | Destinatario → parceiros.id |
| `vendedor_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Vendedor (vendedores.id) |
| `contato_obra` | VARCHAR(120) | não |  |  | Contato obra |
| `origem` | VARCHAR(12) | sim |  | MANUAL | Origem. origem |
| `orcamento_externo_id` | INTEGER | não | FK → `cml_orcamentos_externos.id` |  | Orçamento externo → cml_orcamentos_externos.id |
| `origem_externa_id` | VARCHAR(80) | não | · índice |  | Origem externa |
| `orcamento_crm_id` | INTEGER | não | FK → `crm_orcamentos.id` · índice |  | Orçamento crm → crm_orcamentos.id. V10 AUT-008: orçamento interno (CRM) aceito que originou a formalização, com o hash da versão travada |
| `hash_orcamento` | VARCHAR(64) | não |  |  | Hash orçamento |
| `tabela_preco_id` | INTEGER | não | FK → `tabelas_preco.id` |  | Tabela preço → tabelas_preco.id. condições comerciais |
| `condicao_pagamento_id` | INTEGER | não | FK → `condicoes_pagamento.id` |  | Condição pagamento → condicoes_pagamento.id |
| `valor_bruto` | NUMERIC(15, 2) | sim |  | 0 | Valor bruto |
| `valor_desconto` | NUMERIC(15, 2) | sim |  | 0 | Valor desconto |
| `valor_liquido` | NUMERIC(15, 2) | sim |  | 0 | Valor líquido |
| `valor_frete` | NUMERIC(15, 2) | sim |  | 0 | Valor frete |
| `valor_entrada` | NUMERIC(15, 2) | sim |  | 0 | Valor entrada |
| `parcelas` | INTEGER | sim |  | 1 | Parcelas |
| `custo_total` | NUMERIC(15, 2) | sim |  | 0 | Custo total. custo e margem |
| `tributos_estimados` | NUMERIC(15, 2) | sim |  | 0 | Tributos estimados |
| `comissao_estimada` | NUMERIC(15, 2) | sim |  | 0 | Comissão estimada |
| `margem_valor` | NUMERIC(15, 2) | sim |  | 0 | Margem valor |
| `margem_percentual` | NUMERIC(7, 4) | sim |  | 0 | Margem percentual |
| `margem_aprovada_por` | INTEGER | não | FK → `usuarios.id` |  | Margem aprovada por → usuarios.id |
| `contrato_modelo` | VARCHAR(60) | não |  |  | Contrato modelo. contrato e liberações |
| `contrato_numero` | VARCHAR(40) | não | · índice |  | Contrato número |
| `contrato_origem` | VARCHAR(12) | não |  |  | Contrato origem. quem é o dono do contrato |
| `assinado_em` | DATE | não |  |  | Assinado em |
| `assinantes` | VARCHAR(255) | não |  |  | Assinantes |
| `liberacao_comercial_por` | INTEGER | não | FK → `usuarios.id` |  | Liberacao comercial por → usuarios.id |
| `liberacao_comercial_em` | DATETIME | não |  |  | Liberacao comercial em |
| `liberacao_comercial_parecer` | VARCHAR(255) | não |  |  | Liberacao comercial parecer |
| `liberacao_financeira_por` | INTEGER | não | FK → `usuarios.id` |  | Liberacao financeira por → usuarios.id |
| `liberacao_financeira_em` | DATETIME | não |  |  | Liberacao financeira em |
| `liberacao_financeira_parecer` | VARCHAR(255) | não |  |  | Liberacao financeira parecer |
| `liberada_producao_em` | DATETIME | não |  |  | Liberada produção em |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` |  | Movimento (movimentos.id). pedido de venda gerado |
| `pedido_compra_externo` | VARCHAR(40) | não |  |  | Pedido compra externo |
| `previsao_entrega` | DATE | não |  |  | Previsão entrega |
| `data_necessidade` | DATE | não |  |  | Data necessidade |
| `endereco_entrega` | VARCHAR(200) | não |  |  | Endereço entrega |
| `motivo` | VARCHAR(255) | não |  |  | Motivo. encerramento |
| `formalizacao_origem_id` | INTEGER | não | FK → `cml_formalizacoes.id` |  | Formalizacao origem → cml_formalizacoes.id. aditivo |
| `tipo_documento` | VARCHAR(14) | sim |  | VENDA | Tipo documento. VENDA/ADITIVO/COMPLEMENTAR/DISTRATO |
| `enviada_em` | DATETIME | não |  |  | Enviada em |
| `formalizada_em` | DATETIME | não |  |  | Formalizada em |
| `encerrada_em` | DATETIME | não |  |  | Encerrada em |
| `observacao` | TEXT | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cml_lojas

Ponto de venda. Pertence a uma filial (CNPJ) e pode operar mais de uma marca.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(20) | sim | UK · índice |  | Código |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `endereco` | VARCHAR(200) | não |  |  | Endereço |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cml_marcas

Marca do grupo (Portobello, Bontempo, Artefacto, Smart Design, Vallvé, Hunter Douglas…).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(20) | sim | UK · índice |  | Código |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `fluxo` | VARCHAR(12) | sim |  | MOBILIARIO | Fluxo |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id). empresa emitente padrão |
| `fornecedor_padrao_id` | INTEGER | não | FK → `parceiros.id` |  | Fornecedor padrao → parceiros.id |
| `sistema_origem` | VARCHAR(12) | sim |  | MANUAL | Sistema origem. SALESFORCE / FOCCO / MANUAL |
| `exige_ambientes` | BOOLEAN | não |  |  | Exige ambientes. ajustes do fluxo (vazio = usa o padrão do fluxo em fluxos.py) |
| `exige_medicao` | BOOLEAN | não |  |  | Exige medicao |
| `exige_revisao_tecnica` | BOOLEAN | não |  |  | Exige revisao tecnica |
| `exige_montagem` | BOOLEAN | não |  |  | Exige montagem |
| `exige_instalacao` | BOOLEAN | não |  |  | Exige instalacao |
| `exige_conferencia_lote` | BOOLEAN | não |  |  | Exige conferencia lote |
| `exige_medidas_item` | BOOLEAN | não |  |  | Exige medidas item |
| `exige_custo_para_margem` | BOOLEAN | não |  |  | Exige custo para margem |
| `entrada_antes_da_compra` | BOOLEAN | não |  |  | Entrada antes da compra |
| `permite_mostruario` | BOOLEAN | não |  |  | Permite mostruario |
| `margem_minima` | NUMERIC(7, 4) | não |  |  | Margem minima |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cml_medicoes

Medição em obra (sob medida, planejados):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `formalizacao_id` | INTEGER | sim | FK → `cml_formalizacoes.id` · índice |  | Formalizacao → cml_formalizacoes.id |
| `ambiente_id` | INTEGER | não | FK → `cml_ambientes.id` |  | Ambiente → cml_ambientes.id |
| `data_prevista` | DATE | não |  |  | Data prevista |
| `data_execucao` | DATE | não |  |  | Data execucao |
| `responsavel` | VARCHAR(120) | não |  |  | Responsável |
| `medidas` | TEXT | não |  |  | Medidas. JSON livre com as cotas |
| `situacao` | VARCHAR(10) | sim |  | PREVISTA | Situação. PREVISTA/EXECUTADA/APROVADA/REFEITA |
| `aprovada_por` | INTEGER | não | FK → `usuarios.id` |  | Aprovada por → usuarios.id |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cml_orcamentos_externos

Orçamento recebido de Salesforce, Focco ou outro sistema, preservado como veio (ERP-0303 do briefing).

Únicas em conjunto: (origem, external_quote_id, versao)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `origem` | VARCHAR(12) | sim | · índice |  | Origem |
| `sistema_id` | INTEGER | não | FK → `int_sistemas.id` |  | Sistema → int_sistemas.id |
| `external_quote_id` | VARCHAR(80) | sim | · índice |  | External quote |
| `versao` | VARCHAR(20) | sim |  | 1 | Versão |
| `external_account_id` | VARCHAR(80) | não |  |  | External account |
| `external_opportunity_id` | VARCHAR(80) | não |  |  | External opportunity |
| `external_project_id` | VARCHAR(80) | não |  |  | External project. projeto no Focco |
| `cliente_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente (parceiros.id) |
| `marca_id` | INTEGER | não | FK → `cml_marcas.id` |  | Marca → cml_marcas.id |
| `vendedor_externo` | VARCHAR(120) | não |  |  | Vendedor externo |
| `valor_total` | NUMERIC(15, 2) | sim |  | 0 | Valor total |
| `moeda` | VARCHAR(3) | sim |  | BRL | Moeda |
| `payload` | TEXT | sim |  |  | Payload. JSON original |
| `sync_status` | VARCHAR(12) | sim |  | SINCRONIZADO | Sync status. SINCRONIZADO / PENDENTE / DIVERGENTE / ERRO |
| `last_synced_at` | DATETIME | sim |  |  | Last synced at |
| `pendencias_cadastro` | TEXT | não |  |  | Pendencias cadastro. o que falta cadastrar para formalizar |
| `formalizacao_id` | INTEGER | não |  |  | Formalizacao. preenchido quando o rascunho é criado |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cml_participantes

Quem participa da venda e entra na comissão (vendedor, gerente, equipe, especificador).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `formalizacao_id` | INTEGER | sim | FK → `cml_formalizacoes.id` (ao excluir: CASCADE) · índice |  | Formalizacao → cml_formalizacoes.id |
| `papel` | VARCHAR(14) | sim |  |  | Papel. VENDEDOR/GERENTE/EQUIPE/ESPECIFICADOR/ARQUITETO |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `parceiro_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `percentual` | NUMERIC(7, 4) | sim |  | 0 | Percentual |
| `base_calculo` | VARCHAR(16) | sim |  | VALOR_LIQUIDO | Base calculo. VALOR_LIQUIDO/MARGEM |
| `gatilho` | VARCHAR(14) | sim |  | FORMALIZACAO | Gatilho. FORMALIZACAO/RECEBIMENTO/ENTREGA |
| `valor_previsto` | NUMERIC(15, 2) | sim |  | 0 | Valor previsto |
| `valor_apurado` | NUMERIC(15, 2) | sim |  | 0 | Valor apurado |
| `estado` | VARCHAR(10) | sim |  | PREVISTA | Situação no fluxo. PREVISTA/APURADA/PAGA/ESTORNADA |
| `apurada_em` | DATETIME | não |  |  | Apurada em |
| `observacao` | VARCHAR(255) | não |  |  | Observação |

### cml_pendencias

Pendência entre setores:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `formalizacao_id` | INTEGER | sim | FK → `cml_formalizacoes.id` (ao excluir: CASCADE) · índice |  | Formalizacao → cml_formalizacoes.id |
| `setor` | VARCHAR(16) | sim | · índice |  | Setor |
| `tipo` | VARCHAR(40) | sim |  |  | Tipo |
| `descricao` | VARCHAR(255) | sim |  |  | Descrição |
| `proxima_acao` | VARCHAR(255) | não |  |  | Proxima acao |
| `criticidade` | VARCHAR(8) | sim |  | MEDIA | Criticidade. BAIXA/MEDIA/ALTA/CRITICA |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `prazo` | DATE | não |  |  | Prazo |
| `estado` | VARCHAR(12) | sim | · índice | ABERTA | Situação no fluxo. ABERTA / EM_ANDAMENTO / RESOLVIDA / CANCELADA |
| `aberta_em` | DATETIME | sim |  |  | Aberta em |
| `assumida_por_id` | INTEGER | não | FK → `usuarios.id` |  | Assumida por → usuarios.id |
| `assumida_em` | DATETIME | não |  |  | Assumida em |
| `resolvida_por_id` | INTEGER | não | FK → `usuarios.id` |  | Resolvida por → usuarios.id |
| `resolvida_em` | DATETIME | não |  |  | Resolvida em |
| `resolucao` | VARCHAR(255) | não |  |  | Resolucao |
| `devolvida_para` | VARCHAR(16) | não |  |  | Devolvida para |

### cml_politicas_comissao

Política por marca e papel:

Únicas em conjunto: (marca_id, papel)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `marca_id` | INTEGER | não | FK → `cml_marcas.id` |  | Marca → cml_marcas.id. vazio = todas |
| `papel` | VARCHAR(14) | sim |  |  | Papel |
| `percentual` | NUMERIC(7, 4) | sim |  |  | Percentual |
| `base_calculo` | VARCHAR(16) | sim |  | VALOR_LIQUIDO | Base calculo |
| `gatilho` | VARCHAR(14) | sim |  | FORMALIZACAO | Gatilho |
| `margem_minima` | NUMERIC(7, 4) | não |  |  | Margem minima |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### cml_revisoes_tecnicas

Revisão de ambiente antes de liberar a fábrica (fluxo dos planejados / Focco Lojas).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `formalizacao_id` | INTEGER | sim | FK → `cml_formalizacoes.id` · índice |  | Formalizacao → cml_formalizacoes.id |
| `ambiente_id` | INTEGER | não | FK → `cml_ambientes.id` |  | Ambiente → cml_ambientes.id |
| `revisor_id` | INTEGER | não | FK → `usuarios.id` |  | Revisor → usuarios.id |
| `data` | DATE | não |  |  | Data |
| `situacao` | VARCHAR(12) | sim |  | PENDENTE | Situação. PENDENTE/APROVADA/DIVERGENTE |
| `checklist` | TEXT | não |  |  | Checklist |
| `divergencias` | TEXT | não |  |  | Divergencias |
| `exige_aditivo` | BOOLEAN | sim |  | False | Exige aditivo |
| `aditivo_id` | INTEGER | não | FK → `cml_formalizacoes.id` |  | Aditivo → cml_formalizacoes.id |
| `valor_divergencia` | NUMERIC(15, 2) | não |  |  | Valor divergencia |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_alcadas_desconto

Nível de aprovação: até quanto de desconto o aprovador daquele nível libera.

Únicas em conjunto: (coligada_id, nivel)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `nivel` | INTEGER | sim |  |  | Nivel |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `ate_percentual` | NUMERIC(5, 2) | sim |  |  | Ate percentual |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_atividades

Ligação, e-mail, reunião, visita ou tarefa de um lead ou de uma oportunidade.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `entidade` | VARCHAR(12) | sim | · índice |  | Entidade. LEAD / OPORTUNIDADE |
| `entidade_id` | INTEGER | sim | · índice |  | Entidade |
| `tipo` | VARCHAR(10) | sim |  |  | Tipo. LIGACAO/EMAIL/REUNIAO/VISITA/TAREFA/WHATSAPP |
| `assunto` | VARCHAR(160) | sim |  |  | Assunto |
| `data_prevista` | DATE | sim |  |  | Data prevista |
| `data_realizada` | DATE | não |  |  | Data realizada |
| `resultado` | VARCHAR(255) | não |  |  | Resultado |
| `estado` | VARCHAR(10) | sim |  | PENDENTE | Situação no fluxo. PENDENTE / REALIZADA / CANCELADA |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `hora_inicio` | VARCHAR(5) | não |  |  | Hora início. v5 13-01: horário na agenda; sobreposição só com exceção justificada |
| `hora_fim` | VARCHAR(5) | não |  |  | Hora fim |
| `justificativa_sobreposicao` | VARCHAR(255) | não |  |  | Justificativa sobreposicao |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_canais

Crm canais

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `tipo` | VARCHAR(16) | sim |  | LOJA | Tipo. LOJA/B2B/ECOMMERCE/REPRESENTANTE/INSIDE_SALES/MARKETPLACE |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_carga_notas

Crm carga notas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `carga_id` | INTEGER | sim | FK → `crm_cargas.id` (ao excluir: CASCADE) · índice |  | Carga → crm_cargas.id |
| `nota_id` | INTEGER | sim | FK → `movimentos.id` · índice |  | Nota → movimentos.id |
| `ordem` | INTEGER | sim |  | 1 | Ordem |
| `volumes` | INTEGER | sim |  | 1 | Volumes |
| `volumes_conferidos` | INTEGER | sim |  | 0 | Volumes conferidos |
| `peso` | NUMERIC(15, 4) | sim |  | 0 | Peso |
| `entregue_em` | DATETIME | não |  |  | Entregue em |
| `recebedor` | VARCHAR(120) | não |  |  | Recebedor |
| `ocorrencia` | VARCHAR(255) | não |  |  | Ocorrencia |

### crm_cargas

Carga da expedição comercial (romaneio):

Únicas em conjunto: (filial_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `data_prevista` | DATE | sim |  |  | Data prevista |
| `transportadora_id` | INTEGER | não | FK → `parceiros.id` |  | Transportadora → parceiros.id |
| `veiculo` | VARCHAR(20) | não |  |  | Veículo |
| `motorista` | VARCHAR(120) | não |  |  | Motorista |
| `capacidade_kg` | NUMERIC(15, 2) | não |  |  | Capacidade kg |
| `peso_total` | NUMERIC(15, 4) | sim |  | 0 | Peso total |
| `volumes_total` | INTEGER | sim |  | 0 | Volumes total |
| `lacre` | VARCHAR(30) | não |  |  | Lacre |
| `estado` | VARCHAR(10) | sim | · índice | MONTAGEM | Situação no fluxo. MONTAGEM / EXPEDIDA / ENTREGUE / CANCELADA |
| `expedida_em` | DATETIME | não |  |  | Expedida em |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_carteiras

Cliente na carteira de um vendedor.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `vendedor_id` | INTEGER | sim | FK → `vendedores.id` · índice |  | Vendedor (vendedores.id) |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente (parceiros.id) |
| `inicio` | DATE | sim |  |  | Início |
| `fim` | DATE | não |  |  | Fim |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_catalogo_clientes

Crm catalogo clientes

Únicas em conjunto: (catalogo_id, cliente_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `catalogo_id` | INTEGER | sim | FK → `crm_catalogos.id` (ao excluir: CASCADE) · índice |  | Catalogo → crm_catalogos.id |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` |  | Cliente (parceiros.id) |

### crm_catalogo_itens

Crm catalogo itens

Únicas em conjunto: (catalogo_id, produto_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `catalogo_id` | INTEGER | sim | FK → `crm_catalogos.id` (ao excluir: CASCADE) · índice |  | Catalogo → crm_catalogos.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `preco` | NUMERIC(15, 4) | não |  |  | Preço. vazio = preço da tabela do catálogo |
| `quantidade_minima` | NUMERIC(15, 4) | sim |  | 1 | Quantidade minima |
| `multiplo` | NUMERIC(15, 4) | sim |  | 1 | Multiplo |
| `destaque` | BOOLEAN | sim |  | False | Destaque |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |

### crm_catalogos

Catálogo B2B: vitrine de produtos com preço por catálogo, mínimos e múltiplos, para clientes habilitados.

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `canal_id` | INTEGER | não | FK → `crm_canais.id` |  | Canal → crm_canais.id |
| `tabela_preco_id` | INTEGER | não | FK → `tabelas_preco.id` |  | Tabela preço → tabelas_preco.id |
| `condicao_pagamento_id` | INTEGER | não | FK → `condicoes_pagamento.id` |  | Condição pagamento → condicoes_pagamento.id |
| `vigencia_inicio` | DATE | não |  |  | Vigência início |
| `vigencia_fim` | DATE | não |  |  | Vigência fim |
| `pedido_minimo` | NUMERIC(15, 2) | sim |  | 0 | Pedido mínimo |
| `estado` | VARCHAR(10) | sim |  | RASCUNHO | Situação no fluxo. RASCUNHO / PUBLICADO / ENCERRADO |
| `publicado_em` | DATETIME | não |  |  | Publicado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_comissao_pagamentos

Crm comissão pagamentos

Únicas em conjunto: (coligada_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `beneficiario_tipo` | VARCHAR(10) | sim |  |  | Beneficiario tipo |
| `beneficiario_id` | INTEGER | sim |  |  | Beneficiario |
| `beneficiario_nome` | VARCHAR(120) | sim |  |  | Beneficiario nome |
| `favorecido_id` | INTEGER | sim | FK → `parceiros.id` |  | Favorecido → parceiros.id |
| `vencimento` | DATE | sim |  |  | Vencimento |
| `valor_total` | NUMERIC(15, 2) | sim |  |  | Valor total |
| `estado` | VARCHAR(10) | sim |  | GERADO | Situação no fluxo. GERADO / CANCELADO |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_comissoes

Linha do extrato de comissão (venda, devolução, formalização ou ajuste) de um beneficiário.

Únicas em conjunto: (origem, origem_id, beneficiario_tipo, beneficiario_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | não | FK → `filiais.id` |  | Filial (filiais.id) |
| `competencia` | VARCHAR(7) | sim | · índice |  | Competencia |
| `beneficiario_tipo` | VARCHAR(10) | sim |  |  | Beneficiario tipo. VENDEDOR / USUARIO / PARCEIRO |
| `beneficiario_id` | INTEGER | sim | · índice |  | Beneficiario |
| `beneficiario_nome` | VARCHAR(120) | sim |  |  | Beneficiario nome |
| `origem` | VARCHAR(12) | sim |  |  | Origem. NOTA / DEVOLUCAO / FORMALIZACAO / AJUSTE |
| `origem_id` | INTEGER | sim |  |  | Origem |
| `documento` | VARCHAR(60) | sim |  |  | Documento |
| `base` | NUMERIC(15, 2) | sim |  |  | Base |
| `percentual` | NUMERIC(7, 4) | sim |  |  | Percentual |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `estado` | VARCHAR(10) | sim | · índice | A_PAGAR | Situação no fluxo. A_PAGAR / PAGA / ESTORNADA |
| `pagamento_id` | INTEGER | não |  |  | Pagamento |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_contrato_reajustes

Crm contrato reajustes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `crm_contratos.id` (ao excluir: CASCADE) · índice |  | Contrato → crm_contratos.id |
| `data` | DATE | sim |  |  | Data |
| `indice` | VARCHAR(8) | sim |  |  | Índice |
| `periodo` | VARCHAR(20) | não |  |  | Período. AAAA-MM a AAAA-MM |
| `percentual` | NUMERIC(9, 4) | sim |  |  | Percentual |
| `valor_anterior` | NUMERIC(15, 2) | sim |  |  | Valor anterior |
| `valor_novo` | NUMERIC(15, 2) | sim |  |  | Valor novo |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |

### crm_contratos

Contrato comercial com reajuste por índice e renovação (cada renovação é uma versão nova).

Únicas em conjunto: (coligada_id, numero, versao)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `contrato_anterior_id` | INTEGER | não | FK → `crm_contratos.id` |  | Contrato anterior → crm_contratos.id |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente (parceiros.id) |
| `formalizacao_id` | INTEGER | não | FK → `cml_formalizacoes.id` |  | Formalizacao → cml_formalizacoes.id |
| `objeto` | VARCHAR(255) | sim |  |  | Objeto |
| `valor_mensal` | NUMERIC(15, 2) | sim |  |  | Valor mensal |
| `inicio` | DATE | sim |  |  | Início |
| `fim` | DATE | sim |  |  | Fim |
| `indice` | VARCHAR(8) | sim |  | IPCA | Índice. IPCA / IGPM / INPC / FIXO / NENHUM |
| `percentual_fixo` | NUMERIC(7, 4) | não |  |  | Percentual fixo |
| `periodicidade_meses` | INTEGER | sim |  | 12 | Periodicidade meses |
| `proximo_reajuste` | DATE | não |  |  | Próximo reajuste |
| `renovacao_automatica` | BOOLEAN | sim |  | False | Renovacao automatica |
| `prazo_renovacao_meses` | INTEGER | sim |  | 12 | Prazo renovacao meses |
| `aviso_previo_dias` | INTEGER | sim |  | 30 | Aviso previo dias |
| `estado` | VARCHAR(10) | sim | · índice | VIGENTE | Situação no fluxo. VIGENTE/RENOVADO/ENCERRADO/CANCELADO |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_equipe_membros

Crm equipe membros

Únicas em conjunto: (equipe_id, vendedor_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `equipe_id` | INTEGER | sim | FK → `crm_equipes.id` (ao excluir: CASCADE) · índice |  | Equipe → crm_equipes.id |
| `vendedor_id` | INTEGER | sim | FK → `vendedores.id` · índice |  | Vendedor (vendedores.id) |
| `papel` | VARCHAR(10) | sim |  | VENDEDOR | Papel. VENDEDOR / LIDER |

### crm_equipes

Crm equipes

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `canal_id` | INTEGER | não | FK → `crm_canais.id` |  | Canal → crm_canais.id |
| `regiao_id` | INTEGER | não | FK → `regioes.id` |  | Região → regioes.id |
| `gerente_id` | INTEGER | não | FK → `usuarios.id` |  | Gerente → usuarios.id |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_estagios

Coluna do kanban de oportunidades.

Únicas em conjunto: (coligada_id, nome)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `ordem` | INTEGER | sim |  | 1 | Ordem |
| `nome` | VARCHAR(40) | sim |  |  | Nome |
| `probabilidade` | NUMERIC(5, 2) | sim |  | 0 | Probabilidade |
| `tipo` | VARCHAR(8) | sim |  | ABERTO | Tipo. ABERTO / GANHO / PERDIDO |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_eventos

Trilha comum do módulo:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `entidade` | VARCHAR(20) | sim | · índice |  | Entidade |
| `entidade_id` | INTEGER | sim | · índice |  | Entidade |
| `data` | DATETIME | sim |  |  | Data |
| `acao` | VARCHAR(30) | sim |  |  | Acao |
| `de` | VARCHAR(30) | não |  |  | De |
| `para` | VARCHAR(30) | não |  |  | Para |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `motivo` | TEXT | não |  |  | Motivo |

### crm_faturamentos

Registro do faturamento agrupado:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `nota_id` | INTEGER | sim | FK → `movimentos.id` |  | Nota → movimentos.id |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` |  | Cliente (parceiros.id) |
| `pedidos` | VARCHAR(255) | sim |  |  | Pedidos. ids separados por vírgula |
| `valor_total` | NUMERIC(15, 2) | sim |  |  | Valor total |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_fichas_arquiteto

V10-COM-05: relacionamento com o arquiteto/especificador (parceiro): preferências e próximo contato. As visitas ficam em crm_atividades (entidade PARCEIRO, tipo VISITA).

Únicas em conjunto: (coligada_id, parceiro_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `preferencias` | TEXT | não |  |  | Preferencias |
| `proximo_contato` | DATE | não |  |  | Próximo contato |
| `autoriza_dados` | BOOLEAN | sim |  | False | Autoriza dados. o parceiro autorizou guardar preferências |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_garantias_item

Garantia de um item vendido:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `nota_id` | INTEGER | sim | FK → `movimentos.id` · índice |  | Nota → movimentos.id |
| `movimento_item_id` | INTEGER | sim | FK UK → `movimento_itens.id` |  | Movimento item → movimento_itens.id |
| `garantia_id` | INTEGER | sim | FK → `srv_garantias.id` |  | Garantia → srv_garantias.id |
| `politica_id` | INTEGER | não | FK → `crm_politicas_garantia.id` |  | Politica → crm_politicas_garantia.id |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### crm_leads

Crm leads

Únicas em conjunto: (coligada_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | não | FK → `filiais.id` |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `nome` | VARCHAR(150) | sim |  |  | Nome |
| `empresa` | VARCHAR(150) | não |  |  | Empresa |
| `documento` | VARCHAR(14) | não | · índice |  | Documento |
| `email` | VARCHAR(160) | não | · índice |  | E-mail |
| `telefone` | VARCHAR(30) | não |  |  | Telefone |
| `origem` | VARCHAR(16) | sim |  | SITE | Origem. SITE/INDICACAO/FEIRA/REDES/ARQUITETO/OUTRO |
| `canal_id` | INTEGER | não | FK → `crm_canais.id` |  | Canal → crm_canais.id |
| `vendedor_id` | INTEGER | não | FK → `vendedores.id` |  | Vendedor (vendedores.id) |
| `cliente_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente (parceiros.id) |
| `interesse` | VARCHAR(255) | não |  |  | Interesse |
| `valor_estimado` | NUMERIC(15, 2) | sim |  | 0 | Valor estimado |
| `moeda` | VARCHAR(3) | sim |  | BRL | Moeda |
| `data_operacao` | DATE | sim |  |  | Data operação |
| `pontuacao` | INTEGER | sim |  | 0 | Pontuacao |
| `estado` | VARCHAR(16) | sim | · índice | NOVO | Situação no fluxo. NOVO / EM_QUALIFICACAO / QUALIFICADO / DESQUALIFICADO / CONVERTIDO |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `oportunidade_id` | INTEGER | não |  |  | Oportunidade |
| `campanha_id` | INTEGER | não | · índice |  | Campanha. V10-MKT-02: registro de Expansão (campanha) de origem |
| `evento_id` | INTEGER | não | · índice |  | Evento. V10-MKT-02: registro de Expansão (evento) de origem |
| `convertido_em` | DATETIME | não |  |  | Convertido em |
| `observacao` | TEXT | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_metas

Crm metas

Únicas em conjunto: (coligada_id, competencia, vendedor_id, equipe_id, indicador)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `competencia` | VARCHAR(7) | sim | · índice |  | Competencia. AAAA-MM |
| `vendedor_id` | INTEGER | não | FK → `vendedores.id` |  | Vendedor (vendedores.id) |
| `equipe_id` | INTEGER | não | FK → `crm_equipes.id` |  | Equipe → crm_equipes.id |
| `indicador` | VARCHAR(16) | sim |  | FATURAMENTO | Indicador. FATURAMENTO/MARGEM/PEDIDOS/NOVOS_CLIENTES |
| `valor_meta` | NUMERIC(15, 2) | sim |  |  | Valor meta |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_oportunidade_produtos

Crm oportunidade produtos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `oportunidade_id` | INTEGER | sim | FK → `crm_oportunidades.id` (ao excluir: CASCADE) · índice |  | Oportunidade → crm_oportunidades.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `preco_unitario` | NUMERIC(15, 4) | sim |  |  | Preço unitário |
| `desconto_percentual` | NUMERIC(5, 2) | sim |  | 0 | Desconto percentual |
| `valor_total` | NUMERIC(15, 2) | sim |  | 0 | Valor total |

### crm_oportunidades

Oportunidades de venda do CRM (funil por estágio).

Únicas em conjunto: (coligada_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `titulo` | VARCHAR(150) | sim |  |  | Título da oportunidade |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente (parceiros.id) |
| `lead_id` | INTEGER | não | FK → `crm_leads.id` |  | Lead → crm_leads.id |
| `vendedor_id` | INTEGER | não | FK → `vendedores.id` · índice |  | Vendedor (vendedores.id) |
| `equipe_id` | INTEGER | não | FK → `crm_equipes.id` |  | Equipe → crm_equipes.id |
| `canal_id` | INTEGER | não | FK → `crm_canais.id` |  | Canal → crm_canais.id |
| `estagio_id` | INTEGER | sim | FK → `crm_estagios.id` · índice |  | Estágio do funil (crm_estagios.id) |
| `valor_estimado` | NUMERIC(15, 2) | sim |  | 0 | Valor estimado |
| `probabilidade` | NUMERIC(5, 2) | sim |  | 0 | Probabilidade de ganho (%) |
| `data_fechamento_prevista` | DATE | não |  |  | Previsão de fechamento |
| `tabela_preco_id` | INTEGER | não | FK → `tabelas_preco.id` |  | Tabela preço → tabelas_preco.id |
| `moeda` | VARCHAR(3) | sim |  | BRL | Moeda |
| `estado` | VARCHAR(8) | sim | · índice | ABERTA | ABERTA, GANHA ou PERDIDA |
| `motivo_perda` | VARCHAR(255) | não |  |  | Motivo perda |
| `concorrente` | VARCHAR(120) | não |  |  | Concorrente |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` |  | Movimento (movimentos.id). pedido de venda gerado |
| `orcamento_id` | INTEGER | não |  |  | Orçamento |
| `fechada_em` | DATETIME | não |  |  | Fechada em |
| `observacao` | TEXT | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_orcamento_itens

Crm orçamento itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `orcamento_id` | INTEGER | sim | FK → `crm_orcamentos.id` (ao excluir: CASCADE) · índice |  | Orçamento → crm_orcamentos.id |
| `item` | INTEGER | sim |  |  | Item |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `preco_tabela` | NUMERIC(15, 4) | sim |  |  | Preço tabela |
| `desconto_percentual` | NUMERIC(5, 2) | sim |  | 0 | Desconto percentual |
| `preco_unitario` | NUMERIC(15, 4) | sim |  |  | Preço unitário |
| `valor_total` | NUMERIC(15, 2) | sim |  |  | Valor total |
| `custo_unitario` | NUMERIC(15, 4) | sim |  | 0 | Custo unitário |
| `margem_percentual` | NUMERIC(7, 2) | sim |  | 0 | Margem percentual |
| `situacao_desconto` | VARCHAR(10) | sim |  | LIVRE | Situação desconto. LIVRE / ALCADA |
| `configuracao_id` | INTEGER | não | FK → `int_configuracoes.id` |  | Configuracao → int_configuracoes.id. V10-COM-02: item vindo de uma configuração FECHADA do configurador (preço e hash congelados) |
| `hash_configuracao` | VARCHAR(64) | não |  |  | Hash configuracao |
| `memoria_calculo` | TEXT | não |  |  | Memoria calculo |

### crm_orcamentos

Orçamento próprio, com versões:

Únicas em conjunto: (coligada_id, numero, versao)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `orcamento_anterior_id` | INTEGER | não | FK → `crm_orcamentos.id` |  | Orçamento anterior → crm_orcamentos.id |
| `oportunidade_id` | INTEGER | não | FK → `crm_oportunidades.id` |  | Oportunidade → crm_oportunidades.id |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente (parceiros.id) |
| `vendedor_id` | INTEGER | não | FK → `vendedores.id` |  | Vendedor (vendedores.id) |
| `canal_id` | INTEGER | não | FK → `crm_canais.id` |  | Canal → crm_canais.id |
| `tabela_preco_id` | INTEGER | não | FK → `tabelas_preco.id` |  | Tabela preço → tabelas_preco.id |
| `condicao_pagamento_id` | INTEGER | não | FK → `condicoes_pagamento.id` |  | Condição pagamento → condicoes_pagamento.id |
| `data_operacao` | DATE | sim |  |  | Data operação |
| `validade` | DATE | sim |  |  | Validade |
| `moeda` | VARCHAR(3) | sim |  | BRL | Moeda |
| `estado` | VARCHAR(14) | sim | · índice | RASCUNHO | Situação no fluxo. RASCUNHO / EM_APROVACAO / ENVIADO / ACEITO / RECUSADO / SUBSTITUIDO / CONVERTIDO / CANCELADO |
| `valor_bruto` | NUMERIC(15, 2) | sim |  | 0 | Valor bruto |
| `valor_desconto` | NUMERIC(15, 2) | sim |  | 0 | Valor desconto |
| `valor_frete` | NUMERIC(15, 2) | sim |  | 0 | Valor frete |
| `valor_total` | NUMERIC(15, 2) | sim |  | 0 | Valor total |
| `custo_total` | NUMERIC(15, 2) | sim |  | 0 | Custo total |
| `margem_valor` | NUMERIC(15, 2) | sim |  | 0 | Margem valor |
| `margem_percentual` | NUMERIC(7, 2) | sim |  | 0 | Margem percentual |
| `maior_desconto` | NUMERIC(5, 2) | sim |  | 0 | Maior desconto |
| `nivel_alcada` | INTEGER | sim |  | 0 | Nivel alcada. 0 = dentro do desconto livre |
| `aprovado_por` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` |  | Movimento (movimentos.id) |
| `observacao` | TEXT | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_pedidos_b2b

Crm pedidos b2b

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `catalogo_id` | INTEGER | sim | FK → `crm_catalogos.id` · índice |  | Catalogo → crm_catalogos.id |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` |  | Cliente (parceiros.id) |
| `movimento_id` | INTEGER | sim | FK → `movimentos.id` |  | Movimento (movimentos.id) |
| `valor_total` | NUMERIC(15, 2) | sim |  |  | Valor total |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_politicas_desconto

Desconto livre (sem aprovação), máximo (acima dele a venda é recusada) e margem mínima.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `nome` | VARCHAR(80) | sim |  |  | Nome |
| `escopo` | VARCHAR(8) | sim |  | GERAL | Escopo. GERAL / PRODUTO / GRUPO / CANAL |
| `produto_id` | INTEGER | não | FK → `produtos.id` |  | Produto (produtos.id) |
| `grupo_estoque_id` | INTEGER | não | FK → `grupos_estoque.id` |  | Grupo estoque → grupos_estoque.id |
| `canal_id` | INTEGER | não | FK → `crm_canais.id` |  | Canal → crm_canais.id |
| `desconto_livre` | NUMERIC(5, 2) | sim |  | 0 | Desconto livre |
| `desconto_maximo` | NUMERIC(5, 2) | sim |  | 0 | Desconto máximo |
| `margem_minima` | NUMERIC(7, 2) | não |  |  | Margem minima |
| `vigencia_inicio` | DATE | não |  |  | Vigência início |
| `vigencia_fim` | DATE | não |  |  | Vigência fim |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_politicas_garantia

Prazo e cobertura da garantia de produto, por produto ou grupo de estoque.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `produto_id` | INTEGER | não | FK → `produtos.id` |  | Produto (produtos.id) |
| `grupo_estoque_id` | INTEGER | não | FK → `grupos_estoque.id` |  | Grupo estoque → grupos_estoque.id |
| `prazo_dias` | INTEGER | sim |  |  | Prazo dias |
| `base` | VARCHAR(8) | sim |  | EMISSAO | Base. EMISSAO / ENTREGA |
| `cobertura` | TEXT | sim |  |  | Cobertura |
| `exclusoes` | TEXT | não |  |  | Exclusoes |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_reservas

Reserva comercial com prazo:

Únicas em conjunto: (filial_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente (parceiros.id) |
| `produto_id` | INTEGER | sim | FK → `produtos.id` · índice |  | Produto (produtos.id) |
| `local_id` | INTEGER | sim | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `origem` | VARCHAR(12) | sim |  | AVULSA | Origem. AVULSA / ORCAMENTO / PEDIDO |
| `origem_id` | INTEGER | não |  |  | Origem |
| `validade` | DATE | sim | · índice |  | Validade |
| `prorrogacoes` | INTEGER | sim |  | 0 | Prorrogacoes |
| `estado` | VARCHAR(10) | sim | · índice | ATIVA | Situação no fluxo. ATIVA/CONSUMIDA/EXPIRADA/CANCELADA |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` |  | Movimento (movimentos.id). nota que consumiu |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_separacao_itens

Crm separacao itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `separacao_id` | INTEGER | sim | FK → `crm_separacoes.id` (ao excluir: CASCADE) · índice |  | Separacao → crm_separacoes.id |
| `movimento_item_id` | INTEGER | sim | FK → `movimento_itens.id` |  | Movimento item → movimento_itens.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `quantidade_solicitada` | NUMERIC(15, 4) | sim |  |  | Quantidade solicitada |
| `quantidade_separada` | NUMERIC(15, 4) | sim |  | 0 | Quantidade separada |
| `quantidade_conferida` | NUMERIC(15, 4) | sim |  | 0 | Quantidade conferida |
| `divergencia` | VARCHAR(255) | não |  |  | Divergencia |

### crm_separacoes

Picking do pedido de venda:

Únicas em conjunto: (filial_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `movimento_id` | INTEGER | sim | FK → `movimentos.id` · índice |  | Movimento (movimentos.id) |
| `local_id` | INTEGER | não | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `estado` | VARCHAR(12) | sim | · índice | ABERTA | Situação no fluxo. ABERTA / EM_SEPARACAO / SEPARADA / CONFERIDA / FATURADA / CANCELADA |
| `separador` | VARCHAR(120) | não |  |  | Separador |
| `conferente` | VARCHAR(120) | não |  |  | Conferente |
| `iniciada_em` | DATETIME | não |  |  | Iniciada em |
| `separada_em` | DATETIME | não |  |  | Separada em |
| `conferida_em` | DATETIME | não |  |  | Conferida em |
| `nota_id` | INTEGER | não | FK → `movimentos.id` |  | Nota → movimentos.id |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_simulacao_cenarios

Crm simulacao cenarios

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `simulacao_id` | INTEGER | sim | FK → `crm_simulacoes.id` (ao excluir: CASCADE) · índice |  | Simulacao → crm_simulacoes.id |
| `nome` | VARCHAR(60) | sim |  |  | Nome |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `preco_tabela` | NUMERIC(15, 4) | sim |  | 0 | Preço tabela |
| `desconto_percentual` | NUMERIC(5, 2) | sim |  | 0 | Desconto percentual |
| `preco_unitario` | NUMERIC(15, 4) | sim |  |  | Preço unitário |
| `custo_unitario` | NUMERIC(15, 4) | sim |  |  | Custo unitário |
| `aliquota_tributos` | NUMERIC(5, 2) | não |  |  | Alíquota tributos. vazio = calcula pela regra fiscal |
| `comissao_percentual` | NUMERIC(5, 2) | sim |  | 0 | Comissão percentual |
| `frete` | NUMERIC(15, 2) | sim |  | 0 | Frete |
| `receita` | NUMERIC(15, 2) | sim |  | 0 | Receita |
| `tributos` | NUMERIC(15, 2) | sim |  | 0 | Tributos |
| `comissao` | NUMERIC(15, 2) | sim |  | 0 | Comissão |
| `custo_total` | NUMERIC(15, 2) | sim |  | 0 | Custo total |
| `margem_valor` | NUMERIC(15, 2) | sim |  | 0 | Margem valor |
| `margem_percentual` | NUMERIC(7, 2) | sim |  | 0 | Margem percentual |
| `situacao_desconto` | VARCHAR(10) | sim |  | LIVRE | Situação desconto. LIVRE / ALCADA / BLOQUEADO |
| `nivel_alcada` | INTEGER | sim |  | 0 | Nivel alcada |
| `avisos` | VARCHAR(255) | não |  |  | Avisos |

### crm_simulacoes

Simulação avulsa de margem:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `descricao` | VARCHAR(150) | sim |  |  | Descrição |
| `cliente_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente (parceiros.id) |
| `uf_destino` | VARCHAR(2) | não |  |  | Uf destino |
| `canal_id` | INTEGER | não | FK → `crm_canais.id` |  | Canal → crm_canais.id |
| `tabela_preco_id` | INTEGER | não | FK → `tabelas_preco.id` |  | Tabela preço → tabelas_preco.id |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `cenario_escolhido_id` | INTEGER | não |  |  | Cenario escolhido |
| `observacao` | TEXT | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### crm_troca_itens

Crm troca itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `troca_id` | INTEGER | sim | FK → `crm_trocas.id` (ao excluir: CASCADE) · índice |  | Troca → crm_trocas.id |
| `item_origem_id` | INTEGER | sim | FK → `movimento_itens.id` |  | Item origem → movimento_itens.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `produto_novo_id` | INTEGER | sim | FK → `produtos.id` |  | Produto novo → produtos.id |
| `quantidade_nova` | NUMERIC(15, 4) | sim |  |  | Quantidade nova |
| `preco_novo` | NUMERIC(15, 4) | sim |  |  | Preço novo |

### crm_trocas

Troca: devolução da nota de origem + nova entrega (pedido e nota novos), com a diferença de valor.

Únicas em conjunto: (filial_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `nota_origem_id` | INTEGER | sim | FK → `movimentos.id` · índice |  | Nota origem → movimentos.id |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` |  | Cliente (parceiros.id) |
| `motivo` | VARCHAR(255) | sim |  |  | Motivo |
| `estado` | VARCHAR(10) | sim | · índice | ABERTA | Situação no fluxo. ABERTA/APROVADA/CONCLUIDA/CANCELADA |
| `devolucao_id` | INTEGER | não | FK → `movimentos.id` |  | Devolucao → movimentos.id |
| `pedido_id` | INTEGER | não | FK → `movimentos.id` |  | Pedido → movimentos.id |
| `nota_nova_id` | INTEGER | não | FK → `movimentos.id` |  | Nota nova → movimentos.id |
| `valor_devolvido` | NUMERIC(15, 2) | sim |  | 0 | Valor devolvido |
| `valor_novo` | NUMERIC(15, 2) | sim |  | 0 | Valor novo |
| `aprovado_por` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ptl_alteracoes_cadastro

Mudança de dado sensível pedida pelo parceiro no portal (razão social, IE, endereço fiscal, dados bancários):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `conta_id` | INTEGER | sim | FK → `ptl_contas.id` · índice |  | Conta → ptl_contas.id |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `dados` | TEXT | sim |  |  | Dados. JSON {campo: novo valor} |
| `justificativa` | VARCHAR(255) | não |  |  | Justificativa |
| `status` | VARCHAR(10) | sim | · índice | PENDENTE | Situação. PENDENTE / APROVADA / RECUSADA |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `decidido_por` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ptl_avaliacao_respostas

Ptl avaliacao respostas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `avaliacao_id` | INTEGER | sim | FK → `ptl_avaliacoes.id` (ao excluir: CASCADE) · índice |  | Avaliacao → ptl_avaliacoes.id |
| `data` | DATETIME | sim |  |  | Data |
| `autor` | VARCHAR(10) | sim |  |  | Autor. CLIENTE / EMPRESA |
| `responsavel` | VARCHAR(120) | sim |  |  | Responsável |
| `mensagem` | VARCHAR(1000) | sim |  |  | Mensagem |

### ptl_avaliacoes

Ptl avaliacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `conta_id` | INTEGER | sim | FK → `ptl_contas.id` · índice |  | Conta → ptl_contas.id |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `movimento_id` | INTEGER | não | FK → `movimentos.id` |  | Movimento (movimentos.id) |
| `chamado_id` | INTEGER | não | FK → `srv_chamados.id` |  | Chamado → srv_chamados.id |
| `nota` | INTEGER | sim |  |  | Nota. 1 a 5 |
| `comentario` | VARCHAR(1000) | não |  |  | Comentario |
| `categoria_problema` | VARCHAR(12) | não |  |  | Categoria problema. PRODUTO / ENTREGA / ATENDIMENTO / ... |
| `contato_preferido` | VARCHAR(10) | sim |  | EMAIL | Contato preferido. EMAIL / TELEFONE / WHATSAPP |
| `status` | VARCHAR(10) | sim | · índice | ABERTA | Situação. ABERTA / RESPONDIDA |
| `chamado_gerado_id` | INTEGER | não | FK → `srv_chamados.id` |  | Chamado gerado → srv_chamados.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ptl_carrinho_itens

Ptl carrinho itens

Únicas em conjunto: (carrinho_id, produto_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `carrinho_id` | INTEGER | sim | FK → `ptl_carrinhos.id` (ao excluir: CASCADE) · índice |  | Carrinho → ptl_carrinhos.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |

### ptl_carrinhos

Ptl carrinhos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `conta_id` | INTEGER | sim | FK → `ptl_contas.id` · índice |  | Conta → ptl_contas.id |
| `status` | VARCHAR(10) | sim | · índice | ABERTO | Situação. ABERTO / CONVERTIDO |
| `cupom_id` | INTEGER | não | FK → `ptl_cupons.id` |  | Cupom → ptl_cupons.id |
| `endereco_entrega_id` | INTEGER | não | FK → `cad_enderecos.id` |  | Endereço entrega → cad_enderecos.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ptl_config

Parâmetros do e-commerce por coligada (canal PORTAL).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK UK → `coligadas.id` |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `tipo_pedido_id` | INTEGER | não | FK → `tipos_movimento.id` |  | Tipo pedido → tipos_movimento.id |
| `tabela_preco_id` | INTEGER | não | FK → `tabelas_preco.id` |  | Tabela preço → tabelas_preco.id. sem perfil do cliente |
| `convenio_id` | INTEGER | não | FK → `cob_convenios.id` |  | Convenio → cob_convenios.id. 2ª via de boleto e Pix |
| `condicoes` | VARCHAR(200) | não |  |  | Condições. ids das condições aceitas no checkout (vazio = todas) |
| `valor_minimo_pedido` | NUMERIC(15, 2) | sim |  | 0 | Valor mínimo pedido |
| `prazo_entrega_dias` | INTEGER | sim |  | 3 | Prazo entrega dias. com estoque |
| `prazo_sem_estoque_dias` | INTEGER | sim |  | 15 | Prazo sem estoque dias |
| `dias_devolucao` | INTEGER | sim |  | 30 | Dias devolucao. prazo para pedir devolução a partir da NF |
| `aceita_autocadastro` | BOOLEAN | sim |  | True | Aceita autocadastro |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ptl_contas

Ptl contas

Únicas em conjunto: (tipo, email)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `tipo` | VARCHAR(10) | sim | · índice |  | Tipo. CLIENTE / FORNECEDOR |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id). empresa vendedora/contratante |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id). filial que atende pedidos e chamados |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `email` | VARCHAR(160) | sim |  |  | E-mail |
| `senha_hash` | VARCHAR(100) | não |  |  | Senha hash |
| `status` | VARCHAR(10) | sim | · índice | CONVIDADO | Situação |
| `convite_hash` | VARCHAR(64) | não | · índice |  | Convite hash. SHA-256 do link; o link não fica salvo |
| `convite_expira` | DATETIME | não |  |  | Convite expira |
| `tentativas_falhas` | INTEGER | sim |  | 0 | Tentativas falhas |
| `bloqueado_ate` | DATETIME | não |  |  | Bloqueado ate. bloqueio temporário por senha errada |
| `motivo_bloqueio` | VARCHAR(255) | não |  |  | Motivo bloqueio |
| `ultimo_acesso` | DATETIME | não |  |  | Último acesso |
| `termos_aceitos_em` | DATETIME | não |  |  | Termos aceitos em |
| `consentimento_marketing` | BOOLEAN | sim |  | False | Consentimento marketing |
| `convidado_por` | INTEGER | não | FK → `usuarios.id` |  | Convidado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ptl_cupons

Ptl cupons

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `descricao` | VARCHAR(120) | não |  |  | Descrição |
| `percentual` | NUMERIC(5, 2) | sim |  |  | Percentual |
| `valor_minimo` | NUMERIC(15, 2) | sim |  | 0 | Valor mínimo |
| `validade_inicio` | DATE | não |  |  | Validade início |
| `validade_fim` | DATE | não |  |  | Validade fim |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ptl_devolucao_itens

Ptl devolucao itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `devolucao_id` | INTEGER | sim | FK → `ptl_devolucoes.id` (ao excluir: CASCADE) · índice |  | Devolucao → ptl_devolucoes.id |
| `movimento_item_id` | INTEGER | sim | FK → `movimento_itens.id` |  | Movimento item → movimento_itens.id |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `resultado_inspecao` | VARCHAR(255) | não |  |  | Resultado inspeção |
| `aprovado` | BOOLEAN | não |  |  | Aprovado |

### ptl_devolucoes

Ptl devolucoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `conta_id` | INTEGER | sim | FK → `ptl_contas.id` · índice |  | Conta → ptl_contas.id |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente ou fornecedor (parceiros.id) |
| `movimento_id` | INTEGER | sim | FK → `movimentos.id` · índice |  | Movimento (movimentos.id). NF de venda de origem |
| `condicao_produto` | VARCHAR(14) | sim |  |  | Condição produto. LACRADO / ABERTO / USADO / AVARIADO |
| `forma_reembolso` | VARCHAR(10) | sim |  |  | Forma reembolso. CREDITO / ESTORNO / TROCA |
| `motivo` | VARCHAR(500) | sim |  |  | Motivo |
| `fotos` | TEXT | não |  |  | Fotos. JSON com até 5 URLs/arquivos |
| `status` | VARCHAR(16) | sim | · índice | SOLICITADA | Situação. SOLICITADA / APROVADA / APROVADA_PARCIAL / RECUSADA / CANCELADA |
| `parecer` | VARCHAR(500) | não |  |  | Parecer |
| `devolucao_movimento_id` | INTEGER | não | FK → `movimentos.id` |  | Devolucao movimento → movimentos.id |
| `decidido_por` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ptl_gateways

Gateway de cartão da coligada (Mercado Pago ou Asaas).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK UK → `coligadas.id` |  | Empresa (coligadas.id) |
| `provedor` | VARCHAR(14) | sim |  |  | Provedor. MERCADO_PAGO / ASAAS |
| `ambiente` | VARCHAR(10) | sim |  | SANDBOX | Ambiente. SANDBOX / PRODUCAO |
| `base_url` | VARCHAR(300) | sim |  |  | Base url |
| `chave_publica` | VARCHAR(200) | não |  |  | Chave publica. tokenização no navegador (SDK do gateway) |
| `segredos` | BLOB | não |  |  | Segredos. Fernet: access_token e segredo do webhook |
| `conta_bancaria_id` | INTEGER | sim | FK → `contas_bancarias.id` |  | Conta bancária ou caixa (contas_bancarias.id). onde o gateway liquida |
| `parcelas_maximas` | INTEGER | sim |  | 12 | Parcelas maximas |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ptl_pagamentos

Cobrança do pedido feita no checkout:

Únicas em conjunto: (gateway_id, id_externo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `pedido_id` | INTEGER | sim | FK UK → `ptl_pedidos.id` |  | Pedido → ptl_pedidos.id |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `forma` | VARCHAR(10) | sim |  |  | Forma. PIX / BOLETO / CARTAO |
| `titulo_id` | INTEGER | sim | FK → `titulos.id` · índice |  | Título (titulos.id) |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `cobranca_pix_id` | INTEGER | não | FK → `cob_pix.id` |  | Cobranca pix → cob_pix.id |
| `boleto_id` | INTEGER | não | FK → `cob_boletos.id` |  | Boleto → cob_boletos.id |
| `gateway_id` | INTEGER | não | FK → `ptl_gateways.id` |  | Gateway → ptl_gateways.id |
| `id_externo` | VARCHAR(60) | não |  |  | Id externo |
| `parcelas` | INTEGER | sim |  | 1 | Parcelas |
| `bandeira` | VARCHAR(20) | não |  |  | Bandeira |
| `ultimos_digitos` | VARCHAR(4) | não |  |  | Ultimos digitos |
| `autorizacao` | VARCHAR(40) | não |  |  | Autorizacao |
| `status` | VARCHAR(10) | sim | · índice | PENDENTE | Situação. PENDENTE / CONFIRMADO / RECUSADO / CANCELADO / ESTORNADO |
| `status_externo` | VARCHAR(40) | não |  |  | Status externo |
| `mensagem` | VARCHAR(300) | não |  |  | Mensagem |
| `confirmado_em` | DATETIME | não |  |  | Confirmado em |
| `baixa_id` | INTEGER | não | FK → `baixas.id` |  | Baixa → baixas.id |
| `valor_compensado` | NUMERIC(15, 2) | sim |  | 0 | Valor compensado. já aplicado nos títulos da NF |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ptl_pedidos

Checkout concluído: liga o pedido de venda (movimento) ao carrinho, ao pagamento escolhido e ao antifraude.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `conta_id` | INTEGER | sim | FK → `ptl_contas.id` · índice |  | Conta → ptl_contas.id |
| `carrinho_id` | INTEGER | sim | FK → `ptl_carrinhos.id` |  | Carrinho → ptl_carrinhos.id |
| `movimento_id` | INTEGER | sim | FK UK → `movimentos.id` |  | Movimento (movimentos.id) |
| `cupom_id` | INTEGER | não | FK → `ptl_cupons.id` |  | Cupom → ptl_cupons.id |
| `endereco_entrega` | VARCHAR(300) | sim |  |  | Endereço entrega |
| `endereco_cobranca` | VARCHAR(300) | não |  |  | Endereço cobranca |
| `transportadora_id` | INTEGER | não | FK → `parceiros.id` |  | Transportadora → parceiros.id |
| `prazo_frete_dias` | INTEGER | não |  |  | Prazo frete dias |
| `valor_frete` | NUMERIC(15, 2) | sim |  | 0 | Valor frete |
| `forma_pagamento` | VARCHAR(10) | sim |  |  | Forma pagamento. BOLETO / PIX / CARTAO |
| `token_pagamento` | VARCHAR(120) | não |  |  | Token pagamento. token do meio (nunca o número do cartão) |
| `parcelas` | INTEGER | sim |  | 1 | Parcelas |
| `status_pagamento` | VARCHAR(12) | sim |  | PENDENTE | Status pagamento. PENDENTE / AUTORIZADO |
| `antifraude` | VARCHAR(10) | sim |  | APROVADO | Antifraude. APROVADO / REVISAO |
| `antifraude_motivos` | TEXT | não |  |  | Antifraude motivos |
| `termos_aceitos_em` | DATETIME | sim |  |  | Termos aceitos em |
| `valor_final` | NUMERIC(15, 2) | sim |  | 0 | Valor final |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ptl_pre_cadastros

Cadastro feito pelo próprio cliente na página pública; vira parceiro e conta após a análise interna.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `tipo_pessoa` | VARCHAR(1) | sim |  |  | Tipo pessoa |
| `nome` | VARCHAR(150) | sim |  |  | Nome |
| `cpf_cnpj` | VARCHAR(14) | sim | · índice |  | Cpf cnpj |
| `email` | VARCHAR(160) | sim |  |  | E-mail |
| `telefone` | VARCHAR(30) | não |  |  | Telefone |
| `inscricao_estadual` | VARCHAR(20) | não |  |  | Inscrição estadual |
| `cep` | VARCHAR(8) | não |  |  | Cep |
| `logradouro` | VARCHAR(150) | sim |  |  | Logradouro |
| `numero` | VARCHAR(20) | não |  |  | Número |
| `complemento` | VARCHAR(80) | não |  |  | Complemento |
| `bairro` | VARCHAR(80) | não |  |  | Bairro |
| `cidade` | VARCHAR(80) | sim |  |  | Cidade |
| `uf` | VARCHAR(2) | sim |  |  | UF |
| `codigo_ibge` | VARCHAR(7) | não |  |  | Código ibge |
| `termos_aceitos_em` | DATETIME | sim |  |  | Termos aceitos em |
| `consentimento_marketing` | BOOLEAN | sim |  | False | Consentimento marketing |
| `ip` | VARCHAR(45) | não |  |  | Ip |
| `status` | VARCHAR(10) | sim | · índice | PENDENTE | Situação. PENDENTE / APROVADO / RECUSADO |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `parceiro_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `conta_id` | INTEGER | não | FK → `ptl_contas.id` |  | Conta → ptl_contas.id |
| `decidido_por` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ptl_sessoes

Ptl sessoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `jti` | VARCHAR(40) | sim | UK |  | Jti |
| `conta_id` | INTEGER | sim | FK → `ptl_contas.id` (ao excluir: CASCADE) · índice |  | Conta → ptl_contas.id |
| `escopo` | VARCHAR(20) | sim |  |  | Escopo. PORTAL_CLIENTE / PORTAL_FORNECEDOR |
| `criada_em` | DATETIME | sim |  |  | Criada em |
| `expira_em` | DATETIME | sim |  |  | Expira em |
| `ultimo_uso` | DATETIME | sim |  |  | Último uso |
| `ip` | VARCHAR(45) | não |  |  | Ip |
| `revogada` | BOOLEAN | sim |  | False | Revogada |

### srv_aceite_documentos

Srv aceite documentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `aceite_id` | INTEGER | sim | FK → `srv_aceites.id` (ao excluir: CASCADE) · índice |  | Aceite → srv_aceites.id |
| `tipo` | VARCHAR(30) | sim |  |  | Tipo. TERMO / FOTO / LAUDO / RELATORIO / OUTRO |
| `nome` | VARCHAR(200) | sim |  |  | Nome |
| `versao_doc` | INTEGER | sim |  | 1 | Versão doc |
| `sha256` | VARCHAR(64) | sim |  |  | Sha256 |
| `conteudo` | BLOB | sim |  |  | Conteudo |
| `enviado_em` | DATETIME | sim |  |  | Enviado em |

### srv_aceite_ressalvas

Srv aceite ressalvas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `aceite_id` | INTEGER | sim | FK → `srv_aceites.id` (ao excluir: CASCADE) · índice |  | Aceite → srv_aceites.id |
| `descricao` | TEXT | sim |  |  | Descrição |
| `acao` | TEXT | sim |  |  | Acao |
| `prazo` | DATE | sim |  |  | Prazo |
| `assinatura` | VARCHAR(120) | não |  |  | Assinatura. quem assumiu a ressalva |
| `estado` | VARCHAR(9) | sim |  | ABERTA | Situação no fluxo. ABERTA / RESOLVIDA |
| `evidencia` | TEXT | não |  |  | Evidencia |
| `resolvida_em` | DATETIME | não |  |  | Resolvida em |

### srv_aceites

Aceite do cliente (IJPX-012).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `os_id` | INTEGER | sim | FK → `srv_ordens.id` · índice |  | Os → srv_ordens.id |
| `tentativa` | INTEGER | sim |  | 1 | Tentativa |
| `status` | VARCHAR(10) | sim |  | SOLICITADO | Situação. SOLICITADO / DECIDIDO / PENDENCIAS / ENCERRADO |
| `responsavel_aceite` | VARCHAR(120) | não |  |  | Responsável aceite |
| `documento_responsavel` | VARCHAR(30) | não |  |  | Documento responsável |
| `data` | DATETIME | não |  |  | Data |
| `resultado` | VARCHAR(20) | não |  |  | Resultado. ACEITO / ACEITO_COM_RESSALVA / REJEITADO |
| `checklist` | JSON | sim |  | list | Checklist. [{item, resultado, foto_sha256}] |
| `assinatura_sha256` | VARCHAR(64) | não |  |  | Assinatura sha256 |
| `assinatura` | TEXT | não |  |  | Assinatura. imagem (data URL) ou nome digitado |
| `motivo` | TEXT | não |  |  | Motivo |
| `solicitado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### srv_acoes_offline

Ação do técnico enviada pela fila offline:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `chave` | VARCHAR(80) | sim | UK |  | Chave |
| `os_id` | INTEGER | sim | FK → `srv_ordens.id` · índice |  | Os → srv_ordens.id |
| `tipo` | VARCHAR(30) | sim |  |  | Tipo |
| `resultado` | VARCHAR(10) | sim |  |  | Resultado. OK / ERRO |
| `detalhe` | VARCHAR(300) | não |  |  | Detalhe |
| `registrada_em` | DATETIME | sim |  |  | Registrada em |

### srv_catalogo

Srv catalogo

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `categoria` | VARCHAR(30) | sim |  |  | Categoria. INSTALACAO / MONTAGEM / MANUTENCAO_PREVENTIVA / MANUTENCAO_CORRETIVA / VISTORIA / CONSULTORIA |
| `prazo_padrao_horas` | NUMERIC(15, 4) | sim |  | 1 | Prazo padrao horas |
| `garantia_dias` | INTEGER | sim |  | 90 | Garantia dias |
| `preco_base` | NUMERIC(15, 2) | sim |  | 0 | Preço base |
| `unidade_cobranca` | VARCHAR(10) | sim |  | SERVICO | Unidade cobranca. HORA / SERVICO / VISITA / M2 |
| `codigo_tributacao_nacional` | VARCHAR(6) | sim |  |  | Código tributação nacional. cTribNac (LC 116) |
| `codigo_nbs` | VARCHAR(9) | não |  |  | Código nbs |
| `aliquota_iss` | NUMERIC(5, 2) | sim |  | 5 | Alíquota iss |
| `iss_retido` | BOOLEAN | sim |  | False | Iss retido. retido pelo tomador PJ |
| `retem_inss` | BOOLEAN | sim |  | False | Retem inss. cessão de mão de obra |
| `checklist_id` | INTEGER | não | FK → `srv_checklists.id` |  | Checklist → srv_checklists.id |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `exige_previsita` | BOOLEAN | sim |  | False | Exige previsita |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### srv_catalogo_componentes

Srv catalogo componentes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `servico_id` | INTEGER | sim | FK → `srv_catalogo.id` (ao excluir: CASCADE) · índice |  | Serviço → srv_catalogo.id |
| `tipo` | VARCHAR(10) | sim |  |  | Tipo. MATERIAL / MAO_OBRA |
| `produto_id` | INTEGER | não | FK → `produtos.id` |  | Produto (produtos.id) |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `quantidade` | NUMERIC(15, 4) | sim |  | 1 | Quantidade. horas, na mão de obra |
| `custo_unitario` | NUMERIC(15, 4) | sim |  | 0 | Custo unitário |
| `preco_unitario` | NUMERIC(15, 4) | sim |  | 0 | Preço unitário |

### srv_chamado_eventos

Srv chamado eventos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `chamado_id` | INTEGER | sim | FK → `srv_chamados.id` (ao excluir: CASCADE) · índice |  | Chamado → srv_chamados.id |
| `data` | DATETIME | sim |  |  | Data |
| `tipo` | VARCHAR(15) | sim |  |  | Tipo. ABERTURA/INTERACAO/RESPOSTA/ESTADO/ESCALONAMENTO/TRIAGEM/OS |
| `canal` | VARCHAR(12) | não |  |  | Canal |
| `responsavel` | VARCHAR(120) | não |  |  | Responsável |
| `resumo` | VARCHAR(500) | sim |  |  | Resumo |

### srv_chamados

Chamados de assistência técnica e atendimento.

Únicas em conjunto: (filial_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número do chamado |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente (parceiros.id) |
| `contato` | VARCHAR(120) | não |  |  | Contato |
| `canal` | VARCHAR(12) | sim |  | TELEFONE | Canal. TELEFONE/EMAIL/PORTAL/WHATSAPP/PRESENCIAL |
| `assunto` | VARCHAR(120) | sim |  |  | Assunto |
| `descricao` | TEXT | sim |  |  | Descrição |
| `produto_id` | INTEGER | não | FK → `produtos.id` |  | Produto (produtos.id) |
| `servico_id` | INTEGER | não | FK → `srv_catalogo.id` |  | Serviço → srv_catalogo.id |
| `numero_serie` | VARCHAR(60) | não | · índice |  | Número serie |
| `nf_origem_id` | INTEGER | não | FK → `movimentos.id` |  | Nf origem → movimentos.id |
| `formalizacao_id` | INTEGER | não | FK → `cml_formalizacoes.id` |  | Formalizacao → cml_formalizacoes.id |
| `foto` | VARCHAR(500) | não |  |  | Foto. evidência (URL/arquivo) |
| `prioridade` | VARCHAR(8) | sim |  | MEDIA | Prioridade |
| `estado` | VARCHAR(20) | sim | · índice | ABERTO | Situação do chamado |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável (vw_usuarios.id) |
| `politica_id` | INTEGER | não | FK → `srv_sla_politicas.id` |  | Politica → srv_sla_politicas.id |
| `aberto_em` | DATETIME | sim |  |  | Aberto em |
| `prazo_resposta` | DATETIME | não |  |  | Prazo resposta |
| `prazo_resolucao` | DATETIME | não |  |  | Prazo resolucao |
| `primeira_resposta_em` | DATETIME | não |  |  | Primeira resposta em |
| `resolvido_em` | DATETIME | não |  |  | Resolvido em |
| `encerrado_em` | DATETIME | não |  |  | Encerrado em |
| `pausado_desde` | DATETIME | não |  |  | Pausado desde |
| `minutos_pausados` | INTEGER | sim |  | 0 | Minutos pausados |
| `nivel_escalonamento` | INTEGER | sim |  | 0 | Nivel escalonamento |
| `resolucao` | TEXT | não |  |  | Resolucao |
| `motivo_codigo` | VARCHAR(30) | não | · índice |  | Motivo código |
| `reincidente` | BOOLEAN | sim |  | False | Reincidente |
| `chamado_anterior_id` | INTEGER | não | FK → `srv_chamados.id` |  | Chamado anterior → srv_chamados.id |
| `reaberturas` | INTEGER | sim |  | 0 | Reaberturas |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### srv_checklists

Checklist configurável:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `categoria` | VARCHAR(30) | não |  |  | Categoria |
| `itens` | TEXT | sim |  | [] | Itens. JSON: [{"criterio", "tipo": OK_NOK/MEDICAO, "obrigatorio", "exige_evidencia", "minimo", "maximo", "unidade"}] |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### srv_escalonamentos

Srv escalonamentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `chamado_id` | INTEGER | sim | FK → `srv_chamados.id` (ao excluir: CASCADE) · índice |  | Chamado → srv_chamados.id |
| `nivel` | INTEGER | sim |  |  | Nivel |
| `responsavel` | VARCHAR(120) | sim |  |  | Responsável |
| `data` | DATETIME | sim |  |  | Data |
| `acao` | VARCHAR(255) | sim |  |  | Acao |
| `motivo` | VARCHAR(255) | sim |  |  | Motivo |
| `automatico` | BOOLEAN | sim |  | True | Automatico |

### srv_execucao_itens

Srv execucao itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `execucao_id` | INTEGER | sim | FK → `srv_execucoes.id` (ao excluir: CASCADE) · índice |  | Execucao → srv_execucoes.id |
| `criterio` | VARCHAR(160) | sim |  |  | Criterio |
| `tipo` | VARCHAR(8) | sim |  | OK_NOK | Tipo. OK_NOK / MEDICAO |
| `obrigatorio` | BOOLEAN | sim |  | True | Obrigatorio |
| `exige_evidencia` | BOOLEAN | sim |  | False | Exige evidencia |
| `minimo` | NUMERIC(15, 4) | não |  |  | Mínimo |
| `maximo` | NUMERIC(15, 4) | não |  |  | Máximo |
| `unidade` | VARCHAR(10) | não |  |  | Unidade |
| `valor_medido` | NUMERIC(15, 4) | não |  |  | Valor medido |
| `resultado` | VARCHAR(8) | sim |  | PENDENTE | Resultado. PENDENTE / OK / NOK / NA |
| `evidencia` | VARCHAR(500) | não |  |  | Evidencia |

### srv_execucoes

Srv execucoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `os_id` | INTEGER | sim | FK → `srv_ordens.id` · índice |  | Os → srv_ordens.id |
| `tecnico_id` | INTEGER | não | FK → `srv_tecnicos.id` |  | Tecnico → srv_tecnicos.id |
| `checklist_id` | INTEGER | não | FK → `srv_checklists.id` |  | Checklist → srv_checklists.id |
| `chegada` | DATETIME | não |  |  | Chegada |
| `saida` | DATETIME | não |  |  | Saída |
| `horas` | NUMERIC(15, 4) | sim |  | 0 | Horas |
| `procedimentos` | TEXT | não |  |  | Procedimentos |
| `medicoes` | TEXT | não |  |  | Medicoes |
| `fotos_antes` | TEXT | não |  |  | Fotos antes |
| `fotos_depois` | TEXT | não |  |  | Fotos depois |
| `estado` | VARCHAR(12) | sim |  | EM_ANDAMENTO | Situação no fluxo. EM_ANDAMENTO / CONCLUIDA |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### srv_faturamento_itens

Srv faturamento itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `faturamento_id` | INTEGER | sim | FK → `srv_faturamentos.id` (ao excluir: CASCADE) · índice |  | Faturamento → srv_faturamentos.id |
| `descricao` | VARCHAR(160) | sim |  |  | Descrição |
| `servico_id` | INTEGER | não | FK → `srv_catalogo.id` |  | Serviço → srv_catalogo.id |
| `produto_id` | INTEGER | não | FK → `produtos.id` |  | Produto (produtos.id) |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `valor_unitario` | NUMERIC(15, 4) | sim |  |  | Valor unitário |
| `total` | NUMERIC(15, 2) | sim |  |  | Total |

### srv_faturamentos

Srv faturamentos

Únicas em conjunto: (filial_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `os_id` | INTEGER | sim | FK → `srv_ordens.id` · índice |  | Os → srv_ordens.id |
| `tomador_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Tomador → parceiros.id |
| `documento` | VARCHAR(6) | sim |  | NFSE | Documento. NFSE / RECIBO |
| `municipio_servico` | VARCHAR(7) | sim |  |  | Municipio serviço |
| `codigo_servico` | VARCHAR(6) | sim |  |  | Código serviço |
| `discriminacao` | TEXT | sim |  |  | Discriminacao |
| `condicao_pagamento_id` | INTEGER | não | FK → `condicoes_pagamento.id` |  | Condição pagamento → condicoes_pagamento.id |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `valor_servicos` | NUMERIC(15, 2) | sim |  | 0 | Valor serviços |
| `desconto` | NUMERIC(15, 2) | sim |  | 0 | Desconto |
| `aliquota_iss` | NUMERIC(5, 2) | sim |  | 0 | Alíquota iss |
| `valor_iss` | NUMERIC(15, 2) | sim |  | 0 | Valor iss |
| `iss_retido` | BOOLEAN | sim |  | False | Iss retido |
| `retencao_irrf` | NUMERIC(15, 2) | sim |  | 0 | Retencao irrf |
| `retencao_pis` | NUMERIC(15, 2) | sim |  | 0 | Retencao pis |
| `retencao_cofins` | NUMERIC(15, 2) | sim |  | 0 | Retencao cofins |
| `retencao_csll` | NUMERIC(15, 2) | sim |  | 0 | Retencao csll |
| `retencao_inss` | NUMERIC(15, 2) | sim |  | 0 | Retencao inss |
| `valor_liquido` | NUMERIC(15, 2) | sim |  | 0 | Valor líquido |
| `estado` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação no fluxo. RASCUNHO/EMITIDO/REJEITADO/CANCELADO |
| `nfse_id` | INTEGER | não | FK → `fis_nfse.id` |  | Nfse → fis_nfse.id |
| `titulos` | TEXT | sim |  | [] | Títulos. ids dos títulos a receber |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `emitido_em` | DATETIME | não |  |  | Emitido em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### srv_garantia_ocorrencias

Srv garantia ocorrencias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `garantia_id` | INTEGER | sim | FK → `srv_garantias.id` (ao excluir: CASCADE) · índice |  | Garantia → srv_garantias.id |
| `data` | DATE | sim |  |  | Data |
| `problema` | VARCHAR(500) | sim |  |  | Problema |
| `decisao` | VARCHAR(12) | sim |  | EM_ANALISE | Decisao. EM_ANALISE / COBERTA / NAO_COBERTA |
| `justificativa` | VARCHAR(500) | não |  |  | Justificativa |
| `chamado_id` | INTEGER | não | FK → `srv_chamados.id` |  | Chamado → srv_chamados.id |

### srv_garantias

Srv garantias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `os_id` | INTEGER | não | · índice |  | Os. OS de origem (sem FK: a OS aponta para a garantia) |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente (parceiros.id) |
| `servico_id` | INTEGER | não | FK → `srv_catalogo.id` |  | Serviço → srv_catalogo.id |
| `produto_id` | INTEGER | não | FK → `produtos.id` |  | Produto (produtos.id) |
| `numero_serie` | VARCHAR(60) | não | · índice |  | Número serie |
| `data_inicio` | DATE | sim |  |  | Data início |
| `prazo_dias` | INTEGER | sim |  |  | Prazo dias |
| `data_fim` | DATE | sim | · índice |  | Data fim |
| `cobertura` | TEXT | sim |  |  | Cobertura |
| `exclusoes` | TEXT | não |  |  | Exclusoes |
| `estado` | VARCHAR(10) | sim |  | ATIVA | Situação no fluxo. ATIVA / CANCELADA |
| `motivo_cancelamento` | VARCHAR(255) | não |  |  | Motivo cancelamento |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### srv_orcamento_itens

Srv orçamento itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `orcamento_id` | INTEGER | sim | FK → `srv_orcamentos.id` (ao excluir: CASCADE) · índice |  | Orçamento → srv_orcamentos.id |
| `tipo` | VARCHAR(8) | sim |  |  | Tipo. SERVICO / MATERIAL |
| `servico_id` | INTEGER | não | FK → `srv_catalogo.id` |  | Serviço → srv_catalogo.id |
| `produto_id` | INTEGER | não | FK → `produtos.id` |  | Produto (produtos.id) |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |
| `preco_unitario` | NUMERIC(15, 4) | sim |  |  | Preço unitário |
| `total` | NUMERIC(15, 2) | sim |  |  | Total |

### srv_orcamentos

Srv orcamentos

Únicas em conjunto: (filial_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente (parceiros.id) |
| `chamado_id` | INTEGER | não | FK → `srv_chamados.id` · índice |  | Chamado → srv_chamados.id |
| `validade` | DATE | sim |  |  | Validade |
| `horas_previstas` | NUMERIC(15, 4) | sim |  | 0 | Horas previstas |
| `subtotal` | NUMERIC(15, 2) | sim |  | 0 | Subtotal |
| `desconto` | NUMERIC(15, 2) | sim |  | 0 | Desconto |
| `valor_iss` | NUMERIC(15, 2) | sim |  | 0 | Valor iss. estimado, incluso no preço |
| `total` | NUMERIC(15, 2) | sim |  | 0 | Total |
| `estado` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação no fluxo. RASCUNHO / ENVIADO / APROVADO / REPROVADO / CANCELADO |
| `observacao` | TEXT | não |  |  | Observação |
| `motivo` | VARCHAR(255) | não |  |  | Motivo |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `os_id` | INTEGER | não |  |  | Os. OS gerada na aprovação (sem FK: a OS já aponta para o orçamento) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### srv_ordens

Srv ordens

Únicas em conjunto: (filial_id, numero)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim | · índice |  | Número |
| `tipo` | VARCHAR(10) | sim |  | AVULSA | Tipo. AVULSA / GARANTIA / CONTRATO / ORCAMENTO |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente (parceiros.id) |
| `chamado_id` | INTEGER | não | FK → `srv_chamados.id` · índice |  | Chamado → srv_chamados.id |
| `orcamento_id` | INTEGER | não | FK → `srv_orcamentos.id` |  | Orçamento → srv_orcamentos.id |
| `servico_id` | INTEGER | não | FK → `srv_catalogo.id` |  | Serviço → srv_catalogo.id |
| `em_garantia` | BOOLEAN | sim |  | False | Em garantia |
| `garantia_id` | INTEGER | não | FK → `srv_garantias.id` |  | Garantia → srv_garantias.id |
| `endereco` | VARCHAR(255) | não |  |  | Endereço |
| `uf` | VARCHAR(2) | não |  |  | UF |
| `descricao_escopo` | TEXT | sim |  |  | Descrição escopo |
| `tecnico_id` | INTEGER | não | FK → `srv_tecnicos.id` |  | Tecnico → srv_tecnicos.id |
| `agendamento_inicio` | DATETIME | não |  |  | Agendamento início |
| `agendamento_fim` | DATETIME | não |  |  | Agendamento fim |
| `local_id` | INTEGER | não | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `valor_previsto` | NUMERIC(15, 2) | sim |  | 0 | Valor previsto |
| `estado` | VARCHAR(12) | sim | · índice | ABERTA | Situação no fluxo. ABERTA / AGENDADA / EM_EXECUCAO / CONCLUIDA / ACEITA / FATURADA / ENCERRADA / CANCELADA |
| `concluida_em` | DATETIME | não |  |  | Concluida em |
| `responsavel_cliente` | VARCHAR(120) | não |  |  | Responsável cliente |
| `assinatura_aceite` | TEXT | não |  |  | Assinatura aceite |
| `pendencias_aceite` | VARCHAR(500) | não |  |  | Pendencias aceite |
| `observacao_cliente` | VARCHAR(500) | não |  |  | Observação cliente |
| `aceite_em` | DATETIME | não |  |  | Aceite em |
| `motivo_cancelamento` | VARCHAR(255) | não |  |  | Motivo cancelamento |
| `requisicao_falta_id` | INTEGER | não |  |  | Requisição falta |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### srv_os_atividades

Srv os atividades

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `os_id` | INTEGER | sim | FK → `srv_ordens.id` (ao excluir: CASCADE) · índice |  | Os → srv_ordens.id |
| `tarefa` | VARCHAR(160) | sim |  |  | Tarefa |
| `responsavel` | VARCHAR(120) | não |  |  | Responsável |
| `servico_id` | INTEGER | não | FK → `srv_catalogo.id` |  | Serviço → srv_catalogo.id |
| `quantidade` | NUMERIC(15, 4) | sim |  | 1 | Quantidade. unidades de cobrança (não hora) |
| `horas_previstas` | NUMERIC(15, 4) | sim |  | 0 | Horas previstas |
| `horas_realizadas` | NUMERIC(15, 4) | sim |  | 0 | Horas realizadas |
| `preco_unitario` | NUMERIC(15, 4) | sim |  | 0 | Preço unitário. por hora ou por serviço |
| `concluida` | BOOLEAN | sim |  | False | Concluida |

### srv_os_campo

Srv os campo

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `os_id` | INTEGER | sim | FK UK → `srv_ordens.id` |  | Os → srv_ordens.id |
| `despachada_em` | DATETIME | não |  |  | Despachada em |
| `despachada_por_id` | INTEGER | não | FK → `usuarios.id` |  | Despachada por → usuarios.id |
| `pausas` | JSON | sim |  | list | Pausas. [{inicio, fim, motivo}] |
| `em_pausa` | BOOLEAN | sim |  | False | Em pausa |
| `validacao` | VARCHAR(10) | sim |  | PENDENTE | Validacao. PENDENTE / SOLICITADA / VALIDADA / REPROVADA |
| `validacao_por_id` | INTEGER | não | FK → `usuarios.id` |  | Validacao por → usuarios.id |
| `validacao_em` | DATETIME | não |  |  | Validacao em |
| `validacao_parecer` | TEXT | não |  |  | Validacao parecer |
| `reaberturas` | INTEGER | sim |  | 0 | Reaberturas |
| `historico` | JSON | sim |  | list | Histórico |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### srv_os_materiais

Srv os materiais

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `os_id` | INTEGER | sim | FK → `srv_ordens.id` (ao excluir: CASCADE) · índice |  | Os → srv_ordens.id |
| `produto_id` | INTEGER | sim | FK → `produtos.id` |  | Produto (produtos.id) |
| `quantidade_prevista` | NUMERIC(15, 4) | sim |  | 0 | Quantidade prevista |
| `quantidade_consumida` | NUMERIC(15, 4) | sim |  | 0 | Quantidade consumida |
| `quantidade_devolvida` | NUMERIC(15, 4) | sim |  | 0 | Quantidade devolvida |
| `custo_unitario` | NUMERIC(15, 4) | sim |  | 0 | Custo unitário |
| `preco_unitario` | NUMERIC(15, 4) | sim |  | 0 | Preço unitário |
| `cobrar` | BOOLEAN | sim |  | True | Cobrar |
| `quantidade_kit` | NUMERIC(15, 4) | sim |  | 0 | Quantidade kit. retirada para o estoque do técnico e ainda não consumida/devolvida |
| `quantidade_retirada_kit` | NUMERIC(15, 4) | sim |  | 0 | Quantidade retirada kit. total já levado no kit |
| `substitui_produto_id` | INTEGER | não | FK → `produtos.id` |  | Substitui produto → produtos.id |
| `motivo_substituicao` | VARCHAR(200) | não |  |  | Motivo substituicao |

### srv_os_material_lotes

Srv os material lotes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `material_id` | INTEGER | sim | FK → `srv_os_materiais.id` · índice |  | Material → srv_os_materiais.id |
| `lote_id` | INTEGER | não | FK → `est_lotes.id` |  | Lote → est_lotes.id |
| `numero_serie` | VARCHAR(60) | não |  |  | Número serie |
| `quantidade` | NUMERIC(15, 4) | sim |  |  | Quantidade |

### srv_os_tarefas_campo

Srv os tarefas campo

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `atividade_id` | INTEGER | sim | FK UK → `srv_os_atividades.id` |  | Atividade → srv_os_atividades.id |
| `habilidade` | VARCHAR(60) | não |  |  | Habilidade |
| `tempo_previsto_min` | INTEGER | sim |  | 60 | Tempo previsto min |
| `estado` | VARCHAR(12) | sim |  | PENDENTE | Situação no fluxo. PENDENTE / EM_ANDAMENTO / CONCLUIDA |

### srv_os_visitas_campo

Srv os visitas campo

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `os_id` | INTEGER | sim | FK → `srv_ordens.id` · índice |  | Os → srv_ordens.id |
| `tecnico_id` | INTEGER | não | FK → `srv_tecnicos.id` |  | Tecnico → srv_tecnicos.id |
| `entrada` | DATETIME | sim |  |  | Entrada |
| `saida` | DATETIME | não |  |  | Saída |
| `latitude` | NUMERIC(9, 6) | não |  |  | Latitude |
| `longitude` | NUMERIC(9, 6) | não |  |  | Longitude |
| `ocorrencia` | TEXT | não |  |  | Ocorrencia |

### srv_pesquisas_satisfacao

Pesquisa de satisfação aberta no aceite da OS (V10-SER-05); a nota baixa vira alerta para a coordenação.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `os_id` | INTEGER | sim | FK UK → `srv_ordens.id` |  | Os → srv_ordens.id |
| `chamado_id` | INTEGER | não | FK → `srv_chamados.id` |  | Chamado → srv_chamados.id |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente (parceiros.id) |
| `estado` | VARCHAR(10) | sim | · índice | PENDENTE | Situação no fluxo. PENDENTE / RESPONDIDA |
| `nota` | INTEGER | não |  |  | Nota. 1 a 5 |
| `comentario` | VARCHAR(500) | não |  |  | Comentario |
| `criada_em` | DATETIME | sim |  |  | Criada em |
| `respondida_em` | DATETIME | não |  |  | Respondida em |

### srv_previsitas

Checklist de pré-visita (acesso, elevador, cliente presente, obra apta):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `os_id` | INTEGER | sim | FK → `srv_ordens.id` · índice |  | Os → srv_ordens.id |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `respostas` | JSON | sim |  | list | Respostas. [{criterio, resposta SIM/NAO/NA, evidencia}] |
| `resultado` | VARCHAR(10) | sim |  |  | Resultado. APROVADA / REPROVADA |
| `pendencias` | VARCHAR(500) | não |  |  | Pendencias |
| `registrado_por` | VARCHAR(120) | não |  |  | Registrado por |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### srv_relatorios_os

Relatório da OS: rascunho montado do que foi registrado e versões revisadas pelo técnico (AUT-014 / SER-03).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `os_id` | INTEGER | sim | FK → `srv_ordens.id` · índice |  | Os → srv_ordens.id |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `origem` | VARCHAR(12) | sim |  |  | Origem. RASCUNHO_AUTO / REVISADO / VOZ |
| `texto` | TEXT | sim |  |  | Texto |
| `revisado_por` | VARCHAR(120) | não |  |  | Revisado por |
| `criado_em` | DATETIME | sim |  |  | Data e hora da inclusão |

### srv_sla_politicas

Prazos de primeira resposta e resolução por prioridade, contados em horas úteis do expediente.

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `contrato` | VARCHAR(60) | não |  |  | Contrato |
| `cliente_id` | INTEGER | não | FK → `parceiros.id` · índice |  | Cliente (parceiros.id). vazio = padrão |
| `expediente_inicio` | VARCHAR(5) | sim |  | 08:00 | Expediente início |
| `expediente_fim` | VARCHAR(5) | sim |  | 18:00 | Expediente fim |
| `usa_calendario` | BOOLEAN | sim |  | True | Usa calendario. fins de semana e feriados da filial não contam |
| `regras` | TEXT | sim |  |  | Regras. [{"prioridade", "resposta_horas", "resolucao_horas"}] |
| `niveis` | TEXT | sim |  | [] | Niveis. [{"nivel", "percentual", "responsavel"}] |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### srv_tarefas_liberacao

Tarefa de planejamento aberta pela liberação técnica da engenharia (F03):

Únicas em conjunto: (evento_id, setor)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `evento_id` | VARCHAR(60) | sim | · índice |  | Evento. event_id do envelope: idempotência |
| `setor` | VARCHAR(10) | sim |  |  | Setor. SERVICOS / LOGISTICA |
| `contrato` | VARCHAR(60) | não |  |  | Contrato |
| `ambiente` | VARCHAR(120) | não |  |  | Ambiente |
| `revisao` | INTEGER | não |  |  | Revisao |
| `descricao` | VARCHAR(300) | sim |  |  | Descrição |
| `estado` | VARCHAR(10) | sim | · índice | ABERTA | Situação no fluxo. ABERTA / CONCLUIDA |
| `criada_em` | DATETIME | sim |  |  | Criada em |
| `concluida_em` | DATETIME | não |  |  | Concluida em |
| `concluida_por` | VARCHAR(120) | não |  |  | Concluida por |

### srv_tecnicos

Srv tecnicos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `funcionario_id` | INTEGER | não | FK → `funcionarios.id` |  | Funcionário → funcionarios.id |
| `telefone` | VARCHAR(30) | não |  |  | Telefone |
| `regiao_ufs` | VARCHAR(80) | sim |  |  | Região ufs. "SP,RJ"; vazio = todas |
| `habilidades` | VARCHAR(255) | sim |  |  | Habilidades. categorias do catálogo; vazio = todas |
| `jornada_inicio` | VARCHAR(5) | sim |  | 08:00 | Jornada início |
| `jornada_fim` | VARCHAR(5) | sim |  | 17:00 | Jornada fim |
| `deslocamento_padrao_min` | INTEGER | sim |  | 30 | Deslocamento padrao min |
| `atende_fim_semana` | BOOLEAN | sim |  | False | Atende fim semana |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `local_id` | INTEGER | não | FK → `locais_estoque.id` |  | Local de estoque (locais_estoque.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### srv_triagem_criterios

Srv triagem criterios

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `triagem_id` | INTEGER | sim | FK → `srv_triagens.id` (ao excluir: CASCADE) · índice |  | Triagem → srv_triagens.id |
| `validacao` | VARCHAR(120) | sim |  |  | Validacao |
| `resultado` | VARCHAR(8) | sim |  | PENDENTE | Resultado. PENDENTE / OK / NOK / NA |
| `observacao` | VARCHAR(255) | não |  |  | Observação |

### srv_triagens

Srv triagens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `chamado_id` | INTEGER | sim | FK UK → `srv_chamados.id` |  | Chamado → srv_chamados.id |
| `sintoma` | TEXT | sim |  |  | Sintoma |
| `diagnostico_inicial` | TEXT | não |  |  | Diagnostico inicial |
| `pecas` | TEXT | sim |  | [] | Pecas. [{"produto_id", "quantidade"}] |
| `garantia_id` | INTEGER | não | FK → `srv_garantias.id` |  | Garantia → srv_garantias.id |
| `elegivel_garantia` | BOOLEAN | sim |  | False | Elegivel garantia |
| `contrato_ativo` | VARCHAR(60) | não |  |  | Contrato ativo |
| `sla_contratado` | VARCHAR(120) | não |  |  | Sla contratado |
| `tecnico_id` | INTEGER | não | FK → `srv_tecnicos.id` |  | Tecnico → srv_tecnicos.id |
| `estado` | VARCHAR(10) | sim |  | ABERTA | Situação no fluxo. ABERTA / CONCLUIDA |
| `decisao` | VARCHAR(12) | não |  |  | Decisao. GARANTIA / ORCAMENTO / IMPROCEDENTE |
| `justificativa` | VARCHAR(500) | não |  |  | Justificativa |
| `orcamento_id` | INTEGER | não | FK → `srv_orcamentos.id` |  | Orçamento → srv_orcamentos.id |
| `os_id` | INTEGER | não | FK → `srv_ordens.id` |  | Os → srv_ordens.id |
| `concluida_em` | DATETIME | não |  |  | Concluida em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### srv_visitas

Srv visitas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `tecnico_id` | INTEGER | sim | FK → `srv_tecnicos.id` · índice |  | Tecnico → srv_tecnicos.id |
| `os_id` | INTEGER | não | FK → `srv_ordens.id` · índice |  | Os → srv_ordens.id |
| `cliente_id` | INTEGER | sim | FK → `parceiros.id` · índice |  | Cliente (parceiros.id) |
| `endereco` | VARCHAR(255) | não |  |  | Endereço |
| `uf` | VARCHAR(2) | não |  |  | UF |
| `inicio` | DATETIME | sim | · índice |  | Início |
| `fim` | DATETIME | sim |  |  | Fim |
| `deslocamento_min` | INTEGER | sim |  | 0 | Deslocamento min |
| `estado` | VARCHAR(10) | sim |  | AGENDADA | Situação no fluxo. AGENDADA / REALIZADA / CANCELADA |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
