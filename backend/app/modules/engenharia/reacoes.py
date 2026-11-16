"""Reações da engenharia aos eventos (V10 pacote B)."""
from app.modules.integracoes.reacoes import IgnorarReacao, reage


@reage("project_case_opened", "eng_abrir_contrato_da_formalizacao")
def abrir_contrato(db, evento: dict) -> str | None:
    """Formalização liberada para produção abre o contrato da engenharia com os ambientes do dossiê (AUT-031)."""
    if evento.get("aggregate_type") != "sales_formalization":
        raise IgnorarReacao("evento do próprio caso de engenharia")
    from app.modules.engenharia import formalizacao_v10 as f10
    from app.modules.formalizacao.models import DossieProjeto, Formalizacao
    f = db.get(Formalizacao, evento["aggregate_id"])
    d = db.get(DossieProjeto, f.dossie_id) if f else None
    if f is None or d is None:
        raise IgnorarReacao("formalização ou dossiê inexistente")
    existente = f10.contrato_do_dossie(db, d.id, f.coligada_id)
    if existente is not None:
        return f"dossiê já tem o contrato {existente.numero_cadastro}"
    c = f10.criar_do_dossie(db, d, f)
    return f"contrato {c.numero_cadastro} com {len(c.ambientes)} ambiente(s)"
