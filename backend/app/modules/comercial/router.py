"""Rotas de Comercial, CRM e vendas (`/api/crm`). Validam a entrada, checam a permissão e o escopo
(coligada/filial), chamam o serviço e confirmam a transação."""
from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.paginacao import Pagina, pagina
from app.modules.cadastros.models import Parceiro, Produto, Vendedor
from app.modules.comercial import analise, operacao, service
from app.modules.comercial import schemas as s
from app.modules.comercial.models import (
    AlcadaDesconto, Atividade, Canal, Carga, CargaNota, Carteira, Catalogo, ComissaoPagamento, Contrato, Equipe, Estagio,
    Faturamento, GarantiaItem, Lead, Meta, Oportunidade, Orcamento, PedidoB2B, PoliticaDesconto, PoliticaGarantia,
    Reserva, Separacao, Simulacao, Troca,
)
from app.modules.movimentos.models import Movimento, MovimentoItem
from app.modules.seguranca import escopo
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/crm", tags=["Comercial, CRM e vendas"])
EQP, CAR, LEA, OPO, DES, ORC, SIM, MET = ("CRM_EQUIPES", "CRM_CARTEIRA", "CRM_LEADS", "CRM_OPORTUNIDADES",
                                          "CRM_DESCONTOS", "CRM_ORCAMENTOS", "CRM_SIMULADOR", "CRM_METAS")
RES, SEP, FAT, EXP, TRC, CTR, GAR, COM, CAT, REV = (
    "CRM_RESERVAS", "CRM_SEPARACAO", "CRM_FATURAMENTO", "CRM_EXPEDICAO", "CRM_TROCAS", "CRM_CONTRATOS",
    "CRM_GARANTIAS", "CRM_COMISSOES", "CRM_CATALOGO", "CRM_REVOPS")


class ValidadeIn(BaseModel):
    validade: date


class LocalIn(BaseModel):
    local_id: int


class CancelarIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=255)


# ---- apoio ------------------------------------------------------------------------------------------------

def _out(obj, **extra) -> dict:
    d = {c.name: getattr(obj, c.name) for c in obj.__table__.columns}
    d.update(extra)
    return d


def _obter(db: Session, modelo, id: int, ctx: Contexto):
    """Registro fora da coligada ou das filiais do usuário responde 404, como se não existisse."""
    obj = db.get(modelo, id)
    if obj is None:
        raise HTTPException(404, "Registro não encontrado")
    if getattr(obj, "coligada_id", ctx.coligada.id) != ctx.coligada.id:
        raise HTTPException(404, "Registro não encontrado")
    filial_id = getattr(obj, "filial_id", None)
    if filial_id is not None and filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise HTTPException(404, "Registro não encontrado")
    if modelo is Carteira:  # escopo por registro: o vendedor só mexe na carteira dele
        escopo.exigir(db, ctx, "CLIENTES", Carteira, obj.id, {"vendedor_id": Carteira.vendedor_id})
    return obj


def _nomes(db: Session, modelo, ids, campo: str = "nome") -> dict:
    ids = {i for i in ids if i}
    return {o.id: getattr(o, campo) for o in db.scalars(select(modelo).where(modelo.id.in_(ids)))} if ids else {}


def _produtos(db: Session, ids) -> dict:
    ids = {i for i in ids if i}
    return {p.id: p for p in db.scalars(select(Produto).where(Produto.id.in_(ids)))} if ids else {}


def _confirmar(db: Session, valor):
    db.commit()
    return valor


# ---- canais e equipes ----------------------------------------------------------------------------------------

@router.get("/canais")
def listar_canais(ctx: Contexto = Depends(perm(EQP, "consultar")), db: Session = Depends(get_db)):
    return [_out(c) for c in db.scalars(select(Canal).where(Canal.coligada_id == ctx.coligada.id)
                                        .order_by(Canal.codigo))]


@router.post("/canais", status_code=201)
def criar_canal(dados: s.CanalIn, ctx: Contexto = Depends(perm(EQP, "incluir")), db: Session = Depends(get_db)):
    return _confirmar(db, _out(service.salvar_canal(db, ctx.coligada.id, dados)))


@router.put("/canais/{id}")
def alterar_canal(id: int, dados: s.CanalIn, ctx: Contexto = Depends(perm(EQP, "alterar")),
                  db: Session = Depends(get_db)):
    c = _obter(db, Canal, id, ctx)
    return _confirmar(db, _out(service.salvar_canal(db, ctx.coligada.id, dados, c)))


def _equipe_out(db: Session, e: Equipe) -> dict:
    nomes = _nomes(db, Vendedor, [m.vendedor_id for m in e.membros])
    return _out(e, membros=[{"vendedor_id": m.vendedor_id, "vendedor": nomes.get(m.vendedor_id), "papel": m.papel}
                            for m in e.membros])


@router.get("/equipes")
def listar_equipes(ctx: Contexto = Depends(perm(EQP, "consultar")), db: Session = Depends(get_db)):
    return [_equipe_out(db, e) for e in db.scalars(select(Equipe).where(Equipe.coligada_id == ctx.coligada.id)
                                                   .order_by(Equipe.codigo))]


@router.post("/equipes", status_code=201)
def criar_equipe(dados: s.EquipeIn, ctx: Contexto = Depends(perm(EQP, "incluir")), db: Session = Depends(get_db)):
    e = service.salvar_equipe(db, ctx.coligada.id, dados)
    return _confirmar(db, _equipe_out(db, e))


@router.put("/equipes/{id}")
def alterar_equipe(id: int, dados: s.EquipeIn, ctx: Contexto = Depends(perm(EQP, "alterar")),
                   db: Session = Depends(get_db)):
    e = service.salvar_equipe(db, ctx.coligada.id, dados, _obter(db, Equipe, id, ctx))
    return _confirmar(db, _equipe_out(db, e))


# ---- carteira de clientes ---------------------------------------------------------------------------------------

@router.get("/carteira")
def visao_carteira(vendedor_id: int | None = None, ctx: Contexto = Depends(perm(CAR, "consultar")),
                   db: Session = Depends(get_db)):
    return analise.visao_carteira(db, ctx.coligada.id, ctx.filiais_ids, vendedor_id, filtro=escopo.condicao(
        db, ctx, "CLIENTES", {"vendedor_id": Carteira.vendedor_id}))


@router.get("/carteira/vinculos")
def listar_vinculos(cliente_id: int | None = None, vendedor_id: int | None = None,
                    ctx: Contexto = Depends(perm(CAR, "consultar")), db: Session = Depends(get_db)):
    stmt = select(Carteira).where(Carteira.coligada_id == ctx.coligada.id)
    clausula = escopo.condicao(db, ctx, "CLIENTES", {"vendedor_id": Carteira.vendedor_id})
    if clausula is not None:
        stmt = stmt.where(clausula)
    if cliente_id:
        stmt = stmt.where(Carteira.cliente_id == cliente_id)
    if vendedor_id:
        stmt = stmt.where(Carteira.vendedor_id == vendedor_id)
    lista = list(db.scalars(stmt.order_by(Carteira.id.desc()).limit(500)))
    clientes = _nomes(db, Parceiro, [k.cliente_id for k in lista])
    vendedores = _nomes(db, Vendedor, [k.vendedor_id for k in lista])
    return [_out(k, cliente=clientes.get(k.cliente_id), vendedor=vendedores.get(k.vendedor_id)) for k in lista]


@router.post("/carteira", status_code=201)
def incluir_carteira(dados: s.CarteiraIn, ctx: Contexto = Depends(perm(CAR, "incluir")),
                     db: Session = Depends(get_db)):
    return _confirmar(db, _out(service.incluir_carteira(db, ctx.coligada.id, dados)))


@router.post("/carteira/{id}/transferir")
def transferir_carteira(id: int, dados: s.TransferenciaCarteiraIn, ctx: Contexto = Depends(perm(CAR, "alterar")),
                        db: Session = Depends(get_db)):
    k = service.transferir_carteira(db, _obter(db, Carteira, id, ctx), dados.vendedor_id, dados.motivo)
    return _confirmar(db, _out(k))


@router.post("/carteira/{id}/encerrar")
def encerrar_carteira(id: int, dados: CancelarIn, ctx: Contexto = Depends(perm(CAR, "excluir")),
                      db: Session = Depends(get_db)):
    return _confirmar(db, _out(service.encerrar_carteira(db, _obter(db, Carteira, id, ctx), dados.motivo)))


# ---- leads -------------------------------------------------------------------------------------------------------

def _lead_out(db: Session, lead: Lead, completo: bool = False) -> dict:
    extra = {"vendedor": _nomes(db, Vendedor, [lead.vendedor_id]).get(lead.vendedor_id),
             "cliente": _nomes(db, Parceiro, [lead.cliente_id]).get(lead.cliente_id)}
    if completo:
        extra["atividades"] = [_out(a) for a in service.atividades(db, "LEAD", lead.id)]
        extra["eventos"] = service.eventos(db, "LEAD", lead.id)
    extra["avisos"] = service.avisos_do_lead(db, lead)
    return _out(lead, **extra)


