"""Rotas dos cadastros mestres complementares (fornecedor, crédito do cliente, contatos e endereços, marcas e
famílias, unidades de medida e classificações fiscais)."""
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from app.download_seguro import resposta_arquivo  # claude-2 — pentest PT13
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import OrmModel, RegraNegocio
from app.crud import crud_router
from app.database import get_db
from app.modules.cadastros import mestres
from app.modules.cadastros.mestres_models import (
    AvaliacaoFornecedor, BloqueioCredito, ClassificacaoFiscal, Colecao, ContatoParceiro, ConversaoUnidade,
    DocumentoFornecedor, EnderecoParceiro, FamiliaProduto, HomologacaoFornecedor, ImagemProduto,
    LimiteCreditoCondicao, LimiteCreditoGrupo, Marca, PerfilCliente, ProdutoClassificacao, RegraUfClassificacao,
    UnidadeMedida,
)
from app.modules.cadastros.models import GrupoParceiro, Parceiro, Produto
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/cadastros", tags=["Cadastros mestres"])
PAR, PROD, HOM, CRED, CLAS = "CAD_PARCEIROS", "CAD_PRODUTOS", "CAD_HOMOLOGACAO", "CAD_CREDITO", "FIS_REGRAS"
TAMANHO_ARQUIVO = 5 * 1024 * 1024


def _linha(obj, *excluir: str) -> dict:
    return {c.key: getattr(obj, c.key) for c in obj.__mapper__.column_attrs if c.key not in excluir}


def _parceiro(db: Session, id: int, ctx: Contexto, papel: str | None = None) -> Parceiro:
    p = db.get(Parceiro, id)
    if p is None or p.coligada_id not in (None, ctx.coligada.id):
        raise HTTPException(404, "Parceiro não encontrado")
    if papel == "FORNECEDOR" and not p.eh_fornecedor:
        raise RegraNegocio("Parceiro não é fornecedor")
    if papel == "CLIENTE" and not p.eh_cliente:
        raise RegraNegocio("Parceiro não é cliente")
    return p


async def _ler(arquivo: UploadFile, imagem: bool = False) -> bytes:
    conteudo = await arquivo.read()
    if len(conteudo) > TAMANHO_ARQUIVO:
        raise RegraNegocio("Arquivo maior que 5 MB")
    if imagem and not (arquivo.content_type or "").startswith("image/"):
        raise RegraNegocio("Envie uma imagem (PNG, JPG, WEBP)")
    return conteudo


def _baixar(conteudo: bytes | None, nome: str | None, tipo: str | None) -> Response:
    if not conteudo:
        raise HTTPException(404, "Sem arquivo")
    return resposta_arquivo(conteudo, nome, tipo) # claude-2 — pentest PT13


# ---- fornecedor (ERP-0013) ----------------------------------------------------------------------

class HomologacaoIn(BaseModel):
    categoria: str | None = Field(default=None, max_length=60)
    risco_compliance: Literal["BAIXO", "MEDIO", "ALTO"] = "MEDIO"
    bloqueio_compra: bool = False
    bloqueio_pagamento: bool = False
    motivo_bloqueio: str | None = Field(default=None, max_length=300)
    moeda: str = Field(default="BRL", min_length=3, max_length=3)
    condicao_id: int | None = None
    validade: date | None = None
    observacao: str | None = None


class SituacaoIn(BaseModel):
    situacao: Literal["EM_HOMOLOGACAO", "HOMOLOGADO", "SUSPENSO", "REPROVADO"]
    motivo: str | None = Field(default=None, max_length=300)


class AvaliacaoIn(BaseModel):
    data: date | None = None
    qualidade: int = Field(ge=1, le=5)
    prazo: int = Field(ge=1, le=5)
    preco: int = Field(ge=1, le=5)
    atendimento: int = Field(ge=1, le=5)
    comentario: str | None = Field(default=None, max_length=500)


def _documento_out(d: DocumentoFornecedor) -> dict:
    return {**_linha(d, "arquivo"), "situacao": mestres.situacao_documento(d), "tem_arquivo": bool(d.arquivo_nome)}


@router.get("/fornecedores/documentos-vencendo")
def documentos_vencendo(dias: int = 30, ctx: Contexto = Depends(perm(HOM, "consultar")), db: Session = Depends(get_db)):
    limite = date.fromordinal(date.today().toordinal() + dias)
    saida = []
    for d, p in db.execute(select(DocumentoFornecedor, Parceiro).join(Parceiro, Parceiro.id == DocumentoFornecedor.parceiro_id)
                           .where(DocumentoFornecedor.validade.is_not(None), DocumentoFornecedor.validade <= limite)
                           .order_by(DocumentoFornecedor.validade)):
        if p.coligada_id in (None, ctx.coligada.id):
            saida.append({**_documento_out(d), "fornecedor": p.nome})
    return saida


