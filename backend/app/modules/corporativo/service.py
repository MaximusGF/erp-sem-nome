"""Regras da administração corporativa. Sem commit; a rota confirma."""
import json
import re
from calendar import monthrange
from datetime import date, datetime, timedelta
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, feriados_nacionais, q
from app.modules.core.models import Coligada, Filial, ReservaNumeracao, SequenciaConfig, SequenciaDocumento
from app.modules.corporativo.models import (
    CentroResultado, CentroResultadoCusto, CienciaPolitica, Cotacao, DataEspecial, ExpedienteFilial, GrupoEconomico,
    Moeda, ParticipacaoGrupo, Politica, UnidadeEmpresa, UnidadeNegocio, VersaoPolitica, VisualizacaoPolitica,
)


def _sobrepoe(a_ini: date, a_fim: date | None, b_ini: date, b_fim: date | None) -> bool:
    return a_ini <= (b_fim or date.max) and b_ini <= (a_fim or date.max)


# ---- grupo econômico (ERP-0001) ------------------------------------------------------------------

def validar_grupo(db: Session, g: GrupoEconomico) -> None:
    if not g.integrantes:
        raise RegraNegocio("Informe as empresas integrantes")
    vistos: dict[int, list] = {}
    for i in g.integrantes:
        if not 0 < i.percentual <= 100:
            raise RegraNegocio("Participação entre 0 e 100%")
        if i.saida and i.saida < i.entrada:
            raise RegraNegocio("Saída antes da entrada")
        for outro in vistos.get(i.coligada_id, []):
            if _sobrepoe(i.entrada, i.saida, outro.entrada, outro.saida):
                raise RegraNegocio("A mesma empresa aparece duas vezes no mesmo período")
        vistos.setdefault(i.coligada_id, []).append(i)
    if g.controladora_id not in vistos:
        raise RegraNegocio("A controladora deve estar entre as integrantes")
    # uma empresa não participa de dois grupos ativos no mesmo período
    for i in g.integrantes:
        conflito = db.execute(select(ParticipacaoGrupo, GrupoEconomico).join(
            GrupoEconomico, GrupoEconomico.id == ParticipacaoGrupo.grupo_id).where(
            ParticipacaoGrupo.coligada_id == i.coligada_id, GrupoEconomico.id != (g.id or 0),
            GrupoEconomico.situacao == "ATIVO")).all()
        for p, outro in conflito:
            if _sobrepoe(i.entrada, i.saida, p.entrada, p.saida):
                raise RegraNegocio(f"A empresa já integra o grupo {outro.codigo} no período")


def integrantes_em(g: GrupoEconomico, data: date) -> list[ParticipacaoGrupo]:
    return [i for i in g.integrantes if i.entrada <= data and (i.saida is None or i.saida >= data)]


def consolidar_grupo(db: Session, g: GrupoEconomico, data: date) -> dict:
    """Consolida as integrantes na data e destaca a participação dos não controladores no PL."""
    from app.modules.contabil import gestao
    from app.modules.contabil import service as contabil
    if not g.consolidacao_ativa:
        raise RegraNegocio("Consolidação desativada para o grupo")
    membros = integrantes_em(g, data)
    if len(membros) < 2:
        raise RegraNegocio("Consolidação exige ao menos duas empresas integrantes na data")
    saida = gestao.consolidar(db, [m.coligada_id for m in membros], data, g.codigo)
    minoritarios = []
    for m in membros:
        if m.percentual >= 100:
            continue
        b = contabil.balanco(db, m.coligada_id, data)
        pl = b["patrimonio_liquido"] + b["resultado_nao_apurado"]
        minoritarios.append({"coligada_id": m.coligada_id, "participacao": float(m.percentual),
                             "patrimonio_liquido": pl, "nao_controladores": q(pl * (100 - m.percentual) / 100)})
    saida["grupo"] = {"id": g.id, "codigo": g.codigo, "razao_social": g.razao_social}
    saida["participacao_nao_controladores"] = minoritarios
    saida["total_nao_controladores"] = q(sum((x["nao_controladores"] for x in minoritarios), ZERO))
    return saida


# ---- unidades de negócio e centros de resultado (ERP-0004, 0007) ---------------------------------

def validar_unidade(u: UnidadeNegocio) -> None:
    hoje = date.today()
    for e in u.empresas:
        if e.vigencia_fim and e.vigencia_fim < e.vigencia_inicio:
            raise RegraNegocio("Vigência final antes da inicial")
    vigentes = [e for e in u.empresas if e.vigencia_inicio <= hoje and (e.vigencia_fim is None or e.vigencia_fim >= hoje)]
    if vigentes and abs(sum(e.percentual_rateio for e in vigentes) - 100) > Decimal("0.01"):
        raise RegraNegocio("O rateio entre as empresas vigentes deve somar 100%")


def validar_centro_resultado(db: Session, c: CentroResultado) -> None:
    if c.periodo_inicial and c.periodo_final and c.periodo_final < c.periodo_inicial:
        raise RegraNegocio("Período final antes do inicial")
    vistos, pai = {c.id}, c.pai_id
    while pai:
        if pai in vistos:
            raise RegraNegocio("Hierarquia circular: o centro não pode descender de si mesmo")
        vistos.add(pai)
        pai = db.scalar(select(CentroResultado.pai_id).where(CentroResultado.id == pai))