@router.get("/leads")
def listar_leads(estado: str | None = None, vendedor_id: int | None = None, q: str | None = None,
                 pag: Pagina = Depends(pagina), ctx: Contexto = Depends(perm(LEA, "consultar")),
                 db: Session = Depends(get_db)):
    stmt = select(Lead).where(Lead.coligada_id == ctx.coligada.id)
    if estado:
        stmt = stmt.where(Lead.estado == estado)
    if vendedor_id:
        stmt = stmt.where(Lead.vendedor_id == vendedor_id)
    if q:
        stmt = stmt.where(or_(Lead.nome.ilike(f"%{q}%"), Lead.empresa.ilike(f"%{q}%"), Lead.email.ilike(f"%{q}%")))
    return [_lead_out(db, x) for x in pag.aplicar(db, stmt.order_by(Lead.id.desc()))]


@router.get("/leads/sugestao-cliente")
def sugestao_cliente(email: str | None = None, telefone: str | None = None, documento: str | None = None,
                     ctx: Contexto = Depends(perm(LEA, "consultar")), db: Session = Depends(get_db)):
    """V10-COM-01: cliente já cadastrado (e vendedor da carteira) para o contato que chegou."""
    return service.sugerir_cliente(db, ctx.coligada.id, email, telefone, documento)


@router.get("/leads/{id}")
def obter_lead(id: int, ctx: Contexto = Depends(perm(LEA, "consultar")), db: Session = Depends(get_db)):
    return _lead_out(db, _obter(db, Lead, id, ctx), completo=True)


@router.post("/leads", status_code=201)
def criar_lead(dados: s.LeadIn, ctx: Contexto = Depends(perm(LEA, "incluir")), db: Session = Depends(get_db)):
    lead = service.salvar_lead(db, ctx.coligada.id, ctx.filial.id if ctx.filial else None, dados)
    return _confirmar(db, _lead_out(db, lead))


@router.put("/leads/{id}")
def alterar_lead(id: int, dados: s.LeadIn, ctx: Contexto = Depends(perm(LEA, "alterar")),
                 db: Session = Depends(get_db)):
    lead = _obter(db, Lead, id, ctx)
    return _confirmar(db, _lead_out(db, service.salvar_lead(db, ctx.coligada.id, lead.filial_id, dados, lead)))


@router.post("/leads/{id}/atividades", status_code=201)
def atividade_do_lead(id: int, dados: s.AtividadeIn, ctx: Contexto = Depends(perm(LEA, "alterar")),
                      db: Session = Depends(get_db)):
    lead = _obter(db, Lead, id, ctx)
    if lead.estado not in service.LEAD_ABERTOS:
        raise HTTPException(422, f"Lead {lead.estado.lower()} não recebe atividades")
    return _confirmar(db, _out(service.registrar_atividade(db, ctx.coligada.id, "LEAD", lead.id, dados)))


@router.post("/atividades/{id}/concluir")
def concluir_atividade(id: int, dados: s.ConcluirAtividadeIn, ctx: Contexto = Depends(perm(LEA, "alterar")),
                       db: Session = Depends(get_db)):
    return _confirmar(db, _out(service.concluir_atividade(db, _obter(db, Atividade, id, ctx), dados)))


@router.post("/leads/{id}/qualificar")
def qualificar_lead(id: int, ctx: Contexto = Depends(perm(LEA, "alterar")), db: Session = Depends(get_db)):
    return _confirmar(db, _lead_out(db, service.qualificar(db, _obter(db, Lead, id, ctx))))


@router.post("/leads/{id}/desqualificar")
def desqualificar_lead(id: int, dados: s.MotivoIn, ctx: Contexto = Depends(perm(LEA, "alterar")),
                       db: Session = Depends(get_db)):
    return _confirmar(db, _lead_out(db, service.desqualificar(db, _obter(db, Lead, id, ctx), dados.motivo)))


@router.post("/leads/{id}/converter", status_code=201)
def converter_lead(id: int, dados: s.ConverterLeadIn, ctx: Contexto = Depends(perm(LEA, "converter")),
                   db: Session = Depends(get_db)):
    ctx.exigir(OPO, "incluir")
    op = service.converter_lead(db, _obter(db, Lead, id, ctx), ctx.exigir_filial(), dados)
    return _confirmar(db, _out(op))


# ---- estágios e oportunidades ----------------------------------------------------------------------------------

@router.get("/estagios")
def listar_estagios(ctx: Contexto = Depends(perm(OPO, "consultar")), db: Session = Depends(get_db)):
    return _confirmar(db, [_out(e) for e in service.estagios(db, ctx.coligada.id, todos=True)])


@router.post("/estagios", status_code=201)
def criar_estagio(dados: s.EstagioIn, ctx: Contexto = Depends(perm(OPO, "alterar")), db: Session = Depends(get_db)):
    return _confirmar(db, _out(service.salvar_estagio(db, ctx.coligada.id, dados)))


@router.put("/estagios/{id}")
def alterar_estagio(id: int, dados: s.EstagioIn, ctx: Contexto = Depends(perm(OPO, "alterar")),
                    db: Session = Depends(get_db)):
    e = _obter(db, Estagio, id, ctx)
    return _confirmar(db, _out(service.salvar_estagio(db, ctx.coligada.id, dados, e)))


def _oportunidade_out(db: Session, o: Oportunidade, completo: bool = False) -> dict:
    estagio = db.get(Estagio, o.estagio_id)
    extra = {"cliente": _nomes(db, Parceiro, [o.cliente_id]).get(o.cliente_id),
             "vendedor": _nomes(db, Vendedor, [o.vendedor_id]).get(o.vendedor_id),
             "estagio": estagio.nome if estagio else None}
    if completo:
        produtos = _produtos(db, [p.produto_id for p in o.produtos])
        extra["produtos"] = [_out(p, codigo=produtos[p.produto_id].codigo,
                                  descricao=produtos[p.produto_id].descricao) for p in o.produtos]
        extra["atividades"] = [_out(a) for a in service.atividades(db, "OPORTUNIDADE", o.id)]
        extra["eventos"] = service.eventos(db, "OPORTUNIDADE", o.id)
        extra["orcamentos"] = [{"id": x.id, "numero": x.numero, "versao": x.versao, "estado": x.estado,
                                "valor_total": x.valor_total}
                               for x in db.scalars(select(Orcamento).where(Orcamento.oportunidade_id == o.id))]
        mov = db.get(Movimento, o.movimento_id) if o.movimento_id else None
        extra["pedido"] = {"id": mov.id, "numero": mov.numero, "status": mov.status} if mov else None
    return _out(o, **extra)


@router.get("/oportunidades")
def listar_oportunidades(estado: str | None = None, vendedor_id: int | None = None, q: str | None = None,
                         pag: Pagina = Depends(pagina), ctx: Contexto = Depends(perm(OPO, "consultar")),
                         db: Session = Depends(get_db)):
    stmt = select(Oportunidade).where(Oportunidade.coligada_id == ctx.coligada.id,
                                      Oportunidade.filial_id.in_(ctx.filiais_ids))
    if estado:
        stmt = stmt.where(Oportunidade.estado == estado)
    if vendedor_id:
        stmt = stmt.where(Oportunidade.vendedor_id == vendedor_id)
    if q:
        stmt = stmt.where(Oportunidade.titulo.ilike(f"%{q}%"))
    return [_oportunidade_out(db, o) for o in pag.aplicar(db, stmt.order_by(Oportunidade.id.desc()))]


@router.get("/oportunidades/kanban")
def kanban(vendedor_id: int | None = None, ctx: Contexto = Depends(perm(OPO, "consultar")),
           db: Session = Depends(get_db)):
    return _confirmar(db, service.kanban(db, ctx.coligada.id, ctx.filiais_ids, vendedor_id))


@router.get("/oportunidades/{id}")
def obter_oportunidade(id: int, ctx: Contexto = Depends(perm(OPO, "consultar")), db: Session = Depends(get_db)):
    return _oportunidade_out(db, _obter(db, Oportunidade, id, ctx), completo=True)


@router.post("/oportunidades", status_code=201)
def criar_oportunidade(dados: s.OportunidadeIn, ctx: Contexto = Depends(perm(OPO, "incluir")),
                       db: Session = Depends(get_db)):
    o = service.salvar_oportunidade(db, ctx.coligada.id, ctx.exigir_filial(), dados)
    return _confirmar(db, _oportunidade_out(db, o, completo=True))


@router.put("/oportunidades/{id}")
def alterar_oportunidade(id: int, dados: s.OportunidadeIn, ctx: Contexto = Depends(perm(OPO, "alterar")),
                         db: Session = Depends(get_db)):
    o = _obter(db, Oportunidade, id, ctx)
    o = service.salvar_oportunidade(db, ctx.coligada.id, ctx.exigir_filial(), dados, o)
    return _confirmar(db, _oportunidade_out(db, o, completo=True))


@router.post("/oportunidades/{id}/mover")
def mover_oportunidade(id: int, dados: s.MoverIn, ctx: Contexto = Depends(perm(OPO, "alterar")),
                       db: Session = Depends(get_db)):
    o = service.mover(db, _obter(db, Oportunidade, id, ctx), dados.estagio_id)
    return _confirmar(db, _oportunidade_out(db, o))


