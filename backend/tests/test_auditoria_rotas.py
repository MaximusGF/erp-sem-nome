"""Auditoria de todas as rotas: nenhuma deve devolver 5xx (erro de código).

Enumera o OpenAPI e executa cada rota como administrador:
- GET: com os parâmetros obrigatórios preenchidos e ids reais quando existirem.
- POST/PUT/PATCH: com corpo vazio — deve dar 422 (validação) ou 2xx, nunca 500.
- DELETE: com id inexistente — deve dar 404, nunca 500.
"""
from datetime import date

import pytest

HOJE = str(date.today())
ANO, MES = date.today().year, date.today().month

# valor para cada parâmetro, por nome
VALORES = {
    "id": 1, "uf": "SP", "chave": "faturamento", "operacao": "SAIDA", "imposto": "ICMS", "tipo_id": 1,
    "conta_id": 1, "produto_id": 1, "local_id": 1, "ano": ANO, "mes": MES, "inicio": HOJE, "fim": HOJE,
    "data": HOJE, "de": HOJE, "ate": HOJE, "adiantamento_id": 1, "valor": 1, "agrupar": "status",
    "conta_bancaria_id": 1, "tabela_id": None, "q": None, "limit": 10,
}
# coleções usadas para descobrir um id real por prefixo de rota
COLECOES = {
    "/api/coligadas": "/api/coligadas", "/api/filiais": "/api/filiais",
    "/api/usuarios": "/api/usuarios", "/api/perfis": "/api/perfis",
    "/api/cadastros/parceiros": "/api/cadastros/parceiros", "/api/cadastros/produtos": "/api/cadastros/produtos",
    "/api/cadastros/grupos-parceiro": "/api/cadastros/grupos-parceiro",
    "/api/cadastros/grupos-estoque": "/api/cadastros/grupos-estoque",
    "/api/cadastros/regioes": "/api/cadastros/regioes",
    "/api/cadastros/condicoes-pagamento": "/api/cadastros/condicoes-pagamento",
    "/api/cadastros/naturezas": "/api/cadastros/naturezas", "/api/cadastros/vendedores": "/api/cadastros/vendedores",
    "/api/cadastros/produtos-fornecedor": "/api/cadastros/produtos-fornecedor",
    "/api/movimentos/tipos": "/api/movimentos/tipos", "/api/movimentos/tabelas-preco": "/api/movimentos/tabelas-preco",
    "/api/movimentos": "/api/movimentos",
    "/api/estoque/locais": "/api/estoque/locais",
    "/api/fiscal/regras": "/api/fiscal/regras",
    "/api/financeiro/contas": "/api/financeiro/contas", "/api/financeiro/titulos": "/api/financeiro/titulos",
    "/api/financeiro/tipos-documento": "/api/financeiro/tipos-documento",
    "/api/contabil/contas": "/api/contabil/contas", "/api/contabil/centros-custo": "/api/contabil/centros-custo",
    "/api/contabil/historicos": "/api/contabil/historicos", "/api/contabil/lancamentos": "/api/contabil/lancamentos",
    "/api/contabil/eventos": "/api/contabil/eventos",
    "/api/patrimonio/grupos": "/api/patrimonio/grupos", "/api/patrimonio/bens": "/api/patrimonio/bens",
    "/api/folha/cargos": "/api/folha/cargos", "/api/folha/departamentos": "/api/folha/departamentos",
    "/api/folha/eventos": "/api/folha/eventos", "/api/folha/funcionarios": "/api/folha/funcionarios",
    "/api/consultas-sql": "/api/consultas-sql",
}
# rotas que mudam senha/sessão do administrador do teste e invalidariam as demais chamadas
IGNORAR = {("/api/auth/logout", "post"), ("/api/auth/trocar-senha", "post"), ("/api/auth/login", "post")}


def _ids_reais(client) -> dict[str, int]:
    ids = {}
    for prefixo, url in COLECOES.items():
        r = client.get(url)
        if r.status_code == 200 and isinstance(r.json(), list) and r.json():
            primeiro = r.json()[0]
            if isinstance(primeiro, dict) and "id" in primeiro:
                ids[prefixo] = primeiro["id"]
    return ids


