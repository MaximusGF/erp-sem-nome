"""Rotas de segurança e identidades (Atlas ERP-0358 a ERP-0368)."""
from app.download_seguro import linha_segura
import csv
import io
import secrets
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from app.modules.seguranca.service import alcance_global as _alcance_global  # claude-2 — pentest PT08
from fastapi.responses import Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import relogio
from app.common import RegraNegocio
from app.database import get_db
from app.modules.core.models import Usuario
from app.modules.seguranca import autenticacao as aut
from app.modules.seguranca import governanca as gov
from app.modules.seguranca.identidades_models import (
    AcessoTemporario, AcaoIncidente, CampanhaRevisao, ConflitoSod, CredencialTecnica, Desligamento, Dispositivo,
    ExcecaoPolitica, ExcecaoSod, HistoricoConcessao, IdentidadeExterna, IncidenteSeguranca, ItemRevisao,
    LogImutavel, MapeamentoClaim, PoliticaAcesso, ProvedorIdentidade, RegraSod, SessaoDetalhe, SolicitacaoAcesso,
)
from app.modules.seguranca.models import Auditoria, Perfil, Sessao
from app.modules.seguranca.recursos import SISTEMAS
from app.modules.seguranca.service import Contexto, perm
from app.modules.seguranca.totp import cifrar
from app.security import agora, criar_sessao, get_current_user, get_user_qualquer_escopo

router = APIRouter(tags=["Segurança e identidades"])
AMBIENTES = Literal["PRODUCAO", "HOMOLOGACAO", "DESENVOLVIMENTO"]


def serial(obj, *relacoes: str, excluir: tuple = ()) -> dict | None:
    if obj is None:
        return None
    d = {}
    for c in obj.__table__.columns:
        if c.key in excluir:
            continue
        v = getattr(obj, c.key)
        d[c.key] = float(v) if isinstance(v, Decimal) else (None if isinstance(v, bytes) else v)
    for r in relacoes:
        d[r] = [serial(x) for x in getattr(obj, r)]
    return d


def _nomes(db: Session) -> dict[int, str]:
    return dict(db.execute(select(Usuario.id, Usuario.nome)).all())


def _da_coligada(db: Session, modelo, id: int, ctx: Contexto, rotulo: str):
    obj = db.get(modelo, id)
    if obj is None or obj.coligada_id != ctx.coligada.id:
        raise HTTPException(404, f"{rotulo} não encontrado(a)")
    return obj


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=500)


class DecisaoIn(BaseModel):
    aprovar: bool
    parecer: str | None = Field(default=None, max_length=500)


# ======================================================================================================
# Matriz de segregação de funções (ERP-0358)
# ======================================================================================================

class ConflitoIn(BaseModel):
    papel_a: str = Field(min_length=3, max_length=60)
    papel_b: str = Field(min_length=3, max_length=60)
    motivo: str = Field(min_length=3, max_length=255)
    mitigacao: str | None = Field(default=None, max_length=255)


class RegraSodIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=20)
    par_operacoes: str = Field(min_length=5, max_length=200)
    risco: str = Field(min_length=5)
    gravidade: Literal["BAIXA", "MEDIA", "ALTA", "CRITICA"] = "ALTA"
    controle_compensatorio: str | None = None
    excecao_permitida: bool = True
    aprovacao_compliance: bool = True
    ambiente: AMBIENTES = "PRODUCAO"
    escopo_governanca: str | None = None
    responsavel_id: int | None = None
    conflitos: list[ConflitoIn] = []


def _regra_out(db: Session, r: RegraSod) -> dict:
    d = serial(r, "conflitos")
    d["excecoes_vigentes"] = db.scalar(select(func.count()).select_from(ExcecaoSod).where(
        ExcecaoSod.regra_id == r.id, ExcecaoSod.status == "APROVADA", ExcecaoSod.vigencia_fim >= date.today()))
    return d


@router.get("/seguranca/sod/regras")
def listar_regras_sod(status: str | None = None, ctx: Contexto = Depends(perm("SEG_SOD", "consultar")),
                      db: Session = Depends(get_db)):
    stmt = select(RegraSod).where(RegraSod.coligada_id == ctx.coligada.id).order_by(RegraSod.codigo)
    if status:
        stmt = stmt.where(RegraSod.status == status)
    return [_regra_out(db, r) for r in db.scalars(stmt)]


@router.get("/seguranca/sod/regras/{id}")
def obter_regra_sod(id: int, ctx: Contexto = Depends(perm("SEG_SOD", "consultar")), db: Session = Depends(get_db)):
    return _regra_out(db, _da_coligada(db, RegraSod, id, ctx, "Regra"))


def _salvar_regra(db: Session, ctx: Contexto, dados: RegraSodIn, r: RegraSod | None) -> dict:
    conflitos = gov.validar_regra_sod(db, ctx.coligada.id, dados.codigo, [c.model_dump() for c in dados.conflitos],
                                      r.id if r else None)
    if r is None:
        r = RegraSod(coligada_id=ctx.coligada.id, status="RASCUNHO")
        db.add(r)
    for campo, valor in dados.model_dump(exclude={"conflitos"}).items():
        setattr(r, campo, valor)
    r.conflitos.clear()
    db.flush()
    r.conflitos.extend(ConflitoSod(**c) for c in conflitos)
    db.commit()
    db.refresh(r)
    return _regra_out(db, r)


@router.post("/seguranca/sod/regras", status_code=201)
def criar_regra_sod(dados: RegraSodIn, ctx: Contexto = Depends(perm("SEG_SOD", "incluir")),
                    db: Session = Depends(get_db)):
    return _salvar_regra(db, ctx, dados, None)


@router.put("/seguranca/sod/regras/{id}")
def alterar_regra_sod(id: int, dados: RegraSodIn, ctx: Contexto = Depends(perm("SEG_SOD", "alterar")),
                      db: Session = Depends(get_db)):
    return _salvar_regra(db, ctx, dados, _da_coligada(db, RegraSod, id, ctx, "Regra"))


@router.post("/seguranca/sod/regras/{id}/ativar")
def ativar_regra_sod(id: int, ctx: Contexto = Depends(perm("SEG_SOD", "ativar")), db: Session = Depends(get_db)):
    r = _da_coligada(db, RegraSod, id, ctx, "Regra")
    if r.status == "ATIVA":
        raise RegraNegocio("Regra já está ativa")
    if not r.conflitos:
        raise RegraNegocio("Regra sem pares de conflito não pode ser ativada")
    r.status = "ATIVA"
    db.flush()
    existentes = [c for c in gov.analisar_coligada(db, ctx.coligada.id) if c["regra_id"] == r.id]
    db.commit()
    return {**_regra_out(db, r), "conflitos_existentes": existentes}


@router.post("/seguranca/sod/regras/{id}/inativar")
def inativar_regra_sod(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("SEG_SOD", "ativar")),
                       db: Session = Depends(get_db)):
    r = _da_coligada(db, RegraSod, id, ctx, "Regra")
    if r.status != "ATIVA":
        raise RegraNegocio("Somente regra ativa pode ser inativada")
    r.status = "INATIVA"
    r.controle_compensatorio = ((r.controle_compensatorio or "") + f"\nInativada: {dados.motivo}").strip()
    db.commit()
    return _regra_out(db, r)


@router.get("/seguranca/sod/analise")
def analise_sod(ctx: Contexto = Depends(perm("SEG_SOD", "consultar")), db: Session = Depends(get_db)):
    return gov.analisar_coligada(db, ctx.coligada.id)


@router.get("/seguranca/sod/simular")
def simular_sod(usuario_id: int, perfil_id: int, ctx: Contexto = Depends(perm("SEG_SOD", "consultar")),
                db: Session = Depends(get_db)):
    u, p = db.get(Usuario, usuario_id), db.get(Perfil, perfil_id)
    if u is None or p is None:
        raise HTTPException(404, "Usuário ou perfil não encontrado")
    perms = gov.perms_projetadas(db, u.id, ctx.coligada.id, extra=[(p.sistema, p.id, False)])
    return [{"regra": r.codigo, "gravidade": r.gravidade, "papel_a": c.papel_a, "papel_b": c.papel_b,
             "excecao_permitida": r.excecao_permitida, "excecao_vigente": bool(gov.excecao_vigente(db, r.id, u.id))}
            for r, c in gov.conflitos(db, ctx.coligada.id, perms)]


class ExcecaoSodIn(BaseModel):
    regra_id: int
    usuario_id: int
    motivo: str = Field(min_length=10)
    vigencia_inicio: date
    vigencia_fim: date


@router.get("/seguranca/sod/excecoes")
def listar_excecoes_sod(status: str | None = None, ctx: Contexto = Depends(perm("SEG_SOD", "consultar")),
                        db: Session = Depends(get_db)):
    nomes = _nomes(db)
    stmt = select(ExcecaoSod, RegraSod).join(RegraSod, RegraSod.id == ExcecaoSod.regra_id).where(
        RegraSod.coligada_id == ctx.coligada.id).order_by(ExcecaoSod.id.desc())
    if status:
        stmt = stmt.where(ExcecaoSod.status == status)
    return [{**serial(e), "regra": r.codigo, "usuario": nomes.get(e.usuario_id),
             "solicitante": nomes.get(e.solicitante_id), "aprovador": nomes.get(e.aprovador_id)}
            for e, r in db.execute(stmt)]


