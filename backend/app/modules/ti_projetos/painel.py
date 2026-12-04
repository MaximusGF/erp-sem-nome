"""Indicadores (gerencial, equipe, solicitante) e a rotina de prazos e avisos da Engenharia de Sistemas."""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.core.models import Usuario
from app.modules.ti_projetos import agil
from app.modules.ti_projetos import demandas as dem
from app.modules.ti_projetos import models as m
from app.modules.ti_projetos import regras as r
from app.modules.ti_projetos.models import (AcaoMelhoria, ApontamentoTI, CerimoniaTI, DemandaTI, ItemTI, IteracaoTI,
                                            MembroProjeto, ProjetoTI, RevisaoCodigo, TipoDemanda)


def _media(v: list[float], casas: int = 1) -> float | None:
    return round(sum(v) / len(v), casas) if v else None


def _pct(parte: int, total: int) -> float | None:
    return round(100 * parte / total, 1) if total else None


def _nomes(db: Session, ids) -> dict[int, str]:
    ids = {i for i in ids if i}
    return {i: n for i, n in db.execute(select(Usuario.id, Usuario.nome).where(Usuario.id.in_(ids)))} if ids else {}


def gerencial(db: Session, ctx, dias: int = 30) -> dict:
    col = ctx.coligada.id
    agora = r.agora()
    desde = agora - timedelta(days=dias)
    inicio_mes = datetime(agora.year, agora.month, 1)
    demandas = list(db.scalars(select(DemandaTI).where(DemandaTI.coligada_id == col)))
    projetos = list(db.scalars(select(ProjetoTI).where(ProjetoTI.coligada_id == col)))
    ids_prj = [p.id for p in projetos] or [0]
    itens = list(db.scalars(select(ItemTI).where(ItemTI.projeto_id.in_(ids_prj))))
    tipos = {t.codigo: t.nome for t in db.scalars(select(TipoDemanda).where(TipoDemanda.coligada_id == col))}
    abertas = [d for d in demandas if d.status not in m.D_FECHADAS]

    # SLA
    resp = [d for d in demandas if d.prazo_primeira_resposta and d.criado_em >= desde and
            (d.primeira_resposta_em or d.prazo_primeira_resposta < agora)]
    resp_ok = sum(1 for d in resp if d.primeira_resposta_em and d.primeira_resposta_em <= d.prazo_primeira_resposta)
    implantadas = [d for d in demandas if d.implantada_em and d.implantada_em >= desde]
    sol = [d for d in implantadas if d.prazo_solucao]
    sol_ok = sum(1 for d in sol if d.implantada_em <= d.prazo_solucao)
    atrasadas = [d for d in abertas if d.status not in m.D_PAUSADAS and d.status != m.D_IMPLANTADA and (
        (d.prazo_solucao and d.prazo_solucao < agora) or (d.prazo_compromisso and d.prazo_compromisso < agora.date()))]
    no_prazo = [d for d in implantadas if (d.prazo_solucao or d.prazo_compromisso)]
    no_prazo_ok = sum(1 for d in no_prazo if d.implantada_em <= (d.prazo_solucao or datetime.combine(
        d.prazo_compromisso, datetime.max.time())))

    publicados = [i for i in itens if i.publicado_em and i.publicado_em >= desde]
    defeitos_pos = [i for i in itens if i.origem_defeito == "POS_IMPLANTACAO" and i.criado_em >= desde]
    backlog = [i for i in itens if i.status in (m.BACKLOG, m.PRONTO_FAZER)]
    satisf = [d.satisfacao for d in demandas if d.satisfacao and (d.concluida_em or d.atualizado_em) >= desde]

    # capacidade planejada × realizada no período (horas)
    pessoas: dict[int, int] = {}
    ativos = {p.id for p in projetos if p.status in (m.EM_ANDAMENTO, m.EM_HOMOLOGACAO, m.PROPOSTO)}
    for mb in db.scalars(select(MembroProjeto).where(MembroProjeto.projeto_id.in_(list(ativos) or [0]))):
        if mb.papel in ("DEV", "QA", "TECH_LEAD", "ANALISTA"):
            pessoas[mb.usuario_id] = max(pessoas.get(mb.usuario_id, 0), mb.horas_semana)
    uteis = sum(1 for k in range(dias) if (desde + timedelta(days=k + 1)).weekday() < 5)
    planejada = round(sum(h / 5 * uteis for h in pessoas.values()), 1)
    realizada = round(sum(a.horas for a in db.scalars(select(ApontamentoTI).where(
        ApontamentoTI.coligada_id == col, ApontamentoTI.data >= desde.date()))), 1)

    por_pessoa: dict[int, dict] = defaultdict(lambda: {"entregas": 0, "pontos": 0})
    for i in publicados:
        if i.responsavel_id:
            por_pessoa[i.responsavel_id]["entregas"] += 1
            por_pessoa[i.responsavel_id]["pontos"] += i.esforco or 0
    nomes = _nomes(db, por_pessoa)
    from app.modules.folha.models import Departamento
    deptos = dict(db.execute(select(Departamento.id, Departamento.descricao)).all()) if demandas else {}
    apontado_prj: Counter = Counter()
    itens_prj = {i.id: i.projeto_id for i in itens}
    for a in db.scalars(select(ApontamentoTI).where(ApontamentoTI.coligada_id == col, ApontamentoTI.item_id.is_not(None))):
        apontado_prj[itens_prj.get(a.item_id)] += a.horas

    lista_prj = []
    for p in projetos:
        dele = [i for i in itens if i.projeto_id == p.id and i.status != m.ITEM_CANCELADO]
        pts = sum(i.esforco or 0 for i in dele)
        pts_ok = sum(i.esforco or 0 for i in dele if i.status == m.ITEM_PUBLICADO)
        lista_prj.append({
            "id": p.id, "codigo": p.codigo, "nome": p.nome, "status": p.status, "categoria": p.categoria,
            "metodo": p.metodo, "itens": len(dele), "publicados": sum(1 for i in dele if i.status == m.ITEM_PUBLICADO),
            "pontos": pts, "pontos_publicados": pts_ok, "percentual": _pct(pts_ok, pts),
            "bloqueados": sum(1 for i in dele if i.bloqueado and i.status not in (m.ITEM_PUBLICADO,)),
            "previsao_fim": p.previsao_fim, "atrasado": bool(p.previsao_fim and p.previsao_fim < agora.date() and
                                                             p.status not in (m.ENCERRADO, m.CANCELADO, m.PUBLICADO)),
            "orcamento_horas": p.orcamento_horas, "horas_apontadas": round(apontado_prj.get(p.id, 0), 1)})
    return {
        "periodo_dias": dias,
        "recebidas_no_mes": sum(1 for d in demandas if d.criado_em >= inicio_mes),
        "recebidas_por_mes": dem.demandas_do_mes(db, col),
        "projetos_em_execucao": sum(1 for p in projetos if p.status in (m.EM_ANDAMENTO, m.EM_HOMOLOGACAO)
                                    and p.categoria != "SUSTENTACAO"),
        "demandas_atrasadas": len(atrasadas),
        "atrasadas": [{"id": d.id, "numero": d.numero, "titulo": d.titulo, "status": d.status,
                       "prazo": d.prazo_solucao or d.prazo_compromisso} for d in atrasadas[:20]],
        "entregas_concluidas_mes": sum(1 for d in demandas if d.implantada_em and d.implantada_em >= inicio_mes),
        "aguardando_triagem": sum(1 for d in demandas if d.status in (m.D_AGUARDANDO_TRIAGEM, m.D_EM_TRIAGEM)),
        "aguardando_gestor": sum(1 for d in demandas if d.status == m.D_AGUARDANDO_GESTOR),
        "primeira_resposta_horas": _media([((d.primeira_resposta_em - d.criado_em).total_seconds() / 3600)
                                           for d in demandas if d.primeira_resposta_em and d.criado_em >= desde]),
        "lead_time_dias": _media([(d.implantada_em - d.criado_em).total_seconds() / 86400 for d in implantadas]),
        "cycle_time_dias": _media([(i.publicado_em - i.iniciado_em).total_seconds() / 86400
                                   for i in publicados if i.iniciado_em]),
        "sla_primeira_resposta_pct": _pct(resp_ok, len(resp)),
        "sla_solucao_pct": _pct(sol_ok, len(sol)),
        "entregas_no_prazo_pct": _pct(no_prazo_ok, len(no_prazo)),
        "por_departamento": dict(Counter(deptos.get(d.departamento_id) or d.area for d in demandas if d.criado_em >= desde)),
        "por_tipo": dict(Counter(tipos.get(d.tipo_codigo, d.tipo_codigo) for d in abertas)),
        "por_prioridade": dict(Counter(d.prioridade or "SEM_CLASSIFICACAO" for d in abertas)),
        "por_status": dict(Counter(d.status for d in abertas)),
        "matriz_criticidade_urgencia": {c: {u: sum(1 for d in abertas if d.criticidade == c and d.urgencia == u)
                                            for u in m.URGENCIAS} for c in m.CRITICIDADES},
        "taxa_reabertura_pct": _pct(sum(1 for d in demandas if d.reaberta_vezes), sum(1 for d in demandas if d.implantada_em
                                                                                     or d.reaberta_vezes)),
        "bugs_pos_implantacao": len(defeitos_pos),
        "entregas_por_pessoa": sorted(({"pessoa": nomes.get(k), **v} for k, v in por_pessoa.items()),
                                      key=lambda x: -x["pontos"]),
        "capacidade_planejada_horas": planejada, "capacidade_realizada_horas": realizada,
        "capacidade_uso_pct": _pct(realizada, planejada) if planejada else None,
        "idade_media_backlog_dias": _media([(agora - i.criado_em).total_seconds() / 86400 for i in backlog]),
        "satisfacao_media": _media(satisf), "satisfacao_respostas": len(satisf),
        "publicados_no_periodo": len(publicados), "pontos_publicados_no_periodo": sum(i.esforco or 0 for i in publicados),
        "bloqueados": sum(1 for i in itens if i.bloqueado and i.status not in (m.ITEM_PUBLICADO, m.ITEM_CANCELADO)),
        "projetos": sorted(lista_prj, key=lambda x: (x["status"] in (m.ENCERRADO, m.CANCELADO), x["codigo"])),
    }


