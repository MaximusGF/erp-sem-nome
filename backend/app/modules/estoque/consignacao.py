"""Consignação recebida e enviada. Sem commit; a rota confirma.

Cada operação gera o documento fiscal por `movimentos.service.salvar` + `concluir`, com o tipo de movimento da
configuração. O CFOP sai do próprio tipo ou da regra fiscal ligada a ele, e é conferido aqui pela operação:

| Sentido | Operação | CFOP | Estoque |
|---|---|---|---|
| Enviada | remessa | 5917/6917 | sai do local de origem e entra no local "em poder de terceiros", pelo custo médio |
| Enviada | retorno | 1918/2918 (NF de entrada nossa) | volta do local de terceiros ao de origem, pelo custo da remessa |
| Enviada | faturamento do vendido | 5111 a 5114 / 6111 a 6114 | sai do local de terceiros pela NF de venda, com título a receber |
| Recebida | entrada | 1917/2917 (NF do consignante) | não entra no estoque valorizado: só o controle da consignação |
| Recebida | devolução | 5918/6918 | nada a baixar |
| Recebida | uso ou compra | 1111/1113 / 2111/2113 (NF de venda do consignante) | entra no estoque pela NF de compra, com título a pagar; no uso, já sai como consumo |
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import Parceiro, Produto
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero
from app.modules.estoque import service as estoque
from app.modules.estoque.models import LocalEstoque
from app.modules.estoque.models_consignacao import (
    ConfigConsignacao, Consignacao, ConsignacaoEvento, ConsignacaoItem,
)

LOCAL_TERCEIROS = "CSG-TERC"
# operação → (campo na configuração, código do tipo padrão, finais de CFOP aceitos, efeito no estoque, financeiro)
OPERACOES = {
    "REMESSA": ("tipo_remessa_id", "CSG-REM", ("917",), "NENHUM", "NENHUM", "SAIDA"),
    "RETORNO": ("tipo_retorno_id", "CSG-RET", ("918",), "NENHUM", "NENHUM", "ENTRADA"),
    "VENDA": ("tipo_venda_id", "CSG-VEN", ("111", "112", "113", "114"), "SAIDA", "RECEBER", "SAIDA"),
    "ENTRADA": ("tipo_entrada_id", "CSG-ENT", ("917",), "NENHUM", "NENHUM", "ENTRADA"),
    "DEVOLUCAO": ("tipo_devolucao_id", "CSG-DEV", ("918",), "NENHUM", "NENHUM", "SAIDA"),
    "COMPRA": ("tipo_compra_id", "CSG-CMP", ("111", "113"), "ENTRADA", "PAGAR", "ENTRADA"),
}


def config(db: Session, coligada_id: int) -> ConfigConsignacao:
    cfg = db.scalar(select(ConfigConsignacao).where(ConfigConsignacao.coligada_id == coligada_id))
    if cfg is None:
        cfg = ConfigConsignacao(coligada_id=coligada_id)
        db.add(cfg)
        db.flush()
    return cfg


def tipo_da_operacao(db: Session, coligada_id: int, operacao: str):
    """Tipo de movimento da operação, conferido: efeito de estoque, financeiro e fiscal esperados."""
    from app.modules.movimentos.models import TipoMovimento
    campo, codigo, _, efeito_estoque, efeito_financeiro, efeito_fiscal = OPERACOES[operacao]
    tipo_id = getattr(config(db, coligada_id), campo)
    tipo = db.get(TipoMovimento, tipo_id) if tipo_id else db.scalar(
        select(TipoMovimento).where(TipoMovimento.codigo == codigo))
    if tipo is None or not tipo.ativo:
        raise RegraNegocio(f"Configure o tipo de movimento da {operacao.lower()} de consignação "
                           f"(padrão {codigo}) em Estoque → Consignação")
    if (tipo.efeito_estoque, tipo.efeito_financeiro, tipo.efeito_fiscal) != (efeito_estoque, efeito_financeiro,
                                                                               efeito_fiscal):
        raise RegraNegocio(f"Tipo {tipo.codigo} não serve para a {operacao.lower()} de consignação: esperado estoque "
                           f"{efeito_estoque}, financeiro {efeito_financeiro} e fiscal {efeito_fiscal}")
    return tipo


def validar_config(db: Session, cfg: ConfigConsignacao) -> None:
    for operacao, (campo, *_resto) in OPERACOES.items():
        if getattr(cfg, campo):
            tipo_da_operacao(db, cfg.coligada_id, operacao)


def local_terceiros(db: Session, filial_id: int) -> LocalEstoque:
    """Local que representa o nosso estoque em poder de terceiros (consignação enviada), um por filial."""
    local = db.scalar(select(LocalEstoque).where(LocalEstoque.filial_id == filial_id,
                                                 LocalEstoque.codigo == LOCAL_TERCEIROS))
    if local is None:
        local = LocalEstoque(filial_id=filial_id, codigo=LOCAL_TERCEIROS,
                             descricao="Em poder de terceiros (consignação)")
        db.add(local)
        db.flush()
    return local


def _documento(db: Session, filial: Filial, c: Consignacao, operacao: str, itens: list[tuple], *,
               local_id: int | None = None, doc: dict | None = None, usuario_id: int | None = None):
    """Gera e conclui o movimento fiscal da operação. `itens`: [(produto_id, quantidade, preço)]."""
    from app.modules.movimentos import service as movimentos
    from app.modules.movimentos.schemas import ItemIn, MovimentoIn
    tipo = tipo_da_operacao(db, filial.coligada_id, operacao)
    doc = doc or {}
    if tipo.documento_terceiro and not doc.get("numero"):
        raise RegraNegocio("Informe número, série e chave da NF do consignante")
    mov = movimentos.salvar(db, filial, MovimentoIn(
        tipo_id=tipo.id, parceiro_id=c.parceiro_id, local_id=local_id,
        condicao_pagamento_id=c.condicao_pagamento_id if tipo.efeito_financeiro != "NENHUM" else None,
        numero=doc.get("numero") if tipo.documento_terceiro else None,
        serie=doc.get("serie") if tipo.documento_terceiro else None,
        chave_acesso=doc.get("chave_acesso") if tipo.documento_terceiro else None,
        observacao=f"Consignação {c.tipo.lower()} {c.numero} · {operacao.lower()}",
        itens=[ItemIn(produto_id=p, quantidade=qtd, preco_unitario=preco) for p, qtd, preco in itens]))
    finais = OPERACOES[operacao][2]
    for it in mov.itens:
        if not (it.cfop or "")[-3:] in finais:
            raise RegraNegocio(f"CFOP {it.cfop} do tipo {tipo.codigo} não é de {operacao.lower()} de consignação "
                               f"(esperado final {', '.join(finais)})")
    movimentos.concluir(db, filial, mov)
    return mov


def _evento(db: Session, c: Consignacao, operacao: str, item: ConsignacaoItem | None, quantidade: Decimal,
            valor: Decimal, movimento_id: int | None, usuario_id: int | None, obs: str | None = None) -> None:
    db.add(ConsignacaoEvento(consignacao_id=c.id, item_id=item.id if item else None, operacao=operacao,
                             quantidade=quantidade, valor=q(valor), movimento_id=movimento_id, usuario_id=usuario_id,
                             em=datetime.now(), observacao=obs))


def abrir(db: Session, filial: Filial, dados, usuario_id: int) -> Consignacao:
    """Enviada: remessa ao consignatário. Recebida: entrada pela NF do consignante (fora do estoque valorizado)."""
    parceiro = db.get(Parceiro, dados.parceiro_id)
    if parceiro is None or parceiro.coligada_id not in (None, filial.coligada_id) or not parceiro.ativo:
        raise RegraNegocio("Parceiro não encontrado nesta coligada")
    if dados.tipo == "ENVIADA" and not parceiro.eh_cliente:
        raise RegraNegocio("Consignação enviada é para um cliente (consignatário)")
    if dados.tipo == "RECEBIDA" and not parceiro.eh_fornecedor:
        raise RegraNegocio("Consignação recebida é de um fornecedor (consignante)")
    estoque.validar_local(db, dados.local_id, filial.id)
    if db.get(LocalEstoque, dados.local_id).codigo == LOCAL_TERCEIROS:
        raise RegraNegocio("Escolha o local físico, não o local de estoque em poder de terceiros")
    if dados.prazo and dados.prazo < date.today():
        raise RegraNegocio("Prazo da consignação já vencido")
    if not dados.itens:
        raise RegraNegocio("Informe os itens da consignação")
    c = Consignacao(filial_id=filial.id, numero=proximo_numero(db, filial.id, f"CSG-{dados.tipo}"), tipo=dados.tipo,
                    parceiro_id=parceiro.id, local_id=dados.local_id, data=date.today(), prazo=dados.prazo,
                    condicao_pagamento_id=dados.condicao_pagamento_id, observacao=dados.observacao)
    vistos = set()
    for i in dados.itens:
        produto = db.get(Produto, i.produto_id)
        if produto is None or not produto.controla_estoque:
            raise RegraNegocio(f"Produto {i.produto_id} não encontrado ou não controla estoque")
        if i.produto_id in vistos:
            raise RegraNegocio(f"Produto {produto.codigo} repetido na consignação")
        vistos.add(i.produto_id)
        c.itens.append(ConsignacaoItem(produto_id=i.produto_id, quantidade=i.quantidade,
                                       preco_unitario=i.preco_unitario))
    db.add(c)
    db.flush()
    itens = [(i.produto_id, i.quantidade, i.preco_unitario) for i in c.itens]
    if c.tipo == "ENVIADA":
        mov = _documento(db, filial, c, "REMESSA", itens, usuario_id=usuario_id)
        terceiros = local_terceiros(db, filial.id)
        for i in c.itens:
            produto = db.get(Produto, i.produto_id)
            k = estoque.saida(db, produto=produto, local_id=c.local_id, data=c.data, quantidade=i.quantidade,
                              historico=f"Remessa em consignação {c.numero} - {parceiro.nome}", movimento_id=mov.id)
            estoque.entrada(db, produto=produto, local_id=terceiros.id, data=c.data, quantidade=i.quantidade,
                            custo_unitario=k.custo_unitario, movimento_id=mov.id,
                            historico=f"Em poder de {parceiro.nome} (consignação {c.numero})")
            i.custo_unitario = k.custo_unitario
            _evento(db, c, "REMESSA", i, i.quantidade, i.quantidade * i.preco_unitario, mov.id, usuario_id)
    else:
        mov = _documento(db, filial, c, "ENTRADA", itens, doc=dados.documento or {}, usuario_id=usuario_id)
        for i in c.itens:
            _evento(db, c, "ENTRADA", i, i.quantidade, i.quantidade * i.preco_unitario, mov.id, usuario_id,
                    "Estoque de terceiro: fora do estoque valorizado")
    db.flush()
    return c


def _itens(c: Consignacao, pedidos: list) -> list[tuple[ConsignacaoItem, Decimal, Decimal]]:
    por_id = {i.id: i for i in c.itens}
    saida = []
    for p in pedidos:
        item = por_id.get(p.item_id)
        if item is None:
            raise RegraNegocio(f"Item {p.item_id} não pertence à consignação {c.numero}")
        if p.quantidade <= 0 or p.quantidade > item.saldo:
            raise RegraNegocio(f"Quantidade {q(p.quantidade, 4).normalize()} excede o saldo em consignação do item "
                               f"({q(item.saldo, 4).normalize()})")
        preco = p.preco_unitario if getattr(p, "preco_unitario", None) else item.preco_unitario
        saida.append((item, p.quantidade, preco))
    if not saida:
        raise RegraNegocio("Informe os itens da operação")
    return saida


def _exigir(c: Consignacao, tipo: str) -> None:
    if c.tipo != tipo:
        raise RegraNegocio(f"Operação de consignação {tipo.lower()}; esta é {c.tipo.lower()}")
    if c.status != "ABERTA":
        raise RegraNegocio(f"Consignação {c.status.lower()}")


def _talvez_encerrar(c: Consignacao) -> None:
    if all(i.saldo <= 0 for i in c.itens):
        c.status = "ENCERRADA"


def retornar(db: Session, filial: Filial, c: Consignacao, pedidos: list, doc: dict, usuario_id: int) -> Consignacao:
    """Enviada: o consignatário devolve; a NF de entrada (1918/2918) é nossa e o estoque volta ao local de origem
    pelo custo da remessa."""
    _exigir(c, "ENVIADA")
    itens = _itens(c, pedidos)
    mov = _documento(db, filial, c, "RETORNO", [(i.produto_id, qtd, preco) for i, qtd, preco in itens], doc=doc,
                     usuario_id=usuario_id)
    terceiros = local_terceiros(db, filial.id)
    for i, qtd, preco in itens:
        produto = db.get(Produto, i.produto_id)
        estoque.saida(db, produto=produto, local_id=terceiros.id, data=date.today(), quantidade=qtd,
                      historico=f"Retorno de consignação {c.numero}", movimento_id=mov.id, custo_unitario=i.custo_unitario)
        estoque.entrada(db, produto=produto, local_id=c.local_id, data=date.today(), quantidade=qtd,
                        custo_unitario=i.custo_unitario, movimento_id=mov.id,
                        historico=f"Retorno de consignação {c.numero}")
        i.quantidade_devolvida += qtd
        _evento(db, c, "RETORNO", i, qtd, qtd * preco, mov.id, usuario_id)
    _talvez_encerrar(c)
    db.flush()
    return c


def faturar(db: Session, filial: Filial, c: Consignacao, pedidos: list, usuario_id: int) -> Consignacao:
    """Enviada: acerto do que o consignatário vendeu — NF de venda a partir do local em poder de terceiros."""
    _exigir(c, "ENVIADA")
    if not c.condicao_pagamento_id:
        raise RegraNegocio("Informe a condição de pagamento da consignação para faturar o vendido")
    itens = _itens(c, pedidos)
    mov = _documento(db, filial, c, "VENDA", [(i.produto_id, qtd, preco) for i, qtd, preco in itens],
                     local_id=local_terceiros(db, filial.id).id, usuario_id=usuario_id)
    for i, qtd, preco in itens:
        i.quantidade_faturada += qtd
        _evento(db, c, "VENDA", i, qtd, qtd * preco, mov.id, usuario_id)
    _talvez_encerrar(c)
    db.flush()
    return c


def devolver(db: Session, filial: Filial, c: Consignacao, pedidos: list, usuario_id: int) -> Consignacao:
    """Recebida: devolução ao consignante do que não foi usado (NF nossa, sem baixa de estoque valorizado)."""
    _exigir(c, "RECEBIDA")
    itens = _itens(c, pedidos)
    mov = _documento(db, filial, c, "DEVOLUCAO", [(i.produto_id, qtd, preco) for i, qtd, preco in itens],
                     usuario_id=usuario_id)
    for i, qtd, preco in itens:
        i.quantidade_devolvida += qtd
        _evento(db, c, "DEVOLUCAO", i, qtd, qtd * preco, mov.id, usuario_id)
    _talvez_encerrar(c)
    db.flush()
    return c


def comprar(db: Session, filial: Filial, c: Consignacao, pedidos: list, doc: dict, consumir: bool,
            usuario_id: int) -> Consignacao:
    """Recebida: o uso ou a compra gera a compra — NF de venda do consignante entra no estoque valorizado com
    título a pagar; no uso (`consumir`), o material já sai como consumo do local."""
    _exigir(c, "RECEBIDA")
    if not c.condicao_pagamento_id:
        raise RegraNegocio("Informe a condição de pagamento da consignação para gerar a compra")
    itens = _itens(c, pedidos)
    mov = _documento(db, filial, c, "COMPRA", [(i.produto_id, qtd, preco) for i, qtd, preco in itens],
                     local_id=c.local_id, doc=doc, usuario_id=usuario_id)
    for i, qtd, preco in itens:
        i.quantidade_faturada += qtd
        _evento(db, c, "COMPRA", i, qtd, qtd * preco, mov.id, usuario_id)
        if consumir:
            estoque.saida(db, produto=db.get(Produto, i.produto_id), local_id=c.local_id, data=date.today(),
                          quantidade=qtd, historico=f"Consumo do consignado {c.numero}", movimento_id=mov.id)
            _evento(db, c, "CONSUMO", i, qtd, qtd * preco, mov.id, usuario_id, "Uso do material consignado")
    _talvez_encerrar(c)
    db.flush()
    return c


def visao(db: Session, c: Consignacao, detalhe: bool = True) -> dict:
    parceiro = db.get(Parceiro, c.parceiro_id)
    saldo_valor = q(sum((i.saldo * i.preco_unitario for i in c.itens), ZERO))
    d = {"id": c.id, "numero": c.numero, "tipo": c.tipo, "parceiro_id": c.parceiro_id, "parceiro": parceiro.nome,
         "local_id": c.local_id, "status": c.status, "data": c.data, "prazo": c.prazo,
         "vencida": bool(c.prazo and c.prazo < date.today() and c.status == "ABERTA"),
         "condicao_pagamento_id": c.condicao_pagamento_id, "observacao": c.observacao, "saldo_valor": saldo_valor}
    if detalhe:
        produtos = {p.id: p for p in db.scalars(select(Produto).where(Produto.id.in_([i.produto_id for i in c.itens])))}
        d["itens"] = [{"id": i.id, "produto_id": i.produto_id, "codigo": produtos[i.produto_id].codigo,
                       "descricao": produtos[i.produto_id].descricao, "quantidade": i.quantidade,
                       "preco_unitario": i.preco_unitario, "custo_unitario": i.custo_unitario,
                       "devolvida": i.quantidade_devolvida, "faturada": i.quantidade_faturada, "saldo": i.saldo}
                      for i in c.itens]
        d["eventos"] = [{"operacao": e.operacao, "item_id": e.item_id, "quantidade": e.quantidade, "valor": e.valor,
                         "movimento_id": e.movimento_id, "em": e.em, "observacao": e.observacao}
                        for e in db.scalars(select(ConsignacaoEvento).where(ConsignacaoEvento.consignacao_id == c.id)
                                            .order_by(ConsignacaoEvento.id))]
    return d


def saldos(db: Session, filiais: list[int], tipo: str) -> list[dict]:
    """Saldo por parceiro e produto das consignações abertas (quantidade e valor da consignação)."""
    linhas: dict[tuple, dict] = {}
    for c in db.scalars(select(Consignacao).where(Consignacao.filial_id.in_(filiais), Consignacao.tipo == tipo,
                                                  Consignacao.status == "ABERTA")):
        for i in c.itens:
            if i.saldo <= 0:
                continue
            chave = (c.parceiro_id, i.produto_id)
            linha = linhas.setdefault(chave, {"parceiro_id": c.parceiro_id, "produto_id": i.produto_id,
                                              "quantidade": ZERO, "valor": ZERO, "consignacoes": []})
            linha["quantidade"] += i.saldo
            linha["valor"] = q(linha["valor"] + i.saldo * i.preco_unitario)
            linha["consignacoes"].append(c.numero)
    nomes = {p.id: p.nome for p in db.scalars(select(Parceiro).where(
        Parceiro.id.in_({k[0] for k in linhas} or {0})))}
    produtos = {p.id: p for p in db.scalars(select(Produto).where(Produto.id.in_({k[1] for k in linhas} or {0})))}
    return [{**v, "parceiro": nomes.get(v["parceiro_id"]), "produto": produtos[v["produto_id"]].codigo,
             "descricao": produtos[v["produto_id"]].descricao} for v in linhas.values()]
