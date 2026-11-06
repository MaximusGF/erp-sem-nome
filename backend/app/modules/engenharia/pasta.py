"""Liberação antecipada, passagem de pasta (integral ou em lotes), reabertura, alterações de projeto e desvios.

Duas decisões gerenciais distintas: liberar as próximas etapas com parte dos ambientes aprovados (não torna os
pendentes aprovados) e, depois, autorizar um lote de passagem parcial com ambientes já aprovados.
"""
from datetime import date, time

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.engenharia import contratos as ctr
from app.modules.engenharia import regras
from app.modules.engenharia.models import (
    AGUARDANDO_GERENTE, AMB_APROVADO, AMB_CADASTRADO, AMB_PASSADO, AMB_VISTORIA_APROVADA, CATEGORIAS_ALTERACAO,
    ETAPAS_DESVIO, MEDICAO, SOLICITACAO_ATIVA, TIPOS_DESVIO, AlteracaoProjeto, AmbienteEngenharia, ContratoEngenharia,
    Desvio, Liberacao, PassagemAmbiente, PassagemPasta, ReaberturaAmbiente, SolicitacaoVisita,
)

LOTE_ATIVO = (AGUARDANDO_GERENTE, "APROVADA", "AGENDADA")


def _texto(valor: str | None, minimo: int, campo: str) -> str:
    if len((valor or "").strip()) < minimo:
        raise RegraNegocio(f"{campo}: mínimo de {minimo} caracteres")
    return valor.strip()


def _gerentes(db: Session, c: ContratoEngenharia) -> list[int]:
    return [u.id for u in regras.usuarios_com(db, c.coligada_id, "ENG_EXCECOES", "aprovar")]


def _novo_desvio(db: Session, ctx, c: ContratoEngenharia, tipo: str, justificativa: str, ambientes: str,
                 etapa: str) -> Desvio:
    d = Desvio(contrato_id=c.id, numero=regras.proximo_numero(db, Desvio, "DSV"), tipo=tipo,
               motivo=TIPOS_DESVIO[tipo], justificativa=justificativa, ambientes_afetados=ambientes,
               etapa_afetada=etapa, criado_por_id=ctx.usuario.id, impacto_avaliado=False)
    db.add(d)
    db.flush()
    return d


# ---- liberação antecipada das próximas etapas -----------------------------------------------------------------

def solicitar_liberacao(db: Session, ctx, c: ContratoEngenharia, justificativa: str) -> Liberacao:
    justificativa = _texto(justificativa, 10, "Justificativa")
    if c.liberacao_etapas:
        raise RegraNegocio("As próximas etapas já estão liberadas neste contrato")
    aprovados = [a for a in c.ambientes if a.situacao in (AMB_APROVADO, AMB_PASSADO)]
    pendentes = [a for a in c.ambientes if a not in aprovados]
    if not aprovados:
        raise RegraNegocio("A liberação antecipada pede ao menos um ambiente aprovado na medição")
    if not pendentes:
        raise RegraNegocio("Todos os ambientes estão aprovados: a liberação é automática")
    if db.scalar(select(Liberacao.id).where(Liberacao.contrato_id == c.id, Liberacao.estado == AGUARDANDO_GERENTE)):
        raise RegraNegocio("Já existe pedido de liberação aguardando a gerência")
    desvio = _novo_desvio(db, ctx, c, "LIBERACAO_ANTECIPADA", justificativa, ", ".join(a.nome for a in pendentes),
                          "MEDICAO")
    lib = Liberacao(contrato_id=c.id, numero=regras.proximo_numero(db, Liberacao, "LIB"),
                    aprovados=", ".join(a.nome for a in aprovados), pendentes=", ".join(a.nome for a in pendentes),
                    justificativa=justificativa, desvio_id=desvio.id, solicitante_id=ctx.usuario.id)
    db.add(lib)
    db.flush()
    regras.evento(db, c.id, ctx, "LIBERACAO", lib.id, "SOLICITADA", f"{lib.numero} / {desvio.numero}: {justificativa}")
    regras.avisar(db, _gerentes(db, c), f"{c.numero_cadastro}: liberação antecipada para decidir",
                  f"{len(aprovados)} aprovado(s), {len(pendentes)} pendente(s). {justificativa}", "/engenharia/aprovacoes")
    return lib


