import re
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.core.models import Coligada, Filial, Usuario
from app.modules.seguranca import service as seg
from app.modules.seguranca.models import (
    Auditoria, AuditoriaAlteracao, Perfil, PerfilPermissao, Sessao, UsuarioAcesso, UsuarioFilial,
)
from app.modules.seguranca.recursos import RECURSOS, SISTEMAS
from app.security import (
    agora, criar_sessao, get_current_user, get_user_qualquer_escopo, require_admin, verify_password,
)

router = APIRouter(tags=["Segurança"])
MSG_LOGIN = "Usuário ou senha inválidos, ou usuário bloqueado"


class Orm(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- Autenticação -----------------------------------------------------------------

@router.post("/auth/login")
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    email = form.username.strip().lower()
    user = db.scalar(select(Usuario).where(Usuario.email == email))
    ip = request.client.host if request.client else None
    hoje = date.today()

    def registrar(status: int, detalhe: str):
        db.add(Auditoria(data_hora=agora(), usuario_id=user.id if user else None, usuario_email=email, ip=ip,
                   metodo="LOGIN", rota="/auth/login", status=status, detalhe=detalhe))
        db.commit()

    # mensagem única: não revela se o usuário existe nem o motivo exato
    if user is None or not user.ativo or seg.esta_bloqueado(user):
        registrar(401, "usuário inexistente, inativo ou bloqueado")
        raise HTTPException(401, MSG_LOGIN)
    if not verify_password(form.password, user.senha_hash):
        seg.registrar_falha_login(db, user)
        registrar(401, "senha incorreta")
        raise HTTPException(401, MSG_LOGIN)
    if (user.acesso_inicio and hoje < user.acesso_inicio) or (user.acesso_fim and hoje > user.acesso_fim):
        registrar(401, "fora do período de acesso")
        raise HTTPException(401, MSG_LOGIN)
    user.tentativas_falhas, user.bloqueado_ate = 0, None
    politica = seg.politica(db)
    escopo = "TROCAR_SENHA" if seg.senha_expirada(db, user) else "COMPLETO"
    token = criar_sessao(db, user.id, escopo, ip, 10 if escopo == "TROCAR_SENHA" else politica.sessao_minutos)
    user.ultimo_acesso = agora()
    registrar(200, f"login {escopo.lower()}")
    return {"access_token": token, "token_type": "bearer", "trocar_senha": escopo == "TROCAR_SENHA",
            "usuario": {"id": user.id, "nome": user.nome, "email": user.email, "admin": user.admin}}


class TrocaSenhaIn(BaseModel):
    senha_atual: str
    nova_senha: str


@router.post("/auth/trocar-senha")
def trocar_senha(dados: TrocaSenhaIn, request: Request, sessao=Depends(get_user_qualquer_escopo),
                 db: Session = Depends(get_db)):
    user, atual = sessao
    if not verify_password(dados.senha_atual, user.senha_hash):
        raise RegraNegocio("Senha atual incorreta")
    seg.definir_senha(db, user, dados.nova_senha)
    for s in db.scalars(select(Sessao).where(Sessao.usuario_id == user.id, Sessao.revogada.is_(False))):
        s.revogada = True
    token = criar_sessao(db, user.id, "COMPLETO", request.client.host if request.client else None,
                         seg.politica(db).sessao_minutos)
    db.commit()
    return {"access_token": token, "token_type": "bearer"}


@router.post("/auth/logout", status_code=204)
def logout(sessao=Depends(get_user_qualquer_escopo), db: Session = Depends(get_db)):
    sessao[1].revogada = True
    db.commit()


@router.get("/auth/me")
def me(ctx: seg.Contexto = Depends(seg.get_ctx), db: Session = Depends(get_db)):
    u = ctx.usuario
    return {
        "usuario": {"id": u.id, "nome": u.nome, "email": u.email, "admin": u.admin},
        "coligada": {"id": ctx.coligada.id, "codigo": ctx.coligada.codigo, "nome": ctx.coligada.nome_fantasia
                     or ctx.coligada.razao_social},
        "filial_id": ctx.filial.id if ctx.filial else None,
        "coligadas": [{"id": c.id, "codigo": c.codigo, "nome": c.nome_fantasia or c.razao_social}
                      for c in seg.coligadas_permitidas(db, u)],
        "filiais": [{"id": f.id, "codigo": f.codigo, "nome": f.nome_fantasia or f.razao_social}
                    for f in ctx.filiais_permitidas],
        "permissoes": {r: sorted(a) for r, a in ctx.perms.items() if a},
        "supervisor": sorted(ctx.supervisor),
    }


@router.get("/seguranca/recursos")
def recursos(_: Usuario = Depends(get_current_user)):
    return {"sistemas": SISTEMAS, "recursos": [{"recurso": r, "sistema": v[0], "descricao": v[1], "acoes": list(v[2])}
                                               for r, v in RECURSOS.items()]}


# ---- Usuários -----------------------------------------------------------------------

class UsuarioIn(BaseModel):
    nome: str = Field(min_length=3, max_length=120)
    email: str = Field(max_length=160)
    senha: str | None = None
    ativo: bool = True
    admin: bool = False
    trocar_senha: bool = True
    acesso_inicio: date | None = None
    acesso_fim: date | None = None

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("E-mail inválido")
        return v


class UsuarioOut(Orm):
    id: int
    nome: str
    email: str
    ativo: bool
    admin: bool
    trocar_senha: bool
    bloqueado_ate: datetime | None
    acesso_inicio: date | None
    acesso_fim: date | None
    ultimo_acesso: datetime | None


def _admins_ativos(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Usuario).where(Usuario.admin, Usuario.ativo))


