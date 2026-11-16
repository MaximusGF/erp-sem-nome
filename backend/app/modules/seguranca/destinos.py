"""Política de destinos de rede para chamadas que o servidor faz a endereços cadastrados por usuários (pentest PT04,
PT11, PT12).

Conectores de importação (API e banco legado) e o teste de conectividade aceitam um endereço digitado na tela. Sem
política, isso vira SSRF: o servidor alcança o próprio loopback, os metadados da nuvem (169.254.169.254) e a rede
interna, e devolve o que leu. Regra: o nome é resolvido e TODO endereço resultante tem de ser público; loopback,
link-local, rede privada, reservados e multicast são recusados — salvo o que a TI liberar explicitamente em
DESTINOS_INTERNOS_PERMITIDOS (lista separada por vírgula de nomes de host, IPs ou redes CIDR), por exemplo o banco
legado da rede local.

Nome que não resolve é aceito na validação (a conexão falha sozinha); a validação é repetida imediatamente antes de
cada chamada, para não valer só no cadastro.
"""
from __future__ import annotations

import ipaddress
import os
import socket
from urllib.parse import urlsplit

from app.common import RegraNegocio

ESQUEMAS_HTTP = ("http", "https")


def _liberados() -> tuple[set[str], list]:
    nomes, redes = set(), []
    for item in (os.getenv("DESTINOS_INTERNOS_PERMITIDOS") or "").split(","):
        item = item.strip().lower()
        if not item:
            continue
        try:
            redes.append(ipaddress.ip_network(item, strict=False))
        except ValueError:
            nomes.add(item)
    return nomes, redes


def _proibido(ip: ipaddress._BaseAddress) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return (ip.is_loopback or ip.is_link_local or ip.is_private or ip.is_reserved or ip.is_multicast
            or ip.is_unspecified or not ip.is_global)


def _resolver(host: str) -> list[ipaddress._BaseAddress]:
    try:
        return [ipaddress.ip_address(host)]
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, None)
    except (socket.gaierror, UnicodeError, OSError):
        return []  # não resolve: a conexão também não vai sair
    return [ipaddress.ip_address(i[4][0].split("%")[0]) for i in infos]


def exigir_host_permitido(host: str | None, contexto: str = "Destino") -> None:
    host = (host or "").strip().strip("[]").lower().rstrip(".")
    if not host:
        raise RegraNegocio(f"{contexto}: informe o endereço do servidor")
    nomes, redes = _liberados()
    if host in nomes:
        return
    for ip in _resolver(host):
        if any(ip in r for r in redes):
            continue
        if _proibido(ip):
            raise RegraNegocio(f"{contexto}: endereço interno ou reservado não é permitido ({host}). Se for um "
                               "servidor da empresa, peça à TI para liberá-lo em DESTINOS_INTERNOS_PERMITIDOS")


def exigir_url_permitida(url: str, contexto: str = "Destino") -> None:
    partes = urlsplit(url or "")
    if partes.scheme.lower() not in ESQUEMAS_HTTP:
        raise RegraNegocio(f"{contexto}: a URL deve ser http(s)")
    if partes.username or partes.password:
        raise RegraNegocio(f"{contexto}: não informe usuário e senha na URL; use os cabeçalhos")
    exigir_host_permitido(partes.hostname, contexto)
