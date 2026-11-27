# Engenharia Bontempo — contratos, vistorias, medições e passagem de pasta

Módulo do ERP que substitui o sistema em Google Apps Script (versão 2.1.15) de engenharia de projetos Bontempo. As
regras seguem a análise funcional daquele sistema. O que a análise apontou como frágil foi corrigido aqui:
- banco relacional em vez de planilhas e JSON;
- transação única;
- controle de versão em cada gravação;
- arquivos guardados com hash SHA-256.

Menu: **Projetos e obras → Engenharia Bontempo**. API: `/api/engenharia/*`. Código: `backend/app/modules/engenharia`,
`frontend/src/pages/engenharia*.tsx`.

## Fluxo

1. **Cadastro comercial do contrato**: cliente (do cadastro de clientes), número do contrato (único quando informado),
   número de cadastro gerado (`ENG-AAAA-00001`), tipo de venda, ambientes contratados (0 a 200), consultor,
   projetista, especificador, "Em obra?" (obrigatório), endereço, responsável e contato da obra, reaproveitamento,
   fechamento com outras lojas, espessura da bancada e observação.
2. **Documentação e ambientes**: sete categorias de documento; ambientes com valor, previsão, checklist comercial
   (muda com "Em obra?"), eletrodomésticos e reaproveitamento.
3. **Solicitação**: vistoria (opcional) ou medição direta, com ambientes, data e horário. Ela pode ser de três tipos:
   - **completa**: todos os ambientes pendentes daquela etapa;
   - **parcial**: só parte deles;
   - **pendentes**: os que sobraram de uma visita concluída.
4. **Exceções**: parcial, fora dos dias regulares ou com antecedência menor que a mínima. A gerência decide antes;
   a justificativa precisa ter pelo menos 10 caracteres.
5. **Conferência e agenda**: o líder confirma data, horário, natureza e conferente; pode converter vistoria em medição.
6. **Execução**: checklist técnico, medidas em mm, arquivo de medidas, fotos, vídeos, acesso ao imóvel e pendências.
7. **Resultado por ambiente**:

   | Resultado | Efeito |
   |---|---|
   | Conforme (vistoria) | Libera o ambiente para a medição |
   | Conforme (medição) | Aprova tecnicamente o ambiente |
   | Não conforme | Volta para revisão comercial |
   | Pendente impeditivo | Exige nova medição |
   | Não realizado | Fica para novo agendamento |

8. **Liberação das etapas**: automática quando todos os ambientes são aprovados. Antes disso, só por liberação
   antecipada decidida pela gerência.
9. **Passagem de pasta**: integral (tudo aprovado e documentação completa) ou em lotes (passagem parcial aprovada
   pela gerência).

O fluxo anda em três ritmos ao mesmo tempo: o do contrato, o de cada solicitação e o de cada ambiente.

## Perfis

Os cinco perfis já vêm criados no sistema **ENGENHARIA** (Segurança → Usuários e acessos → sistema Engenharia):

| Perfil | Pode |
|---|---|
| `ENG_MASTER` | Tudo, inclusive configurações da agenda e auditoria completa |
| `ENG_GERENTE` | Tudo menos configurações e auditoria: exceções, liberações, lotes, desvios, usuários subordinados |
| `ENG_LIDER` | Ver todos os contratos, validar documentos, confirmar e remarcar visitas, executar, tratar alterações |
| `ENG_CONSULTOR` | Os **próprios** contratos: cadastro, documentos, ambientes, solicitações, liberação e passagem |
| `ENG_CONFERENTE` | Ver contratos, executar as visitas designadas a ele e registrar alterações |

O administrador do ERP conta como MASTER. Aprovação técnica (feita pelo conferente) e autorização gerencial (feita
pela gerência) são decisões diferentes.

## Regras de agenda (configuráveis pelo MASTER)

