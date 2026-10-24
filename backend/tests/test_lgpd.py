"""Transições de privacidade, evidência, segregação, preservação e conflito real de versão."""
from datetime import date

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.database import SessionLocal
from app.modules.core.models import Coligada, Filial
from app.modules.lgpd.models import EventoPrivacidade, Tratamento
from app.modules.lgpd.router import _salvar
from app.modules.lgpd.schemas import TratamentoEdicao
from app.modules.lgpd import service


def _dados_tratamento(**extra):
    return {"processo_tratamento": "Atendimento do cliente", "area_responsavel": "Privacidade",
            "classificacao_risco": "MEDIO", "data_revisao": str(date.today()), "sistema": "CRM",
            "categoria_titulares": "Clientes", "categoria_dados": "Nome e contato",
            "finalidade": "Responder solicitação de contato", "base_legal": "Definida pelo responsável",
            "compartilhamentos": "Sem compartilhamento externo", "medidas_protecao": "Acesso restrito por perfil",
            "retencao": "Conforme política interna revisada", "campos_pessoais": [
                {"entidade": "parceiros", "campo": "email", "classificacao": "Contato", "acesso_permitido": "Equipe de atendimento"}], **extra}


def _novo(client, entidade, dados):
    r = client.post(f"/api/lgpd/{entidade}", json=dados)
    assert r.status_code == 201, r.text
    return r.json()


def _acao(client, entidade, obj, acao, **extra):
    return client.post(f"/api/lgpd/{entidade}/{obj['id']}/{acao}", json={
        "versao": obj["versao"], "motivo": "Decisão analisada pelo responsável", "evidencia": "DOC-PRV-1", **extra})


def _tratamento(client, ativo=True):
    t = _novo(client, "tratamentos", _dados_tratamento())
    if ativo:
        r = _acao(client, "tratamentos", t, "ativar")
        assert r.status_code == 200, r.text
        return r.json()
    return t


def _consentimento(client, t):
    return _novo(client, "consentimentos", {"tratamento_id": t["id"], "titular_identificado": "CLI-001",
        "finalidade": "Receber resposta da solicitação", "versao_aviso": "v1", "meio_captura": "Portal"})


def _solicitacao(client, t):
    return _novo(client, "solicitacoes", {"tratamento_id": t["id"], "titular_identificado": "CLI-001",
        "tipo_solicitacao": "ELIMINACAO", "canal": "Portal", "descricao": "Revisar a guarda dos dados",
        "data_recebimento": str(date.today()), "prazo_resposta": str(date.today()), "sistema_envolvido": "CRM"})


def test_inventario_ativa_inativa_e_exige_revisao(client):
    t = _novo(client, "tratamentos", _dados_tratamento(classificacao_risco="NAO_AVALIADO"))
    assert _acao(client, "tratamentos", t, "ativar").status_code == 422
    r = client.put(f"/api/lgpd/tratamentos/{t['id']}", json={**_dados_tratamento(), "versao": t["versao"]})
    assert r.status_code == 200, r.text
    t = _acao(client, "tratamentos", r.json(), "ativar").json()
    assert t["estado"] == "ATIVO"
    assert client.put(f"/api/lgpd/tratamentos/{t['id']}", json={**_dados_tratamento(), "versao": t["versao"]}).status_code == 422
    t = _acao(client, "tratamentos", t, "inativar").json()
    assert t["estado"] == "INATIVO"
    assert [h["acao"] for h in t["historico"]] == ["CRIAR", "ALTERAR", "ATIVAR", "INATIVAR"]


def test_consentimento_evidencia_revogacao_e_imutabilidade(client):
    t = _tratamento(client)
    c = _consentimento(client, t)
    assert _acao(client, "consentimentos", c, "conceder", evidencia="").status_code == 422
    c = _acao(client, "consentimentos", c, "conceder").json()
    assert c["estado"] == "CONCEDIDO" and c["data_consentimento"]
    assert _acao(client, "tratamentos", t, "inativar").status_code == 422
    assert _acao(client, "consentimentos", _consentimento(client, t), "conceder").status_code == 422
    anterior = c["data_consentimento"]
    c = _acao(client, "consentimentos", c, "revogar", motivo="Titular solicitou a revogação").json()
    assert c["estado"] == "REVOGADO" and c["data_revogacao"] and c["data_consentimento"] == anterior
    assert c["evidencia"] == "DOC-PRV-1"
    assert _acao(client, "consentimentos", c, "conceder").status_code == 422
    assert [h["acao"] for h in c["historico"]] == ["CRIAR", "CONCEDER", "REVOGAR"]
    assert _acao(client, "consentimentos", _consentimento(client, t), "conceder").status_code == 200


