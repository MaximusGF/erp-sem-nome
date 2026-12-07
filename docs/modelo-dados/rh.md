# RH e folha

104 tabelas, 1221 colunas, 274 chaves estrangeiras, em 31 diagramas. Gerado do código por `backend/tools/gerar_modelo_dados.py`; não edite à mão.

[← Visão geral](README.md) · [Visualizador interativo](visualizador.html#RH)

## Tabelas

| Tabela | O que guarda | Colunas |
|---|---|---|
| [`cargos`](#cargos) | Cargos | 13 |
| [`departamentos`](#departamentos) | Departamentos | 9 |
| [`eventos_folha`](#eventos-folha) | Verba da folha com incidências (como os eventos do RM Labore). | 13 |
| [`faixas_inss`](#faixas-inss) | Faixas inss | 4 |
| [`faixas_irrf`](#faixas-irrf) | Faixas irrf | 5 |
| [`feriados`](#feriados) | Feriados estaduais/municipais (os nacionais são calculados). | 3 |
| [`ferias`](#ferias) | Férias | 14 |
| [`folhas`](#folhas) | Período de cálculo (MENSAL, ADIANTAMENTO, DECIMO_1, DECIMO_2). | 9 |
| [`funcionarios`](#funcionarios) | Funcionários (cadastro da folha). | 34 |
| [`holerite_itens`](#holerite-itens) | Holerite itens | 7 |
| [`holerites`](#holerites) | Recibo de pagamento (folha, adiantamento, 13º, férias ou rescisão). | 19 |
| [`lancamentos_folha`](#lancamentos-folha) | Lançamento variável do mês (horas extras, faltas, comissões...). | 11 |
| [`parametros_folha`](#parametros-folha) | Parâmetros folha | 16 |
| [`rescisoes`](#rescisoes) | Rescisoes | 13 |
| [`rh_admissao_documentos`](#rh-admissao-documentos) | Rh admissao documentos | 6 |
| [`rh_admissoes`](#rh-admissoes) | Rh admissoes | 32 |
| [`rh_afastamento_prorrogacoes`](#rh-afastamento-prorrogacoes) | Rh afastamento prorrogacoes | 5 |
| [`rh_afastamentos`](#rh-afastamentos) | Rh afastamentos | 15 |
| [`rh_apuracoes_ponto`](#rh-apuracoes-ponto) | Rh apuracoes ponto | 24 |
| [`rh_avaliacao_competencias`](#rh-avaliacao-competencias) | Rh avaliacao competencias | 6 |
| [`rh_avaliacoes`](#rh-avaliacoes) | Rh avaliacoes | 16 |
| [`rh_avisos_ponto`](#rh-avisos-ponto) | Aviso de divergência já enviado ao colaborador (um por funcionário + dia + tipo: | 8 |
| [`rh_banco_horas`](#rh-banco-horas) | Rh banco horas | 8 |
| [`rh_beneficiarios`](#rh-beneficiarios) | Rh beneficiarios | 6 |
| [`rh_beneficios`](#rh-beneficios) | Rh beneficios | 13 |
| [`rh_biometrias_faciais`](#rh-biometrias-faciais) | Rosto cadastrado do funcionário (um ativo por funcionário). | 16 |
| [`rh_candidato_bases_legais`](#rh-candidato-bases-legais) | LGPD: finalidade, base legal e retenção dos dados de cada candidato. | 8 |
| [`rh_candidaturas`](#rh-candidaturas) | Rh candidaturas | 20 |
| [`rh_cargo_competencias`](#rh-cargo-competencias) | Perfil do cargo: competências e nível esperado. | 4 |
| [`rh_cats`](#rh-cats) | Rh cats | 39 |
| [`rh_certificados`](#rh-certificados) | Rh certificados | 11 |
| [`rh_ciclos_desempenho`](#rh-ciclos-desempenho) | Ciclo com critérios versionados e peso; ao abrir a avaliação os critérios congelam. | 13 |
| [`rh_ciclos_desenvolvimento`](#rh-ciclos-desenvolvimento) | Rh ciclos desenvolvimento | 9 |
| [`rh_competencia_indicadores`](#rh-competencia-indicadores) | Comportamento observável esperado em cada nível. | 4 |
| [`rh_competencias`](#rh-competencias) | Rh competencias | 13 |
| [`rh_comunicado_ciencias`](#rh-comunicado-ciencias) | Ciência do colaborador num comunicado do RH (quem leu e quando). | 4 |
| [`rh_comunicados`](#rh-comunicados) | Rh comunicados | 10 |
| [`rh_controle_folha`](#rh-controle-folha) | Rh controle folha | 7 |
| [`rh_cursos`](#rh-cursos) | Rh cursos | 16 |
| [`rh_desempenho_participacoes`](#rh-desempenho-participacoes) | Autoavaliação → avaliação do gestor → devolutiva → ciência. | 21 |
| [`rh_dossie_documentos`](#rh-dossie-documentos) | Rh dossie documentos | 7 |
| [`rh_entrevistas`](#rh-entrevistas) | Rh entrevistas | 6 |
| [`rh_escala_dias`](#rh-escala-dias) | Rh escala dias | 6 |
| [`rh_escala_funcionarios`](#rh-escala-funcionarios) | Rh escala funcionários | 5 |
| [`rh_escala_niveis`](#rh-escala-niveis) | Rh escala niveis | 5 |
| [`rh_escalas`](#rh-escalas) | Rh escalas | 17 |
| [`rh_escalas_proficiencia`](#rh-escalas-proficiencia) | Escala de níveis. Publicar nova versão substitui a vigente, mas as avaliações antigas guardam a versão usada. | 9 |
| [`rh_esocial_eventos`](#rh-esocial-eventos) | Rh esocial eventos | 22 |
| [`rh_esocial_retornos`](#rh-esocial-retornos) | Rh esocial retornos | 6 |
| [`rh_exame_riscos`](#rh-exame-riscos) | Rh exame riscos | 6 |
| [`rh_exames`](#rh-exames) | Rh exames | 16 |
| [`rh_exposicoes`](#rh-exposicoes) | Condição ambiental do trabalho por trabalhador (S-2240), com início, fim e retificação. | 18 |
| [`rh_faixas_salariais`](#rh-faixas-salariais) | Rh faixas salariais | 6 |
| [`rh_gestores_imediatos`](#rh-gestores-imediatos) | Um período de gestão: | 10 |
| [`rh_identidades`](#rh-identidades) | Rh identidades | 13 |
| [`rh_integracao_folha`](#rh-integracao-folha) | Favorecidos e natureza dos títulos que a folha fechada gera no contas a pagar. | 11 |
| [`rh_interesses_carreira`](#rh-interesses-carreira) | Interesse e prontidão nunca promovem: | 13 |
| [`rh_justificativa_anexos`](#rh-justificativa-anexos) | Rh justificativa anexos | 9 |
| [`rh_justificativas_ponto`](#rh-justificativas-ponto) | Rh justificativas ponto | 21 |
| [`rh_liberacoes_sst`](#rh-liberacoes-sst) | Exceção concedida pelo SST para um funcionário em um tipo de atividade, com prazo e motivo. | 11 |
| [`rh_marcacoes`](#rh-marcacoes) | Marcação manual ou desconsideração de uma marcação importada (a original do REP nunca é alterada). | 15 |
| [`rh_matricula_etapas`](#rh-matricula-etapas) | Rh matricula etapas | 11 |
| [`rh_matriculas`](#rh-matriculas) | Rh matriculas | 10 |
| [`rh_movimentacoes`](#rh-movimentacoes) | Rh movimentacoes | 18 |
| [`rh_ocorrencias_ponto`](#rh-ocorrencias-ponto) | Rh ocorrencias ponto | 7 |
| [`rh_onboarding_itens`](#rh-onboarding-itens) | Rh onboarding itens | 12 |
| [`rh_onboarding_modelos`](#rh-onboarding-modelos) | Rh onboarding modelos | 8 |
| [`rh_onboardings`](#rh-onboardings) | Rh onboardings | 14 |
| [`rh_papeis`](#rh-papeis) | Rh papeis | 8 |
| [`rh_pdi_acoes`](#rh-pdi-acoes) | Rh pdi acoes | 12 |
| [`rh_pdi_avaliacoes`](#rh-pdi-avaliacoes) | Avaliação independente do PDI: | 9 |
| [`rh_pdi_checkins`](#rh-pdi-checkins) | Rh pdi checkins | 8 |
| [`rh_pdi_documentos`](#rh-pdi-documentos) | Rh pdi documentos | 10 |
| [`rh_pdi_eventos`](#rh-pdi-eventos) | Rh pdi eventos | 8 |
| [`rh_pdis`](#rh-pdis) | PDI (hr_development_plans): | 30 |
| [`rh_plano_demandas`](#rh-plano-demandas) | Rh plano demandas | 7 |
| [`rh_planos_capacidade`](#rh-planos-capacidade) | hr_workforce_plans: simular → validar → publicar → replanejar. Oferta só em contagem (sem avaliações). | 14 |
| [`rh_ponto_facial_desafios`](#rh-ponto-facial-desafios) | Desafio de prova de vida emitido pelo servidor: | 10 |
| [`rh_ponto_facial_tentativas`](#rh-ponto-facial-tentativas) | Cada tentativa de cadastro ou de marcação, aprovada ou não (trilha para o RH conferir quem tentou). | 21 |
| [`rh_ponto_pedidos_tablet`](#rh-ponto-pedidos-tablet) | claude-2 — Pedido de autorização feito pelo próprio tablet: | 12 |
| [`rh_ponto_pendencias`](#rh-ponto-pendencias) | Marcação recebida que não entrou na base do ponto: | 11 |
| [`rh_ponto_regras_intervalo`](#rh-ponto-regras-intervalo) | Tempo de almoço por área (departamento) e/ou cargo. | 12 |
| [`rh_ponto_tentativas`](#rh-ponto-tentativas) | Tentativa de marcação pelo canal online: | 12 |
| [`rh_ponto_totens`](#rh-ponto-totens) | Tablet da empresa autorizado pelo RH a registrar ponto pelo rosto (sem login de pessoa). | 10 |
| [`rh_proficiencias`](#rh-proficiencias) | Nível comprovado. Nunca é editado: nova validação substitui a anterior, que fica no histórico. | 14 |
| [`rh_propostas_escala`](#rh-propostas-escala) | Rascunho de escala sugerido pelo sistema; só vira atribuição quando o gestor aprova. | 17 |
| [`rh_quadro_lotacao`](#rh-quadro-lotacao) | Posições previstas por filial, departamento e cargo (gestão de posições e planejamento de pessoal). | 8 |
| [`rh_registradores_ponto`](#rh-registradores-ponto) | REP autorizado a enviar marcações de uma filial (cadastro de registradores). | 8 |
| [`rh_requisicoes_vaga`](#rh-requisicoes-vaga) | Rh requisições vaga | 22 |
| [`rh_requisitos_competencia`](#rh-requisitos-competencia) | Projeto pede competência mínima; recebe só elegibilidade (sim/não), nunca notas ou avaliações. | 14 |
| [`rh_requisitos_sst`](#rh-requisitos-sst) | O que a atividade exige de quem vai executá-la. | 11 |
| [`rh_sindicatos`](#rh-sindicatos) | Rh sindicatos | 9 |
| [`rh_solicitacoes`](#rh-solicitacoes) | Rh solicitacoes | 13 |
| [`rh_sucessoes`](#rh-sucessoes) | Sucessor indicado para um cargo crítico, com a prontidão simulada pela trilha de carreira. | 12 |
| [`rh_treinamento_presencas`](#rh-treinamento-presencas) | Rh treinamento presencas | 6 |
| [`rh_treinamento_resultados`](#rh-treinamento-resultados) | Rh treinamento resultados | 7 |
| [`rh_treinamentos`](#rh-treinamentos) | Rh treinamentos | 17 |
| [`rh_trilha_etapas`](#rh-trilha-etapas) | Rh trilha etapas | 7 |
| [`rh_trilhas`](#rh-trilhas) | Trilha de aprendizagem (hr_learning_paths). | 12 |
| [`rh_trilhas_carreira`](#rh-trilhas-carreira) | Rh trilhas carreira | 10 |
| [`rh_vaga_competencias`](#rh-vaga-competencias) | Rh vaga competencias | 5 |
| [`rh_vaga_etapas`](#rh-vaga-etapas) | Rh vaga etapas | 8 |
| [`rh_vinculos`](#rh-vinculos) | Rh vinculos | 9 |
| [`usuario_preferencias`](#usuario-preferencias) | Preferências do próprio usuário (idioma). | 2 |

## Diagramas de entidades e relacionamentos

O módulo está dividido em grupos: uma tabela central e as que dependem dela. Cada caixa mostra as chaves (PK primária, FK estrangeira, UK única); as colunas completas estão no dicionário. As ligações com tabelas de fora do grupo vêm listadas abaixo de cada diagrama. Linha `||--o{`: ligação obrigatória; `|o--o{`: opcional. O rótulo é a coluna que liga.

As ligações com `usuarios` (quem criou, aprovou ou é responsável), `coligadas` (empresa) e `filiais` ficam fora dos desenhos, porque quase toda tabela tem; elas aparecem como FK na caixa e no dicionário.

### 1. funcionarios e as tabelas que dependem dela

![funcionarios e as tabelas que dependem dela](diagramas/rh-1.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    funcionarios {
        int id PK
        int filial_id FK
        varchar cpf UK
        int cargo_id FK
        int departamento_id FK
        int sindicato_id FK
        int parceiro_id FK
    }
    departamentos {
        int id PK
        int coligada_id FK
        varchar codigo UK
        int centro_custo_id FK
        int pai_id FK
        int responsavel_id FK
    }
    rh_pdis {
        int id PK
        int coligada_id FK
        int filial_id FK
        int funcionario_id FK
        int gestor_id FK
        int ciclo_id FK
        int competencia_id FK
        int avaliacao_origem_id FK
        int requisito_id FK
        int pacto_gestor_id FK
        int replanejado_de_id FK
        int proficiencia_id FK
    }
    rh_apuracoes_ponto {
        int id PK
        int filial_id FK
        int funcionario_id FK
        int escala_id FK
        int aprovador_id FK
    }
    rh_esocial_eventos {
        int id PK
        int coligada_id FK
        int filial_id FK
        int funcionario_id FK
        varchar identificador UK
        int retificado_id FK
    }
    rh_admissoes {
        int id PK
        int filial_id FK
        int requisicao_id FK
        int candidatura_id FK
        int cargo_id FK
        int departamento_id FK
        int sindicato_id FK
        int escala_id FK
        int perfil_acesso_id FK
        int funcionario_id FK
        int usuario_id FK
        int responsavel_rh_id FK
    }
    rh_avaliacoes {
        int id PK
        int filial_id FK
        int funcionario_id FK
        int avaliador_id FK
    }
    ferias {
        int id PK
        int funcionario_id FK
    }
    departamentos ||--o{ funcionarios : "departamento_id"
    departamentos |o--o{ departamentos : "pai_id"
    funcionarios |o--o{ departamentos : "responsavel_id"
    rh_avaliacoes |o--o{ rh_pdis : "avaliacao_origem_id"
    funcionarios ||--o{ rh_pdis : "funcionario_id"
    rh_pdis |o--o{ rh_pdis : "replanejado_de_id"
    funcionarios ||--o{ rh_apuracoes_ponto : "funcionario_id"
    funcionarios |o--o{ rh_esocial_eventos : "funcionario_id"
    rh_esocial_eventos |o--o{ rh_esocial_eventos : "retificado_id"
    departamentos ||--o{ rh_admissoes : "departamento_id"
    funcionarios |o--o{ rh_admissoes : "funcionario_id"
    funcionarios ||--o{ rh_avaliacoes : "funcionario_id"
    funcionarios ||--o{ ferias : "funcionario_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `departamentos.centro_custo_id` → `centros_custo` (Contábil e controladoria); `funcionarios.cargo_id` → `cargos` (RH e folha); `funcionarios.parceiro_id` → `parceiros` (Cadastros); `funcionarios.sindicato_id` → `rh_sindicatos` (RH e folha); `rh_admissoes.candidatura_id` → `rh_candidaturas` (RH e folha); `rh_admissoes.cargo_id` → `cargos` (RH e folha); `rh_admissoes.escala_id` → `rh_escalas` (RH e folha); `rh_admissoes.perfil_acesso_id` → `perfis` (Segurança (perfis e governança de acessos)); `rh_admissoes.requisicao_id` → `rh_requisicoes_vaga` (RH e folha); `rh_admissoes.sindicato_id` → `rh_sindicatos` (RH e folha); `rh_apuracoes_ponto.escala_id` → `rh_escalas` (RH e folha); `rh_pdis.ciclo_id` → `rh_ciclos_desenvolvimento` (RH e folha); `rh_pdis.competencia_id` → `rh_competencias` (RH e folha); `rh_pdis.proficiencia_id` → `rh_proficiencias` (RH e folha); `rh_pdis.requisito_id` → `rh_requisitos_competencia` (RH e folha).

### 2. funcionarios e as tabelas que dependem dela

![funcionarios e as tabelas que dependem dela](diagramas/rh-2.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    funcionarios {
        int id PK
        int filial_id FK
        varchar cpf UK
        int cargo_id FK
        int departamento_id FK
        int sindicato_id FK
        int parceiro_id FK
    }
    holerites {
        int id PK
        int funcionario_id FK
        int folha_id FK
        int ferias_id FK
        int rescisao_id FK
    }
    rescisoes {
        int id PK
        int funcionario_id FK,UK
    }
    rh_afastamentos {
        int id PK
        int filial_id FK
        int funcionario_id FK
    }
    rh_beneficios {
        int id PK
        int filial_id FK
        int funcionario_id FK
    }
    rh_exames {
        int id PK
        int filial_id FK
        int funcionario_id FK
    }
    rh_justificativas_ponto {
        int id PK
        int filial_id FK
        int funcionario_id FK
        int solicitante_id FK
        int ocorrencia_id FK
        int marcacao_importada_id FK
        int decisor_id FK
        int ajuste_id FK
        int gestor_id FK
    }
    rh_marcacoes {
        int id PK
        int filial_id FK
        int funcionario_id FK
        int marcacao_importada_id FK
        int solicitante_id FK
        int aprovador_id FK
    }
    funcionarios ||--o{ holerites : "funcionario_id"
    rescisoes |o--o{ holerites : "rescisao_id"
    funcionarios ||--o{ rescisoes : "funcionario_id"
    funcionarios ||--o{ rh_afastamentos : "funcionario_id"
    funcionarios ||--o{ rh_beneficios : "funcionario_id"
    funcionarios ||--o{ rh_exames : "funcionario_id"
    rh_marcacoes |o--o{ rh_justificativas_ponto : "ajuste_id"
    funcionarios ||--o{ rh_justificativas_ponto : "funcionario_id"
    funcionarios ||--o{ rh_marcacoes : "funcionario_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `funcionarios.cargo_id` → `cargos` (RH e folha); `funcionarios.departamento_id` → `departamentos` (RH e folha); `funcionarios.parceiro_id` → `parceiros` (Cadastros); `funcionarios.sindicato_id` → `rh_sindicatos` (RH e folha); `holerites.ferias_id` → `ferias` (RH e folha); `holerites.folha_id` → `folhas` (RH e folha); `rh_justificativas_ponto.marcacao_importada_id` → `imp_marcacoes_ponto` (Integrações e importações); `rh_justificativas_ponto.ocorrencia_id` → `rh_ocorrencias_ponto` (RH e folha); `rh_marcacoes.marcacao_importada_id` → `imp_marcacoes_ponto` (Integrações e importações).

### 3. funcionarios e as tabelas que dependem dela

![funcionarios e as tabelas que dependem dela](diagramas/rh-3.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    funcionarios {
        int id PK
        int filial_id FK
        varchar cpf UK
        int cargo_id FK
        int departamento_id FK
        int sindicato_id FK
        int parceiro_id FK
    }
    rh_matriculas {
        int id PK
        int trilha_id FK
        int funcionario_id FK
    }
    rh_onboardings {
        int id PK
        int coligada_id FK
        int funcionario_id FK
        int modelo_id FK
        int padrinho_id FK
    }
    rh_ponto_tentativas {
        int id PK
        int usuario_id FK
        int funcionario_id FK
        int registrador_id FK
    }
    rh_proficiencias {
        int id PK
        int funcionario_id FK
        int competencia_id FK
        int escala_id FK
        int avaliador_id FK
    }
    lancamentos_folha {
        int id PK
        int funcionario_id FK
        int evento_id FK
        int apuracao_id FK
    }
    rh_avisos_ponto {
        int id PK
        int funcionario_id FK
        int apuracao_id FK
        int usuario_id FK
    }
    rh_banco_horas {
        int id PK
        int funcionario_id FK
        int apuracao_id FK
    }
    funcionarios ||--o{ rh_matriculas : "funcionario_id"
    funcionarios ||--o{ rh_onboardings : "funcionario_id"
    funcionarios ||--o{ rh_ponto_tentativas : "funcionario_id"
    funcionarios ||--o{ rh_proficiencias : "funcionario_id"
    funcionarios ||--o{ lancamentos_folha : "funcionario_id"
    funcionarios ||--o{ rh_avisos_ponto : "funcionario_id"
    funcionarios ||--o{ rh_banco_horas : "funcionario_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `funcionarios.cargo_id` → `cargos` (RH e folha); `funcionarios.departamento_id` → `departamentos` (RH e folha); `funcionarios.parceiro_id` → `parceiros` (Cadastros); `funcionarios.sindicato_id` → `rh_sindicatos` (RH e folha); `lancamentos_folha.apuracao_id` → `rh_apuracoes_ponto` (RH e folha); `lancamentos_folha.evento_id` → `eventos_folha` (RH e folha); `rh_avisos_ponto.apuracao_id` → `rh_apuracoes_ponto` (RH e folha); `rh_banco_horas.apuracao_id` → `rh_apuracoes_ponto` (RH e folha); `rh_matriculas.trilha_id` → `rh_trilhas` (RH e folha); `rh_onboardings.modelo_id` → `rh_onboarding_modelos` (RH e folha); `rh_ponto_tentativas.registrador_id` → `rh_registradores_ponto` (RH e folha); `rh_proficiencias.competencia_id` → `rh_competencias` (RH e folha); `rh_proficiencias.escala_id` → `rh_escalas_proficiencia` (RH e folha).

### 4. funcionarios e as tabelas que dependem dela

![funcionarios e as tabelas que dependem dela](diagramas/rh-4.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    funcionarios {
        int id PK
        int filial_id FK
        varchar cpf UK
        int cargo_id FK
        int departamento_id FK
        int sindicato_id FK
        int parceiro_id FK
    }
    rh_biometrias_faciais {
        int id PK
        int funcionario_id FK
        int usuario_id FK
        int revogada_por_id FK
        int cadastrado_por_id FK
    }
    rh_cats {
        int id PK
        int filial_id FK
        int funcionario_id FK
        int cat_origem_id FK
        int evento_id FK
    }
    rh_certificados {
        int id PK
        varchar codigo UK
        int funcionario_id FK
        int curso_id FK
        int progresso_id FK,UK
    }
    rh_desempenho_participacoes {
        int id PK
        int ciclo_id FK
        int funcionario_id FK
        int gestor_id FK
    }
    rh_dossie_documentos {
        int id PK
        int funcionario_id FK
        int documento_id FK,UK
        int enviado_por_id FK
    }
    rh_escala_funcionarios {
        int id PK
        int funcionario_id FK
        int escala_id FK
    }
    rh_exposicoes {
        int id PK
        int filial_id FK
        int funcionario_id FK
        int substituida_por_id FK
        int evento_id FK
        int evento_fim_id FK
    }
    funcionarios ||--o{ rh_biometrias_faciais : "funcionario_id"
    rh_cats |o--o{ rh_cats : "cat_origem_id"
    funcionarios ||--o{ rh_cats : "funcionario_id"
    funcionarios ||--o{ rh_certificados : "funcionario_id"
    funcionarios ||--o{ rh_desempenho_participacoes : "funcionario_id"
    funcionarios ||--o{ rh_dossie_documentos : "funcionario_id"
    funcionarios ||--o{ rh_escala_funcionarios : "funcionario_id"
    funcionarios ||--o{ rh_exposicoes : "funcionario_id"
    rh_exposicoes |o--o{ rh_exposicoes : "substituida_por_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `funcionarios.cargo_id` → `cargos` (RH e folha); `funcionarios.departamento_id` → `departamentos` (RH e folha); `funcionarios.parceiro_id` → `parceiros` (Cadastros); `funcionarios.sindicato_id` → `rh_sindicatos` (RH e folha); `rh_cats.evento_id` → `rh_esocial_eventos` (RH e folha); `rh_certificados.curso_id` → `rh_cursos` (RH e folha); `rh_certificados.progresso_id` → `rh_matricula_etapas` (RH e folha); `rh_desempenho_participacoes.ciclo_id` → `rh_ciclos_desempenho` (RH e folha); `rh_dossie_documentos.documento_id` → `doc_documentos` (Documentos); `rh_escala_funcionarios.escala_id` → `rh_escalas` (RH e folha); `rh_exposicoes.evento_fim_id` → `rh_esocial_eventos` (RH e folha); `rh_exposicoes.evento_id` → `rh_esocial_eventos` (RH e folha).

### 5. funcionarios e as tabelas que dependem dela

![funcionarios e as tabelas que dependem dela](diagramas/rh-5.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    funcionarios {
        int id PK
        int filial_id FK
        varchar cpf UK
        int cargo_id FK
        int departamento_id FK
        int sindicato_id FK
        int parceiro_id FK
    }
    rh_gestores_imediatos {
        int id PK
        int funcionario_id FK
        int gestor_id FK
        int definido_por_id FK
        int encerrado_por_id FK
    }
    rh_identidades {
        int id PK
        int funcionario_id FK,UK
        int usuario_id FK,UK
        int vinculado_por_id FK
        int revogado_por_id FK
    }
    rh_interesses_carreira {
        int id PK
        int trilha_id FK
        int funcionario_id FK
        int registrado_por_id FK
        int avaliado_por_id FK
    }
    rh_liberacoes_sst {
        int id PK
        int coligada_id FK
        int funcionario_id FK
        int concedida_por_id FK
    }
    rh_movimentacoes {
        int id PK
        int funcionario_id FK
        int filial_origem_id FK
        int solicitante_id FK
        int aprovador_id FK
        int aplicado_por_id FK
        int cancelado_por_id FK
    }
    rh_papeis {
        int id PK
        int funcionario_id FK
    }
    rh_ponto_facial_tentativas {
        int id PK
        int usuario_id FK
        int totem_id FK
        int funcionario_id FK
        int desafio_id FK
        int tentativa_ponto_id FK
    }
    funcionarios ||--o{ rh_gestores_imediatos : "funcionario_id"
    funcionarios ||--o{ rh_gestores_imediatos : "gestor_id"
    funcionarios ||--o{ rh_identidades : "funcionario_id"
    funcionarios ||--o{ rh_interesses_carreira : "funcionario_id"
    funcionarios ||--o{ rh_liberacoes_sst : "funcionario_id"
    funcionarios ||--o{ rh_movimentacoes : "funcionario_id"
    funcionarios ||--o{ rh_papeis : "funcionario_id"
    funcionarios |o--o{ rh_ponto_facial_tentativas : "funcionario_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `funcionarios.cargo_id` → `cargos` (RH e folha); `funcionarios.departamento_id` → `departamentos` (RH e folha); `funcionarios.parceiro_id` → `parceiros` (Cadastros); `funcionarios.sindicato_id` → `rh_sindicatos` (RH e folha); `rh_interesses_carreira.trilha_id` → `rh_trilhas_carreira` (RH e folha); `rh_ponto_facial_tentativas.desafio_id` → `rh_ponto_facial_desafios` (RH e folha); `rh_ponto_facial_tentativas.tentativa_ponto_id` → `rh_ponto_tentativas` (RH e folha); `rh_ponto_facial_tentativas.totem_id` → `rh_ponto_totens` (RH e folha).

### 6. funcionarios e as tabelas que dependem dela

![funcionarios e as tabelas que dependem dela](diagramas/rh-6.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    funcionarios {
        int id PK
        int filial_id FK
        varchar cpf UK
        int cargo_id FK
        int departamento_id FK
        int sindicato_id FK
        int parceiro_id FK
    }
    rh_ponto_pendencias {
        int id PK
        int funcionario_id FK
        int decidido_por_id FK
    }
    rh_solicitacoes {
        int id PK
        int filial_id FK
        int funcionario_id FK
        int atendente_id FK
    }
    rh_sucessoes {
        int id PK
        int coligada_id FK
        int cargo_id FK
        int sucessor_id FK
        int trilha_id FK
        int registrada_por_id FK
    }
    rh_treinamento_presencas {
        int id PK
        int treinamento_id FK
        int funcionario_id FK
    }
    rh_treinamento_resultados {
        int id PK
        int treinamento_id FK
        int funcionario_id FK
    }
    rh_vinculos {
        int id PK
        int funcionario_id FK
        int filial_id FK
    }
    funcionarios ||--o{ rh_ponto_pendencias : "funcionario_id"
    funcionarios ||--o{ rh_solicitacoes : "funcionario_id"
    funcionarios ||--o{ rh_sucessoes : "sucessor_id"
    funcionarios ||--o{ rh_treinamento_presencas : "funcionario_id"
    funcionarios ||--o{ rh_treinamento_resultados : "funcionario_id"
    funcionarios ||--o{ rh_vinculos : "funcionario_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `funcionarios.cargo_id` → `cargos` (RH e folha); `funcionarios.departamento_id` → `departamentos` (RH e folha); `funcionarios.parceiro_id` → `parceiros` (Cadastros); `funcionarios.sindicato_id` → `rh_sindicatos` (RH e folha); `rh_sucessoes.cargo_id` → `cargos` (RH e folha); `rh_sucessoes.trilha_id` → `rh_trilhas_carreira` (RH e folha); `rh_treinamento_presencas.treinamento_id` → `rh_treinamentos` (RH e folha); `rh_treinamento_resultados.treinamento_id` → `rh_treinamentos` (RH e folha).

### 7. cargos e as tabelas que dependem dela

![cargos e as tabelas que dependem dela](diagramas/rh-7.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cargos {
        int id PK
        int coligada_id FK
        varchar codigo UK
        int perfil_padrao_id FK
    }
    rh_requisicoes_vaga {
        int id PK
        int coligada_id FK
        int filial_id FK
        int departamento_id FK
        int centro_custo_id FK
        int cargo_id FK
        int responsavel_rh_id FK
        int solicitante_id FK
    }
    rh_trilhas {
        int id PK
        int coligada_id FK
        int publico_cargo_id FK
        int competencia_id FK
    }
    rh_trilhas_carreira {
        int id PK
        int coligada_id FK
        int cargo_origem_id FK
        int cargo_destino_id FK
    }
    rh_onboarding_modelos {
        int id PK
        int coligada_id FK
        int cargo_id FK
    }
    rh_cargo_competencias {
        int id PK
        int cargo_id FK
        int competencia_id FK
    }
    rh_faixas_salariais {
        int id PK
        int cargo_id FK
    }
    rh_plano_demandas {
        int id PK
        int plano_id FK
        int cargo_id FK
        int competencia_id FK
    }
    cargos ||--o{ rh_requisicoes_vaga : "cargo_id"
    cargos |o--o{ rh_trilhas : "publico_cargo_id"
    cargos ||--o{ rh_trilhas_carreira : "cargo_destino_id"
    cargos ||--o{ rh_trilhas_carreira : "cargo_origem_id"
    cargos |o--o{ rh_onboarding_modelos : "cargo_id"
    cargos ||--o{ rh_cargo_competencias : "cargo_id"
    cargos ||--o{ rh_faixas_salariais : "cargo_id"
    cargos |o--o{ rh_plano_demandas : "cargo_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cargos.perfil_padrao_id` → `perfis` (Segurança (perfis e governança de acessos)); `rh_cargo_competencias.competencia_id` → `rh_competencias` (RH e folha); `rh_plano_demandas.competencia_id` → `rh_competencias` (RH e folha); `rh_plano_demandas.plano_id` → `rh_planos_capacidade` (RH e folha); `rh_requisicoes_vaga.centro_custo_id` → `centros_custo` (Contábil e controladoria); `rh_requisicoes_vaga.departamento_id` → `departamentos` (RH e folha); `rh_trilhas.competencia_id` → `rh_competencias` (RH e folha).

### 8. cargos e as tabelas que dependem dela

![cargos e as tabelas que dependem dela](diagramas/rh-8.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    cargos {
        int id PK
        int coligada_id FK
        varchar codigo UK
        int perfil_padrao_id FK
    }
    rh_ponto_regras_intervalo {
        int id PK
        int departamento_id FK
        int cargo_id FK
        int proponente_id FK
        int decisor_id FK
    }
    rh_quadro_lotacao {
        int id PK
        int filial_id FK
        int departamento_id FK
        int cargo_id FK
    }
    cargos |o--o{ rh_ponto_regras_intervalo : "cargo_id"
    cargos ||--o{ rh_quadro_lotacao : "cargo_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `cargos.perfil_padrao_id` → `perfis` (Segurança (perfis e governança de acessos)); `rh_ponto_regras_intervalo.departamento_id` → `departamentos` (RH e folha); `rh_quadro_lotacao.departamento_id` → `departamentos` (RH e folha).

### 9. rh_competencias e as tabelas que dependem dela

![rh_competencias e as tabelas que dependem dela](diagramas/rh-9.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_competencias {
        int id PK
        int coligada_id FK
    }
    rh_cursos {
        int id PK
        int coligada_id FK
        int competencia_id FK
    }
    rh_requisitos_competencia {
        int id PK
        int coligada_id FK
        int projeto_id FK
        int competencia_id FK
        int solicitante_id FK
    }
    rh_competencia_indicadores {
        int id PK
        int competencia_id FK
    }
    rh_propostas_escala {
        int id PK
        int filial_id FK
        int escala_id FK
        int departamento_id FK
        int competencia_id FK
        int proponente_id FK
        int decisor_id FK
    }
    rh_vaga_competencias {
        int id PK
        int requisicao_id FK
        int competencia_id FK
    }
    rh_competencias |o--o{ rh_cursos : "competencia_id"
    rh_competencias ||--o{ rh_requisitos_competencia : "competencia_id"
    rh_competencias ||--o{ rh_competencia_indicadores : "competencia_id"
    rh_competencias |o--o{ rh_propostas_escala : "competencia_id"
    rh_competencias ||--o{ rh_vaga_competencias : "competencia_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `rh_propostas_escala.departamento_id` → `departamentos` (RH e folha); `rh_propostas_escala.escala_id` → `rh_escalas` (RH e folha); `rh_requisitos_competencia.projeto_id` → `prj_projetos` (Projetos e obras); `rh_vaga_competencias.requisicao_id` → `rh_requisicoes_vaga` (RH e folha).

### 10. rh_escalas e as tabelas que dependem dela

![rh_escalas e as tabelas que dependem dela](diagramas/rh-10.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_escalas {
        int id PK
        varchar codigo UK
    }
    rh_escala_dias {
        int id PK
        int escala_id FK
    }
    rh_escalas ||--o{ rh_escala_dias : "escala_id"
```

</details>

### 11. rh_pdis e as tabelas que dependem dela

![rh_pdis e as tabelas que dependem dela](diagramas/rh-11.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_pdis {
        int id PK
        int coligada_id FK
        int filial_id FK
        int funcionario_id FK
        int gestor_id FK
        int ciclo_id FK
        int competencia_id FK
        int avaliacao_origem_id FK
        int requisito_id FK
        int pacto_gestor_id FK
        int replanejado_de_id FK
        int proficiencia_id FK
    }
    rh_pdi_acoes {
        int id PK
        int pdi_id FK
        int responsavel_id FK
        int treinamento_id FK
    }
    rh_pdi_avaliacoes {
        int id PK
        int pdi_id FK
        int avaliador_id FK
    }
    rh_pdi_checkins {
        int id PK
        int pdi_id FK
        int autor_id FK
    }
    rh_pdi_documentos {
        int id PK
        int pdi_id FK
        int acao_id FK
        int enviado_por_id FK
    }
    rh_pdi_eventos {
        int id PK
        int pdi_id FK
        int usuario_id FK
    }
    rh_pdis |o--o{ rh_pdis : "replanejado_de_id"
    rh_pdis ||--o{ rh_pdi_acoes : "pdi_id"
    rh_pdis ||--o{ rh_pdi_avaliacoes : "pdi_id"
    rh_pdis ||--o{ rh_pdi_checkins : "pdi_id"
    rh_pdi_acoes |o--o{ rh_pdi_documentos : "acao_id"
    rh_pdis ||--o{ rh_pdi_documentos : "pdi_id"
    rh_pdis ||--o{ rh_pdi_eventos : "pdi_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `rh_pdi_acoes.treinamento_id` → `rh_treinamentos` (RH e folha); `rh_pdis.avaliacao_origem_id` → `rh_avaliacoes` (RH e folha); `rh_pdis.ciclo_id` → `rh_ciclos_desenvolvimento` (RH e folha); `rh_pdis.competencia_id` → `rh_competencias` (RH e folha); `rh_pdis.funcionario_id` → `funcionarios` (RH e folha); `rh_pdis.proficiencia_id` → `rh_proficiencias` (RH e folha); `rh_pdis.requisito_id` → `rh_requisitos_competencia` (RH e folha).

### 12. rh_apuracoes_ponto e as tabelas que dependem dela

![rh_apuracoes_ponto e as tabelas que dependem dela](diagramas/rh-12.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_apuracoes_ponto {
        int id PK
        int filial_id FK
        int funcionario_id FK
        int escala_id FK
        int aprovador_id FK
    }
    rh_ocorrencias_ponto {
        int id PK
        int apuracao_id FK
    }
    rh_apuracoes_ponto ||--o{ rh_ocorrencias_ponto : "apuracao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `rh_apuracoes_ponto.escala_id` → `rh_escalas` (RH e folha); `rh_apuracoes_ponto.funcionario_id` → `funcionarios` (RH e folha).

### 13. rh_requisicoes_vaga e as tabelas que dependem dela

![rh_requisicoes_vaga e as tabelas que dependem dela](diagramas/rh-13.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_requisicoes_vaga {
        int id PK
        int coligada_id FK
        int filial_id FK
        int departamento_id FK
        int centro_custo_id FK
        int cargo_id FK
        int responsavel_rh_id FK
        int solicitante_id FK
    }
    rh_candidaturas {
        int id PK
        int requisicao_id FK
        int filial_id FK
        int admissao_id FK
    }
    rh_vaga_etapas {
        int id PK
        int requisicao_id FK
        int responsavel_id FK
    }
    rh_requisicoes_vaga ||--o{ rh_candidaturas : "requisicao_id"
    rh_requisicoes_vaga ||--o{ rh_vaga_etapas : "requisicao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `rh_candidaturas.admissao_id` → `rh_admissoes` (RH e folha); `rh_requisicoes_vaga.cargo_id` → `cargos` (RH e folha); `rh_requisicoes_vaga.centro_custo_id` → `centros_custo` (Contábil e controladoria); `rh_requisicoes_vaga.departamento_id` → `departamentos` (RH e folha).

### 14. rh_candidaturas e as tabelas que dependem dela

![rh_candidaturas e as tabelas que dependem dela](diagramas/rh-14.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_candidaturas {
        int id PK
        int requisicao_id FK
        int filial_id FK
        int admissao_id FK
    }
    rh_candidato_bases_legais {
        int id PK
        int candidatura_id FK,UK
        int registrado_por_id FK
    }
    rh_entrevistas {
        int id PK
        int candidatura_id FK
    }
    rh_candidaturas ||--o{ rh_candidato_bases_legais : "candidatura_id"
    rh_candidaturas ||--o{ rh_entrevistas : "candidatura_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `rh_candidaturas.admissao_id` → `rh_admissoes` (RH e folha); `rh_candidaturas.requisicao_id` → `rh_requisicoes_vaga` (RH e folha).

### 15. rh_esocial_eventos e as tabelas que dependem dela

![rh_esocial_eventos e as tabelas que dependem dela](diagramas/rh-15.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_esocial_eventos {
        int id PK
        int coligada_id FK
        int filial_id FK
        int funcionario_id FK
        varchar identificador UK
        int retificado_id FK
    }
    rh_esocial_retornos {
        int id PK
        int evento_id FK
    }
    rh_esocial_eventos |o--o{ rh_esocial_eventos : "retificado_id"
    rh_esocial_eventos ||--o{ rh_esocial_retornos : "evento_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `rh_esocial_eventos.funcionario_id` → `funcionarios` (RH e folha).

### 16. rh_ponto_totens e as tabelas que dependem dela

![rh_ponto_totens e as tabelas que dependem dela](diagramas/rh-16.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_ponto_totens {
        int id PK
        int filial_id FK
        varchar token_hash UK
        int criado_por_id FK
    }
    rh_ponto_facial_desafios {
        int id PK
        int usuario_id FK
        int totem_id FK
        varchar nonce UK
    }
    rh_ponto_pedidos_tablet {
        int id PK
        varchar token_hash UK
        int totem_id FK
        int decidido_por_id FK
    }
    rh_ponto_totens |o--o{ rh_ponto_facial_desafios : "totem_id"
    rh_ponto_totens |o--o{ rh_ponto_pedidos_tablet : "totem_id"
```

</details>

### 17. folhas e as tabelas que dependem dela

![folhas e as tabelas que dependem dela](diagramas/rh-17.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    folhas {
        int id PK
        int filial_id FK
    }
    rh_controle_folha {
        int id PK
        int folha_id FK
        int usuario_id FK
    }
    folhas ||--o{ rh_controle_folha : "folha_id"
```

</details>

### 18. rh_admissoes e as tabelas que dependem dela

![rh_admissoes e as tabelas que dependem dela](diagramas/rh-18.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_admissoes {
        int id PK
        int filial_id FK
        int requisicao_id FK
        int candidatura_id FK
        int cargo_id FK
        int departamento_id FK
        int sindicato_id FK
        int escala_id FK
        int perfil_acesso_id FK
        int funcionario_id FK
        int usuario_id FK
        int responsavel_rh_id FK
    }
    rh_admissao_documentos {
        int id PK
        int admissao_id FK
    }
    rh_admissoes ||--o{ rh_admissao_documentos : "admissao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `rh_admissoes.candidatura_id` → `rh_candidaturas` (RH e folha); `rh_admissoes.cargo_id` → `cargos` (RH e folha); `rh_admissoes.departamento_id` → `departamentos` (RH e folha); `rh_admissoes.escala_id` → `rh_escalas` (RH e folha); `rh_admissoes.funcionario_id` → `funcionarios` (RH e folha); `rh_admissoes.perfil_acesso_id` → `perfis` (Segurança (perfis e governança de acessos)); `rh_admissoes.requisicao_id` → `rh_requisicoes_vaga` (RH e folha); `rh_admissoes.sindicato_id` → `rh_sindicatos` (RH e folha).

### 19. rh_avaliacoes e as tabelas que dependem dela

![rh_avaliacoes e as tabelas que dependem dela](diagramas/rh-19.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_avaliacoes {
        int id PK
        int filial_id FK
        int funcionario_id FK
        int avaliador_id FK
    }
    rh_avaliacao_competencias {
        int id PK
        int avaliacao_id FK
    }
    rh_avaliacoes ||--o{ rh_avaliacao_competencias : "avaliacao_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `rh_avaliacoes.funcionario_id` → `funcionarios` (RH e folha).

### 20. rh_cursos e as tabelas que dependem dela

![rh_cursos e as tabelas que dependem dela](diagramas/rh-20.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_cursos {
        int id PK
        int coligada_id FK
        int competencia_id FK
    }
    rh_trilha_etapas {
        int id PK
        int trilha_id FK
        int curso_id FK
    }
    rh_cursos ||--o{ rh_trilha_etapas : "curso_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `rh_cursos.competencia_id` → `rh_competencias` (RH e folha); `rh_trilha_etapas.trilha_id` → `rh_trilhas` (RH e folha).

### 21. rh_escalas_proficiencia e as tabelas que dependem dela

![rh_escalas_proficiencia e as tabelas que dependem dela](diagramas/rh-21.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_escalas_proficiencia {
        int id PK
        int coligada_id FK
    }
    rh_escala_niveis {
        int id PK
        int escala_id FK
    }
    rh_escalas_proficiencia ||--o{ rh_escala_niveis : "escala_id"
```

</details>

### 22. holerites e as tabelas que dependem dela

![holerites e as tabelas que dependem dela](diagramas/rh-22.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    holerites {
        int id PK
        int funcionario_id FK
        int folha_id FK
        int ferias_id FK
        int rescisao_id FK
    }
    holerite_itens {
        int id PK
        int holerite_id FK
    }
    holerites ||--o{ holerite_itens : "holerite_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `holerites.ferias_id` → `ferias` (RH e folha); `holerites.folha_id` → `folhas` (RH e folha); `holerites.funcionario_id` → `funcionarios` (RH e folha); `holerites.rescisao_id` → `rescisoes` (RH e folha).

### 23. rh_afastamentos e as tabelas que dependem dela

![rh_afastamentos e as tabelas que dependem dela](diagramas/rh-23.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_afastamentos {
        int id PK
        int filial_id FK
        int funcionario_id FK
    }
    rh_afastamento_prorrogacoes {
        int id PK
        int afastamento_id FK
    }
    rh_afastamentos ||--o{ rh_afastamento_prorrogacoes : "afastamento_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `rh_afastamentos.funcionario_id` → `funcionarios` (RH e folha).

### 24. rh_beneficios e as tabelas que dependem dela

![rh_beneficios e as tabelas que dependem dela](diagramas/rh-24.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_beneficios {
        int id PK
        int filial_id FK
        int funcionario_id FK
    }
    rh_beneficiarios {
        int id PK
        int beneficio_id FK
    }
    rh_beneficios ||--o{ rh_beneficiarios : "beneficio_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `rh_beneficios.funcionario_id` → `funcionarios` (RH e folha).

### 25. rh_comunicados e as tabelas que dependem dela

![rh_comunicados e as tabelas que dependem dela](diagramas/rh-25.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_comunicados {
        int id PK
        int coligada_id FK
        int filial_id FK
        int autor_id FK
    }
    rh_comunicado_ciencias {
        int id PK
        int comunicado_id FK
        int usuario_id FK
    }
    rh_comunicados ||--o{ rh_comunicado_ciencias : "comunicado_id"
```

</details>

### 26. rh_exames e as tabelas que dependem dela

![rh_exames e as tabelas que dependem dela](diagramas/rh-26.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_exames {
        int id PK
        int filial_id FK
        int funcionario_id FK
    }
    rh_exame_riscos {
        int id PK
        int exame_id FK
    }
    rh_exames ||--o{ rh_exame_riscos : "exame_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `rh_exames.funcionario_id` → `funcionarios` (RH e folha).

### 27. rh_justificativas_ponto e as tabelas que dependem dela

![rh_justificativas_ponto e as tabelas que dependem dela](diagramas/rh-27.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_justificativas_ponto {
        int id PK
        int filial_id FK
        int funcionario_id FK
        int solicitante_id FK
        int ocorrencia_id FK
        int marcacao_importada_id FK
        int decisor_id FK
        int ajuste_id FK
        int gestor_id FK
    }
    rh_justificativa_anexos {
        int id PK
        int justificativa_id FK
        int enviado_por_id FK
    }
    rh_justificativas_ponto ||--o{ rh_justificativa_anexos : "justificativa_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `rh_justificativas_ponto.ajuste_id` → `rh_marcacoes` (RH e folha); `rh_justificativas_ponto.funcionario_id` → `funcionarios` (RH e folha); `rh_justificativas_ponto.marcacao_importada_id` → `imp_marcacoes_ponto` (Integrações e importações); `rh_justificativas_ponto.ocorrencia_id` → `rh_ocorrencias_ponto` (RH e folha).

### 28. rh_matriculas e as tabelas que dependem dela

![rh_matriculas e as tabelas que dependem dela](diagramas/rh-28.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_matriculas {
        int id PK
        int trilha_id FK
        int funcionario_id FK
    }
    rh_matricula_etapas {
        int id PK
        int matricula_id FK
        int etapa_id FK
        int registrado_por_id FK
    }
    rh_matriculas ||--o{ rh_matricula_etapas : "matricula_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `rh_matricula_etapas.etapa_id` → `rh_trilha_etapas` (RH e folha); `rh_matriculas.funcionario_id` → `funcionarios` (RH e folha); `rh_matriculas.trilha_id` → `rh_trilhas` (RH e folha).

### 29. rh_onboardings e as tabelas que dependem dela

![rh_onboardings e as tabelas que dependem dela](diagramas/rh-29.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_onboardings {
        int id PK
        int coligada_id FK
        int funcionario_id FK
        int modelo_id FK
        int padrinho_id FK
    }
    rh_onboarding_itens {
        int id PK
        int onboarding_id FK
        int responsavel_id FK
        int concluido_por_id FK
    }
    rh_onboardings ||--o{ rh_onboarding_itens : "onboarding_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `rh_onboardings.funcionario_id` → `funcionarios` (RH e folha); `rh_onboardings.modelo_id` → `rh_onboarding_modelos` (RH e folha).

### 30. Tabelas sem ligação direta entre si: eventos_folha, faixas_inss, faixas_irrf…

![Tabelas sem ligação direta entre si: eventos_folha, faixas_inss, faixas_irrf…](diagramas/rh-30.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    eventos_folha {
        int id PK
        varchar codigo UK
    }
    faixas_inss {
        int id PK
    }
    faixas_irrf {
        int id PK
    }
    feriados {
        int id PK
        date data UK
    }
    parametros_folha {
        int id PK
        date vigencia UK
    }
    rh_ciclos_desempenho {
        int id PK
        int coligada_id FK
    }
    rh_ciclos_desenvolvimento {
        int id PK
        int coligada_id FK
    }
    rh_integracao_folha {
        int id PK
        int coligada_id FK,UK
        int parceiro_salarios_id FK
        int parceiro_inss_id FK
        int parceiro_fgts_id FK
        int parceiro_irrf_id FK
        int natureza_id FK
    }
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `rh_integracao_folha.natureza_id` → `naturezas_financeiras` (Cadastros); `rh_integracao_folha.parceiro_fgts_id` → `parceiros` (Cadastros); `rh_integracao_folha.parceiro_inss_id` → `parceiros` (Cadastros); `rh_integracao_folha.parceiro_irrf_id` → `parceiros` (Cadastros); `rh_integracao_folha.parceiro_salarios_id` → `parceiros` (Cadastros).

### 31. Tabelas sem ligação direta entre si: rh_planos_capacidade, rh_registradores_ponto, rh_requisitos_sst…

![Tabelas sem ligação direta entre si: rh_planos_capacidade, rh_registradores_ponto, rh_requisitos_sst…](diagramas/rh-31.svg)

<details><summary>Código do diagrama (Mermaid)</summary>

```mermaid
erDiagram
    rh_planos_capacidade {
        int id PK
        int coligada_id FK
        int filial_id FK
        int responsavel_id FK
        int substituido_por_id FK
        int validado_por_id FK
    }
    rh_registradores_ponto {
        int id PK
        int filial_id FK
        varchar identificador UK
    }
    rh_requisitos_sst {
        int id PK
        int coligada_id FK
    }
    rh_sindicatos {
        int id PK
        varchar codigo UK
    }
    rh_treinamentos {
        int id PK
        int filial_id FK
        int fornecedor_id FK
    }
    usuario_preferencias {
        int usuario_id PK,FK
    }
    rh_planos_capacidade |o--o{ rh_planos_capacidade : "substituido_por_id"
```

</details>

Ligações deste grupo com tabelas de fora do desenho: `rh_treinamentos.fornecedor_id` → `parceiros` (Cadastros).

## Ligações com outros módulos

| De | Coluna | Para | Módulo |
|---|---|---|---|
| `cargos` | `perfil_padrao_id` | `perfis` | Segurança (perfis e governança de acessos) |
| `departamentos` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `funcionarios` | `parceiro_id` | `parceiros` | Cadastros |
| `rh_admissoes` | `perfil_acesso_id` | `perfis` | Segurança (perfis e governança de acessos) |
| `rh_dossie_documentos` | `documento_id` | `doc_documentos` | Documentos |
| `rh_integracao_folha` | `natureza_id` | `naturezas_financeiras` | Cadastros |
| `rh_integracao_folha` | `parceiro_fgts_id` | `parceiros` | Cadastros |
| `rh_integracao_folha` | `parceiro_inss_id` | `parceiros` | Cadastros |
| `rh_integracao_folha` | `parceiro_irrf_id` | `parceiros` | Cadastros |
| `rh_integracao_folha` | `parceiro_salarios_id` | `parceiros` | Cadastros |
| `rh_justificativas_ponto` | `marcacao_importada_id` | `imp_marcacoes_ponto` | Integrações e importações |
| `rh_marcacoes` | `marcacao_importada_id` | `imp_marcacoes_ponto` | Integrações e importações |
| `rh_requisicoes_vaga` | `centro_custo_id` | `centros_custo` | Contábil e controladoria |
| `rh_requisitos_competencia` | `projeto_id` | `prj_projetos` | Projetos e obras |
| `rh_treinamentos` | `fornecedor_id` | `parceiros` | Cadastros |
| `ban_favorecidos` | `funcionario_id` | `funcionarios` | Financeiro, tesouraria e cobrança (entra) |
| `corp_organograma` | `departamento_id` | `departamentos` | Administração corporativa (entra) |
| `imp_marcacoes_ponto` | `funcionario_id` | `funcionarios` | Integrações e importações (entra) |
| `por_solicitacoes` | `departamento_id` | `departamentos` | Compras e portal do solicitante (entra) |
| `prd_apontamentos` | `funcionario_id` | `funcionarios` | Produção e MRP (entra) |
| `prj_alocacoes` | `funcionario_id` | `funcionarios` | Projetos e obras (entra) |
| `prj_apontamentos` | `funcionario_id` | `funcionarios` | Projetos e obras (entra) |
| `prj_equipe` | `funcionario_id` | `funcionarios` | Projetos e obras (entra) |
| `srv_tecnicos` | `funcionario_id` | `funcionarios` | Comercial, CRM e serviços (entra) |
| `ti_demandas` | `departamento_id` | `departamentos` | Engenharia de Sistemas (TI) (entra) |

## Dicionário das tabelas

### cargos

Cargos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(10) | sim | UK |  | Código |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `cbo` | VARCHAR(6) | sim |  |  | Cbo |
| `piso_salarial` | NUMERIC(15, 2) | sim |  | 0 | Piso salarial |
| `nivel_hierarquico` | VARCHAR(15) | não |  |  | Nivel hierarquico. OPERACIONAL / TECNICO / GERENCIAL... |
| `salario_referencia` | NUMERIC(15, 2) | não |  |  | Salário referência |
| `unidade_negocio` | VARCHAR(80) | não |  |  | Unidade negocio |
| `competencias_exigidas` | TEXT | não |  |  | Competencias exigidas |
| `perfil_padrao_id` | INTEGER | não | FK → `perfis.id` |  | Perfil padrao → perfis.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### departamentos

Departamentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | não | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(10) | sim | UK |  | Código |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `pai_id` | INTEGER | não | FK → `departamentos.id` |  | Pai → departamentos.id |
| `responsavel_id` | INTEGER | não | FK → `funcionarios.id` |  | Responsável → funcionarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### eventos_folha

Verba da folha com incidências (como os eventos do RM Labore).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(4) | sim | UK |  | Código |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `tipo` | VARCHAR(11) | sim |  |  | Tipo. PROVENTO / DESCONTO / INFORMATIVO |
| `forma` | VARCHAR(10) | sim |  | VALOR | Forma. VALOR / HORA / DIA / PERCENTUAL |
| `fator` | NUMERIC(7, 4) | sim |  | 1 | Fator. ex.: 1,5 para HE 50% |
| `incide_inss` | BOOLEAN | sim |  | True | Incide inss |
| `incide_irrf` | BOOLEAN | sim |  | True | Incide irrf |
| `incide_fgts` | BOOLEAN | sim |  | True | Incide fgts |
| `incide_dsr` | BOOLEAN | sim |  | False | Incide dsr |
| `sistema` | BOOLEAN | sim |  | False | Sistema. calculado automaticamente; não aceita lançamento |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### faixas_inss

Faixas inss

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `vigencia` | DATE | sim | · índice |  | Vigência |
| `ate` | NUMERIC(15, 2) | sim |  |  | Ate |
| `aliquota` | NUMERIC(5, 2) | sim |  |  | Alíquota |

### faixas_irrf

Faixas irrf

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `vigencia` | DATE | sim | · índice |  | Vigência |
| `ate` | NUMERIC(15, 2) | não |  |  | Ate |
| `aliquota` | NUMERIC(5, 2) | sim |  |  | Alíquota |
| `deducao` | NUMERIC(15, 2) | sim |  |  | Deducao |

### feriados

Feriados estaduais/municipais (os nacionais são calculados).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `data` | DATE | sim | UK |  | Data |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |

### ferias

Férias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `aquisitivo_inicio` | DATE | sim |  |  | Aquisitivo início |
| `aquisitivo_fim` | DATE | sim |  |  | Aquisitivo fim |
| `inicio_gozo` | DATE | sim |  |  | Início gozo |
| `dias` | INTEGER | sim |  |  | Dias |
| `abono_dias` | INTEGER | sim |  | 0 | Abono dias |
| `faltas_periodo` | INTEGER | sim |  | 0 | Faltas período |
| `data_pagamento` | DATE | sim |  |  | Data pagamento |
| `em_dobro` | BOOLEAN | sim |  | False | Em dobro |
| `status` | VARCHAR(9) | sim |  | CALCULADA | Situação. CALCULADA / CANCELADA |
| `adiantamento_13` | BOOLEAN | sim |  | False | Adiantamento 13. 1ª parcela do 13º paga com as férias |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### folhas

Período de cálculo (MENSAL, ADIANTAMENTO, DECIMO_1, DECIMO_2).

Únicas em conjunto: (filial_id, ano, mes, tipo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `ano` | INTEGER | sim |  |  | Ano |
| `mes` | INTEGER | sim |  |  | Mes |
| `tipo` | VARCHAR(12) | sim |  |  | Tipo |
| `status` | VARCHAR(7) | sim |  | ABERTA | Situação. ABERTA / FECHADA |
| `data_pagamento` | DATE | sim |  |  | Data pagamento |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### funcionarios

Funcionários (cadastro da folha).

Únicas em conjunto: (filial_id, matricula)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial de lotação (filiais.id) |
| `matricula` | VARCHAR(10) | sim |  |  | Matrícula |
| `nome` | VARCHAR(120) | sim |  |  | Nome do funcionário |
| `cpf` | VARCHAR(11) | sim | UK |  | Cpf |
| `pis` | VARCHAR(11) | sim |  |  | Pis |
| `data_nascimento` | DATE | sim |  |  | Data nascimento |
| `sexo` | VARCHAR(1) | sim |  |  | Sexo |
| `data_admissao` | DATE | sim |  |  | Data de admissão |
| `tipo_contrato` | VARCHAR(15) | sim |  | INDETERMINADO | Tipo contrato. INDETERMINADO/EXPERIENCIA/APRENDIZ |
| `data_fim_experiencia` | DATE | não |  |  | Data fim experiencia |
| `cargo_id` | INTEGER | sim | FK → `cargos.id` |  | Cargo (cargos.id) |
| `departamento_id` | INTEGER | sim | FK → `departamentos.id` |  | Departamento (departamentos.id) |
| `tipo_salario` | VARCHAR(10) | sim |  | MENSALISTA | Tipo salário. MENSALISTA / HORISTA |
| `salario` | NUMERIC(15, 2) | sim |  |  | Salário (mensal ou valor-hora) |
| `horas_mensais` | INTEGER | sim |  | 220 | Horas mensais |
| `dependentes_irrf` | INTEGER | sim |  | 0 | Dependentes irrf |
| `vale_transporte` | NUMERIC(15, 2) | sim |  | 0 | Vale transporte. custo mensal do VT |
| `percentual_adiantamento` | NUMERIC(5, 2) | sim |  | 0 | Percentual adiantamento |
| `insalubridade_grau` | INTEGER | sim |  | 0 | Insalubridade grau. 0, 10, 20 ou 40 (% do salário mínimo) |
| `periculosidade` | BOOLEAN | sim |  | False | Periculosidade |
| `banco` | VARCHAR(3) | não |  |  | Banco |
| `agencia` | VARCHAR(10) | não |  |  | Agência |
| `conta` | VARCHAR(20) | não |  |  | Conta |
| `saldo_fgts_anterior` | NUMERIC(15, 2) | sim |  | 0 | Saldo fgts anterior |
| `situacao` | VARCHAR(8) | sim |  | ATIVO | ATIVO ou DEMITIDO |
| `data_demissao` | DATE | não |  |  | Data de demissão |
| `nivel_salarial` | VARCHAR(10) | não |  |  | Nivel salarial |
| `sindicato_id` | INTEGER | não | FK → `rh_sindicatos.id` |  | Sindicato → rh_sindicatos.id |
| `parceiro_id` | INTEGER | não | FK → `parceiros.id` |  | Cliente ou fornecedor (parceiros.id) |
| `email` | VARCHAR(160) | não |  |  | E-mail |
| `telefone` | VARCHAR(30) | não |  |  | Telefone |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### holerite_itens

Holerite itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `holerite_id` | INTEGER | sim | FK → `holerites.id` (ao excluir: CASCADE) · índice |  | Holerite → holerites.id |
| `codigo` | VARCHAR(4) | sim |  |  | Código |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `tipo` | VARCHAR(11) | sim |  |  | Tipo |
| `referencia` | NUMERIC(15, 4) | sim |  | 0 | Referência |
| `valor` | NUMERIC(15, 2) | sim |  |  | Valor |

### holerites

Recibo de pagamento (folha, adiantamento, 13º, férias ou rescisão).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `tipo` | VARCHAR(12) | sim |  |  | Tipo |
| `ano` | INTEGER | sim |  |  | Ano |
| `mes` | INTEGER | sim |  |  | Mes |
| `folha_id` | INTEGER | não | FK → `folhas.id` (ao excluir: CASCADE) · índice |  | Folha → folhas.id |
| `ferias_id` | INTEGER | não | FK → `ferias.id` (ao excluir: CASCADE) |  | Férias → ferias.id |
| `rescisao_id` | INTEGER | não | FK → `rescisoes.id` (ao excluir: CASCADE) |  | Rescisão → rescisoes.id |
| `proventos` | NUMERIC(15, 2) | sim |  | 0 | Proventos |
| `descontos` | NUMERIC(15, 2) | sim |  | 0 | Descontos |
| `liquido` | NUMERIC(15, 2) | sim |  | 0 | Líquido |
| `base_inss` | NUMERIC(15, 2) | sim |  | 0 | Base inss |
| `base_irrf` | NUMERIC(15, 2) | sim |  | 0 | Base irrf |
| `base_fgts` | NUMERIC(15, 2) | sim |  | 0 | Base fgts |
| `inss` | NUMERIC(15, 2) | sim |  | 0 | Inss |
| `irrf` | NUMERIC(15, 2) | sim |  | 0 | Irrf |
| `fgts` | NUMERIC(15, 2) | sim |  | 0 | Fgts |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### lancamentos_folha

Lançamento variável do mês (horas extras, faltas, comissões...).

Únicas em conjunto: (funcionario_id, ano, mes, evento_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `ano` | INTEGER | sim |  |  | Ano |
| `mes` | INTEGER | sim |  |  | Mes |
| `evento_id` | INTEGER | sim | FK → `eventos_folha.id` |  | Evento → eventos_folha.id |
| `referencia` | NUMERIC(15, 4) | sim |  | 0 | Referência |
| `valor` | NUMERIC(15, 2) | sim |  | 0 | Valor |
| `origem` | VARCHAR(8) | sim |  | MANUAL | Origem |
| `apuracao_id` | INTEGER | não | FK → `rh_apuracoes_ponto.id` (ao excluir: SET NULL) |  | Apuração → rh_apuracoes_ponto.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### parametros_folha

Parâmetros folha

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `vigencia` | DATE | sim | UK |  | Vigência |
| `salario_minimo` | NUMERIC(15, 2) | sim |  |  | Salário mínimo |
| `deducao_dependente` | NUMERIC(15, 2) | sim |  |  | Deducao dependente |
| `desconto_simplificado` | NUMERIC(15, 2) | sim |  |  | Desconto simplificado |
| `reducao_limite_isencao` | NUMERIC(15, 2) | sim |  | 0 | Reducao limite isencao |
| `reducao_limite_final` | NUMERIC(15, 2) | sim |  | 0 | Reducao limite final |
| `reducao_maxima` | NUMERIC(15, 2) | sim |  | 0 | Reducao maxima |
| `reducao_a` | NUMERIC(15, 6) | sim |  | 0 | Reducao a |
| `reducao_b` | NUMERIC(15, 6) | sim |  | 0 | Reducao b |
| `irrf_minimo_retencao` | NUMERIC(15, 2) | sim |  | 10 | Irrf mínimo retencao |
| `fgts_aliquota` | NUMERIC(5, 2) | sim |  | 8 | Fgts alíquota |
| `fgts_aprendiz` | NUMERIC(5, 2) | sim |  | 2 | Fgts aprendiz |
| `inss_patronal` | NUMERIC(5, 2) | sim |  | 20 | Inss patronal |
| `rat` | NUMERIC(5, 2) | sim |  | 2 | Rat |
| `terceiros` | NUMERIC(5, 2) | sim |  | 5.8 | Terceiros |

### rescisoes

Rescisoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `funcionario_id` | INTEGER | sim | FK UK → `funcionarios.id` |  | Funcionário → funcionarios.id |
| `data_desligamento` | DATE | sim |  |  | Data desligamento |
| `tipo` | VARCHAR(20) | sim |  |  | Tipo |
| `aviso` | VARCHAR(13) | sim |  |  | Aviso |
| `dias_aviso` | INTEGER | sim |  | 0 | Dias aviso |
| `data_projetada` | DATE | sim |  |  | Data projetada |
| `data_pagamento` | DATE | sim |  |  | Data pagamento |
| `data_limite_pagamento` | DATE | sim |  |  | Data limite pagamento |
| `saldo_fgts` | NUMERIC(15, 2) | sim |  | 0 | Saldo fgts |
| `multa_fgts` | NUMERIC(15, 2) | sim |  | 0 | Multa fgts |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_admissao_documentos

Rh admissao documentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `admissao_id` | INTEGER | sim | FK → `rh_admissoes.id` (ao excluir: CASCADE) · índice |  | Admissao → rh_admissoes.id |
| `tipo` | VARCHAR(25) | sim |  |  | Tipo |
| `arquivo` | VARCHAR(200) | sim |  |  | Arquivo |
| `validade` | DATE | não |  |  | Validade |
| `validado` | BOOLEAN | sim |  | False | Validado |

### rh_admissoes

Rh admissoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `requisicao_id` | INTEGER | não | FK → `rh_requisicoes_vaga.id` |  | Requisição → rh_requisicoes_vaga.id |
| `candidatura_id` | INTEGER | não | FK → `rh_candidaturas.id` |  | Candidatura → rh_candidaturas.id |
| `cpf` | VARCHAR(11) | sim |  |  | Cpf |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `data_nascimento` | DATE | sim |  |  | Data nascimento |
| `sexo` | VARCHAR(1) | sim |  |  | Sexo |
| `pis` | VARCHAR(11) | sim |  |  | Pis |
| `matricula` | VARCHAR(10) | sim |  |  | Matricula |
| `cargo_id` | INTEGER | sim | FK → `cargos.id` |  | Cargo → cargos.id |
| `departamento_id` | INTEGER | sim | FK → `departamentos.id` |  | Departamento → departamentos.id |
| `nivel_salarial` | VARCHAR(10) | não |  |  | Nivel salarial |
| `sindicato_id` | INTEGER | não | FK → `rh_sindicatos.id` |  | Sindicato → rh_sindicatos.id |
| `escala_id` | INTEGER | não | FK → `rh_escalas.id` |  | Escala → rh_escalas.id |
| `tipo_salario` | VARCHAR(10) | sim |  | MENSALISTA | Tipo salário |
| `salario` | NUMERIC(15, 2) | sim |  |  | Salário |
| `horas_mensais` | INTEGER | sim |  | 220 | Horas mensais |
| `regime_contrato` | VARCHAR(15) | sim |  | INDETERMINADO | Regime contrato |
| `data_admissao` | DATE | sim |  |  | Data admissao |
| `data_fim_experiencia` | DATE | não |  |  | Data fim experiencia |
| `dependentes_irrf` | INTEGER | sim |  | 0 | Dependentes irrf |
| `email_acesso` | VARCHAR(160) | não |  |  | Email acesso |
| `perfil_acesso_id` | INTEGER | não | FK → `perfis.id` |  | Perfil acesso → perfis.id |
| `status` | VARCHAR(10) | sim |  | RASCUNHO | Situação. RASCUNHO / CONCLUIDA / CANCELADA |
| `funcionario_id` | INTEGER | não | FK → `funcionarios.id` |  | Funcionário → funcionarios.id |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `responsavel_rh_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável rh → usuarios.id |
| `motivo_cancelamento` | TEXT | não |  |  | Motivo cancelamento |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_afastamento_prorrogacoes

Rh afastamento prorrogacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `afastamento_id` | INTEGER | sim | FK → `rh_afastamentos.id` (ao excluir: CASCADE) · índice |  | Afastamento → rh_afastamentos.id |
| `data` | DATE | sim |  |  | Data |
| `novo_retorno` | DATE | sim |  |  | Novo retorno |
| `justificativa` | TEXT | sim |  |  | Justificativa |

### rh_afastamentos

Rh afastamentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `tipo` | VARCHAR(20) | sim |  |  | Tipo |
| `data_inicio` | DATE | sim |  |  | Data início |
| `previsao_retorno` | DATE | não |  |  | Previsão retorno |
| `data_retorno` | DATE | não |  |  | Data retorno |
| `codigo_esocial` | VARCHAR(2) | não |  |  | Código esocial |
| `numero_beneficio` | VARCHAR(20) | não |  |  | Número beneficio |
| `documento_suporte` | VARCHAR(200) | não |  |  | Documento suporte |
| `cid` | VARCHAR(8) | não |  |  | Cid |
| `motivo` | TEXT | sim |  |  | Motivo |
| `status` | VARCHAR(10) | sim |  | ABERTO | Situação. ABERTO / ENCERRADO / CANCELADO |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_apuracoes_ponto

Rh apuracoes ponto

Únicas em conjunto: (funcionario_id, ano, mes)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `ano` | INTEGER | sim |  |  | Ano |
| `mes` | INTEGER | sim |  |  | Mes |
| `status` | VARCHAR(10) | sim |  | CALCULADA | Situação. CALCULADA / APROVADA / INTEGRADA |
| `escala_id` | INTEGER | não | FK → `rh_escalas.id` |  | Escala → rh_escalas.id |
| `jornada_esperada` | NUMERIC(7, 2) | sim |  | 0 | Jornada esperada |
| `horas_trabalhadas` | NUMERIC(7, 2) | sim |  | 0 | Horas trabalhadas |
| `faltas` | INTEGER | sim |  | 0 | Faltas |
| `atrasos` | NUMERIC(7, 2) | sim |  | 0 | Atrasos |
| `horas_extras_50` | NUMERIC(7, 2) | sim |  | 0 | Horas extras 50 |
| `horas_extras_100` | NUMERIC(7, 2) | sim |  | 0 | Horas extras 100 |
| `adicional_noturno` | NUMERIC(7, 2) | sim |  | 0 | Adicional noturno. horas noturnas reduzidas |
| `intervalo_suprimido` | NUMERIC(7, 2) | sim |  | 0 | Intervalo suprimido |
| `dsr_perdidos` | INTEGER | sim |  | 0 | Dsr perdidos |
| `banco_credito` | NUMERIC(7, 2) | sim |  | 0 | Banco crédito |
| `banco_debito` | NUMERIC(7, 2) | sim |  | 0 | Banco débito |
| `banco_pago` | NUMERIC(7, 2) | sim |  | 0 | Banco pago |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `integrado_em` | DATETIME | não |  |  | Integrado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_avaliacao_competencias

Rh avaliacao competencias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `avaliacao_id` | INTEGER | sim | FK → `rh_avaliacoes.id` (ao excluir: CASCADE) · índice |  | Avaliacao → rh_avaliacoes.id |
| `item` | VARCHAR(120) | sim |  |  | Item |
| `peso` | NUMERIC(5, 2) | sim |  |  | Peso |
| `nota` | NUMERIC(4, 2) | sim |  |  | Nota |
| `evidencia` | VARCHAR(200) | não |  |  | Evidencia |

### rh_avaliacoes

Rh avaliacoes

Únicas em conjunto: (ciclo, funcionario_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `ciclo` | VARCHAR(20) | sim |  |  | Ciclo |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `gestor_avaliador` | VARCHAR(120) | sim |  |  | Gestor avaliador |
| `avaliador_id` | INTEGER | não | FK → `usuarios.id` |  | Avaliador → usuarios.id |
| `metas` | TEXT | sim |  |  | Metas |
| `prazo_metas` | DATE | sim |  |  | Prazo metas |
| `nota_final` | NUMERIC(4, 2) | não |  |  | Nota final |
| `classificacao` | VARCHAR(30) | não |  |  | Classificacao |
| `feedback` | TEXT | sim |  |  | Feedback |
| `plano_desenvolvimento` | TEXT | não |  |  | Plano desenvolvimento |
| `status` | VARCHAR(10) | sim |  | RASCUNHO | Situação. RASCUNHO / CONCLUIDA / CIENTE / CANCELADA |
| `ciencia_em` | DATETIME | não |  |  | Ciencia em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_avisos_ponto

Aviso de divergência já enviado ao colaborador (um por funcionário + dia + tipo:

Únicas em conjunto: (funcionario_id, data, tipo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `apuracao_id` | INTEGER | não | FK → `rh_apuracoes_ponto.id` (ao excluir: SET NULL) |  | Apuração → rh_apuracoes_ponto.id |
| `data` | DATE | sim |  |  | Data |
| `tipo` | VARCHAR(20) | sim |  |  | Tipo |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_banco_horas

Rh banco horas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `data` | DATE | sim |  |  | Data |
| `horas` | NUMERIC(7, 2) | sim |  |  | Horas. positivo = crédito do empregado |
| `origem` | VARCHAR(12) | sim |  |  | Origem. APURACAO / PAGAMENTO / COMPENSACAO |
| `apuracao_id` | INTEGER | não | FK → `rh_apuracoes_ponto.id` (ao excluir: CASCADE) |  | Apuração → rh_apuracoes_ponto.id |
| `validade` | DATE | não |  |  | Validade |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |

### rh_beneficiarios

Rh beneficiarios

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `beneficio_id` | INTEGER | sim | FK → `rh_beneficios.id` (ao excluir: CASCADE) · índice |  | Beneficio → rh_beneficios.id |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `cpf` | VARCHAR(11) | não |  |  | Cpf |
| `parentesco` | VARCHAR(15) | sim |  |  | Parentesco |
| `valor` | NUMERIC(15, 2) | sim |  | 0 | Valor |

### rh_beneficios

Rh beneficios

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `tipo` | VARCHAR(20) | sim |  |  | Tipo |
| `operadora` | VARCHAR(80) | não |  |  | Operadora |
| `plano` | VARCHAR(80) | sim |  |  | Plano |
| `competencia_inicio` | DATE | sim |  |  | Competencia início |
| `fim` | DATE | não |  |  | Fim |
| `valor_empresa` | NUMERIC(15, 2) | sim |  | 0 | Valor empresa |
| `valor_empregado` | NUMERIC(15, 2) | sim |  | 0 | Valor empregado |
| `status` | VARCHAR(10) | sim |  | ATIVO | Situação. ATIVO / ENCERRADO |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_biometrias_faciais

Rosto cadastrado do funcionário (um ativo por funcionário).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Usuário (vw_usuarios.id) |
| `estado` | VARCHAR(10) | sim |  | ATIVA | Situação no fluxo. ATIVA / REVOGADA |
| `modelo` | BLOB | sim |  |  | Modelo. vetores do rosto cifrados (JSON) |
| `amostras` | INTEGER | sim |  | 0 | Amostras |
| `versao_modelo` | VARCHAR(40) | sim |  |  | Versão modelo |
| `termo_versao` | VARCHAR(20) | sim |  |  | Termo versão |
| `consentimento_em` | DATETIME | sim |  |  | Consentimento em |
| `revogada_em` | DATETIME | não |  |  | Revogada em |
| `revogada_por_id` | INTEGER | não | FK → `usuarios.id` |  | Revogada por → usuarios.id |
| `motivo_revogacao` | VARCHAR(300) | não |  |  | Motivo revogacao |
| `recadastro_liberado` | BOOLEAN | sim |  | False | Recadastro liberado |
| `cadastrado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Cadastrado por → usuarios.id. RH, quando cadastrou presencialmente |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_candidato_bases_legais

LGPD: finalidade, base legal e retenção dos dados de cada candidato.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `candidatura_id` | INTEGER | sim | FK UK → `rh_candidaturas.id` |  | Candidatura → rh_candidaturas.id |
| `base_legal` | VARCHAR(30) | sim |  |  | Base legal. CONSENTIMENTO / PROCEDIMENTO_PRECONTRATUAL / LEGITIMO_INTERESSE |
| `finalidade` | TEXT | sim |  |  | Finalidade |
| `banco_talentos` | BOOLEAN | sim |  | False | Banco talentos |
| `registrado_em` | DATETIME | sim |  |  | Registrado em |
| `retencao_ate` | DATE | sim |  |  | Retencao ate |
| `registrado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Registrado por → usuarios.id |

### rh_candidaturas

Rh candidaturas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `requisicao_id` | INTEGER | sim | FK → `rh_requisicoes_vaga.id` · índice |  | Requisição → rh_requisicoes_vaga.id |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `cpf` | VARCHAR(11) | sim |  |  | Cpf |
| `email` | VARCHAR(160) | não |  |  | E-mail |
| `telefone` | VARCHAR(30) | não |  |  | Telefone |
| `fonte` | VARCHAR(12) | sim |  |  | Fonte |
| `curriculo` | TEXT | não |  |  | Curriculo |
| `etapa` | VARCHAR(24) | sim |  | TRIAGEM | Etapa |
| `data_etapa` | DATE | sim |  |  | Data etapa |
| `entrevistador` | VARCHAR(120) | não |  |  | Entrevistador |
| `avaliacao_tecnica` | TEXT | não |  |  | Avaliacao tecnica |
| `pretensao_salarial` | NUMERIC(15, 2) | não |  |  | Pretensao salarial |
| `salario_proposto` | NUMERIC(15, 2) | não |  |  | Salário proposto |
| `resultado` | VARCHAR(12) | sim |  | EM_ANDAMENTO | Resultado |
| `motivo_resultado` | TEXT | não |  |  | Motivo resultado |
| `admissao_id` | INTEGER | não | FK → `rh_admissoes.id` |  | Admissao → rh_admissoes.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_cargo_competencias

Perfil do cargo: competências e nível esperado.

Únicas em conjunto: (cargo_id, competencia_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `cargo_id` | INTEGER | sim | FK → `cargos.id` · índice |  | Cargo → cargos.id |
| `competencia_id` | INTEGER | sim | FK → `rh_competencias.id` · índice |  | Competencia → rh_competencias.id |
| `nivel_esperado` | INTEGER | sim |  |  | Nivel esperado |

### rh_cats

Rh cats

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `numero` | VARCHAR(20) | sim | · índice |  | Número |
| `tipo_cat` | VARCHAR(10) | sim |  |  | Tipo cat. INICIAL / REABERTURA / OBITO |
| `cat_origem_id` | INTEGER | não | FK → `rh_cats.id` |  | Cat origem → rh_cats.id. reabertura/óbito |
| `tipo_acidente` | VARCHAR(8) | sim |  |  | Tipo acidente. TIPICO / DOENCA / TRAJETO |
| `data_acidente` | DATE | sim |  |  | Data acidente |
| `hora_acidente` | TIME | não |  |  | Hora acidente |
| `horas_trabalhadas` | VARCHAR(5) | não |  |  | Horas trabalhadas. HH:MM antes do acidente |
| `houve_afastamento` | BOOLEAN | sim |  | False | Houve afastamento |
| `obito` | BOOLEAN | sim |  | False | Obito |
| `data_obito` | DATE | não |  |  | Data obito |
| `local_tipo` | VARCHAR(16) | sim |  |  | Local tipo. ESTABELECIMENTO / TERCEIRO / VIA_PUBLICA / AREA_RURAL |
| `local_descricao` | VARCHAR(200) | sim |  |  | Local descrição |
| `parte_corpo` | VARCHAR(80) | sim |  |  | Parte corpo |
| `lateralidade` | VARCHAR(10) | sim |  |  | Lateralidade. NAO_APLICA / ESQUERDA / DIREITA / AMBAS |
| `agente_causador` | VARCHAR(120) | sim |  |  | Agente causador |
| `situacao_geradora` | VARCHAR(200) | sim |  |  | Situação geradora |
| `descricao` | TEXT | sim |  |  | Descrição |
| `testemunhas` | JSON | sim |  | list | Testemunhas |
| `atendimento_data` | DATE | não |  |  | Atendimento data. dados médicos (restritos) |
| `atendimento_internacao` | BOOLEAN | sim |  | False | Atendimento internacao |
| `medico_nome` | VARCHAR(120) | não |  |  | Medico nome |
| `medico_crm` | VARCHAR(12) | não |  |  | Medico crm |
| `cid` | VARCHAR(6) | não |  |  | Cid |
| `natureza_lesao` | VARCHAR(120) | não |  |  | Natureza lesao |
| `diagnostico` | TEXT | não |  |  | Diagnostico |
| `dias_afastamento` | INTEGER | não |  |  | Dias afastamento |
| `emitida_em` | DATETIME | não |  |  | Emitida em. controle |
| `prazo_legal` | DATE | não |  |  | Prazo legal |
| `emitida_no_prazo` | BOOLEAN | não |  |  | Emitida no prazo |
| `justificativa_atraso` | TEXT | não |  |  | Justificativa atraso |
| `status` | VARCHAR(10) | sim |  | RASCUNHO | Situação. RASCUNHO / EMITIDA / CANCELADA |
| `motivo_cancelamento` | TEXT | não |  |  | Motivo cancelamento |
| `evento_id` | INTEGER | não | FK → `rh_esocial_eventos.id` |  | Evento → rh_esocial_eventos.id |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_certificados

Rh certificados

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(24) | sim | UK |  | Código. código de verificação |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `curso_id` | INTEGER | sim | FK → `rh_cursos.id` |  | Curso → rh_cursos.id |
| `progresso_id` | INTEGER | sim | FK UK → `rh_matricula_etapas.id` |  | Progresso → rh_matricula_etapas.id |
| `emitido_em` | DATETIME | sim |  |  | Emitido em |
| `validade` | DATE | não |  |  | Validade |
| `carga_horaria` | NUMERIC(7, 2) | sim |  |  | Carga horaria |
| `frequencia` | NUMERIC(5, 2) | sim |  |  | Frequência |
| `nota` | NUMERIC(4, 2) | não |  |  | Nota |
| `sha256` | VARCHAR(64) | sim |  |  | Sha256 |

### rh_ciclos_desempenho

Ciclo com critérios versionados e peso; ao abrir a avaliação os critérios congelam.

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `inicio` | DATE | sim |  |  | Início |
| `fim` | DATE | sim |  |  | Fim |
| `criterios` | JSON | sim |  | list | Criterios. [{codigo, nome, peso, competencia_id}] |
| `versao_criterios` | INTEGER | sim |  | 1 | Versão criterios |
| `calibracao` | BOOLEAN | sim |  | False | Calibracao |
| `status` | VARCHAR(12) | sim |  | PLANEJADO | Situação. PLANEJADO / ABERTO / ENCERRADO |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_ciclos_desenvolvimento

Rh ciclos desenvolvimento

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `inicio` | DATE | sim |  |  | Início |
| `fim` | DATE | sim |  |  | Fim |
| `status` | VARCHAR(9) | sim |  | ABERTO | Situação. ABERTO / ENCERRADO |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_competencia_indicadores

Comportamento observável esperado em cada nível.

Únicas em conjunto: (competencia_id, nivel)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `competencia_id` | INTEGER | sim | FK → `rh_competencias.id` (ao excluir: CASCADE) · índice |  | Competencia → rh_competencias.id |
| `nivel` | INTEGER | sim |  |  | Nivel |
| `comportamento` | TEXT | sim |  |  | Comportamento |

### rh_competencias

Rh competencias

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `categoria` | VARCHAR(14) | sim |  |  | Categoria. TECNICA / COMPORTAMENTAL / GESTAO / NORMATIVA |
| `descricao` | TEXT | sim |  |  | Descrição |
| `escala_codigo` | VARCHAR(20) | sim |  |  | Escala código. usa sempre a versão vigente da escala |
| `publicavel` | BOOLEAN | sim |  | True | Publicavel. elegibilidade pode ir a Projetos |
| `validade_meses` | INTEGER | não |  |  | Validade meses. proficiência expira (ex.: NR-35); None = não expira |
| `status` | VARCHAR(8) | sim |  | ATIVA | Situação. ATIVA / INATIVA |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_comunicado_ciencias

Ciência do colaborador num comunicado do RH (quem leu e quando).

Únicas em conjunto: (comunicado_id, usuario_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `comunicado_id` | INTEGER | sim | FK → `rh_comunicados.id` (ao excluir: CASCADE) · índice |  | Comunicado → rh_comunicados.id |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Usuário (vw_usuarios.id) |
| `em` | DATETIME | sim |  |  | Em |

### rh_comunicados

Rh comunicados

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | não | FK → `filiais.id` |  | Filial (filiais.id) |
| `titulo` | VARCHAR(120) | sim |  |  | Título |
| `texto` | TEXT | sim |  |  | Texto |
| `publicado_em` | DATE | sim |  |  | Publicado em |
| `expira_em` | DATE | não |  |  | Expira em |
| `autor_id` | INTEGER | sim | FK → `usuarios.id` |  | Autor → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_controle_folha

Rh controle folha

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `folha_id` | INTEGER | sim | FK → `folhas.id` · índice |  | Folha → folhas.id |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `acao` | VARCHAR(20) | sim |  |  | Acao |
| `motivo` | TEXT | sim |  |  | Motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_cursos

Rh cursos

Únicas em conjunto: (coligada_id, codigo)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `nome` | VARCHAR(150) | sim |  |  | Nome |
| `descricao` | TEXT | sim |  |  | Descrição |
| `modalidade` | VARCHAR(12) | sim |  |  | Modalidade. PRESENCIAL / EAD / HIBRIDO |
| `carga_horaria` | NUMERIC(7, 2) | sim |  |  | Carga horaria |
| `competencia_id` | INTEGER | não | FK → `rh_competencias.id` |  | Competencia → rh_competencias.id |
| `nota_minima` | NUMERIC(4, 2) | sim |  | 7 | Nota minima |
| `frequencia_minima` | NUMERIC(5, 2) | sim |  | 75 | Frequência minima |
| `validade_meses` | INTEGER | não |  |  | Validade meses |
| `aulas` | JSON | sim |  | list | Aulas. [{ordem, titulo, duracao_min}] |
| `status` | VARCHAR(13) | sim |  | RASCUNHO | Situação. RASCUNHO / PUBLICADO / DESCONTINUADO |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_desempenho_participacoes

Autoavaliação → avaliação do gestor → devolutiva → ciência.

Únicas em conjunto: (ciclo_id, funcionario_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `ciclo_id` | INTEGER | sim | FK → `rh_ciclos_desempenho.id` · índice |  | Ciclo → rh_ciclos_desempenho.id |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `gestor_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Gestor → usuarios.id |
| `status` | VARCHAR(16) | sim |  | AUTOAVALIACAO | Situação |
| `autoavaliacao` | JSON | sim |  | list | Autoavaliacao. [{codigo, nota, comentario}] |
| `autoavaliacao_em` | DATETIME | não |  |  | Autoavaliacao em |
| `avaliacao_gestor` | JSON | sim |  | list | Avaliacao gestor |
| `avaliacao_em` | DATETIME | não |  |  | Avaliacao em |
| `nota_final` | NUMERIC(5, 2) | não |  |  | Nota final |
| `nota_original` | NUMERIC(5, 2) | não |  |  | Nota original |
| `calibracoes` | JSON | sim |  | list | Calibracoes |
| `potencial` | INTEGER | não |  |  | Potencial. V10 D2: 1 baixo, 2 médio, 3 alto; informado pelo comitê |
| `impedimentos` | JSON | sim |  | list | Impedimentos. declarações de conflito por avaliador |
| `devolutiva` | TEXT | não |  |  | Devolutiva |
| `devolutiva_em` | DATETIME | não |  |  | Devolutiva em |
| `ciencia_em` | DATETIME | não |  |  | Ciencia em |
| `comentario_colaborador` | TEXT | não |  |  | Comentario colaborador |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_dossie_documentos

Rh dossie documentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `documento_id` | INTEGER | sim | FK UK → `doc_documentos.id` |  | Documento → doc_documentos.id |
| `categoria` | VARCHAR(20) | sim |  |  | Categoria |
| `enviado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Enviado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_entrevistas

Rh entrevistas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `candidatura_id` | INTEGER | sim | FK → `rh_candidaturas.id` (ao excluir: CASCADE) · índice |  | Candidatura → rh_candidaturas.id |
| `data` | DATE | sim |  |  | Data |
| `entrevistador` | VARCHAR(120) | sim |  |  | Entrevistador |
| `nota` | NUMERIC(4, 2) | sim |  |  | Nota |
| `parecer` | TEXT | sim |  |  | Parecer |

### rh_escala_dias

Rh escala dias

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `escala_id` | INTEGER | sim | FK → `rh_escalas.id` (ao excluir: CASCADE) · índice |  | Escala → rh_escalas.id |
| `dia_semana` | INTEGER | sim |  |  | Dia semana. 0 = segunda ... 6 = domingo |
| `entrada` | TIME | sim |  |  | Entrada |
| `saida` | TIME | sim |  |  | Saída |
| `intervalo_minutos` | INTEGER | sim |  | 0 | Intervalo minutos |

### rh_escala_funcionarios

Rh escala funcionários

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `escala_id` | INTEGER | sim | FK → `rh_escalas.id` |  | Escala → rh_escalas.id |
| `inicio` | DATE | sim |  |  | Início |
| `fim` | DATE | não |  |  | Fim |

### rh_escala_niveis

Rh escala niveis

Únicas em conjunto: (escala_id, nivel)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `escala_id` | INTEGER | sim | FK → `rh_escalas_proficiencia.id` (ao excluir: CASCADE) · índice |  | Escala → rh_escalas_proficiencia.id |
| `nivel` | INTEGER | sim |  |  | Nivel |
| `nome` | VARCHAR(60) | sim |  |  | Nome |
| `descricao` | TEXT | sim |  |  | Descrição |

### rh_escalas

Rh escalas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(10) | sim | UK |  | Código |
| `descricao` | VARCHAR(80) | sim |  |  | Descrição |
| `tipo_jornada` | VARCHAR(12) | sim |  |  | Tipo jornada. SEMANAL / 12X36 / PARCIAL |
| `carga_semanal` | NUMERIC(5, 2) | sim |  |  | Carga semanal |
| `turno_inicio` | TIME | sim |  |  | Turno início |
| `turno_fim` | TIME | sim |  |  | Turno fim |
| `intervalo_minutos` | INTEGER | sim |  | 60 | Intervalo minutos |
| `trabalha_feriados` | BOOLEAN | sim |  | False | Trabalha feriados |
| `tolerancia_minutos` | INTEGER | sim |  | 5 | Tolerancia minutos. por marcação (CLT art. 58 §1º) |
| `tolerancia_diaria` | INTEGER | sim |  | 10 | Tolerancia diaria. teto diário |
| `banco_horas` | BOOLEAN | sim |  | False | Banco horas |
| `banco_validade_meses` | INTEGER | sim |  | 6 | Banco validade meses |
| `data_base_ciclo` | DATE | não |  |  | Data base ciclo. 12x36: primeiro dia trabalhado do ciclo |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_escalas_proficiencia

Escala de níveis. Publicar nova versão substitui a vigente, mas as avaliações antigas guardam a versão usada.

Únicas em conjunto: (coligada_id, codigo, versao)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `vigencia_inicio` | DATE | não |  |  | Vigência início |
| `status` | VARCHAR(12) | sim |  | RASCUNHO | Situação. RASCUNHO / VIGENTE / SUBSTITUIDA |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_esocial_eventos

Rh esocial eventos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `tipo` | VARCHAR(6) | sim |  |  | Tipo. S-2200, S-2206, ... |
| `descricao` | VARCHAR(120) | sim |  |  | Descrição |
| `empregador` | VARCHAR(14) | sim |  |  | Empregador |
| `trabalhador_cpf` | VARCHAR(11) | não |  |  | Trabalhador cpf |
| `funcionario_id` | INTEGER | não | FK → `funcionarios.id` |  | Funcionário → funcionarios.id |
| `versao_leiaute` | VARCHAR(10) | sim |  | S-1.3 | Versão leiaute |
| `identificador` | VARCHAR(36) | sim | UK |  | Identificador |
| `competencia` | DATE | não |  |  | Competencia |
| `origem` | VARCHAR(20) | sim |  |  | Origem |
| `origem_id` | INTEGER | não |  |  | Origem |
| `xml` | TEXT | sim |  |  | Xml |
| `status` | VARCHAR(10) | sim |  | PENDENTE | Situação |
| `recibo` | VARCHAR(40) | não |  |  | Recibo |
| `retificado_id` | INTEGER | não | FK → `rh_esocial_eventos.id` |  | Retificado → rh_esocial_eventos.id |
| `lote` | VARCHAR(30) | não |  |  | Lote |
| `certificado` | VARCHAR(80) | não |  |  | Certificado |
| `enviado_em` | DATETIME | não |  |  | Enviado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_esocial_retornos

Rh esocial retornos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `evento_id` | INTEGER | sim | FK → `rh_esocial_eventos.id` (ao excluir: CASCADE) · índice |  | Evento → rh_esocial_eventos.id |
| `codigo` | VARCHAR(6) | sim |  |  | Código |
| `mensagem` | TEXT | sim |  |  | Mensagem |
| `recibo` | VARCHAR(40) | não |  |  | Recibo |
| `data` | DATETIME | sim |  |  | Data |

### rh_exame_riscos

Rh exame riscos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `exame_id` | INTEGER | sim | FK → `rh_exames.id` (ao excluir: CASCADE) · índice |  | Exame → rh_exames.id |
| `agente` | VARCHAR(80) | sim |  |  | Agente |
| `exposicao` | VARCHAR(80) | sim |  |  | Exposicao |
| `epi` | VARCHAR(80) | não |  |  | Epi |
| `medida_controle` | VARCHAR(200) | sim |  |  | Medida controle |

### rh_exames

Rh exames

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `tipo_exame` | VARCHAR(18) | sim |  |  | Tipo exame |
| `numero_aso` | VARCHAR(20) | sim |  |  | Número aso |
| `data_exame` | DATE | sim |  |  | Data exame |
| `medico_nome` | VARCHAR(120) | sim |  |  | Medico nome |
| `medico_crm` | VARCHAR(15) | sim |  |  | Medico crm |
| `resultado` | VARCHAR(14) | sim |  |  | Resultado. APTO / APTO_RESTRICAO / INAPTO |
| `riscos_ocupacionais` | TEXT | não |  |  | Riscos ocupacionais |
| `epi_entregue` | TEXT | não |  |  | Epi entregue |
| `evento_sst` | VARCHAR(80) | não |  |  | Evento sst |
| `validade` | DATE | não |  |  | Validade |
| `status` | VARCHAR(10) | sim |  | VALIDO | Situação. VALIDO / CANCELADO |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_exposicoes

Condição ambiental do trabalho por trabalhador (S-2240), com início, fim e retificação.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `inicio` | DATE | sim |  |  | Início |
| `fim` | DATE | não |  |  | Fim |
| `setor` | VARCHAR(120) | sim |  |  | Setor |
| `atividade` | TEXT | sim |  |  | Atividade |
| `agentes` | JSON | sim |  | list | Agentes |
| `responsavel_nome` | VARCHAR(120) | sim |  |  | Responsável nome. [{codigo, descricao, avaliacao: QUALITATIVA/QUANTITATIVA, intensidade, limite, unidade, epc, epi, ca_epi, eficaz}] |
| `responsavel_conselho` | VARCHAR(10) | sim |  |  | Responsável conselho. CREA / CRM / OUTRO |
| `responsavel_registro` | VARCHAR(20) | sim |  |  | Responsável registro |
| `status` | VARCHAR(10) | sim |  | RASCUNHO | Situação. RASCUNHO / VIGENTE / ENCERRADA / RETIFICADA |
| `substituida_por_id` | INTEGER | não | FK → `rh_exposicoes.id` |  | Substituida por → rh_exposicoes.id |
| `evento_id` | INTEGER | não | FK → `rh_esocial_eventos.id` |  | Evento → rh_esocial_eventos.id |
| `evento_fim_id` | INTEGER | não | FK → `rh_esocial_eventos.id` |  | Evento fim → rh_esocial_eventos.id |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_faixas_salariais

Rh faixas salariais

Únicas em conjunto: (cargo_id, nivel, vigencia)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `cargo_id` | INTEGER | sim | FK → `cargos.id` (ao excluir: CASCADE) · índice |  | Cargo → cargos.id |
| `nivel` | VARCHAR(10) | sim |  |  | Nivel |
| `salario_minimo` | NUMERIC(15, 2) | sim |  |  | Salário mínimo |
| `salario_maximo` | NUMERIC(15, 2) | sim |  |  | Salário máximo |
| `vigencia` | DATE | sim |  |  | Vigência |

### rh_gestores_imediatos

Um período de gestão:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `gestor_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Gestor → funcionarios.id |
| `inicio` | DATE | sim |  |  | Início |
| `fim` | DATE | não |  |  | Fim |
| `motivo` | VARCHAR(300) | sim |  |  | Motivo |
| `definido_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Definido por → usuarios.id |
| `encerrado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Encerrado por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_identidades

Rh identidades

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `funcionario_id` | INTEGER | sim | FK UK → `funcionarios.id` |  | Funcionário → funcionarios.id |
| `usuario_id` | INTEGER | sim | FK UK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `vinculado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Vinculado por → usuarios.id |
| `motivo` | TEXT | sim |  |  | Motivo |
| `status` | VARCHAR(12) | sim |  | VINCULADA | Situação |
| `revogado_em` | DATETIME | não |  |  | Revogado em |
| `revogado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Revogado por → usuarios.id |
| `motivo_revogacao` | TEXT | não |  |  | Motivo revogacao |
| `acessos_revogados` | JSON | sim |  | list | Acessos revogados |
| `sessoes_revogadas` | INTEGER | sim |  | 0 | Sessoes revogadas |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_integracao_folha

Favorecidos e natureza dos títulos que a folha fechada gera no contas a pagar.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK UK → `coligadas.id` |  | Empresa (coligadas.id) |
| `parceiro_salarios_id` | INTEGER | sim | FK → `parceiros.id` |  | Parceiro salarios → parceiros.id |
| `parceiro_inss_id` | INTEGER | sim | FK → `parceiros.id` |  | Parceiro inss → parceiros.id |
| `parceiro_fgts_id` | INTEGER | sim | FK → `parceiros.id` |  | Parceiro fgts → parceiros.id |
| `parceiro_irrf_id` | INTEGER | sim | FK → `parceiros.id` |  | Parceiro irrf → parceiros.id |
| `natureza_id` | INTEGER | não | FK → `naturezas_financeiras.id` |  | Natureza financeira (naturezas_financeiras.id) |
| `dia_vencimento_guias` | INTEGER | sim |  | 20 | Dia vencimento guias |
| `titulo_por_funcionario` | BOOLEAN | sim |  | True | Título por funcionário |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_interesses_carreira

Interesse e prontidão nunca promovem:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `trilha_id` | INTEGER | sim | FK → `rh_trilhas_carreira.id` · índice |  | Trilha → rh_trilhas_carreira.id |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `registrado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Registrado por → usuarios.id |
| `motivacao` | TEXT | sim |  |  | Motivacao |
| `prontidao` | NUMERIC(5, 2) | não |  |  | Prontidao. % dos requisitos comprovados |
| `status` | VARCHAR(12) | sim |  | REGISTRADO | Situação. REGISTRADO / EM_AVALIACAO / APTO / NAO_APTO / ENCERRADO |
| `parecer` | TEXT | não |  |  | Parecer |
| `avaliado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Avaliado por → usuarios.id |
| `avaliado_em` | DATETIME | não |  |  | Avaliado em |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_justificativa_anexos

Rh justificativa anexos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `justificativa_id` | INTEGER | sim | FK → `rh_justificativas_ponto.id` (ao excluir: CASCADE) · índice |  | Justificativa → rh_justificativas_ponto.id |
| `nome` | VARCHAR(200) | sim |  |  | Nome |
| `tipo_mime` | VARCHAR(100) | sim |  |  | Tipo mime |
| `tamanho` | INTEGER | sim |  |  | Tamanho |
| `sha256` | VARCHAR(64) | sim |  |  | Sha256 |
| `conteudo` | BLOB | sim |  |  | Conteudo |
| `enviado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Enviado por → usuarios.id |
| `enviado_em` | DATETIME | sim |  |  | Enviado em |

### rh_justificativas_ponto

Rh justificativas ponto

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `tipo` | VARCHAR(14) | sim |  |  | Tipo |
| `data` | DATE | sim |  |  | Data |
| `hora_marcacao` | DATETIME | não |  |  | Hora marcacao. esquecimento: horário que faltou (vira ajuste PENDENTE se deferida) |
| `ocorrencia_id` | INTEGER | não | FK → `rh_ocorrencias_ponto.id` · índice |  | Ocorrencia → rh_ocorrencias_ponto.id |
| `marcacao_importada_id` | INTEGER | não | FK → `imp_marcacoes_ponto.id` |  | Marcacao importada → imp_marcacoes_ponto.id |
| `motivo` | TEXT | sim |  |  | Motivo |
| `estado` | VARCHAR(14) | sim | · índice | RASCUNHO | Situação no fluxo |
| `resposta` | TEXT | não |  |  | Resposta |
| `decisor_id` | INTEGER | não | FK → `usuarios.id` |  | Decisor → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `ajuste_id` | INTEGER | não | FK → `rh_marcacoes.id` |  | Ajuste → rh_marcacoes.id |
| `tipo_batida` | VARCHAR(14) | não |  |  | Tipo batida. ENTRADA / SAIDA_ALMOCO / VOLTA_ALMOCO / SAIDA |
| `gestor_id` | INTEGER | não | FK → `usuarios.id` |  | Gestor → usuarios.id |
| `gestor_parecer` | TEXT | não |  |  | Gestor parecer |
| `gestor_decidido_em` | DATETIME | não |  |  | Gestor decidido em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_liberacoes_sst

Exceção concedida pelo SST para um funcionário em um tipo de atividade, com prazo e motivo.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `escopo` | VARCHAR(10) | sim |  |  | Escopo |
| `chave` | VARCHAR(40) | sim |  |  | Chave |
| `motivo` | VARCHAR(300) | sim |  |  | Motivo |
| `valido_ate` | DATE | sim |  |  | Valido ate |
| `concedida_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Concedida por → usuarios.id |
| `revogada` | BOOLEAN | sim |  | False | Revogada |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_marcacoes

Marcação manual ou desconsideração de uma marcação importada (a original do REP nunca é alterada).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `data_hora` | DATETIME | sim | · índice |  | Data hora |
| `operacao` | VARCHAR(14) | sim |  |  | Operação. INCLUSAO / DESCONSIDERACAO |
| `tipo` | VARCHAR(8) | sim |  | ENTRADA | Tipo. ENTRADA / SAIDA |
| `origem` | VARCHAR(8) | sim |  | MANUAL | Origem |
| `coletor` | VARCHAR(30) | não |  |  | Coletor |
| `marcacao_importada_id` | INTEGER | não | FK → `imp_marcacoes_ponto.id` |  | Marcacao importada → imp_marcacoes_ponto.id |
| `justificativa` | TEXT | sim |  |  | Justificativa |
| `status` | VARCHAR(9) | sim |  | PENDENTE | Situação. PENDENTE / APROVADA / REJEITADA |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_matricula_etapas

Rh matricula etapas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `matricula_id` | INTEGER | sim | FK → `rh_matriculas.id` (ao excluir: CASCADE) · índice |  | Matricula → rh_matriculas.id |
| `etapa_id` | INTEGER | sim | FK → `rh_trilha_etapas.id` |  | Etapa → rh_trilha_etapas.id |
| `ordem` | INTEGER | sim |  |  | Ordem |
| `prazo` | DATE | sim |  |  | Prazo |
| `frequencia` | NUMERIC(5, 2) | não |  |  | Frequência |
| `nota` | NUMERIC(4, 2) | não |  |  | Nota |
| `status` | VARCHAR(10) | sim |  | PENDENTE | Situação. PENDENTE / APROVADO / REPROVADO / DISPENSADO |
| `registrado_em` | DATETIME | não |  |  | Registrado em |
| `registrado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Registrado por → usuarios.id |
| `evidencia` | TEXT | não |  |  | Evidencia |

### rh_matriculas

Rh matriculas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `trilha_id` | INTEGER | sim | FK → `rh_trilhas.id` · índice |  | Trilha → rh_trilhas.id. versão em que entrou |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `data` | DATE | sim |  |  | Data |
| `estado` | VARCHAR(12) | sim |  | MATRICULADO | Situação no fluxo. MATRICULADO / EM_ANDAMENTO / CONCLUIDA / CANCELADA |
| `conclusao` | DATE | não |  |  | Conclusão |
| `motivo` | TEXT | não |  |  | Motivo |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_movimentacoes

Rh movimentacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `filial_origem_id` | INTEGER | sim | FK → `filiais.id` |  | Filial origem → filiais.id |
| `tipo` | VARCHAR(20) | sim |  |  | Tipo |
| `vigencia` | DATE | sim |  |  | Vigência |
| `motivo` | TEXT | sim |  |  | Motivo |
| `anterior` | JSON | sim |  |  | Anterior |
| `novo` | JSON | sim |  |  | Novo |
| `status` | VARCHAR(12) | sim |  | RASCUNHO | Situação |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `aprovador_id` | INTEGER | não | FK → `usuarios.id` |  | Aprovador → usuarios.id |
| `aprovado_em` | DATETIME | não |  |  | Aprovado em |
| `aplicado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Aplicado por → usuarios.id |
| `aplicado_em` | DATETIME | não |  |  | Aplicado em |
| `cancelado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Cancelado por → usuarios.id |
| `cancelamento_motivo` | TEXT | não |  |  | Cancelamento motivo |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_ocorrencias_ponto

Rh ocorrencias ponto

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `apuracao_id` | INTEGER | sim | FK → `rh_apuracoes_ponto.id` (ao excluir: CASCADE) · índice |  | Apuração → rh_apuracoes_ponto.id |
| `data` | DATE | sim |  |  | Data |
| `tipo` | VARCHAR(20) | sim |  |  | Tipo |
| `horas` | NUMERIC(7, 2) | sim |  | 0 | Horas |
| `justificativa` | TEXT | não |  |  | Justificativa |
| `abonada` | BOOLEAN | sim |  | False | Abonada |

### rh_onboarding_itens

Rh onboarding itens

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `onboarding_id` | INTEGER | sim | FK → `rh_onboardings.id` (ao excluir: CASCADE) · índice |  | Onboarding → rh_onboardings.id |
| `descricao` | VARCHAR(200) | sim |  |  | Descrição |
| `area` | VARCHAR(20) | sim |  |  | Area. RH / TI / GESTOR / SST / FACILITIES |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `prazo` | DATE | sim |  |  | Prazo |
| `critico` | BOOLEAN | sim |  | False | Critico |
| `exige_evidencia` | BOOLEAN | sim |  | False | Exige evidencia |
| `status` | VARCHAR(10) | sim |  | PENDENTE | Situação. PENDENTE / CONCLUIDO / DISPENSADO |
| `evidencia` | TEXT | não |  |  | Evidencia |
| `concluido_em` | DATETIME | não |  |  | Concluido em |
| `concluido_por_id` | INTEGER | não | FK → `usuarios.id` |  | Concluido por → usuarios.id |

### rh_onboarding_modelos

Rh onboarding modelos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `cargo_id` | INTEGER | não | FK → `cargos.id` |  | Cargo → cargos.id |
| `itens` | JSON | sim |  | list | Itens. [{descricao, area, prazo_dias, critico, exige_evidencia}] |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_onboardings

Rh onboardings

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `modelo_id` | INTEGER | sim | FK → `rh_onboarding_modelos.id` |  | Modelo → rh_onboarding_modelos.id |
| `padrinho_id` | INTEGER | não | FK → `usuarios.id` |  | Padrinho → usuarios.id |
| `inicio` | DATE | sim |  |  | Início |
| `status` | VARCHAR(12) | sim |  | EM_ANDAMENTO | Situação. EM_ANDAMENTO / CONCLUIDO / CANCELADO |
| `avaliacao_nota` | INTEGER | não |  |  | Avaliacao nota. 1 a 5, do colaborador |
| `avaliacao_comentario` | TEXT | não |  |  | Avaliacao comentario |
| `concluido_em` | DATETIME | não |  |  | Concluido em |
| `motivo` | TEXT | não |  |  | Motivo |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_papeis

Rh papeis

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `papel` | VARCHAR(60) | sim |  |  | Papel. ex.: brigadista, membro da CIPA, instrutor interno |
| `inicio` | DATE | sim |  |  | Início |
| `fim` | DATE | não |  |  | Fim |
| `publicavel` | BOOLEAN | sim |  | True | Publicavel |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_pdi_acoes

Rh pdi acoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `pdi_id` | INTEGER | sim | FK → `rh_pdis.id` (ao excluir: CASCADE) · índice |  | Pdi → rh_pdis.id |
| `tipo` | VARCHAR(12) | sim |  |  | Tipo. CURSO / MENTORIA / PROJETO / ON_THE_JOB / LEITURA / OUTRO |
| `descricao` | TEXT | sim |  |  | Descrição |
| `responsavel_id` | INTEGER | sim | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `prazo` | DATE | sim |  |  | Prazo |
| `treinamento_id` | INTEGER | não | FK → `rh_treinamentos.id` |  | Treinamento → rh_treinamentos.id |
| `obrigatoria` | BOOLEAN | sim |  | True | Obrigatoria |
| `status` | VARCHAR(10) | sim |  | PENDENTE | Situação. PENDENTE / CONCLUIDA / CANCELADA |
| `conclusao` | DATE | não |  |  | Conclusão |
| `evidencia` | TEXT | não |  |  | Evidencia |
| `historico` | JSON | sim |  | list | Histórico. correções de evidência com trilha |

### rh_pdi_avaliacoes

Avaliação independente do PDI:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `pdi_id` | INTEGER | sim | FK → `rh_pdis.id` (ao excluir: CASCADE) · índice |  | Pdi → rh_pdis.id |
| `metodo` | VARCHAR(22) | sim |  |  | Metodo |
| `avaliador_id` | INTEGER | sim | FK → `usuarios.id` |  | Avaliador → usuarios.id |
| `nivel_observado` | INTEGER | sim |  |  | Nivel observado |
| `resultado` | VARCHAR(12) | sim |  |  | Resultado. ATINGIU / NAO_ATINGIU |
| `evidencias` | TEXT | sim |  |  | Evidencias |
| `data` | DATE | sim |  |  | Data |
| `registrada_em` | DATETIME | sim |  |  | Registrada em |

### rh_pdi_checkins

Rh pdi checkins

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `pdi_id` | INTEGER | sim | FK → `rh_pdis.id` (ao excluir: CASCADE) · índice |  | Pdi → rh_pdis.id |
| `data` | DATE | sim |  |  | Data |
| `participantes` | VARCHAR(300) | sim |  |  | Participantes |
| `feedback` | TEXT | sim |  |  | Feedback |
| `proximos_passos` | TEXT | sim |  |  | Proximos passos |
| `autor_id` | INTEGER | sim | FK → `usuarios.id` |  | Autor → usuarios.id |
| `registrado_em` | DATETIME | sim |  |  | Registrado em |

### rh_pdi_documentos

Rh pdi documentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `pdi_id` | INTEGER | sim | FK → `rh_pdis.id` (ao excluir: CASCADE) · índice |  | Pdi → rh_pdis.id |
| `acao_id` | INTEGER | não | FK → `rh_pdi_acoes.id` |  | Acao → rh_pdi_acoes.id |
| `nome` | VARCHAR(200) | sim |  |  | Nome |
| `tipo_mime` | VARCHAR(100) | sim |  |  | Tipo mime |
| `tamanho` | INTEGER | sim |  |  | Tamanho |
| `sha256` | VARCHAR(64) | sim |  |  | Sha256 |
| `conteudo` | BLOB | sim |  |  | Conteudo |
| `enviado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Enviado por → usuarios.id |
| `enviado_em` | DATETIME | sim |  |  | Enviado em |

### rh_pdi_eventos

Rh pdi eventos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `pdi_id` | INTEGER | sim | FK → `rh_pdis.id` (ao excluir: CASCADE) · índice |  | Pdi → rh_pdis.id |
| `data` | DATETIME | sim |  |  | Data |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `acao` | VARCHAR(30) | sim |  |  | Acao |
| `de_status` | VARCHAR(12) | não |  |  | De status |
| `para_status` | VARCHAR(12) | não |  |  | Para status |
| `detalhe` | TEXT | não |  |  | Detalhe |

### rh_pdis

PDI (hr_development_plans):

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | VARCHAR(20) | sim | · índice |  | Número |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `gestor_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Gestor → usuarios.id |
| `ciclo_id` | INTEGER | sim | FK → `rh_ciclos_desenvolvimento.id` · índice |  | Ciclo → rh_ciclos_desenvolvimento.id |
| `competencia_id` | INTEGER | sim | FK → `rh_competencias.id` · índice |  | Competencia → rh_competencias.id |
| `avaliacao_origem_id` | INTEGER | não | FK → `rh_avaliacoes.id` |  | Avaliacao origem → rh_avaliacoes.id |
| `requisito_id` | INTEGER | não | FK → `rh_requisitos_competencia.id` |  | Requisito → rh_requisitos_competencia.id |
| `nivel_atual` | INTEGER | não |  |  | Nivel atual. fotografia do nível comprovado quando o PDI foi criado |
| `nivel_alvo` | INTEGER | sim |  |  | Nivel alvo |
| `objetivo` | TEXT | sim |  |  | Objetivo |
| `indicador` | TEXT | sim |  |  | Indicador |
| `inicio` | DATE | sim |  |  | Início |
| `fim` | DATE | sim |  |  | Fim |
| `status` | VARCHAR(12) | sim |  | RASCUNHO | Situação |
| `revisao` | INTEGER | sim |  | 0 | Revisao. sobe a cada reabertura do pacto |
| `pactuado_em` | DATETIME | não |  |  | Pactuado em |
| `pacto_gestor_id` | INTEGER | não | FK → `usuarios.id` |  | Pacto gestor → usuarios.id |
| `pacto_colaborador_em` | DATETIME | não |  |  | Pacto colaborador em |
| `suspenso_status` | VARCHAR(12) | não |  |  | Suspenso status. estado de retorno da suspensão |
| `motivo` | TEXT | não |  |  | Motivo. último motivo (suspensão, cancelamento, devolução) |
| `replanejado_de_id` | INTEGER | não | FK → `rh_pdis.id` |  | Replanejado de → rh_pdis.id |
| `proficiencia_id` | INTEGER | não | FK → `rh_proficiencias.id` |  | Proficiencia → rh_proficiencias.id |
| `concluido_em` | DATETIME | não |  |  | Concluido em |
| `origem` | VARCHAR(12) | sim |  | RH | Origem. quem iniciou: RH, GESTOR, COLABORADOR (proposta do próprio colaborador) ou LOTE (gerado pelo RH para várias pessoas) |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_plano_demandas

Rh plano demandas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `plano_id` | INTEGER | sim | FK → `rh_planos_capacidade.id` (ao excluir: CASCADE) · índice |  | Plano → rh_planos_capacidade.id |
| `cargo_id` | INTEGER | não | FK → `cargos.id` |  | Cargo → cargos.id |
| `competencia_id` | INTEGER | sim | FK → `rh_competencias.id` |  | Competencia → rh_competencias.id |
| `nivel_minimo` | INTEGER | sim |  |  | Nivel mínimo |
| `quantidade` | INTEGER | sim |  |  | Quantidade |
| `acao` | VARCHAR(12) | não |  |  | Acao. DESENVOLVER / CONTRATAR / REALOCAR / TERCEIRIZAR |

### rh_planos_capacidade

hr_workforce_plans: simular → validar → publicar → replanejar. Oferta só em contagem (sem avaliações).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id). unidade |
| `periodo` | VARCHAR(7) | sim |  |  | Período. AAAA-MM ou AAAA-Tn |
| `responsavel_id` | INTEGER | sim | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `cenario` | VARCHAR(10) | sim |  |  | Cenario. BASE / OTIMISTA / PESSIMISTA |
| `status` | VARCHAR(11) | sim |  | SIMULADO | Situação. SIMULADO / VALIDADO / PUBLICADO / REPLANEJADO |
| `observacao` | TEXT | não |  |  | Observação |
| `substituido_por_id` | INTEGER | não | FK → `rh_planos_capacidade.id` |  | Substituido por → rh_planos_capacidade.id |
| `validado_por_id` | INTEGER | não | FK → `usuarios.id` |  | Validado por → usuarios.id |
| `publicado_em` | DATETIME | não |  |  | Publicado em |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_ponto_facial_desafios

Desafio de prova de vida emitido pelo servidor:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` · índice |  | Usuário (vw_usuarios.id). perfil do colaborador |
| `totem_id` | INTEGER | não | FK → `rh_ponto_totens.id` · índice |  | Totem → rh_ponto_totens.id. ou o tablet da empresa |
| `nonce` | VARCHAR(64) | sim | UK |  | Nonce |
| `finalidade` | VARCHAR(10) | sim |  |  | Finalidade. CADASTRO / MARCACAO |
| `acoes` | VARCHAR(60) | sim |  |  | Acoes. ex.: ESQUERDA,DIREITA |
| `expira_em` | DATETIME | sim |  |  | Expira em |
| `usado_em` | DATETIME | não |  |  | Usado em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_ponto_facial_tentativas

Cada tentativa de cadastro ou de marcação, aprovada ou não (trilha para o RH conferir quem tentou).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `usuario_id` | INTEGER | não | FK → `usuarios.id` · índice |  | Usuário (vw_usuarios.id). vazio: rosto não reconhecido |
| `totem_id` | INTEGER | não | FK → `rh_ponto_totens.id` · índice |  | Totem → rh_ponto_totens.id |
| `funcionario_id` | INTEGER | não | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `desafio_id` | INTEGER | não | FK → `rh_ponto_facial_desafios.id` |  | Desafio → rh_ponto_facial_desafios.id |
| `finalidade` | VARCHAR(10) | sim |  |  | Finalidade |
| `resultado` | VARCHAR(30) | sim |  |  | Resultado |
| `distancia` | FLOAT | não |  |  | Distancia. / CADASTRADA / CAPTURA_INCONSISTENTE |
| `limiar` | FLOAT | não |  |  | Limiar |
| `assinatura` | VARCHAR(64) | não | · índice |  | Assinatura. hash do vetor enviado (contra reenvio) |
| `tentativa_ponto_id` | INTEGER | não | FK → `rh_ponto_tentativas.id` |  | Tentativa ponto → rh_ponto_tentativas.id |
| `foto` | BLOB | não |  |  | Foto. JPEG pequeno, cifrado |
| `mensagem` | TEXT | não |  |  | Mensagem |
| `ip` | VARCHAR(64) | não |  |  | Ip |
| `aparelho` | VARCHAR(200) | não |  |  | Aparelho |
| `tipo_batida` | VARCHAR(14) | não |  |  | Tipo batida. ENTRADA / SAIDA_ALMOCO / VOLTA_ALMOCO / SAIDA / EXTRA |
| `vivacidade` | FLOAT | não |  |  | Vivacidade. prova de vida passiva (MiniFASNet): 0 = foto/tela, 1 = real |
| `intervalo_real` | INTEGER | não |  |  | Intervalo real. minutos de almoço de fato (na volta do almoço) |
| `intervalo_previsto` | INTEGER | não |  |  | Intervalo previsto. minutos da regra vigente |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_ponto_pedidos_tablet

claude-2 — Pedido de autorização feito pelo próprio tablet:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `numero` | VARCHAR(6) | sim | · índice |  | Número |
| `token_hash` | VARCHAR(64) | sim | UK |  | Token hash |
| `status` | VARCHAR(10) | sim |  | PENDENTE | Situação. PENDENTE APROVADO RECUSADO |
| `ip` | VARCHAR(64) | não |  |  | Ip |
| `aparelho` | VARCHAR(200) | não |  |  | Aparelho |
| `expira_em` | DATETIME | sim |  |  | Expira em |
| `totem_id` | INTEGER | não | FK → `rh_ponto_totens.id` |  | Totem → rh_ponto_totens.id |
| `decidido_por_id` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_ponto_pendencias

Marcação recebida que não entrou na base do ponto:

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `rep` | VARCHAR(17) | sim | · índice |  | Rep |
| `nsr` | VARCHAR(9) | não |  |  | Nsr |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `data_hora` | DATETIME | sim |  |  | Data hora |
| `motivo` | VARCHAR(25) | sim |  |  | Motivo. ESTABELECIMENTO_DIFERENTE / HORA_DIVERGENTE |
| `comprovante_ref` | VARCHAR(120) | não |  |  | Comprovante ref |
| `estado` | VARCHAR(10) | sim |  | ABERTA | Situação no fluxo. ABERTA / DESCARTADA / ACEITA |
| `decidido_por_id` | INTEGER | não | FK → `usuarios.id` |  | Decidido por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_ponto_regras_intervalo

Tempo de almoço por área (departamento) e/ou cargo.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `departamento_id` | INTEGER | não | FK → `departamentos.id` · índice |  | Departamento → departamentos.id |
| `cargo_id` | INTEGER | não | FK → `cargos.id` · índice |  | Cargo → cargos.id |
| `minutos` | INTEGER | sim |  |  | Minutos |
| `estado` | VARCHAR(12) | sim |  | PENDENTE | Situação no fluxo. PENDENTE / APROVADA / REPROVADA / SUBSTITUIDA |
| `motivo` | VARCHAR(500) | sim |  |  | Motivo |
| `proponente_id` | INTEGER | sim | FK → `usuarios.id` |  | Proponente → usuarios.id |
| `decisor_id` | INTEGER | não | FK → `usuarios.id` |  | Decisor → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `parecer` | VARCHAR(500) | não |  |  | Parecer |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_ponto_tentativas

Tentativa de marcação pelo canal online:

Únicas em conjunto: (usuario_id, chave)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `usuario_id` | INTEGER | sim | FK → `usuarios.id` · índice |  | Usuário (vw_usuarios.id) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `registrador_id` | INTEGER | sim | FK → `rh_registradores_ponto.id` |  | Registrador → rh_registradores_ponto.id |
| `chave` | VARCHAR(64) | sim |  |  | Chave |
| `estado` | VARCHAR(15) | sim |  | PENDENTE | Situação no fluxo |
| `nsr` | VARCHAR(9) | não |  |  | Nsr. PENDENTE / CONFIRMADA / INDETERMINADA (sem ACK) / RECUSADA / NAO_EFETIVADA |
| `hora_rep` | DATETIME | não |  |  | Hora rep |
| `comprovante_ref` | VARCHAR(120) | não |  |  | Comprovante ref |
| `mensagem` | TEXT | não |  |  | Mensagem |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_ponto_totens

Tablet da empresa autorizado pelo RH a registrar ponto pelo rosto (sem login de pessoa).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `nome` | VARCHAR(60) | sim |  |  | Nome |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `token_hash` | VARCHAR(64) | sim | UK |  | Token hash |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Criado por → usuarios.id |
| `ultimo_uso_em` | DATETIME | não |  |  | Último uso em |
| `excluido_em` | DATETIME | não |  |  | Excluido em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_proficiencias

Nível comprovado. Nunca é editado: nova validação substitui a anterior, que fica no histórico.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `competencia_id` | INTEGER | sim | FK → `rh_competencias.id` · índice |  | Competencia → rh_competencias.id |
| `escala_id` | INTEGER | sim | FK → `rh_escalas_proficiencia.id` |  | Escala → rh_escalas_proficiencia.id. versão usada na avaliação |
| `nivel` | INTEGER | sim |  |  | Nivel |
| `origem` | VARCHAR(14) | sim |  |  | Origem. PDI / DESEMPENHO / CERTIFICACAO / INICIAL |
| `origem_id` | INTEGER | não |  |  | Origem |
| `metodo` | VARCHAR(22) | sim |  |  | Metodo |
| `avaliador_id` | INTEGER | sim | FK → `usuarios.id` |  | Avaliador → usuarios.id |
| `evidencias` | TEXT | sim |  |  | Evidencias |
| `validada_em` | DATETIME | sim |  |  | Validada em |
| `validade` | DATE | não |  |  | Validade |
| `status` | VARCHAR(11) | sim |  | VALIDA | Situação. VALIDA / SUBSTITUIDA / REVOGADA |
| `motivo_revogacao` | TEXT | não |  |  | Motivo revogacao |

### rh_propostas_escala

Rascunho de escala sugerido pelo sistema; só vira atribuição quando o gestor aprova.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `escala_id` | INTEGER | sim | FK → `rh_escalas.id` |  | Escala → rh_escalas.id |
| `departamento_id` | INTEGER | sim | FK → `departamentos.id` |  | Departamento → departamentos.id |
| `competencia_id` | INTEGER | não | FK → `rh_competencias.id` |  | Competencia → rh_competencias.id |
| `nivel_minimo` | INTEGER | sim |  | 1 | Nivel mínimo |
| `inicio` | DATE | sim |  |  | Início |
| `fim` | DATE | sim |  |  | Fim |
| `quantidade` | INTEGER | não |  |  | Quantidade |
| `status` | VARCHAR(10) | sim |  | RASCUNHO | Situação. RASCUNHO / APROVADA / REPROVADA |
| `itens` | JSON | sim |  | list | Itens. [{funcionario_id, nome, escalar, motivo}] |
| `proponente_id` | INTEGER | sim | FK → `usuarios.id` |  | Proponente → usuarios.id |
| `decisor_id` | INTEGER | não | FK → `usuarios.id` |  | Decisor → usuarios.id |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `observacao` | TEXT | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_quadro_lotacao

Posições previstas por filial, departamento e cargo (gestão de posições e planejamento de pessoal).

Únicas em conjunto: (filial_id, departamento_id, cargo_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `departamento_id` | INTEGER | sim | FK → `departamentos.id` |  | Departamento → departamentos.id |
| `cargo_id` | INTEGER | sim | FK → `cargos.id` |  | Cargo → cargos.id |
| `quantidade_prevista` | INTEGER | sim |  |  | Quantidade prevista |
| `observacao` | VARCHAR(200) | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_registradores_ponto

REP autorizado a enviar marcações de uma filial (cadastro de registradores).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `modalidade` | VARCHAR(10) | sim |  |  | Modalidade |
| `identificador` | VARCHAR(17) | sim | UK |  | Identificador. nº de fabricação / registro no INPI |
| `endpoint` | VARCHAR(200) | não |  |  | Endpoint |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_requisicoes_vaga

Rh requisições vaga

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `numero` | INTEGER | sim |  |  | Número |
| `departamento_id` | INTEGER | sim | FK → `departamentos.id` |  | Departamento → departamentos.id |
| `centro_custo_id` | INTEGER | não | FK → `centros_custo.id` |  | Centro de custo (centros_custo.id) |
| `cargo_id` | INTEGER | sim | FK → `cargos.id` |  | Cargo → cargos.id |
| `gestor_solicitante` | VARCHAR(120) | sim |  |  | Gestor solicitante |
| `responsavel_rh_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável rh → usuarios.id |
| `motivo` | VARCHAR(20) | sim |  |  | Motivo. SUBSTITUICAO / AUMENTO_QUADRO / NOVA_POSICAO |
| `justificativa` | TEXT | sim |  |  | Justificativa |
| `quantidade_vagas` | INTEGER | sim |  |  | Quantidade vagas |
| `salario_minimo` | NUMERIC(15, 2) | sim |  |  | Salário mínimo |
| `salario_maximo` | NUMERIC(15, 2) | sim |  |  | Salário máximo |
| `tipo_contratacao` | VARCHAR(15) | sim |  |  | Tipo contratacao. INDETERMINADO / EXPERIENCIA / APRENDIZ |
| `aprovacao_orcamento` | VARCHAR(120) | sim |  |  | Aprovação orçamento |
| `status` | VARCHAR(12) | sim |  | RASCUNHO | Situação |
| `preenchidas` | INTEGER | sim |  | 0 | Preenchidas |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `motivo_cancelamento` | TEXT | não |  |  | Motivo cancelamento |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_requisitos_competencia

Projeto pede competência mínima; recebe só elegibilidade (sim/não), nunca notas ou avaliações.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `projeto_id` | INTEGER | sim | FK → `prj_projetos.id` · índice |  | Projeto → prj_projetos.id |
| `competencia_id` | INTEGER | sim | FK → `rh_competencias.id` · índice |  | Competencia → rh_competencias.id |
| `nivel_minimo` | INTEGER | sim |  |  | Nivel mínimo |
| `quantidade` | INTEGER | sim |  | 1 | Quantidade |
| `periodo_inicio` | DATE | sim |  |  | Período início |
| `periodo_fim` | DATE | sim |  |  | Período fim |
| `solicitante_id` | INTEGER | sim | FK → `usuarios.id` |  | Solicitante → usuarios.id |
| `justificativa` | TEXT | sim |  |  | Justificativa |
| `status` | VARCHAR(10) | sim |  | ABERTO | Situação. ABERTO / ATENDIDO / CANCELADO |
| `correlation_id` | VARCHAR(36) | sim | · índice |  | Correlation |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_requisitos_sst

O que a atividade exige de quem vai executá-la.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `escopo` | VARCHAR(10) | sim |  |  | Escopo. SERVICO / CATEGORIA / PROJETO / PAPEL |
| `chave` | VARCHAR(40) | sim | · índice |  | Chave. id do serviço/projeto, categoria ou papel (maiúsculo) |
| `norma` | VARCHAR(20) | não |  |  | Norma. treinamento da norma, ex.: NR-35 |
| `exige_aso` | BOOLEAN | sim |  | True | Exige aso |
| `exige_epi` | BOOLEAN | sim |  | False | Exige epi |
| `descricao` | VARCHAR(150) | não |  |  | Descrição |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_sindicatos

Rh sindicatos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `codigo` | VARCHAR(10) | sim | UK |  | Código |
| `nome` | VARCHAR(120) | sim |  |  | Nome |
| `cnpj` | VARCHAR(14) | sim |  |  | CNPJ (só números) |
| `data_base_mes` | INTEGER | sim |  | 1 | Data base mes. mês da data-base da categoria |
| `piso_salarial` | NUMERIC(15, 2) | sim |  | 0 | Piso salarial |
| `ativo` | BOOLEAN | sim |  | True | Ativo (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_solicitacoes

Rh solicitacoes

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `tipo` | VARCHAR(20) | sim |  |  | Tipo |
| `data` | DATE | sim |  |  | Data |
| `descricao` | TEXT | sim |  |  | Descrição |
| `dados` | JSON | não |  |  | Dados |
| `estado` | VARCHAR(10) | sim |  | ABERTA | Situação no fluxo. ABERTA / ATENDIDA / RECUSADA / CANCELADA |
| `resposta` | TEXT | não |  |  | Resposta |
| `atendente_id` | INTEGER | não | FK → `usuarios.id` |  | Atendente → usuarios.id |
| `atendido_em` | DATETIME | não |  |  | Atendido em |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_sucessoes

Sucessor indicado para um cargo crítico, com a prontidão simulada pela trilha de carreira.

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `cargo_id` | INTEGER | sim | FK → `cargos.id` · índice |  | Cargo → cargos.id. a posição crítica |
| `sucessor_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Sucessor → funcionarios.id |
| `trilha_id` | INTEGER | sim | FK → `rh_trilhas_carreira.id` |  | Trilha → rh_trilhas_carreira.id |
| `prontidao` | NUMERIC(5, 2) | sim |  |  | Prontidao. % simulado no momento do registro |
| `horizonte` | VARCHAR(12) | sim |  |  | Horizonte. IMEDIATO / ATE_1_ANO / ATE_2_ANOS |
| `status` | VARCHAR(10) | sim |  | ATIVA | Situação. ATIVA / ENCERRADA |
| `observacao` | TEXT | não |  |  | Observação |
| `registrada_por_id` | INTEGER | sim | FK → `usuarios.id` |  | Registrada por → usuarios.id |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_treinamento_presencas

Rh treinamento presencas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `treinamento_id` | INTEGER | sim | FK → `rh_treinamentos.id` (ao excluir: CASCADE) · índice |  | Treinamento → rh_treinamentos.id |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` |  | Funcionário → funcionarios.id |
| `data` | DATE | sim |  |  | Data |
| `status` | VARCHAR(11) | sim |  |  | Situação. PRESENTE / AUSENTE / JUSTIFICADO |
| `nota` | NUMERIC(4, 2) | não |  |  | Nota |

### rh_treinamento_resultados

Rh treinamento resultados

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `treinamento_id` | INTEGER | sim | FK → `rh_treinamentos.id` (ao excluir: CASCADE) · índice |  | Treinamento → rh_treinamentos.id |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` |  | Funcionário → funcionarios.id |
| `frequencia` | NUMERIC(5, 2) | sim |  |  | Frequência |
| `nota` | NUMERIC(4, 2) | não |  |  | Nota |
| `resultado` | VARCHAR(10) | sim |  |  | Resultado. APROVADO / REPROVADO |
| `certificado_validade` | DATE | não |  |  | Certificado validade |

### rh_treinamentos

Rh treinamentos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `filial_id` | INTEGER | sim | FK → `filiais.id` · índice |  | Filial (filiais.id) |
| `curso` | VARCHAR(120) | sim |  |  | Curso |
| `norma` | VARCHAR(20) | não |  |  | Norma. ex.: NR-35 |
| `fornecedor_id` | INTEGER | não | FK → `parceiros.id` |  | Fornecedor (parceiros.id) |
| `instrutor` | VARCHAR(120) | não |  |  | Instrutor |
| `data_inicio` | DATE | sim |  |  | Data início |
| `data_fim` | DATE | sim |  |  | Data fim |
| `carga_horaria` | NUMERIC(7, 2) | sim |  |  | Carga horaria |
| `validade_meses` | INTEGER | não |  |  | Validade meses |
| `nota_minima` | NUMERIC(4, 2) | sim |  | 7 | Nota minima |
| `frequencia_minima` | NUMERIC(5, 2) | sim |  | 75 | Frequência minima |
| `custo` | NUMERIC(15, 2) | sim |  | 0 | Custo |
| `status` | VARCHAR(12) | sim |  | PLANEJADO | Situação |
| `resultado_avaliacao` | TEXT | não |  |  | Resultado avaliacao |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_trilha_etapas

Rh trilha etapas

Únicas em conjunto: (trilha_id, ordem)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `trilha_id` | INTEGER | sim | FK → `rh_trilhas.id` (ao excluir: CASCADE) · índice |  | Trilha → rh_trilhas.id |
| `ordem` | INTEGER | sim |  |  | Ordem |
| `curso_id` | INTEGER | sim | FK → `rh_cursos.id` |  | Curso → rh_cursos.id |
| `dependencia_ordem` | INTEGER | não |  |  | Dependencia ordem. só libera depois da etapa com esta ordem |
| `obrigatoria` | BOOLEAN | sim |  | True | Obrigatoria |
| `prazo_dias` | INTEGER | sim |  | 30 | Prazo dias |

### rh_trilhas

Trilha de aprendizagem (hr_learning_paths).

Únicas em conjunto: (coligada_id, codigo, versao_trilha)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `codigo` | VARCHAR(20) | sim |  |  | Código |
| `nome` | VARCHAR(150) | sim |  |  | Nome |
| `publico_cargo_id` | INTEGER | não | FK → `cargos.id` |  | Publico cargo → cargos.id |
| `competencia_id` | INTEGER | sim | FK → `rh_competencias.id` |  | Competencia → rh_competencias.id |
| `versao_trilha` | INTEGER | sim |  | 1 | Versão trilha |
| `vigencia_inicio` | DATE | sim |  |  | Vigência início |
| `status` | VARCHAR(12) | sim |  | RASCUNHO | Situação. RASCUNHO / PUBLICADA / ENCERRADA |
| `versao` | INTEGER | sim |  | 1 | Versão |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_trilhas_carreira

Rh trilhas carreira

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `coligada_id` | INTEGER | sim | FK → `coligadas.id` · índice |  | Empresa (coligadas.id) |
| `nome` | VARCHAR(150) | sim |  |  | Nome |
| `cargo_origem_id` | INTEGER | sim | FK → `cargos.id` |  | Cargo origem → cargos.id |
| `cargo_destino_id` | INTEGER | sim | FK → `cargos.id` |  | Cargo destino → cargos.id |
| `tempo_minimo_meses` | INTEGER | sim |  | 12 | Tempo mínimo meses |
| `requisitos` | JSON | sim |  | list | Requisitos. [{competencia_id, nivel}] |
| `ativa` | BOOLEAN | sim |  | True | Ativa (sim/não) |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### rh_vaga_competencias

Rh vaga competencias

Únicas em conjunto: (requisicao_id, competencia_id)

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `requisicao_id` | INTEGER | sim | FK → `rh_requisicoes_vaga.id` · índice |  | Requisição → rh_requisicoes_vaga.id |
| `competencia_id` | INTEGER | sim | FK → `rh_competencias.id` |  | Competencia → rh_competencias.id |
| `nivel_minimo` | INTEGER | sim |  |  | Nivel mínimo |
| `eliminatoria` | BOOLEAN | sim |  | False | Eliminatoria |

### rh_vaga_etapas

Rh vaga etapas

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `requisicao_id` | INTEGER | sim | FK → `rh_requisicoes_vaga.id` (ao excluir: CASCADE) · índice |  | Requisição → rh_requisicoes_vaga.id |
| `nivel` | INTEGER | sim |  |  | Nivel |
| `descricao` | VARCHAR(60) | sim |  |  | Descrição |
| `responsavel_id` | INTEGER | não | FK → `usuarios.id` |  | Responsável → usuarios.id |
| `status` | VARCHAR(10) | sim |  | PENDENTE | Situação. PENDENTE / APROVADA / REPROVADA |
| `decidido_em` | DATETIME | não |  |  | Decidido em |
| `parecer` | VARCHAR(500) | não |  |  | Parecer |

### rh_vinculos

Rh vinculos

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `id` | INTEGER | sim | PK |  | Identificador (chave primária) |
| `funcionario_id` | INTEGER | sim | FK → `funcionarios.id` · índice |  | Funcionário → funcionarios.id |
| `filial_id` | INTEGER | sim | FK → `filiais.id` |  | Filial (filiais.id) |
| `tipo` | VARCHAR(12) | sim |  |  | Tipo. PRINCIPAL / SECUNDARIO / CESSAO / EXPATRIACAO |
| `inicio` | DATE | sim |  |  | Início |
| `fim` | DATE | não |  |  | Fim |
| `observacao` | TEXT | não |  |  | Observação |
| `criado_em` | DATETIME | sim |  | _agora_local | Data e hora da inclusão |
| `atualizado_em` | DATETIME | sim |  | _agora_local | Data e hora da última alteração |

### usuario_preferencias

Preferências do próprio usuário (idioma).

| Coluna | Tipo | Obrigatória | Chave | Padrão | Descrição |
|---|---|---|---|---|---|
| `usuario_id` | INTEGER | sim | PK FK → `usuarios.id` |  | Usuário (vw_usuarios.id) |
| `idioma` | VARCHAR(5) | sim |  | pt-BR | Idioma |
