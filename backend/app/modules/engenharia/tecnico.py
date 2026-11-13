"""Regras do briefing, desenvolvimento técnico, revisões, liberação e aceite (IJPX-006, WF-04). Sem commit."""
import hashlib
from datetime import date

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.common import RegraNegocio
from app.modules.core.models import Usuario
from app.modules.engenharia import regras
from app.modules.engenharia.models import AMB_APROVADO, AMB_PASSADO, AmbienteEngenharia, ContratoEngenharia
from app.modules.engenharia.tecnico_models import (
    ApontamentoRevisao, BriefingEngenharia, DesenvolvimentoTecnico, PendenciaTecnica, RevisaoEngenharia,
)
from app.modules.integracoes.dominio import publicar_evento

EXTENSOES = (".pdf", ".dwg", ".dxf", ".skp", ".zip", ".png", ".jpg", ".jpeg", ".promob", ".xml")
LIMITE = 30 * 1024 * 1024
GRAVIDADES = ("CRITICA", "MAIOR", "MENOR")
ATIVOS = ("EM_DESENVOLVIMENTO", "EM_CONFERENCIA", "REVISAO_REQUERIDA", "APROVADO", "LIBERADO", "AGUARDANDO_ACEITE")
CAMPOS_ITEM = ("codigo", "descricao", "material", "acabamento", "largura_mm", "altura_mm", "profundidade_mm", "eletrica",
               "observacao")


def texto(v: str | None, campo: str, minimo: int = 10) -> str:
    v = (v or "").strip()
    if len(v) < minimo:
        raise RegraNegocio(f"{campo}: informe ao menos {minimo} caracteres")
    return v


def tocar(d) -> None:
    flag_modified(d, "status")


# ---- briefing ----------------------------------------------------------------------------------

def salvar_briefing(db: Session, ctx, c: ContratoEngenharia, dados, b: BriefingEngenharia | None = None) -> BriefingEngenharia:
    if b is not None:
        regras.conferir_versao(b, dados.versao)
        if b.status != "RASCUNHO":
            raise RegraNegocio("Briefing aprovado não muda: crie uma nova versão")
    elif db.scalar(select(BriefingEngenharia.id).where(BriefingEngenharia.contrato_id == c.id,
                                                       BriefingEngenharia.status == "RASCUNHO")):
        raise RegraNegocio("Já há um briefing em rascunho neste contrato")
    if not any(s.decisor for s in dados.stakeholders):
        raise RegraNegocio("Indique ao menos um decisor entre os envolvidos")
    if dados.prazo_desejado and dados.prazo_desejado < date.today():
        raise RegraNegocio("Prazo desejado no passado")
    if b is None:
        ultimo = db.scalar(select(func.max(BriefingEngenharia.numero)).where(BriefingEngenharia.contrato_id == c.id)) or 0
        b = BriefingEngenharia(contrato_id=c.id, numero=ultimo + 1, criado_por_id=ctx.usuario.id, status="RASCUNHO")
        db.add(b)
    b.estilo, b.moradores = texto(dados.estilo, "Estilo", 3), texto(dados.moradores, "Moradores e rotina", 10)
    b.necessidades, b.restricoes = texto(dados.necessidades, "Necessidades", 10), dados.restricoes
    b.orcamento_referencia, b.prazo_desejado = dados.orcamento_referencia, dados.prazo_desejado
    b.stakeholders = [s.model_dump() for s in dados.stakeholders]
    db.flush()
    regras.evento(db, c.id, ctx, "BRIEFING", b.id, "SALVAR_BRIEFING", f"Versão {b.numero}")
    return b


