# Casos de teste para tentar quebrar o sistema

Casos escolhidos por terem mais chance de achar defeito. Para cada um: o que fazer, o que o sistema **deve**
fazer e o que observar. Se o comportamento for diferente do esperado, é defeito. Registre o número do caso, a
tela, os dados usados, a mensagem e um print.

Severidade de cada falha:

| Nível | Quando usar |
|---|---|
| **S1** | perde ou corrompe dado, ou deixa ver dado de outra empresa |
| **S2** | cálculo errado, regra de negócio furada |
| **S3** | mensagem ruim, tela travada sem perda de dado |
| **S4** | estética |

Regra geral: um erro de negócio deve aparecer como mensagem clara em português, dizendo o que fazer. Mensagem
técnica (traceback, "Internal Server Error", tela branca) é defeito, mesmo quando a operação foi corretamente
recusada.

---

## 1. Entrada de dados

| # | Caso | Esperado | Observar |
|---|---|---|---|
| E01 | CPF com dígito errado (`123.456.789-00`) num cliente | Recusa: CPF inválido | Aceita com e sem máscara |
| E02 | CNPJ alfanumérico válido (`12.ABC.345/01DE-35`) | Aceita e grava sem máscara | Busca pelo CNPJ com máscara também acha |
| E03 | CNPJ com letras minúsculas | Normaliza ou recusa com mensagem | Não pode gravar duplicado em caixa diferente |
| E04 | Contribuinte do ICMS sem inscrição estadual | Recusa | — |
| E05 | IE com dígito errado (`110.042.490.115` em SP) | Recusa | — |
| E06 | GTIN com dígito errado (`7891000315508`) | Recusa | — |
| E07 | Produto sem NCM | Recusa | — |
| E08 | Nome com 300 caracteres, emoji ou acentos (`Ação & Cia 🚀`) | Recusa pelo tamanho ou grava e exibe igual | Acentos não podem virar `?` na NF-e, no PDF nem no CSV |
| E09 | Valor negativo em preço, quantidade, juros ou desconto | Recusa | — |
| E10 | Valor com 3 ou mais casas (`10,005`) | Arredonda meio para cima (10,01) ou recusa | Soma das parcelas = total da nota, centavo a centavo |
| E11 | Quantidade zero num item | Recusa | — |
| E12 | Data impossível (31/02) ou ano com 5 dígitos | Recusa no campo | — |
| E13 | Vencimento anterior à emissão | Recusa ou alerta | — |
| E14 | Campo obrigatório só com espaços | Recusa como vazio | — |
| E15 | Colar texto com quebra de linha num campo de uma linha | Grava sem quebrar a tela | Relatórios e CSV continuam alinhados |
| E16 | Separador decimal: `1.000,50` e `1000.50` | O sistema interpreta igual nos dois, ou a tela indica o formato | Valor gravado = R$ 1.000,50 |

## 2. Regras de negócio que devem barrar

| # | Caso | Esperado |
|---|---|---|
| R01 | Faturar pedido de compra sem aprovar | Recusa: exige aprovação |
| R02 | Faturar mais que o saldo pendente do pedido | Recusa: saldo pendente |
| R03 | Mesma nota do fornecedor duas vezes (mesma chave) | Recusa: "já foi lançada" |
| R04 | Chave de acesso de outro número de nota ou de outro CNPJ | Recusa |
| R05 | Vender sem estoque em tipo que não permite negativo | Recusa: "Estoque insuficiente" |
| R06 | Pedido acima do limite de crédito do cliente | Recusa: "Limite de crédito" |
| R07 | Cliente com título vencido (bloqueio por atraso) | Recusa ou pede liberação |
| R08 | Desconto acima do máximo do vendedor | Recusa |
| R09 | Cancelar NF que tem devolução ativa | Recusa |
| R10 | Cancelar com motivo curto ("x") | Recusa |
| R11 | Cancelar documento de período fiscal fechado | Recusa: período fechado |
| R12 | Lançamento contábil desbalanceado ou em conta sintética | Recusa |
| R13 | Lançar em mês contábil fechado | Recusa |
| R14 | Fechar o mês com meses anteriores abertos | Recusa: fechamento sequencial |
| R15 | Depreciação fora de sequência | Recusa |
| R16 | Folha mensal com adiantamento aberto | Recusa |
| R17 | Férias começando 2 dias antes de feriado ou DSR | Recusa (CLT art. 134) |
| R18 | Férias fracionadas com nenhum período de 14+ dias | Recusa |
| R19 | Funcionário com salário abaixo do mínimo, menor de 16 anos, insalubridade + periculosidade, experiência > 90 dias | Recusa cada um |
| R20 | Acordo juntando títulos de clientes diferentes | Recusa |
| R21 | Adiantamento compensando mais que o saldo | Recusa |
| R22 | Baixa com data anterior à emissão do título | Recusa |
| R23 | Lote bancário misturando pagar e receber | Recusa |
| R24 | Natureza financeira de receita num título a pagar | Recusa |
| R25 | NF-e registrada numa OC do Compras escriturada de novo na fila do Fiscal com tipo que movimenta estoque | Recusa (evita estoque e título em dobro) |
| R26 | Aprovação de compra pelo próprio solicitante quando o processo exige segregação | Recusa |
| R27 | Mesmo aprovador votando duas vezes na alçada | Recusa |
| R28 | Chamado de serviço pulando etapa (ABERTO → RESOLVIDO) | Recusa: transição não permitida |
| R29 | Regra fiscal com CFOP de entrada numa saída, ou CST 20 sem redução | Recusa |

