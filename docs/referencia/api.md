# Referência da API

1046 rotas em 29 módulos. Gerado por `backend/tools/gerar_referencia.py` a partir do código.

A API pública para sistemas externos fica em `/api/v1` e autentica por `X-API-Key`. As demais rotas autenticam por `Authorization: Bearer <token>` (obtido em `POST /api/auth/login`) e aceitam `X-Coligada-Id` e `X-Filial-Id`. A coluna Permissão mostra `RECURSO:ação` (sem ação = inferida pelo método: GET consultar, POST incluir, PUT alterar, DELETE excluir).

## app

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/cadastros/classificacoes-fiscais` | FIS_REGRAS |  |
| POST | `/api/cadastros/classificacoes-fiscais` | FIS_REGRAS |  |
| DELETE | `/api/cadastros/classificacoes-fiscais/{id}` | FIS_REGRAS |  |
| GET | `/api/cadastros/classificacoes-fiscais/{id}` | FIS_REGRAS |  |
| PUT | `/api/cadastros/classificacoes-fiscais/{id}` | FIS_REGRAS |  |
| GET | `/api/cadastros/colecoes` | CAD_PRODUTOS |  |
| POST | `/api/cadastros/colecoes` | CAD_PRODUTOS |  |
| DELETE | `/api/cadastros/colecoes/{id}` | CAD_PRODUTOS |  |
| GET | `/api/cadastros/colecoes/{id}` | CAD_PRODUTOS |  |
| PUT | `/api/cadastros/colecoes/{id}` | CAD_PRODUTOS |  |
| GET | `/api/cadastros/condicoes-pagamento` | CAD_AUXILIARES |  |
| POST | `/api/cadastros/condicoes-pagamento` | CAD_AUXILIARES |  |
| DELETE | `/api/cadastros/condicoes-pagamento/{id}` | CAD_AUXILIARES |  |
| GET | `/api/cadastros/condicoes-pagamento/{id}` | CAD_AUXILIARES |  |
| PUT | `/api/cadastros/condicoes-pagamento/{id}` | CAD_AUXILIARES |  |
| GET | `/api/cadastros/familias` | CAD_PRODUTOS |  |
| POST | `/api/cadastros/familias` | CAD_PRODUTOS |  |
| DELETE | `/api/cadastros/familias/{id}` | CAD_PRODUTOS |  |
| GET | `/api/cadastros/familias/{id}` | CAD_PRODUTOS |  |
| PUT | `/api/cadastros/familias/{id}` | CAD_PRODUTOS |  |
| GET | `/api/cadastros/grupos-estoque` | CAD_PRODUTOS |  |
| POST | `/api/cadastros/grupos-estoque` | CAD_PRODUTOS |  |
| DELETE | `/api/cadastros/grupos-estoque/{id}` | CAD_PRODUTOS |  |
| GET | `/api/cadastros/grupos-estoque/{id}` | CAD_PRODUTOS |  |
| PUT | `/api/cadastros/grupos-estoque/{id}` | CAD_PRODUTOS |  |
| GET | `/api/cadastros/grupos-parceiro` | CAD_AUXILIARES |  |
| POST | `/api/cadastros/grupos-parceiro` | CAD_AUXILIARES |  |
| DELETE | `/api/cadastros/grupos-parceiro/{id}` | CAD_AUXILIARES |  |
| GET | `/api/cadastros/grupos-parceiro/{id}` | CAD_AUXILIARES |  |
| PUT | `/api/cadastros/grupos-parceiro/{id}` | CAD_AUXILIARES |  |
| GET | `/api/cadastros/marcas` | CAD_PRODUTOS |  |
| POST | `/api/cadastros/marcas` | CAD_PRODUTOS |  |
| DELETE | `/api/cadastros/marcas/{id}` | CAD_PRODUTOS |  |
| GET | `/api/cadastros/marcas/{id}` | CAD_PRODUTOS |  |
| PUT | `/api/cadastros/marcas/{id}` | CAD_PRODUTOS |  |
| GET | `/api/cadastros/naturezas` | CAD_AUXILIARES |  |
| POST | `/api/cadastros/naturezas` | CAD_AUXILIARES |  |
| DELETE | `/api/cadastros/naturezas/{id}` | CAD_AUXILIARES |  |
| GET | `/api/cadastros/naturezas/{id}` | CAD_AUXILIARES |  |
| PUT | `/api/cadastros/naturezas/{id}` | CAD_AUXILIARES |  |
| GET | `/api/cadastros/parceiros` | CAD_PARCEIROS |  |
| POST | `/api/cadastros/parceiros` | CAD_PARCEIROS |  |
| DELETE | `/api/cadastros/parceiros/{id}` | CAD_PARCEIROS |  |
| GET | `/api/cadastros/parceiros/{id}` | CAD_PARCEIROS |  |
| PUT | `/api/cadastros/parceiros/{id}` | CAD_PARCEIROS |  |
| GET | `/api/cadastros/produtos` | CAD_PRODUTOS |  |
| POST | `/api/cadastros/produtos` | CAD_PRODUTOS |  |
| GET | `/api/cadastros/produtos-fornecedor` | CAD_PRODUTOS |  |
| POST | `/api/cadastros/produtos-fornecedor` | CAD_PRODUTOS |  |
| DELETE | `/api/cadastros/produtos-fornecedor/{id}` | CAD_PRODUTOS |  |
| GET | `/api/cadastros/produtos-fornecedor/{id}` | CAD_PRODUTOS |  |
| PUT | `/api/cadastros/produtos-fornecedor/{id}` | CAD_PRODUTOS |  |
| DELETE | `/api/cadastros/produtos/{id}` | CAD_PRODUTOS |  |
| GET | `/api/cadastros/produtos/{id}` | CAD_PRODUTOS |  |
| PUT | `/api/cadastros/produtos/{id}` | CAD_PRODUTOS |  |
| GET | `/api/cadastros/regioes` | CAD_AUXILIARES |  |
| POST | `/api/cadastros/regioes` | CAD_AUXILIARES |  |
| DELETE | `/api/cadastros/regioes/{id}` | CAD_AUXILIARES |  |
| GET | `/api/cadastros/regioes/{id}` | CAD_AUXILIARES |  |
| PUT | `/api/cadastros/regioes/{id}` | CAD_AUXILIARES |  |
| GET | `/api/cadastros/unidades` | CAD_PRODUTOS |  |
| POST | `/api/cadastros/unidades` | CAD_PRODUTOS |  |
| DELETE | `/api/cadastros/unidades/{id}` | CAD_PRODUTOS |  |
| GET | `/api/cadastros/unidades/{id}` | CAD_PRODUTOS |  |
| PUT | `/api/cadastros/unidades/{id}` | CAD_PRODUTOS |  |
| GET | `/api/cadastros/vendedores` | CAD_AUXILIARES |  |
| POST | `/api/cadastros/vendedores` | CAD_AUXILIARES |  |
| DELETE | `/api/cadastros/vendedores/{id}` | CAD_AUXILIARES |  |
| GET | `/api/cadastros/vendedores/{id}` | CAD_AUXILIARES |  |
| PUT | `/api/cadastros/vendedores/{id}` | CAD_AUXILIARES |  |
| GET | `/api/compras/alcadas` | CMP_ALCADAS |  |
| POST | `/api/compras/alcadas` | CMP_ALCADAS |  |
| DELETE | `/api/compras/alcadas/{id}` | CMP_ALCADAS |  |
| GET | `/api/compras/alcadas/{id}` | CMP_ALCADAS |  |
| PUT | `/api/compras/alcadas/{id}` | CMP_ALCADAS |  |
| GET | `/api/contabil/centros-custo` | CTB_PLANO |  |
| POST | `/api/contabil/centros-custo` | CTB_PLANO |  |
| DELETE | `/api/contabil/centros-custo/{id}` | CTB_PLANO |  |
| GET | `/api/contabil/centros-custo/{id}` | CTB_PLANO |  |
| PUT | `/api/contabil/centros-custo/{id}` | CTB_PLANO |  |
| GET | `/api/contabil/eventos` | CTB_PARAMETROS |  |
| POST | `/api/contabil/eventos` | CTB_PARAMETROS |  |
| DELETE | `/api/contabil/eventos/{id}` | CTB_PARAMETROS |  |
| GET | `/api/contabil/eventos/{id}` | CTB_PARAMETROS |  |
| PUT | `/api/contabil/eventos/{id}` | CTB_PARAMETROS |  |
| GET | `/api/contabil/historicos` | CTB_PLANO |  |
| POST | `/api/contabil/historicos` | CTB_PLANO |  |
| DELETE | `/api/contabil/historicos/{id}` | CTB_PLANO |  |
| GET | `/api/contabil/historicos/{id}` | CTB_PLANO |  |
| PUT | `/api/contabil/historicos/{id}` | CTB_PLANO |  |
| GET | `/api/filiais` | CFG_FILIAIS |  |
| POST | `/api/filiais` | CFG_FILIAIS |  |
| DELETE | `/api/filiais/{id}` | CFG_FILIAIS |  |
| GET | `/api/filiais/{id}` | CFG_FILIAIS |  |
| PUT | `/api/filiais/{id}` | CFG_FILIAIS |  |
| GET | `/api/financeiro/tipos-documento` | FIN_PARAMETROS |  |
| POST | `/api/financeiro/tipos-documento` | FIN_PARAMETROS |  |
| DELETE | `/api/financeiro/tipos-documento/{id}` | FIN_PARAMETROS |  |
| GET | `/api/financeiro/tipos-documento/{id}` | FIN_PARAMETROS |  |
| PUT | `/api/financeiro/tipos-documento/{id}` | FIN_PARAMETROS |  |
| GET | `/api/fiscal/regras` | FIS_REGRAS |  |
| POST | `/api/fiscal/regras` | FIS_REGRAS |  |
| DELETE | `/api/fiscal/regras/{id}` | FIS_REGRAS |  |
| GET | `/api/fiscal/regras/{id}` | FIS_REGRAS |  |
| PUT | `/api/fiscal/regras/{id}` | FIS_REGRAS |  |
| GET | `/api/folha/cargos` | RH_CADASTROS |  |
| POST | `/api/folha/cargos` | RH_CADASTROS |  |
| DELETE | `/api/folha/cargos/{id}` | RH_CADASTROS |  |
| GET | `/api/folha/cargos/{id}` | RH_CADASTROS |  |
| PUT | `/api/folha/cargos/{id}` | RH_CADASTROS |  |
| GET | `/api/folha/departamentos` | RH_CADASTROS |  |
| POST | `/api/folha/departamentos` | RH_CADASTROS |  |
| DELETE | `/api/folha/departamentos/{id}` | RH_CADASTROS |  |
| GET | `/api/folha/departamentos/{id}` | RH_CADASTROS |  |
| PUT | `/api/folha/departamentos/{id}` | RH_CADASTROS |  |
| GET | `/api/folha/feriados` | RH_CADASTROS |  |
| POST | `/api/folha/feriados` | RH_CADASTROS |  |
| DELETE | `/api/folha/feriados/{id}` | RH_CADASTROS |  |
| GET | `/api/folha/feriados/{id}` | RH_CADASTROS |  |
| PUT | `/api/folha/feriados/{id}` | RH_CADASTROS |  |
| GET | `/api/health` | autenticado |  |
| GET | `/api/patrimonio/grupos` | PAT_GRUPOS |  |
| POST | `/api/patrimonio/grupos` | PAT_GRUPOS |  |
| DELETE | `/api/patrimonio/grupos/{id}` | PAT_GRUPOS |  |
| GET | `/api/patrimonio/grupos/{id}` | PAT_GRUPOS |  |
| PUT | `/api/patrimonio/grupos/{id}` | PAT_GRUPOS |  |

## atlas

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/atlas/campos` | ATLAS:consultar | Contrato de campos: busca por nome/campo de API, filtrando por domínio, obrigatoriedade, controle e entidade. |
| GET | `/api/atlas/dominios` | ATLAS:consultar |  |
| GET | `/api/atlas/entidades` | ATLAS:consultar | Entidades que os campos referenciam — a base do modelo de dados e das chaves de relacionamento. |
| GET | `/api/atlas/exportar` | ATLAS:exportar | Contrato de campos (filtrado) em Excel, CSV ou PDF — as 18 colunas de especificação por ocorrência. |
| GET | `/api/atlas/referencias` | ATLAS:consultar |  |
| GET | `/api/atlas/referencias/cobertura` | ATLAS:consultar | O que de cada caderno já existe no sistema: situação, lane dona, rota e lacuna por item. |
| GET | `/api/atlas/referencias/{nome}` | ATLAS:consultar |  |
| GET | `/api/atlas/resumo` | ATLAS:consultar | Totais do catálogo, distribuição dos campos e quanto das telas já existe no sistema. |
| GET | `/api/atlas/situacoes` | ATLAS:consultar |  |
| GET | `/api/atlas/telas` | ATLAS:consultar |  |
| GET | `/api/atlas/telas/{tela_id}` | ATLAS:consultar |  |
| DELETE | `/api/atlas/telas/{tela_id}/anotacao` | ATLAS:alterar |  |
| PUT | `/api/atlas/telas/{tela_id}/anotacao` | ATLAS:alterar |  |

