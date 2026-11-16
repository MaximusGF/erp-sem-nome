"""V10 pacote A — V10-CPR-04: piloto do fornecedor com teto de valor e número de OCs."""
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.common import RegraNegocio
from app.database import SessionLocal
from app.modules.compras import piloto_v10
from app.modules.compras.fornecedor_ciclo import CicloFornecedor
from tests.test_compras_fornecedor_ciclo import C, PDF, _convite, _doc, _erro, _ok
from tests.test_compras_p2p import _oc_simples, _produto


def _em_analise(client):
    forn, cat, c = _convite(client)
    tok = c["token_convite"]
    _ok(_doc(client, tok, "CNPJ"), 201)
    from datetime import date, timedelta
    _ok(_doc(client, tok, "CERTIDAO_FGTS", date.today() + timedelta(days=90)), 201)
    _ok(client.post(f"{C}/convites-fornecedor/{tok}/concluir"))
    return forn, c["id"]


def test_piloto_limita_oc_e_exige_scorecard_para_concluir(client):
    forn, ciclo = _em_analise(client)
    _erro(client.post(f"{C}/fornecedores-ciclo/{ciclo}/piloto", json={"teto_valor": 0, "max_ocs": 1}), "")
    r = _ok(client.post(f"{C}/fornecedores-ciclo/{ciclo}/piloto", json={"teto_valor": 100, "max_ocs": 1}), 201)
    assert r["status"] == "ATIVO"
    _erro(client.post(f"{C}/fornecedores-ciclo/{ciclo}/piloto", json={"teto_valor": 100, "max_ocs": 1}), "em análise")
    with SessionLocal() as db:
        col = db.get(CicloFornecedor, ciclo).coligada_id
        with pytest.raises(RegraNegocio, match="teto"):
            piloto_v10.conferir_oc(db, forn, col, Decimal("500"))
    _oc_simples(client, _produto(client), 2, 28)  # 56 dentro do teto: conta 1 OC
    with SessionLocal() as db:
        col = db.get(CicloFornecedor, ciclo).coligada_id
        with pytest.raises(RegraNegocio, match="limite de 1"):
            piloto_v10.conferir_oc(db, forn, col, Decimal("10"))
    _erro(client.post(f"{C}/fornecedores-ciclo/{ciclo}/piloto/concluir", json={"parecer": "Piloto sem problemas"}),
          "scorecard")
    assert _ok(client.get(f"{C}/fornecedores-ciclo/{ciclo}/piloto"))[0]["ocs_emitidas"] == 1
