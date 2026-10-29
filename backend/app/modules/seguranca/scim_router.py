"""SCIM 2.0 (RFC 7643/7644): provisionamento automático de usuários e grupos (perfis) por token técnico.

Autenticação: `Authorization: Bearer <id_credencial>.<segredo>` de uma credencial técnica do tipo SCIM
(tela de credenciais técnicas). Cada token atua numa coligada; os grupos são os perfis de acesso e a
participação num grupo vira o acesso ao sistema do perfil nessa coligada (passando pela segregação de funções).
"""
import re
import secrets

from fastapi import APIRouter, Depends, Request
from fastapi.routing import APIRoute
from fastapi.responses import JSONResponse, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.core.models import Usuario
from app.modules.seguranca import governanca as gov
from app.modules.seguranca.identidades_models import CredencialTecnica, IdentidadeExterna
from app.modules.seguranca.models import Perfil, Sessao, UsuarioAcesso
from app.security import agora, hash_password

TIPO = "application/scim+json"
S_USER = "urn:ietf:params:scim:schemas:core:2.0:User"
S_GROUP = "urn:ietf:params:scim:schemas:core:2.0:Group"
S_LIST = "urn:ietf:params:scim:api:messages:2.0:ListResponse"
S_ERRO = "urn:ietf:params:scim:api:messages:2.0:Error"
S_PATCH = "urn:ietf:params:scim:api:messages:2.0:PatchOp"


class ErroScim(Exception):
    def __init__(self, status: int, detalhe: str, scim_type: str | None = None):
        self.status, self.detalhe, self.scim_type = status, detalhe, scim_type


def _resp(dados: dict, status: int = 200) -> JSONResponse:
    return JSONResponse(dados, status_code=status, media_type=TIPO)


def _erro(e: ErroScim) -> JSONResponse:
    corpo = {"schemas": [S_ERRO], "status": str(e.status), "detail": e.detalhe}
    if e.scim_type:
        corpo["scimType"] = e.scim_type
    return _resp(corpo, e.status)


class RotaScim(APIRoute):
    """Devolve ErroScim e RegraNegocio no envelope de erro do SCIM (RFC 7644, 3.12)."""

    def get_route_handler(self):
        original = super().get_route_handler()

        async def handler(request: Request):
            try:
                return await original(request)
            except ErroScim as e:
                return _erro(e)
            except RegraNegocio as e:
                return _erro(ErroScim(400, str(e), "invalidValue"))
        return handler


router = APIRouter(prefix="/scim/v2", tags=["SCIM 2.0"], route_class=RotaScim)


def credencial(request: Request, db: Session = Depends(get_db)) -> CredencialTecnica:
    cab = request.headers.get("authorization", "")
    token = cab[7:].strip() if cab.lower().startswith("bearer ") else None
    c = gov.autenticar_scim(db, token)
    if c is None:
        raise ErroScim(401, "Token SCIM inválido, revogado ou expirado")
    db.info["usuario_id"] = c.responsavel_id  # trilha de auditoria em nome do responsável pela integração
    request.state.usuario_email = f"scim:{c.id_credencial}"
    db.commit()
    return c


def _escopo(c: CredencialTecnica, escopo: str) -> None:
    if escopo not in {e.strip() for e in c.escopos.split(",")}:
        raise ErroScim(403, f"Credencial sem o escopo {escopo}")


def _origem(c: CredencialTecnica) -> str:
    return f"SCIM:{c.id_credencial}"[:30]


def _base(request: Request) -> str:
    return str(request.base_url).rstrip("/") + "/api/scim/v2"


def _usuario_scim(db: Session, c: CredencialTecnica, u: Usuario, base: str) -> dict:
    vinc = db.scalars(select(IdentidadeExterna).where(IdentidadeExterna.usuario_id == u.id,
                                                      IdentidadeExterna.origem == _origem(c))).first()
    partes = u.nome.split(" ", 1)
    grupos = db.execute(select(Perfil.id, Perfil.nome).join(UsuarioAcesso, UsuarioAcesso.perfil_id == Perfil.id).where(
        UsuarioAcesso.usuario_id == u.id, UsuarioAcesso.coligada_id == c.coligada_id)).all()
    return {"schemas": [S_USER], "id": str(u.id), "externalId": vinc.id_externo if vinc else None,
            "userName": u.email, "displayName": u.nome,
            "name": {"formatted": u.nome, "givenName": partes[0], "familyName": partes[1] if len(partes) > 1 else ""},
            "emails": [{"value": u.email, "primary": True, "type": "work"}], "active": u.ativo,
            "groups": [{"value": str(g.id), "display": g.nome} for g in grupos],
            "meta": {"resourceType": "User", "created": u.criado_em.isoformat() if u.criado_em else None,
                     "lastModified": u.atualizado_em.isoformat() if u.atualizado_em else None,
                     "location": f"{base}/Users/{u.id}"}}


