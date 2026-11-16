"""claude-2 — V10 pacote E2: rotinas novas do pacote (arquivo próprio; o dicionário ROTINAS só referencia)."""
from sqlalchemy.orm import Session


def tarefas_fechamento_atrasadas(db: Session) -> str:
    from app.modules.contabil import tarefas_fechamento
    return f"tarefas de fechamento atrasadas avisadas: {tarefas_fechamento.avisar_atrasos(db)}"


def nfe_retentativas(db: Session) -> str:
    """Só marca quais rejeições transitórias podem ser reenviadas (backoff/limite); não transmite nada."""
    from app.modules.fiscal.rejeicoes_causa import avaliar_retentativas
    r = avaliar_retentativas(db)
    return f"retentativas de NF-e: {r['novas']} nova(s), {r['prontas']} pronta(s), {r['esgotadas']} esgotada(s)"


def dfe_distribuicao(db: Session) -> str:
    """Consulta a distribuição DF-e por filial respeitando o intervalo mínimo; escrituração segue manual."""
    from app.modules.fiscal import dfe_rotina
    r = dfe_rotina.rodar(db)
    return (f"DF-e: {r['consultadas']} filial(is) consultada(s), {r['puladas_intervalo']} no intervalo, "
            f"{r['sem_certificado']} sem certificado, {r['documentos']} documento(s), {r['erros']} erro(s)")
