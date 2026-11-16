"""Portal do colaborador (autoatendimento pelo vínculo usuário ↔ funcionário), painel de RH e auditoria
trabalhista. Sem commit (a rota confirma)."""
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q, ultimo_dia_mes
from app.modules.folha.models import (
    Ferias, Folha, Funcionario, Holerite, IdentidadeFuncionario, LancamentoFolha, Rescisao,
)
from app.modules.folha.rh_comum import motivo_valido, somar_meses
from app.modules.folha.rh_models import (
    Afastamento, ApuracaoPonto, AvaliacaoDesempenho, BancoHoras, Beneficio, Comunicado, EventoESocial,
    ExameOcupacional, RequisicaoVaga, ResultadoTreinamento, SolicitacaoColaborador,
)

TIPOS_SOLICITACAO = ("FERIAS", "ALTERACAO_CADASTRAL", "DECLARACAO", "ABONO_PONTO", "DUVIDA_HOLERITE", "OUTROS",
                     "TROCA_ESCALA")  # V10-MEU-06
CAMPOS_EDITAVEIS = ("banco", "agencia", "conta", "telefone", "email", "dependentes_irrf")


# ---- portal do colaborador ------------------------------------------------------------------------

def meu_funcionario(db: Session, ctx) -> Funcionario:
    v = db.scalar(select(IdentidadeFuncionario).where(IdentidadeFuncionario.usuario_id == ctx.usuario.id,
                                                      IdentidadeFuncionario.status == "VINCULADA"))
    if v is None:
        raise RegraNegocio("Seu usuário não está vinculado a um funcionário (Identidades e desligamento)")
    return db.get(Funcionario, v.funcionario_id)


def holerites_disponiveis(db: Session, f: Funcionario) -> list[Holerite]:
    """Recibos publicados: folhas fechadas, férias e rescisão (folha aberta ainda pode mudar)."""
    hs = db.scalars(select(Holerite).outerjoin(Folha, Folha.id == Holerite.folha_id).where(
        Holerite.funcionario_id == f.id, (Holerite.folha_id.is_(None)) | (Folha.status == "FECHADA"))
        .order_by(Holerite.ano.desc(), Holerite.mes.desc(), Holerite.id.desc()))
    return list(hs)


def saldo_ferias(db: Session, f: Funcionario) -> dict:
    from app.modules.folha import calculo as calc
    from app.modules.folha.service import periodos_aquisitivos
    periodos = periodos_aquisitivos(db, f, date.today())
    vencido = sum(p["saldo"] for p in periodos if p["completo"])
    aberto = next((p for p in periodos if not p["completo"]), None)
    proporcional = Decimal(0)
    if aberto:
        proporcional = q(Decimal(calc.dias_ferias_direito(0)) * calc.avos_ferias(aberto["inicio"], date.today()) / 12)
    return {"dias_vencidos": vencido, "dias_proporcionais": float(proporcional),
            "proximo_concessivo": next((p["concessivo_fim"] for p in periodos if p["completo"] and p["saldo"] > 0),
                                       None)}


