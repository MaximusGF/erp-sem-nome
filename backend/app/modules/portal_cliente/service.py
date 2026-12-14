"""Regras do portal do cliente e e-commerce (ERP-0291 a ERP-0301) e do atendimento externo de chamados (ERP-0290).

Nada aqui escreve na tabela de outro domínio: o pedido nasce por `movimentos.service.salvar`, a devolução por
`movimentos.service.devolver`, o chamado por `servicos.service.abrir_chamado`, a 2ª via por `cobranca.service`, o
endereço por `cadastros.mestres.salvar_endereco`; preço, estoque, frete e tributos são lidos pelos serviços de
movimentos, estoque, logística e fiscal. Toda consulta é filtrada pelo parceiro da conta externa.
"""
import json
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q, so_digitos
from app.modules.cadastros import mestres
from app.modules.cadastros.mestres_models import (EnderecoParceiro, ImagemProduto, Marca, PerfilCliente,
                                                  ProdutoClassificacao)
from app.modules.cadastros.models import CondicaoPagamento, GrupoEstoque, Parceiro, Produto
from app.modules.core.models import Filial
from app.modules.estoque import service as estoque
from app.modules.estoque.models import LocalEstoque
from app.modules.financeiro.models import PENDENTES, RECEBER, Baixa, Titulo
from app.modules.movimentos import service as movimentos
from app.modules.movimentos.models import Movimento, MovimentoItem, TabelaPreco, TipoMovimento
from app.modules.movimentos.schemas import AtenderIn, ItemAtender, ItemIn, MovimentoIn
from app.modules.portal_cliente.contas import ContextoPortal
from app.modules.portal_cliente.models import (AvaliacaoPortal, Carrinho, ConfigPortal, Cupom, DevolucaoPortal,
                                               ItemCarrinhoPortal, ItemDevolucaoPortal, PedidoPortal, RespostaAvaliacao)
from app.security import agora

CHAMADO_ENCERRADO = ("ENCERRADO", "CANCELADO")
EVENTOS_VISIVEIS = ("ABERTURA", "INTERACAO", "RESPOSTA", "ESTADO", "TRIAGEM", "OS")


# ---- configuração --------------------------------------------------------------------------------

def _loja_ativa(db: Session, ctx: ContextoPortal) -> None:  # claude-2 — 11/12/2026: liga/desliga a loja por empresa
    from app.modules.rastreio.service import loja_ativa  # claude-2
    if not loja_ativa(db, ctx.coligada.id):  # claude-2
        raise RegraNegocio("A loja virtual não está disponível. Fale com a sua loja para novos pedidos.")  # claude-2


def tipo_pedido_padrao(db: Session) -> TipoMovimento | None:
    """Pedido de venda: classe VENDA, sem efeitos próprios e com tipo de destino (faturamento)."""
    return db.scalar(select(TipoMovimento).where(
        TipoMovimento.classe == "VENDA", TipoMovimento.ativo.is_(True), TipoMovimento.devolucao.is_(False),
        TipoMovimento.tipo_destino_id.is_not(None), TipoMovimento.efeito_estoque == "NENHUM",
        TipoMovimento.efeito_financeiro == "NENHUM").order_by(TipoMovimento.id).limit(1))


def config(db: Session, coligada_id: int) -> ConfigPortal:
    cfg = db.scalar(select(ConfigPortal).where(ConfigPortal.coligada_id == coligada_id))
    if cfg is None:
        filial = db.scalar(select(Filial).where(Filial.coligada_id == coligada_id).order_by(Filial.id).limit(1))
        if filial is None:
            raise RegraNegocio("Coligada sem filial para o portal")
        tipo = tipo_pedido_padrao(db)
        cfg = ConfigPortal(coligada_id=coligada_id, filial_id=filial.id, tipo_pedido_id=tipo.id if tipo else None,
                           valor_minimo_pedido=ZERO, prazo_entrega_dias=3, prazo_sem_estoque_dias=15,
                           dias_devolucao=30, aceita_autocadastro=True)
        db.add(cfg)
        db.flush()
    return cfg


def validar_config(db: Session, cfg: ConfigPortal) -> None:
    filial = db.get(Filial, cfg.filial_id)
    if filial is None or filial.coligada_id != cfg.coligada_id:
        raise RegraNegocio("Filial do portal não pertence à coligada")
    if cfg.tipo_pedido_id:
        t = db.get(TipoMovimento, cfg.tipo_pedido_id)
        if t is None or t.classe != "VENDA" or not t.tipo_destino_id or t.devolucao:
            raise RegraNegocio("O tipo do pedido do portal deve ser um pedido de venda (com faturamento)")
    if cfg.tabela_preco_id:
        t = db.get(TabelaPreco, cfg.tabela_preco_id)
        if t is None or not t.ativa:
            raise RegraNegocio("Tabela de preço não encontrada ou inativa")
    if cfg.convenio_id:
        from app.modules.cobranca import service as cobranca
        cobranca.convenio(db, cfg.convenio_id, cfg.coligada_id)
    for i in condicoes_aceitas_ids(cfg):
        if db.get(CondicaoPagamento, i) is None:
            raise RegraNegocio(f"Condição de pagamento {i} não encontrada")


def condicoes_aceitas_ids(cfg: ConfigPortal) -> list[int]:
    return [int(x) for x in (cfg.condicoes or "").split(",") if x.strip().isdigit()]


def validar_cupom(c: Cupom) -> None:
    if not 0 < c.percentual <= 50:
        raise RegraNegocio("Desconto do cupom entre 0,01% e 50%")
    if c.validade_inicio and c.validade_fim and c.validade_fim < c.validade_inicio:
        raise RegraNegocio("Fim da validade antes do início")
    c.codigo = c.codigo.strip().upper()


# ---- preço, estoque e frete ----------------------------------------------------------------------

def tabela_preco(db: Session, ctx: ContextoPortal, cfg: ConfigPortal) -> int | None:
    """Política de preço: a tabela do perfil comercial do cliente; sem ela, a tabela padrão do portal."""
    perfil = db.scalar(select(PerfilCliente).where(PerfilCliente.parceiro_id == ctx.parceiro.id))
    return (perfil.tabela_preco_id if perfil and perfil.tabela_preco_id else None) or cfg.tabela_preco_id


def _tipo_pedido(db: Session, cfg: ConfigPortal) -> TipoMovimento:
    tipo = db.get(TipoMovimento, cfg.tipo_pedido_id) if cfg.tipo_pedido_id else tipo_pedido_padrao(db)
    if tipo is None:
        raise RegraNegocio("Portal sem tipo de pedido de venda configurado")
    return tipo


def preco(db: Session, produto: Produto, tabela_id: int | None, tipo: TipoMovimento) -> Decimal:
    return q(movimentos.preco_sugerido(db, tipo, produto, tabela_id, date.today()))


def estoque_disponivel(db: Session, produto_id: int, filial_id: int) -> Decimal:
    locais = db.scalars(select(LocalEstoque.id).where(LocalEstoque.filial_id == filial_id, LocalEstoque.ativo.is_(True)))
    return sum((estoque.quantidade_disponivel(db, produto_id, l) for l in locais), ZERO)


def estimar_frete(db: Session, ctx: ContextoPortal, uf_destino: str, peso: Decimal, valor: Decimal) -> dict | None:
    """Menor frete entre as tabelas de frete vigentes (logística), da filial do portal até a UF de entrega."""
    from app.modules.logistica import service as logistica
    tabelas = [t for t in logistica.tabelas_vigentes(db, ctx.coligada.id, "RODOVIARIO", ctx.filial.uf, uf_destino,
                                                     date.today()) if t.faixas]
    if not tabelas:
        return None
    cotas = sorted(((logistica.calcular_frete(t, peso, ZERO, valor, ZERO)["total"], t) for t in tabelas),
                   key=lambda c: (c[0], c[1].prazo_dias))
    total, t = cotas[0]
    transp = db.get(Parceiro, t.transportadora_id)
    return {"valor": q(total), "prazo_dias": t.prazo_dias, "transportadora_id": t.transportadora_id,
            "transportadora": transp.nome if transp else None, "tabela": t.descricao}


def _produto_do_catalogo(db: Session, ctx: ContextoPortal, produto_id: int) -> Produto:
    p = db.get(Produto, produto_id)
    if p is None or not p.ativo or p.tipo != "PRODUTO" or p.coligada_id not in (None, ctx.coligada.id):
        raise RegraNegocio("Produto não disponível no catálogo")
    return p


