"""Domínio 10 — Fiscal (v5 IJPN-10-03, 10-05 e 10-07): versões das regras, entrega com recibo e NF-e rejeitada
sem retransmissão em laço."""
from datetime import date

from app.database import SessionLocal

HOJE = date.today()


def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho, status=422):
    assert r.status_code == status, r.text
    assert trecho.lower() in str(r.json()["detail"]).lower(), r.json()["detail"]


def test_alterar_regra_guarda_a_versao_anterior(client):
    base = {"descricao": "Venda interna padrão", "operacao": "SAIDA", "cfop_interno": "5102", "cfop_interestadual": "6102", "cst_icms": "00",
            "aliq_icms": 20, "prioridade": 1}
    r = _ok(client.post("/api/fiscal/regras", json=base), 201)
    _ok(client.put(f"/api/fiscal/regras/{r['id']}", json={**base, "aliq_icms": 19}))
    v = _ok(client.get(f"/api/fiscal/regras/{r['id']}/versoes"))
    assert len(v) == 1 and v[0]["valores"]["aliq_icms"].startswith("20")


def test_obrigacao_so_entregue_com_recibo(client):
    o = _ok(client.post("/api/fiscal/obrigacoes-acessorias", json={"codigo": "DCTF", "descricao": "DCTFWeb", "periodicidade": "MENSAL",
                                                                   "dia_vencimento": 15}), 201)
    comp = f"{HOJE.year}-{HOJE.month:02d}"
    _erro(client.post(f"/api/fiscal/obrigacoes-acessorias/{o['id']}/entregas", json={"competencia": comp, "entregue_em": str(HOJE)}), "recibo")
    _ok(client.post(f"/api/fiscal/obrigacoes-acessorias/{o['id']}/entregas", json={"competencia": comp, "entregue_em": str(HOJE), "recibo": "DCTF2026X01"}))


def test_nfe_rejeitada_nao_retransmite_sem_corrigir(client):
    from app.modules.fiscal.dominio10 import registrar_rejeicao
    from app.modules.movimentos.models import Movimento
    from tests.test_nfe import _emitir_nf, _subir_certificado
    _subir_certificado(client)
    nf = _emitir_nf(client)
    with SessionLocal() as db:
        m = db.get(Movimento, nf["id"])
        m.status_nfe = "REJEITADA"
        registrar_rejeicao(db, m, "539", "Duplicidade de NF-e com diferença na chave de acesso")
        db.commit()
    _erro(client.post(f"/api/fiscal/nfe/{nf['id']}/transmitir"), "corrija a causa")
    painel = _ok(client.get("/api/fiscal/rejeicoes"))
    assert painel[0]["cstat"] == "539" and painel[0]["xml_mudou"] is False
    with SessionLocal() as db:  # correção da causa: o XML regerado muda
        m = db.get(Movimento, nf["id"])
        m.xml_nfe = m.xml_nfe.replace("</infNFe>", "</infNFe>\n")
        db.commit()
    r = client.post(f"/api/fiscal/nfe/{nf['id']}/transmitir")
    assert r.status_code == 200 or "corrija a causa" not in r.text, r.text
