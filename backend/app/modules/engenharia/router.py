"""Rotas da Engenharia Bontempo (/api/engenharia)."""
from datetime import date, timedelta
from urllib.parse import quote

from pydantic import BaseModel
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.cadastros.models import Parceiro
from app.modules.core.models import Usuario
from app.modules.engenharia import contratos as ctr
from app.modules.engenharia import indicadores, offline, pasta, regras, visitas
from app.modules.engenharia.models import (
    AGUARDANDO_GERENTE, AGUARDANDO_LIDER, CATEGORIAS_ALTERACAO, CATEGORIAS_DOCUMENTO, CATEGORIAS_REAGENDAMENTO,
    CONFIRMADA, EM_EXECUCAO, ETAPAS_DESVIO, REAGENDADA, SOLICITACAO_ATIVA, TIPOS_DESVIO, AlteracaoProjeto,
    AmbienteEngenharia, ArquivoExecucao, ContratoEngenharia, Desvio, DocumentoEngenharia, EventoEngenharia,
    ExecucaoAmbiente, ItemChecklist, Liberacao, PassagemPasta, Projetista, ReaberturaAmbiente, Reagendamento,
    SolicitacaoVisita, TipoEletro,
)
from app.modules.engenharia.schemas import (
    AgendarLoteIn, AlteracaoIn, AmbientesIn, ConfiguracaoIn, ConfirmacaoIn, ContratoAlteracaoIn, ContratoIn,
    DecisaoIn, DesvioIn, EletroCatalogoIn, EstadoIn, ExecucaoIn, ItemChecklistIn, JustificativaIn,
    LiberacaoDecisaoIn, MotivoVersaoIn, PassagemIntegralIn, PassagemParcialIn, ProjetistaIn, ReaberturaIn,
    ReagendamentoIn, SolicitacaoIn, TextoIn, ValidacaoDocumentoIn, VersaoIn,
)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/engenharia", tags=["Engenharia Bontempo"])


def _get(db: Session, modelo, id: int, nome: str):
    x = db.get(modelo, id)
    if x is None:
        raise HTTPException(404, f"{nome} não encontrado(a)")
    return x


def _solicitacao(db: Session, ctx: Contexto, id: int) -> SolicitacaoVisita:
    s = _get(db, SolicitacaoVisita, id, "Solicitação")
    if db.get(ContratoEngenharia, s.contrato_id).coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Solicitação não encontrada")
    if not ctx.pode("ENG_CONTRATOS", "ver_todos"):
        regras.contrato_visivel(db, ctx, s.contrato_id)  # consultor: só visitas dos próprios contratos
    return s


def _nomes(db: Session, modelo, ids) -> dict:
    ids = {i for i in ids if i}
    return {x.id: x.nome for x in db.scalars(select(modelo).where(modelo.id.in_(ids)))} if ids else {}


# ---- serialização ----------------------------------------------------------------------------------------------

def _resumo_contrato(db: Session, c: ContratoEngenharia, nomes: dict) -> dict:
    sit = ctr.situacao_contrato(db, c)
    comp = ctr.completude(db, c)
    return {"id": c.id, "numero_cadastro": c.numero_cadastro, "numero_contrato": c.numero_contrato,
            "cliente_id": c.cliente_id, "cliente": nomes["clientes"].get(c.cliente_id),
            "consultor_id": c.consultor_id, "consultor": nomes["usuarios"].get(c.consultor_id),
            "projetista": nomes["projetistas"].get(c.projetista_id), "em_obra": c.em_obra, "tipo_venda": c.tipo_venda,
            "situacao_pasta": c.situacao_pasta, "liberacao_etapas": c.liberacao_etapas, **sit,
            "documentacao_completa": comp["completo"], "pronto_para_visita": comp["pronto_medicao"],
            "criado_em": c.criado_em, "versao": c.versao}


def _nomes_contratos(db: Session, lista) -> dict:
    return {"clientes": _nomes(db, Parceiro, [c.cliente_id for c in lista]),
            "usuarios": _nomes(db, Usuario, [c.consultor_id for c in lista]),
            "projetistas": _nomes(db, Projetista, [c.projetista_id for c in lista])}


def _solicitacao_dict(db: Session, s: SolicitacaoVisita, completo: bool = False) -> dict:
    c = db.get(ContratoEngenharia, s.contrato_id)
    usuarios = _nomes(db, Usuario, [s.conferente_id, s.solicitante_id, c.consultor_id])
    ambientes = {a.id: a for a in c.ambientes}
    execs = {e.ambiente_id: e for e in db.scalars(select(ExecucaoAmbiente).where(
        ExecucaoAmbiente.solicitacao_id == s.id))}
    d = {"id": s.id, "numero": s.numero, "contrato_id": c.id, "contrato": c.numero_cadastro,
         "cliente": db.get(Parceiro, c.cliente_id).nome, "etapa": s.etapa, "etapa_solicitada": s.etapa_solicitada,
         "tipo": s.tipo, "estado": s.estado, "data_desejada": s.data_desejada,
         "hora_desejada": s.hora_desejada.strftime("%H:%M"), "data_confirmada": s.data_confirmada,
         "hora_confirmada": s.hora_confirmada.strftime("%H:%M") if s.hora_confirmada else None,
         "conferente_id": s.conferente_id, "conferente": usuarios.get(s.conferente_id),
         "solicitante": usuarios.get(s.solicitante_id), "consultor": usuarios.get(c.consultor_id),
         "excecoes": [n for n, v in (("parcial", s.excecao_parcial), ("fora do calendário", s.excecao_calendario),
                                      ("antecedência curta", s.excecao_antecedencia)) if v],
         "justificativa": s.justificativa, "parecer": s.parecer, "reagendamentos": s.reagendamentos,
         "origem_id": s.origem_id, "motivo_cancelamento": s.motivo_cancelamento, "observacao": s.observacao,
         "versao": s.versao,
         "ambientes": [{"ambiente_id": sa.ambiente_id, "nome": ambientes[sa.ambiente_id].nome if sa.ambiente_id in ambientes else "—",
                        "resultado": execs[sa.ambiente_id].resultado if sa.ambiente_id in execs else None,
                        "finalizado": bool(sa.ambiente_id in execs and execs[sa.ambiente_id].finalizado_em)}
                       for sa in s.ambientes]}
    if completo:
        d["contrato_dados"] = {"endereco_montagem": c.endereco_montagem, "responsavel_obra": c.responsavel_obra,
                               "contato_obra": c.contato_obra, "em_obra": c.em_obra, "observacao": c.observacao,
                               "projetista": _nomes(db, Projetista, [c.projetista_id]).get(c.projetista_id),
                               "numero_contrato": c.numero_contrato}
        itens = ctr.itens_checklist(db, c)
        d["checklist"] = [{"id": i.id, "descricao": i.descricao} for i in itens]
        d["detalhes"] = []
        for sa in s.ambientes:
            a = ambientes.get(sa.ambiente_id)
            e = execs.get(sa.ambiente_id)
            d["detalhes"].append({
                "ambiente": _ambiente_dict(db, a, itens) if a else None,
                "checklist_tecnico": bool(a and visitas.checklist_tecnico_aplicavel(s, a)),
                "execucao": _execucao_dict(e) if e else None})
        reag = db.scalars(select(Reagendamento).where(Reagendamento.solicitacao_id == s.id).order_by(Reagendamento.id))
        d["historico_reagendamentos"] = [
            {"id": r.id, "categoria": CATEGORIAS_REAGENDAMENTO.get(r.categoria, r.categoria), "motivo": r.motivo,
             "de": r.data_anterior, "para": r.nova_data, "hora": r.nova_hora.strftime("%H:%M"), "situacao": r.situacao,
             "em": r.proposto_em} for r in reag]
        d["pendentes_reagendaveis"] = [{"id": a.id, "nome": a.nome} for a in visitas.pendentes_para_reagendar(db, s)]
    return d


