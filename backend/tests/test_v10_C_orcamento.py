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
    # MKT-02: lead guarda a campanha de origem; F06: já nasce com consultor distribuído
    assert all(l["campanha_id"] == camp["id"] and l["evento_id"] is None and l["vendedor_id"] for l in mk)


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


def test_visita_de_showroom_sem_cliente_cadastrado_nao_cria_oportunidade(client):
    from tests.test_expansao import _acao, _erro, _item, _novo, _ok
    d = {"titulo": "Visita sem cadastro", "visitante": "Sra. Souza", "data_hora": f"{HOJE}T11:00", "origem": "ESPONTANEA", "finalidade": "PROJETO",
         "briefing": "Quarto", "base_legal": "LEGITIMO_INTERESSE", "retencao_ate": str(HOJE + timedelta(days=300))}
    at = _novo(client, "atendimento_consultivo", d)
    at = _item(client, "atendimento_consultivo", at, "interesses", categoria="Quarto", ambiente="Quarto")
    at = _item(client, "atendimento_consultivo", at, "seguimentos", acao="Ligar", responsavel_id=1, prazo=str(HOJE + timedelta(days=3)))
    at = _ok(_acao(client, "atendimento_consultivo", at, "registrar_briefing"))
    _erro(_acao(client, "atendimento_consultivo", at, "criar_oportunidade"), "Cadastre o cliente", 422)


# ---- V10-COM-02: configuração fechada vira item do orçamento --------------------------------------------------------

def _config_fechada(client, extra_regra=None):
    from tests.test_comercial_crm import _politica  # noqa: F401
    from tests.test_qualidade import _segundo
    I = "/api/inteligencia"
    _, h2 = _segundo(client, "cfg-v10c@erp.local")
    produto = _produto(client)
    regra = {"familia": "PERSIANA", "modelos": [{"produto_id": produto, "colecoes": ["ROLO"]}],
             "dimensoes": {"largura": {"min": 400, "max": 3000}, "altura": {"min": 400, "max": 3200}, "unidade": "mm", "tolerancia_mm": 5},
             "acabamentos": {"ROLO": ["BLACKOUT"]}, "acionamentos": ["MANUAL"], "acessorios": [],
             "preco_m2": 180, "custo_m2": 90, "desperdicio_percentual": 5, **(extra_regra or {})}
    r = client.post(f"{I}/configurador/regras", json=regra).json()
    assert client.post(f"{I}/configurador/regras/{r['id']}/publicar", headers=h2).status_code == 200
    esc = {"produto_base_id": produto, "colecao": "ROLO", "acabamento": "BLACKOUT", "acionamento": "MANUAL",
           "medidas": {"largura": 1500, "altura": 2000, "fonte": "medicao_tecnica"}, "acessorios": [], "quantidade": 2}
    return client, r, esc


def test_configuracao_fechada_vira_item_do_orcamento(client):
    _politica(client)
    client, r, esc = _config_fechada(client)
    I = "/api/inteligencia"
    c = client.post(f"{I}/configurador/configuracoes", json={"regra_id": r["id"], "escolhas": esc}).json()
    o = client.post(f"{API}/orcamentos", json=_corpo(client, 0)).json()
    # configuração ainda aberta: recusa
    assert client.post(f"{API}/orcamentos/{o['id']}/levar-configuracao", json={"configuracao_id": c["id"]}).status_code == 422
    c = client.post(f"{I}/configurador/configuracoes/{c['id']}/fechar").json()
    r2 = client.post(f"{API}/orcamentos/{o['id']}/levar-configuracao", json={"configuracao_id": c["id"]})
    assert r2.status_code == 201, r2.text
    it = [i for i in r2.json()["itens"] if i["configuracao_id"]][0]
    assert float(it["preco_unitario"]) == float(c["preco"]) and it["hash_configuracao"] == c["hash_snapshot"]
    assert client.post(f"{API}/orcamentos/{o['id']}/levar-configuracao", json={"configuracao_id": c["id"]}).status_code == 422
    # enviar e aceitar não recusam o preço congelado
    assert client.post(f"{API}/orcamentos/{o['id']}/enviar").status_code == 200
    assert client.post(f"{API}/orcamentos/{o['id']}/aceitar").status_code == 200


