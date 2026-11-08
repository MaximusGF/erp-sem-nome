# Manual do usuário — ERP IJP

Este manual explica como trabalhar no ERP no dia a dia: como entrar, como achar as telas, como fazer as tarefas de
cada área e por que o sistema às vezes recusa uma ação. Ele segue a ordem do menu lateral.

Para começar rápido pelo seu cargo, veja os [guias rápidos por perfil](guias-rapidos.md). Para testar o sistema
passo a passo, use o [roteiro de teste manual](roteiro-teste-manual.md).

---

## Parte 1 — O básico

### 1.1 Entrar no sistema

1. Abra o endereço do sistema no navegador (Chrome, Edge ou Firefox atualizados).
2. Informe seu e-mail e senha. No primeiro acesso, o sistema pede para você trocar a senha.
3. Se a sua empresa usa verificação em duas etapas, informe o código do aplicativo autenticador.

A senha precisa ter letras maiúsculas, minúsculas, número e símbolo, e não pode conter o seu nome. Depois de
algumas tentativas erradas, o acesso é bloqueado por alguns minutos. A sessão termina sozinha depois de um tempo
sem uso; é só entrar de novo.

### 1.2 A tela principal

- **Menu lateral (à esquerda):** as áreas do sistema. Clique em uma área para ver os grupos e as telas. Você só vê
  o que o seu perfil permite.
- **Barra superior:** a empresa (coligada) e a filial em que você está trabalhando, a busca de telas e o seu nome.
  Trocar a empresa ou a filial muda os dados mostrados em todas as telas.
- **Busca de telas:** digite parte do nome ("nota", "requisição", "fluxo de caixa") para ir direto.
- **Meu espaço:** suas tarefas e aprovações, solicitações, políticas para dar ciência e comunicação interna.

### 1.3 Como o sistema conversa com você

- **Mensagem vermelha:** a ação foi recusada. O texto explica o motivo e o que fazer. Exemplo: "Quem pediu o
  limite não o aprova". Isso não é erro do sistema; é uma regra de negócio protegendo a empresa.
- **Mensagem verde:** a ação foi feita.
- **"Foi alterado por outra pessoa: recarregue":** alguém mexeu no mesmo registro depois que você abriu a tela.
  Recarregue e refaça a ação; assim ninguém sobrescreve o trabalho do outro sem saber.
- **Botões que não aparecem:** o seu perfil não tem aquela ação, ou o registro não está na etapa certa.

### 1.4 Regras que valem para todo o sistema

- **Quem pede não aprova.** Em quase todos os processos com aprovação (compras, crédito, políticas, delegações,
  mudanças de organograma, saneamento de cadastro, regras de qualidade), quem cria ou pede não pode aprovar.
- **Nada some.** Registros que já produziram efeito não são apagados: são cancelados, revogados, inativados ou
  estornados, e o histórico fica.
- **Mudança depois de aprovado vira nova versão.** Contrato vira aditivo, política vira nova revisão, regra vira
  nova versão. A versão anterior continua consultável.
- **Período fechado não aceita lançamento.** Para corrigir algo em período fechado, é preciso reabrir com motivo.
- **Cada empresa vê só o que é seu.** Dados de uma coligada não aparecem para quem não tem acesso a ela.

---

## Parte 2 — Meu espaço

| Tela | Para que serve |
|---|---|
| Central de tarefas | Aprovações pendentes com você. Aprovar, devolver (com comentário) ou rejeitar. O prazo de cada tarefa conta só dias úteis. |
| Delegações | Passar suas aprovações a um substituto por um período (férias). O limite não pode passar da sua alçada; você não pode criar uma delegação para si mesmo a partir de outra pessoa. Delegação que já vigorou é revogada, não excluída. |
| Minhas solicitações / Catálogo e carrinho | Pedir compras, despesas e reembolsos. |
| Serviços internos | Pedir um serviço de TI, RH, Facilities etc. Cada serviço tem o próprio formulário. Você acompanha a situação; quando a área resolver, você **confirma o atendimento** (com nota) ou **reabre** dizendo o que faltou. |
| Minhas políticas | Ler e dar ciência das políticas da empresa. |

