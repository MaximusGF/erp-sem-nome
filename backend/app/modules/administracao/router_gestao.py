"""Rotas de gestão técnica: versões (releases), parâmetros de integração, homologação com dados fictícios,
ITSM leve (itens de configuração, incidentes de TI, problemas e mudanças com aprovação) e extensões/licenças."""
import hashlib
import json
import re
from datetime import date, datetime, timedelta
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.administracao import service as adm
from app.modules.administracao.models import (
    CasoTeste, Extensao, IncidenteTI, ItemConfiguracao, ItemRelease, Mudanca, ParametroIntegracao, Problema, Release,
    RoteamentoIntegracao, SuiteTeste,
)
from app.modules.administracao.router import AMBIENTES, MotivoIn, _nomes, _obter, serial
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/administracao", tags=["Administração técnica"])
# transporte HTTP do teste de conectividade; os testes trocam por httpx.MockTransport
TRANSPORTE: httpx.BaseTransport | None = None


# ======================================================================================================
# Gerenciamento de versões (ERP-0377)
# ======================================================================================================

class ItemReleaseIn(BaseModel):
    item: str = Field(min_length=3, max_length=200)
    ticket: str | None = Field(default=None, max_length=40)
    tipo: Literal["FUNCAO", "CORRECAO", "MIGRACAO", "SEGURANCA", "CONFIG"]
    status: Literal["PRONTO", "PENDENTE", "REMOVIDO"] = "PRONTO"


class ReleaseIn(BaseModel):
    release: str = Field(pattern=r"^\d+\.\d+\.\d+([-+][\w.]+)?$")
    commit_hash: str = Field(pattern=r"^[0-9a-f]{7,40}$")
    ambiente_destino: AMBIENTES
    data_implantacao: datetime | None = None
    checklist_migracao: str | None = None
    plano_rollback: str | None = None
    responsavel_aprovacao_id: int | None = None
    observacao: str | None = None
    mudancas: list[ItemReleaseIn] = []


def _release_out(db: Session, r: Release) -> dict:
    nomes = _nomes(db)
    d = serial(r, "mudancas")
    d.update(solicitante=nomes.get(r.solicitante_id), responsavel_aprovacao=nomes.get(r.responsavel_aprovacao_id))
    return d


@router.get("/versoes")
def listar_releases(ambiente: str | None = None, ctx: Contexto = Depends(perm("ADM_VERSOES", "consultar")),
                    db: Session = Depends(get_db)):
    stmt = select(Release).order_by(Release.id.desc())
    if ambiente:
        stmt = stmt.where(Release.ambiente_destino == ambiente)
    return [_release_out(db, r) for r in db.scalars(stmt)]


@router.get("/versoes/{id}")
def obter_release(id: int, ctx: Contexto = Depends(perm("ADM_VERSOES", "consultar")), db: Session = Depends(get_db)):
    return _release_out(db, _obter(db, Release, id, "Release"))


def _salvar_release(db: Session, ctx: Contexto, dados: ReleaseIn, r: Release | None) -> dict:
    if db.scalar(select(Release.id).where(Release.release == dados.release,
                                          Release.ambiente_destino == dados.ambiente_destino,
                                          Release.id != (r.id if r else 0))):
        raise RegraNegocio(f"Release {dados.release} já registrada para {dados.ambiente_destino}")
    if r is None:
        r = Release(status="PLANEJADA", solicitante_id=ctx.usuario.id)
        db.add(r)
    elif r.status != "PLANEJADA":
        raise RegraNegocio("Somente release planejada pode ser alterada")
    for k, v in dados.model_dump(exclude={"mudancas"}).items():
        setattr(r, k, v)
    if r.data_implantacao:
        r.data_implantacao = r.data_implantacao.replace(tzinfo=None)
    r.mudancas.clear()
    db.flush()
    r.mudancas.extend(ItemRelease(**m.model_dump()) for m in dados.mudancas)
    db.commit()
    db.refresh(r)
    return _release_out(db, r)


@router.post("/versoes", status_code=201)
def criar_release(dados: ReleaseIn, ctx: Contexto = Depends(perm("ADM_VERSOES", "incluir")),
                  db: Session = Depends(get_db)):
    return _salvar_release(db, ctx, dados, None)


@router.put("/versoes/{id}")
def alterar_release(id: int, dados: ReleaseIn, ctx: Contexto = Depends(perm("ADM_VERSOES", "alterar")),
                    db: Session = Depends(get_db)):
    return _salvar_release(db, ctx, dados, _obter(db, Release, id, "Release"))


@router.post("/versoes/{id}/aprovar")
def aprovar_release(id: int, ctx: Contexto = Depends(perm("ADM_VERSOES", "aprovar")), db: Session = Depends(get_db)):
    r = _obter(db, Release, id, "Release")
    if r.status != "PLANEJADA":
        raise RegraNegocio("Somente release planejada pode ser aprovada")
    if ctx.usuario.id == r.solicitante_id:
        raise RegraNegocio("Quem registra a release não pode aprová-la (segregação)")
    if not r.mudancas:
        raise RegraNegocio("Release sem itens de mudança")
    if any(m.tipo == "MIGRACAO" and m.status != "REMOVIDO" for m in r.mudancas) and not (
            r.checklist_migracao and r.checklist_migracao.strip()):
        raise RegraNegocio("Release com migração de banco exige checklist de migração")
    if r.ambiente_destino == "PRODUCAO":
        if not (r.plano_rollback and len(r.plano_rollback.strip()) >= 10):
            raise RegraNegocio("Implantação em produção exige plano de rollback")
        if not db.scalar(select(Release.id).where(Release.release == r.release,
                                                  Release.ambiente_destino == "HOMOLOGACAO",
                                                  Release.status == "IMPLANTADA")):
            raise RegraNegocio(f"A release {r.release} precisa estar implantada em homologação antes da produção")
    r.status, r.responsavel_aprovacao_id, r.aprovado_em = "APROVADA", ctx.usuario.id, datetime.now()
    db.commit()
    return _release_out(db, r)


