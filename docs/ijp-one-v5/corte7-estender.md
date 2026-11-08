# Corte 7 — Domínios ESTENDER (01 a 30), tela a tela

Para cada tela da v5 marcada ESTENDER na fase zero: a regra de bloqueio da especificação, o que já existia no ERP,
o que foi acrescentado e onde está o teste. Atualizado a cada domínio entregue.

## 01 — Administração corporativa

| Tela | Regra de bloqueio (v5) | Já existia | Acrescentado | Teste |
|---|---|---|---|---|
| 01-01 Mapa organizacional | Sem ciclo na hierarquia; vigência histórica | Organograma com bloqueio de ciclo e área de topo única (`corporativo/service.validar_no`) | Proposta de mudança com simulação; versões do organograma com `vigente_desde/ate`; consulta da hierarquia em uma data; comparação de versões (`corporativo/estrutura.py`) | `test_administracao_corporativa_v5::test_mudanca_organizacional_*` |
| 01-02 Empresas/unidades | Identificador fiscal válido; não excluir entidade com fatos | CNPJ e IE validados no schema; não há exclusão de coligada/filial pela API | Mudança societária (razão social, nome fantasia, IE, inativar filial) só por proposta com pareceres | `test_mudanca_societaria_*` |
| 01-03 Políticas e vigências | Publicação sem conflito de vigência e com revisão independente | Quem redige não aprova; aprovador designado; ciência por revisão | Conflito de vigência (mesmo tipo, unidade e período) bloqueia a aprovação; `GET /politicas/{id}/simular` | `test_politica_nao_publica_com_conflito_de_vigencia` |
| 01-04 Delegações | Não ultrapassar a alçada original; sem autodelegação | Período, limite de valor e substituto diferente do titular | Teto pela alçada de compras do titular; substituto não cria a própria delegação; proposta → aprovação quando cadastrada por terceiro; revogação com motivo (excluir só proposta nunca ativa) | `test_delegacao_sem_autodelegacao_e_dentro_da_alcada` |
| 01-05 Alterações societárias e organizacionais | Preservar histórico e revalidar permissões antes de vigorar | — | Revalidação de acessos das pessoas afetadas (por outra pessoa) antes de efetivar; versão anterior guardada; evento `organization_structure_published`; rotina `mudancas_org` | `test_mudanca_organizacional_*` |

## 02 — Cadastros mestres

| Tela | Regra de bloqueio (v5) | Já existia | Acrescentado | Teste |
|---|---|---|---|---|
| 02-01 Caixa de entrada | Nunca publicar sem unicidade e autorização | Cadastro direto com CPF/CNPJ e código únicos no banco | Caso de cadastro recebido → verificado → conciliação → homologado → publicado; estrutura validada pelo schema do cadastro; unicidade verificada ao validar e ao publicar; quem pede não homologa nem publica; evento `master_record_approved` (`cadastros/governanca.py`) | `test_cadastros_mestres_v5::test_caixa_de_entrada_*` |
| 02-02 Cadastro 360 | Não fundir cliente e fornecedor com identidades diferentes | Ficha do parceiro, contatos e endereços em telas separadas | Visão 360 (papéis, homologação, contatos, endereços, chaves externas, aliases, saneamentos, conflitos, títulos, qualidade) e ação de homologar | idem |
| 02-03 Duplicidades | Fusão só com identidade comprovada; alias histórico | Saneamento F17 (raiz de CNPJ + contato) | Lista de pares com evidências; "só nome" nunca permite fusão; falso positivo registrado; fusão aprovada grava alias do duplicado | `test_duplicidade_so_nome_nao_funde_*` |
| 02-04 Mapeamento externo | Chave externa não aponta para dois mestres | Única por sistema + entidade + chave | `vincular` recusa re-apontar para outro registro; só o saneamento aprovado re-aponta | `test_chave_externa_nao_reaponta_em_silencio` |
| 02-05 Conflitos de dados | Nunca sobrescrever atributo homologado em silêncio | Importação com "atualizar" sobrescrevia tudo | Em cadastro homologado, valor diferente vira conflito (manter/aceitar com justificativa); campo vazio é preenchido; reprocessamento | `test_importacao_nao_sobrescreve_cadastro_homologado` |
| 02-06 Regras de qualidade | Mudança de regra não invalida fatos históricos | — | Regras versionadas (testar, simular, publicar por outra pessoa, desativar); nova versão substitui a anterior; avaliações presas à versão | `test_regra_de_qualidade_versionada_*` |