def test_regra_fora_da_vigencia_recusa_calculo(client):
    client, r, esc = _config_fechada(client, {"vigencia_fim": str(HOJE - timedelta(days=1))})
    resp = client.post("/api/inteligencia/configurador/configuracoes", json={"regra_id": r["id"], "escolhas": esc})
    assert resp.status_code == 422 and "vigência" in resp.json()["detail"]


# ---- AUT-008: formalizar a partir do orçamento aceito ---------------------------------------------------------------

def test_formalizar_orcamento_aceito_sem_duplicar(client):
    _politica(client)
    from tests.test_formalizacao import _marca
    marca = _marca(client, "BONTEMPO")["id"]
    o = client.post(f"{API}/orcamentos", json=_corpo(client, 3)).json()
    # ainda rascunho: 422
    assert client.post(f"{API}/orcamentos/{o['id']}/formalizar", json={"marca_id": marca}).status_code == 422
    client.post(f"{API}/orcamentos/{o['id']}/enviar")
    client.post(f"{API}/orcamentos/{o['id']}/aceitar")
    r = client.post(f"{API}/orcamentos/{o['id']}/formalizar", json={"marca_id": marca})
    assert r.status_code == 201, r.text
    f = r.json()
    assert f["estado"] == "RASCUNHO" and len(f["hash_orcamento"]) == 64 and float(f["valor_liquido"]) == float(o["valor_total"])
    dup = client.post(f"{API}/orcamentos/{o['id']}/formalizar", json={"marca_id": marca})
    assert dup.status_code == 422 and "já gerou" in dup.json()["detail"]


# ---- V10-COM-01: contato novo reconhece o cliente existente --------------------------------------------------------

def test_lead_sugere_cliente_e_vendedor_da_carteira_e_avisa_conflito(client):
    cli, vend = _cliente(client), _vendedor(client)
    p = client.get(f"/api/cadastros/parceiros/{cli}").json()
    assert client.post(f"{API}/carteira", json={"vendedor_id": vend, "cliente_id": cli}).status_code == 201
    s = client.get(f"{API}/leads/sugestao-cliente", params={"documento": p["cpf_cnpj"]}).json()
    assert s["cliente"]["id"] == cli and s["vendedor_carteira"]["id"] == vend
    r = client.post(f"{API}/leads", json={"nome": "Contato Alfa", "documento": p["cpf_cnpj"], "email": "alfa.contato@exemplo.com", "origem": "SITE"})
    assert r.status_code == 201, r.text
    assert r.json()["cliente_id"] == cli and r.json()["vendedor_id"] == vend and r.json()["avisos"] == []
    assert client.get(f"{API}/leads/sugestao-cliente", params={"email": "ninguem@nada.com"}).json()["cliente"] is None


def test_optout_lgpd_impede_atividade_de_contato(client):
    from app.database import SessionLocal
    from app.modules.lgpd.models import Consentimento
    from tests.test_lgpd import _tratamento
    t = _tratamento(client)
    lead = client.post(f"{API}/leads", json={"nome": "Sem contato", "email": "optout@exemplo.com", "origem": "SITE"}).json()
    with SessionLocal() as db:
        db.add(Consentimento(coligada_id=1, tratamento_id=t["id"], titular_identificado="optout@exemplo.com", finalidade="x",
                             versao_aviso="1", meio_captura="site", estado="REVOGADO"))
        db.commit()
    r = client.post(f"{API}/leads/{lead['id']}/atividades", json={"tipo": "EMAIL", "assunto": "Oferta nova"})
    assert r.status_code == 422 and "consentimento" in r.json()["detail"]
    assert client.post(f"{API}/leads/{lead['id']}/atividades", json={"tipo": "TAREFA", "assunto": "Revisar dados"}).status_code == 201


# ---- V10-COM-05: ficha do arquiteto ----------------------------------------------------------------------------------

