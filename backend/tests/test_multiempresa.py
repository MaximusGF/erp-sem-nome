"""Grupo com mais de uma empresa: o que é de cada empresa não pode colidir com o da outra.
- título com o mesmo número, parcela e cliente em empresas diferentes (as duas emitiram a NF nº 1 série 1);
- cadastro compartilhado (natureza) apontando para a conta de outra empresa usa a conta de mesmo código desta;
- empresa criada pela tela já nasce com os padrões (escala de proficiência)."""
from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.common import RegraNegocio
from app.database import SessionLocal
from app.modules.contabil import service as contabil
from app.modules.contabil.models import PlanoConta
from app.modules.core.models import Coligada, Filial
from app.modules.financeiro.models import Titulo


def _empresa(client, cnpj="46379621000129"):
    c = client.post("/api/coligadas", json={"codigo": 2, "razao_social": "Smart Design Ltda", "nome_fantasia": "Smart",
                                           "cnpj": cnpj})
    assert c.status_code == 201, c.text
    return c.json()


def test_empresa_nova_ja_nasce_com_a_escala_padrao(client):
    from app.modules.desenvolvimento.models import EscalaProficiencia
    c = _empresa(client)
    with SessionLocal() as db:
        assert db.scalar(select(EscalaProficiencia.id).where(EscalaProficiencia.coligada_id == c["id"],
                                                             EscalaProficiencia.status == "VIGENTE"))


def test_titulo_com_mesmo_numero_em_empresas_diferentes(client):
    c = _empresa(client)
    with SessionLocal() as db:
        f1 = db.scalar(select(Filial).order_by(Filial.id))
        f2 = Filial(**{k: getattr(f1, k) for k in Filial.__table__.columns.keys() if k not in ("id", "criado_em", "atualizado_em")})
        f2.coligada_id, f2.codigo, f2.cnpj = c["id"], "2", "46379621000129"
        db.add(f2)
        db.flush()
        base = {"tipo": "RECEBER", "prefixo": "1", "numero": "1", "parcela": 1, "parceiro_id": 1, "emissao": date.today(),
                "vencimento": date.today(), "data_previsao_baixa": date.today(), "valor": 100, "saldo": 100, "status": "ABERTO"}
        db.add_all([Titulo(filial_id=f1.id, **base), Titulo(filial_id=f2.id, **base)])
        db.flush()  # empresas diferentes: pode
        db.add(Titulo(filial_id=f2.id, **base))
        with pytest.raises(IntegrityError):  # mesma filial: continua proibido
            db.flush()
        db.rollback()


def test_natureza_compartilhada_usa_a_conta_de_mesmo_codigo_desta_empresa(client):
    c = _empresa(client)
    with SessionLocal() as db:
        conta1 = db.scalar(select(PlanoConta).where(PlanoConta.coligada_id == 1, PlanoConta.tipo == "ANALITICA"))
        assert contabil.conta_da_coligada(db, conta1.id, 1, "natureza") == conta1.id
        with pytest.raises(RegraNegocio):  # a empresa nova ainda não tem a conta equivalente
            contabil.conta_da_coligada(db, conta1.id, c["id"], "natureza")
        conta2 = PlanoConta(coligada_id=c["id"], codigo=conta1.codigo, descricao=conta1.descricao, tipo="ANALITICA",
                            natureza=conta1.natureza, grupo=conta1.grupo, grupo_dre=conta1.grupo_dre)
        db.add(conta2)
        db.flush()
        assert contabil.conta_da_coligada(db, conta1.id, c["id"], "natureza") == conta2.id
        db.rollback()
