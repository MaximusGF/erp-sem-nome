"""claude-2 — Ambientes 3D (fase de testes): exemplo fictício, calibração por medidas de trena, conferências de
posicionamento e orçamento preliminar."""
import pytest

from app.modules.ambientes3d import geometria as g

A = "/api/ambientes3d"


def test_calibracao_ajusta_as_paredes_sem_esticar_portas_e_janelas():
    p = {"vertices": [[0, 0], [4.82, 0], [4.82, 3.92], [0, 3.92]], "aberturas": [
        {"id": "p", "tipo": "PORTA", "parede": 0, "inicio": 0.40, "largura": 0.88, "altura": 2.1, "peitoril": 0}]}
    nova, rel = g.calibrar(p, {0: 4.80, 1: 4.00})  # só duas medidas: as opostas acompanham (cantos em esquadro)
    assert [round(c, 3) for c in g.comprimentos(nova["vertices"])] == [4.8, 4.0, 4.8, 4.0]
    assert nova["aberturas"][0]["largura"] == 0.88  # a porta não "estica" com a parede
    assert abs(nova["aberturas"][0]["inicio"] - 0.40 * 4.80 / 4.82) < 1e-3
    assert not g.alertas_calibracao(rel)
    # medidas que não fecham: a diferença é repartida e avisada
    _n, rel2 = g.calibrar(p, {0: 4.80, 1: 4.00, 2: 4.70, 3: 4.00})
    assert any("não fecham" in a for a in g.alertas_calibracao(rel2))
    # medida muito diferente da detectada: provavelmente anotada na parede errada
    _n, rel3 = g.calibrar(p, {1: 4.80})
    assert any("confira se a medida é desta parede" in a for a in g.alertas_calibracao(rel3))


def test_conferencias_de_posicionamento():
    planta = {"vertices": [[0, 0], [4.8, 0], [4.8, 4.0], [0, 4.0]], "aberturas": [
        {"id": "p", "tipo": "PORTA", "parede": 0, "inicio": 0.3, "largura": 0.9, "altura": 2.1, "peitoril": 0},
        {"id": "j", "tipo": "JANELA", "parede": 2, "inicio": 1.5, "largura": 1.5, "altura": 1.2, "peitoril": 1.0}]}
    base = {"rotacao": 0, "forma": "CAIXA"}
    itens = [
        dict(base, id=1, nome="Estante encostada", x=4.6, y=2.0, rotacao=90, largura=1.8, profundidade=0.4, altura=2.0),
        dict(base, id=2, nome="Mesa atravessando", x=4.7, y=1.0, largura=1.0, profundidade=0.6, altura=0.75),
        dict(base, id=3, nome="Aparador na porta", x=0.75, y=0.3, largura=1.0, profundidade=0.4, altura=0.8),
        dict(base, id=4, nome="Armário na janela", x=2.55, y=3.8, largura=1.0, profundidade=0.4, altura=2.0),
        dict(base, id=5, nome="Sofá baixo na janela", x=1.0, y=3.5, largura=1.0, profundidade=0.4, altura=0.8),
        dict(base, id=6, nome="Tapete", x=2.4, y=2.0, largura=2.0, profundidade=1.5, altura=0.01, forma="TAPETE"),
        dict(base, id=7, nome="Mesa de centro", x=2.4, y=2.0, largura=1.0, profundidade=0.6, altura=0.4),
    ]
    tipos = {(a["tipo"], tuple(a["itens"])) for a in g.conferir(planta, itens)}
    assert ("FORA", (2,)) in tipos and ("FORA", (1,)) not in tipos  # encostar pode, atravessar não
    assert ("PORTA", (3,)) in tipos
    assert ("JANELA", (4,)) in tipos and ("JANELA", (5,)) not in tipos  # abaixo do peitoril não encobre
    assert not any(t == "SOBREPOSTO" and 6 in i for t, i in tipos)  # tapete fica embaixo da mesa