Roteiro manual: fase 12.J de [roteiro-teste-manual.md](../entrega/roteiro-teste-manual.md).

## 03 — Portal do solicitante

| Tela | Regra de bloqueio (v5) | Já existia | Acrescentado | Teste |
|---|---|---|---|---|
| 03-01 Catálogo pessoal | Só serviços permitidos ao perfil e localidade | Portal de compras, despesas e reembolsos (catálogo de produtos) | Catálogo de serviços internos por área, filtrado por perfis do usuário e filial (`portal/servicos.py`) | `test_portal_servicos_v5::test_catalogo_*` |
| 03-02 Nova solicitação | Serviço define campos e regras, não formulário universal | Formulário fixo por tipo de solicitação de compra | Campos por serviço (tipo, obrigatório, opções, confidencial) validados contra a versão do formulário; mudança gera nova versão | `test_mudanca_de_formulario_*` |
| 03-03 Minhas solicitações | Expor só status e campos não confidenciais | Linha do tempo da solicitação de compra | Visão do solicitante sem anotações internas, histórico interno e campos confidenciais; prazo e atraso | idem |
| 03-04 Pendências | Resposta presa à versão e à solicitação | — | Pergunta do executor com a versão do chamado; resposta a versão antiga recusada (409) | idem |
| 03-05 Confirmação | Resolução técnica e aceite são estados distintos | Recebimento de compra pelo solicitante | Resolver (executor) ≠ aceitar com nota (só solicitante); reabertura com motivo; eventos `service_request_submitted/accepted` | idem |

Roteiro manual: fase 12.K.


## 04 — Compras e suprimentos

| Tela | Regra de bloqueio (v5) | Já existia | Acrescentado | Teste |
|---|---|---|---|---|
| 04-01 Plano de aquisição | Somar demandas com unidades compatíveis, sem duplicar necessidade | Consolidação por categoria; requisição consolidada não entra de novo | Conversão pela tabela de unidades; sem conversão, recusa (`sourcing.criar_consolidada`) | regressão `test_compras_p2p` |
| 04-02 Requisição | Requisição não gera pedido definitivo sem etapa aplicável | OC só sai de cotação vencedora, RFQ adjudicada, contrato ou emergencial aprovado | — | `test_compras*` |
| 04-03 Concorrência/RFQ | Fornecedor não vê ofertas dos concorrentes | Portal mostra só a própria proposta | Envelope fechado opcional (ver 05-03) | `test_portal_fornecedor_v5` |
| 04-04 Mapa técnico e comercial | Oferta não conforme não vence por menor preço | Mapa normalizado e pontuado | Avaliação técnica por proposta; não conforme não pontua nem é adjudicada (`compras/dominio04.py`) | `test_compras_v5::test_proposta_nao_conforme_*` |
| 04-05 Pedido | Versão confirmada preservada; recebimentos ligados ao item | Recebimento por item da OC | Versão registrada na confirmação; revisão só para menos ou data, com motivo; aumento exige novo pedido/aditivo | `test_oc_confirmada_*` |
| 04-06 Painel de fornecedores | Pesos somam 100%; fontes rastreáveis | Scorecard WF-05 (pesos = 100, fórmula e base por métrica) e pesos do RFQ = 100 | — | `test_compras_fornecedor_ciclo` |
| 04-07 NC de fornecimento | Não encerrar disputa sem decisão sobre mercadoria e correção | Divergência de recebimento/nota com decisão | NC de fornecimento: decisão da mercadoria + correção exigida com prazo, contestação respondida, correção verificada; evento `supply_nonconformity_closed` | `test_nc_de_fornecimento_*` |

## 05 — Portal de fornecedores