@router.post("/versoes/{id}/implantar")
def implantar_release(id: int, ctx: Contexto = Depends(perm("ADM_VERSOES", "implantar")),
                      db: Session = Depends(get_db)):
    r = _obter(db, Release, id, "Release")
    if r.status != "APROVADA":
        raise RegraNegocio("Somente release aprovada pode ser implantada")
    pendentes = [m.item for m in r.mudancas if m.status == "PENDENTE"]
    if pendentes:
        raise RegraNegocio(f"Itens pendentes: {', '.join(pendentes)}; conclua ou remova antes de implantar")
    r.status, r.implantado_em = "IMPLANTADA", datetime.now()
    db.commit()
    return _release_out(db, r)


@router.post("/versoes/{id}/reverter")
def reverter_release(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("ADM_VERSOES", "reverter")),
                     db: Session = Depends(get_db)):
    r = _obter(db, Release, id, "Release")
    if r.status != "IMPLANTADA":
        raise RegraNegocio("Somente release implantada pode ser revertida")
    r.status, r.observacao = "REVERTIDA", f"{r.observacao or ''}\nRevertida: {dados.motivo}".strip()
    db.commit()
    return _release_out(db, r)


@router.post("/versoes/{id}/cancelar")
def cancelar_release(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("ADM_VERSOES", "cancelar")),
                     db: Session = Depends(get_db)):
    r = _obter(db, Release, id, "Release")
    if r.status not in ("PLANEJADA", "APROVADA"):
        raise RegraNegocio("Release implantada não pode ser cancelada; use reverter")
    r.status, r.observacao = "CANCELADA", f"{r.observacao or ''}\nCancelada: {dados.motivo}".strip()
    db.commit()
    return _release_out(db, r)


# ======================================================================================================
# Parâmetros de integração (ERP-0380)
# ======================================================================================================

class RoteamentoIn(BaseModel):
    evento: str = Field(min_length=3, max_length=60)
    destino: str = Field(min_length=3, max_length=200)
    versao: str = Field(default="v1", pattern=r"^v\d+$")


class ParametroIntegracaoIn(BaseModel):
    sistema: str = Field(min_length=2, max_length=60)
    sistema_externo_id: int | None = None
    endpoint: str = Field(max_length=300)
    timeout: int = Field(default=30, ge=1, le=300)
    retry_max: int = Field(default=3, ge=0, le=10)
    retry_backoff_segundos: int = Field(default=30, ge=1, le=3600)
    limite_rate: int = Field(default=60, ge=1, le=100000)
    cofre_credencial: str | None = None
    ambiente: AMBIENTES = "PRODUCAO"
    monitor_alerta: str | None = Field(default=None, max_length=200)
    roteamentos: list[RoteamentoIn] = []


def _validar_parametro(db: Session, dados: ParametroIntegracaoIn, id_atual: int = 0) -> dict:
    if not re.match(r"^https?://[\w.-]+(:\d+)?(/\S*)?$", dados.endpoint):
        raise RegraNegocio("Endpoint inválido: informe a URL completa (https://...)")
    if dados.ambiente == "PRODUCAO" and not dados.endpoint.startswith("https://"):
        raise RegraNegocio("Em produção o endpoint deve usar HTTPS")
    from app.modules.seguranca.destinos import exigir_url_permitida
    exigir_url_permitida(dados.endpoint, "Endpoint")  # pentest PT04: sem loopback, metadados e rede interna não liberada
    if db.scalar(select(ParametroIntegracao.id).where(ParametroIntegracao.sistema == dados.sistema,
                                                      ParametroIntegracao.ambiente == dados.ambiente,
                                                      ParametroIntegracao.id != id_atual)):
        raise RegraNegocio(f"Já há parâmetros de {dados.sistema} para {dados.ambiente}")
    if dados.sistema_externo_id:
        from app.modules.integracoes.models import SistemaExterno
        if db.get(SistemaExterno, dados.sistema_externo_id) is None:
            raise RegraNegocio("Sistema externo não cadastrado em Integrações")
    d = dados.model_dump(exclude={"roteamentos"})
    if dados.cofre_credencial:
        from app.modules.seguranca.governanca import validar_referencia_cofre
        d["cofre_credencial"] = validar_referencia_cofre(dados.cofre_credencial)
    eventos = [r.evento for r in dados.roteamentos]
    if len(eventos) != len(set(eventos)):
        raise RegraNegocio("Evento roteado mais de uma vez")
    return d


@router.get("/parametros-integracao")
def listar_parametros(ctx: Contexto = Depends(perm("ADM_INTEGRACAO", "consultar")), db: Session = Depends(get_db)):
    return [serial(p, "roteamentos") for p in db.scalars(select(ParametroIntegracao).order_by(
        ParametroIntegracao.sistema, ParametroIntegracao.ambiente))]


@router.get("/parametros-integracao/{id}")
def obter_parametro(id: int, ctx: Contexto = Depends(perm("ADM_INTEGRACAO", "consultar")),
                    db: Session = Depends(get_db)):
    return serial(_obter(db, ParametroIntegracao, id, "Parâmetro"), "roteamentos")


def _salvar_parametro(db: Session, dados: ParametroIntegracaoIn, p: ParametroIntegracao | None) -> dict:
    d = _validar_parametro(db, dados, p.id if p else 0)
    if p is None:
        p = ParametroIntegracao(status="RASCUNHO")
        db.add(p)
    elif p.endpoint != dados.endpoint and p.status == "ATIVO":
        p.status = "RASCUNHO"  # endpoint novo precisa de novo teste antes de voltar a operar
    for k, v in d.items():
        setattr(p, k, v)
    p.roteamentos.clear()
    db.flush()
    p.roteamentos.extend(RoteamentoIntegracao(**r.model_dump()) for r in dados.roteamentos)
    db.commit()
    db.refresh(p)
    return serial(p, "roteamentos")


