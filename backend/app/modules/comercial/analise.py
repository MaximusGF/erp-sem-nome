"""Gestão comercial: metas, visão de carteira do vendedor, extrato e pagamento de comissão, catálogo B2B e
revenue operations (funil, conversão, previsão, margem consolidada e relatórios prontos).

Os números de venda vêm das notas de venda concluídas (`movimentos`), descontadas as devoluções; o pagamento de
comissão vira título a pagar pelo `financeiro.service`.
"""
from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import Parceiro, Produto, Vendedor
from app.modules.comercial import service as crm
from app.modules.comercial.models import (
    Carteira, Catalogo, CatalogoCliente, CatalogoItem, ComissaoLancamento, ComissaoPagamento, Equipe, EquipeMembro,
    Lead, Meta, Oportunidade, Orcamento, PedidoB2B,
)
from app.modules.comercial.operacao import disponibilidade
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero_coligada
from app.modules.estoque.models import LocalEstoque
from app.modules.financeiro import service as financeiro
from app.modules.movimentos import service as movimentos
from app.modules.movimentos.models import CANCELADO, CONCLUIDO, Movimento, TipoMovimento
from app.modules.movimentos.schemas import ItemIn, MovimentoIn

CEM = Decimal(100)


def periodo_da_competencia(competencia: str) -> tuple[date, date]:
    ano, mes = (int(x) for x in competencia.split("-"))
    return date(ano, mes, 1), date(ano, mes, monthrange(ano, mes)[1])


def validar_periodo(de: date, ate: date) -> None:
    if de > ate:
        raise RegraNegocio("Período inválido: o início é posterior ao fim")
    if (ate - de).days > 366:
        raise RegraNegocio("Período máximo de 366 dias")


# ---- base de vendas: notas concluídas menos devoluções ------------------------------------------------------------

def notas_de_venda(db: Session, filiais: list[int], de: date, ate: date) -> list[Movimento]:
    return [m for m in db.scalars(select(Movimento).join(TipoMovimento).where(
        Movimento.filial_id.in_(filiais), Movimento.status == CONCLUIDO, Movimento.data_emissao >= de,
        Movimento.data_emissao <= ate, TipoMovimento.classe == "VENDA", TipoMovimento.efeito_financeiro == "RECEBER",
        TipoMovimento.devolucao.is_(False)))]


def devolucoes_de_venda(db: Session, filiais: list[int], de: date, ate: date) -> list[tuple[Movimento, Movimento]]:
    saida = []
    for d in db.scalars(select(Movimento).join(TipoMovimento).where(
            Movimento.filial_id.in_(filiais), Movimento.status == CONCLUIDO, Movimento.data_emissao >= de,
            Movimento.data_emissao <= ate, TipoMovimento.classe == "VENDA", TipoMovimento.devolucao)):
        origem = db.get(Movimento, d.movimento_origem_id) if d.movimento_origem_id else None
        if origem is not None:
            saida.append((d, origem))
    return saida


def linhas_de_venda(db: Session, filiais: list[int], de: date, ate: date) -> list[dict]:
    """Uma linha por item: receita líquida de desconto e custo (CMV). Devolução entra negativa."""
    linhas = []
    for n in notas_de_venda(db, filiais, de, ate):
        for i in n.itens:
            linhas.append({"nota_id": n.id, "data": n.data_emissao, "vendedor_id": n.vendedor_id,
                           "cliente_id": n.parceiro_id, "produto_id": i.produto_id, "quantidade": i.quantidade,
                           "receita": i.valor_bruto - i.valor_desconto, "custo": q(i.quantidade * i.custo_unitario)})
    for d, origem in devolucoes_de_venda(db, filiais, de, ate):
        for i in d.itens:
            linhas.append({"nota_id": d.id, "data": d.data_emissao, "vendedor_id": origem.vendedor_id,
                           "cliente_id": d.parceiro_id, "produto_id": i.produto_id, "quantidade": -i.quantidade,
                           "receita": -(i.valor_bruto - i.valor_desconto),
                           "custo": -q(i.quantidade * i.custo_unitario)})
    return linhas


def _nomes(db: Session, modelo, ids, campo: str = "nome") -> dict:
    ids = {i for i in ids if i}
    return {o.id: getattr(o, campo) for o in db.scalars(select(modelo).where(modelo.id.in_(ids)))} if ids else {}


# ---- metas de vendas ------------------------------------------------------------------------------------------------

