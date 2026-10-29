"""Autenticação forte: política de acesso, MFA TOTP, dispositivos e SSO OIDC (authorization code + PKCE)."""
import base64
import hashlib
import secrets
from datetime import date, datetime, timedelta
from urllib.parse import urlencode

import httpx
import jwt
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.core.models import Usuario
from app.modules.seguranca import totp
from app.modules.seguranca.identidades_models import (
    Dispositivo, EstadoSso, ExcecaoPolitica, IdentidadeExterna, MfaUsuario, PoliticaAcesso, ProvedorIdentidade,
    SessaoDetalhe,
)
from app.modules.seguranca.models import Sessao
from app.security import agora, hash_password

# transporte HTTP do cliente OIDC; os testes trocam por httpx.MockTransport para simular o provedor
TRANSPORTE: httpx.BaseTransport | None = None
VALIDADE_ESTADO_MIN = 10


# ---- política de acesso ---------------------------------------------------------------------------

def politica_acesso(db: Session) -> PoliticaAcesso:
    p = db.get(PoliticaAcesso, 1)
    if p is None:
        p = PoliticaAcesso(id=1)
        db.add(p)
        db.flush()
    return p


def excecao_mfa_vigente(db: Session, usuario_id: int) -> ExcecaoPolitica | None:
    return db.scalars(select(ExcecaoPolitica).where(ExcecaoPolitica.usuario_id == usuario_id,
                                                    ExcecaoPolitica.vigencia >= date.today())).first()


def mfa_ativo(db: Session, usuario_id: int) -> MfaUsuario | None:
    m = db.scalars(select(MfaUsuario).where(MfaUsuario.usuario_id == usuario_id)).first()
    return m if m and m.ativo else None


def mfa_exigido(db: Session, usuario: Usuario) -> bool:
    p = db.get(PoliticaAcesso, 1)
    if p is None:
        return False
    exigido = p.mfa_obrigatorio or (usuario.admin and p.mfa_admin_obrigatorio)
    return bool(exigido and not excecao_mfa_vigente(db, usuario.id))


def precisa_cadastrar_mfa(db: Session, usuario: Usuario) -> bool:
    return mfa_exigido(db, usuario) and mfa_ativo(db, usuario.id) is None


# ---- MFA TOTP --------------------------------------------------------------------------------------

def iniciar_mfa(db: Session, usuario: Usuario) -> dict:
    atual = db.scalars(select(MfaUsuario).where(MfaUsuario.usuario_id == usuario.id)).first()
    if atual and atual.ativo:
        raise RegraNegocio("MFA já está ativo; desative-o antes de cadastrar outro dispositivo autenticador")
    segredo = totp.novo_segredo()
    if atual is None:
        atual = MfaUsuario(usuario_id=usuario.id, criado_em=agora(), segredo=b"")
        db.add(atual)
    atual.segredo, atual.ativo, atual.ultimo_passo, atual.criado_em = totp.cifrar(segredo), False, 0, agora()
    db.flush()
    return {"segredo": segredo, "uri": totp.uri_otpauth(segredo, usuario.email),
            "instrucoes": "Cadastre no aplicativo autenticador e confirme com o código de 6 dígitos"}


def confirmar_mfa(db: Session, usuario: Usuario, codigo: str) -> list[str]:
    m = db.scalars(select(MfaUsuario).where(MfaUsuario.usuario_id == usuario.id)).first()
    if m is None:
        raise RegraNegocio("Inicie o cadastro do MFA antes de confirmar")
    if m.ativo:
        raise RegraNegocio("MFA já está ativo")
    passo = totp.verificar(totp.decifrar(m.segredo), codigo, m.ultimo_passo)
    if passo is None:
        raise RegraNegocio("Código inválido: confira o horário do celular e digite o código atual")
    codigos = [secrets.token_hex(5).upper() for _ in range(8)]
    m.ativo, m.confirmado_em, m.ultimo_passo = True, agora(), passo
    m.codigos_recuperacao = ",".join(totp.sha256(c) for c in codigos)
    db.flush()
    return codigos


