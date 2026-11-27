# RH, DP e folha — ciclo de pessoas

Arquivos em `backend/app/modules/folha`:

| Arquivo | Conteúdo |
|---|---|
| `models.py`, `service.py`, `calculo.py`, `router.py` | Funcionários, eventos, lançamentos, cálculo da folha (mensal, adiantamento, 13º e complemento), férias e rescisão |
| `governanca.py` | Movimentações com vigência e aprovação, identidade do colaborador e revogação de acesso no desligamento |
| `rh_models.py` | Tabelas do ciclo de pessoas (quadro, vagas, seleção, admissão, faixas, sindicatos, escalas, ponto, afastamentos, benefícios, eSocial, SST, treinamentos, desempenho, portal, integração) |
| `pessoas.py` + `rh_router.py` | Quadro de lotação, vagas, recrutamento, admissão, faixas salariais, sindicatos, organograma, histórico funcional, painel, auditoria e integração com o contas a pagar |
| `ponto.py` + `ponto_router.py` | Escalas, marcações e ajustes, apuração, banco de horas e integração com os lançamentos da folha |
| `dp.py`, `desenvolvimento.py`, `portal.py`, `esocial.py` + `dp_router.py` | Afastamentos, benefícios, 13º por funcionário, SST, treinamentos, desempenho, portal do colaborador e eSocial |

As tabelas novas começam com `rh_`. As marcações de relógio são lidas (somente leitura) de `imp_marcacoes_ponto`,
alimentada pela central de importações (AFD da Portaria 671 ou CSV).

## Telas

| Atlas | Tela | Menu (RH / Folha) | API (`/api/folha/...`) | Permissão |
|---|---|---|---|---|
| ERP-0197 | Painel RH | Painel de RH | `GET painel?ano&mes` | `RH_PAINEL` |
| ERP-0198 | Requisição de vaga | Vagas e quadro | `quadro`, `vagas` (`enviar`, `decidir`, `cancelar`) | `RH_VAGAS` |
| ERP-0199 | Recrutamento e seleção | Recrutamento | `candidaturas` (`entrevistas`, `avancar`, `encerrar`, `contratar`) | `RH_RECRUTAMENTO` |
| ERP-0200 | Admissão | Admissões | `admissoes` (`efetivar`, `cancelar`) | `RH_ADMISSOES` |
| ERP-0202 | Contratos e movimentações | Movimentações e histórico | `movimentacoes` (`aprovar`, `executar`, `cancelar`), `funcionarios/{id}/historico-funcional` | `RH_MOVIMENTACOES` |
| ERP-0203 | Cargos e remuneração | Cargos e remuneração | `remuneracao/cargos`, `remuneracao/enquadramento`, `sindicatos`, `organograma` | `RH_REMUNERACAO` |
| ERP-0204 | Escalas e jornadas | Escalas e jornadas | `escalas`, `escalas/{id}/atribuir` | `RH_ESCALAS` |
| ERP-0205 | Ponto eletrônico | Ponto eletrônico | `ponto/marcacoes`, `ponto/espelho`, `ponto/ajustes` (`decidir`) | `RH_PONTO` |
| ERP-0206 | Tratamento de ponto | Tratamento de ponto | `ponto/apuracoes` (`justificar`, `aprovar`, `integrar`, `reabrir`), `ponto/banco-horas` | `RH_APURACAO` |
| ERP-0208 | Afastamentos e licenças | Afastamentos | `afastamentos` (`prorrogar`, `encerrar`, `cancelar`) | `RH_AFASTAMENTOS` |
| ERP-0209 | Benefícios | Benefícios | `beneficios` (`encerrar`) | `RH_BENEFICIOS` |
| ERP-0213 | 13º salário | 13º salário | `GET decimo-terceiro?ano`, `POST folhas` com `DECIMO_COMPL`, `ferias` com `adiantar_13` | `RH_FOLHA` |
| ERP-0215 | Eventos eSocial | eSocial | `esocial/eventos` (`retorno`, `retificar`, `excluir`), `esocial/transmitir` | `RH_ESOCIAL` |
| ERP-0216 | SST e medicina | SST e medicina | `sst/exames` (`cancelar`) | `RH_SST` |
| ERP-0217 | Treinamentos | Treinamentos | `treinamentos` (`presencas`, `concluir`, `cancelar`) | `RH_TREINAMENTOS` |
| ERP-0218 | Avaliação desempenho | Avaliação de desempenho | `avaliacoes` (`concluir`, `cancelar`) | `RH_DESEMPENHO` |
| ERP-0219 | Portal do colaborador | Portal do colaborador | `portal/me`, `portal/holerites/{id}`, `portal/solicitacoes`, `portal/avaliacoes/{id}/ciencia` | `RH_PORTAL` |
| — | Atendimento do RH | Atendimento e comunicados | `solicitacoes` (`atender`), `comunicados`, `integracao` | `RH_ATENDIMENTO`, `RH_INTEGRACAO` |
| — | Auditoria trabalhista | Auditoria trabalhista | `GET auditoria-trabalhista` | `RH_AUDITORIA` |

