"""V10 pacote D2 — elegibilidade SST para campo, projeto e agenda (AUT-065, V10-PES-05).

O serviço responde SIM/NÃO e o motivo em linguagem de gestão ("NR-35 vencida", "aptidão ocupacional não vigente"):
nunca o laudo, o CID nem o resultado do exame. Requisitos por serviço, categoria, projeto ou papel; a liberação de
exceção é do SST (recurso próprio), com validade e motivo."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.folha.models import Funcionario
from app.modules.folha.rh_models import ExameOcupacional, ResultadoTreinamento, Treinamento
from app.modules.seguranca.service import Contexto, perm

ESCOPOS = ("SERVICO", "CATEGORIA", "PROJETO", "PAPEL", "CENTRO")


class RequisitoSST(Timestamped, Base):
    """O que a atividade exige de quem vai executá-la."""
    __tablename__ = "rh_requisitos_sst"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    escopo: Mapped[str] = mapped_column(String(10))  # SERVICO | CATEGORIA | PROJETO | PAPEL
    chave: Mapped[str] = mapped_column(String(40), index=True)  # id do serviço/projeto, categoria ou papel (maiúsculo)
    norma: Mapped[str | None] = mapped_column(String(20))  # treinamento da norma, ex.: NR-35
    exige_aso: Mapped[bool] = mapped_column(default=True)
    exige_epi: Mapped[bool] = mapped_column(default=False)
    descricao: Mapped[str | None] = mapped_column(String(150))
    ativo: Mapped[bool] = mapped_column(default=True)


class LiberacaoSST(Timestamped, Base):
    """Exceção concedida pelo SST para um funcionário em um tipo de atividade, com prazo e motivo."""
    __tablename__ = "rh_liberacoes_sst"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    escopo: Mapped[str] = mapped_column(String(10))
    chave: Mapped[str] = mapped_column(String(40))
    motivo: Mapped[str] = mapped_column(String(300))
    valido_ate: Mapped[date]
    concedida_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    revogada: Mapped[bool] = mapped_column(default=False)


def chave_de(escopo: str, valor) -> str:
    return f"{escopo}:{str(valor).strip().upper()}"


def _requisitos(db: Session, coligada_id: int, chaves: list[str]) -> list[RequisitoSST]:
    pares = []
    for c in chaves:
        escopo, _, valor = c.partition(":")
        pares.append((escopo, valor.upper()))
    return [r for r in db.scalars(select(RequisitoSST).where(RequisitoSST.coligada_id == coligada_id,
                                                              RequisitoSST.ativo.is_(True)))
            if (r.escopo, r.chave.upper()) in pares]


def _aso_vigente(db: Session, f: Funcionario, dia: date) -> ExameOcupacional | None:
    for e in db.scalars(select(ExameOcupacional).where(
            ExameOcupacional.funcionario_id == f.id, ExameOcupacional.status == "VALIDO")
            .order_by(ExameOcupacional.data_exame.desc())):
        validade = e.validade or (e.data_exame + timedelta(days=365))
        if e.data_exame <= dia <= validade and e.resultado == "APTO":
            return e
        return None  # o exame mais recente é o que vale
    return None


def _norma_vigente(db: Session, f: Funcionario, norma: str, dia: date) -> bool:
    for r in db.scalars(select(ResultadoTreinamento).join(Treinamento, Treinamento.id == ResultadoTreinamento.treinamento_id)
                        .where(ResultadoTreinamento.funcionario_id == f.id, ResultadoTreinamento.resultado == "APROVADO",
                               Treinamento.norma == norma)):
        t = db.get(Treinamento, r.treinamento_id)
        validade = r.certificado_validade or (
            t.data_fim + timedelta(days=30 * t.validade_meses) if t.validade_meses else None)
        if validade is None or validade >= dia:
            return True
    return False


def apto_sst(db: Session, funcionario_id: int, chaves: list[str], dia: date | None = None) -> dict:
    """{"apto": bool, "motivos": [...], "liberado_por_excecao": bool}. Sem requisito cadastrado = apto."""
    dia = dia or date.today()
    f = db.get(Funcionario, funcionario_id)
    if f is None:
        raise RegraNegocio("Funcionário não encontrado")
    reqs = _requisitos(db, _coligada_do(db, f), chaves)
    motivos: list[str] = []
    for r in reqs:
        rotulo = r.descricao or f"{r.escopo.lower()} {r.chave}"
        if r.exige_aso or r.exige_epi:
            aso = _aso_vigente(db, f, dia)
            if r.exige_aso and aso is None:
                motivos.append(f"aptidão ocupacional (ASO) não vigente para {rotulo}")
            elif r.exige_epi and not (aso and (aso.epi_entregue or "").strip()):
                motivos.append(f"EPI não registrado como entregue para {rotulo}")
        if r.norma and not _norma_vigente(db, f, r.norma, dia):
            motivos.append(f"{r.norma} não comprovada ou vencida para {rotulo}")
    liberado = False
    if motivos:
        escopos = {(c.partition(":")[0], c.partition(":")[2].upper()) for c in chaves}
        for lib in db.scalars(select(LiberacaoSST).where(LiberacaoSST.funcionario_id == f.id,
                                                         LiberacaoSST.revogada.is_(False),
                                                         LiberacaoSST.valido_ate >= dia)):
            if (lib.escopo, lib.chave.upper()) in escopos:
                liberado = True
                break
    return {"apto": not motivos or liberado, "motivos": [] if liberado else motivos, "liberado_por_excecao": liberado}


def _coligada_do(db: Session, f: Funcionario) -> int:
    from app.modules.core.models import Filial
    return db.get(Filial, f.filial_id).coligada_id


def exigir_apto(db: Session, funcionario_id: int | None, chaves: list[str], dia: date | None = None,
                quem: str | None = None) -> None:
    """Ganchos de agenda, despacho e alocação: recusa quem não está apto (sem detalhar dado médico)."""
    if not funcionario_id or not chaves:
        return
    from app.modules.modulos_empresa import service as modulos  # claude-2 — RH desligado: o SST não barra outros módulos
    f_sst = db.get(Funcionario, funcionario_id)  # claude-2
    if f_sst is not None and not modulos.ativo(db, f_sst.filial_id, "RH"):  # claude-2
        return  # claude-2
    r = apto_sst(db, funcionario_id, chaves, dia)
    if not r["apto"]:
        f = db.get(Funcionario, funcionario_id)
        raise RegraNegocio(f"{quem or f.nome} não está apto para esta atividade: {'; '.join(r['motivos'])}. "
                           "Regularize com o SST ou peça a liberação de exceção.")


# ---- rotas ---------------------------------------------------------------------------------------------

def exigir_usuario(db: Session, coligada_id: int, usuario_id: int, chaves: list[str], dia: date,
                   funcionario_id: int | None = None, filial_id: int | None = None) -> int | None:
    """V10 D2: resolve a identidade antes da checagem, sem aceitar nome livre como prova de aptidão."""
    from app.modules.folha.models import IdentidadeFuncionario
    from app.modules.modulos_empresa import service as modulos  # claude-2 — RH desligado: atividade sem checagem de SST
    if not (modulos.ativo(db, filial_id, "RH") if filial_id else modulos.ativo_na_coligada(db, coligada_id, "RH")):
        return funcionario_id  # claude-2
    fid = funcionario_id or db.scalar(select(IdentidadeFuncionario.funcionario_id).where(
        IdentidadeFuncionario.usuario_id == usuario_id, IdentidadeFuncionario.status == "VINCULADA"))
    if fid is None:
        if _requisitos(db, coligada_id, chaves):
            raise RegraNegocio("Atividade com requisito SST exige funcionário identificado e vinculado")
        return None
    f = db.get(Funcionario, fid)
    if f is None or _coligada_do(db, f) != coligada_id or (filial_id and f.filial_id != filial_id):
        raise RegraNegocio("Funcionário fora da empresa ou filial da atividade")
    if f.situacao != "ATIVO":
        raise RegraNegocio("Funcionário inativo não pode executar a atividade")
    exigir_apto(db, fid, chaves, dia)
    return fid

router = APIRouter(prefix="/folha/sst", tags=["RH / V10 D2 — elegibilidade SST"])


class RequisitoIn(BaseModel):
    escopo: str
    chave: str = Field(min_length=1, max_length=40)
    norma: str | None = Field(default=None, max_length=20)
    exige_aso: bool = True
    exige_epi: bool = False
    descricao: str | None = Field(default=None, max_length=150)
    ativo: bool = True


def _out(r) -> dict:
    return {c.key: getattr(r, c.key) for c in r.__table__.columns}


@router.get("/requisitos")
def listar_requisitos(ctx: Contexto = Depends(perm("RH_SST", "consultar")), db: Session = Depends(get_db)):
    return [_out(r) for r in db.scalars(select(RequisitoSST).where(RequisitoSST.coligada_id == ctx.coligada.id)
                                        .order_by(RequisitoSST.id))]


@router.post("/requisitos", status_code=201)
def criar_requisito(dados: RequisitoIn, ctx: Contexto = Depends(perm("RH_SST", "incluir")), db: Session = Depends(get_db)):
    if dados.escopo not in ESCOPOS:
        raise HTTPException(422, f"Escopo inválido. Use: {', '.join(ESCOPOS)}")
    if not (dados.exige_aso or dados.exige_epi or dados.norma):
        raise HTTPException(422, "Informe ao menos um requisito: ASO, EPI ou norma")
    r = RequisitoSST(coligada_id=ctx.coligada.id, **{**dados.model_dump(), "chave": dados.chave.strip().upper()})
    db.add(r)
    db.commit()
    return _out(r)


@router.put("/requisitos/{id}")
def alterar_requisito(id: int, dados: RequisitoIn, ctx: Contexto = Depends(perm("RH_SST", "alterar")),
                      db: Session = Depends(get_db)):
    r = db.get(RequisitoSST, id)
    if r is None or r.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Requisito não encontrado")
    if dados.escopo not in ESCOPOS:
        raise HTTPException(422, f"Escopo inválido. Use: {', '.join(ESCOPOS)}")
    for k, v in dados.model_dump().items():
        setattr(r, k, v.strip().upper() if k == "chave" else v)
    db.commit()
    return _out(r)


@router.get("/elegibilidade")
def elegibilidade(funcionario_id: int, escopo: str, chave: str, dia: date | None = None,
                  ctx: Contexto = Depends(perm("RH_ELEGIBILIDADE", "consultar")), db: Session = Depends(get_db)):
    """Resposta de gestão: apto sim/não e o motivo curto — sem laudo, CID ou resultado do exame."""
    from app.modules.folha.rh_comum import funcionario_do_escopo
    funcionario_do_escopo(db, funcionario_id, ctx)
    if escopo not in ESCOPOS:
        raise HTTPException(422, f"Escopo inválido. Use: {', '.join(ESCOPOS)}")
    return apto_sst(db, funcionario_id, [chave_de(escopo, chave)], dia)


class LiberacaoIn(BaseModel):
    funcionario_id: int
    escopo: str
    chave: str = Field(min_length=1, max_length=40)
    motivo: str = Field(min_length=15, max_length=300)
    valido_ate: date


@router.post("/liberacoes", status_code=201)
def liberar(dados: LiberacaoIn, ctx: Contexto = Depends(perm("RH_SST_LIBERACAO", "liberar")),
            db: Session = Depends(get_db)):
    """Liberação crítica: só o perfil SST concede, com motivo e prazo curto (até 30 dias)."""
    from app.modules.folha.rh_comum import funcionario_do_escopo
    funcionario_do_escopo(db, dados.funcionario_id, ctx)
    if dados.escopo not in ESCOPOS:
        raise HTTPException(422, f"Escopo inválido. Use: {', '.join(ESCOPOS)}")
    if not date.today() <= dados.valido_ate <= date.today() + timedelta(days=30):
        raise HTTPException(422, "A liberação vale no máximo 30 dias a partir de hoje")
    lib = LiberacaoSST(coligada_id=ctx.coligada.id, funcionario_id=dados.funcionario_id, escopo=dados.escopo,
                       chave=dados.chave.strip().upper(), motivo=dados.motivo.strip(), valido_ate=dados.valido_ate,
                       concedida_por_id=ctx.usuario.id)
    db.add(lib)
    db.commit()
    return _out(lib)


@router.post("/liberacoes/{id}/revogar")
def revogar_liberacao(id: int, ctx: Contexto = Depends(perm("RH_SST_LIBERACAO", "liberar")), db: Session = Depends(get_db)):
    lib = db.get(LiberacaoSST, id)
    if lib is None or lib.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Liberação não encontrada")
    lib.revogada = True
    db.commit()
    return _out(lib)