def validar_segundo_fator(db: Session, usuario: Usuario, codigo: str | None) -> bool:
    m = mfa_ativo(db, usuario.id)
    if m is None:
        return True
    if not codigo:
        return False
    passo = totp.verificar(totp.decifrar(m.segredo), codigo, m.ultimo_passo)
    if passo is not None:
        m.ultimo_passo = passo
        return True
    h = totp.sha256(codigo.strip().upper())
    restantes = [c for c in m.codigos_recuperacao.split(",") if c]
    if h in restantes:  # código de recuperação: uso único
        restantes.remove(h)
        m.codigos_recuperacao = ",".join(restantes)
        return True
    return False


def desativar_mfa(db: Session, usuario: Usuario, codigo: str) -> None:
    m = mfa_ativo(db, usuario.id)
    if m is None:
        raise RegraNegocio("MFA não está ativo")
    if mfa_exigido(db, usuario):
        raise RegraNegocio("A política exige MFA para o seu usuário; ele não pode ser desativado")
    if not validar_segundo_fator(db, usuario, codigo):
        raise RegraNegocio("Código inválido")
    db.delete(m)
    db.flush()


def redefinir_mfa(db: Session, alvo: Usuario) -> None:
    m = db.scalars(select(MfaUsuario).where(MfaUsuario.usuario_id == alvo.id)).first()
    if m is None:
        raise RegraNegocio("Usuário não tem MFA cadastrado")
    db.delete(m)
    for s in db.scalars(select(Sessao).where(Sessao.usuario_id == alvo.id, Sessao.revogada.is_(False))):
        s.revogada = True
    db.flush()


# ---- dispositivos e sessões --------------------------------------------------------------------------

def ip_truncado(ip: str | None) -> str | None:
    if not ip:
        return None
    if ":" in ip:
        return ":".join(ip.split(":")[:3]) + "::"
    partes = ip.split(".")
    return ".".join(partes[:3] + ["0"]) if len(partes) == 4 else ip


def descrever_agente(ua: str) -> str:
    ua_l = ua.lower()
    navegador = next((n for chave, n in (("edg/", "Edge"), ("chrome/", "Chrome"), ("firefox/", "Firefox"),
                                         ("safari/", "Safari"), ("python-httpx", "Cliente HTTP"),
                                         ("testclient", "Cliente de teste")) if chave in ua_l), "Navegador")
    sistema = next((s for chave, s in (("windows", "Windows"), ("android", "Android"), ("iphone", "iOS"),
                                       ("mac os", "macOS"), ("linux", "Linux")) if chave in ua_l), "")
    return f"{navegador}{' em ' + sistema if sistema else ''}"[:200]


def dispositivo_do_login(db: Session, usuario: Usuario, user_agent: str | None, ip: str | None) -> Dispositivo:
    ua = (user_agent or "desconhecido")[:500]
    impressao = totp.sha256(ua)
    d = db.scalars(select(Dispositivo).where(Dispositivo.usuario_id == usuario.id,
                                             Dispositivo.impressao == impressao)).first()
    momento = agora()
    if d is None:
        d = Dispositivo(usuario_id=usuario.id, impressao=impressao, descricao=descrever_agente(ua),
                        primeiro_acesso=momento, ultimo_acesso=momento)
        db.add(d)
    return d


def registrar_sessao(db: Session, token: str, dispositivo: Dispositivo | None, ip: str | None, metodo: str) -> None:
    jti = jwt.decode(token, options={"verify_signature": False})["jti"]
    sessao = db.scalars(select(Sessao).where(Sessao.jti == jti)).first()
    if dispositivo is not None:
        dispositivo.ultimo_acesso, dispositivo.ultimo_ip = agora(), ip_truncado(ip)
        db.flush()
    db.add(SessaoDetalhe(sessao_id=sessao.id, dispositivo_id=dispositivo.id if dispositivo else None,
                         token_id_hash=totp.sha256(jti)[:16], local_aproximado=ip_truncado(ip), metodo=metodo))
    db.flush()


def dispositivo_confiavel(d: Dispositivo | None) -> bool:
    return bool(d and d.confiavel_ate and d.confiavel_ate > agora() and not d.bloqueado)


