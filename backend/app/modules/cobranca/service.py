"""Regras de cobrança: boleto, Pix e cartões. Sem commit; a rota confirma.

Invariante comum: a mesma liquidação nunca baixa o título duas vezes — o retorno é identificado pelo hash do
arquivo, o boleto só liquida uma vez e o Pix é único pelo endToEndId.
"""
import hashlib
import json
import secrets
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, dividir, q
from app.modules.cadastros.models import Parceiro
from app.modules.cobranca import boleto as calc
from app.modules.cobranca import cnab400, pix
from app.modules.cobranca.models import (
    ATIVA, BAIXA_SOLICITADA, BAIXADO, BOLETO_ATIVO, CANCELADO, CONCLUIDA, EM_REMESSA, EMITIDO, LIQUIDADO,
    REGISTRADO, REJEITADO, REMOVIDA, Adquirente, Boleto, CobrancaPix, ConvenioCobranca, RemessaCobranca,
    RetornoCobranca, VendaCartao,
)
from app.modules.core.models import Filial
from app.modules.financeiro import service as financeiro
from app.modules.financeiro.models import PENDENTES, RECEBER, Baixa, Titulo
from app.modules.financeiro.schemas import BaixaIn, MovimentoIn, TituloIn


def _titulo_cobravel(titulo: Titulo) -> None:
    if titulo.tipo != RECEBER or titulo.adiantamento:
        raise RegraNegocio("Cobrança bancária é para títulos a receber")
    if titulo.status not in PENDENTES:
        raise RegraNegocio(f"Título {titulo.status.lower()} não pode ser cobrado")


def convenio(db: Session, convenio_id: int, coligada_id: int) -> ConvenioCobranca:
    c = db.get(ConvenioCobranca, convenio_id)
    if c is None or c.coligada_id != coligada_id:
        raise RegraNegocio("Convênio de cobrança não encontrado nesta coligada")
    if not c.ativo:
        raise RegraNegocio("Convênio de cobrança inativo")
    return c


# ---- Boleto (ERP-0106) ------------------------------------------------------------------------

def emitir_boleto(db: Session, conv: ConvenioCobranca, titulo: Titulo, usuario_id: int | None,
                  com_pix: bool = False) -> Boleto:
    _titulo_cobravel(titulo)
    ativo = db.scalar(select(Boleto.id).where(Boleto.titulo_id == titulo.id, Boleto.estado.in_(BOLETO_ATIVO)))
    if ativo:
        raise RegraNegocio(f"Título já tem o boleto {ativo} em cobrança; peça a baixa antes de emitir outro")
    if titulo.vencimento < date.today():
        raise RegraNegocio("Título vencido: prorrogue o vencimento antes de emitir o boleto")
    conv.nosso_numero_atual += 1
    livre, nosso_numero = calc.campo_livre(conv.codigo_banco, convenio=conv.convenio_banco, agencia=conv.agencia,
                                           conta=conv.conta, carteira=conv.carteira,
                                           sequencial=conv.nosso_numero_atual)
    barras = calc.codigo_barras(conv.codigo_banco, titulo.saldo, titulo.vencimento, livre)
    b = Boleto(convenio_id=conv.id, titulo_id=titulo.id, nosso_numero=nosso_numero, codigo_barras=barras,
               linha_digitavel=calc.linha_digitavel(barras), valor=titulo.saldo, vencimento=titulo.vencimento,
               estado=EMITIDO, usuario_id=usuario_id)
    if com_pix:
        b.pix_copia_cola = pix.br_code(conv.chave_pix or "", titulo.saldo, conv.nome_recebedor or conv.descricao,
                                       conv.cidade_recebedor or "BRASIL", f"BOL{nosso_numero}"[:25])
    titulo.numero_bancario = nosso_numero
    db.add(b)
    db.flush()
    return b


def pedir_baixa(b: Boleto) -> Boleto:
    """Baixa no banco (o título deixa de ser cobrado lá). Registrado: vai na próxima remessa; não enviado: cancela."""
    if b.estado == EMITIDO:
        b.estado = CANCELADO
    elif b.estado == REGISTRADO:
        b.estado = BAIXA_SOLICITADA
    else:
        raise RegraNegocio(f"Boleto {b.estado.lower()} não admite pedido de baixa")
    return b


