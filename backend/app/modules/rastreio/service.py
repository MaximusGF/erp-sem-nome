"""Rastreio do pedido do cliente: prazo prometido, histórico das etapas, avisos e o que o portal mostra.

Regras (claude-2 — 11/12/2026):
- o cliente vê só as próprias vendas, da empresa do portal em que entrou, e nunca custo, margem ou comissão;
- a data prometida ao cliente não muda sozinha: quando a previsão da fábrica passa dela, o vendedor é avisado e
  comunica a nova data (o cliente registra ciência ou discorda, como já era nos prazos prometidos);
- etapa nova gera aviso no portal, e-mail (com SMTP configurado) e o link de WhatsApp para a equipe mandar; o que
  aconteceu antes de o rastreio existir entra no histórico sem disparar aviso;
- a loja virtual (catálogo, carrinho e checkout) liga e desliga por empresa.
"""
import hashlib
import re
import secrets
from datetime import date, datetime, timedelta
from urllib.parse import quote

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.rastreio import etapas as et
from app.modules.rastreio.models import (AprovacaoProposta, AvisoCliente, ConfigRastreio, MarcoRastreio,
                                         PesquisaCliente, PrazoMarca, PreferenciaAgenda)

RECENTE = timedelta(days=3)  # etapa mais antiga que isso, vista pela primeira vez, entra no histórico sem aviso
PRAZOS_PADRAO = {"ARTEFACTO": 150, "PORTOBELLO": 75, "BONTEMPO": 120}  # dias corridos (regras do Collab)


# ---- configuração ---------------------------------------------------------------------------------------------------

def config(db: Session, coligada_id: int) -> ConfigRastreio:
    c = db.scalar(select(ConfigRastreio).where(ConfigRastreio.coligada_id == coligada_id))
    if c is None:
        c = ConfigRastreio(coligada_id=coligada_id)
        db.add(c)
        db.flush()
    return c


def loja_ativa(db: Session, coligada_id: int) -> bool:
    c = db.scalar(select(ConfigRastreio.loja_ativa).where(ConfigRastreio.coligada_id == coligada_id))
    return True if c is None else bool(c)


def novo_token(db: Session, coligada_id: int, usuario_id: int) -> str:
    """Token da integração de status (mostrado uma vez; guardamos só o hash)."""
    c = config(db, coligada_id)
    token = "rst_" + secrets.token_urlsafe(32)
    c.token_hash, c.token_criado_em = hashlib.sha256(token.encode()).hexdigest(), datetime.now()
    c.alterado_por_id, c.alterado_em = usuario_id, datetime.now()
    db.flush()
    return token


def coligada_do_token(db: Session, token: str | None) -> int | None:
    if not token or not token.startswith("rst_"):
        return None
    h = hashlib.sha256(token.encode()).hexdigest()
    return db.scalar(select(ConfigRastreio.coligada_id).where(ConfigRastreio.token_hash == h))


# ---- prazo prometido ------------------------------------------------------------------------------------------------

def _prazo_marca(db: Session, f) -> tuple[int, str, str] | None:
    from app.modules.formalizacao.models import Marca
    p = db.scalar(select(PrazoMarca).where(PrazoMarca.coligada_id == f.coligada_id, PrazoMarca.marca_id == f.marca_id))
    if p:
        return p.dias, p.tipo_dias, p.base
    m = db.get(Marca, f.marca_id)
    codigo = (m.codigo if m else "").upper()
    dias = next((d for k, d in PRAZOS_PADRAO.items() if k in codigo), None)
    return (dias, "CORRIDOS", "ASSINATURA") if dias else None


def prazo_prometido(db: Session, f) -> dict:
    """A data que vale para o cliente: a última comunicada, a combinada na venda ou o prazo padrão da marca."""
    ultimo = db.scalar(select(AvisoCliente).where(AvisoCliente.formalizacao_id == f.id, AvisoCliente.tipo == "PRAZO",
                                                  AvisoCliente.data_nova.is_not(None)).order_by(AvisoCliente.id.desc()).limit(1))
    if ultimo:
        return {"data": ultimo.data_nova, "origem": f"Nova data comunicada em {ultimo.criado_em:%d/%m/%Y}",
                "aviso_id": ultimo.id, "ciencia": ultimo.ciencia}
    if f.previsao_entrega:
        return {"data": f.previsao_entrega, "origem": "Data combinada na compra"}
    regra = _prazo_marca(db, f)
    if regra is None:
        return {"data": None, "origem": "A loja vai informar a data"}
    dias, tipo, base = regra
    inicio = (f.liberada_producao_em.date() if base == "LIBERACAO" and f.liberada_producao_em
              else f.assinado_em or (f.liberada_producao_em.date() if f.liberada_producao_em else None))
    if inicio is None:
        return {"data": None, "origem": f"Prazo de {dias} dias {'úteis' if tipo == 'UTEIS' else 'corridos'} a partir da assinatura"}
    if tipo == "UTEIS":
        from app.modules.logistica.service import somar_dias_uteis
        data = somar_dias_uteis(db, f.filial_id, inicio, dias)
    else:
        data = inicio + timedelta(days=dias)
    return {"data": data, "origem": f"Prazo da marca: {dias} dias {'úteis' if tipo == 'UTEIS' else 'corridos'} "
                                    f"desde {'a liberação' if base == 'LIBERACAO' else 'a assinatura'}"}