def aprovar_briefing(db: Session, ctx, c: ContratoEngenharia, b: BriefingEngenharia, versao: int | None,
                     evidencia: str) -> BriefingEngenharia:
    regras.conferir_versao(b, versao)
    if b.status != "RASCUNHO":
        raise RegraNegocio("Só se aprova briefing em rascunho")
    for anterior in db.scalars(select(BriefingEngenharia).where(BriefingEngenharia.contrato_id == c.id,
                                                                BriefingEngenharia.status == "APROVADO")):
        anterior.status = "SUBSTITUIDO"
    b.status, b.aprovado_por_id, b.aprovado_em = "APROVADO", ctx.usuario.id, regras.agora()
    b.evidencia_aprovacao = texto(evidencia, "Evidência da aprovação do cliente", 10)
    db.flush()
    regras.evento(db, c.id, ctx, "BRIEFING", b.id, "APROVAR_BRIEFING", f"Versão {b.numero}")
    return b


def briefing_vigente(db: Session, contrato_id: int) -> BriefingEngenharia | None:
    return db.scalar(select(BriefingEngenharia).where(BriefingEngenharia.contrato_id == contrato_id,
                                                      BriefingEngenharia.status == "APROVADO"))


# ---- desenvolvimento ----------------------------------------------------------------------------

def iniciar(db: Session, ctx, c: ContratoEngenharia, ambiente_id: int, projetista_id: int) -> DesenvolvimentoTecnico:
    a = db.get(AmbienteEngenharia, ambiente_id)
    if a is None or a.contrato_id != c.id:
        raise HTTPException(404, "Ambiente não pertence ao contrato")
    if a.situacao not in (AMB_APROVADO, AMB_PASSADO):
        raise RegraNegocio("O desenvolvimento começa depois da medição aprovada do ambiente")
    b = briefing_vigente(db, c.id)
    if b is None:
        raise RegraNegocio("Aprove o briefing do contrato antes de iniciar o desenho")
    u = db.get(Usuario, projetista_id)
    if u is None or not u.ativo:
        raise RegraNegocio("Projetista deve ser usuário ativo")
    if db.scalar(select(DesenvolvimentoTecnico.id).where(DesenvolvimentoTecnico.ambiente_id == a.id,
                                                         DesenvolvimentoTecnico.status.in_(ATIVOS + ("ACEITO",)))):
        raise RegraNegocio("Este ambiente já tem desenvolvimento técnico (para mudar o aceito, abra nova revisão)")
    d = DesenvolvimentoTecnico(contrato_id=c.id, ambiente_id=a.id, briefing_id=b.id, projetista_id=projetista_id,
                               status="EM_DESENVOLVIMENTO", revisao_atual=0, ressalvas=[])
    d.revisoes.append(RevisaoEngenharia(numero=0, autor_id=projetista_id, status="ELABORACAO", itens=[],
                                     motivo="Revisão inicial"))
    db.add(d)
    db.flush()
    regras.evento(db, c.id, ctx, "DESENVOLVIMENTO", d.id, "INICIAR_DESENHO", f"{a.nome}: R0 (briefing v{b.numero})")
    return d


def revisao_atual(d: DesenvolvimentoTecnico) -> RevisaoEngenharia:
    return next(r for r in d.revisoes if r.numero == d.revisao_atual)


def _exigir_projetista(ctx, d: DesenvolvimentoTecnico) -> None:
    if ctx.usuario.id != d.projetista_id and not (ctx.usuario.admin or ctx.pode("ENG_EXCECOES", "aprovar")):
        raise HTTPException(403, "Só o projetista do ambiente (ou a gerência) edita a revisão")


def salvar_revisao(db: Session, ctx, d: DesenvolvimentoTecnico, dados) -> RevisaoEngenharia:
    regras.conferir_versao(d, dados.versao)
    _exigir_projetista(ctx, d)
    r = revisao_atual(d)
    if r.status != "ELABORACAO":
        raise RegraNegocio("Revisão submetida está congelada")
    codigos = [i.codigo.strip().upper() for i in dados.itens]
    if len(set(codigos)) != len(codigos):
        raise RegraNegocio("Código de item repetido")
    r.versao_descritivo = (dados.versao_descritivo or "").strip() or None
    r.itens = [{**i.model_dump(), "codigo": i.codigo.strip().upper()} for i in dados.itens]
    tocar(d)
    db.flush()
    return r


