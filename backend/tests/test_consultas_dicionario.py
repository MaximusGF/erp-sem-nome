"""Consultas SQL (claude-1 — dicionário): dicionário de dados, visões seguras, Montar JOIN, prévia do editor,
edição da consulta no lugar e bloqueio de catálogos."""
from datetime import date

import pytest

from app.common import RegraNegocio
from app.modules.consultas import executor

SENHA = "Zx9@klmn7"


def _bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _coligada(client) -> int:
    return client.get("/api/coligadas").json()[0]["id"]


def _usuario(client, email: str, perfis: dict[str, list[tuple[str, list[str]]]]) -> tuple[int, str]:
    """Cria o usuário com um perfil por sistema ({sistema: [(recurso, ações)]}) e devolve (id, token)."""
    coligada = _coligada(client)
    acessos = []
    for i, (sistema, permissoes) in enumerate(perfis.items()):
        perfil = client.post("/api/perfis", json={
            "sistema": sistema, "codigo": f"DIC{i}{email[:3].upper()}", "nome": f"Dicionário {sistema}",
            "permissoes": [{"recurso": r, "acoes": a} for r, a in permissoes]}).json()
        assert "id" in perfil, perfil
        acessos.append({"coligada_id": coligada, "sistema": sistema, "perfil_id": perfil["id"], "supervisor": False})
    u = client.post("/api/usuarios", json={"nome": "Analista Dicionário", "email": email, "senha": SENHA,
                                           "admin": False, "trocar_senha": False}).json()
    assert "id" in u, u
    r = client.put(f"/api/usuarios/{u['id']}/acessos", json={"acessos": acessos, "filiais": []})
    assert r.status_code == 200, r.text
    token = client.post("/api/auth/login", data={"username": email, "password": SENHA}).json()
    return u["id"], token["access_token"]


SQL_BASICO = ("CONSULTAS_SQL", ["consultar", "incluir", "alterar", "executar"])


def _analista(client, email="analista@erp.local"):
    """Consultas SQL + títulos do financeiro, sem permissão de segurança."""
    return _usuario(client, email, {"GLOBAIS": [SQL_BASICO], "FINANCEIRO": [("FIN_TITULOS", ["consultar"])]})


def _tabelas(dic: dict) -> dict[str, dict]:
    return {t["nome"]: t for m in dic["modulos"] for t in m["tabelas"]}


def _previa(client, sentenca, headers=None, **extra):
    return client.post("/api/consultas-sql/previa", headers=headers or {},
                       json={"sentenca": sentenca, "parametros": {}, **extra})


# ---- dicionário --------------------------------------------------------------------------------------

def test_dicionario_lista_permitidas_e_nunca_protegidas(client):
    r = client.get("/api/consultas/dicionario")
    assert r.status_code == 200, r.text
    dic = r.json()
    tabelas = _tabelas(dic)
    for nome in ("titulos", "parceiros", "filiais", "coligadas", "baixas", "movimentos", "plano_contas",
                 "funcionarios", "vw_usuarios", "vw_usuario_acessos", "vw_perfis_permissoes",
                 "vw_dicionario_tabelas", "vw_dicionario_colunas"):
        assert nome in tabelas, nome
    protegidas = executor.tabelas_protegidas()
    assert {"usuarios", "usuario_acessos", "sessoes", "senha_historico", "certificados_digitais",
            "ptl_contas", "seg_mfa"} <= protegidas
    assert not (set(tabelas) & protegidas)
    assert not any(n.startswith(("pg_", "sqlite_", "information_schema")) for n in tabelas)
    colunas = [c["nome"] for t in tabelas.values() for c in t["colunas"]]
    assert "senha_hash" not in colunas and "tentativas_falhas" not in colunas
    assert not [c for c in colunas if executor.COLUNA_SENSIVEL.match(c)]
    assert [c["nome"] for c in tabelas["vw_usuarios"]["colunas"]] == [
        "id", "nome", "email", "ativo", "admin", "ultimo_acesso", "criado_em"]
    # descrições em português: curada, comentário do modelo e nome humanizado
    titulos = tabelas["titulos"]
    assert titulos["descricao"].startswith("Títulos financeiros")
    por_coluna = {c["nome"]: c for c in titulos["colunas"]}
    assert por_coluna["saldo"]["descricao"] == "Saldo em aberto"
    assert "nosso número" in por_coluna["numero_bancario"]["descricao"]
    assert por_coluna["saldo"]["tipo"].upper().startswith("NUMERIC") and por_coluna["saldo"]["nulo"] is False
    assert {"coluna": "parceiro_id", "tabela": "parceiros", "coluna_destino": "id"} in titulos["relacoes"]
    modulos = {m["chave"]: m for m in dic["modulos"]}
    assert "titulos" in {t["nome"] for t in modulos["FINANCEIRO"]["tabelas"]}
    assert dic["visoes_seguras"] is True