| Tela | Regra de bloqueio (v5) | Já existia | Acrescentado | Teste |
|---|---|---|---|---|
| 05-01 Meu cadastro | Fornecedor não altera status homologado | Edita só contato; nome, IE e banco por pedido de alteração aprovado | — | `test_portais` |
| 05-02 Documentos exigidos | Documento vencido impede ações conforme a categoria | Documentos enviados e aprovados; certidão vencida barra a homologação | Documento exigido pela categoria vencido/não aprovado bloqueia proposta e confirmação pelo portal (`portal_fornecedor/dominio05.py`) | `test_documento_exigido_*` |
| 05-03 Minhas cotações | Proposta segregada até abertura autorizada | Só a própria proposta | Envelope fechado: comprador sem preços até abrir (após o prazo ou com justificativa de quem aprova); adjudicação só depois | `test_envelope_fechado_*` |
| 05-04 Pedidos recebidos | Confirmar não aumenta preço | Confirmação só com data | Revisão de OC (04-05) também não aumenta | idem 04-05 |
| 05-05 Confirmar entrega | Aviso de embarque ≠ recebimento físico | Aviso vira follow-up; entrada só na conferência | — | `test_portais` |
| 05-06 Contestação | Alteração contratual exige novo pedido/aditivo | Ocorrências com mensagens | Contestação e correção da NC de fornecimento pelo portal | `test_fornecedor_contesta_nc_*` |
| 05-07 Indicadores | Sem dados de concorrentes, sem nota sem base | — | Scorecards publicados só do próprio fornecedor, com fórmula e "sem base" | idem |

Roteiro manual: fase 12.L.


## 06 — Estoque e WMS

| Tela | Regra de bloqueio (v5) | Já existia | Acrescentado | Teste |
|---|---|---|---|---|
| 06-01 Mapa de depósitos | Sem posição negativa; capacidade compatível | Capacidade de peso e volume por endereço | — | `test_estoque_wms` |
| 06-02 Recebimento cego | Divergência sem revelar o esperado antes da contagem | Conferência física cega | — | idem |
| 06-03 Localizar SKU | Disponível não soma depósitos não elegíveis | Bloqueio por endereço e por lote | Endereço de QUARENTENA fora do disponível (`estoque/nucleo._bloqueada`) | `test_dominios_06_09_v5::test_quarentena_*` |
| 06-04 Movimentação | Debitado/creditado uma vez; bloqueio respeitado | Saldo por posição | Transferência interna recusa origem/destino bloqueado, lote bloqueado fora da quarentena e saída da quarentena sem inspeção | idem |
| 06-05 Inventário | Ajuste sem aprovação não permitido | Ajuste aprovado por outro usuário | — | `test_estoque_wms` |
| 06-06 Reservas | Reservas não excedem o disponível | Reserva valida o disponível | — | idem |
| 06-07 Separação | Separado não é expedido | Separação e expedição distintas | — | idem |
| 06-08 Divergências | Avariado não liberado sem decisão de qualidade | Quantidade rejeitada no recebimento não entra; lote em inspeção | Devolução retida até inspeção (ver 07-08) | `test_devolucao_*` |

## 07 — Logística e transportes

| Tela | Regra de bloqueio (v5) | Já existia | Acrescentado | Teste |
|---|---|---|---|---|
| 07-01 Torre logística | Prazo pelo compromisso e fuso corretos | Sistema no fuso de operação (TZ America/Manaus) | — | `test_logistica` |
| 07-02 Planejamento de cargas | Capacidade e compatibilidade física | Peso e volume do veículo/container | — | idem |
| 07-03 Containers/CT-e | Vários pedidos por container; evento sem duplicar | Cargas por container; máquina de estados | — | idem |
| 07-04 Agenda | Depende de disponibilidade e prontidão | Roteiro com janelas e capacidade | — | idem |
| 07-05 Roteiros | Reordenação respeita janelas | Paradas fora da janela exigem justificativa | — | idem |
| 07-06 Entrega digital | Parcial não conclui linhas restantes | Estado ENTREGUE_PARCIAL por parada | — | idem |
| 07-07 Ocorrências | Não alterar promessa sem replanejamento | Ocorrência ajusta previsão operacional, não a promessa do pedido | — | idem |
| 07-08 Devoluções | Não aumentar estoque vendável sem inspeção | — | Devolução de venda entra retida; inspeção libera ou descarta com laudo (`estoque/retorno.py`) | `test_devolucao_de_venda_fica_retida_*` |

## 08 — Financeiro

