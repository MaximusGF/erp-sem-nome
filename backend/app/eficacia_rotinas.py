"""Eficácia das rotinas agendadas (V10 AUT-075): itens processados, exceções e minutos poupados por execução.

Cada rotina pode informar a quantidade exata com `medir(itens, excecoes)` (variável de contexto, zerada a cada
execução). Sem isso, a quantidade é lida do texto do resultado ("3 OS geradas" = 3 itens; números seguidos de
erro/falha/esgotada contam como exceção). Execução que levanta exceção conta 1 exceção.
Minutos poupados = itens x tempo padrão da rotina (adm_tarefas.minutos_padrao_item); a linha de base mensal
(adm_tarefas.linha_base_minutos_mes) é informada pelo gestor para comparar."""
import re
from contextvars import ContextVar
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

_medida: ContextVar[dict | None] = ContextVar("medida_rotina", default=None)
_EXCECAO = re.compile(r"(\d+)\s+(?:com\s+)?(?:erro|falha|exce|esgotad)", re.I)
_NUMERO = re.compile(r"(?<![\w./-])(\d+)(?![\w./:-])")


def iniciar() -> None:
    _medida.set(None)


def medir(itens: int, excecoes: int = 0) -> None:
    """A rotina informa a quantidade exata processada (substitui a leitura do texto)."""
    _medida.set({"itens": max(int(itens), 0), "excecoes": max(int(excecoes), 0)})


def contar(resultado: str | None) -> tuple[int, int]:
    medida = _medida.get()
    if medida is not None:
        return medida["itens"], medida["excecoes"]
    texto = resultado or ""
    excecoes = sum(int(n) for n in _EXCECAO.findall(texto))
    total = sum(int(n) for n in _NUMERO.findall(texto))
    return max(total - excecoes, 0), excecoes


def registrar(db: Session, execucao, nome: str, resultado: str | None, falhou: bool) -> None:
    from app.modules.administracao.models import TarefaAgendada
    if falhou:
        itens, excecoes = 0, 1
    else:
        itens, excecoes = contar(resultado)
    cfg = db.scalar(select(TarefaAgendada).where(TarefaAgendada.nome_job == nome))
    padrao = Decimal(str(cfg.minutos_padrao_item or 0)) if cfg else Decimal(0)
    execucao.itens_processados, execucao.excecoes = itens, excecoes
    execucao.minutos_poupados = float(padrao * itens)
    _medida.set(None)


def configurar(db: Session, nome: str, minutos_padrao_item: float, linha_base_minutos_mes: int | None) -> dict:
    from app import agendador
    from app.common import RegraNegocio
    from app.modules.administracao.models import TarefaAgendada
    if nome not in agendador.ROTINAS:
        raise RegraNegocio("Rotina desconhecida")
    if minutos_padrao_item < 0:
        raise RegraNegocio("O tempo padrão por item não pode ser negativo")
    t = db.scalar(select(TarefaAgendada).where(TarefaAgendada.nome_job == nome))
    if t is None:
        t = TarefaAgendada(nome_job=nome, cron="", habilitado=True)  # cron vazio = a cada rodada, como as sem configuração
        db.add(t)
    t.minutos_padrao_item, t.linha_base_minutos_mes = minutos_padrao_item, linha_base_minutos_mes
    db.flush()
    return {"rotina": nome, "minutos_padrao_item": t.minutos_padrao_item,
            "linha_base_minutos_mes": t.linha_base_minutos_mes}


def painel(db: Session, dias: int = 30) -> list[dict]:
    from app import agendador
    from app.modules.administracao.models import TarefaAgendada
    from app.modules.workflow.models import ExecucaoRotina
    desde = datetime.now() - timedelta(days=dias)
    por_rotina = {r.rotina: r for r in db.execute(
        select(ExecucaoRotina.rotina.label("rotina"), func.count().label("execucoes"),
               func.coalesce(func.sum(ExecucaoRotina.itens_processados), 0).label("itens"),
               func.coalesce(func.sum(ExecucaoRotina.excecoes), 0).label("excecoes"),
               func.coalesce(func.sum(ExecucaoRotina.minutos_poupados), 0).label("minutos"),
               func.coalesce(func.sum(case((ExecucaoRotina.sucesso.is_(False), 1), else_=0)), 0).label("falhas"))
        .where(ExecucaoRotina.inicio >= desde).group_by(ExecucaoRotina.rotina))}
    cfgs = {t.nome_job: t for t in db.scalars(select(TarefaAgendada))}
    saida = []
    for nome, (descricao, _f) in agendador.ROTINAS.items():
        r, cfg = por_rotina.get(nome), cfgs.get(nome)
        itens, exc = int(r.itens) if r else 0, int(r.excecoes) if r else 0
        minutos = float(r.minutos) if r else 0.0
        base = cfg.linha_base_minutos_mes if cfg else None
        saida.append({
            "rotina": nome, "descricao": descricao, "dias": dias, "execucoes": r.execucoes if r else 0,
            "falhas": int(r.falhas) if r else 0, "itens_processados": itens, "excecoes": exc,
            "taxa_excecao": round(100 * exc / (itens + exc), 1) if itens + exc else 0.0,
            "minutos_poupados": minutos, "minutos_padrao_item": cfg.minutos_padrao_item if cfg else None,
            "linha_base_minutos_mes": base,
            "cobertura_linha_base": round(100 * minutos / (base * dias / 30), 1) if base else None})
    return sorted(saida, key=lambda x: -x["minutos_poupados"])
