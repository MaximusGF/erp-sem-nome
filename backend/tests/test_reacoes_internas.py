"""Reações internas aos eventos do outbox (V10, claude-2): uma vez por evento, savepoint por reação, repetição com
espera, IGNORADO sem repetir e reprocessamento pelo monitor."""
from sqlalchemy import select

from app.database import SessionLocal
from app.modules.cadastros.models import Regiao
from app.modules.integracoes import dominio, reacoes

CHAMADAS: list[int] = []


@reacoes.reage("teste.reacao_ok", "teste_cria_regiao")
def _cria_regiao(db, ev):
    CHAMADAS.append(ev["aggregate_id"])
    codigo = f"R{ev['aggregate_id']}"
    if db.scalar(select(Regiao).where(Regiao.codigo == codigo)) is None:  # idempotente do lado do módulo
        db.add(Regiao(codigo=codigo, descricao="Criada pela reação"))
    return f"região {codigo}"


@reacoes.reage("teste.reacao_ok", "teste_falha")
def _falha(db, ev):
    db.add(Regiao(codigo="NAO-FICA", descricao="desfeita pelo savepoint"))
    raise RuntimeError("destino indisponível")


@reacoes.reage("teste.reacao_ignorada", "teste_ignora")
def _ignora(db, ev):
    raise reacoes.IgnorarReacao("empresa sem o módulo")


def _publicar(db, tipo, ag_id):
    dominio.publicar_evento(db, tipo, "teste", ag_id, 1, coligada_id=1)
    db.commit()


def test_reacao_roda_uma_vez_falha_repete_e_nao_desfaz_as_outras(client):
    CHAMADAS.clear()
    with SessionLocal() as db:
        _publicar(db, "teste.reacao_ok", 901)
        _publicar(db, "teste.reacao_ignorada", 902)
        r = reacoes.processar_reacoes(db)
        db.commit()
        assert r == {"OK": 1, "ERRO": 1, "IGNORADO": 1}
        assert db.scalar(select(Regiao).where(Regiao.codigo == "R901")) is not None
        assert db.scalar(select(Regiao).where(Regiao.codigo == "NAO-FICA")) is None  # savepoint desfez só a falha
        # nova rodada: nada a refazer (o erro só volta depois da espera)
        assert reacoes.processar_reacoes(db) == {"OK": 0, "ERRO": 0, "IGNORADO": 0}
        assert CHAMADAS == [901]

    m = client.get("/api/integracoes/reacoes").json()
    assert {"evento": "teste.reacao_ok", "reacao": "teste_cria_regiao",
            "descricao": ""} in m["registradas"] or any(x["reacao"] == "teste_cria_regiao" for x in m["registradas"])
    erro = next(e for e in m["execucoes"] if e["reacao"] == "teste_falha")
    assert erro["estado"] == "ERRO" and erro["tentativas"] == 1 and erro["proxima_tentativa"]
    assert "destino indisponível" in erro["resultado"]
    ign = next(e for e in m["execucoes"] if e["reacao"] == "teste_ignora")
    assert ign["estado"] == "IGNORADO" and ign["proxima_tentativa"] is None

    r = client.post(f"/api/integracoes/reacoes/{erro['id']}/reprocessar").json()
    assert r["estado"] == "ERRO" and r["tentativas"] == 2
    ok = next(e for e in m["execucoes"] if e["reacao"] == "teste_cria_regiao")
    assert client.post(f"/api/integracoes/reacoes/{ok['id']}/reprocessar").status_code == 422


def test_rotina_do_agendador_e_permissao(client):
    from app import agendador
    assert "reacoes_internas" in agendador.ROTINAS
    with SessionLocal() as db:
        _publicar(db, "teste.reacao_ok", 903)
        assert "1 ok" in agendador.ROTINAS["reacoes_internas"][1](db)
        db.commit()
    r = client.post("/api/integracoes/reacoes/processar")
    assert r.status_code == 200
