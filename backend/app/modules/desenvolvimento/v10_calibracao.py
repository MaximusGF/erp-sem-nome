"""V10 pacote D2 (V10-PES-04): calibração das notas por um comitê (antes da devolutiva), distribuição e plano de
sucessão por posição crítica. Nada aqui promove ninguém: sucessão e prontidão são registro."""
from __future__ import annotations

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, Numeric, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.desenvolvimento import pessoas as ps
from app.modules.desenvolvimento.models_extra import CicloDesempenho, ParticipacaoDesempenho, TrilhaCarreira
from app.modules.folha.models import Cargo, Funcionario, IdentidadeFuncionario
from app.modules.seguranca.service import Contexto, perm

CAL = "RH_CALIBRACAO"
SUC = "RH_SUCESSAO"
FAIXAS = (("ate_2", "Abaixo de 2", Decimal(0), Decimal(2)), ("de_2_a_3", "2 a menos de 3", Decimal(2), Decimal(3)),
          ("de_3_a_4", "3 a menos de 4", Decimal(3), Decimal(4)), ("de_4_a_5", "4 a 5", Decimal(4), Decimal("5.01")))


class Sucessao(Timestamped, Base):
    """Sucessor indicado para um cargo crítico, com a prontidão simulada pela trilha de carreira."""
    __tablename__ = "rh_sucessoes"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    cargo_id: Mapped[int] = mapped_column(ForeignKey("cargos.id"), index=True)  # a posição crítica
    sucessor_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    trilha_id: Mapped[int] = mapped_column(ForeignKey("rh_trilhas_carreira.id"))
    prontidao: Mapped[Decimal] = mapped_column(Numeric(5, 2))  # % simulado no momento do registro
    horizonte: Mapped[str] = mapped_column(String(12))  # IMEDIATO | ATE_1_ANO | ATE_2_ANOS
    status: Mapped[str] = mapped_column(String(10), default="ATIVA")  # ATIVA | ENCERRADA
    observacao: Mapped[str | None] = mapped_column(Text)
    registrada_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))


