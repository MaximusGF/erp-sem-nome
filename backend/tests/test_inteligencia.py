"""IJP Intelligence (IJP_One_Novas_Telas_Campos INT-001..008 e COM-005)."""
from datetime import date, datetime, timedelta

from app.database import SessionLocal
from tests.test_qualidade import _segundo

AGORA = datetime.now().replace(microsecond=0)
I = "/api/inteligencia"


def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho, status=422):
    assert r.status_code == status, r.text
    assert trecho.lower() in str(r.json()["detail"]).lower(), r.json()["detail"]


def _dossie(client):
    cli = client.get("/api/cadastros/parceiros?eh_cliente=true").json()[0]
    return _ok(client.post("/api/comercial/dossies", json={"cliente_id": cli["id"], "nome_projeto": "Residência Lima"}), 201)["dossie"]["id"]


def _comp(client, dossie, descricao, prazo_dias, tipo="ENTREGA", **extra):
    return _ok(client.post(f"{I}/compromissos", json={"dossie_id": dossie, "tipo": tipo, "descricao": descricao, "area_responsavel": "Logística",
                                                      "prazo": (AGORA + timedelta(days=prazo_dias)).isoformat(), **extra}), 201)


def _acao(client, c, acao, **dados):
    return client.post(f"{I}/compromissos/{c['id']}/{acao}", json={"versao": c["versao"], **dados})


def test_compromissos_dependencias_e_simulacao(client):
    d = _dossie(client)
    _erro(client.post(f"{I}/compromissos", json={"dossie_id": d, "tipo": "ENTREGA", "descricao": "Entregar o mais rápido possível",
                                                 "area_responsavel": "Logística"}), "vaga")
    medir = _comp(client, d, "Medição técnica dos ambientes cozinha e sala", 5, tipo="REVISAO")
    entregar = _comp(client, d, "Entrega dos módulos da cozinha com romaneio assinado", 20)
    instalar = _comp(client, d, "Instalação da cozinha com termo de aceite do cliente", 25, tipo="INSTALACAO")
    _ok(client.post(f"{I}/dependencias", json={"predecessor_id": medir["id"], "sucessor_id": entregar["id"]}), 201)
    _ok(client.post(f"{I}/dependencias", json={"predecessor_id": entregar["id"], "sucessor_id": instalar["id"], "espera_minutos": 1440}), 201)
    _erro(client.post(f"{I}/dependencias", json={"predecessor_id": instalar["id"], "sucessor_id": medir["id"]}), "ciclo")
    _erro(client.post(f"{I}/dependencias", json={"predecessor_id": medir["id"], "sucessor_id": instalar["id"], "espera_minutos": -5}), "negativa")
    # baseline: prazo original não muda; reprogramar exige justificativa e evidência
    medir = _ok(client.get(f"{I}/compromissos?dossie_id={d}")).__iter__().__next__()
    medir = _ok(_acao(client, medir, "baselinar"))
    original = medir["prazo_original"]
    _erro(_acao(client, medir, "reprogramar", novo_prazo=(AGORA + timedelta(days=8)).isoformat()), "justificativa")
    medir = _ok(_acao(client, medir, "reprogramar", novo_prazo=(AGORA + timedelta(days=8)).isoformat(),
                      justificativa="Cliente remarcou a visita técnica", evidencia="email-cliente-0911.pdf"))
    assert medir["prazo_original"] == original and medir["prazo_vigente"] != original
    # entrega bloqueada pelo predecessor
    entregar = next(c for c in _ok(client.get(f"{I}/compromissos?dossie_id={d}")) if c["id"] == entregar["id"])
    assert entregar["status"] == "BLOQUEADO"
    _erro(_acao(client, entregar, "iniciar"), "predecessor")
    # simulação propaga e não grava
    sim = _ok(client.post(f"{I}/simulacoes", json={"dossie_id": d, "tipo_mudanca": "PRAZO",
                                                   "alteracoes": [{"compromisso_id": medir["id"], "atraso_dias": 10}],
                                                   "premissas": [{"fonte": "agenda do medidor", "confianca": "ALTA"}]}), 201)
    atingidos = {a["compromisso_id"] for a in sim["documentos_atingidos"]}
    assert {medir["id"], entregar["id"], instalar["id"]} <= atingidos and sim["revisao"] == "SIMULADA"
    depois = {c["id"]: c for c in _ok(client.get(f"{I}/compromissos?dossie_id={d}"))}
    assert depois[entregar["id"]]["prazo_vigente"] == entregar["prazo_vigente"]  # nada foi gravado
    sim = _ok(client.post(f"{I}/simulacoes/{sim['id']}/revisao", json={"acao": "SOLICITAR_ALTERACAO", "justificativa": "Replanejar com o cliente"}))
    assert sim["solicitacao_alteracao"]["situacao"] == "ABERTA"
    # concluir instalação exige evidência
    medir = depois[medir["id"]]
    medir = _ok(_acao(client, medir, "iniciar"))
    medir = _ok(_acao(client, medir, "concluir"))  # revisão não exige evidência
    entregar = next(c for c in _ok(client.get(f"{I}/compromissos?dossie_id={d}")) if c["id"] == entregar["id"])
    assert entregar["status"] == "PENDENTE"
    entregar = _ok(_acao(client, entregar, "iniciar"))
    _erro(_acao(client, entregar, "concluir"), "evidência")
    _ok(_acao(client, entregar, "concluir", evidencia="romaneio-123-assinado.pdf"))
    assert _ok(client.get(f"{I}/dossies/{d}/saude"))["compromissos"] == 3


