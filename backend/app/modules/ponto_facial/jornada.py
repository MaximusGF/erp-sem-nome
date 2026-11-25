"""Ponto facial (claude-2) — jornada do dia: as 4 batidas, o tempo de almoço pela regra da área/cargo, os pedidos de
reajuste (batida esquecida: colaborador → gestor da área → RH) e os indicadores por área.

As 4 batidas: ENTRADA, SAIDA_ALMOCO, VOLTA_ALMOCO, SAIDA (CLT e estagiário; muda só o tempo de almoço). A marcação nunca
é impedida (Portaria 671): volta antes do tempo é registrada e conta como intervalo curto no indicador da área.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.folha import portal_ponto as pp
from app.modules.folha.models import Cargo, Departamento, Funcionario
from app.modules.folha.v10_ponto import TentativaPonto
from app.modules.ponto_facial.models import BiometriaFacial, RegraIntervalo, TentativaFacial

TIPOS = pp.TIPOS_BATIDA
ROTULO = pp.ROTULO_BATIDA
INTERVALO_PADRAO = 60
RECUSAS = ("ROSTO_DIFERENTE", "SEM_PROVA_DE_VIDA", "CAPTURA_INCONSISTENTE", "REPETIDA", "DESAFIO_INVALIDO")
PEDIDO_VIVO = ("COM_GESTOR", "ENVIADA", "EM_ANALISE", "COMPLEMENTACAO", "DEFERIDA", "INDEFERIDA")


# ---- tempo de almoço ------------------------------------------------------------------------------------------------

def cargo(db: Session, f: Funcionario | None) -> str | None:
    """Nome do cargo do colaborador (aparece junto do nome no tablet e nas listas do ponto)."""
    c = db.get(Cargo, f.cargo_id) if f is not None and f.cargo_id else None
    return c.descricao if c else None


def intervalo_previsto(db: Session, f: Funcionario, dia: date | None = None) -> dict:
    regras = list(db.scalars(select(RegraIntervalo).where(
        RegraIntervalo.estado == "APROVADA",
        or_(RegraIntervalo.departamento_id == f.departamento_id, RegraIntervalo.departamento_id.is_(None)),
        or_(RegraIntervalo.cargo_id == f.cargo_id, RegraIntervalo.cargo_id.is_(None)))))
    if regras:
        def peso(r):  # área+cargo > cargo > área > geral; empate: a mais recente
            return (0 if r.departamento_id and r.cargo_id else 1 if r.cargo_id else 2 if r.departamento_id else 3, -r.id)
        r = min(regras, key=peso)
        return {"minutos": r.minutos, "origem": "regra da área" if r.departamento_id else "regra do cargo" if r.cargo_id
                else "regra geral", "regra_id": r.id}
    from app.modules.folha.rh_models import Escala, EscalaFuncionario
    dia = dia or date.today()
    esc = db.scalar(select(Escala).join(EscalaFuncionario, EscalaFuncionario.escala_id == Escala.id).where(
        EscalaFuncionario.funcionario_id == f.id, EscalaFuncionario.inicio <= dia,
        or_(EscalaFuncionario.fim.is_(None), EscalaFuncionario.fim >= dia)).order_by(EscalaFuncionario.inicio.desc()))
    if esc is not None and esc.intervalo_minutos:
        return {"minutos": esc.intervalo_minutos, "origem": f"escala {esc.codigo}", "regra_id": None}
    return {"minutos": INTERVALO_PADRAO, "origem": "padrão", "regra_id": None}


# ---- batidas do dia --------------------------------------------------------------------------------------------------

def batidas(db: Session, f: Funcionario, dia: date) -> dict[str, dict]:
    """Batidas do dia por tipo: pelo rosto (hora do registrador) ou por reajuste pedido (com o estado do pedido)."""
    ini, fim = datetime.combine(dia, time.min), datetime.combine(dia + timedelta(days=1), time.min)
    out: dict[str, dict] = {}
    for t, tp in db.execute(select(TentativaFacial, TentativaPonto).join(
            TentativaPonto, TentativaPonto.id == TentativaFacial.tentativa_ponto_id).where(
            TentativaFacial.funcionario_id == f.id, TentativaFacial.resultado == "APROVADA",
            TentativaPonto.hora_rep >= ini, TentativaPonto.hora_rep < fim).order_by(TentativaPonto.hora_rep)):
        tipo = t.tipo_batida or "EXTRA"
        if tipo in out:
            tipo = "EXTRA"
        if tipo == "EXTRA":
            out.setdefault("EXTRAS", {"lista": []})["lista"].append(tp.hora_rep)
            continue
        out[tipo] = {"hora": tp.hora_rep, "origem": "ROSTO", "estado": "REGISTRADA", "nsr": tp.nsr,
                     "intervalo_real": t.intervalo_real, "intervalo_previsto": t.intervalo_previsto}
    for j in db.scalars(select(pp.JustificativaPonto).where(
            pp.JustificativaPonto.funcionario_id == f.id, pp.JustificativaPonto.data == dia,
            pp.JustificativaPonto.tipo == "ESQUECIMENTO", pp.JustificativaPonto.tipo_batida.is_not(None),
            pp.JustificativaPonto.estado.in_(PEDIDO_VIVO)).order_by(pp.JustificativaPonto.id)):
        if j.tipo_batida in out and out[j.tipo_batida]["origem"] == "ROSTO":
            continue
        out[j.tipo_batida] = {"hora": j.hora_marcacao, "origem": "REAJUSTE", "estado": j.estado,
                              "justificativa_id": j.id, "motivo": j.motivo, "parecer": j.gestor_parecer or j.resposta}
    return out


def proxima(bs: dict) -> str:
    return next((t for t in TIPOS if t not in bs or bs[t]["estado"] == "INDEFERIDA"), "EXTRA")


def resumo_dia(db: Session, f: Funcionario, dia: date) -> dict:
    bs = batidas(db, f, dia)
    itv = intervalo_previsto(db, f, dia)
    linhas = []
    # hoje, o "+" só aparece em buraco (falta uma batida antes de outra já feita); dias passados: qualquer falta
    feitas = [i for i, t in enumerate(TIPOS) if t in bs and bs[t]["estado"] != "INDEFERIDA"]
    limite = (max(feitas) if feitas else -1) if dia >= date.today() else len(TIPOS)
    for i, t in enumerate(TIPOS):
        b = bs.get(t)
        linhas.append({"tipo": t, "rotulo": ROTULO[t], "hora": b["hora"] if b else None,
                       "origem": b["origem"] if b else None, "estado": b["estado"] if b else None,
                       "justificativa_id": b.get("justificativa_id") if b else None,
                       "parecer": b.get("parecer") if b else None,
                       "intervalo_real": b.get("intervalo_real") if b else None,
                       "pode_pedir": (b is None or b["estado"] == "INDEFERIDA") and i < limite})
    saida = bs.get("SAIDA_ALMOCO")
    volta_prevista = (saida["hora"] + timedelta(minutes=itv["minutos"])) if saida and saida["hora"] else None
    return {"data": dia, "batidas": linhas, "proxima": proxima(bs), "intervalo": itv, "volta_prevista": volta_prevista,
            "extras": bs.get("EXTRAS", {}).get("lista", [])}


def tipo_para_marcar(db: Session, f: Funcionario, pedido: str | None, agora: datetime) -> str:
    bs = batidas(db, f, agora.date())
    if pedido and pedido not in TIPOS:
        raise RegraNegocio("Tipo de batida inválido")
    tipo = pedido or proxima(bs)
    if tipo in bs and bs[tipo]["origem"] == "ROSTO":
        return "EXTRA"  # a marcação nunca é impedida: repetida vira batida extra para o RH tratar
    return tipo


def conferir_intervalo(db: Session, f: Funcionario, hora_volta: datetime) -> tuple[int | None, int]:
    """Na volta do almoço: minutos de fato desde a saída para o almoço x minutos da regra."""
    itv = intervalo_previsto(db, f, hora_volta.date())["minutos"]
    saida = batidas(db, f, hora_volta.date()).get("SAIDA_ALMOCO")
    if not saida or not saida.get("hora") or saida["estado"] not in ("REGISTRADA", "DEFERIDA", "ENVIADA", "COM_GESTOR",
                                                                          "EM_ANALISE", "COMPLEMENTACAO"):
        return None, itv
    return max(0, int((hora_volta - saida["hora"]).total_seconds() // 60)), itv


# ---- regras de intervalo (gestor propõe, RH aprova) --------------------------------------------------------------

def _rotulos_regra(db: Session, r: RegraIntervalo) -> dict:
    dep = db.get(Departamento, r.departamento_id) if r.departamento_id else None
    cargo = db.get(Cargo, r.cargo_id) if r.cargo_id else None
    return {"id": r.id, "departamento_id": r.departamento_id, "departamento": dep.descricao if dep else "Todas as áreas",
            "cargo_id": r.cargo_id, "cargo": cargo.descricao if cargo else "Todos os cargos", "minutos": r.minutos,
            "estado": r.estado, "motivo": r.motivo, "parecer": r.parecer, "proponente_id": r.proponente_id,
            "criada_em": r.criado_em, "decidida_em": r.decidido_em}


def regras(db: Session, ctx) -> list[dict]:
    st = select(RegraIntervalo).order_by(RegraIntervalo.id.desc())
    if not ctx.pode("RH_PONTO", "consultar"):
        deps = pp.departamentos_geridos(db, ctx.usuario.id)
        st = st.where(or_(RegraIntervalo.departamento_id.in_(deps or [0]), RegraIntervalo.departamento_id.is_(None)))
    return [_rotulos_regra(db, r) for r in db.scalars(st.limit(300))]


def _avisar_rh(db: Session, ctx, titulo: str, msg: str, link: str, chave: str) -> None:
    from app.modules.core.models import Usuario
    from app.modules.seguranca.service import permissoes
    from app.modules.workflow.notificacoes import notificar
    for u in db.scalars(select(Usuario).where(Usuario.ativo.is_(True))):
        if u.id == ctx.usuario.id:
            continue
        perms, _ = permissoes(db, u, ctx.coligada.id)
        if "aprovar" in perms.get("RH_PONTO", set()):
            notificar(db, u.id, "PONTO", titulo[:150], msg[:300], link, chave)


def propor_regra(db: Session, ctx, departamento_id: int | None, cargo_id: int | None, minutos: int,
                 motivo: str) -> RegraIntervalo:
    rh = ctx.pode("RH_PONTO", "incluir") or ctx.pode("RH_PONTO", "aprovar")
    if not rh and (departamento_id is None or departamento_id not in pp.departamentos_geridos(db, ctx.usuario.id)):
        raise RegraNegocio("Só o gestor da área (responsável pelo departamento) ou o RH propõe o tempo de almoço")
    if departamento_id and db.get(Departamento, departamento_id) is None:
        raise RegraNegocio("Área inexistente")
    if cargo_id and db.get(Cargo, cargo_id) is None:
        raise RegraNegocio("Cargo inexistente")
    if not 10 <= minutos <= 240:
        raise RegraNegocio("Tempo de almoço entre 10 e 240 minutos")
    if db.scalar(select(RegraIntervalo.id).where(RegraIntervalo.estado == "PENDENTE",
                                                RegraIntervalo.departamento_id.is_(departamento_id) if departamento_id is None
                                                else RegraIntervalo.departamento_id == departamento_id,
                                                RegraIntervalo.cargo_id.is_(cargo_id) if cargo_id is None
                                                else RegraIntervalo.cargo_id == cargo_id)):
        raise RegraNegocio("Já existe proposta aguardando o RH para esta área e cargo")
    r = RegraIntervalo(departamento_id=departamento_id, cargo_id=cargo_id, minutos=minutos,
                       motivo=pp.motivo_valido(motivo, "Motivo", 5)[:500], proponente_id=ctx.usuario.id)
    db.add(r)
    db.flush()
    d = _rotulos_regra(db, r)
    _avisar_rh(db, ctx, f"Tempo de almoço para aprovar: {d['departamento']}",
               f"{d['cargo']}: {minutos} min. Motivo: {r.motivo}", "/folha/ponto-facial", f"regra-intervalo:{r.id}")
    return r


def decidir_regra(db: Session, ctx, id: int, aprovar: bool, parecer: str | None) -> RegraIntervalo:
    r = db.get(RegraIntervalo, id)
    if r is None:
        raise RegraNegocio("Proposta não encontrada")
    if r.estado != "PENDENTE":
        raise RegraNegocio("Proposta já decidida")
    if r.proponente_id == ctx.usuario.id:
        raise RegraNegocio("Quem propôs o tempo de almoço não aprova a própria proposta")
    r.parecer = pp.motivo_valido(parecer, "Parecer", 5)[:500]
    r.decisor_id, r.decidido_em = ctx.usuario.id, datetime.now()
    if aprovar:
        for antiga in db.scalars(select(RegraIntervalo).where(
                RegraIntervalo.estado == "APROVADA", RegraIntervalo.id != r.id,
                RegraIntervalo.departamento_id.is_(None) if r.departamento_id is None
                else RegraIntervalo.departamento_id == r.departamento_id,
                RegraIntervalo.cargo_id.is_(None) if r.cargo_id is None else RegraIntervalo.cargo_id == r.cargo_id)):
            antiga.estado = "SUBSTITUIDA"
        r.estado = "APROVADA"
    else:
        r.estado = "REPROVADA"
    from app.modules.workflow.notificacoes import notificar
    notificar(db, r.proponente_id, "PONTO", f"Tempo de almoço {r.estado.lower()} pelo RH",
              f"{r.minutos} min. {r.parecer}"[:300], "/folha/ponto-facial/minha-area")
    db.flush()
    return r


# ---- pedido de exclusão da biometria (o colaborador não exclui: o RH exclui) -----------------------------------------

def pedir_exclusao(db: Session, ctx, f: Funcionario, motivo: str) -> None:
    motivo = pp.motivo_valido(motivo, "Motivo", 5)
    _avisar_rh(db, ctx, f"Pedido de exclusão da biometria: {f.nome}",
               f"Matrícula {f.matricula}. Motivo: {motivo}. Excluir em RH › Ponto facial › Cadastros.",
               "/folha/ponto-facial", f"exclusao-biometria:{f.id}")


# ---- área do gestor e indicadores ----------------------------------------------------------------------------------

def _funcionarios(db: Session, filiais: list[int], deps: list[int] | None) -> list[Funcionario]:
    st = select(Funcionario).where(Funcionario.filial_id.in_(filiais or [0]), Funcionario.situacao == "ATIVO")
    if deps is not None:
        st = st.where(Funcionario.departamento_id.in_(deps or [0]))
    return list(db.scalars(st.order_by(Funcionario.nome)))


def indicadores(db: Session, filiais: list[int], de: date, ate: date, deps: list[int] | None = None) -> list[dict]:
    if ate < de or (ate - de).days > 400:
        raise RegraNegocio("Período inválido (até 400 dias)")
    ini, fim = datetime.combine(de, time.min), datetime.combine(ate + timedelta(days=1), time.min)
    por_dep: dict[int, dict] = {}
    for f in _funcionarios(db, filiais, deps):
        d = por_dep.setdefault(f.departamento_id, {"departamento_id": f.departamento_id, "colaboradores": 0,
                                                    "com_rosto": 0, "batidas": 0, "recusas": 0, "reajustes": 0,
                                                    "com_gestor": 0, "aprovados_gestor": 0, "recusados_gestor": 0,
                                                    "deferidos_rh": 0, "indeferidos_rh": 0, "intervalos_curtos": 0,
                                                    # claude-2 — jornada: atrasos, horas a mais, banco e presença
                                                    "atrasos": 0, "min_atraso": 0, "min_extra": 0, "acima_limite": 0,
                                                    "saldo_banco": 0, "faltas": 0, "dias_previstos": 0,
                                                    "dias_no_horario": 0, "min_previsto": 0, "sem_jornada": 0})
        d["colaboradores"] += 1
        from app.modules.ponto_facial import apuracao  # claude-2
        pj = apuracao.periodo(db, f, de, ate)  # claude-2
        if pj["sem_jornada"]:  # claude-2
            d["sem_jornada"] += 1
        else:
            d["atrasos"] += pj["atrasos"]
            d["min_atraso"] += pj["atraso"]
            d["min_extra"] += pj["extra"]
            d["acima_limite"] += sum(1 for x in pj["dias"] if x["acima_limite"])
            d["saldo_banco"] += pj["saldo"] if pj["banco"] else 0
            d["faltas"] += pj["faltas"]
            d["dias_previstos"] += pj["dias_previstos"]
            d["dias_no_horario"] += pj["dias_no_horario"]
            d["min_previsto"] += pj["previsto"]
        d["com_rosto"] += 1 if db.scalar(select(BiometriaFacial.id).where(
            BiometriaFacial.funcionario_id == f.id, BiometriaFacial.estado == "ATIVA")) else 0
        ts = list(db.execute(select(TentativaFacial.resultado, TentativaFacial.intervalo_real,
                                    TentativaFacial.intervalo_previsto).where(
            TentativaFacial.funcionario_id == f.id, TentativaFacial.finalidade == "MARCACAO",
            TentativaFacial.criado_em >= ini, TentativaFacial.criado_em < fim)))
        d["batidas"] += sum(1 for t in ts if t[0] == "APROVADA")
        d["recusas"] += sum(1 for t in ts if t[0] in RECUSAS)
        d["intervalos_curtos"] += sum(1 for t in ts if t[0] == "APROVADA" and t[1] is not None and t[2]
                                      and t[1] < t[2])
        for j in db.scalars(select(pp.JustificativaPonto).where(
                pp.JustificativaPonto.funcionario_id == f.id, pp.JustificativaPonto.tipo == "ESQUECIMENTO",
                pp.JustificativaPonto.data >= de, pp.JustificativaPonto.data <= ate,
                pp.JustificativaPonto.estado.in_(PEDIDO_VIVO))):
            d["reajustes"] += 1
            if j.estado == "COM_GESTOR":
                d["com_gestor"] += 1
            elif j.gestor_decidido_em and j.estado == "INDEFERIDA" and j.decisor_id == j.gestor_id:
                d["recusados_gestor"] += 1
            else:
                if j.gestor_decidido_em:
                    d["aprovados_gestor"] += 1
                if j.estado == "DEFERIDA":
                    d["deferidos_rh"] += 1
                elif j.estado == "INDEFERIDA":
                    d["indeferidos_rh"] += 1
    out = []
    for dep_id, d in por_dep.items():
        dep = db.get(Departamento, dep_id)
        total = d["batidas"] + d["reajustes"]
        presentes = d["dias_previstos"] - d["faltas"]  # claude-2 — índices de jornada (fórmulas usuais de RH)
        out.append({**d, "departamento": dep.descricao if dep else str(dep_id),
                    "taxa_esquecimento": round(100 * d["reajustes"] / total, 1) if total else 0.0,
                    "absenteismo": round(100 * d["faltas"] / d["dias_previstos"], 1) if d["dias_previstos"] else None,
                    "pontualidade": round(100 * d["dias_no_horario"] / presentes, 1) if presentes else None,
                    "taxa_extras": round(100 * d["min_extra"] / d["min_previsto"], 1) if d["min_previsto"] else None})
    return sorted(out, key=lambda x: (-x["taxa_esquecimento"], x["departamento"]))


def minha_area(db: Session, ctx, hoje: date | None = None) -> dict:
    """A equipe do gestor: as áreas de que ele é responsável + os colaboradores de quem é gestor imediato."""
    from app.modules.folha.gestor_imediato import equipe_direta
    hoje = hoje or date.today()
    deps = pp.departamentos_geridos(db, ctx.usuario.id)
    diretos = equipe_direta(db, ctx.usuario.id)
    if not deps and not diretos:
        return {"gestor": False, "departamentos": [], "equipe": [], "indicadores": []}
    filiais = list(ctx.filiais_ids or [])
    pessoas = {f.id: f for f in _funcionarios(db, filiais, deps)} if deps else {}
    for f in db.scalars(select(Funcionario).where(Funcionario.id.in_(diretos or [0]), Funcionario.situacao == "ATIVO")):
        pessoas.setdefault(f.id, f)
    equipe = []
    for f in sorted(pessoas.values(), key=lambda x: x.nome):
        r = resumo_dia(db, f, hoje)
        equipe.append({"funcionario_id": f.id, "nome": f.nome, "matricula": f.matricula, "cargo": cargo(db, f),
                       "departamento_id": f.departamento_id, "direto": f.id in diretos,
                       "batidas": r["batidas"], "intervalo": r["intervalo"]})
    deps_equipe = sorted({f.departamento_id for f in pessoas.values()} | set(deps))
    return {"gestor": True,
            "departamentos": [{"id": d.id, "descricao": d.descricao} for d in
                              db.scalars(select(Departamento).where(Departamento.id.in_(deps or [0])))],
            "equipe_direta": len(diretos),
            "equipe": equipe,
            "indicadores": indicadores(db, filiais, hoje.replace(day=1), hoje, deps_equipe)}


def contar_pendentes_gestor(db: Session, usuario_id: int) -> int:
    return db.scalar(select(func.count()).select_from(pp.JustificativaPonto).where(
        pp.JustificativaPonto.gestor_id == usuario_id, pp.JustificativaPonto.estado == "COM_GESTOR")) or 0