@router.get("/usuarios", response_model=list[UsuarioOut])
def listar_usuarios(ctx: seg.Contexto = Depends(seg.perm("SEG_USUARIOS")), db: Session = Depends(get_db)):
    stmt = select(Usuario).order_by(Usuario.nome)
    if not ctx.usuario.admin:  # supervisor vê os usuários com acesso à coligada
        stmt = stmt.where(Usuario.id.in_(select(UsuarioAcesso.usuario_id).where(
            UsuarioAcesso.coligada_id == ctx.coligada.id)))
    return db.scalars(stmt).all()


@router.post("/usuarios", response_model=UsuarioOut, status_code=201)
def criar_usuario(dados: UsuarioIn, ctx: seg.Contexto = Depends(seg.perm("SEG_USUARIOS")),
                  db: Session = Depends(get_db)):
    if dados.admin and not ctx.usuario.admin:
        raise HTTPException(403, "Somente o administrador pode criar outro administrador")
    if not dados.senha:
        raise RegraNegocio("Informe a senha inicial")
    if dados.acesso_inicio and dados.acesso_fim and dados.acesso_fim < dados.acesso_inicio:
        raise RegraNegocio("Fim do período de acesso anterior ao início")
    user = Usuario(**dados.model_dump(exclude={"senha", "trocar_senha"}), senha_hash="")
    seg.validar_senha(db, None, dados.senha, dados.nome, dados.email)
    db.add(user)
    db.flush()
    seg.definir_senha(db, user, dados.senha, trocar_no_proximo_login=dados.trocar_senha)
    db.commit()
    return user


@router.put("/usuarios/{id}", response_model=UsuarioOut)
def atualizar_usuario(id: int, dados: UsuarioIn, ctx: seg.Contexto = Depends(seg.perm("SEG_USUARIOS")),
                      db: Session = Depends(get_db)):
    user = db.get(Usuario, id)
    if user is None:
        raise HTTPException(404, "Usuário não encontrado")
    if (dados.admin != user.admin or user.admin) and not ctx.usuario.admin:
        raise HTTPException(403, "Somente o administrador altera administradores")
    if user.id == ctx.usuario.id and (not dados.ativo or not dados.admin and user.admin):
        raise RegraNegocio("Você não pode inativar nem retirar o próprio acesso de administrador")
    if user.admin and (not dados.admin or not dados.ativo) and _admins_ativos(db) <= 1:
        raise RegraNegocio("O sistema precisa de ao menos um administrador ativo")
    for campo, valor in dados.model_dump(exclude={"senha"}).items():
        setattr(user, campo, valor)
    if dados.senha:
        seg.definir_senha(db, user, dados.senha, trocar_no_proximo_login=dados.trocar_senha)
    if not dados.ativo:
        for s in db.scalars(select(Sessao).where(Sessao.usuario_id == id, Sessao.revogada.is_(False))):
            s.revogada = True
    db.commit()
    return user


