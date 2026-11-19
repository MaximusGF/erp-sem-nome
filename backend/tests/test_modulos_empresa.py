"""claude-2 — Módulos em uso por filial: com o financeiro, o estoque ou a contabilidade desligados, a nota fiscal (e os
outros módulos) seguem funcionando e só deixam de gerar efeitos no módulo desligado."""
from decimal import Decimal

from test_folha_apoio import usuario

M = "/api/config/modulos"


def _id(client, path, campo, valor):
    r = client.get(path).json()
    itens = r.get("itens", r) if isinstance(r, dict) else r
    return next(x["id"] for x in itens if x[campo] == valor)


def _filial(client):
    return client.get(M).json()["filiais"][0]["filial_id"]


def _desligar(client, filial, modulo, ligar=False):
    r = client.put(f"{M}/{filial}/{modulo}", json={"ativo": ligar, "motivo": "Esta filial não usa este módulo"})
    assert r.status_code == 200, r.text
    return r.json()


def _saldo(codigo: str) -> Decimal:
    from sqlalchemy import func, select

    from app.database import SessionLocal
    from app.modules.cadastros.models import Produto
    from app.modules.estoque.models import SaldoEstoque
    with SessionLocal() as db:
        pid = db.scalar(select(Produto.id).where(Produto.codigo == codigo))
        return db.scalar(select(func.coalesce(func.sum(SaldoEstoque.quantidade), 0)).where(SaldoEstoque.produto_id == pid))


def _kardex_do(mov_id: int) -> int:
    from sqlalchemy import func, select

    from app.database import SessionLocal
    from app.modules.estoque.models import Kardex
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(Kardex).where(Kardex.movimento_id == mov_id))


def _lancamentos_do(mov_id: int) -> int:
    from sqlalchemy import func, select

    from app.database import SessionLocal
    from app.modules.contabil.models import Lancamento
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(Lancamento).where(
            Lancamento.origem == "MOVIMENTO", Lancamento.origem_id == mov_id))


def _entrada(client, codigo="1001", qtd=50):
    tipo = _id(client, "/api/movimentos/tipos", "codigo", "3.1.01")
    mov = client.post("/api/movimentos", json={"tipo_id": tipo, "itens": [
        {"produto_id": _id(client, "/api/cadastros/produtos", "codigo", codigo), "quantidade": qtd, "preco_unitario": 30}]}).json()
    assert client.post(f"/api/movimentos/{mov['id']}/concluir").status_code == 200


def _nota(client, codigo="1001", com_condicao=True, qtd=2):
    corpo = {"tipo_id": _id(client, "/api/movimentos/tipos", "codigo", "2.2.01"),
             "parceiro_id": _id(client, "/api/cadastros/parceiros", "nome", "Construtora Alfa Ltda"),
             "itens": [{"produto_id": _id(client, "/api/cadastros/produtos", "codigo", codigo), "quantidade": qtd,
                        "preco_unitario": 42.90}]}
    if com_condicao:
        corpo["condicao_pagamento_id"] = _id(client, "/api/cadastros/condicoes-pagamento", "codigo", "003")
    r = client.post("/api/movimentos", json=corpo)
    return r


def test_padrao_tudo_ligado_e_a_nota_gera_todos_os_efeitos(client):
    lista = client.get(M).json()
    assert set(lista["modulos"]) == {"ESTOQUE", "FINANCEIRO", "CONTABIL"}
    assert all(m["ativo"] for f in lista["filiais"] for m in f["modulos"].values())
    assert client.get(f"{M}/atual").json() == {"ESTOQUE": True, "FINANCEIRO": True, "CONTABIL": True}
    _entrada(client)
    antes = _saldo("1001")
    sem = _nota(client, com_condicao=False)
    assert sem.status_code == 422 and "condição de pagamento" in sem.text  # com o financeiro ligado, continua exigida
    nf = _nota(client).json()
    assert client.post(f"/api/movimentos/{nf['id']}/concluir").status_code == 200
    assert len(client.get(f"/api/movimentos/{nf['id']}/titulos").json()) == 1
    assert _saldo("1001") == antes - 2 and _kardex_do(nf["id"]) == 1
    assert _lancamentos_do(nf["id"]) >= 1  # a carga de demonstração tem eventos contábeis da venda


