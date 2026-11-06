"""Logística: frete por tabela, ordem com entrega parcial, romaneio, rastreio, POD assinado, roteirização,
containers, consolidação, ocorrências, custos e indicadores (ERP-0080 a ERP-0091)."""
from datetime import date, datetime, timedelta

from app.common import mod11_chave

HOJE = date.today()
L = "/api/logistica"


def _id(client, path, campo, valor):
    return next(x["id"] for x in client.get(path).json() if x[campo] == valor)


def _cnpj(base: str) -> str:
    def dv(d, pesos):
        r = sum(int(a) * b for a, b in zip(d, pesos)) % 11
        return "0" if r < 2 else str(11 - r)
    d = base + dv(base, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return d + dv(d, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])


def _transportadora(client, nome, base):
    r = client.post("/api/cadastros/parceiros", json={
        "nome": nome, "cpf_cnpj": _cnpj(base), "tipo_pessoa": "J", "uf": "SP", "cidade": "São Paulo",
        "codigo_ibge": "3550308", "eh_cliente": True, "eh_fornecedor": True})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _peso(client, codigo, peso):
    pid = _id(client, "/api/cadastros/produtos", "codigo", codigo)
    p = client.get(f"/api/cadastros/produtos/{pid}").json()
    r = client.put(f"/api/cadastros/produtos/{pid}", json={**p, "peso_bruto": peso, "peso_liquido": peso})
    assert r.status_code == 200, r.text
    return pid


def _pedido(client, cliente, produto, qtd):
    tipo = _id(client, "/api/movimentos/tipos", "codigo", "2.1.01")
    cond = _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003")
    r = client.post("/api/movimentos", json={"tipo_id": tipo, "parceiro_id": cliente, "condicao_pagamento_id": cond,
                                             "itens": [{"produto_id": produto, "quantidade": qtd}]})
    assert r.status_code == 201, r.text
    return r.json()


def _tabela(client, transp, faixas, **extra):
    corpo = {"transportadora_id": transp, "descricao": f"Tabela {transp}", "uf_origem": "SP", "uf_destino": "SP",
             "vigencia_inicio": str(HOJE - timedelta(days=30)), "prazo_dias": 3, "frete_minimo": 50,
             "ad_valorem_percentual": 0.3, "gris_percentual": 0.1, "pedagio_fracao_100kg": 5, "excedente_kg": 0.3,
             "faixas": faixas, **extra}
    r = client.post(f"{L}/tabelas-frete", json=corpo)
    assert r.status_code == 201, r.text
    return r.json()


def _chave_cte(cnpj: str, numero: int) -> str:
    corpo = f"35{HOJE:%y%m}{cnpj}57001{numero:09d}1{numero:08d}"
    return corpo + str(mod11_chave(corpo))