@router.get("/fornecedores/{id}/ficha")
def ficha_fornecedor(id: int, ctx: Contexto = Depends(perm(HOM, "consultar")), db: Session = Depends(get_db)):
    from app.modules.bancario.models import Favorecido
    p = _parceiro(db, id, ctx, "FORNECEDOR")
    h = mestres.homologacao(db, id)
    docs = db.scalars(select(DocumentoFornecedor).where(DocumentoFornecedor.parceiro_id == id)
                      .order_by(DocumentoFornecedor.tipo)).all()
    bancos = db.scalars(select(Favorecido).where(Favorecido.parceiro_id == id, Favorecido.ativo.is_(True))).all()
    try:
        mestres.fornecedor_apto(db, p)
        apto, motivo = True, None
    except RegraNegocio as e:
        apto, motivo = False, str(e)
    return {"parceiro": {"id": p.id, "nome": p.nome, "cpf_cnpj": p.cpf_cnpj, "bloqueado": p.bloqueado},
            "homologacao": _linha(h) if h else None, "apto_para_compra": apto, "motivo": motivo,
            "certidoes_vigentes": not mestres.documentos_pendentes(db, id),
            "documentos": [_documento_out(d) for d in docs], "indice": mestres.indice_fornecedor(db, id),
            "avaliacoes": [_linha(a) for a in db.scalars(select(AvaliacaoFornecedor).where(
                AvaliacaoFornecedor.parceiro_id == id).order_by(AvaliacaoFornecedor.data.desc()).limit(20))],
            "bancos": [{"id": b.id, "banco": b.codigo_banco, "agencia": b.agencia, "conta": b.conta,
                        "conta_dv": b.conta_dv, "titular": b.nome, "documento_titular": b.cpf_cnpj,
                        "chave_pix": b.chave_pix, "titularidade_conferida": b.titularidade_conferida,
                        "mesmo_titular": b.cpf_cnpj[:8] == p.cpf_cnpj[:8], "status": b.status_aprovacao} for b in bancos]}


@router.put("/fornecedores/{id}/homologacao")
def salvar_homologacao(id: int, dados: HomologacaoIn, ctx: Contexto = Depends(perm(HOM, "alterar")),
                       db: Session = Depends(get_db)):
    _parceiro(db, id, ctx, "FORNECEDOR")
    if (dados.bloqueio_compra or dados.bloqueio_pagamento) and not (dados.motivo_bloqueio or "").strip():
        raise RegraNegocio("Bloqueio exige motivo")
    h = mestres.homologacao(db, id)
    if h is None:
        h = HomologacaoFornecedor(parceiro_id=id)
        db.add(h)
    for campo, valor in dados.model_dump().items():
        setattr(h, campo, valor.upper() if campo == "moeda" else valor)
    db.commit()
    return _linha(h)


@router.post("/fornecedores/{id}/homologacao/situacao")
def situacao_homologacao(id: int, dados: SituacaoIn, ctx: Contexto = Depends(perm(HOM, "aprovar")),
                         db: Session = Depends(get_db)):
    _parceiro(db, id, ctx, "FORNECEDOR")
    h = mestres.homologacao(db, id)
    if h is None:
        h = HomologacaoFornecedor(parceiro_id=id)
        db.add(h)
        db.flush()
    mestres.mudar_situacao_fornecedor(db, h, dados.situacao, ctx.usuario.id, dados.motivo)
    db.commit()
    return _linha(h)


@router.post("/fornecedores/{id}/documentos", status_code=201)
async def anexar_documento(id: int, tipo: str = Form(..., max_length=20), numero: str | None = Form(None),
                           emissao: date | None = Form(None), validade: date | None = Form(None),
                           obrigatorio: str = Form("sim", max_length=5), arquivo: UploadFile | None = File(None),
                           ctx: Contexto = Depends(perm(HOM, "incluir")), db: Session = Depends(get_db)):
    _parceiro(db, id, ctx, "FORNECEDOR")
    if emissao and validade and validade < emissao:
        raise RegraNegocio("Validade antes da emissão")
    d = DocumentoFornecedor(parceiro_id=id, tipo=tipo.upper(), numero=numero, emissao=emissao, validade=validade,
                            obrigatorio=obrigatorio.lower() not in ("nao", "não", "false", "0", "n"))
    if arquivo is not None:
        d.arquivo, d.arquivo_nome, d.arquivo_tipo = await _ler(arquivo), (arquivo.filename or "documento")[:150], \
            arquivo.content_type
    db.add(d)
    db.commit()
    return _documento_out(d)


@router.get("/fornecedores/documentos/{id}/arquivo")
def baixar_documento(id: int, ctx: Contexto = Depends(perm(HOM, "consultar")), db: Session = Depends(get_db)):
    d = db.get(DocumentoFornecedor, id)
    if d is None:
        raise HTTPException(404, "Documento não encontrado")
    _parceiro(db, d.parceiro_id, ctx)
    return _baixar(d.arquivo, d.arquivo_nome, d.arquivo_tipo)


@router.delete("/fornecedores/documentos/{id}", status_code=204)
def excluir_documento(id: int, ctx: Contexto = Depends(perm(HOM, "excluir")), db: Session = Depends(get_db)):
    d = db.get(DocumentoFornecedor, id)
    if d is None:
        raise HTTPException(404, "Documento não encontrado")
    _parceiro(db, d.parceiro_id, ctx)
    db.delete(d)
    db.commit()


@router.post("/fornecedores/{id}/avaliacoes", status_code=201)
def avaliar(id: int, dados: AvaliacaoIn, ctx: Contexto = Depends(perm(HOM, "incluir")), db: Session = Depends(get_db)):
    _parceiro(db, id, ctx, "FORNECEDOR")
    a = mestres.avaliar_fornecedor(db, id, dados.model_dump(), ctx.usuario.id)
    db.commit()
    return {**_linha(a), "indice": mestres.indice_fornecedor(db, id)}


