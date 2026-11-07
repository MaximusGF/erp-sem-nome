"""Domínio 02 — Cadastros mestres (v5 IJPN-02-01 a 02-06): caixa de entrada, Cadastro 360, duplicidades,
mapeamento externo, conflitos de dados e regras de qualidade versionadas."""
from sqlalchemy import select

from app.database import SessionLocal
from tests.test_qualidade import _segundo


def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho, status=422):
    assert r.status_code == status, r.text
    assert trecho.lower() in str(r.json()["detail"]).lower(), r.json()["detail"]


def _agir(client, c, acao, headers=None, **dados):
    return client.post(f"/api/cadastros/casos/{c['id']}/{acao}", json={"versao": c["versao"], **dados}, headers=headers)


def test_caixa_de_entrada_verifica_unicidade_e_separa_quem_pede_de_quem_publica(client):
    _, h2 = _segundo(client, "mdm2@erp.local")
    existente = client.get("/api/cadastros/parceiros?eh_cliente=true").json()[0]
    # mesmo CPF/CNPJ de um cadastro existente: vai para conciliação e não cria outro
    c = _ok(client.post("/api/cadastros/casos", json={"entidade": "PARCEIRO", "dados": {
        "tipo_pessoa": existente["tipo_pessoa"], "cpf_cnpj": existente["cpf_cnpj"], "nome": "Outro nome qualquer", "uf": "AM"}}), 201)
    c = _ok(_agir(client, c, "validar"))
    assert c["estado"] == "EM_CONCILIACAO" and c["verificacao"]["exatas"][0]["id"] == existente["id"]
    _erro(_agir(client, c, "conciliar", texto="Analisado: parece ser um cliente novo"), "mesmo identificador")
    c = _ok(_agir(client, c, "conciliar", vincular_id=existente["id"], texto="É o mesmo cliente: documento idêntico"))
    assert c["estado"] == "PUBLICADO" and c["registro_id"] == existente["id"]

    # estrutura inválida não passa
    ruim = _ok(client.post("/api/cadastros/casos", json={"entidade": "PARCEIRO", "dados": {"tipo_pessoa": "J", "cpf_cnpj": "123", "nome": "X", "uf": "AM"}}), 201)
    _erro(_agir(client, ruim, "validar"), "estrutura inválida")

    novo = _ok(client.post("/api/cadastros/casos", json={"entidade": "PARCEIRO", "dados": {
        "tipo_pessoa": "J", "cpf_cnpj": "45997418000153", "nome": "Marcenaria Nova Era Ltda", "uf": "AM", "eh_fornecedor": True, "eh_cliente": False}}), 201)
    novo = _ok(_agir(client, novo, "validar"))
    assert novo["estado"] == "VERIFICADO"
    _erro(_agir(client, novo, "homologar"), "não o homologa", 403)
    novo = _ok(_agir(client, novo, "homologar", headers=h2))
    _erro(_agir(client, novo, "publicar"), "não o publica", 403)
    novo = _ok(_agir(client, novo, "publicar", headers=h2))
    assert novo["estado"] == "PUBLICADO" and novo["registro_id"]
    v360 = _ok(client.get(f"/api/cadastros/parceiros/{novo['registro_id']}/360"))
    assert v360["homologado"]["origem"] == "CAIXA_ENTRADA" and v360["papeis"] == ["fornecedor"]


