"""Limite de tentativas de login com falha por IP (janela deslizante, em memória).

Escopo: um processo (worker). Com vários workers (WEB_CONCURRENCY > 1, padrão 2 na imagem) cada worker conta as
próprias falhas, então o limite efetivo por IP fica até N × workers; com várias máquinas, cada uma conta as suas. Para um limite global, troque o
armazenamento por um compartilhado (Redis ou tabela). O bloqueio por usuário (política de senha) continua valendo
à parte, no banco.
"""
import ipaddress
import threading
import time
from collections import deque

from fastapi import HTTPException, Request

from app.config import settings


def _redes_confiaveis() -> list:
    redes = []
    for p in settings.proxies_confiaveis:
        try:
            redes.append(ipaddress.ip_network(p, strict=False))
        except ValueError:
            continue
    return redes


def _confiavel(ip: str | None) -> bool:
    if not ip:
        return False
    try:
        endereco = ipaddress.ip_address(ip)
        if isinstance(endereco, ipaddress.IPv6Address) and endereco.ipv4_mapped:  # claude-2: ::ffff:10.x (Railway)
            endereco = endereco.ipv4_mapped
    except ValueError:
        return False
    return any(endereco in rede for rede in _redes_confiaveis())


def ip_cliente(request: Request) -> str | None:
    """IP de quem chamou. Atrás do nginx/Caddy (proxies confiáveis) vale o X-Real-IP que o nginx repassa, ou o
    último endereço não confiável do X-Forwarded-For; conexões diretas usam o endereço do socket."""
    direto = request.client.host if request.client else None
    if direto and direto.startswith("::ffff:") and "." in direto:  # claude-2: IPv4 embutido em IPv6
        direto = direto[7:]
    if not _confiavel(direto):
        return direto
    real = (request.headers.get("x-real-ip") or "").strip()
    if real:
        return real
    encaminhados = [p.strip() for p in (request.headers.get("x-forwarded-for") or "").split(",") if p.strip()]
    for ip in reversed(encaminhados):
        if not _confiavel(ip):
            return ip
    return encaminhados[0] if encaminhados else direto


class LimitadorLogin:
    def __init__(self) -> None:
        self._falhas: dict[str, deque] = {}
        self._trava = threading.Lock()

    def _limpar(self, fila: deque, agora: float, janela: int) -> None:
        while fila and agora - fila[0] > janela:
            fila.popleft()

    def verificar(self, ip: str | None) -> None:
        """Recusa com 429 quando o IP já atingiu o limite de falhas dentro da janela."""
        limite, janela = settings.login_limite_falhas, settings.login_limite_janela
        if not ip or limite <= 0:
            return
        agora = time.monotonic()
        with self._trava:
            fila = self._falhas.get(ip)
            if not fila:
                return
            self._limpar(fila, agora, janela)
            if len(fila) < limite:
                return
            espera = int(janela - (agora - fila[0])) + 1
        minutos = max(1, (espera + 59) // 60)
        raise HTTPException(429, f"Muitas tentativas de login com falha deste endereço. Tente de novo em {minutos} "
                                 f"minuto(s).", headers={"Retry-After": str(espera)})

    def registrar_falha(self, ip: str | None) -> None:
        if not ip or settings.login_limite_falhas <= 0:
            return
        agora = time.monotonic()
        with self._trava:
            fila = self._falhas.setdefault(ip, deque())
            self._limpar(fila, agora, settings.login_limite_janela)
            fila.append(agora)
            if len(self._falhas) > 50_000:  # proteção de memória contra varredura de muitos IPs
                for chave in [k for k, f in self._falhas.items() if not f][:10_000]:
                    self._falhas.pop(chave, None)

    def zerar(self) -> None:
        with self._trava:
            self._falhas.clear()


limitador = LimitadorLogin()
