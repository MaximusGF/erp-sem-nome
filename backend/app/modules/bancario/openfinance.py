"""Conexão bancária por Open Finance via agregador (Pluggy). Sem commit; a rota confirma.

Fluxo de consentimento: o backend gera o connect token → a tela abre o Pluggy Connect (widget oficial carregado só
na tela, ou o Connect hospedado) → o usuário escolhe o banco, entra no app/site do banco e autoriza → a tela
devolve o `itemId` → o ERP lê o item, grava a conexão (banco, status, validade do consentimento), lista as contas
e o usuário vincula cada uma a uma conta bancária do ERP. A rotina `sincronizar_agregadores` traz o extrato das
conexões ativas; o webhook do item atualiza o status (consentimento expirado, erro de login, revogado).

Provedor: interface `ProvedorAgregador`, implementada para o Pluggy (`POST /auth`, `POST /connect_token`,
`GET /connectors`, `GET /items/{id}`, `DELETE /items/{id}`, `GET /accounts?itemId=`, `GET /transactions`,
`POST /payments/recipients`, `POST /payments/requests`, `GET /payments/requests/{id}`). `TRANSPORTES_TESTE` injeta
um `httpx.MockTransport` por agregador nos testes.
"""
import hmac
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Protocol

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, q
from app.modules.bancario import canais
from app.modules.bancario.openfinance_models import (
    AgregadorOpenFinance, ConexaoOpenFinance, ContaOpenFinance, PagamentoOpenFinance,
)

URL_PLUGGY = "https://api.pluggy.ai"
# widget oficial (versão fixa); a tela o carrega só quando a pessoa clica em "Conectar banco"
SCRIPT_CONNECT_PADRAO = "https://cdn.pluggy.ai/pluggy-connect/v2.7.0/pluggy-connect.js"
# para os testes: transporte httpx.MockTransport por id de agregador
TRANSPORTES_TESTE: dict[int, httpx.BaseTransport] = {}
STATUS_ITEM = {"UPDATED": "CONECTADA", "UPDATING": "ATUALIZANDO", "LOGIN_ERROR": "LOGIN_ERRO",
               "WAITING_USER_INPUT": "AGUARDANDO_USUARIO", "OUTDATED": "ERRO"}
EVENTOS_ITEM = {"item/created": None, "item/updated": None, "item/login_succeeded": None,
                "item/error": "LOGIN_ERRO", "item/waiting_user_input": "AGUARDANDO_USUARIO",
                "item/deleted": "REVOGADA", "item/consent_revoked": "REVOGADA",
                "item/consent_expired": "CONSENTIMENTO_EXPIRADO"}
SINCRONIZAVEIS = ("CONECTADA", "ATUALIZANDO")
PAGAMENTO_OK = ("COMPLETED", "PAYMENT_COMPLETED", "SETTLED")
PAGAMENTO_FALHA = ("ERROR", "CANCELED", "PAYMENT_REJECTED", "EXPIRED", "REJECTED")


class ProvedorAgregador(Protocol):
    def connect_token(self, client_user_id: str, item_id: str | None, webhook_url: str | None,
                      retorno_url: str | None = None) -> str: ...
    def conectores(self, busca: str | None) -> list[dict]: ...
    def item(self, item_id: str) -> dict: ...
    def excluir_item(self, item_id: str) -> None: ...
    def contas(self, item_id: str) -> list[dict]: ...
    def transacoes(self, conta_externa: str, de: date, ate: date) -> list[dict]: ...
    def iniciar_pix(self, *, valor: Decimal, chave_pix: str, nome: str, documento: str, descricao: str,
                    referencia: str, retorno_url: str | None) -> dict: ...
    def consultar_pagamento(self, id_externo: str) -> dict: ...