def _descendentes(db: Session, c: CentroResultado) -> list[int]:
    ids, fila = [c.id], [c.id]
    while fila:
        filhos = list(db.scalars(select(CentroResultado.id).where(CentroResultado.pai_id.in_(fila))))
        ids += filhos
        fila = filhos
    return ids


def desempenho_centro(db: Session, c: CentroResultado, ano: int) -> dict:
    """Receita e margem dos centros de custo do centro (e dos filhos) no ano, contra as metas."""
    from app.modules.contabil.models import CentroCusto
    from app.modules.controladoria.service import rentabilidade
    ids = _descendentes(db, c)
    ccs = list(db.scalars(select(CentroResultadoCusto.centro_custo_id).where(
        CentroResultadoCusto.centro_resultado_id.in_(ids))))
    coligadas = set(db.scalars(select(CentroCusto.coligada_id).where(CentroCusto.id.in_(ccs or [0]))))
    receita = margem = ZERO
    for col in coligadas:
        for s in rentabilidade(db, col, date(ano, 1, 1), date(ano, 12, 31))["segmentos"]:
            if s["centro_custo_id"] in ccs:
                receita += s["receita"]
                margem += s["margem_operacional"]
    margem_pct = q(margem * 100 / receita) if receita else None
    return {"centro_resultado_id": c.id, "ano": ano, "centros_custo": ccs, "receita": q(receita),
            "margem_operacional": q(margem), "margem_percentual": float(margem_pct) if margem_pct is not None else None,
            "meta_receita": c.meta_receita, "meta_margem": c.meta_margem,
            "atingimento_receita": float(q(receita * 100 / c.meta_receita)) if c.meta_receita else None,
            "margem_na_meta": (margem_pct >= c.meta_margem) if (c.meta_margem is not None and margem_pct is not None) else None}


# ---- moedas e câmbio (ERP-0008) -------------------------------------------------------------

def _cotacao(db: Session, origem: str, destino: str, data: date, tipo: str, validade: int) -> Decimal | None:
    c = db.scalar(select(Cotacao).where(Cotacao.moeda_origem == origem, Cotacao.moeda_destino == destino,
                                        Cotacao.tipo == tipo, Cotacao.data <= data,
                                        Cotacao.data >= data - timedelta(days=validade))
                  .order_by(Cotacao.data.desc()))
    return c.valor if c else None


def taxa(db: Session, origem: str, destino: str, data: date, tipo: str = "PTAX") -> Decimal:
    """Taxa de 1 unidade da origem na destino: direta, inversa ou triangulada pelo real."""
    origem, destino = origem.upper(), destino.upper()
    if origem == destino:
        return Decimal(1)
    moedas = {m.codigo: m for m in db.scalars(select(Moeda).where(Moeda.codigo.in_((origem, destino))))}
    validade = max((m.dias_validade_cotacao for m in moedas.values()), default=5)
    direta = _cotacao(db, origem, destino, data, tipo, validade)
    if direta:
        return direta
    inversa = _cotacao(db, destino, origem, data, tipo, validade)
    if inversa:
        return Decimal(1) / inversa
    if "BRL" not in (origem, destino):
        return taxa(db, origem, "BRL", data, tipo) / taxa(db, destino, "BRL", data, tipo)
    raise RegraNegocio(f"Sem cotação {tipo} de {origem}/{destino} até {validade} dia(s) antes de {data:%d/%m/%Y}")


def converter(db: Session, valor: Decimal, origem: str, destino: str, data: date, tipo: str = "PTAX") -> dict:
    t = taxa(db, origem, destino, data, tipo)
    m = db.scalar(select(Moeda).where(Moeda.codigo == destino.upper()))
    casas = m.casas_decimais if m else 2
    modo = ROUND_DOWN if m and m.arredondamento == "TRUNCAR" else ROUND_HALF_UP
    convertido = (Decimal(valor) * t).quantize(Decimal(1).scaleb(-casas), rounding=modo)
    return {"valor": Decimal(valor), "origem": origem.upper(), "destino": destino.upper(), "data": data, "tipo": tipo,
            "taxa": t.quantize(Decimal("0.00000001")), "convertido": convertido}


def registrar_cotacao(db: Session, origem: str, destino: str, data: date, tipo: str, valor: Decimal, fonte: str,
                      usuario_id: int | None) -> Cotacao:
    if valor <= 0:
        raise RegraNegocio("Cotação deve ser positiva")
    if origem.upper() == destino.upper():
        raise RegraNegocio("Moedas de origem e destino iguais")
    if data > date.today():
        raise RegraNegocio("Cotação com data futura")
    c = db.scalar(select(Cotacao).where(Cotacao.moeda_origem == origem.upper(), Cotacao.moeda_destino == destino.upper(),
                                        Cotacao.data == data, Cotacao.tipo == tipo))
    if c is None:
        c = Cotacao(moeda_origem=origem.upper(), moeda_destino=destino.upper(), data=data, tipo=tipo, valor=valor)
        db.add(c)
    c.valor, c.fonte, c.usuario_id = valor, fonte, usuario_id
    db.flush()
    return c


