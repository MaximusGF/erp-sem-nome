"""Domínios 11 a 13 (v5): período fechado só reabre com motivo (11-04), mesmo custo não rateado duas vezes (12-05),
atribuição de centro de resultado com vigência (12-03) e agenda comercial sem sobreposição silenciosa (13-01)."""
from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.common import RegraNegocio
from app.database import SessionLocal

HOJE = date.today()


def _ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json()


def _erro(r, trecho, status=422):
    assert r.status_code == status, r.text
    assert trecho.lower() in str(r.json()["detail"]).lower(), r.json()["detail"]


def _centros(n=2):
    from app.modules.contabil.models import CentroCusto
    with SessionLocal() as db:
        ids = []
        for i in range(n):
            c = db.scalar(select(CentroCusto).where(CentroCusto.codigo == f"CC-V5-{i}"))
            if c is None:
                c = CentroCusto(coligada_id=1, codigo=f"CC-V5-{i}", descricao=f"Centro v5 {i}", ativo=True)
                db.add(c)
                db.flush()
            ids.append(c.id)
        db.commit()
        return ids


def test_periodo_fechado_nao_reabre_pela_tela_de_periodos(client):
    alvo = date(HOJE.year - 3, 1, 1)
    _ok(client.put("/api/contabil/periodos", json={"ano": alvo.year, "mes": alvo.month, "fechado": True}))
    _erro(client.put("/api/contabil/periodos", json={"ano": alvo.year, "mes": alvo.month, "fechado": False}), "reabertura")
    _ok(client.post("/api/contabil/periodos/reabrir", json={"ano": alvo.year, "mes": alvo.month, "motivo": "Ajuste apontado pela auditoria externa"}))


def test_mesmo_custo_nao_e_rateado_duas_vezes(client):
    from app.modules.contabil.models import CentroCusto
    from app.modules.controladoria.models import ExecucaoRateio, RegraRateio
    from app.modules.controladoria.service import executar_rateio
    from datetime import datetime
    ids = _centros()
    with SessionLocal() as db:
        ccs = [db.get(CentroCusto, i) for i in ids]
        destinos = '[{"centro_custo_id": %d, "percentual": 100}]' % ccs[1].id
        r1 = RegraRateio(coligada_id=1, descricao="Aluguel por área", centro_origem_id=ccs[0].id, criterio="área", destinos=destinos, ativo=True)
        r2 = RegraRateio(coligada_id=1, descricao="Aluguel por headcount", centro_origem_id=ccs[0].id, criterio="headcount", destinos=destinos, ativo=True)
        db.add_all([r1, r2])
        db.flush()
        comp = f"{HOJE.year}-{HOJE.month:02d}"
        db.add(ExecucaoRateio(regra_id=r1.id, competencia=comp, valor_rateado=0, executado_em=datetime.now()))
        db.flush()
        with pytest.raises(RegraNegocio, match="já foi rateado"):
            executar_rateio(db, r2, comp)
        db.rollback()


def test_centro_de_resultado_guarda_vigencia_da_atribuicao(client):
    from app.modules.contabil.models import CentroCusto
    from app.modules.corporativo.models import HistoricoCrCusto
    ccs = _centros()
    base = {"codigo": "CR-HIST", "nome": "Centro histórico"}
    cr = _ok(client.post("/api/corporativo/centros-resultado", json={**base, "centros_custo": [ccs[0]]}), 201)
    with SessionLocal() as db:  # a atribuição existia há um mês
        for h in db.scalars(select(HistoricoCrCusto).where(HistoricoCrCusto.centro_resultado_id == cr["id"])):
            h.vigente_desde = HOJE - timedelta(days=30)
        db.commit()
    _ok(client.put(f"/api/corporativo/centros-resultado/{cr['id']}", json={**base, "centros_custo": [ccs[1]]}))
    ontem = {a["centro_custo_id"] for a in _ok(client.get(f"/api/corporativo/centros-resultado/atribuicao?data={HOJE - timedelta(days=1)}"))
             if a["centro_resultado_id"] == cr["id"]}
    hoje = {a["centro_custo_id"] for a in _ok(client.get(f"/api/corporativo/centros-resultado/atribuicao?data={HOJE}"))
            if a["centro_resultado_id"] == cr["id"]}
    assert ontem == {ccs[0]} and ccs[1] in hoje


def test_agenda_comercial_sem_sobreposicao_sem_excecao(client):
    lead = _ok(client.post("/api/crm/leads", json={"nome": "Beatriz Lima", "email": "beatriz@studio.com.br"}), 201)
    dia = str(HOJE + timedelta(days=2))
    _ok(client.post(f"/api/crm/leads/{lead['id']}/atividades", json={"tipo": "REUNIAO", "assunto": "Apresentação do projeto",
                                                                      "data_prevista": dia, "hora_inicio": "10:00", "hora_fim": "11:00"}), 201)
    _erro(client.post(f"/api/crm/leads/{lead['id']}/atividades", json={"tipo": "VISITA", "assunto": "Visita ao showroom",
                                                                       "data_prevista": dia, "hora_inicio": "10:30", "hora_fim": "11:30"}), "sobreposto")
    _ok(client.post(f"/api/crm/leads/{lead['id']}/atividades", json={"tipo": "VISITA", "assunto": "Visita ao showroom",
                                                                     "data_prevista": dia, "hora_inicio": "10:30", "hora_fim": "11:30",
                                                                     "justificativa_sobreposicao": "Cliente só pode neste horário; colega cobre a reunião"}), 201)
    _erro(client.post(f"/api/crm/leads/{lead['id']}/atividades", json={"tipo": "LIGACAO", "assunto": "Retorno", "data_prevista": dia,
                                                                       "hora_inicio": "15:00", "hora_fim": "14:00"}), "fim depois")
