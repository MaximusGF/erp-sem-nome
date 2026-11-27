"""V10 — Gestão (expansão): impactos da ECO calculados do próprio ERP (V10-PROD-04), rascunho da nova ficha técnica na
publicação da ECO (V10-PROD-04) e benefício de iniciativa medido pelo indicador do BI (V10-PROJ-06).

Só lê dados de outros módulos; a ficha nova nasce RASCUNHO (quem ativa é a Produção) e a medição do BI só preenche o
"realizado" — a decisão de medir continua humana.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.expansao.motor import ItemExpansao, RegistroExpansao


# ---- ECO: impactos automáticos ------------------------------------------------------------------------------

def calcular_impactos(db: Session, coligada_id: int, produto_id: int) -> dict:
    """Pedidos de venda abertos, OPs abertas e saldo de estoque do produto: o que a mudança de engenharia toca."""
    from app.modules.estoque.models import SaldoEstoque
    from app.modules.movimentos.models import ABERTO, APROVADO, Movimento, MovimentoItem, TipoMovimento
    from app.modules.producao.models import OP_ABERTAS, OrdemProducao
    pedidos = db.execute(
        select(Movimento.numero, MovimentoItem.quantidade - MovimentoItem.quantidade_atendida)
        .join(MovimentoItem, MovimentoItem.movimento_id == Movimento.id)
        .join(TipoMovimento, TipoMovimento.id == Movimento.tipo_id)
        .where(MovimentoItem.produto_id == produto_id, TipoMovimento.classe == "VENDA", Movimento.status.in_((ABERTO, APROVADO)),
               MovimentoItem.quantidade > MovimentoItem.quantidade_atendida)).all()
    from app.modules.core.models import Filial
    ops = db.execute(select(OrdemProducao.numero, OrdemProducao.quantidade).join(Filial, Filial.id == OrdemProducao.filial_id).where(
        Filial.coligada_id == coligada_id, OrdemProducao.produto_id == produto_id, OrdemProducao.status.in_(OP_ABERTAS))).all()
    saldo = db.scalar(select(func.coalesce(func.sum(SaldoEstoque.quantidade), 0)).where(SaldoEstoque.produto_id == produto_id)) or 0
    qtd_ped = sum((Decimal(str(x[1])) for x in pedidos), Decimal(0))
    qtd_op = sum((Decimal(str(x[1])) for x in ops), Decimal(0))
    return {
        "pedido": (f"{len(pedidos)} pedido(s) de venda abertos ({qtd_ped.normalize():f} un. pendentes): " +
                   ", ".join(str(x[0]) for x in pedidos[:8])) if pedidos else "Nenhum pedido de venda aberto",
        "estoque": f"Saldo físico {Decimal(str(saldo)).normalize():f} un.; {len(ops)} OP(s) abertas ({qtd_op.normalize():f} un. em produção)",
        "prazo": 0,
        "origem": "AUTO",
        "pedidos_abertos": len(pedidos), "ops_abertas": len(ops),
    }


def preencher_impactos(db: Session, ctx, r: RegistroExpansao) -> bool:
    """Se a ECO não tem impactos digitados, grava os calculados (marcados origem AUTO). Devolve se gravou."""
    if any(i.grade == "impactos" for i in r.itens):
        return False
    produto_id = r.dados.get("produto_id")
    if not produto_id:
        return False
    dados = calcular_impactos(db, r.coligada_id, int(produto_id))
    r.itens.append(ItemExpansao(grade="impactos", dados=dados, criado_por_id=ctx.usuario.id, criado_em=datetime.now()))
    db.flush()
    return True


# ---- ECO: nova versão da ficha técnica na publicação -----------------------------------------------------------------

def criar_ficha_rascunho(db: Session, ctx, r: RegistroExpansao) -> int | None:
    """Clona a ficha ativa do produto numa versão nova RASCUNHO com a vigência da ECO e avisa Produção e Compras."""
    from app.modules.engenharia.regras import usuarios_com
    from app.modules.producao.models import FichaItem, FichaTecnica
    from app.modules.workflow.notificacoes import notificar
    if r.dados.get("ficha_rascunho_id"):
        return r.dados["ficha_rascunho_id"]
    # B/C3 compartilham a mesma versão da ECO; não clonar uma segunda vez.
    nova = db.get(FichaTecnica, r.dados["ficha_nova_id"]) if r.dados.get("ficha_nova_id") else None
    if nova is None:
        produto_id = int(r.dados["produto_id"])
        base = db.scalar(select(FichaTecnica).where(FichaTecnica.coligada_id == r.coligada_id, FichaTecnica.produto_id == produto_id,
                                                    FichaTecnica.status == "ATIVA").order_by(FichaTecnica.versao.desc()))
        if base is None:
            r.dados = {**r.dados, "ficha_rascunho": "O produto não tem ficha técnica ativa: nada a versionar"}
            return None
        ultima = db.scalar(select(func.max(FichaTecnica.versao)).where(FichaTecnica.coligada_id == r.coligada_id,
                                                                       FichaTecnica.produto_id == produto_id)) or base.versao
        vigencia = r.dados.get("vigencia")
        inicio = date.fromisoformat(vigencia) if isinstance(vigencia, str) else date.today()
        nova = FichaTecnica(coligada_id=r.coligada_id, produto_id=produto_id, versao=ultima + 1, validade_inicio=inicio,
                            quantidade_base=base.quantidade_base, unidade=base.unidade, rendimento_esperado=base.rendimento_esperado,
                            metodo_producao=base.metodo_producao, planta=base.planta, status="RASCUNHO",
                            observacao=f"Rascunho da {r.numero} ({r.dados.get('versao_base')} → {r.dados.get('nova_versao')}): "
                                       "ajuste os componentes alterados e ative na Produção")
        for i in base.itens:
            nova.itens.append(FichaItem(sequencia=i.sequencia, componente_id=i.componente_id, quantidade=i.quantidade, unidade=i.unidade,
                                        perda_percentual=i.perda_percentual, substituto_id=i.substituto_id))
        db.add(nova)
        db.flush()
    inicio = nova.validade_inicio
    if nova.status == "RASCUNHO":
        r.dados = {**r.dados, "ficha_rascunho_id": nova.id, "ficha_rascunho_versao": nova.versao}
    for recurso, setor in (("PRD_FICHAS", "Produção"), ("CMP_COTACOES", "Compras")):
        for u in usuarios_com(db, r.coligada_id, recurso, "alterar"):
            notificar(db, u.id, "ECO", f"{r.numero} publicada: avisar {setor}"[:150],
                      f"A mudança de engenharia {r.numero} foi publicada (vigência {inicio:%d/%m/%Y}). "
                      f"Há uma ficha técnica v{nova.versao} ({nova.status.lower()}) para o produto." [:500],
                      link="/producao", chave=f"eco-pub:{r.id}:{recurso}:{u.id}")
    return nova.id


# ---- iniciativa: benefício medido pelo indicador do BI -----------------------------------------------------------------

def medir_beneficios_pelo_bi(db: Session, ctx, r: RegistroExpansao) -> int:
    """Benefícios com `indicador_codigo` leem o realizado do indicador do BI na data de medição; os demais ficam manuais."""
    from app.modules.bi import service as bi
    from app.modules.bi.models import IndicadorBI
    lidos = 0
    for it in r.itens:
        if it.grade != "beneficios" or not it.dados.get("indicador_codigo"):
            continue
        codigo = str(it.dados["indicador_codigo"]).strip()
        ind = db.scalar(select(IndicadorBI).where(IndicadorBI.coligada_id == r.coligada_id, IndicadorBI.codigo == codigo))
        if ind is None or not ind.ativo:
            raise RegraNegocio(f"Indicador {codigo} não existe (ou está inativo) no catálogo do BI")
        fim = date.fromisoformat(it.dados["data_medicao"]) if it.dados.get("data_medicao") else date.today()
        if fim > date.today():
            raise RegraNegocio(f"Benefício {it.dados.get('indicador')}: a data de medição não pode ser futura")
        res = bi.avaliar_indicador(db, ctx, ind, fim.replace(day=1), fim)
        if res["valor"] is None:
            raise RegraNegocio(f"O indicador {codigo} não tem valor medido no período (ou você não tem permissão para as métricas dele)")
        it.dados = {**it.dados, "realizado": res["valor"], "fonte_realizado": f"BI {codigo} em {fim:%d/%m/%Y}"}
        lidos += 1
    db.flush()
    return lidos
