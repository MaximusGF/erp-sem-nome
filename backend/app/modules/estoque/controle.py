"""Controle do estoque: inventário com recontagem (ERP-0073), ajuste aprovado (ERP-0074), qualidade de
recebimento (ERP-0077), reposição mínimo/máximo (ERP-0078), valorização e reavaliação (ERP-0079) e o painel
(ERP-0063). Funções sem commit.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import Produto
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero
from app.modules.estoque import nucleo, wms
from app.modules.estoque import service as estoque
from app.modules.estoque.models import Kardex, LocalEstoque, SaldoEstoque
from app.modules.estoque.models_wms import (
    AjusteInventario, AjusteItem, CriterioInspecao, Endereco, Ensaio, Inspecao, Inventario, InventarioItem, Lote,
    ParametroReposicao, PlanoInspecao, Posicao, Reavaliacao, Reserva, ReservaItem, Separacao, Expedicao,
    SugestaoReposicao, Transferencia,
)

evento = nucleo.evento


# ==== Inventário rotativo/geral (ERP-0073) ==============================================

def salvar_inventario(db: Session, filial: Filial, dados, usuario_id: int, inv: Inventario | None = None) -> Inventario:
    if inv is not None and inv.status != "ABERTO":
        raise RegraNegocio(f"Inventário {inv.status.lower()} não pode ser alterado")
    local = wms.local_valido(db, dados.local_id, [filial.id])
    if dados.tipo == "ROTATIVO" and not (dados.produtos or dados.areas_incluidas):
        raise RegraNegocio("Inventário rotativo exige os SKUs ou as áreas (zonas) a contar")
    for pid in dados.produtos or []:
        wms.produto_valido(db, pid, filial.coligada_id)
    tolerancia = dados.tolerancia_percentual
    if tolerancia is None:
        tolerancia = nucleo.parametros(db, filial.coligada_id).tolerancia_inventario
    if inv is None:
        inv = Inventario(filial_id=filial.id, numero=proximo_numero(db, filial.id, "EST-INV"), status="ABERTO",
                         responsavel_id=usuario_id)
        db.add(inv)
    inv.tipo, inv.plano_contagem, inv.data, inv.local_id = dados.tipo, dados.plano_contagem, \
        dados.data or date.today(), local.id
    inv.areas_incluidas = ",".join(a.strip().upper() for a in dados.areas_incluidas or [] if a.strip()) or None
    inv.produtos_incluidos = ",".join(str(p) for p in dados.produtos or []) or None
    inv.tolerancia_percentual = tolerancia
    db.flush()
    return inv


def iniciar_inventario(db: Session, inv: Inventario, usuario_id: int) -> Inventario:
    """Congela a quantidade do sistema por endereço/lote (contagem cega: o operador não a vê)."""
    if inv.status != "ABERTO":
        raise RegraNegocio(f"Inventário {inv.status.lower()} não pode ser iniciado")
    if db.scalar(select(Inventario.id).where(Inventario.local_id == inv.local_id, Inventario.id != inv.id,
                                             Inventario.status.in_(("EM_CONTAGEM", "EM_RECONTAGEM")))):
        raise RegraNegocio("Já existe inventário em contagem neste local")
    zonas = set((inv.areas_incluidas or "").split(",")) - {""}
    produtos = {int(p) for p in (inv.produtos_incluidos or "").split(",") if p}
    if not produtos:
        produtos = set(db.scalars(select(SaldoEstoque.produto_id).where(SaldoEstoque.local_id == inv.local_id,
                                                                         SaldoEstoque.quantidade != 0)))
        produtos |= set(db.scalars(select(Posicao.produto_id).where(Posicao.local_id == inv.local_id,
                                                                     Posicao.quantidade > 0)))
    inv.itens.clear()
    db.flush()
    for pid in sorted(produtos):
        fisico = estoque.quantidade_fisica(db, pid, inv.local_id)
        posicoes = nucleo.posicoes(db, pid, inv.local_id)
        enderecado = ZERO
        for p in posicoes:
            enderecado += p.quantidade
            e = db.get(Endereco, p.endereco_id) if p.endereco_id else None
            if zonas and (e is None or e.zona not in zonas):
                continue
            inv.itens.append(InventarioItem(endereco_id=p.endereco_id, produto_id=pid, lote_id=p.lote_id,
                                            qtd_sistema=p.quantidade))
        if not zonas and (fisico - enderecado != 0 or not posicoes):
            inv.itens.append(InventarioItem(produto_id=pid, qtd_sistema=fisico - enderecado))
    if not inv.itens:
        raise RegraNegocio("Nenhum item a contar no escopo do inventário")
    inv.status = "EM_CONTAGEM"
    evento(db, "INVENTARIO", inv.id, "Contagem iniciada", f"{len(inv.itens)} item(ns) congelados",
           filial_id=inv.filial_id, usuario_id=usuario_id)
    db.flush()
    from app.modules.integracoes import fluxos
    fluxos.f12_inventario_iniciado(db, inv)
    return inv


def contar_inventario(db: Session, inv: Inventario, dados, usuario_id: int) -> Inventario:
    itens = {i.id: i for i in inv.itens}
    if inv.status not in ("EM_CONTAGEM", "EM_RECONTAGEM"):
        raise RegraNegocio(f"Inventário {inv.status.lower()} não recebe contagem")
    for c in dados.contagens:
        item = itens.get(c.item_id)
        if item is None:
            raise RegraNegocio(f"Item {c.item_id} não pertence ao inventário")
        if inv.status == "EM_CONTAGEM":
            item.contagem_1, item.operador_1_id = c.quantidade, usuario_id
        else:
            if not item.requer_recontagem:
                raise RegraNegocio("Item fora da recontagem (divergência dentro da tolerância)")
            if item.operador_1_id == usuario_id:
                raise RegraNegocio("A recontagem deve ser feita por outro operador")
            item.contagem_2, item.operador_2_id = c.quantidade, usuario_id
    db.flush()
    return inv


def divergencia_percentual(item: InventarioItem, contagem: Decimal) -> Decimal:
    diferenca = abs(contagem - item.qtd_sistema)
    if item.qtd_sistema == 0:
        return Decimal(100) if diferenca else ZERO
    return q(diferenca / abs(item.qtd_sistema) * 100, 2)


def _acuracidade(inv: Inventario) -> Decimal:
    certos = sum(1 for i in inv.itens if i.qtd_final == i.qtd_sistema)
    return q(Decimal(certos) / len(inv.itens) * 100, 2) if inv.itens else ZERO


def encerrar_contagem(db: Session, inv: Inventario, usuario_id: int) -> Inventario:
    """Divergência acima da tolerância vai para recontagem; a segunda contagem prevalece."""
    if inv.status == "EM_CONTAGEM":
        faltando = [i for i in inv.itens if i.contagem_1 is None]
        if faltando:
            raise RegraNegocio(f"Há {len(faltando)} item(ns) sem contagem")
        for i in inv.itens:
            i.requer_recontagem = divergencia_percentual(i, i.contagem_1) > inv.tolerancia_percentual
            i.qtd_final = None if i.requer_recontagem else i.contagem_1
        recontar = sum(1 for i in inv.itens if i.requer_recontagem)
        inv.status = "EM_RECONTAGEM" if recontar else "CONTADO"
        evento(db, "INVENTARIO", inv.id, "Primeira contagem encerrada",
               f"{recontar} item(ns) acima da tolerância de {inv.tolerancia_percentual}% vão para recontagem",
               filial_id=inv.filial_id, usuario_id=usuario_id)
    elif inv.status == "EM_RECONTAGEM":
        faltando = [i for i in inv.itens if i.requer_recontagem and i.contagem_2 is None]
        if faltando:
            raise RegraNegocio(f"Há {len(faltando)} item(ns) aguardando a recontagem")
        for i in inv.itens:
            if i.requer_recontagem:
                i.qtd_final = i.contagem_2
        inv.status = "CONTADO"
        evento(db, "INVENTARIO", inv.id, "Recontagem encerrada", "Segunda contagem prevalece",
               filial_id=inv.filial_id, usuario_id=usuario_id)
    else:
        raise RegraNegocio(f"Inventário {inv.status.lower()} não está em contagem")
    if inv.status == "CONTADO":
        inv.acuracidade = _acuracidade(inv)
    db.flush()
    return inv


def gerar_ajuste(db: Session, inv: Inventario, motivo: str | None, usuario_id: int) -> AjusteInventario | None:
    if inv.status != "CONTADO":
        raise RegraNegocio("Só inventário contado gera ajuste")
    if inv.ajuste_id:
        raise RegraNegocio("Inventário já gerou ajuste")
    divergentes = [i for i in inv.itens if i.qtd_final != i.qtd_sistema]
    if not divergentes:
        inv.status = "AJUSTADO"
        evento(db, "INVENTARIO", inv.id, "Ajustado", "Sem divergências: nada a ajustar", filial_id=inv.filial_id,
               usuario_id=usuario_id)
        db.flush()
        return None
    aj = AjusteInventario(filial_id=inv.filial_id, numero=proximo_numero(db, inv.filial_id, "EST-AJU"),
                          inventario_id=inv.id, local_id=inv.local_id, competencia_contabil=inv.data,
                          motivo=(motivo or f"Inventário {inv.numero} — {inv.plano_contagem}")[:255],
                          status="EM_APROVACAO", solicitante_id=usuario_id)
    for i in divergentes:
        custo = _custo_ajuste(db, i.produto_id, inv.local_id)
        diferenca = i.qtd_final - i.qtd_sistema
        aj.itens.append(AjusteItem(produto_id=i.produto_id, lote_id=i.lote_id, endereco_id=i.endereco_id,
                                   qtd_sistema=i.qtd_sistema, qtd_aceita=i.qtd_final, diferenca=diferenca,
                                   custo_unitario=custo, valor=q(diferenca * custo)))
    aj.valor_total = q(sum((x.valor for x in aj.itens), ZERO))
    db.add(aj)
    db.flush()
    inv.ajuste_id = aj.id
    evento(db, "AJUSTE", aj.id, "Em aprovação", f"Gerado pelo inventário {inv.numero}", filial_id=aj.filial_id,
           usuario_id=usuario_id)
    from app.modules.integracoes import fluxos
    fluxos.f12_ajuste(db, inv, aj)
    return aj


def cancelar_inventario(db: Session, inv: Inventario, motivo: str, usuario_id: int) -> Inventario:
    if inv.status in ("AJUSTADO", "CANCELADO"):
        raise RegraNegocio(f"Inventário {inv.status.lower()} não pode ser cancelado")
    if inv.ajuste_id:
        aj = db.get(AjusteInventario, inv.ajuste_id)
        if aj.status == "APROVADO":
            raise RegraNegocio("Inventário com ajuste aprovado não pode ser cancelado")
        aj.status, aj.parecer = "REJEITADO", "Inventário cancelado"
    inv.status = "CANCELADO"
    evento(db, "INVENTARIO", inv.id, "Cancelado", motivo, filial_id=inv.filial_id, usuario_id=usuario_id)
    db.flush()
    return inv


# ==== Ajuste de inventário (ERP-0074) ====================================================

def _custo_ajuste(db: Session, produto_id: int, local_id: int) -> Decimal:
    custo = estoque.custo_medio(db, produto_id, local_id)
    return custo if custo > 0 else (db.get(Produto, produto_id).custo or ZERO)


def _qtd_posicao(db: Session, produto_id: int, local_id: int, endereco_id: int | None, lote_id: int | None) -> Decimal:
    if endereco_id is None and lote_id is None:
        return estoque.quantidade_fisica(db, produto_id, local_id) - nucleo.quantidade_enderecada(db, produto_id,
                                                                                                  local_id)
    st = select(func.coalesce(func.sum(Posicao.quantidade), 0)).where(Posicao.produto_id == produto_id,
                                                                       Posicao.local_id == local_id)
    st = st.where(Posicao.endereco_id.is_(None) if endereco_id is None else Posicao.endereco_id == endereco_id)
    st = st.where(Posicao.lote_id.is_(None) if lote_id is None else Posicao.lote_id == lote_id)
    return Decimal(str(db.scalar(st) or 0))


def salvar_ajuste(db: Session, filial: Filial, dados, usuario_id: int,
                  aj: AjusteInventario | None = None) -> AjusteInventario:
    if aj is not None and aj.status != "RASCUNHO":
        raise RegraNegocio(f"Ajuste {aj.status.lower()} não pode ser alterado")
    if aj is not None and aj.inventario_id:
        raise RegraNegocio("Ajuste gerado por inventário não é editado")
    local = wms.local_valido(db, dados.local_id, [filial.id])
    if aj is None:
        aj = AjusteInventario(filial_id=filial.id, numero=proximo_numero(db, filial.id, "EST-AJU"), status="RASCUNHO",
                              solicitante_id=usuario_id)
        db.add(aj)
    aj.local_id, aj.competencia_contabil, aj.motivo = local.id, dados.competencia_contabil or date.today(), dados.motivo
    aj.itens.clear()
    db.flush()
    for n, it in enumerate(dados.itens, start=1):
        wms.produto_valido(db, it.produto_id, filial.coligada_id, f"Item {n}: ")
        wms.endereco_do_local(db, it.endereco_id, local.id)
        if it.lote_id is not None:
            lote = db.get(Lote, it.lote_id)
            if lote is None or lote.produto_id != it.produto_id:
                raise RegraNegocio(f"Item {n}: lote não é do produto")
        conta = wms.validar_conta(db, it.conta_contabil_id, filial.coligada_id, "ajuste")
        sistema = _qtd_posicao(db, it.produto_id, local.id, it.endereco_id, it.lote_id)
        custo = _custo_ajuste(db, it.produto_id, local.id)
        diferenca = it.qtd_aceita - sistema
        aj.itens.append(AjusteItem(produto_id=it.produto_id, lote_id=it.lote_id, endereco_id=it.endereco_id,
                                   qtd_sistema=sistema, qtd_aceita=it.qtd_aceita, diferenca=diferenca,
                                   custo_unitario=custo, valor=q(diferenca * custo), conta_contabil_id=conta))
    aj.valor_total = q(sum((x.valor for x in aj.itens), ZERO))
    db.flush()
    return aj


def submeter_ajuste(db: Session, aj: AjusteInventario, usuario_id: int) -> AjusteInventario:
    if aj.status != "RASCUNHO":
        raise RegraNegocio(f"Ajuste {aj.status.lower()} não pode ser submetido")
    if not any(i.diferenca != 0 for i in aj.itens):
        raise RegraNegocio("Ajuste sem diferença entre o sistema e a quantidade aceita")
    aj.status = "EM_APROVACAO"
    evento(db, "AJUSTE", aj.id, "Em aprovação", aj.motivo, filial_id=aj.filial_id, usuario_id=usuario_id)
    db.flush()
    return aj


def decidir_ajuste(db: Session, aj: AjusteInventario, aprovar: bool, parecer: str | None,
                   usuario_id: int) -> AjusteInventario:
    """Aprovação segregada (outro usuário, inclusive administrador). Aprovado: movimenta e contabiliza."""
    if aj.status != "EM_APROVACAO":
        raise RegraNegocio(f"Ajuste {aj.status.lower()} não está em aprovação")
    if aj.solicitante_id == usuario_id:
        raise RegraNegocio("O ajuste deve ser aprovado por outro usuário (segregação de funções)")
    aj.aprovador_id, aj.decidido_em, aj.parecer = usuario_id, datetime.now(), parecer
    inv = db.get(Inventario, aj.inventario_id) if aj.inventario_id else None
    if not aprovar:
        if len((parecer or "").strip()) < 5:
            raise RegraNegocio("Informe o motivo da rejeição")
        aj.status = "REJEITADO"
        if inv is not None:
            inv.ajuste_id = None  # permite recontar e gerar novo ajuste
        evento(db, "AJUSTE", aj.id, "Rejeitado", parecer, filial_id=aj.filial_id, usuario_id=usuario_id)
        db.flush()
        return aj
    param = nucleo.parametros(db, wms.coligada_da_filial(db, aj.filial_id))
    historico = f"Ajuste de inventário {aj.numero}: {aj.motivo}"
    perdas = sobras = ZERO
    for it in aj.itens:
        if it.diferenca == 0:
            continue
        produto = db.get(Produto, it.produto_id)
        doc = ("AJUSTE", aj.id, it.id, f"Ajuste {aj.numero}")
        if it.diferenca > 0:
            estoque.entrada(db, produto=produto, local_id=aj.local_id, data=aj.competencia_contabil,
                            quantidade=it.diferenca, custo_unitario=it.custo_unitario, historico=historico)
            if it.lote_id or it.endereco_id:
                nucleo.adicionar(db, produto.id, aj.local_id, it.diferenca, endereco_id=it.endereco_id,
                                 lote_id=it.lote_id, documento=doc)
            valor = q(it.diferenca * it.custo_unitario)
            sobras += valor
            wms.contabilizar(db, filial_id=aj.filial_id, data=aj.competencia_contabil, historico=historico,
                             debito=param.conta_estoque_id, credito=it.conta_contabil_id or param.conta_sobras_id,
                             valor=valor, origem="EST_AJUSTE", origem_id=aj.id)
        else:
            k = estoque.baixar(db, produto=produto, local_id=aj.local_id, data=aj.competencia_contabil,
                               quantidade=-it.diferenca, historico=historico, forcar=True, exata=True,
                               lote_id=it.lote_id, endereco_id=it.endereco_id, documento=doc)
            perdas += k.valor
            wms.contabilizar(db, filial_id=aj.filial_id, data=aj.competencia_contabil, historico=historico,
                             debito=it.conta_contabil_id or param.conta_perdas_id, credito=param.conta_estoque_id,
                             valor=k.valor, origem="EST_AJUSTE", origem_id=aj.id)
    aj.status = "APROVADO"
    if inv is not None:
        inv.status = "AJUSTADO"
    evento(db, "AJUSTE", aj.id, "Aprovado", f"Perdas {q(perdas)}; sobras {q(sobras)}", filial_id=aj.filial_id,
           usuario_id=usuario_id)
    db.flush()
    return aj


# ==== Qualidade de recebimento (ERP-0077) ===============================================

def salvar_plano(db: Session, coligada_id: int, dados, plano: PlanoInspecao | None = None) -> PlanoInspecao:
    codigo = dados.codigo.strip().upper()
    dup = select(PlanoInspecao.id).where(PlanoInspecao.coligada_id == coligada_id, PlanoInspecao.codigo == codigo)
    if plano is not None:
        dup = dup.where(PlanoInspecao.id != plano.id)
    if db.scalar(dup):
        raise RegraNegocio(f"Plano {codigo} já cadastrado")
    nomes = [c.criterio.strip().upper() for c in dados.criterios]
    if len(set(nomes)) != len(nomes):
        raise RegraNegocio("Critério repetido no plano")
    for c in dados.criterios:
        if c.minimo is not None and c.maximo is not None and c.minimo > c.maximo:
            raise RegraNegocio(f"Critério {c.criterio}: mínimo maior que o máximo")
        if c.minimo is None and c.maximo is None:
            raise RegraNegocio(f"Critério {c.criterio}: informe a tolerância (mínimo e/ou máximo)")
    if plano is None:
        plano = PlanoInspecao(coligada_id=coligada_id)
        db.add(plano)
    plano.codigo, plano.descricao = codigo, dados.descricao
    plano.amostra_percentual, plano.ativo = dados.amostra_percentual, dados.ativo
    plano.criterios.clear()
    db.flush()
    for c in dados.criterios:
        plano.criterios.append(CriterioInspecao(criterio=c.criterio.strip().upper(), unidade=c.unidade,
                                                minimo=c.minimo, maximo=c.maximo))
    db.flush()
    return plano


def criar_inspecao(db: Session, filial: Filial, dados, usuario_id: int) -> Inspecao:
    """Inspeção manual: coloca o lote em quarentena (bloqueia o disponível) até a decisão."""
    lote = db.get(Lote, dados.lote_id)
    if lote is None or lote.coligada_id != filial.coligada_id:
        raise RegraNegocio("Lote não encontrado")
    if lote.status in ("QUARENTENA", "REJEITADO"):
        raise RegraNegocio(f"Lote já está em {lote.status.lower()}")
    if db.scalar(select(Inspecao.id).where(Inspecao.lote_id == lote.id,
                                           Inspecao.status.in_(("PENDENTE", "EM_ANALISE")))):
        raise RegraNegocio("Lote já tem inspeção em aberto")
    plano = None
    if dados.plano_id:
        plano = db.get(PlanoInspecao, dados.plano_id)
        if plano is None or plano.coligada_id != filial.coligada_id or not plano.ativo:
            raise RegraNegocio("Plano de inspeção não encontrado ou inativo")
    quantidade = sum((p.quantidade for p in db.scalars(select(Posicao).where(
        Posicao.lote_id == lote.id, Posicao.quantidade > 0))), ZERO)
    amostra = dados.amostra or q(quantidade * (plano.amostra_percentual if plano else Decimal(10)) / 100, 4)
    if quantidade and amostra > quantidade:
        raise RegraNegocio("Amostra maior que a quantidade do lote")
    insp = Inspecao(filial_id=filial.id, numero=proximo_numero(db, filial.id, "EST-INSP"), plano_id=plano.id if plano
                    else None, lote_id=lote.id, recebimento_ref=dados.recebimento_ref or lote.documento_origem,
                    quantidade_lote=quantidade, amostra=amostra, status="PENDENTE", responsavel_id=usuario_id)
    if plano:
        for c in plano.criterios:
            insp.ensaios.append(Ensaio(criterio=c.criterio, minimo=c.minimo, maximo=c.maximo))
    db.add(insp)
    lote.status, lote.controle_qualidade = "QUARENTENA", True
    lote.motivo_bloqueio = f"Inspeção {insp.numero}"
    db.flush()
    evento(db, "INSPECAO", insp.id, "Aberta", f"Lote {lote.numero} em quarentena", filial_id=filial.id,
           usuario_id=usuario_id)
    return insp


def registrar_resultado(db: Session, insp: Inspecao, dados, usuario_id: int) -> Inspecao:
    if insp.status not in ("PENDENTE", "EM_ANALISE"):
        raise RegraNegocio(f"Inspeção {insp.status.lower()} não recebe resultado")
    medidos = {e.criterio.strip().upper(): e.valor_medido for e in dados.ensaios}
    if insp.plano_id:
        faltando = [e.criterio for e in insp.ensaios if e.criterio not in medidos]
        if faltando:
            raise RegraNegocio(f"Critério(s) sem medição: {', '.join(faltando)}")
        extras = set(medidos) - {e.criterio for e in insp.ensaios}
        if extras:
            raise RegraNegocio(f"Critério(s) fora do plano: {', '.join(sorted(extras))}")
    else:
        insp.ensaios.clear()
        db.flush()
        for nome in medidos:
            insp.ensaios.append(Ensaio(criterio=nome))
    for e in insp.ensaios:
        e.valor_medido = medidos[e.criterio]
        ok = (e.minimo is None or e.valor_medido >= e.minimo) and (e.maximo is None or e.valor_medido <= e.maximo)
        e.resultado = "OK" if ok else "NOK"
    insp.resultado_medicao = "APROVADO" if all(e.resultado == "OK" for e in insp.ensaios) else "REPROVADO"
    insp.nao_conformidade = dados.nao_conformidade or insp.nao_conformidade
    if insp.resultado_medicao == "REPROVADO" and not (insp.nao_conformidade or "").strip():
        insp.nao_conformidade = "; ".join(f"{e.criterio} = {e.valor_medido} fora da tolerância"
                                          for e in insp.ensaios if e.resultado == "NOK")[:500]
    insp.status, insp.responsavel_id = "EM_ANALISE", usuario_id
    db.flush()
    return insp


def decidir_inspecao(db: Session, insp: Inspecao, decisao: str, justificativa: str | None,
                     usuario_id: int) -> Inspecao:
    """Liberar exige ensaios aprovados; liberar com desvio exige justificativa; rejeitar mantém o lote bloqueado."""
    if insp.status != "EM_ANALISE":
        raise RegraNegocio("Registre o resultado dos ensaios antes da decisão")
    lote = db.get(Lote, insp.lote_id)
    if decisao == "LIBERAR" and insp.resultado_medicao != "APROVADO":
        raise RegraNegocio("Ensaios reprovados: libere com desvio justificado ou rejeite o lote")
    if decisao in ("LIBERAR_COM_DESVIO", "REJEITAR") and len((justificativa or "").strip()) < 10:
        raise RegraNegocio("Informe a justificativa da decisão (mínimo 10 caracteres)")
    insp.decidido_em, insp.decidido_por = datetime.now(), usuario_id
    if decisao == "REJEITAR":
        insp.status = "REJEITADA"
        lote.status, lote.motivo_bloqueio = "REJEITADO", f"Rejeitado na inspeção {insp.numero}: {justificativa}"[:255]
    else:
        insp.status = "LIBERADA" if decisao == "LIBERAR" else "LIBERADA_COM_DESVIO"
        lote.status, lote.motivo_bloqueio = "LIBERADO", None
        # sai da quarentena física: posições em endereço de quarentena vão para a armazenagem sugerida
        for p in db.scalars(select(Posicao).where(Posicao.lote_id == lote.id, Posicao.quantidade > 0)):
            e = db.get(Endereco, p.endereco_id) if p.endereco_id else None
            if e is not None and e.tipo == "QUARENTENA":
                destino = nucleo.sugerir_endereco(db, p.local_id, p.produto_id, p.quantidade)
                nucleo.mover(db, p, p.quantidade, destino.id if destino else None,
                             ("INSPECAO", insp.id, None, f"Liberação da inspeção {insp.numero}"))
    if justificativa:
        insp.nao_conformidade = f"{insp.nao_conformidade or ''} | Decisão: {justificativa}".strip(" |")[:500]
    evento(db, "INSPECAO", insp.id, insp.status, justificativa or "Ensaios aprovados", filial_id=insp.filial_id,
           usuario_id=usuario_id)
    evento(db, "LOTE", lote.id, lote.status, f"Inspeção {insp.numero}", usuario_id=usuario_id)
    db.flush()
    return insp


# ==== Reposição e MRP (ERP-0078) =========================================================

def salvar_parametro_reposicao(db: Session, filial: Filial, dados,
                               par: ParametroReposicao | None = None) -> ParametroReposicao:
    wms.produto_valido(db, dados.produto_id, filial.coligada_id)
    wms.local_valido(db, dados.local_id, [filial.id])
    if dados.estoque_maximo <= dados.estoque_minimo:
        raise RegraNegocio("Estoque máximo deve ser maior que o mínimo")
    if dados.estoque_seguranca > dados.estoque_minimo:
        raise RegraNegocio("Estoque de segurança não pode passar do mínimo")
    if dados.ponto_pedido is not None and not (dados.estoque_seguranca <= dados.ponto_pedido < dados.estoque_maximo):
        raise RegraNegocio("Ponto de pedido deve ficar entre o estoque de segurança e o máximo")
    dup = select(ParametroReposicao.id).where(ParametroReposicao.local_id == dados.local_id,
                                              ParametroReposicao.produto_id == dados.produto_id)
    if par is not None:
        dup = dup.where(ParametroReposicao.id != par.id)
    if db.scalar(dup):
        raise RegraNegocio("Produto já tem política de reposição neste local")
    if par is None:
        par = ParametroReposicao(filial_id=filial.id)
        db.add(par)
    for campo, valor in dados.model_dump().items():
        setattr(par, campo, valor)
    db.flush()
    return par


def _consumo_diario(db: Session, produto_id: int, local_id: int, dias: int = 90) -> Decimal:
    total = db.scalar(select(func.coalesce(func.sum(Kardex.quantidade), 0)).where(
        Kardex.produto_id == produto_id, Kardex.local_id == local_id, Kardex.tipo == "S",
        Kardex.estorno.is_(False), Kardex.data >= date.today() - timedelta(days=dias)))
    return q(Decimal(str(total or 0)) / dias, 4)


def pendente_compra(db: Session, filial_id: int, produto_id: int) -> Decimal:
    """Saldo a receber de OCs abertas + requisições de reposição ainda não convertidas em OC."""
    from app.modules.compras.models import OC_ABERTAS, OrdemCompra, Requisicao
    from app.modules.compras.models_p2p import OrdemCompraItem
    total = ZERO
    for oi in db.scalars(select(OrdemCompraItem).join(OrdemCompra, OrdemCompra.id == OrdemCompraItem.ordem_id).where(
            OrdemCompra.filial_id == filial_id, OrdemCompra.status.in_(OC_ABERTAS),
            OrdemCompraItem.produto_id == produto_id)):
        total += oi.saldo_pendente
    finais = ("ORDEM_EMITIDA", "CONCLUIDA", "CANCELADA", "REPROVADA", "ATENDIDA", "CONSOLIDADA")
    for s in db.scalars(select(SugestaoReposicao).where(SugestaoReposicao.filial_id == filial_id,
                                                        SugestaoReposicao.produto_id == produto_id,
                                                        SugestaoReposicao.status == "REQUISITADA")):
        req = db.get(Requisicao, s.requisicao_id) if s.requisicao_id else None
        if req is not None and req.status not in finais:
            total += s.qtd_sugerida
    return total


def calcular_reposicao(db: Session, filial: Filial, usuario_id: int) -> list[SugestaoReposicao]:
    """Ponto de pedido = informado ou segurança + consumo médio × lead time; sugere até o máximo."""
    hoje = date.today()
    for antiga in db.scalars(select(SugestaoReposicao).where(SugestaoReposicao.filial_id == filial.id,
                                                             SugestaoReposicao.status == "PENDENTE")):
        db.delete(antiga)
    db.flush()
    sugestoes = []
    for par in db.scalars(select(ParametroReposicao).where(ParametroReposicao.filial_id == filial.id,
                                                           ParametroReposicao.ativo.is_(True))):
        disponivel = estoque.quantidade_disponivel(db, par.produto_id, par.local_id)
        pendente = pendente_compra(db, filial.id, par.produto_id)
        demanda = q(_consumo_diario(db, par.produto_id, par.local_id) * par.lead_time_dias, 4)
        ponto = par.ponto_pedido if par.ponto_pedido is not None else max(par.estoque_minimo,
                                                                          par.estoque_seguranca + demanda)
        projetado = disponivel + pendente
        if projetado > ponto:
            continue
        s = SugestaoReposicao(filial_id=filial.id, parametro_id=par.id, produto_id=par.produto_id,
                              local_id=par.local_id, data=hoje, disponivel=disponivel, pendente=pendente,
                              demanda_prevista=demanda, ponto_pedido=ponto, necessidade=max(ZERO, ponto - projetado),
                              qtd_sugerida=par.estoque_maximo - projetado, status="PENDENTE")
        db.add(s)
        sugestoes.append(s)
    db.flush()
    evento(db, "REPOSICAO", filial.id, "Calculada", f"{len(sugestoes)} sugestão(ões) de compra", filial_id=filial.id,
           usuario_id=usuario_id)
    return sugestoes


def gerar_requisicao_compra(db: Session, filial: Filial, dados, usuario_id: int):
    """Converte as sugestões em uma requisição de compra (rascunho) pelo serviço de Compras."""
    from app.modules.compras import service as compras
    from app.modules.compras.schemas import RequisicaoIn, RequisicaoItemIn
    sugestoes = []
    for sid in dict.fromkeys(dados.sugestoes):
        s = db.get(SugestaoReposicao, sid)
        if s is None or s.filial_id != filial.id:
            raise RegraNegocio(f"Sugestão {sid} não encontrada na filial")
        if s.status != "PENDENTE":
            raise RegraNegocio(f"Sugestão {sid} já {s.status.lower()}")
        sugestoes.append(s)
    itens = []
    for s in sugestoes:
        produto = db.get(Produto, s.produto_id)
        custo = estoque.custo_medio(db, s.produto_id, s.local_id) or produto.custo or ZERO
        itens.append(RequisicaoItemIn(produto_id=produto.id, descricao=produto.descricao[:200],
                                      unidade=produto.unidade or "UN", quantidade=s.qtd_sugerida,
                                      valor_estimado=q(custo)))
    req = compras.salvar(db, filial, RequisicaoIn(
        titulo=dados.titulo, setor="Almoxarifado", data_necessidade=dados.data_necessidade,
        justificativa="Reposição por ponto de pedido (mínimo/máximo): "
                      + ", ".join(f"{i.descricao} {q(i.quantidade, 2)}" for i in itens),
        itens=itens), usuario_id)
    req.origem = "SUGESTAO:" + ",".join(str(s.id) for s in sugestoes)  # V10 AUT-016
    for s in sugestoes:
        s.status, s.requisicao_id, s.motivo = "REQUISITADA", req.id, None
    evento(db, "REPOSICAO", filial.id, "Requisição gerada", f"Requisição de compra {req.numero}", filial_id=filial.id,
           usuario_id=usuario_id)
    db.flush()
    return req


# ==== Valorização e reavaliação (ERP-0079) ===============================================

def valorizacao(db: Session, produto_id: int, local_id: int) -> dict:
    """Custo médio oficial e métodos alternativos (PEPS por camadas e último custo de entrada) para comparação."""
    saldo = estoque.quantidade_fisica(db, produto_id, local_id)
    medio = estoque.custo_medio(db, produto_id, local_id)
    camadas: list[dict] = []
    ultimo = ZERO
    for k in db.scalars(select(Kardex).where(Kardex.produto_id == produto_id, Kardex.local_id == local_id,
                                             Kardex.estorno.is_(False)).order_by(Kardex.id)):
        if k.tipo == "E":
            camadas.append({"documento": k.historico, "data": k.data, "qtd": k.quantidade,
                            "custo_unitario": k.custo_unitario, "saldo": k.quantidade})
            ultimo = k.custo_unitario
        elif k.tipo == "S":
            restante = k.quantidade
            for c in camadas:
                if restante <= 0:
                    break
                usar = min(restante, c["saldo"])
                c["saldo"] -= usar
                restante -= usar
    abertas = [c for c in camadas if c["saldo"] > 0]
    peps = q(sum((c["saldo"] * c["custo_unitario"] for c in abertas), ZERO))
    return {"produto_id": produto_id, "local_id": local_id, "quantidade": saldo, "custo_medio": medio,
            "metodos": [{"metodo": "MEDIO_PONDERADO", "oficial": True, "valor": q(saldo * medio)},
                        {"metodo": "PEPS", "oficial": False, "valor": peps},
                        {"metodo": "ULTIMA_ENTRADA", "oficial": False, "valor": q(saldo * ultimo)}],
            "camadas": abertas}


def criar_reavaliacao(db: Session, filial: Filial, dados, usuario_id: int) -> Reavaliacao:
    wms.produto_valido(db, dados.produto_id, filial.coligada_id)
    local = wms.local_valido(db, dados.local_id, [filial.id])
    saldo = estoque.quantidade_fisica(db, dados.produto_id, local.id)
    if saldo <= 0:
        raise RegraNegocio("Sem saldo no local para reavaliar")
    anterior = estoque.custo_medio(db, dados.produto_id, local.id)
    if q(dados.custo_recalculado, 4) == anterior:
        raise RegraNegocio("Custo recalculado igual ao custo médio atual")
    if db.scalar(select(Reavaliacao.id).where(Reavaliacao.produto_id == dados.produto_id,
                                              Reavaliacao.local_id == local.id, Reavaliacao.status == "EM_APROVACAO")):
        raise RegraNegocio("Já existe reavaliação em aprovação para o produto no local")
    conta = wms.validar_conta(db, dados.conta_contrapartida_id, filial.coligada_id, "reavaliação")
    r = Reavaliacao(filial_id=filial.id, numero=proximo_numero(db, filial.id, "EST-REA"), produto_id=dados.produto_id,
                    local_id=local.id, quantidade=saldo, custo_medio_anterior=anterior,
                    custo_recalculado=q(dados.custo_recalculado, 4),
                    valor_diferenca=q(saldo * (q(dados.custo_recalculado, 4) - anterior)),
                    conta_contrapartida_id=conta, competencia=dados.competencia or date.today(), motivo=dados.motivo,
                    status="EM_APROVACAO", solicitante_id=usuario_id)
    db.add(r)
    db.flush()
    evento(db, "REAVALIACAO", r.id, "Em aprovação", dados.motivo, filial_id=filial.id, usuario_id=usuario_id)
    return r


def decidir_reavaliacao(db: Session, r: Reavaliacao, aprovar: bool, parecer: str | None,
                        usuario_id: int) -> Reavaliacao:
    if r.status != "EM_APROVACAO":
        raise RegraNegocio(f"Reavaliação {r.status.lower()} não está em aprovação")
    if r.solicitante_id == usuario_id:
        raise RegraNegocio("A reavaliação deve ser aprovada por outro usuário (segregação de funções)")
    r.aprovador_id, r.decidido_em, r.parecer = usuario_id, datetime.now(), parecer
    if not aprovar:
        if len((parecer or "").strip()) < 5:
            raise RegraNegocio("Informe o motivo da rejeição")
        r.status = "REJEITADA"
        evento(db, "REAVALIACAO", r.id, "Rejeitada", parecer, filial_id=r.filial_id, usuario_id=usuario_id)
        db.flush()
        return r
    quantidade, anterior, diferenca = estoque.reavaliar(
        db, produto_id=r.produto_id, local_id=r.local_id, data=r.competencia, custo_novo=r.custo_recalculado,
        historico=f"Reavaliação {r.numero}: {r.motivo}")
    r.quantidade, r.custo_medio_anterior, r.valor_diferenca = quantidade, anterior, diferenca
    param = nucleo.parametros(db, wms.coligada_da_filial(db, r.filial_id))
    contrapartida = r.conta_contrapartida_id or param.conta_reavaliacao_id
    if diferenca > 0:
        debito, credito = param.conta_estoque_id, contrapartida
    else:
        debito, credito = contrapartida, param.conta_estoque_id
    wms.contabilizar(db, filial_id=r.filial_id, data=r.competencia, historico=f"Reavaliação de estoque {r.numero}",
                     debito=debito, credito=credito, valor=diferenca, origem="EST_REAVALIACAO", origem_id=r.id)
    r.status = "APLICADA"
    evento(db, "REAVALIACAO", r.id, "Aplicada", f"Custo {anterior} → {r.custo_recalculado}; diferença {diferenca}",
           filial_id=r.filial_id, usuario_id=usuario_id)
    db.flush()
    return r


# ==== Painel de estoque (ERP-0063) =======================================================

def linhas_saldo(db: Session, filiais: list[int], local_id: int | None = None) -> list[dict]:
    st = select(SaldoEstoque).join(LocalEstoque).where(LocalEstoque.filial_id.in_(filiais))
    if local_id:
        st = st.where(SaldoEstoque.local_id == local_id)
    linhas = []
    for s in db.scalars(st).unique():
        reservado = nucleo.quantidade_reservada(db, s.produto_id, s.local_id)
        bloqueado = nucleo.quantidade_bloqueada(db, s.produto_id, s.local_id)
        linhas.append({"saldo": s, "reservado": reservado, "bloqueado": bloqueado,
                       "disponivel": s.quantidade - min(max(s.quantidade, ZERO), reservado + bloqueado)
                       if s.quantidade > 0 else s.quantidade})
    return linhas


def painel(db: Session, filiais: list[int], coligada_id: int) -> dict:
    hoje = date.today()
    param = nucleo.parametros(db, coligada_id)
    linhas = linhas_saldo(db, filiais)
    fisico = sum((l["saldo"].quantidade for l in linhas), ZERO)
    reservado = sum((l["reservado"] for l in linhas), ZERO)
    bloqueado = sum((l["bloqueado"] for l in linhas), ZERO)
    disponivel = sum((l["disponivel"] for l in linhas), ZERO)
    valor = q(sum((l["saldo"].quantidade * l["saldo"].custo_medio for l in linhas), ZERO))
    locais = [lid for lid in db.scalars(select(LocalEstoque.id).where(LocalEstoque.filial_id.in_(filiais)))]
    # valor há 30 dias = atual − movimento líquido (entradas − saídas ± reavaliações) do período
    liquido = ZERO
    for k in db.scalars(select(Kardex).where(Kardex.local_id.in_(locais), Kardex.data > hoje - timedelta(days=30))):
        liquido += k.valor if k.tipo in ("E", "R") else -k.valor
    valor_30 = q(valor - liquido)
    politicas = {(p.produto_id, p.local_id): p.estoque_minimo for p in db.scalars(
        select(ParametroReposicao).where(ParametroReposicao.filial_id.in_(filiais), ParametroReposicao.ativo.is_(True)))}
    abaixo = 0
    for l in linhas:
        s = l["saldo"]
        minimo = politicas.get((s.produto_id, s.local_id), s.produto.estoque_minimo)
        if minimo and l["disponivel"] < minimo:
            abaixo += 1
    limite = hoje + timedelta(days=param.dias_alerta_validade)
    vencendo = vencidos = 0
    for lote, qtd in db.execute(select(Lote, func.sum(Posicao.quantidade)).join(Posicao, Posicao.lote_id == Lote.id)
                                .where(Posicao.local_id.in_(locais), Posicao.quantidade > 0,
                                       Lote.data_validade.is_not(None)).group_by(Lote.id)):
        if lote.data_validade < hoje:
            vencidos += 1
        elif lote.data_validade <= limite:
            vencendo += 1
    inventarios = list(db.scalars(select(Inventario).where(
        Inventario.filial_id.in_(filiais), Inventario.status.in_(("CONTADO", "AJUSTADO")),
        Inventario.data >= hoje - timedelta(days=90))))
    acuracidade = q(sum((i.acuracidade or ZERO for i in inventarios), ZERO) / len(inventarios), 2) \
        if inventarios else None
    transito = q(sum((t.valor_transito for t in db.scalars(select(Transferencia).where(
        Transferencia.status == "EM_TRANSITO", (Transferencia.filial_origem_id.in_(filiais))
        | (Transferencia.filial_destino_id.in_(filiais))))), ZERO))
    expirando = db.scalar(select(func.count()).select_from(ReservaItem).join(Reserva).where(
        Reserva.filial_id.in_(filiais), Reserva.status == "ATIVA", ReservaItem.status == "ATIVA",
        ReservaItem.data_expiracao <= hoje + timedelta(days=1))) or 0
    pend = {
        "separacoes": db.scalar(select(func.count()).select_from(Separacao).where(
            Separacao.filial_id.in_(filiais), Separacao.status.in_(("ABERTA", "EM_SEPARACAO")))) or 0,
        "expedicoes": db.scalar(select(func.count()).select_from(Expedicao).where(
            Expedicao.filial_id.in_(filiais), Expedicao.status.in_(("EM_PACKING", "FECHADA")))) or 0,
        "inspecoes": db.scalar(select(func.count()).select_from(Inspecao).where(
            Inspecao.filial_id.in_(filiais), Inspecao.status.in_(("PENDENTE", "EM_ANALISE")))) or 0,
        "ajustes": db.scalar(select(func.count()).select_from(AjusteInventario).where(
            AjusteInventario.filial_id.in_(filiais), AjusteInventario.status == "EM_APROVACAO")) or 0,
    }
    kpis = [
        {"indicador": "Valor do estoque", "quantidade": valor, "comparativo": valor_30,
         "texto": "há 30 dias"},
        {"indicador": "Saldo físico", "quantidade": fisico, "comparativo": None, "texto": "unidades"},
        {"indicador": "Saldo disponível", "quantidade": disponivel, "comparativo": fisico, "texto": "do físico"},
        {"indicador": "Saldo reservado", "quantidade": reservado, "comparativo": None,
         "texto": f"{expirando} item(ns) expirando até amanhã"},
        {"indicador": "Saldo bloqueado (quarentena/vencido)", "quantidade": bloqueado, "comparativo": None, "texto": ""},
        {"indicador": "Em trânsito (valor)", "quantidade": transito, "comparativo": None, "texto": "transferências"},
        {"indicador": "Itens abaixo do mínimo", "quantidade": abaixo, "comparativo": None, "texto": ""},
        {"indicador": "Lotes vencendo", "quantidade": vencendo, "comparativo": vencidos,
         "texto": f"em {param.dias_alerta_validade} dias / vencidos"},
        {"indicador": "Acuracidade de inventário (%)", "quantidade": acuracidade, "comparativo": None,
         "texto": f"{len(inventarios)} inventário(s) em 90 dias"},
    ]
    return {"saldo_fisico": fisico, "saldo_disponivel": disponivel, "saldo_reservado": reservado,
            "saldo_bloqueado": bloqueado, "valor_estoque": valor, "valor_30_dias": valor_30, "em_transito": transito,
            "itens_abaixo_minimo": abaixo, "itens_vencendo": vencendo, "lotes_vencidos": vencidos,
            "acuracidade_inventario": acuracidade, "pendencias": pend, "kpis": kpis}
