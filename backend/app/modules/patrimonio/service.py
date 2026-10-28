"""Depreciação, amortização e exaustão mensais e baixa de bens.

Sem plano próprio, o bem deprecia pela taxa anual (do bem ou do grupo), linear e pro rata nos dias do primeiro
mês. Com plano (`pat_planos`), vale o método do plano: linear pela vida útil restante (revisões de valor e de vida
útil são prospectivas), soma dos dígitos ou unidades apontadas no mês (exaustão / uso), na periodicidade do plano
(trimestral e anual lançam no último mês do período).

O valor bruto do bem é a aquisição mais os deltas do histórico de valor (benfeitoria, reavaliação, redução ao
valor recuperável); a depreciação acumulada soma o cálculo mensal e o saldo inicial importado.
"""
from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q, ultimo_dia_mes
from app.modules.contabil import service as contabil
from app.modules.contabil.service import PartidaDados
from app.modules.patrimonio.models import Bem, CalculoDepreciacao, Depreciacao
from app.modules.patrimonio.models_gestao import ApontamentoUso, HistoricoValor, PlanoDepreciacao, SaldoInicialBem

ORIGEM_CALC, ORIGEM_BAIXA = "DEPRECIACAO", "BAIXA_BEM"
TIPOS_DELTA = ("BENFEITORIA", "REAVALIACAO", "IMPAIRMENT", "REVERSAO_IMPAIRMENT")
MESES_PERIODO = {"MENSAL": 1, "TRIMESTRAL": 3, "ANUAL": 12}


def saldo_inicial(db: Session, bem_id: int, ate: date | None = None) -> Decimal:
    s = db.get(SaldoInicialBem, bem_id)
    if s is None or (ate is not None and s.data_corte > ate):
        return ZERO
    return s.depreciacao_acumulada


def depreciacao_acumulada(db: Session, bem_id: int, ate: date | None = None) -> Decimal:
    st = select(func.coalesce(func.sum(Depreciacao.valor), 0)).where(Depreciacao.bem_id == bem_id)
    if ate is not None:
        st = st.where((Depreciacao.ano * 100 + Depreciacao.mes) <= ate.year * 100 + ate.month)
    return q(Decimal(db.scalar(st)) + saldo_inicial(db, bem_id, ate))


def valor_bruto(db: Session, bem: Bem, ate: date | None = None) -> Decimal:
    st = select(func.coalesce(func.sum(HistoricoValor.delta), 0)).where(
        HistoricoValor.bem_id == bem.id, HistoricoValor.tipo.in_(TIPOS_DELTA))
    if ate is not None:
        st = st.where(HistoricoValor.data <= ate)
    return q(bem.valor_aquisicao + Decimal(db.scalar(st)))


def valor_contabil(db: Session, bem: Bem, ate: date | None = None) -> Decimal:
    return q(valor_bruto(db, bem, ate) - depreciacao_acumulada(db, bem.id, ate))


def plano_ativo(db: Session, bem_id: int) -> PlanoDepreciacao | None:
    return db.scalar(select(PlanoDepreciacao).where(PlanoDepreciacao.bem_id == bem_id,
                                                    PlanoDepreciacao.status == "ATIVO"))


def residual(db: Session, bem: Bem) -> Decimal:
    plano = plano_ativo(db, bem.id)
    return plano.valor_residual if plano else bem.valor_residual


def _meses(inicio: date, ano: int, mes: int) -> int:
    """Meses decorridos do mês de início até o mês informado (0 no próprio mês de início)."""
    return (ano * 12 + mes) - (inicio.year * 12 + inicio.month)


def _pro_rata(cota: Decimal, inicio: date, ano: int, mes: int) -> Decimal:
    if (inicio.year, inicio.month) == (ano, mes):
        fim = ultimo_dia_mes(ano, mes)
        return cota * (fim.day - inicio.day + 1) / fim.day
    return cota


def _cota_plano(db: Session, bem: Bem, plano: PlanoDepreciacao, ano: int, mes: int, acumulada: Decimal,
                bruto: Decimal) -> Decimal:
    base = bruto - plano.valor_residual
    restante = base - acumulada
    if restante <= 0 or plano.data_inicio > ultimo_dia_mes(ano, mes):
        return ZERO
    decorridos = _meses(plano.data_inicio, ano, mes)
    if plano.metodo == "UNIDADES":
        apontado = db.scalar(select(ApontamentoUso.unidades).where(
            ApontamentoUso.bem_id == bem.id, ApontamentoUso.ano == ano, ApontamentoUso.mes == mes)) or ZERO
        if not apontado or not plano.unidades_totais:
            return ZERO
        anteriores = Decimal(db.scalar(select(func.coalesce(func.sum(ApontamentoUso.unidades), 0)).where(
            ApontamentoUso.bem_id == bem.id, (ApontamentoUso.ano * 100 + ApontamentoUso.mes) < ano * 100 + mes)))
        disponiveis = plano.unidades_totais - anteriores
        cota = restante if apontado >= disponiveis else restante * apontado / disponiveis
    elif plano.metodo == "SOMA_DIGITOS":
        n = plano.vida_util_meses
        k = decorridos + 1
        cota = restante if k >= n else base * (n - k + 1) / (Decimal(n * (n + 1)) / 2)
        cota = _pro_rata(cota, plano.data_inicio, ano, mes)
    else:  # LINEAR pela vida útil restante
        meses_restantes = plano.vida_util_meses - decorridos
        cota = restante if meses_restantes <= 1 else restante / meses_restantes
        cota = _pro_rata(cota, plano.data_inicio, ano, mes)
    return max(ZERO, min(q(cota), q(restante)))


