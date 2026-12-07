"""Segurança (perfis, permissões, supervisor, política de senha), consultas SQL, cubos e exportação."""
from datetime import date, timedelta

HOJE = date.today()


def _bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _coligada(client) -> int:
    return client.get("/api/coligadas").json()[0]["id"]


def test_admin_tem_tudo(client):
    me = client.get("/api/auth/me").json()
    assert me["usuario"]["admin"] is True
    assert me["coligada"]["id"] and me["filiais"]
    # admin enxerga todos os recursos
    assert "FIN_TITULOS" in me["permissoes"] and "RH_FOLHA" in me["permissoes"]


def test_politica_de_senha_barra_senha_fraca(client):
    r = client.post("/api/usuarios", json={"nome": "Fulano de Teste", "email": "fulano@erp.local",
                                           "senha": "123", "trocar_senha": False})
    assert r.status_code == 422 and "senha" in r.json()["detail"].lower()


def _criar_operador(client, coligada, sistema, recurso, acoes):
    perfil = client.post("/api/perfis", json={"sistema": sistema, "codigo": "OP", "nome": "Operador teste",
                                              "permissoes": [{"recurso": recurso, "acoes": acoes}]}).json()
    assert "id" in perfil, perfil
    u = client.post("/api/usuarios", json={"nome": "Caixa Teste", "email": "caixa@erp.local",
                                           "senha": "Zx9@klmn7", "admin": False, "trocar_senha": False}).json()
    assert "id" in u, u
    r = client.put(f"/api/usuarios/{u['id']}/acessos", json={
        "acessos": [{"coligada_id": coligada, "sistema": sistema, "perfil_id": perfil["id"], "supervisor": False}],
        "filiais": []})
    assert r.status_code == 200, r.text
    token = client.post("/api/auth/login", data={"username": "caixa@erp.local", "password": "Zx9@klmn7"}).json()
    assert token["trocar_senha"] is False
    return token["access_token"]


def test_perfil_restringe_acoes_e_modulos(client):
    coligada = _coligada(client)
    op = _criar_operador(client, coligada, "FINANCEIRO", "FIN_TITULOS", ["consultar"])
    h = _bearer(op)
    # vê o que o perfil liberou (consultar títulos)
    assert client.get("/api/financeiro/titulos?tipo=RECEBER", headers=h).status_code == 200
    # não pode incluir título (sem a ação 'incluir')
    r = client.post("/api/financeiro/titulos", headers=h, json={
        "tipo": "RECEBER", "numero": "X", "parceiro_id": 1, "vencimento": str(HOJE), "valor": 10})
    assert r.status_code == 403 and "permiss" in r.json()["detail"].lower()
    # não acessa outro módulo (contábil)
    assert client.get("/api/contabil/contas", headers=h).status_code == 403
    # não gerencia usuários
    assert client.get("/api/usuarios", headers=h).status_code == 403
    # me reflete só o módulo financeiro (mais o acesso de todo colaborador: painel e o portal de demandas ao setor de
    # sistemas, desde 04/12/2026 — abrir as próprias demandas, homologar o que pediu e ler a base de conhecimento)
    from app.modules.seguranca.service import ACESSO_DE_TODOS
    me = client.get("/api/auth/me", headers=h).json()
    assert set(me["permissoes"]) <= {"FIN_TITULOS", "PAINEL", *ACESSO_DE_TODOS}
    assert {r: set(me["permissoes"][r]) for r in ACESSO_DE_TODOS} == {r: set(a) for r, a in ACESSO_DE_TODOS.items()}


def test_me_so_mestre_mexe_em_admin(client):
    coligada = _coligada(client)
    op = _criar_operador(client, coligada, "FINANCEIRO", "FIN_TITULOS", ["consultar"])
    # operador não pode se promover a admin nem criar admin
    novo = client.post("/api/usuarios", headers=_bearer(op), json={"nome": "X Y", "email": "z@erp.local",
                                                                   "senha": "Zz@123456", "admin": True})
    assert novo.status_code == 403


def test_nao_inativar_ultimo_admin(client):
    me = client.get("/api/auth/me").json()["usuario"]
    r = client.put(f"/api/usuarios/{me['id']}", json={"nome": "Administrador", "email": me["email"],
                                                      "ativo": True, "admin": False, "trocar_senha": False})
    assert r.status_code == 422 and "administrador" in r.json()["detail"].lower()


# ---- Consultas SQL (somente leitura) ----------------------------------------

