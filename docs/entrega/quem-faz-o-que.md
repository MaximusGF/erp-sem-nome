# Quem faz o quê no ERP IJP

Este documento responde, módulo a módulo, a três perguntas: quem registra, quem aprova ou confere e quem
**não pode** fazer a ação. As regras abaixo foram tiradas do próprio código do sistema: são elas que fazem a tela
recusar uma ação com a mensagem "quem pediu não aprova", "sem permissão" ou parecida.

## 1. Como o acesso funciona

O que cada pessoa pode fazer depende de quatro coisas, conferidas a cada clique:

1. **Perfil.** Cada perfil pertence a um sistema (Compras, Financeiro, RH...) e diz, para cada recurso, quais ações
   a pessoa tem: `consultar`, `incluir`, `alterar`, `aprovar`, `fechar` e assim por diante. A lista completa dos 387
   recursos e ações está na [matriz de permissões](../referencia/permissoes.md).
2. **Empresa e filial.** A pessoa só enxerga as coligadas e filiais liberadas para ela.
3. **Papel no documento.** Alguns documentos só se abrem para quem tem papel neles: o PDI (colaborador, gestor, RH,
   responsável por ação, avaliador), a prestação de contas (o responsável), o relatório do BI (o autor ou
   destinatários), o chamado interno (solicitante e área executora).
4. **Segregação de funções.** Mesmo com a permissão, quem pediu, lançou, desenhou ou executou não aprova, não confere
   e não valida o próprio trabalho.

**Quem dá os acessos:** o administrador ou o **supervisor do sistema** naquela coligada (por exemplo, o supervisor de
RH só gerencia perfis de RH). Pedidos de acesso passam por Segurança → Solicitações de acesso, e quem pede ou se
beneficia não aprova. Ninguém revisa o próprio acesso.

## 2. O administrador

O usuário administrador tem **todas as ações de todos os recursos, em todos os módulos**: RH, financeiro, fiscal,
compras, engenharia, inteligência, segurança, tudo. Na homologação também existem perfis de diretor, gerente, gestor e
analista em cada módulo (seção 7); os perfis definitivos de diretoria a empresa ajusta em
Segurança → Perfis (veja a seção 7).

O que o administrador **não** faz, de propósito:

| Limite | Por quê |
|---|---|
| Aprovar, conferir ou validar o que ele mesmo pediu ou lançou (cadastro, crédito, saneamento, mudança organizacional, ajuste de estoque, patrimônio, verba, documento, release de TI, PDI e outros) | Segregação de funções vale para todos |
| Ter PDI, avaliação de desempenho ou portal do colaborador próprios com a conta de administrador | O vínculo usuário ↔ funcionário recusa contas de administrador: quem vê tudo não pode ser o avaliado no mesmo usuário |
| Revisar o próprio acesso, dispensar o próprio MFA, abrir ou executar o próprio desligamento | Controle de acesso independente |
| Ser vinculado como funcionário por si mesmo | O vínculo é feito por outra pessoa, com motivo |

"Quem pede não aprova" vale também para o administrador: ele não aprova a própria requisição de compra, não
inspeciona a própria devolução ao fornecedor e não autoriza o lote de pagamento que ele mesmo montou.

## 3. O PDI (plano de desenvolvimento individual)

O PDI é feito em conjunto: o colaborador é o protagonista, o gestor da área conduz e o RH é dono do processo. É
assim nas referências do mercado (Senior, TOTVS, SAP) e é assim no sistema.

### Quem participa

| Papel | Quem é | O que faz |
|---|---|---|
| **RH de desenvolvimento** | Perfil "RH — Desenvolvimento de pessoas" (`RH_PDI` com `ver_todos`) ou administrador | Define ciclos, competências e níveis; **gera os PDIs em lote** para um departamento; cria PDIs individuais; acompanha prazos; registra a ciência presencial de quem não usa o sistema; cancela |
| **Gestor da área** | O chefe da área do colaborador no **organograma** (o substituto quando o chefe falta; se o chefe for o próprio colaborador, o chefe da área de cima) | Completa as ações dos PDIs gerados pelo RH, **revisa a proposta do colaborador** (ajusta, devolve com motivo ou pactua), acompanha os check-ins, pede a avaliação, replaneja |
| **Colaborador** | O funcionário dono do PDI, desde que vinculado a um usuário | **Propõe o próprio PDI** em "Meu desenvolvimento" (competência, nível-alvo, objetivo e ações), ajusta enquanto está em rascunho, dá ciência no pacto, conclui as ações, faz check-in |
| **Responsável por ação** | Quem foi indicado em cada ação (curso, mentoria, projeto) | Executa e conclui a ação |
| **Avaliador** | Perfil "RH — Avaliador de competência" (`RH_PDI` com `avaliar`) | Confirma de forma independente se o nível-alvo foi atingido, com método e evidências |