def _ambiente_dict(db: Session, a: AmbienteEngenharia, itens=None) -> dict:
    return {"id": a.id, "ordem": a.ordem, "nome": a.nome, "valor": a.valor, "previsao": a.previsao,
            "observacao": a.observacao, "reaproveitamento": a.reaproveitamento, "apto": a.apto,
            "impedimentos": (a.impedimentos or "").splitlines(), "situacao": a.situacao,
            "solicitacao_ativa_id": a.solicitacao_ativa_id, "precisa_revisao": a.precisa_revisao,
            "motivo_revisao": a.motivo_revisao, "vistoria_aprovada_em": a.vistoria_aprovada_em,
            "medicao_aprovada_em": a.medicao_aprovada_em, "passado_em": a.passado_em,
            "respostas": [{"item_id": r.item_id, "resposta": r.resposta, "observacao": r.observacao} for r in a.respostas],
            "eletros": [{"tipo_eletro_id": e.tipo_eletro_id, "modelo": e.modelo} for e in a.eletros],
            "reaberturas": [{"tipo": r.tipo, "motivo": r.motivo, "em": r.reaberto_em} for r in db.scalars(
                select(ReaberturaAmbiente).where(ReaberturaAmbiente.ambiente_id == a.id).order_by(ReaberturaAmbiente.id))]}


def _execucao_dict(e: ExecucaoAmbiente) -> dict:
    return {"id": e.id, "versao": e.versao, "etapa": e.etapa, "resultado": e.resultado,
            "motivo_nao_realizado": e.motivo_nao_realizado, "pendencias": e.pendencias,
            "pendencia_impeditiva": e.pendencia_impeditiva, "observacao": e.observacao, "acesso_tipo": e.acesso_tipo,
            "acesso_pavimento": e.acesso_pavimento, "acesso_elevador": e.acesso_elevador,
            "acesso_escada": e.acesso_escada, "acesso_porta_largura_mm": e.acesso_porta_largura_mm,
            "acesso_observacao": e.acesso_observacao, "finalizado_em": e.finalizado_em,
            "itens": [{"item_id": i.item_id, "resposta": i.resposta, "observacao": i.observacao,
                       "motivo_reprovacao": i.motivo_reprovacao} for i in e.itens],
            "medidas": [{"item_id": m.item_id, "titulo": m.titulo, "valor_mm": m.valor_mm, "chave": m.chave, "parede": m.parede}
                        for m in e.medidas],
            "arquivos": [{"id": f.id, "tipo": f.tipo, "item_id": f.item_id, "nome": f.nome, "tamanho": f.tamanho,
                          "medida_chave": f.medida_chave}
                         for f in e.arquivos]}


def _contrato_completo(db: Session, ctx: Contexto, c: ContratoEngenharia) -> dict:
    nomes = _nomes_contratos(db, [c])
    itens = ctr.itens_checklist(db, c)
    docs = list(db.scalars(select(DocumentoEngenharia).where(DocumentoEngenharia.contrato_id == c.id)
                           .order_by(DocumentoEngenharia.id)))
    sols = list(db.scalars(select(SolicitacaoVisita).where(SolicitacaoVisita.contrato_id == c.id)
                           .order_by(SolicitacaoVisita.id.desc())))
    libs = list(db.scalars(select(Liberacao).where(Liberacao.contrato_id == c.id).order_by(Liberacao.id)))
    alts = list(db.scalars(select(AlteracaoProjeto).where(AlteracaoProjeto.contrato_id == c.id)
                           .order_by(AlteracaoProjeto.id.desc())))
    desvios = list(db.scalars(select(Desvio).where(Desvio.contrato_id == c.id).order_by(Desvio.id.desc())))
    amb_nome = {a.id: a.nome for a in c.ambientes}
    proprio = c.consultor_id == ctx.usuario.id
    gerente = ctx.usuario.admin or ctx.pode("ENG_EXCECOES", "aprovar")
    pode_editar = (proprio or gerente) and ctx.pode("ENG_CONTRATOS", "alterar")
    return {
        **_resumo_contrato(db, c, nomes),
        "especificador": c.especificador, "projetista_id": c.projetista_id, "endereco_montagem": c.endereco_montagem,
        "responsavel_obra": c.responsavel_obra, "contato_obra": c.contato_obra, "reaproveitamento": c.reaproveitamento,
        "fechamento_outras_lojas": c.fechamento_outras_lojas, "espessura_bancada": c.espessura_bancada,
        "observacao": c.observacao, "dossie_id": c.dossie_id, "formalizacao_id": c.formalizacao_id, "quantidade_ambientes": c.quantidade_ambientes,
        "completude": ctr.completude(db, c),
        "checklist": [{"id": i.id, "descricao": i.descricao} for i in itens],
        "ambientes_detalhe": [_ambiente_dict(db, a, itens) for a in c.ambientes],
        "documentos": [{"id": d.id, "categoria": d.categoria, "categoria_nome": CATEGORIAS_DOCUMENTO[d.categoria],
                        "nome": d.nome, "tamanho": d.tamanho, "enviado_em": d.enviado_em, "validacao": d.validacao,
                        "observacao_validacao": d.observacao_validacao, "sha256": d.sha256} for d in docs],
        "solicitacoes": [_solicitacao_dict(db, s) for s in sols],
        "liberacoes": [{"id": l.id, "numero": l.numero, "estado": l.estado, "aprovados": l.aprovados,
                        "pendentes": l.pendentes, "justificativa": l.justificativa, "parecer": l.parecer}
                       for l in libs],
        "passagens": [{"id": p.id, "numero": p.numero, "tipo": p.tipo, "estado": p.estado, "versao": p.versao,
                       "data_agendada": p.data_agendada, "realizada_em": p.realizada_em, "observacao": p.observacao,
                       "justificativa": p.justificativa, "parecer": p.parecer,
                       "ambientes": [amb_nome.get(pa.ambiente_id) for pa in p.ambientes]} for p in pasta.lotes(db, c)],
        "alteracoes": [_alteracao_dict(a, amb_nome) for a in alts],
        "desvios": [_desvio_dict(d) for d in desvios],
        "permissoes": {"editar": pode_editar, "gerente": gerente, "papel": regras.papel(ctx),
                       "anexar": ctx.pode("ENG_DOCUMENTOS", "incluir") and (proprio or gerente),
                       "validar_documentos": ctx.pode("ENG_DOCUMENTOS", "validar"),
                       "solicitar": ctx.pode("ENG_SOLICITACOES", "incluir") and (proprio or gerente),
                       "passagem": ctx.pode("ENG_PASSAGEM", "incluir") and (proprio or gerente),
                       "realizar_passagem": ctx.pode("ENG_PASSAGEM", "realizar"),
                       "alteracoes": ctx.pode("ENG_ALTERACOES", "incluir"),
                       "desvios": ctx.pode("ENG_DESVIOS", "incluir"),
                       "reabrir": ctx.pode("ENG_AMBIENTES", "reabrir") and (proprio or gerente)},
    }


