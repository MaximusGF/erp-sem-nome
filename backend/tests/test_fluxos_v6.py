"""Fluxos de integração da v6 (F01–F18): monitor, invariantes de borda e saneamento cadastral."""
from datetime import date, timedelta

import pytest

from app.common import RegraNegocio
from app.database import SessionLocal
from tests.test_qualidade import _segundo

HOJE = date.today()


def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho, status=422):
    assert r.status_code == status, r.text
    assert trecho.lower() in str(r.json()["detail"]).lower(), r.json()["detail"]


def _cliente(client):
    return client.get("/api/cadastros/parceiros?eh_cliente=true").json()[0]


def test_monitor_lista_os_18_fluxos(client):
    fl = _ok(client.get("/api/integracoes/fluxos"))
    assert [f["id"] for f in fl] == [f"F{i:02d}" for i in range(1, 19)] and all(f["invariante"] for f in fl)


def test_f03_instalacao_nao_encerra_com_nc_critica_do_cliente(client):
    from app.modules.integracoes.fluxos import nc_critica_aberta
    cli = _cliente(client)
    eu = client.get("/api/auth/me").json()["usuario"]["id"]
    with SessionLocal() as db:
        assert nc_critica_aberta(db, cli["id"]) is None
    _ok(client.post("/api/qualidade/nao-conformidades", json={
        "origem": "CLIENTE", "descricao": "Bancada trincada na entrega", "severidade": "CRITICA", "responsavel_id": eu,
        "cliente_id": cli["id"]}), 201)
    with SessionLocal() as db:
        assert nc_critica_aberta(db, cli["id"]) is not None


def test_f14_local_interditado_pela_manutencao_nao_e_agendado(client):
    eu = client.get("/api/auth/me").json()["usuario"]["id"]
    filial = client.get("/api/filiais").json()[0]["id"]
    eq = _ok(client.post("/api/manutencao/equipamentos", json={"codigo": "AR-SR1", "descricao": "Ar-condicionado do showroom",
                                                               "localizacao": "Showroom", "unidade_fisica": "Loja", "criticidade": "C"}), 201)
    _ok(client.post("/api/manutencao/solicitacoes", json={"local": "Sala Cozinhas", "equipamento_id": eq["id"],
                                                          "descricao_defeito": "Vazamento no forro, sala interditada", "impacto_operacao": "PARADO",
                                                          "prioridade": "ALTA", "prazo_desejado": str(HOJE + timedelta(days=2)),
                                                          "evidencias": [{"arquivo": "forro.jpg", "categoria": "FOTO", "data": str(HOJE)}]}), 201)
    dia = (HOJE + timedelta(days=3)).isoformat()
    a = _ok(client.post("/api/expansao/agenda_showroom", json={"filial_id": filial, "dados": {
        "titulo": "Visita", "espaco": "Sala Cozinhas", "inicio": f"{dia}T10:00", "fim": f"{dia}T11:00", "consultor_id": eu,
        "visitante": "Helena", "finalidade": "PROJETO"}}), 201)
    _erro(client.post(f"/api/expansao/agenda_showroom/{a['id']}/acoes/confirmar", json={"versao": a["versao"], "dados": {}}), "interditado")
    tipos = {f["id"]: f["eventos"] for f in _ok(client.get("/api/integracoes/fluxos"))}
    assert tipos["F14"]["maintenance_required"] >= 1


