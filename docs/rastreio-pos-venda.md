# Rastreio do pedido e pós-venda

Módulo `backend/app/modules/rastreio` (claude-2, 11/12/2026). Pertence ao módulo de negócio **Comercial**: desligado na filial, as reações não rodam e as gravações são recusadas.

## O que o cliente vê no portal

O menu ganha "Acompanhar pedido", "Avisos" e "Garantias".

Cada pedido (formalização) aparece como um rastreio de encomenda, com estas etapas:

1. Compra confirmada
2. Separado no estoque, para itens de pronta entrega
3. Pedido enviado à fábrica
4. Em produção
5. Faturado pela fábrica
6. A caminho de Manaus
7. Chegou em Manaus
8. Entrega agendada
9. Entregue
10. Montagem ou instalação agendada, quando a marca prevê
11. Montagem ou instalação concluída
12. Tudo pronto

O que o cliente faz em cada pedido:

- vê a data prometida e responde quando a data muda (ciente, concordo ou discordo);
- aprova a proposta na fase de assinatura;
- confirma quem recebe a equipe, ou diz a data e o período que prefere para a entrega ou a montagem;
- relata um problema por item, com o motivo e até 6 fotos, e o chamado vai para o setor certo;
- responde a pesquisa de 0 a 10 depois da entrega ou da montagem. Nota até 6 vira chamado.

Também vê os documentos do pedido: contrato, notas (DANFE) e parcelas, com 2ª via e Pix.

O cliente nunca vê custo, margem ou comissão. Vê só as vendas dele, na empresa do portal em que entrou.

**Loja virtual:** catálogo, carrinho e pagamento ligam e desligam por empresa, em Configuração do rastreio. Desligada, ela some do menu e o servidor recusa as rotas.

## De onde vem cada etapa (nada é digitado de novo)

| Etapa | Fonte |
|---|---|
| Pedido à fábrica | pedido de compra da venda (OC do Compras), nº do pedido no Focco/fábrica ou pacote `.pct` do Promob |
| Em produção | confirmação da OC pelo fornecedor (Compras), ou status do integrador/planilha |
| Faturado | nota enviada no portal do fornecedor, nota no aviso de embarque, NF-e recebida na distribuição DF-e com o nº do pedido em `xPed`, ou status |
| A caminho | aviso de embarque do fornecedor, contêiner embarcado, ou status |
| Chegou | recebimento aceito da OC, contêiner liberado ou recebido, ou status |
| Entrega e montagem | agenda e execução da formalização |

Quando uma etapa posterior aconteceu e a anterior não foi registrada, a anterior conta como feita, marcada como "deduzida".

## Data prometida

O cliente vê a data por esta ordem de preferência:

1. a última data comunicada pela equipe;
2. a data combinada na venda;
3. o prazo da marca, contado da assinatura ou da liberação.

Prazos padrão das marcas: Artefacto 150 dias, Portobello 75 dias e Bontempo 120 dias, todos corridos. Cada empresa pode configurar os seus.

A data não muda sozinha. Quando a chegada prevista passa da data prometida, o vendedor recebe um alerta e comunica a nova data pelo rastreio da venda.

## Avisos ao cliente

Cada etapa nova gera um aviso, que vai por três canais:

- **Portal:** sempre.
- **E-mail:** quando o servidor de e-mail está configurado (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `URL_PUBLICA`).
- **WhatsApp:** a equipe abre o link `wa.me` com o texto pronto e marca como enviado. Não tem custo e não precisa da API paga da Meta.

O que já tinha acontecido antes do rastreio entra no histórico sem disparar aviso. A rotina `rastreio_pedidos` sincroniza as vendas em andamento e manda os e-mails. As reações a recebimento, embarque, nova previsão, contêiner e venda concluída atualizam na hora.

## Pós-venda

A reclamação do portal abre o chamado de Serviços já preenchido:

- venda, item, motivo e a nota da venda;
- prioridade pelo motivo;
- o SLA de Serviços.

Depois disso:

- a garantia é conferida (do serviço ou a legal de 90 dias);
- a formalização recebe a pendência do setor;
- o responsável configurado para o setor é avisado.

**Setor de cada reclamação:** avaria no transporte vai para a Logística, montagem ou instalação vai para a Montagem, e o resto vai para o Pós-venda.

**A fila do pós-venda** junta as reclamações com as ocorrências registradas na entrega, as assistências e as preferências de agenda do cliente.

**Reclamação à fábrica:** a fábrica e o pedido saem da venda. O e-mail à fábrica é opcional. A equipe registra o protocolo e a resposta.

**O que o cliente vê no chamado:** a anotação interna da equipe (tipo `INTERACAO`) deixou de aparecer. Ele vê as próprias mensagens, as respostas da equipe (`RESPOSTA`) e as mudanças de situação.

## Integração: status do pedido vindo de fora

As marcas não publicam API de pedido para a loja:

- **Bontempo e planejados:** o Supplier Portal do Promob tem API com token, usada pela fábrica e pelo Focco Lojas.
- **Portobello:** o Linx Microvix tem webservice com chave liberada pelo consultor Linx.
- **Artefacto:** não há documentação pública.

Por isso o ERP recebe o status de um jeito só, que serve para qualquer marca.

```
POST /api/rastreio/integracao/status
X-Token-Rastreio: rst_…            (gerado em Configuração do rastreio; vale por empresa)
[
  {"pedido": "AV-7781", "situacao": "Em produção", "data": "2026-12-10", "previsao": "2027-02-20", "sistema": "FOCCO"},
  {"pedido": "123456", "situacao": "Faturado"}
]
```

**Situações aceitas** (o texto original fica guardado):

- pedido;
- em produção ou confirmado;
- faturado;
- embarcado ou em trânsito;
- chegou ou recebido.

**Resposta:** `{"recebidos", "sem_venda", "erros"}`.

O mesmo vale para a planilha (xlsx, xls ou csv) com as colunas `pedido`, `situação`, `data` e `previsão`, importada em Configuração do rastreio. O status de um pedido ainda sem venda ligada fica guardado e passa a valer quando o pedido for ligado.

## Pacote do Promob (.pct)

Na venda, a opção "Importar pacote do Promob" lê a listagem (XML `LISTING`). O leitor usa defusedxml e lê o zip em memória, com limites.

O que ele guarda:

- o nº do pedido à fábrica, que fica ligado à venda;
- o ambiente;
- os totais;
- os módulos.

Com o pedido ligado, a NF-e da fábrica e os status desse pedido passam a mover o rastreio.

## Permissões

- `CML_RASTREIO`: consultar, comunicar e importar.
- `CML_RASTREIO_CONFIG`: consultar e alterar.
- `SRV_POSVENDA`: consultar, atender e encaminhar.
