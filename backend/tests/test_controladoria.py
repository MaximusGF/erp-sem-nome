"""Controladoria: orçamento × realizado, propostas, remanejamento, forecast, rentabilidade, CAPEX, rateio e metas."""
from datetime import date

from app.common import ultimo_dia_mes

HOJE = date.today()
COMP = f"{HOJE:%Y-%m}"


def _outro_aprovador(client):
    r = client.post("/api/usuarios", json={"nome": "Controller", "email": "controller@erp.local",
                                           "senha": "Teste@1234", "admin": True, "trocar_senha": False})
    assert r.status_code == 201, r.text
    r = client.post("/api/auth/login", data={"username": "controller@erp.local", "password": "Teste@1234"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _natureza(client, codigo):
    return next(n["id"] for n in client.get("/api/cadastros/naturezas").json() if n["codigo"] == codigo)


def _centro(client, codigo):
    r = client.post("/api/contabil/centros-custo", json={"codigo": codigo, "descricao": f"Centro {codigo}"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _conta(client, codigo):
    return next(c["id"] for c in client.get("/api/contabil/contas").json() if c["codigo"] == codigo)


def _versao(client, codigo="ORC", **extra):
    r = client.post("/api/controladoria/versoes", json={"ano": HOJE.year, "codigo": codigo,
                                                        "descricao": f"Orçamento {codigo}", **extra})
    assert r.status_code == 201, r.text
    return r.json()


def _titulo(client, natureza, centro, valor, numero):
    fornecedor = client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()[0]
    r = client.post("/api/financeiro/titulos", json={
        "tipo": "PAGAR", "numero": numero, "parceiro_id": fornecedor["id"], "emissao": str(HOJE),
        "vencimento": str(HOJE), "valor": valor, "natureza_id": natureza, "centro_custo_id": centro})
    assert r.status_code == 201, r.text
    return r.json()


def test_orcado_realizado_comprometido_e_remanejamento_limitado(client):
    adm, nat = _centro(client, "ADM"), _natureza(client, "2.02")
    v = _versao(client)
    r = client.put(f"/api/controladoria/versoes/{v['id']}/linhas", json=[
        {"natureza_id": nat, "centro_custo_id": adm, "mes": HOJE.month, "valor": 1000},
        {"natureza_id": nat, "centro_custo_id": adm, "mes": 12 if HOJE.month < 12 else 1, "valor": 200}])
    assert r.status_code == 200, r.text
    pago = _titulo(client, nat, adm, 300, "CTL-1")
    conta = client.get("/api/financeiro/contas").json()[0]
    r = client.post(f"/api/financeiro/titulos/{pago['id']}/baixas", json={"conta_bancaria_id": conta["id"], "valor": 300})
    assert r.status_code == 201, r.text
    _titulo(client, nat, adm, 200, "CTL-2")

    acomp = client.get(f"/api/controladoria/versoes/{v['id']}/acompanhamento").json()
    linha = next(l for l in acomp["linhas"] if l["centro_custo_id"] == adm and l["mes"] == HOJE.month)
    assert (float(linha["orcado"]), float(linha["realizado"]), float(linha["comprometido"]),
            float(linha["disponivel"])) == (1000, 300, 200, 500)

    # remanejamento só sobre orçamento aprovado
    mov = {"natureza_origem_id": nat, "centro_origem_id": adm, "mes_origem": HOJE.month, "natureza_destino_id": nat,
           "centro_destino_id": adm, "mes_destino": 12 if HOJE.month < 12 else 1, "motivo": "Antecipar contratação"}
    assert client.post(f"/api/controladoria/versoes/{v['id']}/remanejamentos", json={**mov, "valor": 100}).status_code == 422
    assert client.post(f"/api/controladoria/versoes/{v['id']}/aprovar").json()["estado"] == "APROVADO"
    # aprovada, a versão não aceita edição direta
    assert client.put(f"/api/controladoria/versoes/{v['id']}/linhas", json=[]).status_code == 422
    r = client.post(f"/api/controladoria/versoes/{v['id']}/remanejamentos", json={**mov, "valor": 600})
    assert r.status_code == 422 and "500" in r.json()["detail"]
    rem = client.post(f"/api/controladoria/versoes/{v['id']}/remanejamentos", json={**mov, "valor": 400}).json()
    r = client.post(f"/api/controladoria/remanejamentos/{rem['id']}/decidir", json={"aprovar": True})
    assert r.status_code == 422 and "próprio" in r.json()["detail"]
    outro = _outro_aprovador(client)
    r = client.post(f"/api/controladoria/remanejamentos/{rem['id']}/decidir", json={"aprovar": True}, headers=outro)
    assert r.json()["estado"] == "APLICADO", r.text
    linhas = {(l["mes"]): l["valor"] for l in client.get(f"/api/controladoria/versoes/{v['id']}/linhas").json()}
    assert linhas[HOJE.month] == 600 and linhas[12 if HOJE.month < 12 else 1] == 600


def test_proposta_com_segregacao_entra_no_orcamento_pelo_percentual_aprovado(client):
    ti, nat = _centro(client, "TI"), _natureza(client, "2.02")
    v = _versao(client)
    r = client.post("/api/controladoria/propostas", json={
        "versao_id": v["id"], "centro_custo_id": ti, "titulo": "Licenças de software",
        "justificativa": "Renovação das licenças do time de desenvolvimento", "prioridade": "ALTA",
        "itens": [{"natureza_id": nat, "mes": 3, "quantidade": 2, "valor_unitario": 500}]})
    assert r.status_code == 201, r.text
    p = client.post(f"/api/controladoria/propostas/{r.json()['id']}/enviar").json()
    assert p["estado"] == "ENVIADA" and p["valor_pleiteado"] == 1000
    # com proposta pendente a versão não aprova
    assert client.post(f"/api/controladoria/versoes/{v['id']}/aprovar").status_code == 422
    assert client.post(f"/api/controladoria/propostas/{p['id']}/decidir", json={"aprovar": True}).status_code == 422
    outro = _outro_aprovador(client)
    assert client.post(f"/api/controladoria/propostas/{p['id']}/decidir", json={"aprovar": False},
                       headers=outro).status_code == 422  # reprovação exige parecer
    p = client.post(f"/api/controladoria/propostas/{p['id']}/decidir", headers=outro, json={
        "aprovar": True, "percentual_aprovado": 50, "parecer": "Metade agora, metade na revisão"}).json()
    assert p["estado"] == "APROVADA" and p["valor_aprovado"] == 500
    linhas = client.get(f"/api/controladoria/versoes/{v['id']}/linhas").json()
    assert [(l["centro_custo_id"], l["mes"], l["valor"]) for l in linhas] == [(ti, 3, 500)]
    assert client.post(f"/api/controladoria/versoes/{v['id']}/aprovar").json()["estado"] == "APROVADO"


def test_forecast_e_copia_de_versao_com_cenario(client):
    rec, desp = _natureza(client, "1.01"), _natureza(client, "2.02")
    v = _versao(client)
    client.put(f"/api/controladoria/versoes/{v['id']}/linhas", json=[
        *({"natureza_id": rec, "mes": m, "valor": 1000, "tipo": "RECEITA"} for m in range(1, 13)),
        *({"natureza_id": desp, "mes": m, "valor": 400} for m in range(1, 13))])
    f = client.get(f"/api/controladoria/versoes/{v['id']}/forecast?mes_corte=0&ajuste_percentual=10").json()
    assert float(f["resultado_projetado_ano"]) == 12 * (1100 - 440)
    assert all(m["base"] == "PROJETADO" for m in f["meses"])

    c = client.post(f"/api/controladoria/versoes/{v['id']}/copiar", json={
        "codigo": "PESS", "descricao": "Cenário pessimista", "tipo": "FORECAST", "cenario": "PESSIMISTA",
        "ajuste_percentual": -20})
    assert c.status_code == 201, c.text
    assert c.json()["base_versao_id"] == v["id"] and c.json()["total"] == 12 * 1400 * 0.8


def test_capex_calcula_vpl_tir_payback_e_trava_plano_aprovado(client):
    fluxos = [{"periodo": f"{HOJE.year + 1}-01", "desembolso": 1000}] + \
        [{"periodo": f"{HOJE.year + 1}-{m:02d}", "retorno": 150} for m in range(2, 13)]
    r = client.post("/api/controladoria/capex", json={"codigo": "CPX-1", "nome": "Nova linha de envase",
                                                      "taxa_desconto_anual": 12, "fluxos": fluxos})
    assert r.status_code == 201, r.text
    p = r.json()
    a = p["avaliacao"]
    assert a["investimento"] == 1000 and a["retorno"] == 1650 and a["payback_meses"] == 7
    assert a["vpl"] > 0 and a["viavel"] and 100 < a["tir_anual"] < 1000
    assert client.post(f"/api/controladoria/capex/{p['id']}/fase?fase=CONCLUIDO").status_code == 422
    assert client.post(f"/api/controladoria/capex/{p['id']}/fase?fase=APROVADO").json()["fase"] == "APROVADO"
    r = client.put(f"/api/controladoria/capex/{p['id']}", json={"codigo": "CPX-1", "nome": "Outro plano", "fluxos": []})
    assert r.status_code == 422


def test_rateio_lanca_entre_centros_uma_vez_e_alimenta_rentabilidade(client):
    adm, ven, prd = _centro(client, "ADM"), _centro(client, "VEN"), _centro(client, "PRD")
    caixa, desp, receita = _conta(client, "1.1.01.001"), _conta(client, "6.1.05"), _conta(client, "4.1.01")
    for partidas in ([{"conta_id": desp, "tipo": "D", "valor": 1000, "centro_custo_id": adm},
                      {"conta_id": caixa, "tipo": "C", "valor": 1000}],
                     [{"conta_id": caixa, "tipo": "D", "valor": 5000},
                      {"conta_id": receita, "tipo": "C", "valor": 5000, "centro_custo_id": ven}]):
        r = client.post("/api/contabil/lancamentos", json={"data": str(HOJE), "historico": "Movimento", "partidas": partidas})
        assert r.status_code == 201, r.text
    assert client.post("/api/controladoria/rateios", json={
        "descricao": "Administração", "centro_origem_id": adm, "criterio": "Headcount",
        "destinos": [{"centro_custo_id": ven, "percentual": 60}, {"centro_custo_id": prd, "percentual": 30}]}
    ).status_code == 422  # soma 90%
    r = client.post("/api/controladoria/rateios", json={
        "descricao": "Administração", "centro_origem_id": adm, "criterio": "Headcount",
        "destinos": [{"centro_custo_id": ven, "percentual": 60}, {"centro_custo_id": prd, "percentual": 40}]})
    regra = r.json()["id"]
    ex = client.post(f"/api/controladoria/rateios/{regra}/executar?competencia={COMP}").json()
    assert ex["valor"] == 1000 and ex["lancamento_id"]
    assert client.post(f"/api/controladoria/rateios/{regra}/executar?competencia={COMP}").status_code == 422

    fim = ultimo_dia_mes(HOJE.year, HOJE.month)  # o rateio é lançado no fim da competência
    rent = client.get(f"/api/controladoria/rentabilidade?de={HOJE.replace(day=1)}&ate={fim}").json()
    seg = {s["centro_custo_id"]: s for s in rent["segmentos"]}
    assert float(seg[ven]["receita"]) == 5000 and float(seg[ven]["despesa_direta"]) == 600
    assert float(seg[prd]["despesa_direta"]) == 400
    assert adm not in seg or float(seg[adm]["despesa_direta"]) == 0  # o custo saiu todo da origem

    assert client.delete(f"/api/controladoria/rateios/execucoes/{ex['id']}").status_code == 204
    assert client.post(f"/api/controladoria/rateios/{regra}/executar?competencia={COMP}").status_code == 200


def test_indicadores_comparam_meta_com_tolerancia(client):
    caixa, receita = _conta(client, "1.1.01.001"), _conta(client, "4.1.01")
    client.post("/api/contabil/lancamentos", json={"data": str(HOJE), "historico": "Venda", "partidas": [
        {"conta_id": caixa, "tipo": "D", "valor": 5000}, {"conta_id": receita, "tipo": "C", "valor": 5000}]})
    rec = client.post("/api/controladoria/indicadores", json={
        "codigo": "REC", "nome": "Receita bruta", "fonte": "RECEITA", "tolerancia_percentual": 10}).json()
    nps = client.post("/api/controladoria/indicadores", json={
        "codigo": "NPS", "nome": "Satisfação do cliente", "fonte": "MANUAL"}).json()
    painel = {i["codigo"]: i for i in client.get(f"/api/controladoria/indicadores?competencia={COMP}").json()}
    assert painel["REC"]["situacao"] == "SEM_META" and float(painel["REC"]["realizado"]) >= 5000
    real = float(painel["REC"]["realizado"])

    assert client.put(f"/api/controladoria/indicadores/{rec['id']}/metas", json={
        "competencia": COMP, "meta": 100, "realizado_informado": 1}).status_code == 422
    client.put(f"/api/controladoria/indicadores/{rec['id']}/metas", json={"competencia": COMP, "meta": round(real * 1.5, 2)})
    client.put(f"/api/controladoria/indicadores/{nps['id']}/metas", json={
        "competencia": COMP, "meta": 70, "realizado_informado": 67, "justificativa": "Atraso de entregas"})
    painel = {i["codigo"]: i for i in client.get(f"/api/controladoria/indicadores?competencia={COMP}").json()}
    assert painel["REC"]["situacao"] == "CRITICO"
    assert painel["NPS"]["situacao"] == "ATENCAO" and painel["NPS"]["justificativa"] == "Atraso de entregas"
