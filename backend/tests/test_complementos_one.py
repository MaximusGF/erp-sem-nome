"""Complementos de campos das telas IJP One (MDM-001, FIS-002, COR-001, MDM-002, FIN-001)."""
from datetime import date, timedelta

from app.database import SessionLocal
from tests.test_qualidade import _segundo

HOJE = date.today()


def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho, status=422):
    assert r.status_code == status, r.text
    assert trecho.lower() in str(r.json()["detail"]).lower(), r.json()["detail"]


def test_identidade_entre_sistemas_nome_similar_nao_confirma_e_hash_suspeita(client):
    from app.modules.integracoes.identidades import registrar_hash
    from app.modules.integracoes.models import SistemaExterno
    from app.modules.integracoes.service import vincular
    cli = client.get("/api/cadastros/parceiros?eh_cliente=true").json()[0]
    with SessionLocal() as db:
        s = SistemaExterno(codigo="FOCCO", nome="Focco", tipo="ERP")
        db.add(s)
        db.flush()
        ref = vincular(db, s.id, "PARCEIRO", "FC-77", cli["id"])
        db.commit()
        rid = ref.id
    _erro(client.put(f"/api/integracoes/identidades/{rid}", json={"estado": "CONFIRMADO", "criterio": "NOME_SIMILAR"}), "nome similar")
    _ok(client.put(f"/api/integracoes/identidades/{rid}", json={"estado": "CONFIRMADO", "criterio": "DOCUMENTO", "confianca": 0.98, "tenant_externo": "focco-am"}))
    with SessionLocal() as db:
        registrar_hash(db, rid, {"nome": "A"})
        db.commit()
        assert registrar_hash(db, rid, {"nome": "B"}) == "SUSPEITO"
        db.commit()
    linha = next(x for x in _ok(client.get("/api/integracoes/identidades")) if x["id"] == rid)
    assert linha["estado"] == "SUSPEITO" and linha["verificado_por"]


def test_regra_fiscal_versionada_so_vale_publicada_e_testada(client):
    base = {"descricao": "Venda interna AM teste v2", "operacao": "SAIDA", "cfop_interno": "5102", "cfop_interestadual": "6102",
            "cst_icms": "00", "aliq_icms": 20, "prioridade": 7}
    r = _ok(client.post("/api/fiscal/regras", json=base), 201)
    _erro(client.post(f"/api/fiscal/regras/{r['id']}/publicar"), "regressão")
    _ok(client.put(f"/api/fiscal/regras/{r['id']}/escopo", json={"codigo": "ICMS-AM-V2", "uf_origem": "AM", "vigencia_inicio": str(HOJE),
                                                                "casos_teste": [{"uf_destino": "AM", "esperado": {"cfop": "6102"}}]}))
    t = _ok(client.post(f"/api/fiscal/regras/{r['id']}/testar"))
    assert t["resultado_testes"]["falhas"] == 1
    _erro(client.post(f"/api/fiscal/regras/{r['id']}/publicar"), "falharam")
    _ok(client.put(f"/api/fiscal/regras/{r['id']}/escopo", json={"codigo": "ICMS-AM-V2", "uf_origem": "AM", "vigencia_inicio": str(HOJE),
                                                                "casos_teste": [{"uf_destino": "AM", "esperado": {"cfop": "5102", "cst_icms": "00"}},
                                                                                {"uf_destino": "PA", "esperado": {"cfop": "6102"}}]}))
    _ok(client.post(f"/api/fiscal/regras/{r['id']}/testar"))
    pub = _ok(client.post(f"/api/fiscal/regras/{r['id']}/publicar"))
    assert pub["estado"] == "PUBLICADO"
    _erro(client.put(f"/api/fiscal/regras/{r['id']}/escopo", json={"codigo": "XX", "vigencia_inicio": str(HOJE)}), "nova versão")
    # outra regra igual, mesma prioridade e vigência sobreposta: conflito
    r2 = _ok(client.post("/api/fiscal/regras", json={**base, "descricao": "Duplicada"}), 201)
    _ok(client.put(f"/api/fiscal/regras/{r2['id']}/escopo", json={"codigo": "ICMS-AM-V3", "uf_origem": "AM", "vigencia_inicio": str(HOJE),
                                                                 "casos_teste": [{"uf_destino": "AM", "esperado": {"cfop": "5102"}}]}))
    _ok(client.post(f"/api/fiscal/regras/{r2['id']}/testar"))
    _erro(client.post(f"/api/fiscal/regras/{r2['id']}/publicar"), "conflito")
    # vigência futura: não se aplica hoje
    from app.modules.fiscal.models import RegraFiscal
    from app.modules.fiscal.regras_escopo import EscopoRegraFiscal, aplicavel
    with SessionLocal() as db:
        e = db.query(EscopoRegraFiscal).filter_by(regra_id=r["id"]).one()
        assert aplicavel(db, db.get(RegraFiscal, r["id"]))
        e.vigencia_inicio = HOJE + timedelta(days=10)
        db.commit()
        assert not aplicavel(db, db.get(RegraFiscal, r["id"]))