class Pluggy:
    def __init__(self, base_url: str, client_id: str, client_secret: str | None,
                 transport: httpx.BaseTransport | None = None):
        if not client_id or not client_secret:
            raise RegraNegocio("Configure o clientId e o clientSecret do Pluggy")
        self.base, self.client_id, self.secret, self.transport = base_url.rstrip("/"), client_id, client_secret, transport
        self._chave: str | None = None

    def _http(self, metodo: str, caminho: str, corpo: dict | None = None, params: dict | None = None,
              autenticar: bool = True) -> dict:
        headers = {"Content-Type": "application/json"}
        if autenticar:
            headers["X-API-KEY"] = self._api_key()
        with httpx.Client(timeout=30, transport=self.transport) as c:
            r = c.request(metodo, self.base + caminho, json=corpo, params=params, headers=headers)
        try:
            dados = r.json() if r.content else {}
        except ValueError:
            dados = {"mensagem": r.text[:300]}
        if r.status_code in (401, 403):
            raise RegraNegocio("O Pluggy recusou a credencial: confira o clientId e o clientSecret")
        if r.status_code == 404:
            raise RegraNegocio(f"Não encontrado no Pluggy: {caminho}")
        if r.status_code >= 400:
            raise RegraNegocio(f"Pluggy respondeu {r.status_code}: {dados.get('message') or dados}"[:300])
        return dados

    def _api_key(self) -> str:
        if self._chave is None:
            d = self._http("POST", "/auth", {"clientId": self.client_id, "clientSecret": self.secret}, autenticar=False)
            self._chave = d.get("apiKey")
            if not self._chave:
                raise RegraNegocio("Pluggy não devolveu a apiKey")
        return self._chave

    def connect_token(self, client_user_id: str, item_id: str | None, webhook_url: str | None,
                      retorno_url: str | None = None) -> str:
        corpo: dict = {"options": {"clientUserId": client_user_id}}
        if item_id:
            corpo["itemId"] = item_id
        if webhook_url:
            corpo["options"]["webhookUrl"] = webhook_url
        if retorno_url:  # depois de autorizar no banco, a pessoa volta para esta tela do ERP
            corpo["options"]["oauthRedirectUri"] = retorno_url
        corpo["options"]["avoidDuplicates"] = True
        return self._http("POST", "/connect_token", corpo)["accessToken"]

    def conectores(self, busca: str | None) -> list[dict]:
        params = {"countries": "BR", "isOpenFinance": "true"}
        if busca:
            params["name"] = busca
        return [{"id": str(c["id"]), "nome": c.get("name"), "imagem": c.get("imageUrl"), "tipo": c.get("type")}
                for c in self._http("GET", "/connectors", params=params).get("results", [])]

    def item(self, item_id: str) -> dict:
        return self._http("GET", f"/items/{item_id}")

    def excluir_item(self, item_id: str) -> None:
        self._http("DELETE", f"/items/{item_id}")

    def contas(self, item_id: str) -> list[dict]:
        return self._http("GET", "/accounts", params={"itemId": item_id}).get("results", [])

    def transacoes(self, conta_externa: str, de: date, ate: date) -> list[dict]:
        saida, pagina = [], 1
        while True:
            d = self._http("GET", "/transactions", params={"accountId": conta_externa, "from": f"{de:%Y-%m-%d}",
                                                           "to": f"{ate:%Y-%m-%d}", "pageSize": 500, "page": pagina})
            saida += d.get("results", [])
            if pagina >= int(d.get("totalPages") or 1):
                return saida
            pagina += 1

    def iniciar_pix(self, *, valor: Decimal, chave_pix: str, nome: str, documento: str, descricao: str,
                    referencia: str, retorno_url: str | None) -> dict:
        destinatario = self._http("POST", "/payments/recipients", {"pixKey": chave_pix, "name": nome[:100],
                                                                   "taxNumber": documento})
        corpo = {"amount": float(valor), "description": descricao[:140], "recipientId": destinatario["id"],
                 "clientPaymentId": referencia}
        if retorno_url:
            corpo["callbackUrls"] = {"success": retorno_url, "error": retorno_url}
        d = self._http("POST", "/payments/requests", corpo)
        return {"id": str(d["id"]), "url": d.get("paymentUrl"), "status": d.get("status")}

    def consultar_pagamento(self, id_externo: str) -> dict:
        d = self._http("GET", f"/payments/requests/{id_externo}")
        return {"id": str(d.get("id")), "status": d.get("status"), "url": d.get("paymentUrl")}