def test_consentimento_nao_concede_em_tratamento_inativo(client):
    t = _tratamento(client, ativo=False)
    c = _consentimento(client, t)
    assert _acao(client, "consentimentos", c, "conceder").status_code == 422


def test_solicitacao_identidade_providencia_e_resposta_preservam_financeiro(client):
    antes = client.get("/api/financeiro/titulos").json()
    t = _tratamento(client)
    s = _solicitacao(client, t)
    assert _acao(client, "solicitacoes", s, "atender").status_code == 422
    assert _acao(client, "solicitacoes", s, "triar", evidencia="").status_code == 422
    s = _acao(client, "solicitacoes", s, "triar").json()
    assert s["identidade_validada"] and s["responsavel_id"]
    r = client.post(f"/api/lgpd/solicitacoes/{s['id']}/providencias", json={
        "versao": s["versao"], "sistema": "CRM", "acao": "Avaliar retenção aplicável"})
    assert r.status_code == 200, r.text
    s = r.json()
    assert _acao(client, "solicitacoes", s, "atender").status_code == 422
    p = s["providencias"][0]
    s = _acao(client, "solicitacoes", s, f"providencias/{p['id']}/concluir", motivo="Retenção justificada em parecer").json()
    assert _acao(client, "solicitacoes", s, "atender", evidencia="").status_code == 422
    s = _acao(client, "solicitacoes", s, "atender", decisao="INDEFERIDA", motivo="Guarda mantida conforme avaliação documentada").json()
    assert s["estado"] == "INDEFERIDA" and s["encerrada_em"] and s["providencias"][0]["concluida"]
    assert _acao(client, "solicitacoes", s, "triar").status_code == 422
    assert client.get("/api/financeiro/titulos").json() == antes


def test_solicitacao_atendimento_e_prazo_coerente(client):
    t = _tratamento(client)
    s = _solicitacao(client, t)
    s = _acao(client, "solicitacoes", s, "triar").json()
    s = _acao(client, "solicitacoes", s, "atender", decisao="ATENDIDA").json()
    assert s["estado"] == "ATENDIDA" and s["evidencia_resposta"]
    r = client.post("/api/lgpd/solicitacoes", json={"tratamento_id": t["id"], "titular_identificado": "CLI-002",
        "tipo_solicitacao": "ACESSO", "canal": "Email", "descricao": "Solicitação de consulta", "data_recebimento": "2026-10-22",
        "prazo_resposta": "2026-10-21", "sistema_envolvido": "CRM"})
    assert r.status_code == 422


def test_incidente_contencao_avaliacao_comunicacao_historico(client):
    t = _tratamento(client)
    i = _novo(client, "incidentes", {"tratamento_id": t["id"], "incidente": "Acesso incorreto à lista",
        "data_ciencia": str(date.today()), "tipo_exposicao": "Acesso interno", "titulares_potencialmente_afetados": 3,
        "risco_relevante": "Risco avaliado pela equipe responsável"})
    assert _acao(client, "incidentes", i, "encerrar").status_code == 422
    assert _acao(client, "incidentes", i, "conter", evidencia="").status_code == 422
    i = _acao(client, "incidentes", i, "conter", motivo="Acesso restrito e sessões revogadas").json()
    assert i["estado"] == "CONTIDO" and i["medidas_contencao"]
    i = _acao(client, "incidentes", i, "encerrar", motivo="Comunicação avaliada e registrada pelo responsável").json()
    assert i["estado"] == "ENCERRADO" and i["avaliacao_comunicacao"]
    assert [h["acao"] for h in i["historico"]] == ["CRIAR", "CONTER", "ENCERRAR"]


def test_incidente_sem_avaliacao_nao_fica_preso_em_contido(client):
    t = _tratamento(client)
    i = _novo(client, "incidentes", {"tratamento_id": t["id"], "incidente": "Exposição a investigar",
        "data_ciencia": str(date.today()), "tipo_exposicao": "Investigação"})
    assert _acao(client, "incidentes", i, "conter").status_code == 422
    assert client.get(f"/api/lgpd/incidentes/{i['id']}").json()["estado"] == "ABERTO"