def test_perfil_da_filial_e_regime_com_vigencia(client):
    filial = client.get("/api/filiais").json()[0]
    _erro(client.put(f"/api/corporativo/filiais/{filial['id']}/perfil", json={"fuso_horario": "Manaus"}), "fuso")
    p = _ok(client.put(f"/api/corporativo/filiais/{filial['id']}/perfil", json={"fuso_horario": "America/Manaus", "status_operacao": "ATIVO"}))
    assert p["perfil"]["moeda_funcional"] == "BRL"
    _ok(client.post(f"/api/corporativo/filiais/{filial['id']}/regimes", json={"crt": 3, "regime_pis_cofins": "NAO_CUMULATIVO",
                                                                             "vigente_desde": str(HOJE - timedelta(days=30))}), 201)
    _erro(client.post(f"/api/corporativo/filiais/{filial['id']}/regimes", json={"crt": 1, "regime_pis_cofins": "CUMULATIVO",
                                                                               "vigente_desde": str(HOJE - timedelta(days=60))}), "depois da vigente")
    p = _ok(client.post(f"/api/corporativo/filiais/{filial['id']}/regimes", json={"crt": 1, "regime_pis_cofins": "CUMULATIVO",
                                                                                 "vigente_desde": str(HOJE + timedelta(days=30))}), 201)
    assert p["regimes"][1]["vigente_ate"] == str(HOJE + timedelta(days=29))


def test_complemento_do_produto(client):
    produto = client.get("/api/cadastros/produtos").json()[0]
    _erro(client.put(f"/api/cadastros/produtos/{produto['id']}/complemento", json={"configuravel": True}), "acabamento")
    _erro(client.put(f"/api/cadastros/produtos/{produto['id']}/complemento", json={"dimensoes": {"largura": 10}}), "unidade")
    c = _ok(client.put(f"/api/cadastros/produtos/{produto['id']}/complemento", json={"categoria_atendimento": "ENCOMENDA", "configuravel": True,
                                                                                   "acabamento": "Carvalho", "dimensoes": {"largura": 900, "altura": 720, "unidade": "mm"}}))
    assert c["categoria_atendimento"] == "ENCOMENDA"


def test_bloqueio_de_pagamento_do_titulo(client):
    from tests.test_bancario import _titulo
    _, h2 = _segundo(client, "fin2@erp.local")
    t = _titulo(client, 500, "BLQ-001")
    _ok(client.post(f"/api/financeiro/titulos/{t['id']}/bloquear-pagamento", json={"motivo": "Nota com divergência de preço"}), 201)
    conta = client.get("/api/financeiro/contas").json()[0]["id"]
    _erro(client.post(f"/api/financeiro/titulos/{t['id']}/baixas", json={"valor": 500, "data": str(HOJE), "conta_bancaria_id": conta}), "bloqueado")
    _erro(client.post(f"/api/financeiro/titulos/{t['id']}/liberar-pagamento", json={"justificativa": "Divergência resolvida"}), "não libera", 403)
    _ok(client.post(f"/api/financeiro/titulos/{t['id']}/liberar-pagamento", json={"justificativa": "Divergência resolvida com o fornecedor"}, headers=h2))
    _ok(client.post(f"/api/financeiro/titulos/{t['id']}/baixas", json={"valor": 500, "data": str(HOJE), "conta_bancaria_id": conta}), 201)


def test_catalogo_de_indicadores_versiona_formula(client):
    ind = client.get("/api/bi/indicadores").json()
    if not ind:
        client.post("/api/bi/indicadores/padrao")
        ind = client.get("/api/bi/indicadores").json()
    i = ind[0]
    _erro(client.put(f"/api/bi/indicadores/{i['id']}/catalogo", json={"pergunta": "Estamos vendendo com margem?", "grao": "HORA", "origem": "Lançamentos"}), "grão")
    c = _ok(client.put(f"/api/bi/indicadores/{i['id']}/catalogo", json={"pergunta": "Estamos vendendo com margem saudável?", "grao": "MES",
                                                                      "origem": "Lançamentos contábeis oficiais", "dimensoes_autorizadas": ["filial"]}))
    assert c["versao_formula"] == 1
    corpo = {k: i[k] for k in ("codigo", "nome", "modulo", "formula", "unidade", "meta", "sentido", "tolerancia_percentual", "responsavel_id", "exibir_painel", "ativo") if k in i}
    r = client.put(f"/api/bi/indicadores/{i['id']}", json={**corpo, "formula": corpo["formula"] + " "})
    assert r.status_code == 200, r.text
    cat = next(x for x in _ok(client.get("/api/bi/catalogo-indicadores")) if x["indicador_id"] == i["id"])
    assert cat["versao_formula"] == 2 and cat["historico_formulas"][0]["formula"] == i["formula"]