def salvar_meta(db: Session, coligada_id: int, dados, m: Meta | None = None) -> Meta:
    if bool(dados.vendedor_id) == bool(dados.equipe_id):
        raise RegraNegocio("Informe o vendedor ou a equipe da meta (um dos dois)")
    crm.vendedor(db, dados.vendedor_id, coligada_id)
    crm.equipe(db, dados.equipe_id, coligada_id)
    duplicado = select(Meta.id).where(
        Meta.coligada_id == coligada_id, Meta.competencia == dados.competencia, Meta.indicador == dados.indicador,
        Meta.vendedor_id == dados.vendedor_id if dados.vendedor_id else Meta.vendedor_id.is_(None),
        Meta.equipe_id == dados.equipe_id if dados.equipe_id else Meta.equipe_id.is_(None))
    if m is not None:
        duplicado = duplicado.where(Meta.id != m.id)
    if db.scalar(duplicado):
        raise RegraNegocio(f"Já existe meta de {dados.indicador.lower()} para este "
                           f"{'vendedor' if dados.vendedor_id else 'equipe'} em {dados.competencia}")
    if m is None:
        m = Meta(coligada_id=coligada_id)
        db.add(m)
    for campo in ("competencia", "vendedor_id", "equipe_id", "indicador", "valor_meta", "observacao"):
        setattr(m, campo, getattr(dados, campo))
    db.flush()
    return m


def _vendedores_da_meta(db: Session, m: Meta) -> list[int]:
    if m.vendedor_id:
        return [m.vendedor_id]
    return list(db.scalars(select(EquipeMembro.vendedor_id).where(EquipeMembro.equipe_id == m.equipe_id)))


def realizado(db: Session, filiais: list[int], competencia: str, vendedores: list[int], indicador: str,
              linhas: list[dict] | None = None) -> Decimal:
    de, ate = periodo_da_competencia(competencia)
    if indicador == "PEDIDOS":
        return Decimal(sum(1 for m in db.scalars(select(Movimento).join(TipoMovimento).where(
            Movimento.filial_id.in_(filiais), Movimento.data_emissao >= de, Movimento.data_emissao <= ate,
            Movimento.status != CANCELADO, TipoMovimento.classe == "VENDA", TipoMovimento.tipo_destino_id.is_not(None),
            Movimento.vendedor_id.in_(vendedores or [0])))))
    linhas = linhas if linhas is not None else linhas_de_venda(db, filiais, de, ate)
    minhas = [l for l in linhas if l["vendedor_id"] in vendedores]
    if indicador == "FATURAMENTO":
        return q(sum((l["receita"] for l in minhas), ZERO))
    if indicador == "MARGEM":
        return q(sum((l["receita"] - l["custo"] for l in minhas), ZERO))
    # NOVOS_CLIENTES: clientes cuja primeira compra (nota concluída) caiu na competência
    novos = 0
    for cliente_id in {l["cliente_id"] for l in minhas if l["receita"] > 0}:
        anterior = db.scalar(select(Movimento.id).join(TipoMovimento).where(
            Movimento.parceiro_id == cliente_id, Movimento.status == CONCLUIDO, Movimento.data_emissao < de,
            TipoMovimento.classe == "VENDA", TipoMovimento.efeito_financeiro == "RECEBER").limit(1))
        novos += 0 if anterior else 1
    return Decimal(novos)


def painel_metas(db: Session, coligada_id: int, filiais: list[int], competencia: str) -> list[dict]:
    de, ate = periodo_da_competencia(competencia)
    linhas = linhas_de_venda(db, filiais, de, ate)
    hoje = date.today()
    decorridos = (min(hoje, ate) - de).days + 1 if hoje >= de else 0
    dias = (ate - de).days + 1
    saida = []
    for m in db.scalars(select(Meta).where(Meta.coligada_id == coligada_id, Meta.competencia == competencia)
                        .order_by(Meta.indicador, Meta.id)):
        ids = _vendedores_da_meta(db, m)
        real = realizado(db, filiais, competencia, ids, m.indicador, linhas)
        projecao = q(real / decorridos * dias) if 0 < decorridos < dias else real
        if m.vendedor_id:
            alvo = db.get(Vendedor, m.vendedor_id).nome
        else:
            e = db.get(Equipe, m.equipe_id)
            alvo = f"Equipe {e.codigo} — {e.nome}"
        saida.append({"id": m.id, "competencia": m.competencia, "indicador": m.indicador, "alvo": alvo,
                      "vendedor_id": m.vendedor_id, "equipe_id": m.equipe_id, "valor_meta": m.valor_meta,
                      "realizado": real, "atingimento": q(real / m.valor_meta * CEM) if m.valor_meta else ZERO,
                      "projecao": projecao, "projecao_atingimento": q(projecao / m.valor_meta * CEM),
                      "observacao": m.observacao})
    return saida


# ---- visão de carteira do vendedor ------------------------------------------------------------------------------------

