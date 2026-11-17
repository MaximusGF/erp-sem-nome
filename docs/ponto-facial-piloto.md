# Ponto facial — auditoria e piloto (Fase 1)

Origem: proposta "Projeto de controle de ponto eletrônico facial integrado ao ERP" (arquivo `novo-modulo`).
Situação: **piloto local**, desligado por padrão (`PONTO_FACIAL_ATIVO=false`). Não substitui o relógio oficial.

## 1. Auditoria: proposta × ERP

| Item da proposta | Já existia no ERP | Feito no piloto | Falta (decisão ou contratação) |
|---|---|---|---|
| Marcações, espelho, ajustes, apuração, banco de horas | Sim — `/api/folha/ponto/*` (21 rotas), `rh_marcacoes`, `rh_apuracoes_ponto`, `rh_banco_horas` | — | — |
| Escalas e jornadas | Sim — `/api/folha/escalas`, propostas de escala | — | — |
| Justificativas e correção (original imutável) | Sim — `rh_justificativas_ponto`, ajustes com aprovação | — | — |
| Portal do colaborador | Sim — Meu espaço › Minha jornada e ponto | Tela "Bater ponto com o rosto" | — |
| Cadastro de relógios (REP) | Sim — `rh_registradores_ponto` (REP-C, REP-P, REP-A, SIMULADO) | Reaproveitado | Conector real do equipamento |
| Marcação online com NSR e comprovante | Sim — canal SIMULADO (`rh_ponto_tentativas`, hora do registrador) | A marcação facial aprovada entra por esse canal | REP-P homologado |
| Leitura de AFD | Sim — importação `MARCACOES_PONTO` | — | — |
| **Cadastro facial** | Não | Sim — só o vetor do rosto, cifrado; termo LGPD aceito | RIPD e base legal pelo jurídico |
| **Conferência 1:1** | Não | Sim — distância até o rosto cadastrado, limite 0,50 (`PONTO_FACIAL_LIMIAR`) | Calibrar com uso real |
| **Prova de vida** | Não | Movimentos sorteados pelo servidor (esquerda/direita), desafio de uso único (2 min), rosto virado conferido contra o de frente | Prova de vida certificada (equipamento ou serviço) |
| Trilha de auditoria | Parcial | Toda tentativa (aprovada ou não) com miniatura para o RH; bloqueio de 15 min após 5 recusas | — |
| Recadastro controlado | Não | Só com liberação do RH; titular pode excluir (LGPD) | — |
| Geração de AFD/AEJ (layouts de 31/07/2026) | Não (só leitura) | — | Fase REP-P |
| Comprovante PDF com assinatura ICP-Brasil | Não | — | Certificado ICP-Brasil |
| Registro no INPI e atestado técnico | Não | — | Diretoria/jurídico |
| Equipamentos faciais (Control iD, Henry, Intelbras, Topdata) | Não | — | Fase 2 |

## 2. Como funciona o piloto

1. O colaborador (usuário vinculado a um funcionário) aceita o termo e cadastra o rosto: olha de frente, vira para os
   lados na ordem pedida, volta de frente. São enviados 5 vetores de frente + 1 por movimento + uma miniatura.
2. Para bater o ponto, repete com 3 vetores. O servidor confere desafio, ordem e intensidade dos movimentos, coerência
   entre os quadros (mesma pessoa de frente e virada), reenvio do mesmo vetor e distância até o cadastro.
3. Aprovado, registra pelo canal do REP (`folha.v10_ponto.registrar_marcacao`): hora e NSR do registrador.

Reconhecimento no navegador: face-api 1.7.15 (MIT), detector SSD MobileNet, 68 pontos e vetor de 128 números; os modelos
(14 MB) ficam em `frontend/public/ponto-facial` e só carregam nessa tela.

**Limite conhecido:** o vetor é calculado no navegador. Quem dominar o navegador e tiver o vetor de outra pessoa pode
forjar o envio; um vídeo da pessoa virando o rosto na ordem certa também pode passar. Para uso oficial, a conferência vai
para o servidor ou para o equipamento homologado.

## 2.1 Jornada: 4 batidas, almoço por área e reajuste

- **Batidas do dia:** entrada, saída para o almoço, volta do almoço, saída (CLT e estagiário). A tela sugere a próxima;
  repetida vira "batida extra" (a marcação nunca é impedida).