def equipe(db: Session, ctx) -> dict:
    """Painel técnico: WIP de cada quadro contra o limite, impedimentos, sprint ativa, minha fila e revisões."""
    col = ctx.coligada.id
    agora = r.agora()
    projetos = [p for p in db.scalars(select(ProjetoTI).where(ProjetoTI.coligada_id == col, ProjetoTI.status.in_(
        (m.PROPOSTO, m.EM_ANDAMENTO, m.EM_HOMOLOGACAO, m.PUBLICADO))))]
    quadros, impedimentos, sprints = [], [], []
    for p in projetos:
        cols = r.wip_e_rotulos(db, p)
        itens = list(db.scalars(select(ItemTI).where(ItemTI.projeto_id == p.id, ItemTI.tipo != "SUBTAREFA")))
        quadros.append({"id": p.id, "codigo": p.codigo, "nome": p.nome, "colunas": [
            {"status": c, "rotulo": cols[c]["rotulo"], "wip": cols[c].get("wip"),
             "quantidade": sum(1 for i in itens if i.status == c),
             "estourado": bool(cols[c].get("wip") and sum(1 for i in itens if i.status == c) > cols[c]["wip"])}
            for c in m.COLUNAS if not cols[c].get("oculta")]})
        for i in itens:
            if i.bloqueado and i.status not in (m.ITEM_PUBLICADO, m.ITEM_CANCELADO):
                impedimentos.append({"item_id": i.id, "titulo": i.titulo, "projeto": p.codigo, "projeto_id": p.id,
                                     "motivo": i.motivo_bloqueio,
                                     "dias": (agora - i.bloqueado_em).days if i.bloqueado_em else None})
        it = db.scalar(select(IteracaoTI).where(IteracaoTI.projeto_id == p.id, IteracaoTI.status == m.ITERACAO_ANDAMENTO))
        if it:
            dela = [i for i in itens if i.iteracao_id == it.id and i.status != m.ITEM_CANCELADO]
            sprints.append({"id": it.id, "projeto_id": p.id, "projeto": p.codigo, "nome": it.nome, "meta": it.objetivo,
                            "inicio": it.inicio, "fim": it.fim, "dias_restantes": (it.fim - agora.date()).days,
                            "comprometido": it.pontos_comprometidos or sum(i.esforco or 0 for i in dela),
                            "pronto": sum(i.esforco or 0 for i in dela if i.status in m.FEITO),
                            "burndown": agil.burndown(db, it)})
    meus = list(db.scalars(select(ItemTI).where(ItemTI.responsavel_id == ctx.usuario.id, ItemTI.projeto_id.in_(
        [p.id for p in projetos] or [0]), ItemTI.status.not_in((m.ITEM_PUBLICADO, m.ITEM_CANCELADO)))))
    revisoes = list(db.scalars(select(RevisaoCodigo).where(RevisaoCodigo.revisor_id == ctx.usuario.id,
                                                           RevisaoCodigo.status == "PENDENTE")))
    acoes = list(db.scalars(select(AcaoMelhoria).join(CerimoniaTI, CerimoniaTI.id == AcaoMelhoria.cerimonia_id).where(
        CerimoniaTI.coligada_id == col, AcaoMelhoria.status == "ABERTA")))
    nomes = _nomes(db, [a.responsavel_id for a in acoes])
    return {"quadros": quadros, "impedimentos": impedimentos, "sprints": sprints,
            "minha_fila": [{"id": i.id, "titulo": i.titulo, "status": i.status, "projeto_id": i.projeto_id,
                            "prioridade": i.prioridade, "etapa_dev": i.etapa_dev, "bloqueado": i.bloqueado} for i in meus],
            "revisoes_para_mim": [{"id": rv.id, "item_id": rv.item_id, "pull_request": rv.pull_request,
                                   "branch": rv.branch, "solicitada_em": rv.solicitada_em} for rv in revisoes],
            "acoes_melhoria": [{"id": a.id, "descricao": a.descricao, "responsavel": nomes.get(a.responsavel_id),
                                "prazo": a.prazo, "vencida": bool(a.prazo and a.prazo < agora.date())} for a in acoes]}


