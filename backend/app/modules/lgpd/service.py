"""Transições verificáveis de privacidade; não executa expurgo nem comunicações externas."""
from datetime import datetime, timezone
from hashlib import sha256
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from .models import Consentimento, EventoPrivacidade, Incidente, SolicitacaoTitular, Tratamento

MODELOS = {"tratamentos": Tratamento, "consentimentos": Consentimento,
           "solicitacoes": SolicitacaoTitular, "incidentes": Incidente}


def agora():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def obter(db: Session, entidade: str, id: int, coligada_id: int):
    obj = db.get(MODELOS[entidade], id)
    if obj is None or obj.coligada_id != coligada_id:
        raise HTTPException(404, "Registro de privacidade não encontrado")
    return obj


def conferir_versao(obj, versao: int):
    if obj.versao != versao:
        raise HTTPException(409, "O registro foi alterado. Atualize antes de decidir.")


def evento(db: Session, entidade: str, obj, usuario_id: int, acao: str,
           anterior: str | None, motivo: str, evidencia: str | None = None):
    db.flush()
    db.add(EventoPrivacidade(coligada_id=obj.coligada_id, entidade=entidade, entidade_id=obj.id,
                            acao=acao, estado_anterior=anterior, estado_posterior=obj.estado,
                            versao=obj.versao, usuario_id=usuario_id, ocorrido_em=agora(),
                            motivo=motivo, evidencia=evidencia or None))


def saida(db: Session, entidade: str, obj, detalhe: bool = True):
    dados = {c.name: getattr(obj, c.name) for c in obj.__table__.columns if c.name != "chave_vigente"}
    if entidade != "tratamentos":
        t = obter(db, "tratamentos", obj.tratamento_id, obj.coligada_id)
        dados["processo_tratamento"] = t.processo_tratamento
        dados["area_responsavel"] = t.area_responsavel
    if detalhe:
        evs = db.scalars(select(EventoPrivacidade).where(
            EventoPrivacidade.coligada_id == obj.coligada_id,
            EventoPrivacidade.entidade == entidade, EventoPrivacidade.entidade_id == obj.id
        ).order_by(EventoPrivacidade.id))
        dados["historico"] = [{c.name: getattr(e, c.name) for c in e.__table__.columns} for e in evs]
    return dados


def criar(db: Session, entidade: str, dados, coligada_id: int, usuario_id: int):
    valores = dados.model_dump()
    if entidade != "tratamentos":
        obter(db, "tratamentos", valores["tratamento_id"], coligada_id)
    if entidade == "solicitacoes":
        valores["protocolo"] = f"PRV-{uuid4().hex.upper()}"
    obj = MODELOS[entidade](coligada_id=coligada_id, **valores)
    db.add(obj)
    evento(db, entidade, obj, usuario_id, "CRIAR", None, "Registro criado")
    return obj


def editar(db: Session, entidade: str, obj, dados, usuario_id: int):
    conferir_versao(obj, dados.versao)
    permitidos = {"tratamentos": ("RASCUNHO", "INATIVO"), "consentimentos": ("PENDENTE",),
                  "solicitacoes": ("RECEBIDA",), "incidentes": ("ABERTO",)}
    if obj.estado not in permitidos[entidade]:
        raise RegraNegocio("Registro nesta etapa não aceita edição; preserve a decisão e seu histórico")
    valores = dados.model_dump(exclude={"versao"})
    if entidade != "tratamentos":
        obter(db, "tratamentos", valores["tratamento_id"], obj.coligada_id)
    for campo, valor in valores.items():
        setattr(obj, campo, valor)
    evento(db, entidade, obj, usuario_id, "ALTERAR", obj.estado, "Cadastro alterado antes da decisão")
    return obj


def transicao_tratamento(db, obj, acao, dados, usuario_id):
    conferir_versao(obj, dados.versao)
    anterior = obj.estado
    if acao == "ativar":
        if obj.estado not in ("RASCUNHO", "INATIVO"):
            raise RegraNegocio("Somente tratamento em rascunho ou inativo pode ser ativado")
        if obj.classificacao_risco == "NAO_AVALIADO" or not obj.data_revisao or not obj.campos_pessoais:
            raise RegraNegocio("Ativação exige risco avaliado, data de revisão e inventário dos campos")
        obj.estado = "ATIVO"
    else:
        if obj.estado != "ATIVO":
            raise RegraNegocio("Somente tratamento ativo pode ser inativado")
        vigente = db.scalar(select(Consentimento.id).where(
            Consentimento.tratamento_id == obj.id, Consentimento.estado == "CONCEDIDO").limit(1))
        if vigente:
            raise RegraNegocio("Existem consentimentos vigentes; avalie e revogue antes de inativar")
        obj.estado = "INATIVO"
    evento(db, "tratamentos", obj, usuario_id, acao.upper(), anterior, dados.motivo, dados.evidencia)
    return obj