@router.post("/parametros-integracao", status_code=201)
def criar_parametro(dados: ParametroIntegracaoIn, ctx: Contexto = Depends(perm("ADM_INTEGRACAO", "incluir")),
                    db: Session = Depends(get_db)):
    return _salvar_parametro(db, dados, None)


@router.put("/parametros-integracao/{id}")
def alterar_parametro(id: int, dados: ParametroIntegracaoIn,
                      ctx: Contexto = Depends(perm("ADM_INTEGRACAO", "alterar")), db: Session = Depends(get_db)):
    return _salvar_parametro(db, dados, _obter(db, ParametroIntegracao, id, "Parâmetro"))


@router.post("/parametros-integracao/{id}/testar")
def testar_parametro(id: int, ctx: Contexto = Depends(perm("ADM_INTEGRACAO", "testar")), db: Session = Depends(get_db)):
    p = _obter(db, ParametroIntegracao, id, "Parâmetro")
    from app.modules.seguranca.destinos import exigir_url_permitida
    exigir_url_permitida(p.endpoint, "Endpoint")  # de novo na hora: cadastro antigo ou DNS podem ter mudado
    inicio = datetime.now()
    try:
        cliente = httpx.Client(transport=TRANSPORTE, timeout=p.timeout) if TRANSPORTE else httpx.Client(
            timeout=p.timeout)
        with cliente:
            r = cliente.get(p.endpoint)
        ms = int((datetime.now() - inicio).total_seconds() * 1000)
        ok = r.status_code < 500
        resultado = f"{'OK' if ok else 'FALHA'}: HTTP {r.status_code} em {ms} ms"
    except httpx.HTTPError as exc:
        ok, resultado = False, f"FALHA: {type(exc).__name__}: {adm.sanitizar(str(exc))}"
    p.ultimo_teste, p.ultimo_teste_resultado = datetime.now(), resultado[:300]
    db.commit()
    return {"sucesso": ok, "resultado": p.ultimo_teste_resultado, "testado_em": p.ultimo_teste}


@router.post("/parametros-integracao/{id}/ativar")
def ativar_parametro(id: int, ctx: Contexto = Depends(perm("ADM_INTEGRACAO", "ativar")), db: Session = Depends(get_db)):
    p = _obter(db, ParametroIntegracao, id, "Parâmetro")
    if p.status == "ATIVO":
        raise RegraNegocio("Parâmetro já está ativo")
    if not (p.ultimo_teste and p.ultimo_teste_resultado and p.ultimo_teste_resultado.startswith("OK")
            and datetime.now() - p.ultimo_teste <= timedelta(hours=24)):
        raise RegraNegocio("Ative somente após um teste de conectividade com sucesso nas últimas 24 horas")
    if p.ambiente == "PRODUCAO" and not p.cofre_credencial:
        raise RegraNegocio("Integração de produção exige a referência da credencial no cofre")
    p.status = "ATIVO"
    db.commit()
    return serial(p, "roteamentos")


@router.post("/parametros-integracao/{id}/inativar")
def inativar_parametro(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("ADM_INTEGRACAO", "ativar")),
                       db: Session = Depends(get_db)):
    p = _obter(db, ParametroIntegracao, id, "Parâmetro")
    if p.status != "ATIVO":
        raise RegraNegocio("Somente parâmetro ativo pode ser inativado")
    p.status, p.ultimo_teste_resultado = "INATIVO", f"inativado: {dados.motivo}"[:300]
    db.commit()
    return serial(p, "roteamentos")


# ======================================================================================================
# Homologação e dados fictícios (ERP-0383)
# ======================================================================================================

class CasoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    passos: str = Field(min_length=3)
    esperado: str = Field(min_length=3)


class SuiteIn(BaseModel):
    suite_testes: str = Field(min_length=3, max_length=120)
    ambiente: AMBIENTES = "HOMOLOGACAO"
    ambiente_isolado: bool = True
    conjunto_dados_sinteticos: str | None = None  # JSON {"clientes": 10, "fornecedores": 5}
    mascara_sensiveis: bool = True
    criterios_aceite: str = Field(min_length=5)
    versao_aplicacao: str | None = Field(default=None, max_length=20)
    responsavel_id: int | None = None
    casos: list[CasoIn] = []


def _validar_suite(dados: SuiteIn) -> None:
    if dados.ambiente == "PRODUCAO":
        raise RegraNegocio("Homologação não roda em produção: use HOMOLOGACAO ou DESENVOLVIMENTO")
    if dados.conjunto_dados_sinteticos:
        try:
            spec = json.loads(dados.conjunto_dados_sinteticos)
            assert isinstance(spec, dict)
        except (json.JSONDecodeError, AssertionError):
            raise RegraNegocio('Conjunto de dados sintéticos deve ser JSON, ex.: {"clientes": 10}')
        adm.gerar_dados_sinteticos(spec, 1, True)  # valida entidades e quantidades
    codigos = [c.codigo for c in dados.casos]
    if len(codigos) != len(set(codigos)):
        raise RegraNegocio("Código de caso repetido")


def _suite_out(s: SuiteTeste) -> dict:
    d = serial(s, "casos")
    d["resumo"] = {r: sum(1 for c in s.casos if c.resultado == r) for r in ("PENDENTE", "OK", "FALHA")}
    return d


@router.get("/homologacao")
def listar_suites(ctx: Contexto = Depends(perm("ADM_HOMOLOGACAO", "consultar")), db: Session = Depends(get_db)):
    return [_suite_out(s) for s in db.scalars(select(SuiteTeste).order_by(SuiteTeste.id.desc()))]


@router.get("/homologacao/{id}")
def obter_suite(id: int, ctx: Contexto = Depends(perm("ADM_HOMOLOGACAO", "consultar")), db: Session = Depends(get_db)):
    return _suite_out(_obter(db, SuiteTeste, id, "Suíte"))


