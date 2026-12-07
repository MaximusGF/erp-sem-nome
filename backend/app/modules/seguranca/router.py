import re
from datetime import date, datetime

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request
from app.modules.seguranca.service import alcance_global as _alcance_global  # claude-2 — pentest PT08
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.paginacao import Pagina, pagina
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

_HASH_SIMULADO: list[str] = []


def _hash_simulado() -> str:
    if not _HASH_SIMULADO:
        from app.security import hash_password
        _HASH_SIMULADO.append(hash_password("senha-inexistente-para-tempo-constante"))
    return _HASH_SIMULADO[0]


@router.post("/auth/login")
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), codigo_mfa: str | None = Form(default=None),
          db: Session = Depends(get_db)):
    from app.limite_login import ip_cliente, limitador  # claude-1 — produção: limite de falhas por IP
    ip = ip_cliente(request)
    limitador.verificar(ip)
    email = form.username.strip().lower()
    user = db.scalar(select(Usuario).where(Usuario.email == email))
    hoje = date.today()

    def registrar(status: int, detalhe: str):
        db.add(Auditoria(data_hora=agora(), usuario_id=user.id if user else None, usuario_email=email, ip=ip,
                   metodo="LOGIN", rota="/auth/login", status=status, detalhe=detalhe))
        db.commit()
        if status == 401:
            limitador.registrar_falha(ip)

    # mensagem única: não revela se o usuário existe nem o motivo exato
    if user is None or not user.ativo or seg.esta_bloqueado(user):
        verify_password(form.password, _hash_simulado())  # claude-2 — pentest PT16: mesmo tempo, exista ou não
        registrar(401, "usuário inexistente, inativo ou bloqueado")
        raise HTTPException(401, MSG_LOGIN)
    if not verify_password(form.password, user.senha_hash):
        seg.registrar_falha_login(db, user)
        registrar(401, "senha incorreta")
        raise HTTPException(401, MSG_LOGIN)
    if (user.acesso_inicio and hoje < user.acesso_inicio) or (user.acesso_fim and hoje > user.acesso_fim):
        registrar(401, "fora do período de acesso")
        raise HTTPException(401, MSG_LOGIN)
    # política de acesso, manutenção, dispositivo e segundo fator (ERP-0360/0364)
    from app.modules.administracao.service import manutencao_ativa
    from app.modules.seguranca import autenticacao as aut
    pol_acesso = db.get(aut.PoliticaAcesso, 1)
    if pol_acesso and pol_acesso.metodo == "SSO" and not user.admin:
        registrar(401, "login por senha desabilitado pela política (somente SSO)")
        raise HTTPException(401, "Login por senha desabilitado: entre pelo SSO da empresa")
    manutencao = manutencao_ativa(db)
    if manutencao and not user.admin:
        registrar(503, "sistema em manutenção")
        raise HTTPException(503, manutencao.mensagem)
    dispositivo = aut.dispositivo_do_login(db, user, request.headers.get("user-agent"), ip)
    if dispositivo.bloqueado:
        registrar(401, "dispositivo bloqueado")
        raise HTTPException(401, "Dispositivo bloqueado pela segurança; procure o administrador")
    metodo = "SENHA"
    if aut.mfa_ativo(db, user.id) and not aut.dispositivo_confiavel(dispositivo):
        if not codigo_mfa:
            registrar(401, "código MFA não informado")
            raise HTTPException(401, "Informe o código de verificação (MFA)", headers={"X-MFA-Requerido": "1"})
        if not aut.validar_segundo_fator(db, user, codigo_mfa):
            seg.registrar_falha_login(db, user)
            registrar(401, "código MFA inválido")
            raise HTTPException(401, "Código de verificação (MFA) inválido", headers={"X-MFA-Requerido": "1"})
        metodo = "SENHA_MFA"
    user.tentativas_falhas, user.bloqueado_ate = 0, None
    politica = seg.politica(db)
    escopo = ("TROCAR_SENHA" if seg.senha_expirada(db, user)
              else "MFA_PENDENTE" if aut.precisa_cadastrar_mfa(db, user) else "COMPLETO")
    token = criar_sessao(db, user.id, escopo, ip, politica.sessao_minutos if escopo == "COMPLETO" else 10)
    aut.registrar_sessao(db, token, dispositivo, ip, metodo)
    user.ultimo_acesso = agora()
    registrar(200, f"login {escopo.lower()}")
    return {"access_token": token, "token_type": "bearer", "trocar_senha": escopo == "TROCAR_SENHA",
            "mfa_pendente": escopo == "MFA_PENDENTE",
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
    from app.modules.seguranca import autenticacao as aut
    pendente = aut.precisa_cadastrar_mfa(db, user)
    token = criar_sessao(db, user.id, "MFA_PENDENTE" if pendente else "COMPLETO",
                         request.client.host if request.client else None,
                         10 if pendente else seg.politica(db).sessao_minutos)
    db.commit()
    return {"access_token": token, "token_type": "bearer", "mfa_pendente": pendente}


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
    if not user.admin:  # claude-2 — pentest PT01: só quem administra todas as coligadas do alvo
        seg.exigir_administravel(db, ctx.usuario, id, "alterar")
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
def desbloquear(id: int, ctx: seg.Contexto = Depends(seg.perm("SEG_USUARIOS", "alterar")),
                db: Session = Depends(get_db)):
    user = seg.exigir_administravel(db, ctx.usuario, id, "alterar")  # claude-2 — pentest PT07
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
def obter_acessos(id: int, ctx: seg.Contexto = Depends(seg.perm("SEG_USUARIOS")), db: Session = Depends(get_db)):
    seg.exigir_administravel(db, ctx.usuario, id, "consultar")  # claude-2 — pentest PT07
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
    alvo = seg.exigir_administravel(db, ctx.usuario, id, "alterar")  # claude-2 — pentest PT01/PT02
    if alvo.id == ctx.usuario.id and not ctx.usuario.admin:
        raise HTTPException(403, "Você não pode alterar os próprios acessos: peça a outro gestor")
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
            if perfil.coligada_id not in (None, a.coligada_id):  # claude-2 — PT10: perfil de outra empresa
                raise RegraNegocio(f"O perfil {perfil.codigo} é de outra empresa")
        if not a.perfil_id and not a.supervisor:
            raise RegraNegocio(f"Informe perfil ou supervisor para {a.sistema}")
    from app.modules.seguranca import governanca as gov
    for coligada_id in {a.coligada_id for a in dados.acessos}:  # segregação de funções (ERP-0358)
        gov.exigir_sem_conflito(db, alvo, coligada_id, gov.perms_projetadas(
            db, id, coligada_id, [(a.sistema, a.perfil_id, a.supervisor) for a in dados.acessos
                                  if a.coligada_id == coligada_id]))
    antes = [(a.coligada_id, a.sistema, a.perfil_id, a.supervisor) for a in atuais]
    for a in atuais:
        db.delete(a)
    db.flush()
    db.add_all(UsuarioAcesso(usuario_id=id, **a.model_dump()) for a in dados.acessos)
    gov.registrar_diferenca_acessos(db, id, antes, [(a.coligada_id, a.sistema, a.perfil_id, a.supervisor)
                                                    for a in dados.acessos])
    coligadas_ok = {a.coligada_id for a in dados.acessos}
    for f_id in dados.filiais:
        filial = db.get(Filial, f_id)
        if filial is None or filial.coligada_id not in coligadas_ok:
            raise RegraNegocio("Filial fora das coligadas liberadas ao usuário")
    if not ctx.usuario.admin:  # claude-2 — pentest PT02: gestor restrito a filiais não concede além das dele
        for coligada_id in coligadas_ok:
            minhas = {f.id for f in seg.filiais_permitidas(db, ctx.usuario, coligada_id)}
            todas = set(db.scalars(select(Filial.id).where(Filial.coligada_id == coligada_id, Filial.ativa)))
            if minhas == todas:
                continue
            concedidas = {f for f in dados.filiais if f in todas} or todas  # lista vazia = todas as filiais
            if not concedidas <= minhas:
                raise HTTPException(403, "Você só pode conceder as filiais a que você mesmo tem acesso")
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
            "privilegiado": p.privilegiado,
            "permissoes": [{"recurso": x.recurso, "acoes": [a for a in x.acoes.split(",") if a]}
                           for x in p.permissoes]}