### Três formas de começar um PDI

| Quem começa | Como | O que acontece depois |
|---|---|---|
| **Colaborador** | Meu desenvolvimento → Propor meu PDI | O gestor do organograma recebe o aviso, revisa e pactua, ou devolve com motivo para ajuste |
| **RH, em lote** | PDI → Gerar em lote (departamento, competência, nível-alvo) | Um rascunho por pessoa, com o gestor do organograma. Quem já tem PDI aberto ou já comprovou o nível fica de fora, com o motivo. O gestor inclui as ações e propõe |
| **RH ou gestor, individual** | PDI → Novo PDI | O gestor vem preenchido pelo organograma (pode ser trocado pelo RH) |

### Passo a passo

1. **Rascunho** (colaborador, gestor ou RH). O sistema recusa: funcionário desligado, ciclo encerrado, nível-alvo
   que não seja maior que o comprovado, PDI repetido para a mesma competência no ciclo.
2. **Propor** → o gestor e o colaborador são avisados.
3. **Revisar** (gestor) → ajusta, **devolve a proposta** ao rascunho com motivo, ou segue para o pacto.
4. **Pactuar** → precisa das duas partes: gestor (ou RH) **e** colaborador. Toda ação precisa ter responsável e prazo.
5. **Iniciar e acompanhar** → check-ins e conclusão das ações.
6. **Pedir avaliação** → o PDI vai para revisão.
7. **Avaliar** (avaliador) → atingiu: conclui e grava a proficiência; não atingiu: volta para o gestor ou RH replanejar.

Regras de independência: o colaborador não escolhe o próprio gestor, não é gestor do próprio PDI, não avalia o
próprio PDI e não valida a própria competência. Depois do rascunho, só o gestor ou o RH alteram o plano. O PDI é
privado: quem não tem papel nele recebe "não encontrado".

### Por que o seu PDI não aparece

O PDI pertence a um **funcionário**, e "Meu desenvolvimento" só mostra o plano quando o seu usuário está vinculado
ao seu cadastro de funcionário. Contas de administrador não podem ser vinculadas. Para você ter um PDI:

1. Ter um cadastro de funcionário ativo (RH → Funcionários).
2. Ter um **segundo usuário, pessoal e sem administrador**, com acesso só à empresa do funcionário.
3. Outra pessoa com `SEG_USUARIOS / alterar` faz o vínculo em RH → Identidades e desligamento, com motivo.
4. A sua área precisa ter chefe no organograma (Administração → Organograma). Para um diretor, normalmente é o CEO
   ou o conselho, na área de cima.
5. Você mesmo propõe o seu PDI em "Meu desenvolvimento", ou o RH cria por você.

Na homologação, o exemplo pronto é a Carina (`carina@teste.local`): a área "Teste — Engenharia de obras" tem como
chefe `gestor.obra@teste.local`; a Carina tem uma proposta esperando a revisão dele, e o RH
(`rh.desenvolvimento@teste.local`) gerou em lote os PDIs de NR-35 da área.

## 4. Alçada pelo chefe da área

No cadastro de processos e alçadas do workflow, cada nível pode ser aprovado por um perfil, por uma pessoa fixa ou
pelo **chefe da área de quem pede**, tirado do organograma (o substituto quando o chefe falta ou está inativo; se
quem pede é o próprio chefe, sobe para a área de cima). Assim, "a requisição vai para o chefe imediato" acontece
sozinho, sem cadastrar aprovador por pessoa.

## 5. Painel inicial

