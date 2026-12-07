# Vigilância e logs

Desde 07/12/2026 o ERP registra todas as chamadas à API, guarda os erros inesperados com o rastro técnico e reage a abuso. Isso inclui consultas, alterações, erros, recusas e logins.

- Código: `backend/app/auditoria.py` (middleware e erros) e `backend/app/vigilancia.py` (contagem por IP e bloqueio).
- Tela: Administração do sistema → Segurança → **Vigilância e logs** (`/seguranca/vigilancia`).
- Permissão: `SEG_VIGILANCIA`. A ação "consultar" dá acesso à leitura; a ação "bloquear" permite bloquear e liberar IPs.

## O que fica registrado

| Registro | Onde | Conteúdo |
|---|---|---|
| Toda requisição à API | tabela `auditoria` | Data e hora, usuário, IP, método, rota com a consulta, situação (200, 403, 500…), tempo em ms, filial, empresa e navegador. Alterações, consultas sensíveis e erros gravam na hora; as demais consultas são gravadas em lote a cada 3 s. |
| Quem alterou cada dado | tabela `auditoria_alteracoes` | Tabela, registro, campo, valor anterior e novo, usuário. Já existia e cobre todos os módulos. É selada no livro imutável com hash encadeado (`seg_log_imutavel`). |
| Erro inesperado (500) | tabela `seg_erros` | Código mostrado ao usuário ("Código do erro: E-…"), tipo, mensagem, rastro completo, rota, usuário e IP. Uma assinatura agrupa o mesmo erro. |
| IP bloqueado | tabela `seg_bloqueios_ip` | Motivo, início, fim, requisições recusadas durante o bloqueio, incidente aberto, quem bloqueou e quem liberou. |

A retenção segue a rotina `auditoria_retencao`: as linhas antigas vão para um arquivo comprimido com hash.

## Alertas

| Situação | Reação |
|---|---|
| **Enxurrada**: um IP passa de 60 requisições por segundo ou de 1.500 por minuto. | O IP é bloqueado por 15 min e recebe 429 com `Retry-After`. Abre um incidente de segurança. Os administradores recebem aviso no sistema e por e-mail. |
| **Varredura**: um IP recebe mais de 60 respostas 401, 403 ou 404 em 1 minuto (procura de rotas, de registros ou de senhas). | Mesma reação da enxurrada. |
| **Volume total anormal**: mais de 800 requisições por segundo num servidor, somando todos os IPs. É sinal de ataque distribuído. | Abre um incidente crítico e avisa os administradores. Não bloqueia, porque não há um IP só. |
| **Força bruta**: 10 senhas erradas para o mesmo login em 60 min. | Abre um incidente e passa a avisar os administradores; antes só abria o incidente. |
| **Erro inesperado no sistema** | Avisa os administradores, no máximo uma vez por hora para o mesmo erro. |

Na tela, o administrador libera um IP bloqueado na hora ou bloqueia um IP manualmente, informando o motivo e os minutos. O bloqueio vale para todos os workers: eles leem o banco a cada 15 s.

### Variáveis de ambiente (backend)

| Variável | Padrão | Para quê |
|---|---|---|
| `VIGILANCIA_ATIVA` | `true` | Liga ou desliga a vigilância. |
| `VIGILANCIA_POR_SEGUNDO` | `60` | Rajada máxima por IP. |
| `VIGILANCIA_POR_MINUTO` | `1500` | Volume máximo por IP por minuto. |
| `VIGILANCIA_VARREDURA` | `60` | Respostas 401, 403 e 404 por IP por minuto. |
| `VIGILANCIA_GLOBAL_POR_SEGUNDO` | `800` | Alerta de volume total. |
| `VIGILANCIA_BLOQUEIO_MIN` | `15` | Duração do bloqueio automático. |
| `VIGILANCIA_IPS_LIBERADOS` | vazio | IPs ou redes que nunca são bloqueados, separados por vírgula. |

O IP real de cada pessoa depende de `PROXIES_CONFIAVEIS` incluir a rede interna do Railway (`10.0.0.0/8` e `fd00::/8`). Em 07/12/2026 a produção já estava assim. Sem isso, todos apareceriam com o IP do proxy e um bloqueio atingiria todo mundo.

## Limite honesto: ataque de milhões de requisições por segundo

A vigilância protege a aplicação de um cliente abusivo, de robôs e de varreduras, e avisa quando há volume anormal. Um ataque volumétrico de verdade (DDoS, com milhões de requisições por segundo) derruba a rede e o servidor antes de o código reagir. A recomendação é colocar o domínio atrás de um proxy de borda com proteção contra DDoS e firewall de aplicação. Exemplos: Cloudflare, ou o WAF do provedor.