# ---- avisos ao cliente ----------------------------------------------------------------------------------------------

def _contato(db: Session, f) -> tuple[str | None, str | None, str]:
    from app.modules.cadastros.models import Parceiro
    from app.modules.portal_cliente.models import ContaPortal
    p = db.get(Parceiro, f.cliente_id)
    conta = db.scalar(select(ContaPortal).where(ContaPortal.tipo == "CLIENTE", ContaPortal.parceiro_id == f.cliente_id,
                                                ContaPortal.coligada_id == f.coligada_id, ContaPortal.status == "ATIVO")
                      .order_by(ContaPortal.id).limit(1))
    email = (conta.email if conta else None) or (p.email if p else None)
    fone = re.sub(r"\D", "", (p.telefone if p else "") or "")
    if len(fone) in (10, 11):
        fone = "55" + fone
    nome = (conta.nome if conta else None) or (p.nome if p else "cliente")
    return email, (fone if len(fone) in (12, 13) else None), nome


def avisar(db: Session, f, tipo: str, titulo: str, mensagem: str, etapa: str | None = None,
           usuario_id: int | None = None, **extra) -> AvisoCliente:
    cfg = config(db, f.coligada_id)
    email, fone, _ = _contato(db, f)
    a = AvisoCliente(coligada_id=f.coligada_id, cliente_id=f.cliente_id, formalizacao_id=f.id, tipo=tipo, etapa=etapa,
                     titulo=titulo[:150], mensagem=mensagem[:1000], criado_em=datetime.now(), criado_por_id=usuario_id,
                     email_destino=email if cfg.aviso_email else None,
                     email_situacao="PENDENTE" if cfg.aviso_email and email else "NAO_SE_APLICA",
                     whatsapp_numero=fone if cfg.aviso_whatsapp else None,
                     whatsapp_situacao="A_ENVIAR" if cfg.aviso_whatsapp and fone else "NAO_SE_APLICA", **extra)
    db.add(a)
    db.flush()
    return a


def _link_portal(fid: int) -> str:
    from app.config import settings
    return f"{settings.url_publica}/portal-cliente/meus-projetos/{fid}" if settings.url_publica else ""


def texto_aviso(db: Session, a: AvisoCliente) -> str:
    from app.modules.formalizacao.models import Formalizacao
    f = db.get(Formalizacao, a.formalizacao_id) if a.formalizacao_id else None
    _, _, nome = _contato(db, f) if f else (None, None, "cliente")
    link = _link_portal(f.id) if f else ""
    return (f"Prezado(a) {nome},\n\n{a.mensagem}\n\n" + (f"Acompanhe pelo portal do cliente: {link}\n\n" if link else
            "Acompanhe pelo portal do cliente.\n\n") + "Permanecemos à disposição.")


def link_whatsapp(db: Session, a: AvisoCliente) -> str | None:
    if not a.whatsapp_numero:
        return None
    return f"https://wa.me/{a.whatsapp_numero}?text={quote(texto_aviso(db, a))}"


def enviar_emails_pendentes(db: Session, limite: int = 100) -> dict:
    """Rotina: manda os e-mails de aviso pendentes (sem SMTP configurado, ficam no portal e no WhatsApp)."""
    from app.config import settings
    from app.modules.tesouraria.service import _email_parceiro
    feitos = {"enviados": 0, "falhas": 0, "sem_smtp": 0}
    for a in db.scalars(select(AvisoCliente).where(AvisoCliente.email_situacao == "PENDENTE").order_by(AvisoCliente.id).limit(limite)):
        if not settings.smtp_host:
            a.email_situacao = "SEM_SMTP"
            feitos["sem_smtp"] += 1
            continue
        ok = _email_parceiro(a.email_destino, a.titulo, texto_aviso(db, a))
        a.email_situacao, a.email_em = ("ENVIADO" if ok else "FALHOU"), datetime.now()
        feitos["enviados" if ok else "falhas"] += 1
    db.flush()
    return feitos


# ---- sincronização das etapas ---------------------------------------------------------------------------------------

def _recente(data: datetime | None, agora: datetime) -> bool:
    return data is None or data >= agora - RECENTE