def meu_resumo(db: Session, ctx) -> dict:
    f = meu_funcionario(db, ctx)
    hoje = date.today()
    solicitacoes = list(db.scalars(select(SolicitacaoColaborador).where(SolicitacaoColaborador.funcionario_id == f.id)
                                   .order_by(SolicitacaoColaborador.id.desc())))
    comunicados = db.scalars(select(Comunicado).where(
        Comunicado.coligada_id == ctx.coligada.id, (Comunicado.filial_id.is_(None)) | (Comunicado.filial_id == f.filial_id),
        Comunicado.publicado_em <= hoje, (Comunicado.expira_em.is_(None)) | (Comunicado.expira_em >= hoje))
        .order_by(Comunicado.publicado_em.desc()))
    beneficios = db.scalars(select(Beneficio).where(Beneficio.funcionario_id == f.id, Beneficio.status == "ATIVO"))
    avaliacoes = db.scalars(select(AvaliacaoDesempenho).where(AvaliacaoDesempenho.funcionario_id == f.id,
                                                              AvaliacaoDesempenho.status.in_(("CONCLUIDA", "CIENTE"))))
    return {
        "funcionario": {"id": f.id, "matricula": f.matricula, "nome": f.nome, "cargo": f.cargo.descricao,
                        "departamento": f.departamento.descricao, "admissao": f.data_admissao, "banco": f.banco,
                        "agencia": f.agencia, "conta": f.conta, "telefone": f.telefone, "email": f.email,
                        "dependentes_irrf": f.dependentes_irrf},
        "holerites": [{"id": h.id, "tipo": h.tipo, "ano": h.ano, "mes": h.mes, "liquido": float(h.liquido)}
                      for h in holerites_disponiveis(db, f)],
        "solicitacoes_abertas": sum(1 for s in solicitacoes if s.estado == "ABERTA"),
        "solicitacoes": [solicitacao_out(s) for s in solicitacoes],
        "beneficios": [{"id": b.id, "tipo": b.tipo, "plano": b.plano, "operadora": b.operadora,
                        "valor_empregado": float(b.valor_empregado)} for b in beneficios],
        "comunicados": [{"id": c.id, "titulo": c.titulo, "texto": c.texto, "publicado_em": c.publicado_em}
                        for c in comunicados],
        "avaliacoes": [{"id": a.id, "ciclo": a.ciclo, "nota_final": float(a.nota_final or 0),
                        "classificacao": a.classificacao, "feedback": a.feedback, "status": a.status}
                       for a in avaliacoes],
        "saldo_ferias": saldo_ferias(db, f),
    }


def solicitacao_out(s: SolicitacaoColaborador) -> dict:
    return {c.key: getattr(s, c.key) for c in SolicitacaoColaborador.__table__.columns}


def abrir_solicitacao(db: Session, ctx, dados) -> SolicitacaoColaborador:
    f = meu_funcionario(db, ctx)
    if f.situacao != "ATIVO":
        raise RegraNegocio("Funcionário desligado")
    extra = dict(dados.dados or {})
    if dados.tipo == "ALTERACAO_CADASTRAL":
        invalidos = set(extra) - set(CAMPOS_EDITAVEIS)
        if not extra or invalidos:
            raise RegraNegocio(f"Campos alteráveis pelo portal: {', '.join(CAMPOS_EDITAVEIS)}")
        if "banco" in extra and (not str(extra["banco"]).isdigit() or len(str(extra["banco"])) != 3):
            raise RegraNegocio("Banco deve ter 3 dígitos")
    if dados.tipo == "FERIAS":
        try:
            inicio = date.fromisoformat(str(extra.get("inicio")))
            dias = int(extra.get("dias"))
        except (TypeError, ValueError):
            raise RegraNegocio("Informe início (aaaa-mm-dd) e dias das férias")
        if inicio <= date.today():
            raise RegraNegocio("Início das férias deve ser futuro")
        if dias < 5:
            raise RegraNegocio("Período mínimo de férias: 5 dias (CLT art. 134 §1º)")
        if dias > saldo_ferias(db, f)["dias_vencidos"]:
            raise RegraNegocio("Dias solicitados acima do saldo de férias adquirido")
        extra["substituto_nome"] = _substituto(db, f, extra.get("substituto_id"), inicio, inicio + timedelta(days=dias - 1))
    if dados.tipo == "TROCA_ESCALA":
        from app.modules.folha.rh_models import Escala
        esc = db.get(Escala, extra.get("escala_id")) if str(extra.get("escala_id") or "").isdigit() else None
        try:
            ini = date.fromisoformat(str(extra.get("inicio")))
        except (TypeError, ValueError):
            raise RegraNegocio("Informe a escala desejada (escala_id) e a data de início (aaaa-mm-dd)")
        if esc is None or not esc.ativa:
            raise RegraNegocio("Escala inexistente ou inativa")
        if ini <= date.today():
            raise RegraNegocio("A troca de escala deve começar em data futura")
        extra["escala_codigo"] = esc.codigo
    s = SolicitacaoColaborador(filial_id=f.filial_id, funcionario_id=f.id, tipo=dados.tipo, data=date.today(),
                               descricao=motivo_valido(dados.descricao, "Descrição", 5), dados=extra or None,
                               estado="ABERTA")
    db.add(s)
    db.flush()
    if dados.tipo in ETAPA_GESTOR:
        _abrir_etapa_gestor(db, ctx, f, s)
    return s


