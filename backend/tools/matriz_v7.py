"""Fase 1 da V7: preenche MATRIZ_152_CAPACIDADES_OPERACIONAIS com a situação real do código.

Para cada OPS: situação (EXISTENTE COMPLETO | EXISTENTE PARCIAL | SOMENTE UI | NÃO ENCONTRADO | NÃO APLICÁVEL),
lacuna, decisão e termos de busca. As evidências (telas, APIs e tabelas com arquivo:linha) vêm do inventário da
Fase 0 (docs/v7/inventario), casando os termos com rotas, caminhos de API e nomes de tabela — nada é inventado.
Saída: docs/v7/MATRIZ_152_PREENCHIDA.csv (mesmas colunas da matriz + gap).
"""
import csv
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
INV = RAIZ / "docs" / "v7" / "inventario"

C, P, U, N, NA = "EXISTENTE COMPLETO", "EXISTENTE PARCIAL", "SOMENTE UI", "NÃO ENCONTRADO", "NÃO APLICÁVEL"
WEB_OK = "fluxo web completo; falta o canal móvel/operacional do V7"

# id: (situação, decisão, lacuna, termos de rota/API, termos de tabela)
MAPA = {
    "OPS-01-01": (P, "ESTENDER", "existe espelho, tratamento e importação de marcações do REP (AFD); não existe marcação pelo próprio "
                  "colaborador (PWA/quiosque) com comprovante. Marcação legal exige REP-P registrado (Portaria 671) ou REP-C/REP-A homologado",
                  ["/folha/ponto", "/importacao/ponto", "/ponto"], ["ponto", "marcac"]),
    "OPS-01-02": (C, "REUTILIZAR", "portal de serviços internos com catálogo, fila, aceite e reabertura (domínio 03); falta só o modo PWA instalável",
                  ["/portal/servicos", "/portal/chamados", "/portal"], ["chamado", "servico_interno", "solicitac"]),
    "OPS-01-03": (C, "REUTILIZAR", "PDI com proposta do colaborador, pacto, evidências e avaliação independente", ["/rh/meu-desenvolvimento", "/desenvolvimento"], ["rh_pdi", "proficien"]),
    "OPS-01-04": (C, "REUTILIZAR", "central de tarefas do workflow com delegação e SLA em dias úteis", ["/workflow/tarefas", "/workflow/delegacoes"], ["wkf_tarefa", "delegac"]),
    "OPS-02-01": (P, "ESTENDER", "CRM com leads, atividades e oportunidades; falta caixa omnichannel (WhatsApp/e-mail/telefone) e consentimento por canal",
                  ["/crm/leads", "/crm/oportunidades", "/crm/carteira"], ["crm_lead", "crm_atividade", "oportunidade"]),
    "OPS-02-02": (P, "ESTENDER", "configurador de produto com regras (IJP Intelligence) e simulador de margem; falta modo tablet guiado no showroom",
                  ["/inteligencia", "/crm/simulador"], ["configur", "regra_configurador"]),
    "OPS-02-03": (C, "REUTILIZAR", "promessa ATP/CTP por produto, reservas com prazo e compromissos com dependência", ["/inteligencia", "/crm/reservas", "/estoque/disponivel"], ["promessa", "reserva"]),
    "OPS-02-04": (C, "REUTILIZAR", "formalização com conferência, margem, aprovação, liberação, aditivo e dossiê do projeto", ["/comercial/formalizacoes", "/comercial/dossies"], ["formaliz", "dossie"]),
    "OPS-03-01": (P, "ESTENDER", "pedido de venda e NFC-e no PDV existem; falta tela de balcão/quiosque para tablet com carrinho e aceite",
                  ["/vendas", "/fiscal/nfce", "/movimentos"], ["moviment", "nfce"]),
    "OPS-03-02": (P, "ESTENDER", "carteira por vendedor existe; falta vínculo arquiteto ↔ obra ↔ comissão e app do consultor", ["/crm/carteira", "/comercial/marcas"], ["carteira", "comiss"]),
    "OPS-03-03": (P, "ESTENDER", "atividades com horário e sobreposição e agenda do showroom; falta app de visita com briefing e fotos offline",
                  ["/crm/leads", "/expansao/agenda_showroom", "/expansao/atendimento_consultivo"], ["atividade"]),
    "OPS-03-04": (P, "ESTENDER", "compromissos e riscos (Intelligence) detectam atraso; falta aviso ao cliente com concordância registrada",
                  ["/inteligencia"], ["compromisso", "risco_negocio"]),
    "OPS-04-01": (P, "CRIAR", "OS, execução com checklist e evidência, campo e aceite existem no web; falta APP OFFLINE do técnico (fila local, sync, fotos)",
                  ["/servicos/campo", "/servicos/execucao", "/servicos/ordens"], ["servico", "ordem_servico", "checklist"]),
    "OPS-04-02": (C, "REUTILIZAR", "agenda de técnicos com jornada, região, habilidades e janelas livres", ["/servicos/agenda"], ["tecnico", "agenda"]),
    "OPS-04-03": (P, "ESTENDER", "materiais da OS consomem estoque; falta kit do técnico (estoque em veículo) com devolução e reconciliação",
                  ["/servicos/ordens", "/estoque/requisicoes"], ["requisic", "consumo"]),
    "OPS-04-04": (P, "ESTENDER", "ambientes da engenharia têm aptidão/checklist de obra; falta pré-visita respondida pelo cliente no portal",
                  ["/engenharia/contratos", "/servicos/portal"], ["ambiente", "checklist"]),
    "OPS-05-01": (P, "ESTENDER", "chamados kanban com SLA e triagem; falta entrada por WhatsApp Business API (contrato Meta/BSP)",
                  ["/servicos/chamados", "/servicos/triagem", "/servicos/sla"], ["chamado", "sla"]),
    "OPS-05-02": (N, "CRIAR", "não há roteiro de diagnóstico guiado com questionário versionado", ["/servicos/triagem"], ["triagem"]),
    "OPS-05-03": (C, "REUTILIZAR", "garantia por item, triagem de cobertura legal/contratual e garantias de serviço", ["/crm/garantias", "/servicos/garantias", "/servicos/triagem"], ["garantia"]),
    "OPS-05-04": (P, "ESTENDER", "reclamações viram NC/CAPA; falta agrupamento de reincidência e pesquisa de satisfação", ["/qualidade/reclamacoes", "/qualidade/indicadores"], ["reclamac"]),
    "OPS-06-01": (P, "ESTENDER", "categorias com comprador, painel e savings; falta plano de categoria (risco, estratégia, revisão)", ["/compras/categorias", "/compras/painel"], ["categoria"]),
    "OPS-06-02": (C, "REUTILIZAR", "RFQ com critérios ponderados, propostas, mapa normalizado e rodadas de negociação", ["/compras/rfq", "/compras/propostas", "/compras/mapa", "/compras/negociacao"], ["rfq", "proposta"]),
    "OPS-06-03": (P, "ESTENDER", "acompanhamento de OC por item com follow-up e saldo; falta ASN e remessas múltiplas por linha com ETA de fonte",
                  ["/compras/ordens", "/logistica/rastreamento", "/logistica/containers"], ["ordem_compra", "follow", "container"]),
    "OPS-06-04": (C, "REUTILIZAR", "convite, documentos, qualificação com a Qualidade, scorecard e bloqueio (WF-05)", ["/compras/desenvolvimento-fornecedores", "/compras/fornecedores-ciclo"], ["fornecedor_ciclo", "scorecard"]),
    "OPS-07-01": (C, "REUTILIZAR", "portal do fornecedor com autocadastro, documentos e homologação", ["/portais/cadastros", "/portais/fornecedores", "/portal-fornecedor"], ["portal", "documento_fornecedor"]),
    "OPS-07-02": (P, "ESTENDER", "fornecedor confirma OC no portal; falta confirmação por linha com data e ASN (aviso de expedição)", ["/portal-fornecedor", "/compras/ordens"], ["confirmac"]),
    "OPS-07-03": (N, "CRIAR", "não existe agendamento de doca/janela de recebimento", ["/doca", "/agendamento"], ["doca"]),
    "OPS-07-04": (C, "REUTILIZAR", "NC de fornecimento contestada e corrigida pelo fornecedor no portal (domínios 04/05)", ["/compras/nc-fornecimento", "/portal-fornecedor"], ["nc_fornec"]),
    "OPS-08-01": (P, "CRIAR", "entrada com conferência cega e qualidade existem no web; falta CANAL COLETOR (leitura de código de barras, tela de bolso)",
                  ["/estoque/entradas", "/estoque/conferencias", "/compras/recebimentos"], ["entrada", "conferencia", "recebimento"]),
    "OPS-08-02": (P, "ESTENDER", "endereçamento por zonas/posições e sugestões; falta tarefa dirigida no coletor", ["/estoque/enderecos", "/estoque/sugest"], ["endereco"]),
    "OPS-08-03": (P, "ESTENDER", "picking FEFO e packing com volumes no web; falta execução no coletor com leitura", ["/estoque/separacao", "/estoque/expedicao"], ["separac", "expedic", "volume"]),
    "OPS-08-04": (P, "ESTENDER", "inventário com contagem cega, recontagem e ajuste por outra pessoa; falta coletor offline", ["/estoque/inventarios", "/estoque/ajustes"], ["inventario", "ajuste"]),
    "OPS-09-01": (C, "REUTILIZAR", "disponível a prometer (ATP) e CTP no IJP Intelligence", ["/inteligencia", "/estoque/disponivel-a-prometer"], ["promessa", "saldo"]),
    "OPS-09-02": (P, "ESTENDER", "lotes com validade e rastreio; falta tonalidade/calibre (cerâmica/porcelanato) e reserva do mesmo lote",
                  ["/estoque/lotes"], ["lote"]),
    "OPS-09-03": (C, "REUTILIZAR", "amostras e empréstimos no showroom (motor da Expansão)", ["/expansao/amostra", "/expansao/emprestimo_amostra"], ["exp_"]),
    "OPS-09-04": (C, "REUTILIZAR", "quarentena com decisão por item, laudo e autorização segregada", ["/qualidade/quarentenas", "/estoque/qualidade"], ["quarentena"]),
    "OPS-10-01": (P, "CRIAR", "apontamento por operação com refugo e paradas no web; falta TERMINAL de chão de fábrica (quiosque)",
                  ["/producao/apontamentos", "/producao/paradas", "/producao/ordens"], ["apontamento", "parada"]),
    "OPS-10-02": (P, "ESTENDER", "MPS com carga × capacidade e calendário da filial; falta sequenciamento fino por recurso/turno", ["/producao/mps", "/producao/centros"], ["mps", "centro_trabalho"]),
    "OPS-10-03": (P, "ESTENDER", "requisição contra OP e séries/lotes; falta leitura no coletor e vínculo serial↔OP", ["/producao/requisicoes", "/estoque/series"], ["serie", "requisic"]),
    "OPS-10-04": (C, "REUTILIZAR", "paradas de produção e de equipamento com OS de manutenção e indicadores", ["/producao/paradas", "/manutencao/paradas"], ["parada"]),
    "OPS-11-01": (P, "CRIAR", "vistoria/medição com evidências no web (engenharia Bontempo); falta APP OFFLINE do medidor com medidas em mm por parede",
                  ["/engenharia/minhas-visitas", "/engenharia/agenda", "/engenharia/contratos"], ["eng_", "visita", "medic"]),
    "OPS-11-02": (C, "REUTILIZAR", "desenvolvimento técnico com revisões presas ao hash, conferência por outra pessoa e aceite", ["/engenharia/desenvolvimento"], ["eng_"]),
    "OPS-11-03": (C, "REUTILIZAR", "aptidão do ambiente, agenda e exceções aprovadas pela gerência", ["/engenharia/agenda", "/engenharia/aprovacoes"], ["eng_"]),
    "OPS-11-04": (C, "REUTILIZAR", "dossiê do projeto e pasta da engenharia", ["/comercial/dossies", "/engenharia/contratos"], ["dossie"]),
    "OPS-12-01": (C, "REUTILIZAR", "portfólio estratégico e iniciativas (Expansão/PMO)", ["/expansao/iniciativa"], ["exp_"]),
    "OPS-12-02": (C, "REUTILIZAR", "EAP com dependências, cronograma, caminho crítico e linha de base", ["/projetos/eap", "/projetos/cronograma", "/projetos/linha-base"], ["projeto", "atividade"]),
    "OPS-12-03": (C, "REUTILIZAR", "alocação semanal com capacidade e competência exigida", ["/projetos/alocacoes", "/rh/capacidade"], ["alocac"]),
    "OPS-12-04": (C, "REUTILIZAR", "benefícios e resultados (PMO) e encerramento com lições", ["/expansao/beneficio", "/projetos/encerramento"], ["exp_", "encerramento"]),
    "OPS-13-01": (P, "ESTENDER", "campanhas com segmento e consentimento; falta disparo real (e-mail/WhatsApp) — hoje nada é enviado para fora",
                  ["/expansao/campanha", "/expansao/segmento", "/lgpd/consentimentos"], ["exp_", "consentimento"]),
    "OPS-13-02": (P, "ESTENDER", "eventos para arquitetos; falta check-in por QR na recepção", ["/expansao/evento_marketing"], ["exp_"]),
    "OPS-13-03": (C, "REUTILIZAR", "materiais e identidade com aprovação por outra pessoa", ["/expansao/material_marca"], ["exp_"]),
    "OPS-13-04": (P, "ESTENDER", "análise de campanha e experimentos; falta modelo de atribuição multi-toque", ["/expansao/analise_campanha", "/expansao/experimento"], ["exp_"]),
    "OPS-14-01": (P, "ESTENDER", "agenda e atendimento consultivo do showroom; falta tela de concierge em tablet com check-in", ["/expansao/agenda_showroom", "/expansao/atendimento_consultivo"], ["exp_"]),
    "OPS-14-02": (P, "ESTENDER", "mapa do showroom com peças; falta leitura de QR da peça no tablet", ["/expansao/peca_showroom"], ["exp_"]),
    "OPS-14-03": (C, "REUTILIZAR", "empréstimo de amostras com prazo de devolução", ["/expansao/emprestimo_amostra"], ["exp_"]),
    "OPS-14-04": (P, "ESTENDER", "orçamento de venda com versões; falta montagem a partir das peças do ambiente no tablet", ["/crm/orcamentos", "/expansao/peca_showroom"], ["orcamento"]),
    "OPS-15-01": (C, "REUTILIZAR", "briefing de produto e protótipos com ensaios (PLM)", ["/expansao/briefing_produto", "/expansao/prototipo"], ["exp_"]),
    "OPS-15-02": (C, "REUTILIZAR", "ECO com aprovação segregada; ficha técnica (BOM) versionada", ["/expansao/eco", "/producao/fichas"], ["exp_", "ficha"]),
    "OPS-15-03": (C, "REUTILIZAR", "configurador com regras de compatibilidade publicadas por outra pessoa", ["/inteligencia"], ["configur"]),
    "OPS-15-04": (P, "ESTENDER", "lançamento e portfólio; falta fim de vida (EOL) com substituto validado", ["/expansao/lancamento", "/cadastros/produtos"], ["produto"]),
    "OPS-16-01": (C, "REUTILIZAR", "banco de ideias com triagem", ["/expansao/ideia"], ["exp_"]),
    "OPS-16-02": (C, "REUTILIZAR", "experimentos e pilotos com autorização segregada", ["/expansao/experimento", "/expansao/piloto"], ["exp_"]),
    "OPS-16-03": (P, "ESTENDER", "redesenho de processos (BPM) e motor de regras; falta laboratório com medição de tempo manual × automatizado",
                  ["/expansao/redesenho_processo", "/config/regras"], ["regra"]),
    "OPS-16-04": (C, "REUTILIZAR", "melhoria contínua com ganho medido", ["/expansao/melhoria"], ["exp_"]),
    "OPS-17-01": (C, "REUTILIZAR", "crédito com perfil, limites, exceções e aprovação por outra pessoa", ["/cadastros/credito"], ["credito"]),
    "OPS-17-02": (C, "REUTILIZAR", "cobrança, régua e renegociação com acordo", ["/financeiro/cobranca", "/tesouraria/regua", "/financeiro/renegociacao"], ["cobranca", "regua", "acordo"]),
    "OPS-17-03": (C, "REUTILIZAR", "retornos bancários, Pix, cartões e conciliação", ["/bancario/retornos", "/cobranca/pix", "/cobranca/cartoes", "/bancario/conciliacao"], ["retorno", "pix", "conciliac"]),
    "OPS-17-04": (P, "ESTENDER", "portal do cliente existe; falta 2ª via e envio de comprovante pelo cliente", ["/portal-cliente", "/portais/contas"], ["portal"]),
    "OPS-18-01": (C, "REUTILIZAR", "fluxo de caixa realizado/previsto, posição conciliada e projeção com cenários (BI)", ["/financeiro/fluxo", "/tesouraria/posicao", "/bi/fluxo"], ["fluxo"]),
    "OPS-18-02": (C, "REUTILIZAR", "programação e fábrica de pagamentos com hash do lote e aprovação segregada", ["/financeiro/programacao", "/bancario/pagamentos"], ["lote_pagamento", "programac"]),
    "OPS-18-03": (C, "REUTILIZAR", "conciliação OFX com sugestões e divergências", ["/bancario/conciliacao"], ["conciliac", "extrato"]),
    "OPS-18-04": (P, "ESTENDER", "adiantamentos e prestação de contas com aprovação; falta captura de comprovante pelo celular", ["/financeiro/prestacoes", "/financeiro/adiantamentos"], ["prestac", "adiantamento"]),
    "OPS-19-01": (P, "ESTENDER", "fechamento e reabertura com motivo; falta checklist de tarefas de fechamento com evidência por responsável",
                  ["/contabil/fechamento", "/contabil/periodos"], ["periodo"]),
    "OPS-19-02": (C, "REUTILIZAR", "conciliação contábil com clientes, fornecedores, bancos e estoque", ["/contabil/conciliacao"], ["conciliac"]),
    "OPS-19-03": (C, "REUTILIZAR", "competência, provisões e eventos de contabilização", ["/contabil/competencia", "/contabil/eventos"], ["evento_contab", "provis"]),
    "OPS-19-04": (C, "REUTILIZAR", "consolidação com eliminação intercompany e espelhos", ["/contabil/consolidacao", "/contabil/espelhos"], ["consolid"]),
    "OPS-20-01": (C, "REUTILIZAR", "DF-e recebidos com manifestação, fila de XML e regras por fornecedor", ["/fiscal/recebidos", "/fiscal/entradas-xml"], ["dfe", "xml"]),
    "OPS-20-02": (C, "REUTILIZAR", "painel de rejeições com causa e sem reenvio em laço", ["/fiscal/rejeicoes", "/fiscal/nfe"], ["rejeic"]),
    "OPS-20-03": (C, "REUTILIZAR", "apuração, SPED, Reinf e obrigações com recibo", ["/fiscal/apuracao", "/fiscal/obrigacoes"], ["apurac", "obrigac"]),
    "OPS-20-04": (C, "REUTILIZAR", "eventos de NF-e (cancelamento, CC-e) e repositório fiscal", ["/fiscal/nfe", "/documentos/fiscal"], ["evento_nfe"]),
    "OPS-21-01": (C, "REUTILIZAR", "competências, escalas versionadas, PDI e avaliação independente", ["/rh/competencias", "/rh/pdi"], ["competenc", "rh_pdi"]),
    "OPS-21-02": (P, "ESTENDER", "requisição de vaga, recrutamento, admissão e onboarding; falta portal do candidato", ["/folha/vagas", "/folha/recrutamento", "/rh/onboarding"], ["vaga", "candidat"]),
    "OPS-21-03": (C, "REUTILIZAR", "carreira, trilhas e mobilidade", ["/rh/carreira"], ["carreira"]),
    "OPS-21-04": (N, "CRIAR", "não há pesquisa de clima com anonimização por limiar", ["/rh/clima"], ["clima"]),
    "OPS-22-01": (P, "CRIAR", "importa AFD de REP e trata ponto; falta coleta própria (REP-P exige registro e responsabilidade legal) — recomendado integrar REP-P de mercado",
                  ["/folha/ponto", "/importacao/ponto"], ["ponto", "marcac"]),
    "OPS-22-02": (P, "ESTENDER", "escalas e jornadas com CLT; falta troca de turno solicitada pelo colaborador", ["/folha/escalas"], ["escala"]),
    "OPS-22-03": (C, "REUTILIZAR", "ajuste justificado com aprovação de outra pessoa, sem sobrescrever a marcação original", ["/folha/ponto", "/folha/ponto/apuracao"], ["ponto"]),
    "OPS-22-04": (P, "ESTENDER", "férias e afastamentos no DP; falta pedido de férias pelo colaborador no portal", ["/folha/ferias", "/folha/afastamentos", "/folha/portal"], ["ferias", "afastamento"]),
    "OPS-23-01": (P, "ESTENDER", "SST com riscos e EPI e inspeção de facilities com foto; falta app offline do inspetor", ["/folha/sst", "/manutencao/inspecoes"], ["sst", "inspec"]),
    "OPS-23-02": (N, "CRIAR", "não existe permissão de trabalho (PT) vinculada a treinamento/NR válido", ["/sst/permiss"], ["permissao_trabalho"]),
    "OPS-23-03": (P, "ESTENDER", "CAT e exposições (eSocial); falta quase-acidente registrado pelo colaborador no celular", ["/folha/sst-registros"], ["cat", "sst"]),
    "OPS-23-04": (C, "REUTILIZAR", "ASO e dados médicos segregados (RH_SST_MEDICO)", ["/folha/sst"], ["aso", "sst"]),
    "OPS-24-01": (C, "REUTILIZAR", "biblioteca com versões, revisão segregada, publicação e retenção", ["/documentos", "/documentos/versoes"], ["documento"]),
    "OPS-24-02": (C, "REUTILIZAR", "assinatura eletrônica sequencial/paralela, ICP-Brasil A1 e verificação pública", ["/documentos/assinaturas"], ["assinatura", "envelope"]),
    "OPS-24-03": (N, "CRIAR", "não há QR no equipamento que abra o procedimento vigente com ciência", ["/documentos/qr"], ["procedimento"]),
    "OPS-24-04": (N, "CRIAR", "não há OCR; exige serviço externo ou modelo local e revisão humana", ["/documentos/ocr"], ["ocr"]),
    "OPS-25-01": (C, "REUTILIZAR", "painel executivo, indicadores com meta e painel inicial por permissão", ["/bi/executivo", "/bi/indicadores"], ["bi_"]),
    "OPS-25-02": (C, "REUTILIZAR", "catálogo de indicadores com fórmula e responsável", ["/bi/catalogo-indicadores"], ["indicador"]),
    "OPS-25-03": (C, "REUTILIZAR", "alertas gerenciais, previsões estatísticas e anomalias", ["/bi/alertas", "/bi/previsoes", "/bi/anomalias"], ["alerta", "anomalia"]),
    "OPS-25-04": (C, "REUTILIZAR", "construtor de relatórios, cubos e consultas SQL somente leitura", ["/bi/construtor", "/cubos", "/consultas-sql"], ["consulta", "cubo"]),
    "OPS-26-01": (C, "REUTILIZAR", "produtos com ficha técnica, variantes, unidades e classificação fiscal", ["/cadastros/produtos", "/cadastros/ficha-tecnica"], ["produto"]),
    "OPS-26-02": (C, "REUTILIZAR", "governança de dados mestres: duplicidades, conflitos e saneamento", ["/cadastros/governanca", "/cadastros/saneamento"], ["duplicid", "saneamento"]),
    "OPS-26-03": (C, "REUTILIZAR", "central de importações com mapeamento, validação, aprovação e reversão", ["/importacao"], ["importac", "carga"]),
    "OPS-26-04": (C, "REUTILIZAR", "coligadas, filiais, organograma versionado e mudanças organizacionais", ["/config/coligadas", "/config/filiais", "/corporativo/organograma"], ["coligada", "filial", "organograma"]),
    "OPS-27-01": (C, "REUTILIZAR", "usuários, perfis, solicitações, acessos temporários, MFA e desligamento", ["/seguranca/usuarios", "/seguranca/solicitacoes", "/seguranca/desligamentos"], ["usuario", "perfil"]),
    "OPS-27-02": (C, "REUTILIZAR", "auditoria de alterações e logs imutáveis encadeados", ["/seguranca/auditoria", "/seguranca/logs-imutaveis"], ["auditoria"]),
    "OPS-27-03": (C, "REUTILIZAR", "incidentes de segurança com contenção e encerramento", ["/seguranca/incidentes"], ["incidente"]),
    "OPS-27-04": (C, "REUTILIZAR", "perfis por recurso/ação, escopo por registro e matriz de segregação", ["/seguranca/perfis", "/seguranca/escopos", "/seguranca/sod"], ["sod", "escopo"]),
    "OPS-28-01": (C, "REUTILIZAR", "sistemas externos, credenciais, mapeamentos e identidade entre sistemas", ["/integracoes/sistemas", "/integracoes/mapeamentos", "/integracoes/identidades"], ["int_"]),
    "OPS-28-02": (C, "REUTILIZAR", "monitor de integrações, fluxos F01–F18, traces e reprocessamento", ["/integracoes/monitor", "/integracoes/fluxos", "/integracoes/traces"], ["int_evento", "outbox"]),
    "OPS-28-03": (C, "REUTILIZAR", "webhooks recebidos com HMAC e deduplicação", ["/integracoes/webhooks"], ["webhook"]),
    "OPS-28-04": (P, "ESTENDER", "importação de AFD do relógio e conectores; falta agente local para coletores/relógios/balanças", ["/importacao/conectores", "/importacao/ponto"], ["conector"]),
    "OPS-29-01": (N, "CRIAR", "o ERP é multiempresa (coligadas), não multi-tenant SaaS; não há trial nem planos", ["/saas"], ["tenant", "assinatura_saas"]),
    "OPS-29-02": (N, "CRIAR", "não há cobrança de assinatura da plataforma (PSP, tolerância, suspensão)", ["/saas"], ["tenant"]),
    "OPS-29-03": (N, "CRIAR", "não há portal do contratante", ["/saas"], ["tenant"]),
    "OPS-29-04": (P, "ESTENDER", "isolamento por coligada/filial e escopo por registro em todas as rotas; falta camada tenant acima das coligadas",
                  ["/seguranca/escopos"], ["coligada"]),
    "OPS-30-01": (C, "REUTILIZAR", "incidentes, problemas e mudanças de TI e serviços internos", ["/administracao/incidentes", "/portal/servicos"], ["itsm", "incidente"]),
    "OPS-30-02": (C, "REUTILIZAR", "versões com checklist, aprovação segregada e plano de volta; mudanças de TI", ["/administracao/versoes", "/expansao/mudanca_ti"], ["versao", "release"]),
    "OPS-30-03": (P, "ESTENDER", "dispositivos/sessões e patrimônio; falta inventário de equipamentos de TI por QR", ["/seguranca/sessoes", "/patrimonio/bens"], ["dispositivo", "bem"]),
    "OPS-30-04": (C, "REUTILIZAR", "saúde dos serviços com p95, monitor do banco e histórico de execução", ["/administracao/saude", "/administracao/banco"], ["execuc"]),
    "OPS-31-01": (P, "ESTENDER", "inspeção de facilities com foto e risco; falta app offline de ronda", ["/manutencao/inspecoes"], ["inspec"]),
    "OPS-31-02": (C, "REUTILIZAR", "planos preventivos com calendário, OS, peças e teste funcional", ["/manutencao/planos", "/manutencao/ordens"], ["plano_manut", "ordem"]),
    "OPS-31-03": (P, "ESTENDER", "transferência patrimonial com aceite da origem e do destino; falta leitura de QR da plaqueta no celular", ["/patrimonio/transferencias", "/patrimonio/inventarios"], ["patrim", "bem"]),
    "OPS-31-04": (N, "ADIAR", "não há leitura de medidores; depende de sensores — P2 só com ROI", ["/energia"], ["medidor"]),
    "OPS-32-01": (P, "ESTENDER", "inspeções contra plano com amostras; falta app do inspetor no chão", ["/qualidade/inspecoes", "/qualidade/recebimento"], ["inspec"]),
    "OPS-32-02": (C, "REUTILIZAR", "NC com bloqueio do estoque e contenção", ["/qualidade/nao-conformidades", "/qualidade/tratamento-nc"], ["nao_conform"]),
    "OPS-32-03": (C, "REUTILIZAR", "CAPA com verificação de eficácia por pessoa independente", ["/qualidade/capas", "/qualidade/eficacia-capa"], ["capa"]),
    "OPS-32-04": (P, "ESTENDER", "rastreio de lote origem/destino; falta lista de clientes afetados e recall", ["/estoque/lotes"], ["lote"]),
    "OPS-33-01": (C, "REUTILIZAR", "contratos: minuta, cláusulas, aprovação, assinatura", ["/contratos/contratos", "/contratos/assinaturas"], ["ctr_"]),
    "OPS-33-02": (C, "REUTILIZAR", "obrigações com responsável, prazo e cumprimento só com evidência", ["/contratos/obrigacoes"], ["obrigac"]),
    "OPS-33-03": (C, "REUTILIZAR", "aditivos com limite de 25% e nova versão", ["/contratos/aditivos"], ["aditivo"]),
    "OPS-33-04": (C, "REUTILIZAR", "solicitações de titulares LGPD com prazo e evidência", ["/lgpd/solicitacoes"], ["lgpd"]),
    "OPS-34-01": (C, "REUTILIZAR", "processos e alçadas, editor de fluxos e SLA em dias úteis", ["/workflow/processos", "/workflow/fluxos"], ["wkf_"]),
    "OPS-34-02": (P, "ESTENDER", "exceções autorizadas e pendências por fluxo; falta caixa única de bloqueios intersetoriais", ["/workflow/excecoes", "/integracoes/fluxos"], ["excec"]),
    "OPS-34-03": (P, "ESTENDER", "formulários dinâmicos e checklists por serviço/engenharia; falta motor único de checklist versionado por contexto",
                  ["/workflow/formularios", "/servicos/execucao"], ["formulario", "checklist"]),
    "OPS-34-04": (C, "REUTILIZAR", "motor de regras e rotinas agendadas determinísticas", ["/config/regras", "/workflow/rotinas"], ["regra"]),
    "OPS-35-01": (P, "ESTENDER", "metas e indicadores e portfólio estratégico; falta OKR com key results e check-ins", ["/controladoria/indicadores", "/expansao/iniciativa"], ["meta"]),
    "OPS-35-02": (C, "REUTILIZAR", "orçamento por cenário, propostas e remanejamentos", ["/controladoria/orcamento", "/controladoria/propostas"], ["orcamento"]),
    "OPS-35-03": (C, "REUTILIZAR", "orçado × realizado e rentabilidade", ["/contabil/orcamento", "/controladoria/rentabilidade"], ["orcamento"]),
    "OPS-35-04": (C, "REUTILIZAR", "planejamento de capacidade por competência", ["/rh/capacidade"], ["capacidade"]),
    "OPS-36-01": (P, "ESTENDER", "portal do cliente e e-commerce; falta acompanhamento por item com marcos da promessa", ["/portal-cliente", "/portais/ecommerce"], ["portal"]),
    "OPS-36-02": (P, "ESTENDER", "aceite do cliente registrado pela engenharia; falta aprovação pelo próprio cliente no portal", ["/engenharia/desenvolvimento"], ["aceite"]),
    "OPS-36-03": (N, "CRIAR", "não há agendamento de entrega pelo cliente", ["/entrega/agend"], ["janela"]),
    "OPS-36-04": (C, "REUTILIZAR", "devoluções do portal e chamados de assistência", ["/portais/devolucoes", "/servicos/portal"], ["devoluc"]),
    "OPS-37-01": (P, "ESTENDER", "chat interno com menções e conversas por contrato na engenharia; falta comentário genérico em qualquer registro",
                  ["/chat", "/engenharia"], ["chat", "conversa"]),
    "OPS-37-02": (P, "ESTENDER", "fluxos F01–F18 entregam eventos entre setores; falta aceite explícito do setor que recebe", ["/integracoes/fluxos"], ["fluxo"]),
    "OPS-37-03": (N, "CRIAR", "não há sala de incidente operacional", ["/incidente"], ["sala"]),
    "OPS-37-04": (N, "CRIAR", "não há reuniões com decisões e tarefas", ["/reuni"], ["reuniao"]),
    "OPS-38-01": (N, "CRIAR", "não há assistente de IA; exige provedor LLM, contrato e governança (somente sugere)", ["/ia"], ["ia_"]),
    "OPS-38-02": (N, "CRIAR", "não há conferência documental por IA", ["/ia"], ["ia_"]),
    "OPS-38-03": (P, "ESTENDER", "previsões estatísticas com backtest (MAPE) sem IA generativa", ["/bi/previsoes"], ["previs"]),
    "OPS-38-04": (N, "ADIAR", "propostas de automação por agente: depende de 38-01", ["/ia"], ["ia_"]),
}