## bancario

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| POST | `/api/bancario/canais/boletos/ler` | BAN_PAGAMENTOS:consultar |  |
| GET | `/api/bancario/canais/credenciais` | BAN_CANAIS:consultar |  |
| POST | `/api/bancario/canais/credenciais` | BAN_CANAIS:incluir |  |
| PUT | `/api/bancario/canais/credenciais/{id}` | BAN_CANAIS:alterar |  |
| POST | `/api/bancario/canais/credenciais/{id}/coletar-retornos` | BAN_CANAIS:alterar |  |
| POST | `/api/bancario/canais/credenciais/{id}/sincronizar` | BAN_CANAIS:alterar |  |
| POST | `/api/bancario/canais/credenciais/{id}/testar` | BAN_CANAIS:alterar |  |
| GET | `/api/bancario/canais/credenciais/{id}/trilha` | BAN_CANAIS:consultar |  |
| POST | `/api/bancario/canais/lotes/{id}/transmitir-api` | BAN_PAGAMENTOS:alterar |  |
| POST | `/api/bancario/canais/ordens/{id}/consultar` | BAN_PAGAMENTOS:consultar |  |
| POST | `/api/bancario/canais/pix/{id}/consultar-psp` | COB_PIX:consultar |  |
| POST | `/api/bancario/canais/pix/{id}/registrar-psp` | COB_PIX:incluir |  |
| GET | `/api/bancario/conciliacao` | FIN_EXTRATO |  |
| POST | `/api/bancario/conciliacao/linhas/{id}/conciliar` | FIN_EXTRATO:conciliar |  |
| POST | `/api/bancario/conciliacao/linhas/{id}/desconciliar` | FIN_EXTRATO:conciliar |  |
| POST | `/api/bancario/conciliacao/linhas/{id}/ignorar` | FIN_EXTRATO:conciliar |  |
| POST | `/api/bancario/conciliacao/linhas/{id}/lancar` | FIN_EXTRATO:incluir |  |
| POST | `/api/bancario/conciliacao/sugeridos` | FIN_EXTRATO:conciliar |  |
| POST | `/api/bancario/conciliar` | BAN_PAGAMENTOS:conciliar |  |
| GET | `/api/bancario/convenios` | BAN_CONVENIOS:consultar |  |
| POST | `/api/bancario/convenios` | BAN_CONVENIOS:incluir |  |
| PUT | `/api/bancario/convenios/{id}` | BAN_CONVENIOS:alterar |  |
| GET | `/api/bancario/elegiveis` | BAN_PAGAMENTOS:consultar | Títulos que podem entrar em lote na data alvo, com os impedimentos de cada um. |
| GET | `/api/bancario/extratos` | FIN_EXTRATO |  |
| POST | `/api/bancario/extratos/ofx` | FIN_EXTRATO:conciliar |  |
| GET | `/api/bancario/favorecidos` | BAN_CONVENIOS:consultar |  |
| POST | `/api/bancario/favorecidos` | BAN_CONVENIOS:incluir | Nasce PENDENTE: nenhum pagamento sai para favorecido sem aprovação e titularidade conferida. |
| PUT | `/api/bancario/favorecidos/{id}` | BAN_CONVENIOS:alterar |  |
| POST | `/api/bancario/favorecidos/{id}/aprovar` | BAN_CONVENIOS:aprovar |  |
| POST | `/api/bancario/favorecidos/{id}/bloquear` | BAN_CONVENIOS:aprovar |  |
| GET | `/api/bancario/lotes` | BAN_PAGAMENTOS:consultar |  |
| POST | `/api/bancario/lotes` | BAN_PAGAMENTOS:incluir |  |
| GET | `/api/bancario/lotes/{id}` | BAN_PAGAMENTOS:consultar |  |
| POST | `/api/bancario/lotes/{id}/autorizar` | BAN_PAGAMENTOS:aprovar |  |
| POST | `/api/bancario/lotes/{id}/cancelar` | BAN_PAGAMENTOS:cancelar |  |
| POST | `/api/bancario/lotes/{id}/enviar-aprovacao` | BAN_PAGAMENTOS:incluir |  |
| POST | `/api/bancario/lotes/{id}/remessa` | BAN_PAGAMENTOS:incluir |  |
| GET | `/api/bancario/monitor` | BAN_PAGAMENTOS:consultar |  |
| GET | `/api/bancario/ordens` | BAN_PAGAMENTOS:consultar |  |
| GET | `/api/bancario/ordens/{id}` | BAN_PAGAMENTOS:consultar |  |
| POST | `/api/bancario/ordens/{id}/cancelar` | BAN_PAGAMENTOS:cancelar |  |
| GET | `/api/bancario/ordens/{id}/comprovante` | BAN_PAGAMENTOS:consultar | PDF do comprovante; só para ordem com liquidação confirmada pelo banco. |
| POST | `/api/bancario/ordens/{id}/consultar` | BAN_PAGAMENTOS:consultar |  |
| POST | `/api/bancario/ordens/{id}/liquidar` | BAN_PAGAMENTOS:aprovar | Confirmação de liquidação com evidência: é o que autoriza a baixa do título. |
| POST | `/api/bancario/ordens/{id}/reprocessar` | BAN_PAGAMENTOS:incluir |  |
| GET | `/api/bancario/remessas` | BAN_PAGAMENTOS:consultar |  |
| GET | `/api/bancario/remessas/{id}/arquivo` | BAN_PAGAMENTOS:consultar | O arquivo CNAB como ele será enviado ao banco (240 posições por linha). |
| POST | `/api/bancario/remessas/{id}/transmitir` | BAN_PAGAMENTOS:transmitir | Transmite ao banco. Não baixa título nenhum: envio não é pagamento. |
| GET | `/api/bancario/retornos` | BAN_PAGAMENTOS:consultar |  |
| POST | `/api/bancario/retornos` | BAN_PAGAMENTOS:importar |  |

## cadastros

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/cadastros/classificacoes-fiscais/consulta` | FIS_REGRAS:consultar |  |
| GET | `/api/cadastros/classificacoes-fiscais/pendencias` | FIS_REGRAS:consultar |  |
| GET | `/api/cadastros/classificacoes-fiscais/{id}/ufs` | FIS_REGRAS:consultar |  |
| PUT | `/api/cadastros/classificacoes-fiscais/{id}/ufs` | FIS_REGRAS:alterar |  |
| POST | `/api/cadastros/clientes/bloqueios/{id}/desbloquear` | CAD_CREDITO:excluir |  |
| POST | `/api/cadastros/clientes/{id}/bloqueios` | CAD_CREDITO:incluir |  |
| GET | `/api/cadastros/clientes/{id}/credito` | CAD_CREDITO:consultar |  |
| PUT | `/api/cadastros/clientes/{id}/limites-condicao` | CAD_CREDITO:alterar |  |
| PUT | `/api/cadastros/clientes/{id}/perfil` | CAD_CREDITO:alterar |  |
| DELETE | `/api/cadastros/contatos/{id}` | CAD_PARCEIROS:alterar |  |
| PUT | `/api/cadastros/contatos/{id}` | CAD_PARCEIROS:alterar |  |
| GET | `/api/cadastros/conversoes` | CAD_PRODUTOS:consultar |  |
| POST | `/api/cadastros/conversoes` | CAD_PRODUTOS:incluir |  |
| DELETE | `/api/cadastros/conversoes/{id}` | CAD_PRODUTOS:excluir |  |
| GET | `/api/cadastros/credito/parametros` | CAD_CREDITO:consultar |  |
| PUT | `/api/cadastros/credito/parametros` | CAD_CREDITO:alterar |  |
| DELETE | `/api/cadastros/enderecos/{id}` | CAD_PARCEIROS:alterar |  |
| PUT | `/api/cadastros/enderecos/{id}` | CAD_PARCEIROS:alterar |  |
| GET | `/api/cadastros/fornecedores/documentos-vencendo` | CAD_HOMOLOGACAO:consultar |  |
| DELETE | `/api/cadastros/fornecedores/documentos/{id}` | CAD_HOMOLOGACAO:excluir |  |
| GET | `/api/cadastros/fornecedores/documentos/{id}/arquivo` | CAD_HOMOLOGACAO:consultar |  |
| POST | `/api/cadastros/fornecedores/{id}/avaliacoes` | CAD_HOMOLOGACAO:incluir |  |
| POST | `/api/cadastros/fornecedores/{id}/documentos` | CAD_HOMOLOGACAO:incluir |  |
| GET | `/api/cadastros/fornecedores/{id}/ficha` | CAD_HOMOLOGACAO:consultar |  |
| PUT | `/api/cadastros/fornecedores/{id}/homologacao` | CAD_HOMOLOGACAO:alterar |  |
| POST | `/api/cadastros/fornecedores/{id}/homologacao/situacao` | CAD_HOMOLOGACAO:aprovar |  |
| PUT | `/api/cadastros/grupos-parceiro/{id}/limite` | CAD_CREDITO:alterar |  |
| GET | `/api/cadastros/marcas/{id}/imagem` | CAD_PRODUTOS:consultar |  |
| POST | `/api/cadastros/marcas/{id}/imagem` | CAD_PRODUTOS:alterar |  |
| GET | `/api/cadastros/marcas/{id}/produtos` | CAD_PRODUTOS:consultar |  |
| GET | `/api/cadastros/parceiros/{id}/contatos` | CAD_PARCEIROS:consultar |  |
| POST | `/api/cadastros/parceiros/{id}/contatos` | CAD_PARCEIROS:alterar |  |
| GET | `/api/cadastros/parceiros/{id}/enderecos` | CAD_PARCEIROS:consultar |  |
| POST | `/api/cadastros/parceiros/{id}/enderecos` | CAD_PARCEIROS:alterar |  |
| GET | `/api/cadastros/parceiros/{id}/enderecos/{tipo}` | CAD_PARCEIROS:consultar |  |
| DELETE | `/api/cadastros/produtos/imagens/{id}` | CAD_PRODUTOS:alterar |  |
| GET | `/api/cadastros/produtos/imagens/{id}` | CAD_PRODUTOS:consultar |  |
| GET | `/api/cadastros/produtos/{id}/classificacao` | CAD_PRODUTOS:consultar |  |
| PUT | `/api/cadastros/produtos/{id}/classificacao` | CAD_PRODUTOS:alterar |  |
| GET | `/api/cadastros/produtos/{id}/ficha-tecnica` | CAD_PRODUTOS:consultar |  |
| PUT | `/api/cadastros/produtos/{id}/ficha-tecnica` | CAD_PRODUTOS:alterar |  |
| POST | `/api/cadastros/produtos/{id}/imagens` | CAD_PRODUTOS:alterar |  |
| POST | `/api/cadastros/produtos/{id}/variantes` | CAD_PRODUTOS:alterar |  |
| DELETE | `/api/cadastros/produtos/{id}/variantes/{variante_produto_id}` | CAD_PRODUTOS:alterar |  |
| GET | `/api/cadastros/unidades/converter` | CAD_PRODUTOS:consultar |  |
| POST | `/api/cadastros/unidades/padrao` | CAD_PRODUTOS:incluir |  |
| GET | `/api/cadastros/unidades/sem-cadastro` | CAD_PRODUTOS:consultar |  |

## cobranca

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/cobranca/adquirentes` | COB_CARTOES |  |
| POST | `/api/cobranca/adquirentes` | COB_CARTOES |  |
| PUT | `/api/cobranca/adquirentes/{id}` | COB_CARTOES |  |
| GET | `/api/cobranca/boletos` | COB_BOLETOS |  |
| POST | `/api/cobranca/boletos` | COB_BOLETOS |  |
| POST | `/api/cobranca/boletos/lote` | COB_BOLETOS:incluir | Emite um boleto por título; cada título é independente (os recusados voltam com o motivo). |
| POST | `/api/cobranca/boletos/{id}/baixa` | COB_BOLETOS:cancelar |  |
| GET | `/api/cobranca/cartoes/agenda` | COB_CARTOES |  |
| POST | `/api/cobranca/cartoes/liquidar` | COB_CARTOES:baixar |  |
| GET | `/api/cobranca/cartoes/vendas` | COB_CARTOES |  |
| POST | `/api/cobranca/cartoes/vendas` | COB_CARTOES:incluir |  |
| POST | `/api/cobranca/cartoes/vendas/{id}/cancelar` | COB_CARTOES:cancelar |  |
| GET | `/api/cobranca/convenios` | COB_CONVENIOS |  |
| POST | `/api/cobranca/convenios` | COB_CONVENIOS |  |
| PUT | `/api/cobranca/convenios/{id}` | COB_CONVENIOS |  |
| POST | `/api/cobranca/convenios/{id}/remessa` | COB_BOLETOS:transmitir |  |
| POST | `/api/cobranca/convenios/{id}/retorno` | COB_BOLETOS:importar |  |
| POST | `/api/cobranca/convenios/{id}/retorno-simulado` | COB_BOLETOS:importar | Só em homologação: monta um retorno CNAB 400 com as ocorrências pedidas e processa como se viesse do banco. |
| POST | `/api/cobranca/ler-boleto` | COB_BOLETOS | Confere a linha digitável de um boleto a pagar: banco, valor, vencimento e dígitos verificadores. |
| GET | `/api/cobranca/monitor` | COB_BOLETOS |  |
| GET | `/api/cobranca/pix` | COB_PIX |  |
| POST | `/api/cobranca/pix` | COB_PIX |  |
| POST | `/api/cobranca/pix/{id}/confirmar` | COB_PIX:baixar | Confirmação manual com o endToEndId do comprovante, quando o webhook do PSP não está configurado. |
| POST | `/api/cobranca/pix/{id}/remover` | COB_PIX:cancelar |  |
| GET | `/api/cobranca/remessas` | COB_BOLETOS |  |
| GET | `/api/cobranca/remessas/{id}/arquivo` | COB_BOLETOS |  |
| POST | `/api/cobranca/remessas/{id}/transmitida` | COB_BOLETOS:transmitir |  |
| GET | `/api/cobranca/retornos` | COB_BOLETOS |  |
| POST | `/api/v1/cobranca/pix/webhook` | autenticado | Notificação de Pix recebido (formato do webhook Pix do Bacen). Cada endToEndId é processado uma vez. |

