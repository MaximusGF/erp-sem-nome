"""Lista coligadas e filiais (id, CNPJ, nome, UF, cidade, criação) para escolher onde carregar dados de teste."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent) if "__file__" in globals() else "/app")
from app.database import SessionLocal  # noqa: E402
from app.modules.core.models import Coligada, Filial  # noqa: E402

with SessionLocal() as db:
    for c in db.query(Coligada).order_by(Coligada.id):
        print("COLIGADA", c.id, c.cnpj, c.razao_social, c.criado_em)
    for f in db.query(Filial).order_by(Filial.id):
        print("FILIAL", f.id, "coligada", f.coligada_id, f.codigo, f.cnpj, f.razao_social, f.uf, f.cidade, f.criado_em)