| Meu desenvolvimento (PDI) | Ver o seu plano de desenvolvimento, dar ciência no pacto e concluir as suas ações. Só aparece quando o seu usuário está vinculado ao seu cadastro de funcionário; conta de administrador não tem PDI. Quem faz cada etapa está em [Quem faz o quê](quem-faz-o-que.md). |
---

## Parte 3 — Operação

### 3.1 Comercial e vendas

**Dossiê da obra** reúne o projeto do cliente: ambientes, marcas e formalizações. **Formalização de venda** é o
contrato com o cliente, com itens por ambiente, medidas e condições; depois de aprovada, mudança só por aditivo.

Tarefas comuns:

- Registrar leads e oportunidades no **funil**; atividades na **agenda** com horário. O sistema não deixa marcar
  dois compromissos no mesmo horário sem justificar a exceção.
- Montar a proposta com a **tabela de preço** e a **política de desconto**; desconto acima da alçada vai para
  aprovação.
- Faturar e acompanhar a **carteira**, que separa o que foi vendido, entregue, faturado e recebido.
- **Promessa de prazo (IJP Intelligence):** calcula a data possível de entrega por item, mostrando de onde vem o
  produto (estoque disponível ou compra confirmada pelo fornecedor), o transporte e a instalação. Só aprova data
  calculada nas últimas 24 horas.

### 3.2 Serviços e contratos

- **Chamado → OS em campo → aceite do cliente.** O técnico conclui a execução; o pós-venda valida; o cliente
  aceita com checklist e assinatura. Cliente com não conformidade crítica aberta não tem a OS concluída.
- **Contratos:** minuta, cláusulas (as obrigatórias da biblioteca entram sozinhas), assinatura com hash, vigência,
  obrigações e aditivos. Obrigação só é dada como **cumprida com evidência** (documento, protocolo ou relato).
- **Jurídico:** processos e prazos com calendário.

### 3.3 Compras

Fluxo: **requisição → aprovação → cotação/RFQ → mapa comparativo → adjudicação → ordem de compra → confirmação do
fornecedor → recebimento → nota → pagamento.**

- **Consolidar requisições:** só soma itens em unidades compatíveis (ou com conversão cadastrada).
- **Mapa comparativo:** compara preço líquido, prazo e qualidade. Registre a **avaliação técnica** de cada
  proposta; proposta "não conforme" não pontua e não pode ser escolhida, mesmo sendo a mais barata.
- **Envelope fechado (opcional):** os preços ficam ocultos até a abertura autorizada.
- **Versões da OC:** a versão confirmada pelo fornecedor fica guardada. Depois disso, só dá para reduzir
  quantidade/preço ou mudar data, com motivo; aumento exige novo pedido ou aditivo.
- **Não conformidade de fornecimento:** registre avaria, falta ou problema de qualidade; decida o destino da
  mercadoria e a correção exigida. O fornecedor pode contestar pelo portal.
- **Desenvolvimento de fornecedor:** convite, documentos, qualificação por categoria, homologação, scorecard e
  bloqueio. Fornecedor bloqueado só recebe pedido com **exceção** aprovada por outra pessoa, com validade e número
  de usos.

### 3.4 Estoque e logística

- **Saldos e kardex:** físico, reservado, bloqueado e disponível. Endereço de **quarentena** não entra no
  disponível.
- **Entrada com conferência cega:** quem conta não vê a quantidade esperada.
- **Transferência entre endereços:** estoque bloqueado ou em quarentena não sai por transferência; a liberação é
  feita pela inspeção.
- **Inventário:** contagem, recontagem e ajuste aprovado por outra pessoa.
- **Inspeção de retorno:** a devolução de venda volta retida. A qualidade libera (volta a ser vendável) ou
  rejeita (sai como descarte, com laudo).
- **Logística:** ordens de transporte, roteiros com janelas de entrega, containers, ocorrências e prova de
  entrega.

### 3.5 Produção e qualidade

- **Ficha técnica e roteiro**, MPS e MRP. A capacidade do MPS considera feriados e a manutenção planejada dos
  equipamentos ligados ao centro de trabalho.
