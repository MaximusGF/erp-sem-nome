"""Regras da gestão financeira complementar. Não faz commit; o router decide.

Tudo que mexe em saldo passa pelo `financeiro.service` (títulos, baixas, compensações, movimentos):
este módulo só decide *quando* e *quanto*.
"""
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, dividir, q
from app.modules.cadastros.models import Parceiro
from app.modules.core.models import Usuario
from app.modules.financeiro import service as financeiro
from app.modules.financeiro.models import (
    PAGAR, PENDENTES, RECEBER, Acordo, Baixa, ContaBancaria, MovimentoBancario, Titulo,
)
from app.modules.financeiro.schemas import BaixaIn, MovimentoIn, TituloIn, TransferenciaIn
from app.modules.financeiro_gestao.models import (
    ABERTA, APROVADA, ATIVO, CANCELADA, CANCELADO, ENCERRADA, ENVIADA, LIQUIDADO, PAGA, PERIODICIDADES, PROGRAMADA,
    REPROVADA, SUBSTITUIDA, EncontroContas, Emprestimo, ItemPrestacao, SolicitacaoAprovacao, OcorrenciaCobranca, PagamentoRecorrente, PrestacaoContas,
    ProgramacaoPagamento,
)

ZERO = Decimal(0)
FAIXAS_AGING = [("a_vencer", None, 0), ("1_30", 1, 30), ("31_60", 31, 60), ("61_90", 61, 90),
                ("91_180", 91, 180), ("acima_180", 181, None)]


def _titulo(db: Session, titulo_id: int, filiais: list[int], tipo: str | None = None) -> Titulo:
    t = db.get(Titulo, titulo_id)
    if t is None or t.filial_id not in filiais:
        raise RegraNegocio("Título não encontrado nas filiais permitidas")
    if tipo and t.tipo != tipo:
        raise RegraNegocio(f"Esta operação é só para títulos a {tipo.lower()}")
    return t


# ---- Programação de pagamentos (ERP-0096) ----------------------------------------------

def programado_ativo(db: Session, titulo_id: int, exceto_id: int | None = None) -> Decimal:
    filtro = [ProgramacaoPagamento.titulo_id == titulo_id, ProgramacaoPagamento.estado == PROGRAMADA]
    if exceto_id:
        filtro.append(ProgramacaoPagamento.id != exceto_id)
    return Decimal(db.scalar(select(func.coalesce(func.sum(ProgramacaoPagamento.valor), 0)).where(*filtro)) or 0)


def programar(db: Session, *, titulo: Titulo, conta_bancaria_id: int, data_programada: date, valor: Decimal | None,
              forma_pagamento: str, usuario_id: int | None, hoje: date | None = None, prioridade: int = 3,
              versao: int = 1, exceto_id: int | None = None) -> ProgramacaoPagamento:
    hoje = hoje or date.today()
    if titulo.tipo != PAGAR:
        raise RegraNegocio("Só títulos a pagar entram na programação de pagamentos")
    if titulo.status not in PENDENTES:
        raise RegraNegocio(f"Título {titulo.status.lower()} não pode ser programado")
    if titulo.parceiro.bloqueado:
        raise RegraNegocio("Fornecedor bloqueado: libere o cadastro antes de programar o pagamento")
    from app.modules.cadastros.mestres import fornecedor_apto
    fornecedor_apto(db, titulo.parceiro, "PAGAMENTO")  # bloqueio de pagamento da homologação do fornecedor
    if data_programada < hoje:
        raise RegraNegocio("Data programada no passado")
    coligada_id = financeiro.coligada_de(db, titulo.filial_id)
    conta = db.get(ContaBancaria, conta_bancaria_id)
    if conta is None or conta.coligada_id != coligada_id or not conta.ativa:
        raise RegraNegocio("Conta de pagamento inválida para a coligada do título")
    disponivel = q(titulo.saldo - programado_ativo(db, titulo.id, exceto_id))
    valor = q(valor if valor is not None else disponivel)
    if valor <= 0:
        raise RegraNegocio("Título já está todo programado")
    if valor > disponivel:
        raise RegraNegocio(f"Valor maior que o saldo ainda não programado ({disponivel})")
    p = ProgramacaoPagamento(titulo_id=titulo.id, filial_id=titulo.filial_id, conta_bancaria_id=conta.id,
                             data_programada=data_programada, valor=valor, forma_pagamento=forma_pagamento,
                             prioridade=prioridade, estado=PROGRAMADA, versao=versao, usuario_id=usuario_id)
    db.add(p)
    db.flush()
    return p


def reprogramar(db: Session, prog: ProgramacaoPagamento, *, data_programada: date, conta_bancaria_id: int | None,
                valor: Decimal | None, motivo: str, usuario_id: int | None,
                hoje: date | None = None) -> ProgramacaoPagamento:
    """Nova versão da programação; a anterior fica preservada como SUBSTITUIDA."""
    if prog.estado != PROGRAMADA:
        raise RegraNegocio(f"Programação {prog.estado.lower()} não pode ser reprogramada")
    titulo = db.get(Titulo, prog.titulo_id)
    nova = programar(db, titulo=titulo, conta_bancaria_id=conta_bancaria_id or prog.conta_bancaria_id,
                     data_programada=data_programada, valor=valor if valor is not None else prog.valor,
                     forma_pagamento=prog.forma_pagamento, usuario_id=usuario_id, hoje=hoje,
                     prioridade=prog.prioridade, versao=prog.versao + 1, exceto_id=prog.id)
    prog.estado, prog.substituida_por_id, prog.motivo = SUBSTITUIDA, nova.id, motivo[:255]
    db.flush()
    return nova


def cancelar_programacao(prog: ProgramacaoPagamento, motivo: str) -> ProgramacaoPagamento:
    if prog.estado != PROGRAMADA:
        raise RegraNegocio(f"Programação {prog.estado.lower()} não pode ser cancelada")
    prog.estado, prog.motivo = CANCELADA, motivo[:255]
    return prog


def executar_programacao(db: Session, prog: ProgramacaoPagamento, data: date,
                         usuario_id: int | None) -> ProgramacaoPagamento:
    """Paga o valor programado. O título pode ter mudado desde a programação: confere de novo."""
    if prog.estado != PROGRAMADA:
        raise RegraNegocio(f"Programação {prog.estado.lower()} não pode ser executada")
    if data < prog.data_programada:
        raise RegraNegocio("Programação ainda não chegou na data")
    titulo = db.get(Titulo, prog.titulo_id)
    if titulo.status not in PENDENTES:
        raise RegraNegocio(f"Título {titulo.status.lower()}: cancele a programação")
    if prog.valor > titulo.saldo:
        raise RegraNegocio(f"Saldo do título ({titulo.saldo}) menor que o programado; reprograme")
    baixa = financeiro.baixar(db, titulo, BaixaIn(
        conta_bancaria_id=prog.conta_bancaria_id, data=data, forma_pagamento=prog.forma_pagamento,
        valor=prog.valor, historico=f"Programação {prog.id} v{prog.versao}"), usuario_id)
    prog.estado, prog.baixa_id = PAGA, baixa.id
    db.flush()
    return prog