def _cedente(db: Session, c: ConvenioCobranca) -> cnab400.Cedente:
    filial = db.get(Filial, c.filial_id)
    return cnab400.Cedente(codigo_empresa=c.convenio_banco or "0", nome=filial.razao_social, banco=c.codigo_banco,
                           nome_banco=c.nome_banco, carteira=c.carteira, agencia=c.agencia, conta=c.conta,
                           conta_dv=c.conta_dv or "0", cnpj=filial.cnpj)


def gerar_remessa(db: Session, c: ConvenioCobranca, usuario_id: int | None) -> RemessaCobranca:
    if c.layout != "CNAB400":
        raise RegraNegocio(f"Remessa de cobrança em {c.layout} ainda não disponível (use CNAB400)")
    registrar = db.scalars(select(Boleto).where(Boleto.convenio_id == c.id, Boleto.estado == EMITIDO)
                           .order_by(Boleto.id)).all()
    baixar = db.scalars(select(Boleto).where(Boleto.convenio_id == c.id, Boleto.estado == BAIXA_SOLICITADA,
                                             Boleto.remessa_baixa_id.is_(None)).order_by(Boleto.id)).all()
    if not registrar and not baixar:
        raise RegraNegocio("Nenhum boleto a registrar ou baixar neste convênio")
    itens = []
    for b, ocorrencia in [*((b, cnab400.REGISTRAR) for b in registrar), *((b, cnab400.PEDIR_BAIXA) for b in baixar)]:
        t = db.get(Titulo, b.titulo_id)
        p: Parceiro = t.parceiro
        itens.append(cnab400.TituloCobranca(
            ocorrencia=ocorrencia, nosso_numero=b.nosso_numero, documento=f"{t.prefixo}{t.numero}/{t.parcela}",
            controle=f"B{b.id}", vencimento=b.vencimento, valor=b.valor, emissao=t.emissao,
            juros_dia=q(b.valor * (c.juros_mes or ZERO) / 100 / 30), multa_percentual=c.multa_percentual or ZERO,
            pagador_documento=p.cpf_cnpj or "", pagador_nome=p.nome,
            pagador_endereco=f"{p.logradouro or ''} {p.numero or ''}".strip(), pagador_cep=p.cep or "",
            dias_protesto=c.dias_protesto or 0))
    c.sequencial_remessa += 1
    conteudo = cnab400.gerar(_cedente(db, c), itens, c.sequencial_remessa)
    rem = RemessaCobranca(convenio_id=c.id, sequencial=c.sequencial_remessa,
                          nome_arquivo=f"CB{date.today():%d%m}{c.sequencial_remessa:02d}.REM"[:60], conteudo=conteudo,
                          quantidade=len(itens), valor_total=q(sum((b.valor for b in registrar), ZERO)),
                          usuario_id=usuario_id)
    db.add(rem)
    db.flush()
    for b in registrar:
        b.estado, b.remessa_id = EM_REMESSA, rem.id
    for b in baixar:
        b.remessa_baixa_id = rem.id
    return rem


def _boleto_do_retorno(db: Session, c: ConvenioCobranca, item: dict) -> Boleto | None:
    controle = item.get("controle") or ""
    if controle.startswith("B") and controle[1:].isdigit():
        b = db.get(Boleto, int(controle[1:]))
        if b and b.convenio_id == c.id:
            return b
    candidatos = db.scalars(select(Boleto).where(Boleto.convenio_id == c.id)).all()
    return next((b for b in candidatos if b.nosso_numero[-11:] == item["nosso_numero"][-11:]), None)


def _tarifa(db: Session, c: ConvenioCobranca, valor: Decimal, data: date, historico: str, usuario_id: int | None):
    if valor and valor > 0:
        mov = financeiro.lancar_movimento(db, MovimentoIn(
            conta_bancaria_id=c.conta_bancaria_id, data=data, tipo="DEBITO", valor=valor,
            historico=historico[:200]), c.coligada_id, c.filial_id, usuario_id)
        mov.origem = "TARIFA"