def test_consulta_sql_so_select(client):
    assert client.post("/api/consultas-sql/testar", json={"sentenca": "SELECT 1 AS um, 2 AS dois"}).json()["linhas"] == [[1, 2]]
    for ruim in ("UPDATE titulos SET valor = 0", "DELETE FROM titulos", "DROP TABLE titulos",
                 "SELECT * FROM usuarios", "SELECT * FROM titulos; DELETE FROM titulos"):
        r = client.post("/api/consultas-sql/testar", json={"sentenca": ruim})
        assert r.status_code == 422, f"deveria recusar: {ruim}"


def test_consulta_sql_salva_e_executa_com_restricao(client):
    coligada = _coligada(client)
    c = client.post("/api/consultas-sql", json={
        "codigo": "TIT_ABERTOS", "titulo": "Títulos em aberto", "sistema": "FINANCEIRO",
        "sentenca": "SELECT tipo, numero, valor FROM titulos WHERE tipo = :tipo ORDER BY id"}).json()
    assert c["parametros"] == ["tipo"]
    r = client.post(f"/api/consultas-sql/{c['id']}/executar", json={"parametros": {"tipo": "RECEBER"}})
    assert r.status_code == 200 and "colunas" in r.json()
    # falta parâmetro -> erro controlado
    assert client.post(f"/api/consultas-sql/{c['id']}/executar", json={"parametros": {}}).status_code == 422
    # operador do financeiro (sem permissão de CONSULTAS_SQL) não executa
    op = _criar_operador(client, coligada, "FINANCEIRO", "FIN_TITULOS", ["consultar"])
    assert client.post(f"/api/consultas-sql/{c['id']}/executar", headers=_bearer(op),
                       json={"parametros": {"tipo": "RECEBER"}}).status_code == 403


# ---- Cubos e exportação -----------------------------------------------------

def test_cubo_meta_e_execucao(client):
    cubos = {c["chave"] for c in client.get("/api/cubos").json()}
    assert {"faturamento", "recebimentos", "contabilidade", "estoque"} <= cubos
    meta = client.get("/api/cubos/recebimentos").json()
    assert any(d["chave"] == "vencimento_mes" for d in meta["dimensoes"])
    assert any(m["chave"] == "saldo" for m in meta["medidas"])
    r = client.post("/api/cubos/recebimentos/executar", json={"linhas": ["status"], "medidas": ["saldo", "quantidade"]})
    assert r.status_code == 200 and "registros" in r.json()
    # medida inexistente -> erro
    assert client.post("/api/cubos/recebimentos/executar", json={"medidas": ["inexistente"]}).status_code == 422


def test_exportacao_pdf_excel_csv(client):
    corpo = {"titulo": "Teste", "formato": "csv",
             "colunas": [{"chave": "nome", "rotulo": "Nome", "tipo": "texto"},
                         {"chave": "valor", "rotulo": "Valor", "tipo": "moeda"}],
             "linhas": [{"nome": "A", "valor": 1234.5}, {"nome": "B", "valor": 10}]}
    for fmt, assinatura in (("csv", b"Nome"), ("xlsx", b"PK"), ("pdf", b"%PDF")):
        r = client.post("/api/relatorios/exportar", json={**corpo, "formato": fmt})
        assert r.status_code == 200, r.text
        assert r.content[:4].startswith(assinatura[:4]) or assinatura in r.content[:8]


# ---- Financeiro: previsão de baixa e estorno em data escolhida --------------

def _cliente_conta(client):
    cliente = next(p["id"] for p in client.get("/api/cadastros/parceiros?eh_cliente=true").json()
                   if p["nome"] == "Maria da Silva")
    conta = next(c["id"] for c in client.get("/api/financeiro/contas").json() if c["descricao"] == "Banco do Brasil")
    return cliente, conta


def test_previsao_de_baixa_default_e_alteracao(client):
    cliente, _ = _cliente_conta(client)
    venc = HOJE + timedelta(days=30)
    t = client.post("/api/financeiro/titulos", json={
        "tipo": "RECEBER", "numero": "PREV1", "parceiro_id": cliente, "vencimento": str(venc), "valor": 500}).json()
    assert t["data_previsao_baixa"] == str(venc)  # previsão = vencimento por padrão
    nova = HOJE + timedelta(days=45)
    r = client.patch(f"/api/financeiro/titulos/{t['id']}/datas?previsao_baixa={nova}")
    assert r.status_code == 200 and r.json()["data_previsao_baixa"] == str(nova)


