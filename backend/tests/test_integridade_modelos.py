"""Integridade do registro de modelos: nomes de classe únicos (relacionamentos por texto dependem disso)."""
from collections import Counter

from app.database import Base
import app.main  # noqa: F401  (carrega todos os módulos)

# repetições antigas que funcionam porque nenhum relacionamento as cita por texto; não crescer esta lista
CONHECIDOS = {"CustoAdicional", "RegraRetencao", "Atividade", "Marca", "Roteiro", "MedicaoContrato", "Reserva", "Cotacao",
              "Mudanca", "Medicao", "Garantia", "Separacao", "Apontamento", "Contrato"}


def test_nomes_de_classe_de_tabela_sao_unicos():
    nomes = Counter(m.class_.__name__ for m in Base.registry.mappers)
    novos = {n: q for n, q in nomes.items() if q > 1 and n not in CONHECIDOS}
    assert not novos, f"Classes de tabela com o mesmo nome em módulos diferentes: {novos}"