@router.get("/perfis")
def listar_perfis(sistema: str | None = None, ctx: seg.Contexto = Depends(seg.perm("SEG_PERFIS")),
                  db: Session = Depends(get_db)):
    from app import grupo  # claude-2 — decisão de 27/11 (PT10): os do grupo + os da empresa
    stmt = select(Perfil).where(grupo.clausula_visivel(Perfil, ctx)).order_by(Perfil.sistema, Perfil.codigo)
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
    from app.modules.seguranca.governanca import exigir_perfil_sem_conflito
    exigir_perfil_sem_conflito(db, dados.sistema, [(p.recurso, p.acoes) for p in dados.permissoes])
    if perfil is None:
        from app import grupo
        perfil = Perfil(sistema=dados.sistema, coligada_id=grupo.coligada_do_novo(ctx))  # claude-2 — PT10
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
    from app import grupo
    perfil = grupo.exigir_alteravel(db.get(Perfil, id), ctx, "Perfil")  # claude-2 — PT10
    return _salvar_perfil(db, ctx, dados, perfil)


@router.delete("/perfis/{id}", status_code=204)
def excluir_perfil(id: int, ctx: seg.Contexto = Depends(seg.perm("SEG_PERFIS")), db: Session = Depends(get_db)):
    from app import grupo
    perfil = grupo.exigir_alteravel(db.get(Perfil, id), ctx, "Perfil")  # claude-2 — PT10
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
def sessoes(ctx: seg.Contexto = Depends(seg.perm("SEG_SESSOES")), db: Session = Depends(get_db)):
    agora_ = agora()
    from app.modules.seguranca.autenticacao import ip_truncado
    from app.modules.seguranca.identidades_models import Dispositivo, SessaoDetalhe
    linhas = db.execute(select(Sessao, Usuario, SessaoDetalhe, Dispositivo).join(Usuario, Usuario.id == Sessao.usuario_id)
                        .outerjoin(SessaoDetalhe, SessaoDetalhe.sessao_id == Sessao.id)
                        .outerjoin(Dispositivo, Dispositivo.id == SessaoDetalhe.dispositivo_id).where(
        Sessao.revogada.is_(False), Sessao.expira_em > agora_).order_by(Sessao.ultimo_uso.desc()))
    return [{"id": s.id, "usuario": u.nome, "email": u.email, "ip": s.ip, "inicio": s.criada_em,
             "ultimo_uso": s.ultimo_uso, "expira_em": s.expira_em, "escopo": s.escopo,
             "dispositivo": d.descricao if d else None, "dispositivo_id": d.id if d else None,
             "local_aproximado": det.local_aproximado if det else ip_truncado(s.ip),
             "metodo": det.metodo if det else "SENHA", "token_id_hash": det.token_id_hash if det else None}
            for s, u, det, d in linhas
            if seg.pode_administrar(db, ctx.usuario, u, "consultar", "SEG_SESSOES")]  # claude-2 — pentest PT07