def _marcas(db: Session, ids: list[int]) -> dict[int, str]:
    if not ids:
        return {}
    linhas = db.execute(select(ProdutoClassificacao.produto_id, Marca.nome).join(
        Marca, Marca.id == ProdutoClassificacao.marca_id).where(ProdutoClassificacao.produto_id.in_(ids)))
    return {pid: nome for pid, nome in linhas}


def _com_imagem(db: Session, ids: list[int]) -> set[int]:
    if not ids:
        return set()
    return set(db.scalars(select(ImagemProduto.produto_id).where(ImagemProduto.produto_id.in_(ids))))


def catalogo(db: Session, ctx: ContextoPortal, categoria_id: int | None = None, busca: str | None = None,
             marca_id: int | None = None) -> dict:
    _loja_ativa(db, ctx)  # claude-2 — loja virtual desligada na empresa
    cfg = config(db, ctx.coligada.id)
    tipo, tabela = _tipo_pedido(db, cfg), tabela_preco(db, ctx, cfg)
    st = select(Produto).where(Produto.ativo.is_(True), Produto.tipo == "PRODUTO",
                               or_(Produto.coligada_id.is_(None), Produto.coligada_id == ctx.coligada.id))
    if categoria_id:
        st = st.where(Produto.grupo_id == categoria_id)
    if busca:
        termo = f"%{busca.strip()}%"
        st = st.where(or_(Produto.descricao.ilike(termo), Produto.codigo.ilike(termo), Produto.gtin.ilike(termo)))
    if marca_id:
        st = st.where(Produto.id.in_(select(ProdutoClassificacao.produto_id)
                                     .where(ProdutoClassificacao.marca_id == marca_id)))
    produtos = list(db.scalars(st.order_by(Produto.descricao).limit(200)))
    ids = [p.id for p in produtos]
    marcas, imagens = _marcas(db, ids), _com_imagem(db, ids)
    itens = []
    for p in produtos:
        valor = preco(db, p, tabela, tipo)
        if valor <= 0:
            continue
        disp = estoque_disponivel(db, p.id, cfg.filial_id)
        itens.append({"id": p.id, "sku": p.codigo, "descricao": p.descricao, "unidade": p.unidade,
                      "categoria_id": p.grupo_id, "marca": marcas.get(p.id), "preco": valor,
                      "estoque": disp if p.controla_estoque else None, "foto": p.id in imagens,
                      "prazo_entrega_dias": cfg.prazo_entrega_dias if (disp > 0 or not p.controla_estoque)
                      else cfg.prazo_sem_estoque_dias})
    categorias = [{"id": g.id, "descricao": g.descricao} for g in db.scalars(select(GrupoEstoque).order_by(GrupoEstoque.descricao))]
    lista_marcas = [{"id": m.id, "nome": m.nome} for m in db.scalars(select(Marca).where(Marca.situacao == "ATIVA")
                                                                       .order_by(Marca.nome))]
    tab = db.get(TabelaPreco, tabela) if tabela else None
    return {"itens": itens, "categorias": categorias, "marcas": lista_marcas,
            "politica_preco": tab.descricao if tab else "Preço de venda do produto", "moeda": "BRL"}


def produto_detalhe(db: Session, ctx: ContextoPortal, produto_id: int) -> dict:
    _loja_ativa(db, ctx)  # claude-2
    p = _produto_do_catalogo(db, ctx, produto_id)
    cfg = config(db, ctx.coligada.id)
    tipo, tabela = _tipo_pedido(db, cfg), tabela_preco(db, ctx, cfg)
    valor = preco(db, p, tabela, tipo)
    if valor <= 0:
        raise RegraNegocio("Produto não disponível no catálogo")
    ficha = mestres.ficha_produto(db, p.id)
    disp = estoque_disponivel(db, p.id, cfg.filial_id)
    endereco = mestres.endereco_para(db, ctx.parceiro, "ENTREGA")
    frete = estimar_frete(db, ctx, endereco["uf"] or ctx.parceiro.uf, p.peso_bruto or ZERO, valor)
    imagens = [{"id": i, "principal": principal} for i, principal in db.execute(
        select(ImagemProduto.id, ImagemProduto.principal).where(ImagemProduto.produto_id == p.id)
        .order_by(ImagemProduto.principal.desc(), ImagemProduto.id))]
    dimensoes = [a for a in ficha["ficha"] if (a["grupo"] or "").lower().startswith("dimens")]
    variacoes = []
    for v in ficha["variantes"]:
        vp = db.get(Produto, v["produto_id"])
        if vp is None or not vp.ativo:
            continue
        for atributo, opcao in v["atributos"].items():
            variacoes.append({"atributo": atributo, "opcao": opcao, "produto_id": vp.id, "sku": vp.codigo,
                              "preco": preco(db, vp, tabela, tipo)})
    return {"id": p.id, "sku": p.codigo, "descricao": p.descricao, "descricao_detalhada": p.descricao,
            "unidade": p.unidade, "ncm": p.ncm, "gtin": p.gtin, "marca": _marcas(db, [p.id]).get(p.id),
            "preco": valor, "galeria": imagens, "imagem_principal": imagens[0]["id"] if imagens else None,
            "ficha_tecnica": ficha["ficha"], "dimensoes": dimensoes,
            "cor_acabamento": next((a["valor"] for a in ficha["ficha"] if a["nome"].lower() in ("cor", "acabamento")), None),
            "peso_bruto": p.peso_bruto, "disponibilidade": disp if p.controla_estoque else None,
            "prazo_entrega_dias": cfg.prazo_entrega_dias if (disp > 0 or not p.controla_estoque) else cfg.prazo_sem_estoque_dias,
            "frete_estimado": frete, "variacoes": variacoes, "variante_de": ficha["variante_de"]}


def imagem(db: Session, ctx: ContextoPortal, produto_id: int, imagem_id: int | None) -> ImagemProduto:
    _produto_do_catalogo(db, ctx, produto_id)
    st = select(ImagemProduto).where(ImagemProduto.produto_id == produto_id)
    st = st.where(ImagemProduto.id == imagem_id) if imagem_id else st.order_by(ImagemProduto.principal.desc(), ImagemProduto.id)
    img = db.scalar(st.limit(1))
    if img is None:
        raise RegraNegocio("Produto sem imagem")
    return img


# ---- carrinho (ERP-0295) ---------------------------------------------------------------------

def carrinho_aberto(db: Session, ctx: ContextoPortal) -> Carrinho:
    _loja_ativa(db, ctx)  # claude-2
    c = db.scalar(select(Carrinho).where(Carrinho.conta_id == ctx.conta.id, Carrinho.status == "ABERTO"))
    if c is None:
        c = Carrinho(conta_id=ctx.conta.id, status="ABERTO")
        db.add(c)
        db.flush()
    return c


def incluir_item(db: Session, ctx: ContextoPortal, produto_id: int, quantidade: Decimal) -> Carrinho:
    p = _produto_do_catalogo(db, ctx, produto_id)
    cfg = config(db, ctx.coligada.id)
    if preco(db, p, tabela_preco(db, ctx, cfg), _tipo_pedido(db, cfg)) <= 0:
        raise RegraNegocio("Produto sem preço no catálogo")
    c = carrinho_aberto(db, ctx)
    item = next((i for i in c.itens if i.produto_id == p.id), None)
    if item:
        item.quantidade += quantidade
    else:
        c.itens.append(ItemCarrinhoPortal(produto_id=p.id, quantidade=quantidade))
    db.flush()
    return c


def alterar_item(db: Session, ctx: ContextoPortal, item_id: int, quantidade: Decimal) -> Carrinho:
    c = carrinho_aberto(db, ctx)
    item = next((i for i in c.itens if i.id == item_id), None)
    if item is None:
        raise RegraNegocio("Item não está no carrinho")
    if quantidade <= 0:
        c.itens.remove(item)
    else:
        item.quantidade = quantidade
    db.flush()
    return c


def _cupom_valido(db: Session, ctx: ContextoPortal, codigo: str, subtotal: Decimal | None = None) -> Cupom:
    c = db.scalar(select(Cupom).where(Cupom.coligada_id == ctx.coligada.id, Cupom.codigo == codigo.strip().upper()))
    hoje = date.today()
    if c is None or not c.ativo or (c.validade_inicio and hoje < c.validade_inicio) or (
            c.validade_fim and hoje > c.validade_fim):
        raise RegraNegocio("Cupom inválido ou fora da validade")
    if subtotal is not None and subtotal < c.valor_minimo:
        raise RegraNegocio(f"Cupom exige compra mínima de R$ {c.valor_minimo}")
    return c