def visao_carteira(db: Session, coligada_id: int, filiais: list[int], vendedor_id: int | None = None,
                   filtro=None) -> dict:
    """`filtro`: cláusula do escopo por registro (o vendedor só vê a carteira dele)."""
    stmt = select(Carteira).where(Carteira.coligada_id == coligada_id, Carteira.fim.is_(None))
    if filtro is not None:
        stmt = stmt.where(filtro)
    if vendedor_id:
        stmt = stmt.where(Carteira.vendedor_id == vendedor_id)
    vinculos = list(db.scalars(stmt))
    hoje = date.today()
    linhas = linhas_de_venda(db, filiais, hoje - timedelta(days=365), hoje)
    por_cliente: dict[int, dict] = defaultdict(lambda: {"faturamento": ZERO, "margem": ZERO, "ultima": None})
    for l in linhas:
        c = por_cliente[l["cliente_id"]]
        c["faturamento"] += l["receita"]
        c["margem"] += l["receita"] - l["custo"]
        if l["receita"] > 0 and (c["ultima"] is None or l["data"] > c["ultima"]):
            c["ultima"] = l["data"]
    clientes = _nomes(db, Parceiro, [v.cliente_id for v in vinculos])
    vendedores = _nomes(db, Vendedor, [v.vendedor_id for v in vinculos])
    ops = list(db.scalars(select(Oportunidade).where(Oportunidade.coligada_id == coligada_id,
                                                     Oportunidade.estado == "ABERTA")))
    orcs = list(db.scalars(select(Orcamento).where(Orcamento.coligada_id == coligada_id,
                                                   Orcamento.estado.in_(("RASCUNHO", "EM_APROVACAO", "ENVIADO",
                                                                         "ACEITO")))))
    itens = []
    for v in vinculos:
        dados = por_cliente.get(v.cliente_id, {"faturamento": ZERO, "margem": ZERO, "ultima": None})
        dias = (hoje - dados["ultima"]).days if dados["ultima"] else None
        abertas = [o for o in ops if o.cliente_id == v.cliente_id]
        itens.append({"id": v.id, "cliente_id": v.cliente_id, "cliente": clientes.get(v.cliente_id),
                      "vendedor_id": v.vendedor_id, "vendedor": vendedores.get(v.vendedor_id), "desde": v.inicio,
                      "faturamento_12m": q(dados["faturamento"]), "margem_12m": q(dados["margem"]),
                      "ultima_compra": dados["ultima"], "dias_sem_compra": dias,
                      "oportunidades_abertas": len(abertas),
                      "pipeline": q(sum((o.valor_estimado for o in abertas), ZERO)),
                      "orcamentos_abertos": sum(1 for o in orcs if o.cliente_id == v.cliente_id),
                      "situacao": "SEM_COMPRA" if dias is None else "INATIVO" if dias > 90 else
                      "ATENCAO" if dias > 60 else "ATIVO"})
    itens.sort(key=lambda x: -x["faturamento_12m"])
    return {"clientes": itens, "total_clientes": len(itens),
            "faturamento_12m": q(sum((i["faturamento_12m"] for i in itens), ZERO)),
            "inativos": sum(1 for i in itens if i["situacao"] in ("INATIVO", "SEM_COMPRA")),
            "pipeline": q(sum((i["pipeline"] for i in itens), ZERO))}


# ---- comissões: apuração, extrato e pagamento ---------------------------------------------------------------------

def _lancar(db: Session, coligada_id: int, filial_id: int | None, competencia: str, tipo: str, beneficiario_id: int,
            nome: str, origem: str, origem_id: int, documento: str, base: Decimal, percentual: Decimal,
            valor: Decimal) -> bool:
    existe = db.scalar(select(ComissaoLancamento.id).where(
        ComissaoLancamento.origem == origem, ComissaoLancamento.origem_id == origem_id,
        ComissaoLancamento.beneficiario_tipo == tipo, ComissaoLancamento.beneficiario_id == beneficiario_id))
    if existe or valor == 0:
        return False
    db.add(ComissaoLancamento(coligada_id=coligada_id, filial_id=filial_id, competencia=competencia,
                              beneficiario_tipo=tipo, beneficiario_id=beneficiario_id, beneficiario_nome=nome[:120],
                              origem=origem, origem_id=origem_id, documento=documento[:60], base=q(base),
                              percentual=percentual, valor=q(valor), estado="A_PAGAR"))
    return True