def importar_cotacoes(db: Session, moeda: str, texto: str, tipo: str, usuario_id: int | None) -> dict:
    """Linhas "data;valor" (dd/mm/aaaa ou aaaa-mm-dd; vírgula ou ponto decimal), como no CSV do Bacen."""
    lidas, erros = 0, []
    for n, linha in enumerate(texto.splitlines(), 1):
        linha = linha.strip()
        if not linha or not re.match(r"^\d", linha):
            continue  # cabeçalho ou linha vazia
        partes = re.split(r"[;\t]", linha)
        try:
            bruto = partes[0].strip()
            data = datetime.strptime(bruto, "%d/%m/%Y").date() if "/" in bruto else date.fromisoformat(bruto)
            valor = Decimal(partes[1].strip().replace(".", "").replace(",", ".") if "," in partes[1] else partes[1].strip())
            registrar_cotacao(db, moeda, "BRL", data, tipo, valor, "ARQUIVO", usuario_id)
            lidas += 1
        except (IndexError, ValueError, ArithmeticError, RegraNegocio) as e:
            erros.append({"linha": n, "conteudo": linha[:60], "erro": str(e) or "formato inválido"})
    return {"importadas": lidas, "erros": erros}


def ler_ptax_olinda(texto: str) -> list[tuple[date, Decimal, Decimal]]:
    """Resposta da API PTAX do Bacen (Olinda): só o boletim de fechamento de cada dia → (data, compra, venda)."""
    saida = {}
    for v in json.loads(texto).get("value", []):
        if v.get("tipoBoletim") not in (None, "Fechamento", "Fechamento PTAX"):
            continue
        d = datetime.strptime(v["dataHoraCotacao"][:10], "%Y-%m-%d").date()
        saida[d] = (d, Decimal(str(v["cotacaoCompra"])), Decimal(str(v["cotacaoVenda"])))
    return [saida[k] for k in sorted(saida)]


def buscar_ptax(db: Session, moeda: str, de: date, ate: date, usuario_id: int | None) -> dict:
    """PTAX oficial (venda = PTAX, compra registrada à parte) pela API pública do Bacen; não exige credencial."""
    import urllib.request
    moeda = moeda.upper()
    url = ("https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/CotacaoMoedaPeriodo(moeda=@moeda,"
           f"dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)?@moeda='{moeda}'&@dataInicial='{de:%m-%d-%Y}'"
           f"&@dataFinalCotacao='{ate:%m-%d-%Y}'&$format=json")
    try:
        with urllib.request.urlopen(url, timeout=20) as r:  # noqa: S310 — URL fixa do Bacen
            texto = r.read().decode("utf-8")
    except OSError as e:
        raise RegraNegocio(f"Não foi possível consultar o Bacen: {e}") from None
    linhas = ler_ptax_olinda(texto)
    for d, compra, venda in linhas:
        registrar_cotacao(db, moeda, "BRL", d, "PTAX", venda, "BCB_PTAX", usuario_id)
        registrar_cotacao(db, moeda, "BRL", d, "COMPRA", compra, "BCB_PTAX", usuario_id)
    return {"importadas": len(linhas)}


# ---- calendário corporativo (ERP-0009) ------------------------------------------------------

def _datas_do_ano(db: Session, filial: Filial | None, ano: int) -> list[dict]:
    nacionais = {d: "Feriado nacional" for d in feriados_nacionais(ano)}
    saida = [{"data": d, "descricao": desc, "natureza": "FERIADO", "abrangencia": "NACIONAL", "bancario": False,
              "origem": "CALCULADO"} for d, desc in sorted(nacionais.items())]
    from app.modules.folha.models import Feriado  # feriados mantidos pelo RH (leitura)
    for f in db.scalars(select(Feriado).where(Feriado.data.between(date(ano, 1, 1), date(ano, 12, 31)))):
        saida.append({"data": f.data, "descricao": f.descricao, "natureza": "FERIADO", "abrangencia": "RH",
                      "bancario": False, "origem": "FOLHA"})
    filtro = [DataEspecial.abrangencia == "NACIONAL"]
    if filial:
        filtro += [(DataEspecial.abrangencia == "ESTADUAL") & (DataEspecial.uf == filial.uf),
                   (DataEspecial.abrangencia == "MUNICIPAL") & (DataEspecial.codigo_ibge == filial.codigo_ibge),
                   (DataEspecial.abrangencia == "FILIAL") & (DataEspecial.filial_id == filial.id)]
    for d in db.scalars(select(DataEspecial).where(or_(*filtro))):
        if d.recorrente:
            try:
                dia = d.data.replace(year=ano)
            except ValueError:  # 29/02
                continue
        elif d.data.year == ano:
            dia = d.data
        else:
            continue
        saida.append({"data": dia, "descricao": d.descricao, "natureza": d.natureza, "abrangencia": d.abrangencia,
                      "bancario": d.bancario, "origem": "CADASTRO", "id": d.id, "compensacao": d.compensacao})
    return sorted(saida, key=lambda x: x["data"])


def _expediente(db: Session, filial_id: int | None) -> ExpedienteFilial:
    e = db.scalar(select(ExpedienteFilial).where(ExpedienteFilial.filial_id == filial_id)) if filial_id else None
    return e or ExpedienteFilial(sabado_util=False, domingo_util=False, ponto_facultativo_util=False)