ETAPA_GESTOR = ("FERIAS", "TROCA_ESCALA")


def _substituto(db: Session, f: Funcionario, sid, inicio: date, fim: date) -> str:
    """V10-MEU-06: quem cobre o colaborador é obrigatório, ativo, outra pessoa e sem férias sobrepostas."""
    from app.modules.folha.rh_comum import sobrepoe
    sub = db.get(Funcionario, int(sid)) if str(sid or "").isdigit() else None
    if sub is None:
        raise RegraNegocio("Informe o substituto durante as férias (substituto_id)")
    if sub.id == f.id:
        raise RegraNegocio("O substituto deve ser outra pessoa")
    if sub.situacao != "ATIVO" or sub.filial_id != f.filial_id:
        raise RegraNegocio("O substituto deve estar ativo na mesma filial")
    for fe in db.scalars(select(Ferias).where(Ferias.funcionario_id == sub.id, Ferias.status == "CALCULADA")):
        if sobrepoe(fe.inicio_gozo, fe.inicio_gozo + timedelta(days=fe.dias - 1), inicio, fim):
            raise RegraNegocio(f"{sub.nome} também estará de férias nesse período; indique outro substituto")
    return sub.nome


def _abrir_etapa_gestor(db: Session, ctx, f: Funcionario, s: SolicitacaoColaborador) -> None:
    """Etapa do gestor pelo workflow (nível 'chefe da área') antes do DP; sem chefe no organograma, segue direto ao DP."""
    from app.modules.corporativo.service import gestor_da_area
    from app.modules.workflow import service as wf
    from app.modules.workflow.models import NivelAlcada, ProcessoWorkflow
    g = gestor_da_area(db, ctx.coligada.id, funcionario_id=f.id)
    if g is None or g.get("usuario_id") == ctx.usuario.id:
        s.dados = {**(s.dados or {}), "etapa_gestor": "SEM_GESTOR"}
        return
    p = db.scalars(select(ProcessoWorkflow).where(ProcessoWorkflow.codigo == "RH_SOLICITACAO_GESTOR")).first()
    if p is None:
        p = ProcessoWorkflow(codigo="RH_SOLICITACAO_GESTOR", descricao="Etapa do gestor nas solicitações do colaborador",
                             entidade="RH_SOLICITACAO")
        db.add(p)
        db.flush()
    if not db.scalar(select(NivelAlcada.id).where(NivelAlcada.processo_id == p.id, NivelAlcada.coligada_id == ctx.coligada.id)):
        db.add(NivelAlcada(processo_id=p.id, coligada_id=ctx.coligada.id, sequencia=1, descricao="Gestor da área",
                           chefe_area=True))
        db.flush()
    inst = wf.abrir(db, codigo_processo="RH_SOLICITACAO_GESTOR", coligada_id=ctx.coligada.id, filial_id=f.filial_id,
                    documento_tipo="RH_SOLICITACAO", documento_id=s.id, solicitante_id=ctx.usuario.id,
                    descricao=f"{s.tipo.replace('_', ' ').title()} de {f.nome}: {s.descricao}"[:200],
                    documento_numero=str(s.id))
    s.dados = {**(s.dados or {}), "etapa_gestor": "AGUARDANDO", "workflow_id": inst.id}
    # claude-2 — V10 pacote D2 (MEU-T06): conflito da equipe acompanha o pedido do pacote D.
    if s.tipo == "FERIAS":
        from app.modules.folha.v10_meu import conflito_ferias
        from app.modules.workflow.notificacoes import notificar
        conflito = conflito_ferias(db, ctx, date.fromisoformat(s.dados["inicio"]), int(s.dados["dias"]))
        s.dados = {**s.dados, "conflito_equipe": {k: v for k, v in conflito.items()
                   if k in ("colegas_ausentes", "equipe", "conflito")}}
        if conflito["colegas_ausentes"]:
            notificar(db, g["usuario_id"], "FERIAS_EQUIPE", f"Férias de {f.nome}: sobreposição na equipe"[:150],
                      f"Pedido de {s.dados['dias']} dias a partir de {s.dados['inicio']}. "
                      f"Há {conflito['colegas_ausentes']} colega(s) ausente(s) no período; confira a cobertura.",
                      "/workflow/tarefas", f"ferias-equipe:{s.id}", "AVISO", "RH_SOLICITACAO", s.id)