@router.post("/seguranca/sod/excecoes", status_code=201)
def solicitar_excecao_sod(dados: ExcecaoSodIn, ctx: Contexto = Depends(perm("SEG_SOD", "incluir")),
                          db: Session = Depends(get_db)):
    r = _da_coligada(db, RegraSod, dados.regra_id, ctx, "Regra")
    if r.status != "ATIVA":
        raise RegraNegocio("Exceção só se aplica a regra ativa")
    if not r.excecao_permitida:
        raise RegraNegocio(f"A regra {r.codigo} não admite exceção")
    gov.usuario_ou_erro(db, dados.usuario_id)
    if dados.vigencia_fim < dados.vigencia_inicio or dados.vigencia_fim < date.today():
        raise RegraNegocio("Vigência inválida: o fim deve ser futuro e posterior ao início")
    if (dados.vigencia_fim - dados.vigencia_inicio).days > 365:
        raise RegraNegocio("Exceção de segregação limitada a 365 dias; renove com nova justificativa")
    if db.scalar(select(ExcecaoSod.id).where(ExcecaoSod.regra_id == r.id, ExcecaoSod.usuario_id == dados.usuario_id,
                                             ExcecaoSod.status.in_(("SOLICITADA", "APROVADA")),
                                             ExcecaoSod.vigencia_fim >= date.today())):
        raise RegraNegocio("Já existe exceção solicitada ou vigente para este usuário e regra")
    e = ExcecaoSod(**dados.model_dump(), solicitante_id=ctx.usuario.id, status="SOLICITADA")
    db.add(e)
    db.commit()
    return serial(e)


@router.post("/seguranca/sod/excecoes/{id}/decidir")
def decidir_excecao_sod(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm("SEG_SOD", "aprovar")),
                        db: Session = Depends(get_db)):
    e = db.get(ExcecaoSod, id)
    if e is None or db.get(RegraSod, e.regra_id).coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Exceção não encontrada")
    gov.decidir_excecao(db, e, dados.aprovar, ctx.usuario, dados.parecer)
    db.commit()
    return serial(e)


@router.post("/seguranca/sod/excecoes/{id}/revogar")
def revogar_excecao_sod(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("SEG_SOD", "aprovar")),
                        db: Session = Depends(get_db)):
    e = db.get(ExcecaoSod, id)
    if e is None or db.get(RegraSod, e.regra_id).coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Exceção não encontrada")
    if e.status not in ("SOLICITADA", "APROVADA"):
        raise RegraNegocio("Exceção já encerrada")
    e.status, e.parecer = "REVOGADA", dados.motivo
    db.commit()
    return serial(e)


# ======================================================================================================
# Acessos temporários e histórico de concessões (cadernos: permissão temporária, histórico de concessões)
# ======================================================================================================

class TemporarioIn(BaseModel):
    usuario_id: int
    perfil_id: int
    fim: datetime
    motivo: str = Field(min_length=10, max_length=1000)


@router.get("/seguranca/acessos-temporarios")
def listar_temporarios(status: str | None = None, ctx: Contexto = Depends(perm("SEG_CONCESSOES", "consultar")),
                       db: Session = Depends(get_db)):
    nomes = _nomes(db)
    perfis = {p.id: p for p in db.scalars(select(Perfil))}
    stmt = select(AcessoTemporario).where(AcessoTemporario.coligada_id == ctx.coligada.id).order_by(
        AcessoTemporario.id.desc())
    if status:
        stmt = stmt.where(AcessoTemporario.status == status)
    return [{**serial(t), "usuario": nomes.get(t.usuario_id), "perfil": perfis[t.perfil_id].nome,
             "concedido_por_nome": nomes.get(t.concedido_por)} for t in db.scalars(stmt)]


@router.post("/seguranca/acessos-temporarios", status_code=201)
def criar_temporario(dados: TemporarioIn, ctx: Contexto = Depends(perm("SEG_CONCESSOES", "incluir")),
                     db: Session = Depends(get_db)):
    u = gov.usuario_ou_erro(db, dados.usuario_id)
    p = db.get(Perfil, dados.perfil_id)
    if p is None:
        raise RegraNegocio("Perfil não encontrado")
    if u.id == ctx.usuario.id:
        raise RegraNegocio("Ninguém concede acesso temporário a si mesmo")
    fim = dados.fim.replace(tzinfo=None)
    t = gov.conceder_temporario(db, u, ctx.coligada.id, p, fim, dados.motivo)
    db.commit()
    return serial(t)


@router.post("/seguranca/acessos-temporarios/{id}/revogar")
def revogar_temporario(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("SEG_CONCESSOES", "revogar")),
                       db: Session = Depends(get_db)):
    t = _da_coligada(db, AcessoTemporario, id, ctx, "Acesso temporário")
    gov.revogar_temporario(db, t, dados.motivo)
    db.commit()
    return serial(t)


@router.get("/seguranca/historico-concessoes")
def historico_concessoes(usuario_id: int | None = None, origem: str | None = None, de: date | None = None,
                         ate: date | None = None, formato: Literal["json", "csv"] = "json",
                         limit: int = Query(500, le=5000),
                         ctx: Contexto = Depends(perm("SEG_CONCESSOES", "consultar")), db: Session = Depends(get_db)):
    nomes = _nomes(db)
    perfis = {p.id: p.nome for p in db.scalars(select(Perfil))}
    stmt = select(HistoricoConcessao).where(
        (HistoricoConcessao.coligada_id == ctx.coligada.id) | HistoricoConcessao.coligada_id.is_(None)).order_by(
        HistoricoConcessao.id.desc()).limit(limit)
    if usuario_id:
        stmt = stmt.where(HistoricoConcessao.usuario_id == usuario_id)
    if origem:
        stmt = stmt.where(HistoricoConcessao.origem == origem)
    if de:
        stmt = stmt.where(HistoricoConcessao.data_hora >= datetime.combine(de, datetime.min.time()))
    if ate:
        stmt = stmt.where(HistoricoConcessao.data_hora <= datetime.combine(ate, datetime.max.time()))
    linhas = [{**serial(h), "usuario": nomes.get(h.usuario_id), "perfil": perfis.get(h.perfil_id),
               "autor": nomes.get(h.autor_id)} for h in db.scalars(stmt)]
    if formato == "csv":
        saida = io.StringIO()
        colunas = ["data_hora", "usuario", "operacao", "origem", "sistema", "perfil", "supervisor", "referencia",
                   "temporario_ate", "autor", "motivo"]
        w = csv.DictWriter(saida, colunas, extrasaction="ignore", delimiter=";")
        w.writeheader()
        w.writerows(linha_segura(l) for l in linhas)  # claude-2 — pentest PT17
        return Response(saida.getvalue().encode("utf-8-sig"), media_type="text/csv",
                        headers={"Content-Disposition": "attachment; filename=historico_concessoes.csv"})
    return linhas


# ======================================================================================================
# Aprovação de acessos (ERP-0362)
# ======================================================================================================

class SolicitacaoIn(BaseModel):
    beneficiario_id: int
    perfil_id: int
    justificativa: str = Field(min_length=10)
    prazo_acesso: date | None = None
    gestor_aprovador_id: int
    seguranca_aprovador_id: int
    ambiente: AMBIENTES = "PRODUCAO"


def _solicitacao_out(db: Session, s: SolicitacaoAcesso) -> dict:
    nomes = _nomes(db)
    p = db.get(Perfil, s.perfil_id)
    d = serial(s, "etapas")
    for e in d["etapas"]:
        e["aprovador"] = nomes.get(e["aprovador_id"])
    d.update(solicitante=nomes.get(s.solicitante_id), beneficiario=nomes.get(s.beneficiario_id),
             gestor_aprovador=nomes.get(s.gestor_aprovador_id), seguranca_aprovador=nomes.get(s.seguranca_aprovador_id),
             perfil=p.nome if p else None, sistema_nome=SISTEMAS.get(s.sistema, s.sistema))
    return d


@router.get("/seguranca/solicitacoes")
def listar_solicitacoes(status: str | None = None, minhas: bool = False,
                        ctx: Contexto = Depends(perm("SEG_SOLICITACOES", "consultar")), db: Session = Depends(get_db)):
    stmt = select(SolicitacaoAcesso).where(SolicitacaoAcesso.coligada_id == ctx.coligada.id).order_by(
        SolicitacaoAcesso.id.desc())
    if status:
        stmt = stmt.where(SolicitacaoAcesso.status == status)
    if minhas:  # pendentes da minha decisão
        stmt = stmt.where(((SolicitacaoAcesso.status == "APROVACAO_GESTOR")
                           & (SolicitacaoAcesso.gestor_aprovador_id == ctx.usuario.id))
                          | ((SolicitacaoAcesso.status == "APROVACAO_SEG")
                             & (SolicitacaoAcesso.seguranca_aprovador_id == ctx.usuario.id)))
    return [_solicitacao_out(db, s) for s in db.scalars(stmt)]


@router.get("/seguranca/solicitacoes/{id}")
def obter_solicitacao(id: int, ctx: Contexto = Depends(perm("SEG_SOLICITACOES", "consultar")),
                      db: Session = Depends(get_db)):
    return _solicitacao_out(db, _da_coligada(db, SolicitacaoAcesso, id, ctx, "Solicitação"))


@router.post("/seguranca/solicitacoes", status_code=201)
def criar_solicitacao(dados: SolicitacaoIn, ctx: Contexto = Depends(perm("SEG_SOLICITACOES", "incluir")),
                      db: Session = Depends(get_db)):
    from app.modules.core.service import proximo_numero_coligada
    gov.validar_solicitacao(db, ctx.coligada.id, dados.model_dump())
    s = SolicitacaoAcesso(**dados.model_dump(), coligada_id=ctx.coligada.id, solicitante_id=ctx.usuario.id,
                          sistema=db.get(Perfil, dados.perfil_id).sistema, status="RASCUNHO",
                          numero=proximo_numero_coligada(db, ctx.coligada.id, "SEG_SOLICITACAO"))
    db.add(s)
    db.commit()
    return _solicitacao_out(db, s)


