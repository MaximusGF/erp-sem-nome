"""V10 pacote E2 — fiscal: causa por cStat e retentativa das transitórias (AUT-059)."""
from datetime import datetime, timedelta

from app.database import SessionLocal


def _nf_rejeitada(client, cstats):
    from app.modules.fiscal.dominio10 import registrar_rejeicao
    from app.modules.movimentos.models import Movimento
    from tests.test_nfe import _emitir_nf, _subir_certificado
    _subir_certificado(client)
    nf = _emitir_nf(client)
    with SessionLocal() as db:
        m = db.get(Movimento, nf["id"])
        m.status_nfe = "REJEITADA"
        for c in cstats:
            registrar_rejeicao(db, m, c, f"motivo {c}")
        db.commit()
    return nf


def test_aut059_cstat_539_e_duplicidade_e_nao_entra_na_fila_de_retentativa(client):
    nf = _nf_rejeitada(client, ["539"])
    linha = next(x for x in client.get("/api/fiscal/rejeicoes/classificadas").json() if x["movimento_id"] == nf["id"])
    assert linha["categoria"] == "DUPLICIDADE" and linha["transitoria"] is False and linha["sugestao"]
    assert client.get("/api/fiscal/rejeicoes/classificadas?categoria=SCHEMA").json() == []
    assert client.post("/api/fiscal/rejeicoes/retentativas/avaliar").status_code == 200
    assert all(r["movimento_id"] != nf["id"] for r in client.get("/api/fiscal/rejeicoes/retentativas").json())
    assert client.post(f"/api/fiscal/nfe/{nf['id']}/transmitir").status_code == 422  # XML igual não é reenviado


def test_aut059_transitoria_108_vira_pronta_apos_backoff_e_esgota_no_limite(client):
    from app.modules.fiscal.rejeicoes_causa import avaliar_retentativas
    nf = _nf_rejeitada(client, ["108"])
    with SessionLocal() as db:
        avaliar_retentativas(db, datetime.now())
        db.commit()
    r = next(x for x in client.get("/api/fiscal/rejeicoes/retentativas").json() if x["movimento_id"] == nf["id"])
    assert r["estado"] == "AGUARDANDO" and r["tentativas"] == 0
    with SessionLocal() as db:
        res = avaliar_retentativas(db, datetime.now() + timedelta(hours=1))
        db.commit()
    assert res["prontas"] >= 1
    r = next(x for x in client.get("/api/fiscal/rejeicoes/retentativas").json() if x["movimento_id"] == nf["id"])
    assert r["estado"] == "PRONTA"
    # mais três rejeições transitórias: passa do limite e exige análise humana
    from app.modules.fiscal.dominio10 import registrar_rejeicao
    from app.modules.movimentos.models import Movimento
    with SessionLocal() as db:
        m = db.get(Movimento, nf["id"])
        for _ in range(3):
            registrar_rejeicao(db, m, "108", "serviço paralisado")
        avaliar_retentativas(db, datetime.now() + timedelta(days=1))
        db.commit()
    r = next(x for x in client.get("/api/fiscal/rejeicoes/retentativas").json() if x["movimento_id"] == nf["id"])
    assert r["estado"] == "ESGOTADA" and r["tentativas"] == 3