def _conferir_etapa_gestor(db: Session, s: SolicitacaoColaborador, aprovar: bool, usuario_id: int) -> None:
    from app.modules.workflow import service as wf
    inst = wf.instancia_do_documento(db, "RH_SOLICITACAO", s.id) if (s.dados or {}).get("workflow_id") else None
    if inst is None or not aprovar:
        if inst is not None and inst.estado == "EM_APROVACAO":
            wf.cancelar(db, inst, usuario_id, "Solicitação recusada pelo DP")
        return
    if inst.estado == "EM_APROVACAO":
        raise RegraNegocio("Aguardando a decisão do gestor da área (Workflow > Minhas tarefas) antes do DP")
    if inst.estado != "APROVADA":
        raise RegraNegocio(f"O gestor não aprovou esta solicitação (etapa {inst.estado.lower()}); só é possível recusar")


def cancelar_solicitacao(db: Session, ctx, s: SolicitacaoColaborador) -> SolicitacaoColaborador:
    f = meu_funcionario(db, ctx)
    if s.funcionario_id != f.id:
        raise HTTPException(404, "Solicitação não encontrada")
    if s.estado != "ABERTA":
        raise RegraNegocio("Solicitação já atendida ou encerrada")
    s.estado = "CANCELADA"
    if (s.dados or {}).get("workflow_id"):
        from app.modules.workflow import service as wf
        inst = wf.instancia_do_documento(db, "RH_SOLICITACAO", s.id)
        if inst is not None and inst.estado == "EM_APROVACAO":
            wf.cancelar(db, inst, ctx.usuario.id, "Solicitação cancelada pelo colaborador")
    db.flush()
    return s


def atender(db: Session, ctx, s: SolicitacaoColaborador, aprovar: bool, resposta: str) -> SolicitacaoColaborador:
    if s.estado != "ABERTA":
        raise RegraNegocio("Solicitação não está aberta")
    proprio = db.scalar(select(IdentidadeFuncionario.id).where(
        IdentidadeFuncionario.funcionario_id == s.funcionario_id, IdentidadeFuncionario.usuario_id == ctx.usuario.id))
    if proprio:
        raise RegraNegocio("O colaborador não atende a própria solicitação")
    if s.tipo in ETAPA_GESTOR:
        _conferir_etapa_gestor(db, s, aprovar, ctx.usuario.id)
    if aprovar and s.tipo == "TROCA_ESCALA":  # V10-MEU-06: a escala nova vale a partir da data pedida (serviço do ponto)
        from app.modules.folha.rh_models import Escala
        from app.modules.folha import ponto
        ponto.atribuir_escala(db, db.get(Funcionario, s.funcionario_id), db.get(Escala, int(s.dados["escala_id"])),
                              date.fromisoformat(str(s.dados["inicio"])))
    if aprovar and s.tipo == "ALTERACAO_CADASTRAL":
        f = db.get(Funcionario, s.funcionario_id)
        for campo, valor in (s.dados or {}).items():
            setattr(f, campo, int(valor) if campo == "dependentes_irrf" else valor)
    if aprovar and s.tipo == "FERIAS":  # V10-MEU-06 / AUT-063: aprovar já programa as férias (sem redigitar)
        _programar_ferias(db, s)
    s.estado = "ATENDIDA" if aprovar else "RECUSADA"
    s.resposta, s.atendente_id, s.atendido_em = motivo_valido(resposta, "Resposta", 5), ctx.usuario.id, datetime.now()
    db.flush()
    return s


