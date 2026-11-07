"""Engenharia — briefing versionado, desenvolvimento técnico, revisões presas ao hash, liberação e aceite (IJPX-006)."""
import hashlib

from app.database import SessionLocal
from tests.test_engenharia import E, _erro, _ok, _pronto, equipe  # noqa: F401 (fixture)

DOC = ("cozinha-r0.pdf", b"%PDF-1.4 desenho da cozinha R0", "application/pdf")
DOC1 = ("cozinha-r1.pdf", b"%PDF-1.4 desenho da cozinha R1 corrigido", "application/pdf")
ITEM = {"codigo": "M1", "descricao": "Armário superior", "material": "MDF 18mm", "acabamento": "Branco TX",
        "largura_mm": 1200, "altura_mm": 700, "profundidade_mm": 350, "eletrica": "1 ponto LED"}


def _medicao_aprovada(ambiente_id):
    from app.modules.engenharia.models import AmbienteEngenharia
    with SessionLocal() as db:
        db.get(AmbienteEngenharia, ambiente_id).situacao = "APROVADO"
        db.commit()


def _briefing(client, c, h):
    corpo = {"estilo": "Contemporâneo", "moradores": "Casal com duas crianças; cozinha muito usada",
             "necessidades": "Ilha com cooktop e muito armazenamento", "stakeholders": [
                 {"nome": "Helena", "papel": "Cliente", "decisor": False}]}
    _erro(client.post(f"{E}/contratos/{c['id']}/briefings", json=corpo, headers=h), "decisor")
    corpo["stakeholders"][0]["decisor"] = True
    b = _ok(client.post(f"{E}/contratos/{c['id']}/briefings", json=corpo, headers=h), 201)
    return _ok(client.post(f"{E}/briefings/{b['id']}/aprovar", json={"evidencia": "Aprovado por e-mail em 05/11",
                                                                    "versao": b["versao"]}, headers=h))


