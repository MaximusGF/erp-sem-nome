"""Rotas do rastreio e do pós-venda (claude-2 — 11/12/2026).

- `portal` (`/api/portal-cliente/rastreio`): o cliente logado no portal — meus pedidos com as etapas, avisos,
  aprovar a proposta, combinar entrega/montagem, reclamar com fotos e responder a pesquisa;
- `router` (`/api/rastreio`): a equipe — rastreio da venda, comunicar nova data, avisos de WhatsApp, status de
  fora (planilha), pacote do Promob, fila do pós-venda e configuração;
- `integracao` (`/api/rastreio/integracao/status`): o integrador (Focco, Linx, fábrica) manda o status com o token.
"""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, Header, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.portal_cliente.contas import ContextoPortal, exigir_portal
from app.modules.rastreio import externo, posvenda
from app.modules.rastreio import service as sv
from app.modules.rastreio.models import (AvisoCliente, FilaPosVenda, PesquisaCliente, PrazoMarca, ReclamacaoFabrica)
from app.modules.seguranca.service import Contexto, perm

portal = APIRouter(prefix="/portal-cliente/rastreio", tags=["Portal do cliente: rastreio do pedido"])
router = APIRouter(prefix="/rastreio", tags=["Rastreio do pedido e pós-venda"])
integracao = APIRouter(prefix="/rastreio/integracao", tags=["Integração: status do pedido na fábrica"])
CLI = exigir_portal("CLIENTE")
RAS, CFG, POS = "CML_RASTREIO", "CML_RASTREIO_CONFIG", "SRV_POSVENDA"


def _404(f, *args):
    try:
        return f(*args)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from None


def _ip(request: Request) -> str | None:
    from app.limite_login import ip_cliente
    return ip_cliente(request)


# ==== portal do cliente ==============================================================================================

class FotoIn(BaseModel):
    nome: str = Field(default="foto", max_length=120)
    conteudo: str = Field(max_length=12 * 1024 * 1024)  # base64


class ReclamacaoIn(BaseModel):
    item: int | None = None
    motivo: str = Field(max_length=30)
    descricao: str = Field(min_length=10, max_length=4000)
    fotos: list[FotoIn] = Field(default_factory=list, max_length=6)


class PreferenciaIn(BaseModel):
    acao: Literal["CONFIRMA", "PREFERE"]
    tipo: Literal["ENTREGA", "MONTAGEM", "INSTALACAO"] = "ENTREGA"
    execucao_id: int | None = None
    data: date | None = None
    periodo: Literal["MANHA", "TARDE", "QUALQUER"] | None = None
    quem_recebe: str | None = Field(default=None, max_length=120)
    observacao: str | None = Field(default=None, max_length=300)


class CienciaIn(BaseModel):
    decisao: Literal["CIENTE", "CONCORDO", "DISCORDO"]
    resposta: str | None = Field(default=None, max_length=300)


class PesquisaIn(BaseModel):
    nota: int = Field(ge=0, le=10)
    comentario: str | None = Field(default=None, max_length=1000)


