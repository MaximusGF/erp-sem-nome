"""V10 pacote E — rotinas prontas no agendador com guarda diária (AUT-053, AUT-046, AUT-085 e afins)."""
from datetime import date
from decimal import Decimal

from app import agendador
from app.database import SessionLocal

HOJE = date.today()


def _conta(client, codigo):
    return next(c["id"] for c in client.get("/api/contabil/contas").json() if c["codigo"] == codigo)


def test_rotinas_registradas_e_guarda_diaria(client):
    for nome in ("riscos_compromissos", "reposicao_estoque", "vencimentos_contratos", "provisoes_mensais",
                 "conciliacao_automatica"):
        assert nome in agendador.ROTINAS and len(nome) <= 40
    r1 = agendador.executar("vencimentos_contratos")
    assert r1["sucesso"], r1
    assert agendador.executar("vencimentos_contratos")["resultado"] == "já executada hoje"
    assert agendador.executar("riscos_compromissos")["sucesso"]
    assert agendador.executar("reposicao_estoque")["sucesso"]


def test_provisao_do_mes_vira_um_lote_aberto_sem_duplicar(client):
    despesa, ativo = _conta(client, "6.1.01"), _conta(client, "1.1.05.001")
    comp = f"{HOJE:%Y-%m}"
    assert client.post("/api/contabil/competencia", json={
        "tipo": "PROVISAO", "descricao": "Férias", "conta_debito_id": despesa, "conta_credito_id": ativo,
        "valor_total": 1200, "parcelas": 12, "competencia_inicial": comp}).status_code == 201
    r = agendador.executar("provisoes_mensais")
    assert r["sucesso"] and "1 lote" in r["resultado"], r
    lotes = client.get("/api/contabil/lotes").json()
    abertos = [lt for lt in lotes if lt["estado"] == "ABERTO" and "Provisões" in lt["descricao"]]
    assert len(abertos) == 1
    assert "0 lote" in agendador.executar("provisoes_mensais")["resultado"]  # segunda execução não duplica
    # o razão ainda não recebeu nada; conferir -> efetivar segue valendo
    lote_id = abertos[0]["id"]
    assert client.post(f"/api/contabil/lotes/{lote_id}/efetivar").status_code == 422
    assert client.post(f"/api/contabil/lotes/{lote_id}/conferir").json()["conferido"] is True
    assert client.post(f"/api/contabil/lotes/{lote_id}/efetivar").json()["estado"] == "EFETIVADO"


def test_conciliacao_automatica_so_candidato_unico(client):
    from app.modules.bancario.models import ExtratoImportado, LinhaExtrato
    from app.modules.financeiro.models import ContaBancaria, MovimentoBancario
    with SessionLocal() as db:
        conta = db.query(ContaBancaria).filter_by(ativa=True).first()
        ex = ExtratoImportado(conta_bancaria_id=conta.id, nome_arquivo="x.ofx", hash_arquivo="h-e-1")
        db.add(ex)
        db.flush()

        def mov(valor):
            db.add(MovimentoBancario(conta_bancaria_id=conta.id, data=HOJE, tipo="CREDITO",
                                     valor=Decimal(valor), historico="m"))

        def lin(fitid, valor):
            ln = LinhaExtrato(extrato_id=ex.id, conta_bancaria_id=conta.id, fitid=fitid, data=HOJE,
                              valor=Decimal(valor), descricao="l")
            db.add(ln)
            return ln
        mov("111.11")                 # candidato único
        mov("222.22"); mov("222.22")  # dois candidatos: ambíguo
        a, b = lin("a", "111.11"), lin("b", "222.22")
        db.commit()
        r = agendador.executar("conciliacao_automatica")
        assert r["sucesso"], r
        db.refresh(a); db.refresh(b)
        assert a.estado == "CONCILIADA" and b.estado == "PENDENTE"
