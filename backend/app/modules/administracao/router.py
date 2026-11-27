"""Rotas da administração técnica: saúde, ambiente, manutenção, configurações e parâmetros por filial, feature
flags, filas, tarefas agendadas, histórico de execução, banco de dados, backup, storage e logs."""
from app.download_seguro import linha_segura
import csv
import io
import json
import logging
import re
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from app.modules.seguranca.service import alcance_global as _alcance_global  # claude-2 — pentest PT08
from fastapi.responses import Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.config import settings
from app.database import Base, get_db
from app.modules.administracao import service as adm
from app.modules.administracao.models import (
    AlvoFeature, Configuracao, ConfiguracaoLog, ExecucaoBackup, FeatureFlag, Fila, IndiceLog, LimiteAlerta,
    Manutencao, MetricaBanco, PlanoBackup, RepositorioStorage, TarefaAgendada, TratativaExecucao, ValorConfiguracao,
    VerificacaoSaude,
)
from app.modules.core.models import Filial, Usuario
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/administracao", tags=["Administração técnica"])
AMBIENTES = Literal["PRODUCAO", "HOMOLOGACAO", "DESENVOLVIMENTO"]


def serial(obj, *relacoes: str) -> dict | None:
    if obj is None:
        return None
    d = {}
    for c in obj.__table__.columns:
        v = getattr(obj, c.key)
        d[c.key] = float(v) if isinstance(v, Decimal) else v
    for r in relacoes:
        d[r] = [serial(x) for x in getattr(obj, r)]
    return d


def _obter(db: Session, modelo, id, rotulo: str):
    obj = db.get(modelo, id)
    if obj is None:
        raise HTTPException(404, f"{rotulo} não encontrado(a)")
    return obj


def _nomes(db: Session) -> dict[int, str]:
    return dict(db.execute(select(Usuario.id, Usuario.nome)).all())


def _csv(linhas: list[dict], colunas: list[str], nome: str) -> Response:
    saida = io.StringIO()
    w = csv.DictWriter(saida, colunas, extrasaction="ignore", delimiter=";")
    w.writeheader()
    w.writerows(linha_segura(l) for l in linhas)  # claude-2 — pentest PT17
    return Response(saida.getvalue().encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={nome}.csv"})


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=500)


# ======================================================================================================
# Painel de saúde dos serviços (ERP-0369), ambiente e manutenção
# ======================================================================================================

@router.get("/saude")
def saude(ctx: Contexto = Depends(perm("ADM_MONITOR", "consultar")), db: Session = Depends(get_db)):
    return adm.painel_saude(db)


@router.get("/saude/verificacoes")
def listar_verificacoes(ctx: Contexto = Depends(perm("ADM_MONITOR", "consultar")), db: Session = Depends(get_db)):
    return [{**serial(v), "detalhe": None} for v in db.scalars(select(VerificacaoSaude).order_by(
        VerificacaoSaude.id.desc()).limit(100))]


@router.post("/saude/verificacoes", status_code=201)
def registrar_verificacao(ctx: Contexto = Depends(perm("ADM_MONITOR", "executar")), db: Session = Depends(get_db)):
    painel = adm.painel_saude(db)
    v = VerificacaoSaude(data_execucao=datetime.now(), status_operacional=painel["status_operacional"],
                         alertas=len(painel["alertas"]), detalhe=json.dumps(painel, default=str, ensure_ascii=False),
                         usuario_id=ctx.usuario.id)
    db.add(v)
    db.commit()
    return {**serial(v), "detalhe": painel}


class LimiteIn(BaseModel):
    servico: str
    metrica: str
    limite: Decimal = Field(ge=0)
    severidade: Literal["MEDIA", "ALTA", "CRITICA"] = "ALTA"
    ativo: bool = True
    responsavel_tecnico: str | None = Field(default=None, max_length=120)


@router.get("/saude/limites")
def listar_limites(ctx: Contexto = Depends(perm("ADM_MONITOR", "consultar")), db: Session = Depends(get_db)):
    existentes = {(l.servico, l.metrica): l for l in db.scalars(select(LimiteAlerta))}
    saida = [serial(l) for l in existentes.values()]
    saida += [{"id": None, "servico": s, "metrica": m, "limite": v, "severidade": "ALTA", "ativo": True,
               "padrao": True} for (s, m), v in adm.PADROES.items() if (s, m) not in existentes]
    return sorted(saida, key=lambda l: (l["servico"], l["metrica"]))


def _validar_limite(db: Session, dados: LimiteIn, id_atual: int = 0) -> None:
    if (dados.servico, dados.metrica) not in adm.PADROES:
        validas = ", ".join(f"{s}/{m}" for s, m in adm.PADROES)
        raise RegraNegocio(f"Métrica {dados.servico}/{dados.metrica} não é monitorada. Use: {validas}")
    if dados.metrica == "taxa_erro" and dados.limite > 100:
        raise RegraNegocio("Taxa de erro é percentual: limite até 100")
    if db.scalar(select(LimiteAlerta.id).where(LimiteAlerta.servico == dados.servico,
                                               LimiteAlerta.metrica == dados.metrica, LimiteAlerta.id != id_atual)):
        raise RegraNegocio("Já existe limite para esta métrica")


@router.post("/saude/limites", status_code=201)
def criar_limite(dados: LimiteIn, ctx: Contexto = Depends(perm("ADM_MONITOR", "alterar")),
                 db: Session = Depends(get_db)):
    _validar_limite(db, dados)
    l = LimiteAlerta(**dados.model_dump())
    db.add(l)
    db.commit()
    return serial(l)


@router.put("/saude/limites/{id}")
def alterar_limite(id: int, dados: LimiteIn, ctx: Contexto = Depends(perm("ADM_MONITOR", "alterar")),
                   db: Session = Depends(get_db)):
    l = _obter(db, LimiteAlerta, id, "Limite")
    _validar_limite(db, dados, id)
    for k, v in dados.model_dump().items():
        setattr(l, k, v)
    db.commit()
    return serial(l)


@router.get("/ambiente", dependencies=[Depends(_alcance_global)])  # claude-2 — pentest PT08
def ambiente(ctx: Contexto = Depends(perm("ADM_MONITOR", "consultar"))):
    return adm.info_ambiente()


class ManutencaoIn(BaseModel):
    ativo: bool
    mensagem: str = Field(min_length=10, max_length=300)
    motivo: str | None = Field(default=None, max_length=300)
    fim_previsto: datetime | None = None


@router.get("/manutencao")
def obter_manutencao(ctx: Contexto = Depends(perm("ADM_MANUTENCAO", "consultar")), db: Session = Depends(get_db)):
    m = db.get(Manutencao, 1)
    return serial(m) if m else {"id": 1, "ativo": False, "mensagem": Manutencao.mensagem.default.arg}


@router.put("/manutencao")
def alterar_manutencao(dados: ManutencaoIn, ctx: Contexto = Depends(perm("ADM_MANUTENCAO", "alterar")),
                       db: Session = Depends(get_db)):
    if not ctx.usuario.admin:
        raise RegraNegocio("Somente o administrador liga ou desliga o modo de manutenção")
    if dados.ativo and not (dados.motivo and len(dados.motivo.strip()) >= 5):
        raise RegraNegocio("Informe o motivo da manutenção")
    if dados.ativo and dados.fim_previsto and dados.fim_previsto.replace(tzinfo=None) <= datetime.now():
        raise RegraNegocio("O fim previsto da manutenção deve ser futuro")
    m = db.get(Manutencao, 1) or Manutencao(id=1)
    db.add(m)
    if dados.ativo and not m.ativo:
        m.inicio = datetime.now()
    m.ativo, m.mensagem, m.motivo = dados.ativo, dados.mensagem, dados.motivo
    m.fim_previsto = dados.fim_previsto.replace(tzinfo=None) if dados.fim_previsto else None
    m.alterado_por, m.alterado_em = ctx.usuario.id, datetime.now()
    db.commit()
    return serial(m)


# ======================================================================================================
# Configurações globais (ERP-0370) e parâmetros por empresa/filial (ERP-0371)
# ======================================================================================================