def revogar_sessao(db: Session, sessao: Sessao, autor_id: int | None, motivo: str) -> None:
    sessao.revogada = True
    det = db.scalars(select(SessaoDetalhe).where(SessaoDetalhe.sessao_id == sessao.id)).first()
    if det is None:
        det = SessaoDetalhe(sessao_id=sessao.id, token_id_hash=totp.sha256(sessao.jti)[:16],
                            local_aproximado=ip_truncado(sessao.ip))
        db.add(det)
    det.revogada_em, det.revogada_por, det.motivo_revogacao = agora(), autor_id, motivo[:255]
    db.flush()


# ---- SSO OIDC ----------------------------------------------------------------------------------------

def _b64url(dados: bytes) -> str:
    return base64.urlsafe_b64encode(dados).decode().rstrip("=")


def validar_provedor(dados: dict) -> None:
    for campo in ("authorization_endpoint", "token_endpoint", "redirect_uri"):
        if not str(dados.get(campo) or "").startswith(("https://", "http://localhost", "http://127.0.0.1")):
            raise RegraNegocio(f"{campo}: use HTTPS (http só em localhost)")
    if dados.get("protocolo") == "OIDC" and dados.get("algoritmo") == "RS256" and not dados.get("jwks_uri"):
        raise RegraNegocio("RS256 exige o jwks_uri do provedor para validar a assinatura do id_token")
    if dados.get("protocolo") == "SAML" and dados.get("estado_conector") == "ATIVO":
        raise RegraNegocio("Conector SAML ainda não é suportado para login; use OIDC")
    campos = {m["campo_usuario"] for m in dados.get("mapeamentos", [])}
    if dados.get("mapeamentos") and "email" not in campos:
        raise RegraNegocio("Mapeie uma claim para o campo e-mail do usuário")


def iniciar_sso(db: Session, prov: ProvedorIdentidade) -> dict:
    if prov.estado_conector != "ATIVO" or prov.protocolo != "OIDC":
        raise RegraNegocio("Provedor de identidade inativo")
    state, nonce = secrets.token_urlsafe(32), secrets.token_urlsafe(24)
    verificador = secrets.token_urlsafe(64)[:96]
    desafio = _b64url(hashlib.sha256(verificador.encode()).digest())
    db.add(EstadoSso(state=state, provedor_id=prov.id, code_verifier=verificador, nonce=nonce, criado_em=agora()))
    db.flush()
    url = prov.authorization_endpoint + ("&" if "?" in prov.authorization_endpoint else "?") + urlencode({
        "response_type": "code", "client_id": prov.client_id, "redirect_uri": prov.redirect_uri,
        "scope": prov.escopos, "state": state, "nonce": nonce, "code_challenge": desafio,
        "code_challenge_method": "S256"})
    return {"authorization_url": url, "state": state}


def _falha(msg: str) -> HTTPException:
    return HTTPException(401, f"Falha na autenticação SSO: {msg}")


def _cliente() -> httpx.Client:
    return httpx.Client(transport=TRANSPORTE, timeout=10) if TRANSPORTE else httpx.Client(timeout=10)


def _claims_id_token(cliente: httpx.Client, prov: ProvedorIdentidade, id_token: str, segredo: str) -> dict:
    try:
        if prov.algoritmo == "HS256":
            chave = segredo
        else:
            jwks = cliente.get(prov.jwks_uri).json()
            kid = jwt.get_unverified_header(id_token).get("kid")
            jwk = next((k for k in jwks.get("keys", []) if kid is None or k.get("kid") == kid), None)
            if jwk is None:
                raise _falha("chave de assinatura não encontrada no JWKS")
            chave = jwt.PyJWK(jwk).key
        return jwt.decode(id_token, chave, algorithms=[prov.algoritmo], audience=prov.client_id,
                          issuer=prov.emissor, leeway=60)
    except jwt.PyJWTError as exc:
        raise _falha(f"id_token inválido ({exc})")
    except httpx.HTTPError as exc:
        raise _falha(f"JWKS indisponível ({exc})")


def _aplicar_mapeamentos(prov: ProvedorIdentidade, claims: dict) -> dict:
    mapa = [(m.claim, m.campo_usuario, m.transformacao) for m in prov.mapeamentos] or [
        ("email", "email", "MINUSCULAS"), ("name", "nome", "NENHUMA"), ("sub", "id_externo", "NENHUMA")]
    saida = {}
    for claim, campo, transf in mapa:
        valor = claims.get(claim)
        if valor is None:
            continue
        valor = str(valor).strip()
        valor = valor.lower() if transf == "MINUSCULAS" else valor.upper() if transf == "MAIUSCULAS" else valor
        saida[campo] = valor
    saida.setdefault("id_externo", str(claims.get("sub", "")))
    return saida