@router.post("/oportunidades/{id}/ganhar")
def ganhar_oportunidade(id: int, dados: s.GanharIn, ctx: Contexto = Depends(perm(OPO, "converter")),
                        db: Session = Depends(get_db)):
    o = _obter(db, Oportunidade, id, ctx)
    ctx.exigir("MOV_VENDA", "incluir")
    pedido = service.ganhar(db, o, dados)
    db.commit()
    return {**_oportunidade_out(db, o), "pedido_id": pedido.id, "pedido_numero": pedido.numero}


@router.post("/oportunidades/{id}/perder")
def perder_oportunidade(id: int, dados: s.PerderIn, ctx: Contexto = Depends(perm(OPO, "alterar")),
                        db: Session = Depends(get_db)):
    o = service.perder(db, _obter(db, Oportunidade, id, ctx), dados.motivo, dados.concorrente)
    return _confirmar(db, _oportunidade_out(db, o))


@router.post("/oportunidades/{id}/atividades", status_code=201)
def atividade_da_oportunidade(id: int, dados: s.AtividadeIn, ctx: Contexto = Depends(perm(OPO, "alterar")),
                              db: Session = Depends(get_db)):
    o = _obter(db, Oportunidade, id, ctx)
    return _confirmar(db, _out(service.registrar_atividade(db, ctx.coligada.id, "OPORTUNIDADE", o.id, dados)))


@router.post("/oportunidades/{id}/orcamento", status_code=201)
def orcamento_da_oportunidade(id: int, dados: ValidadeIn, ctx: Contexto = Depends(perm(OPO, "alterar")),
                              db: Session = Depends(get_db)):
    ctx.exigir(ORC, "incluir")
    o = service.orcamento_da_oportunidade(db, _obter(db, Oportunidade, id, ctx), dados.validade)
    return _confirmar(db, _out(o))


# ---- política de descontos e alçadas --------------------------------------------------------------------------

@router.get("/politicas-desconto")
def listar_politicas(ctx: Contexto = Depends(perm(DES, "consultar")), db: Session = Depends(get_db)):
    lista = list(db.scalars(select(PoliticaDesconto).where(PoliticaDesconto.coligada_id == ctx.coligada.id)
                            .order_by(PoliticaDesconto.escopo, PoliticaDesconto.nome)))
    produtos = _produtos(db, [p.produto_id for p in lista])
    return [_out(p, produto=produtos[p.produto_id].codigo if p.produto_id in produtos else None) for p in lista]


@router.post("/politicas-desconto", status_code=201)
def criar_politica(dados: s.PoliticaDescontoIn, ctx: Contexto = Depends(perm(DES, "incluir")),
                   db: Session = Depends(get_db)):
    return _confirmar(db, _out(service.salvar_politica(db, ctx.coligada.id, dados)))


@router.put("/politicas-desconto/{id}")
def alterar_politica(id: int, dados: s.PoliticaDescontoIn, ctx: Contexto = Depends(perm(DES, "alterar")),
                     db: Session = Depends(get_db)):
    p = _obter(db, PoliticaDesconto, id, ctx)
    return _confirmar(db, _out(service.salvar_politica(db, ctx.coligada.id, dados, p)))


@router.post("/politicas-desconto/avaliar")
def avaliar_desconto(dados: s.AvaliarDescontoIn, ctx: Contexto = Depends(perm(DES, "consultar")),
                     db: Session = Depends(get_db)):
    p = service.produto(db, dados.produto_id, ctx.coligada.id)
    preco = dados.preco_unitario if dados.preco_unitario is not None else service.preco_tabela(
        db, p, None, date.today()) * (100 - dados.desconto_percentual) / 100
    margem = (preco - p.custo) / preco * 100 if preco else None
    vend = service.vendedor(db, dados.vendedor_id, ctx.coligada.id)
    return service.avaliar_desconto(db, ctx.coligada.id, p, dados.desconto_percentual, margem, dados.canal_id, vend)


@router.get("/alcadas-desconto")
def listar_alcadas(ctx: Contexto = Depends(perm(DES, "consultar")), db: Session = Depends(get_db)):
    return [_out(a) for a in db.scalars(select(AlcadaDesconto).where(AlcadaDesconto.coligada_id == ctx.coligada.id)
                                        .order_by(AlcadaDesconto.nivel))]


@router.post("/alcadas-desconto", status_code=201)
def criar_alcada(dados: s.AlcadaIn, ctx: Contexto = Depends(perm(DES, "incluir")), db: Session = Depends(get_db)):
    return _confirmar(db, _out(service.salvar_alcada(db, ctx.coligada.id, dados)))


@router.put("/alcadas-desconto/{id}")
def alterar_alcada(id: int, dados: s.AlcadaIn, ctx: Contexto = Depends(perm(DES, "alterar")),
                   db: Session = Depends(get_db)):
    a = _obter(db, AlcadaDesconto, id, ctx)
    return _confirmar(db, _out(service.salvar_alcada(db, ctx.coligada.id, dados, a)))


# ---- orçamentos ----------------------------------------------------------------------------------------------------

def _orcamento_out(db: Session, o: Orcamento, completo: bool = False) -> dict:
    extra = {"cliente": _nomes(db, Parceiro, [o.cliente_id]).get(o.cliente_id),
             "vendedor": _nomes(db, Vendedor, [o.vendedor_id]).get(o.vendedor_id)}
    if completo:
        produtos = _produtos(db, [i.produto_id for i in o.itens])
        extra["itens"] = [_out(i, codigo=produtos[i.produto_id].codigo, descricao=produtos[i.produto_id].descricao)
                          for i in o.itens]
        extra["versoes"] = [{"id": v.id, "versao": v.versao, "estado": v.estado, "valor_total": v.valor_total,
                             "data_operacao": v.data_operacao}
                            for v in db.scalars(select(Orcamento).where(Orcamento.coligada_id == o.coligada_id,
                                                                        Orcamento.numero == o.numero)
                                                .order_by(Orcamento.versao))]
        extra["eventos"] = service.eventos(db, "ORCAMENTO", o.id)
        extra["reservas"] = [_out(r) for r in db.scalars(select(Reserva).where(
            or_(Reserva.origem == "ORCAMENTO", Reserva.origem == "PEDIDO"),
            Reserva.origem_id == (o.id if o.estado != "CONVERTIDO" else o.movimento_id)))
            if (r.origem == "ORCAMENTO") == (o.estado != "CONVERTIDO")]
    return _out(o, **extra)


@router.get("/orcamentos")
def listar_orcamentos(estado: str | None = None, cliente_id: int | None = None, todas_versoes: bool = False,
                      ctx: Contexto = Depends(perm(ORC, "consultar")), db: Session = Depends(get_db)):
    stmt = select(Orcamento).where(Orcamento.coligada_id == ctx.coligada.id, Orcamento.filial_id.in_(ctx.filiais_ids))
    if estado:
        stmt = stmt.where(Orcamento.estado == estado)
    elif not todas_versoes:
        stmt = stmt.where(Orcamento.estado != "SUBSTITUIDO")
    if cliente_id:
        stmt = stmt.where(Orcamento.cliente_id == cliente_id)
    return [_orcamento_out(db, o) for o in db.scalars(stmt.order_by(Orcamento.numero.desc(), Orcamento.versao.desc())
                                                      .limit(500))]


@router.get("/orcamentos/{id}")
def obter_orcamento(id: int, ctx: Contexto = Depends(perm(ORC, "consultar")), db: Session = Depends(get_db)):
    return _orcamento_out(db, _obter(db, Orcamento, id, ctx), completo=True)


@router.post("/orcamentos", status_code=201)
def criar_orcamento(dados: s.OrcamentoIn, ctx: Contexto = Depends(perm(ORC, "incluir")),
                    db: Session = Depends(get_db)):
    o = service.salvar_orcamento(db, ctx.coligada.id, ctx.exigir_filial(), dados)
    return _confirmar(db, _orcamento_out(db, o, completo=True))


@router.put("/orcamentos/{id}")
def alterar_orcamento(id: int, dados: s.OrcamentoIn, ctx: Contexto = Depends(perm(ORC, "alterar")),
                      db: Session = Depends(get_db)):
    o = _obter(db, Orcamento, id, ctx)
    o = service.salvar_orcamento(db, ctx.coligada.id, ctx.exigir_filial(), dados, o)
    return _confirmar(db, _orcamento_out(db, o, completo=True))


def _acao_orcamento(acao: str, recurso_acao: str):
    def rota(id: int, ctx: Contexto = Depends(perm(ORC, recurso_acao)), db: Session = Depends(get_db)):
        o = _obter(db, Orcamento, id, ctx)
        o = {"enviar": service.enviar_orcamento, "aceitar": service.aceitar_orcamento,
             "nova-versao": service.nova_versao}[acao](db, o)
        return _confirmar(db, _orcamento_out(db, o, completo=True))
    return rota


