"""V10 pacote D2 — pessoas: onboarding e acesso na efetivação (AUT-004), acesso na mudança de cargo (AUT-079) e
proposta de escala (AUT-061)."""
from datetime import timedelta

from sqlalchemy import func, select

from app.database import SessionLocal
from app.modules.folha.models import Ferias
from app.modules.seguranca.identidades_models import CampanhaRevisao, SolicitacaoAcesso
from app.modules.seguranca.models import UsuarioAcesso
from test_folha_apoio import HOJE, cpf, escala_comercial, funcionario, pis, usuario
from test_folha_pessoas import _vaga_aprovada


def _aprovador_de_acessos(client):
    coligada = client.get("/api/auth/me").json()["coligada"]["id"]
    perfil = client.post("/api/perfis", json={"sistema": "GLOBAIS", "codigo": "SEGAPROV", "nome": "Aprova acessos",
                                              "permissoes": [{"recurso": "SEG_SOLICITACOES",
                                                              "acoes": ["consultar", "aprovar"]}]})
    assert perfil.status_code == 201, perfil.text
    u = client.post("/api/usuarios", json={"nome": "Segapprov", "email": "segaprov@teste.local", "senha": "Teste@5678",
                                           "trocar_senha": False}).json()
    r = client.put(f"/api/usuarios/{u['id']}/acessos", json={"acessos": [
        {"coligada_id": coligada, "sistema": "GLOBAIS", "perfil_id": perfil.json()["id"]}], "filiais": []})
    assert r.status_code == 200, r.text


def _admissao_pronta(client, perfil_id, matricula="0200", cpf_base=223456781, pis_base=1203456711):
    v = _vaga_aprovada(client)
    c = client.post("/api/folha/candidaturas", json={
        "requisicao_id": v["id"], "nome": "Paulo Reis", "cpf": cpf(cpf_base), "email": "paulo@teste.local",
        "fonte": "LINKEDIN", "curriculo": "Vendedor há 4 anos"}).json()
    client.post(f"/api/folha/candidaturas/{c['id']}/entrevistas", json={
        "data": str(HOJE), "entrevistador": "Gerente comercial", "nota": 8, "parecer": "Boa comunicação e experiência"})
    client.post(f"/api/folha/candidaturas/{c['id']}/avancar", json={"etapa": "ENTREVISTA_GESTOR", "entrevistador": "Dir"})
    client.post(f"/api/folha/candidaturas/{c['id']}/avancar", json={"etapa": "PROPOSTA", "salario_proposto": 2500})
    a = client.post(f"/api/folha/candidaturas/{c['id']}/contratar", json={
        "matricula": matricula, "data_nascimento": "1998-04-02", "sexo": "F", "pis": pis(pis_base),
        "data_admissao": str(HOJE)}).json()
    docs = [{"tipo": t, "arquivo": f"{t.lower()}.pdf", "validado": True}
            for t in ("DOCUMENTO_IDENTIDADE", "CTPS", "ASO", "COMPROVANTE_RESIDENCIA")]
    corpo = {k: a[k] for k in ("cpf", "nome", "data_nascimento", "sexo", "pis", "matricula", "cargo_id",
                               "departamento_id", "salario", "data_admissao")}
    r = client.put(f"/api/folha/admissoes/{a['id']}", json={**corpo, "documentos": docs,
                                                            "email_acesso": f"{matricula}@empresa.local",
                                                            "perfil_acesso_id": perfil_id})
    assert r.status_code == 200, r.text
    return a