| Parâmetro | Padrão |
|---|---|
| Dias regulares | Segunda, terça e quarta |
| Antecedência mínima | 3 dias úteis (calendário corporativo: fins de semana e feriados) |
| Capacidade de medição | 2 por conferente por dia |
| Capacidade de vistoria | 2 por conferente por dia |
| Documentos exigidos para pedir visita | Contrato assinado, caderno de vendas, folhas de medição |

Ao confirmar ou remarcar, o sistema confere:
- que a data não está no passado;
- que o conferente está ativo;
- a capacidade do conferente e a capacidade da equipe (capacidade × conferentes ativos);
- que o conferente não tem outra visita no mesmo horário.

Se o líder propuser uma data fora dos dias regulares sem autorização, a visita não é confirmada: a data vai para a
gerência. Se a gerência recusar, vale o agendamento anterior.

O reagendamento tem sete categorias e guarda o motivo, a data anterior, a nova data, quem fez e quantas remarcações
houve.

## Regras que valem a pena saber

- **Checklist comercial**: "Não" deixa o ambiente não apto. **Em branco não impede**: o checklist é opcional, como no
  sistema anterior.
- **Documentos**: a presença do arquivo libera a visita, mas não é validação. A validação é registrada à parte
  (validar ou rejeitar com motivo). Documento validado não é excluído. A espessura da bancada substitui o anexo de
  bancadas no cálculo de completude.
- **Limites de arquivo**:
  - documento comum: 15 MB;
  - vídeo: 30 MB;
  - até 5 arquivos por categoria de documento;
  - até 5 vídeos por ambiente;
  - até 30 linhas de medida por item, com título de até 80 caracteres e valor em mm.
- **Ambiente protegido** (com visita ativa, vistoria ou medição aprovada, ou já passado): só valor, previsão e
  observação mudam. Ambiente com histórico técnico não é apagado.
- **Para finalizar uma execução**:
  - requisito técnico marcado "Não" exige motivo e foto;
  - a medição exige arquivo de medidas, ao menos uma foto e o acesso ao imóvel (tipo e pavimento);
  - "não realizado" exige motivo com pelo menos 5 caracteres;
  - registro finalizado não se reedita.
- **Solicitação concluída ≠ ambientes aprovados**: ela conclui quando todos os ambientes da visita têm desfecho.
- **Liberação antecipada**: cria um pedido LIB e um desvio DSV. Aprovada, libera as próximas etapas e gera uma
  solicitação de medição para os ambientes restantes que já estão aptos. Não aprova os pendentes.
- **Passagem parcial**:
  - só ambientes aprovados e ainda não passados;
  - um lote ativo por vez;
  - nunca repete um ambiente;
  - cada lote cria o seu desvio;
  - a pasta fica PARCIAL até tudo passar com a documentação completa.
- **Reabertura**: refaz a medição, ou a vistoria e a medição. Exige justificativa de pelo menos 10 caracteres e guarda
  a aprovação anterior. Não reabre ambiente já passado ou em passagem ativa.
- **Alterações de projeto**:
  - só depois da liberação das etapas e em ambiente aprovado;
  - versão R0 → R1 → R2;
  - seis categorias, cada uma atribuída a um responsável (cliente, medição, projetista, obra, comercial, outro);
  - situações: Registrada → Em análise → Aplicada ou Descartada.
- **Desvios**:
  - antecipação exige prazo especial anterior ao normal;
  - se ultrapassar a fila, exceder a capacidade ou cair fora do calendário, o gerente confirma que avaliou o impacto;
  - um desvio aberto autoriza visita fora do calendário ou com antecedência curta;
  - ao concluir, o sistema registra se o prazo especial foi cumprido.
- **Conversas por contrato**: menções com @email, inclusão explícita de participantes, saída com motivo
  obrigatório, até 2.000 caracteres por mensagem e as últimas 200 mensagens.
- **Concorrência**: toda gravação confere a versão lida pela tela. Se outra pessoa gravou antes, a gravação é recusada
  com 409 e a tela pede para recarregar.

## Indicadores

São sete painéis:
- contratos e documentos;
- ambientes;
- produtividade dos conferentes (com o valor associado);
- projetistas;
- alterações;
- agenda;
- desvios.

