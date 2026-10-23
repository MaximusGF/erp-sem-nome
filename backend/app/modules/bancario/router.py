from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import Money, OrmModel, RegraNegocio
from app.database import get_db
from app.modules.bancario import comprovante, conciliacao, service
from app.modules.bancario.models import (
    ConvenioBancario, ExtratoImportado, Favorecido, LinhaExtrato, LotePagamento, OrdemBancaria, RemessaBancaria,
    RetornoBancario,
)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/bancario", tags=["Bancário e pagamentos"])
CONV, PAG = "BAN_CONVENIOS", "BAN_PAGAMENTOS"


# ---- schemas ------------------------------------------------------------------------

class ConvenioIn(BaseModel):
    filial_id: int
    conta_bancaria_id: int
    codigo: str = Field(min_length=1, max_length=20)
    descricao: str = Field(min_length=2, max_length=80)
    codigo_banco: str = Field(pattern=r"^\d{3}$")
    banco_ispb: str | None = Field(default=None, max_length=8)
    nome_banco: str = Field(default="", max_length=30)
    agencia: str = Field(min_length=1, max_length=5)
    agencia_dv: str = Field(default="", max_length=1)
    conta: str = Field(min_length=1, max_length=12)
    conta_dv: str = Field(default="", max_length=1)
    convenio_banco: str = Field(default="", max_length=20)
    modalidade: Literal["PAGAMENTO_FORNECEDOR", "SALARIO", "TRIBUTO", "PIX"] = "PAGAMENTO_FORNECEDOR"
    layout: Literal["CNAB240", "CNAB400", "API"] = "CNAB240"
    versao_layout: str = Field(default="103", max_length=3)
    versao_lote: str = Field(default="046", max_length=3)
    tipo_servico: str = Field(default="20", pattern=r"^\d{2}$")
    ambiente: Literal["HOMOLOGACAO", "PRODUCAO"] = "HOMOLOGACAO"
    canal: Literal["ARQUIVO", "SFTP", "API"] = "ARQUIVO"
    endpoint: str | None = Field(default=None, max_length=300)
    limite_lote: Money | None = Field(default=None, gt=0)
    exige_aprovacao: bool = True
    ativo: bool = True


class ConvenioOut(ConvenioIn, OrmModel):
    id: int
    coligada_id: int
    sequencial_remessa: int


class FavorecidoIn(BaseModel):
    parceiro_id: int | None = None
    funcionario_id: int | None = None
    tipo: Literal["FORNECEDOR", "FUNCIONARIO", "OUTRO"] = "FORNECEDOR"
    nome: str = Field(min_length=2, max_length=120)
    cpf_cnpj: str = Field(min_length=11, max_length=14)
    codigo_banco: str | None = Field(default=None, pattern=r"^\d{3}$")
    agencia: str | None = Field(default=None, max_length=5)
    agencia_dv: str | None = Field(default=None, max_length=1)
    conta: str | None = Field(default=None, max_length=12)
    conta_dv: str | None = Field(default=None, max_length=1)
    tipo_conta: Literal["CORRENTE", "POUPANCA", "PAGAMENTO"] = "CORRENTE"
    tipo_chave_pix: Literal["CPF", "CNPJ", "EMAIL", "TELEFONE", "ALEATORIA"] | None = None
    chave_pix: str | None = Field(default=None, max_length=80)
    observacao: str | None = Field(default=None, max_length=255)
    ativo: bool = True

    @model_validator(mode="after")
    def _validar(self):
        self.cpf_cnpj = "".join(c for c in self.cpf_cnpj if c.isalnum())
        if len(self.cpf_cnpj) not in (11, 14):
            raise ValueError("CPF/CNPJ do favorecido inválido")
        if not self.chave_pix and not (self.codigo_banco and self.agencia and self.conta):
            raise ValueError("Informe a chave Pix ou banco, agência e conta")
        if self.chave_pix and not self.tipo_chave_pix:
            raise ValueError("Informe o tipo da chave Pix")
        return self


class FavorecidoOut(FavorecidoIn, OrmModel):
    id: int
    coligada_id: int
    titularidade_conferida: bool
    status_aprovacao: str
    aprovado_por: int | None


