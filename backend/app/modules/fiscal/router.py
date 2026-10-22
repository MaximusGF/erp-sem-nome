from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import UFS, Money, OrmModel, cfop_valido, so_digitos
from app.crud import crud_router
from app.database import get_db
from app.modules.core.models import Filial
from app.modules.seguranca.service import Contexto, get_ctx, get_filial, perm, perm_rotas
from app.modules.fiscal import calculo, certificados, danfe, importacao, service, transmissao
from app.modules.fiscal.models import (
    AjusteApuracao, AliquotaUF, CertificadoDigital, EventoNFe, InutilizacaoNFe, RegraFiscal,
)

# "/fiscal/nfe" fica como "*": cada rota de NF-e declara a própria ação (transmitir, cancelar, ...),
# porque os verbos de evento não seguem a inferência padrão pelo caminho.
router = APIRouter(prefix="/fiscal", tags=["Fiscal"], dependencies=[Depends(perm_rotas({
    "/fiscal/aliquotas-uf": "FIS_REGRAS", "/fiscal/regras": "FIS_REGRAS", "/fiscal/livro": "FIS_LIVROS",
    "/fiscal/difal": "FIS_LIVROS", "/fiscal/apuracao": "FIS_APURACAO", "/fiscal/ajustes": "FIS_APURACAO",
    "/fiscal/importar-xml": "CMP_IMPORTAR_XML", "/fiscal/nfe": "*", "/fiscal/certificados": "FIS_CERTIFICADOS",
}))])
NFE = "FIS_NFE"


class AliquotaUFIn(BaseModel):
    uf: str
    aliquota_interna: Money = Field(gt=0, lt=100)
    fcp: Money = Field(default=Decimal(0), ge=0, le=4)  # FCP limitado a 2% pela EC 31, alguns estados até 4%
    difal_base_dupla: bool = True

    @model_validator(mode="after")
    def _uf(self):
        self.uf = self.uf.upper()
        if self.uf not in UFS:
            raise ValueError("UF inválida")
        return self


class AliquotaUFOut(AliquotaUFIn, OrmModel):
    pass


class RegraIn(BaseModel):
    descricao: str = Field(min_length=2, max_length=120)
    operacao: Literal["ENTRADA", "SAIDA"]
    prioridade: int = 0
    tipo_movimento_id: int | None = None
    uf_destino: str | None = None
    ncm_prefixo: str | None = None
    grupo_estoque_id: int | None = None
    contribuinte: Literal[1, 2, 9] | None = None
    cfop_interno: str
    cfop_interestadual: str
    cst_icms: str
    aliq_icms: Money | None = Field(default=None, ge=0, le=100)
    red_bc_icms: Money = Field(default=Decimal(0), ge=0, lt=100)
    mva_st: Money = Field(default=Decimal(0), ge=0)
    aliq_icms_st: Money | None = Field(default=None, ge=0, le=100)
    red_bc_st: Money = Field(default=Decimal(0), ge=0, lt=100)
    ajusta_mva: bool = True
    cst_ipi: str | None = None
    aliq_ipi: Money = Field(default=Decimal(0), ge=0, le=400)
    cst_pis: str | None = None
    aliq_pis: Money | None = Field(default=None, ge=0, le=100)
    cst_cofins: str | None = None
    aliq_cofins: Money | None = Field(default=None, ge=0, le=100)
    credita_icms: bool = True
    credita_pis_cofins: bool = True
    p_cred_sn: Money = Field(default=Decimal(0), ge=0, le=100)
    ativo: bool = True

    @model_validator(mode="after")
    def _validar(self):
        self.ncm_prefixo = so_digitos(self.ncm_prefixo) or None
        self.uf_destino = (self.uf_destino or "").upper() or None
        if self.uf_destino and self.uf_destino not in UFS:
            raise ValueError("UF de destino inválida")
        if not cfop_valido(self.cfop_interno, self.operacao, False):
            raise ValueError(f"CFOP interno {self.cfop_interno} inválido para {self.operacao.lower()} interna")
        if not cfop_valido(self.cfop_interestadual, self.operacao, True):
            raise ValueError(f"CFOP {self.cfop_interestadual} inválido para {self.operacao.lower()} interestadual")
        if self.cst_ipi and self.cst_ipi not in {"00", "01", "02", "03", "04", "05", "49", "50", "51", "52", "53",
                                                 "54", "55", "99"}:
            raise ValueError("CST de IPI inválido")
        validos = calculo.CST_PIS_SAIDA if self.operacao == "SAIDA" else calculo.CST_PIS_ENTRADA
        for nome, cst in (("PIS", self.cst_pis), ("COFINS", self.cst_cofins)):
            if cst and cst not in validos:
                raise ValueError(f"CST de {nome} {cst} inválido para {self.operacao.lower()}")
        # valida a coerência CST x alíquotas sem amarrar ao regime (o regime é checado no cálculo)
        regra = calculo.Regra(cfop_interno=self.cfop_interno, cfop_interestadual=self.cfop_interestadual,
                              cst_icms=self.cst_icms, red_bc_icms=self.red_bc_icms, mva_st=self.mva_st,
                              aliq_icms_st=self.aliq_icms_st, red_bc_st=self.red_bc_st)
        try:
            calculo.validar_regra(regra)
        except Exception as exc:  # noqa: BLE001
            raise ValueError(str(exc)) from exc
        return self