def test_aut004_efetivacao_inicia_onboarding_e_acesso_privilegiado_vira_solicitacao(client):
    perfil = client.post("/api/perfis", json={"sistema": "RH", "codigo": "GESTRH", "nome": "Gestor de RH", "permissoes": [
        {"recurso": "RH_FUNCIONARIOS", "acoes": ["consultar", "alterar"]}]}).json()
    assert client.put(f"/api/perfis/{perfil['id']}/privilegiado", json={"privilegiado": True}).json()["privilegiado"]
    _aprovador_de_acessos(client)
    cargo = client.get("/api/folha/cargos").json()[0]["id"]
    m = client.post("/api/desenvolvimento/onboarding/modelos", json={
        "nome": "Integração do cargo", "cargo_id": cargo, "itens": [
            {"descricao": "Assinar contrato", "area": "RH", "prazo_dias": 2, "critico": True, "exige_evidencia": False}]})
    assert m.status_code == 201, m.text
    a = _admissao_pronta(client, perfil["id"])
    r = client.post(f"/api/folha/admissoes/{a['id']}/efetivar")
    assert r.status_code == 200, r.text
    ef = r.json()
    pos = ef["pos_efetivacao"]
    assert pos["onboarding_id"] and pos["acesso_solicitacao"]["status"] in ("APROVACAO_GESTOR", "RASCUNHO")
    with SessionLocal() as db:
        # o perfil privilegiado NÃO foi concedido direto: só existe a solicitação
        assert db.scalar(select(func.count()).select_from(UsuarioAcesso).where(
            UsuarioAcesso.usuario_id == ef["usuario_id"], UsuarioAcesso.perfil_id == perfil["id"])) == 0
        assert db.scalar(select(func.count()).select_from(SolicitacaoAcesso).where(
            SolicitacaoAcesso.beneficiario_id == ef["usuario_id"])) == 1
    # efetivar de novo não duplica nada
    assert client.post(f"/api/folha/admissoes/{a['id']}/efetivar").status_code == 422
    onb = client.get("/api/desenvolvimento/onboarding").json()
    assert sum(1 for o in onb if o["funcionario_id"] == ef["funcionario_id"]) == 1


def test_aut004_perfil_comum_continua_concedido_na_admissao(client):
    perfil = client.post("/api/perfis", json={"sistema": "RH", "codigo": "COLAB2", "nome": "Colaborador", "permissoes": [
        {"recurso": "RH_PORTAL", "acoes": ["consultar"]}]}).json()
    a = _admissao_pronta(client, perfil["id"], "0201", 323456781, 1203456722)
    ef = client.post(f"/api/folha/admissoes/{a['id']}/efetivar").json()
    assert ef["pos_efetivacao"]["acesso_solicitacao"] is None
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(UsuarioAcesso).where(
            UsuarioAcesso.usuario_id == ef["usuario_id"], UsuarioAcesso.perfil_id == perfil["id"])) == 1


def test_aut004_so_quem_altera_perfil_marca_privilegiado(client):
    p = client.post("/api/perfis", json={"sistema": "RH", "codigo": "X1", "nome": "X1", "permissoes": []}).json()
    _, cab = usuario(client, "SEMSEG", {"RH_PORTAL": ["consultar"]})
    assert client.put(f"/api/perfis/{p['id']}/privilegiado", json={"privilegiado": True}, headers=cab).status_code == 403
    assert client.put("/api/perfis/99999/privilegiado", json={"privilegiado": True}).status_code == 404


