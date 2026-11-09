"""Rotas da conexão bancária por Open Finance (`/api/bancario/open-finance`)."""
import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.bancario import openfinance
from app.modules.bancario.openfinance_models import (
    AgregadorOpenFinance, ConexaoOpenFinance, ContaOpenFinance, PagamentoOpenFinance,
)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/bancario/open-finance", tags=["Bancário — Open Finance"])
publico = APIRouter(prefix="/bancario/open-finance", tags=["Bancário — Open Finance"])
OF = "BAN_OPEN_FINANCE"


class ConfigIn(BaseModel):
    ambiente: Literal["SANDBOX", "PRODUCAO"] = "SANDBOX"
    base_url: str | None = Field(default=None, max_length=300, pattern=r"^https?://")
    connect_script_url: str | None = Field(default=None, max_length=300, pattern=r"^https://")
    connect_url: str | None = Field(default=None, max_length=300, pattern=r"^https://")
    client_id: str = Field(min_length=3, max_length=200)
    client_secret: str | None = Field(default=None, max_length=300)  # vazio mantém o guardado
    segredo_webhook: str | None = Field(default=None, max_length=200)
    ativo: bool = True


class ConnectTokenIn(BaseModel):
    webhook_url: str | None = Field(default=None, max_length=300, pattern=r"^https://")
    retorno_url: str | None = Field(default=None, max_length=300, pattern=r"^https?://")  # tela do ERP para voltar do banco


class ConexaoIn(BaseModel):
    item_id: str = Field(min_length=3, max_length=60)


class VinculoIn(BaseModel):
    conta_bancaria_id: int | None = None


class PagamentoIn(BaseModel):
    conta_id: int  # conta do Open Finance que paga
    titulo_id: int
    chave_pix: str | None = Field(default=None, max_length=80)
    retorno_url: str | None = Field(default=None, max_length=300, pattern=r"^https?://")


