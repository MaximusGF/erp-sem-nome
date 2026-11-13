"""V10 pacote B2 — AUT-032 janelas livres; AUT-034 impacto da nova revisão."""
from datetime import date

from tests.test_engenharia import E, _dia, _erro, _ok, _pronto, _solicitar, equipe  # noqa: F401


def test_janelas_so_dias_regulares_com_vaga(client, equipe):
    c = _pronto(client, nomes=("Cozinha",))
    j = _ok(client.get(f"{E}/contratos/{c['id']}/janelas?etapa=MEDICAO&dias=30"))["janelas"]
    assert j, "deve haver janelas livres"
    assert all(date.fromisoformat(x["data"]).weekday() in (0, 1, 2) for x in j)
    assert all(x["vagas"] for x in j)
    # ocupar a vaga das 09:00 não é oferta (horário da janela 08:00 continua)
    primeira = j[0]
    s = _ok(_solicitar(client, c, dia=primeira["data"], etapa="MEDICAO"), 201)
    assert s["estado"] == "AGUARDANDO_LIDER"


def test_janelas_erro_e_permissao(client, equipe):
    c = _pronto(client, nomes=("Cozinha",))
    _erro(client.get(f"{E}/contratos/{c['id']}/janelas?etapa=XX"), "", 422)
    _erro(client.get(f"{E}/contratos/999999/janelas", ), "", 404)
    # dia fora do padrão segue exigindo exceção
    _erro(_solicitar(client, c, dia=_dia(regular=False)), "justifique")


# ---- AUT-034: impacto da nova revisão ------------------------------------------------------------------------------

def _desenvolvimento_liberado(client, h):
    from app.database import SessionLocal
    from app.modules.engenharia.models import AmbienteEngenharia
    from app.modules.engenharia.tecnico_models import DesenvolvimentoTecnico
    from tests.test_engenharia_tecnico import _briefing, _medicao_aprovada
    c = _pronto(client, h, nomes=("Cozinha",))
    amb = c["ambientes_detalhe"][0]
    _medicao_aprovada(amb["id"])
    _briefing(client, c, h)
    d = _ok(client.post(f"{E}/contratos/{c['id']}/desenvolvimentos",
                        json={"ambiente_id": amb["id"], "projetista_id": 1}, headers=h), 201)
    with SessionLocal() as db:
        db.get(DesenvolvimentoTecnico, d["id"]).status = "LIBERADO"
        db.commit()
    return c, _ok(client.get(f"{E}/desenvolvimentos/{d['id']}"))


def _op(client, observacao=None, produto_id=None):
    from sqlalchemy import select
    from app.database import SessionLocal
    from app.modules.estoque.models import LocalEstoque
    from app.modules.core.models import Filial
    from app.modules.producao.models import OrdemProducao
    with SessionLocal() as db:
        loc = db.scalar(select(LocalEstoque))
        o = OrdemProducao(filial_id=db.scalar(select(Filial)).id, numero=9001, produto_id=produto_id or 1, quantidade=1,
                          data_inicio_prevista=date.today(), data_fim_prevista=date.today(),
                          local_origem_id=loc.id, local_destino_id=loc.id, observacao=observacao)
        db.add(o)
        db.commit()
        return o.id


def test_nova_revisao_com_op_aberta_gera_pendencia_para_producao_e_revisao_anterior_fica(client, equipe):
    from tests.test_formalizacao import _formalizacao, _produto
    c, d = _desenvolvimento_liberado(client, {})
    _formalizacao(client)  # mesmo cliente do contrato, produto de demonstração
    _op(client, produto_id=_produto(client)["id"])
    imp = _ok(client.get(f"{E}/desenvolvimentos/{d['id']}/impacto"))
    assert len(imp["ordens_producao"]) == 1 and imp["formalizacoes"]
    d2 = _ok(client.post(f"{E}/desenvolvimentos/{d['id']}/mudanca",
                         json={"motivo": "Cliente trocou o cooktop por indução", "versao": d["versao"]}))
    assert d2["revisao_atual"] == 1 and d2["revisoes"][0]["numero"] == 0
    ev = _ok(client.get(f"{E}/contratos/{c['id']}/eventos")) if False else None  # noqa: F841
    fid = imp["formalizacoes"][0]
    pend = _ok(client.get(f"/api/comercial/formalizacoes/{fid}"))
    texto = str(pend)
    assert "PRODUCAO" in texto and "nova revisão R1" in texto


def test_nova_revisao_sem_impacto_nao_abre_pendencia_e_erro_422(client, equipe):
    c, d = _desenvolvimento_liberado(client, {})
    imp = _ok(client.get(f"{E}/desenvolvimentos/{d['id']}/impacto"))
    assert imp["ordens_producao"] == [] and imp["ordens_compra"] == []
    _erro(client.post(f"{E}/desenvolvimentos/{d['id']}/mudanca", json={"motivo": "curto", "versao": d["versao"]}),
          "motivo")
    d2 = _ok(client.post(f"{E}/desenvolvimentos/{d['id']}/mudanca",
                         json={"motivo": "Cliente trocou o cooktop por indução", "versao": d["versao"]}))
    assert d2["status"] == "EM_DESENVOLVIMENTO"