def test_importacao_nao_sobrescreve_cadastro_homologado(client):
    _, h2 = _segundo(client, "mdm3@erp.local")
    csv1 = "cpf_cnpj;nome;uf;cidade;fornecedor;email\n19131243000197;Fornecedor Homologado Ltda;AM;Manaus;sim;compras@forn.com.br\n"

    def importar(texto, chave, atualizar=False):
        job = client.post("/api/importacao/jobs", data={"entidade": "PARCEIROS", "idempotency_key": chave},
                          files={"arquivo": ("p.csv", texto.encode("utf-8"), "text/csv")}).json()
        return _ok(client.post(f"/api/importacao/jobs/{job['id']}/executar" + ("?atualizar=true" if atualizar else "")))

    importar(csv1, "mdm-1")
    p = next(x for x in client.get("/api/cadastros/parceiros").json() if x["cpf_cnpj"] == "19131243000197")
    _ok(client.post(f"/api/cadastros/parceiros/{p['id']}/homologar"))
    csv2 = csv1.replace("compras@forn.com.br", "outro@forn.com.br").replace(";Manaus;", ";Manacapuru;")
    importar(csv2, "mdm-2", atualizar=True)
    p2 = next(x for x in client.get("/api/cadastros/parceiros").json() if x["id"] == p["id"])
    assert p2["email"] == "compras@forn.com.br" and p2["cidade"] == "Manaus"  # nada sobrescrito em silêncio
    conf = [x for x in _ok(client.get("/api/cadastros/conflitos-dados")) if x["registro_id"] == p["id"]]
    assert {x["campo"] for x in conf} == {"email", "cidade"}
    email = next(x for x in conf if x["campo"] == "email")
    _ok(client.post(f"/api/cadastros/conflitos-dados/{email['id']}/decidir", json={"aceitar": True, "justificativa": "Confirmado com o fornecedor"}))
    cidade = next(x for x in conf if x["campo"] == "cidade")
    _ok(client.post(f"/api/cadastros/conflitos-dados/{cidade['id']}/decidir", json={"aceitar": False, "justificativa": "Sede continua em Manaus"}))
    p3 = next(x for x in client.get("/api/cadastros/parceiros").json() if x["id"] == p["id"])
    assert p3["email"] == "outro@forn.com.br" and p3["cidade"] == "Manaus"


def test_duplicidade_so_nome_nao_funde_e_falso_positivo_some(client):
    a = _ok(client.post("/api/cadastros/parceiros", json={"tipo_pessoa": "J", "cpf_cnpj": "11222333000181", "nome": "Vidraçaria Cristal Ltda", "uf": "AM",
                                                          "email": "contato@cristal.com.br"}), 201)
    b = _ok(client.post("/api/cadastros/parceiros", json={"tipo_pessoa": "J", "cpf_cnpj": "11222333000262", "nome": "Vidraçaria Cristal Filial", "uf": "AM",
                                                          "email": "contato@cristal.com.br"}), 201)
    c = _ok(client.post("/api/cadastros/parceiros", json={"tipo_pessoa": "J", "cpf_cnpj": "45997418000153", "nome": "Vidraçaria Cristal Ltda", "uf": "SP"}), 201)
    dup = _ok(client.get("/api/cadastros/duplicidades"))
    ab = next(x for x in dup if {x["a"]["id"], x["b"]["id"]} == {a["id"], b["id"]})
    assert ab["fusao_permitida"] is True and "mesmo e-mail" in ab["evidencias"]
    ac = next(x for x in dup if {x["a"]["id"], x["b"]["id"]} == {a["id"], c["id"]})
    assert ac["fusao_permitida"] is False and ac["evidencias"] == ["nome igual"]
    _ok(client.post("/api/cadastros/duplicidades/falso-positivo", json={"a_id": a["id"], "b_id": c["id"], "motivo": "Empresas diferentes em estados diferentes"}), 201)
    assert not any({x["a"]["id"], x["b"]["id"]} == {a["id"], c["id"]} for x in _ok(client.get("/api/cadastros/duplicidades")))
    # fusão aprovada guarda o alias histórico
    _, h2 = _segundo(client, "mdm4@erp.local")
    prop = _ok(client.post("/api/cadastros/saneamento", json={"tipo": "INATIVAR_DUPLICADO", "parceiro_id": b["id"], "principal_id": a["id"],
                                                              "justificativa": "Mesma raiz de CNPJ e mesmo e-mail de contato"}), 201)
    _ok(client.post(f"/api/cadastros/saneamento/{prop['id']}/decidir", json={"aprovar": True, "parecer": "Confirmado: é a mesma empresa"}, headers=h2))
    v = _ok(client.get(f"/api/cadastros/parceiros/{a['id']}/360"))
    assert v["aliases"][0]["documento"] == "11222333000262"


