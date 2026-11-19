"""Operações da tesouraria. Sem commit; a rota confirma."""
import json
import urllib.request
from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.contabil import service as contabil
from app.modules.contabil.service import PartidaDados
from app.modules.financeiro import service as financeiro
from app.modules.financeiro.models import (
    PAGAR, PENDENTES, RECEBER, Baixa, ContaBancaria, MovimentoBancario, Titulo,
)
from app.modules.financeiro.schemas import BaixaIn, MovimentoIn, TituloIn, TransferenciaIn
from app.modules.tesouraria import calculos as calc
from app.modules.tesouraria.models import (
    AjusteCambial, Aplicacao, ConfigPosFixado, ConfigReajuste, ContratoCambio, CorrecaoEmprestimo,
    CronogramaEmprestimo, EtapaRegua, ExecucaoPooling, ExecucaoRegua, FechamentoDiario, FechamentoFinanceiro, Garantia,
    IndiceEconomico, ItemOperacaoRecebiveis, MovimentoAplicacao, OperacaoRecebiveis, PagamentoIntercompany,
    ReajusteRecorrente, ReguaCobranca, RegraPooling, TituloMoeda,
)


def _usuario(db: Session) -> int | None:
    return db.info.get("usuario_id")


def _param(db: Session, coligada_id: int, *chaves: str) -> int | None:
    """Primeira conta contábil configurada entre as chaves (a última costuma ser a genérica)."""
    for chave in chaves:
        conta = contabil.conta_parametro(db, coligada_id, chave)
        if conta:
            return conta
    return None


def _competencia_de(d: date) -> str:
    return f"{d:%Y-%m}"


def _fim(comp: str) -> date:
    a, m = (int(x) for x in comp.split("-"))
    return date(a, m, monthrange(a, m)[1])


# ---- índices econômicos --------------------------------------------------------------------------

def registrar_indice(db: Session, codigo: str, competencia: str, percentual: Decimal, fonte: str = "MANUAL") -> IndiceEconomico:
    codigo = codigo.upper()
    i = db.scalar(select(IndiceEconomico).where(IndiceEconomico.codigo == codigo,
                                                IndiceEconomico.competencia == competencia))
    if i is None:
        i = IndiceEconomico(codigo=codigo, competencia=competencia, percentual=percentual, fonte=fonte)
        db.add(i)
    i.percentual, i.fonte = percentual, fonte
    db.flush()
    return i


def indice(db: Session, codigo: str, competencia: str) -> Decimal | None:
    return db.scalar(select(IndiceEconomico.percentual).where(IndiceEconomico.codigo == codigo.upper(),
                                                             IndiceEconomico.competencia == competencia))


def acumulado(db: Session, codigo: str, inicio: str, fim: str) -> Decimal:
    comps = calc.competencias(inicio, fim)
    valores = {c: p for c, p in db.execute(select(IndiceEconomico.competencia, IndiceEconomico.percentual).where(
        IndiceEconomico.codigo == codigo.upper(), IndiceEconomico.competencia.in_(comps)))}
    faltam = [c for c in comps if c not in valores]
    if faltam:
        raise RegraNegocio(f"Faltam as competências {', '.join(faltam)} do índice {codigo.upper()}")
    return calc.acumular([valores[c] for c in comps])


def importar_indices(db: Session, codigo: str, texto: str) -> dict:
    """Linhas "AAAA-MM;percentual" ou "MM/AAAA;percentual" (vírgula ou ponto decimal)."""
    lidas, erros = 0, []
    for n, linha in enumerate(texto.splitlines(), 1):
        linha = linha.strip()
        if not linha or not linha[0].isdigit():
            continue
        try:
            c, v = [x.strip() for x in linha.replace("\t", ";").split(";")[:2]]
            if "/" in c:
                m, a = c.split("/")[-2:]
                c = f"{int(a)}-{int(m):02d}"
            a, m = (int(x) for x in c.split("-"))
            date(a, m, 1)
            registrar_indice(db, codigo, f"{a}-{m:02d}", Decimal(v.replace(",", ".")), "ARQUIVO")
            lidas += 1
        except (ValueError, ArithmeticError):
            erros.append({"linha": n, "conteudo": linha[:60]})
    return {"importados": lidas, "erros": erros}


def buscar_bcb(db: Session, codigo: str, de: date, ate: date) -> dict:
    """Série mensal pública do Bacen (SGS). Não exige credencial; precisa de acesso à internet."""
    serie = calc.SERIES_BCB.get(codigo.upper())
    if serie is None:
        raise RegraNegocio(f"Índice {codigo} sem série do Bacen; use a importação de arquivo")
    url = (f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{serie}/dados?formato=json"
           f"&dataInicial={de:%d/%m/%Y}&dataFinal={ate:%d/%m/%Y}")
    try:
        with urllib.request.urlopen(url, timeout=20) as r:  # noqa: S310 — URL fixa do Bacen
            texto = r.read().decode("utf-8")
    except OSError as e:
        raise RegraNegocio(f"Não foi possível consultar o Bacen: {e}") from None
    itens = calc.ler_sgs(texto)
    for comp, valor in itens:
        registrar_indice(db, codigo, comp, valor, "BCB_SGS")
    return {"importados": len(itens), "serie": serie}


# ---- empréstimo pós-fixado (ERP-0112) -------------------------------------------------------------

def configurar_pos_fixado(db: Session, emp, indice_codigo: str, percentual: Decimal) -> list[CronogramaEmprestimo]:
    from app.modules.financeiro_gestao import service as fg
    if emp.estado != "ATIVO":
        raise RegraNegocio("Empréstimo não está ativo")
    cfg = db.scalar(select(ConfigPosFixado).where(ConfigPosFixado.emprestimo_id == emp.id))
    if cfg is None:
        cfg = ConfigPosFixado(emprestimo_id=emp.id, indice=indice_codigo.upper(), percentual_indice=percentual)
        db.add(cfg)
    cfg.indice, cfg.percentual_indice = indice_codigo.upper(), percentual
    emp.indice_correcao = indice_codigo.upper()
    if not db.scalar(select(func.count()).select_from(CronogramaEmprestimo).where(
            CronogramaEmprestimo.emprestimo_id == emp.id)):
        titulos = {t.parcela: t for t in fg.parcelas_emprestimo(db, emp)}
        for linha in fg.tabela_amortizacao(emp.valor_principal, emp.taxa_mensal, emp.parcelas, emp.sistema,
                                           emp.primeiro_vencimento):
            t = titulos.get(linha["parcela"])
            db.add(CronogramaEmprestimo(emprestimo_id=emp.id, parcela=linha["parcela"], vencimento=linha["vencimento"],
                                        amortizacao=linha["amortizacao"], juros=linha["juros"], valor=linha["valor"],
                                        titulo_id=t.id if t else None))
    db.flush()
    return cronograma(db, emp.id)


def cronograma(db: Session, emprestimo_id: int) -> list[CronogramaEmprestimo]:
    return list(db.scalars(select(CronogramaEmprestimo).where(CronogramaEmprestimo.emprestimo_id == emprestimo_id)
                           .order_by(CronogramaEmprestimo.parcela)))


def corrigir_emprestimo(db: Session, emp, competencia: str) -> CorrecaoEmprestimo:
    """Corrige o saldo devedor pelo índice do mês e recalcula as parcelas que vencem depois da competência."""
    from app.modules.financeiro_gestao import service as fg
    cfg = db.scalar(select(ConfigPosFixado).where(ConfigPosFixado.emprestimo_id == emp.id))
    if cfg is None:
        raise RegraNegocio("Empréstimo pré-fixado: configure o índice de correção")
    if db.scalar(select(CorrecaoEmprestimo.id).where(CorrecaoEmprestimo.emprestimo_id == emp.id,
                                                     CorrecaoEmprestimo.competencia == competencia)):
        raise RegraNegocio(f"Competência {competencia} já corrigida")
    pct = indice(db, cfg.indice, competencia)
    if pct is None:
        raise RegraNegocio(f"Sem o índice {cfg.indice} de {competencia}")
    fator = pct * cfg.percentual_indice / 100
    fim = _fim(competencia)
    linhas = [l for l in cronograma(db, emp.id) if l.vencimento > fim]
    if not linhas:
        raise RegraNegocio("Não há parcelas a vencer depois da competência")
    titulos = {l.parcela: db.get(Titulo, l.titulo_id) for l in linhas if l.titulo_id}
    if any(t.valor_baixado > 0 for t in titulos.values()):
        raise RegraNegocio("Há parcela futura com pagamento parcial: liquide-a antes da correção")
    saldo = q(sum((l.amortizacao for l in linhas), ZERO))
    corrigido = q(saldo * (1 + fator / 100))
    nova = fg.tabela_amortizacao(corrigido, emp.taxa_mensal, len(linhas), emp.sistema, linhas[0].vencimento)
    for l, n in zip(linhas, nova):
        l.amortizacao, l.juros, l.valor = n["amortizacao"], n["juros"], n["valor"]
        t = titulos.get(l.parcela)
        if t is not None:
            financeiro.reajustar_valor(db, t, n["valor"], f"Correção {cfg.indice} {competencia}: {q(fator, 4)}%")
    c = CorrecaoEmprestimo(emprestimo_id=emp.id, competencia=competencia, indice=cfg.indice, percentual_aplicado=fator,
                           saldo_antes=saldo, saldo_depois=corrigido, parcelas_recalculadas=len(linhas),
                           criada_em=datetime.now())
    db.add(c)
    db.flush()
    return c


