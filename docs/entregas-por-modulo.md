# Entregas por módulo

Desde 07/12/2026, cada setor do ERP tem a sua área de entregas: recebe pedidos, faz a triagem, aprova, executa e entrega. Quem pediu confirma se resolveu. O fluxo é o mesmo em todos os setores; o que muda de um para outro são os tipos de pedido, os prazos, os campos e o checklist.

- O setor de Dados e Sistemas continua com o fluxo próprio e mais completo, descrito em [engenharia-sistemas.md](engenharia-sistemas.md).
- Backend: `backend/app/modules/entregas/`. As particularidades de cada setor estão em `modulos.py`.
- Frontend: `frontend/src/pages/entregas.tsx`.
- Testes: `backend/tests/test_entregas.py`.

## Fluxo comum

```
Colaborador pede (Meu espaço → Pedir a um setor, ou Portal de serviços → Pedir a um setor)
   │  o tipo passa pelo gestor imediato? ─► gestor imediato aprova ou recusa (cadastro de gestor imediato do RH)
   ▼
Triagem do setor: assumir → aprovar | pedir informações | não aprovar | é igual a outro | é de outro setor (encaminha)
   │  o tipo precisa do gestor do setor? ─► a triagem recomenda; o gestor do setor aprova ou não
   ▼
Quadro: na fila → em andamento ⇄ aguardando quem pediu (o prazo pausa) → entregue
   │  só entrega com o checklist do tipo completo e a descrição do que foi feito
   ▼
Quem pediu confirma: aceita com nota de 1 a 5, ou reabre dizendo o que falta
   (sem resposta em N dias, o pedido é concluído automaticamente)
```

Regras gerais:

- A prioridade sai do impacto × urgência: urgente, alta, média ou baixa.
- O prazo de 1ª resposta e o de solução vêm do tipo. O prazo pausa enquanto o setor espera quem pediu.
- Cada setor tem um limite de pedidos em andamento ao mesmo tempo. Só pedido urgente passa à frente.
- Quem pediu não aprova o próprio pedido. Comentário marcado como "interno" só o setor vê.
- A rotina `entregas_prazos` do agendador avisa prazos em risco ou vencidos e faz o aceite automático.

## Particularidades de cada setor (tipos padrão)

| Setor | Tipos de pedido |
|---|---|
| Comercial e vendas | condição comercial especial (gestor imediato + gestor do setor) · material de vendas · cadastro de cliente · acompanhamento de pedido |
| Serviços e contratos | visita técnica/montagem · parecer jurídico · contrato ou aditivo · garantia |
| Compras | requisição de compra (3 cotações, alçada, pedido emitido) · cotação · cadastro de fornecedor · acompanhar entrega |
| Estoque e logística | transferência · entrega ou coleta especial · ajuste de inventário · separação ou reserva |
| Produção e qualidade | produção sob medida · não conformidade · manutenção de equipamento |
| Projetos e obras | projeto de ambiente · visita ou medição de obra · ajuste de projeto |
| Marketing, showroom e inovação | peça de marketing · evento no showroom · campanha · ideia de melhoria |
| Financeiro | pagamento (documento fiscal, alçada, comprovante) · reembolso · adiantamento · negociação de cobrança · consulta |
| Contabilidade | lançamento ou ajuste · relatório gerencial · patrimônio |
| Fiscal | emissão ou correção de nota · cancelamento de nota (prazo de 8 h) · cadastro fiscal de produto · consulta tributária |
| Pessoas (RH) | férias · declaração ou documento · ajuste de ponto · abertura de vaga · treinamento |
| Análise e BI | relatório ou painel · extração de dados (checa LGPD) · ajuste de indicador |

Cada tipo tem campos próprios, como valor, vencimento, cliente ou data, além do checklist, dos prazos e da indicação de quem aprova. O gestor do setor muda tudo isso na tela de configuração.

## Telas e permissões

Cada setor usa quatro recursos com o prefixo do módulo. Por isso, desligar o módulo na filial também esconde as entregas dele.

| Recurso | Quem | Telas |
|---|---|---|
| `{P}_ENTREGAS` | Todo colaborador, sem perfil | `/entregas` (pedir e acompanhar) e o detalhe do pedido |
| `{P}_ENT_ATENDER` | Atendente do setor | Triagem e quadro, pedidos recebidos, painel |
| `{P}_ENT_APROVAR` | Gestor do setor | Aprovações do gestor do setor |
| `{P}_ENT_CONFIG` | Gestor do setor | Configuração: limite de pedidos em andamento, aceite automático, orientação, tipos, campos e checklists |

O prefixo `{P}` de cada setor é:

| Setor | Prefixo |
|---|---|
| Comercial e vendas | CML |
| Serviços e contratos | SRV |
| Compras | CMP |
| Estoque e logística | EST |
| Produção e qualidade | PRD |
| Projetos e obras | PRJ |
| Marketing, showroom e inovação | EXP |
| Financeiro | FIN |
| Contabilidade | CTB |
| Fiscal | FIS |
| Pessoas (RH) | RH |
| Análise e BI | BI |

Cada setor ganha dois perfis prontos: `ENT_{P}_ATEND` (atendente) e `ENT_{P}_GESTOR` (aprova e configura). O administrador principal dá e tira esses perfis em Segurança → Perfis; a mudança vale na hora. Na área de cada módulo, o menu mostra "Entregas do setor" só para quem é do setor. Os demais colaboradores pedem pela central.

## Módulo desligado na filial

O que acontece quando o módulo do setor está desligado:

- **Catálogo:** o setor some do catálogo. Com "Todas as filiais" selecionado, ele só aparece se alguma filial da empresa usar o módulo.
- **Pedido novo:** a abertura é recusada com a orientação de ligar o módulo em Sistema › Módulos em uso.
- **Encaminhamento:** a triagem de outro setor também não consegue encaminhar para ele.
- **Pedidos que já existiam:** continuam consultáveis. Quem pediu ainda responde, aceita ou cancela. O setor não avança mais esses pedidos, porque módulo desligado permite consultar e não permite gravar, a mesma regra do resto do ERP. Para terminá-los, religue o módulo.
- **Vários módulos desligados:** os setores são independentes. Desligar mais de um apenas tira cada um deles; os outros seguem iguais.

## Próximas etapas

- **Integração com o que cada setor já tem.** Por exemplo:
  - requisição de compra aprovada vira requisição no módulo de Compras;
  - pagamento vira título a pagar;
  - férias vão para a programação do RH.
- **Serviços antigos do Portal de serviços.** Os serviços já cadastrados no catálogo antigo continuam lá. O portal passou a mostrar, primeiro, a área "Pedir a um setor".
