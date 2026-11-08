# Referência da API

3109 rotas em 46 módulos. Gerado por `backend/tools/gerar_referencia.py` a partir do código.

A API pública para sistemas externos fica em `/api/v1` e autentica por `X-API-Key`. As demais rotas autenticam por `Authorization: Bearer <token>` (obtido em `POST /api/auth/login`) e aceitam `X-Coligada-Id` e `X-Filial-Id`. A coluna Permissão mostra `RECURSO:ação` (sem ação = inferida pelo método: GET consultar, POST incluir, PUT alterar, DELETE excluir).

## administracao

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/administracao/ambiente` | ADM_MONITOR:consultar |  |
| GET | `/api/administracao/backups` | ADM_BACKUP:consultar |  |
| POST | `/api/administracao/backups` | ADM_BACKUP:incluir |  |
| GET | `/api/administracao/backups/{id}` | ADM_BACKUP:consultar |  |
| PUT | `/api/administracao/backups/{id}` | ADM_BACKUP:alterar |  |
| POST | `/api/administracao/backups/{id}/executar` | ADM_BACKUP:executar |  |
| POST | `/api/administracao/backups/{id}/restaurar` | ADM_BACKUP:restaurar |  |
| GET | `/api/administracao/banco` | ADM_MONITOR:consultar |  |
| POST | `/api/administracao/banco/coletar` | ADM_MONITOR:executar |  |
| GET | `/api/administracao/banco/dicionario` | ADM_MONITOR:consultar |  |
| GET | `/api/administracao/banco/lentas` | ADM_MONITOR:consultar |  |
| GET | `/api/administracao/banco/metricas` | ADM_MONITOR:consultar |  |
| GET | `/api/administracao/banco/tabelas` | ADM_MONITOR:consultar |  |
| PUT | `/api/administracao/configuracao-valores/{id}` | ADM_CONFIG:alterar |  |
| POST | `/api/administracao/configuracao-valores/{id}/encerrar` | ADM_CONFIG:alterar |  |
| GET | `/api/administracao/configuracoes` | ADM_CONFIG:consultar |  |
| POST | `/api/administracao/configuracoes` | ADM_CONFIG:incluir |  |
| GET | `/api/administracao/configuracoes/{id}` | ADM_CONFIG:consultar |  |
| PUT | `/api/administracao/configuracoes/{id}` | ADM_CONFIG:alterar |  |
| POST | `/api/administracao/configuracoes/{id}/restaurar` | ADM_CONFIG:restaurar |  |
| POST | `/api/administracao/configuracoes/{id}/valor` | ADM_CONFIG:alterar |  |
| GET | `/api/administracao/configuracoes/{id}/valores` | ADM_CONFIG:consultar |  |
| POST | `/api/administracao/configuracoes/{id}/valores` | ADM_CONFIG:alterar |  |
| GET | `/api/administracao/execucoes` | ADM_OPERACAO:consultar |  |
| GET | `/api/administracao/execucoes/{id}` | ADM_OPERACAO:consultar |  |
| POST | `/api/administracao/execucoes/{id}/reexecutar` | ADM_OPERACAO:executar |  |
| POST | `/api/administracao/execucoes/{id}/tratativas` | ADM_OPERACAO:alterar |  |
| GET | `/api/administracao/extensoes` | ADM_EXTENSOES:consultar |  |
| POST | `/api/administracao/extensoes` | ADM_EXTENSOES:incluir |  |
| PUT | `/api/administracao/extensoes/{id}` | ADM_EXTENSOES:alterar |  |
| POST | `/api/administracao/extensoes/{id}/ativar` | ADM_EXTENSOES:ativar |  |
| POST | `/api/administracao/extensoes/{id}/inativar` | ADM_EXTENSOES:ativar |  |
| GET | `/api/administracao/feature-flags` | ADM_FLAGS:consultar |  |
| POST | `/api/administracao/feature-flags` | ADM_FLAGS:incluir |  |
| GET | `/api/administracao/feature-flags/avaliacao` | PAINEL:consultar | Flags efetivas para o usuário e a empresa da requisição (usado pela interface). |
| GET | `/api/administracao/feature-flags/{id}` | ADM_FLAGS:consultar |  |
| PUT | `/api/administracao/feature-flags/{id}` | ADM_FLAGS:alterar |  |
| POST | `/api/administracao/feature-flags/{id}/ativar` | ADM_FLAGS:ativar |  |
| POST | `/api/administracao/feature-flags/{id}/encerrar` | ADM_FLAGS:ativar |  |
| GET | `/api/administracao/filas` | ADM_OPERACAO:consultar |  |
| POST | `/api/administracao/filas` | ADM_OPERACAO:alterar |  |
| GET | `/api/administracao/filas/{id}` | ADM_OPERACAO:consultar |  |
| PUT | `/api/administracao/filas/{id}` | ADM_OPERACAO:alterar |  |
| POST | `/api/administracao/filas/{id}/mensagens/{mensagem_id}/reprocessar` | ADM_OPERACAO:reprocessar |  |
| GET | `/api/administracao/homologacao` | ADM_HOMOLOGACAO:consultar |  |
| POST | `/api/administracao/homologacao` | ADM_HOMOLOGACAO:incluir |  |
| GET | `/api/administracao/homologacao/{id}` | ADM_HOMOLOGACAO:consultar |  |
| PUT | `/api/administracao/homologacao/{id}` | ADM_HOMOLOGACAO:alterar |  |
| POST | `/api/administracao/homologacao/{id}/casos/{caso_id}/resultado` | ADM_HOMOLOGACAO:executar |  |
| POST | `/api/administracao/homologacao/{id}/concluir` | ADM_HOMOLOGACAO:concluir |  |
| POST | `/api/administracao/homologacao/{id}/dados-sinteticos` | ADM_HOMOLOGACAO:executar |  |
| POST | `/api/administracao/homologacao/{id}/iniciar` | ADM_HOMOLOGACAO:executar |  |
| GET | `/api/administracao/incidentes-ti` | ADM_ITSM:consultar |  |
| POST | `/api/administracao/incidentes-ti` | ADM_ITSM:incluir |  |
| GET | `/api/administracao/incidentes-ti/{id}` | ADM_ITSM:consultar |  |
| PUT | `/api/administracao/incidentes-ti/{id}` | ADM_ITSM:alterar |  |
| POST | `/api/administracao/incidentes-ti/{id}/acao` | ADM_ITSM:consultar |  |
| GET | `/api/administracao/itens-configuracao` | ADM_ITSM:consultar |  |
| POST | `/api/administracao/itens-configuracao` | ADM_ITSM:incluir |  |
| PUT | `/api/administracao/itens-configuracao/{id}` | ADM_ITSM:alterar |  |
| GET | `/api/administracao/logs/busca` | ADM_LOGS:consultar | Consulta unificada: requisições auditadas, execuções de rotinas (rot-<id>) e spans das integrações (trace). |
| GET | `/api/administracao/logs/config` | ADM_LOGS:consultar |  |
| POST | `/api/administracao/logs/config` | ADM_LOGS:alterar |  |
| PUT | `/api/administracao/logs/config/{id}` | ADM_LOGS:alterar |  |
| GET | `/api/administracao/manutencao` | ADM_MANUTENCAO:consultar |  |
| PUT | `/api/administracao/manutencao` | ADM_MANUTENCAO:alterar |  |
| GET | `/api/administracao/mudancas` | ADM_ITSM:consultar |  |
| POST | `/api/administracao/mudancas` | ADM_ITSM:incluir |  |
| PUT | `/api/administracao/mudancas/{id}` | ADM_ITSM:alterar |  |
| POST | `/api/administracao/mudancas/{id}/acao` | ADM_ITSM:consultar |  |
| GET | `/api/administracao/parametros-filial` | ADM_CONFIG:consultar | Valor efetivo de cada configuração na empresa ativa (e filial): filial > empresa > grupo > padrão. |
| GET | `/api/administracao/parametros-integracao` | ADM_INTEGRACAO:consultar |  |
| POST | `/api/administracao/parametros-integracao` | ADM_INTEGRACAO:incluir |  |
| GET | `/api/administracao/parametros-integracao/{id}` | ADM_INTEGRACAO:consultar |  |
| PUT | `/api/administracao/parametros-integracao/{id}` | ADM_INTEGRACAO:alterar |  |
| POST | `/api/administracao/parametros-integracao/{id}/ativar` | ADM_INTEGRACAO:ativar |  |
| POST | `/api/administracao/parametros-integracao/{id}/inativar` | ADM_INTEGRACAO:ativar |  |
| POST | `/api/administracao/parametros-integracao/{id}/testar` | ADM_INTEGRACAO:testar |  |
| GET | `/api/administracao/problemas` | ADM_ITSM:consultar |  |
| POST | `/api/administracao/problemas` | ADM_ITSM:incluir |  |
| PUT | `/api/administracao/problemas/{id}` | ADM_ITSM:alterar |  |
| POST | `/api/administracao/problemas/{id}/acao` | ADM_ITSM:consultar |  |
| GET | `/api/administracao/saude` | ADM_MONITOR:consultar |  |
| GET | `/api/administracao/saude/limites` | ADM_MONITOR:consultar |  |
| POST | `/api/administracao/saude/limites` | ADM_MONITOR:alterar |  |
| PUT | `/api/administracao/saude/limites/{id}` | ADM_MONITOR:alterar |  |
| GET | `/api/administracao/saude/verificacoes` | ADM_MONITOR:consultar |  |
| POST | `/api/administracao/saude/verificacoes` | ADM_MONITOR:executar |  |
| GET | `/api/administracao/storage` | ADM_MONITOR:consultar |  |
| POST | `/api/administracao/storage` | ADM_MONITOR:alterar |  |
| GET | `/api/administracao/storage/{id}` | ADM_MONITOR:consultar |  |
| PUT | `/api/administracao/storage/{id}` | ADM_MONITOR:alterar |  |
| POST | `/api/administracao/storage/{id}/verificar` | ADM_MONITOR:executar | Recalcula o SHA-256 do conteúdo guardado e compara com o hash registrado (somente leitura). |
| GET | `/api/administracao/tarefas` | ADM_OPERACAO:consultar |  |
| GET | `/api/administracao/tarefas/{nome}` | ADM_OPERACAO:consultar |  |
| PUT | `/api/administracao/tarefas/{nome}` | ADM_OPERACAO:alterar |  |
| POST | `/api/administracao/tarefas/{nome}/executar` | ADM_OPERACAO:executar |  |
| PUT | `/api/administracao/tratativas/{id}` | ADM_OPERACAO:alterar |  |
| GET | `/api/administracao/versoes` | ADM_VERSOES:consultar |  |
| POST | `/api/administracao/versoes` | ADM_VERSOES:incluir |  |
| GET | `/api/administracao/versoes/{id}` | ADM_VERSOES:consultar |  |
| PUT | `/api/administracao/versoes/{id}` | ADM_VERSOES:alterar |  |
| POST | `/api/administracao/versoes/{id}/aprovar` | ADM_VERSOES:aprovar |  |
| POST | `/api/administracao/versoes/{id}/cancelar` | ADM_VERSOES:cancelar |  |
| POST | `/api/administracao/versoes/{id}/implantar` | ADM_VERSOES:implantar |  |
| POST | `/api/administracao/versoes/{id}/reverter` | ADM_VERSOES:reverter |  |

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
| GET | `/api/bancario/open-finance/conectores` | BAN_OPEN_FINANCE:consultar | Bancos disponíveis no agregador (Open Finance, Brasil). |
| GET | `/api/bancario/open-finance/conexoes` | BAN_OPEN_FINANCE:consultar |  |
| POST | `/api/bancario/open-finance/conexoes` | BAN_OPEN_FINANCE:conectar | Retorno do Connect: o itemId do consentimento autorizado vira a conexão, com as contas do banco. |
| POST | `/api/bancario/open-finance/conexoes/{id}/contas` | BAN_OPEN_FINANCE:conectar |  |
| POST | `/api/bancario/open-finance/conexoes/{id}/desconectar` | BAN_OPEN_FINANCE:conectar |  |
| POST | `/api/bancario/open-finance/conexoes/{id}/reconectar` | BAN_OPEN_FINANCE:conectar | Connect token do mesmo item (renovar consentimento ou corrigir login); ao voltar, registre o itemId de novo. |
| POST | `/api/bancario/open-finance/conexoes/{id}/sincronizar` | BAN_OPEN_FINANCE:alterar |  |
| GET | `/api/bancario/open-finance/config` | BAN_OPEN_FINANCE:consultar |  |
| PUT | `/api/bancario/open-finance/config` | BAN_OPEN_FINANCE:alterar |  |
| POST | `/api/bancario/open-finance/connect-token` | BAN_OPEN_FINANCE:conectar | Token de uso único para abrir o Pluggy Connect na tela (nova conexão). |
| POST | `/api/bancario/open-finance/contas/{id}/vincular` | BAN_OPEN_FINANCE:alterar |  |
| GET | `/api/bancario/open-finance/pagamentos` | BAN_OPEN_FINANCE:consultar |  |
| POST | `/api/bancario/open-finance/pagamentos` | BAN_OPEN_FINANCE:pagar | Pix iniciado pelo Open Finance: devolve a URL em que o usuário autoriza o pagamento no banco. |
| POST | `/api/bancario/open-finance/pagamentos/{id}/consultar` | BAN_OPEN_FINANCE:pagar |  |
| POST | `/api/bancario/open-finance/webhook/{agregador_id}` | autenticado | Aviso do agregador (item atualizado, erro de login, consentimento revogado/expirado, pagamento). |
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

## bi

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/bi/agendamentos` | BI_AGENDADOS:consultar |  |
| POST | `/api/bi/agendamentos` | BI_AGENDADOS:incluir |  |
| DELETE | `/api/bi/agendamentos/{id}` | BI_AGENDADOS:excluir |  |
| PUT | `/api/bi/agendamentos/{id}` | BI_AGENDADOS:alterar |  |
| POST | `/api/bi/agendamentos/{id}/executar` | BI_AGENDADOS:executar |  |
| GET | `/api/bi/aging` | BI_AGING:consultar |  |
| GET | `/api/bi/alertas` | BI_ALERTAS:consultar |  |
| POST | `/api/bi/alertas` | BI_ALERTAS:incluir |  |
| GET | `/api/bi/alertas/notificacoes` | BI_ALERTAS:consultar |  |
| POST | `/api/bi/alertas/notificacoes/{id}/reconhecer` | BI_ALERTAS:reconhecer |  |
| DELETE | `/api/bi/alertas/{id}` | BI_ALERTAS:excluir |  |
| PUT | `/api/bi/alertas/{id}` | BI_ALERTAS:alterar |  |
| POST | `/api/bi/alertas/{id}/avaliar` | BI_ALERTAS:executar |  |
| GET | `/api/bi/anomalias` | BI_ANOMALIAS:consultar |  |
| GET | `/api/bi/anomalias/regras` | BI_ANOMALIAS:consultar |  |
| POST | `/api/bi/anomalias/regras` | BI_ANOMALIAS:incluir |  |
| DELETE | `/api/bi/anomalias/regras/{id}` | BI_ANOMALIAS:excluir |  |
| PUT | `/api/bi/anomalias/regras/{id}` | BI_ANOMALIAS:alterar |  |
| POST | `/api/bi/anomalias/regras/{id}/executar` | BI_ANOMALIAS:executar |  |
| POST | `/api/bi/anomalias/{id}/decidir` | BI_ANOMALIAS:decidir |  |
| POST | `/api/bi/anomalias/{id}/revisar` | BI_ANOMALIAS:decidir |  |
| GET | `/api/bi/auditoria/regras` | BI_AUDITORIA:consultar |  |
| GET | `/api/bi/auditorias` | BI_AUDITORIA:consultar |  |
| POST | `/api/bi/auditorias` | BI_AUDITORIA:executar |  |
| GET | `/api/bi/auditorias/{id}` | BI_AUDITORIA:consultar |  |
| GET | `/api/bi/catalogo-indicadores` | BI_INDICADORES:consultar |  |
| GET | `/api/bi/dashboards` | BI_DASHBOARDS:consultar |  |
| POST | `/api/bi/dashboards` | BI_DASHBOARDS:incluir |  |
| DELETE | `/api/bi/dashboards/{id}` | BI_DASHBOARDS:excluir |  |
| PUT | `/api/bi/dashboards/{id}` | BI_DASHBOARDS:alterar |  |
| GET | `/api/bi/dashboards/{id}/dados` | BI_DASHBOARDS:consultar |  |
| GET | `/api/bi/datasets` | BI_RELATORIOS:consultar |  |
| GET | `/api/bi/execucoes` | BI_AGENDADOS:consultar |  |
| GET | `/api/bi/execucoes/{id}/arquivo` | BI_AGENDADOS:consultar |  |
| GET | `/api/bi/executivo` | BI_PAINEL:consultar |  |
| POST | `/api/bi/fluxo/projecao` | BI_FLUXO:consultar |  |
| POST | `/api/bi/inconsistencias/{id}/tratar` | BI_AUDITORIA:alterar |  |
| GET | `/api/bi/indicadores` | BI_INDICADORES:consultar |  |
| POST | `/api/bi/indicadores` | BI_INDICADORES:incluir |  |
| GET | `/api/bi/indicadores/desvios` | BI_INDICADORES:consultar |  |
| POST | `/api/bi/indicadores/padrao` | BI_INDICADORES:incluir |  |
| POST | `/api/bi/indicadores/testar` | BI_INDICADORES:consultar |  |
| DELETE | `/api/bi/indicadores/{id}` | BI_INDICADORES:excluir |  |
| PUT | `/api/bi/indicadores/{id}` | BI_INDICADORES:alterar |  |
| PUT | `/api/bi/indicadores/{id}/catalogo` | BI_INDICADORES:alterar |  |
| GET | `/api/bi/indicadores/{id}/historico` | BI_INDICADORES:consultar |  |
| GET | `/api/bi/indicadores/{id}/rastreio` | BI_INDICADORES:consultar |  |
| GET | `/api/bi/margem` | BI_MARGEM:consultar |  |
| GET | `/api/bi/margem/filtros` | BI_MARGEM:consultar |  |
| GET | `/api/bi/metricas` | BI_PAINEL:consultar |  |
| GET | `/api/bi/metricas/{codigo}/documentos` | BI_PAINEL:consultar |  |
| GET | `/api/bi/metricas/{codigo}/serie` | BI_PAINEL:consultar |  |
| GET | `/api/bi/previsoes` | BI_PREVISOES:consultar |  |
| POST | `/api/bi/previsoes` | BI_PREVISOES:incluir |  |
| DELETE | `/api/bi/previsoes/{id}` | BI_PREVISOES:excluir |  |
| GET | `/api/bi/previsoes/{id}` | BI_PREVISOES:consultar |  |
| PUT | `/api/bi/previsoes/{id}` | BI_PREVISOES:alterar |  |
| POST | `/api/bi/previsoes/{id}/recalcular` | BI_PREVISOES:executar |  |
| GET | `/api/bi/relatorios` | BI_RELATORIOS:consultar |  |
| POST | `/api/bi/relatorios` | BI_RELATORIOS:incluir |  |
| POST | `/api/bi/relatorios/previa` | BI_RELATORIOS:executar |  |
| DELETE | `/api/bi/relatorios/{id}` | BI_RELATORIOS:excluir |  |
| PUT | `/api/bi/relatorios/{id}` | BI_RELATORIOS:alterar |  |
| POST | `/api/bi/relatorios/{id}/executar` | BI_RELATORIOS:executar |  |
| POST | `/api/bi/relatorios/{id}/exportar` | BI_RELATORIOS:exportar |  |
| GET | `/api/bi/usuarios` | BI_PAINEL:consultar | Usuários ativos com acesso à coligada (destinatários de alertas e relatórios). |