def _grupo_scim(db: Session, c: CredencialTecnica, p: Perfil, base: str) -> dict:
    membros = db.execute(select(Usuario.id, Usuario.email).join(UsuarioAcesso, UsuarioAcesso.usuario_id == Usuario.id)
                         .where(UsuarioAcesso.perfil_id == p.id, UsuarioAcesso.coligada_id == c.coligada_id)).all()
    return {"schemas": [S_GROUP], "id": str(p.id), "displayName": p.nome, "externalId": f"{p.sistema}:{p.codigo}",
            "members": [{"value": str(m.id), "display": m.email} for m in membros],
            "meta": {"resourceType": "Group", "location": f"{base}/Groups/{p.id}"}}


def _filtro(expr: str | None) -> tuple[str, str] | None:
    if not expr:
        return None
    m = re.fullmatch(r'\s*(\w+(?:\.\w+)?)\s+eq\s+"([^"]*)"\s*', expr)
    if not m:
        raise ErroScim(400, "Filtro não suportado: use atributo eq \"valor\"", "invalidFilter")
    return m.group(1), m.group(2)


def _dados_usuario(corpo: dict) -> dict:
    email = (corpo.get("userName") or next((e.get("value") for e in corpo.get("emails", []) if e.get("value")), "")
             ).strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ErroScim(400, "userName deve ser o e-mail do usuário", "invalidValue")
    nome = corpo.get("displayName") or (corpo.get("name") or {}).get("formatted") or " ".join(
        x for x in ((corpo.get("name") or {}).get("givenName"), (corpo.get("name") or {}).get("familyName")) if x)
    return {"email": email, "nome": (nome or email.split("@")[0]).strip()[:120], "ativo": corpo.get("active", True),
            "externalId": corpo.get("externalId")}


def _aplicar_ativo(db: Session, c: CredencialTecnica, u: Usuario, ativo: bool) -> None:
    if u.admin and not ativo:
        raise ErroScim(400, "Administrador não pode ser inativado pelo SCIM", "mutability")
    if u.ativo and not ativo:
        for s in db.scalars(select(Sessao).where(Sessao.usuario_id == u.id, Sessao.revogada.is_(False))):
            s.revogada = True
        gov.registrar_concessao(db, usuario_id=u.id, coligada_id=c.coligada_id, sistema=None, perfil_id=None,
                                operacao="REVOGADO", origem="SCIM", referencia=c.id_credencial,
                                motivo="usuário inativado pelo provedor (active=false)")
    u.ativo = bool(ativo)


def _vincular(db: Session, c: CredencialTecnica, u: Usuario, externo: str | None) -> None:
    if not externo:
        return
    v = db.scalars(select(IdentidadeExterna).where(IdentidadeExterna.origem == _origem(c),
                                                   IdentidadeExterna.usuario_id == u.id)).first()
    if v is None:
        db.add(IdentidadeExterna(usuario_id=u.id, origem=_origem(c), id_externo=str(externo)[:200],
                                 criado_em=agora(), ultimo_uso=agora()))
    else:
        v.id_externo, v.ultimo_uso = str(externo)[:200], agora()


def _usuario_da_credencial(db: Session, c: CredencialTecnica, id: str) -> Usuario:
    u = db.get(Usuario, int(id)) if id.isdigit() else None
    if u is None:
        raise ErroScim(404, f"Usuário {id} não encontrado")
    return u


@router.get("/ServiceProviderConfig")
def service_provider_config():
    return _resp({"schemas": ["urn:ietf:params:scim:schemas:core:2.0:ServiceProviderConfig"],
                  "patch": {"supported": True}, "bulk": {"supported": False, "maxOperations": 0, "maxPayloadSize": 0},
                  "filter": {"supported": True, "maxResults": 200}, "changePassword": {"supported": False},
                  "sort": {"supported": False}, "etag": {"supported": False},
                  "authenticationSchemes": [{"type": "oauthbearertoken", "name": "Bearer token",
                                             "description": "Token da credencial técnica SCIM"}]})


@router.get("/ResourceTypes")
def resource_types():
    return _resp({"schemas": [S_LIST], "totalResults": 2, "Resources": [
        {"schemas": ["urn:ietf:params:scim:schemas:core:2.0:ResourceType"], "id": "User", "name": "User",
         "endpoint": "/Users", "schema": S_USER},
        {"schemas": ["urn:ietf:params:scim:schemas:core:2.0:ResourceType"], "id": "Group", "name": "Group",
         "endpoint": "/Groups", "schema": S_GROUP}]})