def importar_retorno(db: Session, c: ConvenioCobranca, nome_arquivo: str, conteudo: str,
                     usuario_id: int | None) -> RetornoCobranca:
    """Processa o retorno: entrada confirmada, rejeição, liquidação (baixa o título) e baixa no banco.

    Liquidação já processada não baixa de novo (o mesmo arquivo, nem outro arquivo com o mesmo boleto).
    """
    resumo = hashlib.sha256(conteudo.encode("utf-8")).hexdigest()
    if db.scalar(select(RetornoCobranca.id).where(RetornoCobranca.hash_conteudo == resumo)):
        raise RegraNegocio("Este arquivo de retorno já foi processado")
    itens = cnab400.ler_retorno(conteudo)
    ret = RetornoCobranca(convenio_id=c.id, nome_arquivo=nome_arquivo[:120], hash_conteudo=resumo,
                          conteudo=conteudo, registros=len(itens), usuario_id=usuario_id)
    db.add(ret)
    db.flush()
    detalhes = []
    for item in itens:
        b = _boleto_do_retorno(db, c, item)
        linha = {"nosso_numero": item["nosso_numero"], "ocorrencia": item["ocorrencia"],
                 "descricao": item["descricao"], "resultado": ""}
        if b is None:
            ret.nao_localizados += 1
            linha["resultado"] = "Boleto não localizado no ERP"
            detalhes.append(linha)
            continue
        linha["boleto_id"] = b.id
        b.ocorrencia = f"{item['ocorrencia']} {item['descricao']}"[:120]
        data_ocorrencia = item["data_ocorrencia"] or date.today()
        if item["ocorrencia"] == "02":
            if b.estado == EM_REMESSA:
                b.estado, b.data_registro = REGISTRADO, data_ocorrencia
            linha["resultado"] = "Registrado"
        elif item["ocorrencia"] == "03":
            b.estado = REJEITADO
            ret.rejeitados += 1
            linha["resultado"] = f"Rejeitado: motivos {item['motivos'] or 'não informados'}"
        elif item["ocorrencia"] in cnab400.LIQUIDACOES:
            linha["resultado"] = _liquidar_boleto(db, c, b, item, usuario_id)
            if b.estado == LIQUIDADO and linha["resultado"].startswith("Liquidado"):
                ret.liquidados += 1
                ret.valor_liquidado = q(ret.valor_liquidado + (item["valor_pago"] or ZERO))
        elif item["ocorrencia"] in cnab400.BAIXAS:
            if b.estado != LIQUIDADO:
                b.estado = BAIXADO
            linha["resultado"] = "Baixado no banco sem pagamento"
        else:
            linha["resultado"] = "Ocorrência registrada"
        if item["ocorrencia"] == "28" or (item["tarifa"] and item["ocorrencia"] not in cnab400.LIQUIDACOES):
            _tarifa(db, c, item["tarifa"], item["data_credito"] or data_ocorrencia,
                    f"Tarifa de cobrança — boleto {b.nosso_numero}", usuario_id)
        detalhes.append(linha)
    ret.detalhes = json.dumps(detalhes, default=str, ensure_ascii=False)
    db.flush()
    return ret


def _liquidar_boleto(db: Session, c: ConvenioCobranca, b: Boleto, item: dict, usuario_id: int | None) -> str:
    if b.estado == LIQUIDADO:
        return "Já liquidado anteriormente: ignorado"
    titulo = db.get(Titulo, b.titulo_id)
    pago = item["valor_pago"] or ZERO
    if pago <= 0:
        return "Liquidação sem valor pago: ignorada"
    data_credito = min(item["data_credito"] or date.today(), date.today())
    juros = item["juros"] or ZERO
    principal = q(min(pago - juros, titulo.saldo)) if titulo.status in PENDENTES else ZERO
    if principal <= 0:
        b.estado, b.valor_pago, b.data_liquidacao = LIQUIDADO, pago, data_credito
        return f"Título {titulo.status.lower()} no ERP: crédito de {pago} sem baixa — verificar devolução"
    excedente = q(pago - juros - principal)
    baixa = financeiro.baixar(db, titulo, BaixaIn(
        conta_bancaria_id=c.conta_bancaria_id, data=data_credito, forma_pagamento="BOLETO",
        numero_documento=b.nosso_numero[-30:], valor=principal, juros=q(juros + max(excedente, ZERO)),
        historico=f"Liquidação do boleto {b.nosso_numero}"), usuario_id)
    b.estado, b.baixa_id = LIQUIDADO, baixa.id
    b.valor_pago, b.juros_pagos, b.tarifa, b.data_liquidacao = pago, juros, item["tarifa"], data_credito
    _tarifa(db, c, item["tarifa"], data_credito, f"Tarifa de liquidação — boleto {b.nosso_numero}", usuario_id)
    return f"Liquidado: {pago} em {data_credito:%d/%m/%Y}"