## cadastros

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/cadastros/casos` | CAD_GOVERNANCA:consultar |  |
| POST | `/api/cadastros/casos` | CAD_GOVERNANCA:incluir |  |
| POST | `/api/cadastros/casos/{id}/{acao}` | CAD_GOVERNANCA:consultar |  |
| GET | `/api/cadastros/classificacoes-fiscais/consulta` | FIS_REGRAS:consultar |  |
| GET | `/api/cadastros/classificacoes-fiscais/pendencias` | FIS_REGRAS:consultar |  |
| GET | `/api/cadastros/classificacoes-fiscais/{id}/ufs` | FIS_REGRAS:consultar |  |
| PUT | `/api/cadastros/classificacoes-fiscais/{id}/ufs` | FIS_REGRAS:alterar |  |
| POST | `/api/cadastros/clientes/bloqueios/{id}/desbloquear` | CAD_CREDITO:excluir |  |
| POST | `/api/cadastros/clientes/{id}/bloqueios` | CAD_CREDITO:incluir |  |
| GET | `/api/cadastros/clientes/{id}/credito` | CAD_CREDITO:consultar |  |
| PUT | `/api/cadastros/clientes/{id}/limites-condicao` | CAD_CREDITO:alterar |  |
| PUT | `/api/cadastros/clientes/{id}/perfil` | CAD_CREDITO:alterar |  |
| GET | `/api/cadastros/conflitos-dados` | CAD_GOVERNANCA:consultar |  |
| POST | `/api/cadastros/conflitos-dados/reprocessar` | CAD_GOVERNANCA:validar | Conflito cujo valor atual já é o recebido fica superado; cujo valor atual mudou é atualizado para análise. |
| POST | `/api/cadastros/conflitos-dados/{id}/decidir` | CAD_GOVERNANCA:homologar |  |
| DELETE | `/api/cadastros/contatos/{id}` | CAD_PARCEIROS:alterar |  |
| PUT | `/api/cadastros/contatos/{id}` | CAD_PARCEIROS:alterar |  |
| GET | `/api/cadastros/conversoes` | CAD_PRODUTOS:consultar |  |
| POST | `/api/cadastros/conversoes` | CAD_PRODUTOS:incluir |  |
| DELETE | `/api/cadastros/conversoes/{id}` | CAD_PRODUTOS:excluir |  |
| GET | `/api/cadastros/credito/parametros` | CAD_CREDITO:consultar |  |
| PUT | `/api/cadastros/credito/parametros` | CAD_CREDITO:alterar |  |
| GET | `/api/cadastros/duplicidades` | CAD_GOVERNANCA:consultar |  |
| POST | `/api/cadastros/duplicidades/falso-positivo` | CAD_GOVERNANCA:validar |  |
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
| GET | `/api/cadastros/parceiros/{id}/360` | CAD_PARCEIROS:consultar |  |
| GET | `/api/cadastros/parceiros/{id}/contatos` | CAD_PARCEIROS:consultar |  |
| POST | `/api/cadastros/parceiros/{id}/contatos` | CAD_PARCEIROS:alterar |  |
| GET | `/api/cadastros/parceiros/{id}/enderecos` | CAD_PARCEIROS:consultar |  |
| POST | `/api/cadastros/parceiros/{id}/enderecos` | CAD_PARCEIROS:alterar |  |
| GET | `/api/cadastros/parceiros/{id}/enderecos/{tipo}` | CAD_PARCEIROS:consultar |  |
| POST | `/api/cadastros/parceiros/{id}/homologar` | CAD_GOVERNANCA:homologar |  |
| DELETE | `/api/cadastros/produtos/imagens/{id}` | CAD_PRODUTOS:alterar |  |
| GET | `/api/cadastros/produtos/imagens/{id}` | CAD_PRODUTOS:consultar |  |
| GET | `/api/cadastros/produtos/{id}/classificacao` | CAD_PRODUTOS:consultar |  |
| PUT | `/api/cadastros/produtos/{id}/classificacao` | CAD_PRODUTOS:alterar |  |
| GET | `/api/cadastros/produtos/{id}/complemento` | CAD_PRODUTOS:consultar |  |
| PUT | `/api/cadastros/produtos/{id}/complemento` | CAD_PRODUTOS:alterar |  |
| GET | `/api/cadastros/produtos/{id}/ficha-tecnica` | CAD_PRODUTOS:consultar |  |
| PUT | `/api/cadastros/produtos/{id}/ficha-tecnica` | CAD_PRODUTOS:alterar |  |
| POST | `/api/cadastros/produtos/{id}/imagens` | CAD_PRODUTOS:alterar |  |
| POST | `/api/cadastros/produtos/{id}/variantes` | CAD_PRODUTOS:alterar |  |
| DELETE | `/api/cadastros/produtos/{id}/variantes/{variante_produto_id}` | CAD_PRODUTOS:alterar |  |
| GET | `/api/cadastros/regras-qualidade` | CAD_GOVERNANCA:consultar |  |
| POST | `/api/cadastros/regras-qualidade` | CAD_GOVERNANCA:regras |  |
| GET | `/api/cadastros/regras-qualidade/{codigo}/avaliacoes` | CAD_GOVERNANCA:consultar |  |
| POST | `/api/cadastros/regras-qualidade/{id}/avaliar` | CAD_GOVERNANCA:validar |  |
| POST | `/api/cadastros/regras-qualidade/{id}/desativar` | CAD_GOVERNANCA:regras |  |
| POST | `/api/cadastros/regras-qualidade/{id}/publicar` | CAD_GOVERNANCA:regras |  |
| POST | `/api/cadastros/regras-qualidade/{id}/simular` | CAD_GOVERNANCA:consultar | Roda sobre os cadastros sem gravar avaliação (antes de publicar). |
| POST | `/api/cadastros/regras-qualidade/{id}/testar` | CAD_GOVERNANCA:consultar |  |
| GET | `/api/cadastros/saneamento` | CAD_PARCEIROS:consultar |  |
| POST | `/api/cadastros/saneamento` | CAD_PARCEIROS:alterar |  |
| POST | `/api/cadastros/saneamento/{id}/decidir` | CAD_PARCEIROS:alterar |  |
| GET | `/api/cadastros/unidades/converter` | CAD_PRODUTOS:consultar |  |
| POST | `/api/cadastros/unidades/padrao` | CAD_PRODUTOS:incluir |  |
| GET | `/api/cadastros/unidades/sem-cadastro` | CAD_PRODUTOS:consultar |  |
| POST | `/api/corporativo/filiais/{id}/marcas` | CORP_UNIDADES:alterar |  |
| GET | `/api/corporativo/filiais/{id}/perfil` | CORP_UNIDADES:consultar |  |
| PUT | `/api/corporativo/filiais/{id}/perfil` | CORP_UNIDADES:alterar |  |
| POST | `/api/corporativo/filiais/{id}/regimes` | CORP_UNIDADES:alterar |  |
| POST | `/api/financeiro/titulos/{id}/bloquear-pagamento` | FIN_TITULOS:alterar |  |
| GET | `/api/financeiro/titulos/{id}/bloqueios` | FIN_TITULOS:consultar |  |
| POST | `/api/financeiro/titulos/{id}/liberar-pagamento` | FIN_TITULOS:alterar |  |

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

## comercial

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/crm/alcadas-desconto` | CRM_DESCONTOS:consultar |  |
| POST | `/api/crm/alcadas-desconto` | CRM_DESCONTOS:incluir |  |
| PUT | `/api/crm/alcadas-desconto/{id}` | CRM_DESCONTOS:alterar |  |
| POST | `/api/crm/atividades/{id}/concluir` | CRM_LEADS:alterar |  |
| GET | `/api/crm/canais` | CRM_EQUIPES:consultar |  |
| POST | `/api/crm/canais` | CRM_EQUIPES:incluir |  |
| PUT | `/api/crm/canais/{id}` | CRM_EQUIPES:alterar |  |
| GET | `/api/crm/cargas` | CRM_EXPEDICAO:consultar |  |
| POST | `/api/crm/cargas` | CRM_EXPEDICAO:incluir |  |
| GET | `/api/crm/cargas/notas-disponiveis` | CRM_EXPEDICAO:consultar |  |
| GET | `/api/crm/cargas/{id}` | CRM_EXPEDICAO:consultar |  |
| PUT | `/api/crm/cargas/{id}` | CRM_EXPEDICAO:alterar |  |
| POST | `/api/crm/cargas/{id}/cancelar` | CRM_EXPEDICAO:cancelar |  |
| POST | `/api/crm/cargas/{id}/entregar` | CRM_EXPEDICAO:alterar |  |
| POST | `/api/crm/cargas/{id}/expedir` | CRM_EXPEDICAO:expedir |  |
| GET | `/api/crm/cargas/{id}/romaneio` | CRM_EXPEDICAO:consultar |  |
| GET | `/api/crm/carteira` | CRM_CARTEIRA:consultar |  |
| POST | `/api/crm/carteira` | CRM_CARTEIRA:incluir |  |
| GET | `/api/crm/carteira/vinculos` | CRM_CARTEIRA:consultar |  |
| POST | `/api/crm/carteira/{id}/encerrar` | CRM_CARTEIRA:excluir |  |
| POST | `/api/crm/carteira/{id}/transferir` | CRM_CARTEIRA:alterar |  |
| GET | `/api/crm/catalogos` | CRM_CATALOGO:consultar |  |
| POST | `/api/crm/catalogos` | CRM_CATALOGO:incluir |  |
| GET | `/api/crm/catalogos/{id}` | CRM_CATALOGO:consultar |  |
| PUT | `/api/crm/catalogos/{id}` | CRM_CATALOGO:alterar |  |
| POST | `/api/crm/catalogos/{id}/encerrar` | CRM_CATALOGO:publicar |  |
| GET | `/api/crm/catalogos/{id}/pedidos` | CRM_CATALOGO:consultar |  |
| POST | `/api/crm/catalogos/{id}/pedidos` | CRM_CATALOGO:incluir |  |
| POST | `/api/crm/catalogos/{id}/publicar` | CRM_CATALOGO:publicar |  |
| GET | `/api/crm/catalogos/{id}/vitrine` | CRM_CATALOGO:consultar |  |
| POST | `/api/crm/comissoes/ajustes` | CRM_COMISSOES:incluir |  |
| POST | `/api/crm/comissoes/apurar` | CRM_COMISSOES:incluir |  |
| GET | `/api/crm/comissoes/extrato` | CRM_COMISSOES:consultar |  |
| GET | `/api/crm/comissoes/pagamentos` | CRM_COMISSOES:consultar |  |
| POST | `/api/crm/comissoes/pagamentos` | CRM_COMISSOES:pagar |  |
| POST | `/api/crm/comissoes/pagamentos/{id}/cancelar` | CRM_COMISSOES:cancelar |  |
| GET | `/api/crm/contratos` | CRM_CONTRATOS:consultar |  |
| POST | `/api/crm/contratos` | CRM_CONTRATOS:incluir |  |
| POST | `/api/crm/contratos/renovar-automaticos` | CRM_CONTRATOS:renovar |  |
| GET | `/api/crm/contratos/{id}` | CRM_CONTRATOS:consultar |  |
| PUT | `/api/crm/contratos/{id}` | CRM_CONTRATOS:alterar |  |
| POST | `/api/crm/contratos/{id}/encerrar` | CRM_CONTRATOS:cancelar |  |
| POST | `/api/crm/contratos/{id}/reajustar` | CRM_CONTRATOS:reajustar |  |
| POST | `/api/crm/contratos/{id}/renovar` | CRM_CONTRATOS:renovar |  |
| GET | `/api/crm/equipes` | CRM_EQUIPES:consultar |  |
| POST | `/api/crm/equipes` | CRM_EQUIPES:incluir |  |
| PUT | `/api/crm/equipes/{id}` | CRM_EQUIPES:alterar |  |
| GET | `/api/crm/estagios` | CRM_OPORTUNIDADES:consultar |  |
| POST | `/api/crm/estagios` | CRM_OPORTUNIDADES:alterar |  |
| PUT | `/api/crm/estagios/{id}` | CRM_OPORTUNIDADES:alterar |  |
| GET | `/api/crm/faturamento` | CRM_FATURAMENTO:consultar |  |
| POST | `/api/crm/faturamento/agrupado` | CRM_FATURAMENTO:faturar |  |
| GET | `/api/crm/faturamento/agrupaveis` | CRM_FATURAMENTO:consultar |  |
| GET | `/api/crm/garantias` | CRM_GARANTIAS:consultar |  |
| POST | `/api/crm/garantias/gerar` | CRM_GARANTIAS:incluir |  |
| POST | `/api/crm/garantias/{id}/acionar` | CRM_GARANTIAS:alterar |  |
| GET | `/api/crm/leads` | CRM_LEADS:consultar |  |
| POST | `/api/crm/leads` | CRM_LEADS:incluir |  |
| GET | `/api/crm/leads/{id}` | CRM_LEADS:consultar |  |
| PUT | `/api/crm/leads/{id}` | CRM_LEADS:alterar |  |
| POST | `/api/crm/leads/{id}/atividades` | CRM_LEADS:alterar |  |
| POST | `/api/crm/leads/{id}/converter` | CRM_LEADS:converter |  |
| POST | `/api/crm/leads/{id}/desqualificar` | CRM_LEADS:alterar |  |
| POST | `/api/crm/leads/{id}/qualificar` | CRM_LEADS:alterar |  |
| GET | `/api/crm/metas` | CRM_METAS:consultar |  |
| POST | `/api/crm/metas` | CRM_METAS:incluir |  |
| DELETE | `/api/crm/metas/{id}` | CRM_METAS:excluir |  |
| PUT | `/api/crm/metas/{id}` | CRM_METAS:alterar |  |
| GET | `/api/crm/oportunidades` | CRM_OPORTUNIDADES:consultar |  |
| POST | `/api/crm/oportunidades` | CRM_OPORTUNIDADES:incluir |  |
| GET | `/api/crm/oportunidades/kanban` | CRM_OPORTUNIDADES:consultar |  |
| GET | `/api/crm/oportunidades/{id}` | CRM_OPORTUNIDADES:consultar |  |
| PUT | `/api/crm/oportunidades/{id}` | CRM_OPORTUNIDADES:alterar |  |
| POST | `/api/crm/oportunidades/{id}/atividades` | CRM_OPORTUNIDADES:alterar |  |
| POST | `/api/crm/oportunidades/{id}/ganhar` | CRM_OPORTUNIDADES:converter |  |
| POST | `/api/crm/oportunidades/{id}/mover` | CRM_OPORTUNIDADES:alterar |  |
| POST | `/api/crm/oportunidades/{id}/orcamento` | CRM_OPORTUNIDADES:alterar |  |
| POST | `/api/crm/oportunidades/{id}/perder` | CRM_OPORTUNIDADES:alterar |  |
| GET | `/api/crm/orcamentos` | CRM_ORCAMENTOS:consultar |  |
| POST | `/api/crm/orcamentos` | CRM_ORCAMENTOS:incluir |  |
| GET | `/api/crm/orcamentos/{id}` | CRM_ORCAMENTOS:consultar |  |
| PUT | `/api/crm/orcamentos/{id}` | CRM_ORCAMENTOS:alterar |  |
| POST | `/api/crm/orcamentos/{id}/aceitar` | CRM_ORCAMENTOS:alterar |  |
| POST | `/api/crm/orcamentos/{id}/aprovar` | CRM_ORCAMENTOS:aprovar |  |
| POST | `/api/crm/orcamentos/{id}/cancelar` | CRM_ORCAMENTOS:cancelar |  |
| POST | `/api/crm/orcamentos/{id}/converter` | CRM_ORCAMENTOS:converter |  |
| POST | `/api/crm/orcamentos/{id}/enviar` | CRM_ORCAMENTOS:enviar |  |
| POST | `/api/crm/orcamentos/{id}/nova-versao` | CRM_ORCAMENTOS:incluir |  |
| POST | `/api/crm/orcamentos/{id}/recusar` | CRM_ORCAMENTOS:alterar |  |
| POST | `/api/crm/orcamentos/{id}/reprovar` | CRM_ORCAMENTOS:aprovar |  |
| POST | `/api/crm/orcamentos/{id}/reservar` | CRM_ORCAMENTOS:alterar |  |
| GET | `/api/crm/politicas-desconto` | CRM_DESCONTOS:consultar |  |
| POST | `/api/crm/politicas-desconto` | CRM_DESCONTOS:incluir |  |
| POST | `/api/crm/politicas-desconto/avaliar` | CRM_DESCONTOS:consultar |  |
| PUT | `/api/crm/politicas-desconto/{id}` | CRM_DESCONTOS:alterar |  |
| GET | `/api/crm/politicas-garantia` | CRM_GARANTIAS:consultar |  |
| POST | `/api/crm/politicas-garantia` | CRM_GARANTIAS:incluir |  |
| PUT | `/api/crm/politicas-garantia/{id}` | CRM_GARANTIAS:alterar |  |
| GET | `/api/crm/relatorios/{tipo}` | CRM_REVOPS:consultar |  |
| GET | `/api/crm/reservas` | CRM_RESERVAS:consultar |  |
| POST | `/api/crm/reservas` | CRM_RESERVAS:incluir |  |
| GET | `/api/crm/reservas/disponibilidade` | CRM_RESERVAS:consultar |  |
| POST | `/api/crm/reservas/expirar` | CRM_RESERVAS:alterar |  |
| POST | `/api/crm/reservas/{id}/cancelar` | CRM_RESERVAS:cancelar |  |
| POST | `/api/crm/reservas/{id}/consumir` | CRM_RESERVAS:alterar |  |
| POST | `/api/crm/reservas/{id}/prorrogar` | CRM_RESERVAS:alterar |  |
| GET | `/api/crm/revops` | CRM_REVOPS:consultar |  |
| GET | `/api/crm/separacoes` | CRM_SEPARACAO:consultar |  |
| POST | `/api/crm/separacoes` | CRM_SEPARACAO:incluir |  |
| GET | `/api/crm/separacoes/pedidos` | CRM_SEPARACAO:consultar |  |
| GET | `/api/crm/separacoes/{id}` | CRM_SEPARACAO:consultar |  |
| POST | `/api/crm/separacoes/{id}/apontar` | CRM_SEPARACAO:alterar |  |
| POST | `/api/crm/separacoes/{id}/cancelar` | CRM_SEPARACAO:cancelar |  |
| POST | `/api/crm/separacoes/{id}/conferir` | CRM_SEPARACAO:conferir |  |
| POST | `/api/crm/separacoes/{id}/faturar` | CRM_SEPARACAO:faturar |  |
| GET | `/api/crm/simulacoes` | CRM_SIMULADOR:consultar |  |
| POST | `/api/crm/simulacoes` | CRM_SIMULADOR:incluir |  |
| DELETE | `/api/crm/simulacoes/{id}` | CRM_SIMULADOR:excluir |  |
| GET | `/api/crm/simulacoes/{id}` | CRM_SIMULADOR:consultar |  |
| PUT | `/api/crm/simulacoes/{id}` | CRM_SIMULADOR:alterar |  |
| POST | `/api/crm/simulacoes/{id}/escolher/{cenario_id}` | CRM_SIMULADOR:alterar |  |
| GET | `/api/crm/trocas` | CRM_TROCAS:consultar |  |
| POST | `/api/crm/trocas` | CRM_TROCAS:incluir |  |
| GET | `/api/crm/trocas/nota/{id}` | CRM_TROCAS:consultar |  |
| GET | `/api/crm/trocas/{id}` | CRM_TROCAS:consultar |  |
| POST | `/api/crm/trocas/{id}/aprovar` | CRM_TROCAS:aprovar |  |
| POST | `/api/crm/trocas/{id}/cancelar` | CRM_TROCAS:cancelar |  |
| POST | `/api/crm/trocas/{id}/executar` | CRM_TROCAS:executar |  |

## compras

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/compras/aprovacoes` | CMP_COTACOES:consultar |  |
| GET | `/api/compras/avaliacoes` | CMP_AVALIACAO:consultar |  |
| POST | `/api/compras/avaliacoes` | CMP_AVALIACAO:incluir |  |
| GET | `/api/compras/avaliacoes/previa` | CMP_AVALIACAO:consultar |  |
| GET | `/api/compras/avaliacoes/{id}` | CMP_AVALIACAO:consultar |  |
| PUT | `/api/compras/avaliacoes/{id}` | CMP_AVALIACAO:alterar |  |
| POST | `/api/compras/avaliacoes/{id}/concluir` | CMP_AVALIACAO:concluir |  |
| GET | `/api/compras/catalogo` | CMP_CONTRATOS:consultar |  |
| GET | `/api/compras/categorias` | CMP_CATEGORIAS:consultar |  |
| POST | `/api/compras/categorias` | CMP_CATEGORIAS:incluir |  |
| GET | `/api/compras/categorias/{id}` | CMP_CATEGORIAS:consultar |  |
| PUT | `/api/compras/categorias/{id}` | CMP_CATEGORIAS:alterar |  |
| GET | `/api/compras/compartilhadas` | CMP_COMPARTILHADAS:consultar |  |
| POST | `/api/compras/compartilhadas` | CMP_COMPARTILHADAS:incluir |  |
| GET | `/api/compras/compartilhadas/candidatas` | CMP_COMPARTILHADAS:consultar | Requisições aprovadas, spot e sem cotação nas filiais permitidas da coligada (podem entrar numa compra). |
| GET | `/api/compras/compartilhadas/{id}` | CMP_COMPARTILHADAS:consultar |  |
| POST | `/api/compras/compartilhadas/{id}/cancelar` | CMP_COMPARTILHADAS:cancelar |  |
| POST | `/api/compras/compartilhadas/{id}/recebimentos` | CMP_COMPARTILHADAS:receber | A filial de destino confere a sua parte da OC; o aceite é o de sempre (`/compras/recebimentos/{id}/aceitar`). |
| GET | `/api/compras/contratos` | CMP_CONTRATOS:consultar |  |
| POST | `/api/compras/contratos` | CMP_CONTRATOS:incluir |  |
| GET | `/api/compras/contratos/{id}` | CMP_CONTRATOS:consultar |  |
| PUT | `/api/compras/contratos/{id}` | CMP_CONTRATOS:alterar |  |
| POST | `/api/compras/contratos/{id}/ativar` | CMP_CONTRATOS:ativar |  |
| POST | `/api/compras/contratos/{id}/liberar` | CMP_CONTRATOS:liberar |  |
| POST | `/api/compras/contratos/{id}/reajustar` | CMP_CONTRATOS:reajustar |  |
| POST | `/api/compras/contratos/{id}/situacao` | CMP_CONTRATOS:encerrar |  |
| POST | `/api/compras/convites-fornecedor/{token}/concluir` | autenticado |  |
| POST | `/api/compras/convites-fornecedor/{token}/documentos` | autenticado | Uso limitado do convite: o fornecedor só envia documentos deste cadastro, até a expiração. |
| GET | `/api/compras/devolucoes` | CMP_DEVOLUCOES:consultar |  |
| POST | `/api/compras/devolucoes` | CMP_DEVOLUCOES:incluir |  |
| GET | `/api/compras/devolucoes/{id}` | CMP_DEVOLUCOES:consultar |  |
| PUT | `/api/compras/devolucoes/{id}` | CMP_DEVOLUCOES:incluir |  |
| POST | `/api/compras/devolucoes/{id}/autorizar` | CMP_DEVOLUCOES:autorizar |  |
| POST | `/api/compras/devolucoes/{id}/cancelar` | CMP_DEVOLUCOES:cancelar |  |
| POST | `/api/compras/devolucoes/{id}/expedir` | CMP_DEVOLUCOES:expedir |  |
| POST | `/api/compras/devolucoes/{id}/inspecionar` | CMP_DEVOLUCOES:inspecionar |  |
| GET | `/api/compras/divergencias` | CMP_NOTAS:consultar |  |
| GET | `/api/compras/divergencias/{id}` | CMP_NOTAS:consultar |  |
| PUT | `/api/compras/divergencias/{id}` | CMP_NOTAS:decidir |  |
| POST | `/api/compras/divergencias/{id}/decidir` | CMP_NOTAS:decidir |  |
| GET | `/api/compras/emergenciais` | CMP_EMERGENCIAIS:consultar |  |
| POST | `/api/compras/emergenciais` | CMP_EMERGENCIAIS:incluir |  |
| GET | `/api/compras/emergenciais/{id}` | CMP_EMERGENCIAIS:consultar |  |
| PUT | `/api/compras/emergenciais/{id}` | CMP_EMERGENCIAIS:alterar |  |
| POST | `/api/compras/emergenciais/{id}/decidir` | CMP_EMERGENCIAIS:aprovar |  |
| POST | `/api/compras/emergenciais/{id}/emitir` | CMP_EMERGENCIAIS:emitir |  |
| GET | `/api/compras/fila` | CMP_TRIAGEM:consultar |  |
| POST | `/api/compras/fila/consolidar` | CMP_TRIAGEM:consolidar |  |
| PUT | `/api/compras/fila/{id}/atribuir` | CMP_TRIAGEM:alterar |  |
| GET | `/api/compras/fornecedores-ciclo` | CMP_DESENV_FORNECEDOR:consultar |  |
| POST | `/api/compras/fornecedores-ciclo/convites` | CMP_DESENV_FORNECEDOR:convidar |  |
| GET | `/api/compras/fornecedores-ciclo/{id}` | CMP_DESENV_FORNECEDOR:consultar |  |
| POST | `/api/compras/fornecedores-ciclo/{id}/bloquear` | CMP_DESENV_FORNECEDOR:bloquear |  |
| POST | `/api/compras/fornecedores-ciclo/{id}/concluir-envio` | CMP_DESENV_FORNECEDOR:revisar |  |
| POST | `/api/compras/fornecedores-ciclo/{id}/documentos` | CMP_DESENV_FORNECEDOR:revisar |  |
| POST | `/api/compras/fornecedores-ciclo/{id}/documentos/{doc_id}/revisar` | CMP_DESENV_FORNECEDOR:revisar |  |
| GET | `/api/compras/fornecedores-ciclo/{id}/excecoes` | CMP_DESENV_FORNECEDOR:consultar |  |
| POST | `/api/compras/fornecedores-ciclo/{id}/excecoes` | CMP_DESENV_FORNECEDOR:avaliar |  |
| POST | `/api/compras/fornecedores-ciclo/{id}/excecoes/{ex_id}/decidir` | CMP_DESENV_FORNECEDOR:bloquear |  |
| POST | `/api/compras/fornecedores-ciclo/{id}/planos` | CMP_DESENV_FORNECEDOR:avaliar |  |
| POST | `/api/compras/fornecedores-ciclo/{id}/planos/{pid}/concluir` | CMP_DESENV_FORNECEDOR:avaliar |  |
| POST | `/api/compras/fornecedores-ciclo/{id}/planos/{pid}/validar` | CMP_DESENV_FORNECEDOR:aprovar |  |
| POST | `/api/compras/fornecedores-ciclo/{id}/qualificacoes/{qid}/aprovar` | autenticado |  |
| POST | `/api/compras/fornecedores-ciclo/{id}/qualificacoes/{qid}/avaliar` | CMP_DESENV_FORNECEDOR:avaliar |  |
| POST | `/api/compras/fornecedores-ciclo/{id}/qualificacoes/{qid}/reprovar` | CMP_DESENV_FORNECEDOR:aprovar |  |
| POST | `/api/compras/fornecedores-ciclo/{id}/requalificar` | CMP_DESENV_FORNECEDOR:avaliar |  |
| POST | `/api/compras/fornecedores-ciclo/{id}/scorecards` | CMP_DESENV_FORNECEDOR:scorecard |  |
| POST | `/api/compras/fornecedores-ciclo/{id}/scorecards/{sid}/contestar` | CMP_DESENV_FORNECEDOR:consultar |  |
| POST | `/api/compras/fornecedores-ciclo/{id}/scorecards/{sid}/publicar` | CMP_DESENV_FORNECEDOR:scorecard |  |
| POST | `/api/compras/fornecedores-ciclo/{id}/scorecards/{sid}/responder` | CMP_DESENV_FORNECEDOR:scorecard |  |
| GET | `/api/compras/homologacoes` | CMP_HOMOLOGACAO:consultar |  |
| POST | `/api/compras/homologacoes` | CMP_HOMOLOGACAO:incluir |  |
| GET | `/api/compras/homologacoes/{id}` | CMP_HOMOLOGACAO:consultar |  |
| PUT | `/api/compras/homologacoes/{id}` | CMP_HOMOLOGACAO:alterar |  |
| POST | `/api/compras/homologacoes/{id}/aprovar` | CMP_HOMOLOGACAO:aprovar |  |
| POST | `/api/compras/homologacoes/{id}/situacao` | CMP_HOMOLOGACAO:aprovar |  |
| GET | `/api/compras/metas` | CMP_PAINEL:consultar |  |
| PUT | `/api/compras/metas` | CMP_PAINEL:alterar |  |
| GET | `/api/compras/nc-fornecimento` | CMP_RECEBIMENTOS:consultar |  |
| POST | `/api/compras/nc-fornecimento` | CMP_RECEBIMENTOS:incluir |  |
| POST | `/api/compras/nc-fornecimento/{id}/{acao}` | CMP_RECEBIMENTOS:alterar |  |
| GET | `/api/compras/notas` | CMP_NOTAS:consultar |  |
| POST | `/api/compras/notas` | CMP_NOTAS:incluir |  |
| GET | `/api/compras/notas/{id}` | CMP_NOTAS:consultar |  |
| PUT | `/api/compras/notas/{id}` | CMP_NOTAS:incluir |  |
| POST | `/api/compras/notas/{id}/cancelar` | CMP_NOTAS:cancelar |  |
| POST | `/api/compras/notas/{id}/liberar` | CMP_NOTAS:liberar |  |
| POST | `/api/compras/notas/{id}/reconferir` | CMP_NOTAS:incluir |  |
| GET | `/api/compras/ordens` | CMP_ORDENS:consultar |  |
| GET | `/api/compras/ordens/{id}` | CMP_ORDENS:consultar |  |
| POST | `/api/compras/ordens/{id}/confirmar` | CMP_ORDENS:confirmar |  |
| POST | `/api/compras/ordens/{id}/custos` | CMP_ORDENS:alterar |  |
| DELETE | `/api/compras/ordens/{id}/custos/{custo_id}` | CMP_ORDENS:alterar |  |
| POST | `/api/compras/ordens/{id}/encerrar-saldo` | CMP_ORDENS:encerrar |  |
| GET | `/api/compras/ordens/{id}/exportar` | CMP_COTACOES:consultar |  |
| POST | `/api/compras/ordens/{id}/followups` | CMP_ORDENS:alterar |  |
| POST | `/api/compras/ordens/{id}/revisoes` | CMP_ORDENS:alterar |  |
| GET | `/api/compras/ordens/{id}/versoes` | CMP_ORDENS:consultar |  |
| GET | `/api/compras/p2p/{requisicao_id}` | CMP_COTACOES:consultar |  |
| GET | `/api/compras/painel` | CMP_PAINEL:consultar |  |
| GET | `/api/compras/propostas` | CMP_RFQ:consultar |  |
| GET | `/api/compras/propostas/{id}` | CMP_RFQ:consultar |  |
| GET | `/api/compras/recebimentos` | CMP_RECEBIMENTOS:consultar |  |
| POST | `/api/compras/recebimentos` | CMP_RECEBIMENTOS:incluir |  |
| GET | `/api/compras/recebimentos/{id}` | CMP_RECEBIMENTOS:consultar |  |
| PUT | `/api/compras/recebimentos/{id}` | CMP_RECEBIMENTOS:incluir |  |
| POST | `/api/compras/recebimentos/{id}/aceitar` | CMP_RECEBIMENTOS:aceitar |  |
| POST | `/api/compras/recebimentos/{id}/estornar` | CMP_RECEBIMENTOS:estornar |  |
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
| GET | `/api/compras/rfqs` | CMP_RFQ:consultar |  |
| POST | `/api/compras/rfqs` | CMP_RFQ:incluir |  |
| GET | `/api/compras/rfqs/{id}` | CMP_RFQ:consultar |  |
| PUT | `/api/compras/rfqs/{id}` | CMP_RFQ:alterar |  |
| POST | `/api/compras/rfqs/{id}/adjudicar` | CMP_RFQ:adjudicar |  |
| POST | `/api/compras/rfqs/{id}/cancelar` | CMP_RFQ:cancelar |  |
| POST | `/api/compras/rfqs/{id}/contrapropostas` | CMP_RFQ:negociar |  |
| POST | `/api/compras/rfqs/{id}/contrato` | CMP_CONTRATOS:incluir |  |
| POST | `/api/compras/rfqs/{id}/declinar` | CMP_RFQ:alterar |  |
| POST | `/api/compras/rfqs/{id}/enviar` | CMP_RFQ:enviar |  |
| GET | `/api/compras/rfqs/{id}/mapa` | CMP_RFQ:consultar |  |
| GET | `/api/compras/rfqs/{id}/negociacoes` | CMP_RFQ:consultar |  |
| POST | `/api/compras/rfqs/{id}/propostas` | CMP_RFQ:alterar |  |
| POST | `/api/compras/rfqs/{id}/propostas/{cotacao_id}/desclassificar` | CMP_RFQ:alterar |  |
| POST | `/api/compras/rfqs/{id}/rodadas` | CMP_RFQ:negociar |  |
| POST | `/api/compras/rfqs/{rfq_id}/propostas/{cotacao_id}/avaliacao-tecnica` | CMP_RFQ:alterar |  |
| GET | `/api/compras/savings` | CMP_SAVINGS:consultar |  |
| POST | `/api/compras/savings` | CMP_SAVINGS:apurar |  |
| GET | `/api/compras/savings/{id}` | CMP_SAVINGS:consultar |  |
| POST | `/api/compras/savings/{id}/reapurar` | CMP_SAVINGS:apurar |  |
| POST | `/api/compras/savings/{id}/validar` | CMP_SAVINGS:validar |  |
| GET | `/api/compras/scorecard/regra` | CMP_DESENV_FORNECEDOR:consultar |  |
| POST | `/api/compras/scorecard/regra` | CMP_DESENV_FORNECEDOR:scorecard |  |
| GET | `/api/compras/triagem/{id}` | CMP_TRIAGEM:consultar |  |
| POST | `/api/compras/triagem/{id}` | CMP_TRIAGEM:triar |  |

## comunicacao

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/chat/conversas` | autenticado |  |
| POST | `/api/chat/conversas` | autenticado |  |
| GET | `/api/chat/conversas/{id}/mensagens` | autenticado |  |
| POST | `/api/chat/conversas/{id}/mensagens` | autenticado |  |
| GET | `/api/chat/conversas/{id}/participantes` | autenticado |  |
| POST | `/api/chat/conversas/{id}/participantes` | autenticado |  |
| POST | `/api/chat/conversas/{id}/sair` | autenticado |  |
| GET | `/api/chat/usuarios` | autenticado | Para o autocompletar do @: e-mails dos usuários ativos. |