# ---- reajuste de pagamento recorrente (ERP-0114) --------------------------------------------------

def reajuste_devido(db: Session, rec, competencia: str) -> ReajusteRecorrente | None:
    """Chamado pela geração dos recorrentes: no mês do aniversário, aplica o índice acumulado dos 12 meses."""
    cfg = db.scalar(select(ConfigReajuste).where(ConfigReajuste.recorrente_id == rec.id))
    if cfg is None:
        return None
    a, m = (int(x) for x in competencia.split("-"))
    if m != cfg.mes_reajuste or (a, m) <= (rec.inicio.year, rec.inicio.month) or \
            (a * 12 + m) - (rec.inicio.year * 12 + rec.inicio.month) < 12:
        return None
    if db.scalar(select(ReajusteRecorrente.id).where(ReajusteRecorrente.recorrente_id == rec.id,
                                                     ReajusteRecorrente.competencia == competencia)):
        return None
    pct = acumulado(db, cfg.indice, calc.competencia_anterior(competencia, 12), calc.competencia_anterior(competencia))
    pct = pct + cfg.percentual_adicional
    if cfg.piso_zero and pct < 0:
        pct = ZERO
    antes = rec.valor
    rec.valor = q(antes * (1 + pct / 100))
    r = ReajusteRecorrente(recorrente_id=rec.id, competencia=competencia, indice=cfg.indice, percentual_acumulado=pct,
                           valor_antes=antes, valor_depois=rec.valor, criada_em=datetime.now())
    db.add(r)
    db.flush()
    return r


def agenda_recorrente(db: Session, rec, meses: int = 12) -> list[dict]:
    from app.modules.financeiro_gestao.models import PERIODICIDADES
    cfg = db.scalar(select(ConfigReajuste).where(ConfigReajuste.recorrente_id == rec.id))
    hoje = date.today()
    comps = calc.competencias(_competencia_de(max(rec.inicio, hoje.replace(day=1))),
                              calc.competencia_anterior(_competencia_de(hoje), -(meses - 1)))
    gerados = {t.numero: t for t in db.scalars(select(Titulo).where(Titulo.origem == "RECORRENTE",
                                                                   Titulo.origem_id == rec.id))}
    saida = []
    for c in comps:
        a, m = (int(x) for x in c.split("-"))
        if rec.fim and date(a, m, 1) > rec.fim:
            break
        if ((a * 12 + m) - (rec.inicio.year * 12 + rec.inicio.month)) % PERIODICIDADES[rec.periodicidade]:
            continue
        t = gerados.get(f"{rec.id}-{a}{m:02d}")
        saida.append({"competencia": c, "vencimento": t.vencimento if t else date(a, m, min(rec.dia_vencimento, monthrange(a, m)[1])),
                      "valor": t.valor if t else rec.valor, "situacao": "GERADO" if t else "PREVISTO",
                      "titulo_id": t.id if t else None,
                      "reajuste": bool(cfg and m == cfg.mes_reajuste and (a * 12 + m) - (rec.inicio.year * 12 + rec.inicio.month) >= 12)})
    return saida


# ---- aplicações financeiras --------------------------------------------------------------------------

def aplicar(db: Session, ap: Aplicacao) -> Aplicacao:
    origem, destino = db.get(ContaBancaria, ap.conta_origem_id), db.get(ContaBancaria, ap.conta_aplicacao_id)
    if destino is None or destino.tipo != "APLICACAO":
        raise RegraNegocio("A conta da aplicação deve ser do tipo APLICACAO")
    if origem is None or origem.coligada_id != destino.coligada_id:
        raise RegraNegocio("Contas de coligadas diferentes")
    if ap.vencimento and ap.vencimento <= ap.data_aplicacao:
        raise RegraNegocio("Vencimento deve ser depois da aplicação")
    ap.saldo_bruto = ap.principal_remanescente = ap.valor_aplicado
    db.add(ap)
    db.flush()
    movs = financeiro.transferir(db, TransferenciaIn(conta_origem_id=origem.id, conta_destino_id=destino.id,
                                                     data=ap.data_aplicacao, valor=ap.valor_aplicado,
                                                     historico=f"Aplicação {ap.produto} {ap.descricao}"[:200]),
                                 ap.coligada_id, destino.filial_id, _usuario(db))
    db.add(MovimentoAplicacao(aplicacao_id=ap.id, tipo="APLICACAO", data=ap.data_aplicacao, valor=ap.valor_aplicado,
                              movimento_bancario_id=movs[1].id))
    db.flush()
    return ap


def apropriar_rendimento(db: Session, ap: Aplicacao, competencia: str) -> MovimentoAplicacao:
    if ap.estado != "ATIVA":
        raise RegraNegocio("Aplicação resgatada")
    if db.scalar(select(MovimentoAplicacao.id).where(MovimentoAplicacao.aplicacao_id == ap.id,
                                                     MovimentoAplicacao.tipo == "RENDIMENTO",
                                                     MovimentoAplicacao.competencia == competencia)):
        raise RegraNegocio(f"Rendimento de {competencia} já apropriado")
    a, m = (int(x) for x in competencia.split("-"))
    inicio_mes, fim_mes = date(a, m, 1), _fim(competencia)
    if fim_mes < ap.data_aplicacao:
        raise RegraNegocio("Competência anterior à aplicação")
    taxa = calc.taxa_aplicacao_mes(ap.indexador, ap.percentual_indexador, ap.taxa_pre_anual,
                                   indice(db, ap.indexador, competencia) if ap.indexador != "PRE" else None)
    inicio = max(inicio_mes, ap.data_aplicacao)
    fim = min(fim_mes, ap.vencimento) if ap.vencimento else fim_mes
    dias = (fim - inicio).days + (0 if inicio == ap.data_aplicacao else 1)
    proporcao = Decimal(max(dias, 0)) / Decimal(monthrange(a, m)[1])
    rendimento = q(ap.saldo_bruto * taxa / 100 * proporcao)
    if rendimento <= 0:
        raise RegraNegocio("Sem rendimento no período")
    conta_rend = _param(db, ap.coligada_id, "RENDIMENTOS_APLICACOES", "JUROS_RECEBIDOS")
    conta = db.get(ContaBancaria, ap.conta_aplicacao_id)
    mov = financeiro.lancar_movimento(db, MovimentoIn(
        conta_bancaria_id=conta.id, data=fim, tipo="CREDITO", valor=rendimento,
        historico=f"Rendimento {competencia} — {ap.descricao}"[:200],
        conta_contabil_id=conta_rend if conta.conta_contabil_id else None), ap.coligada_id, conta.filial_id, _usuario(db))
    mov.origem = "APLICACAO"
    ap.saldo_bruto = q(ap.saldo_bruto + rendimento)
    m_ap = MovimentoAplicacao(aplicacao_id=ap.id, tipo="RENDIMENTO", data=fim, competencia=competencia,
                              valor=rendimento, movimento_bancario_id=mov.id,
                              detalhe=f"Taxa {q(taxa, 6)}% × {q(proporcao, 4)} do mês")
    db.add(m_ap)
    db.flush()
    return m_ap


def simular_resgate(ap: Aplicacao, valor: Decimal | None, data: date) -> dict:
    return calc.resgate(ap.saldo_bruto, ap.principal_remanescente, valor or ap.saldo_bruto,
                        (data - ap.data_aplicacao).days, ap.isento_ir)


