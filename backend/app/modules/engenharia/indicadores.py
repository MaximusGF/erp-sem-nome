"""Sete painéis da engenharia, calculados sobre os registros oficiais do período e dos filtros informados."""
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import q
from app.modules.cadastros.models import Parceiro
from app.modules.core.models import Usuario
from app.modules.engenharia import contratos as ctr
from app.modules.engenharia.models import (
    AMB_APROVADO, AMB_PASSADO, CATEGORIAS_ALTERACAO, CATEGORIAS_REAGENDAMENTO, NAO_REALIZADO, PENDENTE, TIPOS_DESVIO,
    AlteracaoProjeto, ContratoEngenharia, Desvio, ExecucaoAmbiente, Projetista, Reagendamento, SolicitacaoVisita,
)

PERIODOS = {"30d": 30, "90d": 90, "12m": 365}


def periodo(chave: str | None, inicio: date | None, fim: date | None) -> tuple[datetime, datetime]:
    hoje = date.today()
    if inicio or fim:
        return datetime.combine(inicio or date(2000, 1, 1), time.min), datetime.combine(fim or hoje, time.max)
    if chave in PERIODOS:
        return datetime.combine(hoje - timedelta(days=PERIODOS[chave]), time.min), datetime.combine(hoje, time.max)
    return datetime(2000, 1, 1), datetime.combine(hoje, time.max)  # todo o histórico


def _nomes(db: Session, modelo, ids) -> dict:
    ids = {i for i in ids if i}
    return {x.id: x.nome for x in db.scalars(select(modelo).where(modelo.id.in_(ids)))} if ids else {}


