"""Rotas do portal do cliente (`/api/portal-cliente`, credencial externa) e da retaguarda dos portais (`/api/portais`).

`publico` não exige credencial (login, ativação do convite e autocadastro); `router` exige a sessão do portal do
cliente (escopo `PORTAL_CLIENTE`); `interno` são as rotas dos usuários internos, com permissão por recurso.
"""
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.portal_cliente import contas, pagamentos, service
from app.modules.portal_cliente.contas import ContextoPortal, exigir_portal
from app.modules.portal_cliente.models import (AlteracaoCadastro, AvaliacaoPortal, ContaPortal, Cupom, DevolucaoPortal,
                                               GatewayPagamento, PagamentoPortal, PedidoPortal, PreCadastro)
from app.modules.seguranca.service import Contexto, perm
from app.security import agora

publico = APIRouter(prefix="/portal-cliente", tags=["Portal do cliente (acesso)"])
router = APIRouter(prefix="/portal-cliente", tags=["Portal do cliente"])
interno = APIRouter(prefix="/portais", tags=["Retaguarda dos portais"])
CLI = exigir_portal("CLIENTE")
CONTAS, RET, GATEWAY = "PTL_CONTAS", "PTL_CLIENTE", "PTL_PAGAMENTOS"
EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


def _ip(request: Request) -> str | None:
    from app.limite_login import ip_cliente
    return ip_cliente(request)


def _404(f, *args):
    try:
        return f(*args)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from None


# ---- acesso (público) ---------------------------------------------------------------------------

class AtivarIn(BaseModel):
    token: str = Field(min_length=20, max_length=100)
    senha: str = Field(min_length=1, max_length=128)
    aceito_termos: bool = False


class PreCadastroIn(BaseModel):
    tipo_pessoa: Literal["F", "J"]
    nome: str = Field(min_length=3, max_length=150)
    cpf_cnpj: str = Field(min_length=11, max_length=18)
    email: str = Field(max_length=160, pattern=EMAIL)
    telefone: str | None = Field(default=None, max_length=30)
    inscricao_estadual: str | None = Field(default=None, max_length=20)
    cep: str | None = Field(default=None, max_length=9)
    logradouro: str = Field(min_length=3, max_length=150)
    numero: str | None = Field(default=None, max_length=20)
    complemento: str | None = Field(default=None, max_length=80)
    bairro: str | None = Field(default=None, max_length=80)
    cidade: str = Field(min_length=2, max_length=80)
    uf: str = Field(min_length=2, max_length=2)
    codigo_ibge: str | None = Field(default=None, max_length=7)
    termos_aceitos: bool
    consentimento_marketing: bool = False

    @field_validator("uf")
    @classmethod
    def _uf(cls, v):
        return v.upper()


@publico.post("/auth/login")
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    r = contas.login(db, "CLIENTE", form.username, form.password, _ip(request))
    db.commit()
    return r


@publico.post("/auth/ativar")
def ativar(dados: AtivarIn, db: Session = Depends(get_db)):
    conta = contas.ativar(db, "CLIENTE", dados.token, dados.senha, dados.aceito_termos)
    db.commit()
    return {"email": conta.email, "status": conta.status}


@publico.post("/auth/cadastro", status_code=201)
def autocadastro(dados: PreCadastroIn, request: Request, db: Session = Depends(get_db)):
    """Onboarding (ERP-0292): o cliente se cadastra; a empresa analisa e libera o acesso por convite."""
    if not dados.termos_aceitos:
        raise RegraNegocio("É preciso aceitar os termos de uso e a política de privacidade")
    pc = PreCadastro(**dados.model_dump(exclude={"termos_aceitos"}), termos_aceitos_em=agora(), ip=_ip(request),
                     status="PENDENTE")
    pc.email = str(dados.email)
    pc.cep = (dados.cep or "").replace("-", "") or None
    service.validar_pre_cadastro(db, pc)
    db.add(pc)
    db.commit()
    return {"id": pc.id, "status": pc.status,
            "mensagem": "Cadastro recebido. Você receberá o convite de acesso depois da análise."}


