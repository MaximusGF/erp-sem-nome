"""Estoque e WMS (Atlas ERP-0063 a ERP-0079): entrada com conferência cega e armazenagem, lote/série e
rastreabilidade, endereçamento, reserva com bloqueio e expiração, requisição de consumo, separação FEFO, packing e
expedição, inventário com recontagem, ajuste aprovado por outro usuário, quarentena e inspeção, reposição que gera
requisição de compra, reavaliação de custo, transferência entre filiais com trânsito e painel."""
from datetime import date, timedelta

from sqlalchemy import select, update

from app.database import SessionLocal
from tests.apoio_segregacao import segundo_aprovador

HOJE = date.today()


# ---- auxiliares -----------------------------------------------------------------------

def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho):
    assert r.status_code == 422, r.text
    detalhe = str(r.json()["detail"])
    assert trecho.lower() in detalhe.lower(), detalhe
    return detalhe


def _id(client, path, campo, valor):
    return next(x["id"] for x in client.get(path).json() if x[campo] == valor)


def _produto(client, codigo):
    return _id(client, "/api/cadastros/produtos", "codigo", codigo)


def _local(client, headers=None):
    return next(l["id"] for l in client.get("/api/estoque/locais", headers=headers).json() if l["codigo"] == "01")


def _conta(client, codigo):
    return next(c["id"] for c in client.get(f"/api/contabil/contas?q={codigo}").json() if c["codigo"] == codigo)


