import os

# TEST_DATABASE_URL permite rodar a suíte contra PostgreSQL (padrão: SQLite em memória)
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite://")
os.environ["SEED_DEMO"] = "true"
os.environ["AGENDADOR_ATIVO"] = "false"  # os testes chamam as rotinas diretamente
os.environ["ADMIN_PASSWORD"] = "Teste@1234"
os.environ.setdefault("ENCRYPTION_KEY", "chave-de-teste-para-certificados")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def client():
    from app.modules.integracoes.plataforma import zerar_cotas
    Base.metadata.drop_all(engine)
    zerar_cotas()  # a cota por credencial é contada em memória; ids de credencial se repetem entre testes
    with TestClient(app) as c:
        r = c.post("/api/auth/login", data={"username": "admin@erp.local", "password": "Teste@1234"})
        assert r.status_code == 200, r.text
        c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
        yield c
