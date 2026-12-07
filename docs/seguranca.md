# Segurança e identidades

Arquivos em `backend/app/modules/seguranca`:

| Arquivo | Conteúdo |
|---|---|
| `models.py` | Perfis, permissões, acessos por coligada/sistema, filiais, política de senha, sessões e auditoria (originais) |
| `recursos.py` | Catálogo de recursos e ações (`RECURSOS`); bloco `# lane B — segurança e administração técnica (claude-1)` |
| `service.py` | Contexto, `perm`, `permissoes` (agora soma acessos temporários vigentes), `coligadas_permitidas`, política de senha e modo de manutenção no `get_ctx` |
| `router.py` | Login (MFA, dispositivo, método SSO, manutenção), troca de senha, usuários, acessos (com segregação e histórico), perfis, política, sessões e auditoria |
| `identidades_models.py` | Tabelas `seg_*` desta entrega |
| `governanca.py` | Segregação de funções, concessões permanentes e temporárias, histórico, solicitação, revisão, desligamento, incidentes, credenciais e log imutável |
| `autenticacao.py` | Política de acesso, MFA TOTP, dispositivos e sessões, cliente OIDC (authorization code + PKCE) |
| `totp.py` | HOTP/TOTP (RFC 4226/6238) com `hmac`/`hashlib` e cifragem Fernet com a `ENCRYPTION_KEY` |
| `identidades_router.py` | Rotas das telas ERP-0358 a ERP-0368 e o login por SSO |
| `scim_router.py` | SCIM 2.0 em `/api/scim/v2` |

Telas em `frontend/src/pages/seguranca.tsx` (originais) e `frontend/src/pages/seguranca_identidades.tsx` (novas, mais a
tela genérica `TelaCrud` dirigida por esquema, reaproveitada na administração técnica). A tela de login
(`pages/Login.tsx`) ganhou o campo de código MFA, o cadastro obrigatório do MFA e os botões de SSO; o retorno do
provedor é a página pública `/sso/callback`. Testes em `backend/tests/test_seguranca.py` (originais) e
`backend/tests/test_seguranca_identidades.py`.

## Telas

| Atlas | Tela | Menu (Segurança →) | API | Permissão |
|---|---|---|---|---|
| ERP-0358 | Matriz de segregação de funções | Segregação de funções | `/seguranca/sod/regras` (`ativar`, `inativar`), `/seguranca/sod/excecoes` (`decidir`, `revogar`), `GET /sod/analise`, `GET /sod/simular` | `SEG_SOD` |
| ERP-0359 | Login e SSO | Login e SSO | `/seguranca/sso/provedores` (`ativar`, `inativar`), `/seguranca/sso/vinculos`; públicas `GET /auth/sso/provedores`, `POST /auth/sso/{codigo}/iniciar`, `POST /auth/sso/callback` | `SEG_SSO` |
| ERP-0360 | Dispositivos e sessões | Dispositivos e sessões | `GET /seguranca/sessoes`, `/sessoes/historico`, `/sessoes/{id}/eventos`, `POST /sessoes/{id}/revogar`, `/seguranca/dispositivos` (`confiar`, `bloquear`, `desbloquear`) | `SEG_SESSOES`, `SEG_DISPOSITIVOS` |
| ERP-0361 | Rotação de credenciais técnicas | Credenciais técnicas | `/seguranca/credenciais` (`rotacionar`, `revogar`), `GET /credenciais/chaves-api` (leitura das chaves das integrações) | `SEG_CREDENCIAIS` |
| ERP-0362 | Aprovação de acessos | Aprovação de acessos | `/seguranca/solicitacoes` (`enviar`, `decidir`, `cancelar`) | `SEG_SOLICITACOES` |
| — | Acessos temporários e histórico de concessões | Acessos temporários e concessões | `/seguranca/acessos-temporarios` (`revogar`), `GET /seguranca/historico-concessoes` (`formato=csv`) | `SEG_CONCESSOES` |
| ERP-0363 | Revisão periódica de acesso | Revisão periódica de acesso | `/seguranca/revisoes` (`iniciar`, `itens/{id}/decidir`, `concluir`, `cancelar`) | `SEG_REVISOES` |
| ERP-0364 | Política de senha/MFA | Política de senha e MFA; Meu MFA | `/seguranca/politica`, `/seguranca/politica-acesso`, `/politica-acesso/excecoes`; `/auth/mfa` (`iniciar`, `confirmar`, `desativar`), `POST /usuarios/{id}/mfa/redefinir` | `SEG_POLITICA` |
| ERP-0366 | Logs imutáveis operacionais | Logs imutáveis | `/seguranca/logs-imutaveis`, `POST /logs-imutaveis/selar`, `GET /logs-imutaveis/verificacao` | `SEG_LOGS` |
| ERP-0367 | Gestão de incidentes de segurança | Incidentes de segurança | `/seguranca/incidentes`, `POST /incidentes/{id}/transicao` | `SEG_INCIDENTES` |
| ERP-0368 | Recertificação e desligamento | Recertificação e desligamento | `/seguranca/desligamentos` (`conferir`, `executar`, `cancelar`) | `SEG_DESLIGAMENTOS` |