def _programar_ferias(db: Session, s: SolicitacaoColaborador) -> None:
    """Cria a programação (mesmo serviço do DP), confere o saldo na hora da aprovação e avisa sobreposição na equipe."""
    from app.modules.folha import service
    from app.modules.folha.rh_comum import sobrepoe
    f = db.get(Funcionario, s.funcionario_id)
    inicio, dias = date.fromisoformat(str(s.dados["inicio"])), int(s.dados["dias"])
    if inicio <= date.today():
        raise RegraNegocio("O início pedido já passou; recuse o pedido e peça nova data")
    if dias > saldo_ferias(db, f)["dias_vencidos"]:
        raise RegraNegocio("Saldo de férias insuficiente na aprovação")
    fim = inicio + timedelta(days=dias - 1)
    equipe = [(fe, db.get(Funcionario, fe.funcionario_id)) for fe in db.scalars(
        select(Ferias).join(Funcionario, Funcionario.id == Ferias.funcionario_id).where(
            Funcionario.departamento_id == f.departamento_id, Funcionario.id != f.id, Ferias.status == "CALCULADA"))]
    alertas = [f"{o.nome} também sai de férias de {fe.inicio_gozo:%d/%m} a "
               f"{fe.inicio_gozo + timedelta(days=fe.dias - 1):%d/%m}" for fe, o in equipe
               if sobrepoe(fe.inicio_gozo, fe.inicio_gozo + timedelta(days=fe.dias - 1), inicio, fim)]
    fer = service.calcular_ferias(db, f, inicio, dias, 0, 0, None, False)
    s.dados = {**(s.dados or {}), "ferias_id": fer.id, "alertas_equipe": alertas}
    from app.modules.workflow.notificacoes import notificar
    uid = db.scalar(select(IdentidadeFuncionario.usuario_id).where(
        IdentidadeFuncionario.funcionario_id == f.id, IdentidadeFuncionario.status == "VINCULADA"))
    if uid:
        notificar(db, uid, "FERIAS", "Férias programadas", f"Suas férias de {inicio:%d/%m/%Y} ({dias} dias) "
                  "foram aprovadas e programadas.", "/folha/portal")


# ---- painel de RH ------------------------------------------------------------------------------------

def painel(db: Session, filiais: list[int], ano: int, mes: int) -> dict:
    ini, fim = date(ano, mes, 1), ultimo_dia_mes(ano, mes)
    base = select(func.count()).select_from(Funcionario).where(Funcionario.filial_id.in_(filiais))
    headcount = db.scalar(base.where(Funcionario.data_admissao <= fim,
                                     (Funcionario.data_demissao.is_(None)) | (Funcionario.data_demissao > fim))) or 0
    admissoes = db.scalar(base.where(Funcionario.data_admissao.between(ini, fim))) or 0
    desligamentos = db.scalar(base.where(Funcionario.data_demissao.between(ini, fim))) or 0
    ferias = db.scalars(select(Ferias).join(Funcionario).where(
        Funcionario.filial_id.in_(filiais), Ferias.status == "CALCULADA",
        Ferias.inicio_gozo <= fim + timedelta(days=60), Ferias.inicio_gozo >= ini))
    afastados = db.scalar(select(func.count()).select_from(Afastamento).where(
        Afastamento.filial_id.in_(filiais), Afastamento.status != "CANCELADO", Afastamento.data_inicio <= fim,
        (Afastamento.data_retorno.is_(None)) | (Afastamento.data_retorno > ini))) or 0
    from app.modules.folha.models import EventoFolha
    horas_extras = db.scalar(select(func.coalesce(func.sum(LancamentoFolha.referencia), 0))
                             .join(Funcionario, Funcionario.id == LancamentoFolha.funcionario_id)
                             .join(EventoFolha, EventoFolha.id == LancamentoFolha.evento_id)
                             .where(Funcionario.filial_id.in_(filiais), LancamentoFolha.ano == ano,
                                    LancamentoFolha.mes == mes, EventoFolha.codigo.in_(("002", "003")))) or 0
    ativos = list(db.scalars(select(Funcionario).where(Funcionario.filial_id.in_(filiais),
                                                       Funcionario.situacao == "ATIVO")))
    salarios = sum((f.salario_mensal for f in ativos), ZERO)
    encargos = q(salarios * Decimal("0.358"))  # INSS patronal 20% + RAT 2% + terceiros 5,8% + FGTS 8%
    provisoes = q(salarios / 12 + salarios / 12 * Decimal(4) / 3)  # 13º + férias com 1/3 por mês
    folha_calc = db.scalar(select(func.coalesce(func.sum(Holerite.proventos), 0)).join(Folha).where(
        Folha.filial_id.in_(filiais), Folha.ano == ano, Folha.mes == mes, Folha.tipo == "MENSAL")) or 0
    indicadores = []
    for k in range(5, -1, -1):
        ref = somar_meses(ini, -k)
        f_ref = ultimo_dia_mes(ref.year, ref.month)
        hc = db.scalar(base.where(Funcionario.data_admissao <= f_ref,
                                  (Funcionario.data_demissao.is_(None)) | (Funcionario.data_demissao > f_ref))) or 0
        des = db.scalar(base.where(Funcionario.data_demissao.between(ref, f_ref))) or 0
        adm = db.scalar(base.where(Funcionario.data_admissao.between(ref, f_ref))) or 0
        periodo = f"{ref:%m/%Y}"
        indicadores += [{"metrica": "Headcount", "periodo": periodo, "quantidade": hc},
                        {"metrica": "Admissões", "periodo": periodo, "quantidade": adm},
                        {"metrica": "Desligamentos", "periodo": periodo, "quantidade": des},
                        {"metrica": "Turnover %", "periodo": periodo,
                         "quantidade": float(q(Decimal((adm + des) / 2) * 100 / hc)) if hc else 0}]
    return {"competencia": f"{mes:02d}/{ano}", "headcount": headcount, "admissoes_mes": admissoes,
            "desligamentos": desligamentos, "ferias_previstas": len(list(ferias)), "afastamentos": afastados,
            "horas_extras": float(horas_extras), "folha_prevista": float(q(salarios + encargos + provisoes)),
            "folha_calculada": float(folha_calc), "salarios": float(salarios), "encargos_estimados": float(encargos),
            "provisoes_estimadas": float(provisoes),
            "vagas_abertas": db.scalar(select(func.count()).select_from(RequisicaoVaga).where(
                RequisicaoVaga.filial_id.in_(filiais), RequisicaoVaga.status.in_(("EM_APROVACAO", "APROVADA")))) or 0,
            "indicadores": indicadores}


