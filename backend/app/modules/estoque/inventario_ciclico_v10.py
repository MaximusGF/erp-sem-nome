"""Inventário cíclico por risco, com agenda semanal (V10 pacote A — AUT-023 e V10-EST-03).

- Score de risco por produto no local = valor em estoque x giro (saídas dos últimos 90 dias) x (1 + divergências
  anteriores) x (2 se o saldo estiver negativo). Os N maiores viram um inventário ROTATIVO em ABERTO (nunca inicia
  a contagem sozinho); produto contado nos últimos X dias ou já em inventário aberto fica de fora.
- Rotina `v10a_inventario_ciclico`: semanal (confere a última execução com sucesso nos últimos 6 dias).
- Movimento no endereço depois do congelamento: `conferir_movimentos` atualiza a quantidade do sistema dos itens ainda
  não contados e marca para recontagem os já contados cuja posição mudou.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.cadastros.models import Produto
from app.modules.core.models import Filial
from app.modules.estoque import controle, nucleo
from app.modules.estoque import service as estoque
from app.modules.estoque.models import LocalEstoque, SaldoEstoque
from app.modules.estoque.models_wms import Inventario, InventarioItem, Rastreio
from app.modules.estoque.schemas_wms import InventarioIn
from app.modules.seguranca.service import Contexto, perm
from app.modules.workflow.models import ExecucaoRotina

ROTINA = "v10a_inventario_ciclico"
RECURSO = "EST_INVENTARIO"
ABERTOS = ("ABERTO", "EM_CONTAGEM", "EM_RECONTAGEM", "CONTADO")


class PlanoCiclico(Timestamped, Base):
    __tablename__ = "est_inventario_ciclico_v10"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), unique=True)
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    ativo: Mapped[bool] = mapped_column(default=False)
    itens: Mapped[int] = mapped_column(default=20)
    dias_sem_recontar: Mapped[int] = mapped_column(default=30)


def pontuar(db: Session, local_id: int, produto_id: int, saldo: Decimal, hoje: date) -> Decimal:
    custo = estoque.custo_medio(db, produto_id, local_id)
    valor = abs(saldo) * custo
    desde = datetime.combine(hoje - timedelta(days=90), datetime.min.time())
    giro = db.scalar(select(func.count(Rastreio.id)).where(
        Rastreio.produto_id == produto_id, Rastreio.local_id == local_id, Rastreio.sentido == "S",
        Rastreio.data >= desde)) or 0
    diverg = db.scalar(select(func.count(InventarioItem.id)).join(Inventario).where(
        InventarioItem.produto_id == produto_id, Inventario.local_id == local_id,
        Inventario.status.in_(("CONTADO", "AJUSTADO")), InventarioItem.qtd_final.is_not(None),
        InventarioItem.qtd_final != InventarioItem.qtd_sistema)) or 0
    score = (valor + 1) * (1 + Decimal(giro)) * (1 + diverg)
    return score * 2 if saldo < 0 else score


def candidatos(db: Session, local_id: int, n: int, dias: int, hoje: date | None = None) -> list[tuple[int, Decimal]]:
    hoje = hoje or date.today()
    ocupados: set[int] = set()
    recentes: set[int] = set()
    for inv in db.scalars(select(Inventario).where(Inventario.local_id == local_id, Inventario.status != "CANCELADO")):
        ids = {int(x) for x in (inv.produtos_incluidos or "").split(",") if x} | {i.produto_id for i in inv.itens}
        if inv.status in ABERTOS:
            ocupados |= ids
        if inv.data >= hoje - timedelta(days=dias):
            recentes |= ids
    pontos = []
    for pid, saldo in db.execute(select(SaldoEstoque.produto_id, SaldoEstoque.quantidade).where(
            SaldoEstoque.local_id == local_id, SaldoEstoque.quantidade != 0)):
        if pid in ocupados or pid in recentes:
            continue
        pontos.append((pid, pontuar(db, local_id, pid, saldo, hoje)))
    pontos.sort(key=lambda x: (-x[1], x[0]))
    return pontos[:n]


def gerar_plano(db: Session, filial: Filial, local_id: int, n: int, dias: int, usuario_id: int) -> Inventario | None:
    escolhidos = candidatos(db, local_id, n, dias)
    if not escolhidos:
        return None
    return controle.salvar_inventario(db, filial, InventarioIn(
        tipo="ROTATIVO", plano_contagem=f"Cíclico por risco ({len(escolhidos)} itens)", data=date.today(),
        local_id=local_id, produtos=[p for p, _ in escolhidos]), usuario_id)


def rotina_semanal(db: Session, agora: datetime | None = None, forcar: bool = False) -> dict:
    from app.modules.core.models import Usuario
    agora = agora or datetime.now()
    if not forcar and db.scalar(select(ExecucaoRotina.id).where(
            ExecucaoRotina.rotina == ROTINA, ExecucaoRotina.sucesso.is_(True),
            ExecucaoRotina.inicio >= agora - timedelta(days=6))):
        return {"inventarios": 0, "ja_rodou": True}
    criados = 0
    for cfg in db.scalars(select(PlanoCiclico).where(PlanoCiclico.ativo.is_(True))):
        filial = db.get(Filial, cfg.filial_id)
        uid = db.scalar(select(Usuario.id).where(Usuario.admin.is_(True), Usuario.ativo.is_(True)).order_by(Usuario.id))
        if filial and uid and gerar_plano(db, filial, cfg.local_id, cfg.itens, cfg.dias_sem_recontar, uid):
            criados += 1
    db.flush()
    return {"inventarios": criados, "ja_rodou": False}


def conferir_movimentos(db: Session, inv: Inventario) -> dict:
    """Itens cuja posição mudou depois do congelamento: não contados atualizam o sistema; contados vão à recontagem."""
    if inv.status not in ("EM_CONTAGEM", "EM_RECONTAGEM"):
        raise RegraNegocio(f"Inventário {inv.status.lower()} não está em contagem")
    atualizados = recontar = 0
    for i in inv.itens:
        atual = None
        for p in nucleo.posicoes(db, i.produto_id, inv.local_id):
            if p.endereco_id == i.endereco_id and p.lote_id == i.lote_id:
                atual = p.quantidade
        atual = atual if atual is not None else Decimal(0)
        if atual == i.qtd_sistema:
            continue
        if i.contagem_1 is None:
            i.qtd_sistema = atual
            atualizados += 1
        elif inv.status == "EM_CONTAGEM":
            i.qtd_sistema = atual
            i.contagem_1 = None  # volta a ser contado: o movimento tornou a contagem anterior inválida
            recontar += 1
    db.flush()
    return {"atualizados": atualizados, "recontar": recontar}


router = APIRouter(prefix="/estoque/inventarios", tags=["Estoque — inventário cíclico (V10)"])


class PlanoIn(BaseModel):
    local_id: int
    ativo: bool
    itens: int = Field(default=20, ge=1, le=60)
    dias_sem_recontar: int = Field(default=30, ge=0, le=365)


def _local(db: Session, ctx: Contexto, local_id: int) -> LocalEstoque:
    local = db.get(LocalEstoque, local_id)
    if local is None or local.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Local não encontrado")
    return local


@router.get("/ciclico/plano")
def obter_plano(ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    c = db.scalar(select(PlanoCiclico).where(PlanoCiclico.filial_id == ctx.exigir_filial().id))
    return {"ativo": bool(c and c.ativo), "local_id": c.local_id if c else None, "itens": c.itens if c else 20,
            "dias_sem_recontar": c.dias_sem_recontar if c else 30}


@router.put("/ciclico/plano")
def salvar_plano(dados: PlanoIn, ctx: Contexto = Depends(perm(RECURSO, "incluir")), db: Session = Depends(get_db)):
    f = ctx.exigir_filial()
    local = _local(db, ctx, dados.local_id)
    if local.filial_id != f.id:
        raise RegraNegocio("O local do plano deve ser da filial atual")
    c = db.scalar(select(PlanoCiclico).where(PlanoCiclico.filial_id == f.id))
    if c is None:
        c = PlanoCiclico(filial_id=f.id, local_id=local.id)
        db.add(c)
    c.local_id, c.ativo, c.itens, c.dias_sem_recontar = local.id, dados.ativo, dados.itens, dados.dias_sem_recontar
    db.commit()
    return {"ativo": c.ativo, "local_id": c.local_id, "itens": c.itens, "dias_sem_recontar": c.dias_sem_recontar}


@router.get("/ciclico/sugestao")
def sugestao(local_id: int, itens: int = 20, dias: int = 30, ctx: Contexto = Depends(perm(RECURSO, "consultar")),
             db: Session = Depends(get_db)):
    _local(db, ctx, local_id)
    out = []
    for pid, score in candidatos(db, local_id, min(max(itens, 1), 60), dias):
        p = db.get(Produto, pid)
        out.append({"produto_id": pid, "produto": f"{p.codigo} - {p.descricao}", "score": round(float(score), 2)})
    return out


@router.post("/ciclico/gerar", status_code=201)
def gerar(dados: PlanoIn, ctx: Contexto = Depends(perm(RECURSO, "incluir")), db: Session = Depends(get_db)):
    _local(db, ctx, dados.local_id)
    inv = gerar_plano(db, ctx.exigir_filial(), dados.local_id, dados.itens, dados.dias_sem_recontar, ctx.usuario.id)
    if inv is None:
        raise RegraNegocio("Nenhum produto elegível: todos já foram contados no período ou estão em inventário aberto")
    db.commit()
    return {"id": inv.id, "numero": inv.numero, "itens": len((inv.produtos_incluidos or "").split(","))}


@router.post("/{id}/conferir-movimentos")
def conferir(id: int, ctx: Contexto = Depends(perm(RECURSO, "alterar")), db: Session = Depends(get_db)):
    inv = db.get(Inventario, id)
    if inv is None or inv.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Inventário não encontrado")
    r = conferir_movimentos(db, inv)
    db.commit()
    return r