def apurar_comissoes(db: Session, coligada_id: int, filiais: list[int], competencia: str) -> dict:
    """Vendas (notas concluídas) pelo percentual do vendedor, devoluções negativas e as comissões apuradas na
    Central de Formalizações. Reapurar não duplica; nota cancelada estorna o que ainda não foi pago."""
    from app.modules.formalizacao.models import Formalizacao, Participante
    de, ate = periodo_da_competencia(competencia)
    criados = 0
    for n in notas_de_venda(db, filiais, de, ate):
        v = db.get(Vendedor, n.vendedor_id) if n.vendedor_id else None
        if v is None or not v.comissao_percentual:
            continue
        base = n.valor_produtos - n.valor_desconto
        criados += _lancar(db, coligada_id, n.filial_id, competencia, "VENDEDOR", v.id, v.nome, "NOTA", n.id,
                           f"NF {n.numero}", base, v.comissao_percentual, base * v.comissao_percentual / CEM)
    for d, origem in devolucoes_de_venda(db, filiais, de, ate):
        v = db.get(Vendedor, origem.vendedor_id) if origem.vendedor_id else None
        if v is None or not v.comissao_percentual:
            continue
        base = -(d.valor_produtos - d.valor_desconto)
        criados += _lancar(db, coligada_id, d.filial_id, competencia, "VENDEDOR", v.id, v.nome, "DEVOLUCAO", d.id,
                           f"Devolução {d.numero} da NF {origem.numero}", base, v.comissao_percentual,
                           base * v.comissao_percentual / CEM)
    inicio, fim = datetime.combine(de, datetime.min.time()), datetime.combine(ate, datetime.max.time())
    for p, f in db.execute(select(Participante, Formalizacao).join(Formalizacao).where(
            Formalizacao.coligada_id == coligada_id, Participante.estado == "APURADA",
            Participante.apurada_em >= inicio, Participante.apurada_em <= fim)):
        tipo, ident = ("USUARIO", p.usuario_id) if p.usuario_id else ("PARCEIRO", p.parceiro_id)
        if not ident:
            continue
        base = f.margem_valor if p.base_calculo == "MARGEM" else f.valor_liquido
        criados += _lancar(db, coligada_id, f.filial_id, competencia, tipo, ident, p.nome, "FORMALIZACAO", p.id,
                           f"Formalização {f.numero}/{f.versao} ({p.papel.lower()})", base, p.percentual,
                           p.valor_apurado)
    estornados = 0
    for lanc in db.scalars(select(ComissaoLancamento).where(ComissaoLancamento.coligada_id == coligada_id,
                                                            ComissaoLancamento.estado == "A_PAGAR")):
        if lanc.origem in ("NOTA", "DEVOLUCAO"):
            cancelado = (db.get(Movimento, lanc.origem_id).status == CANCELADO)
        elif lanc.origem == "FORMALIZACAO":
            cancelado = db.get(Participante, lanc.origem_id).estado == "ESTORNADA"
        else:
            cancelado = False
        if cancelado:
            lanc.estado = "ESTORNADA"
            estornados += 1
    db.flush()
    return {"competencia": competencia, "lancamentos_criados": criados, "estornados": estornados}


def ajuste_comissao(db: Session, coligada_id: int, dados) -> ComissaoLancamento:
    v = crm.vendedor(db, dados.vendedor_id, coligada_id)
    if dados.valor == 0:
        raise RegraNegocio("Ajuste de valor zero não tem efeito")
    numero = proximo_numero_coligada(db, coligada_id, "CRM-COMAJ")
    _lancar(db, coligada_id, None, dados.competencia, "VENDEDOR", v.id, v.nome, "AJUSTE", numero,
            f"Ajuste: {dados.motivo}", dados.valor, ZERO, dados.valor)
    db.flush()
    return db.scalar(select(ComissaoLancamento).where(ComissaoLancamento.origem == "AJUSTE",
                                                      ComissaoLancamento.origem_id == numero))


def extrato_comissoes(db: Session, coligada_id: int, competencia: str | None = None, beneficiario_tipo: str | None = None,
                      beneficiario_id: int | None = None) -> list[dict]:
    stmt = select(ComissaoLancamento).where(ComissaoLancamento.coligada_id == coligada_id)
    if competencia:
        stmt = stmt.where(ComissaoLancamento.competencia == competencia)
    if beneficiario_tipo:
        stmt = stmt.where(ComissaoLancamento.beneficiario_tipo == beneficiario_tipo)
    if beneficiario_id:
        stmt = stmt.where(ComissaoLancamento.beneficiario_id == beneficiario_id)
    grupos: dict[tuple, dict] = {}
    for l in db.scalars(stmt.order_by(ComissaoLancamento.competencia, ComissaoLancamento.id)):
        g = grupos.setdefault((l.beneficiario_tipo, l.beneficiario_id), {
            "beneficiario_tipo": l.beneficiario_tipo, "beneficiario_id": l.beneficiario_id,
            "beneficiario": l.beneficiario_nome, "a_pagar": ZERO, "pago": ZERO, "estornado": ZERO, "lancamentos": []})
        chave = {"A_PAGAR": "a_pagar", "PAGA": "pago", "ESTORNADA": "estornado"}[l.estado]
        g[chave] += l.valor
        g["lancamentos"].append({"id": l.id, "competencia": l.competencia, "origem": l.origem, "documento": l.documento,
                                 "base": l.base, "percentual": l.percentual, "valor": l.valor, "estado": l.estado,
                                 "pagamento_id": l.pagamento_id})
    return [{**g, "a_pagar": q(g["a_pagar"]), "pago": q(g["pago"]), "estornado": q(g["estornado"])}
            for g in grupos.values()]


