from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.database import get_db
from app.modules.seguranca.service import Contexto, perm
from . import service
from .schemas import (AcaoIn, AtendimentoIn, ConsentimentoEdicao, ConsentimentoIn,
                      IncidenteEdicao, IncidenteIn, ProvidenciaIn, SolicitacaoEdicao,
                      SolicitacaoIn, TratamentoEdicao, TratamentoIn)

router = APIRouter(prefix="/lgpd", tags=["Privacidade e LGPD"])


def _salvar(db, entidade, operacao):
    try:
        obj = operacao()
        db.commit()
        return service.saida(db, entidade, obj)
    except StaleDataError:
        db.rollback()
        raise HTTPException(409, "O registro foi alterado. Atualize antes de decidir.") from None


def _colecao(entidade, recurso, entrada, edicao):
    """Mesmas operações de cadastro, com contratos e permissões próprios por entidade."""
    modelo = service.MODELOS[entidade]

    def listar(estado: str | None = None, limit: int = Query(200, ge=1, le=1000),
               ctx: Contexto = Depends(perm(recurso, "consultar")), db: Session = Depends(get_db)):
        stmt = select(modelo).where(modelo.coligada_id == ctx.coligada.id)
        if estado:
            stmt = stmt.where(modelo.estado == estado)
        return [service.saida(db, entidade, o, detalhe=False)
                for o in db.scalars(stmt.order_by(modelo.id.desc()).limit(limit))]

    def obter(id: int, ctx: Contexto = Depends(perm(recurso, "consultar")), db: Session = Depends(get_db)):
        return service.saida(db, entidade, service.obter(db, entidade, id, ctx.coligada.id))

    def criar(dados: entrada, ctx: Contexto = Depends(perm(recurso, "incluir")),
              db: Session = Depends(get_db)):
        return _salvar(db, entidade, lambda: service.criar(db, entidade, dados,
                                                          ctx.coligada.id, ctx.usuario.id))

    def editar(id: int, dados: edicao, ctx: Contexto = Depends(perm(recurso, "alterar")),
               db: Session = Depends(get_db)):
        obj = service.obter(db, entidade, id, ctx.coligada.id)
        return _salvar(db, entidade, lambda: service.editar(db, entidade, obj, dados, ctx.usuario.id))

    router.add_api_route(f"/{entidade}", listar, methods=["GET"], name=f"listar_lgpd_{entidade}")
    router.add_api_route(f"/{entidade}/{{id}}", obter, methods=["GET"], name=f"obter_lgpd_{entidade}")
    router.add_api_route(f"/{entidade}", criar, methods=["POST"], status_code=201, name=f"criar_lgpd_{entidade}")
    router.add_api_route(f"/{entidade}/{{id}}", editar, methods=["PUT"], name=f"editar_lgpd_{entidade}")


_colecao("tratamentos", "LGPD_TRATAMENTOS", TratamentoIn, TratamentoEdicao)
_colecao("consentimentos", "LGPD_CONSENTIMENTOS", ConsentimentoIn, ConsentimentoEdicao)
_colecao("solicitacoes", "LGPD_SOLICITACOES", SolicitacaoIn, SolicitacaoEdicao)
_colecao("incidentes", "LGPD_INCIDENTES", IncidenteIn, IncidenteEdicao)


def _acao(db, ctx, entidade, id, funcao, dados, *args):
    obj = service.obter(db, entidade, id, ctx.coligada.id)
    return _salvar(db, entidade, lambda: funcao(db, obj, *args, dados, ctx.usuario.id))


@router.post("/tratamentos/{id}/ativar")
def ativar(id: int, dados: AcaoIn, ctx: Contexto = Depends(perm("LGPD_TRATAMENTOS", "ativar")),
           db: Session = Depends(get_db)):
    return _acao(db, ctx, "tratamentos", id, service.transicao_tratamento, dados, "ativar")


@router.post("/tratamentos/{id}/inativar")
def inativar(id: int, dados: AcaoIn, ctx: Contexto = Depends(perm("LGPD_TRATAMENTOS", "ativar")),
             db: Session = Depends(get_db)):
    return _acao(db, ctx, "tratamentos", id, service.transicao_tratamento, dados, "inativar")


@router.post("/consentimentos/{id}/conceder")
def conceder(id: int, dados: AcaoIn, ctx: Contexto = Depends(perm("LGPD_CONSENTIMENTOS", "conceder")),
             db: Session = Depends(get_db)):
    return _acao(db, ctx, "consentimentos", id, service.transicao_consentimento, dados, "conceder")


@router.post("/consentimentos/{id}/revogar")
def revogar(id: int, dados: AcaoIn, ctx: Contexto = Depends(perm("LGPD_CONSENTIMENTOS", "revogar")),
            db: Session = Depends(get_db)):
    return _acao(db, ctx, "consentimentos", id, service.transicao_consentimento, dados, "revogar")


@router.post("/solicitacoes/{id}/triar")
def triar(id: int, dados: AcaoIn, ctx: Contexto = Depends(perm("LGPD_SOLICITACOES", "triar")),
          db: Session = Depends(get_db)):
    return _acao(db, ctx, "solicitacoes", id, service.triar, dados)


@router.post("/solicitacoes/{id}/providencias")
def providencia(id: int, dados: ProvidenciaIn, ctx: Contexto = Depends(perm("LGPD_SOLICITACOES", "alterar")),
                db: Session = Depends(get_db)):
    return _acao(db, ctx, "solicitacoes", id, service.adicionar_providencia, dados)


@router.post("/solicitacoes/{id}/providencias/{providencia_id}/concluir")
def concluir_providencia(id: int, providencia_id: str, dados: AcaoIn,
                         ctx: Contexto = Depends(perm("LGPD_SOLICITACOES", "alterar")),
                         db: Session = Depends(get_db)):
    return _acao(db, ctx, "solicitacoes", id, service.concluir_providencia, dados, providencia_id)


@router.post("/solicitacoes/{id}/atender")
def atender(id: int, dados: AtendimentoIn, ctx: Contexto = Depends(perm("LGPD_SOLICITACOES", "atender")),
            db: Session = Depends(get_db)):
    return _acao(db, ctx, "solicitacoes", id, service.atender, dados)


@router.post("/incidentes/{id}/conter")
def conter(id: int, dados: AcaoIn, ctx: Contexto = Depends(perm("LGPD_INCIDENTES", "conter")),
           db: Session = Depends(get_db)):
    return _acao(db, ctx, "incidentes", id, service.transicao_incidente, dados, "conter")


@router.post("/incidentes/{id}/encerrar")
def encerrar(id: int, dados: AcaoIn, ctx: Contexto = Depends(perm("LGPD_INCIDENTES", "encerrar")),
             db: Session = Depends(get_db)):
    return _acao(db, ctx, "incidentes", id, service.transicao_incidente, dados, "encerrar")
