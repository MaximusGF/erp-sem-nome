"""V10 pacote D2 — desenvolvimento: sugestão de curso/trilha para a lacuna de competência (AUT-005, V10-PES-03),
aviso de check-in de PDI vencido (AUT-005) e vencimento de proficiência/certificado (V10-PES-03).

Nada aqui altera nota, nível ou PDI sozinho: sugere, avisa e marca como VENCIDA o que já não comprova mais."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.desenvolvimento import service as svc
from app.modules.desenvolvimento.models import CicloDesenvolvimento, Competencia, PlanoDesenvolvimento, Proficiencia
from app.modules.desenvolvimento.models_extra import Certificado, Curso, TrilhaAprendizagem
from app.modules.folha.models import Funcionario

DIAS_SEM_CHECKIN = 30
DIAS_AVISO_VENCIMENTO = 30


def sugestoes(db: Session, coligada_id: int, competencia_id: int, nivel: int | None = None) -> dict:
    """Cursos e trilhas publicados que cobrem a competência (a mesma `competencia_id`)."""
    cursos = [{"id": c.id, "codigo": c.codigo, "nome": c.nome, "carga_horaria": float(c.carga_horaria),
               "modalidade": c.modalidade, "validade_meses": c.validade_meses}
              for c in db.scalars(select(Curso).where(Curso.coligada_id == coligada_id,
                                                      Curso.competencia_id == competencia_id,
                                                      Curso.status == "PUBLICADO").order_by(Curso.nome))]
    trilhas = [{"id": t.id, "codigo": t.codigo, "nome": t.nome, "etapas": len(t.etapas)}
               for t in db.scalars(select(TrilhaAprendizagem).where(
                   TrilhaAprendizagem.coligada_id == coligada_id, TrilhaAprendizagem.competencia_id == competencia_id,
                   TrilhaAprendizagem.status == "PUBLICADA").order_by(TrilhaAprendizagem.nome))]
    return {"competencia_id": competencia_id, "nivel_alvo": nivel, "cursos": cursos, "trilhas": trilhas}


def _ciclo_aberto(db: Session, coligada_id: int, hoje: date) -> CicloDesenvolvimento | None:
    return db.scalar(select(CicloDesenvolvimento).where(
        CicloDesenvolvimento.coligada_id == coligada_id, CicloDesenvolvimento.status == "ABERTO",
        CicloDesenvolvimento.fim >= hoje).order_by(CicloDesenvolvimento.inicio))


def lacunas_com_sugestoes(db: Session, ctx) -> list[dict]:
    """Lacunas do RH + sugestões de curso/trilha + corpo pronto para o POST /pdis (nasce em RASCUNHO)."""
    hoje = date.today()
    ciclo = _ciclo_aberto(db, ctx.coligada.id, hoje)
    saida = []
    for l in svc.lacunas(db, ctx.coligada.id, ctx.filiais_ids):
        sug = sugestoes(db, ctx.coligada.id, l["competencia_id"], l["nivel_esperado"])
        pre = None
        if ciclo is not None and not l["pdi"]:
            fim = min(ciclo.fim, hoje + timedelta(days=90))
            g = svc.gestor_sugerido(db, ctx.coligada.id, l["funcionario_id"])
            resp = (g or {}).get("usuario_id") or ctx.usuario.id
            pre = {"funcionario_id": l["funcionario_id"], "ciclo_id": ciclo.id, "competencia_id": l["competencia_id"],
                   "nivel_alvo": l["nivel_esperado"], "inicio": hoje, "fim": fim,
                   "objetivo": f"Chegar ao nível {l['nivel_esperado']} em {l['competencia']}",
                   "indicador": f"Avaliação independente com nível observado {l['nivel_esperado']} ou mais",
                   "acoes": [{"tipo": "CURSO", "descricao": f"Curso {c['nome']}", "responsavel_id": resp,
                              "prazo": fim, "obrigatoria": True} for c in sug["cursos"][:2]]}
        saida.append({**l, "sugestoes": sug, "pdi_pre_preenchido": pre})
    return saida


def avisar_checkins_vencidos(db: Session, hoje: date | None = None) -> int:
    """Avisa o gestor do PDI pactuado/em andamento sem check-in há mais de 30 dias (um aviso não lido por PDI)."""
    from app.modules.workflow import notificacoes
    hoje = hoje or date.today()
    n = 0
    for p in db.scalars(select(PlanoDesenvolvimento).where(
            PlanoDesenvolvimento.status.in_((svc.PACTUADO, svc.EM_ANDAMENTO)))):
        ref = max([c.data for c in p.checkins] + [(p.pactuado_em.date() if p.pactuado_em else p.inicio)])
        if (hoje - ref).days <= DIAS_SEM_CHECKIN:
            continue
        f = db.get(Funcionario, p.funcionario_id)
        if notificacoes.notificar(
                db, p.gestor_id, "PDI_CHECKIN", f"Check-in do PDI {p.numero} vencido",
                f"O PDI de {f.nome} está há {(hoje - ref).days} dias sem check-in. Registre a conversa de acompanhamento.",
                f"/desenvolvimento/pdis/{p.id}", chave=f"pdi-checkin:{p.id}"):
            n += 1
    return n


def vencimentos_de_competencia(db: Session, hoje: date | None = None) -> dict:
    """Proficiência vencida passa a VENCIDA (deixa de comprovar e some da lista de válidas); a que vence em até 30
    dias e o certificado a vencer geram aviso ao colaborador e ao gestor."""
    from app.modules.workflow import notificacoes
    hoje = hoje or date.today()
    limite = hoje + timedelta(days=DIAS_AVISO_VENCIMENTO)
    out = {"vencidas": 0, "a_vencer": 0, "certificados_a_vencer": 0}

    def avisar(fid: int, chave: str, titulo: str, msg: str) -> bool:
        usuario_id = svc.usuario_do_funcionario(db, fid)
        enviou = False
        if usuario_id:
            enviou = bool(notificacoes.notificar(db, usuario_id, "COMPETENCIA_VENCE", titulo, msg,
                                                 "/meu-espaco", chave=chave))
        f = db.get(Funcionario, fid)
        # gestor do PDI aberto, se houver
        gid = db.scalar(select(PlanoDesenvolvimento.gestor_id).where(
            PlanoDesenvolvimento.funcionario_id == fid, PlanoDesenvolvimento.status.not_in(svc.FINAIS)))
        if gid and gid != usuario_id:
            enviou = bool(notificacoes.notificar(db, gid, "COMPETENCIA_VENCE", f"{titulo} ({f.nome})", msg,
                                                 "/desenvolvimento", chave=chave + ":g")) or enviou
        return enviou

    for p in db.scalars(select(Proficiencia).where(Proficiencia.status == "VALIDA", Proficiencia.validade.is_not(None),
                                                    Proficiencia.validade <= limite)):
        c = db.get(Competencia, p.competencia_id)
        if p.validade < hoje:
            p.status = "VENCIDA"
            out["vencidas"] += 1
            avisar(p.funcionario_id, f"prof-venceu:{p.id}", f"Competência vencida: {c.nome}",
                   f"A comprovação de {c.nome} venceu em {p.validade:%d/%m/%Y}. Solicite nova avaliação.")
        elif avisar(p.funcionario_id, f"prof-vence:{p.id}", f"Competência a vencer: {c.nome}",
                    f"A comprovação de {c.nome} vence em {p.validade:%d/%m/%Y}."):
            out["a_vencer"] += 1
    for ce in db.scalars(select(Certificado).where(Certificado.validade.is_not(None), Certificado.validade >= hoje,
                                                    Certificado.validade <= limite)):
        curso = db.get(Curso, ce.curso_id)
        if avisar(ce.funcionario_id, f"cert-vence:{ce.id}", f"Certificado a vencer: {curso.nome}",
                  f"O certificado de {curso.nome} vence em {ce.validade:%d/%m/%Y}."):
            out["certificados_a_vencer"] += 1
    db.flush()
    return out


def rotina_diaria(db: Session) -> str:
    """Roda uma vez por dia, mesmo que o agendador a chame a cada rodada."""
    from app.modules.workflow.models import ExecucaoRotina
    inicio_dia = datetime.combine(date.today(), datetime.min.time())
    if db.scalar(select(ExecucaoRotina.id).where(ExecucaoRotina.rotina == "d2_pessoas_diaria",
                                                 ExecucaoRotina.sucesso.is_(True),
                                                 ExecucaoRotina.inicio >= inicio_dia).limit(1)):
        return "já executada hoje"
    ck = avisar_checkins_vencidos(db)
    v = vencimentos_de_competencia(db)
    return (f"pessoas: {ck} check-in(s) vencido(s) avisado(s), {v['vencidas']} competência(s) vencida(s), "
            f"{v['a_vencer']} a vencer, {v['certificados_a_vencer']} certificado(s) a vencer")