def _segundo(client, email="almoxarife2@erp.local"):
    _ok(client.post("/api/usuarios", json={"nome": "Segundo Almoxarife", "email": email, "senha": "Teste@1234",
                                          "admin": True, "trocar_senha": False}), 201)
    token = client.post("/api/auth/login", data={"username": email, "password": "Teste@1234"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _saldo(client, produto, local, headers=None):
    for l in client.get("/api/estoque/saldos?somente_com_saldo=false", headers=headers).json():
        if l["produto_id"] == produto and l["local_id"] == local:
            return l
    return {"quantidade": 0, "disponivel": 0, "reservado": 0, "bloqueado": 0}


def _configurar_contas(client):
    transito = _ok(client.post("/api/contabil/contas", json={
        "codigo": "1.1.03.002", "descricao": "Estoque em trânsito", "tipo": "ANALITICA", "natureza": "DEVEDORA",
        "grupo": "ATIVO"}), 201)["id"]
    contas = {"conta_estoque_id": _conta(client, "1.1.03.001"), "conta_perdas_id": _conta(client, "6.1.07"),
              "conta_sobras_id": _conta(client, "4.3.01"), "conta_transito_id": transito,
              "conta_reavaliacao_id": _conta(client, "4.3.01"), "conta_consumo_id": _conta(client, "6.1.05"),
              "tolerancia_inventario": 2, "dias_alerta_validade": 30, "dias_reserva_padrao": 7}
    return _ok(client.put("/api/estoque/parametros", json=contas))


def _lancamentos(client, origem, headers=None):
    return client.get(f"/api/contabil/lancamentos?origem={origem}", headers=headers).json()


def _entrar(client, produto, quantidade, custo=20, local=None, headers=None, **linha):
    """Entrada avulsa → conferência cega (contagem igual) → armazenagem."""
    local = local or _local(client, headers)
    ent = _ok(client.post("/api/estoque/entradas", headers=headers, json={
        "tipo_entrada": "AVULSA", "local_id": local, "documento_origem": "Saldo inicial",
        "linhas": [{"produto_id": produto, "quantidade": quantidade, "custo_unitario": custo, **linha}]}), 201)
    ent = _ok(client.post(f"/api/estoque/entradas/{ent['id']}/conferir", headers=headers))
    conf = _ok(client.get(f"/api/estoque/conferencias/{ent['conferencia_id']}", headers=headers))
    _ok(client.post(f"/api/estoque/conferencias/{conf['id']}/contagens", headers=headers, json={"contagens": [
        {"item_id": conf["itens"][0]["id"], "quantidade": quantidade, "serie_verificada":
         "\n".join(linha.get("series") or []) or None}]}))
    _ok(client.post(f"/api/estoque/conferencias/{conf['id']}/finalizar", headers=headers))
    return _ok(client.post(f"/api/estoque/entradas/{ent['id']}/armazenar", headers=headers))


def _endereco(client, local, zona, tipo="PULMAO", **extra):
    return _ok(client.post("/api/estoque/enderecos", json={
        "local_id": local, "zona": zona, "rua": "01", "modulo": "01", "nivel": "01", "posicao": extra.pop("posicao", "01"),
        "tipo": tipo, **extra}), 201)


def _controles(client, produto, **c):
    return _ok(client.put(f"/api/estoque/produtos-wms/{produto}", json=c))


def _tipo(client, codigo):
    return _id(client, "/api/movimentos/tipos", "codigo", codigo)


# ---- ERP-0065/0069/0070/0075/0076: entrada, conferência cega, armazenagem, lote e série ----

def test_entrada_conferencia_cega_armazenagem_lote_e_serie(client):
    outro = _segundo(client)
    cimento, tinta, local = _produto(client, "1001"), _produto(client, "2001"), _local(client)
    _controles(client, cimento, controla_lote=True, controla_validade=True)
    _controles(client, tinta, controla_serie=True, dias_garantia=365)
    _erro(client.put(f"/api/estoque/produtos-wms/{cimento}", json={"controla_validade": True}), "exige controle por lote")
    pulmao = _endereco(client, local, "A")
    assert pulmao["codigo"] == "A-01-01-01-01"
    _erro(client.post("/api/estoque/enderecos", json={"local_id": local, "zona": "a", "rua": "01", "modulo": "01",
                                                      "nivel": "01", "posicao": "01"}), "já cadastrado")

    linhas = [{"produto_id": cimento, "quantidade": 100, "custo_unitario": 20, "lote": "l1",
               "data_validade": str(HOJE + timedelta(days=60))},
              {"produto_id": cimento, "quantidade": 50, "custo_unitario": 20, "lote": "L2",
               "data_validade": str(HOJE + timedelta(days=20))},
              {"produto_id": tinta, "quantidade": 2, "custo_unitario": 80, "series": ["s-1", "S-2"]}]
    corpo = {"tipo_entrada": "AVULSA", "local_id": local, "documento_origem": "Doação 77", "linhas": linhas}
    _erro(client.post("/api/estoque/entradas", json={**corpo, "linhas": [{**linhas[0], "lote": None}]}),
          "controla lote")
    _erro(client.post("/api/estoque/entradas", json={**corpo, "linhas": [{**linhas[2], "series": ["X"]}]}),
          "informe 2 número(s) de série")
    ent = _ok(client.post("/api/estoque/entradas", json=corpo), 201)
    assert ent["status"] == "RASCUNHO" and ent["custo_aquisicao"] == 3160
    _erro(client.post(f"/api/estoque/entradas/{ent['id']}/armazenar"), "conclua a conferência")
    ent = _ok(client.post(f"/api/estoque/entradas/{ent['id']}/conferir"))
    assert ent["status"] == "EM_CONFERENCIA"

    conf = _ok(client.get(f"/api/estoque/conferencias/{ent['conferencia_id']}"))
    assert conf["cega"] and all(i["qtd_documental"] is None for i in conf["itens"])  # contagem cega
    i1, i2, i3 = (i["id"] for i in conf["itens"])
    _erro(client.post(f"/api/estoque/conferencias/{conf['id']}/contagens", json={"contagens": [
        {"item_id": i2, "quantidade": 48, "dano_identificado": "Saco rasgado"}]}), "foto")
    conf = _ok(client.post(f"/api/estoque/conferencias/{conf['id']}/contagens", json={"contagens": [
        {"item_id": i1, "quantidade": 100, "lote_verificado": "L1"}, {"item_id": i2, "quantidade": 48},
        {"item_id": i3, "quantidade": 2, "serie_verificada": "S-1\nS-2"}]}))
    assert [i["status"] for i in conf["itens"]] == ["OK", "RECONTAGEM", "OK"]
    _erro(client.post(f"/api/estoque/conferencias/{conf['id']}/finalizar"), "sem contagem concluída")
    _erro(client.post(f"/api/estoque/conferencias/{conf['id']}/contagens", json={"contagens": [
        {"item_id": i2, "quantidade": 48}]}), "outro conferente")
    _ok(client.post(f"/api/estoque/conferencias/{conf['id']}/contagens", headers=outro,
                    json={"contagens": [{"item_id": i2, "quantidade": 48}]}))
    conf = _ok(client.post(f"/api/estoque/conferencias/{conf['id']}/finalizar"))
    assert conf["status"] == "DIVERGENTE" and conf["itens"][1]["diferenca"] == -2
    justificativa = {"justificativa": "Fornecedor confirmou a falta de 2 sacos no envio"}
    _erro(client.post(f"/api/estoque/conferencias/{conf['id']}/aceitar", json=justificativa), "outro usuário")
    conf = _ok(client.post(f"/api/estoque/conferencias/{conf['id']}/aceitar", headers=outro, json=justificativa))
    assert conf["status"] == "ACEITA_COM_DIVERGENCIA"

    ent = _ok(client.get(f"/api/estoque/entradas/{ent['id']}"))
    assert ent["status"] == "CONFERIDA" and [l["quantidade"] for l in ent["linhas"]] == [100, 48, 2]
    ent = _ok(client.post(f"/api/estoque/entradas/{ent['id']}/armazenar"))
    assert ent["status"] == "ARMAZENADA"
    assert all(l["endereco_id"] == pulmao["id"] for l in ent["linhas"])  # putaway no endereço livre
    _erro(client.post(f"/api/estoque/entradas/{ent['id']}/armazenar"), "não é lançado duas vezes")
    assert _saldo(client, cimento, local)["quantidade"] == 148

    lotes = _ok(client.get(f"/api/estoque/lotes?produto_id={cimento}"))
    assert [l["numero"] for l in lotes] == ["L2", "L1"]  # ordem de validade
    l1 = _ok(client.get(f"/api/estoque/lotes/{lotes[1]['id']}"))
    assert l1["quantidade"] == 100 and l1["rastreio"]["origem"]["documento_origem"] == "Doação 77"
    assert l1["localizacao_atual"][0]["endereco"] == "A-01-01-01-01"

    series = _ok(client.get(f"/api/estoque/series?produto_id={tinta}"))
    assert sorted(s["numero"] for s in series) == ["S-1", "S-2"] and {s["situacao"] for s in series} == {"EM_ESTOQUE"}
    _erro(client.post("/api/estoque/series", json={"produto_id": tinta, "numero": "s-1"}), "já cadastrado")
    s1 = _ok(client.get(f"/api/estoque/series/{series[0]['id']}"))
    assert s1["eventos"][0]["evento"] == "ENTRADA"
    _ok(client.post(f"/api/estoque/series/{s1['id']}/situacao", json={"situacao": "BLOQUEADO", "motivo": "Avaria"}))
    _erro(client.post(f"/api/estoque/series/{s1['id']}/situacao", json={"situacao": "DEVOLVIDO", "motivo": "x x"}),
          "não pode passar")

    # estorno da entrada avulsa devolve o estoque
    ent2 = _entrar(client, _produto(client, "1002"), 5, custo=10)
    _ok(client.post(f"/api/estoque/entradas/{ent2['id']}/estornar", json={"motivo": "Lançada em duplicidade"}))
    assert _saldo(client, _produto(client, "1002"), local)["quantidade"] == 0


# ---- ERP-0070: endereçamento, capacidade, bloqueio e transferência interna ----------------

def test_enderecamento_capacidade_bloqueio_e_movimentacao(client):
    produto, local = _produto(client, "1002"), _local(client)
    _controles(client, produto, volume_unitario=0.1)
    pequeno = _endereco(client, local, "B", capacidade_volume=1)
    grande = _endereco(client, local, "B", posicao="02")
    _erro(client.post("/api/estoque/entradas", json={
        "tipo_entrada": "AVULSA", "local_id": local, "documento_origem": "NF 1",
        "linhas": [{"produto_id": produto, "quantidade": 20, "custo_unitario": 5, "endereco_id": 999999}]}),
        "não pertence ao local")
    ent = _ok(client.post("/api/estoque/entradas", json={
        "tipo_entrada": "AVULSA", "local_id": local, "documento_origem": "NF 1",
        "linhas": [{"produto_id": produto, "quantidade": 20, "custo_unitario": 5, "endereco_id": pequeno["id"]}]}), 201)
    ent = _ok(client.post(f"/api/estoque/entradas/{ent['id']}/conferir"))
    conf = _ok(client.get(f"/api/estoque/conferencias/{ent['conferencia_id']}"))
    _ok(client.post(f"/api/estoque/conferencias/{conf['id']}/contagens",
                    json={"contagens": [{"item_id": conf["itens"][0]["id"], "quantidade": 20}]}))
    _ok(client.post(f"/api/estoque/conferencias/{conf['id']}/finalizar"))
    _erro(client.post(f"/api/estoque/entradas/{ent['id']}/armazenar"), "capacidade de volume excedida")
    linha = {"produto_id": produto, "quantidade": 20, "custo_unitario": 5}
    ent = _entrar(client, produto, 20, custo=5)  # sem endereço: o putaway sugere o que tem capacidade
    assert ent["linhas"][0]["endereco_id"] == grande["id"], linha

    det = _ok(client.get(f"/api/estoque/enderecos/{grande['id']}"))
    assert det["ocupacao"][0]["quantidade"] == 20 and det["volume_ocupado"] == 2
    _ok(client.post(f"/api/estoque/enderecos/{grande['id']}/mover", json={
        "produto_id": produto, "quantidade": 5, "endereco_destino_id": pequeno["id"]}))
    _erro(client.post(f"/api/estoque/enderecos/{grande['id']}/mover", json={
        "produto_id": produto, "quantidade": 6, "endereco_destino_id": pequeno["id"]}), "capacidade")
    _erro(client.post(f"/api/estoque/enderecos/{pequeno['id']}/bloqueio", json={"bloquear": True}), "motivo")
    _ok(client.post(f"/api/estoque/enderecos/{pequeno['id']}/bloqueio",
                    json={"bloquear": True, "motivo": "Estante danificada"}))
    s = _saldo(client, produto, local)
    assert s["quantidade"] == 20 and s["bloqueado"] == 5 and s["disponivel"] == 15
    assert client.delete(f"/api/estoque/enderecos/{pequeno['id']}").status_code == 422
    alterado = _ok(client.put(f"/api/estoque/enderecos/{grande['id']}", json={
        "local_id": local, "zona": "B", "rua": "01", "modulo": "01", "nivel": "02", "posicao": "02",
        "tipo": "PICKING"}))
    assert alterado["codigo"] == "B-01-01-02-02"


# ---- ERP-0068 e regra "estoque reservado": bloqueio efetivo, consumo pelo pedido, expiração ----

def test_reserva_bloqueia_saldo_consumo_pelo_pedido_e_expiracao(client):
    produto, local = _produto(client, "1002"), _local(client)
    alfa = _id(client, "/api/cadastros/parceiros", "nome", "Construtora Alfa Ltda")
    _entrar(client, produto, 10, custo=10)
    pedido = _ok(client.post("/api/movimentos", json={
        "tipo_id": _tipo(client, "2.1.01"), "parceiro_id": alfa,
        "condicao_pagamento_id": _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "002"),
        "itens": [{"produto_id": produto, "quantidade": 6, "preco_unitario": 30}]}), 201)
    reserva = _ok(client.post("/api/estoque/reservas", json={
        "origem_tipo": "PEDIDO_VENDA", "movimento_id": pedido["id"], "local_id": local, "parceiro_id": alfa,
        "prioridade": 1, "itens": [{"produto_id": produto, "quantidade": 6}]}), 201)
    assert reserva["status"] == "ATIVA" and reserva["data_expiracao"] == str(HOJE + timedelta(days=7))
    s = _saldo(client, produto, local)
    assert (s["quantidade"], s["reservado"], s["disponivel"]) == (10, 6, 4)
    _erro(client.post("/api/estoque/reservas", json={"local_id": local, "itens": [
        {"produto_id": produto, "quantidade": 5}]}), "saldo disponível insuficiente")
    parcial = _ok(client.post("/api/estoque/reservas", json={"local_id": local, "parcial": True, "itens": [
        {"produto_id": produto, "quantidade": 5}]}), 201)
    assert parcial["itens"][0]["quantidade"] == 4 and parcial["itens"][0]["quantidade_solicitada"] == 5

    _erro(client.post(f"/api/estoque/reservas/{parcial['id']}/liberar", json={"motivo": "x"}), "at least 3")
    _ok(client.post(f"/api/estoque/reservas/{parcial['id']}/liberar", json={"motivo": "Cliente desistiu"}))
    assert _saldo(client, produto, local)["disponivel"] == 4

    # o faturamento do pedido consome a própria reserva
    _ok(client.post(f"/api/movimentos/{pedido['id']}/aprovar"))
    nf = _ok(client.post(f"/api/movimentos/{pedido['id']}/faturar"), 201)
    assert nf["status"] == "CONCLUIDO"
    reserva = _ok(client.get(f"/api/estoque/reservas/{reserva['id']}"))
    assert reserva["status"] == "ATENDIDA" and reserva["itens"][0]["quantidade_consumida"] == 6
    assert _saldo(client, produto, local)["disponivel"] == 4

    # reserva vencida deixa de bloquear e a rotina a expira
    r3 = _ok(client.post("/api/estoque/reservas", json={"local_id": local, "data_expiracao": str(HOJE), "itens": [
        {"produto_id": produto, "quantidade": 3}]}), 201)
    pedido2 = _ok(client.post("/api/movimentos", json={
        "tipo_id": _tipo(client, "2.1.01"), "parceiro_id": alfa,
        "condicao_pagamento_id": _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "002"),
        "itens": [{"produto_id": produto, "quantidade": 3, "preco_unitario": 30}]}), 201)
    _ok(client.post(f"/api/movimentos/{pedido2['id']}/aprovar"))
    _erro(client.post(f"/api/movimentos/{pedido2['id']}/faturar"), "Estoque reservado")
    from app.modules.estoque.models_wms import ReservaItem
    with SessionLocal() as db:
        db.execute(update(ReservaItem).where(ReservaItem.reserva_id == r3["id"])
                   .values(data_expiracao=HOJE - timedelta(days=1)))
        db.commit()
    assert _saldo(client, produto, local)["disponivel"] == 4  # bloqueio efetivo some com a expiração
    assert _ok(client.post("/api/estoque/reservas/expirar"))["itens_expirados"] == 1
    assert _ok(client.get(f"/api/estoque/reservas/{r3['id']}"))["status"] == "EXPIRADA"
    _ok(client.post(f"/api/movimentos/{pedido2['id']}/faturar"), 201)
    from app import agendador
    assert "expirar_reservas_estoque" in agendador.ROTINAS


