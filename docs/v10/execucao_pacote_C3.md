# V10 — execução do pacote C3 (marketing, showroom, inovação e expansão)

Branch `v10-c3`. Testes: `backend/tests/test_v10_C3_inovacao.py` (6) e `backend/tests/test_v10_C3_showroom.py` (10); regressão `test_expansao.py` (7). Total 23 verdes. Frontend: `npx tsc --noEmit -p .` sem erros.

Commits: `908a12b` (inovação) e `4f9144d` (showroom, PLM e campanha); este registro vai no commit seguinte.

| id | situação | o que mudou | arquivos | testes | commit |
|---|---|---|---|---|---|
| AUT-037 | FEITO | Rotina `lembrete_visitas` avisa consultor e responsável 2 h antes (uma vez por horário, controlada pela chave do aviso); ação Reagendar valida interdição e sobreposição e cancela o aviso antigo; rota de agenda por consultor/dia com visitante mascarado para quem não atende | `expansao/c3.py`, `c3_rotas.py`, `definicoes_comercial.py`, `agendador.py` (bloco C3), `expansaoV10.tsx` | `test_aut037_*` (2) | 4f9144d |
| AUT-038 | FEITO | `GET /peca_showroom/{id}/vitrine` (produto, variantes, preço vigente indicativo, ATP por local, amostras, sem custo/margem) e `GET /{tipo}/{id}/qr` (SVG) para peça, amostra e protótipo; botões na ficha | `c3.py`, `c3_rotas.py`, `expansaoV10.tsx` | `test_aut038_*` | 4f9144d |
| AUT-039 | FEITO (assinatura: PARCIAL) | QR e tela de custódia da amostra; termo versionado no módulo Documentos gerado ao emprestar e a cada prorrogação; aviso D-2 e D+1 na rotina `amostras_atrasadas`. O termo é documento interno, sem assinatura eletrônica | `c3.py`, `definicoes_comercial.py`, `c3_rotas.py` | `test_aut039_*` | 4f9144d |
| AUT-040 | FEITO | Funil real da campanha (lead > oportunidade > venda) e margem só com permissão da métrica de margem do BI; `preencher` grava numerador/denominador na análise. Declara `crm_leads.campanha_id`/`evento_id` (iguais às do pacote C) | `c3.py`, `c3_rotas.py`, `comercial/models.py`, `expansaoV10.tsx` | `test_aut040_*` | 4f9144d |
| AUT-041 | FEITO | Ideia com hipótese, esforço, custo e evidência; selecionar cria experimento PLANEJADO ligado (idempotente) | `definicoes_gestao.py`, `c3.py` | `test_aut041_*` | 908a12b |
| AUT-042 | FEITO | Alteração do ECO com componente estruturado; ação Calcular impacto (OPs abertas da ficha vigente, saldo, OCs abertas, custo); publicar cria nova versão da ficha técnica (anterior preservada, OPs mantêm `ficha_id`). ECO sem componente estruturado segue como antes | `definicoes_gestao.py`, `c3.py`, `expansaoV10.tsx` | `test_aut042_*` | 4f9144d |
| AUT-043 | FEITO | Protótipo com responsável técnico, grade de materiais (produto e lote) e QR; aprovação só pelo responsável técnico e nunca pelo autor. Muda o teste antigo do protótipo (nomeia o responsável técnico) | `definicoes_gestao.py`, `c3.py`, `tests/test_expansao.py` | `test_aut043_*` (2) | 4f9144d |
| AUT-044 | FEITO | Critério de parada e envolve pessoas com avaliação de risco/LGPD antes de executar | `definicoes_gestao.py` | `test_aut044_*` | 908a12b |
| AUT-045 | FEITO | Validar piloto abre iniciativa, benefício e mudança interna ligados, com dono operacional; ação Aceitar a transição exigida antes de vigente | `definicoes_gestao.py`, `c3.py` | `test_aut045_*` | 908a12b |
| V10-MKT-04 | FEITO | Avaria ou extravio abre NC (uma vez por amostra) e, no extravio com produto e local, ajuste de inventário em aprovação; amostra extraviada fica baixada | `c3.py`, `definicoes_comercial.py` | `test_v10_mkt04_*` (2) | 4f9144d |
| V10-MKT-05 | FEITO | Validar piloto exige métrica com baseline e resultado e cria a implantação ligada; piloto com dados reais exige autorização do dono dos dados | `definicoes_gestao.py`, `c3.py` | `test_v10_mkt05_*` | 908a12b |
| V10-BI-04 | FEITO | Melhoria com `indicador_codigo` do catálogo do BI: medição antes/depois (`GET /melhoria/{id}/medicao`) e resultado lido do BI ao verificar; sem medição não encerra | `definicoes_gestao.py`, `c3.py`, `c3_rotas.py` | `test_v10_bi04_*` | 908a12b |
| F10 | FEITO | Piloto só é autorizado com matriz de riscos preenchida (cada risco com mitigação) | `definicoes_gestao.py` | `test_f10_*`; `test_expansao.py` ajustado | 908a12b |

## Arquivos compartilhados tocados
`backend/app/agendador.py` (função e entrada `lembrete_visitas`, blocos `claude-2 — V10 pacote C3`), `frontend/src/styles.css` (bloco `.qr-impressao` no fim), `backend/app/modules/comercial/models.py` (duas colunas do Lead, idênticas às do v10-c), `frontend/src/pages/expansao.tsx` (import e uma linha). `main.py`, `navegacao.ts`, `App.tsx` e `recursos.py` não foram tocados.

## Depende de contratação externa
Nada. Termo de empréstimo sem assinatura eletrônica de terceiros (hoje é documento interno versionado).
