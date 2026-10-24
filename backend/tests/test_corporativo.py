"""Administração corporativa: grupo econômico, unidades, centros de resultado, câmbio, calendário, sequências e políticas."""
from datetime import date, timedelta
from decimal import Decimal

HOJE = date.today()


def _outro(client, email="aprovador.corp@erp.local"):
    r = client.post("/api/usuarios", json={"nome": "Aprovador Corporativo", "email": email, "senha": "Teste@1234",
                                           "admin": True, "trocar_senha": False})
    assert r.status_code == 201, r.text
    token = client.post("/api/auth/login", data={"username": email, "password": "Teste@1234"}).json()["access_token"]
    return r.json()["id"], {"Authorization": f"Bearer {token}"}


def _coligada2(client):
    r = client.post("/api/coligadas", json={"codigo": 2, "razao_social": "Coligada Dois Ltda", "cnpj": "45678123000114"})
    assert r.status_code == 201, r.text
    col2 = r.json()
    r = client.post(f"/api/coligadas/{col2['id']}/filiais", json={
        "coligada_id": col2["id"], "codigo": "01", "razao_social": "Coligada Dois Ltda", "cnpj": "45678123000203",
        "cidade": "Manaus", "uf": "AM", "codigo_ibge": "1302603"})
    assert r.status_code == 201, r.text
    return col2["id"]


def _conta(client, codigo):
    return next(c["id"] for c in client.get("/api/contabil/contas").json() if c["codigo"] == codigo)


def test_grupo_economico_valida_integrantes_e_consolida_com_minoritarios(client):
    col2 = _coligada2(client)
    base = {"codigo": "IJP", "razao_social": "Grupo IJP", "controladora_id": 1, "segmento": "Varejo de alto padrão"}
    r = client.post("/api/corporativo/grupos", json={**base, "integrantes": [
        {"coligada_id": col2, "percentual": 80, "entrada": "2020-01-01"}]})
    assert r.status_code == 422 and "controladora" in r.json()["detail"]
    r = client.post("/api/corporativo/grupos", json={**base, "integrantes": [
        {"coligada_id": 1, "percentual": 100, "entrada": "2020-01-01"},
        {"coligada_id": col2, "percentual": 80, "entrada": "2020-01-01"}]})
    assert r.status_code == 201, r.text
    grupo = r.json()
    assert grupo["integrantes_hoje"] == 2
    # a mesma empresa não entra em outro grupo ativo no mesmo período
    r = client.post("/api/corporativo/grupos", json={"codigo": "OUTRO", "razao_social": "Outro grupo",
                                                     "controladora_id": col2, "integrantes": [
                                                         {"coligada_id": col2, "percentual": 100, "entrada": "2024-01-01"}]})
    assert r.status_code == 422 and "IJP" in r.json()["detail"]

    d = client.get(f"/api/corporativo/grupos/{grupo['id']}/consolidacao?data_base={HOJE}")
    assert d.status_code == 200, d.text
    d = d.json()
    assert d["grupo"]["codigo"] == "IJP"
    assert [m["coligada_id"] for m in d["participacao_nao_controladores"]] == [col2]
    assert d["participacao_nao_controladores"][0]["participacao"] == 80


