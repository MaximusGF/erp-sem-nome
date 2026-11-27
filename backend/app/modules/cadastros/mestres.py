"""Regras dos cadastros mestres complementares. Sem commit; a rota confirma."""
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.mestres_models import (
    AvaliacaoFornecedor, BloqueioCredito, ClassificacaoFiscal, ContatoParceiro, ConversaoUnidade,
    DocumentoFornecedor, EnderecoParceiro, FamiliaProduto, HomologacaoFornecedor, LimiteCreditoCondicao,
    LimiteCreditoGrupo, ParametroCredito, RegraUfClassificacao, UnidadeMedida,
)
from app.modules.cadastros.models import Parceiro, Produto

AVISO_DOCUMENTO_DIAS = 30


# ---- fornecedor (ERP-0013) ------------------------------------------------------------------------

def situacao_documento(d: DocumentoFornecedor, hoje: date | None = None) -> str:
    hoje = hoje or date.today()
    if d.validade is None:
        return "SEM_VALIDADE"
    if d.validade < hoje:
        return "VENCIDO"
    return "VENCE_EM_BREVE" if d.validade <= hoje + timedelta(days=AVISO_DOCUMENTO_DIAS) else "VIGENTE"


def documentos_pendentes(db: Session, parceiro_id: int) -> list[DocumentoFornecedor]:
    return [d for d in db.scalars(select(DocumentoFornecedor).where(DocumentoFornecedor.parceiro_id == parceiro_id,
                                                                    DocumentoFornecedor.obrigatorio.is_(True)))
            if situacao_documento(d) == "VENCIDO"]


def homologacao(db: Session, parceiro_id: int) -> HomologacaoFornecedor | None:
    return db.scalar(select(HomologacaoFornecedor).where(HomologacaoFornecedor.parceiro_id == parceiro_id))


def mudar_situacao_fornecedor(db: Session, h: HomologacaoFornecedor, situacao: str, usuario_id: int,
                              motivo: str | None) -> HomologacaoFornecedor:
    if situacao == "HOMOLOGADO":
        vencidos = documentos_pendentes(db, h.parceiro_id)
        if vencidos:
            raise RegraNegocio("Documentos obrigatórios vencidos: " + ", ".join(d.tipo for d in vencidos))
        if not db.scalar(select(func.count()).select_from(DocumentoFornecedor).where(
                DocumentoFornecedor.parceiro_id == h.parceiro_id, DocumentoFornecedor.obrigatorio.is_(True))):
            raise RegraNegocio("Homologação exige ao menos um documento obrigatório (ex.: CND federal)")
        h.homologado_em, h.homologado_por = date.today(), usuario_id
    elif situacao in ("SUSPENSO", "REPROVADO") and not (motivo or "").strip():
        raise RegraNegocio(f"{situacao.capitalize()} exige motivo")
    h.situacao = situacao
    if motivo:
        h.motivo_bloqueio = motivo
    return h


def fornecedor_apto(db: Session, parceiro: Parceiro, para: str = "COMPRA") -> None:
    """Para compras (lane C) e pagamentos: erra quando o fornecedor está bloqueado, suspenso ou com certidão vencida."""
    if parceiro.bloqueado:
        raise RegraNegocio(f"Fornecedor {parceiro.nome} bloqueado")
    h = homologacao(db, parceiro.id)
    if h is None:
        return  # fornecedor sem processo de homologação não é barrado
    if para == "PAGAMENTO":
        if h.bloqueio_pagamento:
            raise RegraNegocio(f"Pagamentos ao fornecedor {parceiro.nome} bloqueados: {h.motivo_bloqueio or 'sem motivo'}")
        return
    if h.bloqueio_compra:
        raise RegraNegocio(f"Compras do fornecedor {parceiro.nome} bloqueadas: {h.motivo_bloqueio or 'sem motivo'}")
    if h.situacao in ("SUSPENSO", "REPROVADO"):
        raise RegraNegocio(f"Fornecedor {parceiro.nome} {h.situacao.lower()}")
    vencidos = documentos_pendentes(db, parceiro.id)
    if vencidos:
        raise RegraNegocio(f"Fornecedor {parceiro.nome} com documento vencido: " + ", ".join(d.tipo for d in vencidos))