def nao_uteis(db: Session, filial_id: int | None, ano: int, bancario: bool = False) -> set[date]:
    filial = db.get(Filial, filial_id) if filial_id else None
    exp = _expediente(db, filial_id)
    fechados, extras = set(), set()
    for d in _datas_do_ano(db, filial, ano):
        if d["natureza"] == "EXPEDIENTE_EXTRA":
            extras.add(d["data"])
        elif d["bancario"] and not bancario:
            continue  # só os bancos fecham
        elif d["natureza"] == "PONTO_FACULTATIVO" and exp.ponto_facultativo_util and not bancario:
            continue
        else:
            fechados.add(d["data"])
    for mes in range(1, 13):
        for dia in range(1, monthrange(ano, mes)[1] + 1):
            dt = date(ano, mes, dia)
            fim_semana = (dt.weekday() == 5 and (bancario or not exp.sabado_util)) or \
                (dt.weekday() == 6 and (bancario or not exp.domingo_util))
            if fim_semana:
                fechados.add(dt)
    return fechados if bancario else fechados - extras


def eh_dia_util(db: Session, filial_id: int | None, dia: date, bancario: bool = False) -> bool:
    return dia not in nao_uteis(db, filial_id, dia.year, bancario)


def ajustar_dia_util(db: Session, filial_id: int | None, dia: date, regra: str = "POSTERGAR",
                     bancario: bool = True) -> date:
    if regra == "MANTER":
        return dia
    passo = timedelta(days=1 if regra == "POSTERGAR" else -1)
    cache: dict[int, set[date]] = {}
    while True:
        if dia.year not in cache:
            cache[dia.year] = nao_uteis(db, filial_id, dia.year, bancario)
        if dia not in cache[dia.year]:
            return dia
        dia += passo


def calendario(db: Session, filial_id: int | None, ano: int) -> dict:
    filial = db.get(Filial, filial_id) if filial_id else None
    fechados, bancos = nao_uteis(db, filial_id, ano), nao_uteis(db, filial_id, ano, bancario=True)
    meses = []
    for mes in range(1, 13):
        dias = [date(ano, mes, d) for d in range(1, monthrange(ano, mes)[1] + 1)]
        meses.append({"mes": mes, "dias_uteis": sum(1 for d in dias if d not in fechados),
                      "dias_uteis_bancarios": sum(1 for d in dias if d not in bancos)})
    return {"ano": ano, "filial_id": filial_id, "uf": filial.uf if filial else None,
            "datas": _datas_do_ano(db, filial, ano), "meses": meses,
            "dias_uteis_ano": sum(m["dias_uteis"] for m in meses)}


# ---- central de sequências (ERP-0010) ------------------------------------------------------

def descrever_escopo(db: Session, escopo: str) -> dict:
    base, _, periodo = escopo.partition("#")  # `#AAAA`: sequência do exercício (reinício anual/mensal)
    if periodo:
        d = descrever_escopo(db, base)
        return {**d, "documento": f"{d['documento']} — exercício {periodo}", "periodo": periodo, "escopo_base": base}
    m = re.match(r"^([FC])(\d+):(.+)$", escopo)
    if not m:
        return {"empresa": None, "filial": None, "documento": escopo}
    nivel, ident, chave = m.group(1), int(m.group(2)), m.group(3)
    filial = db.get(Filial, ident) if nivel == "F" else None
    coligada = db.get(Coligada, filial.coligada_id if filial else ident)
    doc = chave
    if (t := re.match(r"^TMOV-(\d+)$", chave)):
        from app.modules.movimentos.models import TipoMovimento
        tipo = db.get(TipoMovimento, int(t.group(1)))
        doc = f"Tipo de movimento {tipo.codigo} {tipo.descricao}" if tipo else chave
    elif (n := re.match(r"^NFE-(\d+)-(\d+)$", chave)):
        doc = f"{'NFC-e' if n.group(1) == '65' else 'NF-e'} modelo {n.group(1)} série {n.group(2)}"
    else:
        doc = {"LCT": "Lançamentos contábeis", "REQ": "Requisições de compra", "OC": "Ordens de compra"}.get(chave, chave)
    return {"empresa": coligada.razao_social if coligada else None, "coligada_id": coligada.id if coligada else None,
            "filial": f"{filial.codigo} {filial.nome_fantasia or filial.razao_social}" if filial else None,
            "documento": doc}


def escopo_visivel(db: Session, escopo: str, coligadas: set[int]) -> bool:
    return descrever_escopo(db, escopo).get("coligada_id") in coligadas


def formatar(cfg: SequenciaConfig | None, numero: int) -> str:
    if cfg is None:
        return str(numero)
    return f"{cfg.prefixo}{str(numero).zfill(cfg.tamanho) if cfg.tamanho else numero}{cfg.sufixo}"


def avancar_sequencia(db: Session, escopo: str, novo_ultimo: int) -> SequenciaDocumento:
    """Pula numeração (ex.: alinhar com o sistema anterior). Nunca retrocede: o número já usado não volta."""
    seq = db.scalar(select(SequenciaDocumento).where(SequenciaDocumento.escopo == escopo).with_for_update())
    if seq is None:
        raise RegraNegocio("Sequência não encontrada")
    if novo_ultimo <= seq.ultimo:
        raise RegraNegocio(f"A sequência só avança: o último número usado é {seq.ultimo}")
    seq.ultimo = novo_ultimo
    db.flush()
    return seq


