"""V10 pacote D2 — desenvolvimento: sugestão de curso/trilha para lacuna (AUT-005, V10-PES-03), aviso de check-in
vencido (AUT-005) e vencimento de proficiência/certificado (V10-PES-03)."""
from datetime import date, datetime, timedelta

from sqlalchemy import func, select

from app.database import SessionLocal
from app.modules.desenvolvimento import v10_d2
from app.modules.desenvolvimento.models import EscalaProficiencia, Proficiencia
from app.modules.workflow.models import Notificacao
from tests.test_desenvolvimento import _ok, _pactuado, cenario  # noqa: F401 — fixture
from tests.test_rh_dominio14 import _curso

D = "/api/desenvolvimento"
HOJE = date.today()


def _perfil_do_cargo(client, cn):
    cargo_id = next(f for f in client.get("/api/folha/funcionarios").json() if f["id"] == cn["carlos"]["id"])["cargo_id"]
    _ok(client.put(f"{D}/cargos/{cargo_id}/competencias", json={"itens": [
        {"competencia_id": cn["comp"]["id"], "nivel_esperado": 3}]}))


def test_aut005_lacuna_sugere_curso_e_trilha_da_mesma_competencia_e_pdi_nasce_em_rascunho(client, cenario):
    cn = cenario
    _perfil_do_cargo(client, cn)
    curso = _curso(client, "ORC-C", competencia_id=cn["comp"]["id"])
    outro = _curso(client, "OUT-C")  # sem competência: não aparece
    trilha = _ok(client.post(f"{D}/trilhas", json={
        "codigo": "TORC", "nome": "Trilha de orçamento", "competencia_id": cn["comp"]["id"],
        "vigencia_inicio": str(HOJE), "etapas": [{"ordem": 1, "curso_id": curso["id"]}]}), 201)
    _ok(client.post(f"{D}/trilhas/{trilha['id']}/publicar", json={"versao": trilha["versao"]}))
    s = _ok(client.get(f"{D}/pdi-sugestoes", params={"competencia_id": cn["comp"]["id"], "nivel": 3}))
    assert [c["codigo"] for c in s["cursos"]] == ["ORC-C"] and [t["codigo"] for t in s["trilhas"]] == ["TORC"]
    assert all(c["id"] != outro["id"] for c in s["cursos"])
    lac = next(x for x in _ok(client.get(f"{D}/lacunas-sugestoes")) if x["funcionario_id"] == cn["carlos"]["id"])
    assert lac["sugestoes"]["cursos"] and lac["pdi_pre_preenchido"]["nivel_alvo"] == 3
    corpo = {**lac["pdi_pre_preenchido"], "gestor_id": cn["gestor"][0]}
    corpo["acoes"] = [{**a, "responsavel_id": cn["gestor"][0]} for a in corpo["acoes"]]
    p = _ok(client.post(f"{D}/pdis", json=corpo), 201)
    assert p["status"] == "RASCUNHO"
    # com PDI aberto, a lacuna deixa de oferecer pré-preenchimento
    lac = next(x for x in _ok(client.get(f"{D}/lacunas-sugestoes")) if x["funcionario_id"] == cn["carlos"]["id"])
    assert lac["pdi_pre_preenchido"] is None and lac["pdi"]


def test_aut005_erros_competencia_inexistente_e_sem_permissao(client, cenario):
    assert client.get(f"{D}/pdi-sugestoes", params={"competencia_id": 99999}).status_code == 404
    assert client.get(f"{D}/lacunas-sugestoes", headers=cenario["gestor"][1]).status_code == 403


def test_aut005_checkin_vencido_avisa_o_gestor_uma_vez(client, cenario):
    cn = cenario
    p = _pactuado(client, cn)
    with SessionLocal() as db:
        assert v10_d2.avisar_checkins_vencidos(db, HOJE + timedelta(days=10)) == 0  # ainda dentro do prazo
        assert v10_d2.avisar_checkins_vencidos(db, HOJE + timedelta(days=45)) == 1
        assert v10_d2.avisar_checkins_vencidos(db, HOJE + timedelta(days=46)) == 0  # aviso não lido: não repete
        db.commit()
        assert db.scalar(select(func.count()).select_from(Notificacao).where(
            Notificacao.usuario_id == cn["gestor"][0], Notificacao.chave == f"pdi-checkin:{p['id']}")) == 1
    # com check-in registrado hoje, não há o que avisar
    _ok(client.post(f"{D}/pdis/{p['id']}/checkins", json={
        "data": str(HOJE), "participantes": "Gestor e colaborador", "feedback": "Evolução dentro do esperado",
        "proximos_passos": "Fechar a mentoria"}), 201)
    with SessionLocal() as db:
        assert v10_d2.avisar_checkins_vencidos(db, HOJE + timedelta(days=20)) == 0


def test_pes03_proficiencia_vencida_vira_vencida_e_a_vencer_avisa_o_colaborador(client, cenario):
    cn = cenario
    with SessionLocal() as db:
        esc = db.scalar(select(EscalaProficiencia.id))
        def prof(validade):
            p = Proficiencia(funcionario_id=cn["carlos"]["id"], competencia_id=cn["comp"]["id"], escala_id=esc,
                             nivel=3, origem="INICIAL", metodo="OBSERVACAO_PRATICA", avaliador_id=cn["gestor"][0],
                             evidencias="Teste", validada_em=datetime.now(), validade=validade, status="VALIDA")
            db.add(p)
            db.flush()
            return p
        vencida, a_vencer = prof(HOJE - timedelta(days=1)), None
        db.flush()
        r = v10_d2.vencimentos_de_competencia(db)
        assert r["vencidas"] == 1 and vencida.status == "VENCIDA"
        assert v10_d2.vencimentos_de_competencia(db)["vencidas"] == 0  # idempotente
        a_vencer = prof(HOJE + timedelta(days=10))
        r = v10_d2.vencimentos_de_competencia(db)
        assert r["vencidas"] == 0 and a_vencer.status == "VALIDA"
        db.commit()
        assert db.scalar(select(func.count()).select_from(Notificacao).where(
            Notificacao.chave == f"prof-vence:{a_vencer.id}")) == 1
        assert v10_d2.rotina_diaria(db).startswith("pessoas:")