## 3. Duplicidade e concorrência

| # | Caso | Esperado | Observar |
|---|---|---|---|
| C01 | Clique duplo rápido em **Salvar**, **Faturar** ou **Baixar** | Um só registro, uma só baixa | Número de nota pulado ou título duplicado é S1 |
| C02 | Mesmo pedido em duas abas; faturar nas duas | A segunda recusa (saldo já atendido) | Estoque não pode baixar duas vezes |
| C03 | Dois usuários alterando o mesmo cadastro ao mesmo tempo | O último grava ou o segundo recebe aviso | Nenhum campo misturado |
| C04 | Importar o mesmo arquivo duas vezes | Aviso de arquivo idêntico; nada duplicado | — |
| C05 | Reexecutar uma importação que parou no meio | Só as linhas que faltavam entram | — |
| C06 | API pública: o mesmo POST com a mesma `Idempotency-Key` | Devolve o mesmo resultado sem criar outro | — |
| C07 | Retorno bancário importado duas vezes | Segunda vez não baixa de novo | — |
| C08 | Mesmo XML de NF-e duas vezes na fila (avulso e dentro de ZIP) | Recusa o repetido | — |
| C09 | Rodar a mesma rotina agendada duas vezes seguidas | Segunda rodada não repete o que já fez | Escalonamento de SLA, régua, Pix |

## 4. Permissão e isolamento (os mais graves)

| # | Caso | Esperado |
|---|---|---|
| P01 | Usuário sem permissão digitando a URL da tela direto (ex.: `/financeiro/pagar`) | Tela vazia ou aviso; a API responde 403 |
| P02 | Usuário de uma filial trocando o `X-Filial-Id` para outra filial não liberada (no DevTools) | Recusa ou 404; nunca mostra dados |
| P03 | Abrir `/api/<recurso>/<id>` com um id de outra coligada | 404 |
| P04 | Vendedor tentando aprovar o próprio pedido | Recusa (perfil sem "aprovar") |
| P05 | Remover o perfil de um usuário logado | Próxima ação dele é recusada |
| P06 | Usuário inativado com sessão aberta | Sessão cai na próxima requisição |
| P07 | Token antigo depois do logout | 401 |
| P08 | Link público de assinatura ou verificação com o código alterado em 1 caractere | "Não encontrado"; nunca outro documento |
| P09 | Portal externo (cliente/fornecedor): token do portal chamando uma rota interna | 401/403 |
| P10 | Portal externo: trocar o id da nota ou do título na URL para um de outro cliente | 404 |
| P11 | Consultas SQL: `DELETE`, `UPDATE`, `DROP` ou `;` com segundo comando | Recusa: só leitura |
| P12 | Exportar relatório e conferir se aparece CPF/salário para quem não tem permissão | Dado mascarado ou ausente |
| P13 | Consultas SQL: `SELECT tablename FROM pg_tables`, `pg_class`, `pg_stat_user_tables`, `pg_roles`, `information_schema.tables` ou `sqlite_master` | "Consulta a catálogos do banco não é permitida" |
| P14 | Consultas SQL: `SELECT * FROM usuarios`, `usuario_acessos`, `sessoes` ou uma tabela com segredo (ex.: `ptl_contas`, `seg_mfa`) — inclusive como administrador | "Tabela protegida: …" |
| P15 | Consultas SQL, usuário sem `SEG_USUARIOS` nem `CONSULTAS_SEGURANCA`: `SELECT * FROM vw_usuario_acessos` (também numa consulta salva por outro usuário) | "Tabela protegida: vw_usuario_acessos"; a visão não aparece no dicionário nem no "Montar JOIN" |
| P16 | Consultas SQL, usuário com `SEG_USUARIOS` consultar: `SELECT * FROM vw_usuarios` | Linhas sem `senha_hash`, tentativas, bloqueio ou tokens |
| P17 | Dicionário de dados (painel lateral ou `SELECT * FROM vw_dicionario_colunas`): procurar `senha_hash`, `segredo`, `token` ou uma tabela protegida | Não aparece; módulos sem permissão do usuário também não aparecem no painel |
| P18 | "Montar JOIN" entre uma tabela permitida e `usuarios` (ou entre tabelas sem chave em comum) | Recusa com mensagem (422), sem montar cláusula |
| P19 | Editar o SQL de uma consulta salva e clicar Executar sem salvar | Aviso "alterações não salvas — executando o texto do editor"; o resultado é do texto do editor, com as mesmas recusas (`DELETE`, catálogo, tabela protegida) |
| P20 | Editar a consulta 01 (título e SQL), Salvar e Executar | Mesmo código e mesmo registro; executa o SQL novo; resultado e erro anteriores somem ao editar e ao salvar |

