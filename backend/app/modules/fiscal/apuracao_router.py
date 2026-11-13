from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.fiscal import conciliacao, creditos, entradas_xml, reforma, reinf_envio
from app.modules.fiscal.apuracao_models import (
    ClassificacaoReforma, EntradaXml, EventoReinf, ImpostoSeletivo, LoteReinf, ParametroReforma, RegraEntrada,
)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/fiscal", tags=["Fiscal — apuração e conciliação"])
SPED, REFORMA, CONC, ENTRADAS = "FIS_SPED", "FIS_REFORMA", "FIS_CONCILIACAO", "FIS_ENTRADAS_XML"


def _linha(obj, *excluir) -> dict:
    return {c.key: getattr(obj, c.key) for c in obj.__mapper__.column_attrs if c.key not in excluir}


def _competencia(valor: str) -> str:
    try:
        ano, mes = map(int, valor.split("-"))
        date(ano, mes, 1)
    except ValueError as exc:
        raise RegraNegocio("Competência no formato AAAA-MM") from exc
    return f"{ano:04d}-{mes:02d}"


# ---- EFD-Reinf ----------------------------------------------------------------------------------

class ResponsavelIn(BaseModel):
    nome: str = Field(min_length=3, max_length=70)
    cpf: str = Field(pattern=r"^\d{11}$")
    telefone: str | None = Field(default=None, pattern=r"^\d{10,13}$")
    email: str | None = Field(default=None, max_length=60)


class EnvioReinfIn(BaseModel):
    competencia: str
    incluir_r1000: bool = False
    fechar: bool = True
    retificar: bool = False
    responsavel: ResponsavelIn | None = None
    classificacao_tributaria: str = Field(default="99", pattern=r"^\d{2}$")  # tabela 08 da Reinf


def _lote_saida(db: Session, lote: LoteReinf) -> dict:
    eventos = db.scalars(select(EventoReinf).where(EventoReinf.lote_id == lote.id).order_by(EventoReinf.id))
    return {**_linha(lote, "xml_lote", "retorno"),
            "eventos": [_linha(e, "xml_assinado") for e in eventos]}


@router.get("/reinf/lotes")
def lotes_reinf(competencia: str | None = None, ctx: Contexto = Depends(perm(SPED, "consultar")),
                db: Session = Depends(get_db)):
    stmt = select(LoteReinf).where(LoteReinf.filial_id == ctx.exigir_filial().id).order_by(LoteReinf.id.desc())
    if competencia:
        stmt = stmt.where(LoteReinf.competencia == _competencia(competencia))
    return [_lote_saida(db, l) for l in db.scalars(stmt.limit(100))]


@router.post("/reinf/lotes")
def enviar_reinf(dados: EnvioReinfIn, ctx: Contexto = Depends(perm(SPED, "incluir")), db: Session = Depends(get_db)):
    lote = reinf_envio.enviar(db, ctx.exigir_filial(), _competencia(dados.competencia), dados.incluir_r1000,
                              dados.fechar, dados.retificar, usuario_id=db.info.get("usuario_id"),
                              responsavel=dados.responsavel.model_dump() if dados.responsavel else None,
                              classificacao_tributaria=dados.classificacao_tributaria)
    db.commit()
    return _lote_saida(db, lote)


def _lote(db: Session, id: int, ctx: Contexto) -> LoteReinf:
    lote = db.get(LoteReinf, id)
    if lote is None or lote.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Lote não encontrado")
    return lote


@router.post("/reinf/lotes/{id}/consultar")
def consultar_reinf(id: int, ctx: Contexto = Depends(perm(SPED, "incluir")), db: Session = Depends(get_db)):
    lote = reinf_envio.consultar(db, _lote(db, id, ctx))
    db.commit()
    return _lote_saida(db, lote)


@router.get("/reinf/lotes/{id}/xml")
def xml_lote_reinf(id: int, ctx: Contexto = Depends(perm(SPED, "consultar")), db: Session = Depends(get_db)):
    lote = _lote(db, id, ctx)
    return {"xml_lote": lote.xml_lote, "retorno": lote.retorno}


# ---- reforma tributária -------------------------------------------------------------------------

