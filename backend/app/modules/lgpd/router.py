from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.database import get_db
from app.modules.core.models import Usuario
from app.modules.seguranca.models import UsuarioAcesso
from app.modules.seguranca.service import Contexto, get_ctx, perm
from . import anonimizacao, compliance, service
from .schemas import (AcaoIn, AtendimentoIn, ConsentimentoEdicao, ConsentimentoIn,
                      IncidenteEdicao, IncidenteIn, ProvidenciaIn, SolicitacaoEdicao,
                      SolicitacaoIn, TratamentoEdicao, TratamentoIn)
from .schemas_compliance import (AuditoriaEdicao, AuditoriaIn, BaseLegalEdicao, BaseLegalIn, CienciaIn,
                                 DecisaoTerceiroIn, DueDiligenceEdicao, DueDiligenceIn, ExecucaoIn,
                                 OperadorEdicao, OperadorIn, RegraRetencaoEdicao, RegraRetencaoIn,
                                 ResultadoTesteIn, RipdEdicao, RipdIn)

router = APIRouter(prefix="/lgpd", tags=["Privacidade e LGPD"])

RECURSOS = {"tratamentos": "LGPD_TRATAMENTOS", "consentimentos": "LGPD_CONSENTIMENTOS",
            "solicitacoes": "LGPD_SOLICITACOES", "incidentes": "LGPD_INCIDENTES", "bases": "LGPD_BASES",
            "operadores": "LGPD_OPERADORES", "retencao": "LGPD_RETENCAO", "ripds": "LGPD_RIPD",
            "auditorias": "LGPD_AUDITORIAS", "terceiros": "LGPD_TERCEIROS"}


def _salvar(db, entidade, operacao):
    try:
        obj = operacao()
        db.commit()
        return compliance.saida(db, entidade, obj)
    except StaleDataError:
        db.rollback()
        raise HTTPException(409, "O registro foi alterado. Atualize antes de decidir.") from None


def _colecao(entidade, recurso, entrada, edicao):
    """Mesmas operações de cadastro, com contratos e permissões próprios por entidade."""
    novo = entidade in compliance.MODELOS
    modelo = compliance.MODELOS[entidade] if novo else service.MODELOS[entidade]

    def listar(estado: str | None = None, limit: int = Query(200, ge=1, le=1000),
               ctx: Contexto = Depends(perm(recurso, "consultar")), db: Session = Depends(get_db)):
        stmt = select(modelo).where(modelo.coligada_id == ctx.coligada.id)
        if estado:
            stmt = stmt.where(modelo.estado == estado)
        return [compliance.saida(db, entidade, o, detalhe=False)
                for o in db.scalars(stmt.order_by(modelo.id.desc()).limit(limit))]

    def obter(id: int, ctx: Contexto = Depends(perm(recurso, "consultar")), db: Session = Depends(get_db)):
        return compliance.saida(db, entidade, compliance.obter(db, entidade, id, ctx.coligada.id))

    def criar(dados: entrada, ctx: Contexto = Depends(perm(recurso, "incluir")),
              db: Session = Depends(get_db)):
        funcao = compliance.criar if novo else service.criar
        return _salvar(db, entidade, lambda: funcao(db, entidade, dados, ctx.coligada.id, ctx.usuario.id))

    def editar(id: int, dados: edicao, ctx: Contexto = Depends(perm(recurso, "alterar")),
               db: Session = Depends(get_db)):
        obj = compliance.obter(db, entidade, id, ctx.coligada.id)
        funcao = compliance.editar if novo else service.editar
        return _salvar(db, entidade, lambda: funcao(db, entidade, obj, dados, ctx.usuario.id))

    router.add_api_route(f"/{entidade}", listar, methods=["GET"], name=f"listar_lgpd_{entidade}")
    router.add_api_route(f"/{entidade}/{{id}}", obter, methods=["GET"], name=f"obter_lgpd_{entidade}")
    router.add_api_route(f"/{entidade}", criar, methods=["POST"], status_code=201, name=f"criar_lgpd_{entidade}")
    router.add_api_route(f"/{entidade}/{{id}}", editar, methods=["PUT"], name=f"editar_lgpd_{entidade}")


@router.get("/retencao-catalogo")
def catalogo_retencao(ctx: Contexto = Depends(perm("LGPD_RETENCAO", "consultar"))):
    return {"campos": compliance.CAMPOS_ANONIMIZAVEIS, "evento_inicio": compliance.EVENTO_INICIO,
            "identificacao": compliance.IDENTIFICACAO}


