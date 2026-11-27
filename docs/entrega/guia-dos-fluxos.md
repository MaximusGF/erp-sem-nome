# Guia dos fluxos — ERP IJP

Este guia explica, setor por setor, **como cada fluxo do sistema funciona de ponta a ponta**, como você deve operar e como o sistema vai reagir. Ele complementa o [manual do usuário](manual-usuario.md) (que segue o menu), o [Quem faz o quê](quem-faz-o-que.md) (quem registra, quem aprova) e os [guias rápidos por perfil](guias-rapidos.md). Os caminhos citados (por exemplo, "Compras → Requisição e cotação → Requisições de compra") são os do menu lateral.

**Aviso de honestidade:** onde um passo ainda é manual ou ainda não está ligado a outro setor, o guia diz isso em "O que o sistema faz sozinho" ou "O que acontece depois". Os nomes dos botões podem variar um pouco na tela; o que vale é a ação descrita (criar, enviar, aprovar, devolver, concluir).

---

## Índice

1. [Diagrama do fluxo principal](#diagrama-do-fluxo-principal)
2. [Regras que valem para todos os fluxos](#regras-que-valem-para-todos-os-fluxos)
3. [Capítulo 1 — Venda de ponta a ponta](#capítulo-1--venda-de-ponta-a-ponta)
4. [Capítulo 2 — Engenharia e projetos](#capítulo-2--engenharia-e-projetos)
5. [Capítulo 3 — Compra](#capítulo-3--compra)
6. [Capítulo 4 — Estoque](#capítulo-4--estoque)
7. [Capítulo 5 — Logística e entrega ao cliente](#capítulo-5--logística-e-entrega-ao-cliente)
8. [Capítulo 6 — Produção](#capítulo-6--produção)
9. [Capítulo 7 — Serviços, instalação e assistência técnica](#capítulo-7--serviços-instalação-e-assistência-técnica)
10. [Capítulo 8 — Qualidade](#capítulo-8--qualidade)
11. [Capítulo 9 — Financeiro](#capítulo-9--financeiro)
12. [Capítulo 10 — Fiscal](#capítulo-10--fiscal)
13. [Capítulo 11 — Contabilidade](#capítulo-11--contabilidade)
14. [Capítulo 12 — Pessoas](#capítulo-12--pessoas)
15. [Capítulo 13 — Meu espaço](#capítulo-13--meu-espaço)
16. [Capítulo 14 — Patrimônio e manutenção](#capítulo-14--patrimônio-e-manutenção)
17. [Capítulo 15 — Contratos e jurídico](#capítulo-15--contratos-e-jurídico)
18. [Capítulo 16 — Portais do cliente e do fornecedor](#capítulo-16--portais-do-cliente-e-do-fornecedor)
19. [Situações comuns e como resolver](#situações-comuns-e-como-resolver)
20. [Onde pedir ajuda](#onde-pedir-ajuda)

---

## Diagrama do fluxo principal

```mermaid
flowchart LR
  subgraph VENDA["Venda"]
    A[Atendimento / showroom] --> B[Lead]
    B --> C[Oportunidade]
    C --> D[Orçamento + desconto na alçada]
    D --> E[Formalização por marca]
    E --> F[Pedido de venda]
    F --> G{Crédito aprovado?}
  end
  subgraph ENG["Engenharia (marcas planejadas / sob medida)"]
    E --> M[Ambientes e medição]
    M --> R[Revisão técnica]
    R --> L[Liberação para fábrica / fornecedor]
  end
  subgraph SUP["Suprimentos"]
    L --> RQ[Requisição de compra]
    RQ --> AP[Aprovação por alçada]
    AP --> CT[Cotação / RFQ]
    CT --> OC[Ordem de compra]
    OC --> RC[Recebimento e conferência]
    RC --> NE[Nota de entrada]
    NE --> TP[Título a pagar]
  end
  subgraph PROD["Produção"]
    L --> OP[Ordem de produção]
    OP --> PA[Produto acabado]
  end
  RC --> EST[Estoque: endereçar, reservar]
  PA --> EST
  G -- sim --> SEP[Separação e expedição]
  EST --> SEP
  SEP --> NFE[NF-e]
  NFE --> TR[Título a receber]
  NFE --> LOG[Logística e entrega]
  LOG --> INST[Instalação / serviço em campo]
  INST --> ACE[Aceite do cliente]
  ACE --> GAR[Garantia e pós-venda]
  TR --> FIN[Financeiro: baixa, conciliação, caixa]
  TP --> FIN
  NFE --> FIS[Fiscal: apuração]
  FIN --> CON[Contabilidade: lançamentos e fechamento]
  FIS --> CON
  subgraph PAR["Trilhas paralelas"]
    QUA[Qualidade: inspeção, NC, CAPA]
    PES[Pessoas: ponto, folha, PDI]
    PAT[Patrimônio e manutenção]
    CTR[Contratos e jurídico]
    ESP[Meu espaço: tarefas e aprovações]
    POR[Portais: cliente e fornecedor]
  end
  RC -.-> QUA
  OP -.-> QUA
  INST -.-> QUA
  GAR -.-> QUA
```

Como ler: a linha de cima é a venda; ela alimenta a engenharia, a compra e a produção; tudo chega ao estoque, sai por separação e expedição com **NF-e**, vira entrega e instalação, e termina em **dinheiro recebido** e **contabilidade fechada**. As trilhas paralelas (qualidade, pessoas, patrimônio, contratos, Meu espaço, portais) atravessam o fluxo principal.

---

## Regras que valem para todos os fluxos

- **Quem pede não aprova.** Vale para o administrador também. Se o botão "Aprovar" não aparece, provavelmente foi você quem criou o documento.
- **Nada some.** Registro que já produziu efeito é cancelado, estornado ou inativado, nunca apagado. O histórico fica.
- **Mudou depois de aprovado, vira nova versão.** Contrato vira aditivo; política, regra e ordem de compra confirmada têm nova versão; orçamento enviado só muda em nova versão.
- **Período fechado não aceita lançamento.** Ou você lança na competência aberta ou a contabilidade reabre o período, com motivo.
- **Cada empresa e filial vê só o que é seu.** Confira a empresa e a filial na barra superior antes de lançar.
- **Mensagem vermelha é regra de negócio, não defeito.** Leia o texto: ele diz o que falta.
- **"Foi alterado por outra pessoa":** recarregue a tela (F5) e refaça a ação.
- **Os setores não mexem nos dados uns dos outros sozinhos.** O sistema publica um aviso (evento) e o setor receptor decide. Em vários fluxos esse aviso ainda não vira tarefa automática; o capítulo diz quando.
- **Prazo de tarefa conta dias úteis;** tarefa vencida sobe para o nível seguinte da alçada.

---

## Capítulo 1 — Venda de ponta a ponta

**Para que serve.** Levar o cliente do primeiro contato (showroom, indicação, arquiteto) até o pedido faturado, passando por desconto controlado, contrato por marca e análise de crédito.

**Quem participa.**
- **Vendedor/consultor:** registra lead, oportunidade, orçamento, dossiê, formalização e pedido.
- **Aprovador de desconto (alçada):** aprova orçamento com desconto acima do livre.
- **Comercial/financeiro (crédito):** quem tem a ação de aprovar crédito decide limite e exceções; quem pediu o aumento não aprova.
- **Faturamento/fiscal:** emite a NF-e.
- **Não pode:** o vendedor não aprova o próprio desconto acima da alçada; ninguém sobe o limite de crédito editando o cadastro.

**Antes de começar.** Cliente cadastrado (Cadastros → Clientes e fornecedores); tabela de preço vigente e política de descontos (Comercial e vendas → Preço e margem); marcas e seus fluxos (Comercial e vendas → Comercial IJP → Marcas e fluxos); condições de pagamento; limite de crédito do cliente; consentimento do contato quando o lead vem de campanha.

**Passo a passo.**
1. **Atendimento/showroom:** registre a visita em Marketing, showroom e inovação → Operação de showroom → Atendimento consultivo (e amostras emprestadas em Empréstimo de amostras, sempre com responsável).
2. **Lead:** Comercial e vendas → Funil e carteira → Leads → novo lead. Exige e-mail ou telefone. Registre as atividades; **qualifique** (exige um contato realizado e interesse ou valor) e **converta** em oportunidade.
3. **Oportunidade:** Funil e carteira → Oportunidades (kanban). Arraste entre os estágios (Prospecção … Negociação). Para marcar **Ganha** é preciso cumprir os requisitos que a tela mostrar.
4. **Orçamento:** Funil e carteira → Orçamentos de venda. O preço vem da tabela. O desconto é avaliado pela política: dentro do livre, o orçamento já fica pronto para enviar; acima do livre, vai para **aprovação na alçada**; acima do máximo, é recusado.
5. **Prazo prometido:** antes de dar data ao cliente, use a Promessa ATP/CTP (Administração do sistema → Integrações e importação → IJP Intelligence). Só vale data calculada nas últimas 24 horas. Produto configurável (persiana, módulo): Configurador multimarcas.
6. **Dossiê e formalização por marca:** Comercial e vendas → Comercial IJP → Dossiês de projeto e Formalização de vendas. O cliente tem **um dossiê**, e cada marca tem **uma formalização** própria (itens por ambiente, preços, custo, margem), seguindo o fluxo da marca. Redija, confira, aprove a margem e envie. Item sem custo impede aprovar a margem.
7. **Liberação:** a formalização só é liberada para fábrica/fornecedor quando todas as condições da marca estão cumpridas (ver o capítulo 2).
8. **Pedido de venda:** Comercial e vendas → Pedido, faturamento e entrega → Pedidos e notas de venda. O pedido valida preço, desconto do vendedor, impostos e **crédito**.
9. **Crédito:** se o pedido ultrapassa o limite, tem bloqueio ou vencido, o sistema recusa. Peça aumento ou exceção em Cadastros → Clientes e fornecedores → Crédito — limites e exceções; outra pessoa aprova. A exceção vale **uma vez**, com valor e validade.
10. **Reserva e separação:** Reserva e disponibilidade (reserva de até 30 dias, até 2 prorrogações) e Separação de vendas (capítulo 4).
11. **Faturamento:** Pedidos e notas de venda (ou Faturamento agrupado, para vários pedidos do mesmo cliente, condição, tipo, local e frete). A NF-e segue o capítulo 10.

**O que o sistema faz sozinho.**
- Calcula preço pela tabela, margem e comissão; avalia o desconto e roteia para a alçada.
- Recusa lead duplicado (mesmo e-mail/documento em lead aberto).
- Reserva expira sozinha ao vencer o prazo.
- Gera o **título a receber** na emissão da nota; a comissão do vendedor é apurada pelas notas, menos devoluções; nota cancelada estorna.
- Registra o histórico (eventos) de cada formalização.

**Quando o sistema recusa e o que fazer.**
- *Desconto acima do máximo da política:* reduza o desconto ou peça revisão da política a quem a mantém.
- *Em aprovação (alçada):* aguarde o aprovador (Meu espaço → Central de tarefas dele); você não aprova o seu.
- *Crédito recusado (limite, vencido, bloqueio):* regularize os títulos vencidos ou peça exceção/aumento ao crédito.
- *Quantidade maior que o disponível:* reduza a reserva ou espere a compra/produção.
- *Formalização enviada:* só muda por aditivo.
- *Item sem custo:* peça a Cadastros/Compras que informe o custo.
- *Pedido fora da situação certa para faturar:* confira se foi aprovado e separado/conferido.

**O que acontece depois.** Engenharia (medição e revisão técnica, nas marcas que exigem), Compras/Produção (liberação), Estoque (separação), Fiscal (NF-e) e Logística (entrega). **Atenção:** contrato assinado **não** vira pedido à fábrica sozinho; a liberação é um passo seu.

**Como saber que terminou.** Pedido faturado com NF-e autorizada, título a receber gerado, entrega registrada e (se houver serviço) aceite do cliente.

**Pontos ainda manuais.** Lead qualificado em campanha e atendimento do showroom **ainda não viram registro real no CRM automaticamente**: o consultor cria o lead/oportunidade. A ação "Criar oportunidade no CRM" da amostra só muda a situação e avisa; não cria a oportunidade.

---

## Capítulo 2 — Engenharia e projetos

**Para que serve.** Garantir que o ambiente do cliente seja medido, projetado e revisado antes de ir para a fábrica ou o fornecedor, e acompanhar a obra.

**Quem participa.**
- **Consultor:** cuida do contrato do projeto do cliente.
- **Líder/conferente:** confere a agenda e as medições.
- **Projetista:** desenvolve o projeto técnico.
- **Gerência de engenharia:** aprova, libera e decide exceções; só ela cancela.
- **Não pode:** quem desenhou não confere a própria revisão; contrato de outro consultor não é alterado por você; o responsável pela entrega não faz o próprio aceite técnico.

**Antes de começar.** Formalização da marca enviada, contrato assinado, caderno de vendas e folhas de medição (documentos exigidos para pedir visita), ambientes cadastrados.

**Passo a passo.**
1. **Caso aberto:** ao formalizar, o caso de engenharia abre sozinho. Projetos e obras → Engenharia Bontempo → Início da engenharia.
2. **Ambientes:** Contratos e ambientes. Cadastre os ambientes do contrato.
3. **Solicitação de vistoria/medição:** Agenda de vistorias e medições. Pode ser vistoria (opcional) ou medição direta.
4. **Conferência e agenda:** o líder confirma data, horário e conferente em Conferência (painel do líder). Capacidade: 2 medições por conferente por dia.
5. **Execução:** em Minhas visitas, preencha o checklist técnico, as **medidas em milímetros**, o arquivo de medidas, fotos, tipo de acesso ao imóvel (pavimento, elevador, escada) e pendências.
6. **Resultado da visita:** conforme na vistoria libera o ambiente para medição; conforme na medição aprova tecnicamente; pendente impeditivo exige nova medição.
7. **Desenvolvimento e revisão técnica:** Desenvolvimento técnico e revisões. A revisão enviada fica **congelada e presa ao arquivo (hash)**.
8. **Aprovação da gerência:** Aprovações da gerência.
9. **Liberação:** só libera revisão aprovada e igual ao arquivo aprovado. Alterou o documento depois da aprovação? Precisa de nova aprovação.
10. **Alterações de projeto e desvios:** registre em Alterações de projeto e Desvios de processo; divergência que exija contrato complementar trava a liberação até existir o aditivo.
11. **Obra:** Projetos e obras → Planejamento (cadastro, EAP, cronograma, linha de base, alocação), Execução e custos (horas, despesas, consumo de material, medição) e Entrega e encerramento (entregáveis com versão e aceite técnico, encerramento aprovado por outra pessoa).

**O que o sistema faz sozinho.** Abre o caso na formalização; bloqueia ambiente "não apto"; mantém as medidas em mm; compara o arquivo com o hash aprovado; publica o aviso de revisão liberada.

**Quando o sistema recusa e o que fazer.**
- *Pedido de visita sem documentos:* anexe contrato assinado, caderno de vendas e folhas de medição.
- *Ambiente protegido (visita ativa, medição aprovada):* só valor, previsão e poucos campos mudam; peça alteração de projeto.
- *Medição sem arquivo, foto ou acesso informado:* complete.
- *Liberar revisão alterada:* peça nova verificação e aprovação.
- *Alocação em projeto:* hoje o sistema **não confere** se a pessoa cumpre o requisito de competência aberto; confira em Projetos e obras → Execução e custos → Competências da equipe (elegibilidade).

**O que acontece depois.** Liberação para Compras/Produção (capítulos 3 e 6) e para Serviços/Logística (capítulos 5 e 7). **Ainda manual:** o aviso de "revisão liberada" **não cria sozinho** uma OS, agenda ou tarefa de logística; o planejador precisa abrir.

**Como saber que terminou.** Todas as revisões dos ambientes aprovadas e liberadas, entregáveis aceitos e projeto encerrado.

---

## Capítulo 3 — Compra

**Para que serve.** Comprar o que falta, com aprovação, melhor proposta, fornecedor apto e controle do que foi recebido e pago.

**Quem participa.**
- **Solicitante:** cria a requisição.
- **Aprovador da alçada** (inclusive o chefe da área no organograma): aprova.
- **Comprador:** tria, cota, adjudica e emite a OC.
- **Recebimento/almoxarife:** confere a mercadoria.
- **Fiscal:** lança a nota.
- **Financeiro:** paga.
- **Fornecedor:** confirma pedido e contesta pelo portal.
- **Não pode:** o solicitante não aprova a própria requisição; quem conferiu o recebimento não aceita a própria divergência; quem solicitou a devolução ao fornecedor não a autoriza.

**Antes de começar.** Fornecedor homologado e sem bloqueio; categorias de compra e alçadas (Compras → Fornecedores e resultados → Categorias de compra / Alçadas de aprovação); produto x fornecedor; condição de pagamento.

**Passo a passo.**
1. **Requisição:** Compras → Requisição e cotação → Requisições de compra. Envie para aprovação.
2. **Aprovação por alçada:** o aprovador decide em Meu espaço → Central de tarefas (aprovar, devolver com comentário ou rejeitar).
3. **Triagem:** Triagem e validação. Atenda pelo estoque o que houver e **consolide** requisições da mesma categoria (só unidades compatíveis ou com conversão).
4. **RFQ:** Solicitação de cotação (RFQ). Convide ao menos o mínimo de fornecedores da categoria. Fornecedor bloqueado não entra sem exceção aprovada.
5. **Propostas e mapa comparativo:** Propostas recebidas e Mapa comparativo. Registre a **avaliação técnica** de cada proposta: proposta "não conforme" não pontua nem pode ser escolhida, mesmo sendo a mais barata. Envelope fechado oculta preços até a abertura autorizada.
6. **Negociação e adjudicação:** Negociação e rodadas; adjudique com justificativa. Aprovação da compra, se exigida pela alçada.
7. **Ordem de compra:** Compras → Pedido e recebimento → Pedidos e notas de compra. Emergência: Compras emergenciais.
8. **Acompanhamento:** Acompanhamento de OCs (atrasadas em destaque). Depois que o fornecedor confirma, só dá para reduzir quantidade/preço ou mudar data, com motivo; aumento exige novo pedido ou aditivo (Versões e revisão de OC).
9. **Recebimento e conferência:** Conferência de recebimento (e Estoque e logística → Movimentação → Entrada de materiais). A conferência é **cega**: quem conta não vê a quantidade esperada.
10. **Divergências e não conformidade:** Gestão de divergências; Não conformidade de fornecimento (avaria, falta, qualidade); Devolução ao fornecedor.
11. **Nota de entrada:** Notas do fornecedor (três vias) ou Importar XML de NF-e. O sistema compara **OC x nota x físico**.
12. **Título a pagar:** gerado a partir da nota; segue o capítulo 9.

**O que o sistema faz sozinho.** Roteia a aprovação pela alçada; soma consolidações com conversão; checa fornecedor ativo/apto; guarda as versões da OC; compara três vias; gera o título; avisa mudanças de previsão do fornecedor (`supplier_eta_changed`).

**Quando o sistema recusa e o que fazer.**
- *Fornecedor bloqueado:* peça **exceção** em Compras → Desenvolvimento de fornecedores (motivo de 20+ caracteres, validade e número de usos); outra pessoa aprova.
- *RFQ com menos fornecedores que o mínimo:* convide mais.
- *Escolher proposta não conforme:* escolha outra ou peça nova proposta.
- *Aumento em OC confirmada:* emita novo pedido ou aditivo.
- *Divergência de três vias:* decide quem tem a ação de decidir e que não conferiu.
- *Aprovador é o próprio solicitante:* encaminhe a outro aprovador.

**O que acontece depois.** Mercadoria vai para o Estoque (capítulo 4) ou, se houver problema, para a Qualidade (capítulo 8); a nota segue para Fiscal e o título para o Financeiro.

**Como saber que terminou.** OC recebida totalmente, nota lançada sem divergência pendente e título a pagar gerado.

**Pontos ainda manuais.** Atraso do fornecedor **não altera sozinho o prazo prometido ao cliente** e ainda não avisa automaticamente Comercial/Projetos (só publica o aviso); avise você mesmo o consultor. Não há leitura de código de barras por volume nem aviso automático à área que pediu o material quando ele chega. A reavaliação periódica do fornecedor não é agendada: faça-a em Avaliação de fornecedores.

---

## Capítulo 4 — Estoque

**Para que serve.** Saber o que existe, onde está e o que já está comprometido, e movimentar com conferência.

**Quem participa.**
- **Almoxarife:** confere entrada, endereça, separa, conta o inventário.
- **Outro usuário:** aprova ajustes, transferências e requisições.
- **Conferente de separação:** diferente do separador.
- **Qualidade:** libera ou rejeita devoluções e quarentena.
- **Não pode:** quem conferiu não aceita a própria divergência; quem separou não confere; quem pediu o ajuste não o aprova.

**Antes de começar.** Locais de estoque e endereços (Estoque e logística → Armazém (WMS) → Locais de estoque / Endereçamento); parâmetros do estoque; produtos e unidades; contas contábeis (sem a conta, o estoque movimenta mas não contabiliza).

**Passo a passo.**
1. **Entrada:** Movimentação → Entrada de materiais, conferindo às cegas. Armazém → Qualidade de recebimento, quando há inspeção.
2. **Endereçamento:** Armazém → Endereçamento. O sistema sugere o endereço. O que não está em endereço aparece como "não endereçado".
3. **Consulta:** Consultas → Saldos (físico, reservado, bloqueado, disponível), Kardex, Lotes e rastreabilidade.
4. **Reserva:** Movimentação → Reservas (e Comercial → Reserva e disponibilidade). Reserva vence sozinha.
5. **Transferência e ajuste:** Movimentação → Ajustes e transferências / Transferência entre filiais. Outra pessoa aprova.
6. **Requisição de consumo:** Movimentação → Requisição de consumo.
7. **Inventário:** Inventário e reposição → Inventário: abra a contagem, conte, reconte divergências, depois Ajuste de inventário (aprovado por outra pessoa). A mesma contagem não gera dois ajustes.
8. **Separação (picking):** Armazém → Separação (picking) (ou Comercial → Separação de vendas). Uma separação ativa por pedido; separado não passa do pedido nem do disponível no local; quantidade menor exige divergência.
9. **Conferência e expedição:** outro usuário confere; depois Packing e expedição. Separar **não** é expedir.
10. **Devolução de venda:** volta **retida** na Inspeção de retorno (Produção e qualidade → Qualidade); a qualidade libera (volta a ser vendável) ou rejeita (descarte, com laudo).

**O que o sistema faz sozinho.** Calcula disponível = físico − reservado − bloqueado; bloqueia quarentena, lote vencido e endereço bloqueado; sugere endereço; baixa por expedição → validade (FEFO) → não endereçado; encerra reservas vencidas; lança a movimentação contábil quando há conta.

**Quando o sistema recusa e o que fazer.**
- *"Estoque reservado":* o saldo está comprometido com outro documento; escolha outro lote/local ou cancele a reserva.
- *Quarentena não sai por transferência:* peça a liberação pela inspeção.
- *Conferente igual ao separador:* chame outra pessoa.
- *Ajuste:* só com aprovação de outro usuário.
- *Reserva acima do disponível:* reduza a quantidade.

**O que acontece depois.** Mercadoria expedida segue para a NF-e e a entrega (capítulos 10 e 5); saldo e custo seguem para a Contabilidade.

**Como saber que terminou.** Entrada: saldo disponível visível no endereço. Venda: separação conferida e expedida. Inventário: ajuste aprovado e contagem encerrada.

---

## Capítulo 5 — Logística e entrega ao cliente

**Para que serve.** Levar a mercadoria até o cliente (ou a obra) com frete, rota, prova de entrega e tratamento de ocorrências.

**Quem participa.**
- **Logística:** planeja e lança transportes.
- **Aprovador de frete:** decide fretes com divergência acima da tolerância (quem lançou não aprova).
- **Motorista/transportadora:** executa.
- **Comercial:** acompanha.

**Antes de começar.** Transportadoras, rotas e tabelas de frete (Estoque e logística → Logística e transporte → Transportadoras, rotas e trânsito); veículos com capacidade; mercadoria expedida.

**Passo a passo.**
1. **Frete:** Contratação de frete (cote; sem tabela vigente, só cotação manual).
2. **Ordem de transporte:** Ordens de transporte. Peso e volume não passam da capacidade do veículo.
3. **Roteiro e carga:** Roteirização, Romaneio de carga, Consolidação de cargas, Containers (importação).
4. **Despacho e rastreamento:** Rastreamento de cargas: eventos em ordem cronológica, sem data futura.
5. **Ocorrências:** Ocorrências de transporte (só para ordem despachada; avaria exige foto). Impacto em horas empurra a previsão.
6. **Entrega e prova:** Comprovantes de entrega. Entrega parcial informa a quantidade por item. **Não fecha** entrega com volume sem prova, a menos que haja ocorrência.
7. **Custos:** Fretes e custos; indicadores em Indicadores de entrega.

**O que o sistema faz sozinho.** Refaz cotações por tabela vigente na data de coleta; valida capacidade; empurra previsão pela ocorrência; calcula entregue/aceito/recusado.

**Quando o sistema recusa e o que fazer.**
- *Cancelar ordem já em trânsito:* só ordem aberta cancela; registre ocorrência.
- *Evento de rastreio com data futura:* corrija a data.
- *Frete divergente acima da tolerância:* outro aprovador decide.
- *Fechar sem prova de volume:* anexe a prova ou registre ocorrência.

**O que acontece depois.** Instalação e aceite (capítulo 7), quando há serviço; cobrança e recebimento (capítulo 9).

**Como saber que terminou.** Ordem de transporte entregue, todos os volumes com prova ou ocorrência, frete conferido.

**Ponto ainda manual.** O aviso de prova de entrega ao Comercial **ainda não é publicado**; o consultor precisa consultar a tela.

---

## Capítulo 6 — Produção

**Para que serve.** Fabricar o que foi vendido ou planejado, apontando consumo e produção, e entregar o produto acabado ao estoque.

**Quem participa.**
- **PCP:** planeja (MPS/MRP) e firma a ordem.
- **Produção:** aponta.
- **Aprovador diferente:** aprova retrabalho e custos.
- **Qualidade:** inspeção em processo.
- **Não pode:** o aprovador do retrabalho é outro usuário.

**Antes de começar.** Ficha técnica (BOM) vigente, roteiro de fabricação, centros de trabalho, parâmetros (Produção e qualidade → Engenharia e planejamento).

**Passo a passo.**
1. **Planejar:** Plano mestre (MPS) e Planejamento de materiais (MRP). Firmar recusa carga acima da capacidade do gargalo (que considera feriados e manutenção planejada).
2. **Criar a ordem:** Produção e qualidade → Chão de fábrica e custos → Ordem de produção. Ela **copia a ficha vigente**; mudança posterior de ficha não altera ordem em andamento.
3. **Liberar:** reserva os componentes no estoque (parcial reserva só o disponível).
4. **Requisitar materiais:** Requisição de materiais.
5. **Apontar:** Apontamento de produção (horas, boa, refugo com justificativa, consumo real). Não passa da quantidade da operação anterior. Paradas e perdas em Paradas e perdas.
6. **Inspecionar:** Inspeção em processo; retrabalho em Reprocessamento e retrabalho (aprovado por outro).
7. **Entrada do produto acabado:** Produto acabado e entrada.
8. **Custeio e encerramento:** Custeio industrial; Encerramento da OP (exige resultado em todas as etapas e inspeção final, se marcada).

**O que o sistema faz sozinho.** Copia a ficha, reserva componentes, calcula horas líquidas, rateia custo adicional (última linha recebe o arredondamento), lança o estoque e, havendo conta, a contabilidade; estorno devolve o estoque pelo mesmo custo.

**Quando o sistema recusa e o que fazer.**
- *Carga acima da capacidade:* mova semanas ou aumente capacidade.
- *Cancelar OP com consumo/apontamento:* só se estornar antes.
- *Apontar mais que a operação anterior:* corrija o apontamento anterior.
- *Encerrar sem inspeção final ou etapa sem resultado:* complete.
- *Reabrir:* estorna a variação e a OP volta a concluída/em processo (a reserva liberada não é refeita).

**O que acontece depois.** Produto acabado no estoque (capítulo 4), venda e entrega.

**Como saber que terminou.** OP encerrada, produto acabado com entrada no estoque, custo apurado.

**Pontos ainda manuais.** O sistema **não publica "ordem concluída"** nem liga a OP a um projeto para avisar a Engenharia/Projetos; avise manualmente. A ECO (mudança de engenharia) da expansão **não cria nova versão da ficha** nem avisa as OPs afetadas; o PCP precisa conferir.

---

## Capítulo 7 — Serviços, instalação e assistência técnica

**Para que serve.** Atender chamados, executar instalação e assistência em campo, obter o aceite do cliente e controlar a garantia.

**Quem participa.**
- **Atendimento/pós-venda:** abre e fecha o chamado, valida o serviço.
- **Planejador:** agenda técnicos.
- **Técnico:** executa.
- **Cliente:** aceita.
- **Não pode:** o técnico não valida o próprio serviço; o técnico conclui a execução, mas quem fecha o chamado é o pós-venda.

**Antes de começar.** Catálogo de serviços, técnicos e agenda, SLAs, garantias vigentes (Serviços e contratos → Ordens de serviço → Catálogo de serviços / Garantias).

**Passo a passo.**
1. **Chamado:** Serviços e contratos → Atendimento → Chamados (kanban), ou pelo Portal de atendimento do cliente.
2. **Triagem e SLA:** Triagem técnica; SLA e escalonamento.
3. **Orçamento de serviço** (se não for garantia): Ordens de serviço → Orçamentos de serviço.
4. **OS e agenda:** Ordens de serviço; Agenda de técnicos.
5. **Visita:** Serviço em campo e aceite do cliente. O técnico registra chegada, procedimentos, checklist, pausas (com motivo) e saída.
6. **Concluir a execução:** não encerra o chamado; pede a validação do pós-venda.
7. **Validação:** o pós-venda valida. Se reprovar, a OS volta a agendada para nova ida; a execução anterior fica registrada.
8. **Aceite do cliente:** só depois da validação, com responsável, documento, data, assinatura e checklist (item reprovado exige foto). Pode ser aceito ou aceito com ressalva (gera pendência).
9. **Faturamento do serviço:** Faturamento de serviços.
10. **Garantia:** Garantias e Comercial e vendas → Pós-venda e comissões → Pós-venda e garantia.

**O que o sistema faz sozinho.** Calcula SLA; bloqueia concluir com a OS pausada; guarda assinatura com impressão digital (SHA-256); abre pendência no aceite com ressalva; publica aviso de serviço concluído e aceito.

**Quando o sistema recusa e o que fazer.**
- *Concluir a OS com não conformidade crítica aberta do cliente:* trate a NC (capítulo 8) antes.
- *Concluir pausada:* retome ou registre motivo.
- *Aceite antes da validação:* aguarde o pós-venda.
- *Item reprovado sem foto:* anexe a foto.

**O que acontece depois.** Faturamento do serviço, garantia aberta e, se houve defeito, Qualidade (capítulo 8).

**Como saber que terminou.** Chamado fechado pelo pós-venda, aceite do cliente registrado, garantia vigente.

**Pontos ainda manuais.** Chamados repetidos do mesmo cliente/produto **não são agrupados** nem abrem NC/CAPA sozinhos; o pós-venda deve perceber a reincidência e abrir a NC. A revisão técnica liberada **não cria a OS** (capítulo 2).

---

## Capítulo 8 — Qualidade

**Para que serve.** Impedir que produto ou serviço com problema chegue ao cliente e corrigir a causa, com prova de que a correção funcionou.

**Quem participa.**
- **Inspetor:** inspeciona.
- **Responsável pela NC e dono da CAPA:** tratam.
- **Verificador independente:** confirma a eficácia.
- **Auditor:** audita (não audita o próprio processo).
- **Não pode:** nem o dono da CAPA nem o responsável pela NC verificam a eficácia.

**Antes de começar.** Planos de controle e de inspeção versionados (Produção e qualidade → Qualidade → Plano de controle), fornecedores homologados.

**Passo a passo.**
1. **Inspecionar:** Inspeção de recebimento, Inspeção em estoque, Inspeção em processo (capítulo 6) ou Inspeção de retorno.
2. **Abrir a NC:** Qualidade → Não conformidades.
3. **Contenção:** Tratamento da NC → bloqueia **só os lotes afetados** (Quarentena e liberação).
4. **Causa:** investigue com evidência.
5. **CAPA:** Ação corretiva (CAPA) → plano aprovado e ações executadas.
6. **Eficácia:** Eficácia da CAPA. Só se verifica depois da última ação concluída, com amostra e período mínimos e **por outra pessoa**.
7. **Encerrar:** a NC só encerra com a eficácia confirmada. Ineficaz: reabre.
8. **Auditorias e certificações:** Auditorias internas; Certificações e calibrações.

**O que o sistema faz sozinho.** Bloqueia o lote em contenção, avisa o responsável da NC, guarda as fases (Registrada … Eficaz … Reaberta) e publica o aviso de NC detectada e CAPA eficaz.

**Quando o sistema recusa e o que fazer.**
- *Verificar eficácia com ação pendente:* conclua as ações.
- *Verificador igual ao responsável:* indique outra pessoa.
- *Amostra/período mínimo não cumprido:* aguarde.
- *Encerrar NC sem eficácia:* verifique antes.
- *Estoque bloqueado não sai:* a liberação é pela inspeção.

**O que acontece depois.** Lote liberado ou descartado, fornecedor penalizado/avaliado (Compras), correção na produção ou no serviço.

**Como saber que terminou.** NC em situação **Eficaz/encerrada**, lotes liberados ou baixados.

**Ponto ainda manual.** O setor causador **não recebe tarefa automática**; só o responsável da NC é avisado. Avise a área.

---

## Capítulo 9 — Financeiro

**Para que serve.** Controlar o que a empresa tem a pagar e a receber, o dinheiro em banco e a projeção de caixa.

**Quem participa.**
- **Financeiro:** inclui títulos, baixa, concilia, cobra.
- **Aprovador financeiro:** aprova estorno, acordo e baixa em lote.
- **Tesouraria:** monta lote de pagamento, fecha o dia.
- **Outro autorizador:** autoriza e transmite o lote.
- **Crédito:** aprova limites.
- **Não pode:** quem incluiu o título não o aprova; quem montou o lote não o autoriza (nem administrador); quem bloqueou um pagamento não o libera; título de outro módulo só muda na origem.

**Antes de começar.** Contas bancárias, naturezas, condições de pagamento, tipos de documento, canais com o banco (Caixa e bancos → Contas bancárias, Canais com o banco).

**Passo a passo.**
1. **Título:** vem sozinho das notas (compra e venda) ou é incluído em Financeiro → Contas a pagar e receber → Contas a pagar / Contas a receber.
2. **Cobrança:** Financeiro → Cobrança → Boletos, Recebimento Pix, Cartões e adquirentes, Régua de cobrança (Tesouraria), Cobrança e inadimplência.
3. **Baixa de recebimento:** Baixa com alocação (uma linha do banco não liquida dois títulos).
4. **Programar e pagar:** Caixa e bancos → Programação de pagamentos → Fábrica de pagamentos: monte o lote, envie para aprovação; **outra pessoa autoriza** e transmite; o lote aprovado **não muda** (confere a impressão digital).
5. **Retorno do banco:** Retornos e conciliação. Rejeitado: reprocesse com favorecido novo. Resultado desconhecido: **consulte**, não reenvie.
6. **Conciliação:** Conciliação bancária (OFX), vinculando as linhas do extrato aos títulos.
7. **Fluxo de caixa:** Caixa e bancos → Fluxo de caixa (projeção separada da posição do último extrato) e Tesouraria → Posição e fluxo projetado.
8. **Fechamento:** Tesouraria → Fechamento financeiro (diário e período).

**O que o sistema faz sozinho.** Gera títulos das notas; calcula atraso e aging; apura juros e índices; cancela o título quando a NF-e é cancelada e ele não tem baixa; exige conferir o hash do lote.

**Quando o sistema recusa e o que fazer.**
- *Título com pagamento bloqueado não baixa:* outra pessoa libera.
- *Lote alterado após aprovação:* monte e aprove um novo.
- *Fechar com conciliação pendente, movimento não compensado ou ordem com resultado desconhecido:* resolva as pendências.
- *Reabrir fechamento:* só com motivo e por quem não fechou.
- *Aumento de limite pelo cadastro:* use Crédito — limites e exceções.

**O que acontece depois.** Os lançamentos seguem para a Contabilidade (capítulo 11).

**Como saber que terminou.** Títulos baixados, extrato conciliado, retorno tratado, período financeiro fechado.

**Ponto de atenção.** Em timeout do banco o sistema **não tem um estado "indeterminado" formal**: consulte o banco antes de reenviar.

---

## Capítulo 10 — Fiscal

**Para que serve.** Emitir e guardar documentos fiscais, corrigir rejeições e apurar impostos e obrigações.

**Quem participa.**
- **Faturamento:** emite a NF-e.
- **Fiscal:** trata rejeições, escritura documentos recebidos, apura, publica regras e registra as obrigações.
- **Não pode:** NF-e só é transmitida na situação correta; regra vigente não é editada (nova versão); obrigação só é entregue com recibo.

**Antes de começar.** Certificado digital da filial (Fiscal → Documentos emitidos → Certificados digitais), tipo de movimento, regras de tributação publicadas, classificação fiscal dos produtos.

**Passo a passo.**
1. **Gerar:** a NF-e nasce do faturamento (capítulo 1), em Comercial e vendas → Pedidos e notas de venda.
2. **Prévia:** confira valores e tributos antes de emitir. Na devolução, a prévia sugere o CFOP.
3. **Transmitir:** Fiscal → Documentos emitidos → Monitor de NF-e → transmitir. Contingência: prazo legal de 24 horas.
4. **Rejeição:** Painel de rejeições da NF-e mostra o que falta; corrija a causa e transmita de novo.
5. **Cancelar:** no Monitor, no prazo legal; cancela também o título se ele não tem baixa.
6. **Carta de correção:** para erros que não alterem valor; NF-e autorizada **não é editada**.
7. **Complementar e inutilização:** NF-e complementar; Inutilização de numeração.
8. **Outros documentos:** NFC-e (PDV), NFS-e, CT-e, MDF-e, Devoluções fiscais, Remessas e retornos.
9. **Recebidos:** Fiscal → Documentos recebidos → Documentos recebidos (DF-e) e Entrada de XML.
10. **Apuração:** Apuração e obrigações → Apuração de impostos, Livros fiscais, DIFAL, Retenções, SPED e EFD-Reinf; **feche** a apuração do mês e registre a entrega com o **recibo** em Obrigações acessórias.
11. **Regras:** Regras e reforma tributária → Regras fiscais: escopo, testes e publicação. A regra só vale depois de testada e publicada.

**O que o sistema faz sozinho.** Assina com o certificado, calcula tributos, gera DANFE e título a receber, cancela título associado e guarda a versão anterior das regras.

**Importante:** neste ambiente o padrão é **SIMULADO** (assina e devolve a autorização localmente, sem enviar à SEFAZ). O envio real depende de a TI ligar o modo REAL.

**Quando o sistema recusa e o que fazer.**
- *Transmitir em situação errada:* confira o estado no Monitor.
- *Rejeitada:* corrija a causa; não retransmita antes.
- *Editar NF-e autorizada:* use carta de correção ou cancele.
- *Entrega sem recibo:* anexe o recibo.
- *Editar regra publicada:* crie nova versão.

**O que acontece depois.** Contabilidade (escrituração) e, se for venda, Logística/entrega.

**Como saber que terminou.** NF-e **autorizada**, DANFE disponível, apuração do mês fechada e obrigações com recibo.

---

## Capítulo 11 — Contabilidade

**Para que serve.** Registrar os fatos da empresa em partidas dobradas e fechar o mês com conciliações em dia.

**Quem participa.**
- **Contador:** lança, concilia, rateia, fecha.
- **Controladoria:** orçamento e rateios.
- **Não pode:** lançar em período fechado; ratear duas vezes o mesmo custo; lançar com débito diferente de crédito.

**Antes de começar.** Plano de contas, centros de custo, históricos, eventos de integração e contas parametrizadas (Contabilidade e controladoria → Plano de contas e integração).

**Passo a passo.**
1. **Lançamentos automáticos:** vêm dos módulos (estoque, notas, financeiro, folha, patrimônio) pelos Eventos de integração; confira em Lotes de contabilização.
2. **Lançamentos manuais:** Lançamentos e fechamento → Lançamentos (débito = crédito).
3. **Provisões e competência:** Provisões e competência.
4. **Conciliação contábil:** Conciliação contábil. Concilie as contas com auxiliar (clientes, fornecedores, estoque) ou justifique a diferença.
5. **Fechamento:** Fechamento contábil (assistido, com checklist). Pendências de outras áreas podem ser aceitas com motivo; **conciliação pendente não**.
6. **Relatórios:** Balancete, Razão, DRE, Balanço, DFC.
7. **Reabrir:** só com motivo; o refechamento registra o que foi lançado no intervalo.

**O que o sistema faz sozinho.** Recusa partida desequilibrada, lança de novo sem duplicar, mostra o checklist de fechamento e as diferenças entre razão e auxiliar.

**Quando o sistema recusa e o que fazer.**
- *"Período fechado":* lance na competência aberta ou peça reabertura com motivo.
- *Fechar com conciliação pendente:* concilie ou justifique.
- *Rateio duplicado:* o sistema recusa; revise o rateio existente.

**O que acontece depois.** Relatórios e obrigações (ECD), orçamento x realizado.

**Como saber que terminou.** Período **fechado**, balancete conferido e conciliações sem diferença.

---

## Capítulo 12 — Pessoas

**Para que serve.** Cuidar do ciclo do colaborador: entrada, jornada, férias, folha e desenvolvimento.

**Quem participa.**
- **Gestor:** requisita vaga, aprova ponto, conduz PDI e avaliação.
- **RH:** recruta, admite, trata ponto, calcula folha e gera PDIs.
- **Coordenação:** fecha e reabre a folha.
- **Colaborador:** pede ajuste de ponto, propõe o PDI, se autoavalia.
- **Avaliador independente:** confirma a proficiência.
- **Não pode:** quem pediu a vaga não a aprova; o colaborador não aprova o próprio ponto, não avalia o próprio PDI e não valida a própria competência; conta de administrador não tem PDI.

**Antes de começar.** Departamentos, cargos e remuneração, escalas e jornadas, feriados, eventos da folha e tabelas (Pessoas → Colaboradores / Jornada e ponto / Folha de pagamento); organograma com chefe por área; usuário vinculado ao funcionário (para Meu espaço e PDI).

**Passo a passo.**
1. **Vaga:** Pessoas → Recrutamento e admissão → Requisição de vaga. Aprovação: gestor, RH e (se não for substituição) diretoria.
2. **Seleção:** Recrutamento e seleção (currículo obrigatório para externo; CPF único por vaga).
3. **Admissão:** Admissão. Documento vencido bloqueia; CPF de ativo e readmissão em menos de 90 dias são recusados. O usuário nasce restrito à filial e troca a senha no primeiro acesso.
4. **Onboarding:** Pessoas, integração e SST → Onboarding (item crítico não é dispensado).
5. **Ponto:** Jornada e ponto → Ponto eletrônico (marcação bruta) e Tratamento de ponto. O colaborador pede **justificativa/ajuste**; o gestor aprova.
6. **Afastamentos e férias:** Afastamentos e licenças; Folha de pagamento → Férias.
7. **Folha:** Lançamentos do mês → Cálculo da folha → fechamento pela coordenação; também 13º, Rescisões, Benefícios e Eventos eSocial.
8. **Movimentações:** Colaboradores → Movimentações e histórico (promoção, transferência, salário); outro aprova.
9. **PDI:** o colaborador propõe em Meu espaço → Autoatendimento → Meu desenvolvimento (PDI), ou o RH gera em lote em Pessoas → Competências e PDI → PDI — planos de desenvolvimento. Siga: rascunho → propor → gestor revisa → pactuar (gestor **e** colaborador) → acompanhar → pedir avaliação → avaliador independente. Veja o detalhe em [Quem faz o quê, seção 3](quem-faz-o-que.md).
10. **Desempenho e carreira:** Ciclos de desempenho; Carreira e mobilidade.
11. **SST:** Pessoas → Desenvolvimento e saúde → SST e medicina (CID e diagnóstico só para quem tem acesso médico).

**O que o sistema faz sozinho.** Bloqueia vaga acima do quadro; confere a faixa salarial; separa ponto bruto e tratado; calcula folha; avisa RH quando um projeto pede competência; só considera proficiência vinda de avaliação (curso concluído não vale nível).

**Quando o sistema recusa e o que fazer.**
- *Vaga acima das posições livres:* ajuste o quadro ou substitua.
- *PDI não aparece:* seu usuário precisa estar vinculado ao seu cadastro (não vale conta de administrador).
- *Nível-alvo não maior que o comprovado, ou PDI repetido no ciclo:* escolha outra competência/nível.
- *Aprovar o próprio ponto:* peça ao gestor.
- *Movimentar funcionário desligado:* não é permitido.

**O que acontece depois.** Folha vai para a Contabilidade e o Financeiro; proficiência alimenta a elegibilidade para projetos.

**Como saber que terminou.** Folha do mês fechada; PDI **concluído** com proficiência gravada; admissão com acesso criado.

**Pontos ainda manuais.** O ponto **não tem integração online com o relógio (REP)**: entra por importação de arquivo (Administração do sistema → Integrações e importação → Marcações de ponto). O colaborador ainda não vê as próprias marcações na tela dele.

---

## Capítulo 13 — Meu espaço

**Para que serve.** Reunir o que cada pessoa precisa fazer e pedir: aprovações, solicitações internas, políticas e desenvolvimento.

**Quem participa.**
- **Qualquer colaborador:** abre solicitações e dá ciência.
- **Aprovador:** decide tarefas.
- **Área executora** (TI, RH, Facilities): atende.
- **Não pode:** o solicitante não aprova o próprio documento; o substituto não cria nem aprova a própria delegação; só o solicitante dá o aceite; só a área executora atende.

**Antes de começar.** Alçadas e processos de workflow (Documentos e conformidade → Fluxos de aprovação → Processos e alçadas), serviços internos cadastrados, políticas publicadas (Administração do sistema → Empresa e estrutura → Políticas corporativas).

**Passo a passo.**
1. **Tarefas e aprovações:** Meu espaço → Tarefas e aprovações → Central de tarefas. Abra, leia, **aprovar**, **devolver** (diga o que falta) ou **rejeitar**.
2. **Delegação:** Delegações. Informe substituto, período e limite dentro da sua alçada; outro aprovador ativa; delegação que já vigorou é revogada, não excluída.
3. **Solicitações:** Autoatendimento → Minhas solicitações e Catálogo e carrinho (compras, despesas, reembolsos).
4. **Serviços internos:** Serviços internos (TI, RH, Facilities…). Preencha o formulário; acompanhe; quando a área resolver, **confirme o atendimento** (com nota) ou **reabra** dizendo o que faltou.
5. **Políticas e documentos:** Meu espaço → Empresa e conta → Políticas da empresa. Leia e dê **ciência**. Documentos formais ficam em Documentos e conformidade → Documentos → Biblioteca documental.
6. **Outros:** Portal do colaborador, Minha carreira, Minhas avaliações, Meu onboarding, Meu MFA, Chat interno.

**O que o sistema faz sozinho.** Cria a tarefa para o aprovador da alçada (inclusive o chefe da área pelo organograma), conta prazo em dias úteis, escala tarefa vencida, calcula SLA do serviço interno e registra a ciência por versão (versão revogada não vale como prova).

**Quando o sistema recusa e o que fazer.**
- *Sem botão "Aprovar":* você é o solicitante ou não tem a ação; peça a outro aprovador.
- *Delegação acima da sua alçada:* reduza o limite.
- *Chamado "não resolvido":* reabra com a descrição.

**O que acontece depois.** A tarefa aprovada libera o próximo passo do processo de origem (compra, crédito, vaga etc.).

**Como saber que terminou.** Central de tarefas sem pendências suas; solicitação em **atendida/confirmada**; políticas com ciência.

**Pontos ainda manuais/limites.** Política publicada **não gera notificação** a ninguém e vale para todos os usuários ativos (não filtra por unidade ou perfil). Documentos da biblioteca **ainda não têm ciência** por pessoa. Não há bloqueio de solicitação duplicada, e o formulário só pré-preenche empresa e filial.

---

## Capítulo 14 — Patrimônio e manutenção

**Para que serve.** Controlar os bens da empresa (cadastro, depreciação, transferência, baixa) e manter equipamentos e instalações funcionando.

**Quem participa.**
- **Área/contabilidade patrimonial:** envia aquisição, transferência, ajuste e baixa.
- **Outro usuário:** aprova.
- **Solicitante da manutenção:** pede.
- **Equipe de manutenção:** executa.
- **Planejador:** aprova.
- **Não pode:** quem pediu não aprova (segregação ligada por padrão); a OS de manutenção não conclui sem teste funcional e inspeção final; inventário só muda a localização com evidência.

**Antes de começar.** Grupos patrimoniais, plano de depreciação (Contabilidade e controladoria → Patrimônio); equipamentos e planos preventivos (Produção e qualidade → Manutenção e facilities).

**Passo a passo.**
1. **Aquisição:** Patrimônio → Aquisição e incorporação, pela nota de entrada concluída (o item da nota só vira bem uma vez; imposto recuperável não entra no custo).
2. **Depreciação:** Plano de depreciação e Cálculo de depreciação (mensal). Após o primeiro cálculo, método, vida útil e residual só mudam por Ajustes e reavaliações.
3. **Transferência:** Transferências (com aceite do destino).
4. **Inventário:** Inventário patrimonial: campanha, coleta por tombo, conclusão com não localizados.
5. **Baixa:** Baixa e alienação (aprovada por outra pessoa; venda gera título).
6. **Manutenção:** Solicitações → Ordens de manutenção → Execução da OS → conclusão. Preventivas: Planos preventivos e calendário. Paradas em Paradas de equipamento.
7. **Seguros:** Seguros (patrimônio) e Contratos de manutenção.

**O que o sistema faz sozinho.** Calcula depreciação e lança a contabilidade; interdita local com equipamento parado (não aceita agendamento no showroom); desconta manutenção planejada da capacidade do MPS.

**Quando o sistema recusa e o que fazer.**
- *Incorporação anterior à entrada da nota:* corrija a data.
- *Concluir OS sem teste/inspeção:* registre-os.
- *Agendar local interditado:* aguarde a liberação da manutenção.
- *Mudar localização sem evidência:* anexe a evidência.

**O que acontece depois.** Contabilidade (depreciação, baixa) e a disponibilidade do equipamento para a produção.

**Como saber que terminou.** Bem incorporado e depreciando; baixa aprovada; OS **concluída** com teste e inspeção.

**Atenção.** A interdição de local compara o **nome do espaço escrito** (texto livre): use sempre o mesmo nome.

---

## Capítulo 15 — Contratos e jurídico

**Para que serve.** Redigir, assinar e acompanhar contratos e as obrigações deles, e manter processos e procurações.

**Quem participa.**
- **Jurídico/área:** redige.
- **Aprovador e signatários:** aprovam e assinam.
- **Responsável pela obrigação:** cumpre e dá a evidência.
- **Não pode:** alterar contrato vigente direto (só aditivo, reajuste ou renovação); marcar obrigação como cumprida sem evidência.

**Antes de começar.** Biblioteca de cláusulas (as obrigatórias entram sozinhas), partes cadastradas, indexadores (Serviços e contratos → Contratos).

**Passo a passo.**
1. **Minuta:** Cadastro e minuta e Cláusulas e obrigações. Só a minuta se altera.
2. **Aprovação e assinatura:** Aprovação e assinatura. Parecer desfavorável volta à minuta. A assinatura guarda o hash; o documento assinado tem que ser o enviado.
3. **Vigência:** o contrato ativo publica o aviso `contract_activated`.
4. **Obrigações:** cadastre prazo dentro da vigência e cumpra com **evidência** (documento, protocolo ou relato).
5. **Mudanças:** Aditivos (só em contrato vigente; não reescrevem obrigação já cumprida), Reajuste e indexadores, Renovações e vencimentos, Medições contratuais, Garantias e seguros.
6. **Rescisão:** Rescisão contratual (cancelar só antes da vigência).
7. **Jurídico:** Serviços e contratos → Jurídico → Processos judiciais e Procurações (com calendário de prazos).

**O que o sistema faz sozinho.** Inclui cláusulas obrigatórias, confere o hash da assinatura, divide o saldo em cronograma de faturamento, alerta vencimentos.

**Quando o sistema recusa e o que fazer.**
- *Alterar contrato vigente:* crie aditivo.
- *Cumprir obrigação sem evidência:* anexe a evidência.
- *Prazo da obrigação fora da vigência:* corrija.
- *Falha de integridade na assinatura:* o documento não é o enviado; refaça o envio.

**O que acontece depois.** Operação e Projetos recebem o aviso de contrato ativo; Financeiro fatura medições.

**Como saber que terminou.** Contrato **vigente** assinado, obrigações com evidência ou renovado/rescindido.

**Ponto ainda manual.** A extração de obrigações do texto do contrato é **manual**: alguém cadastra cada obrigação.

---

## Capítulo 16 — Portais do cliente e do fornecedor

**Para que serve.** Dar ao cliente e ao fornecedor um acesso próprio, separado do sistema interno, para consultar e agir sem ligar para a empresa.

**Quem participa.**
- **Cliente:** vê pedidos, entregas, documentos, pagamentos, abre chamado e devolução, compra no e-commerce.
- **Fornecedor:** envia proposta, confirma pedido, informa embarque, contesta ou corrige não conformidade.
- **Equipe interna:** convida, bloqueia e responde.
- **Não pode:** contas externas nunca acessam rotas internas; a contestação e a correção são do fornecedor, não da equipe.

**Antes de começar.** Conta convidada: Comercial e vendas → Portais e e-commerce → Contas dos portais (convidar, bloquear, redefinir senha). Para vender pelo portal: E-commerce (configuração), meios de pagamento, condição de pagamento aceita e pedido mínimo.

**Passo a passo.**
1. **Convite:** a equipe convida em Contas dos portais; a conta vai de **convidada** a **ativa** quando o usuário cria a senha.
2. **Cliente:** entra em `/portal-cliente`; acompanha pedidos, notas (DANFE e XML), títulos, créditos, chamados; pede devolução; compra pelo carrinho e checkout.
3. **Equipe interna do cliente:** trata Devoluções do portal, Avaliações dos clientes, Pagamentos do checkout e Autocadastro e alterações (aprovação de mudanças cadastrais).
4. **Fornecedor:** entra em `/portal-fornecedor`; responde RFQs (o documento exigido pela categoria precisa estar aprovado e válido), confirma pedidos, avisa embarque, envia notas e contesta não conformidades. Equipe interna: Comercial e vendas → Portais e e-commerce → Portal de fornecedores e Compras.

**O que o sistema faz sozinho.** Pedido do portal nasce como pedido de venda normal; o título é gerado no faturamento; Pix/boleto sem convênio ficam para depois da nota; cartão só com token do meio de pagamento (o portal nunca guarda o número do cartão); bloqueio derruba as sessões; senha errada repetida bloqueia temporariamente; a página pública do passaporte do produto não mostra fornecedor, pedido nem nota.

**Quando o sistema recusa e o que fazer.**
- *Pedido abaixo do mínimo ou fora do múltiplo:* ajuste a quantidade.
- *Cartão recusado:* o carrinho continua; use outra forma de pagamento.
- *Proposta sem documento aprovado e válido:* envie o documento ao Compras/Qualidade.
- *Conta bloqueada:* a equipe interna desbloqueia ou redefine a senha.

**O que acontece depois.** O pedido do portal segue o capítulo 1; a contestação, o capítulo 3 (e 8).

**Como saber que terminou.** Pedido do portal faturado e entregue; contestação respondida; conta ativa.

---

## Situações comuns e como resolver

| Situação | O que fazer |
|---|---|
| Botão "Aprovar" não aparece | Você criou o documento ou seu perfil não tem a ação. Peça a outro aprovador. |
| "Período fechado" | Lance na competência aberta ou peça à contabilidade a reabertura com motivo. |
| "Foi alterado por outra pessoa" | Recarregue (F5) e refaça. |
| Pedido recusado por crédito | Quite os vencidos ou peça exceção em Cadastros → Crédito — limites e exceções (outra pessoa aprova). |
| Desconto recusado | Está acima do máximo da política; reduza, ou peça aprovação se estiver na faixa da alçada. |
| Fornecedor bloqueado em compra | Peça exceção em Compras → Desenvolvimento de fornecedores. |
| "Estoque reservado" | O saldo está comprometido; escolha outro lote/local ou cancele a reserva. |
| NF-e rejeitada | Fiscal → Painel de rejeições; corrija a causa e transmita de novo. |
| Lote de pagamento não gera remessa | O lote mudou depois de aprovado; monte e aprove outro. |
| Resultado do banco "desconhecido" | Consulte; não reenvie. |
| Não vejo outra filial | Troque a filial na barra superior; se não aparecer, você não tem acesso. |
| Meu PDI não aparece | Seu usuário precisa estar vinculado ao seu cadastro de funcionário (administrador não tem PDI). |
| Esqueci a senha | Peça ao administrador para redefinir; o sistema pedirá nova senha. |
| Atraso de fornecedor | O sistema não altera o prazo do cliente; avise o consultor e reprograme o compromisso (IJP Intelligence). |
| Revisão técnica liberada, mas ninguém agendou a instalação | Hoje é manual: o planejador abre a OS e a agenda. |

---

## Onde pedir ajuda

1. **Seu gestor ou o aprovador da área**, para dúvidas de alçada e de quem pode decidir.
2. **Administrador do sistema:** acesso, perfil, senha, vínculo de usuário ao funcionário, empresa/filial que não aparece.
3. **Áreas donas do processo:** Compras (fornecedor, cotação), Crédito/Financeiro (limite, baixa), Fiscal (NF-e, regras), Contabilidade (período), RH (ponto, PDI, folha), Qualidade (NC, CAPA), Engenharia (revisão e liberação).
4. **TI:** erros e lentidão. Anote a tela, o que você fez e a mensagem, e tire um print (ver "Como registrar um defeito" em [casos-de-teste.md](casos-de-teste.md)).
5. **Mais detalhes:** [manual do usuário](manual-usuario.md), [guia das telas](guia-das-telas.md), [Quem faz o quê](quem-faz-o-que.md), [guias rápidos](guias-rapidos.md).