def aplicar_cupom(db: Session, ctx: ContextoPortal, codigo: str | None) -> Carrinho:
    c = carrinho_aberto(db, ctx)
    if not codigo:
        c.cupom_id = None
    else:
        subtotal = resumo_carrinho(db, ctx, c)["subtotal"]
        c.cupom_id = _cupom_valido(db, ctx, codigo, subtotal).id
    db.flush()
    return c


def _endereco_entrega(db: Session, ctx: ContextoPortal, endereco_id: int | None) -> dict:
    if endereco_id:
        e = db.get(EnderecoParceiro, endereco_id)
        if e is None or e.parceiro_id != ctx.parceiro.id or not e.ativo:
            raise RegraNegocio("Endereço de entrega não encontrado")
        return {"id": e.id, **{k: getattr(e, k) for k in ("cep", "logradouro", "numero", "complemento", "bairro",
                                                            "cidade", "uf", "codigo_ibge")}}
    return {"id": None, **{k: v for k, v in mestres.endereco_para(db, ctx.parceiro, "ENTREGA").items() if k != "origem"}}


def _texto_endereco(e: dict) -> str:
    return ", ".join(x for x in (e.get("logradouro"), e.get("numero"), e.get("complemento"), e.get("bairro"),
                                 f"{e.get('cidade') or ''}/{e.get('uf') or ''}", e.get("cep")) if x)[:300]


def resumo_carrinho(db: Session, ctx: ContextoPortal, c: Carrinho | None = None) -> dict:
    c = c or carrinho_aberto(db, ctx)
    cfg = config(db, ctx.coligada.id)
    tipo, tabela = _tipo_pedido(db, cfg), tabela_preco(db, ctx, cfg)
    cupom = db.get(Cupom, c.cupom_id) if c.cupom_id else None
    pct = cupom.percentual if cupom else ZERO
    itens, subtotal, desconto, peso = [], ZERO, ZERO, ZERO
    for i in c.itens:
        p = db.get(Produto, i.produto_id)
        unit = preco(db, p, tabela, tipo)
        bruto = q(unit * i.quantidade)
        desc = q(bruto * pct / 100)
        subtotal, desconto, peso = subtotal + bruto, desconto + desc, peso + (p.peso_bruto or ZERO) * i.quantidade
        itens.append({"id": i.id, "produto_id": p.id, "sku": p.codigo, "descricao": p.descricao, "variante": None,
                      "quantidade": i.quantidade, "preco_unitario": unit, "desconto": desc, "total": bruto - desc,
                      "disponivel": estoque_disponivel(db, p.id, cfg.filial_id) if p.controla_estoque else None})
    endereco = _endereco_entrega(db, ctx, c.endereco_entrega_id)
    frete = estimar_frete(db, ctx, endereco["uf"] or ctx.parceiro.uf, peso, subtotal - desconto) if itens else None
    tributos = None
    if itens:
        try:
            from app.modules.fiscal import gestao
            sim = gestao.simular(db, filial=ctx.filial, operacao="SAIDA", tipo_movimento_id=tipo.tipo_destino_id,
                                 parceiro=ctx.parceiro, uf=None, contribuinte=None, consumidor_final=None,
                                 itens=[{"produto_id": i["produto_id"], "quantidade": i["quantidade"],
                                         "valor_unitario": i["preco_unitario"], "desconto": i["desconto"]} for i in itens])
            tributos = {"icms": sim["totais"].get("valor_icms", ZERO), "icms_st": sim["totais"].get("valor_icms_st", ZERO),
                        "ipi": sim["totais"].get("valor_ipi", ZERO), "pis": sim["totais"].get("valor_pis", ZERO),
                        "cofins": sim["totais"].get("valor_cofins", ZERO),
                        "carga_percentual": sim["carga_tributaria_percentual"]}
        except RegraNegocio:
            tributos = None
    valor_frete = frete["valor"] if frete else ZERO
    return {"id": c.id, "itens": itens, "cupom": cupom.codigo if cupom else None, "cupom_percentual": pct,
            "subtotal": q(subtotal), "desconto": q(desconto), "frete_estimado": frete, "tributos_estimados": tributos,
            "endereco_entrega": endereco, "total": q(subtotal - desconto + valor_frete),
            "valor_minimo_pedido": cfg.valor_minimo_pedido}


# ---- checkout (ERP-0296) -----------------------------------------------------------------------

def condicoes_checkout(db: Session, ctx: ContextoPortal) -> list[CondicaoPagamento]:
    cfg = config(db, ctx.coligada.id)
    ids = condicoes_aceitas_ids(cfg)
    st = select(CondicaoPagamento).where(CondicaoPagamento.ativo.is_(True))
    if ids:
        st = st.where(CondicaoPagamento.id.in_(ids))
    return list(db.scalars(st.order_by(CondicaoPagamento.codigo)))


def checkout(db: Session, ctx: ContextoPortal, dados, ip: str | None = None) -> PedidoPortal:
    if not dados.termos_aceitos:
        raise RegraNegocio("Aceite os termos de compra para concluir o pedido")
    c = carrinho_aberto(db, ctx)
    if not c.itens:
        raise RegraNegocio("Carrinho vazio")
    if dados.endereco_entrega_id is not None:
        c.endereco_entrega_id = dados.endereco_entrega_id
    cfg = config(db, ctx.coligada.id)
    if dados.condicao_pagamento_id not in [x.id for x in condicoes_checkout(db, ctx)]:
        raise RegraNegocio("Condição de pagamento não aceita no portal")
    token = (dados.token_pagamento or "").strip()
    if dados.forma_pagamento == "CARTAO":
        if not token:
            raise RegraNegocio("Pagamento com cartão exige o token do meio de pagamento")
        if 13 <= len(so_digitos(token)) <= 19 and len(so_digitos(token)) == len(token.replace(" ", "")):
            raise RegraNegocio("Envie o token gerado pelo meio de pagamento, nunca o número do cartão")
        from app.modules.portal_cliente import pagamentos
        if pagamentos.gateway_ativo(db, ctx.coligada.id) is None:
            raise RegraNegocio("Pagamento com cartão indisponível nesta loja: escolha Pix ou boleto")
    resumo = resumo_carrinho(db, ctx, c)
    if resumo["subtotal"] - resumo["desconto"] < cfg.valor_minimo_pedido:
        raise RegraNegocio(f"Pedido mínimo do portal: R$ {cfg.valor_minimo_pedido}")
    for i in resumo["itens"]:
        if i["quantidade"] <= 0:
            raise RegraNegocio("Quantidade inválida no carrinho")
    entrega = resumo["endereco_entrega"]
    if not entrega.get("logradouro") or not entrega.get("uf"):
        raise RegraNegocio("Informe um endereço de entrega completo")
    cobranca = mestres.endereco_para(db, ctx.parceiro, "COBRANCA")
    frete = resumo["frete_estimado"]
    valor_frete = frete["valor"] if frete else ZERO
    # antifraude/crédito: os mesmos motivos que bloqueiam a venda a prazo no ERP; o pedido nasce e vai para revisão
    condicao = db.get(CondicaoPagamento, dados.condicao_pagamento_id)
    motivos = []
    if condicao.dias.strip() not in ("", "0") and dados.forma_pagamento == "BOLETO":
        motivos = mestres.motivos_credito(db, ctx.parceiro, resumo["total"], condicao.id,
                                          coligada_id=ctx.coligada.id)  # claude-2 — CL03
    if entrega.get("uf") and entrega["uf"] != ctx.parceiro.uf:
        motivos.append(f"Entrega em UF ({entrega['uf']}) diferente da UF do cadastro ({ctx.parceiro.uf})")
    tipo = _tipo_pedido(db, cfg)
    filial = db.get(Filial, cfg.filial_id)
    mov = movimentos.salvar(db, filial, MovimentoIn(
        tipo_id=tipo.id, parceiro_id=ctx.parceiro.id, condicao_pagamento_id=condicao.id,
        tabela_preco_id=tabela_preco(db, ctx, cfg), valor_frete=valor_frete, modalidade_frete=0 if valor_frete else 9,
        observacao=(f"Pedido do portal do cliente ({ctx.conta.email}) · {dados.forma_pagamento} · entrega: "
                    f"{_texto_endereco(entrega)}" + (f" · {dados.observacao}" if dados.observacao else ""))[:2000],
        itens=[ItemIn(produto_id=i["produto_id"], quantidade=i["quantidade"],
                      desconto_percentual=resumo["cupom_percentual"]) for i in resumo["itens"]]))
    pedido = PedidoPortal(
        conta_id=ctx.conta.id, carrinho_id=c.id, movimento_id=mov.id, cupom_id=c.cupom_id,
        endereco_entrega=_texto_endereco(entrega), endereco_cobranca=_texto_endereco(cobranca),
        transportadora_id=frete["transportadora_id"] if frete else None,
        prazo_frete_dias=frete["prazo_dias"] if frete else None, valor_frete=valor_frete,
        forma_pagamento=dados.forma_pagamento, token_pagamento=None, parcelas=dados.parcelas,
        status_pagamento="PENDENTE", antifraude="REVISAO" if motivos else "APROVADO",
        antifraude_motivos="\n".join(motivos) or None, termos_aceitos_em=agora(), valor_final=mov.valor_total)
    db.add(pedido)
    c.status = "CONVERTIDO"
    db.flush()
    # cobrança no checkout (Pix, boleto à vista, cartão no gateway); o token do cartão é de uso único e não é guardado
    from app.modules.portal_cliente import pagamentos
    pag = pagamentos.iniciar(db, ctx, pedido, mov, condicao, token=token or None,
                             bandeira=getattr(dados, "bandeira", None), ip=ip)
    if pag is None:
        pedido.status_pagamento = "APOS_NF"  # o título sai da NF (boleto a prazo, sem convênio)
    db.flush()
    return pedido