## 5. Sessão e senha

| # | Caso | Esperado |
|---|---|---|
| S01 | Errar a senha 5 vezes | Bloqueio por 15 min com mensagem; o administrador pode desbloquear |
| S02 | Ficar 60 min parado e clicar | "Sessão encerrada por inatividade" → login, sem perder o que já foi salvo |
| S03 | Preencher um formulário longo, esperar a sessão cair e salvar | Mensagem clara; observar se o digitado se perde (S3) |
| S04 | Repetir uma das 5 últimas senhas | Recusa |
| S05 | Senha sem número ou sem maiúscula | Recusa dizendo a regra |
| S06 | Duas sessões do mesmo usuário em navegadores diferentes | Funciona, ou a política limita; "Usuários conectados" mostra as duas |
| S07 | Recarregar a página (F5) no meio de um cadastro | Volta logado, sem duplicar nada |

## 6. Datas, períodos e calendário

| # | Caso | Esperado |
|---|---|---|
| D01 | Vencimento num sábado, domingo ou feriado | Prorroga para o dia útil, ou mostra o dia útil, conforme a condição |
| D02 | Parcelas com "30 dias" a partir de 31/01 | Datas coerentes (fim de fevereiro), sem erro |
| D03 | Ano bissexto: 29/02 em vencimento, férias e depreciação | Sem erro |
| D04 | Virada de ano: título de dezembro baixado em janeiro | Lançamento no período certo |
| D05 | SLA de chamado aberto na sexta às 17h com 2h úteis | Prazo na segunda 9h (pula fim de semana e feriado) |
| D06 | Fuso: documento emitido às 23h30 | Fica no dia certo (horário de Manaus/Brasília) em livros e relatórios |
| D07 | Competência futura em importação de folha histórica | Recusa |

## 7. Cálculos para conferir com calculadora

| # | Caso | Conferência |
|---|---|---|
| K01 | Compra de 200 × R$ 30,00 com ICMS 18% | Custo unitário = (6.000 − 1.080 − 81,18 − 373,92) ÷ 200 = R$ 22,3245 |
| K02 | Venda interestadual para não contribuinte em MG | ICMS 12% = 120; DIFAL 73,17; FCP 21,46 |
| K03 | Faturamento parcial com frete | Frete rateado proporcionalmente (60% de R$ 30,00 = R$ 18,00) |
| K04 | Parcelamento em 3 de R$ 100,00 | 33,33 + 33,33 + 33,34; o centavo fica numa parcela só |
| K05 | INSS de salário R$ 6.500,00 (tabela progressiva 2026) | R$ 711,51 |
| K06 | Hora extra de 10h com salário R$ 3.000,00 | 3.000 ÷ 220 × 1,5 × 10 = R$ 204,55, mais DSR |
| K07 | Férias de 20 dias + 10 de abono | 1/3 constitucional sobre as férias; pagamento 2 dias antes |
| K08 | Rescisão sem justa causa | Aviso 30 + 3 dias por ano; multa FGTS 40% |
| K09 | Depreciação de R$ 12.000,00 a 10% a.a. | R$ 100,00 por mês |
| K10 | Baixa de R$ 1.000,00 com R$ 10,00 de juros | D fornecedor 1.000; D juros 10; C banco 1.010 |
| K11 | Balancete depois de tudo | Soma das contas de nível 1 = 0 |