# ---- configuração --------------------------------------------------------------------------------

def do_ambiente(db: Session, coligada_id: int) -> AgregadorOpenFinance | None:
    """Sem configuração na empresa e com a conta Pluggy definida no servidor (PLUGGY_CLIENT_ID/SECRET), ativa sozinho:
    a pessoa só clica em "Conectar banco". O segredo dos avisos é gerado aqui e vai no endereço do aviso."""
    import secrets
    from app.config import settings
    if not (settings.pluggy_client_id and settings.pluggy_client_secret):
        return None
    a = db.scalar(select(AgregadorOpenFinance).where(AgregadorOpenFinance.coligada_id == coligada_id))
    if a is not None:
        return a
    a = AgregadorOpenFinance(coligada_id=coligada_id, provedor="PLUGGY", client_id=settings.pluggy_client_id,
                             ambiente="PRODUCAO" if settings.pluggy_ambiente == "PRODUCAO" else "SANDBOX",
                             base_url=URL_PLUGGY, connect_script_url=SCRIPT_CONNECT_PADRAO, ativo=True,
                             segredos=canais.cifrar_json({"client_secret": settings.pluggy_client_secret,
                                                          "segredo_webhook": secrets.token_urlsafe(24),
                                                          "origem": "AMBIENTE"}))
    db.add(a)
    db.flush()
    return a


def agregador(db: Session, coligada_id: int) -> AgregadorOpenFinance:
    a = db.scalar(select(AgregadorOpenFinance).where(AgregadorOpenFinance.coligada_id == coligada_id)) \
        or do_ambiente(db, coligada_id)
    if a is None or not a.ativo:
        raise RegraNegocio("Configure o agregador de Open Finance (Pluggy) da empresa")
    return a


def salvar_config(db: Session, coligada_id: int, dados: dict) -> AgregadorOpenFinance:
    a = db.scalar(select(AgregadorOpenFinance).where(AgregadorOpenFinance.coligada_id == coligada_id))
    if a is None:
        a = AgregadorOpenFinance(coligada_id=coligada_id)
        db.add(a)
    destino_anterior = (a.base_url, a.client_id) if a.id is not None else None
    a.provedor, a.ambiente, a.client_id = "PLUGGY", dados["ambiente"], dados["client_id"].strip()
    a.base_url = (dados.get("base_url") or URL_PLUGGY).rstrip("/")
    if a.ambiente == "PRODUCAO" and not a.base_url.startswith("https://"):
        raise RegraNegocio("Em produção a URL do agregador precisa ser HTTPS")
    from app.modules.seguranca.destinos import exigir_url_permitida
    exigir_url_permitida(a.base_url, "URL do agregador")
    a.connect_script_url, a.connect_url, a.ativo = dados.get("connect_script_url"), dados.get("connect_url"), dados["ativo"]
    if not a.connect_script_url and not a.connect_url:  # sem escolha: o widget oficial
        a.connect_script_url = SCRIPT_CONNECT_PADRAO
    # claude-2 — pentest CL05: URL nova com o segredo em branco mandava o clientSecret guardado ao endereço novo
    mudou = destino_anterior is not None and destino_anterior != (a.base_url, a.client_id)
    segredos = {} if mudou else canais.decifrar_json(a.segredos)
    for s in ("client_secret", "segredo_webhook"):
        if dados.get(s):
            segredos[s] = dados[s]
    if not segredos.get("client_secret"):
        raise RegraNegocio("Informe o clientSecret do Pluggy")
    # o segredo do webhook é opcional: sem ele, os avisos do agregador são recusados e o status vem da sincronização
    a.segredos = canais.cifrar_json(segredos)
    db.flush()
    return a


