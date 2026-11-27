from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import Money, OrmModel, RegraNegocio, cpf_valido, pis_valido, so_digitos
from app.crud import crud_router
from app.database import get_db
from app.modules.core.models import Filial
from app.modules.seguranca.service import Contexto, get_ctx, get_filial, perm, perm_rotas
from app.modules.folha import dp, esocial, pessoas, service, governanca
from app.modules.folha.models import (
    Cargo, Departamento, EventoFolha, FaixaINSS, FaixaIRRF, Feriado, Ferias, Folha, Funcionario, Holerite,
    LancamentoFolha, ParametroFolha, Rescisao,
    MovimentacaoFuncionario, IdentidadeFuncionario, EventoControleFolha,
)

router = APIRouter(prefix="/folha", tags=["RH / Folha"], dependencies=[Depends(perm_rotas({
    "/folha/departamentos": "RH_CADASTROS", "/folha/cargos": "RH_CADASTROS", "/folha/feriados": "RH_CADASTROS",
    "/folha/eventos": "RH_CADASTROS", "/folha/funcionarios": "RH_FUNCIONARIOS", "/folha/tabelas": "RH_TABELAS",
    "/folha/lancamentos": "RH_LANCAMENTOS", "/folha/folhas": "RH_FOLHA", "/folha/ferias": "RH_FERIAS",
    "/folha/rescisoes": "RH_RESCISOES",
    "/folha/movimentacoes": "*", "/folha/identidades": "*",
}))])


# ---- Schemas ----------------------------------------------------------------

class DepartamentoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=10)
    descricao: str = Field(min_length=1, max_length=80)
    centro_custo_id: int | None = None
    pai_id: int | None = None
    responsavel_id: int | None = None


class DepartamentoOut(DepartamentoIn, OrmModel):
    id: int


class CargoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=10)
    descricao: str = Field(min_length=1, max_length=80)
    cbo: str = Field(pattern=r"^\d{6}$", description="Classificação Brasileira de Ocupações (6 dígitos)")
    piso_salarial: Money = Field(default=Decimal(0), ge=0)


class CargoOut(CargoIn, OrmModel):
    id: int


class EventoIn(BaseModel):
    codigo: str = Field(pattern=r"^\d{3,4}$")
    descricao: str = Field(min_length=2, max_length=80)
    tipo: Literal["PROVENTO", "DESCONTO", "INFORMATIVO"]
    forma: Literal["VALOR", "HORA", "DIA", "PERCENTUAL"] = "VALOR"
    fator: Money = Field(default=Decimal(1), gt=0)
    incide_inss: bool = True
    incide_irrf: bool = True
    incide_fgts: bool = True
    incide_dsr: bool = False


class EventoOut(EventoIn, OrmModel):
    id: int
    sistema: bool


class FuncionarioIn(BaseModel):
    matricula: str = Field(min_length=1, max_length=10)
    nome: str = Field(min_length=3, max_length=120)
    cpf: str
    pis: str
    data_nascimento: date
    sexo: Literal["M", "F"]
    data_admissao: date
    tipo_contrato: Literal["INDETERMINADO", "EXPERIENCIA", "APRENDIZ"] = "INDETERMINADO"
    data_fim_experiencia: date | None = None
    cargo_id: int
    departamento_id: int
    tipo_salario: Literal["MENSALISTA", "HORISTA"] = "MENSALISTA"
    salario: Money = Field(gt=0)
    horas_mensais: int = Field(default=220, ge=1, le=220)
    dependentes_irrf: int = Field(default=0, ge=0, le=30)
    vale_transporte: Money = Field(default=Decimal(0), ge=0)
    percentual_adiantamento: Money = Field(default=Decimal(0), ge=0, le=100)
    insalubridade_grau: Literal[0, 10, 20, 40] = 0
    periculosidade: bool = False
    banco: str | None = Field(default=None, pattern=r"^\d{3}$")
    agencia: str | None = None
    conta: str | None = None
    saldo_fgts_anterior: Money = Field(default=Decimal(0), ge=0)
    # lane B — remuneração, sindicato, favorecido do líquido e contato
    nivel_salarial: str | None = Field(default=None, max_length=10)
    sindicato_id: int | None = None
    parceiro_id: int | None = None
    email: str | None = Field(default=None, max_length=160)
    telefone: str | None = Field(default=None, max_length=30)

    @model_validator(mode="after")
    def _validar(self):
        self.cpf, self.pis = so_digitos(self.cpf), so_digitos(self.pis)
        if not cpf_valido(self.cpf):
            raise ValueError("CPF inválido")
        if not pis_valido(self.pis):
            raise ValueError("PIS/PASEP/NIT inválido")
        if self.data_admissao > date.today().replace(year=date.today().year + 1):
            raise ValueError("Data de admissão muito distante")
        if self.tipo_contrato == "EXPERIENCIA":
            if not self.data_fim_experiencia or self.data_fim_experiencia <= self.data_admissao:
                raise ValueError("Informe o fim do contrato de experiência, posterior à admissão")
            if (self.data_fim_experiencia - self.data_admissao).days + 1 > 90:
                raise ValueError("Contrato de experiência não pode exceder 90 dias (CLT art. 445 parágrafo único)")
        else:
            self.data_fim_experiencia = None
        if self.insalubridade_grau and self.periculosidade:
            raise ValueError("Adicionais de insalubridade e periculosidade não se acumulam (CLT art. 193 §2º)")
        return self


