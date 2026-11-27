"""Rotas de integração: a API pública v1 (chave de API) e a administração (sessão de usuário)."""
import json
from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import OrmModel, RegraNegocio
from app.database import get_db
from app.modules.integracoes import resolucao  # lane A
from app.modules.integracoes import inbound, plataforma, service
from app.modules.integracoes.models import (
    AssinaturaWebhook, ChaveApi, EventoSaida, MapeamentoCampo, OperacaoIntegracao, ReferenciaExterna,
    SistemaExterno, WebhookRecebido,
)
from app.modules.integracoes.schemas import (
    ChaveApiIn, ChaveApiOut, ChaveCriadaOut, ConciliacaoIn, EventoSaidaOut, OperacaoOut, ReferenciaIn,
    ReferenciaOut, RequisicaoInboundIn, SistemaIn, SistemaOut, SolicitacaoPagamentoInboundIn, TituloInboundIn,
    WebhookIn, WebhookOut,
)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/integracoes", tags=["Integrações e APIs"])
publica = APIRouter(prefix="/v1", tags=["API pública (sistemas externos)"])
SIS, MON = "INT_SISTEMAS", "INT_MONITOR"


# ---- autenticação da API pública ---------------------------------------------------

class Credencial:
    def __init__(self, sistema: SistemaExterno, chave: ChaveApi):
        self.sistema = sistema
        self.chave = chave


def credencial(request: Request, response: Response, x_api_key: str | None = Header(default=None),
               db: Session = Depends(get_db)) -> Credencial:
    ip = request.client.host if request.client else None
    sistema, chave = service.autenticar(db, x_api_key, ip)
    rota = getattr(request.scope.get("route"), "path", request.url.path)
    rota = rota if rota.startswith("/api/") else "/api" + rota  # a rota do sub-router vem sem o prefixo /api
    versao = plataforma.situacao_rota(db, request.method, rota)
    db.commit()
    if versao and versao.estado == "DESATIVADA":
        raise HTTPException(410, f"Rota desativada{f'; use {versao.substituta}' if versao.substituta else ''}")
    if versao and versao.estado == "DEPRECIADA":
        response.headers["Deprecation"] = "true"
        response.headers["Sunset"] = versao.desligar_em.isoformat()
        if versao.substituta:
            response.headers["Link"] = f'<{versao.substituta}>; rel="successor-version"'
    try:
        restantes = plataforma.consumir_cota(chave)
    except plataforma.CotaExcedida as e:
        raise HTTPException(429, str(e), headers={"Retry-After": "60"}) from None
    response.headers["X-RateLimit-Limit"] = str(chave.limite_por_minuto)
    response.headers["X-RateLimit-Remaining"] = str(restantes)
    return Credencial(sistema, chave)


def _idempotencia(idempotency_key: str | None, alternativa: str) -> str:
    chave = (idempotency_key or alternativa or "").strip()
    if not chave:
        raise RegraNegocio("Informe Idempotency-Key no cabeçalho ou um identificador externo no corpo")
    return chave[:80]


# ---- API pública: financeiro (ERP-0330) --------------------------------------------

def _criar_titulo(tipo: str, dados: TituloInboundIn, cred: Credencial, idempotency_key: str | None,
                  db: Session) -> dict:
    if dados.tipo != tipo:
        raise RegraNegocio(f"Esta rota só aceita títulos a {tipo.lower()}")
    service.exigir_escopo(cred.chave, f"financeiro.titulos.{tipo.lower()}")
    op, situacao = service.registrar(db, cred.sistema, cred.chave, f"TITULO_{tipo}",
                                     _idempotencia(idempotency_key, dados.externalId),
                                     dados.model_dump(mode="json"), dados.externalId)
    db.commit()
    if situacao == service.EM_CONFLITO:
        raise HTTPException(409, op.erro)
    if situacao == service.REAPROVEITADA:
        return service.resposta(op, True)
    try:
        inbound.criar_titulo(db, cred.sistema, cred.chave, dados, op,
                             usuario_id=plataforma.conta_tecnica(db, cred.sistema).id)
    except inbound.ReferenciaPendente as exc:
        db.rollback()
        op = db.get(OperacaoIntegracao, op.id)
        service.pendenciar(db, op, str(exc))
        resolucao.registrar(db, op, exc)  # lane A — fila de resolução cadastral
        db.commit()
        return service.resposta(op)
    except RegraNegocio as exc:
        db.rollback()
        op = db.get(OperacaoIntegracao, op.id)
        service.rejeitar(db, op, str(exc))
        db.commit()
        raise
    db.commit()
    return service.resposta(op)