def reservar_faixa(db: Session, escopo: str, inicio: int, fim: int, motivo: str, expira_em: date | None,
                   usuario_id: int) -> ReservaNumeracao:
    seq = db.scalar(select(SequenciaDocumento).where(SequenciaDocumento.escopo == escopo))
    ultimo = seq.ultimo if seq else 0
    if fim < inicio:
        raise RegraNegocio("Número final menor que o inicial")
    if inicio <= ultimo:
        raise RegraNegocio(f"A faixa deve começar depois do último número usado ({ultimo})")
    if expira_em and expira_em < date.today():
        raise RegraNegocio("Expiração no passado")
    from app.modules.core.service import reservas_vigentes
    for r in reservas_vigentes(db, escopo):
        if inicio <= r.fim and r.inicio <= fim:
            raise RegraNegocio(f"Sobrepõe a reserva {r.inicio}–{r.fim} ({r.motivo})")
    r = ReservaNumeracao(escopo=escopo, inicio=inicio, fim=fim, motivo=motivo, expira_em=expira_em,
                         usuario_id=usuario_id)
    db.add(r)
    db.flush()
    return r


# ---- políticas corporativas (ERP-0011) -------------------------------------------------------

TAMANHO_ANEXO = 5 * 1024 * 1024


def nova_versao(db: Session, p: Politica, alteracao: str, texto: str, usuario_id: int) -> VersaoPolitica:
    if p.estado == "REVOGADA":
        raise RegraNegocio("Política revogada")
    if any(v.estado in ("RASCUNHO", "EM_APROVACAO") for v in p.versoes):
        raise RegraNegocio("Já existe uma revisão em andamento")
    v = VersaoPolitica(politica_id=p.id, revisao=max((v.revisao for v in p.versoes), default=0) + 1,
                       alteracao=alteracao, texto=texto, autor_id=usuario_id)
    p.versoes.append(v)
    db.flush()
    return v


def enviar_versao(v: VersaoPolitica) -> VersaoPolitica:
    if v.estado not in ("RASCUNHO", "REPROVADA"):
        raise RegraNegocio(f"Revisão {v.estado.lower()}")
    v.estado = "EM_APROVACAO"
    return v


def decidir_versao(db: Session, p: Politica, v: VersaoPolitica, aprovar: bool, usuario_id: int,
                   parecer: str | None) -> VersaoPolitica:
    if v.estado != "EM_APROVACAO":
        raise RegraNegocio("Só revisão enviada recebe decisão")
    if v.autor_id == usuario_id:
        raise RegraNegocio("Quem redigiu a revisão não a aprova")
    if p.aprovador_id and p.aprovador_id != usuario_id:
        raise RegraNegocio("Só o aprovador designado decide esta política")
    v.aprovador_id, v.parecer = usuario_id, parecer
    if not aprovar:
        if not (parecer or "").strip():
            raise RegraNegocio("Reprovação exige parecer")
        v.estado = "REPROVADA"
        return v
    conflitos = conflitos_vigencia(db, p)
    if conflitos:
        raise RegraNegocio("Conflito de vigência com política do mesmo tipo e unidade: " + ", ".join(c["codigo"] for c in conflitos)
                           + " — revogue, ajuste a vigência ou restrinja as unidades antes de publicar")
    for anterior in p.versoes:
        if anterior.estado == "APROVADA":
            anterior.estado = "SUBSTITUIDA"
    v.estado, v.aprovada_em = "APROVADA", datetime.now()
    p.estado = "VIGENTE"
    db.flush()
    avisar_publico(db, p, v)
    return v


def conflitos_vigencia(db: Session, p: Politica) -> list[dict]:
    """Outra política VIGENTE do mesmo tipo, com vigência e unidades sobrepostas (vazio = todas as unidades)."""
    import json as _json
    minhas = set(_json.loads(p.unidades or "[]"))
    saida = []
    for o in db.scalars(select(Politica).where(Politica.tipo == p.tipo, Politica.estado == "VIGENTE", Politica.id != p.id)):
        outras = set(_json.loads(o.unidades or "[]"))
        if minhas and outras and not (minhas & outras):
            continue
        if not _sobrepoe(p.vigencia_inicial or date.min, p.vigencia_final, o.vigencia_inicial or date.min, o.vigencia_final):
            continue
        saida.append({"id": o.id, "codigo": o.codigo, "titulo": o.titulo, "vigencia_inicial": o.vigencia_inicial,
                      "vigencia_final": o.vigencia_final, "unidades": sorted(outras)})
    return saida


def versao_vigente(p: Politica) -> VersaoPolitica | None:
    return next((v for v in p.versoes if v.estado == "APROVADA"), None)


def publico(db: Session, p: Politica) -> list:
    """V10 F25: usuários ativos do público-alvo — unidades (empresas vinculadas) e perfis; vazio = todos."""
    from app.modules.core.models import Usuario
    from app.modules.seguranca.models import UsuarioAcesso
    unidades = set(json.loads(p.unidades or "[]"))
    perfis = set(json.loads(getattr(p, "perfis", None) or "[]"))
    usuarios = list(db.scalars(select(Usuario).where(Usuario.ativo.is_(True)).order_by(Usuario.nome)))
    if not unidades and not perfis:
        return usuarios
    coligadas = set(db.scalars(select(UnidadeEmpresa.coligada_id).where(UnidadeEmpresa.unidade_id.in_(unidades))))         if unidades else set()
    saida = []
    for u in usuarios:
        acessos = list(db.scalars(select(UsuarioAcesso).where(UsuarioAcesso.usuario_id == u.id)))
        if unidades and not any(a.coligada_id in coligadas for a in acessos):
            continue
        if perfis and not any(a.perfil_id in perfis for a in acessos):
            continue
        saida.append(u)
    return saida