def _alteracao_dict(a: AlteracaoProjeto, amb_nome: dict) -> dict:
    return {"id": a.id, "contrato_id": a.contrato_id, "ambiente_id": a.ambiente_id,
            "ambiente": amb_nome.get(a.ambiente_id), "data": a.data, "perfil": a.perfil, "categoria": a.categoria,
            "categoria_nome": CATEGORIAS_ALTERACAO[a.categoria][0], "responsabilidade": a.responsabilidade,
            "descricao": a.descricao, "evidencia": a.evidencia, "versao_anterior": a.versao_anterior,
            "versao_nova": a.versao_nova, "impacto": a.impacto, "estado": a.estado, "versao": a.versao}


def _desvio_dict(d: Desvio) -> dict:
    return {"id": d.id, "contrato_id": d.contrato_id, "numero": d.numero, "tipo": d.tipo,
            "tipo_nome": TIPOS_DESVIO.get(d.tipo, d.tipo), "motivo": d.motivo, "justificativa": d.justificativa,
            "prioridade": d.prioridade, "prazo_normal": d.prazo_normal, "prazo_especial": d.prazo_especial,
            "dias_antecipados": d.dias_antecipados, "ambientes_afetados": d.ambientes_afetados,
            "etapa_afetada": d.etapa_afetada, "impacto_agenda": d.impacto_agenda,
            "fila_ultrapassada": d.fila_ultrapassada, "impacto_avaliado": d.impacto_avaliado,
            "responsavel_id": d.responsavel_id, "estado": d.estado, "cumpriu_prazo": d.cumpriu_prazo,
            "concluido_em": d.concluido_em, "versao": d.versao}


# ---- referências -------------------------------------------------------------------------------------------------

@router.get("/referencias")
def referencias(ctx: Contexto = Depends(perm("ENG_CONTRATOS", "consultar")), db: Session = Depends(get_db)):
    """Catálogos para as telas: categorias, projetistas, eletros, conferentes, consultores e configuração."""
    cfg = regras.configuracao(db, ctx.coligada.id)
    db.commit()
    return {
        "categorias_documento": CATEGORIAS_DOCUMENTO, "categorias_reagendamento": CATEGORIAS_REAGENDAMENTO,
        "categorias_alteracao": {k: v[0] for k, v in CATEGORIAS_ALTERACAO.items()}, "tipos_desvio": TIPOS_DESVIO,
        "etapas_desvio": ETAPAS_DESVIO,
        "projetistas": [{"id": p.id, "nome": p.nome, "email": p.email, "ativo": p.ativo} for p in db.scalars(
            select(Projetista).where(Projetista.coligada_id == ctx.coligada.id).order_by(Projetista.nome))],
        "eletros": [{"id": t.id, "nome": t.nome, "ativo": t.ativo} for t in db.scalars(
            select(TipoEletro).where(TipoEletro.coligada_id == ctx.coligada.id).order_by(TipoEletro.nome))],
        "conferentes": [{"id": u.id, "nome": u.nome} for u in visitas.conferentes_ativos(db, ctx.coligada.id)],
        "consultores": [{"id": u.id, "nome": u.nome} for u in regras.usuarios_com(db, ctx.coligada.id,
                                                                                    "ENG_CONTRATOS", "incluir")],
        "gerentes": [{"id": u.id, "nome": u.nome} for u in regras.usuarios_com(db, ctx.coligada.id,
                                                                                 "ENG_EXCECOES", "aprovar")],
        "configuracao": _config_dict(cfg), "papel": regras.papel(ctx), "usuario_id": ctx.usuario.id,
    }


def _config_dict(cfg) -> dict:
    return {"dias_regulares": [int(x) for x in cfg.dias_regulares.split(",") if x],
            "capacidade_medicao": cfg.capacidade_medicao, "capacidade_vistoria": cfg.capacidade_vistoria,
            "antecedencia_dias_uteis": cfg.antecedencia_dias_uteis,
            "documentos_visita": [x for x in cfg.documentos_visita.split(",") if x],
            "emails_habilitados": cfg.emails_habilitados}


@router.get("/painel")
def painel(ctx: Contexto = Depends(perm("ENG_CONTRATOS", "consultar")), db: Session = Depends(get_db)):
    """Início: o que espera cada papel."""
    base = select(SolicitacaoVisita).join(ContratoEngenharia, ContratoEngenharia.id == SolicitacaoVisita.contrato_id) \
        .where(ContratoEngenharia.coligada_id == ctx.coligada.id)
    hoje = date.today()
    minhas = [s for s in db.scalars(base.where(SolicitacaoVisita.conferente_id == ctx.usuario.id,
                                               SolicitacaoVisita.estado.in_((CONFIRMADA, REAGENDADA, EM_EXECUCAO))))]
    contratos = select(ContratoEngenharia).where(ContratoEngenharia.coligada_id == ctx.coligada.id)
    if not ctx.pode("ENG_CONTRATOS", "ver_todos"):
        contratos = contratos.where(ContratoEngenharia.consultor_id == ctx.usuario.id)
    meus = list(db.scalars(contratos))
    revisao = [a for c in meus for a in c.ambientes if a.precisa_revisao]
    return {
        "papel": regras.papel(ctx),
        "contratos": len(meus), "ambientes_em_revisao": len(revisao),
        "aguardando_gerente": len(list(db.scalars(base.where(SolicitacaoVisita.estado == AGUARDANDO_GERENTE)))),
        "aguardando_confirmacao": len(list(db.scalars(base.where(SolicitacaoVisita.estado == AGUARDANDO_LIDER)))),
        "propostas_de_data": len(list(db.scalars(select(Reagendamento).join(
            SolicitacaoVisita, SolicitacaoVisita.id == Reagendamento.solicitacao_id).join(
            ContratoEngenharia, ContratoEngenharia.id == SolicitacaoVisita.contrato_id).where(
            ContratoEngenharia.coligada_id == ctx.coligada.id, Reagendamento.situacao == AGUARDANDO_GERENTE)))),
        "liberacoes_pendentes": len(list(db.scalars(select(Liberacao).join(
            ContratoEngenharia, ContratoEngenharia.id == Liberacao.contrato_id).where(
            ContratoEngenharia.coligada_id == ctx.coligada.id, Liberacao.estado == AGUARDANDO_GERENTE)))),
        "lotes_pendentes": len(list(db.scalars(select(PassagemPasta).join(
            ContratoEngenharia, ContratoEngenharia.id == PassagemPasta.contrato_id).where(
            ContratoEngenharia.coligada_id == ctx.coligada.id, PassagemPasta.estado == AGUARDANDO_GERENTE)))),
        "minhas_visitas_hoje": [_solicitacao_dict(db, s) for s in minhas if s.data_confirmada == hoje],
        "minhas_proximas_visitas": [_solicitacao_dict(db, s) for s in sorted(
            minhas, key=lambda s: (s.data_confirmada or hoje, s.hora_confirmada or s.hora_desejada)) if
            (s.data_confirmada or hoje) > hoje][:10],
        "revisoes": [{"contrato_id": a.contrato_id, "ambiente": a.nome, "motivo": a.motivo_revisao} for a in revisao][:20],
    }


# ---- contratos ----------------------------------------------------------------------------------------------------

