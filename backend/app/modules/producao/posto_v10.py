"""V10 AUT-028 / V10-PROD-02 — terminal do posto: fila do centro, iniciar, pausar (abre parada), concluir.

As horas vêm do relógio do servidor (não do aparelho). Uma operação só tem uma sessão aberta; concluir é idempotente
pela `chave` (duplo clique devolve o mesmo apontamento) e grava o apontamento comum de produção
(`execucao.registrar_apontamento`), com a pausa descontada como `parada_minutos`.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.core.models import Filial
from app.modules.producao import execucao
from app.modules.producao.models import OP_EXECUCAO, OrdemOperacao, OrdemProducao, Parada, SessaoPosto
from app.modules.producao.schemas import ApontamentoIn, ParadaIn

ABERTAS = ("EM_ANDAMENTO", "PAUSADA")


def fila(db: Session, filial_id: int, centro_id: int | None = None) -> list[dict]:
    st = (select(OrdemProducao, OrdemOperacao).join(OrdemOperacao, OrdemOperacao.ordem_id == OrdemProducao.id)
          .where(OrdemProducao.filial_id == filial_id, OrdemProducao.status.in_(OP_EXECUCAO),
                 OrdemOperacao.status != "CONCLUIDA"))
    if centro_id:
        st = st.where(OrdemOperacao.centro_trabalho_id == centro_id)
    saida = []
    for op, o in db.execute(st.order_by(OrdemProducao.data_fim_prevista, OrdemProducao.id, OrdemOperacao.sequencia)):
        sessao = db.scalar(select(SessaoPosto).where(SessaoPosto.operacao_id == o.id, SessaoPosto.status.in_(ABERTAS)))
        saida.append({"ordem_id": op.id, "ordem_numero": op.numero, "qr": f"OP-{op.numero}", "produto_id": op.produto_id,
                      "operacao_id": o.id, "sequencia": o.sequencia, "descricao": o.descricao,
                      "centro_trabalho_id": o.centro_trabalho_id, "prioridade": op.prioridade,
                      "prevista": op.quantidade, "sessao_id": sessao.id if sessao else None,
                      "sessao_status": sessao.status if sessao else None})
    return saida


def por_qr(db: Session, filial_id: int, codigo: str) -> OrdemProducao:
    numero = codigo.strip().upper().removeprefix("OP-")
    op = db.scalar(select(OrdemProducao).where(OrdemProducao.filial_id == filial_id,
                                               OrdemProducao.numero == int(numero))) if numero.isdigit() else None
    if op is None:
        raise RegraNegocio("QR não corresponde a nenhuma OP desta filial")
    return op


def _sessao(db: Session, id_: int, filial_id: int) -> SessaoPosto:
    s = db.get(SessaoPosto, id_)
    if s is None or s.filial_id != filial_id:
        raise RegraNegocio("Sessão do posto não encontrada")
    return s


def iniciar(db: Session, filial: Filial, operacao_id: int, operador: str, usuario_id: int) -> SessaoPosto:
    o = db.get(OrdemOperacao, operacao_id)
    op = db.get(OrdemProducao, o.ordem_id) if o else None
    if o is None or op is None or op.filial_id != filial.id:
        raise RegraNegocio("Operação não encontrada nesta filial")
    if op.status not in OP_EXECUCAO:
        raise RegraNegocio(f"Ordem {op.status.lower()} não aceita início no posto")
    if o.status == "CONCLUIDA":
        raise RegraNegocio(f"Operação {o.sequencia} já concluída")
    if db.scalar(select(SessaoPosto.id).where(SessaoPosto.operacao_id == o.id, SessaoPosto.status.in_(ABERTAS))):
        raise RegraNegocio(f"Operação {o.sequencia} da OP {op.numero} já está em andamento no posto")
    from app.modules.producao import manutencao_v10
    manutencao_v10.exigir_centro_liberado(db, o.centro_trabalho_id)
    # claude-2 — V10 pacote D2: checar antes de iniciar a execução no posto.
    from app.modules.folha.v10_sst import exigir_usuario
    exigir_usuario(db, filial.coligada_id, usuario_id,
                   [f"CENTRO:{o.centro_trabalho_id}", "PAPEL:OPERADOR_PRODUCAO"], datetime.now().date(),
                   filial_id=filial.id)
    s = SessaoPosto(filial_id=filial.id, ordem_id=op.id, operacao_id=o.id, centro_trabalho_id=o.centro_trabalho_id,
                    operador=operador, usuario_id=usuario_id, inicio=datetime.now(), status="EM_ANDAMENTO")
    db.add(s)
    db.flush()
    return s


def pausar(db: Session, filial: Filial, id_: int, motivo: str, usuario_id: int) -> SessaoPosto:
    s = _sessao(db, id_, filial.id)
    if s.status != "EM_ANDAMENTO":
        raise RegraNegocio(f"Sessão {s.status.lower()} não pode ser pausada")
    p = execucao.salvar_parada(db, filial, ParadaIn(
        centro_trabalho_id=s.centro_trabalho_id, ordem_id=s.ordem_id, inicio=datetime.now(), motivo_parada=motivo,
        categoria_perda="DISPONIBILIDADE"), usuario_id)
    s.parada_id, s.status = p.id, "PAUSADA"
    db.flush()
    return s


def _fechar_pausa(db: Session, s: SessaoPosto, usuario_id: int) -> None:
    if s.parada_id is None:
        return
    p = db.get(Parada, s.parada_id)
    if p.status == "ABERTA":
        execucao.encerrar_parada(db, p, max(datetime.now(), p.inicio + timedelta(minutes=1)), usuario_id)
    s.minutos_pausa += p.duracao_minutos
    s.parada_id = None


def retomar(db: Session, filial: Filial, id_: int, usuario_id: int) -> SessaoPosto:
    s = _sessao(db, id_, filial.id)
    if s.status != "PAUSADA":
        raise RegraNegocio("Só sessão pausada pode ser retomada")
    from app.modules.folha.v10_sst import exigir_usuario
    exigir_usuario(db, filial.coligada_id, s.usuario_id,
                   [f"CENTRO:{s.centro_trabalho_id}", "PAPEL:OPERADOR_PRODUCAO"], datetime.now().date(),
                   filial_id=filial.id)
    _fechar_pausa(db, s, usuario_id)
    s.status = "EM_ANDAMENTO"
    db.flush()
    return s


def concluir(db: Session, filial: Filial, id_: int, dados, usuario_id: int) -> SessaoPosto:
    s = _sessao(db, id_, filial.id)
    if s.status == "CONCLUIDA":
        if dados.chave and s.chave_conclusao == dados.chave:
            return s  # duplo clique: devolve o mesmo resultado
        raise RegraNegocio("Sessão já concluída")
    if s.status == "CANCELADA":
        raise RegraNegocio("Sessão cancelada")
    if dados.chave and db.scalar(select(SessaoPosto.id).where(SessaoPosto.chave_conclusao == dados.chave)):
        raise RegraNegocio("Chave de conclusão já utilizada em outra sessão")
    if s.status == "PAUSADA":
        _fechar_pausa(db, s, usuario_id)
    fim = max(datetime.now(), s.inicio + timedelta(minutes=1))
    # A identidade é de quem iniciou a sessão, mesmo se um supervisor concluir.
    from app.modules.folha.v10_sst import exigir_usuario
    funcionario_id = exigir_usuario(db, filial.coligada_id, s.usuario_id,
                   [f"CENTRO:{s.centro_trabalho_id}", "PAPEL:OPERADOR_PRODUCAO"], s.inicio.date(),
                   filial_id=filial.id)
    ap = execucao.registrar_apontamento(db, filial, ApontamentoIn(
        ordem_id=s.ordem_id, operacao_id=s.operacao_id, operador=s.operador, funcionario_id=funcionario_id,
        data_inicio=s.inicio, data_fim=fim,
        quantidade_boa=Decimal(dados.quantidade_boa), quantidade_refugo=Decimal(dados.quantidade_refugo),
        parada_minutos=s.minutos_pausa, justificativa_perda=dados.justificativa_perda,
        finaliza_operacao=dados.finaliza_operacao, observacao="Apontado no posto"), usuario_id)
    s.fim, s.status, s.apontamento_id, s.chave_conclusao = fim, "CONCLUIDA", ap.id, dados.chave
    db.flush()
    return s


def cancelar(db: Session, filial: Filial, id_: int, usuario_id: int) -> SessaoPosto:
    s = _sessao(db, id_, filial.id)
    if s.status not in ABERTAS:
        raise RegraNegocio("Só sessão aberta pode ser cancelada")
    _fechar_pausa(db, s, usuario_id)
    s.status, s.fim = "CANCELADA", datetime.now()
    db.flush()
    return s