class ItemLoteIn(BaseModel):
    titulo_id: int | None = None
    favorecido_id: int
    meio: Literal["TED", "PIX", "BOLETO", "DOC", "CREDITO_CONTA"] = "TED"
    valor: Money | None = Field(default=None, gt=0)
    data_agendada: date | None = None
    historico: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def _validar(self):
        if not self.titulo_id and self.valor is None:
            raise ValueError("Pagamento avulso exige o valor")
        return self


class LoteIn(BaseModel):
    convenio_id: int
    data_alvo: date
    observacao: str | None = Field(default=None, max_length=255)
    itens: list[ItemLoteIn] = Field(min_length=1, max_length=5000)


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=255)


class LiquidacaoIn(BaseModel):
    data_liquidacao: date
    valor: Money = Field(gt=0)
    evidencia: str = Field(min_length=3, max_length=255)


def _ordem_out(o: OrdemBancaria, eventos: bool = False) -> dict:
    dados = {
        "id": o.id, "lote_id": o.lote_id, "convenio_id": o.convenio_id, "titulo_id": o.titulo_id,
        "favorecido_id": o.favorecido_id, "meio": o.meio, "data_agendada": o.data_agendada,
        "valor": o.valor, "valor_efetivado": o.valor_efetivado, "estado": o.estado,
        "seu_numero": o.seu_numero, "protocolo_banco": o.protocolo_banco, "e2e_id": o.e2e_id,
        "ocorrencia_codigo": o.ocorrencia_codigo, "ocorrencia_mensagem": o.ocorrencia_mensagem,
        "data_liquidacao": o.data_liquidacao, "baixa_id": o.baixa_id, "movimento_id": o.movimento_id,
        "motivo_cancelamento": o.motivo_cancelamento, "historico": o.historico,
        "sequencial_cnab": o.sequencial_cnab,
    }
    if eventos:
        dados["eventos"] = [{"data": e.data, "origem": e.origem, "estado": e.estado,
                             "mensagem": e.mensagem, "protocolo": e.protocolo} for e in o.eventos]
    return dados


def _lote_out(lote: LotePagamento, ordens: bool = True) -> dict:
    dados = {
        "id": lote.id, "numero": lote.numero, "convenio_id": lote.convenio_id, "data_alvo": lote.data_alvo,
        "estado": lote.estado, "quantidade": lote.quantidade, "valor_total": lote.valor_total,
        "criado_por": lote.criado_por, "aprovado_por": lote.aprovado_por, "aprovado_em": lote.aprovado_em,
        "observacao": lote.observacao, "motivo_cancelamento": lote.motivo_cancelamento,
    }
    if ordens:
        dados["ordens"] = [_ordem_out(o) for o in lote.ordens]
    return dados


# ---- convênios (ERP-0116) ------------------------------------------------------------

@router.get("/convenios", response_model=list[ConvenioOut])
def listar_convenios(ctx: Contexto = Depends(perm(CONV, "consultar")), db: Session = Depends(get_db)):
    return db.scalars(select(ConvenioBancario).where(ConvenioBancario.coligada_id == ctx.coligada.id)
                      .order_by(ConvenioBancario.codigo)).all()


@router.post("/convenios", response_model=ConvenioOut, status_code=201)
def criar_convenio(dados: ConvenioIn, ctx: Contexto = Depends(perm(CONV, "incluir")),
                   db: Session = Depends(get_db)):
    if db.scalar(select(ConvenioBancario).where(ConvenioBancario.coligada_id == ctx.coligada.id,
                                                ConvenioBancario.codigo == dados.codigo)):
        raise RegraNegocio("Já existe convênio com esse código nesta coligada")
    c = ConvenioBancario(coligada_id=ctx.coligada.id, **dados.model_dump())
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


@router.put("/convenios/{id}", response_model=ConvenioOut)
def atualizar_convenio(id: int, dados: ConvenioIn, ctx: Contexto = Depends(perm(CONV, "alterar")),
                       db: Session = Depends(get_db)):
    c = service.convenio(db, id, ctx.coligada.id)
    for campo, valor in dados.model_dump().items():
        setattr(c, campo, valor)
    db.commit()
    db.refresh(c)
    return c