def test_f05_fornecedor_bloqueado_so_com_excecao_registrada(client):
    from app.modules.compras.fornecedor_ciclo import CicloFornecedor
    from app.modules.compras.service import validar_fornecedor
    _, h2 = _segundo(client, "excecao2@erp.local")
    forn = next(p for p in client.get("/api/cadastros/parceiros?eh_fornecedor=true").json())
    eu = client.get("/api/auth/me").json()["usuario"]["id"]
    with SessionLocal() as db:
        c = CicloFornecedor(coligada_id=1, fornecedor_id=forn["id"], estado="BLOQUEADO", responsavel_id=eu, risco="ALTO", categorias=[],
                            historico=[], motivo="Falhas graves recorrentes")
        db.add(c)
        db.commit()
        cid = c.id
    with SessionLocal() as db, pytest.raises(RegraNegocio, match="bloqueado"):
        validar_fornecedor(db, forn["id"], 1)
    _erro(client.post(f"/api/compras/fornecedores-ciclo/{cid}/excecoes", json={"motivo": "curto", "validade": str(HOJE)}), "20 caracteres")
    ex = _ok(client.post(f"/api/compras/fornecedores-ciclo/{cid}/excecoes", json={
        "motivo": "Única fonte da peça para a obra emergencial do cliente", "validade": str(HOJE + timedelta(days=5)), "usos": 1}), 201)[0]
    assert client.post(f"/api/compras/fornecedores-ciclo/{cid}/excecoes/{ex['id']}/decidir", json={"aprovar": True}).status_code == 403
    _ok(client.post(f"/api/compras/fornecedores-ciclo/{cid}/excecoes/{ex['id']}/decidir", json={"aprovar": True}, headers=h2))
    with SessionLocal() as db:
        validar_fornecedor(db, forn["id"], 1)  # exceção aprovada: um uso
        db.commit()
    with SessionLocal() as db, pytest.raises(RegraNegocio, match="bloqueado"):
        validar_fornecedor(db, forn["id"], 1)  # usos esgotados


def test_f17_saneamento_nunca_so_pelo_nome(client):
    from app.modules.integracoes.models import ReferenciaExterna, SistemaExterno
    _, h2 = _segundo(client, "saneamento2@erp.local")
    cli = _cliente(client)
    with SessionLocal() as db:
        s = SistemaExterno(codigo="TOTVS-RM", nome="TOTVS RM", tipo="ERP")
        db.add(s)
        db.commit()
        sid = s.id
    base = {"tipo": "VINCULO_EXTERNO", "parceiro_id": cli["id"], "sistema_id": sid, "id_externo": "C-0099",
            "justificativa": "Mesmo cliente cadastrado no RM com código C-0099"}
    _erro(client.post("/api/cadastros/saneamento", json=base), "nunca é feito só pelo nome")
    _erro(client.post("/api/cadastros/saneamento", json={**base, "documento_externo": "11222333000181"}), "nome parecido")
    p = _ok(client.post("/api/cadastros/saneamento", json={**base, "documento_externo": cli["cpf_cnpj"]}), 201)
    assert client.post(f"/api/cadastros/saneamento/{p['id']}/decidir", json={"aprovar": True, "parecer": "Documento confere"}).status_code == 403
    _ok(client.post(f"/api/cadastros/saneamento/{p['id']}/decidir", json={"aprovar": True, "parecer": "Documento confere no RM"}, headers=h2))
    with SessionLocal() as db:
        from sqlalchemy import select
        assert db.scalar(select(ReferenciaExterna.registro_id).where(ReferenciaExterna.id_externo == "C-0099")) == cli["id"]
    outro = [x for x in client.get("/api/cadastros/parceiros").json() if x["id"] != cli["id"]][0]
    _erro(client.post("/api/cadastros/saneamento", json={"tipo": "INATIVAR_DUPLICADO", "parceiro_id": outro["id"], "principal_id": cli["id"],
                                                         "justificativa": "Parece ser o mesmo cliente pelo nome"}), "nunca só o nome")
    _erro(client.post("/api/cadastros/saneamento", json={"tipo": "ALTERACAO", "parceiro_id": cli["id"], "alteracoes": {"cpf_cnpj": "123"},
                                                         "justificativa": "Corrigir documento informado errado"}), "processo próprio")
    a = _ok(client.post("/api/cadastros/saneamento", json={"tipo": "ALTERACAO", "parceiro_id": cli["id"], "alteracoes": {"telefone": "92999990000"},
                                                           "justificativa": "Telefone atualizado pelo cliente por e-mail"}), 201)
    _ok(client.post(f"/api/cadastros/saneamento/{a['id']}/decidir", json={"aprovar": True, "parecer": "Confirmado com o cliente"}, headers=h2))
    assert next(x for x in client.get("/api/cadastros/parceiros").json() if x["id"] == cli["id"])["telefone"] == "92999990000"
    assert {f["id"]: f for f in _ok(client.get("/api/integracoes/fluxos"))}["F17"]["total"] >= 2