@router.post("/homologacao", status_code=201)
def criar_suite(dados: SuiteIn, ctx: Contexto = Depends(perm("ADM_HOMOLOGACAO", "incluir")),
                db: Session = Depends(get_db)):
    _validar_suite(dados)
    s = SuiteTeste(**dados.model_dump(exclude={"casos", "versao_aplicacao"}), status="RASCUNHO",
                   versao_aplicacao=dados.versao_aplicacao or adm.versao_aplicacao())
    s.casos = [CasoTeste(**c.model_dump()) for c in dados.casos]
    db.add(s)
    db.commit()
    return _suite_out(s)


@router.put("/homologacao/{id}")
def alterar_suite(id: int, dados: SuiteIn, ctx: Contexto = Depends(perm("ADM_HOMOLOGACAO", "alterar")),
                  db: Session = Depends(get_db)):
    s = _obter(db, SuiteTeste, id, "Suíte")
    if s.status != "RASCUNHO":
        raise RegraNegocio("Somente suíte em rascunho pode ser alterada")
    _validar_suite(dados)
    for k, v in dados.model_dump(exclude={"casos"}).items():
        setattr(s, k, v)
    s.casos.clear()
    db.flush()
    s.casos.extend(CasoTeste(**c.model_dump()) for c in dados.casos)
    db.commit()
    return _suite_out(s)


@router.post("/homologacao/{id}/iniciar")
def iniciar_suite(id: int, ctx: Contexto = Depends(perm("ADM_HOMOLOGACAO", "executar")),
                  db: Session = Depends(get_db)):
    s = _obter(db, SuiteTeste, id, "Suíte")
    if s.status != "RASCUNHO":
        raise RegraNegocio("Suíte já iniciada")
    if not s.casos:
        raise RegraNegocio("Cadastre ao menos um caso de teste")
    if not s.ambiente_isolado:
        raise RegraNegocio("Execução exige ambiente isolado (sem dados reais de produção)")
    s.status = "EM_EXECUCAO"
    db.commit()
    return _suite_out(s)


class ResultadoCasoIn(BaseModel):
    realizado: str = Field(min_length=3)
    resultado: Literal["OK", "FALHA"]


@router.post("/homologacao/{id}/casos/{caso_id}/resultado")
def registrar_resultado(id: int, caso_id: int, dados: ResultadoCasoIn,
                        ctx: Contexto = Depends(perm("ADM_HOMOLOGACAO", "executar")), db: Session = Depends(get_db)):
    s = _obter(db, SuiteTeste, id, "Suíte")
    if s.status != "EM_EXECUCAO":
        raise RegraNegocio("Inicie a suíte antes de registrar resultados")
    caso = next((c for c in s.casos if c.id == caso_id), None)
    if caso is None:
        raise HTTPException(404, "Caso não encontrado")
    caso.realizado, caso.resultado = dados.realizado, dados.resultado
    db.commit()
    return _suite_out(s)


@router.post("/homologacao/{id}/concluir")
def concluir_suite(id: int, ctx: Contexto = Depends(perm("ADM_HOMOLOGACAO", "concluir")),
                   db: Session = Depends(get_db)):
    s = _obter(db, SuiteTeste, id, "Suíte")
    if s.status != "EM_EXECUCAO":
        raise RegraNegocio("Somente suíte em execução pode ser concluída")
    pendentes = [c.codigo for c in s.casos if c.resultado == "PENDENTE"]
    if pendentes:
        raise RegraNegocio(f"Casos sem resultado: {', '.join(pendentes)}")
    falhas = [c.codigo for c in s.casos if c.resultado == "FALHA"]
    s.status = "REPROVADA" if falhas else "APROVADA"
    s.resultados = (f"{len(s.casos) - len(falhas)}/{len(s.casos)} caso(s) OK"
                    + (f"; falharam: {', '.join(falhas)}" if falhas else "; critérios de aceite atendidos"))
    s.concluida_em = datetime.now()
    db.commit()
    return _suite_out(s)


class SinteticosIn(BaseModel):
    semente: int = Field(default=42, ge=0)


@router.post("/homologacao/{id}/dados-sinteticos")
def dados_sinteticos(id: int, dados: SinteticosIn, ctx: Contexto = Depends(perm("ADM_HOMOLOGACAO", "executar")),
                     db: Session = Depends(get_db)):
    s = _obter(db, SuiteTeste, id, "Suíte")
    if not s.conjunto_dados_sinteticos:
        raise RegraNegocio("Defina o conjunto de dados sintéticos da suíte")
    return {"semente": dados.semente, "mascarado": s.mascara_sensiveis,
            "dados": adm.gerar_dados_sinteticos(json.loads(s.conjunto_dados_sinteticos), dados.semente,
                                                s.mascara_sensiveis)}


# ======================================================================================================
# ITSM: itens de configuração, incidentes de TI, problemas e mudanças
# ======================================================================================================

class ItemConfiguracaoIn(BaseModel):
    codigo: str = Field(pattern=r"^[A-Z0-9][A-Z0-9_.-]{1,29}$")
    nome: str = Field(min_length=2, max_length=120)
    tipo: Literal["SERVIDOR", "BANCO", "APLICACAO", "INTEGRACAO", "CERTIFICADO", "REDE"]
    ambiente: AMBIENTES = "PRODUCAO"
    versao: str | None = Field(default=None, max_length=40)
    criticidade: Literal["BAIXA", "MEDIA", "ALTA"] = "MEDIA"
    responsavel: str | None = Field(default=None, max_length=120)
    dependencias: str | None = Field(default=None, max_length=300)
    status: Literal["ATIVO", "MANUTENCAO", "DESATIVADO"] = "ATIVO"


