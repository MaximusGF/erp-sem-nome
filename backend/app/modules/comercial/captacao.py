"""Check-in por QR do evento e formulário público de captação (claude-2 — V10 pacote C: AUT-036, V10-MKT-02).

O QR do evento leva só um token assinado (HMAC do id do registro). A página pública mostra o evento e recebe o
check-in: nome, e-mail ou telefone e o consentimento EXPLÍCITO para contato comercial (LGPD; sem marcar, 422).
O check-in grava a presença (já marcada para conversão e com consentimento) no registro de Expansão; o lead nasce
quando a equipe "qualifica" o evento, pela reação `crm_lead_de_marketing` que já existia — a captação não cria lead
por fora dela. Proteções: campo isca (honeypot), limite por IP e por evento, e repetição (mesmo e-mail/telefone)
devolve o registro que já existe, sem duplicar."""
from __future__ import annotations

import hashlib
import hmac
import re
import time
from collections import deque
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.limite_login import ip_cliente
from app.modules.expansao.motor import ItemExpansao, RegistroExpansao

publico = APIRouter(prefix="/publico", tags=["Captação por QR (público)"])

TEXTO_CONSENTIMENTO = ("Autorizo o Grupo IJP a entrar em contato comigo sobre produtos e projetos, usando os dados "
                       "informados. Posso revogar a qualquer momento.")
_POR_IP: dict[str, deque] = {}
_POR_EVENTO: dict[int, deque] = {}


def token_do_evento(registro_id: int) -> str:
    sel = hmac.new(settings.secret_key.encode(), f"evento-qr:{registro_id}".encode(), hashlib.sha256).hexdigest()[:20]
    return f"{registro_id}.{sel}"


def _registro(db: Session, token: str) -> RegistroExpansao:
    try:
        rid = int(token.split(".", 1)[0])
    except ValueError:
        raise HTTPException(404, "Evento não encontrado")
    if not hmac.compare_digest(token, token_do_evento(rid)):
        raise HTTPException(404, "Evento não encontrado")
    r = db.get(RegistroExpansao, rid)
    if r is None or r.tipo != "evento_marketing":
        raise HTTPException(404, "Evento não encontrado")
    return r


def _limitar(fila: deque, limite: int, janela: float, msg: str) -> None:
    agora = time.monotonic()
    while fila and agora - fila[0] > janela:
        fila.popleft()
    if len(fila) >= limite:
        raise HTTPException(429, msg)
    fila.append(agora)


def _digitos(v: str | None) -> str:
    return re.sub(r"\D", "", v or "")


class CheckinIn(BaseModel):
    nome: str = Field(min_length=3, max_length=150)
    email: str | None = Field(default=None, max_length=150)
    telefone: str | None = Field(default=None, max_length=30)
    interesse: str | None = Field(default=None, max_length=255)
    consentimento_contato: bool = False
    site: str | None = Field(default=None, description="campo isca: pessoas deixam vazio")


@publico.get("/eventos/{token}")
def evento_publico(token: str, db: Session = Depends(get_db)):
    r = _registro(db, token)
    return {"titulo": r.titulo, "local": r.dados.get("local"), "data": r.dados.get("data"),
            "aberto": r.estado == "INSCRICOES_ABERTAS", "texto_consentimento": TEXTO_CONSENTIMENTO}


@publico.post("/eventos/{token}/checkin")
def checkin(token: str, dados: CheckinIn, request: Request, db: Session = Depends(get_db)):
    r = _registro(db, token)
    _limitar(_POR_IP.setdefault(ip_cliente(request) or "?", deque()), 8, 600.0, "Muitas tentativas: aguarde alguns minutos")
    _limitar(_POR_EVENTO.setdefault(r.id, deque()), 300, 60.0, "Evento com muitos acessos: tente de novo em instantes")
    if dados.site:  # robô preencheu a isca: responde como se tivesse dado certo, sem gravar nada
        return {"registrado": True, "ja_registrado": False}
    if r.estado != "INSCRICOES_ABERTAS":
        raise HTTPException(422, "O check-in deste evento não está aberto")
    email = (dados.email or "").strip().lower() or None
    tel = _digitos(dados.telefone) or None
    if not email and not tel:
        raise HTTPException(422, "Informe o e-mail ou o telefone")
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(422, "E-mail inválido")
    if tel and len(tel) < 10:
        raise HTTPException(422, "Telefone inválido")
    if not dados.consentimento_contato:
        raise HTTPException(422, "Sem o consentimento para contato comercial não é possível registrar a captação")
    for i in r.itens:
        if i.grade == "presencas" and ((email and (i.dados.get("email") or "").lower() == email)
                                       or (tel and _digitos(i.dados.get("telefone")) == tel)):
            return {"registrado": True, "ja_registrado": True}
    agora = datetime.now()
    db.add(ItemExpansao(registro_id=r.id, grade="presencas", criado_por_id=r.criado_por_id, criado_em=agora, dados={
        "nome": dados.nome.strip(), "email": email, "telefone": tel, "interesse": (dados.interesse or "").strip() or None,
        "presente": True, "converter": True, "consentimento_contato": True,
        "origem_registro": "QR", "consentimento_em": agora.isoformat(timespec="seconds"),
        "consentimento_texto": TEXTO_CONSENTIMENTO}))
    db.commit()
    return {"registrado": True, "ja_registrado": False}


def matriz_qr(texto: str) -> list[str]:
    """Matriz do QR (linhas de 0/1) para o navegador desenhar sem biblioteca extra."""
    from reportlab.graphics.barcode import qrencoder as q
    c = None
    for tipo in range(3, 12):
        try:
            c = q.QRCode(tipo, q.QRErrorCorrectLevel.M)
            c.addData(texto)
            c.make()
            break
        except Exception:
            c = None
    if c is None:
        raise HTTPException(422, "Texto longo demais para o QR")
    n = c.getModuleCount()
    return ["".join("1" if c.isDark(y, x) else "0" for x in range(n)) for y in range(n)]