@publica.post("/financeiro/titulos-pagar", status_code=201)
def criar_titulo_pagar(dados: TituloInboundIn, cred: Credencial = Depends(credencial),
                       idempotency_key: str | None = Header(default=None), db: Session = Depends(get_db)):
    """Cria o compromisso financeiro; não executa pagamento. Repetir a mesma chave devolve a operação original."""
    return _criar_titulo("PAGAR", dados, cred, idempotency_key, db)


@publica.post("/financeiro/titulos-receber", status_code=201)
def criar_titulo_receber(dados: TituloInboundIn, cred: Credencial = Depends(credencial),
                         idempotency_key: str | None = Header(default=None), db: Session = Depends(get_db)):
    return _criar_titulo("RECEBER", dados, cred, idempotency_key, db)


@publica.get("/financeiro/titulos/{id}")
def consultar_titulo(id: int, cred: Credencial = Depends(credencial), db: Session = Depends(get_db)):
    return inbound.titulo_out(inbound.consultar_titulo(db, cred.chave, id))


@publica.get("/financeiro/titulos")
def consultar_por_external_id(externalId: str = Query(min_length=1), cred: Credencial = Depends(credencial),
                              db: Session = Depends(get_db)):
    """Correlação: devolve os títulos que a operação do sistema de origem criou."""
    refs = db.scalars(select(ReferenciaExterna).where(
        ReferenciaExterna.sistema_id == cred.sistema.id, ReferenciaExterna.entidade == "TITULO",
        ReferenciaExterna.id_externo.like(f"{externalId}-%"))).all()
    titulos = [inbound.titulo_out(inbound.consultar_titulo(db, cred.chave, r.registro_id)) for r in refs]
    return {"externalId": externalId, "total": len(titulos), "titulos": titulos}


@publica.post("/compras/requisicoes", status_code=201)
def criar_requisicao(dados: RequisicaoInboundIn, cred: Credencial = Depends(credencial),
                     idempotency_key: str | None = Header(default=None), db: Session = Depends(get_db)):
    """ERP-0331: necessidade externa entra como requisição e segue alçada de compras."""
    service.exigir_escopo(cred.chave, "compras.requisicoes")
    op, situacao = service.registrar(db, cred.sistema, cred.chave, "REQUISICAO_COMPRA",
                                     _idempotencia(idempotency_key, dados.requestExternalId),
                                     dados.model_dump(mode="json"), dados.requestExternalId)
    db.commit()
    if situacao == service.EM_CONFLITO:
        raise HTTPException(409, op.erro)
    if situacao == service.REAPROVEITADA:
        return service.resposta(op, True)
    try:
        inbound.criar_requisicao(db, cred.sistema, cred.chave, dados, op,
                                 usuario_id=plataforma.conta_tecnica(db, cred.sistema).id)
    except inbound.ReferenciaPendente as exc:
        db.rollback()
        op = db.get(OperacaoIntegracao, op.id)
        service.pendenciar(db, op, str(exc))
        resolucao.registrar(db, op, exc)  # lane A — fila de resolução cadastral
        db.commit()
        return service.resposta(op)
    except RegraNegocio as exc:
        db.rollback()
        op = db.get(OperacaoIntegracao, op.id)
        service.rejeitar(db, op, str(exc))
        db.commit()
        raise
    db.commit()
    return service.resposta(op)


@publica.get("/integracoes/operacoes/{id}")
def consultar_operacao(id: int, cred: Credencial = Depends(credencial), db: Session = Depends(get_db)):
    """Confirmação explícita: a origem consulta se foi recebido, gravado, pendente ou rejeitado."""
    op = db.get(OperacaoIntegracao, id)
    if op is None or op.sistema_id != cred.sistema.id:
        raise HTTPException(404, "Operação não encontrada para este sistema")
    return service.resposta(op)


# ---- administração: sistemas e credenciais ------------------------------------------

@router.get("/sistemas", response_model=list[SistemaOut])
def listar_sistemas(ctx: Contexto = Depends(perm(SIS, "consultar")), db: Session = Depends(get_db)):
    return db.scalars(select(SistemaExterno).order_by(SistemaExterno.codigo)).all()


@router.post("/sistemas", response_model=SistemaOut, status_code=201)
def criar_sistema(dados: SistemaIn, ctx: Contexto = Depends(perm(SIS, "incluir")), db: Session = Depends(get_db)):
    if db.scalar(select(SistemaExterno).where(SistemaExterno.codigo == dados.codigo)):
        raise RegraNegocio("Já existe um sistema com esse código")
    s = SistemaExterno(**dados.model_dump())
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


@router.put("/sistemas/{id}", response_model=SistemaOut)
def atualizar_sistema(id: int, dados: SistemaIn, ctx: Contexto = Depends(perm(SIS, "alterar")),
                      db: Session = Depends(get_db)):
    s = db.get(SistemaExterno, id)
    if s is None:
        raise HTTPException(404, "Sistema não encontrado")
    for campo, valor in dados.model_dump().items():
        setattr(s, campo, valor)
    db.commit()
    db.refresh(s)
    return s