def resgatar(db: Session, ap: Aplicacao, valor: Decimal | None, data: date) -> dict:
    if ap.estado != "ATIVA":
        raise RegraNegocio("Aplicação já resgatada")
    if data < ap.data_aplicacao:
        raise RegraNegocio("Resgate antes da aplicação")
    if not ap.liquidez_diaria and ap.vencimento and data < ap.vencimento:
        raise RegraNegocio(f"Sem liquidez antes do vencimento ({ap.vencimento:%d/%m/%Y})")
    garantia = db.scalar(select(Garantia).where(Garantia.aplicacao_id == ap.id, Garantia.estado == "ATIVA"))
    if garantia:
        raise RegraNegocio(f"Aplicação dada em garantia ({garantia.descricao}): libere a garantia antes")
    r = simular_resgate(ap, valor, data)
    conta_ap, conta_origem = db.get(ContaBancaria, ap.conta_aplicacao_id), db.get(ContaBancaria, ap.conta_origem_id)
    for tipo, chaves, v in (("IOF", ("DESPESA_IOF", "JUROS_PAGOS"), r["iof"]),
                            ("IR", ("IRRF_A_COMPENSAR", "JUROS_PAGOS"), r["ir"])):
        if v > 0:
            mov = financeiro.lancar_movimento(db, MovimentoIn(
                conta_bancaria_id=conta_ap.id, data=data, tipo="DEBITO", valor=v,
                historico=f"{tipo} sobre resgate — {ap.descricao}"[:200],
                conta_contabil_id=_param(db, ap.coligada_id, *chaves) if conta_ap.conta_contabil_id else None),
                ap.coligada_id, conta_ap.filial_id, _usuario(db))
            mov.origem = "APLICACAO"
            db.add(MovimentoAplicacao(aplicacao_id=ap.id, tipo=tipo, data=data, valor=v, movimento_bancario_id=mov.id))
    movs = financeiro.transferir(db, TransferenciaIn(conta_origem_id=conta_ap.id, conta_destino_id=conta_origem.id,
                                                     data=data, valor=r["valor_liquido"],
                                                     historico=f"Resgate {ap.descricao}"[:200]),
                                 ap.coligada_id, conta_ap.filial_id, _usuario(db))
    db.add(MovimentoAplicacao(aplicacao_id=ap.id, tipo="RESGATE", data=data, valor=r["valor_bruto"],
                              movimento_bancario_id=movs[0].id,
                              detalhe=f"Principal {r['principal']}, rendimento {r['rendimento']}"))
    ap.saldo_bruto = q(ap.saldo_bruto - r["valor_bruto"])
    ap.principal_remanescente = q(ap.principal_remanescente - r["principal"])
    if ap.saldo_bruto <= 0:
        ap.estado, ap.saldo_bruto, ap.principal_remanescente = "RESGATADA", ZERO, ZERO
    db.flush()
    return r


# ---- câmbio e variação cambial -----------------------------------------------------------------------

def vincular_moeda(db: Session, titulo: Titulo, moeda: str, valor_moeda: Decimal, taxa: Decimal) -> TituloMoeda:
    moeda = moeda.upper()
    if moeda == "BRL":
        raise RegraNegocio("Título em reais não tem variação cambial")
    if titulo.valor_baixado > 0:
        raise RegraNegocio("Vincule a moeda antes da primeira baixa")
    if abs(q(valor_moeda * taxa) - titulo.valor) > Decimal("0.05"):
        raise RegraNegocio(f"Valor em reais do título ({titulo.valor}) difere de {valor_moeda} × {taxa}")
    tm = db.scalar(select(TituloMoeda).where(TituloMoeda.titulo_id == titulo.id))
    if tm is None:
        tm = TituloMoeda(titulo_id=titulo.id, moeda=moeda, valor_moeda=valor_moeda, taxa_emissao=taxa, taxa_atual=taxa)
        db.add(tm)
    tm.moeda, tm.valor_moeda, tm.taxa_emissao, tm.taxa_atual = moeda, valor_moeda, taxa, taxa
    db.flush()
    return tm


def saldo_moeda(titulo: Titulo, tm: TituloMoeda) -> Decimal:
    return q(tm.valor_moeda * titulo.saldo / titulo.valor) if titulo.valor else ZERO


def ajustar_variacao(db: Session, titulo: Titulo, taxa_nova: Decimal, data: date, motivo: str) -> AjusteCambial | None:
    tm = db.scalar(select(TituloMoeda).where(TituloMoeda.titulo_id == titulo.id))
    if tm is None:
        raise RegraNegocio("Título sem moeda estrangeira vinculada")
    if titulo.status not in PENDENTES:
        raise RegraNegocio("Só título pendente tem variação cambial")
    me = saldo_moeda(titulo, tm)
    delta = q(me * taxa_nova) - titulo.saldo
    if delta == 0:
        tm.taxa_atual = taxa_nova
        return None
    coligada_id = financeiro.coligada_de(db, titulo.filial_id)
    lanc = None
    if financeiro._titulo_provisionado(db, titulo):
        parceiro = contabil.conta_parametro(db, coligada_id, "CLIENTES" if titulo.tipo == RECEBER else "FORNECEDORES")
        ativa = _param(db, coligada_id, "VARIACAO_CAMBIAL_ATIVA", "JUROS_RECEBIDOS")
        passiva = _param(db, coligada_id, "VARIACAO_CAMBIAL_PASSIVA", "JUROS_PAGOS")
        v = abs(delta)
        ganho = (titulo.tipo == RECEBER) == (delta > 0)
        if titulo.tipo == RECEBER:
            partidas = [PartidaDados(parceiro, "D", v), PartidaDados(ativa, "C", v)] if delta > 0 else \
                [PartidaDados(passiva, "D", v), PartidaDados(parceiro, "C", v)]
        else:
            partidas = [PartidaDados(passiva, "D", v), PartidaDados(parceiro, "C", v)] if delta > 0 else \
                [PartidaDados(parceiro, "D", v), PartidaDados(ativa, "C", v)]
        lanc = contabil.lancar(db, filial_id=titulo.filial_id, data=data, origem="VARIACAO_CAMBIAL", origem_id=titulo.id,
                               partidas=partidas, historico=(f"Variação cambial {'ativa' if ganho else 'passiva'} "
                                                             f"{titulo.prefixo}{titulo.numero}/{titulo.parcela} "
                                                             f"{tm.moeda} {tm.taxa_atual} → {taxa_nova}")[:250])
    aj = AjusteCambial(titulo_id=titulo.id, data=data, motivo=motivo, taxa_anterior=tm.taxa_atual, taxa_nova=taxa_nova,
                       saldo_moeda=me, variacao=delta, lancamento_id=lanc.id if lanc else None)
    titulo.valor, titulo.saldo, tm.taxa_atual = q(titulo.valor + delta), q(titulo.saldo + delta), taxa_nova
    db.add(aj)
    db.flush()
    return aj


def ajustar_mes(db: Session, coligada_id: int, data: date, tipo_taxa: str = "PTAX") -> dict:
    from app.modules.corporativo.service import taxa
    from app.modules.core.models import Filial
    filiais = list(db.scalars(select(Filial.id).where(Filial.coligada_id == coligada_id)))
    feitos, erros = 0, []
    for titulo, tm in db.execute(select(Titulo, TituloMoeda).join(TituloMoeda, TituloMoeda.titulo_id == Titulo.id).where(
            Titulo.filial_id.in_(filiais), Titulo.status.in_(PENDENTES))):
        try:
            if ajustar_variacao(db, titulo, taxa(db, tm.moeda, "BRL", data, tipo_taxa), data, "FECHAMENTO_MES"):
                feitos += 1
        except RegraNegocio as e:
            erros.append(f"{titulo.prefixo}{titulo.numero}/{titulo.parcela}: {e}")
    return {"ajustados": feitos, "erros": erros}