## compras

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/compras/ordens/{id}/exportar` | CMP_COTACOES:consultar |  |
| GET | `/api/compras/requisicoes` | CMP_COTACOES:consultar |  |
| POST | `/api/compras/requisicoes` | CMP_COTACOES:incluir |  |
| DELETE | `/api/compras/requisicoes/{id}` | CMP_COTACOES:excluir |  |
| GET | `/api/compras/requisicoes/{id}` | CMP_COTACOES:consultar |  |
| PUT | `/api/compras/requisicoes/{id}` | CMP_COTACOES:alterar |  |
| POST | `/api/compras/requisicoes/{id}/aprovar` | CMP_COTACOES:aprovar |  |
| POST | `/api/compras/requisicoes/{id}/cancelar` | CMP_COTACOES:cancelar |  |
| POST | `/api/compras/requisicoes/{id}/concluir` | CMP_COTACOES:concluir |  |
| POST | `/api/compras/requisicoes/{id}/cotacoes` | CMP_COTACOES:alterar |  |
| DELETE | `/api/compras/requisicoes/{id}/cotacoes/{cotacao_id}` | CMP_COTACOES:alterar |  |
| POST | `/api/compras/requisicoes/{id}/cotacoes/{cotacao_id}/vencedora` | CMP_COTACOES:alterar |  |
| POST | `/api/compras/requisicoes/{id}/ordem` | CMP_COTACOES:emitir |  |
| POST | `/api/compras/requisicoes/{id}/reabrir` | CMP_COTACOES:reabrir |  |
| POST | `/api/compras/requisicoes/{id}/reprovar` | CMP_COTACOES:aprovar |  |
| POST | `/api/compras/requisicoes/{id}/submeter` | CMP_COTACOES:incluir |  |

## consultas

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/consultas-sql` | CONSULTAS_SQL:consultar |  |
| POST | `/api/consultas-sql` | CONSULTAS_SQL:incluir |  |
| POST | `/api/consultas-sql/testar` | CONSULTAS_SQL:incluir |  |
| DELETE | `/api/consultas-sql/{id}` | CONSULTAS_SQL:excluir |  |
| PUT | `/api/consultas-sql/{id}` | CONSULTAS_SQL:alterar |  |
| POST | `/api/consultas-sql/{id}/executar` | CONSULTAS_SQL:executar |  |
| GET | `/api/cubos` | CUBOS:consultar |  |
| GET | `/api/cubos-visoes` | CUBOS:consultar |  |
| POST | `/api/cubos-visoes` | CUBOS:incluir |  |
| DELETE | `/api/cubos-visoes/{id}` | CUBOS:excluir |  |
| GET | `/api/cubos/{chave}` | CUBOS:consultar |  |
| POST | `/api/cubos/{chave}/executar` | CUBOS:executar |  |
| POST | `/api/relatorios/exportar` | RELATORIOS:exportar |  |

## contabil

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| POST | `/api/contabil/apuracao-resultado` | CTB_PERIODOS |  |
| GET | `/api/contabil/balancete` | CTB_RELATORIOS |  |
| GET | `/api/contabil/balanco` | CTB_RELATORIOS |  |
| GET | `/api/contabil/competencia` | CTB_LANCAMENTOS:consultar |  |
| POST | `/api/contabil/competencia` | CTB_LANCAMENTOS:incluir |  |
| POST | `/api/contabil/competencia/gerar` | CTB_LANCAMENTOS:incluir |  |
| GET | `/api/contabil/conciliacao` | CTB_RELATORIOS:consultar |  |
| POST | `/api/contabil/conciliacao/justificar` | CTB_PERIODOS:alterar |  |
| POST | `/api/contabil/consolidacao` | CTB_RELATORIOS:consultar |  |
| POST | `/api/contabil/consolidacao/eliminacoes` | CTB_PERIODOS:alterar |  |
| GET | `/api/contabil/consolidacao/espelhos` | CTB_RELATORIOS:consultar |  |
| POST | `/api/contabil/consolidacao/espelhos` | CTB_PERIODOS:alterar |  |
| POST | `/api/contabil/consolidacao/espelhos/{id}/justificar` | CTB_PERIODOS:alterar |  |
| GET | `/api/contabil/contas` | CTB_PLANO |  |
| POST | `/api/contabil/contas` | CTB_PLANO |  |
| DELETE | `/api/contabil/contas/{id}` | CTB_PLANO |  |
| PUT | `/api/contabil/contas/{id}` | CTB_PLANO |  |
| GET | `/api/contabil/dfc` | CTB_RELATORIOS:consultar |  |
| GET | `/api/contabil/diario` | CTB_RELATORIOS:consultar |  |
| GET | `/api/contabil/dimensoes` | CTB_DIMENSOES:consultar |  |
| POST | `/api/contabil/dimensoes` | CTB_DIMENSOES:incluir |  |
| PUT | `/api/contabil/dimensoes/{id}` | CTB_DIMENSOES:alterar |  |
| GET | `/api/contabil/dimensoes/{id}/saldos` | CTB_RELATORIOS:consultar |  |
| POST | `/api/contabil/dimensoes/{id}/valores` | CTB_DIMENSOES:incluir |  |
| PUT | `/api/contabil/dimensoes/{id}/valores/{valor_id}` | CTB_DIMENSOES:alterar |  |
| GET | `/api/contabil/dmpl` | CTB_RELATORIOS:consultar |  |
| GET | `/api/contabil/dre` | CTB_RELATORIOS |  |
| GET | `/api/contabil/drill` | CTB_RELATORIOS:consultar |  |
| POST | `/api/contabil/ecd` | CTB_RELATORIOS:consultar |  |
| GET | `/api/contabil/eventos-baixa` | CTB_PARAMETROS:consultar |  |
| POST | `/api/contabil/eventos-baixa` | CTB_PARAMETROS:incluir |  |
| DELETE | `/api/contabil/eventos-baixa/{id}` | CTB_PARAMETROS:excluir |  |
| PUT | `/api/contabil/eventos-baixa/{id}` | CTB_PARAMETROS:alterar |  |
| GET | `/api/contabil/fechamento` | CTB_PERIODOS:consultar |  |
| POST | `/api/contabil/fechamento` | CTB_PERIODOS:alterar |  |
| GET | `/api/contabil/lancamentos` | CTB_LANCAMENTOS |  |
| POST | `/api/contabil/lancamentos` | CTB_LANCAMENTOS |  |
| POST | `/api/contabil/lancamentos/{id}/estornar` | CTB_LANCAMENTOS |  |
| GET | `/api/contabil/lancamentos/{id}/origem` | CTB_RELATORIOS:consultar |  |
| GET | `/api/contabil/lotes` | CTB_LANCAMENTOS:consultar |  |
| POST | `/api/contabil/lotes` | CTB_LANCAMENTOS:incluir |  |
| POST | `/api/contabil/lotes/{id}/cancelar` | CTB_LANCAMENTOS:incluir |  |
| POST | `/api/contabil/lotes/{id}/conferir` | CTB_LANCAMENTOS:incluir |  |
| POST | `/api/contabil/lotes/{id}/efetivar` | CTB_LANCAMENTOS:incluir |  |
| POST | `/api/contabil/lotes/{id}/estornar` | CTB_LANCAMENTOS:estornar |  |
| GET | `/api/contabil/orcado-realizado` | CTB_ORCAMENTO |  |
| GET | `/api/contabil/orcamentos` | CTB_ORCAMENTO |  |
| PUT | `/api/contabil/orcamentos` | CTB_ORCAMENTO |  |
| GET | `/api/contabil/painel` | CTB_RELATORIOS:consultar |  |
| GET | `/api/contabil/parametros` | CTB_PARAMETROS |  |
| PUT | `/api/contabil/parametros` | CTB_PARAMETROS |  |
| GET | `/api/contabil/periodos` | CTB_PERIODOS |  |
| PUT | `/api/contabil/periodos` | CTB_PERIODOS |  |
| GET | `/api/contabil/periodos/reaberturas` | CTB_PERIODOS:consultar |  |
| POST | `/api/contabil/periodos/reabrir` | CTB_PERIODOS:alterar |  |
| GET | `/api/contabil/razao` | CTB_RELATORIOS |  |
| GET | `/api/contabil/receitas` | CTB_RECEITAS:consultar |  |
| POST | `/api/contabil/receitas` | CTB_RECEITAS:incluir |  |
| POST | `/api/contabil/receitas/reconhecer-competencia` | CTB_RECEITAS:alterar |  |
| GET | `/api/contabil/receitas/{id}` | CTB_RECEITAS:consultar |  |
| POST | `/api/contabil/receitas/{id}/cancelar` | CTB_RECEITAS:excluir |  |
| POST | `/api/contabil/receitas/{id}/faturar` | CTB_RECEITAS:alterar |  |
| POST | `/api/contabil/receitas/{id}/obrigacoes/{obrigacao_id}` | CTB_RECEITAS:alterar |  |
| POST | `/api/contabil/receitas/{id}/reconhecer` | CTB_RECEITAS:alterar |  |

## controladoria

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/controladoria/capex` | CTL_CAPEX:consultar |  |
| POST | `/api/controladoria/capex` | CTL_CAPEX:incluir |  |
| PUT | `/api/controladoria/capex/{id}` | CTL_CAPEX:alterar |  |
| POST | `/api/controladoria/capex/{id}/fase` | CTL_CAPEX:aprovar |  |
| GET | `/api/controladoria/indicadores` | CTL_INDICADORES:consultar |  |
| POST | `/api/controladoria/indicadores` | CTL_INDICADORES:incluir |  |
| PUT | `/api/controladoria/indicadores/{id}/metas` | CTL_INDICADORES:alterar |  |
| GET | `/api/controladoria/propostas` | CTL_ORCAMENTO:consultar |  |
| POST | `/api/controladoria/propostas` | CTL_ORCAMENTO:incluir |  |
| POST | `/api/controladoria/propostas/{id}/decidir` | CTL_ORCAMENTO:aprovar |  |
| POST | `/api/controladoria/propostas/{id}/enviar` | CTL_ORCAMENTO:incluir |  |
| GET | `/api/controladoria/rateios` | CTL_RATEIOS:consultar |  |
| POST | `/api/controladoria/rateios` | CTL_RATEIOS:incluir |  |
| DELETE | `/api/controladoria/rateios/execucoes/{id}` | CTL_RATEIOS:excluir |  |
| POST | `/api/controladoria/rateios/{id}/executar` | CTL_RATEIOS:incluir |  |
| POST | `/api/controladoria/remanejamentos/{id}/decidir` | CTL_ORCAMENTO:aprovar |  |
| GET | `/api/controladoria/rentabilidade` | CTL_ORCAMENTO:consultar |  |
| GET | `/api/controladoria/versoes` | CTL_ORCAMENTO:consultar |  |
| POST | `/api/controladoria/versoes` | CTL_ORCAMENTO:incluir |  |
| GET | `/api/controladoria/versoes/{id}/acompanhamento` | CTL_ORCAMENTO:consultar |  |
| POST | `/api/controladoria/versoes/{id}/aprovar` | CTL_ORCAMENTO:aprovar |  |
| POST | `/api/controladoria/versoes/{id}/copiar` | CTL_ORCAMENTO:incluir |  |
| GET | `/api/controladoria/versoes/{id}/forecast` | CTL_ORCAMENTO:consultar |  |
| GET | `/api/controladoria/versoes/{id}/linhas` | CTL_ORCAMENTO:consultar |  |
| PUT | `/api/controladoria/versoes/{id}/linhas` | CTL_ORCAMENTO:alterar |  |
| GET | `/api/controladoria/versoes/{id}/remanejamentos` | CTL_ORCAMENTO:consultar |  |
| POST | `/api/controladoria/versoes/{id}/remanejamentos` | CTL_ORCAMENTO:incluir |  |

## core

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/coligadas` | CFG_COLIGADAS |  |
| POST | `/api/coligadas` | autenticado |  |
| PUT | `/api/coligadas/{id}` | autenticado |  |
| POST | `/api/coligadas/{id}/filiais` | autenticado | Cadastra filial em qualquer coligada — inclusive a primeira, quando ainda não há filial para dar contexto. |

