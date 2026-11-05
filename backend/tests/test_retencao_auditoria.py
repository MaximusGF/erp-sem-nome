"""Retenção da auditoria: arquiva em gzip com hash, exclui em lotes, só o que foi selado, e a cadeia continua
verificável contra a origem arquivada."""
import gzip
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import delete, func, select

from app import agendador
from app.config import settings
from app.database import SessionLocal
from app.modules.seguranca import governanca, retencao
from app.modules.seguranca.identidades_models import ArquivoAuditoria
from app.modules.seguranca.models import Auditoria, AuditoriaAlteracao

ANTIGO = datetime.now() - timedelta(days=31 * 80)  # além dos 72 meses


def _preparar(monkeypatch, pasta):
    monkeypatch.setattr(settings, "auditoria_arquivo_dir", str(pasta))
    monkeypatch.setattr(settings, "auditoria_retencao_meses", 24)
    monkeypatch.setattr(settings, "auditoria_alteracoes_retencao_meses", 72)
    with SessionLocal() as db:
        # começa limpo: só as alterações deste teste (a carga de demonstração geraria milhares para selar)
        db.execute(delete(AuditoriaAlteracao))
        for i in range(30):
            db.add(AuditoriaAlteracao(data_hora=ANTIGO + timedelta(minutes=i), usuario_id=1, tabela="parceiros",
                                      registro_id=str(i % 5), operacao="UPDATE", campo="nome",
                                      valor_anterior=f"antes {i}", valor_novo=f"depois {i}"))
        db.add(AuditoriaAlteracao(data_hora=datetime.now(), usuario_id=1, tabela="parceiros", registro_id="9",
                                  operacao="UPDATE", campo="nome", valor_anterior="a", valor_novo="b"))
        for i in range(7):
            db.add(Auditoria(data_hora=ANTIGO, usuario_id=1, metodo="POST", rota=f"/api/antiga/{i}", status=200))
        db.commit()


def test_so_arquiva_o_que_ja_foi_selado_e_a_cadeia_segue_integra(client, monkeypatch, tmp_path):
    _preparar(monkeypatch, tmp_path)
    with SessionLocal() as db:
        # nada selado ainda: as alterações antigas ficam; as requisições antigas saem
        r = retencao.arquivar(db)
        db.commit()
        assert r["auditoria_alteracoes"] == 0 and r["auditoria"] >= 7
        assert not db.scalar(select(func.count()).select_from(Auditoria).where(Auditoria.data_hora < ANTIGO
                                                                              + timedelta(days=1)))
        governanca.selar(db, limite=10000)
        db.commit()
        assert retencao.pendentes(db)["auditoria_alteracoes"] == 30
        monkeypatch.setattr(retencao, "LOTE_EXCLUSAO", 7)  # exclusão em vários lotes
        r = retencao.arquivar(db)
        db.commit()
        assert r["auditoria_alteracoes"] == 30
        # só a recente (o registro dos arquivos em seg_auditoria_arquivos também é auditado)
        assert db.scalar(select(func.count()).select_from(AuditoriaAlteracao).where(
            AuditoriaAlteracao.tabela == "parceiros")) == 1
        arq = db.scalar(select(ArquivoAuditoria).where(ArquivoAuditoria.tabela == "auditoria_alteracoes"))
        caminho = Path(arq.arquivo)
        assert caminho.suffix == ".gz" and hashlib.sha256(caminho.read_bytes()).hexdigest() == arq.sha256
        with gzip.open(caminho, "rt", encoding="utf-8") as f:
            linhas = [json.loads(x) for x in f]
        assert len(linhas) == 30 == arq.linhas and linhas[0]["valor_novo"] == "depois 0"
        v = governanca.verificar_cadeia(db)
        assert v["integro"], v["divergencias"]
        assert v["eventos_origem_arquivada"] >= 1
        # arquivo adulterado: a verificação acusa a origem arquivada (e não "excluída")
        with gzip.open(caminho, "wt", encoding="utf-8") as f:
            for d in linhas:
                d["valor_novo"] = "adulterado"
                f.write(json.dumps(d) + "\n")
        v = governanca.verificar_cadeia(db)
        assert not v["integro"]
        assert all("arquivado" in d["problema"] for d in v["divergencias"])


def test_rotina_e_tela_da_retencao(client, monkeypatch, tmp_path):
    _preparar(monkeypatch, tmp_path)
    s = client.get("/api/seguranca/auditoria-retencao").json()
    assert s["politica"]["auditoria_alteracoes"] == 72 and s["pendentes"]["auditoria"] >= 7
    r = agendador.executar("auditoria_retencao")
    assert r["sucesso"] and "requisição(ões)" in r["resultado"], r
    s = client.get("/api/seguranca/auditoria-retencao").json()
    assert s["pendentes"]["auditoria"] == 0 and any(a["tabela"] == "auditoria" for a in s["arquivos"])
    assert client.post("/api/seguranca/auditoria-retencao/executar").status_code == 200


def test_corte_em_meses():
    assert retencao._menos_meses(datetime(2026, 3, 15, 10), 72) == datetime(2020, 3, 1)
    assert retencao._menos_meses(datetime(2026, 1, 31), 1) == datetime(2025, 12, 1)