def _validar_ic(db: Session, dados: ItemConfiguracaoIn, id_atual: int = 0) -> None:
    if db.scalar(select(ItemConfiguracao.id).where(ItemConfiguracao.codigo == dados.codigo,
                                                   ItemConfiguracao.id != id_atual)):
        raise RegraNegocio("Código de item de configuração já existe")
    deps = [d.strip() for d in (dados.dependencias or "").split(",") if d.strip()]
    if dados.codigo in deps:
        raise RegraNegocio("Item não pode depender de si mesmo")
    existentes = set(db.scalars(select(ItemConfiguracao.codigo).where(ItemConfiguracao.codigo.in_(deps))))
    faltam = set(deps) - existentes
    if faltam:
        raise RegraNegocio(f"Dependências inexistentes: {', '.join(sorted(faltam))}")
    if dados.status == "DESATIVADO" and id_atual:
        atual = db.get(ItemConfiguracao, id_atual)
        dependentes = [i.codigo for i in db.scalars(select(ItemConfiguracao).where(
            ItemConfiguracao.status != "DESATIVADO", ItemConfiguracao.dependencias.ilike(f"%{atual.codigo}%")))
            if atual.codigo in [d.strip() for d in (i.dependencias or "").split(",")]]
        if dependentes:
            raise RegraNegocio(f"Itens ativos dependem deste: {', '.join(dependentes)}")


@router.get("/itens-configuracao")
def listar_ics(ctx: Contexto = Depends(perm("ADM_ITSM", "consultar")), db: Session = Depends(get_db)):
    abertos = {}
    for i in db.scalars(select(IncidenteTI).where(IncidenteTI.status.in_(("ABERTO", "EM_ATENDIMENTO")))):
        abertos[i.item_configuracao_id] = abertos.get(i.item_configuracao_id, 0) + 1
    return [{**serial(i), "incidentes_abertos": abertos.get(i.id, 0)}
            for i in db.scalars(select(ItemConfiguracao).order_by(ItemConfiguracao.codigo))]


@router.post("/itens-configuracao", status_code=201)
def criar_ic(dados: ItemConfiguracaoIn, ctx: Contexto = Depends(perm("ADM_ITSM", "incluir")),
             db: Session = Depends(get_db)):
    _validar_ic(db, dados)
    i = ItemConfiguracao(**dados.model_dump())
    db.add(i)
    db.commit()
    return serial(i)


@router.put("/itens-configuracao/{id}")
def alterar_ic(id: int, dados: ItemConfiguracaoIn, ctx: Contexto = Depends(perm("ADM_ITSM", "alterar")),
               db: Session = Depends(get_db)):
    i = _obter(db, ItemConfiguracao, id, "Item de configuração")
    _validar_ic(db, dados, id)
    for k, v in dados.model_dump().items():
        setattr(i, k, v)
    db.commit()
    return serial(i)


class IncidenteTIIn(BaseModel):
    titulo: str = Field(min_length=5, max_length=150)
    descricao: str = Field(min_length=5)
    item_configuracao_id: int | None = None
    impacto: int = Field(default=3, ge=1, le=3)
    urgencia: int = Field(default=3, ge=1, le=3)
    responsavel_id: int | None = None


def _incidente_out(db: Session, i: IncidenteTI) -> dict:
    d = serial(i)
    d["responsavel"] = _nomes(db).get(i.responsavel_id)
    d["sla_vencido"] = i.status in ("ABERTO", "EM_ATENDIMENTO") and i.prazo < datetime.now()
    ic = db.get(ItemConfiguracao, i.item_configuracao_id) if i.item_configuracao_id else None
    d["item_configuracao"] = ic.codigo if ic else None
    p = db.get(Problema, i.problema_id) if i.problema_id else None
    d["problema"] = p.numero if p else None
    return d


@router.get("/incidentes-ti")
def listar_incidentes(status: str | None = None, ctx: Contexto = Depends(perm("ADM_ITSM", "consultar")),
                      db: Session = Depends(get_db)):
    stmt = select(IncidenteTI).order_by(IncidenteTI.prioridade, IncidenteTI.id.desc())
    if status:
        stmt = stmt.where(IncidenteTI.status == status)
    return [_incidente_out(db, i) for i in db.scalars(stmt)]


@router.get("/incidentes-ti/{id}")
def obter_incidente(id: int, ctx: Contexto = Depends(perm("ADM_ITSM", "consultar")), db: Session = Depends(get_db)):
    return _incidente_out(db, _obter(db, IncidenteTI, id, "Incidente"))


@router.post("/incidentes-ti", status_code=201)
def criar_incidente(dados: IncidenteTIIn, ctx: Contexto = Depends(perm("ADM_ITSM", "incluir")),
                    db: Session = Depends(get_db)):
    if dados.item_configuracao_id:
        _obter(db, ItemConfiguracao, dados.item_configuracao_id, "Item de configuração")
    prio = adm.prioridade(dados.impacto, dados.urgencia)
    i = IncidenteTI(**dados.model_dump(), numero=adm.novo_numero(db, "INC"), prioridade=prio,
                    prazo=datetime.now() + timedelta(hours=adm.SLA_HORAS[prio]), status="ABERTO")
    db.add(i)
    db.commit()
    return _incidente_out(db, i)


@router.put("/incidentes-ti/{id}")
def alterar_incidente(id: int, dados: IncidenteTIIn, ctx: Contexto = Depends(perm("ADM_ITSM", "alterar")),
                      db: Session = Depends(get_db)):
    i = _obter(db, IncidenteTI, id, "Incidente")
    if i.status not in ("ABERTO", "EM_ATENDIMENTO"):
        raise RegraNegocio("Incidente resolvido ou fechado não pode ser alterado")
    nova = adm.prioridade(dados.impacto, dados.urgencia)
    if nova != i.prioridade:  # reclassificação recalcula o SLA a partir da abertura
        i.prazo = i.criado_em + timedelta(hours=adm.SLA_HORAS[nova]) if i.criado_em else i.prazo
    for k, v in dados.model_dump().items():
        setattr(i, k, v)
    i.prioridade = nova
    db.commit()
    return _incidente_out(db, i)


class AcaoIncidenteTIIn(BaseModel):
    acao: Literal["atender", "resolver", "fechar", "cancelar", "vincular_problema"]
    texto: str | None = None
    problema_id: int | None = None


