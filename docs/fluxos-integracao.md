# Fluxos de integração F01–F18 (IJP One v6)

Os 18 fluxos principais da v6 ligam setores por **eventos de domínio** publicados no ponto de origem, na mesma
transação do comando, pelo outbox existente (`int_eventos_saida`) via `integracoes/dominio.py`:

- envelope com `event_id`, tipo, agregado e versão do agregado, `correlation_id`, `causation_id`, ator e dados;
- idempotente pela chave `agregado:id:vN` — repetir o comando não duplica o evento;
- nenhum fluxo altera dado de outro setor sozinho: o receptor decide o que fazer com o evento;
- nada é transmitido para fora do ERP (o outbox só é entregue a sistemas cadastrados e autorizados).

Catálogo, ganchos e monitor: `backend/app/modules/integracoes/fluxos.py`. Tela: **Integrações → Fluxos de
integração F01–F18** (`/integracoes/fluxos`, permissão `INT_MONITOR`), com totais por evento, pendentes de
entrega e amostra dos últimos eventos.

| Fluxo | Emissor → receptor | Eventos | Invariante garantida no código |
|---|---|---|---|
| F01 Competências para projetos | Projetos → RH | `project_skill_requirement`, `competency_validated`, `skill_requirement_fulfilled` | Curso concluído não concede proficiência sem avaliação válida |
| F02 Engenharia por ambiente | Comercial → Engenharia | `project_case_opened`, `technical_deliverable_approved` | Versão alterada após liberação exige nova verificação (hash da revisão) |
| F03 Liberação para entrega/instalação | Engenharia → Serviços | `technical_revision_released`, `technical_deliverable_accepted` | OS em campo não conclui com NC crítica aberta do cliente (`nc_critica_aberta`) |
| F04 NC e CAPA | Qualidade → setor causador | `nonconformity_detected`, `capa_effective` | Ação executada não é eficácia; bloqueio só sai com eficácia verificada |
| F05 Desenvolvimento de fornecedor | Compras → Qualidade/Logística | `supplier_qualification_requested`, `supplier_approved`, `scorecard_published`, `supplier_blocked`, `supplier_exception_granted` | Bloqueado não entra em RFQ/OC/contrato/nota sem **exceção** aprovada por outra pessoa, com validade (≤ 90 dias) e limite de usos (1 a 10) |
| F06 Campanha para arquitetos | Marketing → CRM/Showroom | `campaign_published`, `qualified_lead_created` | Lead só segue ao CRM com consentimento para a finalidade |
| F07 Atendimento consultivo | Showroom → Comercial | `showroom_visit_registered`, `sample_returned`, `sample_overdue` | Amostra sempre com responsável; no máximo duas prorrogações; rotina diária `amostras_atrasadas` |
| F08 Mudança de engenharia PLM | PLM → Qualidade/Estoque | `engineering_change_requested`, `engineering_change_published` | Publicação gera nova versão com vigência; pedidos liberados mantêm a anterior |
| F09 PMO | PMO → área solicitante | `initiative_approved`, `staffing_requirement_published` | Projeto concluído não é benefício realizado |
| F10 Inovação | Inovação → PMO/PLM/Operação | `innovation_experiment_requested`, `pilot_validated` | Piloto com cliente exige consentimento, risco avaliado e rollback |
| F11 Chamado até correção | Pós-venda → Serviços/Qualidade | `service_case_opened`, `service_work_completed`, `service_accepted` | Técnico conclui a execução; o pós-venda confirma o fechamento |
| F12 Inventário | Estoque → Controladoria | `stock_count_started`, `stock_adjustment_requested` | A mesma contagem não gera dois ajustes |
| F13 Previsão de entrega | Compras → Projetos/Logística/Comercial | `supplier_eta_changed` | Atraso do fornecedor não muda sozinho o prazo prometido ao cliente |
| F14 Manutenção do showroom | Facilities → Showroom/SST | `maintenance_required` | Local com solicitação de impacto PARADO em aberto não é agendado |
| F15 Mudança de TI | TI → Segurança/BPM | `it_change_requested`, `change_deployed` | Sem backup validado e autorização de outra pessoa não há publicação |
| F16 Contrato e obrigações | Jurídico → Operação/Projetos | `contract_activated` | Aditivo não reescreve obrigação já cumprida |
| F17 Saneamento cadastral | Dados mestres → Integrações | `master_data_change_approved` | Nunca unificar só pelo nome (ver abaixo) |
| F18 Aprendizado de resultados | BI/BPM → todos | `kpi_deviation_detected`, `process_improved`, `improvement_requested` | KPI nasce de evento de domínio, no primeiro disparo do alerta |

## Saneamento cadastral multissistema (F17)

`backend/app/modules/cadastros/saneamento.py`, tela **Cadastros → Saneamento cadastral** (`/cadastros/saneamento`,
permissão `CAD_PARCEIROS`). Toda proposta é decidida por **outra pessoa**, com parecer, e guarda o estado anterior.

| Tipo | Regra |
|---|---|
| `VINCULO_EXTERNO` | O CPF/CNPJ do registro externo precisa ser igual ao do parceiro; aprovado, grava a referência externa (`int_referencias`) |
| `INATIVAR_DUPLICADO` | Mesma raiz de CNPJ (8 dígitos) **e** e-mail ou telefone iguais; o duplicado é inativado, nada é apagado |
| `ALTERACAO` | Só nome, e-mail, telefone e endereço; documento e chaves seguem processo próprio; valores anteriores ficam na proposta |

## Exceção para fornecedor bloqueado (F05)

Na ficha do ciclo do fornecedor (Compras → Desenvolvimento de fornecedores), quando o estado é BLOQUEADO aparece
a seção de exceções: quem tem `CMP_DESENV_FORNECEDOR/avaliar` pede (motivo com 20+ caracteres, validade e usos);
quem tem `bloquear` — e não é o solicitante — aprova ou recusa. Cada documento de compra validado consome um uso.

## Testes

`backend/tests/test_fluxos_v6.py`: catálogo com os 18 fluxos, NC crítica bloqueando o encerramento (F03), local
interditado (F14), fornecedor bloqueado só com exceção e esgotamento de usos (F05), saneamento nunca pelo nome (F17).
Roteiro manual: fase 12.I de [roteiro-teste-manual.md](entrega/roteiro-teste-manual.md).

## V10

Pacote E (F27): tela "Incidentes de integração" (`/integracoes/incidentes`, permissão `INT_MONITOR`). Timeout nasce INDETERMINADO: é preciso "Consultar destino" antes de reprocessar ou fechar; se o destino já recebeu, o reenvio é bloqueado. A consulta é simulada até haver conector real (`incidentes.registrar_consultor`).
