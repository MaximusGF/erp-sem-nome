"""Paginação no servidor: teto por página, total em X-Total-Count e resposta ainda como lista simples."""
from app.paginacao import LIMITE_MAXIMO, LIMITE_PADRAO


def _criar_regioes(client, n):
    for i in range(n):
        assert client.post("/api/cadastros/regioes", json={"codigo": f"PG{i:03d}", "descricao": f"Página {i:03d}"}
                           ).status_code == 201


def test_crud_generico_pagina_e_informa_o_total(client):
    _criar_regioes(client, 12)
    r = client.get("/api/cadastros/regioes", params={"q": "Página", "limite": 5})
    assert r.status_code == 200 and isinstance(r.json(), list)
    assert len(r.json()) == 5 and r.headers["X-Total-Count"] == "12"
    segunda = client.get("/api/cadastros/regioes", params={"q": "Página", "limite": 5, "pagina": 2}).json()
    terceira = client.get("/api/cadastros/regioes", params={"q": "Página", "limite": 5, "offset": 10}).json()
    assert [x["codigo"] for x in segunda] == [f"PG{i:03d}" for i in range(5, 10)]
    assert [x["codigo"] for x in terceira] == ["PG010", "PG011"]


def test_teto_do_limite(client):
    r = client.get("/api/cadastros/parceiros", params={"limite": LIMITE_MAXIMO + 1})
    assert r.status_code == 422
    r = client.get("/api/cadastros/parceiros", params={"limit": 50000})  # nome antigo: cortado no máximo
    assert r.status_code == 200 and r.headers["X-Limite"] == str(LIMITE_MAXIMO)
    r = client.get("/api/cadastros/produtos")
    assert r.headers["X-Limite"] == str(LIMITE_PADRAO) and int(r.headers["X-Total-Count"]) >= len(r.json())


def test_listas_grandes_paginadas(client):
    for rota in ("/api/movimentos", "/api/financeiro/titulos", "/api/financeiro/baixas", "/api/contabil/lancamentos",
                 "/api/estoque/saldos", "/api/seguranca/auditoria", "/api/seguranca/alteracoes",
                 "/api/servicos/chamados", "/api/crm/leads", "/api/crm/oportunidades", "/api/documentos",
                 "/api/importacao/jobs", "/api/bancario/extratos", "/api/financeiro/movimentos"):
        r = client.get(rota, params={"limite": 1})
        assert r.status_code == 200, (rota, r.text)
        assert isinstance(r.json(), list) and len(r.json()) <= 1, rota
        assert "X-Total-Count" in r.headers, rota
    total = int(client.get("/api/seguranca/alteracoes", params={"limite": 1}).headers["X-Total-Count"])
    assert total > 1  # a carga de demonstração gera alterações; só uma veio na página
    r = client.get("/api/workflow/notificacoes", params={"limite": 1})
    assert r.status_code == 200 and "X-Total-Count" in r.headers and len(r.json()["itens"]) <= 1