def ler_boleto_para_pagamento(texto: str) -> dict:
    """Leitura da linha digitável de um boleto recebido de fornecedor (contas a pagar)."""
    lido = calc.ler_linha_digitavel(texto)
    return {"banco": lido.banco, "valor": lido.valor, "vencimento": lido.vencimento,
            "codigo_barras": lido.codigo_barras, "linha_digitavel": calc.linha_digitavel(lido.codigo_barras)}


# ---- Pix cobrança (ERP-0107) ---------------------------------------------------------------------

def criar_cobranca_pix(db: Session, conv: ConvenioCobranca, titulo: Titulo, valor: Decimal | None,
                       validade_horas: int, usuario_id: int | None) -> CobrancaPix:
    _titulo_cobravel(titulo)
    if not conv.chave_pix:
        raise RegraNegocio("Convênio sem chave Pix")
    valor = q(valor if valor is not None else titulo.saldo)
    if valor <= 0 or valor > titulo.saldo:
        raise RegraNegocio(f"Valor do Pix deve estar entre 0 e o saldo do título ({titulo.saldo})")
    ativa = db.scalar(select(CobrancaPix.id).where(CobrancaPix.titulo_id == titulo.id, CobrancaPix.estado == ATIVA,
                                                   CobrancaPix.expira_em > datetime.now()))
    if ativa:
        raise RegraNegocio(f"Título já tem a cobrança Pix {ativa} ativa")
    txid = f"ERP{titulo.id:08d}{secrets.token_hex(7).upper()}"[:25]
    cob = CobrancaPix(convenio_id=conv.id, titulo_id=titulo.id, txid=txid, valor=valor,
                      copia_cola=pix.br_code(conv.chave_pix, valor, conv.nome_recebedor or conv.descricao,
                                             conv.cidade_recebedor or "BRASIL", txid,
                                             f"{titulo.prefixo}{titulo.numero}/{titulo.parcela}"),
                      expira_em=datetime.now() + timedelta(hours=validade_horas), usuario_id=usuario_id)
    db.add(cob)
    db.flush()
    from app.modules.bancario import integracao
    integracao.registrar_cob_no_psp(db, cob)  # com credencial de API do PSP: cobrança dinâmica (API Pix do Bacen)
    return cob


def receber_pix(db: Session, cob: CobrancaPix, e2e_id: str, valor: Decimal, pago_em: datetime,
                usuario_id: int | None) -> tuple[CobrancaPix, bool]:
    """Confirma o recebimento (webhook do PSP ou evidência). Devolve (cobrança, se é novidade).

    O mesmo endToEndId nunca baixa duas vezes; valor acima do saldo baixa o saldo e registra o excedente.
    """
    existente = db.scalar(select(CobrancaPix).where(CobrancaPix.e2e_id == e2e_id))
    if existente:
        if existente.id != cob.id:
            raise RegraNegocio("endToEndId já usado por outra cobrança")
        return existente, False
    if cob.estado == CONCLUIDA:
        raise RegraNegocio("Cobrança Pix já concluída com outro pagamento")
    if cob.estado == REMOVIDA:
        raise RegraNegocio("Cobrança Pix removida: recebimento deve ser tratado como crédito não identificado")
    if valor <= 0:
        raise RegraNegocio("Valor do Pix inválido")
    titulo = db.get(Titulo, cob.titulo_id)
    conv = db.get(ConvenioCobranca, cob.convenio_id)
    cob.e2e_id, cob.valor_recebido, cob.pago_em, cob.estado = e2e_id, q(valor), pago_em, CONCLUIDA
    if titulo.status not in PENDENTES:
        cob.observacao = f"Título {titulo.status.lower()}: valor {valor} recebido sem baixa — devolver ou alocar"
        db.flush()
        return cob, True
    principal = min(q(valor), titulo.saldo)
    data = min(pago_em.date(), date.today())
    baixa = financeiro.baixar(db, titulo, BaixaIn(
        conta_bancaria_id=conv.conta_bancaria_id, data=data, forma_pagamento="PIX", numero_documento=e2e_id[-30:],
        valor=principal, historico=f"Pix {e2e_id}"), usuario_id)
    cob.baixa_id = baixa.id
    if valor > principal:
        cob.observacao = f"Excedente de {q(valor - principal)} recebido — devolver ou alocar"
    db.flush()
    return cob, True


