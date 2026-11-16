"""V10 pacote A — AUT-022 e V10-EST-02: classe de armazenagem, rota e leitura de endereço."""
from tests.test_estoque_wms import _endereco, _entrar, _erro, _local, _ok, _produto


def _cfg(client, eid, classes, seq=None):
    return _ok(client.put(f"/api/estoque/enderecos/{eid}/armazenagem", json={"classes_permitidas": classes, "sequencia_rota": seq}))


def test_classe_fragil_nao_e_sugerida_em_endereco_sem_a_classe(client):
    produto, local = _produto(client, "1002"), _local(client)
    quimico = _endereco(client, local, "Q", posicao="01")
    fragil = _endereco(client, local, "Q", posicao="02")
    _ok(client.put(f"/api/estoque/produtos/{produto}/classe-armazenagem", json={"classe": "fragil"}))
    _cfg(client, quimico["id"], ["QUIMICO"], 1)
    _cfg(client, fragil["id"], ["FRAGIL"], 2)
    sug = _ok(client.get(f"/api/estoque/enderecos/sugestao?local_id={local}&produto_id={produto}&quantidade=1"))
    assert sug["endereco_id"] == fragil["id"]
    e = _erro(client.post("/api/estoque/enderecos/confirmar-leitura", json={
        "local_id": local, "produto_id": produto, "quantidade": 1, "codigo_lido": quimico["codigo"],
        "motivo": "pateleira cheia"}), "só aceita classe")
    assert "QUIMICO" in e


def test_leitura_diferente_do_sugerido_exige_motivo_e_codigo_desconhecido_recusa(client):
    produto, local = _produto(client, "1002"), _local(client)
    a = _endereco(client, local, "R", posicao="01")
    b = _endereco(client, local, "R", posicao="02")
    _cfg(client, a["id"], [], 1)
    _cfg(client, b["id"], [], 2)
    ok = _ok(client.post("/api/estoque/enderecos/confirmar-leitura", json={
        "local_id": local, "produto_id": produto, "quantidade": 1, "codigo_lido": a["codigo"]}))
    assert ok["conforme"]
    _erro(client.post("/api/estoque/enderecos/confirmar-leitura", json={
        "local_id": local, "produto_id": produto, "quantidade": 1, "codigo_lido": b["codigo"]}), "motivo")
    outro = _ok(client.post("/api/estoque/enderecos/confirmar-leitura", json={
        "local_id": local, "produto_id": produto, "quantidade": 1, "codigo_lido": b["codigo"], "motivo": "corredor livre"}))
    assert not outro["conforme"]
    _erro(client.post("/api/estoque/enderecos/confirmar-leitura", json={
        "local_id": local, "produto_id": produto, "quantidade": 1, "codigo_lido": "ZZZ"}), "não existe")


def test_movimentacao_dirigida_por_leitura(client):
    produto, local = _produto(client, "1002"), _local(client)
    origem = _endereco(client, local, "S", posicao="01")
    destino = _endereco(client, local, "S", posicao="02")
    _cfg(client, origem["id"], [], 9)
    _cfg(client, destino["id"], [], 1)
    _entrar(client, produto, 10, endereco_id=origem["id"])
    base = {"local_id": local, "origem_codigo": origem["codigo"], "produto_leitura": "1002",
            "destino_codigo": destino["codigo"], "quantidade": 4}
    _erro(client.post("/api/estoque/movimentacao-dirigida", json=base), "confirme com o motivo")
    base["motivo_destino_diferente"] = "corredor da rota está cheio"
    r = _ok(client.post("/api/estoque/movimentacao-dirigida", json=base))
    assert r["destino"] == destino["codigo"]
    _erro(client.post("/api/estoque/movimentacao-dirigida", json={**base, "produto_leitura": "000"}), "nenhum produto")
    _erro(client.post("/api/estoque/movimentacao-dirigida", json={**base, "quantidade": 999}), "saldo insuficiente")
    _erro(client.post("/api/estoque/movimentacao-dirigida", json={**base, "destino_codigo": origem["codigo"]}), "igual")
