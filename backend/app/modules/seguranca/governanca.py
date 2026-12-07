"""Governança de acessos: segregação de funções, concessões (permanentes e temporárias) com histórico,
solicitação com dupla aprovação, revisão periódica, desligamento, incidentes de segurança e log imutável.

Regras de serviço: levantam RegraNegocio (422), dão flush e nunca fazem commit.
"""
import json
import re
import secrets
from collections import defaultdict
from collections.abc import Iterable
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import relogio
from app.common import RegraNegocio
from app.modules.core.models import Usuario
from app.modules.seguranca.identidades_models import (
    AcessoTemporario, CampanhaRevisao, ConflitoSod, CredencialTecnica, Desligamento, DesligamentoSistema,
    ExcecaoSod, HistoricoConcessao, IdentidadeExterna, IncidenteSeguranca, ItemRevisao, LogImutavel, MfaUsuario,
    RegraSod, RotacaoCredencial, SessaoDetalhe, SolicitacaoAcesso,
)
from app.modules.seguranca.models import (
    Auditoria, AuditoriaAlteracao, Perfil, Sessao, UsuarioAcesso, UsuarioFilial,
)
from app.modules.seguranca.recursos import RECURSOS, SISTEMAS, recursos_do_sistema
from app.modules.seguranca.totp import sha256
from app.security import agora

MAX_TEMPORARIO_DIAS = 90
GRAVIDADES = ("BAIXA", "MEDIA", "ALTA", "CRITICA")


def _autor(db: Session) -> int | None:
    return db.info.get("usuario_id")


def usuario_ou_erro(db: Session, usuario_id: int, rotulo: str = "Usuário") -> Usuario:
    u = db.get(Usuario, usuario_id)
    if u is None:
        raise RegraNegocio(f"{rotulo} não encontrado")
    return u


# ---- histórico de concessões ------------------------------------------------------------------

def registrar_concessao(db: Session, *, usuario_id: int, coligada_id: int | None, sistema: str | None,
                        perfil_id: int | None, operacao: str, origem: str, supervisor: bool = False,
                        referencia: str | None = None, temporario_ate: datetime | None = None,
                        motivo: str | None = None) -> HistoricoConcessao:
    h = HistoricoConcessao(data_hora=agora(), usuario_id=usuario_id, coligada_id=coligada_id, sistema=sistema,
                           perfil_id=perfil_id, supervisor=supervisor, operacao=operacao, origem=origem,
                           referencia=referencia, temporario_ate=temporario_ate, autor_id=_autor(db),
                           motivo=(motivo or "")[:500] or None)
    db.add(h)
    return h


def registrar_diferenca_acessos(db: Session, usuario_id: int, antes: list[tuple], depois: list[tuple],
                                origem: str = "MANUAL") -> None:
    """antes/depois: (coligada_id, sistema, perfil_id, supervisor). Grava concessões, revogações e alterações."""
    a = {(c, s): (p, sup) for c, s, p, sup in antes}
    d = {(c, s): (p, sup) for c, s, p, sup in depois}
    for chave in sorted(set(a) | set(d), key=str):
        c, s = chave
        if chave not in a:
            registrar_concessao(db, usuario_id=usuario_id, coligada_id=c, sistema=s, perfil_id=d[chave][0],
                                supervisor=d[chave][1], operacao="CONCEDIDO", origem=origem)
        elif chave not in d:
            registrar_concessao(db, usuario_id=usuario_id, coligada_id=c, sistema=s, perfil_id=a[chave][0],
                                supervisor=a[chave][1], operacao="REVOGADO", origem=origem)
        elif a[chave] != d[chave]:
            registrar_concessao(db, usuario_id=usuario_id, coligada_id=c, sistema=s, perfil_id=d[chave][0],
                                supervisor=d[chave][1], operacao="ALTERADO", origem=origem,
                                motivo=f"antes: perfil {a[chave][0]}, supervisor {a[chave][1]}")


# ---- segregação de funções ----------------------------------------------------------------------

def validar_papel(papel: str) -> str:
    recurso, _, acao = (papel or "").strip().partition(":")
    recurso, acao = recurso.strip().upper(), acao.strip().lower()
    if recurso not in RECURSOS:
        raise RegraNegocio(f"Papel '{papel}': recurso inexistente (use RECURSO:acao, ex.: FIN_TITULOS:aprovar)")
    if acao != "*" and acao not in RECURSOS[recurso][2]:
        raise RegraNegocio(f"Papel '{papel}': ação '{acao}' não existe em {recurso}")
    return f"{recurso}:{acao}"


def _somar_perfil(db: Session, perms: dict[str, set[str]], sistema: str, perfil_id: int | None,
                  supervisor: bool) -> None:
    if supervisor:
        for r, acoes in recursos_do_sistema(sistema).items():
            perms.setdefault(r, set()).update(acoes)
    if perfil_id:
        perfil = db.get(Perfil, perfil_id)
        if perfil and perfil.ativo and perfil.sistema == sistema:
            for p in perfil.permissoes:
                perms.setdefault(p.recurso, set()).update(a for a in p.acoes.split(",") if a)


def temporarios_ativos(db: Session, usuario_id: int, coligada_id: int | None = None) -> list[AcessoTemporario]:
    momento = agora()
    stmt = select(AcessoTemporario).where(AcessoTemporario.usuario_id == usuario_id,
                                          AcessoTemporario.status == "ATIVO", AcessoTemporario.inicio <= momento,
                                          AcessoTemporario.fim > momento)
    if coligada_id is not None:
        stmt = stmt.where(AcessoTemporario.coligada_id == coligada_id)
    return list(db.scalars(stmt))


def perms_projetadas(db: Session, usuario_id: int, coligada_id: int, acessos: Iterable[tuple] | None = None,
                     extra: Iterable[tuple] = ()) -> dict[str, set[str]]:
    """Permissões que o usuário teria na coligada: acessos (sistema, perfil, supervisor) — os atuais quando
    None —, mais os temporários vigentes e o `extra` sendo concedido."""
    perms: dict[str, set[str]] = {}
    if acessos is None:
        acessos = [(a.sistema, a.perfil_id, a.supervisor) for a in db.scalars(select(UsuarioAcesso).where(
            UsuarioAcesso.usuario_id == usuario_id, UsuarioAcesso.coligada_id == coligada_id))]
    for sistema, perfil_id, supervisor in list(acessos) + list(extra):
        _somar_perfil(db, perms, sistema, perfil_id, supervisor)
    for t in temporarios_ativos(db, usuario_id, coligada_id):
        _somar_perfil(db, perms, t.sistema, t.perfil_id, False)
    return perms