class ParametroReformaIn(BaseModel):
    ano: int
    aliquota_cbs: Decimal = Field(ge=0, le=50)
    aliquota_ibs_uf: Decimal = Field(ge=0, le=50)
    aliquota_ibs_mun: Decimal = Field(default=Decimal(0), ge=0, le=50)
    informar_no_xml: bool = True
    cst_padrao: str = Field(default="000", pattern=r"^\d{3}$")
    cclass_trib_padrao: str = Field(default="000001", pattern=r"^\d{6}$")
    imposto_seletivo_ativo: bool = False


class ClassificacaoReformaIn(BaseModel):
    ncm_prefixo: str = Field(pattern=r"^\d{2,8}$")
    cst: str = Field(pattern=r"^\d{3}$")
    cclass_trib: str = Field(pattern=r"^\d{6}$")
    reducao_percentual: Decimal = Field(default=Decimal(0), ge=0, le=100)
    descricao: str = Field(min_length=3, max_length=160)
    vigencia_inicio: date
    vigencia_fim: date | None = None


class SeletivoIn(BaseModel):
    ncm_prefixo: str = Field(pattern=r"^\d{2,8}$")
    descricao: str = Field(min_length=3, max_length=120)
    aliquota: Decimal = Field(gt=0, le=100)
    cclass_trib: str = Field(default="000001", pattern=r"^\d{6}$")
    vigencia_inicio: date
    vigencia_fim: date | None = None


@router.get("/reforma/parametros")
def parametros_reforma(ctx: Contexto = Depends(perm(REFORMA, "consultar")), db: Session = Depends(get_db)):
    cadastrados = [_linha(p) for p in db.scalars(select(ParametroReforma).order_by(ParametroReforma.ano))]
    vigente = reforma.parametro(db, date.today().year)
    return {"cadastrados": cadastrados, "vigente": vars(vigente) | {"aliquota_ibs": vigente.aliquota_ibs}}


@router.put("/reforma/parametros")
def salvar_parametro_reforma(dados: ParametroReformaIn, ctx: Contexto = Depends(perm(REFORMA, "alterar")),
                             db: Session = Depends(get_db)):
    reforma.validar_parametro(dados.model_dump())
    p = db.scalar(select(ParametroReforma).where(ParametroReforma.ano == dados.ano))
    if p is None:
        p = ParametroReforma(**dados.model_dump())
        db.add(p)
    else:
        for k, v in dados.model_dump().items():
            setattr(p, k, v)
    db.commit()
    return _linha(p)


def _vigencia(inicio: date, fim: date | None) -> None:
    if fim is not None and fim < inicio:
        raise RegraNegocio("Fim da vigência anterior ao início")


@router.get("/reforma/classificacoes")
def classificacoes_reforma(ctx: Contexto = Depends(perm(REFORMA, "consultar")), db: Session = Depends(get_db)):
    return [_linha(c) for c in db.scalars(select(ClassificacaoReforma).order_by(ClassificacaoReforma.ncm_prefixo))]


@router.post("/reforma/classificacoes")
def criar_classificacao_reforma(dados: ClassificacaoReformaIn, ctx: Contexto = Depends(perm(REFORMA, "incluir")),
                                db: Session = Depends(get_db)):
    _vigencia(dados.vigencia_inicio, dados.vigencia_fim)
    if dados.cst in ("400", "410") and dados.reducao_percentual != 100:
        raise RegraNegocio("CST de isenção/imunidade exige redução de 100%")
    if dados.cst == "200" and not 0 < dados.reducao_percentual < 100:
        raise RegraNegocio("CST 200 (alíquota reduzida) exige redução entre 0 e 100%")
    if db.scalar(select(ClassificacaoReforma.id).where(ClassificacaoReforma.ncm_prefixo == dados.ncm_prefixo,
                                                       ClassificacaoReforma.vigencia_inicio == dados.vigencia_inicio)):
        raise RegraNegocio("Já há classificação para esse NCM com o mesmo início de vigência")
    c = ClassificacaoReforma(**dados.model_dump())
    db.add(c)
    db.commit()
    return _linha(c)


@router.delete("/reforma/classificacoes/{id}")
def excluir_classificacao_reforma(id: int, ctx: Contexto = Depends(perm(REFORMA, "excluir")),
                                  db: Session = Depends(get_db)):
    c = db.get(ClassificacaoReforma, id)
    if c is None:
        raise HTTPException(404, "Classificação não encontrada")
    db.delete(c)
    db.commit()
    return {"ok": True}


