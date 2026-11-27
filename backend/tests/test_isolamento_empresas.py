"""Isolamento por empresa (decisão do usuário em 27/11/2026; `app/isolamento.py`).

1. No banco: para TODA tabela com empresa ou filial, a sessão de quem só acessa a empresa vizinha não devolve nenhuma
   linha da empresa de demonstração — nem na lista, nem por id (`db.get`).
2. Na API: quem só acessa a empresa vizinha consulta todas as rotas GET sem parâmetro de caminho; nenhuma resposta pode
   trazer registro marcado com a empresa ou as filiais da demonstração. Registros "do grupo" (empresa vazia) são
   permitidos de propósito (`app/grupo.py`).
"""
import json

from fastapi.routing import APIRoute
from sqlalchemy import select

from app import isolamento
from app.database import Base, SessionLocal
from app.main import app
from app.modules.core.models import Filial
from pentest_v10_profundo import _vizinho


def _filiais(coligada_id: int) -> set[int]:
    with SessionLocal() as db:
        return set(db.scalars(select(Filial.id).where(Filial.coligada_id == coligada_id)))


def _tabelas_isoladas():
    for mapper in Base.registry.mappers:
        cls = mapper.class_
        t = getattr(cls, "__table__", None)
        if t is None or t.name in isolamento.ISENTAS:
            continue
        if "coligada_id" in t.c or "filial_id" in t.c:
            yield cls, t


def test_nenhuma_tabela_devolve_linha_de_empresa_fora_do_acesso(client):
    demo, h = _vizinho(client)
    vizinha = int(h["X-Coligada-Id"])
    filiais_demo, filiais_viz = _filiais(demo), _filiais(vizinha)
    vazamentos, verificadas, com_dados_demo = [], 0, 0
    for cls, t in _tabelas_isoladas():
        coluna, alvo = (cls.coligada_id, {demo}) if "coligada_id" in t.c else (cls.filial_id, filiais_demo)
        with SessionLocal() as livre:  # sem isolamento: as linhas da demonstração que existem
            ids_demo = list(livre.scalars(select(cls.id).where(coluna.in_(alvo)).limit(3))) if hasattr(cls, "id") else []
        with SessionLocal() as db:
            isolamento.ativar(db, {vizinha}, filiais_viz)
            linhas = db.scalars(select(cls).where(coluna.in_(alvo)).limit(3)).all()
            por_id = [i for i in ids_demo if db.get(cls, i) is not None]
        verificadas += 1
        com_dados_demo += bool(ids_demo)
        if linhas or por_id:
            vazamentos.append(f"{t.name}: lista={len(linhas)} por_id={por_id}")
    assert verificadas > 300 and com_dados_demo >= 10, (verificadas, com_dados_demo)
    assert not vazamentos, "Tabelas que devolvem linha de empresa fora do acesso:\n" + "\n".join(vazamentos)


def _rotas_get_sem_parametro():
    from fastapi.routing import _IncludedRouter

    def efetivas(rotas):
        for r in rotas:
            if isinstance(r, _IncludedRouter):
                for c in r.effective_candidates():
                    if isinstance(c, _IncludedRouter):
                        yield from efetivas([c])
                    elif getattr(c, "dependant", None) is not None:
                        yield c
            elif isinstance(r, APIRoute):
                yield r
    for r in efetivas(app.routes):
        if "GET" in r.methods and "{" not in r.path and all(not q.field_info.is_required() for q in r.dependant.query_params):
            yield r.path


def _marcados(dado, demo: int, filiais_demo: set[int], caminho="$"):
    """Registros com coligada_id da demonstração ou filial_id de filial dela, em qualquer nível do JSON."""
    achados = []
    if isinstance(dado, dict):
        if dado.get("coligada_id") == demo or dado.get("filial_id") in filiais_demo:
            achados.append(caminho)
        for k, v in dado.items():
            achados += _marcados(v, demo, filiais_demo, f"{caminho}.{k}")
    elif isinstance(dado, list):
        for i, v in enumerate(dado[:200]):
            achados += _marcados(v, demo, filiais_demo, f"{caminho}[{i}]")
    return achados


def test_nenhuma_rota_de_consulta_mostra_registro_de_empresa_fora_do_acesso(client):
    demo, h = _vizinho(client)
    filiais_demo = _filiais(demo)
    vazamentos, consultadas = [], 0
    for caminho in sorted(set(_rotas_get_sem_parametro())):
        if caminho in ("/api/auth/me",):  # mostra as empresas do próprio usuário
            continue
        try:
            r = client.get(caminho, headers=h)
        except Exception:  # noqa: BLE001 — rota que quebra é assunto de test_auditoria_rotas
            continue
        if r.status_code != 200 or "json" not in r.headers.get("content-type", ""):
            continue
        consultadas += 1
        achados = _marcados(r.json(), demo, filiais_demo)
        if achados:
            vazamentos.append(f"{caminho}: {achados[:3]} {json.dumps(r.json(), default=str)[:160]}")
    assert consultadas > 300, consultadas
    assert not vazamentos, "Rotas que mostram registro de empresa fora do acesso:\n" + "\n".join(vazamentos)