def _tem(perms: dict[str, set[str]], papel: str) -> bool:
    recurso, _, acao = papel.partition(":")
    return bool(perms.get(recurso)) if acao == "*" else acao in perms.get(recurso, set())


def conflitos(db: Session, coligada_id: int, perms: dict[str, set[str]]) -> list[tuple[RegraSod, ConflitoSod]]:
    achados = []
    for regra in db.scalars(select(RegraSod).where(RegraSod.coligada_id == coligada_id, RegraSod.status == "ATIVA")):
        for c in regra.conflitos:
            if _tem(perms, c.papel_a) and _tem(perms, c.papel_b):
                achados.append((regra, c))
    return achados


def excecao_vigente(db: Session, regra_id: int, usuario_id: int, dia: date | None = None) -> ExcecaoSod | None:
    dia = dia or date.today()
    return db.scalars(select(ExcecaoSod).where(
        ExcecaoSod.regra_id == regra_id, ExcecaoSod.usuario_id == usuario_id, ExcecaoSod.status == "APROVADA",
        ExcecaoSod.vigencia_inicio <= dia, ExcecaoSod.vigencia_fim >= dia)).first()


def conflitos_sem_excecao(db: Session, usuario: Usuario, coligada_id: int,
                          perms: dict[str, set[str]]) -> list[tuple[RegraSod, ConflitoSod]]:
    if usuario.admin:  # administrador geral é acesso de emergência, acompanhado pela revisão periódica
        return []
    return [(r, c) for r, c in conflitos(db, coligada_id, perms) if not excecao_vigente(db, r.id, usuario.id)]


def descrever_conflitos(achados: list[tuple[RegraSod, ConflitoSod]]) -> str:
    return "; ".join(f"regra {r.codigo} ({c.papel_a} × {c.papel_b})" for r, c in achados)


def exigir_sem_conflito(db: Session, usuario: Usuario, coligada_id: int, perms: dict[str, set[str]]) -> None:
    achados = conflitos_sem_excecao(db, usuario, coligada_id, perms)
    if achados:
        raise RegraNegocio(f"Conflito de segregação de funções para {usuario.nome}: {descrever_conflitos(achados)}. "
                           "Ajuste o perfil ou obtenha exceção aprovada na matriz de segregação")


def exigir_perfil_sem_conflito(db: Session, perfil_sistema: str, permissoes: list[tuple[str, list[str]]]) -> None:
    """Um perfil que, sozinho, acumula as duas pontas de uma regra ativa não pode ser salvo."""
    perms: dict[str, set[str]] = {}
    for recurso, acoes in permissoes:
        perms.setdefault(recurso, set()).update(acoes)
    for regra in db.scalars(select(RegraSod).where(RegraSod.status == "ATIVA")):
        for c in regra.conflitos:
            if _tem(perms, c.papel_a) and _tem(perms, c.papel_b):
                raise RegraNegocio(f"O perfil acumula funções incompatíveis pela regra {regra.codigo} "
                                   f"({c.papel_a} × {c.papel_b}); separe-as em perfis distintos")


def validar_regra_sod(db: Session, coligada_id: int, codigo: str, conflitos_in: list[dict],
                      regra_id: int | None = None) -> list[dict]:
    if db.scalar(select(RegraSod.id).where(RegraSod.coligada_id == coligada_id, RegraSod.codigo == codigo,
                                           RegraSod.id != (regra_id or 0))):
        raise RegraNegocio("Código de regra já utilizado nesta coligada")
    if not conflitos_in:
        raise RegraNegocio("Informe ao menos um par de papéis incompatíveis")
    vistos, saida = set(), []
    for c in conflitos_in:
        a, b = validar_papel(c["papel_a"]), validar_papel(c["papel_b"])
        if a == b:
            raise RegraNegocio(f"Par inválido: {a} não conflita consigo mesmo")
        par = tuple(sorted((a, b)))
        if par in vistos:
            raise RegraNegocio(f"Par repetido: {a} × {b}")
        vistos.add(par)
        saida.append({**c, "papel_a": a, "papel_b": b})
    return saida


def analisar_coligada(db: Session, coligada_id: int) -> list[dict]:
    """Conflitos atuais de todos os usuários não administradores da coligada (com ou sem exceção)."""
    usuarios = set(db.scalars(select(UsuarioAcesso.usuario_id).where(UsuarioAcesso.coligada_id == coligada_id)))
    usuarios |= set(db.scalars(select(AcessoTemporario.usuario_id).where(
        AcessoTemporario.coligada_id == coligada_id, AcessoTemporario.status == "ATIVO")))
    saida = []
    for uid in sorted(usuarios):
        u = db.get(Usuario, uid)
        if u is None or u.admin or not u.ativo:
            continue
        for regra, c in conflitos(db, coligada_id, perms_projetadas(db, uid, coligada_id)):
            exc = excecao_vigente(db, regra.id, uid)
            saida.append({"usuario_id": uid, "usuario": u.nome, "regra_id": regra.id, "regra": regra.codigo,
                          "gravidade": regra.gravidade, "papel_a": c.papel_a, "papel_b": c.papel_b,
                          "excecao_id": exc.id if exc else None, "excecao_ate": exc.vigencia_fim if exc else None})
    return saida


def decidir_excecao(db: Session, exc: ExcecaoSod, aprovar: bool, decisor: Usuario, parecer: str | None) -> ExcecaoSod:
    if exc.status != "SOLICITADA":
        raise RegraNegocio("Somente exceção solicitada pode ser decidida")
    regra = db.get(RegraSod, exc.regra_id)
    if decisor.id in (exc.solicitante_id, exc.usuario_id) and regra.aprovacao_compliance:
        raise RegraNegocio("Quem solicita ou se beneficia da exceção não pode aprová-la (segregação)")
    if not aprovar and not (parecer and len(parecer.strip()) >= 5):
        raise RegraNegocio("Informe o parecer da reprovação")
    exc.status = "APROVADA" if aprovar else "REPROVADA"
    exc.aprovador_id, exc.decidido_em, exc.parecer = decisor.id, agora(), parecer
    db.flush()
    return exc


# ---- concessões ---------------------------------------------------------------------------------

