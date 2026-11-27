# Execução do pacote C2 (serviços, assistência técnica, promessas e pós-venda)

Branch `v10-c2`. Commits: `163dd39` (inteligência/portal), `10b7afc` (serviços; inclui também o backend de ECO/benefício, ver nota),
`0947d70` (telas, campo offline, ajustes de gestão e docs).
Nota: o backend de V10-PROD-04/PROJ-06 (`expansao/v10_gestao.py` e as 3 pequenas ligações em `definicoes_gestao.py`) entrou no commit `10b7afc` por um `git add` amplo; as correções e os testes dele estão em `0947d70`.

| id | situação | o que mudou | arquivos | testes | commit |
|---|---|---|---|---|---|
| AUT-010 | FEITO | Rotina diária `detectar_riscos` com sinal "vence em 3 dias" e aviso ao executor e ao comercial do dossiê | `inteligencia/compromissos.py`, `inteligencia/prazos.py`, `agendador.py` | `test_v10_C2_inteligencia.py` (aut010 x2) | 163dd39 |
| AUT-011 | FEITO | Motivo do chamado (catálogo), busca por série (cliente/produto/NF/garantia) e sugestões de solução; tela no chamado | `servicos/v10.py`, `servicos/router.py`, `servicos/models.py`, `servicos_v10.tsx` | `test_v10_C2_servicos.py::test_aut011...` | 10b7afc, 0947d70 |
| AUT-012 | FEITO | `GET /ordens/{id}/sugestoes-agenda` roda a validação de visita em todos os técnicos ativos; ordena por habilidade, região e data; flag de ambiente apto vem da pré-visita (a leitura do ambiente da Engenharia não foi ligada) | `servicos/v10_os.py`, `servicos/router.py` | `test_aut012...` | 10b7afc |
| AUT-013 | FEITO | Reserva do kit no núcleo de reservas do estoque (OS de garantia/orçamento reserva sozinha; endpoint manual), requisição de compra para a falta, consumo consome a reserva, cancelamento libera | `servicos/v10_os.py`, `servicos/service.py` | `test_aut013...` | 10b7afc |
| AUT-014 | PARCIAL | Rascunho do relatório a partir de checklist, medições, peças e fotos, com revisão versionada e PDF; voz com adaptador simulado. Falta o provedor de fala | `servicos/v10_os.py`, `servicos/router.py` | `test_aut014...` | 10b7afc |
| V10-SER-01 | FEITO | Reincidência na abertura (mesma série ou produto+cliente em 90 dias), vínculo ao chamado anterior e histórico na triagem | `servicos/v10.py`, `servicos/service.py` | `test_ser01...` | 10b7afc |
| V10-SER-02 | FEITO | Pré-visita versionada que bloqueia o agendamento quando o serviço exige; agenda sugerida | `servicos/v10_os.py`, `servicos/models.py` | `test_ser02...` | 10b7afc |
| V10-SER-03 | PARCIAL | Fila local em IndexedDB, reenvio idempotente por chave, service worker só da tela de campo, relatório PDF. Ações offline cobertas: entrada, saída, pausa, retomada e consumo (a fila da tela enfileira a entrada; as demais usam a API). Sem teste automatizado do frontend | `filaOffline.ts`, `public/sw-campo.js`, `servicos_campo.tsx`, `servicos/v10_os.py` | `test_ser03...` | 10b7afc, 0947d70 |
| V10-SER-04 | FEITO | Local do técnico, retirada do kit, consumo do kit, conciliação reservado/retirado/consumido/devolvido e peça substituta com motivo. O aceite recusa kit com saldo (regra nova pedida pelo item) | `servicos/v10_os.py`, `servicos/service.py` | `test_ser04...` x2 | 10b7afc |
| V10-SER-05 | PARCIAL | Indicador de reincidência e reabertura, pesquisa de satisfação no aceite com alerta de nota baixa. NC/CAPA na repetição ficou fora (F11/F29 estão no v10-b); a ordenação do alerta por criticidade e recorrência não foi feita | `servicos/v10.py`, `servicos/v10_os.py` | `test_ser05...`, `test_ser04..._pesquisa` | 10b7afc |
| F03 | FEITO | Reação interna a `technical_revision_released` abre tarefa para Serviços e Logística (idempotente por evento), com aviso e tela de conclusão | `servicos/reacoes.py`, `servicos/v10_os.py` | `test_f03...` | 10b7afc |
| V10-PROD-04 | FEITO | Impactos da ECO calculados (pedidos abertos, OPs abertas, saldo) quando não digitados; publicar cria ficha nova versão em rascunho e avisa Produção e Compras | `expansao/v10_gestao.py`, `expansao/definicoes_gestao.py` | `test_v10_C2_gestao.py::test_prod04...` | 10b7afc, 0947d70 |
| V10-PROJ-06 | FEITO | Benefício com `indicador_codigo` e `data_medicao`; ao medir, o realizado vem do indicador do BI | `expansao/v10_gestao.py`, `expansao/definicoes_gestao.py` | `test_proj06...` x2 | 10b7afc, 0947d70 |
| V10-COM-04 | FEITO | Rotina `recalcular_promessas` guarda versões e abre risco de suprimento quando a estimativa passa da promessa | `inteligencia/prazos.py`, `inteligencia/promessa.py`, `inteligencia/models.py` | `test_com04...` x2 | 163dd39 |
| V10-COM-06 | FEITO | Aviso de mudança de prazo ao cliente com motivo, marcos por item no portal e ciência/concordância; e-mail só registrado como canal | `inteligencia/prazos.py`, `portal_cliente/router.py`, `portal_cliente.tsx`, `inteligencia.tsx` | `test_com06...` | 163dd39, 0947d70 |

Contratação externa pendente: provedor de fala (relatório por voz), servidor de e-mail/WhatsApp para o aviso real de prazo e a pesquisa de satisfação, serviço de distância/rotas para o deslocamento.

## Conferência na integração GPT (2026-11-16)

A tabela anterior é o relato de origem e estava desatualizada em três pontos:

- AUT-012: os quatro arquivos pendentes foram aplicados na `claude-2`, preservando o worktree de origem. A sugestão de agenda agora cruza pré-visita e aptidão dos ambientes da Engenharia, na mesma empresa e cliente, permitindo selecionar contrato/ambiente. Os 13 testes de serviços passaram.
- V10-SER-03: o código já commitado enfileira entrada, saída, pausa, retomada e consumo pela mesma função da tela. A API testa reenvio idempotente. Não há teste de navegador para IndexedDB/service worker de Serviços: a validação de uso offline no aparelho continua pendente (PARCIAL quanto à verificação completa).
- V10-SER-05: a pontuação e a ordenação por criticidade/recorrência já estavam implementadas e o teste correspondente passou. Não se afirma que uma NC/CAPA seja aberta automaticamente pela reincidência; esse trecho continua fora do pacote.
- V10-PROD-04: na integração B/C2/C3, os três efeitos reaproveitam uma única nova versão de ficha. Alteração estruturada de componentes ativa a nova versão; sem essa estrutura, permanece rascunho. O aviso de C2 informa o estado efetivo.

O diff dos quatro arquivos foi incorporado à entrega integrada; nada foi descartado no worktree `v10-c2`. Dependências externas permanecem como descritas acima.
