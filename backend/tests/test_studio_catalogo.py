"""claude-2 — Studio: catálogo 3D versionado (etapa 4 do aditivo): genéricos semeados, importação de .glb com prévia
de medidas e unidade (T26, T27), licença obrigatória para publicar (T34), versão publicada imutável e projeto que
guarda a versão exata até migrar por decisão explícita (T32)."""
import json
import struct
import uuid

S = "/api/studio"


def _glb(maximo=(90, 80, 60), nos=1, extra_json=None) -> bytes:
    """.glb mínimo: um triângulo com caixa (0,0,0)–maximo; `nos` nós com a mesma malha."""
    binario = struct.pack("<9f", 0, 0, 0, maximo[0], 0, 0, 0, maximo[1], maximo[2])
    g = {"asset": {"version": "2.0"}, "buffers": [{"byteLength": len(binario)}],
         "bufferViews": [{"buffer": 0, "byteLength": len(binario)}],
         "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3", "min": [0, 0, 0], "max": list(maximo)}],
         "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
         "nodes": [{"mesh": 0, "name": f"peca-{i}", "translation": [0, 0, 0]} for i in range(nos)],
         "scenes": [{"nodes": list(range(nos))}], "scene": 0, **(extra_json or {})}
    js = json.dumps(g).encode()
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(binario)
    return b"glTF" + struct.pack("<II", 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(binario), 0x004E4942) + binario


def _importar(client, dados, nome="Poltrona do fornecedor", **form):
    return client.post(f"{S}/catalogo/importar", data={"nome": nome, "categoria": "Sala/Estofados", **form},
                       files={"arquivo": ("poltrona.glb", dados, "model/gltf-binary")})