def decidir_liberacao(db: Session, ctx, lib: Liberacao, aprovar: bool, parecer: str | None,
                      gerar_medicao: bool = True) -> Liberacao:
    if lib.estado != AGUARDANDO_GERENTE:
        raise RegraNegocio("Este pedido de liberação já foi decidido")
    if not aprovar:
        _texto(parecer, 10, "Motivo da recusa")
    c = db.get(ContratoEngenharia, lib.contrato_id)
    lib.decisao_por_id, lib.decisao_em, lib.parecer = ctx.usuario.id, regras.agora(), parecer
    desvio = db.get(Desvio, lib.desvio_id) if lib.desvio_id else None
    if aprovar:
        lib.estado = "APROVADA"
        c.liberacao_etapas, c.liberacao_em = "ANTECIPADA", regras.agora()
        if desvio:
            desvio.impacto_avaliado, desvio.responsavel_id = True, ctx.usuario.id
        if gerar_medicao:
            _medicao_dos_restantes(db, ctx, c)
    else:
        lib.estado = "RECUSADA"
        if desvio:
            desvio.estado = "CANCELADO"
    regras.evento(db, c.id, ctx, "LIBERACAO", lib.id, lib.estado, parecer)
    regras.avisar(db, [lib.solicitante_id, c.consultor_id], f"{c.numero_cadastro}: liberação {lib.estado.lower()}",
                  parecer or "")
    db.flush()
    return lib


def _medicao_dos_restantes(db: Session, ctx, c: ContratoEngenharia) -> SolicitacaoVisita | None:
    """Ambientes restantes já aptos viram uma solicitação de medição; a conferência define a data."""
    from app.modules.engenharia import visitas
    aptos = [a for a in c.ambientes if visitas.impedimento_ambiente(a, MEDICAO) is None]
    if not aptos:
        return None
    cfg = regras.configuracao(db, c.coligada_id)
    dia = date.today()
    while True:  # primeiro dia regular depois da antecedência mínima
        dia = date.fromordinal(dia.toordinal() + 1)
        if dia.weekday() in visitas.dias_regulares(cfg) and \
                visitas.dias_uteis_ate(db, ctx.filial.id if ctx.filial else None, dia) >= cfg.antecedencia_dias_uteis:
            break
    s = SolicitacaoVisita(contrato_id=c.id, numero=regras.proximo_numero(db, SolicitacaoVisita, "SOL"), etapa=MEDICAO,
                          etapa_solicitada=MEDICAO, tipo="PENDENTES", estado="AGUARDANDO_LIDER", data_desejada=dia,
                          hora_desejada=time(9, 0), solicitante_id=ctx.usuario.id,
                          observacao="Gerada pela liberação antecipada: a conferência define a data")
    from app.modules.engenharia.models import SolicitacaoAmbiente
    s.ambientes = [SolicitacaoAmbiente(ambiente_id=a.id) for a in aptos]
    db.add(s)
    db.flush()
    for a in aptos:
        a.solicitacao_ativa_id = s.id
    regras.evento(db, c.id, ctx, "SOLICITACAO", s.id, "SOLICITADA", f"{s.numero} (liberação antecipada)")
    return s


# ---- passagem de pasta --------------------------------------------------------------------------------------------

def _passagem_ativa(db: Session, c: ContratoEngenharia, tipo: str | None = None) -> PassagemPasta | None:
    stmt = select(PassagemPasta).where(PassagemPasta.contrato_id == c.id, PassagemPasta.estado.in_(LOTE_ATIVO))
    if tipo:
        stmt = stmt.where(PassagemPasta.tipo == tipo)
    return db.scalar(stmt)


