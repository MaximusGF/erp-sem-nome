# Levantamento lane D e IJP One — 22/10/2026

Leitura de `docs/divisao-trabalho.md`, `docs/comercial-ijp.md` e dos quatro arquivos IJP One na raiz. Conferência estática de modelos, rotas, serviços, frontend e testes; este levantamento não declara execução de testes nem homologação externa.

## Escopo e ordem

A divisão manda executar B → C → D, em branches próprias. Lane D é dona de vendas em movimentos, consultas, formalizacao e dos novos logistica, servicos, projetos, contratos, portal_cliente e portal_fornecedor. São 86 telas pendentes/parciais na contagem do documento. Os seis módulos novos ainda não existem no baseline. Plataformas/financeiro/fiscal/contábil/integrações/workflow pertencem à lane A.

Os novos arquivos IJP acrescentam **30 contratos de tela, 402 campos, 31 transições, 9 épicos e 18 cenários de aceitação**. As histórias se sobrepõem parcialmente ao Atlas original: não somar 30 ao total sem reconciliação. `IJP_One_Contratos_Exemplo.json` declara exemplos fictícios, não schemas Salesforce/Focco/TOTVS. Preservar essa distinção.

## Mapa de requisitos novos

| Contrato | Campos | Situação observada / lacuna principal |
|---|---:|---|
| COR-001 | 11 | Fundação corporativa existente; vigência, política, moeda/fuso e marcas precisam reconciliação lane A |
| MDM-001/002 | 27 | IDs externos e produtos existem; falta demonstrar unicidade por tenant, revisão de identidade, variantes e snapshots |
| COM-001 | 13 | Dossiê/ambientes existem; faltam autorização por carteira/empresa, versões de ambientes, anexos técnicos e saúde por compromissos |
| COM-002 | 21 | Formalização existe; faltam versões imutáveis/hash, políticas congeladas e dimensões independentes de assinatura/financeiro/execução |
| COM-003 | 20 | Itens/medidas/caixas existem; IDs trocados a cada salvamento, falta versão de preço/configuração e promessa por item |
| COM-004 | 12 | Aprovações sequenciais existem; falta ligação a workflow com alçada/SoD/versão submetida e evidência imutável |
| COM-005 | 13 | Medidas e acabamento armazenados; configurador técnico versionado, compatibilidade e hash não existem |
| INT-001/002 | 24 | Compromissos e grafo de dependências não existem; não confundir pendências atuais com obrigações verificáveis |
| INT-003/004 | 26 | Simulação isolada e ATP/CTP não existem; requerem snapshot, disponibilidade elegível e capacidade/calendário |
| PUR-001/WMS-001 | 26 | Compras/reservas existem; validar vínculo por item, concorrência, escopo proprietário e fornecedor homologado na lane C |
| LOG-001 | 14 | Execuções comerciais cobrem entrega parcial/montagem/aceite; faltam volumes, restrições de acesso, expedição separada, custos e incidente por item |
| FIN-001/BNK-001 | 31 | Financeiro/bancário existem; contratos oficiais, escopo externo e estados de resultado desconhecido são lane A |
| FIS-001/002/ACC-001 | 41 | Fiscal/contábil existem; versão fiscal, vigência, duplicidade e evento contábil exigem auditoria lane A |
| HR-001 | 11 | Folha existe; capacidade, habilidades, escala e agregação protegida são novos na lane B |
| CON-001/002/003 | 40 | Monitor/importação/reconciliação parcial; proprietário por campo, tenant, mapping version e timeout são lane A |
| INT-005/006/007/008 | 50 | Riscos, mineração, catálogo KPI certificado e passaporte não existem; cubos/SQL existentes não satisfazem esses processos |
| PORT-001 | 11 | Portal existente é do solicitante interno. Portal cliente com titularidade por documento não existe |
| SEC-001 | 11 | RBAC existente; provar SoD/alçada/serviços/expiração/MFA por política em cooperação B/A |

## Matriz de estados e efeitos