def test_chave_externa_nao_reaponta_em_silencio(client):
    from app.common import RegraNegocio
    from app.modules.integracoes.models import SistemaExterno
    from app.modules.integracoes.service import vincular
    import pytest
    p1, p2 = client.get("/api/cadastros/parceiros").json()[:2]
    with SessionLocal() as db:
        s = SistemaExterno(codigo="SF", nome="Salesforce", tipo="CRM")
        db.add(s)
        db.flush()
        vincular(db, s.id, "PARCEIRO", "ACC-1", p1["id"])
        vincular(db, s.id, "PARCEIRO", "ACC-1", p1["id"])  # mesmo destino: ok
        with pytest.raises(RegraNegocio, match="já aponta"):
            vincular(db, s.id, "PARCEIRO", "ACC-1", p2["id"])
        vincular(db, s.id, "PARCEIRO", "ACC-1", p2["id"], repontar=True)


def test_regra_de_qualidade_versionada_nao_reescreve_avaliacao_antiga(client):
    _, h2 = _segundo(client, "mdm5@erp.local")
    r1 = _ok(client.post("/api/cadastros/regras-qualidade", json={"codigo": "PAR-EMAIL", "entidade": "PARCEIRO", "campo": "email", "tipo": "OBRIGATORIO",
                                                                  "descricao": "Parceiro com e-mail"}), 201)
    _erro(client.post("/api/cadastros/regras-qualidade", json={"codigo": "X-1", "entidade": "PARCEIRO", "campo": "email", "tipo": "REGEX", "parametro": "(",
                                                               "descricao": "Regex quebrada"}), "expressão inválida")
    assert _ok(client.post(f"/api/cadastros/regras-qualidade/{r1['id']}/testar", json={"valor": ""}))["aprovado"] is False
    sim = _ok(client.post(f"/api/cadastros/regras-qualidade/{r1['id']}/simular"))
    _erro(client.post(f"/api/cadastros/regras-qualidade/{r1['id']}/avaliar"), "só regra publicada")
    _erro(client.post(f"/api/cadastros/regras-qualidade/{r1['id']}/publicar"), "não a publica", 403)
    _ok(client.post(f"/api/cadastros/regras-qualidade/{r1['id']}/publicar", headers=h2))
    a1 = _ok(client.post(f"/api/cadastros/regras-qualidade/{r1['id']}/avaliar"))
    assert a1["total"] == sim["total"]
    r2 = _ok(client.post("/api/cadastros/regras-qualidade", json={"codigo": "PAR-EMAIL", "entidade": "PARCEIRO", "campo": "email", "tipo": "REGEX",
                                                                  "parametro": r"[^@]+@[^@]+\.[a-z]{2,}", "descricao": "E-mail em formato válido"}), 201)
    assert r2["versao"] == 2
    _ok(client.post(f"/api/cadastros/regras-qualidade/{r2['id']}/publicar", headers=h2))
    _ok(client.post(f"/api/cadastros/regras-qualidade/{r2['id']}/avaliar"))
    hist = _ok(client.get("/api/cadastros/regras-qualidade/PAR-EMAIL/avaliacoes"))
    assert [h["versao_regra"] for h in hist] == [2, 1] and hist[1]["falhas"] == a1["falhas"]
    estados = {r["versao"]: r["estado"] for r in _ok(client.get("/api/cadastros/regras-qualidade")) if r["codigo"] == "PAR-EMAIL"}
    assert estados == {1: "SUBSTITUIDA", 2: "PUBLICADA"}