def test_estorno_em_data_escolhida(client):
    cliente, conta = _cliente_conta(client)
    t = client.post("/api/financeiro/titulos", json={
        "tipo": "RECEBER", "numero": "EST1", "parceiro_id": cliente, "vencimento": str(HOJE), "valor": 1000}).json()
    b = client.post(f"/api/financeiro/titulos/{t['id']}/baixas", json={
        "conta_bancaria_id": conta, "data": str(HOJE), "valor": 1000}).json()
    assert b["valor_movimento"] == 1000
    # estorno exige data e motivo; usa uma data diferente da baixa (não bagunça o caixa do dia)
    assert client.post(f"/api/financeiro/baixas/{b['id']}/estornar", json={}).status_code == 422
    data_estorno = HOJE + timedelta(days=3)
    r = client.post(f"/api/financeiro/baixas/{b['id']}/estornar",
                    json={"data": str(data_estorno), "motivo": "Compensação não ocorreu no banco"})
    assert r.status_code == 200 and r.json()["data_estorno"] == str(data_estorno)
    assert client.get(f"/api/financeiro/titulos/{t['id']}").json()["status"] == "ABERTO"
    # o lançamento de estorno no extrato caiu na data escolhida
    movs = client.get(f"/api/financeiro/movimentos?conta_id={conta}").json()
    estorno = [m for m in movs if m["origem"] == "ESTORNO"]
    assert estorno and estorno[-1]["data"] == str(data_estorno)


def test_consulta_unificada_pagar_e_receber(client):
    cliente, _ = _cliente_conta(client)
    fornecedor = next(p["id"] for p in client.get("/api/cadastros/parceiros?eh_fornecedor=true").json())
    client.post("/api/financeiro/titulos", json={"tipo": "RECEBER", "numero": "U1", "parceiro_id": cliente,
                                                 "vencimento": str(HOJE), "valor": 100})
    client.post("/api/financeiro/titulos", json={"tipo": "PAGAR", "numero": "U2", "parceiro_id": fornecedor,
                                                 "vencimento": str(HOJE), "valor": 70})
    # sem filtro de tipo, a consulta traz pagar e receber juntos
    tipos = {t["tipo"] for t in client.get("/api/financeiro/titulos").json()}
    assert {"RECEBER", "PAGAR"} <= tipos
    resumo = client.get("/api/financeiro/titulos/resumo?agrupar=tipo").json()
    assert {l["grupo"] for l in resumo["linhas"]} >= {"RECEBER", "PAGAR"}


def test_fechamento_de_caixa_bloqueia_baixa(client):
    cliente, conta = _cliente_conta(client)
    t = client.post("/api/financeiro/titulos", json={
        "tipo": "RECEBER", "numero": "FC1", "parceiro_id": cliente, "vencimento": str(HOJE), "valor": 200}).json()
    assert client.put(f"/api/financeiro/contas/{conta}/fechamento",
                      json={"data_fechamento": str(HOJE)}).status_code == 200
    r = client.post(f"/api/financeiro/titulos/{t['id']}/baixas", json={
        "conta_bancaria_id": conta, "data": str(HOJE), "valor": 200})
    assert r.status_code == 422 and "fechad" in r.json()["detail"].lower()
    # reabre o caixa
    client.put(f"/api/financeiro/contas/{conta}/fechamento", json={"data_fechamento": None})


def test_importacao_de_titulos_csv(client):
    cliente_doc = "52998224725"
    csv = ("tipo;numero;cpf_cnpj;vencimento;valor\n"
           f"RECEBER;IMP100;{cliente_doc};{HOJE + timedelta(days=10)};1500,50\n"
           f"RECEBER;IMP101;{cliente_doc};{HOJE + timedelta(days=20)};800\n")
    arq = {"arquivo": ("titulos.csv", csv, "text/csv")}
    previa = client.post("/api/financeiro/titulos/importar", data={"gravar": "false"}, files=arq)
    assert previa.status_code == 200 and previa.json()["validas"] == 2 and previa.json()["importados"] == 0
    arq = {"arquivo": ("titulos.csv", csv, "text/csv")}
    final = client.post("/api/financeiro/titulos/importar", data={"gravar": "true"}, files=arq)
    assert final.json()["importados"] == 2
    assert any(t["numero"] == "IMP100" for t in client.get("/api/financeiro/titulos?q=IMP100").json())


def test_todo_recurso_pertence_a_um_sistema_valido():
    """Recurso de sistema fora da lista não pode ser concedido a ninguém além do administrador (ex.: JURIDICO)."""
    from app.modules.seguranca.recursos import RECURSOS, SISTEMAS
    orfaos = sorted({v[0] for v in RECURSOS.values()} - set(SISTEMAS))
    assert not orfaos, f"Sistemas sem cadastro: {orfaos}"
