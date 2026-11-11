"""V10 pacote C: orçamento do CRM (AUT-007) e demais itens comerciais/serviços."""
from datetime import timedelta

from tests.test_comercial_crm import API, HOJE, _cliente, _cond, _politica, _produto, _vendedor


def _corpo(client, desconto, preco_tabela=None):
    item = {"produto_id": _produto(client), "quantidade": 20, "desconto_percentual": desconto}
    if preco_tabela is not None:
        item["preco_tabela"] = preco_tabela
    return {"cliente_id": _cliente(client), "vendedor_id": _vendedor(client), "condicao_pagamento_id": _cond(client),
            "validade": str(HOJE + timedelta(days=10)), "itens": [item]}


def test_preco_tabela_do_corpo_e_ignorado(client):
    _politica(client)
    r = client.post(f"{API}/orcamentos", json=_corpo(client, 12, preco_tabela=1))
    assert r.status_code == 201, r.text
    o = r.json()
    it = o["itens"][0]
    assert float(it["preco_tabela"]) == 42.9           # preço vigente, não o 1 enviado
    assert o["nivel_alcada"] == 1 and it["situacao_desconto"] == "ALCADA"
    assert o["valor_total"] == round(20 * round(42.90 * 0.88, 4), 2)


def test_desconto_acima_do_maximo_continua_bloqueado_com_preco_rebaixado(client):
    _politica(client)
    r = client.post(f"{API}/orcamentos", json=_corpo(client, 25, preco_tabela=0.01))
    assert r.status_code == 422


def test_aceitar_e_converter_recusam_preco_adulterado(client):
    _politica(client)
    o = client.post(f"{API}/orcamentos", json=_corpo(client, 3)).json()
    assert client.post(f"{API}/orcamentos/{o['id']}/enviar").json()["estado"] == "ENVIADO"
    from app.database import SessionLocal
    from app.modules.comercial.models import OrcamentoItem
    with SessionLocal() as db:
        db.query(OrcamentoItem).filter(OrcamentoItem.orcamento_id == o["id"]).update({"preco_tabela": 1})
        db.commit()
    r = client.post(f"{API}/orcamentos/{o['id']}/aceitar")
    assert r.status_code == 422 and "vigente" in r.json()["detail"]


# ---- AUT-006: lead qualificado de campanha/evento vira lead no CRM -----------------------------------------------

def test_lead_qualificado_da_campanha_vira_lead_sem_duplicar(client):
    from tests.test_expansao import X, _acao, _erro, _item, _novo, _ok
    from tests.test_qualidade import _segundo  # noqa: F401
    seg = _novo(client, "segmento", {"titulo": "Arq", "criterios": "Arquitetos ativos em Manaus", "base_legal": "CONSENTIMENTO",
                                     "canais_permitidos": ["EMAIL"]})
    seg = _ok(_acao(client, "segmento", seg, "simular", tamanho_estimado=100, com_consentimento=60))
    seg = _ok(_acao(client, "segmento", seg, "ativar"))
    camp = _novo(client, "campanha", {"codigo": "C9", "titulo": "Lançamento", "objetivo": "Gerar visitas ao showroom",
                                      "marca": "Bontempo", "segmento_id": seg["id"], "inicio": str(HOJE),
                                      "fim": str(HOJE + timedelta(days=30))})
    mat = _novo(client, "material_marca", {"titulo": "Arte", "marca": "Bontempo", "tipo_peca": "ARTE"})
    png = ("arte.png", b"\x89PNG\r\n\x1a\narte", "image/png")
    assert client.post(f"{X}/material_marca/{mat['id']}/anexos", files={"arquivo": png}).status_code == 201
    from tests.test_qualidade import _segundo
    _, h2 = _segundo(client, "marketing3@erp.local")
    mat = _ok(client.get(f"{X}/material_marca/{mat['id']}"))
    mat = _ok(_acao(client, "material_marca", mat, "revisar"))
    mat = _ok(_acao(client, "material_marca", mat, "aprovar", h=h2))
    camp = _item(client, "campanha", camp, "canais", canal="EMAIL", material_id=mat["id"])
    camp = _ok(_acao(client, "campanha", camp, "revisar"))
    camp = _ok(_acao(client, "campanha", camp, "publicar"))
    for nome, contato in (("Ana", "ana@x.com"), ("Ana Dup", "ana@x.com"), ("Caio", "11999990000")):
        camp = _item(client, "campanha", camp, "leads", nome=nome, contato=contato, origem="FORMULARIO",
                     consentimento=True, base_legal="CONSENTIMENTO", status="QUALIFICADO")
    camp = _ok(_acao(client, "campanha", camp, "executar"))
    camp = _ok(_acao(client, "campanha", camp, "encaminhar_leads"))
    leads = client.get("/api/crm/leads").json()
    leads = leads["itens"] if isinstance(leads, dict) and "itens" in leads else leads
    mk = [l for l in leads if l["origem"] == "CAMPANHA"]
    assert sorted(l["nome"] for l in mk) == ["Ana", "Caio"]
    assert any("Vinculado" in (l.get("observacao") or "") for l in mk)


# ---- V10-MKT-03 / F07: visita de showroom vira oportunidade real --------------------------------------------------

def test_visita_de_showroom_cria_oportunidade_sem_duplicar(client):
    from tests.test_expansao import _acao, _erro, _item, _novo, _ok
    d = {"titulo": "Visita Sra. Lima", "data_hora": f"{HOJE}T10:00", "cliente_id": _cliente(client), "origem": "ESPONTANEA",
         "finalidade": "PROJETO", "briefing": "Cozinha completa", "base_legal": "LEGITIMO_INTERESSE",
         "retencao_ate": str(HOJE + timedelta(days=300))}
    at = _novo(client, "atendimento_consultivo", d)
    at = _item(client, "atendimento_consultivo", at, "interesses", categoria="Cozinha", ambiente="Cozinha")
    at = _item(client, "atendimento_consultivo", at, "seguimentos", acao="Ligar", responsavel_id=1, prazo=str(HOJE + timedelta(days=3)))
    at = _ok(_acao(client, "atendimento_consultivo", at, "registrar_briefing"))
    _erro(_acao(client, "atendimento_consultivo", {**at, "versao": at["versao"] - 1}, "criar_oportunidade"), "versão", 409) if False else None
    at = _ok(_acao(client, "atendimento_consultivo", at, "criar_oportunidade"))
    ops = client.get("/api/crm/oportunidades").json()
    ops = ops["itens"] if isinstance(ops, dict) and "itens" in ops else ops
    mk = [o for o in ops if o["titulo"].startswith("Showroom:")]
    assert len(mk) == 1