# ---- pedidos, notas e pagamentos (ERP-0297, ERP-0299) ----------------------------------------------

def _meus_movimentos(db: Session, ctx: ContextoPortal):
    return select(Movimento).join(TipoMovimento, TipoMovimento.id == Movimento.tipo_id).where(
        Movimento.parceiro_id == ctx.parceiro.id, Movimento.filial_id.in_(ctx.filiais_ids),
        TipoMovimento.classe == "VENDA")


def movimento_do_cliente(db: Session, ctx: ContextoPortal, movimento_id: int) -> Movimento:
    mov = db.scalar(_meus_movimentos(db, ctx).where(Movimento.id == movimento_id))
    if mov is None:
        raise LookupError("Documento não encontrado")
    return mov


def _titulos_do(db: Session, movimento_ids: list[int]) -> list[Titulo]:
    if not movimento_ids:
        return []
    return list(db.scalars(select(Titulo).where(Titulo.origem == movimentos.ORIGEM, Titulo.origem_id.in_(movimento_ids),
                                                Titulo.tipo == RECEBER).order_by(Titulo.vencimento)))


def _status_pagamento(titulos: list[Titulo]) -> str:
    vivos = [t for t in titulos if t.status != "CANCELADO"]
    if not vivos:
        return "SEM_TITULO"
    if all(t.status == "BAIXADO" for t in vivos):
        return "PAGO"
    if any(t.status in PENDENTES and t.vencimento < date.today() for t in vivos):
        return "VENCIDO"
    return "PARCIAL" if any(t.valor_baixado for t in vivos) else "EM_ABERTO"


def _entregas_do(db: Session, movimento_ids: list[int]) -> list[dict]:
    from app.modules.logistica.models import OrdemTransporte, ParadaEntrega
    if not movimento_ids:
        return []
    linhas = db.execute(select(ParadaEntrega, OrdemTransporte).join(OrdemTransporte, OrdemTransporte.id == ParadaEntrega.ordem_id)
                        .where(ParadaEntrega.movimento_id.in_(movimento_ids)))
    return [{"parada_id": p.id, "status": p.status, "ordem_estado": o.estado, "rastreio": o.codigo_rastreio,
             "previsao": p.previsao or o.entrega_prevista, "entregue_em": p.entregue_em} for p, o in linhas]


def _status_entrega(entregas: list[dict], faturado: bool) -> str:
    if not entregas:
        return "AGUARDANDO_FATURAMENTO" if not faturado else "AGUARDANDO_EXPEDICAO"
    if all(e["status"] == "ENTREGUE" for e in entregas):
        return "ENTREGUE"
    if any(e["ordem_estado"] == "EM_TRANSITO" for e in entregas):
        return "EM_TRANSITO"
    return "PROGRAMADA"


def _notas_do_pedido(db: Session, pedido: Movimento) -> list[Movimento]:
    return list(db.scalars(select(Movimento).where(Movimento.movimento_origem_id == pedido.id,
                                                   Movimento.status != "CANCELADO")))


def pedidos(db: Session, ctx: ContextoPortal, limite: int = 100) -> list[dict]:
    st = _meus_movimentos(db, ctx).where(TipoMovimento.tipo_destino_id.is_not(None)).order_by(Movimento.id.desc())
    return [visao_pedido(db, ctx, m, detalhe=False) for m in db.scalars(st.limit(limite))]


def visao_pedido(db: Session, ctx: ContextoPortal, m: Movimento, detalhe: bool = True) -> dict:
    notas = _notas_do_pedido(db, m)
    ids = [n.id for n in notas]
    titulos = _titulos_do(db, ids)
    entregas = _entregas_do(db, ids)
    portal = db.scalar(select(PedidoPortal).where(PedidoPortal.movimento_id == m.id))
    from app.modules.portal_cliente import pagamentos
    pag = pagamentos.do_pedido(db, portal.id) if portal else None
    prazo = (m.data_emissao + timedelta(days=portal.prazo_frete_dias or 0)) if portal and portal.prazo_frete_dias else None
    d = {"id": m.id, "pedido": m.numero, "data_compra": m.data_emissao, "valor_total": m.valor_total,
         "status_comercial": m.status, "status_pagamento": _status_com_checkout(db, pag, titulos),
         "status_entrega": _status_entrega(entregas, bool(notas)), "origem": "PORTAL" if portal else "ERP",
         "forma_pagamento": portal.forma_pagamento if portal else None,
         "antifraude": portal.antifraude if portal else None,
         "nfe_vinculada": [{"id": n.id, "numero": n.numero, "serie": n.serie, "chave": n.chave_acesso} for n in notas],
         "rastreamento": [e["rastreio"] for e in entregas], "pode_cancelar": m.status == "ABERTO"}
    if detalhe:
        d["itens"] = [{"id": i.id, "sku": i.produto.codigo, "descricao": i.produto.descricao, "qtd": i.quantidade,
                       "atendida": i.quantidade_atendida, "valor": i.valor_total, "prazo": prazo} for i in m.itens]
        d["entregas"] = entregas
        d["titulos"] = [visao_titulo(db, t) for t in titulos]
        d["endereco_entrega"] = portal.endereco_entrega if portal else None
        d["pagamento"] = pagamentos.visao(db, pag)
    return d


def _status_com_checkout(db: Session, pag, titulos: list[Titulo]) -> str:
    """Pedido cobrado no checkout: o pagamento antecipado manda (os títulos da NF são compensados por ele)."""
    if pag is None:
        return _status_pagamento(titulos)
    if pag.status in ("CANCELADO", "RECUSADO", "ESTORNADO"):
        return pag.status
    if pag.status == "CONFIRMADO" or db.get(Titulo, pag.titulo_id).status == "BAIXADO":
        return "PAGO"
    return "AGUARDANDO_PAGAMENTO"


def cancelar_pedido(db: Session, ctx: ContextoPortal, m: Movimento, motivo: str) -> Movimento:
    if m.tipo.tipo_destino_id is None:
        raise RegraNegocio("Somente pedidos podem ser cancelados pelo portal")
    if m.status != "ABERTO":
        raise RegraNegocio("Pedido já aprovado pela empresa: peça o cancelamento pelo atendimento")
    from app.modules.portal_cliente import pagamentos
    portal = db.scalar(select(PedidoPortal).where(PedidoPortal.movimento_id == m.id))
    pag = pagamentos.do_pedido(db, portal.id) if portal else None
    if pag is not None:
        pagamentos.cancelar(db, pag)
    return movimentos.cancelar(db, db.get(Filial, m.filial_id), m, f"Cancelado pelo cliente no portal: {motivo}")


def notas(db: Session, ctx: ContextoPortal) -> list[dict]:
    st = _meus_movimentos(db, ctx).where(TipoMovimento.efeito_fiscal == "SAIDA", Movimento.status == "CONCLUIDO",
                                         TipoMovimento.devolucao.is_(False)).order_by(Movimento.id.desc())
    saida = []
    for n in db.scalars(st.limit(200)):
        saida.append({"id": n.id, "numero": n.numero, "serie": n.serie, "chave": n.chave_acesso,
                      "emissao": n.data_emissao, "valor_total": n.valor_total, "status_nfe": n.status_nfe,
                      "pedido_id": n.movimento_origem_id, "tem_xml": bool(n.xml_autorizado or n.xml_nfe),
                      "itens": [{"id": i.id, "sku": i.produto.codigo, "descricao": i.produto.descricao,
                                 "quantidade": i.quantidade, "devolvida": i.quantidade_devolvida,
                                 "valor": i.valor_total} for i in n.itens]})
    return saida