def test_dicionario_respeita_permissoes_do_usuario(client):
    _, token = _analista(client)
    h = _bearer(token)
    dic = client.get("/api/consultas/dicionario", headers=h).json()
    tabelas = _tabelas(dic)
    assert "titulos" in tabelas and "coligadas" in tabelas and "vw_dicionario_tabelas" in tabelas
    assert "funcionarios" not in tabelas  # sem permissão no RH
    assert "vw_usuario_acessos" not in tabelas and "vw_usuarios" not in tabelas and "perfis" not in tabelas
    assert dic["visoes_seguras"] is False
    # relação para uma visão proibida não aparece (chamados.responsavel_id -> vw_usuarios)
    assert all(r["tabela"] in tabelas for t in tabelas.values() for r in t["relacoes"])


# ---- visões seguras ----------------------------------------------------------------------------------

def test_sem_permissao_de_seguranca_nao_consulta_a_visao(client):
    _, token = _analista(client)
    h = _bearer(token)
    for sql in ("SELECT * FROM vw_usuario_acessos", "SELECT nome FROM vw_usuarios",
                "SELECT t.id FROM titulos t JOIN vw_perfis_permissoes p ON 1 = 1"):
        r = _previa(client, sql, h)
        assert r.status_code == 422, sql
        assert r.json()["detail"].startswith("Tabela protegida: vw_"), r.json()
    # salvar uma consulta com a visão também é recusado
    r = client.post("/api/consultas-sql", headers=h, json={
        "codigo": "VW_ACESSOS", "titulo": "Acessos", "sentenca": "SELECT * FROM vw_usuario_acessos"})
    assert r.status_code == 422 and "protegida" in r.json()["detail"]
    # a base continua protegida
    assert "usuario_acessos" in _previa(client, "SELECT * FROM usuario_acessos", h).json()["detail"]


def test_consulta_salva_com_visao_so_roda_para_quem_pode(client):
    c = client.post("/api/consultas-sql", json={"codigo": "ACESSOS", "titulo": "Acessos por empresa",
                                                "sentenca": "SELECT usuario, empresa FROM vw_usuario_acessos"}).json()
    assert client.post(f"/api/consultas-sql/{c['id']}/executar", json={"parametros": {}}).status_code == 200
    _, token = _analista(client)
    r = client.post(f"/api/consultas-sql/{c['id']}/executar", headers=_bearer(token), json={"parametros": {}})
    assert r.status_code == 422 and "vw_usuario_acessos" in r.json()["detail"]


def test_admin_cruza_usuarios_empresas_e_titulos(client):
    coligada = _coligada(client)
    usuario_id, _ = _analista(client)
    parceiro = client.get("/api/cadastros/parceiros").json()[0]["id"]
    for numero, valor in (("DIC-1", 100), ("DIC-2", 250.5)):
        r = client.post("/api/financeiro/titulos", json={"tipo": "RECEBER", "numero": numero, "parceiro_id": parceiro,
                                                         "vencimento": str(date.today()), "valor": valor})
        assert r.status_code in (200, 201), r.text
    esperado = client.post("/api/consultas-sql/testar", json={"parametros": {"c": coligada}, "sentenca":
        "SELECT COUNT(t.id), SUM(t.valor) FROM titulos t JOIN filiais f ON f.id = t.filial_id "
        "WHERE f.coligada_id = :c"}).json()["linhas"][0]
    assert esperado[0] > 0
    r = _previa(client,
                "SELECT a.usuario, a.empresa, COUNT(t.id) AS qtd, SUM(t.valor) AS total "
                "FROM vw_usuario_acessos a JOIN filiais f ON f.coligada_id = a.coligada_id "
                "JOIN titulos t ON t.filial_id = f.id "
                "WHERE a.usuario_id = :u AND a.sistema = 'FINANCEIRO' GROUP BY a.usuario, a.empresa",
                parametros={"u": usuario_id})
    assert r.status_code == 200, r.text
    linhas = r.json()["linhas"]
    assert len(linhas) == 1
    assert linhas[0][0] == "Analista Dicionário"
    assert linhas[0][2] == esperado[0] and linhas[0][3] == pytest.approx(esperado[1])
    # a visão de usuários não traz nada sensível
    colunas = _previa(client, "SELECT * FROM vw_usuarios").json()["colunas"]
    assert "senha_hash" not in colunas and "tentativas_falhas" not in colunas and "bloqueado_ate" not in colunas
    # mesmo o administrador não lê a tabela base
    assert _previa(client, "SELECT * FROM usuarios").status_code == 422


