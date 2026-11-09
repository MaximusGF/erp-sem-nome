"""Segundo aprovador para os testes.

"Quem pede não aprova" vale também para o administrador. Nos testes, o administrador do `client` monta a requisição,
o lote ou a devolução, e a aprovação é feita por outra pessoa: este segundo administrador.
"""

EMAIL = "aprovador.segregado@erp.local"


def segundo_aprovador(client) -> dict:
    h = getattr(client, "_segundo_aprovador", None)
    if h:
        return h
    client.post("/api/usuarios", json={"nome": "Aprovador segregado", "email": EMAIL, "senha": "Teste@1234",
                                       "admin": True, "trocar_senha": False})  # já existe: segue para o login
    r = client.post("/api/auth/login", data={"username": EMAIL, "password": "Teste@1234"})
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    client._segundo_aprovador = h
    return h
