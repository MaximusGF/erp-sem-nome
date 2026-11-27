"""claude-2: proxy confiável chegando como IPv4 embutido em IPv6 (::ffff:10.x), como no Railway."""
from types import SimpleNamespace

from app import limite_login


def _req(host, cab):
    return SimpleNamespace(client=SimpleNamespace(host=host), headers=cab)


def test_proxy_ipv4_mapeado_em_ipv6_e_confiavel_e_usa_o_ip_real(monkeypatch):
    monkeypatch.setattr(limite_login.settings, "proxies_confiaveis", ["10.0.0.0/8", "fd00::/8"])
    assert limite_login._confiavel("::ffff:10.251.20.98")
    r = _req("::ffff:10.251.20.98", {"x-real-ip": "200.10.20.30"})
    assert limite_login.ip_cliente(r) == "200.10.20.30"
    direto = _req("::ffff:177.1.2.3", {"x-real-ip": "1.1.1.1"})  # de fora: não confia no cabeçalho
    assert limite_login.ip_cliente(direto) == "177.1.2.3"
