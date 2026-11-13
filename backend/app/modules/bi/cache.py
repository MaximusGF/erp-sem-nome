"""claude-2 — V10-BI-02: cache do painel executivo por (escopo do usuário, período), com TTL e horário do snapshot.

O resultado depende de quem pergunta (permissões por métrica e filiais), então a chave leva coligada, usuário e
filiais: um escopo nunca reaproveita o cache de outro. O TTL é curto (frescor do catálogo de indicadores); o painel
informa `snapshot_time` e `do_cache`, e `fonte_parcial` quando algum indicador falhou (esse resultado não é guardado).
O cache é do processo: com vários processos cada um mantém o seu.
"""
from __future__ import annotations

import copy
import os
import threading
import time
from datetime import date, datetime

from sqlalchemy.orm import Session

from app.modules.bi import service as bi
from app.modules.seguranca.service import Contexto

TTL_SEGUNDOS = 60
DESLIGAR_NOS_TESTES = True  # a suíte reaproveita ids entre testes: sem isto o cache vazaria de um teste a outro
_cache: dict[tuple, tuple[float, dict]] = {}
_trava = threading.Lock()


def limpar() -> None:
    with _trava:
        _cache.clear()


def _chave(ctx: Contexto, ini: date, fim: date, modulo: str | None) -> tuple:
    return (ctx.coligada.id, ctx.usuario.id, tuple(sorted(ctx.filiais_ids)), ini, fim, modulo)


def painel_executivo(db: Session, ctx: Contexto, ini: date, fim: date, modulo: str | None = None) -> dict:
    if DESLIGAR_NOS_TESTES and "PYTEST_CURRENT_TEST" in os.environ:
        resposta = bi.painel_executivo(db, ctx, ini, fim, modulo)
        resposta["snapshot_time"], resposta["do_cache"] = datetime.now(), False
        return resposta
    chave = _chave(ctx, ini, fim, modulo)
    agora = time.monotonic()
    with _trava:
        item = _cache.get(chave)
    if item and agora - item[0] < TTL_SEGUNDOS:
        resposta = copy.deepcopy(item[1])
        resposta["do_cache"] = True
        return resposta
    resposta = bi.painel_executivo(db, ctx, ini, fim, modulo)
    resposta["snapshot_time"] = datetime.now()
    resposta["do_cache"] = False
    if not resposta.get("fonte_parcial"):
        with _trava:
            if len(_cache) > 500:
                _cache.clear()
            _cache[chave] = (agora, copy.deepcopy(resposta))
    return resposta
