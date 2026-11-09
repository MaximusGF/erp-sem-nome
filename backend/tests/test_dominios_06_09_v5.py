"""Domínios 06 a 09 (v5): quarentena fora do disponível e sem saída por transferência (06-03/06-04), devolução de
venda retida até a inspeção (07-08), limite e exceção de crédito aprovados por outra pessoa (08-03), posição
bancária conciliada à parte na previsão (08-05) e aprovação do lote presa ao conteúdo (09-03)."""
from datetime import date, timedelta
from decimal import Decimal

from app.database import SessionLocal
from tests.test_estoque_wms import _endereco, _entrar, _local, _produto, _saldo
from tests.test_qualidade import _segundo
from tests.apoio_segregacao import segundo_aprovador

HOJE = date.today()


def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho, status=422):
    assert r.status_code == status, r.text
    assert trecho.lower() in str(r.json()["detail"]).lower(), r.json()["detail"]


def test_quarentena_nao_e_disponivel_e_nao_sai_por_transferencia(client):
    local, produto = _local(client), _produto(client, "1001")
    q = _endereco(client, local, "QUA", tipo="QUARENTENA")
    pick = _endereco(client, local, "PCK", tipo="PICKING")
    antes = _saldo(client, produto, local)
    _entrar(client, produto, 10, endereco_id=q["id"])
    s = _saldo(client, produto, local)
    assert s["quantidade"] - antes["quantidade"] == 10 and s["disponivel"] == antes["disponivel"]
    _erro(client.post(f"/api/estoque/enderecos/{q['id']}/mover", json={"produto_id": produto, "quantidade": 5, "endereco_destino_id": pick["id"]}),
          "quarentena")
    _entrar(client, produto, 3, endereco_id=pick["id"])
    _ok(client.post(f"/api/estoque/enderecos/{pick['id']}/bloqueio", json={"bloquear": True, "motivo": "Estante em manutenção"}))
    _erro(client.post(f"/api/estoque/enderecos/{pick['id']}/mover", json={"produto_id": produto, "quantidade": 1}), "bloqueado")


def test_devolucao_de_venda_fica_retida_ate_a_inspecao(client):
    from tests.test_nfe import _emitir_nf, _subir_certificado
    _subir_certificado(client)
    nf = _emitir_nf(client)
    client.post(f"/api/fiscal/nfe/{nf['id']}/transmitir")
    doc = client.get(f"/api/fiscal/devolucoes/documento?chave={nf['chave_acesso']}").json()
    item = doc["itens"][0]
    produto, local = item.get("produto_id"), None
    _ok(client.post("/api/fiscal/devolucoes", json={"movimento_origem_id": nf["id"], "motivo": "Cliente devolveu duas peças riscadas",
                                                    "itens": [{"item_id": item["item_id"], "quantidade": 2}]}), 201)
    pend = _ok(client.get("/api/estoque/inspecoes-retorno?estado=PENDENTE"))
    assert len(pend) == 1 and float(pend[0]["quantidade"]) == 2
    produto, local = pend[0]["produto_id"], pend[0]["local_id"]
    s = _saldo(client, produto, local)
    assert s["bloqueado"] >= 2  # voltou ao físico, mas não ao vendável
    _erro(client.post(f"/api/estoque/inspecoes-retorno/{pend[0]['id']}/decidir", json={"liberar": True, "laudo": "ok"}), "")
    fisico = s["quantidade"]
    _ok(client.post(f"/api/estoque/inspecoes-retorno/{pend[0]['id']}/decidir", json={"liberar": False, "laudo": "Riscos profundos no tampo: descarte"}))
    s2 = _saldo(client, produto, local)
    assert s2["quantidade"] == fisico - 2 and s2["bloqueado"] == s["bloqueado"] - 2
    _erro(client.post(f"/api/estoque/inspecoes-retorno/{pend[0]['id']}/decidir", json={"liberar": True, "laudo": "Reinspeção posterior do lote"}),
          "já inspecionado")