| Tela | Regra de bloqueio (v5) | Já existia | Acrescentado | Teste |
|---|---|---|---|---|
| 08-01/08-02 Carteira e título 360 | Saldo sem baixa duplicada; conciliável por competência | Baixas com invariantes e estorno | — | `test_financeiro*` |
| 08-03 Crédito | Limite não se eleva sozinho; ninguém aprova a própria exceção | Limites, bloqueios e análise de crédito | Solicitação de limite e exceção decididas por outra pessoa; cadastro recusa subir limite por edição; exceção consumida uma vez (`financeiro/credito_v5.py`) | `test_limite_e_excecao_*` |
| 08-04 Cobranças | Dados só para perfis autorizados | Permissões por recurso | — | `test_cobranca` |
| 08-05 Previsão de caixa | Previsão não substitui posição conciliada | Projeção por títulos | Posição do extrato por conta, com pendências, ao lado da projeção | `test_previsao_*` |
| 08-06 Conciliação | Mesma linha não liquida dois títulos | Movimento já conciliado é recusado | — | `test_bancario` |
| 08-07 Adiantamentos | Compensação ≤ saldo, sem baixa duplicada | Compensação de adiantamentos | — | `test_financeiro_gestao` |

## 09 — Bancário e pagamentos

| Tela | Regra de bloqueio (v5) | Já existia | Acrescentado | Teste |
|---|---|---|---|---|
| 09-01 Contas | Credenciais fora de campos comuns | Segredos cifrados (Fernet) | — | `test_bancario_canais` |
| 09-02 Convênios | Layout por data e convênio | Convênio com layout | — | `test_bancario` |
| 09-03 Lotes | Aprovação presa ao hash do lote | Segregação e workflow na autorização | Hash do conteúdo gravado na autorização e conferido ao gerar a remessa | `test_lote_bancario_*` |
| 09-04 Instruções | Transmitido ≠ liquidado | Estados separados | — | `test_bancario` |
| 09-05 Retornos | Arquivo repetido não liquida duas vezes | Hash do retorno | — | idem |
| 09-06 Extratos | Chave estável por conta e origem | Importação OFX/CNAB idempotente | — | idem |
| 09-07 Ocorrências | Resultado desconhecido exige consulta | Estado RESULTADO_DESCONHECIDO e consulta | — | idem |
| 09-08 Reconciliação | Diferença sem evidência não conclui | Soma precisa bater | — | idem |

Roteiro manual: fase 12.M.


## 10 — Fiscal brasileiro

| Tela | Regra de bloqueio (v5) | Já existia | Acrescentado | Teste |
|---|---|---|---|---|
| 10-01 Caixa fiscal | Só empresa/filial autorizadas | Escopo por filiais permitidas em todas as consultas | — | `test_seguranca*` |
| 10-02 Documentos | Documento autorizado não é editado diretamente | Só documento em aberto é alterado; autorizada só por evento (CC-e, cancelamento) | — | `test_nfe` |
| 10-03 Regras de tributação | Seleção determinística por contexto e versão | Prioridade → especificidade → id; cálculo gravado no item | Cada alteração guarda a versão anterior (quem/quando/valores) (`fiscal/dominio10.py`) | `test_fiscal_v5::test_alterar_regra_*` |
| 10-04 Apurações | Não misturar competência e emissão sem regra | Apuração por competência | — | `test_apuracao_fiscal` |
| 10-05 Obrigações | Entrega confirmada só com recibo | Calendário e entrega | Recibo/protocolo obrigatório para dar como entregue | `test_obrigacao_so_entregue_com_recibo` |
| 10-06 Divergências | Correção mantém histórico | CC-e com sequência; complementares referenciadas | — | `test_documentos_fiscais` |
| 10-07 Painel de rejeições | Sem retransmitir em laço sem mudar a causa | Rejeição registrada no documento | Registro de cada rejeição com hash do XML; retransmissão recusada com o mesmo XML (exceto transitórias); painel | `test_nfe_rejeitada_*` |

Roteiro manual: fase 12.N.


## 11 — Contabilidade