# ---- ERP-0066: requisição de consumo com aprovação segregada e contábil ---------------------

def test_requisicao_consumo_reserva_baixa_contabil_e_estorno(client):
    outro = _segundo(client)
    _configurar_contas(client)
    produto, local = _produto(client, "1002"), _local(client)
    _entrar(client, produto, 10, custo=12)
    corpo = {"destino": "Manutenção predial", "local_id": local, "responsavel_retirada": "João",
             "linhas": [{"produto_id": produto, "quantidade": 4}]}
    req = _ok(client.post("/api/estoque/requisicoes", json=corpo), 201)
    req = _ok(client.put(f"/api/estoque/requisicoes/{req['id']}", json={**corpo, "ordem_producao": "OP-9"}))
    _erro(client.post(f"/api/estoque/requisicoes/{req['id']}/aprovar"), "outro usuário")
    req = _ok(client.post(f"/api/estoque/requisicoes/{req['id']}/aprovar", headers=outro))
    assert req["status"] == "APROVADA" and req["reserva"]["status"] == "ATIVA"
    assert _saldo(client, produto, local)["disponivel"] == 6
    big = _ok(client.post("/api/estoque/requisicoes", json={**corpo, "linhas": [{"produto_id": produto,
                                                                                    "quantidade": 7}]}), 201)
    _erro(client.post(f"/api/estoque/requisicoes/{big['id']}/aprovar", headers=outro), "saldo disponível insuficiente")
    req = _ok(client.post(f"/api/estoque/requisicoes/{req['id']}/atender", json={"responsavel_retirada": "João Silva"}))
    assert req["status"] == "ATENDIDA" and req["valor_total"] == 48 and req["reserva"]["status"] == "ATENDIDA"
    assert _saldo(client, produto, local)["quantidade"] == 6
    lanc = _lancamentos(client, "EST_REQUISICAO")
    assert len(lanc) == 1 and lanc[0]["valor"] == 48
    contas = {p["tipo"]: p["conta_id"] for p in lanc[0]["partidas"]}
    assert contas == {"D": _conta(client, "6.1.05"), "C": _conta(client, "1.1.03.001")}
    req = _ok(client.post(f"/api/estoque/requisicoes/{req['id']}/estornar", json={"motivo": "Material devolvido"}))
    assert req["status"] == "ESTORNADA" and _saldo(client, produto, local)["quantidade"] == 10
    assert sum(1 for l in _lancamentos(client, "EST_REQUISICAO") if l["estorno_de_id"]) == 1
    _erro(client.post(f"/api/estoque/requisicoes/{req['id']}/atender", json={"responsavel_retirada": "João"}),
          "aprovada")