@router.post("/usuarios/{id}/desbloquear", response_model=UsuarioOut)
def desbloquear(id: int, _: seg.Contexto = Depends(seg.perm("SEG_USUARIOS", "alterar")), db: Session = Depends(get_db)):
    user = db.get(Usuario, id)
    if user is None:
        raise HTTPException(404, "Usuário não encontrado")
    user.bloqueado_ate, user.tentativas_falhas = None, 0
    db.commit()
    return user


class AcessoIn(BaseModel):
    coligada_id: int
    sistema: str
    perfil_id: int | None = None
    supervisor: bool = False


class AcessosIn(BaseModel):
    acessos: list[AcessoIn]
    filiais: list[int] = []  # filiais permitidas (vazio = todas das coligadas com acesso)


@router.get("/usuarios/{id}/acessos")
def obter_acessos(id: int, _: seg.Contexto = Depends(seg.perm("SEG_USUARIOS")), db: Session = Depends(get_db)):
    return {
        "acessos": [{"coligada_id": a.coligada_id, "sistema": a.sistema, "perfil_id": a.perfil_id,
                     "supervisor": a.supervisor}
                    for a in db.scalars(select(UsuarioAcesso).where(UsuarioAcesso.usuario_id == id))],
        "filiais": list(db.scalars(select(UsuarioFilial.filial_id).where(UsuarioFilial.usuario_id == id))),
    }


@router.put("/usuarios/{id}/acessos")
def salvar_acessos(id: int, dados: AcessosIn, ctx: seg.Contexto = Depends(seg.perm("SEG_USUARIOS", "alterar")),
                   db: Session = Depends(get_db)):
    """Supervisor só altera acessos dos sistemas e coligadas em que é supervisor."""
    alvo = db.get(Usuario, id)
    if alvo is None:
        raise HTTPException(404, "Usuário não encontrado")
    atuais = list(db.scalars(select(UsuarioAcesso).where(UsuarioAcesso.usuario_id == id)))
    novos = {(a.coligada_id, a.sistema): a for a in dados.acessos}
    tocados = {(a.coligada_id, a.sistema) for a in atuais} | set(novos)
    for coligada_id, sistema in tocados:
        if sistema not in SISTEMAS:
            raise RegraNegocio(f"Sistema inválido: {sistema}")
        if not ctx.usuario.admin:
            _, sup = seg.permissoes(db, ctx.usuario, coligada_id)
            if sistema not in sup:
                atual = next((a for a in atuais if (a.coligada_id, a.sistema) == (coligada_id, sistema)), None)
                novo = novos.get((coligada_id, sistema))
                if (atual is None) != (novo is None) or (atual and novo and (
                        atual.perfil_id, atual.supervisor) != (novo.perfil_id, novo.supervisor)):
                    raise HTTPException(403, f"Você não é supervisor de {sistema} na coligada {coligada_id}")
    for a in dados.acessos:
        if db.get(Coligada, a.coligada_id) is None:
            raise RegraNegocio("Coligada inválida")
        if a.perfil_id:
            perfil = db.get(Perfil, a.perfil_id)
            if perfil is None or perfil.sistema != a.sistema:
                raise RegraNegocio(f"Perfil não pertence ao sistema {a.sistema}")
        if not a.perfil_id and not a.supervisor:
            raise RegraNegocio(f"Informe perfil ou supervisor para {a.sistema}")
    for a in atuais:
        db.delete(a)
    db.flush()
    db.add_all(UsuarioAcesso(usuario_id=id, **a.model_dump()) for a in dados.acessos)
    coligadas_ok = {a.coligada_id for a in dados.acessos}
    for f_id in dados.filiais:
        filial = db.get(Filial, f_id)
        if filial is None or filial.coligada_id not in coligadas_ok:
            raise RegraNegocio("Filial fora das coligadas liberadas ao usuário")
    db.execute(UsuarioFilial.__table__.delete().where(UsuarioFilial.usuario_id == id))
    db.add_all(UsuarioFilial(usuario_id=id, filial_id=f) for f in set(dados.filiais))
    db.commit()
    return obter_acessos(id, ctx, db)