def anexar_documento(db: Session, ctx, d: DesenvolvimentoTecnico, nome: str, tipo: str, conteudo: bytes) -> RevisaoEngenharia:
    _exigir_projetista(ctx, d)
    r = revisao_atual(d)
    if r.status != "ELABORACAO":
        raise RegraNegocio("Revisão submetida está congelada: o documento não muda")
    if not nome.lower().endswith(EXTENSOES):
        raise RegraNegocio(f"Formato não aceito. Use: {', '.join(EXTENSOES)}")
    if not conteudo:
        raise RegraNegocio("Arquivo vazio")
    if len(conteudo) > LIMITE:
        raise RegraNegocio("Arquivo acima de 30 MB")
    r.documento, r.documento_nome, r.documento_tipo = conteudo, nome[:200], (tipo or "application/octet-stream")[:100]
    r.documento_tamanho, r.documento_sha256 = len(conteudo), hashlib.sha256(conteudo).hexdigest()
    tocar(d)
    db.flush()
    regras.evento(db, d.contrato_id, ctx, "REVISAO", r.id, "ANEXAR_DOCUMENTO", f"R{r.numero}: {r.documento_nome} "
                                                                              f"(sha256 {r.documento_sha256[:12]}…)")
    return r


def submeter(db: Session, ctx, d: DesenvolvimentoTecnico, versao: int | None) -> DesenvolvimentoTecnico:
    regras.conferir_versao(d, versao)
    _exigir_projetista(ctx, d)
    if d.status != "EM_DESENVOLVIMENTO":
        raise RegraNegocio("Só se submete revisão em desenvolvimento")
    r = revisao_atual(d)
    if not r.documento_sha256:
        raise RegraNegocio("Anexe o documento técnico (desenho) da revisão")
    if not r.itens:
        raise RegraNegocio("Informe a lista de peças/itens técnicos")
    for i in r.itens:
        if not all((i.get(k) or 0) > 0 for k in ("largura_mm", "altura_mm", "profundidade_mm")):
            raise RegraNegocio(f"Item {i['codigo']}: largura, altura e profundidade em mm são obrigatórias")
        if not (i.get("material") and i.get("acabamento")):
            raise RegraNegocio(f"Item {i['codigo']}: material e acabamento são obrigatórios")
    abertos = [a for rv in d.revisoes if rv.numero < r.numero for a in rv.apontamentos if a.estado == "ABERTO"]
    if abertos:
        raise RegraNegocio(f"{len(abertos)} apontamento(s) da revisão anterior sem tratativa: registre a correção de cada um")
    r.status, r.submetida_em = "SUBMETIDA", regras.agora()
    d.status = "EM_CONFERENCIA"
    db.flush()
    regras.evento(db, d.contrato_id, ctx, "REVISAO", r.id, "SUBMETER_REVISAO", f"R{r.numero} congelada para conferência")
    regras.avisar(db, [u.id for u in regras.usuarios_com(db, regras_coligada(db, d), "ENG_TECNICO", "conferir")],
                  f"R{r.numero} para conferir", "Revisão técnica submetida aguardando conferência.",
                  link=f"/engenharia/contratos/{d.contrato_id}")
    return d


def regras_coligada(db: Session, d: DesenvolvimentoTecnico) -> int:
    return db.get(ContratoEngenharia, d.contrato_id).coligada_id


def _exigir_revisor(ctx, d: DesenvolvimentoTecnico, r: RevisaoEngenharia) -> None:
    if not ctx.pode("ENG_TECNICO", "conferir"):
        raise HTTPException(403, "Sem permissão para conferir revisão técnica")
    if ctx.usuario.id in (r.autor_id, d.projetista_id):
        raise HTTPException(403, "Quem desenhou não confere a própria revisão")


def apontar(db: Session, ctx, d: DesenvolvimentoTecnico, dados) -> ApontamentoRevisao:
    r = revisao_atual(d)
    if d.status != "EM_CONFERENCIA" or r.status != "SUBMETIDA":
        raise RegraNegocio("Apontamentos são registrados na revisão em conferência")
    _exigir_revisor(ctx, d, r)
    if dados.gravidade not in GRAVIDADES:
        raise RegraNegocio("Gravidade inválida")
    a = ApontamentoRevisao(item=dados.item.strip(), gravidade=dados.gravidade, localizacao=dados.localizacao.strip(),
                           descricao=texto(dados.descricao, "Descrição do apontamento", 10), responsavel_id=d.projetista_id,
                           estado="ABERTO", registrado_por_id=ctx.usuario.id, registrado_em=regras.agora())
    r.apontamentos.append(a)
    tocar(d)
    db.flush()
    return a