Filtros: 30 dias, 90 dias, 12 meses, todo o histórico ou intervalo personalizado; consultor, projetista, conferente;
busca por contrato ou cliente.

## Relatório

Contrato → **Relatório A4**: identificação, responsáveis, obra, ambientes e cada visita, com checklist, medidas,
acesso e a lista de evidências. O botão imprime ou salva em PDF.

## O que não faz parte (igual ao sistema anterior)

- Detalhamento CAD versionado.
- Fabricação.
- Montagem.
- Integração com o Focco/TOTVS.

Para isso, ficam os próximos cortes da v5/v6: revisão técnica com hash e liberação ao fornecedor.


## Briefing, desenvolvimento técnico, revisões e aceite (v6 IJPX-006; telas 16-02, 16-05, 16-06, 16-11)

| Etapa | Regra |
|---|---|
| Briefing | Versionado por contrato (estilo, moradores e rotina, necessidades, restrições, orçamento de referência, prazo, envolvidos com ao menos um decisor). Aprovado com evidência do cliente, não muda: nova versão substitui a anterior, que fica no histórico. |
| Início do desenho | Só com a medição do ambiente aprovada e o briefing aprovado. Um desenvolvimento por ambiente; nasce a revisão R0. |
| Revisão | Documento técnico (até 30 MB, com SHA-256) e itens com material, acabamento e medidas em mm. Submetida, congela: documento e itens não mudam mais. |
| Conferência | Quem desenhou não confere. Apontamentos com item, gravidade (crítica, maior, menor) e localização. Devolver exige apontamento aberto. |
| Correção | Revisão N+1 vinculada à anterior, com os itens copiados e a tela de diferenças (itens incluídos, removidos e campos alterados; documento mudou ou não). Só se submete depois de tratar cada apontamento da revisão anterior; apontamento crítico não é aceito com ressalva. |
| Aprovação | Presa ao hash: o revisor confirma o SHA-256 do documento que conferiu; hash diferente recebe 409. Apontamento crítico aberto ou pendência crítica bloqueiam. Publica `technical_deliverable_approved`. |
| Liberação | Gerência. Confere de novo o hash aprovado e as pendências críticas. Publica `technical_revision_released` (destinos Focco, Compras e Logística) uma única vez. |
| Aceite do cliente | Separado do aceite técnico: registrado na revisão exata entregue (outra revisão recebe 409), com nome, evidência e ressalvas. Recusa volta para revisão requerida. Publica `technical_deliverable_accepted`. |
| Mudança depois do aceite | Abre a revisão seguinte; a aprovada/aceita fica no histórico e vira "superada" quando a nova for aprovada. |

Permissões: `ENG_BRIEFING` (consultar, alterar, aprovar) e `ENG_TECNICO` (consultar, desenvolver, conferir, liberar,
aceite). Padrão: consultor registra briefing, desenha e registra o aceite do cliente; líder e conferente conferem;
gerente faz tudo e libera. Perfis já existentes recebem os recursos novos sem perder nada.

## Projetos — complementos do domínio 16

| Tela | Regra |
|---|---|
| 16-07 Linha de base | Fotografia imutável do cronograma (datas, custo e esforço de cada atividade), numerada, com motivo. A comparação mostra desvio de início e fim em dias, atividades novas, removidas e canceladas. |
| 16-08 Entregável | Arquivos com versão e SHA-256; congelam quando a entrega é aceita. |
| 16-11 Aceite | Com arquivo, o aceite técnico aprovado da **última versão** (por quem não é o responsável pela entrega, confirmando o hash) é exigido antes do aceite do cliente. Permissão `PRJ_ACEITE_TECNICO`. |
| 16-10 Mudança após aceite | Mudança aprovada gera nova revisão da entrega aceita (versão seguinte, em rascunho); a aceita fica no histórico; a mesma mudança não gera duas revisões. |
| 16-01 Projeto 360 | Vários contratos (um principal; aditivos, fornecimento, subcontrato) e várias empresas com papel e vigência. |

