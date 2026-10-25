# LGPD, governança e compliance

Arquivos em `backend/app/modules/lgpd` (`models.py`, `schemas.py`, `schemas_compliance.py`, `service.py`,
`compliance.py`, `anonimizacao.py`, `router.py`). Telas em `frontend/src/pages/lgpd.tsx` (inventário,
consentimentos, solicitações e incidentes) e `frontend/src/pages/lgpd_compliance.tsx` (demais telas). Cobre as
telas do Atlas ERP-0406 a ERP-0415.

O módulo registra decisões, evidências e histórico por empresa (coligada). Ele não dá parecer jurídico: base
legal, prazos de guarda e conclusões são informados e validados pelos responsáveis da empresa.

| Tela | Menu | API | Permissão |
|---|---|---|---|
| Inventário de dados pessoais (0406) | Privacidade → Tratamentos de dados | `/api/lgpd/tratamentos` (`ativar`, `inativar`) | `LGPD_TRATAMENTOS` |
| Solicitações dos titulares (0407) | Privacidade → Solicitações de titulares | `/api/lgpd/solicitacoes` (`triar`, `providencias`, `providencias/{id}/concluir`, `atender`) | `LGPD_SOLICITACOES` |
| Gestão de consentimentos (0408) | Privacidade → Consentimentos | `/api/lgpd/consentimentos` (`conceder`, `revogar`) | `LGPD_CONSENTIMENTOS` |
| Bases legais e finalidade (0409) | Privacidade → Bases legais | `/api/lgpd/bases` (`enviar`, `validar`, `devolver`, `revogar`) | `LGPD_BASES` |
| Mapeamento de operadores (0410) | Privacidade → Operadores | `/api/lgpd/operadores` (`ativar`, `suspender`, `encerrar`) | `LGPD_OPERADORES` |
| Registro de incidentes (0411) | Privacidade → Incidentes | `/api/lgpd/incidentes` (`conter`, `encerrar`, `evidencias`) | `LGPD_INCIDENTES` |
| Retenção e anonimização (0412) | Privacidade → Retenção e anonimização | `/api/lgpd/retencao` (`ativar`, `inativar`, `simular`, `executar`), `GET /api/lgpd/retencao-catalogo` | `LGPD_RETENCAO` |
| Relatório de impacto — RIPD (0413) | Privacidade → RIPD | `/api/lgpd/ripds` (`enviar`, `parecer`, `aprovar`, `reprovar`, `revisar`) | `LGPD_RIPD` |
| Auditoria de compliance (0414) | Privacidade → Auditoria de compliance | `/api/lgpd/auditorias` (`iniciar`, `testes/{id}/resultado`, `testes/{id}/remediar`, `remediacao`, `concluir`, `cancelar`) | `LGPD_AUDITORIAS` |
| Anticorrupção e terceiros (0415) | Privacidade → Due diligence de terceiros | `/api/lgpd/terceiros` (`ciencia`, `enviar`, `aprovar`, `reprovar`, `reavaliar`), `GET /api/lgpd/terceiros-questionario` | `LGPD_TERCEIROS` |

Comum a todas: `GET` lista (filtro `estado`), `GET /{id}` detalhe com histórico, `POST` inclui, `PUT /{id}` altera
(com `versao`). Evidências em arquivo: `POST /{entidade}/{id}/evidencias` (multipart `arquivo` + `evento`) e
`GET /{entidade}/{id}/evidencias/{evidencia_id}/arquivo`, para incidentes, bases, operadores, RIPD, auditorias e
terceiros. `GET /api/lgpd/usuarios-elegiveis` lista os usuários da empresa para designar validador e encarregado.

## Regras gerais

- **Empresa:** todo registro pertence à coligada ativa; de outra empresa responde 404.
- **Concorrência:** cada registro tem `versao`. Alteração ou ação com versão antiga responde 409 e não sobrescreve.
- **Edição:** só nas etapas iniciais (rascunho, planejada, suspensa/inativa conforme a tela). Depois da decisão,
  o registro muda apenas por ação, e cada ação grava autor, estado anterior e novo, motivo e evidência no
  histórico (`lgpd_eventos`).
- **Segregação:** quem registrou não valida a base legal, não dá parecer nem aprova o RIPD e não decide a due
  diligence.
- **Evidências:** PDF, texto, CSV, XML, imagem, DOCX ou XLSX até 10 MB. O SHA-256 é gravado e conferido no
  download; arquivo alterado no banco responde 422 (falha de integridade).

## Regras por tela