def _ciclo(db: Session, ctx, id: int) -> CicloDesempenho:
    c = db.get(CicloDesempenho, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Ciclo não encontrado")
    return c


def _participacao(db: Session, ctx, id: int) -> ParticipacaoDesempenho:
    p = db.get(ParticipacaoDesempenho, id)
    if p is None or db.get(CicloDesempenho, p.ciclo_id).coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Avaliação não encontrada")
    return p


def distribuicao(db: Session, ciclo_id: int) -> list[dict]:
    notas = [p.nota_final for p in db.scalars(select(ParticipacaoDesempenho).where(
        ParticipacaoDesempenho.ciclo_id == ciclo_id, ParticipacaoDesempenho.nota_final.is_not(None),
        ParticipacaoDesempenho.status != "CANCELADA"))]
    return [{"faixa": k, "rotulo": r, "quantidade": sum(1 for n in notas if lo <= n < hi)} for k, r, lo, hi in FAIXAS]


def calibrar(db: Session, ctx, p: ParticipacaoDesempenho, nota: Decimal, justificativa: str) -> ParticipacaoDesempenho:
    if p.status != "CALIBRACAO":
        raise RegraNegocio("A calibração acontece depois da avaliação do gestor e antes da devolutiva")
    if len((justificativa or "").strip()) < 30:
        raise RegraNegocio("Justificativa da calibração: informe ao menos 30 caracteres")
    if not Decimal(1) <= nota <= Decimal(5):
        raise RegraNegocio("Nota calibrada de 1 a 5")
    if ctx.usuario.id == p.gestor_id or db.scalar(select(IdentidadeFuncionario.id).where(
            IdentidadeFuncionario.funcionario_id == p.funcionario_id, IdentidadeFuncionario.usuario_id == ctx.usuario.id,
            IdentidadeFuncionario.status == "VINCULADA")):
        raise RegraNegocio("Membro do comitê impedido: o gestor avaliador e o avaliado não calibram esta nota")
    nota = nota.quantize(Decimal("0.01"), ROUND_HALF_UP)
    if p.nota_original is None:
        p.nota_original = p.nota_final
    p.calibracoes = [*(p.calibracoes or []), {"usuario_id": ctx.usuario.id, "usuario": ctx.usuario.nome,
                                              "de": float(p.nota_final), "para": float(nota),
                                              "justificativa": justificativa.strip(),
                                              "em": datetime.now().isoformat(timespec="seconds")}]
    p.nota_final = nota
    db.flush()
    return p


def concluir_calibracao(db: Session, p: ParticipacaoDesempenho) -> ParticipacaoDesempenho:
    if p.status != "CALIBRACAO":
        raise RegraNegocio("Esta avaliação não está em calibração")
    p.status = "DEVOLUTIVA"
    db.flush()
    return p


def registrar_sucessao(db: Session, ctx, cargo_id: int, funcionario_id: int, trilha_id: int, horizonte: str,
                       observacao: str | None) -> Sucessao:
    if horizonte not in ("IMEDIATO", "ATE_1_ANO", "ATE_2_ANOS"):
        raise RegraNegocio("Horizonte inválido (IMEDIATO, ATE_1_ANO ou ATE_2_ANOS)")
    cargo = db.get(Cargo, cargo_id)
    f = ps._funcionario(db, funcionario_id, ctx.filiais_ids)
    t = db.get(TrilhaCarreira, trilha_id)
    if cargo is None:
        raise RegraNegocio("Cargo da posição crítica não encontrado")
    if t is None or t.coligada_id != ctx.coligada.id or not t.ativa:
        raise RegraNegocio("Trilha de carreira inexistente ou inativa")
    if t.cargo_destino_id != cargo_id or t.cargo_origem_id != f.cargo_id:
        raise RegraNegocio("A trilha precisa ir do cargo atual do sucessor ao cargo da posição crítica")
    if f.cargo_id == cargo_id:
        raise RegraNegocio("O sucessor já ocupa esse cargo")
    sim = ps.simular_carreira(db, f, t)
    if not sim["requisitos"] and not sim["tempo_ok"]:
        raise RegraNegocio("Sem prontidão simulada: a trilha não tem requisitos nem tempo mínimo cumprido")
    if horizonte == "IMEDIATO" and sim["prontidao"] < 100:
        raise RegraNegocio(f"Sucessor imediato exige prontidão de 100% (simulada: {sim['prontidao']:.0f}%)")
    if db.scalar(select(Sucessao.id).where(Sucessao.cargo_id == cargo_id, Sucessao.sucessor_id == f.id,
                                           Sucessao.status == "ATIVA")):
        raise RegraNegocio("Este sucessor já está indicado para a posição")
    s = Sucessao(coligada_id=ctx.coligada.id, cargo_id=cargo_id, sucessor_id=f.id, trilha_id=t.id,
                 prontidao=Decimal(str(sim["prontidao"])), horizonte=horizonte, observacao=observacao,
                 registrada_por_id=ctx.usuario.id)
    db.add(s)
    db.flush()
    return s


# ---- rotas ---------------------------------------------------------------------------------------------

router = APIRouter(prefix="/desenvolvimento", tags=["RH — V10 D2 calibração e sucessão"])


class ExigirIn(BaseModel):
    ativo: bool = True


@router.post("/desempenho/ciclos/{id}/calibracao")
def exigir_calibracao(id: int, dados: ExigirIn, ctx: Contexto = Depends(perm("RH_CICLO_DESEMPENHO", "alterar")),
                      db: Session = Depends(get_db)):
    c = _ciclo(db, ctx, id)
    if c.status == "ENCERRADO":
        raise HTTPException(422, "Ciclo encerrado")
    c.calibracao = dados.ativo
    db.commit()
    return {"id": c.id, "calibracao": c.calibracao}


@router.get("/desempenho/ciclos/{id}/calibracao")
def painel_calibracao(id: int, ctx: Contexto = Depends(perm(CAL, "consultar")), db: Session = Depends(get_db)):
    c = _ciclo(db, ctx, id)
    itens = []
    for p in db.scalars(select(ParticipacaoDesempenho).where(ParticipacaoDesempenho.ciclo_id == id)
                        .order_by(ParticipacaoDesempenho.id)):
        if p.status in ("CALIBRACAO", "DEVOLUTIVA", "CONCLUIDA"):
            f = db.get(Funcionario, p.funcionario_id)
            itens.append({"id": p.id, "funcionario": f.nome, "status": p.status, "nota_original": p.nota_original,
                          "nota_final": p.nota_final, "calibracoes": p.calibracoes or []})
    return {"ciclo": c.codigo, "calibracao": c.calibracao, "itens": itens, "distribuicao": distribuicao(db, id)}


class CalibrarIn(BaseModel):
    nota: Decimal
    justificativa: str = Field(min_length=1)


@router.post("/desempenho/participacoes/{id}/calibrar")
def calibrar_nota(id: int, dados: CalibrarIn, ctx: Contexto = Depends(perm(CAL, "calibrar")),
                  db: Session = Depends(get_db)):
    p = calibrar(db, ctx, _participacao(db, ctx, id), dados.nota, dados.justificativa)
    db.commit()
    return {"id": p.id, "status": p.status, "nota_original": p.nota_original, "nota_final": p.nota_final,
            "calibracoes": p.calibracoes}


@router.post("/desempenho/participacoes/{id}/calibracao/concluir")
def concluir(id: int, ctx: Contexto = Depends(perm(CAL, "calibrar")), db: Session = Depends(get_db)):
    p = concluir_calibracao(db, _participacao(db, ctx, id))
    db.commit()
    return {"id": p.id, "status": p.status}


class SucessaoIn(BaseModel):
    cargo_id: int
    funcionario_id: int
    trilha_id: int
    horizonte: str
    observacao: str | None = Field(default=None, max_length=300)


def _suc_out(db: Session, s: Sucessao) -> dict:
    return {"id": s.id, "cargo_id": s.cargo_id, "cargo": db.get(Cargo, s.cargo_id).descricao,
            "sucessor_id": s.sucessor_id, "sucessor": db.get(Funcionario, s.sucessor_id).nome, "trilha_id": s.trilha_id,
            "prontidao": s.prontidao, "horizonte": s.horizonte, "status": s.status, "observacao": s.observacao}


@router.get("/sucessao")
def listar_sucessoes(ctx: Contexto = Depends(perm(SUC, "consultar")), db: Session = Depends(get_db)):
    return [_suc_out(db, s) for s in db.scalars(select(Sucessao).where(Sucessao.coligada_id == ctx.coligada.id)
                                                .order_by(Sucessao.cargo_id, Sucessao.id))]


@router.post("/sucessao", status_code=201)
def indicar_sucessor(dados: SucessaoIn, ctx: Contexto = Depends(perm(SUC, "incluir")), db: Session = Depends(get_db)):
    s = registrar_sucessao(db, ctx, dados.cargo_id, dados.funcionario_id, dados.trilha_id, dados.horizonte,
                           dados.observacao)
    db.commit()
    return _suc_out(db, s)


@router.post("/sucessao/{id}/encerrar")
def encerrar_sucessao(id: int, ctx: Contexto = Depends(perm(SUC, "alterar")), db: Session = Depends(get_db)):
    s = db.get(Sucessao, id)
    if s is None or s.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Indicação não encontrada")
    s.status = "ENCERRADA"
    db.commit()
    return _suc_out(db, s)
