# V7 — Engenharia operacional: o que existe, o que falta e o que fazer primeiro

Fases 0 e 1 do PROMPT_INTEGRAR_SEM_REFAZER, feitas só com leitura do código (nada em produção mudou).

| Arquivo | O que tem |
|---|---|
| [inventario/telas.csv](inventario/telas.csv) | 517 telas do menu: rota, área, submódulo, permissão e componente |
| [inventario/apis.csv](inventario/apis.csv) | 3.115 rotas de API com arquivo:linha e permissão exigida |
| [inventario/tabelas.csv](inventario/tabelas.csv) | 889 tabelas com classe, arquivo e colunas |
| [inventario/recursos.csv](inventario/recursos.csv) | 387 recursos de permissão com ações |
| [inventario/rotinas.csv](inventario/rotinas.csv) | 20 rotinas agendadas |
| [inventario/testes.csv](inventario/testes.csv) | 101 arquivos de teste |
| [MATRIZ_152_PREENCHIDA.csv](MATRIZ_152_PREENCHIDA.csv) | as 152 capacidades com situação real, tela, API, tabela, evidência, lacuna e decisão |

Gerados por `backend/tools/inventario_v7.py` e `backend/tools/matriz_v7.py` (rodam de novo a qualquer momento).

## 1. Resultado da comparação

| Situação | Quantas | Leitura |
|---|---|---|
| Existente completo | 80 | o fluxo de ponta a ponta já existe no web, com regra, segregação e teste |
| Existente parcial | 56 | o fluxo existe; **35 delas** só não têm o canal pedido (app, coletor, tablet, QR, quiosque, portal) |
| Não encontrado | 16 | ver seção 3 |

Das 38 P0: 17 completas, 19 parciais, 2 não encontradas.

**A conclusão principal:** o ERP já faz quase tudo o que a V7 descreve **no escritório**. O que falta é levar o
trabalho para onde ele acontece — o armazém, a obra, a casa do cliente, o chão de fábrica, a loja — com um aparelho
na mão, funcionando sem internet e sem redigitação. É isso que a V7 pede de verdade, e é por aí que se deve começar.

## 2. Onde eu discordo do pedido

1. **"Fazer tudo" de uma vez não é bom negócio.** 152 capacidades com app offline, testes em vários
   navegadores e aparelhos, concorrência e queda de rede são meses de trabalho. Feito em lote, sai raso. O próprio
   prompt pede ondas; a Onda 1 abaixo resolve os canais que mais tiram retrabalho.
2. **Ponto eletrônico legal não é só uma tela.** Marcação com valor legal exige REP-P (programa registrado no INPI,
   com atestado técnico e termo de responsabilidade do fabricante, Portaria MTE 671/2021) ou relógio REP-C/REP-A
   homologado. Desenvolver nosso REP-P é possível, mas a empresa assume a responsabilidade legal do software.
   O ERP já importa o AFD do relógio e trata o ponto; o caminho mais seguro é integrar um REP-P de mercado.
3. **SaaS (29-xx) é outro produto.** Hoje o ERP é de um grupo com várias empresas (coligadas). Vender como SaaS
   exige uma camada de "contratante" acima das coligadas, banco/ esquema da plataforma separado e cobrança por PSP.
   Só vale se a intenção for vender o sistema para outras empresas.
4. **IA (38-xx) e OCR (24-04) dependem de contrato com provedor**, custo por uso e governança. Pela própria V7, a IA
   só sugere. Recomendo depois da Onda 2.
5. **Nada que fale com o mundo externo funciona sem contrato:** WhatsApp Business API (provedor oficial Meta),
   PSP de cobrança, APIs de transportadora para ETA real, Pluggy (Open Finance), SEFAZ em produção.
6. **Hardware** precisa ser comprado e testado: coletor Android com leitor (Zebra/Honeywell/Urovo), tablets para
   showroom e chão de fábrica, impressora de etiquetas, celulares dos técnicos e medidores.

## 3. As 16 não encontradas e a decisão

