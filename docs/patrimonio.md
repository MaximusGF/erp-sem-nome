# Patrimônio e ativo imobilizado (Atlas ERP-0220 a ERP-0231)

Módulo `backend/app/modules/patrimonio`, frente do Claude 2. Telas em `frontend/src/pages/patrimonio.tsx`, rotas da
API em `/api/patrimonio/...`, testes em `backend/tests/test_patrimonio.py` (e `test_fluxos.py::test_patrimonio_depreciacao`).

| Arquivo | Conteúdo |
|---|---|
| `models.py`, `router.py` | grupos, bens, cálculo mensal e baixa direta (o cadastro original, mantido) |
| `service.py` | depreciação, amortização e exaustão: valor bruto com os deltas do histórico, plano por bem, cálculo sequencial e baixa |
| `models_gestao.py` | parâmetros, complemento do bem, saldo de abertura, histórico de valor e os documentos da gestão |
| `gestao.py` | aquisição e incorporação, plano, transferência, inventário, ajustes, baixa e alienação, manutenção, seguros, painel e relatórios |
| `importacao.py` | carga de bens com depreciação acumulada de abertura |
| `integracoes.py` | leitura de outros módulos (uso do bem fora do patrimônio, manutenções externas) |
| `router_gestao.py`, `schemas_gestao.py` | rotas e entradas da gestão |

## 1. Valor do bem

- **Valor bruto** = aquisição + deltas do histórico (`pat_historicos_valor`: benfeitoria, reavaliação, redução ao valor
  recuperável e reversão). **Depreciação acumulada** = cálculo mensal + saldo de abertura importado.
  **Valor contábil** = bruto − acumulada.
- **Sem plano**, o bem deprecia linear pela taxa do bem ou do grupo, pro rata nos dias do primeiro mês.
- **Com plano** (`pat_planos`, um por bem):
  - natureza: depreciação, amortização ou exaustão;
  - método: linear pela vida útil restante, soma dos dígitos ou unidades apontadas no mês (a exaustão usa linear ou
    unidades);
  - periodicidade mensal, trimestral ou anual (lança no último mês do período);
  - contas próprias ou as do grupo.
- Depois do primeiro cálculo, método, início, vida útil e residual só mudam por ajuste (revisão prospectiva).

## 2. Contabilização

Pelo `contabil.service.lancar`, quando o grupo do bem tem conta do ativo:

| Documento | Lançamento |
|---|---|
| Aquisição pela nota ou avulsa | D ativo do grupo / C contrapartida da aquisição (parâmetro); avulsa com título: C fornecedores |
| Custo da obra | D obras em andamento / C contrapartida da aquisição |
| Conclusão da obra | D ativo do grupo / C obras em andamento |
| Cálculo mensal | D despesa / C acumulada, por conta, centro de custo e natureza |
| Benfeitoria | D ativo / C contrapartida informada (ou a da aquisição) |
| Reavaliação positiva | D ativo / C reserva de reavaliação; negativa: D perda / C ativo |
| Redução ao valor recuperável | D perda / C ativo; reversão: D ativo / C perda |
| Baixa | C ativo (bruto), D acumulada, D custo de baixa (`CUSTO_BAIXA_ATIVO`) pelo líquido |
| Venda com título | D clientes / C receita na alienação (o título não faz provisão própria) |

Seguros geram os títulos do prêmio com a provisão padrão do financeiro. A manutenção e a importação de bens não
contabilizam.

## 3. Telas