def no_publico(db: Session, p: Politica, usuario_id: int) -> bool:
    return any(u.id == usuario_id for u in publico(db, p))


def avisar_publico(db: Session, p: Politica, v: VersaoPolitica) -> int:
    """Aviso no sino ao publicar a revisão (só quando a política exige ciência)."""
    if not p.exige_ciencia:
        return 0
    from app.modules.workflow.notificacoes import notificar
    n = 0
    for u in publico(db, p):
        if notificar(db, u.id, "POLITICA", f"Política para ler: {p.titulo}"[:150],
                     f"Revisão {v.revisao} publicada. Leia e registre sua ciência.", "/portal/politicas",
                     f"politica:{v.id}", "AVISO", "POLITICA", v.id):
            n += 1
    return n


def registrar_visualizacao(db: Session, p: Politica, usuario_id: int) -> VisualizacaoPolitica:
    v = versao_vigente(p)
    if v is None or p.estado != "VIGENTE":
        raise RegraNegocio("Política sem versão vigente")
    x = db.scalar(select(VisualizacaoPolitica).where(VisualizacaoPolitica.versao_id == v.id,
                                                     VisualizacaoPolitica.usuario_id == usuario_id))
    if x is None:
        x = VisualizacaoPolitica(versao_id=v.id, usuario_id=usuario_id)
        db.add(x)
        db.flush()
    return x


def registrar_ciencia(db: Session, p: Politica, usuario_id: int, coligada_id: int | None = None,
                      filial_id: int | None = None) -> CienciaPolitica:
    v = versao_vigente(p)
    if v is None or p.estado != "VIGENTE":
        raise RegraNegocio("Política sem versão vigente")
    if not db.scalar(select(VisualizacaoPolitica.id).where(VisualizacaoPolitica.versao_id == v.id,
                                                           VisualizacaoPolitica.usuario_id == usuario_id)):
        raise RegraNegocio("Abra e leia a política antes de registrar a ciência")
    c = db.scalar(select(CienciaPolitica).where(CienciaPolitica.versao_id == v.id,
                                                CienciaPolitica.usuario_id == usuario_id))
    if c is None:
        c = CienciaPolitica(versao_id=v.id, usuario_id=usuario_id)
        db.add(c)
        db.flush()
    if c.documento_id is None and coligada_id and filial_id:  # V10 F25: a ciência também fica no DMS (prova com hash)
        from hashlib import sha256
        from app.modules.core.models import Usuario
        from app.modules.documentos import service as dms
        u = db.get(Usuario, usuario_id)
        corpo = (f"CIÊNCIA DE POLÍTICA\nPolítica: {p.codigo} - {p.titulo}\nRevisão: {v.revisao}\n"
                 f"Hash do texto: {sha256((v.texto or '').encode()).hexdigest()}\n"
                 f"Colaborador: {u.nome if u else usuario_id} (usuário {usuario_id})\n"
                 f"Data/hora: {c.em:%d/%m/%Y %H:%M:%S}\n").encode("utf-8")
        doc = dms.registrar_do_sistema(
            db, coligada_id=coligada_id, filial_id=filial_id, proprietario_id=usuario_id,
            titulo=f"Ciência da política {p.codigo} rev. {v.revisao}", tipo="CIENCIA_POLITICA", area="Compliance",
            nome_arquivo=f"ciencia_{p.codigo}_rev{v.revisao}_u{usuario_id}.txt", conteudo=corpo,
            motivo="Ciência registrada pelo colaborador", tags=f"politica,{p.codigo}")
        c.documento_id = doc.id
    from app.modules.workflow.notificacoes import resolver_origem
    resolver_origem(db, "POLITICA", v.id, usuario_id)  # V10 MEU-T11: aviso encerrado com a ciência
    return c


def ciencias(db: Session, p: Politica) -> dict:
    v = versao_vigente(p)
    if v is None:
        return {"revisao": None, "deram_ciencia": [], "pendentes": []}
    feitas = {c.usuario_id: c.em for c in db.scalars(select(CienciaPolitica).where(CienciaPolitica.versao_id == v.id))}
    usuarios = publico(db, p)
    return {"revisao": v.revisao,
            "deram_ciencia": [{"usuario_id": u.id, "nome": u.nome, "em": feitas[u.id]} for u in usuarios if u.id in feitas],
            "pendentes": [{"usuario_id": u.id, "nome": u.nome} for u in usuarios if u.id not in feitas]}


def pendentes_do_usuario(db: Session, usuario_id: int) -> list[dict]:
    saida = []
    for p in db.scalars(select(Politica).where(Politica.estado == "VIGENTE", Politica.exige_ciencia.is_(True))):
        v = versao_vigente(p)
        if v and not db.scalar(select(CienciaPolitica.id).where(CienciaPolitica.versao_id == v.id,
                                                                CienciaPolitica.usuario_id == usuario_id))                 and no_publico(db, p, usuario_id):
            saida.append({"politica_id": p.id, "codigo": p.codigo, "titulo": p.titulo, "revisao": v.revisao})
    return saida