## consultas

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/consultas-sql` | CONSULTAS_SQL:consultar |  |
| POST | `/api/consultas-sql` | CONSULTAS_SQL:incluir |  |
| POST | `/api/consultas-sql/previa` | CONSULTAS_SQL:executar | Executa o texto do editor (ainda não salvo) com as mesmas validações e limites do Executar. |
| POST | `/api/consultas-sql/testar` | CONSULTAS_SQL:incluir |  |
| DELETE | `/api/consultas-sql/{id}` | CONSULTAS_SQL:excluir |  |
| GET | `/api/consultas-sql/{id}` | CONSULTAS_SQL:consultar |  |
| PUT | `/api/consultas-sql/{id}` | CONSULTAS_SQL:alterar |  |
| POST | `/api/consultas-sql/{id}/executar` | CONSULTAS_SQL:executar |  |
| GET | `/api/consultas/dicionario` | CONSULTAS_SQL:consultar |  |
| GET | `/api/consultas/dicionario/juncao` | CONSULTAS_SQL:consultar |  |
| POST | `/api/consultas/dicionario/regenerar` | CONSULTAS_SQL:alterar | Regrava dic_tabelas/dic_colunas (as visões vw_dicionario_*) com as contagens atuais. |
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

## contratos

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/contratos/aditivos` | CTR_ADITIVOS:consultar |  |
| POST | `/api/contratos/aditivos` | CTR_ADITIVOS:incluir |  |
| GET | `/api/contratos/aditivos/{id}` | CTR_ADITIVOS:consultar |  |
| PUT | `/api/contratos/aditivos/{id}` | CTR_ADITIVOS:alterar |  |
| POST | `/api/contratos/aditivos/{id}/aprovar` | CTR_ADITIVOS:aprovar |  |
| POST | `/api/contratos/aditivos/{id}/cancelar` | CTR_ADITIVOS:alterar |  |
| GET | `/api/contratos/alertas` | CTR_RENOVACOES:consultar |  |
| POST | `/api/contratos/alertas/{id}/{acao}` | CTR_RENOVACOES:alterar |  |
| GET | `/api/contratos/clausulas-modelo` | CTR_CLAUSULAS:consultar |  |
| POST | `/api/contratos/clausulas-modelo` | CTR_CLAUSULAS:incluir |  |
| GET | `/api/contratos/clausulas-modelo/{id}` | CTR_CLAUSULAS:consultar |  |
| PUT | `/api/contratos/clausulas-modelo/{id}` | CTR_CLAUSULAS:alterar |  |
| GET | `/api/contratos/contratos` | CTR_CONTRATOS:consultar |  |
| POST | `/api/contratos/contratos` | CTR_CONTRATOS:incluir |  |
| GET | `/api/contratos/contratos/{id}` | CTR_CONTRATOS:consultar |  |
| PUT | `/api/contratos/contratos/{id}` | CTR_CONTRATOS:alterar |  |
| POST | `/api/contratos/contratos/{id}/aprovacoes` | CTR_CONTRATOS:aprovar |  |
| POST | `/api/contratos/contratos/{id}/assinaturas` | CTR_CONTRATOS:assinar |  |
| POST | `/api/contratos/contratos/{id}/cancelar` | CTR_CONTRATOS:cancelar |  |
| POST | `/api/contratos/contratos/{id}/cronograma` | CTR_CONTRATOS:alterar |  |
| POST | `/api/contratos/contratos/{id}/encerrar` | CTR_CONTRATOS:encerrar |  |
| POST | `/api/contratos/contratos/{id}/enviar-assinatura` | CTR_CONTRATOS:assinar |  |
| POST | `/api/contratos/contratos/{id}/enviar-revisao` | CTR_CONTRATOS:alterar |  |
| POST | `/api/contratos/contratos/{id}/parcelas/{parcela_id}/faturar` | CTR_CONTRATOS:faturar |  |
| POST | `/api/contratos/contratos/{id}/parecer-juridico` | CTR_CONTRATOS:aprovar |  |
| POST | `/api/contratos/contratos/{id}/sincronizar-envelope` | CTR_CONTRATOS:assinar |  |
| GET | `/api/contratos/contratos/{id}/versoes/{versao_id}` | CTR_CONTRATOS:consultar |  |
| GET | `/api/contratos/garantias` | CTR_GARANTIAS:consultar |  |
| POST | `/api/contratos/garantias` | CTR_GARANTIAS:incluir |  |
| GET | `/api/contratos/garantias/{id}` | CTR_GARANTIAS:consultar |  |
| PUT | `/api/contratos/garantias/{id}` | CTR_GARANTIAS:alterar |  |
| POST | `/api/contratos/garantias/{id}/executar` | CTR_GARANTIAS:executar |  |
| POST | `/api/contratos/garantias/{id}/liberar` | CTR_GARANTIAS:alterar |  |
| GET | `/api/contratos/medicoes` | CTR_MEDICOES:consultar |  |
| POST | `/api/contratos/medicoes` | CTR_MEDICOES:incluir |  |
| GET | `/api/contratos/medicoes/{id}` | CTR_MEDICOES:consultar |  |
| PUT | `/api/contratos/medicoes/{id}` | CTR_MEDICOES:alterar |  |
| POST | `/api/contratos/medicoes/{id}/aprovar` | CTR_MEDICOES:aprovar |  |
| POST | `/api/contratos/medicoes/{id}/cancelar` | CTR_MEDICOES:alterar |  |
| POST | `/api/contratos/medicoes/{id}/faturar` | CTR_MEDICOES:faturar |  |
| GET | `/api/contratos/obrigacoes` | CTR_CLAUSULAS:consultar |  |
| POST | `/api/contratos/obrigacoes` | CTR_CLAUSULAS:incluir |  |
| GET | `/api/contratos/obrigacoes/{id}` | CTR_CLAUSULAS:consultar |  |
| PUT | `/api/contratos/obrigacoes/{id}` | CTR_CLAUSULAS:alterar |  |
| POST | `/api/contratos/obrigacoes/{id}/cumprir` | CTR_CLAUSULAS:alterar |  |
| POST | `/api/contratos/obrigacoes/{id}/descumprir` | CTR_CLAUSULAS:alterar |  |
| POST | `/api/contratos/obrigacoes/{id}/entregas/{entrega_id}/aceitar` | CTR_CLAUSULAS:alterar |  |
| GET | `/api/contratos/painel` | CTR_CONTRATOS:consultar |  |
| GET | `/api/contratos/prazos/calcular` | JUR_PROCESSOS:consultar |  |
| GET | `/api/contratos/processos` | JUR_PROCESSOS:consultar |  |
| POST | `/api/contratos/processos` | JUR_PROCESSOS:incluir |  |
| GET | `/api/contratos/processos/{id}` | JUR_PROCESSOS:consultar |  |
| PUT | `/api/contratos/processos/{id}` | JUR_PROCESSOS:alterar |  |
| POST | `/api/contratos/processos/{id}/andamentos` | JUR_PROCESSOS:alterar |  |
| POST | `/api/contratos/processos/{id}/audiencias` | JUR_PROCESSOS:alterar |  |
| PUT | `/api/contratos/processos/{id}/audiencias/{audiencia_id}` | JUR_PROCESSOS:alterar |  |
| POST | `/api/contratos/processos/{id}/encerrar` | JUR_PROCESSOS:encerrar |  |
| POST | `/api/contratos/processos/{id}/instancia` | JUR_PROCESSOS:alterar |  |
| POST | `/api/contratos/processos/{id}/prazos` | JUR_PROCESSOS:alterar |  |
| POST | `/api/contratos/processos/{id}/prazos/{prazo_id}/cumprir` | JUR_PROCESSOS:alterar |  |
| POST | `/api/contratos/processos/{id}/reavaliar` | JUR_PROCESSOS:provisionar |  |
| GET | `/api/contratos/procuracoes` | JUR_PROCURACOES:consultar |  |
| POST | `/api/contratos/procuracoes` | JUR_PROCURACOES:incluir |  |
| GET | `/api/contratos/procuracoes/{id}` | JUR_PROCURACOES:consultar |  |
| PUT | `/api/contratos/procuracoes/{id}` | JUR_PROCURACOES:alterar |  |
| POST | `/api/contratos/procuracoes/{id}/revogar` | JUR_PROCURACOES:revogar |  |
| GET | `/api/contratos/reajustes` | CTR_ADITIVOS:consultar |  |
| POST | `/api/contratos/reajustes` | CTR_ADITIVOS:incluir |  |
| GET | `/api/contratos/reajustes/{id}` | CTR_ADITIVOS:consultar |  |
| PUT | `/api/contratos/reajustes/{id}` | CTR_ADITIVOS:alterar |  |
| POST | `/api/contratos/reajustes/{id}/aplicar` | CTR_ADITIVOS:aprovar |  |
| POST | `/api/contratos/reajustes/{id}/cancelar` | CTR_ADITIVOS:alterar |  |
| GET | `/api/contratos/renovacoes` | CTR_RENOVACOES:consultar |  |
| POST | `/api/contratos/renovacoes` | CTR_RENOVACOES:incluir |  |
| GET | `/api/contratos/renovacoes/{id}` | CTR_RENOVACOES:consultar |  |
| PUT | `/api/contratos/renovacoes/{id}` | CTR_RENOVACOES:alterar |  |
| POST | `/api/contratos/renovacoes/{id}/decidir` | CTR_RENOVACOES:alterar |  |
| GET | `/api/contratos/rescisoes` | CTR_RESCISOES:consultar |  |
| POST | `/api/contratos/rescisoes` | CTR_RESCISOES:incluir |  |
| GET | `/api/contratos/rescisoes/{id}` | CTR_RESCISOES:consultar |  |
| PUT | `/api/contratos/rescisoes/{id}` | CTR_RESCISOES:alterar |  |
| POST | `/api/contratos/rescisoes/{id}/aprovar` | CTR_RESCISOES:aprovar |  |
| POST | `/api/contratos/rescisoes/{id}/cancelar` | CTR_RESCISOES:alterar |  |
| POST | `/api/contratos/rescisoes/{id}/efetivar` | CTR_RESCISOES:efetivar |  |
| POST | `/api/contratos/verificar-vencimentos` | CTR_RENOVACOES:alterar |  |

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
| GET | `/api/corporativo/centros-resultado/atribuicao` | CORP_UNIDADES:consultar | A qual centro de resultado cada centro de custo pertencia na data (relatórios históricos). |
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
| GET | `/api/corporativo/mudancas-org` | CORP_MUDANCA_ORG:consultar |  |
| POST | `/api/corporativo/mudancas-org` | CORP_MUDANCA_ORG:incluir |  |
| GET | `/api/corporativo/mudancas-org/{id}` | CORP_MUDANCA_ORG:consultar |  |
| PUT | `/api/corporativo/mudancas-org/{id}` | CORP_MUDANCA_ORG:incluir |  |
| POST | `/api/corporativo/mudancas-org/{id}/{acao}` | CORP_MUDANCA_ORG:consultar |  |
| GET | `/api/corporativo/organograma` | CORP_ORGANOGRAMA:consultar |  |
| POST | `/api/corporativo/organograma` | CORP_ORGANOGRAMA:incluir |  |
| GET | `/api/corporativo/organograma-versoes` | CORP_ORGANOGRAMA:consultar |  |
| GET | `/api/corporativo/organograma-versoes/comparar` | CORP_ORGANOGRAMA:consultar |  |
| GET | `/api/corporativo/organograma-versoes/em` | CORP_ORGANOGRAMA:consultar |  |
| GET | `/api/corporativo/organograma/superior/{usuario_id}` | CORP_ORGANOGRAMA:consultar |  |
| PUT | `/api/corporativo/organograma/{id}` | CORP_ORGANOGRAMA:alterar |  |
| GET | `/api/corporativo/organograma/{id}/cadeia` | CORP_ORGANOGRAMA:consultar |  |
| GET | `/api/corporativo/politicas` | CORP_POLITICAS:consultar |  |
| POST | `/api/corporativo/politicas` | CORP_POLITICAS:incluir |  |
| PUT | `/api/corporativo/politicas/{id}` | CORP_POLITICAS:alterar |  |
| POST | `/api/corporativo/politicas/{id}/ciencia` | autenticado |  |
| GET | `/api/corporativo/politicas/{id}/ciencias` | CORP_POLITICAS:consultar |  |
| POST | `/api/corporativo/politicas/{id}/revogar` | CORP_POLITICAS:aprovar |  |
| GET | `/api/corporativo/politicas/{id}/simular` | CORP_POLITICAS:consultar | Antes de publicar: políticas vigentes que conflitariam (mesmo tipo, unidade e vigência). |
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

## desenvolvimento

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/desenvolvimento/aguardando-avaliacao` | RH_PDI:avaliar |  |
| GET | `/api/desenvolvimento/candidaturas/{id}/base-legal` | RH_RECRUTAMENTO:consultar |  |
| PUT | `/api/desenvolvimento/candidaturas/{id}/base-legal` | RH_RECRUTAMENTO:alterar |  |
| GET | `/api/desenvolvimento/capacidade` | RH_CAPACIDADE:consultar |  |
| POST | `/api/desenvolvimento/capacidade` | RH_CAPACIDADE:incluir |  |
| GET | `/api/desenvolvimento/capacidade/{id}` | RH_CAPACIDADE:consultar |  |
| PUT | `/api/desenvolvimento/capacidade/{id}` | RH_CAPACIDADE:alterar |  |
| POST | `/api/desenvolvimento/capacidade/{id}/publicar` | RH_CAPACIDADE:publicar |  |
| POST | `/api/desenvolvimento/capacidade/{id}/replanejar` | RH_CAPACIDADE:alterar |  |
| POST | `/api/desenvolvimento/capacidade/{id}/validar` | RH_CAPACIDADE:validar |  |
| GET | `/api/desenvolvimento/cargos/{cargo_id}/competencias` | RH_COMPETENCIAS:consultar |  |
| PUT | `/api/desenvolvimento/cargos/{cargo_id}/competencias` | RH_COMPETENCIAS:alterar |  |
| GET | `/api/desenvolvimento/carreira/interesses` | autenticado |  |
| POST | `/api/desenvolvimento/carreira/interesses` | autenticado |  |
| POST | `/api/desenvolvimento/carreira/interesses/{id}/avaliar` | RH_CARREIRA:avaliar |  |
| POST | `/api/desenvolvimento/carreira/interesses/{id}/encerrar` | autenticado |  |
| GET | `/api/desenvolvimento/carreira/simular` | autenticado |  |
| GET | `/api/desenvolvimento/carreira/trilhas` | autenticado | Trilhas são públicas na empresa (o colaborador simula e registra interesse). |
| POST | `/api/desenvolvimento/carreira/trilhas` | RH_CARREIRA:incluir |  |
| PUT | `/api/desenvolvimento/carreira/trilhas/{id}` | RH_CARREIRA:alterar |  |
| GET | `/api/desenvolvimento/certificados` | autenticado |  |
| GET | `/api/desenvolvimento/certificados/verificar/{codigo}` | autenticado |  |
| GET | `/api/desenvolvimento/ciclos` | autenticado |  |
| POST | `/api/desenvolvimento/ciclos` | RH_PDI:incluir |  |
| POST | `/api/desenvolvimento/ciclos/{id}/encerrar` | RH_PDI:alterar |  |
| GET | `/api/desenvolvimento/competencias` | autenticado | Catálogo é público dentro da empresa (gestor, colaborador e projetos usam os nomes). |
| POST | `/api/desenvolvimento/competencias` | RH_COMPETENCIAS:incluir |  |
| PUT | `/api/desenvolvimento/competencias/{id}` | RH_COMPETENCIAS:alterar |  |
| POST | `/api/desenvolvimento/competencias/{id}/status` | RH_COMPETENCIAS:alterar |  |
| GET | `/api/desenvolvimento/cursos` | RH_UNIVERSIDADE:consultar |  |
| POST | `/api/desenvolvimento/cursos` | RH_UNIVERSIDADE:incluir |  |
| PUT | `/api/desenvolvimento/cursos/{id}` | RH_UNIVERSIDADE:alterar |  |
| POST | `/api/desenvolvimento/cursos/{id}/descontinuar` | RH_UNIVERSIDADE:publicar |  |
| POST | `/api/desenvolvimento/cursos/{id}/publicar` | RH_UNIVERSIDADE:publicar |  |
| GET | `/api/desenvolvimento/desempenho/ciclos` | RH_CICLO_DESEMPENHO:consultar |  |
| POST | `/api/desenvolvimento/desempenho/ciclos` | RH_CICLO_DESEMPENHO:incluir |  |
| POST | `/api/desenvolvimento/desempenho/ciclos/{id}/abrir` | RH_CICLO_DESEMPENHO:alterar |  |
| PUT | `/api/desenvolvimento/desempenho/ciclos/{id}/criterios` | RH_CICLO_DESEMPENHO:alterar |  |
| POST | `/api/desenvolvimento/desempenho/ciclos/{id}/encerrar` | RH_CICLO_DESEMPENHO:alterar |  |
| POST | `/api/desenvolvimento/desempenho/ciclos/{id}/participantes` | RH_CICLO_DESEMPENHO:alterar |  |
| GET | `/api/desenvolvimento/desempenho/participacoes` | autenticado | RH (ver todos) vê o ciclo inteiro; os demais, só onde são gestor ou colaborador. |
| GET | `/api/desenvolvimento/desempenho/participacoes/{id}` | autenticado |  |
| POST | `/api/desenvolvimento/desempenho/participacoes/{id}/autoavaliar` | autenticado |  |
| POST | `/api/desenvolvimento/desempenho/participacoes/{id}/avaliar` | autenticado |  |
| POST | `/api/desenvolvimento/desempenho/participacoes/{id}/cancelar` | autenticado |  |
| POST | `/api/desenvolvimento/desempenho/participacoes/{id}/ciencia` | autenticado |  |
| POST | `/api/desenvolvimento/desempenho/participacoes/{id}/devolutiva` | autenticado |  |
| POST | `/api/desenvolvimento/desempenho/participacoes/{id}/dispensar-autoavaliacao` | autenticado |  |
| GET | `/api/desenvolvimento/documentos/{id}/arquivo` | autenticado |  |
| GET | `/api/desenvolvimento/escalas` | RH_COMPETENCIAS:consultar |  |
| POST | `/api/desenvolvimento/escalas` | RH_COMPETENCIAS:incluir |  |
| DELETE | `/api/desenvolvimento/escalas/{id}` | RH_COMPETENCIAS:alterar | Só o rascunho (nunca usado em avaliação) pode ser descartado; versão publicada fica para sempre. |
| POST | `/api/desenvolvimento/escalas/{id}/publicar` | RH_COMPETENCIAS:publicar |  |
| GET | `/api/desenvolvimento/eventos` | RH_PDI:ver_todos |  |
| GET | `/api/desenvolvimento/lacunas` | RH_PDI:ver_todos |  |
| GET | `/api/desenvolvimento/matriculas` | autenticado |  |
| POST | `/api/desenvolvimento/matriculas/{id}/cancelar` | RH_UNIVERSIDADE:matricular |  |
| POST | `/api/desenvolvimento/matriculas/{id}/etapas/{progresso_id}/dispensar` | RH_UNIVERSIDADE:avaliar |  |
| POST | `/api/desenvolvimento/matriculas/{id}/etapas/{progresso_id}/resultado` | RH_UNIVERSIDADE:avaliar |  |
| GET | `/api/desenvolvimento/minhas-competencias` | autenticado | Portal do colaborador: as próprias competências comprovadas e PDIs. |
| GET | `/api/desenvolvimento/onboarding` | autenticado |  |
| POST | `/api/desenvolvimento/onboarding` | RH_ONBOARDING:incluir |  |
| GET | `/api/desenvolvimento/onboarding/modelos` | RH_ONBOARDING:consultar |  |
| POST | `/api/desenvolvimento/onboarding/modelos` | RH_ONBOARDING:incluir |  |
| PUT | `/api/desenvolvimento/onboarding/modelos/{id}` | RH_ONBOARDING:alterar |  |
| GET | `/api/desenvolvimento/onboarding/{id}` | autenticado |  |
| POST | `/api/desenvolvimento/onboarding/{id}/avaliar` | autenticado |  |
| POST | `/api/desenvolvimento/onboarding/{id}/cancelar` | RH_ONBOARDING:cancelar |  |
| POST | `/api/desenvolvimento/onboarding/{id}/concluir` | RH_ONBOARDING:concluir |  |
| POST | `/api/desenvolvimento/onboarding/{id}/itens/{item_id}/concluir` | autenticado |  |
| POST | `/api/desenvolvimento/onboarding/{id}/itens/{item_id}/designar` | RH_ONBOARDING:alterar |  |
| POST | `/api/desenvolvimento/onboarding/{id}/itens/{item_id}/dispensar` | RH_ONBOARDING:concluir |  |
| GET | `/api/desenvolvimento/painel` | RH_PDI:ver_todos |  |
| POST | `/api/desenvolvimento/papeis/{id}/encerrar` | RH_PESSOAS360:alterar |  |
| GET | `/api/desenvolvimento/pdis` | autenticado | 'todos' exige ver_todos (RH). 'meus': em que sou gestor, colaborador ou responsável por ação. |
| POST | `/api/desenvolvimento/pdis` | RH_PDI:incluir |  |
| GET | `/api/desenvolvimento/pdis/{id}` | autenticado |  |
| PUT | `/api/desenvolvimento/pdis/{id}` | autenticado |  |
| POST | `/api/desenvolvimento/pdis/{id}/acoes/{acao_id}/cancelar` | autenticado |  |
| POST | `/api/desenvolvimento/pdis/{id}/acoes/{acao_id}/concluir` | autenticado |  |
| POST | `/api/desenvolvimento/pdis/{id}/acoes/{acao_id}/corrigir` | autenticado |  |
| POST | `/api/desenvolvimento/pdis/{id}/avaliar` | autenticado |  |
| POST | `/api/desenvolvimento/pdis/{id}/cancelar` | autenticado |  |
| POST | `/api/desenvolvimento/pdis/{id}/checkins` | autenticado |  |
| POST | `/api/desenvolvimento/pdis/{id}/devolver` | autenticado |  |
| POST | `/api/desenvolvimento/pdis/{id}/documentos` | autenticado |  |
| POST | `/api/desenvolvimento/pdis/{id}/iniciar` | autenticado |  |
| POST | `/api/desenvolvimento/pdis/{id}/pactuar` | autenticado |  |
| POST | `/api/desenvolvimento/pdis/{id}/propor` | autenticado |  |
| POST | `/api/desenvolvimento/pdis/{id}/reabrir-pacto` | autenticado |  |
| POST | `/api/desenvolvimento/pdis/{id}/replanejar` | autenticado |  |
| POST | `/api/desenvolvimento/pdis/{id}/retomar` | autenticado |  |
| POST | `/api/desenvolvimento/pdis/{id}/solicitar-avaliacao` | autenticado |  |
| POST | `/api/desenvolvimento/pdis/{id}/suspender` | autenticado |  |
| GET | `/api/desenvolvimento/pessoas/{funcionario_id}` | RH_PESSOAS360:consultar | Visão consolidada; cada bloco só aparece com a permissão da sua finalidade (dados sensíveis protegidos). |
| POST | `/api/desenvolvimento/pessoas/{funcionario_id}/papeis` | RH_PESSOAS360:alterar |  |
| POST | `/api/desenvolvimento/pessoas/{funcionario_id}/vinculos` | RH_PESSOAS360:alterar |  |
| GET | `/api/desenvolvimento/proficiencias` | RH_PROFICIENCIAS:consultar |  |
| POST | `/api/desenvolvimento/proficiencias` | RH_PROFICIENCIAS:incluir | Comprovação fora do PDI (nível inicial, certificação externa, avaliação de desempenho), com evidência. |
| POST | `/api/desenvolvimento/proficiencias/{id}/revogar` | RH_PROFICIENCIAS:revogar |  |
| GET | `/api/desenvolvimento/referencias` | RH_PDI:consultar |  |
| GET | `/api/desenvolvimento/requisitos` | autenticado |  |
| POST | `/api/desenvolvimento/requisitos` | PRJ_REQUISITOS_COMPETENCIA:incluir |  |
| POST | `/api/desenvolvimento/requisitos/{id}/cancelar` | PRJ_REQUISITOS_COMPETENCIA:cancelar |  |
| GET | `/api/desenvolvimento/requisitos/{id}/elegibilidade` | autenticado |  |
| GET | `/api/desenvolvimento/trilhas` | RH_UNIVERSIDADE:consultar |  |
| POST | `/api/desenvolvimento/trilhas` | RH_UNIVERSIDADE:incluir |  |
| PUT | `/api/desenvolvimento/trilhas/{id}` | RH_UNIVERSIDADE:alterar |  |
| POST | `/api/desenvolvimento/trilhas/{id}/matricular` | RH_UNIVERSIDADE:matricular |  |
| POST | `/api/desenvolvimento/trilhas/{id}/nova-versao` | RH_UNIVERSIDADE:alterar |  |
| POST | `/api/desenvolvimento/trilhas/{id}/publicar` | RH_UNIVERSIDADE:publicar |  |
| GET | `/api/desenvolvimento/vagas/{requisicao_id}/competencias` | RH_VAGAS:consultar |  |
| PUT | `/api/desenvolvimento/vagas/{requisicao_id}/competencias` | RH_VAGAS:alterar |  |
| POST | `/api/desenvolvimento/vinculos/{id}/encerrar` | RH_PESSOAS360:alterar |  |

## documentos

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/documentos` | DOC_DOCUMENTOS:consultar |  |
| POST | `/api/documentos` | DOC_DOCUMENTOS:incluir |  |
| GET | `/api/documentos/assinaturas` | DOC_ASSINATURAS:consultar |  |
| POST | `/api/documentos/assinaturas` | DOC_ASSINATURAS:incluir |  |
| GET | `/api/documentos/assinaturas/usuarios` | DOC_ASSINATURAS:incluir |  |
| GET | `/api/documentos/assinaturas/{id}` | DOC_ASSINATURAS:consultar |  |
| PUT | `/api/documentos/assinaturas/{id}` | DOC_ASSINATURAS:alterar |  |
| POST | `/api/documentos/assinaturas/{id}/assinar` | DOC_ASSINATURAS:assinar |  |
| POST | `/api/documentos/assinaturas/{id}/cancelar` | DOC_ASSINATURAS:cancelar |  |
| POST | `/api/documentos/assinaturas/{id}/enviar` | DOC_ASSINATURAS:enviar |  |
| GET | `/api/documentos/assinaturas/{id}/manifesto` | DOC_ASSINATURAS:consultar |  |
| POST | `/api/documentos/assinaturas/{id}/recusar` | DOC_ASSINATURAS:assinar |  |
| GET | `/api/documentos/assinaturas/{id}/signatarios/{signatario_id}/p7s` | DOC_ASSINATURAS:consultar |  |
| GET | `/api/documentos/auditoria/trilha` | DOC_AUDITORIA:consultar |  |
| GET | `/api/documentos/fiscal` | DOC_FISCAL:consultar |  |
| GET | `/api/documentos/fiscal/{tipo}/{id}` | DOC_FISCAL:consultar |  |
| GET | `/api/documentos/fiscal/{tipo}/{id}/eventos/{evento_id}/xml` | DOC_FISCAL:baixar |  |
| GET | `/api/documentos/fiscal/{tipo}/{id}/pdf` | DOC_FISCAL:baixar |  |
| GET | `/api/documentos/fiscal/{tipo}/{id}/xml` | DOC_FISCAL:baixar |  |
| GET | `/api/documentos/geracoes` | DOC_GERACAO:consultar |  |
| POST | `/api/documentos/geracoes` | DOC_GERACAO:gerar |  |
| POST | `/api/documentos/geracoes/lote` | DOC_GERACAO:gerar |  |
| GET | `/api/documentos/geracoes/origens` | DOC_GERACAO:gerar | Registros que podem alimentar um modelo (somente leitura nos outros módulos). |
| POST | `/api/documentos/geracoes/previa` | DOC_GERACAO:gerar |  |
| GET | `/api/documentos/geracoes/{id}` | DOC_GERACAO:consultar |  |
| POST | `/api/documentos/lote` | DOC_DOCUMENTOS:incluir | ZIP com até 50 arquivos (máx. 50 MB descompactados): cada arquivo vira um documento em rascunho. |
| GET | `/api/documentos/modelos` | DOC_MODELOS:consultar |  |
| POST | `/api/documentos/modelos` | DOC_MODELOS:incluir |  |
| GET | `/api/documentos/modelos/fontes` | DOC_MODELOS:consultar |  |
| GET | `/api/documentos/modelos/{id}` | DOC_MODELOS:consultar |  |
| PUT | `/api/documentos/modelos/{id}` | DOC_MODELOS:alterar |  |
| POST | `/api/documentos/modelos/{id}/decisao/{acao}` | DOC_MODELOS:aprovar |  |
| POST | `/api/documentos/modelos/{id}/{acao}` | DOC_MODELOS:alterar |  |
| GET | `/api/documentos/pesquisa` | DOC_AUDITORIA:consultar |  |
| GET | `/api/documentos/temporalidade/classes` | DOC_TEMPORALIDADE:consultar |  |
| POST | `/api/documentos/temporalidade/classes` | DOC_TEMPORALIDADE:incluir |  |
| GET | `/api/documentos/temporalidade/classes/{id}` | DOC_TEMPORALIDADE:consultar |  |
| PUT | `/api/documentos/temporalidade/classes/{id}` | DOC_TEMPORALIDADE:alterar |  |
| GET | `/api/documentos/temporalidade/descartes` | DOC_TEMPORALIDADE:consultar |  |
| POST | `/api/documentos/temporalidade/descartes` | DOC_TEMPORALIDADE:incluir |  |
| GET | `/api/documentos/temporalidade/descartes/{id}` | DOC_TEMPORALIDADE:consultar |  |
| POST | `/api/documentos/temporalidade/descartes/{id}/decisao/{acao}` | DOC_TEMPORALIDADE:aprovar |  |
| GET | `/api/documentos/temporalidade/descartes/{id}/termo` | DOC_TEMPORALIDADE:consultar |  |
| POST | `/api/documentos/temporalidade/descartes/{id}/{acao}` | DOC_TEMPORALIDADE:alterar |  |
| GET | `/api/documentos/temporalidade/painel` | DOC_TEMPORALIDADE:consultar |  |
| GET | `/api/documentos/usuarios-elegiveis` | DOC_DOCUMENTOS:gerenciar |  |
| GET | `/api/documentos/versoes` | DOC_DOCUMENTOS:consultar |  |
| GET | `/api/documentos/{id}` | DOC_DOCUMENTOS:consultar |  |
| PUT | `/api/documentos/{id}` | DOC_DOCUMENTOS:alterar |  |
| PUT | `/api/documentos/{id}/acessos` | DOC_DOCUMENTOS:gerenciar |  |
| DELETE | `/api/documentos/{id}/acessos/{usuario_id}` | DOC_DOCUMENTOS:gerenciar |  |
| PUT | `/api/documentos/{id}/classe` | DOC_TEMPORALIDADE:alterar |  |
| POST | `/api/documentos/{id}/decisao/{acao}` | DOC_DOCUMENTOS:aprovar |  |
| POST | `/api/documentos/{id}/gestao/{acao}` | DOC_DOCUMENTOS:gerenciar |  |
| PUT | `/api/documentos/{id}/retencao` | DOC_DOCUMENTOS:gerenciar |  |
| POST | `/api/documentos/{id}/revisar` | DOC_DOCUMENTOS:alterar |  |
| POST | `/api/documentos/{id}/versoes` | DOC_DOCUMENTOS:alterar |  |
| GET | `/api/documentos/{id}/versoes/comparar` | DOC_DOCUMENTOS:consultar |  |
| GET | `/api/documentos/{id}/versoes/{numero}/arquivo` | DOC_DOCUMENTOS:baixar |  |
| POST | `/api/documentos/{id}/versoes/{numero}/restaurar` | DOC_DOCUMENTOS:alterar |  |
| GET | `/api/publico/assinaturas/{token}` | autenticado |  |
| POST | `/api/publico/assinaturas/{token}/assinar` | autenticado |  |
| GET | `/api/publico/assinaturas/{token}/documento` | autenticado |  |
| POST | `/api/publico/assinaturas/{token}/recusar` | autenticado |  |
| GET | `/api/publico/verificacao/{codigo}` | autenticado |  |