def agenda(db: Session, filiais: list[int], de: date, ate: date) -> list[dict]:
    """Calendário da programação: por dia, o total e os pagamentos, para priorizar o caixa."""
    progs = db.scalars(select(ProgramacaoPagamento).where(
        ProgramacaoPagamento.filial_id.in_(filiais), ProgramacaoPagamento.estado == PROGRAMADA,
        ProgramacaoPagamento.data_programada.between(de, ate))
        .order_by(ProgramacaoPagamento.data_programada, ProgramacaoPagamento.prioridade,
                  ProgramacaoPagamento.id)).all()
    dias: dict[date, dict] = {}
    for p in progs:
        t = db.get(Titulo, p.titulo_id)
        d = dias.setdefault(p.data_programada, {"data": p.data_programada, "total": ZERO, "itens": []})
        d["total"] += p.valor
        d["itens"].append({"programacao_id": p.id, "titulo_id": t.id, "parceiro": t.parceiro.nome,
                           "documento": f"{t.prefixo}{t.numero}/{t.parcela}", "valor": p.valor,
                           "prioridade": p.prioridade,
                           "vencimento": t.vencimento, "conta_bancaria_id": p.conta_bancaria_id})
    return list(dias.values())


# ---- Cobrança e inadimplência (ERP-0105) e aging (ERP-0115) ------------------------------

def registrar_ocorrencia(db: Session, *, titulo: Titulo, tipo: str, descricao: str, data: date,
                         contato: str | None, valor_prometido: Decimal | None, data_promessa: date | None,
                         proxima_acao: date | None, acordo_id: int | None,
                         usuario_id: int | None) -> OcorrenciaCobranca:
    if titulo.tipo != RECEBER:
        raise RegraNegocio("Cobrança é só para títulos a receber")
    if titulo.status not in PENDENTES:
        raise RegraNegocio(f"Título {titulo.status.lower()} não está em cobrança")
    if tipo == "PROMESSA" and (not valor_prometido or not data_promessa):
        raise RegraNegocio("Promessa de pagamento exige valor e data prometidos")
    if valor_prometido and valor_prometido > titulo.saldo:
        raise RegraNegocio("Valor prometido maior que o saldo do título")
    if tipo in ("PROTESTO", "NEGATIVACAO") and titulo.vencimento >= data:
        raise RegraNegocio("Protesto ou negativação só para título vencido")
    if acordo_id:
        acordo = db.get(Acordo, acordo_id)
        if acordo is None or acordo.parceiro_id != titulo.parceiro_id:
            raise RegraNegocio("Acordo de outro cliente")
    oc = OcorrenciaCobranca(titulo_id=titulo.id, tipo=tipo, descricao=descricao, data=data, contato=contato,
                            valor_prometido=valor_prometido, data_promessa=data_promessa,
                            proxima_acao=proxima_acao or data_promessa, acordo_id=acordo_id,
                            usuario_id=usuario_id)
    db.add(oc)
    db.flush()
    return oc


def _dias_atraso(t: Titulo, base: date) -> int:
    return (base - t.vencimento).days


def carteira_cobranca(db: Session, filiais: list[int], base: date, minimo_dias: int = 1) -> list[dict]:
    """Títulos a receber vencidos, com a última ocorrência e a próxima ação — a fila da cobrança."""
    titulos = db.scalars(select(Titulo).where(
        Titulo.filial_id.in_(filiais), Titulo.tipo == RECEBER, Titulo.status.in_(PENDENTES),
        Titulo.adiantamento.is_(False), Titulo.vencimento <= base)
        .order_by(Titulo.vencimento)).all()
    out = []
    for t in titulos:
        atraso = _dias_atraso(t, base)
        if atraso < minimo_dias:
            continue
        ultima = db.scalars(select(OcorrenciaCobranca).where(OcorrenciaCobranca.titulo_id == t.id)
                            .order_by(OcorrenciaCobranca.data.desc(), OcorrenciaCobranca.id.desc())).first()
        enc = financeiro.encargos(t, base)
        out.append({
            "titulo_id": t.id, "documento": f"{t.prefixo}{t.numero}/{t.parcela}", "parceiro_id": t.parceiro_id,
            "parceiro": t.parceiro.nome, "vencimento": t.vencimento, "dias_atraso": atraso, "saldo": t.saldo,
            "saldo_atualizado": q(t.saldo + enc["juros"] + enc["multa"]),
            "ocorrencias": db.scalar(select(func.count()).select_from(OcorrenciaCobranca)
                                     .where(OcorrenciaCobranca.titulo_id == t.id)),
            "ultima_ocorrencia": ultima.tipo if ultima else None,
            "ultima_data": ultima.data if ultima else None,
            "proxima_acao": ultima.proxima_acao if ultima else None,
            "promessa_vencida": bool(ultima and ultima.tipo == "PROMESSA" and ultima.data_promessa
                                     and ultima.data_promessa < base),
        })
    return out


def aging(db: Session, filiais: list[int], tipo: str, base: date, pdd: list[Decimal] | None = None) -> dict:
    """Saldo em aberto por faixa de atraso, por parceiro e no total, na data-base.

    `pdd` = percentual de provisão para perdas por faixa (na ordem de FAIXAS_AGING); a política é da empresa.
    """
    if pdd is not None and (len(pdd) != len(FAIXAS_AGING) or any(not 0 <= p <= 100 for p in pdd)):
        raise RegraNegocio(f"Informe {len(FAIXAS_AGING)} percentuais de provisão entre 0 e 100")
    titulos = db.scalars(select(Titulo).where(
        Titulo.filial_id.in_(filiais), Titulo.tipo == tipo, Titulo.status.in_(PENDENTES),
        Titulo.adiantamento.is_(False))).all()
    vazio = lambda: {f: ZERO for f, _, _ in FAIXAS_AGING} | {"total": ZERO}  # noqa: E731
    total = vazio()
    por_parceiro: dict[int, dict] = {}
    for t in titulos:
        atraso = _dias_atraso(t, base)
        faixa = next(f for f, ini, fim in FAIXAS_AGING
                     if (ini is None and atraso <= fim) or (ini is not None and atraso >= ini
                                                            and (fim is None or atraso <= fim)))
        linha = por_parceiro.setdefault(t.parceiro_id, {"parceiro_id": t.parceiro_id, "parceiro": t.parceiro.nome,
                                                        "titulos": 0, **vazio()})
        linha["titulos"] += 1
        for alvo in (linha, total):
            alvo[faixa] += t.saldo
            alvo["total"] += t.saldo
    if pdd is not None:
        for linha in [*por_parceiro.values(), total]:
            linha["provisao_perdas"] = q(sum((linha[f] * p / 100 for (f, _, _), p in zip(FAIXAS_AGING, pdd)), ZERO))
    vencido = total["total"] - total["a_vencer"]
    return {"data_base": base, "tipo": tipo, "faixas": [f for f, _, _ in FAIXAS_AGING], "total": total,
            "percentual_vencido": float(q(vencido * 100 / total["total"])) if total["total"] else 0.0,
            "parceiros": sorted(por_parceiro.values(), key=lambda x: -x["total"])}


