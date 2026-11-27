"""Reposição automática diária com teto de valor e rastreio inverso (V10 pacote A — AUT-016).

- Configuração por filial (`est_reposicao_auto_v10`): ligada/desligada, teto de valor por requisição gerada sozinha
  e o usuário que consta como solicitante (padrão: primeiro administrador).
- Rotina `v10a_reposicao_diaria`: uma vez por dia calcula a reposição das filiais ligadas; as sugestões que, somadas,
  cabem no teto viram uma requisição de compra RASCUNHO (nunca emite OC nem aprova); o que passa do teto fica
  PENDENTE com o motivo, para o almoxarife decidir na tela de sugestões.
- `requisicoes.origem` guarda a origem ("SUGESTAO:12,13" ou "MRP:7") para o rastreio inverso, também quando a
  requisição é gerada à mão pela tela de reposição.
"""
from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, Numeric, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.database import Base, Timestamped, get_db
from app.modules.core.models import Filial, Usuario
from app.modules.estoque import controle
from app.modules.estoque import service as estoque
from app.modules.estoque.models_wms import SugestaoReposicao
from app.modules.seguranca.service import Contexto, perm
from app.modules.workflow.models import ExecucaoRotina

ROTINA = "v10a_reposicao_diaria"
RECURSO = "EST_REPOSICAO"


class ReposicaoAuto(Timestamped, Base):
    __tablename__ = "est_reposicao_auto_v10"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), unique=True)
    ativo: Mapped[bool] = mapped_column(default=False)
    teto_valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


def _valor(db: Session, s: SugestaoReposicao) -> Decimal:
    from app.modules.cadastros.models import Produto
    p = db.get(Produto, s.produto_id)
    custo = estoque.custo_medio(db, s.produto_id, s.local_id) or (p.custo if p else 0) or Decimal(0)
    return Decimal(str(custo)) * s.qtd_sugerida


def reposicao_diaria(db: Session, agora: datetime | None = None, forcar: bool = False) -> dict:
    """Calcula e gera requisições dentro do teto. Idempotente por dia (ExecucaoRotina de hoje com sucesso)."""
    agora = agora or datetime.now()
    if not forcar:
        feita = db.scalar(select(ExecucaoRotina.id).where(
            ExecucaoRotina.rotina == ROTINA, ExecucaoRotina.sucesso.is_(True),
            ExecucaoRotina.inicio >= datetime.combine(agora.date(), datetime.min.time())))
        if feita:
            return {"requisicoes": 0, "acima_do_teto": 0, "ja_rodou": True}
    from app.modules.estoque.schemas_wms import GerarRequisicaoIn
    gerou = acima = 0
    for cfg in db.scalars(select(ReposicaoAuto).where(ReposicaoAuto.ativo.is_(True))):
        filial = db.get(Filial, cfg.filial_id)
        uid = cfg.usuario_id or db.scalar(select(Usuario.id).where(Usuario.admin.is_(True), Usuario.ativo.is_(True))
                                          .order_by(Usuario.id))
        if filial is None or uid is None:
            continue
        from app.modules.modulos_empresa import service as modulos  # claude-2 — reposição só com estoque e compras ligados
        if not modulos.ponte_ativa(db, filial.id, "ESTOQUE", "COMPRAS"):  # claude-2
            continue  # claude-2
        sugestoes = controle.calcular_reposicao(db, filial, uid)
        cabem, soma = [], Decimal(0)
        for s in sorted(sugestoes, key=lambda x: _valor(db, x)):
            v = _valor(db, s)
            if soma + v <= cfg.teto_valor:
                cabem.append(s)
                soma += v
            else:
                s.motivo = f"Acima do teto automático de {cfg.teto_valor} (valor {v:.2f}) — decidir manualmente"[:255]
                acima += 1
        if cabem:
            controle.gerar_requisicao_compra(db, filial, GerarRequisicaoIn(
                sugestoes=[s.id for s in cabem], titulo="Reposição automática diária",
                data_necessidade=None), uid)
            gerou += 1
    db.flush()
    return {"requisicoes": gerou, "acima_do_teto": acima, "ja_rodou": False}


router = APIRouter(prefix="/estoque/reposicao", tags=["Estoque — reposição automática (V10)"])


class AutoIn(BaseModel):
    ativo: bool
    teto_valor: Decimal = Field(ge=0, le=100_000_000)


def _cfg_out(c: ReposicaoAuto | None) -> dict:
    return {"ativo": bool(c and c.ativo), "teto_valor": c.teto_valor if c else Decimal(0)}


@router.get("/automatica")
def obter_auto(ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    return _cfg_out(db.scalar(select(ReposicaoAuto).where(ReposicaoAuto.filial_id == ctx.exigir_filial().id)))


@router.put("/automatica")
def salvar_auto(dados: AutoIn, ctx: Contexto = Depends(perm(RECURSO, "calcular")), db: Session = Depends(get_db)):
    from app.common import RegraNegocio
    if dados.ativo and dados.teto_valor <= 0:
        raise RegraNegocio("Informe o teto de valor (maior que zero) para ligar a reposição automática")
    f = ctx.exigir_filial()
    c = db.scalar(select(ReposicaoAuto).where(ReposicaoAuto.filial_id == f.id))
    if c is None:
        c = ReposicaoAuto(filial_id=f.id)
        db.add(c)
    c.ativo, c.teto_valor = dados.ativo, dados.teto_valor
    db.commit()
    return _cfg_out(c)