class FuncionarioOut(FuncionarioIn, OrmModel):
    id: int
    filial_id: int
    situacao: str
    data_demissao: date | None


class LancamentoIn(BaseModel):
    funcionario_id: int
    ano: int = Field(ge=2000, le=2100)
    mes: int = Field(ge=1, le=12)
    evento_id: int
    referencia: Money = Field(default=Decimal(0), ge=0)
    valor: Money = Field(default=Decimal(0), ge=0)


class LancamentoOut(LancamentoIn, OrmModel):
    id: int


class FaixaInssIn(BaseModel):
    ate: Money = Field(gt=0)
    aliquota: Money = Field(gt=0, le=100)


class FaixaIrrfIn(BaseModel):
    ate: Money | None = None
    aliquota: Money = Field(ge=0, le=100)
    deducao: Money = Field(default=Decimal(0), ge=0)


class TabelasIn(BaseModel):
    vigencia: date
    salario_minimo: Money = Field(gt=0)
    deducao_dependente: Money = Field(ge=0)
    desconto_simplificado: Money = Field(ge=0)
    reducao_limite_isencao: Money = Decimal(0)
    reducao_limite_final: Money = Decimal(0)
    reducao_maxima: Money = Decimal(0)
    reducao_a: Decimal = Decimal(0)
    reducao_b: Decimal = Decimal(0)
    irrf_minimo_retencao: Money = Decimal(10)
    fgts_aliquota: Money = Decimal(8)
    fgts_aprendiz: Money = Decimal(2)
    inss_patronal: Money = Decimal(20)
    rat: Money = Decimal(2)
    terceiros: Money = Decimal("5.8")
    faixas_inss: list[FaixaInssIn] = Field(min_length=1)
    faixas_irrf: list[FaixaIrrfIn] = Field(min_length=1)

    @model_validator(mode="after")
    def _validar(self):
        self.vigencia = self.vigencia.replace(day=1)
        limites = [f.ate for f in self.faixas_inss]
        if limites != sorted(limites) or len(set(limites)) != len(limites):
            raise ValueError("Faixas de INSS devem ser crescentes")
        if sum(1 for f in self.faixas_irrf if f.ate is None) != 1:
            raise ValueError("A tabela de IRRF deve ter exatamente uma faixa final sem limite")
        return self


class FolhaIn(BaseModel):
    ano: int = Field(ge=2000, le=2100)
    mes: int = Field(ge=1, le=12)
    tipo: Literal["MENSAL", "ADIANTAMENTO", "DECIMO_1", "DECIMO_2", "DECIMO_COMPL"]
    data_pagamento: date | None = None


class FolhaOut(OrmModel):
    id: int
    ano: int
    mes: int
    tipo: str
    status: str
    data_pagamento: date


class HoleriteItemOut(OrmModel):
    codigo: str
    descricao: str
    tipo: str
    referencia: Money
    valor: Money