Telas que já existiam e continuam: funcionários (ERP-0201), férias (ERP-0207), eventos (ERP-0210), lançamentos
(ERP-0211), cálculo (ERP-0212), rescisões (ERP-0214), tabelas INSS/IRRF e identidades.

## Regras

### Posições, vaga e seleção
- **Quadro de lotação** por filial × departamento × cargo. O previsto não fica abaixo dos ocupantes.
- **Vaga** de aumento de quadro ou posição nova não passa das posições livres (previsto − ocupados − vagas em
  aberto). Substituição não consome quadro. A faixa da vaga respeita o piso e a tabela salarial do cargo.
- **Aprovação**: gestor da área, RH e, se não for substituição, diretoria. Quem pediu não aprova, e a mesma pessoa
  não aprova dois níveis. Se o processo de workflow `RH_VAGA` estiver ativo, as alçadas dele mandam.
- **Seleção**: currículo obrigatório para candidato externo, CPF único por vaga e etapas só para frente. A
  proposta exige entrevista com média ≥ 6 e salário dentro da faixa da vaga. Contratar abre a admissão.

### Admissão
- Exige documentos validados: identidade, CTPS, ASO e comprovante de residência. Homem de 18 a 45 anos também
  apresenta reservista (Lei 4.375/64). Documento vencido na data da admissão bloqueia.
- O CPF não pode ser de funcionário ativo. A readmissão em menos de 90 dias da rescisão é recusada
  (Portaria MTb 384/92). Experiência tem no máximo 90 dias.
- Ao efetivar, o sistema:
  - cria o funcionário com as validações de salário mínimo, piso do cargo, faixa e piso sindical;
  - atribui a escala;
  - preenche a vaga;
  - gera o S-2200.
- Com e-mail e perfil informados, cria o acesso do colaborador:
  - o usuário é restrito à filial, troca a senha no primeiro acesso e só entra a partir da data de admissão;
  - a identidade usuário ↔ funcionário fica registrada;
  - a senha provisória aparece uma única vez.
- A rescisão revoga acessos, filiais e sessões. O estorno da rescisão não reativa a conta.

### Remuneração e movimentações
- **Faixas salariais** por cargo, nível e vigência:
  - mínimo ≤ máximo, sem nível repetido na vigência e mínimo ≥ piso do cargo;
  - ao salvar, nenhum ocupante pode ficar fora da tabela.
- **Sindicato**: piso proporcional à jornada (horas/220). Subir o piso acima do salário de quem já está no
  sindicato é recusado.
- **Movimentação** (salário, promoção, transferência): vigência no dia 1, aprovação por outra pessoa e aplicação
  a partir da vigência.
  - Respeita a faixa e o piso sindical.
  - Recalcula as folhas abertas afetadas e gera o S-2206.
  - É recusada se houver folha fechada afetada.
- A folha usa a lotação e o salário da competência, o que preserva o histórico.

### Escalas, ponto e apuração
- **Escala semanal**: jornada diária de até 10h, intervalo de 1h acima de 6h e de 15min entre 4h e 6h, ao menos
  um descanso semanal e no máximo 44h por semana (30h em tempo parcial). A carga semanal precisa bater com a
  soma dos dias.
- **Escala 12x36**: turno de até 12h com data-base do ciclo.
- **Banco de horas**: validade de 1 a 12 meses.
- **Marcações**: as do REP nunca são alteradas. A inclusão manual e a desconsideração exigem justificativa e
  aprovação por outro usuário. Não há marcação futura, duplicada ou em competência aprovada ou com folha fechada.
