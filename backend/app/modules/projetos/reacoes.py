"""Reações do módulo Projetos aos eventos do outbox (V10 AUT-035).

Atividade com documento de origem (``origem_tipo``/``origem_id``) acompanha a vida real do documento:
- ``supplier_eta_changed`` (OC reprogramada): a previsão da atividade vinculada desliza, em modo estimativa, e a
  propagação às sucessoras avisa o gerente uma vez;
- ``service_work_completed`` / ``service_accepted`` (OS), ``technical_revision_released`` e
  ``technical_deliverable_accepted`` (engenharia): registram o fato na trilha do projeto e avisam o gerente para
  confirmar a atividade (o avanço real continua sendo um ato humano).
"""
from datetime import date, timedelta

from sqlalchemy import select

from app.modules.integracoes.reacoes import IgnorarReacao, reage
from app.modules.projetos import service as prj
from app.modules.projetos.models import Atividade, Projeto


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
