"""Reações de Serviços aos eventos do outbox (V10 pacote C2)."""
from app.modules.integracoes.reacoes import IgnorarReacao, reage


@reage("technical_revision_released", "srv_tarefas_liberacao_tecnica")
def liberacao_tecnica(db, evento: dict) -> str | None:
    """Liberação técnica (F03): abre a tarefa de planejamento em Serviços e em Logística e avisa quem pode atuar."""
    from app.modules.engenharia.regras import usuarios_com
    from app.modules.servicos import v10_os
    from app.modules.workflow.notificacoes import notificar
    if not evento.get("company_id"):
        raise IgnorarReacao("evento sem empresa")
    criadas = v10_os.abrir_tarefas_liberacao(db, evento)
    if not criadas:
        return "tarefas já abertas"
    for t in criadas:
        recurso = "SRV_ORDENS" if t.setor == "SERVICOS" else "LOG_ENTREGAS"
        for u in usuarios_com(db, t.coligada_id, recurso, "alterar"):
            notificar(db, u.id, "LIBERACAO", f"Liberação técnica: {t.setor.lower()}", t.descricao[:300],
                      link="/servicos", chave=f"liberacao:{t.evento_id}:{t.setor}:{u.id}")
    return f"{len(criadas)} tarefa(s) de planejamento"