@router.put("/seguranca/solicitacoes/{id}")
def alterar_solicitacao(id: int, dados: SolicitacaoIn, ctx: Contexto = Depends(perm("SEG_SOLICITACOES", "alterar")),
                        db: Session = Depends(get_db)):
    s = _da_coligada(db, SolicitacaoAcesso, id, ctx, "Solicitação")
    if s.status != "RASCUNHO":
        raise RegraNegocio("Somente solicitação em rascunho pode ser alterada")
    gov.validar_solicitacao(db, ctx.coligada.id, dados.model_dump())
    for campo, valor in dados.model_dump().items():
        setattr(s, campo, valor)
    s.sistema = db.get(Perfil, dados.perfil_id).sistema
    db.commit()
    return _solicitacao_out(db, s)


@router.post("/seguranca/solicitacoes/{id}/enviar")
def enviar_solicitacao(id: int, ctx: Contexto = Depends(perm("SEG_SOLICITACOES", "enviar")),
                       db: Session = Depends(get_db)):
    s = _da_coligada(db, SolicitacaoAcesso, id, ctx, "Solicitação")
    if s.status != "RASCUNHO":
        raise RegraNegocio("Somente solicitação em rascunho pode ser enviada")
    s.conflito_sod = gov.conflito_da_solicitacao(db, s)
    s.status = "APROVACAO_GESTOR"
    db.commit()
    return _solicitacao_out(db, s)


class DecisaoSolicitacaoIn(BaseModel):
    aprovar: bool
    justificativa: str | None = Field(default=None, max_length=500)


@router.post("/seguranca/solicitacoes/{id}/decidir")
def decidir_solicitacao(id: int, dados: DecisaoSolicitacaoIn,
                        ctx: Contexto = Depends(perm("SEG_SOLICITACOES", "aprovar")), db: Session = Depends(get_db)):
    s = _da_coligada(db, SolicitacaoAcesso, id, ctx, "Solicitação")
    gov.decidir_solicitacao(db, s, ctx.usuario, dados.aprovar, dados.justificativa)
    db.commit()
    return _solicitacao_out(db, s)


@router.post("/seguranca/solicitacoes/{id}/cancelar")
def cancelar_solicitacao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("SEG_SOLICITACOES", "cancelar")),
                         db: Session = Depends(get_db)):
    s = _da_coligada(db, SolicitacaoAcesso, id, ctx, "Solicitação")
    if s.status not in ("RASCUNHO", "APROVACAO_GESTOR", "APROVACAO_SEG"):
        raise RegraNegocio("Solicitação já decidida não pode ser cancelada")
    if s.solicitante_id != ctx.usuario.id and not ctx.usuario.admin:
        raise RegraNegocio("Somente o solicitante cancela a solicitação")
    s.status = "CANCELADA"
    s.justificativa = f"{s.justificativa}\nCancelada: {dados.motivo}"
    db.commit()
    return _solicitacao_out(db, s)


# ======================================================================================================
# Revisão periódica de acesso (ERP-0363)
# ======================================================================================================

class CampanhaIn(BaseModel):
    campanha: str = Field(min_length=3, max_length=120)
    escopo: str = "TODOS"
    gestor_revisor_id: int
    prazo: date
    ambiente: AMBIENTES = "PRODUCAO"
    escopo_governanca: str | None = None

    @field_validator("escopo")
    @classmethod
    def _escopo(cls, v: str) -> str:
        if v != "TODOS" and v not in SISTEMAS:
            raise ValueError("Escopo deve ser TODOS ou um sistema")
        return v


def _campanha_out(db: Session, c: CampanhaRevisao, itens: bool = True) -> dict:
    nomes = _nomes(db)
    perfis = {p.id: p.nome for p in db.scalars(select(Perfil))}
    d = serial(c, *(("itens",) if itens else ()))
    if itens:
        for i in d["itens"]:
            i.update(usuario=nomes.get(i["usuario_id"]), perfil=perfis.get(i["perfil_id"]),
                     decidido_por_nome=nomes.get(i["decidido_por"]))
    d.update(gov.resumo_revisao(c), gestor_revisor=nomes.get(c.gestor_revisor_id))
    return d


@router.get("/seguranca/revisoes")
def listar_campanhas(ctx: Contexto = Depends(perm("SEG_REVISOES", "consultar")), db: Session = Depends(get_db)):
    return [_campanha_out(db, c, itens=False) for c in db.scalars(select(CampanhaRevisao).where(
        CampanhaRevisao.coligada_id == ctx.coligada.id).order_by(CampanhaRevisao.id.desc()))]


@router.get("/seguranca/revisoes/{id}")
def obter_campanha(id: int, ctx: Contexto = Depends(perm("SEG_REVISOES", "consultar")), db: Session = Depends(get_db)):
    return _campanha_out(db, _da_coligada(db, CampanhaRevisao, id, ctx, "Campanha"))


def _validar_campanha(db: Session, dados: CampanhaIn) -> None:
    gov.usuario_ou_erro(db, dados.gestor_revisor_id, "Gestor revisor")
    if dados.prazo < date.today():
        raise RegraNegocio("O prazo da campanha deve ser hoje ou futuro")


@router.post("/seguranca/revisoes", status_code=201)
def criar_campanha(dados: CampanhaIn, ctx: Contexto = Depends(perm("SEG_REVISOES", "incluir")),
                   db: Session = Depends(get_db)):
    from app.modules.core.service import proximo_numero_coligada
    _validar_campanha(db, dados)
    c = CampanhaRevisao(**dados.model_dump(), coligada_id=ctx.coligada.id, status="RASCUNHO",
                        numero=proximo_numero_coligada(db, ctx.coligada.id, "SEG_REVISAO"))
    db.add(c)
    db.commit()
    return _campanha_out(db, c)


@router.put("/seguranca/revisoes/{id}")
def alterar_campanha(id: int, dados: CampanhaIn, ctx: Contexto = Depends(perm("SEG_REVISOES", "alterar")),
                     db: Session = Depends(get_db)):
    c = _da_coligada(db, CampanhaRevisao, id, ctx, "Campanha")
    if c.status != "RASCUNHO":
        raise RegraNegocio("Somente campanha em rascunho pode ser alterada")
    _validar_campanha(db, dados)
    for campo, valor in dados.model_dump().items():
        setattr(c, campo, valor)
    db.commit()
    return _campanha_out(db, c)


@router.post("/seguranca/revisoes/{id}/iniciar")
def iniciar_campanha(id: int, ctx: Contexto = Depends(perm("SEG_REVISOES", "iniciar")), db: Session = Depends(get_db)):
    c = gov.iniciar_revisao(db, _da_coligada(db, CampanhaRevisao, id, ctx, "Campanha"))
    db.commit()
    return _campanha_out(db, c)


class DecisaoItemIn(BaseModel):
    decisao: Literal["MANTER", "REVOGAR"]
    motivo: str | None = Field(default=None, max_length=500)


@router.post("/seguranca/revisoes/{id}/itens/{item_id}/decidir")
def decidir_item(id: int, item_id: int, dados: DecisaoItemIn, ctx: Contexto = Depends(perm("SEG_REVISOES", "revisar")),
                 db: Session = Depends(get_db)):
    c = _da_coligada(db, CampanhaRevisao, id, ctx, "Campanha")
    item = db.get(ItemRevisao, item_id)
    if item is None or item.campanha_id != c.id:
        raise HTTPException(404, "Item não encontrado")
    gov.decidir_item_revisao(db, c, item, ctx.usuario, dados.decisao, dados.motivo)
    db.commit()
    return _campanha_out(db, c)


@router.post("/seguranca/revisoes/{id}/concluir")
def concluir_campanha(id: int, ctx: Contexto = Depends(perm("SEG_REVISOES", "concluir")), db: Session = Depends(get_db)):
    c = gov.concluir_revisao(db, _da_coligada(db, CampanhaRevisao, id, ctx, "Campanha"))
    db.commit()
    return _campanha_out(db, c)


@router.post("/seguranca/revisoes/{id}/cancelar")
def cancelar_campanha(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("SEG_REVISOES", "cancelar")),
                      db: Session = Depends(get_db)):
    c = _da_coligada(db, CampanhaRevisao, id, ctx, "Campanha")
    if c.status not in ("RASCUNHO", "EM_ANDAMENTO"):
        raise RegraNegocio("Campanha encerrada não pode ser cancelada")
    c.status = "CANCELADA"
    c.escopo_governanca = ((c.escopo_governanca or "") + f"\nCancelada: {dados.motivo}").strip()
    db.commit()
    return _campanha_out(db, c)


# ======================================================================================================
# Login e SSO (ERP-0359) e provisionamento
# ======================================================================================================

class MapeamentoIn(BaseModel):
    claim: str = Field(min_length=1, max_length=60)
    campo_usuario: Literal["email", "nome", "id_externo"]
    transformacao: Literal["NENHUMA", "MINUSCULAS", "MAIUSCULAS"] = "NENHUMA"