# ---- crédito do cliente (ERP-0014) ---------------------------------------------------------------

class PerfilIn(BaseModel):
    vendedor_id: int | None = None
    tabela_preco_id: int | None = None
    condicao_id: int | None = None
    canal: str | None = Field(default=None, max_length=30)
    segmento: str | None = Field(default=None, max_length=60)
    observacao: str | None = None


class LimiteCondicaoIn(BaseModel):
    condicao_id: int
    limite: Decimal = Field(ge=0)


class BloqueioIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=300)
    inicio: date | None = None
    fim: date | None = None


class LimiteGrupoIn(BaseModel):
    limite: Decimal = Field(ge=0)


class ParametroCreditoIn(BaseModel):
    bloquear_com_vencido_dias: int | None = Field(default=None, ge=1, le=365)
    bloquear_risco_alto: bool = False
    exigir_limite: bool = False


@router.get("/clientes/{id}/credito")
def credito_cliente(id: int, valor: Decimal = Decimal(0), condicao_id: int | None = None,
                    ctx: Contexto = Depends(perm(CRED, "consultar")), db: Session = Depends(get_db)):
    p = _parceiro(db, id, ctx, "CLIENTE")
    perfil = db.scalar(select(PerfilCliente).where(PerfilCliente.parceiro_id == id))
    # claude-2 — CL03 (27/11): crédito, em aberto e risco olham só os títulos da empresa atual
    motivos = mestres.motivos_credito(db, p, valor, condicao_id, coligada_id=ctx.coligada.id)
    em_aberto = mestres._em_aberto(db, [id], ctx.coligada.id)
    return {"parceiro": {"id": p.id, "nome": p.nome, "limite_credito": p.limite_credito,
                         "dias_tolerancia_atraso": p.dias_tolerancia_atraso, "bloqueado": p.bloqueado,
                         "grupo_id": p.grupo_id},
            "perfil": _linha(perfil) if perfil else None, "em_aberto": em_aberto,
            "disponivel": (p.limite_credito - em_aberto) if p.limite_credito > 0 else None,
            "limites_condicao": [_linha(l) for l in db.scalars(select(LimiteCreditoCondicao).where(
                LimiteCreditoCondicao.parceiro_id == id))],
            "bloqueios": [_linha(b) for b in db.scalars(select(BloqueioCredito).where(
                BloqueioCredito.parceiro_id == id).order_by(BloqueioCredito.id.desc()))],
            "risco": mestres.risco_inadimplencia(db, id, coligada_id=ctx.coligada.id),
            "simulacao": {"valor": valor, "condicao_id": condicao_id, "aprovado": not motivos, "motivos": motivos}}


@router.put("/clientes/{id}/perfil")
def salvar_perfil(id: int, dados: PerfilIn, ctx: Contexto = Depends(perm(CRED, "alterar")), db: Session = Depends(get_db)):
    _parceiro(db, id, ctx, "CLIENTE")
    perfil = db.scalar(select(PerfilCliente).where(PerfilCliente.parceiro_id == id))
    if perfil is None:
        perfil = PerfilCliente(parceiro_id=id)
        db.add(perfil)
    for campo, valor in dados.model_dump().items():
        setattr(perfil, campo, valor)
    db.commit()
    return _linha(perfil)


@router.put("/clientes/{id}/limites-condicao")
def salvar_limites(id: int, limites: list[LimiteCondicaoIn], ctx: Contexto = Depends(perm(CRED, "alterar")),
                   db: Session = Depends(get_db)):
    _parceiro(db, id, ctx, "CLIENTE")
    if len({l.condicao_id for l in limites}) != len(limites):
        raise RegraNegocio("Condição repetida")
    for antigo in db.scalars(select(LimiteCreditoCondicao).where(LimiteCreditoCondicao.parceiro_id == id)):
        db.delete(antigo)
    db.flush()
    for l in limites:
        db.add(LimiteCreditoCondicao(parceiro_id=id, **l.model_dump()))
    db.commit()
    return {"limites": len(limites)}


@router.post("/clientes/{id}/bloqueios", status_code=201)
def bloquear(id: int, dados: BloqueioIn, ctx: Contexto = Depends(perm(CRED, "incluir")), db: Session = Depends(get_db)):
    _parceiro(db, id, ctx, "CLIENTE")
    inicio = dados.inicio or date.today()
    if dados.fim and dados.fim < inicio:
        raise RegraNegocio("Fim antes do início")
    b = BloqueioCredito(parceiro_id=id, motivo=dados.motivo, inicio=inicio, fim=dados.fim, usuario_id=ctx.usuario.id)
    db.add(b)
    db.commit()
    return _linha(b)


@router.post("/clientes/bloqueios/{id}/desbloquear")
def desbloquear(id: int, ctx: Contexto = Depends(perm(CRED, "excluir")), db: Session = Depends(get_db)):
    b = db.get(BloqueioCredito, id)
    if b is None:
        raise HTTPException(404, "Bloqueio não encontrado")
    _parceiro(db, b.parceiro_id, ctx)
    mestres.desbloquear(b, ctx.usuario.id)
    db.commit()
    return _linha(b)