class RegraOut(RegraIn, OrmModel):
    id: int


class AjusteIn(BaseModel):
    imposto: Literal["ICMS", "ICMS_ST", "IPI", "PIS", "COFINS"]
    ano: int = Field(ge=2000, le=2100)
    mes: int = Field(ge=1, le=12)
    tipo: Literal["OUTROS_DEBITOS", "OUTROS_CREDITOS", "ESTORNO_DEBITO", "ESTORNO_CREDITO", "DEDUCAO"]
    valor: Money = Field(gt=0)
    descricao: str = Field(min_length=3, max_length=200)


class AjusteOut(AjusteIn, OrmModel):
    id: int


@router.get("/aliquotas-uf", response_model=list[AliquotaUFOut])
def listar_aliquotas(db: Session = Depends(get_db)):
    return db.scalars(select(AliquotaUF).order_by(AliquotaUF.uf)).all()


@router.put("/aliquotas-uf", response_model=AliquotaUFOut)
def salvar_aliquota(dados: AliquotaUFIn, db: Session = Depends(get_db)):
    obj = db.merge(AliquotaUF(**dados.model_dump()))
    db.commit()
    return obj


@router.delete("/aliquotas-uf/{uf}", status_code=204)
def excluir_aliquota(uf: str, db: Session = Depends(get_db)):
    obj = db.get(AliquotaUF, uf.upper())
    if obj is None:
        raise HTTPException(404, "UF não cadastrada")
    db.delete(obj)
    db.commit()


router.include_router(crud_router(model=RegraFiscal, schema_in=RegraIn, schema_out=RegraOut, prefix="/regras",
                                  tag="Fiscal", recurso="FIS_REGRAS", busca=("descricao", "ncm_prefixo", "cfop_interno"),
                                  filtros_bool=("ativo",), ordem=RegraFiscal.descricao))


@router.get("/livro/{operacao}")
def livro(operacao: Literal["ENTRADA", "SAIDA"], inicio: date, fim: date, filial: Filial = Depends(get_filial),
          db: Session = Depends(get_db)):
    return service.livro(db, filial.id, operacao, inicio, fim)