def liquidar_cambio(db: Session, c: ContratoCambio, data: date) -> ContratoCambio:
    if c.estado != "ABERTO":
        raise RegraNegocio(f"Contrato {c.estado.lower()}")
    conta = db.get(ContaBancaria, c.conta_bancaria_id)
    reais = q(c.valor_moeda * c.taxa)
    if c.titulo_id:
        titulo = db.get(Titulo, c.titulo_id)
        tm = db.scalar(select(TituloMoeda).where(TituloMoeda.titulo_id == titulo.id))
        if tm is None or tm.moeda != c.moeda:
            raise RegraNegocio("Moeda do contrato diferente da do título")
        if c.valor_moeda > saldo_moeda(titulo, tm) + Decimal("0.01"):
            raise RegraNegocio(f"Contrato maior que o saldo do título na moeda ({saldo_moeda(titulo, tm)})")
        ajustar_variacao(db, titulo, c.taxa, data, "LIQUIDACAO")
        valor = min(reais, titulo.saldo)
        baixa = financeiro.baixar(db, titulo, BaixaIn(conta_bancaria_id=conta.id, data=data, valor=valor,
                                                      forma_pagamento="TED", numero_documento=c.numero[:30],
                                                      historico=f"Câmbio {c.numero} {c.moeda} {c.valor_moeda} @ {c.taxa}"[:200]),
                                  _usuario(db))
        c.baixa_id = baixa.id
    else:
        mov = financeiro.lancar_movimento(db, MovimentoIn(
            conta_bancaria_id=conta.id, data=data, tipo="CREDITO" if c.tipo == "EXPORTACAO" else "DEBITO", valor=reais,
            historico=f"Câmbio {c.numero} {c.moeda} {c.valor_moeda} @ {c.taxa}"[:200]), c.coligada_id, conta.filial_id,
            _usuario(db))
        mov.origem = "CAMBIO"
    custos = q(c.iof + c.tarifa)
    if custos > 0:
        mov = financeiro.lancar_movimento(db, MovimentoIn(
            conta_bancaria_id=conta.id, data=data, tipo="DEBITO", valor=custos,
            historico=f"IOF e tarifa do câmbio {c.numero}"[:200],
            conta_contabil_id=_param(db, c.coligada_id, "DESPESA_IOF", "JUROS_PAGOS") if conta.conta_contabil_id else None),
            c.coligada_id, conta.filial_id, _usuario(db))
        mov.origem = "CAMBIO"
    c.estado, c.data_liquidacao = "LIQUIDADO", data
    db.flush()
    return c


# ---- pagamentos entre coligadas e mútuo ---------------------------------------------------------------

def _parceiro_da_coligada(db: Session, coligada_id: int):
    """Parceiro compartilhado que representa a coligada (pelo CNPJ da filial matriz), criado se não houver."""
    from app.modules.cadastros.models import Parceiro
    from app.modules.core.models import Filial
    filiais = db.scalars(select(Filial).where(Filial.coligada_id == coligada_id).order_by(Filial.codigo)).all()
    if not filiais:
        raise RegraNegocio("Coligada sem filial")
    p = db.scalar(select(Parceiro).where(Parceiro.cpf_cnpj.in_([f.cnpj for f in filiais])))
    if p is None:
        f = filiais[0]
        p = Parceiro(coligada_id=None, tipo_pessoa="J", cpf_cnpj=f.cnpj, nome=f.razao_social, uf=f.uf, cidade=f.cidade,
                     codigo_ibge=f.codigo_ibge, cep=f.cep, logradouro=f.logradouro, numero=f.numero, bairro=f.bairro,
                     inscricao_estadual=None, contribuinte_icms=9, consumidor_final=False)
        db.add(p)
    p.eh_cliente = p.eh_fornecedor = True
    db.flush()
    return p


def _filial_padrao(db: Session, coligada_id: int, conta: ContaBancaria | None = None) -> int:
    from app.modules.core.models import Filial
    if conta is not None and conta.filial_id:
        return conta.filial_id
    return db.scalar(select(Filial.id).where(Filial.coligada_id == coligada_id).order_by(Filial.codigo))


def _titulo_mutuo(db: Session, filial_id: int, tipo: str, parceiro_id: int, numero: str, data: date,
                  vencimento: date, valor: Decimal, historico: str, origem_id: int) -> Titulo:
    t = financeiro.criar_titulo(db, filial_id, TituloIn(tipo=tipo, prefixo="MUT", numero=numero[:20], parceiro_id=parceiro_id,
                                                         emissao=data, vencimento=max(vencimento, data), valor=valor,
                                                         historico=historico[:200]),
                                origem="INTERCOMPANY", contabilizar=False)
    t.origem_id = origem_id
    return t


def pagar_por_outra_coligada(db: Session, coligada_pagadora_id: int, conta: ContaBancaria, titulo: Titulo,
                             valor: Decimal | None, data: date) -> PagamentoIntercompany:
    if titulo.tipo != PAGAR or titulo.status not in PENDENTES:
        raise RegraNegocio("Só título a pagar pendente")
    devedora = financeiro.coligada_de(db, titulo.filial_id)
    if devedora == coligada_pagadora_id:
        raise RegraNegocio("O título já é da coligada pagadora: use a baixa normal")
    if conta.coligada_id != coligada_pagadora_id:
        raise RegraNegocio("A conta de pagamento é de outra coligada")
    from app.modules.financeiro import ficha
    ficha.exigir_sem_remessa(db, titulo, "Pagamento intercompany")
    valor = q(valor or titulo.saldo)
    if valor > titulo.saldo:
        raise RegraNegocio(f"Valor maior que o saldo ({titulo.saldo})")
    op = PagamentoIntercompany(coligada_pagadora_id=coligada_pagadora_id, conta_bancaria_id=conta.id,
                               titulo_id=titulo.id, valor=valor, data=data)
    db.add(op)
    db.flush()
    p_pagadora, p_devedora = _parceiro_da_coligada(db, coligada_pagadora_id), _parceiro_da_coligada(db, devedora)
    doc = f"{titulo.prefixo}{titulo.numero}/{titulo.parcela}"
    # na devedora: o fornecedor sai e entra a dívida com a coligada pagadora (fornecedor → fornecedor)
    financeiro.baixar_por_substituicao(db, titulo, valor, data, "INTERCOMPANY",
                                       f"Pago pela coligada {p_pagadora.nome}"[:200], op.id, _usuario(db))
    op.titulo_pagar_id = _titulo_mutuo(db, titulo.filial_id, PAGAR, p_pagadora.id, f"IC{op.id}", data, data + timedelta(days=30),
                                       valor, f"Mútuo: {p_pagadora.nome} pagou {doc}", op.id).id
    # na pagadora: sai o dinheiro e nasce o crédito com a devedora (banco → clientes)
    clientes = contabil.conta_parametro(db, coligada_pagadora_id, "CLIENTES")
    mov = financeiro.lancar_movimento(db, MovimentoIn(
        conta_bancaria_id=conta.id, data=data, tipo="DEBITO", valor=valor,
        historico=f"Pagamento de {doc} da coligada {p_devedora.nome}"[:200],
        conta_contabil_id=clientes if conta.conta_contabil_id else None), coligada_pagadora_id, conta.filial_id, _usuario(db))
    mov.origem = "INTERCOMPANY"
    op.movimento_id = mov.id
    op.titulo_receber_id = _titulo_mutuo(db, _filial_padrao(db, coligada_pagadora_id, conta), RECEBER, p_devedora.id,
                                         f"IC{op.id}", data, data + timedelta(days=30), valor,
                                         f"Mútuo: pagamos {doc} de {p_devedora.nome}", op.id).id
    db.flush()
    return op


def _mutuo_transferencia(db: Session, de: ContaBancaria, para: ContaBancaria, valor: Decimal, data: date,
                         historico: str, ref: int) -> dict:
    """Transferência entre contas de coligadas diferentes: sai de uma, entra na outra, com crédito/dívida de mútuo."""
    p_de, p_para = _parceiro_da_coligada(db, de.coligada_id), _parceiro_da_coligada(db, para.coligada_id)
    out = financeiro.lancar_movimento(db, MovimentoIn(
        conta_bancaria_id=de.id, data=data, tipo="DEBITO", valor=valor, historico=historico[:200],
        conta_contabil_id=contabil.conta_parametro(db, de.coligada_id, "CLIENTES") if de.conta_contabil_id else None),
        de.coligada_id, de.filial_id, _usuario(db))
    ent = financeiro.lancar_movimento(db, MovimentoIn(
        conta_bancaria_id=para.id, data=data, tipo="CREDITO", valor=valor, historico=historico[:200],
        conta_contabil_id=contabil.conta_parametro(db, para.coligada_id, "FORNECEDORES") if para.conta_contabil_id else None),
        para.coligada_id, para.filial_id, _usuario(db))
    out.origem = ent.origem = "POOLING"
    r = _titulo_mutuo(db, _filial_padrao(db, de.coligada_id, de), RECEBER, p_para.id, f"PL{ref}-{out.id}", data,
                      data + timedelta(days=30), valor, f"Mútuo pooling: {historico}", ref)
    p = _titulo_mutuo(db, _filial_padrao(db, para.coligada_id, para), PAGAR, p_de.id, f"PL{ref}-{out.id}", data,
                      data + timedelta(days=30), valor, f"Mútuo pooling: {historico}", ref)
    return {"saida": out.id, "entrada": ent.id, "titulo_receber": r.id, "titulo_pagar": p.id}


