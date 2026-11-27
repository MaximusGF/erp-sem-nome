"""PDI na caixa única: o gestor decide o que está proposto; o colaborador pactua o que foi proposto para ele."""
from sqlalchemy import select

from app.modules.desenvolvimento.models import PlanoDesenvolvimento
from app.modules.folha.models import IdentidadeFuncionario
from app.modules.workflow.caixa import item


def pendencias_da_caixa(db, ctx) -> list[dict]:
    meu_func = db.scalar(select(IdentidadeFuncionario.funcionario_id).where(
        IdentidadeFuncionario.usuario_id == ctx.usuario.id, IdentidadeFuncionario.status == "VINCULADA"))
    saida = []
    for p in db.scalars(select(PlanoDesenvolvimento).where(PlanoDesenvolvimento.coligada_id == ctx.coligada.id,
                                                          PlanoDesenvolvimento.status == "PROPOSTO")):
        if p.gestor_id == ctx.usuario.id or p.funcionario_id == meu_func:
            papel = "gestor" if p.gestor_id == ctx.usuario.id else "colaborador"
            saida.append(item("PDI", f"pdi:{p.id}", f"PDI {p.numero} a pactuar ({papel})", "/rh/meu-desenvolvimento",
                              None, str(p.revisao)))
    return saida
