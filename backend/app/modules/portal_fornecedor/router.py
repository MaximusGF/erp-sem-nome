"""Rotas do portal de fornecedores (`/api/portal-fornecedor`, credencial externa) e da retaguarda
(`/api/portais/fornecedores`, usuários internos com permissão)."""
import base64
import binascii
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.portal_cliente import contas
from app.modules.portal_cliente.contas import ContextoPortal, exigir_portal
from app.modules.portal_cliente.models import ContaPortal
from app.modules.portal_cliente.router import AtivarIn
from app.modules.portal_fornecedor import service
from app.modules.portal_fornecedor.models import DocumentoEnviado, MensagemPortal, NotaEnviada, OcorrenciaFornecimento
from app.modules.seguranca.service import Contexto, perm

publico = APIRouter(prefix="/portal-fornecedor", tags=["Portal de fornecedores (acesso)"])
router = APIRouter(prefix="/portal-fornecedor", tags=["Portal de fornecedores"])
interno = APIRouter(prefix="/portais/fornecedores", tags=["Retaguarda dos portais"])
FOR = exigir_portal("FORNECEDOR")
RET = "PTL_FORNECEDOR"
EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


def _404(f, *args):
    try:
        return f(*args)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from None


def _base64(texto: str, nome: str) -> bytes:
    try:
        return base64.b64decode(texto.split(",", 1)[-1], validate=True)
    except (binascii.Error, ValueError):
        raise RegraNegocio(f"{nome}: conteúdo em base64 inválido") from None


# ---- acesso ---------------------------------------------------------------------------------------

@publico.post("/auth/login")
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    from app.limite_login import ip_cliente
    r = contas.login(db, "FORNECEDOR", form.username, form.password, ip_cliente(request))
    db.commit()
    return r


@publico.post("/auth/ativar")
def ativar(dados: AtivarIn, db: Session = Depends(get_db)):
    conta = contas.ativar(db, "FORNECEDOR", dados.token, dados.senha, dados.aceito_termos)
    db.commit()
    return {"email": conta.email, "status": conta.status}