| Tela | Regra (v5) | Já existia | Acrescentado | Teste |
|---|---|---|---|---|
| 11-01/11-02 Razão e contabilização | Sem multiplicar partidas; débito = crédito | Validação de partidas dobradas por lançamento | — | `test_contabil*` |
| 11-03 Conciliações | Não concluir com diferença sem tratamento formal | Justificativa por conta | Fechamento forçado recusado com conciliação pendente | `test_contabil_gestao` |
| 11-04 Competências | Período encerrado sem edição direta | Lançamento em período fechado recusado | Reabrir só pela reabertura com motivo (a tela de períodos não reabre) | `test_dominios_11_13_v5::test_periodo_*` |
| 11-05 Fechamento | Conciliação obrigatória antes de fechar | Checklist do fechamento | Conciliação não pode ser forçada | `test_contabil_gestao` |
| 11-06/11-07 Demonstrações e eliminações | Rastreáveis; eliminação não apaga | Drill-down e eliminação em lançamentos próprios | — | `test_contabil_gestao` |

## 12 — Controladoria e orçamento

| Tela | Regra (v5) | Já existia | Acrescentado | Teste |
|---|---|---|---|---|
| 12-01/12-02 Planejamento e ciclos | Premissas versionadas; baseline imutável | Só rascunho é editado; cópia de versão com premissas; aprovação | — | `test_controladoria` |
| 12-03 Centro de resultado | Atribuição por vigência histórica | Centro de custo pertence a um CR | Histórico com `vigente_desde/ate` e consulta da atribuição em uma data | `test_centro_de_resultado_*` |
| 12-04/12-06 Forecast e cenários | Projeção não substitui fato; cenário não oficial | Forecast separado do realizado; disponível só do orçamento aprovado | — | `test_controladoria` |
| 12-05 Rentabilidade | Mesmo custo não rateado duas vezes | Uma execução por regra e competência | Outra regra do mesmo centro de origem na competência é recusada | `test_mesmo_custo_*` |
| 12-07 Desvios | Denominador zero tratado | Desvio percentual nulo sem orçado | — | idem |

## 13 — Comercial, CRM e vendas

| Tela | Regra (v5) | Já existia | Acrescentado | Teste |
|---|---|---|---|---|
| 13-01 Agenda comercial | Sem sobreposição sem exceção | Atividades por data | Horário (das/até) e recusa de sobreposição sem justificativa | `test_agenda_comercial_*` |
| 13-02 Cliente 360 | Sem dados de outra empresa | Escopo por coligada e carteira | Cadastro 360 (domínio 02) | `test_cadastros_mestres_v5` |
| 13-03 Oportunidades | Probabilidade não cria pedido/receita | Pedido só por conversão explícita | — | `test_comercial_crm` |
| 13-04 Briefing | Mudança após aceite gera versão | Briefing de engenharia versionado | — | `test_engenharia_tecnico` |
| 13-05 Propostas | Preço/margem do serviço oficial | Tabela de preço e política de desconto/alçada | — | `test_formalizacao` |
| 13-06 Formalizações | Mudança material invalida decisão anterior | Alteração após aprovação só por aditivo (nova versão) | — | idem |
| 13-07 Carteira | Distingue venda, entrega, faturamento, recebimento | Carteira com estados separados | — | idem |
| 13-08 Marcas e fluxos | Fluxo Bontempo não imposto a outras marcas | Fluxo por marca (planejados × mobiliário) | — | idem |


## 15 — Patrimônio

| Tela | Regra (v5) | Já existia | Acrescentado |
|---|---|---|---|
| 15-01/15-02 Mapa e ficha do bem | Identidade estável; não excluir bem com histórico | Plaqueta única; sem exclusão; eventos | — |
| 15-03 Inventário | Divergência com evidência antes de mudar custódia | Avaria exige evidência | Atualizar localização exige evidência de cada bem com local divergente |
| 15-04 Transferência | Localização muda após aceite | Aceite da origem e do destino | — |
| 15-05 Histórico de manutenção | Ocorrência no ativo certo | OS ligada ao equipamento/bem | — |
| 15-06 Alienação/descarte | Baixa e destinação conciliadas | Baixa com aprovação segregada, NF/título na venda | — |

## 17 — Produção e MRP