Formalização: 12 transições. `salvar`, `enviar`, `devolver`, `conferir`, aprovar comercial/financeiro, `assinar`, liberar produção, aditivo e cancelamento possuem correspondências parciais. Não há `aprovada_internamente → enviar_para_assinatura` com protocolo do provedor, `aceita → confirmar` gerando pedido e compromissos em operação idempotente, `formalizada → liberar_atendimento` por item, nem encerramento por obrigações concluídas. Cancelamento ocorre diretamente, sem estado de análise/compensações. As aprovações não prendem a decisão a snapshot imutável/alçada/SoD.

Compromissos: 6 transições ausentes (ativar, iniciar, bloquear, desbloquear, concluir, replanejar). Necessários: evidência de conclusão, dependências impeditivas sem ciclos, prazo baseline preservado, versão concorrente, evento de causa e recálculo rastreável. Não basta CRUD.

Pagamento: 8 transições, fora da lane D. Confirmar aceite sem baixa, liquidação com evidência por item, rejeição sem baixa e timeout como resultado desconhecido antes de qualquer reenvio.

Integrações: 5 transições, fora da lane D. Validar schema/assinatura/autorização, chave idempotente, protocolo real, timeout desconhecido e retry da mesma operação após reconciliação.

## Riscos concretos no código atual

- `formalizacao/service.py:287`: salvar rascunho apaga/recria itens (`f.itens.clear()`), contrariando identificador imutável. Alteração de DEVOLVIDA conserva indicadores de aprovação/exceção, que precisam invalidar ou referenciar versão.
- `service.devolver`: aceita quase todo estado aberto, incluindo execução; retorno a DEVOLVIDA permite editar documento já contratado. Restringir e direcionar a aditivo.
- `service.aprovar_comercial` e `aprovar_financeira`: guardam autor/data/parecer, mas não verificam SoD/alçada versionada.
- `service.assinar`: data e número do contrato bastam, sem evidência da versão ou protocolo de assinatura.
- `router._dossie`/listar dossiês: não recebem contexto/escopo, retornando carteira consolidada sem filtro de empresa ou titularidade. Não reutilizar como API de portal.
- `service.validar`: bloqueios são strings; contrato novo pede código, caminho do campo, regra e severidade.
- Consultas SQL/cubos oferecem execução e exportação, mas não equivalem a KPI com grão, fórmula versionada, origem, frescor, certificação e drilldown reconciliado.

## Aceitação e primeiro bloco D

Primeiro bloco D, após B e C: fechar COM-001/002/003 e transições de formalização. (1) escopo de acesso, (2) item estável e snapshot/versionamento, (3) devolução restrita e invalidação de aprovações, (4) evidência de assinatura, (5) confirmação idempotente e vínculo dos efeitos. Testar rascunho sem condição persistindo e submissão indicando campo; medida após assinatura exigindo aditivo e preservando original; Focco com revisão pendente bloqueando fábrica; título externo sem duplicidade; empresa/carteira indevida negada no backend.

Depois: logística com entrega parcial e aceite por item; compromissos/grafo/prazos; promessa ATP/CTP; simulação sem escrita; portal com prova de isolamento; KPI conciliado e passaporte. Restantes 18 cenários do backlog devem virar rastreabilidade teste → requisito, inclusive estoque concorrente, fornecedor mudando prazo, timeout bancário, fiscal duplicado/vigência, contábil duplicado, privacidade RH, conector indisponível e autoaprovação.

Interfaces necessárias: A fornece financeiro/análise de crédito/títulos, contabilização, workflow/alçadas, eventos/identidade/reconciliação; C fornece reserva elegível/concorrente e necessidade/compra; B fornece capacidade agregada e IAM/documentos. Não duplicar esses serviços dentro de formalizacao.

Dependências externas reais: credenciais e contratos oficiais Salesforce/Focco/RM, provedor assinatura e matriz corporativa de sistema dono, regras de marca e políticas aprovadas. Podem ser simuladas explicitamente em teste, nunca apresentadas como integração homologada.
