"""claude-2 — Módulos em uso por empresa (filial).

O administrador define, em cada filial, se ela usa o ESTOQUE, o FINANCEIRO e a CONTABILIDADE. Os outros módulos
continuam funcionando e só deixam de gerar efeitos no módulo desligado:

- FINANCEIRO desligado: nota, compra, serviço, contrato... não geram contas a pagar/receber; a nota de venda não pede
  condição de pagamento nem analisa crédito.
- ESTOQUE desligado: nada entra nem sai do saldo (e nada trava por falta de saldo); a nota não exige local de estoque.
- CONTABILIDADE desligada: os outros módulos não geram lançamentos automáticos (nem exigem parâmetros contábeis).
  O que é da própria contabilidade (manual, apuração, rateio, lotes, competência, importação de saldos) e o estorno de
  um lançamento que já existe continuam valendo.

Sem registro, o módulo vale como LIGADO (nada muda para quem já usa). Ligar depois começa naquela data: o que foi feito
com o módulo desligado não é refeito; o saldo inicial de estoque e os títulos em aberto entram pelas telas de sempre
(ajuste de inventário, contas a pagar/receber, central de importações). O cancelamento desfaz só o que foi gravado.
"""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, String, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.seguranca.service import Contexto, get_ctx, perm

MODULOS = {
    "ESTOQUE": ("Estoque", "Saldo, entradas e saídas, inventário. Desligado: as notas e os outros módulos não mexem no "
                           "saldo e nada trava por falta de estoque."),
    "FINANCEIRO": ("Financeiro", "Contas a pagar e a receber. Desligado: notas, compras, serviços e contratos não geram "
                                 "títulos; a nota de venda não pede condição de pagamento."),
    "CONTABIL": ("Contabilidade", "Lançamentos contábeis. Desligada: os outros módulos não geram lançamentos automáticos "
                                  "nem exigem parâmetros contábeis."),
}
# o que a própria contabilidade faz vale mesmo com ela desligada na filial (é uma ação explícita de quem a usa)
ORIGENS_DA_CONTABILIDADE = {"MANUAL", "APURACAO", "RATEIO", "LOTE", "COMPETENCIA", "IMPORTACAO", "CONTRATO_RECEITA"}
_CACHE = "modulos_empresa"


