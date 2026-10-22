"""Depreciação linear mensal (pro rata nos dias do primeiro mês) e baixa de bens."""
from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q, ultimo_dia_mes
from app.modules.contabil import service as contabil
from app.modules.contabil.service import PartidaDados
from app.modules.patrimonio.models import Bem, CalculoDepreciacao, Depreciacao

ORIGEM_CALC, ORIGEM_BAIXA = "DEPRECIACAO", "BAIXA_BEM"


def depreciacao_acumulada(db: Session, bem_id: int) -> Decimal:
    return Decimal(db.scalar(select(func.coalesce(func.sum(Depreciacao.valor), 0))
                             .where(Depreciacao.bem_id == bem_id)))


def cota_mensal(bem: Bem, ano: int, mes: int, acumulada: Decimal) -> Decimal:
    inicio = bem.data_inicio_depreciacao
    fim_mes = ultimo_dia_mes(ano, mes)
    if bem.status != "ATIVO" or inicio > fim_mes:
        return ZERO
    depreciavel = bem.valor_aquisicao - bem.valor_residual
    cota = depreciavel * bem.taxa / 100 / 12
    if (inicio.year, inicio.month) == (ano, mes):  # pro rata dos dias de uso no primeiro mês
        cota = cota * (fim_mes.day - inicio.day + 1) / fim_mes.day
    return max(ZERO, min(q(cota), q(depreciavel - acumulada)))


def calcular(db: Session, filial_id: int, ano: int, mes: int) -> CalculoDepreciacao:
    ultimo = db.scalar(select(CalculoDepreciacao).where(CalculoDepreciacao.filial_id == filial_id)
                       .order_by(CalculoDepreciacao.ano.desc(), CalculoDepreciacao.mes.desc()).limit(1))
    if ultimo:
        esperado = (ultimo.ano + (ultimo.mes // 12), ultimo.mes % 12 + 1)
        if (ano, mes) != esperado:
            raise RegraNegocio(f"Cálculo deve ser sequencial: próximo mês é {esperado[1]:02d}/{esperado[0]}")
    calc = CalculoDepreciacao(filial_id=filial_id, ano=ano, mes=mes, valor_total=ZERO)
    db.add(calc)
    db.flush()
    por_grupo: dict[int, list] = defaultdict(lambda: [None, ZERO])
    total = ZERO
    for bem in db.scalars(select(Bem).where(Bem.filial_id == filial_id, Bem.status == "ATIVO")):
        valor = cota_mensal(bem, ano, mes, depreciacao_acumulada(db, bem.id))
        if valor <= 0:
            continue
        db.add(Depreciacao(bem_id=bem.id, calculo_id=calc.id, ano=ano, mes=mes, valor=valor))
        por_grupo[bem.grupo_id][0] = bem.grupo
        por_grupo[bem.grupo_id][1] += valor
        total += valor
    calc.valor_total = q(total)
    partidas = []
    for grupo, valor in por_grupo.values():
        if grupo.conta_despesa_id and grupo.conta_depreciacao_acumulada_id:
            partidas += [PartidaDados(grupo.conta_despesa_id, "D", valor, historico=f"Depreciação {grupo.descricao}"),
                         PartidaDados(grupo.conta_depreciacao_acumulada_id, "C", valor)]
    contabil.lancar(db, filial_id=filial_id, data=ultimo_dia_mes(ano, mes), partidas=partidas,
                    historico=f"Depreciação do mês {mes:02d}/{ano}", origem=ORIGEM_CALC, origem_id=calc.id)
    db.flush()
    return calc


def estornar_calculo(db: Session, filial_id: int) -> None:
    ultimo = db.scalar(select(CalculoDepreciacao).where(CalculoDepreciacao.filial_id == filial_id)
                       .order_by(CalculoDepreciacao.ano.desc(), CalculoDepreciacao.mes.desc()).limit(1))
    if ultimo is None:
        raise RegraNegocio("Não há cálculo de depreciação para estornar")
    baixados = db.scalar(select(func.count()).select_from(Bem).where(
        Bem.filial_id == filial_id, Bem.status == "BAIXADO",
        Bem.data_baixa >= date(ultimo.ano, ultimo.mes, 1)))
    if baixados:
        raise RegraNegocio("Há bens baixados no período; estorne as baixas antes")
    contabil.estornar_origem(db, ORIGEM_CALC, ultimo.id)
    db.execute(Depreciacao.__table__.delete().where(Depreciacao.calculo_id == ultimo.id))
    db.delete(ultimo)
    db.flush()


def baixar(db: Session, bem: Bem, data: date, valor_venda: Decimal, motivo: str) -> dict:
    if bem.status != "ATIVO":
        raise RegraNegocio("Bem já baixado")
    if data < bem.data_aquisicao:
        raise RegraNegocio("Data da baixa anterior à aquisição")
    posterior = db.scalar(select(func.count()).select_from(Depreciacao).where(
        Depreciacao.bem_id == bem.id, (Depreciacao.ano * 100 + Depreciacao.mes) > data.year * 100 + data.month))
    if posterior:
        raise RegraNegocio("Bem possui depreciação calculada após a data da baixa; estorne o cálculo")
    acumulada = depreciacao_acumulada(db, bem.id)
    valor_contabil = q(bem.valor_aquisicao - acumulada)
    bem.status, bem.data_baixa, bem.valor_venda, bem.motivo_baixa = "BAIXADO", data, valor_venda, motivo
    g = bem.grupo
    if g.conta_ativo_id:
        custo_baixa = contabil.conta_parametro(db, g.coligada_id, "CUSTO_BAIXA_ATIVO")
        if custo_baixa is None and valor_contabil > 0:
            raise RegraNegocio("Configure o parâmetro contábil CUSTO_BAIXA_ATIVO")
        partidas = [PartidaDados(g.conta_ativo_id, "C", bem.valor_aquisicao)]
        if acumulada:
            partidas.append(PartidaDados(g.conta_depreciacao_acumulada_id, "D", acumulada))
        if valor_contabil:
            partidas.append(PartidaDados(custo_baixa, "D", valor_contabil))
        contabil.lancar(db, filial_id=bem.filial_id, data=data, partidas=partidas, origem=ORIGEM_BAIXA,
                        origem_id=bem.id, historico=f"Baixa do bem {bem.plaqueta} - {bem.descricao}")
    db.flush()
    return {"valor_contabil": valor_contabil, "depreciacao_acumulada": q(acumulada),
            "resultado": q(valor_venda - valor_contabil)}


def estornar_baixa(db: Session, bem: Bem) -> None:
    if bem.status != "BAIXADO":
        raise RegraNegocio("Bem não está baixado")
    contabil.estornar_origem(db, ORIGEM_BAIXA, bem.id)
    bem.status, bem.data_baixa, bem.valor_venda, bem.motivo_baixa = "ATIVO", None, None, None
    db.flush()