@router.get("/contratos")
def listar_contratos(q: str | None = None, situacao_pasta: str | None = None, consultor_id: int | None = None,
                     ctx: Contexto = Depends(perm("ENG_CONTRATOS", "consultar")), db: Session = Depends(get_db)):
    stmt = select(ContratoEngenharia).where(ContratoEngenharia.coligada_id == ctx.coligada.id)
    if not ctx.pode("ENG_CONTRATOS", "ver_todos"):
        stmt = stmt.where(ContratoEngenharia.consultor_id == ctx.usuario.id)
    if consultor_id:
        stmt = stmt.where(ContratoEngenharia.consultor_id == consultor_id)
    if situacao_pasta:
        stmt = stmt.where(ContratoEngenharia.situacao_pasta == situacao_pasta)
    lista = list(db.scalars(stmt.order_by(ContratoEngenharia.id.desc()).limit(500)))
    nomes = _nomes_contratos(db, lista)
    saida = [_resumo_contrato(db, c, nomes) for c in lista]
    if q:
        t = q.lower()
        saida = [x for x in saida if t in (x["numero_cadastro"] or "").lower() or t in (x["numero_contrato"] or "").lower()
                 or t in (x["cliente"] or "").lower()]
    db.commit()
    return saida


@router.post("/contratos", status_code=201)
def criar_contrato(dados: ContratoIn, ctx: Contexto = Depends(perm("ENG_CONTRATOS", "incluir")),
                   db: Session = Depends(get_db)):
    c = ctr.criar_contrato(db, ctx, dados.model_dump())
    db.commit()
    return _contrato_completo(db, ctx, c)


class DoDossieIn(BaseModel):  # claude-2 — V10 pacote B (V10-PROJ-01)
    dossie_id: int
    formalizacao_id: int | None = None


@router.post("/contratos/do-dossie", status_code=201)
def criar_contrato_do_dossie(dados: DoDossieIn, ctx: Contexto = Depends(perm("ENG_CONTRATOS", "incluir")),
                             db: Session = Depends(get_db)):
    """Cria o contrato da engenharia a partir do dossiê (cliente, arquiteto, endereço e ambientes da formalização)."""
    from app.modules.engenharia import formalizacao_v10 as f10
    from app.modules.formalizacao.models import DossieProjeto, Formalizacao, LIBERADA, EM_SUPRIMENTOS, REVISAO_TECNICA
    d = db.get(DossieProjeto, dados.dossie_id)
    if d is None:
        raise HTTPException(404, "Dossiê não encontrado")
    st = select(Formalizacao).where(Formalizacao.dossie_id == d.id, Formalizacao.coligada_id == ctx.coligada.id)
    if dados.formalizacao_id:
        st = st.where(Formalizacao.id == dados.formalizacao_id)
    f = db.scalar(st.order_by(Formalizacao.id.desc()).limit(1))
    if f is None:
        raise RegraNegocio("O dossiê não tem formalização nesta empresa")
    if f.estado not in (LIBERADA, EM_SUPRIMENTOS):
        raise RegraNegocio("A formalização precisa estar liberada para a produção para abrir a engenharia")
    c = f10.criar_do_dossie(db, d, f, ctx.usuario.id, ctx)
    db.commit()
    return _contrato_completo(db, ctx, c)


@router.get("/contratos/{id}")
def obter_contrato(id: int, ctx: Contexto = Depends(perm("ENG_CONTRATOS", "consultar")), db: Session = Depends(get_db)):
    c = regras.contrato_visivel(db, ctx, id)
    dados = _contrato_completo(db, ctx, c)
    db.commit()
    return dados


@router.put("/contratos/{id}")
def alterar_contrato(id: int, dados: ContratoAlteracaoIn, ctx: Contexto = Depends(perm("ENG_CONTRATOS", "alterar")),
                     db: Session = Depends(get_db)):
    c = regras.contrato_visivel(db, ctx, id, editar=True)
    corpo = dados.model_dump(exclude={"versao"})
    if not ctx.pode("ENG_EXCECOES", "aprovar"):
        corpo.pop("consultor_id", None)
    elif corpo.get("consultor_id") is None:
        corpo.pop("consultor_id")
    ctr.atualizar_contrato(db, ctx, c, corpo, dados.versao)
    db.commit()
    return _contrato_completo(db, ctx, c)


@router.put("/contratos/{id}/ambientes")
def salvar_ambientes(id: int, dados: AmbientesIn, ctx: Contexto = Depends(perm("ENG_AMBIENTES", "alterar")),
                     db: Session = Depends(get_db)):
    c = regras.contrato_visivel(db, ctx, id, editar=True)
    ctr.salvar_ambientes(db, ctx, c, dados.ambientes, dados.versao)
    db.commit()
    db.refresh(c)
    return _contrato_completo(db, ctx, c)


@router.post("/contratos/{id}/ambientes/{ambiente_id}/revisao")
def revisao_comercial(id: int, ambiente_id: int, dados: TextoIn,
                      ctx: Contexto = Depends(perm("ENG_AMBIENTES", "alterar")), db: Session = Depends(get_db)):
    c = regras.contrato_visivel(db, ctx, id, editar=True)
    a = _get(db, AmbienteEngenharia, ambiente_id, "Ambiente")
    if a.contrato_id != c.id:
        raise HTTPException(404, "Ambiente não encontrado")
    ctr.registrar_revisao(db, ctx, c, a, dados.descricao)
    db.commit()
    return _contrato_completo(db, ctx, c)


@router.post("/contratos/{id}/ambientes/{ambiente_id}/reabrir")
def reabrir_ambiente(id: int, ambiente_id: int, dados: ReaberturaIn,
                     ctx: Contexto = Depends(perm("ENG_AMBIENTES", "reabrir")), db: Session = Depends(get_db)):
    c = regras.contrato_visivel(db, ctx, id, editar=True)
    a = _get(db, AmbienteEngenharia, ambiente_id, "Ambiente")
    if a.contrato_id != c.id:
        raise HTTPException(404, "Ambiente não encontrado")
    pasta.reabrir(db, ctx, c, a, dados.tipo, dados.motivo)
    db.commit()
    return _contrato_completo(db, ctx, c)


@router.get("/contratos/{id}/eventos")
def eventos(id: int, ctx: Contexto = Depends(perm("ENG_CONTRATOS", "consultar")), db: Session = Depends(get_db)):
    regras.contrato_visivel(db, ctx, id)
    lista = list(db.scalars(select(EventoEngenharia).where(EventoEngenharia.contrato_id == id)
                            .order_by(EventoEngenharia.id.desc()).limit(500)))
    nomes = _nomes(db, Usuario, [e.usuario_id for e in lista])
    return [{"data": e.data, "usuario": nomes.get(e.usuario_id, "Sistema"), "perfil": e.perfil, "entidade": e.entidade,
             "acao": e.acao, "detalhe": e.detalhe} for e in lista]


@router.get("/contratos/{id}/relatorio")
def relatorio(id: int, ctx: Contexto = Depends(perm("ENG_CONTRATOS", "consultar")), db: Session = Depends(get_db)):
    """Relatório técnico do contrato (a tela monta a página A4 para impressão)."""
    c = regras.contrato_visivel(db, ctx, id)
    dados = _contrato_completo(db, ctx, c)
    sols = list(db.scalars(select(SolicitacaoVisita).where(SolicitacaoVisita.contrato_id == c.id)
                           .order_by(SolicitacaoVisita.id)))
    dados["visitas"] = [_solicitacao_dict(db, s, completo=True) for s in sols]
    dados["emitido_em"] = regras.agora()
    dados["emitido_por"] = ctx.usuario.nome
    return dados


# ---- documentos -------------------------------------------------------------------------------------------------------

@router.post("/contratos/{id}/documentos", status_code=201)
async def anexar_documento(id: int, categoria: str = Form(...), arquivo: UploadFile = File(...),
                           ctx: Contexto = Depends(perm("ENG_DOCUMENTOS", "incluir")), db: Session = Depends(get_db)):
    c = regras.contrato_visivel(db, ctx, id, editar=True)
    try:
        conteudo = await arquivo.read(ctr.LIMITE_ARQUIVO + 1)
        ctr.anexar(db, ctx, c, categoria, arquivo.filename or "arquivo", arquivo.content_type or "", conteudo)
    finally:
        await arquivo.close()
    db.commit()
    return _contrato_completo(db, ctx, c)