def visao_titulo(db: Session, t: Titulo) -> dict:
    from app.modules.cobranca.models import BOLETO_ATIVO, Boleto, CobrancaPix
    boleto = db.scalar(select(Boleto).where(Boleto.titulo_id == t.id, Boleto.estado.in_(BOLETO_ATIVO))
                       .order_by(Boleto.id.desc()))
    pix = db.scalar(select(CobrancaPix).where(CobrancaPix.titulo_id == t.id, CobrancaPix.estado == "ATIVA",
                                              CobrancaPix.expira_em > datetime.now()).order_by(CobrancaPix.id.desc()))
    baixas = db.scalars(select(Baixa).where(Baixa.titulo_id == t.id, Baixa.estornada.is_(False)).order_by(Baixa.id))
    return {"id": t.id, "titulo": f"{t.prefixo}{t.numero}/{t.parcela}", "emissao": t.emissao, "vencimento": t.vencimento,
            "valor_original": t.valor, "saldo": t.saldo, "status": t.status, "adiantamento": t.adiantamento,
            "vencido": t.status in PENDENTES and t.vencimento < date.today(),
            "codigo_boleto": boleto.linha_digitavel if boleto else None,
            "codigo_barras": boleto.codigo_barras if boleto else None,
            "qr_pix": (pix.copia_cola if pix else None) or (boleto.pix_copia_cola if boleto else None),
            "alocacoes": [{"pagamento": b.id, "data": b.data, "valor": b.valor_movimento, "forma": b.forma_pagamento,
                           "comprovante": b.numero_documento} for b in baixas]}


def _titulos_do_cliente(db: Session, ctx: ContextoPortal):
    return select(Titulo).where(Titulo.parceiro_id == ctx.parceiro.id, Titulo.tipo == RECEBER,
                                Titulo.filial_id.in_(ctx.filiais_ids), Titulo.status != "CANCELADO")


def titulos(db: Session, ctx: ContextoPortal, situacao: str | None = None) -> list[dict]:
    # o adiantamento do checkout (PTL) aparece: é o que o cliente paga antes da NF
    st = _titulos_do_cliente(db, ctx).where(or_(Titulo.adiantamento.is_(False), Titulo.origem == "PORTAL"))
    if situacao == "ABERTOS":
        st = st.where(Titulo.status.in_(PENDENTES))
    elif situacao == "PAGOS":
        st = st.where(Titulo.status == "BAIXADO")
    return [visao_titulo(db, t) for t in db.scalars(st.order_by(Titulo.vencimento.desc()).limit(300))]


def titulo_do_cliente(db: Session, ctx: ContextoPortal, titulo_id: int) -> Titulo:
    t = db.scalar(_titulos_do_cliente(db, ctx).where(Titulo.id == titulo_id))
    if t is None:
        raise LookupError("Título não encontrado")
    return t


def _convenio(db: Session, ctx: ContextoPortal):
    from app.modules.cobranca import service as cobranca
    from app.modules.cobranca.models import ConvenioCobranca
    cfg = config(db, ctx.coligada.id)
    conv_id = cfg.convenio_id or db.scalar(select(ConvenioCobranca.id).where(
        ConvenioCobranca.coligada_id == ctx.coligada.id, ConvenioCobranca.ativo.is_(True)).order_by(ConvenioCobranca.id))
    if not conv_id:
        raise RegraNegocio("A empresa ainda não tem convênio de cobrança para emitir a 2ª via: fale com o financeiro")
    return cobranca.convenio(db, conv_id, ctx.coligada.id)


def segunda_via(db: Session, ctx: ContextoPortal, t: Titulo) -> dict:
    """Boleto ativo do título; sem boleto, emite um pelo convênio do portal (cobrança bancária)."""
    from app.modules.cobranca import service as cobranca
    from app.modules.cobranca.models import BOLETO_ATIVO, Boleto
    if t.status not in PENDENTES or (t.adiantamento and t.origem != "PORTAL"):
        raise RegraNegocio("Título sem saldo a pagar")
    if not db.scalar(select(Boleto.id).where(Boleto.titulo_id == t.id, Boleto.estado.in_(BOLETO_ATIVO))):
        conv = _convenio(db, ctx)
        cobranca.emitir_boleto(db, conv, t, None, com_pix=bool(conv.chave_pix), aceita_adiantamento=t.adiantamento)
    return visao_titulo(db, t)


def pix(db: Session, ctx: ContextoPortal, t: Titulo) -> dict:
    from app.modules.cobranca import service as cobranca
    if t.status not in PENDENTES or (t.adiantamento and t.origem != "PORTAL"):
        raise RegraNegocio("Título sem saldo a pagar")
    if not visao_titulo(db, t)["qr_pix"]:
        cobranca.criar_cobranca_pix(db, _convenio(db, ctx), t, None, 24, None, aceita_adiantamento=t.adiantamento)
    return visao_titulo(db, t)


def creditos(db: Session, ctx: ContextoPortal) -> Decimal:
    st = _titulos_do_cliente(db, ctx).where(Titulo.adiantamento.is_(True), Titulo.status.in_(PENDENTES),
                                            Titulo.origem != "PORTAL")
    return q(sum((t.saldo for t in db.scalars(st)), ZERO))


# ---- entregas (ERP-0300) ----------------------------------------------------------------------

def entregas(db: Session, ctx: ContextoPortal) -> list[dict]:
    from app.modules.logistica.models import OrdemTransporte, ParadaEntrega
    linhas = db.execute(select(ParadaEntrega, OrdemTransporte).join(OrdemTransporte, OrdemTransporte.id == ParadaEntrega.ordem_id)
                        .where(ParadaEntrega.parceiro_id == ctx.parceiro.id, OrdemTransporte.filial_id.in_(ctx.filiais_ids),
                               OrdemTransporte.estado != "CANCELADA").order_by(ParadaEntrega.id.desc()).limit(200))
    return [visao_entrega(db, p, o, detalhe=False) for p, o in linhas]


def entrega_do_cliente(db: Session, ctx: ContextoPortal, parada_id: int):
    from app.modules.logistica.models import OrdemTransporte, ParadaEntrega
    p = db.get(ParadaEntrega, parada_id)
    o = db.get(OrdemTransporte, p.ordem_id) if p else None
    if p is None or p.parceiro_id != ctx.parceiro.id or o.filial_id not in ctx.filiais_ids or o.estado == "CANCELADA":
        raise LookupError("Entrega não encontrada")
    return p, o


def visao_entrega(db: Session, p, o, detalhe: bool = True) -> dict:
    from app.modules.logistica import service as logistica
    from app.modules.logistica.models import ComprovanteEntrega, EventoRastreio
    transp = db.get(Parceiro, o.transportadora_id) if o.transportadora_id else None
    pedido = None
    if p.movimento_id:
        nf = db.get(Movimento, p.movimento_id)
        pedido = nf.movimento_origem_id if nf else None
    d = {"id": p.id, "pedido_id": pedido, "documento": p.documento, "transportadora": transp.nome if transp else "Frota própria",
         "rastreio": o.codigo_rastreio, "data_prevista": p.previsao or o.entrega_prevista,
         "previsao_chegada": o.previsao_chegada, "ultimo_evento": o.ultimo_local, "ultimo_evento_em": o.ultimo_evento_em,
         "status": p.status, "ordem_estado": o.estado,
         "reagendamento_permitido": o.estado == "ABERTA" and p.status == "PENDENTE"}
    if detalhe:
        eventos = db.scalars(select(EventoRastreio).where(EventoRastreio.ordem_id == o.id, or_(
            EventoRastreio.parada_id.is_(None), EventoRastreio.parada_id == p.id)).order_by(EventoRastreio.data_hora))
        d["eventos"] = [{"data": e.data_hora, "local": e.local, "ocorrencia": e.descricao or e.status} for e in eventos]
        pod = db.scalar(select(ComprovanteEntrega).where(ComprovanteEntrega.parada_id == p.id))
        d["comprovante_entrega"] = None if pod is None else {
            "data": pod.data_efetiva, "recebedor": pod.recebedor_nome, "ressalvas": pod.ressalvas,
            "integro": logistica.verificar_pod(db, pod)["integro"], "hash": pod.hash_conteudo}
        d["itens"] = [{"descricao": i.descricao, "quantidade": i.quantidade, "entregue": i.quantidade_entregue}
                      for i in p.itens]
    return d