## corporativo

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/corporativo/calendario` | CORP_CALENDARIO:consultar |  |
| POST | `/api/corporativo/calendario/datas` | CORP_CALENDARIO:incluir |  |
| DELETE | `/api/corporativo/calendario/datas/{id}` | CORP_CALENDARIO:excluir |  |
| GET | `/api/corporativo/calendario/dia-util` | CORP_CALENDARIO:consultar |  |
| GET | `/api/corporativo/calendario/expediente/{filial_id}` | CORP_CALENDARIO:consultar |  |
| PUT | `/api/corporativo/calendario/expediente/{filial_id}` | CORP_CALENDARIO:alterar |  |
| GET | `/api/corporativo/cambio/converter` | CORP_MOEDAS:consultar |  |
| GET | `/api/corporativo/centros-resultado` | CORP_UNIDADES:consultar |  |
| POST | `/api/corporativo/centros-resultado` | CORP_UNIDADES:incluir |  |
| PUT | `/api/corporativo/centros-resultado/{id}` | CORP_UNIDADES:alterar |  |
| GET | `/api/corporativo/centros-resultado/{id}/desempenho` | CORP_UNIDADES:consultar |  |
| GET | `/api/corporativo/cotacoes` | CORP_MOEDAS:consultar |  |
| POST | `/api/corporativo/cotacoes` | CORP_MOEDAS:incluir |  |
| POST | `/api/corporativo/cotacoes/importar` | CORP_MOEDAS:incluir |  |
| POST | `/api/corporativo/cotacoes/{moeda}/bcb` | CORP_MOEDAS:incluir |  |
| GET | `/api/corporativo/grupos` | CORP_GRUPOS:consultar |  |
| POST | `/api/corporativo/grupos` | CORP_GRUPOS:incluir |  |
| PUT | `/api/corporativo/grupos/{id}` | CORP_GRUPOS:alterar |  |
| GET | `/api/corporativo/grupos/{id}/consolidacao` | CORP_GRUPOS:consultar |  |
| GET | `/api/corporativo/minhas-politicas` | autenticado |  |
| GET | `/api/corporativo/moedas` | CORP_MOEDAS:consultar |  |
| POST | `/api/corporativo/moedas` | CORP_MOEDAS:incluir |  |
| PUT | `/api/corporativo/moedas/{id}` | CORP_MOEDAS:alterar |  |
| GET | `/api/corporativo/organograma` | CORP_ORGANOGRAMA:consultar |  |
| POST | `/api/corporativo/organograma` | CORP_ORGANOGRAMA:incluir |  |
| GET | `/api/corporativo/organograma/superior/{usuario_id}` | CORP_ORGANOGRAMA:consultar |  |
| PUT | `/api/corporativo/organograma/{id}` | CORP_ORGANOGRAMA:alterar |  |
| GET | `/api/corporativo/organograma/{id}/cadeia` | CORP_ORGANOGRAMA:consultar |  |
| GET | `/api/corporativo/politicas` | CORP_POLITICAS:consultar |  |
| POST | `/api/corporativo/politicas` | CORP_POLITICAS:incluir |  |
| PUT | `/api/corporativo/politicas/{id}` | CORP_POLITICAS:alterar |  |
| POST | `/api/corporativo/politicas/{id}/ciencia` | autenticado |  |
| GET | `/api/corporativo/politicas/{id}/ciencias` | CORP_POLITICAS:consultar |  |
| POST | `/api/corporativo/politicas/{id}/revogar` | CORP_POLITICAS:aprovar |  |
| POST | `/api/corporativo/politicas/{id}/versoes` | CORP_POLITICAS:alterar |  |
| GET | `/api/corporativo/politicas/{id}/versoes/{revisao}/anexo` | autenticado |  |
| POST | `/api/corporativo/politicas/{id}/versoes/{revisao}/anexo` | CORP_POLITICAS:alterar |  |
| POST | `/api/corporativo/politicas/{id}/versoes/{revisao}/decidir` | CORP_POLITICAS:aprovar |  |
| POST | `/api/corporativo/politicas/{id}/versoes/{revisao}/enviar` | CORP_POLITICAS:alterar |  |
| GET | `/api/corporativo/sequencias` | CORP_SEQUENCIAS:consultar |  |
| DELETE | `/api/corporativo/sequencias/reservas/{id}` | CORP_SEQUENCIAS:excluir |  |
| POST | `/api/corporativo/sequencias/{escopo}/avancar` | CORP_SEQUENCIAS:alterar |  |
| PUT | `/api/corporativo/sequencias/{escopo}/config` | CORP_SEQUENCIAS:alterar |  |
| POST | `/api/corporativo/sequencias/{escopo}/reservas` | CORP_SEQUENCIAS:incluir |  |
| GET | `/api/corporativo/unidades` | CORP_UNIDADES:consultar |  |
| POST | `/api/corporativo/unidades` | CORP_UNIDADES:incluir |  |
| PUT | `/api/corporativo/unidades/{id}` | CORP_UNIDADES:alterar |  |

## dashboard

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/dashboard` | PAINEL:consultar |  |

## documentos

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/documentos` | DOC_DOCUMENTOS:consultar |  |
| POST | `/api/documentos` | DOC_DOCUMENTOS:incluir |  |
| GET | `/api/documentos/usuarios-elegiveis` | DOC_DOCUMENTOS:gerenciar |  |
| GET | `/api/documentos/{id}` | DOC_DOCUMENTOS:consultar |  |
| PUT | `/api/documentos/{id}` | DOC_DOCUMENTOS:alterar |  |
| PUT | `/api/documentos/{id}/acessos` | DOC_DOCUMENTOS:gerenciar |  |
| DELETE | `/api/documentos/{id}/acessos/{usuario_id}` | DOC_DOCUMENTOS:gerenciar |  |
| POST | `/api/documentos/{id}/decisao/{acao}` | DOC_DOCUMENTOS:aprovar |  |
| POST | `/api/documentos/{id}/gestao/{acao}` | DOC_DOCUMENTOS:gerenciar |  |
| PUT | `/api/documentos/{id}/retencao` | DOC_DOCUMENTOS:gerenciar |  |
| POST | `/api/documentos/{id}/revisar` | DOC_DOCUMENTOS:alterar |  |
| POST | `/api/documentos/{id}/versoes` | DOC_DOCUMENTOS:alterar |  |
| GET | `/api/documentos/{id}/versoes/{numero}/arquivo` | DOC_DOCUMENTOS:baixar |  |

## estoque

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/estoque/kardex` | autenticado |  |
| GET | `/api/estoque/locais` | autenticado |  |
| POST | `/api/estoque/locais` | autenticado |  |
| DELETE | `/api/estoque/locais/{id}` | autenticado |  |
| PUT | `/api/estoque/locais/{id}` | autenticado |  |
| GET | `/api/estoque/saldos` | autenticado |  |

## financeiro

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/financeiro/acordos` | FIN_TITULOS |  |
| POST | `/api/financeiro/acordos` | FIN_TITULOS |  |
| POST | `/api/financeiro/acordos/{id}/cancelar` | FIN_TITULOS:acordo |  |
| POST | `/api/financeiro/baixas-lote` | FIN_TITULOS |  |
| POST | `/api/financeiro/baixas/{id}/estornar` | FIN_TITULOS |  |
| GET | `/api/financeiro/contas` | FIN_CONTAS |  |
| POST | `/api/financeiro/contas` | FIN_CONTAS |  |
| DELETE | `/api/financeiro/contas/{id}` | FIN_CONTAS |  |
| PUT | `/api/financeiro/contas/{id}` | FIN_CONTAS |  |
| PUT | `/api/financeiro/contas/{id}/fechamento` | FIN_CONTAS:fechar | Trava de caixa: impede lançamentos, baixas e estornos até a data informada. |
| GET | `/api/financeiro/extrato` | FIN_EXTRATO |  |
| GET | `/api/financeiro/fluxo-caixa` | FIN_FLUXO |  |
| GET | `/api/financeiro/movimentos` | FIN_EXTRATO |  |
| POST | `/api/financeiro/movimentos` | FIN_EXTRATO |  |
| POST | `/api/financeiro/movimentos/{id}/compensar` | FIN_EXTRATO:conciliar |  |
| POST | `/api/financeiro/movimentos/{id}/conciliar` | FIN_EXTRATO |  |
| POST | `/api/financeiro/movimentos/{id}/estornar` | FIN_EXTRATO |  |
| GET | `/api/financeiro/parametros` | FIN_PARAMETROS |  |
| PUT | `/api/financeiro/parametros` | FIN_PARAMETROS |  |
| GET | `/api/financeiro/titulos` | FIN_TITULOS |  |
| POST | `/api/financeiro/titulos` | FIN_TITULOS |  |
| POST | `/api/financeiro/titulos/agrupar` | FIN_TITULOS:incluir |  |
| DELETE | `/api/financeiro/titulos/anexos/{id}` | FIN_TITULOS:alterar |  |
| GET | `/api/financeiro/titulos/anexos/{id}` | FIN_TITULOS |  |
| GET | `/api/financeiro/titulos/duplicidades` | FIN_TITULOS |  |
| POST | `/api/financeiro/titulos/duplicidades/{id}/resolver` | FIN_TITULOS:alterar |  |
| POST | `/api/financeiro/titulos/importar` | FIN_TITULOS:importar |  |
| GET | `/api/financeiro/titulos/resumo` | FIN_TITULOS |  |
| GET | `/api/financeiro/titulos/{id}` | FIN_TITULOS |  |
| PUT | `/api/financeiro/titulos/{id}` | FIN_TITULOS |  |
| GET | `/api/financeiro/titulos/{id}/adiantamentos` | FIN_TITULOS |  |
| POST | `/api/financeiro/titulos/{id}/anexos` | FIN_TITULOS:alterar |  |
| POST | `/api/financeiro/titulos/{id}/aprovar` | FIN_TITULOS:aprovar |  |
| POST | `/api/financeiro/titulos/{id}/baixas` | FIN_TITULOS |  |
| POST | `/api/financeiro/titulos/{id}/cancelar` | FIN_TITULOS |  |
| POST | `/api/financeiro/titulos/{id}/compensar-adiantamento` | FIN_TITULOS:baixar |  |
| PUT | `/api/financeiro/titulos/{id}/complemento` | FIN_TITULOS:alterar |  |
| PATCH | `/api/financeiro/titulos/{id}/datas` | FIN_TITULOS:alterar |  |
| POST | `/api/financeiro/titulos/{id}/desmembrar` | FIN_TITULOS:incluir |  |
| POST | `/api/financeiro/titulos/{id}/duplicar` | FIN_TITULOS:incluir |  |
| GET | `/api/financeiro/titulos/{id}/ficha` | FIN_TITULOS |  |
| POST | `/api/financeiro/titulos/{id}/reprovar` | FIN_TITULOS:aprovar |  |
| GET | `/api/financeiro/titulos/{id}/simular-baixa` | FIN_TITULOS |  |
| POST | `/api/financeiro/transferencias` | FIN_EXTRATO |  |

## financeiro_gestao

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/financeiro/adiantamentos` | FIN_TITULOS | Adiantamentos pagos/recebidos com saldo ainda não alocado a títulos. |
| POST | `/api/financeiro/adiantamentos/{id}/devolucao` | FIN_TITULOS:baixar |  |
| GET | `/api/financeiro/aging` | FIN_TITULOS |  |
| POST | `/api/financeiro/alocacoes` | FIN_TITULOS:baixar | Baixa os títulos pela alocação sugerida, com um único lançamento no extrato (o valor que entrou). |
| POST | `/api/financeiro/alocacoes/simular` | FIN_TITULOS |  |
| GET | `/api/financeiro/aprovacoes` | FIN_TITULOS |  |
| POST | `/api/financeiro/aprovacoes` | FIN_TITULOS |  |
| POST | `/api/financeiro/aprovacoes/{id}/cancelar` | FIN_TITULOS |  |
| POST | `/api/financeiro/aprovacoes/{id}/executar` | FIN_APROVACOES:aprovar |  |
| POST | `/api/financeiro/aprovacoes/{id}/reprovar` | FIN_APROVACOES:aprovar |  |
| POST | `/api/financeiro/caixa/operacoes` | FIN_EXTRATO:transferir |  |
| GET | `/api/financeiro/caixa/{id}/fechamento` | FIN_EXTRATO |  |
| GET | `/api/financeiro/cobranca/carteira` | FIN_COBRANCA |  |
| GET | `/api/financeiro/cobranca/ocorrencias` | FIN_COBRANCA | Por título (histórico de cobrança) ou a agenda: ocorrências com próxima ação até a data. |
| POST | `/api/financeiro/cobranca/ocorrencias` | FIN_COBRANCA:incluir |  |
| GET | `/api/financeiro/emprestimos` | FIN_EMPRESTIMOS |  |
| POST | `/api/financeiro/emprestimos` | FIN_EMPRESTIMOS:incluir |  |
| POST | `/api/financeiro/emprestimos/simular` | FIN_EMPRESTIMOS |  |
| GET | `/api/financeiro/emprestimos/{id}` | FIN_EMPRESTIMOS |  |
| POST | `/api/financeiro/emprestimos/{id}/cancelar` | FIN_EMPRESTIMOS:cancelar |  |
| GET | `/api/financeiro/encontros` | FIN_TITULOS |  |
| POST | `/api/financeiro/encontros` | FIN_TITULOS:baixar |  |
| GET | `/api/financeiro/encontros/sugeridos` | FIN_TITULOS |  |
| POST | `/api/financeiro/encontros/{id}/estornar` | FIN_TITULOS:estornar |  |
| GET | `/api/financeiro/painel` | FIN_TITULOS |  |
| GET | `/api/financeiro/prestacoes` | FIN_PRESTACAO |  |
| POST | `/api/financeiro/prestacoes` | FIN_PRESTACAO:incluir |  |
| GET | `/api/financeiro/prestacoes/{id}` | FIN_PRESTACAO |  |
| POST | `/api/financeiro/prestacoes/{id}/aprovar` | FIN_PRESTACAO:aprovar |  |
| POST | `/api/financeiro/prestacoes/{id}/devolucao` | FIN_PRESTACAO:aprovar |  |
| POST | `/api/financeiro/prestacoes/{id}/enviar` | FIN_PRESTACAO:incluir |  |
| POST | `/api/financeiro/prestacoes/{id}/itens` | FIN_PRESTACAO:incluir |  |
| DELETE | `/api/financeiro/prestacoes/{id}/itens/{item_id}` | FIN_PRESTACAO:incluir |  |
| POST | `/api/financeiro/prestacoes/{id}/reprovar` | FIN_PRESTACAO:aprovar |  |
| GET | `/api/financeiro/programacoes` | FIN_PROGRAMACAO |  |
| POST | `/api/financeiro/programacoes` | FIN_PROGRAMACAO:incluir |  |
| GET | `/api/financeiro/programacoes/agenda` | FIN_PROGRAMACAO |  |
| POST | `/api/financeiro/programacoes/executar-do-dia` | FIN_PROGRAMACAO:executar | Executa tudo o que está programado até a data. Cada programação é independente: uma falha não trava as |
| POST | `/api/financeiro/programacoes/{id}/cancelar` | FIN_PROGRAMACAO:cancelar |  |
| POST | `/api/financeiro/programacoes/{id}/executar` | FIN_PROGRAMACAO:executar |  |
| POST | `/api/financeiro/programacoes/{id}/reprogramar` | FIN_PROGRAMACAO:incluir |  |
| GET | `/api/financeiro/recorrentes` | FIN_RECORRENTES |  |
| POST | `/api/financeiro/recorrentes` | FIN_RECORRENTES:incluir |  |
| POST | `/api/financeiro/recorrentes/gerar` | FIN_RECORRENTES:gerar |  |
| PUT | `/api/financeiro/recorrentes/{id}` | FIN_RECORRENTES:alterar |  |
| POST | `/api/financeiro/renegociacoes/simular` | FIN_TITULOS:acordo |  |