| Tela | Rota | O que faz |
|---|---|---|
| ERP-0220 Painel | `/patrimonio/painel` | valor bruto, depreciação, líquido e residual; em uso × ociosos; sem localização e sem seguro; divergências do último inventário; pendências; valor por conta × mês anterior; próximas manutenções; seguros a vencer |
| ERP-0221 Cadastro do bem | `/patrimonio/bens` | cadastro e ficha: responsável, situação de uso e nº de série; histórico de valor; parcelas; transferências, seguros e manutenções |
| ERP-0222 Aquisição e incorporação | `/patrimonio/aquisicoes` | pela nota de entrada concluída (custos do item proporcionais à quantidade, ICMS e PIS/COFINS creditados fora, baixa opcional do estoque), avulsa (custos informados, título a pagar opcional) e por obra (custos em obras em andamento); aprovação por outro usuário gera um bem por unidade; estorno enquanto o bem não foi movimentado |
| ERP-0223 Plano de depreciação | `/patrimonio/planos` | natureza, método, vida útil, periodicidade, residual, contas, livro; parcelas realizadas e projetadas; apontamento de unidades |
| ERP-0224 Cálculo | `/patrimonio/depreciacao` | cálculo sequencial por competência, estorno do último e mapa anual por bem |
| ERP-0225 Transferência | `/patrimonio/transferencias` | filial, local, centro de custo e responsável; envio com aceite da origem e efetivação com aceite do destino (outro usuário), assinatura SHA-256 do termo |
| ERP-0226 Inventário | `/patrimonio/inventarios` | campanha com escopo, contagem dos bens esperados, coleta por tombo (localizado, local divergente, não cadastrado, avariado com evidência), conclusão com não localizados e ajuste opcional da localização |
| ERP-0227 Ajustes e reavaliações | `/patrimonio/ajustes` | benfeitoria, reavaliação, redução ao valor recuperável e reversão (com laudo), revisão de vida útil e de residual; aprovação da controladoria |
| ERP-0228 Baixa e alienação | `/patrimonio/baixas` | venda (comprador, documento fiscal, nota de venda ou título a receber), doação, sinistro com indenização, furto, perda, obsolescência e sucata; prévia do resultado, aprovação e estorno |
| ERP-0229 Manutenção | `/patrimonio/manutencoes` | preventiva com periodicidade ou corretiva, serviços com responsável e prazo, execução (bem em manutenção), conclusão com custo real e parte capitalizável |
| ERP-0230 Seguros | `/patrimonio/seguros` | apólice com coberturas por bem e risco, prêmio em parcelas a pagar, conflito de vigência, renovação e cancelamento |
| ERP-0231 Relatórios | `/patrimonio/relatorios` | posição na data de corte por conta e por bem (CSV), conciliação com o saldo contábil, movimentação do período |
| Parâmetros e importação | `/patrimonio/parametros` | contas da gestão, alerta de seguro, segregação e carga de bens |

## 4. Regras principais

- **Segregação**: com o parâmetro ligado, aprovar aquisição, ajuste ou baixa e aceitar transferência exigem usuário
  diferente do solicitante.
- **Aquisição**:
  - o item da nota só vira bem uma vez;
  - a quantidade não passa a do item;
  - a incorporação não é anterior à entrada da nota;
  - a plaqueta é única;
  - o residual é menor que o custo;
  - imposto recuperável não entra no custo.
- **Ajuste**:
  - vale de competência ainda não calculada;
  - reavaliação e redução ao valor recuperável exigem laudo;
  - a reversão não passa das perdas já registradas;
  - na aprovação, o valor contábil é conferido de novo.
- **Baixa**:
  - um bem com transferência em aberto ou manutenção em execução não é baixado;
  - venda e doação exigem comprador/donatário;
  - só venda e sinistro têm valor de recebimento;
  - a aprovação cancela as manutenções programadas do bem.
- **Manutenção**:
  - preventiva exige periodicidade e corretiva não tem;
  - o bem fica `EM_MANUTENCAO` na execução e volta à situação anterior;
  - a conclusão exige todos os serviços com resultado e ao menos um concluído;
  - a preventiva programa a próxima pelo calendário (copia os serviços);
  - a parte capitalizável (≤ custo real) vira benfeitoria em rascunho, com origem na manutenção.
- **Seguro**: a cobertura é única por bem e risco na apólice; a ativação recusa bem baixado e o mesmo risco em outra
  apólice vigente no período; o cancelamento recusa prêmio já pago e cancela os títulos.