def executar_pooling(db: Session, regra: RegraPooling, data: date) -> ExecucaoPooling:
    if not regra.ativa:
        raise RegraNegocio("Regra inativa")
    if db.scalar(select(ExecucaoPooling.id).where(ExecucaoPooling.regra_id == regra.id, ExecucaoPooling.data == data)):
        raise RegraNegocio("Varredura já executada nesta data")
    master = db.get(ContaBancaria, regra.conta_master_id)
    saldos = financeiro.saldos_contas(db, data)
    feitas, concentrado, coberto = [], ZERO, ZERO
    for p in json.loads(regra.participantes):
        conta = db.get(ContaBancaria, p["conta_id"])
        alvo = Decimal(str(p.get("saldo_alvo", 0)))
        diferenca = q(saldos[conta.id]["saldo"] - alvo)
        if diferenca == 0:
            continue
        de, para, valor = (conta, master, diferenca) if diferenca > 0 else (master, conta, -diferenca)
        if diferenca < 0:
            disponivel = q(financeiro.saldos_contas(db, data)[master.id]["saldo"])
            valor = min(valor, max(disponivel, ZERO))
            if valor <= 0:
                feitas.append({"conta_id": conta.id, "valor": 0, "resultado": "master sem saldo para cobrir"})
                continue
        hist = f"Cash pooling {regra.descricao}: {de.descricao} → {para.descricao}"
        if de.coligada_id == para.coligada_id:
            movs = financeiro.transferir(db, TransferenciaIn(conta_origem_id=de.id, conta_destino_id=para.id, data=data,
                                                             valor=valor, historico=hist[:200]),
                                         de.coligada_id, de.filial_id, _usuario(db))
            det = {"saida": movs[0].id, "entrada": movs[1].id}
        else:
            det = _mutuo_transferencia(db, de, para, valor, data, hist, regra.id)
        feitas.append({"conta_id": conta.id, "sentido": "CONCENTRA" if diferenca > 0 else "COBRE", "valor": float(valor), **det})
        if diferenca > 0:
            concentrado += valor
        else:
            coberto += valor
    ex = ExecucaoPooling(regra_id=regra.id, data=data, transferencias=json.dumps(feitas), total_concentrado=q(concentrado),
                         total_coberto=q(coberto), executada_em=datetime.now())
    db.add(ex)
    db.flush()
    return ex


# ---- cessão e antecipação de recebíveis ---------------------------------------------------------------

def _contrapartida(db: Session, titulo: Titulo, coligada_id: int) -> int | None:
    return financeiro._contrapartida_titulo(db, titulo, coligada_id)


def operar_recebiveis(db: Session, *, coligada_id: int, tipo: str, contraparte_id: int, conta: ContaBancaria,
                      data: date, taxa_mensal: Decimal, tarifas: Decimal, coobrigacao: bool,
                      titulos: list[Titulo]) -> OperacaoRecebiveis:
    if not titulos:
        raise RegraNegocio("Selecione os títulos")
    filial_id = titulos[0].filial_id
    for t in titulos:
        if t.tipo != RECEBER or t.status not in PENDENTES or t.adiantamento:
            raise RegraNegocio(f"{t.prefixo}{t.numero}/{t.parcela} não é recebível pendente")
        if financeiro.coligada_de(db, t.filial_id) != coligada_id or t.filial_id != filial_id:
            raise RegraNegocio("Títulos de uma mesma filial da coligada")
        if db.scalar(select(ItemOperacaoRecebiveis.id).where(ItemOperacaoRecebiveis.titulo_id == t.id,
                                                             ItemOperacaoRecebiveis.estado == "CEDIDO")):
            raise RegraNegocio(f"{t.prefixo}{t.numero}/{t.parcela} já está numa operação ativa")
    itens, face, des = [], ZERO, ZERO
    for t in titulos:
        dias = max((t.vencimento - data).days, 0)
        d = calc.desagio(t.saldo, taxa_mensal, dias)
        itens.append(ItemOperacaoRecebiveis(titulo_id=t.id, valor_face=t.saldo, desagio=d, dias=dias))
        face, des = face + t.saldo, des + d
    liquido = q(face - des - tarifas)
    if liquido <= 0:
        raise RegraNegocio("Valor líquido não positivo")
    op = OperacaoRecebiveis(coligada_id=coligada_id, filial_id=filial_id, tipo=tipo, contraparte_id=contraparte_id,
                            conta_bancaria_id=conta.id, data=data, taxa_mensal=taxa_mensal, valor_face=q(face),
                            desagio=q(des), tarifas=q(tarifas), valor_liquido=liquido, coobrigacao=coobrigacao)
    db.add(op)
    db.flush()
    for i in itens:
        i.operacao_id = op.id
        db.add(i)
    mov = financeiro.lancar_movimento(db, MovimentoIn(
        conta_bancaria_id=conta.id, data=data, tipo="CREDITO", valor=liquido,
        historico=f"{'Cessão' if tipo == 'CESSAO' else 'Antecipação'} de {len(titulos)} recebível(is)"[:200]),
        coligada_id, conta.filial_id, _usuario(db))
    mov.origem = tipo
    op.movimento_id = mov.id
    custo = _param(db, coligada_id, "DESAGIO_RECEBIVEIS", "JUROS_PAGOS")
    banco = conta.conta_contabil_id
    if tipo == "CESSAO":
        for t in titulos:
            financeiro.baixar_por_substituicao(db, t, t.saldo, data, "CESSAO", f"Cedido na operação {op.id}", op.id,
                                               _usuario(db))
        contras = [(_contrapartida(db, t, coligada_id), it.valor_face) for t, it in zip(titulos, itens)]
        if banco and custo and all(c for c, _ in contras):
            partidas = [PartidaDados(banco, "D", liquido), PartidaDados(custo, "D", q(des + tarifas))]
            partidas += [PartidaDados(c, "C", v) for c, v in contras]
            op.lancamento_id = getattr(contabil.lancar(db, filial_id=filial_id, data=data, origem="CESSAO", origem_id=op.id,
                                               partidas=partidas, historico=f"Cessão de recebíveis {op.id}"), "id", None)  # claude-2 — contabilidade pode estar desligada
    else:
        fornecedores = contabil.conta_parametro(db, coligada_id, "FORNECEDORES")
        passivo = financeiro.criar_titulo(db, filial_id, TituloIn(
            tipo=PAGAR, prefixo="ANT", numero=f"ANT{op.id}", parceiro_id=contraparte_id, emissao=data,
            vencimento=max(max(t.vencimento for t in titulos), data), valor=q(face),
            historico=f"Antecipação de recebíveis {op.id} (face {q(face)})"), origem="INTERCOMPANY", contabilizar=False)
        passivo.origem, passivo.origem_id = "ANTECIPACAO", op.id
        op.titulo_passivo_id = passivo.id
        if banco and custo and fornecedores:
            op.lancamento_id = getattr(contabil.lancar(db, filial_id=filial_id, data=data, origem="ANTECIPACAO", origem_id=op.id,
                                               partidas=[PartidaDados(banco, "D", liquido),
                                                         PartidaDados(custo, "D", q(des + tarifas)),
                                                         PartidaDados(fornecedores, "C", q(face))],
                                               historico=f"Antecipação de recebíveis {op.id}"), "id", None)  # claude-2 — contabilidade pode estar desligada
    db.flush()
    return op


def liquidar_item_antecipado(db: Session, op: OperacaoRecebiveis, item: ItemOperacaoRecebiveis, data: date) -> None:
    """O cliente pagou ao banco: o recebível e a dívida com o banco se compensam (sem caixa)."""
    if op.tipo != "ANTECIPACAO" or item.estado != "CEDIDO":
        raise RegraNegocio("Item não está antecipado em aberto")
    titulo = db.get(Titulo, item.titulo_id)
    passivo = db.get(Titulo, op.titulo_passivo_id)
    valor = min(item.valor_face, titulo.saldo, passivo.saldo)
    contra = _contrapartida(db, titulo, op.coligada_id)
    financeiro.baixar_por_substituicao(db, titulo, valor, data, "ANTECIPACAO", f"Pago ao banco (operação {op.id})",
                                       op.id, _usuario(db))
    financeiro.baixar_por_substituicao(db, passivo, valor, data, "ANTECIPACAO", f"Liquidado pelo cliente: {titulo.numero}",
                                       op.id, _usuario(db))
    fornecedores = contabil.conta_parametro(db, op.coligada_id, "FORNECEDORES")
    if contra and fornecedores:
        contabil.lancar(db, filial_id=op.filial_id, data=data, origem="ANTECIPACAO", origem_id=op.id,
                        partidas=[PartidaDados(fornecedores, "D", valor), PartidaDados(contra, "C", valor)],
                        historico=f"Liquidação de recebível antecipado {titulo.prefixo}{titulo.numero}/{titulo.parcela}")
    item.estado = "LIQUIDADO"
    _encerrar_operacao(db, op)