def cota_mensal(db: Session, bem: Bem, ano: int, mes: int, acumulada: Decimal) -> Decimal:
    """Cota de um mês (sem periodicidade)."""
    if bem.status != "ATIVO":
        return ZERO
    bruto = valor_bruto(db, bem, ultimo_dia_mes(ano, mes))
    plano = plano_ativo(db, bem.id)
    if plano is not None:
        return _cota_plano(db, bem, plano, ano, mes, acumulada, bruto)
    inicio = bem.data_inicio_depreciacao
    if inicio > ultimo_dia_mes(ano, mes):
        return ZERO
    depreciavel = bruto - bem.valor_residual
    cota = _pro_rata(depreciavel * bem.taxa / 100 / 12, inicio, ano, mes)
    return max(ZERO, min(q(cota), q(depreciavel - acumulada)))


def cota_periodo(db: Session, bem: Bem, ano: int, mes: int, acumulada: Decimal) -> Decimal:
    """Valor a lançar no mês: na periodicidade do plano, soma as cotas do período no último mês dele."""
    plano = plano_ativo(db, bem.id)
    meses = MESES_PERIODO.get(plano.periodicidade, 1) if plano else 1
    if meses == 1:
        return cota_mensal(db, bem, ano, mes, acumulada)
    if mes % meses:
        return ZERO
    total = ZERO
    for m in range(mes - meses + 1, mes + 1):
        valor = cota_mensal(db, bem, ano, m, acumulada + total)
        total += valor
    return q(total)


def contas_depreciacao(db: Session, bem: Bem) -> tuple[int | None, int | None]:
    plano = plano_ativo(db, bem.id)
    despesa = (plano.conta_despesa_id if plano else None) or bem.grupo.conta_despesa_id
    acumulada = (plano.conta_acumulada_id if plano else None) or bem.grupo.conta_depreciacao_acumulada_id
    return despesa, acumulada