def config_out(a: AgregadorOpenFinance | None) -> dict | None:
    if a is None:
        return None
    s = canais.decifrar_json(a.segredos)
    return {"id": a.id, "provedor": a.provedor, "ambiente": a.ambiente, "base_url": a.base_url,
            "connect_script_url": a.connect_script_url, "connect_url": a.connect_url, "client_id": a.client_id,
            "ativo": a.ativo, "webhook": f"/api/bancario/open-finance/webhook/{a.id}",
            "segredos_cadastrados": sorted(k for k in ("client_secret", "segredo_webhook") if s.get(k)),
            "origem": s.get("origem") or "EMPRESA"}


def provedor(a: AgregadorOpenFinance) -> ProvedorAgregador:
    from app.config import settings
    seg = canais.decifrar_json(a.segredos)
    if seg.get("origem") == "AMBIENTE" and settings.pluggy_client_id:
        return Pluggy(a.base_url, settings.pluggy_client_id, settings.pluggy_client_secret, TRANSPORTES_TESTE.get(a.id))
    return Pluggy(a.base_url, a.client_id, seg.get("client_secret"), TRANSPORTES_TESTE.get(a.id))


def _cliente_usuario(coligada_id: int) -> str:
    return f"erp-coligada-{coligada_id}"


# ---- conexão ------------------------------------------------------------------------------------

def url_aviso(a: AgregadorOpenFinance, base: str | None) -> str | None:
    """Endereço público do aviso (webhook) com o segredo no próprio endereço: o agregador avisa quando o banco
    confirma a autorização e o ERP registra a conexão sozinho, mesmo que a pessoa feche a tela."""
    from app.config import settings
    raiz = (settings.url_publica or base or "").rstrip("/")
    if not raiz.startswith("https://"):
        return None
    chave = canais.decifrar_json(a.segredos).get("segredo_webhook")
    return f"{raiz}/api/bancario/open-finance/webhook/{a.id}?chave={chave}" if chave else None


def connect_token(db: Session, coligada_id: int, conexao: ConexaoOpenFinance | None = None,
                  webhook_url: str | None = None, retorno_url: str | None = None, base: str | None = None) -> dict:
    a = agregador(db, coligada_id)
    tok = provedor(a).connect_token(_cliente_usuario(coligada_id), conexao.item_id if conexao else None,
                                    webhook_url or url_aviso(a, base), retorno_url)
    return {"connect_token": tok, "script_url": a.connect_script_url or SCRIPT_CONNECT_PADRAO, "connect_url": a.connect_url,
            "sandbox": a.ambiente == "SANDBOX", "item_id": conexao.item_id if conexao else None}


def _data(texto) -> datetime | None:
    if not texto:
        return None
    return datetime.fromisoformat(str(texto).replace("Z", "+00:00")).replace(tzinfo=None)


def _aplicar_item(c: ConexaoOpenFinance, item: dict) -> None:
    conector = item.get("connector") or {}
    c.conector_id = str(conector.get("id") or c.conector_id or "")[:30] or None
    c.banco = (conector.get("name") or c.banco or "Banco")[:120]
    c.logo_url = (conector.get("imageUrl") or c.logo_url or None) and str(conector.get("imageUrl") or c.logo_url)[:300]
    cor = str(conector.get("primaryColor") or "").lstrip("#")
    c.cor = f"#{cor[:6]}" if len(cor) in (3, 6) and all(x in "0123456789abcdefABCDEF" for x in cor) else c.cor
    c.status_externo = str(item.get("status") or "")[:40]
    c.status = STATUS_ITEM.get(c.status_externo, "ERRO")
    expira = _data(item.get("consentExpiresAt") or (item.get("consent") or {}).get("expiresAt"))
    c.consentimento_ate = expira or c.consentimento_ate
    if c.consentimento_ate and c.consentimento_ate < datetime.now():
        c.status = "CONSENTIMENTO_EXPIRADO"
    erro = item.get("error") or {}
    c.mensagem = (erro.get("message") or None) and str(erro.get("message"))[:500]


