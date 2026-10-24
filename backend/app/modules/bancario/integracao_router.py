from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.bancario import integracao
from app.modules.bancario.integracao_models import ChamadaApiBancaria, CredencialBancaria, TrocaArquivo
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/bancario/canais", tags=["Bancário — canais"])
CAN, PAG = "BAN_CANAIS", "BAN_PAGAMENTOS"


class CredencialIn(BaseModel):
    convenio_id: int | None = None
    convenio_cobranca_id: int | None = None
    conta_bancaria_id: int | None = None
    canal: Literal["PASTA", "SFTP", "API", "AGREGADOR"]
    ambiente: Literal["HOMOLOGACAO", "PRODUCAO"] = "HOMOLOGACAO"
    host: str | None = Field(default=None, max_length=200)
    porta: int | None = Field(default=None, ge=1, le=65535)
    usuario: str | None = Field(default=None, max_length=120)
    impressao_servidor: str | None = Field(default=None, max_length=120)
    diretorio_remessa: str | None = Field(default=None, max_length=300)
    diretorio_retorno: str | None = Field(default=None, max_length=300)
    base_url: str | None = Field(default=None, max_length=300, pattern=r"^https?://")
    token_url: str | None = Field(default=None, max_length=300, pattern=r"^https?://")
    client_id: str | None = Field(default=None, max_length=200)
    escopos: str | None = Field(default=None, max_length=300)
    conta_externa: str | None = Field(default=None, max_length=120)
    mapeamentos: dict | None = None
    ativo: bool = True
    # segredos: só entram, nunca saem
    senha: str | None = None
    chave_privada: str | None = None
    client_secret: str | None = None
    certificado_pem: str | None = None
    chave_pem: str | None = None