@router.get("/chaves", response_model=list[ChaveApiOut])
def listar_chaves(ctx: Contexto = Depends(perm(SIS, "consultar")), db: Session = Depends(get_db)):
    return db.scalars(select(ChaveApi).where(ChaveApi.coligada_id == ctx.coligada.id)
                      .order_by(ChaveApi.id.desc())).all()


@router.post("/chaves", response_model=ChaveCriadaOut, status_code=201)
def criar_chave(dados: ChaveApiIn, ctx: Contexto = Depends(perm(SIS, "incluir")), db: Session = Depends(get_db)):
    """A credencial aparece uma única vez na resposta; depois só existe o hash."""
    sistema = db.get(SistemaExterno, dados.sistema_id)
    if sistema is None:
        raise HTTPException(404, "Sistema não encontrado")
    chave, credencial_clara = service.gerar_chave(
        db, sistema, dados.nome, ctx.coligada.id, dados.escopos, dados.filial_id, dados.ip_allowlist,
        dados.vigencia_inicio, dados.vigencia_fim, dados.limite_por_minuto)
    db.commit()
    db.refresh(chave)
    return {"chave": ChaveApiOut.model_validate(chave), "credencial": credencial_clara}


@router.post("/chaves/{id}/revogar", response_model=ChaveApiOut)
def revogar_chave(id: int, ctx: Contexto = Depends(perm(SIS, "alterar")), db: Session = Depends(get_db)):
    chave = db.get(ChaveApi, id)
    if chave is None or chave.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Credencial não encontrada")
    chave.ativa = False
    chave.revogada_em = datetime.now()
    db.commit()
    db.refresh(chave)
    return chave


# ---- administração: operações, eventos e monitor -------------------------------------

@router.get("/operacoes", response_model=list[OperacaoOut])
def listar_operacoes(estado: str | None = None, tipo: str | None = None, sistema_id: int | None = None,
                     limit: int = Query(200, le=2000), ctx: Contexto = Depends(perm(MON, "consultar")),
                     db: Session = Depends(get_db)):
    stmt = select(OperacaoIntegracao).where(OperacaoIntegracao.coligada_id == ctx.coligada.id)
    if estado:
        stmt = stmt.where(OperacaoIntegracao.estado == estado)
    if tipo:
        stmt = stmt.where(OperacaoIntegracao.tipo == tipo)
    if sistema_id:
        stmt = stmt.where(OperacaoIntegracao.sistema_id == sistema_id)
    return db.scalars(stmt.order_by(OperacaoIntegracao.id.desc()).limit(limit)).all()


@router.get("/operacoes/{id}")
def detalhar_operacao(id: int, ctx: Contexto = Depends(perm(MON, "consultar")), db: Session = Depends(get_db)):
    op = db.get(OperacaoIntegracao, id)
    if op is None or op.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Operação não encontrada")
    return {**OperacaoOut.model_validate(op).model_dump(), "payload": json.loads(op.payload)}


@router.post("/operacoes/{id}/reprocessar")
def reprocessar_operacao(id: int, ctx: Contexto = Depends(perm(MON, "reprocessar")),
                         db: Session = Depends(get_db)):
    """Retentativa idempotente de uma operação pendente por falta de cadastro, depois de corrigi-lo."""
    op = db.get(OperacaoIntegracao, id)
    if op is None or op.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Operação não encontrada")
    if op.estado not in ("PENDENTE", "ERRO", "REJEITADA"):
        raise RegraNegocio(f"Operação em {op.estado} não precisa de reprocessamento")
    from app.modules.integracoes import incidentes  # claude-2 — V10 F27: timeout exige consultar o destino
    incidentes.exigir_consulta(db, "OPERACAO", op.id)
    sistema = db.get(SistemaExterno, op.sistema_id)
    chave = db.get(ChaveApi, op.chave_id) if op.chave_id else None
    if sistema is None or chave is None:
        raise RegraNegocio("Sistema ou credencial da operação não existe mais")
    op.tentativas += 1
    payload = json.loads(op.payload)
    try:
        if op.tipo in ("TITULO_PAGAR", "TITULO_RECEBER"):
            inbound.criar_titulo(db, sistema, chave, TituloInboundIn.model_validate(payload), op,
                                 usuario_id=ctx.usuario.id)
        elif op.tipo == "REQUISICAO_COMPRA":
            inbound.criar_requisicao(db, sistema, chave, RequisicaoInboundIn.model_validate(payload), op,
                                     usuario_id=ctx.usuario.id)
        else:
            raise RegraNegocio(f"Reprocessamento não implementado para {op.tipo}")
    except inbound.ReferenciaPendente as exc:
        db.rollback()
        op = db.get(OperacaoIntegracao, id)
        service.pendenciar(db, op, str(exc))
        resolucao.registrar(db, op, exc)
        db.commit()
        return service.resposta(op)
    db.commit()
    return service.resposta(op)


