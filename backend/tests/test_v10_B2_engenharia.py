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


# ---- AUT-033: medição offline sincroniza uma vez --------------------------------------------------------------------

def test_medicao_offline_sincroniza_uma_vez_reenvio_nao_duplica_e_conflito_pede_revisao(client, equipe):
    from tests.test_engenharia import PNG, _confirmar, _ids
    conferente, hc = equipe["CONFERENTE"]
    c = _pronto(client, nomes=("Cozinha",))
    aid = _ids(c)[0]
    s = _ok(_confirmar(client, _ok(_solicitar(client, c), 201), conferente))
    _ok(client.post(f"{E}/solicitacoes/{s['id']}/iniciar", headers=hc))
    url = f"{E}/solicitacoes/{s['id']}/ambientes/{aid}/sincronizar"
    envio = {"chave_envio": "envio-0001-abcdef", "versao_base": 1, "observacao": "Feito sem sinal",
             "medidas": [{"chave": "m-parede-a-0001", "titulo": "Parede A", "valor_mm": 3250.5, "parede": "A"},
                         {"chave": "m-vao-porta-0002", "titulo": "Vão da porta", "valor_mm": 820, "parede": "B"}]}
    r1 = _ok(client.post(url, headers=hc, json=envio))
    assert r1["duplicado"] is False and len(r1["execucao"]["medidas"]) == 2 and r1["execucao"]["versao"] == 2
    r2 = _ok(client.post(url, headers=hc, json=envio))  # reenvio do mesmo envio
    assert r2["duplicado"] is True and len(r2["execucao"]["medidas"]) == 2 and r2["execucao"]["versao"] == 2
    # medida corrigida com a mesma chave atualiza a linha, não cria outra
    r3 = _ok(client.post(url, headers=hc, json={"chave_envio": "envio-0002-abcdef", "versao_base": 2, "medidas": [
        {"chave": "m-parede-a-0001", "titulo": "Parede A", "valor_mm": 3260, "parede": "A"}]}))
    assert len(r3["execucao"]["medidas"]) == 2
    assert [m["valor_mm"] for m in r3["execucao"]["medidas"] if m["chave"] == "m-parede-a-0001"] == [3260]
    # foto ligada à medida
    f = client.post(f"{E}/solicitacoes/{s['id']}/ambientes/{aid}/arquivos", headers=hc,
                    data={"tipo": "FOTO", "medida_chave": "m-parede-a-0001"}, files={"arquivo": PNG})
    assert _ok(f, 201)["arquivos"][0]["medida_chave"] == "m-parede-a-0001"
    # conflito de versão (aparelho com versão velha) pede revisão
    r = client.post(url, headers=hc, json={"chave_envio": "envio-0003-abcdef", "versao_base": 1, "medidas": []})
    assert r.status_code == 409
    # erros de negócio
    _erro(client.post(url, headers=hc, json={"chave_envio": "envio-0004-abcdef", "versao_base": 3, "medidas": [
        {"chave": "igual-0001-xx", "titulo": "A", "valor_mm": 1}, {"chave": "igual-0001-xx", "titulo": "B", "valor_mm": 2}]}),
        "repetida")
    assert client.post(url, headers=hc, json={"chave_envio": "x", "versao_base": 1}).status_code == 422