def remover_pix(cob: CobrancaPix) -> CobrancaPix:
    if cob.estado != ATIVA:
        raise RegraNegocio(f"Cobrança {cob.estado.lower()} não pode ser removida")
    cob.estado = REMOVIDA
    return cob


# ---- Cartões (ERP-0108) --------------------------------------------------------------------------

def registrar_venda_cartao(db: Session, adq: Adquirente, titulo: Titulo, *, modalidade: str, bandeira: str,
                           parcelas: int, nsu: str, autorizacao: str, data_venda: date, valor: Decimal | None,
                           usuario_id: int | None) -> VendaCartao:
    """O cliente pagou no cartão: o título dele baixa e nascem os recebíveis contra a adquirente."""
    _titulo_cobravel(titulo)
    if modalidade == "DEBITO" and parcelas != 1:
        raise RegraNegocio("Débito é sempre em uma parcela")
    if db.scalar(select(VendaCartao.id).where(VendaCartao.adquirente_id == adq.id, VendaCartao.nsu == nsu)):
        raise RegraNegocio(f"NSU {nsu} já registrado nesta adquirente")
    bruto = q(valor if valor is not None else titulo.saldo)
    taxa = adq.taxa_debito if modalidade == "DEBITO" else adq.taxa_credito if parcelas == 1 else adq.taxa_parcelado
    venda = VendaCartao(adquirente_id=adq.id, titulo_id=titulo.id, filial_id=titulo.filial_id,
                        data_venda=data_venda, bandeira=bandeira, modalidade=modalidade, parcelas=parcelas, nsu=nsu,
                        autorizacao=autorizacao, valor_bruto=bruto, taxa_percentual=taxa,
                        valor_taxa=q(bruto * taxa / 100), valor_liquido=q(bruto - q(bruto * taxa / 100)),
                        usuario_id=usuario_id)
    db.add(venda)
    db.flush()
    baixa = financeiro.baixar_por_substituicao(
        db, titulo, bruto, data_venda, "CARTAO", f"Venda no cartão {bandeira} NSU {nsu} — {adq.nome}", venda.id,
        usuario_id)
    venda.baixa_id = baixa.id
    prazo = adq.prazo_debito if modalidade == "DEBITO" else adq.prazo_credito
    for n, (parcela, taxa_parcela) in enumerate(zip(dividir(bruto, parcelas), dividir(venda.valor_taxa, parcelas)),
                                                start=1):
        t = financeiro.criar_titulo(db, titulo.filial_id, TituloIn(
            tipo=RECEBER, prefixo="CRT", numero=f"{adq.id}-{nsu}"[:20], parcela=n, parceiro_id=adq.parceiro_id,
            conta_prevista_id=adq.conta_bancaria_id, emissao=data_venda,
            vencimento=data_venda + timedelta(days=prazo * n if modalidade == "CREDITO" else prazo),
            valor=parcela, desconto_antecipacao=ZERO, juros_mes=0, multa_percentual=0,
            historico=f"Recebível {bandeira} {n}/{parcelas} NSU {nsu} — taxa {taxa_parcela}"[:200]),
            origem="CARTAO")
        t.origem_id = venda.id
    db.flush()
    return venda


def recebiveis(db: Session, venda: VendaCartao) -> list[Titulo]:
    return list(db.scalars(select(Titulo).where(Titulo.origem == "CARTAO", Titulo.origem_id == venda.id)
                           .order_by(Titulo.parcela)))


def agenda_recebiveis(db: Session, coligada_id: int, filiais: list[int], de: date, ate: date) -> list[dict]:
    vendas = {v.id: v for v in db.scalars(select(VendaCartao).where(VendaCartao.filial_id.in_(filiais)))}
    titulos = db.scalars(select(Titulo).where(Titulo.origem == "CARTAO", Titulo.status.in_(PENDENTES),
                                              Titulo.vencimento.between(de, ate), Titulo.filial_id.in_(filiais))
                         .order_by(Titulo.vencimento)).all()
    agenda: dict[tuple, dict] = {}
    for t in titulos:
        v = vendas.get(t.origem_id)
        if v is None:
            continue
        chave = (t.vencimento, v.adquirente_id)
        taxa = q(t.valor * v.taxa_percentual / 100)
        d = agenda.setdefault(chave, {"data": t.vencimento, "adquirente_id": v.adquirente_id, "bruto": ZERO,
                                      "taxa": ZERO, "liquido": ZERO, "recebiveis": 0})
        d["bruto"] += t.saldo
        d["taxa"] += taxa
        d["liquido"] += t.saldo - taxa
        d["recebiveis"] += 1
    return list(agenda.values())


