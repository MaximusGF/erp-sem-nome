from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import UFS, Money, OrmModel, RegraNegocio, cfop_valido, so_digitos
from app.crud import crud_router
from app.database import get_db
from app.modules.core.models import Filial
from app.modules.seguranca.service import Contexto, get_ctx, get_filial, perm, perm_rotas
from app.modules.fiscal import (
    calculo, certificados, danfe, dfe, gestao, importacao, reinf, retencoes, service, sped, transmissao,
)
from app.modules.fiscal.models import (
    AjusteApuracao, AliquotaUF, CertificadoDigital, ControleNsu, DocumentoRecebido, EventoNFe, InutilizacaoNFe,
    RegraFiscal, RegraRetencao, RetencaoAplicada,
)

# "/fiscal/nfe" fica como "*": cada rota de NF-e declara a própria ação (transmitir, cancelar, ...),
# porque os verbos de evento não seguem a inferência padrão pelo caminho.
router = APIRouter(prefix="/fiscal", tags=["Fiscal"], dependencies=[Depends(perm_rotas({
    "/fiscal/aliquotas-uf": "FIS_REGRAS", "/fiscal/regras": "FIS_REGRAS", "/fiscal/livro": "FIS_LIVROS",
    "/fiscal/difal": "FIS_LIVROS", "/fiscal/apuracao": "FIS_APURACAO", "/fiscal/ajustes": "FIS_APURACAO",
    "/fiscal/importar-xml": "CMP_IMPORTAR_XML", "/fiscal/nfe": "*", "/fiscal/certificados": "FIS_CERTIFICADOS",
    "/fiscal/simulador": "*", "/fiscal/auditoria": "FIS_LIVROS", "/fiscal/painel": "FIS_LIVROS",
    "/fiscal/regras-retencao": "FIS_RETENCOES", "/fiscal/retencoes": "FIS_RETENCOES",
    "/fiscal/sped": "FIS_SPED", "/fiscal/reinf": "FIS_SPED", "/fiscal/recebidos": "FIS_RECEBIDOS",
    "/fiscal/fechamento": "FIS_SPED",  # claude-2 — V10 AUT-060
    "/fiscal/referencias": "*",  # claude-2 — tabelas oficiais (CEST): consulta para quem cadastra produto
    "/fiscal/ibpt": "FIS_REGRAS",  # claude-2 — tributos aproximados pela API do IBPT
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


def _versionar_regra(db: Session, ctx: Contexto, obj: RegraFiscal) -> None:
    from app.modules.fiscal.dominio10 import guardar_versao_regra
    guardar_versao_regra(db, ctx, obj)  # v5 10-03: a versão anterior fica guardada


from app.modules.fiscal import referencias as _referencias  # noqa: E402 — claude-2: modelos de regra e tabelas oficiais
router.include_router(_referencias.router)  # claude-2 — antes do CRUD, para /regras/modelos não cair em /regras/{id}
from app.modules.fiscal import ibpt as _ibpt  # noqa: E402 — claude-2: tributos aproximados (IBPT) automáticos
router.include_router(_ibpt.router)  # claude-2
router.include_router(crud_router(model=RegraFiscal, schema_in=RegraIn, schema_out=RegraOut, prefix="/regras",
                                  tag="Fiscal", recurso="FIS_REGRAS", busca=("descricao", "ncm_prefixo", "cfop_interno"),
                                  filtros_bool=("ativo",), ordem=RegraFiscal.descricao, validar=_versionar_regra, grupo=True))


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
    r = transmissao.consultar(db, _filial_do_movimento(db, mov), mov)
    db.commit()  # claude-2 — a consulta pode registrar a autorização que estava sem resposta
    return r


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


# ---- Simulador tributário, auditoria e painel (ERP-0144, 0152, 0132) ----------------------

class ItemSimulacaoIn(BaseModel):
    produto_id: int
    quantidade: Decimal = Field(default=Decimal(1), gt=0)
    valor_unitario: Money = Field(gt=0)
    desconto: Money = Field(default=Decimal(0), ge=0)
    frete: Money = Field(default=Decimal(0), ge=0)


class SimulacaoFiscalIn(BaseModel):
    operacao: Literal["ENTRADA", "SAIDA"] = "SAIDA"
    tipo_movimento_id: int
    parceiro_id: int | None = None
    uf: str | None = Field(default=None, min_length=2, max_length=2)
    contribuinte: Literal[1, 2, 9] | None = None
    consumidor_final: bool | None = None
    itens: list[ItemSimulacaoIn] = Field(min_length=1, max_length=200)


@router.post("/simulador")
def simulador(dados: SimulacaoFiscalIn, ctx: Contexto = Depends(perm("FIS_REGRAS", "consultar")),
              db: Session = Depends(get_db)):
    """Calcula os tributos como a nota calcularia, sem gravar nada: mesma regra, mesmo motor."""
    from app.modules.cadastros.models import Parceiro
    parceiro = db.get(Parceiro, dados.parceiro_id) if dados.parceiro_id else None
    if dados.parceiro_id and parceiro is None:
        raise HTTPException(404, "Parceiro não encontrado")
    return gestao.simular(db, filial=ctx.exigir_filial(), operacao=dados.operacao,
                          tipo_movimento_id=dados.tipo_movimento_id, parceiro=parceiro, uf=dados.uf,
                          contribuinte=dados.contribuinte, consumidor_final=dados.consumidor_final,
                          itens=[i.model_dump() for i in dados.itens])


@router.get("/auditoria")
def auditoria(de: date, ate: date, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    return gestao.auditar(db, filial, de, ate)


@router.get("/painel")
def painel_fiscal(ano: int, mes: int = Query(ge=1, le=12), filial: Filial = Depends(get_filial),
                  db: Session = Depends(get_db)):
    return gestao.painel(db, filial, ano, mes)


# ---- Retenções na fonte (ERP-0147) --------------------------------------------------------

class RegraRetencaoIn(BaseModel):
    tributo: Literal["IRRF", "PIS", "COFINS", "CSLL", "PCC", "INSS", "ISS"]
    descricao: str = Field(min_length=3, max_length=120)
    aliquota: Decimal = Field(gt=0, le=100)
    valor_minimo: Money = Field(default=Decimal(0), ge=0)
    codigo_receita: str | None = Field(default=None, max_length=10)
    codigo_reinf: str | None = Field(default=None, max_length=9, description="natRend (R-4020) ou tpServico (R-2010)")
    natureza_id: int | None = None
    orgao_parceiro_id: int
    natureza_recolhimento_id: int | None = None
    dia_vencimento: int = Field(default=20, ge=1, le=31)
    antecipa_dia_util: bool = True
    somente_pj: bool = True
    ativo: bool = True


class RegraRetencaoOut(RegraRetencaoIn, OrmModel):
    id: int


class AplicarRetencaoIn(BaseModel):
    titulo_id: int
    regra_ids: list[int] | None = Field(default=None, description="Vazio = todas as regras aplicáveis")
    data: date = Field(default_factory=date.today)


class EstornarRetencaoIn(BaseModel):
    titulo_id: int
    motivo: str = Field(min_length=5, max_length=200)
    data: date = Field(default_factory=date.today)


def _titulo_fiscal(db: Session, id: int, ctx: Contexto):
    from app.modules.financeiro.models import Titulo
    t = db.get(Titulo, id)
    if t is None or t.filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise HTTPException(404, "Título não encontrado nas filiais permitidas")
    return t


@router.get("/regras-retencao", response_model=list[RegraRetencaoOut])
def listar_regras_retencao(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return db.scalars(select(RegraRetencao).where(RegraRetencao.coligada_id == ctx.coligada.id)
                      .order_by(RegraRetencao.tributo, RegraRetencao.id)).all()


@router.post("/regras-retencao", response_model=RegraRetencaoOut, status_code=201)
def criar_regra_retencao(dados: RegraRetencaoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    r = RegraRetencao(**dados.model_dump(), coligada_id=ctx.coligada.id)
    db.add(r)
    db.commit()
    return r


@router.put("/regras-retencao/{id}", response_model=RegraRetencaoOut)
def alterar_regra_retencao(id: int, dados: RegraRetencaoIn, ctx: Contexto = Depends(get_ctx),
                           db: Session = Depends(get_db)):
    r = db.get(RegraRetencao, id)
    if r is None or r.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Regra não encontrada")
    for campo, valor in dados.model_dump().items():
        setattr(r, campo, valor)
    db.commit()
    return r


@router.get("/retencoes/simular")
def simular_retencoes(titulo_id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return retencoes.simular(db, _titulo_fiscal(db, titulo_id, ctx), ctx.coligada.id)


@router.post("/retencoes/aplicar", status_code=201)
def aplicar_retencoes(dados: AplicarRetencaoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    titulo = _titulo_fiscal(db, dados.titulo_id, ctx)
    aplicadas = retencoes.aplicar(db, titulo, ctx.coligada.id, dados.data, dados.regra_ids, ctx.usuario.id)
    db.commit()
    return {"titulo_id": titulo.id, "saldo_liquido": float(titulo.saldo),
            "retencoes": [{"id": r.id, "tributo": r.tributo, "valor": float(r.valor), "dispensada": r.dispensada,
                           "titulo_recolhimento_id": r.titulo_recolhimento_id} for r in aplicadas]}


@router.post("/retencoes/estornar")
def estornar_retencoes(dados: EstornarRetencaoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    qtd = retencoes.estornar(db, _titulo_fiscal(db, dados.titulo_id, ctx), dados.data, dados.motivo)
    db.commit()
    return {"estornadas": qtd}


@router.get("/retencoes")
def resumo_retencoes(competencia: str = Query(pattern=r"^\d{4}-\d{2}$"), ctx: Contexto = Depends(get_ctx),
                     db: Session = Depends(get_db)):
    return retencoes.resumo_competencia(db, ctx.filiais_ids, competencia)


@router.get("/retencoes/titulo/{titulo_id}")
def retencoes_do_titulo(titulo_id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    _titulo_fiscal(db, titulo_id, ctx)
    return [{"id": r.id, "tributo": r.tributo, "competencia": r.competencia, "base": float(r.base),
             "aliquota": float(r.aliquota), "valor": float(r.valor), "dispensada": r.dispensada,
             "codigo_receita": r.codigo_receita, "titulo_recolhimento_id": r.titulo_recolhimento_id,
             "estornada": r.estornada}
            for r in db.scalars(select(RetencaoAplicada).where(RetencaoAplicada.titulo_id == titulo_id)
                                .order_by(RetencaoAplicada.id))]


# ---- SPED e EFD-Reinf (ERP-0149, 0150, 0151) -----------------------------------------------

class ContabilistaIn(BaseModel):
    nome: str = Field(min_length=3, max_length=100)
    cpf: str = Field(pattern=r"^\d{11}$")
    crc: str = Field(min_length=3, max_length=15)
    cnpj: str | None = Field(default=None, pattern=r"^\d{14}$")
    cep: str | None = None
    endereco: str | None = None
    numero: str | None = None
    bairro: str | None = None
    telefone: str | None = None
    email: str | None = None
    codigo_municipio: str | None = Field(default=None, pattern=r"^\d{7}$")


class SpedIn(BaseModel):
    ano: int = Field(ge=2000, le=2100)
    mes: int = Field(ge=1, le=12)
    cod_ver: str | None = Field(default=None, pattern=r"^\d{3}$", description="Versão do leiaute vigente no período")
    contabilista: ContabilistaIn | None = None


def _arquivo_sped(conteudo: str, nome: str, conferir_apenas: bool):
    if conferir_apenas:
        return sped.conferir(conteudo)
    return Response(conteudo.encode("latin-1", "replace"), media_type="text/plain; charset=latin-1",
                    headers={"Content-Disposition": f'attachment; filename="{nome}"',
                             "X-Sped-Linhas": str(len(conteudo.splitlines()))})


@router.post("/sped/efd-icms-ipi")
def gerar_efd_icms_ipi(dados: SpedIn, conferir: bool = False, filial: Filial = Depends(get_filial),
                       db: Session = Depends(get_db)):
    if not conferir:  # claude-2 — V10 AUT-060: pendência crítica do período bloqueia a geração
        from app.modules.fiscal import fechamento
        fechamento.exigir_liberada(db, filial, dados.ano, dados.mes)
    conteudo = sped.efd_icms_ipi(db, filial, dados.ano, dados.mes, dados.cod_ver or "020",
                                 dados.contabilista.model_dump() if dados.contabilista else None)
    return _arquivo_sped(conteudo, f"EFD-ICMS-IPI-{filial.cnpj}-{dados.ano}{dados.mes:02d}.txt", conferir)


@router.post("/sped/efd-contribuicoes")
def gerar_efd_contribuicoes(dados: SpedIn, conferir: bool = False, filial: Filial = Depends(get_filial),
                            db: Session = Depends(get_db)):
    if not conferir:  # claude-2 — V10 AUT-060
        from app.modules.fiscal import fechamento
        fechamento.exigir_liberada(db, filial, dados.ano, dados.mes)
    conteudo = sped.efd_contribuicoes(db, filial, dados.ano, dados.mes, dados.cod_ver or "006",
                                      dados.contabilista.model_dump() if dados.contabilista else None)
    return _arquivo_sped(conteudo, f"EFD-CONTRIBUICOES-{filial.cnpj}-{dados.ano}{dados.mes:02d}.txt", conferir)


@router.get("/reinf")
def eventos_reinf(competencia: str = Query(pattern=r"^\d{4}-\d{2}$"), filial: Filial = Depends(get_filial),
                  db: Session = Depends(get_db)):
    return reinf.gerar(db, filial, competencia, filial.ambiente_nfe)


@router.get("/reinf/arquivo")
def arquivo_reinf(competencia: str = Query(pattern=r"^\d{4}-\d{2}$"), filial: Filial = Depends(get_filial),
                  db: Session = Depends(get_db)):
    import io
    import zipfile
    eventos = reinf.gerar(db, filial, competencia, filial.ambiente_nfe)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for e in eventos:
            z.writestr(f"{e['evento']}-{e['id']}.xml", '<?xml version="1.0" encoding="UTF-8"?>' + e["xml"])
    return Response(buffer.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="reinf-{competencia}.zip"'})


# ---- Documentos recebidos e manifestação (ERP-0134, 0139, 0140) ----------------------------

class ChaveIn(BaseModel):
    chave: str = Field(min_length=44, max_length=60)


class ManifestacaoIn(BaseModel):
    tipo: Literal["CIENCIA", "CONFIRMADA", "DESCONHECIDA", "NAO_REALIZADA"]
    justificativa: str | None = Field(default=None, max_length=255)


def _doc_recebido_out(d: DocumentoRecebido) -> dict:
    return {"id": d.id, "chave": d.chave, "nsu": d.nsu, "origem": d.origem, "cnpj_emitente": d.cnpj_emitente,
            "nome_emitente": d.nome_emitente, "data_emissao": d.data_emissao, "valor": d.valor,
            "situacao_sefaz": d.situacao_sefaz, "tem_xml": bool(d.xml), "manifestacao": d.manifestacao,
            "data_manifestacao": d.data_manifestacao, "protocolo_manifestacao": d.protocolo_manifestacao,
            "justificativa": d.justificativa, "movimento_id": d.movimento_id}


def _doc_recebido(db: Session, id: int, filial: Filial) -> DocumentoRecebido:
    d = db.get(DocumentoRecebido, id)
    if d is None or d.filial_id != filial.id:
        raise HTTPException(404, "Documento não encontrado nesta filial")
    return d


@router.get("/recebidos")
def listar_recebidos(manifestacao: str | None = None, pendentes: bool = False, filial: Filial = Depends(get_filial),
                     db: Session = Depends(get_db)):
    st = select(DocumentoRecebido).where(DocumentoRecebido.filial_id == filial.id)
    if manifestacao:
        st = st.where(DocumentoRecebido.manifestacao == manifestacao)
    if pendentes:
        st = st.where(DocumentoRecebido.manifestacao.in_(("NENHUMA", "CIENCIA")))
    controle = db.get(ControleNsu, filial.id)
    return {"ultimo_nsu": controle.ultimo_nsu if controle else None,
            "ultima_consulta": controle.ultima_consulta if controle else None,
            "ultimo_status": controle.ultimo_status if controle else None,
            "documentos": [_doc_recebido_out(d) for d in db.scalars(st.order_by(DocumentoRecebido.id.desc()).limit(500))]}


@router.post("/recebidos/consultar")
def consultar_dfe(filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    """Busca no Ambiente Nacional os documentos emitidos contra a filial desde o último NSU."""
    r = dfe.consultar_distribuicao(db, filial, transmissao._credencial(db, filial.id))
    db.commit()
    return r


@router.post("/recebidos/chave", status_code=201)
def incluir_chave(dados: ChaveIn, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    d = dfe.registrar_chave(db, filial, dados.chave)
    db.commit()
    return _doc_recebido_out(d)


@router.post("/recebidos/xml", status_code=201)
async def incluir_xml_recebido(arquivo: UploadFile = File(...), filial: Filial = Depends(get_filial),
                               db: Session = Depends(get_db)):
    d = dfe.registrar_xml(db, filial, (await arquivo.read()).decode("utf-8"))
    db.commit()
    return _doc_recebido_out(d)


@router.post("/recebidos/{id}/manifestar")
def manifestar(id: int, dados: ManifestacaoIn, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    d = dfe.manifestar(db, _doc_recebido(db, id, filial), filial, dados.tipo, dados.justificativa,
                       lambda xml, ident: transmissao._assinar_evento(db, filial.id, xml, ident, "infEvento"),
                       transmissao._credencial(db, filial.id))
    db.commit()
    return _doc_recebido_out(d)


@router.get("/recebidos/{id}/xml")
def xml_recebido(id: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    d = _doc_recebido(db, id, filial)
    if not d.xml:
        raise RegraNegocio("Só o resumo está disponível: manifeste ciência e consulte de novo para baixar o XML")
    return Response(d.xml, media_type="application/xml",
                    headers={"Content-Disposition": f'attachment; filename="{d.chave}.xml"'})


# claude-2 — V10 AUT-060: checklist fiscal do período e liberação da geração com motivo
class LiberarGeracaoIn(BaseModel):
    motivo: str = Field(min_length=10, max_length=300)


def _ano_mes(competencia: str) -> tuple[int, int]:
    import re
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", competencia):
        raise RegraNegocio("Competência no formato AAAA-MM")
    return int(competencia[:4]), int(competencia[5:])


@router.get("/fechamento/{competencia}")
def checklist_fiscal(competencia: str, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    from app.modules.fiscal import fechamento
    return fechamento.checklist(db, filial, *_ano_mes(competencia))


@router.post("/fechamento/{competencia}/liberar-geracao")
def liberar_geracao_fiscal(competencia: str, dados: LiberarGeracaoIn, filial: Filial = Depends(get_filial),
                           db: Session = Depends(get_db)):
    from app.modules.fiscal import fechamento
    r = fechamento.liberar_geracao(db, filial, *_ano_mes(competencia), dados.motivo, db.info.get("usuario_id"))
    db.commit()
    return r


from app.modules.fiscal import fechamento as _fechamento  # noqa: E402,F401 — registra a tabela de liberações