## engenharia

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/engenharia/agenda` | ENG_AGENDA:consultar |  |
| GET | `/api/engenharia/alteracoes` | ENG_ALTERACOES:consultar |  |
| POST | `/api/engenharia/alteracoes/{id}/estado` | ENG_ALTERACOES:alterar |  |
| GET | `/api/engenharia/aprovacoes` | ENG_EXCECOES:consultar |  |
| DELETE | `/api/engenharia/arquivos/{id}` | ENG_EXECUCAO:executar |  |
| GET | `/api/engenharia/arquivos/{id}` | ENG_CONTRATOS:consultar |  |
| GET | `/api/engenharia/auditoria` | ENG_AUDITORIA:consultar |  |
| PUT | `/api/engenharia/briefings/{id}` | ENG_BRIEFING:alterar |  |
| POST | `/api/engenharia/briefings/{id}/aprovar` | ENG_BRIEFING:aprovar |  |
| GET | `/api/engenharia/checklist-itens` | ENG_CADASTROS:consultar |  |
| POST | `/api/engenharia/checklist-itens` | ENG_CADASTROS:alterar |  |
| PUT | `/api/engenharia/checklist-itens/{id}` | ENG_CADASTROS:alterar |  |
| GET | `/api/engenharia/configuracao` | ENG_CONFIG:consultar |  |
| PUT | `/api/engenharia/configuracao` | ENG_CONFIG:alterar |  |
| GET | `/api/engenharia/contratos` | ENG_CONTRATOS:consultar |  |
| POST | `/api/engenharia/contratos` | ENG_CONTRATOS:incluir |  |
| GET | `/api/engenharia/contratos/{id}` | ENG_CONTRATOS:consultar |  |
| PUT | `/api/engenharia/contratos/{id}` | ENG_CONTRATOS:alterar |  |
| POST | `/api/engenharia/contratos/{id}/alteracoes` | ENG_ALTERACOES:incluir |  |
| PUT | `/api/engenharia/contratos/{id}/ambientes` | ENG_AMBIENTES:alterar |  |
| POST | `/api/engenharia/contratos/{id}/ambientes/{ambiente_id}/reabrir` | ENG_AMBIENTES:reabrir |  |
| POST | `/api/engenharia/contratos/{id}/ambientes/{ambiente_id}/revisao` | ENG_AMBIENTES:alterar |  |
| GET | `/api/engenharia/contratos/{id}/briefings` | ENG_BRIEFING:consultar |  |
| POST | `/api/engenharia/contratos/{id}/briefings` | ENG_BRIEFING:alterar |  |
| GET | `/api/engenharia/contratos/{id}/desenvolvimentos` | ENG_TECNICO:consultar |  |
| POST | `/api/engenharia/contratos/{id}/desenvolvimentos` | ENG_TECNICO:desenvolver |  |
| POST | `/api/engenharia/contratos/{id}/desvios` | ENG_DESVIOS:incluir |  |
| POST | `/api/engenharia/contratos/{id}/documentos` | ENG_DOCUMENTOS:incluir |  |
| GET | `/api/engenharia/contratos/{id}/eventos` | ENG_CONTRATOS:consultar |  |
| POST | `/api/engenharia/contratos/{id}/liberacao` | ENG_PASSAGEM:incluir |  |
| POST | `/api/engenharia/contratos/{id}/passagem-integral` | ENG_PASSAGEM:incluir |  |
| POST | `/api/engenharia/contratos/{id}/passagem-parcial` | ENG_PASSAGEM:incluir |  |
| GET | `/api/engenharia/contratos/{id}/relatorio` | ENG_CONTRATOS:consultar | Relatório técnico do contrato (a tela monta a página A4 para impressão). |
| POST | `/api/engenharia/contratos/{id}/solicitacoes` | ENG_SOLICITACOES:incluir |  |
| GET | `/api/engenharia/desenvolvimentos` | ENG_TECNICO:consultar |  |
| GET | `/api/engenharia/desenvolvimentos/{id}` | ENG_TECNICO:consultar |  |
| POST | `/api/engenharia/desenvolvimentos/{id}/aceite` | ENG_TECNICO:aceite |  |
| POST | `/api/engenharia/desenvolvimentos/{id}/apontamentos` | ENG_TECNICO:conferir |  |
| POST | `/api/engenharia/desenvolvimentos/{id}/apontamentos/{apontamento_id}/tratar` | ENG_TECNICO:consultar |  |
| POST | `/api/engenharia/desenvolvimentos/{id}/aprovar` | ENG_TECNICO:conferir |  |
| POST | `/api/engenharia/desenvolvimentos/{id}/cancelar` | ENG_TECNICO:consultar |  |
| POST | `/api/engenharia/desenvolvimentos/{id}/devolver` | ENG_TECNICO:conferir |  |
| POST | `/api/engenharia/desenvolvimentos/{id}/documento` | ENG_TECNICO:desenvolver |  |
| POST | `/api/engenharia/desenvolvimentos/{id}/entregar` | ENG_TECNICO:liberar |  |
| GET | `/api/engenharia/desenvolvimentos/{id}/eventos-dominio` | ENG_TECNICO:consultar |  |
| POST | `/api/engenharia/desenvolvimentos/{id}/liberar` | ENG_TECNICO:liberar |  |
| POST | `/api/engenharia/desenvolvimentos/{id}/mudanca` | ENG_TECNICO:consultar |  |
| POST | `/api/engenharia/desenvolvimentos/{id}/nova-revisao` | ENG_TECNICO:desenvolver |  |
| POST | `/api/engenharia/desenvolvimentos/{id}/pendencias` | ENG_TECNICO:consultar |  |
| POST | `/api/engenharia/desenvolvimentos/{id}/pendencias/{pendencia_id}/resolver` | ENG_TECNICO:consultar |  |
| PUT | `/api/engenharia/desenvolvimentos/{id}/revisao` | ENG_TECNICO:desenvolver |  |
| GET | `/api/engenharia/desenvolvimentos/{id}/revisoes/{numero}/diff` | ENG_TECNICO:consultar |  |
| POST | `/api/engenharia/desenvolvimentos/{id}/submeter` | ENG_TECNICO:desenvolver |  |
| GET | `/api/engenharia/desvios` | ENG_DESVIOS:consultar |  |
| PUT | `/api/engenharia/desvios/{id}` | ENG_DESVIOS:alterar |  |
| POST | `/api/engenharia/desvios/{id}/cancelar` | ENG_DESVIOS:alterar |  |
| POST | `/api/engenharia/desvios/{id}/concluir` | ENG_DESVIOS:alterar |  |
| DELETE | `/api/engenharia/documentos/{id}` | ENG_DOCUMENTOS:excluir |  |
| GET | `/api/engenharia/documentos/{id}/arquivo` | ENG_DOCUMENTOS:consultar |  |
| POST | `/api/engenharia/documentos/{id}/validar` | ENG_DOCUMENTOS:validar |  |
| POST | `/api/engenharia/eletros` | ENG_CADASTROS:alterar |  |
| PUT | `/api/engenharia/eletros/{id}` | ENG_CADASTROS:alterar |  |
| GET | `/api/engenharia/equipe` | ENG_AGENDA:consultar |  |
| GET | `/api/engenharia/indicadores` | ENG_INDICADORES:consultar |  |
| POST | `/api/engenharia/liberacoes/{id}/decidir` | ENG_EXCECOES:aprovar |  |
| GET | `/api/engenharia/painel` | ENG_CONTRATOS:consultar | Início: o que espera cada papel. |
| POST | `/api/engenharia/passagens/{id}/agendar` | ENG_PASSAGEM:incluir |  |
| POST | `/api/engenharia/passagens/{id}/cancelar` | ENG_PASSAGEM:incluir |  |
| POST | `/api/engenharia/passagens/{id}/decidir` | ENG_EXCECOES:aprovar |  |
| POST | `/api/engenharia/passagens/{id}/realizar` | ENG_PASSAGEM:realizar |  |
| POST | `/api/engenharia/projetistas` | ENG_CADASTROS:incluir |  |
| PUT | `/api/engenharia/projetistas/{id}` | ENG_CADASTROS:alterar |  |
| POST | `/api/engenharia/propostas/{id}/decidir` | ENG_EXCECOES:aprovar |  |
| GET | `/api/engenharia/referencias` | ENG_CONTRATOS:consultar | Catálogos para as telas: categorias, projetistas, eletros, conferentes, consultores e configuração. |
| GET | `/api/engenharia/revisoes/{id}/documento` | ENG_TECNICO:consultar |  |
| GET | `/api/engenharia/solicitacoes` | ENG_AGENDA:consultar |  |
| GET | `/api/engenharia/solicitacoes/{id}` | ENG_AGENDA:consultar |  |
| PUT | `/api/engenharia/solicitacoes/{id}/ambientes/{ambiente_id}` | ENG_EXECUCAO:executar |  |
| POST | `/api/engenharia/solicitacoes/{id}/ambientes/{ambiente_id}/arquivos` | ENG_EXECUCAO:executar |  |
| POST | `/api/engenharia/solicitacoes/{id}/ambientes/{ambiente_id}/finalizar` | ENG_EXECUCAO:executar |  |
| POST | `/api/engenharia/solicitacoes/{id}/cancelar` | ENG_SOLICITACOES:cancelar |  |
| POST | `/api/engenharia/solicitacoes/{id}/confirmar` | ENG_AGENDA:confirmar |  |
| POST | `/api/engenharia/solicitacoes/{id}/decidir` | ENG_EXCECOES:aprovar |  |
| POST | `/api/engenharia/solicitacoes/{id}/iniciar` | ENG_EXECUCAO:executar |  |
| POST | `/api/engenharia/solicitacoes/{id}/reagendar` | ENG_AGENDA:reagendar |  |

## estoque

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/estoque/ajustes` | EST_AJUSTES:consultar |  |
| POST | `/api/estoque/ajustes` | EST_AJUSTES:incluir |  |
| GET | `/api/estoque/ajustes/{id}` | EST_AJUSTES:consultar |  |
| PUT | `/api/estoque/ajustes/{id}` | EST_AJUSTES:alterar |  |
| POST | `/api/estoque/ajustes/{id}/decidir` | EST_AJUSTES:aprovar |  |
| POST | `/api/estoque/ajustes/{id}/submeter` | EST_AJUSTES:incluir |  |
| GET | `/api/estoque/conferencias` | EST_CONFERENCIAS:consultar |  |
| POST | `/api/estoque/conferencias` | EST_CONFERENCIAS:incluir |  |
| GET | `/api/estoque/conferencias/{id}` | EST_CONFERENCIAS:consultar |  |
| PUT | `/api/estoque/conferencias/{id}` | EST_CONFERENCIAS:contar |  |
| POST | `/api/estoque/conferencias/{id}/aceitar` | EST_CONFERENCIAS:aceitar |  |
| POST | `/api/estoque/conferencias/{id}/contagens` | EST_CONFERENCIAS:contar |  |
| POST | `/api/estoque/conferencias/{id}/finalizar` | EST_CONFERENCIAS:finalizar |  |
| GET | `/api/estoque/consignacoes` | EST_CONSIGNACAO:consultar |  |
| POST | `/api/estoque/consignacoes` | EST_CONSIGNACAO:incluir |  |
| GET | `/api/estoque/consignacoes/config` | EST_CONSIGNACAO:consultar |  |
| PUT | `/api/estoque/consignacoes/config` | EST_CONSIGNACAO:alterar |  |
| GET | `/api/estoque/consignacoes/saldos` | EST_CONSIGNACAO:consultar | Saldo por parceiro: enviada = nosso estoque em poder do cliente; recebida = estoque do fornecedor conosco. |
| GET | `/api/estoque/consignacoes/{id}` | EST_CONSIGNACAO:consultar |  |
| POST | `/api/estoque/consignacoes/{id}/compra` | EST_CONSIGNACAO:movimentar |  |
| POST | `/api/estoque/consignacoes/{id}/devolucao` | EST_CONSIGNACAO:movimentar |  |
| POST | `/api/estoque/consignacoes/{id}/faturamento` | EST_CONSIGNACAO:movimentar |  |
| POST | `/api/estoque/consignacoes/{id}/retorno` | EST_CONSIGNACAO:movimentar |  |
| GET | `/api/estoque/disponivel-a-prometer` | EST_CONSULTAS:consultar | ATP: disponível hoje + trânsito para o local + compras abertas com entrega prevista até a data. |
| GET | `/api/estoque/enderecos` | EST_ENDERECOS:consultar |  |
| POST | `/api/estoque/enderecos` | EST_ENDERECOS:incluir |  |
| GET | `/api/estoque/enderecos/sugestao` | EST_ENDERECOS:consultar |  |
| DELETE | `/api/estoque/enderecos/{id}` | EST_ENDERECOS:excluir |  |
| GET | `/api/estoque/enderecos/{id}` | EST_ENDERECOS:consultar |  |
| PUT | `/api/estoque/enderecos/{id}` | EST_ENDERECOS:alterar |  |
| POST | `/api/estoque/enderecos/{id}/bloqueio` | EST_ENDERECOS:bloquear |  |
| POST | `/api/estoque/enderecos/{id}/mover` | EST_ENDERECOS:movimentar |  |
| GET | `/api/estoque/entradas` | EST_ENTRADAS:consultar |  |
| POST | `/api/estoque/entradas` | EST_ENTRADAS:incluir |  |
| GET | `/api/estoque/entradas/pendentes` | EST_ENTRADAS:consultar |  |
| GET | `/api/estoque/entradas/{id}` | EST_ENTRADAS:consultar |  |
| PUT | `/api/estoque/entradas/{id}` | EST_ENTRADAS:alterar |  |
| POST | `/api/estoque/entradas/{id}/armazenar` | EST_ENTRADAS:armazenar |  |
| POST | `/api/estoque/entradas/{id}/cancelar` | EST_ENTRADAS:cancelar |  |
| POST | `/api/estoque/entradas/{id}/conferir` | EST_ENTRADAS:conferir |  |
| POST | `/api/estoque/entradas/{id}/estornar` | EST_ENTRADAS:estornar |  |
| GET | `/api/estoque/eventos` | EST_PAINEL:consultar |  |
| GET | `/api/estoque/expedicoes` | EST_EXPEDICAO:consultar |  |
| POST | `/api/estoque/expedicoes` | EST_EXPEDICAO:incluir |  |
| GET | `/api/estoque/expedicoes/{id}` | EST_EXPEDICAO:consultar |  |
| PUT | `/api/estoque/expedicoes/{id}` | EST_EXPEDICAO:alterar |  |
| POST | `/api/estoque/expedicoes/{id}/cancelar` | EST_EXPEDICAO:cancelar |  |
| POST | `/api/estoque/expedicoes/{id}/despachar` | EST_EXPEDICAO:expedir |  |
| POST | `/api/estoque/expedicoes/{id}/entrega` | EST_EXPEDICAO:expedir |  |
| POST | `/api/estoque/expedicoes/{id}/fechar` | EST_EXPEDICAO:fechar |  |
| POST | `/api/estoque/expedicoes/{id}/ocorrencias` | EST_EXPEDICAO:expedir |  |
| GET | `/api/estoque/inspecoes` | EST_QUALIDADE:consultar |  |
| POST | `/api/estoque/inspecoes` | EST_QUALIDADE:incluir |  |
| GET | `/api/estoque/inspecoes-retorno` | QUA_INSPECOES:consultar |  |
| POST | `/api/estoque/inspecoes-retorno/{id}/decidir` | QUA_INSPECOES:alterar |  |
| GET | `/api/estoque/inspecoes/{id}` | EST_QUALIDADE:consultar |  |
| PUT | `/api/estoque/inspecoes/{id}` | EST_QUALIDADE:alterar |  |
| POST | `/api/estoque/inspecoes/{id}/decidir` | EST_QUALIDADE:decidir |  |
| POST | `/api/estoque/inspecoes/{id}/resultado` | EST_QUALIDADE:inspecionar |  |
| GET | `/api/estoque/inventarios` | EST_INVENTARIO:consultar |  |
| POST | `/api/estoque/inventarios` | EST_INVENTARIO:incluir |  |
| GET | `/api/estoque/inventarios/{id}` | EST_INVENTARIO:consultar |  |
| PUT | `/api/estoque/inventarios/{id}` | EST_INVENTARIO:alterar |  |
| POST | `/api/estoque/inventarios/{id}/ajuste` | EST_INVENTARIO:encerrar |  |
| POST | `/api/estoque/inventarios/{id}/cancelar` | EST_INVENTARIO:cancelar |  |
| POST | `/api/estoque/inventarios/{id}/contagens` | EST_INVENTARIO:contar |  |
| POST | `/api/estoque/inventarios/{id}/encerrar-contagem` | EST_INVENTARIO:encerrar |  |
| POST | `/api/estoque/inventarios/{id}/iniciar` | EST_INVENTARIO:contar |  |
| GET | `/api/estoque/kardex` | autenticado |  |
| GET | `/api/estoque/locais` | autenticado |  |
| POST | `/api/estoque/locais` | autenticado |  |
| DELETE | `/api/estoque/locais/{id}` | autenticado |  |
| PUT | `/api/estoque/locais/{id}` | autenticado |  |
| GET | `/api/estoque/lotes` | EST_LOTES:consultar |  |
| POST | `/api/estoque/lotes` | EST_LOTES:incluir |  |
| GET | `/api/estoque/lotes/{id}` | EST_LOTES:consultar |  |
| PUT | `/api/estoque/lotes/{id}` | EST_LOTES:alterar |  |
| POST | `/api/estoque/lotes/{id}/situacao` | EST_LOTES:bloquear |  |
| GET | `/api/estoque/painel` | EST_PAINEL:consultar |  |
| GET | `/api/estoque/parametros` | EST_PARAMETROS:consultar |  |
| PUT | `/api/estoque/parametros` | EST_PARAMETROS:alterar |  |
| GET | `/api/estoque/planos-inspecao` | EST_QUALIDADE:consultar |  |
| POST | `/api/estoque/planos-inspecao` | EST_QUALIDADE:incluir |  |
| GET | `/api/estoque/planos-inspecao/{id}` | EST_QUALIDADE:consultar |  |
| PUT | `/api/estoque/planos-inspecao/{id}` | EST_QUALIDADE:alterar |  |
| GET | `/api/estoque/posicoes` | EST_CONSULTAS:consultar |  |
| GET | `/api/estoque/produtos-wms` | EST_PARAMETROS:consultar |  |
| GET | `/api/estoque/produtos-wms/{produto_id}` | EST_PARAMETROS:consultar |  |
| PUT | `/api/estoque/produtos-wms/{produto_id}` | EST_PARAMETROS:alterar |  |
| GET | `/api/estoque/rastreabilidade` | EST_LOTES:consultar |  |
| GET | `/api/estoque/reavaliacoes` | EST_VALORIZACAO:consultar |  |
| POST | `/api/estoque/reavaliacoes` | EST_VALORIZACAO:incluir |  |
| GET | `/api/estoque/reavaliacoes/{id}` | EST_VALORIZACAO:consultar |  |
| PUT | `/api/estoque/reavaliacoes/{id}` | EST_VALORIZACAO:alterar |  |
| POST | `/api/estoque/reavaliacoes/{id}/decidir` | EST_VALORIZACAO:aprovar |  |
| POST | `/api/estoque/reposicao/calcular` | EST_REPOSICAO:calcular |  |
| GET | `/api/estoque/reposicao/parametros` | EST_REPOSICAO:consultar |  |
| POST | `/api/estoque/reposicao/parametros` | EST_REPOSICAO:incluir |  |
| GET | `/api/estoque/reposicao/parametros/{id}` | EST_REPOSICAO:consultar |  |
| PUT | `/api/estoque/reposicao/parametros/{id}` | EST_REPOSICAO:alterar |  |
| POST | `/api/estoque/reposicao/requisicao` | EST_REPOSICAO:requisitar |  |
| GET | `/api/estoque/reposicao/sugestoes` | EST_REPOSICAO:consultar |  |
| POST | `/api/estoque/reposicao/sugestoes/{id}/descartar` | EST_REPOSICAO:requisitar |  |
| GET | `/api/estoque/requisicoes` | EST_REQUISICOES:consultar |  |
| POST | `/api/estoque/requisicoes` | EST_REQUISICOES:incluir |  |
| GET | `/api/estoque/requisicoes/{id}` | EST_REQUISICOES:consultar |  |
| PUT | `/api/estoque/requisicoes/{id}` | EST_REQUISICOES:alterar |  |
| POST | `/api/estoque/requisicoes/{id}/aprovar` | EST_REQUISICOES:aprovar |  |
| POST | `/api/estoque/requisicoes/{id}/atender` | EST_REQUISICOES:atender |  |
| POST | `/api/estoque/requisicoes/{id}/cancelar` | EST_REQUISICOES:cancelar |  |
| POST | `/api/estoque/requisicoes/{id}/estornar` | EST_REQUISICOES:estornar |  |
| GET | `/api/estoque/reservas` | EST_RESERVAS:consultar |  |
| POST | `/api/estoque/reservas` | EST_RESERVAS:incluir |  |
| POST | `/api/estoque/reservas/expirar` | EST_RESERVAS:liberar |  |
| GET | `/api/estoque/reservas/{id}` | EST_RESERVAS:consultar |  |
| PUT | `/api/estoque/reservas/{id}` | EST_RESERVAS:alterar |  |
| POST | `/api/estoque/reservas/{id}/liberar` | EST_RESERVAS:liberar |  |
| GET | `/api/estoque/saldos` | autenticado |  |
| GET | `/api/estoque/separacoes` | EST_SEPARACAO:consultar |  |
| POST | `/api/estoque/separacoes` | EST_SEPARACAO:incluir |  |
| GET | `/api/estoque/separacoes/{id}` | EST_SEPARACAO:consultar |  |
| PUT | `/api/estoque/separacoes/{id}` | EST_SEPARACAO:alterar |  |
| POST | `/api/estoque/separacoes/{id}/cancelar` | EST_SEPARACAO:cancelar |  |
| POST | `/api/estoque/separacoes/{id}/coletas` | EST_SEPARACAO:separar |  |
| POST | `/api/estoque/separacoes/{id}/concluir` | EST_SEPARACAO:separar |  |
| POST | `/api/estoque/separacoes/{id}/iniciar` | EST_SEPARACAO:separar |  |
| GET | `/api/estoque/series` | EST_SERIES:consultar |  |
| POST | `/api/estoque/series` | EST_SERIES:incluir |  |
| GET | `/api/estoque/series/{id}` | EST_SERIES:consultar |  |
| PUT | `/api/estoque/series/{id}` | EST_SERIES:alterar |  |
| POST | `/api/estoque/series/{id}/situacao` | EST_SERIES:bloquear |  |
| GET | `/api/estoque/transferencias` | EST_TRANSFERENCIAS:consultar |  |
| POST | `/api/estoque/transferencias` | EST_TRANSFERENCIAS:incluir |  |
| GET | `/api/estoque/transferencias/{id}` | EST_TRANSFERENCIAS:consultar |  |
| PUT | `/api/estoque/transferencias/{id}` | EST_TRANSFERENCIAS:alterar |  |
| POST | `/api/estoque/transferencias/{id}/autorizar` | EST_TRANSFERENCIAS:autorizar |  |
| POST | `/api/estoque/transferencias/{id}/cancelar` | EST_TRANSFERENCIAS:cancelar |  |
| POST | `/api/estoque/transferencias/{id}/expedir` | EST_TRANSFERENCIAS:expedir |  |
| POST | `/api/estoque/transferencias/{id}/receber` | EST_TRANSFERENCIAS:receber |  |
| GET | `/api/estoque/valorizacao` | EST_VALORIZACAO:consultar |  |