def recomprar_item(db: Session, op: OperacaoRecebiveis, item: ItemOperacaoRecebiveis, data: date) -> Titulo:
    """Cessão com coobrigação: o cliente não pagou o cessionário; recompramos o título (volta a ser nosso)."""
    if op.tipo != "CESSAO" or not op.coobrigacao or item.estado != "CEDIDO":
        raise RegraNegocio("Só título cedido com coobrigação é recomprado")
    titulo = db.get(Titulo, item.titulo_id)
    b = db.scalar(select(Baixa).where(Baixa.titulo_id == titulo.id, Baixa.tipo == "CESSAO", Baixa.estornada.is_(False)))
    financeiro.estornar_baixa_sem_caixa(db, b, data, f"Recompra da cessão {op.id}")
    divida = financeiro.criar_titulo(db, titulo.filial_id, TituloIn(
        tipo=PAGAR, prefixo="REC", numero=f"RC{op.id}-{item.id}", parceiro_id=op.contraparte_id, emissao=data,
        vencimento=data, valor=item.valor_face, historico=f"Recompra de {titulo.prefixo}{titulo.numero}/{titulo.parcela}"),
        origem="INTERCOMPANY", contabilizar=False)
    divida.origem, divida.origem_id = "RECOMPRA", item.id
    contra = _contrapartida(db, titulo, op.coligada_id)
    fornecedores = contabil.conta_parametro(db, op.coligada_id, "FORNECEDORES")
    if contra and fornecedores:
        contabil.lancar(db, filial_id=titulo.filial_id, data=data, origem="RECOMPRA", origem_id=item.id,
                        partidas=[PartidaDados(contra, "D", item.valor_face), PartidaDados(fornecedores, "C", item.valor_face)],
                        historico=f"Recompra de recebível cedido {titulo.numero}")
    item.estado = "RECOMPRADO"
    _encerrar_operacao(db, op)
    db.flush()
    return divida


def _encerrar_operacao(db: Session, op: OperacaoRecebiveis) -> None:
    db.flush()
    if not db.scalar(select(ItemOperacaoRecebiveis.id).where(ItemOperacaoRecebiveis.operacao_id == op.id,
                                                             ItemOperacaoRecebiveis.estado == "CEDIDO")):
        op.estado = "LIQUIDADA"


# ---- garantias -----------------------------------------------------------------------------------

def garantias_vencendo(db: Session, coligada_id: int, dias: int = 30) -> list[Garantia]:
    limite = date.today() + timedelta(days=dias)
    return list(db.scalars(select(Garantia).where(Garantia.coligada_id == coligada_id, Garantia.estado == "ATIVA",
                                                  Garantia.vencimento.is_not(None), Garantia.vencimento <= limite)
                           .order_by(Garantia.vencimento)))


# ---- fechamento do período e diário -------------------------------------------------------------------

def checklist_periodo(db: Session, coligada_id: int, data_ate: date) -> dict:
    from app.modules.bancario.models import RESULTADO_DESCONHECIDO, LinhaExtrato, OrdemBancaria
    from app.modules.core.models import Filial
    from app.modules.financeiro.models import APROVACAO, AlertaDuplicidade
    from app.modules.financeiro_gestao.models import SolicitacaoAprovacao
    filiais = list(db.scalars(select(Filial.id).where(Filial.coligada_id == coligada_id)))
    contas = db.scalars(select(ContaBancaria).where(ContaBancaria.coligada_id == coligada_id, ContaBancaria.ativa)).all()
    ids = [c.id for c in contas]
    itens = [
        ("Movimentos não compensados", db.scalar(select(func.count()).select_from(MovimentoBancario).where(
            MovimentoBancario.conta_bancaria_id.in_(ids or [0]), MovimentoBancario.data <= data_ate,
            MovimentoBancario.compensado.is_(False), MovimentoBancario.estornado.is_(False))), True),
        ("Linhas de extrato do banco sem conciliar", db.scalar(select(func.count()).select_from(LinhaExtrato).where(
            LinhaExtrato.conta_bancaria_id.in_(ids or [0]), LinhaExtrato.data <= data_ate,
            LinhaExtrato.estado == "PENDENTE")), True),
        ("Ordens bancárias com resultado desconhecido", db.scalar(select(func.count()).select_from(OrdemBancaria).where(
            OrdemBancaria.coligada_id == coligada_id, OrdemBancaria.estado == RESULTADO_DESCONHECIDO)), True),
        ("Solicitações financeiras pendentes", db.scalar(select(func.count()).select_from(SolicitacaoAprovacao).where(
            SolicitacaoAprovacao.coligada_id == coligada_id, SolicitacaoAprovacao.estado == "PENDENTE")), False),
        ("Títulos aguardando aprovação", db.scalar(select(func.count()).select_from(Titulo).where(
            Titulo.filial_id.in_(filiais or [0]), Titulo.status == APROVACAO, Titulo.emissao <= data_ate)), False),
        ("Alertas de duplicidade sem resolver", db.scalar(select(func.count()).select_from(AlertaDuplicidade).join(
            Titulo, Titulo.id == AlertaDuplicidade.titulo_id).where(Titulo.filial_id.in_(filiais or [0]),
                                                                    AlertaDuplicidade.resolvido.is_(False))), False),
        ("Contas sem fechamento diário até a data", sum(1 for c in contas if not c.data_fechamento
                                                      or c.data_fechamento < data_ate), False),
        ("Títulos vencidos em aberto", db.scalar(select(func.count()).select_from(Titulo).where(
            Titulo.filial_id.in_(filiais or [0]), Titulo.status.in_(PENDENTES), Titulo.vencimento <= data_ate)), False),
    ]
    lista = [{"item": n, "quantidade": int(v or 0), "bloqueante": b} for n, v, b in itens]
    return {"data_ate": data_ate, "itens": lista, "bloqueantes": sum(1 for i in lista if i["bloqueante"] and i["quantidade"]),
            "fechado_ate": financeiro.periodo_fechado_ate(db, coligada_id)}


def fechar_periodo(db: Session, coligada_id: int, data_ate: date, justificativa: str | None, usuario_id: int) -> FechamentoFinanceiro:
    if data_ate >= date.today():
        raise RegraNegocio("Feche só períodos já encerrados (data anterior a hoje)")
    atual = financeiro.periodo_fechado_ate(db, coligada_id)
    if atual and data_ate <= atual:
        raise RegraNegocio(f"Já fechado até {atual:%d/%m/%Y}")
    ck = checklist_periodo(db, coligada_id, data_ate)
    if ck["bloqueantes"] and not (justificativa or "").strip():
        raise RegraNegocio("Há pendências bloqueantes: resolva ou justifique o fechamento")
    f = FechamentoFinanceiro(coligada_id=coligada_id, data_ate=data_ate, pendencias=json.dumps(ck["itens"]),
                             justificativa=justificativa, usuario_id=usuario_id, fechado_em=datetime.now())
    db.add(f)
    db.flush()
    return f


def reabrir_periodo(db: Session, f: FechamentoFinanceiro, motivo: str, usuario_id: int) -> FechamentoFinanceiro:
    if f.estado != "FECHADO":
        raise RegraNegocio("Fechamento já reaberto")
    if f.data_ate != financeiro.periodo_fechado_ate(db, f.coligada_id):
        raise RegraNegocio("Reabra do fechamento mais recente para o mais antigo")
    if f.usuario_id == usuario_id:
        raise RegraNegocio("Quem fechou o período não o reabre")
    if not motivo.strip():
        raise RegraNegocio("Reabertura exige motivo")
    f.estado, f.reaberto_por, f.reaberto_em, f.motivo_reabertura = "REABERTO", usuario_id, datetime.now(), motivo[:500]
    db.flush()
    return f