@router.get("/documentos/{id}/arquivo")
def baixar_documento(id: int, ctx: Contexto = Depends(perm("ENG_DOCUMENTOS", "consultar")),
                     db: Session = Depends(get_db)):
    d = _get(db, DocumentoEngenharia, id, "Documento")
    regras.contrato_visivel(db, ctx, d.contrato_id)
    return Response(d.conteudo, media_type=d.tipo or "application/octet-stream", headers={
        "Content-Disposition": f"inline; filename*=UTF-8''{quote(d.nome)}", "X-Content-Type-Options": "nosniff"})


@router.delete("/documentos/{id}")
def excluir_documento(id: int, ctx: Contexto = Depends(perm("ENG_DOCUMENTOS", "excluir")),
                      db: Session = Depends(get_db)):
    d = _get(db, DocumentoEngenharia, id, "Documento")
    c = regras.contrato_visivel(db, ctx, d.contrato_id, editar=True)
    ctr.excluir_documento(db, ctx, d)
    db.commit()
    return _contrato_completo(db, ctx, c)


@router.post("/documentos/{id}/validar")
def validar_documento(id: int, dados: ValidacaoDocumentoIn, ctx: Contexto = Depends(perm("ENG_DOCUMENTOS", "validar")),
                      db: Session = Depends(get_db)):
    d = _get(db, DocumentoEngenharia, id, "Documento")
    c = regras.contrato_visivel(db, ctx, d.contrato_id)
    ctr.validar_documento(db, ctx, d, dados.aprovado, dados.observacao)
    db.commit()
    return _contrato_completo(db, ctx, c)


# ---- solicitações, agenda e execução --------------------------------------------------------------------------------

@router.post("/contratos/{id}/solicitacoes", status_code=201)
def solicitar(id: int, dados: SolicitacaoIn, ctx: Contexto = Depends(perm("ENG_SOLICITACOES", "incluir")),
              db: Session = Depends(get_db)):
    c = regras.contrato_visivel(db, ctx, id, editar=True)
    s = visitas.solicitar(db, ctx, c, dados)
    db.commit()
    return _solicitacao_dict(db, s, completo=True)


@router.get("/solicitacoes")
def listar_solicitacoes(estado: str | None = None, etapa: str | None = None, minhas: bool = False,
                        ativas: bool = False, ctx: Contexto = Depends(perm("ENG_AGENDA", "consultar")),
                        db: Session = Depends(get_db)):
    stmt = select(SolicitacaoVisita).join(ContratoEngenharia, ContratoEngenharia.id == SolicitacaoVisita.contrato_id) \
        .where(ContratoEngenharia.coligada_id == ctx.coligada.id)
    if estado:
        stmt = stmt.where(SolicitacaoVisita.estado.in_(estado.split(",")))
    if ativas:
        stmt = stmt.where(SolicitacaoVisita.estado.in_(SOLICITACAO_ATIVA))
    if etapa:
        stmt = stmt.where(SolicitacaoVisita.etapa == etapa)
    if minhas:
        stmt = stmt.where(SolicitacaoVisita.conferente_id == ctx.usuario.id)
    if not ctx.pode("ENG_CONTRATOS", "ver_todos"):
        stmt = stmt.where(ContratoEngenharia.consultor_id == ctx.usuario.id)
    return [_solicitacao_dict(db, s) for s in db.scalars(stmt.order_by(SolicitacaoVisita.id.desc()).limit(500))]


@router.get("/solicitacoes/{id}")
def obter_solicitacao(id: int, ctx: Contexto = Depends(perm("ENG_AGENDA", "consultar")), db: Session = Depends(get_db)):
    s = _solicitacao(db, ctx, id)
    return _solicitacao_dict(db, s, completo=True)


@router.post("/solicitacoes/{id}/decidir")
def decidir_solicitacao(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm("ENG_EXCECOES", "aprovar")),
                        db: Session = Depends(get_db)):
    s = visitas.decidir_excecao(db, ctx, _solicitacao(db, ctx, id), dados.aprovar, dados.parecer, dados.versao)
    db.commit()
    return _solicitacao_dict(db, s, completo=True)


@router.post("/solicitacoes/{id}/confirmar")
def confirmar(id: int, dados: ConfirmacaoIn, ctx: Contexto = Depends(perm("ENG_AGENDA", "confirmar")),
              db: Session = Depends(get_db)):
    s = visitas.confirmar(db, ctx, _solicitacao(db, ctx, id), dados, dados.versao)
    db.commit()
    return _solicitacao_dict(db, s, completo=True)


@router.post("/solicitacoes/{id}/reagendar")
def reagendar(id: int, dados: ReagendamentoIn, ctx: Contexto = Depends(perm("ENG_AGENDA", "reagendar")),
              db: Session = Depends(get_db)):
    s = visitas.reagendar(db, ctx, _solicitacao(db, ctx, id), dados, dados.versao)
    db.commit()
    return _solicitacao_dict(db, s, completo=True)


@router.post("/solicitacoes/{id}/cancelar")
def cancelar(id: int, dados: MotivoVersaoIn, ctx: Contexto = Depends(perm("ENG_SOLICITACOES", "cancelar")),
             db: Session = Depends(get_db)):
    s = _solicitacao(db, ctx, id)
    if not ctx.pode("ENG_AGENDA", "confirmar"):
        regras.contrato_visivel(db, ctx, s.contrato_id, editar=True)
    visitas.cancelar(db, ctx, s, dados.motivo, dados.versao)
    db.commit()
    return _solicitacao_dict(db, s, completo=True)


@router.post("/solicitacoes/{id}/iniciar")
def iniciar(id: int, ctx: Contexto = Depends(perm("ENG_EXECUCAO", "executar")), db: Session = Depends(get_db)):
    s = visitas.iniciar(db, ctx, _solicitacao(db, ctx, id))
    db.commit()
    return _solicitacao_dict(db, s, completo=True)


@router.put("/solicitacoes/{id}/ambientes/{ambiente_id}")
def salvar_execucao(id: int, ambiente_id: int, dados: ExecucaoIn,
                    ctx: Contexto = Depends(perm("ENG_EXECUCAO", "executar")), db: Session = Depends(get_db)):
    s = _solicitacao(db, ctx, id)
    e = visitas.salvar_rascunho(db, ctx, s, ambiente_id, dados)
    db.commit()
    return _execucao_dict(e)


# claude-2 — V10 pacote B2 (AUT-033): sincronização do que foi medido sem sinal
@router.post("/solicitacoes/{id}/ambientes/{ambiente_id}/sincronizar")
def sincronizar_offline(id: int, ambiente_id: int, dados: offline.SincronizacaoIn,
                        ctx: Contexto = Depends(perm("ENG_EXECUCAO", "executar")), db: Session = Depends(get_db)):
    s = _solicitacao(db, ctx, id)
    resp = offline.sincronizar(db, ctx, s, ambiente_id, dados)
    db.commit()
    return {"duplicado": resp["duplicado"], "medidas_aplicadas": resp["medidas_aplicadas"],
            "execucao": _execucao_dict(visitas.execucao(db, s, ambiente_id, criar=False))}


