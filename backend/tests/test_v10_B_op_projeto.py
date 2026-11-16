"""V10 pacote B — F22: OP concluída publica workorder.completed e avisa o projeto vinculado."""
from sqlalchemy import select

from app.database import SessionLocal
from test_producao import _engenharia, _estoque_componentes, _ok
from test_projetos import _corpo_projeto


def test_op_concluida_com_projeto_registra_no_projeto_uma_vez(client):
    from app.modules.integracoes import reacoes
    from app.modules.integracoes.models import EventoSaida
    from app.modules.projetos.models import EventoProjeto
    eng = _engenharia(client)
    _estoque_componentes(client, eng)
    prj = _ok(client.post("/api/projetos/projetos", json=_corpo_projeto(client)), 201)
    from datetime import timedelta
    from test_producao import HOJE, _local
    local = _local(client)
    op = _ok(client.post("/api/producao/ordens", json={
        "produto_id": eng["acabado"], "quantidade": 10, "data_inicio_prevista": str(HOJE),
        "data_fim_prevista": str(HOJE + timedelta(days=5)), "local_origem_id": local, "local_destino_id": local,
        "projeto_id": prj["id"]}), 201)
    assert op["projeto_id"] == prj["id"]
    with SessionLocal() as db:
        from app.modules.producao.models import OrdemProducao
        from app.modules.producao.qualidade_v10 import publicar_op_concluida
        publicar_op_concluida(db, db.get(OrdemProducao, op["id"]))
        db.commit()
        assert db.scalar(select(EventoSaida.id).where(EventoSaida.tipo == "workorder.completed")) is not None
        reacoes.processar_reacoes(db)
        reacoes.processar_reacoes(db)
        db.commit()
        n = len(db.scalars(select(EventoProjeto).where(EventoProjeto.documento_tipo == "OP")).all())
        assert n == 1