def unidades_da_politica(p: Politica) -> list[int]:
    return json.loads(p.unidades or "[]")


# ---- organograma (ERP-0005) -----------------------------------------------------------------------

def validar_no(db: Session, no, dados: dict) -> None:
    from app.modules.corporativo.models import TIPOS_NO, NoOrganograma
    if dados["tipo"] not in TIPOS_NO:
        raise RegraNegocio(f"Tipo deve ser {', '.join(TIPOS_NO)}")
    if dados.get("chefe_id") and dados.get("chefe_id") == dados.get("substituto_id"):
        raise RegraNegocio("Chefe e substituto devem ser pessoas diferentes")
    pai_id = dados.get("pai_id")
    if pai_id:
        pai = db.get(NoOrganograma, pai_id)
        if pai is None or pai.coligada_id != no.coligada_id:
            raise RegraNegocio("Área superior não encontrada na coligada")
        atual, vistos = pai, set()
        while atual is not None:  # sem ciclo: a área não pode ficar abaixo de si mesma
            if no.id and atual.id == no.id:
                raise RegraNegocio("A área não pode ficar subordinada a ela mesma ou a uma subordinada sua")
            if atual.id in vistos:
                break
            vistos.add(atual.id)
            atual = db.get(NoOrganograma, atual.pai_id) if atual.pai_id else None
    elif db.scalar(select(NoOrganograma.id).where(NoOrganograma.coligada_id == no.coligada_id, NoOrganograma.pai_id.is_(None),
                                                  NoOrganograma.ativo.is_(True), NoOrganograma.id != (no.id or 0))):
        raise RegraNegocio("O organograma já tem a área do topo: informe a área superior")


def arvore_organograma(db: Session, coligada_id: int, incluir_inativos: bool = False) -> list[dict]:
    from app.modules.core.models import Usuario
    from app.modules.corporativo.models import NoOrganograma
    from app.modules.folha.models import Funcionario
    stmt = select(NoOrganograma).where(NoOrganograma.coligada_id == coligada_id)
    if not incluir_inativos:
        stmt = stmt.where(NoOrganograma.ativo.is_(True))
    nos = list(db.scalars(stmt.order_by(NoOrganograma.ordem, NoOrganograma.nome)))
    usuarios = {u.id: u.nome for u in db.scalars(select(Usuario).where(Usuario.id.in_(
        {n.chefe_id for n in nos if n.chefe_id} | {n.substituto_id for n in nos if n.substituto_id} or {0})))}
    quadro = dict(db.execute(select(Funcionario.departamento_id, func.count()).where(Funcionario.situacao == "ATIVO")
                             .group_by(Funcionario.departamento_id)).all())
    itens = {n.id: {"id": n.id, "codigo": n.codigo, "nome": n.nome, "tipo": n.tipo, "pai_id": n.pai_id, "ativo": n.ativo,
                    "chefe_id": n.chefe_id, "chefe": usuarios.get(n.chefe_id), "substituto_id": n.substituto_id,
                    "substituto": usuarios.get(n.substituto_id), "departamento_id": n.departamento_id,
                    "centro_custo_id": n.centro_custo_id, "filial_id": n.filial_id, "ordem": n.ordem,
                    "pessoas": quadro.get(n.departamento_id, 0) if n.departamento_id else 0, "filhos": []} for n in nos}
    raiz = []
    for item in itens.values():
        (itens[item["pai_id"]]["filhos"] if item["pai_id"] in itens else raiz).append(item)

    def total(item):
        item["pessoas_total"] = item["pessoas"] + sum(total(f) for f in item["filhos"])
        item["sem_chefe"] = item["chefe_id"] is None
        return item["pessoas_total"]
    for r in raiz:
        total(r)
    return raiz


def cadeia_de_chefia(db: Session, no_id: int) -> list[dict]:
    """Da área para o topo: quem responde por cada nível (o substituto quando não há chefe)."""
    from app.modules.core.models import Usuario
    from app.modules.corporativo.models import NoOrganograma
    saida, atual, vistos = [], db.get(NoOrganograma, no_id), set()
    while atual is not None and atual.id not in vistos:
        vistos.add(atual.id)
        responsavel = atual.chefe_id or atual.substituto_id
        u = db.get(Usuario, responsavel) if responsavel else None
        saida.append({"no_id": atual.id, "area": atual.nome, "tipo": atual.tipo, "responsavel_id": responsavel,
                      "responsavel": u.nome if u else None, "e_substituto": not atual.chefe_id and bool(atual.substituto_id)})
        atual = db.get(NoOrganograma, atual.pai_id) if atual.pai_id else None
    return saida