def conceder_permanente(db: Session, usuario: Usuario, coligada_id: int, perfil: Perfil, origem: str,
                        referencia: str | None = None, motivo: str | None = None) -> UsuarioAcesso:
    """Põe o perfil no acesso do usuário ao sistema (troca o perfil se já houver acesso ao sistema)."""
    if not perfil.ativo:
        raise RegraNegocio("Perfil inativo não pode ser concedido")
    atual = db.scalars(select(UsuarioAcesso).where(UsuarioAcesso.usuario_id == usuario.id,
                                                   UsuarioAcesso.coligada_id == coligada_id,
                                                   UsuarioAcesso.sistema == perfil.sistema)).first()
    acessos = [(a.sistema, a.perfil_id, a.supervisor) for a in db.scalars(select(UsuarioAcesso).where(
        UsuarioAcesso.usuario_id == usuario.id, UsuarioAcesso.coligada_id == coligada_id,
        UsuarioAcesso.sistema != perfil.sistema))]
    acessos.append((perfil.sistema, perfil.id, atual.supervisor if atual else False))
    exigir_sem_conflito(db, usuario, coligada_id, perms_projetadas(db, usuario.id, coligada_id, acessos))
    if atual:
        if atual.perfil_id == perfil.id:
            return atual
        anterior = atual.perfil_id
        atual.perfil_id = perfil.id
        registrar_concessao(db, usuario_id=usuario.id, coligada_id=coligada_id, sistema=perfil.sistema,
                            perfil_id=perfil.id, supervisor=atual.supervisor, operacao="ALTERADO", origem=origem,
                            referencia=referencia, motivo=motivo or f"perfil anterior {anterior}")
    else:
        atual = UsuarioAcesso(usuario_id=usuario.id, coligada_id=coligada_id, sistema=perfil.sistema,
                              perfil_id=perfil.id, supervisor=False)
        db.add(atual)
        registrar_concessao(db, usuario_id=usuario.id, coligada_id=coligada_id, sistema=perfil.sistema,
                            perfil_id=perfil.id, operacao="CONCEDIDO", origem=origem, referencia=referencia,
                            motivo=motivo)
    db.flush()
    return atual


def revogar_acesso(db: Session, acesso: UsuarioAcesso, origem: str, referencia: str | None = None,
                   motivo: str | None = None) -> None:
    registrar_concessao(db, usuario_id=acesso.usuario_id, coligada_id=acesso.coligada_id, sistema=acesso.sistema,
                        perfil_id=acesso.perfil_id, supervisor=acesso.supervisor, operacao="REVOGADO", origem=origem,
                        referencia=referencia, motivo=motivo)
    db.delete(acesso)
    db.flush()


def conceder_temporario(db: Session, usuario: Usuario, coligada_id: int, perfil: Perfil, fim: datetime, motivo: str,
                        origem: str = "MANUAL", solicitacao_id: int | None = None,
                        inicio: datetime | None = None) -> AcessoTemporario:
    inicio = inicio or agora()
    if not usuario.ativo:
        raise RegraNegocio("Usuário inativo não recebe acesso temporário")
    if usuario.admin:
        raise RegraNegocio("Administrador já tem acesso total; acesso temporário não se aplica")
    if not perfil.ativo:
        raise RegraNegocio("Perfil inativo não pode ser concedido")
    if fim <= inicio:
        raise RegraNegocio("O fim do acesso temporário deve ser posterior ao início")
    if fim - inicio > timedelta(days=MAX_TEMPORARIO_DIAS):
        raise RegraNegocio(f"Acesso temporário limitado a {MAX_TEMPORARIO_DIAS} dias; use a solicitação de acesso "
                           "permanente")
    if not motivo or len(motivo.strip()) < 10:
        raise RegraNegocio("Justifique o acesso temporário (mínimo de 10 caracteres)")
    if db.scalar(select(AcessoTemporario.id).where(
            AcessoTemporario.usuario_id == usuario.id, AcessoTemporario.coligada_id == coligada_id,
            AcessoTemporario.perfil_id == perfil.id, AcessoTemporario.status == "ATIVO",
            AcessoTemporario.fim > inicio)):
        raise RegraNegocio("Já existe acesso temporário vigente deste perfil para o usuário")
    exigir_sem_conflito(db, usuario, coligada_id,
                        perms_projetadas(db, usuario.id, coligada_id, extra=[(perfil.sistema, perfil.id, False)]))
    t = AcessoTemporario(usuario_id=usuario.id, coligada_id=coligada_id, sistema=perfil.sistema, perfil_id=perfil.id,
                         inicio=inicio, fim=fim, motivo=motivo.strip(), origem=origem, solicitacao_id=solicitacao_id,
                         concedido_por=_autor(db), status="ATIVO")
    db.add(t)
    db.flush()
    registrar_concessao(db, usuario_id=usuario.id, coligada_id=coligada_id, sistema=perfil.sistema,
                        perfil_id=perfil.id, operacao="CONCEDIDO", origem="TEMPORARIO", referencia=f"TEMP-{t.id}",
                        temporario_ate=fim, motivo=motivo)
    return t


def revogar_temporario(db: Session, t: AcessoTemporario, motivo: str, operacao: str = "REVOGADO") -> None:
    if t.status != "ATIVO":
        raise RegraNegocio("Acesso temporário já encerrado")
    t.status = "REVOGADO" if operacao == "REVOGADO" else "EXPIRADO"
    t.revogado_em, t.motivo_revogacao = agora(), motivo[:255]
    registrar_concessao(db, usuario_id=t.usuario_id, coligada_id=t.coligada_id, sistema=t.sistema,
                        perfil_id=t.perfil_id, operacao=operacao, origem="TEMPORARIO", referencia=f"TEMP-{t.id}",
                        motivo=motivo)
    db.flush()


def expirar_vencidos(db: Session) -> dict:
    """Rotina: expira acessos temporários, exceções de SoD, exceções de MFA e credenciais técnicas vencidas."""
    momento, hoje = agora(), date.today()
    temporarios = list(db.scalars(select(AcessoTemporario).where(AcessoTemporario.status == "ATIVO",
                                                                 AcessoTemporario.fim <= momento)))
    for t in temporarios:
        revogar_temporario(db, t, "prazo do acesso temporário encerrado", operacao="EXPIRADO")
    excecoes = list(db.scalars(select(ExcecaoSod).where(ExcecaoSod.status == "APROVADA",
                                                        ExcecaoSod.vigencia_fim < hoje)))
    for e in excecoes:
        e.status = "EXPIRADA"
    credenciais = list(db.scalars(select(CredencialTecnica).where(CredencialTecnica.status == "ATIVA",
                                                                  CredencialTecnica.vigencia_fim < hoje)))
    for c in credenciais:
        c.status = "EXPIRADA"
    db.flush()
    return {"temporarios": len(temporarios), "excecoes_sod": len(excecoes), "credenciais": len(credenciais)}


