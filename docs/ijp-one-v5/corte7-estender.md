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