@router.get("/eventos", response_model=list[EventoSaidaOut])
def listar_eventos(estado: str | None = None, limit: int = Query(200, le=2000),
                   ctx: Contexto = Depends(perm(MON, "consultar")), db: Session = Depends(get_db)):
    stmt = select(EventoSaida)
    if estado:
        stmt = stmt.where(EventoSaida.estado == estado)
    eventos = db.scalars(stmt.order_by(EventoSaida.id.desc()).limit(limit)).all()
    if ctx.usuario.admin:
        return eventos
    # claude-2 — pentest PT19: o outbox é de todas as empresas; o conteúdo (títulos, valores) só para o administrador
    return [{**{c.name: getattr(e, c.name) for c in e.__table__.columns}, "payload": "{}"} for e in eventos]


@router.post("/eventos/entregar")
def entregar(limite: int = Query(50, ge=1, le=500), ctx: Contexto = Depends(perm(MON, "reprocessar")),
             db: Session = Depends(get_db)):
    """Processa a fila do outbox. Sem transporte externo configurado, a entrega é registrada como simulada."""
    resultado = service.entregar_pendentes(db, limite)
    db.commit()
    return resultado


@router.post("/eventos/{id}/reenfileirar", response_model=EventoSaidaOut)
def reenfileirar(id: int, ctx: Contexto = Depends(perm(MON, "reprocessar")), db: Session = Depends(get_db)):
    evento = db.get(EventoSaida, id)
    if evento is None:
        raise HTTPException(404, "Evento não encontrado")
    service.reenfileirar(db, evento, ctx.usuario.nome)
    db.commit()
    db.refresh(evento)
    return evento


@router.get("/monitor")
def monitor(dias: int = Query(7, ge=1, le=365), sistema_id: int | None = None,
            ctx: Contexto = Depends(perm(MON, "consultar")), db: Session = Depends(get_db)):
    return service.monitor(db, ctx.coligada.id, datetime.now() - timedelta(days=dias), None, sistema_id)


@router.post("/conciliar")
def conciliar(dados: ConciliacaoIn, ctx: Contexto = Depends(perm(MON, "consultar")),
              db: Session = Depends(get_db)):
    """ERP-0338: o que a origem tem e o ERP não reconhece — e o contrário."""
    return service.conciliar(db, dados.sistema_id, dados.entidade, dados.ids_externos)


# ---- administração: webhooks e referências ------------------------------------------

@router.get("/webhooks", response_model=list[WebhookOut])
def listar_webhooks(ctx: Contexto = Depends(perm(SIS, "consultar")), db: Session = Depends(get_db)):
    return db.scalars(select(AssinaturaWebhook).order_by(AssinaturaWebhook.id)).all()


@router.post("/webhooks", response_model=WebhookOut, status_code=201)
def criar_webhook(dados: WebhookIn, ctx: Contexto = Depends(perm(SIS, "incluir")), db: Session = Depends(get_db)):
    if db.get(SistemaExterno, dados.sistema_id) is None:
        raise HTTPException(404, "Sistema não encontrado")
    valores = dados.model_dump()
    valores["eventos"] = ",".join(dados.eventos)
    a = AssinaturaWebhook(**valores)
    db.add(a)
    db.commit()
    db.refresh(a)
    return a


@router.delete("/webhooks/{id}", status_code=204)
def excluir_webhook(id: int, ctx: Contexto = Depends(perm(SIS, "excluir")), db: Session = Depends(get_db)):
    a = db.get(AssinaturaWebhook, id)
    if a is None:
        raise HTTPException(404, "Assinatura não encontrada")
    db.delete(a)
    db.commit()


@router.get("/referencias", response_model=list[ReferenciaOut])
def listar_referencias(sistema_id: int | None = None, entidade: str | None = None,
                       limit: int = Query(500, le=5000), ctx: Contexto = Depends(perm(SIS, "consultar")),
                       db: Session = Depends(get_db)):
    stmt = select(ReferenciaExterna)
    if sistema_id:
        stmt = stmt.where(ReferenciaExterna.sistema_id == sistema_id)
    if entidade:
        stmt = stmt.where(ReferenciaExterna.entidade == entidade)
    return db.scalars(stmt.order_by(ReferenciaExterna.id.desc()).limit(limit)).all()