def liquidar_recebiveis(db: Session, adq: Adquirente, data_vencimento: date, data_credito: date,
                        valor_creditado: Decimal, usuario_id: int | None) -> dict:
    """Baixa os recebíveis do dia contra o crédito da adquirente no extrato; a taxa entra como desconto."""
    titulos = db.scalars(select(Titulo).where(Titulo.origem == "CARTAO", Titulo.parceiro_id == adq.parceiro_id,
                                              Titulo.status.in_(PENDENTES), Titulo.vencimento == data_vencimento)
                         .order_by(Titulo.id)).all()
    if not titulos:
        raise RegraNegocio("Nenhum recebível pendente nesta data para a adquirente")
    vendas = {v.id: v for v in db.scalars(select(VendaCartao).where(
        VendaCartao.id.in_({t.origem_id for t in titulos})))}
    esperado = q(sum((t.saldo - q(t.saldo * vendas[t.origem_id].taxa_percentual / 100) for t in titulos), ZERO))
    diferenca = q(valor_creditado - esperado)
    if abs(diferenca) > Decimal("0.05") * len(titulos):
        raise RegraNegocio(f"Crédito de {valor_creditado} não confere com o esperado ({esperado}): diferença de "
                           f"{diferenca}. Confira o extrato da adquirente (chargeback, cancelamento, ajuste)")
    total = ZERO
    for t in titulos:
        v = vendas[t.origem_id]
        taxa = q(t.saldo * v.taxa_percentual / 100)
        b = financeiro.baixar(db, t, BaixaIn(
            conta_bancaria_id=adq.conta_bancaria_id, data=data_credito, forma_pagamento="CARTAO",
            numero_documento=v.nsu, valor=t.saldo, desconto=taxa,
            historico=f"Repasse {adq.nome} NSU {v.nsu} parcela {t.parcela}"), usuario_id)
        total += b.valor_movimento
        if all(r.status not in PENDENTES for r in recebiveis(db, v)):
            v.estado = "LIQUIDADA"
    return {"recebiveis": len(titulos), "esperado": esperado, "creditado": valor_creditado, "diferenca": diferenca,
            "baixado": q(total)}


def cancelar_venda_cartao(db: Session, venda: VendaCartao, motivo: str, data: date) -> VendaCartao:
    if venda.estado != "ATIVA":
        raise RegraNegocio(f"Venda {venda.estado.lower()} não pode ser cancelada")
    recs = recebiveis(db, venda)
    if any(t.valor_baixado > 0 for t in recs):
        raise RegraNegocio("Há recebíveis já repassados: trate como chargeback com a adquirente")
    financeiro.cancelar_titulos_da_origem(db, "CARTAO", venda.id)
    financeiro.estornar_baixa_sem_caixa(db, db.get(Baixa, venda.baixa_id), data, motivo)
    venda.estado, venda.motivo_cancelamento = "CANCELADA", motivo[:255]
    db.flush()
    return venda


def monitor(db: Session, coligada_id: int) -> dict:
    convs = [c.id for c in db.scalars(select(ConvenioCobranca).where(ConvenioCobranca.coligada_id == coligada_id))]
    por_estado = dict(db.execute(select(Boleto.estado, func.count()).where(Boleto.convenio_id.in_(convs))
                                 .group_by(Boleto.estado)).all()) if convs else {}
    pix_estado = dict(db.execute(select(CobrancaPix.estado, func.count()).where(CobrancaPix.convenio_id.in_(convs))
                                 .group_by(CobrancaPix.estado)).all()) if convs else {}
    return {"boletos": por_estado, "pix": pix_estado,
            "a_remeter": por_estado.get(EMITIDO, 0) + por_estado.get(BAIXA_SOLICITADA, 0),
            "aguardando_registro": por_estado.get(EM_REMESSA, 0), "rejeitados": por_estado.get(REJEITADO, 0)}