## expansao

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/expansao/anexos/{id}/arquivo` | autenticado |  |
| GET | `/api/expansao/meta` | autenticado |  |
| GET | `/api/expansao/{tipo}` | autenticado |  |
| POST | `/api/expansao/{tipo}` | autenticado |  |
| GET | `/api/expansao/{tipo}/opcoes` | autenticado | Lista curta para campos de referência (número, título e estado). |
| GET | `/api/expansao/{tipo}/{id}` | autenticado |  |
| PUT | `/api/expansao/{tipo}/{id}` | autenticado |  |
| POST | `/api/expansao/{tipo}/{id}/acoes/{acao}` | autenticado |  |
| POST | `/api/expansao/{tipo}/{id}/anexos` | autenticado |  |
| POST | `/api/expansao/{tipo}/{id}/itens/{grade}` | autenticado |  |
| PUT | `/api/expansao/{tipo}/{id}/itens/{item_id}` | autenticado |  |

## financeiro

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/cadastros/credito/excecoes` | CAD_CREDITO:consultar |  |
| POST | `/api/cadastros/credito/excecoes` | CAD_CREDITO:incluir |  |
| POST | `/api/cadastros/credito/excecoes/{id}/decidir` | CAD_CREDITO:aprovar |  |
| GET | `/api/cadastros/credito/solicitacoes-limite` | CAD_CREDITO:consultar |  |
| POST | `/api/cadastros/credito/solicitacoes-limite` | CAD_CREDITO:alterar |  |
| POST | `/api/cadastros/credito/solicitacoes-limite/{id}/decidir` | CAD_CREDITO:aprovar |  |
| GET | `/api/financeiro/acordos` | FIN_TITULOS |  |
| POST | `/api/financeiro/acordos` | FIN_TITULOS |  |
| POST | `/api/financeiro/acordos/{id}/cancelar` | FIN_TITULOS:acordo |  |
| GET | `/api/financeiro/baixas` | FIN_TITULOS | Baixas (pagamentos e recebimentos) das filiais do usuário, paginadas (claude-1 — produção). |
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
| GET | `/api/fiscal/regras/{id}/escopo` | FIS_REGRAS:consultar |  |
| PUT | `/api/fiscal/regras/{id}/escopo` | FIS_REGRAS:alterar |  |
| POST | `/api/fiscal/regras/{id}/inativar` | FIS_REGRAS:alterar |  |
| POST | `/api/fiscal/regras/{id}/publicar` | FIS_REGRAS:alterar |  |
| POST | `/api/fiscal/regras/{id}/testar` | FIS_REGRAS:alterar |  |
| GET | `/api/fiscal/regras/{id}/versoes` | FIS_REGRAS:consultar |  |
| GET | `/api/fiscal/reinf` | autenticado |  |
| GET | `/api/fiscal/reinf/arquivo` | autenticado |  |
| GET | `/api/fiscal/reinf/lotes` | FIS_SPED:consultar |  |
| POST | `/api/fiscal/reinf/lotes` | FIS_SPED:incluir |  |
| POST | `/api/fiscal/reinf/lotes/{id}/consultar` | FIS_SPED:incluir |  |
| GET | `/api/fiscal/reinf/lotes/{id}/xml` | FIS_SPED:consultar |  |
| GET | `/api/fiscal/rejeicoes` | FIS_NFE:consultar |  |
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
| GET | `/api/folha/admissoes` | RH_ADMISSOES:consultar |  |
| POST | `/api/folha/admissoes` | RH_ADMISSOES:incluir |  |
| GET | `/api/folha/admissoes/{id}` | RH_ADMISSOES:consultar |  |
| PUT | `/api/folha/admissoes/{id}` | RH_ADMISSOES:alterar |  |
| POST | `/api/folha/admissoes/{id}/cancelar` | RH_ADMISSOES:cancelar |  |
| POST | `/api/folha/admissoes/{id}/efetivar` | RH_ADMISSOES:efetivar |  |
| GET | `/api/folha/afastamentos` | RH_AFASTAMENTOS:consultar |  |
| POST | `/api/folha/afastamentos` | RH_AFASTAMENTOS:incluir |  |
| GET | `/api/folha/afastamentos/{id}` | RH_AFASTAMENTOS:consultar |  |
| PUT | `/api/folha/afastamentos/{id}` | RH_AFASTAMENTOS:alterar |  |
| POST | `/api/folha/afastamentos/{id}/cancelar` | RH_AFASTAMENTOS:cancelar |  |
| POST | `/api/folha/afastamentos/{id}/encerrar` | RH_AFASTAMENTOS:encerrar |  |
| POST | `/api/folha/afastamentos/{id}/prorrogar` | RH_AFASTAMENTOS:alterar |  |
| GET | `/api/folha/auditoria-trabalhista` | RH_AUDITORIA:consultar |  |
| GET | `/api/folha/avaliacoes` | RH_DESEMPENHO:consultar |  |
| POST | `/api/folha/avaliacoes` | RH_DESEMPENHO:incluir |  |
| GET | `/api/folha/avaliacoes/{id}` | RH_DESEMPENHO:consultar |  |
| PUT | `/api/folha/avaliacoes/{id}` | RH_DESEMPENHO:alterar |  |
| POST | `/api/folha/avaliacoes/{id}/cancelar` | RH_DESEMPENHO:cancelar |  |
| POST | `/api/folha/avaliacoes/{id}/concluir` | RH_DESEMPENHO:concluir |  |
| GET | `/api/folha/beneficios` | RH_BENEFICIOS:consultar |  |
| POST | `/api/folha/beneficios` | RH_BENEFICIOS:incluir |  |
| GET | `/api/folha/beneficios/{id}` | RH_BENEFICIOS:consultar |  |
| PUT | `/api/folha/beneficios/{id}` | RH_BENEFICIOS:alterar |  |
| POST | `/api/folha/beneficios/{id}/encerrar` | RH_BENEFICIOS:encerrar |  |
| GET | `/api/folha/candidaturas` | RH_RECRUTAMENTO:consultar |  |
| POST | `/api/folha/candidaturas` | RH_RECRUTAMENTO:incluir |  |
| GET | `/api/folha/candidaturas/{id}` | RH_RECRUTAMENTO:consultar |  |
| PUT | `/api/folha/candidaturas/{id}` | RH_RECRUTAMENTO:alterar |  |
| POST | `/api/folha/candidaturas/{id}/avancar` | RH_RECRUTAMENTO:avancar |  |
| POST | `/api/folha/candidaturas/{id}/contratar` | RH_RECRUTAMENTO:contratar |  |
| POST | `/api/folha/candidaturas/{id}/encerrar` | RH_RECRUTAMENTO:reprovar |  |
| POST | `/api/folha/candidaturas/{id}/entrevistas` | RH_RECRUTAMENTO:alterar |  |
| GET | `/api/folha/cats` | RH_SST:consultar |  |
| POST | `/api/folha/cats` | RH_SST:incluir |  |
| GET | `/api/folha/cats/{id}` | RH_SST:consultar |  |
| PUT | `/api/folha/cats/{id}` | RH_SST:alterar |  |
| POST | `/api/folha/cats/{id}/cancelar` | RH_SST:excluir |  |
| POST | `/api/folha/cats/{id}/emitir` | RH_SST:incluir |  |
| GET | `/api/folha/comunicados` | RH_ATENDIMENTO:consultar |  |
| POST | `/api/folha/comunicados` | RH_ATENDIMENTO:incluir |  |
| PUT | `/api/folha/comunicados/{id}` | RH_ATENDIMENTO:incluir |  |
| GET | `/api/folha/decimo-terceiro` | RH_FOLHA:consultar |  |
| GET | `/api/folha/escalas` | RH_ESCALAS:consultar |  |
| POST | `/api/folha/escalas` | RH_ESCALAS:incluir |  |
| GET | `/api/folha/escalas/{id}` | RH_ESCALAS:consultar |  |
| PUT | `/api/folha/escalas/{id}` | RH_ESCALAS:alterar |  |
| POST | `/api/folha/escalas/{id}/atribuir` | RH_ESCALAS:alterar |  |
| GET | `/api/folha/esocial/eventos` | RH_ESOCIAL:consultar |  |
| GET | `/api/folha/esocial/eventos/{id}` | RH_ESOCIAL:consultar |  |
| POST | `/api/folha/esocial/eventos/{id}/excluir` | RH_ESOCIAL:retificar |  |
| POST | `/api/folha/esocial/eventos/{id}/retificar` | RH_ESOCIAL:retificar |  |
| POST | `/api/folha/esocial/eventos/{id}/retorno` | RH_ESOCIAL:transmitir |  |
| POST | `/api/folha/esocial/transmitir` | RH_ESOCIAL:transmitir |  |
| GET | `/api/folha/eventos` | autenticado |  |
| POST | `/api/folha/eventos` | autenticado |  |
| PUT | `/api/folha/eventos/{id}` | autenticado |  |
| GET | `/api/folha/exposicoes` | RH_SST:consultar |  |
| POST | `/api/folha/exposicoes` | RH_SST:incluir |  |
| PUT | `/api/folha/exposicoes/{id}` | RH_SST:alterar |  |
| POST | `/api/folha/exposicoes/{id}/ativar` | RH_SST:incluir |  |
| POST | `/api/folha/exposicoes/{id}/encerrar` | RH_SST:alterar |  |
| POST | `/api/folha/exposicoes/{id}/retificar` | RH_SST:alterar |  |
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
| GET | `/api/folha/funcionarios/{id}/historico-funcional` | RH_MOVIMENTACOES:consultar |  |
| GET | `/api/folha/funcionarios/{id}/periodos-ferias` | autenticado |  |
| GET | `/api/folha/holerites/{id}` | RH_FOLHA:consultar |  |
| GET | `/api/folha/identidades` | RH_IDENTIDADES:consultar |  |
| POST | `/api/folha/identidades` | RH_IDENTIDADES:incluir |  |
| GET | `/api/folha/identidades/usuarios` | RH_IDENTIDADES:incluir |  |
| POST | `/api/folha/identidades/{id}/revogar` | RH_IDENTIDADES:revogar |  |
| GET | `/api/folha/integracao` | RH_INTEGRACAO:consultar |  |
| PUT | `/api/folha/integracao` | RH_INTEGRACAO:alterar |  |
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
| GET | `/api/folha/organograma` | RH_REMUNERACAO:consultar |  |
| PUT | `/api/folha/organograma/{departamento_id}` | RH_REMUNERACAO:alterar |  |
| GET | `/api/folha/painel` | RH_PAINEL:consultar |  |
| GET | `/api/folha/ponto/ajustes` | RH_PONTO:consultar |  |
| POST | `/api/folha/ponto/ajustes` | RH_PONTO:incluir |  |
| GET | `/api/folha/ponto/ajustes/{id}` | RH_PONTO:consultar |  |
| PUT | `/api/folha/ponto/ajustes/{id}` | RH_PONTO:incluir |  |
| POST | `/api/folha/ponto/ajustes/{id}/decidir` | RH_PONTO:aprovar |  |
| GET | `/api/folha/ponto/apuracoes` | RH_APURACAO:consultar |  |
| POST | `/api/folha/ponto/apuracoes` | RH_APURACAO:calcular |  |
| GET | `/api/folha/ponto/apuracoes/{id}` | RH_APURACAO:consultar |  |
| POST | `/api/folha/ponto/apuracoes/{id}/aprovar` | RH_APURACAO:aprovar |  |
| POST | `/api/folha/ponto/apuracoes/{id}/integrar` | RH_APURACAO:integrar |  |
| POST | `/api/folha/ponto/apuracoes/{id}/justificar` | RH_APURACAO:calcular |  |
| POST | `/api/folha/ponto/apuracoes/{id}/reabrir` | RH_APURACAO:reabrir |  |
| GET | `/api/folha/ponto/banco-horas` | RH_APURACAO:consultar |  |
| GET | `/api/folha/ponto/espelho` | RH_PONTO:consultar |  |
| GET | `/api/folha/ponto/marcacoes` | RH_PONTO:consultar |  |
| POST | `/api/folha/portal/avaliacoes/{id}/ciencia` | RH_PORTAL:consultar |  |
| GET | `/api/folha/portal/holerites/{id}` | RH_PORTAL:consultar |  |
| GET | `/api/folha/portal/me` | RH_PORTAL:consultar |  |
| POST | `/api/folha/portal/solicitacoes` | RH_PORTAL:incluir |  |
| POST | `/api/folha/portal/solicitacoes/{id}/cancelar` | RH_PORTAL:incluir |  |
| GET | `/api/folha/quadro` | RH_VAGAS:consultar |  |
| POST | `/api/folha/quadro` | RH_VAGAS:incluir |  |
| GET | `/api/folha/remuneracao/cargos` | RH_REMUNERACAO:consultar |  |
| POST | `/api/folha/remuneracao/cargos` | RH_REMUNERACAO:incluir |  |
| GET | `/api/folha/remuneracao/cargos/{id}` | RH_REMUNERACAO:consultar |  |
| PUT | `/api/folha/remuneracao/cargos/{id}` | RH_REMUNERACAO:alterar |  |
| GET | `/api/folha/remuneracao/enquadramento` | RH_REMUNERACAO:consultar | Confere se um salário cabe na faixa do cargo (usado por admissão, movimentação e vaga). |
| GET | `/api/folha/rescisoes` | autenticado |  |
| POST | `/api/folha/rescisoes` | autenticado |  |
| DELETE | `/api/folha/rescisoes/{id}` | autenticado |  |
| GET | `/api/folha/rescisoes/{id}/recibo` | autenticado |  |
| GET | `/api/folha/sindicatos` | RH_REMUNERACAO:consultar |  |
| POST | `/api/folha/sindicatos` | RH_REMUNERACAO:incluir |  |
| PUT | `/api/folha/sindicatos/{id}` | RH_REMUNERACAO:alterar |  |
| GET | `/api/folha/solicitacoes` | RH_ATENDIMENTO:consultar |  |
| POST | `/api/folha/solicitacoes/{id}/atender` | RH_ATENDIMENTO:atender |  |
| GET | `/api/folha/sst/exames` | RH_SST:consultar |  |
| POST | `/api/folha/sst/exames` | RH_SST:incluir |  |
| GET | `/api/folha/sst/exames/{id}` | RH_SST:consultar |  |
| PUT | `/api/folha/sst/exames/{id}` | RH_SST:alterar |  |
| POST | `/api/folha/sst/exames/{id}/cancelar` | RH_SST:excluir |  |
| GET | `/api/folha/tabelas` | autenticado |  |
| PUT | `/api/folha/tabelas` | autenticado |  |
| GET | `/api/folha/treinamentos` | RH_TREINAMENTOS:consultar |  |
| POST | `/api/folha/treinamentos` | RH_TREINAMENTOS:incluir |  |
| GET | `/api/folha/treinamentos/{id}` | RH_TREINAMENTOS:consultar |  |
| PUT | `/api/folha/treinamentos/{id}` | RH_TREINAMENTOS:alterar |  |
| POST | `/api/folha/treinamentos/{id}/cancelar` | RH_TREINAMENTOS:cancelar |  |
| POST | `/api/folha/treinamentos/{id}/concluir` | RH_TREINAMENTOS:concluir |  |
| PUT | `/api/folha/treinamentos/{id}/presencas` | RH_TREINAMENTOS:alterar |  |
| GET | `/api/folha/vagas` | RH_VAGAS:consultar |  |
| POST | `/api/folha/vagas` | RH_VAGAS:incluir |  |
| GET | `/api/folha/vagas/{id}` | RH_VAGAS:consultar |  |
| PUT | `/api/folha/vagas/{id}` | RH_VAGAS:alterar |  |
| POST | `/api/folha/vagas/{id}/cancelar` | RH_VAGAS:cancelar |  |
| POST | `/api/folha/vagas/{id}/decidir` | RH_VAGAS:aprovar |  |
| POST | `/api/folha/vagas/{id}/enviar` | RH_VAGAS:enviar |  |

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
| GET | `/api/importacao/jobs/{id}/linhas` | IMP_CARGAS:consultar | Linhas da carga, paginadas e filtráveis por estado e chave externa (claude-1 — produção). |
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
| GET | `/api/integracoes/fluxos` | INT_MONITOR:consultar |  |
| GET | `/api/integracoes/identidades` | INT_SISTEMAS:consultar |  |
| PUT | `/api/integracoes/identidades/{id}` | INT_SISTEMAS:alterar |  |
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

## inteligencia

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/inteligencia/compromissos` | INT_COMPROMISSOS:consultar |  |
| POST | `/api/inteligencia/compromissos` | INT_COMPROMISSOS:incluir |  |
| POST | `/api/inteligencia/compromissos/{id}/{acao}` | INT_COMPROMISSOS:alterar |  |
| GET | `/api/inteligencia/configurador/configuracoes` | INT_CONFIGURADOR:consultar |  |
| POST | `/api/inteligencia/configurador/configuracoes` | INT_CONFIGURADOR:incluir |  |
| POST | `/api/inteligencia/configurador/configuracoes/{id}/fechar` | INT_CONFIGURADOR:incluir |  |
| GET | `/api/inteligencia/configurador/regras` | INT_CONFIGURADOR:consultar |  |
| POST | `/api/inteligencia/configurador/regras` | INT_CONFIGURADOR:regras |  |
| POST | `/api/inteligencia/configurador/regras/{id}/publicar` | INT_CONFIGURADOR:regras |  |
| POST | `/api/inteligencia/dependencias` | INT_COMPROMISSOS:alterar |  |
| DELETE | `/api/inteligencia/dependencias/{id}` | INT_COMPROMISSOS:alterar |  |
| GET | `/api/inteligencia/dossies/{dossie_id}/grafo` | INT_COMPROMISSOS:consultar |  |
| GET | `/api/inteligencia/dossies/{dossie_id}/saude` | INT_COMPROMISSOS:consultar |  |
| GET | `/api/inteligencia/mineracao` | INT_MINERACAO:consultar |  |
| GET | `/api/inteligencia/passaportes` | INT_PASSAPORTE:consultar |  |
| POST | `/api/inteligencia/passaportes` | INT_PASSAPORTE:incluir |  |
| GET | `/api/inteligencia/promessas` | INT_PROMESSAS:consultar |  |
| POST | `/api/inteligencia/promessas` | INT_PROMESSAS:incluir |  |
| POST | `/api/inteligencia/promessas/{id}/aprovar` | INT_PROMESSAS:aprovar |  |
| POST | `/api/inteligencia/promessas/{id}/recalcular` | INT_PROMESSAS:incluir |  |
| GET | `/api/inteligencia/riscos` | INT_RISCOS:consultar |  |
| POST | `/api/inteligencia/riscos` | INT_RISCOS:incluir |  |
| POST | `/api/inteligencia/riscos/detectar` | INT_RISCOS:incluir |  |
| POST | `/api/inteligencia/riscos/{id}/{acao}` | INT_RISCOS:alterar |  |
| GET | `/api/inteligencia/simulacoes` | INT_COMPROMISSOS:consultar |  |
| POST | `/api/inteligencia/simulacoes` | INT_COMPROMISSOS:consultar |  |
| POST | `/api/inteligencia/simulacoes/{id}/revisao` | INT_COMPROMISSOS:alterar |  |
| GET | `/api/publico/passaporte/{token}` | autenticado |  |

## lgpd

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/lgpd/auditorias` | LGPD_AUDITORIAS:consultar |  |
| POST | `/api/lgpd/auditorias` | LGPD_AUDITORIAS:incluir |  |
| GET | `/api/lgpd/auditorias/{id}` | LGPD_AUDITORIAS:consultar |  |
| PUT | `/api/lgpd/auditorias/{id}` | LGPD_AUDITORIAS:alterar |  |
| POST | `/api/lgpd/auditorias/{id}/evidencias` | LGPD_AUDITORIAS:alterar |  |
| GET | `/api/lgpd/auditorias/{id}/evidencias/{evidencia_id}/arquivo` | LGPD_AUDITORIAS:consultar |  |
| POST | `/api/lgpd/auditorias/{id}/testes/{teste_id}/remediar` | LGPD_AUDITORIAS:executar |  |
| POST | `/api/lgpd/auditorias/{id}/testes/{teste_id}/resultado` | LGPD_AUDITORIAS:executar |  |
| POST | `/api/lgpd/auditorias/{id}/{acao}` | LGPD_AUDITORIAS:consultar |  |
| GET | `/api/lgpd/bases` | LGPD_BASES:consultar |  |
| POST | `/api/lgpd/bases` | LGPD_BASES:incluir |  |
| GET | `/api/lgpd/bases/{id}` | LGPD_BASES:consultar |  |
| PUT | `/api/lgpd/bases/{id}` | LGPD_BASES:alterar |  |
| POST | `/api/lgpd/bases/{id}/enviar` | LGPD_BASES:alterar |  |
| POST | `/api/lgpd/bases/{id}/evidencias` | LGPD_BASES:alterar |  |
| GET | `/api/lgpd/bases/{id}/evidencias/{evidencia_id}/arquivo` | LGPD_BASES:consultar |  |
| POST | `/api/lgpd/bases/{id}/{acao}` | LGPD_BASES:validar |  |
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
| POST | `/api/lgpd/incidentes/{id}/evidencias` | LGPD_INCIDENTES:alterar |  |
| GET | `/api/lgpd/incidentes/{id}/evidencias/{evidencia_id}/arquivo` | LGPD_INCIDENTES:consultar |  |
| GET | `/api/lgpd/operadores` | LGPD_OPERADORES:consultar |  |
| POST | `/api/lgpd/operadores` | LGPD_OPERADORES:incluir |  |
| GET | `/api/lgpd/operadores/{id}` | LGPD_OPERADORES:consultar |  |
| PUT | `/api/lgpd/operadores/{id}` | LGPD_OPERADORES:alterar |  |
| POST | `/api/lgpd/operadores/{id}/evidencias` | LGPD_OPERADORES:alterar |  |
| GET | `/api/lgpd/operadores/{id}/evidencias/{evidencia_id}/arquivo` | LGPD_OPERADORES:consultar |  |
| POST | `/api/lgpd/operadores/{id}/{acao}` | LGPD_OPERADORES:ativar |  |
| GET | `/api/lgpd/retencao` | LGPD_RETENCAO:consultar |  |
| POST | `/api/lgpd/retencao` | LGPD_RETENCAO:incluir |  |
| GET | `/api/lgpd/retencao-catalogo` | LGPD_RETENCAO:consultar |  |
| GET | `/api/lgpd/retencao/{id}` | LGPD_RETENCAO:consultar |  |
| PUT | `/api/lgpd/retencao/{id}` | LGPD_RETENCAO:alterar |  |
| POST | `/api/lgpd/retencao/{id}/executar` | LGPD_RETENCAO:executar |  |
| POST | `/api/lgpd/retencao/{id}/simular` | LGPD_RETENCAO:executar |  |
| POST | `/api/lgpd/retencao/{id}/{acao}` | LGPD_RETENCAO:ativar |  |
| GET | `/api/lgpd/ripds` | LGPD_RIPD:consultar |  |
| POST | `/api/lgpd/ripds` | LGPD_RIPD:incluir |  |
| GET | `/api/lgpd/ripds/{id}` | LGPD_RIPD:consultar |  |
| PUT | `/api/lgpd/ripds/{id}` | LGPD_RIPD:alterar |  |
| POST | `/api/lgpd/ripds/{id}/evidencias` | LGPD_RIPD:alterar |  |
| GET | `/api/lgpd/ripds/{id}/evidencias/{evidencia_id}/arquivo` | LGPD_RIPD:consultar |  |
| POST | `/api/lgpd/ripds/{id}/parecer` | LGPD_RIPD:parecer |  |
| POST | `/api/lgpd/ripds/{id}/{acao}` | LGPD_RIPD:consultar |  |
| GET | `/api/lgpd/solicitacoes` | LGPD_SOLICITACOES:consultar |  |
| POST | `/api/lgpd/solicitacoes` | LGPD_SOLICITACOES:incluir |  |
| GET | `/api/lgpd/solicitacoes/{id}` | LGPD_SOLICITACOES:consultar |  |
| PUT | `/api/lgpd/solicitacoes/{id}` | LGPD_SOLICITACOES:alterar |  |
| POST | `/api/lgpd/solicitacoes/{id}/atender` | LGPD_SOLICITACOES:atender |  |
| POST | `/api/lgpd/solicitacoes/{id}/providencias` | LGPD_SOLICITACOES:alterar |  |
| POST | `/api/lgpd/solicitacoes/{id}/providencias/{providencia_id}/concluir` | LGPD_SOLICITACOES:alterar |  |
| POST | `/api/lgpd/solicitacoes/{id}/triar` | LGPD_SOLICITACOES:triar |  |
| GET | `/api/lgpd/terceiros` | LGPD_TERCEIROS:consultar |  |
| POST | `/api/lgpd/terceiros` | LGPD_TERCEIROS:incluir |  |
| GET | `/api/lgpd/terceiros-questionario` | LGPD_TERCEIROS:consultar |  |
| GET | `/api/lgpd/terceiros/{id}` | LGPD_TERCEIROS:consultar |  |
| PUT | `/api/lgpd/terceiros/{id}` | LGPD_TERCEIROS:alterar |  |
| POST | `/api/lgpd/terceiros/{id}/ciencia` | LGPD_TERCEIROS:alterar |  |
| POST | `/api/lgpd/terceiros/{id}/evidencias` | LGPD_TERCEIROS:alterar |  |
| GET | `/api/lgpd/terceiros/{id}/evidencias/{evidencia_id}/arquivo` | LGPD_TERCEIROS:consultar |  |
| POST | `/api/lgpd/terceiros/{id}/{acao}` | LGPD_TERCEIROS:consultar |  |
| GET | `/api/lgpd/tratamentos` | LGPD_TRATAMENTOS:consultar |  |
| POST | `/api/lgpd/tratamentos` | LGPD_TRATAMENTOS:incluir |  |
| GET | `/api/lgpd/tratamentos/{id}` | LGPD_TRATAMENTOS:consultar |  |
| PUT | `/api/lgpd/tratamentos/{id}` | LGPD_TRATAMENTOS:alterar |  |
| POST | `/api/lgpd/tratamentos/{id}/ativar` | LGPD_TRATAMENTOS:ativar |  |
| POST | `/api/lgpd/tratamentos/{id}/inativar` | LGPD_TRATAMENTOS:ativar |  |
| GET | `/api/lgpd/usuarios-elegiveis` | autenticado | Usuários da empresa para designar validador, encarregado e responsáveis (exige algum acesso à LGPD). |