@router.post("/referencias", response_model=ReferenciaOut, status_code=201)
def criar_referencia(dados: ReferenciaIn, ctx: Contexto = Depends(perm(SIS, "incluir")),
                     db: Session = Depends(get_db)):
    """Mapeia um identificador do sistema de origem para um registro interno (resolução cadastral)."""
    if db.get(SistemaExterno, dados.sistema_id) is None:
        raise HTTPException(404, "Sistema não encontrado")
    ref = service.vincular(db, dados.sistema_id, dados.entidade.upper(), dados.id_externo, dados.registro_id)
    db.commit()
    db.refresh(ref)
    return ref


# ---- API pública: solicitação de pagamento, webhook genérico e entrada mapeada --------------

def _processar(db: Session, cred: Credencial, tipo: str, idempotencia: str, payload: dict, external_id: str,
               executar) -> dict:
    """Registra a operação (idempotente), executa e devolve a confirmação explícita para a origem."""
    op, situacao = service.registrar(db, cred.sistema, cred.chave, tipo, idempotencia, payload, external_id)
    db.commit()
    if situacao == service.EM_CONFLITO:
        raise HTTPException(409, op.erro)
    if situacao == service.REAPROVEITADA:
        return service.resposta(op, True)
    try:
        executar(op)
    except inbound.ReferenciaPendente as exc:
        db.rollback()
        op = db.get(OperacaoIntegracao, op.id)
        service.pendenciar(db, op, str(exc))
        resolucao.registrar(db, op, exc)  # lane A — fila de resolução cadastral
        db.commit()
        return service.resposta(op)
    except RegraNegocio as exc:
        db.rollback()
        op = db.get(OperacaoIntegracao, op.id)
        service.rejeitar(db, op, str(exc))
        db.commit()
        raise
    db.commit()
    return service.resposta(op)


def _solicitacao_pagamento(dados: SolicitacaoPagamentoInboundIn, cred: Credencial, idempotency_key: str | None,
                           db: Session) -> dict:
    service.exigir_escopo(cred.chave, "financeiro.solicitacoes")
    return _processar(db, cred, "SOLICITACAO_PAGAMENTO", _idempotencia(idempotency_key, dados.externalId),
                      dados.model_dump(mode="json"), dados.externalId,
                      lambda op: inbound.criar_solicitacao_pagamento(db, cred.sistema, cred.chave, dados, op))


@publica.post("/financeiro/solicitacoes-pagamento", status_code=201)
def criar_solicitacao_pagamento(dados: SolicitacaoPagamentoInboundIn, cred: Credencial = Depends(credencial),
                                idempotency_key: str | None = Header(default=None), db: Session = Depends(get_db)):
    """Registra uma solicitação de pagamento para aprovação. Não cria título nem paga: a alçada decide."""
    return _solicitacao_pagamento(dados, cred, idempotency_key, db)


@publica.get("/financeiro/solicitacoes-pagamento/{id}")
def consultar_solicitacao_pagamento(id: int, cred: Credencial = Depends(credencial), db: Session = Depends(get_db)):
    from app.modules.portal import service as portal
    from app.modules.portal.models import Solicitacao
    vinculo = db.scalar(select(ReferenciaExterna).where(
        ReferenciaExterna.sistema_id == cred.sistema.id, ReferenciaExterna.entidade == "SOLICITACAO",
        ReferenciaExterna.registro_id == id))
    s = db.get(Solicitacao, id)
    if s is None or vinculo is None:
        raise HTTPException(404, "Solicitação não encontrada para este sistema")
    portal.sincronizar_aprovacao(db, s)
    db.commit()
    return {"id": s.id, "numero": s.numero, "externalId": vinculo.id_externo, "estado": s.estado,
            "valor": s.valor_estimado, "valorAprovado": s.valor_aprovado, "tituloId": s.titulo_financeiro_id,
            "motivoRecusa": s.motivo_recusa}


