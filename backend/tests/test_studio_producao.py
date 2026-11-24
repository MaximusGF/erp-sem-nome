"""claude-2 — Studio: render de versão congelada (T25), privacidade dos renders e da engenharia (T28), lista de peças
com a fórmula do aditivo (W = 1200, t = 18 → 1164), ferragens, plano de corte e decoração fora da lista de corte (T33)."""
import uuid

S = "/api/studio"
SENHA = "Zx9@klmn7"


def _cmd(client, rev, versao, tipo, dados, h=None):
    return client.post(f"{S}/revisoes/{rev}/comandos", headers=h or {},
                       json={"comando_id": uuid.uuid4().hex, "tipo": tipo, "dados": dados, "versao_base": versao})


def _base(client):
    p = client.post(f"{S}/projetos", json={"nome": "Cozinha planejada", "cliente_provisorio": "Cliente"}).json()
    rev = p["revisao_atual"]["id"]
    pav = next(n for n in client.get(f"{S}/revisoes/{rev}/cena").json()["nos"] if n["tipo"] == "PAVIMENTO")["chave"]
    sala = _cmd(client, rev, 1, "no.criar", {"tipo": "AMBIENTE", "pai": pav, "nome": "Cozinha",
                                             "propriedades": {"contorno_mm": [[0, 0], [6000, 0], [6000, 4000], [0, 4000]]}}).json()["chave"]
    return p, rev, sala


def test_engenharia_lista_de_corte_ferragens_plano_e_decoracao(client):
    p, rev, sala = _base(client)
    v = 2
    arm = _cmd(client, rev, v, "no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Armário", "modelo": "generico:ARMARIO",
                                            "posicao_mm": [700, 3700, 0], "dimensoes_mm": [1200, 550, 2100]}).json()["chave"]
    bal = _cmd(client, rev, v + 1, "no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Balcão", "modelo": "generico:BALCAO",
                                                "posicao_mm": [3000, 300, 0]}).json()["chave"]
    _cmd(client, rev, v + 2, "no.material", {"chave": bal, "slot": "laca", "material": {"cor": "#9BA592"}})
    _cmd(client, rev, v + 3, "no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Sofá", "modelo": "generico:SOFA", "posicao_mm": [3000, 2500, 0]})
    sk = next(n for n in client.get(f"{S}/revisoes/{rev}/cena").json()["nos"] if n["chave"] == arm)["definicao"]["sockets"]["prateleira-2"]
    r = _cmd(client, rev, v + 4, "no.criar", {"tipo": "OBJETO", "pai": arm, "nome": "Garrafa", "modelo": "generico:GARRAFA", "socket": "prateleira-2",
                                              "posicao_mm": [0, (sk["y"][0] + sk["y"][1]) / 2, 0]})
    assert r.status_code == 200, r.text
    e = client.get(f"{S}/revisoes/{rev}/engenharia").json()
    a = next(m for m in e["moveis"] if m["chave"] == arm)
    base = next(x for x in a["pecas"] if x["peca"] == "Base e tampo")
    assert base["comprimento"] == 1164 and base["qtd"] == 2 and base["espessura"] == 18  # fórmula do aditivo
    assert next(x for x in a["pecas"] if x["peca"] == "Porta")["qtd"] == 2
    assert {"item": "Dobradiça de caneco 35 mm", "qtd": 8} in a["ferragens"]  # 2 portas de 2016 mm × 4
    b = next(m for m in e["moveis"] if m["chave"] == bal)
    assert any(x["peca"].startswith("Frente da gaveta") for x in b["pecas"]) and b["pedra"][0]["comprimento"] == 820
    assert any("Corrediça telescópica 450 mm" in f["item"] for f in b["ferragens"])
    assert any("#9BA592" in x["material"] for x in b["pecas"])
    # T33: decoração e utensílios só na lista de compra, nunca na lista de corte
    deco = {d["item"]: d for d in e["decoracao"]}
    assert deco["Garrafa"]["onde"] == ["Armário"] and "Sofá" in deco
    assert not any("Garrafa" in x["peca"] or "Sofá" in x["peca"] for m in e["moveis"] for x in m["pecas"])
    # plano de corte: toda peça de chapa colocada, sem sair da chapa, sem sobreposição
    total = sum(x["qtd"] for m in e["moveis"] for x in m["pecas"])
    colocadas = [pc for ch in e["chapas"] if "pecas" in ch for pc in ch["pecas"]]
    assert len(colocadas) == total and not any("erro" in ch for ch in e["chapas"])
    for ch in e["chapas"]:
        for pc in ch["pecas"]:
            assert pc["x"] + pc["w"] <= ch["largura"] and pc["y"] + pc["h"] <= ch["altura"]
        for i, p1 in enumerate(ch["pecas"]):
            for p2 in ch["pecas"][i + 1:]:
                assert p1["x"] + p1["w"] <= p2["x"] or p2["x"] + p2["w"] <= p1["x"] or p1["y"] + p1["h"] <= p2["y"] or p2["y"] + p2["h"] <= p1["y"]
        assert 0 < ch["aproveitamento"] <= 100
    csv = client.get(f"{S}/revisoes/{rev}/engenharia.csv")
    assert csv.status_code == 200 and "Base e tampo" in csv.content.decode("utf-8-sig") and "Garrafa" not in csv.content.decode("utf-8-sig")