- **Apuração** por dia:
  - tolerância de 5min por marcação e 10min por dia (art. 58 §1º);
  - extra de 50% em dia útil e de 100% em domingo ou feriado; mais de 2h gera ocorrência;
  - adicional noturno das 22h às 5h com hora reduzida de 52'30";
  - intervalo suprimido pago com 50% (art. 71 §4º), em evento sem INSS e FGTS;
  - interjornada abaixo de 11h paga como extra;
  - falta, atraso, perda do DSR da semana com falta e marcação ímpar;
  - férias e afastamentos não geram falta.
- **Banco de horas**: troca extra e atraso por crédito e débito. O saldo vencido é pago como extra 50%.
- **Fluxo**: justificar ou abonar → aprovar → integrar. Não se aprova com marcação ímpar pendente, e o
  colaborador não aprova o próprio ponto.
  - A integração grava os lançamentos 002, 003, 004, 013, 050, 051 e 052 com origem `PONTO`.
  - Ela recusa se já houver lançamento manual do mesmo evento.
  - Reabrir remove esses lançamentos.

### Afastamentos e licenças
- **Limites**: casamento 3 dias, óbito 2, doação de sangue 1 a cada 12 meses, paternidade até 20,
  maternidade até 180 e suspensão até 30 (arts. 473 e 474).
- **Documento obrigatório** para doença, acidente e licenças legais. Não pode haver sobreposição com outro
  afastamento nem com férias.
- **Na folha**:
  - doença e acidente: a empresa paga os 15 primeiros dias;
  - maternidade: salário-maternidade (evento 015);
  - licença não remunerada, suspensão e serviço militar: dias sem salário;
  - acidente e serviço militar: mantêm a base do FGTS (evento informativo 016).
- **Encerramento**: acima de 15 dias exige o número do benefício do INSS. Doença ou acidente de 30 dias ou mais
  exige ASO de retorno apto (NR-7). Gera o S-2230 de início e de término.
- **Estabilidade**: a dispensa sem justa causa é vedada com afastamento em aberto, por 12 meses após acidente
  com benefício (Lei 8.213 art. 118) e no período da gestante (ADCT art. 10).

### Benefícios
- **Vale-transporte**: o desconto é calculado (6% do salário, limitado ao custo). Ele substitui o campo antigo
  do cadastro.
- **PAT** (VR/VA): a participação do trabalhador vai até 20% do custo.
- **Planos de saúde e odontológico**: dependentes com CPF e parentesco. O desconto é o titular mais os
  dependentes.
- Não pode haver dois benefícios do mesmo tipo no período.
- **Na folha**: descontos 065 a 068; o reembolso-creche (071) entra sem incidências.

### 13º salário
- **Adiantamento nas férias**: a 1ª parcela pode ser paga com as férias (Lei 4.749 art. 2º §2º). A folha
  `DECIMO_1` ignora quem já recebeu, e a 2ª parcela e a rescisão descontam o valor pago.
- **Complemento** (`DECIMO_COMPL`), na competência janeiro do ano seguinte:
  - exige a 2ª parcela e a folha de dezembro fechadas;
  - recalcula a média de 12 meses e paga a diferença até 10/01;
  - INSS e IRRF incidem sobre o total, abatido o já retido.

### Fechamento da folha
- Contabiliza (já existia). Com a integração configurada, também gera títulos a pagar:
  - o líquido, por funcionário quando há favorecido com o CPF dele, ou agrupado;
  - INSS (segurados + patronal), IRRF e FGTS com vencimento no dia 20 do mês seguinte, antecipado para dia útil.
- No eSocial, gera um S-1200 por trabalhador e o S-1299.
- **Reabertura**: cancela os títulos (título com baixa impede a reabertura). Gera o S-1298 se o S-1299 já foi
  enviado; senão, apaga os eventos pendentes.

### eSocial
- **Eventos gerados**: S-2200, S-2206, S-2220, S-2230, S-2240, S-2299, S-1200, S-1298, S-1299 e S-3000.
  - O XML segue o leiaute S-1.3.
  - O identificador tem o formato `ID` + CNPJ + data/hora + sequência.
- **Lote** de até 50 eventos, com as validações:
  - eventos do trabalhador só depois do S-2200 processado;
  - remuneração não vai em período já fechado;
  - o S-1299 não sai antes dos S-1200 da competência.
- **Retorno**: 201/202 exigem recibo e processam o evento; os demais códigos o rejeitam.
- **Retificação** e **exclusão** (S-3000): só para evento processado. O estorno de rescisão já enviada exige
  exclusão antes.