def test_radar_de_riscos_detecta_sem_duplicar(client):
    d = _dossie(client)
    c = _comp(client, d, "Pagamento da segunda parcela pelo cliente", -3, tipo="PAGAMENTO", criticidade="ALTA")
    assert _ok(client.post(f"{I}/riscos/detectar"))["novos"] >= 1
    assert _ok(client.post(f"{I}/riscos/detectar"))["novos"] == 0
    r = next(x for x in _ok(client.get(f"{I}/riscos")) if x["referencia"].get("compromisso_id") == c["id"])
    assert r["categoria"] == "PRAZO" and r["severidade"] == "ALTA" and r["probabilidade"] is None
    _erro(client.post(f"{I}/riscos/{r['id']}/probabilidade", json={"versao": r["versao"], "probabilidade": 0.7}), "fonte")
    r = _ok(client.post(f"{I}/riscos/{r['id']}/mitigacao", json={"versao": r["versao"], "texto": "Ligar para o financeiro do cliente",
                                                                 "responsavel": "Cobrança", "prazo": str(date.today() + timedelta(days=2))}))
    _erro(client.post(f"{I}/riscos/{r['id']}/encerrar", json={"versao": r["versao"], "texto": "Cliente pagou a parcela atrasada"}), "evidência")
    r = _ok(client.post(f"{I}/riscos/{r['id']}/encerrar", json={"versao": r["versao"], "texto": "Cliente pagou a parcela atrasada",
                                                                "evidencia": "baixa-titulo-778"}))
    assert r["status"] == "ENCERRADO"


def test_promessa_ctp_explicavel_e_nao_obsoleta(client):
    from app.modules.inteligencia.models import PromessaEntrega
    from tests.test_estoque_wms import _entrar, _local, _produto
    local, produto = _local(client), _produto(client, "1001")
    _entrar(client, produto, 50)
    p = _ok(client.post(f"{I}/promessas", json={"produto_id": produto, "local_id": local, "quantidade": 10, "uf_entrega": "PA",
                                                "com_instalacao": True}), 201)
    assert p["data_estimada"] and p["calculo"]["elegivel"] >= 10 and p["calculo"]["transito_dias_uteis"] == 6 and p["faixa"]["maxima"]
    sem = _ok(client.post(f"{I}/promessas", json={"produto_id": produto, "local_id": local, "quantidade": 100000}), 201)
    assert sem["data_estimada"] is None and sem["alternativas"]
    _erro(client.post(f"{I}/promessas/{sem['id']}/aprovar", json={}), "não há o que prometer")
    _erro(client.post(f"{I}/promessas/{p['id']}/aprovar", json={"data_prometida": str(date.today())}), "anterior à estimada")
    with SessionLocal() as db:
        x = db.get(PromessaEntrega, p["id"])
        x.atualizado_em = datetime.now() - timedelta(hours=30)
        db.commit()
    _erro(client.post(f"{I}/promessas/{p['id']}/aprovar", json={}), "recalcule")
    _ok(client.post(f"{I}/promessas/{p['id']}/recalcular"))
    p = _ok(client.post(f"{I}/promessas/{p['id']}/aprovar", json={}))
    assert p["versao_promessa"] == 1 and p["data_prometida"] == p["data_estimada"]


