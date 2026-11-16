# Execução do pacote B2 (projetos e engenharia)

| id | situação | o que mudou | arquivos | testes | commit |
|---|---|---|---|---|---|
| AUT-032 | FEITO | Janelas livres (data, hora, conferente) nos dias regulares, com seleção na solicitação; dia fora do padrão segue exigindo exceção | engenharia/visitas.py, router.py, frontend engenharia.tsx | test_v10_B2_engenharia.py (2) | 078fbbc, c5b671f |
| AUT-033 | FEITO | Fila local IndexedDB, envio idempotente, 409 por versão, medida por parede/vão, foto ligada à medida, e agora service worker só da rota /engenharia/visitas/ (casco do app em cache versionado, sem API), instantâneo da visita e do /auth/me preso ao login, indicador sem sinal / sincronizando / sincronizado com envio automático | engenharia/offline.py, models.py, visitas.py, router.py, frontend offline_visitas.ts, offline_sw.ts, public/sw-visitas.js, engenharia_operacao.tsx, auth.tsx, api.ts (sair), nginx.conf, vite.config.ts | test_v10_B2_engenharia.py (1); frontend/tests/offline_visitas.test.mjs (5, `node --test tests/offline_visitas.test.mjs`) | ver git log |
| AUT-034 | FEITO | Nova revisão após liberação lista OPs/OCs/reservas, abre pendência PRODUCAO/COMPRAS, avisa o consultor, mostra impacto nas diferenças | engenharia/impacto.py, tecnico.py, tecnico_router.py, frontend engenharia_tecnico.tsx | test_v10_B2_engenharia.py (2) | 078fbbc, c5b671f |
| AUT-035 | FEITO | Atividade com documento de origem; OC reprogramada desloca atividade (estimativa) e compromisso; OS/revisão/entrega avisam o gerente | projetos/reacoes.py, inteligencia/reacoes.py, models.py, schemas.py, frontend projetos.tsx | test_v10_B2_projetos.py (2) | dd32985, c5b671f |
| V10-PROJ-04 | FEITO | Atraso (conclusão ou replanejamento) empurra sucessoras em cascata pela dependência e defasagem, sem tocar a linha de base; aviso ao gerente por replanejamento | projetos/service.py | test_v10_B2_projetos.py (3) | dd32985 |
| V10-PROJ-05 | FEITO | Tabela prj_entrega_ressalvas; aceite com ressalva gera chamado no pós-venda; ressalva sem destino bloqueia o encerramento; tela | projetos/models.py, schemas.py, governanca.py, router.py, frontend projetos.tsx | test_v10_B2_projetos.py (2) | dd32985, c5b671f |

Observação: o agente anterior já tinha o rascunho de AUT-032, AUT-034 e AUT-035 sem commit; foi aproveitado e validado.


## AUT-033 — teste manual do service worker (sem sinal)
1. Build (`npm run build` + servir pelo nginx da imagem, ou `npm run dev`) e entrar no sistema com rede.
2. Abrir uma visita (`/engenharia/visitas/<id>`): o DevTools (Application > Service Workers) mostra `sw-visitas.js` com escopo `/engenharia/visitas/`; em Cache Storage aparece `erp-visitas-shell-v1` com index.html e /assets/.
3. Ligar "Offline" no DevTools e recarregar a página: o app abre, a visita aparece (instantâneo do próprio login) e o indicador mostra "Sem sinal".
4. Guardar medidas: o indicador mostra "— N medida(s) no aparelho". Desligar o Offline: passa a "Sincronizando" e, enviado, "Sincronizado".
5. Conferir que nenhuma resposta de /api/ está em Cache Storage; sair do sistema apaga os instantâneos (`erp_offline:*` no localStorage). Trocar de usuário no mesmo aparelho não mostra a visita do anterior.
6. Nova versão do casco: trocar `VERSAO` em `public/sw-visitas.js`; no activate os caches `erp-visitas-shell-*` antigos são apagados.

Limites: só a rota da visita abre sem rede (a lista "Minhas visitas" e outras telas não); a visita só abre offline se já foi aberta com rede por aquele usuário. Em produção o `Service-Worker-Allowed` vem do nginx; atrás de outro proxy é preciso repassar o cabeçalho.
