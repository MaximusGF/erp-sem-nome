"""Calendário de fechamento contábil (V10-CONT-03): tarefas manuais com responsável, prazo, dependência e evidência
que se somam aos passos automáticos de `gestao.checklist_fechamento`. Tarefa obrigatória aberta bloqueia o
fechamento (como a conciliação, não se força); atraso avisa o responsável uma vez por tarefa."""
import re
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.contabil.models import TarefaFechamento
from app.modules.core.models import Usuario

COMPETENCIA = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _out(t: TarefaFechamento, hoje: date) -> dict:
    return {"id": t.id, "competencia": t.competencia, "tarefa": t.tarefa, "responsavel_id": t.responsavel_id,
            "prazo": t.prazo, "depende_de_id": t.depende_de_id, "obrigatoria": t.obrigatoria, "estado": t.estado,
            "evidencia": t.evidencia, "concluida_em": t.concluida_em,
            "atrasada": t.estado == "ABERTA" and t.prazo < hoje}


def listar(db: Session, coligada_id: int, competencia: str | None = None, estado: str | None = None) -> list[dict]:
    st = select(TarefaFechamento).where(TarefaFechamento.coligada_id == coligada_id)
    if competencia:
        st = st.where(TarefaFechamento.competencia == competencia)
    if estado:
        st = st.where(TarefaFechamento.estado == estado.upper())
    hoje = date.today()
    return [_out(t, hoje) for t in db.scalars(st.order_by(TarefaFechamento.prazo, TarefaFechamento.id))]


def criar(db: Session, coligada_id: int, competencia: str, tarefa: str, responsavel_id: int, prazo: date,
          depende_de_id: int | None, obrigatoria: bool) -> TarefaFechamento:
    if not COMPETENCIA.match(competencia):
        raise RegraNegocio("Competência no formato AAAA-MM")
    if db.get(Usuario, responsavel_id) is None:
        raise RegraNegocio("Responsável não encontrado")
    if depende_de_id is not None:
        dep = db.get(TarefaFechamento, depende_de_id)
        if dep is None or dep.coligada_id != coligada_id or dep.competencia != competencia:
            raise RegraNegocio("A tarefa da qual esta depende precisa ser da mesma competência")
    t = TarefaFechamento(coligada_id=coligada_id, competencia=competencia, tarefa=tarefa, responsavel_id=responsavel_id,
                         prazo=prazo, depende_de_id=depende_de_id, obrigatoria=obrigatoria)
    db.add(t)
    db.flush()
    return t


def concluir(db: Session, t: TarefaFechamento, evidencia: str, usuario_id: int, data: date | None = None) -> TarefaFechamento:
    if t.estado == "CONCLUIDA":
        raise RegraNegocio("Tarefa já concluída")
    if len((evidencia or "").strip()) < 5:
        raise RegraNegocio("Registre a evidência da conclusão (documento, protocolo ou relato com 5+ caracteres)")
    if t.depende_de_id:
        dep = db.get(TarefaFechamento, t.depende_de_id)
        if dep and dep.estado != "CONCLUIDA":
            raise RegraNegocio(f"A tarefa '{dep.tarefa}' precisa ser concluída antes")
    t.estado, t.evidencia, t.concluida_em, t.concluida_por_id = "CONCLUIDA", evidencia.strip(), data or date.today(), usuario_id
    db.flush()
    return t


def passos_obrigatorios(db: Session, coligada_id: int, competencia: str) -> list[dict]:
    """Formato dos passos do checklist: só as obrigatórias entram na conta do 'pronto'."""
    saida = []
    for t in db.scalars(select(TarefaFechamento).where(
            TarefaFechamento.coligada_id == coligada_id, TarefaFechamento.competencia == competencia,
            TarefaFechamento.obrigatoria.is_(True)).order_by(TarefaFechamento.prazo)):
        saida.append({"codigo": f"TAREFA_{t.id}", "descricao": f"Tarefa manual: {t.tarefa}", "ok": t.estado == "CONCLUIDA",
                      "detalhe": f"concluída em {t.concluida_em:%d/%m/%Y}" if t.estado == "CONCLUIDA"
                      else f"aberta, prazo {t.prazo:%d/%m/%Y}", "link": "/contabil/fechamento"})
    return saida


def painel(db: Session, coligada_id: int, competencia: str) -> dict:
    itens = listar(db, coligada_id, competencia)
    total = len(itens)
    feitas = sum(1 for i in itens if i["estado"] == "CONCLUIDA")
    return {"competencia": competencia, "total": total, "concluidas": feitas,
            "atrasadas": sum(1 for i in itens if i["atrasada"]),
            "percentual": round(100 * feitas / total, 1) if total else 100.0, "tarefas": itens}


def avisar_atrasos(db: Session, hoje: date | None = None) -> int:
    """Avisa o responsável de cada tarefa atrasada, uma vez (chave por tarefa)."""
    from app.modules.workflow.notificacoes import notificar
    hoje = hoje or date.today()
    n = 0
    for t in db.scalars(select(TarefaFechamento).where(TarefaFechamento.estado == "ABERTA",
                                                      TarefaFechamento.prazo < hoje)):
        if notificar(db, t.responsavel_id, "FECHAMENTO", f"Tarefa de fechamento atrasada: {t.tarefa}",
                     f"Competência {t.competencia}, prazo {t.prazo:%d/%m/%Y}.", "/contabil/fechamento",
                     chave=f"ctb-tarefa-atraso-{t.id}"):
            n += 1
    return n