def registrar_conexao(db: Session, coligada_id: int, item_id: str, usuario_id: int | None) -> ConexaoOpenFinance:
    """Retorno do Connect (callback ou evento do widget com o itemId): lê o item e grava a conexão."""
    a = agregador(db, coligada_id)
    outra = db.scalar(select(ConexaoOpenFinance).where(ConexaoOpenFinance.item_id == item_id,
                                                       ConexaoOpenFinance.coligada_id != coligada_id))
    if outra is not None:
        raise RegraNegocio("Esta conexão (item) pertence a outra coligada")
    item = provedor(a).item(item_id)
    dono = item.get("clientUserId")
    if dono and dono != _cliente_usuario(coligada_id):
        raise RegraNegocio("Esta conexão (item) foi criada por outra coligada")
    c = db.scalar(select(ConexaoOpenFinance).where(ConexaoOpenFinance.agregador_id == a.id,
                                                   ConexaoOpenFinance.item_id == item_id))
    if c is None:
        c = ConexaoOpenFinance(coligada_id=coligada_id, agregador_id=a.id, item_id=item_id, banco="Banco",
                               conectado_por=usuario_id)
        db.add(c)
    c.ativo = True
    c.status = "CONECTADA"
    _aplicar_item(c, item)
    db.flush()
    atualizar_contas(db, c)
    return c


def atualizar_contas(db: Session, c: ConexaoOpenFinance) -> list[ContaOpenFinance]:
    a = db.get(AgregadorOpenFinance, c.agregador_id)
    existentes = {x.conta_externa: x for x in db.scalars(select(ContaOpenFinance).where(
        ContaOpenFinance.conexao_id == c.id))}
    for conta in provedor(a).contas(c.item_id):
        ext = str(conta["id"])
        x = existentes.get(ext)
        if x is None:
            x = ContaOpenFinance(conexao_id=c.id, conta_externa=ext[:60], nome="Conta")
            db.add(x)
            existentes[ext] = x
        x.nome = (conta.get("name") or conta.get("marketingName") or "Conta")[:120]
        x.numero = (conta.get("number") or None) and str(conta.get("number"))[:40]
        x.tipo = (conta.get("subtype") or conta.get("type") or None) and str(conta.get("subtype") or conta.get("type"))[:30]
        x.saldo = q(Decimal(str(conta["balance"]))) if conta.get("balance") is not None else None
    db.flush()
    return list(existentes.values())


def vincular(db: Session, conta: ContaOpenFinance, conta_bancaria_id: int | None, coligada_id: int) -> ContaOpenFinance:
    from app.modules.bancario.integracao_models import CredencialBancaria
    from app.modules.financeiro.models import ContaBancaria
    if conta_bancaria_id is None:
        conta.conta_bancaria_id = None
        db.flush()
        return conta
    cb = db.get(ContaBancaria, conta_bancaria_id)
    if cb is None or cb.coligada_id != coligada_id:
        raise RegraNegocio("Conta bancária não encontrada nesta coligada")
    outra = db.scalar(select(ContaOpenFinance.id).where(ContaOpenFinance.conta_bancaria_id == conta_bancaria_id,
                                                        ContaOpenFinance.id != conta.id))
    if outra or db.scalar(select(CredencialBancaria.id).where(CredencialBancaria.conta_bancaria_id == conta_bancaria_id,
                                                              CredencialBancaria.canal == "AGREGADOR")):
        raise RegraNegocio(f"A conta {cb.descricao} já está vinculada a outra conta do Open Finance")
    conta.conta_bancaria_id = conta_bancaria_id
    db.flush()
    return conta