def pagar_comissoes(db: Session, coligada_id: int, filial: Filial, dados) -> ComissaoPagamento:
    from app.modules.formalizacao.models import Participante
    lancs = []
    for i in dict.fromkeys(dados.lancamentos):
        l = db.get(ComissaoLancamento, i)
        if l is None or l.coligada_id != coligada_id:
            raise RegraNegocio(f"Lançamento de comissão {i} não encontrado")
        if l.estado != "A_PAGAR":
            raise RegraNegocio(f"Lançamento {i} ({l.documento}) está {l.estado}: não entra no pagamento")
        lancs.append(l)
    if len({(l.beneficiario_tipo, l.beneficiario_id) for l in lancs}) > 1:
        raise RegraNegocio("Um pagamento reúne lançamentos de um só beneficiário")
    total = q(sum((l.valor for l in lancs), ZERO))
    if total <= 0:
        raise RegraNegocio(f"Saldo de comissão não positivo (R$ {total}): nada a pagar")
    favorecido = db.get(Parceiro, dados.favorecido_id)
    if favorecido is None or not favorecido.ativo or favorecido.coligada_id not in (None, coligada_id):
        raise RegraNegocio("Favorecido não encontrado ou inativo")
    if not favorecido.eh_fornecedor:
        raise RegraNegocio(f"{favorecido.nome} precisa estar cadastrado como fornecedor para o contas a pagar")
    if dados.vencimento < date.today():
        raise RegraNegocio("Vencimento do pagamento não pode estar no passado")
    primeiro = lancs[0]
    pag = ComissaoPagamento(coligada_id=coligada_id, filial_id=filial.id,
                            numero=proximo_numero_coligada(db, coligada_id, "CRM-COMPG"),
                            beneficiario_tipo=primeiro.beneficiario_tipo, beneficiario_id=primeiro.beneficiario_id,
                            beneficiario_nome=primeiro.beneficiario_nome, favorecido_id=favorecido.id,
                            vencimento=dados.vencimento, valor_total=total, estado="GERADO",
                            usuario_id=crm.usuario_id(db))
    db.add(pag)
    db.flush()
    competencias = ", ".join(sorted({l.competencia for l in lancs}))
    financeiro.gerar_titulos(db, filial_id=filial.id, tipo="PAGAR", prefixo="COM", numero=str(pag.numero),
                             parceiro_id=favorecido.id, natureza_id=None, emissao=date.today(), total=total,
                             vencimentos=[dados.vencimento], origem="COMISSAO", origem_id=pag.id,
                             historico=f"Comissão {primeiro.beneficiario_nome} ({competencias})"[:200])
    for l in lancs:
        l.estado, l.pagamento_id = "PAGA", pag.id
        if l.origem == "FORMALIZACAO":
            participante = db.get(Participante, l.origem_id)
            if participante and participante.estado == "APURADA":
                participante.estado = "PAGA"
    db.flush()
    return pag


def cancelar_pagamento(db: Session, pag: ComissaoPagamento, motivo: str) -> ComissaoPagamento:
    from app.modules.formalizacao.models import Participante
    if pag.estado != "GERADO":
        raise RegraNegocio("Pagamento já cancelado")
    titulos = financeiro.titulos_da_origem(db, "COMISSAO", pag.id)
    if any((t.valor_baixado or ZERO) > 0 for t in titulos):
        raise RegraNegocio("O título da comissão já foi pago: estorne a baixa no financeiro antes")
    financeiro.cancelar_titulos_da_origem(db, "COMISSAO", pag.id)
    for l in db.scalars(select(ComissaoLancamento).where(ComissaoLancamento.pagamento_id == pag.id)):
        l.estado, l.pagamento_id = "A_PAGAR", None
        if l.origem == "FORMALIZACAO":
            participante = db.get(Participante, l.origem_id)
            if participante and participante.estado == "PAGA":
                participante.estado = "APURADA"
    pag.estado = "CANCELADO"
    crm.evento(db, pag.coligada_id, "COMISSAO_PAGAMENTO", pag.id, "CANCELAR", "GERADO", "CANCELADO", motivo)
    db.flush()
    return pag


# ---- catálogo B2B -------------------------------------------------------------------------------------------------

def salvar_catalogo(db: Session, coligada_id: int, dados, c: Catalogo | None = None) -> Catalogo:
    if c is not None and c.estado == "ENCERRADO":
        raise RegraNegocio("Catálogo encerrado não pode ser alterado")
    duplicado = select(Catalogo.id).where(Catalogo.coligada_id == coligada_id, Catalogo.codigo == dados.codigo.upper())
    if c is not None:
        duplicado = duplicado.where(Catalogo.id != c.id)
    if db.scalar(duplicado):
        raise RegraNegocio(f"Já existe o catálogo {dados.codigo.upper()}")
    crm.canal(db, dados.canal_id, coligada_id)
    crm.tabela(db, dados.tabela_preco_id)
    crm.condicao(db, dados.condicao_pagamento_id)
    if dados.vigencia_inicio and dados.vigencia_fim and dados.vigencia_fim < dados.vigencia_inicio:
        raise RegraNegocio("Fim da vigência anterior ao início")
    ids = [i.produto_id for i in dados.itens]
    if len(ids) != len(set(ids)):
        raise RegraNegocio("Produto repetido no catálogo")
    for n, i in enumerate(dados.itens, start=1):
        p = crm.produto(db, i.produto_id, coligada_id, n)
        if (i.quantidade_minima / i.multiplo) % 1:
            raise RegraNegocio(f"{p.codigo}: quantidade mínima deve ser múltipla de {crm.num(i.multiplo)}")
    for cliente_id in dados.clientes:
        crm.cliente(db, cliente_id, coligada_id)
    if c is None:
        c = Catalogo(coligada_id=coligada_id, estado="RASCUNHO")
        db.add(c)
    for campo in ("nome", "canal_id", "tabela_preco_id", "condicao_pagamento_id", "vigencia_inicio", "vigencia_fim",
                  "pedido_minimo"):
        setattr(c, campo, getattr(dados, campo))
    c.codigo = dados.codigo.upper()
    c.itens.clear()
    c.clientes.clear()
    db.flush()
    c.itens.extend(CatalogoItem(**i.model_dump()) for i in dados.itens)
    c.clientes.extend(CatalogoCliente(cliente_id=x) for x in dict.fromkeys(dados.clientes))
    db.flush()
    if c.estado == "PUBLICADO":
        _validar_publicacao(db, c)
    return c


