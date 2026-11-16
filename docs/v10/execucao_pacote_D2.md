# V10 — execução do pacote D2 (folha, RH/DP, desenvolvimento, ponto via REP, Meu espaço)

Branch `v10-d2`. Relógio de ponto (REP) é **dependência externa**: só interface, estados e adaptador simulado; nada sai do ERP e
a marcação original nunca é alterada. Telas em `frontend/src/pages/rh_v10_d2.tsx`.

| id | situação | o que mudou | arquivos | testes | commit |
|---|---|---|---|---|---|
| AUT-001 | FEITO (REP simulado) | rotina `d2_apurar_ponto` apura após a importação de AFD e avisa o colaborador uma vez por ocorrência; espelho apurado próprio | folha/v10_ponto.py, v10_router.py, agendador.py | test_v10_D2_ponto | f5d500d |
| V10-MEU-02 | FEITO (REP simulado) | recepção de marcação do REP idempotente por REP+NSR, comprovante recebido, pendência para outro estabelecimento/hora divergente | v10_ponto.py | test_v10_D2_ponto | f5d500d |
| F19 | FEITO (REP simulado) | colaborador vê o próprio espelho apurado; marcação importada imutável; conector real fica para a contratação | v10_ponto.py, v10_router.py | test_v10_D2_ponto | f5d500d |
| MEU-T03 (+ rep_provider_ref, idempotency_key, receipt_ref, connection_state, current_clock) | FEITO (REP simulado) | cadastro de registradores por filial; tentativa com chave única (PENDENTE/CONFIRMADA/INDETERMINADA); comprovante só com ACK; estado do canal e botão desabilitado offline; hora nunca do navegador | v10_ponto.py, v10_router.py, rh_v10_d2.tsx | test_v10_D2_ponto | f5d500d, ba1489c |
| MEU-T04.nsr | FEITO | unicidade (rep, nsr) na tabela e na importação | importacao/extra_models.py, entidades_extra.py | test_v10_D2_ponto | f5d500d |
| AUT-004 | FEITO | efetivação abre onboarding do cargo, matricula trilhas obrigatórias, perfil privilegiado vira solicitação | folha/v10_pessoas.py, pessoas.py, rh_router.py | test_v10_D2_pessoas | 7b3a176 |
| AUT-079 | FEITO | mudança de cargo/departamento solicita o perfil padrão e abre revisão dos acessos, sem conceder | v10_pessoas.py, governanca.py | test_v10_D2_pessoas | 7b3a176 |
| AUT-061 | FEITO | proposta de escala (ativos, sem férias/afastamento, competência, interjornada), aprovada por outra pessoa | v10_pessoas.py, v10_router.py | test_v10_D2_pessoas | 7b3a176 |
| AUT-005 | FEITO | lacuna sugere cursos/trilhas da competência, PDI pré-preenchido em rascunho, rotina de check-in vencido | desenvolvimento/v10_d2.py | test_v10_D2_desenvolvimento | 7c4eec2 |
| V10-PES-03 | FEITO | sugestões por competência; rotina marca proficiência VENCIDA e avisa a vencer (certificado incluso) | v10_d2.py | test_v10_D2_desenvolvimento | 7c4eec2 |
| MEU-T01 | FEITO | `/meu-espaco` compõe dados próprios (empresa, filial, cargo, escala, 5 tarefas, 5 avisos), aviso de perfil sem vínculo, widgets em localStorage | folha/v10_meu.py | test_v10_D2_meu | 494d92d, ba1489c |
| MEU-T06 | PARCIAL | jornada vigente, próxima troca, férias e afastamentos; conflito de férias com colegas (endpoint). Falta ligar o aviso ao gestor dentro do fluxo de pedido de férias do pacote D | v10_meu.py | test_v10_D2_meu | 494d92d |
| V10-MEU-07 | PARCIAL | Meus documentos: holerites, políticas pendentes, comunicados com ciência (nova tabela), assinaturas pendentes. Falta informe de rendimentos | v10_meu.py | test_v10_D2_meu | 494d92d |
| MEU-T12 | PARCIAL | permissões efetivas, perfis, sessões, idioma (preferência gravada), pedido de acesso sem auto-concessão. MFA depende de contratação; textos da interface seguem em português | v10_meu.py | test_v10_D2_meu | 494d92d |
| V10-CAD-04 | FEITO | contagem de contratos, títulos, OCs e estoque antes de inativar; mudança societária exige exceção; PUT de filial recusa | corporativo/v10_filial.py, estrutura.py, core/router.py | test_v10_D2_filial | 0e7b01a |
| AUT-065 | PARCIAL | requisitos SST e `apto_sst` no agendamento do técnico, despacho da OS e alocação de projeto; liberação só do perfil SST. Falta o apontamento de operador na produção | folha/v10_sst.py, servicos, projetos | test_v10_D2_sst | b97a06b |
| V10-PES-05 | PARCIAL | resposta apto/não apto sem laudo. Falta a visita de medição da engenharia | v10_sst.py | test_v10_D2_sst | b97a06b |
| V10-PES-04 | PARCIAL | calibração com nota original e justificativa, devolutiva só depois, distribuição por faixa, avaliador impedido (o próprio avaliado), sucessão com prontidão simulada. Falta 9-box (sem eixo de potencial) e impedimento por parentesco | desenvolvimento/v10_calibracao.py, pessoas.py | test_v10_D2_calibracao | 3a25c38 |

