"""Ciclo dos documentos fiscais próprios além da NF-e: numeração, título a receber, livros, devoluções e o controle de
remessas e retornos. Sem commit; a rota confirma."""
import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.core.service import proximo_numero
from app.modules.fiscal import documentos
from app.modules.fiscal.documentos_models import (
    ConhecimentoTransporte, ControleRemessa, EventoDocumento, Manifesto, NotaComplementar, NotaServico,
)


def _evento(db: Session, documento: str, doc_id: int, tipo: str, descricao: str, justificativa: str | None, r) -> EventoDocumento:
    e = EventoDocumento(documento=documento, documento_id=doc_id, tipo_evento=tipo, descricao=descricao,
                        justificativa=justificativa, cstat=r[0], protocolo=r[1], xml=r[2], em=datetime.now(),
                        usuario_id=db.info.get("usuario_id"))
    db.add(e)
    db.flush()
    return e


def _titulo_receber(db: Session, filial_id: int, parceiro_id: int, prefixo: str, numero: str, valor: Decimal,
                    vencimento: date, natureza_id: int | None, historico: str, origem: str, origem_id: int):
    from app.modules.financeiro import service as financeiro
    from app.modules.financeiro.schemas import TituloIn
    if valor <= 0:
        return None
    from app.modules.modulos_empresa import service as modulos  # claude-2 — financeiro desligado: documento sem título
    if not modulos.ativo(db, filial_id, "FINANCEIRO"):  # claude-2
        return None  # claude-2
    t = financeiro.criar_titulo(db, filial_id, TituloIn(tipo="RECEBER", prefixo=prefixo, numero=numero[:20],
                                                         parceiro_id=parceiro_id, natureza_id=natureza_id,
                                                         emissao=date.today(), vencimento=max(vencimento, date.today()),
                                                         valor=valor, historico=historico[:200]), origem=origem)
    t.origem_id = origem_id
    return t


# ---- NFS-e ------------------------------------------------------------------------------------------

def criar_nfse(db: Session, filial, dados: dict) -> NotaServico:
    n = NotaServico(filial_id=filial.id, numero_dps=proximo_numero(db, filial.id, f"DPS-{dados.get('serie', '1')}"),
                    **dados, usuario_id=db.info.get("usuario_id"))
    documentos.calcular_nfse(n)
    db.add(n)
    db.flush()
    return n


def emitir_nfse(db: Session, n: NotaServico, filial) -> NotaServico:
    from app.modules.cadastros.models import Parceiro
    documentos.transmitir_nfse(db, n, filial, db.get(Parceiro, n.tomador_id))
    if n.estado == "AUTORIZADO" and n.titulo_id is None:
        t = _titulo_receber(db, filial.id, n.tomador_id, "NFS", str(n.numero_nfse or n.numero_dps), n.valor_liquido,
                            n.vencimento or date.today() + timedelta(days=30), n.natureza_id,
                            f"NFS-e {n.numero_nfse} — {n.discriminacao[:120]}", "NFSE", n.id)
        n.titulo_id = t.id if t else None
    db.flush()
    return n


def cancelar_nfse(db: Session, n: NotaServico, filial, justificativa: str, codigo: int) -> NotaServico:
    _titulo_cancelavel(db, n.titulo_id)
    r = documentos.cancelar_nfse(db, n, filial, justificativa, codigo)
    _evento(db, "NFSE", n.id, "101101", "Cancelamento", justificativa, r)
    _cancelar_titulo(db, n.titulo_id, f"NFS-e {n.numero_nfse} cancelada")
    return n


def _titulo_cancelavel(db: Session, titulo_id: int | None) -> None:
    from app.modules.financeiro.models import Titulo
    t = db.get(Titulo, titulo_id) if titulo_id else None
    if t is not None and t.valor_baixado > 0:
        raise RegraNegocio("O título do documento já tem baixa: estorne antes de cancelar")


def _cancelar_titulo(db: Session, titulo_id: int | None, motivo: str) -> None:
    from app.modules.financeiro import service as financeiro
    from app.modules.financeiro.models import CANCELADO, Titulo
    t = db.get(Titulo, titulo_id) if titulo_id else None
    if t is not None and t.status != CANCELADO:
        financeiro._cancelar(t, motivo, date.today())
        from app.modules.contabil import service as contabil
        contabil.estornar_origem(db, "TITULO", t.id, date.today())