def devolver(db: Session, ctx, d: DesenvolvimentoTecnico, versao: int | None, parecer: str) -> DesenvolvimentoTecnico:
    regras.conferir_versao(d, versao)
    r = revisao_atual(d)
    if d.status != "EM_CONFERENCIA":
        raise RegraNegocio("Só se devolve revisão em conferência")
    _exigir_revisor(ctx, d, r)
    if not any(a.estado == "ABERTO" for a in r.apontamentos):
        raise RegraNegocio("Devolução exige ao menos um apontamento aberto (item, gravidade e localização)")
    r.status, r.revisor_id, r.decidida_em, r.parecer = "DEVOLVIDA", ctx.usuario.id, regras.agora(), texto(parecer, "Parecer", 10)
    d.status = "REVISAO_REQUERIDA"
    db.flush()
    regras.evento(db, d.contrato_id, ctx, "REVISAO", r.id, "DEVOLVER_REVISAO", f"R{r.numero}: {len(r.apontamentos)} apontamento(s)")
    regras.avisar(db, [d.projetista_id], f"R{r.numero} devolvida", r.parecer, link=f"/engenharia/contratos/{d.contrato_id}")
    return d


def nova_revisao(db: Session, ctx, d: DesenvolvimentoTecnico, versao: int | None, motivo: str,
                 apos_aceite: bool = False) -> DesenvolvimentoTecnico:
    """Correção (revisão requerida) ou mudança depois da liberação/aceite: revisão N+1 vinculada, itens copiados."""
    regras.conferir_versao(d, versao)
    permitido = ("REVISAO_REQUERIDA",) if not apos_aceite else ("APROVADO", "LIBERADO", "AGUARDANDO_ACEITE", "ACEITO")
    if d.status not in permitido:
        raise RegraNegocio("Nova revisão só depois de devolvida" if not apos_aceite
                           else "Mudança técnica só sobre revisão aprovada, liberada ou aceita")
    if apos_aceite and not (ctx.usuario.admin or ctx.pode("ENG_TECNICO", "liberar") or ctx.pode("ENG_ALTERACOES", "incluir")):
        raise HTTPException(403, "Sem permissão para abrir mudança técnica")
    if not apos_aceite:
        _exigir_projetista(ctx, d)
    anterior = revisao_atual(d)
    n = RevisaoEngenharia(numero=anterior.numero + 1, autor_id=d.projetista_id, status="ELABORACAO",
                       itens=[dict(i) for i in anterior.itens], versao_descritivo=anterior.versao_descritivo,
                       motivo=texto(motivo, "Motivo da nova revisão", 10))
    d.revisoes.append(n)
    d.revisao_atual, d.status = n.numero, "EM_DESENVOLVIMENTO"
    if apos_aceite:
        d.motivo = n.motivo
    db.flush()
    regras.evento(db, d.contrato_id, ctx, "REVISAO", n.id, "MUDANCA_APOS_ACEITE" if apos_aceite else "NOVA_REVISAO",
                  f"R{anterior.numero} → R{n.numero}: {n.motivo}")
    if apos_aceite:  # claude-2 — V10 pacote B2 (AUT-034): cruza com OPs/OCs/reservas e avisa fábrica e Compras
        from app.modules.engenharia import impacto
        impacto.propagar(db, ctx, db.get(ContratoEngenharia, d.contrato_id), db.get(AmbienteEngenharia, d.ambiente_id),
                         n.numero, n.motivo)
    return d