class HoleriteOut(OrmModel):
    id: int
    funcionario_id: int
    funcionario_nome: str
    matricula: str
    tipo: str
    ano: int
    mes: int
    proventos: Money
    descontos: Money
    liquido: Money
    base_inss: Money
    base_irrf: Money
    base_fgts: Money
    inss: Money
    irrf: Money
    fgts: Money
    itens: list[HoleriteItemOut]


class FeriasIn(BaseModel):
    funcionario_id: int
    inicio_gozo: date
    dias: int = Field(ge=5, le=30)
    abono_dias: int = Field(default=0, ge=0, le=10)
    faltas_periodo: int = Field(default=0, ge=0)
    data_pagamento: date | None = None
    adiantar_13: bool = False  # 1ª parcela do 13º paga com as férias


class FeriasOut(OrmModel):
    id: int
    funcionario_id: int
    aquisitivo_inicio: date
    aquisitivo_fim: date
    inicio_gozo: date
    dias: int
    abono_dias: int
    data_pagamento: date
    em_dobro: bool
    status: str
    adiantamento_13: bool = False


class RescisaoIn(BaseModel):
    funcionario_id: int
    data_desligamento: date
    tipo: Literal["SEM_JUSTA_CAUSA", "PEDIDO_DEMISSAO", "JUSTA_CAUSA", "ACORDO", "TERMINO_EXPERIENCIA",
                  "ANTECIPADA_EXPERIENCIA"]
    aviso: Literal["INDENIZADO", "TRABALHADO", "DISPENSADO", "NAO_CUMPRIDO", "NAO_SE_APLICA"] = "INDENIZADO"
    data_pagamento: date | None = None
    saldo_fgts: Money | None = Field(default=None, ge=0)
    faltas_periodo: int = Field(default=0, ge=0)


class RescisaoOut(OrmModel):
    id: int
    funcionario_id: int
    data_desligamento: date
    tipo: str
    aviso: str
    dias_aviso: int
    data_projetada: date
    data_pagamento: date
    data_limite_pagamento: date
    saldo_fgts: Money
    multa_fgts: Money


class FeriadoIn(BaseModel):
    data: date
    descricao: str = Field(min_length=2, max_length=80)


class FeriadoOut(FeriadoIn, OrmModel):
    id: int


# ---- Cadastros --------------------------------------------------------------

router.include_router(crud_router(model=Departamento, schema_in=DepartamentoIn, schema_out=DepartamentoOut,
                                  prefix="/departamentos", tag="RH / Folha", recurso="RH_CADASTROS", busca=("codigo", "descricao"),
                                  validar=pessoas.validar_departamento, grupo=True))
router.include_router(crud_router(model=Cargo, schema_in=CargoIn, schema_out=CargoOut, prefix="/cargos",
                                  tag="RH / Folha", recurso="RH_CADASTROS", busca=("codigo", "descricao", "cbo"), grupo=True))
router.include_router(crud_router(model=Feriado, schema_in=FeriadoIn, schema_out=FeriadoOut, prefix="/feriados",
                                  tag="RH / Folha", recurso="RH_CADASTROS"))


@router.get("/eventos", response_model=list[EventoOut])
def listar_eventos(db: Session = Depends(get_db)):
    return db.scalars(select(EventoFolha).order_by(EventoFolha.codigo)).all()


@router.post("/eventos", response_model=EventoOut, status_code=201)
def criar_evento(dados: EventoIn, db: Session = Depends(get_db)):
    ev = EventoFolha(**dados.model_dump(), sistema=False)
    db.add(ev)
    db.commit()
    return ev


@router.put("/eventos/{id}", response_model=EventoOut)
def atualizar_evento(id: int, dados: EventoIn, db: Session = Depends(get_db)):
    ev = db.get(EventoFolha, id)
    if ev is None:
        raise HTTPException(404, "Evento não encontrado")
    if ev.sistema:
        raise RegraNegocio("Evento de sistema não pode ser alterado")
    for campo, valor in dados.model_dump().items():
        setattr(ev, campo, valor)
    db.commit()
    return ev


def _funcionario(db: Session, id: int, filial: Filial) -> Funcionario:
    f = db.get(Funcionario, id)
    if f is None or f.filial_id != filial.id:
        raise HTTPException(404, "Funcionário não encontrado nesta filial")
    return f