def avaliar_fornecedor(db: Session, parceiro_id: int, dados: dict, usuario_id: int) -> AvaliacaoFornecedor:
    notas = [dados[k] for k in ("qualidade", "prazo", "preco", "atendimento")]
    if any(not 1 <= n <= 5 for n in notas):
        raise RegraNegocio("Notas de 1 a 5")
    a = AvaliacaoFornecedor(parceiro_id=parceiro_id, avaliador_id=usuario_id, nota=q(Decimal(sum(notas)) / 4),
                            data=dados.get("data") or date.today(), **{k: dados[k] for k in
                                                                     ("qualidade", "prazo", "preco", "atendimento")},
                            comentario=dados.get("comentario"))
    db.add(a)
    db.flush()
    return a


def indice_fornecedor(db: Session, parceiro_id: int) -> dict:
    inicio = date.today() - timedelta(days=365)
    avs = db.scalars(select(AvaliacaoFornecedor).where(AvaliacaoFornecedor.parceiro_id == parceiro_id,
                                                       AvaliacaoFornecedor.data >= inicio)).all()
    if not avs:
        return {"avaliacoes": 0, "nota": None, "alerta": False}
    media = q(sum((a.nota for a in avs), ZERO) / len(avs))
    return {"avaliacoes": len(avs), "nota": media,
            "por_criterio": {k: round(sum(getattr(a, k) for a in avs) / len(avs), 2)
                             for k in ("qualidade", "prazo", "preco", "atendimento")},
            "alerta": len(avs) >= 3 and media < Decimal("2.5")}


# ---- crédito do cliente (ERP-0014) ------------------------------------------------------------

def parametros_credito(db: Session) -> ParametroCredito:
    p = db.scalar(select(ParametroCredito))
    if p is None:
        p = ParametroCredito()
        db.add(p)
        db.flush()
    return p


def bloqueios_ativos(db: Session, parceiro_id: int, hoje: date | None = None) -> list[BloqueioCredito]:
    hoje = hoje or date.today()
    return [b for b in db.scalars(select(BloqueioCredito).where(BloqueioCredito.parceiro_id == parceiro_id,
                                                                BloqueioCredito.ativo.is_(True)))
            if b.inicio <= hoje and (b.fim is None or b.fim >= hoje)]


def da_empresa(coligada_id: int | None):
    """claude-2 — CL03/PT10 (27/11): cada empresa olha só os próprios títulos (o parceiro pode ser do grupo).
    `None` = todas (uso interno/administrador)."""
    from app.modules.core.models import Filial
    from app.modules.financeiro.models import Titulo
    if coligada_id is None:
        return Titulo.id.is_not(None)
    return Titulo.filial_id.in_(select(Filial.id).where(Filial.coligada_id == coligada_id))


def _em_aberto(db: Session, parceiros: list[int], coligada_id: int | None = None) -> Decimal:
    from app.modules.financeiro.models import PENDENTES, RECEBER, Titulo
    return Decimal(db.scalar(select(func.coalesce(func.sum(Titulo.saldo), 0)).where(
        Titulo.parceiro_id.in_(parceiros), Titulo.tipo == RECEBER, Titulo.status.in_(PENDENTES),
        Titulo.adiantamento.is_(False), da_empresa(coligada_id))) or 0)


def risco_inadimplencia(db: Session, parceiro_id: int, hoje: date | None = None, coligada_id: int | None = None) -> dict:
    """Pelos últimos 12 meses: atraso médio das baixas, % pago com atraso e vencido em aberto."""
    from app.modules.financeiro.models import PENDENTES, RECEBER, Baixa, Titulo
    hoje = hoje or date.today()
    pagos = db.execute(select(Titulo.vencimento, Baixa.data).join(Baixa, Baixa.titulo_id == Titulo.id).where(
        Titulo.parceiro_id == parceiro_id, Titulo.tipo == RECEBER, Baixa.estornada.is_(False), da_empresa(coligada_id),
        Baixa.data >= hoje - timedelta(days=365))).all()
    atrasos = [max((b - v).days, 0) for v, b in pagos]
    vencido = Decimal(db.scalar(select(func.coalesce(func.sum(Titulo.saldo), 0)).where(
        Titulo.parceiro_id == parceiro_id, Titulo.tipo == RECEBER, Titulo.status.in_(PENDENTES), da_empresa(coligada_id),
        Titulo.vencimento < hoje - timedelta(days=5))) or 0)
    pct_atraso = round(sum(1 for a in atrasos if a > 5) * 100 / len(atrasos), 1) if atrasos else 0.0
    medio = round(sum(atrasos) / len(atrasos), 1) if atrasos else 0.0
    risco = "ALTO" if vencido > 0 and (medio > 15 or pct_atraso > 30) else \
        "MEDIO" if vencido > 0 or medio > 5 or pct_atraso > 15 else "BAIXO"
    return {"risco": risco, "pagamentos_12m": len(atrasos), "atraso_medio_dias": medio,
            "percentual_pago_com_atraso": pct_atraso, "vencido_em_aberto": q(vencido)}