def test_financeiro_desligado_a_nota_sai_sem_condicao_e_sem_titulos(client):
    f = _filial(client)
    _entrada(client)
    _desligar(client, f, "FINANCEIRO")
    assert client.get(f"{M}/atual").json()["FINANCEIRO"] is False
    r = _nota(client, com_condicao=False)
    assert r.status_code == 201, r.text
    nf = r.json()
    c = client.post(f"/api/movimentos/{nf['id']}/concluir")
    assert c.status_code == 200, c.text
    assert c.json()["status_nfe"] == "GERADA" and len(c.json()["chave_acesso"]) == 44
    assert client.get(f"/api/movimentos/{nf['id']}/titulos").json() == []
    assert _kardex_do(nf["id"]) == 1  # o estoque, ligado, baixou normalmente


def test_estoque_desligado_nota_sem_saldo_e_cancelamento_nao_devolve_o_que_nao_saiu(client):
    f = _filial(client)
    assert _saldo("1002") == 0
    trava = _nota(client, codigo="1002").json()
    r = client.post(f"/api/movimentos/{trava['id']}/concluir")
    assert r.status_code == 422 and "Estoque insuficiente" in r.text  # ligado: sem saldo não sai
    client.delete(f"/api/movimentos/{trava['id']}")
    _desligar(client, f, "ESTOQUE")
    nf = _nota(client, codigo="1002").json()
    c = client.post(f"/api/movimentos/{nf['id']}/concluir")
    assert c.status_code == 200, c.text
    assert _saldo("1002") == 0 and _kardex_do(nf["id"]) == 0
    assert len(client.get(f"/api/movimentos/{nf['id']}/titulos").json()) == 1  # o financeiro, ligado, gerou o título
    # o estoque passa a ser usado; cancelar a nota de antes não devolve ao saldo o que nunca saiu
    ligado = _desligar(client, f, "ESTOQUE", ligar=True)
    assert ligado["ativo"] and "saldo inicial" in ligado["orientacao"]
    cancel = client.post(f"/api/movimentos/{nf['id']}/cancelar", json={"motivo": "Teste de cancelamento sem estoque"})
    assert cancel.status_code == 200, cancel.text
    assert _saldo("1002") == 0
    assert all(t["status"] == "CANCELADO" for t in client.get(f"/api/movimentos/{nf['id']}/titulos").json())


def test_contabilidade_desligada_a_nota_nao_lanca(client):
    f = _filial(client)
    _entrada(client)
    _desligar(client, f, "CONTABIL")
    nf = _nota(client).json()
    assert client.post(f"/api/movimentos/{nf['id']}/concluir").status_code == 200
    assert _lancamentos_do(nf["id"]) == 0
    assert len(client.get(f"/api/movimentos/{nf['id']}/titulos").json()) == 1


def test_so_quem_administra_filiais_muda_e_com_motivo(client):
    f = _filial(client)
    _u, h = usuario(client, "MODLEITOR", {"RH_PORTAL": ["consultar"]})
    assert client.put(f"{M}/{f}/ESTOQUE", headers=h, json={"ativo": False, "motivo": "sem permissão"}).status_code == 403
    assert client.get(M, headers=h).status_code == 403
    assert client.get(f"{M}/atual", headers=h).status_code == 200  # qualquer usuário sabe o que a filial usa
    assert client.put(f"{M}/{f}/ESTOQUE", json={"ativo": False, "motivo": "abc"}).status_code == 422
    assert client.put(f"{M}/{f}/XYZ", json={"ativo": False, "motivo": "Módulo que não existe"}).status_code == 422
    assert client.put(f"{M}/{f}/ESTOQUE", json={"ativo": True, "motivo": "Já está ligado"}).status_code == 422
    assert client.put(f"{M}/999999/ESTOQUE", json={"ativo": False, "motivo": "Filial de outro grupo"}).status_code == 422