def desconectar(db: Session, c: ConexaoOpenFinance) -> ConexaoOpenFinance:
    """Revoga no agregador (apaga o item) e para a sincronização; as contas perdem o vínculo."""
    a = db.get(AgregadorOpenFinance, c.agregador_id)
    try:
        provedor(a).excluir_item(c.item_id)
    except RegraNegocio as e:
        if "Não encontrado" not in str(e):
            raise
    c.status, c.ativo, c.mensagem = "DESCONECTADA", False, "Desconectada pelo usuário"
    for x in db.scalars(select(ContaOpenFinance).where(ContaOpenFinance.conexao_id == c.id)):
        x.conta_bancaria_id = None
    db.flush()
    return c


# ---- sincronização ---------------------------------------------------------------------------------

def sincronizar(db: Session, c: ConexaoOpenFinance, ate: date | None = None) -> dict:
    """Extrato das contas vinculadas. Só conexão ativa e com consentimento válido (422 caso contrário)."""
    from app.modules.bancario import integracao
    if not c.ativo:
        raise RegraNegocio("Conexão desconectada: reconecte o banco")
    if c.consentimento_ate and c.consentimento_ate < datetime.now():
        c.status = "CONSENTIMENTO_EXPIRADO"
        db.flush()
        raise RegraNegocio(f"Consentimento com {c.banco} expirado em {c.consentimento_ate:%d/%m/%Y}: reconecte o banco")
    if c.status not in SINCRONIZAVEIS:
        raise RegraNegocio(f"Conexão com {c.banco} em {c.status.lower().replace('_', ' ')}: reconecte o banco")
    a = db.get(AgregadorOpenFinance, c.agregador_id)
    p = provedor(a)
    ate = ate or date.today()
    total = {"importadas": 0, "duplicadas": 0, "contas": 0}
    for conta in db.scalars(select(ContaOpenFinance).where(ContaOpenFinance.conexao_id == c.id,
                                                           ContaOpenFinance.conta_bancaria_id.is_not(None))):
        de = (conta.sincronizado_ate + timedelta(days=1)) if conta.sincronizado_ate else ate - timedelta(days=30)
        if de > ate:
            continue
        lista = p.transacoes(conta.conta_externa, de, ate)
        novas, dup = integracao.gravar_extrato(db, conta.conta_bancaria_id, lista, de, ate,
                                               f"of-{c.item_id}-{conta.conta_externa}-{len(lista)}")
        conta.sincronizado_ate = ate
        total["importadas"] += novas
        total["duplicadas"] += dup
        total["contas"] += 1
    c.ultima_sincronizacao = datetime.now()
    db.flush()
    return total


def sincronizar_todas(db: Session) -> dict:
    total = {"importadas": 0, "erros": 0}
    for c in db.scalars(select(ConexaoOpenFinance).where(ConexaoOpenFinance.ativo.is_(True),
                                                         ConexaoOpenFinance.status.in_(SINCRONIZAVEIS))):
        try:
            with db.begin_nested():
                total["importadas"] += sincronizar(db, c)["importadas"]
        except RegraNegocio as e:
            c.mensagem = f"Sincronização falhou: {e}"[:500]
            if c.consentimento_ate and c.consentimento_ate < datetime.now():
                c.status = "CONSENTIMENTO_EXPIRADO"
            total["erros"] += 1
    return total


# ---- webhook -------------------------------------------------------------------------------------