def gestor_da_area(db: Session, coligada_id: int, *, usuario_id: int | None = None,
                   funcionario_id: int | None = None) -> dict | None:
    """Gestor de uma pessoa pelo organograma: o chefe da área dela (o substituto quando o chefe falta ou está inativo),
    subindo na hierarquia quando o responsável é a própria pessoa. Sem caixa no organograma para o departamento,
    usa o responsável do departamento da folha (e os departamentos acima). None quando ninguém responde."""
    from app.modules.core.models import Usuario
    from app.modules.corporativo.models import NoOrganograma
    from app.modules.folha.models import Departamento, Funcionario, IdentidadeFuncionario

    def usuario_de(fid: int | None) -> int | None:
        if not fid:
            return None
        return db.scalar(select(IdentidadeFuncionario.usuario_id).where(
            IdentidadeFuncionario.funcionario_id == fid, IdentidadeFuncionario.status == "VINCULADA"))

    if funcionario_id is None and usuario_id is not None:
        funcionario_id = db.scalar(select(IdentidadeFuncionario.funcionario_id).where(
            IdentidadeFuncionario.usuario_id == usuario_id, IdentidadeFuncionario.status == "VINCULADA"))
    pessoa = usuario_id or usuario_de(funcionario_id)
    f = db.get(Funcionario, funcionario_id) if funcionario_id else None

    def apto(uid: int | None) -> bool:
        if not uid or uid == pessoa:
            return False
        u = db.get(Usuario, uid)
        return bool(u and u.ativo)

    no = None
    if f is not None:
        no = db.scalar(select(NoOrganograma).where(NoOrganograma.coligada_id == coligada_id, NoOrganograma.ativo.is_(True),
                                                   NoOrganograma.departamento_id == f.departamento_id))
    if no is None and pessoa:  # quem chefia uma área responde ao chefe da área de cima
        no = db.scalar(select(NoOrganograma).where(NoOrganograma.coligada_id == coligada_id, NoOrganograma.ativo.is_(True),
                                                   or_(NoOrganograma.chefe_id == pessoa, NoOrganograma.substituto_id == pessoa)))
    vistos = set()
    while no is not None and no.id not in vistos:
        vistos.add(no.id)
        for uid, substituto in ((no.chefe_id, False), (no.substituto_id, True)):
            if apto(uid):
                u = db.get(Usuario, uid)
                return {"usuario_id": uid, "nome": u.nome, "area": no.nome, "origem": "ORGANOGRAMA", "e_substituto": substituto}
        no = db.get(NoOrganograma, no.pai_id) if no.pai_id else None
    dep = db.get(Departamento, f.departamento_id) if f is not None else None
    vistos = set()
    while dep is not None and dep.id not in vistos:
        vistos.add(dep.id)
        uid = usuario_de(dep.responsavel_id)
        if apto(uid):
            u = db.get(Usuario, uid)
            return {"usuario_id": uid, "nome": u.nome, "area": dep.descricao, "origem": "DEPARTAMENTO", "e_substituto": False}
        dep = db.get(Departamento, dep.pai_id) if dep.pai_id else None
    return None


def superior_imediato(db: Session, coligada_id: int, usuario_id: int) -> dict | None:
    """Chefe de quem chefia: para o chefe de uma área, o responsável pela área superior."""
    from app.modules.corporativo.models import NoOrganograma
    no = db.scalar(select(NoOrganograma).where(NoOrganograma.coligada_id == coligada_id, NoOrganograma.ativo.is_(True),
                                               NoOrganograma.chefe_id == usuario_id))
    if no is None:
        return None
    for nivel in cadeia_de_chefia(db, no.id)[1:]:
        if nivel["responsavel_id"] and nivel["responsavel_id"] != usuario_id:
            return nivel
    return None


# ---- vigência da atribuição centro de custo → centro de resultado (v5 IJPN-12-03) ---------------------------

def registrar_vigencia_cr(db: Session, cr_id: int, novos: set[int], hoje: date | None = None) -> None:
    from app.modules.corporativo.models import CentroResultadoCusto, HistoricoCrCusto
    hoje = hoje or date.today()
    atuais = set(db.scalars(select(CentroResultadoCusto.centro_custo_id).where(CentroResultadoCusto.centro_resultado_id == cr_id)))
    for cc in atuais - novos:  # saiu deste CR: encerra a vigência ontem
        for h in db.scalars(select(HistoricoCrCusto).where(HistoricoCrCusto.centro_custo_id == cc, HistoricoCrCusto.centro_resultado_id == cr_id,
                                                           HistoricoCrCusto.vigente_ate.is_(None))):
            h.vigente_ate = max(h.vigente_desde, hoje - timedelta(days=1))
    for cc in novos - atuais:
        db.add(HistoricoCrCusto(centro_custo_id=cc, centro_resultado_id=cr_id, vigente_desde=hoje))
    for cc in novos & atuais:  # já existia antes do histórico: abre a vigência desde sempre
        if not db.scalar(select(HistoricoCrCusto.id).where(HistoricoCrCusto.centro_custo_id == cc, HistoricoCrCusto.centro_resultado_id == cr_id)):
            db.add(HistoricoCrCusto(centro_custo_id=cc, centro_resultado_id=cr_id, vigente_desde=date(2000, 1, 1)))
    db.flush()


def atribuicao_cr(db: Session, data: date) -> list[dict]:
    from app.modules.corporativo.models import CentroResultado, HistoricoCrCusto
    linhas = db.execute(select(HistoricoCrCusto, CentroResultado).join(CentroResultado, CentroResultado.id == HistoricoCrCusto.centro_resultado_id)
                        .where(HistoricoCrCusto.vigente_desde <= data,
                               (HistoricoCrCusto.vigente_ate.is_(None)) | (HistoricoCrCusto.vigente_ate >= data)))
    return [{"centro_custo_id": h.centro_custo_id, "centro_resultado_id": cr.id, "centro_resultado": cr.codigo,
             "vigente_desde": h.vigente_desde, "vigente_ate": h.vigente_ate} for h, cr in linhas]