def sincronizar(db: Session, f, resultado: dict | None = None, agora: datetime | None = None) -> dict:
    """Guarda as etapas alcançadas e avisa o cliente da mais nova; abre a pesquisa e alerta o vendedor do atraso."""
    agora = agora or datetime.now()
    r = resultado or et.calcular(db, f)
    if f.estado not in et.VISIVEIS_AO_CLIENTE:
        return r
    existentes = {(m.etapa, m.item): m for m in db.scalars(select(MarcoRastreio).where(MarcoRastreio.formalizacao_id == f.id))}
    novos_venda: list[MarcoRastreio] = []
    for etapa, item, data, fonte in et.marcos_alcancados(r):
        m = existentes.get((etapa, item))
        if m is None:
            avisavel = item == 0 and fonte != et.DEDUZIDA and _recente(data, agora)
            m = MarcoRastreio(coligada_id=f.coligada_id, formalizacao_id=f.id, etapa=etapa, item=item, data=data,
                              fonte=(fonte or "")[:255], registrado_em=agora, avisado=not avisavel)
            db.add(m)
            existentes[(etapa, item)] = m
            if avisavel:
                novos_venda.append(m)
        elif m.data is None and data is not None:
            m.data, m.fonte = data, (fonte or m.fonte)[:255]
    if novos_venda:
        ordem = [e["codigo"] for e in r["etapas"]]
        ultimo = max(novos_venda, key=lambda m: ordem.index(m.etapa) if m.etapa in ordem else -1)
        etapa = next(e for e in r["etapas"] if e["codigo"] == ultimo.etapa)
        texto = etapa["explicacao"]
        if etapa.get("data_marcada"):  # "A entrega está marcada para 29/12/2026 (manhã)."
            texto = texto.rstrip(".") + f" para {etapa['data_marcada']:%d/%m/%Y}" + (
                f" ({etapa['janela']})" if etapa.get("janela") else "") + "."
        avisar(db, f, "ETAPA", f"Atualização do seu pedido: {etapa['nome']}", texto, etapa=ultimo.etapa)
        for m in novos_venda:
            m.avisado = True
        _pesquisa(db, f, r, {m.etapa for m in novos_venda}, agora)
    _alertar_atraso(db, f, r)
    db.flush()
    return r


def _pesquisa(db: Session, f, r: dict, novas: set[str], agora: datetime) -> None:
    if not config(db, f.coligada_id).pesquisa_ativa:
        return
    situ = {e["codigo"]: e["situacao"] for e in r["etapas"]}
    momento = None
    if "MONTADO" in novas and situ.get("MONTADO") == "CONCLUIDA":
        momento = "MONTAGEM"
    elif "ENTREGUE" in novas and situ.get("ENTREGUE") == "CONCLUIDA" and not r["com_montagem"]:
        momento = "ENTREGA"
    if momento is None or db.scalar(select(PesquisaCliente.id).where(PesquisaCliente.formalizacao_id == f.id,
                                                                     PesquisaCliente.momento == momento)):
        return
    db.add(PesquisaCliente(coligada_id=f.coligada_id, cliente_id=f.cliente_id, formalizacao_id=f.id, momento=momento,
                           criada_em=agora))
    avisar(db, f, "PESQUISA", "Como foi a sua experiência?",
           f"Gostaríamos de saber como foi a {'montagem' if momento == 'MONTAGEM' else 'entrega'}. "
           "Responda em um minuto pelo portal: de 0 a 10, quanto recomendaria a nossa loja?")


def _alertar_atraso(db: Session, f, r: dict) -> None:
    prev = r.get("previsao_chegada")
    if not prev:
        return
    prazo = prazo_prometido(db, f)
    if prazo["data"] is None or prev <= prazo["data"]:
        return
    from app.modules.workflow.notificacoes import notificar
    notificar(db, f.vendedor_id, "PRAZO", f"Venda {f.numero}: chegada prevista depois da data prometida",
              f"A previsão de chegada passou para {prev:%d/%m/%Y} ({r.get('previsao_origem') or 'fábrica'}), depois da data "
              f"prometida ao cliente ({prazo['data']:%d/%m/%Y}). Comunique a nova data pelo rastreio da venda.",
              link=f"/comercial/rastreio?formalizacao={f.id}", chave=f"rst-atraso:{f.id}:{prev.isoformat()}",
              severidade="AVISO", origem_tipo="FORMALIZACAO", origem_id=f.id)


def sincronizar_abertas(db: Session, limite: int = 500) -> str:
    """Rotina: sincroniza as vendas em andamento (o portal também sincroniza quando o cliente abre a venda)."""
    from app.modules.formalizacao.models import Formalizacao
    n = 0
    for f in db.scalars(select(Formalizacao).where(Formalizacao.estado.in_(et.VENDA_CONFIRMADA[:-1]))
                        .order_by(Formalizacao.id).limit(limite)):
        try:
            with db.begin_nested():
                sincronizar(db, f)
            n += 1
        except Exception:  # noqa: BLE001 — uma venda com dado ruim não para as outras
            import logging
            logging.getLogger(__name__).exception("rastreio: falha ao sincronizar a formalização %s", f.id)
    emails = enviar_emails_pendentes(db)
    return f"rastreio: {n} venda(s) sincronizada(s); e-mails {emails}"


# ---- prazo: comunicar e registrar ciência ----------------------------------------------------------------------------