# ---- favorecidos (ERP-0117) -----------------------------------------------------------

@router.get("/favorecidos", response_model=list[FavorecidoOut])
def listar_favorecidos(q: str | None = None, status: str | None = None,
                       ctx: Contexto = Depends(perm(CONV, "consultar")), db: Session = Depends(get_db)):
    stmt = select(Favorecido).where(Favorecido.coligada_id == ctx.coligada.id)
    if q:
        stmt = stmt.where(Favorecido.nome.ilike(f"%{q}%") | Favorecido.cpf_cnpj.ilike(f"%{q}%"))
    if status:
        stmt = stmt.where(Favorecido.status_aprovacao == status.upper())
    return db.scalars(stmt.order_by(Favorecido.nome)).all()


@router.post("/favorecidos", response_model=FavorecidoOut, status_code=201)
def criar_favorecido(dados: FavorecidoIn, ctx: Contexto = Depends(perm(CONV, "incluir")),
                     db: Session = Depends(get_db)):
    """Nasce PENDENTE: nenhum pagamento sai para favorecido sem aprovação e titularidade conferida."""
    f = Favorecido(coligada_id=ctx.coligada.id, **dados.model_dump())
    db.add(f)
    db.commit()
    db.refresh(f)
    return f


@router.put("/favorecidos/{id}", response_model=FavorecidoOut)
def atualizar_favorecido(id: int, dados: FavorecidoIn, ctx: Contexto = Depends(perm(CONV, "alterar")),
                         db: Session = Depends(get_db)):
    f = db.get(Favorecido, id)
    if f is None or f.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Favorecido não encontrado")
    mudou_conta = (f.codigo_banco, f.agencia, f.conta, f.chave_pix) != (
        dados.codigo_banco, dados.agencia, dados.conta, dados.chave_pix)
    for campo, valor in dados.model_dump().items():
        setattr(f, campo, valor)
    if mudou_conta:  # troca de dados bancários derruba a aprovação: reaprovação obrigatória
        f.status_aprovacao = "PENDENTE"
        f.titularidade_conferida = False
        f.aprovado_por = None
        f.aprovado_em = None
    db.commit()
    db.refresh(f)
    return f


@router.post("/favorecidos/{id}/aprovar", response_model=FavorecidoOut)
def aprovar_favorecido(id: int, ctx: Contexto = Depends(perm(CONV, "aprovar")), db: Session = Depends(get_db)):
    f = db.get(Favorecido, id)
    if f is None or f.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Favorecido não encontrado")
    service.aprovar_favorecido(db, f, ctx.usuario.id)
    db.commit()
    db.refresh(f)
    return f


@router.post("/favorecidos/{id}/bloquear", response_model=FavorecidoOut)
def bloquear_favorecido(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(CONV, "aprovar")),
                        db: Session = Depends(get_db)):
    f = db.get(Favorecido, id)
    if f is None or f.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Favorecido não encontrado")
    f.status_aprovacao = "BLOQUEADO"
    f.observacao = dados.motivo[:255]
    db.commit()
    db.refresh(f)
    return f


# ---- fábrica de pagamentos (ERP-0118) -------------------------------------------------

@router.get("/elegiveis")
def elegiveis(data_alvo: date, convenio_id: int | None = None,
              ctx: Contexto = Depends(perm(PAG, "consultar")), db: Session = Depends(get_db)):
    """Títulos que podem entrar em lote na data alvo, com os impedimentos de cada um."""
    return service.elegiveis(db, ctx.coligada.id, ctx.filiais_ids, data_alvo, convenio_id)


@router.get("/lotes")
def listar_lotes(estado: str | None = None, limit: int = Query(100, le=1000),
                 ctx: Contexto = Depends(perm(PAG, "consultar")), db: Session = Depends(get_db)):
    stmt = select(LotePagamento).where(LotePagamento.coligada_id == ctx.coligada.id)
    if estado:
        stmt = stmt.where(LotePagamento.estado == estado.upper())
    return [_lote_out(lote, ordens=False)
            for lote in db.scalars(stmt.order_by(LotePagamento.id.desc()).limit(limit))]