def test_limite_e_excecao_de_credito_por_outra_pessoa(client):
    from app.modules.cadastros.models import Parceiro
    from app.modules.financeiro.service import analisar_credito
    from app.common import RegraNegocio
    import pytest
    _, h2 = _segundo(client, "credito2@erp.local")
    cli = _ok(client.post("/api/cadastros/parceiros", json={"tipo_pessoa": "J", "cpf_cnpj": "45997418000153", "nome": "Construtora Ômega Ltda",
                                                            "uf": "AM", "limite_credito": 1000}), 201)
    _erro(client.put(f"/api/cadastros/parceiros/{cli['id']}", json={**{k: cli[k] for k in ("tipo_pessoa", "cpf_cnpj", "nome", "uf")},
                                                                   "limite_credito": 5000}), "solicitação aprovada")
    s = _ok(client.post("/api/cadastros/credito/solicitacoes-limite", json={"parceiro_id": cli["id"], "limite_novo": 5000,
                                                                            "justificativa": "Obra nova com contrato assinado de R$ 80 mil"}), 201)
    _erro(client.post(f"/api/cadastros/credito/solicitacoes-limite/{s['id']}/decidir", json={"aprovar": True, "parecer": "De acordo com a análise"}),
          "não o aprova", 403)
    assert _ok(client.post(f"/api/cadastros/credito/solicitacoes-limite/{s['id']}/decidir", json={"aprovar": True, "parecer": "Balanço e referências ok"},
                           headers=h2))["limite_credito"] == 5000
    # exceção: cobre o estouro de limite uma única vez
    with SessionLocal() as db, pytest.raises(RegraNegocio, match="Limite"):
        analisar_credito(db, db.get(Parceiro, cli["id"]), Decimal(9000))
    e = _ok(client.post("/api/cadastros/credito/excecoes", json={"parceiro_id": cli["id"], "valor": 9000, "validade": str(HOJE + timedelta(days=5)),
                                                                 "motivo": "Pedido único de fim de obra, garantido por cheque caução"}), 201)
    _erro(client.post(f"/api/cadastros/credito/excecoes/{e['id']}/decidir", json={"aprovar": True, "parecer": "Pode liberar"}), "não a aprova", 403)
    _ok(client.post(f"/api/cadastros/credito/excecoes/{e['id']}/decidir", json={"aprovar": True, "parecer": "Caução conferida"}, headers=h2))
    with SessionLocal() as db:
        analisar_credito(db, db.get(Parceiro, cli["id"]), Decimal(9000))
        db.commit()
    with SessionLocal() as db, pytest.raises(RegraNegocio, match="Limite"):
        analisar_credito(db, db.get(Parceiro, cli["id"]), Decimal(9000))


def test_previsao_de_caixa_traz_posicao_conciliada_a_parte(client):
    filial = client.get("/api/filiais").json()[0]["id"]
    r = _ok(client.get(f"/api/financeiro/fluxo-caixa?inicio={HOJE}&fim={HOJE + timedelta(days=5)}"))
    assert "posicao_bancaria_conciliada" in r and isinstance(r["posicao_bancaria_conciliada"], list)
    assert filial


def test_lote_bancario_aprovado_nao_muda_sem_nova_aprovacao(client):
    from app.modules.bancario.models import OrdemBancaria
    from tests.test_bancario import _convenio, _favorecido, _lote, _titulo
    lote = _lote(client, _convenio(client), _favorecido(client), _titulo(client))
    _ok(client.post(f"/api/bancario/lotes/{lote['id']}/autorizar", headers=segundo_aprovador(client)))
    with SessionLocal() as db:  # alguém altera o valor de uma ordem depois da aprovação
        o = db.query(OrdemBancaria).filter(OrdemBancaria.lote_id == lote["id"]).first()
        o.valor = o.valor + 1
        db.commit()
    _erro(client.post(f"/api/bancario/lotes/{lote['id']}/remessa"), "mudou depois da aprovação")