# ---- CT-e e MDF-e ----------------------------------------------------------------------------------

def criar_cte(db: Session, filial, dados: dict) -> ConhecimentoTransporte:
    serie = dados.get("serie", "1")
    numero = proximo_numero(db, filial.id, f"CTE-57-{serie}")
    c = ConhecimentoTransporte(filial_id=filial.id, numero=numero, **dados, usuario_id=db.info.get("usuario_id"))
    c.chave = documentos.chave_dfe(filial.uf, datetime.now(), filial.cnpj, "57", serie, numero)
    if c.cst_icms == "00" and filial.crt == 3:
        c.valor_icms = q(c.valor_prestacao * c.aliquota_icms / 100)
    componentes = json.loads(c.componentes or "[]")
    if componentes and q(sum(Decimal(str(x["valor"])) for x in componentes)) != q(c.valor_prestacao):
        raise RegraNegocio("Os componentes do frete devem somar o valor da prestação")
    db.add(c)
    db.flush()
    return c


def emitir_cte(db: Session, c: ConhecimentoTransporte, filial) -> ConhecimentoTransporte:
    from app.modules.cadastros.models import Parceiro
    rem, dest = db.get(Parceiro, c.remetente_id), db.get(Parceiro, c.destinatario_id)
    documentos.transmitir_cte(db, c, filial, rem, dest)
    if c.estado == "AUTORIZADO" and c.titulo_id is None:
        tomador = {0: c.remetente_id, 3: c.destinatario_id}.get(c.tomador, c.remetente_id)
        t = _titulo_receber(db, filial.id, tomador, "CTE", str(c.numero), c.valor_receber, date.today() + timedelta(days=30),
                            None, f"Frete CT-e {c.numero}", "CTE", c.id)
        c.titulo_id = t.id if t else None
    db.flush()
    return c


def criar_mdfe(db: Session, filial, dados: dict) -> Manifesto:
    serie = dados.get("serie", "1")
    numero = proximo_numero(db, filial.id, f"MDFE-58-{serie}")
    m = Manifesto(filial_id=filial.id, numero=numero, **dados, usuario_id=db.info.get("usuario_id"))
    m.chave = documentos.chave_dfe(filial.uf, datetime.now(), filial.cnpj, "58", serie, numero)
    db.add(m)
    db.flush()
    return m


# ---- NF-e complementar ------------------------------------------------------------------------------

def criar_complementar(db: Session, filial, origem, dados: dict) -> NotaComplementar:
    if origem.status_nfe != "AUTORIZADA" or not origem.chave_acesso:
        raise RegraNegocio("A NF-e original precisa estar autorizada")
    if origem.filial_id != filial.id:
        raise RegraNegocio("NF-e de outra filial")
    tipo = dados["tipo"]
    if tipo == "PRECO" and dados.get("valor_produtos", 0) <= 0:
        raise RegraNegocio("Complemento de preço exige o valor complementar")
    if tipo == "ICMS" and dados.get("valor_icms", 0) <= 0:
        raise RegraNegocio("Complemento de ICMS exige o valor do ICMS")
    if tipo == "IPI" and dados.get("valor_ipi", 0) <= 0:
        raise RegraNegocio("Complemento de IPI exige o valor do IPI")
    if tipo == "ICMS_ST" and dados.get("valor_icms_st", 0) <= 0:
        raise RegraNegocio("Complemento de ST exige o valor do ICMS-ST")
    serie = origem.serie
    numero = proximo_numero(db, filial.id, f"NFE-55-{serie}")  # mesma sequência da NF-e
    c = NotaComplementar(filial_id=filial.id, movimento_origem_id=origem.id, chave_referenciada=origem.chave_acesso,
                         serie=serie, numero=numero, cfop=origem.itens[0].cfop, usuario_id=db.info.get("usuario_id"),
                         **dados)
    c.valor_total = q(c.valor_produtos + c.valor_ipi + c.valor_icms_st)
    c.chave = documentos.chave_dfe(filial.uf, datetime.now(), filial.cnpj, "55", serie, numero)
    db.add(c)
    db.flush()
    return c