def _substituir(caminho: str, params: list, ids: dict[str, int]) -> str | None:
    url = caminho
    for p in params:
        if p.get("in") != "path":
            continue
        nome = p["name"]
        if nome == "id":
            base = caminho.split("/{")[0]
            valor = ids.get(base, 1)
        else:
            valor = VALORES.get(nome, 1)
        url = url.replace(f"{{{nome}}}", str(valor))
    return url


def _query(params: list) -> dict:
    q = {}
    for p in params:
        if p.get("in") != "query":
            continue
        nome = p["name"]
        obrigatorio = p.get("required", False)
        if nome in VALORES and VALORES[nome] is not None:
            if obrigatorio or nome in ("ano", "mes", "inicio", "fim", "de", "ate", "data", "agrupar"):
                q[nome] = VALORES[nome]
        elif obrigatorio:
            q[nome] = 1
    return q


def _rotas(client):
    openapi = client.get("/api/openapi.json")
    if openapi.status_code != 200:  # docs desabilitada: pega direto do app
        from app.main import app
        spec = app.openapi()
    else:
        spec = openapi.json()
    for caminho, metodos in spec["paths"].items():
        for metodo, info in metodos.items():
            if metodo in ("get", "post", "put", "patch", "delete"):
                yield caminho, metodo, info.get("parameters", [])


def test_nenhuma_rota_retorna_erro_de_codigo(client, monkeypatch):
    """Executa todas as rotas e falha se alguma devolver 5xx."""
    monkeypatch.setenv("ENABLE_DOCS", "true")
    ids = _ids_reais(client)
    falhas, executadas = [], 0
    for caminho, metodo, params in _rotas(client):
        if (caminho, metodo) in IGNORAR:
            continue
        url = _substituir(caminho, params, ids)
        qs = _query(params)
        if metodo == "delete":
            url = url.replace("/1", "/999999") if url.endswith("/1") else url
        try:
            if metodo == "get":
                r = client.get(url, params=qs)
            elif metodo in ("post", "put", "patch"):
                r = client.request(metodo.upper(), url, params=qs, json={})
            else:
                r = client.delete(url, params=qs)
        except Exception as exc:  # noqa: BLE001 - exceção não tratada também é erro de código
            falhas.append(f"{metodo.upper()} {caminho} -> EXCEÇÃO {type(exc).__name__}: {exc}")
            continue
        executadas += 1
        if r.status_code >= 500:
            falhas.append(f"{metodo.upper()} {caminho} -> {r.status_code} {r.text[:200]}")
    assert executadas > 100, f"poucas rotas executadas: {executadas}"
    assert not falhas, "Rotas com erro de código:\n" + "\n".join(falhas)


def test_rotas_de_listagem_respondem_200(client):
    """Toda coleção principal deve listar sem erro (contrato das telas)."""
    problemas = []
    for url in COLECOES.values():
        r = client.get(url)
        if r.status_code != 200:
            problemas.append(f"{url} -> {r.status_code} {r.text[:150]}")
    assert not problemas, "Listagens com problema:\n" + "\n".join(problemas)


@pytest.mark.parametrize("cubo", [
    "faturamento", "devolucoes_venda", "pedidos_venda", "compras", "devolucoes_compra", "pedidos_compra",
    "recebimentos", "pagamentos", "recebimentos_baixados", "pagamentos_baixados", "contabilidade",
    "orcamento_contabil", "estoque",
])
def test_todos_os_cubos_executam(client, cubo):
    meta = client.get(f"/api/cubos/{cubo}").json()
    assert meta["medidas"], cubo
    linhas = [meta["dimensoes"][0]["chave"]] if meta["dimensoes"] else []
    medidas = [m["chave"] for m in meta["medidas"]]
    r = client.post(f"/api/cubos/{cubo}/executar", json={"linhas": linhas, "medidas": medidas})
    assert r.status_code == 200, f"{cubo}: {r.text[:300]}"
    assert "registros" in r.json()
