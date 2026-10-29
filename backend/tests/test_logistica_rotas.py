"""Transportadoras e rotas ligadas ao estoque: transferência entre filiais pela rota (transportadora padrão e
previsão de chegada), seguro vencido bloqueando a expedição e o painel de trânsito."""
from datetime import date, timedelta

from tests.test_estoque_wms import (_configurar_contas, _entrar, _erro, _local, _ok, _outra_filial, _produto,
                                    _segundo)

HOJE = date.today()


def _beta(client):
    return next(p["id"] for p in client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()
                if p["cpf_cnpj"] == "12345678000195")


def test_rota_entre_filiais_define_transportadora_previsao_e_aparece_no_transito(client):
    outro = _segundo(client)
    _configurar_contas(client)
    produto, origem = _produto(client, "1002"), _local(client)
    filial1 = client.get("/api/filiais").json()[0]["id"]
    filial2, h2, destino = _outra_filial(client)
    _entrar(client, produto, 20, custo=10)
    beta = _beta(client)

    _erro(client.post("/api/logistica/transportadoras", json={"parceiro_id": beta, "modais": "RODOVIARIO"}), "RNTRC")
    transp = _ok(client.post("/api/logistica/transportadoras", json={
        "parceiro_id": beta, "rntrc": "123456789", "modais": "RODOVIARIO", "apolice_seguro": "AP-1",
        "validade_seguro": str(HOJE + timedelta(days=90))}), 201)
    _erro(client.post("/api/logistica/rotas", json={
        "codigo": "SP-SP", "descricao": "Mesma filial", "filial_origem_id": filial1, "filial_destino_id": filial1}),
        "mesma filial")
    rota = _ok(client.post("/api/logistica/rotas", json={
        "codigo": "SP-CPS", "descricao": "Matriz → Campinas", "filial_origem_id": filial1,
        "filial_destino_id": filial2, "transportadora_id": beta, "prazo_dias": 2, "distancia_km": 95}), 201)
    entregas = _ok(client.post("/api/logistica/rotas", json={
        "codigo": "SP-RJ", "descricao": "Entregas no Rio", "filial_origem_id": filial1, "uf_destino": "RJ",
        "prazo_dias": 3}), 201)
    assert rota["transportadora"] == "Distribuidora Beta Ltda" and entregas["transportadora"] == "Frota própria"

    base = {"local_origem_id": origem, "filial_destino_id": filial2, "local_destino_id": destino,
            "itens": [{"produto_id": produto, "quantidade": 4}]}
    _erro(client.post("/api/estoque/transferencias", json={**base, "rota_id": entregas["id"]}),
          "não chega à filial de destino")
    t = _ok(client.post("/api/estoque/transferencias", json={**base, "rota_id": rota["id"]}), 201)
    assert t["rota_id"] == rota["id"] and t["transportadora_id"] == beta
    t2 = _ok(client.post("/api/estoque/transferencias", json={**base, "rota_id": rota["id"]}), 201)
    for x in (t, t2):
        _ok(client.post(f"/api/estoque/transferencias/{x['id']}/autorizar", headers=outro))
    t = _ok(client.post(f"/api/estoque/transferencias/{t['id']}/expedir"))
    assert t["status"] == "EM_TRANSITO" and t["previsao_chegada"] > str(HOJE)

    transito = _ok(client.get("/api/logistica/transito"))
    linha = next(x for x in transito if x["origem"] == "TRANSFERENCIA" and x["id"] == t["id"])
    assert linha["rota"] == "SP-CPS" and linha["transportadora"] == "Distribuidora Beta Ltda"
    assert linha["previsao"] == t["previsao_chegada"] and linha["atrasado"] is False

    # seguro vencido: a transportadora não pode levar a segunda carga
    _ok(client.put(f"/api/logistica/transportadoras/{transp['id']}", json={
        "parceiro_id": beta, "rntrc": "123456789", "modais": "RODOVIARIO", "apolice_seguro": "AP-1",
        "validade_seguro": str(HOJE - timedelta(days=1))}))
    _erro(client.post(f"/api/estoque/transferencias/{t2['id']}/expedir"), "seguro da transportadora vencido")
    assert h2  # a filial de destino recebe pelo fluxo de sempre (conferência)