def test_unidade_rateio_e_centro_de_resultado_com_desempenho(client):
    r = client.post("/api/corporativo/unidades", json={"codigo": "UN-MOV", "nome": "Móveis planejados", "empresas": [
        {"coligada_id": 1, "percentual_rateio": 70, "vigencia_inicio": "2020-01-01"}]})
    assert r.status_code == 422 and "100%" in r.json()["detail"]
    un = client.post("/api/corporativo/unidades", json={"codigo": "UN-MOV", "nome": "Móveis planejados", "empresas": [
        {"coligada_id": 1, "percentual_rateio": 100, "vigencia_inicio": "2020-01-01"}]}).json()

    cc = client.post("/api/contabil/centros-custo", json={"codigo": "LOJA", "descricao": "Loja Manaus"}).json()["id"]
    caixa, receita = _conta(client, "1.1.01.001"), _conta(client, "4.1.01")
    client.post("/api/contabil/lancamentos", json={"data": str(HOJE), "historico": "Venda loja", "partidas": [
        {"conta_id": caixa, "tipo": "D", "valor": 5000}, {"conta_id": receita, "tipo": "C", "valor": 5000, "centro_custo_id": cc}]})

    pai = client.post("/api/corporativo/centros-resultado", json={"codigo": "CR-VAREJO", "nome": "Varejo",
                                                                   "unidade_id": un["id"], "meta_receita": 10000,
                                                                   "meta_margem": 30}).json()
    filho = client.post("/api/corporativo/centros-resultado", json={
        "codigo": "CR-LOJA", "nome": "Loja Manaus", "pai_id": pai["id"], "centros_custo": [cc]})
    assert filho.status_code == 201, filho.text
    filho = filho.json()
    # o pai não pode virar filho do próprio filho
    r = client.put(f"/api/corporativo/centros-resultado/{pai['id']}", json={
        "codigo": "CR-VAREJO", "nome": "Varejo", "pai_id": filho["id"]})
    assert r.status_code == 422 and "circular" in r.json()["detail"]
    # o centro de custo pertence a um único centro de resultado
    r = client.post("/api/corporativo/centros-resultado", json={"codigo": "CR-X", "nome": "Outro", "centros_custo": [cc]})
    assert r.status_code == 422 and "CR-LOJA" in r.json()["detail"]

    d = client.get(f"/api/corporativo/centros-resultado/{pai['id']}/desempenho?ano={HOJE.year}").json()
    assert d["centros_custo"] == [cc] and float(d["receita"]) == 5000 and d["atingimento_receita"] == 50


def test_cambio_converte_direto_inverso_triangulado_e_respeita_validade(client):
    for codigo, nome, simbolo in (("USD", "Dólar americano", "US$"), ("EUR", "Euro", "€")):
        assert client.post("/api/corporativo/moedas", json={"codigo": codigo, "nome": nome, "simbolo": simbolo}).status_code == 201
    ontem = HOJE - timedelta(days=1)
    client.post("/api/corporativo/cotacoes", json={"moeda_origem": "USD", "data": str(ontem), "valor": 5})
    client.post("/api/corporativo/cotacoes", json={"moeda_origem": "EUR", "data": str(ontem), "valor": 5.5})
    conv = lambda **p: client.get("/api/corporativo/cambio/converter", params=p).json()  # noqa: E731
    assert float(conv(valor=100, origem="USD")["convertido"]) == 500
    assert float(conv(valor=500, origem="BRL", destino="USD")["convertido"]) == 100
    assert float(conv(valor=100, origem="EUR", destino="USD")["convertido"]) == 110
    # cotação mais velha que a validade da moeda (5 dias) não serve
    r = client.get("/api/corporativo/cambio/converter", params={"valor": 1, "origem": "USD", "data": str(HOJE + timedelta(days=10))})
    assert r.status_code == 422 and "Sem cotação" in r.json()["detail"]
    assert client.post("/api/corporativo/cotacoes", json={
        "moeda_origem": "USD", "data": str(HOJE + timedelta(days=1)), "valor": 5}).status_code == 422

    csv = "Data;Cotacao\n02/01/2025;6,1923\n03/01/2025;6,1757\nlixo;1\n"
    r = client.post("/api/corporativo/cotacoes/importar", data={"moeda": "USD"},
                    files={"arquivo": ("ptax.csv", csv.encode(), "text/csv")})
    assert r.status_code == 200, r.text
    assert r.json()["importadas"] == 2 and r.json()["erros"] == []
    assert len(client.get("/api/corporativo/cotacoes?moeda=USD").json()) == 3


