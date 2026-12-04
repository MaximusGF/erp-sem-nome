"""claude-2 — Módulos em uso por filial: com o financeiro, o estoque ou a contabilidade desligados, a nota fiscal (e os
outros módulos) seguem funcionando e só deixam de gerar efeitos no módulo desligado."""
from decimal import Decimal

from test_folha_apoio import usuario

M = "/api/config/modulos"
TODOS = ("COMERCIAL", "SERVICOS", "COMPRAS", "ESTOQUE", "PRODUCAO", "PROJETOS", "EXPANSAO", "FINANCEIRO", "CONTABIL",
         "FISCAL", "RH", "BI", "TI")  # TI: projetos de software (03/12/2026)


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
    assert set(lista["modulos"]) == set(TODOS)
    assert all(m["ativo"] for f in lista["filiais"] for m in f["modulos"].values())
    assert client.get(f"{M}/atual").json() == {m: True for m in TODOS}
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


# ---- todos os módulos: cada um desliga sem travar os outros -------------------------------------------------------

def test_cada_recurso_de_permissao_pertence_a_um_modulo_ou_a_base():
    from app.modules.modulos_empresa.service import modulo_do_recurso
    assert modulo_do_recurso("RH_FUNCIONARIOS") == "RH"
    assert modulo_do_recurso("MOV_VENDA") == "COMERCIAL" and modulo_do_recurso("MOV_COMPRA") == "COMPRAS"
    assert modulo_do_recurso("PTL_FORNECEDOR") == "COMPRAS" and modulo_do_recurso("PTL_CONTAS") is None
    assert modulo_do_recurso("FIN_TITULOS") == "FINANCEIRO" and modulo_do_recurso("CTB_LANCAMENTOS") == "CONTABIL"
    for base in ("CFG_FILIAIS", "CAD_PRODUTOS", "SEG_USUARIOS", "WKF_TAREFAS", "PAINEL", "DOC_DOCUMENTOS"):
        assert modulo_do_recurso(base) is None  # a base nunca desliga (dá para religar qualquer módulo)


def test_menu_sabe_o_que_a_filial_usa(client):
    f = _filial(client)
    r = client.get(f"{M}/recursos").json()
    assert all(r["ativos"].values()) and r["prefixos"]["CRM"] == "COMERCIAL" and r["recursos"]["MOV_VENDA"] == "COMERCIAL"
    _desligar(client, f, "FISCAL")
    assert client.get(f"{M}/recursos").json()["ativos"]["FISCAL"] is False


def test_rh_desligado_trava_so_o_rh_e_o_resto_segue(client):
    f = _filial(client)
    _entrada(client)
    _desligar(client, f, "RH")
    consulta = client.get("/api/folha/funcionarios")
    assert consulta.status_code == 200  # o que já existe continua consultável
    grava = client.post("/api/folha/funcionarios", json={"nome": "Teste"})
    assert grava.status_code == 403 and "não está em uso" in grava.text and "Módulos em uso" in grava.text
    nf = _nota(client).json()  # vendas, estoque e financeiro seguem como sempre
    assert client.post(f"/api/movimentos/{nf['id']}/concluir").status_code == 200
    assert len(client.get(f"/api/movimentos/{nf['id']}/titulos").json()) == 1
    _desligar(client, f, "RH", ligar=True)  # a base (Sistema › Módulos em uso) nunca trava: religa
    assert client.post("/api/folha/funcionarios", json={"nome": "Teste"}).status_code != 403


def test_compras_desligado_nao_trava_vendas(client):
    f = _filial(client)
    _entrada(client)
    _desligar(client, f, "COMPRAS")
    assert client.post("/api/compras/requisicoes", json={}).status_code == 403
    assert client.get("/api/compras/requisicoes").status_code == 200
    nf = _nota(client).json()
    assert client.post(f"/api/movimentos/{nf['id']}/concluir").status_code == 200


