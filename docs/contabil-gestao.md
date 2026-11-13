# Contábil — gestão, demonstrações e fechamento

Arquivos em `backend/app/modules/contabil`: `gestao.py` e `ecd.py`. Cobre as telas do Atlas ERP-0154, 0157,
0159 e 0164 a 0169.

Todo lançamento passa por `contabil.service.lancar`, que valida período aberto, conta analítica, centro de
custo e o equilíbrio débito = crédito.

| Tela | Menu | API |
|---|---|---|
| Painel contábil | Contábil → Painel contábil | `GET /api/contabil/painel` |
| Lotes de contabilização | Contábil → Lotes de contabilização | `/api/contabil/lotes` (`conferir`, `efetivar`, `cancelar`, `estornar`) |
| Provisões e competência | Contábil → Provisões e competência | `/api/contabil/competencia`, `/competencia/gerar` |
| Conciliação contábil | Contábil → Conciliação contábil | `GET /api/contabil/conciliacao`, `/conciliacao/justificar` |
| Fechamento contábil | Contábil → Fechamento contábil | `GET/POST /api/contabil/fechamento`, `/periodos/reabrir`, `/periodos/reaberturas` |
| DFC, DMPL, Diário e ECD | Contábil → DFC, DMPL, Diário e ECD | `/api/contabil/dfc`, `/dmpl`, `/diario`, `POST /ecd` |
| Consolidação | Contábil → Consolidação | `POST /api/contabil/consolidacao`, `/consolidacao/eliminacoes` |

## Regras

- **Lotes:** a conferência valida cada lançamento dentro de um savepoint desfeito e aponta o item com erro.
  - A efetivação grava todos os lançamentos ou nenhum. Lote efetivado se estorna inteiro.
- **Competência:** uma programação de provisão ou apropriação distribui o valor em parcelas mensais.
  - Cada parcela é lançada no último dia do mês; a última absorve o arredondamento.
  - Lançar de novo a mesma competência não duplica.
- **Conciliação:** confronta o saldo contábil com o auxiliar do ERP.

  | Conta contábil | Auxiliar |
  |---|---|
  | `CLIENTES` | Títulos a receber em aberto |
  | `FORNECEDORES` | Títulos a pagar em aberto |
  | `ADIANTAMENTO_FORNECEDORES` | Adiantamentos a fornecedores não alocados |
  | `ADIANTAMENTO_CLIENTES` | Adiantamentos de clientes não alocados |
  | Contas bancárias ligadas a conta contábil | Saldo financeiro de cada conta |
  | `ESTOQUE`, se parametrizado | Estoque valorizado ao custo médio (posição atual) |

  - Diferença sem justificativa fica pendente no fechamento.
- **Reabertura:** exige motivo e fica registrada (quem, quando).
  - Ao fechar de novo, ficam anotados os lançamentos feitos no período enquanto esteve reaberto.
- **Fechamento assistido:** o checklist verifica, por filial:
  - apuração fiscal fechada;
  - folha mensal fechada;
  - depreciação calculada.

  E, na coligada:
  - lotes pendentes;
  - competência lançada;
  - conciliações pendentes;
  - balanço fechando.

  Com pendência, o período só fecha com motivo (`forcar`).
- **DFC:** método direto.
  - Cada movimento das contas de caixa (contas contábeis ligadas às contas do financeiro) é classificado pela
    contrapartida:

    | Contrapartida | Atividade |
    |---|---|
    | 1.2 (ativo não circulante) | Investimento |
    | 2.2 e patrimônio líquido | Financiamento |
    | Demais | Operacional |

  - O relatório confere se caixa inicial + variação = caixa final.
- **DMPL:** saldo inicial, aumentos e reduções por conta do PL, mais o resultado do período quando ainda não
  foi apurado.
- **ECD:** blocos 0, I (I010, I030, I050/I051, I100, I150/I155, I200/I250), J (J005, J100, J150, J900,
  J930), K e 9.
  - A quantidade de linhas dos termos é preenchida no final.
  - Validar no PGE; a autenticação é o recibo do SPED.
- **Consolidação:** soma os balancetes por código de conta.
  - Elimina os títulos em aberto entre empresas do grupo: parceiro com o CNPJ de uma filial de outra
    coligada.
  - Também aplica os ajustes manuais de eliminação.
  - Exige acesso a todas as coligadas informadas.

## Cadastro de filial em coligada nova

`POST /api/coligadas/{id}/filiais`, só para administrador, cadastra filial em qualquer coligada, inclusive a
primeira. Antes não era possível, porque o contexto exige uma filial existente e o cadastro genérico de
filial grava na coligada do contexto.

## V10

Pacote E. Provisões do mês passam a ser geradas por rotina agendada, só em lote ABERTO (AUT-053). Em Lançamentos, o lançamento aberto mostra os comprovantes ligados e permite ligar um documento (AUT-054); o dossiê da competência aponta lançamentos sem comprovante.
