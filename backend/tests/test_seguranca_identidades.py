"""Segurança e identidades (ERP-0358 a ERP-0368): SoD, acessos temporários, solicitações, revisões, desligamento,
incidentes, log imutável, MFA TOTP, dispositivos, SSO OIDC com PKCE, SCIM 2.0 e credenciais técnicas."""
import base64
import hashlib
import time
from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
from sqlalchemy import select, text

from app.database import SessionLocal
from app.modules.seguranca import totp
from app.security import agora

SENHA = "Zx9@klmn7"


def _h(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _coligada(client) -> int:
    return client.get("/api/auth/me").json()["coligada"]["id"]


def _usuario(client, email: str, nome: str = "Pessoa Teste", admin: bool = False) -> int:
    r = client.post("/api/usuarios", json={"nome": nome, "email": email, "senha": SENHA, "admin": admin,
                                           "trocar_senha": False})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _login(client, email: str, **extra) -> httpx.Response:
    return client.post("/api/auth/login", data={"username": email, "password": SENHA, **extra})


def _token(client, email: str) -> str:
    r = _login(client, email)
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _perfil(client, sistema: str, codigo: str, recurso: str, acoes: list[str]) -> int:
    r = client.post("/api/perfis", json={"sistema": sistema, "codigo": codigo, "nome": f"Perfil {codigo}",
                                         "permissoes": [{"recurso": recurso, "acoes": acoes}]})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _regra(client, codigo: str, a: str, b: str) -> int:
    r = client.post("/api/seguranca/sod/regras", json={
        "codigo": codigo, "par_operacoes": "Criar requisição × aprovar pagamento", "risco": "Fraude no pagamento",
        "gravidade": "CRITICA", "conflitos": [{"papel_a": a, "papel_b": b, "motivo": "mesma pessoa compra e paga"}]})
    assert r.status_code == 201, r.text
    assert client.post(f"/api/seguranca/sod/regras/{r.json()['id']}/ativar").status_code == 200
    return r.json()["id"]


# ---- matriz de segregação de funções (ERP-0358) ------------------------------------------------------

def test_sod_bloqueia_combinacao_e_libera_com_excecao_aprovada(client):
    col = _coligada(client)
    compras = _perfil(client, "COMPRAS", "REQ", "CMP_COTACOES", ["incluir"])
    financeiro = _perfil(client, "FINANCEIRO", "APR", "FIN_TITULOS", ["aprovar"])
    regra = _regra(client, "SOD-01", "CMP_COTACOES:incluir", "FIN_TITULOS:aprovar")
    uid = _usuario(client, "comprador@erp.local", "Comprador Teste")
    acessos = {"acessos": [{"coligada_id": col, "sistema": "COMPRAS", "perfil_id": compras},
                           {"coligada_id": col, "sistema": "FINANCEIRO", "perfil_id": financeiro}], "filiais": []}
    r = client.put(f"/api/usuarios/{uid}/acessos", json=acessos)
    assert r.status_code == 422 and "segregação" in r.json()["detail"] and "SOD-01" in r.json()["detail"]

    analise = client.get(f"/api/seguranca/sod/simular?usuario_id={uid}&perfil_id={financeiro}").json()
    assert analise == []  # sem acesso a compras ainda, o perfil financeiro sozinho não conflita

    exc = client.post("/api/seguranca/sod/excecoes", json={
        "regra_id": regra, "usuario_id": uid, "motivo": "Equipe reduzida até a contratação do analista",
        "vigencia_inicio": str(date.today()), "vigencia_fim": str(date.today() + timedelta(days=30))}).json()
    r = client.post(f"/api/seguranca/sod/excecoes/{exc['id']}/decidir", json={"aprovar": True})
    assert r.status_code == 422 and "segregação" in r.json()["detail"]  # quem pediu não aprova
    _usuario(client, "compliance@erp.local", "Analista Compliance", admin=True)
    r = client.post(f"/api/seguranca/sod/excecoes/{exc['id']}/decidir", json={"aprovar": True, "parecer": "ok"},
                    headers=_h(_token(client, "compliance@erp.local")))
    assert r.status_code == 200 and r.json()["status"] == "APROVADA"
    assert client.put(f"/api/usuarios/{uid}/acessos", json=acessos).status_code == 200
    conflitos = client.get("/api/seguranca/sod/analise").json()
    assert conflitos and conflitos[0]["excecao_id"] == exc["id"]
    historico = client.get(f"/api/seguranca/historico-concessoes?usuario_id={uid}").json()
    assert {h["operacao"] for h in historico} == {"CONCEDIDO"} and len(historico) == 2


def test_sod_recusa_perfil_que_acumula_as_duas_pontas(client):
    _regra(client, "SOD-02", "FIN_TITULOS:incluir", "FIN_TITULOS:aprovar")
    r = client.post("/api/perfis", json={"sistema": "FINANCEIRO", "codigo": "TUDO", "nome": "Tudo",
                                         "permissoes": [{"recurso": "FIN_TITULOS", "acoes": ["incluir", "aprovar"]}]})
    assert r.status_code == 422 and "SOD-02" in r.json()["detail"]
    r = client.post("/api/seguranca/sod/regras", json={
        "codigo": "SOD-X", "par_operacoes": "par inválido", "risco": "teste",
        "conflitos": [{"papel_a": "NAO_EXISTE:incluir", "papel_b": "FIN_TITULOS:aprovar", "motivo": "teste"}]})
    assert r.status_code == 422 and "recurso inexistente" in r.json()["detail"]


# ---- acessos temporários e histórico de concessões ----------------------------------------------------

def test_acesso_temporario_soma_permissoes_e_expira_pela_rotina(client):
    from app import agendador
    from app.modules.seguranca.identidades_models import AcessoTemporario
    perfil = _perfil(client, "FINANCEIRO", "CONS", "FIN_TITULOS", ["consultar"])
    uid = _usuario(client, "temporario@erp.local", "Auditor Externo")
    r = client.post("/api/seguranca/acessos-temporarios", json={
        "usuario_id": uid, "perfil_id": perfil, "fim": str(agora() + timedelta(days=200)),
        "motivo": "Auditoria externa anual"})
    assert r.status_code == 422 and "90 dias" in r.json()["detail"]
    r = client.post("/api/seguranca/acessos-temporarios", json={
        "usuario_id": uid, "perfil_id": perfil, "fim": str(agora() + timedelta(hours=4)),
        "motivo": "Auditoria externa anual"})
    assert r.status_code == 201, r.text
    token = _token(client, "temporario@erp.local")
    me = client.get("/api/auth/me", headers=_h(token)).json()
    assert me["permissoes"]["FIN_TITULOS"] == ["consultar"]

    with SessionLocal() as db:  # o prazo vence
        t = db.get(AcessoTemporario, r.json()["id"])
        t.fim = agora() - timedelta(minutes=1)
        db.commit()
    resultado = agendador.executar("seguranca_expirar_acessos")
    assert resultado["sucesso"] and "1 acesso(s) temporário(s)" in resultado["resultado"]
    assert client.get("/api/auth/me", headers=_h(token)).status_code == 403
    ops = [h["operacao"] for h in client.get(f"/api/seguranca/historico-concessoes?usuario_id={uid}").json()]
    assert ops == ["EXPIRADO", "CONCEDIDO"]
    csv = client.get(f"/api/seguranca/historico-concessoes?usuario_id={uid}&formato=csv")
    assert csv.status_code == 200 and "EXPIRADO" in csv.content.decode("utf-8-sig")


# ---- aprovação de acessos (ERP-0362) -------------------------------------------------------------------

def test_solicitacao_com_dupla_aprovacao_concede_o_perfil(client):
    col = _coligada(client)
    perfil = _perfil(client, "ESTOQUE", "EST", "EST_CONSULTAS", ["consultar"])
    benef = _usuario(client, "beneficiario@erp.local", "Beneficiario Teste")
    gestor = _usuario(client, "gestor@erp.local", "Gestora Area", admin=True)
    segur = _usuario(client, "seguranca@erp.local", "Analista Seguranca", admin=True)
    s = client.post("/api/seguranca/solicitacoes", json={
        "beneficiario_id": benef, "perfil_id": perfil, "justificativa": "Novo analista de estoque",
        "gestor_aprovador_id": gestor, "seguranca_aprovador_id": segur}).json()
    assert s["status"] == "RASCUNHO" and s["sistema"] == "ESTOQUE"
    assert client.post(f"/api/seguranca/solicitacoes/{s['id']}/enviar").json()["status"] == "APROVACAO_GESTOR"
    r = client.post(f"/api/seguranca/solicitacoes/{s['id']}/decidir", json={"aprovar": True})
    assert r.status_code == 422 and "aprovador designado" in r.json()["detail"]
    r = client.post(f"/api/seguranca/solicitacoes/{s['id']}/decidir", json={"aprovar": True},
                    headers=_h(_token(client, "gestor@erp.local")))
    assert r.json()["status"] == "APROVACAO_SEG"
    r = client.post(f"/api/seguranca/solicitacoes/{s['id']}/decidir", json={"aprovar": True},
                    headers=_h(_token(client, "seguranca@erp.local")))
    assert r.status_code == 200 and r.json()["status"] == "CONCEDIDA" and len(r.json()["etapas"]) == 2
    acessos = client.get(f"/api/usuarios/{benef}/acessos").json()["acessos"]
    assert acessos == [{"coligada_id": col, "sistema": "ESTOQUE", "perfil_id": perfil, "supervisor": False}]
    r = client.post("/api/seguranca/solicitacoes", json={
        "beneficiario_id": benef, "perfil_id": perfil, "justificativa": "Mesmo aprovador nas duas etapas",
        "gestor_aprovador_id": gestor, "seguranca_aprovador_id": gestor})
    assert r.status_code == 422 and "pessoas diferentes" in r.json()["detail"]


# ---- revisão periódica (ERP-0363) ------------------------------------------------------------------------

def test_revisao_periodica_revoga_acesso_decidido(client):
    col = _coligada(client)
    perfil = _perfil(client, "PATRIMONIO", "PAT", "PAT_BENS", ["consultar"])
    uid = _usuario(client, "revisado@erp.local", "Usuario Revisado")
    client.put(f"/api/usuarios/{uid}/acessos", json={"acessos": [
        {"coligada_id": col, "sistema": "PATRIMONIO", "perfil_id": perfil}], "filiais": []})
    admin_id = client.get("/api/auth/me").json()["usuario"]["id"]
    c = client.post("/api/seguranca/revisoes", json={"campanha": "Recertificação 1º semestre", "escopo": "PATRIMONIO",
                                                     "gestor_revisor_id": admin_id,
                                                     "prazo": str(date.today() + timedelta(days=15))}).json()
    c = client.post(f"/api/seguranca/revisoes/{c['id']}/iniciar").json()
    assert c["status"] == "EM_ANDAMENTO" and len(c["itens"]) == 1
    item = c["itens"][0]
    assert "90 dias" in item["alerta"]  # nunca acessou
    r = client.post(f"/api/seguranca/revisoes/{c['id']}/itens/{item['id']}/decidir", json={"decisao": "REVOGAR"})
    assert r.status_code == 422 and "motivo" in r.json()["detail"]
    assert client.post(f"/api/seguranca/revisoes/{c['id']}/concluir").status_code == 422
    client.post(f"/api/seguranca/revisoes/{c['id']}/itens/{item['id']}/decidir",
                json={"decisao": "REVOGAR", "motivo": "Sem uso do sistema"})
    c = client.post(f"/api/seguranca/revisoes/{c['id']}/concluir").json()
    assert c["status"] == "CONCLUIDA" and c["revogacoes_pendentes"] == 0 and c["usuarios_revisados"] == 1
    assert client.get(f"/api/usuarios/{uid}/acessos").json()["acessos"] == []
    hist = client.get(f"/api/seguranca/historico-concessoes?usuario_id={uid}&origem=REVISAO").json()
    assert hist[0]["operacao"] == "REVOGADO"


# ---- desligamento (ERP-0368) -------------------------------------------------------------------------------

def test_desligamento_conferido_revoga_tudo(client):
    col = _coligada(client)
    perfil = _perfil(client, "FISCAL", "LIV", "FIS_LIVROS", ["consultar"])
    uid = _usuario(client, "desligado@erp.local", "Colaborador Saindo")
    client.put(f"/api/usuarios/{uid}/acessos", json={"acessos": [
        {"coligada_id": col, "sistema": "FISCAL", "perfil_id": perfil}], "filiais": []})
    token = _token(client, "desligado@erp.local")
    conf = _usuario(client, "rh@erp.local", "Analista RH", admin=True)
    d = client.post("/api/seguranca/desligamentos", json={
        "usuario_id": uid, "data_efetiva": str(date.today()), "motivo_alteracao": "Pedido de demissão",
        "conferente_rh_gestor_id": conf}).json()
    assert any(s["aplicacao"].startswith("ERP") for s in d["sistemas"])
    r = client.post(f"/api/seguranca/desligamentos/{d['id']}/executar")
    assert r.status_code == 422 and "conferido" in r.json()["detail"]
    r = client.post(f"/api/seguranca/desligamentos/{d['id']}/conferir")
    assert r.status_code == 422 and "conferente" in r.json()["detail"]
    assert client.post(f"/api/seguranca/desligamentos/{d['id']}/conferir",
                       headers=_h(_token(client, "rh@erp.local"))).json()["status"] == "CONFERIDO"
    d = client.post(f"/api/seguranca/desligamentos/{d['id']}/executar").json()
    assert d["status"] == "EXECUTADO" and all(s["resultado"] for s in d["sistemas"] if s["acao"] != "MANTER")
    assert client.get("/api/auth/me", headers=_h(token)).status_code == 401
    usuario = next(u for u in client.get("/api/usuarios").json() if u["id"] == uid)
    assert usuario["ativo"] is False


# ---- incidentes de segurança (ERP-0367) -----------------------------------------------------------------------

def test_incidente_segue_o_ciclo_com_contencao_e_licoes(client):
    admin_id = client.get("/api/auth/me").json()["usuario"]["id"]
    base = {"titulo": "Acesso indevido ao relatório de salários", "origem_deteccao": "AUDITORIA",
            "severidade": "ALTA", "data_descoberta": str(datetime.now() - timedelta(hours=1)),
            "ativos_afetados": "Relatório de folha", "responsavel_investigacao_id": admin_id,
            "envolve_dados_pessoais": True,
            "acoes": [{"descricao": "Revogar acesso do perfil", "responsavel_id": admin_id}]}
    i = client.post("/api/seguranca/incidentes", json=base).json()
    assert i["id_incidente"].startswith(f"SEC-{date.today().year}-") and "aviso_lgpd" in i
    client.post(f"/api/seguranca/incidentes/{i['id']}/transicao", json={"acao": "investigar"})
    r = client.post(f"/api/seguranca/incidentes/{i['id']}/transicao", json={"acao": "conter"})
    assert r.status_code == 422 and "contenção" in r.json()["detail"]
    client.put(f"/api/seguranca/incidentes/{i['id']}", json={
        **base, "medidas_contencao": "Perfil revogado e sessões encerradas",
        "causa_raiz": "Perfil com permissão excessiva desde a migração", "licoes_aprendidas": "Revisar perfis"})
    assert client.post(f"/api/seguranca/incidentes/{i['id']}/transicao", json={"acao": "conter"}).json()[
        "status"] == "CONTIDO"
    client.post(f"/api/seguranca/incidentes/{i['id']}/transicao", json={"acao": "erradicar"})
    r = client.post(f"/api/seguranca/incidentes/{i['id']}/transicao", json={"acao": "encerrar"})
    assert r.status_code == 422 and "evidência" in r.json()["detail"]
    i = client.get(f"/api/seguranca/incidentes/{i['id']}").json()
    client.put(f"/api/seguranca/incidentes/{i['id']}", json={
        **base, "medidas_contencao": i["medidas_contencao"], "causa_raiz": i["causa_raiz"],
        "licoes_aprendidas": "Revisar perfis", "acoes": [{"descricao": "Revogar acesso do perfil",
                                                          "evidencia": "print da auditoria", "concluida": True}]})
    r = client.post(f"/api/seguranca/incidentes/{i['id']}/transicao", json={"acao": "encerrar"})
    assert r.status_code == 200 and r.json()["status"] == "ENCERRADO"


def test_forca_bruta_abre_incidente_automatico(client):
    from app import agendador
    for _ in range(10):
        client.post("/api/auth/login", data={"username": "atacado@erp.local", "password": "errada"})
    assert agendador.executar("seguranca_expirar_acessos")["resultado"].endswith("1 incidente(s) de força bruta")
    inc = client.get("/api/seguranca/incidentes").json()
    assert inc[0]["origem_deteccao"] == "AUTOMATICO" and "atacado@erp.local" in inc[0]["titulo"]


# ---- log imutável (ERP-0366) ------------------------------------------------------------------------------------

def test_log_imutavel_sela_encadeia_e_detecta_adulteracao(client):
    _perfil(client, "CONTABIL", "CTB", "CTB_PLANO", ["consultar"])
    r = client.post("/api/seguranca/logs-imutaveis/selar").json()
    assert r["eventos_selados"] >= 1
    e = client.post("/api/seguranca/logs-imutaveis", json={
        "entidade": "parametros", "tipo_evento": "AJUSTE", "justificativa": "Correção manual aprovada no chamado 42",
        "valor_antes": {"limite": 10, "senha_smtp": "x"}, "valor_depois": {"limite": 20, "senha_smtp": "y"}}).json()
    assert {c["campo"]: c["sensivel"] for c in e["campos_alterados"]} == {"limite": False, "senha_smtp": True}
    assert "***" in e["valor_depois"]
    v = client.get("/api/seguranca/logs-imutaveis/verificacao").json()
    assert v["integro"] and v["eventos"] >= 2
    with SessionLocal() as db:
        try:
            db.execute(text("UPDATE seg_log_imutavel SET justificativa = 'x'"))
            db.commit()
            alterou = True
        except Exception:  # noqa: BLE001 — o gatilho do banco recusa
            db.rollback()
            alterou = False
        assert not alterou
        db.execute(text("UPDATE auditoria_alteracoes SET valor_novo = 'adulterado' WHERE id = "
                        "(SELECT min(id) FROM auditoria_alteracoes WHERE tabela = 'perfis')"))
        db.commit()
    v = client.get("/api/seguranca/logs-imutaveis/verificacao").json()
    assert not v["integro"] and any("origem alterado" in d["problema"] for d in v["divergencias"])
    r = client.post("/api/seguranca/logs-imutaveis", json={"entidade": "parametros", "tipo_evento": "AJUSTE",
                                                          "justificativa": "curta"})
    assert r.status_code == 422 and "justificativa" in r.json()["detail"]


# ---- MFA TOTP e política (ERP-0364) ------------------------------------------------------------------------------

def test_totp_rfc6238_vetor_oficial():
    segredo = base64.b32encode(b"12345678901234567890").decode()
    assert totp.hotp(segredo, 59 // 30, 8) == "94287082"  # RFC 6238, apêndice B, SHA-1
    assert totp.hotp(segredo, 1111111109 // 30, 8) == "07081804"


def test_mfa_cadastro_login_e_politica_obrigatoria(client):
    _usuario(client, "mfa@erp.local", "Usuaria Mfa")
    token = _token(client, "mfa@erp.local")
    ini = client.post("/api/auth/mfa/iniciar", headers=_h(token)).json()
    assert ini["uri"].startswith("otpauth://totp/")
    r = client.post("/api/auth/mfa/confirmar", json={"codigo": "000000"}, headers=_h(token))
    assert r.status_code == 422 and "Código inválido" in r.json()["detail"]
    codigos = client.post("/api/auth/mfa/confirmar", json={"codigo": totp.codigo(ini["segredo"])},
                          headers=_h(token)).json()["codigos_recuperacao"]
    assert len(codigos) == 8
    r = _login(client, "mfa@erp.local")
    assert r.status_code == 401 and "MFA" in r.json()["detail"]
    proximo = totp.hotp(ini["segredo"], totp.passo_atual() + 1)  # o passo atual já foi usado na confirmação
    assert _login(client, "mfa@erp.local", codigo_mfa=proximo).status_code == 200
    assert _login(client, "mfa@erp.local", codigo_mfa=codigos[0]).status_code == 200
    assert _login(client, "mfa@erp.local", codigo_mfa=codigos[0]).status_code == 401  # recuperação é de uso único

    # política: MFA obrigatório para todos; quem não cadastrou entra só para cadastrar
    client.put("/api/seguranca/politica-acesso", json={"metodo": "SENHA", "mfa_obrigatorio": True})
    _usuario(client, "semmfa@erp.local", "Usuario Sem")
    r = _login(client, "semmfa@erp.local").json()
    assert r["mfa_pendente"] is True
    assert client.get("/api/auth/me", headers=_h(r["access_token"])).status_code == 403
    ini = client.post("/api/auth/mfa/iniciar", headers=_h(r["access_token"])).json()
    novo = client.post("/api/auth/mfa/confirmar", json={"codigo": totp.codigo(ini["segredo"])},
                       headers=_h(r["access_token"])).json()
    assert client.get("/api/auth/me", headers=_h(novo["access_token"])).status_code in (200, 403)
    assert client.get("/api/auth/me", headers=_h(r["access_token"])).status_code == 401  # sessão restrita revogada
    me = client.get("/api/auth/me").json()
    r = client.post("/api/seguranca/politica-acesso/excecoes", json={
        "usuario_id": me["usuario"]["id"], "motivo": "Celular perdido em viagem",
        "vigencia": str(date.today() + timedelta(days=3))})
    assert r.status_code == 422 and "próprio" in r.json()["detail"]
    client.put("/api/seguranca/politica-acesso", json={"metodo": "SENHA", "mfa_obrigatorio": False})


# ---- dispositivos e sessões (ERP-0360) -----------------------------------------------------------------------------

def test_dispositivo_bloqueado_derruba_sessoes_e_impede_login(client):
    uid = _usuario(client, "notebook@erp.local", "Usuario Notebook")
    token = _token(client, "notebook@erp.local")
    disp = client.get(f"/api/seguranca/dispositivos?usuario_id={uid}").json()
    assert len(disp) == 1 and disp[0]["sessoes_ativas"] == 1
    hist = client.get(f"/api/seguranca/sessoes/historico?usuario_id={uid}").json()
    assert hist[0]["situacao_sessao"] == "ATIVA" and hist[0]["local_aproximado"]
    r = client.post(f"/api/seguranca/dispositivos/{disp[0]['id']}/confiar")
    assert r.status_code == 422 and "dispositivo confiável" in r.json()["detail"]
    r = client.post(f"/api/seguranca/dispositivos/{disp[0]['id']}/bloquear", json={"motivo": "Equipamento furtado"})
    assert r.json()["sessoes_revogadas"] == 1
    assert client.get("/api/auth/me", headers=_h(token)).status_code == 401
    r = _login(client, "notebook@erp.local")
    assert r.status_code == 401 and "Dispositivo bloqueado" in r.json()["detail"]
    eventos = client.get(f"/api/seguranca/sessoes/{hist[0]['id']}/eventos").json()
    assert eventos[0]["tipo"] == "LOGIN" and eventos[-1]["tipo"] == "REVOGACAO"


# ---- SSO OIDC com PKCE (ERP-0359) ------------------------------------------------------------------------------------

def _provedor(client, **extra) -> dict:
    corpo = {"codigo": "azure", "nome": "Entra ID", "emissor": "https://idp.exemplo.com",
             "client_id": "erp-client", "client_secret": "segredo-do-cliente-com-mais-de-32-bytes", "algoritmo": "HS256",
             "authorization_endpoint": "https://idp.exemplo.com/authorize",
             "token_endpoint": "https://idp.exemplo.com/token", "redirect_uri": "https://erp.exemplo.com/sso/callback",
             "provisionamento": "JIT", "dominios_permitidos": "exemplo.com", **extra}
    return client.post("/api/seguranca/sso/provedores", json=corpo)


def test_login_sso_oidc_com_pkce_e_provisionamento_jit(client):
    from app.modules.seguranca import autenticacao
    r = _provedor(client, algoritmo="RS256")
    assert r.status_code == 422 and "jwks_uri" in r.json()["detail"]
    prov = _provedor(client).json()
    assert prov["client_secret_definido"] and "client_secret" not in prov
    assert client.post(f"/api/seguranca/sso/provedores/{prov['id']}/ativar").status_code == 200
    assert client.get("/api/auth/sso/provedores").json() == [{"codigo": "azure", "nome": "Entra ID"}]
    url = client.post("/api/auth/sso/azure/iniciar").json()["authorization_url"]
    q = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
    assert q["code_challenge_method"] == "S256" and q["response_type"] == "code"

    def idp(request: httpx.Request) -> httpx.Response:
        corpo = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
        desafio = base64.urlsafe_b64encode(hashlib.sha256(corpo["code_verifier"].encode()).digest()).decode().rstrip("=")
        if desafio != q["code_challenge"] or corpo["code"] != "codigo-123":
            return httpx.Response(400, json={"error": "invalid_grant"})
        id_token = jwt.encode({"iss": "https://idp.exemplo.com", "aud": "erp-client", "sub": "abc-1",
                               "email": "Maria.Silva@exemplo.com", "name": "Maria Silva", "nonce": q["nonce"],
                               "exp": int(time.time()) + 300, "iat": int(time.time())},
                              "segredo-do-cliente-com-mais-de-32-bytes", algorithm="HS256")
        return httpx.Response(200, json={"access_token": "at", "id_token": id_token, "token_type": "Bearer"})

    autenticacao.TRANSPORTE = httpx.MockTransport(idp)
    try:
        r = client.post("/api/auth/sso/callback", json={"state": q["state"], "code": "codigo-123"})
        assert r.status_code == 200, r.text
        assert r.json()["usuario"]["email"] == "maria.silva@exemplo.com"
        repetido = client.post("/api/auth/sso/callback", json={"state": q["state"], "code": "codigo-123"})
        assert repetido.status_code == 401 and "já utilizado" in repetido.json()["detail"]
    finally:
        autenticacao.TRANSPORTE = None
    vinculos = client.get("/api/seguranca/sso/vinculos").json()
    assert vinculos[0]["origem"] == "OIDC:azure" and vinculos[0]["id_externo"] == "abc-1"
    hist = client.get("/api/seguranca/historico-concessoes?origem=SSO").json()
    assert hist and hist[0]["usuario"] == "Maria Silva"


# ---- SCIM 2.0 e credenciais técnicas (ERP-0361) -----------------------------------------------------------------------

def test_scim_provisiona_usuarios_grupos_e_rotacao_revoga_token(client):
    perfil = _perfil(client, "CADASTROS", "CAD", "CAD_PARCEIROS", ["consultar"])
    admin_id = client.get("/api/auth/me").json()["usuario"]["id"]
    r = client.post("/api/seguranca/credenciais", json={
        "tipo": "EXTERNA", "aplicativo": "Gateway", "cofre_segredo": "senha-em-texto", "responsavel_id": admin_id,
        "vigencia_inicio": str(date.today())})
    assert r.status_code == 422 and "cofre" in r.json()["detail"]
    cred = client.post("/api/seguranca/credenciais", json={
        "tipo": "SCIM", "aplicativo": "Okta", "responsavel_id": admin_id, "vigencia_inicio": str(date.today()),
        "periodicidade_dias": 30}).json()
    token = cred["token"]
    assert token.startswith("scim_") and cred["proxima_rotacao"] == str(date.today() + timedelta(days=30))
    h = {"Authorization": f"Bearer {token}"}
    criado = client.post("/api/scim/v2/Users", headers=h, json={
        "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"], "userName": "joao.scim@erp.local",
        "externalId": "okta-77", "name": {"givenName": "João", "familyName": "Scim"}, "active": True})
    assert criado.status_code == 201 and criado.headers["content-type"].startswith("application/scim+json")
    uid = criado.json()["id"]
    lista = client.get('/api/scim/v2/Users?filter=userName eq "joao.scim@erp.local"', headers=h).json()
    assert lista["totalResults"] == 1 and lista["Resources"][0]["externalId"] == "okta-77"
    r = client.patch(f"/api/scim/v2/Groups/{perfil}", headers=h, json={
        "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
        "Operations": [{"op": "add", "path": "members", "value": [{"value": uid}]}]})
    assert r.status_code == 200 and r.json()["members"][0]["value"] == uid
    assert client.get(f"/api/usuarios/{uid}/acessos").json()["acessos"][0]["perfil_id"] == perfil
    r = client.patch(f"/api/scim/v2/Users/{uid}", headers=h, json={
        "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
        "Operations": [{"op": "replace", "path": "active", "value": False}]})
    assert r.json()["active"] is False
    dup = client.post("/api/scim/v2/Users", headers=h, json={"userName": "joao.scim@erp.local"})
    assert dup.status_code == 409 and dup.json()["scimType"] == "uniqueness"

    nova = client.post(f"/api/seguranca/credenciais/{cred['id']}/rotacionar", json={}).json()
    assert nova["token"] != token and len(nova["rotacoes"]) == 1
    r = client.get("/api/scim/v2/Users", headers=h)
    assert r.status_code == 401 and r.json()["schemas"] == ["urn:ietf:params:scim:api:messages:2.0:Error"]
    assert client.get("/api/scim/v2/Users", headers={"Authorization": f"Bearer {nova['token']}"}).status_code == 200
    with SessionLocal() as db:
        from app.modules.seguranca.identidades_models import HistoricoConcessao
        origens = set(db.scalars(select(HistoricoConcessao.origem).where(HistoricoConcessao.usuario_id == int(uid))))
    assert origens == {"SCIM"}
