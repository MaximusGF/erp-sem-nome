# Domínios de expansão — marketing, showroom, PLM, PMO, inovação, BPM e TI (v5/v6 31 a 35, IJPX-013 a 020)

Motor comum em `backend/app/modules/expansao` (rotas `/api/expansao/*`): cada entidade declara campos, grades
filhas, estados, ações com guardas e efeitos, e eventos para outros setores. O motor garante campos obrigatórios e
tipos, versão (409), histórico de/para, edição só nos estados permitidos, anexos com SHA-256 e nada excluído
(cancelar/encerrar com motivo). Telas na área **Marketing, showroom e inovação** do menu, montadas a partir das
definições.

Permissões por domínio (EXP_MARKETING, EXP_SHOWROOM, EXP_PLM, EXP_PMO, EXP_INOVACAO, EXP_BPM, EXP_TI), cada uma com
consultar, incluir, alterar, aprovar e executar; perfis padrão "Expansão — gestor" e "Expansão — operador".

| Domínio | Entidade | Regra garantida |
|---|---|---|
| 31 Marketing | Material e identidade | Anexo obrigatório para revisão; quem criou não aprova; uma marca não usa arte de outra. |
| | Segmento e jornada | Base legal e canais; só ativa com contatos com consentimento (simulação). |
| | Campanha | Peças aprovadas e da mesma marca; segmento ativo e canal permitido; disparo exclui quem não consentiu; só lead qualificado com consentimento vai ao CRM (qualified_lead_created); medir exige denominador maior que zero e janela. |
| | Calendário editorial | Programar só com material aprovado da mesma marca e data futura. |
| | Evento para arquitetos | Comunicação validada com material aprovado; convidados com consentimento ou base legal; participação não vira lead sozinha; avaliação com fonte, janela e denominador. |
| | Análise de campanha | Denominador maior que zero, janela e modelo de atribuição; campanha já medida. |
| 32 Showroom | Agenda | Espaço não reservado duas vezes sem autorização (aprovar). |
| | Mapa (peças expostas) | Peça de mostruário não é estoque vendável; venda de mostruário é ação aprovada; avaria com foto. |
| | Amostras e empréstimos | Amostra emprestada não fica disponível; devolução com inspeção; avaria exige ocorrência e deixa a amostra avariada (sample_returned). |
| | Atendimento consultivo | Cliente ou visitante; base legal e retenção de até 24 meses; preferência para marketing exige consentimento; briefing com interesse e próxima ação; oportunidade só com cliente cadastrado (showroom_visit_registered). |
| | Inspeção de loja | Item reprovado abre tarefa; pendência de segurança só encerra com evidência da correção. |
| | Experiência presencial | Análise só com 5 ou mais respostas (privacidade). |
| 33 PLM | Portfólio, briefing, protótipo, ECO, homologação, lançamento | Briefing nasce de item priorizado e versiona requisitos ao revisar; quem escreve não aprova; protótipo só aprova com todos os ensaios aprovados; ECO com alterações e impactos, testes aprovados, aprovação por outra pessoa e publicação com nova versão e vigência (pedidos contratados mantêm a versão base; engineering_change_published); homologação com requisitos verificados e protótipo aprovado; lançamento só com homologação liberada; descontinuação avalia compromissos. |
| 34 PMO | Portfólio estratégico, escritório de projetos, capacidade, riscos, benefícios | Iniciativa aprovada por quem não propôs (initiative_approved) não cria projeto sozinha; entrega exige marcos aceitos; benefício medido exige realizado; metodologia contextual; capacidade sem avaliações individuais; risco compartilhado não duplicado; benefício encerrado depois da entrega e com medição. |
| 35 Inovação | Ideias, experimentos, pilotos, mudanças internas, melhoria contínua, lições | Ideia rejeitada guardada até o fim da retenção; resultado negativo registrado; piloto com rollback, consentimento e autorização de outra pessoa (pilot_validated); mudança vigente só com comunicação, treinamento com evidência e homologação; melhoria encerrada só com avaliação 7 ou mais dias depois; lição publicada fora da área só anonimizada e sem CPF, e-mail ou telefone. |
| BPM | Redesenho de processo | Causas com evidência; o dono valida o desenho; implantação com versão e treinamento; estabilização pelo dono, com métricas depois e 14 ou mais dias de operação (process_improved). |
| TI | Mudança e liberação | Testes OK; quem solicita não autoriza; risco alto exige janela; mudança de banco exige backup validado e restauração testada; deploy em produção com sucesso (change_deployed); reversão exige incidente. |

## V10 — pacote C3 (marketing, showroom, inovação, expansão e BI de marketing)