router.post("/orcamentos/{id}/enviar", name="enviar_orcamento")(_acao_orcamento("enviar", "enviar"))
router.post("/orcamentos/{id}/aceitar", name="aceitar_orcamento")(_acao_orcamento("aceitar", "alterar"))
router.post("/orcamentos/{id}/nova-versao", name="nova_versao_orcamento", status_code=201)(
    _acao_orcamento("nova-versao", "incluir"))


@router.post("/orcamentos/{id}/levar-configuracao", status_code=201)
def levar_configuracao(id: int, dados: s.LevarConfiguracaoIn, ctx: Contexto = Depends(perm(ORC, "alterar")),
                       db: Session = Depends(get_db)):
    """V10-COM-02: configuração FECHADA do configurador vira item do orçamento em rascunho."""
    o = service.levar_configuracao(db, _obter(db, Orcamento, id, ctx), dados.configuracao_id)
    return _confirmar(db, _orcamento_out(db, o, completo=True))


def _ve_preferencias(db: Session, ctx: Contexto, parceiro_id: int) -> bool:
    clausula = escopo.condicao(db, ctx, "CLIENTES", {"vendedor_id": Carteira.vendedor_id})
    if clausula is None:
        return True
    return db.scalars(select(Carteira).where(Carteira.coligada_id == ctx.coligada.id, Carteira.cliente_id == parceiro_id,
                                             Carteira.fim.is_(None), clausula)).first() is not None


@router.get("/arquitetos/{parceiro_id}/ficha")
def ficha_arquiteto(parceiro_id: int, ctx: Contexto = Depends(perm(CAR, "consultar")), db: Session = Depends(get_db)):
    """V10-COM-05: ficha de relacionamento do arquiteto (obras, visitas, preferências, próximo contato)."""
    return service.ficha_arquiteto(db, ctx.coligada.id, parceiro_id, _ve_preferencias(db, ctx, parceiro_id))


@router.put("/arquitetos/{parceiro_id}/ficha")
def salvar_ficha_arquiteto(parceiro_id: int, dados: s.FichaArquitetoIn, ctx: Contexto = Depends(perm(CAR, "alterar")),
                           db: Session = Depends(get_db)):
    if not _ve_preferencias(db, ctx, parceiro_id):
        # quem não é da carteira não lê nem grava preferências; só mexe no próximo contato
        if dados.preferencias is not None:
            raise HTTPException(403, "As preferências do arquiteto só podem ser alteradas por quem atende a carteira dele")
        atual = service.ficha_arquiteto(db, ctx.coligada.id, parceiro_id, True)
        dados = dados.model_copy(update={"preferencias": atual["preferencias"], "autoriza_dados": atual["autoriza_dados"]})
    service.salvar_ficha_arquiteto(db, ctx.coligada.id, parceiro_id, dados)
    db.commit()
    return service.ficha_arquiteto(db, ctx.coligada.id, parceiro_id, _ve_preferencias(db, ctx, parceiro_id))


@router.post("/arquitetos/{parceiro_id}/visitas", status_code=201)
def visita_arquiteto(parceiro_id: int, dados: s.AtividadeIn, ctx: Contexto = Depends(perm(CAR, "alterar")),
                     db: Session = Depends(get_db)):
    return _confirmar(db, _out(service.visita_ao_arquiteto(db, ctx.coligada.id, parceiro_id, dados.model_copy(update={"tipo": "VISITA"}))))


class FormalizarIn(BaseModel):
    marca_id: int | None = None
    loja_id: int | None = None


@router.post("/orcamentos/{id}/formalizar", status_code=201)
def formalizar_orcamento(id: int, dados: FormalizarIn, ctx: Contexto = Depends(perm(ORC, "alterar")),
                         db: Session = Depends(get_db)):
    """V10 AUT-008: orçamento ACEITO vira rascunho da Central de Formalizações (versão travada por hash)."""
    from app.modules.formalizacao import do_crm
    ctx.exigir("CML_FORMALIZACOES", "incluir")
    o = _obter(db, Orcamento, id, ctx)
    f = do_crm.formalizar_orcamento(db, o, coligada_id=ctx.coligada.id, filial=ctx.exigir_filial(),
                                    usuario_id=ctx.usuario.id, marca_id=dados.marca_id, loja_id=dados.loja_id)
    db.commit()
    return {"formalizacao_id": f.id, "numero": f.numero, "versao": f.versao, "estado": f.estado,
            "hash_orcamento": f.hash_orcamento, "valor_liquido": f.valor_liquido}


@router.post("/orcamentos/{id}/aprovar")
def aprovar_orcamento(id: int, ctx: Contexto = Depends(perm(ORC, "aprovar")), db: Session = Depends(get_db)):
    o = service.aprovar_orcamento(db, _obter(db, Orcamento, id, ctx), ctx.usuario)
    return _confirmar(db, _orcamento_out(db, o, completo=True))


@router.post("/orcamentos/{id}/reprovar")
def reprovar_orcamento(id: int, dados: s.MotivoIn, ctx: Contexto = Depends(perm(ORC, "aprovar")),
                       db: Session = Depends(get_db)):
    o = service.reprovar_orcamento(db, _obter(db, Orcamento, id, ctx), dados.motivo)
    return _confirmar(db, _orcamento_out(db, o, completo=True))


@router.post("/orcamentos/{id}/recusar")
def recusar_orcamento(id: int, dados: s.MotivoIn, ctx: Contexto = Depends(perm(ORC, "alterar")),
                      db: Session = Depends(get_db)):
    o = service.recusar_orcamento(db, _obter(db, Orcamento, id, ctx), dados.motivo)
    return _confirmar(db, _orcamento_out(db, o, completo=True))


@router.post("/orcamentos/{id}/cancelar")
def cancelar_orcamento(id: int, dados: s.MotivoIn, ctx: Contexto = Depends(perm(ORC, "cancelar")),
                       db: Session = Depends(get_db)):
    o = service.cancelar_orcamento(db, _obter(db, Orcamento, id, ctx), dados.motivo)
    return _confirmar(db, _orcamento_out(db, o, completo=True))


@router.post("/orcamentos/{id}/converter", status_code=201)
def converter_orcamento(id: int, dados: s.ConverterOrcamentoIn, ctx: Contexto = Depends(perm(ORC, "converter")),
                        db: Session = Depends(get_db)):
    o = _obter(db, Orcamento, id, ctx)
    ctx.exigir("MOV_VENDA", "incluir")
    pedido = service.converter_orcamento(db, o, dados)
    db.commit()
    return {**_orcamento_out(db, o, completo=True), "pedido_id": pedido.id, "pedido_numero": pedido.numero}


@router.post("/orcamentos/{id}/reservar", status_code=201)
def reservar_orcamento(id: int, dados: LocalIn, ctx: Contexto = Depends(perm(ORC, "alterar")),
                       db: Session = Depends(get_db)):
    ctx.exigir(RES, "incluir")
    reservas = operacao.reservar_orcamento(db, _obter(db, Orcamento, id, ctx), dados.local_id)
    return _confirmar(db, [_out(r) for r in reservas])


# ---- simulador de margem -------------------------------------------------------------------------------------------

def _simulacao_out(db: Session, x: Simulacao) -> dict:
    produtos = _produtos(db, [c.produto_id for c in x.cenarios])
    melhor = max(x.cenarios, key=lambda c: (c.situacao_desconto != "BLOQUEADO", c.margem_valor), default=None)
    return _out(x, cenarios=[_out(c, codigo=produtos[c.produto_id].codigo) for c in x.cenarios],
                melhor_cenario_id=melhor.id if melhor else None)


@router.get("/simulacoes")
def listar_simulacoes(ctx: Contexto = Depends(perm(SIM, "consultar")), db: Session = Depends(get_db)):
    return [_simulacao_out(db, x) for x in db.scalars(select(Simulacao).where(
        Simulacao.coligada_id == ctx.coligada.id, Simulacao.filial_id.in_(ctx.filiais_ids))
        .order_by(Simulacao.id.desc()).limit(200))]


@router.get("/simulacoes/{id}")
def obter_simulacao(id: int, ctx: Contexto = Depends(perm(SIM, "consultar")), db: Session = Depends(get_db)):
    return _simulacao_out(db, _obter(db, Simulacao, id, ctx))


@router.post("/simulacoes", status_code=201)
def criar_simulacao(dados: s.SimulacaoIn, ctx: Contexto = Depends(perm(SIM, "incluir")),
                    db: Session = Depends(get_db)):
    x = service.salvar_simulacao(db, ctx.coligada.id, ctx.exigir_filial(), dados)
    return _confirmar(db, _simulacao_out(db, x))


@router.put("/simulacoes/{id}")
def alterar_simulacao(id: int, dados: s.SimulacaoIn, ctx: Contexto = Depends(perm(SIM, "alterar")),
                      db: Session = Depends(get_db)):
    x = _obter(db, Simulacao, id, ctx)
    from app.modules.core.models import Filial
    x = service.salvar_simulacao(db, ctx.coligada.id, db.get(Filial, x.filial_id), dados, x)
    return _confirmar(db, _simulacao_out(db, x))