class ProvedorIn(BaseModel):
    codigo: str = Field(pattern=r"^[a-z0-9_-]{2,20}$")
    nome: str = Field(min_length=2, max_length=80)
    protocolo: Literal["OIDC", "SAML"] = "OIDC"
    emissor: str = Field(min_length=8, max_length=300)
    client_id: str = Field(min_length=2, max_length=200)
    client_secret: str | None = Field(default=None, max_length=500)  # vazio = manter
    authorization_endpoint: str = Field(max_length=300)
    token_endpoint: str = Field(max_length=300)
    userinfo_endpoint: str | None = Field(default=None, max_length=300)
    jwks_uri: str | None = Field(default=None, max_length=300)
    algoritmo: Literal["RS256", "HS256"] = "RS256"
    escopos: str = "openid email profile"
    redirect_uri: str = Field(max_length=300)
    dominios_permitidos: str | None = None
    tempo_sessao: int = Field(default=480, ge=15, le=1440)
    mfa_politica: Literal["IDP", "ERP"] = "IDP"
    provisionamento: Literal["NENHUM", "JIT", "SCIM"] = "NENHUM"
    ambiente: AMBIENTES = "PRODUCAO"
    escopo_governanca: str | None = None
    mapeamentos: list[MapeamentoIn] = []


def _provedor_out(db: Session, p: ProvedorIdentidade) -> dict:
    d = serial(p, "mapeamentos", excluir=("client_secret",))
    d["client_secret_definido"] = bool(p.client_secret)
    d["usuarios_vinculados"] = db.scalar(select(func.count()).select_from(IdentidadeExterna).where(
        IdentidadeExterna.origem == f"OIDC:{p.codigo}"[:30]))
    return d


@router.get("/seguranca/sso/provedores")
def listar_provedores(ctx: Contexto = Depends(perm("SEG_SSO", "consultar")), db: Session = Depends(get_db)):
    return [_provedor_out(db, p) for p in db.scalars(select(ProvedorIdentidade).order_by(ProvedorIdentidade.codigo))]


@router.get("/seguranca/sso/provedores/{id}")
def obter_provedor(id: int, ctx: Contexto = Depends(perm("SEG_SSO", "consultar")), db: Session = Depends(get_db)):
    p = db.get(ProvedorIdentidade, id)
    if p is None:
        raise HTTPException(404, "Provedor não encontrado")
    return _provedor_out(db, p)


SSO_DESTINO = ("emissor", "authorization_endpoint", "token_endpoint", "userinfo_endpoint", "jwks_uri")


def _so_admin_gere_sso(ctx: Contexto) -> None:
    """claude-2 — pentest CL06: o provedor de SSO vale para TODAS as empresas e decide quem entra como quem (o login
    acha o usuário pelo e-mail do id_token). Quem tinha SEG_SSO numa única empresa trocava emissor/JWKS por um provedor
    próprio e podia entrar como qualquer usuário, inclusive o administrador. Só o administrador geral gere provedores."""
    if not ctx.usuario.admin:
        raise HTTPException(403, "Provedores de SSO valem para todas as empresas: só o administrador geral os altera")


def _salvar_provedor(db: Session, dados: ProvedorIn, p: ProvedorIdentidade | None) -> dict:
    aut.validar_provedor({**dados.model_dump(), "estado_conector": p.estado_conector if p else "RASCUNHO",
                          "mapeamentos": [m.model_dump() for m in dados.mapeamentos]})
    from app.modules.seguranca.destinos import exigir_url_permitida
    for campo in ("authorization_endpoint", "token_endpoint", "userinfo_endpoint", "jwks_uri"):
        if getattr(dados, campo):
            exigir_url_permitida(getattr(dados, campo), f"SSO ({campo})")
    # claude-2 — pentest CL05: endereço novo com o client secret em branco mandava o segredo guardado ao novo destino
    if p is not None and p.client_secret and not dados.client_secret and any(
            (getattr(dados, c) or None) != (getattr(p, c) or None) for c in SSO_DESTINO):
        p.client_secret = None
    if db.scalar(select(ProvedorIdentidade.id).where(ProvedorIdentidade.codigo == dados.codigo,
                                                     ProvedorIdentidade.id != (p.id if p else 0))):
        raise RegraNegocio("Código de provedor já utilizado")
    if dados.algoritmo == "HS256" and not (dados.client_secret or (p and p.client_secret)):
        raise RegraNegocio("HS256 valida o id_token com o client secret: informe-o")
    if p is None:
        p = ProvedorIdentidade(estado_conector="RASCUNHO")
        db.add(p)
    for campo, valor in dados.model_dump(exclude={"client_secret", "mapeamentos"}).items():
        setattr(p, campo, valor)
    if dados.client_secret:
        p.client_secret = cifrar(dados.client_secret)
    p.mapeamentos.clear()
    db.flush()
    p.mapeamentos.extend(MapeamentoClaim(**m.model_dump()) for m in dados.mapeamentos)
    db.commit()
    db.refresh(p)
    return _provedor_out(db, p)


@router.post("/seguranca/sso/provedores", status_code=201)
def criar_provedor(dados: ProvedorIn, ctx: Contexto = Depends(perm("SEG_SSO", "incluir")),
                   db: Session = Depends(get_db)):
    _so_admin_gere_sso(ctx)
    return _salvar_provedor(db, dados, None)


@router.put("/seguranca/sso/provedores/{id}")
def alterar_provedor(id: int, dados: ProvedorIn, ctx: Contexto = Depends(perm("SEG_SSO", "alterar")),
                     db: Session = Depends(get_db)):
    _so_admin_gere_sso(ctx)
    p = db.get(ProvedorIdentidade, id)
    if p is None:
        raise HTTPException(404, "Provedor não encontrado")
    return _salvar_provedor(db, dados, p)


@router.post("/seguranca/sso/provedores/{id}/ativar")
def ativar_provedor(id: int, ctx: Contexto = Depends(perm("SEG_SSO", "ativar")), db: Session = Depends(get_db)):
    _so_admin_gere_sso(ctx)
    p = db.get(ProvedorIdentidade, id)
    if p is None:
        raise HTTPException(404, "Provedor não encontrado")
    aut.validar_provedor({**serial(p), "estado_conector": "ATIVO", "mapeamentos": [serial(m) for m in p.mapeamentos]})
    p.estado_conector = "ATIVO"
    db.commit()
    return _provedor_out(db, p)


@router.post("/seguranca/sso/provedores/{id}/inativar")
def inativar_provedor(id: int, ctx: Contexto = Depends(perm("SEG_SSO", "ativar")), db: Session = Depends(get_db)):
    _so_admin_gere_sso(ctx)
    p = db.get(ProvedorIdentidade, id)
    if p is None:
        raise HTTPException(404, "Provedor não encontrado")
    pol = db.get(PoliticaAcesso, 1)
    outros = db.scalar(select(func.count()).select_from(ProvedorIdentidade).where(
        ProvedorIdentidade.estado_conector == "ATIVO", ProvedorIdentidade.id != p.id))
    if pol and pol.metodo == "SSO" and not outros:
        raise RegraNegocio("A política exige login por SSO: ative outro provedor ou mude o método antes de inativar")
    p.estado_conector = "INATIVO"
    db.commit()
    return _provedor_out(db, p)


@router.get("/seguranca/sso/vinculos", dependencies=[Depends(_alcance_global)])  # claude-2 — pentest PT08
def listar_vinculos(ctx: Contexto = Depends(perm("SEG_SSO", "consultar")), db: Session = Depends(get_db)):
    nomes = _nomes(db)
    return [{**serial(v), "usuario": nomes.get(v.usuario_id)}
            for v in db.scalars(select(IdentidadeExterna).order_by(IdentidadeExterna.id.desc()).limit(1000))]


@router.delete("/seguranca/sso/vinculos/{id}", status_code=204)
def excluir_vinculo(id: int, ctx: Contexto = Depends(perm("SEG_SSO", "excluir")), db: Session = Depends(get_db)):
    v = db.get(IdentidadeExterna, id)
    if v is None:
        raise HTTPException(404, "Vínculo não encontrado")
    db.delete(v)
    db.commit()


# ---- login por SSO (rotas públicas) ---------------------------------------------------------------

@router.get("/auth/sso/provedores")
def provedores_publicos(db: Session = Depends(get_db)):
    return [{"codigo": p.codigo, "nome": p.nome} for p in db.scalars(select(ProvedorIdentidade).where(
        ProvedorIdentidade.estado_conector == "ATIVO", ProvedorIdentidade.protocolo == "OIDC"))]


@router.post("/auth/sso/{codigo}/iniciar")
def iniciar_login_sso(codigo: str, db: Session = Depends(get_db)):
    p = db.scalar(select(ProvedorIdentidade).where(ProvedorIdentidade.codigo == codigo))
    if p is None:
        raise HTTPException(404, "Provedor não encontrado")
    r = aut.iniciar_sso(db, p)
    db.commit()
    return r


class CallbackIn(BaseModel):
    state: str = Field(min_length=10, max_length=64)
    code: str = Field(min_length=1, max_length=2000)
    codigo_mfa: str | None = None