**Para quem usa**
- **Agenda do showroom (AUT-037):** o consultor e o responsável da visita recebem um aviso 2 horas antes (rotina `lembrete_visitas`, um aviso por horário). A ação **Reagendar** (com motivo) valida espaço interditado e sobreposição, dá o aviso antigo como lido e gera um novo aviso. `GET /api/expansao/agenda_showroom/agenda?dia=&consultor_id=&minhas=` lista a agenda; quem não é o consultor da visita e não aprova no showroom vê só horário e espaço ("Visitante reservado").
- **Peça do showroom (AUT-038):** botão **Vitrine para o cliente** (tablet) mostra produto, variantes, preço vigente da tabela ("preço indicativo, revalidado na proposta"), disponível a prometer por local e amostras do mesmo produto; nunca custo nem margem. **QR / etiqueta** imprimível abre a ficha da peça.
- **Amostras (AUT-039, V10-MKT-04):** QR por amostra; a tela **Custódia** mostra o empréstimo aberto e a ação (emprestar/receber). Emprestar gera o **termo no módulo Documentos** (tipo TERMO_EMPRESTIMO_AMOSTRA) e cada prorrogação cria uma nova versão. A rotina `amostras_atrasadas` agora também avisa **D-2** e **D+1**, uma vez cada. Amostra avariada ou com ocorrência de extravio **abre uma NC** na Qualidade (origem Interna, tipo SHOWROOM_AMOSTRA, uma vez por amostra); no extravio de amostra ligada a produto e local de estoque abre-se um **ajuste de inventário em aprovação** (a baixa só acontece depois de aprovada) e a amostra fica baixada.
- **Análise de campanha (AUT-040):** `GET /api/expansao/analise_campanha/funil` cruza campanha > lead > oportunidade > venda; **Preencher com o funil** grava numerador (ganhas) e denominador (leads) na análise em rascunho. Faturamento e margem: a margem só aparece a quem pode consultar a métrica de margem bruta do BI.
- **Inovação (AUT-041, 044, 045, V10-MKT-05, F10):** a ideia ganha hipótese, esforço (P/M/G), custo e evidência, e **selecionar** cria o experimento PLANEJADO ligado (executar continua exigindo aprovação). O experimento exige critério de parada e, se envolve pessoas, avaliação de risco/LGPD antes de executar. O piloto exige matriz de riscos (cada risco com mitigação) e, com dados reais, a autorização do dono dos dados. **Validar o piloto** exige métrica com baseline e resultado medido e dono operacional, e abre a iniciativa (PMO), o benefício e a mudança interna ligados; a mudança só fica vigente depois que o dono operacional usa **Aceitar a transição**.
- **Melhoria (V10-BI-04):** com o código do indicador do catálogo do BI, a ficha mostra o antes (30 dias antes da implantação) e o depois; ao verificar, o resultado é lido do BI se não for digitado. Sem medição a melhoria não encerra.
- **PLM (AUT-042, 043):** a alteração do ECO aceita o componente (produto), o novo componente e a nova quantidade; **Calcular impacto** lista as OPs abertas feitas com a ficha vigente, saldo e OCs abertas dos componentes e a variação de custo; **publicar** cria a nova versão da ficha técnica com vigência (a anterior é preservada e as OPs antigas mantêm o `ficha_id`). ECO sem componente estruturado mantém o comportamento anterior. O protótipo ganha QR, grade de materiais (produto e lote) e **responsável técnico**: só ele aprova e não pode ser o autor (isto muda o teste antigo do protótipo, que agora nomeia o responsável técnico).

**Para quem desenvolve**
- Regras e efeitos novos em `backend/app/modules/expansao/c3.py`; consultas em `c3_rotas.py` (incluído antes das rotas genéricas de `router.py`). Painel de tela em `frontend/src/pages/expansaoV10.tsx`, encaixado na ficha genérica.
- Avisos usam `Notificacao.chave` como controle de idempotência (não alteram o registro, para não derrubar a versão que a tela tem aberta).
- `crm_leads.campanha_id` e `evento_id` são declaradas no modelo (mesmas colunas do pacote C de captação): o funil depende delas.
- Depende de contratação externa: nada (termo sem assinatura eletrônica: fica registrado como documento, sem assinatura digital de terceiros).
## V10 (pacote C2): ECO e benefício das iniciativas

- **ECO**: ao "Analisar impacto" sem impactos digitados, o sistema calcula pedidos de venda abertos do produto, OPs abertas
  e saldo de estoque (marcados `origem: AUTO`); quem digitou os impactos mantém os seus. Ao **publicar**, se o produto
  tem ficha técnica ativa nasce uma ficha nova versão em **rascunho** com a vigência da ECO (a ficha em uso não muda) e
  Produção e Compras recebem aviso; sem ficha ativa, o registro anota que não há o que versionar. Código em
  `expansao/v10_gestao.py`.
- **Iniciativa**: o benefício aceita `indicador_codigo` (catálogo de indicadores do BI) e `data_medicao`; ao "Medir
  benefício" o realizado é lido do indicador (período do mês até a data), com `fonte_realizado`. Indicador inexistente
  ou sem valor/permissão recusa a medição; benefício sem código continua com realizado digitado.