## logistica

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/logistica/comprovantes` | LOG_ENTREGAS:consultar |  |
| GET | `/api/logistica/comprovantes/{id}` | LOG_ENTREGAS:consultar |  |
| GET | `/api/logistica/comprovantes/{id}/verificar` | LOG_ENTREGAS:consultar |  |
| GET | `/api/logistica/consolidacoes` | LOG_TRANSPORTES:consultar |  |
| POST | `/api/logistica/consolidacoes` | LOG_TRANSPORTES:incluir |  |
| GET | `/api/logistica/consolidacoes/{id}` | LOG_TRANSPORTES:consultar |  |
| PUT | `/api/logistica/consolidacoes/{id}` | LOG_TRANSPORTES:alterar |  |
| POST | `/api/logistica/consolidacoes/{id}/cancelar` | LOG_TRANSPORTES:cancelar |  |
| POST | `/api/logistica/consolidacoes/{id}/fechar` | LOG_TRANSPORTES:alterar |  |
| POST | `/api/logistica/consolidacoes/{id}/pedidos` | LOG_TRANSPORTES:alterar |  |
| DELETE | `/api/logistica/consolidacoes/{id}/pedidos/{movimento_id}` | LOG_TRANSPORTES:alterar |  |
| POST | `/api/logistica/consolidacoes/{id}/programar` | LOG_TRANSPORTES:incluir |  |
| GET | `/api/logistica/containers` | LOG_CONTAINERS:consultar |  |
| POST | `/api/logistica/containers` | LOG_CONTAINERS:incluir |  |
| GET | `/api/logistica/containers/{id}` | LOG_CONTAINERS:consultar |  |
| PUT | `/api/logistica/containers/{id}` | LOG_CONTAINERS:alterar |  |
| POST | `/api/logistica/containers/{id}/cargas` | LOG_CONTAINERS:alterar |  |
| DELETE | `/api/logistica/containers/{id}/cargas/{carga_id}` | LOG_CONTAINERS:alterar |  |
| POST | `/api/logistica/containers/{id}/eventos` | LOG_CONTAINERS:alterar |  |
| POST | `/api/logistica/containers/{id}/status` | LOG_CONTAINERS:alterar |  |
| GET | `/api/logistica/contratacoes` | LOG_FRETES:consultar |  |
| POST | `/api/logistica/contratacoes` | LOG_FRETES:incluir |  |
| GET | `/api/logistica/contratacoes/{id}` | LOG_FRETES:consultar |  |
| PUT | `/api/logistica/contratacoes/{id}` | LOG_FRETES:alterar |  |
| POST | `/api/logistica/contratacoes/{id}/cancelar` | LOG_FRETES:cancelar |  |
| POST | `/api/logistica/contratacoes/{id}/contratar` | LOG_FRETES:aprovar |  |
| POST | `/api/logistica/contratacoes/{id}/cotacoes` | LOG_FRETES:alterar |  |
| POST | `/api/logistica/contratacoes/{id}/cotar` | LOG_FRETES:alterar |  |
| GET | `/api/logistica/custos` | LOG_CUSTOS:consultar |  |
| POST | `/api/logistica/custos` | LOG_CUSTOS:incluir |  |
| GET | `/api/logistica/custos/{id}` | LOG_CUSTOS:consultar |  |
| PUT | `/api/logistica/custos/{id}` | LOG_CUSTOS:alterar |  |
| POST | `/api/logistica/custos/{id}/aprovar` | LOG_CUSTOS:aprovar |  |
| POST | `/api/logistica/custos/{id}/cancelar` | LOG_CUSTOS:cancelar |  |
| GET | `/api/logistica/entregas` | LOG_ENTREGAS:consultar |  |
| GET | `/api/logistica/indicadores` | LOG_INDICADORES:consultar |  |
| GET | `/api/logistica/ocorrencias` | LOG_ENTREGAS:consultar |  |
| POST | `/api/logistica/ocorrencias` | LOG_ENTREGAS:incluir |  |
| GET | `/api/logistica/ocorrencias/{id}` | LOG_ENTREGAS:consultar |  |
| PUT | `/api/logistica/ocorrencias/{id}` | LOG_ENTREGAS:alterar |  |
| POST | `/api/logistica/ocorrencias/{id}/acoes` | LOG_ENTREGAS:alterar |  |
| POST | `/api/logistica/ocorrencias/{id}/acoes/{acao_id}/concluir` | LOG_ENTREGAS:alterar |  |
| POST | `/api/logistica/ocorrencias/{id}/cancelar` | LOG_ENTREGAS:encerrar |  |
| POST | `/api/logistica/ocorrencias/{id}/resolver` | LOG_ENTREGAS:encerrar |  |
| GET | `/api/logistica/ordens` | LOG_TRANSPORTES:consultar |  |
| POST | `/api/logistica/ordens` | LOG_TRANSPORTES:incluir |  |
| GET | `/api/logistica/ordens/{id}` | LOG_TRANSPORTES:consultar |  |
| PUT | `/api/logistica/ordens/{id}` | LOG_TRANSPORTES:alterar |  |
| POST | `/api/logistica/ordens/{id}/cancelar` | LOG_TRANSPORTES:cancelar |  |
| POST | `/api/logistica/ordens/{id}/despachar` | LOG_TRANSPORTES:despachar |  |
| POST | `/api/logistica/ordens/{id}/documentos` | LOG_TRANSPORTES:alterar |  |
| POST | `/api/logistica/ordens/{id}/documentos-fiscais` | LOG_TRANSPORTES:alterar |  |
| GET | `/api/logistica/ordens/{id}/eventos` | LOG_TRANSPORTES:consultar |  |
| POST | `/api/logistica/ordens/{id}/eventos` | LOG_TRANSPORTES:alterar |  |
| DELETE | `/api/logistica/ordens/{id}/paradas/{parada_id}` | LOG_TRANSPORTES:alterar |  |
| PUT | `/api/logistica/ordens/{id}/sequencia` | LOG_TRANSPORTES:alterar |  |
| GET | `/api/logistica/painel` | LOG_INDICADORES:consultar |  |
| POST | `/api/logistica/paradas/{id}/comprovante` | LOG_ENTREGAS:incluir |  |
| GET | `/api/logistica/rastreamento` | LOG_TRANSPORTES:consultar |  |
| GET | `/api/logistica/romaneios` | LOG_TRANSPORTES:consultar |  |
| POST | `/api/logistica/romaneios` | LOG_TRANSPORTES:incluir |  |
| GET | `/api/logistica/romaneios/{id}` | LOG_TRANSPORTES:consultar |  |
| PUT | `/api/logistica/romaneios/{id}` | LOG_TRANSPORTES:alterar |  |
| POST | `/api/logistica/romaneios/{id}/cancelar` | LOG_TRANSPORTES:cancelar |  |
| POST | `/api/logistica/romaneios/{id}/conferir` | LOG_TRANSPORTES:alterar |  |
| POST | `/api/logistica/romaneios/{id}/expedir` | LOG_TRANSPORTES:despachar |  |
| POST | `/api/logistica/romaneios/{id}/fechar` | LOG_TRANSPORTES:alterar |  |
| GET | `/api/logistica/rotas` | LOG_ROTAS:consultar |  |
| POST | `/api/logistica/rotas` | LOG_ROTAS:incluir |  |
| PUT | `/api/logistica/rotas/{id}` | LOG_ROTAS:alterar |  |
| GET | `/api/logistica/roteiros` | LOG_TRANSPORTES:consultar |  |
| POST | `/api/logistica/roteiros` | LOG_TRANSPORTES:incluir |  |
| GET | `/api/logistica/roteiros/{id}` | LOG_TRANSPORTES:consultar |  |
| PUT | `/api/logistica/roteiros/{id}` | LOG_TRANSPORTES:alterar |  |
| POST | `/api/logistica/roteiros/{id}/aprovar` | LOG_TRANSPORTES:aprovar |  |
| POST | `/api/logistica/roteiros/{id}/cancelar` | LOG_TRANSPORTES:cancelar |  |
| POST | `/api/logistica/roteiros/{id}/gerar-ordem` | LOG_TRANSPORTES:incluir |  |
| POST | `/api/logistica/roteiros/{id}/otimizar` | LOG_TRANSPORTES:alterar |  |
| GET | `/api/logistica/saldo-entrega/{movimento_id}` | LOG_TRANSPORTES:consultar |  |
| GET | `/api/logistica/tabelas-frete` | LOG_FRETES:consultar |  |
| POST | `/api/logistica/tabelas-frete` | LOG_FRETES:incluir |  |
| GET | `/api/logistica/tabelas-frete/{id}` | LOG_FRETES:consultar |  |
| PUT | `/api/logistica/tabelas-frete/{id}` | LOG_FRETES:alterar |  |
| POST | `/api/logistica/tabelas-frete/{id}/simular` | LOG_FRETES:consultar |  |
| GET | `/api/logistica/transito` | LOG_TRANSPORTES:consultar | Transferências entre filiais, expedições e ordens de transporte em trânsito, com rota, previsão e atraso. |
| GET | `/api/logistica/transportadoras` | LOG_ROTAS:consultar |  |
| POST | `/api/logistica/transportadoras` | LOG_ROTAS:incluir |  |
| PUT | `/api/logistica/transportadoras/{id}` | LOG_ROTAS:alterar |  |

## manutencao

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/manutencao/bens-disponiveis` | MAN_EQUIPAMENTOS:consultar | Bens patrimoniais ativos da filial ainda sem equipamento (para vincular no cadastro). |
| GET | `/api/manutencao/calendario` | MAN_PLANOS:consultar |  |
| GET | `/api/manutencao/contratos` | MAN_CONTRATOS:consultar |  |
| POST | `/api/manutencao/contratos` | MAN_CONTRATOS:incluir |  |
| GET | `/api/manutencao/contratos/{id}` | MAN_CONTRATOS:consultar |  |
| PUT | `/api/manutencao/contratos/{id}` | MAN_CONTRATOS:alterar |  |
| POST | `/api/manutencao/contratos/{id}/ativar` | MAN_CONTRATOS:ativar |  |
| POST | `/api/manutencao/contratos/{id}/cancelar` | MAN_CONTRATOS:cancelar |  |
| POST | `/api/manutencao/contratos/{id}/chamados` | MAN_CONTRATOS:alterar |  |
| PUT | `/api/manutencao/contratos/{id}/chamados/{chamado_id}` | MAN_CONTRATOS:alterar |  |
| POST | `/api/manutencao/contratos/{id}/encerrar` | MAN_CONTRATOS:encerrar |  |
| POST | `/api/manutencao/contratos/{id}/medicoes` | MAN_CONTRATOS:medir |  |
| POST | `/api/manutencao/contratos/{id}/medicoes/{medicao_id}/cancelar` | MAN_CONTRATOS:medir |  |
| GET | `/api/manutencao/equipamentos` | MAN_EQUIPAMENTOS:consultar |  |
| POST | `/api/manutencao/equipamentos` | MAN_EQUIPAMENTOS:incluir |  |
| GET | `/api/manutencao/equipamentos/{id}` | MAN_EQUIPAMENTOS:consultar |  |
| PUT | `/api/manutencao/equipamentos/{id}` | MAN_EQUIPAMENTOS:alterar |  |
| POST | `/api/manutencao/equipamentos/{id}/inativar` | MAN_EQUIPAMENTOS:inativar |  |
| POST | `/api/manutencao/equipamentos/{id}/reativar` | MAN_EQUIPAMENTOS:inativar |  |
| GET | `/api/manutencao/execucao` | MAN_EXECUCAO:consultar | OS liberadas e em execução (fila do técnico). |
| GET | `/api/manutencao/indicadores` | MAN_INDICADORES:consultar |  |
| GET | `/api/manutencao/inspecoes` | MAN_INSPECOES:consultar |  |
| POST | `/api/manutencao/inspecoes` | MAN_INSPECOES:incluir |  |
| GET | `/api/manutencao/inspecoes/{id}` | MAN_INSPECOES:consultar |  |
| PUT | `/api/manutencao/inspecoes/{id}` | MAN_INSPECOES:alterar |  |
| POST | `/api/manutencao/inspecoes/{id}/cancelar` | MAN_INSPECOES:cancelar |  |
| POST | `/api/manutencao/inspecoes/{id}/concluir` | MAN_INSPECOES:concluir |  |
| GET | `/api/manutencao/ordens` | MAN_ORDENS:consultar |  |
| POST | `/api/manutencao/ordens` | MAN_ORDENS:incluir |  |
| GET | `/api/manutencao/ordens/{id}` | MAN_ORDENS:consultar |  |
| PUT | `/api/manutencao/ordens/{id}` | MAN_ORDENS:alterar |  |
| POST | `/api/manutencao/ordens/{id}/apontamentos` | MAN_EXECUCAO:executar |  |
| POST | `/api/manutencao/ordens/{id}/apontamentos/{apontamento_id}/estornar` | MAN_EXECUCAO:estornar |  |
| POST | `/api/manutencao/ordens/{id}/cancelar` | MAN_ORDENS:cancelar |  |
| POST | `/api/manutencao/ordens/{id}/concluir` | MAN_ORDENS:concluir |  |
| POST | `/api/manutencao/ordens/{id}/iniciar` | MAN_EXECUCAO:executar |  |
| POST | `/api/manutencao/ordens/{id}/liberar` | MAN_ORDENS:liberar |  |
| GET | `/api/manutencao/paradas` | MAN_PARADAS:consultar |  |
| POST | `/api/manutencao/paradas` | MAN_PARADAS:incluir |  |
| GET | `/api/manutencao/paradas/{id}` | MAN_PARADAS:consultar |  |
| PUT | `/api/manutencao/paradas/{id}` | MAN_PARADAS:alterar |  |
| POST | `/api/manutencao/paradas/{id}/cancelar` | MAN_PARADAS:cancelar |  |
| POST | `/api/manutencao/paradas/{id}/encerrar` | MAN_PARADAS:encerrar |  |
| GET | `/api/manutencao/parametros` | MAN_PARAMETROS:consultar |  |
| PUT | `/api/manutencao/parametros` | MAN_PARAMETROS:alterar |  |
| GET | `/api/manutencao/pecas` | MAN_PECAS:consultar |  |
| POST | `/api/manutencao/pecas` | MAN_PECAS:incluir |  |
| GET | `/api/manutencao/pecas/{id}` | MAN_PECAS:consultar |  |
| PUT | `/api/manutencao/pecas/{id}` | MAN_PECAS:alterar |  |
| POST | `/api/manutencao/pecas/{id}/inativar` | MAN_PECAS:alterar |  |
| POST | `/api/manutencao/pecas/{id}/requisitar` | MAN_PECAS:requisitar |  |
| GET | `/api/manutencao/planos` | MAN_PLANOS:consultar |  |
| POST | `/api/manutencao/planos` | MAN_PLANOS:incluir |  |
| POST | `/api/manutencao/planos/gerar` | MAN_PLANOS:gerar |  |
| GET | `/api/manutencao/planos/{id}` | MAN_PLANOS:consultar |  |
| PUT | `/api/manutencao/planos/{id}` | MAN_PLANOS:alterar |  |
| POST | `/api/manutencao/planos/{id}/ativar` | MAN_PLANOS:ativar |  |
| POST | `/api/manutencao/planos/{id}/encerrar` | MAN_PLANOS:encerrar |  |
| POST | `/api/manutencao/planos/{id}/reprogramar` | MAN_PLANOS:alterar |  |
| POST | `/api/manutencao/planos/{id}/suspender` | MAN_PLANOS:suspender |  |
| GET | `/api/manutencao/solicitacoes` | MAN_SOLICITACOES:consultar |  |
| POST | `/api/manutencao/solicitacoes` | MAN_SOLICITACOES:incluir |  |
| GET | `/api/manutencao/solicitacoes/{id}` | MAN_SOLICITACOES:consultar |  |
| PUT | `/api/manutencao/solicitacoes/{id}` | MAN_SOLICITACOES:alterar |  |
| POST | `/api/manutencao/solicitacoes/{id}/aprovar` | MAN_SOLICITACOES:aprovar |  |
| POST | `/api/manutencao/solicitacoes/{id}/cancelar` | MAN_SOLICITACOES:cancelar |  |
| POST | `/api/manutencao/solicitacoes/{id}/gerar-ordem` | MAN_ORDENS:incluir |  |
| POST | `/api/manutencao/solicitacoes/{id}/rejeitar` | MAN_SOLICITACOES:rejeitar |  |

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
| GET | `/api/patrimonio/ajustes` | PAT_AJUSTES:consultar |  |
| POST | `/api/patrimonio/ajustes` | PAT_AJUSTES:incluir |  |
| GET | `/api/patrimonio/ajustes/{id}` | PAT_AJUSTES:consultar |  |
| PUT | `/api/patrimonio/ajustes/{id}` | PAT_AJUSTES:alterar |  |
| POST | `/api/patrimonio/ajustes/{id}/aprovar` | PAT_AJUSTES:aprovar |  |
| POST | `/api/patrimonio/ajustes/{id}/cancelar` | PAT_AJUSTES:cancelar |  |
| POST | `/api/patrimonio/ajustes/{id}/enviar` | PAT_AJUSTES:enviar |  |
| POST | `/api/patrimonio/ajustes/{id}/rejeitar` | PAT_AJUSTES:rejeitar |  |
| GET | `/api/patrimonio/aquisicoes` | PAT_AQUISICOES:consultar |  |
| POST | `/api/patrimonio/aquisicoes` | PAT_AQUISICOES:incluir |  |
| GET | `/api/patrimonio/aquisicoes/{id}` | PAT_AQUISICOES:consultar |  |
| PUT | `/api/patrimonio/aquisicoes/{id}` | PAT_AQUISICOES:alterar |  |
| POST | `/api/patrimonio/aquisicoes/{id}/aprovar` | PAT_AQUISICOES:aprovar |  |
| POST | `/api/patrimonio/aquisicoes/{id}/cancelar` | PAT_AQUISICOES:cancelar |  |
| POST | `/api/patrimonio/aquisicoes/{id}/custos` | PAT_AQUISICOES:alterar |  |
| POST | `/api/patrimonio/aquisicoes/{id}/enviar` | PAT_AQUISICOES:enviar |  |
| POST | `/api/patrimonio/aquisicoes/{id}/estornar` | PAT_AQUISICOES:estornar |  |
| POST | `/api/patrimonio/aquisicoes/{id}/rejeitar` | PAT_AQUISICOES:rejeitar |  |
| GET | `/api/patrimonio/baixas` | PAT_BAIXAS:consultar |  |
| POST | `/api/patrimonio/baixas` | PAT_BAIXAS:incluir |  |
| GET | `/api/patrimonio/baixas/{id}` | PAT_BAIXAS:consultar |  |
| PUT | `/api/patrimonio/baixas/{id}` | PAT_BAIXAS:alterar |  |
| POST | `/api/patrimonio/baixas/{id}/aprovar` | PAT_BAIXAS:aprovar |  |
| POST | `/api/patrimonio/baixas/{id}/cancelar` | PAT_BAIXAS:cancelar |  |
| POST | `/api/patrimonio/baixas/{id}/enviar` | PAT_BAIXAS:enviar |  |
| POST | `/api/patrimonio/baixas/{id}/estornar` | PAT_BAIXAS:estornar |  |
| POST | `/api/patrimonio/baixas/{id}/rejeitar` | PAT_BAIXAS:rejeitar |  |
| GET | `/api/patrimonio/bens` | autenticado |  |
| POST | `/api/patrimonio/bens` | autenticado |  |
| GET | `/api/patrimonio/bens-resumo` | PAT_BENS:consultar | Bens com valor bruto, depreciação, líquido, responsável e situação de uso (seleção nas telas). |
| PUT | `/api/patrimonio/bens/{id}` | autenticado |  |
| POST | `/api/patrimonio/bens/{id}/baixar` | autenticado |  |
| GET | `/api/patrimonio/bens/{id}/depreciacoes` | autenticado |  |
| POST | `/api/patrimonio/bens/{id}/estornar-baixa` | autenticado |  |
| GET | `/api/patrimonio/bens/{id}/ficha` | PAT_BENS:consultar |  |
| PUT | `/api/patrimonio/bens/{id}/info` | PAT_BENS:alterar |  |
| GET | `/api/patrimonio/calculos` | autenticado |  |
| POST | `/api/patrimonio/calculos` | autenticado |  |
| POST | `/api/patrimonio/calculos/estornar-ultimo` | autenticado |  |
| GET | `/api/patrimonio/importacoes` | PAT_IMPORTACAO:consultar |  |
| POST | `/api/patrimonio/importacoes` | PAT_IMPORTACAO:executar |  |
| GET | `/api/patrimonio/importacoes/modelo` | PAT_IMPORTACAO:consultar |  |
| GET | `/api/patrimonio/inventarios` | PAT_INVENTARIO:consultar |  |
| POST | `/api/patrimonio/inventarios` | PAT_INVENTARIO:incluir |  |
| GET | `/api/patrimonio/inventarios/{id}` | PAT_INVENTARIO:consultar |  |
| PUT | `/api/patrimonio/inventarios/{id}` | PAT_INVENTARIO:alterar |  |
| POST | `/api/patrimonio/inventarios/{id}/cancelar` | PAT_INVENTARIO:cancelar |  |
| POST | `/api/patrimonio/inventarios/{id}/coletas` | PAT_INVENTARIO:contar |  |
| POST | `/api/patrimonio/inventarios/{id}/concluir` | PAT_INVENTARIO:concluir |  |
| POST | `/api/patrimonio/inventarios/{id}/iniciar` | PAT_INVENTARIO:contar |  |
| GET | `/api/patrimonio/manutencoes` | PAT_MANUTENCAO:consultar |  |
| POST | `/api/patrimonio/manutencoes` | PAT_MANUTENCAO:incluir |  |
| GET | `/api/patrimonio/manutencoes/{id}` | PAT_MANUTENCAO:consultar |  |
| PUT | `/api/patrimonio/manutencoes/{id}` | PAT_MANUTENCAO:alterar |  |
| POST | `/api/patrimonio/manutencoes/{id}/cancelar` | PAT_MANUTENCAO:cancelar |  |
| POST | `/api/patrimonio/manutencoes/{id}/concluir` | PAT_MANUTENCAO:executar |  |
| POST | `/api/patrimonio/manutencoes/{id}/iniciar` | PAT_MANUTENCAO:executar |  |
| POST | `/api/patrimonio/manutencoes/{id}/servicos` | PAT_MANUTENCAO:executar |  |
| GET | `/api/patrimonio/notas-disponiveis` | PAT_AQUISICOES:consultar |  |
| GET | `/api/patrimonio/painel` | PAT_PAINEL:consultar |  |
| GET | `/api/patrimonio/parametros` | PAT_PARAMETROS:consultar |  |
| PUT | `/api/patrimonio/parametros` | PAT_PARAMETROS:alterar |  |
| GET | `/api/patrimonio/planos` | PAT_PLANOS:consultar |  |
| POST | `/api/patrimonio/planos` | PAT_PLANOS:incluir |  |
| GET | `/api/patrimonio/planos/{id}` | PAT_PLANOS:consultar |  |
| PUT | `/api/patrimonio/planos/{id}` | PAT_PLANOS:alterar |  |
| POST | `/api/patrimonio/planos/{id}/apontamentos` | PAT_PLANOS:apontar |  |
| POST | `/api/patrimonio/planos/{id}/encerrar` | PAT_PLANOS:encerrar |  |
| GET | `/api/patrimonio/relatorios/contas` | PAT_RELATORIOS:consultar |  |
| GET | `/api/patrimonio/relatorios/depreciacao` | PAT_RELATORIOS:consultar | Mapa anual: depreciação/amortização/exaustão por bem e mês. |
| GET | `/api/patrimonio/relatorios/movimentacao` | PAT_RELATORIOS:consultar |  |
| GET | `/api/patrimonio/relatorios/posicao` | PAT_RELATORIOS:consultar |  |
| GET | `/api/patrimonio/seguros` | PAT_SEGUROS:consultar |  |
| POST | `/api/patrimonio/seguros` | PAT_SEGUROS:incluir |  |
| GET | `/api/patrimonio/seguros/{id}` | PAT_SEGUROS:consultar |  |
| PUT | `/api/patrimonio/seguros/{id}` | PAT_SEGUROS:alterar |  |
| POST | `/api/patrimonio/seguros/{id}/ativar` | PAT_SEGUROS:ativar |  |
| POST | `/api/patrimonio/seguros/{id}/cancelar` | PAT_SEGUROS:cancelar |  |
| POST | `/api/patrimonio/seguros/{id}/renovar` | PAT_SEGUROS:renovar |  |
| GET | `/api/patrimonio/transferencias` | PAT_TRANSFERENCIAS:consultar |  |
| POST | `/api/patrimonio/transferencias` | PAT_TRANSFERENCIAS:incluir |  |
| GET | `/api/patrimonio/transferencias/{id}` | PAT_TRANSFERENCIAS:consultar |  |
| PUT | `/api/patrimonio/transferencias/{id}` | PAT_TRANSFERENCIAS:alterar |  |
| POST | `/api/patrimonio/transferencias/{id}/aceitar` | PAT_TRANSFERENCIAS:aceitar |  |
| POST | `/api/patrimonio/transferencias/{id}/cancelar` | PAT_TRANSFERENCIAS:cancelar |  |
| POST | `/api/patrimonio/transferencias/{id}/enviar` | PAT_TRANSFERENCIAS:enviar |  |
| POST | `/api/patrimonio/transferencias/{id}/recusar` | PAT_TRANSFERENCIAS:recusar |  |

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
| POST | `/api/portal/chamados` | autenticado |  |
| GET | `/api/portal/chamados/fila` | POR_SERVICOS:atender |  |
| GET | `/api/portal/chamados/meus` | autenticado |  |
| GET | `/api/portal/chamados/{id}` | autenticado |  |
| POST | `/api/portal/chamados/{id}/{acao}` | autenticado |  |
| GET | `/api/portal/painel` | POR_SOLICITACOES:consultar | Página inicial do colaborador: o que está em aprovação, em compras e a receber. |
| GET | `/api/portal/servicos` | POR_SERVICOS:administrar |  |
| POST | `/api/portal/servicos` | POR_SERVICOS:administrar |  |
| GET | `/api/portal/servicos/catalogo` | autenticado |  |
| PUT | `/api/portal/servicos/{id}` | POR_SERVICOS:administrar |  |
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