def _outro_usuario(client):
    r = client.post("/api/usuarios", json={"nome": "Analista Fretes", "email": "fretes@erp.local",
                                           "senha": "Teste@1234", "admin": True, "trocar_senha": False})
    assert r.status_code == 201, r.text
    r = client.post("/api/auth/login", data={"username": "fretes@erp.local", "password": "Teste@1234"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _contratada(client, transp):
    """Tabela barata + cara, contratação cotada e contratada pela mais barata."""
    _tabela(client, transp, [{"peso_ate": 100, "valor": 80}, {"peso_ate": 500, "valor": 200}])
    cara = _transportadora(client, "Transportes Caro Ltda", "987654320002")
    _tabela(client, cara, [{"peso_ate": 1000, "valor": 900}])
    r = client.post(f"{L}/contratacoes", json={
        "origem": "CD São Paulo", "destino": "Campinas", "uf_origem": "SP", "uf_destino": "SP", "peso_estimado": 300,
        "volume_estimado": 0.5, "valor_mercadoria": 10000, "data_coleta": str(HOJE)})
    assert r.status_code == 201, r.text
    c = client.post(f"{L}/contratacoes/{r.json()['id']}/cotar").json()
    assert c["estado"] == "COTADA" and len(c["cotacoes"]) == 2
    return c


# ---- ERP-0081 ---------------------------------------------------------------------------------------

def test_contratacao_de_frete_cota_pelas_tabelas_e_contrata(client):
    transp = _transportadora(client, "Rápido Paulista Ltda", "987654320001")
    c = _contratada(client, transp)
    barata = min(c["cotacoes"], key=lambda x: x["preco"])
    # 300 kg reais × 0,5 m³ (150 kg cubados) → faixa até 500 kg (200) + ad valorem 30 + GRIS 10 + pedágio 3×5
    assert barata["preco"] == 255 and barata["transportadora_id"] == transp
    assert {x["nome"] for x in barata["componentes"]} == {"FRETE PESO", "AD VALOREM", "GRIS", "PEDAGIO"}
    cara = max(c["cotacoes"], key=lambda x: x["preco"])
    r = client.post(f"{L}/contratacoes/{c['id']}/contratar", json={"cotacao_id": cara["id"]})
    assert r.status_code == 422 and "menor preço" in r.json()["detail"]
    r = client.post(f"{L}/contratacoes/{c['id']}/contratar", json={"cotacao_id": barata["id"]})
    assert r.status_code == 200, r.text
    feito = r.json()
    assert feito["estado"] == "CONTRATADA" and feito["valor_frete"] == 255 and feito["transportadora_id"] == transp
    assert date.fromisoformat(feito["data_prevista"]) >= HOJE + timedelta(days=3)  # 3 dias úteis
    # simulação de frete mínimo
    tab = next(t for t in client.get(f"{L}/tabelas-frete").json() if t["transportadora_id"] == transp)
    sim = client.post(f"{L}/tabelas-frete/{tab['id']}/simular", json={"peso": 1}).json()
    assert sim["total"] == 85  # faixa até 100 kg (80) + 1 fração de pedágio (5), acima do mínimo
    sim = client.post(f"{L}/tabelas-frete/{tab['id']}/simular", json={"peso": 700}).json()
    assert sim["total"] == 200 + 200 * 0.3 + 7 * 5  # excedente de 200 kg a R$ 0,30 sobre a última faixa


def test_contratacao_sem_tabela_e_seguro_obrigatorio(client):
    r = client.post(f"{L}/contratacoes", json={
        "origem": "SP", "destino": "Manaus", "uf_origem": "SP", "uf_destino": "AM", "peso_estimado": 100,
        "volume_estimado": 1, "valor_mercadoria": 60000, "data_coleta": str(HOJE)})
    assert r.status_code == 422 and "apólice" in r.json()["detail"]
    r = client.post(f"{L}/contratacoes", json={
        "origem": "SP", "destino": "Manaus", "uf_origem": "SP", "uf_destino": "AM", "peso_estimado": 100,
        "volume_estimado": 1, "valor_mercadoria": 1000, "data_coleta": str(HOJE)})
    r = client.post(f"{L}/contratacoes/{r.json()['id']}/cotar")
    assert r.status_code == 422 and "Nenhuma tabela de frete vigente" in r.json()["detail"]


# ---- ERP-0082, 0084, 0085, 0089 ------------------------------------------------------------------------

def _ordem_despachada(client):
    transp = _transportadora(client, "Rápido Paulista Ltda", "987654320001")
    c = _contratada(client, transp)
    barata = min(c["cotacoes"], key=lambda x: x["preco"])
    client.post(f"{L}/contratacoes/{c['id']}/contratar", json={"cotacao_id": barata["id"]})
    cimento = _peso(client, "1001", 50)
    alfa = _id(client, "/api/cadastros/parceiros", "nome", "Construtora Alfa Ltda")
    pedido = _pedido(client, alfa, cimento, 100)
    r = client.post(f"{L}/ordens", json={"contratacao_id": c["id"], "veiculo_placa": "abc1d23",
                                         "motorista_nome": "José Motorista", "motorista_cpf": "52998224725",
                                         "capacidade_kg": 5000})
    assert r.status_code == 201, r.text
    o = r.json()
    assert o["transportadora_id"] == transp and o["valor_frete_previsto"] == 255 and o["veiculo_placa"] == "ABC1D23"
    item = pedido["itens"][0]["id"]
    r = client.post(f"{L}/ordens/{o['id']}/documentos", json={
        "movimento_id": pedido["id"], "volumes": 2, "janela_inicio": "08:00", "janela_fim": "12:00",
        "itens": [{"movimento_item_id": item, "quantidade": 60}]})
    assert r.status_code == 201, r.text
    o = r.json()
    assert o["paradas"][0]["peso"] == 3000 and o["paradas"][0]["itens"][0]["quantidade"] == 60
    return o, pedido, transp


def test_ordem_romaneio_rastreio_e_pod_com_entrega_parcial(client):
    o, pedido, transp = _ordem_despachada(client)
    item = pedido["itens"][0]["id"]
    saldo = client.get(f"{L}/saldo-entrega/{pedido['id']}").json()["itens"][0]["saldo"]
    assert saldo == 40
    # entrega parcial não pode passar do saldo
    r = client.post(f"{L}/ordens/{o['id']}/documentos", json={
        "movimento_id": pedido["id"], "itens": [{"movimento_item_id": item, "quantidade": 50}]})
    assert r.status_code == 422 and "saldo a entregar" in r.json()["detail"]

    # romaneio: expedição só depois de conferir todos os volumes, com lacre e assinatura
    rom = client.post(f"{L}/romaneios", json={"ordem_id": o["id"]}).json()
    assert rom["total_volumes"] == 2 and rom["peso_bruto"] == 3000
    assert client.post(f"{L}/ordens/{o['id']}/despachar").status_code == 422  # romaneio aberto
    r = client.post(f"{L}/romaneios/{rom['id']}/fechar", json={"conferente": "Ana", "assinatura": "data:ana", "lacre": "L123"})
    assert r.status_code == 422 and "sem conferência" in r.json()["detail"]
    for v in rom["volumes"]:
        assert client.post(f"{L}/romaneios/{rom['id']}/conferir", json={"etiqueta": v["etiqueta"]}).status_code == 200
    assert client.post(f"{L}/romaneios/{rom['id']}/conferir", json={"etiqueta": rom["volumes"][0]["etiqueta"]}).status_code == 422
    client.post(f"{L}/romaneios/{rom['id']}/fechar", json={"conferente": "Ana", "assinatura": "data:ana", "lacre": "L123"})
    r = client.post(f"{L}/romaneios/{rom['id']}/expedir")
    assert r.status_code == 200 and r.json()["estado"] == "EXPEDIDO", r.text
    ordem = client.get(f"{L}/ordens/{o['id']}").json()
    assert ordem["estado"] == "EM_TRANSITO" and ordem["eventos"][0]["status"] == "EM_TRANSITO"

    # rastreio: eventos em ordem cronológica
    r = client.post(f"{L}/ordens/{o['id']}/eventos", json={"status": "CHEGADA_UNIDADE", "local": "Jundiaí/SP"})
    assert r.status_code == 201, r.text
    r = client.post(f"{L}/ordens/{o['id']}/eventos", json={"status": "EM_TRANSITO", "local": "Jundiaí/SP",
                                                           "data_hora": (datetime.now() - timedelta(days=2)).isoformat()})
    assert r.status_code == 422 and "anterior" in r.json()["detail"]
    trk = client.get(f"{L}/rastreamento", params={"codigo": o["codigo_rastreio"]}).json()
    assert trk[0]["ultimo_local"] == "Jundiaí/SP"

    # POD: documento do recebedor válido, aceite parcial exige ocorrência
    parada = ordem["paradas"][0]
    ie = parada["itens"][0]["id"]
    pod = {"recebedor_nome": "Carlos Almoxarife", "recebedor_documento": "11111111111", "assinatura": "data:image/png;base64,AAA",
           "itens": [{"item_id": ie, "quantidade_entregue": 60, "quantidade_aceita": 55, "ocorrencia": "5 sacos rasgados"}]}
    r = client.post(f"{L}/paradas/{parada['id']}/comprovante", json=pod)
    assert r.status_code == 422 and "Documento do recebedor" in r.json()["detail"]
    r = client.post(f"{L}/paradas/{parada['id']}/comprovante", json={**pod, "recebedor_documento": "529.982.247-25",
                                                                      "latitude": -22.9})
    assert r.status_code == 422 and "consentimento" in r.json()["detail"]
    r = client.post(f"{L}/paradas/{parada['id']}/comprovante", json={**pod, "recebedor_documento": "529.982.247-25"})
    assert r.status_code == 201, r.text
    comp = r.json()
    assert comp["status"] == "ENTREGUE_PARCIAL" and len(comp["hash_conteudo"]) == 64
    assert client.get(f"{L}/comprovantes/{comp['id']}/verificar").json()["integro"] is True
    assert client.get(f"{L}/ordens/{o['id']}").json()["estado"] == "ENTREGUE_PARCIAL"
    # recusado/avariado volta ao saldo a entregar: 100 − 55 aceitos
    assert client.get(f"{L}/saldo-entrega/{pedido['id']}").json()["itens"][0]["saldo"] == 45
    # segundo POD para a mesma parada é recusado
    assert client.post(f"{L}/paradas/{parada['id']}/comprovante", json=pod).status_code == 422


def test_ordem_exige_veiculo_e_mdfe_na_frota_propria_interestadual(client):
    cimento = _peso(client, "1001", 50)
    client.put("/api/fiscal/aliquotas-uf", json={"uf": "AM", "aliquota_interna": 20, "fcp": 0})
    r = client.post("/api/cadastros/parceiros", json={
        "nome": "Cliente Manaus Ltda", "cpf_cnpj": _cnpj("987654320003"), "tipo_pessoa": "J", "uf": "AM",
        "cidade": "Manaus", "codigo_ibge": "1302603", "eh_cliente": True})
    pedido = _pedido(client, r.json()["id"], cimento, 10)
    o = client.post(f"{L}/ordens", json={}).json()
    client.post(f"{L}/ordens/{o['id']}/documentos", json={"movimento_id": pedido["id"]})
    r = client.post(f"{L}/ordens/{o['id']}/despachar")
    assert r.status_code == 422 and "veículo e motorista" in r.json()["detail"]
    client.put(f"{L}/ordens/{o['id']}", json={"veiculo_placa": "ABC1234", "motorista_nome": "João"})
    r = client.post(f"{L}/ordens/{o['id']}/despachar")
    assert r.status_code == 422 and "MDF-e" in r.json()["detail"]
    r = client.post(f"{L}/ordens/{o['id']}/documentos-fiscais", json={"chave_mdfe": "123"})
    assert r.status_code == 422 and "MDF-e inválida" in r.json()["detail"]
    corpo = f"35{HOJE:%y%m}11222333000181580010000000011{1:08d}"
    r = client.post(f"{L}/ordens/{o['id']}/documentos-fiscais", json={"chave_mdfe": corpo + str(mod11_chave(corpo))})
    assert r.status_code == 200, r.text
    assert client.post(f"{L}/ordens/{o['id']}/despachar").json()["estado"] == "EM_TRANSITO"


# ---- ERP-0083 -----------------------------------------------------------------------------------------

def test_roteirizacao_sequencia_por_janela_capacidade_e_aprovacao(client):
    cimento = _peso(client, "1001", 50)
    alfa = _id(client, "/api/cadastros/parceiros", "nome", "Construtora Alfa Ltda")
    maria = _id(client, "/api/cadastros/parceiros", "nome", "Maria da Silva")
    p1, p2 = _pedido(client, alfa, cimento, 10), _pedido(client, maria, cimento, 4)
    corpo = {"data": str(HOJE + timedelta(days=1)), "centro_distribuicao": "CD São Paulo", "cd_latitude": -23.55,
             "cd_longitude": -46.63, "hora_saida": "08:00", "capacidade_kg": 600, "paradas": [
                 {"movimento_id": p2["id"], "latitude": -23.96, "longitude": -46.33, "janela_inicio": "08:00",
                  "janela_fim": "08:30"},
                 {"movimento_id": p1["id"], "latitude": -22.90, "longitude": -47.06}]}
    r = client.post(f"{L}/roteiros", json=corpo)
    assert r.status_code == 201, r.text
    rot = r.json()
    assert rot["peso_total"] == 700
    r = client.post(f"{L}/roteiros/{rot['id']}/otimizar")
    assert r.status_code == 422 and "capacidade" in r.json()["detail"]
    client.put(f"{L}/roteiros/{rot['id']}", json={**corpo, "capacidade_kg": 1000})
    rot = client.post(f"{L}/roteiros/{rot['id']}/otimizar").json()
    assert rot["estado"] == "SUGERIDO" and rot["distancia_prevista_km"] > 200
    seq = {p["movimento_id"]: p for p in rot["paradas"]}
    # Santos não chega até 08:30: Campinas (viável) vai primeiro e Santos fica fora da janela
    assert seq[p1["id"]]["sequencia"] == 1 and seq[p2["id"]]["dentro_janela"] is False
    r = client.post(f"{L}/roteiros/{rot['id']}/aprovar", json={})
    assert r.status_code == 422 and "fora da janela" in r.json()["detail"]
    r = client.post(f"{L}/roteiros/{rot['id']}/aprovar", json={"justificativa": "Cliente aceita entrega à tarde"})
    assert r.json()["estado"] == "APROVADO"
    r = client.post(f"{L}/roteiros/{rot['id']}/gerar-ordem", json={"veiculo_placa": "XYZ9A88", "motorista_nome": "Rui"})
    assert r.status_code == 201, r.text
    ordem = r.json()
    assert [p["movimento_id"] for p in ordem["paradas"]] == [p1["id"], p2["id"]] and ordem["roteiro_id"] == rot["id"]
    assert client.get(f"{L}/roteiros/{rot['id']}").json()["estado"] == "PROGRAMADO"


# ---- ERP-0086 -----------------------------------------------------------------------------------------

def test_container_codigo_iso_capacidade_e_liberacao(client):
    forn = _id(client, "/api/cadastros/parceiros", "nome", "Distribuidora Beta Ltda")
    cimento = _peso(client, "1001", 50)
    base = {"tipo": "20DC", "fornecedor_id": forn, "porto_embarque": "Xangai", "porto_destino": "Santos",
            "etd": str(HOJE), "eta": str(HOJE + timedelta(days=35))}
    r = client.post(f"{L}/containers", json={**base, "codigo": "CSQU3054384"})
    assert r.status_code == 422 and "ISO 6346" in r.json()["detail"]
    r = client.post(f"{L}/containers", json={**base, "codigo": "CSQU3054383"})
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["capacidade_kg"] == 28200
    r = client.post(f"{L}/containers/{c['id']}/cargas", json={"produto_id": cimento, "quantidade": 600, "referencia_oc": "OC-1"})
    assert r.status_code == 422 and "capacidade" in r.json()["detail"]
    r = client.post(f"{L}/containers/{c['id']}/cargas", json={"produto_id": cimento, "quantidade": 282, "volume_m3": 16.6})
    assert r.json()["ocupacao_peso"] == 50 and r.json()["ocupacao_volume"] == 50
    for s in ("EMBARCADO", "EM_TRANSITO", "NO_PORTO"):
        assert client.post(f"{L}/containers/{c['id']}/status", json={"status": s}).status_code == 200
    r = client.post(f"{L}/containers/{c['id']}/status", json={"status": "LIBERADO"})
    assert r.status_code == 422 and "DI" in r.json()["detail"]
    r = client.post(f"{L}/containers/{c['id']}/status", json={"status": "LIBERADO", "numero_di": "26/1234567-8"})
    assert r.json()["status"] == "LIBERADO"
    assert len(client.get(f"{L}/containers/{c['id']}").json()["eventos"]) == 4
    assert client.get(f"{L}/painel").json()["containers_em_transito"] == 0


# ---- ERP-0087 -----------------------------------------------------------------------------------------

def test_consolidacao_mesmo_destino_rateio_e_programacao(client):
    cimento = _peso(client, "1001", 50)
    alfa = _id(client, "/api/cadastros/parceiros", "nome", "Construtora Alfa Ltda")
    maria = _id(client, "/api/cadastros/parceiros", "nome", "Maria da Silva")
    p1, p2, p3 = _pedido(client, alfa, cimento, 30), _pedido(client, alfa, cimento, 10), _pedido(client, maria, cimento, 5)
    c = client.post(f"{L}/consolidacoes", json={"origem": "CD São Paulo", "destino_uf": "SP", "destino_cidade": "Campinas",
                                                "capacidade_kg": 2500}).json()
    for p in (p1, p2):
        assert client.post(f"{L}/consolidacoes/{c['id']}/pedidos", json={"movimento_id": p["id"]}).status_code == 201
    r = client.post(f"{L}/consolidacoes/{c['id']}/pedidos", json={"movimento_id": p3["id"]})
    assert r.status_code == 422 and "destino diferente" in r.json()["detail"]
    c = client.post(f"{L}/consolidacoes/{c['id']}/fechar", json={"custo_total": 400}).json()
    assert c["estado"] == "FECHADA" and sorted(i["custo_rateado"] for i in c["itens"]) == [100, 300]
    r = client.post(f"{L}/consolidacoes/{c['id']}/programar", json={"veiculo_placa": "ABC1234", "motorista_nome": "Rui"})
    assert r.status_code == 201, r.text
    assert len(r.json()["paradas"]) == 2 and r.json()["valor_frete_previsto"] == 400
    assert client.get(f"{L}/saldo-entrega/{p1['id']}").json()["itens"][0]["saldo"] == 0


# ---- ERP-0088 -----------------------------------------------------------------------------------------

def test_ocorrencia_avaria_tratativa_e_cobranca_da_transportadora(client):
    o, _, transp = _ordem_despachada(client)
    client.post(f"{L}/ordens/{o['id']}/despachar")
    antes = client.get(f"{L}/ordens/{o['id']}").json()
    base = {"ordem_id": o["id"], "parada_id": o["paradas"][0]["id"], "tipo": "AVARIA", "local": "Rod. Bandeirantes km 40",
            "descricao": "Carga molhada por lona rasgada", "impacto_prazo_horas": 48, "valor_prejuizo": 250,
            "cobrar_transportadora": True}
    r = client.post(f"{L}/ocorrencias", json=base)
    assert r.status_code == 422 and "foto" in r.json()["detail"]
    oc = client.post(f"{L}/ocorrencias", json={**base, "foto": "data:image/jpeg;base64,BBB"}).json()
    depois = client.get(f"{L}/ordens/{o['id']}").json()
    assert date.fromisoformat(depois["paradas"][0]["previsao"]) == \
        date.fromisoformat(antes["paradas"][0]["previsao"]) + timedelta(days=2)
    assert depois["ocorrencias_abertas"] == 1 and depois["eventos"][0]["status"] == "OCORRENCIA"
    oc = client.post(f"{L}/ocorrencias/{oc['id']}/acoes", json={"responsavel": "Transportadora", "acao": "Reembalar e reenviar",
                                                                "prazo": str(HOJE + timedelta(days=1))}).json()
    assert oc["estado"] == "EM_TRATATIVA"
    r = client.post(f"{L}/ocorrencias/{oc['id']}/resolver", json={"solucao": "Mercadoria substituída"})
    assert r.status_code == 422 and "pendente" in r.json()["detail"]
    client.post(f"{L}/ocorrencias/{oc['id']}/acoes/{oc['acoes'][0]['id']}/concluir")
    oc = client.post(f"{L}/ocorrencias/{oc['id']}/resolver", json={"solucao": "Mercadoria substituída"}).json()
    assert oc["estado"] == "RESOLVIDA" and oc["titulo_id"]
    t = client.get(f"/api/financeiro/titulos/{oc['titulo_id']}").json()
    assert t["tipo"] == "RECEBER" and t["valor"] == 250 and t["parceiro_id"] == transp


# ---- ERP-0090, 0080, 0091 ---------------------------------------------------------------------------

def test_custo_de_frete_divergencia_segregacao_rateio_e_indicadores(client):
    o, pedido, transp = _ordem_despachada(client)
    cnpj = client.get(f"/api/cadastros/parceiros/{transp}").json()["cpf_cnpj"]
    base = {"ordem_id": o["id"], "transportadora_id": transp, "numero_cte": "77", "emissao": str(HOJE),
            "vencimento": str(HOJE + timedelta(days=15)), "valor_frete": 280, "pedagio": 15}
    r = client.post(f"{L}/custos", json={**base, "chave_cte": "3" * 44})
    assert r.status_code == 422 and "CT-e inválida" in r.json()["detail"]
    r = client.post(f"{L}/custos", json={**base, "chave_cte": _chave_cte(cnpj, 77)})
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["total"] == 295 and c["divergencia"] == 40 and c["rateios"][0]["percentual"] == 100
    r = client.post(f"{L}/custos/{c['id']}/aprovar")
    assert r.status_code == 422 and "tolerância" in r.json()["detail"]
    client.put(f"{L}/custos/{c['id']}", json={**{k: v for k, v in base.items() if k not in ("ordem_id", "transportadora_id",
                                                                                              "numero_cte", "emissao")},
                                              "justificativa_divergencia": "Reentrega cobrada"})
    r = client.post(f"{L}/custos/{c['id']}/aprovar")
    assert r.status_code == 422 and "quem lançou" in r.json()["detail"]
    r = client.post(f"{L}/custos/{c['id']}/aprovar", headers=_outro_usuario(client))
    assert r.status_code == 200, r.text
    c = r.json()
    t = client.get(f"/api/financeiro/titulos/{c['titulo_id']}").json()
    assert t["tipo"] == "PAGAR" and t["valor"] == 295 and t["origem"] == "LOGISTICA"
    assert client.post(f"{L}/custos", json={**base, "chave_cte": _chave_cte(cnpj, 77)}).status_code == 422  # CT-e repetido

    # entrega no prazo e completa: OTIF 100% e custo por kg
    client.post(f"{L}/ordens/{o['id']}/despachar")
    ordem = client.get(f"{L}/ordens/{o['id']}").json()
    client.post(f"{L}/paradas/{ordem['paradas'][0]['id']}/comprovante", json={
        "recebedor_nome": "Carlos", "recebedor_documento": "52998224725", "imagem_comprovante": "data:canhoto"})
    fim = date.fromisoformat(ordem["paradas"][0]["previsao"])
    ind = client.get(f"{L}/indicadores", params={"inicio": str(HOJE), "fim": str(fim)}).json()
    assert ind["entregas_totais"] == 1 and ind["otif"] == 100 and ind["custo_frete"] == 295
    assert ind["custo_por_kg"] == round(295 / 3000, 4) and ind["por_transportadora"][0]["transportadora_id"] == transp
    assert any(s["metrica"] == "otif" for s in ind["series"])
    r = client.get(f"{L}/indicadores", params={"inicio": str(fim), "fim": str(HOJE - timedelta(days=1))})
    assert r.status_code == 422 and "Período inválido" in r.json()["detail"]
    painel = client.get(f"{L}/painel").json()
    assert painel["entregas_atrasadas"] == 0 and {k["metrica"] for k in painel["kpis"]} >= {"OTIF (%)", "Custo de frete"}


# ---- claude-2 — correções achadas na carga de dados de teste ------------------------------------------

def test_transportadora_aquaviaria_atende_maritimo_e_cabotagem_e_multimodal_atende_todos():
    from app.modules.logistica.models_rotas import opera_modal
    assert opera_modal("AQUAVIARIO", "MARITIMO") and opera_modal("AQUAVIARIO", "CABOTAGEM")
    assert opera_modal("RODOVIARIO,MULTIMODAL", "AEREO") and opera_modal("RODOVIARIO", "RODOVIARIO")
    assert not opera_modal("RODOVIARIO", "MARITIMO") and not opera_modal("AQUAVIARIO", "AEREO")


def test_ocorrencia_cobrando_transportadora_que_nao_e_cliente_avisa_no_registro(client):
    o, _, transp = _ordem_despachada(client)
    client.post(f"{L}/ordens/{o['id']}/despachar")
    p = client.get(f"/api/cadastros/parceiros/{transp}").json()
    r = client.put(f"/api/cadastros/parceiros/{transp}", json={**p, "eh_cliente": False})
    assert r.status_code == 200, r.text
    base = {"ordem_id": o["id"], "tipo": "ATRASO", "local": "Posto fiscal de Registro", "descricao": "Caminhão retido na balança",
            "valor_prejuizo": 120}
    r = client.post(f"{L}/ocorrencias", json={**base, "cobrar_transportadora": True})
    assert r.status_code == 422 and "também como cliente" in r.json()["detail"]
    assert client.post(f"{L}/ocorrencias", json=base).status_code == 201
