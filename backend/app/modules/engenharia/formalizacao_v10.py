"""V10 AUT-031 / V10-PROJ-01 — a engenharia nasce do dossiê/formalização liberada, sem redigitar.

Copia cliente, consultor, endereço, arquiteto e os ambientes comerciais (`cml_ambientes`) para o contrato de
engenharia. A fonte comercial fica intacta; o vínculo é guardado em `formalizacao_id`/`dossie_id` e em
`ambiente_comercial_id`. Um dossiê tem um único contrato de engenharia: repetir não duplica (a reação ignora; a
ação manual recusa).
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.cadastros.models import Parceiro
from app.modules.engenharia import regras
from app.modules.engenharia.models import AmbienteEngenharia, ContratoEngenharia
from app.modules.formalizacao.models import DossieProjeto, Formalizacao


def contrato_do_dossie(db: Session, dossie_id: int, coligada_id: int) -> ContratoEngenharia | None:
    return db.scalar(select(ContratoEngenharia).where(
        ContratoEngenharia.dossie_id == dossie_id, ContratoEngenharia.coligada_id == coligada_id).limit(1))


def criar_do_dossie(db: Session, dossie: DossieProjeto, formalizacao: Formalizacao, usuario_id: int | None = None,
                    ctx=None) -> ContratoEngenharia:
    """Cria o contrato e os ambientes. Recusa quando o dossiê já tem contrato na empresa."""
    if contrato_do_dossie(db, dossie.id, formalizacao.coligada_id) is not None:
        raise RegraNegocio("Este dossiê já tem contrato na engenharia")
    consultor = usuario_id or formalizacao.vendedor_id or dossie.responsavel_comercial_id
    arquiteto = db.get(Parceiro, dossie.arquiteto_id) if dossie.arquiteto_id else None
    local = ", ".join(x for x in (dossie.endereco_obra, dossie.cidade) if x) or None
    c = ContratoEngenharia(
        coligada_id=formalizacao.coligada_id, cliente_id=dossie.cliente_id, consultor_id=formalizacao.vendedor_id or consultor,
        criado_por_id=consultor, numero_cadastro=regras.proximo_numero(
            db, ContratoEngenharia, "ENG", "numero_cadastro", formalizacao.coligada_id),
        quantidade_ambientes=len(dossie.ambientes), em_obra=bool(dossie.endereco_obra),
        especificador=(arquiteto.nome[:120] if arquiteto else None), endereco_montagem=(local[:250] if local else None),
        contato_obra=(formalizacao.contato_obra or None), dossie_id=dossie.id, formalizacao_id=formalizacao.id,
        observacao=f"Criado do dossiê {dossie.codigo} ({dossie.nome_projeto}) pela formalização {formalizacao.numero}")
    for amb in dossie.ambientes:
        c.ambientes.append(AmbienteEngenharia(ordem=amb.ordem, nome=amb.nome, observacao=amb.observacao,
                                              ambiente_comercial_id=amb.id))
    db.add(c)
    db.flush()
    regras.evento(db, c.id, ctx, "CONTRATO", c.id, "CRIADO",
                  f"Cadastro {c.numero_cadastro} a partir do dossiê {dossie.codigo}: {len(c.ambientes)} ambiente(s)")
    return c