@router.delete("/seguranca/sessoes/{id}", status_code=204)
def derrubar_sessao(id: int, ctx: seg.Contexto = Depends(seg.perm("SEG_SESSOES")), db: Session = Depends(get_db)):
    s = db.get(Sessao, id)
    if s is None or not seg.pode_administrar(db, ctx.usuario, db.get(Usuario, s.usuario_id), "excluir",
                                             "SEG_SESSOES"):  # claude-2 — pentest PT07
        raise HTTPException(404, "Sessão não encontrada")
    from app.modules.seguranca.autenticacao import revogar_sessao
    revogar_sessao(db, s, db.info.get("usuario_id"), "encerrada pelo administrador")
    db.commit()


@router.get("/seguranca/auditoria", dependencies=[Depends(_alcance_global)])  # claude-2 — pentest PT08
def auditoria(de: datetime | None = None, ate: datetime | None = None, usuario: str | None = None,
              metodo: str | None = None, pag: Pagina = Depends(pagina),
              _: seg.Contexto = Depends(seg.perm("SEG_AUDITORIA")), db: Session = Depends(get_db)):
    stmt = select(Auditoria).order_by(Auditoria.id.desc())
    if de:
        stmt = stmt.where(Auditoria.data_hora >= de)
    if ate:
        stmt = stmt.where(Auditoria.data_hora <= ate)
    if usuario:
        stmt = stmt.where(Auditoria.usuario_email.ilike(f"%{usuario}%"))
    if metodo:
        stmt = stmt.where(Auditoria.metodo == metodo)
    return [{"data_hora": a.data_hora, "usuario": a.usuario_email, "ip": a.ip, "metodo": a.metodo, "rota": a.rota,
             "status": a.status, "duracao_ms": a.duracao_ms, "detalhe": a.detalhe} for a in pag.aplicar(db, stmt)]