def agendar_integral(db: Session, ctx, c: ContratoEngenharia, data: date, observacao: str | None) -> PassagemPasta:
    if data < date.today():
        raise RegraNegocio("A data da passagem não pode estar no passado")
    if any(a.passado_em for a in c.ambientes):
        raise RegraNegocio("Já houve passagem parcial: passe os ambientes restantes em outro lote")
    nao_aprovados = [a.nome for a in c.ambientes if a.situacao != AMB_APROVADO]
    if not c.ambientes or nao_aprovados:
        raise RegraNegocio(f"Passagem integral exige todos os ambientes aprovados na medição. Faltam: "
                           f"{', '.join(nao_aprovados) or 'cadastrar ambientes'}")
    comp = ctr.completude(db, c)
    if not comp["completo"]:
        raise RegraNegocio(f"Documentação incompleta para a pasta: {', '.join(comp['faltam'])}")
    if _passagem_ativa(db, c):
        raise RegraNegocio("Já existe passagem em andamento neste contrato")
    p = PassagemPasta(contrato_id=c.id, numero=regras.proximo_numero(db, PassagemPasta, "PAS"), tipo="INTEGRAL",
                      estado="AGENDADA", data_agendada=data, observacao=observacao, solicitante_id=ctx.usuario.id)
    p.ambientes = [PassagemAmbiente(ambiente_id=a.id) for a in c.ambientes]
    db.add(p)
    c.situacao_pasta = "AGENDADA"
    db.flush()
    regras.evento(db, c.id, ctx, "PASSAGEM", p.id, "AGENDADA", f"{p.numero} integral em {data:%d/%m/%Y}")
    regras.avisar(db, [u.id for u in regras.usuarios_com(db, c.coligada_id, "ENG_AGENDA", "confirmar")],
                  f"{c.numero_cadastro}: passagem de pasta agendada", f"{p.numero} em {data:%d/%m/%Y}. {observacao or ''}",
                  "/engenharia/conferencia")
    return p


def solicitar_parcial(db: Session, ctx, c: ContratoEngenharia, ambiente_ids: list[int], justificativa: str
                      ) -> PassagemPasta:
    justificativa = _texto(justificativa, 10, "Justificativa")
    if not c.liberacao_etapas:
        raise RegraNegocio("A passagem parcial exige as próximas etapas liberadas (integral ou antecipada)")
    if _passagem_ativa(db, c):
        raise RegraNegocio("Já existe um lote de passagem aguardando ou agendado")
    meus = {a.id: a for a in c.ambientes}
    escolhidos = [meus.get(i) for i in dict.fromkeys(ambiente_ids)]
    if not escolhidos or None in escolhidos:
        raise RegraNegocio("Selecione ambientes deste contrato")
    for a in escolhidos:
        if a.passado_em:
            raise RegraNegocio(f"{a.nome} já foi passado em outro lote")
        if a.situacao != AMB_APROVADO:
            raise RegraNegocio(f"{a.nome} não está aprovado na medição")
    desvio = _novo_desvio(db, ctx, c, "PASSAGEM_PARCIAL", justificativa, ", ".join(a.nome for a in escolhidos),
                          "CONFERENCIA")
    p = PassagemPasta(contrato_id=c.id, numero=regras.proximo_numero(db, PassagemPasta, "PAS"), tipo="PARCIAL",
                      estado=AGUARDANDO_GERENTE, justificativa=justificativa, desvio_id=desvio.id,
                      solicitante_id=ctx.usuario.id)
    p.ambientes = [PassagemAmbiente(ambiente_id=a.id) for a in escolhidos]
    db.add(p)
    db.flush()
    regras.evento(db, c.id, ctx, "PASSAGEM", p.id, "LOTE_SOLICITADO", f"{p.numero}: {desvio.ambientes_afetados}")
    regras.avisar(db, _gerentes(db, c), f"{c.numero_cadastro}: lote de passagem parcial para aprovar",
                  f"{p.numero}: {desvio.ambientes_afetados}", "/engenharia/aprovacoes")
    return p


def decidir_parcial(db: Session, ctx, p: PassagemPasta, aprovar: bool, parecer: str | None) -> PassagemPasta:
    if p.tipo != "PARCIAL" or p.estado != AGUARDANDO_GERENTE:
        raise RegraNegocio("Este lote não está aguardando a gerência")
    if not aprovar:
        _texto(parecer, 10, "Motivo da recusa")
    p.estado = "APROVADA" if aprovar else "RECUSADA"
    p.decisao_por_id, p.decisao_em, p.parecer = ctx.usuario.id, regras.agora(), parecer
    if p.desvio_id:
        d = db.get(Desvio, p.desvio_id)
        if aprovar:
            d.impacto_avaliado, d.responsavel_id = True, ctx.usuario.id
        else:
            d.estado = "CANCELADO"
    regras.evento(db, p.contrato_id, ctx, "PASSAGEM", p.id, p.estado, parecer)
    c = db.get(ContratoEngenharia, p.contrato_id)
    regras.avisar(db, [p.solicitante_id, c.consultor_id], f"{c.numero_cadastro}: lote {p.numero} {p.estado.lower()}",
                  parecer or "")
    db.flush()
    return p