@router.get("/usuarios-elegiveis")
def usuarios_elegiveis(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """Usuários da empresa para designar validador, encarregado e responsáveis (exige algum acesso à LGPD)."""
    if not any(ctx.pode(r, "consultar") for r in RECURSOS.values()):
        raise HTTPException(403, "Sem permissão em privacidade e compliance")
    stmt = select(Usuario).where(Usuario.ativo, or_(Usuario.admin, Usuario.id.in_(
        select(UsuarioAcesso.usuario_id).where(UsuarioAcesso.coligada_id == ctx.coligada.id))))
    return [{"id": u.id, "nome": u.nome} for u in db.scalars(stmt.order_by(Usuario.nome))]


@router.get("/terceiros-questionario")
def questionario(ctx: Contexto = Depends(perm("LGPD_TERCEIROS", "consultar"))):
    return [{"chave": k, "pergunta": p[0], "resposta_de_risco": p[1], "peso": p[2]}
            for k, p in compliance.PERGUNTAS.items()]


_colecao("tratamentos", "LGPD_TRATAMENTOS", TratamentoIn, TratamentoEdicao)
_colecao("consentimentos", "LGPD_CONSENTIMENTOS", ConsentimentoIn, ConsentimentoEdicao)
_colecao("solicitacoes", "LGPD_SOLICITACOES", SolicitacaoIn, SolicitacaoEdicao)
_colecao("incidentes", "LGPD_INCIDENTES", IncidenteIn, IncidenteEdicao)
_colecao("bases", "LGPD_BASES", BaseLegalIn, BaseLegalEdicao)
_colecao("operadores", "LGPD_OPERADORES", OperadorIn, OperadorEdicao)
_colecao("retencao", "LGPD_RETENCAO", RegraRetencaoIn, RegraRetencaoEdicao)
_colecao("ripds", "LGPD_RIPD", RipdIn, RipdEdicao)
_colecao("auditorias", "LGPD_AUDITORIAS", AuditoriaIn, AuditoriaEdicao)
_colecao("terceiros", "LGPD_TERCEIROS", DueDiligenceIn, DueDiligenceEdicao)


def _acao(db, ctx, entidade, id, funcao, dados, *args):
    obj = compliance.obter(db, entidade, id, ctx.coligada.id)
    return _salvar(db, entidade, lambda: funcao(db, obj, *args, dados, ctx.usuario.id))


# ---- inventário, consentimentos, solicitações e incidentes (ERP-0406 a 0408, 0411) ----------------------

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


# ---- evidências (incidentes, operadores, RIPD, auditorias, terceiros, bases) -----------------------------

def _evidencias(entidade, recurso):
    async def enviar(id: int, arquivo: UploadFile = File(...), evento: str = Form(...),
                     ctx: Contexto = Depends(perm(recurso, "alterar")), db: Session = Depends(get_db)):
        obj = compliance.obter(db, entidade, id, ctx.coligada.id)
        try:
            conteudo = await arquivo.read(compliance.LIMITE_ARQUIVO + 1)
        finally:
            await arquivo.close()
        compliance.adicionar_evidencia(db, entidade, obj, ctx.usuario.id, arquivo.filename, conteudo, evento)
        db.commit()
        return compliance.saida(db, entidade, obj)

    def baixar(id: int, evidencia_id: int, ctx: Contexto = Depends(perm(recurso, "consultar")),
               db: Session = Depends(get_db)):
        obj = compliance.obter(db, entidade, id, ctx.coligada.id)
        ev = compliance.conteudo_evidencia(db, entidade, obj, evidencia_id)
        return Response(ev.conteudo, media_type="application/octet-stream", headers={
            "Content-Disposition": f'attachment; filename="{quote(ev.nome, safe="")}"',
            "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store", "X-Content-SHA256": ev.sha256})

    router.add_api_route(f"/{entidade}/{{id}}/evidencias", enviar, methods=["POST"], status_code=201,
                         name=f"evidencia_lgpd_{entidade}")
    router.add_api_route(f"/{entidade}/{{id}}/evidencias/{{evidencia_id}}/arquivo", baixar, methods=["GET"],
                         name=f"baixar_evidencia_lgpd_{entidade}")


for _entidade in compliance.COM_EVIDENCIAS:
    _evidencias(_entidade, RECURSOS[_entidade])


# ---- 0409 bases legais ---------------------------------------------------------------------------------

@router.post("/bases/{id}/enviar")
def enviar_base(id: int, dados: AcaoIn, ctx: Contexto = Depends(perm("LGPD_BASES", "alterar")),
                db: Session = Depends(get_db)):
    return _acao(db, ctx, "bases", id, compliance.transicao_base, dados, "enviar")


@router.post("/bases/{id}/{acao}")
def decidir_base(id: int, acao: Literal["validar", "devolver", "revogar"], dados: AcaoIn,
                 ctx: Contexto = Depends(perm("LGPD_BASES", "validar")), db: Session = Depends(get_db)):
    return _acao(db, ctx, "bases", id, compliance.transicao_base, dados, acao)


# ---- 0410 operadores -----------------------------------------------------------------------------------

@router.post("/operadores/{id}/{acao}")
def operador_estado(id: int, acao: Literal["ativar", "suspender", "encerrar"], dados: AcaoIn,
                    ctx: Contexto = Depends(perm("LGPD_OPERADORES", "ativar")), db: Session = Depends(get_db)):
    return _acao(db, ctx, "operadores", id, compliance.transicao_operador, dados, acao)


# ---- 0412 retenção e anonimização ------------------------------------------------------------------------

@router.post("/retencao/{id}/simular")
def simular(id: int, dados: AcaoIn, ctx: Contexto = Depends(perm("LGPD_RETENCAO", "executar")),
            db: Session = Depends(get_db)):
    return _acao(db, ctx, "retencao", id, lambda db, obj, d, u: (anonimizacao.simular(db, obj, d, u), obj)[1], dados)


@router.post("/retencao/{id}/executar")
def executar(id: int, dados: ExecucaoIn, ctx: Contexto = Depends(perm("LGPD_RETENCAO", "executar")),
             db: Session = Depends(get_db)):
    return _acao(db, ctx, "retencao", id, lambda db, obj, d, u: (anonimizacao.executar(db, obj, d, u), obj)[1],
                 dados)


@router.post("/retencao/{id}/{acao}")
def regra_estado(id: int, acao: Literal["ativar", "inativar"], dados: AcaoIn,
                 ctx: Contexto = Depends(perm("LGPD_RETENCAO", "ativar")), db: Session = Depends(get_db)):
    return _acao(db, ctx, "retencao", id, compliance.transicao_regra, dados, acao)


# ---- 0413 RIPD -------------------------------------------------------------------------------------------

@router.post("/ripds/{id}/parecer")
def parecer(id: int, dados: AcaoIn, ctx: Contexto = Depends(perm("LGPD_RIPD", "parecer")),
            db: Session = Depends(get_db)):
    return _acao(db, ctx, "ripds", id, compliance.transicao_ripd, dados, "parecer")


@router.post("/ripds/{id}/{acao}")
def ripd_estado(id: int, acao: Literal["enviar", "revisar", "aprovar", "reprovar"], dados: AcaoIn,
                ctx: Contexto = Depends(perm("LGPD_RIPD", "consultar")), db: Session = Depends(get_db)):
    ctx.exigir("LGPD_RIPD", "aprovar" if acao in ("aprovar", "reprovar") else "alterar")
    return _acao(db, ctx, "ripds", id, compliance.transicao_ripd, dados, acao)


# ---- 0414 auditoria de compliance ------------------------------------------------------------------------

@router.post("/auditorias/{id}/testes/{teste_id}/resultado")
def resultado_teste(id: int, teste_id: str, dados: ResultadoTesteIn,
                    ctx: Contexto = Depends(perm("LGPD_AUDITORIAS", "executar")), db: Session = Depends(get_db)):
    return _acao(db, ctx, "auditorias", id, compliance.registrar_teste, dados, teste_id)


@router.post("/auditorias/{id}/testes/{teste_id}/remediar")
def remediar(id: int, teste_id: str, dados: AcaoIn,
             ctx: Contexto = Depends(perm("LGPD_AUDITORIAS", "executar")), db: Session = Depends(get_db)):
    return _acao(db, ctx, "auditorias", id, compliance.remediar_teste, dados, teste_id)


@router.post("/auditorias/{id}/{acao}")
def auditoria_estado(id: int, acao: Literal["iniciar", "remediacao", "concluir", "cancelar"], dados: AcaoIn,
                     ctx: Contexto = Depends(perm("LGPD_AUDITORIAS", "consultar")), db: Session = Depends(get_db)):
    ctx.exigir("LGPD_AUDITORIAS", {"concluir": "concluir", "cancelar": "alterar"}.get(acao, "executar"))
    return _acao(db, ctx, "auditorias", id, compliance.transicao_auditoria, dados, acao)


# ---- 0415 due diligence de terceiros ---------------------------------------------------------------------

@router.post("/terceiros/{id}/ciencia")
def ciencia(id: int, dados: CienciaIn, ctx: Contexto = Depends(perm("LGPD_TERCEIROS", "alterar")),
            db: Session = Depends(get_db)):
    return _acao(db, ctx, "terceiros", id, compliance.registrar_ciencia, dados)


@router.post("/terceiros/{id}/{acao}")
def terceiro_estado(id: int, acao: Literal["enviar", "reavaliar", "aprovar", "reprovar"], dados: DecisaoTerceiroIn,
                    ctx: Contexto = Depends(perm("LGPD_TERCEIROS", "consultar")), db: Session = Depends(get_db)):
    ctx.exigir("LGPD_TERCEIROS", "aprovar" if acao in ("aprovar", "reprovar") else "alterar")
    return _acao(db, ctx, "terceiros", id, compliance.transicao_terceiro, dados, acao)
