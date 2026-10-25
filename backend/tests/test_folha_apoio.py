"""Apoio dos testes do RH (lane B): usuários com perfil, documentos válidos e marcações importadas."""
from datetime import date, datetime, timedelta

from app.common import feriados_nacionais
from app.database import SessionLocal

HOJE = date.today()
COMP = (HOJE.replace(day=1) - timedelta(days=1)).replace(day=1)  # competência anterior, já encerrada


def cpf(base: int) -> str:
    n = [int(x) for x in f"{base:09d}"]
    for _ in range(2):
        s = sum(v * p for v, p in zip(n, range(len(n) + 1, 1, -1)))
        d = 11 - s % 11
        n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


def pis(base: int) -> str:
    n = [int(x) for x in f"{base:010d}"]
    s = sum(v * p for v, p in zip(n, (3, 2, 9, 8, 7, 6, 5, 4, 3, 2)))
    d = 11 - s % 11
    return "".join(map(str, n)) + str(0 if d >= 10 else d)


def funcionario(client, matricula: str) -> dict:
    return next(f for f in client.get("/api/folha/funcionarios?situacao=").json() if f["matricula"] == matricula)


def usuario(client, codigo: str, permissoes: dict[str, list[str]]):
    """Cria perfil RH + usuário com acesso à coligada e devolve (usuario, cabeçalhos autenticados)."""
    coligada = client.get("/api/auth/me").json()["coligada"]["id"]
    p = client.post("/api/perfis", json={"sistema": "RH", "codigo": codigo, "nome": codigo, "permissoes": [
        {"recurso": r, "acoes": a} for r, a in permissoes.items()]})
    assert p.status_code == 201, p.text
    email = f"{codigo.lower()}@teste.local"
    u = client.post("/api/usuarios", json={"nome": codigo.title(), "email": email, "senha": "Teste@5678",
                                            "trocar_senha": False})
    assert u.status_code == 201, u.text
    r = client.put(f"/api/usuarios/{u.json()['id']}/acessos", json={"acessos": [
        {"coligada_id": coligada, "sistema": "RH", "perfil_id": p.json()["id"]}], "filiais": []})
    assert r.status_code == 200, r.text
    token = client.post("/api/auth/login", data={"username": email, "password": "Teste@5678"})
    assert token.status_code == 200, token.text
    return u.json(), {"Authorization": f"Bearer {token.json()['access_token']}"}


def marcar(funcionario_id: int, filial_id: int, *horarios: datetime) -> None:
    from app.modules.importacao.extra_models import MarcacaoPonto
    with SessionLocal() as db:
        for h in horarios:
            db.add(MarcacaoPonto(filial_id=filial_id, funcionario_id=funcionario_id, data_hora=h, origem="AFD",
                                 rep="00004000000000001"))
        db.commit()


def dias_uteis(ano: int, mes: int) -> list[date]:
    d, dias = date(ano, mes, 1), []
    while d.month == mes:
        if d.weekday() < 5 and d not in feriados_nacionais(ano):
            dias.append(d)
        d += timedelta(days=1)
    return dias


def em(d: date, hhmm: str) -> datetime:
    h, m = map(int, hhmm.split(":"))
    return datetime(d.year, d.month, d.day, h, m)


def escala_comercial(client, codigo="COM40", banco=False) -> dict:
    dias = [{"dia_semana": d, "entrada": "08:00", "saida": "17:00", "intervalo_minutos": 60} for d in range(5)]
    r = client.post("/api/folha/escalas", json={
        "codigo": codigo, "descricao": "Comercial 40h", "tipo_jornada": "SEMANAL", "carga_semanal": 40,
        "turno_inicio": "08:00", "turno_fim": "17:00", "intervalo_minutos": 60, "banco_horas": banco,
        "banco_validade_meses": 6, "dias": dias})
    assert r.status_code == 201, r.text
    return r.json()
