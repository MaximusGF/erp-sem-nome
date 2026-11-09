"""Compras compartilhadas: uma OC para duas filiais da mesma coligada, com quantidades por filial, recebimento na
filial de destino (estoque e local dela) e título a pagar rateado por filial na liberação da nota."""
from datetime import date

from sqlalchemy import select

from app.database import SessionLocal
from tests.test_compras_p2p import _cond, _erro, _fornecedor, _local, _ok, _produto
from tests.apoio_segregacao import segundo_aprovador

HOJE = date.today()


def _outra_filial(client):
    from app.modules.core.models import Filial
    with SessionLocal() as db:
        origem = db.scalar(select(Filial).order_by(Filial.id))
        dados = {c.key: getattr(origem, c.key) for c in Filial.__table__.columns
                 if c.key not in ("id", "criado_em", "atualizado_em")}
        f = Filial(**{**dados, "codigo": "97", "cnpj": "11444777000161", "razao_social": "Filial Ribeirão"})
        db.add(f)
        db.commit()
        fid = f.id
    h = {"X-Filial-Id": str(fid)}
    local = _ok(client.post("/api/estoque/locais", headers=h, json={"codigo": "01", "descricao": "Depósito RP"}),
                201)["id"]
    return fid, h, local


def _req(client, produto, quantidade, headers=None):
    req = _ok(client.post("/api/compras/requisicoes", headers=headers or {}, json={
        "titulo": "Cimento", "data_necessidade": str(HOJE), "itens": [{
            "produto_id": produto, "descricao": "Cimento CP II", "unidade": "SC", "quantidade": quantidade,
            "valor_estimado": 30}]}), 201)
    sub = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/submeter", headers=headers or {}))
    while sub["status"] == "EM_APROVACAO":
        sub = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", headers={**segundo_aprovador(client), **(headers or {})},
                              json={"observacao": "ok"}))
    return sub


def _saldo(client, produto, local, headers=None):
    linhas = client.get("/api/estoque/saldos", headers=headers or {}).json()
    linhas = linhas if isinstance(linhas, list) else linhas.get("linhas", [])
    return sum(float(x["quantidade"]) for x in linhas if x["produto_id"] == produto and x["local_id"] == local)


def test_compra_compartilhada_recebe_por_filial_e_rateia_o_titulo(client):
    produto, local1 = _produto(client), _local(client)
    filial1 = client.get("/api/filiais").json()[0]["id"]
    filial2, h2, local2 = _outra_filial(client)
    r1 = _req(client, produto, 100)
    r2 = _req(client, produto, 50, h2)
    extra = _req(client, produto, 10)
    # só uma filial: é consolidação comum, não compartilhada
    _erro(client.post("/api/compras/compartilhadas", json={"titulo": "Cimento", "requisicoes": [r1["id"], extra["id"]]}),
          "uma só filial")
    comp = _ok(client.post("/api/compras/compartilhadas", json={
        "titulo": "Cimento das obras", "requisicoes": [r1["id"], r2["id"]],
        "destinos": [{"filial_id": filial2, "local_id": local2}]}), 201)
    assert {d["filial_id"]: d["quantidade"] for d in comp["distribuicao"]} == {filial1: 100, filial2: 50}
    req = _ok(client.get(f"/api/compras/requisicoes/{comp['requisicao_id']}"))
    assert req["status"] == "APROVADA" and req["itens"][0]["quantidade"] == 150
    assert _ok(client.get(f"/api/compras/requisicoes/{r2['id']}", headers=h2))["status"] == "CONSOLIDADA"

    # uma cotação e uma OC para as duas filiais, emitidas na compradora
    cot = {"fornecedor_id": _fornecedor(client), "condicao_pagamento_id": _cond(client), "prazo_entrega_dias": 5,
           "itens": [{"requisicao_item_id": req["itens"][0]["id"], "preco_unitario": 30}]}
    det = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/cotacoes", json=cot), 201)
    _ok(client.post(f"/api/compras/requisicoes/{req['id']}/cotacoes/{det['cotacoes'][0]['id']}/vencedora"))
    oc =_ok(client.post(f"/api/compras/requisicoes/{req['id']}/ordem",
                         json={"gerar_titulo": False, "local_id": local1}), 201)["ordem_compra"]
    item = oc["itens"][0]["id"]
    _erro(client.post(f"/api/compras/compartilhadas/{comp['id']}/cancelar", json={"motivo": "Desistimos da compra"}),
          "OC emitida")

    # a filial 2 recebe só a parte dela, no depósito dela
    url = f"/api/compras/compartilhadas/{comp['id']}/recebimentos"
    _erro(client.post(url, headers=h2, json={"filial_id": filial2, "ordem_id": oc["id"], "itens": [
        {"oc_item_id": item, "quantidade_entregue": 60, "quantidade_aceita": 60}]}), "destinada à filial")
    rec2 = _ok(client.post(url, headers=h2, json={"filial_id": filial2, "ordem_id": oc["id"], "nota_fiscal": "55",
                                                   "itens": [{"oc_item_id": item, "quantidade_entregue": 50,
                                                              "quantidade_aceita": 50}]}), 201)
    assert rec2["filial_id"] == filial2 and rec2["local_id"] == local2
    _ok(client.post(f"/api/compras/recebimentos/{rec2['id']}/aceitar", headers=h2))
    assert _saldo(client, produto, local2, h2) == 50
    rec1 = _ok(client.post(url, json={"filial_id": filial1, "ordem_id": oc["id"], "local_id": local1, "itens": [
        {"oc_item_id": item, "quantidade_entregue": 100, "quantidade_aceita": 100}]}), 201)
    _ok(client.post(f"/api/compras/recebimentos/{rec1['id']}/aceitar"))
    vis = _ok(client.get(f"/api/compras/compartilhadas/{comp['id']}"))
    assert all(d["pendente"] == 0 for d in vis["distribuicao"])

    # nota única do fornecedor: o título sai rateado por filial (2/3 e 1/3)
    nota = _ok(client.post("/api/compras/notas", json={
        "ordem_id": oc["id"], "numero": 4401, "emissao": str(HOJE), "condicao_pagamento_id": _cond(client),
        "itens": [{"oc_item_id": item, "quantidade": 150, "preco_unitario": 30}]}), 201)
    _ok(client.post(f"/api/compras/notas/{nota['id']}/liberar"))
    vis = _ok(client.get(f"/api/compras/compartilhadas/{comp['id']}"))
    assert {r["filial_id"]: r["valor"] for r in vis["rateios"]} == {filial1: 3000, filial2: 1500}
    titulos = [t for t in client.get("/api/financeiro/titulos?tipo=PAGAR", headers={"X-Filial-Id": "todas"}).json()
               if t["origem"] == "NOTA_COMPRA"]
    por_filial = {}
    for t in titulos:
        por_filial[t["filial_id"]] = por_filial.get(t["filial_id"], 0) + t["valor"]
    assert por_filial == {filial1: 3000, filial2: 1500}
