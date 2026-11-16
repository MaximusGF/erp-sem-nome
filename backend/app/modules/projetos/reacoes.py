"""Reações de Projetos aos eventos (V10 pacote B)."""
from datetime import date, timedelta
from sqlalchemy import select
from app.modules.projetos import service as prj
from app.modules.projetos.models import Atividade, Projeto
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


def _vinculadas(db, tipo: str, doc_id: int | None):
    if not doc_id:
        return []
    return list(db.scalars(select(Atividade).where(
        Atividade.origem_tipo == tipo, Atividade.origem_id == doc_id,
        Atividade.status.in_(("PLANEJADA", "EM_EXECUCAO")))))


@reage("supplier_eta_changed", "projetos_deslocar_atividade_por_oc", "OC reprogramada desloca a atividade vinculada")
def oc_reprogramada(db, evento: dict) -> str | None:
    nova = (evento.get("data") or {}).get("nova")
    atividades = _vinculadas(db, "ORDEM_COMPRA", evento.get("aggregate_id"))
    if not atividades:
        raise IgnorarReacao("nenhuma atividade de projeto vinculada a esta OC")
    nova = date.fromisoformat(str(nova)[:10])
    movidas = 0
    for a in atividades:
        if a.fim_previsto is None or a.inicio_previsto is None or a.fim_previsto >= nova:
            continue  # idempotente: já está na data ou além
        dias = timedelta(days=(nova - a.fim_previsto).days)
        a.inicio_previsto += dias
        a.fim_previsto += dias
        a.previsao_estimada = True
        projeto = db.get(Projeto, a.projeto_id)
        motivo = f"OC {(evento.get('data') or {}).get('oc')} reprogramada para {nova:%d/%m/%Y}"
        prj.evento(db, projeto.id, "ATIVIDADE", a.id, "Previsão estimada", f"{a.codigo} +{dias.days} dia(s): {motivo}")
        prj.propagar_atraso(db, projeto, a, motivo, estimativa=True)
        movidas += 1
    return f"{movidas} atividade(s) deslocada(s)"


def _avisar_fato(db, tipo: str, doc_id, texto: str) -> str:
    atividades = _vinculadas(db, tipo, doc_id)
    if not atividades:
        raise IgnorarReacao("nenhuma atividade de projeto vinculada")
    from app.modules.workflow.notificacoes import notificar
    for a in atividades:
        projeto = db.get(Projeto, a.projeto_id)
        prj.evento(db, projeto.id, "ATIVIDADE", a.id, "Documento de origem", f"{a.codigo}: {texto}")
        notificar(db, projeto.gerente_id, "PROJETOS", f"{projeto.codigo}: {texto}",
                  f"Atividade {a.codigo} está vinculada. Confirme o avanço no cronograma.",
                  link="/projetos/cronograma", chave=f"prj-origem-{a.id}-{texto[:40]}")
    return f"{len(atividades)} atividade(s) avisada(s)"


@reage("service_work_completed", "projetos_os_concluida", "OS concluída avisa o gerente da atividade vinculada")
def os_concluida(db, evento: dict) -> str | None:
    return _avisar_fato(db, "ORDEM_SERVICO", evento.get("aggregate_id"), "ordem de serviço concluída")


@reage("technical_revision_released", "projetos_revisao_liberada", "Revisão técnica liberada avisa o gerente")
def revisao_liberada(db, evento: dict) -> str | None:
    return _avisar_fato(db, "AMBIENTE_ENGENHARIA", (evento.get("data") or {}).get("ambiente_id"),
                        "revisão técnica liberada")


@reage("technical_deliverable_accepted", "projetos_entrega_aceita", "Entrega técnica aceita avisa o gerente")
def entrega_aceita(db, evento: dict) -> str | None:
    return _avisar_fato(db, "AMBIENTE_ENGENHARIA", (evento.get("data") or {}).get("ambiente_id"),
                        "entrega técnica aceita pelo cliente")
