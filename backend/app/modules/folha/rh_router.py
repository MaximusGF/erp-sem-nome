"""Rotas do ciclo de pessoas: posições, vagas, seleção, admissão, remuneração, organograma, painel, auditoria
trabalhista e integração da folha com o contas a pagar."""
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, cpf_valido, pis_valido, so_digitos
from app.database import get_db
from app.modules.folha import pessoas, portal
from app.modules.folha.models import Cargo, Departamento, Funcionario
from app.modules.folha.rh_comum import do_escopo, funcionario_do_escopo
from app.modules.folha.rh_models import (
    Admissao, Candidatura, FaixaSalarial, IntegracaoFolha, QuadroLotacao, RequisicaoVaga, Sindicato,
)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/folha", tags=["RH / Pessoas"])


def serial(obj, *relacoes: str) -> dict:
    """Colunas do registro (Decimal vira número) e as relações pedidas como listas."""
    if obj is None:
        return None
    d = {}
    for c in obj.__table__.columns:
        v = getattr(obj, c.key)
        d[c.key] = float(v) if isinstance(v, Decimal) else v
    for r in relacoes:
        d[r] = [serial(x) for x in getattr(obj, r)]
    return d


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=10, max_length=2000)


class DecisaoIn(BaseModel):
    aprovar: bool
    parecer: str | None = Field(default=None, max_length=500)


# ---- sindicatos e remuneração (ERP-0203) --------------------------------------------------

class SindicatoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=10)
    nome: str = Field(min_length=3, max_length=120)
    cnpj: str
    data_base_mes: int = Field(ge=1, le=12)
    piso_salarial: Decimal = Field(default=Decimal(0), ge=0)
    ativo: bool = True

    @model_validator(mode="after")
    def _v(self):
        from app.common import cnpj_valido
        self.cnpj = so_digitos(self.cnpj)
        if not cnpj_valido(self.cnpj):
            raise ValueError("CNPJ do sindicato inválido")
        return self


@router.get("/sindicatos")
def listar_sindicatos(ctx: Contexto = Depends(perm("RH_REMUNERACAO", "consultar")), db: Session = Depends(get_db)):
    return [serial(s) for s in db.scalars(select(Sindicato).order_by(Sindicato.nome))]


@router.post("/sindicatos", status_code=201)
def criar_sindicato(dados: SindicatoIn, ctx: Contexto = Depends(perm("RH_REMUNERACAO", "incluir")),
                    db: Session = Depends(get_db)):
    if db.scalar(select(Sindicato.id).where(Sindicato.codigo == dados.codigo)):
        raise RegraNegocio("Código de sindicato já utilizado")
    s = Sindicato(**dados.model_dump())
    db.add(s)
    db.commit()
    return serial(s)


@router.put("/sindicatos/{id}")
def alterar_sindicato(id: int, dados: SindicatoIn, ctx: Contexto = Depends(perm("RH_REMUNERACAO", "alterar")),
                      db: Session = Depends(get_db)):
    s = db.get(Sindicato, id)
    if s is None:
        raise HTTPException(404, "Sindicato não encontrado")
    abaixo = [f.matricula for f in db.scalars(select(Funcionario).where(Funcionario.sindicato_id == id,
                                                                        Funcionario.situacao == "ATIVO"))
              if f.salario_mensal < dados.piso_salarial * f.horas_mensais / 220]
    if abaixo:
        raise RegraNegocio(f"Novo piso deixaria funcionários abaixo do piso: {', '.join(abaixo)}; reajuste-os por "
                           "movimentação salarial antes")
    for campo, valor in dados.model_dump().items():
        setattr(s, campo, valor)
    db.commit()
    return serial(s)


class FaixaIn(BaseModel):
    nivel: str = Field(min_length=1, max_length=10)
    salario_minimo: Decimal = Field(gt=0)
    salario_maximo: Decimal = Field(gt=0)
    vigencia: date


class CargoRemuneracaoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=10)
    descricao: str = Field(min_length=1, max_length=80)
    cbo: str = Field(pattern=r"^\d{6}$")
    piso_salarial: Decimal = Field(default=Decimal(0), ge=0)
    nivel_hierarquico: Literal["OPERACIONAL", "TECNICO", "ADMINISTRATIVO", "SUPERVISAO", "GERENCIAL",
                               "DIRETORIA"] | None = None
    salario_referencia: Decimal | None = Field(default=None, gt=0)
    unidade_negocio: str | None = Field(default=None, max_length=80)
    competencias_exigidas: str | None = None
    faixas: list[FaixaIn] = []


def _cargo_out(db: Session, c: Cargo) -> dict:
    d = serial(c)
    d["faixas"] = [serial(x) for x in db.scalars(select(FaixaSalarial).where(FaixaSalarial.cargo_id == c.id)
                                                 .order_by(FaixaSalarial.vigencia.desc(), FaixaSalarial.salario_minimo))]
    d["ocupantes"] = len(list(db.scalars(select(Funcionario.id).where(Funcionario.cargo_id == c.id,
                                                                      Funcionario.situacao == "ATIVO"))))
    return d


def _salvar_cargo(db: Session, dados: CargoRemuneracaoIn, c: Cargo | None) -> Cargo:
    if db.scalar(select(Cargo.id).where(Cargo.codigo == dados.codigo, Cargo.id != (c.id if c else 0))):
        raise RegraNegocio("Código de cargo já utilizado")
    pessoas.validar_faixas_cargo(dados.faixas)
    for x in dados.faixas:
        if x.salario_minimo < dados.piso_salarial:
            raise RegraNegocio(f"Nível {x.nivel}: mínimo abaixo do piso do cargo")
    if dados.salario_referencia and dados.faixas:
        vig = max(x.vigencia for x in dados.faixas if x.vigencia <= date.today()) if any(
            x.vigencia <= date.today() for x in dados.faixas) else None
        atuais = [x for x in dados.faixas if x.vigencia == vig]
        if atuais and not min(x.salario_minimo for x in atuais) <= dados.salario_referencia <= max(
                x.salario_maximo for x in atuais):
            raise RegraNegocio("Salário de referência fora das faixas vigentes")
    if c is None:
        c = Cargo()
        db.add(c)
    for campo, valor in dados.model_dump(exclude={"faixas"}).items():
        setattr(c, campo, valor)
    db.flush()
    db.execute(FaixaSalarial.__table__.delete().where(FaixaSalarial.cargo_id == c.id))
    db.add_all(FaixaSalarial(cargo_id=c.id, **x.model_dump()) for x in dados.faixas)
    db.flush()
    hoje = date.today()
    for f in db.scalars(select(Funcionario).where(Funcionario.cargo_id == c.id, Funcionario.situacao == "ATIVO")):
        try:
            pessoas.validar_faixa(db, c, f.nivel_salarial, f.salario_mensal, hoje)
        except RegraNegocio as exc:
            raise RegraNegocio(f"Funcionário {f.matricula} ficaria fora da tabela: {exc}")
    return c


@router.get("/remuneracao/cargos")
def listar_cargos_remuneracao(ctx: Contexto = Depends(perm("RH_REMUNERACAO", "consultar")),
                              db: Session = Depends(get_db)):
    return [_cargo_out(db, c) for c in db.scalars(select(Cargo).order_by(Cargo.codigo))]


@router.get("/remuneracao/cargos/{id}")
def obter_cargo_remuneracao(id: int, ctx: Contexto = Depends(perm("RH_REMUNERACAO", "consultar")),
                            db: Session = Depends(get_db)):
    c = db.get(Cargo, id)
    if c is None:
        raise HTTPException(404, "Cargo não encontrado")
    return _cargo_out(db, c)


@router.post("/remuneracao/cargos", status_code=201)
def criar_cargo_remuneracao(dados: CargoRemuneracaoIn, ctx: Contexto = Depends(perm("RH_REMUNERACAO", "incluir")),
                            db: Session = Depends(get_db)):
    c = _salvar_cargo(db, dados, None)
    db.commit()
    return _cargo_out(db, c)


@router.put("/remuneracao/cargos/{id}")
def alterar_cargo_remuneracao(id: int, dados: CargoRemuneracaoIn,
                              ctx: Contexto = Depends(perm("RH_REMUNERACAO", "alterar")), db: Session = Depends(get_db)):
    c = db.get(Cargo, id)
    if c is None:
        raise HTTPException(404, "Cargo não encontrado")
    c = _salvar_cargo(db, dados, c)
    db.commit()
    return _cargo_out(db, c)