# ---- solicitação de acesso (ERP-0362) ----------------------------------------------------------

def validar_solicitacao(db: Session, coligada_id: int, dados: dict) -> None:
    benef = usuario_ou_erro(db, dados["beneficiario_id"], "Beneficiário")
    if not benef.ativo:
        raise RegraNegocio("Beneficiário inativo")
    if benef.admin:
        raise RegraNegocio("Administrador já tem acesso total")
    perfil = db.get(Perfil, dados["perfil_id"])
    if perfil is None or not perfil.ativo:
        raise RegraNegocio("Perfil inexistente ou inativo")
    for campo, rotulo in (("gestor_aprovador_id", "Gestor aprovador"), ("seguranca_aprovador_id",
                                                                         "Aprovador da segurança")):
        u = usuario_ou_erro(db, dados[campo], rotulo)
        if not u.ativo:
            raise RegraNegocio(f"{rotulo} inativo")
        if u.id == benef.id:
            raise RegraNegocio(f"{rotulo} não pode ser o próprio beneficiário")
    if dados["gestor_aprovador_id"] == dados["seguranca_aprovador_id"]:
        raise RegraNegocio("Gestor e aprovador da segurança devem ser pessoas diferentes")
    prazo = dados.get("prazo_acesso")
    if prazo is not None:
        if prazo <= date.today():
            raise RegraNegocio("O prazo do acesso deve ser futuro")
        if prazo > date.today() + timedelta(days=MAX_TEMPORARIO_DIAS):
            raise RegraNegocio(f"Acesso com prazo limitado a {MAX_TEMPORARIO_DIAS} dias; deixe em branco para "
                               "acesso permanente")


def conflito_da_solicitacao(db: Session, s: SolicitacaoAcesso) -> str | None:
    benef, perfil = db.get(Usuario, s.beneficiario_id), db.get(Perfil, s.perfil_id)
    perms = perms_projetadas(db, benef.id, s.coligada_id, extra=[(perfil.sistema, perfil.id, False)])
    achados = conflitos_sem_excecao(db, benef, s.coligada_id, perms)
    bloqueantes = [(r, c) for r, c in achados if not r.excecao_permitida]
    if bloqueantes:
        raise RegraNegocio(f"Solicitação gera conflito sem exceção possível: {descrever_conflitos(bloqueantes)}")
    return descrever_conflitos(achados) or None


def decidir_solicitacao(db: Session, s: SolicitacaoAcesso, decisor: Usuario, aprovar: bool,
                        justificativa: str | None) -> SolicitacaoAcesso:
    if s.status == "APROVACAO_GESTOR":
        etapa, esperado = "GESTOR", s.gestor_aprovador_id
    elif s.status == "APROVACAO_SEG":
        etapa, esperado = "SEGURANCA", s.seguranca_aprovador_id
    else:
        raise RegraNegocio("Solicitação não está aguardando aprovação")
    if decisor.id != esperado:
        raise RegraNegocio("Somente o aprovador designado para a etapa pode decidir")
    if decisor.id in (s.solicitante_id, s.beneficiario_id):
        raise RegraNegocio("Solicitante ou beneficiário não pode aprovar o próprio acesso")
    if not aprovar and not (justificativa and len(justificativa.strip()) >= 5):
        raise RegraNegocio("Justifique a reprovação")
    s.etapas.append(_etapa(etapa, decisor.id, aprovar, justificativa))
    if not aprovar:
        s.status = "REPROVADA"
    elif etapa == "GESTOR":
        s.status = "APROVACAO_SEG"
    else:
        benef, perfil = db.get(Usuario, s.beneficiario_id), db.get(Perfil, s.perfil_id)
        ref = f"SOL-{s.numero}"
        if s.prazo_acesso:
            conceder_temporario(db, benef, s.coligada_id, perfil,
                                datetime.combine(s.prazo_acesso, datetime.max.time()).replace(microsecond=0),
                                s.justificativa, origem="SOLICITACAO", solicitacao_id=s.id)
        else:
            conceder_permanente(db, benef, s.coligada_id, perfil, "SOLICITACAO", ref, s.justificativa)
        s.status, s.concedida_em = "CONCEDIDA", agora()
    db.flush()
    return s


def _etapa(etapa: str, aprovador_id: int, aprovar: bool, justificativa: str | None):
    from app.modules.seguranca.identidades_models import EtapaSolicitacao
    return EtapaSolicitacao(etapa=etapa, aprovador_id=aprovador_id, decisao="APROVADO" if aprovar else "REPROVADO",
                            data=agora(), justificativa=justificativa)


# ---- revisão periódica (ERP-0363) ---------------------------------------------------------------

def iniciar_revisao(db: Session, c: CampanhaRevisao) -> CampanhaRevisao:
    if c.status != "RASCUNHO":
        raise RegraNegocio("Somente campanha em rascunho pode ser iniciada")
    if c.prazo < date.today():
        raise RegraNegocio("Prazo da campanha já venceu; ajuste antes de iniciar")
    stmt = select(UsuarioAcesso).where(UsuarioAcesso.coligada_id == c.coligada_id)
    if c.escopo != "TODOS":
        stmt = stmt.where(UsuarioAcesso.sistema == c.escopo)
    limite_uso = agora() - timedelta(days=90)
    perms_cache: dict[int, list] = {}
    for a in db.scalars(stmt.order_by(UsuarioAcesso.usuario_id, UsuarioAcesso.sistema)):
        u = db.get(Usuario, a.usuario_id)
        if u is None or u.admin:
            continue
        if u.id not in perms_cache:
            perms_cache[u.id] = conflitos_sem_excecao(db, u, c.coligada_id,
                                                      perms_projetadas(db, u.id, c.coligada_id))
        alertas = []
        if perms_cache[u.id]:
            alertas.append("conflito SoD: " + descrever_conflitos(perms_cache[u.id]))
        if not u.ativo:
            alertas.append("usuário inativo com acesso")
        elif u.ultimo_acesso is None or u.ultimo_acesso < limite_uso:
            alertas.append("sem uso há mais de 90 dias")
        c.itens.append(ItemRevisao(usuario_id=u.id, sistema=a.sistema, perfil_id=a.perfil_id, supervisor=a.supervisor,
                                   ultimo_acesso=u.ultimo_acesso, alerta="; ".join(alertas)[:200] or None))
    if not c.itens:
        raise RegraNegocio("Nenhum acesso no escopo da campanha")
    c.status, c.iniciada_em = "EM_ANDAMENTO", agora()
    db.flush()
    return c