@portal.get("/config")
def portal_config(ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    """O que o menu do portal mostra (a loja virtual pode estar desligada na empresa)."""
    cfg = sv.config(db, ctx.coligada.id)
    db.commit()
    return {"loja_ativa": cfg.loja_ativa, "whatsapp_loja": cfg.telefone_whatsapp_loja,
            "avisos_nao_lidos": len(sv.avisos_do_cliente(db, ctx, so_nao_lidos=True)), "motivos": posvenda.motivos()}


@portal.get("/pedidos")
def meus_pedidos(ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    return sv.lista(db, ctx)


@portal.get("/pedidos/{fid}")
def meu_pedido(fid: int, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    f = _404(sv.venda_do_cliente, db, ctx, fid)
    d = sv.detalhe(db, ctx, f)
    db.commit()
    return d


@portal.post("/pedidos/{fid}/aprovar-proposta")
def aprovar(fid: int, request: Request, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    f = _404(sv.venda_do_cliente, db, ctx, fid)
    a = sv.aprovar_proposta(db, ctx, f, _ip(request))
    db.commit()
    return {"aprovada_em": a.aprovada_em, "valor": a.valor}


@portal.post("/pedidos/{fid}/agenda", status_code=201)
def agenda(fid: int, dados: PreferenciaIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    f = _404(sv.venda_do_cliente, db, ctx, fid)
    p = sv.preferencia(db, ctx, f, dados.model_dump())
    db.commit()
    return {"id": p.id, "acao": p.acao, "tipo": p.tipo, "data": p.data}


@portal.post("/pedidos/{fid}/reclamacoes", status_code=201)
def reclamar(fid: int, dados: ReclamacaoIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    f = _404(sv.venda_do_cliente, db, ctx, fid)
    c, pv = posvenda.reclamar(db, ctx, f, dados.model_dump())
    db.commit()
    return {"chamado_id": c.id, "codigo": c.numero, "status": c.estado, "prazo_resolucao": c.prazo_resolucao,
            "setor": posvenda.SETORES[pv.setor], "garantia": pv.garantia}


class AssinarIn(BaseModel):
    nome: str = Field(min_length=3, max_length=150)
    cpf: str | None = Field(default=None, max_length=14)
    aceite: bool = False


@portal.get("/pedidos/{fid}/contrato")
def contrato_pdf(fid: int, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    from app.modules.rastreio import contrato
    f = _404(sv.venda_do_cliente, db, ctx, fid)
    nome, dados = _404(contrato.documento, db, ctx, f)
    return Response(dados, media_type="application/pdf" if nome.lower().endswith(".pdf") else "application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="contrato-{f.numero}.pdf"'})


@portal.post("/pedidos/{fid}/contrato/assinar")
def assinar_contrato(fid: int, dados: AssinarIn, request: Request, ctx: ContextoPortal = Depends(CLI),
                     db: Session = Depends(get_db)):
    from app.modules.rastreio import contrato
    f = _404(sv.venda_do_cliente, db, ctx, fid)
    contrato.assinar(db, ctx, f, nome=dados.nome, cpf=dados.cpf, aceite=dados.aceite, ip=_ip(request),
                     user_agent=request.headers.get("user-agent"))
    db.commit()
    return contrato.visao(db, ctx, f)


@portal.get("/fotos/{foto_id}")
def foto_portal(foto_id: int, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    from app.modules.servicos.models import Chamado
    x = _404(posvenda.foto, db, foto_id)
    c = db.get(Chamado, x.chamado_id)
    if c is None or c.cliente_id != ctx.parceiro.id or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Foto não encontrada")
    return Response(x.dados, media_type=x.mime, headers={"Cache-Control": "private, max-age=3600"})


@portal.get("/avisos")
def avisos(so_nao_lidos: bool = False, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    return sv.avisos_do_cliente(db, ctx, so_nao_lidos)


@portal.post("/avisos/{aid}/lido")
def lido(aid: int, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    from datetime import datetime
    a = _404(sv.aviso_do_cliente, db, ctx, aid)
    a.lido_em = a.lido_em or datetime.now()
    db.commit()
    return sv.visao_aviso(a)


@portal.post("/avisos/{aid}/ciencia")
def ciencia(aid: int, dados: CienciaIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    a = _404(sv.aviso_do_cliente, db, ctx, aid)
    sv.registrar_ciencia(db, a, dados.decisao, dados.resposta, ctx.conta.nome)
    db.commit()
    return sv.visao_aviso(a)


@portal.post("/pesquisas/{pid}")
def pesquisa(pid: int, dados: PesquisaIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    p = _404(sv.responder_pesquisa, db, ctx, pid, dados.nota, dados.comentario)
    db.commit()
    return {"id": p.id, "nota": p.nota, "chamado_id": p.chamado_id}


@portal.get("/garantias")
def garantias(ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    """Garantias de serviço ativas do cliente e a garantia legal (90 dias) das notas da venda."""
    from datetime import timedelta
    from app.modules.formalizacao.models import Formalizacao
    from app.modules.movimentos.models import Movimento
    from app.modules.servicos.models import Garantia
    from app.modules.servicos.service import GARANTIA_LEGAL_DIAS
    servico = [{"tipo": "SERVICO", "descricao": (g.cobertura or "Garantia do serviço")[:200],
                "numero_serie": g.numero_serie, "inicio": g.data_inicio, "fim": g.data_fim, "vigente": g.data_fim >= date.today()}
               for g in db.scalars(select(Garantia).where(Garantia.coligada_id == ctx.coligada.id,
                                                          Garantia.cliente_id == ctx.parceiro.id, Garantia.estado == "ATIVA"))]
    legal = []
    for f in db.scalars(sv.minhas_vendas(db, ctx).where(Formalizacao.movimento_id.is_not(None))):
        for n in db.scalars(select(Movimento).where(Movimento.movimento_origem_id == f.movimento_id, Movimento.status != "CANCELADO")):
            fim = n.data_emissao + timedelta(days=GARANTIA_LEGAL_DIAS)
            legal.append({"tipo": "LEGAL", "descricao": f"Pedido {f.numero} — nota {n.numero}", "numero_serie": None,
                          "inicio": n.data_emissao, "fim": fim, "vigente": fim >= date.today()})
    return servico + legal


# ==== equipe =========================================================================================================

class ComunicarIn(BaseModel):
    data: date
    motivo: str = Field(min_length=10, max_length=300)


class StatusIn(BaseModel):
    pedido: str = Field(min_length=1, max_length=40)
    situacao: str = Field(min_length=2, max_length=120)
    data: date | None = None
    previsao: date | None = None
    sistema: str | None = Field(default=None, max_length=40)


class EncaminharIn(BaseModel):
    setor: Literal["POS_VENDA", "LOGISTICA", "MONTAGEM"]
    motivo: str | None = Field(default=None, max_length=300)


class ReclamacaoFabricaIn(BaseModel):
    descricao: str = Field(min_length=10, max_length=4000)
    fornecedor_id: int | None = None
    pedido_fabrica: str | None = Field(default=None, max_length=40)
    prazo: date | None = None
    enviar_email: bool = False


class ReclamacaoFabricaAtualizaIn(BaseModel):
    situacao: Literal["ABERTA", "ENVIADA", "RESPONDIDA", "RESOLVIDA"] | None = None
    protocolo_fabrica: str | None = Field(default=None, max_length=60)
    resposta: str | None = Field(default=None, max_length=4000)
    prazo: date | None = None


class ConfigIn(BaseModel):
    loja_ativa: bool
    aviso_email: bool
    aviso_whatsapp: bool
    pesquisa_ativa: bool
    telefone_whatsapp_loja: str | None = Field(default=None, max_length=20)


class PrazoIn(BaseModel):
    marca_id: int
    dias: int = Field(ge=1, le=730)
    tipo_dias: Literal["CORRIDOS", "UTEIS"] = "CORRIDOS"
    base: Literal["ASSINATURA", "LIBERACAO"] = "ASSINATURA"
    observacao: str | None = Field(default=None, max_length=255)


class FilaIn(BaseModel):
    setor: Literal["POS_VENDA", "LOGISTICA", "MONTAGEM"]
    responsavel_id: int | None = None


def _venda(db: Session, ctx: Contexto, fid: int):
    from app.modules.formalizacao.models import Formalizacao
    f = db.get(Formalizacao, fid)
    if f is None or f.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Venda não encontrada")
    return f


@router.get("/vendas")
def vendas(busca: str | None = None, so_atrasadas: bool = False, ctx: Contexto = Depends(perm(RAS, "consultar")),
           db: Session = Depends(get_db)):
    """Vendas em andamento com a etapa atual, a data prometida e o alerta de atraso."""
    from app.modules.cadastros.models import Parceiro
    from app.modules.formalizacao.models import Formalizacao
    from app.modules.rastreio import etapas as et
    q = select(Formalizacao).where(Formalizacao.coligada_id == ctx.coligada.id,
                                   Formalizacao.estado.in_(et.VENDA_CONFIRMADA + ("AGUARDANDO_ASSINATURA",)))
    if busca:
        q = q.join(Parceiro, Parceiro.id == Formalizacao.cliente_id).where(
            Parceiro.nome.ilike(f"%{busca.strip()[:60]}%") | (Formalizacao.numero == int(busca) if busca.strip().isdigit() else False))
    out = []
    for f in db.scalars(q.order_by(Formalizacao.id.desc()).limit(200)):
        r = et.calcular(db, f)
        res = sv.resumo_cliente(db, f, r)
        cli = db.get(Parceiro, f.cliente_id)
        prev = r["previsao_chegada"]
        res.update(cliente=cli.nome if cli else None, estado=f.estado, previsao_chegada=prev,
                   atrasado=bool(prev and res["data_prometida"] and prev > res["data_prometida"]))
        if not so_atrasadas or res["atrasado"]:
            out.append(res)
    return out


@router.get("/vendas/{fid}")
def venda(fid: int, ctx: Contexto = Depends(perm(RAS, "consultar")), db: Session = Depends(get_db)):
    d = sv.visao_interna(db, _venda(db, ctx, fid))
    db.commit()
    return d


@router.post("/vendas/{fid}/comunicar-prazo", status_code=201)
def comunicar(fid: int, dados: ComunicarIn, ctx: Contexto = Depends(perm(RAS, "comunicar")), db: Session = Depends(get_db)):
    a = sv.comunicar_prazo(db, _venda(db, ctx, fid), dados.data, dados.motivo, ctx.usuario.id)
    db.commit()
    return {**sv.visao_aviso(a), "whatsapp_link": sv.link_whatsapp(db, a)}


@router.post("/vendas/{fid}/promob", status_code=201)
def promob(fid: int, arquivo: UploadFile = File(...), ctx: Contexto = Depends(perm(RAS, "importar")),
           db: Session = Depends(get_db)):
    f = _venda(db, ctx, fid)
    dados = arquivo.file.read(externo.MAX_MB * 1024 * 1024 + 1)
    x = externo.importar_promob(db, f, arquivo.filename or "promob.pct", dados, ctx.usuario.id)
    db.commit()
    return {"id": x.id, "numero_pedido": x.numero_pedido, "ambiente": x.ambiente, "total_pedido": x.total_pedido,
            "modulos": len((x.dados or {}).get("modulos", []))}


class VincularContratoIn(BaseModel):
    envelope_id: int


@router.post("/vendas/{fid}/contrato", status_code=201)
def vincular_contrato(fid: int, dados: VincularContratoIn, ctx: Contexto = Depends(perm(RAS, "comunicar")),
                      db: Session = Depends(get_db)):
    """Liga à venda o envelope de assinatura (Documentos) do contrato: o cliente passa a assinar pelo portal."""
    from app.modules.rastreio import contrato
    f = _venda(db, ctx, fid)
    contrato.vincular(db, f, dados.envelope_id, ctx.usuario.id)
    db.commit()
    return sv._contratos_internos(db, f)


@router.post("/status", status_code=201)
def status_manual(dados: StatusIn, ctx: Contexto = Depends(perm(RAS, "importar")), db: Session = Depends(get_db)):
    r = externo.registrar(db, ctx.coligada.id, dados.model_dump(), "MANUAL", ctx.usuario.id)
    db.commit()
    return r


@router.post("/status/planilha")
def status_planilha(arquivo: UploadFile = File(...), ctx: Contexto = Depends(perm(RAS, "importar")),
                    db: Session = Depends(get_db)):
    r = externo.importar_planilha(db, ctx.coligada.id, arquivo.filename or "status.xlsx",
                                  arquivo.file.read(10 * 1024 * 1024 + 1), ctx.usuario.id)
    db.commit()
    return r


@router.get("/whatsapp")
def whatsapp(ctx: Contexto = Depends(perm(RAS, "consultar")), db: Session = Depends(get_db)):
    """Avisos que a equipe ainda precisa mandar pelo WhatsApp (o link abre a conversa com o texto pronto)."""
    from app.modules.cadastros.models import Parceiro
    out = []
    for a in db.scalars(select(AvisoCliente).where(AvisoCliente.coligada_id == ctx.coligada.id,
                                                   AvisoCliente.whatsapp_situacao == "A_ENVIAR")
                        .order_by(AvisoCliente.id.desc()).limit(200)):
        cli = db.get(Parceiro, a.cliente_id)
        out.append({**sv.visao_aviso(a), "cliente": cli.nome if cli else None, "numero": a.whatsapp_numero,
                    "link": sv.link_whatsapp(db, a)})
    return out


@router.post("/whatsapp/{aid}/enviado")
def whatsapp_enviado(aid: int, ctx: Contexto = Depends(perm(RAS, "comunicar")), db: Session = Depends(get_db)):
    from datetime import datetime
    a = db.get(AvisoCliente, aid)
    if a is None or a.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Aviso não encontrado")
    a.whatsapp_situacao, a.whatsapp_em, a.whatsapp_por_id = "ENVIADO", datetime.now(), ctx.usuario.id
    db.commit()
    return {"id": a.id, "whatsapp": a.whatsapp_situacao}


# ---- pós-venda --------------------------------------------------------------------------------------------------------

@router.get("/posvenda")
def fila(setor: str | None = None, abertos: bool = True, ctx: Contexto = Depends(perm(POS, "consultar")),
         db: Session = Depends(get_db)):
    return posvenda.fila(db, ctx.coligada.id, setor, abertos)


@router.get("/posvenda/{pid}")
def reclamacao(pid: int, ctx: Contexto = Depends(perm(POS, "consultar")), db: Session = Depends(get_db)):
    return posvenda.visao(db, _404(posvenda.posvenda_da_empresa, db, ctx.coligada.id, pid))


@router.post("/posvenda/{pid}/encaminhar")
def encaminhar(pid: int, dados: EncaminharIn, ctx: Contexto = Depends(perm(POS, "encaminhar")), db: Session = Depends(get_db)):
    pv = posvenda.encaminhar(db, _404(posvenda.posvenda_da_empresa, db, ctx.coligada.id, pid), dados.setor, dados.motivo)
    db.commit()
    return posvenda.visao(db, pv)


@router.post("/posvenda/{pid}/fabrica", status_code=201)
def reclamar_fabrica(pid: int, dados: ReclamacaoFabricaIn, ctx: Contexto = Depends(perm(POS, "atender")),
                     db: Session = Depends(get_db)):
    pv = _404(posvenda.posvenda_da_empresa, db, ctx.coligada.id, pid)
    r = posvenda.reclamar_fabrica(db, pv, dados.model_dump(), ctx.usuario.id)
    db.commit()
    return posvenda.visao_reclamacao(r)


@router.put("/posvenda/fabrica/{rid}")
def atualizar_reclamacao(rid: int, dados: ReclamacaoFabricaAtualizaIn, ctx: Contexto = Depends(perm(POS, "atender")),
                         db: Session = Depends(get_db)):
    r = db.get(ReclamacaoFabrica, rid)
    if r is None or r.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Reclamação não encontrada")
    posvenda.atualizar_reclamacao(db, r, dados.model_dump(exclude_unset=True))
    db.commit()
    return posvenda.visao_reclamacao(r)


@router.get("/fotos/{foto_id}")
def foto(foto_id: int, ctx: Contexto = Depends(perm(POS, "consultar")), db: Session = Depends(get_db)):
    from app.modules.servicos.models import Chamado
    x = _404(posvenda.foto, db, foto_id)
    c = db.get(Chamado, x.chamado_id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Foto não encontrada")
    return Response(x.dados, media_type=x.mime, headers={"Cache-Control": "private, max-age=3600"})


@router.get("/pesquisas")
def pesquisas(ctx: Contexto = Depends(perm(POS, "consultar")), db: Session = Depends(get_db)):
    """Respostas da pesquisa (0 a 10) e o NPS: % de 9–10 menos % de 0–6."""
    from app.modules.cadastros.models import Parceiro
    lst = list(db.scalars(select(PesquisaCliente).where(PesquisaCliente.coligada_id == ctx.coligada.id)
                          .order_by(PesquisaCliente.id.desc()).limit(500)))
    resp = [p for p in lst if p.nota is not None]
    nps = round(100 * (sum(p.nota >= 9 for p in resp) - sum(p.nota <= 6 for p in resp)) / len(resp)) if resp else None
    return {"nps": nps, "respondidas": len(resp), "enviadas": len(lst),
            "itens": [{"id": p.id, "formalizacao_id": p.formalizacao_id, "momento": p.momento, "nota": p.nota,
                       "comentario": p.comentario, "criada_em": p.criada_em, "respondida_em": p.respondida_em,
                       "chamado_id": p.chamado_id, "cliente": (db.get(Parceiro, p.cliente_id).nome
                                                               if db.get(Parceiro, p.cliente_id) else None)} for p in lst]}


# ---- configuração ---------------------------------------------------------------------------------------------------

@router.get("/config")
def ver_config(ctx: Contexto = Depends(perm(CFG, "consultar")), db: Session = Depends(get_db)):
    from app.config import settings
    from app.modules.formalizacao.models import Marca
    c = sv.config(db, ctx.coligada.id)
    db.commit()
    prazos = {p.marca_id: p for p in db.scalars(select(PrazoMarca).where(PrazoMarca.coligada_id == ctx.coligada.id))}
    marcas = []
    for m in db.scalars(select(Marca).where(Marca.ativo).order_by(Marca.nome)):
        p = prazos.get(m.id)
        padrao = next((d for k, d in sv.PRAZOS_PADRAO.items() if k in (m.codigo or "").upper()), None)
        marcas.append({"marca_id": m.id, "marca": m.nome, "dias": p.dias if p else None, "tipo_dias": p.tipo_dias if p else None,
                       "base": p.base if p else None, "observacao": p.observacao if p else None, "padrao_dias": padrao})
    filas = {x.setor: x.responsavel_id for x in db.scalars(select(FilaPosVenda).where(FilaPosVenda.coligada_id == ctx.coligada.id))}
    return {"loja_ativa": c.loja_ativa, "aviso_email": c.aviso_email, "aviso_whatsapp": c.aviso_whatsapp,
            "pesquisa_ativa": c.pesquisa_ativa, "telefone_whatsapp_loja": c.telefone_whatsapp_loja,
            "smtp_configurado": bool(settings.smtp_host), "token_criado_em": c.token_criado_em,
            "prazos": marcas, "filas": [{"setor": s, "nome": n, "responsavel_id": filas.get(s)} for s, n in posvenda.SETORES.items()]}


@router.put("/config")
def salvar_config(dados: ConfigIn, ctx: Contexto = Depends(perm(CFG, "alterar")), db: Session = Depends(get_db)):
    import re
    from datetime import datetime
    c = sv.config(db, ctx.coligada.id)
    fone = re.sub(r"\D", "", dados.telefone_whatsapp_loja or "")
    if fone and len(fone) not in (10, 11, 12, 13):
        raise RegraNegocio("Telefone do WhatsApp da loja inválido (DDD + número)")
    c.loja_ativa, c.aviso_email, c.aviso_whatsapp, c.pesquisa_ativa = (dados.loja_ativa, dados.aviso_email,
                                                                       dados.aviso_whatsapp, dados.pesquisa_ativa)
    c.telefone_whatsapp_loja = fone or None
    c.alterado_por_id, c.alterado_em = ctx.usuario.id, datetime.now()
    db.commit()
    return ver_config(ctx, db)


@router.put("/config/prazos")
def salvar_prazo(dados: PrazoIn, ctx: Contexto = Depends(perm(CFG, "alterar")), db: Session = Depends(get_db)):
    from app.modules.formalizacao.models import Marca
    if db.get(Marca, dados.marca_id) is None:
        raise HTTPException(404, "Marca não encontrada")
    p = db.scalar(select(PrazoMarca).where(PrazoMarca.coligada_id == ctx.coligada.id, PrazoMarca.marca_id == dados.marca_id))
    if p is None:
        p = PrazoMarca(coligada_id=ctx.coligada.id, marca_id=dados.marca_id, dias=dados.dias)
        db.add(p)
    p.dias, p.tipo_dias, p.base, p.observacao = dados.dias, dados.tipo_dias, dados.base, dados.observacao
    db.commit()
    return {"marca_id": p.marca_id, "dias": p.dias, "tipo_dias": p.tipo_dias, "base": p.base}


@router.put("/config/filas")
def salvar_fila(dados: FilaIn, ctx: Contexto = Depends(perm(CFG, "alterar")), db: Session = Depends(get_db)):
    from app.modules.core.models import Usuario
    if dados.responsavel_id and (db.get(Usuario, dados.responsavel_id) is None or not db.get(Usuario, dados.responsavel_id).ativo):
        raise RegraNegocio("Usuário não encontrado ou inativo")
    x = db.scalar(select(FilaPosVenda).where(FilaPosVenda.coligada_id == ctx.coligada.id, FilaPosVenda.setor == dados.setor))
    if x is None:
        x = FilaPosVenda(coligada_id=ctx.coligada.id, setor=dados.setor)
        db.add(x)
    x.responsavel_id = dados.responsavel_id
    db.commit()
    return {"setor": x.setor, "responsavel_id": x.responsavel_id}


@router.post("/config/token", status_code=201)
def gerar_token(ctx: Contexto = Depends(perm(CFG, "alterar")), db: Session = Depends(get_db)):
    """Novo token da integração (o anterior deixa de valer). Aparece só agora: guarde com quem integra."""
    t = sv.novo_token(db, ctx.coligada.id, ctx.usuario.id)
    db.commit()
    return {"token": t, "uso": "POST /api/rastreio/integracao/status com o cabeçalho 'X-Token-Rastreio'"}


# ==== integração (sem usuário: token da empresa) ======================================================================

@integracao.post("/status")
def integracao_status(itens: list[StatusIn], x_token_rastreio: str | None = Header(default=None),
                      db: Session = Depends(get_db)):
    """Lote de status de pedidos (até 500): cada um vira etapa do rastreio da venda que cita o pedido."""
    coligada_id = sv.coligada_do_token(db, x_token_rastreio)
    if coligada_id is None:
        raise HTTPException(401, "Token de integração inválido")
    if len(itens) > 500:
        raise RegraNegocio("Envie no máximo 500 status por chamada")
    feitos, erros = [], []
    for n, s in enumerate(itens):
        try:
            with db.begin_nested():
                feitos.append(externo.registrar(db, coligada_id, s.model_dump(), "API"))
        except RegraNegocio as e:
            erros.append({"indice": n, "pedido": s.pedido, "motivo": str(e)})
    db.commit()
    return {"recebidos": len(feitos), "sem_venda": sorted({x["pedido"] for x in feitos if not x["vendas"]}), "erros": erros}