def comunicar_prazo(db: Session, f, nova: date, motivo: str, usuario_id: int) -> AvisoCliente:
    if f.estado not in et.VISIVEIS_AO_CLIENTE or f.estado in ("CANCELADA", "DISTRATADA", "CONCLUIDA"):
        raise RegraNegocio("Esta venda não está em andamento")
    if len((motivo or "").strip()) < 10:
        raise RegraNegocio("Explique ao cliente o motivo da nova data (10+ caracteres)")
    if nova < date.today():
        raise RegraNegocio("A nova data não pode ser no passado")
    atual = prazo_prometido(db, f)["data"]
    if atual == nova:
        raise RegraNegocio("A data informada é igual à já prometida")
    return avisar(db, f, "PRAZO", "Atualização do prazo do seu pedido",
                  f"O prazo de entrega mudou de {atual:%d/%m/%Y} para {nova:%d/%m/%Y}. Motivo: {motivo.strip()}"
                  if atual else f"A data prevista de entrega é {nova:%d/%m/%Y}. {motivo.strip()}",
                  usuario_id=usuario_id, data_anterior=atual, data_nova=nova, ciencia="PENDENTE")


DECISOES = {"CIENTE": "CIENTE", "CONCORDO": "CONCORDOU", "DISCORDO": "DISCORDOU"}


def registrar_ciencia(db: Session, a: AvisoCliente, decisao: str, resposta: str | None, quem: str) -> AvisoCliente:
    if a.tipo != "PRAZO" or a.ciencia != "PENDENTE":
        raise RegraNegocio("Este aviso já tem resposta registrada")
    if decisao not in DECISOES:
        raise RegraNegocio("Responda CIENTE, CONCORDO ou DISCORDO")
    if decisao == "DISCORDO" and len((resposta or "").strip()) < 10:
        raise RegraNegocio("Ao discordar, conte o motivo (10+ caracteres)")
    a.ciencia, a.ciencia_em, a.resposta = DECISOES[decisao], datetime.now(), (resposta or "").strip()[:300] or None
    a.lido_em = a.lido_em or datetime.now()
    if decisao == "DISCORDO":
        from app.modules.formalizacao.models import Formalizacao
        from app.modules.workflow.notificacoes import notificar
        f = db.get(Formalizacao, a.formalizacao_id)
        if f:
            notificar(db, f.vendedor_id, "PRAZO", f"Cliente discordou da nova data da venda {f.numero}",
                      f"{quem}: {a.resposta}", link=f"/comercial/rastreio?formalizacao={f.id}", severidade="AVISO")
    db.flush()
    return a


# ---- o que o portal mostra ------------------------------------------------------------------------------------------

def minhas_vendas(db: Session, ctx):
    from app.modules.formalizacao.models import Formalizacao
    return select(Formalizacao).where(Formalizacao.coligada_id == ctx.coligada.id, Formalizacao.cliente_id == ctx.parceiro.id,
                                      Formalizacao.estado.in_(et.VISIVEIS_AO_CLIENTE))


def venda_do_cliente(db: Session, ctx, fid: int):
    from app.modules.formalizacao.models import Formalizacao
    f = db.scalar(minhas_vendas(db, ctx).where(Formalizacao.id == fid))
    if f is None:
        raise LookupError("Pedido não encontrado")
    return f


def _situacao_cliente(f) -> str:
    if f.estado in ("CANCELADA", "DISTRATADA"):
        return "Cancelado"
    if f.estado == "CONCLUIDA":
        return "Concluído"
    if f.estado in et.VENDA_CONFIRMADA:
        return "Em andamento"
    if f.estado == "AGUARDANDO_ASSINATURA":
        return "Aguardando sua assinatura"
    return "Em análise pela loja"


def _nomes(db: Session, f) -> dict:
    from app.modules.formalizacao.models import DossieProjeto, Loja, Marca
    m, d = db.get(Marca, f.marca_id), db.get(DossieProjeto, f.dossie_id)
    loja = db.get(Loja, f.loja_id) if f.loja_id else None
    return {"marca": m.nome if m else None, "projeto": d.nome_projeto if d else None, "loja": loja.nome if loja else None,
            "ambientes": {a.id: a.nome for a in (d.ambientes if d else [])}}


FRASES = {  # o que aconteceu, numa frase para o cliente
    "VENDA": "Sua compra está confirmada.", "SEPARADO": "Seus itens estão separados no nosso estoque.",
    "PEDIDO_FABRICA": "Seu pedido foi enviado à fábrica.", "EM_PRODUCAO": "Seu pedido está em produção na fábrica.",
    "FATURADO": "A fábrica concluiu o seu pedido.", "EMBARCADO": "Seu pedido está a caminho de Manaus.",
    "CHEGOU": "Seu pedido chegou em Manaus.", "ENTREGUE": "Seu pedido foi entregue.",
    "MONTADO": "A montagem foi concluída.", "CONCLUIDO": "Tudo pronto. Obrigado pela confiança!",
}


