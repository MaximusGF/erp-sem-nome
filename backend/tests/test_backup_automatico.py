"""Backup automático: plano diário padrão, cifragem + SHA-256, retenção, pg_dump simulado e teste de restauração
num banco temporário (PostgreSQL simulado com subprocess e SQL mockados)."""
import hashlib
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import select

from app import agendador
from app.config import settings
from app.database import SessionLocal
from app.modules.administracao import service as adm
from app.modules.administracao.models import ExecucaoBackup, PlanoBackup


def _ligar(monkeypatch, pasta: Path):
    monkeypatch.setattr(settings, "backup_automatico", True)
    monkeypatch.setattr(settings, "backup_dir", str(pasta))
    monkeypatch.setattr(settings, "backup_retencao_dias", 14)
    monkeypatch.setattr(settings, "backup_hora", None)
    monkeypatch.setattr(settings, "backup_teste_restauracao_dias", 7)


def test_rotina_cria_plano_diario_faz_backup_cifrado_e_testa_restauracao(client, monkeypatch, tmp_path):
    _ligar(monkeypatch, tmp_path)
    r = agendador.executar("administracao_operacao")
    assert r["sucesso"] and "1 backup(s) executado(s)" in r["resultado"], r
    with SessionLocal() as db:
        plano = db.scalar(select(PlanoBackup).where(PlanoBackup.nome == adm.NOME_PLANO_PADRAO))
        assert plano.frequencia == "DIARIO" and plano.criptografia and plano.retencao == 14
        assert plano.local_backup == str(tmp_path)
        ex = db.scalar(select(ExecucaoBackup).where(ExecucaoBackup.plano_id == plano.id))
        arquivo = Path(ex.arquivo)
        assert ex.status == "SUCESSO" and arquivo.suffix == ".enc" and arquivo.exists()
        assert hashlib.sha256(arquivo.read_bytes()).hexdigest() == ex.sha256
        assert b"SQLite format" not in arquivo.read_bytes()[:100]  # cifrado
        assert plano.restauracoes and plano.restauracoes[0].resultado == "OK"
        assert "usuário(s) restaurado(s)" in plano.restauracoes[0].detalhe
    # na rodada seguinte o backup do dia já existe: nada a fazer, e o plano não é duplicado
    r = agendador.executar("administracao_operacao")
    assert "0 backup(s) executado(s)" in r["resultado"]
    assert len(client.get("/api/administracao/backups").json()) == 1


def test_plano_padrao_respeita_inativacao(client, monkeypatch, tmp_path):
    _ligar(monkeypatch, tmp_path)
    agendador.executar("administracao_operacao")
    p = client.get("/api/administracao/backups").json()[0]
    dados = {k: p[k] for k in ("nome", "ambiente", "frequencia", "criptografia", "local_backup", "retencao",
                               "rpo_horas", "rto_horas", "responsavel_tecnico")}
    assert client.put(f"/api/administracao/backups/{p['id']}", json={**dados, "ativo": False,
                                                                     "hora_inicio": 3}).status_code == 200
    agendador.executar("administracao_operacao")
    planos = client.get("/api/administracao/backups").json()
    assert len(planos) == 1 and planos[0]["ativo"] is False and planos[0]["hora_inicio"] == 3


def test_retencao_expurga_arquivos_antigos_e_mantem_o_ultimo(client, tmp_path):
    with SessionLocal() as db:
        plano = PlanoBackup(nome="Retenção", fonte_dados="x", frequencia="DIARIO", criptografia=False,
                            local_backup=str(tmp_path), retencao=7)
        db.add(plano)
        db.flush()
        arquivos = []
        for dias in (30, 20, 10, 1):
            f = tmp_path / f"b{dias}.dump"
            f.write_bytes(b"x")
            arquivos.append(f)
            db.add(ExecucaoBackup(plano_id=plano.id, inicio=datetime.now() - timedelta(days=dias), status="SUCESSO",
                                  arquivo=str(f), sha256="0" * 64))
        db.flush()
        assert adm.expurgar(db, plano) == 3
        db.commit()
        assert [f.exists() for f in arquivos] == [False, False, False, True]
        situacoes = sorted(e.status for e in db.scalars(select(ExecucaoBackup).where(
            ExecucaoBackup.plano_id == plano.id)))
        assert situacoes == ["EXPURGADO", "EXPURGADO", "EXPURGADO", "SUCESSO"]