@router.post("/auth/sso/callback")
def callback_sso(dados: CallbackIn, request: Request, db: Session = Depends(get_db)):
    from app.modules.seguranca import service as seg
    ip = request.client.host if request.client else None

    def auditar(status: int, email: str | None, uid: int | None, detalhe: str):
        db.add(Auditoria(data_hora=agora(), usuario_id=uid, usuario_email=email, ip=ip, metodo="LOGIN",
                         rota="/auth/sso/callback", status=status, detalhe=detalhe))
        db.commit()

    try:
        user, prov = aut.concluir_sso(db, dados.state, dados.code, ip)
    except HTTPException as exc:
        db.commit()  # o estado fica marcado como usado
        auditar(401, None, None, exc.detail[:500])
        raise
    hoje = date.today()
    if (not user.ativo or seg.esta_bloqueado(user) or (user.acesso_inicio and hoje < user.acesso_inicio)
            or (user.acesso_fim and hoje > user.acesso_fim)):
        db.commit()
        auditar(401, user.email, user.id, "SSO: usuário inativo, bloqueado ou fora do período")
        raise HTTPException(401, "Usuário inativo, bloqueado ou fora do período de acesso")
    from app.modules.administracao.service import manutencao_ativa
    manut = manutencao_ativa(db)
    if manut and not user.admin:
        raise HTTPException(503, manut.mensagem)
    dispositivo = aut.dispositivo_do_login(db, user, request.headers.get("user-agent"), ip)
    if dispositivo.bloqueado:
        db.commit()
        auditar(401, user.email, user.id, "SSO: dispositivo bloqueado")
        raise HTTPException(401, "Dispositivo bloqueado pela segurança")
    if prov.mfa_politica == "ERP" and aut.mfa_ativo(db, user.id) and not aut.dispositivo_confiavel(dispositivo):
        if not aut.validar_segundo_fator(db, user, dados.codigo_mfa):
            db.commit()
            auditar(401, user.email, user.id, "SSO: código MFA ausente ou inválido")
            raise HTTPException(401, "Informe o código de verificação (MFA)", headers={"X-MFA-Requerido": "1"})
    token = criar_sessao(db, user.id, "COMPLETO", ip, prov.tempo_sessao)
    aut.registrar_sessao(db, token, dispositivo, ip, "SSO")
    user.ultimo_acesso = agora()
    auditar(200, user.email, user.id, f"login SSO {prov.codigo}")
    return {"access_token": token, "token_type": "bearer", "trocar_senha": False,
            "usuario": {"id": user.id, "nome": user.nome, "email": user.email, "admin": user.admin}}


# ======================================================================================================
# Política de senha/MFA (ERP-0364) e MFA do próprio usuário
# ======================================================================================================

class PoliticaAcessoIn(BaseModel):
    metodo: Literal["SENHA", "SSO", "SENHA_E_SSO"] = "SENHA"
    mfa_obrigatorio: bool = False
    mfa_admin_obrigatorio: bool = False
    mfa_tipos: Literal["TOTP"] = "TOTP"
    recuperacao_conta: Literal["CODIGOS", "ADMINISTRADOR"] = "CODIGOS"
    dispositivo_confiavel_dias: int = Field(default=0, ge=0, le=90)
    escopo_governanca: str | None = None


@router.get("/seguranca/politica-acesso")
def obter_politica_acesso(ctx: Contexto = Depends(perm("SEG_POLITICA", "consultar")), db: Session = Depends(get_db)):
    p = aut.politica_acesso(db)
    db.commit()
    d = serial(p)
    d["usuarios_com_mfa"] = db.scalar(select(func.count()).select_from(aut.MfaUsuario).where(aut.MfaUsuario.ativo))
    d["usuarios_ativos"] = db.scalar(select(func.count()).select_from(Usuario).where(Usuario.ativo))
    return d


@router.put("/seguranca/politica-acesso")
def salvar_politica_acesso(dados: PoliticaAcessoIn, ctx: Contexto = Depends(perm("SEG_POLITICA", "alterar")),
                           db: Session = Depends(get_db)):
    if dados.metodo == "SSO" and not db.scalar(select(ProvedorIdentidade.id).where(
            ProvedorIdentidade.estado_conector == "ATIVO")):
        raise RegraNegocio("Login somente por SSO exige um provedor de identidade ativo")
    p = aut.politica_acesso(db)
    for campo, valor in dados.model_dump().items():
        setattr(p, campo, valor)
    p.alterado_por, p.alterado_em = ctx.usuario.id, agora()
    db.commit()
    return serial(p)


class ExcecaoPoliticaIn(BaseModel):
    usuario_id: int
    motivo: str = Field(min_length=10, max_length=500)
    vigencia: date


@router.get("/seguranca/politica-acesso/excecoes")
def listar_excecoes_politica(ctx: Contexto = Depends(perm("SEG_POLITICA", "consultar")),
                             db: Session = Depends(get_db)):
    nomes = _nomes(db)
    return [{**serial(e), "usuario": nomes.get(e.usuario_id), "vigente": e.vigencia >= date.today()}
            for e in db.scalars(select(ExcecaoPolitica).order_by(ExcecaoPolitica.vigencia.desc()))]


@router.post("/seguranca/politica-acesso/excecoes", status_code=201)
def criar_excecao_politica(dados: ExcecaoPoliticaIn, ctx: Contexto = Depends(perm("SEG_POLITICA", "alterar")),
                           db: Session = Depends(get_db)):
    gov.usuario_ou_erro(db, dados.usuario_id)
    if dados.vigencia < date.today() or dados.vigencia > date.today() + timedelta(days=30):
        raise RegraNegocio("Dispensa de MFA vale de hoje até no máximo 30 dias")
    if dados.usuario_id == ctx.usuario.id:
        raise RegraNegocio("Ninguém dispensa o próprio MFA")
    e = ExcecaoPolitica(**dados.model_dump(), autor_id=ctx.usuario.id)
    db.add(e)
    db.commit()
    return serial(e)


@router.delete("/seguranca/politica-acesso/excecoes/{id}", status_code=204)
def excluir_excecao_politica(id: int, ctx: Contexto = Depends(perm("SEG_POLITICA", "alterar")),
                             db: Session = Depends(get_db)):
    e = db.get(ExcecaoPolitica, id)
    if e is None:
        raise HTTPException(404, "Exceção não encontrada")
    db.delete(e)
    db.commit()


class CodigoIn(BaseModel):
    codigo: str = Field(min_length=6, max_length=20)


@router.get("/auth/mfa")
def status_mfa(sessao=Depends(get_user_qualquer_escopo), db: Session = Depends(get_db)):
    user, s = sessao
    m = db.scalars(select(aut.MfaUsuario).where(aut.MfaUsuario.usuario_id == user.id)).first()
    return {"ativo": bool(m and m.ativo), "confirmado_em": m.confirmado_em if m else None,
            "exigido": aut.mfa_exigido(db, user), "codigos_restantes": len([c for c in (m.codigos_recuperacao if m
                                                                                       else "").split(",") if c]),
            "escopo_sessao": s.escopo}


@router.post("/auth/mfa/iniciar")
def iniciar_mfa(sessao=Depends(get_user_qualquer_escopo), db: Session = Depends(get_db)):
    r = aut.iniciar_mfa(db, sessao[0])
    db.commit()
    return r


@router.post("/auth/mfa/confirmar")
def confirmar_mfa(dados: CodigoIn, request: Request, sessao=Depends(get_user_qualquer_escopo),
                  db: Session = Depends(get_db)):
    from app.modules.seguranca import service as seg
    user, atual = sessao
    codigos = aut.confirmar_mfa(db, user, dados.codigo)
    saida = {"codigos_recuperacao": codigos}
    if atual.escopo == "MFA_PENDENTE":
        atual.revogada = True
        ip = request.client.host if request.client else None
        saida["access_token"] = criar_sessao(db, user.id, "COMPLETO", ip, seg.politica(db).sessao_minutos)
        aut.registrar_sessao(db, saida["access_token"], aut.dispositivo_do_login(
            db, user, request.headers.get("user-agent"), ip), ip, "SENHA_MFA")
    db.commit()
    return saida


@router.post("/auth/mfa/desativar", status_code=204)
def desativar_mfa(dados: CodigoIn, user: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    aut.desativar_mfa(db, user, dados.codigo)
    db.commit()


@router.post("/usuarios/{id}/mfa/redefinir", status_code=204)
def redefinir_mfa(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("SEG_USUARIOS", "alterar")),
                  db: Session = Depends(get_db)):
    alvo = gov.usuario_ou_erro(db, id)
    if alvo.admin and not ctx.usuario.admin:
        raise HTTPException(403, "Somente o administrador redefine o MFA de administradores")
    if alvo.id == ctx.usuario.id:
        raise RegraNegocio("Use a tela do seu MFA para trocar o próprio autenticador")
    aut.redefinir_mfa(db, alvo)
    gov.registrar_evento(db, entidade="seg_mfa", tipo_evento="REDEFINICAO", justificativa=dados.motivo,
                         registro_id=str(alvo.id), valor_antes=None, valor_depois=None, documento_id=None)
    db.commit()


# ======================================================================================================
# Dispositivos e sessões (ERP-0360)
# ======================================================================================================

@router.get("/seguranca/sessoes/historico")
def historico_sessoes(usuario_id: int | None = None, limit: int = Query(300, le=2000),
                      ctx: Contexto = Depends(perm("SEG_DISPOSITIVOS", "consultar")), db: Session = Depends(get_db)):
    nomes, momento = _nomes(db), agora()
    stmt = select(Sessao, SessaoDetalhe, Dispositivo).outerjoin(SessaoDetalhe, SessaoDetalhe.sessao_id == Sessao.id) \
        .outerjoin(Dispositivo, Dispositivo.id == SessaoDetalhe.dispositivo_id).order_by(Sessao.id.desc()).limit(limit)
    if usuario_id:
        stmt = stmt.where(Sessao.usuario_id == usuario_id)
    saida, alcance = [], {}
    for s, det, disp in db.execute(stmt):
        # claude-2 — pentest CL01: o histórico seguia sem o filtro do PT07 e mostrava sessões de qualquer usuário
        if s.usuario_id not in alcance:
            alcance[s.usuario_id] = _sessao_administravel(db, ctx, s)
        if not alcance[s.usuario_id]:
            continue
        situacao = "REVOGADA" if s.revogada else "EXPIRADA" if s.expira_em <= momento else "ATIVA"
        saida.append({"id": s.id, "usuario_id": s.usuario_id, "usuario": nomes.get(s.usuario_id),
                      "dispositivo": disp.descricao if disp else None, "dispositivo_id": disp.id if disp else None,
                      "local_aproximado": det.local_aproximado if det else aut.ip_truncado(s.ip),
                      "login_data": s.criada_em, "ultima_atividade": s.ultimo_uso, "expira_em": s.expira_em,
                      "token_id_hash": det.token_id_hash if det else None, "metodo": det.metodo if det else "SENHA",
                      "escopo": s.escopo, "situacao_sessao": situacao,
                      "revogacao": det.motivo_revogacao if det else None,
                      "revogada_por": nomes.get(det.revogada_por) if det else None})
    return saida