def test_exemplo_ficticio_calibracao_e_orcamento(client):
    r = client.post(f"{A}/exemplo")
    assert r.status_code == 201, r.text
    amb = r.json()
    assert amb["ficticio"] and amb["nivel_medida"] == "VISUAL" and len(amb["itens"]) == 6
    assert [p["comprimento"] for p in amb["paredes"]] == [4.82, 3.92, 4.82, 3.92]
    assert amb["alertas"] == []
    assert len(client.get(f"{A}/produtos").json()) >= 8
    # prévia não grava; aplicar grava nova versão e sobe o nível para CALIBRADO
    corpo = {"paredes": {"0": 4.80, "1": 4.00, "2": 4.80, "3": 4.00}, "pe_direito": 2.80,
             "aberturas": {"porta-1": {"largura": 0.90}, "janela-1": {"largura": 1.50, "peitoril": 1.05}}}
    previa = client.post(f"{A}/{amb['id']}/calibrar", json=corpo).json()
    assert previa["nivel_resultante"] == "CALIBRADO" and not previa["alertas"]
    assert client.get(f"{A}/{amb['id']}").json()["versao"] == 1
    feito = client.post(f"{A}/{amb['id']}/calibrar", json={**corpo, "aplicar": True}).json()["ambiente"]
    assert feito["nivel_medida"] == "CALIBRADO" and feito["versao"] == 2
    assert [p["comprimento"] for p in feito["paredes"]] == [4.8, 4.0, 4.8, 4.0]
    assert feito["planta"]["pe_direito"] == 2.8
    porta = next(a for a in feito["planta"]["aberturas"] if a["id"] == "porta-1")
    assert porta["largura"] == 0.9
    # medidas que não fecham não são aplicadas com os cantos em esquadro
    ruim = client.post(f"{A}/{amb['id']}/calibrar", json={"paredes": {"0": 4.80, "2": 4.60}, "aplicar": True})
    assert ruim.status_code == 422 and "não fecham" in ruim.text
    # mover um móvel para cima da porta gera alerta; orçamento preliminar soma os itens
    sofa = next(i for i in feito["itens"] if i["codigo"] == "AMB-SOFA-3L")
    mov = client.put(f"{A}/{amb['id']}/itens/{sofa['id']}", json={
        "produto_id": sofa["produto_id"], "x": 0.75, "y": 0.5, "rotacao": 0, "acabamento": "Linho cru"}).json()
    assert any(a["tipo"] == "PORTA" for a in mov["alertas"])
    orc = client.get(f"{A}/{amb['id']}/orcamento").json()
    assert orc["preliminar"] and orc["total"] == 12900 + 4800 + 3600 + 9800 + 6900 + 2400
    # mexer na planta à mão tira a calibração
    planta = feito["planta"]
    r = client.put(f"{A}/{amb['id']}/planta", json={"planta": planta, "motivo": "ajuste manual"}).json()
    assert r["nivel_medida"] == "VISUAL" and r["versao"] == 3
    assert [v["versao"] for v in client.get(f"{A}/{amb['id']}/versoes").json()] == [3, 2, 1]


def test_planta_invalida_e_permissao(client):
    from test_folha_apoio import usuario
    amb = client.post(A, json={"nome": "Cozinha teste", "tipo": "COZINHA"}).json()
    cruzada = {"vertices": [[0, 0], [4, 4], [4, 0], [0, 4]], "pe_direito": 2.7, "aberturas": []}
    r = client.put(f"{A}/{amb['id']}/planta", json={"planta": cruzada, "motivo": "teste"})
    assert r.status_code == 422 and "se cruzam" in r.text
    _u, h = usuario(client, "AMBSEM", {"RH_PORTAL": ["consultar"]})
    assert client.get(A, headers=h).status_code == 403