def _credencial(db: Session, id: int, ctx: Contexto) -> CredencialBancaria:
    c = db.get(CredencialBancaria, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Credencial não encontrada")
    return c


def _validar_vinculo(db: Session, dados: CredencialIn, ctx: Contexto) -> None:
    from app.modules.bancario.models import ConvenioBancario
    from app.modules.cobranca.models import ConvenioCobranca
    from app.modules.financeiro.models import ContaBancaria
    vinculos = [x for x in (dados.convenio_id, dados.convenio_cobranca_id, dados.conta_bancaria_id) if x]
    if len(vinculos) != 1:
        raise RegraNegocio("Vincule a credencial a um convênio de pagamento, de cobrança ou a uma conta")
    if dados.convenio_id:
        alvo = db.get(ConvenioBancario, dados.convenio_id)
    elif dados.convenio_cobranca_id:
        alvo = db.get(ConvenioCobranca, dados.convenio_cobranca_id)
    else:
        alvo = db.get(ContaBancaria, dados.conta_bancaria_id)
    if alvo is None or alvo.coligada_id != ctx.coligada.id:
        raise RegraNegocio("Convênio ou conta de outra coligada")
    if dados.canal == "AGREGADOR" and not dados.conta_bancaria_id:
        raise RegraNegocio("Agregador de Open Finance é por conta bancária")


@router.get("/credenciais")
def listar(ctx: Contexto = Depends(perm(CAN, "consultar")), db: Session = Depends(get_db)):
    return [integracao.credencial_out(c) for c in db.scalars(select(CredencialBancaria).where(
        CredencialBancaria.coligada_id == ctx.coligada.id).order_by(CredencialBancaria.id))]


@router.post("/credenciais", status_code=201)
def criar(dados: CredencialIn, ctx: Contexto = Depends(perm(CAN, "incluir")), db: Session = Depends(get_db)):
    _validar_vinculo(db, dados, ctx)
    c = CredencialBancaria(coligada_id=ctx.coligada.id, convenio_id=dados.convenio_id,
                           convenio_cobranca_id=dados.convenio_cobranca_id, conta_bancaria_id=dados.conta_bancaria_id)
    integracao.salvar_credencial(db, c, dados.model_dump())
    db.commit()
    return integracao.credencial_out(c)


@router.put("/credenciais/{id}")
def alterar(id: int, dados: CredencialIn, ctx: Contexto = Depends(perm(CAN, "alterar")), db: Session = Depends(get_db)):
    c = _credencial(db, id, ctx)
    integracao.salvar_credencial(db, c, dados.model_dump(exclude={"convenio_id", "convenio_cobranca_id", "conta_bancaria_id"}))
    db.commit()
    return integracao.credencial_out(c)


@router.post("/credenciais/{id}/testar")
def testar(id: int, ctx: Contexto = Depends(perm(CAN, "alterar")), db: Session = Depends(get_db)):
    c = integracao.testar(db, _credencial(db, id, ctx))
    db.commit()
    return integracao.credencial_out(c)


@router.get("/credenciais/{id}/trilha")
def trilha(id: int, ctx: Contexto = Depends(perm(CAN, "consultar")), db: Session = Depends(get_db)):
    _credencial(db, id, ctx)
    linha = lambda o: {k.key: getattr(o, k.key) for k in o.__mapper__.column_attrs}  # noqa: E731
    return {"arquivos": [linha(t) for t in db.scalars(select(TrocaArquivo).where(TrocaArquivo.credencial_id == id)
                                                     .order_by(TrocaArquivo.id.desc()).limit(200))],
            "chamadas": [linha(c) for c in db.scalars(select(ChamadaApiBancaria).where(ChamadaApiBancaria.credencial_id == id)
                                                      .order_by(ChamadaApiBancaria.id.desc()).limit(200))]}


@router.post("/credenciais/{id}/coletar-retornos")
def coletar(id: int, ctx: Contexto = Depends(perm(CAN, "alterar")), db: Session = Depends(get_db)):
    r = integracao.coletar_retornos(db, _credencial(db, id, ctx), ctx.usuario.id)
    db.commit()
    return r


@router.post("/credenciais/{id}/sincronizar")
def sincronizar(id: int, ctx: Contexto = Depends(perm(CAN, "alterar")), db: Session = Depends(get_db)):
    r = integracao.sincronizar_agregador(db, _credencial(db, id, ctx))
    db.commit()
    return r


@router.post("/lotes/{id}/transmitir-api")
def transmitir_api(id: int, ctx: Contexto = Depends(perm(PAG, "alterar")), db: Session = Depends(get_db)):
    from app.modules.bancario.models import LotePagamento
    lote = db.get(LotePagamento, id)
    if lote is None or lote.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Lote não encontrado")
    r = integracao.transmitir_lote_api(db, lote, ctx.usuario.id)
    db.commit()
    return r


@router.post("/ordens/{id}/consultar")
def consultar(id: int, ctx: Contexto = Depends(perm(PAG, "consultar")), db: Session = Depends(get_db)):
    from app.modules.bancario.models import OrdemBancaria
    o = db.get(OrdemBancaria, id)
    if o is None or o.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Ordem não encontrada")
    integracao.consultar_e_liquidar(db, o, ctx.usuario.id)
    db.commit()
    return {"id": o.id, "estado": o.estado, "e2e_id": o.e2e_id, "baixa_id": o.baixa_id}


@router.post("/boletos/ler")
async def ler_boleto(arquivo: UploadFile = File(...), ctx: Contexto = Depends(perm(PAG, "consultar"))):
    conteudo = await arquivo.read()
    if len(conteudo) > 10 * 1024 * 1024:
        raise RegraNegocio("Arquivo maior que 10 MB")
    return integracao.ler_boleto_arquivo(conteudo, arquivo.content_type)


@router.post("/pix/{id}/registrar-psp")
def registrar_psp(id: int, ctx: Contexto = Depends(perm("COB_PIX", "incluir")), db: Session = Depends(get_db)):
    cob = _cob(db, id, ctx)
    r = integracao.registrar_cob_no_psp(db, cob)
    if r is None:
        raise RegraNegocio("Convênio de cobrança sem credencial de API do PSP")
    db.commit()
    return {"txid": cob.txid, "copia_cola": cob.copia_cola, "status": r.get("status")}


@router.post("/pix/{id}/consultar-psp")
def consultar_psp(id: int, ctx: Contexto = Depends(perm("COB_PIX", "consultar")), db: Session = Depends(get_db)):
    r = integracao.consultar_cob_no_psp(db, _cob(db, id, ctx), ctx.usuario.id)
    db.commit()
    return r


def _cob(db: Session, id: int, ctx: Contexto):
    from app.modules.cobranca.models import CobrancaPix, ConvenioCobranca
    cob = db.get(CobrancaPix, id)
    if cob is None or db.get(ConvenioCobranca, cob.convenio_id).coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Cobrança Pix não encontrada")
    return cob