# ---- Pagamentos recorrentes (ERP-0114) ------------------------------------------------------

def _competencia(texto: str) -> tuple[int, int]:
    try:
        ano, mes = (int(p) for p in texto.split("-"))
        date(ano, mes, 1)
    except (ValueError, TypeError):
        raise RegraNegocio("Competência deve ser AAAA-MM") from None
    return ano, mes


def _ajustar_dia_util(db: Session, filial_id: int, dia: date, regra: str) -> date:
    """Pagamento cai em dia útil bancário do calendário corporativo da filial (nacionais, RH e locais)."""
    from app.modules.corporativo.service import ajustar_dia_util
    return ajustar_dia_util(db, filial_id, dia, regra, bancario=True)


def gerar_recorrentes(db: Session, filiais: list[int], competencia: str) -> list[Titulo]:
    """Gera os títulos da competência para cada modelo ativo. Gerar duas vezes não duplica."""
    ano, mes = _competencia(competencia)
    inicio_mes, fim_mes = date(ano, mes, 1), date(ano, mes, monthrange(ano, mes)[1])
    gerados = []
    modelos = db.scalars(select(PagamentoRecorrente).where(
        PagamentoRecorrente.filial_id.in_(filiais), PagamentoRecorrente.ativa.is_(True))
        .order_by(PagamentoRecorrente.id)).all()
    for m in modelos:
        if m.inicio > fim_mes or (m.fim and m.fim < inicio_mes):
            continue
        if m.ultima_competencia and m.ultima_competencia >= competencia:
            continue
        if ((ano * 12 + mes) - (m.inicio.year * 12 + m.inicio.month)) % PERIODICIDADES[m.periodicidade]:
            continue
        from app.modules.tesouraria.service import reajuste_devido
        reajuste_devido(db, m, competencia)  # no mês de aniversário aplica o índice acumulado (Tesouraria)
        vencimento = _ajustar_dia_util(db, m.filial_id, date(ano, mes, min(m.dia_vencimento, fim_mes.day)),
                                       m.regra_feriado)
        titulo = financeiro.criar_titulo(db, m.filial_id, TituloIn(
            tipo=m.tipo, prefixo="REC", numero=f"{m.id}-{ano}{mes:02d}", parceiro_id=m.parceiro_id,
            natureza_id=m.natureza_id, centro_custo_id=m.centro_custo_id, emissao=min(inicio_mes, date.today()),
            vencimento=vencimento, valor=m.valor, historico=f"{m.descricao} — {competencia}"[:200]),
            origem="RECORRENTE")
        titulo.origem_id = m.id
        m.ultima_competencia = competencia
        gerados.append(titulo)
    db.flush()
    return gerados


# ---- Empréstimos e financiamentos (ERP-0112) -----------------------------------------------

def _somar_meses(d: date, meses: int) -> date:
    mes = d.month - 1 + meses
    ano, mes = d.year + mes // 12, mes % 12 + 1
    return date(ano, mes, min(d.day, monthrange(ano, mes)[1]))


def tabela_amortizacao(principal: Decimal, taxa_mensal: Decimal, parcelas: int, sistema: str,
                       primeiro_vencimento: date) -> list[dict]:
    """Price (parcela constante) ou SAC (amortização constante). A última parcela absorve o arredondamento."""
    if principal <= 0 or parcelas < 1:
        raise RegraNegocio("Informe principal positivo e ao menos uma parcela")
    if taxa_mensal < 0:
        raise RegraNegocio("Taxa negativa")
    i = taxa_mensal / 100
    saldo = principal
    linhas = []
    pmt = (principal / parcelas if i == 0 else principal * i / (1 - (1 + i) ** -parcelas)) if sistema == "PRICE" \
        else None
    for n in range(1, parcelas + 1):
        juros = q(saldo * i)
        if n == parcelas:
            amortizacao = saldo
        elif sistema == "PRICE":
            amortizacao = q(pmt - juros)
        else:
            amortizacao = q(principal / parcelas)
        saldo = q(saldo - amortizacao)
        linhas.append({"parcela": n, "vencimento": _somar_meses(primeiro_vencimento, n - 1),
                       "amortizacao": amortizacao, "juros": juros, "valor": q(amortizacao + juros),
                       "saldo_devedor": saldo})
    return linhas


def contratar_emprestimo(db: Session, emp: Emprestimo, coligada_id: int, usuario_id: int | None) -> list[Titulo]:
    if emp.primeiro_vencimento <= emp.data_contratacao:
        raise RegraNegocio("Primeiro vencimento deve ser depois da contratação")
    duplicado = db.scalar(select(Emprestimo.id).where(
        Emprestimo.credor_id == emp.credor_id, Emprestimo.contrato == emp.contrato, Emprestimo.estado != CANCELADO,
        Emprestimo.id != emp.id))
    if duplicado:
        raise RegraNegocio(f"Contrato {emp.contrato} já registrado para este credor")
    linhas = tabela_amortizacao(emp.valor_principal, emp.taxa_mensal, emp.parcelas, emp.sistema,
                                emp.primeiro_vencimento)
    titulos = []
    for linha in linhas:
        t = financeiro.criar_titulo(db, emp.filial_id, TituloIn(
            tipo=PAGAR, prefixo="EMP", numero=emp.contrato[:20], parcela=linha["parcela"], parceiro_id=emp.credor_id,
            natureza_id=emp.natureza_id, emissao=emp.data_contratacao, vencimento=linha["vencimento"],
            valor=linha["valor"], historico=(f"{emp.descricao} — parcela {linha['parcela']}/{emp.parcelas} "
                                             f"(amort. {linha['amortizacao']} + juros {linha['juros']})")[:200]),
            origem="EMPRESTIMO")
        t.origem_id = emp.id
        titulos.append(t)
    if emp.conta_bancaria_id:
        mov = financeiro.lancar_movimento(db, MovimentoIn(
            conta_bancaria_id=emp.conta_bancaria_id, data=emp.data_contratacao, tipo="CREDITO",
            valor=emp.valor_principal, historico=f"Entrada do empréstimo {emp.contrato}"[:200],
            numero_documento=emp.contrato[:30]), coligada_id, emp.filial_id, usuario_id)
        mov.origem = "EMPRESTIMO"
        emp.movimento_entrada_id = mov.id
    db.flush()
    return titulos