@router.get("/reforma/seletivo")
def seletivo_lista(ctx: Contexto = Depends(perm(REFORMA, "consultar")), db: Session = Depends(get_db)):
    return [_linha(s) for s in db.scalars(select(ImpostoSeletivo).order_by(ImpostoSeletivo.ncm_prefixo))]


@router.post("/reforma/seletivo")
def criar_seletivo(dados: SeletivoIn, ctx: Contexto = Depends(perm(REFORMA, "incluir")), db: Session = Depends(get_db)):
    _vigencia(dados.vigencia_inicio, dados.vigencia_fim)
    s = ImpostoSeletivo(**dados.model_dump())
    db.add(s)
    db.commit()
    return _linha(s)


@router.delete("/reforma/seletivo/{id}")
def excluir_seletivo(id: int, ctx: Contexto = Depends(perm(REFORMA, "excluir")), db: Session = Depends(get_db)):
    s = db.get(ImpostoSeletivo, id)
    if s is None:
        raise HTTPException(404, "Registro não encontrado")
    db.delete(s)
    db.commit()
    return {"ok": True}


@router.get("/reforma/apuracao")
def apuracao_reforma(ano: int, mes: int = Query(ge=1, le=12), ctx: Contexto = Depends(perm(REFORMA, "consultar")),
                     db: Session = Depends(get_db)):
    """CBS, IBS (UF e município) e IS do mês: débitos das saídas, créditos das entradas, saldo informativo."""
    from app.common import ZERO, q, ultimo_dia_mes
    from app.modules.fiscal import service
    filial = ctx.exigir_filial()
    inicio, fim = date(ano, mes, 1), ultimo_dia_mes(ano, mes)
    p = reforma.parametro(db, ano)
    lados = {}
    for op in ("SAIDA", "ENTRADA"):
        t = {"base": ZERO, "cbs": ZERO, "ibs_uf": ZERO, "ibs_mun": ZERO, "is": ZERO, "documentos": 0}
        for mov in service._documentos(db, filial.id, op, inicio, fim):
            t["documentos"] += 1
            for it in mov.itens:
                d = reforma.item(db, it, mov.data_emissao, p)
                t["base"] += d["base"]
                t["cbs"] += d["v_cbs"]
                t["ibs_uf"] += d["v_ibs_uf"]
                t["ibs_mun"] += d["v_ibs_mun"]
                if d["seletivo"] and op == "SAIDA":
                    t["is"] += d["seletivo"]["valor"]
        lados[op.lower()] = {k: (q(v) if not isinstance(v, int) else v) for k, v in t.items()}
    saldo = {k: q(lados["saida"][k] - lados["entrada"][k]) for k in ("cbs", "ibs_uf", "ibs_mun")}
    return {"ano": ano, "mes": mes, "parametro": vars(p), "debitos": lados["saida"], "creditos": lados["entrada"],
            "saldo": saldo, "imposto_seletivo": lados["saida"]["is"],
            "aviso": "2026 é o ano-teste: valores informativos, sem recolhimento" if ano == 2026 else None}


# ---- créditos, benefícios, conciliações e malha -------------------------------------------------

@router.get("/creditos")
def creditos_por_origem(ano: int, mes: int = Query(ge=1, le=12), ctx: Contexto = Depends(perm(CONC, "consultar")),
                        db: Session = Depends(get_db)):
    filial = ctx.exigir_filial()
    return {**creditos.por_origem(db, filial, ano, mes), "base_pis_cofins": creditos.base_pis_cofins(db, filial, ano, mes)}


@router.get("/beneficios")
def beneficios(inicio: date, fim: date, ctx: Contexto = Depends(perm(CONC, "consultar")), db: Session = Depends(get_db)):
    if fim < inicio:
        raise RegraNegocio("Data final anterior à inicial")
    return creditos.beneficios_fruidos(db, ctx.exigir_filial(), inicio, fim)


@router.get("/conciliacao/contabil")
def conc_contabil(inicio: date, fim: date, ctx: Contexto = Depends(perm(CONC, "consultar")),
                  db: Session = Depends(get_db)):
    return conciliacao.conciliar_contabil(db, ctx.exigir_filial(), inicio, fim)


@router.get("/conciliacao/financeiro")
def conc_financeiro(inicio: date, fim: date, ctx: Contexto = Depends(perm(CONC, "consultar")),
                    db: Session = Depends(get_db)):
    return conciliacao.conciliar_financeiro(db, ctx.exigir_filial(), inicio, fim)