def test_todas_as_filiais_nao_trava(client):
    f = _filial(client)
    _desligar(client, f, "RH")
    r = client.post("/api/folha/funcionarios", json={"nome": "Teste"}, headers={"X-Filial-Id": "todas"})
    assert r.status_code != 403 or "não está em uso" not in r.text  # sem filial escolhida, cada gravação valida a sua


# ---- pontes: o efeito de um módulo no outro só existe com os dois ligados -----------------------------------------

def test_fiscal_desligado_nota_sem_impostos_e_sem_nfe_mas_com_financeiro(client):
    f = _filial(client)
    _entrada(client)
    _desligar(client, f, "FISCAL")
    r = _nota(client)
    assert r.status_code == 201, r.text
    nf = r.json()
    c = client.post(f"/api/movimentos/{nf['id']}/concluir")
    assert c.status_code == 200, c.text
    assert c.json()["status_nfe"] == "NAO_SE_APLICA" and not c.json()["chave_acesso"]  # sem fiscal, não há NF-e
    assert len(client.get(f"/api/movimentos/{nf['id']}/titulos").json()) == 1  # o financeiro, ligado, gerou o título
    cancel = client.post(f"/api/movimentos/{nf['id']}/cancelar", json={"motivo": "Teste de cancelamento sem fiscal"})
    assert cancel.status_code == 200, cancel.text


def test_reacao_de_modulo_desligado_e_ignorada(client):
    import json
    from datetime import datetime

    from app.database import SessionLocal
    from app.modules.integracoes import reacoes
    from app.modules.integracoes.models import EventoSaida
    f = _filial(client)
    _desligar(client, f, "SERVICOS")
    chamadas = []

    def reacao_de_servicos(db, envelope):
        chamadas.append(envelope)
        return "rodou"
    reacao_de_servicos.__module__ = "app.modules.servicos.reacoes"
    r = reacoes.Reacao("teste_modulos", "teste_modulos_servicos", reacao_de_servicos, "teste")
    with SessionLocal() as db:
        ev = EventoSaida(tipo="teste_modulos", chave_agregado="t:1", payload=json.dumps({"branch_id": f}),
                         estado="PENDENTE", criado_em=datetime.now())
        db.add(ev)
        db.flush()
        ex = reacoes.executar(db, ev, r)
        assert ex.estado == reacoes.R_IGNORADO and "não está em uso" in ex.resultado and chamadas == []
        outra = EventoSaida(tipo="teste_modulos", chave_agregado="t:2", payload=json.dumps({"branch_id": None}),
                            estado="PENDENTE", criado_em=datetime.now())
        db.add(outra)
        db.flush()
        reacao_de_servicos.__module__ = "app.modules.cadastros.reacoes"  # base: sempre roda
        assert reacoes.executar(db, outra, reacoes.Reacao("teste_modulos", "teste_base", reacao_de_servicos, "")).estado == reacoes.R_OK
        db.rollback()


def test_local_de_estoque_e_cadastro_da_base(client):
    from app.modules.modulos_empresa.service import modulo_do_recurso
    assert modulo_do_recurso("EST_LOCAIS") is None and modulo_do_recurso("EST_AJUSTES") == "ESTOQUE"
    f = _filial(client)
    _desligar(client, f, "ESTOQUE")
    assert client.get(f"{M}/recursos").json()["base"] == ["EST_LOCAIS"]
    r = client.post("/api/estoque/locais", json={"codigo": "SEM-EST", "descricao": "Local da loja sem estoque"})
    assert "não está em uso" not in r.text


def test_pontes_aparecem_na_tela(client):
    pontes = client.get(M).json()["pontes"]
    pares = {(p["origem"], p["destino"]) for p in pontes}
    assert {("COMERCIAL", "FINANCEIRO"), ("RH", "CONTABIL"), ("SERVICOS", "FISCAL"), ("EXPANSAO", "PRODUCAO")} <= pares
    from app.modules.modulos_empresa.service import MODULOS
    assert all(p["origem"] in MODULOS and p["destino"] in MODULOS for p in pontes)