## fiscal

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/fiscal/ajustes` | autenticado |  |
| POST | `/api/fiscal/ajustes` | autenticado |  |
| DELETE | `/api/fiscal/ajustes/{id}` | autenticado |  |
| GET | `/api/fiscal/aliquotas-uf` | autenticado |  |
| PUT | `/api/fiscal/aliquotas-uf` | autenticado |  |
| DELETE | `/api/fiscal/aliquotas-uf/{uf}` | autenticado |  |
| GET | `/api/fiscal/apuracao/{imposto}` | autenticado |  |
| POST | `/api/fiscal/apuracao/{imposto}/fechar` | autenticado |  |
| POST | `/api/fiscal/apuracao/{imposto}/reabrir` | autenticado |  |
| GET | `/api/fiscal/auditoria` | autenticado |  |
| GET | `/api/fiscal/beneficios` | FIS_CONCILIACAO:consultar |  |
| GET | `/api/fiscal/certificados` | autenticado | Lista os certificados das filiais do usuário. Nunca devolve o arquivo nem a senha. |
| POST | `/api/fiscal/certificados` | autenticado | Envia o .pfx (A1). Valida senha, validade e se o CNPJ do certificado é o da filial. |
| DELETE | `/api/fiscal/certificados/{id}` | autenticado |  |
| POST | `/api/fiscal/certificados/{id}/ativar` | autenticado |  |
| GET | `/api/fiscal/complementares` | FIS_COMPLEMENTAR:consultar |  |
| POST | `/api/fiscal/complementares` | FIS_COMPLEMENTAR:incluir |  |
| GET | `/api/fiscal/complementares/{id}/pdf` | FIS_COMPLEMENTAR:consultar |  |
| GET | `/api/fiscal/complementares/{id}/xml` | FIS_COMPLEMENTAR:consultar |  |
| GET | `/api/fiscal/conciliacao/contabil` | FIS_CONCILIACAO:consultar |  |
| GET | `/api/fiscal/conciliacao/estado` | FIS_CONCILIACAO:consultar |  |
| GET | `/api/fiscal/conciliacao/financeiro` | FIS_CONCILIACAO:consultar |  |
| GET | `/api/fiscal/conciliacao/livros` | FIS_CONCILIACAO:consultar |  |
| GET | `/api/fiscal/creditos` | FIS_CONCILIACAO:consultar |  |
| GET | `/api/fiscal/cte` | FIS_CTE:consultar |  |
| POST | `/api/fiscal/cte` | FIS_CTE:incluir |  |
| POST | `/api/fiscal/cte/{id}/cancelar` | FIS_CTE:excluir |  |
| POST | `/api/fiscal/cte/{id}/emitir` | FIS_CTE:incluir |  |
| GET | `/api/fiscal/cte/{id}/pdf` | FIS_CTE:consultar |  |
| GET | `/api/fiscal/cte/{id}/xml` | FIS_CTE:consultar |  |
| POST | `/api/fiscal/devolucoes` | FIS_DEVOLUCOES:incluir |  |
| GET | `/api/fiscal/devolucoes/documento` | FIS_DEVOLUCOES:consultar |  |
| POST | `/api/fiscal/devolucoes/previa` | FIS_DEVOLUCOES:consultar |  |
| GET | `/api/fiscal/difal` | autenticado |  |
| GET | `/api/fiscal/entradas-xml` | FIS_ENTRADAS_XML:consultar |  |
| POST | `/api/fiscal/entradas-xml` | FIS_ENTRADAS_XML:incluir |  |
| POST | `/api/fiscal/entradas-xml/dfe` | FIS_ENTRADAS_XML:incluir |  |
| POST | `/api/fiscal/entradas-xml/{id}/amarrar` | FIS_ENTRADAS_XML:alterar |  |
| POST | `/api/fiscal/entradas-xml/{id}/classificar` | FIS_ENTRADAS_XML:alterar |  |
| POST | `/api/fiscal/entradas-xml/{id}/escriturar` | FIS_ENTRADAS_XML:escriturar |  |
| POST | `/api/fiscal/entradas-xml/{id}/reabrir` | FIS_ENTRADAS_XML:alterar |  |
| POST | `/api/fiscal/entradas-xml/{id}/rejeitar` | FIS_ENTRADAS_XML:alterar |  |
| GET | `/api/fiscal/entradas-xml/{id}/xml` | FIS_ENTRADAS_XML:consultar |  |
| POST | `/api/fiscal/importar-xml` | autenticado |  |
| GET | `/api/fiscal/livro/{operacao}` | autenticado |  |
| GET | `/api/fiscal/malha` | FIS_CONCILIACAO:consultar |  |
| GET | `/api/fiscal/mdfe` | FIS_MDFE:consultar |  |
| POST | `/api/fiscal/mdfe` | FIS_MDFE:incluir |  |
| POST | `/api/fiscal/mdfe/{id}/cancelar` | FIS_MDFE:excluir |  |
| POST | `/api/fiscal/mdfe/{id}/emitir` | FIS_MDFE:incluir |  |
| POST | `/api/fiscal/mdfe/{id}/encerrar` | FIS_MDFE:alterar |  |
| GET | `/api/fiscal/mdfe/{id}/pdf` | FIS_MDFE:consultar |  |
| GET | `/api/fiscal/mdfe/{id}/xml` | FIS_MDFE:consultar |  |
| GET | `/api/fiscal/nfce` | FIS_NFCE:consultar |  |
| GET | `/api/fiscal/nfce/config` | FIS_NFCE:consultar |  |
| PUT | `/api/fiscal/nfce/config` | FIS_NFCE:alterar |  |
| POST | `/api/fiscal/nfce/contingencia/transmitir` | FIS_NFCE:incluir | Envia à SEFAZ as NFC-e emitidas em contingência (prazo legal: até 24 horas). |
| POST | `/api/fiscal/nfce/vendas` | FIS_NFCE:incluir |  |
| GET | `/api/fiscal/nfce/{id}/danfe` | FIS_NFCE:consultar |  |
| GET | `/api/fiscal/nfe` | FIS_NFE:consultar | Monitor de NF-e: situação na SEFAZ de cada documento emitido pelas filiais do usuário. |
| GET | `/api/fiscal/nfe/inutilizacoes` | FIS_NFE:consultar |  |
| POST | `/api/fiscal/nfe/inutilizar` | FIS_NFE:inutilizar |  |
| GET | `/api/fiscal/nfe/status-servico` | FIS_NFE:consultar |  |
| POST | `/api/fiscal/nfe/{id}/cancelar` | FIS_NFE:cancelar | Transmite o evento de cancelamento (110111) e, homologado, reverte o documento no ERP. |
| POST | `/api/fiscal/nfe/{id}/carta-correcao` | FIS_NFE:transmitir | Carta de Correção Eletrônica (evento 110110). Não altera o XML autorizado. |
| POST | `/api/fiscal/nfe/{id}/consultar` | FIS_NFE:consultar |  |
| GET | `/api/fiscal/nfe/{id}/danfe` | FIS_NFE:consultar |  |
| GET | `/api/fiscal/nfe/{id}/eventos` | FIS_NFE:consultar |  |
| POST | `/api/fiscal/nfe/{id}/transmitir` | FIS_NFE:transmitir | Assina a NF-e com o certificado da filial e envia à SEFAZ. Rejeição não é erro: fica registrada. |
| GET | `/api/fiscal/nfe/{id}/xml` | FIS_NFE:consultar |  |
| GET | `/api/fiscal/nfse` | FIS_NFSE:consultar |  |
| POST | `/api/fiscal/nfse` | FIS_NFSE:incluir |  |
| POST | `/api/fiscal/nfse/calcular` | FIS_NFSE:consultar |  |
| POST | `/api/fiscal/nfse/{id}/cancelar` | FIS_NFSE:excluir |  |
| POST | `/api/fiscal/nfse/{id}/emitir` | FIS_NFSE:incluir |  |
| GET | `/api/fiscal/nfse/{id}/pdf` | FIS_NFSE:consultar |  |
| GET | `/api/fiscal/nfse/{id}/xml` | FIS_NFSE:consultar |  |
| GET | `/api/fiscal/obrigacoes-acessorias` | FIS_OBRIGACOES:consultar |  |
| POST | `/api/fiscal/obrigacoes-acessorias` | FIS_OBRIGACOES:incluir |  |
| GET | `/api/fiscal/obrigacoes-acessorias/calendario` | FIS_OBRIGACOES:consultar |  |
| PUT | `/api/fiscal/obrigacoes-acessorias/{id}` | FIS_OBRIGACOES:alterar |  |
| POST | `/api/fiscal/obrigacoes-acessorias/{id}/entregas` | FIS_OBRIGACOES:alterar |  |
| GET | `/api/fiscal/painel` | autenticado |  |
| GET | `/api/fiscal/recebidos` | autenticado |  |
| POST | `/api/fiscal/recebidos/chave` | autenticado |  |
| POST | `/api/fiscal/recebidos/consultar` | autenticado | Busca no Ambiente Nacional os documentos emitidos contra a filial desde o último NSU. |
| POST | `/api/fiscal/recebidos/xml` | autenticado |  |
| POST | `/api/fiscal/recebidos/{id}/manifestar` | autenticado |  |
| GET | `/api/fiscal/recebidos/{id}/xml` | autenticado |  |
| GET | `/api/fiscal/reforma/apuracao` | FIS_REFORMA:consultar | CBS, IBS (UF e município) e IS do mês: débitos das saídas, créditos das entradas, saldo informativo. |
| GET | `/api/fiscal/reforma/classificacoes` | FIS_REFORMA:consultar |  |
| POST | `/api/fiscal/reforma/classificacoes` | FIS_REFORMA:incluir |  |
| DELETE | `/api/fiscal/reforma/classificacoes/{id}` | FIS_REFORMA:excluir |  |
| GET | `/api/fiscal/reforma/parametros` | FIS_REFORMA:consultar |  |
| PUT | `/api/fiscal/reforma/parametros` | FIS_REFORMA:alterar |  |
| GET | `/api/fiscal/reforma/seletivo` | FIS_REFORMA:consultar |  |
| POST | `/api/fiscal/reforma/seletivo` | FIS_REFORMA:incluir |  |
| DELETE | `/api/fiscal/reforma/seletivo/{id}` | FIS_REFORMA:excluir |  |
| GET | `/api/fiscal/regras-entrada` | FIS_ENTRADAS_XML:consultar |  |
| POST | `/api/fiscal/regras-entrada` | FIS_ENTRADAS_XML:incluir |  |
| DELETE | `/api/fiscal/regras-entrada/{id}` | FIS_ENTRADAS_XML:excluir |  |
| PUT | `/api/fiscal/regras-entrada/{id}` | FIS_ENTRADAS_XML:alterar |  |
| GET | `/api/fiscal/regras-retencao` | autenticado |  |
| POST | `/api/fiscal/regras-retencao` | autenticado |  |
| PUT | `/api/fiscal/regras-retencao/{id}` | autenticado |  |
| GET | `/api/fiscal/reinf` | autenticado |  |
| GET | `/api/fiscal/reinf/arquivo` | autenticado |  |
| GET | `/api/fiscal/reinf/lotes` | FIS_SPED:consultar |  |
| POST | `/api/fiscal/reinf/lotes` | FIS_SPED:incluir |  |
| POST | `/api/fiscal/reinf/lotes/{id}/consultar` | FIS_SPED:incluir |  |
| GET | `/api/fiscal/reinf/lotes/{id}/xml` | FIS_SPED:consultar |  |
| GET | `/api/fiscal/remessas` | FIS_REMESSAS:consultar |  |
| POST | `/api/fiscal/remessas/sincronizar` | FIS_REMESSAS:alterar |  |
| GET | `/api/fiscal/retencoes` | autenticado |  |
| POST | `/api/fiscal/retencoes/aplicar` | autenticado |  |
| POST | `/api/fiscal/retencoes/estornar` | autenticado |  |
| GET | `/api/fiscal/retencoes/simular` | autenticado |  |
| GET | `/api/fiscal/retencoes/titulo/{titulo_id}` | autenticado |  |
| POST | `/api/fiscal/simulador` | FIS_REGRAS:consultar | Calcula os tributos como a nota calcularia, sem gravar nada: mesma regra, mesmo motor. |
| POST | `/api/fiscal/sped/efd-contribuicoes` | autenticado |  |
| POST | `/api/fiscal/sped/efd-icms-ipi` | autenticado |  |

## folha

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/folha/eventos` | autenticado |  |
| POST | `/api/folha/eventos` | autenticado |  |
| PUT | `/api/folha/eventos/{id}` | autenticado |  |
| GET | `/api/folha/ferias` | autenticado |  |
| POST | `/api/folha/ferias` | autenticado |  |
| POST | `/api/folha/ferias/{id}/cancelar` | autenticado |  |
| GET | `/api/folha/ferias/{id}/recibo` | autenticado |  |
| GET | `/api/folha/folhas` | autenticado |  |
| POST | `/api/folha/folhas` | autenticado |  |
| POST | `/api/folha/folhas/{id}/fechar` | autenticado |  |
| GET | `/api/folha/folhas/{id}/historico` | autenticado |  |
| GET | `/api/folha/folhas/{id}/holerites` | autenticado |  |
| POST | `/api/folha/folhas/{id}/reabrir` | autenticado |  |
| GET | `/api/folha/folhas/{id}/resumo` | autenticado |  |
| GET | `/api/folha/funcionarios` | autenticado |  |
| POST | `/api/folha/funcionarios` | autenticado |  |
| PUT | `/api/folha/funcionarios/{id}` | autenticado |  |
| GET | `/api/folha/funcionarios/{id}/periodos-ferias` | autenticado |  |
| GET | `/api/folha/identidades` | RH_IDENTIDADES:consultar |  |
| POST | `/api/folha/identidades` | RH_IDENTIDADES:incluir |  |
| GET | `/api/folha/identidades/usuarios` | RH_IDENTIDADES:incluir |  |
| POST | `/api/folha/identidades/{id}/revogar` | RH_IDENTIDADES:revogar |  |
| GET | `/api/folha/lancamentos` | autenticado |  |
| POST | `/api/folha/lancamentos` | autenticado |  |
| DELETE | `/api/folha/lancamentos/{id}` | autenticado |  |
| GET | `/api/folha/movimentacoes` | RH_MOVIMENTACOES:consultar |  |
| POST | `/api/folha/movimentacoes` | RH_MOVIMENTACOES:incluir |  |
| GET | `/api/folha/movimentacoes/{id}` | RH_MOVIMENTACOES:consultar |  |
| PUT | `/api/folha/movimentacoes/{id}` | RH_MOVIMENTACOES:alterar |  |
| POST | `/api/folha/movimentacoes/{id}/aprovar` | RH_MOVIMENTACOES:aprovar |  |
| POST | `/api/folha/movimentacoes/{id}/cancelar` | RH_MOVIMENTACOES:cancelar |  |
| POST | `/api/folha/movimentacoes/{id}/executar` | RH_MOVIMENTACOES:executar |  |
| GET | `/api/folha/rescisoes` | autenticado |  |
| POST | `/api/folha/rescisoes` | autenticado |  |
| DELETE | `/api/folha/rescisoes/{id}` | autenticado |  |
| GET | `/api/folha/rescisoes/{id}/recibo` | autenticado |  |
| GET | `/api/folha/tabelas` | autenticado |  |
| PUT | `/api/folha/tabelas` | autenticado |  |