def _sessao_administravel(db, ctx, s) -> bool:
    """claude-2 — pentest PT07: sessão de usuário fora do alcance do executor não aparece nem é revogada."""
    from app.modules.core.models import Usuario as _U
    from app.modules.seguranca import service as _seg
    return _seg.pode_administrar(db, ctx.usuario, db.get(_U, s.usuario_id), "consultar", "SEG_DISPOSITIVOS")


@router.get("/seguranca/sessoes/{id}/eventos")
def eventos_sessao(id: int, ctx: Contexto = Depends(perm("SEG_DISPOSITIVOS", "consultar")),
                   db: Session = Depends(get_db)):
    s = db.get(Sessao, id)
    if s is None or not _sessao_administravel(db, ctx, s):  # claude-2 — pentest PT07
        raise HTTPException(404, "Sessão não encontrada")
    det = db.scalars(select(SessaoDetalhe).where(SessaoDetalhe.sessao_id == id)).first()
    eventos = [{"tipo": "LOGIN", "data": s.criada_em, "ip_truncado": aut.ip_truncado(s.ip),
                "resultado": f"sessão {s.escopo.lower()} ({det.metodo if det else 'SENHA'})"}]
    fim = det.revogada_em if det and det.revogada_em else min(s.expira_em, agora())
    for a in db.scalars(select(Auditoria).where(Auditoria.usuario_id == s.usuario_id, Auditoria.metodo != "LOGIN",
                                                Auditoria.data_hora >= s.criada_em, Auditoria.data_hora <= fim)
                        .order_by(Auditoria.id).limit(200)):
        eventos.append({"tipo": a.metodo, "data": a.data_hora, "ip_truncado": aut.ip_truncado(a.ip),
                        "resultado": f"{a.rota} → {a.status}"})
    if s.revogada:
        eventos.append({"tipo": "REVOGACAO", "data": det.revogada_em if det else None,
                        "ip_truncado": None, "resultado": det.motivo_revogacao if det else "revogada"})
    return eventos


@router.post("/seguranca/sessoes/{id}/revogar")
def revogar_sessao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("SEG_DISPOSITIVOS", "excluir")),
                   db: Session = Depends(get_db)):
    s = db.get(Sessao, id)
    if s is None or not _sessao_administravel(db, ctx, s):  # claude-2 — pentest PT07
        raise HTTPException(404, "Sessão não encontrada")
    if s.revogada:
        raise RegraNegocio("Sessão já revogada")
    aut.revogar_sessao(db, s, ctx.usuario.id, dados.motivo)
    db.commit()
    return {"id": s.id, "revogada": True}


@router.get("/seguranca/dispositivos", dependencies=[Depends(_alcance_global)])  # claude-2 — pentest PT08
def listar_dispositivos(usuario_id: int | None = None, ctx: Contexto = Depends(perm("SEG_DISPOSITIVOS", "consultar")),
                        db: Session = Depends(get_db)):
    nomes, momento = _nomes(db), agora()
    stmt = select(Dispositivo).order_by(Dispositivo.ultimo_acesso.desc()).limit(1000)
    if usuario_id:
        stmt = stmt.where(Dispositivo.usuario_id == usuario_id)
    saida = []
    for d in db.scalars(stmt):
        ativas = db.scalar(select(func.count()).select_from(SessaoDetalhe).join(
            Sessao, Sessao.id == SessaoDetalhe.sessao_id).where(SessaoDetalhe.dispositivo_id == d.id,
                                                                Sessao.revogada.is_(False), Sessao.expira_em > momento))
        saida.append({**serial(d), "usuario": nomes.get(d.usuario_id), "sessoes_ativas": ativas,
                      "confiavel": aut.dispositivo_confiavel(d)})
    return saida


@router.post("/seguranca/dispositivos/{id}/confiar")
def confiar_dispositivo(id: int, ctx: Contexto = Depends(perm("SEG_DISPOSITIVOS", "alterar")),
                        db: Session = Depends(get_db)):
    d = db.get(Dispositivo, id)
    if d is None:
        raise HTTPException(404, "Dispositivo não encontrado")
    dias = aut.politica_acesso(db).dispositivo_confiavel_dias
    if not dias:
        raise RegraNegocio("A política de acesso não permite dispositivo confiável (dias = 0)")
    if d.bloqueado:
        raise RegraNegocio("Dispositivo bloqueado não pode ser marcado como confiável")
    d.confiavel_ate = agora() + timedelta(days=dias)
    db.commit()
    return serial(d)


@router.post("/seguranca/dispositivos/{id}/bloquear")
def bloquear_dispositivo(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("SEG_DISPOSITIVOS", "alterar")),
                         db: Session = Depends(get_db)):
    d = db.get(Dispositivo, id)
    if d is None:
        raise HTTPException(404, "Dispositivo não encontrado")
    d.bloqueado, d.confiavel_ate = True, None
    n = 0
    for s in db.scalars(select(Sessao).join(SessaoDetalhe, SessaoDetalhe.sessao_id == Sessao.id).where(
            SessaoDetalhe.dispositivo_id == d.id, Sessao.revogada.is_(False))):
        aut.revogar_sessao(db, s, ctx.usuario.id, f"dispositivo bloqueado: {dados.motivo}")
        n += 1
    db.commit()
    return {**serial(d), "sessoes_revogadas": n}


@router.post("/seguranca/dispositivos/{id}/desbloquear")
def desbloquear_dispositivo(id: int, ctx: Contexto = Depends(perm("SEG_DISPOSITIVOS", "alterar")),
                            db: Session = Depends(get_db)):
    d = db.get(Dispositivo, id)
    if d is None:
        raise HTTPException(404, "Dispositivo não encontrado")
    if not d.bloqueado:
        raise RegraNegocio("Dispositivo não está bloqueado")
    d.bloqueado = False
    db.commit()
    return serial(d)


# ======================================================================================================
# Rotação de credenciais técnicas (ERP-0361)
# ======================================================================================================

class CredencialIn(BaseModel):
    tipo: Literal["SCIM", "OIDC", "EXTERNA"]
    aplicativo: str = Field(min_length=2, max_length=80)
    cofre_segredo: str | None = Field(default=None, max_length=200)
    provedor_id: int | None = None
    escopos: str = ""
    vigencia_inicio: date
    vigencia_fim: date | None = None
    periodicidade_dias: int = Field(default=90, ge=1, le=365)
    responsavel_id: int
    perfil_padrao_id: int | None = None
    ambiente: AMBIENTES = "PRODUCAO"


def _credencial_out(db: Session, c: CredencialTecnica) -> dict:
    nomes = _nomes(db)
    d = serial(c, "rotacoes", excluir=("segredo_hash",))
    for r in d["rotacoes"]:
        r["operador"] = nomes.get(r["operador_id"])
    d["responsavel"] = nomes.get(c.responsavel_id)
    d["rotacao_vencida"] = c.status == "ATIVA" and c.proxima_rotacao < date.today()
    return d


def _validar_credencial(db: Session, dados: CredencialIn) -> dict:
    gov.usuario_ou_erro(db, dados.responsavel_id, "Responsável")
    if dados.vigencia_fim and dados.vigencia_fim <= dados.vigencia_inicio:
        raise RegraNegocio("Fim da vigência deve ser posterior ao início")
    if dados.vigencia_fim and (dados.vigencia_fim - dados.vigencia_inicio).days > 730:
        raise RegraNegocio("Credencial técnica vale no máximo 2 anos")
    d = dados.model_dump()
    if dados.tipo == "EXTERNA":
        d["cofre_segredo"] = gov.validar_referencia_cofre(dados.cofre_segredo)
    elif dados.tipo == "OIDC":
        if not dados.provedor_id or db.get(ProvedorIdentidade, dados.provedor_id) is None:
            raise RegraNegocio("Credencial OIDC exige o provedor de identidade")
    elif dados.tipo == "SCIM":
        if dados.perfil_padrao_id and db.get(Perfil, dados.perfil_padrao_id) is None:
            raise RegraNegocio("Perfil padrão inexistente")
        d["escopos"] = dados.escopos or "scim:usuarios,scim:grupos"
    return d


@router.get("/seguranca/credenciais")
def listar_credenciais(ctx: Contexto = Depends(perm("SEG_CREDENCIAIS", "consultar")), db: Session = Depends(get_db)):
    return [_credencial_out(db, c) for c in db.scalars(select(CredencialTecnica).where(
        CredencialTecnica.coligada_id == ctx.coligada.id).order_by(CredencialTecnica.proxima_rotacao))]