@router.post("/auth/logout", status_code=204)
def logout(ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    ctx.sessao.revogada = True
    db.commit()


@router.get("/auth/me")
def me(ctx: ContextoPortal = Depends(FOR)):
    return {"conta": {"id": ctx.conta.id, "nome": ctx.conta.nome, "email": ctx.conta.email},
            "parceiro": {"id": ctx.parceiro.id, "nome": ctx.parceiro.nome, "documento": ctx.parceiro.cpf_cnpj},
            "empresa": ctx.coligada.razao_social}


@router.get("/painel")
def painel(ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    return service.contexto_painel(db, ctx)


# ---- cadastro e documentos (ERP-0055) -------------------------------------------------------------

class PerfilIn(BaseModel):
    email_principal: str | None = Field(default=None, max_length=160, pattern=EMAIL)
    telefone: str | None = Field(default=None, max_length=30)
    segmento_atuacao: str | None = Field(default=None, max_length=80)
    representante: str | None = Field(default=None, max_length=120)
    contato_autorizado: str | None = Field(default=None, max_length=120)
    sem_conflito_interesse: bool | None = None
    declaracao_conflito: str | None = Field(default=None, max_length=1000)
    aceito_nda: bool = False


class AlteracaoFornecedorIn(BaseModel):
    nome: str | None = Field(default=None, min_length=3, max_length=150)
    inscricao_estadual: str | None = Field(default=None, max_length=20)
    banco: str | None = Field(default=None, pattern=r"^\d{3}$")
    agencia: str | None = Field(default=None, max_length=10)
    conta: str | None = Field(default=None, max_length=20)
    chave_pix: str | None = Field(default=None, max_length=77)
    justificativa: str | None = Field(default=None, max_length=255)


class DocumentoIn(BaseModel):
    tipo: Literal["CND_FEDERAL", "FGTS", "TRABALHISTA", "ESTADUAL", "MUNICIPAL", "CONTRATO_SOCIAL", "ALVARA", "OUTRO"]
    numero: str | None = Field(default=None, max_length=60)
    emissao: date | None = None
    validade: date | None = None
    arquivo_nome: str = Field(min_length=3, max_length=150)
    arquivo_tipo: str | None = Field(default=None, max_length=80)
    conteudo_base64: str = Field(min_length=4)


@router.get("/cadastro")
def cadastro(ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    r = service.cadastro(db, ctx)
    db.commit()  # o perfil do fornecedor nasce na primeira leitura
    return r


@router.put("/cadastro")
def salvar_cadastro(dados: PerfilIn, ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    service.salvar_perfil(db, ctx, dados)
    db.commit()
    return service.cadastro(db, ctx)


@router.post("/cadastro/alteracoes", status_code=201)
def pedir_alteracao(dados: AlteracaoFornecedorIn, ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    from app.modules.portal_cliente import service as cliente
    if (dados.banco or dados.agencia or dados.conta) and not (dados.banco and dados.agencia and dados.conta):
        raise RegraNegocio("Dados bancários: informe banco, agência e conta")
    a = cliente.pedir_alteracao(db, ctx, dados.model_dump(exclude={"justificativa"}), dados.justificativa,
                                ("nome", "inscricao_estadual") + service.CAMPOS_BANCARIOS)
    db.commit()
    return {"id": a.id, "status": a.status}


@router.post("/documentos", status_code=201)
def enviar_documento(dados: DocumentoIn, ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    d = service.enviar_documento(db, ctx, dados, _base64(dados.conteudo_base64, "Arquivo"))
    db.commit()
    return service.visao_documento(d)


# ---- RFQs e propostas (ERP-0056, ERP-0057) ----------------------------------------------------------

class PropostaItemIn(BaseModel):
    requisicao_item_id: int
    preco_unitario: Decimal = Field(ge=0, max_digits=15, decimal_places=4)
    aliquota_ipi: Decimal = Field(default=Decimal(0), ge=0, le=100)
    aliquota_icms: Decimal = Field(default=Decimal(0), ge=0, le=100)


class PropostaIn(BaseModel):
    condicao_pagamento_id: int | None = None
    forma_pagamento: str = Field(min_length=2, max_length=40)
    prazo_entrega_dias: int = Field(ge=0, le=3650)
    valor_frete: Decimal = Field(default=Decimal(0), ge=0)
    validade: date
    moeda: str = Field(default="BRL", min_length=3, max_length=3)
    desconto_percentual: Decimal = Field(default=Decimal(0), ge=0, lt=100)
    condicoes_garantia: str | None = Field(default=None, max_length=255)
    arquivo_nome: str | None = Field(default=None, max_length=150)
    observacao: str | None = Field(default=None, max_length=200)
    itens: list[PropostaItemIn] = Field(min_length=1)


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=255)


class MensagemIn(BaseModel):
    conteudo: str = Field(min_length=2, max_length=2000)


@router.get("/rfqs")
def rfqs(ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    return service.rfqs(db, ctx)


@router.get("/rfqs/{id}")
def rfq(id: int, ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    r, c = _404(service.rfq_do_fornecedor, db, ctx, id)
    return service.visao_rfq(db, ctx, r, c)


@router.post("/rfqs/{id}/proposta", status_code=201)
def enviar_proposta(id: int, dados: PropostaIn, ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    r, c = _404(service.rfq_do_fornecedor, db, ctx, id)
    service.enviar_proposta(db, ctx, r, dados)
    db.commit()
    return service.visao_rfq(db, ctx, r, c)


@router.post("/rfqs/{id}/declinar")
def declinar(id: int, dados: MotivoIn, ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    r, c = _404(service.rfq_do_fornecedor, db, ctx, id)
    service.declinar(db, ctx, r, dados.motivo)
    db.commit()
    return service.visao_rfq(db, ctx, r, c)


@router.post("/rfqs/{id}/esclarecimentos", status_code=201)
def perguntar(id: int, dados: MensagemIn, ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    r, c = _404(service.rfq_do_fornecedor, db, ctx, id)
    if r.status not in ("ENVIADA", "EM_NEGOCIACAO"):
        raise RegraNegocio("RFQ encerrada: não recebe mais esclarecimentos")
    service.nova_mensagem(db, "RFQ", r.id, ctx.parceiro.id, "FORNECEDOR", ctx.conta.nome, dados.conteudo)
    db.commit()
    return service.mensagens(db, "RFQ", r.id, ctx.parceiro.id)


# ---- pedidos recebidos e entrega (ERP-0058, ERP-0059) -----------------------------------------------

class ConfirmacaoIn(BaseModel):
    confirmada: bool
    data_prometida: date | None = None
    responsavel: str | None = Field(default=None, max_length=120)
    observacao: str | None = Field(default=None, max_length=200)


class VolumeIn(BaseModel):
    identificador: str = Field(min_length=1, max_length=40)
    peso: Decimal = Field(gt=0)
    dimensoes: str | None = Field(default=None, max_length=40)
    conteudo: str | None = Field(default=None, max_length=200)


class AvisoIn(BaseModel):
    data_expedicao: date
    previsao_chegada: date
    transportadora: str = Field(min_length=2, max_length=120)
    chave_cte: str | None = Field(default=None, pattern=r"^\d{44}$")
    volumes: int = Field(ge=1, le=9999)
    peso_bruto: Decimal = Field(gt=0)
    numero_rastreio: str | None = Field(default=None, max_length=60)
    chave_nfe: str | None = Field(default=None, pattern=r"^\d{44}$")
    nota_xml: str | None = Field(default=None, max_length=2_000_000)
    itens_volume: list[VolumeIn] = []
    # V10-LOG-01: container/booking da carga (vira carga do container na logística) e previsão só estimada
    container_codigo: str | None = Field(default=None, pattern=r"^[A-Za-z]{4}\d{7}$")
    container_tipo: Literal["20DC", "40DC", "40HC", "20RF", "40RF"] | None = None
    booking: str | None = Field(default=None, max_length=40)
    previsao_estimada: bool = False


@router.get("/pedidos")
def pedidos(ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    return service.ordens(db, ctx)


@router.get("/pedidos/{id}")
def pedido(id: int, ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    return service.visao_oc(db, _404(service.oc_do_fornecedor, db, ctx, id))


@router.post("/pedidos/{id}/confirmar")
def confirmar(id: int, dados: ConfirmacaoIn, ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    o = _404(service.oc_do_fornecedor, db, ctx, id)
    service.confirmar_oc(db, ctx, o, dados)
    db.commit()
    return service.visao_oc(db, o)


@router.post("/pedidos/{id}/embarques", status_code=201)
def avisar_embarque(id: int, dados: AvisoIn, ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    o = _404(service.oc_do_fornecedor, db, ctx, id)
    a = service.avisar_embarque(db, ctx, o, dados)
    db.commit()
    return service.visao_aviso(a)


# ---- notas (ERP-0060) ---------------------------------------------------------------------------

class NotaItemIn(BaseModel):
    oc_item_id: int
    quantidade: Decimal = Field(gt=0)
    preco_unitario: Decimal = Field(ge=0)
    aliquota_ipi: Decimal = Field(default=Decimal(0), ge=0, le=100)
    aliquota_icms: Decimal = Field(default=Decimal(0), ge=0, le=100)


class NotaIn(BaseModel):
    ordem_id: int
    numero: int = Field(ge=1, le=999999999)
    serie: str = Field(default="1", pattern=r"^\d{1,3}$")
    chave: str = Field(pattern=r"^\d{44}$")
    emissao: date
    valor_frete: Decimal = Field(default=Decimal(0), ge=0)
    valor_total: Decimal = Field(gt=0)
    xml: str | None = Field(default=None, max_length=5_000_000)
    danfe_nome: str | None = Field(default=None, max_length=150)
    danfe_base64: str | None = None
    itens: list[NotaItemIn] = Field(min_length=1)


@router.get("/notas")
def notas(ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    return service.notas(db, ctx)


@router.post("/notas", status_code=201)
def enviar_nota(dados: NotaIn, ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    o = db.scalar(service._ocs(ctx).where(service.OrdemCompra.id == dados.ordem_id))
    if o is None:
        raise RegraNegocio("OC referenciada não encontrada para este fornecedor")
    danfe = _base64(dados.danfe_base64, "DANFE") if dados.danfe_base64 else None
    e = service.registrar_nota(db, ctx, o, dados, danfe)
    db.commit()
    from app.modules.compras.models import NotaFornecedor
    return service.visao_nota(db, db.get(NotaFornecedor, e.nota_id))


@router.get("/notas/{id}/xml")
def xml_nota(id: int, ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    n = _404(service.nota_do_fornecedor, db, ctx, id)
    e = db.scalar(select(NotaEnviada).where(NotaEnviada.nota_id == n.id))
    if e is None or not e.xml:
        raise HTTPException(404, "Nota sem XML enviado pelo portal")
    return Response(e.xml, media_type="application/xml",
                    headers={"Content-Disposition": f'attachment; filename="{n.chave or n.numero}.xml"'})


@router.get("/notas/{id}/danfe")
def danfe_nota(id: int, ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    n = _404(service.nota_do_fornecedor, db, ctx, id)
    e = db.scalar(select(NotaEnviada).where(NotaEnviada.nota_id == n.id))
    if e is None or not e.danfe:
        raise HTTPException(404, "Nota sem DANFE enviado pelo portal")
    return Response(e.danfe, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{e.danfe_nome or "danfe.pdf"}"'})


# ---- ocorrências (ERP-0061) ---------------------------------------------------------------------

class OcorrenciaIn(BaseModel):
    ordem_id: int
    tipo: Literal["ATRASO", "FALTA", "AVARIA", "QUALIDADE", "DOCUMENTO", "OUTRO"]
    descricao: str = Field(min_length=10, max_length=2000)
    data_ocorrencia: date
    proposta_solucao: str | None = Field(default=None, max_length=1000)
    responsavel_resolucao: str | None = Field(default=None, max_length=120)
    prazo: date | None = None
    fotos: list[str] = Field(default=[], max_length=5)


def _minha_ocorrencia(db: Session, ctx: ContextoPortal, id: int) -> OcorrenciaFornecimento:
    oc = db.get(OcorrenciaFornecimento, id)
    if oc is None or oc.parceiro_id != ctx.parceiro.id:
        raise HTTPException(404, "Ocorrência não encontrada")
    return oc


@router.get("/ocorrencias")
def ocorrencias(ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    return [service.visao_ocorrencia(db, o) for o in db.scalars(
        select(OcorrenciaFornecimento).where(OcorrenciaFornecimento.parceiro_id == ctx.parceiro.id)
        .order_by(OcorrenciaFornecimento.id.desc()))]


@router.post("/ocorrencias", status_code=201)
def abrir_ocorrencia(dados: OcorrenciaIn, ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    o = db.scalar(service._ocs(ctx).where(service.OrdemCompra.id == dados.ordem_id))
    if o is None:
        raise RegraNegocio("Pedido não encontrado para este fornecedor")
    oc = service.abrir_ocorrencia(db, ctx, o, dados)
    db.commit()
    return service.visao_ocorrencia(db, oc)


@router.post("/ocorrencias/{id}/mensagens", status_code=201)
def mensagem_ocorrencia(id: int, dados: MensagemIn, ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    oc = _minha_ocorrencia(db, ctx, id)
    if oc.status == "RESOLVIDA":
        raise RegraNegocio("Ocorrência resolvida: abra uma nova")
    service.nova_mensagem(db, "OCORRENCIA", oc.id, ctx.parceiro.id, "FORNECEDOR", ctx.conta.nome, dados.conteudo)
    db.commit()
    return service.visao_ocorrencia(db, oc)


# ---- pagamentos (ERP-0062) ------------------------------------------------------------------------

@router.get("/pagamentos")
def pagamentos(ctx: ContextoPortal = Depends(FOR), db: Session = Depends(get_db)):
    return service.pagamentos(db, ctx)


# =====================================================================================================
# Retaguarda
# =====================================================================================================

class DecisaoIn(BaseModel):
    aprovar: bool
    motivo: str | None = Field(default=None, max_length=255)


class SolucaoIn(BaseModel):
    solucao: str = Field(min_length=5, max_length=1000)


def _do_parceiro_da_coligada(db: Session, ctx: Contexto, parceiro_id: int) -> None:
    if not db.scalar(select(ContaPortal.id).where(ContaPortal.parceiro_id == parceiro_id,
                                                  ContaPortal.coligada_id == ctx.coligada.id)):
        raise HTTPException(404, "Registro não encontrado")


@interno.get("/documentos")
def documentos(status: str = "PENDENTE", ctx: Contexto = Depends(perm(RET, "consultar")), db: Session = Depends(get_db)):
    from app.modules.cadastros.models import Parceiro
    st = select(DocumentoEnviado, Parceiro).join(Parceiro, Parceiro.id == DocumentoEnviado.parceiro_id).join(
        ContaPortal, ContaPortal.id == DocumentoEnviado.conta_id).where(ContaPortal.coligada_id == ctx.coligada.id)
    if status != "TODOS":
        st = st.where(DocumentoEnviado.status == status)
    return [{**service.visao_documento(d), "fornecedor": p.nome, "parceiro_id": p.id}
            for d, p in db.execute(st.order_by(DocumentoEnviado.id.desc()))]


@interno.get("/documentos/{id}/arquivo")
def arquivo_documento(id: int, ctx: Contexto = Depends(perm(RET, "consultar")), db: Session = Depends(get_db)):
    d = db.get(DocumentoEnviado, id)
    if d is None:
        raise HTTPException(404, "Documento não encontrado")
    _do_parceiro_da_coligada(db, ctx, d.parceiro_id)
    return Response(d.arquivo, media_type=d.arquivo_tipo, headers={
        "Content-Disposition": f'attachment; filename="{d.arquivo_nome}"', "X-Content-Type-Options": "nosniff"})


@interno.post("/documentos/{id}/decidir")
def decidir_documento(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(RET, "aprovar")),
                      db: Session = Depends(get_db)):
    d = db.get(DocumentoEnviado, id)
    if d is None:
        raise HTTPException(404, "Documento não encontrado")
    _do_parceiro_da_coligada(db, ctx, d.parceiro_id)
    service.decidir_documento(db, d, dados.aprovar, dados.motivo, ctx.usuario.id)
    db.commit()
    return service.visao_documento(d)


@interno.get("/mensagens")
def mensagens_pendentes(ctx: Contexto = Depends(perm(RET, "consultar")), db: Session = Depends(get_db)):
    """Esclarecimentos de RFQ ainda sem resposta da empresa (a última mensagem é do fornecedor)."""
    from app.modules.cadastros.models import Parceiro
    st = select(MensagemPortal).where(MensagemPortal.contexto == "RFQ").order_by(MensagemPortal.id)
    ultimas: dict[tuple, MensagemPortal] = {}
    for m in db.scalars(st):
        ultimas[(m.referencia_id, m.parceiro_id)] = m
    saida = []
    for (rfq_id, parceiro_id), m in ultimas.items():
        if not db.scalar(select(ContaPortal.id).where(ContaPortal.parceiro_id == parceiro_id,
                                                      ContaPortal.coligada_id == ctx.coligada.id)):
            continue
        p = db.get(Parceiro, parceiro_id)
        saida.append({"rfq_id": rfq_id, "parceiro_id": parceiro_id, "fornecedor": p.nome if p else None,
                      "aguardando_resposta": m.autor == "FORNECEDOR", "ultima": m.conteudo, "data": m.data,
                      "mensagens": service.mensagens(db, "RFQ", rfq_id, parceiro_id)})
    return saida


class RespostaRfqIn(BaseModel):
    parceiro_id: int
    conteudo: str = Field(min_length=2, max_length=2000)


@interno.post("/rfqs/{id}/esclarecimentos", status_code=201)
def responder_esclarecimento(id: int, dados: RespostaRfqIn, ctx: Contexto = Depends(perm(RET, "responder")),
                             db: Session = Depends(get_db)):
    from app.modules.compras.models import Rfq, RfqConvidado
    from app.modules.core.models import Filial
    r = db.get(Rfq, id)
    filial = db.get(Filial, r.filial_id) if r else None
    if r is None or filial.coligada_id != ctx.coligada.id or not db.scalar(select(RfqConvidado.id).where(
            RfqConvidado.rfq_id == id, RfqConvidado.fornecedor_id == dados.parceiro_id)):
        raise HTTPException(404, "RFQ ou convidado não encontrado")
    service.nova_mensagem(db, "RFQ", id, dados.parceiro_id, "EMPRESA", ctx.usuario.nome, dados.conteudo)
    db.commit()
    return service.mensagens(db, "RFQ", id, dados.parceiro_id)


def _ocorrencia(db: Session, ctx: Contexto, id: int) -> OcorrenciaFornecimento:
    oc = db.get(OcorrenciaFornecimento, id)
    if oc is None or oc.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Ocorrência não encontrada")
    return oc


@interno.get("/ocorrencias")
def ocorrencias_internas(status: str | None = None, ctx: Contexto = Depends(perm(RET, "consultar")),
                         db: Session = Depends(get_db)):
    st = select(OcorrenciaFornecimento).where(OcorrenciaFornecimento.coligada_id == ctx.coligada.id)
    if status:
        st = st.where(OcorrenciaFornecimento.status == status)
    return [service.visao_ocorrencia(db, o) for o in db.scalars(st.order_by(OcorrenciaFornecimento.id.desc()))]


@interno.post("/ocorrencias/{id}/mensagens", status_code=201)
def responder_ocorrencia(id: int, dados: MensagemIn, ctx: Contexto = Depends(perm(RET, "responder")),
                         db: Session = Depends(get_db)):
    oc = _ocorrencia(db, ctx, id)
    if oc.status == "RESOLVIDA":
        raise RegraNegocio("Ocorrência já resolvida")
    service.nova_mensagem(db, "OCORRENCIA", oc.id, oc.parceiro_id, "EMPRESA", ctx.usuario.nome, dados.conteudo)
    oc.status = "EM_ANALISE"
    db.commit()
    return service.visao_ocorrencia(db, oc)


@interno.post("/ocorrencias/{id}/resolver")
def resolver_ocorrencia(id: int, dados: SolucaoIn, ctx: Contexto = Depends(perm(RET, "responder")),
                        db: Session = Depends(get_db)):
    oc = service.resolver_ocorrencia(db, _ocorrencia(db, ctx, id), dados.solucao)
    db.commit()
    return service.visao_ocorrencia(db, oc)