Contagem dos 23 itens do CSV: FEITO 17, PARCIAL 6 (MEU-T06, V10-MEU-07, MEU-T12, AUT-065, V10-PES-05, V10-PES-04), NÃO FEITO 0.

## Depende de contratação externa
- REP-P de mercado (ou integração com REP-C/A): conector real, comprovante oficial e hora legal.
- Segundo fator de autenticação (MFA) para o Meu perfil.

## Arquivos compartilhados tocados
`backend/app/main.py`, `backend/app/agendador.py`, `backend/app/modules/seguranca/recursos.py`, `frontend/src/App.tsx`,
`frontend/src/navegacao.ts` (blocos "claude-2 — V10 pacote D2"); também `folha/rh_router.py` (campo `pos_efetivacao`),
`desenvolvimento/router_extra.py` e `pessoas.py` (calibração), `core/router.py` e `corporativo/estrutura.py` (filial).

## Fechamento interno na integração GPT (2026-11-16)

A tabela acima preserva o estado recebido de `v10-d2`. Nesta integração:

- MEU-T06: o pedido de férias verifica a sobreposição ao abrir a etapa do gestor; grava somente contagens e notifica o gestor responsável, sem divulgar os nomes de colegas.
- V10-MEU-07: DP publica o informe no dossiê, categoria `INFORME_RENDIMENTOS`; Meus documentos lista e baixa somente os informes do próprio colaborador. O documento é fornecido pelo DP; não foi criado cálculo fiscal de informe.
- MEU-T12: os textos do Meu perfil seguem a preferência português/inglês/espanhol. As outras telas continuam em português. MFA real continua dependente de contratação; o item permanece PARCIAL.
- AUT-065: apontamento identifica o funcionário pelo vínculo do login ou pelo ID informado e checa ASO/NR nos requisitos do centro e do papel `OPERADOR_PRODUCAO`; o posto verifica iniciar, retomar e concluir usando a identidade de quem iniciou.
- V10-PES-05: agenda de engenharia verifica os requisitos `CONFERENTE_MEDICAO`/`CONFERENTE_VISTORIA` antes de confirmar ou reagendar; sem vínculo, atividade com requisito SST é recusada. Nenhum laudo é retornado.
- V10-PES-04: calibração recebe potencial de 1 a 3 e apresenta nove combinações de desempenho/potencial; avaliador e comitê podem declarar impedimento por parentesco/conflito, bloqueando avaliação e calibração por aquela pessoa. O parentesco é declarado, não inferido de cadastros.

Os cinco itens internos acima foram implementados; a validação consolidada está em `integracao_GPT.md`. No agrupamento original de 23 itens, o estado passa a 22 FEITOS (incluindo os adaptadores simulados já aceitos), 1 PARCIAL (MEU-T12), 0 NÃO FEITOS. A passagem dizia um não feito, mas o relatório de origem registra zero; o comprovante oficial/REP permanece dependência externa, sem alegação de homologação.