def tratar_apontamento(db: Session, ctx, d: DesenvolvimentoTecnico, apontamento_id: int, dados) -> ApontamentoRevisao:
    a = next((x for rv in d.revisoes for x in rv.apontamentos if x.id == apontamento_id), None)
    if a is None:
        raise HTTPException(404, "Apontamento não pertence a este desenvolvimento")
    if a.estado != "ABERTO":
        raise RegraNegocio("Apontamento já tratado")
    if dados.estado == "CORRIGIDO":
        _exigir_projetista(ctx, d)
    elif dados.estado == "ACEITO_RESSALVA":
        if a.gravidade == "CRITICA":
            raise RegraNegocio("Apontamento crítico não é aceito com ressalva: precisa ser corrigido")
        rv = next(r for r in d.revisoes if a in r.apontamentos)
        _exigir_revisor(ctx, d, rv)
    else:
        raise RegraNegocio("Estado inválido")
    a.estado, a.tratativa = dados.estado, texto(dados.tratativa, "Tratativa", 10)
    a.tratado_por_id, a.tratado_em = ctx.usuario.id, regras.agora()
    tocar(d)
    db.flush()
    return a


def diff(d: DesenvolvimentoTecnico, numero: int) -> dict:
    atual = next((r for r in d.revisoes if r.numero == numero), None)
    if atual is None:
        raise HTTPException(404, "Revisão não encontrada")
    ant = next((r for r in d.revisoes if r.numero == numero - 1), None)
    antes = {i["codigo"]: i for i in (ant.itens if ant else [])}
    depois = {i["codigo"]: i for i in atual.itens}
    mudou = []
    for cod in sorted(set(antes) & set(depois)):
        campos = {k: [antes[cod].get(k), depois[cod].get(k)] for k in CAMPOS_ITEM if antes[cod].get(k) != depois[cod].get(k)}
        if campos:
            mudou.append({"codigo": cod, "campos": campos})
    return {"de": ant.numero if ant else None, "para": numero,
            "incluidos": [depois[c] for c in sorted(set(depois) - set(antes))],
            "removidos": [antes[c] for c in sorted(set(antes) - set(depois))], "alterados": mudou,
            "documento_mudou": (ant.documento_sha256 if ant else None) != atual.documento_sha256}


def aprovar(db: Session, ctx, d: DesenvolvimentoTecnico, versao: int | None, hash_documento: str, parecer: str) -> DesenvolvimentoTecnico:
    """Aprovação presa ao hash: o revisor confirma o hash que viu; se o documento for outro, recusa."""
    regras.conferir_versao(d, versao)
    r = revisao_atual(d)
    if d.status != "EM_CONFERENCIA" or r.status != "SUBMETIDA":
        raise RegraNegocio("Só se aprova revisão submetida em conferência")
    _exigir_revisor(ctx, d, r)
    if (hash_documento or "").strip().lower() != r.documento_sha256:
        raise HTTPException(409, f"O hash informado não é o da R{r.numero} em conferência: recarregue e confira o documento")
    criticos = [a for a in r.apontamentos if a.estado == "ABERTO" and a.gravidade == "CRITICA"]
    if criticos:
        raise RegraNegocio(f"{len(criticos)} apontamento(s) crítico(s) aberto(s) bloqueiam a aprovação")
    pend = [p for p in d.pendencias if p.critica and p.estado == "ABERTA"]
    if pend:
        raise RegraNegocio(f"{len(pend)} pendência(s) crítica(s) aberta(s) bloqueiam a aprovação")
    for a in r.apontamentos:  # apontamentos não críticos ainda abertos viram ressalva da aprovação
        if a.estado == "ABERTO":
            a.estado, a.tratativa, a.tratado_por_id, a.tratado_em = ("ACEITO_RESSALVA", "Aceito com ressalva na aprovação",
                                                                     ctx.usuario.id, regras.agora())
    for anterior in d.revisoes:
        if anterior.status == "APROVADA":
            anterior.status = "SUPERADA"
    r.status, r.revisor_id, r.decidida_em = "APROVADA", ctx.usuario.id, regras.agora()
    r.parecer, r.hash_aprovado = texto(parecer, "Parecer", 10), r.documento_sha256
    d.status, d.aprovada_numero, d.aprovada_hash = "APROVADO", r.numero, r.documento_sha256
    db.flush()
    regras.evento(db, d.contrato_id, ctx, "REVISAO", r.id, "APROVAR_REVISAO", f"R{r.numero} aprovada (sha256 {r.hash_aprovado[:12]}…)")
    publicar_evento(db, "technical_deliverable_approved", "technical_review", r.id, 1, coligada_id=regras_coligada(db, d),
                    ator=f"usuario:{ctx.usuario.id}", dados={"desenvolvimento_id": d.id, "ambiente_id": d.ambiente_id,
                                                              "revisao": r.numero, "sha256": r.hash_aprovado})
    return d