@router.post("/incidentes-ti/{id}/acao")
def acao_incidente(id: int, dados: AcaoIncidenteTIIn, ctx: Contexto = Depends(perm("ADM_ITSM", "consultar")),
                   db: Session = Depends(get_db)):
    i = _obter(db, IncidenteTI, id, "Incidente")
    acao = dados.acao
    ctx.exigir("ADM_ITSM", {"atender": "alterar", "resolver": "resolver", "fechar": "encerrar",
                            "cancelar": "cancelar", "vincular_problema": "alterar"}[acao])
    if acao == "atender":
        if i.status != "ABERTO":
            raise RegraNegocio("Somente incidente aberto entra em atendimento")
        i.status, i.responsavel_id = "EM_ATENDIMENTO", i.responsavel_id or ctx.usuario.id
    elif acao == "resolver":
        if i.status not in ("ABERTO", "EM_ATENDIMENTO"):
            raise RegraNegocio("Incidente já resolvido ou encerrado")
        if not (dados.texto and len(dados.texto.strip()) >= 10):
            raise RegraNegocio("Descreva a solução aplicada (mínimo de 10 caracteres)")
        i.status, i.solucao, i.resolvido_em = "RESOLVIDO", dados.texto, datetime.now()
    elif acao == "fechar":
        if i.status != "RESOLVIDO":
            raise RegraNegocio("Somente incidente resolvido pode ser fechado")
        i.status = "FECHADO"
    elif acao == "cancelar":
        if i.status not in ("ABERTO", "EM_ATENDIMENTO"):
            raise RegraNegocio("Incidente resolvido não pode ser cancelado")
        if not (dados.texto and len(dados.texto.strip()) >= 5):
            raise RegraNegocio("Informe o motivo do cancelamento")
        i.status, i.solucao = "CANCELADO", f"Cancelado: {dados.texto}"
    else:
        p = _obter(db, Problema, dados.problema_id or 0, "Problema")
        if p.status in ("RESOLVIDO", "CANCELADO"):
            raise RegraNegocio("Problema encerrado não recebe novos incidentes")
        i.problema_id = p.id
    db.commit()
    return _incidente_out(db, i)


class ProblemaIn(BaseModel):
    titulo: str = Field(min_length=5, max_length=150)
    causa_raiz: str | None = None
    solucao_contorno: str | None = None
    responsavel_id: int | None = None
    incidentes: list[int] = []


def _problema_out(db: Session, p: Problema) -> dict:
    d = serial(p)
    d["responsavel"] = _nomes(db).get(p.responsavel_id)
    d["incidentes"] = [{"id": i.id, "numero": i.numero, "status": i.status} for i in db.scalars(
        select(IncidenteTI).where(IncidenteTI.problema_id == p.id))]
    d["mudancas"] = [{"id": m.id, "numero": m.numero, "status": m.status} for m in db.scalars(
        select(Mudanca).where(Mudanca.problema_id == p.id))]
    return d


@router.get("/problemas")
def listar_problemas(ctx: Contexto = Depends(perm("ADM_ITSM", "consultar")), db: Session = Depends(get_db)):
    return [_problema_out(db, p) for p in db.scalars(select(Problema).order_by(Problema.id.desc()))]


@router.post("/problemas", status_code=201)
def criar_problema(dados: ProblemaIn, ctx: Contexto = Depends(perm("ADM_ITSM", "incluir")),
                   db: Session = Depends(get_db)):
    p = Problema(**dados.model_dump(exclude={"incidentes"}), numero=adm.novo_numero(db, "PRB"), status="ABERTO")
    db.add(p)
    db.flush()
    for iid in dados.incidentes:
        _obter(db, IncidenteTI, iid, "Incidente").problema_id = p.id
    db.commit()
    return _problema_out(db, p)


@router.put("/problemas/{id}")
def alterar_problema(id: int, dados: ProblemaIn, ctx: Contexto = Depends(perm("ADM_ITSM", "alterar")),
                     db: Session = Depends(get_db)):
    p = _obter(db, Problema, id, "Problema")
    if p.status in ("RESOLVIDO", "CANCELADO"):
        raise RegraNegocio("Problema encerrado não pode ser alterado")
    for k, v in dados.model_dump(exclude={"incidentes"}).items():
        setattr(p, k, v)
    for iid in dados.incidentes:
        _obter(db, IncidenteTI, iid, "Incidente").problema_id = p.id
    db.commit()
    return _problema_out(db, p)


class AcaoProblemaIn(BaseModel):
    acao: Literal["analisar", "erro_conhecido", "resolver", "cancelar"]
    texto: str | None = None


@router.post("/problemas/{id}/acao")
def acao_problema(id: int, dados: AcaoProblemaIn, ctx: Contexto = Depends(perm("ADM_ITSM", "consultar")),
                  db: Session = Depends(get_db)):
    p = _obter(db, Problema, id, "Problema")
    ctx.exigir("ADM_ITSM", {"analisar": "alterar", "erro_conhecido": "alterar", "resolver": "resolver",
                            "cancelar": "cancelar"}[dados.acao])
    if dados.acao == "analisar":
        if p.status != "ABERTO":
            raise RegraNegocio("Somente problema aberto entra em análise")
        p.status = "EM_ANALISE"
    elif dados.acao == "erro_conhecido":
        if p.status != "EM_ANALISE":
            raise RegraNegocio("Erro conhecido exige o problema em análise")
        if not (p.causa_raiz and p.solucao_contorno):
            raise RegraNegocio("Registre a causa raiz e a solução de contorno para declarar erro conhecido")
        p.status = "ERRO_CONHECIDO"
    elif dados.acao == "resolver":
        if p.status not in ("EM_ANALISE", "ERRO_CONHECIDO"):
            raise RegraNegocio("Problema precisa estar em análise ou como erro conhecido")
        if not p.causa_raiz:
            raise RegraNegocio("Registre a causa raiz antes de resolver o problema")
        if not db.scalar(select(Mudanca.id).where(Mudanca.problema_id == p.id,
                                                  Mudanca.status.in_(("IMPLANTADA", "ENCERRADA")))):
            raise RegraNegocio("O problema só é resolvido com uma mudança implantada que corrija a causa raiz")
        p.status, p.resolvido_em = "RESOLVIDO", datetime.now()
        for i in db.scalars(select(IncidenteTI).where(IncidenteTI.problema_id == p.id,
                                                      IncidenteTI.status.in_(("ABERTO", "EM_ATENDIMENTO")))):
            i.status, i.resolvido_em = "RESOLVIDO", datetime.now()
            i.solucao = f"Resolvido pela correção do problema {p.numero}"
    else:
        if p.status in ("RESOLVIDO", "CANCELADO"):
            raise RegraNegocio("Problema já encerrado")
        if not (dados.texto and len(dados.texto.strip()) >= 5):
            raise RegraNegocio("Informe o motivo do cancelamento")
        p.status = "CANCELADO"
        p.solucao_contorno = f"{p.solucao_contorno or ''}\nCancelado: {dados.texto}".strip()
    db.commit()
    return _problema_out(db, p)


