"""Regras das integrações inbound/outbound.

As sete regras do briefing, implementadas aqui:
idempotência (mesma operação repetida não cria dois documentos), isolamento por empresa (a chave vale só
para a coligada autorizada), estados consistentes (a API não contorna validação nem aprovação),
confirmação explícita (a origem sabe se foi recebido, gravado, pendente ou rejeitado), rastreabilidade
(sistema, ID externo, correlação, resultado), atualização controlada (documento com baixa/remessa não é
sobrescrito por sincronização) e falhas recuperáveis (fila, dead-letter e reprocessamento idempotente).
"""
import hashlib
import hmac
import json
import secrets
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.security import hash_password, verify_password
from app.modules.integracoes.models import (
    CONCLUIDA, CONFLITO, E_DESCARTADO, E_ENTREGUE, E_FALHA, E_PENDENTE, ERRO, PENDENTE, RECEBIDA, REJEITADA,
    AssinaturaWebhook, ChaveApi, EntregaWebhook, EventoSaida, OperacaoIntegracao, ReferenciaExterna,
    SistemaExterno, WebhookRecebido,
)

BACKOFF_MINUTOS = (1, 5, 15, 60, 240)  # retentativa com espera crescente


# ---- credenciais ------------------------------------------------------------------

def gerar_chave(db: Session, sistema: SistemaExterno, nome: str, coligada_id: int, escopos: list[str],
                filial_id: int | None = None, ip_allowlist: str | None = None,
                vigencia_inicio: date | None = None, vigencia_fim: date | None = None,
                limite_por_minuto: int = 120) -> tuple[ChaveApi, str]:
    """Cria a credencial e devolve o segredo em claro uma única vez (depois só o hash permanece)."""
    prefixo = secrets.token_hex(4)
    segredo = secrets.token_urlsafe(32)
    chave = ChaveApi(sistema_id=sistema.id, nome=nome, prefixo=prefixo, segredo_hash=hash_password(segredo),
                     coligada_id=coligada_id, filial_id=filial_id, escopos=",".join(escopos),
                     ip_allowlist=ip_allowlist, vigencia_inicio=vigencia_inicio, vigencia_fim=vigencia_fim,
                     limite_por_minuto=limite_por_minuto)
    db.add(chave)
    db.flush()
    return chave, f"erp_{prefixo}_{segredo}"


def autenticar(db: Session, api_key: str | None, ip: str | None = None) -> tuple[SistemaExterno, ChaveApi]:
    """Resolve a chave de API em (sistema, credencial), validando vigência, revogação e IP."""
    if not api_key:
        raise RegraNegocio("Informe a credencial em X-API-Key")
    partes = api_key.split("_", 2)
    if len(partes) != 3 or partes[0] != "erp":
        raise RegraNegocio("Formato de credencial inválido")
    chave = db.scalar(select(ChaveApi).where(ChaveApi.prefixo == partes[1]))
    if chave is None or not verify_password(partes[2], chave.segredo_hash):
        raise RegraNegocio("Credencial inválida")
    if not chave.ativa or chave.revogada_em:
        raise RegraNegocio("Credencial revogada")
    hoje = date.today()
    if (chave.vigencia_inicio and hoje < chave.vigencia_inicio) or (chave.vigencia_fim and hoje > chave.vigencia_fim):
        raise RegraNegocio("Credencial fora da vigência")
    if chave.ip_allowlist and ip and ip not in [i.strip() for i in chave.ip_allowlist.split(",") if i.strip()]:
        raise RegraNegocio(f"IP {ip} não autorizado para esta credencial")
    sistema = db.get(SistemaExterno, chave.sistema_id)
    if sistema is None or not sistema.ativo:
        raise RegraNegocio("Sistema externo inativo")
    chave.ultimo_uso = datetime.now()
    return sistema, chave


def exigir_escopo(chave: ChaveApi, escopo: str) -> None:
    escopos = [e.strip() for e in (chave.escopos or "").split(",") if e.strip()]
    if "*" not in escopos and escopo not in escopos:
        raise RegraNegocio(f"Credencial sem escopo '{escopo}'")