| Tela | Regra (v5) | Já existia | Acrescentado |
|---|---|---|---|
| 17-01 Engenharia/BOM | Produto de fabricante externo não vira produção própria | OP e MPS exigem ficha técnica ativa | — |
| 17-02 Roteiros | Tempos e capacidade na unidade certa | Roteiro com quantidade de referência | — |
| 17-03 Capacidade | Não prometer prazo sem manutenção e folgas | Capacidade por dias da semana | Calendário da filial e horas de manutenção planejada dos equipamentos vinculados ao centro (`producao/capacidade_v5.py`), usados no MPS |
| 17-04/17-05 Ordens e apontamentos | Consumo só por movimento; sem apontar acima sem política | Tolerâncias de consumo e produção | — |
| 17-06/17-07 Desvios e inspeções | Refugo não é item bom; lote reprovado fora do vendável | Refugo separado; lote bloqueado | — |
| 17-08 Alteração técnica | Nova revisão não muda OP em andamento | OP copia a ficha vigente na criação | — |

## 18 — Qualidade

Planos de controle versionados com unidade obrigatória (18-01); falha bloqueia lotes conforme gravidade (18-02, WF-06);
NC não encerra por tarefa concluída e CAPA com eficácia (18-03 a 18-05, WF-06); auditor diferente do auditado (18-06);
indicadores com denominador nulo tratado (18-07).

## 19 — Manutenção e facilities

| Tela | Regra (v5) | Já existia | Acrescentado |
|---|---|---|---|
| 19-01 Mapa de instalações | Local estável | Equipamento/instalação com localização | — |
| 19-02 Plano preventivo | Sem saltar períodos em silêncio | Uma OS por vez por plano; reprogramação com motivo | — |
| 19-03 Chamados | Risco de segurança aciona bloqueio | Inspeção com risco alto/crítico gera solicitação emergencial; local PARADO interditado (F14) | — |
| 19-05 OS | Liberar equipamento só após teste e inspeção final | Operações e apontamento obrigatórios | Conclusão exige teste funcional aprovado e inspeção final registrada |
| 19-06/19-07 Histórico e laudos | Histórico imutável; laudo com evidência | Eventos; inspeção exige foto/assinatura | — |


## 20 a 30 — Serviços, portal do cliente, contratos, importação, integrações, workflow, segurança, administração técnica, BI, documentos e LGPD

Conferência tela a tela (regra de bloqueio da v5 → onde está no código):

| Domínio | Já atendido no código | Acrescentado neste corte |
|---|---|---|
| 20 Serviços | Chamado/OS/aceite separados (WF-10, `servicos/campo.py`); garantia por termo; peças por lote sem estoque fictício | — |
| 21 Portal do cliente | Consultas sempre pelo cliente da sessão; documento assinado imutável; consentimento de marketing separado do transacional | — |
| 22 Contratos | Cláusula obrigatória reimposta; só minuta altera; aditivo é nova versão; assinatura com hash; prazos processuais com calendário | Obrigação só é cumprida com evidência registrada (22-07) |
| 23 Importação | Permissão por entidade; modelo versionado; prévia (simular); linha inválida não trava as outras; idempotência por chave | Cadastro homologado não é sobrescrito (02-05) |
| 24 Integrações | Segredos cifrados e nunca devolvidos; ID externo canônico; outbox idempotente; tentativas limitadas | Chave externa não re-aponta sem saneamento (02-04) |
| 25 Workflow/BPM | Instância presa à versão do processo; devolução preserva trâmite; exceções com prazo e autoridade | Relógio do SLA corre só em dia útil do calendário corporativo (25-07) |
| 26 Segurança | Sessão no servidor, revogável; usuário inativo derrubado a cada requisição; negar por padrão; escopo por filial; revisão de acessos segregada | — |
| 27 Administração técnica | Restauração pela aplicação só em ambiente isolado; backup com histórico; jobs com registro de execução | — |
| 28 BI | KPI versionado; alerta deduplicado (F18 no primeiro disparo); estimativa separada do realizado | — |
| 29 Documentos | Versão publicada imutável; aprovação por hash; legal hold impede descarte | — |
| 30 LGPD | Inventário de tratamento com base legal; anonimização respeita guarda fiscal (5 anos); incidentes com prazo | — |

Teste novo: `test_dominios_20_30_v5.py` (SLA) e `test_contratos` (evidência obrigatória).