def test_configurador_valida_compatibilidade_e_assina(client):
    _, h2 = _segundo(client, "configurador2@erp.local")
    produto = client.get("/api/cadastros/produtos").json()[0]["id"]
    regra = {"familia": "PERSIANA", "modelos": [{"produto_id": produto, "colecoes": ["ROLO"]}],
             "dimensoes": {"largura": {"min": 400, "max": 3000}, "altura": {"min": 400, "max": 3200}, "unidade": "mm", "tolerancia_mm": 5},
             "acabamentos": {"ROLO": ["BLACKOUT", "SCREEN5"]}, "acionamentos": ["MANUAL", "MOTOR_RF"],
             "acessorios": [{"codigo": "MOTOR", "preco": 900, "custo": 500, "exige": ["CONTROLE"]}, {"codigo": "CONTROLE", "preco": 150, "custo": 60}],
             "preco_m2": 180, "custo_m2": 90, "desperdicio_percentual": 5}
    _erro(client.post(f"{I}/configurador/regras", json={**regra, "acessorios": [{"codigo": "MOTOR", "exige": ["X"]}]}), "inexistentes")
    r = _ok(client.post(f"{I}/configurador/regras", json=regra), 201)
    _erro(client.post(f"{I}/configurador/regras/{r['id']}/publicar"), "não a publica", 403)
    _ok(client.post(f"{I}/configurador/regras/{r['id']}/publicar", headers=h2))
    base = {"produto_base_id": produto, "colecao": "ROLO", "acabamento": "BLACKOUT", "acionamento": "MOTOR_RF",
            "medidas": {"largura": 1500, "altura": 2000, "fonte": "medicao_tecnica"}, "acessorios": ["MOTOR", "CONTROLE"], "quantidade": 2}
    ruim = _ok(client.post(f"{I}/configurador/configuracoes", json={"regra_id": r["id"], "escolhas": {**base, "acabamento": "LINHO",
                                                                                                    "acessorios": ["MOTOR"], "medidas": {"largura": 5000, "altura": 2000, "fonte": "cliente"}}}), 201)
    opcoes = {e["opcao"] for e in ruim["erros"]}
    assert ruim["valido"] is False and {"acabamento", "acessorio", "largura"} <= opcoes
    _erro(client.post(f"{I}/configurador/configuracoes", json={"regra_id": r["id"], "escolhas": {**base, "preco": 1}}), "override")
    c = _ok(client.post(f"{I}/configurador/configuracoes", json={"regra_id": r["id"], "escolhas": base}), 201)
    assert float(c["quantidade_tecnica"]) == 6.3 and "perda" in c["memoria_calculo"] and float(c["preco"]) == round(6.3 * 180 + 2 * 1050, 2)
    c = _ok(client.post(f"{I}/configurador/configuracoes/{c['id']}/fechar"))
    assert len(c["hash_snapshot"]) == 64
    _erro(client.post(f"{I}/configurador/configuracoes/{c['id']}/fechar"), "já fechada")


def test_passaporte_publico_sem_dados_internos(client):
    produto = client.get("/api/cadastros/produtos").json()[0]["id"]
    forn = client.get("/api/cadastros/parceiros?eh_fornecedor=true").json()[0]["id"]
    _erro(client.post(f"{I}/passaportes", json={"produto_id": produto, "gtin": "7891234567890"}), "gtin inválido")
    _erro(client.post(f"{I}/passaportes", json={"produto_id": produto, "visibilidade": {"fornecedor": "PUBLICO"}}), "não podem ser públicos")
    p = _ok(client.post(f"{I}/passaportes", json={"produto_id": produto, "gtin": "7891234567895", "rastreio": {"lote": "L-2026-11"},
                                                  "variante": {"colecao": "ROLO", "acabamento": "BLACKOUT"},
                                                  "documentos": [{"tipo": "MANUAL", "titulo": "Manual de uso"}], "fornecedor_id": forn,
                                                  "referencias_comerciais": {"nf": "000123"}, "garantia": {"fim": "2028-11-08"}}), 201)
    pub = _ok(client.get(f"/api/publico/passaporte/{p['token']}"))
    assert pub["gtin"] == "7891234567895" and "fornecedor" not in pub and "referencias_comerciais" not in pub and "garantia" not in pub
    assert p["fornecedor"] and p["referencias_comerciais"]["nf"] == "000123"