- **Importação**: a mesma validação do cadastro (`BemIn`); grupo, fornecedor e centro de custo por código; a data de
  corte não pode ficar antes do último cálculo da filial; bem que deprecia em competência já calculada exige a
  depreciação acumulada de abertura.

## 5. Integrações (pelo serviço do outro módulo)

| Para | Chamada |
|---|---|
| Contábil | `contabil.service.lancar`, `estornar_origem`, `conta_parametro`, `balancete` (conciliação) |
| Financeiro | `financeiro.service.criar_titulo`, `titulos_da_origem`, `cancelar_titulos_da_origem` |
| Estoque | `estoque.service.saida` (incorporação pela nota) e `entrada` (estorno) |
| Movimentos | leitura da NF de entrada e da NF de venda |

## 6. Permissões

Grupo `PATRIMONIO` em `seguranca/recursos.py`:

- já existentes: `PAT_BENS`, `PAT_DEPRECIACAO` e `PAT_GRUPOS`;
- da gestão (bloco `# claude-2 — patrimônio`):
  - `PAT_PAINEL` e `PAT_RELATORIOS` (consultar);
  - `PAT_PARAMETROS` (consultar, alterar);
  - `PAT_AQUISICOES` (enviar, aprovar, rejeitar, cancelar, estornar);
  - `PAT_PLANOS` (encerrar, apontar);
  - `PAT_TRANSFERENCIAS` (enviar, aceitar, recusar, cancelar);
  - `PAT_INVENTARIO` (contar, concluir, cancelar);
  - `PAT_AJUSTES` (enviar, aprovar, rejeitar, cancelar);
  - `PAT_BAIXAS` (enviar, aprovar, rejeitar, cancelar, estornar);
  - `PAT_MANUTENCAO` (executar, cancelar);
  - `PAT_SEGUROS` (ativar, renovar, cancelar);
  - `PAT_IMPORTACAO` (consultar, executar).

## 7. Lacunas conhecidas

- **CIAP**: o crédito de ICMS do imobilizado em 1/48 não é controlado; o ICMS creditado na nota só fica fora do custo.
- **Livro contábil do plano**: é informativo. Há um plano por bem, sem depreciação paralela por livro (societário ×
  fiscal).
- **Contrapartida da incorporação pela nota com baixa do estoque**: é a conta do parâmetro. Configure-a conforme a
  contabilização da nota (por exemplo, a própria conta de estoque).
- **Manutenção**: a ERP-0229 é a manutenção do próprio patrimônio. As ordens do módulo de manutenção e facilities
  (ERP-0269 em diante, `docs/manutencao.md`) entram na ficha e no painel por `integracoes.py`; a OS em execução põe o
  bem em manutenção (`gestao.situacao_uso_manutencao`) e recusa a baixa e a manutenção patrimonial paralela.
- **Cadastro do bem**: foto, etiqueta QR, componentes e documentos anexos (campos do Atlas ERP-0221) não são
  guardados.

## V10 (pacote A2)

**Etiqueta QR e coleta por leitura (V10-SUP-04).** `GET /api/patrimonio/bens/{id}/etiqueta` devolve o texto do QR
(`PAT:<plaqueta>`) para imprimir. Na tela Patrimônio > Leitura de etiqueta (QR), escolha o inventário em contagem e o
local onde está e leia a etiqueta (câmera do celular quando o navegador suporta `BarcodeDetector`; senão leitor USB ou
digitação): bem no local esperado fica "encontrado"; em outro local, de outra filial ou sem cadastro, vira divergência.
API: `POST /api/patrimonio/inventarios/{id}/leituras` (reaproveita `registrar_coletas`; permissão `PAT_INVENTARIO/contar`).
**Alerta de manutenção:** a rotina `patrimonio_manutencao_vencida` avisa o responsável do bem (ou quem consulta
`PAT_MANUTENCAO`) das manutenções programadas/em execução com data vencida, um aviso por manutenção e dia.
Código: `patrimonio/qr.py`. Observação: o componente de leitura da EST-01 não existe no código; a página tem o seu
próprio leitor.