# ---- auditoria trabalhista --------------------------------------------------------------------------

def auditoria(db: Session, filiais: list[int]) -> list[dict]:
    """Pendências de conformidade trabalhista calculadas dos dados do RH."""
    from app.modules.folha.service import periodos_aquisitivos
    hoje = date.today()
    pend = []

    def add(gravidade, tipo, f, descricao, data=None):
        pend.append({"gravidade": gravidade, "tipo": tipo, "funcionario_id": f.id if f else None,
                     "funcionario": f.nome if f else None, "descricao": descricao, "data": data})

    ativos = list(db.scalars(select(Funcionario).where(Funcionario.filial_id.in_(filiais),
                                                       Funcionario.situacao == "ATIVO")))
    for f in ativos:
        for p in periodos_aquisitivos(db, f, hoje):
            if p["completo"] and p["saldo"] > 0:
                if p["concessivo_fim"] < hoje:
                    add("ALTA", "FERIAS_VENCIDAS", f, f"Férias do período {p['inicio']:%d/%m/%Y} vencidas: pagamento em "
                        "dobro (CLT art. 137)", p["concessivo_fim"])
                elif p["concessivo_fim"] <= hoje + timedelta(days=60):
                    add("MEDIA", "FERIAS_A_VENCER", f, f"Concessivo do período {p['inicio']:%d/%m/%Y} termina em "
                        f"{p['concessivo_fim']:%d/%m/%Y}", p["concessivo_fim"])
        if f.tipo_contrato == "EXPERIENCIA" and f.data_fim_experiencia and \
                hoje <= f.data_fim_experiencia <= hoje + timedelta(days=15):
            add("MEDIA", "EXPERIENCIA_A_VENCER", f, f"Contrato de experiência termina em {f.data_fim_experiencia:%d/%m/%Y}; "
                "sem ação, vira prazo indeterminado (CLT art. 451)", f.data_fim_experiencia)
        exame = db.scalars(select(ExameOcupacional).where(ExameOcupacional.funcionario_id == f.id,
                                                          ExameOcupacional.status == "VALIDO",
                                                          ExameOcupacional.tipo_exame != "DEMISSIONAL")
                           .order_by(ExameOcupacional.data_exame.desc())).first()
        if exame is None:
            add("ALTA", "SEM_ASO", f, "Sem ASO registrado (NR-7)")
        elif exame.validade and exame.validade < hoje:
            add("ALTA", "ASO_VENCIDO", f, f"Exame periódico vencido em {exame.validade:%d/%m/%Y} (NR-7)", exame.validade)
        saldo_banco = q(sum(db.scalars(select(BancoHoras.horas).where(BancoHoras.funcionario_id == f.id)), ZERO))
        vencendo = db.scalar(select(func.count()).select_from(BancoHoras).where(
            BancoHoras.funcionario_id == f.id, BancoHoras.horas > 0, BancoHoras.validade.between(hoje, hoje + timedelta(days=30))))
        if saldo_banco > 0 and vencendo:
            add("MEDIA", "BANCO_HORAS_A_VENCER", f, f"Saldo de {saldo_banco}h no banco com créditos vencendo em 30 dias")
        if not db.scalar(select(EventoESocial.id).where(EventoESocial.funcionario_id == f.id,
                                                        EventoESocial.tipo == "S-2200").limit(1)) \
                and f.data_admissao >= date(2021, 7, 1):
            add("MEDIA", "SEM_S2200", f, "Admissão sem evento S-2200 gerado no eSocial")
        for t in db.scalars(select(ResultadoTreinamento).where(
                ResultadoTreinamento.funcionario_id == f.id, ResultadoTreinamento.certificado_validade.isnot(None),
                ResultadoTreinamento.certificado_validade < hoje + timedelta(days=30))):
            add("MEDIA", "CERTIFICADO_VENCENDO", f, f"Certificado de treinamento vence em {t.certificado_validade:%d/%m/%Y}",
                t.certificado_validade)
    for ap in db.scalars(select(ApuracaoPonto).where(ApuracaoPonto.filial_id.in_(filiais),
                                                     ApuracaoPonto.ano * 100 + ApuracaoPonto.mes >=
                                                     somar_meses(hoje.replace(day=1), -3).year * 100 +
                                                     somar_meses(hoje.replace(day=1), -3).month)):
        f = db.get(Funcionario, ap.funcionario_id)
        for o in ap.ocorrencias:
            if o.tipo == "INTERJORNADA":
                add("ALTA", "INTERJORNADA", f, f"Descanso entre jornadas inferior a 11h em {o.data:%d/%m/%Y} (CLT art. 66)",
                    o.data)
            elif o.tipo == "HE_ACIMA_LIMITE":
                add("ALTA", "HORA_EXTRA_LIMITE", f, f"Mais de 2h extras em {o.data:%d/%m/%Y} (CLT art. 59)", o.data)
            elif o.tipo == "INTERVALO_SUPRIMIDO":
                add("MEDIA", "INTERVALO", f, f"Intervalo intrajornada reduzido em {o.data:%d/%m/%Y} (CLT art. 71)", o.data)
    for r in db.scalars(select(Rescisao).join(Funcionario).where(Funcionario.filial_id.in_(filiais),
                                                                 Rescisao.data_desligamento >= hoje - timedelta(days=90))):
        f = db.get(Funcionario, r.funcionario_id)
        exame = db.scalars(select(ExameOcupacional).where(ExameOcupacional.funcionario_id == f.id,
                                                          ExameOcupacional.status == "VALIDO")
                           .order_by(ExameOcupacional.data_exame.desc())).first()
        if exame is None or (exame.tipo_exame != "DEMISSIONAL" and (r.data_desligamento - exame.data_exame).days > 135):
            add("ALTA", "SEM_DEMISSIONAL", f, "Desligado sem ASO demissional nem exame nos últimos 135 dias (NR-7)",
                r.data_desligamento)
        if r.data_pagamento > r.data_limite_pagamento:
            add("ALTA", "VERBAS_EM_ATRASO", f, "Verbas rescisórias pagas após 10 dias: multa do art. 477 §8º",
                r.data_pagamento)
    ordem = {"ALTA": 0, "MEDIA": 1, "BAIXA": 2}
    return sorted(pend, key=lambda p: (ordem[p["gravidade"]], p["tipo"], p["funcionario"] or ""))
