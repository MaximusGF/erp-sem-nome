"""Análise de impacto da nova revisão técnica depois da liberação (V10 AUT-034).

Cruza o ambiente revisado com o que já andou na fábrica e em Compras:
- formalização: a ligada ao contrato (coluna ``formalizacao_id``, quando existir) ou, na falta dela, as formalizações
  ainda vivas do mesmo cliente;
- produtos vendidos naquele ambiente (itens da formalização) → OPs abertas desses produtos, OCs não encerradas cujas
  requisições têm esses produtos e reservas de componentes das OPs;
- OP que cita o número do contrato na observação também entra.
Só leitura nos outros módulos; a única escrita é abrir pendência PRODUCAO/COMPRAS na formalização (fila do setor).
Não altera a revisão anterior.
"""
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.modules.engenharia import regras
from app.modules.engenharia.models import AmbienteEngenharia, ContratoEngenharia

OC_ENCERRADAS = ("CANCELADA", "RECEBIDA", "ENCERRADA", "CONCLUIDA")


def _formalizacoes(db: Session, c: ContratoEngenharia):
    from app.modules.formalizacao.models import ENCERRADAS, Formalizacao
    fid = getattr(c, "formalizacao_id", None)
    stmt = select(Formalizacao).where(Formalizacao.estado.notin_(ENCERRADAS))
    if fid:
        return list(db.scalars(stmt.where(Formalizacao.id == fid)))
    return list(db.scalars(stmt.where(Formalizacao.cliente_id == c.cliente_id,
                                      Formalizacao.coligada_id == c.coligada_id)))


def analisar(db: Session, c: ContratoEngenharia, a: AmbienteEngenharia) -> dict:
    from app.modules.compras.models import OrdemCompra, RequisicaoItem
    from app.modules.formalizacao.models import FormalizacaoItem
    from app.modules.producao.models import OP_ABERTAS, OrdemProducao
    formalizacoes = _formalizacoes(db, c)
    produtos: set[int] = set()
    if formalizacoes:
        itens = db.scalars(select(FormalizacaoItem).where(
            FormalizacaoItem.formalizacao_id.in_([f.id for f in formalizacoes]), FormalizacaoItem.produto_id.is_not(None)))
        produtos = {i.produto_id for i in itens}
    chaves = [x for x in (c.numero_contrato, c.numero_cadastro) if x]
    cond = [OrdemProducao.produto_id.in_(produtos)] if produtos else []
    cond += [OrdemProducao.observacao.like(f"%{k}%") for k in chaves]
    ops = list(db.scalars(select(OrdemProducao).where(OrdemProducao.status.in_(OP_ABERTAS), or_(*cond)))) if cond else []
    ocs = []
    if produtos:
        ocs = list(db.scalars(select(OrdemCompra).where(
            OrdemCompra.status.notin_(OC_ENCERRADAS),
            OrdemCompra.requisicao_id.in_(select(RequisicaoItem.requisicao_id).where(
                RequisicaoItem.produto_id.in_(produtos))))))
    return {
        "ambiente": a.nome, "formalizacoes": [f.id for f in formalizacoes],
        "ordens_producao": [{"id": o.id, "numero": o.numero, "status": o.status} for o in ops],
        "ordens_compra": [{"id": o.id, "numero": o.numero, "status": o.status} for o in ocs],
        "reservas": [{"op_id": o.id, "reserva_id": o.reserva_id} for o in ops if o.reserva_id],
    }


def propagar(db: Session, ctx, c: ContratoEngenharia, a: AmbienteEngenharia, numero_revisao: int, motivo: str) -> dict:
    """Abre as pendências e avisa; chamada ao abrir a nova revisão depois de liberada/aceita."""
    from app.modules.formalizacao import service as fz
    from app.modules.formalizacao.models import Formalizacao
    imp = analisar(db, c, a)
    base = f"{c.numero_contrato or c.numero_cadastro} / {a.nome}: nova revisão R{numero_revisao} ({motivo[:80]})"
    pendencias = []
    if imp["formalizacoes"]:
        f = db.get(Formalizacao, imp["formalizacoes"][0])
        if imp["ordens_producao"]:
            nums = ", ".join(f"OP {o['numero']}" for o in imp["ordens_producao"])
            pendencias.append(fz.abrir_pendencia(
                db, f, "PRODUCAO", "REVISAO_TECNICA", f"{base}. Afeta {nums}"[:255],
                "Conferir a revisão nova antes de seguir com a fabricação", "ALTA").id)
        if imp["ordens_compra"]:
            nums = ", ".join(f"OC {o['numero']}" for o in imp["ordens_compra"])
            pendencias.append(fz.abrir_pendencia(
                db, f, "COMPRAS", "REVISAO_TECNICA", f"{base}. Afeta {nums}"[:255],
                "Rever itens e quantidades da compra com a revisão nova", "ALTA").id)
    imp["pendencias"] = pendencias
    if imp["ordens_producao"] or imp["ordens_compra"]:
        regras.avisar(db, [c.consultor_id], "Revisão técnica nova com produção ou compra em andamento", base,
                      link=f"/engenharia/contratos/{c.id}")
    regras.evento(db, c.id, ctx, "REVISAO", a.id, "IMPACTO_REVISAO",
                  f"R{numero_revisao}: {len(imp['ordens_producao'])} OP, {len(imp['ordens_compra'])} OC, "
                  f"{len(pendencias)} pendência(s) aberta(s)")
    return imp