def _frase(f, r: dict) -> str:
    if f.estado in ("CANCELADA", "DISTRATADA"):
        return "Este pedido foi cancelado."
    if f.estado == "AGUARDANDO_ASSINATURA":
        return "Sua proposta está pronta para você."
    if f.estado not in et.VENDA_CONFIRMADA:
        return "A loja está preparando a sua proposta."
    if r.get("instalacao") and r["etapa_atual"] == "MONTADO":
        return "A instalação foi concluída."
    return FRASES.get(r["etapa_atual"] or "VENDA", "Seu pedido está em andamento.")


def acao_pendente(db: Session, ctx, f, r: dict) -> dict | None:
    """A única coisa que o cliente precisa fazer agora (a mais urgente), para a lista e o topo do pedido."""
    prazo = db.scalar(select(AvisoCliente.id).where(AvisoCliente.formalizacao_id == f.id, AvisoCliente.tipo == "PRAZO",
                                                    AvisoCliente.ciencia == "PENDENTE").limit(1))
    if prazo:
        return {"codigo": "PRAZO", "texto": "Responder à nova data", "aviso_id": prazo}
    if ctx is not None:
        from app.modules.rastreio import contrato
        c = contrato.visao(db, ctx, f)
        if c and c["pode_assinar"]:
            return {"codigo": "CONTRATO", "texto": "Assinar o contrato"}
    if f.estado == "AGUARDANDO_ASSINATURA" and not db.scalar(select(AprovacaoProposta.id).where(
            AprovacaoProposta.formalizacao_id == f.id, AprovacaoProposta.versao == f.versao)):
        return {"codigo": "PROPOSTA", "texto": "Aprovar a proposta"}
    pesquisa = db.scalar(select(PesquisaCliente.id).where(PesquisaCliente.formalizacao_id == f.id,
                                                          PesquisaCliente.respondida_em.is_(None)).limit(1))
    if pesquisa:
        return {"codigo": "PESQUISA", "texto": "Avaliar o atendimento", "pesquisa_id": pesquisa}
    marcada = next((e for e in r["execucoes"] if e["situacao"] in ("AGENDADA", "REAGENDADA") and e["data_prevista"]
                    and e["data_prevista"] >= date.today()), None)
    if marcada and not db.scalar(select(PreferenciaAgenda.id).where(PreferenciaAgenda.execucao_id == marcada["id"]).limit(1)):
        tipo = "entrega" if marcada["tipo"] in ("ENTREGA", "RETIRADA") else ("instalação" if marcada["tipo"] == "INSTALACAO" else "montagem")
        return {"codigo": "AGENDA", "texto": f"Confirmar a {tipo}", "execucao_id": marcada["id"]}
    return None


def resumo_cliente(db: Session, f, r: dict | None = None, ctx=None) -> dict:
    r = r or et.calcular(db, f)
    feitas = sum(1 for e in r["etapas"] if e["situacao"] == "CONCLUIDA")
    nomes = _nomes(db, f)
    prazo = prazo_prometido(db, f)
    proxima = next((e for e in r["etapas"] if e.get("data_marcada") and e["situacao"] in ("CONCLUIDA", "ATUAL")
                    and e["data_marcada"] >= date.today()), None)
    nao_lidos = db.scalar(select(func.count(AvisoCliente.id)).where(AvisoCliente.formalizacao_id == f.id,
                                                                    AvisoCliente.lido_em.is_(None))) or 0
    return {"id": f.id, "numero": f.numero, "versao": f.versao, "marca": nomes["marca"], "projeto": nomes["projeto"],
            "loja": nomes["loja"], "situacao": _situacao_cliente(f), "etapa_atual": r["etapa_atual"],
            "etapa_atual_nome": r["etapa_atual_nome"] or _situacao_cliente(f),
            "proxima_etapa": r["proxima_etapa"], "proxima_etapa_nome": r["proxima_etapa_nome"],
            "dossie_id": f.dossie_id, "progresso": round(100 * feitas / max(len(r["etapas"]), 1)),
            "data_prometida": prazo["data"], "prazo_origem": prazo["origem"],
            "proximo_agendamento": {"tipo": proxima["nome"], "data": proxima["data_marcada"], "janela": proxima.get("janela")}
            if proxima else None, "avisos_nao_lidos": nao_lidos, "valor": f.valor_liquido,
            "frase": _frase(f, r), "acao": acao_pendente(db, ctx, f, r)}


def lista(db: Session, ctx) -> list[dict]:
    from app.modules.formalizacao.models import Formalizacao
    return [resumo_cliente(db, f, ctx=ctx) for f in db.scalars(minhas_vendas(db, ctx).order_by(Formalizacao.id.desc()).limit(100))]