def test_render_congelado_e_privado(client, tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_ARQUIVOS_DIR", str(tmp_path))
    p, rev, sala = _base(client)
    sofa = _cmd(client, rev, 2, "no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Sofá", "modelo": "generico:SOFA", "posicao_mm": [3000, 2000, 0]}).json()["chave"]
    r = client.post(f"{S}/revisoes/{rev}/renders", json={"nome": "Vista da sala", "largura": 1920, "altura": 1080,
                                                         "camera": {"posicao": [6, 5, 7], "alvo": [3, 0, -2]}})
    assert r.status_code == 201, r.text
    job = r.json()
    # T25: editar depois do pedido não muda o que vai ser renderizado
    _cmd(client, rev, 3, "no.transformar", {"chave": sofa, "posicao_mm": [1000, 1000, 0]})
    congelado = client.get(f"{S}/renders/{job['id']}").json()
    assert next(n for n in congelado["cena"] if n["chave"] == sofa)["posicao_mm"] == [3000, 2000, 0] and congelado["versao_cena"] == 3
    jpg = b"\xff\xd8\xff\xe0" + b"0" * 2000
    assert client.post(f"{S}/renders/{job['id']}/resultado", files={"imagem": ("r.jpg", b"GIF89a", "image/gif")}).status_code == 422
    fim = client.post(f"{S}/renders/{job['id']}/resultado", files={"imagem": ("r.jpg", jpg, "image/jpeg")}).json()
    assert fim["status"] == "CONCLUIDO" and fim["arquivo_id"]
    arquivos = client.get(f"{S}/projetos/{p['id']}").json()["arquivos"]
    assert any(a["finalidade"] == "RENDER" and a["nome"].startswith("Vista da sala") for a in arquivos)
    assert client.post(f"{S}/renders/{job['id']}/resultado", files={"imagem": ("r.jpg", jpg, "image/jpeg")}).status_code == 422
    assert [x["status"] for x in client.get(f"{S}/projetos/{p['id']}/renders").json()] == ["CONCLUIDO"]
    # T28: outra pessoa sem acesso ao projeto não vê render, cena congelada nem a engenharia
    col = client.get("/api/auth/me").json()["coligada"]["id"]
    perfil = client.post("/api/perfis", json={"sistema": "STUDIO", "codigo": "PROJ_REN", "nome": "Projetista render",
                                              "permissoes": [{"recurso": "STU_PROJETOS", "acoes": ["consultar", "incluir"]},
                                                             {"recurso": "STU_ARQUIVOS", "acoes": ["consultar", "incluir"]}]}).json()
    u = client.post("/api/usuarios", json={"nome": "intruso", "email": "intruso.render@erp.local", "senha": SENHA, "admin": False, "trocar_senha": False}).json()
    client.put(f"/api/usuarios/{u['id']}/acessos", json={"acessos": [{"coligada_id": col, "sistema": "STUDIO", "perfil_id": perfil["id"]}]})
    h = {"Authorization": "Bearer " + client.post("/api/auth/login", data={"username": "intruso.render@erp.local", "password": SENHA}).json()["access_token"]}
    assert client.get(f"{S}/renders/{job['id']}", headers=h).status_code == 404
    assert client.get(f"{S}/projetos/{p['id']}/renders", headers=h).status_code == 404
    assert client.get(f"{S}/revisoes/{rev}/engenharia", headers=h).status_code == 404
    assert client.post(f"{S}/revisoes/{rev}/renders", headers=h, json={"camera": {"posicao": [1, 1, 1], "alvo": [0, 0, 0]}}).status_code == 404