def preco_catalogo(db: Session, c: Catalogo, i: CatalogoItem) -> Decimal:
    if i.preco is not None:
        return i.preco
    return crm.preco_tabela(db, db.get(Produto, i.produto_id), c.tabela_preco_id, date.today())


def _validar_publicacao(db: Session, c: Catalogo) -> None:
    ativos = [i for i in c.itens if i.ativo]
    if not ativos:
        raise RegraNegocio("Catálogo sem itens ativos não pode ser publicado")
    if not c.condicao_pagamento_id:
        raise RegraNegocio("Informe a condição de pagamento dos pedidos do catálogo")
    if not c.clientes:
        raise RegraNegocio("Habilite ao menos um cliente no catálogo")
    for i in ativos:
        if preco_catalogo(db, c, i) <= 0:
            raise RegraNegocio(f"{db.get(Produto, i.produto_id).codigo} sem preço no catálogo nem na tabela")


def publicar_catalogo(db: Session, c: Catalogo) -> Catalogo:
    if c.estado != "RASCUNHO":
        raise RegraNegocio(f"Catálogo {c.estado.lower()} não pode ser publicado")
    _validar_publicacao(db, c)
    c.estado, c.publicado_em = "PUBLICADO", datetime.now()
    db.flush()
    return c


def encerrar_catalogo(db: Session, c: Catalogo) -> Catalogo:
    if c.estado == "ENCERRADO":
        raise RegraNegocio("Catálogo já encerrado")
    c.estado = "ENCERRADO"
    db.flush()
    return c


def _acesso(c: Catalogo, cliente_id: int) -> None:
    hoje = date.today()
    if c.estado != "PUBLICADO":
        raise RegraNegocio("Catálogo não está publicado")
    if not ((c.vigencia_inicio or date.min) <= hoje <= (c.vigencia_fim or date.max)):
        raise RegraNegocio("Catálogo fora da vigência")
    if cliente_id not in {x.cliente_id for x in c.clientes}:
        raise RegraNegocio("Cliente não habilitado neste catálogo")


def vitrine(db: Session, c: Catalogo, cliente_id: int, filial: Filial) -> dict:
    _acesso(c, cliente_id)
    locais = list(db.scalars(select(LocalEstoque.id).where(LocalEstoque.filial_id == filial.id, LocalEstoque.ativo)))
    itens = []
    for i in sorted((i for i in c.itens if i.ativo), key=lambda x: (not x.destaque, x.id)):
        p = db.get(Produto, i.produto_id)
        disponivel = sum((disponibilidade(db, p.id, l)["disponivel"] for l in locais), ZERO) \
            if p.controla_estoque else None
        itens.append({"produto_id": p.id, "codigo": p.codigo, "descricao": p.descricao, "unidade": p.unidade,
                      "preco": preco_catalogo(db, c, i), "quantidade_minima": i.quantidade_minima,
                      "multiplo": i.multiplo, "destaque": i.destaque, "disponivel": disponivel})
    return {"catalogo": c.codigo, "nome": c.nome, "pedido_minimo": c.pedido_minimo, "itens": itens}