# ---- Perfis -----------------------------------------------------------------------

class PermissaoIn(BaseModel):
    recurso: str
    acoes: list[str]


class PerfilIn(BaseModel):
    sistema: str
    codigo: str = Field(min_length=1, max_length=15)
    nome: str = Field(min_length=2, max_length=80)
    ativo: bool = True
    permissoes: list[PermissaoIn] = []


def _perfil_out(p: Perfil) -> dict:
    return {"id": p.id, "sistema": p.sistema, "codigo": p.codigo, "nome": p.nome, "ativo": p.ativo,
            "permissoes": [{"recurso": x.recurso, "acoes": [a for a in x.acoes.split(",") if a]}
                           for x in p.permissoes]}


@router.get("/perfis")
def listar_perfis(sistema: str | None = None, _: seg.Contexto = Depends(seg.perm("SEG_PERFIS")),
                  db: Session = Depends(get_db)):
    stmt = select(Perfil).order_by(Perfil.sistema, Perfil.codigo)
    if sistema:
        stmt = stmt.where(Perfil.sistema == sistema)
    return [_perfil_out(p) for p in db.scalars(stmt)]


def _salvar_perfil(db: Session, ctx: seg.Contexto, dados: PerfilIn, perfil: Perfil | None) -> dict:
    if dados.sistema not in SISTEMAS:
        raise RegraNegocio("Sistema inválido")
    seg.exigir_supervisor(ctx, dados.sistema)
    if perfil is not None and perfil.sistema != dados.sistema:
        raise RegraNegocio("O sistema do perfil não pode ser alterado")
    for p in dados.permissoes:
        sistema, _, acoes = RECURSOS.get(p.recurso, (None, None, ()))
        if sistema != dados.sistema:
            raise RegraNegocio(f"Recurso {p.recurso} não pertence ao sistema {dados.sistema}")
        invalidas = set(p.acoes) - set(acoes)
        if invalidas:
            raise RegraNegocio(f"Ações inválidas para {p.recurso}: {', '.join(sorted(invalidas))}")
    if perfil is None:
        perfil = Perfil(sistema=dados.sistema)
        db.add(perfil)
    perfil.codigo, perfil.nome, perfil.ativo = dados.codigo, dados.nome, dados.ativo
    perfil.permissoes.clear()
    db.flush()
    perfil.permissoes.extend(PerfilPermissao(recurso=p.recurso, acoes=",".join(sorted(set(p.acoes))))
                             for p in dados.permissoes if p.acoes)
    db.commit()
    db.refresh(perfil)
    return _perfil_out(perfil)


@router.post("/perfis", status_code=201)
def criar_perfil(dados: PerfilIn, ctx: seg.Contexto = Depends(seg.perm("SEG_PERFIS")), db: Session = Depends(get_db)):
    return _salvar_perfil(db, ctx, dados, None)


@router.put("/perfis/{id}")
def atualizar_perfil(id: int, dados: PerfilIn, ctx: seg.Contexto = Depends(seg.perm("SEG_PERFIS")),
                     db: Session = Depends(get_db)):
    perfil = db.get(Perfil, id)
    if perfil is None:
        raise HTTPException(404, "Perfil não encontrado")
    return _salvar_perfil(db, ctx, dados, perfil)


@router.delete("/perfis/{id}", status_code=204)
def excluir_perfil(id: int, ctx: seg.Contexto = Depends(seg.perm("SEG_PERFIS")), db: Session = Depends(get_db)):
    perfil = db.get(Perfil, id)
    if perfil is None:
        raise HTTPException(404, "Perfil não encontrado")
    seg.exigir_supervisor(ctx, perfil.sistema)
    if db.scalar(select(func.count()).select_from(UsuarioAcesso).where(UsuarioAcesso.perfil_id == id)):
        raise RegraNegocio("Perfil em uso por usuários; retire-o dos acessos antes de excluir")
    db.delete(perfil)
    db.commit()


# ---- Política, sessões e auditoria --------------------------------------------------