## Regras

### Segregação de funções (SoD)
- A regra pertence à coligada e lista pares de papéis `RECURSO:acao` (ou `RECURSO:*`), validados contra `RECURSOS`.
- Com a regra **ativa**, o serviço calcula as permissões que o usuário passaria a ter (perfis, supervisor e
  temporários vigentes) e recusa com 422 quando as duas pontas de um par se acumulam. Vale para: acessos do usuário
  (`PUT /usuarios/{id}/acessos`), concessão por solicitação, acesso temporário, membros de grupo via SCIM e perfis que
  sozinhos já acumulam as duas pontas.
- Exceção: só para regra que a admite, com vigência de até 365 dias, aprovada por pessoa diferente do solicitante e do
  beneficiário. A rotina expira exceções vencidas.
- Administrador geral não passa pela matriz (acesso de emergência acompanhado pela revisão periódica). Alterar um perfil
  já atribuído não reavalia os usuários: use a análise de conflitos.

### Concessões
- Acesso temporário: perfil somado às permissões até `fim` (máximo de 90 dias), nunca para si mesmo nem para
  administrador. `permissoes()` e `coligadas_permitidas()` passam a considerar os vigentes.
- Toda concessão, alteração, revogação e expiração (manual, solicitação, temporário, SCIM, revisão, desligamento e SSO)
  grava `seg_historico_concessoes`, exportável em CSV.
- Solicitação: `RASCUNHO → APROVACAO_GESTOR → APROVACAO_SEG → CONCEDIDA` (ou `REPROVADA`/`CANCELADA`). Gestor e segurança
  são pessoas diferentes entre si e do beneficiário; só o aprovador designado decide; reprovação exige justificativa.
  Conflito SoD sem exceção possível bloqueia no envio. Prazo preenchido concede acesso temporário.
- Revisão: a campanha fotografa os acessos do escopo com alertas (conflito SoD, usuário inativo, sem uso há 90 dias).
  Só o gestor revisor (ou o administrador) decide; ninguém revisa o próprio acesso; revogar e manter com alerta exigem
  motivo. A conclusão exige todos decididos e retira os acessos revogados.
- Desligamento: fotografa acessos, temporários, sessões, MFA/vínculos externos, credenciais sob responsabilidade e
  tarefas pendentes; só o conferente designado (outra pessoa) confere; a execução exige data efetiva vencida, não deixa o
  sistema sem administrador e revoga tudo, inativando o usuário. Tarefas de aprovação são informadas para delegação.

### Autenticação
- MFA TOTP (RFC 6238, SHA-1, 30 s, 6 dígitos, janela ±1, sem reaproveitar passo) com segredo cifrado e 8 códigos de
  recuperação de uso único. Política: obrigatório para todos ou só administradores, com dispensa temporária (até 30
  dias, nunca para si). Sem MFA cadastrado, o login devolve `mfa_pendente` e uma sessão `MFA_PENDENTE` que só serve para
  cadastrar o autenticador. O login sem MFA continua idêntico.
- Método `SSO`: login por senha recusado para não administradores. Exige provedor ativo.
- Dispositivo: impressão pelo agente de usuário, IP truncado (LGPD), hash do token na sessão. Dispositivo bloqueado
  derruba as sessões e impede o login; dispositivo confiável (dias da política) dispensa o código MFA.
- SSO OIDC: `state`, `nonce` e `code_verifier` (PKCE S256) guardados por até 10 minutos e de uso único; troca do código
  no token endpoint; `id_token` validado (assinatura RS256 por JWKS ou HS256 pelo client secret, emissor, audiência,
  expiração, nonce); `email_verified` falso recusa; domínios permitidos; mapeamento de claims; provisionamento JIT
  (usuário sem perfis). Política de MFA `ERP` exige o código também no SSO.
- SCIM 2.0: `ServiceProviderConfig`, `ResourceTypes`, `Users` (listar com `filter=userName eq "..."`, consultar, criar,
  substituir, `PATCH` de `active`/nome/e-mail, `DELETE` = inativação) e `Groups` (perfis; `PATCH members` concede ou
  retira o perfil na coligada do token). Autenticação por token de credencial técnica do tipo SCIM, com escopos
  `scim:usuarios` e `scim:grupos`; erros no envelope do SCIM.

