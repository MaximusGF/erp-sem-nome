"""Reações do Comercial aos eventos internos (claude-2 — V10 pacote C).

Lead qualificado de campanha ou de evento de marketing (`qualified_lead_created`) vira lead no CRM, com a origem
(CAMPANHA/EVENTO) e a referência ao registro de Expansão. Lead já aberto com o mesmo e-mail/documento não é duplicado:
a presença é vinculada ao lead existente. Idempotente pela etiqueta `[exp:<registro>:<item>]` na observação."""
from __future__ import annotations

from types import SimpleNamespace

from sqlalchemy import select

from app.common import RegraNegocio
from app.modules.comercial import service
from app.modules.comercial.models import Lead
from app.modules.expansao.motor import RegistroExpansao
from app.modules.integracoes.reacoes import IgnorarReacao, reage


def _contato(valor: str | None) -> tuple[str | None, str | None]:
    v = (valor or "").strip()
    if not v:
        return None, None
    return (v, None) if "@" in v else (None, v)


def _candidatos(r: RegistroExpansao) -> list[tuple[dict, str, str | None, str | None]]:
    """(item, origem, email, telefone) de quem deve virar lead."""
    saida = []
    if r.tipo == "evento_marketing":
        convidados = {str(i.dados.get("nome", "")).strip().lower(): i.dados for i in r.itens if i.grade == "convidados"}
        for i in r.itens:
            d = i.dados
            if i.grade == "presencas" and d.get("presente") and d.get("converter") and d.get("consentimento_contato"):
                email = d.get("email") or convidados.get(str(d.get("nome", "")).strip().lower(), {}).get("email")
                saida.append(({"id": i.id, **d}, "EVENTO", email, d.get("telefone")))
    elif r.tipo == "campanha":
        for i in r.itens:
            d = i.dados
            if i.grade == "leads" and d.get("status") == "QUALIFICADO" and d.get("consentimento"):
                email, tel = _contato(d.get("contato"))
                saida.append(({"id": i.id, **d}, "CAMPANHA", email, tel))
    return saida


@reage("qualified_lead_created", "crm_lead_de_marketing", "Lead qualificado de campanha/evento vira lead no CRM")
def lead_de_marketing(db, evento: dict) -> str | None:
    r = db.get(RegistroExpansao, evento.get("aggregate_id"))
    if r is None or r.tipo not in ("evento_marketing", "campanha"):
        raise IgnorarReacao("evento de outro agregado")
    criados = vinculados = 0
    for item, origem, email, tel in _candidatos(r):
        tag = f"[exp:{r.numero}:{item['id']}]"
        if db.scalar(select(Lead.id).where(Lead.coligada_id == r.coligada_id, Lead.observacao.like(f"%{tag}%"))):
            continue
        dados = SimpleNamespace(
            nome=str(item.get("nome"))[:150], empresa=None, documento=None, email=email, telefone=tel, origem=origem,
            canal_id=None, vendedor_id=None, cliente_id=None, interesse=(item.get("interesse") or r.titulo)[:255],
            valor_estimado=0, moeda="BRL", data_operacao=__import__("datetime").date.today(),
            observacao=f"Origem: {r.titulo} ({r.numero}) {tag}")
        try:
            dados.vendedor_id = service.distribuir_lead(db, r.coligada_id)
            lead = service.salvar_lead(db, r.coligada_id, r.filial_id, dados)
            lead.campanha_id, lead.evento_id = (r.id if r.tipo == "campanha" else None), (r.id if r.tipo == "evento_marketing" else None)
            criados += 1
        except RegraNegocio as e:
            if "Já existe o lead" not in str(e):
                continue  # sem contato válido: não vira lead, o responsável trata no registro
            existente = db.scalars(select(Lead).where(
                Lead.coligada_id == r.coligada_id, Lead.estado.in_(service.LEAD_ABERTOS),
                (Lead.email == (email or "").lower()) if email else Lead.id < 0)).first()
            if existente is not None:
                existente.observacao = f"{existente.observacao or ''}\nVinculado: {r.titulo} ({r.numero}) {tag}".strip()
                vinculados += 1
    return f"{criados} lead(s) criado(s), {vinculados} vinculado(s) a lead existente"


@reage("showroom_visit_registered", "crm_oportunidade_de_showroom", "Visita de showroom vira oportunidade no CRM")
def oportunidade_de_showroom(db, evento: dict) -> str | None:
    from datetime import date as _d
    from app.modules.cadastros.models import Vendedor
    from app.modules.comercial.models import Oportunidade
    from app.modules.core.models import Filial
    r = db.get(RegistroExpansao, evento.get("aggregate_id"))
    if r is None or r.tipo != "atendimento_consultivo":
        raise IgnorarReacao("evento de outro agregado")
    cliente_id = r.dados.get("cliente_id")
    if not cliente_id:
        raise IgnorarReacao("visita sem cliente cadastrado")
    tag = f"[exp:{r.numero}]"
    if db.scalar(select(Oportunidade.id).where(Oportunidade.coligada_id == r.coligada_id,
                                               Oportunidade.observacao.like(f"%{tag}%"))):
        return "oportunidade já existe"
    filial = db.get(Filial, r.filial_id) if r.filial_id else db.scalars(
        select(Filial).where(Filial.coligada_id == r.coligada_id)).first()
    interesses = "; ".join(" / ".join(str(v) for v in (i.dados.get("marca"), i.dados.get("categoria"), i.dados.get("produto"),
                                                         i.dados.get("ambiente")) if v)
                           for i in r.itens if i.grade == "interesses")
    vend = None
    if r.dados.get("consultor_id") and hasattr(Vendedor, "usuario_id"):
        vend = db.scalars(select(Vendedor).where(Vendedor.usuario_id == r.dados["consultor_id"])).first()
    dados = SimpleNamespace(
        titulo=f"Showroom: {r.titulo}"[:150], cliente_id=cliente_id, vendedor_id=vend.id if vend else None, equipe_id=None,
        canal_id=None, estagio_id=None, valor_estimado=0, data_fechamento_prevista=None, tabela_preco_id=None, moeda="BRL",
        concorrente=None, produtos=[],
        observacao=f"Origem SHOWROOM ({r.numero}) {tag}\nBriefing: {r.dados.get('briefing') or ''}\nInteresses: {interesses}")
    op = service.salvar_oportunidade(db, r.coligada_id, filial, dados)
    return f"oportunidade {op.numero} criada"