def agendar_lote(db: Session, ctx, p: PassagemPasta, data: date, observacao: str | None, versao: int) -> PassagemPasta:
    regras.conferir_versao(p, versao)
    if p.tipo != "PARCIAL" or p.estado != "APROVADA":
        raise RegraNegocio("Só lote aprovado pela gerência pode ser agendado")
    if data < date.today():
        raise RegraNegocio("A data da passagem não pode estar no passado")
    p.estado, p.data_agendada, p.observacao = "AGENDADA", data, observacao
    regras.evento(db, p.contrato_id, ctx, "PASSAGEM", p.id, "AGENDADA", f"{p.numero} em {data:%d/%m/%Y}")
    db.flush()
    return p


def realizar(db: Session, ctx, p: PassagemPasta, versao: int) -> PassagemPasta:
    regras.conferir_versao(p, versao)
    if p.estado != "AGENDADA":
        raise RegraNegocio("Só passagem agendada pode ser marcada como realizada")
    c = db.get(ContratoEngenharia, p.contrato_id)
    agora = regras.agora()
    for pa in p.ambientes:
        a = db.get(AmbienteEngenharia, pa.ambiente_id)
        a.passado_em, a.passagem_id, a.situacao = agora, p.id, AMB_PASSADO
    p.estado, p.realizada_em, p.realizada_por_id = "REALIZADA", agora, ctx.usuario.id
    if p.desvio_id:
        d = db.get(Desvio, p.desvio_id)
        if d.estado == "ABERTO":
            _concluir_desvio(d)
    todos = all(a.passado_em for a in c.ambientes)
    c.situacao_pasta = "REALIZADA" if todos and ctr.completude(db, c)["completo"] else "PARCIAL"
    regras.evento(db, c.id, ctx, "PASSAGEM", p.id, "REALIZADA", f"{p.numero}; pasta {c.situacao_pasta.lower()}")
    regras.avisar(db, [c.consultor_id], f"{c.numero_cadastro}: passagem de pasta realizada",
                  f"{p.numero} ({len(p.ambientes)} ambiente(s)); pasta {c.situacao_pasta.lower()}")
    db.flush()
    return p


def cancelar_passagem(db: Session, ctx, p: PassagemPasta, motivo: str) -> PassagemPasta:
    motivo = _texto(motivo, 10, "Motivo")
    if p.estado not in LOTE_ATIVO:
        raise RegraNegocio("Só passagem aguardando, aprovada ou agendada pode ser cancelada")
    p.estado, p.parecer = "CANCELADA", motivo
    c = db.get(ContratoEngenharia, p.contrato_id)
    if p.tipo == "INTEGRAL":
        c.situacao_pasta = "NAO_INICIADA"
    if p.desvio_id:
        db.get(Desvio, p.desvio_id).estado = "CANCELADO"
    regras.evento(db, c.id, ctx, "PASSAGEM", p.id, "CANCELADA", motivo)
    db.flush()
    return p


# ---- reabertura de ambientes ---------------------------------------------------------------------------------------

def reabrir(db: Session, ctx, c: ContratoEngenharia, a: AmbienteEngenharia, tipo: str, motivo: str
            ) -> AmbienteEngenharia:
    motivo = _texto(motivo, 10, "Justificativa da reabertura")
    if tipo not in ("MEDICAO", "VISTORIA_E_MEDICAO"):
        raise RegraNegocio("Escolha refazer a medição ou a vistoria e a medição")
    if a.passado_em:
        raise RegraNegocio(f"{a.nome} já foi passado: não pode ser reaberto")
    ativa = _passagem_ativa(db, c)
    if ativa and a.id in {pa.ambiente_id for pa in ativa.ambientes}:
        raise RegraNegocio(f"{a.nome} está numa passagem em andamento")
    if a.solicitacao_ativa_id:
        raise RegraNegocio(f"{a.nome} já tem visita ativa")
    if not (a.medicao_aprovada_em or (tipo == "VISTORIA_E_MEDICAO" and a.vistoria_aprovada_em)):
        raise RegraNegocio(f"{a.nome} não tem aprovação para reabrir")
    db.add(ReaberturaAmbiente(ambiente_id=a.id, tipo=tipo, motivo=motivo, situacao_anterior=a.situacao,
                              vistoria_aprovada_em=a.vistoria_aprovada_em, medicao_aprovada_em=a.medicao_aprovada_em,
                              reaberto_por_id=ctx.usuario.id, reaberto_em=regras.agora()))
    a.medicao_aprovada_em = None
    if tipo == "VISTORIA_E_MEDICAO":
        a.vistoria_aprovada_em = None
    a.situacao = AMB_VISTORIA_APROVADA if a.vistoria_aprovada_em else AMB_CADASTRADO
    ctr.atualizar_liberacao_integral(db, ctx, c)
    regras.evento(db, c.id, ctx, "AMBIENTE", a.id, "REABERTO", f"{a.nome} ({tipo.lower()}): {motivo}")
    db.flush()
    return a