# ---- ERP-0071/0072: separação FEFO, packing conferido e expedição com rastreio -------------

def test_separacao_fefo_packing_e_expedicao(client):
    cimento, tinta, local = _produto(client, "1001"), _produto(client, "2001"), _local(client)
    fornecedor = _id(client, "/api/cadastros/parceiros", "nome", "Distribuidora Beta Ltda")
    _controles(client, cimento, controla_lote=True, controla_validade=True)
    _controles(client, tinta, controla_serie=True, dias_garantia=90)
    _endereco(client, local, "A")
    doca = _endereco(client, local, "DOCA", tipo="EXPEDICAO")
    _entrar(client, cimento, 40, lote="TARDE", data_validade=str(HOJE + timedelta(days=90)))
    _entrar(client, cimento, 30, lote="CEDO", data_validade=str(HOJE + timedelta(days=15)))
    _entrar(client, tinta, 2, custo=80, series=["T-1", "T-2"])
    sep = _ok(client.post("/api/estoque/separacoes", json={
        "origem_tipo": "MANUAL", "local_id": local, "documento_ref": "Pedido balcão 55", "prioridade": 2,
        "linhas": [{"produto_id": cimento, "quantidade": 50}, {"produto_id": tinta, "quantidade": 1}]}), 201)
    linhas = sep["linhas"]
    assert [(l["lote"], l["quantidade_solicitada"]) for l in linhas if l["produto_id"] == cimento] == [
        ("CEDO", 30), ("TARDE", 20)]  # FEFO: vence primeiro, sai primeiro
    assert _saldo(client, cimento, local)["reservado"] == 50  # a ordem reserva o saldo
    cedo, tarde, t = linhas
    _erro(client.post(f"/api/estoque/separacoes/{sep['id']}/coletas", json={"coletas": [
        {"linha_id": cedo["id"], "quantidade_separada": 30}]}), "inicie a separação")
    _ok(client.post(f"/api/estoque/separacoes/{sep['id']}/iniciar"))
    _erro(client.post(f"/api/estoque/separacoes/{sep['id']}/coletas", json={"coletas": [
        {"linha_id": cedo["id"], "quantidade_separada": 30, "lote_coletado_id": tarde["lote_id"]}]}), "FEFO")
    _erro(client.post(f"/api/estoque/separacoes/{sep['id']}/coletas", json={"coletas": [
        {"linha_id": tarde["id"], "quantidade_separada": 15}]}), "motivo da falta")
    _ok(client.post(f"/api/estoque/separacoes/{sep['id']}/coletas", json={"coletas": [
        {"linha_id": cedo["id"], "quantidade_separada": 30}, {"linha_id": tarde["id"], "quantidade_separada": 20},
        {"linha_id": t["id"], "quantidade_separada": 1}]}))
    sep = _ok(client.post(f"/api/estoque/separacoes/{sep['id']}/concluir"))
    assert sep["status"] == "SEPARADA" and sep["quantidade_coletada"] == 51 and sep["tempo_coleta"] is not None
    na_doca = _ok(client.get(f"/api/estoque/enderecos/{doca['id']}"))["ocupacao"]
    assert sum(o["quantidade"] for o in na_doca if o["produto_id"] == cimento) == 50

    vol = {"tipo_caixa": "Palete", "peso": 2600, "altura": 100, "largura": 120, "comprimento": 100,
           "itens": [{"produto_id": cimento, "quantidade": 50}]}
    exp = _ok(client.post("/api/estoque/expedicoes", json={"separacao_id": sep["id"], "embalagem": "Palete PBR",
                                                           "peso_liquido": 2500, "volumes": [vol]}), 201)
    _erro(client.post(f"/api/estoque/expedicoes/{exp['id']}/fechar", json={"comprovante_conferencia": "CK-1"}),
          "volumes não conferem")
    caixa = {"tipo_caixa": "Caixa", "peso": 20, "altura": 40, "largura": 40, "comprimento": 40,
             "itens": [{"produto_id": tinta, "quantidade": 1, "series": ["T-9"]}]}
    _ok(client.put(f"/api/estoque/expedicoes/{exp['id']}", json={
        "separacao_id": sep["id"], "embalagem": "Palete PBR", "peso_liquido": 2500, "volumes": [vol, caixa]}))
    _erro(client.post(f"/api/estoque/expedicoes/{exp['id']}/fechar", json={"comprovante_conferencia": "CK-1"}),
          "T-9")
    caixa["itens"][0]["series"] = ["T-2"]
    _ok(client.put(f"/api/estoque/expedicoes/{exp['id']}", json={
        "separacao_id": sep["id"], "embalagem": "Palete PBR", "peso_liquido": 2500, "volumes": [vol, caixa]}))
    exp = _ok(client.post(f"/api/estoque/expedicoes/{exp['id']}/fechar", json={"comprovante_conferencia": "CK-1"}))
    assert exp["status"] == "FECHADA" and exp["peso_bruto"] == 2620 and exp["romaneio"].startswith("ROM-")
    assert float(exp["cubagem"]) == 1.264
    _erro(client.post(f"/api/estoque/expedicoes/{exp['id']}/entrega",
                      json={"recebedor": "Ana", "comprovante_entrega": "POD-1"}), "despachada")
    exp = _ok(client.post(f"/api/estoque/expedicoes/{exp['id']}/despachar",
                          json={"transportadora_id": fornecedor, "codigo_rastreio": "BR123"}))
    assert exp["status"] == "EXPEDIDA"
    _ok(client.post(f"/api/estoque/expedicoes/{exp['id']}/ocorrencias",
                    json={"tipo": "EM_TRANSITO", "descricao": "Saiu do centro de distribuição"}))
    exp = _ok(client.post(f"/api/estoque/expedicoes/{exp['id']}/entrega",
                          json={"recebedor": "Ana Souza", "comprovante_entrega": "POD-77"}))
    assert exp["status"] == "ENTREGUE" and [o["tipo"] for o in exp["ocorrencias"]] == ["COLETA", "EM_TRANSITO",
                                                                                        "ENTREGUE"]
    serie = next(s for s in client.get(f"/api/estoque/series?produto_id={tinta}").json() if s["numero"] == "T-2")
    assert serie["situacao"] == "EXPEDIDO" and serie["em_garantia"]