# ---- vigilância e logs (claude-2 — 07/12/2026) ---------------------------------------------------------------------

class BloqueioIn(BaseModel):
    ip: str = Field(min_length=3, max_length=45)
    minutos: int = Field(default=60, ge=1, le=60 * 24 * 30)
    motivo: str = Field(min_length=5, max_length=500)


@router.get("/seguranca/vigilancia/resumo", dependencies=[Depends(_alcance_global)])
def vigilancia_resumo(_: seg.Contexto = Depends(seg.perm("SEG_VIGILANCIA")), db: Session = Depends(get_db)):
    """Últimas 24 h: requisições por situação, erros, bloqueios ativos e os IPs que mais chamaram."""
    from datetime import timedelta

    from app.auditoria import descarregar
    from app.config import settings as cfg
    from app.modules.seguranca.models import BloqueioIP, ErroSistema
    descarregar()
    desde = datetime.now() - timedelta(hours=24)
    por_status = {int(s): n for s, n in db.execute(select(Auditoria.status, func.count()).where(
        Auditoria.data_hora >= desde).group_by(Auditoria.status))}
    top = [{"ip": ip, "requisicoes": n} for ip, n in db.execute(
        select(Auditoria.ip, func.count().label("n")).where(Auditoria.data_hora >= desde, Auditoria.ip.is_not(None))
        .group_by(Auditoria.ip).order_by(func.count().desc()).limit(10))]
    return {"requisicoes": sum(por_status.values()), "por_status": por_status,
            "sucesso": sum(n for s, n in por_status.items() if s < 400),
            "negadas": sum(n for s, n in por_status.items() if s in (401, 403, 404, 429)),
            "erros": db.scalar(select(func.count(ErroSistema.id)).where(ErroSistema.data_hora >= desde)) or 0,
            "bloqueios_ativos": db.scalar(select(func.count(BloqueioIP.id)).where(
                BloqueioIP.fim > datetime.now(), BloqueioIP.liberado_em.is_(None))) or 0,
            "mais_ativos": top,
            "limites": {"ativa": cfg.vigilancia_ativa, "por_segundo": cfg.vigilancia_por_segundo,
                        "por_minuto": cfg.vigilancia_por_minuto, "varredura": cfg.vigilancia_varredura,
                        "global_por_segundo": cfg.vigilancia_global_por_segundo, "bloqueio_min": cfg.vigilancia_bloqueio_min}}


@router.get("/seguranca/erros", dependencies=[Depends(_alcance_global)])
def erros_sistema(codigo: str | None = Query(None, max_length=16), rota: str | None = Query(None, max_length=120),
                  pag: Pagina = Depends(pagina), _: seg.Contexto = Depends(seg.perm("SEG_VIGILANCIA")),
                  db: Session = Depends(get_db)):
    from app.modules.seguranca.models import ErroSistema
    stmt = select(ErroSistema).order_by(ErroSistema.id.desc())
    if codigo:
        stmt = stmt.where(ErroSistema.codigo == codigo.strip().upper())
    if rota:
        stmt = stmt.where(ErroSistema.rota.ilike(f"%{rota}%"))
    return [{"id": e.id, "data_hora": e.data_hora, "codigo": e.codigo, "usuario": e.usuario_email, "ip": e.ip,
             "metodo": e.metodo, "rota": e.rota, "tipo": e.tipo, "mensagem": e.mensagem, "rastro": e.rastro,
             "assinatura": e.assinatura[:12]} for e in pag.aplicar(db, stmt)]