def _documentos(db: Session, f) -> dict:
    from app.modules.financeiro.models import RECEBER, Titulo
    from app.modules.movimentos import service as movimentos
    from app.modules.movimentos.models import Movimento
    notas = []
    if f.movimento_id:
        notas = list(db.scalars(select(Movimento).where(Movimento.movimento_origem_id == f.movimento_id,
                                                        Movimento.status != "CANCELADO")))
    ids_titulos = {d.registro_id for d in f.documentos if d.tipo == "TITULO" and d.registro_id and d.sistema_dono == "ERP"}
    origem = [n.id for n in notas] + ([f.movimento_id] if f.movimento_id else [])
    q = select(Titulo).where(Titulo.tipo == RECEBER, Titulo.parceiro_id == f.cliente_id)
    titulos = list(db.scalars(q.where((Titulo.id.in_(ids_titulos or {0})) | ((Titulo.origem == movimentos.ORIGEM)
                                                                             & Titulo.origem_id.in_(origem or [0])))
                              .order_by(Titulo.vencimento)))
    return {
        "contrato": {"numero": f.contrato_numero, "assinado_em": f.assinado_em, "assinantes": f.assinantes}
        if f.contrato_numero else None,
        "notas": [{"id": n.id, "numero": n.numero, "serie": n.serie, "chave": n.chave_acesso, "data": n.data_emissao,
                   "valor": n.valor_total} for n in notas],
        "titulos": [{"id": t.id, "parcela": t.parcela, "vencimento": t.vencimento, "valor": t.valor, "saldo": t.saldo,
                     "status": t.status, "vencido": t.status in ("ABERTO", "PARCIAL") and t.vencimento < date.today()}
                    for t in titulos if t.status != "CANCELADO"],
        "externos": [{"tipo": d.tipo, "identificador": d.identificador, "sistema": d.sistema_dono, "valor": d.valor,
                      "data": d.data, "situacao": d.situacao}
                     for d in f.documentos if d.sistema_dono != "ERP" and d.tipo in ("CONTRATO", "TITULO", "NFE")],
    }


def detalhe(db: Session, ctx, f) -> dict:
    from app.modules.servicos.models import Chamado
    r = sincronizar(db, f)
    nomes = _nomes(db, f)
    for i in r["itens"]:
        i["ambiente"] = nomes["ambientes"].get(i.pop("ambiente_id"))
    prazo = prazo_prometido(db, f)
    aprovada = db.scalar(select(AprovacaoProposta).where(AprovacaoProposta.formalizacao_id == f.id,
                                                         AprovacaoProposta.versao == f.versao))
    cfg = config(db, f.coligada_id)
    chamados = list(db.scalars(select(Chamado).where(Chamado.formalizacao_id == f.id, Chamado.cliente_id == f.cliente_id)
                               .order_by(Chamado.id.desc())))
    pesquisa = db.scalar(select(PesquisaCliente).where(PesquisaCliente.formalizacao_id == f.id,
                                                       PesquisaCliente.respondida_em.is_(None)).limit(1))
    prefs = list(db.scalars(select(PreferenciaAgenda).where(PreferenciaAgenda.formalizacao_id == f.id)
                            .order_by(PreferenciaAgenda.id.desc()).limit(10)))
    return {
        **resumo_cliente(db, f, r, ctx), "data_prometida": prazo["data"], "prazo_origem": prazo["origem"],
        "prazo_aviso_pendente": prazo.get("aviso_id") if prazo.get("ciencia") == "PENDENTE" else None,
        "etapas": r["etapas"], "itens": r["itens"], "instalacao": r["instalacao"], "com_montagem": r["com_montagem"],
        "agenda": [e for e in r["execucoes"] if e["situacao"] in ("AGENDADA", "REAGENDADA")],
        "preferencias": [{"tipo": p.tipo, "acao": p.acao, "data": p.data, "periodo": p.periodo, "criado_em": p.criado_em}
                         for p in prefs],
        "proposta": {"valor_bruto": f.valor_bruto, "desconto": f.valor_desconto, "valor": f.valor_liquido,
                     "frete": f.valor_frete, "entrada": f.valor_entrada, "parcelas": f.parcelas,
                     "itens": [{"item": i.item, "descricao": i.descricao, "acabamento": i.acabamento, "quantidade": i.quantidade,
                                "unidade": i.unidade, "valor": i.valor_total} for i in f.itens],
                     "pode_aprovar": f.estado == "AGUARDANDO_ASSINATURA" and aprovada is None,
                     "aprovada_em": aprovada.aprovada_em if aprovada else None},
        "documentos": _documentos(db, f),
        "contrato_assinatura": __import__("app.modules.rastreio.contrato", fromlist=["x"]).visao(db, ctx, f),
        "chamados": [{"id": c.id, "codigo": c.numero, "assunto": c.assunto, "status": c.estado, "aberto_em": c.aberto_em,
                      "prazo_resolucao": c.prazo_resolucao} for c in chamados],
        "pesquisa_pendente": {"id": pesquisa.id, "momento": pesquisa.momento} if pesquisa else None,
        "avisos": avisos_da_venda(db, f.id),
        "whatsapp_loja": cfg.telefone_whatsapp_loja,
        "pode_reclamar": f.estado in et.VENDA_CONFIRMADA,
    }