def test_aut060_checklist_fiscal_bloqueia_geracao_com_xml_nao_escriturado_e_registra_quem_forcou(client):
    from datetime import date
    from tests.test_apuracao_fiscal import _xml_fornecedor
    hoje = date.today()
    comp = f"{hoje.year}-{hoje.month:02d}"
    corpo = {"ano": hoje.year, "mes": hoje.month}
    chave, xml = _xml_fornecedor(7001)
    assert client.post("/api/fiscal/entradas-xml", files={"arquivo": ("n.xml", xml, "application/xml")}).status_code == 200
    chk = client.get(f"/api/fiscal/fechamento/{comp}").json()
    passo = next(p for p in chk["passos"] if p["codigo"] == "XML_NAO_ESCRITURADO")
    assert passo["quantidade"] == 1 and chk["pronto"] is False and chk["geracao_liberada"] is False
    r = client.post("/api/fiscal/sped/efd-contribuicoes", json=corpo)
    assert r.status_code == 422 and "bloqueada" in r.text
    assert client.post("/api/fiscal/sped/efd-contribuicoes?conferir=true", json=corpo).status_code == 200  # conferir não bloqueia
    assert client.post(f"/api/fiscal/fechamento/{comp}/liberar-geracao", json={"motivo": "curto"}).status_code == 422
    r = client.post(f"/api/fiscal/fechamento/{comp}/liberar-geracao", json={"motivo": "XML em análise com o fornecedor"})
    assert r.status_code == 200 and r.json()["geracao_liberada"] is True and r.json()["liberacao"]["usuario_id"]
    assert client.post("/api/fiscal/sped/efd-contribuicoes", json=corpo).status_code == 200
    assert client.get("/api/fiscal/fechamento/2026-13").status_code == 422


def _entrada_com_xped(client, oc_numero, forn_cnpj, valor=3000):
    from datetime import date
    from app.modules.fiscal.apuracao_models import EntradaXml
    xml = ('<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe"><NFe><infNFe><det nItem="1"><prod>'
           f'<xPed>{oc_numero}</xPed></prod></det></infNFe></NFe></nfeProc>')
    with SessionLocal() as db:
        e = EntradaXml(filial_id=1, chave="3" * 44, emitente_cnpj=forn_cnpj, emitente_nome="Fornecedor", numero=1,
                       serie="1", emissao=date.today(), valor=valor, xml=xml)
        db.add(e)
        db.commit()
        return e.id


def test_aut056_xml_com_xped_sugere_a_oc_do_fornecedor_sem_escriturar(client):
    from app.modules.compras.models import OrdemCompra
    from app.modules.cadastros.models import Parceiro
    from tests.test_compras_p2p import _oc_simples
    produto = client.get("/api/cadastros/produtos").json()[0]["id"]
    _, oc = _oc_simples(client, produto)
    with SessionLocal() as db:
        forn = db.get(Parceiro, db.get(OrdemCompra, oc["id"]).fornecedor_id)
        cnpj, numero = forn.cpf_cnpj, db.get(OrdemCompra, oc["id"]).numero
    eid = _entrada_com_xped(client, numero, cnpj, valor=9999999)
    s = client.get(f"/api/fiscal/entradas-xml/{eid}/sugestao-oc").json()
    assert [x["numero"] for x in s] == [numero] and s[0]["confianca"] == "ALTA"
    sem = _entrada_com_xped_outro = None
    from app.modules.fiscal.apuracao_models import EntradaXml
    with SessionLocal() as db:
        e = db.get(EntradaXml, eid)
        assert e.estado == "RECEBIDA" and e.movimento_id is None  # escrituração continua manual
        e.xml = e.xml.replace(f"<xPed>{numero}</xPed>", "<xPed>99999</xPed>")
        db.commit()
    assert client.get(f"/api/fiscal/entradas-xml/{eid}/sugestao-oc").json() == []
    assert sem is None


def test_aut056_rotina_dfe_nao_consulta_antes_do_intervalo_minimo(client):
    from datetime import datetime, timedelta
    from app.modules.fiscal import dfe_rotina
    with SessionLocal() as db:
        r1 = dfe_rotina.rodar(db, datetime.now() + timedelta(hours=3))
        db.commit()
        assert r1["consultadas"] >= 1
        r2 = dfe_rotina.rodar(db, datetime.now() + timedelta(minutes=10))
        assert r2["consultadas"] == 0 and r2["puladas_intervalo"] >= 1
        r3 = dfe_rotina.rodar(db, datetime.now() + timedelta(hours=2))
        assert r3["consultadas"] >= 1
