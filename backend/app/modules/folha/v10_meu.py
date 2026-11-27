"""V10 pacote D2 — Meu espaço: início (MEU-T01), jornada e ausências (MEU-T06), documentos (V10-MEU-07) e
perfil e acessos (MEU-T12). Tudo é do PRÓPRIO usuário: nenhuma consulta recebe o id de outra pessoa."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy import ForeignKey, String, UniqueConstraint, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base
from app.modules.folha.models import Ferias, Funcionario, IdentidadeFuncionario

DIAS_SEMANA = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
IDIOMAS = ("pt-BR", "en-US", "es-ES")


class CienciaComunicado(Base):
    """Ciência do colaborador num comunicado do RH (quem leu e quando)."""
    __tablename__ = "rh_comunicado_ciencias"
    __table_args__ = (UniqueConstraint("comunicado_id", "usuario_id", name="uq_ciencia_comunicado"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    comunicado_id: Mapped[int] = mapped_column(ForeignKey("rh_comunicados.id", ondelete="CASCADE"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    em: Mapped[datetime]


class PreferenciaUsuario(Base):
    """Preferências do próprio usuário (idioma). Uma linha por usuário."""
    __tablename__ = "usuario_preferencias"

    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), primary_key=True)
    idioma: Mapped[str] = mapped_column(String(5), default="pt-BR")


def _meu_funcionario(db: Session, usuario_id: int) -> Funcionario | None:
    v = db.scalar(select(IdentidadeFuncionario.funcionario_id).where(
        IdentidadeFuncionario.usuario_id == usuario_id, IdentidadeFuncionario.status == "VINCULADA"))
    return db.get(Funcionario, v) if v else None


# ---- MEU-T06: jornada e ausências ----------------------------------------------------------------------

def _escala_out(escala) -> dict | None:
    if escala is None:
        return None
    return {"id": escala.id, "codigo": escala.codigo, "descricao": escala.descricao, "tipo": escala.tipo_jornada,
            "carga_semanal": float(escala.carga_semanal), "intervalo_minutos": escala.intervalo_minutos,
            "dias": [{"dia": DIAS_SEMANA[d.dia_semana], "entrada": f"{d.entrada:%H:%M}" if d.entrada else None,
                      "saida": f"{d.saida:%H:%M}" if d.saida else None} for d in escala.dias]}


def jornada(db: Session, ctx) -> dict:
    """Escala vigente, próxima troca, férias programadas e afastamentos do próprio colaborador."""
    from app.modules.folha import ponto
    from app.modules.folha.rh_models import Afastamento, Escala, EscalaFuncionario
    f = _meu_funcionario(db, ctx.usuario.id)
    if f is None:
        return {"vinculado": False, "aviso": "Seu usuário não está vinculado a um funcionário: peça ao RH."}
    hoje = date.today()
    atual = ponto.escala_vigente(db, f.id, hoje)
    proxima = db.scalar(select(EscalaFuncionario).where(EscalaFuncionario.funcionario_id == f.id,
                                                        EscalaFuncionario.inicio > hoje)
                        .order_by(EscalaFuncionario.inicio))
    ferias = [x for x in db.scalars(select(Ferias).where(Ferias.funcionario_id == f.id, Ferias.status == "CALCULADA")
                                    .order_by(Ferias.inicio_gozo))
              if x.inicio_gozo + timedelta(days=x.dias - 1) >= hoje]
    afast = [a for a in db.scalars(select(Afastamento).where(
        Afastamento.funcionario_id == f.id, Afastamento.status != "CANCELADO").order_by(Afastamento.data_inicio))
        if (a.data_retorno or a.previsao_retorno or hoje) >= hoje]
    return {"vinculado": True, "funcionario": f.nome,
            "escala": _escala_out(atual),
            "proxima_escala": ({"inicio": proxima.inicio, "escala": _escala_out(db.get(Escala, proxima.escala_id))}
                               if proxima else None),
            "ferias": [{"inicio": x.inicio_gozo, "fim": x.inicio_gozo + timedelta(days=x.dias - 1), "dias": x.dias}
                       for x in ferias],
            "afastamentos": [{"tipo": a.tipo, "inicio": a.data_inicio,
                              "retorno": a.data_retorno or a.previsao_retorno, "status": a.status} for a in afast]}


def conflito_ferias(db: Session, ctx, inicio: date, dias: int) -> dict:
    """Colegas do mesmo departamento ausentes no período pedido (férias ou afastamento). Só a quantidade para o
    colaborador; os nomes só para quem consulta férias do RH."""
    from app.modules.folha import ponto
    from app.modules.folha.rh_comum import ferias_no_periodo
    if dias < 1 or dias > 60:
        raise RegraNegocio("Informe de 1 a 60 dias")
    f = _meu_funcionario(db, ctx.usuario.id)
    if f is None:
        raise RegraNegocio("Seu usuário não está vinculado a um funcionário")
    fim = inicio + timedelta(days=dias - 1)
    ausentes = []
    for c in db.scalars(select(Funcionario).where(Funcionario.departamento_id == f.departamento_id,
                                                  Funcionario.filial_id == f.filial_id, Funcionario.id != f.id,
                                                  Funcionario.situacao == "ATIVO")):
        if ferias_no_periodo(db, c.id, inicio, fim) or ponto.sobreposicao_afastamento(db, c.id, inicio, fim):
            ausentes.append(c.nome)
    total = db.scalar(select(func.count()).select_from(Funcionario).where(
        Funcionario.departamento_id == f.departamento_id, Funcionario.filial_id == f.filial_id,
        Funcionario.situacao == "ATIVO")) or 1
    ver_nomes = ctx.pode("RH_FERIAS", "consultar") or ctx.pode("RH_FUNCIONARIOS", "consultar")
    return {"inicio": inicio, "fim": fim, "colegas_ausentes": len(ausentes),
            "equipe": total, "conflito": len(ausentes) * 2 >= total and len(ausentes) > 0,
            "nomes": ausentes if ver_nomes else None}


# ---- MEU-T01: início ------------------------------------------------------------------------------------

def inicio(db: Session, ctx) -> dict:
    """Uma só chamada para a página inicial do Meu espaço."""
    from app.modules.workflow import notificacoes, service as wf
    u = ctx.usuario
    f = _meu_funcionario(db, u.id)
    tarefas = wf.minhas_tarefas(db, u, ctx.coligada.id)[:5]
    notifs = notificacoes.minhas(db, u.id, True, 5)
    j = jornada(db, ctx) if f else None
    return {
        "usuario": {"id": u.id, "nome": u.nome, "email": u.email},
        "empresa": ctx.coligada.nome_fantasia or ctx.coligada.razao_social,
        "filial": (ctx.filial.nome_fantasia or ctx.filial.razao_social) if ctx.filial else None,
        "vinculado": f is not None,
        "aviso": None if f else "Seu perfil ainda não está vinculado a um funcionário: peça ao RH para vincular "
                                "(cargo, jornada e holerite aparecem depois disso).",
        "colaborador": ({"matricula": f.matricula, "cargo": f.cargo.descricao, "departamento": f.departamento.descricao,
                         "admissao": f.data_admissao} if f else None),
        "escala": j["escala"] if j and j.get("vinculado") else None,
        "ferias": j["ferias"][:1] if j and j.get("vinculado") else [],
        "tarefas": tarefas,
        "notificacoes": [{"id": n.id, "tipo": n.tipo, "titulo": n.titulo, "mensagem": n.mensagem, "link": n.link,
                          "criada_em": n.criada_em} for n in notifs],
    }


# ---- V10-MEU-07: meus documentos -----------------------------------------------------------------------

def _comunicados_visiveis(db: Session, ctx, f: Funcionario | None):
    from app.modules.folha.rh_models import Comunicado
    hoje = date.today()
    q = select(Comunicado).where(Comunicado.coligada_id == ctx.coligada.id, Comunicado.publicado_em <= hoje,
                                 (Comunicado.expira_em.is_(None)) | (Comunicado.expira_em >= hoje))
    if f is not None:
        q = q.where((Comunicado.filial_id.is_(None)) | (Comunicado.filial_id == f.filial_id))
    else:
        q = q.where(Comunicado.filial_id.is_(None))
    return list(db.scalars(q.order_by(Comunicado.publicado_em.desc(), Comunicado.id.desc())))


def documentos(db: Session, ctx) -> dict:
    from app.modules.corporativo import service as corp
    from app.modules.documentos.models import Envelope, Signatario
    from app.modules.folha import portal
    from app.modules.folha import dossie
    u = ctx.usuario
    f = _meu_funcionario(db, u.id)
    lidos = set(db.scalars(select(CienciaComunicado.comunicado_id).where(CienciaComunicado.usuario_id == u.id)))
    envelopes = db.execute(select(Envelope, Signatario).join(Signatario, Signatario.envelope_id == Envelope.id).where(
        Signatario.usuario_id == u.id, Signatario.estado == "PENDENTE", Envelope.estado == "EM_ASSINATURA")
        .order_by(Envelope.prazo)).all()
    return {
        "informes_rendimentos": [d for d in (dossie.listar(db, f.id) if f else [])
                                 if d["categoria"] == "INFORME_RENDIMENTOS" and d["estado"] == "PUBLICADO"],
        "holerites": [{"id": h.id, "tipo": h.tipo, "ano": h.ano, "mes": h.mes}
                      for h in (portal.holerites_disponiveis(db, f) if f else [])],
        "politicas_pendentes": corp.pendentes_do_usuario(db, u.id),
        "comunicados": [{"id": c.id, "titulo": c.titulo, "texto": c.texto, "publicado_em": c.publicado_em,
                         "ciente": c.id in lidos} for c in _comunicados_visiveis(db, ctx, f)],
        "assinaturas": [{"envelope_id": e.id, "titulo": e.titulo, "prazo": e.prazo, "signatario_id": s.id}
                        for e, s in envelopes],
    }


def dar_ciencia_comunicado(db: Session, ctx, comunicado_id: int) -> CienciaComunicado:
    f = _meu_funcionario(db, ctx.usuario.id)
    visiveis = {c.id for c in _comunicados_visiveis(db, ctx, f)}
    if comunicado_id not in visiveis:
        raise RegraNegocio("Comunicado inexistente, expirado ou fora do seu público")
    c = db.scalar(select(CienciaComunicado).where(CienciaComunicado.comunicado_id == comunicado_id,
                                                  CienciaComunicado.usuario_id == ctx.usuario.id))
    if c is None:
        c = CienciaComunicado(comunicado_id=comunicado_id, usuario_id=ctx.usuario.id, em=datetime.now())
        db.add(c)
        db.flush()
    return c


# ---- MEU-T12: meu perfil e acessos ---------------------------------------------------------------------

def perfil_e_acessos(db: Session, ctx) -> dict:
    from app.modules.seguranca.models import Perfil, Sessao, UsuarioAcesso
    u = ctx.usuario
    agora = datetime.now()
    acessos = [{"sistema": a.sistema, "perfil": db.get(Perfil, a.perfil_id).nome if a.perfil_id else None,
                "supervisor": a.supervisor} for a in db.scalars(select(UsuarioAcesso).where(
                    UsuarioAcesso.usuario_id == u.id, UsuarioAcesso.coligada_id == ctx.coligada.id))]
    sessoes = [{"id": s.id, "criada_em": s.criada_em, "ultimo_uso": s.ultimo_uso, "ip": s.ip}
               for s in db.scalars(select(Sessao).where(Sessao.usuario_id == u.id, Sessao.revogada.is_(False),
                                                        Sessao.expira_em > agora).order_by(Sessao.id.desc()).limit(20))]
    pref = db.get(PreferenciaUsuario, u.id)
    f = _meu_funcionario(db, u.id)
    return {"usuario": {"id": u.id, "nome": u.nome, "email": u.email, "ultimo_acesso": u.ultimo_acesso},
            "colaborador": f.nome if f else None,
            "acessos": acessos,
            "permissoes": {r: sorted(a) for r, a in ctx.perms.items() if a},
            "sessoes": sessoes,
            "mfa": {"disponivel": False, "motivo": "Segundo fator ainda não contratado"},
            "idioma": pref.idioma if pref else "pt-BR", "idiomas": list(IDIOMAS)}


def definir_idioma(db: Session, ctx, idioma: str) -> str:
    if idioma not in IDIOMAS:
        raise RegraNegocio(f"Idioma inválido. Use: {', '.join(IDIOMAS)}")
    pref = db.get(PreferenciaUsuario, ctx.usuario.id)
    if pref is None:
        pref = PreferenciaUsuario(usuario_id=ctx.usuario.id, idioma=idioma)
        db.add(pref)
    pref.idioma = idioma
    db.flush()
    return idioma


def solicitar_acesso(db: Session, ctx, perfil_id: int, justificativa: str):
    """O colaborador pede um perfil para si: o gestor vem do organograma e a segurança é outra pessoa. Nada é
    concedido aqui, e ninguém aprova o próprio acesso."""
    from app.modules.core.service import proximo_numero_coligada
    from app.modules.folha.v10_pessoas import aprovador_seguranca
    from app.modules.seguranca.identidades_models import SolicitacaoAcesso
    from app.modules.seguranca.models import Perfil
    from app.modules.desenvolvimento import service as dev
    u = ctx.usuario
    if len((justificativa or "").strip()) < 10:
        raise RegraNegocio("Justificativa: informe ao menos 10 caracteres")
    perfil = db.get(Perfil, perfil_id)
    if perfil is None or not perfil.ativo:
        raise RegraNegocio("Perfil inexistente ou inativo")
    f = _meu_funcionario(db, u.id)
    g = dev.gestor_sugerido(db, ctx.coligada.id, f.id) if f else None
    gestor = (g or {}).get("usuario_id")
    if not gestor or gestor == u.id:
        raise RegraNegocio("Seu gestor não está definido no organograma: peça ao RH para cadastrá-lo")
    seguranca = aprovador_seguranca(db, ctx.coligada.id, {u.id, gestor})
    if seguranca is None:
        raise RegraNegocio("Não há aprovador de segurança disponível para o seu pedido")
    em_curso = db.scalar(select(SolicitacaoAcesso).where(
        SolicitacaoAcesso.beneficiario_id == u.id, SolicitacaoAcesso.perfil_id == perfil_id,
        SolicitacaoAcesso.status.in_(("RASCUNHO", "APROVACAO_GESTOR", "APROVACAO_SEG"))))
    if em_curso:
        return em_curso
    s = SolicitacaoAcesso(coligada_id=ctx.coligada.id, solicitante_id=u.id, beneficiario_id=u.id,
                          sistema=perfil.sistema, perfil_id=perfil_id, justificativa=justificativa.strip()[:1000],
                          gestor_aprovador_id=gestor, seguranca_aprovador_id=seguranca, status="RASCUNHO",
                          numero=proximo_numero_coligada(db, ctx.coligada.id, "SEG_SOLICITACAO"))
    db.add(s)
    db.flush()
    from app.modules.seguranca import governanca as gov
    try:
        s.conflito_sod = gov.conflito_da_solicitacao(db, s)
        s.status = "APROVACAO_GESTOR"
    except RegraNegocio as e:  # conflito de segregação sem exceção: fica em rascunho com o motivo
        s.conflito_sod = str(e)[:500]
    db.flush()
    return s