@router.post("/solicitacoes/{id}/ambientes/{ambiente_id}/arquivos", status_code=201)
async def anexar_evidencia(id: int, ambiente_id: int, tipo: str = Form(...), item_id: int | None = Form(None),
                           arquivo: UploadFile = File(...), medida_chave: str | None = Form(None), ctx: Contexto = Depends(perm("ENG_EXECUCAO", "executar")),
                           db: Session = Depends(get_db)):
    s = _solicitacao(db, ctx, id)
    try:
        conteudo = await arquivo.read(ctr.LIMITE_VIDEO + 1)
        visitas.anexar(db, ctx, s, ambiente_id, tipo, item_id, arquivo.filename or "arquivo",
                       arquivo.content_type or "", conteudo, medida_chave=medida_chave)
    finally:
        await arquivo.close()
    db.commit()
    return _execucao_dict(visitas.execucao(db, s, ambiente_id, criar=False))


@router.get("/arquivos/{id}")
def baixar_evidencia(id: int, ctx: Contexto = Depends(perm("ENG_CONTRATOS", "consultar")), db: Session = Depends(get_db)):
    f = _get(db, ArquivoExecucao, id, "Arquivo")
    e = db.get(ExecucaoAmbiente, f.execucao_id)
    s = db.get(SolicitacaoVisita, e.solicitacao_id)
    regras.contrato_visivel(db, ctx, s.contrato_id)
    return Response(f.conteudo, media_type=f.mime or "application/octet-stream", headers={
        "Content-Disposition": f"inline; filename*=UTF-8''{quote(f.nome)}", "X-Content-Type-Options": "nosniff"})


@router.delete("/arquivos/{id}")
def excluir_evidencia(id: int, ctx: Contexto = Depends(perm("ENG_EXECUCAO", "executar")), db: Session = Depends(get_db)):
    f = _get(db, ArquivoExecucao, id, "Arquivo")
    e = db.get(ExecucaoAmbiente, f.execucao_id)
    if e.finalizado_em:
        raise RegraNegocio("Registro finalizado: a evidência fica preservada")
    db.delete(f)
    db.commit()
    return {"ok": True}


@router.post("/solicitacoes/{id}/ambientes/{ambiente_id}/finalizar")
def finalizar(id: int, ambiente_id: int, dados: VersaoIn, ctx: Contexto = Depends(perm("ENG_EXECUCAO", "executar")),
              db: Session = Depends(get_db)):
    s = _solicitacao(db, ctx, id)
    visitas.finalizar(db, ctx, s, ambiente_id, dados.versao)
    db.commit()
    return _solicitacao_dict(db, s, completo=True)


@router.get("/agenda")
def agenda(etapa: str = Query(..., pattern="^(VISTORIA|MEDICAO)$"), inicio: date | None = None, fim: date | None = None,
           ctx: Contexto = Depends(perm("ENG_AGENDA", "consultar")), db: Session = Depends(get_db)):
    inicio = inicio or date.today().replace(day=1)
    fim = fim or inicio + timedelta(days=42)
    return [_solicitacao_dict(db, s) for s in visitas.agenda(db, ctx.coligada.id, etapa, inicio, fim)]


# claude-2 — V10 pacote B2 (AUT-032)
@router.get("/contratos/{id}/janelas")
def janelas(id: int, etapa: str = Query("VISTORIA", pattern="^(VISTORIA|MEDICAO)$"), dias: int = Query(21, ge=1, le=60),
            ctx: Contexto = Depends(perm("ENG_SOLICITACOES", "incluir")), db: Session = Depends(get_db)):
    regras.contrato_visivel(db, ctx, id)
    return {"etapa": etapa, "janelas": visitas.janelas_livres(db, ctx.coligada.id, ctx.filial.id if ctx.filial else None,
                                                              etapa, dias)}


@router.get("/equipe")
def equipe(dia: date | None = None, ctx: Contexto = Depends(perm("ENG_AGENDA", "consultar")),
           db: Session = Depends(get_db)):
    return {"dia": dia or date.today(), "equipe": visitas.capacidade_da_equipe(db, ctx.coligada.id, dia or date.today())}


# ---- aprovações gerenciais -------------------------------------------------------------------------------------------

@router.get("/aprovacoes")
def aprovacoes(ctx: Contexto = Depends(perm("ENG_EXCECOES", "consultar")), db: Session = Depends(get_db)):
    def doc(modelo):
        return select(modelo).join(ContratoEngenharia, ContratoEngenharia.id == modelo.contrato_id) \
            .where(ContratoEngenharia.coligada_id == ctx.coligada.id)
    sol = [_solicitacao_dict(db, s) for s in db.scalars(doc(SolicitacaoVisita).where(
        SolicitacaoVisita.estado == AGUARDANDO_GERENTE))]
    props = []
    for r in db.scalars(select(Reagendamento).where(Reagendamento.situacao == AGUARDANDO_GERENTE)):
        s = db.get(SolicitacaoVisita, r.solicitacao_id)
        c = db.get(ContratoEngenharia, s.contrato_id)
        if c.coligada_id != ctx.coligada.id:
            continue
        props.append({"id": r.id, "solicitacao": _solicitacao_dict(db, s), "nova_data": r.nova_data,
                      "nova_hora": r.nova_hora.strftime("%H:%M"), "data_anterior": r.data_anterior,
                      "motivo": r.motivo, "categoria": CATEGORIAS_REAGENDAMENTO.get(r.categoria, r.categoria),
                      "conferente": _nomes(db, Usuario, [r.conferente_id]).get(r.conferente_id)})
    libs = []
    for l in db.scalars(doc(Liberacao).where(Liberacao.estado == AGUARDANDO_GERENTE)):
        c = db.get(ContratoEngenharia, l.contrato_id)
        libs.append({"id": l.id, "numero": l.numero, "contrato_id": c.id, "contrato": c.numero_cadastro,
                     "aprovados": l.aprovados, "pendentes": l.pendentes, "justificativa": l.justificativa})
    lotes = []
    for p in db.scalars(doc(PassagemPasta).where(PassagemPasta.estado == AGUARDANDO_GERENTE)):
        c = db.get(ContratoEngenharia, p.contrato_id)
        nomes = {a.id: a.nome for a in c.ambientes}
        lotes.append({"id": p.id, "numero": p.numero, "contrato_id": c.id, "contrato": c.numero_cadastro,
                      "ambientes": [nomes.get(pa.ambiente_id) for pa in p.ambientes], "justificativa": p.justificativa})
    return {"solicitacoes": sol, "propostas": props, "liberacoes": libs, "lotes": lotes}


@router.post("/propostas/{id}/decidir")
def decidir_proposta(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm("ENG_EXCECOES", "aprovar")),
                     db: Session = Depends(get_db)):
    r = _get(db, Reagendamento, id, "Proposta de data")
    s = visitas.decidir_proposta(db, ctx, r, dados.aprovar, dados.parecer)
    db.commit()
    return _solicitacao_dict(db, s, completo=True)


@router.post("/contratos/{id}/liberacao", status_code=201)
def pedir_liberacao(id: int, dados: JustificativaIn, ctx: Contexto = Depends(perm("ENG_PASSAGEM", "incluir")),
                    db: Session = Depends(get_db)):
    c = regras.contrato_visivel(db, ctx, id, editar=True)
    pasta.solicitar_liberacao(db, ctx, c, dados.justificativa)
    db.commit()
    return _contrato_completo(db, ctx, c)


@router.post("/liberacoes/{id}/decidir")
def decidir_liberacao(id: int, dados: LiberacaoDecisaoIn, ctx: Contexto = Depends(perm("ENG_EXCECOES", "aprovar")),
                      db: Session = Depends(get_db)):
    lib = _get(db, Liberacao, id, "Liberação")
    c = regras.contrato_visivel(db, ctx, lib.contrato_id)
    pasta.decidir_liberacao(db, ctx, lib, dados.aprovar, dados.parecer, dados.gerar_medicao)
    db.commit()
    return _contrato_completo(db, ctx, c)


