# Guia das telas

O que cada tela do menu faz e quem a enxerga. Versão navegável, com filtro por módulo e nível: [Guia das telas (página)](https://claude.ai/artifact/6pDmJZyUvv1QZsg3jkSBgC).

Níveis: **analista** registra e executa; **gestor** também confere, cancela e exclui; **gerente** também aprova, autoriza e publica; **diretor** tem tudo do módulo, inclusive fechar, reabrir e estornar. "Quem vê" usa os perfis de teste por nível (`<nível>.<módulo>@teste.local`); o administrador vê todas as telas.

## Áreas

- [Meu espaço](#meu-espaço) (13)
- [Comercial e vendas](#comercial-e-vendas) (32)
- [Serviços e contratos](#serviços-e-contratos) (24)
- [Compras](#compras) (28)
- [Estoque e logística](#estoque-e-logística) (35)
- [Produção e qualidade](#produção-e-qualidade) (42)
- [Projetos e obras](#projetos-e-obras) (31)
- [Marketing, showroom e inovação](#marketing-showroom-e-inovação) (33)
- [Financeiro](#financeiro) (39)
- [Contabilidade e controladoria](#contabilidade-e-controladoria) (43)
- [Fiscal](#fiscal) (31)
- [Pessoas](#pessoas) (40)
- [Documentos e conformidade](#documentos-e-conformidade) (23)
- [Análise e BI](#análise-e-bi) (18)
- [Cadastros](#cadastros) (20)
- [Administração do sistema](#administração-do-sistema) (64)

## Meu espaço

Suas tarefas, aprovações, solicitações internas e segurança da conta.

### Tarefas e aprovações

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Central de tarefas**<br>`/workflow/tarefas` | Tudo o que está esperando por você: aprovações de compras, títulos, contratos, acessos e outros documentos. Você aprova, devolve com comentário ou rejeita, e vê o prazo de cada tarefa em dias úteis. | Todos os módulos: só consulta · gerente também aprovar, escalonar |
| **Delegações**<br>`/workflow/delegacoes` | Passe suas aprovações para um substituto por um período (férias, viagem). O limite de valor não passa da sua alçada, e outra pessoa ativa a delegação. | Todos os módulos: a partir de gerente: ver, incluir, alterar |

### Autoatendimento

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Minhas solicitações**<br>`/portal` | Peça compras, despesas, reembolsos e pagamentos, e acompanhe cada pedido até o fim: aprovação, cotação, compra e entrega. | Todos os módulos: ver, incluir, alterar, enviar |
| **Catálogo e carrinho**<br>`/portal/carrinho` | Catálogo interno de produtos com saldo, preço e ficha técnica. Junte itens no carrinho e transforme em uma solicitação de compra. | Todos os módulos: ver, incluir, alterar, enviar |
| **Serviços internos (TI, RH, Facilities…)**<br>`/portal/servicos` | Peça serviços internos de TI, RH, Facilities e outras áreas, cada um com o seu formulário. Acompanhe o atendimento e, no fim, confirme ou reabra dizendo o que faltou. | Todos os módulos: ver, incluir, alterar, enviar |
| **Portal do colaborador**<br>`/folha/portal` | Seu espaço de colaborador: holerites, saldo de férias, benefícios, comunicados e solicitações ao RH. | **RH e folha**: ver, incluir |
| **Meu desenvolvimento (PDI)**<br>`/rh/meu-desenvolvimento` | Seu Plano de Desenvolvimento Individual (PDI). Você mesmo propõe o seu PDI (competência, nível-alvo, objetivo e ações); o seu gestor no organograma revisa, ajusta ou devolve, e o plano vale depois do pacto de vocês dois. Aqui você também dá ciência, conclui as suas ações e acompanha a avaliação. | Todos os módulos: só consulta |
| **Minha carreira**<br>`/rh/minha-carreira` | Trilhas de carreira disponíveis para o seu cargo. Registre interesse em uma posição e acompanhe a avaliação de mobilidade. | Todos os módulos: só consulta |
| **Minhas avaliações de desempenho**<br>`/rh/minhas-avaliacoes` | Suas avaliações de desempenho: autoavaliação, avaliação do gestor, devolutiva e sua ciência. | Todos os módulos: só consulta |
| **Meu onboarding e tarefas de integração**<br>`/rh/meu-onboarding` | Seu plano de integração na empresa: tarefas, responsáveis e prazos dos primeiros dias. No fim, você avalia o seu onboarding. | Todos os módulos: só consulta |

### Empresa e conta

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Políticas da empresa**<br>`/portal/politicas` | Políticas e normas da empresa em vigor. Leia e registre a sua ciência. | Todos os módulos: só consulta |
| **Meu MFA**<br>`/seguranca/mfa` | Configure a verificação em dois fatores (código no aplicativo autenticador) para proteger o seu acesso. | Todos os módulos: só consulta |

### Comunicação

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Chat interno**<br>`/chat` | Conversas internas entre colegas, com menção por @e-mail para chamar alguém. | **Administração e governança**: ver, incluir |

## Comercial e vendas

Formalização IJP, funil, preço e margem, pedido até a entrega, pós-venda e portais.

### Comercial IJP

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Carteira e pendências**<br>`/comercial/painel` | Painel do comercial IJP: carteira de vendas, formalizações em andamento e pendências entre os setores. | **Comercial e serviços**: ver, incluir, alterar, enviar, faturar, importar · gestor também conferir, revisar, cancelar · gerente também aprovar, liberar |
| **Formalização de vendas**<br>`/comercial/formalizacoes` | Formalização da venda: itens, custos, margem, desconto, comissões, agenda de entrega e aceite. Passa por conferência, aprovação da margem e liberação antes do faturamento. | **Comercial e serviços**: ver, incluir, alterar, enviar, faturar, importar · gestor também conferir, revisar, cancelar · gerente também aprovar, liberar |
| **Dossiês de projeto**<br>`/comercial/dossies` | Dossiê de cada projeto do cliente (One Stop Shop): ambientes, orçamentos, formalizações, documentos e histórico em um só lugar. | **Comercial e serviços**: ver, incluir, alterar · gestor também excluir |
| **Orçamentos Salesforce/Focco**<br>`/comercial/orcamentos` | Orçamentos que chegam do Salesforce e do Focco, para conferir e transformar em formalização de venda. | **Comercial e serviços**: ver, incluir, alterar, enviar, faturar, importar · gestor também conferir, revisar, cancelar · gerente também aprovar, liberar |
| **Marcas e fluxos**<br>`/comercial/marcas` | Marcas, lojas e fluxos comerciais do grupo, com as políticas de comissão de cada uma. | **Comercial e serviços**: ver, incluir, alterar · gestor também excluir |

### Funil e carteira

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Leads**<br>`/crm/leads` | Contatos interessados (leads) com pontuação e atividades. Qualifique depois de um contato realizado e converta em oportunidade. | **Comercial e serviços**: ver, incluir, alterar, converter · gestor também excluir |
| **Oportunidades (kanban)**<br>`/crm/oportunidades` | Funil de vendas em quadro (kanban) por estágio, com probabilidade e valor ponderado. Ganhar gera o pedido de venda; perder pede o motivo. | **Comercial e serviços**: ver, incluir, alterar, converter · gestor também excluir |
| **Carteira de clientes**<br>`/crm/carteira` | Clientes de cada vendedor (um dono por cliente), com faturamento e margem dos últimos 12 meses, dias sem compra e orçamentos abertos. Transferência só com motivo. | **Comercial e serviços**: ver, incluir, alterar · gestor também excluir |
| **Orçamentos de venda**<br>`/crm/orcamentos` | Orçamentos de venda feitos no próprio ERP, com versões, desconto dentro da alçada, aceite do cliente, reserva e conversão em pedido. | **Comercial e serviços**: ver, incluir, alterar, enviar, converter · gestor também excluir, cancelar · gerente também aprovar |
| **Metas de vendas**<br>`/crm/metas` | Metas de vendas por vendedor, equipe e período, comparadas com o realizado. | **Comercial e serviços**: ver, incluir, alterar · gestor também excluir |
| **Equipes e canais**<br>`/crm/equipes` | Canais de venda e equipes comerciais, com os vendedores de cada uma. | **Comercial e serviços**: ver, incluir, alterar · gestor também excluir |
| **Revenue operations**<br>`/crm/revops` | Indicadores e relatórios comerciais: funil, conversão, ciclo de venda, ticket médio e previsão. | **Comercial e serviços**: só consulta |

### Preço e margem

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Tabelas de preço**<br>`/vendas/tabelas` | Tabelas de preço por produto, com vigência, região e condição. | **Comercial e serviços**: ver, incluir, alterar · gestor também excluir |
| **Política de descontos**<br>`/crm/politicas-desconto` | Política de descontos: até quanto cada nível pode dar de desconto e quem aprova acima disso. | **Comercial e serviços**: ver, incluir, alterar · gestor também excluir |
| **Simulador de margem**<br>`/crm/simulador` | Simule cenários de venda: tributos, comissão, frete, custo e margem, e veja se o desconto cabe na política. | **Comercial e serviços**: ver, incluir, alterar · gestor também excluir |
| **Catálogo B2B**<br>`/crm/catalogo-b2b` | Catálogo para clientes empresariais (B2B): produtos e preços publicados, e os pedidos feitos por ele. | **Comercial e serviços**: ver, incluir, alterar · gestor também excluir · gerente também publicar |

### Pedido, faturamento e entrega

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Pedidos e notas de venda**<br>`/vendas` | Pedidos e notas de venda: inclusão, aprovação, faturamento (com NF-e), devolução e cancelamento. | **Comercial e serviços**: ver, incluir, alterar, concluir, faturar, devolver · gestor também excluir, cancelar · gerente também aprovar · diretor também reabrir, encerrar |
| **Reserva e disponibilidade**<br>`/crm/reservas` | Reserve estoque para um cliente por até 30 dias. Mostra o que está disponível para prometer; a reserva expira sozinha ou é consumida pela nota. | **Comercial e serviços**: ver, incluir, alterar · gestor também excluir, cancelar |
| **Separação de vendas**<br>`/crm/separacao` | Separação dos itens do pedido aprovado no estoque. A conferência é feita por outra pessoa antes do faturamento. | **Comercial e serviços**: ver, incluir, alterar, faturar · gestor também excluir, conferir, cancelar |
| **Faturamento agrupado**<br>`/crm/faturamento` | Fature vários pedidos do mesmo cliente e condição em uma única nota. | **Comercial e serviços**: ver, faturar |
| **Expedição comercial**<br>`/crm/expedicao` | Montagem da carga: notas, volumes, peso e capacidade do veículo, conferência, lacre, romaneio e confirmação de entrega. | **Comercial e serviços**: ver, incluir, alterar, expedir · gestor também excluir, cancelar |

### Pós-venda e comissões

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Devoluções e trocas**<br>`/crm/trocas` | Trocas e devoluções em até 30 dias: devolução da nota original e nova entrega, com aprovação e acerto da diferença de valor. | **Comercial e serviços**: ver, incluir, alterar, executar · gestor também excluir, cancelar · gerente também aprovar |
| **Pós-venda e garantia**<br>`/crm/garantias` | Garantia de cada item vendido, pela política do produto, e registro de acionamentos de garantia. | **Comercial e serviços**: ver, incluir, alterar · gestor também excluir |
| **Contratos comerciais**<br>`/crm/contratos` | Contratos comerciais com clientes: reajuste por índice na data certa e renovação em nova versão. | **Comercial e serviços**: ver, incluir, alterar, reajustar, renovar · gestor também excluir, cancelar |
| **Extrato de comissões**<br>`/crm/comissoes` | Extrato de comissões por vendedor: o que foi gerado, o que está liberado e o pagamento. | **Comercial e serviços**: ver, incluir · gestor também cancelar · diretor também pagar |

### Portais e e-commerce

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Contas dos portais**<br>`/portais/contas` | Contas de acesso de clientes e fornecedores aos portais externos: criar, bloquear e redefinir senha. | **Administração e governança**: ver, incluir, alterar · gestor também excluir · gerente também aprovar · diretor também bloquear, redefinir |
| **Autocadastro e alterações**<br>`/portais/cadastros` | Pedidos de autocadastro e de alteração de dados feitos por clientes e fornecedores nos portais, para aprovar ou recusar. | **Administração e governança**: ver, incluir, alterar · gestor também excluir · gerente também aprovar · diretor também bloquear, redefinir |
| **E-commerce: configuração e pedidos**<br>`/portais/ecommerce` | Configuração da loja virtual, cupons de desconto e pedidos feitos pelo e-commerce. | **Comercial e serviços**: ver, incluir, alterar, responder · gestor também excluir · gerente também aprovar |
| **Pagamentos do checkout**<br>`/portais/pagamentos` | Pagamentos com cartão feitos no checkout do portal e a situação de cada um. | **Comercial e serviços**: ver, alterar, conciliar |
| **Devoluções do portal**<br>`/portais/devolucoes` | Pedidos de devolução feitos pelos clientes no portal, para analisar e decidir. | **Comercial e serviços**: ver, incluir, alterar, responder · gestor também excluir · gerente também aprovar |
| **Avaliações dos clientes**<br>`/portais/avaliacoes` | Avaliações e comentários dos clientes sobre os produtos, para moderar e responder. | **Comercial e serviços**: ver, incluir, alterar, responder · gestor também excluir · gerente também aprovar |
| **Portal de fornecedores**<br>`/portais/fornecedores` | Retaguarda do portal de fornecedores: documentos enviados, dúvidas e ocorrências para responder. | **Compras**: ver, responder · gerente também aprovar |

## Serviços e contratos

Chamados e ordens de serviço, ciclo dos contratos e jurídico.

### Atendimento

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Chamados (kanban)**<br>`/servicos/chamados` | Chamados de assistência técnica em quadro (kanban), com prazo de SLA por prioridade e a nota fiscal de origem conferida. | **Comercial e serviços**: ver, incluir, alterar · gestor também excluir, cancelar · diretor também encerrar |
| **Triagem técnica**<br>`/servicos/triagem` | Triagem técnica do chamado: verifica se a garantia cobre e decide entre atendimento em garantia ou orçamento. | **Comercial e serviços**: ver, incluir, alterar · gestor também excluir, cancelar · diretor também encerrar |
| **SLA e escalonamento**<br>`/servicos/sla` | Regras de prazo de atendimento (SLA) em horas úteis e os níveis de escalonamento quando o prazo estoura. | **Comercial e serviços**: ver, incluir, alterar · gestor também excluir |
| **Portal de atendimento**<br>`/servicos/portal` | Portal em que o cliente abre e acompanha os próprios chamados de atendimento. | **Comercial e serviços**: ver, incluir |

### Ordens de serviço

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Orçamentos de serviço**<br>`/servicos/orcamentos` | Orçamentos de serviço com mão de obra, materiais, desconto e ISS. Aprovado, vira ordem de serviço. | **Comercial e serviços**: ver, incluir, alterar · gestor também excluir, cancelar · gerente também aprovar |
| **Ordens de serviço**<br>`/servicos/ordens` | Ordens de serviço em quadro: atividades, apontamento de horas, materiais retirados do estoque e aceite. | **Comercial e serviços**: ver, incluir, alterar, executar · gestor também excluir, cancelar · gerente também aprovar |
| **Serviço em campo e aceite do cliente**<br>`/servicos/campo` | Execução do serviço no local do cliente e registro do aceite. O técnico não valida o próprio serviço. | **Comercial e serviços**: ver, incluir, alterar, executar · gestor também excluir, cancelar · gerente também aprovar |
| **Agenda de técnicos**<br>`/servicos/agenda` | Agenda dos técnicos: jornada, região, habilidades e horários livres, sem conflito de visitas. | **Comercial e serviços**: ver, incluir, alterar · gestor também excluir |
| **Execução e checklist**<br>`/servicos/execucao` | Checklist da execução com medições, fotos obrigatórias e peças consumidas. | **Comercial e serviços**: ver, incluir, alterar, executar · gestor também excluir, cancelar · gerente também aprovar |
| **Faturamento de serviços**<br>`/servicos/faturamento` | Faturamento das ordens de serviço aceitas: nota de serviço (NFS-e) ou recibo, com as retenções sugeridas. | **Comercial e serviços**: ver, incluir, alterar, faturar · gestor também excluir, cancelar |
| **Garantias**<br>`/servicos/garantias` | Garantia dos serviços prestados: prazo a partir do aceite e ocorrências com decisão. | **Comercial e serviços**: ver, incluir, alterar · gestor também excluir |
| **Catálogo de serviços**<br>`/servicos/catalogo` | Catálogo dos serviços oferecidos: custo, preço mínimo, tributação, garantia e checklist padrão. | **Comercial e serviços**: ver, incluir, alterar · gestor também excluir |

### Contratos

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Central de contratos**<br>`/contratos/central` | Visão geral dos contratos: vigentes, vencendo, reajustes previstos, assinaturas pendentes e valores comprometidos. | **Jurídico e contratos**: ver, incluir, alterar, faturar · gestor também excluir, cancelar · gerente também aprovar, assinar · diretor também encerrar |
| **Cadastro e minuta**<br>`/contratos/contratos` | Cadastro do contrato e da minuta: partes, cláusulas da biblioteca, revisão jurídica e versões. | **Jurídico e contratos**: ver, incluir, alterar, faturar · gestor também excluir, cancelar · gerente também aprovar, assinar · diretor também encerrar |
| **Cláusulas e obrigações**<br>`/contratos/obrigacoes` | Biblioteca de cláusulas e as obrigações de cada contrato: responsável, prazo, entrega com evidência e multa. | **Jurídico e contratos**: ver, incluir, alterar · gestor também excluir |
| **Aprovação e assinatura**<br>`/contratos/assinaturas` | Aprovação do contrato pelas áreas e assinatura pelos signatários, em ordem ou em paralelo. | **Jurídico e contratos**: ver, incluir, alterar, faturar · gestor também excluir, cancelar · gerente também aprovar, assinar · diretor também encerrar |
| **Aditivos**<br>`/contratos/aditivos` | Aditivos de prazo, valor ou escopo (limite de 25%), gerando nova versão do contrato. | **Jurídico e contratos**: ver, incluir, alterar · gestor também excluir · gerente também aprovar |
| **Reajuste e indexadores**<br>`/contratos/reajustes` | Reajuste do contrato por índice (IPCA, IGP-M, INPC) ou percentual fixo, na data de aniversário. | **Jurídico e contratos**: ver, incluir, alterar · gestor também excluir · gerente também aprovar |
| **Medições contratuais**<br>`/contratos/medicoes` | Medições do que foi executado no contrato, com retenções e multas. O gestor aceita e o título vai para o financeiro. | **Jurídico e contratos**: ver, incluir, alterar, faturar · gestor também excluir · gerente também aprovar |
| **Renovações e vencimentos**<br>`/contratos/renovacoes` | Contratos perto do vencimento: prazo de aviso, renovação automática ou decidida, e alertas. | **Jurídico e contratos**: ver, incluir, alterar · gestor também excluir |
| **Garantias e seguros**<br>`/contratos/garantias` | Garantias do contrato (caução, seguro-garantia, fiança): validade, substituição, liberação e execução. | **Jurídico e contratos**: ver, incluir, alterar, executar · gestor também excluir |
| **Rescisão contratual**<br>`/contratos/rescisoes` | Rescisão do contrato: cálculo da multa sobre o saldo não executado, pendências e aprovação jurídica. | **Jurídico e contratos**: ver, incluir, alterar · gestor também excluir · gerente também aprovar, efetivar |

### Jurídico

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Processos judiciais**<br>`/juridico/processos` | Processos judiciais da empresa: prazos, audiências, valores em risco e provisão contábil. | **Jurídico e contratos**: ver, incluir, alterar · gestor também excluir · diretor também provisionar, encerrar |
| **Procurações**<br>`/juridico/procuracoes` | Procurações emitidas pela empresa: poderes, validade e revogação. | **Jurídico e contratos**: ver, incluir, alterar · gestor também excluir · diretor também revogar |

## Compras

Da requisição à nota do fornecedor: cotação, aprovação, pedido, recebimento e fornecedores.

### Requisição e cotação

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Requisições de compra**<br>`/compras/requisicoes` | Requisições de compra das áreas: o que precisa ser comprado, para quando e para qual centro de custo. Acompanhe cada uma até virar ordem de compra. | **Compras**: ver, incluir, alterar, concluir, emitir · gestor também excluir, cancelar · gerente também aprovar · diretor também reabrir |
| **Fila de requisições**<br>`/compras/fila` | Fila de trabalho do comprador: requisições por prioridade e prazo, atribuição de comprador e junção de pedidos parecidos. | **Compras**: ver, alterar · gestor também triar · diretor também consolidar |
| **Triagem e validação**<br>`/compras/triagem` | Conferência da requisição antes de comprar: há saldo em estoque, contrato vigente ou orçamento? Decide entre comprar, atender pelo estoque ou devolver. | **Compras**: ver, alterar · gestor também triar · diretor também consolidar |
| **Solicitação de cotação (RFQ)**<br>`/compras/rfq` | Pedido de cotação (RFQ) aos fornecedores convidados, com critérios de escolha e número mínimo de propostas. | **Compras**: ver, incluir, alterar, enviar, negociar · gestor também excluir, cancelar · gerente também adjudicar |
| **Propostas recebidas**<br>`/compras/propostas` | Propostas recebidas de cada fornecedor: preço, prazo, frete, impostos e validade. | **Compras**: ver, incluir, alterar, enviar, negociar · gestor também excluir, cancelar · gerente também adjudicar |
| **Mapa comparativo**<br>`/compras/mapa` | Mapa comparativo das propostas com o preço líquido real (impostos, frete, crédito de ICMS) e pontuação, para escolher o vencedor de cada item. | **Compras**: ver, incluir, alterar, enviar, negociar · gestor também excluir, cancelar · gerente também adjudicar |
| **Negociação e rodadas**<br>`/compras/negociacao` | Rodadas de negociação com os fornecedores mais bem colocados. A contraproposta não pode piorar a anterior. | **Compras**: ver, incluir, alterar, enviar, negociar · gestor também excluir, cancelar · gerente também adjudicar |
| **Aprovação da compra**<br>`/compras/aprovacao` | Aprovação das compras pelas alçadas de valor, com aprovação em conjunto quando exigida. Quem pediu não aprova. | **Compras**: ver, incluir, alterar, concluir, emitir · gestor também excluir, cancelar · gerente também aprovar · diretor também reabrir |
| **Compras emergenciais**<br>`/compras/emergenciais` | Compras urgentes sem cotação: exigem justificativa, evidências e aprovação extraordinária de outra pessoa. | **Compras**: ver, incluir, alterar, emitir · gerente também aprovar |
| **Compras compartilhadas**<br>`/compras/compartilhadas` | Compras feitas em conjunto para várias filiais: distribuição, recebimento e rateio do custo. | **Compras**: ver, incluir, receber · gestor também cancelar |

### Pedido e recebimento

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Pedidos e notas de compra**<br>`/compras` | Pedidos e notas de compra: inclusão, aprovação, recebimento, devolução e cancelamento. | **Compras**: ver, incluir, alterar, concluir, faturar, devolver · gestor também excluir, cancelar · gerente também aprovar · diretor também reabrir, encerrar |
| **Acompanhamento de OCs**<br>`/compras/ordens` | Acompanhamento das ordens de compra: confirmação do fornecedor, cobrança de prazo, atrasos e saldo a receber de cada item. | **Compras**: ver, alterar, confirmar · diretor também encerrar |
| **Versões e revisão de OC**<br>`/compras/ordens-versoes` | Histórico de versões da ordem de compra: o que mudou, quando e por quem. | **Compras**: ver, alterar, confirmar · diretor também encerrar |
| **Compras por contrato**<br>`/compras/contratos` | Contratos de fornecimento com saldo, tolerância, reajuste e catálogo. Cada liberação gera uma ordem de compra. | **Compras**: ver, incluir, alterar, reajustar · gestor também excluir · gerente também ativar, liberar · diretor também encerrar |
| **Conferência de recebimento**<br>`/compras/recebimentos` | Conferência do que chegou: item a item, avarias, lote e aceite, que dá entrada no estoque. | **Compras**: ver, incluir · gerente também aceitar · diretor também estornar |
| **Não conformidade de fornecimento**<br>`/compras/nc-fornecimento` | Registro de problemas no fornecimento (material errado, avariado ou fora do prazo), para o fornecedor responder e corrigir. | **Compras**: ver, incluir · gerente também aceitar · diretor também estornar |
| **Notas do fornecedor (três vias)**<br>`/compras/notas` | Notas fiscais do fornecedor conferidas em três vias: pedido, recebimento e nota. | **Compras**: ver, incluir · gestor também cancelar · gerente também decidir, liberar |
| **Gestão de divergências**<br>`/compras/divergencias` | Diferenças entre pedido, recebimento e nota (quantidade, preço, impostos) e a decisão sobre cada uma. A nota conferida gera o título a pagar. | **Compras**: ver, incluir · gestor também cancelar · gerente também decidir, liberar |
| **Devolução ao fornecedor**<br>`/compras/devolucoes` | Devolução de material ao fornecedor: inspeção, autorização, nota de retorno, saída do estoque e crédito ou reposição. | **Compras**: ver, incluir, expedir · gestor também inspecionar, cancelar · gerente também autorizar |
| **Importar XML de NF-e**<br>`/compras/importar-xml` | Importe o XML da NF-e do fornecedor para lançar a nota sem digitar. | **Compras**: ver, importar |

### Fornecedores e resultados

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Painel de compras**<br>`/compras/painel` | Indicadores de compras: fila, cotações, ordens, atrasos, economia obtida e aprovações, com as metas do período. | **Compras**: ver, alterar |
| **Desenvolvimento de fornecedores (convite, scorecard, bloqueio)**<br>`/compras/desenvolvimento-fornecedores` | Ciclo do fornecedor: convite, envio de documentos, qualificação, nota de desempenho (scorecard) e bloqueio. | **Compras**: ver, convidar, scorecard · gestor também revisar, avaliar · gerente também aprovar · diretor também bloquear |
| **Homologação de fornecedores**<br>`/compras/homologacao` | Homologação de fornecedores por categoria, com documentos, validade, dados bancários confirmados e risco. | **Compras**: ver, incluir, alterar · gestor também excluir · gerente também aprovar |
| **Avaliação de fornecedores**<br>`/compras/avaliacao` | Avaliação periódica dos fornecedores por prazo, qualidade, reincidência e preço, com plano de ação ou suspensão. | **Compras**: ver, incluir, alterar, concluir · gestor também excluir |
| **Visão P2P**<br>`/compras/p2p` | Visão de ponta a ponta da compra, da requisição ao pagamento (procure-to-pay), com o que está parado em cada etapa. | **Compras**: ver, incluir, alterar, concluir, emitir · gestor também excluir, cancelar · gerente também aprovar · diretor também reabrir |
| **Savings e resultados**<br>`/compras/savings` | Economia (saving) negociada e realizada em cada compra, validada por outra pessoa. | **Compras**: ver, apurar · gerente também validar |
| **Categorias de compra**<br>`/compras/categorias` | Categorias de compra e o comprador responsável por cada uma. | **Compras**: ver, incluir, alterar · gestor também excluir |
| **Alçadas de aprovação**<br>`/compras/alcadas` | Alçadas de aprovação de compras: faixas de valor e quem aprova em cada uma. | **Compras**: ver, incluir, alterar · gestor também excluir |

## Estoque e logística

Saldos e movimentação, armazém (WMS), inventário, reposição e transporte.

### Consultas

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Painel de estoque**<br>`/estoque/painel` | Visão geral do estoque: saldo, reservado, bloqueado, validade a vencer, itens abaixo do mínimo, em trânsito e pendências. | **Estoque e logística**: só consulta |
| **Saldos**<br>`/estoque/saldos` | Saldo de cada produto por local: físico, reservado, bloqueado e disponível. | **Estoque e logística**: só consulta |
| **Kardex**<br>`/estoque/kardex` | Extrato de movimentações de um produto (kardex): cada entrada e saída com data, documento e custo. | **Estoque e logística**: só consulta |
| **Valorização**<br>`/estoque/valorizacao` | Valor do estoque por local e reavaliação do custo, aprovada e contabilizada. | **Estoque e logística**: ver, incluir, alterar · gerente também aprovar |
| **Lotes e rastreabilidade**<br>`/estoque/lotes` | Lotes com validade e bloqueio. Rastreia de onde o lote veio e para onde foi. | **Estoque e logística**: ver, incluir, alterar · diretor também bloquear |
| **Números de série**<br>`/estoque/series` | Números de série dos produtos, com situação, garantia e histórico de cada unidade. | **Estoque e logística**: ver, incluir, alterar · diretor também bloquear |

### Movimentação

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Entrada de materiais**<br>`/estoque/entradas` | Entrada de materiais no armazém: conferência sem ver a quantidade esperada, lote ou série e guarda no endereço. | **Estoque e logística**: ver, incluir, alterar, armazenar · gestor também conferir, cancelar · diretor também estornar |
| **Requisição de consumo**<br>`/estoque/requisicoes` | Pedidos de material para consumo interno, aprovados por outra pessoa e baixados no centro de custo. | **Estoque e logística**: ver, incluir, alterar, atender · gestor também cancelar · gerente também aprovar · diretor também estornar |
| **Ajustes e transferências**<br>`/estoque/movimentos` | Ajustes e transferências internas de estoque. | **Estoque e logística**: ver, incluir, alterar, concluir, faturar, devolver · gestor também excluir, cancelar · gerente também aprovar · diretor também reabrir, encerrar |
| **Transferência entre filiais**<br>`/estoque/transferencias-filiais` | Transferência de estoque entre filiais, com o material em trânsito até o recebimento. | **Estoque e logística**: ver, incluir, alterar, expedir, receber · gestor também cancelar · gerente também autorizar |
| **Reservas**<br>`/estoque/reservas` | Reservas de saldo para pedidos ou ordens, com prioridade e expiração automática. | **Estoque e logística**: ver, incluir, alterar · gerente também liberar |
| **Consignação**<br>`/estoque/consignacoes` | Materiais em consignação, recebidos ou enviados: remessa, retorno, faturamento e saldo. | **Estoque e logística**: ver, incluir, movimentar, alterar |

### Armazém (WMS)

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Endereçamento**<br>`/estoque/enderecos` | Endereços do armazém (zonas e posições), com capacidade e bloqueio. | **Estoque e logística**: ver, incluir, alterar, movimentar · gestor também excluir · diretor também bloquear |
| **Conferência física**<br>`/estoque/conferencias` | Contagem física sem ver o saldo do sistema, com recontagem da divergência e aceite por outra pessoa. | **Estoque e logística**: ver, incluir, contar, finalizar · gerente também aceitar |
| **Separação (picking)**<br>`/estoque/separacao` | Separação dos itens (picking) por endereço, com sugestão do lote que vence primeiro. | **Estoque e logística**: ver, incluir, alterar, separar · gestor também cancelar |
| **Packing e expedição**<br>`/estoque/expedicao` | Embalagem em volumes, fechamento e expedição, com baixa no estoque e ocorrências de entrega. | **Estoque e logística**: ver, incluir, alterar, expedir · gestor também cancelar · diretor também fechar |
| **Qualidade de recebimento**<br>`/estoque/qualidade` | Inspeção do material recebido. Enquanto não é liberado, fica em quarentena e não aparece como disponível. | **Estoque e logística**: ver, incluir, alterar · gestor também inspecionar · gerente também decidir |
| **Locais de estoque**<br>`/estoque/locais` | Cadastro dos locais de estoque (almoxarifados, depósitos, lojas). | **Estoque e logística**: ver, incluir, alterar · gestor também excluir |

### Inventário e reposição

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Inventário**<br>`/estoque/inventarios` | Inventário rotativo ou geral, com contagem, recontagem e tolerância. | **Estoque e logística**: ver, incluir, alterar, contar · gestor também cancelar · diretor também encerrar |
| **Ajuste de inventário**<br>`/estoque/ajustes` | Ajuste do saldo depois do inventário, aprovado por outra pessoa e contabilizado. | **Estoque e logística**: ver, incluir, alterar · gerente também aprovar |
| **Reposição**<br>`/estoque/reposicao` | Sugestão de reposição pelo estoque mínimo, máximo e ponto de pedido, gerando requisição de compra. | **Estoque e logística**: ver, incluir, alterar, calcular, requisitar |
| **Parâmetros do estoque**<br>`/estoque/parametros` | Regras do estoque e controles de cada produto: lote, série e inspeção obrigatória. | **Estoque e logística**: ver, alterar |

### Logística e transporte

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Painel logístico**<br>`/logistica/painel` | Visão da logística: entregas programadas e atrasadas, containers em trânsito, entrega no prazo e completa (OTIF), ocorrências e custo do mês. | **Estoque e logística**: só consulta |
| **Transportadoras, rotas e trânsito**<br>`/logistica/rotas` | Transportadoras, rotas e tempos de trânsito usados na expedição e nas transferências. | **Estoque e logística**: ver, incluir, alterar · gestor também excluir |
| **Contratação de frete**<br>`/logistica/fretes` | Tabelas de frete por peso, volume e valor, cotação entre transportadoras e contratação justificada. | **Estoque e logística**: ver, incluir, alterar · gestor também excluir, cancelar · gerente também aprovar |
| **Ordens de transporte**<br>`/logistica/ordens` | Ordens de transporte com paradas, notas, conhecimento de transporte (CT-e e MDF-e) e despacho dentro da capacidade do veículo. | **Estoque e logística**: ver, incluir, alterar, despachar · gestor também excluir, cancelar · gerente também aprovar |
| **Roteirização**<br>`/logistica/roteirizacao` | Monta a melhor sequência de entregas respeitando horários e capacidade; aprovada, gera a ordem de transporte. | **Estoque e logística**: ver, incluir, alterar, despachar · gestor também excluir, cancelar · gerente também aprovar |
| **Romaneio de carga**<br>`/logistica/romaneios` | Romaneio da carga: volumes etiquetados, conferência por leitura do código, lacre e assinatura antes de sair. | **Estoque e logística**: ver, incluir, alterar, despachar · gestor também excluir, cancelar · gerente também aprovar |
| **Rastreamento de cargas**<br>`/logistica/rastreamento` | Onde está cada carga: eventos, última posição e previsão de chegada. | **Estoque e logística**: ver, incluir, alterar, despachar · gestor também excluir, cancelar · gerente também aprovar |
| **Consolidação de cargas**<br>`/logistica/consolidacao` | Junta pedidos do mesmo destino numa carga e divide o custo do frete entre eles. | **Estoque e logística**: ver, incluir, alterar, despachar · gestor também excluir, cancelar · gerente também aprovar |
| **Containers**<br>`/logistica/containers` | Containers de importação: capacidade, ocupação e etapas até a liberação aduaneira. | **Estoque e logística**: ver, incluir, alterar · gestor também excluir |
| **Ocorrências de transporte**<br>`/logistica/ocorrencias` | Problemas no transporte (avaria, atraso, extravio): tratativa, impacto no prazo e cobrança da transportadora. | **Estoque e logística**: ver, incluir, alterar · gestor também excluir · diretor também encerrar |
| **Comprovantes de entrega**<br>`/logistica/comprovantes` | Comprovantes de entrega com conferência por item, assinatura e localização. | **Estoque e logística**: ver, incluir, alterar · gestor também excluir · diretor também encerrar |
| **Fretes e custos**<br>`/logistica/custos` | Conferência do frete cobrado (CT-e) contra o previsto, rateio entre pedidos e título a pagar. | **Estoque e logística**: ver, incluir, alterar · gestor também excluir, cancelar · gerente também aprovar |
| **Indicadores de entrega**<br>`/logistica/indicadores` | Indicadores de entrega: no prazo, completas, avarias, devoluções e custo por quilo, por mês e por transportadora. | **Estoque e logística**: só consulta |

## Produção e qualidade

Engenharia e MRP, chão de fábrica, qualidade e manutenção de equipamentos.

### Engenharia e planejamento

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Painel da produção**<br>`/producao/painel` | Visão da fábrica: ordens abertas e atrasadas, sucata, eficiência, paradas, custo e carga de trabalho por centro. | **Produção**: só consulta |
| **Centros de trabalho**<br>`/producao/centros` | Centros de trabalho (máquinas e linhas): capacidade, calendário e custo da hora. | **Produção**: ver, incluir, alterar |
| **Ficha técnica (BOM)**<br>`/producao/fichas` | Ficha técnica (estrutura do produto): componentes, quantidades, perdas e substitutos, com versões. | **Produção**: ver, incluir, alterar · gestor também excluir · gerente também ativar |
| **Roteiro de fabricação**<br>`/producao/roteiros` | Roteiro de fabricação: operações em cada centro, tempos de preparação e de ciclo, e pontos de inspeção. | **Produção**: ver, incluir, alterar · gestor também excluir · gerente também ativar |
| **Plano mestre (MPS)**<br>`/producao/mps` | Plano mestre de produção: o que produzir por semana, conforme a demanda e a capacidade. | **Produção**: ver, incluir, alterar · gestor também cancelar · gerente também firmar · diretor também encerrar |
| **Planejamento de materiais (MRP)**<br>`/producao/mrp` | Cálculo das necessidades de materiais (MRP): gera ordens de produção planejadas e requisições de compra. | **Produção**: ver, alterar, calcular, converter · gestor também cancelar |
| **Parâmetros da produção**<br>`/producao/parametros` | Regras da produção: contas contábeis e tolerâncias. | **Produção**: ver, alterar |

### Chão de fábrica e custos

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Ordem de produção**<br>`/producao/ordens` | Ordem de produção, de planejada a firme, liberada (com reserva dos materiais) e concluída. | **Produção**: ver, incluir, alterar, concluir · gestor também cancelar · gerente também firmar, liberar |
| **Requisição de materiais**<br>`/producao/requisicoes` | Retirada e devolução de materiais da ordem de produção no estoque. Consumo acima do previsto exige justificativa. | **Produção**: ver, incluir, alterar, atender · gestor também cancelar · diretor também estornar |
| **Apontamento de produção**<br>`/producao/apontamentos` | Apontamento do que foi produzido em cada operação: horas, refugo e consumo real. | **Produção**: ver, incluir, alterar · diretor também estornar |
| **Paradas e perdas**<br>`/producao/paradas` | Paradas de máquina e perdas, com custo, encerramento e tratativa. | **Produção**: ver, incluir, alterar, tratar · gestor também cancelar · diretor também encerrar |
| **Inspeção em processo**<br>`/producao/inspecoes` | Inspeção durante a fabricação, com medições comparadas aos limites, que libera a etapa seguinte. | **Produção**: ver, incluir, alterar, registrar · gestor também cancelar |
| **Produto acabado e entrada**<br>`/producao/entradas` | Entrada do produto acabado no estoque, com lote e validade. | **Produção**: ver, incluir · diretor também estornar |
| **Reprocessamento e retrabalho**<br>`/producao/retrabalhos` | Retrabalho de peças com defeito: aprovação de outra pessoa, etapas, inspeção final e baixa da sucata. | **Produção**: ver, incluir, alterar, executar · gestor também cancelar · gerente também aprovar |
| **Custeio industrial**<br>`/producao/custeio` | Custo padrão dos produtos e comparação com o custo real de cada ordem de produção. | **Produção**: ver, incluir, alterar · gerente também aprovar · diretor também estornar |
| **Encerramento da OP**<br>`/producao/encerramento` | Encerramento da ordem de produção: confere pendências, contabiliza a diferença de custo e permite reabrir com motivo. | **Produção**: só consulta · diretor também encerrar, reabrir |

### Qualidade

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Painel da qualidade**<br>`/qualidade/painel` | Visão geral da qualidade: não conformidades, ações corretivas, inspeções e indicadores. | **Qualidade**: só consulta |
| **Plano de controle**<br>`/qualidade/planos` | Plano de controle por produto ou processo: o que medir e os limites aceitos, com aprovação e revisões. | **Qualidade**: ver, incluir, alterar · gestor também revisar · gerente também aprovar |
| **Inspeção de recebimento**<br>`/qualidade/recebimento` | Inspeção do material recebido em quarentena, por pedido e fornecedor. Lote reprovado gera não conformidade. | **Estoque e logística**: ver, incluir, alterar · gestor também inspecionar · gerente também decidir |
| **Inspeção em estoque**<br>`/qualidade/inspecoes` | Inspeções por amostragem no estoque, no processo e no produto final, com bloqueio do lote reprovado. | **Qualidade**: ver, incluir, alterar, concluir · gestor também inspecionar, cancelar |
| **Inspeção de retorno (devoluções)**<br>`/estoque/inspecao-retorno` | Inspeção dos produtos devolvidos por clientes, decidindo se voltam ao estoque, vão para conserto ou são descartados. | **Qualidade**: ver, incluir, alterar, concluir · gestor também inspecionar, cancelar |
| **Não conformidades**<br>`/qualidade/nao-conformidades` | Registro de não conformidades (defeitos e desvios), com gravidade, bloqueio do estoque, evidências e análise. | **Qualidade**: ver, incluir, alterar · gestor também analisar, cancelar · diretor também encerrar |
| **Quarentena e liberação**<br>`/qualidade/quarentenas` | Lotes retidos em quarentena e a decisão de liberar ou reprovar, com laudo e autorização de outra pessoa. | **Qualidade**: ver, incluir, alterar · gestor também cancelar · gerente também decidir |
| **Tratamento da NC (contenção, causa, eficácia)**<br>`/qualidade/tratamento-nc` | Tratamento da não conformidade: contenção imediata, causa raiz e verificação de eficácia. | **Qualidade**: ver, incluir, alterar · gestor também analisar, cancelar · diretor também encerrar |
| **Ação corretiva (CAPA)**<br>`/qualidade/capas` | Ações corretivas e preventivas (CAPA): causa raiz, ações com evidência e verificação por outra pessoa. | **Qualidade**: ver, incluir, alterar, executar · gestor também verificar, cancelar |
| **Eficácia da CAPA**<br>`/qualidade/eficacia-capa` | Verificação, por alguém independente, se a ação corretiva resolveu o problema. | **Qualidade**: ver, incluir, alterar, executar · gestor também verificar, cancelar |
| **Auditorias internas**<br>`/qualidade/auditorias` | Programa e execução das auditorias internas. Cada achado vira não conformidade. | **Qualidade**: ver, incluir, alterar, executar, concluir · gestor também cancelar · diretor também encerrar |
| **Homologação de fornecedores**<br>`/qualidade/homologacoes` | Avaliação da qualidade dos fornecedores, com pontuação e validade, refletida em Compras. | **Qualidade**: ver, incluir, alterar · gestor também avaliar · diretor também suspender |
| **Certificações e calibrações**<br>`/qualidade/calibracoes` | Instrumentos de medição, calibrações e certificações. Instrumento reprovado fica bloqueado. | **Qualidade**: ver, incluir, alterar · gerente também efetivar · diretor também bloquear |
| **Reclamações e garantia**<br>`/qualidade/reclamacoes` | Reclamações de clientes, com prazo conforme a gravidade, tratativa e aceite do cliente. | **Qualidade**: ver, incluir, alterar, responder · gestor também analisar, cancelar · diretor também encerrar |
| **Indicadores e melhorias**<br>`/qualidade/indicadores` | Indicadores da qualidade e custo da não qualidade, com planos de melhoria. | **Qualidade**: ver, incluir, alterar, apurar |

### Manutenção e facilities

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Equipamentos**<br>`/manutencao/equipamentos` | Cadastro dos equipamentos, ligados ao bem patrimonial, com criticidade, garantia e peças compatíveis. | **Manutenção**: ver, incluir, alterar · diretor também inativar |
| **Planos preventivos e calendário**<br>`/manutencao/planos` | Planos de manutenção preventiva e o calendário que gera as ordens automaticamente. | **Manutenção**: ver, incluir, alterar, gerar · gerente também ativar · diretor também suspender, encerrar |
| **Solicitações**<br>`/manutencao/solicitacoes` | Pedidos de manutenção das áreas, com fotos e triagem. Equipamento parado abre registro de parada. | **Manutenção**: ver, incluir, alterar · gestor também cancelar · gerente também aprovar, rejeitar |
| **Ordens de manutenção**<br>`/manutencao/ordens` | Ordens de manutenção com operações, peças reservadas, contrato ou terceiro responsável. | **Manutenção**: ver, incluir, alterar, concluir · gestor também cancelar · gerente também liberar |
| **Execução da OS**<br>`/manutencao/execucao` | Execução da ordem: entrada e saída do técnico, peças consumidas e custo real. Só conclui com teste funcional e inspeção final. | **Manutenção**: ver, executar · diretor também estornar |
| **Paradas de equipamento**<br>`/manutencao/paradas` | Paradas planejadas ou por falha dos equipamentos, com a produção perdida. | **Manutenção**: ver, incluir, alterar · gestor também cancelar · diretor também encerrar |
| **Peças e ferramentas**<br>`/manutencao/pecas` | Peças e ferramentas da manutenção: mínimo por local, saldo reservado e reposição. | **Manutenção**: ver, incluir, alterar, requisitar |
| **Contratos de manutenção**<br>`/manutencao/contratos` | Contratos de manutenção com terceiros: cobertura, prazos de atendimento e medição a pagar. | **Manutenção**: ver, incluir, alterar, medir · gestor também cancelar · gerente também ativar · diretor também encerrar |
| **Inspeção de facilities**<br>`/manutencao/inspecoes` | Inspeções de facilities (prédios e instalações) com checklist, fotos, risco e plano de adequação. | **Manutenção**: ver, incluir, alterar, concluir · gestor também cancelar |
| **Indicadores**<br>`/manutencao/indicadores` | Indicadores da manutenção: tempo médio entre falhas, tempo médio de reparo, disponibilidade, pendências e custo por equipamento. | **Manutenção**: só consulta |
| **Parâmetros**<br>`/manutencao/parametros` | Regras da manutenção: custo da hora e contas contábeis. | **Manutenção**: ver, alterar |

## Projetos e obras

Planejamento do projeto, execução com custos e medições, entrega e encerramento.

### Planejamento

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Portfólio de projetos**<br>`/projetos/portfolio` | Todos os projetos em uma visão: orçado, realizado e comprometido, desvio, avanço, margem e riscos altos. | **Projetos e obras**: só consulta |
| **Cadastro do projeto**<br>`/projetos/cadastro` | Cadastro do projeto com equipe, situação (planejamento, andamento, suspenso, encerrado) e custos por categoria. | **Projetos e obras**: ver, incluir, alterar, iniciar · gestor também excluir, cancelar · diretor também suspender |
| **Estrutura analítica (EAP)**<br>`/projetos/eap` | Estrutura analítica do projeto (EAP): divisão em atividades e subatividades, dependências entre elas e custo dentro do orçamento. | **Projetos e obras**: ver, incluir, alterar, executar · gestor também excluir, cancelar |
| **Cronograma e marcos**<br>`/projetos/cronograma` | Cronograma com datas, folgas, caminho crítico e marcos comprovados por evidência. | **Projetos e obras**: ver, incluir, alterar, atingir · gestor também cancelar |
| **Linha de base do cronograma**<br>`/projetos/linha-base` | Linha de base do cronograma: a versão aprovada do plano, para comparar com o que está acontecendo. | **Projetos e obras**: ver, incluir, alterar, atingir · gestor também cancelar |
| **Contratos e empresas do projeto**<br>`/projetos/vinculos` | Contratos e empresas ligados ao projeto. | **Projetos e obras**: ver, incluir, alterar, iniciar · gestor também excluir, cancelar · diretor também suspender |
| **Alocação de recursos**<br>`/projetos/alocacoes` | Alocação semanal das pessoas nos projetos, respeitando a capacidade de cada uma e sem conflito. | **Projetos e obras**: ver, incluir, alterar, confirmar · gestor também cancelar · diretor também encerrar |
| **Riscos e impedimentos**<br>`/projetos/riscos` | Riscos e impedimentos do projeto, com exposição, plano de ação e mitigação. | **Projetos e obras**: ver, incluir, alterar, tratar · diretor também encerrar |
| **Mudança de escopo**<br>`/projetos/mudancas` | Pedidos de mudança de escopo com impacto em custo, prazo e margem. A aprovação é do patrocinador, não de quem pediu. | **Projetos e obras**: ver, incluir, alterar, submeter · gestor também cancelar · gerente também aprovar, reprovar |

### Execução e custos

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Apontamento de horas**<br>`/projetos/apontamentos` | Horas trabalhadas em cada projeto e atividade. A aprovação é de outra pessoa, e o custo é apropriado ao projeto. | **Projetos e obras**: ver, incluir, alterar, enviar · gerente também aprovar, reprovar · diretor também estornar |
| **Despesas do projeto**<br>`/projetos/despesas` | Despesas do projeto, comprometidas e lançadas, que geram título a pagar. | **Projetos e obras**: ver, incluir, alterar, lancar · gestor também cancelar · gerente também aprovar |
| **Consumo de material**<br>`/projetos/consumos` | Material retirado do estoque para a obra ou projeto. | **Projetos e obras**: ver, incluir, alterar, baixar · gestor também cancelar · diretor também estornar |
| **Medição de obra e contrato**<br>`/projetos/medicoes` | Medição do que foi executado na obra ou contrato, com acumulado e saldo. Aprovada pelo fiscal, gera título a receber. | **Projetos e obras**: ver, incluir, alterar, enviar, faturar · gestor também cancelar · gerente também aprovar, reprovar |
| **Competências da equipe (elegibilidade)**<br>`/projetos/requisitos-competencia` | Competências que a equipe do projeto precisa ter, para saber quem está apto a ser alocado. | **Projetos e obras**: ver, incluir · gestor também cancelar |

### Engenharia Bontempo

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Início da engenharia**<br>`/engenharia` | Página inicial da engenharia de projetos Bontempo: contratos, agenda e pendências do dia. | **Engenharia de projetos**: ver, incluir, alterar · gestor também ver todos · gerente também incluir, alterar |
| **Contratos e ambientes**<br>`/engenharia/contratos` | Contratos vindos do comercial e os ambientes de cada um (cozinha, closet etc.), com documentos, checklist e situação. | **Engenharia de projetos**: ver, incluir, alterar · gestor também ver todos · gerente também incluir, alterar |
| **Agenda de vistorias e medições**<br>`/engenharia/agenda` | Calendário de vistorias e medições, com os pedidos ainda não confirmados. | **Engenharia de projetos**: só consulta · gestor também confirmar, reagendar |
| **Conferência (painel do líder)**<br>`/engenharia/conferencia` | Painel do líder da conferência: distribuição das visitas entre os conferentes e acompanhamento da equipe. | **Engenharia de projetos**: só consulta · gestor também confirmar, reagendar |
| **Minhas visitas (execução)**<br>`/engenharia/minhas-visitas` | Visitas do conferente: execução da vistoria ou medição, com fotos e evidências. | **Engenharia de projetos**: a partir de gestor: ver, executar |
| **Desenvolvimento técnico e revisões**<br>`/engenharia/desenvolvimento` | Desenvolvimento técnico do projeto: revisões do projetista, conferência por outra pessoa, liberação e aceite do cliente. | **Engenharia de projetos**: ver, desenvolver, aceite · gestor também conferir · gerente também desenvolver, liberar, aceite |
| **Aprovações da gerência**<br>`/engenharia/aprovacoes` | Aprovações da gerência de engenharia: exceções, liberações e lotes. | **Engenharia de projetos**: a partir de gerente: ver, aprovar |
| **Alterações de projeto**<br>`/engenharia/alteracoes` | Alterações pedidas no projeto depois de aprovado, com análise e decisão. | **Engenharia de projetos**: ver, incluir · gestor também alterar |
| **Desvios de processo**<br>`/engenharia/desvios` | Desvios de processo registrados na engenharia e a tratativa de cada um. | **Engenharia de projetos**: a partir de gestor: só consulta · gerente também incluir, alterar |
| **Indicadores da engenharia**<br>`/engenharia/indicadores` | Indicadores da engenharia: prazos, retrabalho, produtividade e pendências. | **Engenharia de projetos**: a partir de gestor: só consulta |
| **Projetistas, eletros e checklist**<br>`/engenharia/cadastros` | Cadastros de apoio: projetistas, eletrodomésticos e itens do checklist. | **Engenharia de projetos**: ver, incluir · gerente também incluir, alterar |
| **Configurações da agenda**<br>`/engenharia/configuracoes` | Configurações da agenda: horários, capacidade e regras de agendamento. | **Engenharia de projetos**: só consulta · diretor também alterar |
| **Auditoria da engenharia**<br>`/engenharia/auditoria` | Histórico completo de quem fez o quê na engenharia. | **Engenharia de projetos**: a partir de diretor: só consulta |

### Entrega e encerramento

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Entrega e aceite**<br>`/projetos/entregas` | Entrega do projeto ao cliente, com etapas de conferência, termo assinado e ressalvas. | **Projetos e obras**: ver, incluir, alterar, registrar · gestor também cancelar · gerente também aceitar, recusar |
| **Entregáveis: versões e aceite técnico**<br>`/projetos/entregas-versoes` | Versões de cada entregável e o aceite técnico interno antes de ir ao cliente. Quem entregou não faz o próprio aceite. | **Projetos e obras**: ver, incluir, alterar, registrar · gestor também cancelar · gerente também aceitar, recusar |
| **Encerramento do projeto**<br>`/projetos/encerramento` | Encerramento do projeto com receita, custo e margem finais, pendências e lições aprendidas. | **Projetos e obras**: ver, incluir, alterar, submeter · gerente também aprovar, reprovar |
| **Parâmetros e importação**<br>`/projetos/parametros` | Regras do módulo de projetos e importação de dados. | **Projetos e obras**: ver, alterar |

## Marketing, showroom e inovação

Marketing e eventos, showroom e amostras, desenvolvimento de produtos, PMO, inovação, processos e mudanças de TI.

### Visão geral

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Todas as telas da expansão**<br>`/expansao` | Índice de todas as telas da expansão (marketing, showroom, produtos, PMO, inovação, processos e TI), com o que está pendente em cada uma. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |

### Marketing e eventos

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Campanhas multimarcas**<br>`/expansao/campanha` | Campanhas de marketing de várias marcas: objetivo, público, peças, orçamento e aprovação de outra pessoa. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Calendário editorial**<br>`/expansao/pauta_editorial` | Calendário de publicações e conteúdos por canal e data. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Eventos para arquitetos**<br>`/expansao/evento_marketing` | Eventos para arquitetos e parceiros: convidados, presença, custos e resultado. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Segmentos e jornadas**<br>`/expansao/segmento` | Segmentos de clientes e as jornadas de comunicação de cada um. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Materiais e identidade**<br>`/expansao/material_marca` | Materiais de marca e identidade visual aprovados para uso. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Análise de campanha**<br>`/expansao/analise_campanha` | Resultado das campanhas: alcance, leads gerados, vendas e retorno sobre o investimento. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |

### Operação de showroom

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Agenda do showroom**<br>`/expansao/agenda_showroom` | Agenda do showroom: visitas de clientes e arquitetos marcadas por horário. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Mapa do showroom**<br>`/expansao/peca_showroom` | Mapa do showroom: quais peças estão expostas e onde. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Amostras**<br>`/expansao/amostra` | Cadastro das amostras (acabamentos, tecidos, materiais) disponíveis. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Empréstimo de amostras**<br>`/expansao/emprestimo_amostra` | Empréstimo de amostras a clientes e arquitetos, com prazo de devolução. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Atendimento consultivo**<br>`/expansao/atendimento_consultivo` | Registro dos atendimentos consultivos no showroom e o encaminhamento ao comercial. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Inspeção de loja**<br>`/expansao/inspecao_loja` | Inspeção periódica da loja com checklist (exposição, limpeza, iluminação) e pendências. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Experiência presencial**<br>`/expansao/experiencia_presencial` | Pesquisa da experiência do cliente na visita presencial. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |

### Produtos e PLM

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Portfólio de desenvolvimento**<br>`/expansao/portfolio_produto` | Portfólio de produtos em desenvolvimento e a etapa de cada um. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Briefing de produto**<br>`/expansao/briefing_produto` | Briefing de um novo produto: objetivo, público, requisitos e custo-alvo. Quem escreveu não aprova. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Protótipos e ensaios**<br>`/expansao/prototipo` | Protótipos e ensaios, com os resultados de cada teste. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Mudança de engenharia (ECO)**<br>`/expansao/eco` | Pedido de mudança de engenharia (ECO) em um produto existente. Quem pediu não aprova. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Homologação de solução**<br>`/expansao/homologacao_solucao` | Homologação da solução técnica antes de ir para produção. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Lançamento e portfólio**<br>`/expansao/lancamento` | Lançamento do produto e sua entrada no portfólio de vendas. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |

### PMO e estratégia

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Portfólio estratégico**<br>`/expansao/iniciativa` | Portfólio de iniciativas estratégicas, com prioridade, patrocinador e situação. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Escritório de projetos**<br>`/expansao/metodologia_pmo` | Metodologia do escritório de projetos (PMO): etapas, modelos e padrões. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Capacidade de equipes**<br>`/expansao/capacidade_equipe` | Capacidade das equipes frente às iniciativas, para não sobrecarregar ninguém. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Riscos de portfólio**<br>`/expansao/risco_portfolio` | Riscos do portfólio de iniciativas e o tratamento de cada um. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Benefícios e resultados**<br>`/expansao/beneficio` | Benefícios prometidos pelas iniciativas e o resultado realmente alcançado. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |

### Inovação e melhoria

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Banco de ideias**<br>`/expansao/ideia` | Banco de ideias dos colaboradores, com avaliação e encaminhamento. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Experimentos**<br>`/expansao/experimento` | Experimentos para testar uma ideia, com hipótese, métrica e resultado. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Pilotos e validação**<br>`/expansao/piloto` | Pilotos e validação antes de expandir. O responsável pelo piloto não o autoriza. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Gestão de mudanças internas**<br>`/expansao/mudanca_interna` | Gestão de mudanças internas: comunicação, treinamento e adesão. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Melhoria contínua**<br>`/expansao/melhoria` | Melhorias contínuas nos processos, com ganho medido. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Lições aprendidas**<br>`/expansao/licao_aprendida` | Lições aprendidas de projetos e iniciativas, para consulta futura. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |

### Processos e TI

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Redesenho de processos (BPM)**<br>`/expansao/redesenho_processo` | Redesenho de processos (BPM): como é hoje, como deve ser e a estabilização, declarada pelo dono do processo. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |
| **Mudança e liberação de TI**<br>`/expansao/mudanca_ti` | Pedidos de mudança e liberação em sistemas de TI. Quem solicitou não autoriza. | **Expansão (marketing, showroom, PLM, PMO, TI)**: ver, incluir, alterar, executar · gerente também aprovar |

## Financeiro

Contas a pagar e a receber, caixa e bancos, cobrança e tesouraria.

### Contas a pagar e receber

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Painel financeiro**<br>`/financeiro/painel` | Visão do dia no financeiro: saldo disponível, posição em 7 dias, inadimplência, a receber e a pagar. | **Financeiro e tesouraria**: ver, incluir, alterar, baixar, importar, acordo · gestor também cancelar · gerente também aprovar · diretor também estornar |
| **Contas a receber**<br>`/financeiro/receber` | Títulos a receber de clientes: inclusão, baixa, renegociação e a ficha completa de cada título. | **Financeiro e tesouraria**: ver, incluir, alterar, baixar, importar, acordo · gestor também cancelar · gerente também aprovar · diretor também estornar |
| **Contas a pagar**<br>`/financeiro/pagar` | Títulos a pagar a fornecedores: inclusão, aprovação, baixa e a ficha completa de cada título. | **Financeiro e tesouraria**: ver, incluir, alterar, baixar, importar, acordo · gestor também cancelar · gerente também aprovar · diretor também estornar |
| **Bloqueio de pagamento de título**<br>`/financeiro/bloqueios-pagamento` | Bloqueio de pagamento de um título (por disputa ou pendência). Quem bloqueou não libera. | **Financeiro e tesouraria**: ver, incluir, alterar, baixar, importar, acordo · gestor também cancelar · gerente também aprovar · diretor também estornar |
| **Aprovações financeiras**<br>`/financeiro/aprovacoes` | Aprovações financeiras: estornos, acordos e baixas em lote, sempre por outra pessoa. | **Financeiro e tesouraria**: ver, incluir, alterar, baixar, importar, acordo · gestor também cancelar · gerente também aprovar · diretor também estornar |
| **Baixa com alocação**<br>`/financeiro/alocacao` | Baixa de um valor recebido ou pago distribuído entre vários títulos. | **Financeiro e tesouraria**: ver, incluir, alterar, baixar, importar, acordo · gestor também cancelar · gerente também aprovar · diretor também estornar |
| **Encontro de contas**<br>`/financeiro/encontros` | Encontro de contas: compensa o que você deve a um parceiro com o que ele deve a você. | **Financeiro e tesouraria**: ver, incluir, alterar, baixar, importar, acordo · gestor também cancelar · gerente também aprovar · diretor também estornar |
| **Adiantamentos**<br>`/financeiro/adiantamentos` | Adiantamentos a fornecedores e de clientes: saldo, compensação e devolução. | **Financeiro e tesouraria**: ver, incluir, alterar, baixar, importar, acordo · gestor também cancelar · gerente também aprovar · diretor também estornar |
| **Renegociação**<br>`/financeiro/renegociacao` | Renegociação de dívidas: simulação, aprovação e novo acordo de parcelas. | **Financeiro e tesouraria**: ver, incluir, alterar, baixar, importar, acordo · gestor também cancelar · gerente também aprovar · diretor também estornar |
| **Aging**<br>`/financeiro/aging` | Títulos por faixa de atraso (a vencer, 1 a 30 dias, 31 a 60...), para cobrança e análise de risco. | **Financeiro e tesouraria**: ver, incluir, alterar, baixar, importar, acordo · gestor também cancelar · gerente também aprovar · diretor também estornar |
| **Pagamentos recorrentes**<br>`/financeiro/recorrentes` | Pagamentos que se repetem (aluguel, assinaturas), com reajuste automático no aniversário. | **Financeiro e tesouraria**: ver, incluir, alterar, gerar |
| **Prestação de contas**<br>`/financeiro/prestacoes` | Prestação de contas de adiantamentos a funcionários, aprovada por outra pessoa. | **Financeiro e tesouraria**: ver, incluir · gerente também aprovar |
| **Empréstimos e financiamentos**<br>`/financeiro/emprestimos` | Empréstimos e financiamentos com tabela Price ou SAC e correção pelo índice. | **Financeiro e tesouraria**: ver, incluir · gestor também cancelar |

### Caixa e bancos

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Caixa e tesouraria**<br>`/financeiro/caixa` | Caixa físico: suprimento, sangria e fechamento por operador. | **Financeiro e tesouraria**: ver, incluir, conciliar, transferir · diretor também estornar |
| **Programação de pagamentos**<br>`/financeiro/programacao` | Programação dos pagamentos por data e prioridade, antes de ir para o banco. | **Financeiro e tesouraria**: ver, incluir, executar · gestor também cancelar |
| **Extrato de caixa**<br>`/financeiro/extrato` | Extrato de movimentação de cada conta ou caixa. | **Financeiro e tesouraria**: ver, incluir, conciliar, transferir · diretor também estornar |
| **Fluxo de caixa**<br>`/financeiro/fluxo` | Fluxo de caixa realizado e previsto, com a posição bancária conciliada. | **Financeiro e tesouraria**: só consulta |
| **Contas bancárias**<br>`/financeiro/contas` | Cadastro das contas bancárias e caixas. | **Financeiro e tesouraria**: ver, incluir, alterar · gestor também excluir · diretor também fechar |
| **Fábrica de pagamentos**<br>`/bancario/pagamentos` | Fábrica de pagamentos: monta lotes (boleto, Pix, TED), aprovação por outra pessoa e geração da remessa ao banco. | **Financeiro e tesouraria**: ver, incluir, importar, conciliar · gestor também cancelar · gerente também aprovar · diretor também transmitir |
| **Retornos e conciliação**<br>`/bancario/retornos` | Retornos do banco: pagamentos confirmados, rejeitados e reprocessamentos. | **Financeiro e tesouraria**: ver, incluir, importar, conciliar · gestor também cancelar · gerente também aprovar · diretor também transmitir |
| **Conciliação bancária (OFX)**<br>`/bancario/conciliacao` | Conciliação do extrato bancário (OFX) com os lançamentos do sistema, com sugestões automáticas. | **Financeiro e tesouraria**: ver, incluir, conciliar, transferir · diretor também estornar |
| **Convênios e favorecidos**<br>`/bancario/convenios` | Convênios com os bancos e cadastro dos favorecidos, com dados bancários conferidos. | **Financeiro e tesouraria**: ver, incluir, alterar · gestor também excluir · gerente também aprovar |
| **Canais com o banco (SFTP, API, Open Finance)**<br>`/bancario/canais` | Canais de comunicação com os bancos (SFTP, API, Open Finance). Configuração técnica. | **Financeiro e tesouraria**: ver, incluir, alterar · gestor também excluir |

### Cobrança

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Cobrança e inadimplência**<br>`/financeiro/cobranca` | Cobrança de clientes em atraso e acompanhamento da inadimplência. | **Financeiro e tesouraria**: ver, incluir |
| **Boletos**<br>`/cobranca/boletos` | Emissão de boletos e troca de arquivos de remessa e retorno com o banco. | **Financeiro e tesouraria**: ver, incluir, importar · gestor também cancelar · diretor também transmitir |
| **Recebimento Pix**<br>`/cobranca/pix` | Cobranças por Pix (QR Code) e a confirmação do recebimento. | **Financeiro e tesouraria**: ver, incluir, baixar · gestor também cancelar |
| **Cartões e adquirentes**<br>`/cobranca/cartoes` | Vendas no cartão e conciliação com as adquirentes (maquininhas). | **Financeiro e tesouraria**: ver, incluir, alterar, baixar · gestor também cancelar |
| **Convênios de cobrança**<br>`/cobranca/convenios` | Convênios de cobrança com os bancos. | **Financeiro e tesouraria**: ver, incluir, alterar · gestor também excluir |

### Tesouraria

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Posição e fluxo projetado**<br>`/tesouraria/posicao` | Posição de caixa do dia e projeção dos próximos dias. | **Financeiro e tesouraria**: só consulta |
| **Aplicações financeiras**<br>`/tesouraria/aplicacoes` | Aplicações financeiras: valores aplicados, rendimento e resgates. | **Financeiro e tesouraria**: ver, incluir, alterar · gestor também excluir |
| **Câmbio e variação cambial**<br>`/tesouraria/cambio` | Contratos de câmbio e cálculo da variação cambial. | **Financeiro e tesouraria**: ver, incluir, alterar · gestor também excluir |
| **Cessão e antecipação**<br>`/tesouraria/recebiveis` | Cessão e antecipação de recebíveis (duplicatas, cartões) com o custo da operação. | **Financeiro e tesouraria**: ver, incluir, alterar · gestor também excluir |
| **Intercompany e pooling**<br>`/tesouraria/intercompany` | Pagamentos entre as empresas do grupo e centralização de caixa (cash pooling). | **Financeiro e tesouraria**: ver, incluir, alterar · gestor também excluir |
| **Garantias**<br>`/tesouraria/garantias` | Garantias prestadas e recebidas (fianças, avais), com validade. | **Financeiro e tesouraria**: ver, incluir, alterar · gestor também excluir |
| **Índices, pós-fixado e reajuste**<br>`/tesouraria/indices` | Índices econômicos (IPCA, IGP-M, CDI...) usados para corrigir empréstimos e reajustar recorrentes. | **Financeiro e tesouraria**: ver, incluir, alterar · gestor também excluir |
| **Régua de cobrança**<br>`/tesouraria/regua` | Régua de cobrança: avisos e ações automáticas antes e depois do vencimento. | **Financeiro e tesouraria**: ver, incluir, alterar · gestor também excluir |
| **Fechamento financeiro**<br>`/tesouraria/fechamento` | Fechamento financeiro do dia e do período. Só reabre com motivo. | **Financeiro e tesouraria**: ver, incluir, alterar · gestor também excluir · diretor também reabrir |

### Parâmetros financeiros

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Tipos de documento**<br>`/financeiro/tipos-documento` | Tipos de documento financeiro (boleto, nota, recibo...) e suas regras. | **Financeiro e tesouraria**: ver, incluir, alterar · gestor também excluir |
| **Parâmetros**<br>`/financeiro/parametros` | Regras gerais do financeiro. | **Financeiro e tesouraria**: ver, incluir, alterar · gestor também excluir |

## Contabilidade e controladoria

Lançamentos e fechamento, relatórios contábeis, orçamento, custos e patrimônio.

### Lançamentos e fechamento

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Painel contábil**<br>`/contabil/painel` | Visão da contabilidade: períodos abertos, lançamentos pendentes e principais saldos. | **Contabilidade e controladoria**: só consulta |
| **Lançamentos**<br>`/contabil/lancamentos` | Lançamentos contábeis manuais e os gerados pelos outros módulos. | **Contabilidade e controladoria**: ver, incluir · diretor também estornar |
| **Lotes de contabilização**<br>`/contabil/lotes` | Lotes de lançamentos: confere antes de gravar e grava tudo ou nada. | **Contabilidade e controladoria**: ver, incluir · diretor também estornar |
| **Provisões e competência**<br>`/contabil/competencia` | Provisões e apropriação mensal por competência (por exemplo, seguros e férias), sem duplicar. | **Contabilidade e controladoria**: ver, incluir · diretor também estornar |
| **Conciliação contábil**<br>`/contabil/conciliacao` | Conciliação dos saldos contábeis com clientes, fornecedores, bancos e estoque. Pendência não é forçada no fechamento. | **Contabilidade e controladoria**: só consulta |
| **Fechamento contábil**<br>`/contabil/fechamento` | Fechamento contábil do mês. Período fechado só reabre com motivo. | **Contabilidade e controladoria**: ver, alterar, apurar |
| **Períodos e apuração**<br>`/contabil/periodos` | Períodos contábeis e apuração do resultado. | **Contabilidade e controladoria**: ver, alterar, apurar |

### Relatórios contábeis

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Balancete**<br>`/contabil/balancete` | Balancete: saldos de todas as contas no período. | **Contabilidade e controladoria**: só consulta |
| **Razão**<br>`/contabil/razao` | Razão: lançamentos de uma conta, um a um. | **Contabilidade e controladoria**: só consulta |
| **DRE**<br>`/contabil/dre` | Demonstração do resultado (DRE): receitas, custos, despesas e lucro. | **Contabilidade e controladoria**: só consulta |
| **Balanço patrimonial**<br>`/contabil/balanco` | Balanço patrimonial: ativos, passivos e patrimônio líquido. | **Contabilidade e controladoria**: só consulta |
| **DFC, DMPL, Diário e ECD**<br>`/contabil/demonstracoes` | Demonstrações e livros oficiais: fluxo de caixa (DFC), mutações do patrimônio (DMPL), livro diário e ECD. | **Contabilidade e controladoria**: só consulta |
| **Consolidação**<br>`/contabil/consolidacao` | Consolidação dos números das empresas do grupo, eliminando as operações entre elas. | **Contabilidade e controladoria**: só consulta |
| **Espelhos intercompany**<br>`/contabil/espelhos` | Lançamentos espelhados entre as empresas do grupo, para que as duas pontas batam. | **Contabilidade e controladoria**: só consulta |
| **Orçado x realizado**<br>`/contabil/orcamento` | Comparação do orçado com o realizado contábil. | **Contabilidade e controladoria**: ver, alterar |

### Plano de contas e integração

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Plano de contas**<br>`/contabil/plano` | Plano de contas da empresa e o plano referencial exigido pela Receita. | **Contabilidade e controladoria**: ver, incluir, alterar · gestor também excluir |
| **Centros de custo**<br>`/contabil/centros-custo` | Cadastro dos centros de custo. | **Contabilidade e controladoria**: ver, incluir, alterar · gestor também excluir |
| **Históricos padrão**<br>`/contabil/historicos` | Textos padrão usados nos lançamentos contábeis. | **Contabilidade e controladoria**: ver, incluir, alterar · gestor também excluir |
| **Dimensões de análise**<br>`/contabil/dimensoes` | Dimensões livres para analisar os lançamentos (por exemplo, projeto ou canal). | **Contabilidade e controladoria**: ver, incluir, alterar · gestor também excluir |
| **Reconhecimento de receita**<br>`/contabil/receitas` | Reconhecimento de receita conforme a entrega do contrato (norma CPC 47). | **Contabilidade e controladoria**: ver, incluir, alterar · gestor também excluir |
| **Eventos de baixa e encargos**<br>`/contabil/eventos-baixa` | Como baixas, juros, multas e descontos são contabilizados. | **Contabilidade e controladoria**: ver, incluir, alterar · gestor também excluir |
| **Eventos de integração**<br>`/contabil/eventos` | Regras de contabilização automática dos documentos dos outros módulos. | **Contabilidade e controladoria**: ver, incluir, alterar · gestor também excluir |
| **Parâmetros de integração**<br>`/contabil/parametros` | Regras de integração entre os módulos e a contabilidade. | **Contabilidade e controladoria**: ver, incluir, alterar · gestor também excluir |

### Controladoria

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Orçamento empresarial**<br>`/controladoria/orcamento` | Orçamento da empresa por ano e cenário: natureza, centro de custo e mês, com remanejamentos e orçado x realizado. | **Contabilidade e controladoria**: ver, incluir, alterar · gestor também excluir · gerente também aprovar |
| **Propostas orçamentárias**<br>`/controladoria/propostas` | Pedidos de verba dos centros de custo, com justificativa. Quem pediu não decide. | **Contabilidade e controladoria**: ver, incluir, alterar · gestor também excluir · gerente também aprovar |
| **Rentabilidade por segmento**<br>`/controladoria/rentabilidade` | Margem por centro de custo ou segmento, com rateio dos custos indiretos. | **Contabilidade e controladoria**: ver, incluir, alterar · gestor também excluir · gerente também aprovar |
| **CAPEX**<br>`/controladoria/capex` | Projetos de investimento (CAPEX) com retorno (VPL, TIR, payback), fases e valores realizados. | **Contabilidade e controladoria**: ver, incluir, alterar · gestor também excluir · gerente também aprovar |
| **Custos e rateios**<br>`/controladoria/rateios` | Rateio de custos entre centros, lançado na contabilidade uma vez por mês. | **Contabilidade e controladoria**: ver, incluir, alterar · gestor também excluir |
| **Metas e indicadores**<br>`/controladoria/indicadores` | Metas mensais e indicadores com tolerância, apurados pela DRE, pela inadimplência ou informados à mão. | **Contabilidade e controladoria**: ver, incluir, alterar · gestor também excluir |

### Patrimônio

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Painel patrimonial**<br>`/patrimonio/painel` | Visão do patrimônio: valor dos bens, depreciação, bens ociosos, seguros a vencer e pendências. | **Patrimônio**: só consulta |
| **Bens**<br>`/patrimonio/bens` | Ficha de cada bem: plaqueta, responsável, local, valor, depreciação, seguros e manutenções. | **Patrimônio**: ver, incluir, alterar, baixar · diretor também estornar |
| **Aquisição e incorporação**<br>`/patrimonio/aquisicoes` | Entrada de bens no patrimônio pela nota, avulsa ou por obra, com aprovação de outra pessoa. | **Patrimônio**: ver, incluir, alterar, enviar · gestor também cancelar · gerente também aprovar, rejeitar · diretor também estornar |
| **Plano de depreciação**<br>`/patrimonio/planos` | Planos de depreciação: método, vida útil e contas contábeis. | **Patrimônio**: ver, incluir, alterar, apontar · diretor também encerrar |
| **Cálculo de depreciação**<br>`/patrimonio/depreciacao` | Cálculo mensal da depreciação, com lançamento contábil. | **Patrimônio**: ver, calcular · diretor também estornar |
| **Transferências**<br>`/patrimonio/transferencias` | Transferência de bens entre filiais, locais, centros de custo ou responsáveis, com aceite da origem e do destino. | **Patrimônio**: ver, incluir, alterar, enviar · gestor também cancelar · gerente também aceitar, recusar |
| **Inventário patrimonial**<br>`/patrimonio/inventarios` | Inventário dos bens pela plaqueta. A localização só muda com evidência. | **Patrimônio**: ver, incluir, alterar, contar, concluir · gestor também cancelar |
| **Ajustes e reavaliações**<br>`/patrimonio/ajustes` | Ajustes de valor: benfeitorias, reavaliações, perdas e revisão de vida útil. | **Patrimônio**: ver, incluir, alterar, enviar · gestor também cancelar · gerente também aprovar, rejeitar |
| **Baixa e alienação**<br>`/patrimonio/baixas` | Baixa de bens por venda, doação, sinistro ou perda, com aprovação de outra pessoa. | **Patrimônio**: ver, incluir, alterar, enviar · gestor também cancelar · gerente também aprovar, rejeitar · diretor também estornar |
| **Manutenção do patrimônio**<br>`/patrimonio/manutencoes` | Manutenções preventivas e corretivas dos bens, com custo. | **Patrimônio**: ver, incluir, alterar, executar · gestor também cancelar |
| **Seguros**<br>`/patrimonio/seguros` | Apólices de seguro dos bens: coberturas, prêmio, vigência e renovação. | **Patrimônio**: ver, incluir, alterar, renovar · gestor também cancelar · gerente também ativar |
| **Relatórios**<br>`/patrimonio/relatorios` | Relatórios do patrimônio: posição em uma data, conciliação com a contabilidade e movimentação. | **Patrimônio**: só consulta |
| **Grupos patrimoniais**<br>`/patrimonio/grupos` | Grupos de bens (máquinas, veículos, móveis) com as regras de cada um. | **Patrimônio**: ver, incluir, alterar · gestor também excluir |
| **Parâmetros e importação**<br>`/patrimonio/parametros` | Regras do patrimônio: contas contábeis e exigência de segregação nas aprovações. | **Patrimônio**: ver, alterar |

## Fiscal

Documentos fiscais emitidos e recebidos, apuração, obrigações, conferência e regras.

### Documentos emitidos

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Painel fiscal**<br>`/fiscal/painel` | Visão do fiscal: notas emitidas e recebidas, rejeições, apurações e obrigações do mês. | **Fiscal**: só consulta |
| **Monitor de NF-e**<br>`/fiscal/nfe` | Monitor das NF-e emitidas: transmissão, autorização, cancelamento e carta de correção. | **Fiscal**: só consulta · gestor também cancelar · diretor também transmitir, inutilizar |
| **Painel de rejeições da NF-e**<br>`/fiscal/rejeicoes` | Notas rejeitadas pela SEFAZ, com o motivo e o que fazer para corrigir. | **Fiscal**: só consulta · gestor também cancelar · diretor também transmitir, inutilizar |
| **NFC-e (PDV)**<br>`/fiscal/nfce` | Nota do consumidor (NFC-e) emitida no caixa da loja, com QR Code e contingência. | **Fiscal**: ver, incluir, alterar · gestor também excluir |
| **NFS-e**<br>`/fiscal/nfse` | Nota fiscal de serviço (NFS-e) no padrão nacional, com ISS e retenções. | **Fiscal**: ver, incluir, alterar · gestor também excluir |
| **CT-e**<br>`/fiscal/cte` | Conhecimento de transporte (CT-e) para fretes feitos pela empresa. | **Fiscal**: ver, incluir, alterar · gestor também excluir |
| **MDF-e**<br>`/fiscal/mdfe` | Manifesto de documentos (MDF-e) para o veículo em viagem, com encerramento. | **Fiscal**: ver, incluir, alterar · gestor também excluir |
| **NF-e complementar**<br>`/fiscal/complementares` | NF-e complementar para corrigir valor ou imposto de uma nota já emitida. | **Fiscal**: ver, incluir, alterar · gestor também excluir |
| **Devoluções fiscais**<br>`/fiscal/devolucoes` | Notas de devolução referenciando a nota original, com o CFOP correto. | **Fiscal**: ver, incluir, alterar · gestor também excluir |
| **Remessas e retornos**<br>`/fiscal/remessas` | Controle das remessas (conserto, demonstração, industrialização) e dos retornos. | **Fiscal**: ver, incluir, alterar · gestor também excluir |
| **Inutilização de numeração**<br>`/fiscal/inutilizacoes` | Inutilização de números de nota que não foram usados. | **Fiscal**: só consulta · gestor também cancelar · diretor também transmitir, inutilizar |
| **Certificados digitais**<br>`/fiscal/certificados` | Certificados digitais da empresa e a validade de cada um. | **Fiscal**: ver, incluir · gestor também excluir |

### Documentos recebidos

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Documentos recebidos (DF-e)**<br>`/fiscal/recebidos` | Notas emitidas contra a empresa, com a manifestação do destinatário (confirmar, desconhecer). | **Fiscal**: ver, incluir |
| **Entrada de XML**<br>`/fiscal/entradas-xml` | Fila de XML de notas de entrada e as regras de lançamento por fornecedor. | **Fiscal**: ver, incluir, alterar, escriturar · gestor também excluir |

### Apuração e obrigações

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Livros fiscais**<br>`/fiscal/livros` | Livros fiscais de entrada, saída e apuração. | **Fiscal**: só consulta |
| **Apuração de impostos**<br>`/fiscal/apuracao` | Apuração dos impostos do período (ICMS, IPI, PIS, Cofins). | **Fiscal**: ver, incluir · gestor também excluir · diretor também fechar, reabrir |
| **DIFAL por UF**<br>`/fiscal/difal` | Diferencial de alíquota (DIFAL) devido a cada estado. | **Fiscal**: só consulta |
| **Retenções na fonte**<br>`/fiscal/retencoes` | Impostos retidos na fonte (IRRF, PIS/Cofins/CSLL, INSS, ISS) e as guias. | **Fiscal**: ver, incluir, alterar · gestor também excluir · diretor também estornar |
| **SPED e EFD-Reinf**<br>`/fiscal/obrigacoes` | Arquivos do SPED (EFD ICMS/IPI e EFD-Contribuições) e da EFD-Reinf. | **Fiscal**: ver, incluir |
| **EFD-Reinf (envio)**<br>`/fiscal/reinf-envio` | Envio dos eventos da EFD-Reinf, com protocolo, recibo e retificação. | **Fiscal**: ver, incluir |
| **Obrigações acessórias**<br>`/fiscal/obrigacoes-acessorias` | Calendário das obrigações acessórias, com prazo e comprovante de entrega. | **Fiscal**: ver, incluir, alterar · gestor também excluir |

### Conferência e auditoria

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Auditoria fiscal**<br>`/fiscal/auditoria` | Auditoria fiscal do período: confere regras e documentos sem alterar nada. | **Fiscal**: só consulta |
| **Conciliação fiscal**<br>`/fiscal/conciliacao` | Conciliação dos livros fiscais com a contabilidade e o financeiro. | **Fiscal**: só consulta |
| **Malha fiscal**<br>`/fiscal/malha` | Cruzamentos que a Receita costuma fazer (malha fiscal), para corrigir antes. | **Fiscal**: só consulta |
| **Créditos e benefícios**<br>`/fiscal/creditos` | Créditos de impostos (PIS/Cofins, ICMS) e benefícios fiscais. | **Fiscal**: só consulta |

### Regras e reforma tributária

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Regras de tributação**<br>`/fiscal/regras` | Regras de tributação: qual imposto, alíquota e CFOP valem para cada operação. | **Fiscal**: ver, incluir, alterar · gestor também excluir |
| **Versões das regras de tributação**<br>`/fiscal/regras-versoes` | Versões das regras fiscais. A regra em vigor não é alterada: cria-se uma nova versão. | **Fiscal**: ver, incluir, alterar · gestor também excluir |
| **Regras fiscais: escopo, testes e publicação**<br>`/fiscal/regras-publicacao` | Escopo, testes e publicação das regras fiscais antes de entrarem em vigor. | **Fiscal**: ver, incluir, alterar · gestor também excluir |
| **Alíquotas por UF**<br>`/fiscal/aliquotas` | Alíquotas de ICMS entre os estados. | **Fiscal**: ver, incluir, alterar · gestor também excluir |
| **Simulador tributário**<br>`/fiscal/simulador` | Simule os impostos de uma operação com o mesmo cálculo da nota, sem gravar nada. | **Fiscal**: ver, incluir, alterar · gestor também excluir |
| **Reforma tributária (CBS/IBS)**<br>`/fiscal/reforma` | Preparação para a reforma tributária: CBS, IBS e Imposto Seletivo. | **Fiscal**: ver, incluir, alterar · gestor também excluir |

## Pessoas

Colaboradores, recrutamento, jornada e ponto, folha de pagamento e desenvolvimento.

### Colaboradores

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Painel de RH**<br>`/folha/painel` | Visão do RH: quadro de pessoas, admissões, desligamentos, férias, afastamentos, horas extras, folha prevista e rotatividade. | **RH e folha**: só consulta |
| **Funcionários**<br>`/folha/funcionarios` | Cadastro completo dos funcionários: dados pessoais, contrato, cargo, salário, documentos e dependentes. | **RH e folha**: ver, incluir, alterar · gestor também excluir |
| **Movimentações e histórico**<br>`/folha/movimentacoes` | Promoções, transferências e mudanças de salário, com vigência e aprovação de outra pessoa. Guarda o histórico funcional. | **RH e folha**: ver, incluir, alterar, executar · gestor também cancelar · gerente também aprovar |
| **Identidades e desligamento**<br>`/folha/identidades` | Liga o funcionário ao seu usuário no sistema (necessário para o portal e o PDI) e cuida do desligamento dos acessos. | **RH e folha**: ver, incluir · diretor também revogar |
| **Cargos e remuneração**<br>`/folha/cargos` | Cargos, faixas salariais por nível, sindicatos e pisos. | **RH e folha**: ver, incluir, alterar · gestor também excluir |
| **Departamentos**<br>`/folha/departamentos` | Departamentos da empresa e a hierarquia entre eles. | **RH e folha**: ver, incluir, alterar · gestor também excluir |

### Recrutamento e admissão

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Requisição de vaga**<br>`/folha/vagas` | Pedido de abertura de vaga, conferido contra o quadro de lotação e a faixa do cargo, com aprovação por outra pessoa. | **RH e folha**: ver, incluir, alterar, enviar · gestor também excluir, cancelar · gerente também aprovar |
| **Recrutamento e seleção**<br>`/folha/recrutamento` | Recrutamento e seleção: candidatos, etapas, entrevistas, proposta e contratação, que abre a admissão. | **RH e folha**: ver, incluir, alterar, avancar, contratar · gestor também excluir · gerente também reprovar |
| **Admissão**<br>`/folha/admissoes` | Admissão: documentos obrigatórios, envio ao eSocial e criação dos acessos. | **RH e folha**: ver, incluir, alterar · gestor também excluir, cancelar · gerente também efetivar |

### Jornada e ponto

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Escalas e jornadas**<br>`/folha/escalas` | Escalas e jornadas de trabalho (incluindo 12x36), dentro dos limites da CLT. | **RH e folha**: ver, incluir, alterar · gestor também excluir |
| **Ponto eletrônico**<br>`/folha/ponto` | Espelho de ponto com as marcações. Ajustes são justificados e aprovados por outra pessoa; o colaborador não aprova o próprio ponto. | **RH e folha**: ver, incluir · gerente também aprovar |
| **Tratamento de ponto**<br>`/folha/ponto/apuracao` | Cálculo do ponto: faltas, atrasos, horas extras, adicional noturno, DSR e banco de horas, enviados para a folha. | **RH e folha**: ver, calcular · gerente também aprovar · diretor também integrar, reabrir |
| **Afastamentos e licenças**<br>`/folha/afastamentos` | Afastamentos e licenças (doença, maternidade, acidente), com prazos legais e exame de retorno. | **RH e folha**: ver, incluir, alterar · gestor também excluir, cancelar · diretor também encerrar |
| **Feriados**<br>`/folha/feriados` | Feriados considerados no ponto e na folha. | **RH e folha**: ver, incluir, alterar · gestor também excluir |

### Folha de pagamento

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Lançamentos do mês**<br>`/folha/lancamentos` | Lançamentos variáveis do mês (comissões, horas extras, descontos) antes do cálculo. | **RH e folha**: ver, incluir · gestor também excluir |
| **Cálculo da folha**<br>`/folha/calculo` | Cálculo e fechamento da folha de pagamento. O fechamento gera os títulos a pagar e os eventos do eSocial. | **RH e folha**: ver, calcular · diretor também fechar, reabrir |
| **Férias**<br>`/folha/ferias` | Programação e cálculo das férias. | **RH e folha**: ver, incluir · gestor também cancelar |
| **13º salário**<br>`/folha/decimo-terceiro` | Cálculo das parcelas do 13º salário. | **RH e folha**: ver, calcular · diretor também fechar, reabrir |
| **Rescisões**<br>`/folha/rescisoes` | Cálculo da rescisão, respeitando estabilidades, com revogação dos acessos. | **RH e folha**: ver, incluir · gestor também excluir |
| **Benefícios**<br>`/folha/beneficios` | Benefícios (vale-transporte, alimentação, planos de saúde) e os descontos na folha. | **RH e folha**: ver, incluir, alterar · gestor também excluir · diretor também encerrar |
| **Eventos (verbas)**<br>`/folha/eventos` | Verbas da folha (proventos e descontos) e as incidências de INSS, IRRF e FGTS. | **RH e folha**: ver, incluir, alterar · gestor também excluir |
| **Tabelas INSS/IRRF**<br>`/folha/tabelas` | Tabelas legais de INSS e IRRF. | **RH e folha**: ver, alterar |
| **Eventos eSocial**<br>`/folha/esocial` | Eventos do eSocial: geração, envio em lote, retorno, retificação e exclusão. | **RH e folha**: só consulta · diretor também transmitir, retificar |

### Desenvolvimento e saúde

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **SST e medicina**<br>`/folha/sst` | Saúde e segurança do trabalho: exames (ASO), riscos, EPIs e envio ao eSocial. | **RH e folha**: ver, incluir, alterar · gestor também excluir |
| **Treinamentos**<br>`/folha/treinamentos` | Treinamentos: turmas, presença, nota mínima e certificado com validade. | **RH e folha**: ver, incluir, alterar, concluir · gestor também excluir, cancelar |
| **Avaliação de desempenho**<br>`/folha/desempenho` | Avaliação de desempenho por competências com pesos. Nota abaixo de 7 exige PDI. | **RH e folha**: ver, incluir, alterar, concluir · gestor também excluir, cancelar |

### Competências e PDI

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Painel de desenvolvimento e lacunas**<br>`/rh/desenvolvimento` | Painel do desenvolvimento de pessoas: lacunas de competência por área, PDIs em andamento e atrasados. | **RH e folha**: ver, incluir, alterar · gestor também avaliar, cancelar · gerente também pactuar · diretor também ver todos |
| **Competências, escalas e proficiências**<br>`/rh/competencias` | Catálogo de competências, escalas de proficiência e o perfil exigido por cargo. | **RH e folha**: ver, incluir, alterar · gerente também publicar |
| **PDI — planos de desenvolvimento**<br>`/rh/pdi` | Planos de desenvolvimento (PDI): o RH gera os planos em lote para um departamento ou cria um a um; o gestor da área (vindo do organograma) completa as ações, revisa a proposta do colaborador, devolve ou pactua; depois vêm os check-ins, a avaliação independente e o replanejamento. | **RH e folha**: ver, incluir, alterar · gestor também avaliar, cancelar · gerente também pactuar · diretor também ver todos |
| **Avaliações de competência**<br>`/rh/avaliacoes-competencia` | Avaliações de competência feitas por avaliador independente, com método e evidências. | **RH e folha**: ver, incluir, alterar · gestor também avaliar, cancelar · gerente também pactuar · diretor também ver todos |
| **Competências pedidas pelos projetos**<br>`/rh/requisitos-projetos` | Competências que os projetos estão pedindo, para planejar os PDIs. | **RH e folha**: ver, incluir, alterar · gestor também avaliar, cancelar · gerente também pactuar · diretor também ver todos |
| **Universidade corporativa e trilhas**<br>`/rh/universidade` | Universidade corporativa: cursos, trilhas de aprendizagem, matrículas e certificados. | **RH e folha**: ver, incluir, alterar, matricular · gestor também avaliar · gerente também publicar |
| **Planejamento de capacidade**<br>`/rh/capacidade` | Planejamento de capacidade: quantas pessoas, com quais competências, cada área vai precisar. | **RH e folha**: ver, incluir, alterar · gerente também validar, publicar |
| **Carreira e mobilidade**<br>`/rh/carreira` | Trilhas de carreira, interesse dos colaboradores e avaliação de mobilidade. | **RH e folha**: ver, incluir, alterar · gestor também avaliar |
| **Ciclos de desempenho**<br>`/rh/ciclos-desempenho` | Ciclos de avaliação de desempenho: critérios, autoavaliação, avaliação do gestor e devolutiva. | **RH e folha**: ver, incluir, alterar · diretor também ver todos |

### Pessoas, integração e SST

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Onboarding**<br>`/rh/onboarding` | Modelos de onboarding com itens críticos, e o acompanhamento da integração de cada novo colaborador. | **RH e folha**: ver, incluir, alterar, concluir · gestor também cancelar |
| **Vagas: competências e LGPD**<br>`/rh/vagas-competencias` | Competências exigidas nas vagas e o tratamento dos dados dos candidatos conforme a LGPD. | **RH e folha**: ver, incluir, alterar, enviar · gestor também excluir, cancelar · gerente também aprovar |
| **CAT e exposições (S-2210/S-2240)**<br>`/folha/sst-registros` | Comunicação de acidente de trabalho (CAT) e exposição a agentes nocivos, enviadas ao eSocial. Dados médicos só para quem tem acesso médico. | **RH e folha**: ver, incluir, alterar · gestor também excluir |

### Atendimento e auditoria

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Atendimento do RH**<br>`/folha/atendimento` | Atendimento das solicitações feitas pelos colaboradores no portal, e os comunicados do RH. | **RH e folha**: ver, incluir, atender |
| **Auditoria trabalhista**<br>`/folha/auditoria` | Auditoria trabalhista: inconsistências na folha, no ponto e nos cadastros. | **RH e folha**: só consulta |

## Documentos e conformidade

Biblioteca e assinaturas, privacidade (LGPD) e os fluxos de aprovação da empresa.

### Documentos

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Biblioteca documental**<br>`/documentos` | Biblioteca de documentos com sigilo, acesso por papel, revisão por outra pessoa, publicação e histórico. | **Administração e governança**: ver, incluir, alterar, baixar · gerente também aprovar · diretor também gerenciar |
| **Modelos e templates**<br>`/documentos/modelos` | Modelos de documentos (contratos, declarações) com campos preenchidos automaticamente, aprovados por outra pessoa. | **Administração e governança**: ver, incluir, alterar · gestor também excluir · gerente também aprovar |
| **Geração automática**<br>`/documentos/geracao` | Geração automática de documentos a partir dos dados de clientes, funcionários ou títulos, um a um ou em lote. | **Administração e governança**: ver, gerar |
| **Assinaturas eletrônicas**<br>`/documentos/assinaturas` | Assinatura eletrônica de documentos, em ordem ou em paralelo, inclusive por pessoas de fora da empresa. | **Administração e governança**: ver, incluir, alterar, enviar · gestor também cancelar · gerente também assinar |
| **Gestão de versões**<br>`/documentos/versoes` | Versões de cada documento: o que mudou, motivo, comparação e restauração. | **Administração e governança**: ver, incluir, alterar, baixar · gerente também aprovar · diretor também gerenciar |
| **Prazo de guarda e descarte**<br>`/documentos/temporalidade` | Prazo de guarda de cada tipo de documento e descarte em lote, aprovado por outra pessoa. | **Administração e governança**: ver, incluir, alterar · gestor também excluir · gerente também aprovar |
| **Pesquisa e auditoria**<br>`/documentos/pesquisa` | Pesquisa de documentos por dados e pelo conteúdo, e o registro de quem acessou. | **Administração e governança**: só consulta |
| **Repositório fiscal eletrônico**<br>`/documentos/fiscal` | Repositório com o XML e os eventos de todas as notas fiscais, guardados pelo prazo legal. | **Administração e governança**: ver, baixar |

### Privacidade (LGPD)

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Tratamentos de dados**<br>`/lgpd` | Inventário de tratamentos de dados pessoais: quais dados cada processo usa, risco e revisão. | **Administração e governança**: ver, incluir, alterar · gerente também ativar |
| **Consentimentos**<br>`/lgpd/consentimentos` | Consentimentos dados pelos titulares, com evidência, e as revogações. | **Administração e governança**: ver, incluir, alterar · gerente também conceder · diretor também revogar |
| **Solicitações de titulares**<br>`/lgpd/solicitacoes` | Pedidos dos titulares (acesso, correção, exclusão), com prazo e resposta. | **Administração e governança**: ver, incluir, alterar, atender · gestor também triar |
| **Incidentes**<br>`/lgpd/incidentes` | Incidentes com dados pessoais: contenção, avaliação e comunicação à ANPD no prazo. | **Administração e governança**: ver, incluir, alterar, conter · diretor também encerrar |
| **Bases legais e finalidades**<br>`/lgpd/bases` | Base legal e finalidade de cada tratamento de dados, validadas por outra pessoa. | **Administração e governança**: ver, incluir, alterar · gerente também validar |
| **Operadores**<br>`/lgpd/operadores` | Empresas que tratam dados em nome da empresa (operadores), com contrato e suboperadores. | **Administração e governança**: ver, incluir, alterar · gerente também ativar |
| **Retenção e anonimização**<br>`/lgpd/retencao` | Regras de guarda e anonimização de dados pessoais, com simulação antes de aplicar. | **Administração e governança**: ver, incluir, alterar, executar · gerente também ativar |
| **Relatório de impacto (RIPD)**<br>`/lgpd/ripd` | Relatório de impacto à proteção de dados (RIPD), com parecer do encarregado e aprovação de outra pessoa. | **Administração e governança**: ver, incluir, alterar · gerente também parecer, aprovar |
| **Auditoria de compliance**<br>`/lgpd/auditorias` | Auditorias de compliance: plano, testes, achados e correções. | **Administração e governança**: ver, incluir, alterar, executar, concluir |
| **Anticorrupção e terceiros**<br>`/lgpd/terceiros` | Avaliação anticorrupção de fornecedores e parceiros: questionário, listas de sanções e risco. | **Administração e governança**: ver, incluir, alterar · gerente também aprovar |

### Fluxos de aprovação

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Processos e alçadas**<br>`/workflow/processos` | Processos de aprovação e as alçadas de cada um: faixas de valor, prazos e quem aprova em cada nível (um perfil, uma pessoa ou o chefe da área de quem pede, pelo organograma). | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Editor de fluxos**<br>`/workflow/fluxos` | Editor visual dos fluxos de aprovação (etapas e caminhos). | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Formulários**<br>`/workflow/formularios` | Criação de formulários personalizados para os processos. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Exceções autorizadas**<br>`/workflow/excecoes` | Exceções autorizadas às regras de aprovação, com justificativa. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Rotinas agendadas**<br>`/workflow/rotinas` | Rotinas automáticas agendadas (escalonamentos, lembretes, expirações) e o histórico de execuções. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |

## Análise e BI

Painéis, indicadores, análises e relatórios gerenciais, exploração de dados e o Atlas do ERP.

### Painéis e alertas

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Painel executivo**<br>`/bi/executivo` | Painel executivo por área, comparando com o período anterior e com a meta. Cada número leva ao documento de origem. | **Administração e governança**: só consulta |
| **Indicadores e desvios**<br>`/bi/indicadores` | Indicadores com meta e desvio, por área. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Catálogo de indicadores**<br>`/bi/catalogo-indicadores` | Catálogo dos indicadores: o que cada um mede, como é calculado e quem responde por ele. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Dashboards**<br>`/bi/dashboards` | Painéis montados por você com números, gráficos e tabelas, que podem ser compartilhados. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Alertas gerenciais**<br>`/bi/alertas` | Alertas automáticos quando um indicador passa de um limite, com aviso aos responsáveis. | **Administração e governança**: ver, incluir, alterar, executar, reconhecer · gestor também excluir |

### Análises

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Aging gerencial**<br>`/bi/aging` | Títulos por faixa de atraso numa data de corte, por parceiro, com juros e multa. | **Administração e governança**: só consulta |
| **Margem e rentabilidade**<br>`/bi/margem` | Margem de contribuição por produto, marca, canal, vendedor, cliente ou nota. | **Administração e governança**: só consulta |
| **Projeção de caixa**<br>`/bi/fluxo` | Projeção diária de caixa com cenários e alerta de saldo mínimo. | **Administração e governança**: só consulta |
| **Previsão estatística**<br>`/bi/previsoes` | Previsões estatísticas (vendas, demanda) com tendência e sazonalidade, comparadas ao realizado. | **Administração e governança**: ver, incluir, alterar, executar · gestor também excluir |
| **Detecção de anomalias**<br>`/bi/anomalias` | Detecção de valores fora do padrão e duplicidades, para revisar e decidir. | **Administração e governança**: ver, incluir, alterar, executar · gestor também excluir · gerente também decidir |

### Relatórios e dados

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Construtor de relatórios**<br>`/bi/construtor` | Monte relatórios escolhendo campos, filtros e totais, sem programar. | **Administração e governança**: ver, incluir, alterar, executar, exportar · gestor também excluir |
| **Relatórios agendados**<br>`/bi/agendados` | Relatórios enviados automaticamente em horário definido, em Excel, PDF ou CSV. | **Administração e governança**: ver, incluir, alterar, executar · gestor também excluir |
| **Auditoria de dados**<br>`/bi/auditoria` | Regras que conferem a integridade dos dados e apontam inconsistências. | **Administração e governança**: ver, executar, alterar |
| **Cubos**<br>`/cubos` | Análise em cubo: cruze informações por várias dimensões. | Todos os módulos: a partir de gerente: ver, executar |
| **Consultas SQL**<br>`/consultas-sql` | Consultas SQL somente leitura para analistas, sem alterar dados. | **Administração e governança**: ver, incluir, alterar, executar · gestor também excluir |

### Atlas do ERP

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Telas e campos**<br>`/atlas/telas` | Catálogo de todas as telas do sistema e onde cada uma está. | **Administração e governança**: ver, alterar, exportar |
| **Contrato de campos**<br>`/atlas/campos` | Contrato de campos de cada tela: o que é obrigatório, formato e regras. | **Administração e governança**: ver, alterar, exportar |
| **Regras e integrações**<br>`/atlas/regras` | Regras de negócio e integrações catalogadas. | **Administração e governança**: ver, alterar, exportar |

## Cadastros

Clientes e fornecedores, produtos e os cadastros financeiros usados em todo o sistema.

### Clientes e fornecedores

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Clientes e fornecedores**<br>`/cadastros/parceiros` | Cadastro único de clientes e fornecedores. | **Cadastros**: ver, incluir, alterar · gestor também excluir |
| **Fornecedores — homologação**<br>`/cadastros/fornecedores` | Fornecedores: homologação, certidões com validade, avaliação e bloqueio de compra ou pagamento. | **Cadastros**: ver, incluir, alterar · gestor também excluir · gerente também aprovar |
| **Crédito de clientes**<br>`/cadastros/credito` | Crédito de cada cliente: perfil, limite, bloqueios e risco. | **Cadastros**: ver, incluir, alterar · gestor também excluir · gerente também aprovar |
| **Crédito — limites e exceções**<br>`/cadastros/credito-aprovacoes` | Pedidos de aumento de limite e exceções de crédito. Quem pediu não aprova. | **Cadastros**: ver, incluir, alterar · gestor também excluir · gerente também aprovar |
| **Contatos e endereços**<br>`/cadastros/contatos` | Contatos e endereços dos parceiros, com o principal e o endereço fiscal. | **Cadastros**: ver, incluir, alterar · gestor também excluir |
| **Saneamento cadastral (multissistema)**<br>`/cadastros/saneamento` | Correção de cadastros em vários sistemas ao mesmo tempo, aprovada por outra pessoa. | **Cadastros**: ver, incluir, alterar · gestor também excluir |
| **Governança de dados mestres**<br>`/cadastros/governanca` | Governança dos dados mestres: pedidos de cadastro, duplicidades, conflitos e regras de qualidade. | **Cadastros**: ver, incluir · gerente também validar, homologar, publicar · diretor também regras |
| **Complemento do produto**<br>`/cadastros/produto-complemento` | Informações complementares do produto usadas pelo grupo IJP. | **Cadastros**: ver, incluir, alterar · gestor também excluir |
| **Grupos de clientes/fornec.**<br>`/cadastros/grupos-parceiro` | Grupos de clientes e fornecedores. | **Cadastros**: ver, incluir, alterar · gestor também excluir |
| **Regiões**<br>`/cadastros/regioes` | Regiões de venda e atendimento. | **Cadastros**: ver, incluir, alterar · gestor também excluir |
| **Vendedores**<br>`/cadastros/vendedores` | Cadastro dos vendedores. | **Cadastros**: ver, incluir, alterar · gestor também excluir |

### Produtos

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Produtos**<br>`/cadastros/produtos` | Cadastro de produtos e serviços. | **Cadastros**: ver, incluir, alterar · gestor também excluir |
| **Ficha técnica e variantes**<br>`/cadastros/ficha-tecnica` | Ficha técnica e variantes do produto (cor, tamanho, acabamento). | **Cadastros**: ver, incluir, alterar · gestor também excluir |
| **Marcas e famílias**<br>`/cadastros/marcas` | Marcas, famílias, linhas e coleções de produtos. | **Cadastros**: ver, incluir, alterar · gestor também excluir |
| **Unidades de medida**<br>`/cadastros/unidades` | Unidades de medida e conversões. | **Cadastros**: ver, incluir, alterar · gestor também excluir |
| **Grupos de estoque**<br>`/cadastros/grupos-estoque` | Grupos de estoque dos produtos. | **Cadastros**: ver, incluir, alterar · gestor também excluir |
| **Produto x fornecedor**<br>`/cadastros/produto-fornecedor` | Produtos de cada fornecedor, com código e prazo. | **Cadastros**: ver, incluir, alterar · gestor também excluir |
| **Classificações fiscais**<br>`/cadastros/classificacoes-fiscais` | Classificação fiscal dos produtos: NCM, CFOP, CEST e regras por estado. | **Fiscal**: ver, incluir, alterar · gestor também excluir |

### Cadastros financeiros

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Condições de pagamento**<br>`/cadastros/condicoes` | Condições de pagamento (à vista, 30/60/90...). | **Cadastros**: ver, incluir, alterar · gestor também excluir |
| **Naturezas financeiras**<br>`/cadastros/naturezas` | Naturezas financeiras usadas para classificar receitas e despesas. | **Cadastros**: ver, incluir, alterar · gestor também excluir |

## Administração do sistema

Empresa e parâmetros, usuários e acessos, segurança, integrações e operação técnica.

### Empresa e estrutura

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Coligadas**<br>`/config/coligadas` | Cadastro das empresas (coligadas) do grupo: CNPJ, regime e dados fiscais. | **Administração e governança**: só consulta · diretor também incluir, alterar, excluir |
| **Filiais**<br>`/config/filiais` | Cadastro das filiais e estabelecimentos de cada empresa. | **Administração e governança**: só consulta · diretor também incluir, alterar, excluir |
| **Grupo econômico**<br>`/corporativo/grupos` | Grupo econômico: empresas integrantes, participação societária e regras de consolidação. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Unidades de negócio**<br>`/corporativo/unidades` | Unidades de negócio e as empresas ligadas a cada uma, com rateio e vigência. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Centros de resultado**<br>`/corporativo/centros-resultado` | Centros de resultado: hierarquia, centros de custo ligados, metas e desempenho. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Organograma**<br>`/corporativo/organograma` | Organograma da empresa: áreas, chefe e substituto de cada uma, quadro de pessoas e cadeia de chefia. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Mudanças organizacionais e societárias**<br>`/corporativo/mudancas-organizacionais` | Propostas de mudança no organograma ou na estrutura societária: pareceres, aprovação por outra pessoa e entrada em vigor numa data. | **Administração e governança**: ver, incluir · gerente também aprovar, revalidar |
| **Perfil corporativo da filial**<br>`/corporativo/perfil-filial` | Perfil corporativo de cada filial: regime, marca e características usadas pelos módulos. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Calendário corporativo**<br>`/corporativo/calendario` | Calendário corporativo com feriados nacionais, estaduais, municipais e da filial, e o expediente. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Moedas e câmbio**<br>`/corporativo/moedas` | Moedas e cotações de câmbio por tipo e data. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Central de sequências**<br>`/corporativo/sequencias` | Numeração dos documentos (pedidos, notas, títulos): formato, faixas reservadas e reinício. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Políticas corporativas**<br>`/corporativo/politicas` | Políticas corporativas com revisões aprovadas por outra pessoa e controle de ciência. | Todos os módulos: só consulta |

### Parâmetros e regras

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Central de parâmetros**<br>`/config/parametros` | Central de parâmetros: regras gerais que mudam o comportamento dos módulos. | **Administração e governança**: ver, alterar |
| **Tipos de movimento**<br>`/config/tipos-movimento` | Tipos de movimento (pedido, nota, ajuste...) e as regras de cada um. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Regras de negócio**<br>`/config/regras` | Regras de negócio configuráveis, sem programação. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Tabelas de referência**<br>`/config/tabelas` | Tabelas de referência (bancos, CFOP, municípios, índices). | **Administração e governança**: ver, incluir, alterar · gestor também excluir |

### Usuários e acessos

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Usuários e acessos**<br>`/seguranca/usuarios` | Usuários do sistema: criação, empresas, filiais e perfis de cada um. | **Administração e governança**: só consulta · diretor também incluir, alterar, excluir |
| **Perfis**<br>`/seguranca/perfis` | Perfis de acesso: o que cada perfil pode consultar, incluir, aprovar etc. em cada tela. | **Administração e governança**: só consulta · diretor também incluir, alterar, excluir |
| **Escopo por registro**<br>`/seguranca/escopos` | Limita quais registros cada usuário enxerga (por filial, vendedor, centro de custo ou só os próprios). | **Administração e governança**: só consulta · diretor também incluir, alterar, excluir |
| **Segregação de funções**<br>`/seguranca/sod` | Matriz de segregação de funções: combinações de acesso proibidas para a mesma pessoa, e as exceções aprovadas. | **Administração e governança**: só consulta · diretor também incluir, alterar, excluir, ativar, aprovar |
| **Aprovação de acessos**<br>`/seguranca/solicitacoes` | Pedidos de acesso, aprovados pelo gestor e pela segurança. Quem pede não aprova. | **Administração e governança**: só consulta · diretor também incluir, alterar, enviar, aprovar, cancelar |
| **Acessos temporários e concessões**<br>`/seguranca/concessoes` | Acessos temporários com data de fim e o histórico de todas as concessões. | **Administração e governança**: só consulta · diretor também incluir, revogar |
| **Revisão periódica de acesso**<br>`/seguranca/revisoes` | Revisão periódica dos acessos (recertificação): cada gestor confirma ou retira os acessos da equipe. | **Administração e governança**: só consulta · diretor também incluir, alterar, excluir, iniciar, revisar, concluir, cancelar |
| **Recertificação e desligamento**<br>`/seguranca/desligamentos` | Retirada dos acessos de quem sai da empresa, conferida por outra pessoa. | **Administração e governança**: só consulta · diretor também incluir, alterar, conferir, executar, cancelar |

### Segurança

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Política de senha e MFA**<br>`/seguranca/politica` | Regras de senha e obrigatoriedade da verificação em dois fatores. | **Administração e governança**: só consulta · diretor também alterar |
| **Login e SSO**<br>`/seguranca/sso` | Login único com o provedor de identidade da empresa (SSO). Configuração técnica. | **Administração e governança**: só consulta · diretor também incluir, alterar, excluir, ativar |
| **Dispositivos e sessões**<br>`/seguranca/sessoes` | Quem está conectado, de qual dispositivo, e o encerramento de sessões suspeitas. | **Administração e governança**: só consulta · diretor também excluir |
| **Credenciais técnicas**<br>`/seguranca/credenciais` | Credenciais técnicas de integração e a troca periódica delas. | **Administração e governança**: só consulta · diretor também incluir, alterar, excluir, rotacionar, revogar |
| **Auditoria**<br>`/seguranca/auditoria` | Registro de tudo o que foi incluído, alterado ou excluído: quem, quando e o que mudou. | **Administração e governança**: só consulta |
| **Logs imutáveis**<br>`/seguranca/logs-imutaveis` | Registros de auditoria que não podem ser alterados nem apagados. | **Administração e governança**: só consulta · diretor também incluir, selar, verificar |
| **Incidentes de segurança**<br>`/seguranca/incidentes` | Incidentes de segurança da informação: investigação, contenção e encerramento. | **Administração e governança**: só consulta · diretor também incluir, alterar, excluir, investigar, conter, erradicar, encerrar, cancelar |

### Integrações e importação

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Sistemas e credenciais**<br>`/integracoes/sistemas` | Sistemas externos que conversam com o ERP, suas credenciais e webhooks. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Monitor de integrações**<br>`/integracoes/monitor` | Monitor das integrações: mensagens enviadas e recebidas, erros e reprocessamento. | **Administração e governança**: ver, reprocessar |
| **Fluxos de integração F01–F18**<br>`/integracoes/fluxos` | Os 18 fluxos de integração entre os módulos e sistemas (F01 a F18) e a situação de cada execução. | **Administração e governança**: ver, reprocessar |
| **Identidade entre sistemas**<br>`/integracoes/identidades` | Correspondência dos códigos de um mesmo cliente, produto ou documento entre o ERP e os outros sistemas. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **IJP Intelligence (compromissos, riscos, promessas, configurador)**<br>`/inteligencia` | IJP Intelligence: compromissos com o cliente e suas dependências, riscos do negócio, promessa de entrega, configurador de produto e passaporte do produto. | **IJP Intelligence**: ver, incluir, alterar |
| **Resolução cadastral**<br>`/integracoes/resolucao` | Resolução de cadastros que chegaram de outros sistemas sem correspondência no ERP. | **Administração e governança**: ver, reprocessar |
| **Trace das integrações**<br>`/integracoes/traces` | Rastro técnico de cada integração, para investigar falhas. | **Administração e governança**: ver, reprocessar |
| **Catálogo de APIs**<br>`/integracoes/catalogo` | Catálogo das APIs do ERP, com versão e escopo. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Mapeamentos**<br>`/integracoes/mapeamentos` | De-para e transformações de dados entre o ERP e cada sistema. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Webhooks**<br>`/integracoes/webhooks` | Avisos automáticos enviados e recebidos (webhooks) e a situação de cada um. | **Administração e governança**: ver, incluir, alterar · gestor também excluir |
| **Central de importações**<br>`/importacao` | Central de importações: envio de planilhas e arquivos, validação e carga dos dados. | **Administração e governança**: ver, incluir, executar · gerente também validar, aprovar · diretor também reverter |
| **Conectores e agendamentos**<br>`/importacao/conectores` | Conexões com o sistema antigo ou APIs para importar dados, com agendamento. | **Administração e governança**: ver, incluir, alterar, executar · gestor também excluir |
| **Pendências e de-para**<br>`/importacao/pendencias` | Registros da importação com pendência e o de-para a completar. | **Administração e governança**: ver, incluir, executar · gerente também validar, aprovar · diretor também reverter |
| **Aprovação de cargas**<br>`/importacao/aprovacoes` | Aprovação das cargas antes de efetivar. Quem carregou não aprova. | **Administração e governança**: ver, incluir, executar · gerente também validar, aprovar · diretor também reverter |
| **Histórico do legado**<br>`/importacao/historico` | Histórico de dados trazidos do sistema antigo, para consulta. | **Administração e governança**: ver, incluir, executar · gerente também validar, aprovar · diretor também reverter |
| **Marcações de ponto**<br>`/importacao/ponto` | Importação de funcionários e das marcações dos relógios de ponto. | **Administração e governança**: ver, incluir, executar · gerente também validar, aprovar · diretor também reverter |

### Administração técnica

| Tela | O que faz | Quem vê e o que pode fazer |
|---|---|---|
| **Saúde dos serviços**<br>`/administracao/saude` | Saúde do sistema: disponibilidade, tempo de resposta, banco, rotinas e backup. | **Administração e governança**: ver, alterar, executar |
| **Configurações globais**<br>`/administracao/configuracoes` | Configurações globais do sistema, com versões e restauração. | **Administração e governança**: ver, incluir, alterar · diretor também restaurar |
| **Parâmetros por empresa/filial**<br>`/administracao/parametros-filial` | Parâmetros por empresa e filial, com vigência. | **Administração e governança**: ver, incluir, alterar · diretor também restaurar |
| **Feature flags**<br>`/administracao/feature-flags` | Liga e desliga funcionalidades novas para um grupo de usuários ou empresas. | **Administração e governança**: ver, incluir, alterar · gestor também excluir · gerente também ativar |
| **Filas de processamento**<br>`/administracao/filas` | Filas de processamento em segundo plano e o reprocessamento do que falhou. | **Administração e governança**: ver, alterar, executar, reprocessar |
| **Tarefas agendadas**<br>`/administracao/tarefas` | Tarefas agendadas do sistema, com horário e próxima execução. | **Administração e governança**: ver, alterar, executar, reprocessar |
| **Histórico de execução**<br>`/administracao/execucoes` | Histórico de execução das rotinas, com resultado e tempo. | **Administração e governança**: ver, alterar, executar, reprocessar |
| **Monitor do banco**<br>`/administracao/banco` | Monitor do banco de dados: tamanho, conexões e consultas lentas. | **Administração e governança**: ver, alterar, executar |
| **Backup e restauração**<br>`/administracao/backups` | Plano de backup e restauração, com os backups feitos e testes de restauração. | **Administração e governança**: ver, incluir, alterar, executar · gestor também excluir · diretor também restaurar |
| **Versões**<br>`/administracao/versoes` | Versões do sistema publicadas, com checklist, aprovação de outra pessoa e plano de volta. | **Administração e governança**: ver, incluir, alterar · gestor também excluir, cancelar · gerente também aprovar · diretor também implantar, reverter |
| **Parâmetros de integração**<br>`/administracao/parametros-integracao` | Parâmetros técnicos das integrações (endereços, tempos limite, tentativas). | **Administração e governança**: ver, incluir, alterar, testar · gestor também excluir · gerente também ativar |
| **Storage de documentos**<br>`/administracao/storage` | Espaço ocupado pelos documentos e backups. | **Administração e governança**: ver, alterar, executar |
| **Gerenciamento de logs**<br>`/administracao/logs` | Configuração e consulta dos logs técnicos, com dados pessoais mascarados. | **Administração e governança**: ver, alterar, exportar |
| **Homologação**<br>`/administracao/homologacao` | Ambiente de homologação e dados fictícios para testes. | **Administração e governança**: ver, incluir, alterar, executar, concluir · gestor também excluir |
| **Incidentes, problemas e mudanças**<br>`/administracao/incidentes` | Incidentes, problemas e mudanças de TI. Quem solicita a mudança não a aprova. | **Administração e governança**: ver, incluir, alterar, resolver · gestor também excluir, cancelar · gerente também aprovar · diretor também encerrar, implantar |
| **Extensões e licenças**<br>`/administracao/extensoes` | Extensões instaladas e licenças. | **Administração e governança**: ver, incluir, alterar · gestor também excluir · gerente também ativar |
| **Retenção da auditoria**<br>`/administracao/retencao-auditoria` | Arquivamento da auditoria antiga em pacotes protegidos e exclusão em lotes. | **Administração e governança**: só consulta · diretor também executar |
