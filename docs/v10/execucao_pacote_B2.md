# Execução do pacote B2 (projetos e engenharia)

| id | situação | o que mudou | arquivos | testes | commit |
|---|---|---|---|---|---|
| AUT-032 | FEITO | Janelas livres (data, hora, conferente) nos dias regulares, com seleção na solicitação; dia fora do padrão segue exigindo exceção | engenharia/visitas.py, router.py, frontend engenharia.tsx | test_v10_B2_engenharia.py (2) | 078fbbc, c5b671f |
| AUT-033 | PARCIAL | Fila local IndexedDB, envio idempotente por chave de envio e por chave da medida, 409 por versão, medida por parede/vão, foto ligada à medida. Falta service worker para abrir o app inteiro sem sinal | engenharia/offline.py, models.py, visitas.py, router.py, frontend offline_visitas.ts, engenharia_operacao.tsx | test_v10_B2_engenharia.py (1) | c5b671f |
| AUT-034 | FEITO | Nova revisão após liberação lista OPs/OCs/reservas, abre pendência PRODUCAO/COMPRAS, avisa o consultor, mostra impacto nas diferenças | engenharia/impacto.py, tecnico.py, tecnico_router.py, frontend engenharia_tecnico.tsx | test_v10_B2_engenharia.py (2) | 078fbbc, c5b671f |
| AUT-035 | FEITO | Atividade com documento de origem; OC reprogramada desloca atividade (estimativa) e compromisso; OS/revisão/entrega avisam o gerente | projetos/reacoes.py, inteligencia/reacoes.py, models.py, schemas.py, frontend projetos.tsx | test_v10_B2_projetos.py (2) | dd32985, c5b671f |
| V10-PROJ-04 | FEITO | Atraso (conclusão ou replanejamento) empurra sucessoras em cascata pela dependência e defasagem, sem tocar a linha de base; aviso ao gerente por replanejamento | projetos/service.py | test_v10_B2_projetos.py (3) | dd32985 |
| V10-PROJ-05 | FEITO | Tabela prj_entrega_ressalvas; aceite com ressalva gera chamado no pós-venda; ressalva sem destino bloqueia o encerramento; tela | projetos/models.py, schemas.py, governanca.py, router.py, frontend projetos.tsx | test_v10_B2_projetos.py (2) | dd32985, c5b671f |

Observação: o agente anterior já tinha o rascunho de AUT-032, AUT-034 e AUT-035 sem commit; foi aproveitado e validado.
