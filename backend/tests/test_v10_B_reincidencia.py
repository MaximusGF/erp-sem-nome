"""V10 pacote B — AUT-015 / F11 / F29: reincidência de chamados abre NC (uma por janela) e reabre CAPA eficaz."""
from datetime import date, datetime, timedelta

from sqlalchemy import select

from app.database import SessionLocal
from test_servicos import _chamado, _produto


def _chamados(client, n, produto):
    return [_chamado(client, produto_id=produto, assunto=f"Falha repetida {i}") for i in range(n)]


def test_tres_chamados_abrem_uma_nc_e_a_quarta_entra_na_mesma(client):
    from app.modules.qualidade.models import NaoConformidade
    from app.modules.qualidade.reincidencia_v10 import detectar
    produto = _produto(client)
    _chamados(client, 2, produto)
    with SessionLocal() as db:
        assert detectar(db)["ncs_abertas"] == 0  # abaixo do limite
    _chamados(client, 1, produto)
    with SessionLocal() as db:
        r = detectar(db)
        db.commit()
        assert r["ncs_abertas"] == 1
        assert detectar(db)["ncs_abertas"] == 0  # rodar de novo não duplica
        db.commit()
    _chamados(client, 1, produto)
    with SessionLocal() as db:
        r = detectar(db)
        db.commit()
        assert r["ncs_abertas"] == 0 and r["ncs_atualizadas"] == 1
        ncs = db.scalars(select(NaoConformidade).where(NaoConformidade.origem_tipo == "REINCIDENCIA")).all()
        assert len(ncs) == 1 and ncs[0].quantidade == 4 and ncs[0].origem == "CLIENTE"


def test_limite_e_janela_parametrizaveis(client):
    from app.modules.qualidade.reincidencia_v10 import detectar
    produto = _produto(client)
    _chamados(client, 2, produto)
    with SessionLocal() as db:
        assert detectar(db, limite=2)["ncs_abertas"] == 1
        assert detectar(db, limite=2, hoje=date.today() + timedelta(days=60))["ncs_abertas"] == 0  # fora da janela


def test_chamado_apos_capa_eficaz_reabre_a_capa(client):
    from app.modules.qualidade.models import Capa, NaoConformidade
    from app.modules.qualidade.reincidencia_v10 import detectar
    from app.modules.qualidade.tratamento import TratamentoNC
    from app.modules.qualidade import service as svc
    from app.modules.core.models import Filial, Usuario
    produto = _produto(client)
    with SessionLocal() as db:
        uid = db.scalar(select(Usuario.id).order_by(Usuario.id))
        filial = db.scalars(select(Filial)).first()
        nc = svc.abrir_nao_conformidade(db, filial, origem="INTERNA", severidade="MEDIA", responsavel_id=uid,
                                        usuario_id=uid, produto_id=produto, descricao="Defeito de fabricação no produto")
        capa = Capa(filial_id=filial.id, numero=1, tipo="CORRETIVA", nao_conformidade_id=nc.id, titulo="CAPA", causa_raiz="x",
                    metodo_analise="PDCA", acao_imediata="x", acao_corretiva="x", dono_id=uid,
                    data_limite=date.today(), criterio_eficacia="x", status="ENCERRADA", eficaz=True)
        db.add(capa)
        db.flush()
        t = TratamentoNC(nao_conformidade_id=nc.id, fase="EFICAZ", detectado_em=datetime.now(), gravidade="MEDIA",
                         capa_id=capa.id, eficacia_em=datetime.now() - timedelta(days=1), liberacao_autorizada=True)
        db.add(t)
        db.commit()
        nc_id, t_id = nc.id, t.id
    _chamado(client, produto_id=produto)  # um único chamado: abaixo do limite de NC, mas é recorrência
    with SessionLocal() as db:
        r = detectar(db)
        db.commit()
        assert r["capas_reabertas"] == 1 and r["ncs_abertas"] == 0
        assert db.get(TratamentoNC, t_id).fase == "REABERTA"
        assert detectar(db)["capas_reabertas"] == 0