- **Ordem de produção:** copia a ficha vigente ao ser criada; mudança de ficha não altera ordem em andamento.
- **Qualidade:** planos de inspeção versionados, inspeções, não conformidades com contenção dos lotes afetados,
  CAPA com eficácia verificada por outra pessoa e auditorias (auditor diferente do auditado).
- **Manutenção:** solicitações, planos preventivos, OS e inspeções. A OS só é concluída com **teste funcional
  aprovado e inspeção final** registrada. Local com equipamento parado fica interditado para agendamento.

### 3.6 Projetos e obras

Planejamento (cronograma, linha de base), execução e custos, entregáveis com versão e aceite técnico, e a
**Engenharia Bontempo**: briefing, medição por ambiente, desenvolvimento técnico, revisões presas ao arquivo
(hash) e liberação para produção.

### 3.7 Marketing, showroom e inovação

Campanhas por marca (arte de uma marca não vai para outra), segmentos com consentimento, agenda do showroom sem
sobreposição, empréstimo de amostras (no máximo duas prorrogações), PLM com alteração técnica (ECO), PMO com
business case e benefício medido, inovação com pilotos e lições aprendidas, BPM e mudanças de TI com backup
validado.

### 3.8 IJP Intelligence

| Aba | O que faz |
|---|---|
| Compromissos | Registra o que foi prometido em cada dossiê (entrega, pagamento, revisão, aprovação, instalação), com área responsável e prazo. Depois de "baselinar", o prazo original não muda; reprogramar exige justificativa e evidência. Compromisso que depende de outro ainda aberto fica bloqueado. |
| Simulador de impactos | "E se a medição atrasar 10 dias?" Mostra quais compromissos seriam atingidos. Não altera nada; para mudar, peça a alteração e reprograme os compromissos. |
| Radar de riscos | Detecta prazos vencidos, deslizes sobre o planejado e bloqueios. Registre a mitigação; para encerrar, informe motivo e evidência. |
| Promessa ATP/CTP | Ver 3.1. |
| Mineração de processos | Mostra os caminhos reais de um processo (ex.: compras), o tempo entre etapas e onde ele foge do modelo aprovado. |
| Configurador multimarcas | Configura persianas, módulos e revestimentos pela regra da marca: medidas, coleção, acabamento, acessórios. Calcula quantidade técnica e preço, e grava o "retrato" da configuração contratada. |
| Passaporte digital | Ficha do produto entregue (lote, variante, manual, garantia), com QR para o cliente. A página pública não mostra fornecedor, pedido nem nota. |

---

## Parte 4 — Gestão

### 4.1 Financeiro

- **Contas a pagar e receber:** títulos, baixas, renegociação. **Bloqueio de pagamento** impede a baixa e o
  envio ao banco até alguém (diferente de quem bloqueou) liberar.
- **Crédito de clientes:** o limite **não sobe** pela edição do cadastro. Use *Crédito — limites e exceções*:
  peça o aumento e outra pessoa aprova. Para um pedido pontual acima do limite, peça uma exceção (valor e
  validade); ela vale uma vez.
- **Caixa e bancos:** extratos, conciliação, lotes de pagamento (CNAB/API). O lote aprovado não gera remessa se o
  conteúdo mudar depois da aprovação. Retorno do banco com resultado desconhecido exige consulta, não reenvio.
- **Fluxo de caixa:** a projeção aparece separada da posição informada pelo banco no último extrato.
- **Cobrança e tesouraria.**

### 4.2 Contabilidade e controladoria

- Lançamentos (débito = crédito), lotes, fechamento assistido. O fechamento não pode ser forçado com
  **conciliação pendente**: concilie ou justifique a diferença.
- Período fechado só reabre por **Reabrir**, com motivo registrado.
- **Controladoria:** orçamento (versão aprovada não muda), forecast, rateios (o mesmo custo não é rateado duas
  vezes), centros de resultado com histórico de vigência, indicadores.
- **Patrimônio:** bens, depreciação, transferências com aceite, inventário (mudar localização exige evidência) e
  baixas aprovadas por outra pessoa.

### 4.3 Fiscal

- NF-e/NFC-e: emissão, transmissão, carta de correção, cancelamento, inutilização. NF-e rejeitada só é
  transmitida de novo depois de corrigida a causa; o **Painel de rejeições** mostra o que falta.