def reagendar_entrega(db: Session, ctx: ContextoPortal, p, o, data: date, motivo: str):
    """O cliente pede o reagendamento; a logística recebe como chamado de atendimento (não altera a ordem)."""
    if not (o.estado == "ABERTA" and p.status == "PENDENTE"):
        raise RegraNegocio("Entrega já despachada ou concluída: não pode mais ser reagendada")
    if data <= date.today():
        raise RegraNegocio("Escolha uma data futura para a entrega")
    return abrir_chamado(db, ctx, {
        "assunto": f"Reagendamento da entrega {o.codigo_rastreio}"[:120],
        "descricao": f"Cliente pede entrega em {data:%d/%m/%Y} (documento {p.documento or '-'}). Motivo: {motivo}",
        "prioridade": "MEDIA"})


# ---- chamados pelo portal (ERP-0290) -------------------------------------------------------------

def _chamados(ctx: ContextoPortal):
    from app.modules.servicos.models import Chamado
    return select(Chamado).where(Chamado.coligada_id == ctx.coligada.id, Chamado.cliente_id == ctx.parceiro.id)


def chamados(db: Session, ctx: ContextoPortal) -> list[dict]:
    from app.modules.servicos.models import Chamado
    return [visao_chamado(db, c, False) for c in db.scalars(_chamados(ctx).order_by(Chamado.id.desc()).limit(200))]


def chamado_do_cliente(db: Session, ctx: ContextoPortal, chamado_id: int):
    from app.modules.servicos.models import Chamado
    c = db.scalar(_chamados(ctx).where(Chamado.id == chamado_id))
    if c is None:
        raise LookupError("Chamado não encontrado")
    return c


def visao_chamado(db: Session, c, detalhe: bool = True) -> dict:
    from app.modules.servicos.models import EventoChamado
    d = {"id": c.id, "codigo": c.numero, "assunto": c.assunto, "status": c.estado, "prioridade": c.prioridade,
         "aberto_em": c.aberto_em, "atualizacao": c.atualizado_em, "prazo_resolucao": c.prazo_resolucao,
         "resolucao": c.resolucao, "aguardando_voce": c.estado == "AGUARDANDO_CLIENTE"}
    if detalhe:
        d["descricao"] = c.descricao
        d["eventos"] = [{"data": e.data, "tipo": e.tipo, "responsavel": e.responsavel, "resumo": e.resumo}
                        for e in db.scalars(select(EventoChamado).where(EventoChamado.chamado_id == c.id,
                                                                        EventoChamado.tipo.in_(EVENTOS_VISIVEIS))
                                            .order_by(EventoChamado.id))
                        # claude-2 — 11/12/2026: "INTERACAO" é anotação interna da equipe (reincidência, prioridade...);
                        # o cliente só vê as dele, que chegam pelo portal (a resposta da equipe ao cliente é "RESPOSTA")
                        if e.tipo != "INTERACAO" or e.canal == "PORTAL"]
    return d


def abrir_chamado(db: Session, ctx: ContextoPortal, dados: dict):
    from app.modules.servicos import service as servicos
    from app.modules.servicos.models import Chamado
    if dados.get("produto_id"):
        _produto_do_catalogo(db, ctx, dados["produto_id"])
    if dados.get("nf_origem_id"):
        movimento_do_cliente(db, ctx, dados["nf_origem_id"])
    c = Chamado(coligada_id=ctx.coligada.id, filial_id=ctx.conta.filial_id, cliente_id=ctx.parceiro.id, canal="PORTAL",
                contato=dados.get("contato") or f"{ctx.conta.nome} <{ctx.conta.email}>"[:120],
                **{k: v for k, v in dados.items() if k != "contato"})
    return servicos.abrir_chamado(db, c)


def responder_chamado(db: Session, ctx: ContextoPortal, c, texto: str):
    from app.modules.servicos import service as servicos
    if c.estado in CHAMADO_ENCERRADO:
        raise RegraNegocio(f"Chamado {c.estado.lower()}: abra um novo chamado")
    servicos.evento(db, c, "INTERACAO", texto, canal="PORTAL", responsavel=f"{ctx.conta.nome} (cliente)"[:120])
    if c.estado == "AGUARDANDO_CLIENTE":
        servicos.mover_chamado(db, c, "EM_ATENDIMENTO", "Cliente respondeu pelo portal")
    db.flush()
    return c


def confirmar_solucao(db: Session, c, aceita: bool, observacao: str | None):
    from app.modules.servicos import service as servicos
    if c.estado != "RESOLVIDO":
        raise RegraNegocio("Só chamado resolvido pode ser confirmado ou reaberto pelo cliente")
    if aceita:
        return servicos.mover_chamado(db, c, "ENCERRADO", "Cliente confirmou a solução pelo portal")
    if len((observacao or "").strip()) < 5:
        raise RegraNegocio("Diga o que ainda não foi resolvido")
    return servicos.mover_chamado(db, c, "EM_ATENDIMENTO", f"Reaberto pelo cliente: {observacao}")


# ---- devolução (ERP-0298) ---------------------------------------------------------------------

def _pendente_em_devolucao(db: Session, movimento_item_id: int, exceto: int | None = None) -> Decimal:
    st = select(ItemDevolucaoPortal.quantidade).join(DevolucaoPortal).where(
        ItemDevolucaoPortal.movimento_item_id == movimento_item_id, DevolucaoPortal.status == "SOLICITADA")
    if exceto:
        st = st.where(DevolucaoPortal.id != exceto)
    return sum(db.scalars(st), ZERO)


def solicitar_devolucao(db: Session, ctx: ContextoPortal, dados) -> DevolucaoPortal:
    nf = movimento_do_cliente(db, ctx, dados.movimento_id)
    if nf.tipo.efeito_fiscal != "SAIDA" or nf.tipo.devolucao or nf.status != "CONCLUIDO":
        raise RegraNegocio("A devolução parte de uma nota fiscal de venda concluída")
    cfg = config(db, ctx.coligada.id)
    if (date.today() - nf.data_entrada_saida).days > cfg.dias_devolucao:
        raise RegraNegocio(f"Prazo de devolução encerrado ({cfg.dias_devolucao} dias da nota)")
    por_id = {i.id: i for i in nf.itens}
    d = DevolucaoPortal(conta_id=ctx.conta.id, parceiro_id=ctx.parceiro.id, movimento_id=nf.id,
                        condicao_produto=dados.condicao_produto, forma_reembolso=dados.forma_reembolso,
                        motivo=dados.motivo, fotos=json.dumps(dados.fotos) if dados.fotos else None, status="SOLICITADA")
    vistos = set()
    for it in dados.itens:
        item = por_id.get(it.movimento_item_id)
        if item is None:
            raise RegraNegocio("Item não pertence à nota informada")
        if item.id in vistos:
            raise RegraNegocio("Item repetido na solicitação")
        vistos.add(item.id)
        saldo = item.quantidade - item.quantidade_devolvida - _pendente_em_devolucao(db, item.id)
        if it.quantidade > saldo:
            raise RegraNegocio(f"Item {item.item}: quantidade a devolver maior que o saldo ({saldo.normalize()})")
        d.itens.append(ItemDevolucaoPortal(movimento_item_id=item.id, quantidade=it.quantidade, motivo=it.motivo))
    db.add(d)
    db.flush()
    return d


def cancelar_devolucao(db: Session, d: DevolucaoPortal) -> DevolucaoPortal:
    if d.status != "SOLICITADA":
        raise RegraNegocio("Somente solicitação ainda não analisada pode ser cancelada")
    d.status = "CANCELADA"
    db.flush()
    return d


def decidir_devolucao(db: Session, d: DevolucaoPortal, itens: list, parecer: str, usuario_id: int) -> DevolucaoPortal:
    """Inspeção item a item; os aprovados geram a devolução de venda pelo `movimentos.service.devolver`."""
    if d.status != "SOLICITADA":
        raise RegraNegocio("Solicitação já decidida")
    resultado = {i.item_id: i for i in itens}
    if set(resultado) != {i.id for i in d.itens}:
        raise RegraNegocio("Informe o resultado da inspeção de todos os itens")
    aprovados = []
    for i in d.itens:
        r = resultado[i.id]
        i.aprovado, i.resultado_inspecao = r.aprovado, r.resultado_inspecao
        if r.aprovado:
            aprovados.append(ItemAtender(item_id=i.movimento_item_id, quantidade=r.quantidade or i.quantidade))
            if r.quantidade and r.quantidade > i.quantidade:
                raise RegraNegocio("Quantidade aprovada maior que a solicitada")
    if not aprovados and len(parecer.strip()) < 10:
        raise RegraNegocio("Recusa exige parecer com ao menos 10 caracteres")
    if aprovados:
        nf = db.get(Movimento, d.movimento_id)
        dev = movimentos.devolver(db, db.get(Filial, nf.filial_id), nf, AtenderIn(itens=aprovados))
        d.devolucao_movimento_id = dev.id
    d.status = ("APROVADA" if len(aprovados) == len(d.itens) else "APROVADA_PARCIAL") if aprovados else "RECUSADA"
    d.parecer, d.decidido_por, d.decidido_em = parecer, usuario_id, agora()
    db.flush()
    return d