# ---- passagem de pasta --------------------------------------------------------------------------------------------

@router.post("/contratos/{id}/passagem-integral", status_code=201)
def passagem_integral(id: int, dados: PassagemIntegralIn, ctx: Contexto = Depends(perm("ENG_PASSAGEM", "incluir")),
                      db: Session = Depends(get_db)):
    c = regras.contrato_visivel(db, ctx, id, editar=True)
    pasta.agendar_integral(db, ctx, c, dados.data, dados.observacao)
    db.commit()
    return _contrato_completo(db, ctx, c)


@router.post("/contratos/{id}/passagem-parcial", status_code=201)
def passagem_parcial(id: int, dados: PassagemParcialIn, ctx: Contexto = Depends(perm("ENG_PASSAGEM", "incluir")),
                     db: Session = Depends(get_db)):
    c = regras.contrato_visivel(db, ctx, id, editar=True)
    pasta.solicitar_parcial(db, ctx, c, dados.ambiente_ids, dados.justificativa)
    db.commit()
    return _contrato_completo(db, ctx, c)


@router.post("/passagens/{id}/decidir")
def decidir_lote(id: int, dados: DecisaoIn, ctx: Contexto = Depends(perm("ENG_EXCECOES", "aprovar")),
                 db: Session = Depends(get_db)):
    p = _get(db, PassagemPasta, id, "Passagem")
    c = regras.contrato_visivel(db, ctx, p.contrato_id)
    pasta.decidir_parcial(db, ctx, p, dados.aprovar, dados.parecer)
    db.commit()
    return _contrato_completo(db, ctx, c)


@router.post("/passagens/{id}/agendar")
def agendar_lote(id: int, dados: AgendarLoteIn, ctx: Contexto = Depends(perm("ENG_PASSAGEM", "incluir")),
                 db: Session = Depends(get_db)):
    p = _get(db, PassagemPasta, id, "Passagem")
    c = regras.contrato_visivel(db, ctx, p.contrato_id, editar=True)
    pasta.agendar_lote(db, ctx, p, dados.data, dados.observacao, dados.versao)
    db.commit()
    return _contrato_completo(db, ctx, c)


@router.post("/passagens/{id}/realizar")
def realizar_passagem(id: int, dados: VersaoIn, ctx: Contexto = Depends(perm("ENG_PASSAGEM", "realizar")),
                      db: Session = Depends(get_db)):
    p = _get(db, PassagemPasta, id, "Passagem")
    c = regras.contrato_visivel(db, ctx, p.contrato_id)
    pasta.realizar(db, ctx, p, dados.versao)
    db.commit()
    return _contrato_completo(db, ctx, c)


@router.post("/passagens/{id}/cancelar")
def cancelar_passagem(id: int, dados: MotivoVersaoIn, ctx: Contexto = Depends(perm("ENG_PASSAGEM", "incluir")),
                      db: Session = Depends(get_db)):
    p = _get(db, PassagemPasta, id, "Passagem")
    c = regras.contrato_visivel(db, ctx, p.contrato_id, editar=True)
    pasta.cancelar_passagem(db, ctx, p, dados.motivo)
    db.commit()
    return _contrato_completo(db, ctx, c)


# ---- alterações e desvios -----------------------------------------------------------------------------------------

@router.get("/alteracoes")
def listar_alteracoes(estado: str | None = None, ctx: Contexto = Depends(perm("ENG_ALTERACOES", "consultar")),
                      db: Session = Depends(get_db)):
    stmt = select(AlteracaoProjeto).join(ContratoEngenharia, ContratoEngenharia.id == AlteracaoProjeto.contrato_id) \
        .where(ContratoEngenharia.coligada_id == ctx.coligada.id)
    if estado:
        stmt = stmt.where(AlteracaoProjeto.estado == estado)
    lista = list(db.scalars(stmt.order_by(AlteracaoProjeto.id.desc()).limit(500)))
    amb = _nomes(db, AmbienteEngenharia, [a.ambiente_id for a in lista])
    contratos = {c.id: c.numero_cadastro for c in db.scalars(select(ContratoEngenharia).where(
        ContratoEngenharia.id.in_({a.contrato_id for a in lista})))} if lista else {}
    return [{**_alteracao_dict(a, amb), "contrato": contratos.get(a.contrato_id)} for a in lista]


@router.post("/contratos/{id}/alteracoes", status_code=201)
def registrar_alteracao(id: int, dados: AlteracaoIn, ctx: Contexto = Depends(perm("ENG_ALTERACOES", "incluir")),
                        db: Session = Depends(get_db)):
    c = regras.contrato_visivel(db, ctx, id)
    pasta.registrar_alteracao(db, ctx, c, dados)
    db.commit()
    return _contrato_completo(db, ctx, c)


@router.post("/alteracoes/{id}/estado")
def estado_alteracao(id: int, dados: EstadoIn, ctx: Contexto = Depends(perm("ENG_ALTERACOES", "alterar")),
                     db: Session = Depends(get_db)):
    a = _get(db, AlteracaoProjeto, id, "Alteração")
    regras.contrato_visivel(db, ctx, a.contrato_id)
    pasta.mudar_estado_alteracao(db, ctx, a, dados.estado, dados.versao)
    db.commit()
    return _alteracao_dict(a, _nomes(db, AmbienteEngenharia, [a.ambiente_id]))


@router.get("/desvios")
def listar_desvios(estado: str | None = None, ctx: Contexto = Depends(perm("ENG_DESVIOS", "consultar")),
                   db: Session = Depends(get_db)):
    stmt = select(Desvio).join(ContratoEngenharia, ContratoEngenharia.id == Desvio.contrato_id) \
        .where(ContratoEngenharia.coligada_id == ctx.coligada.id)
    if estado:
        stmt = stmt.where(Desvio.estado == estado)
    lista = list(db.scalars(stmt.order_by(Desvio.id.desc()).limit(500)))
    contratos = {c.id: c.numero_cadastro for c in db.scalars(select(ContratoEngenharia).where(
        ContratoEngenharia.id.in_({d.contrato_id for d in lista})))} if lista else {}
    return [{**_desvio_dict(d), "contrato": contratos.get(d.contrato_id)} for d in lista]


@router.post("/contratos/{id}/desvios", status_code=201)
def criar_desvio(id: int, dados: DesvioIn, ctx: Contexto = Depends(perm("ENG_DESVIOS", "incluir")),
                 db: Session = Depends(get_db)):
    c = regras.contrato_visivel(db, ctx, id)
    d = pasta.salvar_desvio(db, ctx, c, dados)
    db.commit()
    return _desvio_dict(d)


@router.put("/desvios/{id}")
def alterar_desvio(id: int, dados: DesvioIn, ctx: Contexto = Depends(perm("ENG_DESVIOS", "alterar")),
                   db: Session = Depends(get_db)):
    d = _get(db, Desvio, id, "Desvio")
    c = regras.contrato_visivel(db, ctx, d.contrato_id)
    pasta.salvar_desvio(db, ctx, c, dados, d)
    db.commit()
    return _desvio_dict(d)


@router.post("/desvios/{id}/concluir")
def concluir_desvio(id: int, dados: VersaoIn, ctx: Contexto = Depends(perm("ENG_DESVIOS", "alterar")),
                    db: Session = Depends(get_db)):
    d = _get(db, Desvio, id, "Desvio")
    regras.contrato_visivel(db, ctx, d.contrato_id)
    pasta.encerrar_desvio(db, ctx, d, True, dados.versao)
    db.commit()
    return _desvio_dict(d)