def webhook(db: Session, a: AgregadorOpenFinance, segredo_recebido: str | None, corpo: dict) -> dict:
    """Aviso do agregador. O segredo vai no cabeçalho `X-Webhook-Secret` (cadastrado no webhook do Pluggy)."""
    esperado = canais.decifrar_json(a.segredos).get("segredo_webhook") or ""
    if not esperado or not hmac.compare_digest(esperado, segredo_recebido or ""):
        raise RegraNegocio("Assinatura (segredo) do webhook inválida")
    evento = str(corpo.get("event") or "")
    if evento.startswith("payment"):
        pid = str(corpo.get("paymentRequestId") or (corpo.get("data") or {}).get("id") or "")
        pag = db.scalar(select(PagamentoOpenFinance).where(PagamentoOpenFinance.id_externo == pid))
        if pag is None:
            raise RegraNegocio(f"Pagamento {pid} desconhecido")
        consultar_pagamento(db, pag, None)
        return {"evento": evento, "pagamento_id": pag.id, "status": pag.status}
    item_id = str(corpo.get("itemId") or (corpo.get("item") or {}).get("id") or "")
    c = db.scalar(select(ConexaoOpenFinance).where(ConexaoOpenFinance.agregador_id == a.id,
                                                   ConexaoOpenFinance.item_id == item_id))
    if c is None and evento in ("item/created", "item/updated", "item/login_succeeded") and item_id:
        # a pessoa autorizou no banco: o ERP grava a conexão sem esperar a tela (registrar_conexao confere o dono)
        c = registrar_conexao(db, a.coligada_id, item_id, None)
        return {"evento": evento, "conexao_id": c.id, "status": c.status, "resultado": "conexão registrada"}
    if c is None:
        raise RegraNegocio(f"Conexão (item {item_id}) desconhecida para este agregador")
    if evento not in EVENTOS_ITEM:
        return {"evento": evento, "conexao_id": c.id, "status": c.status, "resultado": "ignorado"}
    novo = EVENTOS_ITEM[evento]
    if novo is None:  # atualizado: relê o item (status e validade do consentimento)
        _aplicar_item(c, provedor(a).item(item_id))
    else:
        c.status = novo
        erro = corpo.get("error") or {}
        c.mensagem = (erro.get("message") or f"Evento {evento}")[:500] if isinstance(erro, dict) else str(erro)[:500]
        if novo == "REVOGADA":
            c.ativo = False
    db.flush()
    return {"evento": evento, "conexao_id": c.id, "status": c.status}


# ---- pagamento Pix pelo Open Finance (iniciação) -----------------------------------------------------

def iniciar_pagamento(db: Session, coligada_id: int, conta: ContaOpenFinance, titulo, chave_pix: str | None,
                      retorno_url: str | None, usuario_id: int | None) -> PagamentoOpenFinance:
    """Título a pagar → pedido de pagamento Pix no agregador; o usuário autoriza no banco (url_autorizacao)."""
    from app.modules.bancario.models import Favorecido
    from app.modules.financeiro.models import PAGAR, PENDENTES
    c = db.get(ConexaoOpenFinance, conta.conexao_id)
    if c.coligada_id != coligada_id or not c.ativo:
        raise RegraNegocio("Conexão Open Finance inativa ou de outra coligada")
    if c.status not in SINCRONIZAVEIS or (c.consentimento_ate and c.consentimento_ate < datetime.now()):
        raise RegraNegocio(f"Conexão com {c.banco} sem consentimento válido: reconecte o banco")
    if not conta.conta_bancaria_id:
        raise RegraNegocio("Vincule a conta do Open Finance a uma conta bancária do ERP antes de pagar")
    if titulo.tipo != PAGAR or titulo.status not in PENDENTES:
        raise RegraNegocio("Só título a pagar em aberto pode ser pago pelo Open Finance")
    if db.scalar(select(PagamentoOpenFinance.id).where(PagamentoOpenFinance.titulo_id == titulo.id,
                                                       PagamentoOpenFinance.status == "PENDENTE")):
        raise RegraNegocio("Título já tem um pagamento Open Finance aguardando autorização")
    chave = (chave_pix or "").strip()
    if not chave:
        fav = db.scalar(select(Favorecido).where(Favorecido.parceiro_id == titulo.parceiro_id,
                                                 Favorecido.chave_pix.is_not(None)))
        chave = fav.chave_pix if fav else ""
    if not chave:
        raise RegraNegocio("Informe a chave Pix do favorecido (ou cadastre-a no favorecido do fornecedor)")
    pag = PagamentoOpenFinance(coligada_id=coligada_id, conta_id=conta.id, titulo_id=titulo.id, valor=titulo.saldo,
                               chave_pix=chave[:80], usuario_id=usuario_id)
    db.add(pag)
    db.flush()
    r = provedor(db.get(AgregadorOpenFinance, c.agregador_id)).iniciar_pix(
        valor=titulo.saldo, chave_pix=chave, nome=titulo.parceiro.nome, documento=titulo.parceiro.cpf_cnpj or "",
        descricao=f"Título {titulo.prefixo}{titulo.numero}/{titulo.parcela}", referencia=f"ERP-OF-{pag.id}",
        retorno_url=retorno_url)
    pag.id_externo, pag.url_autorizacao, pag.status_externo = r["id"][:60], (r.get("url") or "")[:500] or None, r.get("status")
    db.flush()
    return pag