def _lote(db: Session, id: int, ctx: Contexto) -> LotePagamento:
    lote = db.get(LotePagamento, id)
    if lote is None or lote.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Lote não encontrado")
    return lote


@router.get("/lotes/{id}")
def obter_lote(id: int, ctx: Contexto = Depends(perm(PAG, "consultar")), db: Session = Depends(get_db)):
    return _lote_out(_lote(db, id, ctx))


@router.post("/lotes", status_code=201)
def criar_lote(dados: LoteIn, ctx: Contexto = Depends(perm(PAG, "incluir")), db: Session = Depends(get_db)):
    lote = service.montar_lote(db, coligada_id=ctx.coligada.id, convenio_id=dados.convenio_id,
                               data_alvo=dados.data_alvo, itens=[i.model_dump() for i in dados.itens],
                               usuario_id=ctx.usuario.id, filiais=ctx.filiais_ids,
                               observacao=dados.observacao)
    db.commit()
    db.refresh(lote)
    return _lote_out(lote)


@router.post("/lotes/{id}/enviar-aprovacao")
def enviar_aprovacao(id: int, ctx: Contexto = Depends(perm(PAG, "incluir")), db: Session = Depends(get_db)):
    lote = service.enviar_para_aprovacao(db, _lote(db, id, ctx), ctx.usuario.id)
    db.commit()
    db.refresh(lote)
    return _lote_out(lote)


@router.post("/lotes/{id}/autorizar")
def autorizar(id: int, ctx: Contexto = Depends(perm(PAG, "aprovar")), db: Session = Depends(get_db)):
    lote = service.autorizar(db, _lote(db, id, ctx), ctx.usuario.id, ctx.usuario.admin)
    db.commit()
    db.refresh(lote)
    return _lote_out(lote)


@router.post("/lotes/{id}/cancelar")
def cancelar_lote(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(PAG, "cancelar")),
                  db: Session = Depends(get_db)):
    lote = service.cancelar_lote(db, _lote(db, id, ctx), dados.motivo, ctx.usuario.id)
    db.commit()
    db.refresh(lote)
    return _lote_out(lote)


# ---- remessas e transmissão (ERP-0119/0120/0121) --------------------------------------

@router.post("/lotes/{id}/remessa", status_code=201)
def gerar_remessa(id: int, ctx: Contexto = Depends(perm(PAG, "incluir")), db: Session = Depends(get_db)):
    remessa = service.gerar_remessa(db, _lote(db, id, ctx), ctx.usuario.id)
    db.commit()
    db.refresh(remessa)
    return _remessa_out(remessa)


def _remessa_out(r: RemessaBancaria) -> dict:
    return {"id": r.id, "convenio_id": r.convenio_id, "lote_id": r.lote_id, "sequencial": r.sequencial,
            "nome_arquivo": r.nome_arquivo, "layout": r.layout, "hash_arquivo": r.hash_arquivo,
            "quantidade_registros": r.quantidade_registros, "quantidade_lotes": r.quantidade_lotes,
            "valor_total": r.valor_total, "estado": r.estado, "canal": r.canal,
            "transmitida_em": r.transmitida_em, "protocolo": r.protocolo, "tentativas": r.tentativas,
            "ultima_resposta": r.ultima_resposta}


@router.get("/remessas")
def listar_remessas(limit: int = Query(100, le=1000), ctx: Contexto = Depends(perm(PAG, "consultar")),
                    db: Session = Depends(get_db)):
    return [_remessa_out(r) for r in db.scalars(
        select(RemessaBancaria).where(RemessaBancaria.coligada_id == ctx.coligada.id)
        .order_by(RemessaBancaria.id.desc()).limit(limit))]


def _remessa(db: Session, id: int, ctx: Contexto) -> RemessaBancaria:
    r = db.get(RemessaBancaria, id)
    if r is None or r.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Remessa não encontrada")
    return r


@router.get("/remessas/{id}/arquivo")
def baixar_remessa(id: int, ctx: Contexto = Depends(perm(PAG, "consultar")), db: Session = Depends(get_db)):
    """O arquivo CNAB como ele será enviado ao banco (240 posições por linha)."""
    r = _remessa(db, id, ctx)
    return Response(r.conteudo.encode("latin-1", errors="replace"), media_type="text/plain",
                    headers={"Content-Disposition": f'attachment; filename="{r.nome_arquivo}"'})