def decidir_item_revisao(db: Session, c: CampanhaRevisao, item: ItemRevisao, decisor: Usuario, decisao: str,
                         motivo: str | None) -> ItemRevisao:
    if c.status != "EM_ANDAMENTO":
        raise RegraNegocio("Campanha não está em andamento")
    if not decisor.admin and decisor.id != c.gestor_revisor_id:
        raise RegraNegocio("Somente o gestor revisor da campanha decide os itens")
    if decisor.id == item.usuario_id:
        raise RegraNegocio("Ninguém revisa o próprio acesso")
    if decisao not in ("MANTER", "REVOGAR"):
        raise RegraNegocio("Decisão deve ser MANTER ou REVOGAR")
    if (decisao == "REVOGAR" or item.alerta) and not (motivo and len(motivo.strip()) >= 5):
        raise RegraNegocio("Informe o motivo (obrigatório para revogar ou manter acesso com alerta)")
    item.decisao, item.motivo, item.decidido_por, item.decidido_em = decisao, motivo, decisor.id, agora()
    db.flush()
    return item


def concluir_revisao(db: Session, c: CampanhaRevisao) -> CampanhaRevisao:
    if c.status != "EM_ANDAMENTO":
        raise RegraNegocio("Campanha não está em andamento")
    pendentes = [i for i in c.itens if i.decisao == "PENDENTE"]
    if pendentes:
        raise RegraNegocio(f"Há {len(pendentes)} acesso(s) sem decisão; revise todos antes de concluir")
    for i in c.itens:
        if i.decisao == "REVOGAR" and not i.aplicado:
            acesso = db.scalars(select(UsuarioAcesso).where(UsuarioAcesso.usuario_id == i.usuario_id,
                                                            UsuarioAcesso.coligada_id == c.coligada_id,
                                                            UsuarioAcesso.sistema == i.sistema)).first()
            if acesso:
                revogar_acesso(db, acesso, "REVISAO", f"REV-{c.numero}", i.motivo)
            i.aplicado = True
    c.status, c.data_conclusao = "CONCLUIDA", agora()
    db.flush()
    return c


def resumo_revisao(c: CampanhaRevisao) -> dict:
    return {"usuarios_revisados": len({i.usuario_id for i in c.itens if i.decisao != "PENDENTE"}),
            "usuarios_total": len({i.usuario_id for i in c.itens}),
            "excessos_detectados": sum(1 for i in c.itens if i.alerta),
            "revogacoes_pendentes": sum(1 for i in c.itens if i.decisao == "REVOGAR" and not i.aplicado)}


# ---- desligamento (ERP-0368) ---------------------------------------------------------------------

def fotografar_desligamento(db: Session, d: Desligamento) -> None:
    d.sistemas.clear()
    for a in db.scalars(select(UsuarioAcesso).where(UsuarioAcesso.usuario_id == d.usuario_id)):
        perfil = db.get(Perfil, a.perfil_id) if a.perfil_id else None
        d.sistemas.append(DesligamentoSistema(
            aplicacao=f"ERP {SISTEMAS.get(a.sistema, a.sistema)} (coligada {a.coligada_id})",
            acesso_antigo=(f"perfil {perfil.codigo}" if perfil else "") + (" + supervisor" if a.supervisor else ""),
            acao="REVOGAR"))
    for t in temporarios_ativos(db, d.usuario_id):
        d.sistemas.append(DesligamentoSistema(aplicacao=f"Acesso temporário TEMP-{t.id}",
                                              acesso_antigo=f"perfil {t.perfil_id} até {t.fim:%d/%m/%Y}",
                                              acao="REVOGAR"))
    sessoes = db.scalar(select(func.count()).select_from(Sessao).where(
        Sessao.usuario_id == d.usuario_id, Sessao.revogada.is_(False), Sessao.expira_em > agora()))
    d.sistemas.append(DesligamentoSistema(aplicacao="Sessões ativas", acesso_antigo=f"{sessoes} sessão(ões)",
                                          acao="REVOGAR" if d.revogar_sessoes else "MANTER"))
    vinculos = db.scalar(select(func.count()).select_from(IdentidadeExterna).where(
        IdentidadeExterna.usuario_id == d.usuario_id)) or 0
    mfa = db.scalar(select(func.count()).select_from(MfaUsuario).where(MfaUsuario.usuario_id == d.usuario_id)) or 0
    d.sistemas.append(DesligamentoSistema(aplicacao="Tokens, MFA e identidades externas (SSO/SCIM)",
                                          acesso_antigo=f"{mfa} MFA, {vinculos} vínculo(s)",
                                          acao="REVOGAR" if d.revogar_tokens else "MANTER"))
    creds = db.scalar(select(func.count()).select_from(CredencialTecnica).where(
        CredencialTecnica.responsavel_id == d.usuario_id, CredencialTecnica.status == "ATIVA")) or 0
    if creds:
        d.sistemas.append(DesligamentoSistema(aplicacao="Credenciais técnicas sob responsabilidade",
                                              acesso_antigo=f"{creds} credencial(is)", acao="TRANSFERIR"))
    from app.modules.workflow.models import PENDENTE, TarefaWorkflow
    tarefas = db.scalar(select(func.count()).select_from(TarefaWorkflow).where(
        TarefaWorkflow.aprovador_id == d.usuario_id, TarefaWorkflow.estado == PENDENTE)) \
        if hasattr(TarefaWorkflow, "aprovador_id") else 0
    if tarefas:
        d.sistemas.append(DesligamentoSistema(aplicacao="Tarefas de aprovação pendentes",
                                              acesso_antigo=f"{tarefas} tarefa(s)", acao="TRANSFERIR"))
    d.sistemas.append(DesligamentoSistema(aplicacao="Cadastro do usuário", acesso_antigo="ativo", acao="INATIVAR"))