@router.get("/Users")
def listar_usuarios(request: Request, filter: str | None = None, startIndex: int = 1, count: int = 100,
                    c: CredencialTecnica = Depends(credencial), db: Session = Depends(get_db)):
    _escopo(c, "scim:usuarios")
    stmt = select(Usuario).order_by(Usuario.id)
    f = _filtro(filter)
    if f:
        campo, valor = f
        if campo in ("userName", "emails.value"):
            stmt = stmt.where(Usuario.email == valor.lower())
        elif campo == "externalId":
            stmt = stmt.where(Usuario.id.in_(select(IdentidadeExterna.usuario_id).where(
                IdentidadeExterna.origem == _origem(c), IdentidadeExterna.id_externo == valor)))
        else:
            raise ErroScim(400, f"Filtro por {campo} não suportado", "invalidFilter")
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    count = max(0, min(count, 200))
    linhas = db.scalars(stmt.offset(max(startIndex, 1) - 1).limit(count))
    base = _base(request)
    return _resp({"schemas": [S_LIST], "totalResults": total, "startIndex": max(startIndex, 1), "itemsPerPage": count,
                  "Resources": [_usuario_scim(db, c, u, base) for u in linhas]})


@router.get("/Users/{id}")
def obter_usuario(id: str, request: Request, c: CredencialTecnica = Depends(credencial), db: Session = Depends(get_db)):
    _escopo(c, "scim:usuarios")
    return _resp(_usuario_scim(db, c, _usuario_da_credencial(db, c, id), _base(request)))


@router.post("/Users")
def criar_usuario(corpo: dict, request: Request, c: CredencialTecnica = Depends(credencial), db: Session = Depends(get_db)):
    _escopo(c, "scim:usuarios")
    d = _dados_usuario(corpo)
    if db.scalar(select(Usuario.id).where(Usuario.email == d["email"])):
        raise ErroScim(409, f"Usuário {d['email']} já existe", "uniqueness")
    u = Usuario(nome=d["nome"], email=d["email"], senha_hash=hash_password(secrets.token_urlsafe(32)),
                ativo=bool(d["ativo"]), admin=False, trocar_senha=True)
    db.add(u)
    db.flush()
    _vincular(db, c, u, d["externalId"])
    gov.registrar_concessao(db, usuario_id=u.id, coligada_id=c.coligada_id, sistema=None, perfil_id=None,
                            operacao="CONCEDIDO", origem="SCIM", referencia=c.id_credencial,
                            motivo="usuário provisionado pelo SCIM")
    if c.perfil_padrao_id:
        gov.conceder_permanente(db, u, c.coligada_id, db.get(Perfil, c.perfil_padrao_id), "SCIM", c.id_credencial,
                                "perfil padrão da integração SCIM")
    db.commit()
    return _resp(_usuario_scim(db, c, u, _base(request)), 201)


@router.put("/Users/{id}")
def substituir_usuario(id: str, corpo: dict, request: Request, c: CredencialTecnica = Depends(credencial), db: Session = Depends(get_db)):
    _escopo(c, "scim:usuarios")
    u = _usuario_da_credencial(db, c, id)
    d = _dados_usuario(corpo)
    if d["email"] != u.email and db.scalar(select(Usuario.id).where(Usuario.email == d["email"])):
        raise ErroScim(409, f"E-mail {d['email']} já pertence a outro usuário", "uniqueness")
    u.nome, u.email = d["nome"], d["email"]
    _aplicar_ativo(db, c, u, bool(d["ativo"]))
    _vincular(db, c, u, d["externalId"])
    db.commit()
    return _resp(_usuario_scim(db, c, u, _base(request)))


@router.patch("/Users/{id}")
def alterar_usuario(id: str, corpo: dict, request: Request, c: CredencialTecnica = Depends(credencial), db: Session = Depends(get_db)):
    _escopo(c, "scim:usuarios")
    u = _usuario_da_credencial(db, c, id)
    if S_PATCH not in corpo.get("schemas", []):
        raise ErroScim(400, "Corpo deve seguir o PatchOp do SCIM", "invalidSyntax")
    for op in corpo.get("Operations", []):
        tipo = str(op.get("op", "")).lower()
        if tipo not in ("replace", "add"):
            raise ErroScim(400, f"Operação {tipo} não suportada para usuários", "invalidValue")
        caminho, valor = op.get("path"), op.get("value")
        alteracoes = {caminho: valor} if caminho else (valor if isinstance(valor, dict) else {})
        for chave, v in alteracoes.items():
            if chave == "active":
                _aplicar_ativo(db, c, u, v if isinstance(v, bool) else str(v).lower() == "true")
            elif chave in ("displayName", "name.formatted"):
                u.nome = str(v)[:120]
            elif chave == "userName":
                u.email = str(v).lower()
            elif chave == "externalId":
                _vincular(db, c, u, v)
            elif chave == "name" and isinstance(v, dict):
                u.nome = (v.get("formatted") or f"{v.get('givenName', '')} {v.get('familyName', '')}").strip()[:120]
    db.commit()
    return _resp(_usuario_scim(db, c, u, _base(request)))