def motivos_credito(db: Session, parceiro: Parceiro, valor: Decimal, condicao_id: int | None = None,
                    hoje: date | None = None, coligada_id: int | None = None) -> list[str]:
    """Todos os motivos que impedem a venda a prazo. A ordem das três primeiras regras é a histórica do
    `financeiro.analisar_credito` (bloqueio, vencido, limite)."""
    from app.modules.financeiro.models import PENDENTES, RECEBER, Titulo
    hoje = hoje or date.today()
    motivos = []
    if parceiro.bloqueado:
        motivos.append(f"Cliente {parceiro.nome} está bloqueado para vendas a prazo")
    for b in bloqueios_ativos(db, parceiro.id, hoje):
        motivos.append(f"Crédito bloqueado desde {b.inicio:%d/%m/%Y}: {b.motivo}")
    par = parametros_credito(db)
    tolerancia = parceiro.dias_tolerancia_atraso or par.bloquear_com_vencido_dias or 0
    if tolerancia > 0:
        vencido = db.scalar(select(func.min(Titulo.vencimento)).where(
            Titulo.parceiro_id == parceiro.id, Titulo.tipo == RECEBER, Titulo.status.in_(PENDENTES),
            Titulo.adiantamento.is_(False), da_empresa(coligada_id)))
        if vencido and (hoje - vencido).days > tolerancia:
            motivos.append(f"Cliente possui título vencido desde {vencido:%d/%m/%Y} (tolerância de {tolerancia} dias)")
    em_aberto = _em_aberto(db, [parceiro.id], coligada_id)
    if parceiro.limite_credito > 0 and q(em_aberto + valor) > parceiro.limite_credito:
        motivos.append(f"Limite de crédito excedido: limite {parceiro.limite_credito}, em aberto {q(em_aberto)}, "
                       f"operação {q(valor)}")
    limite_cond = None
    if condicao_id:
        limite_cond = db.scalar(select(LimiteCreditoCondicao).where(LimiteCreditoCondicao.parceiro_id == parceiro.id,
                                                                    LimiteCreditoCondicao.condicao_id == condicao_id))
        if limite_cond and q(em_aberto + valor) > limite_cond.limite:
            motivos.append(f"Limite para esta condição de pagamento excedido: limite {limite_cond.limite}, "
                           f"em aberto {q(em_aberto)}, operação {q(valor)}")
    if parceiro.grupo_id:
        lg = db.scalar(select(LimiteCreditoGrupo).where(LimiteCreditoGrupo.grupo_id == parceiro.grupo_id))
        if lg:
            membros = list(db.scalars(select(Parceiro.id).where(Parceiro.grupo_id == parceiro.grupo_id)))
            grupo = _em_aberto(db, membros, coligada_id)
            if q(grupo + valor) > lg.limite:
                motivos.append(f"Limite do grupo excedido: limite {lg.limite}, em aberto no grupo {q(grupo)}, "
                               f"operação {q(valor)}")
    if par.exigir_limite and parceiro.limite_credito <= 0 and limite_cond is None:
        motivos.append("Cliente sem limite de crédito cadastrado")
    if par.bloquear_risco_alto and risco_inadimplencia(db, parceiro.id, hoje, coligada_id)["risco"] == "ALTO":
        motivos.append("Cliente com risco de inadimplência alto")
    return motivos


def desbloquear(b: BloqueioCredito, usuario_id: int) -> BloqueioCredito:
    if not b.ativo:
        raise RegraNegocio("Bloqueio já encerrado")
    if b.usuario_id == usuario_id:
        raise RegraNegocio("Quem bloqueou não desbloqueia")
    b.ativo, b.desbloqueado_por, b.desbloqueado_em = False, usuario_id, datetime.now()
    return b