class ConfiguracaoIn(BaseModel):
    chave: str = Field(pattern=r"^[a-z][a-z0-9_.]{2,79}$")
    descricao: str = Field(min_length=3, max_length=255)
    modulo: str = Field(default="GERAL", max_length=30)
    tipo: Literal["TEXTO", "INTEIRO", "DECIMAL", "BOOLEANO", "LISTA", "JSON"]
    opcoes: str | None = Field(default=None, max_length=500)
    escopo: Literal["GLOBAL", "COLIGADA", "FILIAL"] = "GLOBAL"
    valor_padrao: str | None = None
    vigencia_inicio: date | None = None
    alcada_alteracao: Literal["ADMIN", "RESPONSAVEL"] = "ADMIN"
    permite_sobrescrever: bool = True
    ambiente: AMBIENTES = "PRODUCAO"
    responsavel_id: int | None = None
    valor_atual: str | None = None  # só na inclusão; depois, pela ação de alterar valor


def _config_out(db: Session, c: Configuracao) -> dict:
    nomes = _nomes(db)
    d = serial(c, "versoes")
    d["versoes"].sort(key=lambda v: (v["numero"], v["id"] or 0), reverse=True)
    for v in d["versoes"]:
        v["autor"] = nomes.get(v["autor_id"])
    d["responsavel"] = nomes.get(c.responsavel_id)
    d["sobrescritas"] = db.scalar(select(func.count()).select_from(ValorConfiguracao).where(
        ValorConfiguracao.configuracao_id == c.id, ValorConfiguracao.ativo))
    return d


def _validar_config(db: Session, dados: ConfiguracaoIn, id_atual: int = 0) -> None:
    if db.scalar(select(Configuracao.id).where(Configuracao.chave == dados.chave, Configuracao.id != id_atual)):
        raise RegraNegocio("Chave de configuração já existe")
    if dados.tipo == "LISTA" and not (dados.opcoes and "," in dados.opcoes):
        raise RegraNegocio("Configuração do tipo LISTA exige ao menos duas opções separadas por vírgula")
    adm.validar_valor(dados.tipo, dados.opcoes, dados.valor_padrao)
    if dados.alcada_alteracao == "RESPONSAVEL" and not dados.responsavel_id:
        raise RegraNegocio("Alçada do responsável exige informar o responsável técnico")
    if dados.escopo != "GLOBAL" and not dados.permite_sobrescrever:
        raise RegraNegocio("Escopo por empresa/filial exige permitir sobrescrever o valor do grupo")


@router.get("/configuracoes")
def listar_configuracoes(modulo: str | None = None, escopo: str | None = None,
                         ctx: Contexto = Depends(perm("ADM_CONFIG", "consultar")), db: Session = Depends(get_db)):
    stmt = select(Configuracao).order_by(Configuracao.modulo, Configuracao.chave)
    if modulo:
        stmt = stmt.where(Configuracao.modulo == modulo)
    if escopo:
        stmt = stmt.where(Configuracao.escopo == escopo)
    return [_config_out(db, c) for c in db.scalars(stmt)]


@router.get("/configuracoes/{id}")
def obter_configuracao(id: int, ctx: Contexto = Depends(perm("ADM_CONFIG", "consultar")),
                       db: Session = Depends(get_db)):
    return _config_out(db, _obter(db, Configuracao, id, "Configuração"))


@router.post("/configuracoes", status_code=201)
def criar_configuracao(dados: ConfiguracaoIn, ctx: Contexto = Depends(perm("ADM_CONFIG", "incluir")),
                       db: Session = Depends(get_db)):
    _validar_config(db, dados)
    c = Configuracao(**dados.model_dump(exclude={"valor_atual"}), versao=1)
    c.valor_atual = adm.validar_valor(dados.tipo, dados.opcoes, dados.valor_atual) if dados.valor_atual else None
    from app.modules.administracao.models import VersaoConfiguracao
    c.versoes = [VersaoConfiguracao(numero=1, valor_anterior=None, valor_novo=c.valor_atual, autor_id=ctx.usuario.id,
                                    data=datetime.now(), motivo="criação")]
    db.add(c)
    db.commit()
    return _config_out(db, c)


@router.put("/configuracoes/{id}")
def alterar_configuracao(id: int, dados: ConfiguracaoIn, ctx: Contexto = Depends(perm("ADM_CONFIG", "alterar")),
                         db: Session = Depends(get_db)):
    c = _obter(db, Configuracao, id, "Configuração")
    if dados.chave != c.chave:
        raise RegraNegocio("A chave não pode ser alterada: outros módulos a leem por esse nome")
    if dados.tipo != c.tipo and c.valor_atual is not None:
        raise RegraNegocio("O tipo não pode mudar enquanto houver valor definido")
    _validar_config(db, dados, id)
    for k, v in dados.model_dump(exclude={"valor_atual"}).items():
        setattr(c, k, v)
    db.commit()
    return _config_out(db, c)


class ValorIn(BaseModel):
    valor: str | None = None
    motivo: str = Field(min_length=5, max_length=300)


@router.post("/configuracoes/{id}/valor")
def alterar_valor(id: int, dados: ValorIn, ctx: Contexto = Depends(perm("ADM_CONFIG", "alterar")),
                  db: Session = Depends(get_db)):
    c = adm.alterar_configuracao(db, _obter(db, Configuracao, id, "Configuração"), dados.valor, dados.motivo,
                                 ctx.usuario)
    db.commit()
    return _config_out(db, c)


class RestaurarIn(BaseModel):
    versao_id: int
    motivo: str = Field(min_length=5, max_length=300)


@router.post("/configuracoes/{id}/restaurar")
def restaurar_versao(id: int, dados: RestaurarIn, ctx: Contexto = Depends(perm("ADM_CONFIG", "restaurar")),
                     db: Session = Depends(get_db)):
    c = _obter(db, Configuracao, id, "Configuração")
    v = next((x for x in c.versoes if x.id == dados.versao_id), None)
    if v is None:
        raise RegraNegocio("Versão não pertence a esta configuração")
    adm.alterar_configuracao(db, c, v.valor_novo, f"restauração da versão {v.numero}: {dados.motivo}", ctx.usuario)
    db.commit()
    return _config_out(db, c)


class ValorFilialIn(BaseModel):
    filial_id: int | None = None
    valor: str
    vigencia_inicio: date
    vigencia_fim: date | None = None
    motivo: str = Field(min_length=5, max_length=300)


def _valor_out(db: Session, v: ValorConfiguracao) -> dict:
    d = serial(v)
    f = db.get(Filial, v.filial_id) if v.filial_id else None
    d["filial"] = f"{f.codigo} - {f.nome_fantasia or f.razao_social}" if f else None
    return d


def _validar_valor_filial(db: Session, ctx: Contexto, c: Configuracao, dados: ValorFilialIn, id_atual: int = 0):
    if c.escopo == "GLOBAL" or not c.permite_sobrescrever:
        raise RegraNegocio(f"A configuração {c.chave} vale para todo o grupo e não admite valor por empresa/filial")
    if dados.filial_id:
        if c.escopo != "FILIAL":
            raise RegraNegocio(f"A configuração {c.chave} admite valor por empresa, não por filial")
        f = db.get(Filial, dados.filial_id)
        if f is None or f.coligada_id != ctx.coligada.id:
            raise RegraNegocio("Filial não pertence à empresa ativa")
    if dados.vigencia_fim and dados.vigencia_fim < dados.vigencia_inicio:
        raise RegraNegocio("Fim da vigência anterior ao início")
    valor = adm.validar_valor(c.tipo, c.opcoes, dados.valor)
    fim = dados.vigencia_fim or date.max
    for outro in db.scalars(select(ValorConfiguracao).where(
            ValorConfiguracao.configuracao_id == c.id, ValorConfiguracao.coligada_id == ctx.coligada.id,
            ValorConfiguracao.ativo, ValorConfiguracao.id != id_atual,
            ValorConfiguracao.filial_id.is_(None) if dados.filial_id is None
            else ValorConfiguracao.filial_id == dados.filial_id)):
        if outro.vigencia_inicio <= fim and dados.vigencia_inicio <= (outro.vigencia_fim or date.max):
            raise RegraNegocio(f"Vigência sobrepõe o valor de {outro.vigencia_inicio:%d/%m/%Y}; encerre-o antes")
    return valor