- **Lacuna**: a assinatura com o certificado A1 e o envio SOAP ao webservice do governo não estão feitos. O lote
  e o retorno são registrados no ERP.

### SST, treinamentos e desempenho
- **ASO**:
  - validade de 12 meses (menor de 18, maior de 45 ou exposto a risco) ou de 24 meses;
  - CRM no formato número/UF;
  - mudança de risco exige os riscos, e risco com EPI exige a entrega registrada (NR-6);
  - gera o S-2220 e o S-2240.
- **Treinamento**:
  - presenças dentro do período;
  - aprovado com frequência ≥ mínima e nota ≥ mínima;
  - o certificado tem validade em meses.
- **Avaliação**:
  - os pesos somam 100 e a nota final é ponderada;
  - nota abaixo de 7 exige PDI;
  - o colaborador não avalia a si mesmo e dá ciência pelo portal.

### Portal do colaborador
- **Identificação**: o colaborador é reconhecido pelo vínculo usuário ↔ funcionário. Sem vínculo, o portal
  responde 422.
- **Holerites**: só de folha fechada, férias e rescisão.
- **Alteração cadastral**: aceita apenas banco, agência, conta, telefone, e-mail e dependentes, e só vale depois
  que o RH aprova. Quem atende não pode ser o próprio colaborador.
- **Férias**: solicitação validada contra o saldo adquirido.

### Painel e auditoria trabalhista
- **Painel**: headcount, admissões, desligamentos, férias nos próximos 60 dias, afastados, horas extras lançadas
  e folha prevista (salários + 35,8% de encargos + provisão de 13º e férias). Mostra 6 meses de indicadores com
  turnover.
- **Auditoria trabalhista**: aponta
  - férias vencidas ou a vencer;
  - experiência terminando;
  - falta de ASO ou ASO vencido;
  - banco de horas vencendo;
  - admissão sem S-2200;
  - certificados vencendo;
  - interjornada, extra acima de 2h e intervalo reduzido;
  - desligado sem demissional;
  - verbas rescisórias pagas em atraso.

## Colunas novas em tabelas existentes

- `funcionarios`: `nivel_salarial`, `sindicato_id`, `parceiro_id`, `email`, `telefone`.
- `cargos`: `nivel_hierarquico`, `salario_referencia`, `unidade_negocio`, `competencias_exigidas`.
- `departamentos`: `pai_id`, `responsavel_id`.
- `ferias`: `adiantamento_13`.
- `lancamentos_folha`: `origem`, `apuracao_id`.

No banco do Docker, rode `tools/sincronizar_esquema.py --aplicar`.

## Testes

```
tests/test_folha_ponto.py
tests/test_folha_pessoas.py
tests/test_folha_dp.py
tests/test_rh_governanca.py
```

`tests/test_folha_apoio.py` traz os auxiliares: usuários com perfil, CPF/PIS válidos e marcações do REP.

## V10 — Meu ponto, justificativas e férias do portal (pacote D)

**Para o usuário.** Em Meu espaço > Caixa e avisos > *Meu ponto* o colaborador vê só as próprias marcações (com NSR e origem) e o espelho do período (máx. 62 dias), sempre somente leitura. "Informar divergência" abre a justificativa: tipo (esqueci de marcar, ausência, marcação incorreta, outros), motivo, horário que faltou e anexo (atestado/comprovante, até 5 MB, mesmas extensões do PDI). Enviada, a justificativa vira aviso no sino do DP e entra na fila *Pessoas > Jornada e ponto > Justificativas* (`/folha/ponto/justificativas`): analisar, pedir complemento, deferir ou indeferir (resposta obrigatória). Deferida com horário, gera um ajuste de marcação PENDENTE que **outra pessoa** aprova pelo fluxo atual; a marcação original do REP nunca é alterada. Com ocorrência abonável (falta, atraso, ímpar) e apuração aberta, o deferimento também abona a ocorrência. Uma segunda justificativa para a mesma ocorrência/marcação é recusada. Pedido de férias aprovado no portal cria a programação de férias (mesmo serviço do DP), confere o saldo na hora da aprovação, avisa se alguém do mesmo departamento tem férias sobrepostas e notifica o colaborador; recusa não gera nada.