@router.post("/remessas/{id}/transmitir")
def transmitir(id: int, ctx: Contexto = Depends(perm(PAG, "transmitir")), db: Session = Depends(get_db)):
    """Transmite ao banco. Não baixa título nenhum: envio não é pagamento."""
    r = service.transmitir(db, _remessa(db, id, ctx), ctx.usuario.id)
    db.commit()
    db.refresh(r)
    return _remessa_out(r)


# ---- retornos (ERP-0123) --------------------------------------------------------------

@router.post("/retornos", status_code=201)
async def importar_retorno(convenio_id: int = Form(...), arquivo: UploadFile = File(...),
                           ctx: Contexto = Depends(perm(PAG, "importar")), db: Session = Depends(get_db)):
    conteudo = (await arquivo.read()).decode("latin-1", errors="replace")
    retorno = service.importar_retorno(db, ctx.coligada.id, convenio_id, arquivo.filename or "retorno.ret",
                                       conteudo, ctx.usuario.id)
    db.commit()
    db.refresh(retorno)
    return {"id": retorno.id, "convenio_id": retorno.convenio_id, "remessa_id": retorno.remessa_id,
            "nome_arquivo": retorno.nome_arquivo, "processado_em": retorno.processado_em,
            "quantidade_itens": retorno.quantidade_itens, "aceitas": retorno.aceitas,
            "liquidadas": retorno.liquidadas, "rejeitadas": retorno.rejeitadas,
            "nao_identificadas": retorno.nao_identificadas, "valor_liquidado": retorno.valor_liquidado,
            "valor_rejeitado": retorno.valor_rejeitado}


@router.get("/retornos")
def listar_retornos(limit: int = Query(100, le=1000), ctx: Contexto = Depends(perm(PAG, "consultar")),
                    db: Session = Depends(get_db)):
    return [{"id": r.id, "convenio_id": r.convenio_id, "nome_arquivo": r.nome_arquivo,
             "processado_em": r.processado_em, "quantidade_itens": r.quantidade_itens,
             "aceitas": r.aceitas, "liquidadas": r.liquidadas, "rejeitadas": r.rejeitadas,
             "nao_identificadas": r.nao_identificadas, "valor_liquidado": r.valor_liquidado}
            for r in db.scalars(select(RetornoBancario).where(RetornoBancario.coligada_id == ctx.coligada.id)
                                .order_by(RetornoBancario.id.desc()).limit(limit))]


# ---- ordens (ERP-0124/0129/0130) ------------------------------------------------------

@router.get("/ordens")
def listar_ordens(estado: str | None = None, lote_id: int | None = None, titulo_id: int | None = None,
                  limit: int = Query(200, le=2000), ctx: Contexto = Depends(perm(PAG, "consultar")),
                  db: Session = Depends(get_db)):
    stmt = select(OrdemBancaria).where(OrdemBancaria.coligada_id == ctx.coligada.id)
    if estado:
        stmt = stmt.where(OrdemBancaria.estado == estado.upper())
    if lote_id:
        stmt = stmt.where(OrdemBancaria.lote_id == lote_id)
    if titulo_id:
        stmt = stmt.where(OrdemBancaria.titulo_id == titulo_id)
    return [_ordem_out(o) for o in db.scalars(stmt.order_by(OrdemBancaria.id.desc()).limit(limit))]


def _ordem(db: Session, id: int, ctx: Contexto) -> OrdemBancaria:
    o = db.get(OrdemBancaria, id)
    if o is None or o.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Ordem bancária não encontrada")
    return o


@router.get("/ordens/{id}")
def obter_ordem(id: int, ctx: Contexto = Depends(perm(PAG, "consultar")), db: Session = Depends(get_db)):
    return _ordem_out(_ordem(db, id, ctx), eventos=True)