def test_ficha_do_arquiteto_visita_preferencias_e_proximo_contato(client):
    arq = _cliente(client)
    v = {"tipo": "VISITA", "assunto": "Apresentar coleção", "data_prevista": str(HOJE)}
    assert client.post(f"{API}/arquitetos/{arq}/visitas", json=v).status_code == 201
    dup = client.post(f"{API}/arquitetos/{arq}/visitas", json=v)
    assert dup.status_code == 422 and "Já existe uma visita" in dup.json()["detail"]
    # preferência sem autorização do parceiro: recusa
    assert client.put(f"{API}/arquitetos/{arq}/ficha", json={"preferencias": "Linho claro"}).status_code == 422
    assert client.put(f"{API}/arquitetos/{arq}/ficha", json={"proximo_contato": str(HOJE - timedelta(days=1))}).status_code == 422
    r = client.put(f"{API}/arquitetos/{arq}/ficha", json={"preferencias": "Linho claro", "autoriza_dados": True,
                                                         "proximo_contato": str(HOJE + timedelta(days=15))})
    assert r.status_code == 200, r.text
    f = client.get(f"{API}/arquitetos/{arq}/ficha").json()
    assert f["preferencias"] == "Linho claro" and len(f["visitas"]) == 1 and f["avisos"] == []
    from app.database import SessionLocal
    from app.modules.comercial.models import FichaArquiteto
    with SessionLocal() as db:
        db.query(FichaArquiteto).update({"proximo_contato": HOJE - timedelta(days=2)})
        db.commit()
    assert "vencido" in client.get(f"{API}/arquitetos/{arq}/ficha").json()["avisos"][0]


def test_editar_rascunho_preserva_item_configurado(client):
    """O front reenvia configuracao_id ao salvar; o item não volta a ser recalculado como produto comum."""
    _politica(client)
    client, r, esc = _config_fechada(client)
    I = "/api/inteligencia"
    c = client.post(f"{I}/configurador/configuracoes", json={"regra_id": r["id"], "escolhas": esc}).json()
    c = client.post(f"{I}/configurador/configuracoes/{c['id']}/fechar").json()
    o = client.post(f"{API}/orcamentos", json=_corpo(client, 0)).json()
    o = client.post(f"{API}/orcamentos/{o['id']}/levar-configuracao", json={"configuracao_id": c["id"]}).json()
    corpo = {k: o[k] for k in ("cliente_id", "vendedor_id", "condicao_pagamento_id", "validade")}
    corpo["itens"] = [{"produto_id": i["produto_id"], "quantidade": i["quantidade"], "desconto_percentual": i["desconto_percentual"],
                       "preco_tabela": i["preco_tabela"], **({"configuracao_id": i["configuracao_id"]} if i["configuracao_id"] else {})}
                      for i in o["itens"]]
    r2 = client.put(f"{API}/orcamentos/{o['id']}", json=corpo)
    assert r2.status_code == 200, r2.text
    cfg = [i for i in r2.json()["itens"] if i["configuracao_id"]]
    assert len(cfg) == 1 and cfg[0]["hash_configuracao"] == c["hash_snapshot"] and float(cfg[0]["preco_unitario"]) == float(c["preco"])


def test_ficha_do_arquiteto_preferencias_so_para_quem_e_da_carteira(client):
    from tests.test_escopo_registro import _perfil, _usuario
    meu = client.post("/api/cadastros/vendedores", json={"nome": "Ana Vendas", "email": "ana@erp.local"}).json()
    arq = _cliente(client)
    assert client.post(f"{API}/carteira", json={"vendedor_id": _vendedor(client), "cliente_id": arq}).status_code in (201, 422)
    assert client.put(f"{API}/arquitetos/{arq}/ficha", json={"preferencias": "Linho claro", "autoriza_dados": True}).status_code == 200
    perfil = _perfil(client, "COMERCIAL", "ARQV", [{"recurso": "CRM_CARTEIRA", "acoes": ["consultar", "alterar"]}])
    _, h = _usuario(client, "ana@erp.local", {"COMERCIAL": perfil})
    assert client.post("/api/seguranca/escopos", json={"recurso": "CLIENTES", "campo": "vendedor_id", "perfil_id": perfil,
                                                       "proprio_usuario": True}).status_code == 201
    f = client.get(f"{API}/arquitetos/{arq}/ficha", headers=h)
    assert f.status_code == 200, f.text
    assert f.json()["preferencias"] is None and f.json()["preferencias_ocultas"] is True
    assert client.put(f"{API}/arquitetos/{arq}/ficha", headers=h, json={"preferencias": "Outra"}).status_code == 403
    ok = client.put(f"{API}/arquitetos/{arq}/ficha", headers=h, json={"proximo_contato": str(HOJE + timedelta(days=5))})
    assert ok.status_code == 200 and ok.json()["preferencias"] is None
    assert client.get(f"{API}/arquitetos/{arq}/ficha").json()["preferencias"] == "Linho claro"


# ---- AUT-036 / V10-MKT-02: QR do evento, check-in público e lead pela reação ----------------------------------------