@router.put("/grupos-parceiro/{id}/limite")
def limite_grupo(id: int, dados: LimiteGrupoIn, ctx: Contexto = Depends(perm(CRED, "alterar")), db: Session = Depends(get_db)):
    if db.get(GrupoParceiro, id) is None:
        raise HTTPException(404, "Grupo não encontrado")
    lg = db.scalar(select(LimiteCreditoGrupo).where(LimiteCreditoGrupo.grupo_id == id))
    if dados.limite == 0:
        if lg:
            db.delete(lg)
    else:
        if lg is None:
            lg = LimiteCreditoGrupo(grupo_id=id, limite=dados.limite)
            db.add(lg)
        lg.limite = dados.limite
    db.commit()
    return {"grupo_id": id, "limite": dados.limite}


@router.get("/credito/parametros")
def ver_parametros(ctx: Contexto = Depends(perm(CRED, "consultar")), db: Session = Depends(get_db)):
    p = mestres.parametros_credito(db)
    db.commit()
    return _linha(p)


@router.put("/credito/parametros")
def salvar_parametros(dados: ParametroCreditoIn, ctx: Contexto = Depends(perm(CRED, "alterar")), db: Session = Depends(get_db)):
    p = mestres.parametros_credito(db)
    for campo, valor in dados.model_dump().items():
        setattr(p, campo, valor)
    db.commit()
    return _linha(p)


# ---- contatos e endereços (ERP-0015) ---------------------------------------------------------------