def pedido_b2b(db: Session, c: Catalogo, filial: Filial, dados) -> PedidoB2B:
    _acesso(c, dados.cliente_id)
    por_produto = {i.produto_id: i for i in c.itens if i.ativo}
    itens, total = [], ZERO
    for n, d in enumerate(dados.itens, start=1):
        i = por_produto.get(d.produto_id)
        if i is None:
            raise RegraNegocio(f"Item {n}: produto fora do catálogo")
        p = db.get(Produto, d.produto_id)
        if d.quantidade < i.quantidade_minima:
            raise RegraNegocio(f"{p.codigo}: quantidade mínima {crm.num(i.quantidade_minima)}")
        if (d.quantidade / i.multiplo) % 1:
            raise RegraNegocio(f"{p.codigo}: quantidade deve ser múltipla de {crm.num(i.multiplo)}")
        preco = preco_catalogo(db, c, i)
        itens.append(ItemIn(produto_id=p.id, quantidade=d.quantidade, preco_unitario=preco))
        total += q(d.quantidade * preco)
    if total < c.pedido_minimo:
        raise RegraNegocio(f"Pedido de R$ {q(total)} abaixo do mínimo do catálogo (R$ {c.pedido_minimo})")
    tipo = crm.tipo_pedido_venda(db)
    pedido = movimentos.salvar(db, filial, MovimentoIn(
        tipo_id=tipo.id, parceiro_id=dados.cliente_id, condicao_pagamento_id=c.condicao_pagamento_id,
        tabela_preco_id=c.tabela_preco_id, observacao=f"Pedido B2B pelo catálogo {c.codigo}", itens=itens))
    registro = PedidoB2B(catalogo_id=c.id, filial_id=filial.id, cliente_id=dados.cliente_id, movimento_id=pedido.id,
                         valor_total=pedido.valor_total)
    db.add(registro)
    db.flush()
    return registro


# ---- revenue operations e relatórios prontos -------------------------------------------------------------------------

def revops(db: Session, coligada_id: int, filiais: list[int], de: date, ate: date) -> dict:
    validar_periodo(de, ate)
    inicio, fim = datetime.combine(de, datetime.min.time()), datetime.combine(ate, datetime.max.time())
    leads = list(db.scalars(select(Lead).where(Lead.coligada_id == coligada_id, Lead.data_operacao >= de,
                                               Lead.data_operacao <= ate)))
    ops = list(db.scalars(select(Oportunidade).where(Oportunidade.coligada_id == coligada_id,
                                                     Oportunidade.filial_id.in_(filiais))))
    criadas = [o for o in ops if o.criado_em and inicio <= o.criado_em <= fim]
    ganhas = [o for o in ops if o.estado == "GANHA" and o.fechada_em and inicio <= o.fechada_em <= fim]
    perdidas = [o for o in ops if o.estado == "PERDIDA" and o.fechada_em and inicio <= o.fechada_em <= fim]
    abertas = [o for o in ops if o.estado == "ABERTA"]
    ciclo = [(o.fechada_em - o.criado_em).days for o in ganhas if o.criado_em]
    motivos: dict[str, int] = defaultdict(int)
    for o in perdidas:
        motivos[o.motivo_perda or "sem motivo"] += 1
    orcs = list(db.scalars(select(Orcamento).where(Orcamento.coligada_id == coligada_id,
                                                   Orcamento.filial_id.in_(filiais), Orcamento.data_operacao >= de,
                                                   Orcamento.data_operacao <= ate, Orcamento.versao == 1)))
    numeros_convertidos = {o.numero for o in db.scalars(select(Orcamento).where(
        Orcamento.coligada_id == coligada_id, Orcamento.estado == "CONVERTIDO"))}
    linhas = linhas_de_venda(db, filiais, de, ate)
    receita = q(sum((l["receita"] for l in linhas), ZERO))
    custo = q(sum((l["custo"] for l in linhas), ZERO))
    pipeline = q(sum((o.valor_estimado for o in abertas), ZERO))
    ponderado = q(sum((o.valor_estimado * o.probabilidade / CEM for o in abertas), ZERO))
    previsao_periodo = q(sum((o.valor_estimado * o.probabilidade / CEM for o in abertas
                              if o.data_fechamento_prevista and de <= o.data_fechamento_prevista <= ate), ZERO))
    metas = q(sum((m.valor_meta for m in db.scalars(select(Meta).where(
        Meta.coligada_id == coligada_id, Meta.indicador == "FATURAMENTO", Meta.vendedor_id.is_not(None),
        Meta.competencia >= f"{de:%Y-%m}", Meta.competencia <= f"{ate:%Y-%m}"))), ZERO))
    falta = metas - receita
    decisoes = len(ganhas) + len(perdidas)
    return {
        "periodo": {"de": de, "ate": ate},
        "leads": {"recebidos": len(leads), "convertidos": sum(1 for x in leads if x.estado == "CONVERTIDO"),
                  "desqualificados": sum(1 for x in leads if x.estado == "DESQUALIFICADO"),
                  "conversao": q(Decimal(sum(1 for x in leads if x.estado == "CONVERTIDO")) / len(leads) * CEM)
                  if leads else ZERO},
        "oportunidades": {"criadas": len(criadas), "ganhas": len(ganhas), "perdidas": len(perdidas),
                          "taxa_ganho": q(Decimal(len(ganhas)) / decisoes * CEM) if decisoes else ZERO,
                          "ciclo_medio_dias": q(Decimal(sum(ciclo)) / len(ciclo), 1) if ciclo else None,
                          "ticket_medio": q(sum((o.valor_estimado for o in ganhas), ZERO) / len(ganhas))
                          if ganhas else ZERO,
                          "motivos_perda": sorted(({"motivo": k, "quantidade": v} for k, v in motivos.items()),
                                                  key=lambda x: -x["quantidade"])},
        "pipeline": {"aberto": pipeline, "ponderado": ponderado, "previsao_no_periodo": previsao_periodo,
                     "por_estagio": [{k: col[k] for k in ("nome", "tipo", "quantidade", "valor", "ponderado")}
                                     for col in crm.kanban(db, coligada_id, filiais)["colunas"]]},
        "orcamentos": {"emitidos": len(orcs), "convertidos": sum(1 for o in orcs if o.numero in numeros_convertidos),
                       "conversao": q(Decimal(sum(1 for o in orcs if o.numero in numeros_convertidos)) / len(orcs)
                                      * CEM) if orcs else ZERO},
        "vendas": {"receita": receita, "custo": custo, "margem": q(receita - custo),
                   "margem_percentual": q((receita - custo) / receita * CEM) if receita else ZERO,
                   "meta": metas, "atingimento": q(receita / metas * CEM) if metas else None,
                   "cobertura_pipeline": q(ponderado / falta, 2) if falta > 0 else None},
        "margem_formalizacoes": margem_formalizacoes(db, coligada_id, inicio, fim),
    }