### Credenciais técnicas
- SCIM: o token aparece uma vez; o ERP guarda o SHA-256. OIDC: o client secret fica cifrado no provedor. Externa: só a
  referência de cofre (`vault://`, `cofre://`, `env:NOME`...). Rotação registra operador e resultado e revoga o segredo
  anterior; próxima rotação pela periodicidade; a rotina expira credenciais vencidas.

### Log imutável
- `seg_log_imutavel` é um livro encadeado: cada evento guarda o hash do anterior e o próprio SHA-256. Gatilhos do banco
  (SQLite e PostgreSQL) recusam UPDATE e DELETE.
- A selagem (rotina `seguranca_selar_logs` ou botão) copia as alterações de `auditoria_alteracoes` agrupadas por
  registro e instante, mascara campos sensíveis e guarda o hash do conteúdo de origem. A verificação recalcula a cadeia
  e detecta evento alterado, lacuna e trilha de origem alterada ou excluída.
- Retenção (claude-1 — produção): a rotina `auditoria_retencao` arquiva em gzip com SHA-256 e exclui as linhas de
  `auditoria` e `auditoria_alteracoes` além do prazo (`seg_auditoria_arquivos`); de `auditoria_alteracoes` só sai o
  que já foi selado. A verificação confere a origem arquivada pelo arquivo e a conta como "arquivada"
  (`eventos_origem_arquivada`). Prazos e base legal em [implantacao-producao.md](implantacao-producao.md).
- Evento operacional manual exige justificativa (10+ caracteres).

### Incidentes de segurança
- `ABERTO → EM_INVESTIGACAO → CONTIDO → ERRADICADO → ENCERRADO` (ou `CANCELADO` com motivo). Conter exige medidas de
  contenção (e pode encerrar sessões de usuários); erradicar exige causa raiz; encerrar exige ações concluídas com
  evidência e, se alta/crítica, lições aprendidas. Envolvendo dados pessoais, a tela avisa para registrar em Privacidade.
- A rotina abre incidente automático quando um login acumula 10 falhas na última hora (uma vez por hora e login).

## Escopo por registro (claude-1 — fechamento)

`seguranca/escopo.py` (mecanismo), `escopo_router.py` (API `/api/seguranca/escopos`), tela `/seguranca/escopos`,
permissão `SEG_ESCOPOS`; testes em `backend/tests/test_escopo_registro.py`.

- **Regra:** recurso do catálogo + perfil **ou** usuário + campo + valores permitidos (ids) e/ou **próprio
  usuário**. O "próprio usuário" é o vendedor cujo e-mail é o do usuário, para `vendedor_id`, e o próprio usuário,
  para `responsavel_id`.
  - Um recurso sem regra para o usuário fica sem restrição.
  - Com regras, vale a união (OR) delas. Uma regra que não resolve nenhum valor (usuário sem vendedor ligado) não
    libera nada.
  - O administrador nunca é filtrado, e uma regra para usuário administrador é recusada (422).
  - Campo fora do catálogo dá 422, assim como "próprio usuário" num campo sem vínculo (centro de custo, natureza).
- **Helper:** `escopo.condicao(db, ctx, recurso, mapa)` devolve a cláusula da lista.
  `escopo.exigir(db, ctx, recurso, modelo, id, mapa)` responde **404** fora do escopo, no detalhe, na alteração e
  nas ações, como registro de outra coligada.
- **Onde se aplica:**

| Recurso | Campo | Onde |
|---|---|---|
| `MOV_VENDA` | `vendedor_id` | `GET /api/movimentos` (classe VENDA) e tudo que passa por `_obter` em `movimentos/router.py`: detalhe, alteração, exclusão, aprovar, concluir, faturar, cancelar, devolver |
| `CLIENTES` | `vendedor_id` | `/api/cadastros/parceiros` (lista, detalhe, alteração, exclusão, pelo `crud_router` com `escopo_registro`): cliente do perfil comercial (`cad_cliente_perfil`) ou da carteira vigente (`comercial.service.clientes_dos_vendedores`). Parceiro que não é cliente não é filtrado. Também `GET /api/crm/carteira`, `GET /api/crm/carteira/vinculos` e as ações sobre um vínculo (transferir, encerrar) |
| `TITULOS` | `centro_custo_id`, `natureza_id` | `GET /api/financeiro/titulos` e tudo que passa por `_titulo` em `financeiro/router.py`: detalhe, alteração, baixas, ficha |
| `CHAMADOS` | `responsavel_id` | `GET /api/servicos/chamados` e tudo que passa por `_chamado` em `servicos/router.py` (detalhe, eventos, transições, OS do chamado) |

