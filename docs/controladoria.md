# Controladoria — orçamento, forecast, CAPEX, rateios e metas

Arquivos em `backend/app/modules/controladoria` (`models.py`, `service.py`, `router.py`). Cobre as telas do Atlas
ERP-0170 a ERP-0179.

O orçamento é gerencial: natureza financeira × centro de custo × mês.

- O **realizado** são as baixas do Financeiro no mês, sem as estornadas e sem os adiantamentos.
- O **comprometido** é o saldo em aberto dos títulos emitidos no mês.
- Quando o título tem rateio por centro de custo, os dois valores seguem os percentuais do rateio.

| Tela | Menu | API | Permissão |
|---|---|---|---|
| Orçamento empresarial | Controladoria → Orçamento empresarial | `/api/controladoria/versoes` (`linhas`, `copiar`, `aprovar`, `acompanhamento`, `forecast`, `remanejamentos`) | `CTL_ORCAMENTO` |
| Propostas orçamentárias | Controladoria → Propostas orçamentárias | `/api/controladoria/propostas` (`enviar`, `decidir`) | `CTL_ORCAMENTO` |
| Rentabilidade por segmento | Controladoria → Rentabilidade por segmento | `GET /api/controladoria/rentabilidade` | `CTL_ORCAMENTO` |
| Planejamento de CAPEX | Controladoria → CAPEX | `/api/controladoria/capex`, `/capex/{id}/fase` | `CTL_CAPEX` |
| Custos e rateios | Controladoria → Custos e rateios | `/api/controladoria/rateios`, `/rateios/{id}/executar`, `DELETE /rateios/execucoes/{id}` | `CTL_RATEIOS` |
| Metas e indicadores | Controladoria → Metas e indicadores | `/api/controladoria/indicadores`, `PUT /indicadores/{id}/metas` | `CTL_INDICADORES` |

A tela antiga Contábil → Orçado x realizado (`CTB_ORCAMENTO`) continua: é o orçamento por conta contábil.

## Regras

- **Versões:** uma versão por ano e código, do tipo orçamento ou forecast, com cenário (base, otimista,
  pessimista) e premissas.
  - Em rascunho, as linhas são editadas direto, numa grade de 12 meses.
  - Copiar gera uma revisão ou um cenário, com ajuste percentual sobre a base, e guarda a versão de origem.
  - Aprovar exige ao menos uma linha e nenhuma proposta aguardando decisão. Depois de aprovada, a versão
    não aceita edição direta.
- **Propostas:** o centro de custo pede verba para uma versão em rascunho, com itens por natureza e mês.
  - Quem pediu não decide a própria proposta.
  - A reprovação exige parecer.
  - A aprovação pode ser parcial (percentual); o valor aprovado soma nas linhas do orçamento.
- **Remanejamento:** só sobre versão aprovada.
  - O valor fica limitado ao disponível da origem: orçado − realizado − comprometido.
  - Quem pediu não aprova. Na aprovação o disponível é conferido de novo, porque pode ter caído desde o pedido.
- **Forecast:** até o mês de corte vale o realizado. Depois dele vale o orçado com o ajuste do cenário.
  - Uma natureza sem orçamento no mês projeta a média realizada até o corte.
- **Rentabilidade:** usa os lançamentos contábeis de receita, custo e despesa por centro de custo, sem a
  apuração do resultado.
  - Custo e despesa sem centro são rateados pela participação de cada segmento na receita.
  - Por segmento: margem de contribuição (receita − custo direto) e margem operacional.
- **CAPEX:** o projeto tem um cronograma de desembolsos e retornos por mês. A tela mostra:
  - VPL à taxa anual convertida para mensal;
  - TIR anualizada, calculada por bisseção;
  - payback em meses.
  - O realizado soma os pagamentos da natureza e do centro do projeto.
  - As fases vão em ordem: estudo → aprovado → em execução → concluído. O cancelamento vale em qualquer
    fase aberta.
  - Só o projeto em estudo muda de plano; aprovar exige cronograma.
- **Rateio de custos:** distribui, conta a conta, o custo e a despesa lançados no centro de origem na
  competência entre os centros de destino.
  - Os percentuais dos destinos somam 100%, e a origem não pode ser destino.
  - O lançamento contábil tem origem `RATEIO` e data no último dia da competência: debita os destinos e
    credita a origem. O último destino absorve o arredondamento.
  - Cada regra roda uma vez por competência. Estornar gera o lançamento inverso e libera nova execução.
- **Indicadores:** cada indicador tem uma meta mensal e uma tolerância. O realizado vem de uma fonte:

  | Fonte | Realizado |
  |---|---|
  | `RECEITA`, `DESPESA`, `RESULTADO`, `MARGEM` | DRE da competência |
  | `INADIMPLENCIA` | % do saldo a receber vencido |
  | `MANUAL` | Valor informado; só esse tipo aceita realizado informado |

  - O sentido diz se "maior é melhor" ou "menor é melhor".
  - Sem desvio desfavorável, o indicador está OK. Até a tolerância, fica em atenção; além dela, crítico.

## Testes

`backend/tests/test_controladoria.py` cobre:

- orçado, realizado, comprometido e disponível;
- remanejamento limitado ao disponível e com segregação;
- proposta com aprovação parcial;
- forecast e cópia com cenário;
- VPL, TIR e payback do CAPEX, e o plano travado depois de aprovado;
- rateio lançado uma vez e refletido na rentabilidade;
- situação dos indicadores.