def ler(nome):
    with open(INV / nome, encoding="utf-8") as f:
        return list(csv.DictReader(f))


telas, apis, tabelas = ler("telas.csv"), ler("apis.csv"), ler("tabelas.csv")


def evid_telas(termos):
    return [t for t in telas if any(t["rota"] == x or t["rota"].startswith(x + "/") or t["rota"].startswith(x) and x.endswith("_") for x in termos)
            or any(t["rota"] == x for x in termos)]


ALIAS = {"rh": "desenvolvimento", "portal-cliente": "portal-cliente", "config": "plataforma"}


def _stem(seg: str) -> str:
    seg = seg.replace("-", "").replace("_", "")
    return seg[:7] if len(seg) > 7 else seg.rstrip("s")


def evid_apis(termos):
    out, vistos = [], set()
    for x in termos:
        partes = [p for p in x.strip("/").split("/") if p]
        if not partes:
            continue
        mod = ALIAS.get(partes[0], partes[0])
        base = f"/api/{mod}"
        stem = _stem(partes[1]) if len(partes) > 1 else ""
        for a in apis:
            c = a["caminho"]
            if not c.startswith(base):
                continue
            resto = c[len(base):].replace("-", "").replace("_", "")
            if partes[0] == "expansao" and len(partes) > 1:
                ok = "{tipo}" in c  # motor genérico da Expansão atende todas as entidades
            else:
                ok = (not stem) or stem in resto
            if ok and (a["metodo"], c) not in vistos:
                vistos.add((a["metodo"], c))
                out.append(a)
    return out