def margem_formalizacoes(db: Session, coligada_id: int, inicio: datetime, fim: datetime) -> list[dict]:
    """Gestão consolidada da margem das formalizações (Comercial IJP), por marca."""
    from app.modules.formalizacao.models import CANCELADA, DISTRATADA, REPROVADA, Formalizacao, Marca
    grupos: dict[int, dict] = {}
    for f in db.scalars(select(Formalizacao).where(Formalizacao.coligada_id == coligada_id,
                                                   Formalizacao.estado.not_in((CANCELADA, DISTRATADA, REPROVADA)))):
        quando = f.formalizada_em or f.criado_em
        if quando is None or not (inicio <= quando <= fim):
            continue
        g = grupos.setdefault(f.marca_id, {"marca_id": f.marca_id, "formalizacoes": 0, "valor_liquido": ZERO,
                                           "margem_valor": ZERO, "abaixo_minima": 0})
        g["formalizacoes"] += 1
        g["valor_liquido"] += f.valor_liquido
        g["margem_valor"] += f.margem_valor
        m = db.get(Marca, f.marca_id)
        if m and m.margem_minima is not None and f.margem_percentual < m.margem_minima:
            g["abaixo_minima"] += 1
    marcas = _nomes(db, Marca, grupos, "codigo")
    return [{**g, "marca": marcas.get(g["marca_id"]), "valor_liquido": q(g["valor_liquido"]),
             "margem_valor": q(g["margem_valor"]),
             "margem_percentual": q(g["margem_valor"] / g["valor_liquido"] * CEM) if g["valor_liquido"] else ZERO}
            for g in grupos.values()]


def relatorio(db: Session, filiais: list[int], tipo: str, de: date, ate: date) -> dict:
    """Relatórios comerciais prontos: vendas por vendedor, cliente ou produto e curva ABC de clientes."""
    validar_periodo(de, ate)
    chave = {"vendedor": "vendedor_id", "cliente": "cliente_id", "produto": "produto_id", "abc": "cliente_id"}.get(tipo)
    if chave is None:
        raise RegraNegocio("Relatório desconhecido: use vendedor, cliente, produto ou abc")
    linhas = linhas_de_venda(db, filiais, de, ate)
    grupos: dict = defaultdict(lambda: {"receita": ZERO, "custo": ZERO, "quantidade": ZERO, "notas": set()})
    for l in linhas:
        g = grupos[l[chave]]
        g["receita"] += l["receita"]
        g["custo"] += l["custo"]
        g["quantidade"] += l["quantidade"]
        g["notas"].add(l["nota_id"])
    total = sum((g["receita"] for g in grupos.values()), ZERO)
    modelo, campo = {"vendedor_id": (Vendedor, "nome"), "cliente_id": (Parceiro, "nome"),
                     "produto_id": (Produto, "descricao")}[chave]
    nomes = _nomes(db, modelo, grupos, campo)
    saida, acumulado = [], ZERO
    for ident, g in sorted(grupos.items(), key=lambda kv: -kv[1]["receita"]):
        receita, custo = q(g["receita"]), q(g["custo"])
        participacao = q(receita / total * CEM) if total else ZERO
        acumulado += participacao
        linha = {"id": ident, "nome": nomes.get(ident, "(sem vendedor)" if ident is None else str(ident)),
                 "documentos": len(g["notas"]), "quantidade": g["quantidade"], "receita": receita, "custo": custo,
                 "margem": receita - custo, "margem_percentual": q((receita - custo) / receita * CEM) if receita else ZERO,
                 "participacao": participacao}
        if tipo == "abc":
            linha["acumulado"] = q(acumulado)
            linha["classe"] = "A" if acumulado - participacao < 80 else "B" if acumulado - participacao < 95 else "C"
        saida.append(linha)
    return {"tipo": tipo, "de": de, "ate": ate, "total_receita": q(total), "linhas": saida}