@router.get("/configuracoes/{id}/valores")
def listar_valores(id: int, ctx: Contexto = Depends(perm("ADM_CONFIG", "consultar")), db: Session = Depends(get_db)):
    _obter(db, Configuracao, id, "Configuração")
    return [_valor_out(db, v) for v in db.scalars(select(ValorConfiguracao).where(
        ValorConfiguracao.configuracao_id == id, ValorConfiguracao.coligada_id == ctx.coligada.id)
        .order_by(ValorConfiguracao.filial_id, ValorConfiguracao.vigencia_inicio.desc()))]


@router.post("/configuracoes/{id}/valores", status_code=201)
def criar_valor_filial(id: int, dados: ValorFilialIn, ctx: Contexto = Depends(perm("ADM_CONFIG", "alterar")),
                       db: Session = Depends(get_db)):
    c = _obter(db, Configuracao, id, "Configuração")
    valor = _validar_valor_filial(db, ctx, c, dados)
    v = ValorConfiguracao(**dados.model_dump(exclude={"valor"}), valor=valor, configuracao_id=c.id,
                          coligada_id=ctx.coligada.id)
    db.add(v)
    from app.modules.administracao.models import VersaoConfiguracao
    c.versoes.append(VersaoConfiguracao(numero=c.versao, escopo_ref=f"F{dados.filial_id}" if dados.filial_id
                                        else f"C{ctx.coligada.id}", valor_anterior=None, valor_novo=valor,
                                        autor_id=ctx.usuario.id, data=datetime.now(), motivo=dados.motivo))
    db.commit()
    return _valor_out(db, v)


@router.put("/configuracao-valores/{id}")
def alterar_valor_filial(id: int, dados: ValorFilialIn, ctx: Contexto = Depends(perm("ADM_CONFIG", "alterar")),
                         db: Session = Depends(get_db)):
    v = _obter(db, ValorConfiguracao, id, "Valor")
    if v.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Valor não encontrado")
    c = db.get(Configuracao, v.configuracao_id)
    valor = _validar_valor_filial(db, ctx, c, dados, id)
    anterior = v.valor
    for k, val in dados.model_dump(exclude={"valor"}).items():
        setattr(v, k, val)
    v.valor = valor
    from app.modules.administracao.models import VersaoConfiguracao
    c.versoes.append(VersaoConfiguracao(numero=c.versao, escopo_ref=f"F{v.filial_id}" if v.filial_id
                                        else f"C{v.coligada_id}", valor_anterior=anterior, valor_novo=valor,
                                        autor_id=ctx.usuario.id, data=datetime.now(), motivo=dados.motivo))
    db.commit()
    return _valor_out(db, v)


@router.post("/configuracao-valores/{id}/encerrar")
def encerrar_valor_filial(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("ADM_CONFIG", "alterar")),
                          db: Session = Depends(get_db)):
    v = _obter(db, ValorConfiguracao, id, "Valor")
    if v.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Valor não encontrado")
    if not v.ativo:
        raise RegraNegocio("Valor já encerrado")
    v.ativo, v.vigencia_fim = False, min(v.vigencia_fim or date.today(), date.today())
    v.motivo = f"{v.motivo} | encerrado: {dados.motivo}"[:300]
    db.commit()
    return _valor_out(db, v)


@router.get("/parametros-filial")
def parametros_efetivos(filial_id: int | None = None, ctx: Contexto = Depends(perm("ADM_CONFIG", "consultar")),
                        db: Session = Depends(get_db)):
    """Valor efetivo de cada configuração na empresa ativa (e filial): filial > empresa > grupo > padrão."""
    filial = filial_id or (ctx.filial.id if ctx.filial else None)
    if filial and filial not in [f.id for f in ctx.filiais_permitidas]:
        raise HTTPException(404, "Filial não encontrada")
    saida = []
    for c in db.scalars(select(Configuracao).order_by(Configuracao.modulo, Configuracao.chave)):
        valor, origem = adm.valor_efetivo(db, c, ctx.coligada.id, filial)
        saida.append({"id": c.id, "codigo": c.chave, "descricao": c.descricao, "modulo": c.modulo,
                      "escopo": c.escopo, "valor": valor, "origem": origem, "valor_grupo": c.valor_atual,
                      "herdado_do_grupo": origem in ("GRUPO", "PADRAO"),
                      "permite_sobrescrever": c.permite_sobrescrever and c.escopo != "GLOBAL"})
    return {"coligada_id": ctx.coligada.id, "filial_id": filial, "parametros": saida}


# ======================================================================================================
# Feature flags (ERP-0378)
# ======================================================================================================

class AlvoIn(BaseModel):
    grupo: str = Field(default="*", max_length=20)
    coligada_id: int | None = None
    habilitado: bool = True


class FlagIn(BaseModel):
    chave_feature: str = Field(pattern=r"^[a-z][a-z0-9_.]{2,59}$")
    descricao: str = Field(min_length=3, max_length=255)
    modulos_afetados: str = ""
    valor_habilitada: bool = False
    percentual_rollout: int = Field(default=0, ge=0, le=100)
    data_vigencia_inicio: date | None = None
    data_vigencia_fim: date | None = None
    ambiente: AMBIENTES = "PRODUCAO"
    responsavel_id: int | None = None
    alvos: list[AlvoIn] = []


def _validar_flag(db: Session, dados: FlagIn, id_atual: int = 0) -> None:
    from app.modules.core.models import Coligada
    from app.modules.seguranca.models import Perfil
    if db.scalar(select(FeatureFlag.id).where(FeatureFlag.chave_feature == dados.chave_feature,
                                              FeatureFlag.id != id_atual)):
        raise RegraNegocio("Chave de feature já existe")
    if dados.data_vigencia_inicio and dados.data_vigencia_fim and dados.data_vigencia_fim < dados.data_vigencia_inicio:
        raise RegraNegocio("Fim da vigência anterior ao início")
    if dados.percentual_rollout and not dados.valor_habilitada:
        raise RegraNegocio("Rollout percentual exige a feature habilitada")
    codigos = set(db.scalars(select(Perfil.codigo)))
    for a in dados.alvos:
        if a.grupo not in ("*", "ADMIN") and a.grupo not in codigos:
            raise RegraNegocio(f"Grupo do alvo inexistente: {a.grupo} (use código de perfil, ADMIN ou *)")
        if a.coligada_id and db.get(Coligada, a.coligada_id) is None:
            raise RegraNegocio(f"Empresa do alvo inexistente: {a.coligada_id}")


@router.get("/feature-flags")
def listar_flags(ctx: Contexto = Depends(perm("ADM_FLAGS", "consultar")), db: Session = Depends(get_db)):
    return [serial(f, "alvos") for f in db.scalars(select(FeatureFlag).order_by(FeatureFlag.chave_feature))]


@router.get("/feature-flags/avaliacao")
def avaliar_flags(ctx: Contexto = Depends(perm("PAINEL", "consultar")), db: Session = Depends(get_db)):
    """Flags efetivas para o usuário e a empresa da requisição (usado pela interface)."""
    perfis = adm.perfis_do_usuario(db, ctx.usuario.id, ctx.coligada.id)
    saida = {}
    for f in db.scalars(select(FeatureFlag)):
        ligada, motivo = adm.avaliar_flag(db, f, ctx.usuario, ctx.coligada.id, perfis)
        saida[f.chave_feature] = {"habilitada": ligada, "motivo": motivo}
    return saida


@router.get("/feature-flags/{id}")
def obter_flag(id: int, ctx: Contexto = Depends(perm("ADM_FLAGS", "consultar")), db: Session = Depends(get_db)):
    return serial(_obter(db, FeatureFlag, id, "Feature"), "alvos")