def parcelas_emprestimo(db: Session, emp: Emprestimo) -> list[Titulo]:
    return list(db.scalars(select(Titulo).where(Titulo.origem == "EMPRESTIMO", Titulo.origem_id == emp.id)
                           .order_by(Titulo.parcela)))


def atualizar_estado_emprestimo(db: Session, emp: Emprestimo) -> Emprestimo:
    if emp.estado == ATIVO:
        parcelas = parcelas_emprestimo(db, emp)
        if parcelas and all(t.status not in PENDENTES for t in parcelas):
            emp.estado = LIQUIDADO
    return emp


def cancelar_emprestimo(db: Session, emp: Emprestimo, motivo: str, data: date, coligada_id: int,
                        usuario_id: int | None) -> Emprestimo:
    if emp.estado != ATIVO:
        raise RegraNegocio(f"Empréstimo {emp.estado.lower()} não pode ser cancelado")
    parcelas = parcelas_emprestimo(db, emp)
    if any(t.valor_baixado > 0 for t in parcelas):
        raise RegraNegocio("Há parcelas pagas: estorne as baixas antes de cancelar o contrato")
    financeiro.cancelar_titulos_da_origem(db, "EMPRESTIMO", emp.id)
    if emp.movimento_entrada_id:
        entrada = db.get(MovimentoBancario, emp.movimento_entrada_id)
        mov = financeiro.lancar_movimento(db, MovimentoIn(
            conta_bancaria_id=entrada.conta_bancaria_id, data=max(data, entrada.data), tipo="DEBITO",
            valor=entrada.valor, historico=f"Estorno da entrada do empréstimo {emp.contrato}"[:200],
            numero_documento=emp.contrato[:30]), coligada_id, emp.filial_id, usuario_id)
        mov.origem = "EMPRESTIMO"
    emp.estado, emp.motivo_cancelamento = CANCELADO, motivo[:255]
    db.flush()
    return emp


# ---- Prestação de contas (ERP-0113) --------------------------------------------------------

def abrir_prestacao(db: Session, adiantamento: Titulo, responsavel_id: int, observacao: str | None) -> PrestacaoContas:
    if not adiantamento.adiantamento or adiantamento.tipo != PAGAR:
        raise RegraNegocio("Prestação de contas é de um adiantamento a pagar")
    disponivel = financeiro.adiantamento_disponivel(db, adiantamento)
    if disponivel <= 0:
        raise RegraNegocio("Adiantamento sem saldo pago a prestar contas")
    aberta = db.scalar(select(PrestacaoContas.id).where(
        PrestacaoContas.adiantamento_id == adiantamento.id,
        PrestacaoContas.estado.in_((ABERTA, ENVIADA, REPROVADA))))
    if aberta:
        raise RegraNegocio(f"Já existe a prestação {aberta} em andamento para este adiantamento")
    p = PrestacaoContas(filial_id=adiantamento.filial_id, adiantamento_id=adiantamento.id,
                        responsavel_id=responsavel_id, valor_adiantado=disponivel, observacao=observacao)
    db.add(p)
    db.flush()
    return p


def _editavel(p: PrestacaoContas) -> None:
    if p.estado not in (ABERTA, REPROVADA):
        raise RegraNegocio(f"Prestação {p.estado.lower()} não aceita alteração")


def incluir_item(db: Session, p: PrestacaoContas, *, data: date, descricao: str, categoria: str,
                 valor: Decimal, comprovante: str) -> ItemPrestacao:
    _editavel(p)
    adiantamento = db.get(Titulo, p.adiantamento_id)
    if data < adiantamento.emissao:
        raise RegraNegocio("Despesa anterior ao adiantamento")
    item = ItemPrestacao(data=data, descricao=descricao, categoria=categoria, valor=q(valor),
                         comprovante=comprovante)
    p.itens.append(item)
    p.valor_gasto = q(sum((i.valor for i in p.itens), ZERO))
    db.flush()
    return item


def remover_item(db: Session, p: PrestacaoContas, item_id: int) -> None:
    _editavel(p)
    item = next((i for i in p.itens if i.id == item_id), None)
    if item is None:
        raise RegraNegocio("Item não pertence à prestação")
    p.itens.remove(item)
    p.valor_gasto = q(sum((i.valor for i in p.itens), ZERO))
    db.flush()


def enviar_prestacao(p: PrestacaoContas) -> PrestacaoContas:
    _editavel(p)
    if not p.itens:
        raise RegraNegocio("Inclua ao menos uma despesa com comprovante")
    p.estado, p.motivo_reprovacao = ENVIADA, None
    return p


def reprovar_prestacao(p: PrestacaoContas, aprovador_id: int, motivo: str) -> PrestacaoContas:
    if p.estado != ENVIADA:
        raise RegraNegocio("Só prestação enviada pode ser reprovada")
    if aprovador_id == p.responsavel_id:
        raise RegraNegocio("Quem presta contas não pode avaliar a própria prestação")
    p.estado, p.motivo_reprovacao, p.aprovador_id = REPROVADA, motivo[:255], aprovador_id
    return p