@router.get("/remuneracao/enquadramento")
def enquadramento(cargo_id: int, salario: Decimal, nivel: str | None = None,
                  ctx: Contexto = Depends(perm("RH_REMUNERACAO", "consultar")), db: Session = Depends(get_db)):
    """Confere se um salário cabe na faixa do cargo (usado por admissão, movimentação e vaga)."""
    c = db.get(Cargo, cargo_id)
    if c is None:
        raise HTTPException(404, "Cargo não encontrado")
    try:
        pessoas.validar_faixa(db, c, nivel, salario, date.today())
        return {"enquadrado": True, "mensagem": "Salário dentro da faixa"}
    except RegraNegocio as exc:
        return {"enquadrado": False, "mensagem": str(exc)}


# ---- quadro de lotação (gestão de posições e planejamento de pessoal) -------------------------

class QuadroIn(BaseModel):
    departamento_id: int
    cargo_id: int
    quantidade_prevista: int = Field(ge=0, le=100000)
    observacao: str | None = Field(default=None, max_length=200)


def _quadro_out(db: Session, x: QuadroLotacao) -> dict:
    d = serial(x)
    d.update(pessoas.ocupacao(db, x.filial_id, x.departamento_id, x.cargo_id))
    c = db.get(Cargo, x.cargo_id)
    d["cargo"], d["departamento"] = c.descricao, db.get(Departamento, x.departamento_id).descricao
    d["custo_previsto"] = float((c.salario_referencia or c.piso_salarial) * x.quantidade_prevista)
    return d


@router.get("/quadro")
def listar_quadro(ctx: Contexto = Depends(perm("RH_VAGAS", "consultar")), db: Session = Depends(get_db)):
    return [_quadro_out(db, x) for x in db.scalars(select(QuadroLotacao).where(
        QuadroLotacao.filial_id.in_(ctx.filiais_ids)).order_by(QuadroLotacao.departamento_id))]


@router.post("/quadro", status_code=201)
def salvar_quadro(dados: QuadroIn, ctx: Contexto = Depends(perm("RH_VAGAS", "incluir")), db: Session = Depends(get_db)):
    filial = ctx.exigir_filial()
    if db.get(Cargo, dados.cargo_id) is None or db.get(Departamento, dados.departamento_id) is None:
        raise RegraNegocio("Cargo ou departamento inválido")
    x = db.scalar(select(QuadroLotacao).where(QuadroLotacao.filial_id == filial.id,
                                              QuadroLotacao.departamento_id == dados.departamento_id,
                                              QuadroLotacao.cargo_id == dados.cargo_id))
    oc = pessoas.ocupacao(db, filial.id, dados.departamento_id, dados.cargo_id)
    if dados.quantidade_prevista < oc["ocupados"]:
        raise RegraNegocio(f"Quadro previsto menor que os ocupantes atuais ({oc['ocupados']})")
    if x is None:
        x = QuadroLotacao(filial_id=filial.id)
        db.add(x)
    for campo, valor in dados.model_dump().items():
        setattr(x, campo, valor)
    db.commit()
    return _quadro_out(db, x)


# ---- requisição de vaga (ERP-0198) ---------------------------------------------------------

class VagaIn(BaseModel):
    departamento_id: int
    centro_custo_id: int | None = None
    cargo_id: int
    gestor_solicitante: str = Field(min_length=3, max_length=120)
    responsavel_rh_id: int | None = None
    motivo: Literal["SUBSTITUICAO", "AUMENTO_QUADRO", "NOVA_POSICAO"]
    justificativa: str = Field(min_length=10)
    quantidade_vagas: int = Field(ge=1, le=500)
    salario_minimo: Decimal = Field(gt=0)
    salario_maximo: Decimal = Field(gt=0)
    tipo_contratacao: Literal["INDETERMINADO", "EXPERIENCIA", "APRENDIZ"]
    aprovacao_orcamento: str = Field(min_length=3, max_length=120)