class MudancaIn(BaseModel):
    titulo: str = Field(min_length=5, max_length=150)
    tipo: Literal["PADRAO", "NORMAL", "EMERGENCIAL"] = "NORMAL"
    risco: Literal["BAIXO", "MEDIO", "ALTO"] = "MEDIO"
    problema_id: int | None = None
    item_configuracao_id: int | None = None
    release_id: int | None = None
    plano_implantacao: str = Field(min_length=10)
    plano_rollback: str | None = None
    janela_inicio: datetime | None = None
    janela_fim: datetime | None = None
    aprovador_id: int | None = None


def _mudanca_out(db: Session, m: Mudanca) -> dict:
    nomes = _nomes(db)
    d = serial(m)
    d.update(solicitante=nomes.get(m.solicitante_id), aprovador=nomes.get(m.aprovador_id))
    return d


def _validar_mudanca(db: Session, dados: MudancaIn) -> None:
    if dados.problema_id:
        _obter(db, Problema, dados.problema_id, "Problema")
    if dados.item_configuracao_id:
        _obter(db, ItemConfiguracao, dados.item_configuracao_id, "Item de configuração")
    if dados.release_id:
        _obter(db, Release, dados.release_id, "Release")
    if dados.janela_inicio and dados.janela_fim and dados.janela_fim <= dados.janela_inicio:
        raise RegraNegocio("Fim da janela deve ser posterior ao início")


@router.get("/mudancas")
def listar_mudancas(status: str | None = None, ctx: Contexto = Depends(perm("ADM_ITSM", "consultar")),
                    db: Session = Depends(get_db)):
    stmt = select(Mudanca).order_by(Mudanca.id.desc())
    if status:
        stmt = stmt.where(Mudanca.status == status)
    return [_mudanca_out(db, m) for m in db.scalars(stmt)]


@router.post("/mudancas", status_code=201)
def criar_mudanca(dados: MudancaIn, ctx: Contexto = Depends(perm("ADM_ITSM", "incluir")),
                  db: Session = Depends(get_db)):
    _validar_mudanca(db, dados)
    m = Mudanca(**dados.model_dump(), numero=adm.novo_numero(db, "MUD"), solicitante_id=ctx.usuario.id,
                status="RASCUNHO")
    for campo in ("janela_inicio", "janela_fim"):
        if getattr(m, campo):
            setattr(m, campo, getattr(m, campo).replace(tzinfo=None))
    db.add(m)
    db.commit()
    return _mudanca_out(db, m)


@router.put("/mudancas/{id}")
def alterar_mudanca(id: int, dados: MudancaIn, ctx: Contexto = Depends(perm("ADM_ITSM", "alterar")),
                    db: Session = Depends(get_db)):
    m = _obter(db, Mudanca, id, "Mudança")
    if m.status not in ("RASCUNHO", "REPROVADA"):
        raise RegraNegocio("Mudança em aprovação ou aprovada não pode ser alterada")
    _validar_mudanca(db, dados)
    for k, v in dados.model_dump().items():
        setattr(m, k, v.replace(tzinfo=None) if isinstance(v, datetime) else v)
    m.status = "RASCUNHO"
    db.commit()
    return _mudanca_out(db, m)


class AcaoMudancaIn(BaseModel):
    acao: Literal["submeter", "aprovar", "reprovar", "implantar", "encerrar", "cancelar"]
    texto: str | None = None