## formalizacao

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/comercial/dossies` | CML_DOSSIES:consultar |  |
| POST | `/api/comercial/dossies` | CML_DOSSIES:incluir | O dossiê é o vínculo One Stop Shop: um projeto, várias marcas, várias empresas do grupo. |
| GET | `/api/comercial/dossies/{id}` | CML_DOSSIES:consultar | Carteira consolidada do projeto: marcas, empresas, valores, ambientes e formalizações. |
| PUT | `/api/comercial/dossies/{id}/ambientes` | CML_DOSSIES:alterar |  |
| POST | `/api/comercial/execucoes/{id}/aceite` | CML_FORMALIZACOES:alterar |  |
| POST | `/api/comercial/execucoes/{id}/executar` | CML_FORMALIZACOES:alterar | Entrega/montagem executada. Parcial atualiza somente o que foi entregue e aceito. |
| GET | `/api/comercial/fluxos` | CML_ESTRUTURA:consultar | A matriz de fluxo por linha de negócio: caminho, setores e exigências de cada operação. |
| GET | `/api/comercial/formalizacoes` | CML_FORMALIZACOES:consultar |  |
| POST | `/api/comercial/formalizacoes` | CML_FORMALIZACOES:incluir |  |
| GET | `/api/comercial/formalizacoes/{id}` | CML_FORMALIZACOES:consultar | Acompanhamento completo: fluxo, timeline, documentos, pendências, itens e execuções. |
| PUT | `/api/comercial/formalizacoes/{id}` | CML_FORMALIZACOES:alterar |  |
| POST | `/api/comercial/formalizacoes/{id}/aditivo` | CML_FORMALIZACOES:incluir | Aditivo/complementar: nova versão vinculada; o documento original é preservado. |
| POST | `/api/comercial/formalizacoes/{id}/agendamentos` | CML_FORMALIZACOES:alterar |  |
| POST | `/api/comercial/formalizacoes/{id}/aprovar-comercial` | CML_FORMALIZACOES:aprovar |  |
| POST | `/api/comercial/formalizacoes/{id}/aprovar-financeira` | CML_FORMALIZACOES:liberar |  |
| POST | `/api/comercial/formalizacoes/{id}/aprovar-margem` | CML_FORMALIZACOES:aprovar |  |
| POST | `/api/comercial/formalizacoes/{id}/assinar` | CML_FORMALIZACOES:alterar | Assinatura registrada. Em planejados, ela leva para revisão técnica — não para a fábrica. |
| POST | `/api/comercial/formalizacoes/{id}/assistencia` | CML_FORMALIZACOES:alterar |  |
| POST | `/api/comercial/formalizacoes/{id}/cancelar` | CML_FORMALIZACOES:cancelar |  |
| POST | `/api/comercial/formalizacoes/{id}/comissoes/apurar` | CML_FORMALIZACOES:aprovar |  |
| POST | `/api/comercial/formalizacoes/{id}/conferir` | CML_FORMALIZACOES:conferir |  |
| POST | `/api/comercial/formalizacoes/{id}/contrato` | CML_FORMALIZACOES:alterar |  |
| POST | `/api/comercial/formalizacoes/{id}/devolver` | CML_FORMALIZACOES:conferir |  |
| POST | `/api/comercial/formalizacoes/{id}/distratar` | CML_FORMALIZACOES:cancelar |  |
| GET | `/api/comercial/formalizacoes/{id}/divergencias` | CML_FORMALIZACOES:consultar | Conferência contra a versão importada do orçamento (Salesforce/Focco). |
| POST | `/api/comercial/formalizacoes/{id}/documentacao` | CML_FORMALIZACOES:conferir |  |
| POST | `/api/comercial/formalizacoes/{id}/enviar` | CML_FORMALIZACOES:enviar |  |
| POST | `/api/comercial/formalizacoes/{id}/liberar-producao` | CML_FORMALIZACOES:liberar | Liberação para suprimentos/fábrica: exige liberações, assinatura, revisão, medição e entrada. |
| POST | `/api/comercial/formalizacoes/{id}/medicoes` | CML_FORMALIZACOES:alterar |  |
| POST | `/api/comercial/formalizacoes/{id}/pedido-fornecedor` | CML_FORMALIZACOES:alterar |  |
| POST | `/api/comercial/formalizacoes/{id}/pedido-venda` | CML_FORMALIZACOES:faturar | Gera o pedido de venda no ERP, que segue para faturamento, estoque, fiscal e financeiro. |
| POST | `/api/comercial/formalizacoes/{id}/pendencias` | CML_PENDENCIAS:incluir |  |
| POST | `/api/comercial/formalizacoes/{id}/reservar` | CML_FORMALIZACOES:alterar |  |
| GET | `/api/comercial/formalizacoes/{id}/revisoes` | CML_FORMALIZACOES:consultar |  |
| POST | `/api/comercial/formalizacoes/{id}/titulo-externo` | CML_FORMALIZACOES:alterar | Título que já existe no Focco/outro ERP: vincula sem criar um segundo lançamento. |
| POST | `/api/comercial/formalizacoes/{id}/titulos` | CML_FORMALIZACOES:faturar | Vincula os títulos do faturamento. Recusa se outro sistema já é o dono do título. |
| GET | `/api/comercial/formalizacoes/{id}/validar` | CML_FORMALIZACOES:consultar | Checklist da matriz de validações, com bloqueios e avisos. |
| GET | `/api/comercial/lojas` | CML_ESTRUTURA:consultar |  |
| POST | `/api/comercial/lojas` | CML_ESTRUTURA:incluir |  |
| GET | `/api/comercial/marcas` | CML_ESTRUTURA:consultar |  |
| POST | `/api/comercial/marcas` | CML_ESTRUTURA:incluir |  |
| PUT | `/api/comercial/marcas/{id}` | CML_ESTRUTURA:alterar |  |
| GET | `/api/comercial/marcas/{id}/fluxo` | CML_ESTRUTURA:consultar | O fluxo efetivo da marca: o padrão da linha de negócio com as sobrescritas do cadastro. |
| POST | `/api/comercial/medicoes/{id}/aprovar` | CML_FORMALIZACOES:aprovar |  |
| GET | `/api/comercial/orcamentos-externos` | CML_FORMALIZACOES:consultar |  |
| POST | `/api/comercial/orcamentos-externos` | CML_FORMALIZACOES:importar | Recebe o orçamento do Salesforce/Focco preservando identificadores, itens e valores da versão. |
| POST | `/api/comercial/orcamentos-externos/sincronizar` | CML_FORMALIZACOES:importar | Nova versão na origem: importa, preserva a anterior e diz se a mudança exige aditivo. |
| POST | `/api/comercial/orcamentos-externos/{id}/rascunho` | CML_FORMALIZACOES:incluir | "Criar rascunho a partir do orçamento": sem redigitar itens, preços e referências. |
| GET | `/api/comercial/painel` | CML_FORMALIZACOES:consultar |  |
| GET | `/api/comercial/pendencias` | CML_PENDENCIAS:consultar | O painel de pendências entre setores: quem tem a bola, o que falta e qual a próxima ação. |
| POST | `/api/comercial/pendencias/{id}/assumir` | CML_PENDENCIAS:alterar |  |
| POST | `/api/comercial/pendencias/{id}/resolver` | CML_PENDENCIAS:alterar |  |
| GET | `/api/comercial/politicas-comissao` | CML_ESTRUTURA:consultar |  |
| POST | `/api/comercial/politicas-comissao` | CML_ESTRUTURA:incluir |  |
| POST | `/api/comercial/revisoes/{id}/concluir` | CML_FORMALIZACOES:revisar | Revisão de ambiente. Divergência que exige complementar trava a liberação da fábrica. |

## importacao

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/importacao/aprovacoes` | IMP_CARGAS:consultar |  |
| GET | `/api/importacao/conectores` | IMP_CONECTORES:consultar |  |
| POST | `/api/importacao/conectores` | IMP_CONECTORES:incluir |  |
| DELETE | `/api/importacao/conectores/{id}` | IMP_CONECTORES:excluir |  |
| PUT | `/api/importacao/conectores/{id}` | IMP_CONECTORES:alterar |  |
| GET | `/api/importacao/conectores/{id}/execucoes` | IMP_CONECTORES:consultar |  |
| POST | `/api/importacao/conectores/{id}/executar` | IMP_CONECTORES:executar |  |
| POST | `/api/importacao/conectores/{id}/testar` | IMP_CONECTORES:consultar | Lê a origem sem criar carga: colunas e as 20 primeiras linhas. |
| GET | `/api/importacao/de-para` | IMP_CARGAS:consultar |  |
| POST | `/api/importacao/de-para` | IMP_CARGAS:validar |  |
| DELETE | `/api/importacao/de-para/{id}` | IMP_CARGAS:validar |  |
| GET | `/api/importacao/entidades` | IMP_CARGAS:consultar | O catálogo de importações: o que o ERP importa, com colunas, modos e se há reversão. |
| GET | `/api/importacao/entidades/{entidade}/modelo` | IMP_CARGAS:consultar | Planilha modelo da entidade (ERP-0312, aba Modelos). |
| GET | `/api/importacao/historico-legado` | IMP_CARGAS:consultar |  |
| GET | `/api/importacao/jobs` | IMP_CARGAS:consultar |  |
| POST | `/api/importacao/jobs` | IMP_CARGAS:incluir | Recebe o arquivo e cria a carga (ERP-0314). Não grava nada no domínio ainda. |
| GET | `/api/importacao/jobs/{id}` | IMP_CARGAS:consultar |  |
| GET | `/api/importacao/jobs/{id}/aprovacao` | IMP_CARGAS:consultar |  |
| POST | `/api/importacao/jobs/{id}/aprovacao/decidir` | IMP_CARGAS:aprovar |  |
| POST | `/api/importacao/jobs/{id}/aprovacao/solicitar` | IMP_CARGAS:validar |  |
| POST | `/api/importacao/jobs/{id}/executar` | IMP_CARGAS:executar |  |
| GET | `/api/importacao/jobs/{id}/reconciliacao` | IMP_CARGAS:consultar |  |
| GET | `/api/importacao/jobs/{id}/rejeitados` | IMP_CARGAS:consultar | Só as linhas com erro, com o motivo — é por aqui que se corrige e reimporta. |
| POST | `/api/importacao/jobs/{id}/reverter` | IMP_CARGAS:reverter | Compensa a carga (cancela, estorna ou inativa). O histórico da carga permanece. |
| POST | `/api/importacao/jobs/{id}/simular` | IMP_CARGAS:validar | Prévia dos efeitos sem gravar: quantos entram, quantos são atualizados, ignorados e rejeitados. |
| POST | `/api/importacao/jobs/{id}/validar` | IMP_CARGAS:validar |  |
| PUT | `/api/importacao/linhas/{id}` | IMP_CARGAS:validar |  |
| GET | `/api/importacao/marcacoes-ponto` | IMP_CARGAS:consultar |  |
| GET | `/api/importacao/modelos` | IMP_CARGAS:consultar |  |
| POST | `/api/importacao/modelos` | IMP_CARGAS:incluir | Guarda o mapeamento para reaproveitar nas próximas cargas da mesma origem. |
| GET | `/api/importacao/painel` | IMP_CARGAS:consultar |  |
| GET | `/api/importacao/pendencias` | IMP_CARGAS:consultar |  |
| GET | `/api/importacao/regras-aprovacao` | IMP_CARGAS:consultar |  |
| POST | `/api/importacao/regras-aprovacao` | IMP_CARGAS:aprovar |  |
| PUT | `/api/importacao/regras-aprovacao/{id}` | IMP_CARGAS:aprovar |  |