def _vaga(db: Session, id: int, ctx) -> RequisicaoVaga:
    return do_escopo(db.get(RequisicaoVaga, id), ctx, "Requisição de vaga não encontrada")


def _vaga_out(db: Session, v: RequisicaoVaga) -> dict:
    d = serial(v, "etapas")
    d["cargo"] = db.get(Cargo, v.cargo_id).descricao
    d["departamento"] = db.get(Departamento, v.departamento_id).descricao
    d["candidatos"] = len(list(db.scalars(select(Candidatura.id).where(Candidatura.requisicao_id == v.id))))
    return d


@router.get("/vagas")
def listar_vagas(status: str | None = None, ctx: Contexto = Depends(perm("RH_VAGAS", "consultar")),
                 db: Session = Depends(get_db)):
    stmt = select(RequisicaoVaga).where(RequisicaoVaga.filial_id.in_(ctx.filiais_ids)).order_by(RequisicaoVaga.id.desc())
    if status:
        stmt = stmt.where(RequisicaoVaga.status == status)
    return [_vaga_out(db, v) for v in db.scalars(stmt)]


@router.get("/vagas/{id}")
def obter_vaga(id: int, ctx: Contexto = Depends(perm("RH_VAGAS", "consultar")), db: Session = Depends(get_db)):
    return _vaga_out(db, _vaga(db, id, ctx))


@router.post("/vagas", status_code=201)
def criar_vaga(dados: VagaIn, ctx: Contexto = Depends(perm("RH_VAGAS", "incluir")), db: Session = Depends(get_db)):
    v = pessoas.salvar_vaga(db, ctx, dados)
    db.commit()
    return _vaga_out(db, v)


@router.put("/vagas/{id}")
def alterar_vaga(id: int, dados: VagaIn, ctx: Contexto = Depends(perm("RH_VAGAS", "alterar")),
                 db: Session = Depends(get_db)):
    v = pessoas.salvar_vaga(db, ctx, dados, _vaga(db, id, ctx))
    db.commit()
    return _vaga_out(db, v)


@router.post("/vagas/{id}/enviar")
def enviar_vaga(id: int, ctx: Contexto = Depends(perm("RH_VAGAS", "enviar")), db: Session = Depends(get_db)):
    v = pessoas.enviar_vaga(db, ctx, _vaga(db, id, ctx))
    db.commit()
    return _vaga_out(db, v)


@router.post("/vagas/{id}/decidir")
def decidir_vaga(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm("RH_VAGAS", "aprovar")),
                 db: Session = Depends(get_db)):
    v = pessoas.decidir_vaga(db, ctx, _vaga(db, id, ctx), dados.aprovar, dados.parecer)
    db.commit()
    return _vaga_out(db, v)


@router.post("/vagas/{id}/cancelar")
def cancelar_vaga(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("RH_VAGAS", "cancelar")),
                  db: Session = Depends(get_db)):
    v = pessoas.cancelar_vaga(db, ctx, _vaga(db, id, ctx), dados.motivo)
    db.commit()
    return _vaga_out(db, v)


# ---- recrutamento e seleção (ERP-0199) -------------------------------------------------------

class CandidaturaIn(BaseModel):
    requisicao_id: int
    nome: str = Field(min_length=3, max_length=120)
    cpf: str
    email: str | None = Field(default=None, max_length=160)
    telefone: str | None = Field(default=None, max_length=30)
    fonte: Literal["INDICACAO", "SITE", "LINKEDIN", "AGENCIA", "INTERNO", "OUTROS"]
    curriculo: str | None = None
    pretensao_salarial: Decimal | None = Field(default=None, gt=0)


class EntrevistaIn(BaseModel):
    data: date
    entrevistador: str = Field(min_length=3, max_length=120)
    nota: Decimal = Field(ge=0, le=10)
    parecer: str = Field(min_length=10)


class EtapaIn(BaseModel):
    etapa: Literal["ENTREVISTA_RH", "ENTREVISTA_GESTOR", "TESTE_TECNICO", "PROPOSTA"]
    data: date | None = None
    entrevistador: str | None = Field(default=None, max_length=120)
    avaliacao_tecnica: str | None = None
    salario_proposto: Decimal | None = Field(default=None, gt=0)