@router.post("/simulacoes/{id}/escolher/{cenario_id}")
def escolher_cenario(id: int, cenario_id: int, ctx: Contexto = Depends(perm(SIM, "alterar")),
                     db: Session = Depends(get_db)):
    x = service.escolher_cenario(db, _obter(db, Simulacao, id, ctx), cenario_id)
    return _confirmar(db, _simulacao_out(db, x))


@router.delete("/simulacoes/{id}", status_code=204)
def excluir_simulacao(id: int, ctx: Contexto = Depends(perm(SIM, "excluir")), db: Session = Depends(get_db)):
    db.delete(_obter(db, Simulacao, id, ctx))
    db.commit()


# ---- metas de vendas -------------------------------------------------------------------------------------------------

@router.get("/metas")
def painel_metas(competencia: str = Query(default_factory=lambda: f"{date.today():%Y-%m}", pattern=s.COMPETENCIA),
                 ctx: Contexto = Depends(perm(MET, "consultar")), db: Session = Depends(get_db)):
    return analise.painel_metas(db, ctx.coligada.id, ctx.filiais_ids, competencia)


@router.post("/metas", status_code=201)
def criar_meta(dados: s.MetaIn, ctx: Contexto = Depends(perm(MET, "incluir")), db: Session = Depends(get_db)):
    return _confirmar(db, _out(analise.salvar_meta(db, ctx.coligada.id, dados)))


@router.put("/metas/{id}")
def alterar_meta(id: int, dados: s.MetaIn, ctx: Contexto = Depends(perm(MET, "alterar")),
                 db: Session = Depends(get_db)):
    m = _obter(db, Meta, id, ctx)
    return _confirmar(db, _out(analise.salvar_meta(db, ctx.coligada.id, dados, m)))


@router.delete("/metas/{id}", status_code=204)
def excluir_meta(id: int, ctx: Contexto = Depends(perm(MET, "excluir")), db: Session = Depends(get_db)):
    db.delete(_obter(db, Meta, id, ctx))
    db.commit()


# ---- reservas --------------------------------------------------------------------------------------------------------

def _reservas_out(db: Session, lista: list[Reserva]) -> list[dict]:
    produtos = _produtos(db, [r.produto_id for r in lista])
    clientes = _nomes(db, Parceiro, [r.cliente_id for r in lista])
    hoje = date.today()
    return [_out(r, produto=produtos[r.produto_id].codigo, descricao=produtos[r.produto_id].descricao,
                 cliente=clientes.get(r.cliente_id), dias_restantes=(r.validade - hoje).days) for r in lista]


@router.get("/reservas")
def listar_reservas(estado: str | None = None, produto_id: int | None = None, cliente_id: int | None = None,
                    ctx: Contexto = Depends(perm(RES, "consultar")), db: Session = Depends(get_db)):
    operacao.expirar_reservas(db)
    db.commit()
    stmt = select(Reserva).where(Reserva.coligada_id == ctx.coligada.id, Reserva.filial_id.in_(ctx.filiais_ids))
    if estado:
        stmt = stmt.where(Reserva.estado == estado)
    if produto_id:
        stmt = stmt.where(Reserva.produto_id == produto_id)
    if cliente_id:
        stmt = stmt.where(Reserva.cliente_id == cliente_id)
    return _reservas_out(db, list(db.scalars(stmt.order_by(Reserva.validade, Reserva.id).limit(500))))


@router.get("/reservas/disponibilidade")
def disponibilidade(produto_id: int, local_id: int, ctx: Contexto = Depends(perm(RES, "consultar")),
                    db: Session = Depends(get_db)):
    from app.modules.estoque.models import LocalEstoque
    local = db.get(LocalEstoque, local_id)
    if local is None or local.filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise HTTPException(404, "Local de estoque não encontrado")
    return operacao.disponibilidade(db, produto_id, local_id)


@router.post("/reservas", status_code=201)
def criar_reserva(dados: s.ReservaIn, ctx: Contexto = Depends(perm(RES, "incluir")), db: Session = Depends(get_db)):
    r = operacao.criar_reserva(db, ctx.coligada.id, ctx.exigir_filial(), dados)
    return _confirmar(db, _reservas_out(db, [r])[0])


@router.post("/reservas/expirar")
def expirar_reservas(ctx: Contexto = Depends(perm(RES, "alterar")), db: Session = Depends(get_db)):
    return _confirmar(db, {"expiradas": operacao.expirar_reservas(db)})


@router.post("/reservas/{id}/prorrogar")
def prorrogar_reserva(id: int, dados: s.ProrrogarIn, ctx: Contexto = Depends(perm(RES, "alterar")),
                      db: Session = Depends(get_db)):
    r = operacao.prorrogar_reserva(db, _obter(db, Reserva, id, ctx), dados.validade, dados.motivo)
    return _confirmar(db, _reservas_out(db, [r])[0])


@router.post("/reservas/{id}/cancelar")
def cancelar_reserva(id: int, dados: CancelarIn, ctx: Contexto = Depends(perm(RES, "cancelar")),
                     db: Session = Depends(get_db)):
    r = operacao.cancelar_reserva(db, _obter(db, Reserva, id, ctx), dados.motivo)
    return _confirmar(db, _reservas_out(db, [r])[0])


@router.post("/reservas/{id}/consumir")
def consumir_reserva(id: int, dados: s.ConsumirReservaIn, ctx: Contexto = Depends(perm(RES, "alterar")),
                     db: Session = Depends(get_db)):
    r = operacao.consumir_reserva(db, _obter(db, Reserva, id, ctx), dados.movimento_id, ctx.filiais_ids)
    return _confirmar(db, _reservas_out(db, [r])[0])


# ---- separação -------------------------------------------------------------------------------------------------------

def _separacao_out(db: Session, x: Separacao) -> dict:
    pedido = db.get(Movimento, x.movimento_id)
    produtos = _produtos(db, [i.produto_id for i in x.itens])
    return _out(x, pedido_numero=pedido.numero, cliente=pedido.parceiro_nome,
                itens=[_out(i, codigo=produtos[i.produto_id].codigo, descricao=produtos[i.produto_id].descricao)
                       for i in x.itens])


@router.get("/separacoes")
def listar_separacoes(estado: str | None = None, ctx: Contexto = Depends(perm(SEP, "consultar")),
                      db: Session = Depends(get_db)):
    stmt = select(Separacao).where(Separacao.filial_id.in_(ctx.filiais_ids))
    if estado:
        stmt = stmt.where(Separacao.estado == estado)
    return [_separacao_out(db, x) for x in db.scalars(stmt.order_by(Separacao.id.desc()).limit(300))]


@router.get("/separacoes/pedidos")
def pedidos_para_separar(ctx: Contexto = Depends(perm(SEP, "consultar")), db: Session = Depends(get_db)):
    grupos = operacao.pedidos_agrupaveis(db, ctx.filiais_ids)
    ativos = set(db.scalars(select(Separacao.movimento_id).where(Separacao.estado.in_(operacao.SEPARACAO_ATIVA))))
    return [{**p, "cliente": g["cliente"]} for g in grupos for p in g["pedidos"] if p["id"] not in ativos]


@router.get("/separacoes/{id}")
def obter_separacao(id: int, ctx: Contexto = Depends(perm(SEP, "consultar")), db: Session = Depends(get_db)):
    return _separacao_out(db, _obter(db, Separacao, id, ctx))


@router.post("/separacoes", status_code=201)
def criar_separacao(dados: s.SeparacaoIn, ctx: Contexto = Depends(perm(SEP, "incluir")),
                    db: Session = Depends(get_db)):
    return _confirmar(db, _separacao_out(db, operacao.criar_separacao(db, ctx.exigir_filial(), dados)))


@router.post("/separacoes/{id}/apontar")
def apontar_separacao(id: int, dados: s.ApontarSeparacaoIn, ctx: Contexto = Depends(perm(SEP, "alterar")),
                      db: Session = Depends(get_db)):
    x = operacao.apontar_separacao(db, _obter(db, Separacao, id, ctx), dados)
    return _confirmar(db, _separacao_out(db, x))


@router.post("/separacoes/{id}/conferir")
def conferir_separacao(id: int, dados: s.ConferirSeparacaoIn, ctx: Contexto = Depends(perm(SEP, "conferir")),
                       db: Session = Depends(get_db)):
    x = operacao.conferir_separacao(db, _obter(db, Separacao, id, ctx), dados)
    return _confirmar(db, _separacao_out(db, x))


@router.post("/separacoes/{id}/faturar", status_code=201)
def faturar_separacao(id: int, ctx: Contexto = Depends(perm(SEP, "faturar")), db: Session = Depends(get_db)):
    x = _obter(db, Separacao, id, ctx)
    ctx.exigir("MOV_VENDA", "faturar")
    nota = operacao.faturar_separacao(db, x)
    db.commit()
    return {**_separacao_out(db, x), "nota_numero": nota.numero, "nota_chave": nota.chave_acesso}