def _validar_remuneracao(db: Session, f: Funcionario) -> None:
    pessoas.validar_faixa(db, f.cargo, f.nivel_salarial, f.salario_mensal, max(f.data_admissao, date.today()))
    pessoas.validar_sindicato(db, f.sindicato_id, f.salario_mensal, f.horas_mensais)
    if f.parceiro_id:
        from app.modules.cadastros.models import Parceiro
        p = db.get(Parceiro, f.parceiro_id)
        if p is None or p.cpf_cnpj != f.cpf or not p.eh_fornecedor:
            raise RegraNegocio("Favorecido do líquido deve ser o cadastro de fornecedor com o CPF do funcionário")


@router.get("/funcionarios", response_model=list[FuncionarioOut])
def listar_funcionarios(situacao: str | None = None, q: str | None = None, filial: Filial = Depends(get_filial),
                        db: Session = Depends(get_db)):
    stmt = select(Funcionario).where(Funcionario.filial_id == filial.id).order_by(Funcionario.nome)
    if situacao:
        stmt = stmt.where(Funcionario.situacao == situacao)
    if q:
        stmt = stmt.where(Funcionario.nome.ilike(f"%{q}%") | Funcionario.matricula.ilike(f"%{q}%"))
    return db.scalars(stmt).all()