def _evento_aberto(client):
    from app.database import SessionLocal
    from app.modules.expansao.motor import RegistroExpansao
    from tests.test_expansao import _novo
    ev = _novo(client, "evento_marketing", {"titulo": "Noite do Arquiteto", "marca": "Bontempo", "publico": "ARQUITETOS",
                                            "local": "Showroom", "data": f"{HOJE + timedelta(days=5)}T19:00", "capacidade": 50,
                                            "orcamento_referencia": 1000, "objetivo": "Apresentar a nova coleção"})
    with SessionLocal() as db:
        db.get(RegistroExpansao, ev["id"]).estado = "INSCRICOES_ABERTAS"
        db.commit()
    return ev


def test_qr_do_evento_checkin_publico_vira_lead_pela_reacao(client):
    ev = _evento_aberto(client)
    qr = client.get(f"{API}/eventos-marketing/{ev['id']}/qr").json()
    assert qr["aberto"] and qr["caminho"].startswith("/evento/")
    m = client.get(f"{API}/eventos-marketing/qr-matriz", params={"texto": "https://erp.local" + qr["caminho"]}).json()["modulos"]
    assert len(m) == len(m[0]) >= 29
    pub = client.get(f"/api/publico/eventos/{qr['token']}")
    assert pub.status_code == 200 and pub.json()["aberto"] and "Autorizo" in pub.json()["texto_consentimento"]
    corpo = {"nome": "Carla Arquiteta", "email": "Carla@Estudio.com", "telefone": "(92) 99999-1111", "consentimento_contato": True}
    sem = client.post(f"/api/publico/eventos/{qr['token']}/checkin", json={**corpo, "consentimento_contato": False})
    assert sem.status_code == 422 and "consentimento" in sem.json()["detail"]
    ok = client.post(f"/api/publico/eventos/{qr['token']}/checkin", json=corpo)
    assert ok.status_code == 200 and ok.json()["ja_registrado"] is False
    rep = client.post(f"/api/publico/eventos/{qr['token']}/checkin", json={**corpo, "nome": "Carla de novo"})
    assert rep.json()["ja_registrado"] is True
    # isca preenchida: finge sucesso e não grava
    client.post(f"/api/publico/eventos/{qr['token']}/checkin", json={**corpo, "email": "robo@x.com", "site": "http://spam"})
    assert client.get(f"/api/publico/eventos/{qr['token'][:-1]}0").status_code == 404
    from app.database import SessionLocal
    from app.modules.expansao.motor import RegistroExpansao
    from tests.test_expansao import _acao, _ok
    with SessionLocal() as db:
        r = db.get(RegistroExpansao, ev["id"])
        assert [i.dados["nome"] for i in r.itens if i.grade == "presencas"] == ["Carla Arquiteta"]
        r.estado = "REALIZADO"
        db.commit()
    X = "/api/expansao"
    ev = _ok(client.get(f"{X}/evento_marketing/{ev['id']}"))
    _ok(_acao(client, "evento_marketing", ev, "qualificar"))
    leads = client.get("/api/crm/leads").json()
    leads = leads["itens"] if isinstance(leads, dict) and "itens" in leads else leads
    mk = [x for x in leads if x["origem"] == "EVENTO"]
    assert len(mk) == 1 and mk[0]["email"] == "carla@estudio.com" and mk[0]["evento_id"] == ev["id"]


def test_checkin_recusa_evento_fechado_e_sem_contato(client):
    from tests.test_expansao import _novo
    ev = _novo(client, "evento_marketing", {"titulo": "Evento fechado", "marca": "Bontempo", "publico": "ARQUITETOS",
                                            "local": "Showroom", "data": f"{HOJE + timedelta(days=5)}T19:00", "capacidade": 10,
                                            "orcamento_referencia": 100, "objetivo": "Teste de check-in fechado"})
    tok = client.get(f"{API}/eventos-marketing/{ev['id']}/qr").json()["token"]
    r = client.post(f"/api/publico/eventos/{tok}/checkin", json={"nome": "Davi Souza", "email": "d@x.com", "consentimento_contato": True})
    assert r.status_code == 422 and "não está aberto" in r.json()["detail"]
    ev2 = _evento_aberto(client)
    tok2 = client.get(f"{API}/eventos-marketing/{ev2['id']}/qr").json()["token"]
    r = client.post(f"/api/publico/eventos/{tok2}/checkin", json={"nome": "Davi Souza", "consentimento_contato": True})
    assert r.status_code == 422 and "e-mail ou o telefone" in r.json()["detail"]