class EncerrarIn(BaseModel):
    resultado: Literal["REPROVADO", "DESISTENTE"]
    motivo: str = Field(min_length=10)


class ContratarIn(BaseModel):
    matricula: str = Field(min_length=1, max_length=10)
    data_nascimento: date
    sexo: Literal["M", "F"]
    pis: str
    data_admissao: date
    data_fim_experiencia: date | None = None


def _cand(db: Session, id: int, ctx) -> Candidatura:
    return do_escopo(db.get(Candidatura, id), ctx, "Candidatura não encontrada")


@router.get("/candidaturas")
def listar_candidaturas(requisicao_id: int | None = None, ctx: Contexto = Depends(perm("RH_RECRUTAMENTO", "consultar")),
                        db: Session = Depends(get_db)):
    stmt = select(Candidatura).where(Candidatura.filial_id.in_(ctx.filiais_ids)).order_by(Candidatura.id.desc())
    if requisicao_id:
        stmt = stmt.where(Candidatura.requisicao_id == requisicao_id)
    return [serial(c, "entrevistas") for c in db.scalars(stmt)]


@router.get("/candidaturas/{id}")
def obter_candidatura(id: int, ctx: Contexto = Depends(perm("RH_RECRUTAMENTO", "consultar")),
                      db: Session = Depends(get_db)):
    return serial(_cand(db, id, ctx), "entrevistas")


@router.post("/candidaturas", status_code=201)
def criar_candidatura(dados: CandidaturaIn, ctx: Contexto = Depends(perm("RH_RECRUTAMENTO", "incluir")),
                      db: Session = Depends(get_db)):
    c = pessoas.salvar_candidatura(db, ctx, dados)
    db.commit()
    return serial(c, "entrevistas")


@router.put("/candidaturas/{id}")
def alterar_candidatura(id: int, dados: CandidaturaIn, ctx: Contexto = Depends(perm("RH_RECRUTAMENTO", "alterar")),
                        db: Session = Depends(get_db)):
    c = pessoas.salvar_candidatura(db, ctx, dados, _cand(db, id, ctx))
    db.commit()
    return serial(c, "entrevistas")


@router.post("/candidaturas/{id}/entrevistas")
def registrar_entrevista(id: int, dados: EntrevistaIn, ctx: Contexto = Depends(perm("RH_RECRUTAMENTO", "alterar")),
                         db: Session = Depends(get_db)):
    c = pessoas.registrar_entrevista(db, _cand(db, id, ctx), dados)
    db.commit()
    return serial(c, "entrevistas")


@router.post("/candidaturas/{id}/avancar")
def avancar_candidatura(id: int, dados: EtapaIn, ctx: Contexto = Depends(perm("RH_RECRUTAMENTO", "avancar")),
                        db: Session = Depends(get_db)):
    c = pessoas.avancar_etapa(db, _cand(db, id, ctx), dados.etapa, dados)
    db.commit()
    return serial(c, "entrevistas")


@router.post("/candidaturas/{id}/encerrar")
def encerrar_candidatura(id: int, dados: EncerrarIn, ctx: Contexto = Depends(perm("RH_RECRUTAMENTO", "reprovar")),
                         db: Session = Depends(get_db)):
    c = pessoas.encerrar_candidatura(db, _cand(db, id, ctx), dados.resultado, dados.motivo)
    db.commit()
    return serial(c, "entrevistas")


@router.post("/candidaturas/{id}/contratar", status_code=201)
def contratar_candidato(id: int, dados: ContratarIn, ctx: Contexto = Depends(perm("RH_RECRUTAMENTO", "contratar")),
                        db: Session = Depends(get_db)):
    if not pis_valido(so_digitos(dados.pis)):
        raise RegraNegocio("PIS/PASEP/NIT inválido")
    a = pessoas.contratar(db, ctx, _cand(db, id, ctx), dados)
    db.commit()
    return serial(a, "documentos")


# ---- admissão (ERP-0200) -----------------------------------------------------------------------

class DocumentoIn(BaseModel):
    tipo: Literal["DOCUMENTO_IDENTIDADE", "CTPS", "ASO", "COMPROVANTE_RESIDENCIA", "RESERVISTA", "TITULO_ELEITOR",
                  "CERTIDAO", "FOTO", "CONTA_BANCARIA", "DEPENDENTES", "OUTROS"]
    arquivo: str = Field(min_length=3, max_length=200)
    validade: date | None = None
    validado: bool = False