# ---- contatos e endereços (ERP-0015) ------------------------------------------------------------

def salvar_contato(db: Session, c: ContatoParceiro) -> ContatoParceiro:
    if not (c.email or c.telefone):
        raise RegraNegocio("Contato precisa de e-mail ou telefone")
    if c.inicio_vigencia and c.fim_vigencia and c.fim_vigencia < c.inicio_vigencia:
        raise RegraNegocio("Fim da vigência antes do início")
    if c.principal:
        for outro in db.scalars(select(ContatoParceiro).where(ContatoParceiro.parceiro_id == c.parceiro_id,
                                                              ContatoParceiro.papel == c.papel,
                                                              ContatoParceiro.principal.is_(True))):
            if outro is not c:
                outro.principal = False
    db.add(c)
    db.flush()
    return c


def salvar_endereco(db: Session, e: EnderecoParceiro) -> EnderecoParceiro:
    """Um principal por tipo; o principal de faturamento vira o endereço fiscal do parceiro (NF-e)."""
    if e.principal:
        for outro in db.scalars(select(EnderecoParceiro).where(EnderecoParceiro.parceiro_id == e.parceiro_id,
                                                               EnderecoParceiro.tipo == e.tipo,
                                                               EnderecoParceiro.principal.is_(True))):
            if outro is not e:
                outro.principal = False
        if e.tipo == "FATURAMENTO":
            p = db.get(Parceiro, e.parceiro_id)
            if p.inscricao_estadual and e.uf != p.uf:
                raise RegraNegocio(f"A inscrição estadual do parceiro é de {p.uf}: altere a IE no cadastro antes de "
                                   f"mudar o endereço fiscal para {e.uf}")
            for campo in ("cep", "logradouro", "numero", "complemento", "bairro", "cidade", "uf", "codigo_ibge"):
                setattr(p, campo, getattr(e, campo))
    db.add(e)
    db.flush()
    return e


def endereco_para(db: Session, parceiro: Parceiro, tipo: str) -> dict:
    """Endereço principal do tipo; sem ele, o endereço do cadastro do parceiro."""
    e = db.scalar(select(EnderecoParceiro).where(EnderecoParceiro.parceiro_id == parceiro.id,
                                                 EnderecoParceiro.tipo == tipo, EnderecoParceiro.ativo.is_(True))
                  .order_by(EnderecoParceiro.principal.desc(), EnderecoParceiro.id))
    origem = e or parceiro
    return {"origem": "ENDERECO" if e else "CADASTRO", **{c: getattr(origem, c) for c in (
        "cep", "logradouro", "numero", "complemento", "bairro", "cidade", "uf", "codigo_ibge")}}


# ---- marcas e famílias (ERP-0017) ----------------------------------------------------------------

NIVEIS = ["FAMILIA", "GRUPO", "SUBGRUPO", "LINHA"]


def validar_familia(db: Session, f: FamiliaProduto) -> None:
    if f.pai_id is None:
        if f.nivel != "FAMILIA":
            raise RegraNegocio(f"{f.nivel.capitalize()} precisa de um nível superior")
        return
    pai = db.get(FamiliaProduto, f.pai_id)
    if pai is None or pai.id == f.id:
        raise RegraNegocio("Nível superior inválido")
    if NIVEIS.index(f.nivel) != NIVEIS.index(pai.nivel) + 1:
        raise RegraNegocio(f"Abaixo de {pai.nivel.lower()} vem {NIVEIS[NIVEIS.index(pai.nivel) + 1].lower()}"
                           if pai.nivel != "LINHA" else "Linha é o último nível")


def caminho_familia(db: Session, familia_id: int | None) -> list[str]:
    nomes, atual = [], db.get(FamiliaProduto, familia_id) if familia_id else None
    while atual:
        nomes.insert(0, atual.nome)
        atual = db.get(FamiliaProduto, atual.pai_id) if atual.pai_id else None
    return nomes


# ---- unidades de medida (ERP-0018) -----------------------------------------------------------