def aprovar_prestacao(db: Session, p: PrestacaoContas, aprovador_id: int, data: date) -> PrestacaoContas:
    """Aprova: as despesas viram um título a pagar compensado com o adiantamento.

    Gasto acima do adiantado fica em aberto no título (reembolso ao responsável); gasto abaixo deixa o saldo a
    devolver, que é registrado depois com `registrar_devolucao`.
    """
    if p.estado != ENVIADA:
        raise RegraNegocio("Só prestação enviada pode ser aprovada")
    if aprovador_id == p.responsavel_id:
        raise RegraNegocio("Quem presta contas não pode aprovar a própria prestação")
    adiantamento = db.get(Titulo, p.adiantamento_id)
    disponivel = financeiro.adiantamento_disponivel(db, adiantamento)
    despesa = financeiro.criar_titulo(db, p.filial_id, TituloIn(
        tipo=PAGAR, prefixo="PC", numero=str(p.id), parceiro_id=adiantamento.parceiro_id,
        natureza_id=adiantamento.natureza_id, centro_custo_id=adiantamento.centro_custo_id,
        emissao=max(adiantamento.emissao, min(i.data for i in p.itens)), vencimento=data,
        valor=p.valor_gasto, historico=f"Prestação de contas {p.id} do adiantamento "
                                       f"{adiantamento.prefixo}{adiantamento.numero}"[:200]),
        origem="PRESTACAO")
    despesa.origem_id = p.id
    compensado = min(p.valor_gasto, disponivel)
    if compensado > 0:
        financeiro.compensar_adiantamento(db, despesa, adiantamento, compensado, data)
    p.valor_compensado = compensado
    p.saldo_devolver = q(max(disponivel - p.valor_gasto, ZERO))
    p.saldo_reembolsar = q(max(p.valor_gasto - disponivel, ZERO))
    p.titulo_despesa_id, p.aprovador_id = despesa.id, aprovador_id
    p.estado = APROVADA if p.saldo_devolver > 0 else ENCERRADA
    db.flush()
    return p


def registrar_devolucao(db: Session, p: PrestacaoContas, conta_bancaria_id: int, data: date, coligada_id: int,
                        usuario_id: int | None) -> PrestacaoContas:
    """O responsável devolveu a sobra: entra no caixa e consome o restante do adiantamento."""
    if p.estado != APROVADA or p.saldo_devolver <= 0:
        raise RegraNegocio("Prestação sem saldo a devolver")
    adiantamento = db.get(Titulo, p.adiantamento_id)
    devolucao = financeiro.criar_titulo(db, p.filial_id, TituloIn(
        tipo=PAGAR, prefixo="PCD", numero=str(p.id), parceiro_id=adiantamento.parceiro_id,
        emissao=data, vencimento=data, valor=p.saldo_devolver,
        historico=f"Devolução da sobra do adiantamento {adiantamento.prefixo}{adiantamento.numero}"[:200]),
        origem="PRESTACAO")
    devolucao.origem_id = p.id
    financeiro.compensar_adiantamento(db, devolucao, adiantamento, p.saldo_devolver, data)
    mov = financeiro.lancar_movimento(db, MovimentoIn(
        conta_bancaria_id=conta_bancaria_id, data=data, tipo="CREDITO", valor=p.saldo_devolver,
        historico=f"Devolução de adiantamento — prestação {p.id}"[:200]), coligada_id, p.filial_id, usuario_id)
    mov.origem = "PRESTACAO"
    p.estado = ENCERRADA
    db.flush()
    return p


# ---- Encontro de contas (ERP-0103) -----------------------------------------------------------

def encontros_sugeridos(db: Session, filiais: list[int]) -> list[dict]:
    """Parceiros que têm, ao mesmo tempo, saldo a receber e a pagar em aberto."""
    linhas = db.execute(select(Titulo.parceiro_id, Titulo.tipo, func.sum(Titulo.saldo)).where(
        Titulo.filial_id.in_(filiais), Titulo.status.in_(PENDENTES), Titulo.adiantamento.is_(False))
        .group_by(Titulo.parceiro_id, Titulo.tipo)).all()
    por_parceiro: dict[int, dict[str, Decimal]] = {}
    for parceiro_id, tipo, saldo in linhas:
        por_parceiro.setdefault(parceiro_id, {})[tipo] = Decimal(saldo or 0)
    out = []
    for parceiro_id, saldos in por_parceiro.items():
        if saldos.get(RECEBER) and saldos.get(PAGAR):
            out.append({"parceiro_id": parceiro_id, "parceiro": db.get(Parceiro, parceiro_id).nome,
                        "a_receber": saldos[RECEBER], "a_pagar": saldos[PAGAR],
                        "compensavel": min(saldos[RECEBER], saldos[PAGAR])})
    return sorted(out, key=lambda x: -x["compensavel"])


def encontrar_contas(db: Session, receber: Titulo, pagar: Titulo, valor: Decimal | None, data: date,
                     usuario_id: int | None) -> EncontroContas:
    valor = q(valor if valor is not None else min(receber.saldo, pagar.saldo))
    enc = EncontroContas(filial_id=receber.filial_id, parceiro_id=receber.parceiro_id, receber_id=receber.id,
                         pagar_id=pagar.id, data=data, valor=valor, usuario_id=usuario_id)
    db.add(enc)
    db.flush()
    b_rec, b_pag = financeiro.encontro_de_contas(db, receber, pagar, valor, data, enc.id, usuario_id)
    enc.baixa_receber_id, enc.baixa_pagar_id = b_rec.id, b_pag.id
    db.flush()
    return enc


def estornar_encontro(db: Session, enc: EncontroContas, data: date, motivo: str) -> EncontroContas:
    if enc.estado != ATIVO:
        raise RegraNegocio("Encontro de contas já estornado")
    financeiro.estornar_encontro_de_contas(
        db, [db.get(Baixa, enc.baixa_receber_id), db.get(Baixa, enc.baixa_pagar_id)], enc.id, data, motivo)
    enc.estado, enc.motivo_estorno = CANCELADO, motivo[:255]
    return enc


# ---- Recebimento alocado em vários títulos (ERP-0098) ------------------------------------------

def sugerir_alocacao(titulos: list[Titulo], valor: Decimal, data: date) -> dict:
    """Distribui um pagamento entre títulos do mesmo parceiro: mais antigo primeiro, encargos junto do principal.

    O que sobrar volta como `sobra` (o usuário decide se vira adiantamento).
    """
    if len({(t.parceiro_id, t.tipo) for t in titulos}) != 1:
        raise RegraNegocio("Alocação exige títulos do mesmo parceiro e do mesmo tipo")
    if any(t.status not in PENDENTES or t.adiantamento for t in titulos):
        raise RegraNegocio("Só títulos pendentes (não adiantamentos) recebem alocação")
    restante = q(valor)
    itens = []
    for t in sorted(titulos, key=lambda t: (t.vencimento, t.id)):
        if restante <= 0:
            break
        enc = financeiro.encargos(t, data)
        cheio = q(t.saldo + enc["juros"] + enc["multa"] - enc["desconto"])
        if restante >= cheio:
            principal, juros, multa, desconto = t.saldo, enc["juros"], enc["multa"], enc["desconto"]
        else:
            # pagamento parcial: encargos proporcionais ao principal que o valor cobre; sem desconto
            fator = restante / (t.saldo + enc["juros"] + enc["multa"])
            juros, multa, desconto = q(enc["juros"] * fator), q(enc["multa"] * fator), ZERO
            principal = q(restante - juros - multa)
        total = q(principal + juros + multa - desconto)
        restante = q(restante - total)
        itens.append({"titulo_id": t.id, "documento": f"{t.prefixo}{t.numero}/{t.parcela}",
                      "vencimento": t.vencimento, "saldo": t.saldo, "valor": principal, "juros": juros,
                      "multa": multa, "desconto": desconto, "total": total})
    return {"itens": itens, "alocado": q(valor - restante), "sobra": max(restante, ZERO)}