@router.post("/separacoes/{id}/cancelar")
def cancelar_separacao(id: int, dados: CancelarIn, ctx: Contexto = Depends(perm(SEP, "cancelar")),
                       db: Session = Depends(get_db)):
    x = operacao.cancelar_separacao(db, _obter(db, Separacao, id, ctx), dados.motivo)
    return _confirmar(db, _separacao_out(db, x))


# ---- faturamento agrupado ---------------------------------------------------------------------------------------------

@router.get("/faturamento/agrupaveis")
def agrupaveis(ctx: Contexto = Depends(perm(FAT, "consultar")), db: Session = Depends(get_db)):
    return operacao.pedidos_agrupaveis(db, ctx.filiais_ids)


@router.get("/faturamento")
def historico_faturamento(ctx: Contexto = Depends(perm(FAT, "consultar")), db: Session = Depends(get_db)):
    lista = list(db.scalars(select(Faturamento).where(Faturamento.filial_id.in_(ctx.filiais_ids))
                            .order_by(Faturamento.id.desc()).limit(300)))
    clientes = _nomes(db, Parceiro, [f.cliente_id for f in lista])
    notas = {m.id: m for m in db.scalars(select(Movimento).where(Movimento.id.in_([f.nota_id for f in lista])))}
    return [_out(f, cliente=clientes.get(f.cliente_id), nota_numero=notas[f.nota_id].numero,
                 nota_status=notas[f.nota_id].status) for f in lista]


@router.post("/faturamento/agrupado", status_code=201)
def faturar_agrupado(dados: s.FaturarAgrupadoIn, ctx: Contexto = Depends(perm(FAT, "faturar")),
                     db: Session = Depends(get_db)):
    ctx.exigir("MOV_VENDA", "faturar")
    f = operacao.faturar_agrupado(db, ctx.exigir_filial(), dados.pedidos, dados.data)
    db.commit()
    nota = db.get(Movimento, f.nota_id)
    return _out(f, nota_numero=nota.numero, nota_chave=nota.chave_acesso, nota_status=nota.status)


# ---- expedição: cargas e romaneio --------------------------------------------------------------------------------------

def _carga_out(db: Session, c: Carga) -> dict:
    notas = {m.id: m for m in db.scalars(select(Movimento).where(Movimento.id.in_([n.nota_id for n in c.notas])))}
    return _out(c, notas=[_out(n, numero=notas[n.nota_id].numero, cliente=notas[n.nota_id].parceiro_nome,
                               valor=notas[n.nota_id].valor_total) for n in c.notas])


@router.get("/cargas")
def listar_cargas(estado: str | None = None, ctx: Contexto = Depends(perm(EXP, "consultar")),
                  db: Session = Depends(get_db)):
    stmt = select(Carga).where(Carga.filial_id.in_(ctx.filiais_ids))
    if estado:
        stmt = stmt.where(Carga.estado == estado)
    return [_carga_out(db, c) for c in db.scalars(stmt.order_by(Carga.id.desc()).limit(300))]


@router.get("/cargas/notas-disponiveis")
def notas_para_carga(ctx: Contexto = Depends(perm(EXP, "consultar")), db: Session = Depends(get_db)):
    hoje = date.today()
    em_carga = set(db.scalars(select(CargaNota.nota_id).join(Carga).where(
        Carga.estado.in_(("MONTAGEM", "EXPEDIDA", "ENTREGUE")))))
    notas = analise.notas_de_venda(db, ctx.filiais_ids, hoje - timedelta(days=60), hoje)
    return [{"id": n.id, "numero": n.numero, "cliente": n.parceiro_nome, "data_emissao": n.data_emissao,
             "valor_total": n.valor_total, "peso": operacao.peso_da_nota(n)}
            for n in notas if n.id not in em_carga and n.tipo.efeito_estoque == "SAIDA"]


@router.get("/cargas/{id}")
def obter_carga(id: int, ctx: Contexto = Depends(perm(EXP, "consultar")), db: Session = Depends(get_db)):
    return _carga_out(db, _obter(db, Carga, id, ctx))


@router.get("/cargas/{id}/romaneio")
def romaneio(id: int, ctx: Contexto = Depends(perm(EXP, "consultar")), db: Session = Depends(get_db)):
    return operacao.romaneio(db, _obter(db, Carga, id, ctx))


@router.post("/cargas", status_code=201)
def criar_carga(dados: s.CargaIn, ctx: Contexto = Depends(perm(EXP, "incluir")), db: Session = Depends(get_db)):
    return _confirmar(db, _carga_out(db, operacao.salvar_carga(db, ctx.exigir_filial(), dados)))


@router.put("/cargas/{id}")
def alterar_carga(id: int, dados: s.CargaIn, ctx: Contexto = Depends(perm(EXP, "alterar")),
                  db: Session = Depends(get_db)):
    c = _obter(db, Carga, id, ctx)
    from app.modules.core.models import Filial
    return _confirmar(db, _carga_out(db, operacao.salvar_carga(db, db.get(Filial, c.filial_id), dados, c)))


@router.post("/cargas/{id}/expedir")
def expedir_carga(id: int, dados: s.ExpedirIn, ctx: Contexto = Depends(perm(EXP, "expedir")),
                  db: Session = Depends(get_db)):
    return _confirmar(db, _carga_out(db, operacao.expedir_carga(db, _obter(db, Carga, id, ctx), dados)))


@router.post("/cargas/{id}/entregar")
def entregar(id: int, dados: s.EntregaIn, ctx: Contexto = Depends(perm(EXP, "alterar")),
             db: Session = Depends(get_db)):
    return _confirmar(db, _carga_out(db, operacao.registrar_entrega(db, _obter(db, Carga, id, ctx), dados)))


@router.post("/cargas/{id}/cancelar")
def cancelar_carga(id: int, dados: CancelarIn, ctx: Contexto = Depends(perm(EXP, "cancelar")),
                   db: Session = Depends(get_db)):
    return _confirmar(db, _carga_out(db, operacao.cancelar_carga(db, _obter(db, Carga, id, ctx), dados.motivo)))


# ---- trocas --------------------------------------------------------------------------------------------------------------

def _troca_out(db: Session, t: Troca) -> dict:
    produtos = _produtos(db, [i.produto_id for i in t.itens] + [i.produto_novo_id for i in t.itens])
    nota = db.get(Movimento, t.nota_origem_id)
    numeros = {m.id: m.numero for m in db.scalars(select(Movimento).where(
        Movimento.id.in_([x for x in (t.devolucao_id, t.nota_nova_id, t.pedido_id) if x])))}
    return _out(t, nota_origem_numero=nota.numero, cliente=nota.parceiro_nome,
                devolucao_numero=numeros.get(t.devolucao_id), nota_nova_numero=numeros.get(t.nota_nova_id),
                pedido_numero=numeros.get(t.pedido_id), diferenca=t.valor_novo - t.valor_devolvido,
                itens=[_out(i, produto=produtos[i.produto_id].codigo, produto_novo=produtos[i.produto_novo_id].codigo)
                       for i in t.itens])


@router.get("/trocas")
def listar_trocas(estado: str | None = None, ctx: Contexto = Depends(perm(TRC, "consultar")),
                  db: Session = Depends(get_db)):
    stmt = select(Troca).where(Troca.filial_id.in_(ctx.filiais_ids))
    if estado:
        stmt = stmt.where(Troca.estado == estado)
    return [_troca_out(db, t) for t in db.scalars(stmt.order_by(Troca.id.desc()).limit(300))]


@router.get("/trocas/nota/{id}")
def itens_da_nota(id: int, ctx: Contexto = Depends(perm(TRC, "consultar")), db: Session = Depends(get_db)):
    nota = operacao.nota_de_venda(db, id, ctx.filiais_ids)
    return {"id": nota.id, "numero": nota.numero, "cliente": nota.parceiro_nome, "data_emissao": nota.data_emissao,
            "prazo_troca": nota.data_emissao + timedelta(days=operacao.PRAZO_TROCA_DIAS),
            "itens": [{"id": i.id, "produto_id": i.produto_id, "codigo": i.produto_codigo,
                       "descricao": i.produto_descricao, "quantidade": i.quantidade,
                       "saldo": i.quantidade - i.quantidade_devolvida, "preco_unitario": i.preco_unitario}
                      for i in nota.itens]}


@router.get("/trocas/{id}")
def obter_troca(id: int, ctx: Contexto = Depends(perm(TRC, "consultar")), db: Session = Depends(get_db)):
    return _troca_out(db, _obter(db, Troca, id, ctx))


@router.post("/trocas", status_code=201)
def abrir_troca(dados: s.TrocaIn, ctx: Contexto = Depends(perm(TRC, "incluir")), db: Session = Depends(get_db)):
    return _confirmar(db, _troca_out(db, operacao.abrir_troca(db, ctx.exigir_filial(), dados)))


@router.post("/trocas/{id}/aprovar")
def aprovar_troca(id: int, ctx: Contexto = Depends(perm(TRC, "aprovar")), db: Session = Depends(get_db)):
    t = operacao.aprovar_troca(db, _obter(db, Troca, id, ctx), ctx.usuario.id)
    return _confirmar(db, _troca_out(db, t))