def _conexao(db: Session, id: int, ctx: Contexto) -> ConexaoOpenFinance:
    c = db.get(ConexaoOpenFinance, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Conexão não encontrada")
    return c


def _conta(db: Session, id: int, ctx: Contexto) -> ContaOpenFinance:
    x = db.get(ContaOpenFinance, id)
    if x is None:
        raise HTTPException(404, "Conta não encontrada")
    _conexao(db, x.conexao_id, ctx)
    return x


@router.get("/config")
def ver_config(ctx: Contexto = Depends(perm(OF, "consultar")), db: Session = Depends(get_db)):
    a = db.scalar(select(AgregadorOpenFinance).where(AgregadorOpenFinance.coligada_id == ctx.coligada.id))
    if a is None:  # conta Pluggy definida no servidor: a empresa já nasce ativada
        a = openfinance.do_ambiente(db, ctx.coligada.id)
        db.commit()
    return openfinance.config_out(a)


@router.put("/config")
def salvar_config(dados: ConfigIn, ctx: Contexto = Depends(perm(OF, "alterar")), db: Session = Depends(get_db)):
    a = openfinance.salvar_config(db, ctx.coligada.id, dados.model_dump())
    db.commit()
    return openfinance.config_out(a)


@router.get("/conectores")
def conectores(busca: str | None = None, ctx: Contexto = Depends(perm(OF, "consultar")), db: Session = Depends(get_db)):
    """Bancos disponíveis no agregador (Open Finance, Brasil)."""
    return openfinance.provedor(openfinance.agregador(db, ctx.coligada.id)).conectores(busca)


@router.post("/connect-token")
def connect_token(request: Request, dados: ConnectTokenIn | None = None, ctx: Contexto = Depends(perm(OF, "conectar")),
                  db: Session = Depends(get_db)):
    """Token de uso único para abrir o Pluggy Connect na tela (nova conexão)."""
    base = str(request.base_url).rstrip("/")
    if request.headers.get("x-forwarded-proto") == "https" and base.startswith("http://"):
        base = "https://" + base[len("http://"):]
    t = openfinance.connect_token(db, ctx.coligada.id, webhook_url=dados.webhook_url if dados else None,
                                  retorno_url=dados.retorno_url if dados else None, base=base)
    db.commit()  # a ativação automática (variáveis do servidor) fica gravada
    return t


@router.get("/conexoes")
def listar(ctx: Contexto = Depends(perm(OF, "consultar")), db: Session = Depends(get_db)):
    st = select(ConexaoOpenFinance).where(ConexaoOpenFinance.coligada_id == ctx.coligada.id)
    return [openfinance.conexao_out(db, c) for c in db.scalars(st.order_by(ConexaoOpenFinance.id.desc()))]


@router.post("/conexoes", status_code=201)
def registrar(dados: ConexaoIn, ctx: Contexto = Depends(perm(OF, "conectar")), db: Session = Depends(get_db)):
    """Retorno do Connect: o itemId do consentimento autorizado vira a conexão, com as contas do banco."""
    c = openfinance.registrar_conexao(db, ctx.coligada.id, dados.item_id, ctx.usuario.id)
    db.commit()
    return openfinance.conexao_out(db, c)


@router.post("/conexoes/{id}/contas")
def atualizar_contas(id: int, ctx: Contexto = Depends(perm(OF, "conectar")), db: Session = Depends(get_db)):
    c = _conexao(db, id, ctx)
    openfinance.atualizar_contas(db, c)
    db.commit()
    return openfinance.conexao_out(db, c)


@router.post("/contas/{id}/vincular")
def vincular(id: int, dados: VinculoIn, ctx: Contexto = Depends(perm(OF, "alterar")), db: Session = Depends(get_db)):
    x = _conta(db, id, ctx)
    openfinance.vincular(db, x, dados.conta_bancaria_id, ctx.coligada.id)
    db.commit()
    return openfinance.conexao_out(db, db.get(ConexaoOpenFinance, x.conexao_id))


@router.post("/conexoes/{id}/sincronizar")
def sincronizar(id: int, ctx: Contexto = Depends(perm(OF, "alterar")), db: Session = Depends(get_db)):
    c = _conexao(db, id, ctx)
    try:
        r = openfinance.sincronizar(db, c)
    except RegraNegocio:
        db.commit()  # o status (consentimento expirado) fica gravado
        raise
    db.commit()
    return r


@router.post("/conexoes/{id}/reconectar")
def reconectar(id: int, request: Request, dados: ConnectTokenIn | None = None,
               ctx: Contexto = Depends(perm(OF, "conectar")), db: Session = Depends(get_db)):
    """Connect token do mesmo item (renovar a autorização no banco); ao voltar, a conexão é relida."""
    base = str(request.base_url).rstrip("/")
    if request.headers.get("x-forwarded-proto") == "https" and base.startswith("http://"):
        base = "https://" + base[len("http://"):]
    return openfinance.connect_token(db, ctx.coligada.id, _conexao(db, id, ctx),
                                     webhook_url=dados.webhook_url if dados else None,
                                     retorno_url=dados.retorno_url if dados else None, base=base)


@router.post("/conexoes/{id}/desconectar")
def desconectar(id: int, ctx: Contexto = Depends(perm(OF, "conectar")), db: Session = Depends(get_db)):
    c = openfinance.desconectar(db, _conexao(db, id, ctx))
    db.commit()
    return openfinance.conexao_out(db, c)


@router.get("/pagamentos")
def pagamentos(ctx: Contexto = Depends(perm(OF, "consultar")), db: Session = Depends(get_db)):
    st = select(PagamentoOpenFinance).where(PagamentoOpenFinance.coligada_id == ctx.coligada.id)
    return [openfinance.pagamento_out(p) for p in db.scalars(st.order_by(PagamentoOpenFinance.id.desc()).limit(300))]


@router.post("/pagamentos", status_code=201)
def pagar(dados: PagamentoIn, ctx: Contexto = Depends(perm(OF, "pagar")), db: Session = Depends(get_db)):
    """Pix iniciado pelo Open Finance: devolve a URL em que o usuário autoriza o pagamento no banco."""
    from app.modules.financeiro.models import Titulo
    t = db.get(Titulo, dados.titulo_id)
    if t is None or t.filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise HTTPException(404, "Título não encontrado")
    p = openfinance.iniciar_pagamento(db, ctx.coligada.id, _conta(db, dados.conta_id, ctx), t, dados.chave_pix,
                                      dados.retorno_url, ctx.usuario.id)
    db.commit()
    return openfinance.pagamento_out(p)


@router.post("/pagamentos/{id}/consultar")
def consultar_pagamento(id: int, ctx: Contexto = Depends(perm(OF, "pagar")), db: Session = Depends(get_db)):
    p = db.get(PagamentoOpenFinance, id)
    if p is None or p.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Pagamento não encontrado")
    openfinance.consultar_pagamento(db, p, ctx.usuario.id)
    db.commit()
    return openfinance.pagamento_out(p)


@publico.post("/webhook/{agregador_id}")
async def webhook(agregador_id: int, request: Request, db: Session = Depends(get_db)):
    """Aviso do agregador (item atualizado, erro de login, consentimento revogado/expirado, pagamento)."""
    a = db.get(AgregadorOpenFinance, agregador_id)
    if a is None or not a.ativo:
        raise HTTPException(404, "Agregador não encontrado")
    try:
        corpo = json.loads(await request.body() or b"{}")
    except ValueError:
        raise RegraNegocio("Corpo do aviso não é JSON") from None
    if not isinstance(corpo, dict):
        raise RegraNegocio("Corpo do aviso inválido")
    r = openfinance.webhook(db, a, request.headers.get("x-webhook-secret") or request.query_params.get("chave"), corpo)
    db.commit()
    return r