- **Tempo de almoço:** regra por área (departamento) e/ou cargo — ex.: cargo Estagiário 15 min, CLT 60 min. O gestor da
  área propõe, o RH aprova (quem propõe não aprova). Vale a mais específica: área+cargo > cargo > área > geral; sem
  regra, o intervalo da escala vigente ou 60 min. Volta antes do tempo: registrada, avisada e contada como almoço curto.
- **Batida esquecida (+):** o colaborador informa hora e motivo → **gestor da área** (responsável pelo departamento)
  aprova ou recusa com parecer → **RH** defere → ajuste PENDENTE com o sentido certo (a marcação original não muda).
  Sem gestor definido, o pedido vai direto ao RH. Hoje o "+" só aparece em buraco (falta antes de batida já feita).
- **Biometria:** o colaborador não exclui o próprio rosto; pede ao RH (LGPD art. 18), que exclui em Cadastros.
- **Indicadores por área:** batidas, esquecimentos (taxa = pedidos ÷ batidas+pedidos), aprovados/recusados pelo gestor,
  aprovados pelo RH, almoço curto, rosto recusado. Gestor vê os da área em "Ponto da minha área"; RH vê todas.

## 2.2 Tablet da empresa (como o ponto é batido)

- O colaborador **cadastra o rosto no próprio perfil**; o ponto é batido no **tablet da empresa** (bater pelo próprio
  aparelho fica desligado: `PONTO_FACIAL_PESSOAL=false`, padrão).
- O RH autoriza o tablet (RH › Ponto facial › Tablets) e recebe um código, mostrado uma vez; no tablet, abrir `/totem`
  e colar o código. Sem código válido nenhuma rota do tablet responde; tablet desativado para na hora.
- No tablet: tocar em **Bater ponto** → prova de vida → o servidor **identifica** quem é entre os rostos ativos da
  filial (o mais parecido abaixo do limite e com folga de 0,06 para o segundo; sem folga, pede para repetir) →
  registra a próxima batida pelo canal do REP em nome do colaborador → mostra nome, batida, hora e os 4 horários do dia.
- Toque repetido da mesma pessoa em menos de 2 minutos não gera outra batida. Rosto não cadastrado: nada é
  registrado e o RH vê a miniatura em Tentativas.
- **Minha jornada e ponto** mostra as 4 batidas do dia e os comprovantes com a batida e a origem (tablet).

## 3. API (`/api/folha/ponto-facial`)

| Rota | Permissão |
|---|---|
| `GET /meu`, `POST /desafios`, `POST /cadastro`, `POST /marcar`, `POST /meu/pedir-exclusao` | RH_PORTAL |
| `GET /minha-area`, `GET /regras`, `POST /regras` (gestor da área ou RH), `GET /opcoes` | RH_PORTAL |
| `GET /biometrias`, `GET /tentativas`, `GET /tentativas/{id}/foto`, `GET /indicadores` | RH_PONTO consultar |
| `POST /biometrias/{id}/revogar`, `POST /regras/{id}/decidir` | RH_PONTO aprovar |
| `GET/POST /api/folha/ponto/minha-area/justificativas[/{id}/decidir]` | gestor da área (RH_PORTAL) |
| `GET /totem/estado`, `POST /totem/desafio`, `POST /totem/marcar` | só o código do tablet (`X-Totem-Token`) |
| `GET /totens` · `POST /totens`, `POST /totens/{id}/desativar` | RH_PONTO consultar · aprovar |

Tabelas: `rh_biometrias_faciais`, `rh_ponto_facial_desafios`, `rh_ponto_facial_tentativas` (fora da consulta SQL),
`rh_ponto_regras_intervalo`, `rh_ponto_totens` (só o hash do código); colunas novas em `rh_justificativas_ponto` (tipo_batida, gestor_id, gestor_parecer,
gestor_decidido_em) — aditivas, aplicadas pelo `sincronizar_esquema` na subida.

## 4. Teste local

- Backend com `PONTO_FACIAL_ATIVO=true` e `ENCRYPTION_KEY` definida; registrador SIMULADO na filial.
- Usuário **não administrador** vinculado a um funcionário (o ERP recusa vincular administrador).
- Computador: `http://localhost:5180`. Celular: a câmera só abre em HTTPS — usar um Vite com certificado local
  (`https://<ip-do-computador>:5181`) e aceitar o aviso de certificado.