def liberar(db: Session, ctx, d: DesenvolvimentoTecnico, versao: int | None) -> DesenvolvimentoTecnico:
    regras.conferir_versao(d, versao)
    if d.status != "APROVADO":
        raise RegraNegocio("Libera-se só a revisão aprovada")
    if not (ctx.usuario.admin or ctx.pode("ENG_TECNICO", "liberar")):
        raise HTTPException(403, "Sem permissão para liberar")
    pend = [p for p in d.pendencias if p.critica and p.estado == "ABERTA"]
    if pend:
        raise RegraNegocio(f"{len(pend)} pendência(s) crítica(s) aberta(s) bloqueiam a liberação")
    r = revisao_atual(d)
    if r.hash_aprovado != r.documento_sha256 or d.aprovada_hash != r.hash_aprovado:
        raise RegraNegocio("O documento não corresponde ao hash aprovado: refaça a aprovação")
    d.status, d.liberado_em, d.liberado_por_id = "LIBERADO", regras.agora(), ctx.usuario.id
    db.flush()
    a = db.get(AmbienteEngenharia, d.ambiente_id)
    c = db.get(ContratoEngenharia, d.contrato_id)
    publicar_evento(db, "technical_revision_released", "technical_review", r.id, 2, coligada_id=c.coligada_id,
                    ator=f"usuario:{ctx.usuario.id}",
                    dados={"contrato": c.numero_contrato or c.numero_cadastro, "ambiente": a.nome, "ambiente_id": a.id,
                           "revisao": r.numero, "sha256": r.hash_aprovado, "itens": len(r.itens),
                           "destinos": ["FOCCO", "COMPRAS", "LOGISTICA"]})
    regras.evento(db, d.contrato_id, ctx, "DESENVOLVIMENTO", d.id, "LIBERAR_REVISAO", f"R{r.numero} liberada para fábrica, compras e logística")
    return d


def entregar_para_aceite(db: Session, ctx, d: DesenvolvimentoTecnico, versao: int | None) -> DesenvolvimentoTecnico:
    regras.conferir_versao(d, versao)
    if d.status != "LIBERADO":
        raise RegraNegocio("Entrega para aceite depois da liberação")
    d.status, d.entregue_em = "AGUARDANDO_ACEITE", regras.agora()
    db.flush()
    c = db.get(ContratoEngenharia, d.contrato_id)
    regras.avisar(db, [c.consultor_id], "Projeto aguardando aceite do cliente", f"R{d.aprovada_numero} pronta para aceite.",
                  link=f"/engenharia/contratos/{c.id}")
    regras.evento(db, d.contrato_id, ctx, "DESENVOLVIMENTO", d.id, "ENTREGAR_ACEITE", f"R{d.aprovada_numero}")
    return d