PADRAO_UNIDADES = [
    ("UN", "Unidade", "QUANTIDADE", 0, False), ("PC", "Peça", "QUANTIDADE", 0, False),
    ("CX", "Caixa", "QUANTIDADE", 0, False), ("PAR", "Par", "QUANTIDADE", 0, False),
    ("DZ", "Dúzia", "QUANTIDADE", 0, False), ("KIT", "Kit", "QUANTIDADE", 0, False),
    ("CJ", "Conjunto", "QUANTIDADE", 0, False), ("SC", "Saco", "QUANTIDADE", 0, False),
    ("KG", "Quilograma", "MASSA", 3, True), ("G", "Grama", "MASSA", 3, True), ("TON", "Tonelada", "MASSA", 3, True),
    ("L", "Litro", "VOLUME", 3, True), ("LT", "Litro (lata)", "VOLUME", 3, True), ("ML", "Mililitro", "VOLUME", 0, True),
    ("M3", "Metro cúbico", "VOLUME", 4, True), ("M", "Metro", "COMPRIMENTO", 3, True),
    ("CM", "Centímetro", "COMPRIMENTO", 2, True), ("M2", "Metro quadrado", "AREA", 3, True),
    ("H", "Hora", "TEMPO", 2, True),
]
CONVERSOES_PADRAO = [("KG", "G", 1000), ("TON", "KG", 1000), ("L", "ML", 1000), ("M", "CM", 100), ("DZ", "UN", 12),
                     ("PAR", "UN", 2)]


def carregar_unidades_padrao(db: Session) -> int:
    existentes = set(db.scalars(select(UnidadeMedida.sigla)))
    novas = 0
    for sigla, desc, dim, casas, fracao in PADRAO_UNIDADES:
        if sigla not in existentes:
            db.add(UnidadeMedida(sigla=sigla, descricao=desc, dimensao=dim, casas_decimais=casas, permite_fracao=fracao))
            novas += 1
    db.flush()
    for o, d, f in CONVERSOES_PADRAO:
        if not db.scalar(select(ConversaoUnidade.id).where(ConversaoUnidade.origem == o, ConversaoUnidade.destino == d,
                                                          ConversaoUnidade.produto_id.is_(None))):
            db.add(ConversaoUnidade(origem=o, destino=d, fator=Decimal(f)))
    db.flush()
    return novas


def unidades_sem_cadastro(db: Session) -> list[dict]:
    cadastradas = set(db.scalars(select(UnidadeMedida.sigla)))
    return [{"sigla": u, "produtos": n} for u, n in db.execute(
        select(Produto.unidade, func.count()).group_by(Produto.unidade)) if u not in cadastradas]


def fator_conversao(db: Session, origem: str, destino: str, produto_id: int | None = None) -> Decimal:
    origem, destino = origem.upper(), destino.upper()
    if origem == destino:
        return Decimal(1)

    def achar(o, d, prod):
        cond = ConversaoUnidade.produto_id == prod if prod else ConversaoUnidade.produto_id.is_(None)
        return db.scalar(select(ConversaoUnidade.fator).where(ConversaoUnidade.origem == o,
                                                              ConversaoUnidade.destino == d, cond))
    for prod in ([produto_id] if produto_id else []) + [None]:  # a regra do produto vale antes da geral
        direto = achar(origem, destino, prod)
        if direto:
            return Decimal(direto)
        inverso = achar(destino, origem, prod)
        if inverso:
            return Decimal(1) / Decimal(inverso)
    raise RegraNegocio(f"Sem conversão de {origem} para {destino}" + (" para o produto" if produto_id else ""))


def validar_quantidade(db: Session, sigla: str, quantidade: Decimal) -> Decimal:
    u = db.scalar(select(UnidadeMedida).where(UnidadeMedida.sigla == sigla.upper()))
    if u is None:
        return quantidade
    if not u.permite_fracao and quantidade != quantidade.to_integral_value():
        raise RegraNegocio(f"A unidade {u.sigla} não aceita quantidade fracionada ({quantidade})")
    return q(quantidade, u.casas_decimais) if u.permite_fracao else quantidade


def converter(db: Session, quantidade: Decimal, origem: str, destino: str, produto_id: int | None = None) -> dict:
    fator = fator_conversao(db, origem, destino, produto_id)
    convertida = Decimal(quantidade) * fator
    validar_quantidade(db, destino, convertida)
    u = db.scalar(select(UnidadeMedida).where(UnidadeMedida.sigla == destino.upper()))
    return {"quantidade": Decimal(quantidade), "origem": origem.upper(), "destino": destino.upper(),
            "fator": fator.quantize(Decimal("0.00000001")),
            "convertida": q(convertida, u.casas_decimais if u else 4)}