def emitir_complementar(db: Session, c: NotaComplementar, filial) -> NotaComplementar:
    from app.modules.movimentos.models import Movimento
    origem = db.get(Movimento, c.movimento_origem_id)
    documentos.transmitir_complementar(db, c, filial, origem)
    if c.estado == "AUTORIZADO" and c.titulo_id is None and origem.tipo.efeito_fiscal == "SAIDA" and origem.parceiro_id:
        t = _titulo_receber(db, filial.id, origem.parceiro_id, "NFC", str(c.numero), c.valor_total,
                            date.today() + timedelta(days=30), origem.natureza_id,
                            f"NF-e complementar {c.numero} ref. NF-e {origem.numero}", "NFE_COMPLEMENTAR", c.id)
        c.titulo_id = t.id if t else None
    db.flush()
    return c


def complementares_periodo(db: Session, filial_id: int, inicio: date, fim: date) -> list[NotaComplementar]:
    return list(db.scalars(select(NotaComplementar).where(
        NotaComplementar.filial_id == filial_id, NotaComplementar.estado.in_(("AUTORIZADO", "CANCELADO")),
        NotaComplementar.autorizado_em >= datetime.combine(inicio, datetime.min.time()),
        NotaComplementar.autorizado_em <= datetime.combine(fim, datetime.max.time()))))


# ---- devoluções fiscais (ERP-0141) -------------------------------------------------------------------

CFOP_DEVOLUCAO = {"5102": "1202", "6102": "2202", "5101": "1201", "6101": "2201", "5405": "1411", "6404": "2411",
                  "1102": "5202", "2102": "6202", "1101": "5201", "2101": "6201", "1403": "5411", "2403": "6411"}


def previa_devolucao(db: Session, origem, itens: list[dict]) -> dict:
    """Quantidade por item e tributos proporcionais (o que a devolução vai levar), sem gravar nada."""
    from app.modules.movimentos.models import CAMPOS_VALOR_ITEM
    if origem.status != "CONCLUIDO":
        raise RegraNegocio("Só documento concluído é devolvido")
    por_id = {i.id: i for i in origem.itens}
    selecao = [(por_id.get(s["item_id"]), Decimal(str(s["quantidade"]))) for s in itens] if itens else \
        [(i, i.quantidade - i.quantidade_devolvida) for i in origem.itens if i.quantidade > i.quantidade_devolvida]
    linhas, tot = [], defaultdict(lambda: ZERO)
    for item, qtd in selecao:
        if item is None:
            raise RegraNegocio("Item não pertence ao documento")
        saldo = item.quantidade - item.quantidade_devolvida
        if qtd > saldo:
            raise RegraNegocio(f"Item {item.item}: devolver {qtd} com saldo {saldo.normalize()}")
        fator = qtd / item.quantidade
        valores = {c: q(getattr(item, c) * fator) for c in CAMPOS_VALOR_ITEM}
        for c in ("valor_total", "valor_icms", "valor_ipi", "valor_pis", "valor_cofins", "valor_icms_st"):
            tot[c] += valores.get(c, ZERO)
        linhas.append({"item_id": item.id, "produto": f"{item.produto.codigo} {item.produto.descricao}", "quantidade": qtd,
                       "saldo": saldo, "cfop_origem": item.cfop, "cfop_devolucao": CFOP_DEVOLUCAO.get(item.cfop),
                       **{c: valores.get(c, ZERO) for c in ("valor_total", "valor_icms", "valor_ipi", "valor_pis",
                                                             "valor_cofins", "valor_icms_st")}})
    return {"documento": {"id": origem.id, "numero": origem.numero, "chave": origem.chave_acesso,
                          "parceiro": origem.parceiro_nome}, "itens": linhas, "totais": {k: q(v) for k, v in tot.items()}}


