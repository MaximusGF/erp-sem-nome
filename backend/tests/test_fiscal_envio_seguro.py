"""claude-2 — Envio seguro da NF-e: conferência com o esquema oficial antes de enviar, nota sem resposta da SEFAZ vira
INDETERMINADA e é consultada antes de qualquer reenvio, e a duplicidade 204 guarda a autorização que já existe."""
import httpx
import pytest

from app.database import SessionLocal
from app.modules.fiscal import esquema, sefaz
from app.modules.movimentos.models import Movimento
from tests.test_nfe import _emitir_nf, _subir_certificado

T = "/api/fiscal/nfe"


def _nota(client):
    _subir_certificado(client)
    return _emitir_nf(client)


def test_nfe_do_erp_passa_no_esquema_oficial_e_xml_quebrado_nao(client):
    nf = _nota(client)
    r = client.post(f"{T}/{nf['id']}/transmitir")
    assert r.status_code == 200 and r.json()["status_nfe"] == "AUTORIZADA", r.text
    with SessionLocal() as db:
        xml = db.get(Movimento, nf["id"]).xml_autorizado
    assert esquema.erros(xml) == []
    quebrado = xml.replace("<cNF>", "<cNFx>").replace("</cNF>", "</cNFx>")
    assert esquema.erros(quebrado) and "cNFx" in " ".join(esquema.erros(quebrado))


def test_xml_fora_do_esquema_nao_e_enviado(client, monkeypatch):
    nf = _nota(client)
    monkeypatch.setattr(esquema, "erros", lambda xml: ["cNF: valor inválido"])
    monkeypatch.setattr(sefaz, "autorizar", lambda *a, **k: pytest.fail("não podia enviar"))
    r = client.post(f"{T}/{nf['id']}/transmitir")
    assert r.status_code == 422 and "esquema oficial" in r.text and "cNF" in r.text


def test_sem_resposta_da_sefaz_consulta_antes_de_reenviar(client, monkeypatch):
    nf = _nota(client)

    def sem_resposta(*a, **k):
        raise httpx.ReadTimeout("tempo esgotado")
    monkeypatch.setattr(sefaz, "autorizar", sem_resposta)
    r = client.post(f"{T}/{nf['id']}/transmitir")
    assert r.status_code == 200 and r.json()["status_nfe"] == "INDETERMINADA", r.text
    # a nota chegou à SEFAZ: a nova tentativa só consulta e guarda o protocolo (o simulado responde autorizada)
    monkeypatch.setattr(sefaz, "autorizar", lambda *a, **k: pytest.fail("não podia reenviar"))
    r = client.post(f"{T}/{nf['id']}/transmitir")
    assert r.status_code == 200 and r.json()["status_nfe"] == "AUTORIZADA" and r.json()["protocolo"], r.text
    with SessionLocal() as db:
        assert "nfeProc" in (db.get(Movimento, nf["id"]).xml_autorizado or "")


def test_sem_resposta_e_nao_consta_na_sefaz_envia_de_novo(client, monkeypatch):
    nf = _nota(client)
    original = sefaz.autorizar

    def sem_resposta(*a, **k):
        raise httpx.ConnectError("sem rede")
    monkeypatch.setattr(sefaz, "autorizar", sem_resposta)
    assert client.post(f"{T}/{nf['id']}/transmitir").json()["status_nfe"] == "INDETERMINADA"
    monkeypatch.setattr(sefaz, "consultar", lambda *a, **k: sefaz.Retorno(cstat="217", motivo="NF-e não consta na base"))
    monkeypatch.setattr(sefaz, "autorizar", original)
    r = client.post(f"{T}/{nf['id']}/transmitir")
    assert r.json()["status_nfe"] == "AUTORIZADA", r.text


def test_duplicidade_204_guarda_a_autorizacao_existente(client, monkeypatch):
    nf = _nota(client)
    monkeypatch.setattr(sefaz, "autorizar", lambda *a, **k: sefaz.Retorno(cstat="204", motivo="Duplicidade de NF-e"))
    r = client.post(f"{T}/{nf['id']}/transmitir")
    assert r.status_code == 200 and r.json()["status_nfe"] == "AUTORIZADA" and r.json()["protocolo"], r.text


def test_consultar_nota_nunca_enviada_nao_muda_a_situacao(client):
    nf = _nota(client)
    r = client.post(f"{T}/{nf['id']}/consultar").json()
    assert r["status_nfe"] == "GERADA"  # o simulado responde "autorizada", mas a nota nunca saiu do ERP