# ---- ERP-0073/0074: inventário com contagem cega, recontagem e ajuste aprovado ---------------

def test_inventario_recontagem_e_ajuste_aprovado_por_outro_usuario(client):
    outro = _segundo(client)
    _configurar_contas(client)
    produto, local = _produto(client, "1002"), _local(client)
    _entrar(client, produto, 10, custo=15)
    _erro(client.post("/api/estoque/inventarios", json={"tipo": "ROTATIVO", "plano_contagem": "Curva A",
                                                        "local_id": local}), "exige os SKUs")
    inv = _ok(client.post("/api/estoque/inventarios", json={"tipo": "ROTATIVO", "plano_contagem": "Curva A",
                                                            "local_id": local, "produtos": [produto]}), 201)
    inv = _ok(client.post(f"/api/estoque/inventarios/{inv['id']}/iniciar"))
    assert inv["status"] == "EM_CONTAGEM" and inv["cega"] and inv["itens"][0]["qtd_sistema"] is None
    item = inv["itens"][0]["id"]
    _erro(client.post(f"/api/estoque/inventarios/{inv['id']}/encerrar-contagem"), "sem contagem")
    _ok(client.post(f"/api/estoque/inventarios/{inv['id']}/contagens",
                    json={"contagens": [{"item_id": item, "quantidade": 7}]}))
    inv = _ok(client.post(f"/api/estoque/inventarios/{inv['id']}/encerrar-contagem"))
    assert inv["status"] == "EM_RECONTAGEM" and inv["itens_recontagem"] == 1
    _erro(client.post(f"/api/estoque/inventarios/{inv['id']}/contagens",
                      json={"contagens": [{"item_id": item, "quantidade": 8}]}), "outro operador")
    _ok(client.post(f"/api/estoque/inventarios/{inv['id']}/contagens", headers=outro,
                    json={"contagens": [{"item_id": item, "quantidade": 8}]}))
    inv = _ok(client.post(f"/api/estoque/inventarios/{inv['id']}/encerrar-contagem"))
    assert inv["status"] == "CONTADO" and inv["acuracidade"] == 0 and inv["itens"][0]["diferenca"] == -2
    r = _ok(client.post(f"/api/estoque/inventarios/{inv['id']}/ajuste", json={}))
    aj = r["ajuste"]
    assert aj["status"] == "EM_APROVACAO" and aj["valor_total"] == -30
    _erro(client.post(f"/api/estoque/ajustes/{aj['id']}/decidir", json={"aprovar": True}), "outro usuário")
    _erro(client.post(f"/api/estoque/ajustes/{aj['id']}/decidir", headers=outro, json={"aprovar": False}),
          "motivo da rejeição")
    aj = _ok(client.post(f"/api/estoque/ajustes/{aj['id']}/decidir", headers=outro,
                         json={"aprovar": True, "parecer": "Quebra confirmada"}))
    assert aj["status"] == "APROVADO"
    assert _saldo(client, produto, local)["quantidade"] == 8
    assert _ok(client.get(f"/api/estoque/inventarios/{inv['id']}"))["status"] == "AJUSTADO"
    lanc = _lancamentos(client, "EST_AJUSTE")
    assert len(lanc) == 1 and lanc[0]["valor"] == 30
    assert {p["tipo"]: p["conta_id"] for p in lanc[0]["partidas"]} == {
        "D": _conta(client, "6.1.07"), "C": _conta(client, "1.1.03.001")}

    # ajuste manual (sobra) com aprovação
    manual = _ok(client.post("/api/estoque/ajustes", json={"local_id": local, "motivo": "Sobra achada no depósito",
                                                           "itens": [{"produto_id": produto, "qtd_aceita": 9}]}), 201)
    assert manual["itens"][0]["qtd_sistema"] == 8 and manual["itens"][0]["diferenca"] == 1
    _ok(client.post(f"/api/estoque/ajustes/{manual['id']}/submeter"))
    _ok(client.post(f"/api/estoque/ajustes/{manual['id']}/decidir", headers=outro, json={"aprovar": True}))
    assert _saldo(client, produto, local)["quantidade"] == 9


# ---- ERP-0077: quarentena e inspeção de recebimento ----------------------------------------