# ---- classificações fiscais (ERP-0023) ----------------------------------------------------------

def validar_classificacao(db: Session, c: ClassificacaoFiscal) -> None:
    if len(c.ncm) != 8 or not c.ncm.isdigit():
        raise RegraNegocio("NCM com 8 dígitos")
    if c.vigencia_fim and c.vigencia_fim < c.vigencia_inicio:
        raise RegraNegocio("Fim da vigência antes do início")
    for outra in db.scalars(select(ClassificacaoFiscal).where(ClassificacaoFiscal.ncm == c.ncm,
                                                              ClassificacaoFiscal.id != (c.id or 0))):
        mesmo_escopo = {outra.regime, c.regime} & {"TODOS"} or outra.regime == c.regime
        mesma_op = {outra.operacao, c.operacao} & {"AMBAS"} or outra.operacao == c.operacao
        if mesmo_escopo and mesma_op and c.vigencia_inicio <= (outra.vigencia_fim or date.max) and \
                outra.vigencia_inicio <= (c.vigencia_fim or date.max):
            raise RegraNegocio(f"Vigência sobrepõe a classificação {outra.codigo} do mesmo NCM")


def classificacao_vigente(db: Session, ncm: str, data: date | None = None, operacao: str = "SAIDA") -> ClassificacaoFiscal | None:
    data = data or date.today()
    return db.scalar(select(ClassificacaoFiscal).where(
        ClassificacaoFiscal.ncm == ncm, ClassificacaoFiscal.vigencia_inicio <= data,
        (ClassificacaoFiscal.vigencia_fim.is_(None)) | (ClassificacaoFiscal.vigencia_fim >= data),
        ClassificacaoFiscal.operacao.in_(("AMBAS", operacao))).order_by(ClassificacaoFiscal.vigencia_inicio.desc()))


def regra_uf(db: Session, ncm: str, uf_origem: str, uf_destino: str, data: date | None = None) -> dict | None:
    c = classificacao_vigente(db, ncm, data)
    if c is None:
        return None
    r = db.scalar(select(RegraUfClassificacao).where(RegraUfClassificacao.classificacao_id == c.id,
                                                     RegraUfClassificacao.uf_origem == uf_origem.upper(),
                                                     RegraUfClassificacao.uf_destino == uf_destino.upper()))
    cfop = c.cfop_interno if uf_origem.upper() == uf_destino.upper() else c.cfop_interestadual
    return {"classificacao": c.codigo, "ncm": c.ncm, "cest": c.cest, "cfop": cfop, "beneficio_fiscal": c.beneficio_fiscal,
            "aliquota_ipi": c.aliquota_ipi, "aliquota_icms": r.aliquota_icms if r else None,
            "mva": r.mva if r else None, "fcp": r.fcp if r else None, "excecao": r.excecao if r else None}


def produtos_sem_classificacao(db: Session, data: date | None = None) -> list[dict]:
    saida = []
    for p in db.scalars(select(Produto).where(Produto.ativo.is_(True), Produto.tipo == "PRODUTO").order_by(Produto.codigo)):
        if not p.ncm:
            saida.append({"produto_id": p.id, "codigo": p.codigo, "descricao": p.descricao, "ncm": None,
                          "problema": "Produto sem NCM"})
        elif classificacao_vigente(db, p.ncm, data) is None:
            saida.append({"produto_id": p.id, "codigo": p.codigo, "descricao": p.descricao, "ncm": p.ncm,
                          "problema": "NCM sem classificação vigente"})
    return saida


# ---- ficha técnica e variantes (ERP-0027) -------------------------------------------------------