- Documentos recebidos (DF-e/XML), apuração, SPED, obrigações acessórias (entrega só com **recibo**).
- **Regras de tributação:** cada alteração guarda a versão anterior. Em *Regras fiscais: escopo, testes e
  publicação*, a regra pode ter vigência e escopo (filial, UF de origem, CRT); ela só passa a valer depois de
  testada com casos e publicada.

### 4.4 Pessoas

Colaboradores, recrutamento, ponto, folha, eSocial, desenvolvimento (competências, PDI, trilhas, universidade
corporativa), capacidade de equipes, carreira, onboarding, ciclos de desempenho privados e saúde e segurança
(CAT, exposição a agentes).

### 4.5 Documentos e conformidade

Gestão documental (versões, assinatura, retenção e bloqueio jurídico), LGPD (inventário de tratamentos,
solicitações de titulares, consentimentos, incidentes, retenção que respeita a guarda fiscal) e fluxos de
aprovação.

### 4.6 Análise e BI

Painéis, alertas, análises, relatórios agendados e o **Catálogo de indicadores**: cada indicador tem a pergunta
que responde, o grão, a origem e o histórico das fórmulas. O **Atlas do ERP** mostra todas as telas e campos do
sistema.

---

## Parte 5 — Base

### 5.1 Cadastros

- **Clientes e fornecedores, produtos, condições, unidades, marcas.**
- **Governança de dados mestres:**
  - *Caixa de entrada:* pedido de cadastro verificado (duplicidade por documento/código) e homologado e
    publicado por outra pessoa.
  - *Duplicidades:* pares suspeitos com a evidência. Só nome igual nunca permite unir cadastros. Falso positivo
    sai da lista.
  - *Conflitos de dados:* quando uma importação traz valor diferente para um cadastro homologado, o sistema não
    sobrescreve; você decide manter ou aceitar.
  - *Regras de qualidade:* versões publicadas por outra pessoa.
- **Saneamento multissistema:** vincular a um código de outro sistema (só com o mesmo CPF/CNPJ), alterar dados ou
  inativar duplicado, sempre com aprovação.
- **Cadastro 360:** tudo do parceiro em uma tela.
- **Complemento do produto:** categoria de atendimento, dimensões, acabamento.

### 5.2 Administração do sistema

- Empresas, filiais e **perfil corporativo da filial** (moeda, fuso, status, regime por vigência, marcas).
- Organograma e **mudanças organizacionais/societárias** (simulação, pareceres, revalidação de acessos, versões).
- Políticas corporativas (revisão aprovada por outra pessoa, sem conflito de vigência).
- Usuários, perfis e acessos; segurança (MFA, sessões, segregação de funções).
- Integrações: sistemas externos, monitor, **fluxos F01–F18**, **identidade entre sistemas**, importação.
- Administração técnica: backups, rotinas agendadas, manutenção.

---

## Parte 6 — Portais externos

- **Portal do cliente** (`/portal-cliente`): pedidos, entregas, documentos, pagamentos, devoluções.
- **Portal do fornecedor** (`/portal-fornecedor`): RFQs e propostas (documento exigido pela categoria precisa
  estar aprovado e válido), pedidos, avisos de embarque, notas, não conformidades (contestar e informar
  correção) e indicadores próprios.

O acesso aos portais é por convite, com login separado do sistema interno.

---

## Parte 7 — Dúvidas frequentes

**O botão de aprovar não aparece.** Você foi quem criou o pedido, ou seu perfil não tem a ação "aprovar"
naquele recurso. Peça a outra pessoa ou ao administrador.

**"Período fechado".** Peça à contabilidade a reabertura (com motivo) ou lance na competência aberta.

**"Foi alterado por outra pessoa".** Recarregue a tela (F5) e refaça.

**Não vejo os dados de outra filial.** Troque a filial na barra superior. Se ela não aparecer, você não tem
acesso.

**Esqueci a senha.** Peça ao administrador para redefinir. O sistema pedirá uma nova senha no próximo acesso.

**Encontrei um erro.** Anote a tela, o que fez, a mensagem e tire um print. Veja "Como registrar um defeito" em
[casos-de-teste.md](casos-de-teste.md).