def _salvar_flag(db: Session, dados: FlagIn, f: FeatureFlag | None) -> dict:
    _validar_flag(db, dados, f.id if f else 0)
    if f is None:
        f = FeatureFlag(status="RASCUNHO")
        db.add(f)
    elif f.chave_feature != dados.chave_feature and f.status != "RASCUNHO":
        raise RegraNegocio("A chave de uma feature já ativada não pode mudar")
    for k, v in dados.model_dump(exclude={"alvos"}).items():
        setattr(f, k, v)
    f.alvos.clear()
    db.flush()
    f.alvos.extend(AlvoFeature(**a.model_dump()) for a in dados.alvos)
    db.commit()
    db.refresh(f)
    return serial(f, "alvos")


@router.post("/feature-flags", status_code=201)
def criar_flag(dados: FlagIn, ctx: Contexto = Depends(perm("ADM_FLAGS", "incluir")), db: Session = Depends(get_db)):
    return _salvar_flag(db, dados, None)


@router.put("/feature-flags/{id}")
def alterar_flag(id: int, dados: FlagIn, ctx: Contexto = Depends(perm("ADM_FLAGS", "alterar")),
                 db: Session = Depends(get_db)):
    f = _obter(db, FeatureFlag, id, "Feature")
    if f.status == "ENCERRADA":
        raise RegraNegocio("Feature encerrada não pode ser alterada")
    return _salvar_flag(db, dados, f)


@router.post("/feature-flags/{id}/ativar")
def ativar_flag(id: int, ctx: Contexto = Depends(perm("ADM_FLAGS", "ativar")), db: Session = Depends(get_db)):
    f = _obter(db, FeatureFlag, id, "Feature")
    if f.status != "RASCUNHO":
        raise RegraNegocio("Somente feature em rascunho pode ser ativada")
    if f.data_vigencia_fim and f.data_vigencia_fim < date.today():
        raise RegraNegocio("Vigência da feature já terminou")
    f.status = "ATIVA"
    db.commit()
    return serial(f, "alvos")


@router.post("/feature-flags/{id}/encerrar")
def encerrar_flag(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm("ADM_FLAGS", "ativar")),
                  db: Session = Depends(get_db)):
    f = _obter(db, FeatureFlag, id, "Feature")
    if f.status != "ATIVA":
        raise RegraNegocio("Somente feature ativa pode ser encerrada")
    f.status, f.descricao = "ENCERRADA", f"{f.descricao} | encerrada: {dados.motivo}"[:255]
    db.commit()
    return serial(f, "alvos")


# ======================================================================================================
# Filas de processamento (ERP-0372)
# ======================================================================================================

class FilaIn(BaseModel):
    nome_fila: str = Field(pattern=r"^[a-z][a-z0-9_.-]{2,39}$")
    origem: Literal["OUTBOX", "WEBHOOK_RECEBIDO", "OPERACAO_API", "NOTIFICACAO"]
    prioridade: int = Field(default=5, ge=1, le=10)
    consumidor: str | None = None
    dlq_configurada: bool = True
    max_tentativas: int = Field(default=5, ge=1, le=50)
    retencao: int = Field(default=90, ge=1, le=3650)
    alerta_limite: int = Field(default=100, ge=1)
    ambiente: AMBIENTES = "PRODUCAO"
    ativo: bool = True


def _validar_fila(db: Session, dados: FilaIn, id_atual: int = 0) -> None:
    from app import agendador
    if db.scalar(select(Fila.id).where(Fila.nome_fila == dados.nome_fila, Fila.id != id_atual)):
        raise RegraNegocio("Nome de fila já existe")
    if dados.consumidor and dados.consumidor not in agendador.ROTINAS:
        raise RegraNegocio(f"Consumidor {dados.consumidor} não é uma rotina do agendador")
    if dados.origem == "OUTBOX" and not dados.dlq_configurada:
        raise RegraNegocio("A fila do outbox precisa de dead-letter: eventos que esgotam tentativas vão para ela")


def _fila_out(db: Session, f: Fila, mensagens: bool = False) -> dict:
    contagem, msgs = adm.mensagens_da_fila(db, f, 100 if mensagens else 0)
    d = {**serial(f), **contagem, "consumidores_ativos": 1 if f.consumidor and f.ativo else 0,
         "alerta": contagem["mensagens_aguardando"] >= f.alerta_limite}
    if mensagens:
        d["mensagens"] = msgs
    return d


@router.get("/filas")
def listar_filas(ctx: Contexto = Depends(perm("ADM_OPERACAO", "consultar")), db: Session = Depends(get_db)):
    return [_fila_out(db, f) for f in db.scalars(select(Fila).order_by(Fila.prioridade, Fila.nome_fila))]


@router.get("/filas/{id}")
def obter_fila(id: int, ctx: Contexto = Depends(perm("ADM_OPERACAO", "consultar")), db: Session = Depends(get_db)):
    return _fila_out(db, _obter(db, Fila, id, "Fila"), mensagens=True)


@router.post("/filas", status_code=201)
def criar_fila(dados: FilaIn, ctx: Contexto = Depends(perm("ADM_OPERACAO", "alterar")), db: Session = Depends(get_db)):
    _validar_fila(db, dados)
    f = Fila(**dados.model_dump())
    db.add(f)
    db.commit()
    return _fila_out(db, f)


@router.put("/filas/{id}")
def alterar_fila(id: int, dados: FilaIn, ctx: Contexto = Depends(perm("ADM_OPERACAO", "alterar")),
                 db: Session = Depends(get_db)):
    f = _obter(db, Fila, id, "Fila")
    _validar_fila(db, dados, id)
    for k, v in dados.model_dump().items():
        setattr(f, k, v)
    db.commit()
    return _fila_out(db, f)


@router.post("/filas/{id}/mensagens/{mensagem_id}/reprocessar")
def reprocessar_mensagem(id: int, mensagem_id: int, ctx: Contexto = Depends(perm("ADM_OPERACAO", "reprocessar")),
                         db: Session = Depends(get_db)):
    f = _obter(db, Fila, id, "Fila")
    if f.origem != "OUTBOX":
        raise RegraNegocio("Reprocessamento pela administração só para a fila do outbox; as demais são reprocessadas "
                           "no monitor de integrações")
    from app.modules.integracoes import service as integracoes
    from app.modules.integracoes.models import EventoSaida
    evento = _obter(db, EventoSaida, mensagem_id, "Mensagem")
    integracoes.reenfileirar(db, evento, ctx.usuario.email)
    db.commit()
    return {"id": evento.id, "estado": evento.estado}


# ======================================================================================================
# Tarefas agendadas (ERP-0373) e histórico de execução (ERP-0374)
# ======================================================================================================

def _tarefa_out(db: Session, nome: str, descricao: str, t: TarefaAgendada | None, execucoes: int = 0) -> dict:
    from app.modules.workflow.models import ExecucaoRotina
    from app.config import settings
    ultima = db.scalars(select(ExecucaoRotina).where(ExecucaoRotina.rotina == nome)
                        .order_by(ExecucaoRotina.id.desc())).first()
    cron = t.cron if t else "*/5 * * * *"
    d = {"id": t.id if t else None, "nome_job": nome, "descricao": descricao, "cron": cron,
         "timezone": t.timezone if t else settings.tz, "servico_executor": t.servico_executor if t else "backend",
         "parametros": t.parametros if t else None, "tempo_maximo": t.tempo_maximo if t else 300,
         "retry_policy": t.retry_policy if t else "NENHUMA", "habilitado": t.habilitado if t else True,
         "responsavel_id": t.responsavel_id if t else None, "configurada": t is not None,
         "proxima_execucao_prevista": adm.proxima_execucao(cron),
         "agendador_ativo": settings.agendador_ativo, "intervalo_agendador": settings.agendador_intervalo,
         "ultima_execucao": ultima.inicio if ultima else None, "ultimo_sucesso": ultima.sucesso if ultima else None,
         "ultimo_resultado": adm.sanitizar(ultima.resultado) if ultima else None}
    if execucoes:
        d["execucoes"] = [{"id": e.id, "inicio": e.inicio, "fim": e.fim, "origem": e.origem,
                           "estado": "EM_EXECUCAO" if e.fim is None else "SUCESSO" if e.sucesso else "ERRO",
                           "saida": adm.sanitizar(e.resultado)}
                          for e in db.scalars(select(ExecucaoRotina).where(ExecucaoRotina.rotina == nome)
                                              .order_by(ExecucaoRotina.id.desc()).limit(execucoes))]
    return d