def test_permissao_de_seguranca_libera_a_visao(client):
    _, token = _usuario(client, "seguranca@erp.local",
                        {"GLOBAIS": [SQL_BASICO, ("SEG_USUARIOS", ["consultar"])]})
    h = _bearer(token)
    r = _previa(client, "SELECT usuario, sistema FROM vw_usuario_acessos", h)
    assert r.status_code == 200, r.text
    assert "vw_usuario_acessos" in _tabelas(client.get("/api/consultas/dicionario", headers=h).json())


# ---- Montar JOIN -------------------------------------------------------------------------------------

def test_montar_join_direto_dois_saltos_e_erros(client):
    r = client.get("/api/consultas/dicionario/juncao", params={"de": "titulos", "para": "parceiros"})
    assert r.status_code == 200, r.text
    assert r.json()["clausula"] == "JOIN parceiros ON parceiros.id = titulos.parceiro_id"
    r = client.get("/api/consultas/dicionario/juncao", params={"de": "titulos", "para": "coligadas"}).json()
    assert r["caminho"] == ["titulos", "filiais", "coligadas"]
    assert r["clausula"] == ("JOIN filiais ON filiais.id = titulos.filial_id\n"
                             "JOIN coligadas ON coligadas.id = filiais.coligada_id")
    r = client.get("/api/consultas/dicionario/juncao", params={"de": "vw_usuario_acessos", "para": "filiais"}).json()
    assert r["caminho"] == ["vw_usuario_acessos", "coligadas", "filiais"]
    assert r["clausula"].endswith("JOIN filiais ON filiais.coligada_id = coligadas.id")
    # sem caminho
    r = client.get("/api/consultas/dicionario/juncao", params={"de": "vw_dicionario_tabelas", "para": "titulos"})
    assert r.status_code == 422 and "caminho" in r.json()["detail"]
    # tabela protegida ou inexistente
    for de, para in (("titulos", "usuarios"), ("usuario_acessos", "coligadas"), ("titulos", "nao_existe")):
        r = client.get("/api/consultas/dicionario/juncao", params={"de": de, "para": para})
        assert r.status_code == 422 and "não permitida" in r.json()["detail"], (de, para)
    # visão de segurança não é permitida a quem não pode consultá-la
    _, token = _analista(client)
    r = client.get("/api/consultas/dicionario/juncao", headers=_bearer(token),
                   params={"de": "vw_usuario_acessos", "para": "coligadas"})
    assert r.status_code == 422


# ---- proteções que continuam -------------------------------------------------------------------------

@pytest.mark.parametrize("sql", [
    "SELECT tablename FROM pg_tables", "SELECT relname FROM pg_class", "SELECT * FROM pg_stat_user_tables",
    "SELECT * FROM pg_views", "SELECT rolname FROM pg_roles", "SELECT * FROM PG_CATALOG.pg_namespace",
    "SELECT table_name FROM information_schema.tables", "SELECT name FROM sqlite_master",
    "SELECT name FROM sqlite_schema",
])
def test_catalogo_do_banco_e_recusado(client, sql):
    with pytest.raises(RegraNegocio, match="catálogos do banco"):
        executor.validar(sql)
    r = _previa(client, sql)
    assert r.status_code == 422 and r.json()["detail"] == "Consulta a catálogos do banco não é permitida"


def test_funcoes_liberadas_continuam_passando(client):
    executor.validar("SELECT COALESCE(NULL, 1), UPPER('a'), LENGTH('abc'), ROUND(1.5), CAST(1 AS TEXT)")
    r = _previa(client, "SELECT COALESCE(NULL, 1) AS um, UPPER('pg_tables') AS texto")
    assert r.status_code == 200 and r.json()["linhas"] == [[1, "PG_TABLES"]]


def test_varios_comandos_e_escrita_continuam_recusados(client):
    for sql in ("SELECT * FROM titulos; DROP TABLE titulos", "SELECT 1; DELETE FROM titulos",
                "DELETE FROM titulos", "UPDATE titulos SET valor = 0", "DROP TABLE titulos"):
        r = _previa(client, sql)
        assert r.status_code == 422, sql
    assert "um comando" in _previa(client, "SELECT * FROM titulos; DROP TABLE titulos").json()["detail"]