class ModuloFilial(Timestamped, Base):
    __tablename__ = "cfg_modulos_filial"
    __table_args__ = (UniqueConstraint("filial_id", "modulo"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    modulo: Mapped[str] = mapped_column(String(12))  # ESTOQUE | FINANCEIRO | CONTABIL
    ativo: Mapped[bool] = mapped_column(default=True)
    desde: Mapped[date | None]  # quando passou ao estado atual
    motivo: Mapped[str | None] = mapped_column(String(300))
    alterado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


# ---- consulta (usada pelos outros módulos) ------------------------------------------------------------------------

def ativo(db: Session, filial_id: int | None, modulo: str) -> bool:
    """O módulo está em uso na filial? Sem filial ou sem registro: sim."""
    if filial_id is None:
        return True
    cache = db.info.setdefault(_CACHE, {})
    k = (filial_id, modulo)
    if k not in cache:
        r = db.scalar(select(ModuloFilial.ativo).where(ModuloFilial.filial_id == filial_id, ModuloFilial.modulo == modulo))
        cache[k] = True if r is None else bool(r)
    return cache[k]


def estoque_ativo_no_local(db: Session, local_id: int | None) -> bool:
    if local_id is None:
        return True
    from app.modules.estoque.models import LocalEstoque
    local = db.get(LocalEstoque, local_id)
    return ativo(db, local.filial_id if local else None, "ESTOQUE")


def contabil_ativo(db: Session, filial_id: int | None = None, coligada_id: int | None = None) -> bool:
    """Por filial; um lançamento só da coligada (sem filial) vale se alguma filial dela usa a contabilidade."""
    if filial_id is not None:
        return ativo(db, filial_id, "CONTABIL")
    if coligada_id is None:
        return True
    from app.modules.core.models import Filial
    filiais = list(db.scalars(select(Filial.id).where(Filial.coligada_id == coligada_id)))
    return not filiais or any(ativo(db, f, "CONTABIL") for f in filiais)


def lancamento_permitido(db: Session, origem: str, filial_id: int | None, coligada_id: int | None) -> bool:
    return origem in ORIGENS_DA_CONTABILIDADE or contabil_ativo(db, filial_id, coligada_id)


# ---- administração ------------------------------------------------------------------------------------------------

def _filiais(db: Session, ctx):
    from app.modules.core.models import Filial
    return list(db.scalars(select(Filial).where(Filial.id.in_(ctx.filiais_ids or [0])).order_by(Filial.id)))


def lista(db: Session, ctx) -> list[dict]:
    regs = {(r.filial_id, r.modulo): r for r in db.scalars(select(ModuloFilial).where(
        ModuloFilial.filial_id.in_(ctx.filiais_ids or [0])))}
    out = []
    for f in _filiais(db, ctx):
        mods = {}
        for m in MODULOS:
            r = regs.get((f.id, m))
            mods[m] = {"ativo": True if r is None else r.ativo, "desde": r.desde if r else None,
                       "motivo": r.motivo if r else None}
        out.append({"filial_id": f.id, "filial": f.nome_fantasia or f.razao_social, "cnpj": f.cnpj, "modulos": mods})
    return out


def _pendencias(db: Session, filial_id: int, modulo: str) -> str | None:
    """O que já existe no módulo que vai ser desligado (fica como está; só deixa de ser alimentado)."""
    if modulo == "FINANCEIRO":
        from app.modules.financeiro.models import Titulo
        from sqlalchemy import func
        n = db.scalar(select(func.count()).select_from(Titulo).where(Titulo.filial_id == filial_id,
                                                                      Titulo.status.in_(("ABERTO", "PARCIAL"))))
        return f"{n} conta(s) a pagar/receber em aberto continuam no financeiro" if n else None
    if modulo == "ESTOQUE":
        from app.modules.estoque.models import LocalEstoque, SaldoEstoque
        from sqlalchemy import func
        n = db.scalar(select(func.count()).select_from(SaldoEstoque).join(LocalEstoque, LocalEstoque.id == SaldoEstoque.local_id)
                      .where(LocalEstoque.filial_id == filial_id, SaldoEstoque.quantidade != 0))
        return f"{n} saldo(s) de estoque ficam congelados como estão" if n else None
    return None


def definir(db: Session, ctx, filial_id: int, modulo: str, ligar: bool, motivo: str) -> dict:
    if modulo not in MODULOS:
        raise RegraNegocio("Módulo desconhecido")
    if filial_id not in (ctx.filiais_ids or []):
        raise RegraNegocio("Filial fora do seu acesso")
    if len((motivo or "").strip()) < 5:
        raise RegraNegocio("Informe o motivo (ao menos 5 letras)")
    r = db.scalar(select(ModuloFilial).where(ModuloFilial.filial_id == filial_id, ModuloFilial.modulo == modulo))
    atual = True if r is None else r.ativo
    if atual == ligar:
        raise RegraNegocio(f"{MODULOS[modulo][0]} já está {'ligado' if ligar else 'desligado'} nesta filial")
    aviso = None if ligar else _pendencias(db, filial_id, modulo)
    if r is None:
        r = ModuloFilial(filial_id=filial_id, modulo=modulo)
        db.add(r)
    r.ativo, r.desde, r.motivo, r.alterado_por_id = ligar, date.today(), motivo.strip()[:300], ctx.usuario.id
    db.flush()
    db.info.pop(_CACHE, None)
    orientacao = {
        "ESTOQUE": "Informe o saldo inicial por Estoque › Inventário (ou Ajuste de inventário) antes das próximas notas.",
        "FINANCEIRO": "Lance as contas em aberto de hoje em Financeiro › Contas a pagar e Contas a receber.",
        "CONTABIL": "Confira os parâmetros e eventos de integração da contabilidade antes do próximo fechamento.",
    }[modulo] if ligar else None
    return {"filial_id": filial_id, "modulo": modulo, "ativo": ligar, "desde": r.desde, "aviso": aviso,
            "orientacao": orientacao}


# ---- API ----------------------------------------------------------------------------------------------------------

router = APIRouter(prefix="/config/modulos", tags=["Módulos em uso"])


class ModuloIn(BaseModel):
    ativo: bool
    motivo: str = Field(min_length=5, max_length=300)


@router.get("")
def listar(ctx: Contexto = Depends(perm("CFG_FILIAIS", "consultar")), db: Session = Depends(get_db)):
    return {"modulos": {k: {"nome": n, "efeito": e} for k, (n, e) in MODULOS.items()}, "filiais": lista(db, ctx)}


@router.get("/atual")
def da_filial_atual(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """Para as telas: o que a filial de trabalho usa (qualquer usuário)."""
    return {m: ativo(db, ctx.filial.id if ctx.filial else None, m) for m in MODULOS}


@router.put("/{filial_id}/{modulo}")
def alterar(filial_id: int, modulo: str, dados: ModuloIn, ctx: Contexto = Depends(perm("CFG_FILIAIS", "alterar")),
            db: Session = Depends(get_db)):
    try:
        r = definir(db, ctx, filial_id, modulo.upper(), dados.ativo, dados.motivo)
    except RegraNegocio as e:
        db.rollback()
        raise HTTPException(422, str(e))
    db.commit()
    return r