## 8. Arquivos e importação

| # | Caso | Esperado |
|---|---|---|
| A01 | CSV salvo no Excel (ANSI/Latin-1) com acentos | Acentos corretos, ou mensagem pedindo UTF-8 |
| A02 | CSV com `,` em vez de `;` | Detecta, ou dá uma mensagem clara |
| A03 | Planilha com colunas em outra ordem ou nomes diferentes | O mapeamento resolve |
| A04 | Arquivo vazio; só cabeçalho; 50.000 linhas | Mensagem; o sistema não trava |
| A05 | XML de NF-e malformado, cortado ou de outra filial | Recusa com o motivo |
| A06 | ZIP com XMLs, PDF e pastas misturados | Processa os XMLs e ignora o resto, listando o que ignorou |
| A07 | OFX de outro banco ou de outra conta | Recusa ou alerta de conta divergente |
| A08 | Retorno CNAB com ocorrência de rejeição | Pagamento marcado como rejeitado, com o motivo; não baixa o título |
| A09 | Upload de arquivo `.exe` renomeado para `.pdf` na biblioteca de documentos | Recusa, ou guarda sem executar |
| A10 | Reverter uma carga depois que um título dela teve baixa | Reversão bloqueada só naquela linha, com o motivo |

## 9. Navegação e interface

| # | Caso | Esperado |
|---|---|---|
| N01 | Botão **Voltar** do navegador no meio de um fluxo | Não duplica nem perde dado |
| N02 | Abrir a mesma tela em duas abas com filiais diferentes | Cada aba respeita a filial escolhida, ou o sistema avisa |
| N03 | Tela de celular (largura 375 px) | Menu e tabelas usáveis, sem rolagem lateral |
| N04 | Lista com mais de 1.000 registros | Paginação ou filtro; não trava |
| N05 | Zoom 200% no navegador | Nada sobreposto |
| N06 | Teclado só: Tab, Enter e Esc nos formulários | Navegação e envio funcionam |

## 10. Integrações e operação

| # | Caso | Esperado |
|---|---|---|
| I01 | NF-e em modo REAL sem certificado ou com o certificado vencido | Mensagem clara; nota fica pendente, sem número perdido |
| I02 | SMTP desligado | O aviso fica na central de notificações; nada quebra |
| I03 | Webhook de saída para um endereço fora do ar | Novas tentativas e depois dead-letter; o negócio já gravado não volta atrás |
| I04 | Webhook de entrada com assinatura HMAC errada | 401; nada processado |
| I05 | Conector de importação com a senha do banco legado errada | Execução registrada como erro; as outras rotinas seguem |
| I06 | Parar o backend (`docker compose stop backend`) com a tela aberta e clicar | Mensagem de indisponibilidade; ao voltar, segue normal |
| I07 | Reiniciar o Postgres no meio de uma operação | A operação falha inteira (sem meio-termo) e pode ser refeita |

---

## 11. Regras da v5/v6 (IJP One)

Casos para tentar furar as regras acrescentadas na v5/v6. O passo a passo de cada área está nas fases 12.B a 12.O
do [roteiro manual](roteiro-teste-manual.md).

### 11.1 Segregação ("quem pede não aprova")

| # | Caso | Esperado | Severidade se falhar |
|---|---|---|---|
| V01 | Pedir aumento de limite de crédito e aprovar com o mesmo usuário | 403 | S1 |
| V02 | Subir o limite de crédito editando o cadastro do cliente | Recusa: só por solicitação | S1 |
| V03 | Pedir exceção de crédito e aprovar com o mesmo usuário | 403 | S1 |
| V04 | Usar a mesma exceção de crédito em dois pedidos | Segundo pedido barrado | S2 |
| V05 | Bloquear pagamento de um título e liberar com o mesmo usuário | 403 | S1 |
| V06 | Homologar/publicar o próprio pedido de cadastro (caixa de entrada) | 403 | S2 |
| V07 | Aprovar a própria proposta de saneamento ou de mudança organizacional | 403 | S2 |
| V08 | Publicar a própria regra de qualidade de cadastro ou regra do configurador | 403 | S2 |
| V09 | Criar delegação em que você é o substituto de outra pessoa | 403 (autodelegação) | S1 |
| V10 | Delegação com limite acima da alçada do titular | Recusa | S1 |