@router.post("/desvios/{id}/cancelar")
def cancelar_desvio(id: int, dados: MotivoVersaoIn, ctx: Contexto = Depends(perm("ENG_DESVIOS", "alterar")),
                    db: Session = Depends(get_db)):
    d = _get(db, Desvio, id, "Desvio")
    regras.contrato_visivel(db, ctx, d.contrato_id)
    pasta.encerrar_desvio(db, ctx, d, False, dados.versao or d.versao, dados.motivo)
    db.commit()
    return _desvio_dict(d)


# ---- indicadores ---------------------------------------------------------------------------------------------------

@router.get("/indicadores")
def painel_indicadores(periodo: str | None = "90d", inicio: date | None = None, fim: date | None = None,
                       consultor_id: int | None = None, projetista_id: int | None = None,
                       conferente_id: int | None = None, q: str | None = None,
                       ctx: Contexto = Depends(perm("ENG_INDICADORES", "consultar")), db: Session = Depends(get_db)):
    de, ate = indicadores.periodo(periodo, inicio, fim)
    return indicadores.calcular(db, ctx.coligada.id, de, ate, consultor_id, projetista_id, conferente_id, q)


# ---- cadastros e configuração ----------------------------------------------------------------------------------------

@router.post("/projetistas", status_code=201)
def criar_projetista(dados: ProjetistaIn, ctx: Contexto = Depends(perm("ENG_CADASTROS", "incluir")),
                     db: Session = Depends(get_db)):
    pj = ctr.salvar_projetista(db, ctx, dados.model_dump())
    db.commit()
    return {"id": pj.id, "nome": pj.nome, "email": pj.email, "ativo": pj.ativo}


@router.put("/projetistas/{id}")
def alterar_projetista(id: int, dados: ProjetistaIn, ctx: Contexto = Depends(perm("ENG_CADASTROS", "alterar")),
                       db: Session = Depends(get_db)):
    pj = _get(db, Projetista, id, "Projetista")
    if pj.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Projetista não encontrado")
    ctr.salvar_projetista(db, ctx, dados.model_dump(), pj)
    db.commit()
    return {"id": pj.id, "nome": pj.nome, "email": pj.email, "ativo": pj.ativo}


@router.post("/eletros", status_code=201)
def criar_eletro(dados: EletroCatalogoIn, ctx: Contexto = Depends(perm("ENG_CADASTROS", "alterar")),
                 db: Session = Depends(get_db)):
    if db.scalar(select(TipoEletro.id).where(TipoEletro.coligada_id == ctx.coligada.id, TipoEletro.nome == dados.nome)):
        raise RegraNegocio("Eletrodoméstico já cadastrado")
    t = TipoEletro(coligada_id=ctx.coligada.id, **dados.model_dump())
    db.add(t)
    db.commit()
    return {"id": t.id, "nome": t.nome, "ativo": t.ativo}


@router.put("/eletros/{id}")
def alterar_eletro(id: int, dados: EletroCatalogoIn, ctx: Contexto = Depends(perm("ENG_CADASTROS", "alterar")),
                   db: Session = Depends(get_db)):
    t = _get(db, TipoEletro, id, "Eletrodoméstico")
    t.nome, t.ativo = dados.nome, dados.ativo
    db.commit()
    return {"id": t.id, "nome": t.nome, "ativo": t.ativo}


@router.get("/checklist-itens")
def listar_checklist(ctx: Contexto = Depends(perm("ENG_CADASTROS", "consultar")), db: Session = Depends(get_db)):
    regras.garantir_padroes(db)
    db.commit()
    return [{"id": i.id, "contexto": i.contexto, "descricao": i.descricao, "ordem": i.ordem, "ativo": i.ativo}
            for i in db.scalars(select(ItemChecklist).where(ItemChecklist.coligada_id == ctx.coligada.id)
                                .order_by(ItemChecklist.contexto, ItemChecklist.ordem, ItemChecklist.id))]


@router.post("/checklist-itens", status_code=201)
def criar_item(dados: ItemChecklistIn, ctx: Contexto = Depends(perm("ENG_CADASTROS", "alterar")),
               db: Session = Depends(get_db)):
    i = ItemChecklist(coligada_id=ctx.coligada.id, **dados.model_dump())
    db.add(i)
    db.commit()
    return {"id": i.id}


@router.put("/checklist-itens/{id}")
def alterar_item(id: int, dados: ItemChecklistIn, ctx: Contexto = Depends(perm("ENG_CADASTROS", "alterar")),
                 db: Session = Depends(get_db)):
    i = _get(db, ItemChecklist, id, "Item")
    if i.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Item não encontrado")
    for k, v in dados.model_dump().items():
        setattr(i, k, v)
    db.commit()
    return {"id": i.id}


@router.get("/configuracao")
def obter_configuracao(ctx: Contexto = Depends(perm("ENG_CONFIG", "consultar")), db: Session = Depends(get_db)):
    cfg = regras.configuracao(db, ctx.coligada.id)
    db.commit()
    return _config_dict(cfg)


@router.put("/configuracao")
def salvar_configuracao(dados: ConfiguracaoIn, ctx: Contexto = Depends(perm("ENG_CONFIG", "alterar")),
                        db: Session = Depends(get_db)):
    if any(d not in range(7) for d in dados.dias_regulares):
        raise RegraNegocio("Dias regulares: 0 (segunda) a 6 (domingo)")
    if any(d not in CATEGORIAS_DOCUMENTO for d in dados.documentos_visita):
        raise RegraNegocio("Categoria de documento inválida")
    cfg = regras.configuracao(db, ctx.coligada.id)
    cfg.dias_regulares = ",".join(str(d) for d in sorted(set(dados.dias_regulares)))
    cfg.capacidade_medicao, cfg.capacidade_vistoria = dados.capacidade_medicao, dados.capacidade_vistoria
    cfg.antecedencia_dias_uteis = dados.antecedencia_dias_uteis
    cfg.documentos_visita = ",".join(dados.documentos_visita)
    cfg.emails_habilitados = dados.emails_habilitados
    cfg.atualizado_por_id, cfg.atualizado_em = ctx.usuario.id, regras.agora()
    db.commit()
    return _config_dict(cfg)


@router.get("/auditoria")
def auditoria(contrato_id: int | None = None, ctx: Contexto = Depends(perm("ENG_AUDITORIA", "consultar")),
              db: Session = Depends(get_db)):
    stmt = select(EventoEngenharia).join(ContratoEngenharia, ContratoEngenharia.id == EventoEngenharia.contrato_id) \
        .where(ContratoEngenharia.coligada_id == ctx.coligada.id)
    if contrato_id:
        stmt = stmt.where(EventoEngenharia.contrato_id == contrato_id)
    lista = list(db.scalars(stmt.order_by(EventoEngenharia.id.desc()).limit(1000)))
    nomes = _nomes(db, Usuario, [e.usuario_id for e in lista])
    numeros = {c.id: c.numero_cadastro for c in db.scalars(select(ContratoEngenharia).where(
        ContratoEngenharia.id.in_({e.contrato_id for e in lista})))} if lista else {}
    return [{"data": e.data, "contrato": numeros.get(e.contrato_id), "usuario": nomes.get(e.usuario_id, "Sistema"),
             "perfil": e.perfil, "entidade": e.entidade, "entidade_id": e.entidade_id, "acao": e.acao,
             "detalhe": e.detalhe} for e in lista]