# ---- visões do dicionário ----------------------------------------------------------------------------

def test_visoes_do_dicionario_listam_so_o_permitido(client):
    sql = "SELECT modulo, tabela FROM vw_dicionario_tabelas ORDER BY modulo, tabela"
    executor.validar(sql)
    _, token = _analista(client)
    r = _previa(client, sql, _bearer(token), max_linhas=5000)
    assert r.status_code == 200, r.text
    linhas = r.json()["linhas"]
    nomes = {t for _, t in linhas}
    assert ["FINANCEIRO", "titulos"] in linhas and ["NUCLEO", "filiais"] in linhas
    assert not (nomes & executor.tabelas_protegidas())
    assert not (nomes & set(executor.visoes_seguras()))  # as visões de segurança não aparecem
    assert not any(n.startswith(("pg_", "sqlite_", "dic_")) for n in nomes)
    colunas = _previa(client, "SELECT tabela, coluna, referencia FROM vw_dicionario_colunas",
                      _bearer(token), max_linhas=20000).json()["linhas"]
    assert colunas and not [c for _, c, _ in colunas if executor.COLUNA_SENSIVEL.match(c)]
    assert "senha_hash" not in {c for _, c, _ in colunas}
    assert ["titulos", "parceiro_id", "parceiros.id"] in colunas
    # filtrar por SQL: colunas de um módulo que referenciam filiais
    r = _previa(client, "SELECT tabela, coluna FROM vw_dicionario_colunas WHERE modulo = 'FINANCEIRO' "
                        "AND referencia = 'filiais.id' ORDER BY tabela", _bearer(token))
    assert ["titulos", "filial_id"] in r.json()["linhas"]
    # regeneração pela rotina
    assert client.post("/api/consultas/dicionario/regenerar").json()["tabelas"] == len(nomes)


# ---- prévia do editor e edição da consulta no lugar ---------------------------------------------------

def test_previa_executa_o_texto_do_editor_com_as_mesmas_validacoes(client):
    r = _previa(client, "SELECT codigo, razao_social FROM coligadas ORDER BY codigo")
    assert r.status_code == 200 and r.json()["linhas"] and r.json()["colunas"] == ["codigo", "razao_social"]
    for sql, trecho in (("DELETE FROM titulos", "SELECT"), ("SELECT * FROM pg_tables", "catálogos"),
                        ("SELECT * FROM sessoes", "protegida"), ("SELECT * FROM certificados_digitais", "protegida")):
        r = _previa(client, sql)
        assert r.status_code == 422 and trecho in r.json()["detail"], sql
    # variáveis de contexto e limite de linhas valem como no Executar
    r = _previa(client, "SELECT id FROM filiais WHERE coligada_id = :$CODCOLIGADA", max_linhas=1)
    assert r.status_code == 200 and len(r.json()["linhas"]) == 1
    # quem só consulta (sem executar) não usa a prévia
    _, token = _usuario(client, "leitor@erp.local", {"GLOBAIS": [("CONSULTAS_SQL", ["consultar"])]})
    assert _previa(client, "SELECT 1 AS um", _bearer(token)).status_code == 403


def test_editar_a_consulta_01_atualiza_o_mesmo_registro(client):
    c = client.post("/api/consultas-sql", json={"codigo": "01", "titulo": "Empresas",
                                                "sentenca": "SELECT 'A' AS resultado"}).json()
    a = client.post(f"/api/consultas-sql/{c['id']}/executar", json={"parametros": {}}).json()
    assert a["linhas"] == [["A"]]
    r = client.put(f"/api/consultas-sql/{c['id']}", json={
        "codigo": "01", "titulo": "Filiais por código", "sistema": "GLOBAIS",
        "sentenca": "SELECT 'B' AS resultado, :x AS parametro"})
    assert r.status_code == 200, r.text
    assert r.json()["id"] == c["id"] and r.json()["parametros"] == ["x"]
    b = client.post(f"/api/consultas-sql/{c['id']}/executar", json={"parametros": {"x": "1"}}).json()
    assert b["linhas"] == [["B", "1"]]
    salva = client.get(f"/api/consultas-sql/{c['id']}").json()
    assert (salva["id"], salva["codigo"], salva["titulo"]) == (c["id"], "01", "Filiais por código")
    assert [x["codigo"] for x in client.get("/api/consultas-sql").json()].count("01") == 1
    # prévia de uma consulta em edição confere o escopo
    assert _previa(client, "SELECT 1 AS um", consulta_id=999999).status_code == 404