| OPS | Capacidade | Decisão |
|---|---|---|
| 05-02 | Diagnóstico remoto guiado | Onda 3 (roteiro versionado em cima da triagem) |
| 07-03 | Janela de entrega (doca) | Onda 2, junto com ASN |
| 21-04 | Clima e gestão de pessoas | Onda 3 (anonimização por limiar mínimo de respostas) |
| 23-02 | Permissão de trabalho | Onda 2 (depende de treinamentos/NR já existentes) |
| 24-03 | Procedimento no posto por QR | Onda 2 (QR → versão vigente da biblioteca) |
| 24-04 | OCR | depende de provedor; Onda 4 |
| 29-01/02/03 | SaaS: trial, cobrança, portal do contratante | só se for vender como SaaS |
| 31-04 | Energia e utilidades | P2, só com sensores e ROI |
| 36-03 | Agendamento de entrega pelo cliente | Onda 2 |
| 37-03/04 | Sala de incidente, reuniões com decisões | Onda 3 |
| 38-01/02/04 | Assistente de IA, conferente documental, propostas | depende de provedor; Onda 4 |

## 4. Web + Android: a arquitetura que eu recomendo

**Um aplicativo de operação, não vários.** Um PWA "IJP Operação" servido pelo próprio ERP (rota `/app`), com telas
de uma ação por vez, botões grandes e leitura de código. Ele é instalado no Android de dois jeitos:

- **Instalação direta** pelo navegador (Chrome → "Instalar app"): grátis, imediato, bom para celulares da equipe.
- **Pacote Android (Capacitor)** para a Play Store ou instalação gerenciada: necessário para coletores industriais
  (leitor por intent do fabricante), câmera em segundo plano, NFC e políticas de MDM.

O mesmo código serve web, tablet e Android. Kotlin nativo para cada função seria caro e duplicaria regra.

**Contrato offline (EX-03 da V7):** cada ação no aparelho vira um comando com `idempotency_key`, `device_id`,
`entity_version`, `occurred_at_device` e hashes das evidências, guardado no IndexedDB. Estados no aparelho:
`LOCAL_PENDENTE → ENVIANDO → ACEITO` ou `PRECISA_REVISAO/RECUSADO`. **Nada aparece como confirmado antes do servidor
aceitar.** O servidor grava o comando uma vez (mesma chave = mesma resposta), confere versão e permissão de novo e
publica o evento no outbox que já existe.

## 5. Ondas

| Onda | Entrega | Capacidades |
|---|---|---|
| **1** | Núcleo offline + app de operação (Android) com 4 fluxos: recebimento cego por scanner, inventário cíclico, app do técnico, medição de ambientes | 08-01, 08-04, 04-01, 04-03, 11-01 |
| 1b | Ponto: integração com REP-P escolhido (ou REP-P próprio, se a empresa decidir assumir) | 01-01, 22-01 |
| **2** | Fornecedor: confirmação por linha + ASN + janela de doca; torre da OC; endereçamento e picking no coletor; QR de procedimento e de patrimônio; permissão de trabalho; inspeções no celular | 06-03, 07-02, 07-03, 08-02, 08-03, 24-03, 31-03, 23-01, 23-02, 31-01, 32-01 |
| **3** | Loja e showroom em tablet (concierge, QR da peça, orçamento no ambiente, pedido de balcão); terminal de produção; portal do cliente por item, aprovação de projeto e agendamento de entrega; clima | 14-xx, 03-01, 10-01, 36-01/02/03, 21-04 |
| 4 | Omnichannel (WhatsApp), IA supervisionada, OCR, OKR | 02-01, 05-01, 13-01, 38-xx, 24-04, 35-01 |

Cada onda segue o contrato da V7: idempotência, versão, permissão no servidor, evento, teste de concorrência,
queda de rede, outro tenant/empresa e papel sem permissão.

## 6. Visual

O app de operação segue o padrão "uma ação por tela": título, contexto mínimo, um botão principal, estado de
sincronização sempre visível, nada de menus laterais. No web, o próximo passo de limpeza visual é aplicar nas
fichas dos demais módulos (componente `FichaDominio`) o padrão já feito na ficha da Expansão.
