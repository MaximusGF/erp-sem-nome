# Passagem de trabalho: integrar e testar a evolução V10 (para o GPT continuar)

Escrito em 2026-11-16. Quem executa: o GPT, no repositório `C:\Users\admin\Downloads\totvs-eng-revers`.
Objetivo: juntar os 11 branches `v10-*` na `claude-2`, resolver os conflitos conhecidos, rodar a suíte completa de
testes e entregar um único commit de integração com o hash para o Claude 1. **Não é para escrever funcionalidade nova**,
só integrar, corrigir o que quebrar na integração e terminar os itens abertos da seção 5.

## 1. Regras (não negociáveis)

- Nunca fazer merge na `main`. Só a branch `claude-2` (worktree `.worktrees\claude-2`) recebe a integração.
- Sem Docker. Não mexer nas pastas do Claude 1 além do que os branches já tocam, e só em blocos marcados
  `claude-2 — V10 pacote X`.
- Nada externo: sem SEFAZ, banco, WhatsApp, e-mail real, REP. NF-e só em modo SIMULADO. Não mexer em certificados.
- Não rodar migração destrutiva. Coluna nova em tabela existente basta declarar no modelo (`tools/sincronizar_esquema.py`
  cria sozinho); não edite esse arquivo.
- Python do projeto: `C:\Users\admin\Downloads\totvs-eng-revers\backend\.venv\Scripts\python.exe`. Testes, de dentro de
  `backend\` do worktree: `PYTHONIOENCODING=utf-8 <PY> -m pytest -q -p no:cacheprovider <arquivos>`.
- Frontend: `npx tsc --noEmit -p .` em `frontend\`. Se faltar `node_modules`, criar junção:
  `cmd /c mklink /J node_modules C:\Users\admin\Downloads\totvs-eng-revers\.worktrees\redesign\frontend\node_modules`
  (a junção não pode ser commitada).
- Commits terminam com a linha `Co-Authored-By: <modelo que fez o commit> <noreply@anthropic.com>` só se for o Claude;
  o GPT usa a própria assinatura.
- O Headroom foi removido. Não use proxy nenhum.

## 2. Estado de cada branch (worktrees em `.worktrees\v10-*`)

Base comum: commit `5b587a7` (auditoria em `docs/v10/` e motor de reações `integracoes/reacoes.py`).

| Branch | Área | Último commit | Situação |
|---|---|---|---|
| v10-a | Estoque e compras | 17d849b | Fechado, 84 testes verdes |
| v10-a2 | Logística e patrimônio | 5eb1d8e | Fechado |
| v10-b | Produção, qualidade, manutenção | 9849ba1 | Fechado, 84 testes verdes |
| v10-b2 | Projetos e engenharia (+ visita sem sinal) | 4dc63ac | Fechado |
| v10-c | CRM, orçamento, formalização | 72b83f1 | Fechado, 62 testes verdes |
| v10-c2 | Serviços e pós-venda | 81572af | **4 arquivos sem commit** (ver seção 5) |
| v10-c3 | Marketing, showroom, expansão | 635cde3 | Fechado, 23 testes verdes |
| v10-d | Meu espaço | bb45a8c | Fechado, 61 testes verdes |
| v10-d2 | Folha, RH, ponto | 857d5a7 | 6 itens parciais e 1 não feito (seção 5) |
| v10-e | Plataforma, documentos, BI | d11748e | Fechado, 93 testes verdes |
| v10-e2 | Financeiro, contábil, fiscal | 2a9a4eb | **Sem relatório final nem `docs/v10/execucao_pacote_E2.md`**: conferir os itens |

A tabela de itens de cada pacote está em `docs/v10/execucao_pacote_<X>.md` dentro de cada worktree. A lista de
referência de todas as lacunas está em `docs/v10/auditoria_*.csv` (na claude-2).

## 3. Ordem de integração

Fazer na `claude-2` (worktree `.worktrees\claude-2`), um merge por vez, rodando os testes do pacote logo após cada um:

1. `git merge v10-a` → 2. `v10-a2` → 3. `v10-b` → 4. `v10-b2` → 5. `v10-c` → 6. `v10-c3` → 7. `v10-c2` →
8. `v10-d` → 9. `v10-d2` → 10. `v10-e` → 11. `v10-e2`.

Os últimos (d, d2, e, e2) por último porque têm os conflitos de verdade. Antes de começar: `git status` limpo e
`git log --oneline -1` mostrando `5b587a7` ou mais novo.

## 4. Conflitos conhecidos e como resolver

- **Arquivos compartilhados** (`backend/app/main.py`, `agendador.py`, `frontend/src/App.tsx`, `navegacao.ts`,
  `styles.css`, `seguranca/recursos.py`): cada branch só acrescentou blocos marcados. Resolver mantendo **todos** os
  blocos, na ordem alfabética do pacote. Nunca descartar um lado.
- **Caixa única de pendências em duplicidade** (`GET /api/workflow/caixa`): o v10-d e o v10-e implementaram a mesma rota
  e colunas parecidas. Unir numa só: provedores do v10-d (ponto, PDI, chamados, políticas, NC, workflow com
  `versao_documento` e 409) **mais** os do v10-e (pendências avulsas, formalização, engenharia). Um teste de cada
  lado deve continuar passando.
- **Notificações** (`wkf_notificacoes`, `wkf_preferencias_notificacao`): v10-d e v10-e acrescentaram colunas
  (`severidade`, `origem_tipo`, `origem_id`, `resolvida_em`) e a tabela de preferências. Ficar com uma única definição
  de cada coluna/tabela e os serviços `notificar`, `resolver_avisos`, `abrir` e `agrupadas` funcionando juntos.
- **Colunas de lead** `campanha_id` e `evento_id`: iguais em v10-c e v10-c3; manter uma cópia.
- **`expansao/motor.py`**: v10-c e v10-c2/v10-c3 tocam o motor; manter as chamadas a `processar_agora`.
- **Testes antigos ajustados de propósito:** `test_expansao.py` (protótipo só aprovado pelo responsável técnico nomeado,
  nunca pelo autor) e `test_compras_p2p.py` (período do painel). Não reverter.
- **Mudanças de comportamento intencionais** (listar nas notas de versão): pedido de férias exige `substituto_id`
  (422 sem ele); `aceitar_os` recusa quando o kit do técnico ainda tem saldo; replanejar atividade empurra as
  sucessoras em vez de dar erro de dependência; orçamento ignora o `preco_tabela` enviado e revalida a alçada ao
  aceitar e converter; título em disputa não cobra juros e multa; publicar documento é recusado com envelope em
  assinatura; ciência de política exige visualizar antes.
- **CRLF:** alguns arquivos de v10-a estão com CRLF; o git normaliza para LF. Não commitar mudança só de fim de linha.

## 5. Itens ainda abertos (fazer no fim, depois da integração)

- **v10-c2** (serviços): commitar ou descartar os 4 arquivos pendentes (`servicos/router.py`, `servicos/v10_os.py`,
  `tests/test_v10_C2_servicos.py`, `frontend/src/pages/servicos_v10.tsx`). Eram o trabalho de V10-SER-03
  (fila offline de saída, pausa, retomada e consumo), V10-SER-05 (ordenar alerta por criticidade e recorrência) e
  AUT-012 (ambiente apto lido da engenharia). Se os testes do item passarem, commitar; se não, desfazer com
  `git checkout -- <arquivo>` e anotar.
- **v10-d2** (folha): parciais MEU-T06 (aviso ao gestor no fluxo de férias), V10-MEU-07 (informe de rendimentos),
  MEU-T12 (textos e MFA), AUT-065 (apontamento de SST), V10-PES-05 (visita de medição) e V10-PES-04; mais 1 item não feito
  (ver o `execucao_pacote_D2.md` do worktree). Voz, MFA real e REP-P dependem de contratação: deixar como estão
  (adaptador simulado).
- **v10-e2** (financeiro): conferir `git log 5b587a7..v10-e2` contra `docs/v10/pacote_E2_financeiro_contabil.csv`
  (14 itens: AUT-047, 048, 055, 056, 059, 060, 075, 078, 082, 085, V10-FIN-05, V10-CONT-03, V10-FISC-02, V10-TI-04).
  Escrever `docs/v10/execucao_pacote_E2.md` com o que está feito. Os itens AUT-046, AUT-053 e V10-FIN-04 já estão no v10-e.
- **Parciais aceitos que dependem de terceiros** (não fazer): voz, e-mail/WhatsApp, rotas/distância, OCR, REP-P, MFA.

## 6. Verificação final antes de entregar

1. `git status` limpo na `claude-2`; sem `node_modules` commitado.
2. Suíte completa: `PYTHONIOENCODING=utf-8 <PY> -m pytest -q -p no:cacheprovider` em `backend\` (leva uns 15 a 25
   minutos). Corrigir só o que quebrar por causa da integração. Falhas anteriores já conhecidas: nenhuma.
3. `npx tsc --noEmit -p .` em `frontend\` sem erros.
4. Subir o backend numa cópia do banco (nunca no banco do usuário) e conferir `GET /api/health`, `GET /api/workflow/caixa`
   e `GET /api/integracoes/reacoes`.
5. Commit de integração (mensagem em português, listando os 11 branches) e passar o hash ao usuário para o Claude 1.

## 7. Entregáveis de documentação já prontos (não refazer)

- `docs/entrega/guia-dos-fluxos.md` (guia dos 16 fluxos para os usuários) e demais manuais em `docs/entrega/`.
- Documento de visão e documento de escopo para a diretoria estão no Claude Docs (links com o usuário).
- Auditoria e matrizes em `docs/v10/`.

## 8. Texto para colar no GPT

> Você vai continuar um trabalho de integração no repositório `C:\Users\admin\Downloads\totvs-eng-revers`. Leia
> primeiro `docs/v10/PASSAGEM_PARA_GPT.md` (na branch `claude-2`, worktree `.worktrees\claude-2`) e siga-o à
> risca: regras da seção 1, ordem de merge da seção 3, conflitos da seção 4, itens abertos da seção 5 e verificação da
> seção 6. Não escreva funcionalidade nova e não faça merge na `main`. Trabalhe um passo por vez, rode os testes
> do pacote depois de cada merge e me diga o hash do commit final. O Headroom foi removido; não use proxy.
