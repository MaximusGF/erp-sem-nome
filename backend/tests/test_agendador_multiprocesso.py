"""Vários processos na API: liderança do agendador por advisory lock (simulado) e habilitação/cron por rotina."""
import asyncio
from datetime import datetime, timedelta

from app import agendador
from app.config import settings
from app.database import SessionLocal, opcoes_engine
from app.modules.administracao.models import TarefaAgendada
from app.modules.workflow.models import ExecucaoRotina


class _Conexao:
    """Conexão falsa do PostgreSQL: o lock é de quem pegar primeiro e solta ao fechar."""

    def __init__(self, servidor: dict, ident: int):
        self.servidor, self.ident, self.fechada, self.quebrada = servidor, ident, False, False

    def execute(self, sql, params=None):
        if self.quebrada:
            raise RuntimeError("conexão perdida")
        texto = str(sql)
        if "pg_try_advisory_lock" in texto:
            assert params == {"k": agendador.CHAVE_LIDERANCA}
            dono = self.servidor.get("dono")
            obtido = dono is None or dono is self
            if obtido:
                self.servidor["dono"] = self
            return _Escalar(obtido)
        return _Escalar(1)

    def commit(self):
        pass

    def close(self):
        self.fechada = True
        if self.servidor.get("dono") is self:
            self.servidor["dono"] = None


class _Escalar:
    def __init__(self, v):
        self.v = v

    def scalar(self):
        return self.v


def _processo(servidor):
    contador = iter(range(1000))
    return agendador.Lideranca("postgresql", lambda: _Conexao(servidor, next(contador)))


def test_so_um_processo_e_lider_e_outro_assume_quando_ele_cai():
    servidor: dict = {}
    a, b = _processo(servidor), _processo(servidor)
    assert a.garantir() is True and a.lider
    assert b.garantir() is False and not b.lider
    assert a.garantir() is True  # continua líder (confere a conexão)
    a._conexao.quebrada = True  # o processo líder perdeu a conexão (caiu): o lock é solto
    a._conexao.close()
    assert b.garantir() is True and b.lider
    assert a.garantir() is False
    b.liberar()
    assert servidor["dono"] is None and a.garantir() is True


def test_sqlite_e_sempre_lider():
    assert agendador.Lideranca("sqlite").garantir() is True


def test_laco_nao_roda_rotinas_sem_lideranca(monkeypatch):
    rodadas = []
    monkeypatch.setattr(settings, "agendador_intervalo", 0)
    monkeypatch.setattr(agendador, "_rodada", lambda: ["expirar_pix"])
    monkeypatch.setattr(agendador, "executar", lambda nome: rodadas.append(nome))

    class _Seguidor:
        chamadas = 0
        liberou = False

        def garantir(self):
            self.chamadas += 1
            if self.chamadas >= 3:
                raise asyncio.CancelledError
            return False

        def liberar(self):
            self.liberou = True

    seguidor = _Seguidor()
    try:
        asyncio.run(agendador.laco(seguidor))
    except asyncio.CancelledError:
        pass
    assert rodadas == [] and seguidor.liberou


def test_rotina_desabilitada_ou_fora_do_cron_nao_roda(client):
    agora = datetime(2026, 10, 29, 10, 3)
    with SessionLocal() as db:
        db.add_all([TarefaAgendada(nome_job="expirar_pix", habilitado=False),
                    TarefaAgendada(nome_job="regua_cobranca", cron="0 6 * * *", timezone=settings.tz),
                    TarefaAgendada(nome_job="sla_chamados", cron="*/5 * * * *", timezone=settings.tz)])
        db.add(ExecucaoRotina(rotina="regua_cobranca", inicio=datetime(2026, 10, 29, 6, 0), fim=datetime(
            2026, 10, 29, 6, 1), sucesso=True, origem="AGENDA"))
        db.add(ExecucaoRotina(rotina="sla_chamados", inicio=datetime(2026, 10, 29, 9, 58), fim=datetime(
            2026, 10, 29, 9, 59), sucesso=True, origem="AGENDA"))
        db.commit()
        devidas = agendador.rotinas_devidas(db, agora)
        assert "expirar_pix" not in devidas  # desabilitada
        assert "regua_cobranca" not in devidas  # já rodou às 6h; a próxima é amanhã
        assert "sla_chamados" in devidas  # a cada 5 minutos: 10:00 já passou
        assert "entregar_outbox" in devidas  # sem configuração: toda rodada
        amanha = agendador.rotinas_devidas(db, agora + timedelta(days=1))
        assert "regua_cobranca" in amanha


def test_pool_configurado_pelas_variaveis(monkeypatch):
    monkeypatch.setattr(settings, "db_pool_size", 7)
    monkeypatch.setattr(settings, "db_max_overflow", 3)
    k = opcoes_engine("postgresql+psycopg://erp:x@db/erp")
    assert k["pool_size"] == 7 and k["max_overflow"] == 3 and k["pool_pre_ping"] is True
    assert "pool_size" not in opcoes_engine("sqlite://")