# ---- alterações de projeto -----------------------------------------------------------------------------------------

TRANSICOES_ALTERACAO = {"REGISTRADA": ("EM_ANALISE", "APLICADA", "DESCARTADA"), "EM_ANALISE": ("APLICADA", "DESCARTADA")}


def registrar_alteracao(db: Session, ctx, c: ContratoEngenharia, dados) -> AlteracaoProjeto:
    if not c.liberacao_etapas:
        raise RegraNegocio("Alterações de projeto são registradas depois da liberação das próximas etapas")
    a = db.get(AmbienteEngenharia, dados.ambiente_id)
    if a is None or a.contrato_id != c.id:
        raise RegraNegocio("Ambiente não pertence a este contrato")
    if a.situacao not in (AMB_APROVADO, AMB_PASSADO):
        raise RegraNegocio(f"{a.nome} não está aprovado: a mudança segue pelo checklist e pela visita")
    if dados.categoria not in CATEGORIAS_ALTERACAO:
        raise RegraNegocio("Categoria inválida")
    _texto(dados.descricao, 10, "Descrição da alteração")
    n = db.scalar(select(func.count(AlteracaoProjeto.id)).where(AlteracaoProjeto.ambiente_id == a.id,
                                                               AlteracaoProjeto.estado != "DESCARTADA"))
    alt = AlteracaoProjeto(contrato_id=c.id, ambiente_id=a.id, data=dados.data or date.today(),
                           responsavel_id=ctx.usuario.id, perfil=regras.papel(ctx), categoria=dados.categoria,
                           responsabilidade=CATEGORIAS_ALTERACAO[dados.categoria][1], descricao=dados.descricao.strip(),
                           evidencia=dados.evidencia, versao_anterior=f"R{n}", versao_nova=f"R{n + 1}",
                           impacto=dados.impacto)
    db.add(alt)
    db.flush()
    regras.evento(db, c.id, ctx, "ALTERACAO", alt.id, "REGISTRADA",
                  f"{a.nome} {alt.versao_anterior}→{alt.versao_nova}: {CATEGORIAS_ALTERACAO[dados.categoria][0]}")
    regras.avisar(db, [u.id for u in regras.usuarios_com(db, c.coligada_id, "ENG_ALTERACOES", "alterar")],
                  f"{c.numero_cadastro}: alteração de projeto registrada", f"{a.nome}: {alt.descricao[:200]}",
                  "/engenharia/alteracoes")
    return alt


def mudar_estado_alteracao(db: Session, ctx, alt: AlteracaoProjeto, estado: str, versao: int) -> AlteracaoProjeto:
    regras.conferir_versao(alt, versao)
    if estado not in TRANSICOES_ALTERACAO.get(alt.estado, ()):
        raise RegraNegocio(f"Alteração {alt.estado.lower()} não passa para {estado.lower()}")
    alt.estado, alt.estado_por_id, alt.estado_em = estado, ctx.usuario.id, regras.agora()
    regras.evento(db, alt.contrato_id, ctx, "ALTERACAO", alt.id, estado, None)
    db.flush()
    return alt


# ---- desvios ----------------------------------------------------------------------------------------------------------

def _concluir_desvio(d: Desvio) -> None:
    d.estado, d.concluido_em = "CONCLUIDO", regras.agora()
    d.cumpriu_prazo = (d.concluido_em.date() <= d.prazo_especial) if d.prazo_especial else None