@router.post("/auth/logout", status_code=204)
def logout(ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    ctx.sessao.revogada = True
    db.commit()


@router.get("/auth/me")
def me(ctx: ContextoPortal = Depends(CLI)):
    return {"conta": {"id": ctx.conta.id, "nome": ctx.conta.nome, "email": ctx.conta.email},
            "parceiro": {"id": ctx.parceiro.id, "nome": ctx.parceiro.nome, "documento": ctx.parceiro.cpf_cnpj},
            "empresa": ctx.coligada.razao_social}


# ---- área, cadastro (ERP-0291, ERP-0292) ------------------------------------------------------------

@router.get("/area")
def area(ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    r = service.area(db, ctx)
    db.commit()  # a configuração padrão do portal nasce na primeira leitura
    return r


@router.get("/cadastro")
def ver_cadastro(ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    return service.cadastro(db, ctx)


class ContatoIn(BaseModel):
    email: str | None = Field(default=None, max_length=160, pattern=EMAIL)
    telefone: str | None = Field(default=None, max_length=30)
    consentimento_marketing: bool | None = None


@router.put("/cadastro")
def alterar_contato(dados: ContatoIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    """Contato e consentimento valem na hora; dados fiscais passam por análise (`/cadastro/alteracoes`)."""
    if dados.email:
        ctx.parceiro.email = str(dados.email)
    if dados.telefone is not None:
        ctx.parceiro.telefone = dados.telefone or None
    if dados.consentimento_marketing is not None:
        ctx.conta.consentimento_marketing = dados.consentimento_marketing
    db.commit()
    return service.cadastro(db, ctx)


class EnderecoIn(BaseModel):
    tipo: Literal["ENTREGA", "COBRANCA"] = "ENTREGA"
    descricao: str | None = Field(default=None, max_length=80)
    cep: str | None = Field(default=None, max_length=8, pattern=r"^\d{8}$")
    logradouro: str = Field(min_length=3, max_length=150)
    numero: str | None = Field(default=None, max_length=20)
    complemento: str | None = Field(default=None, max_length=80)
    bairro: str | None = Field(default=None, max_length=80)
    cidade: str = Field(min_length=2, max_length=80)
    uf: str = Field(min_length=2, max_length=2)
    codigo_ibge: str | None = Field(default=None, max_length=7)
    principal: bool = False

    @field_validator("uf")
    @classmethod
    def _uf(cls, v):
        return v.upper()


@router.post("/cadastro/enderecos", status_code=201)
def incluir_endereco(dados: EnderecoIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    e = service.salvar_endereco(db, ctx, dados)
    db.commit()
    return {"id": e.id}


@router.put("/cadastro/enderecos/{id}")
def alterar_endereco(id: int, dados: EnderecoIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    e = _404(service.salvar_endereco, db, ctx, dados, id)
    db.commit()
    return {"id": e.id}


@router.delete("/cadastro/enderecos/{id}", status_code=204)
def remover_endereco(id: int, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    from app.modules.cadastros.mestres_models import EnderecoParceiro
    e = db.get(EnderecoParceiro, id)
    if e is None or e.parceiro_id != ctx.parceiro.id or not e.ativo or e.tipo not in ("ENTREGA", "COBRANCA"):
        raise HTTPException(404, "Endereço não encontrado")
    e.ativo, e.principal = False, False  # endereço usado em pedido não se apaga: inativa
    db.commit()


class AlteracaoClienteIn(BaseModel):
    nome: str | None = Field(default=None, min_length=3, max_length=150)
    inscricao_estadual: str | None = Field(default=None, max_length=20)
    cep: str | None = Field(default=None, pattern=r"^\d{8}$")
    logradouro: str | None = Field(default=None, max_length=150)
    numero: str | None = Field(default=None, max_length=20)
    complemento: str | None = Field(default=None, max_length=80)
    bairro: str | None = Field(default=None, max_length=80)
    cidade: str | None = Field(default=None, max_length=80)
    uf: str | None = Field(default=None, min_length=2, max_length=2)
    codigo_ibge: str | None = Field(default=None, max_length=7)
    justificativa: str | None = Field(default=None, max_length=255)


@router.post("/cadastro/alteracoes", status_code=201)
def pedir_alteracao(dados: AlteracaoClienteIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    a = service.pedir_alteracao(db, ctx, dados.model_dump(exclude={"justificativa"}), dados.justificativa,
                                service.CAMPOS_FISCAIS)
    db.commit()
    return {"id": a.id, "status": a.status}


# ---- catálogo e produto (ERP-0293, ERP-0294) -------------------------------------------------------

@router.get("/catalogo")
def catalogo(categoria_id: int | None = None, busca: str | None = None, marca_id: int | None = None,
             ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    r = service.catalogo(db, ctx, categoria_id, busca, marca_id)
    db.commit()
    return r


@router.get("/catalogo/{id}")
def produto(id: int, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    try:
        r = service.produto_detalhe(db, ctx, id)
    except RegraNegocio as exc:
        raise HTTPException(404, str(exc)) from None
    db.commit()
    return r


@router.get("/catalogo/{id}/imagem")
def imagem(id: int, imagem_id: int | None = None, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    try:
        img = service.imagem(db, ctx, id, imagem_id)
    except RegraNegocio as exc:
        raise HTTPException(404, str(exc)) from None
    from app.download_seguro import tipo_seguro  # claude-2 — pentest PT13
    return Response(img.conteudo, media_type=tipo_seguro(img.tipo), headers={"Cache-Control": "private, max-age=600",
                                                                            "X-Content-Type-Options": "nosniff"})


# ---- carrinho e checkout (ERP-0295, ERP-0296) -----------------------------------------------------

class ItemCarrinhoIn(BaseModel):
    produto_id: int
    quantidade: Decimal = Field(gt=0, max_digits=15, decimal_places=4)


class QuantidadeIn(BaseModel):
    quantidade: Decimal = Field(ge=0, max_digits=15, decimal_places=4)


class CupomIn(BaseModel):
    codigo: str | None = Field(default=None, max_length=20)


class EntregaCarrinhoIn(BaseModel):
    endereco_entrega_id: int | None = None


@router.get("/carrinho")
def carrinho(ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    r = service.resumo_carrinho(db, ctx)
    db.commit()
    return r


@router.post("/carrinho/itens", status_code=201)
def incluir_no_carrinho(dados: ItemCarrinhoIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    c = service.incluir_item(db, ctx, dados.produto_id, dados.quantidade)
    db.commit()
    return service.resumo_carrinho(db, ctx, c)


@router.put("/carrinho/itens/{id}")
def alterar_no_carrinho(id: int, dados: QuantidadeIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    c = service.alterar_item(db, ctx, id, dados.quantidade)
    db.commit()
    return service.resumo_carrinho(db, ctx, c)


@router.delete("/carrinho/itens/{id}", status_code=204)
def remover_do_carrinho(id: int, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    try:
        service.alterar_item(db, ctx, id, Decimal(0))
    except RegraNegocio as exc:
        raise HTTPException(404, str(exc)) from None
    db.commit()


@router.post("/carrinho/cupom")
def cupom(dados: CupomIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    c = service.aplicar_cupom(db, ctx, dados.codigo)
    db.commit()
    return service.resumo_carrinho(db, ctx, c)


@router.post("/carrinho/entrega")
def endereco_do_carrinho(dados: EntregaCarrinhoIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    c = service.carrinho_aberto(db, ctx)
    c.endereco_entrega_id = dados.endereco_entrega_id
    r = service.resumo_carrinho(db, ctx, c)  # valida o endereço antes de gravar
    db.commit()
    return r


@router.get("/checkout/condicoes")
def condicoes(ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    r = [{"id": c.id, "codigo": c.codigo, "descricao": c.descricao, "dias": c.dias}
         for c in service.condicoes_checkout(db, ctx)]
    db.commit()
    return r


class CheckoutIn(BaseModel):
    endereco_entrega_id: int | None = None
    condicao_pagamento_id: int
    forma_pagamento: Literal["BOLETO", "PIX", "CARTAO"]
    token_pagamento: str | None = Field(default=None, max_length=120)
    bandeira: str | None = Field(default=None, max_length=20)  # payment_method_id do Mercado Pago (visa, master...)
    parcelas: int = Field(default=1, ge=1, le=12)
    termos_aceitos: bool = False
    observacao: str | None = Field(default=None, max_length=500)


@router.get("/checkout/meios")
def meios_pagamento(ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    """Meios oferecidos no checkout: sem gateway configurado, o cartão não aparece."""
    r = pagamentos.meios(db, ctx.coligada.id)
    db.commit()
    return r


@router.post("/checkout", status_code=201)
def checkout(dados: CheckoutIn, request: Request, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    p = service.checkout(db, ctx, dados, _ip(request))
    db.commit()
    from app.modules.movimentos.models import Movimento
    return {"id": p.id, "movimento_id": p.movimento_id, "pedido": db.get(Movimento, p.movimento_id).numero,
            "valor_final": p.valor_final, "antifraude": p.antifraude, "status_pagamento": p.status_pagamento,
            "forma_pagamento": p.forma_pagamento, "pagamento": pagamentos.visao(db, pagamentos.do_pedido(db, p.id))}


@publico.post("/pagamentos/webhook/{gateway_id}")
async def webhook_gateway(gateway_id: int, request: Request, db: Session = Depends(get_db)):
    """Aviso do gateway de cartão (Mercado Pago ou Asaas). Assinatura/segredo validados; o estado é relido na API."""
    import json
    g = db.get(GatewayPagamento, gateway_id)
    if g is None or not g.ativo:
        raise HTTPException(404, "Gateway não encontrado")
    bruto = await request.body()
    try:
        corpo = json.loads(bruto or b"{}")
    except ValueError:
        raise RegraNegocio("Corpo do aviso não é JSON") from None
    if not isinstance(corpo, dict):
        raise RegraNegocio("Corpo do aviso inválido")
    r = pagamentos.webhook(db, g, {k.lower(): v for k, v in request.headers.items()}, dict(request.query_params), corpo)
    db.commit()
    return r


# ---- pedidos, notas, pagamentos (ERP-0297, ERP-0299) ------------------------------------------------

@router.get("/pedidos")
def pedidos(ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    return service.pedidos(db, ctx)


@router.get("/pedidos/{id}")
def pedido(id: int, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    m = _404(service.movimento_do_cliente, db, ctx, id)
    if m.tipo.tipo_destino_id is None:
        raise HTTPException(404, "Pedido não encontrado")
    return service.visao_pedido(db, ctx, m)


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=255)


@router.post("/pedidos/{id}/cancelar")
def cancelar_pedido(id: int, dados: MotivoIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    m = _404(service.movimento_do_cliente, db, ctx, id)
    service.cancelar_pedido(db, ctx, m, dados.motivo)
    db.commit()
    return service.visao_pedido(db, ctx, m)


@router.get("/notas")
def notas(ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    return service.notas(db, ctx)


def _nota_do_cliente(db: Session, ctx: ContextoPortal, id: int):
    m = _404(service.movimento_do_cliente, db, ctx, id)
    if m.tipo.efeito_fiscal != "SAIDA" or m.status != "CONCLUIDO" or not m.chave_acesso:
        raise HTTPException(404, "Nota fiscal não encontrada")
    return m


@router.get("/notas/{id}/xml")
def xml_nota(id: int, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    m = _nota_do_cliente(db, ctx, id)
    conteudo = m.xml_autorizado or m.xml_nfe
    if not conteudo:
        raise HTTPException(404, "Nota sem XML")
    sufixo = "procNFe" if m.xml_autorizado else "nfe"
    return Response(conteudo, media_type="application/xml",
                    headers={"Content-Disposition": f'attachment; filename="{m.chave_acesso}-{sufixo}.xml"'})


@router.get("/notas/{id}/danfe")
def danfe(id: int, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    from app.modules.core.models import Filial
    from app.modules.fiscal import danfe as gerador
    from app.modules.fiscal.models import EventoNFe
    m = _nota_do_cliente(db, ctx, id)
    cce = db.scalars(select(EventoNFe).where(EventoNFe.chave == m.chave_acesso, EventoNFe.tipo_evento == "110110")
                     .order_by(EventoNFe.sequencia)).all()
    pdf = gerador.gerar(m, db.get(Filial, m.filial_id), list(cce))
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="danfe-{m.numero}.pdf"'})


@router.get("/titulos")
def titulos(situacao: Literal["ABERTOS", "PAGOS", "TODOS"] = "ABERTOS", ctx: ContextoPortal = Depends(CLI),
            db: Session = Depends(get_db)):
    return {"titulos": service.titulos(db, ctx, situacao), "creditos_disponiveis": service.creditos(db, ctx)}


@router.post("/titulos/{id}/segunda-via")
def segunda_via(id: int, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    t = _404(service.titulo_do_cliente, db, ctx, id)
    r = service.segunda_via(db, ctx, t)
    db.commit()
    return r


@router.post("/titulos/{id}/pix")
def pix(id: int, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    t = _404(service.titulo_do_cliente, db, ctx, id)
    r = service.pix(db, ctx, t)
    db.commit()
    return r


# ---- entregas (ERP-0300) ------------------------------------------------------------------------

class ReagendarIn(BaseModel):
    data: date
    motivo: str = Field(min_length=5, max_length=255)


@router.get("/entregas")
def entregas(ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    return service.entregas(db, ctx)


@router.get("/entregas/{id}")
def entrega(id: int, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    p, o = _404(service.entrega_do_cliente, db, ctx, id)
    return service.visao_entrega(db, p, o)


@router.post("/entregas/{id}/reagendar", status_code=201)
def reagendar(id: int, dados: ReagendarIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    p, o = _404(service.entrega_do_cliente, db, ctx, id)
    c = service.reagendar_entrega(db, ctx, p, o, dados.data, dados.motivo)
    db.commit()
    return {"chamado_id": c.id, "codigo": c.numero}


# ---- chamados (ERP-0290) ------------------------------------------------------------------------

class ChamadoIn(BaseModel):
    assunto: str = Field(min_length=3, max_length=120)
    descricao: str = Field(min_length=5, max_length=4000)
    contato: str | None = Field(default=None, max_length=120)
    produto_id: int | None = None
    numero_serie: str | None = Field(default=None, max_length=60)
    nf_origem_id: int | None = None
    prioridade: Literal["CRITICA", "ALTA", "MEDIA", "BAIXA"] = "MEDIA"
    foto: str | None = Field(default=None, max_length=500)


class TextoIn(BaseModel):
    texto: str = Field(min_length=2, max_length=500)


class SolucaoIn(BaseModel):
    aceita: bool
    observacao: str | None = Field(default=None, max_length=500)


@router.get("/chamados")
def chamados(ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    return service.chamados(db, ctx)


@router.post("/chamados", status_code=201)
def abrir_chamado(dados: ChamadoIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    try:
        c = service.abrir_chamado(db, ctx, dados.model_dump())
    except LookupError as exc:
        raise RegraNegocio(str(exc)) from None
    db.commit()
    return service.visao_chamado(db, c)


@router.get("/chamados/{id}")
def chamado(id: int, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    return service.visao_chamado(db, _404(service.chamado_do_cliente, db, ctx, id))


@router.post("/chamados/{id}/mensagens", status_code=201)
def responder(id: int, dados: TextoIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    c = _404(service.chamado_do_cliente, db, ctx, id)
    service.responder_chamado(db, ctx, c, dados.texto)
    db.commit()
    return service.visao_chamado(db, c)


@router.post("/chamados/{id}/solucao")
def solucao(id: int, dados: SolucaoIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    c = _404(service.chamado_do_cliente, db, ctx, id)
    service.confirmar_solucao(db, c, dados.aceita, dados.observacao)
    db.commit()
    return service.visao_chamado(db, c)


# ---- devoluções (ERP-0298) --------------------------------------------------------------------

class ItemDevolucaoIn(BaseModel):
    movimento_item_id: int
    quantidade: Decimal = Field(gt=0, max_digits=15, decimal_places=4)
    motivo: str | None = Field(default=None, max_length=255)


class DevolucaoIn(BaseModel):
    movimento_id: int
    condicao_produto: Literal["LACRADO", "ABERTO", "USADO", "AVARIADO"]
    forma_reembolso: Literal["CREDITO", "ESTORNO", "TROCA"]
    motivo: str = Field(min_length=10, max_length=500)
    fotos: list[str] = Field(default=[], max_length=5)
    itens: list[ItemDevolucaoIn] = Field(min_length=1)

    @field_validator("fotos")
    @classmethod
    def _fotos(cls, v):
        if any(len(f) > 500 for f in v):
            raise ValueError("Informe o endereço (URL) de cada foto, até 500 caracteres")
        return v


def _minha_devolucao(db: Session, ctx: ContextoPortal, id: int) -> DevolucaoPortal:
    d = db.get(DevolucaoPortal, id)
    if d is None or d.parceiro_id != ctx.parceiro.id:
        raise HTTPException(404, "Devolução não encontrada")
    return d


@router.get("/devolucoes")
def devolucoes(ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    return [service.visao_devolucao(db, d) for d in db.scalars(
        select(DevolucaoPortal).where(DevolucaoPortal.parceiro_id == ctx.parceiro.id).order_by(DevolucaoPortal.id.desc()))]


@router.post("/devolucoes", status_code=201)
def solicitar_devolucao(dados: DevolucaoIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    try:
        d = service.solicitar_devolucao(db, ctx, dados)
    except LookupError as exc:
        raise RegraNegocio(str(exc)) from None
    db.commit()
    return service.visao_devolucao(db, d)


@router.post("/devolucoes/{id}/cancelar")
def cancelar_devolucao(id: int, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    d = service.cancelar_devolucao(db, _minha_devolucao(db, ctx, id))
    db.commit()
    return service.visao_devolucao(db, d)


# ---- avaliações (ERP-0301) --------------------------------------------------------------------

class AvaliacaoIn(BaseModel):
    movimento_id: int | None = None
    chamado_id: int | None = None
    nota: int = Field(ge=1, le=5)
    comentario: str | None = Field(default=None, max_length=1000)
    categoria_problema: Literal["PRODUTO", "ENTREGA", "ATENDIMENTO", "COBRANCA", "OUTRO"] | None = None
    contato_preferido: Literal["EMAIL", "TELEFONE", "WHATSAPP"] = "EMAIL"


class MensagemIn(BaseModel):
    mensagem: str = Field(min_length=2, max_length=1000)


@router.get("/avaliacoes")
def avaliacoes(ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    return [service.visao_avaliacao(db, a) for a in db.scalars(
        select(AvaliacaoPortal).where(AvaliacaoPortal.conta_id == ctx.conta.id).order_by(AvaliacaoPortal.id.desc()))]


@router.post("/avaliacoes", status_code=201)
def avaliar(dados: AvaliacaoIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    try:
        a = service.avaliar(db, ctx, dados)
    except LookupError as exc:
        raise RegraNegocio(str(exc)) from None
    db.commit()
    return service.visao_avaliacao(db, a)


@router.post("/avaliacoes/{id}/respostas", status_code=201)
def comentar_avaliacao(id: int, dados: MensagemIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    a = db.get(AvaliacaoPortal, id)
    if a is None or a.conta_id != ctx.conta.id:
        raise HTTPException(404, "Avaliação não encontrada")
    service.responder_avaliacao(db, a, "CLIENTE", ctx.conta.nome, dados.mensagem)
    db.commit()
    return service.visao_avaliacao(db, a)


# =====================================================================================================
# Retaguarda (usuários internos, com permissão)
# =====================================================================================================

class ContaIn(BaseModel):
    tipo: Literal["CLIENTE", "FORNECEDOR"]
    parceiro_id: int
    filial_id: int
    nome: str = Field(min_length=3, max_length=120)
    email: str = Field(max_length=160, pattern=EMAIL)


class ContaAlterarIn(BaseModel):
    filial_id: int
    nome: str = Field(min_length=3, max_length=120)


class BloqueioIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=255)


def _conta(db: Session, ctx: Contexto, id: int) -> ContaPortal:
    c = db.get(ContaPortal, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Conta não encontrada")
    return c


def _com_convite(db, c: ContaPortal, token: str) -> dict:
    return {**contas.visao_conta(db, c), "convite": {"token": token, "link": contas.link_convite(c, token),
                                                     "expira": c.convite_expira}}


@interno.get("/contas")
def listar_contas(tipo: Literal["CLIENTE", "FORNECEDOR"] | None = None, ctx: Contexto = Depends(perm(CONTAS, "consultar")),
                  db: Session = Depends(get_db)):
    st = select(ContaPortal).where(ContaPortal.coligada_id == ctx.coligada.id)
    if tipo:
        st = st.where(ContaPortal.tipo == tipo)
    return [contas.visao_conta(db, c) for c in db.scalars(st.order_by(ContaPortal.nome))]


@interno.get("/contas/{id}")
def ver_conta(id: int, ctx: Contexto = Depends(perm(CONTAS, "consultar")), db: Session = Depends(get_db)):
    return contas.visao_conta(db, _conta(db, ctx, id))


@interno.post("/contas", status_code=201)
def convidar(dados: ContaIn, ctx: Contexto = Depends(perm(CONTAS, "incluir")), db: Session = Depends(get_db)):
    c = ContaPortal(**dados.model_dump(), coligada_id=ctx.coligada.id)
    c.email = str(dados.email)
    token = contas.criar_conta(db, c, ctx.usuario.id)
    db.commit()
    return _com_convite(db, c, token)


@interno.put("/contas/{id}")
def alterar_conta(id: int, dados: ContaAlterarIn, ctx: Contexto = Depends(perm(CONTAS, "alterar")),
                  db: Session = Depends(get_db)):
    c = _conta(db, ctx, id)
    contas.validar_filial(db, dados.filial_id, ctx.coligada.id)
    c.filial_id, c.nome = dados.filial_id, dados.nome
    db.commit()
    return contas.visao_conta(db, c)


@interno.post("/contas/{id}/bloquear")
def bloquear(id: int, dados: BloqueioIn, ctx: Contexto = Depends(perm(CONTAS, "bloquear")), db: Session = Depends(get_db)):
    c = contas.bloquear(db, _conta(db, ctx, id), dados.motivo)
    db.commit()
    return contas.visao_conta(db, c)


@interno.post("/contas/{id}/desbloquear")
def desbloquear(id: int, ctx: Contexto = Depends(perm(CONTAS, "bloquear")), db: Session = Depends(get_db)):
    c = contas.desbloquear(db, _conta(db, ctx, id))
    db.commit()
    return contas.visao_conta(db, c)


@interno.post("/contas/{id}/redefinir")
def redefinir(id: int, ctx: Contexto = Depends(perm(CONTAS, "redefinir")), db: Session = Depends(get_db)):
    c = _conta(db, ctx, id)
    token = contas.redefinir(db, c)
    db.commit()
    return _com_convite(db, c, token)


# ---- autocadastro e alterações cadastrais -------------------------------------------------------

class AprovarPreCadastroIn(BaseModel):
    aprovar: bool
    filial_id: int | None = None
    motivo: str | None = Field(default=None, max_length=255)


class DecisaoIn(BaseModel):
    aprovar: bool
    motivo: str | None = Field(default=None, max_length=255)


@interno.get("/pre-cadastros")
def pre_cadastros(status: str = "PENDENTE", ctx: Contexto = Depends(perm(CONTAS, "consultar")),
                  db: Session = Depends(get_db)):
    st = select(PreCadastro).order_by(PreCadastro.id.desc())
    if status != "TODOS":
        st = st.where(PreCadastro.status == status)
    return [{c.name: getattr(p, c.name) for c in PreCadastro.__table__.columns if c.name != "ip"} for p in db.scalars(st)]


@interno.post("/pre-cadastros/{id}/decidir")
def decidir_pre_cadastro(id: int, dados: AprovarPreCadastroIn, ctx: Contexto = Depends(perm(CONTAS, "aprovar")),
                         db: Session = Depends(get_db)):
    pc = db.get(PreCadastro, id)
    if pc is None:
        raise HTTPException(404, "Cadastro não encontrado")
    if not dados.aprovar:
        if pc.status != "PENDENTE":
            raise RegraNegocio("Cadastro já analisado")
        if len((dados.motivo or "").strip()) < 5:
            raise RegraNegocio("Informe o motivo da recusa")
        pc.status, pc.motivo, pc.decidido_por = "RECUSADO", dados.motivo, ctx.usuario.id
        db.commit()
        return {"id": pc.id, "status": pc.status}
    filial_id = dados.filial_id or service.config(db, ctx.coligada.id).filial_id
    conta, token = service.aprovar_pre_cadastro(db, pc, ctx.coligada.id, filial_id, ctx.usuario.id)
    db.commit()
    return {"id": pc.id, "status": pc.status, "conta": _com_convite(db, conta, token)}


@interno.get("/alteracoes-cadastro")
def alteracoes(status: str = "PENDENTE", ctx: Contexto = Depends(perm(CONTAS, "consultar")),
               db: Session = Depends(get_db)):
    import json
    st = select(AlteracaoCadastro, ContaPortal).join(ContaPortal, ContaPortal.id == AlteracaoCadastro.conta_id).where(
        ContaPortal.coligada_id == ctx.coligada.id).order_by(AlteracaoCadastro.id.desc())
    if status != "TODOS":
        st = st.where(AlteracaoCadastro.status == status)
    return [{"id": a.id, "conta": c.nome, "tipo": c.tipo, "parceiro_id": a.parceiro_id, "dados": json.loads(a.dados),
             "justificativa": a.justificativa, "status": a.status, "motivo": a.motivo, "criado_em": a.criado_em}
            for a, c in db.execute(st)]


@interno.post("/alteracoes-cadastro/{id}/decidir")
def decidir_alteracao(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm(CONTAS, "aprovar")),
                      db: Session = Depends(get_db)):
    a = db.get(AlteracaoCadastro, id)
    conta = db.get(ContaPortal, a.conta_id) if a else None
    if a is None or conta.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Alteração não encontrada")
    service.decidir_alteracao(db, a, dados.aprovar, dados.motivo, ctx.usuario.id)
    db.commit()
    return {"id": a.id, "status": a.status}


# ---- configuração e cupons do e-commerce -------------------------------------------------------

class ConfigIn(BaseModel):
    filial_id: int
    tipo_pedido_id: int | None = None
    tabela_preco_id: int | None = None
    convenio_id: int | None = None
    condicoes: list[int] = []
    valor_minimo_pedido: Decimal = Field(default=Decimal(0), ge=0)
    prazo_entrega_dias: int = Field(default=3, ge=0, le=365)
    prazo_sem_estoque_dias: int = Field(default=15, ge=0, le=365)
    dias_devolucao: int = Field(default=30, ge=7, le=365)
    aceita_autocadastro: bool = True


class CupomCfgIn(BaseModel):
    codigo: str = Field(min_length=3, max_length=20, pattern=r"^[A-Za-z0-9_-]+$")
    descricao: str | None = Field(default=None, max_length=120)
    percentual: Decimal = Field(gt=0, le=50)
    valor_minimo: Decimal = Field(default=Decimal(0), ge=0)
    validade_inicio: date | None = None
    validade_fim: date | None = None
    ativo: bool = True


def _visao_config(cfg) -> dict:
    return {"coligada_id": cfg.coligada_id, "filial_id": cfg.filial_id, "tipo_pedido_id": cfg.tipo_pedido_id,
            "tabela_preco_id": cfg.tabela_preco_id, "convenio_id": cfg.convenio_id,
            "condicoes": service.condicoes_aceitas_ids(cfg), "valor_minimo_pedido": cfg.valor_minimo_pedido,
            "prazo_entrega_dias": cfg.prazo_entrega_dias, "prazo_sem_estoque_dias": cfg.prazo_sem_estoque_dias,
            "dias_devolucao": cfg.dias_devolucao, "aceita_autocadastro": cfg.aceita_autocadastro}


@interno.get("/config")
def ver_config(ctx: Contexto = Depends(perm(RET, "consultar")), db: Session = Depends(get_db)):
    cfg = service.config(db, ctx.coligada.id)
    db.commit()
    return _visao_config(cfg)


@interno.put("/config")
def salvar_config(dados: ConfigIn, ctx: Contexto = Depends(perm(RET, "alterar")), db: Session = Depends(get_db)):
    cfg = service.config(db, ctx.coligada.id)
    for k, v in dados.model_dump(exclude={"condicoes"}).items():
        setattr(cfg, k, v)
    cfg.condicoes = ",".join(str(i) for i in dados.condicoes) or None
    service.validar_config(db, cfg)
    db.commit()
    return _visao_config(cfg)


def _visao_cupom(c: Cupom) -> dict:
    return {k: getattr(c, k) for k in ("id", "codigo", "descricao", "percentual", "valor_minimo", "validade_inicio",
                                       "validade_fim", "ativo")}


@interno.get("/cupons")
def cupons(ctx: Contexto = Depends(perm(RET, "consultar")), db: Session = Depends(get_db)):
    return [_visao_cupom(c) for c in db.scalars(select(Cupom).where(Cupom.coligada_id == ctx.coligada.id)
                                                .order_by(Cupom.codigo))]


@interno.post("/cupons", status_code=201)
def incluir_cupom(dados: CupomCfgIn, ctx: Contexto = Depends(perm(RET, "incluir")), db: Session = Depends(get_db)):
    c = Cupom(coligada_id=ctx.coligada.id, **dados.model_dump())
    service.validar_cupom(c)
    if db.scalar(select(Cupom.id).where(Cupom.coligada_id == ctx.coligada.id, Cupom.codigo == c.codigo)):
        raise RegraNegocio(f"Cupom {c.codigo} já existe")
    db.add(c)
    db.commit()
    return _visao_cupom(c)


@interno.put("/cupons/{id}")
def alterar_cupom(id: int, dados: CupomCfgIn, ctx: Contexto = Depends(perm(RET, "alterar")), db: Session = Depends(get_db)):
    c = db.get(Cupom, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Cupom não encontrado")
    for k, v in dados.model_dump().items():
        setattr(c, k, v)
    service.validar_cupom(c)
    db.commit()
    return _visao_cupom(c)


# ---- pedidos do portal, devoluções e avaliações ------------------------------------------------

@interno.get("/pedidos")
def pedidos_portal(ctx: Contexto = Depends(perm(RET, "consultar")), db: Session = Depends(get_db)):
    from app.modules.movimentos.models import Movimento
    st = select(PedidoPortal, ContaPortal, Movimento).join(ContaPortal, ContaPortal.id == PedidoPortal.conta_id).join(
        Movimento, Movimento.id == PedidoPortal.movimento_id).where(ContaPortal.coligada_id == ctx.coligada.id)
    return [{"id": p.id, "movimento_id": m.id, "pedido": m.numero, "cliente": m.parceiro_nome, "conta": c.email,
             "data": m.data_emissao, "valor": m.valor_total, "status": m.status, "forma_pagamento": p.forma_pagamento,
             "antifraude": p.antifraude, "antifraude_motivos": p.antifraude_motivos, "entrega": p.endereco_entrega}
            for p, c, m in db.execute(st.order_by(PedidoPortal.id.desc()).limit(300))]


class InspecaoItemIn(BaseModel):
    item_id: int
    aprovado: bool
    resultado_inspecao: str = Field(min_length=3, max_length=255)
    quantidade: Decimal | None = Field(default=None, gt=0)


class DecisaoDevolucaoIn(BaseModel):
    itens: list[InspecaoItemIn] = Field(min_length=1)
    parecer: str = Field(default="", max_length=500)


def _devolucao_da_coligada(db: Session, ctx: Contexto, id: int) -> DevolucaoPortal:
    d = db.get(DevolucaoPortal, id)
    conta = db.get(ContaPortal, d.conta_id) if d else None
    if d is None or conta.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Devolução não encontrada")
    return d


@interno.get("/devolucoes")
def devolucoes_internas(status: str | None = None, ctx: Contexto = Depends(perm(RET, "consultar")),
                        db: Session = Depends(get_db)):
    st = select(DevolucaoPortal).join(ContaPortal, ContaPortal.id == DevolucaoPortal.conta_id).where(
        ContaPortal.coligada_id == ctx.coligada.id)
    if status:
        st = st.where(DevolucaoPortal.status == status)
    return [service.visao_devolucao(db, d) for d in db.scalars(st.order_by(DevolucaoPortal.id.desc()))]


@interno.post("/devolucoes/{id}/decidir")
def decidir_devolucao(id: int, dados: DecisaoDevolucaoIn, ctx: Contexto = Depends(perm(RET, "aprovar")),
                      db: Session = Depends(get_db)):
    d = service.decidir_devolucao(db, _devolucao_da_coligada(db, ctx, id), dados.itens, dados.parecer, ctx.usuario.id)
    db.commit()
    return service.visao_devolucao(db, d)


@interno.get("/avaliacoes")
def avaliacoes_internas(status: str | None = None, ctx: Contexto = Depends(perm(RET, "consultar")),
                        db: Session = Depends(get_db)):
    st = select(AvaliacaoPortal).where(AvaliacaoPortal.coligada_id == ctx.coligada.id)
    if status:
        st = st.where(AvaliacaoPortal.status == status)
    return [service.visao_avaliacao(db, a) for a in db.scalars(st.order_by(AvaliacaoPortal.id.desc()))]


@interno.post("/avaliacoes/{id}/responder", status_code=201)
def responder_avaliacao(id: int, dados: MensagemIn, ctx: Contexto = Depends(perm(RET, "responder")),
                        db: Session = Depends(get_db)):
    a = db.get(AvaliacaoPortal, id)
    if a is None or a.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Avaliação não encontrada")
    service.responder_avaliacao(db, a, "EMPRESA", ctx.usuario.nome, dados.mensagem)
    db.commit()
    return service.visao_avaliacao(db, a)


# ---- gateway de cartão e pagamentos do checkout (ERP-0296) -----------------------------------------

class GatewayIn(BaseModel):
    provedor: Literal["MERCADO_PAGO", "ASAAS"]
    ambiente: Literal["SANDBOX", "PRODUCAO"] = "SANDBOX"
    base_url: str | None = Field(default=None, max_length=300)
    chave_publica: str | None = Field(default=None, max_length=200)
    access_token: str | None = Field(default=None, max_length=500)  # vazio mantém o já guardado
    segredo_webhook: str | None = Field(default=None, max_length=200)
    conta_bancaria_id: int
    parcelas_maximas: int = Field(default=12, ge=1, le=12)
    ativo: bool = True


@interno.get("/gateway")
def ver_gateway(ctx: Contexto = Depends(perm(GATEWAY, "consultar")), db: Session = Depends(get_db)):
    g = db.scalar(select(GatewayPagamento).where(GatewayPagamento.coligada_id == ctx.coligada.id))
    r = {"gateway": pagamentos.gateway_out(g), "meios": pagamentos.meios(db, ctx.coligada.id)}
    db.commit()
    return r


@interno.put("/gateway")
def salvar_gateway(dados: GatewayIn, ctx: Contexto = Depends(perm(GATEWAY, "alterar")), db: Session = Depends(get_db)):
    g = pagamentos.salvar_gateway(db, ctx.coligada.id, dados.model_dump())
    db.commit()
    return {"gateway": pagamentos.gateway_out(g), "meios": pagamentos.meios(db, ctx.coligada.id)}


def _visao_pagamento_interno(db: Session, pag: PagamentoPortal) -> dict:
    from app.modules.movimentos.models import Movimento
    pedido = db.get(PedidoPortal, pag.pedido_id)
    mov = db.get(Movimento, pedido.movimento_id)
    return {**pagamentos.visao(db, pag), "pedido_portal_id": pedido.id, "movimento_id": mov.id, "pedido": mov.numero,
            "cliente": mov.parceiro_nome}


@interno.get("/pagamentos")
def pagamentos_checkout(status: str | None = None, ctx: Contexto = Depends(perm(GATEWAY, "consultar")),
                        db: Session = Depends(get_db)):
    st = select(PagamentoPortal).where(PagamentoPortal.coligada_id == ctx.coligada.id)
    if status:
        st = st.where(PagamentoPortal.status == status)
    return [_visao_pagamento_interno(db, p) for p in db.scalars(st.order_by(PagamentoPortal.id.desc()).limit(300))]


@interno.post("/pagamentos/{id}/sincronizar")
def sincronizar_pagamento(id: int, ctx: Contexto = Depends(perm(GATEWAY, "conciliar")), db: Session = Depends(get_db)):
    """Confere o pagamento (título baixado ou consulta ao gateway) e compensa os títulos da NF já faturada."""
    pag = db.get(PagamentoPortal, id)
    if pag is None or pag.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Pagamento não encontrado")
    antes = pag.valor_compensado
    pagamentos.sincronizar(db, pag)  # confirmando agora, já compensa
    pagamentos.compensar(db, pag)
    compensado = pag.valor_compensado - antes
    db.commit()
    return {**_visao_pagamento_interno(db, pag), "compensado_agora": compensado}


# claude-2 — V10 pacote C2 (COM-06): marcos de prazo do cliente e ciência de mudança de data
class CienciaPrazoIn(BaseModel):
    decisao: Literal["CIENTE", "CONCORDO", "DISCORDO"]
    resposta: str | None = Field(default=None, max_length=300)


@router.get("/marcos")
def marcos(ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    """Datas prometidas por item do cliente logado, com a origem da informação e os avisos de mudança."""
    from app.modules.formalizacao.models import Formalizacao
    from app.modules.inteligencia.models import ComunicadoPrazo, PromessaEntrega
    from app.modules.cadastros.models import Produto  # claude-2 — 11/12/2026: só a empresa do portal e o nome do produto
    meus = {f.id: f for f in db.scalars(select(Formalizacao).where(Formalizacao.cliente_id == ctx.parceiro.id,
                                                                   Formalizacao.coligada_id == ctx.coligada.id))}
    promessas = [p for p in db.scalars(select(PromessaEntrega).where(PromessaEntrega.data_prometida.is_not(None),
                                                                     PromessaEntrega.coligada_id == ctx.coligada.id))
                 if (p.item_venda or {}).get("formalizacao_id") in meus]
    avisos = list(db.scalars(select(ComunicadoPrazo).where(ComunicadoPrazo.cliente_id == ctx.parceiro.id,
                                                           ComunicadoPrazo.coligada_id == ctx.coligada.id)
                             .order_by(ComunicadoPrazo.id.desc())))
    nomes = {x.id: x.descricao for x in db.scalars(select(Produto).where(Produto.id.in_({p.produto_id for p in promessas} or {0})))}
    return {"marcos": [{"promessa_id": p.id, "formalizacao": meus[p.item_venda["formalizacao_id"]].numero, "produto_id": p.produto_id,
                        "produto": nomes.get(p.produto_id),
                        "quantidade": p.quantidade, "data_prometida": p.data_prometida, "versao": p.versao_promessa,
                        "origem": "Promessa de entrega aprovada pela empresa"} for p in promessas],
            "avisos": [{"id": c.id, "data_anterior": c.data_anterior, "data_nova": c.data_nova, "origem": c.origem, "motivo": c.motivo,
                        "estado": c.estado, "ciencia_em": c.ciencia_em} for c in avisos]}


@router.post("/marcos/avisos/{id}/ciencia")
def ciencia_prazo(id: int, dados: CienciaPrazoIn, ctx: ContextoPortal = Depends(CLI), db: Session = Depends(get_db)):
    from app.modules.inteligencia import prazos
    from app.modules.inteligencia.models import ComunicadoPrazo
    c = db.get(ComunicadoPrazo, id)
    if c is None or c.cliente_id != ctx.parceiro.id or c.coligada_id != ctx.coligada.id:  # claude-2 — empresa do portal
        raise HTTPException(404, "Aviso não encontrado")
    prazos.registrar_ciencia(db, c, dados.decisao, ctx.conta.nome, dados.resposta)
    db.commit()
    return {"id": c.id, "estado": c.estado, "ciencia_em": c.ciencia_em, "ciencia_versao": c.ciencia_versao}