O painel da tela Início mostra a cada pessoa só os blocos da área dela: vendas para quem vê pedidos de venda,
financeiro para quem vê títulos, pessoas para o RH, desenvolvimento para o RH e para os gestores com PDI, e para
todos as próprias tarefas e aprovações pendentes. Os números de uma área não são nem calculados para quem não tem
acesso a ela.

## 6. Quem faz o quê em cada módulo

Legenda: **Registra** = cria ou executa; **Aprova/confere** = decide; **Não pode** = regra de segregação que o
sistema aplica. Entre parênteses, o recurso e a ação exigidos.

### Administração do grupo e governança

| Módulo | Registra | Aprova/confere | Não pode |
|---|---|---|---|
| Estrutura e mudança organizacional | Controladoria ou RH propõe a nova versão do organograma (`CORP_MUDANCA_ORG / incluir`) | Pareceristas indicados; diretoria aprova (`aprovar`); segurança revalida acessos (`revalidar`) | Quem propôs não emite parecer, não aprova e não revalida os acessos da própria mudança |
| Políticas corporativas | Área dona redige (`CORP_POLITICAS / incluir`) | Diretoria aprova (`aprovar`) | Política em conflito de vigência é recusada |
| Workflow e alçadas | Administrador configura processos e alçadas | Aprovadores da alçada (`WKF_TAREFAS / aprovar`) | O solicitante não aprova o próprio documento |
| Delegação de aprovação | O titular cria (`WKF_DELEGACOES / incluir`) | Outro aprovador ativa (`aprovar`) | O substituto não cria a própria delegação nem a aprova; só o titular ou quem administra revoga |
| Segurança e acessos | Pessoa pede acesso; supervisor do sistema concede | Outro aprovador (`SEG_SOLICITACOES / aprovar`); conflitos de segregação vão para `SEG_SOD` | Quem pede ou se beneficia não aprova; ninguém revisa o próprio acesso nem dispensa o próprio MFA |
| Desligamento de acessos | RH ou segurança abre (`SEG_DESLIGAMENTOS / incluir`) | Conferente independente (`conferir`) executa | O desligado e quem abriu não conferem; ninguém abre ou executa o próprio |
| ITSM e versões de TI | TI registra mudança e release (`ADM_ITSM`, `ADM_VERSOES`) | Comitê de mudanças (`aprovar`) | Quem solicita a mudança ou registra a release não a aprova |
| Importação e migração | TI ou área carrega (`IMP_CARGAS / incluir, validar`) | Outro usuário aprova (`aprovar`) | Quem carregou ou pediu a aprovação não aprova a carga |
| Documentos e temporalidade | Editor cria versão e modelos (`DOC_DOCUMENTOS`, `DOC_MODELOS`) | Revisor e aprovador (`aprovar`) | Revisão, aprovação de modelo e descarte são sempre de outra pessoa |
| LGPD e compliance | Encarregado registra base legal, RIPD e due diligence | Outro valida ou aprova (`LGPD_BASES / validar`, `LGPD_RIPD / aprovar`, `LGPD_TERCEIROS / aprovar`) | Quem registrou, elaborou ou conduziu não decide |
| Portal de serviços internos | Qualquer colaborador abre o chamado | A área executora atende; o solicitante dá o aceite | Só o solicitante faz as ações do solicitante; só a área executora atende |

### Cadastros

| Módulo | Registra | Aprova/confere | Não pode |
|---|---|---|---|
| Governança de dados mestres | Área pede o cadastro (`CAD_GOVERNANCA / incluir`) | Dados mestres valida, homologa e publica (`validar`, `homologar`, `publicar`) | Quem pediu não homologa nem publica; quem redigiu a regra de qualidade não a publica |
| Saneamento | Analista propõe a correção | Outro aprova | Quem propôs não aprova; documento e chaves não mudam por saneamento |
| Crédito de clientes | Comercial ou financeiro pede limite ou exceção (`CAD_CREDITO / incluir`) | Crédito aprova (`aprovar`) | Quem pediu o limite ou a exceção não aprova; aumento de limite só por solicitação aprovada |
| Bloqueio de pagamento e de cadastro | Quem identifica bloqueia | Outra pessoa libera | Quem bloqueou não libera nem desbloqueia |
| Homologação de fornecedor | Compras abre (`CAD_HOMOLOGACAO`, `CMP_HOMOLOGACAO`) | Compras aprova; a Qualidade aprova a parte dela (`QUA_HOMOLOGACAO / avaliar`) | A aprovação da Qualidade é de outra pessoa; a validação do plano de desenvolvimento não é do responsável pelo fornecedor |