def test_exemplo_recusado_em_producao(client, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(type(settings), "producao", property(lambda self: True))
    r = client.post(f"{A}/exemplo")
    assert r.status_code == 422 and "ambiente de testes" in r.text


def _ply(n=3) -> bytes:
    import struct
    campos = ["x", "y", "z", "nx", "ny", "nz", "f_dc_0", "f_dc_1", "f_dc_2", "opacity", "scale_0", "scale_1", "scale_2",
              "rot_0", "rot_1", "rot_2", "rot_3"]
    cab = "ply\nformat binary_little_endian 1.0\nelement vertex %d\n" % n + "".join(f"property float {c}\n" for c in campos) + "end_header\n"
    return cab.encode() + struct.pack("<%df" % (n * len(campos)), *([0.5] * n * len(campos)))


def test_captura_fotorrealista_envio_download_e_alinhamento(client, tmp_path, monkeypatch):
    monkeypatch.setenv("AMBIENTES3D_DIR", str(tmp_path))
    amb = client.post(f"{A}/exemplo").json()
    assert amb["captura"] is None
    ruim = client.post(f"{A}/{amb['id']}/captura", files={"arquivo": ("x.ply", b"qualquer coisa", "application/octet-stream")})
    assert ruim.status_code == 422 and "Gaussian Splatting" in ruim.text
    r = client.post(f"{A}/{amb['id']}/captura", data={"origem": "Colab T4 · COLMAP + gsplat", "relatorio": '{"registradas": 150}'},
                    files={"arquivo": ("ambiente.ply", _ply(), "application/octet-stream")})
    assert r.status_code == 201, r.text
    cap = r.json()["captura"]
    assert cap["relatorio"]["registradas"] == 150 and cap["alinhamento"]["rotacao"] == [180.0, 0.0, 0.0]
    baixado = client.get(f"{A}/{amb['id']}/captura.ply")
    assert baixado.status_code == 200 and baixado.content == _ply()
    assert len(list(tmp_path.iterdir())) == 1  # o arquivo fica no disco, não no banco
    al = client.put(f"{A}/{amb['id']}/captura/alinhamento", json={"escala": 1.37, "rotacao": [180, 12, 0], "posicao": [0.1, 0, 2]})
    assert al.json()["captura"]["alinhamento"]["escala"] == 1.37
    # uma nova captura substitui a anterior
    client.post(f"{A}/{amb['id']}/captura", files={"arquivo": ("b.ply", _ply(5), "application/octet-stream")})
    assert client.get(f"{A}/{amb['id']}").json()["captura"]["alinhamento"]["escala"] == 1.0


def _spz(n: int = 2, versao: int = 3) -> bytes:
    import gzip
    import struct
    rot = 4 if versao == 3 else 3
    corpo = struct.pack("<IIIBBBB", 0x5053474E, versao, n, 0, 12, 0, 0) + bytes(n * (9 + 1 + 3 + 3 + rot))
    return gzip.compress(corpo)


def test_captura_spz_compactada(client, tmp_path, monkeypatch):
    """O .spz (gzip + cabeçalho NGSP v2/v3) é aceito, guardado com a extensão certa e devolvido igual."""
    import gzip
    monkeypatch.setenv("AMBIENTES3D_DIR", str(tmp_path))
    amb = client.post(f"{A}/exemplo").json()
    falso = gzip.compress(b"NAO E SPZ" + bytes(40))
    assert client.post(f"{A}/{amb['id']}/captura", files={"arquivo": ("x.spz", falso, "application/octet-stream")}).status_code == 422
    v4 = client.post(f"{A}/{amb['id']}/captura", files={"arquivo": ("x.spz", _spz(versao=4), "application/octet-stream")})
    assert v4.status_code == 422  # a versão 4 (zstd) ainda não é aceita
    r = client.post(f"{A}/{amb['id']}/captura", files={"arquivo": ("sala.spz", _spz(), "application/octet-stream")})
    assert r.status_code == 201, r.text
    assert r.json()["captura"]["formato"] == "spz"
    assert [p.suffix for p in tmp_path.iterdir()] == [".spz"]
    baixado = client.get(f"{A}/{amb['id']}/captura/arquivo")
    assert baixado.status_code == 200 and baixado.content == _spz()
    assert 'filename="ambiente-' in baixado.headers["content-disposition"] and ".spz" in baixado.headers["content-disposition"]
    # o .ply continua aceito e passa a ser a captura ativa
    client.post(f"{A}/{amb['id']}/captura", files={"arquivo": ("b.ply", _ply(), "application/octet-stream")})
    assert client.get(f"{A}/{amb['id']}").json()["captura"]["formato"] == "ply"


def _glb(malhas: bool = True) -> bytes:
    import json as _j
    import struct
    cena = _j.dumps({"asset": {"version": "2.0"}, "meshes": [{"primitives": []}] if malhas else []}).encode()
    cena += b" " * (-len(cena) % 4)
    corpo = struct.pack("<II", len(cena), 0x4E4F534A) + cena
    return b"glTF" + struct.pack("<II", 2, 12 + len(corpo)) + corpo


def test_modelo_3d_do_produto(client, tmp_path, monkeypatch):
    """O produto recebe um .glb conferido (glTF 2.0 íntegro, com malha); o ambiente passa a apontar o modelo."""
    monkeypatch.setenv("AMBIENTES3D_DIR", str(tmp_path))
    amb = client.post(f"{A}/exemplo").json()
    pid = amb["itens"][0]["produto_id"]
    assert amb["itens"][0]["modelo"] is None
    envia = lambda dados, nome="m.glb": client.post(f"{A}/produtos/{pid}/modelo", files={"arquivo": (nome, dados, "model/gltf-binary")})
    assert "não é um modelo" in envia(b"OBJ qualquer").text
    assert "incompleto" in envia(_glb()[:-4]).text
    assert "sem nenhuma malha" in envia(_glb(malhas=False)).text
    assert client.post(f"{A}/produtos/999999/modelo", files={"arquivo": ("m.glb", _glb(), "model/gltf-binary")}).status_code == 422
    r = envia(_glb())
    assert r.status_code == 200, r.text
    primeiro = r.json()["modelo"]
    cat = {p["produto_id"]: p for p in client.get(f"{A}/produtos").json()}
    assert cat[pid]["modelo"] == primeiro and cat[pid]["modelo_origem"] == "Envio manual"
    item = next(i for i in client.get(f"{A}/{amb['id']}").json()["itens"] if i["produto_id"] == pid)
    assert item["modelo"] == primeiro
    baixado = client.get(f"{A}/produtos/{pid}/modelo.glb")
    assert baixado.status_code == 200 and baixado.content == _glb()
    # trocar o modelo apaga o arquivo anterior; remover volta ao desenho pela forma
    envia(_glb())
    assert len(list((tmp_path / "modelos").iterdir())) == 1
    client.delete(f"{A}/produtos/{pid}/modelo")
    assert client.get(f"{A}/produtos/{pid}/modelo.glb").status_code == 404
    assert not list((tmp_path / "modelos").iterdir())