def test_quarentena_bloqueia_disponivel_ate_a_inspecao(client):
    produto, local = _produto(client, "1001"), _local(client)
    plano = _ok(client.post("/api/estoque/planos-inspecao", json={
        "codigo": "cim", "descricao": "Cimento — recebimento", "amostra_percentual": 5,
        "criterios": [{"criterio": "Umidade", "unidade": "%", "maximo": 1.5},
                      {"criterio": "Peso saco", "unidade": "kg", "minimo": 49.5, "maximo": 50.5}]}), 201)
    _erro(client.post("/api/estoque/planos-inspecao", json={
        "codigo": "x", "descricao": "Plano ruim", "criterios": [{"criterio": "Cor", "minimo": 2, "maximo": 1}]}),
        "mínimo maior")
    _controles(client, produto, controla_lote=True, exige_inspecao=True, plano_inspecao_id=plano["id"])
    _endereco(client, local, "Q", tipo="QUARENTENA")
    _endereco(client, local, "A")
    ent = _entrar(client, produto, 40, lote="Q1")
    insp = ent["inspecoes"][0]
    assert insp["status"] == "PENDENTE" and float(insp["amostra"]) == 2
    s = _saldo(client, produto, local)
    assert (s["quantidade"], s["bloqueado"], s["disponivel"]) == (40, 40, 0)
    _erro(client.post("/api/estoque/reservas", json={"local_id": local, "itens": [
        {"produto_id": produto, "quantidade": 1}]}), "saldo disponível insuficiente")
    lote = _ok(client.get(f"/api/estoque/lotes/{_ok(client.get(f'/api/estoque/inspecoes/{insp['id']}'))['lote_id']}"))
    assert lote["status"] == "QUARENTENA" and lote["localizacao_atual"][0]["endereco"] == "Q-01-01-01-01"
    _erro(client.post(f"/api/estoque/lotes/{lote['id']}/situacao", json={"status": "LIBERADO"}), "inspeção")
    _erro(client.post(f"/api/estoque/inspecoes/{insp['id']}/resultado", json={"ensaios": [
        {"criterio": "Umidade", "valor_medido": 1.0}]}), "sem medição")
    insp = _ok(client.post(f"/api/estoque/inspecoes/{insp['id']}/resultado", json={"ensaios": [
        {"criterio": "Umidade", "valor_medido": 1.8}, {"criterio": "Peso saco", "valor_medido": 50}]}))
    assert insp["resultado_medicao"] == "REPROVADO" and "UMIDADE" in insp["nao_conformidade"]
    _erro(client.post(f"/api/estoque/inspecoes/{insp['id']}/decidir", json={"decisao": "LIBERAR"}),
          "ensaios reprovados")
    _erro(client.post(f"/api/estoque/inspecoes/{insp['id']}/decidir", json={"decisao": "LIBERAR_COM_DESVIO"}),
          "justificativa")
    insp = _ok(client.post(f"/api/estoque/inspecoes/{insp['id']}/decidir", json={
        "decisao": "LIBERAR_COM_DESVIO", "justificativa": "Umidade aceita pela engenharia para uso imediato"}))
    assert insp["status"] == "LIBERADA_COM_DESVIO" and insp["lote_status"] == "LIBERADO"
    s = _saldo(client, produto, local)
    assert (s["bloqueado"], s["disponivel"]) == (0, 40)
    lote = _ok(client.get(f"/api/estoque/lotes/{lote['id']}"))
    assert lote["localizacao_atual"][0]["endereco"] == "A-01-01-01-01"  # saiu da quarentena física

    # inspeção manual de lote liberado coloca em quarentena; rejeição mantém o bloqueio
    manual = _ok(client.post("/api/estoque/inspecoes", json={"lote_id": lote["id"]}), 201)
    _ok(client.post(f"/api/estoque/inspecoes/{manual['id']}/resultado",
                    json={"ensaios": [{"criterio": "Aspecto", "valor_medido": 0}]}))
    _ok(client.post(f"/api/estoque/inspecoes/{manual['id']}/decidir",
                    json={"decisao": "REJEITAR", "justificativa": "Lote empedrado após a chuva"}))
    assert _saldo(client, produto, local)["disponivel"] == 0


# ---- ERP-0078: reposição mínimo/máximo gera requisição de compra -----------------------------

def test_reposicao_ponto_de_pedido_gera_requisicao_de_compra(client):
    produto, local = _produto(client, "1002"), _local(client)
    _erro(client.post("/api/estoque/reposicao/parametros", json={
        "produto_id": produto, "local_id": local, "estoque_minimo": 10, "estoque_maximo": 10}), "maior que o mínimo")
    par = _ok(client.post("/api/estoque/reposicao/parametros", json={
        "produto_id": produto, "local_id": local, "estoque_minimo": 10, "estoque_maximo": 50, "estoque_seguranca": 5,
        "lead_time_dias": 10}), 201)
    _entrar(client, produto, 4, custo=9)
    par = _ok(client.get(f"/api/estoque/reposicao/parametros/{par['id']}"))
    assert par["disponivel"] == 4 and par["sugestao_compra"] == 46
    sugestoes = _ok(client.post("/api/estoque/reposicao/calcular"))
    assert len(sugestoes) == 1 and sugestoes[0]["qtd_sugerida"] == 46 and sugestoes[0]["necessidade"] == 6
    req = _ok(client.post("/api/estoque/reposicao/requisicao", json={"sugestoes": [sugestoes[0]["id"]]}), 201)
    compra = _ok(client.get(f"/api/compras/requisicoes/{req['requisicao_id']}"))
    assert compra["status"] == "RASCUNHO" and compra["itens"][0]["quantidade"] == 46
    assert compra["itens"][0]["produto_id"] == produto
    _erro(client.post("/api/estoque/reposicao/requisicao", json={"sugestoes": [sugestoes[0]["id"]]}), "requisitada")
    assert _ok(client.post("/api/estoque/reposicao/calcular")) == [
        s for s in client.get("/api/estoque/reposicao/sugestoes").json() if s["status"] == "PENDENTE"] == []


# ---- ERP-0079: valorização (médio, PEPS) e reavaliação aprovada e contabilizada --------------

def test_valorizacao_e_reavaliacao_auditada(client):
    outro = _segundo(client)
    _configurar_contas(client)
    produto, local = _produto(client, "1002"), _local(client)
    _entrar(client, produto, 10, custo=10)
    _entrar(client, produto, 10, custo=20)
    v = _ok(client.get(f"/api/estoque/valorizacao?produto_id={produto}&local_id={local}"))
    metodos = {m["metodo"]: m["valor"] for m in v["metodos"]}
    assert v["custo_medio"] == 15 and metodos == {"MEDIO_PONDERADO": 300, "PEPS": 300, "ULTIMA_ENTRADA": 400}
    assert len(v["camadas"]) == 2
    _erro(client.post("/api/estoque/reavaliacoes", json={"produto_id": produto, "local_id": local,
                                                         "custo_recalculado": 15, "motivo": "Sem mudança de custo"}),
          "igual ao custo médio")
    r = _ok(client.post("/api/estoque/reavaliacoes", json={"produto_id": produto, "local_id": local,
                                                           "custo_recalculado": 17.5,
                                                           "motivo": "Laudo de mercado de reposição"}), 201)
    assert r["valor_diferenca"] == 50 and r["status"] == "EM_APROVACAO"
    _erro(client.post(f"/api/estoque/reavaliacoes/{r['id']}/decidir", json={"aprovar": True}), "outro usuário")
    r = _ok(client.post(f"/api/estoque/reavaliacoes/{r['id']}/decidir", headers=outro, json={"aprovar": True}))
    assert r["status"] == "APLICADA"
    assert _saldo(client, produto, local)["custo_medio"] == 17.5
    kardex = client.get(f"/api/estoque/kardex?produto_id={produto}&local_id={local}").json()
    assert kardex[-1]["tipo"] == "R" and kardex[-1]["valor"] == 50
    lanc = _lancamentos(client, "EST_REAVALIACAO")
    assert lanc[0]["valor"] == 50
    assert {p["tipo"]: p["conta_id"] for p in lanc[0]["partidas"]}["D"] == _conta(client, "1.1.03.001")