### Suprimentos

| Módulo | Registra | Aprova/confere | Não pode |
|---|---|---|---|
| Requisição, cotação e pedido de compra | Solicitante pede; comprador cota e emite (`CMP_COTACOES / incluir, emitir`) | Aprovador da alçada (`CMP_COTACOES / aprovar`, `MOV_COMPRA / aprovar`), que pode ser o chefe da área no organograma | O solicitante não aprova a própria requisição, nem sendo administrador |
| Sourcing e contratos de fornecimento | Comprador conduz RFQ, mapa e adjudicação | Comitê ou aprovador | Exceção ao processo: quem pediu não aprova |
| Recebimento e notas do fornecedor | Recebimento confere; fiscal lança | Divergência de três vias decidida por quem tem `CMP_NOTAS / decidir` | Divergência só é aceita por quem não conferiu |
| Devolução ao fornecedor | Recebimento abre e inspeciona | Compras autoriza (`CMP_DEVOLUCOES / autorizar`) | Quem solicitou não inspeciona nem autoriza, nem sendo administrador |
| Portal do fornecedor | O fornecedor envia documentos, contestações e correções | Compras e Qualidade respondem e aprovam | Contestação e correção são do fornecedor, não da equipe interna |

### Estoque, logística e patrimônio

| Módulo | Registra | Aprova/confere | Não pode |
|---|---|---|---|
| Entrada e armazenagem | Almoxarife confere e armazena (`EST_ENTRADAS`) | Divergência aceita por outro usuário | Quem conferiu não aceita a própria divergência |
| Requisição interna, transferência, ajuste e reavaliação | Almoxarife ou área registra | Outro usuário aprova ou autoriza (`EST_REQUISICOES`, `EST_TRANSFERENCIAS`, `EST_AJUSTES`, `EST_VALORIZACAO`) | Quem pediu não aprova |
| Separação e conferência de vendas | Separador separa | Outro confere (`CRM_SEPARACAO / conferir`) | Quem separou não confere |
| Fretes e transportes | Logística lança (`LOG_*`) | Aprovador de frete (`aprovar`) | Divergência acima da tolerância: quem lançou não aprova |
| Patrimônio: aquisição, transferência, ajuste, baixa | Área ou contabilidade patrimonial envia (`PAT_* / enviar`) | Outro aprova (`aprovar`) | Quem pediu não aprova (parâmetro de segregação ligado por padrão); inventário só muda localização com evidência |

### Financeiro, tesouraria e controladoria

| Módulo | Registra | Aprova/confere | Não pode |
|---|---|---|---|
| Contas a pagar e a receber | Financeiro inclui o título (`FIN_TITULOS / incluir`) | Aprovador (`FIN_TITULOS / aprovar` ou workflow) | Quem incluiu o título não o aprova; título de outro módulo só muda na origem |
| Estornos, acordos, baixas em lote | Financeiro pede | Aprovação financeira (`FIN_APROVACOES / aprovar`) | Quem pediu não aprova; reprovar é de outro usuário |
| Prestação de contas de adiantamentos | O próprio responsável presta contas | Gestor ou financeiro aprova (`FIN_PRESTACAO / aprovar`) | Quem presta contas não avalia nem aprova a própria |
| Lote de pagamento e remessa | Tesouraria monta o lote (`BAN_PAGAMENTOS / incluir`) | Outro autoriza (`aprovar`) e transmite (`transmitir`) | Quem montou não autoriza, nem sendo administrador; lote autorizado não muda: o sistema confere a impressão digital (hash) |
| Fechamento financeiro | Tesouraria fecha o dia e o período (`TES_FECHAMENTO`) | Reabertura com motivo (`reabrir`) | Conciliação pendente não é forçada |
| Orçamento, verbas, remanejamento, CAPEX | Área pede (`CTL_ORCAMENTO`, `CTL_CAPEX / incluir`) | Controladoria ou diretoria aprova | Quem pediu a verba não decide a própria proposta nem o próprio remanejamento |
| Contabilidade | Contador lança, concilia e rateia | Fechamento e reabertura do período com motivo | Período fechado só reabre pela reabertura; o mesmo custo não é rateado duas vezes |

