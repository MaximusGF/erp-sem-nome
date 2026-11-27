"""Pagamento do checkout do portal (ERP-0296): Pix, boleto e cartão. Sem commit; a rota confirma.

Como o dinheiro entra antes da NF, o pedido pago no checkout gera um **título de adiantamento do cliente**
(prefixo `PTL`, origem `PORTAL`, `origem_id` = pedido do portal). Esse título é o que se cobra:

- **Pix:** `cobranca.criar_cobranca_pix` (com credencial de API no convênio, a cobrança dinâmica vai ao PSP pelo
  padrão do Bacen). O webhook do PSP (`/api/cobranca/pix/webhook`) baixa o título pelo `receber_pix`.
- **Boleto à vista:** `cobranca.emitir_boleto`; a liquidação vem pelo retorno da cobrança.
- **Cartão:** cobrança no gateway (`gateway.py`) com o token do cartão; aprovado, o título é baixado na conta do
  gateway. O webhook do gateway confirma o pagamento uma única vez.

Quando o pedido é faturado, o adiantamento pago compensa os títulos da NF (`financeiro.compensar_adiantamento`),
pela rotina `portal_pagamentos` ou pela ação da retaguarda. Boleto a prazo segue como antes: o título sai da NF.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.bancario import canais
from app.modules.financeiro import service as financeiro
from app.modules.financeiro.models import PENDENTES, RECEBER, ContaBancaria, Titulo
from app.modules.financeiro.schemas import BaixaIn, TituloIn
from app.modules.portal_cliente import gateway as gw
from app.modules.portal_cliente.models import GatewayPagamento, PagamentoPortal, PedidoPortal

ORIGEM = "PORTAL"
DIAS_BOLETO = 3  # vencimento do boleto à vista emitido no checkout


# ---- gateway de cartão (configuração da retaguarda) ---------------------------------------------

def gateway_ativo(db: Session, coligada_id: int) -> GatewayPagamento | None:
    return db.scalar(select(GatewayPagamento).where(GatewayPagamento.coligada_id == coligada_id,
                                                    GatewayPagamento.ativo.is_(True)))


def salvar_gateway(db: Session, coligada_id: int, dados: dict) -> GatewayPagamento:
    if dados["provedor"] not in gw.PROVEDORES:
        raise RegraNegocio(f"Provedor inválido: use {', '.join(gw.PROVEDORES)}")
    conta = db.get(ContaBancaria, dados["conta_bancaria_id"])
    if conta is None or conta.coligada_id != coligada_id:
        raise RegraNegocio("Conta de liquidação do gateway não encontrada nesta coligada")
    g = db.scalar(select(GatewayPagamento).where(GatewayPagamento.coligada_id == coligada_id))
    if g is None:
        g = GatewayPagamento(coligada_id=coligada_id)
        db.add(g)
    destino_anterior = (g.provedor, g.base_url) if g.id is not None else None
    for k in ("provedor", "ambiente", "chave_publica", "conta_bancaria_id", "parcelas_maximas", "ativo"):
        setattr(g, k, dados[k])
    g.base_url = (dados.get("base_url") or gw.URL_PADRAO[g.provedor]).rstrip("/")
    if not g.base_url.startswith("https://") and g.ambiente == "PRODUCAO":
        raise RegraNegocio("Em produção a URL do gateway precisa ser HTTPS")
    from app.modules.seguranca.destinos import exigir_url_permitida
    exigir_url_permitida(g.base_url, "URL do gateway")
    # claude-2 — pentest CL05: trocar provedor/URL com o token em branco mandava o token guardado ao endereço novo
    mudou = destino_anterior is not None and destino_anterior != (g.provedor, g.base_url)
    segredos = {} if mudou else canais.decifrar_json(g.segredos)
    for s in ("access_token", "segredo_webhook"):
        if dados.get(s):  # vazio mantém o segredo já guardado
            segredos[s] = dados[s]
    if not segredos.get("access_token"):
        raise RegraNegocio("Informe o access token (chave de API) do gateway")
    g.segredos = canais.cifrar_json(segredos)
    db.flush()
    return g


def gateway_out(g: GatewayPagamento | None) -> dict | None:
    if g is None:
        return None
    s = canais.decifrar_json(g.segredos)
    return {"id": g.id, "provedor": g.provedor, "ambiente": g.ambiente, "base_url": g.base_url,
            "chave_publica": g.chave_publica, "conta_bancaria_id": g.conta_bancaria_id,
            "parcelas_maximas": g.parcelas_maximas, "ativo": g.ativo,
            "webhook": f"/api/portal-cliente/pagamentos/webhook/{g.id}",
            "segredos_cadastrados": sorted(k for k in ("access_token", "segredo_webhook") if s.get(k))}


def _provedor(g: GatewayPagamento) -> gw.ProvedorCartao:
    return gw.provedor(g.provedor, g.base_url, canais.decifrar_json(g.segredos).get("access_token"), g.id)


# ---- meios disponíveis no checkout -------------------------------------------------------------

def convenio_portal(db: Session, coligada_id: int):
    """Convênio de cobrança do portal (configuração) ou o primeiro ativo da coligada; None se não houver."""
    from app.modules.cobranca.models import ConvenioCobranca
    from app.modules.portal_cliente import service
    cfg = service.config(db, coligada_id)
    st = select(ConvenioCobranca).where(ConvenioCobranca.coligada_id == coligada_id, ConvenioCobranca.ativo.is_(True))
    if cfg.convenio_id:
        st = st.where(ConvenioCobranca.id == cfg.convenio_id)
    return db.scalar(st.order_by(ConvenioCobranca.id).limit(1))


def meios(db: Session, coligada_id: int) -> dict:
    """O que o checkout oferece. Sem gateway, o cartão some e o pedido segue com Pix ou boleto."""
    conv = convenio_portal(db, coligada_id)
    g = gateway_ativo(db, coligada_id)
    return {"pix": True, "pix_imediato": bool(conv and conv.chave_pix), "boleto": True,
            "boleto_imediato": conv is not None, "cartao": g is not None,
            "cartao_provedor": g.provedor if g else None, "chave_publica": g.chave_publica if g else None,
            "parcelas_maximas": g.parcelas_maximas if g else 1}


def _a_vista(condicao) -> bool:
    return (condicao.dias or "").strip() in ("", "0")


# ---- início do pagamento no checkout ---------------------------------------------------------------

def _titulo_adiantamento(db: Session, pedido: PedidoPortal, mov, conta_id: int, dias: int) -> Titulo:
    from app.modules.modulos_empresa import service as modulos  # claude-2 — pagamento online precisa do financeiro
    modulos.exigir(db, mov.filial_id, "FINANCEIRO", "receber pagamento pelo portal")  # claude-2
    t = financeiro.criar_titulo(db, mov.filial_id, TituloIn(
        tipo=RECEBER, prefixo="PTL", numero=str(mov.numero or mov.id)[:20], parcela=1, parceiro_id=mov.parceiro_id,
        conta_prevista_id=conta_id, emissao=date.today(), vencimento=date.today() + timedelta(days=dias),
        valor=pedido.valor_final, juros_mes=0, multa_percentual=0, adiantamento=True,
        historico=f"Pagamento do pedido {mov.numero} do portal ({pedido.forma_pagamento})"[:200]), origem=ORIGEM)
    t.origem_id = pedido.id
    db.flush()
    return t


def iniciar(db: Session, ctx, pedido: PedidoPortal, mov, condicao, *, token: str | None, bandeira: str | None,
            ip: str | None) -> PagamentoPortal | None:
    """Cobra o pedido no checkout. Devolve None quando o pagamento sai do título da NF (boleto a prazo, sem convênio)."""
    from app.modules.cobranca import service as cobranca
    forma = pedido.forma_pagamento
    if forma == "CARTAO":
        g = gateway_ativo(db, ctx.coligada.id)
        if g is None:
            raise RegraNegocio("Pagamento com cartão indisponível nesta loja: escolha Pix ou boleto")
        if pedido.parcelas > g.parcelas_maximas:
            raise RegraNegocio(f"Parcelamento máximo no cartão: {g.parcelas_maximas}x")
        titulo = _titulo_adiantamento(db, pedido, mov, g.conta_bancaria_id, 0)
        pag = PagamentoPortal(pedido_id=pedido.id, coligada_id=ctx.coligada.id, forma=forma, titulo_id=titulo.id,
                              valor=pedido.valor_final, gateway_id=g.id, parcelas=pedido.parcelas)
        db.add(pag)
        db.flush()
        r = _provedor(g).cobrar(gw.CobrancaCartao(
            referencia=f"PTL-{pedido.id}", valor=pedido.valor_final, token=token or "", parcelas=pedido.parcelas,
            descricao=f"Pedido {mov.numero} — portal do cliente", bandeira=bandeira, pagador_nome=ctx.parceiro.nome,
            pagador_documento=ctx.parceiro.cpf_cnpj or "", pagador_email=ctx.conta.email, ip=ip))
        if r.status in ("RECUSADO", "CANCELADO"):
            raise RegraNegocio(f"Pagamento recusado pela operadora ({r.mensagem or r.status_externo}): "
                               "confira os dados do cartão ou escolha Pix ou boleto")
        _aplicar_resultado(db, pag, r)
        return pag
    conv = convenio_portal(db, ctx.coligada.id)
    if forma == "PIX" and conv is not None and conv.chave_pix:
        titulo = _titulo_adiantamento(db, pedido, mov, conv.conta_bancaria_id, 1)
        cob = cobranca.criar_cobranca_pix(db, conv, titulo, None, 24, None, aceita_adiantamento=True)
        pag = PagamentoPortal(pedido_id=pedido.id, coligada_id=ctx.coligada.id, forma=forma, titulo_id=titulo.id,
                              valor=pedido.valor_final, cobranca_pix_id=cob.id)
    elif forma == "BOLETO" and conv is not None and _a_vista(condicao):
        titulo = _titulo_adiantamento(db, pedido, mov, conv.conta_bancaria_id, DIAS_BOLETO)
        b = cobranca.emitir_boleto(db, conv, titulo, None, com_pix=bool(conv.chave_pix), aceita_adiantamento=True)
        pag = PagamentoPortal(pedido_id=pedido.id, coligada_id=ctx.coligada.id, forma=forma, titulo_id=titulo.id,
                              valor=pedido.valor_final, boleto_id=b.id)
    else:
        return None
    db.add(pag)
    db.flush()
    return pag


# ---- confirmação -----------------------------------------------------------------------------

def _pedido(db: Session, pag: PagamentoPortal) -> PedidoPortal:
    return db.get(PedidoPortal, pag.pedido_id)


def _confirmar(db: Session, pag: PagamentoPortal) -> None:
    pag.status, pag.confirmado_em = "CONFIRMADO", datetime.now()
    _pedido(db, pag).status_pagamento = "PAGO"
    db.flush()
    compensar(db, pag)


def _aplicar_resultado(db: Session, pag: PagamentoPortal, r: gw.ResultadoCartao) -> None:
    """Resultado do gateway no pagamento. Confirmação baixa o título uma vez só (o estado é o guarda)."""
    pag.id_externo = pag.id_externo or r.id_externo[:60]
    pag.status_externo = r.status_externo[:40]
    pag.mensagem = r.mensagem[:300] if r.mensagem else None
    pag.autorizacao = str(r.autorizacao)[:40] if r.autorizacao else pag.autorizacao
    pag.ultimos_digitos = str(r.ultimos_digitos)[-4:] if r.ultimos_digitos else pag.ultimos_digitos
    pag.bandeira = str(r.bandeira)[:20] if r.bandeira else pag.bandeira
    if pag.status != "PENDENTE":
        if r.status == "ESTORNADO" and pag.status == "CONFIRMADO":
            pag.status = "ESTORNADO"
            pag.mensagem = "Estornado no gateway: trate o estorno do adiantamento na retaguarda"
            _pedido(db, pag).status_pagamento = "ESTORNADO"
        db.flush()
        return
    if r.status == "CONFIRMADO":
        if r.valor is not None and q(r.valor) != q(pag.valor):
            pag.mensagem = f"Valor confirmado ({r.valor}) diferente do pedido ({pag.valor}): conferir"[:300]
            db.flush()
            return
        titulo = db.get(Titulo, pag.titulo_id)
        g = db.get(GatewayPagamento, pag.gateway_id)
        if titulo.status in PENDENTES:
            baixa = financeiro.baixar(db, titulo, BaixaIn(
                conta_bancaria_id=g.conta_bancaria_id, data=date.today(), forma_pagamento="CARTAO",
                numero_documento=pag.id_externo[-30:], valor=titulo.saldo,
                historico=f"Cartão {g.provedor} {pag.id_externo} — pedido do portal"[:200]), None)
            pag.baixa_id = baixa.id
        _confirmar(db, pag)
    elif r.status in ("RECUSADO", "CANCELADO"):
        pag.status = r.status
        _pedido(db, pag).status_pagamento = r.status
        financeiro.cancelar_titulos_da_origem(db, ORIGEM, pag.pedido_id)
    db.flush()


def sincronizar(db: Session, pag: PagamentoPortal) -> PagamentoPortal:
    """Pix e boleto: o título de adiantamento baixado (webhook do PSP, retorno) confirma o pagamento do pedido."""
    if pag.status != "PENDENTE":
        return pag
    if pag.forma == "CARTAO":
        _aplicar_resultado(db, pag, _provedor(db.get(GatewayPagamento, pag.gateway_id)).consultar(pag.id_externo))
        return pag
    titulo = db.get(Titulo, pag.titulo_id)
    if titulo.status == "BAIXADO":
        _confirmar(db, pag)
    return pag


def webhook(db: Session, g: GatewayPagamento, cabecalhos: dict, consulta: dict, corpo: dict) -> dict:
    """Aviso do gateway. Valida assinatura/segredo, relê o pagamento na API e aplica uma única vez."""
    p = _provedor(g)
    id_externo = p.id_do_webhook(cabecalhos, consulta, corpo, canais.decifrar_json(g.segredos).get("segredo_webhook"))
    pag = db.scalar(select(PagamentoPortal).where(PagamentoPortal.gateway_id == g.id,
                                                  PagamentoPortal.id_externo == id_externo))
    if pag is None:
        raise RegraNegocio(f"Pagamento {id_externo} desconhecido para este gateway")
    if pag.status == "CONFIRMADO" and pag.baixa_id:
        r = p.consultar(id_externo)
        if r.status != "ESTORNADO":
            return {"pagamento_id": pag.id, "resultado": "já processado", "status": pag.status}
        _aplicar_resultado(db, pag, r)
        return {"pagamento_id": pag.id, "resultado": "estorno registrado", "status": pag.status}
    _aplicar_resultado(db, pag, p.consultar(id_externo))
    return {"pagamento_id": pag.id, "resultado": "processado", "status": pag.status}


# ---- compensação com os títulos da NF -------------------------------------------------------------

def compensar(db: Session, pag: PagamentoPortal) -> Decimal:
    """Aplica o adiantamento pago nos títulos da NF do pedido (faturado). Devolve o valor compensado agora."""
    from app.modules.movimentos import service as movimentos
    from app.modules.movimentos.models import Movimento
    if pag.status != "CONFIRMADO":
        return ZERO
    adiantamento = db.get(Titulo, pag.titulo_id)
    pedido = _pedido(db, pag)
    notas = [n.id for n in db.scalars(select(Movimento).where(Movimento.movimento_origem_id == pedido.movimento_id,
                                                              Movimento.status != "CANCELADO"))]
    if not notas:
        return ZERO
    titulos = db.scalars(select(Titulo).where(Titulo.origem == movimentos.ORIGEM, Titulo.origem_id.in_(notas),
                                              Titulo.tipo == RECEBER, Titulo.status.in_(PENDENTES))
                         .order_by(Titulo.vencimento, Titulo.id)).all()
    feito = ZERO
    for t in titulos:
        disponivel = financeiro.adiantamento_disponivel(db, adiantamento)
        valor = q(min(disponivel, t.saldo))
        if valor <= 0:
            break
        financeiro.compensar_adiantamento(db, t, adiantamento, valor, date.today())
        feito += valor
    pag.valor_compensado = q(pag.valor_compensado + feito)
    db.flush()
    return q(feito)


def cancelar(db: Session, pag: PagamentoPortal) -> None:
    """Cliente cancelou o pedido em aberto: retira a cobrança e cancela o adiantamento. Pago não cancela aqui."""
    from app.modules.cobranca import service as cobranca
    from app.modules.cobranca.models import ATIVA, BOLETO_ATIVO, Boleto, CobrancaPix
    sincronizar(db, pag)
    if pag.status == "CONFIRMADO":
        raise RegraNegocio("Pedido já pago: o cancelamento e o estorno passam pelo atendimento")
    if pag.status != "PENDENTE":
        return
    if pag.forma == "CARTAO":
        raise RegraNegocio("Pagamento no cartão em análise pela operadora: aguarde a resposta para cancelar")
    if pag.cobranca_pix_id:
        cob = db.get(CobrancaPix, pag.cobranca_pix_id)
        if cob.estado == ATIVA:
            cobranca.remover_pix(cob)
    if pag.boleto_id:
        b = db.get(Boleto, pag.boleto_id)
        if b.estado in BOLETO_ATIVO:
            cobranca.pedir_baixa(b)
    financeiro.cancelar_titulos_da_origem(db, ORIGEM, pag.pedido_id)
    pag.status = "CANCELADO"
    _pedido(db, pag).status_pagamento = "CANCELADO"
    db.flush()


def rotina(db: Session) -> dict:
    """Agendador: confirma Pix/boleto já baixados, consulta cartões pendentes e compensa os pedidos faturados."""
    r = {"confirmados": 0, "compensado": ZERO, "erros": 0}
    for pag in db.scalars(select(PagamentoPortal).where(PagamentoPortal.status.in_(("PENDENTE", "CONFIRMADO")))):
        try:
            with db.begin_nested():
                antes = pag.status
                sincronizar(db, pag)
                if antes == "PENDENTE" and pag.status == "CONFIRMADO":
                    r["confirmados"] += 1
                elif pag.status == "CONFIRMADO" and pag.valor_compensado < pag.valor:
                    r["compensado"] += compensar(db, pag)
        except RegraNegocio:
            r["erros"] += 1
    r["compensado"] = q(r["compensado"])
    return r


def do_pedido(db: Session, pedido_id: int) -> PagamentoPortal | None:
    return db.scalar(select(PagamentoPortal).where(PagamentoPortal.pedido_id == pedido_id))


def visao(db: Session, pag: PagamentoPortal | None) -> dict | None:
    from app.modules.cobranca.models import Boleto, CobrancaPix
    if pag is None:
        return None
    d = {"id": pag.id, "forma": pag.forma, "status": pag.status, "valor": pag.valor, "parcelas": pag.parcelas,
         "titulo_id": pag.titulo_id, "confirmado_em": pag.confirmado_em, "valor_compensado": pag.valor_compensado,
         "mensagem": pag.mensagem, "pix_copia_cola": None, "pix_expira_em": None, "linha_digitavel": None,
         "boleto_vencimento": None, "cartao": None}
    if pag.cobranca_pix_id:
        cob = db.get(CobrancaPix, pag.cobranca_pix_id)
        d["pix_copia_cola"], d["pix_expira_em"] = cob.copia_cola, cob.expira_em
    if pag.boleto_id:
        b = db.get(Boleto, pag.boleto_id)
        d["linha_digitavel"], d["boleto_vencimento"] = b.linha_digitavel, b.vencimento
        d["pix_copia_cola"] = d["pix_copia_cola"] or b.pix_copia_cola
    if pag.forma == "CARTAO":
        d["cartao"] = {"bandeira": pag.bandeira, "final": pag.ultimos_digitos, "autorizacao": pag.autorizacao,
                       "id_externo": pag.id_externo, "status_gateway": pag.status_externo}
    return d