def devolver(db: Session, filial, origem, itens: list[dict], motivo: str, data: date):
    """Gera a devolução pelo fluxo do movimento (estoque, financeiro, contábil) com a NF-e própria referenciando a
    original e o motivo nas informações complementares."""
    from app.modules.movimentos import service as movimentos
    from app.modules.movimentos.models import TipoMovimento
    from app.modules.movimentos.schemas import AtenderIn, ItemAtender
    if len(motivo.strip()) < 10:
        raise RegraNegocio("Informe o motivo da devolução (mínimo 10 caracteres)")
    previa_devolucao(db, origem, itens)
    tipo = db.scalar(select(TipoMovimento).where(TipoMovimento.devolucao, TipoMovimento.ativo,
                                                 TipoMovimento.tipo_origem_devolucao_id == origem.tipo_id))
    if tipo is not None and not tipo.emite_nfe and origem.chave_acesso and not origem.tipo.documento_terceiro:
        raise RegraNegocio(f"O tipo de devolução {tipo.codigo} não emite NF-e própria: ajuste-o antes de devolver")
    mov = movimentos.devolver(db, filial, origem, AtenderIn(data=data, itens=[ItemAtender(**i) for i in itens]))
    mov.observacao = f"{mov.observacao or ''} | Motivo: {motivo.strip()}"[:2000]
    if origem.tipo.efeito_fiscal == "SAIDA":  # devolução de venda: volta retida até a inspeção de retorno (v5 07-08)
        from app.modules.estoque.retorno import reter_devolucao
        db.flush()
        reter_devolucao(db, mov, motivo.strip())
    if mov.xml_nfe:  # o motivo vai nas informações complementares da NF-e de devolução
        from app.config import settings
        from app.modules.fiscal import nfe
        mov.xml_nfe = nfe.gerar_xml(mov, filial, mov.chave_acesso, ambiente=settings.fiscal_ambiente,
                                    chave_referenciada=origem.chave_acesso)
    db.flush()
    return mov


# ---- remessas e retornos ----------------------------------------------------------------------------

CFOP_REMESSA = {"5915": "CONSERTO", "6915": "CONSERTO", "5912": "DEMONSTRACAO", "6912": "DEMONSTRACAO",
                "5901": "INDUSTRIALIZACAO", "6901": "INDUSTRIALIZACAO", "5917": "CONSIGNACAO", "6917": "CONSIGNACAO",
                "5905": "ARMAZEM", "6905": "ARMAZEM", "5908": "COMODATO", "6908": "COMODATO",
                "5949": None, "6949": None}
CFOP_RETORNO = {"1916": "CONSERTO", "2916": "CONSERTO", "1913": "DEMONSTRACAO", "2913": "DEMONSTRACAO",
                "1902": "INDUSTRIALIZACAO", "2902": "INDUSTRIALIZACAO", "1903": "INDUSTRIALIZACAO", "2903": "INDUSTRIALIZACAO",
                "1918": "CONSIGNACAO", "2918": "CONSIGNACAO", "1919": "CONSIGNACAO", "2919": "CONSIGNACAO",
                "1906": "ARMAZEM", "2906": "ARMAZEM", "1909": "COMODATO", "2909": "COMODATO"}
PRAZO_DIAS = {"CONSERTO": 180, "DEMONSTRACAO": 60, "INDUSTRIALIZACAO": 180}