@router.get("/ordens/{id}/comprovante")
def comprovante_ordem(id: int, ctx: Contexto = Depends(perm(PAG, "consultar")), db: Session = Depends(get_db)):
    """PDF do comprovante; só para ordem com liquidação confirmada pelo banco."""
    conteudo, nome = comprovante.gerar(db, _ordem(db, id, ctx))
    return Response(conteudo, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{nome}"'})


@router.post("/ordens/{id}/liquidar")
def liquidar(id: int, dados: LiquidacaoIn, ctx: Contexto = Depends(perm(PAG, "aprovar")),
             db: Session = Depends(get_db)):
    """Confirmação de liquidação com evidência: é o que autoriza a baixa do título."""
    ordem = service.confirmar_liquidacao(db, _ordem(db, id, ctx), dados.data_liquidacao, dados.valor,
                                         dados.evidencia, ctx.usuario.id)
    db.commit()
    db.refresh(ordem)
    return _ordem_out(ordem, eventos=True)


@router.post("/ordens/{id}/cancelar")
def cancelar_ordem(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(PAG, "cancelar")),
                   db: Session = Depends(get_db)):
    ordem = service.cancelar_ordem(db, _ordem(db, id, ctx), dados.motivo, ctx.usuario.id)
    db.commit()
    db.refresh(ordem)
    return _ordem_out(ordem, eventos=True)


@router.post("/ordens/{id}/consultar")
def consultar_ordem(id: int, ctx: Contexto = Depends(perm(PAG, "consultar")), db: Session = Depends(get_db)):
    ordem = service.consultar_ordem(db, _ordem(db, id, ctx))
    db.commit()
    db.refresh(ordem)
    return _ordem_out(ordem, eventos=True)


class ReprocessarIn(BaseModel):
    novo_favorecido_id: int | None = None


@router.post("/ordens/{id}/reprocessar")
def reprocessar(id: int, dados: ReprocessarIn, ctx: Contexto = Depends(perm(PAG, "incluir")),
                db: Session = Depends(get_db)):
    ordem = service.reprocessar_rejeitada(db, _ordem(db, id, ctx), ctx.usuario.id, dados.novo_favorecido_id)
    db.commit()
    db.refresh(ordem)
    return _ordem_out(ordem, eventos=True)


# ---- conciliação e monitor (ERP-0127/0129) --------------------------------------------

@router.post("/conciliar")
def conciliar(conta_id: int, de: date, ate: date, ctx: Contexto = Depends(perm(PAG, "conciliar")),
              db: Session = Depends(get_db)):
    resultado = service.conciliar(db, ctx.coligada.id, conta_id, de, ate)
    db.commit()
    return resultado


@router.get("/monitor")
def monitor(ctx: Contexto = Depends(perm(PAG, "consultar")), db: Session = Depends(get_db)):
    return service.monitor(db, ctx.coligada.id)


# ---- extrato OFX e conciliação lado a lado ------------------------------------------

EXT = "FIN_EXTRATO"


class ExtratoOut(OrmModel):
    id: int
    conta_bancaria_id: int
    nome_arquivo: str
    inicio: date | None
    fim: date | None
    saldo_banco: Money | None
    data_saldo: date | None
    transacoes: int
    duplicadas: int


class ConciliarLinhaIn(BaseModel):
    movimento_ids: list[int] = Field(min_length=1, max_length=200)


class LancarLinhaIn(BaseModel):
    historico: str | None = Field(default=None, max_length=200)
    natureza_id: int | None = None
    conta_contabil_id: int | None = None


class MotivoLinhaIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=255)


class PeriodoContaIn(BaseModel):
    conta_id: int
    de: date
    ate: date


