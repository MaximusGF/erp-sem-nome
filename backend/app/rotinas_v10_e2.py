"""claude-2 — V10 pacote E2: rotinas novas do pacote (arquivo próprio; o dicionário ROTINAS só referencia)."""
from sqlalchemy.orm import Session


def tarefas_fechamento_atrasadas(db: Session) -> str:
    from app.modules.contabil import tarefas_fechamento
    return f"tarefas de fechamento atrasadas avisadas: {tarefas_fechamento.avisar_atrasos(db)}"