### Fiscal

| Módulo | Registra | Aprova/confere | Não pode |
|---|---|---|---|
| Documentos fiscais e NF-e | Faturamento emite; fiscal trata rejeições | Fiscal | NF-e só é transmitida na situação certa; nada sai do sistema para a SEFAZ nesta homologação |
| Regras fiscais | Fiscal cria nova versão | Fiscal publica | Regra vigente não é alterada: nova versão |
| Apuração e obrigações | Fiscal apura (`FIS_APURACAO / incluir`) | Fiscal fecha (`fechar`); reabertura com `reabrir` | Obrigação só é entregue com recibo |

### Comercial, serviços e engenharia

| Módulo | Registra | Aprova/confere | Não pode |
|---|---|---|---|
| Leads, oportunidades e orçamentos | Vendedor (`CRM_*`) | Alçada de desconto aprova (`CRM_ORCAMENTOS / aprovar`) | Desconto acima do máximo da política não é escolhido; orçamento enviado só muda em nova versão |
| Pedido de venda | Vendedor inclui (`MOV_VENDA / incluir`) | Aprovador comercial (`aprovar`) | Pedido só fatura na situação certa |
| Formalização de vendas | Consultor redige e envia (`CML_FORMALIZACOES / enviar`) | Quem tem as ações `conferir`, `aprovar` (margem) e `liberar` | Item sem custo impede aprovar a margem; formalização enviada só muda por aditivo |
| Serviços de campo | Técnico executa (`SRV_ORDENS / executar`) | Outro valida (`aprovar`) | O técnico não valida o próprio serviço |
| Engenharia (projeto do cliente) | Consultor cuida do contrato; projetista desenha (`ENG_TECNICO / desenvolver`) | Líder confere (`conferir`); gerência libera e aprova exceções | Quem desenhou não confere a própria revisão; contrato de outro consultor não é alterado; só a gerência cancela |
| Contratos | Jurídico ou área redige (`CTR_*`) | Aprovador e signatários | Obrigação contratual só é cumprida com evidência |

### Produção, qualidade, manutenção e projetos

| Módulo | Registra | Aprova/confere | Não pode |
|---|---|---|---|
| Produção e custeio | PCP planeja e firma; produção aponta (`PRD_ORDENS`) | Custos e retrabalho aprovados por outro (`PRD_CUSTEIO`, `PRD_RETRABALHO / aprovar`) | O aprovador do retrabalho é outro usuário |
| Qualidade | Inspetor inspeciona; dono da CAPA trata | Verificador independente confirma a eficácia; auditor audita | Nem o dono da CAPA nem o responsável pela NC verificam a eficácia; auditor não audita o próprio processo |
| Manutenção | Solicitante pede (`MAN_SOLICITACOES`); manutenção executa (`MAN_ORDENS`) | Planejador aprova; conclusão com teste funcional e inspeção final | OS não conclui sem teste e inspeção |
| Projetos | Equipe aponta horas e despesas; gerente pede mudança e encerramento | Outro aprova (`PRJ_* / aprovar`); aceite técnico por outro | Quem lançou não aprova; o responsável pela entrega não faz o próprio aceite técnico; encerramento aprovado por outro usuário |

### Pessoas (RH)

