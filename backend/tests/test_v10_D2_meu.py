"""V10 pacote D2 — Meu espaço: início (MEU-T01), jornada/ausências (MEU-T06), documentos (V10-MEU-07), perfil e
acessos (MEU-T12). Cada pessoa só vê o que é seu."""
from datetime import timedelta

from sqlalchemy import select

from app.database import SessionLocal
from app.modules.folha.models import Ferias
from test_folha_apoio import HOJE, escala_comercial, funcionario, usuario

P = "/api/folha"


def _vincular(client, f, codigo, perms=None):
    u, cab = usuario(client, codigo, perms or {"RH_PORTAL": ["consultar", "incluir"]})
    r = client.post(f"{P}/identidades", json={"funcionario_id": f["id"], "usuario_id": u["id"],
                                              "motivo": "Conta corporativa do colaborador"})
    assert r.status_code == 201, r.text
    return u, cab


def test_meu_espaco_compoe_so_os_dados_do_proprio_usuario_e_avisa_quem_nao_tem_vinculo(client):
    carlos = funcionario(client, "0001")
    esc = escala_comercial(client, "MEU61")
    assert client.post(f"{P}/escalas/{esc['id']}/atribuir", json={"funcionario_id": carlos["id"],
                                                                   "inicio": str(carlos["data_admissao"])}).status_code == 200
    u, cab = _vincular(client, carlos, "MEUESP1")
    d = client.get(f"{P}/meu-espaco", headers=cab).json()
    assert d["vinculado"] is True and d["colaborador"]["matricula"] == "0001" and d["escala"]["codigo"] == "MEU61"
    assert d["usuario"]["id"] == u["id"] and d["aviso"] is None
    assert len(d["tarefas"]) <= 5 and len(d["notificacoes"]) <= 5
    # outro usuário, sem vínculo: nada do Carlos, só o aviso
    _, cab2 = usuario(client, "MEUESP2", {"RH_PORTAL": ["consultar"]})
    d2 = client.get(f"{P}/meu-espaco", headers=cab2).json()
    assert d2["vinculado"] is False and d2["colaborador"] is None and "vinculado" in d2["aviso"]
    assert client.get(f"{P}/portal/jornada", headers=cab2).json()["vinculado"] is False


def test_jornada_mostra_escala_ferias_e_conflito_com_colegas_do_departamento(client):
    carlos, ana = funcionario(client, "0001"), funcionario(client, "0002")
    esc = escala_comercial(client, "MEU62")
    client.post(f"{P}/escalas/{esc['id']}/atribuir", json={"funcionario_id": carlos["id"],
                                                           "inicio": str(carlos["data_admissao"])})
    _, cab = _vincular(client, carlos, "MEUJOR1")
    ini = HOJE + timedelta(days=40)
    with SessionLocal() as db:
        db.add(Ferias(funcionario_id=carlos["id"], aquisitivo_inicio=ini - timedelta(days=400),
                      aquisitivo_fim=ini - timedelta(days=35), inicio_gozo=ini, dias=10,
                      data_pagamento=ini - timedelta(days=2)))
        db.commit()
    j = client.get(f"{P}/portal/jornada", headers=cab).json()
    assert j["escala"]["codigo"] == "MEU62" and any(x["inicio"] == str(ini) for x in j["ferias"])
    assert len(j["escala"]["dias"]) >= 5
    # a Ana está de férias no mesmo período e no mesmo departamento: o pedido do Carlos avisa
    if ana["departamento_id"] == carlos["departamento_id"] and ana["filial_id"] == carlos["filial_id"]:
        with SessionLocal() as db:
            db.add(Ferias(funcionario_id=ana["id"], aquisitivo_inicio=ini - timedelta(days=400),
                          aquisitivo_fim=ini - timedelta(days=35), inicio_gozo=ini, dias=10,
                          data_pagamento=ini - timedelta(days=2)))
            db.commit()
        c = client.get(f"{P}/portal/ferias/conflito", params={"inicio": str(ini), "dias": 10}, headers=cab).json()
        assert c["colegas_ausentes"] >= 1 and c["nomes"] is None  # colaborador comum: só a quantidade
    assert client.get(f"{P}/portal/ferias/conflito", params={"inicio": str(ini), "dias": 0}, headers=cab).status_code == 422


def test_meus_documentos_comunicado_com_ciencia_e_politica_revogada(client):
    carlos = funcionario(client, "0001")
    _, cab = _vincular(client, carlos, "MEUDOC1")
    c = client.post(f"{P}/comunicados", json={"titulo": "Novo regulamento", "texto": "Leia o regulamento interno",
                                              "publicado_em": str(HOJE)}).json()
    d = client.get(f"{P}/portal/documentos", headers=cab).json()
    assert any(x["id"] == c["id"] and x["ciente"] is False for x in d["comunicados"])
    r = client.post(f"{P}/portal/comunicados/{c['id']}/ciencia", headers=cab)
    assert r.status_code == 201
    assert client.post(f"{P}/portal/comunicados/{c['id']}/ciencia", headers=cab).status_code == 201  # idempotente
    d = client.get(f"{P}/portal/documentos", headers=cab).json()
    assert next(x for x in d["comunicados"] if x["id"] == c["id"])["ciente"] is True
    # comunicado inexistente ou expirado não aceita ciência
    assert client.post(f"{P}/portal/comunicados/99999/ciencia", headers=cab).status_code == 422
    exp = client.post(f"{P}/comunicados", json={"titulo": "Já expirou", "texto": "Aviso antigo do RH",
                                                "publicado_em": str(HOJE - timedelta(days=10)),
                                                "expira_em": str(HOJE - timedelta(days=1))}).json()
    assert client.post(f"{P}/portal/comunicados/{exp['id']}/ciencia", headers=cab).status_code == 422
    # cada um vê só o seu: a ciência do Carlos não aparece para outro usuário
    _, outro = usuario(client, "MEUDOC2", {"RH_PORTAL": ["consultar"]})
    d2 = client.get(f"{P}/portal/documentos", headers=outro).json()
    assert all(x["ciente"] is False for x in d2["comunicados"]) and d2["holerites"] == []


def test_meu_perfil_lista_acessos_idioma_e_pedido_de_acesso_sem_auto_concessao(client):
    carlos = funcionario(client, "0001")
    u, cab = _vincular(client, carlos, "MEUPER1", {"RH_PORTAL": ["consultar", "incluir"]})
    p = client.get(f"{P}/portal/perfil", headers=cab).json()
    assert p["permissoes"]["RH_PORTAL"] and p["acessos"][0]["perfil"] == "MEUPER1" and p["mfa"]["disponivel"] is False
    assert p["idioma"] == "pt-BR"
    assert client.put(f"{P}/portal/perfil/idioma", json={"idioma": "en-US"}, headers=cab).status_code == 200
    assert client.get(f"{P}/portal/perfil", headers=cab).json()["idioma"] == "en-US"
    assert client.put(f"{P}/portal/perfil/idioma", json={"idioma": "klingon"}, headers=cab).status_code == 422
    alvo = client.post("/api/perfis", json={"sistema": "RH", "codigo": "ALVOMEU", "nome": "Gestor de RH",
                                            "permissoes": [{"recurso": "RH_FUNCIONARIOS", "acoes": ["consultar"]}]}).json()
    # sem gestor no organograma o pedido é recusado (ninguém aprova o próprio acesso)
    r = client.post(f"{P}/portal/perfil/solicitar-acesso", json={"perfil_id": alvo["id"],
                                                                 "justificativa": "Preciso consultar funcionários"},
                    headers=cab)
    assert r.status_code == 422 and "gestor" in r.text.lower()
    # com gestor no organograma e aprovador de segurança, nasce a solicitação (nada concedido)
    gestor, _ = usuario(client, "MEUGEST", {"RH_PORTAL": ["consultar"]})
    seg = client.post("/api/perfis", json={"sistema": "GLOBAIS", "codigo": "SEGAPR2", "nome": "Aprova acessos",
                                           "permissoes": [{"recurso": "SEG_SOLICITACOES",
                                                           "acoes": ["consultar", "aprovar"]}]}).json()
    s_u = client.post("/api/usuarios", json={"nome": "Seg Aprov", "email": "segapr2@teste.local",
                                             "senha": "Teste@5678", "trocar_senha": False}).json()
    coligada = client.get("/api/auth/me").json()["coligada"]["id"]
    client.put(f"/api/usuarios/{s_u['id']}/acessos", json={"acessos": [
        {"coligada_id": coligada, "sistema": "GLOBAIS", "perfil_id": seg["id"]}], "filiais": []})
    assert client.post("/api/corporativo/organograma", json={
        "codigo": "MEUORG", "nome": "Área MEUORG", "tipo": "SETOR", "chefe_id": gestor["id"],
        "departamento_id": carlos["departamento_id"]}).status_code == 201
    r = client.post(f"{P}/portal/perfil/solicitar-acesso", json={"perfil_id": alvo["id"],
                                                                 "justificativa": "Preciso consultar funcionários"},
                    headers=cab)
    assert r.status_code == 201, r.text
    assert r.json()["gestor_aprovador_id"] == gestor["id"] and r.json()["gestor_aprovador_id"] != u["id"]
    from app.modules.seguranca.models import UsuarioAcesso
    with SessionLocal() as db:
        assert db.scalar(select(UsuarioAcesso.id).where(UsuarioAcesso.usuario_id == u["id"],
                                                        UsuarioAcesso.perfil_id == alvo["id"])) is None