@publica.post("/entrada/{entidade}", status_code=201)
async def entrada_mapeada(entidade: Literal["TITULO_PAGAR", "TITULO_RECEBER", "SOLICITACAO_PAGAMENTO", "REQUISICAO"],
                          request: Request, cred: Credencial = Depends(credencial),
                          idempotency_key: str | None = Header(default=None), db: Session = Depends(get_db)):
    """O sistema de origem manda o JSON no leiaute dele; o mapeamento cadastrado monta o contrato do ERP."""
    try:
        origem = await request.json()
    except ValueError:
        raise RegraNegocio("Corpo precisa ser JSON") from None
    if not isinstance(origem, dict):
        raise RegraNegocio("Corpo precisa ser um objeto JSON")
    corpo = plataforma.aplicar_mapeamento(db, cred.sistema.id, entidade, origem)
    try:
        if entidade == "SOLICITACAO_PAGAMENTO":
            return _solicitacao_pagamento(SolicitacaoPagamentoInboundIn.model_validate(corpo), cred,
                                          idempotency_key, db)
        if entidade == "REQUISICAO":
            return criar_requisicao(RequisicaoInboundIn.model_validate(corpo), cred, idempotency_key, db)
        corpo.setdefault("tipo", "PAGAR" if entidade == "TITULO_PAGAR" else "RECEBER")
        return _criar_titulo(corpo["tipo"], TituloInboundIn.model_validate(corpo), cred, idempotency_key, db)
    except ValidationError as e:
        raise RegraNegocio("Depois do mapeamento o corpo não atende o contrato: " + "; ".join(
            f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}" for err in e.errors())) from None


@publica.post("/webhooks/{codigo}", status_code=202)
async def webhook_provedor(codigo: str, request: Request, x_assinatura: str | None = Header(default=None),
                           x_evento_id: str | None = Header(default=None), x_evento: str | None = Header(default=None),
                           db: Session = Depends(get_db)):
    """Recebe o evento de um provedor (banco, PSP, CRM) autenticado por HMAC-SHA256 do corpo com o segredo do
    sistema. Cada evento é registrado uma vez; o processamento é feito pelo módulo dono do evento."""
    sistema = db.scalar(select(SistemaExterno).where(SistemaExterno.codigo == codigo, SistemaExterno.ativo))
    if sistema is None:
        raise HTTPException(404, "Sistema não encontrado")
    corpo = await request.body()
    if not plataforma.validar_hmac(sistema, corpo, x_assinatura):
        raise HTTPException(401, "Assinatura HMAC inválida")
    try:
        payload = json.loads(corpo or b"{}")
    except ValueError:
        raise RegraNegocio("Corpo precisa ser JSON") from None
    evento_id = x_evento_id or (payload.get("id") if isinstance(payload, dict) else None)
    if not evento_id:
        raise RegraNegocio("Informe o identificador do evento (X-Evento-Id ou campo id)")
    tipo = x_evento or (payload.get("tipo") if isinstance(payload, dict) else None) or "evento"
    registro, repetido = service.receber_webhook(db, sistema, str(evento_id), str(tipo)[:50],
                                                 payload if isinstance(payload, dict) else {"dados": payload},
                                                 None, None)
    registro.assinatura_valida = True
    db.commit()
    return {"id": registro.id, "evento": evento_id, "repetido": repetido, "estado": registro.estado}


# ---- administração: catálogo, versões, contrato, credenciais, mapeamentos e webhooks --------

class VersaoIn(BaseModel):
    metodo: Literal["GET", "POST", "PUT", "DELETE"]
    rota: str = Field(min_length=5, max_length=200)
    estado: Literal["ATIVA", "DEPRECIADA", "DESATIVADA"]
    desligar_em: date | None = None
    substituta: str | None = Field(default=None, max_length=200)
    observacao: str | None = Field(default=None, max_length=255)


class TesteContratoIn(BaseModel):
    metodo: Literal["GET", "POST", "PUT", "DELETE"] = "POST"
    rota: str
    payload: dict = {}


class RotacaoIn(BaseModel):
    dias_transicao: int = Field(default=7, ge=0, le=90)


class MapeamentoIn(BaseModel):
    sistema_id: int
    entidade: Literal["TITULO_PAGAR", "TITULO_RECEBER", "SOLICITACAO_PAGAMENTO", "REQUISICAO"]
    campo_origem: str | None = Field(default=None, max_length=120)
    campo_destino: str = Field(min_length=1, max_length=80)
    transformacao: Literal["NENHUMA", "MAIUSCULA", "MINUSCULA", "DIGITOS", "DATA_BR", "DECIMAL_BR", "FIXO",
                           "DEPARA", "PADRAO"] = "NENHUMA"
    parametro: str | None = Field(default=None, max_length=500)
    obrigatorio: bool = False
    ordem: int = 0


class MapeamentoOut(MapeamentoIn, OrmModel):
    id: int


class TesteMapeamentoIn(BaseModel):
    sistema_id: int
    entidade: Literal["TITULO_PAGAR", "TITULO_RECEBER", "SOLICITACAO_PAGAMENTO", "REQUISICAO"]
    payload: dict


class WebhookAlterarIn(BaseModel):
    url: str = Field(min_length=8, max_length=300, pattern=r"^https://")
    eventos: list[str] = Field(min_length=1)
    timeout_segundos: int = Field(default=10, ge=1, le=120)
    max_tentativas: int = Field(default=5, ge=1, le=20)
    ativa: bool = True


class SegredoWebhookIn(BaseModel):
    segredo: str = Field(min_length=16, max_length=120)


@router.get("/catalogo")
def catalogo_api(ctx: Contexto = Depends(perm(SIS, "consultar")), db: Session = Depends(get_db)):
    """Rotas da API pública com versão, estado, escopo exigido e contrato (campos e obrigatórios)."""
    return plataforma.catalogo(db)


@router.put("/catalogo/versao")
def definir_versao(dados: VersaoIn, ctx: Contexto = Depends(perm(SIS, "alterar")), db: Session = Depends(get_db)):
    v = plataforma.definir_versao(db, dados.metodo, dados.rota, dados.estado, dados.desligar_em, dados.substituta,
                                  dados.observacao)
    db.commit()
    return {"metodo": v.metodo, "rota": v.rota, "estado": v.estado, "desligar_em": v.desligar_em}


@router.post("/contratos/testar")
def testar_contrato(dados: TesteContratoIn, ctx: Contexto = Depends(perm(SIS, "consultar"))):
    """Confere um corpo contra o contrato publicado sem executar nada (homologação do integrador)."""
    return plataforma.testar_contrato(dados.metodo, dados.rota, dados.payload)


@router.post("/chaves/{id}/rotacionar", response_model=ChaveCriadaOut, status_code=201)
def rotacionar_chave(id: int, dados: RotacaoIn, ctx: Contexto = Depends(perm(SIS, "alterar")),
                     db: Session = Depends(get_db)):
    """Nova credencial com o mesmo escopo; a antiga continua valendo só durante a transição."""
    chave = db.get(ChaveApi, id)
    if chave is None or chave.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Credencial não encontrada")
    nova, clara = plataforma.rotacionar(db, chave, dados.dias_transicao)
    db.commit()
    db.refresh(nova)
    return {"chave": ChaveApiOut.model_validate(nova), "credencial": clara}


@router.put("/sistemas/{id}/segredo-webhook", response_model=SistemaOut)
def definir_segredo_webhook(id: int, dados: SegredoWebhookIn, ctx: Contexto = Depends(perm(SIS, "alterar")),
                            db: Session = Depends(get_db)):
    s = db.get(SistemaExterno, id)
    if s is None:
        raise HTTPException(404, "Sistema não encontrado")
    s.segredo_webhook = dados.segredo
    db.commit()
    db.refresh(s)
    return s


@router.get("/mapeamentos", response_model=list[MapeamentoOut])
def listar_mapeamentos(sistema_id: int | None = None, entidade: str | None = None,
                       ctx: Contexto = Depends(perm(SIS, "consultar")), db: Session = Depends(get_db)):
    st = select(MapeamentoCampo)
    if sistema_id:
        st = st.where(MapeamentoCampo.sistema_id == sistema_id)
    if entidade:
        st = st.where(MapeamentoCampo.entidade == entidade)
    return db.scalars(st.order_by(MapeamentoCampo.sistema_id, MapeamentoCampo.entidade, MapeamentoCampo.ordem,
                                  MapeamentoCampo.id)).all()


@router.post("/mapeamentos", response_model=MapeamentoOut, status_code=201)
def criar_mapeamento(dados: MapeamentoIn, ctx: Contexto = Depends(perm(SIS, "incluir")), db: Session = Depends(get_db)):
    if db.get(SistemaExterno, dados.sistema_id) is None:
        raise HTTPException(404, "Sistema não encontrado")
    if dados.transformacao not in ("FIXO", "PADRAO") and not dados.campo_origem:
        raise RegraNegocio("Informe o campo de origem (ou use valor FIXO)")
    m = MapeamentoCampo(**dados.model_dump())
    db.add(m)
    db.commit()
    db.refresh(m)
    return m


@router.put("/mapeamentos/{id}", response_model=MapeamentoOut)
def alterar_mapeamento(id: int, dados: MapeamentoIn, ctx: Contexto = Depends(perm(SIS, "alterar")),
                       db: Session = Depends(get_db)):
    m = db.get(MapeamentoCampo, id)
    if m is None:
        raise HTTPException(404, "Mapeamento não encontrado")
    for campo, valor in dados.model_dump().items():
        setattr(m, campo, valor)
    db.commit()
    db.refresh(m)
    return m


@router.delete("/mapeamentos/{id}", status_code=204)
def excluir_mapeamento(id: int, ctx: Contexto = Depends(perm(SIS, "excluir")), db: Session = Depends(get_db)):
    m = db.get(MapeamentoCampo, id)
    if m is None:
        raise HTTPException(404, "Mapeamento não encontrado")
    db.delete(m)
    db.commit()


@router.post("/mapeamentos/testar")
def testar_mapeamento(dados: TesteMapeamentoIn, ctx: Contexto = Depends(perm(SIS, "consultar")),
                      db: Session = Depends(get_db)):
    """Mostra o corpo que o ERP montaria e se ele atende o contrato da entidade."""
    corpo = plataforma.aplicar_mapeamento(db, dados.sistema_id, dados.entidade, dados.payload)
    rota = {"TITULO_PAGAR": "/api/v1/financeiro/titulos-pagar", "TITULO_RECEBER": "/api/v1/financeiro/titulos-receber",
            "SOLICITACAO_PAGAMENTO": "/api/v1/financeiro/solicitacoes-pagamento",
            "REQUISICAO": "/api/v1/compras/requisicoes"}[dados.entidade]
    if dados.entidade.startswith("TITULO"):
        corpo.setdefault("tipo", "PAGAR" if dados.entidade == "TITULO_PAGAR" else "RECEBER")
    return {"corpo": corpo, **plataforma.testar_contrato("POST", rota, corpo)}


@router.put("/webhooks/{id}", response_model=WebhookOut)
def alterar_webhook(id: int, dados: WebhookAlterarIn, ctx: Contexto = Depends(perm(SIS, "alterar")),
                    db: Session = Depends(get_db)):
    a = db.get(AssinaturaWebhook, id)
    if a is None:
        raise HTTPException(404, "Assinatura não encontrada")
    a.url, a.eventos = dados.url, ",".join(dados.eventos)
    a.timeout_segundos, a.max_tentativas, a.ativa = dados.timeout_segundos, dados.max_tentativas, dados.ativa
    db.commit()
    db.refresh(a)
    return a


@router.post("/webhooks/{id}/testar")
def testar_webhook(id: int, ctx: Contexto = Depends(perm(SIS, "alterar")), db: Session = Depends(get_db)):
    """Enfileira um evento `teste.ping` para a assinatura; a entrega segue o mesmo caminho (HMAC, retentativa)."""
    a = db.get(AssinaturaWebhook, id)
    if a is None:
        raise HTTPException(404, "Assinatura não encontrada")
    e = service.publicar(db, "teste.ping", f"WEBHOOK:{a.id}", {"assinatura": a.id, "em": datetime.now()})
    db.commit()
    return {"evento_id": e.id, "estado": e.estado}


@router.get("/webhooks-recebidos")
def listar_webhooks_recebidos(sistema_id: int | None = None, limit: int = Query(200, le=2000),
                              ctx: Contexto = Depends(perm(MON, "consultar")), db: Session = Depends(get_db)):
    st = select(WebhookRecebido)
    if sistema_id:
        st = st.where(WebhookRecebido.sistema_id == sistema_id)
    return [{"id": w.id, "sistema_id": w.sistema_id, "evento": w.evento_externo_id, "tipo": w.tipo,
             "assinatura_valida": w.assinatura_valida, "estado": w.estado, "efeito": w.efeito,
             "recebido_em": w.recebido_em, "processado_em": w.processado_em, "valor": w.valor}
            for w in db.scalars(st.order_by(WebhookRecebido.id.desc()).limit(limit))]


# ---- claude-2 — V10: reações internas aos eventos (o outbox passa a disparar ações dentro do ERP) ----------

from app.modules.integracoes import reacoes as reacoes_internas  # noqa: E402


@router.get("/reacoes")
def listar_reacoes(estado: str | None = None, reacao: str | None = None, limit: int = Query(200, le=2000),
                   ctx: Contexto = Depends(perm(MON, "consultar")), db: Session = Depends(get_db)):
    """Reações registradas (o que cada evento dispara) e as últimas execuções, para o monitor."""
    E = reacoes_internas.ExecucaoReacao
    st = select(E)
    if estado:
        st = st.where(E.estado == estado)
    if reacao:
        st = st.where(E.reacao == reacao)
    return {
        "registradas": [{"evento": r.evento, "reacao": r.nome, "descricao": r.descricao}
                        for r in sorted(reacoes_internas.carregar().values(), key=lambda x: (x.evento, x.nome))],
        "execucoes": [{"id": e.id, "evento_id": e.evento_id, "evento": e.evento_tipo, "reacao": e.reacao,
                       "estado": e.estado, "tentativas": e.tentativas, "proxima_tentativa": e.proxima_tentativa,
                       "resultado": e.resultado, "atualizado_em": e.atualizado_em}
                      for e in db.scalars(st.order_by(E.id.desc()).limit(limit))],
    }


@router.post("/reacoes/processar")
def processar_reacoes(ctx: Contexto = Depends(perm(MON, "reprocessar")), db: Session = Depends(get_db)):
    r = reacoes_internas.processar_reacoes(db)
    db.commit()
    return r


@router.post("/reacoes/{id}/reprocessar")
def reprocessar_reacao(id: int, ctx: Contexto = Depends(perm(MON, "reprocessar")), db: Session = Depends(get_db)):
    ex = reacoes_internas.reprocessar(db, id)
    db.commit()
    return {"id": ex.id, "estado": ex.estado, "tentativas": ex.tentativas, "resultado": ex.resultado}