def test_calendario_corporativo_por_abrangencia_e_expediente(client):
    filial = client.get("/api/filiais").json()[0]
    ano = HOJE.year + 1
    # próxima segunda-feira de março do ano que vem
    seg = date(ano, 3, 2) + timedelta(days=(7 - date(ano, 3, 2).weekday()) % 7)
    ter, sab = seg + timedelta(days=1), seg + timedelta(days=5)
    r = client.post("/api/corporativo/calendario/datas", json={"data": str(seg), "descricao": "Aniversário da cidade",
                                                                "abrangencia": "MUNICIPAL"})
    assert r.status_code == 422  # sem código IBGE
    client.post("/api/corporativo/calendario/datas", json={
        "data": str(seg), "descricao": "Aniversário da cidade", "abrangencia": "MUNICIPAL",
        "codigo_ibge": filial["codigo_ibge"], "recorrente": True})
    client.post("/api/corporativo/calendario/datas", json={"data": str(ter), "descricao": "Feriado bancário",
                                                            "bancario": True})
    client.post("/api/corporativo/calendario/datas", json={"data": str(sab), "descricao": "Inventário",
                                                            "natureza": "EXPEDIENTE_EXTRA", "abrangencia": "FILIAL",
                                                            "filial_id": filial["id"]})
    util = lambda d, **p: client.get("/api/corporativo/calendario/dia-util", params={"data": str(d), "filial_id": filial["id"], **p}).json()  # noqa: E731
    assert util(seg)["util"] is False and util(seg)["ajustada"] == str(ter)
    assert util(ter)["util"] is True and util(ter, bancario=True)["util"] is False
    assert util(sab)["util"] is True and util(sab, bancario=True)["util"] is False
    # recorrente: vale no ano seguinte também
    seguinte = client.get(f"/api/corporativo/calendario?ano={ano + 1}&filial_id={filial['id']}").json()
    assert any(d["data"] == str(seg.replace(year=ano + 1)) and d["origem"] == "CADASTRO" for d in seguinte["datas"])

    cal = client.get(f"/api/corporativo/calendario?ano={ano}&filial_id={filial['id']}").json()
    origens = {d["origem"] for d in cal["datas"]}
    assert {"CALCULADO", "CADASTRO"} <= origens and len(cal["meses"]) == 12
    antes = cal["meses"][seg.month - 1]["dias_uteis"]
    client.put(f"/api/corporativo/calendario/expediente/{filial['id']}", json={"sabado_util": True})
    cal = client.get(f"/api/corporativo/calendario?ano={ano}&filial_id={filial['id']}").json()
    assert cal["meses"][seg.month - 1]["dias_uteis"] > antes


def test_sequencia_reserva_faixa_e_so_avanca(client):
    caixa, capital = _conta(client, "1.1.01.001"), _conta(client, "3.1.01")
    lanc = lambda: client.post("/api/contabil/lancamentos", json={"data": str(HOJE), "historico": "Aporte", "partidas": [  # noqa: E731
        {"conta_id": caixa, "tipo": "D", "valor": 10}, {"conta_id": capital, "tipo": "C", "valor": 10}]}).json()
    primeiro = lanc()["numero"]
    seqs = {s["escopo"]: s for s in client.get("/api/corporativo/sequencias").json()}
    s = seqs["C1:LCT"]
    assert s["documento"] == "Lançamentos contábeis" and s["proximo"] == primeiro + 1

    escopo = "C1:LCT"
    assert client.post(f"/api/corporativo/sequencias/{escopo}/reservas", json={
        "inicio": primeiro, "fim": primeiro + 5, "motivo": "Contingência"}).status_code == 422  # já usado
    r = client.post(f"/api/corporativo/sequencias/{escopo}/reservas", json={
        "inicio": primeiro + 1, "fim": primeiro + 10, "motivo": "Lançamentos do sistema anterior"})
    assert r.status_code == 201, r.text
    assert client.post(f"/api/corporativo/sequencias/{escopo}/reservas", json={
        "inicio": primeiro + 5, "fim": primeiro + 20, "motivo": "Sobreposta"}).status_code == 422
    assert lanc()["numero"] == primeiro + 11  # a numeração automática salta a faixa

    assert client.post(f"/api/corporativo/sequencias/{escopo}/avancar", json={
        "novo_ultimo": primeiro, "motivo": "Tentativa de voltar a numeração"}).status_code == 422
    r = client.post(f"/api/corporativo/sequencias/{escopo}/avancar", json={
        "novo_ultimo": primeiro + 100, "motivo": "Alinhar com a numeração do legado"})
    assert r.json()["ultimo"] == primeiro + 100
    client.put(f"/api/corporativo/sequencias/{escopo}/config", json={"prefixo": "LC-", "tamanho": 8})
    s = next(x for x in client.get("/api/corporativo/sequencias").json() if x["escopo"] == escopo)
    assert s["proximo_formatado"] == f"LC-{primeiro + 101:08d}"