def test_aut079_mudanca_de_cargo_solicita_perfil_padrao_e_abre_revisao_sem_conceder(client):
    _aprovador_de_acessos(client)
    f = funcionario(client, "0002")
    u, _ = usuario(client, "ALVO79", {"RH_PORTAL": ["consultar"]})
    assert client.post("/api/folha/identidades", json={"funcionario_id": f["id"], "usuario_id": u["id"],
                                                       "motivo": "Conta corporativa do colaborador"}).status_code == 201
    novo = client.post("/api/folha/cargos", json={"codigo": "SUP9", "descricao": "Supervisor", "cbo": "142105",
                                                  "piso_salarial": 0}).json()
    perfil = client.post("/api/perfis", json={"sistema": "RH", "codigo": "SUPERV", "nome": "Supervisor", "permissoes": [
        {"recurso": "RH_FUNCIONARIOS", "acoes": ["consultar"]}]}).json()
    assert client.put(f"/api/folha/cargos/{novo['id']}/perfil-padrao", json={"perfil_id": 99999}).status_code == 422
    assert client.put(f"/api/folha/cargos/{novo['id']}/perfil-padrao", json={"perfil_id": perfil["id"]}).status_code == 200
    m = client.post("/api/folha/movimentacoes", json={
        "funcionario_id": f["id"], "tipo": "PROMOCAO", "vigencia": str(HOJE.replace(day=1)),
        "filial_destino_id": f["filial_id"], "cargo_id": novo["id"], "departamento_id": f["departamento_id"],
        "salario": float(f["salario"]) + 100, "motivo": "Promoção a supervisor aprovada pela diretoria"})
    assert m.status_code == 201, m.text
    _, cab = usuario(client, "APROV79", {"RH_MOVIMENTACOES": ["consultar", "aprovar"]})
    assert client.post(f"/api/folha/movimentacoes/{m.json()['id']}/aprovar", headers=cab).status_code == 200
    r = client.post(f"/api/folha/movimentacoes/{m.json()['id']}/executar")
    assert r.status_code == 200, r.text
    with SessionLocal() as db:
        sols = list(db.scalars(select(SolicitacaoAcesso).where(SolicitacaoAcesso.beneficiario_id == u["id"],
                                                               SolicitacaoAcesso.perfil_id == perfil["id"])))
        assert len(sols) == 1
        assert db.scalar(select(func.count()).select_from(UsuarioAcesso).where(
            UsuarioAcesso.usuario_id == u["id"], UsuarioAcesso.perfil_id == perfil["id"])) == 0  # nada concedido
        assert db.scalar(select(func.count()).select_from(CampanhaRevisao).where(
            CampanhaRevisao.campanha.like("Revisão por mudança de cargo%"))) == 1


def test_aut061_proposta_de_escala_filtra_ferias_e_exige_outro_decisor(client):
    esc = escala_comercial(client, "PROP61")
    fs = [f for f in client.get("/api/folha/funcionarios").json() if f["matricula"] in ("0001", "0002")]
    dep = fs[0]["departamento_id"]
    ini = HOJE + timedelta(days=30)
    ini += timedelta(days=(7 - ini.weekday()) % 7)  # segunda-feira
    fim = ini + timedelta(days=13)
    r = client.post("/api/folha/propostas-escala", json={"escala_id": esc["id"], "departamento_id": dep,
                                                          "inicio": str(HOJE), "fim": str(fim)})
    assert r.status_code == 422 and "futuro" in r.text
    ferias = fs[0]
    with SessionLocal() as db:
        db.add(Ferias(funcionario_id=ferias["id"], aquisitivo_inicio=ini - timedelta(days=400),
                      aquisitivo_fim=ini - timedelta(days=35), inicio_gozo=ini, dias=10,
                      data_pagamento=ini - timedelta(days=2)))
        db.commit()
    r = client.post("/api/folha/propostas-escala", json={"escala_id": esc["id"], "departamento_id": dep,
                                                          "inicio": str(ini), "fim": str(fim)})
    assert r.status_code == 201, r.text
    p = r.json()
    por_id = {i["funcionario_id"]: i for i in p["itens"]}
    assert por_id[ferias["id"]]["escalar"] is False and "férias" in por_id[ferias["id"]]["motivo"]
    assert p["status"] == "RASCUNHO"
    # quem propôs não aprova; outro gestor aprova e só então a escala é atribuída
    r = client.post(f"/api/folha/propostas-escala/{p['id']}/decidir", json={"aprovar": True})
    assert r.status_code == 422 and "propôs" in r.text
    _, cab = usuario(client, "GESTESC", {"RH_ESCALAS": ["consultar", "alterar"]})
    r = client.post(f"/api/folha/propostas-escala/{p['id']}/decidir", json={"aprovar": True}, headers=cab)
    assert r.status_code == 200 and r.json()["status"] == "APROVADA", r.text
    assert client.post(f"/api/folha/propostas-escala/{p['id']}/decidir", json={"aprovar": False},
                       headers=cab).status_code == 422
    assert any(x["id"] == p["id"] for x in client.get("/api/folha/propostas-escala").json())
