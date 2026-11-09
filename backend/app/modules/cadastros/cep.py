"""Consulta de CEP feita pelo servidor.

O navegador não pode chamar o ViaCEP direto: a política de segurança do site (Content-Security-Policy) só permite
conexões com o próprio ERP. Por isso o frontend pergunta a `/api/publico/cep/{cep}` e o servidor consulta o ViaCEP
(reserva: BrasilAPI). Só o CEP sai do servidor. Resultado em cache por 24 horas; limite de consultas por IP, porque a
rota é pública (autocadastro dos portais).
"""
import re
import time
from collections import deque

import httpx
from fastapi import APIRouter, HTTPException, Request

publico = APIRouter(prefix="/publico", tags=["CEP"])

_CACHE: dict[str, tuple[float, dict | None]] = {}
_VALIDADE = 24 * 3600
_POR_IP: dict[str, deque] = {}
_LIMITE, _JANELA = 60, 60.0  # consultas por IP por minuto


def _limitar(ip: str) -> None:
    agora = time.monotonic()
    fila = _POR_IP.setdefault(ip, deque())
    while fila and agora - fila[0] > _JANELA:
        fila.popleft()
    if len(fila) >= _LIMITE:
        raise HTTPException(429, "Muitas consultas de CEP em pouco tempo: aguarde um minuto")
    fila.append(agora)


def _viacep(cep: str) -> dict | None:
    r = httpx.get(f"https://viacep.com.br/ws/{cep}/json/", timeout=4.0)
    r.raise_for_status()
    j = r.json()
    if j.get("erro"):
        return None
    return {"cep": cep, "logradouro": j.get("logradouro") or "", "bairro": j.get("bairro") or "",
            "cidade": j.get("localidade") or "", "uf": j.get("uf") or "", "codigo_ibge": j.get("ibge") or "",
            "complemento": j.get("complemento") or "", "fonte": "ViaCEP"}


def _brasilapi(cep: str) -> dict | None:
    r = httpx.get(f"https://brasilapi.com.br/api/cep/v1/{cep}", timeout=4.0)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    j = r.json()
    return {"cep": cep, "logradouro": j.get("street") or "", "bairro": j.get("neighborhood") or "",
            "cidade": j.get("city") or "", "uf": j.get("state") or "", "codigo_ibge": "", "complemento": "",
            "fonte": "BrasilAPI"}


FONTES = (_viacep, _brasilapi)


def consultar(cep: str) -> dict | None:
    """Endereço do CEP, ou None quando o CEP não existe. Erro 503 quando nenhuma fonte responde."""
    d = re.sub(r"\D", "", cep or "")
    if len(d) != 8:
        raise HTTPException(422, "CEP deve ter 8 dígitos")
    guardado = _CACHE.get(d)
    if guardado and guardado[0] > time.time():
        return guardado[1]
    falhas = 0
    for fonte in FONTES:
        try:
            dados = fonte(d)
        except Exception:  # noqa: BLE001 — fonte fora do ar: tenta a próxima
            falhas += 1
            continue
        if dados is not None or fonte is FONTES[-1]:
            _CACHE[d] = (time.time() + _VALIDADE, dados)
            return dados
    if falhas == len(FONTES):
        raise HTTPException(503, "Serviço de CEP indisponível agora: digite o endereço")
    _CACHE[d] = (time.time() + _VALIDADE, None)
    return None


@publico.get("/cep/{cep}")
def cep(cep: str, request: Request):
    _limitar(request.client.host if request.client else "?")
    dados = consultar(cep)
    if dados is None:
        raise HTTPException(404, "CEP não encontrado")
    return dados