class AdmissaoIn(BaseModel):
    cpf: str
    nome: str = Field(min_length=3, max_length=120)
    data_nascimento: date
    sexo: Literal["M", "F"]
    pis: str
    matricula: str = Field(min_length=1, max_length=10)
    cargo_id: int
    departamento_id: int
    nivel_salarial: str | None = Field(default=None, max_length=10)
    sindicato_id: int | None = None
    escala_id: int | None = None
    tipo_salario: Literal["MENSALISTA", "HORISTA"] = "MENSALISTA"
    salario: Decimal = Field(gt=0)
    horas_mensais: int = Field(default=220, ge=1, le=220)
    regime_contrato: Literal["INDETERMINADO", "EXPERIENCIA", "APRENDIZ"] = "INDETERMINADO"
    data_admissao: date
    data_fim_experiencia: date | None = None
    dependentes_irrf: int = Field(default=0, ge=0, le=30)
    email_acesso: str | None = Field(default=None, max_length=160)
    perfil_acesso_id: int | None = None
    documentos: list[DocumentoIn] = []

    @model_validator(mode="after")
    def _v(self):
        self.cpf, self.pis = so_digitos(self.cpf), so_digitos(self.pis)
        if not cpf_valido(self.cpf):
            raise ValueError("CPF inválido")
        if not pis_valido(self.pis):
            raise ValueError("PIS/PASEP/NIT inválido")
        if self.regime_contrato != "EXPERIENCIA":
            self.data_fim_experiencia = None
        if bool(self.email_acesso) != bool(self.perfil_acesso_id):
            raise ValueError("Para criar o acesso informe e-mail e perfil juntos")
        return self


def _adm(db: Session, id: int, ctx) -> Admissao:
    return do_escopo(db.get(Admissao, id), ctx, "Admissão não encontrada")


def _adm_out(db: Session, a: Admissao) -> dict:
    d = serial(a, "documentos")
    d["pendencias"] = pessoas.pendencias_admissao(a) if a.status == "RASCUNHO" else []
    d["cargo"] = db.get(Cargo, a.cargo_id).descricao
    c = db.get(Cargo, a.cargo_id)
    d["cbo"] = c.cbo
    if a.funcionario_id:  # claude-2 — o rosto do ponto é cadastrado logo depois de efetivar a admissão
        from sqlalchemy import select as _sel
        from app.modules.ponto_facial.models import BiometriaFacial
        d["tem_rosto"] = db.scalar(_sel(BiometriaFacial.id).where(BiometriaFacial.funcionario_id == a.funcionario_id,
                                                                  BiometriaFacial.estado == "ATIVA").limit(1)) is not None
    return d


@router.get("/admissoes")
def listar_admissoes(status: str | None = None, ctx: Contexto = Depends(perm("RH_ADMISSOES", "consultar")),
                     db: Session = Depends(get_db)):
    stmt = select(Admissao).where(Admissao.filial_id.in_(ctx.filiais_ids)).order_by(Admissao.id.desc())
    if status:
        stmt = stmt.where(Admissao.status == status)
    return [_adm_out(db, a) for a in db.scalars(stmt)]


@router.get("/admissoes/{id}")
def obter_admissao(id: int, ctx: Contexto = Depends(perm("RH_ADMISSOES", "consultar")), db: Session = Depends(get_db)):
    return _adm_out(db, _adm(db, id, ctx))


@router.post("/admissoes", status_code=201)
def criar_admissao(dados: AdmissaoIn, ctx: Contexto = Depends(perm("RH_ADMISSOES", "incluir")),
                   db: Session = Depends(get_db)):
    a = pessoas.salvar_admissao(db, ctx, dados)
    db.commit()
    return _adm_out(db, a)


@router.put("/admissoes/{id}")
def alterar_admissao(id: int, dados: AdmissaoIn, ctx: Contexto = Depends(perm("RH_ADMISSOES", "alterar")),
                     db: Session = Depends(get_db)):
    a = pessoas.salvar_admissao(db, ctx, dados, _adm(db, id, ctx))
    db.commit()
    return _adm_out(db, a)