def test_politica_versionada_com_aprovador_designado_e_ciencia(client):
    aprovador_id, aprovador = _outro(client)
    r = client.post("/api/corporativo/politicas", json={"codigo": "POL-COMPRAS", "tipo": "COMPRAS",
                                                        "titulo": "Política de compras", "aprovador_id": aprovador_id})
    assert r.status_code == 201, r.text
    p = r.json()
    v = client.post(f"/api/corporativo/politicas/{p['id']}/versoes", json={
        "alteracao": "Versão inicial", "texto": "Compras acima de R$ 10 mil exigem três cotações."}).json()
    assert v["revisao"] == 1
    # uma revisão por vez
    assert client.post(f"/api/corporativo/politicas/{p['id']}/versoes", json={
        "alteracao": "Outra", "texto": "Texto concorrente da revisão"}).status_code == 422
    r = client.post(f"/api/corporativo/politicas/{p['id']}/versoes/1/anexo",
                    files={"arquivo": ("politica.pdf", b"%PDF-1.4 conteudo", "application/pdf")})
    assert r.json()["tem_anexo"] is True
    client.post(f"/api/corporativo/politicas/{p['id']}/versoes/1/enviar")
    r = client.post(f"/api/corporativo/politicas/{p['id']}/versoes/1/decidir", json={"aprovar": True})
    assert r.status_code == 422  # quem redigiu não aprova
    r = client.post(f"/api/corporativo/politicas/{p['id']}/versoes/1/decidir", json={"aprovar": True}, headers=aprovador)
    assert r.json()["estado"] == "APROVADA", r.text

    minhas = client.get("/api/corporativo/minhas-politicas").json()
    assert minhas[0]["pendente"] is True and minhas[0]["tem_anexo"] is True
    assert client.get(f"/api/corporativo/politicas/{p['id']}/versoes/1/anexo").content == b"%PDF-1.4 conteudo"
    client.post(f"/api/corporativo/politicas/{p['id']}/ciencia")
    assert client.get("/api/corporativo/minhas-politicas").json()[0]["pendente"] is False
    c = client.get(f"/api/corporativo/politicas/{p['id']}/ciencias").json()
    assert [x["usuario_id"] for x in c["pendentes"]] == [aprovador_id]

    # nova revisão aprovada substitui a anterior e pede ciência de novo
    client.post(f"/api/corporativo/politicas/{p['id']}/versoes", json={"alteracao": "Limite revisto",
                                                                      "texto": "Compras acima de R$ 15 mil exigem três cotações."})
    client.post(f"/api/corporativo/politicas/{p['id']}/versoes/2/enviar")
    client.post(f"/api/corporativo/politicas/{p['id']}/versoes/2/decidir", json={"aprovar": True}, headers=aprovador)
    p = next(x for x in client.get("/api/corporativo/politicas").json() if x["id"] == p["id"])
    assert p["estado"] == "VIGENTE" and p["revisao_vigente"] == 2
    assert [v["estado"] for v in p["versoes"]] == ["SUBSTITUIDA", "APROVADA"]
    assert client.get("/api/corporativo/minhas-politicas").json()[0]["pendente"] is True


def test_leitura_da_ptax_do_bacen_usa_o_boletim_de_fechamento():
    from app.modules.corporativo.service import ler_ptax_olinda
    texto = """{"value": [
      {"cotacaoCompra": 5.1, "cotacaoVenda": 5.11, "dataHoraCotacao": "2026-10-20 10:09:00.0", "tipoBoletim": "Abertura"},
      {"cotacaoCompra": 5.2, "cotacaoVenda": 5.21, "dataHoraCotacao": "2026-10-20 13:09:00.0", "tipoBoletim": "Fechamento"}]}"""
    assert ler_ptax_olinda(texto) == [(date(2026, 10, 20), Decimal("5.2"), Decimal("5.21"))]