def executar_desligamento(db: Session, d: Desligamento, executor: Usuario) -> Desligamento:
    if d.status != "CONFERIDO":
        raise RegraNegocio("O desligamento precisa ser conferido pelo RH/gestor antes da execução")
    if d.data_efetiva > date.today():
        raise RegraNegocio(f"Data efetiva {d.data_efetiva:%d/%m/%Y} ainda não chegou")
    u = db.get(Usuario, d.usuario_id)
    if u.id == executor.id:
        raise RegraNegocio("Você não pode executar o próprio desligamento")
    if u.admin and db.scalar(select(func.count()).select_from(Usuario).where(Usuario.admin, Usuario.ativo)) <= 1:
        raise RegraNegocio("O sistema precisa de ao menos um administrador ativo")
    ref, momento = f"DESL-{d.id}", agora()
    resultados: dict[str, str] = {}
    n_acessos = 0
    for a in list(db.scalars(select(UsuarioAcesso).where(UsuarioAcesso.usuario_id == u.id))):
        revogar_acesso(db, a, "DESLIGAMENTO", ref, d.motivo_alteracao)
        n_acessos += 1
    db.execute(UsuarioFilial.__table__.delete().where(UsuarioFilial.usuario_id == u.id))
    for t in temporarios_ativos(db, u.id):
        revogar_temporario(db, t, f"desligamento {ref}")
    for t in db.scalars(select(AcessoTemporario).where(AcessoTemporario.usuario_id == u.id,
                                                       AcessoTemporario.status == "ATIVO")):
        t.status, t.revogado_em, t.motivo_revogacao = "REVOGADO", momento, f"desligamento {ref}"
    for e in db.scalars(select(ExcecaoSod).where(ExcecaoSod.usuario_id == u.id,
                                                 ExcecaoSod.status.in_(("SOLICITADA", "APROVADA")))):
        e.status = "REVOGADA"
    resultados["ERP"] = f"{n_acessos} acesso(s) revogado(s)"
    n_sessoes = 0
    if d.revogar_sessoes:
        for s in db.scalars(select(Sessao).where(Sessao.usuario_id == u.id, Sessao.revogada.is_(False))):
            s.revogada = True
            n_sessoes += 1
            det = db.scalars(select(SessaoDetalhe).where(SessaoDetalhe.sessao_id == s.id)).first()
            if det:
                det.revogada_em, det.revogada_por, det.motivo_revogacao = momento, executor.id, f"desligamento {ref}"
    resultados["Sessões"] = f"{n_sessoes} sessão(ões) encerrada(s)" if d.revogar_sessoes else "mantidas"
    if d.revogar_tokens:
        db.execute(MfaUsuario.__table__.delete().where(MfaUsuario.usuario_id == u.id))
        n = db.execute(IdentidadeExterna.__table__.delete().where(IdentidadeExterna.usuario_id == u.id)).rowcount
        resultados["Tokens"] = f"MFA removido; {n} vínculo(s) externo(s) removido(s)"
    else:
        resultados["Tokens"] = "mantidos"
    creds = list(db.scalars(select(CredencialTecnica).where(CredencialTecnica.responsavel_id == u.id,
                                                            CredencialTecnica.status == "ATIVA")))
    if creds:
        if d.transferir_tarefas_para_id:
            for c in creds:
                c.responsavel_id = d.transferir_tarefas_para_id
            resultados["Credenciais"] = f"{len(creds)} transferida(s) ao usuário {d.transferir_tarefas_para_id}"
        else:
            resultados["Credenciais"] = f"{len(creds)} sem novo responsável: transfira na tela de credenciais"
    resultados["Tarefas"] = ("transferir pela delegação de aprovação (Aprovações > Delegações) para o usuário "
                             f"{d.transferir_tarefas_para_id}" if d.transferir_tarefas_para_id
                             else "sem destinatário informado")
    u.ativo = False
    if u.acesso_fim is None or u.acesso_fim > d.data_efetiva:
        u.acesso_fim = d.data_efetiva
    for linha in d.sistemas:
        if linha.aplicacao.startswith("ERP") or linha.aplicacao.startswith("Acesso temporário"):
            linha.resultado = "revogado"
        elif linha.aplicacao == "Sessões ativas":
            linha.resultado = resultados["Sessões"]
        elif linha.aplicacao.startswith("Tokens"):
            linha.resultado = resultados["Tokens"]
        elif linha.aplicacao.startswith("Credenciais"):
            linha.resultado = resultados.get("Credenciais")
        elif linha.aplicacao.startswith("Tarefas"):
            linha.resultado = resultados["Tarefas"]
        elif linha.aplicacao == "Cadastro do usuário":
            linha.resultado = "usuário inativado"
    d.status, d.executado_em = "EXECUTADO", momento
    db.flush()
    return d


# ---- incidentes de segurança (ERP-0367) ----------------------------------------------------------

TRANSICOES_INCIDENTE = {
    "investigar": ("ABERTO", "EM_INVESTIGACAO"),
    "conter": ("EM_INVESTIGACAO", "CONTIDO"),
    "erradicar": ("CONTIDO", "ERRADICADO"),
    "encerrar": ("ERRADICADO", "ENCERRADO"),
}


def novo_id_incidente(db: Session, coligada_id: int) -> str:
    from app.modules.core.service import proximo_numero_coligada
    ano = date.today().year
    return f"SEC-{ano}-{proximo_numero_coligada(db, coligada_id, f'SEG_INC_{ano}'):04d}"


def transicionar_incidente(db: Session, inc: IncidenteSeguranca, acao: str, revogar_sessoes_de: list[int] = (),
                           motivo: str | None = None) -> IncidenteSeguranca:
    if acao == "cancelar":
        if inc.status not in ("ABERTO", "EM_INVESTIGACAO"):
            raise RegraNegocio("Somente incidente aberto ou em investigação pode ser cancelado")
        if not motivo or len(motivo.strip()) < 10:
            raise RegraNegocio("Informe o motivo do cancelamento (falso positivo, duplicidade...)")
        inc.status, inc.licoes_aprendidas = "CANCELADO", f"Cancelado: {motivo}"
        db.flush()
        return inc
    de, para = TRANSICOES_INCIDENTE[acao]
    if inc.status != de:
        raise RegraNegocio(f"Ação '{acao}' exige o incidente em {de.replace('_', ' ').lower()}")
    if acao == "conter":
        if not (inc.medidas_contencao and len(inc.medidas_contencao.strip()) >= 10):
            raise RegraNegocio("Registre as medidas de contenção antes de marcar o incidente como contido")
        for uid in revogar_sessoes_de:
            for s in db.scalars(select(Sessao).where(Sessao.usuario_id == uid, Sessao.revogada.is_(False))):
                s.revogada = True
        inc.contido_em = agora()
    if acao == "erradicar" and not (inc.causa_raiz and len(inc.causa_raiz.strip()) >= 10):
        raise RegraNegocio("Registre a causa raiz antes de erradicar")
    if acao == "encerrar":
        abertas = [a for a in inc.acoes if not a.concluida or not a.evidencia]
        if abertas:
            raise RegraNegocio(f"{len(abertas)} ação(ões) sem conclusão ou sem evidência")
        if inc.severidade in ("ALTA", "CRITICA") and not (inc.licoes_aprendidas and inc.licoes_aprendidas.strip()):
            raise RegraNegocio("Incidente de severidade alta/crítica exige lições aprendidas para encerrar")
        inc.encerrado_em = agora()
    inc.status = para
    db.flush()
    return inc