@router.get("/seguranca/credenciais/chaves-api")
def chaves_api(ctx: Contexto = Depends(perm("SEG_CREDENCIAIS", "consultar")), db: Session = Depends(get_db)):
    """Chaves de API das integrações (somente leitura; são geridas em Integrações > Sistemas e credenciais)."""
    from app.modules.integracoes.models import ChaveApi, SistemaExterno
    return [{"id": k.id, "aplicativo": s.nome, "id_credencial": k.prefixo, "escopos": k.escopos,
             "vigencia_inicio": k.vigencia_inicio, "vigencia_fim": k.vigencia_fim, "ultimo_uso": k.ultimo_uso,
             "ativa": k.ativa and not k.revogada_em, "gestao": "/integracoes/sistemas"}
            for k, s in db.execute(select(ChaveApi, SistemaExterno).join(SistemaExterno, SistemaExterno.id ==
                                                                         ChaveApi.sistema_id)
                                   .where(ChaveApi.coligada_id == ctx.coligada.id))]


@router.get("/seguranca/credenciais/{id}")
def obter_credencial(id: int, ctx: Contexto = Depends(perm("SEG_CREDENCIAIS", "consultar")),
                     db: Session = Depends(get_db)):
    return _credencial_out(db, _da_coligada(db, CredencialTecnica, id, ctx, "Credencial"))


@router.post("/seguranca/credenciais", status_code=201)
def criar_credencial(dados: CredencialIn, ctx: Contexto = Depends(perm("SEG_CREDENCIAIS", "incluir")),
                     db: Session = Depends(get_db)):
    d = _validar_credencial(db, dados)
    prefixo = {"SCIM": "scim", "OIDC": "oidc", "EXTERNA": "ext"}[dados.tipo]
    c = CredencialTecnica(**d, coligada_id=ctx.coligada.id, id_credencial=f"{prefixo}_{secrets.token_hex(6)}",
                          proxima_rotacao=dados.vigencia_inicio + timedelta(days=dados.periodicidade_dias),
                          status="ATIVA")
    db.add(c)
    db.flush()
    token = gov.gerar_token_scim(c) if dados.tipo == "SCIM" else None
    db.commit()
    return {**_credencial_out(db, c), "token": token,
            "aviso": "Guarde o token agora: ele não será exibido novamente" if token else None}


@router.put("/seguranca/credenciais/{id}")
def alterar_credencial(id: int, dados: CredencialIn, ctx: Contexto = Depends(perm("SEG_CREDENCIAIS", "alterar")),
                       db: Session = Depends(get_db)):
    c = _da_coligada(db, CredencialTecnica, id, ctx, "Credencial")
    if c.status != "ATIVA":
        raise RegraNegocio("Credencial revogada ou expirada não pode ser alterada")
    if dados.tipo != c.tipo:
        raise RegraNegocio("O tipo da credencial não pode ser alterado")
    d = _validar_credencial(db, dados)
    if c.tipo == "EXTERNA" and d["cofre_segredo"] != c.cofre_segredo:
        raise RegraNegocio("Troca de segredo no cofre é feita pela ação Rotacionar (fica registrada)")
    for campo, valor in d.items():
        setattr(c, campo, valor)
    db.commit()
    return _credencial_out(db, c)


class RotacaoIn(BaseModel):
    nova_referencia: str | None = None
    novo_segredo: str | None = None


@router.post("/seguranca/credenciais/{id}/rotacionar")
def rotacionar_credencial(id: int, dados: RotacaoIn, ctx: Contexto = Depends(perm("SEG_CREDENCIAIS", "rotacionar")),
                          db: Session = Depends(get_db)):
    c = _da_coligada(db, CredencialTecnica, id, ctx, "Credencial")
    token = gov.rotacionar(db, c, ctx.usuario, dados.nova_referencia, dados.novo_segredo)
    db.commit()
    return {**_credencial_out(db, c), "token": token}


@router.post("/seguranca/credenciais/{id}/revogar")
def revogar_credencial(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("SEG_CREDENCIAIS", "revogar")),
                       db: Session = Depends(get_db)):
    c = _da_coligada(db, CredencialTecnica, id, ctx, "Credencial")
    if c.status != "ATIVA":
        raise RegraNegocio("Credencial já revogada ou expirada")
    c.status = "REVOGADA"
    from app.modules.seguranca.identidades_models import RotacaoCredencial
    c.rotacoes.append(RotacaoCredencial(data=agora(), operador_id=ctx.usuario.id,
                                        resultado=f"revogada: {dados.motivo}"[:200], revogada=True))
    db.commit()
    return _credencial_out(db, c)


# ======================================================================================================
# Logs imutáveis (ERP-0366)
# ======================================================================================================

class EventoLogIn(BaseModel):
    entidade: str = Field(min_length=2, max_length=60)
    tipo_evento: str = Field(min_length=2, max_length=20)
    registro_id: str | None = Field(default=None, max_length=40)
    justificativa: str
    valor_antes: dict | None = None
    valor_depois: dict | None = None
    documento_id: str | None = Field(default=None, max_length=60)


def _log_out(e: LogImutavel, nomes: dict) -> dict:
    import json
    d = serial(e)
    d["usuario"] = nomes.get(e.usuario_id)
    d["campos_alterados"] = json.loads(e.campos_alterados) if e.campos_alterados else []
    return d


@router.get("/seguranca/logs-imutaveis/verificacao", dependencies=[Depends(_alcance_global)])  # claude-2 — pentest PT08
def verificar_logs(ctx: Contexto = Depends(perm("SEG_LOGS", "verificar")), db: Session = Depends(get_db)):
    return gov.verificar_cadeia(db)


@router.post("/seguranca/logs-imutaveis/selar")
def selar_logs(ctx: Contexto = Depends(perm("SEG_LOGS", "selar")), db: Session = Depends(get_db)):
    r = gov.selar(db)
    db.commit()
    return r


@router.get("/seguranca/logs-imutaveis", dependencies=[Depends(_alcance_global)])  # claude-2 — pentest PT08
def listar_logs(entidade: str | None = None, registro_id: str | None = None, tipo_evento: str | None = None,
                de: date | None = None, ate: date | None = None, limit: int = Query(300, le=5000),
                ctx: Contexto = Depends(perm("SEG_LOGS", "consultar")), db: Session = Depends(get_db)):
    stmt = select(LogImutavel).order_by(LogImutavel.sequencia.desc()).limit(limit)
    if entidade:
        stmt = stmt.where(LogImutavel.entidade == entidade)
    if registro_id:
        stmt = stmt.where(LogImutavel.registro_id == registro_id)
    if tipo_evento:
        stmt = stmt.where(LogImutavel.tipo_evento == tipo_evento)
    if de:  # o livro guarda o instante em UTC; o filtro vem em datas locais
        stmt = stmt.where(LogImutavel.timestamp_utc >= relogio.para_utc_sem_fuso(datetime.combine(de, datetime.min.time())))
    if ate:
        stmt = stmt.where(LogImutavel.timestamp_utc <= relogio.para_utc_sem_fuso(datetime.combine(ate, datetime.max.time())))
    nomes = _nomes(db)
    return [_log_out(e, nomes) for e in db.scalars(stmt)]


@router.get("/seguranca/logs-imutaveis/{id}", dependencies=[Depends(_alcance_global)])  # claude-2 — pentest PT08
def obter_log(id: int, ctx: Contexto = Depends(perm("SEG_LOGS", "consultar")), db: Session = Depends(get_db)):
    e = db.get(LogImutavel, id)
    if e is None:
        raise HTTPException(404, "Evento não encontrado")
    return _log_out(e, _nomes(db))


@router.post("/seguranca/logs-imutaveis", status_code=201)
def registrar_log(dados: EventoLogIn, ctx: Contexto = Depends(perm("SEG_LOGS", "incluir")),
                  db: Session = Depends(get_db)):
    e = gov.registrar_evento(db, **dados.model_dump())
    db.commit()
    return _log_out(e, _nomes(db))


# ======================================================================================================
# Gestão de incidentes de segurança (ERP-0367)
# ======================================================================================================

class AcaoIncidenteIn(BaseModel):
    descricao: str = Field(min_length=3, max_length=300)
    responsavel_id: int | None = None
    prazo: date | None = None
    evidencia: str | None = Field(default=None, max_length=500)
    concluida: bool = False


class IncidenteIn(BaseModel):
    titulo: str = Field(min_length=5, max_length=150)
    origem_deteccao: Literal["MONITORAMENTO", "USUARIO", "AUDITORIA", "TERCEIRO", "AUTOMATICO"]
    severidade: Literal["BAIXA", "MEDIA", "ALTA", "CRITICA"]
    data_descoberta: datetime
    ativos_afetados: str = Field(min_length=3)
    responsavel_investigacao_id: int
    medidas_contencao: str | None = None
    envolve_dados_pessoais: bool = False
    causa_raiz: str | None = None
    licoes_aprendidas: str | None = None
    ambiente: AMBIENTES = "PRODUCAO"
    acoes: list[AcaoIncidenteIn] = []


def _incidente_out(db: Session, i: IncidenteSeguranca) -> dict:
    nomes = _nomes(db)
    d = serial(i, "acoes")
    for a in d["acoes"]:
        a["responsavel"] = nomes.get(a["responsavel_id"])
    d["responsavel_investigacao"] = nomes.get(i.responsavel_investigacao_id)
    if i.envolve_dados_pessoais:
        d["aviso_lgpd"] = "Envolve dados pessoais: avalie a comunicação à ANPD em Privacidade > Incidentes"
    return d