def projetar(db: Session, bem: Bem, meses: int = 600) -> list[dict]:
    """Parcelas do plano: realizadas (com o lançamento do cálculo) e projetadas até o fim da vida útil."""
    realizadas = {(d.ano, d.mes): d for d in db.scalars(select(Depreciacao).where(Depreciacao.bem_id == bem.id))}
    plano = plano_ativo(db, bem.id)
    inicio = plano.data_inicio if plano else bem.data_inicio_depreciacao
    acumulada = saldo_inicial(db, bem.id)
    ano, mes = inicio.year, inicio.month
    si = db.get(SaldoInicialBem, bem.id)
    if si is not None:  # importado: projeta a partir do mês seguinte à data de corte
        ano, mes = (si.data_corte.year + si.data_corte.month // 12, si.data_corte.month % 12 + 1)
    linhas = []
    base = valor_bruto(db, bem) - residual(db, bem)
    for _ in range(meses):
        if (ano, mes) in realizadas:
            d = realizadas[(ano, mes)]
            valor, situacao = d.valor, "REALIZADA"
            lanc = _lancamento_calculo(db, d.calculo_id)
        elif bem.status != "ATIVO" or acumulada >= base:
            break
        else:
            valor, situacao, lanc = cota_periodo(db, bem, ano, mes, acumulada), "PROJETADA", None
        acumulada += valor
        if valor:
            linhas.append({"competencia": f"{ano}-{mes:02d}", "valor": q(valor), "acumulado": q(acumulada),
                           "situacao": situacao, "lancamento_contabil": lanc})
        ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
    return linhas


def _lancamento_calculo(db: Session, calculo_id: int) -> int | None:
    from app.modules.contabil.models import Lancamento
    return db.scalar(select(Lancamento.numero).where(Lancamento.origem == ORIGEM_CALC,
                                                     Lancamento.origem_id == calculo_id).limit(1))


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
    por_conta: dict[tuple, Decimal] = defaultdict(lambda: ZERO)
    total = ZERO
    for bem in db.scalars(select(Bem).where(Bem.filial_id == filial_id, Bem.status == "ATIVO")):
        si = db.get(SaldoInicialBem, bem.id)
        if si is not None and (si.data_corte.year, si.data_corte.month) >= (ano, mes):
            continue  # competência já coberta pelo saldo importado
        valor = cota_periodo(db, bem, ano, mes, depreciacao_acumulada(db, bem.id))
        if valor <= 0:
            continue
        db.add(Depreciacao(bem_id=bem.id, calculo_id=calc.id, ano=ano, mes=mes, valor=valor))
        despesa, acumulada = contas_depreciacao(db, bem)
        if despesa and acumulada:
            natureza = plano.natureza if (plano := plano_ativo(db, bem.id)) else "DEPRECIACAO"
            por_conta[(despesa, acumulada, bem.centro_custo_id, natureza)] += valor
        total += valor
    calc.valor_total = q(total)
    partidas = []
    for (despesa, acumulada, cc, natureza), valor in por_conta.items():
        rotulo = {"AMORTIZACAO": "Amortização", "EXAUSTAO": "Exaustão"}.get(natureza, "Depreciação")
        partidas += [PartidaDados(despesa, "D", valor, centro_custo_id=cc, historico=f"{rotulo} {mes:02d}/{ano}"),
                     PartidaDados(acumulada, "C", valor)]
    contabil.lancar(db, filial_id=filial_id, data=ultimo_dia_mes(ano, mes), partidas=partidas,
                    historico=f"Depreciação, amortização e exaustão {mes:02d}/{ano}", origem=ORIGEM_CALC,
                    origem_id=calc.id)
    db.flush()
    return calc


def ultimo_calculo(db: Session, filial_id: int) -> CalculoDepreciacao | None:
    return db.scalar(select(CalculoDepreciacao).where(CalculoDepreciacao.filial_id == filial_id)
                     .order_by(CalculoDepreciacao.ano.desc(), CalculoDepreciacao.mes.desc()).limit(1))


def estornar_calculo(db: Session, filial_id: int) -> None:
    ultimo = ultimo_calculo(db, filial_id)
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


def preview_baixa(db: Session, bem: Bem, valor_venda: Decimal) -> dict:
    acumulada = depreciacao_acumulada(db, bem.id)
    bruto = valor_bruto(db, bem)
    liquido = q(bruto - acumulada)
    return {"valor_bruto": bruto, "valor_contabil": liquido, "depreciacao_acumulada": q(acumulada),
            "resultado": q(valor_venda - liquido)}


def baixar(db: Session, bem: Bem, data: date, valor_venda: Decimal, motivo: str) -> dict:
    if bem.status != "ATIVO":
        raise RegraNegocio("Bem já baixado")
    if data < bem.data_aquisicao:
        raise RegraNegocio("Data da baixa anterior à aquisição")
    posterior = db.scalar(select(func.count()).select_from(Depreciacao).where(
        Depreciacao.bem_id == bem.id, (Depreciacao.ano * 100 + Depreciacao.mes) > data.year * 100 + data.month))
    if posterior:
        raise RegraNegocio("Bem possui depreciação calculada após a data da baixa; estorne o cálculo")
    r = preview_baixa(db, bem, valor_venda)
    acumulada, bruto, valor_contabil_ = r["depreciacao_acumulada"], r["valor_bruto"], r["valor_contabil"]
    bem.status, bem.data_baixa, bem.valor_venda, bem.motivo_baixa = "BAIXADO", data, valor_venda, motivo
    g = bem.grupo
    if g.conta_ativo_id:
        custo_baixa = contabil.conta_parametro(db, g.coligada_id, "CUSTO_BAIXA_ATIVO")
        if custo_baixa is None and valor_contabil_ > 0:
            raise RegraNegocio("Configure o parâmetro contábil CUSTO_BAIXA_ATIVO")
        _, conta_acumulada = contas_depreciacao(db, bem)
        partidas = [PartidaDados(g.conta_ativo_id, "C", bruto)]
        if acumulada:
            partidas.append(PartidaDados(conta_acumulada, "D", acumulada))
        if valor_contabil_:
            partidas.append(PartidaDados(custo_baixa, "D", valor_contabil_))
        contabil.lancar(db, filial_id=bem.filial_id, data=data, partidas=partidas, origem=ORIGEM_BAIXA,
                        origem_id=bem.id, historico=f"Baixa do bem {bem.plaqueta} - {bem.descricao}")
    db.flush()
    return {"valor_contabil": valor_contabil_, "depreciacao_acumulada": acumulada,
            "resultado": q(valor_venda - valor_contabil_)}


def estornar_baixa(db: Session, bem: Bem) -> None:
    if bem.status != "BAIXADO":
        raise RegraNegocio("Bem não está baixado")
    contabil.estornar_origem(db, ORIGEM_BAIXA, bem.id)
    bem.status, bem.data_baixa, bem.valor_venda, bem.motivo_baixa = "ATIVO", None, None, None
    db.flush()