@router.delete("/Users/{id}")
def excluir_usuario(id: str, c: CredencialTecnica = Depends(credencial), db: Session = Depends(get_db)):
    """Exclusão lógica: inativa, revoga sessões e retira os acessos da coligada da integração."""
    _escopo(c, "scim:usuarios")
    u = _usuario_da_credencial(db, c, id)
    _aplicar_ativo(db, c, u, False)
    for a in list(db.scalars(select(UsuarioAcesso).where(UsuarioAcesso.usuario_id == u.id,
                                                         UsuarioAcesso.coligada_id == c.coligada_id))):
        gov.revogar_acesso(db, a, "SCIM", c.id_credencial, "usuário excluído no provedor")
    db.commit()
    return Response(status_code=204)


@router.get("/Groups")
def listar_grupos(request: Request, filter: str | None = None, c: CredencialTecnica = Depends(credencial), db: Session = Depends(get_db)):
    _escopo(c, "scim:grupos")
    stmt = select(Perfil).where(Perfil.ativo).order_by(Perfil.id)
    f = _filtro(filter)
    if f:
        if f[0] != "displayName":
            raise ErroScim(400, f"Filtro por {f[0]} não suportado", "invalidFilter")
        stmt = stmt.where(Perfil.nome == f[1])
    base = _base(request)
    grupos = [_grupo_scim(db, c, p, base) for p in db.scalars(stmt)]
    return _resp({"schemas": [S_LIST], "totalResults": len(grupos), "startIndex": 1, "itemsPerPage": len(grupos),
                  "Resources": grupos})


def _perfil(db: Session, id: str) -> Perfil:
    p = db.get(Perfil, int(id)) if id.isdigit() else None
    if p is None:
        raise ErroScim(404, f"Grupo {id} não encontrado")
    return p


@router.get("/Groups/{id}")
def obter_grupo(id: str, request: Request, c: CredencialTecnica = Depends(credencial), db: Session = Depends(get_db)):
    _escopo(c, "scim:grupos")
    return _resp(_grupo_scim(db, c, _perfil(db, id), _base(request)))


def _membros(op: dict, caminho: str | None) -> list[int]:
    valor = op.get("value")
    ids = []
    if caminho and caminho.startswith("members[") and "value eq" in caminho:
        ids.append(re.search(r'value eq "([^"]+)"', caminho).group(1))
    elif isinstance(valor, list):
        ids.extend(m.get("value") for m in valor if isinstance(m, dict))
    elif isinstance(valor, dict) and "members" in valor:
        ids.extend(m.get("value") for m in valor["members"])
    return [int(i) for i in ids if str(i).isdigit()]


@router.patch("/Groups/{id}")
def alterar_grupo(id: str, corpo: dict, request: Request, c: CredencialTecnica = Depends(credencial), db: Session = Depends(get_db)):
    """Adiciona/remove membros: cada membro recebe (ou perde) o perfil no sistema dele, na coligada do token."""
    _escopo(c, "scim:grupos")
    p = _perfil(db, id)
    if S_PATCH not in corpo.get("schemas", []):
        raise ErroScim(400, "Corpo deve seguir o PatchOp do SCIM", "invalidSyntax")
    for op in corpo.get("Operations", []):
        tipo, caminho = str(op.get("op", "")).lower(), op.get("path")
        if caminho and not caminho.startswith("members"):
            raise ErroScim(400, "Somente a participação (members) do grupo é gerida pelo SCIM", "mutability")
        for uid in _membros(op, caminho):
            u = db.get(Usuario, uid)
            if u is None:
                raise ErroScim(400, f"Membro {uid} inexistente", "invalidValue")
            if tipo == "add":
                gov.conceder_permanente(db, u, c.coligada_id, p, "SCIM", c.id_credencial, "membro do grupo no IdP")
            elif tipo == "remove":
                a = db.scalars(select(UsuarioAcesso).where(UsuarioAcesso.usuario_id == u.id,
                                                           UsuarioAcesso.coligada_id == c.coligada_id,
                                                           UsuarioAcesso.perfil_id == p.id)).first()
                if a:
                    gov.revogar_acesso(db, a, "SCIM", c.id_credencial, "removido do grupo no IdP")
            else:
                raise ErroScim(400, f"Operação {tipo} não suportada para grupos", "invalidValue")
    db.commit()
    return _resp(_grupo_scim(db, c, p, _base(request)))