- **Bases legais (art. 7º, 11 e 33):**
  - Dado sensível não aceita legítimo interesse, proteção ao crédito nem execução de contrato (art. 11);
    prevenção à fraude só vale para dado sensível.
  - Legítimo interesse exige o teste de balanceamento (LIA) registrado.
  - Transferência internacional exige países e mecanismo do art. 33.
  - Enviar exige os campos cobertos (grade Bases). Valida outra pessoa — e, se designado, só o responsável.
- **Operadores:** CNPJ/CPF com dígito válido; parceiro e documento do DPA (biblioteca documental) conferidos
  na empresa. Ativar exige DPA (referência ou documento), vigência futura, medidas de segurança, ao menos um
  tratamento, todos os suboperadores autorizados e mecanismo se houver transferência internacional. A lista
  marca o DPA vencido.
- **Incidentes:** além de contenção e encerramento, a saída traz `prazo_comunicacao_anpd`: 3 dias úteis da
  ciência (Resolução CD/ANPD nº 15/2024), sem sábados, domingos e feriados nacionais. Evidências em arquivo.
- **Retenção e anonimização:**
  - A regra define entidade (parceiro pessoa física ou funcionário), prazo em meses, início da contagem
    (inativação / desligamento), ação ao expirar e campos. Anonimizar exige nome e documento entre os campos.
  - **Simular** (dry-run) classifica os registros: parceiro PF inativo, sem alteração no prazo, sem título em
    aberto e sem movimento nos últimos 5 anos (guarda fiscal); funcionário demitido há mais que o prazo. Os demais
    ficam BLOQUEADOS com o motivo. O log guarda só referência mascarada e o hash SHA-256 do log.
  - **Executar** exige regra ativa, ação ANONIMIZAR, uma simulação da mesma regra com até 7 dias e a palavra
    ANONIMIZAR. Só anonimiza quem estava elegível na simulação e continua elegível.
  - A anonimização usa HMAC-SHA256 com segredo aleatório descartado ao fim da execução (irreversível).
    Parceiro: nome vira `ANONIMIZADO-<token>`, documento vira `ANON<id>`, contato, endereço, contatos e
    endereços adicionais são apagados. Funcionário: nome, CPF (`AN<id>`), PIS, dados bancários e data de
    nascimento generalizada ao ano.
  - A escrita é feita por UPDATE direto, para o log genérico de alterações não copiar os valores antigos, e o
    histórico anterior desses campos em `auditoria_alteracoes` é mascarado como `[ANONIMIZADO]`.
- **RIPD:** cada risco tem probabilidade e impacto (1 a 5); nível = produto (até 4 baixo, até 9 médio, até 16
  alto, acima crítico), também o residual. Enviar exige riscos, e risco alto/crítico precisa de medida e prazo.
  Parecer do encarregado (outra pessoa, ou o designado) → aprovação por outra pessoa. A aprovação grava o maior
  risco residual como classificação de risco do tratamento e registra no histórico do inventário.
- **Auditoria de compliance:** código único por empresa; iniciar exige testes planejados. Resultado EFETIVO
  exige evidência; DEFICIENTE exige achado, plano de remediação e prazo. Concluir exige nenhum teste pendente e
  toda deficiência remediada com evidência; resultado CONFORME ou CONFORME_COM_RESSALVAS e parecer final.
- **Due diligence de terceiros (Lei 12.846/2013):**
  - Questionário fixo (PEP, agente público, sanções anteriores, programa de integridade, subcontratação,
    pagamento a terceiros), listas de restrição e avaliações compõem o score (0 a 100): até 19 baixo, até 39
    médio, até 59 alto, acima crítico.
  - Enviar exige questionário completo e consulta a CEIS e CNEP.
  - Aprovar exige outra pessoa, ciência registrada da política anticorrupção e nenhuma ocorrência em CEIS/CNEP;
    risco alto ou crítico só com ressalvas. Validade de 24 meses (risco baixo) ou 12 meses; a lista marca o vencido.

## Tabelas

`lgpd_tratamentos`, `lgpd_consentimentos`, `lgpd_solicitacoes`, `lgpd_incidentes`, `lgpd_eventos`, e as novas
`lgpd_bases`, `lgpd_operadores`, `lgpd_evidencias`, `lgpd_regras_retencao`, `lgpd_execucoes_retencao`,
`lgpd_ripds`, `lgpd_auditorias`, `lgpd_due_diligences` (criadas na subida; nenhuma coluna nova em tabela antiga).

## Fora do escopo atual

- Comunicação eletrônica à ANPD e aos titulares (o sistema registra a avaliação e o prazo).
- Consulta automática às listas CEIS/CNEP (o resultado da consulta é registrado com a fonte).
- Anonimização de outras entidades (contatos do CRM, dependentes da folha, consumidor identificado da NFC-e).