@router.post("/admissoes/{id}/efetivar")
def efetivar_admissao(id: int, ctx: Contexto = Depends(perm("RH_ADMISSOES", "efetivar")),
                      db: Session = Depends(get_db)):
    r = pessoas.efetivar_admissao(db, ctx, _adm(db, id, ctx))
    db.commit()
    return {**_adm_out(db, r["admissao"]), "funcionario_id": r["funcionario_id"], "usuario_id": r["usuario_id"],
            "senha_provisoria": r["senha_provisoria"],
            "pos_efetivacao": r.get("pos_efetivacao")}  # claude-2 — V10 D2 (AUT-004)


@router.post("/admissoes/{id}/cancelar")
def cancelar_admissao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("RH_ADMISSOES", "cancelar")),
                      db: Session = Depends(get_db)):
    a = pessoas.cancelar_admissao(db, _adm(db, id, ctx), dados.motivo)
    db.commit()
    return _adm_out(db, a)


# ---- histórico funcional (ERP-0202), organograma, painel e auditoria ------------------------------

@router.get("/funcionarios/{id}/historico-funcional")
def historico_funcional(id: int, ctx: Contexto = Depends(perm("RH_MOVIMENTACOES", "consultar")),
                        db: Session = Depends(get_db)):
    return pessoas.historico_funcional(db, funcionario_do_escopo(db, id, ctx))


class OrganogramaIn(BaseModel):
    pai_id: int | None = None
    responsavel_id: int | None = None


@router.get("/organograma")
def organograma(ctx: Contexto = Depends(perm("RH_REMUNERACAO", "consultar")), db: Session = Depends(get_db)):
    return pessoas.organograma(db, ctx.filiais_ids)


@router.put("/organograma/{departamento_id}")
def posicionar_departamento(departamento_id: int, dados: OrganogramaIn,
                            ctx: Contexto = Depends(perm("RH_REMUNERACAO", "alterar")), db: Session = Depends(get_db)):
    d = db.get(Departamento, departamento_id)
    if d is None:
        raise HTTPException(404, "Departamento não encontrado")
    d.pai_id, d.responsavel_id = dados.pai_id, dados.responsavel_id
    pessoas.validar_departamento(db, ctx, d)
    db.commit()
    return pessoas.organograma(db, ctx.filiais_ids)


@router.get("/painel")
def painel_rh(ano: int | None = None, mes: int | None = None, ctx: Contexto = Depends(perm("RH_PAINEL", "consultar")),
              db: Session = Depends(get_db)):
    hoje = date.today()
    ano, mes = ano or hoje.year, mes or hoje.month
    if not 1 <= mes <= 12:
        raise RegraNegocio("Mês inválido")
    return portal.painel(db, ctx.filiais_ids, ano, mes)


@router.get("/auditoria-trabalhista")
def auditoria_trabalhista(ctx: Contexto = Depends(perm("RH_AUDITORIA", "consultar")), db: Session = Depends(get_db)):
    return portal.auditoria(db, ctx.filiais_ids)


# ---- integração folha → contas a pagar ---------------------------------------------------------

class IntegracaoIn(BaseModel):
    parceiro_salarios_id: int
    parceiro_inss_id: int
    parceiro_fgts_id: int
    parceiro_irrf_id: int
    natureza_id: int | None = None
    dia_vencimento_guias: int = Field(default=20, ge=1, le=28)
    titulo_por_funcionario: bool = True


@router.get("/integracao")
def obter_integracao(ctx: Contexto = Depends(perm("RH_INTEGRACAO", "consultar")), db: Session = Depends(get_db)):
    return serial(db.scalar(select(IntegracaoFolha).where(IntegracaoFolha.coligada_id == ctx.coligada.id)))


@router.put("/integracao")
def salvar_integracao(dados: IntegracaoIn, ctx: Contexto = Depends(perm("RH_INTEGRACAO", "alterar")),
                      db: Session = Depends(get_db)):
    from app.modules.folha import dp
    i = dp.salvar_integracao(db, ctx.coligada.id, dados)
    db.commit()
    return serial(i)