def salvar_desvio(db: Session, ctx, c: ContratoEngenharia, dados, d: Desvio | None = None) -> Desvio:
    if d is not None:
        regras.conferir_versao(d, dados.versao)
        if d.estado != "ABERTO":
            raise RegraNegocio("Desvio encerrado não é alterado")
    if dados.tipo not in TIPOS_DESVIO:
        raise RegraNegocio("Tipo de desvio inválido")
    if dados.etapa_afetada not in ETAPAS_DESVIO:
        raise RegraNegocio("Etapa afetada inválida")
    _texto(dados.motivo, 5, "Motivo")
    _texto(dados.justificativa, 10, "Justificativa")
    dias = None
    if dados.tipo.startswith("ANTECIPACAO"):
        if not (dados.prazo_normal and dados.prazo_especial):
            raise RegraNegocio("Antecipação exige o prazo normal e o prazo especial")
        if dados.prazo_especial >= dados.prazo_normal:
            raise RegraNegocio("Na antecipação o prazo especial precisa ser anterior ao prazo normal")
    if dados.prazo_normal and dados.prazo_especial:
        dias = (dados.prazo_normal - dados.prazo_especial).days
    # interferir na fila, exceder a capacidade ou cair fora do calendário exige confirmar que o impacto foi avaliado
    from app.modules.engenharia import visitas
    cfg = regras.configuracao(db, c.coligada_id)
    alertas = []
    if dados.fila_ultrapassada:
        alertas.append("ultrapassa a fila")
    if dados.prazo_especial and dados.prazo_especial.weekday() not in visitas.dias_regulares(cfg):
        alertas.append("fora do calendário regular")
    if dados.prazo_especial:
        mesmo_dia, _ = visitas._ocupacao(db, c.coligada_id, dados.prazo_especial, MEDICAO)
        if len(mesmo_dia) >= cfg.capacidade_medicao * max(len(visitas.conferentes_ativos(db, c.coligada_id)), 1):
            alertas.append("excede a capacidade do dia")
    if alertas and not dados.impacto_avaliado:
        raise RegraNegocio(f"O desvio {', '.join(alertas)}: confirme que o impacto foi avaliado")
    if d is None:
        d = Desvio(contrato_id=c.id, numero=regras.proximo_numero(db, Desvio, "DSV"), criado_por_id=ctx.usuario.id)
        db.add(d)
    for k in ("tipo", "motivo", "justificativa", "prioridade", "prazo_normal", "prazo_especial", "ambientes_afetados",
              "etapa_afetada", "impacto_agenda", "fila_ultrapassada", "impacto_avaliado", "responsavel_id"):
        setattr(d, k, getattr(dados, k))
    d.dias_antecipados = dias
    db.flush()
    regras.evento(db, c.id, ctx, "DESVIO", d.id, "REGISTRADO", f"{d.numero} {TIPOS_DESVIO[d.tipo]} ({d.prioridade})")
    if d.responsavel_id:
        regras.avisar(db, [d.responsavel_id], f"{c.numero_cadastro}: desvio {d.numero} sob sua responsabilidade",
                      d.justificativa, "/engenharia/desvios")
    return d


def encerrar_desvio(db: Session, ctx, d: Desvio, concluir: bool, versao: int, motivo: str | None = None) -> Desvio:
    regras.conferir_versao(d, versao)
    if d.estado != "ABERTO":
        raise RegraNegocio("Desvio já encerrado")
    if concluir:
        _concluir_desvio(d)
    else:
        _texto(motivo, 10, "Motivo do cancelamento")
        d.estado = "CANCELADO"
    regras.evento(db, d.contrato_id, ctx, "DESVIO", d.id, d.estado,
                  f"cumpriu o prazo: {'sim' if d.cumpriu_prazo else 'não'}" if concluir else motivo)
    db.flush()
    return d


def lotes(db: Session, c: ContratoEngenharia) -> list[PassagemPasta]:
    return list(db.scalars(select(PassagemPasta).where(PassagemPasta.contrato_id == c.id).order_by(PassagemPasta.id)))


def visitas_ativas(db: Session, c: ContratoEngenharia) -> int:
    return db.scalar(select(func.count(SolicitacaoVisita.id)).where(SolicitacaoVisita.contrato_id == c.id,
                                                                   SolicitacaoVisita.estado.in_(SOLICITACAO_ATIVA)))