@router.post("/trocas/{id}/executar")
def executar_troca(id: int, ctx: Contexto = Depends(perm(TRC, "executar")), db: Session = Depends(get_db)):
    t = _obter(db, Troca, id, ctx)
    ctx.exigir("MOV_VENDA", "devolver")
    ctx.exigir("MOV_VENDA", "faturar")
    return _confirmar(db, _troca_out(db, operacao.executar_troca(db, t)))


@router.post("/trocas/{id}/cancelar")
def cancelar_troca(id: int, dados: CancelarIn, ctx: Contexto = Depends(perm(TRC, "cancelar")),
                   db: Session = Depends(get_db)):
    return _confirmar(db, _troca_out(db, operacao.cancelar_troca(db, _obter(db, Troca, id, ctx), dados.motivo)))


# ---- contratos comerciais ----------------------------------------------------------------------------------------------

def _contrato_out(db: Session, c: Contrato) -> dict:
    return _out(c, cliente=_nomes(db, Parceiro, [c.cliente_id]).get(c.cliente_id),
                reajustes=[_out(r) for r in c.reajustes],
                versoes=[{"id": v.id, "versao": v.versao, "inicio": v.inicio, "fim": v.fim, "estado": v.estado,
                          "valor_mensal": v.valor_mensal}
                         for v in db.scalars(select(Contrato).where(Contrato.coligada_id == c.coligada_id,
                                                                    Contrato.numero == c.numero)
                                             .order_by(Contrato.versao))],
                janela_renovacao=c.fim - timedelta(days=c.aviso_previo_dias))


@router.get("/contratos")
def listar_contratos(estado: str | None = None, cliente_id: int | None = None,
                     ctx: Contexto = Depends(perm(CTR, "consultar")), db: Session = Depends(get_db)):
    stmt = select(Contrato).where(Contrato.coligada_id == ctx.coligada.id, Contrato.filial_id.in_(ctx.filiais_ids))
    if estado:
        stmt = stmt.where(Contrato.estado == estado)
    if cliente_id:
        stmt = stmt.where(Contrato.cliente_id == cliente_id)
    return [_contrato_out(db, c) for c in db.scalars(stmt.order_by(Contrato.numero.desc(), Contrato.versao.desc())
                                                     .limit(300))]


@router.get("/contratos/{id}")
def obter_contrato(id: int, ctx: Contexto = Depends(perm(CTR, "consultar")), db: Session = Depends(get_db)):
    return _contrato_out(db, _obter(db, Contrato, id, ctx))


@router.post("/contratos", status_code=201)
def criar_contrato(dados: s.ContratoIn, ctx: Contexto = Depends(perm(CTR, "incluir")),
                   db: Session = Depends(get_db)):
    c = operacao.salvar_contrato(db, ctx.coligada.id, ctx.exigir_filial(), dados)
    return _confirmar(db, _contrato_out(db, c))


@router.put("/contratos/{id}")
def alterar_contrato(id: int, dados: s.ContratoIn, ctx: Contexto = Depends(perm(CTR, "alterar")),
                     db: Session = Depends(get_db)):
    c = _obter(db, Contrato, id, ctx)
    from app.modules.core.models import Filial
    c = operacao.salvar_contrato(db, ctx.coligada.id, db.get(Filial, c.filial_id), dados, c)
    return _confirmar(db, _contrato_out(db, c))


@router.post("/contratos/renovar-automaticos")
def renovar_automaticos(ctx: Contexto = Depends(perm(CTR, "renovar")), db: Session = Depends(get_db)):
    novos = operacao.renovar_automaticos(db, ctx.coligada.id)
    return _confirmar(db, {"renovados": len(novos), "contratos": [c.id for c in novos]})


@router.post("/contratos/{id}/reajustar")
def reajustar(id: int, dados: s.ReajusteIn, ctx: Contexto = Depends(perm(CTR, "reajustar")),
              db: Session = Depends(get_db)):
    c = _obter(db, Contrato, id, ctx)
    operacao.reajustar(db, c, dados)
    return _confirmar(db, _contrato_out(db, c))


@router.post("/contratos/{id}/renovar", status_code=201)
def renovar(id: int, dados: s.RenovarIn, ctx: Contexto = Depends(perm(CTR, "renovar")),
            db: Session = Depends(get_db)):
    nova = operacao.renovar(db, _obter(db, Contrato, id, ctx), dados)
    return _confirmar(db, _contrato_out(db, nova))


@router.post("/contratos/{id}/encerrar")
def encerrar_contrato(id: int, dados: CancelarIn, ctx: Contexto = Depends(perm(CTR, "cancelar")),
                      db: Session = Depends(get_db)):
    c = operacao.encerrar_contrato(db, _obter(db, Contrato, id, ctx), dados.motivo)
    return _confirmar(db, _contrato_out(db, c))


# ---- garantias por item ----------------------------------------------------------------------------------------------------

@router.get("/politicas-garantia")
def listar_politicas_garantia(ctx: Contexto = Depends(perm(GAR, "consultar")), db: Session = Depends(get_db)):
    lista = list(db.scalars(select(PoliticaGarantia).where(PoliticaGarantia.coligada_id == ctx.coligada.id)))
    produtos = _produtos(db, [p.produto_id for p in lista])
    return [_out(p, produto=produtos[p.produto_id].codigo if p.produto_id in produtos else None) for p in lista]


@router.post("/politicas-garantia", status_code=201)
def criar_politica_garantia(dados: s.PoliticaGarantiaIn, ctx: Contexto = Depends(perm(GAR, "incluir")),
                            db: Session = Depends(get_db)):
    return _confirmar(db, _out(operacao.salvar_politica_garantia(db, ctx.coligada.id, dados)))


@router.put("/politicas-garantia/{id}")
def alterar_politica_garantia(id: int, dados: s.PoliticaGarantiaIn, ctx: Contexto = Depends(perm(GAR, "alterar")),
                              db: Session = Depends(get_db)):
    p = _obter(db, PoliticaGarantia, id, ctx)
    return _confirmar(db, _out(operacao.salvar_politica_garantia(db, ctx.coligada.id, dados, p)))


@router.get("/garantias")
def listar_garantias(nota_id: int | None = None, cliente_id: int | None = None, situacao: str | None = None,
                     ctx: Contexto = Depends(perm(GAR, "consultar")), db: Session = Depends(get_db)):
    from app.modules.servicos import service as servicos
    from app.modules.servicos.models import Garantia
    stmt = select(GarantiaItem).where(GarantiaItem.coligada_id == ctx.coligada.id)
    if nota_id:
        stmt = stmt.where(GarantiaItem.nota_id == nota_id)
    saida = []
    for gi in db.scalars(stmt.order_by(GarantiaItem.id.desc()).limit(500)):
        g = db.get(Garantia, gi.garantia_id)
        nota = db.get(Movimento, gi.nota_id)
        if nota.filial_id not in ctx.filiais_ids or (cliente_id and g.cliente_id != cliente_id):
            continue
        item = db.get(MovimentoItem, gi.movimento_item_id)
        sit = servicos.situacao_garantia(g)
        if situacao and sit != situacao:
            continue
        saida.append(_out(gi, nota_numero=nota.numero, cliente=nota.parceiro_nome, produto=item.produto_codigo,
                          descricao=item.produto_descricao, quantidade=item.quantidade, data_inicio=g.data_inicio,
                          data_fim=g.data_fim, prazo_dias=g.prazo_dias, cobertura=g.cobertura, situacao=sit,
                          ocorrencias=[{"id": o.id, "data": o.data, "problema": o.problema, "decisao": o.decisao,
                                        "justificativa": o.justificativa} for o in g.ocorrencias]))
    return saida


@router.post("/garantias/gerar", status_code=201)
def gerar_garantias(dados: s.GerarGarantiasIn, ctx: Contexto = Depends(perm(GAR, "incluir")),
                    db: Session = Depends(get_db)):
    return _confirmar(db, operacao.gerar_garantias(db, ctx.coligada.id, ctx.filiais_ids, dados.nota_id))


@router.post("/garantias/{id}/acionar", status_code=201)
def acionar_garantia(id: int, dados: s.AcionarGarantiaIn, ctx: Contexto = Depends(perm(GAR, "alterar")),
                     db: Session = Depends(get_db)):
    o = operacao.acionar_garantia(db, _obter(db, GarantiaItem, id, ctx), dados)
    db.commit()
    return {"id": o.id, "data": o.data, "problema": o.problema, "decisao": o.decisao,
            "justificativa": o.justificativa}


# ---- comissões ------------------------------------------------------------------------------------------------------------

@router.post("/comissoes/apurar")
def apurar_comissoes(dados: s.ApurarComissoesIn, ctx: Contexto = Depends(perm(COM, "incluir")),
                     db: Session = Depends(get_db)):
    return _confirmar(db, analise.apurar_comissoes(db, ctx.coligada.id, ctx.filiais_ids, dados.competencia))


@router.get("/comissoes/extrato")
def extrato_comissoes(competencia: str | None = Query(default=None, pattern=s.COMPETENCIA),
                      beneficiario_tipo: str | None = None, beneficiario_id: int | None = None,
                      ctx: Contexto = Depends(perm(COM, "consultar")), db: Session = Depends(get_db)):
    return analise.extrato_comissoes(db, ctx.coligada.id, competencia, beneficiario_tipo, beneficiario_id)


