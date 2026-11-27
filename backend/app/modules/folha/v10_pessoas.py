"""V10 pacote D2 — pessoas: onboarding na efetivação (AUT-004), acesso na mudança de cargo (AUT-079) e proposta de
escala (AUT-061). Nada aqui concede acesso sozinho: o que é privilegiado ou novo vira solicitação para aprovação de
outras pessoas (gestor + segurança), como no restante da governança de acessos."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from types import SimpleNamespace

from sqlalchemy import JSON, ForeignKey, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped
from app.modules.folha.models import Cargo, Funcionario, IdentidadeFuncionario


# ---- solicitação de acesso (aprovada por outras pessoas) -----------------------------------------------

def aprovador_seguranca(db: Session, coligada_id: int, excluir: set[int]) -> int | None:
    """Primeiro usuário ativo que pode aprovar solicitações de acesso e não é nenhum dos `excluir`."""
    from app.modules.core.models import Usuario
    from app.modules.seguranca.models import Perfil, PerfilPermissao, UsuarioAcesso
    ids = list(db.scalars(select(Usuario.id).where(Usuario.ativo.is_(True), Usuario.admin.is_(True))))
    ids += list(db.scalars(select(UsuarioAcesso.usuario_id).join(Perfil, Perfil.id == UsuarioAcesso.perfil_id)
                           .join(PerfilPermissao, PerfilPermissao.perfil_id == Perfil.id)
                           .where(UsuarioAcesso.coligada_id == coligada_id, PerfilPermissao.recurso == "SEG_SOLICITACOES",
                                  PerfilPermissao.acoes.like("%aprovar%"))))
    for i in dict.fromkeys(ids):
        u = db.get(Usuario, i)
        if i not in excluir and u is not None and u.ativo:
            return i
    return None


def abrir_solicitacao_acesso(db: Session, ctx, beneficiario_id: int, perfil_id: int, justificativa: str):
    """Cria (e envia ao gestor) a solicitação de acesso; devolve (solicitação | None, aviso). Idempotente: se já há
    solicitação em curso do mesmo perfil para o beneficiário, devolve a existente."""
    from app.modules.core.service import proximo_numero_coligada
    from app.modules.seguranca import governanca as gov
    from app.modules.seguranca.identidades_models import SolicitacaoAcesso
    from app.modules.seguranca.models import Perfil
    perfil = db.get(Perfil, perfil_id)
    if perfil is None or not perfil.ativo:
        return None, "perfil inexistente ou inativo"
    em_curso = db.scalar(select(SolicitacaoAcesso).where(
        SolicitacaoAcesso.beneficiario_id == beneficiario_id, SolicitacaoAcesso.perfil_id == perfil_id,
        SolicitacaoAcesso.status.in_(("RASCUNHO", "APROVACAO_GESTOR", "APROVACAO_SEG"))))
    if em_curso:
        return em_curso, None
    gestor = ctx.usuario.id
    seguranca = aprovador_seguranca(db, ctx.coligada.id, {beneficiario_id, gestor})
    if seguranca is None or gestor == beneficiario_id:
        return None, "sem aprovador de segurança disponível (cadastre quem aprova acessos)"
    s = SolicitacaoAcesso(coligada_id=ctx.coligada.id, solicitante_id=gestor, beneficiario_id=beneficiario_id,
                          sistema=perfil.sistema, perfil_id=perfil_id, justificativa=justificativa[:1000],
                          gestor_aprovador_id=gestor, seguranca_aprovador_id=seguranca, status="RASCUNHO",
                          numero=proximo_numero_coligada(db, ctx.coligada.id, "SEG_SOLICITACAO"))
    db.add(s)
    db.flush()
    try:
        s.conflito_sod = gov.conflito_da_solicitacao(db, s)
        s.status = "APROVACAO_GESTOR"
    except RegraNegocio as e:  # conflito de segregação sem exceção: fica em rascunho com o motivo
        s.conflito_sod = str(e)[:500]
    db.flush()
    return s, None


# ---- AUT-004: efetivação da admissão -------------------------------------------------------------------

def pos_efetivacao(db: Session, ctx, a, f: Funcionario, usuario_id: int | None, perfil_privilegiado: bool) -> dict:
    """Onboarding pelo modelo do cargo, trilhas obrigatórias e (se privilegiado) o pedido de acesso inicial."""
    from app.modules.desenvolvimento import pessoas as dev_pessoas, universidade
    from app.modules.desenvolvimento.models_extra import ModeloOnboarding, Onboarding, TrilhaAprendizagem
    out: dict = {"onboarding_id": None, "trilhas_matriculadas": [], "acesso_solicitacao": None, "avisos": []}
    ja = db.scalar(select(Onboarding).where(Onboarding.funcionario_id == f.id))
    if ja:
        out["onboarding_id"] = ja.id
    else:
        modelos = list(db.scalars(select(ModeloOnboarding).where(
            ModeloOnboarding.coligada_id == ctx.coligada.id, ModeloOnboarding.ativo.is_(True))
            .order_by(ModeloOnboarding.id)))
        modelo = next((m for m in modelos if m.cargo_id == f.cargo_id), None) or next(
            (m for m in modelos if m.cargo_id is None), None)
        if modelo:
            o = dev_pessoas.iniciar_onboarding(db, ctx, SimpleNamespace(
                funcionario_id=f.id, modelo_id=modelo.id, padrinho_id=None, inicio=f.data_admissao))
            out["onboarding_id"] = o.id
        else:
            out["avisos"].append("nenhum modelo de onboarding ativo para o cargo")
    # trilhas obrigatórias do cargo = trilhas publicadas cujo público é o cargo do funcionário
    for t in db.scalars(select(TrilhaAprendizagem).where(
            TrilhaAprendizagem.coligada_id == ctx.coligada.id, TrilhaAprendizagem.publico_cargo_id == f.cargo_id,
            TrilhaAprendizagem.status == "PUBLICADA")):
        try:
            with db.begin_nested():
                m = universidade.matricular(db, t, [f.id], ctx.filiais_ids, f.data_admissao)
            out["trilhas_matriculadas"].append(t.codigo)
        except RegraNegocio:
            continue  # já matriculado (idempotente)
    if perfil_privilegiado and usuario_id and a.perfil_acesso_id:
        s, aviso = abrir_solicitacao_acesso(
            db, ctx, usuario_id, a.perfil_acesso_id,
            f"Acesso inicial privilegiado da admissão {a.numero} ({f.nome}): depende de aprovação")
        out["acesso_solicitacao"] = {"numero": s.numero, "status": s.status} if s else None
        if aviso:
            out["avisos"].append("acesso privilegiado pendente: " + aviso)
    return out


# ---- AUT-079: mudança de cargo/departamento ------------------------------------------------------------

def ajustar_acesso_por_movimentacao(db: Session, ctx, f: Funcionario, m) -> dict | None:
    """Cargo/departamento mudou com usuário vinculado: solicita o perfil padrão do novo cargo e abre revisão dos
    perfis atuais. Não concede nem revoga nada sozinho."""
    from app.modules.core.service import proximo_numero_coligada
    from app.modules.seguranca.identidades_models import CampanhaRevisao, ItemRevisao
    from app.modules.seguranca.models import UsuarioAcesso
    if all(m.anterior.get(k) == m.novo.get(k) for k in ("cargo_id", "departamento_id")):
        return None
    usuario_id = db.scalar(select(IdentidadeFuncionario.usuario_id).where(
        IdentidadeFuncionario.funcionario_id == f.id, IdentidadeFuncionario.status == "VINCULADA"))
    if usuario_id is None:
        return None
    out: dict = {"solicitacao": None, "revisao": None, "avisos": []}
    cargo = db.get(Cargo, f.cargo_id)
    atual = {a.sistema: a for a in db.scalars(select(UsuarioAcesso).where(UsuarioAcesso.usuario_id == usuario_id))}
    padrao = getattr(cargo, "perfil_padrao_id", None)
    if padrao:
        ja_tem = any(a.perfil_id == padrao for a in atual.values())
        if not ja_tem:
            s, aviso = abrir_solicitacao_acesso(
                db, ctx, usuario_id, padrao, f"Mudança de cargo de {f.nome} para {cargo.descricao} "
                f"(movimentação {m.id}): perfil padrão do novo cargo")
            out["solicitacao"] = {"id": s.id, "numero": s.numero, "status": s.status} if s else None
            if aviso:
                out["avisos"].append(aviso)
    titulo = f"Revisão por mudança de cargo — movimentação {m.id}"
    camp = db.scalar(select(CampanhaRevisao).where(CampanhaRevisao.coligada_id == ctx.coligada.id,
                                                   CampanhaRevisao.campanha == titulo))
    if camp is None and atual:
        camp = CampanhaRevisao(coligada_id=ctx.coligada.id, campanha=titulo, escopo="TODOS",
                               gestor_revisor_id=ctx.usuario.id, prazo=date.today() + timedelta(days=30),
                               status="EM_ANDAMENTO", iniciada_em=datetime.now(),
                               numero=proximo_numero_coligada(db, ctx.coligada.id, "SEG_REVISAO"))
        for a in atual.values():
            camp.itens.append(ItemRevisao(usuario_id=usuario_id, sistema=a.sistema, perfil_id=a.perfil_id,
                                          supervisor=a.supervisor,
                                          alerta="mudança de cargo/departamento: confirmar se o acesso continua"))
        db.add(camp)
        db.flush()
    if camp is not None:
        out["revisao"] = {"id": camp.id, "numero": camp.numero, "itens": len(camp.itens)}
    return out


# ---- AUT-061: proposta de escala -----------------------------------------------------------------------

class PropostaEscala(Timestamped, Base):
    """Rascunho de escala sugerido pelo sistema; só vira atribuição quando o gestor aprova."""
    __tablename__ = "rh_propostas_escala"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    escala_id: Mapped[int] = mapped_column(ForeignKey("rh_escalas.id"))
    departamento_id: Mapped[int] = mapped_column(ForeignKey("departamentos.id"))
    competencia_id: Mapped[int | None] = mapped_column(ForeignKey("rh_competencias.id"))
    nivel_minimo: Mapped[int] = mapped_column(default=1)
    inicio: Mapped[date]
    fim: Mapped[date]
    quantidade: Mapped[int | None]
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO")  # RASCUNHO | APROVADA | REPROVADA
    itens: Mapped[list] = mapped_column(JSON, default=list)  # [{funcionario_id, nome, escalar, motivo}]
    proponente_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    decisor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None]
    observacao: Mapped[str | None] = mapped_column(Text)


def _interjornada(db: Session, f: Funcionario, escala, inicio: date, feriados: set[date]) -> str | None:
    """11h entre a última saída da escala anterior e a primeira entrada da nova (CLT art. 66)."""
    from app.modules.folha import ponto
    anterior = None
    for k in range(1, 8):
        d = inicio - timedelta(days=k)
        e = ponto.escala_vigente(db, f.id, d)
        if e is None:
            continue
        try:
            j = ponto.jornada_do_dia(e, d, feriados)
        except TypeError:
            j = None
        if j:
            anterior = j[1]
            break
    proxima = None
    for k in range(0, 7):
        try:
            j = ponto.jornada_do_dia(escala, inicio + timedelta(days=k), feriados)
        except TypeError:
            j = None
        if j:
            proxima = j[0]
            break
    if anterior and proxima and proxima - anterior < timedelta(hours=11):
        horas = (proxima - anterior).total_seconds() / 3600
        return f"interjornada de {horas:.1f}h entre a escala atual e a nova (mínimo 11h, CLT art. 66)"
    return None


def propor_escala(db: Session, ctx, dados) -> PropostaEscala:
    from app.modules.desenvolvimento.models import Competencia, Proficiencia
    from app.modules.folha import ponto
    from app.modules.folha.models import Departamento
    from app.modules.folha.rh_comum import ferias_no_periodo
    from app.modules.folha.rh_models import Escala, EscalaFuncionario
    filial = ctx.exigir_filial()
    escala = db.get(Escala, dados.escala_id)
    if escala is None or not escala.ativa:
        raise RegraNegocio("Escala inexistente ou inativa")
    if dados.fim < dados.inicio:
        raise RegraNegocio("Fim do período anterior ao início")
    if dados.inicio <= date.today():
        raise RegraNegocio("A proposta é para um período futuro")
    if db.get(Departamento, dados.departamento_id) is None:
        raise RegraNegocio("Departamento inexistente")
    if dados.competencia_id and db.get(Competencia, dados.competencia_id) is None:
        raise RegraNegocio("Competência inexistente")
    feriados = ponto._feriados(db, dados.inicio.year) | ponto._feriados(db, dados.fim.year)
    itens, escalados = [], 0
    for f in db.scalars(select(Funcionario).where(Funcionario.filial_id == filial.id,
                                                  Funcionario.departamento_id == dados.departamento_id)
                        .order_by(Funcionario.nome)):
        motivo = None
        if f.situacao != "ATIVO" or (f.data_demissao and f.data_demissao <= dados.fim):
            motivo = "não está ativo no período"
        elif f.data_admissao > dados.inicio:
            motivo = "admissão posterior ao início"
        elif ferias_no_periodo(db, f.id, dados.inicio, dados.fim):
            motivo = "férias no período"
        elif ponto.sobreposicao_afastamento(db, f.id, dados.inicio, dados.fim):
            motivo = "afastamento no período"
        elif (v := ponto.escala_vigente(db, f.id, dados.inicio)) and v.id == escala.id:
            motivo = "já está nesta escala"
        elif dados.competencia_id and not db.scalar(select(Proficiencia.id).where(
                Proficiencia.funcionario_id == f.id, Proficiencia.competencia_id == dados.competencia_id,
                Proficiencia.status == "VALIDA", Proficiencia.nivel >= dados.nivel_minimo,
                (Proficiencia.validade.is_(None)) | (Proficiencia.validade >= dados.fim))):
            motivo = "sem a competência exigida válida no período"
        else:
            motivo = _interjornada(db, f, escala, dados.inicio, feriados)
        escalar = motivo is None and (dados.quantidade is None or escalados < dados.quantidade)
        if motivo is None and not escalar:
            motivo = "elegível, mas fora da quantidade pedida"
        escalados += 1 if escalar else 0
        itens.append({"funcionario_id": f.id, "nome": f.nome, "escalar": escalar, "motivo": motivo})
    if not itens:
        raise RegraNegocio("Nenhum funcionário no departamento da filial")
    p = PropostaEscala(filial_id=filial.id, escala_id=escala.id, departamento_id=dados.departamento_id,
                       competencia_id=dados.competencia_id, nivel_minimo=dados.nivel_minimo, inicio=dados.inicio,
                       fim=dados.fim, quantidade=dados.quantidade, itens=itens, proponente_id=ctx.usuario.id)
    db.add(p)
    db.flush()
    return p


def decidir_proposta(db: Session, ctx, p: PropostaEscala, aprovar: bool, observacao: str | None) -> PropostaEscala:
    from app.modules.folha import ponto
    from app.modules.folha.rh_models import Escala
    if p.status != "RASCUNHO":
        raise RegraNegocio("Proposta já decidida")
    if p.proponente_id == ctx.usuario.id:
        raise RegraNegocio("Quem propôs a escala não a aprova: o gestor decide")
    if aprovar:
        escala = db.get(Escala, p.escala_id)
        for i in p.itens:
            if i["escalar"]:
                f = db.get(Funcionario, i["funcionario_id"])
                try:
                    ponto.atribuir_escala(db, f, escala, p.inicio)
                except RegraNegocio as e:
                    raise RegraNegocio(f"{f.nome}: {e}")
    p.status, p.decisor_id, p.decidido_em = ("APROVADA" if aprovar else "REPROVADA"), ctx.usuario.id, datetime.now()
    p.observacao = (observacao or None)
    db.flush()
    return p