## portal_cliente

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/portais/alteracoes-cadastro` | PTL_CONTAS:consultar |  |
| POST | `/api/portais/alteracoes-cadastro/{id}/decidir` | PTL_CONTAS:aprovar |  |
| GET | `/api/portais/avaliacoes` | PTL_CLIENTE:consultar |  |
| POST | `/api/portais/avaliacoes/{id}/responder` | PTL_CLIENTE:responder |  |
| GET | `/api/portais/config` | PTL_CLIENTE:consultar |  |
| PUT | `/api/portais/config` | PTL_CLIENTE:alterar |  |
| GET | `/api/portais/contas` | PTL_CONTAS:consultar |  |
| POST | `/api/portais/contas` | PTL_CONTAS:incluir |  |
| GET | `/api/portais/contas/{id}` | PTL_CONTAS:consultar |  |
| PUT | `/api/portais/contas/{id}` | PTL_CONTAS:alterar |  |
| POST | `/api/portais/contas/{id}/bloquear` | PTL_CONTAS:bloquear |  |
| POST | `/api/portais/contas/{id}/desbloquear` | PTL_CONTAS:bloquear |  |
| POST | `/api/portais/contas/{id}/redefinir` | PTL_CONTAS:redefinir |  |
| GET | `/api/portais/cupons` | PTL_CLIENTE:consultar |  |
| POST | `/api/portais/cupons` | PTL_CLIENTE:incluir |  |
| PUT | `/api/portais/cupons/{id}` | PTL_CLIENTE:alterar |  |
| GET | `/api/portais/devolucoes` | PTL_CLIENTE:consultar |  |
| POST | `/api/portais/devolucoes/{id}/decidir` | PTL_CLIENTE:aprovar |  |
| GET | `/api/portais/gateway` | PTL_PAGAMENTOS:consultar |  |
| PUT | `/api/portais/gateway` | PTL_PAGAMENTOS:alterar |  |
| GET | `/api/portais/pagamentos` | PTL_PAGAMENTOS:consultar |  |
| POST | `/api/portais/pagamentos/{id}/sincronizar` | PTL_PAGAMENTOS:conciliar | Confere o pagamento (título baixado ou consulta ao gateway) e compensa os títulos da NF já faturada. |
| GET | `/api/portais/pedidos` | PTL_CLIENTE:consultar |  |
| GET | `/api/portais/pre-cadastros` | PTL_CONTAS:consultar |  |
| POST | `/api/portais/pre-cadastros/{id}/decidir` | PTL_CONTAS:aprovar |  |
| GET | `/api/portal-cliente/area` | autenticado |  |
| POST | `/api/portal-cliente/auth/ativar` | autenticado |  |
| POST | `/api/portal-cliente/auth/cadastro` | autenticado | Onboarding (ERP-0292): o cliente se cadastra; a empresa analisa e libera o acesso por convite. |
| POST | `/api/portal-cliente/auth/login` | autenticado |  |
| POST | `/api/portal-cliente/auth/logout` | autenticado |  |
| GET | `/api/portal-cliente/auth/me` | autenticado |  |
| GET | `/api/portal-cliente/avaliacoes` | autenticado |  |
| POST | `/api/portal-cliente/avaliacoes` | autenticado |  |
| POST | `/api/portal-cliente/avaliacoes/{id}/respostas` | autenticado |  |
| GET | `/api/portal-cliente/cadastro` | autenticado |  |
| PUT | `/api/portal-cliente/cadastro` | autenticado | Contato e consentimento valem na hora; dados fiscais passam por análise (`/cadastro/alteracoes`). |
| POST | `/api/portal-cliente/cadastro/alteracoes` | autenticado |  |
| POST | `/api/portal-cliente/cadastro/enderecos` | autenticado |  |
| DELETE | `/api/portal-cliente/cadastro/enderecos/{id}` | autenticado |  |
| PUT | `/api/portal-cliente/cadastro/enderecos/{id}` | autenticado |  |
| GET | `/api/portal-cliente/carrinho` | autenticado |  |
| POST | `/api/portal-cliente/carrinho/cupom` | autenticado |  |
| POST | `/api/portal-cliente/carrinho/entrega` | autenticado |  |
| POST | `/api/portal-cliente/carrinho/itens` | autenticado |  |
| DELETE | `/api/portal-cliente/carrinho/itens/{id}` | autenticado |  |
| PUT | `/api/portal-cliente/carrinho/itens/{id}` | autenticado |  |
| GET | `/api/portal-cliente/catalogo` | autenticado |  |
| GET | `/api/portal-cliente/catalogo/{id}` | autenticado |  |
| GET | `/api/portal-cliente/catalogo/{id}/imagem` | autenticado |  |
| GET | `/api/portal-cliente/chamados` | autenticado |  |
| POST | `/api/portal-cliente/chamados` | autenticado |  |
| GET | `/api/portal-cliente/chamados/{id}` | autenticado |  |
| POST | `/api/portal-cliente/chamados/{id}/mensagens` | autenticado |  |
| POST | `/api/portal-cliente/chamados/{id}/solucao` | autenticado |  |
| POST | `/api/portal-cliente/checkout` | autenticado |  |
| GET | `/api/portal-cliente/checkout/condicoes` | autenticado |  |
| GET | `/api/portal-cliente/checkout/meios` | autenticado | Meios oferecidos no checkout: sem gateway configurado, o cartão não aparece. |
| GET | `/api/portal-cliente/devolucoes` | autenticado |  |
| POST | `/api/portal-cliente/devolucoes` | autenticado |  |
| POST | `/api/portal-cliente/devolucoes/{id}/cancelar` | autenticado |  |
| GET | `/api/portal-cliente/entregas` | autenticado |  |
| GET | `/api/portal-cliente/entregas/{id}` | autenticado |  |
| POST | `/api/portal-cliente/entregas/{id}/reagendar` | autenticado |  |
| GET | `/api/portal-cliente/notas` | autenticado |  |
| GET | `/api/portal-cliente/notas/{id}/danfe` | autenticado |  |
| GET | `/api/portal-cliente/notas/{id}/xml` | autenticado |  |
| POST | `/api/portal-cliente/pagamentos/webhook/{gateway_id}` | autenticado | Aviso do gateway de cartão (Mercado Pago ou Asaas). Assinatura/segredo validados; o estado é relido na API. |
| GET | `/api/portal-cliente/pedidos` | autenticado |  |
| GET | `/api/portal-cliente/pedidos/{id}` | autenticado |  |
| POST | `/api/portal-cliente/pedidos/{id}/cancelar` | autenticado |  |
| GET | `/api/portal-cliente/titulos` | autenticado |  |
| POST | `/api/portal-cliente/titulos/{id}/pix` | autenticado |  |
| POST | `/api/portal-cliente/titulos/{id}/segunda-via` | autenticado |  |

## portal_fornecedor

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| POST | `/api/compras/rfqs/{id}/abrir-envelope` | CMP_RFQ:alterar |  |
| POST | `/api/compras/rfqs/{id}/envelope-fechado` | CMP_RFQ:alterar |  |
| GET | `/api/portais/fornecedores/documentos` | PTL_FORNECEDOR:consultar |  |
| GET | `/api/portais/fornecedores/documentos/{id}/arquivo` | PTL_FORNECEDOR:consultar |  |
| POST | `/api/portais/fornecedores/documentos/{id}/decidir` | PTL_FORNECEDOR:aprovar |  |
| GET | `/api/portais/fornecedores/mensagens` | PTL_FORNECEDOR:consultar | Esclarecimentos de RFQ ainda sem resposta da empresa (a última mensagem é do fornecedor). |
| GET | `/api/portais/fornecedores/ocorrencias` | PTL_FORNECEDOR:consultar |  |
| POST | `/api/portais/fornecedores/ocorrencias/{id}/mensagens` | PTL_FORNECEDOR:responder |  |
| POST | `/api/portais/fornecedores/ocorrencias/{id}/resolver` | PTL_FORNECEDOR:responder |  |
| POST | `/api/portais/fornecedores/rfqs/{id}/esclarecimentos` | PTL_FORNECEDOR:responder |  |
| POST | `/api/portal-fornecedor/auth/ativar` | autenticado |  |
| POST | `/api/portal-fornecedor/auth/login` | autenticado |  |
| POST | `/api/portal-fornecedor/auth/logout` | autenticado |  |
| GET | `/api/portal-fornecedor/auth/me` | autenticado |  |
| GET | `/api/portal-fornecedor/cadastro` | autenticado |  |
| PUT | `/api/portal-fornecedor/cadastro` | autenticado |  |
| POST | `/api/portal-fornecedor/cadastro/alteracoes` | autenticado |  |
| POST | `/api/portal-fornecedor/documentos` | autenticado |  |
| GET | `/api/portal-fornecedor/indicadores` | autenticado | Só os scorecards publicados do próprio fornecedor; métrica sem base aparece como tal (sem nota inferida). |
| GET | `/api/portal-fornecedor/nao-conformidades` | autenticado |  |
| POST | `/api/portal-fornecedor/nao-conformidades/{id}/{acao}` | autenticado |  |
| GET | `/api/portal-fornecedor/notas` | autenticado |  |
| POST | `/api/portal-fornecedor/notas` | autenticado |  |
| GET | `/api/portal-fornecedor/notas/{id}/danfe` | autenticado |  |
| GET | `/api/portal-fornecedor/notas/{id}/xml` | autenticado |  |
| GET | `/api/portal-fornecedor/ocorrencias` | autenticado |  |
| POST | `/api/portal-fornecedor/ocorrencias` | autenticado |  |
| POST | `/api/portal-fornecedor/ocorrencias/{id}/mensagens` | autenticado |  |
| GET | `/api/portal-fornecedor/pagamentos` | autenticado |  |
| GET | `/api/portal-fornecedor/painel` | autenticado |  |
| GET | `/api/portal-fornecedor/pedidos` | autenticado |  |
| GET | `/api/portal-fornecedor/pedidos/{id}` | autenticado |  |
| POST | `/api/portal-fornecedor/pedidos/{id}/confirmar` | autenticado |  |
| POST | `/api/portal-fornecedor/pedidos/{id}/embarques` | autenticado |  |
| GET | `/api/portal-fornecedor/rfqs` | autenticado |  |
| GET | `/api/portal-fornecedor/rfqs/{id}` | autenticado |  |
| POST | `/api/portal-fornecedor/rfqs/{id}/declinar` | autenticado |  |
| POST | `/api/portal-fornecedor/rfqs/{id}/esclarecimentos` | autenticado |  |
| POST | `/api/portal-fornecedor/rfqs/{id}/proposta` | autenticado |  |

## producao

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/producao/apontamentos` | PRD_APONTAMENTOS:consultar |  |
| POST | `/api/producao/apontamentos` | PRD_APONTAMENTOS:incluir |  |
| GET | `/api/producao/apontamentos/{id}` | PRD_APONTAMENTOS:consultar |  |
| PUT | `/api/producao/apontamentos/{id}` | PRD_APONTAMENTOS:alterar |  |
| POST | `/api/producao/apontamentos/{id}/estornar` | PRD_APONTAMENTOS:estornar |  |
| GET | `/api/producao/centros` | PRD_CENTROS:consultar |  |
| POST | `/api/producao/centros` | PRD_CENTROS:incluir |  |
| GET | `/api/producao/centros-trabalho/{id}/capacidade` | PRD_CENTROS:consultar |  |
| PUT | `/api/producao/centros-trabalho/{id}/equipamentos` | PRD_CENTROS:alterar |  |
| GET | `/api/producao/centros/{id}` | PRD_CENTROS:consultar |  |
| PUT | `/api/producao/centros/{id}` | PRD_CENTROS:alterar |  |
| GET | `/api/producao/custos` | PRD_CUSTEIO:consultar |  |
| POST | `/api/producao/custos` | PRD_CUSTEIO:incluir |  |
| GET | `/api/producao/custos-padrao` | PRD_CUSTEIO:consultar |  |
| POST | `/api/producao/custos-padrao` | PRD_CUSTEIO:incluir |  |
| GET | `/api/producao/custos-padrao/{id}` | PRD_CUSTEIO:consultar |  |
| PUT | `/api/producao/custos-padrao/{id}` | PRD_CUSTEIO:alterar |  |
| POST | `/api/producao/custos-padrao/{id}/aprovar` | PRD_CUSTEIO:aprovar |  |
| POST | `/api/producao/custos/rateio` | PRD_CUSTEIO:incluir |  |
| GET | `/api/producao/custos/{id}` | PRD_CUSTEIO:consultar |  |
| PUT | `/api/producao/custos/{id}` | PRD_CUSTEIO:alterar |  |
| POST | `/api/producao/custos/{id}/estornar` | PRD_CUSTEIO:estornar |  |
| GET | `/api/producao/encerramentos` | PRD_ENCERRAMENTO:consultar |  |
| POST | `/api/producao/encerramentos` | PRD_ENCERRAMENTO:encerrar |  |
| GET | `/api/producao/encerramentos/{id}` | PRD_ENCERRAMENTO:consultar |  |
| POST | `/api/producao/encerramentos/{id}/reabrir` | PRD_ENCERRAMENTO:reabrir |  |
| GET | `/api/producao/entradas` | PRD_ENTRADAS:consultar |  |
| POST | `/api/producao/entradas` | PRD_ENTRADAS:incluir |  |
| GET | `/api/producao/entradas/{id}` | PRD_ENTRADAS:consultar |  |
| POST | `/api/producao/entradas/{id}/estornar` | PRD_ENTRADAS:estornar |  |
| GET | `/api/producao/fichas` | PRD_FICHAS:consultar |  |
| POST | `/api/producao/fichas` | PRD_FICHAS:incluir |  |
| DELETE | `/api/producao/fichas/{id}` | PRD_FICHAS:excluir |  |
| GET | `/api/producao/fichas/{id}` | PRD_FICHAS:consultar |  |
| PUT | `/api/producao/fichas/{id}` | PRD_FICHAS:alterar |  |
| POST | `/api/producao/fichas/{id}/ativar` | PRD_FICHAS:ativar |  |
| POST | `/api/producao/fichas/{id}/nova-versao` | PRD_FICHAS:incluir |  |
| POST | `/api/producao/fichas/{id}/obsoletar` | PRD_FICHAS:ativar |  |
| GET | `/api/producao/inspecoes` | PRD_INSPECOES:consultar |  |
| POST | `/api/producao/inspecoes` | PRD_INSPECOES:incluir |  |
| GET | `/api/producao/inspecoes/{id}` | PRD_INSPECOES:consultar |  |
| PUT | `/api/producao/inspecoes/{id}` | PRD_INSPECOES:alterar |  |
| POST | `/api/producao/inspecoes/{id}/cancelar` | PRD_INSPECOES:cancelar |  |
| POST | `/api/producao/inspecoes/{id}/registrar` | PRD_INSPECOES:registrar |  |
| GET | `/api/producao/mps` | PRD_MPS:consultar |  |
| POST | `/api/producao/mps` | PRD_MPS:incluir |  |
| GET | `/api/producao/mps/{id}` | PRD_MPS:consultar |  |
| PUT | `/api/producao/mps/{id}` | PRD_MPS:alterar |  |
| POST | `/api/producao/mps/{id}/cancelar` | PRD_MPS:cancelar |  |
| POST | `/api/producao/mps/{id}/encerrar` | PRD_MPS:encerrar |  |
| POST | `/api/producao/mps/{id}/firmar` | PRD_MPS:firmar |  |
| GET | `/api/producao/mrp` | PRD_MRP:consultar |  |
| POST | `/api/producao/mrp` | PRD_MRP:calcular |  |
| GET | `/api/producao/mrp/{id}` | PRD_MRP:consultar |  |
| PUT | `/api/producao/mrp/{id}` | PRD_MRP:calcular |  |
| POST | `/api/producao/mrp/{id}/cancelar` | PRD_MRP:cancelar |  |
| POST | `/api/producao/mrp/{id}/converter` | PRD_MRP:converter |  |
| POST | `/api/producao/mrp/{id}/recomendacoes/{rec_id}/descartar` | PRD_MRP:converter |  |
| GET | `/api/producao/ordens` | PRD_ORDENS:consultar |  |
| POST | `/api/producao/ordens` | PRD_ORDENS:incluir |  |
| GET | `/api/producao/ordens/{id}` | PRD_ORDENS:consultar |  |
| PUT | `/api/producao/ordens/{id}` | PRD_ORDENS:alterar |  |
| POST | `/api/producao/ordens/{id}/cancelar` | PRD_ORDENS:cancelar |  |
| POST | `/api/producao/ordens/{id}/concluir` | PRD_ORDENS:concluir |  |
| GET | `/api/producao/ordens/{id}/custeio` | PRD_CUSTEIO:consultar |  |
| GET | `/api/producao/ordens/{id}/encerramento` | PRD_ENCERRAMENTO:consultar |  |
| POST | `/api/producao/ordens/{id}/firmar` | PRD_ORDENS:firmar |  |
| POST | `/api/producao/ordens/{id}/liberar` | PRD_ORDENS:liberar |  |
| GET | `/api/producao/painel` | PRD_PAINEL:consultar |  |
| GET | `/api/producao/paradas` | PRD_PARADAS:consultar |  |
| POST | `/api/producao/paradas` | PRD_PARADAS:incluir |  |
| GET | `/api/producao/paradas/{id}` | PRD_PARADAS:consultar |  |
| PUT | `/api/producao/paradas/{id}` | PRD_PARADAS:alterar |  |
| POST | `/api/producao/paradas/{id}/cancelar` | PRD_PARADAS:cancelar |  |
| POST | `/api/producao/paradas/{id}/encerrar` | PRD_PARADAS:encerrar |  |
| POST | `/api/producao/paradas/{id}/tratar` | PRD_PARADAS:tratar |  |
| GET | `/api/producao/parametros` | PRD_PARAMETROS:consultar |  |
| PUT | `/api/producao/parametros` | PRD_PARAMETROS:alterar |  |
| GET | `/api/producao/planejamento/{produto_id}` | PRD_MRP:consultar |  |
| PUT | `/api/producao/planejamento/{produto_id}` | PRD_MRP:alterar |  |
| GET | `/api/producao/requisicoes` | PRD_REQUISICOES:consultar |  |
| POST | `/api/producao/requisicoes` | PRD_REQUISICOES:incluir |  |
| GET | `/api/producao/requisicoes/{id}` | PRD_REQUISICOES:consultar |  |
| PUT | `/api/producao/requisicoes/{id}` | PRD_REQUISICOES:alterar |  |
| POST | `/api/producao/requisicoes/{id}/atender` | PRD_REQUISICOES:atender |  |
| POST | `/api/producao/requisicoes/{id}/cancelar` | PRD_REQUISICOES:cancelar |  |
| POST | `/api/producao/requisicoes/{id}/estornar` | PRD_REQUISICOES:estornar |  |
| GET | `/api/producao/retrabalhos` | PRD_RETRABALHO:consultar |  |
| POST | `/api/producao/retrabalhos` | PRD_RETRABALHO:incluir |  |
| GET | `/api/producao/retrabalhos/{id}` | PRD_RETRABALHO:consultar |  |
| PUT | `/api/producao/retrabalhos/{id}` | PRD_RETRABALHO:alterar |  |
| POST | `/api/producao/retrabalhos/{id}/cancelar` | PRD_RETRABALHO:cancelar |  |
| POST | `/api/producao/retrabalhos/{id}/concluir` | PRD_RETRABALHO:executar |  |
| POST | `/api/producao/retrabalhos/{id}/decidir` | PRD_RETRABALHO:aprovar |  |
| POST | `/api/producao/retrabalhos/{id}/etapas` | PRD_RETRABALHO:executar |  |
| GET | `/api/producao/rollup` | PRD_CUSTEIO:consultar |  |
| GET | `/api/producao/roteiros` | PRD_ROTEIROS:consultar |  |
| POST | `/api/producao/roteiros` | PRD_ROTEIROS:incluir |  |
| DELETE | `/api/producao/roteiros/{id}` | PRD_ROTEIROS:excluir |  |
| GET | `/api/producao/roteiros/{id}` | PRD_ROTEIROS:consultar |  |
| PUT | `/api/producao/roteiros/{id}` | PRD_ROTEIROS:alterar |  |
| POST | `/api/producao/roteiros/{id}/ativar` | PRD_ROTEIROS:ativar |  |
| POST | `/api/producao/roteiros/{id}/nova-versao` | PRD_ROTEIROS:incluir |  |
| POST | `/api/producao/roteiros/{id}/obsoletar` | PRD_ROTEIROS:ativar |  |

## projetos

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/projetos/alocacoes` | PRJ_ALOCACOES:consultar |  |
| POST | `/api/projetos/alocacoes` | PRJ_ALOCACOES:incluir |  |
| GET | `/api/projetos/alocacoes/{id}` | PRJ_ALOCACOES:consultar |  |
| PUT | `/api/projetos/alocacoes/{id}` | PRJ_ALOCACOES:alterar |  |
| POST | `/api/projetos/alocacoes/{id}/cancelar` | PRJ_ALOCACOES:cancelar |  |
| POST | `/api/projetos/alocacoes/{id}/confirmar` | PRJ_ALOCACOES:confirmar |  |
| POST | `/api/projetos/alocacoes/{id}/encerrar` | PRJ_ALOCACOES:encerrar |  |
| GET | `/api/projetos/apontamentos` | PRJ_APONTAMENTOS:consultar |  |
| POST | `/api/projetos/apontamentos` | PRJ_APONTAMENTOS:incluir |  |
| GET | `/api/projetos/apontamentos/{id}` | PRJ_APONTAMENTOS:consultar |  |
| PUT | `/api/projetos/apontamentos/{id}` | PRJ_APONTAMENTOS:alterar |  |
| POST | `/api/projetos/apontamentos/{id}/aprovar` | PRJ_APONTAMENTOS:aprovar |  |
| POST | `/api/projetos/apontamentos/{id}/enviar` | PRJ_APONTAMENTOS:enviar |  |
| POST | `/api/projetos/apontamentos/{id}/estornar` | PRJ_APONTAMENTOS:estornar |  |
| POST | `/api/projetos/apontamentos/{id}/reprovar` | PRJ_APONTAMENTOS:reprovar |  |
| GET | `/api/projetos/atividades` | PRJ_EAP:consultar |  |
| POST | `/api/projetos/atividades` | PRJ_EAP:incluir |  |
| DELETE | `/api/projetos/atividades/{id}` | PRJ_EAP:excluir |  |
| GET | `/api/projetos/atividades/{id}` | PRJ_EAP:consultar |  |
| PUT | `/api/projetos/atividades/{id}` | PRJ_EAP:alterar |  |
| POST | `/api/projetos/atividades/{id}/cancelar` | PRJ_EAP:cancelar |  |
| POST | `/api/projetos/atividades/{id}/concluir` | PRJ_EAP:executar |  |
| POST | `/api/projetos/atividades/{id}/iniciar` | PRJ_EAP:executar |  |
| POST | `/api/projetos/atividades/{id}/progresso` | PRJ_EAP:executar |  |
| GET | `/api/projetos/consumos` | PRJ_CONSUMOS:consultar |  |
| POST | `/api/projetos/consumos` | PRJ_CONSUMOS:incluir |  |
| GET | `/api/projetos/consumos/{id}` | PRJ_CONSUMOS:consultar |  |
| PUT | `/api/projetos/consumos/{id}` | PRJ_CONSUMOS:alterar |  |
| POST | `/api/projetos/consumos/{id}/baixar` | PRJ_CONSUMOS:baixar |  |
| POST | `/api/projetos/consumos/{id}/cancelar` | PRJ_CONSUMOS:cancelar |  |
| POST | `/api/projetos/consumos/{id}/estornar` | PRJ_CONSUMOS:estornar |  |
| GET | `/api/projetos/despesas` | PRJ_DESPESAS:consultar |  |
| POST | `/api/projetos/despesas` | PRJ_DESPESAS:incluir |  |
| GET | `/api/projetos/despesas/{id}` | PRJ_DESPESAS:consultar |  |
| PUT | `/api/projetos/despesas/{id}` | PRJ_DESPESAS:alterar |  |
| POST | `/api/projetos/despesas/{id}/aprovar` | PRJ_DESPESAS:aprovar |  |
| POST | `/api/projetos/despesas/{id}/cancelar` | PRJ_DESPESAS:cancelar |  |
| POST | `/api/projetos/despesas/{id}/lancar` | PRJ_DESPESAS:lancar |  |
| GET | `/api/projetos/encerramentos` | PRJ_ENCERRAMENTO:consultar |  |
| POST | `/api/projetos/encerramentos` | PRJ_ENCERRAMENTO:incluir |  |
| GET | `/api/projetos/encerramentos/{id}` | PRJ_ENCERRAMENTO:consultar |  |
| PUT | `/api/projetos/encerramentos/{id}` | PRJ_ENCERRAMENTO:alterar |  |
| POST | `/api/projetos/encerramentos/{id}/aprovar` | PRJ_ENCERRAMENTO:aprovar |  |
| POST | `/api/projetos/encerramentos/{id}/reprovar` | PRJ_ENCERRAMENTO:reprovar |  |
| POST | `/api/projetos/encerramentos/{id}/submeter` | PRJ_ENCERRAMENTO:submeter |  |
| GET | `/api/projetos/entregas` | PRJ_ENTREGAS:consultar |  |
| POST | `/api/projetos/entregas` | PRJ_ENTREGAS:incluir |  |
| GET | `/api/projetos/entregas/arquivos/{id}` | PRJ_ENTREGAS:consultar |  |
| GET | `/api/projetos/entregas/{id}` | PRJ_ENTREGAS:consultar |  |
| PUT | `/api/projetos/entregas/{id}` | PRJ_ENTREGAS:alterar |  |
| POST | `/api/projetos/entregas/{id}/aceitar` | PRJ_ENTREGAS:aceitar |  |
| POST | `/api/projetos/entregas/{id}/aceite-tecnico` | PRJ_ACEITE_TECNICO:aprovar |  |
| GET | `/api/projetos/entregas/{id}/arquivos` | PRJ_ENTREGAS:consultar |  |
| POST | `/api/projetos/entregas/{id}/arquivos` | PRJ_ENTREGAS:alterar |  |
| POST | `/api/projetos/entregas/{id}/cancelar` | PRJ_ENTREGAS:cancelar |  |
| POST | `/api/projetos/entregas/{id}/recusar` | PRJ_ENTREGAS:recusar |  |
| POST | `/api/projetos/entregas/{id}/registrar` | PRJ_ENTREGAS:registrar |  |
| POST | `/api/projetos/entregas/{id}/revisar` | PRJ_ENTREGAS:incluir |  |
| GET | `/api/projetos/entregas/{id}/termo` | PRJ_ENTREGAS:consultar |  |
| GET | `/api/projetos/importacoes` | PRJ_IMPORTACAO:consultar |  |
| POST | `/api/projetos/importacoes` | PRJ_IMPORTACAO:executar |  |
| GET | `/api/projetos/importacoes/modelo/{entidade}` | PRJ_IMPORTACAO:consultar |  |
| GET | `/api/projetos/linhas-base/{id}/comparacao` | PRJ_CRONOGRAMA:consultar |  |
| GET | `/api/projetos/marcos` | PRJ_CRONOGRAMA:consultar |  |
| POST | `/api/projetos/marcos` | PRJ_CRONOGRAMA:incluir |  |
| GET | `/api/projetos/marcos/{id}` | PRJ_CRONOGRAMA:consultar |  |
| PUT | `/api/projetos/marcos/{id}` | PRJ_CRONOGRAMA:alterar |  |
| POST | `/api/projetos/marcos/{id}/atingir` | PRJ_CRONOGRAMA:atingir |  |
| POST | `/api/projetos/marcos/{id}/cancelar` | PRJ_CRONOGRAMA:cancelar |  |
| GET | `/api/projetos/medicoes` | PRJ_MEDICOES:consultar |  |
| POST | `/api/projetos/medicoes` | PRJ_MEDICOES:incluir |  |
| GET | `/api/projetos/medicoes/{id}` | PRJ_MEDICOES:consultar |  |
| PUT | `/api/projetos/medicoes/{id}` | PRJ_MEDICOES:alterar |  |
| POST | `/api/projetos/medicoes/{id}/aprovar` | PRJ_MEDICOES:aprovar |  |
| GET | `/api/projetos/medicoes/{id}/boletim` | PRJ_MEDICOES:consultar |  |
| POST | `/api/projetos/medicoes/{id}/cancelar` | PRJ_MEDICOES:cancelar |  |
| POST | `/api/projetos/medicoes/{id}/enviar` | PRJ_MEDICOES:enviar |  |
| POST | `/api/projetos/medicoes/{id}/faturar` | PRJ_MEDICOES:faturar |  |
| POST | `/api/projetos/medicoes/{id}/reprovar` | PRJ_MEDICOES:reprovar |  |
| GET | `/api/projetos/mudancas` | PRJ_MUDANCAS:consultar |  |
| POST | `/api/projetos/mudancas` | PRJ_MUDANCAS:incluir |  |
| GET | `/api/projetos/mudancas/{id}` | PRJ_MUDANCAS:consultar |  |
| PUT | `/api/projetos/mudancas/{id}` | PRJ_MUDANCAS:alterar |  |
| POST | `/api/projetos/mudancas/{id}/aprovar` | PRJ_MUDANCAS:aprovar |  |
| POST | `/api/projetos/mudancas/{id}/cancelar` | PRJ_MUDANCAS:cancelar |  |
| POST | `/api/projetos/mudancas/{id}/reprovar` | PRJ_MUDANCAS:reprovar |  |
| POST | `/api/projetos/mudancas/{id}/submeter` | PRJ_MUDANCAS:submeter |  |
| GET | `/api/projetos/parametros` | PRJ_PARAMETROS:consultar |  |
| PUT | `/api/projetos/parametros` | PRJ_PARAMETROS:alterar |  |
| GET | `/api/projetos/portfolio` | PRJ_PORTFOLIO:consultar |  |
| GET | `/api/projetos/projetos` | PRJ_PROJETOS:consultar |  |
| POST | `/api/projetos/projetos` | PRJ_PROJETOS:incluir |  |
| DELETE | `/api/projetos/projetos/{id}` | PRJ_PROJETOS:excluir |  |
| GET | `/api/projetos/projetos/{id}` | PRJ_PROJETOS:consultar |  |
| PUT | `/api/projetos/projetos/{id}` | PRJ_PROJETOS:alterar |  |
| POST | `/api/projetos/projetos/{id}/cancelar` | PRJ_PROJETOS:cancelar |  |
| POST | `/api/projetos/projetos/{id}/contratos` | PRJ_PROJETOS:alterar |  |
| GET | `/api/projetos/projetos/{id}/cronograma` | PRJ_CRONOGRAMA:consultar |  |
| GET | `/api/projetos/projetos/{id}/custos` | PRJ_PROJETOS:consultar | Orçamento × realizado × comprometido por origem e por atividade, receita e rentabilidade. |
| POST | `/api/projetos/projetos/{id}/empresas` | PRJ_PROJETOS:alterar |  |
| GET | `/api/projetos/projetos/{id}/eventos` | PRJ_PROJETOS:consultar |  |
| POST | `/api/projetos/projetos/{id}/iniciar` | PRJ_PROJETOS:iniciar |  |
| GET | `/api/projetos/projetos/{id}/linhas-base` | PRJ_CRONOGRAMA:consultar |  |
| POST | `/api/projetos/projetos/{id}/linhas-base` | PRJ_CRONOGRAMA:alterar |  |
| GET | `/api/projetos/projetos/{id}/pendencias` | PRJ_ENCERRAMENTO:consultar |  |
| GET | `/api/projetos/projetos/{id}/requisicoes` | PRJ_REQUISICOES:consultar |  |
| POST | `/api/projetos/projetos/{id}/requisicoes` | PRJ_REQUISICOES:incluir |  |
| POST | `/api/projetos/projetos/{id}/retomar` | PRJ_PROJETOS:suspender |  |
| POST | `/api/projetos/projetos/{id}/suspender` | PRJ_PROJETOS:suspender |  |
| GET | `/api/projetos/projetos/{id}/vinculos` | PRJ_PROJETOS:consultar |  |
| GET | `/api/projetos/riscos` | PRJ_RISCOS:consultar |  |
| POST | `/api/projetos/riscos` | PRJ_RISCOS:incluir |  |
| GET | `/api/projetos/riscos/{id}` | PRJ_RISCOS:consultar |  |
| PUT | `/api/projetos/riscos/{id}` | PRJ_RISCOS:alterar |  |
| POST | `/api/projetos/riscos/{id}/encerrar` | PRJ_RISCOS:encerrar |  |
| POST | `/api/projetos/riscos/{id}/mitigar` | PRJ_RISCOS:encerrar |  |
| POST | `/api/projetos/riscos/{id}/tratar` | PRJ_RISCOS:tratar |  |

## qualidade

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/qualidade/auditorias` | QUA_AUDITORIAS:consultar |  |
| POST | `/api/qualidade/auditorias` | QUA_AUDITORIAS:incluir |  |
| GET | `/api/qualidade/auditorias/{id}` | QUA_AUDITORIAS:consultar |  |
| PUT | `/api/qualidade/auditorias/{id}` | QUA_AUDITORIAS:alterar |  |
| POST | `/api/qualidade/auditorias/{id}/cancelar` | QUA_AUDITORIAS:cancelar |  |
| POST | `/api/qualidade/auditorias/{id}/concluir` | QUA_AUDITORIAS:concluir |  |
| POST | `/api/qualidade/auditorias/{id}/encerrar` | QUA_AUDITORIAS:encerrar |  |
| POST | `/api/qualidade/auditorias/{id}/iniciar` | QUA_AUDITORIAS:executar |  |
| GET | `/api/qualidade/calibracoes` | QUA_CALIBRACAO:consultar |  |
| POST | `/api/qualidade/calibracoes` | QUA_CALIBRACAO:incluir |  |
| GET | `/api/qualidade/calibracoes/{id}` | QUA_CALIBRACAO:consultar |  |
| PUT | `/api/qualidade/calibracoes/{id}` | QUA_CALIBRACAO:alterar |  |
| POST | `/api/qualidade/calibracoes/{id}/cancelar` | QUA_CALIBRACAO:alterar |  |
| POST | `/api/qualidade/calibracoes/{id}/efetivar` | QUA_CALIBRACAO:efetivar |  |
| GET | `/api/qualidade/capas` | QUA_CAPA:consultar |  |
| POST | `/api/qualidade/capas` | QUA_CAPA:incluir |  |
| GET | `/api/qualidade/capas/{id}` | QUA_CAPA:consultar |  |
| PUT | `/api/qualidade/capas/{id}` | QUA_CAPA:alterar |  |
| POST | `/api/qualidade/capas/{id}/acoes` | QUA_CAPA:alterar |  |
| POST | `/api/qualidade/capas/{id}/acoes/{acao_id}/concluir` | QUA_CAPA:executar |  |
| PUT | `/api/qualidade/capas/{id}/acoes/{acao_id}/tipo` | QUA_CAPA:alterar |  |
| POST | `/api/qualidade/capas/{id}/cancelar` | QUA_CAPA:cancelar |  |
| GET | `/api/qualidade/capas/{id}/eficacia` | QUA_CAPA:consultar |  |
| POST | `/api/qualidade/capas/{id}/executar` | QUA_CAPA:executar |  |
| POST | `/api/qualidade/capas/{id}/verificacoes` | QUA_CAPA:verificar |  |
| POST | `/api/qualidade/capas/{id}/verificar` | QUA_CAPA:verificar |  |
| GET | `/api/qualidade/homologacoes` | QUA_HOMOLOGACAO:consultar |  |
| POST | `/api/qualidade/homologacoes` | QUA_HOMOLOGACAO:incluir |  |
| GET | `/api/qualidade/homologacoes/{id}` | QUA_HOMOLOGACAO:consultar |  |
| PUT | `/api/qualidade/homologacoes/{id}` | QUA_HOMOLOGACAO:alterar |  |
| POST | `/api/qualidade/homologacoes/{id}/avaliar` | QUA_HOMOLOGACAO:avaliar |  |
| POST | `/api/qualidade/homologacoes/{id}/suspender` | QUA_HOMOLOGACAO:suspender |  |
| GET | `/api/qualidade/indicadores` | QUA_INDICADORES:consultar |  |
| POST | `/api/qualidade/indicadores` | QUA_INDICADORES:incluir |  |
| GET | `/api/qualidade/indicadores/{id}` | QUA_INDICADORES:consultar |  |
| PUT | `/api/qualidade/indicadores/{id}` | QUA_INDICADORES:alterar |  |
| POST | `/api/qualidade/indicadores/{id}/apurar` | QUA_INDICADORES:apurar |  |
| POST | `/api/qualidade/indicadores/{id}/serie/{serie_id}/plano` | QUA_INDICADORES:apurar |  |
| GET | `/api/qualidade/inspecoes` | QUA_INSPECOES:consultar |  |
| POST | `/api/qualidade/inspecoes` | QUA_INSPECOES:incluir |  |
| GET | `/api/qualidade/inspecoes/{id}` | QUA_INSPECOES:consultar |  |
| PUT | `/api/qualidade/inspecoes/{id}` | QUA_INSPECOES:alterar |  |
| POST | `/api/qualidade/inspecoes/{id}/amostras` | QUA_INSPECOES:inspecionar |  |
| POST | `/api/qualidade/inspecoes/{id}/cancelar` | QUA_INSPECOES:cancelar |  |
| POST | `/api/qualidade/inspecoes/{id}/concluir` | QUA_INSPECOES:concluir |  |
| POST | `/api/qualidade/inspecoes/{id}/iniciar` | QUA_INSPECOES:inspecionar |  |
| GET | `/api/qualidade/instrumentos` | QUA_CALIBRACAO:consultar |  |
| POST | `/api/qualidade/instrumentos` | QUA_CALIBRACAO:incluir |  |
| GET | `/api/qualidade/instrumentos/{id}` | QUA_CALIBRACAO:consultar |  |
| PUT | `/api/qualidade/instrumentos/{id}` | QUA_CALIBRACAO:alterar |  |
| POST | `/api/qualidade/instrumentos/{id}/bloqueio` | QUA_CALIBRACAO:bloquear |  |
| GET | `/api/qualidade/metricas` | QUA_INDICADORES:consultar |  |
| GET | `/api/qualidade/nao-conformidades` | QUA_NC:consultar |  |
| POST | `/api/qualidade/nao-conformidades` | QUA_NC:incluir |  |
| GET | `/api/qualidade/nao-conformidades/{id}` | QUA_NC:consultar |  |
| PUT | `/api/qualidade/nao-conformidades/{id}` | QUA_NC:alterar |  |
| POST | `/api/qualidade/nao-conformidades/{id}/analisar` | QUA_NC:analisar |  |
| POST | `/api/qualidade/nao-conformidades/{id}/cancelar` | QUA_NC:cancelar |  |
| POST | `/api/qualidade/nao-conformidades/{id}/encerrar` | QUA_NC:encerrar |  |
| GET | `/api/qualidade/nao-conformidades/{id}/tratamento` | QUA_NC:consultar |  |
| POST | `/api/qualidade/nao-conformidades/{id}/tratamento` | QUA_NC:alterar |  |
| POST | `/api/qualidade/nao-conformidades/{id}/tratamento/causas` | QUA_NC:analisar |  |
| POST | `/api/qualidade/nao-conformidades/{id}/tratamento/causas/{cid}/avaliar` | QUA_NC:analisar |  |
| POST | `/api/qualidade/nao-conformidades/{id}/tratamento/contencoes/{cid}/concluir` | QUA_NC:alterar |  |
| POST | `/api/qualidade/nao-conformidades/{id}/tratamento/conter` | QUA_NC:alterar |  |
| POST | `/api/qualidade/nao-conformidades/{id}/tratamento/investigar` | QUA_NC:analisar |  |
| POST | `/api/qualidade/nao-conformidades/{id}/tratamento/liberar` | QUA_NC:encerrar |  |
| POST | `/api/qualidade/nao-conformidades/{id}/tratamento/plano` | QUA_CAPA:executar |  |
| POST | `/api/qualidade/nao-conformidades/{id}/tratamento/reabrir` | QUA_NC:alterar |  |
| POST | `/api/qualidade/nao-conformidades/{id}/tratamento/reclassificar` | QUA_NC:analisar |  |
| POST | `/api/qualidade/nao-conformidades/{id}/tratamento/submeter-eficacia` | QUA_CAPA:executar |  |
| GET | `/api/qualidade/painel` | QUA_PAINEL:consultar |  |
| GET | `/api/qualidade/planos` | QUA_PLANOS:consultar |  |
| POST | `/api/qualidade/planos` | QUA_PLANOS:incluir |  |
| GET | `/api/qualidade/planos/{id}` | QUA_PLANOS:consultar |  |
| PUT | `/api/qualidade/planos/{id}` | QUA_PLANOS:alterar |  |
| POST | `/api/qualidade/planos/{id}/aprovar` | QUA_PLANOS:aprovar |  |
| POST | `/api/qualidade/planos/{id}/revisar` | QUA_PLANOS:revisar |  |
| GET | `/api/qualidade/quarentenas` | QUA_QUARENTENA:consultar |  |
| POST | `/api/qualidade/quarentenas` | QUA_QUARENTENA:incluir |  |
| GET | `/api/qualidade/quarentenas/{id}` | QUA_QUARENTENA:consultar |  |
| PUT | `/api/qualidade/quarentenas/{id}` | QUA_QUARENTENA:alterar |  |
| POST | `/api/qualidade/quarentenas/{id}/cancelar` | QUA_QUARENTENA:cancelar |  |
| POST | `/api/qualidade/quarentenas/{id}/decidir` | QUA_QUARENTENA:decidir |  |
| GET | `/api/qualidade/recebimento` | EST_QUALIDADE:consultar |  |
| GET | `/api/qualidade/recebimento/{id}` | EST_QUALIDADE:consultar |  |
| POST | `/api/qualidade/recebimento/{id}/nao-conformidade` | QUA_NC:incluir |  |
| GET | `/api/qualidade/reclamacoes` | QUA_RECLAMACOES:consultar |  |
| POST | `/api/qualidade/reclamacoes` | QUA_RECLAMACOES:incluir |  |
| GET | `/api/qualidade/reclamacoes/{id}` | QUA_RECLAMACOES:consultar |  |
| PUT | `/api/qualidade/reclamacoes/{id}` | QUA_RECLAMACOES:alterar |  |
| POST | `/api/qualidade/reclamacoes/{id}/analisar` | QUA_RECLAMACOES:analisar |  |
| POST | `/api/qualidade/reclamacoes/{id}/cancelar` | QUA_RECLAMACOES:cancelar |  |
| POST | `/api/qualidade/reclamacoes/{id}/encerrar` | QUA_RECLAMACOES:encerrar |  |
| POST | `/api/qualidade/reclamacoes/{id}/responder` | QUA_RECLAMACOES:responder |  |

