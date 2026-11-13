"""Reações de Projetos aos eventos (V10 pacote B)."""
from app.modules.integracoes.reacoes import IgnorarReacao, reage


@reage("workorder.completed", "prj_registrar_op_concluida")
def op_concluida(db, evento: dict) -> str | None:
    """OP concluída que atende um projeto: registra no histórico do projeto e avisa o gerente (F22)."""
    d = evento.get("data") or {}
    if not d.get("projeto_id"):
        raise IgnorarReacao("OP sem projeto")
    from sqlalchemy import select
    from app.modules.projetos.models import EventoProjeto, Projeto
    from app.modules.projetos.service import evento as ev_prj
    prj = db.get(Projeto, int(d["projeto_id"]))
    if prj is None:
        raise IgnorarReacao("projeto inexistente")
    oid = int(evento["aggregate_id"])
    if db.scalar(select(EventoProjeto.id).where(EventoProjeto.projeto_id == prj.id, EventoProjeto.documento_tipo == "OP",
                                                EventoProjeto.documento_id == oid).limit(1)):
        return "já registrada"
    ev_prj(db, prj.id, "OP", oid, "OP concluída", f"OP {d.get('ordem')} concluída ({d.get('quantidade')} un.)")
    from app.modules.workflow.notificacoes import notificar
    notificar(db, prj.gerente_id, "PROJETOS", f"Projeto {prj.codigo}: OP {d.get('ordem')} concluída"[:150],
              f"A fábrica concluiu a OP {d.get('ordem')} ligada ao projeto.", link="/projetos",
              chave=f"op-concluida-{oid}")
    return f"projeto {prj.codigo}"
