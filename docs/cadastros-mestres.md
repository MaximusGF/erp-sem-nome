# Cadastros mestres — complementos

Arquivos em `backend/app/modules/cadastros`:

- `mestres_models.py`: só tabelas novas; `parceiros` e `produtos` não mudam.
- `mestres.py`: as regras.
- `mestres_router.py`: as rotas.

Cobre as telas do Atlas ERP-0013, 0014, 0015, 0017, 0018 e 0023.

| Tela | Menu | API | Permissão |
|---|---|---|---|
| Fornecedores — homologação | Cadastros → Fornecedores — homologação | `/api/cadastros/fornecedores/{id}/ficha`, `/homologacao`, `/homologacao/situacao`, `/documentos`, `/avaliacoes`, `/fornecedores/documentos-vencendo` | `CAD_HOMOLOGACAO` |
| Crédito de clientes | Cadastros → Crédito de clientes | `/api/cadastros/clientes/{id}/credito`, `/perfil`, `/limites-condicao`, `/bloqueios`, `/grupos-parceiro/{id}/limite`, `/credito/parametros` | `CAD_CREDITO` |
| Contatos e endereços | Cadastros → Contatos e endereços | `/api/cadastros/parceiros/{id}/contatos`, `/parceiros/{id}/enderecos`, `/parceiros/{id}/enderecos/{tipo}` | `CAD_PARCEIROS` |
| Marcas e famílias | Cadastros → Marcas e famílias | `/api/cadastros/marcas`, `/familias`, `/colecoes`, `/produtos/{id}/classificacao`, `/produtos/{id}/imagens` | `CAD_PRODUTOS` |
| Unidades de medida | Cadastros → Unidades de medida | `/api/cadastros/unidades`, `/unidades/padrao`, `/unidades/sem-cadastro`, `/unidades/converter`, `/conversoes` | `CAD_PRODUTOS` |
| Classificações fiscais | Cadastros → Classificações fiscais | `/api/cadastros/classificacoes-fiscais`, `/{id}/ufs`, `/consulta`, `/pendencias` | `FIS_REGRAS` |

## Regras

- **Fornecedor**
  - A homologação exige ao menos um documento obrigatório e nenhum obrigatório vencido.
  - O documento fica vigente, vence em breve (30 dias) ou vencido.
  - Suspensão e reprovação exigem motivo, e os dois bloqueios também.
  - `mestres.fornecedor_apto(db, parceiro, "COMPRA")` erra quando o fornecedor está bloqueado, suspenso,
    reprovado ou com documento vencido. Fornecedor sem processo de homologação não é barrado.
  - O bloqueio de pagamento (`"PAGAMENTO"`) já trava a programação de pagamentos e a solicitação de pagamento
    pela API.
  - A nota é a média dos quatro critérios. Com 3 ou mais avaliações em 12 meses e média abaixo de 2,5, aparece
    um alerta.
  - Os bancos do fornecedor são os favorecidos do Bancário. A ficha mostra se a titularidade foi conferida e
    se a raiz do CNPJ é a mesma do fornecedor.
- **Crédito**
  - `financeiro.analisar_credito(db, parceiro, valor, hoje, condicao_id=None)` agora usa
    `mestres.motivos_credito` e erra com o primeiro motivo. As três regras antigas (bloqueio, vencido além da
    tolerância e limite geral) mantêm a ordem e as mensagens.
  - Entram as regras novas:
    - **Bloqueio manual:** tem motivo e período. Quem bloqueou não desbloqueia.
    - **Limite por condição de pagamento:** é o teto do total em aberto para vender naquela condição.
    - **Limite do grupo de clientes:** soma o em aberto de todos os parceiros do grupo.
    - **Parâmetros gerais:** dias de vencido que bloqueiam (vale quando o parceiro não tem tolerância
      própria), bloqueio por risco alto e exigência de limite cadastrado.
  - O risco de inadimplência olha os pagamentos dos últimos 12 meses: atraso médio, % pago com atraso e
    vencido em aberto.
- **Contatos e endereços**
  - Há um contato principal por papel e um endereço principal por tipo.
  - O principal de faturamento passa a ser o endereço fiscal do parceiro.
  - O endereço de faturamento não muda de UF enquanto a inscrição estadual for de outra.
  - `endereco_para(parceiro, tipo)` devolve o endereço do tipo ou, se não houver, o do cadastro.
- **Marcas e famílias**
  - A árvore segue família → grupo → subgrupo → linha, e cada nível exige o anterior.
  - A coleção de uma marca só classifica produtos dessa marca.
  - Imagens de até 5 MB. A primeira imagem do produto é a principal.
- **Unidades**
  - "Carregar padrão" inclui UN, PC, CX, KG, G, L, M, M2, M3, H e outras, mais as conversões básicas. Rodar de
    novo não duplica.
  - A conversão do produto tem prioridade sobre a geral; o sentido inverso é calculado.
  - Unidade sem fração recusa quantidade fracionada.
  - O cadastro do produto continua aceitando qualquer sigla, para não quebrar cadastros antigos e os das
    outras lanes. A tela lista as siglas em uso que não têm cadastro.
- **Classificações fiscais**
  - Cada NCM tem uma classificação por período, por regime e por operação; vigências sobrepostas são
    recusadas.
  - A consulta por NCM, UF de origem, UF de destino e data devolve:
    - CFOP interno ou interestadual;
    - CEST, cBenef e IPI;
    - ICMS, MVA e FCP do par de UFs.
  - Pendências lista os produtos sem NCM ou sem classificação vigente.

## Para as outras lanes

- **Lane C (compras):** chamar `cadastros.mestres.fornecedor_apto(db, fornecedor)` ao emitir cotação e OC.
- **Lane D (vendas):** passar `condicao_id=mov.condicao_pagamento_id` em `financeiro.analisar_credito` dentro de
  `movimentos.service._verificar_credito`, para que o limite por condição valha no pedido.
