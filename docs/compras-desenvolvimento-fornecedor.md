# Compras — desenvolvimento e homologação de fornecedor (v6 IJPX-009/010, WF-05)

Módulo `backend/app/modules/compras/fornecedor_ciclo.py` (rotas `/api/compras/fornecedores-ciclo/*`, convite em
`/api/compras/convites-fornecedor/{código}/*`), tela **Compras → Desenvolvimento de fornecedores**.

| Etapa | Regra |
|---|---|
| Convite | Categoria(s) e escopo definidos, risco (baixo, médio, alto). Gera um código de uso limitado: só serve para enviar documentos deste cadastro, até a expiração (1 a 60 dias). O sistema guarda só o hash do código; nada é enviado por e-mail. |
| Documentos | Tipo, emissão, validade e SHA-256 (até 15 MB). Documento vencido é recusado. Concluir o envio exige os tipos pedidos pelas categorias (`documentos exigidos` da categoria). Compras valida ou rejeita com motivo. |
| Qualificação por categoria | Critérios com peso (soma 100), nota de 0 a 100 e evidência; risco alto exige visita técnica. Aprovação de Compras exige pontuação ≥ 70 e documentos exigidos válidos e vigentes. Risco alto: aprovação também da Qualidade, por **outra pessoa** com permissão de homologação da Qualidade. |
| Habilitado | Gera/atualiza a homologação da categoria (a mesma que libera RFQ, contrato e OC nas categorias que exigem homologação), com validade limitada pelo documento que vence primeiro (máximo 12 meses). Publica `supplier_approved`. |
| Scorecard | Regra versionada (indicadores PRAZO, QUALIDADE, PREÇO, REINCIDÊNCIA com pesos e limites). Métrica sem base no período **não é avaliada** e sai do peso; sem nenhuma base, o scorecard fica "sem base" e não pode ser publicado — nunca se presume nota 100. Ocorrências (pedido, atraso, defeito, divergência) listadas. Contestação com motivo e resposta (mantém ou recalcula). Publicar gera `scorecard_published`; abaixo do limite de acompanhamento, o fornecedor fica **sob acompanhamento**. |
| Plano de melhoria | Ações com responsável e prazo; conclusão com evidências; validação por outra pessoa que não o responsável pelo fornecedor (eficaz volta ao monitoramento). |
| Bloqueio | Gestor habilitado, justificativa e **falha grave recorrente documentada**: 2 scorecards críticos, 2 NCs graves (alta/crítica) do fornecedor, ou NC grave com scorecard crítico ou plano ineficaz. Bloqueado: homologações suspensas e o fornecedor não passa na validação de compra (RFQ, OC, contrato, nota). Requalificação reabre a análise. |

Permissão `CMP_DESENV_FORNECEDOR` (consultar, convidar, revisar, avaliar, aprovar, scorecard, bloquear).

## V10 — pacote A

- **Estado PILOTO (V10-CPR-04):** o fornecedor em desenvolvimento pode operar em piloto com teto de valor e número máximo de OCs; ultrapassar o teto é recusado. A conclusão do desenvolvimento exige scorecard publicado.
- **Scorecard e reavaliação (AUT-020, F05):** scorecard mensal automático (rotina `v10a_*`), indicador de tempo de resposta e reavaliação periódica dos fornecedores.
- **Prazo e ETA (V10-CPR-03):** confirmação por linha, remessas e fonte do ETA alimentam o indicador de prazo.