# ---- Adiantamentos: saldo não alocado e devolução (ERP-0102) -------------------------------------

def adiantamentos_em_aberto(db: Session, filiais: list[int], tipo: str | None = None) -> list[dict]:
    st = select(Titulo).where(Titulo.filial_id.in_(filiais), Titulo.adiantamento.is_(True),
                              Titulo.valor_baixado > 0)
    if tipo:
        st = st.where(Titulo.tipo == tipo)
    out = []
    for t in db.scalars(st.order_by(Titulo.emissao)):
        disponivel = financeiro.adiantamento_disponivel(db, t)
        if disponivel > 0:
            out.append({"titulo_id": t.id, "tipo": t.tipo, "parceiro_id": t.parceiro_id, "parceiro": t.parceiro.nome,
                        "documento": f"{t.prefixo}{t.numero}/{t.parcela}", "emissao": t.emissao,
                        "pago": t.valor_baixado, "nao_alocado": disponivel})
    return out


def devolver_adiantamento(db: Session, adiantamento: Titulo, valor: Decimal, conta_bancaria_id: int, data: date,
                          coligada_id: int, usuario_id: int | None) -> Titulo:
    """Devolução de parte do adiantamento não alocado (o fornecedor devolve, ou a empresa devolve ao cliente).

    Um título-espelho `DEV` é compensado com o adiantamento — o saldo não alocado cai — e o dinheiro entra ou
    sai do extrato.
    """
    if not adiantamento.adiantamento:
        raise RegraNegocio("Título não é adiantamento")
    disponivel = financeiro.adiantamento_disponivel(db, adiantamento)
    valor = q(valor)
    if valor <= 0 or valor > disponivel:
        raise RegraNegocio(f"Valor deve estar entre 0 e o saldo não alocado ({disponivel})")
    sequencia = db.scalar(select(func.count()).select_from(Titulo).where(
        Titulo.origem == "DEVOLUCAO_ADTO", Titulo.origem_id == adiantamento.id)) + 1
    espelho = financeiro.criar_titulo(db, adiantamento.filial_id, TituloIn(
        tipo=adiantamento.tipo, prefixo="DEV", numero=f"{adiantamento.id}-{sequencia}",
        parceiro_id=adiantamento.parceiro_id, emissao=data, vencimento=data, valor=valor,
        historico=f"Devolução do adiantamento {adiantamento.prefixo}{adiantamento.numero}"[:200]),
        origem="DEVOLUCAO_ADTO")
    espelho.origem_id = adiantamento.id
    financeiro.compensar_adiantamento(db, espelho, adiantamento, valor, data)
    mov = financeiro.lancar_movimento(db, MovimentoIn(
        conta_bancaria_id=conta_bancaria_id, data=data, tipo="CREDITO" if adiantamento.tipo == PAGAR else "DEBITO",
        valor=valor, historico=f"Devolução de adiantamento — {adiantamento.parceiro.nome}"[:200]),
        coligada_id, adiantamento.filial_id, usuario_id)
    mov.origem = "DEVOLUCAO_ADTO"
    db.flush()
    return espelho


# ---- Renegociação: simulação (ERP-0104) -------------------------------------------------------------

def simular_renegociacao(titulos: list[Titulo], data: date, juros_mes: Decimal, desconto: Decimal,
                         parcelas: int, primeiro_vencimento: date, cobrar_encargos: bool) -> dict:
    """Mostra o acordo antes de gravá-lo: saldo, encargos do atraso, juros do parcelamento e as novas parcelas.

    `acordo_in` sai pronto para `POST /financeiro/acordos`.
    """
    if len({(t.parceiro_id, t.tipo) for t in titulos}) != 1:
        raise RegraNegocio("Renegociação exige títulos do mesmo parceiro e do mesmo tipo")
    if any(t.status not in PENDENTES or t.adiantamento for t in titulos):
        raise RegraNegocio("Só títulos pendentes entram em renegociação")
    if primeiro_vencimento < data:
        raise RegraNegocio("Primeiro vencimento anterior à data do acordo")
    saldo = q(sum((t.saldo for t in titulos), ZERO))
    atraso = ZERO
    if cobrar_encargos:
        for t in titulos:
            enc = financeiro.encargos(t, data)
            atraso += enc["juros"] + enc["multa"]
    atraso = q(atraso)
    base = q(saldo + atraso - desconto)
    if base <= 0:
        raise RegraNegocio("Desconto maior que a dívida")
    linhas = tabela_amortizacao(base, juros_mes, parcelas, "PRICE", primeiro_vencimento)
    total = q(sum((l["valor"] for l in linhas), ZERO))
    vencimentos = [l["vencimento"] for l in linhas]
    return {"saldo_original": saldo, "encargos_atraso": atraso, "desconto": q(desconto),
            "juros_parcelamento": q(total - base), "total": total,
            "parcelas": [{"parcela": n, "vencimento": v, "valor": valor}
                         for n, (v, valor) in enumerate(zip(vencimentos, dividir(total, parcelas)), start=1)],
            "acordo_in": {"titulos": [t.id for t in titulos], "data": data, "juros": q(atraso + total - base),
                          "desconto": q(desconto), "vencimentos": vencimentos}}


# ---- Caixa: suprimento, sangria e fechamento por operador (ERP-0109) ----------------------------------

def suprimento_ou_sangria(db: Session, operacao: str, caixa: ContaBancaria, outra_conta_id: int, valor: Decimal,
                          data: date, historico: str | None, coligada_id: int, filial_id: int | None,
                          usuario_id: int | None) -> list[MovimentoBancario]:
    if caixa.tipo != "CAIXA":
        raise RegraNegocio("Suprimento e sangria são operações de um caixa")
    if operacao == "SANGRIA":
        saldo = financeiro.saldos_contas(db, data).get(caixa.id, {}).get("saldo", ZERO)
        if valor > saldo:
            raise RegraNegocio(f"Sangria maior que o saldo do caixa ({saldo})")
    origem, destino = (outra_conta_id, caixa.id) if operacao == "SUPRIMENTO" else (caixa.id, outra_conta_id)
    return financeiro.transferir(db, TransferenciaIn(
        conta_origem_id=origem, conta_destino_id=destino, data=data, valor=valor,
        historico=(historico or f"{operacao.title()} do caixa {caixa.descricao}")[:200]),
        coligada_id, filial_id, usuario_id)