class PoliticaIn(BaseModel):
    tamanho_minimo: int = Field(ge=6, le=64)
    exige_maiuscula: bool
    exige_minuscula: bool
    exige_numero: bool
    exige_especial: bool
    validade_dias: int = Field(ge=0, le=3650)
    historico: int = Field(ge=0, le=24)
    tentativas: int = Field(ge=0, le=20)
    bloqueio_minutos: int = Field(ge=1, le=1440)
    sessao_minutos: int = Field(ge=15, le=1440)
    inatividade_minutos: int = Field(ge=0, le=1440)


@router.get("/seguranca/politica")
def obter_politica(_: Usuario = Depends(require_admin), db: Session = Depends(get_db)):
    p = seg.politica(db)
    db.commit()
    return PoliticaIn.model_validate(p, from_attributes=True)


@router.put("/seguranca/politica")
def salvar_politica(dados: PoliticaIn, _: Usuario = Depends(require_admin), db: Session = Depends(get_db)):
    p = seg.politica(db)
    for campo, valor in dados.model_dump().items():
        setattr(p, campo, valor)
    db.commit()
    return dados


@router.get("/seguranca/sessoes")
def sessoes(_: seg.Contexto = Depends(seg.perm("SEG_SESSOES")), db: Session = Depends(get_db)):
    agora_ = agora()
    linhas = db.execute(select(Sessao, Usuario).join(Usuario, Usuario.id == Sessao.usuario_id).where(
        Sessao.revogada.is_(False), Sessao.expira_em > agora_).order_by(Sessao.ultimo_uso.desc()))
    return [{"id": s.id, "usuario": u.nome, "email": u.email, "ip": s.ip, "inicio": s.criada_em,
             "ultimo_uso": s.ultimo_uso, "expira_em": s.expira_em} for s, u in linhas]


@router.delete("/seguranca/sessoes/{id}", status_code=204)
def derrubar_sessao(id: int, _: seg.Contexto = Depends(seg.perm("SEG_SESSOES")), db: Session = Depends(get_db)):
    s = db.get(Sessao, id)
    if s is None:
        raise HTTPException(404, "Sessão não encontrada")
    s.revogada = True
    db.commit()


@router.get("/seguranca/auditoria")
def auditoria(de: datetime | None = None, ate: datetime | None = None, usuario: str | None = None,
              metodo: str | None = None, limit: int = Query(500, le=5000),
              _: seg.Contexto = Depends(seg.perm("SEG_AUDITORIA")), db: Session = Depends(get_db)):
    stmt = select(Auditoria).order_by(Auditoria.id.desc()).limit(limit)
    if de:
        stmt = stmt.where(Auditoria.data_hora >= de)
    if ate:
        stmt = stmt.where(Auditoria.data_hora <= ate)
    if usuario:
        stmt = stmt.where(Auditoria.usuario_email.ilike(f"%{usuario}%"))
    if metodo:
        stmt = stmt.where(Auditoria.metodo == metodo)
    return [{"data_hora": a.data_hora, "usuario": a.usuario_email, "ip": a.ip, "metodo": a.metodo, "rota": a.rota,
             "status": a.status, "duracao_ms": a.duracao_ms, "detalhe": a.detalhe} for a in db.scalars(stmt)]


@router.get("/seguranca/alteracoes")
def alteracoes(tabela: str | None = None, registro_id: str | None = None, limit: int = Query(500, le=5000),
               _: seg.Contexto = Depends(seg.perm("SEG_AUDITORIA")), db: Session = Depends(get_db)):
    stmt = select(AuditoriaAlteracao).order_by(AuditoriaAlteracao.id.desc()).limit(limit)
    if tabela:
        stmt = stmt.where(AuditoriaAlteracao.tabela == tabela)
    if registro_id:
        stmt = stmt.where(AuditoriaAlteracao.registro_id == registro_id)
    usuarios = {u.id: u.email for u in db.scalars(select(Usuario))}
    return [{"data_hora": a.data_hora, "usuario": usuarios.get(a.usuario_id), "tabela": a.tabela,
             "registro_id": a.registro_id, "operacao": a.operacao, "campo": a.campo,
             "antes": a.valor_anterior, "depois": a.valor_novo} for a in db.scalars(stmt)]