@router.get("/tarefas")
def listar_tarefas(ctx: Contexto = Depends(perm("ADM_OPERACAO", "consultar")), db: Session = Depends(get_db)):
    from app import agendador
    configs = {t.nome_job: t for t in db.scalars(select(TarefaAgendada))}
    return [_tarefa_out(db, nome, desc, configs.get(nome)) for nome, (desc, _) in agendador.ROTINAS.items()]


@router.get("/tarefas/{nome}")
def obter_tarefa(nome: str, ctx: Contexto = Depends(perm("ADM_OPERACAO", "consultar")), db: Session = Depends(get_db)):
    from app import agendador
    if nome not in agendador.ROTINAS:
        raise HTTPException(404, "Tarefa não encontrada")
    t = db.scalars(select(TarefaAgendada).where(TarefaAgendada.nome_job == nome)).first()
    return _tarefa_out(db, nome, agendador.ROTINAS[nome][0], t, execucoes=50)


class TarefaIn(BaseModel):
    cron: str = Field(max_length=60)
    timezone: str = Field(default_factory=lambda: settings.tz, max_length=40)
    servico_executor: str = Field(default="backend", max_length=40)
    parametros: str | None = None
    tempo_maximo: int = Field(default=300, ge=10, le=86400)
    retry_policy: Literal["NENHUMA", "1X", "3X"] = "NENHUMA"
    habilitado: bool = True
    responsavel_id: int | None = None