# ---- identificadores externos ------------------------------------------------------

def vincular(db: Session, sistema_id: int, entidade: str, id_externo: str, registro_id: int,
             repontar: bool = False) -> ReferenciaExterna:
    """Par sistema + chave externa aponta para um único registro (v5 IJPN-02-04): re-apontar para outro registro só
    com `repontar=True`, usado pelo saneamento aprovado por outra pessoa (F17)."""
    ref = db.scalar(select(ReferenciaExterna).where(
        ReferenciaExterna.sistema_id == sistema_id, ReferenciaExterna.entidade == entidade,
        ReferenciaExterna.id_externo == str(id_externo)))
    if ref:
        if ref.registro_id != registro_id and not repontar:
            raise RegraNegocio(f"A chave externa {id_externo} já aponta para o registro {ref.registro_id}: "
                               "para mudar, abra um saneamento cadastral (aprovado por outra pessoa)")
        ref.registro_id = registro_id
        return ref
    ref = ReferenciaExterna(sistema_id=sistema_id, entidade=entidade, id_externo=str(id_externo),
                            registro_id=registro_id, criado_em=datetime.now())
    db.add(ref)
    db.flush()
    return ref


def resolver(db: Session, sistema_id: int, entidade: str, id_externo: str | None) -> int | None:
    """ID interno de um identificador externo. Aceita o próprio id interno quando vem numérico e já existe."""
    if id_externo in (None, ""):
        return None
    ref = db.scalar(select(ReferenciaExterna).where(
        ReferenciaExterna.sistema_id == sistema_id, ReferenciaExterna.entidade == entidade,
        ReferenciaExterna.id_externo == str(id_externo)))
    return ref.registro_id if ref else None


# ---- idempotência ------------------------------------------------------------------