# ---- caderno: transferência entre filiais com trânsito, conferência e recebimento -------------

def _outra_filial(client):
    from app.modules.core.models import Filial
    with SessionLocal() as db:
        origem = db.scalar(select(Filial).order_by(Filial.id))
        dados = {c.key: getattr(origem, c.key) for c in Filial.__table__.columns
                 if c.key not in ("id", "criado_em", "atualizado_em")}
        f = Filial(**{**dados, "codigo": "98", "cnpj": "11444777000161", "razao_social": "Filial Campinas"})
        db.add(f)
        db.commit()
        fid = f.id
    h = {"X-Filial-Id": str(fid)}
    local = _ok(client.post("/api/estoque/locais", headers=h, json={"codigo": "01", "descricao": "Depósito CPS"}),
                201)["id"]
    return fid, h, local


def test_transferencia_entre_filiais_com_transito_conferencia_e_falta(client):
    outro = _segundo(client)
    _configurar_contas(client)
    produto, origem = _produto(client, "1002"), _local(client)
    filial2, h2, destino = _outra_filial(client)
    _entrar(client, produto, 10, custo=10)
    _erro(client.post("/api/estoque/transferencias", json={
        "local_origem_id": origem, "filial_destino_id": 1, "local_destino_id": origem,
        "itens": [{"produto_id": produto, "quantidade": 6}]}), "mesma filial")
    t = _ok(client.post("/api/estoque/transferencias", json={
        "local_origem_id": origem, "filial_destino_id": filial2, "local_destino_id": destino,
        "itens": [{"produto_id": produto, "quantidade": 6}]}), 201)
    _erro(client.post(f"/api/estoque/transferencias/{t['id']}/autorizar"), "outro usuário")
    _ok(client.post(f"/api/estoque/transferencias/{t['id']}/autorizar", headers=outro))
    t = _ok(client.post(f"/api/estoque/transferencias/{t['id']}/expedir"))
    assert t["status"] == "EM_TRANSITO" and t["valor_transito"] == 60
    assert _saldo(client, produto, origem)["quantidade"] == 4
    assert _ok(client.get("/api/estoque/painel"))["em_transito"] == 60
    _erro(client.post(f"/api/estoque/transferencias/{t['id']}/receber", headers=h2), "conferência física")
    conf_id = t["conferencia"]["id"]
    conf = _ok(client.get(f"/api/estoque/conferencias/{conf_id}", headers=h2))
    item = conf["itens"][0]["id"]
    _ok(client.post(f"/api/estoque/conferencias/{conf_id}/contagens", headers=h2,
                    json={"contagens": [{"item_id": item, "quantidade": 5}]}))
    _ok(client.post(f"/api/estoque/conferencias/{conf_id}/contagens", headers={**outro, **h2},
                    json={"contagens": [{"item_id": item, "quantidade": 5}]}))
    _ok(client.post(f"/api/estoque/conferencias/{conf_id}/finalizar", headers=h2))
    _ok(client.post(f"/api/estoque/conferencias/{conf_id}/aceitar", headers={**outro, **h2},
                    json={"justificativa": "Um saco avariado no transporte, registrado na ocorrência"}))
    _erro(client.post(f"/api/estoque/transferencias/{t['id']}/receber"), "filial de destino")
    t = _ok(client.post(f"/api/estoque/transferencias/{t['id']}/receber", headers=h2))
    assert t["status"] == "RECEBIDA_COM_DIVERGENCIA" and t["valor_divergencia"] == 10
    assert _saldo(client, produto, destino, headers=h2)["quantidade"] == 5
    valores = sorted(l["valor"] for l in client.get("/api/contabil/lancamentos?origem=EST_TRANSFERENCIA",
                                                    headers={"X-Filial-Id": "todas"}).json())
    assert valores == [10, 50, 60]  # trânsito, recebido e falta


# ---- ERP-0065 com Compras: armazenagem do recebimento aceito sem lançar o estoque de novo --------

def test_armazenagem_do_recebimento_de_compras(client):
    produto, local = _produto(client, "1001"), _local(client)
    _endereco(client, local, "A")
    req = _ok(client.post("/api/compras/requisicoes", json={
        "titulo": "Cimento", "itens": [{"produto_id": produto, "descricao": "Cimento", "unidade": "SC",
                                        "quantidade": 30, "valor_estimado": 25}]}), 201)
    sub = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/submeter"))
    while sub["status"] == "EM_APROVACAO":
        sub = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", headers=segundo_aprovador(client), json={"observacao": "ok"}))
    fornecedor = _id(client, "/api/cadastros/parceiros", "nome", "Distribuidora Beta Ltda")
    cond = _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003")
    det = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/cotacoes", json={
        "fornecedor_id": fornecedor, "condicao_pagamento_id": cond, "prazo_entrega_dias": 5,
        "itens": [{"requisicao_item_id": sub["itens"][0]["id"], "preco_unitario": 25}]}), 201)
    _ok(client.post(f"/api/compras/requisicoes/{req['id']}/cotacoes/{det['cotacoes'][0]['id']}/vencedora"))
    oc = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/ordem",
                         json={"gerar_titulo": False, "local_id": local}), 201)["ordem_compra"]
    rec = _ok(client.post("/api/compras/recebimentos", json={"ordem_id": oc["id"], "nota_fiscal": "9001", "itens": [
        {"oc_item_id": oc["itens"][0]["id"], "quantidade_entregue": 30, "quantidade_aceita": 30, "lote": "CP-7"}]}),
        201)
    _erro(client.post("/api/estoque/entradas", json={"tipo_entrada": "RECEBIMENTO_COMPRA",
                                                     "recebimento_id": rec["id"]}), "aceito")
    _ok(client.post(f"/api/compras/recebimentos/{rec['id']}/aceitar"))
    assert _saldo(client, produto, local)["quantidade"] == 30
    pend = _ok(client.get("/api/estoque/entradas/pendentes"))
    assert [p["id"] for p in pend] == [rec["id"]]
    ent = _ok(client.post("/api/estoque/entradas", json={"tipo_entrada": "RECEBIMENTO_COMPRA",
                                                         "recebimento_id": rec["id"]}), 201)
    assert ent["linhas"][0]["lote"] == "CP-7" and ent["linhas"][0]["quantidade"] == 30
    _erro(client.post("/api/estoque/entradas", json={"tipo_entrada": "RECEBIMENTO_COMPRA",
                                                     "recebimento_id": rec["id"]}), "já tem armazenagem")
    _erro(client.post("/api/estoque/conferencias", json={"documento_tipo": "ENTRADA", "documento_id": ent["id"]}),
          "conferida no recebimento")
    _ok(client.post(f"/api/estoque/entradas/{ent['id']}/conferir"))
    ent = _ok(client.post(f"/api/estoque/entradas/{ent['id']}/armazenar"))
    assert ent["status"] == "ARMAZENADA" and ent["linhas"][0]["endereco"] == "A-01-01-01-01"
    assert _saldo(client, produto, local)["quantidade"] == 30  # não entrou duas vezes
    assert _ok(client.get("/api/estoque/entradas/pendentes")) == []
    _erro(client.post(f"/api/estoque/entradas/{ent['id']}/estornar", json={"motivo": "teste de estorno"}),
          "recebimento em compras")
    lote = _ok(client.get(f"/api/estoque/lotes?q=CP-7"))[0]
    rastro = _ok(client.get(f"/api/estoque/lotes/{lote['id']}"))["rastreio"]["origem"]
    assert rastro["recebimento_id"] == rec["id"] and rastro["fornecedor"] == "Distribuidora Beta Ltda"