def evid_tabelas(termos):
    return [t for t in tabelas if any(x in t["tabela"] for x in termos)]


def main():
    with open(RAIZ / "MATRIZ_152_CAPACIDADES_OPERACIONAIS.csv", encoding="utf-8-sig") as f:
        linhas = list(csv.DictReader(f))
    campos = list(linhas[0].keys()) + ["gap"]
    faltam = [x["id"] for x in linhas if x["id"] not in MAPA]
    assert not faltam, faltam
    for x in linhas:
        sit, dec, gap, rotas, tabs = MAPA[x["id"]]
        tl, ap, tb = evid_telas(rotas), evid_apis(rotas), evid_tabelas(tabs)
        if sit in (C, P) and not tl:
            sit = U if ap else N  # sem tela no menu: rebaixa
        x["situacao_codigo_real"] = sit
        x["decisao"] = dec
        x["gap"] = gap
        x["tela_existente"] = "; ".join(f"{t['rota']} ({t['nome']})" for t in tl[:6])
        x["api_existente"] = f"{len(ap)} rotas: " + "; ".join(f"{a['metodo']} {a['caminho']}" for a in ap[:5]) if ap else ""
        x["tabela_existente"] = "; ".join(t["tabela"] for t in tb[:8])
        arquivos = sorted({a["arquivo_linha"].split(":")[0] for a in ap} | {t["arquivo"] for t in tb[:8]})
        x["evidencia"] = "; ".join(arquivos[:6])
        x["teste_de_aceite"] = x.get("teste_de_aceite") or ""
    destino = RAIZ / "docs" / "v7" / "MATRIZ_152_PREENCHIDA.csv"
    with open(destino, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(linhas)
    from collections import Counter
    print(destino.name, Counter(x["situacao_codigo_real"] for x in linhas))
    print("decisões", Counter(x["decisao"] for x in linhas))
    print("P0", Counter(x["situacao_codigo_real"] for x in linhas if x["prioridade"] == "P0"))


if __name__ == "__main__":
    main()
