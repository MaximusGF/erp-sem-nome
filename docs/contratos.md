# Contratos e jurídico — minuta, assinatura, faturamento recorrente, aditivos, reajuste, medições, garantias, rescisão e contencioso

Arquivos em `backend/app/modules/contratos` (`models.py`, `service.py`, `router.py`); telas em
`frontend/src/pages/contratos.tsx` (com a ficha genérica `frontend/src/components/FichaDominio.tsx`); testes em
`backend/tests/test_contratos.py`. Cobre as telas do Atlas ERP-0302 a ERP-0311, o contrato recorrente do caderno
Comercial e o contencioso (processos judiciais e procurações), que não tem tela própria no Atlas.

## Ciclo do contrato

```
MINUTA → EM_REVISAO (jurídico) → EM_APROVACAO (áreas) → APROVADO → EM_ASSINATURA → VIGENTE → ENCERRADO | RESCINDIDO
   ↑ parecer desfavorável / reprovação de área volta à minuta          CANCELADO só antes da vigência
```

- **Minuta:** só a minuta se altera. Contrato vigente muda por aditivo, reajuste ou renovação. As cláusulas obrigatórias
  da biblioteca (`obrigatoria` + `tipos_contrato`) entram sozinhas. A contraparte precisa constar nas partes no papel
  certo: na receita ela é a CONTRATANTE, na despesa a CONTRATADA. A empresa é parte pela coligada.
- **Revisão jurídica:** exige o anexo da minuta e cláusulas. Parecer favorável abre uma aprovação por área
  (`areas_aprovadoras`, JURIDICO obrigatória e já aprovada pelo parecer). Reprovação exige parecer e volta à minuta.
- **Versões imutáveis:** aprovação, assinatura, aditivo, reajuste, renovação e rescisão congelam um snapshot JSON
  (cabeçalho, partes e cláusulas) com SHA-256 em `ctr_versoes`. A versão assinada nunca é reescrita.
- **Assinatura:** a versão final segue com o SHA-256 do arquivo e os signatários (sequencial ou paralelo).
  - Fornecedor `MANUAL`/`EXTERNO`: cada assinatura registra a evidência (IP, protocolo do provedor). O hash conferido
    precisa ser o enviado, senão há falha de integridade.
  - `ENVELOPE_ERP`: usa um envelope do módulo Documentos (ERP-0401), que é só lido. `sincronizar-envelope` copia as
    assinaturas e conclui quando o envelope conclui. Envelope recusado ou cancelado devolve o contrato a APROVADO.
  - A última assinatura torna o contrato VIGENTE.
- **Validações:** fim depois do início (ou prazo indeterminado), valor positivo para receita/despesa, lei aplicável
  em moeda estrangeira, reajuste com periodicidade de no mínimo 12 meses (Lei 10.192/2001, art. 2º), dia de
  vencimento de 1 a 28, multa rescisória de 0% a 100%.

## Faturamento recorrente

`POST contratos/{id}/cronograma` divide o saldo não faturado pelas competências restantes da vigência, conforme a
periodicidade (mensal a anual ou parcela única). Contrato `MEDICAO` fatura por boletim. Faturar a parcela (sempre em
ordem) chama `financeiro.service.gerar_titulos`: RECEBER na receita, PAGAR na despesa, prefixo `CTR`, origem
`CONTRATO`, com o centro de custo do contrato. Aditivo de valor/prazo redistribui as parcelas previstas. Renovação
acrescenta parcelas com o valor da última.

## Telas