@router.put("/tarefas/{nome}")
def configurar_tarefa(nome: str, dados: TarefaIn, ctx: Contexto = Depends(perm("ADM_OPERACAO", "alterar")),
                      db: Session = Depends(get_db)):
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    from app import agendador
    t = adm.tarefa_da_rotina(db, nome)
    adm.interpretar_cron(dados.cron)
    try:
        ZoneInfo(dados.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        raise RegraNegocio(f"Fuso horário inválido: {dados.timezone}")
    if dados.parametros:
        try:
            json.loads(dados.parametros)
        except json.JSONDecodeError:
            raise RegraNegocio("Parâmetros devem ser um JSON válido")
    for k, v in dados.model_dump().items():
        setattr(t, k, v)
    db.commit()
    return _tarefa_out(db, nome, agendador.ROTINAS[nome][0], t)


def _executar_rotina(db: Session, nome: str) -> dict:
    from app import agendador
    t = adm.tarefa_da_rotina(db, nome)
    if not t.habilitado:
        raise RegraNegocio(f"Tarefa {nome} desabilitada: habilite-a antes de executar")
    if adm.execucao_em_andamento(db, nome, t.tempo_maximo):
        raise RegraNegocio(f"Tarefa {nome} já está em execução")
    db.commit()
    tentativas = {"NENHUMA": 1, "1X": 2, "3X": 4}[t.retry_policy]
    for _ in range(tentativas):
        r = agendador.executar(nome, "MANUAL")
        if r["sucesso"]:
            break
    return {**r, "resultado": adm.sanitizar(r["resultado"])}


@router.post("/tarefas/{nome}/executar")
def executar_tarefa(nome: str, ctx: Contexto = Depends(perm("ADM_OPERACAO", "executar")),
                    db: Session = Depends(get_db)):
    return _executar_rotina(db, nome)


@router.get("/execucoes")
def listar_execucoes(rotina: str | None = None, sucesso: bool | None = None, origem: str | None = None,
                     de: date | None = None, ate: date | None = None, formato: Literal["json", "csv"] = "json",
                     limit: int = Query(200, le=5000), ctx: Contexto = Depends(perm("ADM_OPERACAO", "consultar")),
                     db: Session = Depends(get_db)):
    from app.modules.workflow.models import ExecucaoRotina
    stmt = select(ExecucaoRotina).order_by(ExecucaoRotina.id.desc()).limit(limit)
    if rotina:
        stmt = stmt.where(ExecucaoRotina.rotina == rotina)
    if sucesso is not None:
        stmt = stmt.where(ExecucaoRotina.sucesso.is_(sucesso), ExecucaoRotina.fim.is_not(None))
    if origem:
        stmt = stmt.where(ExecucaoRotina.origem == origem)
    if de:
        stmt = stmt.where(ExecucaoRotina.inicio >= datetime.combine(de, datetime.min.time()))
    if ate:
        stmt = stmt.where(ExecucaoRotina.inicio <= datetime.combine(ate, datetime.max.time()))
    linhas = [_execucao_out(db, e) for e in db.scalars(stmt)]
    if formato == "csv":
        return _csv(linhas, ["run_id", "job", "inicio", "fim", "duracao_s", "resultado", "origem",
                             "itens_processados", "itens_rejeitados", "correlation_id", "saida"], "execucoes")
    return linhas


def _execucao_out(db: Session, e, detalhe: bool = False) -> dict:
    processados, rejeitados = adm.itens_da_execucao(e.resultado)
    d = {"run_id": e.id, "job": e.rotina, "inicio": e.inicio, "fim": e.fim, "origem": e.origem,
         "duracao_s": round((e.fim - e.inicio).total_seconds(), 2) if e.fim else None,
         "resultado": "EM_EXECUCAO" if e.fim is None else "SUCESSO" if e.sucesso else "ERRO",
         "itens_processados": processados, "itens_rejeitados": rejeitados, "correlation_id": f"rot-{e.id}",
         "saida": adm.sanitizar(e.resultado)}
    if detalhe:
        erros = []
        if e.fim and not e.sucesso and e.resultado:
            codigo, _, mensagem = e.resultado.partition(":")
            erros.append({"codigo": codigo.strip()[:60], "mensagem_sanitizada": adm.sanitizar(mensagem.strip()),
                          "item": e.rotina})
        d["erros"] = erros
        nomes = _nomes(db)
        d["tratativas"] = [{**serial(t), "responsavel": nomes.get(t.responsavel_id)} for t in db.scalars(
            select(TratativaExecucao).where(TratativaExecucao.execucao_id == e.id).order_by(TratativaExecucao.id))]
    return d


@router.get("/execucoes/{id}")
def obter_execucao(id: int, ctx: Contexto = Depends(perm("ADM_OPERACAO", "consultar")), db: Session = Depends(get_db)):
    from app.modules.workflow.models import ExecucaoRotina
    return _execucao_out(db, _obter(db, ExecucaoRotina, id, "Execução"), detalhe=True)


class TratativaIn(BaseModel):
    status: Literal["EM_ANALISE", "RESOLVIDO", "IGNORADO"] = "EM_ANALISE"
    observacao: str = Field(min_length=5)


@router.post("/execucoes/{id}/tratativas", status_code=201)
def criar_tratativa(id: int, dados: TratativaIn, ctx: Contexto = Depends(perm("ADM_OPERACAO", "alterar")),
                    db: Session = Depends(get_db)):
    from app.modules.workflow.models import ExecucaoRotina
    e = _obter(db, ExecucaoRotina, id, "Execução")
    if e.fim is None or e.sucesso:
        raise RegraNegocio("Somente execução concluída com erro recebe tratativa")
    t = TratativaExecucao(execucao_id=id, status=dados.status, observacao=dados.observacao,
                          responsavel_id=ctx.usuario.id,
                          resolvido_em=datetime.now() if dados.status != "EM_ANALISE" else None)
    db.add(t)
    db.commit()
    return _execucao_out(db, e, detalhe=True)


@router.put("/tratativas/{id}")
def alterar_tratativa(id: int, dados: TratativaIn, ctx: Contexto = Depends(perm("ADM_OPERACAO", "alterar")),
                      db: Session = Depends(get_db)):
    t = _obter(db, TratativaExecucao, id, "Tratativa")
    if t.status != "EM_ANALISE":
        raise RegraNegocio("Tratativa encerrada não pode ser alterada")
    t.status, t.observacao = dados.status, dados.observacao
    if dados.status != "EM_ANALISE":
        t.resolvido_em = datetime.now()
    db.commit()
    return serial(t)


@router.post("/execucoes/{id}/reexecutar")
def reexecutar(id: int, ctx: Contexto = Depends(perm("ADM_OPERACAO", "executar")), db: Session = Depends(get_db)):
    from app.modules.workflow.models import ExecucaoRotina
    e = _obter(db, ExecucaoRotina, id, "Execução")
    return _executar_rotina(db, e.rotina)


# ======================================================================================================
# Monitor do banco de dados (ERP-0375)
# ======================================================================================================

@router.get("/banco", dependencies=[Depends(_alcance_global)])  # claude-2 — pentest PT08
def monitor_banco(limite_lentidao_ms: int = Query(1000, ge=50), ctx: Contexto = Depends(perm("ADM_MONITOR", "consultar")),
                  db: Session = Depends(get_db)):
    req = adm.estatisticas_requisicoes(db)
    bkp = adm.backup_mais_recente(db)
    return {"instancia": f"{db.bind.dialect.name}:{db.bind.url.database or 'memória'}",
            "versao_banco": str(db.bind.dialect.server_version_info or ""),
            "health_read_only": adm.somente_leitura(db), "conexoes_ativas": adm.conexoes_ativas(db),
            "tamanho_bytes": adm.tamanho_banco(db), "tempo_consulta_p95": req["latencia_p95"],
            "lentidao_detectada": req["latencia_p95"] >= limite_lentidao_ms,
            "backup_mais_recente": bkp.inicio if bkp else None,
            "tabelas": len(Base.metadata.tables), "requisicoes_24h": req["requisicoes"]}


@router.get("/banco/tabelas", dependencies=[Depends(_alcance_global)])  # claude-2 — pentest PT08
def tabelas_banco(limite: int = Query(30, le=500), ctx: Contexto = Depends(perm("ADM_MONITOR", "consultar")),
                  db: Session = Depends(get_db)):
    return adm.contagem_tabelas(db, limite)


@router.get("/banco/lentas", dependencies=[Depends(_alcance_global)])  # claude-2 — pentest PT08
def requisicoes_lentas(limite_ms: int = Query(1000, ge=1), ctx: Contexto = Depends(perm("ADM_MONITOR", "consultar")),
                       db: Session = Depends(get_db)):
    return adm.requisicoes_lentas(db, limite_ms)


@router.get("/banco/metricas", dependencies=[Depends(_alcance_global)])  # claude-2 — pentest PT08
def metricas_banco(metrica: str | None = None, ctx: Contexto = Depends(perm("ADM_MONITOR", "consultar")),
                   db: Session = Depends(get_db)):
    stmt = select(MetricaBanco).order_by(MetricaBanco.id.desc()).limit(500)
    if metrica:
        stmt = stmt.where(MetricaBanco.metrica == metrica)
    return [serial(m) for m in db.scalars(stmt)]


@router.post("/banco/coletar", status_code=201)
def coletar_banco(ctx: Contexto = Depends(perm("ADM_MONITOR", "executar")), db: Session = Depends(get_db)):
    ultima = db.scalar(select(func.max(MetricaBanco.data)))
    if ultima and datetime.now() - ultima < timedelta(seconds=60):
        raise RegraNegocio("Coleta feita há menos de 1 minuto; aguarde para não sobrecarregar o banco")
    metricas = adm.coletar_metricas(db)
    db.commit()
    return [serial(m) for m in metricas]


@router.get("/banco/dicionario", dependencies=[Depends(_alcance_global)])  # claude-2 — pentest PT08
def dicionario(filtro: str | None = None, ctx: Contexto = Depends(perm("ADM_MONITOR", "consultar"))):
    return adm.dicionario_dados(filtro)


# ======================================================================================================
# Plano de backup e restauração (ERP-0376)
# ======================================================================================================

class PlanoIn(BaseModel):
    nome: str = Field(min_length=3, max_length=80)
    ambiente: AMBIENTES = "PRODUCAO"
    frequencia: Literal["HORARIO", "DIARIO", "SEMANAL"] = "DIARIO"
    criptografia: bool = True
    local_backup: str = Field(min_length=2, max_length=300)
    retencao: int = Field(default=30, ge=1, le=3650)
    rpo_horas: int = Field(default=24, ge=1, le=720)
    rto_horas: int = Field(default=4, ge=1, le=720)
    responsavel_tecnico: str | None = Field(default=None, max_length=120)
    ativo: bool = True
    hora_inicio: int | None = Field(default=None, ge=0, le=23)  # claude-1 — produção


def _validar_plano(db: Session, dados: PlanoIn, id_atual: int = 0) -> None:
    if db.scalar(select(PlanoBackup.id).where(PlanoBackup.nome == dados.nome, PlanoBackup.id != id_atual)):
        raise RegraNegocio("Já existe plano com este nome")
    adm.validar_local(dados.local_backup)
    horas = adm.FREQUENCIAS[dados.frequencia].total_seconds() / 3600
    if horas > dados.rpo_horas:
        raise RegraNegocio(f"Frequência {dados.frequencia.lower()} não atende ao RPO de {dados.rpo_horas} h: a perda "
                           f"máxima seria de {int(horas)} h")
    if dados.retencao * 24 < horas:
        raise RegraNegocio("Retenção menor que o intervalo entre backups")
    if dados.criptografia:
        from app.config import settings
        if not settings.chave_cripto:
            raise RegraNegocio("Backup cifrado exige ENCRYPTION_KEY configurada")


def _plano_out(db: Session, p: PlanoBackup) -> dict:
    d = serial(p, "restauracoes")
    d["execucoes"] = [serial(e) for e in db.scalars(select(ExecucaoBackup).where(ExecucaoBackup.plano_id == p.id)
                                                    .order_by(ExecucaoBackup.id.desc()).limit(50))]
    ultimo = next((e for e in d["execucoes"] if e["status"] == "SUCESSO"), None)
    d["rpo_atendido"] = bool(ultimo and datetime.now() - ultimo["inicio"] <= timedelta(hours=p.rpo_horas))
    d["rpo_rto"] = f"RPO {p.rpo_horas} h / RTO {p.rto_horas} h"
    return d


@router.get("/backups", dependencies=[Depends(_alcance_global)])  # claude-2 — pentest PT08
def listar_planos(ctx: Contexto = Depends(perm("ADM_BACKUP", "consultar")), db: Session = Depends(get_db)):
    return [_plano_out(db, p) for p in db.scalars(select(PlanoBackup).order_by(PlanoBackup.nome))]


@router.get("/backups/{id}", dependencies=[Depends(_alcance_global)])  # claude-2 — pentest PT08
def obter_plano(id: int, ctx: Contexto = Depends(perm("ADM_BACKUP", "consultar")), db: Session = Depends(get_db)):
    return _plano_out(db, _obter(db, PlanoBackup, id, "Plano"))


@router.post("/backups", status_code=201)
def criar_plano(dados: PlanoIn, ctx: Contexto = Depends(perm("ADM_BACKUP", "incluir")), db: Session = Depends(get_db)):
    _validar_plano(db, dados)
    from app.config import settings
    p = PlanoBackup(**dados.model_dump(), fonte_dados=adm._url_sem_senha(settings.database_url)[:200])
    db.add(p)
    db.commit()
    return _plano_out(db, p)


@router.put("/backups/{id}")
def alterar_plano(id: int, dados: PlanoIn, ctx: Contexto = Depends(perm("ADM_BACKUP", "alterar")),
                  db: Session = Depends(get_db)):
    p = _obter(db, PlanoBackup, id, "Plano")
    _validar_plano(db, dados, id)
    for k, v in dados.model_dump().items():
        setattr(p, k, v)
    db.commit()
    return _plano_out(db, p)


@router.post("/backups/{id}/executar")
def executar_backup(id: int, ctx: Contexto = Depends(perm("ADM_BACKUP", "executar")), db: Session = Depends(get_db)):
    p = _obter(db, PlanoBackup, id, "Plano")
    db.commit()
    ex = adm.executar_backup(db, p)
    db.commit()
    return serial(ex)


class RestauracaoIn(BaseModel):
    execucao_id: int
    ambiente_isolado: bool = True


@router.post("/backups/{id}/restaurar")
def restaurar_backup(id: int, dados: RestauracaoIn, ctx: Contexto = Depends(perm("ADM_BACKUP", "restaurar")),
                     db: Session = Depends(get_db)):
    p = _obter(db, PlanoBackup, id, "Plano")
    ex = _obter(db, ExecucaoBackup, dados.execucao_id, "Backup")
    r = adm.testar_restauracao(db, p, ex, dados.ambiente_isolado, ctx.usuario.id)
    db.commit()
    return serial(r)


# ======================================================================================================
# Monitor de storage de documentos (ERP-0381)
# ======================================================================================================

class RepositorioIn(BaseModel):
    repositorio: str = Field(min_length=2, max_length=60)
    tipo: Literal["BANCO", "DISCO", "OBJETO"] = "BANCO"
    origem: Literal["DOCUMENTOS", "BACKUPS"] = "DOCUMENTOS"
    criptografia: str = Field(default="EM_REPOUSO_BANCO", max_length=30)
    retencao_politica: str | None = Field(default=None, max_length=200)
    limite_gb: Decimal = Field(default=Decimal(10), gt=0)
    responsavel_tecnico: str | None = Field(default=None, max_length=120)
    ambiente: AMBIENTES = "PRODUCAO"

    @model_validator(mode="after")
    def _v(self):
        if self.ambiente == "PRODUCAO" and self.criptografia.upper() in ("NENHUMA", "SEM"):
            raise ValueError("Repositório de produção exige criptografia em repouso")
        return self


def _uso(db: Session, r: RepositorioStorage) -> dict:
    from app.modules.seguranca.models import Auditoria
    if r.origem == "DOCUMENTOS":
        from app.modules.documentos.models import Evento, Versao
        espaco = db.scalar(select(func.coalesce(func.sum(Versao.tamanho), 0))) or 0
        objetos = db.scalar(select(func.count()).select_from(Versao)) or 0
        desde = datetime.now() - timedelta(days=30)
        acessos = db.scalar(select(func.count()).select_from(Evento).where(Evento.data >= desde)) or 0
        falhas = db.scalar(select(func.count()).select_from(Auditoria).where(
            Auditoria.rota.like("/api/documentos%"), Auditoria.metodo == "POST", Auditoria.status >= 400,
            Auditoria.data_hora >= desde)) or 0
    else:
        espaco = db.scalar(select(func.coalesce(func.sum(ExecucaoBackup.tamanho), 0)).where(
            ExecucaoBackup.status == "SUCESSO")) or 0
        objetos = db.scalar(select(func.count()).select_from(ExecucaoBackup).where(
            ExecucaoBackup.status == "SUCESSO")) or 0
        acessos, falhas = 0, db.scalar(select(func.count()).select_from(ExecucaoBackup).where(
            ExecucaoBackup.status == "FALHA")) or 0
    limite = float(r.limite_gb) * 1024 ** 3
    return {"espaco_utilizado": int(espaco), "objetos": objetos, "acessos": acessos, "falhas_upload": falhas,
            "uso_percentual": round(100 * int(espaco) / limite, 2) if limite else 0,
            "alerta": int(espaco) >= 0.8 * limite}


@router.get("/storage")
def listar_repositorios(ctx: Contexto = Depends(perm("ADM_MONITOR", "consultar")), db: Session = Depends(get_db)):
    return [{**serial(r), **_uso(db, r)} for r in db.scalars(select(RepositorioStorage).order_by(
        RepositorioStorage.repositorio))]


@router.get("/storage/{id}")
def obter_repositorio(id: int, ctx: Contexto = Depends(perm("ADM_MONITOR", "consultar")),
                      db: Session = Depends(get_db)):
    r = _obter(db, RepositorioStorage, id, "Repositório")
    d = {**serial(r), **_uso(db, r)}
    if r.origem == "DOCUMENTOS":
        from app.modules.documentos.models import Documento, Versao
        d["objetos_lista"] = [{"hash": v.sha256, "classe_dado": doc.classificacao, "tamanho": v.tamanho,
                               "retencao": doc.reter_ate, "documento": doc.titulo, "versao": v.numero}
                              for v, doc in db.execute(select(Versao, Documento).join(
                                  Documento, Documento.id == Versao.documento_id).order_by(Versao.id.desc()).limit(200))]
    else:
        d["objetos_lista"] = [{"hash": e.sha256, "classe_dado": "BACKUP", "tamanho": e.tamanho,
                               "retencao": None, "documento": e.arquivo, "versao": e.id}
                              for e in db.scalars(select(ExecucaoBackup).where(ExecucaoBackup.status == "SUCESSO")
                                                  .order_by(ExecucaoBackup.id.desc()).limit(200))]
    return d


@router.post("/storage", status_code=201)
def criar_repositorio(dados: RepositorioIn, ctx: Contexto = Depends(perm("ADM_MONITOR", "alterar")),
                      db: Session = Depends(get_db)):
    if db.scalar(select(RepositorioStorage.id).where(RepositorioStorage.repositorio == dados.repositorio)):
        raise RegraNegocio("Repositório já cadastrado")
    r = RepositorioStorage(**dados.model_dump())
    db.add(r)
    db.commit()
    return {**serial(r), **_uso(db, r)}


@router.put("/storage/{id}")
def alterar_repositorio(id: int, dados: RepositorioIn, ctx: Contexto = Depends(perm("ADM_MONITOR", "alterar")),
                        db: Session = Depends(get_db)):
    r = _obter(db, RepositorioStorage, id, "Repositório")
    if db.scalar(select(RepositorioStorage.id).where(RepositorioStorage.repositorio == dados.repositorio,
                                                     RepositorioStorage.id != id)):
        raise RegraNegocio("Repositório já cadastrado")
    for k, v in dados.model_dump().items():
        setattr(r, k, v)
    db.commit()
    return {**serial(r), **_uso(db, r)}


@router.post("/storage/{id}/verificar")
def verificar_repositorio(id: int, amostra: int = Query(200, ge=1, le=5000),
                          ctx: Contexto = Depends(perm("ADM_MONITOR", "executar")), db: Session = Depends(get_db)):
    """Recalcula o SHA-256 do conteúdo guardado e compara com o hash registrado (somente leitura)."""
    import hashlib
    from pathlib import Path
    r = _obter(db, RepositorioStorage, id, "Repositório")
    divergentes, conferidos = [], 0
    if r.origem == "DOCUMENTOS":
        from sqlalchemy.orm import undefer
        from app.modules.documentos.models import Versao
        for v in db.scalars(select(Versao).options(undefer(Versao.conteudo)).order_by(Versao.id.desc()).limit(amostra)):
            if v.conteudo is None:
                continue
            conferidos += 1
            if hashlib.sha256(v.conteudo).hexdigest() != v.sha256:
                divergentes.append({"objeto": f"documento {v.documento_id} v{v.numero}", "hash_registrado": v.sha256})
    else:
        for e in db.scalars(select(ExecucaoBackup).where(ExecucaoBackup.status == "SUCESSO").limit(amostra)):
            conferidos += 1
            p = Path(e.arquivo or "")
            if not p.exists() or adm._sha256_arquivo(p) != e.sha256:
                divergentes.append({"objeto": e.arquivo, "hash_registrado": e.sha256})
    r.ultima_verificacao = datetime.now()
    r.ultima_verificacao_resultado = (f"{conferidos} objeto(s) conferido(s), {len(divergentes)} divergente(s)")[:300]
    db.commit()
    return {"conferidos": conferidos, "divergentes": divergentes, "integro": not divergentes}


# ======================================================================================================
# Gerenciamento de logs (ERP-0382)
# ======================================================================================================

class IndiceIn(BaseModel):
    campo: str = Field(min_length=2, max_length=40)
    frequencia: Literal["HORARIO", "DIARIO", "SEMANAL"] = "DIARIO"
    status: Literal["ATIVO", "INATIVO"] = "ATIVO"


class ConfigLogIn(BaseModel):
    servico: str = Field(pattern=r"^[a-zA-Z_][\w.]{1,59}$")
    nivel_log: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    mascaramento_pii: bool = True
    destino: Literal["STDOUT", "ARQUIVO", "BANCO", "SYSLOG"] = "STDOUT"
    retencao: int = Field(default=180, ge=1, le=3650)
    responsavel: str | None = Field(default=None, max_length=120)
    ambiente: AMBIENTES = "PRODUCAO"
    indices: list[IndiceIn] = []


def _validar_config_log(db: Session, dados: ConfigLogIn, id_atual: int = 0) -> None:
    if db.scalar(select(ConfiguracaoLog.id).where(ConfiguracaoLog.servico == dados.servico,
                                                  ConfiguracaoLog.id != id_atual)):
        raise RegraNegocio("Serviço já configurado")
    if dados.ambiente == "PRODUCAO" and not dados.mascaramento_pii:
        raise RegraNegocio("Em produção o mascaramento de dados pessoais (LGPD) é obrigatório")
    if dados.ambiente == "PRODUCAO" and dados.retencao < 90:
        raise RegraNegocio("Em produção a retenção mínima de logs é de 90 dias")
    if dados.ambiente == "PRODUCAO" and dados.nivel_log == "DEBUG":
        raise RegraNegocio("Nível DEBUG não é permitido em produção (volume e exposição de dados)")


def _aplicar_nivel(c: ConfiguracaoLog) -> None:
    logging.getLogger(c.servico).setLevel(getattr(logging, c.nivel_log))
    c.aplicado_em = datetime.now()


@router.get("/logs/config")
def listar_config_logs(ctx: Contexto = Depends(perm("ADM_LOGS", "consultar")), db: Session = Depends(get_db)):
    saida = []
    for c in db.scalars(select(ConfiguracaoLog).order_by(ConfiguracaoLog.servico)):
        d = serial(c, "indices")
        d["nivel_efetivo"] = logging.getLevelName(logging.getLogger(c.servico).getEffectiveLevel())
        saida.append(d)
    return saida


@router.post("/logs/config", status_code=201)
def criar_config_log(dados: ConfigLogIn, ctx: Contexto = Depends(perm("ADM_LOGS", "alterar")),
                     db: Session = Depends(get_db)):
    _validar_config_log(db, dados)
    c = ConfiguracaoLog(**dados.model_dump(exclude={"indices"}))
    c.indices = [IndiceLog(**i.model_dump()) for i in dados.indices]
    _aplicar_nivel(c)
    db.add(c)
    db.commit()
    return serial(c, "indices")


@router.put("/logs/config/{id}")
def alterar_config_log(id: int, dados: ConfigLogIn, ctx: Contexto = Depends(perm("ADM_LOGS", "alterar")),
                       db: Session = Depends(get_db)):
    c = _obter(db, ConfiguracaoLog, id, "Configuração de log")
    _validar_config_log(db, dados, id)
    for k, v in dados.model_dump(exclude={"indices"}).items():
        setattr(c, k, v)
    c.indices.clear()
    db.flush()
    c.indices.extend(IndiceLog(**i.model_dump()) for i in dados.indices)
    _aplicar_nivel(c)
    db.commit()
    return serial(c, "indices")


@router.get("/logs/busca", dependencies=[Depends(_alcance_global)])  # claude-2 — pentest PT08
def buscar_logs(correlation_id: str | None = None, usuario: str | None = None, rota: str | None = None,
                metodo: str | None = None, status_min: int | None = None, duracao_min: int | None = None,
                de: date | None = None, ate: date | None = None, formato: Literal["json", "csv"] = "json",
                limit: int = Query(300, le=5000), ctx: Contexto = Depends(perm("ADM_LOGS", "consultar")),
                db: Session = Depends(get_db)):
    """Consulta unificada: requisições auditadas, execuções de rotinas (rot-<id>) e spans das integrações (trace)."""
    from app.modules.integracoes.resolucao_models import SpanTrace
    from app.modules.seguranca.models import Auditoria
    from app.modules.workflow.models import ExecucaoRotina
    linhas: list[dict] = []
    if correlation_id and (m := re.fullmatch(r"rot-(\d+)", correlation_id.strip())):
        e = db.get(ExecucaoRotina, int(m.group(1)))
        if e:
            linhas.append({"data_hora": e.inicio, "fonte": "ROTINA", "usuario": e.origem, "metodo": "JOB",
                           "rota": e.rotina, "status": 200 if e.sucesso else 500,
                           "duracao_ms": int((e.fim - e.inicio).total_seconds() * 1000) if e.fim else None,
                           "correlation_id": correlation_id, "detalhe": adm.sanitizar(e.resultado)})
    elif correlation_id and re.fullmatch(r"[0-9a-f]{32}", correlation_id.strip()):
        for s in db.scalars(select(SpanTrace).where(SpanTrace.trace_id == correlation_id.strip())
                            .order_by(SpanTrace.inicio)):
            linhas.append({"data_hora": s.inicio, "fonte": "TRACE", "usuario": None, "metodo": s.tipo, "rota": s.nome,
                           "status": 200 if s.status == "OK" else 500, "duracao_ms": s.duracao_ms,
                           "correlation_id": s.trace_id, "detalhe": adm.sanitizar(s.atributos)})
    else:
        stmt = select(Auditoria).order_by(Auditoria.id.desc()).limit(limit)
        if usuario:
            stmt = stmt.where(Auditoria.usuario_email.ilike(f"%{usuario}%"))
        if rota:
            stmt = stmt.where(Auditoria.rota.ilike(f"%{rota}%"))
        if metodo:
            stmt = stmt.where(Auditoria.metodo == metodo.upper())
        if status_min:
            stmt = stmt.where(Auditoria.status >= status_min)
        if duracao_min:
            stmt = stmt.where(Auditoria.duracao_ms >= duracao_min)
        if de:
            stmt = stmt.where(Auditoria.data_hora >= datetime.combine(de, datetime.min.time()))
        if ate:
            stmt = stmt.where(Auditoria.data_hora <= datetime.combine(ate, datetime.max.time()))
        if correlation_id:
            stmt = stmt.where(Auditoria.detalhe.ilike(f"%{correlation_id}%"))
        mascarar = db.scalar(select(func.count()).select_from(ConfiguracaoLog).where(
            ConfiguracaoLog.mascaramento_pii.is_(False))) == 0
        for a in db.scalars(stmt):
            linhas.append({"data_hora": a.data_hora, "fonte": "API", "metodo": a.metodo, "rota": a.rota,
                           "usuario": adm.sanitizar(a.usuario_email) if mascarar else a.usuario_email,
                           "status": a.status, "duracao_ms": a.duracao_ms, "correlation_id": f"aud-{a.id}",
                           "detalhe": a.detalhe})
    if formato == "csv":
        return _csv(linhas, ["data_hora", "fonte", "usuario", "metodo", "rota", "status", "duracao_ms",
                             "correlation_id", "detalhe"], "logs")
    return linhas


# claude-2 — V10 AUT-075: eficácia das rotinas (itens, exceções, minutos poupados, linha de base)
class MedidaRotinaIn(BaseModel):
    minutos_padrao_item: float = Field(ge=0, le=1440)
    linha_base_minutos_mes: int | None = Field(default=None, ge=0)


@router.get("/rotinas/eficacia")
def eficacia_rotinas_painel(dias: int = Query(30, ge=1, le=365), ctx: Contexto = Depends(perm("ADM_OPERACAO", "consultar")),
                            db: Session = Depends(get_db)):
    from app import eficacia_rotinas
    return eficacia_rotinas.painel(db, dias)


@router.put("/rotinas/{nome}/medida")
def configurar_medida_rotina(nome: str, dados: MedidaRotinaIn, ctx: Contexto = Depends(perm("ADM_OPERACAO", "alterar")),
                             db: Session = Depends(get_db)):
    from app import eficacia_rotinas
    r = eficacia_rotinas.configurar(db, nome, dados.minutos_padrao_item, dados.linha_base_minutos_mes)
    db.commit()
    return r