class ContatoIn(BaseModel):
    nome: str = Field(min_length=2, max_length=120)
    papel: Literal["COMERCIAL", "FINANCEIRO", "FISCAL", "COBRANCA", "ENTREGA", "COMPRAS", "DIRETORIA"] = "COMERCIAL"
    cargo: str | None = Field(default=None, max_length=80)
    email: str | None = Field(default=None, max_length=160, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    telefone: str | None = Field(default=None, max_length=30)
    principal: bool = False
    inicio_vigencia: date | None = None
    fim_vigencia: date | None = None
    ativo: bool = True


class EnderecoIn(BaseModel):
    tipo: Literal["ENTREGA", "COBRANCA", "FATURAMENTO", "RETIRADA", "OBRA"] = "ENTREGA"
    descricao: str | None = Field(default=None, max_length=80)
    cep: str | None = Field(default=None, pattern=r"^\d{8}$")
    logradouro: str = Field(min_length=3, max_length=150)
    numero: str | None = Field(default=None, max_length=20)
    complemento: str | None = Field(default=None, max_length=80)
    bairro: str | None = Field(default=None, max_length=80)
    cidade: str = Field(min_length=2, max_length=80)
    uf: str = Field(pattern=r"^[A-Za-z]{2}$")
    codigo_ibge: str | None = Field(default=None, pattern=r"^\d{7}$")
    principal: bool = False
    ativo: bool = True


@router.get("/parceiros/{id}/contatos")
def listar_contatos(id: int, ctx: Contexto = Depends(perm(PAR, "consultar")), db: Session = Depends(get_db)):
    _parceiro(db, id, ctx)
    return [_linha(c) for c in db.scalars(select(ContatoParceiro).where(ContatoParceiro.parceiro_id == id)
                                          .order_by(ContatoParceiro.papel, ContatoParceiro.principal.desc(), ContatoParceiro.nome))]


@router.post("/parceiros/{id}/contatos", status_code=201)
def criar_contato(id: int, dados: ContatoIn, ctx: Contexto = Depends(perm(PAR, "alterar")), db: Session = Depends(get_db)):
    _parceiro(db, id, ctx)
    c = mestres.salvar_contato(db, ContatoParceiro(parceiro_id=id, **dados.model_dump()))
    db.commit()
    return _linha(c)


@router.put("/contatos/{id}")
def alterar_contato(id: int, dados: ContatoIn, ctx: Contexto = Depends(perm(PAR, "alterar")), db: Session = Depends(get_db)):
    c = db.get(ContatoParceiro, id)
    if c is None:
        raise HTTPException(404, "Contato não encontrado")
    _parceiro(db, c.parceiro_id, ctx)
    for campo, valor in dados.model_dump().items():
        setattr(c, campo, valor)
    mestres.salvar_contato(db, c)
    db.commit()
    return _linha(c)


@router.delete("/contatos/{id}", status_code=204)
def excluir_contato(id: int, ctx: Contexto = Depends(perm(PAR, "alterar")), db: Session = Depends(get_db)):
    c = db.get(ContatoParceiro, id)
    if c is None:
        raise HTTPException(404, "Contato não encontrado")
    _parceiro(db, c.parceiro_id, ctx)
    db.delete(c)
    db.commit()


@router.get("/parceiros/{id}/enderecos")
def listar_enderecos(id: int, ctx: Contexto = Depends(perm(PAR, "consultar")), db: Session = Depends(get_db)):
    _parceiro(db, id, ctx)
    return [_linha(e) for e in db.scalars(select(EnderecoParceiro).where(EnderecoParceiro.parceiro_id == id)
                                          .order_by(EnderecoParceiro.tipo, EnderecoParceiro.principal.desc()))]


@router.get("/parceiros/{id}/enderecos/{tipo}")
def endereco_do_tipo(id: int, tipo: str, ctx: Contexto = Depends(perm(PAR, "consultar")), db: Session = Depends(get_db)):
    return mestres.endereco_para(db, _parceiro(db, id, ctx), tipo.upper())


@router.post("/parceiros/{id}/enderecos", status_code=201)
def criar_endereco(id: int, dados: EnderecoIn, ctx: Contexto = Depends(perm(PAR, "alterar")), db: Session = Depends(get_db)):
    _parceiro(db, id, ctx)
    e = mestres.salvar_endereco(db, EnderecoParceiro(parceiro_id=id, **{**dados.model_dump(), "uf": dados.uf.upper()}))
    db.commit()
    return _linha(e)


@router.put("/enderecos/{id}")
def alterar_endereco(id: int, dados: EnderecoIn, ctx: Contexto = Depends(perm(PAR, "alterar")), db: Session = Depends(get_db)):
    e = db.get(EnderecoParceiro, id)
    if e is None:
        raise HTTPException(404, "Endereço não encontrado")
    _parceiro(db, e.parceiro_id, ctx)
    for campo, valor in dados.model_dump().items():
        setattr(e, campo, valor.upper() if campo == "uf" else valor)
    mestres.salvar_endereco(db, e)
    db.commit()
    return _linha(e)


@router.delete("/enderecos/{id}", status_code=204)
def excluir_endereco(id: int, ctx: Contexto = Depends(perm(PAR, "alterar")), db: Session = Depends(get_db)):
    e = db.get(EnderecoParceiro, id)
    if e is None:
        raise HTTPException(404, "Endereço não encontrado")
    _parceiro(db, e.parceiro_id, ctx)
    db.delete(e)
    db.commit()


# ---- marcas, famílias e coleções (ERP-0017) ---------------------------------------------------------

class MarcaIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    nome: str = Field(min_length=1, max_length=80)
    fabricante_id: int | None = None
    pais_origem: str | None = Field(default=None, max_length=40)
    situacao: Literal["ATIVA", "INATIVA"] = "ATIVA"


class MarcaOut(MarcaIn, OrmModel):
    id: int
    imagem_nome: str | None = None


class FamiliaIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    nome: str = Field(min_length=1, max_length=80)
    nivel: Literal["FAMILIA", "GRUPO", "SUBGRUPO", "LINHA"] = "FAMILIA"
    pai_id: int | None = None
    ativo: bool = True


class FamiliaOut(FamiliaIn, OrmModel):
    id: int


class ColecaoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    nome: str = Field(min_length=1, max_length=80)
    marca_id: int | None = None
    lancamento: date | None = None
    descontinuacao: date | None = None


class ColecaoOut(ColecaoIn, OrmModel):
    id: int


class ClassificacaoProdutoIn(BaseModel):
    marca_id: int | None = None
    familia_id: int | None = None
    colecao_id: int | None = None
    codigo_legado: str | None = Field(default=None, max_length=40)
    vigencia_inicio: date | None = None
    vigencia_fim: date | None = None


def _produto(db: Session, id: int, ctx: Contexto) -> Produto:
    p = db.get(Produto, id)
    if p is None or p.coligada_id not in (None, ctx.coligada.id):
        raise HTTPException(404, "Produto não encontrado")
    return p


@router.post("/marcas/{id}/imagem")
async def imagem_marca(id: int, arquivo: UploadFile = File(...), ctx: Contexto = Depends(perm(PROD, "alterar")),
                       db: Session = Depends(get_db)):
    m = db.get(Marca, id)
    if m is None:
        raise HTTPException(404, "Marca não encontrada")
    m.imagem, m.imagem_nome, m.imagem_tipo = await _ler(arquivo, imagem=True), (arquivo.filename or "marca")[:150], \
        arquivo.content_type
    db.commit()
    return {"id": m.id, "imagem_nome": m.imagem_nome}


@router.get("/marcas/{id}/imagem")
def ver_imagem_marca(id: int, ctx: Contexto = Depends(perm(PROD, "consultar")), db: Session = Depends(get_db)):
    m = db.get(Marca, id)
    if m is None:
        raise HTTPException(404, "Marca não encontrada")
    return _baixar(m.imagem, m.imagem_nome, m.imagem_tipo)


@router.get("/marcas/{id}/produtos")
def produtos_da_marca(id: int, ctx: Contexto = Depends(perm(PROD, "consultar")), db: Session = Depends(get_db)):
    return [{"produto_id": p.id, "codigo": p.codigo, "descricao": p.descricao, "familia": " › ".join(
        mestres.caminho_familia(db, c.familia_id)), "vigencia_inicio": c.vigencia_inicio, "vigencia_fim": c.vigencia_fim}
        for c, p in db.execute(select(ProdutoClassificacao, Produto).join(Produto, Produto.id == ProdutoClassificacao.produto_id)
                               .where(ProdutoClassificacao.marca_id == id).order_by(Produto.codigo))
        if p.coligada_id in (None, ctx.coligada.id)]


@router.get("/produtos/{id}/classificacao")
def ver_classificacao_produto(id: int, ctx: Contexto = Depends(perm(PROD, "consultar")), db: Session = Depends(get_db)):
    _produto(db, id, ctx)
    c = db.scalar(select(ProdutoClassificacao).where(ProdutoClassificacao.produto_id == id))
    imagens = db.scalars(select(ImagemProduto).where(ImagemProduto.produto_id == id).order_by(
        ImagemProduto.principal.desc(), ImagemProduto.id)).all()
    return {"classificacao": _linha(c) if c else None,
            "familia_caminho": mestres.caminho_familia(db, c.familia_id) if c else [],
            "imagens": [_linha(i, "conteudo") for i in imagens]}


@router.put("/produtos/{id}/classificacao")
def classificar_produto(id: int, dados: ClassificacaoProdutoIn, ctx: Contexto = Depends(perm(PROD, "alterar")),
                        db: Session = Depends(get_db)):
    _produto(db, id, ctx)
    if dados.vigencia_inicio and dados.vigencia_fim and dados.vigencia_fim < dados.vigencia_inicio:
        raise RegraNegocio("Fim da vigência antes do início")
    if dados.colecao_id and dados.marca_id:
        col = db.get(Colecao, dados.colecao_id)
        if col and col.marca_id and col.marca_id != dados.marca_id:
            raise RegraNegocio("A coleção é de outra marca")
    c = db.scalar(select(ProdutoClassificacao).where(ProdutoClassificacao.produto_id == id))
    if c is None:
        c = ProdutoClassificacao(produto_id=id)
        db.add(c)
    for campo, valor in dados.model_dump().items():
        setattr(c, campo, valor)
    db.commit()
    return _linha(c)


@router.post("/produtos/{id}/imagens", status_code=201)
async def anexar_imagem(id: int, arquivo: UploadFile = File(...), principal: bool = Form(False),
                        ctx: Contexto = Depends(perm(PROD, "alterar")), db: Session = Depends(get_db)):
    _produto(db, id, ctx)
    conteudo = await _ler(arquivo, imagem=True)
    existentes = db.scalars(select(ImagemProduto).where(ImagemProduto.produto_id == id)).all()
    principal = principal or not existentes
    if principal:
        for i in existentes:
            i.principal = False
    i = ImagemProduto(produto_id=id, nome=(arquivo.filename or "imagem")[:150], tipo=arquivo.content_type,
                      conteudo=conteudo, principal=principal)
    db.add(i)
    db.commit()
    return _linha(i, "conteudo")


@router.get("/produtos/imagens/{id}")
def ver_imagem(id: int, ctx: Contexto = Depends(perm(PROD, "consultar")), db: Session = Depends(get_db)):
    i = db.get(ImagemProduto, id)
    if i is None:
        raise HTTPException(404, "Imagem não encontrada")
    _produto(db, i.produto_id, ctx)
    return _baixar(i.conteudo, i.nome, i.tipo)


@router.delete("/produtos/imagens/{id}", status_code=204)
def excluir_imagem(id: int, ctx: Contexto = Depends(perm(PROD, "alterar")), db: Session = Depends(get_db)):
    i = db.get(ImagemProduto, id)
    if i is None:
        raise HTTPException(404, "Imagem não encontrada")
    _produto(db, i.produto_id, ctx)
    db.delete(i)
    db.commit()


# ---- unidades de medida (ERP-0018) -------------------------------------------------------------------

class UnidadeIn(BaseModel):
    sigla: str = Field(pattern=r"^[A-Za-z0-9]{1,6}$")
    descricao: str = Field(min_length=2, max_length=60)
    dimensao: Literal["QUANTIDADE", "MASSA", "VOLUME", "COMPRIMENTO", "AREA", "TEMPO"] = "QUANTIDADE"
    casas_decimais: int = Field(default=0, ge=0, le=6)
    permite_fracao: bool = False
    unidade_tributavel: str | None = Field(default=None, max_length=6)
    ativa: bool = True


class UnidadeOut(UnidadeIn, OrmModel):
    id: int


class ConversaoIn(BaseModel):
    origem: str = Field(min_length=1, max_length=6)
    destino: str = Field(min_length=1, max_length=6)
    fator: Decimal = Field(gt=0)
    produto_id: int | None = None


@router.post("/unidades/padrao")
def unidades_padrao(ctx: Contexto = Depends(perm(PROD, "incluir")), db: Session = Depends(get_db)):
    n = mestres.carregar_unidades_padrao(db)
    db.commit()
    return {"incluidas": n}


@router.get("/unidades/sem-cadastro")
def unidades_sem_cadastro(ctx: Contexto = Depends(perm(PROD, "consultar")), db: Session = Depends(get_db)):
    return mestres.unidades_sem_cadastro(db)


@router.get("/unidades/converter")
def converter(quantidade: Decimal, origem: str, destino: str, produto_id: int | None = None,
              ctx: Contexto = Depends(perm(PROD, "consultar")), db: Session = Depends(get_db)):
    return mestres.converter(db, quantidade, origem, destino, produto_id)


@router.get("/conversoes")
def listar_conversoes(ctx: Contexto = Depends(perm(PROD, "consultar")), db: Session = Depends(get_db)):
    return [_linha(c) for c in db.scalars(select(ConversaoUnidade).order_by(ConversaoUnidade.origem, ConversaoUnidade.destino))]


@router.post("/conversoes", status_code=201)
def criar_conversao(dados: ConversaoIn, ctx: Contexto = Depends(perm(PROD, "incluir")), db: Session = Depends(get_db)):
    o, d = dados.origem.upper(), dados.destino.upper()
    if o == d:
        raise RegraNegocio("Origem e destino iguais")
    siglas = set(db.scalars(select(UnidadeMedida.sigla).where(UnidadeMedida.sigla.in_((o, d)))))
    if siglas != {o, d}:
        raise RegraNegocio("Cadastre as duas unidades antes da conversão")
    if dados.produto_id:
        _produto(db, dados.produto_id, ctx)
    cond = ConversaoUnidade.produto_id == dados.produto_id if dados.produto_id else ConversaoUnidade.produto_id.is_(None)
    if db.scalar(select(ConversaoUnidade.id).where(
            ((ConversaoUnidade.origem == o) & (ConversaoUnidade.destino == d)) |
            ((ConversaoUnidade.origem == d) & (ConversaoUnidade.destino == o)), cond)):
        raise RegraNegocio("Conversão já cadastrada (nos dois sentidos)")
    c = ConversaoUnidade(origem=o, destino=d, fator=dados.fator, produto_id=dados.produto_id)
    db.add(c)
    db.commit()
    return _linha(c)


@router.delete("/conversoes/{id}", status_code=204)
def excluir_conversao(id: int, ctx: Contexto = Depends(perm(PROD, "excluir")), db: Session = Depends(get_db)):
    c = db.get(ConversaoUnidade, id)
    if c is None:
        raise HTTPException(404, "Conversão não encontrada")
    db.delete(c)
    db.commit()


# ---- classificações fiscais (ERP-0023) ---------------------------------------------------------------

class ClassificacaoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    ncm: str = Field(pattern=r"^\d{8}$")
    descricao: str = Field(min_length=3, max_length=200)
    cest: str | None = Field(default=None, pattern=r"^\d{7}$")
    regime: Literal["TODOS", "NORMAL", "SIMPLES"] = "TODOS"
    operacao: Literal["AMBAS", "ENTRADA", "SAIDA"] = "AMBAS"
    cfop_interno: str | None = Field(default=None, pattern=r"^\d{4}$")
    cfop_interestadual: str | None = Field(default=None, pattern=r"^\d{4}$")
    beneficio_fiscal: str | None = Field(default=None, max_length=10)
    natureza_economica: str | None = Field(default=None, max_length=60)
    tipo_documento: Literal["NFE", "NFCE", "NFSE"] | None = None
    aliquota_ipi: Decimal | None = Field(default=None, ge=0, le=100)
    vigencia_inicio: date
    vigencia_fim: date | None = None


class ClassificacaoOut(ClassificacaoIn, OrmModel):
    id: int


class RegraUfIn(BaseModel):
    uf_origem: str = Field(pattern=r"^[A-Za-z]{2}$")
    uf_destino: str = Field(pattern=r"^[A-Za-z]{2}$")
    aliquota_icms: Decimal = Field(ge=0, le=100)
    mva: Decimal | None = Field(default=None, ge=0, le=500)
    fcp: Decimal | None = Field(default=None, ge=0, le=10)
    excecao: str | None = Field(default=None, max_length=200)


@router.get("/classificacoes-fiscais/consulta")
def consultar_classificacao(ncm: str, uf_origem: str, uf_destino: str, data: date | None = None,
                            ctx: Contexto = Depends(perm(CLAS, "consultar")), db: Session = Depends(get_db)):
    r = mestres.regra_uf(db, ncm, uf_origem, uf_destino, data)
    if r is None:
        raise HTTPException(404, "NCM sem classificação vigente na data")
    return r


@router.get("/classificacoes-fiscais/pendencias")
def produtos_sem_classificacao(ctx: Contexto = Depends(perm(CLAS, "consultar")), db: Session = Depends(get_db)):
    return mestres.produtos_sem_classificacao(db)


@router.get("/classificacoes-fiscais/{id}/ufs")
def listar_ufs(id: int, ctx: Contexto = Depends(perm(CLAS, "consultar")), db: Session = Depends(get_db)):
    return [_linha(r) for r in db.scalars(select(RegraUfClassificacao).where(RegraUfClassificacao.classificacao_id == id)
                                          .order_by(RegraUfClassificacao.uf_origem, RegraUfClassificacao.uf_destino))]


@router.put("/classificacoes-fiscais/{id}/ufs")
def salvar_ufs(id: int, regras: list[RegraUfIn], ctx: Contexto = Depends(perm(CLAS, "alterar")), db: Session = Depends(get_db)):
    if db.get(ClassificacaoFiscal, id) is None:
        raise HTTPException(404, "Classificação não encontrada")
    pares = [(r.uf_origem.upper(), r.uf_destino.upper()) for r in regras]
    if len(set(pares)) != len(pares):
        raise RegraNegocio("Par de UFs repetido")
    for antigo in db.scalars(select(RegraUfClassificacao).where(RegraUfClassificacao.classificacao_id == id)):
        db.delete(antigo)
    db.flush()
    for r in regras:
        db.add(RegraUfClassificacao(classificacao_id=id, **{**r.model_dump(), "uf_origem": r.uf_origem.upper(),
                                                            "uf_destino": r.uf_destino.upper()}))
    db.commit()
    return {"regras": len(regras)}


# cadastros simples por último, para que as rotas fixas acima tenham prioridade sobre /{id}
router.include_router(crud_router(model=Marca, schema_in=MarcaIn, schema_out=MarcaOut, prefix="/marcas", tag="Cadastros mestres",
                                  recurso=PROD, busca=("codigo", "nome"), ordem=Marca.nome, grupo=True))
router.include_router(crud_router(model=FamiliaProduto, schema_in=FamiliaIn, schema_out=FamiliaOut, prefix="/familias",
                                  tag="Cadastros mestres", recurso=PROD, busca=("codigo", "nome"), ordem=FamiliaProduto.codigo,
                                  validar=lambda db, ctx, f: mestres.validar_familia(db, f), grupo=True))
router.include_router(crud_router(model=Colecao, schema_in=ColecaoIn, schema_out=ColecaoOut, prefix="/colecoes",
                                  tag="Cadastros mestres", recurso=PROD, busca=("codigo", "nome"), ordem=Colecao.nome, grupo=True))
router.include_router(crud_router(model=UnidadeMedida, schema_in=UnidadeIn, schema_out=UnidadeOut, prefix="/unidades",
                                  tag="Cadastros mestres", recurso=PROD, busca=("sigla", "descricao"), ordem=UnidadeMedida.sigla,
                                  validar=lambda db, ctx, u: setattr(u, "sigla", u.sigla.upper())))
router.include_router(crud_router(model=ClassificacaoFiscal, schema_in=ClassificacaoIn, schema_out=ClassificacaoOut,
                                  prefix="/classificacoes-fiscais", tag="Cadastros mestres", recurso=CLAS,
                                  busca=("codigo", "ncm", "descricao"), ordem=ClassificacaoFiscal.ncm,
                                  validar=lambda db, ctx, c: mestres.validar_classificacao(db, c)))


# ---- ficha técnica e variantes (ERP-0027) -------------------------------------------------------

class AtributoIn(BaseModel):
    grupo: str | None = Field(default=None, max_length=60)
    nome: str = Field(min_length=1, max_length=80)
    valor: str = Field(min_length=1, max_length=200)
    unidade: str | None = Field(default=None, max_length=20)


class VarianteIn(BaseModel):
    produto_id: int
    atributos: dict[str, str] = Field(min_length=1)


def _produto_ficha(db: Session, id: int):
    from app.modules.cadastros.models import Produto
    p = db.get(Produto, id)
    if p is None:
        raise HTTPException(404, "Produto não encontrado")
    return p


@router.get("/produtos/{id}/ficha-tecnica")
def ficha_tecnica(id: int, ctx: Contexto = Depends(perm(PROD, "consultar")), db: Session = Depends(get_db)):
    return mestres.ficha_produto(db, _produto_ficha(db, id).id)


@router.put("/produtos/{id}/ficha-tecnica")
def salvar_ficha_tecnica(id: int, atributos: list[AtributoIn], ctx: Contexto = Depends(perm(PROD, "alterar")),
                         db: Session = Depends(get_db)):
    mestres.salvar_ficha(db, _produto_ficha(db, id).id, [a.model_dump() for a in atributos])
    db.commit()
    return mestres.ficha_produto(db, id)


@router.post("/produtos/{id}/variantes", status_code=201)
def incluir_variante(id: int, dados: VarianteIn, ctx: Contexto = Depends(perm(PROD, "alterar")), db: Session = Depends(get_db)):
    mestres.incluir_variante(db, _produto_ficha(db, id).id, dados.produto_id, dados.atributos)
    db.commit()
    return mestres.ficha_produto(db, id)


@router.delete("/produtos/{id}/variantes/{variante_produto_id}")
def remover_variante(id: int, variante_produto_id: int, ctx: Contexto = Depends(perm(PROD, "alterar")),
                     db: Session = Depends(get_db)):
    mestres.remover_variante(db, _produto_ficha(db, id).id, variante_produto_id)
    db.commit()
    return mestres.ficha_produto(db, id)


# claude-2 — V10 AUT-078: modelo de ficha por grupo e liberação para venda
class ItemTemplateIn(BaseModel):
    nome: str = Field(min_length=1, max_length=80)
    obrigatorio: bool = True
    unidade: str | None = Field(default=None, max_length=20)
    dominio: list[str] = Field(default_factory=list, max_length=50)


@router.get("/grupos-estoque/{id}/template-ficha")
def obter_template_ficha(id: int, ctx: Contexto = Depends(perm(PROD, "consultar")), db: Session = Depends(get_db)):
    from app.modules.cadastros import ficha_template
    return [ficha_template.saida(t) for t in ficha_template.template_do_grupo(db, id)]


@router.put("/grupos-estoque/{id}/template-ficha")
def salvar_template_ficha(id: int, itens: list[ItemTemplateIn], ctx: Contexto = Depends(perm(PROD, "alterar")),
                          db: Session = Depends(get_db)):
    from app.modules.cadastros import ficha_template
    r = ficha_template.salvar_template(db, id, [i.model_dump() for i in itens])
    db.commit()
    return r


@router.get("/produtos/{id}/ficha-status")
def ficha_status(id: int, ctx: Contexto = Depends(perm(PROD, "consultar")), db: Session = Depends(get_db)):
    from app.modules.cadastros import ficha_template
    return ficha_template.status(db, _produto_ficha(db, id))


@router.post("/produtos/{id}/liberar-venda")
def liberar_venda(id: int, ctx: Contexto = Depends(perm(PROD, "alterar")), db: Session = Depends(get_db)):
    from app.modules.cadastros import ficha_template
    r = ficha_template.liberar_venda(db, _produto_ficha(db, id))
    db.commit()
    return r