def test_vencimento_pela_hora_de_inicio():
    plano = PlanoBackup(frequencia="DIARIO", hora_inicio=2)
    hoje_1h = datetime(2026, 10, 29, 1, 0)
    hoje_3h = datetime(2026, 10, 29, 3, 0)
    ontem = datetime(2026, 10, 28, 2, 5)
    assert not adm.plano_vencido(plano, ontem, ontem, hoje_1h)  # antes das 2h: ainda vale o de ontem
    assert adm.plano_vencido(plano, ontem, ontem, hoje_3h)
    assert not adm.plano_vencido(plano, datetime(2026, 10, 29, 2, 1), datetime(2026, 10, 29, 2, 1), hoje_3h)
    # falha recente: espera uma hora antes de tentar de novo
    assert not adm.plano_vencido(plano, ontem, datetime(2026, 10, 29, 2, 30), hoje_3h)
    assert adm.plano_vencido(plano, ontem, datetime(2026, 10, 29, 1, 30), hoje_3h)
    assert adm.plano_vencido(PlanoBackup(frequencia="HORARIO", hora_inicio=None), hoje_1h, hoje_1h, hoje_3h)


class _Resultado:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode, self.stdout, self.stderr = returncode, stdout, stderr


def _simular_postgres(monkeypatch):
    chamadas, sql = [], []

    def run(comando, env=None, **_):
        chamadas.append((comando, env))
        if comando[0] == "pg_dump":
            Path(comando[comando.index("-f") + 1]).write_bytes(b"PGDMP-conteudo-do-dump")
            return _Resultado()
        if "--list" in comando:
            return _Resultado(stdout="; catálogo\n1; tabela usuarios\n2; tabela titulos\n")
        return _Resultado()  # pg_restore no banco temporário

    monkeypatch.setattr(adm, "_dialeto", lambda: "postgresql")
    monkeypatch.setattr(adm.shutil, "which", lambda nome: f"/usr/bin/{nome}")
    monkeypatch.setattr(adm.subprocess, "run", run)
    monkeypatch.setattr(adm, "_sql_admin", lambda comando: sql.append(comando))
    monkeypatch.setattr(adm, "_contar_objetos_pg", lambda banco: {"tabelas": 320, "indices": 900, "sequencias": 300,
                                                                    "visoes": 2, "usuarios": 3})
    return chamadas, sql


def test_pg_dump_cifrado_e_restauracao_em_banco_temporario(client, monkeypatch, tmp_path):
    chamadas, sql = _simular_postgres(monkeypatch)
    with SessionLocal() as db:
        plano = PlanoBackup(nome="PG", fonte_dados="pg", frequencia="DIARIO", criptografia=True,
                            local_backup=str(tmp_path), retencao=7)
        db.add(plano)
        db.flush()
        ex = adm.executar_backup(db, plano, "AGENDA")
        assert ex.status == "SUCESSO", ex.mensagem
        comando, env = chamadas[0]
        assert comando[:2] == ["pg_dump", "-Fc"] and "PGPASSWORD" in env
        assert "***" in ex.comando and ex.arquivo.endswith(".dump.enc")
        assert Path(ex.arquivo).read_bytes() != b"PGDMP-conteudo-do-dump"
        r = adm.testar_restauracao(db, plano, ex, True, None)
        assert r.resultado == "OK", r.detalhe
        assert "320 tabela(s)" in r.detalhe and "3 usuário(s)" in r.detalhe and "excluído" in r.detalhe
        assert sql[0].startswith('CREATE DATABASE "erp_teste_restauracao_') and sql[-1].startswith("DROP DATABASE")
        restore = [c for c, _ in chamadas if c[0] == "pg_restore" and "-d" in c][0]
        assert "--no-owner" in restore and restore[restore.index("-d") + 1] in sql[0]
        assert not list(tmp_path.glob("*.restore"))  # o decifrado temporário foi apagado


def test_falha_do_pg_restore_exclui_o_banco_temporario(client, monkeypatch, tmp_path):
    chamadas, sql = _simular_postgres(monkeypatch)
    original = adm.subprocess.run

    def run(comando, env=None, **k):
        if comando[0] == "pg_restore" and "-d" in comando:
            return _Resultado(1, stderr="pg_restore: error: could not execute query")
        return original(comando, env=env, **k)

    monkeypatch.setattr(adm.subprocess, "run", run)
    with SessionLocal() as db:
        plano = PlanoBackup(nome="PG2", fonte_dados="pg", criptografia=False, local_backup=str(tmp_path), retencao=7)
        db.add(plano)
        db.flush()
        ex = adm.executar_backup(db, plano)
        r = adm.testar_restauracao(db, plano, ex, True, None)
        assert r.resultado == "FALHA" and "pg_restore no banco temporário falhou" in r.detalhe
        assert sql[-1].startswith("DROP DATABASE IF EXISTS")


def test_pg_dump_com_erro_fica_registrado(client, monkeypatch, tmp_path):
    _simular_postgres(monkeypatch)
    monkeypatch.setattr(adm.subprocess, "run", lambda *a, **k: _Resultado(1, stderr="senha inválida para erp"))
    with SessionLocal() as db:
        plano = PlanoBackup(nome="PG3", fonte_dados="pg", criptografia=False, local_backup=str(tmp_path), retencao=7)
        db.add(plano)
        db.flush()
        ex = adm.executar_backup(db, plano)
        assert ex.status == "FALHA" and "senha inválida" in ex.mensagem