def registrar_aceite(db: Session, ctx, d: DesenvolvimentoTecnico, dados) -> DesenvolvimentoTecnico:
    """Aceite do cliente (separado do aceite técnico), na revisão exata entregue."""
    regras.conferir_versao(d, dados.versao)
    if d.status != "AGUARDANDO_ACEITE":
        raise RegraNegocio("Não há entrega aguardando aceite")
    if not (ctx.usuario.admin or ctx.pode("ENG_TECNICO", "aceite")):
        raise HTTPException(403, "Sem permissão para registrar o aceite do cliente")
    if dados.revisao != d.aprovada_numero:
        raise HTTPException(409, f"O aceite é da R{d.aprovada_numero}; a tela tinha a R{dados.revisao}")
    if dados.aceito:
        d.status, d.aceito_em, d.aceite_registrado_por_id = "ACEITO", regras.agora(), ctx.usuario.id
        d.aceite_cliente_nome = texto(dados.cliente_nome, "Nome de quem aceitou", 3)
        d.aceite_evidencia = texto(dados.evidencia, "Evidência do aceite (termo, e-mail, assinatura)", 10)
        d.ressalvas = [x.strip() for x in dados.ressalvas if x.strip()]
        db.flush()
        r = revisao_atual(d)
        publicar_evento(db, "technical_deliverable_accepted", "technical_review", r.id, 3, coligada_id=regras_coligada(db, d),
                        ator=f"usuario:{ctx.usuario.id}", dados={"ambiente_id": d.ambiente_id, "revisao": r.numero,
                                                                  "sha256": r.hash_aprovado, "ressalvas": len(d.ressalvas)})
        regras.evento(db, d.contrato_id, ctx, "DESENVOLVIMENTO", d.id, "ACEITE_CLIENTE",
                      f"R{r.numero} aceita por {d.aceite_cliente_nome}" + (f" com {len(d.ressalvas)} ressalva(s)" if d.ressalvas else ""))
    else:
        motivo = texto(dados.evidencia, "Motivo da recusa do cliente", 10)
        d.status, d.motivo = "REVISAO_REQUERIDA", motivo  # o projetista abre a revisão seguinte
        db.flush()
        regras.evento(db, d.contrato_id, ctx, "DESENVOLVIMENTO", d.id, "RECUSA_CLIENTE", motivo)
        regras.avisar(db, [d.projetista_id], "Cliente recusou o projeto", motivo, link=f"/engenharia/contratos/{d.contrato_id}")
    return d


def cancelar(db: Session, ctx, d: DesenvolvimentoTecnico, versao: int | None, motivo: str) -> DesenvolvimentoTecnico:
    regras.conferir_versao(d, versao)
    if d.status in ("ACEITO", "CANCELADO"):
        raise RegraNegocio("Desenvolvimento aceito ou cancelado")
    if not (ctx.usuario.admin or ctx.pode("ENG_EXCECOES", "aprovar")):
        raise HTTPException(403, "Só a gerência cancela o desenvolvimento")
    d.status, d.motivo = "CANCELADO", texto(motivo, "Motivo", 10)
    db.flush()
    regras.evento(db, d.contrato_id, ctx, "DESENVOLVIMENTO", d.id, "CANCELAR_DESENVOLVIMENTO", d.motivo)
    return d


# ---- pendências --------------------------------------------------------------------------------

def incluir_pendencia(db: Session, ctx, d: DesenvolvimentoTecnico, dados) -> PendenciaTecnica:
    if d.status in ("ACEITO", "CANCELADO"):
        raise RegraNegocio("Desenvolvimento encerrado")
    p = PendenciaTecnica(descricao=texto(dados.descricao, "Descrição da pendência", 10), prazo=dados.prazo,
                         critica=dados.critica, estado="ABERTA", registrada_por_id=ctx.usuario.id,
                         registrada_em=regras.agora())
    d.pendencias.append(p)
    tocar(d)
    db.flush()
    return p


def resolver_pendencia(db: Session, ctx, d: DesenvolvimentoTecnico, pendencia_id: int, evidencia: str,
                       cancelar_: bool = False) -> PendenciaTecnica:
    p = next((x for x in d.pendencias if x.id == pendencia_id), None)
    if p is None:
        raise HTTPException(404, "Pendência não pertence a este desenvolvimento")
    if p.estado != "ABERTA":
        raise RegraNegocio("Pendência já encerrada")
    p.estado = "CANCELADA" if cancelar_ else "RESOLVIDA"
    p.evidencia = texto(evidencia, "Evidência" if not cancelar_ else "Motivo do cancelamento", 10)
    p.resolvida_por_id, p.resolvida_em = ctx.usuario.id, regras.agora()
    tocar(d)
    db.flush()
    return p