def test_revisao_presa_ao_hash_apontamento_critico_bloqueia_e_aceite_do_cliente(client, equipe):
    cons_id, h_cons = equipe["CONSULTOR"]
    lider_id, h_lider = equipe["LIDER"]
    ger_id, h_ger = equipe["GERENTE"]
    c = _pronto(client, h_cons)
    amb = c["ambientes_detalhe"][0]
    ini = {"ambiente_id": amb["id"], "projetista_id": cons_id}
    _erro(client.post(f"{E}/contratos/{c['id']}/desenvolvimentos", json=ini, headers=h_cons), "medição aprovada")
    _medicao_aprovada(amb["id"])
    _erro(client.post(f"{E}/contratos/{c['id']}/desenvolvimentos", json=ini, headers=h_cons), "briefing")
    b = _briefing(client, c, h_cons)
    assert b["status"] == "APROVADO" and b["numero"] == 1
    d = _ok(client.post(f"{E}/contratos/{c['id']}/desenvolvimentos", json=ini, headers=h_cons), 201)
    assert d["status"] == "EM_DESENVOLVIMENTO" and d["revisao_atual"] == 0

    _erro(client.post(f"{E}/desenvolvimentos/{d['id']}/submeter", json={"versao": d["versao"]}, headers=h_cons), "documento técnico")
    d = _ok(client.post(f"{E}/desenvolvimentos/{d['id']}/documento", files={"arquivo": DOC}, headers=h_cons), 201)
    _erro(client.put(f"{E}/desenvolvimentos/{d['id']}/revisao", json={"itens": [ITEM, ITEM], "versao": d["versao"]},
                     headers=h_cons), "repetido")
    d = _ok(client.put(f"{E}/desenvolvimentos/{d['id']}/revisao", json={"versao_descritivo": "Layout com ilha",
                                                                       "itens": [{**ITEM, "largura_mm": None}], "versao": d["versao"]}, headers=h_cons))
    _erro(client.post(f"{E}/desenvolvimentos/{d['id']}/submeter", json={"versao": d["versao"]}, headers=h_cons), "mm são obrigatórias")
    d = _ok(client.put(f"{E}/desenvolvimentos/{d['id']}/revisao", json={"itens": [ITEM], "versao": d["versao"]}, headers=h_cons))
    d = _ok(client.post(f"{E}/desenvolvimentos/{d['id']}/submeter", json={"versao": d["versao"]}, headers=h_cons))
    assert d["status"] == "EM_CONFERENCIA" and d["revisoes"][0]["status"] == "SUBMETIDA"
    _erro(client.post(f"{E}/desenvolvimentos/{d['id']}/documento", files={"arquivo": DOC1}, headers=h_cons), "congelada")
    # quem desenhou não confere
    assert client.post(f"{E}/desenvolvimentos/{d['id']}/apontamentos", json={
        "item": "M1", "gravidade": "MENOR", "localizacao": "Parede A", "descricao": "Conferir puxador"}, headers=h_cons).status_code == 403
    _erro(client.post(f"{E}/desenvolvimentos/{d['id']}/devolver", json={"parecer": "Corrigir o projeto", "versao": d["versao"]},
                      headers=h_lider), "apontamento")
    d = _ok(client.post(f"{E}/desenvolvimentos/{d['id']}/apontamentos", json={
        "item": "M1", "gravidade": "CRITICA", "localizacao": "Parede A, sobre o cooktop",
        "descricao": "Armário sobre o cooktop sem distância mínima da coifa"}, headers=h_lider), 201)
    sha_r0 = hashlib.sha256(DOC[1]).hexdigest()
    _erro(client.post(f"{E}/desenvolvimentos/{d['id']}/aprovar", json={"hash_documento": sha_r0, "parecer": "Tudo certo aqui",
                                                                      "versao": d["versao"]}, headers=h_lider), "crítico")
    d = _ok(client.post(f"{E}/desenvolvimentos/{d['id']}/devolver", json={"parecer": "Corrigir a altura sobre o cooktop",
                                                                          "versao": d["versao"]}, headers=h_lider))
    assert d["status"] == "REVISAO_REQUERIDA"
    d = _ok(client.post(f"{E}/desenvolvimentos/{d['id']}/nova-revisao", json={"motivo": "Correção do apontamento crítico",
                                                                              "versao": d["versao"]}, headers=h_cons))
    assert d["revisao_atual"] == 1 and d["revisoes"][1]["itens"][0]["codigo"] == "M1"
    d = _ok(client.post(f"{E}/desenvolvimentos/{d['id']}/documento", files={"arquivo": DOC1}, headers=h_cons), 201)
    d = _ok(client.put(f"{E}/desenvolvimentos/{d['id']}/revisao", json={"itens": [{**ITEM, "altura_mm": 600}], "versao": d["versao"]},
                       headers=h_cons))
    _erro(client.post(f"{E}/desenvolvimentos/{d['id']}/submeter", json={"versao": d["versao"]}, headers=h_cons), "sem tratativa")
    ap = d["revisoes"][0]["apontamentos"][0]
    _erro(client.post(f"{E}/desenvolvimentos/{d['id']}/apontamentos/{ap['id']}/tratar", json={
        "estado": "ACEITO_RESSALVA", "tratativa": "Aceito assim mesmo"}, headers=h_lider), "crítico")
    d = _ok(client.post(f"{E}/desenvolvimentos/{d['id']}/apontamentos/{ap['id']}/tratar", json={
        "estado": "CORRIGIDO", "tratativa": "Altura reduzida para 600 mm"}, headers=h_cons))
    dif = _ok(client.get(f"{E}/desenvolvimentos/{d['id']}/revisoes/1/diff", headers=h_lider))
    assert dif["alterados"][0]["campos"]["altura_mm"] == [700, 600] and dif["documento_mudou"]
    d = _ok(client.post(f"{E}/desenvolvimentos/{d['id']}/submeter", json={"versao": d["versao"]}, headers=h_cons))
    # aprovação presa ao hash: hash da R0 não aprova a R1
    _erro(client.post(f"{E}/desenvolvimentos/{d['id']}/aprovar", json={"hash_documento": sha_r0, "parecer": "Aprovado tecnicamente",
                                                                      "versao": d["versao"]}, headers=h_lider), "hash", 409)
    d = _ok(client.post(f"{E}/desenvolvimentos/{d['id']}/pendencias", json={"descricao": "Confirmar modelo da coifa com o cliente",
                                                                            "prazo": "2099-01-01", "critica": True}, headers=h_lider), 201)
    sha_r1 = hashlib.sha256(DOC1[1]).hexdigest()
    _erro(client.post(f"{E}/desenvolvimentos/{d['id']}/aprovar", json={"hash_documento": sha_r1, "parecer": "Aprovado tecnicamente",
                                                                      "versao": d["versao"]}, headers=h_lider), "pendência")
    d = _ok(client.post(f"{E}/desenvolvimentos/{d['id']}/pendencias/{d['pendencias'][0]['id']}/resolver", json={
        "evidencia": "Cliente confirmou a coifa de 90 cm"}, headers=h_cons))
    d = _ok(client.post(f"{E}/desenvolvimentos/{d['id']}/aprovar", json={"hash_documento": sha_r1, "parecer": "Aprovado tecnicamente",
                                                                        "versao": d["versao"]}, headers=h_lider))
    assert d["status"] == "APROVADO" and d["aprovada_numero"] == 1 and d["aprovada_hash"] == sha_r1
    assert client.post(f"{E}/desenvolvimentos/{d['id']}/liberar", json={"versao": d["versao"]}, headers=h_lider).status_code == 403
    d = _ok(client.post(f"{E}/desenvolvimentos/{d['id']}/liberar", json={"versao": d["versao"]}, headers=h_ger))
    assert d["status"] == "LIBERADO"
    d = _ok(client.post(f"{E}/desenvolvimentos/{d['id']}/entregar", json={"versao": d["versao"]}, headers=h_ger))
    _erro(client.post(f"{E}/desenvolvimentos/{d['id']}/aceite", json={"revisao": 0, "aceito": True, "cliente_nome": "Helena",
                                                                     "evidencia": "Termo assinado", "versao": d["versao"]}, headers=h_cons), "R1", 409)
    d = _ok(client.post(f"{E}/desenvolvimentos/{d['id']}/aceite", json={
        "revisao": 1, "aceito": True, "cliente_nome": "Helena Costa", "evidencia": "Termo de aceite assinado em 06/11",
        "ressalvas": ["Confirmar cor do puxador na montagem"], "versao": d["versao"]}, headers=h_cons))
    assert d["status"] == "ACEITO" and d["ressalvas"]
    tipos = [e["event_type"] for e in _ok(client.get(f"{E}/desenvolvimentos/{d['id']}/eventos-dominio", headers=h_ger))]
    assert tipos.count("technical_revision_released") == 1 and "technical_deliverable_accepted" in tipos
    # mudança depois do aceite: nova revisão, a aceita fica no histórico
    d = _ok(client.post(f"{E}/desenvolvimentos/{d['id']}/mudanca", json={"motivo": "Cliente trocou o cooktop por indução",
                                                                         "versao": d["versao"]}, headers=h_ger))
    assert d["status"] == "EM_DESENVOLVIMENTO" and d["revisao_atual"] == 2 and d["revisoes"][1]["status"] == "APROVADA"