| Tela | Menu | API (`/api/contratos/...`) | Permissão |
|---|---|---|---|
| Central de contratos (ERP-0302) | Contratos e jurídico → Central de contratos | `GET painel?dias=`, `GET contratos` | `CTR_CONTRATOS` |
| Cadastro e minuta (ERP-0303) | → Cadastro e minuta | `contratos` (`enviar-revisao`, `cronograma`, `parcelas/{id}/faturar`, `encerrar`, `cancelar`, `versoes/{id}`) | `CTR_CONTRATOS` |
| Cláusulas e obrigações (ERP-0304) | → Cláusulas e obrigações | `clausulas-modelo`, `obrigacoes` (`cumprir`, `descumprir`, `entregas/{id}/aceitar`) | `CTR_CLAUSULAS` |
| Aprovação e assinatura (ERP-0305) | → Aprovação e assinatura | `contratos/{id}/parecer-juridico`, `aprovacoes`, `enviar-assinatura`, `assinaturas`, `sincronizar-envelope` | `CTR_CONTRATOS` (`aprovar`, `assinar`) |
| Aditivos (ERP-0306) | → Aditivos | `aditivos` (`aprovar`, `cancelar`) | `CTR_ADITIVOS` |
| Reajuste e indexadores (ERP-0307) | → Reajuste e indexadores | `reajustes` (`POST` calcula, `aplicar`, `cancelar`) | `CTR_ADITIVOS` |
| Medições contratuais (ERP-0308) | → Medições contratuais | `medicoes` (`aprovar`, `faturar`, `cancelar`) | `CTR_MEDICOES` |
| Renovações e vencimentos (ERP-0309) | → Renovações e vencimentos | `renovacoes` (`decidir`), `verificar-vencimentos`, `alertas` (`ciente`, `resolver`) | `CTR_RENOVACOES` |
| Garantias e seguros (ERP-0310) | → Garantias e seguros | `garantias` (`liberar`, `executar`) | `CTR_GARANTIAS` |
| Rescisão contratual (ERP-0311) | → Rescisão contratual | `rescisoes` (`aprovar`, `efetivar`, `cancelar`) | `CTR_RESCISOES` |
| Processos judiciais | → Processos judiciais | `processos` (`andamentos`, `instancia`, `prazos`, `prazos/{id}/cumprir`, `audiencias`, `reavaliar`, `encerrar`), `GET prazos/calcular` | `JUR_PROCESSOS` |
| Procurações | → Procurações | `procuracoes` (`revogar`) | `JUR_PROCURACOES` |

## Regras por tela

- **Obrigações (0304):** o prazo fica dentro da vigência e as entregas não passam do prazo da obrigação.
  - Para cumprir, é preciso a evidência prevista e o aceite de todas as entregas. A recorrente (mensal, trimestral ou
    anual) gera a próxima ocorrência dentro da vigência.
  - O descumprimento com multa gera um título. A empresa recebe quando a obrigada é a contraparte e paga quando é ela
    própria (origem `CONTRATO_MULTA`).
- **Aditivos (0306):** só em contrato vigente.
  - Novo prazo depois do fim atual. Novo valor diferente do atual e não abaixo do já faturado/medido.
  - Acréscimo acumulado acima de 25% do valor original exige autorização excepcional (referência: Lei 14.133/2021,
    art. 125).
  - A aprovação aplica as alterações (lista campo/anterior/novo/data de vigência) e gera a nova versão.
- **Reajuste (0307):** o índice acumulado da data-base pela periodicidade vem de `tesouraria.service.acumulado`
  (IPCA, IGP-M, INPC cadastrados em Tesouraria → Índices) ou do percentual FIXO.
  - Só a partir do aniversário. Recusa competência faltante e reajuste duplicado na mesma data-base.
  - Reajusta as parcelas previstas que vencem a partir do aniversário, ou o saldo contratual quando não há
    cronograma.
  - Aplicar exige autorização, avança a data-base e gera versão.
- **Medições (0308):** itens (serviço × quantidade × preço), desconto/penalidade e retenções.
  - O líquido precisa ser positivo, e o medido não passa do saldo do contrato (valor atual − medições − parcelas
    faturadas).
  - O aceite é do gestor do contrato (ou administrador). O faturamento gera o título do líquido (origem
    `CONTRATO_MEDICAO`).
- **Renovações (0309):** a rotina `verificar-vencimentos` é idempotente.
  - Abre a renovação 30 dias antes do prazo de aviso (fim − `prazo_aviso_dias`).
  - Renova sozinha o contrato com renovação automática quando o aviso passa sem manifestação: pela duração original,
    até 12 meses.
  - Gera alertas de aviso, vigência vencida, obrigação a vencer (7 dias), garantia a vencer (30 dias), procuração a
    vencer (30 dias) e prazo processual (5 dias).
  - Na decisão manual, RENOVAR pede nova vigência posterior ao fim atual. NAO_RENOVAR é recusada depois do aviso de
    um contrato automático. RENEGOCIAR pede o registro da negociação.
