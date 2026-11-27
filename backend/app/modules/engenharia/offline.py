"""Sincronização do que o conferente mediu sem sinal (V10 AUT-033 / OPS-11-01).

O aparelho guarda a medição numa fila local e, ao voltar a rede, manda um envio com:
- ``chave_envio``: identifica o envio inteiro; reenviar o mesmo envio devolve o resultado já aplicado (não duplica);
- ``versao_base``: a versão da execução que o aparelho leu; se o servidor andou, 409 e a tela pede revisão;
- medidas com ``chave`` própria (gerada no aparelho) por parede/vão: a mesma chave atualiza, não cria outra linha.
Fotos ligadas à medida seguem pelo envio de arquivos com ``medida_chave``. Nada aqui chama serviço externo.
"""
from decimal import Decimal

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.engenharia import regras, visitas
from app.modules.engenharia.models import EnvioOffline, MedidaAmbiente


class MedidaOfflineIn(BaseModel):
    chave: str = Field(min_length=8, max_length=40)
    titulo: str = Field(min_length=1, max_length=80)
    valor_mm: Decimal = Field(ge=0, le=100000)
    parede: str | None = Field(default=None, max_length=40)
    item_id: int | None = None


class SincronizacaoIn(BaseModel):
    chave_envio: str = Field(min_length=8, max_length=60)
    versao_base: int
    medidas: list[MedidaOfflineIn] = []
    observacao: str | None = None
    pendencias: str | None = None


def sincronizar(db: Session, ctx, s, ambiente_id: int, dados: SincronizacaoIn) -> dict:
    visitas._pode_executar(ctx, s)
    previo = db.scalar(select(EnvioOffline).where(EnvioOffline.solicitacao_id == s.id,
                                                  EnvioOffline.chave_envio == dados.chave_envio))
    if previo is not None:
        return {"duplicado": True, "medidas_aplicadas": previo.medidas_aplicadas}
    if s.estado != visitas.EM_EXECUCAO:
        raise RegraNegocio("Inicie a visita antes de sincronizar")
    e = visitas.execucao(db, s, ambiente_id)
    if e.finalizado_em:
        raise RegraNegocio("Registro finalizado não é reeditado; use as alterações de projeto")
    if dados.versao_base != e.versao:
        raise HTTPException(409, f"A execução mudou no servidor (versão {e.versao}; o aparelho tinha a "
                                 f"{dados.versao_base}). Revise as medidas e envie de novo.")
    chaves = [m.chave for m in dados.medidas]
    if len(set(chaves)) != len(chaves):
        raise RegraNegocio("Chave de medida repetida no envio")
    por_chave = {m.chave: m for m in e.medidas if m.chave}
    por_item: dict[int | None, int] = {}
    for m in e.medidas:
        por_item[m.item_id] = por_item.get(m.item_id, 0) + 1
    for m in dados.medidas:
        if not m.titulo.strip():
            raise RegraNegocio("Toda medida precisa de título")
        atual = por_chave.get(m.chave)
        if atual is not None:
            atual.titulo, atual.valor_mm, atual.parede, atual.item_id = m.titulo.strip()[:80], m.valor_mm, m.parede, m.item_id
            continue
        por_item[m.item_id] = por_item.get(m.item_id, 0) + 1
        if por_item[m.item_id] > visitas.MAX_MEDIDAS_POR_ITEM:
            raise RegraNegocio(f"Até {visitas.MAX_MEDIDAS_POR_ITEM} linhas de medida por item")
        e.medidas.append(MedidaAmbiente(item_id=m.item_id, ordem=len(e.medidas) + 1, titulo=m.titulo.strip()[:80],
                                        valor_mm=m.valor_mm, chave=m.chave, parede=m.parede))
    if dados.observacao is not None:
        e.observacao = dados.observacao
    if dados.pendencias is not None:
        e.pendencias = dados.pendencias
    e.conferente_id, e.atualizado_em = ctx.usuario.id, regras.agora()
    db.add(EnvioOffline(solicitacao_id=s.id, ambiente_id=ambiente_id, chave_envio=dados.chave_envio,
                        usuario_id=ctx.usuario.id, recebido_em=regras.agora(), medidas_aplicadas=len(dados.medidas)))
    db.flush()
    return {"duplicado": False, "medidas_aplicadas": len(dados.medidas)}
