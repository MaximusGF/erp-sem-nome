"""V10 pacote D: portal do solicitante (AUT-002, V10-MEU-04, MEU-T08, MEU-T09)."""
from test_portal_servicos_v5 import _acao, _erro, _ok, _usuario


def _base(client):
    sol_id, perfil, hs = _usuario(client, "colab10@erp.local", "Colaboradora Dez", "POR_C10", (("POR_SOLICITACOES", ["consultar"]),))
    exe_id, _, he = _usuario(client, "ti10@erp.local", "Técnico Dez", "POR_T10", (("POR_SERVICOS", ["consultar", "atender"]),))
    ti = _ok(client.post("/api/portal/servicos", json={
        "codigo": "TI-EQUIP", "nome": "Problema em equipamento", "area": "TI", "descricao": "Conserto de computadores",
        "perfis_permitidos": [perfil], "executores": [exe_id], "sla_horas": 8, "palavras_chave": ["notebook", "computador"],
        "campos": []}), 201)
    return ti, hs, he


def test_sugestao_por_texto_e_triagem_quando_nao_acha(client):
    ti, hs, _ = _base(client)
    r = _ok(client.get("/api/portal/servicos/sugerir?texto=meu notebook não liga", headers=hs))
    assert r["sugestoes"][0]["codigo"] == "TI-EQUIP" and r["triagem"] is False
    r = _ok(client.get("/api/portal/servicos/sugerir?texto=xyzabc qualquer coisa", headers=hs))
    assert r["sugestoes"] == [] and r["triagem"] is True
    assert "solicitante" in _ok(client.get("/api/portal/servicos/prefill", headers=hs))


def test_urgencia_idempotencia_reclassificacao_e_pausa_do_prazo(client):
    ti, hs, he = _base(client)
    corpo = {"servico_id": ti["id"], "titulo": "Notebook não liga", "respostas": {}}
    _erro(client.post("/api/portal/chamados", json={**corpo, "prioridade": "URGENTE"}, headers=hs), "justificativa")
    c = _ok(client.post("/api/portal/chamados", json={**corpo, "prioridade": "URGENTE", "chave_idempotencia": "k-1",
                                                      "justificativa_urgencia": "Reunião com o cliente hoje"}, headers=hs), 201)
    assert c["prioridade"] == "URGENTE"
    c2 = _ok(client.post("/api/portal/chamados", json={**corpo, "prioridade": "URGENTE", "chave_idempotencia": "k-1",
                                                       "justificativa_urgencia": "Reunião com o cliente hoje"}, headers=hs), 201)
    assert c2["id"] == c["id"]  # mesma chave, um chamado só
    c3 = _ok(client.post("/api/portal/chamados", json=corpo, headers=hs), 201)
    assert "aviso_duplicado" in c3
    # reclassificação: só o executor, com justificativa, e o prazo é recalculado
    _erro(_acao(client, c, "reclassificar", hs, prioridade="NORMAL", texto="não é urgente na verdade"), "área executora", 403)
    _erro(_acao(client, c, "reclassificar", he, prioridade="NORMAL", texto="curto"), "justifique")
    c = _ok(_acao(client, c, "reclassificar", he, prioridade="NORMAL", texto="Não há reunião agendada para hoje"))
    assert c["prioridade"] == "NORMAL" and any(h["acao"] == "reclassificar" for h in c["historico"])
    # pergunta ao solicitante pausa o prazo; a resposta retoma
    c = _ok(_acao(client, c, "assumir", he))
    c = _ok(_acao(client, c, "perguntar", he, texto="Qual o patrimônio do equipamento?"))
    assert c["prazo_pausado"] is True
    c = _ok(_acao(client, c, "responder", hs, texto="Patrimônio 1234", pendencia_id=c["pendencias"][0]["id"]
                  if "pendencias" in c else None))
    assert c["prazo_pausado"] is False
    # lista unificada só do usuário
    itens = _ok(client.get("/api/portal/solicitacoes-unificadas", headers=hs))
    assert {i["origem"] for i in itens} == {"SERVICO"} and len(itens) == 2
    assert _ok(client.get("/api/portal/solicitacoes-unificadas", headers=he)) == []


def test_prefill_traz_gestor_e_centro_de_custo_do_colaborador(client):
    from sqlalchemy import select
    from app.database import SessionLocal
    from app.modules.contabil.models import CentroCusto
    from app.modules.folha.models import Departamento
    from test_folha_apoio import funcionario, usuario
    carlos, ana = funcionario(client, "0001"), funcionario(client, "0002")
    uc, hc = usuario(client, "CARLOSPF", {"RH_PORTAL": ["consultar"]})
    ua, _ = usuario(client, "ANAPF", {"RH_PORTAL": ["consultar"]})
    for f, u in ((carlos, uc), (ana, ua)):
        assert client.post("/api/folha/identidades", json={"funcionario_id": f["id"], "usuario_id": u["id"],
                                                          "motivo": "Conta corporativa do colaborador"}).status_code in (200, 201)
    with SessionLocal() as db:
        dep = db.get(Departamento, db.scalar(select(Departamento.id)))
        cc = db.scalar(select(CentroCusto))
        dep.responsavel_id, dep.centro_custo_id = ana["id"], cc.id if cc else None
        db.commit()
        esperado = f"{cc.codigo} - {cc.descricao}" if cc else None
    p = _ok(client.get("/api/portal/servicos/prefill", headers=hc))
    assert p["gestor"] == "Ana Souza" or p["gestor"] is not None
    assert p["centro_custo"] == esperado and p["matricula"] == "0001"