@router.get("/seguranca/bloqueios", dependencies=[Depends(_alcance_global)])
def bloqueios_ip(ativos: bool = False, pag: Pagina = Depends(pagina),
                 _: seg.Contexto = Depends(seg.perm("SEG_VIGILANCIA")), db: Session = Depends(get_db)):
    from app.modules.seguranca.models import BloqueioIP
    stmt = select(BloqueioIP).order_by(BloqueioIP.id.desc())
    if ativos:
        stmt = stmt.where(BloqueioIP.fim > datetime.now(), BloqueioIP.liberado_em.is_(None))
    lista = list(pag.aplicar(db, stmt))
    nomes = {u.id: u.email for u in db.scalars(select(Usuario).where(Usuario.id.in_(
        [x for b in lista for x in (b.criado_por_id, b.liberado_por_id) if x] or [0])))}
    agora_ = datetime.now()
    return [{"id": b.id, "ip": b.ip, "motivo": b.motivo, "detalhe": b.detalhe, "inicio": b.inicio, "fim": b.fim,
             "recusadas": b.recusadas, "incidente": b.incidente_id, "criado_por": nomes.get(b.criado_por_id),
             "liberado_em": b.liberado_em, "liberado_por": nomes.get(b.liberado_por_id),
             "ativo": b.liberado_em is None and b.fim > agora_} for b in lista]


@router.post("/seguranca/bloqueios", status_code=201, dependencies=[Depends(_alcance_global)])
def bloquear_ip(dados: BloqueioIn, ctx: seg.Contexto = Depends(seg.perm("SEG_VIGILANCIA", "bloquear"))):
    import ipaddress

    from app import vigilancia as vig
    try:
        ipaddress.ip_address(dados.ip.strip())
    except ValueError:
        raise RegraNegocio("Informe um IP válido")
    vig.registrar_bloqueio(dados.ip.strip(), "MANUAL", dados.motivo.strip(), minutos=dados.minutos,
                           criado_por_id=ctx.usuario.id)
    return {"ok": True}


@router.post("/seguranca/bloqueios/{id}/liberar", dependencies=[Depends(_alcance_global)])
def liberar_ip(id: int, ctx: seg.Contexto = Depends(seg.perm("SEG_VIGILANCIA", "bloquear")),
               db: Session = Depends(get_db)):
    from app import vigilancia as vig
    from app.modules.seguranca.models import BloqueioIP
    b = db.get(BloqueioIP, id)
    if b is None:
        raise HTTPException(404, "Bloqueio não encontrado")
    if b.liberado_em is not None or b.fim <= datetime.now():
        raise RegraNegocio("O bloqueio já terminou")
    b.liberado_em, b.liberado_por_id = datetime.now(), ctx.usuario.id
    db.commit()
    vig.VIGIA.bloqueados.pop(b.ip, None)  # neste worker na hora; nos outros na próxima sincronia
    return {"ok": True}


@router.get("/seguranca/alteracoes", dependencies=[Depends(_alcance_global)])  # claude-2 — pentest PT08
def alteracoes(tabela: str | None = None, registro_id: str | None = None, pag: Pagina = Depends(pagina),
               _: seg.Contexto = Depends(seg.perm("SEG_AUDITORIA")), db: Session = Depends(get_db)):
    stmt = select(AuditoriaAlteracao).order_by(AuditoriaAlteracao.id.desc())
    if tabela:
        stmt = stmt.where(AuditoriaAlteracao.tabela == tabela)
    if registro_id:
        stmt = stmt.where(AuditoriaAlteracao.registro_id == registro_id)
    usuarios = {u.id: u.email for u in db.scalars(select(Usuario))}
    return [{"data_hora": a.data_hora, "usuario": usuarios.get(a.usuario_id), "tabela": a.tabela,
             "registro_id": a.registro_id, "operacao": a.operacao, "campo": a.campo,
             "antes": a.valor_anterior, "depois": a.valor_novo} for a in pag.aplicar(db, stmt)]
