"""Serviços — OS em campo (despacho por habilidade, visitas, pausas, validação, reabertura) e aceite com pendências."""
from datetime import datetime, timedelta

from app.database import SessionLocal
from tests.test_servicos import API, _cliente, _dia_util, _servico, _tecnico


def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho, status=422):
    assert r.status_code == status, r.text
    assert trecho.lower() in str(r.json()["detail"]).lower(), r.json()["detail"]


def _execucao_aberta(os_id):
    from app.modules.servicos.models import ExecucaoOS
    from sqlalchemy import select
    with SessionLocal() as db:
        return db.scalar(select(ExecucaoOS.id).where(ExecucaoOS.os_id == os_id, ExecucaoOS.estado == "EM_ANDAMENTO"))


def _ida_a_campo(client, os_id):
    _ok(client.post(f"{API}/ordens/{os_id}/campo/despachar"))
    _ok(client.post(f"{API}/ordens/{os_id}/campo/entrada", json={"latitude": -3.1, "longitude": -60.02}))
    eid = _execucao_aberta(os_id)
    agora = datetime.now()
    _ok(client.put(f"{API}/execucoes/{eid}", json={"chegada": (agora - timedelta(hours=2)).isoformat(timespec="seconds"),
                                                   "saida": agora.isoformat(timespec="seconds"), "procedimentos": "Instalação do painel", "itens": []}))
    _ok(client.post(f"{API}/ordens/{os_id}/campo/saida", json={"ocorrencia": "Cliente acompanhou"}))