**Para dev.** `folha/portal_ponto.py` (modelos `rh_justificativas_ponto`, `rh_justificativa_anexos`; rotas `/folha/portal/{marcacoes,espelho,justificativas}`, `/folha/ponto/justificativas`); `folha/portal.py::_programar_ferias`; provedor da caixa em `folha/caixa.py`. REP-P/comprovante continuam DEPENDE_EXTERNO (`comprovante` é sempre nulo).

## V10 — fechamento do pacote D
- Férias e troca de escala pedidas no portal passam antes pelo gestor da área (Workflow, processo `RH_SOLICITACAO_GESTOR`); o DP só aprova depois. Férias exigem substituto ativo, sem férias no período. `TROCA_ESCALA` aplica a escala na aprovação do DP.
- Dossiê do funcionário (`/folha/dossie`, `/folha/portal/dossie`): documentos no DMS; o colaborador vê só os próprios.
## V10 — pacote D2 (ponto via REP, admissão, escala, Meu espaço, SST)

Para quem usa:

- **Relógios de ponto (REP)** — `/folha/ponto-rep`. O DP cadastra os relógios autorizados de cada filial (REP-C, REP-P, REP-A).
  Marcação de relógio não cadastrado é recusada; o NSR não se repete no mesmo relógio (nem na importação de AFD); a marcação
  original nunca é alterada (divergência vira pendência para o DP aceitar ou recusar). Depois de cada importação de AFD a rotina
  `d2_apurar_ponto` apura os dias novos e avisa o colaborador, uma vez por ocorrência.
- **Registrar ponto pelo web** — em `/meu-espaco/jornada`. A hora válida é a do relógio, nunca a do navegador; o botão some quando
  o canal está fora do ar ou o aparelho está offline; duplo clique gera uma só tentativa (chave única); o comprovante só aparece
  depois do ACK do relógio. O adaptador do REP é **simulado**: falta contratar o REP-P de mercado e ligar o conector real.
- **Admissão** — ao efetivar, o sistema abre o onboarding do cargo, matricula as trilhas publicadas do cargo e, se o perfil de
  acesso é marcado como privilegiado (`PUT /api/perfis/{id}/privilegiado`), não concede: abre solicitação para aprovação do gestor e
  da Segurança. Mudou cargo ou departamento: o perfil padrão do novo cargo (`PUT /api/folha/cargos/{id}/perfil-padrao`) é
  solicitado e os acessos atuais entram numa revisão. Nada é concedido nem revogado sozinho.
- **Propostas de escala** — `/folha/propostas-escala`: só entram ativos, sem férias/afastamento no período, com a competência
  exigida e 11 h de interjornada; outra pessoa aprova e só então a escala é atribuída.
- **Meu espaço** — `/meu-espaco` (início), `/meu-espaco/jornada`, `/meu-espaco/documentos` (holerites, políticas e comunicados
  com ciência, assinaturas), `/meu-espaco/perfil` (permissões, sessões, idioma, pedido de acesso sem auto-concessão).
- **Elegibilidade SST** — `/folha/elegibilidade-sst`: requisitos por serviço, categoria, projeto ou papel (ASO apto vigente, norma
  válida, EPI). Agenda de técnico, despacho da OS e alocação em projeto recusam quem não está apto. O gestor só vê apto/não apto
  e o motivo curto; a liberação de exceção é do perfil SST (`RH_SST_LIBERACAO`), com motivo e até 30 dias.

Para quem desenvolve:

- Código: `folha/v10_ponto.py` (registrador, tentativa, pendência, adaptador `AdaptadorRep` com implementação simulada),
  `v10_pessoas.py` (pós-efetivação, acesso por movimentação, proposta de escala), `v10_meu.py`, `v10_sst.py`, `v10_router.py`.
- Tabelas novas: `rh_registradores_ponto`, `rh_tentativas_ponto`, `rh_pendencias_ponto`, `rh_avisos_ponto`, `rh_propostas_escala`,
  `rh_comunicado_ciencias`, `usuario_preferencias`, `rh_requisitos_sst`, `rh_liberacoes_sst`. Colunas: `perfis.privilegiado`,
  `cargos.perfil_padrao_id`; restrição única `imp_marcacoes_ponto (rep, nsr)`.
- A resposta de `/folha/efetivar` ganhou `pos_efetivacao`; `GET /folha/portal/espelho-apurado` é o espelho com apuração (o
  `/portal/espelho` simples é do pacote D).
- Testes: `tests/test_v10_D2_ponto.py`, `_pessoas.py`, `_meu.py`, `_sst.py`.