def visao_devolucao(db: Session, d: DevolucaoPortal) -> dict:
    nf = db.get(Movimento, d.movimento_id)
    itens = {i.id: i for i in nf.itens}
    parceiro = db.get(Parceiro, d.parceiro_id)
    return {"id": d.id, "pedido_origem": nf.movimento_origem_id, "nota": nf.numero, "movimento_id": nf.id,
            "cliente": parceiro.nome if parceiro else None, "condicao_produto": d.condicao_produto,
            "forma_reembolso": d.forma_reembolso, "motivo": d.motivo, "fotos": json.loads(d.fotos) if d.fotos else [],
            "status": d.status, "parecer": d.parecer, "devolucao_movimento_id": d.devolucao_movimento_id,
            "criado_em": d.criado_em,
            "itens": [{"id": i.id, "movimento_item_id": i.movimento_item_id,
                       "sku": itens[i.movimento_item_id].produto.codigo if i.movimento_item_id in itens else None,
                       "descricao": itens[i.movimento_item_id].produto.descricao if i.movimento_item_id in itens else None,
                       "qtd": i.quantidade, "motivo": i.motivo, "resultado_inspecao": i.resultado_inspecao,
                       "aprovado": i.aprovado} for i in d.itens]}


# ---- avaliações (ERP-0301) --------------------------------------------------------------------

def avaliar(db: Session, ctx: ContextoPortal, dados) -> AvaliacaoPortal:
    if bool(dados.movimento_id) == bool(dados.chamado_id):
        raise RegraNegocio("Avalie um pedido ou um chamado")
    if dados.movimento_id:
        movimento_do_cliente(db, ctx, dados.movimento_id)
        repetida = AvaliacaoPortal.movimento_id == dados.movimento_id
    else:
        c = chamado_do_cliente(db, ctx, dados.chamado_id)
        if c.estado not in ("RESOLVIDO", "ENCERRADO"):
            raise RegraNegocio("Avalie o atendimento depois que o chamado for resolvido")
        repetida = AvaliacaoPortal.chamado_id == dados.chamado_id
    if db.scalar(select(AvaliacaoPortal.id).where(AvaliacaoPortal.conta_id == ctx.conta.id, repetida)):
        raise RegraNegocio("Você já avaliou este pedido/serviço")
    if dados.nota <= 2 and len((dados.comentario or "").strip()) < 10:
        raise RegraNegocio("Nota baixa: conte o que aconteceu (ao menos 10 caracteres)")
    a = AvaliacaoPortal(conta_id=ctx.conta.id, parceiro_id=ctx.parceiro.id, coligada_id=ctx.coligada.id,
                        movimento_id=dados.movimento_id, chamado_id=dados.chamado_id, nota=dados.nota,
                        comentario=dados.comentario, categoria_problema=dados.categoria_problema,
                        contato_preferido=dados.contato_preferido, status="ABERTA")
    db.add(a)
    db.flush()
    from app.modules.modulos_empresa import service as modulos  # claude-2 — sem serviços, a avaliação não abre chamado
    if dados.nota <= 2 and dados.categoria_problema and modulos.ativo(db, ctx.conta.filial_id, "SERVICOS"):  # claude-2
        ref = f"pedido {dados.movimento_id}" if dados.movimento_id else f"chamado {dados.chamado_id}"
        c = abrir_chamado(db, ctx, {
            "assunto": f"Avaliação {dados.nota}/5 — {dados.categoria_problema.lower()} ({ref})"[:120],
            "descricao": f"{dados.comentario}\nContato preferido: {dados.contato_preferido}", "prioridade": "ALTA"})
        a.chamado_gerado_id = c.id
    db.flush()
    return a


def responder_avaliacao(db: Session, a: AvaliacaoPortal, autor: str, responsavel: str, mensagem: str) -> AvaliacaoPortal:
    a.respostas.append(RespostaAvaliacao(data=agora(), autor=autor, responsavel=responsavel[:120], mensagem=mensagem))
    a.status = "RESPONDIDA" if autor == "EMPRESA" else "ABERTA"
    db.flush()
    return a


def visao_avaliacao(db: Session, a: AvaliacaoPortal) -> dict:
    parceiro = db.get(Parceiro, a.parceiro_id)
    return {"id": a.id, "cliente": parceiro.nome if parceiro else None, "movimento_id": a.movimento_id,
            "chamado_id": a.chamado_id, "nota": a.nota, "comentario": a.comentario,
            "categoria_problema": a.categoria_problema, "contato_preferido": a.contato_preferido, "status": a.status,
            "chamado_gerado_id": a.chamado_gerado_id, "criado_em": a.criado_em,
            "respostas": [{"data": r.data, "autor": r.autor, "responsavel": r.responsavel, "mensagem": r.mensagem}
                          for r in a.respostas]}


# ---- área do cliente (ERP-0291) ------------------------------------------------------------------

def area(db: Session, ctx: ContextoPortal) -> dict:
    cfg = config(db, ctx.coligada.id)
    meus_pedidos = pedidos(db, ctx, limite=5)
    abertos = list(db.scalars(_titulos_do_cliente(db, ctx).where(Titulo.adiantamento.is_(False),
                                                                Titulo.status.in_(PENDENTES))))
    lista_entregas = entregas(db, ctx)
    transito = [e for e in lista_entregas if e["ordem_estado"] == "EM_TRANSITO" and e["status"] == "PENDENTE"]
    meus_chamados = chamados(db, ctx)
    chamados_abertos = [c for c in meus_chamados if c["status"] not in ("RESOLVIDO",) + CHAMADO_ENCERRADO]
    notificacoes = []
    for t in abertos:
        if t.vencimento < date.today():
            notificacoes.append({"categoria": "FINANCEIRO", "data": t.vencimento,
                                 "mensagem": f"Título {t.prefixo}{t.numero}/{t.parcela} vencido: R$ {t.saldo}"})
    for e in transito:
        notificacoes.append({"categoria": "ENTREGA", "data": e["ultimo_evento_em"] or date.today(),
                             "mensagem": f"Entrega {e['rastreio']} em trânsito" + (
                                 f" — {e['ultimo_evento']}" if e["ultimo_evento"] else "")})
    for c in meus_chamados:
        if c["aguardando_voce"]:
            notificacoes.append({"categoria": "ATENDIMENTO", "data": c["atualizacao"],
                                 "mensagem": f"Chamado #{c['codigo']} aguarda sua resposta"})
        elif c["status"] == "RESOLVIDO":
            notificacoes.append({"categoria": "ATENDIMENTO", "data": c["atualizacao"],
                                 "mensagem": f"Chamado #{c['codigo']} resolvido: confirme a solução"})
    for d in db.scalars(select(DevolucaoPortal).where(DevolucaoPortal.conta_id == ctx.conta.id,
                                                      DevolucaoPortal.decidido_em.is_not(None))
                        .order_by(DevolucaoPortal.id.desc()).limit(5)):
        notificacoes.append({"categoria": "DEVOLUCAO", "data": d.decidido_em,
                             "mensagem": f"Devolução {d.id}: {d.status.replace('_', ' ').lower()}"})
    notificacoes.sort(key=lambda n: str(n["data"]), reverse=True)
    tab = tabela_preco(db, ctx, cfg)
    tabela = db.get(TabelaPreco, tab) if tab else None
    return {
        "contexto": {"cliente_usuario": ctx.conta.nome, "canal": "PORTAL", "empresa_vendedora": ctx.coligada.razao_social,
                     "pais_uf": f"BR/{ctx.parceiro.uf}", "moeda": "BRL",
                     "politica_preco": tabela.descricao if tabela else "Preço de venda", "status_acesso": ctx.conta.status},
        "cliente": {"id": ctx.parceiro.id, "nome": ctx.parceiro.nome, "documento": ctx.parceiro.cpf_cnpj},
        "pedidos_recentes": meus_pedidos, "entregas_em_transito": transito,
        "faturas_em_aberto": {"quantidade": len(abertos), "total": q(sum((t.saldo for t in abertos), ZERO)),
                              "vencidas": sum(1 for t in abertos if t.vencimento < date.today())},
        "chamados_abertos": chamados_abertos, "creditos_disponiveis": creditos(db, ctx),
        "notificacoes": notificacoes[:20],
    }