def detectar_forca_bruta(db: Session, limite: int = 10, janela_min: int = 60) -> int:
    """Abre incidente automático quando um login acumula `limite` falhas na janela (uma vez por hora/login)."""
    from app.modules.core.models import Coligada
    desde = agora() - timedelta(minutes=janela_min)
    coligada_id = db.scalar(select(Coligada.id).order_by(Coligada.id))
    if coligada_id is None:
        return 0
    abertos = 0
    for email, total in db.execute(select(Auditoria.usuario_email, func.count()).where(
            Auditoria.metodo == "LOGIN", Auditoria.status == 401, Auditoria.data_hora >= desde)
            .group_by(Auditoria.usuario_email)):
        if not email or total < limite:
            continue
        chave = f"LOGIN:{email}:{agora():%Y%m%d%H}"[:80]
        if db.scalar(select(IncidenteSeguranca.id).where(IncidenteSeguranca.chave_deteccao == chave)):
            continue
        responsavel = db.scalar(select(Usuario.id).where(Usuario.admin, Usuario.ativo).order_by(Usuario.id))
        db.add(IncidenteSeguranca(
            coligada_id=coligada_id, id_incidente=novo_id_incidente(db, coligada_id),
            titulo=f"Possível força bruta no login {email}"[:150], origem_deteccao="AUTOMATICO", severidade="MEDIA",
            data_descoberta=agora(), ativos_afetados=f"Conta {email}; tela de login",
            responsavel_investigacao_id=responsavel, chave_deteccao=chave,
            medidas_contencao="Bloqueio automático pela política de tentativas"))
        from app.vigilancia import alertar_admins  # claude-2 — 07/12/2026: o incidente agora também avisa
        alertar_admins(db, f"Possível força bruta no login {email}",
                       f"{total} tentativas de senha erradas em {janela_min} min. Veja em Segurança → Incidentes.",
                       chave=chave, link="/seguranca/incidentes")
        abertos += 1
    db.flush()
    return abertos


# ---- credenciais técnicas (ERP-0361) ---------------------------------------------------------------

def gerar_token_scim(c: CredencialTecnica) -> str:
    segredo = secrets.token_urlsafe(32)
    c.segredo_hash = sha256(segredo)
    return f"{c.id_credencial}.{segredo}"


def validar_referencia_cofre(ref: str | None) -> str:
    ref = (ref or "").strip()
    if not re.match(r"^(vault|cofre|env|aws-sm|azure-kv)://\S{3,}$", ref) and not re.match(r"^env:[A-Z0-9_]{3,}$", ref):
        raise RegraNegocio("Informe a referência do segredo no cofre (vault://..., cofre://..., env:NOME); "
                           "o segredo em si nunca é gravado no ERP")
    return ref


def rotacionar(db: Session, c: CredencialTecnica, operador: Usuario, nova_referencia: str | None,
               novo_segredo: str | None) -> str | None:
    if c.status != "ATIVA":
        raise RegraNegocio("Somente credencial ativa pode ser rotacionada")
    token = None
    if c.tipo == "SCIM":
        token = gerar_token_scim(c)
        resultado = "novo token SCIM emitido; token anterior revogado"
    elif c.tipo == "OIDC":
        if not novo_segredo or len(novo_segredo) < 8:
            raise RegraNegocio("Informe o novo client secret emitido pelo provedor de identidade")
        from app.modules.seguranca.identidades_models import ProvedorIdentidade
        from app.modules.seguranca.totp import cifrar
        prov = db.get(ProvedorIdentidade, c.provedor_id)
        prov.client_secret = cifrar(novo_segredo)
        resultado = f"client secret do provedor {prov.codigo} substituído"
    else:
        nova = validar_referencia_cofre(nova_referencia)
        if nova == c.cofre_segredo:
            raise RegraNegocio("A nova referência do cofre deve ser diferente da atual")
        c.cofre_segredo = nova
        resultado = "referência do cofre atualizada para a nova versão do segredo"
    c.proxima_rotacao = date.today() + timedelta(days=c.periodicidade_dias)
    c.rotacoes.append(RotacaoCredencial(data=agora(), operador_id=operador.id, resultado=resultado, revogada=True))
    db.flush()
    return token


def autenticar_scim(db: Session, token: str | None) -> CredencialTecnica | None:
    if not token or "." not in token:
        return None
    ident, _, segredo = token.partition(".")
    c = db.scalars(select(CredencialTecnica).where(CredencialTecnica.id_credencial == ident,
                                                   CredencialTecnica.tipo == "SCIM")).first()
    hoje = date.today()
    if (c is None or c.status != "ATIVA" or not c.segredo_hash or c.vigencia_inicio > hoje
            or (c.vigencia_fim and c.vigencia_fim < hoje)):
        return None
    import hmac
    if not hmac.compare_digest(c.segredo_hash, sha256(segredo)):
        return None
    if c.ultimo_uso is None or agora() - c.ultimo_uso > timedelta(seconds=30):
        c.ultimo_uso = agora()
    return c


# ---- log imutável (ERP-0366) -------------------------------------------------------------------------

SENSIVEIS = re.compile(r"senha|segredo|secret|token|cpf|pis|salario|pfx|chave_hash|codigos_recuperacao", re.I)
NAO_SELAR = {"seg_log_imutavel"}


def _canon(dados) -> str:
    return json.dumps(dados, ensure_ascii=False, sort_keys=True, default=str, separators=(",", ":"))


def _hash_evento(e: LogImutavel) -> str:
    return sha256(e.hash_anterior + _canon({
        "sequencia": e.sequencia, "entidade": e.entidade, "registro_id": e.registro_id, "tipo": e.tipo_evento,
        "usuario_id": e.usuario_id, "ts": e.timestamp_utc.isoformat(timespec="seconds"),
        "justificativa": e.justificativa, "antes": e.valor_antes, "depois": e.valor_depois,
        "campos": e.campos_alterados, "documento_id": e.documento_id, "origem_ids": e.origem_ids,
        "origem_hash": e.origem_hash}))


def _ultimo(db: Session) -> LogImutavel | None:
    return db.scalars(select(LogImutavel).order_by(LogImutavel.sequencia.desc()).limit(1)).first()