def test_os_em_campo_validacao_reabertura_e_aceite_com_pendencia(client):
    s = _servico(client, codigo="CAMPO-01", garantia_dias=0)
    tec = _tecnico(client)
    os_ = _ok(client.post(f"{API}/ordens", json={"cliente_id": _cliente(client), "servico_id": s["id"], "descricao_escopo": "Instalação",
                                                 "atividades": [{"tarefa": "Instalar painel", "servico_id": s["id"], "horas_previstas": 2}]}), 201)
    oid = os_["id"]
    c = _ok(client.get(f"{API}/ordens/{oid}/campo"))
    ativ = c["tarefas"][0]["atividade_id"]
    _ok(client.put(f"{API}/ordens/{oid}/campo/tarefas", json={"tarefas": [{"atividade_id": ativ, "habilidade": "ELETRICA", "tempo_previsto_min": 90}]}))
    dia = _dia_util(client, tec["id"])
    _ok(client.post(f"{API}/ordens/{oid}/agendar", json={"tecnico_id": tec["id"], "inicio": f"{dia}T09:00:00", "fim": f"{dia}T11:00:00"}))
    _erro(client.post(f"{API}/ordens/{oid}/campo/entrada", json={}), "Despache")
    _erro(client.post(f"{API}/ordens/{oid}/campo/despachar"), "habilidades")
    with SessionLocal() as db:  # tarefa ajustada para uma habilidade do técnico
        from app.modules.servicos.campo import TarefaCampo
        from sqlalchemy import select
        db.scalar(select(TarefaCampo).where(TarefaCampo.atividade_id == ativ)).habilidade = "INSTALACAO"
        db.commit()
    _ok(client.post(f"{API}/ordens/{oid}/campo/despachar"))
    _erro(client.post(f"{API}/ordens/{oid}/campo/entrada", json={"latitude": -3.1}), "latitude e longitude")
    c = _ok(client.post(f"{API}/ordens/{oid}/campo/entrada", json={}))
    assert c["estado"] == "EM_EXECUCAO" and c["visitas"][0]["latitude"] is None
    _erro(client.post(f"{API}/ordens/{oid}/campo/concluir"), "saída")
    c = _ok(client.post(f"{API}/ordens/{oid}/campo/pausar", json={"motivo": "Aguardando liberação da energia"}))
    _erro(client.post(f"{API}/ordens/{oid}/campo/concluir"), "Retome")
    _ok(client.post(f"{API}/ordens/{oid}/campo/retomar"))
    eid = _execucao_aberta(oid)
    agora = datetime.now()
    _ok(client.put(f"{API}/execucoes/{eid}", json={"chegada": (agora - timedelta(hours=1)).isoformat(timespec="seconds"),
                                                   "saida": agora.isoformat(timespec="seconds"), "procedimentos": "Instalação do painel", "itens": []}))
    _ok(client.post(f"{API}/ordens/{oid}/campo/saida", json={}))
    c = _ok(client.post(f"{API}/ordens/{oid}/campo/concluir"))
    assert c["estado"] == "CONCLUIDA" and c["validacao"] == "SOLICITADA" and len(c["pausas"]) == 1
    _erro(client.post(f"{API}/ordens/{oid}/aceites"), "pós-venda valida")
    c = _ok(client.post(f"{API}/ordens/{oid}/campo/validar", json={"aprovado": False, "parecer": "Painel desalinhado na vistoria"}))
    assert c["estado"] == "AGENDADA" and c["reaberturas"] == 1
    _ida_a_campo(client, oid)
    _ok(client.post(f"{API}/ordens/{oid}/campo/concluir"))
    c = _ok(client.post(f"{API}/ordens/{oid}/campo/validar", json={"aprovado": True, "parecer": "Conferido por foto e ligação"}))
    assert c["validacao"] == "VALIDADA" and len(c["visitas"]) == 2
    c = _ok(client.post(f"{API}/ordens/{oid}/aceites"), 201)
    aid = c["aceites"][0]["id"]
    base = {"responsavel_aceite": "Helena Costa", "assinatura": "data:image/png;base64,AAAA",
            "checklist": [{"item": "Painel alinhado", "resultado": "NOK"}]}
    _erro(client.post(f"{API}/ordens/{oid}/aceites/{aid}/decidir", json={**base, "resultado": "REJEITADO", "motivo": "Painel ainda torto"}), "foto")
    base["checklist"][0]["foto_sha256"] = "a" * 64
    _erro(client.post(f"{API}/ordens/{oid}/aceites/{aid}/decidir", json={**base, "resultado": "REJEITADO", "motivo": "Painel ainda torto"}), "ressalvas")
    c = _ok(client.post(f"{API}/ordens/{oid}/aceites/{aid}/decidir", json={**base, "resultado": "REJEITADO", "motivo": "Painel ainda torto",
                                                                          "ressalvas": [{"descricao": "Alinhar o painel", "acao": "Nova regulagem",
                                                                                         "prazo": str(dia)}]}))
    assert c["estado"] == "CONCLUIDA" and c["aceites"][0]["status"] == "PENDENCIAS"  # o serviço executado continua
    _erro(client.post(f"{API}/ordens/{oid}/aceites"), "pendências")
    rid = c["aceites"][0]["ressalvas"][0]["id"]
    _erro(client.post(f"{API}/ordens/{oid}/aceites/{aid}/encerrar-pendencias"), "abertas")
    _ok(client.post(f"{API}/ordens/{oid}/aceites/{aid}/ressalvas/{rid}/resolver", json={"evidencia": "Regulado e fotografado"}))
    _ok(client.post(f"{API}/ordens/{oid}/aceites/{aid}/encerrar-pendencias"))
    c = _ok(client.post(f"{API}/ordens/{oid}/aceites"), 201)
    aid2 = c["aceites"][-1]["id"]
    c = _ok(client.post(f"{API}/ordens/{oid}/aceites/{aid2}/decidir", json={
        "resultado": "ACEITO", "responsavel_aceite": "Helena Costa", "assinatura": "Helena Costa",
        "checklist": [{"item": "Painel alinhado", "resultado": "OK"}]}))
    assert c["estado"] == "ACEITA" and c["aceites"][-1]["tentativa"] == 2 and len(c["aceites"][-1]["assinatura_sha256"]) == 64