@router.get("/conciliacao/livros")
def conc_livros(ano: int, mes: int = Query(ge=1, le=12), ctx: Contexto = Depends(perm(CONC, "consultar")),
                db: Session = Depends(get_db)):
    return conciliacao.reconciliar_livros(db, ctx.exigir_filial(), ano, mes)


@router.get("/conciliacao/estado")
def estado_integrado(inicio: date, fim: date, ctx: Contexto = Depends(perm(CONC, "consultar")),
                     db: Session = Depends(get_db)):
    return conciliacao.estado_integrado(db, ctx.exigir_filial(), inicio, fim)


@router.get("/malha")
def malha(inicio: date, fim: date, ctx: Contexto = Depends(perm(CONC, "consultar")), db: Session = Depends(get_db)):
    return conciliacao.malha(db, ctx.exigir_filial(), inicio, fim)


# ---- regras de entrada e fila de XML ------------------------------------------------------------

class RegraEntradaIn(BaseModel):
    descricao: str = Field(min_length=3, max_length=120)
    parceiro_id: int | None = None
    cfop_origem: str | None = Field(default=None, pattern=r"^[567]\d{3}$")
    tipo_movimento_id: int
    natureza_id: int | None = None
    condicao_id: int | None = None
    natureza_base_credito: str | None = Field(default=None, pattern=r"^\d{2}$")
    escriturar_automatico: bool = False
    prioridade: int = 0
    ativo: bool = True


def _validar_regra(db: Session, dados: RegraEntradaIn) -> None:
    from app.modules.movimentos.models import TipoMovimento
    tipo = db.get(TipoMovimento, dados.tipo_movimento_id)
    if tipo is None or tipo.efeito_fiscal != "ENTRADA" or not tipo.documento_terceiro:
        raise RegraNegocio("O tipo de movimento deve ser de entrada de nota de terceiro")
    if dados.natureza_base_credito and dados.natureza_base_credito not in creditos.NATUREZAS:
        raise RegraNegocio("Natureza da base de crédito inválida (tabela 4.3.7)")


@router.get("/regras-entrada")
def regras_entrada(ctx: Contexto = Depends(perm(ENTRADAS, "consultar")), db: Session = Depends(get_db)):
    return [_linha(r) for r in db.scalars(select(RegraEntrada).order_by(RegraEntrada.prioridade.desc(), RegraEntrada.id))]


@router.post("/regras-entrada")
def criar_regra_entrada(dados: RegraEntradaIn, ctx: Contexto = Depends(perm(ENTRADAS, "incluir")),
                        db: Session = Depends(get_db)):
    _validar_regra(db, dados)
    r = RegraEntrada(**dados.model_dump())
    db.add(r)
    db.commit()
    return _linha(r)


@router.put("/regras-entrada/{id}")
def alterar_regra_entrada(id: int, dados: RegraEntradaIn, ctx: Contexto = Depends(perm(ENTRADAS, "alterar")),
                          db: Session = Depends(get_db)):
    r = db.get(RegraEntrada, id)
    if r is None:
        raise HTTPException(404, "Regra não encontrada")
    _validar_regra(db, dados)
    for k, v in dados.model_dump().items():
        setattr(r, k, v)
    db.commit()
    return _linha(r)


@router.delete("/regras-entrada/{id}")
def excluir_regra_entrada(id: int, ctx: Contexto = Depends(perm(ENTRADAS, "excluir")), db: Session = Depends(get_db)):
    r = db.get(RegraEntrada, id)
    if r is None:
        raise HTTPException(404, "Regra não encontrada")
    if db.scalar(select(func.count()).select_from(EntradaXml).where(EntradaXml.regra_id == id)):
        r.ativo = False  # já usada: só desativa
    else:
        db.delete(r)
    db.commit()
    return {"ok": True}


def _entrada(db: Session, id: int, ctx: Contexto) -> EntradaXml:
    e = db.get(EntradaXml, id)
    if e is None or e.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Entrada não encontrada")
    return e


@router.get("/entradas-xml")
def fila_entradas(estado: str | None = None, ctx: Contexto = Depends(perm(ENTRADAS, "consultar")),
                  db: Session = Depends(get_db)):
    filial = ctx.exigir_filial()
    stmt = select(EntradaXml).where(EntradaXml.filial_id == filial.id).order_by(EntradaXml.id.desc())
    if estado:
        stmt = stmt.where(EntradaXml.estado == estado.upper())
    resumo = dict(db.execute(select(EntradaXml.estado, func.count()).where(EntradaXml.filial_id == filial.id)
                             .group_by(EntradaXml.estado)).all())
    return {"resumo": resumo, "entradas": [entradas_xml.saida(e) for e in db.scalars(stmt.limit(300))]}