- **Garantias (0310):** valor positivo e vencimento depois do início.
  - Garantia de execução (caução, seguro-garantia, fiança, título público) cobre a vigência. Coberturas não excedem
    o valor nem o vencimento da apólice.
  - A situação da validade é calculada (VIGENTE, A_VENCER, VENCIDA).
  - Em contrato vigente só há substituição. Executar a garantia recebida e não vencida gera o título a receber
    (origem `CONTRATO_GARANTIA`).
- **Rescisão (0311):** a multa é o % rescisório × o valor não executado (valor atual − faturado/medido), limitada ao
  valor da obrigação principal (Código Civil, art. 412).
  - O devedor sai do motivo: inadimplemento da contraparte faz a contraparte pagar; o próprio inadimplemento, a
    empresa; unilateral, quem tomou a iniciativa. Amigável e força maior não têm multa.
  - Lista as pendências (obrigações abertas, parcelas previstas), o saldo de títulos em aberto e as garantias a
    liberar.
  - A aprovação jurídica exige o termo. Efetivar (na data efetiva) cancela as parcelas previstas, dispensa as
    obrigações, gera o título da multa (origem `CONTRATO_RESCISAO`), congela a versão e torna o contrato RESCINDIDO.

## Contencioso

- **Número CNJ:** validado no formato NNNNNNN-DD.AAAA.J.TR.OOOO, com dígito módulo 97 (Resolução CNJ 65/2008). É
  único por coligada. Exige ao menos um autor e um réu.
- **Prazos processuais (CPC, arts. 219, 220, 224 e 229):** a contagem começa no primeiro dia útil depois da
  intimação.
  - Em dias úteis, contam só os dias úteis da filial (calendário corporativo, `nao_uteis`), sem o recesso de 20/12 a
    20/01.
  - Em dias corridos, o vencimento em dia não útil passa ao seguinte. Opção de prazo em dobro.
  - Cumprir depois do vencimento marca o prazo como PERDIDO.
- **Audiências:** agendar, realizar com resultado (só depois da data), redesignar (cria a nova) ou cancelar.
  Mudanças de instância e andamentos ficam na linha do tempo do processo.
- **Provisão (CPC 25 / NBC TG 25):** na reavaliação, risco PROVÁVEL provisiona a estimativa; POSSÍVEL só divulga e
  REMOTA não provisiona.
  - A diferença vai para `contabil.service.lancar` (origem `PROCESSO_JUDICIAL`): constituição D despesa / C provisão,
    reversão D provisão / C despesa. As contas analíticas são escolhidas no processo.
  - O encerramento exige os prazos tratados e reverte a provisão restante. O pagamento de condenação ou acordo segue
    pelo Financeiro.
- **Procurações:** CPF do outorgado válido e validade posterior à emissão.
  - A específica indica processo ou contrato. A *ad judicia* informa a OAB.
  - A situação é calculada (VIGENTE, VENCIDA, REVOGADA), e a revogação registra o motivo.

## Tabelas

Prefixo `ctr_`: `clausulas_modelo`, `contratos`, `partes`, `clausulas`, `versoes`, `eventos`, `obrigacoes`,
`obrigacao_entregas`, `aprovacoes`, `signatarios`, `aditivos`, `reajustes`, `parcelas`, `medicoes`, `medicao_itens`,
`renovacoes`, `alertas`, `garantias`, `garantia_coberturas`, `rescisoes`.

Prefixo `jur_`: `processos`, `partes`, `andamentos`, `prazos`, `audiencias`, `provisoes`, `procuracoes`.

Nenhuma coluna nova em tabela existente. Todas as tabelas são novas e criadas por `create_all`.

## Lacunas

- **Fora do escopo desta frente:**
  - importação de contratos (caderno, linha 449), com a lane A;
  - faturamento por NF de serviço (o título nasce no Financeiro; a NFS-e continua em Fiscal/Serviços).
- **Contencioso sem integração externa:** não há captura automática de intimações (DJE/PJe). Andamentos e prazos são
  lançados pela equipe.
- **Aprovação sem alçada por valor:** a aprovação do contrato é por áreas, sem alçada por valor no workflow.
- **Alertas sem envio:** os alertas ficam na tela de renovações, sem e-mail.
