"""Domínio 04 — Compras (v5 IJPN-04-04, 04-05 e 04-07): oferta tecnicamente não conforme não vence por preço,
OC confirmada preserva a versão e só é revisada para menos, NC de fornecimento não encerra sem decisão sobre a
mercadoria e correção."""
from datetime import date, timedelta

from tests.test_compras_p2p import (_cond, _erro, _fornecedor, _novo_fornecedor, _oc_simples, _ok, _produto, _requisicao)

HOJE = date.today()
AMANHA = HOJE + timedelta(days=1)


def test_proposta_nao_conforme_nao_vence_por_menor_preco(client):
    produto, beta, cond = _produto(client), _fornecedor(client), _cond(client)
    gama = _novo_fornecedor(client)
    req = _requisicao(client, produto)
    rfq = _ok(client.post("/api/compras/rfqs", json={"requisicao_id": req["id"], "prazo_resposta": str(AMANHA),
                                                     "especificacao_tecnica": "Chapa MDF 18 mm classe E1", "fornecedores": [gama, beta],
                                                     "emails": {str(beta): "compras@beta.com.br", str(gama): "compras@gama.com.br"}}), 201)
    _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/enviar"))
    item = rfq["itens"][0]["id"]

    def proposta(f, preco):
        return _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/propostas", json={
            "fornecedor_id": f, "condicao_pagamento_id": cond, "forma_pagamento": "Boleto", "prazo_entrega_dias": 5,
            "validade": str(AMANHA), "itens": [{"requisicao_item_id": item, "preco_unitario": preco}]}), 201)
    barata, cara = proposta(beta, 18), proposta(gama, 25)
    assert _ok(client.get(f"/api/compras/rfqs/{rfq['id']}/mapa"))["melhor_cotacao_id"] == barata["id"]
    _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/propostas/{barata['id']}/avaliacao-tecnica",
                    json={"resultado": "NAO_CONFORME", "parecer": "Amostra em MDF 15 mm, fora da especificação"}))
    m = _ok(client.get(f"/api/compras/rfqs/{rfq['id']}/mapa"))
    assert m["melhor_cotacao_id"] == cara["id"]
    assert next(l for l in m["propostas"] if l["cotacao_id"] == barata["id"])["bloqueio"].startswith("Tecnicamente não conforme")
    _erro(client.post(f"/api/compras/rfqs/{rfq['id']}/adjudicar", json={"cotacao_id": barata["id"],
                                                                        "justificativa": "Menor preço entre as propostas recebidas no prazo"}), "não conforme")
    _ok(client.post(f"/api/compras/rfqs/{rfq['id']}/adjudicar", json={"cotacao_id": cara["id"], "justificativa": "Única proposta conforme"}))


def test_oc_confirmada_guarda_versao_e_nao_aumenta_por_edicao(client):
    produto = _produto(client)
    _, oc = _oc_simples(client, produto, quantidade=100, preco=28)
    _erro(client.post(f"/api/compras/ordens/{oc['id']}/revisoes", json={"motivo": "Ajuste antes da confirmação do fornecedor",
                                                                        "itens": [{"oc_item_id": oc["itens"][0]["id"], "quantidade": 90}]}), "confirmada")
    _ok(client.post(f"/api/compras/ordens/{oc['id']}/confirmar", json={"confirmada": True, "data_prometida": str(HOJE + timedelta(days=10))}))
    item = oc["itens"][0]["id"]
    _erro(client.post(f"/api/compras/ordens/{oc['id']}/revisoes", json={"motivo": "Fornecedor pediu reajuste de preço",
                                                                        "itens": [{"oc_item_id": item, "preco_unitario": 30}]}), "aditivo")
    _erro(client.post(f"/api/compras/ordens/{oc['id']}/revisoes", json={"motivo": "Obra pediu mais material do mesmo item",
                                                                        "itens": [{"oc_item_id": item, "quantidade": 120}]}), "novo pedido")
    _ok(client.post(f"/api/compras/ordens/{oc['id']}/revisoes", json={"motivo": "Obra reduziu a necessidade do item em dez unidades",
                                                                      "itens": [{"oc_item_id": item, "quantidade": 90}]}), 201)
    versoes = _ok(client.get(f"/api/compras/ordens/{oc['id']}/versoes"))
    assert [v["origem"] for v in versoes] == ["CONFIRMACAO", "REVISAO"]
    assert versoes[0]["itens"][0]["quantidade"].startswith("100") and versoes[1]["itens"][0]["quantidade"].startswith("90")


def test_nc_de_fornecimento_exige_decisao_e_correcao(client):
    from app.database import SessionLocal
    from app.modules.compras.dominio04 import NcFornecimento, agir_nc
    from tests.test_compras_v5 import _Acao
    produto = _produto(client)
    _, oc = _oc_simples(client, produto, quantidade=10, preco=28)
    n = _ok(client.post("/api/compras/nc-fornecimento", json={"ordem_id": oc["id"], "oc_item_id": oc["itens"][0]["id"], "tipo": "AVARIA",
                                                              "descricao": "Três portas chegaram com o canto quebrado", "quantidade": 3}), 201)
    _erro(client.post(f"/api/compras/nc-fornecimento/{n['id']}/encerrar", json={"versao": n["versao"], "correcao_eficaz": True}), "ação não permitida")
    _erro(client.post(f"/api/compras/nc-fornecimento/{n['id']}/decidir", json={"versao": n["versao"], "decisao_mercadoria": "SUBSTITUIR"}), "correção exigida")
    n = _ok(client.post(f"/api/compras/nc-fornecimento/{n['id']}/decidir", json={
        "versao": n["versao"], "decisao_mercadoria": "SUBSTITUIR", "correcao_exigida": "Reforçar a embalagem dos cantos com cantoneiras",
        "prazo_correcao": str(HOJE + timedelta(days=15))}))
    # contestação e correção vêm do fornecedor (portal); aqui direto pelo serviço
    with SessionLocal() as db:
        x = db.get(NcFornecimento, n["id"])
        agir_nc(db, x, "contestar", _Acao(texto="As portas saíram íntegras, conforme foto da expedição"), 0, "Fornecedor", pelo_fornecedor=True)
        db.commit()
    n = _ok(client.get("/api/compras/nc-fornecimento"))[0]
    n = _ok(client.post(f"/api/compras/nc-fornecimento/{n['id']}/responder-contestacao", json={
        "versao": n["versao"], "texto": "Fotos do recebimento mostram a embalagem rasgada no canto"}))
    with SessionLocal() as db:
        x = db.get(NcFornecimento, n["id"])
        agir_nc(db, x, "informar-correcao", _Acao(texto="Cantoneiras incluídas no procedimento de embalagem"), 0, "Fornecedor", pelo_fornecedor=True)
        db.commit()
    n = _ok(client.get("/api/compras/nc-fornecimento"))[0]
    n = _ok(client.post(f"/api/compras/nc-fornecimento/{n['id']}/encerrar", json={"versao": n["versao"], "correcao_eficaz": True}))
    assert n["estado"] == "ENCERRADA" and n["decisao_mercadoria"] == "SUBSTITUIR"


class _Acao:
    def __init__(self, **k):
        self.texto = k.get("texto")
        self.decisao_mercadoria = self.valor_abatimento = self.correcao_exigida = self.prazo_correcao = self.correcao_eficaz = None