## V10 — pacote B

- **Contrato a partir do dossiê** (AUT-031 / V10-PROJ-01): formalização liberada abre o contrato de engenharia (cliente,
  arquiteto, endereço, ambientes copiados do comercial), sem duplicar; `POST /api/engenharia/contratos/do-dossie` é a ação
  manual e recusa segundo contrato do mesmo dossiê (`engenharia/formalizacao_v10.py`, `engenharia/reacoes.py`).
- ECO publicada gera nova versão (rascunho) da ficha técnica e lista as OPs abertas na versão anterior (F08).
- Teste: `test_v10_B_engenharia_do_dossie.py`.

## V10 — pacote B2 (janelas, medição offline e impacto de revisão)

**Para o usuário**
- **Janelas livres (AUT-032).** Ao solicitar vistoria ou medição, a tela mostra as próximas vagas (data, hora e conferente)
  nos dias regulares, já respeitando antecedência, capacidade e conflitos; um toque preenche data e hora. Data fora
  do padrão continua possível, mas exige justificativa e vai à gerência.
- **Medição sem sinal (AUT-033).** Em "Minhas visitas", cada ambiente tem "Medidas por parede ou vão": a medida é guardada
  no aparelho (IndexedDB) e enviada sozinha quando volta a rede; reenviar não duplica. Se a execução mudou no servidor
  enquanto o aparelho estava sem sinal, aparece "em conflito": revise e reenvie com a versão atual. Foto pode ser ligada à
  medida (`medida_chave`). O app precisa estar aberto na visita antes de perder o sinal (ainda não há cache do app inteiro).
- **Impacto da nova revisão (AUT-034).** Ao abrir nova revisão depois da liberação/aceite (mudança técnica), o sistema
  lista as OPs abertas, OCs não encerradas e reservas ligadas aos produtos do cliente/formalização, abre pendência
  PRODUCAO e COMPRAS na formalização e avisa o consultor. A revisão anterior permanece intacta. A tela de diferenças
  mostra o impacto.

**Para quem desenvolve**
- `engenharia/visitas.py::janelas_livres` → `GET /engenharia/contratos/{id}/janelas?etapa&dias`.
- `engenharia/offline.py` → `POST /engenharia/solicitacoes/{id}/ambientes/{amb}/sincronizar` (idempotente por
  `chave_envio` em `eng_envios_offline`; medida por `chave`; 409 se `versao_base` diferente). Colunas novas:
  `eng_medidas.chave/parede`, `eng_execucao_arquivos.medida_chave`. Cliente: `frontend/src/offline_visitas.ts`.
- `engenharia/impacto.py::analisar/propagar` (só leitura em produção/compras; escreve só a pendência na formalização) →
  `GET /engenharia/desenvolvimentos/{id}/impacto`.
- Testes: `backend/tests/test_v10_B2_engenharia.py`.

### Visita sem sinal (AUT-033, service worker)
Para o usuário: depois de abrir a visita uma vez com rede, o aplicativo da visita (`/engenharia/visitas/<id>`) abre mesmo sem sinal. Uma faixa no topo mostra "Sem sinal", "Sincronizando" ou "Sincronizado", com o número de medidas ainda no aparelho. As medidas continuam sendo guardadas na fila local e enviadas sozinhas, sem duplicar, quando a rede volta; conflito de versão continua pedindo revisão.
Para o dev: `frontend/public/sw-visitas.js` (escopo `/engenharia/visitas/`, cabeçalho `Service-Worker-Allowed` no nginx e no vite) guarda só index.html e `/assets/` em `erp-visitas-shell-<VERSAO>` e apaga as versões antigas ao ativar; nunca toca `/api/` nem escrita. Os dados da visita e o `/auth/me` ficam em instantâneo no localStorage (`erp_offline:*`), preso ao token e apagado em `sair()`. Registro e indicador em `frontend/src/offline_sw.ts`. Teste: `node --test tests/offline_visitas.test.mjs` em `frontend/`.