def test_catalogo_generico_importacao_licenca_e_versao_exata(client, tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_ARQUIVOS_DIR", str(tmp_path))
    cat = client.get(f"{S}/catalogo").json()
    por_nome = {x["nome"]: x for x in cat}
    assert por_nome["Geladeira"]["publicada"]["nivel"] == "ARTICULADO"
    assert por_nome["Balcão de cozinha com gavetas"]["publicada"]["nivel"] == "FABRICACAO_VALIDADA"
    assert por_nome["Caixa"]["publicada"]["licenca"]["nome"].startswith("Própria")
    assert len(client.get(f"{S}/catalogo").json()) == len(cat)  # semear é idempotente
    # T27: medidas lidas do arquivo e unidade sugerida (90 de largura → centímetros); confirmar outra unidade recalcula
    it = _importar(client, _glb()).json()
    v = it["versoes"][0]
    assert v["status"] == "RASCUNHO" and v["unidade_origem"] == "cm" and v["dimensoes_mm"] == [900.0, 600.0, 800.0]
    assert v["relatorio"]["previa_mm"]["m"] == [90000.0, 60000.0, 80000.0]
    assert v["nivel"] == "ESTATICO" and v["relatorio"]["monobloco"]  # T26: uma peça só = estático
    it = client.put(f"{S}/catalogo/versoes/{v['id']}", json={"unidade_origem": "mm"}).json()
    assert it["versoes"][0]["dimensoes_mm"] == [90.0, 60.0, 80.0]
    client.put(f"{S}/catalogo/versoes/{v['id']}", json={"unidade_origem": "cm"})
    assert _importar(client, _glb(nos=3)).json()["versoes"][0]["nivel"] == "CONFIGURAVEL"
    # arquivos recusados: não é glb; aponta para fora (link remoto)
    assert _importar(client, b"isto nao e um glb").status_code == 422
    externo = _glb(extra_json={"images": [{"uri": "https://exemplo.com/textura.png"}]})
    assert "externos" in _importar(client, externo).json()["detail"]
    # T34: sem licença não publica; licença sem uso comercial também não; importado precisa de fonte ou autor
    pub = client.post(f"{S}/catalogo/versoes/{v['id']}/publicar")
    assert pub.status_code == 422 and "licença" in pub.json()["detail"]
    nc = client.post(f"{S}/licencas", json={"nome": "CC BY-NC 4.0", "uso_comercial": False, "atribuicao_obrigatoria": True}).json()
    client.put(f"{S}/catalogo/versoes/{v['id']}", json={"licenca_id": nc["id"]})
    assert "uso comercial" in client.post(f"{S}/catalogo/versoes/{v['id']}/publicar").json()["detail"]
    cc0 = client.post(f"{S}/licencas", json={"nome": "CC0 1.0", "uso_comercial": True, "redistribuicao": True, "url": "https://creativecommons.org/publicdomain/zero/1.0/"}).json()
    client.put(f"{S}/catalogo/versoes/{v['id']}", json={"licenca_id": cc0["id"]})
    assert "fonte" in client.post(f"{S}/catalogo/versoes/{v['id']}/publicar").json()["detail"]
    client.put(f"{S}/catalogo/versoes/{v['id']}", json={"fonte_url": "https://fornecedor.exemplo/poltrona", "autor": "Fornecedor"})
    it = client.post(f"{S}/catalogo/versoes/{v['id']}/publicar").json()
    assert it["publicada"]["versao"] == 1
    assert client.put(f"{S}/catalogo/versoes/{v['id']}", json={"autor": "outro"}).status_code == 422  # publicada não se altera
    assert client.get(f"{S}/catalogo/versoes/{v['id']}/arquivo").content[:4] == b"glTF"
    # miniatura (PNG) gerada pela tela
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 64
    client.post(f"{S}/catalogo/versoes/{v['id']}/miniatura", files={"imagem": ("m.png", png, "image/png")})
    assert client.get(f"{S}/catalogo/versoes/{v['id']}/miniatura").content == png
    # T32: o projeto guarda a versão exata; nova versão publicada não muda o projeto até migrar
    p = client.post(f"{S}/projetos", json={"nome": "Sala com poltrona", "cliente_provisorio": "Cliente"}).json()
    rev = p["revisao_atual"]["id"]
    cena = client.get(f"{S}/revisoes/{rev}/cena").json()
    pav = next(n for n in cena["nos"] if n["tipo"] == "PAVIMENTO")["chave"]

    def cmd(versao, tipo, dados):
        return client.post(f"{S}/revisoes/{rev}/comandos", json={"comando_id": uuid.uuid4().hex, "tipo": tipo, "dados": dados, "versao_base": versao})
    sala = cmd(1, "no.criar", {"tipo": "AMBIENTE", "pai": pav, "nome": "Sala", "propriedades": {"contorno_mm": [[0, 0], [5000, 0], [5000, 4000], [0, 4000]]}}).json()["chave"]
    ref1 = it["publicada"]["modelo_ref"]
    pol = cmd(2, "no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Poltrona", "modelo": ref1, "posicao_mm": [2000, 2000, 0]}).json()["chave"]
    no = next(n for n in client.get(f"{S}/revisoes/{rev}/cena").json()["nos"] if n["chave"] == pol)
    assert no["dimensoes_mm"] == [900.0, 600.0, 800.0] and no["definicao"]["modelo_base"] == "arquivo"
    assert no["definicao"]["comportamentos"] == ["ESTATICO"] and not no["definicao"]["juntas"]
    it2 = client.post(f"{S}/catalogo/{it['id']}/nova-versao").json()
    v2 = next(x for x in it2["versoes"] if x["status"] == "RASCUNHO")
    client.put(f"{S}/catalogo/versoes/{v2['id']}", json={"dimensoes_mm": [950, 650, 820]})
    assert cmd(3, "no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "X", "modelo": v2["modelo_ref"]}).status_code == 422  # rascunho não entra
    client.post(f"{S}/catalogo/versoes/{v2['id']}/publicar")
    no = next(n for n in client.get(f"{S}/revisoes/{rev}/cena").json()["nos"] if n["chave"] == pol)
    assert no["modelo"] == ref1 and no["dimensoes_mm"] == [900.0, 600.0, 800.0]  # continua na versão 1
    r = cmd(3, "no.substituir_modelo", {"chave": pol, "modelo": v2["modelo_ref"]})
    assert r.status_code == 200, r.text
    no = next(n for n in client.get(f"{S}/revisoes/{rev}/cena").json()["nos"] if n["chave"] == pol)
    assert no["modelo"] == v2["modelo_ref"] and no["dimensoes_mm"] == [950.0, 650.0, 820.0]
    # genérico do catálogo traz o comportamento do modelo de base
    gel = next(x for x in client.get(f"{S}/catalogo?busca=Geladeira").json() if x["nome"] == "Geladeira")
    g = cmd(4, "no.criar", {"tipo": "OBJETO", "pai": sala, "nome": "Geladeira", "modelo": gel["publicada"]["modelo_ref"], "posicao_mm": [500, 3500, 0]}).json()["chave"]
    no = next(n for n in client.get(f"{S}/revisoes/{rev}/cena").json()["nos"] if n["chave"] == g)
    assert "porta-geladeira" in no["definicao"]["juntas"]