@router.post("/comissoes/ajustes", status_code=201)
def ajuste_comissao(dados: s.AjusteComissaoIn, ctx: Contexto = Depends(perm(COM, "incluir")),
                    db: Session = Depends(get_db)):
    return _confirmar(db, _out(analise.ajuste_comissao(db, ctx.coligada.id, dados)))


@router.get("/comissoes/pagamentos")
def listar_pagamentos(ctx: Contexto = Depends(perm(COM, "consultar")), db: Session = Depends(get_db)):
    from app.modules.financeiro import service as financeiro
    lista = list(db.scalars(select(ComissaoPagamento).where(ComissaoPagamento.coligada_id == ctx.coligada.id)
                            .order_by(ComissaoPagamento.id.desc()).limit(300)))
    favorecidos = _nomes(db, Parceiro, [p.favorecido_id for p in lista])
    saida = []
    for p in lista:
        titulos = financeiro.titulos_da_origem(db, "COMISSAO", p.id)
        saida.append(_out(p, favorecido=favorecidos.get(p.favorecido_id),
                          titulos=[{"id": t.id, "numero": t.numero, "valor": t.valor, "saldo": t.saldo,
                                    "status": t.status, "vencimento": t.vencimento} for t in titulos]))
    return saida


@router.post("/comissoes/pagamentos", status_code=201)
def pagar_comissoes(dados: s.PagarComissoesIn, ctx: Contexto = Depends(perm(COM, "pagar")),
                    db: Session = Depends(get_db)):
    p = analise.pagar_comissoes(db, ctx.coligada.id, ctx.exigir_filial(), dados)
    return _confirmar(db, _out(p))


@router.post("/comissoes/pagamentos/{id}/cancelar")
def cancelar_pagamento(id: int, dados: CancelarIn, ctx: Contexto = Depends(perm(COM, "cancelar")),
                       db: Session = Depends(get_db)):
    p = analise.cancelar_pagamento(db, _obter(db, ComissaoPagamento, id, ctx), dados.motivo)
    return _confirmar(db, _out(p))


# ---- catálogo B2B --------------------------------------------------------------------------------------------------------

def _catalogo_out(db: Session, c: Catalogo) -> dict:
    produtos = _produtos(db, [i.produto_id for i in c.itens])
    clientes = _nomes(db, Parceiro, [x.cliente_id for x in c.clientes])
    return _out(c, itens=[_out(i, codigo=produtos[i.produto_id].codigo, descricao=produtos[i.produto_id].descricao,
                               preco_efetivo=analise.preco_catalogo(db, c, i)) for i in c.itens],
                clientes=[{"cliente_id": x.cliente_id, "cliente": clientes.get(x.cliente_id)} for x in c.clientes])


@router.get("/catalogos")
def listar_catalogos(ctx: Contexto = Depends(perm(CAT, "consultar")), db: Session = Depends(get_db)):
    return [_catalogo_out(db, c) for c in db.scalars(select(Catalogo).where(Catalogo.coligada_id == ctx.coligada.id)
                                                     .order_by(Catalogo.codigo))]


@router.get("/catalogos/{id}")
def obter_catalogo(id: int, ctx: Contexto = Depends(perm(CAT, "consultar")), db: Session = Depends(get_db)):
    return _catalogo_out(db, _obter(db, Catalogo, id, ctx))


@router.post("/catalogos", status_code=201)
def criar_catalogo(dados: s.CatalogoIn, ctx: Contexto = Depends(perm(CAT, "incluir")),
                   db: Session = Depends(get_db)):
    return _confirmar(db, _catalogo_out(db, analise.salvar_catalogo(db, ctx.coligada.id, dados)))


@router.put("/catalogos/{id}")
def alterar_catalogo(id: int, dados: s.CatalogoIn, ctx: Contexto = Depends(perm(CAT, "alterar")),
                     db: Session = Depends(get_db)):
    c = analise.salvar_catalogo(db, ctx.coligada.id, dados, _obter(db, Catalogo, id, ctx))
    return _confirmar(db, _catalogo_out(db, c))


@router.post("/catalogos/{id}/publicar")
def publicar_catalogo(id: int, ctx: Contexto = Depends(perm(CAT, "publicar")), db: Session = Depends(get_db)):
    return _confirmar(db, _catalogo_out(db, analise.publicar_catalogo(db, _obter(db, Catalogo, id, ctx))))


@router.post("/catalogos/{id}/encerrar")
def encerrar_catalogo(id: int, ctx: Contexto = Depends(perm(CAT, "publicar")), db: Session = Depends(get_db)):
    return _confirmar(db, _catalogo_out(db, analise.encerrar_catalogo(db, _obter(db, Catalogo, id, ctx))))


@router.get("/catalogos/{id}/vitrine")
def vitrine(id: int, cliente_id: int, ctx: Contexto = Depends(perm(CAT, "consultar")),
            db: Session = Depends(get_db)):
    return analise.vitrine(db, _obter(db, Catalogo, id, ctx), cliente_id, ctx.exigir_filial())


@router.get("/catalogos/{id}/pedidos")
def pedidos_do_catalogo(id: int, ctx: Contexto = Depends(perm(CAT, "consultar")), db: Session = Depends(get_db)):
    c = _obter(db, Catalogo, id, ctx)
    lista = list(db.scalars(select(PedidoB2B).where(PedidoB2B.catalogo_id == c.id).order_by(PedidoB2B.id.desc())))
    clientes = _nomes(db, Parceiro, [p.cliente_id for p in lista])
    pedidos = {m.id: m for m in db.scalars(select(Movimento).where(Movimento.id.in_([p.movimento_id for p in lista])))}
    return [_out(p, cliente=clientes.get(p.cliente_id), pedido_numero=pedidos[p.movimento_id].numero,
                 pedido_status=pedidos[p.movimento_id].status) for p in lista]


@router.post("/catalogos/{id}/pedidos", status_code=201)
def pedido_b2b(id: int, dados: s.PedidoB2BIn, ctx: Contexto = Depends(perm(CAT, "incluir")),
               db: Session = Depends(get_db)):
    c = _obter(db, Catalogo, id, ctx)
    ctx.exigir("MOV_VENDA", "incluir")
    p = analise.pedido_b2b(db, c, ctx.exigir_filial(), dados)
    db.commit()
    return _out(p, pedido_numero=db.get(Movimento, p.movimento_id).numero)


# ---- revenue operations e relatórios ----------------------------------------------------------------------------------

@router.get("/revops")
def revops(de: date | None = None, ate: date | None = None, ctx: Contexto = Depends(perm(REV, "consultar")),
           db: Session = Depends(get_db)):
    ate = ate or date.today()
    de = de or ate.replace(day=1)
    return _confirmar(db, analise.revops(db, ctx.coligada.id, ctx.filiais_ids, de, ate))


@router.get("/relatorios/{tipo}")
def relatorio(tipo: str, de: date | None = None, ate: date | None = None,
              ctx: Contexto = Depends(perm(REV, "consultar")), db: Session = Depends(get_db)):
    ate = ate or date.today()
    de = de or ate.replace(day=1)
    return analise.relatorio(db, ctx.filiais_ids, tipo, de, ate)


_ = Decimal  # tipos usados nas anotações dos schemas

# claude-2 — V10 pacote C: QR do evento (AUT-036, V10-MKT-02)
@router.get("/eventos-marketing")
def eventos_com_qr(ctx: Contexto = Depends(perm(LEA, "consultar")), db: Session = Depends(get_db)):
    from app.modules.expansao.motor import RegistroExpansao
    return [{"id": r.id, "numero": r.numero, "titulo": r.titulo, "estado": r.estado}
            for r in db.scalars(select(RegistroExpansao).where(RegistroExpansao.coligada_id == ctx.coligada.id,
                                                              RegistroExpansao.tipo == "evento_marketing")
                                .order_by(RegistroExpansao.id.desc()).limit(100))]


@router.get("/eventos-marketing/qr-matriz")
def matriz_do_qr(texto: str = Query(max_length=300), ctx: Contexto = Depends(perm(LEA, "consultar"))):
    from app.modules.comercial import captacao
    return {"modulos": captacao.matriz_qr(texto)}


@router.get("/eventos-marketing/{registro_id}/qr")
def qr_do_evento(registro_id: int, ctx: Contexto = Depends(perm(LEA, "consultar")), db: Session = Depends(get_db)):
    """Token que abre o check-in público (o front monta o endereço com a origem do site e desenha o QR)."""
    from app.modules.comercial import captacao
    from app.modules.expansao.motor import RegistroExpansao
    r = db.get(RegistroExpansao, registro_id)
    if r is None or r.tipo != "evento_marketing" or r.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Evento não encontrado")
    token = captacao.token_do_evento(r.id)
    return {"titulo": r.titulo, "estado": r.estado, "token": token, "caminho": f"/evento/{token}",
            "aberto": r.estado == "INSCRICOES_ABERTAS"}

