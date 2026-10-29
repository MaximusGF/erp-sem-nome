"""Adaptadores de gateway de cartão do checkout (ERP-0296): Mercado Pago e Asaas, pelas APIs REST públicas.

O portal nunca vê o número do cartão: o navegador tokeniza no SDK do gateway (chave pública) e o checkout envia
só o token. Aqui o ERP cria a cobrança com o token, consulta o pagamento e valida o webhook. Cada provedor segue
a mesma interface (`ProvedorCartao`); a URL base é configurável (sandbox ou produção) e `TRANSPORTES_TESTE` injeta
um `httpx.MockTransport` nos testes.

- **Mercado Pago:** `POST /v1/payments` e `GET /v1/payments/{id}` com `Authorization: Bearer <access token>`.
  Webhook com `x-signature: ts=...,v1=...` (HMAC-SHA256 de `id:<data.id>;request-id:<x-request-id>;ts:<ts>;`).
- **Asaas:** `GET/POST /customers`, `POST /payments` (`billingType=CREDIT_CARD`, `creditCardToken`) e
  `GET /payments/{id}` com o cabeçalho `access_token`. Webhook com o cabeçalho `asaas-access-token`.

Em qualquer caso o webhook só serve de aviso: o estado do pagamento é sempre relido na API do gateway.
"""
import hashlib
import hmac
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Protocol

import httpx

from app.common import RegraNegocio

PROVEDORES = ("MERCADO_PAGO", "ASAAS")
URL_PADRAO = {"MERCADO_PAGO": "https://api.mercadopago.com", "ASAAS": "https://api-sandbox.asaas.com/v3"}
# para os testes: transporte httpx.MockTransport por id de gateway
TRANSPORTES_TESTE: dict[int, httpx.BaseTransport] = {}


@dataclass
class CobrancaCartao:
    referencia: str  # PTL-<id do pedido do portal>, também a chave de idempotência
    valor: Decimal
    token: str
    parcelas: int
    descricao: str
    bandeira: str | None
    pagador_nome: str
    pagador_documento: str
    pagador_email: str
    ip: str | None = None


@dataclass
class ResultadoCartao:
    id_externo: str
    status: str  # CONFIRMADO | PENDENTE | RECUSADO | ESTORNADO | CANCELADO
    status_externo: str
    mensagem: str | None = None
    autorizacao: str | None = None
    ultimos_digitos: str | None = None
    bandeira: str | None = None
    valor: Decimal | None = None


class ProvedorCartao(Protocol):
    def cobrar(self, c: CobrancaCartao) -> ResultadoCartao: ...

    def consultar(self, id_externo: str) -> ResultadoCartao: ...

    def id_do_webhook(self, cabecalhos: dict, consulta: dict, corpo: dict, segredo: str | None) -> str:
        """Valida a assinatura/segredo do aviso e devolve o id externo do pagamento (RegraNegocio se inválido)."""
        ...


class _Http:
    def __init__(self, base_url: str, cabecalhos: dict, transport: httpx.BaseTransport | None):
        if not base_url:
            raise RegraNegocio("Informe a URL base da API do gateway")
        self.base, self.cabecalhos, self.transport = base_url.rstrip("/"), cabecalhos, transport

    def chamar(self, metodo: str, caminho: str, corpo: dict | None = None, extra: dict | None = None,
               params: dict | None = None) -> tuple[int, dict]:
        with httpx.Client(timeout=30, transport=self.transport) as c:
            r = c.request(metodo, self.base + caminho, json=corpo, params=params,
                          headers={**self.cabecalhos, **(extra or {})})
        try:
            dados = r.json() if r.content else {}
        except ValueError:
            dados = {"texto": r.text[:300]}
        if r.status_code in (401, 403):
            raise RegraNegocio(f"Gateway recusou a credencial ({r.status_code}): confira o access token")
        if r.status_code >= 500:
            raise RegraNegocio(f"Gateway indisponível ({r.status_code}): tente de novo em instantes")
        return r.status_code, dados


# ---- Mercado Pago ------------------------------------------------------------------------------

