"""V10 pacote E2 — cadastros: modelo de ficha técnica por grupo de produto (AUT-078)."""
from app.database import SessionLocal


def _produtos(client):
    return {p["codigo"]: p for p in client.get("/api/cadastros/produtos").json()}


def _grupo_do(client, produto):
    with SessionLocal() as db:
        from app.modules.cadastros.models import Produto
        return db.get(Produto, produto["id"]).grupo_id


def test_aut078_produto_sem_dimensoes_nao_e_liberado_e_valor_fora_do_dominio_e_recusado(client):
    from app.modules.cadastros.models import Produto
    from app.modules.comercial.service import produto as produto_venda
    from app.common import RegraNegocio
    import pytest
    p = _produtos(client)["1001"]
    grupo = _grupo_do(client, p)
    assert grupo, "produto de carga sem grupo"
    # grupo sem modelo: nada muda
    assert client.get(f"/api/cadastros/produtos/{p['id']}/ficha-status").json()["liberado_venda"] is True
    r = client.put(f"/api/cadastros/grupos-estoque/{grupo}/template-ficha", json=[
        {"nome": "Dimensões", "obrigatorio": True},
        {"nome": "Peso", "obrigatorio": True, "unidade": "kg"},
        {"nome": "Acabamento", "obrigatorio": False, "dominio": ["Fosco", "Brilhante"]}])
    assert r.status_code == 200 and len(r.json()) == 3
    assert client.put(f"/api/cadastros/grupos-estoque/{grupo}/template-ficha",
                      json=[{"nome": "A"}, {"nome": "a"}]).status_code == 422
    client.put(f"/api/cadastros/grupos-estoque/{grupo}/template-ficha", json=[
        {"nome": "Dimensões"}, {"nome": "Peso", "unidade": "kg"},
        {"nome": "Acabamento", "obrigatorio": False, "dominio": ["Fosco", "Brilhante"]}])
    st = client.get(f"/api/cadastros/produtos/{p['id']}/ficha-status").json()
    assert st["completo"] is False and st["liberado_venda"] is False and "Dimensões" in st["faltantes"]
    assert client.post(f"/api/cadastros/produtos/{p['id']}/liberar-venda").status_code == 422
    with SessionLocal() as db:
        with pytest.raises(RegraNegocio, match="ficha técnica incompleta"):
            produto_venda(db, p["id"], db.get(Produto, p["id"]).coligada_id or 1)
    # domínio e unidade
    assert client.put(f"/api/cadastros/produtos/{p['id']}/ficha-tecnica", json=[
        {"nome": "Acabamento", "valor": "Rugoso"}]).status_code == 422
    assert client.put(f"/api/cadastros/produtos/{p['id']}/ficha-tecnica", json=[
        {"nome": "Peso", "valor": "5", "unidade": "g"}]).status_code == 422
    r = client.put(f"/api/cadastros/produtos/{p['id']}/ficha-tecnica", json=[
        {"nome": "Dimensões", "valor": "10x20"}, {"nome": "Peso", "valor": "5", "unidade": "kg"}])
    assert r.status_code == 200, r.text
    st = client.get(f"/api/cadastros/produtos/{p['id']}/ficha-status").json()
    assert st["completo"] is True and st["liberado_venda"] is True
    assert client.post(f"/api/cadastros/produtos/{p['id']}/liberar-venda").status_code == 200


def test_aut078_variante_com_valor_fora_do_dominio_e_recusada(client):
    ps = _produtos(client)
    modelo, v1 = ps["1001"], ps["1002"]
    grupo = _grupo_do(client, modelo)
    client.put(f"/api/cadastros/grupos-estoque/{grupo}/template-ficha", json=[
        {"nome": "Cor", "obrigatorio": False, "dominio": ["Branco", "Cinza"]}])
    r = client.post(f"/api/cadastros/produtos/{modelo['id']}/variantes", json={"produto_id": v1["id"], "atributos": {"cor": "Rosa"}})
    assert r.status_code == 422 and "domínio" in r.text
    r = client.post(f"/api/cadastros/produtos/{modelo['id']}/variantes", json={"produto_id": v1["id"], "atributos": {"cor": "Cinza"}})
    assert r.status_code == 201, r.text