@router.get("/seguranca/incidentes")
def listar_incidentes(status: str | None = None, severidade: str | None = None,
                      ctx: Contexto = Depends(perm("SEG_INCIDENTES", "consultar")), db: Session = Depends(get_db)):
    stmt = select(IncidenteSeguranca).where(IncidenteSeguranca.coligada_id == ctx.coligada.id).order_by(
        IncidenteSeguranca.id.desc())
    if status:
        stmt = stmt.where(IncidenteSeguranca.status == status)
    if severidade:
        stmt = stmt.where(IncidenteSeguranca.severidade == severidade)
    return [_incidente_out(db, i) for i in db.scalars(stmt)]


@router.get("/seguranca/incidentes/{id}")
def obter_incidente(id: int, ctx: Contexto = Depends(perm("SEG_INCIDENTES", "consultar")),
                    db: Session = Depends(get_db)):
    return _incidente_out(db, _da_coligada(db, IncidenteSeguranca, id, ctx, "Incidente"))


def _validar_incidente(db: Session, dados: IncidenteIn) -> None:
    gov.usuario_ou_erro(db, dados.responsavel_investigacao_id, "Responsável pela investigação")
    if dados.data_descoberta.replace(tzinfo=None) > datetime.now() + timedelta(minutes=5):
        raise RegraNegocio("Data da descoberta não pode ser futura")


@router.post("/seguranca/incidentes", status_code=201)
def criar_incidente(dados: IncidenteIn, ctx: Contexto = Depends(perm("SEG_INCIDENTES", "incluir")),
                    db: Session = Depends(get_db)):
    _validar_incidente(db, dados)
    i = IncidenteSeguranca(**dados.model_dump(exclude={"acoes"}), coligada_id=ctx.coligada.id, status="ABERTO",
                           id_incidente=gov.novo_id_incidente(db, ctx.coligada.id))
    i.data_descoberta = i.data_descoberta.replace(tzinfo=None)
    i.acoes = [AcaoIncidente(**a.model_dump()) for a in dados.acoes]
    db.add(i)
    db.commit()
    return _incidente_out(db, i)


@router.put("/seguranca/incidentes/{id}")
def alterar_incidente(id: int, dados: IncidenteIn, ctx: Contexto = Depends(perm("SEG_INCIDENTES", "alterar")),
                      db: Session = Depends(get_db)):
    i = _da_coligada(db, IncidenteSeguranca, id, ctx, "Incidente")
    if i.status in ("ENCERRADO", "CANCELADO"):
        raise RegraNegocio("Incidente encerrado não pode ser alterado")
    _validar_incidente(db, dados)
    for campo, valor in dados.model_dump(exclude={"acoes"}).items():
        setattr(i, campo, valor)
    i.data_descoberta = i.data_descoberta.replace(tzinfo=None)
    i.acoes.clear()
    db.flush()
    i.acoes.extend(AcaoIncidente(**a.model_dump()) for a in dados.acoes)
    db.commit()
    return _incidente_out(db, i)


class TransicaoIncidenteIn(BaseModel):
    acao: Literal["investigar", "conter", "erradicar", "encerrar", "cancelar"]
    motivo: str | None = None
    revogar_sessoes_de: list[int] = []


@router.post("/seguranca/incidentes/{id}/transicao")
def transicionar_incidente(id: int, dados: TransicaoIncidenteIn,
                           ctx: Contexto = Depends(perm("SEG_INCIDENTES", "consultar")), db: Session = Depends(get_db)):
    ctx.exigir("SEG_INCIDENTES", dados.acao)
    i = _da_coligada(db, IncidenteSeguranca, id, ctx, "Incidente")
    gov.transicionar_incidente(db, i, dados.acao, dados.revogar_sessoes_de, dados.motivo)
    db.commit()
    return _incidente_out(db, i)


# ======================================================================================================
# Recertificação e desligamento (ERP-0368)
# ======================================================================================================

class DesligamentoIn(BaseModel):
    usuario_id: int
    data_efetiva: date
    motivo_alteracao: str = Field(min_length=10)
    revogar_sessoes: bool = True
    revogar_tokens: bool = True
    transferir_tarefas_para_id: int | None = None
    conferente_rh_gestor_id: int
    ambiente: AMBIENTES = "PRODUCAO"


def _desligamento_out(db: Session, d: Desligamento) -> dict:
    nomes = _nomes(db)
    saida = serial(d, "sistemas")
    saida.update(usuario=nomes.get(d.usuario_id), conferente=nomes.get(d.conferente_rh_gestor_id),
                 solicitante=nomes.get(d.solicitante_id), transferir_para=nomes.get(d.transferir_tarefas_para_id))
    return saida


def _validar_desligamento(db: Session, ctx: Contexto, dados: DesligamentoIn, id_atual: int = 0) -> None:
    u = gov.usuario_ou_erro(db, dados.usuario_id)
    if u.id == ctx.usuario.id:
        raise RegraNegocio("Você não pode abrir o próprio desligamento")
    if not u.ativo:
        raise RegraNegocio("Usuário já está inativo")
    conf = gov.usuario_ou_erro(db, dados.conferente_rh_gestor_id, "Conferente RH/gestor")
    if conf.id in (u.id, ctx.usuario.id):
        raise RegraNegocio("O conferente deve ser outra pessoa (nem o desligado nem quem abre o processo)")
    if dados.transferir_tarefas_para_id:
        destino = gov.usuario_ou_erro(db, dados.transferir_tarefas_para_id, "Destinatário das tarefas")
        if destino.id == u.id or not destino.ativo:
            raise RegraNegocio("Destinatário das tarefas deve ser outro usuário ativo")
    if db.scalar(select(Desligamento.id).where(Desligamento.usuario_id == u.id, Desligamento.id != id_atual,
                                               Desligamento.status.in_(("RASCUNHO", "CONFERIDO")))):
        raise RegraNegocio("Já existe desligamento em andamento para este usuário")


@router.get("/seguranca/desligamentos")
def listar_desligamentos(ctx: Contexto = Depends(perm("SEG_DESLIGAMENTOS", "consultar")),
                         db: Session = Depends(get_db)):
    return [_desligamento_out(db, d) for d in db.scalars(select(Desligamento).where(
        Desligamento.coligada_id == ctx.coligada.id).order_by(Desligamento.id.desc()))]


@router.get("/seguranca/desligamentos/{id}")
def obter_desligamento(id: int, ctx: Contexto = Depends(perm("SEG_DESLIGAMENTOS", "consultar")),
                       db: Session = Depends(get_db)):
    return _desligamento_out(db, _da_coligada(db, Desligamento, id, ctx, "Desligamento"))


@router.post("/seguranca/desligamentos", status_code=201)
def criar_desligamento(dados: DesligamentoIn, ctx: Contexto = Depends(perm("SEG_DESLIGAMENTOS", "incluir")),
                       db: Session = Depends(get_db)):
    _validar_desligamento(db, ctx, dados)
    d = Desligamento(**dados.model_dump(), coligada_id=ctx.coligada.id, solicitante_id=ctx.usuario.id,
                     status="RASCUNHO")
    db.add(d)
    db.flush()
    gov.fotografar_desligamento(db, d)
    db.commit()
    return _desligamento_out(db, d)


@router.put("/seguranca/desligamentos/{id}")
def alterar_desligamento(id: int, dados: DesligamentoIn, ctx: Contexto = Depends(perm("SEG_DESLIGAMENTOS", "alterar")),
                         db: Session = Depends(get_db)):
    d = _da_coligada(db, Desligamento, id, ctx, "Desligamento")
    if d.status != "RASCUNHO":
        raise RegraNegocio("Somente desligamento em rascunho pode ser alterado")
    if dados.usuario_id != d.usuario_id:
        raise RegraNegocio("O usuário do desligamento não pode ser trocado; cancele e abra outro")
    _validar_desligamento(db, ctx, dados, d.id)
    for campo, valor in dados.model_dump().items():
        setattr(d, campo, valor)
    gov.fotografar_desligamento(db, d)
    db.commit()
    return _desligamento_out(db, d)


@router.post("/seguranca/desligamentos/{id}/conferir")
def conferir_desligamento(id: int, ctx: Contexto = Depends(perm("SEG_DESLIGAMENTOS", "conferir")),
                          db: Session = Depends(get_db)):
    d = _da_coligada(db, Desligamento, id, ctx, "Desligamento")
    if d.status != "RASCUNHO":
        raise RegraNegocio("Somente desligamento em rascunho pode ser conferido")
    if ctx.usuario.id != d.conferente_rh_gestor_id:
        raise RegraNegocio("Somente o conferente RH/gestor designado confere o desligamento")
    d.status, d.conferido_em = "CONFERIDO", agora()
    db.commit()
    return _desligamento_out(db, d)


@router.post("/seguranca/desligamentos/{id}/executar")
def executar_desligamento(id: int, ctx: Contexto = Depends(perm("SEG_DESLIGAMENTOS", "executar")),
                          db: Session = Depends(get_db)):
    d = gov.executar_desligamento(db, _da_coligada(db, Desligamento, id, ctx, "Desligamento"), ctx.usuario)
    db.commit()
    return _desligamento_out(db, d)


@router.post("/seguranca/desligamentos/{id}/cancelar")
def cancelar_desligamento(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("SEG_DESLIGAMENTOS", "cancelar")),
                          db: Session = Depends(get_db)):
    d = _da_coligada(db, Desligamento, id, ctx, "Desligamento")
    if d.status not in ("RASCUNHO", "CONFERIDO"):
        raise RegraNegocio("Desligamento executado não pode ser cancelado")
    d.status = "CANCELADO"
    d.motivo_alteracao = f"{d.motivo_alteracao}\nCancelado: {dados.motivo}"
    db.commit()
    return _desligamento_out(db, d)