def _hash(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


NOVA, REAPROVEITADA, EM_CONFLITO = "NOVA", "REAPROVEITADA", "CONFLITO"


def registrar(db: Session, sistema: SistemaExterno, chave: ChaveApi, tipo: str, idempotency_key: str,
              payload: dict, external_id: str | None = None) -> tuple[OperacaoIntegracao, str]:
    """(operação, situação) com situação NOVA, REAPROVEITADA ou CONFLITO.

    Mesma chave e mesmo conteúdo devolve a operação existente; mesma chave com conteúdo diferente é
    conflito — e o conflito não altera o resultado já gravado da operação original.
    """
    digest = _hash(payload)
    existente = db.scalar(select(OperacaoIntegracao).where(
        OperacaoIntegracao.sistema_id == sistema.id, OperacaoIntegracao.idempotency_key == idempotency_key))
    if existente:
        if existente.payload_hash != digest:
            existente.tentativas += 1
            existente.erro = ("Nova requisição com a mesma chave de idempotência e conteúdo diferente: "
                              "recusada para não sobrescrever o documento já criado")
            db.flush()
            return existente, EM_CONFLITO
        return existente, REAPROVEITADA
    if external_id:
        por_external = db.scalar(select(OperacaoIntegracao).where(
            OperacaoIntegracao.sistema_id == sistema.id, OperacaoIntegracao.tipo == tipo,
            OperacaoIntegracao.external_id == str(external_id),
            OperacaoIntegracao.estado.in_((CONCLUIDA, PENDENTE))))
        if por_external:
            return por_external, REAPROVEITADA
    op = OperacaoIntegracao(
        sistema_id=sistema.id, chave_id=chave.id, coligada_id=chave.coligada_id, tipo=tipo,
        idempotency_key=idempotency_key, external_id=str(external_id) if external_id else None,
        correlation_id=(_trace_atual() or (secrets.token_hex(8),))[0], payload_hash=digest,
        payload=json.dumps(payload, ensure_ascii=False, default=str), estado=RECEBIDA,
        recebida_em=datetime.now())
    db.add(op)
    db.flush()
    return op, NOVA


def concluir(db: Session, op: OperacaoIntegracao, documento_tipo: str, documento_ids: list[int],
             resultado: str) -> OperacaoIntegracao:
    op.estado = CONCLUIDA
    op.documento_tipo = documento_tipo
    op.documento_id = documento_ids[0] if documento_ids else None
    op.documento_ids = ",".join(str(i) for i in documento_ids) or None
    op.resultado = resultado
    op.concluida_em = datetime.now()
    op.duracao_ms = int((op.concluida_em - op.recebida_em).total_seconds() * 1000)
    db.flush()
    _span_operacao(db, op)
    return op


def _trace_atual():
    from app.modules.integracoes import trace
    return trace.atual()


def _span_operacao(db: Session, op: OperacaoIntegracao) -> None:
    from app.modules.integracoes import trace
    trace.registrar_span(db, nome=f"operação {op.tipo} → {op.estado}", tipo="OPERACAO", inicio=op.recebida_em,
                         status="ERRO" if op.estado == REJEITADA else "OK", referencia=f"OPERACAO:{op.id}",
                         atributos={"operacao_id": op.id, "estado": op.estado, "external_id": op.external_id,
                                    "documento": op.documento_tipo, "erro": op.erro})


def pendenciar(db: Session, op: OperacaoIntegracao, motivo: str) -> OperacaoIntegracao:
    """Falta cadastro ou mapeamento: a operação fica preservada para correção, não é descartada."""
    op.estado = PENDENTE
    op.erro = motivo
    db.flush()
    _span_operacao(db, op)
    return op


def rejeitar(db: Session, op: OperacaoIntegracao, motivo: str) -> OperacaoIntegracao:
    op.estado = REJEITADA
    op.erro = motivo
    op.concluida_em = datetime.now()
    db.flush()
    _span_operacao(db, op)
    return op


def resposta(op: OperacaoIntegracao, reaproveitada: bool = False) -> dict:
    """Confirmação explícita para a origem: o que aconteceu, o que foi criado e como consultar."""
    return {
        "operacaoId": op.id, "correlationId": op.correlation_id, "idempotencyKey": op.idempotency_key,
        "externalId": op.external_id, "estado": op.estado, "reaproveitada": reaproveitada,
        "documentoTipo": op.documento_tipo,
        "documentoIds": [int(i) for i in (op.documento_ids or "").split(",") if i],
        "resultado": op.resultado, "erro": op.erro,
        "consulta": f"/api/v1/integracoes/operacoes/{op.id}",
    }


# ---- outbox e webhooks -------------------------------------------------------------

def publicar(db: Session, tipo: str, chave_agregado: str, payload: dict) -> EventoSaida:
    """Grava o evento na mesma transação do documento (transactional outbox)."""
    from app.modules.integracoes import trace
    ctx = trace.atual()
    if ctx and "traceId" not in payload:
        payload = {**payload, "traceId": ctx[0]}  # o assinante continua o trace
    evento = EventoSaida(tipo=tipo, chave_agregado=chave_agregado,
                         payload=json.dumps(payload, ensure_ascii=False, default=str),
                         estado=E_PENDENTE, proxima_tentativa=datetime.now(), criado_em=datetime.now())
    db.add(evento)
    db.flush()
    trace.registrar_span(db, nome=f"evento {tipo}", tipo="EVENTO", inicio=evento.criado_em, referencia=f"EVENTO:{evento.id}",
                         atributos={"evento_id": evento.id, "agregado": chave_agregado})
    return evento


def assinantes(db: Session, tipo: str) -> list[AssinaturaWebhook]:
    achados = []
    for a in db.scalars(select(AssinaturaWebhook).where(AssinaturaWebhook.ativa)):
        eventos = [e.strip() for e in (a.eventos or "").split(",") if e.strip()]
        if "*" in eventos or tipo in eventos:
            achados.append(a)
    return achados


def assinar_payload(segredo: str, corpo: str) -> str:
    return hmac.new(segredo.encode(), corpo.encode(), hashlib.sha256).hexdigest()


def entregar_pendentes(db: Session, limite: int = 50, enviar=None) -> dict:
    """Entrega os eventos vencidos aos assinantes.

    `enviar(url, corpo, cabecalhos, timeout)` devolve (http_status, resposta); sem ele, a entrega é
    simulada e registrada como sucesso — o ERP não faz chamada externa em ambiente de testes.
    """
    agora = datetime.now()
    entregues = falhas = sem_assinante = 0
    for evento in db.scalars(select(EventoSaida).where(
            EventoSaida.estado.in_((E_PENDENTE, E_FALHA)),
            EventoSaida.proxima_tentativa <= agora).order_by(EventoSaida.id).limit(limite)):
        destinos = assinantes(db, evento.tipo)
        if not destinos:
            evento.estado = E_DESCARTADO
            evento.ultima_resposta = "Nenhum assinante para o evento"
            sem_assinante += 1
            continue
        evento.tentativas += 1
        ok_todos = True
        from app.modules.integracoes import trace
        from app.modules.integracoes.resolucao_models import SpanTrace
        pai = db.scalar(select(SpanTrace).where(SpanTrace.referencia == f"EVENTO:{evento.id}"))
        for a in destinos:
            corpo = evento.payload
            assinatura = assinar_payload(a.segredo, corpo)
            cabecalhos = {"X-ERP-Event": evento.tipo, "X-ERP-Signature": assinatura}
            span_id = trace.novo_span_id()
            if pai is not None:
                cabecalhos["traceparent"] = trace.montar_traceparent(pai.trace_id, span_id)
            inicio = datetime.now()
            if enviar is None:
                status, texto = 200, "entrega simulada"
            else:
                try:
                    status, texto = enviar(a.url, corpo, cabecalhos, a.timeout_segundos)
                except Exception as exc:  # falha de rede não derruba a fila
                    status, texto = 0, f"{type(exc).__name__}: {exc}"[:500]
            sucesso = 200 <= (status or 0) < 300
            if pai is not None:
                trace.registrar_span(db, nome=f"webhook {evento.tipo} → {a.url}"[:200], tipo="WEBHOOK", inicio=inicio,
                                     status="OK" if sucesso else "ERRO", trace_id=pai.trace_id, span_id=span_id,
                                     parent_span_id=pai.span_id, referencia=f"EVENTO:{evento.id}",
                                     atributos={"http_status": status, "tentativa": evento.tentativas, "url": a.url})
            ok_todos = ok_todos and sucesso
            db.add(EntregaWebhook(evento_id=evento.id, assinatura_id=a.id, tentativa=evento.tentativas,
                                  data=datetime.now(), sucesso=sucesso, http_status=status,
                                  resposta=str(texto)[:500], assinatura_hmac=assinatura[:80]))
        if ok_todos:
            evento.estado = E_ENTREGUE
            evento.entregue_em = datetime.now()
            evento.proxima_tentativa = None
            entregues += 1
        else:
            maximo = max(a.max_tentativas for a in destinos)
            if evento.tentativas >= maximo:
                evento.estado = E_DESCARTADO  # dead-letter: espera tratativa humana
                evento.proxima_tentativa = None
            else:
                espera = BACKOFF_MINUTOS[min(evento.tentativas - 1, len(BACKOFF_MINUTOS) - 1)]
                evento.estado = E_FALHA
                evento.proxima_tentativa = datetime.now() + timedelta(minutes=espera)
            falhas += 1
    db.flush()
    return {"entregues": entregues, "falhas": falhas, "sem_assinante": sem_assinante}


def reenfileirar(db: Session, evento: EventoSaida, usuario: str) -> EventoSaida:
    """Tira um evento do dead-letter para nova tentativa, preservando o histórico de tentativas."""
    if evento.estado == E_ENTREGUE:
        raise RegraNegocio("Evento já entregue")
    evento.estado = E_PENDENTE
    evento.proxima_tentativa = datetime.now()
    evento.ultima_resposta = f"Reenfileirado por {usuario}"
    db.flush()
    return evento


# ---- webhooks recebidos -------------------------------------------------------------

def receber_webhook(db: Session, sistema: SistemaExterno, evento_externo_id: str, tipo: str, payload: dict,
                    assinatura_recebida: str | None, segredo: str | None,
                    valor: Decimal | None = None) -> tuple[WebhookRecebido, bool]:
    """Registra um evento externo uma única vez; repetição devolve o registro anterior."""
    corpo = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    existente = db.scalar(select(WebhookRecebido).where(
        WebhookRecebido.sistema_id == sistema.id, WebhookRecebido.evento_externo_id == str(evento_externo_id)))
    if existente:
        return existente, True
    valida = True
    if segredo:
        esperada = assinar_payload(segredo, corpo)
        valida = bool(assinatura_recebida) and hmac.compare_digest(esperada, assinatura_recebida or "")
    w = WebhookRecebido(sistema_id=sistema.id, evento_externo_id=str(evento_externo_id), tipo=tipo,
                        assinatura_valida=valida, payload=corpo, recebido_em=datetime.now(), valor=valor)
    db.add(w)
    db.flush()
    if not valida:
        w.estado = REJEITADA
        w.efeito = "Assinatura HMAC inválida: evento registrado, nenhum efeito aplicado"
    return w, False


# ---- monitor -----------------------------------------------------------------------

def monitor(db: Session, coligada_id: int, de: datetime | None = None, ate: datetime | None = None,
            sistema_id: int | None = None) -> dict:
    """ERP-0335: volume, sucessos, erros, latência p95, última sincronização e pendências sem confirmação."""
    stmt = select(OperacaoIntegracao).where(OperacaoIntegracao.coligada_id == coligada_id)
    if de:
        stmt = stmt.where(OperacaoIntegracao.recebida_em >= de)
    if ate:
        stmt = stmt.where(OperacaoIntegracao.recebida_em <= ate)
    if sistema_id:
        stmt = stmt.where(OperacaoIntegracao.sistema_id == sistema_id)
    operacoes = list(db.scalars(stmt))
    duracoes = sorted(o.duracao_ms for o in operacoes if o.duracao_ms is not None)
    p95 = duracoes[min(len(duracoes) - 1, int(len(duracoes) * 0.95))] if duracoes else None
    por_estado: dict[str, int] = {}
    por_tipo: dict[str, int] = {}
    for o in operacoes:
        por_estado[o.estado] = por_estado.get(o.estado, 0) + 1
        por_tipo[o.tipo] = por_tipo.get(o.tipo, 0) + 1
    fila = db.scalar(select(func.count()).select_from(EventoSaida).where(EventoSaida.estado == E_PENDENTE)) or 0
    dead = db.scalar(select(func.count()).select_from(EventoSaida).where(EventoSaida.estado == E_DESCARTADO)) or 0
    return {
        "volume_requisicoes": len(operacoes),
        "sucessos": por_estado.get(CONCLUIDA, 0),
        "erros": por_estado.get(ERRO, 0) + por_estado.get(REJEITADA, 0) + por_estado.get(CONFLITO, 0),
        "pendentes_sem_confirmacao": por_estado.get(PENDENTE, 0) + por_estado.get(RECEBIDA, 0),
        "latencia_p95_ms": p95,
        "ultima_sincronizacao": max((o.recebida_em for o in operacoes), default=None),
        "por_estado": por_estado, "por_tipo": por_tipo,
        "fila_eventos": fila, "dead_letter": dead,
    }


def conciliar(db: Session, sistema_id: int, entidade: str, ids_externos: list[str]) -> dict:
    """ERP-0338: compara os IDs que a origem diz ter com os que o ERP reconhece."""
    conhecidos = {r.id_externo for r in db.scalars(select(ReferenciaExterna).where(
        ReferenciaExterna.sistema_id == sistema_id, ReferenciaExterna.entidade == entidade))}
    enviados = {str(i) for i in ids_externos}
    return {
        "entidade": entidade, "origem": len(enviados), "destino": len(conhecidos),
        "faltando_no_erp": sorted(enviados - conhecidos),
        "sem_correspondencia_na_origem": sorted(conhecidos - enviados),
        "diferenca": len(enviados) - len(conhecidos),
    }