MP_ESTADOS = {"approved": "CONFIRMADO", "authorized": "PENDENTE", "in_process": "PENDENTE", "pending": "PENDENTE",
              "in_mediation": "PENDENTE", "rejected": "RECUSADO", "cancelled": "CANCELADO", "refunded": "ESTORNADO",
              "charged_back": "ESTORNADO"}


class MercadoPago:
    def __init__(self, base_url: str, access_token: str, transport: httpx.BaseTransport | None = None):
        if not access_token:
            raise RegraNegocio("Gateway Mercado Pago sem access token")
        self.http = _Http(base_url, {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
                          transport)

    @staticmethod
    def _resultado(d: dict) -> ResultadoCartao:
        st = str(d.get("status") or "")
        card = d.get("card") or {}
        return ResultadoCartao(id_externo=str(d.get("id")), status=MP_ESTADOS.get(st, "PENDENTE"), status_externo=st,
                               mensagem=d.get("status_detail"), autorizacao=d.get("authorization_code"),
                               ultimos_digitos=card.get("last_four_digits"), bandeira=d.get("payment_method_id"),
                               valor=Decimal(str(d["transaction_amount"])) if d.get("transaction_amount") is not None
                               else None)

    def cobrar(self, c: CobrancaCartao) -> ResultadoCartao:
        doc = "".join(x for x in c.pagador_documento if x.isdigit())
        corpo = {"transaction_amount": float(c.valor), "token": c.token, "description": c.descricao[:250],
                 "installments": c.parcelas, "external_reference": c.referencia,
                 "payer": {"email": c.pagador_email, "identification": {"type": "CPF" if len(doc) == 11 else "CNPJ",
                                                                        "number": doc}}}
        if c.bandeira:
            corpo["payment_method_id"] = c.bandeira
        status, d = self.http.chamar("POST", "/v1/payments", corpo, {"X-Idempotency-Key": c.referencia})
        if status >= 400:
            raise RegraNegocio(f"Mercado Pago recusou a cobrança: {d.get('message') or d}"[:300])
        return self._resultado(d)

    def consultar(self, id_externo: str) -> ResultadoCartao:
        status, d = self.http.chamar("GET", f"/v1/payments/{id_externo}")
        if status >= 400:
            raise RegraNegocio(f"Pagamento {id_externo} não encontrado no Mercado Pago")
        return self._resultado(d)

    def id_do_webhook(self, cabecalhos: dict, consulta: dict, corpo: dict, segredo: str | None) -> str:
        data_id = str(consulta.get("data.id") or (corpo.get("data") or {}).get("id") or "")
        if not data_id:
            raise RegraNegocio("Aviso do Mercado Pago sem data.id")
        if not segredo:
            raise RegraNegocio("Gateway sem segredo de webhook configurado: aviso recusado")
        partes = dict(p.strip().split("=", 1) for p in (cabecalhos.get("x-signature") or "").split(",") if "=" in p)
        ts, v1 = partes.get("ts"), partes.get("v1")
        if not ts or not v1:
            raise RegraNegocio("Assinatura do webhook ausente (x-signature)")
        manifesto = f"id:{data_id.lower() if data_id.isalnum() else data_id};"
        if cabecalhos.get("x-request-id"):
            manifesto += f"request-id:{cabecalhos['x-request-id']};"
        manifesto += f"ts:{ts};"
        esperado = hmac.new(segredo.encode(), manifesto.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(esperado, v1):
            raise RegraNegocio("Assinatura do webhook inválida")
        return data_id


# ---- Asaas -------------------------------------------------------------------------------------

ASAAS_ESTADOS = {"CONFIRMED": "CONFIRMADO", "RECEIVED": "CONFIRMADO", "RECEIVED_IN_CASH": "CONFIRMADO",
                 "PENDING": "PENDENTE", "AWAITING_RISK_ANALYSIS": "PENDENTE", "AUTHORIZED": "PENDENTE",
                 "OVERDUE": "PENDENTE", "REFUNDED": "ESTORNADO", "REFUND_REQUESTED": "ESTORNADO",
                 "CHARGEBACK_REQUESTED": "ESTORNADO", "CHARGEBACK_DISPUTE": "ESTORNADO", "DELETED": "CANCELADO",
                 "REFUSED": "RECUSADO"}


class Asaas:
    def __init__(self, base_url: str, access_token: str, transport: httpx.BaseTransport | None = None):
        if not access_token:
            raise RegraNegocio("Gateway Asaas sem chave de API")
        self.http = _Http(base_url, {"access_token": access_token, "Content-Type": "application/json",
                                     "User-Agent": "ERP-portal"}, transport)

    @staticmethod
    def _resultado(d: dict) -> ResultadoCartao:
        st = str(d.get("status") or "")
        cartao = d.get("creditCard") or {}
        return ResultadoCartao(id_externo=str(d.get("id")), status=ASAAS_ESTADOS.get(st, "PENDENTE"), status_externo=st,
                               autorizacao=d.get("nossoNumero"), ultimos_digitos=cartao.get("creditCardNumber"),
                               bandeira=cartao.get("creditCardBrand"),
                               valor=Decimal(str(d["value"])) if d.get("value") is not None else None)

    @staticmethod
    def _erro(d: dict) -> str:
        erros = d.get("errors") or []
        return "; ".join(str(e.get("description")) for e in erros if isinstance(e, dict)) or str(d)[:200]

    def _cliente(self, c: CobrancaCartao) -> str:
        doc = "".join(x for x in c.pagador_documento if x.isdigit())
        status, d = self.http.chamar("GET", "/customers", params={"cpfCnpj": doc})
        if status < 400 and d.get("data"):
            return str(d["data"][0]["id"])
        status, d = self.http.chamar("POST", "/customers", {"name": c.pagador_nome[:100], "cpfCnpj": doc,
                                                            "email": c.pagador_email})
        if status >= 400:
            raise RegraNegocio(f"Asaas recusou o cadastro do pagador: {self._erro(d)}")
        return str(d["id"])

    def cobrar(self, c: CobrancaCartao) -> ResultadoCartao:
        corpo = {"customer": self._cliente(c), "billingType": "CREDIT_CARD", "dueDate": f"{date.today():%Y-%m-%d}",
                 "description": c.descricao[:500], "externalReference": c.referencia, "creditCardToken": c.token,
                 "remoteIp": c.ip or "127.0.0.1"}
        if c.parcelas > 1:
            corpo.update({"installmentCount": c.parcelas, "totalValue": float(c.valor)})
        else:
            corpo["value"] = float(c.valor)
        status, d = self.http.chamar("POST", "/payments", corpo)
        if status >= 400:
            raise RegraNegocio(f"Asaas recusou a cobrança: {self._erro(d)}"[:300])
        return self._resultado(d)

    def consultar(self, id_externo: str) -> ResultadoCartao:
        status, d = self.http.chamar("GET", f"/payments/{id_externo}")
        if status >= 400:
            raise RegraNegocio(f"Pagamento {id_externo} não encontrado no Asaas")
        return self._resultado(d)

    def id_do_webhook(self, cabecalhos: dict, consulta: dict, corpo: dict, segredo: str | None) -> str:
        if not segredo:
            raise RegraNegocio("Gateway sem segredo de webhook configurado: aviso recusado")
        if not hmac.compare_digest(segredo, cabecalhos.get("asaas-access-token") or ""):
            raise RegraNegocio("Token do webhook do Asaas inválido")
        pid = str((corpo.get("payment") or {}).get("id") or "")
        if not pid:
            raise RegraNegocio("Aviso do Asaas sem payment.id")
        return pid


def provedor(nome: str, base_url: str, access_token: str, gateway_id: int | None = None) -> ProvedorCartao:
    transport = TRANSPORTES_TESTE.get(gateway_id) if gateway_id else None
    if nome == "MERCADO_PAGO":
        return MercadoPago(base_url, access_token, transport)
    if nome == "ASAAS":
        return Asaas(base_url, access_token, transport)
    raise RegraNegocio(f"Provedor de cartão {nome} não suportado (use {', '.join(PROVEDORES)})")