def fechamento_operadores(db: Session, caixa: ContaBancaria, data: date) -> list[dict]:
    """Por operador, no dia: entradas, saídas, suprimentos e sangrias do caixa."""
    linhas = db.execute(select(MovimentoBancario.usuario_id, MovimentoBancario.tipo, MovimentoBancario.origem,
                               func.sum(MovimentoBancario.valor), func.count()).where(
        MovimentoBancario.conta_bancaria_id == caixa.id, MovimentoBancario.data == data,
        MovimentoBancario.estornado.is_(False))
        .group_by(MovimentoBancario.usuario_id, MovimentoBancario.tipo, MovimentoBancario.origem)).all()
    por_operador: dict[int | None, dict] = {}
    for usuario_id, tipo, origem, total, qtd in linhas:
        op = por_operador.setdefault(usuario_id, {
            "usuario_id": usuario_id, "operador": db.get(Usuario, usuario_id).nome if usuario_id else "Sistema",
            "entradas": ZERO, "saidas": ZERO, "suprimentos": ZERO, "sangrias": ZERO, "lancamentos": 0})
        if origem == "TRANSFERENCIA":
            chave = "suprimentos" if tipo == "CREDITO" else "sangrias"
        else:
            chave = "entradas" if tipo == "CREDITO" else "saidas"
        op[chave] += Decimal(total)
        op["lancamentos"] += qtd
    for op in por_operador.values():
        op["saldo_operacao"] = q(op["entradas"] + op["suprimentos"] - op["saidas"] - op["sangrias"])
    return list(por_operador.values())


# ---- Painel financeiro (ERP-0092) -------------------------------------------------------------------

def painel(db: Session, coligada_id: int, filiais: list[int], hoje: date) -> dict:
    def soma(*filtro) -> Decimal:
        return q(Decimal(db.scalar(select(func.coalesce(func.sum(Titulo.saldo), 0)).where(
            Titulo.filial_id.in_(filiais), Titulo.status.in_(PENDENTES), Titulo.adiantamento.is_(False),
            *filtro)) or 0))

    def baixado(tipo: str) -> Decimal:
        return q(Decimal(db.scalar(select(func.coalesce(func.sum(Baixa.valor_movimento), 0))
                                   .join(Titulo, Titulo.id == Baixa.titulo_id).where(
            Titulo.filial_id.in_(filiais), Titulo.tipo == tipo, Baixa.estornada.is_(False),
            Baixa.data.between(hoje.replace(day=1), hoje))) or 0))

    contas = db.scalars(select(ContaBancaria).where(ContaBancaria.coligada_id == coligada_id,
                                                    ContaBancaria.ativa.is_(True))).all()
    saldos = financeiro.saldos_contas(db, hoje)
    disponivel = q(sum((saldos.get(c.id, {}).get("saldo", ZERO) for c in contas), ZERO))
    semana = hoje + timedelta(days=7)
    receber_total = soma(Titulo.tipo == RECEBER)
    receber_vencido = soma(Titulo.tipo == RECEBER, Titulo.vencimento < hoje)
    programado = q(Decimal(db.scalar(select(func.coalesce(func.sum(ProgramacaoPagamento.valor), 0)).where(
        ProgramacaoPagamento.filial_id.in_(filiais), ProgramacaoPagamento.estado == PROGRAMADA,
        ProgramacaoPagamento.data_programada <= semana)) or 0))
    return {
        "data": hoje, "saldo_disponivel": disponivel,
        "contas": [{"id": c.id, "descricao": c.descricao, "tipo": c.tipo,
                    "saldo": saldos.get(c.id, {}).get("saldo", ZERO)} for c in contas],
        "receber": {"total": receber_total, "vencido": receber_vencido,
                    "hoje": soma(Titulo.tipo == RECEBER, Titulo.vencimento == hoje),
                    "proximos_7_dias": soma(Titulo.tipo == RECEBER, Titulo.vencimento.between(hoje, semana)),
                    "recebido_no_mes": baixado(RECEBER)},
        "pagar": {"total": soma(Titulo.tipo == PAGAR), "vencido": soma(Titulo.tipo == PAGAR, Titulo.vencimento < hoje),
                  "hoje": soma(Titulo.tipo == PAGAR, Titulo.vencimento == hoje),
                  "proximos_7_dias": soma(Titulo.tipo == PAGAR, Titulo.vencimento.between(hoje, semana)),
                  "pago_no_mes": baixado(PAGAR), "programado_7_dias": programado},
        "inadimplencia_percentual": float(q(receber_vencido * 100 / receber_total)) if receber_total else 0.0,
        "posicao_7_dias": q(disponivel + soma(Titulo.tipo == RECEBER, Titulo.vencimento <= semana)
                            - soma(Titulo.tipo == PAGAR, Titulo.vencimento <= semana)),
    }


# ---- Solicitações de aprovação: estorno, acordo e baixa em lote (ERP-0100, 0101, 0104) -------------

PROCESSO_APROVACAO = {"ESTORNO": "FIN_ESTORNO", "ACORDO": "FIN_ACORDO", "BAIXA_LOTE": "FIN_BAIXA_LOTE"}
DOC_SOLICITACAO = "FIN_SOLICITACAO"


def _processo_ativo(db: Session, tipo: str):
    from app.modules.workflow.models import ProcessoWorkflow
    return db.scalars(select(ProcessoWorkflow).where(ProcessoWorkflow.codigo == PROCESSO_APROVACAO[tipo],
                                                     ProcessoWorkflow.ativo)).first()