## integracoes

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/integracoes/catalogo` | INT_SISTEMAS:consultar | Rotas da API pública com versão, estado, escopo exigido e contrato (campos e obrigatórios). |
| PUT | `/api/integracoes/catalogo/versao` | INT_SISTEMAS:alterar |  |
| GET | `/api/integracoes/chaves` | INT_SISTEMAS:consultar |  |
| POST | `/api/integracoes/chaves` | INT_SISTEMAS:incluir | A credencial aparece uma única vez na resposta; depois só existe o hash. |
| POST | `/api/integracoes/chaves/{id}/revogar` | INT_SISTEMAS:alterar |  |
| POST | `/api/integracoes/chaves/{id}/rotacionar` | INT_SISTEMAS:alterar | Nova credencial com o mesmo escopo; a antiga continua valendo só durante a transição. |
| POST | `/api/integracoes/conciliar` | INT_MONITOR:consultar | ERP-0338: o que a origem tem e o ERP não reconhece — e o contrário. |
| POST | `/api/integracoes/contratos/testar` | INT_SISTEMAS:consultar | Confere um corpo contra o contrato publicado sem executar nada (homologação do integrador). |
| GET | `/api/integracoes/eventos` | INT_MONITOR:consultar |  |
| POST | `/api/integracoes/eventos/entregar` | INT_MONITOR:reprocessar | Processa a fila do outbox. Sem transporte externo configurado, a entrega é registrada como simulada. |
| POST | `/api/integracoes/eventos/{id}/reenfileirar` | INT_MONITOR:reprocessar |  |
| GET | `/api/integracoes/mapeamentos` | INT_SISTEMAS:consultar |  |
| POST | `/api/integracoes/mapeamentos` | INT_SISTEMAS:incluir |  |
| POST | `/api/integracoes/mapeamentos/testar` | INT_SISTEMAS:consultar | Mostra o corpo que o ERP montaria e se ele atende o contrato da entidade. |
| DELETE | `/api/integracoes/mapeamentos/{id}` | INT_SISTEMAS:excluir |  |
| PUT | `/api/integracoes/mapeamentos/{id}` | INT_SISTEMAS:alterar |  |
| GET | `/api/integracoes/monitor` | INT_MONITOR:consultar |  |
| GET | `/api/integracoes/operacoes` | INT_MONITOR:consultar |  |
| GET | `/api/integracoes/operacoes/{id}` | INT_MONITOR:consultar |  |
| POST | `/api/integracoes/operacoes/{id}/reprocessar` | INT_MONITOR:reprocessar | Retentativa idempotente de uma operação pendente por falta de cadastro, depois de corrigi-lo. |
| GET | `/api/integracoes/pendencias-cadastrais` | INT_MONITOR:consultar |  |
| POST | `/api/integracoes/pendencias-cadastrais/{id}/cadastrar` | INT_MONITOR:reprocessar |  |
| POST | `/api/integracoes/pendencias-cadastrais/{id}/descartar` | INT_MONITOR:reprocessar |  |
| POST | `/api/integracoes/pendencias-cadastrais/{id}/mapear` | INT_MONITOR:reprocessar | Diz qual registro do ERP corresponde ao código da origem; o mapeamento fica e as operações são reprocessadas. |
| GET | `/api/integracoes/referencias` | INT_SISTEMAS:consultar |  |
| POST | `/api/integracoes/referencias` | INT_SISTEMAS:incluir | Mapeia um identificador do sistema de origem para um registro interno (resolução cadastral). |
| GET | `/api/integracoes/sistemas` | INT_SISTEMAS:consultar |  |
| POST | `/api/integracoes/sistemas` | INT_SISTEMAS:incluir |  |
| PUT | `/api/integracoes/sistemas/{id}` | INT_SISTEMAS:alterar |  |
| PUT | `/api/integracoes/sistemas/{id}/segredo-webhook` | INT_SISTEMAS:alterar |  |
| GET | `/api/integracoes/traces` | INT_MONITOR:consultar |  |
| GET | `/api/integracoes/traces/{trace_id}` | INT_MONITOR:consultar |  |
| GET | `/api/integracoes/webhooks` | INT_SISTEMAS:consultar |  |
| POST | `/api/integracoes/webhooks` | INT_SISTEMAS:incluir |  |
| GET | `/api/integracoes/webhooks-recebidos` | INT_MONITOR:consultar |  |
| DELETE | `/api/integracoes/webhooks/{id}` | INT_SISTEMAS:excluir |  |
| PUT | `/api/integracoes/webhooks/{id}` | INT_SISTEMAS:alterar |  |
| POST | `/api/integracoes/webhooks/{id}/testar` | INT_SISTEMAS:alterar | Enfileira um evento `teste.ping` para a assinatura; a entrega segue o mesmo caminho (HMAC, retentativa). |
| POST | `/api/v1/compras/requisicoes` | autenticado | ERP-0331: necessidade externa entra como requisição e segue alçada de compras. |
| POST | `/api/v1/entrada/{entidade}` | autenticado | O sistema de origem manda o JSON no leiaute dele; o mapeamento cadastrado monta o contrato do ERP. |
| POST | `/api/v1/financeiro/solicitacoes-pagamento` | autenticado | Registra uma solicitação de pagamento para aprovação. Não cria título nem paga: a alçada decide. |
| GET | `/api/v1/financeiro/solicitacoes-pagamento/{id}` | autenticado |  |
| GET | `/api/v1/financeiro/titulos` | autenticado | Correlação: devolve os títulos que a operação do sistema de origem criou. |
| POST | `/api/v1/financeiro/titulos-pagar` | autenticado | Cria o compromisso financeiro; não executa pagamento. Repetir a mesma chave devolve a operação original. |
| POST | `/api/v1/financeiro/titulos-receber` | autenticado |  |
| GET | `/api/v1/financeiro/titulos/{id}` | autenticado |  |
| GET | `/api/v1/integracoes/operacoes/{id}` | autenticado | Confirmação explícita: a origem consulta se foi recebido, gravado, pendente ou rejeitado. |
| POST | `/api/v1/webhooks/{codigo}` | autenticado | Recebe o evento de um provedor (banco, PSP, CRM) autenticado por HMAC-SHA256 do corpo com o segredo do |

## lgpd

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/lgpd/consentimentos` | LGPD_CONSENTIMENTOS:consultar |  |
| POST | `/api/lgpd/consentimentos` | LGPD_CONSENTIMENTOS:incluir |  |
| GET | `/api/lgpd/consentimentos/{id}` | LGPD_CONSENTIMENTOS:consultar |  |
| PUT | `/api/lgpd/consentimentos/{id}` | LGPD_CONSENTIMENTOS:alterar |  |
| POST | `/api/lgpd/consentimentos/{id}/conceder` | LGPD_CONSENTIMENTOS:conceder |  |
| POST | `/api/lgpd/consentimentos/{id}/revogar` | LGPD_CONSENTIMENTOS:revogar |  |
| GET | `/api/lgpd/incidentes` | LGPD_INCIDENTES:consultar |  |
| POST | `/api/lgpd/incidentes` | LGPD_INCIDENTES:incluir |  |
| GET | `/api/lgpd/incidentes/{id}` | LGPD_INCIDENTES:consultar |  |
| PUT | `/api/lgpd/incidentes/{id}` | LGPD_INCIDENTES:alterar |  |
| POST | `/api/lgpd/incidentes/{id}/conter` | LGPD_INCIDENTES:conter |  |
| POST | `/api/lgpd/incidentes/{id}/encerrar` | LGPD_INCIDENTES:encerrar |  |
| GET | `/api/lgpd/solicitacoes` | LGPD_SOLICITACOES:consultar |  |
| POST | `/api/lgpd/solicitacoes` | LGPD_SOLICITACOES:incluir |  |
| GET | `/api/lgpd/solicitacoes/{id}` | LGPD_SOLICITACOES:consultar |  |
| PUT | `/api/lgpd/solicitacoes/{id}` | LGPD_SOLICITACOES:alterar |  |
| POST | `/api/lgpd/solicitacoes/{id}/atender` | LGPD_SOLICITACOES:atender |  |
| POST | `/api/lgpd/solicitacoes/{id}/providencias` | LGPD_SOLICITACOES:alterar |  |
| POST | `/api/lgpd/solicitacoes/{id}/providencias/{providencia_id}/concluir` | LGPD_SOLICITACOES:alterar |  |
| POST | `/api/lgpd/solicitacoes/{id}/triar` | LGPD_SOLICITACOES:triar |  |
| GET | `/api/lgpd/tratamentos` | LGPD_TRATAMENTOS:consultar |  |
| POST | `/api/lgpd/tratamentos` | LGPD_TRATAMENTOS:incluir |  |
| GET | `/api/lgpd/tratamentos/{id}` | LGPD_TRATAMENTOS:consultar |  |
| PUT | `/api/lgpd/tratamentos/{id}` | LGPD_TRATAMENTOS:alterar |  |
| POST | `/api/lgpd/tratamentos/{id}/ativar` | LGPD_TRATAMENTOS:ativar |  |
| POST | `/api/lgpd/tratamentos/{id}/inativar` | LGPD_TRATAMENTOS:ativar |  |

## movimentos

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/movimentos` | autenticado |  |
| POST | `/api/movimentos` | autenticado |  |
| GET | `/api/movimentos/preco` | autenticado |  |
| GET | `/api/movimentos/tabelas-preco` | autenticado |  |
| POST | `/api/movimentos/tabelas-preco` | COM_TABELAS |  |
| DELETE | `/api/movimentos/tabelas-preco/{id}` | COM_TABELAS |  |
| PUT | `/api/movimentos/tabelas-preco/{id}` | COM_TABELAS |  |
| GET | `/api/movimentos/tipos` | autenticado |  |
| POST | `/api/movimentos/tipos` | CFG_TIPOS_MOV |  |
| DELETE | `/api/movimentos/tipos/{id}` | CFG_TIPOS_MOV |  |
| PUT | `/api/movimentos/tipos/{id}` | CFG_TIPOS_MOV |  |
| DELETE | `/api/movimentos/{id}` | autenticado |  |
| GET | `/api/movimentos/{id}` | autenticado |  |
| PUT | `/api/movimentos/{id}` | autenticado |  |
| POST | `/api/movimentos/{id}/aprovar` | autenticado |  |
| POST | `/api/movimentos/{id}/cancelar` | autenticado |  |
| POST | `/api/movimentos/{id}/concluir` | autenticado |  |
| GET | `/api/movimentos/{id}/derivados` | autenticado |  |
| POST | `/api/movimentos/{id}/devolver` | autenticado |  |
| POST | `/api/movimentos/{id}/encerrar` | autenticado |  |
| POST | `/api/movimentos/{id}/faturar` | autenticado |  |
| POST | `/api/movimentos/{id}/reabrir` | autenticado |  |
| GET | `/api/movimentos/{id}/titulos` | autenticado |  |
| GET | `/api/movimentos/{id}/xml` | autenticado |  |

## patrimonio

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/patrimonio/bens` | autenticado |  |
| POST | `/api/patrimonio/bens` | autenticado |  |
| PUT | `/api/patrimonio/bens/{id}` | autenticado |  |
| POST | `/api/patrimonio/bens/{id}/baixar` | autenticado |  |
| GET | `/api/patrimonio/bens/{id}/depreciacoes` | autenticado |  |
| POST | `/api/patrimonio/bens/{id}/estornar-baixa` | autenticado |  |
| GET | `/api/patrimonio/calculos` | autenticado |  |
| POST | `/api/patrimonio/calculos` | autenticado |  |
| POST | `/api/patrimonio/calculos/estornar-ultimo` | autenticado |  |

