# Qualidade — tratamento da não conformidade e eficácia da CAPA (v6 IJPX-007/008, WF-06)

Estende o módulo de Qualidade sem mudar as telas originais: `backend/app/modules/qualidade/tratamento.py`
(rotas `/api/qualidade/nao-conformidades/{id}/tratamento/*` e `/api/qualidade/capas/{id}/verificacoes`), telas
**Tratamento da NC** e **Eficácia da CAPA** no menu Qualidade.

| Fase | Comando | Guarda |
|---|---|---|
| — → Registrada | registrar | NC aberta com evidência; itens afetados (produto/lote/série ou atividade); publica `nonconformity_detected` para Compras (fornecedor), Estoque (lote) e Serviços (cliente/serviço) |
| Registrada → Contida | conter | ações de contenção com responsável e prazo; bloqueia **só os lotes afetados** e só se a gravidade for média, alta ou crítica |
| Contida → Em investigação | investigar | ao menos uma hipótese com método (5 porquês, Ishikawa, PDCA, A3, 8D, FMEA, análise de dados) e prova; a NC passa a "em análise" |
| Em investigação → Em correção | aprovar plano | causa confirmada, CAPA da NC com ações (responsável e prazo); a CAPA entra em execução |
| Em correção → Aguardando eficácia | concluir ações | todas as ações da CAPA concluídas com evidência |
| Aguardando eficácia → Eficaz | verificar | **implementado não é eficaz**: período de observação depois da última ação; amostra mínima 1/1 dia (baixa e média) ou 5 amostras em 14 dias (alta e crítica); sem recorrência na amostra; verificador independente (nem o dono da CAPA nem, na alta/crítica, o responsável pela NC); publica `capa_effective` |
| Eficaz | retirar bloqueio | controlado: só com a CAPA eficaz, com justificativa; o lote só sai se nenhuma outra retenção da qualidade o segurar |
| Eficaz → Encerrada | encerrar (tela original) | disposição e custo; sem lote contido; na gravidade média ou maior, só depois da eficácia |
| Eficaz/Encerrada → Reaberta | reabrir | recorrência com motivo: CAPA volta à execução, NC volta ao tratamento, lotes voltam a ser contidos |
| qualquer | reclassificar | justificativa; subir a gravidade passa a bloquear os lotes afetados; o histórico das reclassificações fica |

As ações da CAPA podem ser classificadas como corretiva ou preventiva. Todas as verificações (data, período,
amostra, ocorrências, resultado, avaliador e evidência) e as reaberturas ficam registradas.