def solicitante(db: Session, ctx) -> dict:
    """Painel de quem pede: o que é meu, o que espera por mim e quanto tempo o setor leva."""
    minhas = list(db.scalars(select(DemandaTI).where(DemandaTI.coligada_id == ctx.coligada.id,
                                                     DemandaTI.solicitante_id == ctx.usuario.id)))
    homologar = [i for i in db.scalars(select(ItemTI).where(ItemTI.status == m.ITEM_HOMOLOGACAO, ItemTI.demanda_id.in_(
        [d.id for d in minhas] or [0])))]
    esperando = [d for d in minhas if d.status in (m.D_AGUARDANDO_INFO, m.D_DEVOLVIDA, m.D_IMPLANTADA)]
    gestor = []
    if ctx.pode("TIP_DEMANDAS", "gerir_area"):
        geridos = r.departamentos_geridos(db, ctx.usuario.id)
        gestor = [d for d in db.scalars(select(DemandaTI).where(DemandaTI.coligada_id == ctx.coligada.id,
                                                                DemandaTI.status == m.D_AGUARDANDO_GESTOR))
                  if d.departamento_id in geridos and d.solicitante_id != ctx.usuario.id]
    implantadas = [d for d in minhas if d.implantada_em]
    acao = {m.D_AGUARDANDO_INFO: "Responder ao setor", m.D_DEVOLVIDA: "Complementar e reenviar",
            m.D_IMPLANTADA: "Confirmar se resolveu"}
    return {"total": len(minhas), "abertas": sum(1 for d in minhas if d.status not in m.D_FECHADAS),
            "por_status": dict(Counter(d.status for d in minhas)),
            "esperando_por_mim": [{"id": d.id, "numero": d.numero, "titulo": d.titulo, "acao": acao[d.status]}
                                  for d in esperando]
            + [{"id": i.demanda_id, "item_id": i.id, "numero": None, "titulo": i.titulo, "acao": "Homologar a entrega"}
               for i in homologar]
            + [{"id": d.id, "numero": d.numero, "titulo": d.titulo, "acao": "Aprovar como gestor da área"} for d in gestor],
            "lead_time_dias": _media([(d.implantada_em - d.criado_em).total_seconds() / 86400 for d in implantadas]),
            "satisfacao_media": _media([d.satisfacao for d in minhas if d.satisfacao])}


