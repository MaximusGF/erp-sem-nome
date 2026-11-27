"""Cadastro do grupo × cadastro da empresa (decisão do usuário em 27/11/2026, pentest PT09/PT10/CL03).

Regra: cada empresa vê e mexe só nos próprios dados.
- `coligada_id` preenchido: o cadastro é daquela empresa — só ela vê, usa e altera.
- `coligada_id` vazio: cadastro do GRUPO (o que já existia antes da decisão). Todas as empresas veem e usam;
  só o administrador geral altera, exclui ou distribui.
- Cadastro novo criado por usuário comum pertence à empresa em que ele está. O administrador cria na empresa atual
  ou escolhe explicitamente a empresa (ou o grupo, com `coligada_id: null`).
- Distribuir (mover para uma empresa ou devolver ao grupo) é só do administrador (`/api/grupo/distribuicao`).
"""
from fastapi import HTTPException
from sqlalchemy import or_

MENSAGEM_GRUPO = "Cadastro do grupo: só o administrador altera, exclui ou distribui entre as empresas"


def clausula_visivel(model, ctx):
    """Filtro de lista: os do grupo + os da empresa atual."""
    return or_(model.coligada_id.is_(None), model.coligada_id == ctx.coligada.id)


def visivel(obj, ctx) -> bool:
    return obj is not None and getattr(obj, "coligada_id", None) in (None, ctx.coligada.id)


def exigir_visivel(obj, ctx, nome: str = "Registro"):
    if not visivel(obj, ctx):
        raise HTTPException(404, f"{nome} não encontrado")
    return obj


def exigir_alteravel(obj, ctx, nome: str = "Registro"):
    """Alterar/excluir: o da própria empresa, ou — só o administrador — o do grupo."""
    exigir_visivel(obj, ctx, nome)
    if obj.coligada_id is None and not ctx.usuario.admin:
        raise HTTPException(403, MENSAGEM_GRUPO)
    return obj


def coligada_do_novo(ctx, dados=None) -> int | None:
    """Empresa do cadastro novo. Só o administrador escolhe (campo `coligada_id` enviado explicitamente; null = grupo)."""
    if ctx.usuario.admin and dados is not None and "coligada_id" in getattr(dados, "model_fields_set", set()):
        escolhida = getattr(dados, "coligada_id", None)
        if escolhida is not None:
            _exigir_coligada(ctx, escolhida)
        return escolhida
    return ctx.coligada.id


def _exigir_coligada(ctx, coligada_id: int) -> None:
    from app.modules.core.models import Coligada
    if ctx.db is not None and ctx.db.get(Coligada, coligada_id) is None:
        raise HTTPException(422, "Empresa não encontrada")
