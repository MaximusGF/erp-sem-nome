"""Atribuição das ações manuais da régua ao cobrador (V10 AUT-048) e defasagem de saldo da posição (V10-FIN-05).

Arquivo próprio para não conflitar com a fila manual ordenada por score (pacote E): aqui só se acrescenta
responsável/prazo/conclusão por cima de `service.fila_manual`."""
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.core.models import Usuario
from app.modules.financeiro.models import ContaBancaria
from app.modules.tesouraria import service
from app.modules.tesouraria.models import AtribuicaoCobranca, ExecucaoRegua


def fila_atribuida(db: Session, responsavel_id: int | None = None, incluir_concluidas: bool = False,
                   hoje: date | None = None) -> list[dict]:
    """A fila manual (já ordenada por prioridade) com responsável, prazo e atraso da tarefa."""
    hoje = hoje or date.today()
    atrib = {a.execucao_id: a for a in db.scalars(select(AtribuicaoCobranca))}
    saida = []
    for item in service.fila_manual(db):
        a = atrib.get(item["execucao_id"])
        if a and a.concluida_em and not incluir_concluidas:
            continue
        if responsavel_id is not None and (not a or a.responsavel_id != responsavel_id):
            continue
        item.update({"responsavel_id": a.responsavel_id if a else None, "prazo": a.prazo if a else None,
                     "concluida_em": a.concluida_em if a else None,
                     "tarefa_atrasada": bool(a and not a.concluida_em and a.prazo < hoje)})
        saida.append(item)
    return saida


def atribuir(db: Session, execucao_id: int, responsavel_id: int, prazo: date, por_id: int | None,
             hoje: date | None = None) -> AtribuicaoCobranca:
    hoje = hoje or date.today()
    if db.get(ExecucaoRegua, execucao_id) is None:
        raise RegraNegocio("Ação da fila não encontrada")
    if db.get(Usuario, responsavel_id) is None:
        raise RegraNegocio("Cobrador não encontrado")
    if prazo < hoje:
        raise RegraNegocio("O prazo não pode estar no passado")
    a = db.scalar(select(AtribuicaoCobranca).where(AtribuicaoCobranca.execucao_id == execucao_id))
    if a and a.concluida_em:
        raise RegraNegocio("Ação já concluída")
    if a is None:
        a = AtribuicaoCobranca(execucao_id=execucao_id, responsavel_id=responsavel_id, prazo=prazo)
        db.add(a)
    a.responsavel_id, a.prazo, a.atribuida_por_id = responsavel_id, prazo, por_id
    db.flush()
    return a


def concluir(db: Session, execucao_id: int, resultado: str, hoje: date | None = None) -> AtribuicaoCobranca:
    a = db.scalar(select(AtribuicaoCobranca).where(AtribuicaoCobranca.execucao_id == execucao_id))
    if a is None:
        raise RegraNegocio("A ação ainda não foi atribuída a um cobrador")
    if a.concluida_em:
        raise RegraNegocio("Ação já concluída")
    a.concluida_em, a.resultado = hoje or date.today(), resultado
    db.flush()
    return a


# ---- V10-FIN-05: saldo velho é avisado -------------------------------------------------------------------

DIAS_UTEIS_DEFASAGEM = 3


def dias_uteis_entre(inicio: date, fim: date) -> int:
    n, d = 0, inicio
    while d < fim:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n += 1
    return n


def fontes_das_contas(db: Session, coligada_id: int, data: date, limite_uteis: int = DIAS_UTEIS_DEFASAGEM) -> list[dict]:
    """Por conta: data do último extrato/sincronização e se está DEFASADA (> `limite_uteis` dias úteis)."""
    from app.modules.bancario.models import ExtratoImportado
    from app.modules.bancario.openfinance_models import ContaOpenFinance
    contas = db.scalars(select(ContaBancaria).where(ContaBancaria.coligada_id == coligada_id, ContaBancaria.ativa)).all()
    saida = []
    for c in contas:
        base = {"conta_id": c.id, "conta": c.descricao}
        if c.tipo == "CAIXA":
            saida.append({**base, "fonte": "CAIXA", "fonte_data": None, "dias_uteis_sem_fonte": 0, "defasada": False,
                          "aviso": None})
            continue
        extrato = db.scalar(select(func.max(func.coalesce(ExtratoImportado.fim, func.date(ExtratoImportado.criado_em))))
                            .where(ExtratoImportado.conta_bancaria_id == c.id))
        if isinstance(extrato, str):
            extrato = date.fromisoformat(extrato[:10])
        of = db.scalar(select(func.max(ContaOpenFinance.sincronizado_ate)).where(ContaOpenFinance.conta_bancaria_id == c.id))
        cand = [x for x in ((extrato, "EXTRATO"), (of, "OPEN_FINANCE")) if x[0]]
        ultima, origem = max(cand, default=(None, None))
        if ultima is None:
            saida.append({**base, "fonte": None, "fonte_data": None, "dias_uteis_sem_fonte": None, "defasada": True,
                          "aviso": f"{c.descricao}: nenhum extrato ou sincronização recebido; o saldo é só o do ERP"})
            continue
        atraso = dias_uteis_entre(ultima, data)
        defasada = atraso > limite_uteis
        saida.append({**base, "fonte": origem, "fonte_data": ultima, "dias_uteis_sem_fonte": atraso, "defasada": defasada,
                      "aviso": f"{c.descricao}: último extrato/sincronização em {ultima:%d/%m/%Y} ({atraso} dias úteis)"
                      if defasada else None})
    return saida


def anexar_fontes_posicao(db: Session, coligada_id: int, resultado: dict, data: date, limite_uteis: int) -> dict:
    fontes = {f["conta_id"]: f for f in fontes_das_contas(db, coligada_id, data, limite_uteis)}
    for linha in resultado["contas"]:
        f = fontes.get(linha["conta_id"])
        if f:
            linha.update({k: v for k, v in f.items() if k not in ("conta_id", "conta")})
    resultado["contas_defasadas"] = sum(1 for l in resultado["contas"] if l.get("defasada"))
    resultado["avisos"] = [l["aviso"] for l in resultado["contas"] if l.get("aviso")]
    resultado["limite_dias_uteis"] = limite_uteis
    return resultado


def anexar_fontes_fluxo(db: Session, coligada_id: int, resultado: dict, limite_uteis: int) -> dict:
    hoje = date.today()
    fontes = fontes_das_contas(db, coligada_id, hoje, limite_uteis)
    resultado["fonte_saldo_em"] = hoje
    resultado["fontes"] = fontes
    resultado["avisos"] = [f["aviso"] for f in fontes if f["aviso"]]
    return resultado