def avisos_da_venda(db: Session, fid: int, limite: int = 30) -> list[dict]:
    return [visao_aviso(a) for a in db.scalars(select(AvisoCliente).where(AvisoCliente.formalizacao_id == fid)
                                               .order_by(AvisoCliente.id.desc()).limit(limite))]


def visao_aviso(a: AvisoCliente) -> dict:
    return {"id": a.id, "tipo": a.tipo, "etapa": a.etapa, "titulo": a.titulo, "mensagem": a.mensagem, "data": a.criado_em,
            "lido": a.lido_em is not None, "formalizacao_id": a.formalizacao_id, "data_anterior": a.data_anterior,
            "data_nova": a.data_nova, "ciencia": a.ciencia, "resposta": a.resposta}


def avisos_do_cliente(db: Session, ctx, so_nao_lidos: bool = False) -> list[dict]:
    q = select(AvisoCliente).where(AvisoCliente.coligada_id == ctx.coligada.id, AvisoCliente.cliente_id == ctx.parceiro.id)
    if so_nao_lidos:
        q = q.where(AvisoCliente.lido_em.is_(None))
    return [visao_aviso(a) for a in db.scalars(q.order_by(AvisoCliente.id.desc()).limit(100))]


def aviso_do_cliente(db: Session, ctx, aid: int) -> AvisoCliente:
    a = db.get(AvisoCliente, aid)
    if a is None or a.coligada_id != ctx.coligada.id or a.cliente_id != ctx.parceiro.id:
        raise LookupError("Aviso não encontrado")
    return a


# ---- ações do cliente -----------------------------------------------------------------------------------------------

def aprovar_proposta(db: Session, ctx, f, ip: str | None) -> AprovacaoProposta:
    from app.modules.formalizacao.service import abrir_pendencia
    from app.modules.workflow.notificacoes import notificar
    if f.estado != "AGUARDANDO_ASSINATURA":
        raise RegraNegocio("A proposta ainda está em análise pela loja ou já foi assinada")
    if db.scalar(select(AprovacaoProposta.id).where(AprovacaoProposta.formalizacao_id == f.id,
                                                    AprovacaoProposta.versao == f.versao)):
        raise RegraNegocio("Esta proposta já foi aprovada")
    a = AprovacaoProposta(formalizacao_id=f.id, versao=f.versao, valor=f"{f.valor_liquido:.2f}", conta_id=ctx.conta.id,
                          nome=ctx.conta.nome[:150], ip=(ip or "")[:60] or None, aprovada_em=datetime.now())
    db.add(a)
    abrir_pendencia(db, f, "COMERCIAL", "PROPOSTA_APROVADA_PORTAL",
                    f"{ctx.conta.nome} aprovou a proposta pelo portal (R$ {f.valor_liquido:.2f})",
                    "Colher a assinatura do contrato", criticidade="ALTA")
    notificar(db, f.vendedor_id, "COMERCIAL", f"Proposta da venda {f.numero} aprovada pelo cliente",
              f"{ctx.conta.nome} aprovou a proposta de R$ {f.valor_liquido:.2f} pelo portal. Falta a assinatura do contrato.",
              link=f"/comercial/formalizacoes/{f.id}", severidade="INFO", origem_tipo="FORMALIZACAO", origem_id=f.id)
    db.flush()
    return a


def preferencia(db: Session, ctx, f, dados: dict) -> PreferenciaAgenda:
    """O cliente confirma a data marcada pela loja ou diz quando prefere receber/montar."""
    from app.modules.formalizacao.models import Execucao
    from app.modules.formalizacao.service import abrir_pendencia
    if f.estado not in et.VENDA_CONFIRMADA or f.estado == "CONCLUIDA":
        raise RegraNegocio("Esta venda não tem entrega ou montagem a combinar")
    tipo, acao = dados["tipo"], dados["acao"]
    execucao = None
    if acao == "CONFIRMA":
        execucao = db.get(Execucao, dados.get("execucao_id") or 0)
        if execucao is None or execucao.formalizacao_id != f.id or execucao.situacao not in ("AGENDADA", "REAGENDADA"):
            raise RegraNegocio("Agendamento não encontrado")
        tipo = "ENTREGA" if execucao.tipo in ("ENTREGA", "RETIRADA") else execucao.tipo
        if not (dados.get("quem_recebe") or "").strip():
            raise RegraNegocio("Diga quem vai receber a equipe")
    else:
        d = dados.get("data")
        if d is None or d <= date.today():
            raise RegraNegocio("Escolha uma data a partir de amanhã")
    p = PreferenciaAgenda(formalizacao_id=f.id, execucao_id=execucao.id if execucao else None, tipo=tipo, acao=acao,
                          data=execucao.data_prevista if execucao else dados.get("data"), periodo=dados.get("periodo"),
                          quem_recebe=(dados.get("quem_recebe") or "")[:120] or None,
                          observacao=(dados.get("observacao") or "")[:300] or None, conta_id=ctx.conta.id,
                          criado_em=datetime.now())
    setor = "LOGISTICA" if tipo == "ENTREGA" else "MONTAGEM"
    if acao == "PREFERE":
        pend = abrir_pendencia(db, f, setor, f"PREFERENCIA_{tipo}",
                               f"Cliente prefere {tipo.lower()} em {p.data:%d/%m/%Y} ({(p.periodo or 'qualquer').lower()})"
                               + (f": {p.observacao}" if p.observacao else ""), "Agendar e confirmar com o cliente")
        p.pendencia_id = pend.id
    db.add(p)
    db.flush()
    return p