def sincronizar_remessas(db: Session, filial_ids: list[int]) -> dict:
    """Abre um controle para cada saída de remessa e casa as entradas de retorno com as remessas abertas do mesmo
    parceiro e tipo (por produto, da mais antiga para a mais nova)."""
    from app.modules.movimentos.models import CANCELADO, Movimento, TipoMovimento
    novos = casados = 0
    movs = db.scalars(select(Movimento).join(TipoMovimento, TipoMovimento.id == Movimento.tipo_id).where(
        Movimento.filial_id.in_(filial_ids or [0]), Movimento.data_conclusao.is_not(None), Movimento.status != CANCELADO)
        .order_by(Movimento.data_emissao, Movimento.id)).unique().all()
    existentes = {c.movimento_id for c in db.scalars(select(ControleRemessa).where(ControleRemessa.filial_id.in_(filial_ids or [0])))}
    for m in movs:
        if m.tipo.efeito_fiscal != "SAIDA" or m.id in existentes:
            continue
        tipos = {CFOP_REMESSA.get(i.cfop) for i in m.itens if i.cfop in CFOP_REMESSA}
        tipos.discard(None)
        if not tipos:
            continue
        tipo = tipos.pop()
        db.add(ControleRemessa(filial_id=m.filial_id, movimento_id=m.id, parceiro_id=m.parceiro_id, tipo=tipo,
                               chave=m.chave_acesso, data=m.data_emissao,
                               prazo=m.data_emissao + timedelta(days=PRAZO_DIAS[tipo]) if tipo in PRAZO_DIAS else None,
                               itens=json.dumps([{"item_id": i.id, "produto_id": i.produto_id, "quantidade": str(i.quantidade),
                                                  "retornada": "0", "valor_unitario": str(i.preco_unitario)}
                                                 for i in m.itens if CFOP_REMESSA.get(i.cfop) == tipo])))
        novos += 1
    db.flush()
    abertos = db.scalars(select(ControleRemessa).where(ControleRemessa.filial_id.in_(filial_ids or [0]),
                                                       ControleRemessa.estado != "ENCERRADA").order_by(ControleRemessa.data)).all()
    ja_usados = {r["movimento_id"] for c in db.scalars(select(ControleRemessa).where(
        ControleRemessa.filial_id.in_(filial_ids or [0]))) for r in json.loads(c.retornos or "[]")}
    for m in movs:
        if m.tipo.efeito_fiscal != "ENTRADA" or m.id in ja_usados:
            continue
        itens_ret = [i for i in m.itens if i.cfop in CFOP_RETORNO]
        if not itens_ret:
            continue
        usado = False
        for i in itens_ret:
            restante = i.quantidade
            for c in abertos:
                if restante <= 0:
                    break
                if c.parceiro_id != m.parceiro_id or c.tipo != CFOP_RETORNO[i.cfop] or c.data > m.data_entrada_saida:
                    continue
                linhas = json.loads(c.itens)
                for ln in linhas:
                    saldo = Decimal(ln["quantidade"]) - Decimal(ln["retornada"])
                    if ln["produto_id"] != i.produto_id or saldo <= 0 or restante <= 0:
                        continue
                    usar = min(saldo, restante)
                    ln["retornada"] = str(Decimal(ln["retornada"]) + usar)
                    restante -= usar
                    retornos = json.loads(c.retornos or "[]")
                    retornos.append({"movimento_id": m.id, "chave": m.chave_acesso, "data": str(m.data_entrada_saida),
                                     "produto_id": i.produto_id, "quantidade": str(usar)})
                    c.retornos = json.dumps(retornos)
                    usado = True
                c.itens = json.dumps(linhas)
                c.estado = _estado_remessa(linhas)
        casados += 1 if usado else 0
    db.flush()
    return {"remessas_novas": novos, "retornos_casados": casados}


def _estado_remessa(linhas: list[dict]) -> str:
    retornado = sum(Decimal(l["retornada"]) for l in linhas)
    total = sum(Decimal(l["quantidade"]) for l in linhas)
    return "ENCERRADA" if retornado >= total else "PARCIAL" if retornado > 0 else "ABERTA"


def painel_remessas(db: Session, filial_ids: list[int]) -> list[dict]:
    from app.modules.cadastros.models import Parceiro, Produto
    hoje = date.today()
    saida = []
    for c in db.scalars(select(ControleRemessa).where(ControleRemessa.filial_id.in_(filial_ids or [0]))
                        .order_by(ControleRemessa.estado, ControleRemessa.prazo)):
        linhas = json.loads(c.itens)
        produtos = {p.id: p for p in db.scalars(select(Produto).where(Produto.id.in_([l["produto_id"] for l in linhas] or [0])))}
        saldo_valor = sum((Decimal(l["quantidade"]) - Decimal(l["retornada"])) * Decimal(l["valor_unitario"]) for l in linhas)
        saida.append({"id": c.id, "tipo": c.tipo, "parceiro": db.get(Parceiro, c.parceiro_id).nome if c.parceiro_id else None,
                      "movimento_id": c.movimento_id, "chave": c.chave, "data": c.data, "prazo": c.prazo, "estado": c.estado,
                      "vencida": bool(c.prazo and c.prazo < hoje and c.estado != "ENCERRADA"),
                      "dias_para_vencer": (c.prazo - hoje).days if c.prazo else None, "saldo_valor": q(saldo_valor),
                      "itens": [{**l, "produto": f"{produtos[l['produto_id']].codigo} {produtos[l['produto_id']].descricao}"
                                 if l["produto_id"] in produtos else l["produto_id"],
                                 "saldo": str(Decimal(l["quantidade"]) - Decimal(l["retornada"]))} for l in linhas],
                      "retornos": json.loads(c.retornos or "[]")})
    return saida