def consultar_pagamento(db: Session, pag: PagamentoOpenFinance, usuario_id: int | None) -> PagamentoOpenFinance:
    """Consulta no agregador; confirmado, baixa o título uma única vez (o estado do pagamento é o guarda)."""
    from app.modules.financeiro import service as financeiro
    from app.modules.financeiro.models import PENDENTES, Titulo
    from app.modules.financeiro.schemas import BaixaIn
    if pag.status != "PENDENTE":
        return pag
    conta = db.get(ContaOpenFinance, pag.conta_id)
    c = db.get(ConexaoOpenFinance, conta.conexao_id)
    r = provedor(db.get(AgregadorOpenFinance, c.agregador_id)).consultar_pagamento(pag.id_externo)
    pag.status_externo = str(r.get("status") or "")[:40]
    if pag.status_externo.upper() in PAGAMENTO_OK:
        titulo = db.get(Titulo, pag.titulo_id)
        if titulo.status in PENDENTES:
            b = financeiro.baixar(db, titulo, BaixaIn(
                conta_bancaria_id=conta.conta_bancaria_id, data=date.today(), forma_pagamento="PIX",
                numero_documento=pag.id_externo[-30:], valor=min(pag.valor, titulo.saldo),
                historico=f"Pix Open Finance {c.banco} {pag.id_externo}"[:200]), usuario_id)
            pag.baixa_id = b.id
        pag.status, pag.confirmado_em = "CONFIRMADO", datetime.now()
    elif pag.status_externo.upper() in PAGAMENTO_FALHA:
        pag.status = "RECUSADO"
    db.flush()
    return pag


# ---- visões --------------------------------------------------------------------------------------

def conexao_out(db: Session, c: ConexaoOpenFinance) -> dict:
    contas = db.scalars(select(ContaOpenFinance).where(ContaOpenFinance.conexao_id == c.id).order_by(ContaOpenFinance.id))
    from app.modules.core.models import Usuario
    quem = db.get(Usuario, c.conectado_por) if c.conectado_por else None
    return {"id": c.id, "item_id": c.item_id, "banco": c.banco, "conector_id": c.conector_id, "status": c.status,
            "logo_url": c.logo_url, "cor": c.cor, "conectado_por": quem.nome if quem else None, "conectado_em": c.criado_em,
            "status_externo": c.status_externo, "consentimento_ate": c.consentimento_ate, "ativo": c.ativo,
            "ultima_sincronizacao": c.ultima_sincronizacao, "mensagem": c.mensagem,
            "contas": [{"id": x.id, "conta_externa": x.conta_externa, "nome": x.nome, "numero": x.numero,
                        "tipo": x.tipo, "saldo": x.saldo, "conta_bancaria_id": x.conta_bancaria_id,
                        "sincronizado_ate": x.sincronizado_ate} for x in contas]}


def pagamento_out(p: PagamentoOpenFinance) -> dict:
    return {k: getattr(p, k) for k in ("id", "conta_id", "titulo_id", "valor", "chave_pix", "id_externo",
                                       "url_autorizacao", "status", "status_externo", "confirmado_em", "baixa_id")}