def pendencias_dia(db: Session, conta: ContaBancaria, data: date) -> dict:
    from app.modules.bancario.models import LinhaExtrato
    saldo = financeiro.saldos_contas(db, data)[conta.id]
    nao_comp = db.scalars(select(MovimentoBancario).where(
        MovimentoBancario.conta_bancaria_id == conta.id, MovimentoBancario.data <= data,
        MovimentoBancario.compensado.is_(False), MovimentoBancario.estornado.is_(False))).all()
    extrato = db.scalar(select(func.count()).select_from(LinhaExtrato).where(
        LinhaExtrato.conta_bancaria_id == conta.id, LinhaExtrato.data <= data, LinhaExtrato.estado == "PENDENTE"))
    return {"conta_id": conta.id, "data": data, "saldo_sistema": saldo["saldo"], "nao_compensado": saldo["nao_compensado"],
            "movimentos_nao_compensados": [{"id": m.id, "data": m.data, "tipo": m.tipo, "valor": m.valor,
                                            "historico": m.historico} for m in nao_comp],
            "linhas_extrato_pendentes": int(extrato or 0), "fechada_ate": conta.data_fechamento}


def fechar_dia(db: Session, conta: ContaBancaria, data: date, saldo_informado: Decimal | None, justificativa: str | None,
               usuario_id: int) -> FechamentoDiario:
    if data > date.today():
        raise RegraNegocio("Não se fecha dia futuro")
    if conta.data_fechamento and data <= conta.data_fechamento:
        raise RegraNegocio(f"Conta já fechada até {conta.data_fechamento:%d/%m/%Y}")
    p = pendencias_dia(db, conta, data)
    diferenca = q(saldo_informado - p["saldo_sistema"]) if saldo_informado is not None else ZERO
    pendente = bool(p["movimentos_nao_compensados"] or p["linhas_extrato_pendentes"] or diferenca)
    if conta.tipo == "CAIXA" and saldo_informado is None:
        raise RegraNegocio("Caixa exige o saldo contado")
    if pendente and not (justificativa or "").strip():
        raise RegraNegocio("Há pendências (não compensados, extrato sem conciliar ou diferença de saldo): justifique")
    f = FechamentoDiario(conta_bancaria_id=conta.id, data=data, saldo_sistema=p["saldo_sistema"],
                         saldo_informado=saldo_informado, diferenca=diferenca,
                         pendencias=json.dumps({"nao_compensados": len(p["movimentos_nao_compensados"]),
                                                "extrato_pendente": p["linhas_extrato_pendentes"]}),
                         justificativa=justificativa, usuario_id=usuario_id, fechado_em=datetime.now())
    db.add(f)
    conta.data_fechamento = data
    db.flush()
    return f


# ---- tesouraria intradia e fluxo projetado ------------------------------------------------------------

def posicao_intradia(db: Session, coligada_id: int, filiais: list[int], data: date) -> dict:
    from app.modules.bancario.models import CANCELADA, LIQUIDADA, REJEITADA, OrdemBancaria
    from app.modules.financeiro_gestao.models import ProgramacaoPagamento
    contas = db.scalars(select(ContaBancaria).where(ContaBancaria.coligada_id == coligada_id, ContaBancaria.ativa)
                        .order_by(ContaBancaria.descricao)).all()
    inicio = financeiro.saldos_contas(db, data - timedelta(days=1))
    linhas = {c.id: {"conta_id": c.id, "conta": c.descricao, "tipo": c.tipo, "saldo_inicial": inicio[c.id]["saldo"],
                     "entradas_realizadas": ZERO, "saidas_realizadas": ZERO, "entradas_previstas": ZERO,
                     "saidas_previstas": ZERO} for c in contas}
    for m in db.scalars(select(MovimentoBancario).where(MovimentoBancario.conta_bancaria_id.in_(list(linhas) or [0]),
                                                        MovimentoBancario.data == data,
                                                        MovimentoBancario.estornado.is_(False))):
        linhas[m.conta_bancaria_id]["entradas_realizadas" if m.tipo == "CREDITO" else "saidas_realizadas"] += m.valor
    programados = set()
    for pr in db.scalars(select(ProgramacaoPagamento).where(ProgramacaoPagamento.data_programada == data,
                                                            ProgramacaoPagamento.estado == "PROGRAMADA")):
        if pr.conta_bancaria_id in linhas:
            linhas[pr.conta_bancaria_id]["saidas_previstas"] += pr.valor
            programados.add(pr.titulo_id)
    for o in db.scalars(select(OrdemBancaria).where(OrdemBancaria.coligada_id == coligada_id,
                                                    OrdemBancaria.data_agendada == data,
                                                    OrdemBancaria.estado.not_in((LIQUIDADA, CANCELADA, REJEITADA)))):
        if o.titulo_id not in programados:
            programados.add(o.titulo_id)
            conv_conta = _conta_do_convenio(db, o.convenio_id)
            if conv_conta in linhas:
                linhas[conv_conta]["saidas_previstas"] += o.valor
    sem_conta = {"entradas": ZERO, "saidas": ZERO}
    for t in db.scalars(select(Titulo).where(Titulo.filial_id.in_(filiais or [0]), Titulo.status.in_(PENDENTES),
                                             Titulo.data_previsao_baixa == data, Titulo.adiantamento.is_(False))):
        if t.id in programados:
            continue
        campo = "entradas_previstas" if t.tipo == RECEBER else "saidas_previstas"
        if t.conta_prevista_id in linhas:
            linhas[t.conta_prevista_id][campo] += t.saldo
        else:
            sem_conta["entradas" if t.tipo == RECEBER else "saidas"] += t.saldo
    saida = []
    for l in linhas.values():
        l["saldo_atual"] = q(l["saldo_inicial"] + l["entradas_realizadas"] - l["saidas_realizadas"])
        l["saldo_projetado"] = q(l["saldo_atual"] + l["entradas_previstas"] - l["saidas_previstas"])
        l["alerta"] = l["saldo_projetado"] < 0
        saida.append(l)
    total = {k: q(sum((l[k] for l in saida), ZERO)) for k in ("saldo_inicial", "entradas_realizadas", "saidas_realizadas",
                                                               "entradas_previstas", "saidas_previstas", "saldo_atual",
                                                               "saldo_projetado")}
    total["saldo_projetado"] = q(total["saldo_projetado"] + sem_conta["entradas"] - sem_conta["saidas"])
    return {"data": data, "contas": saida, "previstos_sem_conta": {k: q(v) for k, v in sem_conta.items()}, "total": total,
            "contas_em_alerta": sum(1 for l in saida if l["alerta"])}


def _conta_do_convenio(db: Session, convenio_id: int) -> int | None:
    from app.modules.bancario.models import ConvenioBancario
    c = db.get(ConvenioBancario, convenio_id)
    return c.conta_bancaria_id if c else None