@router.post("/funcionarios", response_model=FuncionarioOut, status_code=201)
def criar_funcionario(dados: FuncionarioIn, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    f = Funcionario(filial_id=filial.id, **dados.model_dump())
    f.cargo = db.get(Cargo, dados.cargo_id)
    if f.cargo is None or db.get(Departamento, dados.departamento_id) is None:
        raise RegraNegocio("Cargo ou departamento inválido")
    service.validar_funcionario(db, f)
    _validar_remuneracao(db, f)
    db.add(f)
    db.flush()
    esocial.admissao(db, f, "CADASTRO", f.id)
    db.commit()
    return f


@router.put("/funcionarios/{id}", response_model=FuncionarioOut)
def atualizar_funcionario(id: int, dados: FuncionarioIn, filial: Filial = Depends(get_filial),
                          db: Session = Depends(get_db)):
    f = _funcionario(db, id, filial)
    if f.situacao != "ATIVO":
        raise RegraNegocio("Funcionário desligado não pode ser alterado")
    if any(getattr(dados, campo) != getattr(f, campo) for campo in governanca.CAMPOS_CONTRATUAIS
           if campo != "filial_id"):
        raise RegraNegocio("Alterações contratuais exigem uma movimentação funcional com vigência e aprovação")
    if dados.salario < f.salario and dados.tipo_salario == f.tipo_salario:
        raise RegraNegocio("Redução salarial é vedada (CF art. 7º VI), salvo acordo coletivo")
    with db.no_autoflush:
        for campo, valor in dados.model_dump().items():
            setattr(f, campo, valor)
        f.cargo = db.get(Cargo, dados.cargo_id)
        service.validar_funcionario(db, f)
        _validar_remuneracao(db, f)
    db.commit()
    return f


@router.get("/funcionarios/{id}/periodos-ferias")
def periodos_ferias(id: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    f = _funcionario(db, id, filial)
    return [{k: v for k, v in p.items() if k != "gozos"} for p in service.periodos_aquisitivos(db, f, date.today())]


# ---- Tabelas legais ---------------------------------------------------------

@router.get("/tabelas")
def tabelas(db: Session = Depends(get_db)):
    res = []
    for p in db.scalars(select(ParametroFolha).order_by(ParametroFolha.vigencia.desc())):
        res.append({
            "vigencia": p.vigencia, "salario_minimo": float(p.salario_minimo),
            "deducao_dependente": float(p.deducao_dependente), "desconto_simplificado": float(p.desconto_simplificado),
            "reducao_limite_isencao": float(p.reducao_limite_isencao),
            "reducao_limite_final": float(p.reducao_limite_final), "reducao_maxima": float(p.reducao_maxima),
            "fgts_aliquota": float(p.fgts_aliquota),
            "faixas_inss": [{"ate": float(f.ate), "aliquota": float(f.aliquota)} for f in db.scalars(
                select(FaixaINSS).where(FaixaINSS.vigencia == p.vigencia).order_by(FaixaINSS.ate))],
            "faixas_irrf": [{"ate": float(f.ate) if f.ate is not None else None, "aliquota": float(f.aliquota),
                             "deducao": float(f.deducao)} for f in db.scalars(
                select(FaixaIRRF).where(FaixaIRRF.vigencia == p.vigencia))],
        })
    return res


@router.put("/tabelas")
def salvar_tabelas(dados: TabelasIn, db: Session = Depends(get_db)):
    db.execute(FaixaINSS.__table__.delete().where(FaixaINSS.vigencia == dados.vigencia))
    db.execute(FaixaIRRF.__table__.delete().where(FaixaIRRF.vigencia == dados.vigencia))
    par = db.scalar(select(ParametroFolha).where(ParametroFolha.vigencia == dados.vigencia)) or ParametroFolha()
    for campo, valor in dados.model_dump(exclude={"faixas_inss", "faixas_irrf"}).items():
        setattr(par, campo, valor)
    db.add(par)
    db.add_all(FaixaINSS(vigencia=dados.vigencia, **f.model_dump()) for f in dados.faixas_inss)
    db.add_all(FaixaIRRF(vigencia=dados.vigencia, **f.model_dump()) for f in dados.faixas_irrf)
    db.commit()
    return {"ok": True}


# ---- Lançamentos variáveis --------------------------------------------------

@router.get("/lancamentos", response_model=list[LancamentoOut])
def listar_lancamentos(ano: int, mes: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    return db.scalars(select(LancamentoFolha).join(Funcionario).where(
        Funcionario.filial_id == filial.id, LancamentoFolha.ano == ano, LancamentoFolha.mes == mes)).all()


def _validar_lancamento(db: Session, dados: LancamentoIn, filial: Filial) -> None:
    _funcionario(db, dados.funcionario_id, filial)
    ev = db.get(EventoFolha, dados.evento_id)
    if ev is None or ev.sistema:
        raise RegraNegocio("Evento inválido ou calculado automaticamente")
    if ev.forma == "VALOR" and not dados.valor:
        raise RegraNegocio("Informe o valor")
    if ev.forma != "VALOR" and not dados.referencia:
        raise RegraNegocio("Informe a referência (horas, dias ou percentual)")
    fechada = db.scalar(select(Folha).where(Folha.filial_id == filial.id, Folha.ano == dados.ano,
                                            Folha.mes == dados.mes, Folha.tipo == "MENSAL", Folha.status == "FECHADA"))
    if fechada:
        raise RegraNegocio("Folha da competência já fechada")


@router.post("/lancamentos", response_model=LancamentoOut, status_code=201)
def criar_lancamento(dados: LancamentoIn, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    _validar_lancamento(db, dados, filial)
    lanc = LancamentoFolha(**dados.model_dump())
    db.add(lanc)
    db.commit()
    return lanc


@router.delete("/lancamentos/{id}", status_code=204)
def excluir_lancamento(id: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    lanc = db.get(LancamentoFolha, id)
    if lanc is None:
        raise HTTPException(404, "Lançamento não encontrado")
    _validar_lancamento(db, LancamentoIn(funcionario_id=lanc.funcionario_id, ano=lanc.ano, mes=lanc.mes,
                                         evento_id=lanc.evento_id, referencia=lanc.referencia or 1,
                                         valor=lanc.valor or 1), filial)
    db.delete(lanc)
    db.commit()


# ---- Cálculos ---------------------------------------------------------------

def _folha(db: Session, id: int, filial: Filial) -> Folha:
    folha = db.get(Folha, id)
    if folha is None or folha.filial_id != filial.id:
        raise HTTPException(404, "Folha não encontrada")
    return folha


@router.get("/folhas", response_model=list[FolhaOut])
def listar_folhas(filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    return db.scalars(select(Folha).where(Folha.filial_id == filial.id)
                      .order_by(Folha.ano.desc(), Folha.mes.desc(), Folha.tipo)).all()


@router.post("/folhas", response_model=FolhaOut)
def calcular_folha(dados: FolhaIn, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    folha = service.calcular_folha(db, filial, dados.ano, dados.mes, dados.tipo, dados.data_pagamento)
    db.commit()
    return folha


@router.get("/folhas/{id}/resumo")
def resumo_folha(id: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    return service.resumo(db, _folha(db, id, filial))


@router.get("/folhas/{id}/holerites", response_model=list[HoleriteOut])
def holerites(id: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    _folha(db, id, filial)
    return db.scalars(select(Holerite).where(Holerite.folha_id == id)).all()


@router.post("/folhas/{id}/fechar", response_model=FolhaOut)
def fechar(id: int, filial: Filial = Depends(get_filial), ctx: Contexto = Depends(get_ctx),
           db: Session = Depends(get_db)):
    folha = service.fechar_folha(db, _folha(db, id, filial))
    db.add(EventoControleFolha(folha_id=folha.id, usuario_id=ctx.usuario.id,
                              acao="FECHAMENTO", motivo="Conferência e fechamento da folha"))
    # folha fechada → títulos a pagar (líquido e guias) e eventos periódicos do eSocial
    dp.gerar_titulos_folha(db, folha)
    if folha.tipo in ("MENSAL", "DECIMO_2", "DECIMO_COMPL"):
        for h in db.scalars(select(Holerite).where(Holerite.folha_id == folha.id)):
            esocial.remuneracao(db, folha, h, db.get(Funcionario, h.funcionario_id))
        esocial.fechamento(db, folha)
    db.commit()
    return folha


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=10, max_length=2000)

    @model_validator(mode="after")
    def _motivo(self):
        self.motivo = self.motivo.strip()
        if len(self.motivo) < 10:
            raise ValueError("Informe uma justificativa com ao menos 10 caracteres")
        return self


@router.post("/folhas/{id}/reabrir", response_model=FolhaOut)
def reabrir(id: int, dados: MotivoIn, filial: Filial = Depends(get_filial),
            ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    folha = _folha(db, id, filial)
    dp.cancelar_titulos_folha(db, folha)  # título já pago impede a reabertura
    from app.modules.folha.rh_models import EventoESocial
    fechado = db.scalar(select(EventoESocial).where(EventoESocial.origem == "FOLHA", EventoESocial.origem_id == folha.id,
                                                    EventoESocial.tipo == "S-1299")
                        .order_by(EventoESocial.id.desc()).limit(1))
    if fechado is not None and fechado.status in ("ENVIADO", "PROCESSADO"):
        esocial.fechamento(db, folha, reabertura=True)
    else:
        esocial.cancelar_pendentes_da_origem(db, "FOLHA", folha.id)
    folha = service.reabrir_folha(db, folha)
    db.add(EventoControleFolha(folha_id=folha.id, usuario_id=ctx.usuario.id,
                              acao="REABERTURA", motivo=dados.motivo))
    db.commit()
    return folha


@router.get("/folhas/{id}/historico")
def historico_folha(id: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    _folha(db, id, filial)
    return db.scalars(select(EventoControleFolha).where(EventoControleFolha.folha_id == id)
                      .order_by(EventoControleFolha.id)).all()


@router.get("/ferias", response_model=list[FeriasOut])
def listar_ferias(filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    return db.scalars(select(Ferias).join(Funcionario).where(Funcionario.filial_id == filial.id)
                      .order_by(Ferias.inicio_gozo.desc())).all()


@router.post("/ferias", response_model=FeriasOut, status_code=201)
def calcular_ferias(dados: FeriasIn, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    f = _funcionario(db, dados.funcionario_id, filial)
    ferias = service.calcular_ferias(db, f, dados.inicio_gozo, dados.dias, dados.abono_dias, dados.faltas_periodo,
                                     dados.data_pagamento, dados.adiantar_13)
    db.commit()
    return ferias


@router.get("/ferias/{id}/recibo", response_model=HoleriteOut)
def recibo_ferias(id: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    h = db.scalar(select(Holerite).join(Funcionario).where(Holerite.ferias_id == id,
                                                         Funcionario.filial_id == filial.id))
    if h is None:
        raise HTTPException(404, "Recibo não encontrado")
    return h


@router.post("/ferias/{id}/cancelar", response_model=FeriasOut)
def cancelar_ferias(id: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    ferias = db.scalar(select(Ferias).join(Funcionario).where(Ferias.id == id,
                                                            Funcionario.filial_id == filial.id))
    if ferias is None or ferias.status != "CALCULADA":
        raise HTTPException(404, "Férias não encontradas")
    service.cancelar_ferias(db, ferias)
    db.commit()
    return ferias


@router.get("/rescisoes", response_model=list[RescisaoOut])
def listar_rescisoes(filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    return db.scalars(select(Rescisao).join(Funcionario).where(Funcionario.filial_id == filial.id)
                      .order_by(Rescisao.data_desligamento.desc())).all()


@router.post("/rescisoes", response_model=RescisaoOut, status_code=201)
def calcular_rescisao(dados: RescisaoIn, filial: Filial = Depends(get_filial),
                      ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    f = _funcionario(db, dados.funcionario_id, filial)
    resc = service.calcular_rescisao(db, f, dados.data_desligamento, dados.tipo, dados.aviso,
                                     dados.data_pagamento or dados.data_desligamento, dados.saldo_fgts,
                                     dados.faltas_periodo)
    governanca.revogar_identidade(db, f.id, ctx.usuario.id, f"Desligamento em {dados.data_desligamento}")
    esocial.desligamento(db, f, resc)
    db.commit()
    return resc


@router.get("/rescisoes/{id}/recibo", response_model=HoleriteOut)
def recibo_rescisao(id: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    h = db.scalar(select(Holerite).join(Funcionario).where(Holerite.rescisao_id == id,
                                                         Funcionario.filial_id == filial.id))
    if h is None:
        raise HTTPException(404, "Recibo não encontrado")
    return h


@router.delete("/rescisoes/{id}", status_code=204)
def estornar_rescisao(id: int, filial: Filial = Depends(get_filial), db: Session = Depends(get_db)):
    resc = db.scalar(select(Rescisao).join(Funcionario).where(Rescisao.id == id,
                                                            Funcionario.filial_id == filial.id))
    if resc is None:
        raise HTTPException(404, "Rescisão não encontrada")
    from app.modules.folha.rh_models import EventoESocial
    if db.scalar(select(EventoESocial.id).where(EventoESocial.origem == "RESCISAO", EventoESocial.origem_id == resc.id,
                                                EventoESocial.status.in_(("ENVIADO", "PROCESSADO")))):
        raise RegraNegocio("Desligamento já enviado ao eSocial: registre a exclusão (S-3000) antes de estornar")
    esocial.cancelar_pendentes_da_origem(db, "RESCISAO", resc.id)
    service.estornar_rescisao(db, resc)
    db.commit()


# lane B — aprovações e identidade do colaborador.
class MovimentacaoIn(MotivoIn):
    funcionario_id: int
    tipo: Literal["TRANSFERENCIA", "PROMOCAO", "SALARIO"]
    vigencia: date
    filial_destino_id: int
    cargo_id: int
    departamento_id: int
    salario: Money = Field(gt=0)


class IdentidadeIn(MotivoIn):
    funcionario_id: int
    usuario_id: int


@router.get("/movimentacoes")
def listar_movimentacoes(ctx: Contexto = Depends(perm("RH_MOVIMENTACOES", "consultar")),
                         db: Session = Depends(get_db)):
    filial_id = ctx.exigir_filial().id
    # Histórico visível na lotação de origem e na lotação atual do funcionário.
    return db.scalars(select(MovimentacaoFuncionario).join(Funcionario).where(
        (MovimentacaoFuncionario.filial_origem_id == filial_id) | (Funcionario.filial_id == filial_id))
        .order_by(MovimentacaoFuncionario.id.desc())).all()


@router.get("/movimentacoes/{id}")
def obter_movimentacao(id: int, ctx: Contexto = Depends(perm("RH_MOVIMENTACOES", "consultar")),
                       db: Session = Depends(get_db)):
    return governanca.movimento(db, id, ctx)


@router.post("/movimentacoes", status_code=201)
def criar_movimentacao(dados: MovimentacaoIn,
                       ctx: Contexto = Depends(perm("RH_MOVIMENTACOES", "incluir")), db: Session = Depends(get_db)):
    m = governanca.salvar_movimento(db, dados, ctx)
    db.commit()
    return m


@router.put("/movimentacoes/{id}")
def alterar_movimentacao(id: int, dados: MovimentacaoIn,
                         ctx: Contexto = Depends(perm("RH_MOVIMENTACOES", "alterar")), db: Session = Depends(get_db)):
    m = governanca.salvar_movimento(db, dados, ctx, governanca.movimento(db, id, ctx))
    db.commit()
    return m


@router.post("/movimentacoes/{id}/aprovar")
def aprovar_movimentacao(id: int, ctx: Contexto = Depends(perm("RH_MOVIMENTACOES", "aprovar")),
                         db: Session = Depends(get_db)):
    m = governanca.aprovar_movimento(db, governanca.movimento(db, id, ctx), ctx)
    db.commit()
    return m


@router.post("/movimentacoes/{id}/executar")
def aplicar_movimentacao(id: int, ctx: Contexto = Depends(perm("RH_MOVIMENTACOES", "executar")),
                         db: Session = Depends(get_db)):
    m = governanca.aplicar_movimento(db, governanca.movimento(db, id, ctx), ctx)
    db.commit()
    return m


@router.post("/movimentacoes/{id}/cancelar")
def cancelar_movimentacao(id: int, dados: MotivoIn,
                          ctx: Contexto = Depends(perm("RH_MOVIMENTACOES", "cancelar")), db: Session = Depends(get_db)):
    m = governanca.movimento(db, id, ctx)
    if m.status not in ("RASCUNHO", "APROVADA"):
        raise RegraNegocio("Movimentação aplicada ou cancelada não pode ser cancelada")
    m.status, m.cancelado_por_id, m.cancelamento_motivo = "CANCELADA", ctx.usuario.id, dados.motivo
    db.commit()
    return m


@router.get("/identidades")
def listar_identidades(ctx: Contexto = Depends(perm("RH_IDENTIDADES", "consultar")), db: Session = Depends(get_db)):
    from app.modules.core.models import Usuario
    rows = db.execute(select(IdentidadeFuncionario, Funcionario, Usuario).join(
        Funcionario, Funcionario.id == IdentidadeFuncionario.funcionario_id).join(
        Usuario, Usuario.id == IdentidadeFuncionario.usuario_id).where(Funcionario.filial_id == ctx.exigir_filial().id))
    return [{**{c.key: getattr(v, c.key) for c in v.__table__.columns},
             "funcionario_nome": f.nome, "usuario_nome": u.nome, "usuario_email": u.email,
             "usuario_ativo": u.ativo} for v, f, u in rows]


@router.get("/identidades/usuarios")
def usuarios_vinculaveis(ctx: Contexto = Depends(perm("RH_IDENTIDADES", "incluir")), db: Session = Depends(get_db)):
    from app.modules.core.models import Usuario
    from app.modules.seguranca.models import UsuarioAcesso
    ctx.exigir("SEG_USUARIOS", "alterar")
    users = db.scalars(select(Usuario).where(Usuario.ativo, Usuario.admin.is_(False), Usuario.id.in_(
        select(UsuarioAcesso.usuario_id).where(UsuarioAcesso.coligada_id == ctx.coligada.id))))
    return [{"id": u.id, "nome": u.nome, "email": u.email} for u in users]


@router.post("/identidades", status_code=201)
def criar_identidade(dados: IdentidadeIn, ctx: Contexto = Depends(perm("RH_IDENTIDADES", "incluir")),
                     db: Session = Depends(get_db)):
    v = governanca.vincular_identidade(db, dados, ctx)
    db.commit()
    return v


@router.post("/identidades/{id}/revogar")
def revogar_identidade(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("RH_IDENTIDADES", "revogar")),
                       db: Session = Depends(get_db)):
    ctx.exigir("SEG_USUARIOS", "alterar")
    v = db.get(IdentidadeFuncionario, id)
    if v is None:
        raise HTTPException(404, "Vínculo não encontrado")
    governanca.funcionario(db, v.funcionario_id, ctx)
    v = governanca.revogar_identidade(db, v.funcionario_id, ctx.usuario.id, dados.motivo)
    db.commit()
    return v