@router.get("/apuracao/{imposto}")
def apuracao(imposto: str, ano: int, mes: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    return service.apurar(db, filial, imposto, ano, mes)


@router.post("/apuracao/{imposto}/fechar")
def fechar(imposto: str, ano: int, mes: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    service.fechar(db, filial, imposto, ano, mes)
    db.commit()
    return service.apurar(db, filial, imposto, ano, mes)


@router.post("/apuracao/{imposto}/reabrir")
def reabrir(imposto: str, ano: int, mes: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    service.reabrir(db, filial, imposto, ano, mes)
    db.commit()
    return service.apurar(db, filial, imposto, ano, mes)


@router.get("/ajustes", response_model=list[AjusteOut])
def listar_ajustes(ano: int, mes: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    return db.scalars(select(AjusteApuracao).where(AjusteApuracao.filial_id == filial.id,
                                                   AjusteApuracao.ano == ano, AjusteApuracao.mes == mes)).all()


@router.post("/ajustes", response_model=AjusteOut, status_code=201)
def criar_ajuste(dados: AjusteIn, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    service.exigir_periodo_aberto(db, filial.id, date(dados.ano, dados.mes, 1))
    ajuste = AjusteApuracao(filial_id=filial.id, **dados.model_dump())
    db.add(ajuste)
    db.commit()
    return ajuste


@router.delete("/ajustes/{id}", status_code=204)
def excluir_ajuste(id: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    ajuste = db.get(AjusteApuracao, id)
    if ajuste is None or ajuste.filial_id != filial.id:
        raise HTTPException(404, "Ajuste não encontrado")
    service.exigir_periodo_aberto(db, filial.id, date(ajuste.ano, ajuste.mes, 1))
    db.delete(ajuste)
    db.commit()


@router.get("/difal")
def difal(ano: int, mes: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    return service.difal_por_uf(db, filial, ano, mes)


@router.post("/importar-xml")
async def importar_xml(arquivo: UploadFile = File(...), tipo_id: int = Form(...),
                       condicao_pagamento_id: int | None = Form(None), db: Session = Depends(get_db)):
    conteudo = await arquivo.read()
    if len(conteudo) > 5 * 1024 * 1024:
        raise HTTPException(413, "Arquivo maior que 5 MB")
    return importacao.ler_xml(db, conteudo, tipo_id, condicao_pagamento_id)


# ---- Certificados digitais (A1) --------------------------------------------

def _filial_do_ctx(db: Session, ctx: Contexto, filial_id: int | None) -> Filial:
    if filial_id is None:
        return ctx.exigir_filial()
    alvo = next((f for f in ctx.filiais_permitidas if f.id == filial_id), None)
    if alvo is None:
        raise HTTPException(404, "Filial não encontrada entre as suas")
    return alvo


def _certificado(db: Session, id: int, ctx: Contexto) -> CertificadoDigital:
    cert = db.get(CertificadoDigital, id)
    if cert is None or cert.filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise HTTPException(404, "Certificado não encontrado")
    return cert


@router.get("/certificados")
def listar_certificados(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """Lista os certificados das filiais do usuário. Nunca devolve o arquivo nem a senha."""
    stmt = (select(CertificadoDigital).where(CertificadoDigital.filial_id.in_(ctx.filiais_ids))
            .order_by(CertificadoDigital.filial_id, CertificadoDigital.ativo.desc(),
                      CertificadoDigital.valido_ate.desc()))
    return [certificados.resumo(c) for c in db.scalars(stmt)]


@router.post("/certificados", status_code=201)
async def enviar_certificado(arquivo: UploadFile = File(...), senha: str = Form(...),
                             filial_id: int | None = Form(None), ctx: Contexto = Depends(get_ctx),
                             db: Session = Depends(get_db)):
    """Envia o .pfx (A1). Valida senha, validade e se o CNPJ do certificado é o da filial."""
    filial = _filial_do_ctx(db, ctx, filial_id)
    conteudo = await arquivo.read()
    cert = certificados.salvar(db, filial, arquivo.filename or "", conteudo, senha, ctx.usuario.id)
    db.commit()
    return certificados.resumo(cert)


@router.post("/certificados/{id}/ativar")
def ativar_certificado(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    cert = _certificado(db, id, ctx)
    for outro in db.scalars(select(CertificadoDigital).where(CertificadoDigital.filial_id == cert.filial_id,
                                                             CertificadoDigital.ativo)):
        outro.ativo = False
    cert.ativo = True
    db.commit()
    return certificados.resumo(cert)


@router.delete("/certificados/{id}", status_code=204)
def excluir_certificado(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    db.delete(_certificado(db, id, ctx))
    db.commit()


# ---- NF-e: monitor, transmissão e eventos na SEFAZ -------------------------

class JustificativaIn(BaseModel):
    justificativa: str = Field(min_length=15, max_length=255,
                               description="Justificativa exigida pela SEFAZ (15 a 255 caracteres)")


class CorrecaoIn(BaseModel):
    texto: str = Field(min_length=15, max_length=1000)


class InutilizacaoIn(BaseModel):
    serie: int = Field(ge=0, le=889)
    numero_inicial: int = Field(ge=1)
    numero_final: int = Field(ge=1)
    justificativa: str = Field(min_length=15, max_length=255)
    ano: int | None = Field(default=None, ge=2000, le=2100)
    modelo: Literal["55", "65"] = "55"


class EventoOut(OrmModel):
    id: int
    chave: str
    tipo_evento: str
    descricao: str
    sequencia: int
    justificativa: str | None
    cstat: str | None
    motivo: str | None
    protocolo: str | None
    ambiente: int


class InutilizacaoOut(OrmModel):
    id: int
    ano: int
    modelo: str
    serie: int
    numero_inicial: int
    numero_final: int
    justificativa: str
    cstat: str | None
    motivo: str | None
    protocolo: str | None


def _movimento_nfe(db: Session, id: int, ctx: Contexto):
    """Carrega o movimento com NF-e dentro das filiais do usuário."""
    from app.modules.movimentos.models import Movimento
    mov = db.get(Movimento, id)
    if mov is None or mov.filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise HTTPException(404, "Documento não encontrado nas filiais permitidas")
    return mov


def _filial_do_movimento(db: Session, mov) -> Filial:
    return db.get(Filial, mov.filial_id)


@router.get("/nfe")
def monitor_nfe(status: str | None = None, q: str | None = None, limit: int = Query(300, le=2000),
                ctx: Contexto = Depends(perm(NFE, "consultar")), db: Session = Depends(get_db)):
    """Monitor de NF-e: situação na SEFAZ de cada documento emitido pelas filiais do usuário."""
    from app.modules.movimentos.models import Movimento, TipoMovimento
    stmt = (select(Movimento).join(TipoMovimento, Movimento.tipo_id == TipoMovimento.id)
            .where(Movimento.filial_id.in_(ctx.filiais_ids), TipoMovimento.emite_nfe,
                   Movimento.chave_acesso.is_not(None)))
    if status:
        stmt = stmt.where(Movimento.status_nfe == status)
    if q:
        stmt = stmt.where(Movimento.chave_acesso == q)
    movs = db.scalars(stmt.order_by(Movimento.id.desc()).limit(limit)).unique().all()
    return [{"id": m.id, "numero": m.numero, "serie": m.serie, "chave": m.chave_acesso,
             "emissao": m.data_emissao, "parceiro": m.parceiro_nome, "valor_total": float(m.valor_total),
             "status": m.status, "status_nfe": m.status_nfe, "cstat": m.cstat_nfe, "motivo": m.motivo_nfe,
             "protocolo": m.protocolo_nfe, "autorizada_em": m.data_autorizacao,
             "tipo": m.tipo.descricao} for m in movs]


@router.get("/nfe/status-servico")
def status_servico(filial: Filial = Depends(get_filial), ctx: Contexto = Depends(perm(NFE, "consultar")),
                   db: Session = Depends(get_db)):
    return transmissao.status_servico(db, filial)


@router.get("/nfe/inutilizacoes", response_model=list[InutilizacaoOut])
def listar_inutilizacoes(ctx: Contexto = Depends(perm(NFE, "consultar")), db: Session = Depends(get_db)):
    return db.scalars(select(InutilizacaoNFe).where(InutilizacaoNFe.filial_id.in_(ctx.filiais_ids))
                      .order_by(InutilizacaoNFe.id.desc())).all()


@router.post("/nfe/inutilizar", response_model=InutilizacaoOut, status_code=201)
def inutilizar(dados: InutilizacaoIn, filial: Filial = Depends(get_filial),
               ctx: Contexto = Depends(perm(NFE, "inutilizar")), db: Session = Depends(get_db)):
    registro = transmissao.inutilizar(
        db, filial, serie=dados.serie, num_inicial=dados.numero_inicial, num_final=dados.numero_final,
        justificativa=dados.justificativa, ano=dados.ano, modelo=dados.modelo, usuario_id=ctx.usuario.id)
    db.commit()
    return registro


@router.post("/nfe/{id}/transmitir")
def transmitir(id: int, ctx: Contexto = Depends(perm(NFE, "transmitir")), db: Session = Depends(get_db)):
    """Assina a NF-e com o certificado da filial e envia à SEFAZ. Rejeição não é erro: fica registrada."""
    mov = _movimento_nfe(db, id, ctx)
    ret = transmissao.transmitir(db, _filial_do_movimento(db, mov), mov)
    db.commit()
    return {"status_nfe": mov.status_nfe, "cstat": ret.cstat, "motivo": ret.motivo,
            "protocolo": mov.protocolo_nfe, "chave": mov.chave_acesso,
            "autorizada_em": mov.data_autorizacao}


@router.post("/nfe/{id}/cancelar", response_model=EventoOut, status_code=201)
def cancelar_nfe(id: int, dados: JustificativaIn, ctx: Contexto = Depends(perm(NFE, "cancelar")),
                 db: Session = Depends(get_db)):
    """Transmite o evento de cancelamento (110111) e, homologado, reverte o documento no ERP."""
    mov = _movimento_nfe(db, id, ctx)
    evento = transmissao.cancelar(db, _filial_do_movimento(db, mov), mov, dados.justificativa, ctx.usuario.id)
    db.commit()
    return evento


@router.post("/nfe/{id}/carta-correcao", response_model=EventoOut, status_code=201)
def carta_correcao(id: int, dados: CorrecaoIn, ctx: Contexto = Depends(perm(NFE, "transmitir")),
                   db: Session = Depends(get_db)):
    """Carta de Correção Eletrônica (evento 110110). Não altera o XML autorizado."""
    mov = _movimento_nfe(db, id, ctx)
    evento = transmissao.carta_correcao(db, _filial_do_movimento(db, mov), mov, dados.texto, ctx.usuario.id)
    db.commit()
    return evento


@router.post("/nfe/{id}/consultar")
def consultar_nfe(id: int, ctx: Contexto = Depends(perm(NFE, "consultar")), db: Session = Depends(get_db)):
    mov = _movimento_nfe(db, id, ctx)
    return transmissao.consultar(db, _filial_do_movimento(db, mov), mov)


@router.get("/nfe/{id}/eventos", response_model=list[EventoOut])
def eventos_nfe(id: int, ctx: Contexto = Depends(perm(NFE, "consultar")), db: Session = Depends(get_db)):
    mov = _movimento_nfe(db, id, ctx)
    return db.scalars(select(EventoNFe).where(EventoNFe.chave == mov.chave_acesso)
                      .order_by(EventoNFe.id)).all()


@router.get("/nfe/{id}/xml")
def xml_nfe(id: int, ctx: Contexto = Depends(perm(NFE, "consultar")), db: Session = Depends(get_db)):
    mov = _movimento_nfe(db, id, ctx)
    conteudo = mov.xml_autorizado or mov.xml_nfe
    if not conteudo:
        raise HTTPException(404, "Documento sem XML de NF-e")
    sufixo = "procNFe" if mov.xml_autorizado else "nfe"
    return Response(conteudo, media_type="application/xml",
                    headers={"Content-Disposition": f'attachment; filename="{mov.chave_acesso}-{sufixo}.xml"'})


@router.get("/nfe/{id}/danfe")
def danfe_pdf(id: int, ctx: Contexto = Depends(perm(NFE, "consultar")), db: Session = Depends(get_db)):
    mov = _movimento_nfe(db, id, ctx)
    if not mov.chave_acesso:
        raise HTTPException(404, "Documento sem NF-e")
    cce = db.scalars(select(EventoNFe).where(EventoNFe.chave == mov.chave_acesso,
                                             EventoNFe.tipo_evento == "110110")
                     .order_by(EventoNFe.sequencia)).all()
    pdf = danfe.gerar(mov, _filial_do_movimento(db, mov), list(cce))
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="danfe-{mov.numero}.pdf"'})