def transicao_consentimento(db, obj, acao, dados, usuario_id):
    conferir_versao(obj, dados.versao)
    anterior = obj.estado
    if acao == "conceder":
        if obj.estado != "PENDENTE":
            raise RegraNegocio("Concessão exige registro pendente; uma nova concessão requer novo registro")
        if not dados.evidencia:
            raise RegraNegocio("Informe a referência da evidência de captura do consentimento")
        t = obter(db, "tratamentos", obj.tratamento_id, obj.coligada_id)
        if t.estado != "ATIVO":
            raise RegraNegocio("Tratamento precisa estar ativo para registrar concessão")
        chave = f"{obj.coligada_id}:{obj.tratamento_id}:{obj.titular_identificado}:{obj.finalidade}"
        obj.chave_vigente = sha256(chave.encode()).hexdigest()
        if db.scalar(select(Consentimento.id).where(Consentimento.chave_vigente == obj.chave_vigente)):
            raise RegraNegocio("Já existe consentimento vigente para este titular e finalidade")
        obj.estado, obj.data_consentimento, obj.evidencia = "CONCEDIDO", agora(), dados.evidencia
    else:
        if obj.estado != "CONCEDIDO":
            raise RegraNegocio("Somente consentimento concedido pode ser revogado")
        obj.estado, obj.data_revogacao, obj.chave_vigente = "REVOGADO", agora(), None
    evento(db, "consentimentos", obj, usuario_id, acao.upper(), anterior, dados.motivo, dados.evidencia)
    return obj


def triar(db, obj, dados, usuario_id):
    conferir_versao(obj, dados.versao)
    if obj.estado != "RECEBIDA":
        raise RegraNegocio("A solicitação precisa estar recebida para triagem")
    if not dados.evidencia:
        raise RegraNegocio("Triagem exige referência da evidência de verificação de identidade")
    obj.estado, obj.identidade_validada = "EM_ANALISE", True
    obj.evidencia_identidade, obj.responsavel_id = dados.evidencia, usuario_id
    evento(db, "solicitacoes", obj, usuario_id, "TRIAR", "RECEBIDA", dados.motivo, dados.evidencia)
    return obj


def adicionar_providencia(db, obj, dados, usuario_id):
    conferir_versao(obj, dados.versao)
    if obj.estado != "EM_ANALISE":
        raise RegraNegocio("Providências exigem solicitação em análise")
    obj.providencias = [*obj.providencias, {"id": uuid4().hex, "sistema": dados.sistema,
        "acao": dados.acao, "responsavel_id": usuario_id, "concluida": False, "evidencia": None}]
    evento(db, "solicitacoes", obj, usuario_id, "PROVIDENCIA", obj.estado, dados.acao)
    return obj


def concluir_providencia(db, obj, providencia_id, dados, usuario_id):
    conferir_versao(obj, dados.versao)
    if obj.estado != "EM_ANALISE" or not dados.evidencia:
        raise RegraNegocio("Conclusão exige solicitação em análise e evidência da providência")
    itens = [dict(p) for p in obj.providencias]
    p = next((p for p in itens if p["id"] == providencia_id), None)
    if not p:
        raise HTTPException(404, "Providência não encontrada")
    if p["concluida"]:
        raise RegraNegocio("Providência já concluída")
    p.update(concluida=True, evidencia=dados.evidencia, concluida_por=usuario_id,
             concluida_em=agora().isoformat(), resultado=dados.motivo)
    obj.providencias = itens
    evento(db, "solicitacoes", obj, usuario_id, "CONCLUIR_PROVIDENCIA", obj.estado,
           dados.motivo, dados.evidencia)
    return obj


def atender(db, obj, dados, usuario_id):
    conferir_versao(obj, dados.versao)
    if obj.estado != "EM_ANALISE" or not obj.identidade_validada:
        raise RegraNegocio("Atendimento exige triagem e identidade validada")
    if not dados.evidencia:
        raise RegraNegocio("Informe evidência da resposta ao titular")
    if any(not p["concluida"] for p in obj.providencias):
        raise RegraNegocio("Conclua as providências pendentes antes da resposta final")
    obj.estado, obj.resultado = dados.decisao, dados.motivo
    obj.evidencia_resposta, obj.encerrada_em = dados.evidencia, agora()
    evento(db, "solicitacoes", obj, usuario_id, "ATENDER", "EM_ANALISE", dados.motivo, dados.evidencia)
    return obj


def transicao_incidente(db, obj, acao, dados, usuario_id):
    conferir_versao(obj, dados.versao)
    anterior = obj.estado
    if not dados.evidencia:
        raise RegraNegocio("A decisão exige referência de evidência")
    if acao == "conter":
        if obj.estado != "ABERTO":
            raise RegraNegocio("Contenção exige incidente aberto")
        if obj.risco_relevante == "A avaliar":
            raise RegraNegocio("Registre a avaliação do risco antes de concluir a contenção")
        obj.estado, obj.medidas_contencao = "CONTIDO", dados.motivo
    else:
        if obj.estado != "CONTIDO":
            raise RegraNegocio("Encerramento exige contenção registrada")
        if obj.risco_relevante == "A avaliar":
            raise RegraNegocio("Avalie o risco relevante antes do encerramento")
        obj.estado, obj.avaliacao_comunicacao = "ENCERRADO", dados.motivo
    obj.evidencia = dados.evidencia
    evento(db, "incidentes", obj, usuario_id, acao.upper(), anterior, dados.motivo, dados.evidencia)
    return obj
