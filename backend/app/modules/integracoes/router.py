"""Rotas de integração: a API pública v1 (chave de API) e a administração (sessão de usuário)."""
import json
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.integracoes import inbound, service
from app.modules.integracoes.models import (
    AssinaturaWebhook, ChaveApi, EventoSaida, OperacaoIntegracao, ReferenciaExterna, SistemaExterno,
)
from app.modules.integracoes.schemas import (
    ChaveApiIn, ChaveApiOut, ChaveCriadaOut, ConciliacaoIn, EventoSaidaOut, OperacaoOut, ReferenciaIn,
    ReferenciaOut, RequisicaoInboundIn, SistemaIn, SistemaOut, TituloInboundIn, WebhookIn, WebhookOut,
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


def credencial(request: Request, x_api_key: str | None = Header(default=None),
               db: Session = Depends(get_db)) -> Credencial:
    ip = request.client.host if request.client else None
    sistema, chave = service.autenticar(db, x_api_key, ip)
    db.commit()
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
        inbound.criar_titulo(db, cred.sistema, cred.chave, dados, op)
    except inbound.ReferenciaPendente as exc:
        db.rollback()
        op = db.get(OperacaoIntegracao, op.id)
        service.pendenciar(db, op, str(exc))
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
        inbound.criar_requisicao(db, cred.sistema, cred.chave, dados, op, usuario_id=1)
    except inbound.ReferenciaPendente as exc:
        db.rollback()
        op = db.get(OperacaoIntegracao, op.id)
        service.pendenciar(db, op, str(exc))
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
    return db.scalars(stmt.order_by(EventoSaida.id.desc()).limit(limit)).all()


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
