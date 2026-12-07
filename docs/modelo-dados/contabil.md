# Contábil e controladoria

35 tabelas, 344 colunas, 96 chaves estrangeiras. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#CONTABIL)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`centros_custo`](#centros-custo) | Centros de custo da empresa. | 7 |
| [`ctb_competencias_lancadas`](#ctb-competencias-lancadas) | Ctb competencias lancadas | 6 |
| [`ctb_conciliacoes`](#ctb-conciliacoes) | Saldo da conta contábil confrontado com o auxiliar (títulos, bancos, estoque), com a justificativa. | 13 |
| [`ctb_contratos_receita`](#ctb-contratos-receita) | Ctb contratos receita | 17 |
| [`ctb_dimensao_valores`](#ctb-dimensao-valores) | Ctb dimensao valores | 5 |
| [`ctb_dimensoes`](#ctb-dimensoes) | Eixo de análise além do centro de custo: | 8 |
| [`ctb_eliminacoes`](#ctb-eliminacoes) | Ajuste manual de eliminação na consolidação (além das eliminações intercompany automáticas). | 9 |
| [`ctb_espelhos_consolidacao`](#ctb-espelhos-consolidacao) | Par intercompany casado: | 16 |
| [`ctb_eventos_baixa`](#ctb-eventos-baixa) | Conta de cada componente da baixa (principal, juros, multa, desconto) por tipo de título, natureza e forma. | 12 |
| [`ctb_lote_itens`](#ctb-lote-itens) | Ctb lote itens | 7 |
| [`ctb_lotes`](#ctb-lotes) | Conjunto de lançamentos preparados que só entram no razão quando o lote é efetivado (tudo ou nada). | 13 |
| [`ctb_obrigacoes_desempenho`](#ctb-obrigacoes-desempenho) | Ctb obrigações desempenho | 11 |
| [`ctb_partida_dimensoes`](#ctb-partida-dimensoes) | Ctb partida dimensoes | 4 |
| [`ctb_programacoes_competencia`](#ctb-programacoes-competencia) | Provisão mensal (férias, 13º, contingências) ou apropriação de despesa antecipada (seguro, licença). | 14 |
| [`ctb_reaberturas`](#ctb-reaberturas) | Cada reabertura de período fechado: | 9 |
| [`ctb_reconhecimentos_receita`](#ctb-reconhecimentos-receita) | Ctb reconhecimentos receita | 9 |
| [`ctb_tarefas_fechamento`](#ctb-tarefas-fechamento) | Ctb tarefas fechamento | 14 |
| [`ctl_capex`](#ctl-capex) | Investimento planejado: | 15 |
| [`ctl_execucoes_rateio`](#ctl-execucoes-rateio) | Ctl execucoes rateio | 6 |
| [`ctl_indicadores`](#ctl-indicadores) | Indicador de desempenho com meta mensal, tolerância e cálculo automático ou valor informado. | 12 |
| [`ctl_linhas`](#ctl-linhas) | Ctl linhas | 7 |
| [`ctl_metas`](#ctl-metas) | Ctl metas | 6 |
| [`ctl_proposta_itens`](#ctl-proposta-itens) | Ctl proposta itens | 8 |
| [`ctl_propostas`](#ctl-propostas) | Pedido de verba de um centro de custo para a versão em elaboração; aprovada, vira linha do orçamento. | 14 |
| [`ctl_regras_rateio`](#ctl-regras-rateio) | Distribui o custo de um centro (serviço compartilhado) para os centros que usam, por percentual. | 9 |
| [`ctl_remanejamentos`](#ctl-remanejamentos) | Transferência de verba entre linhas do orçamento aprovado, limitada ao saldo disponível da origem. | 15 |
| [`ctl_versoes`](#ctl-versoes) | Uma versão do orçamento do ano (original, revisão) ou um forecast com cenário. | 15 |
| [`eventos_contabeis`](#eventos-contabeis) | Regra de contabilização de um tipo de movimento: | 10 |
| [`historicos_padrao`](#historicos-padrao) | Historicos padrao | 6 |
| [`lancamentos_contabeis`](#lancamentos-contabeis) | Lançamentos contábeis (cabeçalho). Os valores ficam nas partidas. | 12 |
| [`orcamentos_contabeis`](#orcamentos-contabeis) | Orcamentos contábeis | 7 |
| [`parametros_contabeis`](#parametros-contabeis) | Contas usadas pela integração (ex.: | 3 |
| [`partidas_contabeis`](#partidas-contabeis) | Partidas (débitos e créditos) dos lançamentos contábeis. | 7 |
| [`periodos_contabeis`](#periodos-contabeis) | Periodos contábeis | 5 |
| [`plano_contas`](#plano-contas) | Plano de contas contábil da empresa. | 13 |

## Diagrama de entidades e relacionamentos

Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário abaixo. Caixas com `externa` são tabelas de outro módulo. Linha `||--o{`: a ligação é obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

![Diagrama ER: Contábil e controladoria](diagramas/contabil.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    centros_custo {
        int id PK
        int coligada_id FK
    }
    ctb_competencias_lancadas {
        int id PK
        int programacao_id FK
        int lancamento_id FK
    }
    ctb_conciliacoes {
        int id PK
        int coligada_id FK
        int conta_id FK
        int usuario_id FK
    }
    ctb_contratos_receita {
        int id PK
        int coligada_id FK
        int filial_id FK
        int parceiro_id FK
        int conta_receita_id FK
        int conta_diferida_id FK
        int conta_ativo_contrato_id FK
        int centro_custo_id FK
    }
    ctb_dimensao_valores {
        int id PK
        int dimensao_id FK
    }
    ctb_dimensoes {
        int id PK
        int coligada_id FK
    }
    ctb_eliminacoes {
        int id PK
        int usuario_id FK
    }
    ctb_espelhos_consolidacao {
        int id PK
        int coligada_credora_id FK
        int coligada_devedora_id FK
    }
    ctb_eventos_baixa {
        int id PK
        int coligada_id FK
        int natureza_id FK
        int conta_id FK
        int centro_custo_id FK
    }
    ctb_lote_itens {
        int id PK
        int lote_id FK
        int filial_id FK
        int lancamento_id FK
    }
    ctb_lotes {
        int id PK
        int coligada_id FK
        int criado_por FK
        int conferido_por FK
        int efetivado_por FK
    }
    ctb_obrigacoes_desempenho {
        int id PK
        int contrato_id FK
    }
    ctb_partida_dimensoes {
        int id PK
        int partida_id FK
        int dimensao_id FK
        int valor_id FK
    }
    ctb_programacoes_competencia {
        int id PK
        int coligada_id FK
        int filial_id FK
        int conta_debito_id FK
        int conta_credito_id FK
        int centro_custo_id FK
    }
    ctb_reaberturas {
        int id PK
        int coligada_id FK
        int usuario_id FK
    }
    ctb_reconhecimentos_receita {
        int id PK
        int contrato_id FK
        int obrigacao_id FK
        int titulo_id FK
        int lancamento_id FK
    }
    ctb_tarefas_fechamento {
        int id PK
        int coligada_id FK
        int responsavel_id FK
        int depende_de_id FK
        int concluida_por_id FK
    }
    ctl_capex {
        int id PK
        int coligada_id FK
        int centro_custo_id FK
        int natureza_id FK
        int aprovador_id FK
    }
    ctl_execucoes_rateio {
        int id PK
        int regra_id FK
        int lancamento_id FK
    }
    ctl_indicadores {
        int id PK
        int coligada_id FK
        int centro_custo_id FK
    }
    ctl_linhas {
        int id PK
        int versao_id FK
        int natureza_id FK
        int centro_custo_id FK
    }
    ctl_metas {
        int id PK
        int indicador_id FK
    }
    ctl_proposta_itens {
        int id PK
        int proposta_id FK
        int natureza_id FK
    }
    ctl_propostas {
        int id PK
        int versao_id FK
        int centro_custo_id FK
        int solicitante_id FK
        int decisor_id FK
    }
    ctl_regras_rateio {
        int id PK
        int coligada_id FK
        int centro_origem_id FK
    }
    ctl_remanejamentos {
        int id PK
        int versao_id FK
        int natureza_origem_id FK
        int centro_origem_id FK
        int natureza_destino_id FK
        int centro_destino_id FK
        int solicitante_id FK
        int decisor_id FK
    }
    ctl_versoes {
        int id PK
        int coligada_id FK
        int base_versao_id FK
        int aprovado_por FK
    }
    eventos_contabeis {
        int id PK
        int coligada_id FK
        int tipo_movimento_id FK
        int conta_debito_id FK
        int conta_credito_id FK
    }
    historicos_padrao {
        int id PK
        int coligada_id FK
    }
    lancamentos_contabeis {
        int id PK
        int coligada_id FK
        int filial_id FK
        int estorno_de_id FK
    }
    orcamentos_contabeis {
        int id PK
        int coligada_id FK
        int conta_id FK
        int centro_custo_id FK
    }
    parametros_contabeis {
        int coligada_id PK,FK
        varchar chave PK
        int conta_id FK
    }
    partidas_contabeis {
        int id PK
        int lancamento_id FK
        int conta_id FK
        int centro_custo_id FK
    }
    periodos_contabeis {
        int id PK
        int coligada_id FK
    }
    plano_contas {
        int id PK
        int coligada_id FK
    }
    coligadas {
        externa nucleo
    }
    filiais {
        externa nucleo
    }
    naturezas_financeiras {
        externa cadastros
    }
    parceiros {
        externa cadastros
    }
    tipos_movimento {
        externa movimentos
    }
    titulos {
        externa financeiro
    }
    usuarios {
        externa nucleo
    }
    coligadas ||--o{ centros_custo : "coligada_id"
    lancamentos_contabeis |o--o{ ctb_competencias_lancadas : "lancamento_id"
    ctb_programacoes_competencia ||--o{ ctb_competencias_lancadas : "programacao_id"
    coligadas ||--o{ ctb_conciliacoes : "coligada_id"
    plano_contas ||--o{ ctb_conciliacoes : "conta_id"
    usuarios |o--o{ ctb_conciliacoes : "usuario_id"
    centros_custo |o--o{ ctb_contratos_receita : "centro_custo_id"
    coligadas ||--o{ ctb_contratos_receita : "coligada_id"
    plano_contas |o--o{ ctb_contratos_receita : "conta_ativo_contrato_id"
    plano_contas ||--o{ ctb_contratos_receita : "conta_diferida_id"
    plano_contas ||--o{ ctb_contratos_receita : "conta_receita_id"
    filiais ||--o{ ctb_contratos_receita : "filial_id"
    parceiros ||--o{ ctb_contratos_receita : "parceiro_id"
    ctb_dimensoes ||--o{ ctb_dimensao_valores : "dimensao_id"
    coligadas ||--o{ ctb_dimensoes : "coligada_id"
    usuarios |o--o{ ctb_eliminacoes : "usuario_id"
    coligadas ||--o{ ctb_espelhos_consolidacao : "coligada_credora_id"
    coligadas ||--o{ ctb_espelhos_consolidacao : "coligada_devedora_id"
    centros_custo |o--o{ ctb_eventos_baixa : "centro_custo_id"
    coligadas ||--o{ ctb_eventos_baixa : "coligada_id"
    plano_contas ||--o{ ctb_eventos_baixa : "conta_id"
    naturezas_financeiras |o--o{ ctb_eventos_baixa : "natureza_id"
    filiais |o--o{ ctb_lote_itens : "filial_id"
    lancamentos_contabeis |o--o{ ctb_lote_itens : "lancamento_id"
    ctb_lotes ||--o{ ctb_lote_itens : "lote_id"
    coligadas ||--o{ ctb_lotes : "coligada_id"
    usuarios |o--o{ ctb_lotes : "conferido_por"
    usuarios |o--o{ ctb_lotes : "criado_por"
    usuarios |o--o{ ctb_lotes : "efetivado_por"
    ctb_contratos_receita ||--o{ ctb_obrigacoes_desempenho : "contrato_id"
    ctb_dimensoes ||--o{ ctb_partida_dimensoes : "dimensao_id"
    partidas_contabeis ||--o{ ctb_partida_dimensoes : "partida_id"
    ctb_dimensao_valores ||--o{ ctb_partida_dimensoes : "valor_id"
    centros_custo |o--o{ ctb_programacoes_competencia : "centro_custo_id"
    coligadas ||--o{ ctb_programacoes_competencia : "coligada_id"
    plano_contas ||--o{ ctb_programacoes_competencia : "conta_credito_id"
    plano_contas ||--o{ ctb_programacoes_competencia : "conta_debito_id"
    filiais |o--o{ ctb_programacoes_competencia : "filial_id"
    coligadas ||--o{ ctb_reaberturas : "coligada_id"
    usuarios |o--o{ ctb_reaberturas : "usuario_id"
    ctb_contratos_receita ||--o{ ctb_reconhecimentos_receita : "contrato_id"
    lancamentos_contabeis |o--o{ ctb_reconhecimentos_receita : "lancamento_id"
    ctb_obrigacoes_desempenho |o--o{ ctb_reconhecimentos_receita : "obrigacao_id"
    titulos |o--o{ ctb_reconhecimentos_receita : "titulo_id"
    coligadas ||--o{ ctb_tarefas_fechamento : "coligada_id"
    usuarios |o--o{ ctb_tarefas_fechamento : "concluida_por_id"
    ctb_tarefas_fechamento |o--o{ ctb_tarefas_fechamento : "depende_de_id"
    usuarios ||--o{ ctb_tarefas_fechamento : "responsavel_id"
    usuarios |o--o{ ctl_capex : "aprovador_id"
    centros_custo |o--o{ ctl_capex : "centro_custo_id"
    coligadas ||--o{ ctl_capex : "coligada_id"
    naturezas_financeiras |o--o{ ctl_capex : "natureza_id"
    lancamentos_contabeis |o--o{ ctl_execucoes_rateio : "lancamento_id"
    ctl_regras_rateio ||--o{ ctl_execucoes_rateio : "regra_id"
    centros_custo |o--o{ ctl_indicadores : "centro_custo_id"
    coligadas ||--o{ ctl_indicadores : "coligada_id"
    centros_custo |o--o{ ctl_linhas : "centro_custo_id"
    naturezas_financeiras ||--o{ ctl_linhas : "natureza_id"
    ctl_versoes ||--o{ ctl_linhas : "versao_id"
    ctl_indicadores ||--o{ ctl_metas : "indicador_id"
    naturezas_financeiras ||--o{ ctl_proposta_itens : "natureza_id"
    ctl_propostas ||--o{ ctl_proposta_itens : "proposta_id"
    centros_custo ||--o{ ctl_propostas : "centro_custo_id"
    usuarios |o--o{ ctl_propostas : "decisor_id"
    usuarios |o--o{ ctl_propostas : "solicitante_id"
    ctl_versoes ||--o{ ctl_propostas : "versao_id"
    centros_custo ||--o{ ctl_regras_rateio : "centro_origem_id"
    coligadas ||--o{ ctl_regras_rateio : "coligada_id"
    centros_custo |o--o{ ctl_remanejamentos : "centro_destino_id"
    centros_custo |o--o{ ctl_remanejamentos : "centro_origem_id"
    usuarios |o--o{ ctl_remanejamentos : "decisor_id"
    naturezas_financeiras ||--o{ ctl_remanejamentos : "natureza_destino_id"
    naturezas_financeiras ||--o{ ctl_remanejamentos : "natureza_origem_id"
    usuarios |o--o{ ctl_remanejamentos : "solicitante_id"
    ctl_versoes ||--o{ ctl_remanejamentos : "versao_id"
    usuarios |o--o{ ctl_versoes : "aprovado_por"
    ctl_versoes |o--o{ ctl_versoes : "base_versao_id"
    coligadas ||--o{ ctl_versoes : "coligada_id"
    coligadas ||--o{ eventos_contabeis : "coligada_id"
    plano_contas |o--o{ eventos_contabeis : "conta_credito_id"
    plano_contas |o--o{ eventos_contabeis : "conta_debito_id"
    tipos_movimento ||--o{ eventos_contabeis : "tipo_movimento_id"
    coligadas ||--o{ historicos_padrao : "coligada_id"
    coligadas ||--o{ lancamentos_contabeis : "coligada_id"
    lancamentos_contabeis |o--o{ lancamentos_contabeis : "estorno_de_id"
    filiais |o--o{ lancamentos_contabeis : "filial_id"
    centros_custo |o--o{ orcamentos_contabeis : "centro_custo_id"
    coligadas ||--o{ orcamentos_contabeis : "coligada_id"
    plano_contas ||--o{ orcamentos_contabeis : "conta_id"
    coligadas ||--o{ parametros_contabeis : "coligada_id"
    plano_contas ||--o{ parametros_contabeis : "conta_id"
    centros_custo |o--o{ partidas_contabeis : "centro_custo_id"
    plano_contas ||--o{ partidas_contabeis : "conta_id"
    lancamentos_contabeis ||--o{ partidas_contabeis : "lancamento_id"
    coligadas ||--o{ periodos_contabeis : "coligada_id"
    coligadas ||--o{ plano_contas : "coligada_id"
```

</details>

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `centros_custo` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ctb_conciliacoes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ctb_conciliacoes` | `usuario_id` | `usuarios` | Empresas e filiais |
| `ctb_contratos_receita` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ctb_contratos_receita` | `filial_id` | `filiais` | Empresas e filiais |
| `ctb_contratos_receita` | `parceiro_id` | `parceiros` | Cadastros |
| `ctb_dimensoes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ctb_eliminacoes` | `usuario_id` | `usuarios` | Empresas e filiais |
| `ctb_espelhos_consolidacao` | `coligada_credora_id` | `coligadas` | Empresas e filiais |
| `ctb_espelhos_consolidacao` | `coligada_devedora_id` | `coligadas` | Empresas e filiais |
| `ctb_eventos_baixa` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ctb_eventos_baixa` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `ctb_lote_itens` | `filial_id` | `filiais` | Empresas e filiais |
| `ctb_lotes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ctb_lotes` | `conferido_por` | `usuarios` | Empresas e filiais |
| `ctb_lotes` | `criado_por` | `usuarios` | Empresas e filiais |
| `ctb_lotes` | `efetivado_por` | `usuarios` | Empresas e filiais |
| `ctb_programacoes_competencia` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ctb_programacoes_competencia` | `filial_id` | `filiais` | Empresas e filiais |
| `ctb_reaberturas` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ctb_reaberturas` | `usuario_id` | `usuarios` | Empresas e filiais |
| `ctb_reconhecimentos_receita` | `titulo_id` | `titulos` | Financeiro, tesouraria e cobrança |
| `ctb_tarefas_fechamento` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ctb_tarefas_fechamento` | `concluida_por_id` | `usuarios` | Empresas e filiais |
| `ctb_tarefas_fechamento` | `responsavel_id` | `usuarios` | Empresas e filiais |
| `ctl_capex` | `aprovador_id` | `usuarios` | Empresas e filiais |
| `ctl_capex` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ctl_capex` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `ctl_indicadores` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ctl_linhas` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `ctl_proposta_itens` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `ctl_propostas` | `decisor_id` | `usuarios` | Empresas e filiais |
| `ctl_propostas` | `solicitante_id` | `usuarios` | Empresas e filiais |
| `ctl_regras_rateio` | `coligada_id` | `coligadas` | Empresas e filiais |
| `ctl_remanejamentos` | `decisor_id` | `usuarios` | Empresas e filiais |
| `ctl_remanejamentos` | `natureza_destino_id` | `naturezas_financeiras` | Cadastros |
| `ctl_remanejamentos` | `natureza_origem_id` | `naturezas_financeiras` | Cadastros |
| `ctl_remanejamentos` | `solicitante_id` | `usuarios` | Empresas e filiais |
| `ctl_versoes` | `aprovado_por` | `usuarios` | Empresas e filiais |
| `ctl_versoes` | `coligada_id` | `coligadas` | Empresas e filiais |
| `eventos_contabeis` | `coligada_id` | `coligadas` | Empresas e filiais |
| `eventos_contabeis` | `tipo_movimento_id` | `tipos_movimento` | Movimentos (pedidos e notas de venda e compra) |
| `historicos_padrao` | `coligada_id` | `coligadas` | Empresas e filiais |
| `lancamentos_contabeis` | `coligada_id` | `coligadas` | Empresas e filiais |
| `lancamentos_contabeis` | `filial_id` | `filiais` | Empresas e filiais |
| `orcamentos_contabeis` | `coligada_id` | `coligadas` | Empresas e filiais |
| `parametros_contabeis` | `coligada_id` | `coligadas` | Empresas e filiais |
| `periodos_contabeis` | `coligada_id` | `coligadas` | Empresas e filiais |
| `plano_contas` | `coligada_id` | `coligadas` | Empresas e filiais |
| `bens` | `centro_custo_id` | `centros_custo` | Patrimônio (entra) |
| `contas_bancarias` | `conta_contabil_id` | `plano_contas` | Financeiro, tesouraria e cobrança (entra) |
| `corp_cr_centros_custo` | `centro_custo_id` | `centros_custo` | Administração corporativa (entra) |
| `corp_cr_historico` | `centro_custo_id` | `centros_custo` | Administração corporativa (entra) |
| `corp_cr_indicadores` | `indicador_id` | `ctl_indicadores` | Administração corporativa (entra) |
| `corp_organograma` | `centro_custo_id` | `centros_custo` | Administração corporativa (entra) |
| `ctr_contratos` | `centro_custo_id` | `centros_custo` | Contratos e jurídico (entra) |
| `departamentos` | `centro_custo_id` | `centros_custo` | RH e folha (entra) |
| `est_ajuste_itens` | `conta_contabil_id` | `plano_contas` | Estoque e logística (entra) |
| `est_parametros` | `conta_consumo_id` | `plano_contas` | Estoque e logística (entra) |
| `est_parametros` | `conta_estoque_id` | `plano_contas` | Estoque e logística (entra) |
| `est_parametros` | `conta_perdas_id` | `plano_contas` | Estoque e logística (entra) |
| `est_parametros` | `conta_reavaliacao_id` | `plano_contas` | Estoque e logística (entra) |
| `est_parametros` | `conta_sobras_id` | `plano_contas` | Estoque e logística (entra) |
| `est_parametros` | `conta_transito_id` | `plano_contas` | Estoque e logística (entra) |
| `est_reavaliacoes` | `conta_contrapartida_id` | `plano_contas` | Estoque e logística (entra) |
| `est_requisicoes` | `centro_custo_id` | `centros_custo` | Estoque e logística (entra) |
| `est_requisicoes` | `conta_despesa_id` | `plano_contas` | Estoque e logística (entra) |
| `fg_recorrentes` | `centro_custo_id` | `centros_custo` | Financeiro, tesouraria e cobrança (entra) |
| `grupos_patrimoniais` | `conta_ativo_id` | `plano_contas` | Patrimônio (entra) |
| `grupos_patrimoniais` | `conta_depreciacao_acumulada_id` | `plano_contas` | Patrimônio (entra) |
| `grupos_patrimoniais` | `conta_despesa_id` | `plano_contas` | Patrimônio (entra) |
| `jur_processos` | `conta_despesa_id` | `plano_contas` | Contratos e jurídico (entra) |
| `jur_processos` | `conta_provisao_id` | `plano_contas` | Contratos e jurídico (entra) |
| `jur_provisoes` | `lancamento_id` | `lancamentos_contabeis` | Contratos e jurídico (entra) |
| `log_custos` | `centro_custo_id` | `centros_custo` | Estoque e logística (entra) |
| `man_equipamentos` | `centro_custo_id` | `centros_custo` | Manutenção e facilities (entra) |
| `man_parametros` | `conta_despesa_id` | `plano_contas` | Manutenção e facilities (entra) |
| `man_parametros` | `conta_estoque_id` | `plano_contas` | Manutenção e facilities (entra) |
| `naturezas_financeiras` | `conta_contabil_id` | `plano_contas` | Cadastros (entra) |
| `pat_ajustes` | `conta_contrapartida_id` | `plano_contas` | Patrimônio (entra) |
| `pat_aquisicoes` | `centro_custo_id` | `centros_custo` | Patrimônio (entra) |
| `pat_aquisicoes` | `conta_patrimonial_id` | `plano_contas` | Patrimônio (entra) |
| `pat_historicos_valor` | `conta_id` | `plano_contas` | Patrimônio (entra) |
| `pat_inventarios` | `centro_custo_id` | `centros_custo` | Patrimônio (entra) |
| `pat_parametros` | `conta_contrapartida_aquisicao_id` | `plano_contas` | Patrimônio (entra) |
| `pat_parametros` | `conta_obras_andamento_id` | `plano_contas` | Patrimônio (entra) |
| `pat_parametros` | `conta_perda_valor_id` | `plano_contas` | Patrimônio (entra) |
| `pat_parametros` | `conta_receita_alienacao_id` | `plano_contas` | Patrimônio (entra) |
| `pat_parametros` | `conta_reserva_reavaliacao_id` | `plano_contas` | Patrimônio (entra) |
| `pat_planos` | `conta_acumulada_id` | `plano_contas` | Patrimônio (entra) |
| `pat_planos` | `conta_despesa_id` | `plano_contas` | Patrimônio (entra) |
| `pat_transferencia_itens` | `centro_custo_anterior_id` | `centros_custo` | Patrimônio (entra) |
| `pat_transferencias` | `centro_custo_destino_id` | `centros_custo` | Patrimônio (entra) |
| `por_solicitacao_itens` | `centro_custo_id` | `centros_custo` | Compras e portal do solicitante (entra) |
| `por_solicitacao_rateios` | `centro_custo_id` | `centros_custo` | Compras e portal do solicitante (entra) |
| `por_solicitacoes` | `centro_custo_id` | `centros_custo` | Compras e portal do solicitante (entra) |
| `prd_centros_trabalho` | `centro_custo_id` | `centros_custo` | Produção e MRP (entra) |
| `prd_custos_adicionais` | `conta_credito_id` | `plano_contas` | Produção e MRP (entra) |
| `prd_encerramentos` | `lancamento_id` | `lancamentos_contabeis` | Produção e MRP (entra) |
| `prd_ordens` | `centro_custo_id` | `centros_custo` | Produção e MRP (entra) |
| `prd_parametros` | `conta_acabados_id` | `plano_contas` | Produção e MRP (entra) |
| `prd_parametros` | `conta_indiretos_id` | `plano_contas` | Produção e MRP (entra) |
| `prd_parametros` | `conta_mao_obra_id` | `plano_contas` | Produção e MRP (entra) |
| `prd_parametros` | `conta_materiais_id` | `plano_contas` | Produção e MRP (entra) |
| `prd_parametros` | `conta_processo_id` | `plano_contas` | Produção e MRP (entra) |
| `prd_parametros` | `conta_variacao_id` | `plano_contas` | Produção e MRP (entra) |
| `prj_alocacao_semanas` | `centro_custo_id` | `centros_custo` | Projetos e obras (entra) |
| `prj_apontamento_eventos` | `conta_custo_id` | `plano_contas` | Projetos e obras (entra) |
| `prj_parametros` | `conta_clientes_id` | `plano_contas` | Projetos e obras (entra) |
| `prj_parametros` | `conta_custo_id` | `plano_contas` | Projetos e obras (entra) |
| `prj_parametros` | `conta_estoque_id` | `plano_contas` | Projetos e obras (entra) |
| `prj_parametros` | `conta_fornecedores_id` | `plano_contas` | Projetos e obras (entra) |
| `prj_parametros` | `conta_mao_obra_id` | `plano_contas` | Projetos e obras (entra) |
| `prj_parametros` | `conta_receita_id` | `plano_contas` | Projetos e obras (entra) |
| `prj_projetos` | `centro_custo_id` | `centros_custo` | Projetos e obras (entra) |
| `requisicoes` | `centro_custo_id` | `centros_custo` | Compras e portal do solicitante (entra) |
| `rh_requisicoes_vaga` | `centro_custo_id` | `centros_custo` | RH e folha (entra) |
| `tes_ajustes_cambiais` | `lancamento_id` | `lancamentos_contabeis` | Financeiro, tesouraria e cobrança (entra) |
| `tes_operacoes_recebiveis` | `lancamento_id` | `lancamentos_contabeis` | Financeiro, tesouraria e cobrança (entra) |
| `titulo_rateios` | `centro_custo_id` | `centros_custo` | Financeiro, tesouraria e cobrança (entra) |
| `titulos` | `centro_custo_id` | `centros_custo` | Financeiro, tesouraria e cobrança (entra) |
| `wkf_instancias` | `centro_custo_id` | `centros_custo` | Workflow e aprovações (entra) |
| `wkf_niveis_alcada` | `centro_custo_id` | `centros_custo` | Workflow e aprovações (entra) |

## Dicionário das tabelas

### centros_custo

Centros de custo da empresa.

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctb_competencias_lancadas

Ctb competencias lancadas

Únicas em conjunto: (programacao_id, competencia)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `programacao_id` | INTEGER | sim | FK → `ctb_programacoes_competencia.id` (ao excluir: CASCADE) · índice |  | Programacao → ctb_programacoes_competencia.id |
| `competencia` | VARCHAR(7) | sim |  |  | Competencia |
| `parcela` | INTEGER | sim |  |  | Parcela |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `lancamento_id` | INTEGER | não | FK → `lancamentos_contabeis.id` |  | Lancamento → lancamentos_contabeis.id |

### ctb_conciliacoes

Saldo da conta contábil confrontado com o auxiliar (títulos, bancos, estoque), com a justificativa.

Únicas em conjunto: (coligada_id, conta_id, data_base)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `conta_id` | INTEGER | sim | FK → `plano_contas.id` |  | Conta → plano_contas.id |
| `data_base` | DATE | sim |  |  | Data base |
| `auxiliar` | VARCHAR(30) | sim |  |  | Auxiliar |
| `saldo_contabil` | NUMERIC(15, 2) | sim |  |  | Saldo contábil |
| `saldo_auxiliar` | NUMERIC(15, 2) | sim |  |  | Saldo auxiliar |
| `diferenca` | NUMERIC(15, 2) | sim |  |  | Diferenca |
| `situacao` | VARCHAR(12) | sim |  | PENDENTE | Situação. CONCILIADA / JUSTIFICADA / PENDENTE |
| `justificativa` | VARCHAR(500) | não |  |  | Justificativa |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctb_contratos_receita

Ctb contratos receita

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `parceiro_id` | INTEGER | sim | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `numero` | VARCHAR(30) | sim |  |  | Número |
| `descricao` | VARCHAR(160) | sim |  |  | Descrição |
| `valor_total` | NUMERIC(15, 2) | sim |  |  | Valor total |
| `data_contrato` | DATE | sim |  |  | Data contrato |
| `conta_receita_id` | INTEGER | sim | FK → `plano_contas.id` |  | Conta receita → plano_contas.id. resultado |
| `conta_diferida_id` | INTEGER | sim | FK → `plano_contas.id` |  | Conta diferida → plano_contas.id. passivo de contrato |
| `conta_ativo_contrato_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta ativo contrato → plano_contas.id. receita antes da fatura |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `estado` | VARCHAR(10) | sim |  | ATIVO | Situação no fluxo. ATIVO / CONCLUIDO / CANCELADO |
| `faturado` | NUMERIC(15, 2) | sim |  | 0 | Faturado |
| `reconhecido` | NUMERIC(15, 2) | sim |  | 0 | Reconhecido |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctb_dimensao_valores

Ctb dimensao valores

Únicas em conjunto: (dimensao_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `dimensao_id` | INTEGER | sim | FK → `ctb_dimensoes.id` (ao excluir: CASCADE) · índice |  | Dimensao → ctb_dimensoes.id |
| `codigo` | VARCHAR(30) | sim |  |  | Código |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |

### ctb_dimensoes

Eixo de análise além do centro de custo:

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `obrigatoria_em` | VARCHAR(300) | sim |  |  | Obrigatoria em. prefixos de conta, separados por vírgula |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctb_eliminacoes

Ajuste manual de eliminação na consolidação (além das eliminações intercompany automáticas).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `grupo` | VARCHAR(30) | sim | · índice |  | Grupo. código do grupo econômico ou "PADRAO" |
| `data_base` | DATE | sim |  |  | Data base |
| `codigo_conta` | VARCHAR(30) | sim |  |  | Código conta |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor. positivo = reduz saldo devedor |
| `historico` | VARCHAR(200) | sim |  |  | Histórico |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctb_espelhos_consolidacao

Par intercompany casado:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `grupo` | VARCHAR(30) | sim | · índice |  | Grupo |
| `data_base` | DATE | sim | · índice |  | Data base |
| `coligada_credora_id` | INTEGER | sim | FK → `coligadas.id` |  | Coligada credora → coligadas.id |
| `coligada_devedora_id` | INTEGER | sim | FK → `coligadas.id` |  | Coligada devedora → coligadas.id |
| `conta_receber` | VARCHAR(30) | sim |  |  | Conta receber. código da conta na credora |
| `conta_pagar` | VARCHAR(30) | sim |  |  | Conta pagar. código da conta na devedora |
| `saldo_receber` | NUMERIC(15, 2) | sim |  |  | Saldo receber |
| `saldo_pagar` | NUMERIC(15, 2) | sim |  |  | Saldo pagar |
| `eliminado` | NUMERIC(15, 2) | sim |  |  | Eliminado. menor dos dois: o resto fica como divergência |
| `diferenca` | NUMERIC(15, 2) | sim |  |  | Diferenca |
| `situacao` | VARCHAR(10) | sim |  |  | Situação. CONCILIADO / DIVERGENTE |
| `detalhes` | TEXT | sim |  | [] | Detalhes. títulos de cada lado |
| `justificativa` | VARCHAR(300) | não |  |  | Justificativa |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctb_eventos_baixa

Conta de cada componente da baixa (principal, juros, multa, desconto) por tipo de título, natureza e forma.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `tipo_titulo` | VARCHAR(7) | sim |  |  | Tipo título. RECEBER / PAGAR |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `forma_pagamento` | VARCHAR(18) | não |  |  | Forma pagamento |
| `campo` | VARCHAR(10) | sim |  |  | Campo. PRINCIPAL / JUROS / MULTA / DESCONTO |
| `conta_id` | INTEGER | sim | FK → `plano_contas.id` |  | Conta → plano_contas.id |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `historico` | VARCHAR(200) | não |  |  | Histórico. {verbo} {titulo} {parceiro} {campo} |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctb_lote_itens

Ctb lote itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `lote_id` | INTEGER | sim | FK → `ctb_lotes.id` (ao excluir: CASCADE) · índice |  | Lote → ctb_lotes.id |
| `filial_id` | INTEGER | não | FK → `filiais.id` |  | Filial (filiais.id) |
| `data` | DATE | sim |  |  | Data |
| `historico` | VARCHAR(250) | sim |  |  | Histórico |
| `partidas` | TEXT | sim |  |  | Partidas. JSON: [{conta_id, tipo, valor, centro_custo_id, historico}] |
| `lancamento_id` | INTEGER | não | FK → `lancamentos_contabeis.id` |  | Lancamento → lancamentos_contabeis.id |

### ctb_lotes

Conjunto de lançamentos preparados que só entram no razão quando o lote é efetivado (tudo ou nada).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `origem` | VARCHAR(20) | sim |  | MANUAL | Origem. MANUAL / IMPORTACAO / INTEGRACAO |
| `estado` | VARCHAR(10) | sim | · índice | ABERTO | Situação no fluxo. ABERTO/CONFERIDO/EFETIVADO/CANCELADO/ESTORNADO |
| `criado_por` | INTEGER | não | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `conferido_por` | INTEGER | não | FK → `usuarios.id` |  | Conferido por → usuarios.id |
| `efetivado_por` | INTEGER | não | FK → `usuarios.id` |  | Efetivado por → usuarios.id |
| `efetivado_em` | DATETIME | não |  |  | Efetivado em |
| `observacao` | VARCHAR(255) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctb_obrigacoes_desempenho

Ctb obrigações desempenho

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `ctb_contratos_receita.id` (ao excluir: CASCADE) · índice |  | Contrato → ctb_contratos_receita.id |
| `descricao` | VARCHAR(160) | sim |  |  | Descrição |
| `preco_individual` | NUMERIC(15, 2) | sim |  |  | Preço individual. preço de venda isolado (base da alocação) |
| `preco_alocado` | NUMERIC(15, 2) | sim |  |  | Preço alocado |
| `metodo` | VARCHAR(10) | sim |  |  | Metodo. LINEAR (ao longo do tempo) / PERCENTUAL / PONTO |
| `inicio` | DATE | não |  |  | Início |
| `fim` | DATE | não |  |  | Fim |
| `percentual_concluido` | NUMERIC(7, 4) | sim |  | 0 | Percentual concluido |
| `concluida_em` | DATE | não |  |  | Concluida em |
| `reconhecido` | NUMERIC(15, 2) | sim |  | 0 | Reconhecido |

### ctb_partida_dimensoes

Ctb partida dimensoes

Únicas em conjunto: (partida_id, dimensao_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `partida_id` | INTEGER | sim | FK → `partidas_contabeis.id` (ao excluir: CASCADE) · índice |  | Partida → partidas_contabeis.id |
| `dimensao_id` | INTEGER | sim | FK → `ctb_dimensoes.id` · índice |  | Dimensao → ctb_dimensoes.id |
| `valor_id` | INTEGER | sim | FK → `ctb_dimensao_valores.id` · índice |  | Valor → ctb_dimensao_valores.id |

### ctb_programacoes_competencia

Provisão mensal (férias, 13º, contingências) ou apropriação de despesa antecipada (seguro, licença).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | não | FK → `filiais.id` |  | Filial (filiais.id) |
| `tipo` | VARCHAR(12) | sim |  |  | Tipo. PROVISAO / APROPRIACAO |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `conta_debito_id` | INTEGER | sim | FK → `plano_contas.id` |  | Conta débito → plano_contas.id |
| `conta_credito_id` | INTEGER | sim | FK → `plano_contas.id` |  | Conta crédito → plano_contas.id |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `valor_total` | NUMERIC(15, 2) | sim |  |  | Valor total |
| `parcelas` | INTEGER | sim |  |  | Parcelas |
| `competencia_inicial` | VARCHAR(7) | sim |  |  | Competencia inicial. AAAA-MM |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctb_reaberturas

Cada reabertura de período fechado:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `ano` | INTEGER | sim |  |  | Ano |
| `mes` | INTEGER | sim |  |  | Mes |
| `motivo` | VARCHAR(500) | sim |  |  | Motivo |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `reaberto_em` | DATETIME | sim |  |  | Reaberto em |
| `refechado_em` | DATETIME | não |  |  | Refechado em |
| `lancamentos` | TEXT | não |  |  | Lancamentos. ids lançados no período durante a reabertura |

### ctb_reconhecimentos_receita

Ctb reconhecimentos receita

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `contrato_id` | INTEGER | sim | FK → `ctb_contratos_receita.id` (ao excluir: CASCADE) · índice |  | Contrato → ctb_contratos_receita.id |
| `obrigacao_id` | INTEGER | não | FK → `ctb_obrigacoes_desempenho.id` |  | Obrigação → ctb_obrigacoes_desempenho.id |
| `tipo` | VARCHAR(16) | sim |  |  | Tipo. FATURAMENTO / RECONHECIMENTO / ESTORNO |
| `data` | DATE | sim |  |  | Data |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `titulo_id` | INTEGER | não | FK → `titulos.id` |  | Título (titulos.id) |
| `lancamento_id` | INTEGER | não | FK → `lancamentos_contabeis.id` |  | Lancamento → lancamentos_contabeis.id |
| `historico` | VARCHAR(200) | sim |  |  | Histórico |

### ctb_tarefas_fechamento

Ctb tarefas fechamento

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `competencia` | VARCHAR(7) | sim | · índice |  | Competencia. AAAA-MM |
| `tarefa` | VARCHAR(160) | sim |  |  | Tarefa |
| `responsavel_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Responsável → usuarios.id |
| `prazo` | DATE | sim |  |  | Prazo |
| `depende_de_id` | INTEGER | não | FK → `ctb_tarefas_fechamento.id` |  | Depende de → ctb_tarefas_fechamento.id |
| `obrigatoria` | BOOLEAN | sim |  | True | Obrigatoria |
| `estado` | VARCHAR(10) | sim | · índice | ABERTA | Situação no fluxo. ABERTA / CONCLUIDA |
| `evidencia` | VARCHAR(500) | não |  |  | Evidencia |
| `concluida_em` | DATE | não |  |  | Concluida em |
| `concluida_por_id` | INTEGER | não | FK → `usuarios.id` |  | Concluida por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctl_capex

Investimento planejado:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `descricao` | TEXT | não |  |  | Descrição |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `taxa_desconto_anual` | NUMERIC(7, 4) | sim |  | 12 | Taxa desconto anual |
| `fase` | VARCHAR(12) | sim |  | ESTUDO | Fase. ESTUDO/APROVADO/EM_EXECUCAO/CONCLUIDO/CANCELADO |
| `responsavel` | VARCHAR(120) | não |  |  | Responsável |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `fluxos` | TEXT | sim |  | [] | Fluxos. JSON: [{"periodo": "AAAA-MM", "desembolso": x, "retorno": y}] |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctl_execucoes_rateio

Ctl execucoes rateio

Únicas em conjunto: (regra_id, competencia)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `regra_id` | INTEGER | sim | FK → `ctl_regras_rateio.id` (ao excluir: CASCADE) · índice |  | Regra → ctl_regras_rateio.id |
| `competencia` | VARCHAR(7) | sim |  |  | Competencia |
| `valor_rateado` | NUMERIC(15, 2) | sim |  |  | Valor rateado |
| `lancamento_id` | INTEGER | não | FK → `lancamentos_contabeis.id` |  | Lancamento → lancamentos_contabeis.id |
| `executado_em` | DATETIME | sim |  |  | Executado em |

### ctl_indicadores

Indicador de desempenho com meta mensal, tolerância e cálculo automático ou valor informado.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `fonte` | VARCHAR(20) | sim |  |  | Fonte. RECEITA / DESPESA / RESULTADO / MARGEM / INADIMPLENCIA / MANUAL |
| `sentido` | VARCHAR(6) | sim |  | MAIOR | Sentido. MAIOR é melhor / MENOR é melhor |
| `tolerancia_percentual` | NUMERIC(7, 2) | sim |  | 5 | Tolerancia percentual |
| `responsavel` | VARCHAR(120) | não |  |  | Responsável |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctl_linhas

Ctl linhas

Únicas em conjunto: (versao_id, natureza_id, centro_custo_id, mes)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `versao_id` | INTEGER | sim | FK → `ctl_versoes.id` (ao excluir: CASCADE) · índice |  | Versão → ctl_versoes.id |
| `natureza_id` | INTEGER | sim | FK → `naturezas_financeiras.id` · índice |  | Natureza financeira (naturezas_financeiras.id) |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` · índice |  | Centro de custo (centros_custo.id) |
| `mes` | INTEGER | sim |  |  | Mes |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `tipo` | VARCHAR(12) | sim |  | DESPESA | Tipo. RECEITA / DESPESA / INVESTIMENTO |

### ctl_metas

Ctl metas

Únicas em conjunto: (indicador_id, competencia)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `indicador_id` | INTEGER | sim | FK → `ctl_indicadores.id` (ao excluir: CASCADE) · índice |  | Indicador → ctl_indicadores.id |
| `competencia` | VARCHAR(7) | sim |  |  | Competencia |
| `meta` | NUMERIC(15, 2) | sim |  |  | Meta |
| `realizado_informado` | NUMERIC(15, 2) | não |  |  | Realizado informado |
| `justificativa` | VARCHAR(500) | não |  |  | Justificativa |

### ctl_proposta_itens

Ctl proposta itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `proposta_id` | INTEGER | sim | FK → `ctl_propostas.id` (ao excluir: CASCADE) · índice |  | Proposta → ctl_propostas.id |
| `natureza_id` | INTEGER | sim | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `mes` | INTEGER | sim |  |  | Mes |
| `quantidade` | NUMERIC(15, 4) | sim |  | 1 | Quantidade |
| `valor_unitario` | NUMERIC(15, 2) | sim |  |  | Valor unitário |
| `tipo` | VARCHAR(12) | sim |  | DESPESA | Tipo |
| `descricao` | VARCHAR(200) | não |  |  | Descrição |

### ctl_propostas

Pedido de verba de um centro de custo para a versão em elaboração; aprovada, vira linha do orçamento.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `versao_id` | INTEGER | sim | FK → `ctl_versoes.id` · índice |  | Versão → ctl_versoes.id |
| `centro_custo_id` | INTEGER | sim | FK → `centros_custo.id` · índice |  | Centro de custo (centros_custo.id) |
| `titulo` | VARCHAR(120) | sim |  |  | Título |
| `justificativa` | TEXT | sim |  |  | Justificativa |
| `prioridade` | VARCHAR(10) | sim |  | MEDIA | Prioridade. ALTA / MEDIA / BAIXA |
| `estado` | VARCHAR(10) | sim | · índice | RASCUNHO | Situação no fluxo. RASCUNHO/ENVIADA/APROVADA/REPROVADA |
| `valor_pleiteado` | NUMERIC(15, 2) | sim |  | 0 | Valor pleiteado |
| `valor_aprovado` | NUMERIC(15, 2) | não |  |  | Valor aprovado |
| `solicitante_id` | INTEGER | não | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `decisor_id` | INTEGER | não | FK → `usuarios.id` |  | Decisor → usuarios.id |
| `parecer` | VARCHAR(500) | não |  |  | Parecer |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctl_regras_rateio

Distribui o custo de um centro (serviço compartilhado) para os centros que usam, por percentual.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `centro_origem_id` | INTEGER | sim | FK → `centros_custo.id` |  | Centro origem → centros_custo.id |
| `criterio` | VARCHAR(60) | sim |  |  | Criterio. texto do critério (área, headcount, horas) |
| `destinos` | TEXT | sim |  |  | Destinos. JSON: [{"centro_custo_id": n, "percentual": p}] |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctl_remanejamentos

Transferência de verba entre linhas do orçamento aprovado, limitada ao saldo disponível da origem.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `versao_id` | INTEGER | sim | FK → `ctl_versoes.id` · índice |  | Versão → ctl_versoes.id |
| `natureza_origem_id` | INTEGER | sim | FK → `naturezas_financeiras.id` |  | Natureza origem → naturezas_financeiras.id |
| `centro_origem_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro origem → centros_custo.id |
| `mes_origem` | INTEGER | sim |  |  | Mes origem |
| `natureza_destino_id` | INTEGER | sim | FK → `naturezas_financeiras.id` |  | Natureza destino → naturezas_financeiras.id |
| `centro_destino_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro destino → centros_custo.id |
| `mes_destino` | INTEGER | sim |  |  | Mes destino |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |
| `motivo` | VARCHAR(500) | sim |  |  | Motivo |
| `estado` | VARCHAR(10) | sim |  | PENDENTE | Situação no fluxo. PENDENTE / APLICADO / REPROVADO |
| `solicitante_id` | INTEGER | não | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `decisor_id` | INTEGER | não | FK → `usuarios.id` |  | Decisor → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### ctl_versoes

Uma versão do orçamento do ano (original, revisão) ou um forecast com cenário.

Únicas em conjunto: (coligada_id, ano, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `ano` | INTEGER | sim |  |  | Ano |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `tipo` | VARCHAR(10) | sim |  | ORCAMENTO | Tipo. ORCAMENTO / FORECAST |
| `cenario` | VARCHAR(10) | sim |  | BASE | Cenario. BASE / OTIMISTA / PESSIMISTA |
| `estado` | VARCHAR(12) | sim | · índice | RASCUNHO | Situação no fluxo. RASCUNHO / APROVADO / ENCERRADO |
| `premissas` | TEXT | não |  |  | Premissas |
| `data_revisao` | DATE | não |  |  | Data revisao |
| `base_versao_id` | INTEGER | não | FK → `ctl_versoes.id` |  | Base versão → ctl_versoes.id |
| `aprovado_por` | INTEGER | não | FK → `usuarios.id` |  | Aprovado por → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### eventos_contabeis

Regra de contabilização de um tipo de movimento:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `tipo_movimento_id` | INTEGER | sim | FK → `tipos_movimento.id` (ao excluir: CASCADE) · índice |  | Tipo movimento → tipos_movimento.id |
| `sequencia` | INTEGER | sim |  | 1 | Sequencia |
| `campo` | VARCHAR(15) | sim |  |  | Campo |
| `conta_debito_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta débito → plano_contas.id |
| `debito_parametro` | VARCHAR(40) | não |  |  | Débito parâmetro. ex.: CLIENTES |
| `conta_credito_id` | INTEGER | não | FK → `plano_contas.id` |  | Conta crédito → plano_contas.id |
| `credito_parametro` | VARCHAR(40) | não |  |  | Crédito parâmetro |
| `historico` | VARCHAR(200) | sim |  | {tipo} {numero} - {parceiro} | Histórico |

### historicos_padrao

Historicos padrao

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(10) | sim |  |  | Código |
| `texto` | VARCHAR(200) | sim |  |  | Texto |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### lancamentos_contabeis

Lançamentos contábeis (cabeçalho). Os valores ficam nas partidas.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | não | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número do lançamento |
| `data` | DATE | sim | · índice |  | Data do lançamento |
| `historico` | VARCHAR(250) | sim |  |  | Histórico |
| `origem` | VARCHAR(20) | sim |  | MANUAL | Origem: MANUAL, MOVIMENTO, BAIXA, FOLHA... |
| `origem_id` | INTEGER | não | · índice |  | Origem |
| `estornado` | BOOLEAN | sim |  | False | Lançamento estornado |
| `estorno_de_id` | INTEGER | não | FK → `lancamentos_contabeis.id` |  | Estorno de → lancamentos_contabeis.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### orcamentos_contabeis

Orcamentos contábeis

Únicas em conjunto: (coligada_id, conta_id, centro_custo_id, ano, mes)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` |  | Empresa (coligadas.id) |
| `conta_id` | INTEGER | sim | FK → `plano_contas.id` |  | Conta → plano_contas.id |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `ano` | INTEGER | sim |  |  | Ano |
| `mes` | INTEGER | sim |  |  | Mes |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |

### parametros_contabeis

Contas usadas pela integração (ex.:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `coligada_id` | INTEGER | sim | PK FK → `coligadas.id` |  | Empresa (coligadas.id) |
| `chave` | VARCHAR(40) | sim | PK |  | Chave |
| `conta_id` | INTEGER | sim | FK → `plano_contas.id` |  | Conta → plano_contas.id |

### partidas_contabeis

Partidas (débitos e créditos) dos lançamentos contábeis.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `lancamento_id` | INTEGER | sim | FK → `lancamentos_contabeis.id` (ao excluir: CASCADE) · índice |  | Lançamento (lancamentos_contabeis.id) |
| `conta_id` | INTEGER | sim | FK → `plano_contas.id` · índice |  | Conta contábil (plano_contas.id) |
| `tipo` | VARCHAR(1) | sim |  |  | D débito, C crédito |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor da partida |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `historico` | VARCHAR(250) | não |  |  | Histórico |

### periodos_contabeis

Periodos contábeis

Únicas em conjunto: (coligada_id, ano, mes)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` |  | Empresa (coligadas.id) |
| `ano` | INTEGER | sim |  |  | Ano |
| `mes` | INTEGER | sim |  |  | Mes |
| `fechado` | BOOLEAN | sim |  | False | Fechado |

### plano_contas

Plano de contas contábil da empresa.

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(30) | sim | · índice |  | Código da conta (ex.: 1.1.01.001) |
| `descricao` | VARCHAR(120) | sim |  |  | Nome da conta |
| `tipo` | VARCHAR(10) | sim |  |  | SINTETICA ou ANALITICA |
| `natureza` | VARCHAR(8) | sim |  |  | DEVEDORA ou CREDORA |
| `grupo` | VARCHAR(20) | sim |  |  | Grupo (ativo, passivo, receita...) |
| `grupo_dre` | VARCHAR(25) | não |  |  | Linha da DRE |
| `codigo_referencial` | VARCHAR(30) | não |  |  | Código referencial. plano referencial SPED ECD |
| `exige_centro_custo` | BOOLEAN | sim |  | False | Exige centro custo |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |
