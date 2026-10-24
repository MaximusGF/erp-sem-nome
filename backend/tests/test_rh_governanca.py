"""Processos B1: efeito na folha, segregação, histórico e revogação efetiva."""
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.database import SessionLocal
from app.modules.core.models import Filial, Usuario
from app.modules.folha.models import Ferias, Funcionario, Holerite

HOJE = date.today()
COMPETENCIA = HOJE.replace(day=1)


def _func(client):
    return next(f for f in client.get("/api/folha/funcionarios").json() if f["matricula"] == "0002")


def _usuario(client, codigo="APROVADOR", acoes=None, recurso="RH_MOVIMENTACOES"):
    coligada = client.get("/api/auth/me").json()["coligada"]["id"]
    p = client.post("/api/perfis", json={"sistema": "RH", "codigo": codigo, "nome": codigo,
        "permissoes": [{"recurso": recurso, "acoes": acoes or ["consultar", "aprovar"]}]})
    assert p.status_code == 201, p.text
    email = f"{codigo.lower()}@teste.local"
    u = client.post("/api/usuarios", json={"nome": codigo, "email": email, "senha": "Teste@5678",
                                            "trocar_senha": False})
    assert u.status_code == 201, u.text
    r = client.put(f"/api/usuarios/{u.json()['id']}/acessos", json={"acessos": [
        {"coligada_id": coligada, "sistema": "RH", "perfil_id": p.json()["id"]}], "filiais": []})
    assert r.status_code == 200, r.text
    token = client.post("/api/auth/login", data={"username": email, "password": "Teste@5678"})
    assert token.status_code == 200, token.text
    return u.json(), {"Authorization": f"Bearer {token.json()['access_token']}"}


def _dados(f, **extra):
    return {"funcionario_id": f["id"], "tipo": "SALARIO", "vigencia": str(COMPETENCIA),
            "filial_destino_id": f["filial_id"], "cargo_id": f["cargo_id"],
            "departamento_id": f["departamento_id"], "salario": float(f["salario"]) + 500,
            "motivo": "Progressão salarial aprovada no plano anual", **extra}


def _movimento(client, f=None, **extra):
    r = client.post("/api/folha/movimentacoes", json=_dados(f or _func(client), **extra))
    assert r.status_code == 201, r.text
    return r.json()


def _aprovar(client, m):
    _, cabecalhos = _usuario(client)
    r = client.post(f"/api/folha/movimentacoes/{m['id']}/aprovar", headers=cabecalhos)
    assert r.status_code == 200, r.text
    return cabecalhos