# ---- rotina agendada ---------------------------------------------------------------------------------------------

def verificar_prazos(db: Session) -> str:
    """Notificações inteligentes: SLA em risco ou vencido, impedimentos parados, sprint vencida, confirmação
    pós-implantação. Com chave: o mesmo aviso não se repete enquanto não lido."""
    from app.modules.core.models import Coligada
    agora = r.agora()
    hoje = agora.date()
    total = 0
    for col in db.scalars(select(Coligada.id)):
        triadores = None
        for d in db.scalars(select(DemandaTI).where(DemandaTI.coligada_id == col, DemandaTI.status.not_in(m.D_FECHADAS))):
            sla = r.situacao_sla(d)
            for campo, rotulo in (("primeira_resposta", "primeira resposta"), ("solucao", "solução")):
                if sla.get(campo) in ("VENCIDO", "EM_RISCO"):
                    if triadores is None:
                        triadores = [u.id for u in r.usuarios_com(db, col, "TIP_TRIAGEM", "triar")]
                    alvo = [d.triador_id] if d.triador_id else triadores
                    for uid in alvo:
                        r.avisar(db, uid, f"{d.numero}: {rotulo} {'vencida' if sla[campo] == 'VENCIDO' else 'em risco'}",
                                 d.titulo, f"/ti/demandas/{d.id}", "TI_DEMANDA", d.id,
                                 chave=f"ti-sla-{d.id}-{campo}-{sla[campo]}",
                                 severidade="CRITICA" if sla[campo] == "VENCIDO" else "AVISO")
                        total += 1
            if d.status == m.D_IMPLANTADA and d.verificacao_prevista and d.verificacao_prevista <= hoje:
                r.avisar(db, d.solicitante_id, f"{d.numero}: a entrega resolveu?", "Confirme e avalie o atendimento.",
                         f"/ti/demandas/{d.id}", "TI_DEMANDA", d.id, chave=f"ti-pos-{d.id}")
                total += 1
        for p in db.scalars(select(ProjetoTI).where(ProjetoTI.coligada_id == col)):
            for i in db.scalars(select(ItemTI).where(ItemTI.projeto_id == p.id, ItemTI.bloqueado.is_(True),
                                                     ItemTI.status.not_in((m.ITEM_PUBLICADO, m.ITEM_CANCELADO)))):
                if i.bloqueado_em and (agora - i.bloqueado_em).days >= 2:
                    for uid in {p.scrum_master_id, p.responsavel_id} - {None}:
                        r.avisar(db, uid, f"Impedimento há {(agora - i.bloqueado_em).days} dias: {i.titulo}",
                                 i.motivo_bloqueio or "", f"/ti/projetos/{p.id}", "TI_ITEM", i.id,
                                 chave=f"ti-bloq-{i.id}", severidade="AVISO")
                        total += 1
            for it in db.scalars(select(IteracaoTI).where(IteracaoTI.projeto_id == p.id,
                                                          IteracaoTI.status == m.ITERACAO_ANDAMENTO, IteracaoTI.fim < hoje)):
                for uid in {p.scrum_master_id, p.responsavel_id} - {None}:
                    r.avisar(db, uid, f"{it.nome} passou do fim", "Faça a revisão e a retrospectiva e encerre a sprint.",
                             f"/ti/projetos/{p.id}", "TI_ITERACAO", it.id, chave=f"ti-sprint-{it.id}")
                    total += 1
    return f"{total} aviso(s) de prazo da Engenharia de Sistemas"


__all__ = ["date"]