def fluxo_projetado(db: Session, coligada_id: int, filiais: list[int], inicio: date, fim: date,
                    incluir_pedidos: bool = True, incluir_recorrentes: bool = True) -> dict:
    """Fluxo diário: títulos pela previsão + pedidos aprovados ainda não faturados (pela condição de pagamento)
    + pagamentos recorrentes ainda não gerados."""
    from app.modules.cadastros.models import CondicaoPagamento
    from app.modules.financeiro_gestao.models import PagamentoRecorrente
    from app.modules.financeiro_gestao.models import PERIODICIDADES
    from app.modules.movimentos.models import Movimento, MovimentoItem, TipoMovimento
    dias: dict[date, dict] = defaultdict(lambda: {"entradas": ZERO, "saidas": ZERO, "origens": defaultdict(lambda: ZERO)})

    def somar(d: date, tipo: str, valor: Decimal, origem: str) -> None:
        d = max(d, inicio)
        if d > fim or valor <= 0:
            return
        dias[d]["entradas" if tipo == RECEBER else "saidas"] += valor
        dias[d]["origens"][f"{origem}_{'ENTRADA' if tipo == RECEBER else 'SAIDA'}"] += valor

    for t in db.scalars(select(Titulo).where(Titulo.filial_id.in_(filiais or [0]), Titulo.status.in_(PENDENTES),
                                             Titulo.data_previsao_baixa <= fim)):
        somar(t.data_previsao_baixa, t.tipo, t.saldo, "TITULOS")
    if incluir_pedidos:
        tipos = {tp.id: tp for tp in db.scalars(select(TipoMovimento))}
        for mov in db.scalars(select(Movimento).where(Movimento.filial_id.in_(filiais or [0]),
                                                      Movimento.status.in_(("ABERTO", "APROVADO", "ATENDIDO_PARCIAL")))):
            tp = tipos.get(mov.tipo_id)
            destino = tipos.get(tp.tipo_destino_id) if tp and tp.tipo_destino_id else None
            if not tp or tp.efeito_financeiro != "NENHUM" or not destino or destino.efeito_financeiro == "NENHUM":
                continue
            itens = db.scalars(select(MovimentoItem).where(MovimentoItem.movimento_id == mov.id)).all()
            pendente = q(sum((i.valor_total * (i.quantidade - i.quantidade_atendida) / i.quantidade
                              for i in itens if i.quantidade), ZERO))
            if pendente <= 0:
                continue
            cond = db.get(CondicaoPagamento, mov.condicao_pagamento_id) if mov.condicao_pagamento_id else None
            prazos = [int(x) for x in (cond.dias if cond else "0").split(",") if x.strip()] or [0]
            for prazo, parte in zip(prazos, _dividir(pendente, len(prazos))):
                somar(max(mov.data_emissao, date.today()) + timedelta(days=prazo), destino.efeito_financeiro, parte, "PEDIDOS")
    if incluir_recorrentes:
        for rec in db.scalars(select(PagamentoRecorrente).where(PagamentoRecorrente.filial_id.in_(filiais or [0]),
                                                                PagamentoRecorrente.ativa.is_(True))):
            for c in calc.competencias(_competencia_de(inicio), _competencia_de(fim)):
                a, m = (int(x) for x in c.split("-"))
                if (rec.ultima_competencia and c <= rec.ultima_competencia) or date(a, m, 1) < rec.inicio.replace(day=1) \
                        or (rec.fim and date(a, m, 1) > rec.fim):
                    continue
                if ((a * 12 + m) - (rec.inicio.year * 12 + rec.inicio.month)) % PERIODICIDADES[rec.periodicidade]:
                    continue
                somar(date(a, m, min(rec.dia_vencimento, monthrange(a, m)[1])), rec.tipo, rec.valor, "RECORRENTES")
    saldo = q(sum((v["saldo"] for k, v in financeiro.saldos_contas(db, inicio - timedelta(days=1)).items()
                   if db.get(ContaBancaria, k).coligada_id == coligada_id), ZERO))
    saida = []
    for d in sorted(dias):
        v = dias[d]
        saldo = q(saldo + v["entradas"] - v["saidas"])
        saida.append({"data": d, "entradas": q(v["entradas"]), "saidas": q(v["saidas"]), "saldo": saldo,
                      "origens": {k: q(x) for k, x in v["origens"].items()}})
    return {"inicio": inicio, "fim": fim, "dias": saida, "saldo_final": saldo,
            "menor_saldo": min((d["saldo"] for d in saida), default=saldo)}


def _dividir(valor: Decimal, n: int) -> list[Decimal]:
    parte = q(valor / n)
    return [parte] * (n - 1) + [q(valor - parte * (n - 1))]


# ---- régua de cobrança -------------------------------------------------------------------------

def _mensagem(etapa: EtapaRegua, t: Titulo, data: date) -> str:
    return (etapa.mensagem.replace("{cliente}", t.parceiro.nome).replace("{documento}", f"{t.prefixo}{t.numero}/{t.parcela}")
            .replace("{valor}", f"R$ {t.saldo:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
            .replace("{vencimento}", f"{t.vencimento:%d/%m/%Y}").replace("{dias}", str((data - t.vencimento).days)))


def _email_parceiro(destino: str, assunto: str, corpo: str) -> bool:
    import smtplib
    from email.message import EmailMessage

    from app.config import settings
    if not settings.smtp_host or not destino:
        return False
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = assunto, settings.smtp_remetente, destino
    msg.set_content(corpo)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_porta, timeout=10) as smtp:
            if settings.smtp_tls:
                smtp.starttls()
            if settings.smtp_usuario:
                smtp.login(settings.smtp_usuario, settings.smtp_senha)
            smtp.send_message(msg)
        return True
    except (OSError, smtplib.SMTPException):
        return False


TIPO_OCORRENCIA = {"LEMBRETE": "LEMBRETE", "EMAIL": "EMAIL", "SMS": "SMS", "WHATSAPP": "WHATSAPP", "LIGACAO": "LIGACAO",
                   "CARTA": "CARTA", "BLOQUEIO_CREDITO": "BLOQUEIO", "NEGATIVACAO": "NEGATIVACAO", "PROTESTO": "PROTESTO"}
JANELA_DIAS = 7  # uma etapa atrasada (agendador parado) ainda roda até 7 dias depois; depois disso é pulada


def executar_reguas(db: Session, data: date) -> dict:
    from app.modules.cadastros.mestres_models import BloqueioCredito
    from app.modules.financeiro_gestao import service as fg
    resumo = defaultdict(int)
    for regua in db.scalars(select(ReguaCobranca).where(ReguaCobranca.ativa.is_(True))):
        etapas = db.scalars(select(EtapaRegua).where(EtapaRegua.regua_id == regua.id).order_by(EtapaRegua.dias)).all()
        st = select(Titulo).where(Titulo.tipo == RECEBER, Titulo.status.in_(PENDENTES), Titulo.adiantamento.is_(False),
                                  Titulo.saldo >= regua.valor_minimo)
        for t in db.scalars(st.where(Titulo.em_disputa.is_(False))):  # claude-2 — V10: disputa sai da régua
            if regua.grupo_parceiro_id and t.parceiro.grupo_id != regua.grupo_parceiro_id:
                continue
            for e in etapas:
                alvo = t.vencimento + timedelta(days=e.dias)
                if not (alvo <= data <= alvo + timedelta(days=JANELA_DIAS)):
                    continue
                if db.scalar(select(ExecucaoRegua.id).where(ExecucaoRegua.etapa_id == e.id, ExecucaoRegua.titulo_id == t.id)):
                    continue
                texto = _mensagem(e, t, data)
                resultado = "registrado"
                if e.acao in ("EMAIL", "LEMBRETE"):
                    resultado = "e-mail enviado" if _email_parceiro(t.parceiro.email, f"Cobrança {t.numero}", texto) \
                        else "e-mail não enviado (sem SMTP ou sem e-mail do cliente)"
                elif e.acao == "BLOQUEIO_CREDITO":
                    db.add(BloqueioCredito(parceiro_id=t.parceiro_id, inicio=data,
                                           motivo=f"Régua {regua.descricao}: {t.prefixo}{t.numero}/{t.parcela} vencido"[:300]))
                    resultado = "crédito bloqueado"
                elif e.acao in ("NEGATIVACAO", "PROTESTO", "SMS", "WHATSAPP", "CARTA", "LIGACAO"):
                    resultado = "na fila para envio manual ou pelo conector do provedor"
                oc = None
                if not (e.acao in ("NEGATIVACAO", "PROTESTO") and t.vencimento >= data):
                    oc = fg.registrar_ocorrencia(db, titulo=t, tipo=TIPO_OCORRENCIA[e.acao], descricao=f"[Régua] {texto}"[:255],
                                                 data=data, contato=t.parceiro.email, valor_prometido=None,
                                                 data_promessa=None, proxima_acao=None, acordo_id=None, usuario_id=None)
                db.add(ExecucaoRegua(etapa_id=e.id, titulo_id=t.id, data=data, resultado=resultado[:200],
                                     ocorrencia_id=oc.id if oc else None))
                resumo[e.acao] += 1
    db.flush()
    return dict(resumo)


def fila_manual(db: Session, acoes: tuple[str, ...] = ("NEGATIVACAO", "PROTESTO", "SMS", "WHATSAPP", "CARTA", "LIGACAO")) -> list[dict]:
    saida = []
    for ex, e, t in db.execute(select(ExecucaoRegua, EtapaRegua, Titulo).join(EtapaRegua, EtapaRegua.id == ExecucaoRegua.etapa_id)
                               .join(Titulo, Titulo.id == ExecucaoRegua.titulo_id).where(EtapaRegua.acao.in_(acoes),
                                                                                       Titulo.status.in_(PENDENTES),
                                                                                       Titulo.em_disputa.is_(False))
                               .order_by(ExecucaoRegua.data.desc())):
        saida.append({"execucao_id": ex.id, "acao": e.acao, "data": ex.data, "cliente": t.parceiro.nome,
                      "documento_cliente": t.parceiro.cpf_cnpj, "telefone": t.parceiro.telefone, "email": t.parceiro.email,
                      "titulo": f"{t.prefixo}{t.numero}/{t.parcela}", "vencimento": t.vencimento, "saldo": t.saldo,
                      "mensagem": _mensagem(e, t, ex.data),
                      # claude-2 — V10 (AUT-048): prioridade = saldo x dias de atraso
                      "dias_atraso": max((date.today() - t.vencimento).days, 0),
                      "score": float(t.saldo * max((date.today() - t.vencimento).days, 1))})
    saida.sort(key=lambda i: -i["score"])
    return saida