@router.post("/mudancas/{id}/acao")
def acao_mudanca(id: int, dados: AcaoMudancaIn, ctx: Contexto = Depends(perm("ADM_ITSM", "consultar")),
                 db: Session = Depends(get_db)):
    m = _obter(db, Mudanca, id, "Mudança")
    ctx.exigir("ADM_ITSM", {"submeter": "alterar", "aprovar": "aprovar", "reprovar": "aprovar",
                            "implantar": "implantar", "encerrar": "encerrar", "cancelar": "cancelar"}[dados.acao])
    agora_ = datetime.now()
    if dados.acao == "submeter":
        if m.status != "RASCUNHO":
            raise RegraNegocio("Somente mudança em rascunho pode ser submetida")
        if m.tipo != "PADRAO" and not (m.plano_rollback and len(m.plano_rollback.strip()) >= 10):
            raise RegraNegocio("Mudança normal ou emergencial exige plano de rollback")
        if m.tipo == "NORMAL" and not (m.janela_inicio and m.janela_fim):
            raise RegraNegocio("Mudança normal exige janela de implantação")
        if m.tipo == "PADRAO":  # pré-aprovada: risco baixo e procedimento conhecido
            if m.risco != "BAIXO":
                raise RegraNegocio("Mudança padrão (pré-aprovada) só com risco baixo")
            m.status, m.parecer = "APROVADA", "mudança padrão pré-aprovada"
        else:
            m.status = "EM_APROVACAO"
    elif dados.acao in ("aprovar", "reprovar"):
        if m.status != "EM_APROVACAO":
            raise RegraNegocio("Mudança não está aguardando aprovação")
        if ctx.usuario.id == m.solicitante_id:
            raise RegraNegocio("Quem solicita a mudança não pode aprová-la (segregação)")
        if m.aprovador_id and m.aprovador_id != ctx.usuario.id and not ctx.usuario.admin:
            raise RegraNegocio("Somente o aprovador designado decide esta mudança")
        if dados.acao == "reprovar" and not (dados.texto and len(dados.texto.strip()) >= 5):
            raise RegraNegocio("Justifique a reprovação")
        m.status = "APROVADA" if dados.acao == "aprovar" else "REPROVADA"
        m.aprovador_id, m.parecer = ctx.usuario.id, dados.texto
    elif dados.acao == "implantar":
        if m.status != "APROVADA":
            raise RegraNegocio("Somente mudança aprovada pode ser implantada")
        if m.tipo != "EMERGENCIAL" and m.janela_inicio and not (m.janela_inicio <= agora_ <= (m.janela_fim or agora_)):
            raise RegraNegocio(f"Fora da janela aprovada ({m.janela_inicio:%d/%m %H:%M} a "
                               f"{m.janela_fim:%d/%m %H:%M}); somente mudança emergencial foge da janela")
        m.status, m.implantada_em, m.resultado = "IMPLANTADA", agora_, dados.texto
    elif dados.acao == "encerrar":
        if m.status != "IMPLANTADA":
            raise RegraNegocio("Somente mudança implantada pode ser encerrada")
        if not (dados.texto or m.resultado):
            raise RegraNegocio("Registre o resultado da revisão pós-implantação")
        m.status, m.resultado = "ENCERRADA", dados.texto or m.resultado
    else:
        if m.status in ("IMPLANTADA", "ENCERRADA", "CANCELADA"):
            raise RegraNegocio("Mudança implantada ou encerrada não pode ser cancelada")
        if not (dados.texto and len(dados.texto.strip()) >= 5):
            raise RegraNegocio("Informe o motivo do cancelamento")
        m.status, m.parecer = "CANCELADA", f"Cancelada: {dados.texto}"
    db.commit()
    return _mudanca_out(db, m)


# ======================================================================================================
# Extensões e licenças (caderno: extensões)
# ======================================================================================================

class ExtensaoIn(BaseModel):
    codigo: str = Field(pattern=r"^[a-z][a-z0-9_.-]{2,39}$")
    nome: str = Field(min_length=3, max_length=120)
    tipo: Literal["MODULO", "INTEGRACAO", "RELATORIO", "SCRIPT"]
    versao: str = Field(pattern=r"^\d+(\.\d+){0,2}$")
    versao_minima_erp: str = Field(default="0.0.0", pattern=r"^\d+(\.\d+){0,2}$")
    fornecedor: str = Field(min_length=2, max_length=120)
    hash_pacote: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    licenca_tipo: Literal["PERPETUA", "SUBSCRICAO", "GRATUITA"] = "SUBSCRICAO"
    licenca_chave: str | None = Field(default=None, min_length=8, max_length=200)  # gravada só como hash
    licenca_validade: date | None = None
    usuarios_max: int | None = Field(default=None, ge=1)
    observacao: str | None = None


def _extensao_out(e: Extensao) -> dict:
    d = serial(e)
    d.pop("licenca_chave_hash", None)
    d["licenca_informada"] = bool(e.licenca_chave_hash)
    d["dias_para_vencer"] = (e.licenca_validade - date.today()).days if e.licenca_validade else None
    return d


@router.get("/extensoes")
def listar_extensoes(ctx: Contexto = Depends(perm("ADM_EXTENSOES", "consultar")), db: Session = Depends(get_db)):
    return [_extensao_out(e) for e in db.scalars(select(Extensao).order_by(Extensao.codigo))]


def _salvar_extensao(db: Session, dados: ExtensaoIn, e: Extensao | None) -> dict:
    if db.scalar(select(Extensao.id).where(Extensao.codigo == dados.codigo, Extensao.id != (e.id if e else 0))):
        raise RegraNegocio("Código de extensão já cadastrado")
    if dados.licenca_tipo == "SUBSCRICAO" and not dados.licenca_validade:
        raise RegraNegocio("Licença por subscrição exige a validade")
    if e is None:
        e = Extensao(status="INSTALADA")
        db.add(e)
    elif e.status == "ATIVA" and adm._semver(dados.versao) < adm._semver(e.versao):
        raise RegraNegocio("Rebaixar a versão de uma extensão ativa exige inativá-la antes")
    for k, v in dados.model_dump(exclude={"licenca_chave"}).items():
        setattr(e, k, v)
    if dados.licenca_chave:
        e.licenca_chave_hash = hashlib.sha256(dados.licenca_chave.encode()).hexdigest()
    db.commit()
    return _extensao_out(e)


@router.post("/extensoes", status_code=201)
def criar_extensao(dados: ExtensaoIn, ctx: Contexto = Depends(perm("ADM_EXTENSOES", "incluir")),
                   db: Session = Depends(get_db)):
    return _salvar_extensao(db, dados, None)


@router.put("/extensoes/{id}")
def alterar_extensao(id: int, dados: ExtensaoIn, ctx: Contexto = Depends(perm("ADM_EXTENSOES", "alterar")),
                     db: Session = Depends(get_db)):
    return _salvar_extensao(db, dados, _obter(db, Extensao, id, "Extensão"))


@router.post("/extensoes/{id}/ativar")
def ativar_extensao(id: int, ctx: Contexto = Depends(perm("ADM_EXTENSOES", "ativar")), db: Session = Depends(get_db)):
    e = adm.ativar_extensao(db, _obter(db, Extensao, id, "Extensão"))
    db.commit()
    return _extensao_out(e)


@router.post("/extensoes/{id}/inativar")
def inativar_extensao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("ADM_EXTENSOES", "ativar")),
                      db: Session = Depends(get_db)):
    e = _obter(db, Extensao, id, "Extensão")
    if e.status != "ATIVA":
        raise RegraNegocio("Somente extensão ativa pode ser inativada")
    e.status, e.observacao = "INATIVA", f"{e.observacao or ''}\nInativada: {dados.motivo}".strip()
    db.commit()
    return _extensao_out(e)