def _calcular(client, competencia=COMPETENCIA, headers=None):
    r = client.post("/api/folha/folhas", json={"ano": competencia.year, "mes": competencia.month,
                                             "tipo": "MENSAL"}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def _salario_recibo(client, folha, funcionario_id, headers=None):
    hs = client.get(f"/api/folha/folhas/{folha['id']}/holerites", headers=headers).json()
    h = next(h for h in hs if h["funcionario_id"] == funcionario_id)
    return next(i["valor"] for i in h["itens"] if i["codigo"] == "001")


def _outra_filial():
    with SessionLocal() as db:
        origem = db.scalar(select(Filial).order_by(Filial.id))
        dados = {c.key: getattr(origem, c.key) for c in Filial.__table__.columns
                 if c.key not in ("id", "criado_em", "atualizado_em")}
        f = Filial(**{**dados, "codigo": "0099", "cnpj": "11444777000161", "razao_social": "Filial de teste"})
        db.add(f)
        db.commit()
        return f.id


def test_movimentacao_aplica_e_preserva_salario_por_competencia(client):
    f = _func(client)
    anterior = COMPETENCIA - timedelta(days=1)
    folha_anterior = _calcular(client, anterior)
    salario_anterior = _salario_recibo(client, folha_anterior, f["id"])
    folha_atual = _calcular(client)
    m = _movimento(client, f)
    assert client.post(f"/api/folha/movimentacoes/{m['id']}/aprovar").status_code == 422
    _aprovar(client, m)
    r = client.post(f"/api/folha/movimentacoes/{m['id']}/executar")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "APLICADA"
    assert Decimal(r.json()["anterior"]["salario"]) == Decimal(str(f["salario"]))
    assert _salario_recibo(client, folha_atual, f["id"]) == salario_anterior + 500
    recalculada = _calcular(client, anterior)
    assert _salario_recibo(client, recalculada, f["id"]) == salario_anterior
    assert client.post(f"/api/folha/movimentacoes/{m['id']}/executar").status_code == 422
    assert client.post(f"/api/folha/movimentacoes/{m['id']}/cancelar", json={"motivo": "Cancelamento indevido"}).status_code == 422


def test_transferencia_preserva_lotacao_historica_e_recalcula_filiais(client):
    f = _func(client)
    destino = _outra_filial()
    anterior = COMPETENCIA - timedelta(days=1)
    cabecalhos_destino = {"X-Filial-Id": str(destino)}
    _calcular(client)
    folha_destino = _calcular(client, headers=cabecalhos_destino)
    m = _movimento(client, f, tipo="TRANSFERENCIA", filial_destino_id=destino, salario=f["salario"])
    _aprovar(client, m)
    r = client.post(f"/api/folha/movimentacoes/{m['id']}/executar")
    assert r.status_code == 200, r.text
    assert f["id"] not in [x["id"] for x in client.get("/api/folha/funcionarios").json()]
    assert f["id"] in [x["id"] for x in client.get("/api/folha/funcionarios", headers=cabecalhos_destino).json()]
    assert _salario_recibo(client, folha_destino, f["id"], cabecalhos_destino) > 0
    folha_antiga = _calcular(client, anterior)
    assert _salario_recibo(client, folha_antiga, f["id"]) > 0


def test_movimento_futuro_nao_altera_salario(client):
    f = _func(client)
    futuro = (COMPETENCIA + timedelta(days=32)).replace(day=1)
    m = _movimento(client, f, vigencia=str(futuro))
    _aprovar(client, m)
    r = client.post(f"/api/folha/movimentacoes/{m['id']}/executar")
    assert r.status_code == 422 and "vigência" in r.text
    assert _func(client)["salario"] == f["salario"]


def test_movimento_rascunho_edicao_cancelamento_e_unicidade(client):
    f = _func(client)
    m = _movimento(client, f)
    assert client.post("/api/folha/movimentacoes", json=_dados(f)).status_code == 422
    r = client.put(f"/api/folha/movimentacoes/{m['id']}", json=_dados(f, salario=float(f["salario"]) + 750))
    assert r.status_code == 200, r.text
    assert Decimal(r.json()["novo"]["salario"]) == Decimal(str(f["salario"])) + 750
    r = client.post(f"/api/folha/movimentacoes/{m['id']}/cancelar", json={"motivo": "Planejamento de pessoal revisto"})
    assert r.status_code == 200 and r.json()["status"] == "CANCELADA"
    assert _func(client)["salario"] == f["salario"]
    assert _movimento(client, f)["id"] != m["id"]


def test_folha_fechada_bloqueia_movimento_e_reabertura_tem_trilha(client):
    f = _func(client)
    folha = _calcular(client)
    assert client.post(f"/api/folha/folhas/{folha['id']}/fechar").status_code == 200
    m = _movimento(client, f)
    _aprovar(client, m)
    r = client.post(f"/api/folha/movimentacoes/{m['id']}/executar")
    assert r.status_code == 422 and "fechada" in r.text
    assert _func(client)["salario"] == f["salario"]
    rota = f"/api/folha/folhas/{folha['id']}/reabrir"
    assert client.post(rota).status_code == 422
    assert client.post(rota, json={"motivo": "           "}).status_code == 422
    r = client.post(rota, json={"motivo": "Ajustar promoção aprovada pela direção"})
    assert r.status_code == 200, r.text
    historico = client.get(f"/api/folha/folhas/{folha['id']}/historico").json()
    assert [x["acao"] for x in historico] == ["FECHAMENTO", "REABERTURA"]
    assert historico[-1]["usuario_id"] == client.get("/api/auth/me").json()["usuario"]["id"]
    assert client.post(f"/api/folha/movimentacoes/{m['id']}/executar").status_code == 200


def test_erro_regras_movimento_e_edicao_direta_protegida(client):
    f = _func(client)
    assert client.post("/api/folha/movimentacoes", json=_dados(f, salario=1)).status_code == 422
    assert client.post("/api/folha/movimentacoes", json=_dados(f, vigencia=str(COMPETENCIA.replace(day=2)))).status_code == 422
    assert client.post("/api/folha/movimentacoes", json=_dados(f, tipo="TRANSFERENCIA")).status_code == 422
    r = client.put(f"/api/folha/funcionarios/{f['id']}", json={**f, "salario": float(f["salario"]) + 100})
    assert r.status_code == 422 and "movimentação" in r.text


def test_permissao_consulta_nao_aprova_nem_executa(client):
    m = _movimento(client)
    _, headers = _usuario(client, "LEITOR", ["consultar"])
    assert client.get("/api/folha/movimentacoes", headers=headers).status_code == 200
    assert client.post(f"/api/folha/movimentacoes/{m['id']}/aprovar", headers=headers).status_code == 403
    assert client.post(f"/api/folha/movimentacoes/{m['id']}/executar", headers=headers).status_code == 403
    assert client.post("/api/folha/identidades", headers=headers, json={
        "funcionario_id": _func(client)["id"], "usuario_id": 1, "motivo": "Tentativa sem permissão"}).status_code == 403


def _vinculo(client):
    f = _func(client)
    u, headers = _usuario(client, "FUNCIONARIO", ["consultar"])
    r = client.post("/api/folha/identidades", json={"funcionario_id": f["id"], "usuario_id": u["id"],
                                                   "motivo": "Conta corporativa do colaborador"})
    assert r.status_code == 201, r.text
    return f, u, headers, r.json()


def test_desligamento_revoga_token_e_login_sem_restaurar_no_estorno(client):
    f, u, headers, vinculo = _vinculo(client)
    assert client.get("/api/auth/me", headers=headers).status_code == 200
    r = client.post("/api/folha/rescisoes", json={"funcionario_id": f["id"], "data_desligamento": str(HOJE),
                                                "tipo": "SEM_JUSTA_CAUSA", "aviso": "INDENIZADO"})
    assert r.status_code == 201, r.text
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    assert client.post("/api/auth/login", data={"username": u["email"], "password": "Teste@5678"}).status_code == 401
    historico = next(x for x in client.get("/api/folha/identidades").json() if x["id"] == vinculo["id"])
    assert historico["status"] == "REVOGADA" and historico["sessoes_revogadas"] == 1
    assert len(historico["acessos_revogados"]) == 1
    assert client.get(f"/api/usuarios/{u['id']}/acessos").json()["acessos"] == []
    assert client.delete(f"/api/folha/rescisoes/{r.json()['id']}").status_code == 204
    assert _func(client)["situacao"] == "ATIVO"
    with SessionLocal() as db:
        assert db.get(Usuario, u["id"]).ativo is False


def test_revogacao_manual_idempotente_e_vinculo_administrador_bloqueado(client):
    f, _, headers, vinculo = _vinculo(client)
    r = client.post(f"/api/folha/identidades/{vinculo['id']}/revogar", json={"motivo": "Revisão preventiva de acesso"})
    assert r.status_code == 200 and r.json()["status"] == "REVOGADA"
    r2 = client.post(f"/api/folha/identidades/{vinculo['id']}/revogar", json={"motivo": "Segunda execução da revogação"})
    assert r2.status_code == 200 and r2.json()["motivo_revogacao"] == r.json()["motivo_revogacao"]
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    admin = client.get("/api/auth/me").json()["usuario"]["id"]
    r = client.post("/api/folha/identidades", json={"funcionario_id": f["id"], "usuario_id": admin,
                                                  "motivo": "Vínculo de conta administrativa"})
    assert r.status_code == 422 and "administrador" in r.text


def test_falha_desligamento_reverte_rescisao_e_funcionario(client):
    f, u, _, _ = _vinculo(client)
    with SessionLocal() as db:
        db.get(Usuario, u["id"]).admin = True
        db.commit()
    r = client.post("/api/folha/rescisoes", json={"funcionario_id": f["id"], "data_desligamento": str(HOJE),
                                                "tipo": "SEM_JUSTA_CAUSA", "aviso": "INDENIZADO"})
    assert r.status_code == 422 and "administradora" in r.text
    assert _func(client)["situacao"] == "ATIVO"
    assert client.get("/api/folha/rescisoes").json() == []


def test_recibos_cancelamento_estorno_e_historico_isolados_por_filial(client):
    f = _func(client)
    outra = _outra_filial()
    headers = {"X-Filial-Id": str(outra)}
    with SessionLocal() as db:
        fe = Ferias(funcionario_id=f["id"], aquisitivo_inicio=date(2025, 1, 1),
                    aquisitivo_fim=date(2025, 12, 31), inicio_gozo=HOJE, dias=30, data_pagamento=HOJE,
                    status="CALCULADA")
        db.add(fe)
        db.flush()
        h = Holerite(funcionario_id=f["id"], tipo="FERIAS", ano=HOJE.year, mes=HOJE.month, ferias_id=fe.id)
        db.add(h)
        db.commit()
        ferias_id = fe.id
    assert client.get(f"/api/folha/ferias/{ferias_id}/recibo", headers=headers).status_code == 404
    assert client.post(f"/api/folha/ferias/{ferias_id}/cancelar", headers=headers).status_code == 404
    assert client.get(f"/api/folha/ferias/{ferias_id}/recibo").status_code == 200
    assert client.post(f"/api/folha/ferias/{ferias_id}/cancelar").status_code == 200
    r = client.post("/api/folha/rescisoes", json={"funcionario_id": f["id"], "data_desligamento": str(HOJE),
                                                "tipo": "SEM_JUSTA_CAUSA", "aviso": "INDENIZADO"})
    assert r.status_code == 201, r.text
    assert client.get(f"/api/folha/rescisoes/{r.json()['id']}/recibo", headers=headers).status_code == 404
    assert client.delete(f"/api/folha/rescisoes/{r.json()['id']}", headers=headers).status_code == 404
    assert client.get(f"/api/folha/rescisoes/{r.json()['id']}/recibo").status_code == 200
    folha = _calcular(client)
    assert client.get(f"/api/folha/folhas/{folha['id']}/historico", headers=headers).status_code == 404


def test_movimentacao_e_identidade_nao_visiveis_em_outra_filial(client):
    f, _, _, vinculo = _vinculo(client)
    m = _movimento(client, f)
    headers = {"X-Filial-Id": str(_outra_filial())}
    assert client.get(f"/api/folha/movimentacoes/{m['id']}", headers=headers).status_code == 404
    assert client.get("/api/folha/movimentacoes", headers=headers).json() == []
    assert client.get("/api/folha/identidades", headers=headers).json() == []
    r = client.post(f"/api/folha/identidades/{vinculo['id']}/revogar", headers=headers,
                    json={"motivo": "Revogação de outra filial indevida"})
    assert r.status_code == 404
