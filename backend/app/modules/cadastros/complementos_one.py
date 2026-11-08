"""Complementos de campos das telas IJP One já existentes (IJP_One_Novas_Telas_Campos):

- COR-001 perfil da filial: moeda funcional (padrão BRL), fuso horário, status de operação
  (RASCUNHO/ATIVO/BLOQUEADO/INATIVO), conta bancária padrão (não dá permissão de pagamento), regime tributário
  **versionado por vigência** (sem herdar cegamente) e marcas operadas com vigência;
- MDM-002 complemento do produto: categoria de atendimento, unidade de venda, dimensões com unidade explícita,
  acabamento (obrigatório em produto configurável), rastreio de lote/tonalidade, cubagem e anexos;
- FIN-001 bloqueio de pagamento do título: com motivo, impede baixa e ordem bancária até a liberação (por outra
  pessoa); o histórico fica.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, get_db
from app.modules.seguranca.service import Contexto, perm

FUSOS = ("America/Manaus", "America/Sao_Paulo", "America/Belem", "America/Porto_Velho", "America/Boa_Vista", "America/Rio_Branco",
         "America/Cuiaba", "America/Fortaleza", "America/Recife", "America/Noronha")


class PerfilFilial(Base):
    __tablename__ = "corp_filial_perfil"

    id: Mapped[int] = mapped_column(primary_key=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), unique=True)
    moeda_funcional: Mapped[str] = mapped_column(String(3), default="BRL")
    fuso_horario: Mapped[str] = mapped_column(String(40), default="America/Manaus")
    status_operacao: Mapped[str] = mapped_column(String(9), default="ATIVO")
    conta_bancaria_padrao_id: Mapped[int | None] = mapped_column(ForeignKey("contas_bancarias.id"))
    atualizado_em: Mapped[datetime] = mapped_column(DateTime)


class RegimeFilial(Base):
    __tablename__ = "corp_filial_regimes"

    id: Mapped[int] = mapped_column(primary_key=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    crt: Mapped[int] = mapped_column(Integer)
    regime_pis_cofins: Mapped[str] = mapped_column(String(15))
    vigente_desde: Mapped[date] = mapped_column(Date)
    vigente_ate: Mapped[date | None] = mapped_column(Date)
    registrado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))


class MarcaFilial(Base):
    __tablename__ = "corp_filial_marcas"
    __table_args__ = (UniqueConstraint("filial_id", "marca_id", "vigente_desde", name="uq_filial_marca_vigencia"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    marca_id: Mapped[int] = mapped_column(ForeignKey("cml_marcas.id"))
    vigente_desde: Mapped[date] = mapped_column(Date)
    vigente_ate: Mapped[date | None] = mapped_column(Date)


class ComplementoProduto(Base):
    __tablename__ = "cad_produto_complemento"

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), unique=True)
    categoria_atendimento: Mapped[str] = mapped_column(String(11), default="ESTOQUE")  # ESTOQUE|ENCOMENDA|FABRICACAO|SERVICO|MOSTRUARIO
    unidade_venda: Mapped[str | None] = mapped_column(String(6))
    dimensoes: Mapped[dict] = mapped_column(JSON, default=dict)  # {largura, altura, profundidade, unidade}
    volume_m3: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    acabamento: Mapped[str | None] = mapped_column(String(60))
    configuravel: Mapped[bool] = mapped_column(Boolean, default=False)
    rastreia_lote_tonalidade: Mapped[bool] = mapped_column(Boolean, default=False)
    anexos: Mapped[list] = mapped_column(JSON, default=list)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime)


class BloqueioTitulo(Base):
    __tablename__ = "fin_titulo_bloqueios"

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)
    motivo: Mapped[str] = mapped_column(Text)
    bloqueado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    bloqueado_em: Mapped[datetime] = mapped_column(DateTime)
    liberado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    liberado_em: Mapped[datetime | None] = mapped_column(DateTime)
    justificativa_liberacao: Mapped[str | None] = mapped_column(Text)


def bloqueio_ativo(db: Session, titulo_id: int) -> BloqueioTitulo | None:
    return db.scalar(select(BloqueioTitulo).where(BloqueioTitulo.titulo_id == titulo_id, BloqueioTitulo.liberado_em.is_(None)))


def regime_vigente(db: Session, filial_id: int, data: date | None = None) -> RegimeFilial | None:
    data = data or date.today()
    return db.scalar(select(RegimeFilial).where(RegimeFilial.filial_id == filial_id, RegimeFilial.vigente_desde <= data,
                                                (RegimeFilial.vigente_ate.is_(None)) | (RegimeFilial.vigente_ate >= data))
                     .order_by(RegimeFilial.vigente_desde.desc()))


router = APIRouter(tags=["Complementos IJP One (COR-001, MDM-002, FIN-001)"])


class PerfilIn(BaseModel):
    moeda_funcional: str = Field(default="BRL", min_length=3, max_length=3)
    fuso_horario: str = "America/Manaus"
    status_operacao: str = "ATIVO"
    conta_bancaria_padrao_id: int | None = None


class RegimeIn(BaseModel):
    crt: int = Field(ge=1, le=3)
    regime_pis_cofins: str
    vigente_desde: date


class MarcaIn(BaseModel):
    marca_id: int
    vigente_desde: date
    vigente_ate: date | None = None


def _filial(db, ctx, id):
    from app.modules.core.models import Filial
    f = db.get(Filial, id)
    if f is None or f.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Filial não encontrada")
    return f


@router.get("/corporativo/filiais/{id}/perfil")
def ver_perfil(id: int, ctx: Contexto = Depends(perm("CORP_UNIDADES", "consultar")), db: Session = Depends(get_db)):
    f = _filial(db, ctx, id)
    p = db.scalar(select(PerfilFilial).where(PerfilFilial.filial_id == f.id))
    regs = list(db.scalars(select(RegimeFilial).where(RegimeFilial.filial_id == f.id).order_by(RegimeFilial.vigente_desde.desc())))
    marcas = list(db.scalars(select(MarcaFilial).where(MarcaFilial.filial_id == f.id).order_by(MarcaFilial.vigente_desde.desc())))
    return {"filial_id": f.id, "perfil": {"moeda_funcional": p.moeda_funcional, "fuso_horario": p.fuso_horario, "status_operacao": p.status_operacao,
                                          "conta_bancaria_padrao_id": p.conta_bancaria_padrao_id} if p else None,
            "regimes": [{"crt": r.crt, "regime_pis_cofins": r.regime_pis_cofins, "vigente_desde": r.vigente_desde, "vigente_ate": r.vigente_ate} for r in regs],
            "marcas": [{"marca_id": m.marca_id, "vigente_desde": m.vigente_desde, "vigente_ate": m.vigente_ate} for m in marcas]}


@router.put("/corporativo/filiais/{id}/perfil")
def salvar_perfil(id: int, dados: PerfilIn, ctx: Contexto = Depends(perm("CORP_UNIDADES", "alterar")), db: Session = Depends(get_db)):
    f = _filial(db, ctx, id)
    if dados.fuso_horario not in FUSOS:
        raise RegraNegocio("Fuso horário inválido (use o identificador IANA, ex.: America/Manaus)")
    if dados.status_operacao not in ("RASCUNHO", "ATIVO", "BLOQUEADO", "INATIVO"):
        raise RegraNegocio("Status de operação: RASCUNHO, ATIVO, BLOQUEADO ou INATIVO")
    if dados.moeda_funcional.upper() != "BRL":
        from app.modules.corporativo.models import Moeda
        if not db.scalar(select(Moeda.id).where(Moeda.codigo == dados.moeda_funcional.upper())):
            raise RegraNegocio("Moeda funcional sem cadastro e cotação: cadastre a moeda antes")
    p = db.scalar(select(PerfilFilial).where(PerfilFilial.filial_id == f.id)) or PerfilFilial(filial_id=f.id)
    p.moeda_funcional, p.fuso_horario, p.status_operacao = dados.moeda_funcional.upper(), dados.fuso_horario, dados.status_operacao
    p.conta_bancaria_padrao_id, p.atualizado_em = dados.conta_bancaria_padrao_id, datetime.now()
    f.ativa = dados.status_operacao in ("ATIVO", "BLOQUEADO")
    db.add(p)
    db.commit()
    return ver_perfil(id, ctx, db)


@router.post("/corporativo/filiais/{id}/regimes", status_code=201)
def novo_regime(id: int, dados: RegimeIn, ctx: Contexto = Depends(perm("CORP_UNIDADES", "alterar")), db: Session = Depends(get_db)):
    f = _filial(db, ctx, id)
    if dados.regime_pis_cofins not in ("CUMULATIVO", "NAO_CUMULATIVO"):
        raise RegraNegocio("Regime PIS/COFINS: CUMULATIVO ou NAO_CUMULATIVO")
    atual = db.scalar(select(RegimeFilial).where(RegimeFilial.filial_id == f.id).order_by(RegimeFilial.vigente_desde.desc()))
    if atual and atual.vigente_desde >= dados.vigente_desde:
        raise RegraNegocio("Nova vigência precisa começar depois da vigente (o histórico não é reescrito)")
    if atual:
        atual.vigente_ate = dados.vigente_desde - timedelta(days=1)
    db.add(RegimeFilial(filial_id=f.id, crt=dados.crt, regime_pis_cofins=dados.regime_pis_cofins, vigente_desde=dados.vigente_desde,
                        registrado_por_id=ctx.usuario.id))
    if dados.vigente_desde <= date.today():
        f.crt, f.regime_pis_cofins = dados.crt, dados.regime_pis_cofins  # a filial passa a operar no regime vigente
    db.commit()
    return ver_perfil(id, ctx, db)


@router.post("/corporativo/filiais/{id}/marcas", status_code=201)
def vincular_marca(id: int, dados: MarcaIn, ctx: Contexto = Depends(perm("CORP_UNIDADES", "alterar")), db: Session = Depends(get_db)):
    f = _filial(db, ctx, id)
    if dados.vigente_ate and dados.vigente_ate < dados.vigente_desde:
        raise RegraNegocio("Fim da vigência anterior ao início")
    for m in db.scalars(select(MarcaFilial).where(MarcaFilial.filial_id == f.id, MarcaFilial.marca_id == dados.marca_id)):
        if m.vigente_desde <= (dados.vigente_ate or date.max) and dados.vigente_desde <= (m.vigente_ate or date.max):
            raise RegraNegocio("Já há vínculo dessa marca com a filial no período")
    db.add(MarcaFilial(filial_id=f.id, marca_id=dados.marca_id, vigente_desde=dados.vigente_desde, vigente_ate=dados.vigente_ate))
    db.commit()
    return ver_perfil(id, ctx, db)


# ---- produto ------------------------------------------------------------------------------------------------

class ComplementoIn(BaseModel):
    categoria_atendimento: str = "ESTOQUE"
    unidade_venda: str | None = Field(default=None, max_length=6)
    dimensoes: dict = {}
    volume_m3: Decimal | None = Field(default=None, ge=0)
    acabamento: str | None = Field(default=None, max_length=60)
    configuravel: bool = False
    rastreia_lote_tonalidade: bool = False
    anexos: list[dict] = []


@router.get("/cadastros/produtos/{id}/complemento")
def ver_complemento(id: int, ctx: Contexto = Depends(perm("CAD_PRODUTOS", "consultar")), db: Session = Depends(get_db)):
    c = db.scalar(select(ComplementoProduto).where(ComplementoProduto.produto_id == id))
    if c is None:
        return None
    return {k: getattr(c, k) for k in ("categoria_atendimento", "unidade_venda", "dimensoes", "volume_m3", "acabamento", "configuravel",
                                       "rastreia_lote_tonalidade", "anexos", "atualizado_em")}


@router.put("/cadastros/produtos/{id}/complemento")
def salvar_complemento(id: int, dados: ComplementoIn, ctx: Contexto = Depends(perm("CAD_PRODUTOS", "alterar")), db: Session = Depends(get_db)):
    from app.modules.cadastros.mestres import fator_conversao
    from app.modules.cadastros.models import Produto
    p = db.get(Produto, id)
    if p is None or p.coligada_id not in (None, ctx.coligada.id):
        raise HTTPException(404, "Produto não encontrado")
    if dados.categoria_atendimento not in ("ESTOQUE", "ENCOMENDA", "FABRICACAO", "SERVICO", "MOSTRUARIO"):
        raise RegraNegocio("Categoria de atendimento inválida")
    if dados.configuravel and not (dados.acabamento or "").strip():
        raise RegraNegocio("Produto configurável exige o acabamento")
    if dados.dimensoes and dados.dimensoes.get("unidade") not in ("mm", "cm", "m"):
        raise RegraNegocio("Dimensões com unidade explícita: mm, cm ou m")
    if any(v is not None and Decimal(str(v)) <= 0 for k, v in dados.dimensoes.items() if k != "unidade"):
        raise RegraNegocio("Dimensões precisam ser positivas")
    if dados.unidade_venda and dados.unidade_venda.upper() != (p.unidade or "UN").upper():
        fator_conversao(db, dados.unidade_venda, p.unidade or "UN", p.id)  # conversão exata obrigatória
    if p.controla_estoque and not p.unidade:
        raise RegraNegocio("Produto estocável exige unidade logística")
    c = db.scalar(select(ComplementoProduto).where(ComplementoProduto.produto_id == p.id)) or ComplementoProduto(produto_id=p.id)
    for k, v in dados.model_dump().items():
        setattr(c, k, v.upper() if k == "unidade_venda" and v else v)
    c.atualizado_em = datetime.now()
    db.add(c)
    db.commit()
    return ver_complemento(id, ctx, db)


# ---- bloqueio de pagamento do título ------------------------------------------------------------------------

class BloqueioIn(BaseModel):
    motivo: str = Field(min_length=10)


class LiberacaoIn(BaseModel):
    justificativa: str = Field(min_length=10)


def _titulo(db, ctx, id):
    from app.modules.financeiro.models import Titulo
    t = db.get(Titulo, id)
    if t is None or t.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Título não encontrado")
    return t


@router.get("/financeiro/titulos/{id}/bloqueios")
def bloqueios(id: int, ctx: Contexto = Depends(perm("FIN_TITULOS", "consultar")), db: Session = Depends(get_db)):
    _titulo(db, ctx, id)
    return [{"id": b.id, "motivo": b.motivo, "bloqueado_em": b.bloqueado_em, "liberado_em": b.liberado_em,
             "justificativa_liberacao": b.justificativa_liberacao}
            for b in db.scalars(select(BloqueioTitulo).where(BloqueioTitulo.titulo_id == id).order_by(BloqueioTitulo.id.desc()))]


@router.post("/financeiro/titulos/{id}/bloquear-pagamento", status_code=201)
def bloquear(id: int, dados: BloqueioIn, ctx: Contexto = Depends(perm("FIN_TITULOS", "alterar")), db: Session = Depends(get_db)):
    t = _titulo(db, ctx, id)
    if t.tipo != "PAGAR":
        raise RegraNegocio("Bloqueio de pagamento só em título a pagar")
    if bloqueio_ativo(db, t.id):
        raise RegraNegocio("Título já está com pagamento bloqueado")
    db.add(BloqueioTitulo(titulo_id=t.id, motivo=dados.motivo.strip(), bloqueado_por_id=ctx.usuario.id, bloqueado_em=datetime.now()))
    db.commit()
    return bloqueios(id, ctx, db)


@router.post("/financeiro/titulos/{id}/liberar-pagamento")
def liberar(id: int, dados: LiberacaoIn, ctx: Contexto = Depends(perm("FIN_TITULOS", "alterar")), db: Session = Depends(get_db)):
    t = _titulo(db, ctx, id)
    b = bloqueio_ativo(db, t.id)
    if b is None:
        raise RegraNegocio("Título sem bloqueio ativo")
    if b.bloqueado_por_id == ctx.usuario.id:
        raise HTTPException(403, "Quem bloqueou não libera o pagamento")
    b.liberado_por_id, b.liberado_em, b.justificativa_liberacao = ctx.usuario.id, datetime.now(), dados.justificativa.strip()
    db.commit()
    return bloqueios(id, ctx, db)