def calcular(db: Session, coligada_id: int, de: datetime, ate: datetime, consultor_id: int | None = None,
             projetista_id: int | None = None, conferente_id: int | None = None, busca: str | None = None) -> dict:
    stmt = select(ContratoEngenharia).where(ContratoEngenharia.coligada_id == coligada_id)
    if consultor_id:
        stmt = stmt.where(ContratoEngenharia.consultor_id == consultor_id)
    if projetista_id:
        stmt = stmt.where(ContratoEngenharia.projetista_id == projetista_id)
    contratos = list(db.scalars(stmt))
    if busca:
        termo = busca.lower()
        clientes = _nomes(db, Parceiro, [c.cliente_id for c in contratos])
        contratos = [c for c in contratos if termo in (c.numero_cadastro or "").lower()
                     or termo in (c.numero_contrato or "").lower() or termo in clientes.get(c.cliente_id, "").lower()]
    ids = {c.id for c in contratos}
    no_periodo = [c for c in contratos if de <= c.criado_em <= ate]
    consultores = _nomes(db, Usuario, [c.consultor_id for c in contratos])
    projetistas = _nomes(db, Projetista, [c.projetista_id for c in contratos])

    # 1. contratos e documentos
    comp = {c.id: ctr.completude(db, c) for c in no_periodo}
    meses = Counter(c.criado_em.strftime("%Y-%m") for c in no_periodo)
    painel_contratos = {
        "total": len(no_periodo), "documentacao_completa": sum(1 for x in comp.values() if x["completo"]),
        "prontos_para_visita": sum(1 for x in comp.values() if x["pronto_medicao"]),
        "por_consultor": _ranking(Counter(consultores.get(c.consultor_id, "—") for c in no_periodo)),
        "evolucao_mensal": [{"mes": m, "contratos": n} for m, n in sorted(meses.items())],
        "incompletos": [{"id": c.id, "numero": c.numero_cadastro, "faltam": comp[c.id]["faltam"]}
                        for c in no_periodo if not comp[c.id]["completo"]][:50],
    }

    # 2. ambientes
    ambientes = [a for c in contratos for a in c.ambientes]
    impedimentos = Counter(linha for a in ambientes for linha in (a.impedimentos or "").splitlines() if linha)
    obra = {c.id: c.em_obra for c in contratos}
    painel_ambientes = {
        "total": len(ambientes), "aptos": sum(1 for a in ambientes if a.apto),
        "nao_aptos": sum(1 for a in ambientes if not a.apto),
        "por_situacao": _ranking(Counter(a.situacao for a in ambientes)),
        "em_obra": sum(1 for a in ambientes if obra[a.contrato_id]),
        "sem_obra": sum(1 for a in ambientes if not obra[a.contrato_id]),
        "impedimentos_mais_comuns": _ranking(impedimentos)[:10],
        "valor_total": q(sum((a.valor or Decimal(0)) for a in ambientes)),
        "valor_aprovado": q(sum((a.valor or Decimal(0)) for a in ambientes if a.situacao in (AMB_APROVADO, AMB_PASSADO))),
    }

    # 3. produtividade (execuções finalizadas no período)
    solicitacoes = {s.id: s for s in db.scalars(select(SolicitacaoVisita).where(SolicitacaoVisita.contrato_id.in_(ids)))} \
        if ids else {}
    execs = [e for e in db.scalars(select(ExecucaoAmbiente).where(
        ExecucaoAmbiente.solicitacao_id.in_(list(solicitacoes)), ExecucaoAmbiente.finalizado_em.is_not(None)))
             if de <= e.finalizado_em <= ate and (not conferente_id or e.conferente_id == conferente_id)] \
        if solicitacoes else []
    valor_amb = {a.id: a.valor or Decimal(0) for a in ambientes}
    conferentes = _nomes(db, Usuario, [e.conferente_id for e in execs])
    prod: dict[int, dict] = defaultdict(lambda: {"execucoes": 0, "vistorias": 0, "medicoes": 0, "valor": Decimal(0),
                                                 "conformes": 0})
    for e in execs:
        p = prod[e.conferente_id]
        p["execucoes"] += 1
        p["vistorias" if e.etapa == "VISTORIA" else "medicoes"] += 1
        p["conformes"] += 1 if e.resultado == "CONFORME" else 0
        p["valor"] += valor_amb.get(e.ambiente_id, Decimal(0))
    painel_produtividade = sorted(({"conferente": conferentes.get(k, "—"), **v, "valor": q(v["valor"])}
                                   for k, v in prod.items()), key=lambda x: -x["execucoes"])

    # 4. projetistas e 5. alterações
    alteracoes = [a for a in db.scalars(select(AlteracaoProjeto).where(AlteracaoProjeto.contrato_id.in_(ids)))
                  if de <= datetime.combine(a.data, time.min) <= ate] if ids else []
    contrato_de = {c.id: c for c in contratos}
    por_projetista: dict[str, dict] = defaultdict(lambda: {"contratos": 0, "ambientes": 0, "alteracoes": 0,
                                                           "erros_projeto": 0})
    for c in no_periodo:
        x = por_projetista[projetistas.get(c.projetista_id, "Sem projetista")]
        x["contratos"] += 1
        x["ambientes"] += len(c.ambientes)
    for a in alteracoes:
        x = por_projetista[projetistas.get(contrato_de[a.contrato_id].projetista_id, "Sem projetista")]
        x["alteracoes"] += 1
        x["erros_projeto"] += 1 if a.categoria == "ERRO_PROJETO" else 0
    painel_projetistas = [{"projetista": k, **v} for k, v in sorted(por_projetista.items())]
    nomes_amb = {a.id: a.nome for a in ambientes}
    painel_alteracoes = {
        "total": len(alteracoes),
        "por_categoria": _ranking(Counter(CATEGORIAS_ALTERACAO[a.categoria][0] for a in alteracoes)),
        "por_responsabilidade": _ranking(Counter(a.responsabilidade for a in alteracoes)),
        "por_estado": _ranking(Counter(a.estado for a in alteracoes)),
        "por_mes": [{"mes": m, "alteracoes": n} for m, n in sorted(Counter(a.data.strftime("%Y-%m") for a in alteracoes).items())],
        "ambientes_mais_alterados": _ranking(Counter(nomes_amb.get(a.ambiente_id, "—") for a in alteracoes))[:10],
    }

    # 6. agenda
    sol_periodo = [s for s in solicitacoes.values() if de <= s.criado_em <= ate]
    reag = list(db.scalars(select(Reagendamento).where(Reagendamento.solicitacao_id.in_([s.id for s in sol_periodo])))) \
        if sol_periodo else []
    todas_execs = list(db.scalars(select(ExecucaoAmbiente).where(ExecucaoAmbiente.solicitacao_id.in_(
        [s.id for s in sol_periodo])))) if sol_periodo else []
    painel_agenda = {
        "solicitacoes": len(sol_periodo), "por_estado": _ranking(Counter(s.estado for s in sol_periodo)),
        "por_etapa": _ranking(Counter(s.etapa for s in sol_periodo)),
        "convertidas_vistoria_medicao": sum(1 for s in sol_periodo if s.etapa != s.etapa_solicitada),
        "com_excecao": sum(1 for s in sol_periodo if s.excecao_parcial or s.excecao_calendario or s.excecao_antecedencia),
        "reagendamentos": len([r for r in reag if r.situacao == "APLICADO"]),
        "reagendamentos_por_categoria": _ranking(Counter(CATEGORIAS_REAGENDAMENTO.get(r.categoria, r.categoria)
                                                         for r in reag)),
        "ambientes_pendentes": sum(1 for e in todas_execs if e.resultado == PENDENTE),
        "ambientes_nao_realizados": sum(1 for e in todas_execs if e.resultado == NAO_REALIZADO),
    }

    # 7. desvios
    desvios = [d for d in db.scalars(select(Desvio).where(Desvio.contrato_id.in_(ids))) if de <= d.criado_em <= ate] \
        if ids else []
    concluidos = [d for d in desvios if d.estado == "CONCLUIDO" and d.cumpriu_prazo is not None]
    antecip = [d.dias_antecipados for d in desvios if d.dias_antecipados]
    painel_desvios = {
        "total": len(desvios), "por_tipo": _ranking(Counter(TIPOS_DESVIO.get(d.tipo, d.tipo) for d in desvios)),
        "por_prioridade": _ranking(Counter(d.prioridade for d in desvios)),
        "por_estado": _ranking(Counter(d.estado for d in desvios)),
        "media_dias_antecipados": round(sum(antecip) / len(antecip), 1) if antecip else None,
        "cumprimento_prazo_percentual": round(100 * sum(1 for d in concluidos if d.cumpriu_prazo) / len(concluidos), 1)
        if concluidos else None,
    }
    return {"periodo": {"de": de.date(), "ate": ate.date()}, "contratos": painel_contratos,
            "ambientes": painel_ambientes, "produtividade": painel_produtividade, "projetistas": painel_projetistas,
            "alteracoes": painel_alteracoes, "agenda": painel_agenda, "desvios": painel_desvios}


def _ranking(contador: Counter) -> list[dict]:
    return [{"nome": k, "quantidade": v} for k, v in contador.most_common()]