| Módulo | Registra | Aprova/confere | Não pode |
|---|---|---|---|
| Folha | Analista de folha calcula (`RH_FOLHA / calcular`) | Coordenação fecha (`fechar`) e reabre (`reabrir`) | — |
| Movimentações (promoção, transferência, salário) | RH ou gestor solicita (`RH_MOVIMENTACOES / incluir`) | Outro aprova (`aprovar`) e executa | O aprovador é diferente do solicitante; funcionário desligado não é movimentado |
| Ponto e banco de horas | Colaborador pede ajuste | Gestor aprova (`RH_PONTO / aprovar`) | O colaborador não aprova o próprio ponto |
| Vagas e recrutamento | Gestor requisita a vaga (`RH_VAGAS`) | Outro aprova | Quem requisitou não aprova |
| Portal do colaborador | Colaborador solicita | RH atende | O colaborador não atende a própria solicitação |
| Avaliação de desempenho | RH abre o ciclo; colaborador se autoavalia | Gestor designado avalia e dá devolutiva; colaborador dá ciência | Colaborador não é avaliador da própria avaliação; só ele se autoavalia e dá ciência |
| PDI e competências | Colaborador propõe; RH gera em lote; gestor completa | Gestor da área (organograma) revisa e pactua; avaliador independente confirma o nível | Veja a seção 3 |
| Carreira e onboarding | Colaborador manifesta interesse; RH monta o plano de integração | RH ou gestor avalia mobilidade; responsável conclui os itens | O colaborador não avalia a própria mobilidade; item crítico do onboarding não é dispensado |
| SST: dados médicos | Medicina do trabalho | — | CID e diagnóstico só para quem tem `RH_SST_MEDICO` |

### Expansão, marketing e inteligência

| Módulo | Registra | Aprova/confere | Não pode |
|---|---|---|---|
| Marketing, showroom, PLM, PMO, inovação, BPM, TI | Operador registra e executa (perfil "Expansão — operador") | Gestor aprova (perfil "Expansão — gestor") | Quem criou a peça, o briefing, a ECO ou a proposta não aprova; o responsável pelo piloto não o autoriza; só o dono do processo declara a estabilização |
| IJP Intelligence | Áreas registram compromissos, riscos e promessas | Promessa de entrega aprovada (`INT_PROMESSAS / aprovar`) | Quem redigiu a regra do configurador não a publica |
| BI e relatórios | Analista cria relatórios e dashboards | — | Só o autor altera ou exclui; só os destinatários veem o relatório compartilhado |

## 7. Perfis sugeridos para a diretoria

Para produção, a sugestão é criar, em Segurança → Perfis, um perfil por diretoria com
**consultar e aprovar** e sem **incluir** nas operações do dia a dia: assim o diretor decide sem ser também quem
lança.

| Perfil | Sistema | Recursos e ações principais |
|---|---|---|
| Diretoria de RH | RH | `RH_PDI` (consultar, pactuar, cancelar, ver_todos), `RH_MOVIMENTACOES` (consultar, aprovar), `RH_VAGAS` (consultar, aprovar), `RH_FOLHA` (consultar, fechar, reabrir), `RH_APURACAO` (consultar, aprovar), `RH_CICLO_DESEMPENHO` (consultar, ver_todos), `RH_PESSOAS360` (consultar) |
| Diretoria financeira | Financeiro | `FIN_TITULOS` (consultar, aprovar), `FIN_APROVACOES` (consultar, aprovar), `BAN_PAGAMENTOS` (consultar, aprovar), `TES_FECHAMENTO` (consultar, reabrir), `CAD_CREDITO` (consultar, aprovar), `CTL_ORCAMENTO` e `CTL_CAPEX` (consultar, aprovar) |
| Diretoria de operações | Compras e Estoque | `CMP_COTACOES` e `MOV_COMPRA` (consultar, aprovar), `EST_AJUSTES` e `EST_VALORIZACAO` (consultar, aprovar), `PAT_*` (consultar, aprovar) |
| Diretoria geral | Corporativo | `CORP_MUDANCA_ORG` (consultar, aprovar), `CORP_POLITICAS` (consultar, aprovar), `WKF_TAREFAS` (consultar, aprovar) e consulta aos demais |

Na homologação já existem usuários prontos nos quatro níveis de cada módulo (analista, gestor, gerente e
diretor), descritos no [guia de implantação](guia-implantacao-homologacao.md). Os perfis deles (`NIV_ANALISTA`,
`NIV_GESTOR`, `NIV_GERENTE`, `NIV_DIRETOR` em cada sistema) servem de ponto de partida para os perfis reais.

Recomendação para quem é administrador e também diretor: usar **dois usuários**. A conta de administrador fica
para configurar o sistema; a conta pessoal (com os perfis de diretoria e vinculada ao funcionário) é a do dia a
dia, das aprovações e do próprio PDI. Assim a trilha de auditoria mostra quem decidiu cada coisa, e o seu PDI
segue o mesmo caminho do PDI de todo mundo.