# ---- ERP-0063: painel ----------------------------------------------------------------------

def test_painel_de_estoque(client):
    produto, local = _produto(client, "1001"), _local(client)
    _controles(client, produto, controla_lote=True, controla_validade=True)
    _entrar(client, produto, 10, lote="V1", data_validade=str(HOJE + timedelta(days=10)))
    _ok(client.post("/api/estoque/reservas", json={"local_id": local, "itens": [{"produto_id": produto,
                                                                                 "quantidade": 3}]}), 201)
    p = _ok(client.get("/api/estoque/painel"))
    assert (p["saldo_fisico"], p["saldo_reservado"], p["saldo_disponivel"]) == (10, 3, 7)
    assert p["valor_estoque"] == 200 and p["valor_30_dias"] == 0 and p["itens_vencendo"] == 1
    assert {k["indicador"] for k in p["kpis"]} >= {"Valor do estoque", "Lotes vencendo",
                                                   "Acuracidade de inventário (%)"}
    # sem permissão não vê o painel
    _ok(client.post("/api/usuarios", json={"nome": "Sem estoque", "email": "semest@erp.local", "senha": "Teste@1234",
                                          "trocar_senha": False}), 201)
    token = client.post("/api/auth/login", data={"username": "semest@erp.local", "password": "Teste@1234"}).json()
    assert client.get("/api/estoque/painel", headers={"Authorization": f"Bearer {token['access_token']}"}
                      ).status_code == 403


# ---- disponível a prometer (interface do comercial) ------------------------------------------

def test_disponivel_a_prometer_soma_livre_e_compras_previstas(client):
    produto, local = _produto(client, "1002"), _local(client)
    _entrar(client, produto, 10, custo=10)
    _ok(client.post("/api/estoque/reservas", json={"local_id": local, "itens": [
        {"produto_id": produto, "quantidade": 6}]}), 201)
    req = _ok(client.post("/api/compras/requisicoes", json={
        "titulo": "Reposição", "itens": [{"produto_id": produto, "descricao": "Reposição", "unidade": "UN",
                                          "quantidade": 30, "valor_estimado": 10}]}), 201)
    sub = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/submeter"))
    while sub["status"] == "EM_APROVACAO":
        sub = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/aprovar", headers=segundo_aprovador(client), json={"observacao": "ok"}))
    det = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/cotacoes", json={
        "fornecedor_id": _id(client, "/api/cadastros/parceiros", "nome", "Distribuidora Beta Ltda"),
        "condicao_pagamento_id": _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003"),
        "prazo_entrega_dias": 5, "itens": [{"requisicao_item_id": sub["itens"][0]["id"], "preco_unitario": 10}]}), 201)
    _ok(client.post(f"/api/compras/requisicoes/{req['id']}/cotacoes/{det['cotacoes'][0]['id']}/vencedora"))
    oc = _ok(client.post(f"/api/compras/requisicoes/{req['id']}/ordem",
                         json={"gerar_titulo": False, "local_id": local}), 201)["ordem_compra"]
    from app.modules.compras.models_p2p import OrdemCompraItem
    with SessionLocal() as db:
        db.execute(update(OrdemCompraItem).where(OrdemCompraItem.id == oc["itens"][0]["id"])
                   .values(data_prevista=HOJE + timedelta(days=5)))
        db.commit()

    hoje = _ok(client.get(f"/api/estoque/disponivel-a-prometer?produto_id={produto}&local_id={local}"))
    assert (hoje["fisico"], hoje["reservado"], hoje["disponivel"], hoje["compras_previstas"], hoje["atp"]) == \
        (10, 6, 4, 0, 4)  # a compra só chega daqui a 5 dias
    adiante = _ok(client.get(f"/api/estoque/disponivel-a-prometer?produto_id={produto}&local_id={local}"
                             f"&data={HOJE + timedelta(days=5)}"))
    assert (adiante["compras_previstas"], adiante["atp"]) == (30, 34)
    assert client.get(f"/api/estoque/disponivel-a-prometer?produto_id={produto}&local_id=999").status_code == 404


def test_parametros_padrao_criados_ao_mesmo_tempo_nao_derrubam_a_consulta(client):
    """Duas requisições na primeira consulta criavam o padrão juntas e a segunda caía em 500 (chave repetida)."""
    from app.modules.estoque import nucleo
    from app.modules.estoque.models_wms import ParametroEstoque
    coligada = _ok(client.get("/api/auth/me"))["coligada"]["id"]
    with SessionLocal() as outra:  # a "outra requisição" grava o padrão primeiro
        outra.execute(ParametroEstoque.__table__.delete())
        outra.commit()
        nucleo.parametros(outra, coligada)
        outra.commit()
    with SessionLocal() as db:  # esta ainda não via a linha quando consultou
        original, chamadas = db.get, []

        def get_atrasado(modelo, chave, **kw):
            chamadas.append(chave)
            return None if len(chamadas) == 1 else original(modelo, chave, **kw)

        db.get = get_atrasado
        p = nucleo.parametros(db, coligada)
        assert (p.coligada_id, p.dias_reserva_padrao, p.dias_alerta_validade) == (coligada, 7, 30)
        db.commit()
    assert _ok(client.get("/api/estoque/parametros"))["dias_reserva_padrao"] == 7