## plataforma

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/plataforma/linha-do-tempo/{entidade}/{registro_id}` | PLT_LINHA_TEMPO:consultar |  |
| GET | `/api/plataforma/parametros` | PLT_PARAMETROS:consultar |  |
| GET | `/api/plataforma/parametros/historico` | PLT_PARAMETROS:consultar |  |
| PUT | `/api/plataforma/parametros/{secao}/{chave}` | PLT_PARAMETROS:alterar |  |
| GET | `/api/plataforma/regras` | PLT_REGRAS:consultar |  |
| POST | `/api/plataforma/regras` | PLT_REGRAS:incluir |  |
| GET | `/api/plataforma/regras/eventos` | PLT_REGRAS:consultar |  |
| POST | `/api/plataforma/regras/simular` | PLT_REGRAS:consultar |  |
| PUT | `/api/plataforma/regras/{id}` | PLT_REGRAS:alterar |  |
| GET | `/api/plataforma/regras/{id}/execucoes` | PLT_REGRAS:consultar |  |
| GET | `/api/plataforma/tabelas` | PLT_TABELAS:consultar |  |
| POST | `/api/plataforma/tabelas` | PLT_TABELAS:incluir |  |
| DELETE | `/api/plataforma/tabelas/{codigo}` | PLT_TABELAS:excluir |  |
| GET | `/api/plataforma/tabelas/{codigo}` | PLT_TABELAS:consultar |  |
| POST | `/api/plataforma/tabelas/{codigo}/itens` | PLT_TABELAS:incluir |  |
| PUT | `/api/plataforma/tabelas/{codigo}/itens/{item_id}` | PLT_TABELAS:alterar |  |

## portal

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| DELETE | `/api/portal/carrinho` | POR_SOLICITACOES:incluir |  |
| GET | `/api/portal/carrinho` | POR_SOLICITACOES:incluir |  |
| POST | `/api/portal/carrinho/finalizar` | POR_SOLICITACOES:incluir |  |
| POST | `/api/portal/carrinho/itens` | POR_SOLICITACOES:incluir |  |
| DELETE | `/api/portal/carrinho/itens/{item_id}` | POR_SOLICITACOES:incluir |  |
| PUT | `/api/portal/carrinho/itens/{item_id}` | POR_SOLICITACOES:incluir |  |
| GET | `/api/portal/catalogo` | POR_SOLICITACOES:consultar | Catálogo corporativo com saldo disponível e preço de referência. |
| GET | `/api/portal/catalogo/{produto_id}` | POR_SOLICITACOES:consultar | Ficha técnica, variantes com saldo e imagens (ERP-0027). |
| GET | `/api/portal/painel` | POR_SOLICITACOES:consultar | Página inicial do colaborador: o que está em aprovação, em compras e a receber. |
| GET | `/api/portal/solicitacoes` | POR_SOLICITACOES:consultar |  |
| POST | `/api/portal/solicitacoes` | POR_SOLICITACOES:incluir |  |
| GET | `/api/portal/solicitacoes/{id}` | POR_SOLICITACOES:consultar |  |
| PUT | `/api/portal/solicitacoes/{id}` | POR_SOLICITACOES:alterar |  |
| GET | `/api/portal/solicitacoes/{id}/acompanhamento` | POR_SOLICITACOES:consultar | A linha do tempo completa: aprovação, cotação, pedido, entrega, título e pagamento. |
| POST | `/api/portal/solicitacoes/{id}/atender-estoque` | POR_SOLICITACOES:alterar | Atende pelo almoxarifado, sem gerar compra. |
| POST | `/api/portal/solicitacoes/{id}/cancelar` | POR_SOLICITACOES:cancelar |  |
| POST | `/api/portal/solicitacoes/{id}/enviar` | POR_SOLICITACOES:enviar | Envia para aprovação: valida, consulta o estoque e identifica a alçada. |
| POST | `/api/portal/solicitacoes/{id}/gerar-requisicao` | POR_SOLICITACOES:alterar |  |
| POST | `/api/portal/solicitacoes/{id}/gerar-titulo` | POR_SOLICITACOES:alterar |  |
| POST | `/api/portal/solicitacoes/{id}/recebimento` | POR_SOLICITACOES:receber | ERP-0035: confere quantidade entregue, aceita e avariada; divergência exige observação. |

## seguranca

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| POST | `/api/auth/login` | autenticado |  |
| POST | `/api/auth/logout` | autenticado |  |
| GET | `/api/auth/me` | autenticado |  |
| POST | `/api/auth/trocar-senha` | autenticado |  |
| GET | `/api/perfis` | SEG_PERFIS |  |
| POST | `/api/perfis` | SEG_PERFIS |  |
| DELETE | `/api/perfis/{id}` | SEG_PERFIS |  |
| PUT | `/api/perfis/{id}` | SEG_PERFIS |  |
| GET | `/api/seguranca/alteracoes` | SEG_AUDITORIA |  |
| GET | `/api/seguranca/auditoria` | SEG_AUDITORIA |  |
| GET | `/api/seguranca/politica` | autenticado |  |
| PUT | `/api/seguranca/politica` | autenticado |  |
| GET | `/api/seguranca/recursos` | autenticado |  |
| GET | `/api/seguranca/sessoes` | SEG_SESSOES |  |
| DELETE | `/api/seguranca/sessoes/{id}` | SEG_SESSOES |  |
| GET | `/api/usuarios` | SEG_USUARIOS |  |
| POST | `/api/usuarios` | SEG_USUARIOS |  |
| PUT | `/api/usuarios/{id}` | SEG_USUARIOS |  |
| GET | `/api/usuarios/{id}/acessos` | SEG_USUARIOS |  |
| PUT | `/api/usuarios/{id}/acessos` | SEG_USUARIOS:alterar | Supervisor só altera acessos dos sistemas e coligadas em que é supervisor. |
| POST | `/api/usuarios/{id}/desbloquear` | SEG_USUARIOS:alterar |  |

## tesouraria

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/tesouraria/aplicacoes` | TES_APLICACOES:consultar |  |
| POST | `/api/tesouraria/aplicacoes` | TES_APLICACOES:incluir |  |
| GET | `/api/tesouraria/aplicacoes/{id}/movimentos` | TES_APLICACOES:consultar |  |
| POST | `/api/tesouraria/aplicacoes/{id}/rendimento` | TES_APLICACOES:alterar |  |
| POST | `/api/tesouraria/aplicacoes/{id}/resgatar` | TES_APLICACOES:alterar |  |
| GET | `/api/tesouraria/aplicacoes/{id}/simular-resgate` | TES_APLICACOES:consultar |  |
| POST | `/api/tesouraria/cambio/ajuste-mensal` | TES_CAMBIO:alterar |  |
| GET | `/api/tesouraria/cambio/contratos` | TES_CAMBIO:consultar |  |
| POST | `/api/tesouraria/cambio/contratos` | TES_CAMBIO:incluir |  |
| POST | `/api/tesouraria/cambio/contratos/{id}/cancelar` | TES_CAMBIO:alterar |  |
| POST | `/api/tesouraria/cambio/contratos/{id}/liquidar` | TES_CAMBIO:alterar |  |
| GET | `/api/tesouraria/cambio/titulos` | TES_CAMBIO:consultar |  |
| POST | `/api/tesouraria/emprestimos/{id}/corrigir` | TES_INDICES:alterar |  |
| GET | `/api/tesouraria/emprestimos/{id}/cronograma` | TES_INDICES:consultar |  |
| PUT | `/api/tesouraria/emprestimos/{id}/pos-fixado` | TES_INDICES:alterar |  |
| GET | `/api/tesouraria/fechamento-diario/{conta_id}` | TES_FECHAMENTO:consultar |  |
| POST | `/api/tesouraria/fechamento-diario/{conta_id}` | TES_FECHAMENTO:incluir |  |
| GET | `/api/tesouraria/fechamento-diario/{conta_id}/pendencias` | TES_FECHAMENTO:consultar |  |
| GET | `/api/tesouraria/fechamento/checklist` | TES_FECHAMENTO:consultar |  |
| GET | `/api/tesouraria/fechamentos` | TES_FECHAMENTO:consultar |  |
| POST | `/api/tesouraria/fechamentos` | TES_FECHAMENTO:incluir |  |
| POST | `/api/tesouraria/fechamentos/{id}/reabrir` | TES_FECHAMENTO:reabrir |  |
| GET | `/api/tesouraria/fluxo-projetado` | TES_POSICAO:consultar |  |
| GET | `/api/tesouraria/garantias` | TES_GARANTIAS:consultar |  |
| POST | `/api/tesouraria/garantias` | TES_GARANTIAS:incluir |  |
| GET | `/api/tesouraria/garantias/vencendo` | TES_GARANTIAS:consultar |  |
| PUT | `/api/tesouraria/garantias/{id}` | TES_GARANTIAS:alterar |  |
| GET | `/api/tesouraria/indices` | TES_INDICES:consultar |  |
| POST | `/api/tesouraria/indices` | TES_INDICES:incluir |  |
| GET | `/api/tesouraria/indices/acumulado` | TES_INDICES:consultar |  |
| POST | `/api/tesouraria/indices/importar` | TES_INDICES:incluir |  |
| POST | `/api/tesouraria/indices/{codigo}/bcb` | TES_INDICES:incluir |  |
| GET | `/api/tesouraria/intercompany` | TES_INTERCOMPANY:consultar |  |
| POST | `/api/tesouraria/intercompany/pagar` | TES_INTERCOMPANY:incluir |  |
| GET | `/api/tesouraria/intradia` | TES_POSICAO:consultar |  |
| GET | `/api/tesouraria/pooling` | TES_INTERCOMPANY:consultar |  |
| POST | `/api/tesouraria/pooling` | TES_INTERCOMPANY:incluir |  |
| POST | `/api/tesouraria/pooling/{id}/executar` | TES_INTERCOMPANY:incluir |  |
| GET | `/api/tesouraria/recebiveis` | TES_RECEBIVEIS:consultar |  |
| POST | `/api/tesouraria/recebiveis` | TES_RECEBIVEIS:incluir |  |
| POST | `/api/tesouraria/recebiveis/itens/{id}/liquidar` | TES_RECEBIVEIS:alterar |  |
| POST | `/api/tesouraria/recebiveis/itens/{id}/recomprar` | TES_RECEBIVEIS:alterar |  |
| POST | `/api/tesouraria/recebiveis/simular` | TES_RECEBIVEIS:consultar |  |
| GET | `/api/tesouraria/recorrentes/{id}/agenda` | TES_INDICES:consultar |  |
| PUT | `/api/tesouraria/recorrentes/{id}/reajuste` | TES_INDICES:alterar |  |
| GET | `/api/tesouraria/reguas` | TES_REGUA:consultar |  |
| POST | `/api/tesouraria/reguas` | TES_REGUA:incluir |  |
| POST | `/api/tesouraria/reguas/executar` | TES_REGUA:incluir |  |
| GET | `/api/tesouraria/reguas/fila-manual` | TES_REGUA:consultar |  |
| PUT | `/api/tesouraria/reguas/{id}` | TES_REGUA:alterar |  |
| POST | `/api/tesouraria/titulos/{id}/moeda` | TES_CAMBIO:alterar |  |

## workflow

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/workflow/delegacoes` | WKF_DELEGACOES:consultar |  |
| POST | `/api/workflow/delegacoes` | WKF_DELEGACOES:incluir |  |
| DELETE | `/api/workflow/delegacoes/{id}` | WKF_DELEGACOES:excluir |  |
| PUT | `/api/workflow/delegacoes/{id}` | WKF_DELEGACOES:alterar |  |
| POST | `/api/workflow/escalonar` | WKF_TAREFAS:escalonar | ERP-0352: passa ao nível seguinte as etapas com prazo vencido. |
| GET | `/api/workflow/excecoes` | WKF_PROCESSOS:consultar |  |
| POST | `/api/workflow/excecoes` | WKF_PROCESSOS:alterar | Autoriza o furo de uma regra, com prazo e evidência. Quem autoriza fica registrado. |
| POST | `/api/workflow/excecoes/{id}/revogar` | WKF_PROCESSOS:alterar |  |
| GET | `/api/workflow/fluxos/documentos` | WKF_TAREFAS:consultar |  |
| POST | `/api/workflow/fluxos/documentos` | WKF_TAREFAS:consultar |  |
| GET | `/api/workflow/fluxos/documentos/{id}` | WKF_TAREFAS:consultar |  |
| POST | `/api/workflow/fluxos/documentos/{id}/transicionar` | WKF_TAREFAS:consultar |  |
| GET | `/api/workflow/formularios` | WKF_TAREFAS:consultar |  |
| POST | `/api/workflow/formularios` | WKF_PROCESSOS:incluir |  |
| GET | `/api/workflow/formularios/{id}` | WKF_TAREFAS:consultar |  |
| GET | `/api/workflow/formularios/{id}/respostas` | WKF_PROCESSOS:consultar |  |
| POST | `/api/workflow/formularios/{id}/respostas` | WKF_TAREFAS:consultar |  |
| GET | `/api/workflow/instancias` | WKF_TAREFAS:consultar |  |
| GET | `/api/workflow/instancias/{id}` | WKF_TAREFAS:consultar |  |
| GET | `/api/workflow/notificacoes` | autenticado |  |
| POST | `/api/workflow/notificacoes/lidas` | autenticado |  |
| POST | `/api/workflow/notificacoes/{id}/lida` | autenticado |  |
| GET | `/api/workflow/painel` | WKF_TAREFAS:consultar | Indicadores da central de tarefas: pendentes, vencidas e instâncias por estado. |
| GET | `/api/workflow/processos` | WKF_PROCESSOS:consultar |  |
| POST | `/api/workflow/processos` | WKF_PROCESSOS:incluir |  |
| DELETE | `/api/workflow/processos/{id}` | WKF_PROCESSOS:excluir |  |
| PUT | `/api/workflow/processos/{id}` | WKF_PROCESSOS:alterar |  |
| GET | `/api/workflow/processos/{id}/fluxo` | WKF_PROCESSOS:consultar |  |
| PUT | `/api/workflow/processos/{id}/fluxo` | WKF_PROCESSOS:alterar |  |
| POST | `/api/workflow/processos/{id}/fluxo/validar` | WKF_PROCESSOS:consultar |  |
| GET | `/api/workflow/rotinas` | WKF_PROCESSOS:consultar |  |
| GET | `/api/workflow/rotinas/execucoes` | WKF_PROCESSOS:consultar |  |
| POST | `/api/workflow/rotinas/{nome}/executar` | WKF_PROCESSOS:alterar |  |
| POST | `/api/workflow/simular` | WKF_PROCESSOS:consultar | ERP-0354: quais alçadas um documento acionaria, sem criar nada. |
| GET | `/api/workflow/tarefas` | WKF_TAREFAS:consultar | Central de tarefas: o que depende de mim, com prazo e marcação de vencida/delegada. |
| POST | `/api/workflow/tarefas/{id}/decidir` | WKF_TAREFAS:aprovar |  |

