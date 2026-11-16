# Administração corporativa

Arquivos em `backend/app/modules/corporativo` (`models.py`, `service.py`, `router.py`). As reservas de numeração
ficam em `core` (`SequenciaConfig`, `ReservaNumeracao` e `core.service._proximo`). Cobre as telas do Atlas ERP-0001,
0004 e 0007 a 0011.

Esses cadastros são globais, acima da coligada.

| Tela | Menu | API | Permissão |
|---|---|---|---|
| Grupo econômico | Corporativo → Grupo econômico | `/api/corporativo/grupos`, `/grupos/{id}/consolidacao` | `CORP_GRUPOS` |
| Unidades de negócio | Corporativo → Unidades de negócio | `/api/corporativo/unidades` | `CORP_UNIDADES` |
| Centros de resultado | Corporativo → Centros de resultado | `/api/corporativo/centros-resultado`, `/{id}/desempenho` | `CORP_UNIDADES` |
| Moedas e câmbio | Corporativo → Moedas e câmbio | `/api/corporativo/moedas`, `/cotacoes`, `/cotacoes/importar`, `/cambio/converter` | `CORP_MOEDAS` |
| Calendário corporativo | Corporativo → Calendário corporativo | `/api/corporativo/calendario`, `/calendario/dia-util`, `/calendario/datas`, `/calendario/expediente/{filial}` | `CORP_CALENDARIO` |
| Central de sequências | Corporativo → Central de sequências | `/api/corporativo/sequencias`, `/{escopo}/config`, `/{escopo}/avancar`, `/{escopo}/reservas` | `CORP_SEQUENCIAS` |
| Políticas corporativas | Corporativo → Políticas corporativas | `/api/corporativo/politicas`, `/{id}/versoes`, `/versoes/{rev}/enviar`, `/decidir`, `/anexo` | `CORP_POLITICAS` |
| Políticas da empresa | Portal → Políticas da empresa | `/api/corporativo/minhas-politicas`, `POST /politicas/{id}/ciencia` | qualquer usuário |

## Regras

- **Grupo econômico:** a controladora deve estar entre as empresas integrantes.
  - A mesma empresa não aparece duas vezes no mesmo período, nem em dois grupos ativos ao mesmo tempo.
  - O código do grupo é o `grupo` da consolidação contábil.
  - A consolidação usa as integrantes vigentes na data. Para cada empresa com participação abaixo de 100%,
    calcula a parte dos não controladores: (PL + resultado não apurado) × (100 − participação).
- **Unidade de negócio:** pode abranger várias empresas, cada uma com percentual de rateio e vigência. As
  empresas vigentes somam 100%.
- **Centro de resultado:**
  - Pode ter um centro superior, sem ciclo na hierarquia.
  - Cada centro de custo pertence a um único centro de resultado.
  - O desempenho do ano soma a rentabilidade da Controladoria dos centros de custo do centro e dos filhos,
    de todas as coligadas. Mostra o atingimento da meta de receita e se a margem bateu a meta.
- **Câmbio:** a cotação diz quanto vale uma unidade da origem na moeda de destino (padrão BRL).
  - É registrada por tipo (PTAX, compra, venda, média, fiscal) e não aceita data futura. Registrar de novo a
    mesma data e tipo substitui o valor.
  - A conversão usa a cotação da data ou a mais recente dentro da validade da moeda (padrão: 5 dias).
  - Sem par direto, usa o inverso; sem inverso, triangula pelo real.
  - O arredondamento segue as casas decimais e a regra da moeda de destino (normal ou truncar).
  - A importação lê linhas "data;valor", no formato do CSV de PTAX do Bacen.
- **Calendário:** junta quatro fontes:
  - os feriados nacionais calculados (`common.feriados_nacionais`);
  - os feriados do RH (Folha → Feriados), só para leitura;
  - as datas cadastradas aqui, por abrangência (nacional, UF, município pelo código IBGE ou filial),
    que podem se repetir todo ano;
  - o expediente da filial: sábado, domingo e ponto facultativo podem ser dias úteis.

  As datas cadastradas têm três tratamentos especiais:
  - **Exceção bancária** (`bancario`): só os bancos fecham. Conta para o dia útil bancário, não para o
    expediente.
  - **Expediente extra:** a filial abre num dia que normalmente é fechado.
  - **Pagamentos recorrentes** do Financeiro (`financeiro_gestao._ajustar_dia_util`) são ajustados para o dia
    útil bancário do calendário da filial.
- **Sequências:** a lista mostra cada escopo de numeração com o nome do documento (tipo de movimento, NF-e,
  lançamento contábil, requisição, ordem de compra) e a empresa ou filial.
  - O formato (prefixo, sufixo, zeros à esquerda) serve só para exibir. O documento continua com o número
    inteiro.
  - Avançar só vai para frente e fica registrado em `auditoria_alteracoes`, com o motivo.
  - A faixa reservada começa depois do último número usado e não pode sobrepor outra reserva. Enquanto estiver
    vigente, a numeração automática a salta.
  - O reinício por exercício não é aplicado: os documentos usam o número como chave única.
- **Políticas:** só existe uma revisão em andamento por vez. A revisão é redigida, recebe anexo, é enviada e
  depois decidida.
  - Quem redigiu não aprova. Se a política tem aprovador designado, só ele decide.
  - A reprovação exige parecer.
  - A revisão aprovada substitui a anterior e deixa a política vigente.
  - Com "exige ciência", cada usuário lê a revisão vigente no portal e registra a ciência. Uma revisão nova pede
    ciência de novo.
  - Revogar encerra a vigência.

## Testes

`backend/tests/test_corporativo.py` cobre:

- integrantes do grupo e consolidação com minoritários;
- rateio da unidade, hierarquia e exclusividade do centro de resultado, e desempenho;
- conversão direta, inversa e triangulada, validade e importação de CSV;
- abrangência, exceção bancária, expediente extra e recorrência do calendário;
- reserva e avanço de sequência;
- revisões de política com aprovador designado e ciência.

## V10 — Política com público-alvo, aviso e leitura (F25)

Política passa a ter público-alvo por unidades (empresas vinculadas) **e** perfis (`corp_politicas.perfis`, vazio = todos). Ao aprovar a revisão, o público recebe aviso no sino (severidade AVISO, encerrado quando a pessoa dá ciência). A ciência exige antes a visualização da revisão (`POST /api/corporativo/politicas/{id}/visualizar`, tabela `corp_politica_visualizacoes`); revisão nova volta a pedir visualização e ciência e preserva a prova das anteriores. Pendências e lista de "quem faltou" consideram só o público. Mudança no teste existente: `test_corporativo` chama `/visualizar` antes de `/ciencia`.