def _descrever(db: Session, tipo: str, dados: dict, filiais: list[int]) -> tuple[str, Decimal, int]:
    """Valida o pedido como se fosse executar agora e devolve (descrição, valor, filial)."""
    if tipo == "ESTORNO":
        baixa = db.get(Baixa, dados["baixa_id"])
        if baixa is None or baixa.titulo.filial_id not in filiais:
            raise RegraNegocio("Baixa não encontrada nas filiais permitidas")
        if baixa.estornada:
            raise RegraNegocio("Baixa já estornada")
        if baixa.tipo not in ("NORMAL", "ADIANTAMENTO"):
            raise RegraNegocio("Esta baixa se estorna pelo documento de origem (acordo, devolução ou encontro)")
        t = baixa.titulo
        return (f"Estorno da baixa {baixa.id} de {t.prefixo}{t.numero}/{t.parcela} — {t.parceiro.nome}",
                baixa.valor_movimento or baixa.valor, t.filial_id)
    if tipo == "ACORDO":
        from app.modules.financeiro.schemas import AcordoIn
        acordo = AcordoIn(**dados)
        titulos = [db.get(Titulo, i) for i in acordo.titulos]
        if any(t is None or t.filial_id not in filiais for t in titulos):
            raise RegraNegocio("Títulos do acordo fora das filiais permitidas")
        if any(t.status not in PENDENTES for t in titulos):
            raise RegraNegocio("Só títulos pendentes entram em acordo")
        total = q(sum((t.saldo for t in titulos), ZERO) + acordo.juros - acordo.desconto)
        return (f"Acordo de {len(titulos)} título(s) de {titulos[0].parceiro.nome} em "
                f"{len(acordo.vencimentos)} parcela(s)", total, titulos[0].filial_id)
    from app.modules.financeiro.schemas import BaixaLoteIn
    lote = BaixaLoteIn(**dados)
    titulos = [db.get(Titulo, i.titulo_id) for i in lote.itens]
    if any(t is None or t.filial_id not in filiais for t in titulos):
        raise RegraNegocio("Títulos do lote fora das filiais permitidas")
    total = q(sum(((i.valor or t.saldo) for i, t in zip(lote.itens, titulos)), ZERO))
    return f"Baixa em lote de {len(titulos)} título(s)", total, titulos[0].filial_id


def solicitar_aprovacao(db: Session, *, tipo: str, dados: dict, justificativa: str, coligada_id: int,
                        filiais: list[int], usuario_id: int) -> SolicitacaoAprovacao:
    import json
    if tipo not in PROCESSO_APROVACAO:
        raise RegraNegocio("Tipo de solicitação inválido")
    descricao, valor, filial_id = _descrever(db, tipo, dados, filiais)
    if tipo == "ESTORNO":
        pendente = db.scalars(select(SolicitacaoAprovacao).where(
            SolicitacaoAprovacao.tipo == "ESTORNO", SolicitacaoAprovacao.estado == "PENDENTE")).all()
        if any(json.loads(p.dados).get("baixa_id") == dados["baixa_id"] for p in pendente):
            raise RegraNegocio("Já existe uma solicitação pendente para estornar esta baixa")
    sol = SolicitacaoAprovacao(coligada_id=coligada_id, filial_id=filial_id, tipo=tipo, descricao=descricao[:200],
                               valor=valor, dados=json.dumps(dados, default=str), justificativa=justificativa[:255],
                               solicitante_id=usuario_id)
    db.add(sol)
    db.flush()
    if _processo_ativo(db, tipo):
        from app.modules.workflow import service as wkf
        wkf.abrir(db, codigo_processo=PROCESSO_APROVACAO[tipo], coligada_id=coligada_id, filial_id=filial_id,
                  documento_tipo=DOC_SOLICITACAO, documento_id=sol.id, descricao=descricao,
                  solicitante_id=usuario_id, valor=valor, documento_numero=str(sol.id))
    return sol


def _liberada(db: Session, sol: SolicitacaoAprovacao, usuario_id: int) -> None:
    if _processo_ativo(db, sol.tipo):
        from app.modules.workflow import service as wkf
        if not wkf.aprovado(db, DOC_SOLICITACAO, sol.id):
            raise RegraNegocio("Solicitação ainda não aprovada no workflow")
    elif usuario_id == sol.solicitante_id:
        raise RegraNegocio("Quem pediu não pode aprovar a própria solicitação")


def executar_solicitacao(db: Session, sol: SolicitacaoAprovacao, usuario_id: int, coligada_id: int,
                         filiais: list[int]) -> SolicitacaoAprovacao:
    import json
    from app.modules.financeiro.schemas import AcordoIn, BaixaLoteIn
    if sol.estado != "PENDENTE":
        raise RegraNegocio(f"Solicitação {sol.estado.lower()}")
    _liberada(db, sol, usuario_id)
    dados = json.loads(sol.dados)
    if sol.tipo == "ESTORNO":
        baixa = db.get(Baixa, dados["baixa_id"])
        data = date.fromisoformat(dados["data"])
        if baixa.tipo == "ADIANTAMENTO":
            financeiro.estornar_compensacao_adiantamento(db, baixa, data)
        else:
            financeiro.estornar_baixa(db, baixa, data, dados["motivo"])
        sol.resultado = f"Baixa {baixa.id} estornada em {data:%d/%m/%Y}"
    elif sol.tipo == "ACORDO":
        acordo = financeiro.criar_acordo(db, sol.filial_id, AcordoIn(**dados))
        sol.resultado = f"Acordo {acordo.id} gravado: {acordo.valor_total}"
    else:
        lote = financeiro.baixar_lote(db, coligada_id, filiais, BaixaLoteIn(**dados), usuario_id)
        sol.resultado = f"Lote de baixa {lote.id}: {lote.quantidade} título(s), {lote.valor_total}"
    sol.estado, sol.decisor_id = "EXECUTADA", usuario_id
    db.flush()
    return sol


def reprovar_solicitacao(db: Session, sol: SolicitacaoAprovacao, usuario_id: int, motivo: str) -> SolicitacaoAprovacao:
    if sol.estado != "PENDENTE":
        raise RegraNegocio(f"Solicitação {sol.estado.lower()}")
    if usuario_id == sol.solicitante_id:
        raise RegraNegocio("Quem pediu cancela a solicitação; reprovar é de outro usuário")
    if _processo_ativo(db, sol.tipo):
        from app.modules.workflow import service as wkf
        wkf.cancelar_do_documento(db, DOC_SOLICITACAO, sol.id, usuario_id, f"Reprovada: {motivo}")
    sol.estado, sol.decisor_id, sol.motivo_decisao = "REPROVADA", usuario_id, motivo[:255]
    return sol


def cancelar_solicitacao(db: Session, sol: SolicitacaoAprovacao, usuario_id: int) -> SolicitacaoAprovacao:
    if sol.estado != "PENDENTE":
        raise RegraNegocio(f"Solicitação {sol.estado.lower()}")
    if usuario_id != sol.solicitante_id:
        raise RegraNegocio("Só quem pediu cancela a solicitação")
    if _processo_ativo(db, sol.tipo):
        from app.modules.workflow import service as wkf
        wkf.cancelar_do_documento(db, DOC_SOLICITACAO, sol.id, usuario_id, "Cancelada pelo solicitante")
    sol.estado = "CANCELADA"
    return sol