### 11.2 Nada se perde, nada se sobrescreve

| # | Caso | Esperado | Severidade |
|---|---|---|---|
| V11 | Importar com "atualizar" um cliente homologado com e-mail diferente | E-mail não muda; aparece em Conflitos de dados | S1 |
| V12 | Vincular uma chave de outro sistema já ligada a outro cliente | Recusa: só por saneamento aprovado | S1 |
| V13 | Excluir delegação que já vigorou | Recusa; revogar mantém histórico | S2 |
| V14 | Editar regra fiscal publicada | Recusa: criar nova versão | S2 |
| V15 | Revisar OC confirmada aumentando preço | Recusa: novo pedido ou aditivo | S2 |
| V16 | Alterar ordem de um lote bancário aprovado e gerar remessa | Recusa: conteúdo mudou | S1 |
| V17 | Reabrir período contábil pela tela de períodos | Recusa: usar Reabrir com motivo | S2 |
| V18 | Simular atraso no IJP Intelligence e conferir o compromisso | Prazo do compromisso inalterado | S1 |

### 11.3 Evidência e pré-condições

| # | Caso | Esperado | Severidade |
|---|---|---|---|
| V19 | Concluir compromisso de entrega/instalação sem evidência | Recusa | S2 |
| V20 | Cumprir obrigação contratual sem evidência | Recusa | S2 |
| V21 | Concluir OS de manutenção sem teste funcional e inspeção final | Recusa | S2 |
| V22 | Encerrar NC de fornecimento sem decidir a mercadoria | Não há como encerrar | S2 |
| V23 | Entregar obrigação acessória sem recibo | Recusa | S2 |
| V24 | Retransmitir NF-e rejeitada com o mesmo XML | Recusa: corrigir a causa | S2 |
| V25 | Fechar contabilidade forçando com conciliação pendente | Recusa | S1 |
| V26 | Atualizar localização no inventário de patrimônio sem evidência | Recusa | S3 |
| V27 | Adjudicar proposta marcada "não conforme" | Recusa | S2 |
| V28 | Proposta pelo portal do fornecedor sem o documento exigido pela categoria | Recusa citando o documento | S2 |

### 11.4 Estoque, prazo e cálculo

| # | Caso | Esperado | Severidade |
|---|---|---|---|
| V29 | Saldo de produto só em endereço de quarentena | Disponível = 0 | S1 |
| V30 | Transferir de quarentena para picking | Recusa | S1 |
| V31 | Devolver venda e consultar o saldo | Volta ao físico, bloqueado até a inspeção | S1 |
| V32 | Consolidar requisições do mesmo produto em CX e UN sem conversão | Recusa | S2 |
| V33 | Rateio de outra regra sobre o mesmo centro de origem na mesma competência | Recusa | S2 |
| V34 | Promessa CTP sem estoque nem OC confirmada | Sem data firme; aprovar recusa | S2 |
| V35 | Aprovar promessa calculada há mais de 24 h | Recusa: recalcular | S3 |
| V36 | Configurar persiana com acabamento de outra coleção ou motor sem controle | Erros por opção com sugestão | S3 |
| V37 | Enviar "preco" na configuração do produto | Recusa: sem override | S2 |

### 11.5 Exposição de dados

| # | Caso | Esperado | Severidade |
|---|---|---|---|
| V38 | Abrir o link público do passaporte digital | Sem fornecedor, pedido, NF ou dado pessoal | S1 |
| V39 | Fornecedor A consultar NC ou proposta do fornecedor B pelo portal (trocando o ID na URL) | 404 | S1 |
| V40 | Solicitante abrir o próprio chamado de serviço interno | Não vê anotações internas nem campos confidenciais | S1 |
| V41 | Comprador abrir o mapa de RFQ com envelope fechado antes da abertura | Preços ocultos | S1 |
| V42 | Usuário sem a ação "custo" abrir o configurador | Custo não aparece | S2 |
| V43 | Confirmar vínculo entre sistemas com critério "nome similar" | Recusa | S2 |

---

## Como registrar um defeito

```
Caso: R05
Tela: Vendas → Pedidos e notas de venda
Usuário/perfil: vendedor.teste (VENDEDOR)
Dados: produto 1001, 5 un., tipo 2.2.01, cliente Construtora Alfa
Esperado: recusa "Estoque insuficiente"
Obtido: nota concluída e estoque ficou -5
Severidade: S2
Print: anexo
```