# ---- cadastro do cliente (ERP-0292) ---------------------------------------------------------------

CAMPOS_FISCAIS = ("nome", "inscricao_estadual", "cep", "logradouro", "numero", "complemento", "bairro", "cidade",
                  "uf", "codigo_ibge")


def cadastro(db: Session, ctx: ContextoPortal) -> dict:
    p = ctx.parceiro
    perfil = db.scalar(select(PerfilCliente).where(PerfilCliente.parceiro_id == p.id))
    em_aberto = q(sum((t.saldo for t in db.scalars(_titulos_do_cliente(db, ctx).where(
        Titulo.adiantamento.is_(False), Titulo.status.in_(PENDENTES)))), ZERO))
    from app.modules.portal_cliente.models import AlteracaoCadastro
    pendentes = db.scalars(select(AlteracaoCadastro).where(AlteracaoCadastro.parceiro_id == p.id,
                                                           AlteracaoCadastro.status == "PENDENTE"))
    return {
        "tipo_pessoa": p.tipo_pessoa, "nome_completo_razao": p.nome, "cpf_cnpj": p.cpf_cnpj, "email": p.email,
        "telefone": p.telefone, "inscricao_estadual": p.inscricao_estadual,
        "endereco_fiscal": {k: getattr(p, k) for k in CAMPOS_FISCAIS if k not in ("nome", "inscricao_estadual")},
        "enderecos": [{"id": e.id, "tipo": e.tipo, "descricao": e.descricao, "cep": e.cep, "rua": e.logradouro,
                       "numero": e.numero, "complemento": e.complemento, "bairro": e.bairro, "cidade": e.cidade,
                       "uf": e.uf, "principal": e.principal}
                      for e in db.scalars(select(EnderecoParceiro).where(
                          EnderecoParceiro.parceiro_id == p.id, EnderecoParceiro.ativo.is_(True),
                          EnderecoParceiro.tipo.in_(("ENTREGA", "COBRANCA"))).order_by(EnderecoParceiro.id))],
        "consentimentos": {"termos_aceitos_em": ctx.conta.termos_aceitos_em,
                           "marketing": ctx.conta.consentimento_marketing},
        "perfil_credito": {"limite": p.limite_credito, "em_aberto": em_aberto,
                           "disponivel": q(max(ZERO, p.limite_credito - em_aberto)), "bloqueado": p.bloqueado,
                           "canal": perfil.canal if perfil else None, "segmento": perfil.segmento if perfil else None},
        "alteracoes_pendentes": [{"id": a.id, "dados": json.loads(a.dados), "criado_em": a.criado_em} for a in pendentes],
    }


def salvar_endereco(db: Session, ctx: ContextoPortal, dados, endereco_id: int | None = None) -> EnderecoParceiro:
    if endereco_id:
        e = db.get(EnderecoParceiro, endereco_id)
        if e is None or e.parceiro_id != ctx.parceiro.id or not e.ativo or e.tipo not in ("ENTREGA", "COBRANCA"):
            raise LookupError("Endereço não encontrado")
    else:
        e = EnderecoParceiro(parceiro_id=ctx.parceiro.id, ativo=True)
    for k, v in dados.model_dump().items():
        setattr(e, k, v)
    return mestres.salvar_endereco(db, e)


def pedir_alteracao(db: Session, ctx: ContextoPortal, dados: dict, justificativa: str | None, permitidos: tuple):
    from app.modules.portal_cliente.models import AlteracaoCadastro
    dados = {k: v for k, v in dados.items() if k in permitidos and v not in (None, "")}
    if not dados:
        raise RegraNegocio("Nada a alterar")
    if db.scalar(select(AlteracaoCadastro.id).where(AlteracaoCadastro.parceiro_id == ctx.parceiro.id,
                                                    AlteracaoCadastro.status == "PENDENTE")):
        raise RegraNegocio("Já existe alteração cadastral aguardando análise")
    a = AlteracaoCadastro(conta_id=ctx.conta.id, parceiro_id=ctx.parceiro.id,
                          dados=json.dumps(dados, ensure_ascii=False, default=str), justificativa=justificativa,
                          status="PENDENTE")
    db.add(a)
    db.flush()
    return a


# ---- retaguarda: autocadastro e alterações cadastrais ------------------------------------------------

def validar_pre_cadastro(db: Session, pc) -> None:
    from app.common import cnpj_valido, cpf_valido
    from app.modules.portal_cliente.models import PreCadastro
    pc.cpf_cnpj = so_digitos(pc.cpf_cnpj)
    if (pc.tipo_pessoa == "F" and not cpf_valido(pc.cpf_cnpj)) or (pc.tipo_pessoa == "J" and not cnpj_valido(pc.cpf_cnpj)):
        raise RegraNegocio("CPF/CNPJ inválido")
    pc.email = pc.email.strip().lower()
    if db.scalar(select(PreCadastro.id).where(PreCadastro.cpf_cnpj == pc.cpf_cnpj, PreCadastro.status == "PENDENTE")):
        raise RegraNegocio("Já existe cadastro deste CPF/CNPJ em análise")


def aprovar_pre_cadastro(db: Session, pc, coligada_id: int, filial_id: int, usuario_id: int):
    """Cria (ou reaproveita, pelo CPF/CNPJ) o parceiro cliente e a conta do portal; devolve (conta, token do convite)."""
    from app.modules.portal_cliente import contas
    from app.modules.portal_cliente.models import ContaPortal
    if pc.status != "PENDENTE":
        raise RegraNegocio("Cadastro já analisado")
    p = db.scalar(select(Parceiro).where(Parceiro.cpf_cnpj == pc.cpf_cnpj))
    if p is None:
        p = Parceiro(coligada_id=None, tipo_pessoa=pc.tipo_pessoa, cpf_cnpj=pc.cpf_cnpj, nome=pc.nome, email=pc.email,
                     telefone=pc.telefone, inscricao_estadual=pc.inscricao_estadual,
                     contribuinte_icms=1 if pc.inscricao_estadual else 9, consumidor_final=not pc.inscricao_estadual,
                     cep=pc.cep, logradouro=pc.logradouro, numero=pc.numero, complemento=pc.complemento,
                     bairro=pc.bairro, cidade=pc.cidade, uf=pc.uf, codigo_ibge=pc.codigo_ibge, eh_cliente=True,
                     eh_fornecedor=False, ativo=True)
        db.add(p)
        db.flush()
    elif not p.eh_cliente:
        p.eh_cliente = True  # fornecedor que passa a comprar ganha o papel de cliente
    conta = ContaPortal(tipo="CLIENTE", parceiro_id=p.id, coligada_id=coligada_id, filial_id=filial_id,
                        nome=pc.nome[:120], email=pc.email, consentimento_marketing=pc.consentimento_marketing)
    token = contas.criar_conta(db, conta, usuario_id)
    pc.status, pc.parceiro_id, pc.conta_id, pc.decidido_por = "APROVADO", p.id, conta.id, usuario_id
    db.flush()
    return conta, token


def decidir_alteracao(db: Session, a, aprovar: bool, motivo: str | None, usuario_id: int):
    """Aplica a alteração aprovada: dados fiscais no parceiro; dados do fornecedor no perfil do portal."""
    if a.status != "PENDENTE":
        raise RegraNegocio("Alteração já decidida")
    if not aprovar and len((motivo or "").strip()) < 5:
        raise RegraNegocio("Informe o motivo da recusa")
    if aprovar:
        dados = json.loads(a.dados)
        p = db.get(Parceiro, a.parceiro_id)
        fiscais = {k: v for k, v in dados.items() if k in CAMPOS_FISCAIS}
        if fiscais.get("inscricao_estadual"):
            from app.common import ie_valida
            if not ie_valida(fiscais["inscricao_estadual"], fiscais.get("uf") or p.uf):
                raise RegraNegocio("Inscrição estadual inválida para a UF")
        for k, v in fiscais.items():
            setattr(p, k, v)
        outros = {k: v for k, v in dados.items() if k not in CAMPOS_FISCAIS}
        if outros:
            from app.modules.portal_fornecedor import service as fornecedor
            fornecedor.aplicar_alteracao(db, p.id, outros)
    a.status, a.motivo, a.decidido_por, a.decidido_em = ("APROVADA" if aprovar else "RECUSADA"), motivo, usuario_id, agora()
    db.flush()
    return a