## seguranca

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| POST | `/api/auth/login` | autenticado |  |
| POST | `/api/auth/logout` | autenticado |  |
| GET | `/api/auth/me` | autenticado |  |
| GET | `/api/auth/mfa` | autenticado |  |
| POST | `/api/auth/mfa/confirmar` | autenticado |  |
| POST | `/api/auth/mfa/desativar` | autenticado |  |
| POST | `/api/auth/mfa/iniciar` | autenticado |  |
| POST | `/api/auth/sso/callback` | autenticado |  |
| GET | `/api/auth/sso/provedores` | autenticado |  |
| POST | `/api/auth/sso/{codigo}/iniciar` | autenticado |  |
| POST | `/api/auth/trocar-senha` | autenticado |  |
| GET | `/api/perfis` | SEG_PERFIS |  |
| POST | `/api/perfis` | SEG_PERFIS |  |
| DELETE | `/api/perfis/{id}` | SEG_PERFIS |  |
| PUT | `/api/perfis/{id}` | SEG_PERFIS |  |
| GET | `/api/scim/v2/Groups` | autenticado |  |
| GET | `/api/scim/v2/Groups/{id}` | autenticado |  |
| PATCH | `/api/scim/v2/Groups/{id}` | autenticado | Adiciona/remove membros: cada membro recebe (ou perde) o perfil no sistema dele, na coligada do token. |
| GET | `/api/scim/v2/ResourceTypes` | autenticado |  |
| GET | `/api/scim/v2/ServiceProviderConfig` | autenticado |  |
| GET | `/api/scim/v2/Users` | autenticado |  |
| POST | `/api/scim/v2/Users` | autenticado |  |
| DELETE | `/api/scim/v2/Users/{id}` | autenticado | Exclusão lógica: inativa, revoga sessões e retira os acessos da coligada da integração. |
| GET | `/api/scim/v2/Users/{id}` | autenticado |  |
| PATCH | `/api/scim/v2/Users/{id}` | autenticado |  |
| PUT | `/api/scim/v2/Users/{id}` | autenticado |  |
| GET | `/api/seguranca/acessos-temporarios` | SEG_CONCESSOES:consultar |  |
| POST | `/api/seguranca/acessos-temporarios` | SEG_CONCESSOES:incluir |  |
| POST | `/api/seguranca/acessos-temporarios/{id}/revogar` | SEG_CONCESSOES:revogar |  |
| GET | `/api/seguranca/alteracoes` | SEG_AUDITORIA |  |
| GET | `/api/seguranca/auditoria` | SEG_AUDITORIA |  |
| GET | `/api/seguranca/auditoria-retencao` | SEG_RETENCAO:consultar |  |
| POST | `/api/seguranca/auditoria-retencao/executar` | SEG_RETENCAO:executar |  |
| GET | `/api/seguranca/credenciais` | SEG_CREDENCIAIS:consultar |  |
| POST | `/api/seguranca/credenciais` | SEG_CREDENCIAIS:incluir |  |
| GET | `/api/seguranca/credenciais/chaves-api` | SEG_CREDENCIAIS:consultar | Chaves de API das integrações (somente leitura; são geridas em Integrações > Sistemas e credenciais). |
| GET | `/api/seguranca/credenciais/{id}` | SEG_CREDENCIAIS:consultar |  |
| PUT | `/api/seguranca/credenciais/{id}` | SEG_CREDENCIAIS:alterar |  |
| POST | `/api/seguranca/credenciais/{id}/revogar` | SEG_CREDENCIAIS:revogar |  |
| POST | `/api/seguranca/credenciais/{id}/rotacionar` | SEG_CREDENCIAIS:rotacionar |  |
| GET | `/api/seguranca/desligamentos` | SEG_DESLIGAMENTOS:consultar |  |
| POST | `/api/seguranca/desligamentos` | SEG_DESLIGAMENTOS:incluir |  |
| GET | `/api/seguranca/desligamentos/{id}` | SEG_DESLIGAMENTOS:consultar |  |
| PUT | `/api/seguranca/desligamentos/{id}` | SEG_DESLIGAMENTOS:alterar |  |
| POST | `/api/seguranca/desligamentos/{id}/cancelar` | SEG_DESLIGAMENTOS:cancelar |  |
| POST | `/api/seguranca/desligamentos/{id}/conferir` | SEG_DESLIGAMENTOS:conferir |  |
| POST | `/api/seguranca/desligamentos/{id}/executar` | SEG_DESLIGAMENTOS:executar |  |
| GET | `/api/seguranca/dispositivos` | SEG_DISPOSITIVOS:consultar |  |
| POST | `/api/seguranca/dispositivos/{id}/bloquear` | SEG_DISPOSITIVOS:alterar |  |
| POST | `/api/seguranca/dispositivos/{id}/confiar` | SEG_DISPOSITIVOS:alterar |  |
| POST | `/api/seguranca/dispositivos/{id}/desbloquear` | SEG_DISPOSITIVOS:alterar |  |
| GET | `/api/seguranca/escopos` | SEG_ESCOPOS:consultar |  |
| POST | `/api/seguranca/escopos` | SEG_ESCOPOS:incluir |  |
| GET | `/api/seguranca/escopos/catalogo` | SEG_ESCOPOS:consultar | Recursos e campos que aceitam escopo, e quais têm vínculo com o usuário ("próprio usuário"). |
| DELETE | `/api/seguranca/escopos/{id}` | SEG_ESCOPOS:excluir |  |
| PUT | `/api/seguranca/escopos/{id}` | SEG_ESCOPOS:alterar |  |
| GET | `/api/seguranca/historico-concessoes` | SEG_CONCESSOES:consultar |  |
| GET | `/api/seguranca/incidentes` | SEG_INCIDENTES:consultar |  |
| POST | `/api/seguranca/incidentes` | SEG_INCIDENTES:incluir |  |
| GET | `/api/seguranca/incidentes/{id}` | SEG_INCIDENTES:consultar |  |
| PUT | `/api/seguranca/incidentes/{id}` | SEG_INCIDENTES:alterar |  |
| POST | `/api/seguranca/incidentes/{id}/transicao` | SEG_INCIDENTES:consultar |  |
| GET | `/api/seguranca/logs-imutaveis` | SEG_LOGS:consultar |  |
| POST | `/api/seguranca/logs-imutaveis` | SEG_LOGS:incluir |  |
| POST | `/api/seguranca/logs-imutaveis/selar` | SEG_LOGS:selar |  |
| GET | `/api/seguranca/logs-imutaveis/verificacao` | SEG_LOGS:verificar |  |
| GET | `/api/seguranca/logs-imutaveis/{id}` | SEG_LOGS:consultar |  |
| GET | `/api/seguranca/politica` | autenticado |  |
| PUT | `/api/seguranca/politica` | autenticado |  |
| GET | `/api/seguranca/politica-acesso` | SEG_POLITICA:consultar |  |
| PUT | `/api/seguranca/politica-acesso` | SEG_POLITICA:alterar |  |
| GET | `/api/seguranca/politica-acesso/excecoes` | SEG_POLITICA:consultar |  |
| POST | `/api/seguranca/politica-acesso/excecoes` | SEG_POLITICA:alterar |  |
| DELETE | `/api/seguranca/politica-acesso/excecoes/{id}` | SEG_POLITICA:alterar |  |
| GET | `/api/seguranca/recursos` | autenticado |  |
| GET | `/api/seguranca/revisoes` | SEG_REVISOES:consultar |  |
| POST | `/api/seguranca/revisoes` | SEG_REVISOES:incluir |  |
| GET | `/api/seguranca/revisoes/{id}` | SEG_REVISOES:consultar |  |
| PUT | `/api/seguranca/revisoes/{id}` | SEG_REVISOES:alterar |  |
| POST | `/api/seguranca/revisoes/{id}/cancelar` | SEG_REVISOES:cancelar |  |
| POST | `/api/seguranca/revisoes/{id}/concluir` | SEG_REVISOES:concluir |  |
| POST | `/api/seguranca/revisoes/{id}/iniciar` | SEG_REVISOES:iniciar |  |
| POST | `/api/seguranca/revisoes/{id}/itens/{item_id}/decidir` | SEG_REVISOES:revisar |  |
| GET | `/api/seguranca/sessoes` | SEG_SESSOES |  |
| GET | `/api/seguranca/sessoes/historico` | SEG_DISPOSITIVOS:consultar |  |
| DELETE | `/api/seguranca/sessoes/{id}` | SEG_SESSOES |  |
| GET | `/api/seguranca/sessoes/{id}/eventos` | SEG_DISPOSITIVOS:consultar |  |
| POST | `/api/seguranca/sessoes/{id}/revogar` | SEG_DISPOSITIVOS:excluir |  |
| GET | `/api/seguranca/sod/analise` | SEG_SOD:consultar |  |
| GET | `/api/seguranca/sod/excecoes` | SEG_SOD:consultar |  |
| POST | `/api/seguranca/sod/excecoes` | SEG_SOD:incluir |  |
| POST | `/api/seguranca/sod/excecoes/{id}/decidir` | SEG_SOD:aprovar |  |
| POST | `/api/seguranca/sod/excecoes/{id}/revogar` | SEG_SOD:aprovar |  |
| GET | `/api/seguranca/sod/regras` | SEG_SOD:consultar |  |
| POST | `/api/seguranca/sod/regras` | SEG_SOD:incluir |  |
| GET | `/api/seguranca/sod/regras/{id}` | SEG_SOD:consultar |  |
| PUT | `/api/seguranca/sod/regras/{id}` | SEG_SOD:alterar |  |
| POST | `/api/seguranca/sod/regras/{id}/ativar` | SEG_SOD:ativar |  |
| POST | `/api/seguranca/sod/regras/{id}/inativar` | SEG_SOD:ativar |  |
| GET | `/api/seguranca/sod/simular` | SEG_SOD:consultar |  |
| GET | `/api/seguranca/solicitacoes` | SEG_SOLICITACOES:consultar |  |
| POST | `/api/seguranca/solicitacoes` | SEG_SOLICITACOES:incluir |  |
| GET | `/api/seguranca/solicitacoes/{id}` | SEG_SOLICITACOES:consultar |  |
| PUT | `/api/seguranca/solicitacoes/{id}` | SEG_SOLICITACOES:alterar |  |
| POST | `/api/seguranca/solicitacoes/{id}/cancelar` | SEG_SOLICITACOES:cancelar |  |
| POST | `/api/seguranca/solicitacoes/{id}/decidir` | SEG_SOLICITACOES:aprovar |  |
| POST | `/api/seguranca/solicitacoes/{id}/enviar` | SEG_SOLICITACOES:enviar |  |
| GET | `/api/seguranca/sso/provedores` | SEG_SSO:consultar |  |
| POST | `/api/seguranca/sso/provedores` | SEG_SSO:incluir |  |
| GET | `/api/seguranca/sso/provedores/{id}` | SEG_SSO:consultar |  |
| PUT | `/api/seguranca/sso/provedores/{id}` | SEG_SSO:alterar |  |
| POST | `/api/seguranca/sso/provedores/{id}/ativar` | SEG_SSO:ativar |  |
| POST | `/api/seguranca/sso/provedores/{id}/inativar` | SEG_SSO:ativar |  |
| GET | `/api/seguranca/sso/vinculos` | SEG_SSO:consultar |  |
| DELETE | `/api/seguranca/sso/vinculos/{id}` | SEG_SSO:excluir |  |
| GET | `/api/usuarios` | SEG_USUARIOS |  |
| POST | `/api/usuarios` | SEG_USUARIOS |  |
| PUT | `/api/usuarios/{id}` | SEG_USUARIOS |  |
| GET | `/api/usuarios/{id}/acessos` | SEG_USUARIOS |  |
| PUT | `/api/usuarios/{id}/acessos` | SEG_USUARIOS:alterar | Supervisor só altera acessos dos sistemas e coligadas em que é supervisor. |
| POST | `/api/usuarios/{id}/desbloquear` | SEG_USUARIOS:alterar |  |
| POST | `/api/usuarios/{id}/mfa/redefinir` | SEG_USUARIOS:alterar |  |

## servicos

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/servicos/catalogo` | SRV_CATALOGO:consultar |  |
| POST | `/api/servicos/catalogo` | SRV_CATALOGO:incluir |  |
| DELETE | `/api/servicos/catalogo/{id}` | SRV_CATALOGO:excluir |  |
| GET | `/api/servicos/catalogo/{id}` | SRV_CATALOGO:consultar |  |
| PUT | `/api/servicos/catalogo/{id}` | SRV_CATALOGO:alterar |  |
| GET | `/api/servicos/chamados` | SRV_CHAMADOS:consultar |  |
| POST | `/api/servicos/chamados` | SRV_CHAMADOS:incluir |  |
| GET | `/api/servicos/chamados/kanban` | SRV_CHAMADOS:consultar |  |
| GET | `/api/servicos/chamados/{id}` | SRV_CHAMADOS:consultar |  |
| PUT | `/api/servicos/chamados/{id}` | SRV_CHAMADOS:alterar |  |
| POST | `/api/servicos/chamados/{id}/escalonar` | SRV_SLA:alterar |  |
| POST | `/api/servicos/chamados/{id}/eventos` | SRV_CHAMADOS:alterar |  |
| POST | `/api/servicos/chamados/{id}/mover` | SRV_CHAMADOS:alterar |  |
| GET | `/api/servicos/checklists` | SRV_CATALOGO:consultar |  |
| POST | `/api/servicos/checklists` | SRV_CATALOGO:incluir |  |
| GET | `/api/servicos/checklists/{id}` | SRV_CATALOGO:consultar |  |
| PUT | `/api/servicos/checklists/{id}` | SRV_CATALOGO:alterar |  |
| GET | `/api/servicos/execucoes` | SRV_ORDENS:consultar |  |
| GET | `/api/servicos/execucoes/{id}` | SRV_ORDENS:consultar |  |
| PUT | `/api/servicos/execucoes/{id}` | SRV_ORDENS:executar |  |
| POST | `/api/servicos/execucoes/{id}/concluir` | SRV_ORDENS:executar |  |
| GET | `/api/servicos/faturamentos` | SRV_FATURAMENTO:consultar |  |
| POST | `/api/servicos/faturamentos` | SRV_FATURAMENTO:incluir |  |
| GET | `/api/servicos/faturamentos/pendentes` | SRV_FATURAMENTO:consultar |  |
| GET | `/api/servicos/faturamentos/{id}` | SRV_FATURAMENTO:consultar |  |
| PUT | `/api/servicos/faturamentos/{id}` | SRV_FATURAMENTO:alterar |  |
| POST | `/api/servicos/faturamentos/{id}/cancelar` | SRV_FATURAMENTO:cancelar |  |
| POST | `/api/servicos/faturamentos/{id}/emitir` | SRV_FATURAMENTO:faturar |  |
| GET | `/api/servicos/garantias` | SRV_GARANTIAS:consultar |  |
| POST | `/api/servicos/garantias` | SRV_GARANTIAS:incluir |  |
| GET | `/api/servicos/garantias/elegibilidade` | SRV_GARANTIAS:consultar |  |
| GET | `/api/servicos/garantias/{id}` | SRV_GARANTIAS:consultar |  |
| PUT | `/api/servicos/garantias/{id}` | SRV_GARANTIAS:alterar |  |
| POST | `/api/servicos/garantias/{id}/cancelar` | SRV_GARANTIAS:excluir |  |
| POST | `/api/servicos/garantias/{id}/ocorrencias` | SRV_GARANTIAS:alterar |  |
| POST | `/api/servicos/garantias/{id}/ocorrencias/{ocorrencia_id}/decidir` | SRV_GARANTIAS:alterar |  |
| GET | `/api/servicos/orcamentos` | SRV_ORCAMENTOS:consultar |  |
| POST | `/api/servicos/orcamentos` | SRV_ORCAMENTOS:incluir |  |
| GET | `/api/servicos/orcamentos/{id}` | SRV_ORCAMENTOS:consultar |  |
| PUT | `/api/servicos/orcamentos/{id}` | SRV_ORCAMENTOS:alterar |  |
| POST | `/api/servicos/orcamentos/{id}/aprovar` | SRV_ORCAMENTOS:aprovar |  |
| POST | `/api/servicos/orcamentos/{id}/cancelar` | SRV_ORCAMENTOS:cancelar |  |
| POST | `/api/servicos/orcamentos/{id}/enviar` | SRV_ORCAMENTOS:alterar |  |
| POST | `/api/servicos/orcamentos/{id}/reprovar` | SRV_ORCAMENTOS:aprovar |  |
| GET | `/api/servicos/ordens` | SRV_ORDENS:consultar |  |
| POST | `/api/servicos/ordens` | SRV_ORDENS:incluir |  |
| GET | `/api/servicos/ordens/{id}` | SRV_ORDENS:consultar |  |
| PUT | `/api/servicos/ordens/{id}` | SRV_ORDENS:alterar |  |
| POST | `/api/servicos/ordens/{id}/aceitar` | SRV_ORDENS:aprovar |  |
| POST | `/api/servicos/ordens/{id}/aceites` | SRV_ORDENS:aprovar |  |
| POST | `/api/servicos/ordens/{id}/aceites/{aid}/decidir` | SRV_ORDENS:aprovar |  |
| POST | `/api/servicos/ordens/{id}/aceites/{aid}/documentos` | SRV_ORDENS:aprovar |  |
| POST | `/api/servicos/ordens/{id}/aceites/{aid}/encerrar-pendencias` | SRV_ORDENS:aprovar |  |
| POST | `/api/servicos/ordens/{id}/aceites/{aid}/ressalvas/{rid}/resolver` | SRV_ORDENS:alterar |  |
| POST | `/api/servicos/ordens/{id}/agendar` | SRV_ORDENS:alterar |  |
| PUT | `/api/servicos/ordens/{id}/atividades/{atividade_id}` | SRV_ORDENS:executar |  |
| GET | `/api/servicos/ordens/{id}/campo` | SRV_ORDENS:consultar |  |
| POST | `/api/servicos/ordens/{id}/campo/concluir` | SRV_ORDENS:executar |  |
| POST | `/api/servicos/ordens/{id}/campo/despachar` | SRV_ORDENS:executar |  |
| POST | `/api/servicos/ordens/{id}/campo/entrada` | SRV_ORDENS:executar |  |
| POST | `/api/servicos/ordens/{id}/campo/lotes` | SRV_ORDENS:executar |  |
| POST | `/api/servicos/ordens/{id}/campo/pausar` | SRV_ORDENS:executar |  |
| POST | `/api/servicos/ordens/{id}/campo/retomar` | SRV_ORDENS:executar |  |
| POST | `/api/servicos/ordens/{id}/campo/saida` | SRV_ORDENS:executar |  |
| PUT | `/api/servicos/ordens/{id}/campo/tarefas` | SRV_ORDENS:alterar |  |
| POST | `/api/servicos/ordens/{id}/campo/validar` | SRV_ORDENS:aprovar |  |
| POST | `/api/servicos/ordens/{id}/cancelar` | SRV_ORDENS:cancelar |  |
| POST | `/api/servicos/ordens/{id}/consumir` | SRV_ORDENS:executar |  |
| POST | `/api/servicos/ordens/{id}/devolver-material` | SRV_ORDENS:executar |  |
| POST | `/api/servicos/ordens/{id}/iniciar` | SRV_ORDENS:executar |  |
| GET | `/api/servicos/portal/{cliente_id}` | SRV_PORTAL:consultar |  |
| POST | `/api/servicos/portal/{cliente_id}/chamados` | SRV_PORTAL:incluir |  |
| GET | `/api/servicos/sla/painel` | SRV_SLA:consultar |  |
| GET | `/api/servicos/sla/politicas` | SRV_SLA:consultar |  |
| POST | `/api/servicos/sla/politicas` | SRV_SLA:incluir |  |
| GET | `/api/servicos/sla/politicas/{id}` | SRV_SLA:consultar |  |
| PUT | `/api/servicos/sla/politicas/{id}` | SRV_SLA:alterar |  |
| GET | `/api/servicos/sla/simular` | SRV_SLA:consultar |  |
| POST | `/api/servicos/sla/verificar` | SRV_SLA:alterar |  |
| GET | `/api/servicos/tecnicos` | SRV_AGENDA:consultar |  |
| POST | `/api/servicos/tecnicos` | SRV_AGENDA:incluir |  |
| GET | `/api/servicos/tecnicos/{id}` | SRV_AGENDA:consultar |  |
| PUT | `/api/servicos/tecnicos/{id}` | SRV_AGENDA:alterar |  |
| GET | `/api/servicos/tecnicos/{id}/disponibilidade` | SRV_AGENDA:consultar |  |
| GET | `/api/servicos/triagens` | SRV_CHAMADOS:consultar |  |
| POST | `/api/servicos/triagens` | SRV_CHAMADOS:alterar |  |
| GET | `/api/servicos/triagens/{id}` | SRV_CHAMADOS:consultar |  |
| PUT | `/api/servicos/triagens/{id}` | SRV_CHAMADOS:alterar |  |
| POST | `/api/servicos/triagens/{id}/concluir` | SRV_CHAMADOS:alterar |  |
| GET | `/api/servicos/visitas` | SRV_AGENDA:consultar |  |
| POST | `/api/servicos/visitas` | SRV_AGENDA:incluir |  |
| POST | `/api/servicos/visitas/{id}/cancelar` | SRV_AGENDA:alterar |  |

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
| POST | `/api/workflow/delegacoes/{id}/aprovar` | WKF_DELEGACOES:consultar |  |
| POST | `/api/workflow/delegacoes/{id}/revogar` | WKF_DELEGACOES:consultar |  |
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