def test_briefing_aprovado_nao_muda_e_nova_versao_substitui(client, equipe):
    _, h_cons = equipe["CONSULTOR"]
    c = _pronto(client, h_cons)
    b = _briefing(client, c, h_cons)
    _erro(client.put(f"{E}/briefings/{b['id']}", json={"estilo": "Clássico", "moradores": "Casal com duas crianças",
                                                       "necessidades": "Ilha com cooktop e armazenamento",
                                                       "stakeholders": [{"nome": "Helena", "papel": "Cliente", "decisor": True}],
                                                       "versao": b["versao"]}, headers=h_cons), "nova versão")
    b2 = _ok(client.post(f"{E}/contratos/{c['id']}/briefings", json={
        "estilo": "Clássico", "moradores": "Casal com duas crianças", "necessidades": "Ilha sem cooktop",
        "stakeholders": [{"nome": "Helena", "papel": "Cliente", "decisor": True}]}, headers=h_cons), 201)
    _ok(client.post(f"{E}/briefings/{b2['id']}/aprovar", json={"evidencia": "Nova reunião com a cliente", "versao": b2["versao"]},
                    headers=h_cons))
    estados = {x["numero"]: x["status"] for x in _ok(client.get(f"{E}/contratos/{c['id']}/briefings", headers=h_cons))}
    assert estados == {1: "SUBSTITUIDO", 2: "APROVADO"}