def _anexar(db: Session, **campos) -> LogImutavel:
    ultimo = _ultimo(db)
    e = LogImutavel(sequencia=(ultimo.sequencia + 1) if ultimo else 1,
                    hash_anterior=ultimo.hash_evento if ultimo else "0" * 64, **campos)
    e.timestamp_utc = e.timestamp_utc.replace(microsecond=0)
    e.hash_evento = _hash_evento(e)
    db.add(e)
    db.flush()
    return e


def _origem_hash(linhas: list[AuditoriaAlteracao]) -> str:
    return sha256(_canon([[a.id, a.tabela, a.registro_id, a.operacao, a.campo, a.valor_anterior, a.valor_novo,
                           a.usuario_id, a.data_hora.isoformat(timespec="seconds")] for a in linhas]))


def registrar_evento(db: Session, *, entidade: str, tipo_evento: str, justificativa: str, registro_id: str | None,
                     valor_antes: dict | None, valor_depois: dict | None, documento_id: str | None) -> LogImutavel:
    if not justificativa or len(justificativa.strip()) < 10:
        raise RegraNegocio("Evento operacional exige justificativa com ao menos 10 caracteres")
    campos = []
    for k in sorted(set(valor_antes or {}) | set(valor_depois or {})):
        antes, depois = (valor_antes or {}).get(k), (valor_depois or {}).get(k)
        if antes != depois:
            sens = bool(SENSIVEIS.search(k))
            campos.append({"campo": k, "anterior": "***" if sens and antes is not None else antes,
                           "novo": "***" if sens and depois is not None else depois, "sensivel": sens})
    mascara = lambda d: {k: ("***" if SENSIVEIS.search(k) and v is not None else v) for k, v in (d or {}).items()}  # noqa: E731
    return _anexar(db, entidade=entidade[:60], registro_id=registro_id, tipo_evento=tipo_evento[:20],
                   usuario_id=_autor(db), timestamp_utc=relogio.agora_utc(), justificativa=justificativa.strip(),
                   valor_antes=_canon(mascara(valor_antes)) if valor_antes is not None else None,
                   valor_depois=_canon(mascara(valor_depois)) if valor_depois is not None else None,
                   campos_alterados=_canon(campos), documento_id=documento_id)


def selar(db: Session, limite: int = 1000) -> dict:  # lotes curtos: o atraso alcança em poucas rodadas
    """Copia para o livro encadeado as alterações de dados ainda não seladas (agrupadas por registro e instante)."""
    desde = db.scalar(select(func.max(LogImutavel.origem_ate))) or 0
    linhas = list(db.scalars(select(AuditoriaAlteracao).where(AuditoriaAlteracao.id > desde,
                                                              AuditoriaAlteracao.tabela.not_in(NAO_SELAR))
                             .order_by(AuditoriaAlteracao.id).limit(limite)))
    grupos: dict[tuple, list[AuditoriaAlteracao]] = defaultdict(list)
    for a in linhas:
        grupos[(a.tabela, a.registro_id, a.operacao, a.usuario_id, a.data_hora.replace(microsecond=0))].append(a)
    eventos = 0
    for (tabela, registro, operacao, usuario_id, instante), grupo in sorted(grupos.items(), key=lambda g: g[1][0].id):
        campos, antes, depois = [], {}, {}
        for a in grupo:
            if a.campo:
                sens = bool(SENSIVEIS.search(a.campo)) or a.valor_novo == "***"
                ant, nov = ("***", "***") if sens else (a.valor_anterior, a.valor_novo)
                campos.append({"campo": a.campo, "anterior": ant, "novo": nov, "sensivel": sens})
                antes[a.campo], depois[a.campo] = ant, nov
        _anexar(db, entidade=tabela, registro_id=registro, tipo_evento=operacao, usuario_id=usuario_id,
                timestamp_utc=relogio.para_utc_sem_fuso(instante),  # data_hora da auditoria é local
                justificativa=None, valor_antes=_canon(antes) if antes else None,
                valor_depois=_canon(depois) if depois else None, campos_alterados=_canon(campos),
                documento_id=None, origem_ids=",".join(str(a.id) for a in grupo), origem_ate=max(a.id for a in grupo),
                origem_hash=_origem_hash(grupo))
        eventos += 1
    return {"alteracoes_lidas": len(linhas), "eventos_selados": eventos,
            "ultimo_hash": (_ultimo(db).hash_evento if eventos else None)}


def verificar_cadeia(db: Session) -> dict:
    from app.modules.seguranca.retencao import LeitorArquivos  # claude-1 — produção: origem arquivada pela retenção
    divergencias, anterior, esperado_seq, total, arquivados = [], "0" * 64, 1, 0, 0
    leitor: LeitorArquivos | None = None
    for e in db.scalars(select(LogImutavel).order_by(LogImutavel.sequencia)):
        total += 1
        if e.sequencia != esperado_seq:
            divergencias.append({"sequencia": e.sequencia, "problema": f"lacuna: esperado {esperado_seq}"})
        if e.hash_anterior != anterior:
            divergencias.append({"sequencia": e.sequencia, "problema": "encadeamento rompido (hash anterior)"})
        if _hash_evento(e) != e.hash_evento:
            divergencias.append({"sequencia": e.sequencia, "problema": "conteúdo do evento alterado"})
        if e.origem_ids:
            ids = [int(i) for i in e.origem_ids.split(",")]
            origem = list(db.scalars(select(AuditoriaAlteracao).where(AuditoriaAlteracao.id.in_(ids))
                                     .order_by(AuditoriaAlteracao.id)))
            arquivada, problema = False, None
            if len(origem) != len(ids):  # parte (ou toda) a origem pode ter ido para o arquivo da retenção
                leitor = leitor or LeitorArquivos(db)
                faltam = sorted(set(ids) - {a.id for a in origem})
                linhas, problema = leitor.linhas(faltam)
                if linhas is not None:
                    origem, arquivada = sorted(origem + linhas, key=lambda a: a.id), True
            if problema:
                divergencias.append({"sequencia": e.sequencia,
                                     "problema": f"registro de auditoria de origem arquivado: {problema}"})
            elif len(origem) != len(ids):
                divergencias.append({"sequencia": e.sequencia, "problema": "registro de auditoria de origem excluído"})
            elif _origem_hash(origem) != e.origem_hash:
                divergencias.append({"sequencia": e.sequencia, "problema": "registro de auditoria de origem "
                                     + ("arquivado alterado" if arquivada else "alterado")})
            elif arquivada:
                arquivados += 1
        anterior, esperado_seq = e.hash_evento, e.sequencia + 1
    return {"integro": not divergencias, "eventos": total, "ultimo_hash": anterior if total else None,
            "divergencias": divergencias, "eventos_origem_arquivada": arquivados, "verificado_em": agora()}