- **Onde não se aplica** (lacuna):
  - Relatórios, BI, cubos, consultas SQL e exportações.
  - Painéis e indicadores agregados: kanban de chamados, resumo de títulos, painel comercial, visão de crédito.
  - Portais externos, que já filtram pelo parceiro da conta.
  - Oportunidades, orçamentos e leads do CRM.
  - Rateio de título por centro de custo: vale o `centro_custo_id` do título, não as linhas de rateio.

## Rotinas do agendador
| Rotina | O que faz |
|---|---|
| `seguranca_expirar_acessos` | Expira acessos temporários, exceções de SoD e credenciais; detecta força bruta |
| `seguranca_selar_logs` | Sela as alterações de dados no log imutável |
| `auditoria_retencao` | Arquiva e exclui em lotes a auditoria além da retenção (claude-1 — produção) |
| (middleware, contínuo) | Vigilância: conta requisições por IP, bloqueia enxurrada e varredura, avisa os administradores (07/12/2026) |

## Tabelas novas
`seg_sod_regras`, `seg_sod_conflitos`, `seg_sod_excecoes`, `seg_acessos_temporarios`, `seg_historico_concessoes`,
`seg_solicitacoes_acesso`, `seg_solicitacao_etapas`, `seg_campanhas_revisao`, `seg_revisao_itens`,
`seg_politica_acesso`, `seg_politica_excecoes`, `seg_mfa`, `seg_dispositivos`, `seg_sessao_detalhes`,
`seg_provedores_identidade`, `seg_sso_mapeamentos`, `seg_sso_estados`, `seg_identidades_externas`,
`seg_credenciais_tecnicas`, `seg_credencial_rotacoes`, `seg_log_imutavel`, `seg_incidentes`, `seg_incidente_acoes`,
`seg_desligamentos`, `seg_desligamento_sistemas`, `seg_escopos_registro`, `seg_auditoria_arquivos` (retenção da
auditoria). Nenhuma coluna nova em tabela existente. Em 07/12/2026: `seg_erros` (erros 500 com rastro) e
`seg_bloqueios_ip` (IPs bloqueados pela vigilância ou manualmente).

## Lacunas
- **Escopo por registro:**
  - Ainda não vale nas telas listadas em "Onde não se aplica".
  - O vínculo vendedor ↔ usuário é pelo e-mail: o cadastro de vendedores não tem um campo de usuário.
- SAML: o provedor pode ser cadastrado, mas o login é só OIDC.
- Push/WebAuthn não implementados; o MFA é TOTP.
- Incidente de segurança com dados pessoais não abre automaticamente o incidente de privacidade (módulo LGPD).

## Esqueci minha senha (claude-2, nov/2026)

Na tela de login, **Esqueci minha senha** pede o e-mail da conta.

- **Com e-mail configurado** (`SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` e `URL_PUBLICA` com o endereço do
  frontend, ex.: `https://frontend-production-8ec7.up.railway.app`): a pessoa recebe um link de uso único, válido por
  30 minutos. Ao criar a senha nova valem a política de senha e o histórico; todas as sessões são encerradas, a conta é
  desbloqueada, os outros links deixam de valer e chega um e-mail avisando da troca. O MFA continua exigido no login.
- **Sem e-mail configurado**: o pedido vira aviso de severidade alta para os administradores, que confirmam a
  identidade e definem uma senha provisória em Usuários e acessos (troca obrigatória no primeiro login).

Segurança: a resposta é a mesma exista ou não a conta, e o envio acontece depois da resposta (o tempo não denuncia a
conta); o token tem 256 bits, só o SHA-256 fica no banco (`seg_senha_redefinicoes`) e ele viaja no fragmento `#` da URL
(não vai a servidor nem em Referer); limites de 5 pedidos por IP a cada 15 minutos, 3 links por conta por hora e
10 tokens errados por IP a cada 15 minutos. Testes: `backend/tests/test_seguranca_recuperacao.py`.

## Vigilância e logs (07/12/2026)

- **Registro de toda requisição.** Desde 07/12/2026 a tabela `auditoria` registra todas as requisições à API, inclusive as consultas, e não só as alterações.
- **Erros inesperados** ficam em `seg_erros`, com o rastro.
- **Enxurrada e varredura** bloqueiam o IP, abrem um incidente e avisam os administradores.
- **Força bruta no login** passa a avisar os administradores, além de abrir o incidente.
- **Tela e permissão:** Segurança → Vigilância e logs (`/seguranca/vigilancia`, recurso `SEG_VIGILANCIA`).
- **Acesso de todo colaborador:** quem não tem perfil recebe só o necessário para pedir a um setor e abrir demanda ao TI (`seguranca.service.ACESSO_DE_TODOS`). A ferramenta de consultas SQL não conta esse acesso como acesso às tabelas do módulo.

Detalhes em [vigilancia-e-logs.md](vigilancia-e-logs.md).