def concluir_sso(db: Session, state: str, code: str, ip: str | None) -> tuple[Usuario, ProvedorIdentidade]:
    estado = db.scalars(select(EstadoSso).where(EstadoSso.state == state)).first()
    if estado is None or estado.usado_em is not None:
        raise _falha("estado desconhecido ou já utilizado")
    if agora() - estado.criado_em > timedelta(minutes=VALIDADE_ESTADO_MIN):
        raise _falha("tempo para concluir o login expirou")
    estado.usado_em = agora()
    prov = db.get(ProvedorIdentidade, estado.provedor_id)
    if prov is None or prov.estado_conector != "ATIVO":
        raise _falha("provedor inativo")
    segredo = totp.decifrar(prov.client_secret) if prov.client_secret else ""
    with _cliente() as cliente:
        try:
            r = cliente.post(prov.token_endpoint, data={
                "grant_type": "authorization_code", "code": code, "redirect_uri": prov.redirect_uri,
                "client_id": prov.client_id, "code_verifier": estado.code_verifier,
                **({"client_secret": segredo} if segredo else {})}, headers={"Accept": "application/json"})
        except httpx.HTTPError as exc:
            raise _falha(f"provedor indisponível ({exc})")
        if r.status_code != 200:
            raise _falha(f"provedor recusou o código (HTTP {r.status_code})")
        tokens = r.json()
        if "id_token" not in tokens:
            raise _falha("resposta sem id_token")
        claims = _claims_id_token(cliente, prov, tokens["id_token"], segredo)
        if claims.get("nonce") != estado.nonce:
            raise _falha("nonce não confere (possível repetição)")
        if prov.userinfo_endpoint and tokens.get("access_token") and "email" not in claims:
            try:
                claims = {**cliente.get(prov.userinfo_endpoint, headers={
                    "Authorization": f"Bearer {tokens['access_token']}"}).json(), **claims}
            except httpx.HTTPError:
                pass
    if claims.get("email_verified") is False:
        raise _falha("e-mail não verificado no provedor")
    dados = _aplicar_mapeamentos(prov, claims)
    email = dados.get("email")
    if not email or "@" not in email:
        raise _falha("o provedor não enviou o e-mail do usuário")
    dominios = [d.strip().lower() for d in (prov.dominios_permitidos or "").split(",") if d.strip()]
    if dominios and email.split("@")[1] not in dominios:
        raise _falha("domínio do e-mail não autorizado para este provedor")
    origem = f"OIDC:{prov.codigo}"[:30]
    vinculo = db.scalars(select(IdentidadeExterna).where(IdentidadeExterna.origem == origem,
                                                         IdentidadeExterna.id_externo == dados["id_externo"])).first()
    usuario = db.get(Usuario, vinculo.usuario_id) if vinculo else db.scalar(select(Usuario).where(
        Usuario.email == email))
    if usuario is None:
        if prov.provisionamento != "JIT":
            raise _falha("usuário não provisionado no ERP")
        from app.modules.seguranca.governanca import registrar_concessao
        usuario = Usuario(nome=(dados.get("nome") or email.split("@")[0])[:120], email=email,
                          senha_hash=hash_password(secrets.token_urlsafe(32)), ativo=True, admin=False,
                          trocar_senha=False)
        db.add(usuario)
        db.flush()
        registrar_concessao(db, usuario_id=usuario.id, coligada_id=None, sistema=None, perfil_id=None,
                            operacao="CONCEDIDO", origem="SSO", referencia=origem,
                            motivo="usuário criado no primeiro login (JIT), sem perfis")
    if vinculo is None:
        db.add(IdentidadeExterna(usuario_id=usuario.id, origem=origem, id_externo=dados["id_externo"][:200],
                                 criado_em=agora(), ultimo_uso=agora()))
    else:
        vinculo.ultimo_uso = agora()
    db.flush()
    return usuario, prov
