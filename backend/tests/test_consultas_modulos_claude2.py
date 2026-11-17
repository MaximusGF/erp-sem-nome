"""claude-2: módulos novos no dicionário das Consultas SQL e chat interno protegido."""
from test_consultas_dicionario import _previa


def _modulo_de(dic):
    return {t["nome"]: m["chave"] for m in dic["modulos"] for t in m["tabelas"]}


def test_marketing_engenharia_inteligencia_e_movimentos_tem_modulo_proprio(client):
    dic = client.get("/api/consultas/dicionario").json()
    nomes = {m["chave"]: m["nome"] for m in dic["modulos"]}
    assert nomes["MARKETING"].startswith("Marketing")
    mod = _modulo_de(dic)
    assert mod["exp_registros"] == mod["exp_eventos"] == "MARKETING"
    assert mod["eng_briefings"] == "ENGENHARIA"
    assert mod["int_compromissos"] == "INTELIGENCIA"
    assert mod["movimentos"] == "MOVIMENTOS"
    assert mod["rh_cursos"] == "RH"


def test_chat_interno_nao_entra_em_consulta(client):
    dic = client.get("/api/consultas/dicionario").json()
    assert not {"chat_mensagens", "chat_conversas", "chat_participantes"} & set(_modulo_de(dic))
    r = _previa(client, "SELECT * FROM chat_mensagens")
    assert r.status_code in (403, 422), r.text