def responder_pesquisa(db: Session, ctx, pid: int, nota: int, comentario: str | None) -> PesquisaCliente:
    from app.modules.formalizacao.models import Formalizacao
    p = db.get(PesquisaCliente, pid)
    if p is None or p.coligada_id != ctx.coligada.id or p.cliente_id != ctx.parceiro.id:
        raise LookupError("Pesquisa não encontrada")
    if p.respondida_em:
        raise RegraNegocio("Esta pesquisa já foi respondida")
    if not 0 <= nota <= 10:
        raise RegraNegocio("A nota vai de 0 a 10")
    if nota <= 6 and len((comentario or "").strip()) < 5:
        raise RegraNegocio("Conte o que não foi bom, para resolvermos")
    p.nota, p.comentario, p.respondida_em = nota, (comentario or "").strip()[:1000] or None, datetime.now()
    f = db.get(Formalizacao, p.formalizacao_id)
    if nota <= 6 and f is not None:
        from app.modules.rastreio import posvenda
        c = posvenda.abrir_de_pesquisa(db, ctx, f, p)
        p.chamado_id = c.id if c else None
    db.flush()
    return p


def visao_interna(db: Session, f) -> dict:
    """O mesmo rastreio para a equipe, com as fontes, o prazo, os avisos e o status recebido de fora."""
    from app.modules.rastreio.models import ListagemPromob, StatusExterno
    r = sincronizar(db, f)
    nomes = _nomes(db, f)
    for i in r["itens"]:
        i["ambiente"] = nomes["ambientes"].get(i.pop("ambiente_id"))
    avisos = list(db.scalars(select(AvisoCliente).where(AvisoCliente.formalizacao_id == f.id).order_by(AvisoCliente.id.desc())))
    return {**resumo_cliente(db, f, r), "estado": f.estado, "etapas": r["etapas"], "itens": r["itens"],
            "previsao_chegada": r["previsao_chegada"], "previsao_origem": r["previsao_origem"],
            "atrasado": bool(r["previsao_chegada"] and prazo_prometido(db, f)["data"]
                             and r["previsao_chegada"] > prazo_prometido(db, f)["data"]),
            "execucoes": r["execucoes"],
            "avisos": [{**visao_aviso(a), "email": a.email_situacao, "email_destino": a.email_destino,
                        "whatsapp": a.whatsapp_situacao, "whatsapp_link": link_whatsapp(db, a)} for a in avisos],
            "status_externos": [{"pedido": s.pedido, "etapa": s.etapa, "data": s.data, "previsao": s.previsao,
                                 "situacao_original": s.situacao_original, "fonte": s.fonte, "sistema": s.sistema}
                                for s in db.scalars(select(StatusExterno).where(StatusExterno.formalizacao_id == f.id)
                                                    .order_by(StatusExterno.id.desc()).limit(50))],
            "listagens_promob": [{"id": x.id, "nome_arquivo": x.nome_arquivo, "numero_pedido": x.numero_pedido,
                                  "ambiente": x.ambiente, "total_pedido": x.total_pedido, "importado_em": x.importado_em}
                                 for x in db.scalars(select(ListagemPromob).where(ListagemPromob.formalizacao_id == f.id))],
            "contratos_portal": _contratos_internos(db, f),
            "preferencias": [{"tipo": p.tipo, "acao": p.acao, "data": p.data, "periodo": p.periodo, "quem_recebe": p.quem_recebe,
                              "observacao": p.observacao, "criado_em": p.criado_em}
                             for p in db.scalars(select(PreferenciaAgenda).where(PreferenciaAgenda.formalizacao_id == f.id)
                                                 .order_by(PreferenciaAgenda.id.desc()))]}


def _contratos_internos(db: Session, f) -> list[dict]:
    from app.modules.documentos.models import Envelope, Signatario
    from app.modules.rastreio.models import ContratoPortal
    out = []
    for x in db.scalars(select(ContratoPortal).where(ContratoPortal.formalizacao_id == f.id).order_by(ContratoPortal.id)):
        env = db.get(Envelope, x.envelope_id)
        sigs = list(db.scalars(select(Signatario).where(Signatario.envelope_id == env.id).order_by(Signatario.ordem)))
        out.append({"envelope_id": env.id, "titulo": env.titulo, "estado": env.estado, "prazo": env.prazo,
                    "signatarios": [{"nome": s.nome, "email": s.email, "estado": s.estado, "metodo": s.metodo, "data": s.data}
                                    for s in sigs]})
    return out