@router.post("/entradas-xml")
async def receber_entrada(arquivo: UploadFile = File(...), ctx: Contexto = Depends(perm(ENTRADAS, "incluir")),
                          db: Session = Depends(get_db)):
    filial = ctx.exigir_filial()
    conteudo = await arquivo.read()
    if (arquivo.filename or "").lower().endswith(".zip"):
        if len(conteudo) > 50 * 1024 * 1024:
            raise HTTPException(413, "ZIP maior que 50 MB")
        resultado = entradas_xml.receber_zip(db, filial, conteudo)
        db.commit()
        return resultado
    e = entradas_xml.receber(db, filial, conteudo, "UPLOAD")
    db.commit()
    return {"recebidas": [entradas_xml.saida(e)], "ignoradas": []}


@router.post("/entradas-xml/dfe")
def importar_dfe(ctx: Contexto = Depends(perm(ENTRADAS, "incluir")), db: Session = Depends(get_db)):
    resultado = entradas_xml.importar_dfe(db, ctx.exigir_filial())
    db.commit()
    return resultado


class ClassificarIn(BaseModel):
    tipo_movimento_id: int | None = None
    condicao_id: int | None = None
    natureza_id: int | None = None


@router.post("/entradas-xml/{id}/classificar")
def classificar_entrada(id: int, dados: ClassificarIn, ctx: Contexto = Depends(perm(ENTRADAS, "alterar")),
                        db: Session = Depends(get_db)):
    e = entradas_xml.classificar(db, ctx.exigir_filial(), _entrada(db, id, ctx), dados.tipo_movimento_id,
                                 dados.condicao_id, dados.natureza_id)
    db.commit()
    return entradas_xml.saida(e)


class AmarrarIn(BaseModel):
    codigo_fornecedor: str = Field(min_length=1, max_length=60)
    produto_id: int
    fator_conversao: float = Field(default=1, gt=0)


@router.post("/entradas-xml/{id}/amarrar")
def amarrar_produto(id: int, dados: AmarrarIn, ctx: Contexto = Depends(perm(ENTRADAS, "alterar")),
                    db: Session = Depends(get_db)):
    e = entradas_xml.amarrar(db, ctx.exigir_filial(), _entrada(db, id, ctx), dados.codigo_fornecedor,
                             dados.produto_id, dados.fator_conversao)
    db.commit()
    return entradas_xml.saida(e)


@router.post("/entradas-xml/{id}/escriturar")
def escriturar_entrada(id: int, ctx: Contexto = Depends(perm(ENTRADAS, "escriturar")), db: Session = Depends(get_db)):
    e = _entrada(db, id, ctx)
    mov = entradas_xml.escriturar(db, ctx.exigir_filial(), e)
    db.commit()
    return {**entradas_xml.saida(e), "movimento_numero": mov.numero}


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=300)


@router.post("/entradas-xml/{id}/rejeitar")
def rejeitar_entrada(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(ENTRADAS, "alterar")),
                     db: Session = Depends(get_db)):
    e = entradas_xml.rejeitar(_entrada(db, id, ctx), dados.motivo)
    db.commit()
    return entradas_xml.saida(e)


@router.post("/entradas-xml/{id}/reabrir")
def reabrir_entrada(id: int, ctx: Contexto = Depends(perm(ENTRADAS, "alterar")), db: Session = Depends(get_db)):
    e = entradas_xml.reabrir(db, ctx.exigir_filial(), _entrada(db, id, ctx))
    db.commit()
    return entradas_xml.saida(e)


@router.get("/entradas-xml/{id}/xml")
def xml_entrada(id: int, ctx: Contexto = Depends(perm(ENTRADAS, "consultar")), db: Session = Depends(get_db)):
    return {"xml": _entrada(db, id, ctx).xml}


# ---- calendário de obrigações acessórias --------------------------------------------------------

OBRIG = "FIS_OBRIGACOES"


