"""claude-2 — Tablet pede autorização ao RH: número de 6 dígitos na tela, aviso no sino de quem autoriza tablets, o RH
confere o número e aprova; o código secreto nasce no tablet (o servidor só vê o hash). Pedido público e limitado."""
import hashlib

F = "/api/folha/ponto-facial"


def test_tablet_pede_rh_aprova_e_tablet_libera(client):
    segredo = "tablet-segredo-gerado-no-proprio-aparelho-123"
    h = hashlib.sha256(segredo.encode()).hexdigest()
    r = client.post(f"{F}/totem/pedido", json={"token_hash": h}, headers={"Authorization": ""})
    assert r.status_code == 201, r.text
    numero = r.json()["numero"]
    assert len(numero) == 6 and numero.isdigit()
    assert client.post(f"{F}/totem/pedido", json={"token_hash": h}).json()["numero"] == numero  # repetir não duplica
    assert client.get(f"{F}/totem/pedido/{numero}?h={h}").json()["status"] == "PENDENTE"
    assert client.get(f"{F}/totem/pedido/{numero}?h={'0' * 64}").status_code == 404
    # o RH (administrador aqui) recebe o aviso no sino
    avisos = client.get("/api/workflow/notificacoes").json()
    lista = avisos if isinstance(avisos, list) else avisos.get("itens", avisos.get("notificacoes", []))
    aviso = next(a for a in lista if numero in a["titulo"])
    assert "Tablets" in aviso["mensagem"]
    pedidos = client.get(f"{F}/totens/pedidos").json()
    p = next(x for x in pedidos if x["numero"] == numero)
    filial = client.get("/api/filiais").json()[0]["id"]
    errado = client.post(f"{F}/totens/pedidos/{p['id']}/decidir", json={"aprovar": True, "numero": "000000", "nome": "Recepção", "filial_id": filial})
    assert errado.status_code == 422 and "não confere" in errado.json()["detail"]
    ok = client.post(f"{F}/totens/pedidos/{p['id']}/decidir", json={"aprovar": True, "numero": numero, "nome": "Recepção", "filial_id": filial})
    assert ok.status_code == 200 and ok.json()["status"] == "APROVADO"
    assert client.get(f"{F}/totem/pedido/{numero}?h={h}").json() | {} == {**client.get(f"{F}/totem/pedido/{numero}?h={h}").json(), "status": "APROVADO", "nome": "Recepção"}
    # o tablet passa a funcionar com o próprio código; o aviso sai do sino
    assert client.get(f"{F}/totem/estado", headers={"X-Totem-Token": segredo}).status_code == 200
    assert any(t["nome"] == "Recepção" and t["ativo"] for t in client.get(f"{F}/totens").json())
    avisos = client.get("/api/workflow/notificacoes").json()
    lista = avisos if isinstance(avisos, list) else avisos.get("itens", avisos.get("notificacoes", []))
    assert not any(numero in a["titulo"] and not a.get("resolvida_em") for a in lista)
    # já autorizado não pede de novo; hash inválido é recusado; limite por aparelho
    assert client.post(f"{F}/totem/pedido", json={"token_hash": h}).status_code == 422
    assert client.post(f"{F}/totem/pedido", json={"token_hash": "x" * 64}).status_code == 422
    codigos = [client.post(f"{F}/totem/pedido", json={"token_hash": hashlib.sha256(f"t{i}".encode()).hexdigest()}).status_code for i in range(4)]
    assert codigos[:3] == [201, 201, 201] and codigos[3] == 422
    # recusar
    p2 = client.get(f"{F}/totens/pedidos").json()[0]
    assert client.post(f"{F}/totens/pedidos/{p2['id']}/decidir", json={"aprovar": False, "numero": p2["numero"]}).json()["status"] == "RECUSADO"