def test_lgpd_isola_listagem_detalhe_acao_e_relacao_por_empresa(client):
    t = _tratamento(client)
    with SessionLocal() as db:
        outra = Coligada(codigo=951, razao_social="Outra empresa", cnpj="12345678000100")
        db.add(outra); db.flush()
        db.add(Filial(coligada_id=outra.id, codigo="01", razao_social="Outra empresa", cnpj="12345678000280",
                      cidade="Manaus", uf="AM", codigo_ibge="1302603"))
        db.commit(); outra_id = outra.id
    h = {"X-Coligada-Id": str(outra_id)}
    assert client.get("/api/lgpd/tratamentos", headers=h).json() == []
    assert client.get(f"/api/lgpd/tratamentos/{t['id']}", headers=h).status_code == 404
    assert client.post(f"/api/lgpd/tratamentos/{t['id']}/inativar", headers=h,
                       json={"versao": t["versao"], "motivo": "Operação indevida"}).status_code == 404
    assert client.post("/api/lgpd/consentimentos", headers=h, json={"tratamento_id": t["id"],
        "titular_identificado": "CLI-001", "finalidade": "Consulta indevida", "versao_aviso": "v1", "meio_captura": "Portal"}).status_code == 404


def test_permissao_consulta_nao_autoriza_triagem_nem_outros_dominios(client):
    t = _tratamento(client)
    s = _solicitacao(client, t)
    coligada = client.get("/api/auth/me").json()["coligada"]["id"]
    p = client.post("/api/perfis", json={"sistema": "GLOBAIS", "codigo": "PRV_LEITURA", "nome": "Privacidade leitura",
        "permissoes": [{"recurso": "LGPD_SOLICITACOES", "acoes": ["consultar"]}]}).json()
    u = client.post("/api/usuarios", json={"nome": "Operador Privacidade", "email": "privacidade@erp.local",
        "senha": "Zx9@klmn7", "admin": False, "trocar_senha": False}).json()
    assert "id" in p and "id" in u, (p, u)
    r = client.put(f"/api/usuarios/{u['id']}/acessos", json={"acessos": [{"coligada_id": coligada,
        "sistema": "GLOBAIS", "perfil_id": p["id"], "supervisor": False}], "filiais": []})
    assert r.status_code == 200, r.text
    token = client.post("/api/auth/login", data={"username": "privacidade@erp.local", "password": "Zx9@klmn7"}).json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}
    assert client.get(f"/api/lgpd/solicitacoes/{s['id']}", headers=h).status_code == 200
    assert client.get("/api/lgpd/consentimentos", headers=h).status_code == 403
    assert client.post(f"/api/lgpd/solicitacoes/{s['id']}/triar", headers=h,
        json={"versao": s["versao"], "motivo": "Tentativa sem permissão", "evidencia": "DOC"}).status_code == 403


def test_versao_obsoleta_e_conflito_real_retornam_409_sem_sobrescrever(client):
    t = _tratamento(client, ativo=False)
    with SessionLocal() as db:
        antigo = db.get(Tratamento, t["id"])
        r = client.put(f"/api/lgpd/tratamentos/{t['id']}", json={**_dados_tratamento(area_responsavel="Equipe nova"), "versao": t["versao"]})
        assert r.status_code == 200, r.text
        assert _acao(client, "tratamentos", t, "ativar").status_code == 409
        usuario = client.get("/api/auth/me").json()["usuario"]["id"]
        with pytest.raises(HTTPException) as exc:
            _salvar(db, "tratamentos", lambda: service.editar(db, "tratamentos", antigo,
                TratamentoEdicao(**_dados_tratamento(area_responsavel="Escrita concorrente"), versao=t["versao"]), usuario))
        assert exc.value.status_code == 409
    atual = client.get(f"/api/lgpd/tratamentos/{t['id']}").json()
    assert atual["area_responsavel"] == "Equipe nova" and len(atual["historico"]) == 2


def test_estado_autor_e_empresa_nao_podem_ser_forjados_no_payload(client):
    r = client.post("/api/lgpd/tratamentos", json={**_dados_tratamento(), "estado": "ATIVO", "coligada_id": 999})
    assert r.status_code == 422
    with SessionLocal() as db:
        assert list(db.scalars(select(EventoPrivacidade))) == []
