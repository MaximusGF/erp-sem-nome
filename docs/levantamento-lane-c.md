# Levantamento da lane C

Leitura estática em 22/10/2026 de `divisao-trabalho.md`, `atlas-erp.md`,
`modulos-transversais.md`, catálogo JSON, cobertura e módulos existentes. Nenhuma
suíte foi executada nesta auditoria; presença de teste não significa execução verde.

## Contagem verificável

| Domínio | Telas | Implementadas no mapa | Parciais | Não iniciadas |
|---|---:|---:|---:|---:|
| Compras, ERP-0037–0054 | 18 | 1 | 7 | 10 |
| Estoque, ERP-0063–0079 | 17 | 2 | 7 | 8 |
| Patrimônio, ERP-0220–0231 | 12 | 2 | 3 | 7 |
| Produção, ERP-0244–0257 | 14 | 0 | 0 | 14 |
| Qualidade, ERP-0258–0268 | 11 | 0 | 0 | 11 |
| Manutenção, ERP-0269–0278 | 10 | 0 | 0 | 10 |
| Total | 82 | 5 | 17 | 60 |

São 77 telas com lacunas, uma a mais que as 76 da divisão: Estoque tem sete
parciais no mapa atual, inclusive ERP-0068 reserva comercial. Esta contagem é
do mapa declarativo, não certificação de funcionalidade completa.

## Evidência e lacunas

- `compras/service.py`: salvar/submeter/decidir/adicionar_cotacao/escolher_vencedora/
  emitir_ordem/cancelar/concluir implementam requisição, alçadas próprias, cotação,
  OC e título. `tests/test_compras.py` contém sete testes de fluxo, alçadas e cancelamento.
  Não há recebimento físico ligado à OC, saldo por item, encerramento parcial ou
  tratamento em três vias. `concluir` exige somente ORDEM_EMITIDA. Fornecedor é
  validado na inclusão da proposta, sem revalidação explícita na escolha/emissão.
  Não há validade da proposta. ERP-0039–0043, 0047–0048 e 0052–0054 estão ausentes
  no mapa; partes de proposta/comparador já existem na página de requisições, mas
  não equivalem aos processos RFQ/rodadas, critérios e homologação.
- `estoque/service.py`: entrada, saída, custo médio, estorno e kardex existem;
  `quantidade_disponivel` devolve a quantidade física, sem descontar reservas.
  Faltam reserva com expiração e bloqueio efetivo (ERP-0068), contagem/recontagem
  (0069/0073/0074), posições WMS (0070), picking/packing (0071/0072), lote/série
  (0075/0076), quarentena (0077), reposição (0078). Transferência é operação básica,
  não jornada autorizada com trânsito. `test_fluxos.py` verifica compra integrada
  e estoque insuficiente, mas não essas jornadas.
- `patrimonio/service.py`: depreciação linear mensal sequencial e pro rata,
  valor residual, baixa e estorno, lançamentos contábeis. O mapa de ERP-0223
  cita ausência de residual, mas o serviço já usa `bem.valor_residual`: revisar
  a lacuna após testar formulário e contrato. `test_fluxos.py` tem teste de
  depreciação. Faltam incorporação, transferência com histórico, inventário,
  reavaliação, seguros e integração com manutenção. Baixa não gera alienação fiscal.
- Não existem diretórios `producao`, `qualidade`, `manutencao`, nem páginas/testes
  desses domínios. As 35 telas correspondentes exigem processos próprios,
  não tabelas genéricas com um botão de status.

## Cadernos e interfaces

IDs provisórios são chave JSON + índice de base zero; o mapa oficial de cadernos
ainda é dependência da lane A. `regras.transicoes[10..18]`: envio da requisição,
atendimento por estoque, divisão, propostas aptas, escolha com alçada, confirmação
da OC, recebimento parcial, encerramento de saldo e aceite físico.
`regras.situacoes[6]`: estoque reservado; `[12]`: fornecedor bloqueado;
`regras.analises_profundas[1]`: solicitado/recebido/aceito/faturado independentes;
`regras.invariantes[1]`: não aumentar estoque duas vezes pelo mesmo recebimento.
`conexoes.conexoes[5]`: Compras→Estoque; `[8]`: Estoque→Contábil;
`[15]`: Patrimônio→Manutenção. `importacoes.catalogo[7,10,11,25]`: preços,
compras, fornecedores, patrimônio. `telas_padrao.tipos_de_tela[6]`: calendário.
`submodulos.itens[196..212]` detalha WMS; `[213..226]` patrimônio;
`[240..242]` produção, qualidade, manutenção.

Reutilizar `financeiro.service.gerar_titulos`, `titulos_da_origem`,
`cancelar_titulos_da_origem`; negociar com A a ligação pedido/recebimento/fatura
para evitar dupla obrigação. Usar `contabil.service.lancar`, `PartidaDados` e
`estornar_origem` para custos/ajustes. Migração das alçadas de compras requer
interface do workflow A, sem reimplementar delegação. Importadores precisam
registro na central pela lane A, delegando validações aos serviços C.

## Primeiro bloco proposto, depois da lane B

Recebimento parcial da OC (ERP-0046/0049/0050/0065/0069): confirmar OC;
conferir quantidade aceita/avariada; aceitar com chave idempotente; lançar estoque
uma vez; preservar saldo restante; encerrar saldo com justificativa, sem
recebimento fictício; manter dimensão faturada independente. Testar 100 solicitados,
60 aceitos, 40 encerrados, duplicidade, excesso, empresa incorreta e rollback.
Em seguida reserva física/inventário, patrimônio+manutenção, qualidade e produção.