class ObrigacaoIn(BaseModel):
    codigo: str = Field(min_length=2, max_length=20)
    descricao: str = Field(min_length=3, max_length=120)
    esfera: str = "FEDERAL"
    periodicidade: str = "MENSAL"
    dia_vencimento: int = Field(ge=1, le=31)
    meses_apos: int = Field(default=1, ge=0, le=12)
    mes_vencimento: int | None = Field(default=None, ge=1, le=12)
    responsavel_id: int | None = None
    ativo: bool = True


def _obrigacao(db: Session, id: int, ctx: Contexto):
    from app.modules.fiscal.apuracao_models import ObrigacaoAcessoria
    o = db.get(ObrigacaoAcessoria, id)
    if o is None or o.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Obrigação não encontrada")
    return o


@router.get("/obrigacoes-acessorias")
def listar_obrigacoes(ctx: Contexto = Depends(perm(OBRIG, "consultar")), db: Session = Depends(get_db)):
    from app.modules.fiscal.apuracao_models import ObrigacaoAcessoria
    return [_linha(o) for o in db.scalars(select(ObrigacaoAcessoria).where(
        ObrigacaoAcessoria.filial_id == ctx.exigir_filial().id).order_by(ObrigacaoAcessoria.codigo))]


@router.post("/obrigacoes-acessorias", status_code=201)
def criar_obrigacao(dados: ObrigacaoIn, ctx: Contexto = Depends(perm(OBRIG, "incluir")), db: Session = Depends(get_db)):
    from app.modules.fiscal import obrigacoes
    from app.modules.fiscal.apuracao_models import ObrigacaoAcessoria
    valores = {**dados.model_dump(), "codigo": dados.codigo.upper(), "esfera": dados.esfera.upper(),
               "periodicidade": dados.periodicidade.upper()}
    obrigacoes.validar(valores)
    filial = ctx.exigir_filial()
    if db.scalar(select(ObrigacaoAcessoria.id).where(ObrigacaoAcessoria.filial_id == filial.id,
                                                     ObrigacaoAcessoria.codigo == valores["codigo"])):
        raise RegraNegocio("Obrigação já cadastrada na filial")
    o = ObrigacaoAcessoria(filial_id=filial.id, **valores)
    db.add(o)
    db.commit()
    return _linha(o)


@router.put("/obrigacoes-acessorias/{id}")
def alterar_obrigacao(id: int, dados: ObrigacaoIn, ctx: Contexto = Depends(perm(OBRIG, "alterar")),
                      db: Session = Depends(get_db)):
    from app.modules.fiscal import obrigacoes
    o = _obrigacao(db, id, ctx)
    valores = {**dados.model_dump(), "codigo": o.codigo, "esfera": dados.esfera.upper(),
               "periodicidade": dados.periodicidade.upper()}
    obrigacoes.validar(valores)
    for k, v in valores.items():
        setattr(o, k, v)
    db.commit()
    return _linha(o)


@router.get("/obrigacoes-acessorias/calendario")
def calendario_obrigacoes(inicio: date, fim: date, ctx: Contexto = Depends(perm(OBRIG, "consultar")),
                          db: Session = Depends(get_db)):
    from app.modules.fiscal import obrigacoes
    return obrigacoes.calendario(db, ctx.exigir_filial().id, inicio, fim)


class EntregaIn(BaseModel):
    competencia: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    entregue_em: date
    recibo: str | None = Field(default=None, max_length=80)
    observacao: str | None = Field(default=None, max_length=300)


@router.post("/obrigacoes-acessorias/{id}/entregas")
def registrar_entrega(id: int, dados: EntregaIn, ctx: Contexto = Depends(perm(OBRIG, "alterar")),
                      db: Session = Depends(get_db)):
    from app.modules.fiscal import obrigacoes
    e = obrigacoes.registrar_entrega(db, _obrigacao(db, id, ctx), dados.competencia, dados.entregue_em, dados.recibo,
                                     dados.observacao, db.info.get("usuario_id"))
    db.commit()
    return _linha(e)


# claude-2 — V10 AUT-056: ordem de compra sugerida para o XML recebido (associação sugerida, não escrituração)
@router.get("/entradas-xml/{id}/sugestao-oc")
def sugestao_oc(id: int, ctx: Contexto = Depends(perm(ENTRADAS, "consultar")), db: Session = Depends(get_db)):
    from app.modules.fiscal import dfe_rotina
    return dfe_rotina.sugerir_oc(db, _entrada(db, id, ctx))