def ficha_produto(db: Session, produto_id: int) -> dict:
    import json

    from app.modules.cadastros.mestres_models import AtributoProduto, VarianteProduto
    atributos = list(db.scalars(select(AtributoProduto).where(AtributoProduto.produto_id == produto_id)
                                .order_by(AtributoProduto.ordem, AtributoProduto.id)))
    variantes = list(db.scalars(select(VarianteProduto).where(VarianteProduto.produto_pai_id == produto_id)))
    pai = db.scalar(select(VarianteProduto).where(VarianteProduto.produto_id == produto_id))
    produtos = {p.id: p for p in db.scalars(select(Produto).where(Produto.id.in_([v.produto_id for v in variantes] or [0])))}
    eixos = sorted({k for v in variantes for k in json.loads(v.atributos)})
    return {"produto_id": produto_id,
            "ficha": [{"grupo": a.grupo, "nome": a.nome, "valor": a.valor, "unidade": a.unidade} for a in atributos],
            "eixos": eixos,
            "variantes": [{"produto_id": v.produto_id, "codigo": produtos[v.produto_id].codigo,
                           "descricao": produtos[v.produto_id].descricao, "preco": produtos[v.produto_id].preco_venda,
                           "ativo": produtos[v.produto_id].ativo, "atributos": json.loads(v.atributos)}
                          for v in variantes if v.produto_id in produtos],
            "variante_de": pai.produto_pai_id if pai else None,
            "atributos_variante": json.loads(pai.atributos) if pai else None}


def salvar_ficha(db: Session, produto_id: int, atributos: list[dict]) -> None:
    from app.modules.cadastros.mestres_models import AtributoProduto
    nomes = [(a.get("grupo") or "", a["nome"].strip().lower()) for a in atributos]
    if len(set(nomes)) != len(nomes):
        raise RegraNegocio("Característica repetida no mesmo grupo da ficha técnica")
    from app.modules.cadastros import ficha_template  # claude-2 — V10 AUT-078
    produto_ficha = db.get(Produto, produto_id)
    ficha_template.validar_valores(db, produto_ficha.grupo_id if produto_ficha else None, atributos)
    for antigo in db.scalars(select(AtributoProduto).where(AtributoProduto.produto_id == produto_id)):
        db.delete(antigo)
    db.flush()
    for ordem, a in enumerate(atributos):
        db.add(AtributoProduto(produto_id=produto_id, ordem=ordem, **a))
    db.flush()
    if produto_ficha is not None:
        ficha_template.reavaliar(db, produto_ficha)  # claude-2 — V10 AUT-078


def incluir_variante(db: Session, pai_id: int, produto_id: int, atributos: dict) -> None:
    import json

    from app.modules.cadastros.mestres_models import VarianteProduto
    if pai_id == produto_id:
        raise RegraNegocio("O produto não é variante de si mesmo")
    if db.get(Produto, produto_id) is None:
        raise RegraNegocio("Produto da variante não encontrado")
    if db.scalar(select(VarianteProduto.id).where(VarianteProduto.produto_id == pai_id)):
        raise RegraNegocio("O modelo é ele próprio uma variante: use o produto modelo")
    if db.scalar(select(VarianteProduto.id).where(VarianteProduto.produto_pai_id == produto_id)):
        raise RegraNegocio("Esse produto é modelo de outras variantes")
    if db.scalar(select(VarianteProduto.id).where(VarianteProduto.produto_id == produto_id)):
        raise RegraNegocio("Esse produto já é variante de um modelo")
    normalizado = {k.strip().lower(): str(v).strip() for k, v in atributos.items() if str(v).strip()}
    if not normalizado:
        raise RegraNegocio("Informe ao menos um atributo da variante (cor, tamanho...)")
    existentes = [json.loads(v.atributos) for v in db.scalars(select(VarianteProduto).where(VarianteProduto.produto_pai_id == pai_id))]
    if existentes and set(existentes[0]) != set(normalizado):
        raise RegraNegocio(f"As variantes deste modelo usam os atributos {', '.join(sorted(existentes[0]))}")
    if normalizado in existentes:
        raise RegraNegocio("Já existe variante com essa combinação")
    from app.modules.cadastros import ficha_template  # claude-2 — V10 AUT-078
    ficha_template.validar_variante(db, pai_id, normalizado)
    db.add(VarianteProduto(produto_pai_id=pai_id, produto_id=produto_id, atributos=json.dumps(normalizado, ensure_ascii=False)))
    db.flush()


def remover_variante(db: Session, pai_id: int, produto_id: int) -> None:
    from app.modules.cadastros.mestres_models import VarianteProduto
    v = db.scalar(select(VarianteProduto).where(VarianteProduto.produto_pai_id == pai_id, VarianteProduto.produto_id == produto_id))
    if v is None:
        raise RegraNegocio("Variante não encontrada")
    db.delete(v)
    db.flush()