def _conta_ext(db: Session, conta_id: int, ctx: Contexto):
    from app.modules.financeiro.models import ContaBancaria
    c = db.get(ContaBancaria, conta_id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Conta não encontrada nesta coligada")
    return c


def _linha(db: Session, id: int, ctx: Contexto) -> LinhaExtrato:
    linha = db.get(LinhaExtrato, id)
    if linha is None:
        raise HTTPException(404, "Linha do extrato não encontrada")
    _conta_ext(db, linha.conta_bancaria_id, ctx)
    return linha


@router.post("/extratos/ofx", response_model=ExtratoOut, status_code=201)
async def importar_extrato(conta_id: int = Form(...), arquivo: UploadFile = File(...),
                           ctx: Contexto = Depends(perm(EXT, "conciliar")), db: Session = Depends(get_db)):
    bruto = await arquivo.read()
    if len(bruto) > 10 * 1024 * 1024:
        raise HTTPException(413, "Arquivo maior que 10 MB")
    try:
        conteudo = bruto.decode("utf-8")
    except UnicodeDecodeError:
        conteudo = bruto.decode("latin-1")
    ext = conciliacao.importar_ofx(db, _conta_ext(db, conta_id, ctx), arquivo.filename or "extrato.ofx", conteudo,
                                   ctx.usuario.id)
    db.commit()
    return ext


@router.get("/extratos", response_model=list[ExtratoOut])
def listar_extratos(conta_id: int | None = None, ctx: Contexto = Depends(perm(EXT)), db: Session = Depends(get_db)):
    from app.modules.financeiro.models import ContaBancaria
    contas = [c.id for c in db.scalars(select(ContaBancaria).where(ContaBancaria.coligada_id == ctx.coligada.id))]
    st = select(ExtratoImportado).where(ExtratoImportado.conta_bancaria_id.in_(contas or [0]))
    if conta_id:
        st = st.where(ExtratoImportado.conta_bancaria_id == conta_id)
    return db.scalars(st.order_by(ExtratoImportado.id.desc())).all()


@router.get("/conciliacao")
def painel_conciliacao(conta_id: int, de: date, ate: date, ctx: Contexto = Depends(perm(EXT)),
                       db: Session = Depends(get_db)):
    if ate < de:
        raise RegraNegocio("Data final anterior à inicial")
    return conciliacao.painel(db, _conta_ext(db, conta_id, ctx), de, ate)


@router.post("/conciliacao/sugeridos")
def conciliar_sugeridos(dados: PeriodoContaIn, ctx: Contexto = Depends(perm(EXT, "conciliar")),
                        db: Session = Depends(get_db)):
    feitos = conciliacao.conciliar_sugeridos(db, _conta_ext(db, dados.conta_id, ctx), dados.de, dados.ate,
                                             ctx.usuario.id)
    db.commit()
    return {"conciliadas": feitos}


@router.post("/conciliacao/linhas/{id}/conciliar")
def conciliar_linha(id: int, dados: ConciliarLinhaIn, ctx: Contexto = Depends(perm(EXT, "conciliar")),
                    db: Session = Depends(get_db)):
    linha = conciliacao.conciliar(db, _linha(db, id, ctx), dados.movimento_ids, ctx.usuario.id)
    db.commit()
    return {"id": linha.id, "estado": linha.estado, "movimentos": linha.movimentos}


@router.post("/conciliacao/linhas/{id}/lancar")
def lancar_linha(id: int, dados: LancarLinhaIn, ctx: Contexto = Depends(perm(EXT, "incluir")),
                 db: Session = Depends(get_db)):
    ctx.exigir(EXT, "conciliar")
    linha = conciliacao.lancar_e_conciliar(db, _linha(db, id, ctx), ctx.coligada.id, dados.historico,
                                           dados.natureza_id, dados.conta_contabil_id, ctx.usuario.id)
    db.commit()
    return {"id": linha.id, "estado": linha.estado, "movimentos": linha.movimentos}


@router.post("/conciliacao/linhas/{id}/desconciliar")
def desconciliar_linha(id: int, dados: MotivoLinhaIn, ctx: Contexto = Depends(perm(EXT, "conciliar")),
                       db: Session = Depends(get_db)):
    linha = conciliacao.desconciliar(db, _linha(db, id, ctx), dados.motivo)
    db.commit()
    return {"id": linha.id, "estado": linha.estado}


@router.post("/conciliacao/linhas/{id}/ignorar")
def ignorar_linha(id: int, dados: MotivoLinhaIn, ctx: Contexto = Depends(perm(EXT, "conciliar")),
                  db: Session = Depends(get_db)):
    linha = conciliacao.ignorar(_linha(db, id, ctx), dados.motivo)
    db.commit()
    return {"id": linha.id, "estado": linha.estado}
