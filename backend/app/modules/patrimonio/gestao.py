"""Regras da gestão patrimonial (Atlas ERP-0220 a ERP-0231).

Funções sem commit (a rota confirma). Regras levantam `RegraNegocio` (HTTP 422). Contábil por
`contabil.service.lancar`, títulos por `financeiro.service.criar_titulo` e estoque por `estoque.service` —
nunca escrevendo nas tabelas desses módulos.
"""
import hashlib
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, dividir, q, ultimo_dia_mes
from app.modules.cadastros.models import Parceiro
from app.modules.contabil import service as contabil
from app.modules.contabil.models import CentroCusto, PlanoConta
from app.modules.contabil.service import PartidaDados
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero
from app.modules.patrimonio import service as dep
from app.modules.patrimonio.models import Bem, Depreciacao, GrupoPatrimonial
from app.modules.patrimonio.models_gestao import (
    AceiteTransferencia, AjustePatrimonial, ApontamentoUso, Aquisicao, BaixaPatrimonial, BemInfo, CoberturaSeguro,
    CustoAquisicao, EventoPatrimonio, HistoricoValor, InventarioPatrimonial, ItemInventarioPatrimonial, ManutencaoBem,
    ParametroPatrimonio, PlanoDepreciacao, Seguro, ServicoManutencao, TransferenciaBem, ItemTransferenciaBem,
)

ORIG_AQUISICAO, ORIG_OBRA, ORIG_AJUSTE, ORIG_ALIENACAO, ORIG_SEGURO = (
    "PAT_AQUISICAO", "PAT_OBRA_CUSTO", "PAT_AJUSTE", "PAT_ALIENACAO", "PAT_SEGURO")


# ==== apoio ============================================================================

def evento(db: Session, tipo: str, id_: int, acao: str, descricao: str, filial_id: int | None = None,
           usuario_id: int | None = None) -> None:
    db.add(EventoPatrimonio(documento_tipo=tipo, documento_id=id_, acao=acao[:40], descricao=descricao[:500],
                            filial_id=filial_id, usuario_id=usuario_id or db.info.get("usuario_id")))


def coligada_da_filial(db: Session, filial_id: int) -> int:
    return db.get(Filial, filial_id).coligada_id


def parametros(db: Session, coligada_id: int) -> ParametroPatrimonio:
    p = db.get(ParametroPatrimonio, coligada_id)
    if p is None:
        p = ParametroPatrimonio(coligada_id=coligada_id, dias_alerta_seguro=30, exige_segregacao=True)
        db.add(p)
        db.flush()
    return p


def _conta_valida(db: Session, conta_id: int | None, coligada_id: int, rotulo: str) -> int | None:
    if conta_id is None:
        return None
    c = db.get(PlanoConta, conta_id)
    if c is None or c.coligada_id != coligada_id or not c.ativo:
        raise RegraNegocio(f"{rotulo}: conta contábil não encontrada na coligada")
    if c.tipo != "ANALITICA":
        raise RegraNegocio(f"{rotulo}: a conta {c.codigo} é sintética")
    return c.id


def salvar_parametros(db: Session, coligada_id: int, dados) -> ParametroPatrimonio:
    p = parametros(db, coligada_id)
    for campo, valor in dados.model_dump().items():
        if campo.startswith("conta_"):
            valor = _conta_valida(db, valor, coligada_id, campo.removeprefix("conta_").removesuffix("_id"))
        setattr(p, campo, valor)
    db.flush()
    return p


def _segregar(db: Session, coligada_id: int, solicitante_id: int | None, usuario_id: int, rotulo: str) -> None:
    if parametros(db, coligada_id).exige_segregacao and solicitante_id == usuario_id:
        raise RegraNegocio(f"{rotulo}: a aprovação deve ser feita por usuário diferente do solicitante")


def _centro_custo(db: Session, cc_id: int | None, coligada_id: int) -> int | None:
    if cc_id is None:
        return None
    cc = db.get(CentroCusto, cc_id)
    if cc is None or cc.coligada_id != coligada_id or not cc.ativo:
        raise RegraNegocio("Centro de custo não encontrado, inativo ou de outra coligada")
    return cc.id


def _parceiro(db: Session, parceiro_id: int | None, coligada_id: int, rotulo: str) -> int | None:
    if parceiro_id is None:
        return None
    p = db.get(Parceiro, parceiro_id)
    if p is None or p.coligada_id not in (None, coligada_id):
        raise RegraNegocio(f"{rotulo} não encontrado")
    return p.id


def bem_info(db: Session, bem: Bem) -> BemInfo:
    info = db.get(BemInfo, bem.id)
    if info is None:
        info = BemInfo(bem_id=bem.id, situacao_uso="EM_USO")
        db.add(info)
        db.flush()
    return info


def situacao_uso_manutencao(db: Session, bem_id: int, em_manutencao: bool, anterior: str | None = None,
                            referencia: str = "") -> str | None:
    """Para o módulo de manutenção (OS do equipamento ligado ao bem): põe o bem em manutenção e devolve a situação
    de uso anterior, ou devolve ao bem a situação `anterior` no fim da OS."""
    bem = db.get(Bem, bem_id)
    if bem is None:
        return None
    info = bem_info(db, bem)
    previa = info.situacao_uso
    info.situacao_uso = "EM_MANUTENCAO" if em_manutencao else (anterior if anterior and anterior != "EM_MANUTENCAO"
                                                               else "EM_USO")
    evento(db, "BEM", bem.id, "Em manutenção" if em_manutencao else "Manutenção concluída", referencia,
           bem.filial_id)
    return previa


def salvar_info(db: Session, bem: Bem, dados) -> BemInfo:
    info = bem_info(db, bem)
    for campo, valor in dados.model_dump().items():
        setattr(info, campo, valor)
    db.flush()
    return info


def bem_valido(db: Session, bem_id: int, filiais: list[int], ativo: bool = True) -> Bem:
    bem = db.get(Bem, bem_id)
    if bem is None or bem.filial_id not in filiais:
        raise RegraNegocio("Bem não encontrado nas filiais permitidas")
    if ativo and bem.status != "ATIVO":
        raise RegraNegocio(f"Bem {bem.plaqueta} está baixado")
    return bem


def _ultima_competencia(db: Session, filial_id: int) -> date | None:
    ultimo = dep.ultimo_calculo(db, filial_id)
    return ultimo_dia_mes(ultimo.ano, ultimo.mes) if ultimo else None


def _historico(db: Session, bem: Bem, data: date, tipo: str, delta: Decimal, origem: str, origem_id: int,
               conta_id: int | None = None, documento: str | None = None) -> None:
    db.add(HistoricoValor(bem_id=bem.id, data=data, tipo=tipo, delta=q(delta), conta_id=conta_id,
                          documento=documento, origem=origem, origem_id=origem_id,
                          usuario_id=db.info.get("usuario_id")))


def resumo_bem(db: Session, bem: Bem, ate: date | None = None) -> dict:
    bruto = dep.valor_bruto(db, bem, ate)
    acumulada = dep.depreciacao_acumulada(db, bem.id, ate)
    info = db.get(BemInfo, bem.id)
    return {"valor_bruto": bruto, "depreciacao_acumulada": acumulada, "valor_contabil": q(bruto - acumulada),
            "valor_residual": dep.residual(db, bem), "responsavel": info.responsavel if info else None,
            "situacao_uso": info.situacao_uso if info else "EM_USO"}


# ==== aquisição e incorporação (ERP-0222) ================================================

def plaquetas(aq: Aquisicao) -> list[str]:
    if aq.quantidade == 1:
        return [aq.plaqueta]
    return [f"{aq.plaqueta}-{i:03d}" for i in range(1, aq.quantidade + 1)]


def custos_da_nota(item) -> list[dict]:
    """Custos incorporados sugeridos a partir do item da nota de entrada.

    O ICMS vem por dentro do valor do item: o que foi creditado (e o PIS/COFINS creditados) sai da mercadoria e
    aparece como tributo recuperável, fora do custo; o ICMS sem crédito fica na mercadoria. IPI e ICMS-ST, por fora,
    entram como tributo não recuperável."""
    pis_cofins = item.valor_pis + item.valor_cofins if item.credito_pis_cofins else ZERO
    linhas = [("MERCADORIA", item.valor_bruto - item.valor_desconto - item.credito_icms - pis_cofins, True,
               "valor do item menos desconto e tributos creditados"),
              ("FRETE", item.valor_frete, True, "frete capitalizável"),
              ("SEGURO", item.valor_seguro, True, None), ("OUTROS", item.valor_outras, True, "outras despesas"),
              ("IMPOSTO_NAO_RECUPERAVEL", item.valor_ipi, True, "IPI"),
              ("IMPOSTO_NAO_RECUPERAVEL", item.valor_icms_st, True, "ICMS-ST"),
              ("IMPOSTO_RECUPERAVEL", item.credito_icms, False, "ICMS creditado"),
              ("IMPOSTO_RECUPERAVEL", pis_cofins, False, "PIS/COFINS creditados")]
    return [{"tipo": t, "valor": q(v), "elegivel": e, "observacao": o} for t, v, e, o in linhas if v and q(v) > 0]


def _item_da_nota(db: Session, item_id: int, filial_id: int, aq_id: int | None):
    from app.modules.movimentos.models import Movimento, MovimentoItem
    item = db.get(MovimentoItem, item_id)
    mov = db.get(Movimento, item.movimento_id) if item else None
    if mov is None or mov.filial_id != filial_id:
        raise RegraNegocio("Item da nota fiscal não encontrado na filial")
    if mov.tipo.classe != "COMPRA" or mov.tipo.efeito_fiscal != "ENTRADA":
        raise RegraNegocio("A aquisição pela nota exige uma nota fiscal de entrada de compra")
    if mov.status != "CONCLUIDO":
        raise RegraNegocio(f"Nota fiscal {mov.numero} não está concluída ({mov.status.lower()})")
    usado = db.scalar(select(func.count()).select_from(Aquisicao).where(
        Aquisicao.movimento_item_id == item_id, Aquisicao.status.notin_(("CANCELADA", "ESTORNADA")),
        Aquisicao.id != (aq_id or 0)))
    if usado:
        raise RegraNegocio(f"O item {item.item} da nota {mov.numero} já foi incorporado ao patrimônio")
    return mov, item


def notas_disponiveis(db: Session, filiais: list[int]) -> list[dict]:
    """Itens de notas de entrada concluídas que ainda não viraram bem."""
    from app.modules.movimentos.models import Movimento, MovimentoItem, TipoMovimento
    usados = set(db.scalars(select(Aquisicao.movimento_item_id).where(
        Aquisicao.movimento_item_id.is_not(None), Aquisicao.status.notin_(("CANCELADA", "ESTORNADA")))))
    st = (select(MovimentoItem, Movimento).join(Movimento, Movimento.id == MovimentoItem.movimento_id)
          .join(TipoMovimento, TipoMovimento.id == Movimento.tipo_id)
          .where(Movimento.filial_id.in_(filiais), Movimento.status == "CONCLUIDO", TipoMovimento.classe == "COMPRA",
                 TipoMovimento.efeito_fiscal == "ENTRADA").order_by(Movimento.data_emissao.desc()).limit(300))
    linhas = []
    for item, mov in db.execute(st):
        if item.id in usados:
            continue
        custos = custos_da_nota(item)
        linhas.append({"movimento_item_id": item.id, "movimento_id": mov.id, "nota_fiscal": str(mov.numero or ""),
                       "data": mov.data_entrada_saida, "fornecedor_id": mov.parceiro_id,
                       "fornecedor": mov.parceiro.nome if mov.parceiro else None, "item": item.item,
                       "produto_id": item.produto_id, "produto": f"{item.produto.codigo} - {item.produto.descricao}"
                       if getattr(item, "produto", None) else None, "quantidade": item.quantidade,
                       "custo_elegivel": q(sum((c["valor"] for c in custos if c["elegivel"]), ZERO)), "custos": custos})
    return linhas


def custo_elegivel(aq: Aquisicao) -> Decimal:
    return q(sum((c.valor for c in aq.custos if c.elegivel), ZERO))


def totais_aquisicao(aq: Aquisicao) -> dict:
    return {"custo_aquisicao": custo_elegivel(aq),
            "frete_capitalizavel": q(sum((c.valor for c in aq.custos if c.tipo == "FRETE" and c.elegivel), ZERO)),
            "impostos_nao_recuperaveis": q(sum((c.valor for c in aq.custos
                                                if c.tipo == "IMPOSTO_NAO_RECUPERAVEL" and c.elegivel), ZERO)),
            "custos_nao_elegiveis": q(sum((c.valor for c in aq.custos if not c.elegivel), ZERO))}


def _validar_plaquetas(db: Session, aq: Aquisicao) -> None:
    existentes = list(db.scalars(select(Bem.plaqueta).where(Bem.plaqueta.in_(plaquetas(aq)))))
    if existentes:
        raise RegraNegocio(f"Plaqueta já cadastrada: {', '.join(existentes[:5])}")


def salvar_aquisicao(db: Session, filial: Filial, dados, usuario_id: int, aq: Aquisicao | None = None) -> Aquisicao:
    if aq is not None and aq.status not in ("RASCUNHO", "EM_ANDAMENTO"):
        raise RegraNegocio(f"Aquisição {aq.status.lower().replace('_', ' ')} não pode ser alterada")
    if aq is not None and aq.tipo != dados.tipo:
        raise RegraNegocio("O tipo da aquisição não pode ser trocado")
    coligada_id = filial.coligada_id
    grupo = db.get(GrupoPatrimonial, dados.grupo_id)
    if grupo is None or grupo.coligada_id != coligada_id:
        raise RegraNegocio("Grupo patrimonial não encontrado na coligada")
    if dados.conta_patrimonial_id and grupo.conta_ativo_id and dados.conta_patrimonial_id != grupo.conta_ativo_id:
        raise RegraNegocio("A conta patrimonial deve ser a conta do ativo do grupo patrimonial")
    if dados.data_incorporacao > date.today():
        raise RegraNegocio("Data de incorporação futura")
    novo = aq is None
    if novo:
        aq = Aquisicao(filial_id=filial.id, numero=proximo_numero(db, filial.id, "PAT-AQU"), tipo=dados.tipo,
                       status="EM_ANDAMENTO" if dados.tipo == "OBRA" else "RASCUNHO", solicitante_id=usuario_id,
                       descricao=dados.descricao, plaqueta=dados.plaqueta, grupo_id=grupo.id,
                       data_incorporacao=dados.data_incorporacao)
        db.add(aq)
    campos = dados.model_dump(exclude={"custos", "tipo"})
    for campo, valor in campos.items():
        setattr(aq, campo, valor)
    aq.plaqueta = dados.plaqueta.strip().upper()
    aq.conta_patrimonial_id = grupo.conta_ativo_id or _conta_valida(db, dados.conta_patrimonial_id, coligada_id,
                                                                    "Conta patrimonial")
    aq.centro_custo_id = _centro_custo(db, dados.centro_custo_id, coligada_id)
    aq.fornecedor_id = _parceiro(db, dados.fornecedor_id, coligada_id, "Fornecedor")
    if dados.tipo == "NOTA":
        if not dados.movimento_item_id:
            raise RegraNegocio("Aquisição pela nota: selecione o item da nota fiscal de entrada")
        mov, item = _item_da_nota(db, dados.movimento_item_id, filial.id, None if novo else aq.id)
        if dados.data_incorporacao < mov.data_entrada_saida:
            raise RegraNegocio("Data de incorporação anterior à entrada da nota fiscal")
        if aq.quantidade > item.quantidade:
            raise RegraNegocio(f"Quantidade maior que a do item da nota ({q(item.quantidade, 4).normalize()})")
        aq.movimento_id, aq.nota_fiscal, aq.fornecedor_id = mov.id, str(mov.numero or ""), mov.parceiro_id
        if dados.gerar_titulo:
            raise RegraNegocio("A nota fiscal de entrada já gerou o título a pagar")
        if dados.baixar_estoque:
            if mov.tipo.efeito_estoque != "ENTRADA":
                raise RegraNegocio("A nota não movimentou estoque; desmarque a baixa do estoque")
            aq.local_id = dados.local_id or mov.local_id
            if aq.local_id is None:
                raise RegraNegocio("Informe o local de estoque de onde o item sai")
        fator = Decimal(aq.quantidade) / item.quantidade  # parte do item que vira bem
        custos = dados.custos or [type("C", (), {**c, "valor": q(c["valor"] * fator), "documento": f"NF {mov.numero}",
                                                 "data": mov.data_entrada_saida}) for c in custos_da_nota(item)]
    else:
        aq.movimento_id = aq.movimento_item_id = None
        if dados.baixar_estoque:
            raise RegraNegocio("Baixa de estoque só se aplica à aquisição pela nota")
        if dados.tipo == "AVULSA":
            if not aq.fornecedor_id or not dados.nota_fiscal:
                raise RegraNegocio("Aquisição avulsa: informe o fornecedor e o documento fiscal de origem")
            if not dados.custos:
                raise RegraNegocio("Informe os custos incorporados")
        elif dados.gerar_titulo:
            raise RegraNegocio("Na obra, os custos chegam pelas notas e lançamentos de cada etapa; não gera título")
        custos = dados.custos
    if dados.tipo != "OBRA" or novo:
        lancados = [c for c in aq.custos if c.lancado]
        if lancados:
            raise RegraNegocio("Custos já levados a obras em andamento não podem ser regravados")
        aq.custos.clear()
        for c in custos:
            aq.custos.append(CustoAquisicao(tipo=c.tipo, documento=c.documento, data=c.data, valor=q(c.valor),
                                            elegivel=c.elegivel, observacao=c.observacao))
    _validar_plaquetas(db, aq)
    db.flush()
    evento(db, "AQUISICAO", aq.id, "Criada" if novo else "Alterada",
           f"Aquisição {aq.numero} ({aq.tipo}) - {aq.descricao}", aq.filial_id, usuario_id)
    return aq


def lancar_custo_obra(db: Session, aq: Aquisicao, dados, usuario_id: int) -> Aquisicao:
    if aq.tipo != "OBRA":
        raise RegraNegocio("Lançamento de custo é da incorporação por obra")
    if aq.status != "EM_ANDAMENTO":
        raise RegraNegocio(f"Obra {aq.status.lower().replace('_', ' ')} não recebe custos")
    if dados.data and dados.data > date.today():
        raise RegraNegocio("Data do custo futura")
    coligada_id = coligada_da_filial(db, aq.filial_id)
    custo = CustoAquisicao(tipo=dados.tipo, documento=dados.documento, data=dados.data or date.today(),
                           valor=q(dados.valor), elegivel=dados.elegivel, observacao=dados.observacao)
    aq.custos.append(custo)
    db.flush()
    p = parametros(db, coligada_id)
    if custo.elegivel and aq.conta_patrimonial_id:
        if not (p.conta_obras_andamento_id and p.conta_contrapartida_aquisicao_id):
            raise RegraNegocio("Configure as contas de obras em andamento e de contrapartida nos parâmetros do patrimônio")
        contabil.lancar(db, filial_id=aq.filial_id, data=custo.data, origem=ORIG_OBRA, origem_id=custo.id,
                        historico=f"Obra {aq.numero} - {custo.tipo.lower()} {custo.documento}",
                        partidas=[PartidaDados(p.conta_obras_andamento_id, "D", custo.valor, aq.centro_custo_id),
                                  PartidaDados(p.conta_contrapartida_aquisicao_id, "C", custo.valor)])
        custo.lancado = True
    evento(db, "AQUISICAO", aq.id, "Custo lançado", f"{custo.tipo} {custo.documento} {custo.valor}"
           + ("" if custo.elegivel else " (não capitalizável)"), aq.filial_id, usuario_id)
    db.flush()
    return aq


def enviar_aquisicao(db: Session, aq: Aquisicao, usuario_id: int) -> Aquisicao:
    if aq.status not in ("RASCUNHO", "EM_ANDAMENTO"):
        raise RegraNegocio(f"Aquisição {aq.status.lower().replace('_', ' ')} não pode ir para aprovação")
    total = custo_elegivel(aq)
    if total <= 0:
        raise RegraNegocio("Sem custo capitalizável: informe os custos incorporados")
    if aq.valor_residual >= total:
        raise RegraNegocio("Valor residual deve ser menor que o custo de aquisição")
    _validar_plaquetas(db, aq)
    aq.status = "EM_APROVACAO"
    evento(db, "AQUISICAO", aq.id, "Enviada para aprovação", f"Custo de aquisição {total}", aq.filial_id, usuario_id)
    db.flush()
    return aq


def rejeitar_aquisicao(db: Session, aq: Aquisicao, motivo: str, usuario_id: int) -> Aquisicao:
    if aq.status != "EM_APROVACAO":
        raise RegraNegocio("Só a aquisição em aprovação pode ser rejeitada")
    aq.status, aq.motivo = ("EM_ANDAMENTO" if aq.tipo == "OBRA" else "RASCUNHO"), motivo
    evento(db, "AQUISICAO", aq.id, "Rejeitada", motivo, aq.filial_id, usuario_id)
    db.flush()
    return aq


def cancelar_aquisicao(db: Session, aq: Aquisicao, motivo: str, usuario_id: int) -> Aquisicao:
    if aq.status not in ("RASCUNHO", "EM_ANDAMENTO", "EM_APROVACAO"):
        raise RegraNegocio(f"Aquisição {aq.status.lower()} não pode ser cancelada")
    for c in aq.custos:
        if c.lancado:
            contabil.estornar_origem(db, ORIG_OBRA, c.id)
            c.lancado = False
    aq.status, aq.motivo = "CANCELADA", motivo
    evento(db, "AQUISICAO", aq.id, "Cancelada", motivo, aq.filial_id, usuario_id)
    db.flush()
    return aq


def bens_da_aquisicao(db: Session, aq: Aquisicao) -> list[Bem]:
    ids = db.scalars(select(HistoricoValor.bem_id).where(HistoricoValor.origem == ORIG_AQUISICAO,
                                                         HistoricoValor.origem_id == aq.id,
                                                         HistoricoValor.tipo == "AQUISICAO"))
    return [b for i in ids if (b := db.get(Bem, i)) is not None]


def aprovar_aquisicao(db: Session, aq: Aquisicao, usuario_id: int) -> Aquisicao:
    if aq.status != "EM_APROVACAO":
        raise RegraNegocio("Só a aquisição em aprovação pode ser aprovada")
    coligada_id = coligada_da_filial(db, aq.filial_id)
    _segregar(db, coligada_id, aq.solicitante_id, usuario_id, "Aquisição")
    _validar_plaquetas(db, aq)
    total = custo_elegivel(aq)
    p = parametros(db, coligada_id)
    # contrapartida: obra → obras em andamento; avulsa com título → fornecedores; nota/avulsa → parâmetro
    if aq.tipo == "OBRA":
        credito = p.conta_obras_andamento_id
        if any(c.elegivel and not c.lancado for c in aq.custos):
            raise RegraNegocio("Há custos da obra não levados a obras em andamento")
    elif aq.gerar_titulo:
        credito = contabil.conta_parametro(db, coligada_id, "FORNECEDORES")
    else:
        credito = p.conta_contrapartida_aquisicao_id
    if aq.conta_patrimonial_id and not credito:
        raise RegraNegocio("Configure a conta de contrapartida da aquisição nos parâmetros do patrimônio")
    valores = dividir(total, aq.quantidade)
    residuais = dividir(aq.valor_residual, aq.quantidade) if aq.valor_residual else [ZERO] * aq.quantidade
    documento = f"NF {aq.nota_fiscal}" if aq.nota_fiscal else f"Obra {aq.numero}"
    for plaqueta, valor, residual in zip(plaquetas(aq), valores, residuais):
        bem = Bem(filial_id=aq.filial_id, plaqueta=plaqueta, descricao=aq.descricao, grupo_id=aq.grupo_id,
                  data_aquisicao=aq.data_incorporacao,
                  data_inicio_depreciacao=aq.data_inicio_depreciacao or aq.data_incorporacao, valor_aquisicao=valor,
                  valor_residual=residual, fornecedor_id=aq.fornecedor_id, numero_nota=aq.nota_fiscal,
                  centro_custo_id=aq.centro_custo_id, localizacao=aq.localizacao, status="ATIVO")
        db.add(bem)
        db.flush()
        db.add(BemInfo(bem_id=bem.id, responsavel=aq.responsavel, situacao_uso="EM_USO"))
        _historico(db, bem, aq.data_incorporacao, "AQUISICAO", valor, ORIG_AQUISICAO, aq.id, aq.conta_patrimonial_id,
                   documento)
    if aq.conta_patrimonial_id:
        contabil.lancar(db, filial_id=aq.filial_id, data=aq.data_incorporacao, origem=ORIG_AQUISICAO, origem_id=aq.id,
                        historico=f"Incorporação {aq.numero} - {aq.descricao} ({documento})",
                        partidas=[PartidaDados(aq.conta_patrimonial_id, "D", total, aq.centro_custo_id),
                                  PartidaDados(credito, "C", total)])
    if aq.tipo == "NOTA" and aq.baixar_estoque:
        from app.modules.cadastros.models import Produto
        from app.modules.estoque import service as estoque
        from app.modules.movimentos.models import MovimentoItem
        item = db.get(MovimentoItem, aq.movimento_item_id)
        k = estoque.saida(db, produto=db.get(Produto, item.produto_id), local_id=aq.local_id,
                          data=aq.data_incorporacao, quantidade=Decimal(aq.quantidade),
                          historico=f"Incorporação ao patrimônio {aq.numero} ({documento})")
        aq.custo_estoque_unitario = k.custo_unitario
    from app.modules.modulos_empresa import service as modulos  # claude-2 — financeiro desligado: sem título
    if aq.gerar_titulo and modulos.ativo(db, aq.filial_id, "FINANCEIRO"):  # claude-2
        from app.modules.financeiro import service as financeiro
        from app.modules.financeiro.schemas import TituloIn
        t = financeiro.criar_titulo(db, aq.filial_id, TituloIn(
            tipo="PAGAR", prefixo="PAT", numero=f"AQ{aq.numero}", parceiro_id=aq.fornecedor_id,
            centro_custo_id=aq.centro_custo_id, emissao=aq.data_incorporacao,
            vencimento=max(aq.vencimento, aq.data_incorporacao), valor=total,
            historico=f"Aquisição patrimonial {aq.numero} - {aq.descricao}"[:200]),
            origem=ORIG_AQUISICAO, contabilizar=False)
        t.origem_id = aq.id
        aq.titulo_id = t.id
    aq.status, aq.aprovador_id, aq.aprovado_em = "INCORPORADA", usuario_id, datetime.now()
    evento(db, "AQUISICAO", aq.id, "Incorporada", f"{aq.quantidade} bem(ns), custo {total}", aq.filial_id, usuario_id)
    db.flush()
    return aq


def _bem_movimentado(db: Session, bem: Bem) -> str | None:
    if bem.status != "ATIVO":
        return "baixado"
    if db.scalar(select(func.count()).select_from(Depreciacao).where(Depreciacao.bem_id == bem.id)):
        return "com depreciação calculada"
    checks = [(HistoricoValor, HistoricoValor.tipo != "AQUISICAO"), (ItemTransferenciaBem, None),
              (AjustePatrimonial, None), (BaixaPatrimonial, None), (CoberturaSeguro, None), (PlanoDepreciacao, None),
              (ItemInventarioPatrimonial, None), (ManutencaoBem, None)]
    for modelo, extra in checks:
        st = select(func.count()).select_from(modelo).where(modelo.bem_id == bem.id)
        if extra is not None:
            st = st.where(extra)
        if db.scalar(st):
            return f"com {modelo.__tablename__.removeprefix('pat_').replace('_', ' ')}"
    from app.modules.patrimonio import integracoes
    return integracoes.uso_externo(db, bem.id)


def estornar_aquisicao(db: Session, aq: Aquisicao, motivo: str, usuario_id: int) -> Aquisicao:
    if aq.status != "INCORPORADA":
        raise RegraNegocio("Só a aquisição incorporada pode ser estornada")
    bens = bens_da_aquisicao(db, aq)
    for bem in bens:
        uso = _bem_movimentado(db, bem)
        if uso:
            raise RegraNegocio(f"Bem {bem.plaqueta} já movimentado ({uso}); faça a baixa em vez do estorno")
    if aq.titulo_id:
        from app.modules.financeiro import service as financeiro
        financeiro.cancelar_titulos_da_origem(db, ORIG_AQUISICAO, aq.id)
    contabil.estornar_origem(db, ORIG_AQUISICAO, aq.id, date.today())
    if aq.tipo == "NOTA" and aq.baixar_estoque and aq.custo_estoque_unitario is not None:
        from app.modules.cadastros.models import Produto
        from app.modules.estoque import service as estoque
        from app.modules.movimentos.models import MovimentoItem
        item = db.get(MovimentoItem, aq.movimento_item_id)
        estoque.entrada(db, produto=db.get(Produto, item.produto_id), local_id=aq.local_id, data=date.today(),
                        quantidade=Decimal(aq.quantidade), custo_unitario=aq.custo_estoque_unitario,
                        historico=f"Estorno da incorporação {aq.numero}")
    for bem in bens:
        db.delete(bem)
    aq.status = "EM_ANDAMENTO" if aq.tipo == "OBRA" else "ESTORNADA"
    aq.motivo, aq.titulo_id = motivo, None
    evento(db, "AQUISICAO", aq.id, "Estornada", motivo, aq.filial_id, usuario_id)
    db.flush()
    return aq


# ==== plano de depreciação, amortização e exaustão (ERP-0223) =============================

def salvar_plano(db: Session, filiais: list[int], dados, plano: PlanoDepreciacao | None = None) -> PlanoDepreciacao:
    bem = bem_valido(db, dados.bem_id, filiais)
    coligada_id = coligada_da_filial(db, bem.filial_id)
    if plano is None and db.scalar(select(PlanoDepreciacao).where(PlanoDepreciacao.bem_id == bem.id)):
        raise RegraNegocio(f"O bem {bem.plaqueta} já tem plano; altere o existente")
    if plano is not None and plano.bem_id != bem.id:
        raise RegraNegocio("O bem do plano não pode ser trocado")
    if dados.data_inicio < bem.data_aquisicao:
        raise RegraNegocio("Início do plano anterior à aquisição do bem")
    bruto = dep.valor_bruto(db, bem)
    if dados.valor_residual >= bruto:
        raise RegraNegocio("Valor residual deve ser menor que o valor do bem")
    if dados.natureza == "EXAUSTAO" and dados.metodo == "SOMA_DIGITOS":
        raise RegraNegocio("Exaustão usa o método linear ou por unidades extraídas")
    depreciado = db.scalar(select(func.count()).select_from(Depreciacao).where(Depreciacao.bem_id == bem.id))
    if plano is not None and depreciado:
        for campo in ("natureza", "metodo", "data_inicio", "periodicidade", "vida_util_meses", "valor_residual"):
            if getattr(dados, campo) != getattr(plano, campo):
                raise RegraNegocio(f"Plano com depreciação calculada: '{campo}' só muda por ajuste "
                                   "(revisão de vida útil ou de residual)")
    if plano is None:
        plano = PlanoDepreciacao(bem_id=bem.id, status="ATIVO", data_inicio=dados.data_inicio,
                                 vida_util_meses=dados.vida_util_meses)
        db.add(plano)
    for campo, valor in dados.model_dump().items():
        setattr(plano, campo, valor)
    plano.conta_despesa_id = _conta_valida(db, dados.conta_despesa_id, coligada_id, "Conta de despesa")
    plano.conta_acumulada_id = _conta_valida(db, dados.conta_acumulada_id, coligada_id, "Conta acumulada")
    db.flush()
    return plano


def encerrar_plano(db: Session, plano: PlanoDepreciacao, motivo: str) -> PlanoDepreciacao:
    if plano.status != "ATIVO":
        raise RegraNegocio("Plano já encerrado")
    plano.status, plano.observacao = "ENCERRADO", motivo
    db.flush()
    return plano


def apontar_uso(db: Session, plano: PlanoDepreciacao, dados) -> ApontamentoUso:
    if plano.metodo != "UNIDADES":
        raise RegraNegocio("Apontamento de unidades só vale para o método por unidades (exaustão/uso)")
    bem = db.get(Bem, plano.bem_id)
    ultimo = dep.ultimo_calculo(db, bem.filial_id)
    if ultimo and (ultimo.ano, ultimo.mes) >= (dados.ano, dados.mes):
        raise RegraNegocio(f"Competência {dados.mes:02d}/{dados.ano} já calculada")
    ap = db.scalar(select(ApontamentoUso).where(ApontamentoUso.bem_id == bem.id, ApontamentoUso.ano == dados.ano,
                                                ApontamentoUso.mes == dados.mes))
    outros = Decimal(db.scalar(select(func.coalesce(func.sum(ApontamentoUso.unidades), 0)).where(
        ApontamentoUso.bem_id == bem.id, ApontamentoUso.id != (ap.id if ap else 0))))
    if outros + dados.unidades > plano.unidades_totais:
        raise RegraNegocio(f"Unidades apontadas ({q(outros + dados.unidades, 4).normalize()}) passam do total "
                           f"estimado ({q(plano.unidades_totais, 4).normalize()})")
    if ap is None:
        ap = ApontamentoUso(bem_id=bem.id, ano=dados.ano, mes=dados.mes, unidades=dados.unidades)
        db.add(ap)
    ap.unidades = dados.unidades
    db.flush()
    return ap


# ==== transferência patrimonial (ERP-0225) ===============================================

def salvar_transferencia(db: Session, filial: Filial, filiais: list[int], dados, usuario_id: int,
                         t: TransferenciaBem | None = None) -> TransferenciaBem:
    if t is not None and t.status != "RASCUNHO":
        raise RegraNegocio(f"Transferência {t.status.lower()} não pode ser alterada")
    coligada_id = filial.coligada_id
    if dados.filial_destino_id:
        destino = db.get(Filial, dados.filial_destino_id)
        if destino is None or destino.coligada_id != coligada_id or destino.id not in filiais:
            raise RegraNegocio("Filial de destino não encontrada entre as filiais permitidas da coligada")
    cc_destino = _centro_custo(db, dados.centro_custo_destino_id, coligada_id)
    bens = []
    for bem_id in dict.fromkeys(dados.bens):
        bem = bem_valido(db, bem_id, [filial.id])
        pendente = db.scalar(select(TransferenciaBem.numero).join(ItemTransferenciaBem).where(
            ItemTransferenciaBem.bem_id == bem.id, TransferenciaBem.status.in_(("RASCUNHO", "ENVIADA")),
            TransferenciaBem.id != (t.id if t else 0)))
        if pendente:
            raise RegraNegocio(f"Bem {bem.plaqueta} já está na transferência {pendente} em aberto")
        if dados.data_efetiva < bem.data_aquisicao:
            raise RegraNegocio(f"Data efetiva anterior à aquisição do bem {bem.plaqueta}")
        info = db.get(BemInfo, bem.id)
        muda = ((dados.filial_destino_id and dados.filial_destino_id != bem.filial_id)
                or (dados.local_destino and dados.local_destino != bem.localizacao)
                or (cc_destino and cc_destino != bem.centro_custo_id)
                or (dados.responsavel_destino and dados.responsavel_destino != (info.responsavel if info else None)))
        if not muda:
            raise RegraNegocio(f"Bem {bem.plaqueta}: o destino é igual à origem (filial, local, centro de custo e "
                               "responsável)")
        bens.append((bem, info))
    novo = t is None
    if novo:
        t = TransferenciaBem(filial_id=filial.id, numero=proximo_numero(db, filial.id, "PAT-TRF"), status="RASCUNHO",
                             solicitante_id=usuario_id, data_efetiva=dados.data_efetiva, motivo=dados.motivo)
        db.add(t)
    for campo in ("data_efetiva", "filial_destino_id", "local_destino", "responsavel_destino", "termo_transferencia",
                  "motivo"):
        setattr(t, campo, getattr(dados, campo))
    t.centro_custo_destino_id = cc_destino
    primeiro, info = bens[0]
    t.local_origem, t.responsavel_origem = primeiro.localizacao, info.responsavel if info else None
    t.itens.clear()
    db.flush()
    for bem, info in bens:
        t.itens.append(ItemTransferenciaBem(bem_id=bem.id, filial_anterior_id=bem.filial_id,
                                         localizacao_anterior=bem.localizacao,
                                         centro_custo_anterior_id=bem.centro_custo_id,
                                         responsavel_anterior=info.responsavel if info else None))
    db.flush()
    evento(db, "TRANSFERENCIA", t.id, "Criada" if novo else "Alterada", f"Transferência {t.numero}: {len(bens)} bem(ns)",
           t.filial_id, usuario_id)
    return t


def _descricao_destino(db: Session, t: TransferenciaBem) -> str:
    partes = []
    if t.filial_destino_id:
        partes.append(f"filial {db.get(Filial, t.filial_destino_id).codigo}")
    if t.local_destino:
        partes.append(t.local_destino)
    if t.responsavel_destino:
        partes.append(t.responsavel_destino)
    if t.centro_custo_destino_id:
        partes.append(f"CC {db.get(CentroCusto, t.centro_custo_destino_id).codigo}")
    return ", ".join(partes)[:120]


def _assinar(t: TransferenciaBem, usuario_id: int, papel: str) -> str:
    base = f"{t.id}|{t.numero}|{papel}|{usuario_id}|{datetime.now().isoformat()}|{t.termo_transferencia or ''}"
    return hashlib.sha256(base.encode()).hexdigest()


def _aceite(db: Session, t: TransferenciaBem, papel: str, decisao: str, usuario_id: int) -> None:
    from app.modules.core.models import Usuario
    u = db.get(Usuario, usuario_id)
    origem = ", ".join(x for x in (t.local_origem, t.responsavel_origem) if x)[:120] or "origem"
    t.aceites.append(AceiteTransferencia(papel=papel, decisao=decisao, origem=origem,
                                         destino=_descricao_destino(db, t) or "destino", usuario_id=usuario_id,
                                         nome=u.nome if u else str(usuario_id), data=datetime.now(),
                                         assinatura=_assinar(t, usuario_id, papel)))


def enviar_transferencia(db: Session, t: TransferenciaBem, usuario_id: int) -> TransferenciaBem:
    if t.status != "RASCUNHO":
        raise RegraNegocio(f"Transferência {t.status.lower()} não pode ser enviada")
    if not t.itens:
        raise RegraNegocio("Transferência sem bens")
    _aceite(db, t, "ORIGEM", "ACEITE", usuario_id)
    t.status = "ENVIADA"
    evento(db, "TRANSFERENCIA", t.id, "Enviada", "Aceite da origem registrado; aguardando o destino", t.filial_id,
           usuario_id)
    db.flush()
    return t


def aceitar_transferencia(db: Session, t: TransferenciaBem, usuario_id: int) -> TransferenciaBem:
    if t.status != "ENVIADA":
        raise RegraNegocio("Só a transferência enviada aguarda aceite do destino")
    _segregar(db, coligada_da_filial(db, t.filial_id), t.solicitante_id, usuario_id, "Transferência")
    if t.data_efetiva > date.today():
        raise RegraNegocio("A transferência só pode ser efetivada a partir da data efetiva")
    for item in t.itens:
        bem = db.get(Bem, item.bem_id)
        if bem.status != "ATIVO":
            raise RegraNegocio(f"Bem {bem.plaqueta} foi baixado; cancele a transferência")
        if t.filial_destino_id:
            bem.filial_id = t.filial_destino_id
        if t.local_destino:
            bem.localizacao = t.local_destino
        if t.centro_custo_destino_id:
            bem.centro_custo_id = t.centro_custo_destino_id
        if t.responsavel_destino:
            bem_info(db, bem).responsavel = t.responsavel_destino
    _aceite(db, t, "DESTINO", "ACEITE", usuario_id)
    t.status = "EFETIVADA"
    evento(db, "TRANSFERENCIA", t.id, "Efetivada", f"Destino: {_descricao_destino(db, t)}", t.filial_id, usuario_id)
    db.flush()
    return t


def recusar_transferencia(db: Session, t: TransferenciaBem, motivo: str, usuario_id: int) -> TransferenciaBem:
    if t.status != "ENVIADA":
        raise RegraNegocio("Só a transferência enviada pode ser recusada pelo destino")
    _aceite(db, t, "DESTINO", "RECUSA", usuario_id)
    t.status, t.motivo_recusa = "RECUSADA", motivo
    evento(db, "TRANSFERENCIA", t.id, "Recusada", motivo, t.filial_id, usuario_id)
    db.flush()
    return t


def cancelar_transferencia(db: Session, t: TransferenciaBem, motivo: str, usuario_id: int) -> TransferenciaBem:
    if t.status not in ("RASCUNHO", "ENVIADA"):
        raise RegraNegocio(f"Transferência {t.status.lower()} não pode ser cancelada")
    t.status, t.motivo_recusa = "CANCELADA", motivo
    evento(db, "TRANSFERENCIA", t.id, "Cancelada", motivo, t.filial_id, usuario_id)
    db.flush()
    return t


# ==== inventário patrimonial (ERP-0226) ==================================================

def salvar_inventario(db: Session, filial: Filial, dados, usuario_id: int,
                      inv: InventarioPatrimonial | None = None) -> InventarioPatrimonial:
    if inv is not None and inv.status != "ABERTO":
        raise RegraNegocio(f"Inventário {inv.status.lower().replace('_', ' ')} não pode ser alterado")
    if dados.data_corte > date.today():
        raise RegraNegocio("Data de corte futura")
    if inv is None:
        inv = InventarioPatrimonial(filial_id=filial.id, numero=proximo_numero(db, filial.id, "PAT-INV"),
                                    status="ABERTO", usuario_id=usuario_id, campanha=dados.campanha,
                                    data_corte=dados.data_corte, equipe_conferente=dados.equipe_conferente)
        db.add(inv)
    for campo, valor in dados.model_dump().items():
        setattr(inv, campo, valor)
    inv.centro_custo_id = _centro_custo(db, dados.centro_custo_id, filial.coligada_id)
    db.flush()
    return inv


def iniciar_inventario(db: Session, inv: InventarioPatrimonial, usuario_id: int) -> InventarioPatrimonial:
    if inv.status != "ABERTO":
        raise RegraNegocio("Só o inventário aberto pode iniciar a contagem")
    outro = db.scalar(select(InventarioPatrimonial.numero).where(
        InventarioPatrimonial.filial_id == inv.filial_id, InventarioPatrimonial.status == "EM_CONTAGEM"))
    if outro:
        raise RegraNegocio(f"O inventário {outro} já está em contagem na filial")
    st = select(Bem).where(Bem.filial_id == inv.filial_id, Bem.status == "ATIVO",
                           Bem.data_aquisicao <= inv.data_corte).order_by(Bem.plaqueta)
    if inv.localizacao_filtro:
        st = st.where(Bem.localizacao.ilike(f"%{inv.localizacao_filtro}%"))
    if inv.centro_custo_id:
        st = st.where(Bem.centro_custo_id == inv.centro_custo_id)
    bens = list(db.scalars(st))
    if not bens:
        raise RegraNegocio("Nenhum bem ativo no escopo do inventário")
    for bem in bens:
        info = db.get(BemInfo, bem.id)
        inv.itens.append(ItemInventarioPatrimonial(bem_id=bem.id, tombo=bem.plaqueta, descricao=bem.descricao,
                                                   local_esperado=bem.localizacao, situacao="PENDENTE",
                                                   responsavel=info.responsavel if info else None))
    inv.status = "EM_CONTAGEM"
    evento(db, "INVENTARIO", inv.id, "Contagem iniciada", f"{len(bens)} bem(ns) esperado(s)", inv.filial_id, usuario_id)
    db.flush()
    return inv


def registrar_coletas(db: Session, inv: InventarioPatrimonial, dados, usuario_id: int) -> InventarioPatrimonial:
    if inv.status != "EM_CONTAGEM":
        raise RegraNegocio("Coleta só no inventário em contagem")
    por_tombo = {i.tombo.upper(): i for i in inv.itens}
    for c in dados.coletas:
        tombo = c.tombo.strip().upper()
        item = por_tombo.get(tombo)
        if item is not None and item.situacao != "PENDENTE":
            raise RegraNegocio(f"Tombo {tombo} já coletado neste inventário")
        if c.avariado and not c.evidencia:
            raise RegraNegocio(f"Tombo {tombo}: bem avariado exige evidência (foto ou laudo)")
        if item is None:
            bem = db.scalar(select(Bem).where(Bem.plaqueta == tombo))
            if bem is not None and bem.filial_id != inv.filial_id:
                situacao, obs = "LOCAL_DIVERGENTE", f"bem cadastrado em outra filial (#{bem.filial_id})"
            elif bem is not None:
                situacao, obs = "LOCAL_DIVERGENTE", f"bem fora do escopo ({bem.status.lower()})"
            else:
                situacao, obs = "NAO_CADASTRADO", "tombo sem cadastro no patrimônio"
            item = ItemInventarioPatrimonial(bem_id=bem.id if bem else None, tombo=tombo, esperado=False,
                                             descricao=bem.descricao if bem else None,
                                             local_esperado=bem.localizacao if bem else None, observacao=obs)
            inv.itens.append(item)
            por_tombo[tombo] = item
        else:
            esperado = (item.local_esperado or "").strip().upper()
            situacao = "LOCALIZADO" if not esperado or esperado == c.local_fisico.strip().upper() else "LOCAL_DIVERGENTE"
        if c.avariado:
            situacao = "AVARIADO"
        item.situacao, item.local_fisico, item.evidencia = situacao, c.local_fisico.strip(), c.evidencia
        item.responsavel = c.responsavel or item.responsavel
        item.observacao = c.observacao or item.observacao
        item.coletado_em, item.coletado_por_id = datetime.now(), usuario_id
    db.flush()
    return inv


def resumo_inventario(inv: InventarioPatrimonial) -> dict:
    esperados = [i for i in inv.itens if i.esperado]
    contagem: dict[str, int] = {}
    for i in inv.itens:
        contagem[i.situacao] = contagem.get(i.situacao, 0) + 1
    divergencias = sum(contagem.get(s, 0) for s in ("LOCAL_DIVERGENTE", "NAO_LOCALIZADO", "NAO_CADASTRADO", "AVARIADO"))
    return {"bens_esperados": len(esperados),
            "bens_localizados": sum(contagem.get(s, 0) for s in ("LOCALIZADO", "LOCAL_DIVERGENTE", "AVARIADO")),
            "divergencias": divergencias, "por_situacao": contagem}


def concluir_inventario(db: Session, inv: InventarioPatrimonial, dados, usuario_id: int) -> InventarioPatrimonial:
    if inv.status != "EM_CONTAGEM":
        raise RegraNegocio("Só o inventário em contagem pode ser concluído")
    if not any(i.situacao != "PENDENTE" for i in inv.itens):
        raise RegraNegocio("Nenhuma coleta registrada")
    for i in inv.itens:
        if i.situacao == "PENDENTE":
            i.situacao = "NAO_LOCALIZADO"
    if dados.aplicar_localizacao:
        sem_prova = [str(i.bem_id) for i in inv.itens if i.situacao == "LOCAL_DIVERGENTE" and i.bem_id and not (i.evidencia or "").strip()]
        if sem_prova:  # v5 15-03: divergência com evidência antes de mudar a custódia
            raise RegraNegocio("Para atualizar a localização, registre a evidência (foto ou termo) dos bens: " + ", ".join(sem_prova[:20]))
        for i in inv.itens:
            if i.situacao == "LOCAL_DIVERGENTE" and i.bem_id:
                bem = db.get(Bem, i.bem_id)
                if bem.filial_id == inv.filial_id and bem.status == "ATIVO":
                    bem.localizacao = i.local_fisico
        inv.aplicou_localizacao = True
    inv.status, inv.concluido_em = "CONCLUIDO", datetime.now()
    r = resumo_inventario(inv)
    evento(db, "INVENTARIO", inv.id, "Concluído", f"{r['bens_localizados']} localizado(s), {r['divergencias']} "
           "divergência(s)", inv.filial_id, usuario_id)
    db.flush()
    return inv


def cancelar_inventario(db: Session, inv: InventarioPatrimonial, motivo: str, usuario_id: int) -> InventarioPatrimonial:
    if inv.status not in ("ABERTO", "EM_CONTAGEM"):
        raise RegraNegocio(f"Inventário {inv.status.lower()} não pode ser cancelado")
    inv.status, inv.motivo = "CANCELADO", motivo
    evento(db, "INVENTARIO", inv.id, "Cancelado", motivo, inv.filial_id, usuario_id)
    db.flush()
    return inv


# ==== ajustes e reavaliações (ERP-0227) — inclui benfeitorias ============================

COM_VALOR = ("BENFEITORIA", "REAVALIACAO", "IMPAIRMENT", "REVERSAO_IMPAIRMENT")


def _impairment_liquido(db: Session, bem_id: int) -> Decimal:
    total = Decimal(db.scalar(select(func.coalesce(func.sum(HistoricoValor.delta), 0)).where(
        HistoricoValor.bem_id == bem_id, HistoricoValor.tipo.in_(("IMPAIRMENT", "REVERSAO_IMPAIRMENT")))))
    return -total  # perdas são deltas negativos


def salvar_ajuste(db: Session, filiais: list[int], dados, usuario_id: int, a: AjustePatrimonial | None = None,
                  origem: str = "MANUAL", origem_id: int | None = None) -> AjustePatrimonial:
    if a is not None and a.status != "RASCUNHO":
        raise RegraNegocio(f"Ajuste {a.status.lower().replace('_', ' ')} não pode ser alterado")
    bem = bem_valido(db, dados.bem_id, filiais)
    coligada_id = coligada_da_filial(db, bem.filial_id)
    tipo = dados.tipo_alteracao
    liquido = dep.valor_contabil(db, bem)
    competencia = _ultima_competencia(db, bem.filial_id)
    if competencia and dados.data_vigencia <= competencia:
        raise RegraNegocio(f"Vigência em competência já depreciada (último cálculo {competencia:%m/%Y}); "
                           "o ajuste vale do mês seguinte em diante")
    if dados.data_vigencia < bem.data_aquisicao:
        raise RegraNegocio("Vigência anterior à aquisição do bem")
    if tipo in COM_VALOR:
        if dados.valor_proposto is None:
            raise RegraNegocio("Informe o valor proposto (novo valor contábil líquido)")
        delta = dados.valor_proposto - liquido
        if tipo in ("BENFEITORIA", "REVERSAO_IMPAIRMENT") and delta <= 0:
            raise RegraNegocio("Benfeitoria e reversão aumentam o valor: o proposto deve ser maior que o atual")
        if tipo == "IMPAIRMENT" and delta >= 0:
            raise RegraNegocio("Redução ao valor recuperável: o proposto deve ser menor que o valor contábil")
        if tipo == "REAVALIACAO" and delta == 0:
            raise RegraNegocio("Reavaliação sem diferença de valor")
        if tipo == "REVERSAO_IMPAIRMENT" and delta > _impairment_liquido(db, bem.id):
            raise RegraNegocio("A reversão não pode passar das perdas por redução ao valor recuperável já registradas")
        if tipo in ("REAVALIACAO", "IMPAIRMENT") and not dados.laudo:
            raise RegraNegocio("Reavaliação e redução ao valor recuperável exigem o laudo de avaliação")
    elif tipo == "REVISAO_VIDA_UTIL":
        if not dados.nova_vida_util_meses:
            raise RegraNegocio("Informe a nova vida útil (meses)")
        plano = dep.plano_ativo(db, bem.id)
        if plano is None:
            raise RegraNegocio("Bem sem plano de depreciação: cadastre o plano antes de revisar a vida útil")
        decorridos = (dados.data_vigencia.year * 12 + dados.data_vigencia.month) - (
            plano.data_inicio.year * 12 + plano.data_inicio.month)
        if dados.nova_vida_util_meses <= decorridos:
            raise RegraNegocio(f"Nova vida útil deve passar dos {decorridos} meses já decorridos")
    elif tipo == "REVISAO_RESIDUAL":
        if dados.novo_valor_residual is None:
            raise RegraNegocio("Informe o novo valor residual")
        if dados.novo_valor_residual >= dep.valor_bruto(db, bem):
            raise RegraNegocio("Valor residual deve ser menor que o valor do bem")
    contrapartida = _conta_valida(db, dados.conta_contrapartida_id, coligada_id, "Contrapartida")
    novo = a is None
    if novo:
        a = AjustePatrimonial(filial_id=bem.filial_id, numero=proximo_numero(db, bem.filial_id, "PAT-AJU"),
                              status="RASCUNHO", solicitante_id=usuario_id, origem=origem, origem_id=origem_id,
                              bem_id=bem.id, tipo_alteracao=tipo, data_vigencia=dados.data_vigencia,
                              justificativa=dados.justificativa)
        db.add(a)
    for campo, valor in dados.model_dump().items():
        setattr(a, campo, valor)
    if tipo not in ("REVISAO_VIDA_UTIL", "BENFEITORIA", "REAVALIACAO"):
        a.nova_vida_util_meses = None  # só esses tipos revisam a vida útil na aprovação
    if tipo not in ("REVISAO_RESIDUAL", "REAVALIACAO"):
        a.novo_valor_residual = None
    a.conta_contrapartida_id = contrapartida
    a.valor_anterior = liquido
    a.valor_proposto = q(dados.valor_proposto) if tipo in COM_VALOR else liquido
    db.flush()
    evento(db, "AJUSTE", a.id, "Criado" if novo else "Alterado", f"{tipo} do bem {bem.plaqueta}", a.filial_id,
           usuario_id)
    return a


def enviar_ajuste(db: Session, a: AjustePatrimonial, usuario_id: int) -> AjustePatrimonial:
    if a.status != "RASCUNHO":
        raise RegraNegocio(f"Ajuste {a.status.lower()} não pode ir para aprovação")
    a.status = "EM_APROVACAO"
    evento(db, "AJUSTE", a.id, "Enviado à controladoria", a.tipo_alteracao, a.filial_id, usuario_id)
    db.flush()
    return a


def aprovar_ajuste(db: Session, a: AjustePatrimonial, usuario_id: int) -> AjustePatrimonial:
    if a.status != "EM_APROVACAO":
        raise RegraNegocio("Só o ajuste em aprovação pode ser aprovado")
    bem = db.get(Bem, a.bem_id)
    if bem.status != "ATIVO":
        raise RegraNegocio(f"Bem {bem.plaqueta} está baixado")
    coligada_id = coligada_da_filial(db, a.filial_id)
    _segregar(db, coligada_id, a.solicitante_id, usuario_id, "Ajuste patrimonial")
    competencia = _ultima_competencia(db, bem.filial_id)
    if competencia and a.data_vigencia <= competencia:
        raise RegraNegocio(f"Vigência em competência já depreciada (último cálculo {competencia:%m/%Y})")
    tipo = a.tipo_alteracao
    p = parametros(db, coligada_id)
    conta_ativo = bem.grupo.conta_ativo_id
    if tipo in COM_VALOR:
        liquido = dep.valor_contabil(db, bem)
        delta = q(a.valor_proposto - liquido)
        if delta == 0 or (tipo in ("BENFEITORIA", "REVERSAO_IMPAIRMENT") and delta < 0) or (
                tipo == "IMPAIRMENT" and delta > 0):
            raise RegraNegocio(f"O valor contábil do bem mudou para {liquido}; revise o valor proposto")
        if tipo == "BENFEITORIA":
            outra = a.conta_contrapartida_id or p.conta_contrapartida_aquisicao_id
            rotulo = "contrapartida da aquisição"
        elif tipo == "REAVALIACAO" and delta > 0:
            outra, rotulo = p.conta_reserva_reavaliacao_id, "reserva de reavaliação"
        else:
            outra, rotulo = a.conta_contrapartida_id or p.conta_perda_valor_id, "perda por redução ao valor recuperável"
        if conta_ativo:
            if not outra:
                raise RegraNegocio(f"Configure a conta de {rotulo} nos parâmetros do patrimônio")
            debito, credito = (conta_ativo, outra) if delta > 0 else (outra, conta_ativo)
            contabil.lancar(db, filial_id=bem.filial_id, data=a.data_vigencia, origem=ORIG_AJUSTE, origem_id=a.id,
                            historico=f"{tipo.replace('_', ' ').title()} do bem {bem.plaqueta} - ajuste {a.numero}",
                            partidas=[PartidaDados(debito, "D", abs(delta), bem.centro_custo_id),
                                      PartidaDados(credito, "C", abs(delta))])
        _historico(db, bem, a.data_vigencia, tipo, delta, ORIG_AJUSTE, a.id, conta_ativo, a.laudo or f"Ajuste {a.numero}")
        a.valor_anterior = liquido
    plano = dep.plano_ativo(db, bem.id)
    if a.nova_vida_util_meses and plano is not None:
        plano.vida_util_meses = a.nova_vida_util_meses
        if tipo == "REVISAO_VIDA_UTIL":
            _historico(db, bem, a.data_vigencia, tipo, ZERO, ORIG_AJUSTE, a.id, None,
                       f"Vida útil {a.nova_vida_util_meses} meses")
    if a.novo_valor_residual is not None:
        if plano is not None:
            plano.valor_residual = a.novo_valor_residual
        else:
            bem.valor_residual = a.novo_valor_residual
        if tipo == "REVISAO_RESIDUAL":
            _historico(db, bem, a.data_vigencia, tipo, ZERO, ORIG_AJUSTE, a.id, None,
                       f"Residual {a.novo_valor_residual}")
    a.status, a.aprovador_id, a.aprovado_em = "APROVADO", usuario_id, datetime.now()
    evento(db, "AJUSTE", a.id, "Aprovado", f"{tipo} aprovado pela controladoria", a.filial_id, usuario_id)
    db.flush()
    return a


def rejeitar_ajuste(db: Session, a: AjustePatrimonial, motivo: str, usuario_id: int) -> AjustePatrimonial:
    if a.status != "EM_APROVACAO":
        raise RegraNegocio("Só o ajuste em aprovação pode ser rejeitado")
    a.status, a.motivo = "REJEITADO", motivo
    evento(db, "AJUSTE", a.id, "Rejeitado", motivo, a.filial_id, usuario_id)
    db.flush()
    return a


def cancelar_ajuste(db: Session, a: AjustePatrimonial, motivo: str, usuario_id: int) -> AjustePatrimonial:
    if a.status not in ("RASCUNHO", "EM_APROVACAO"):
        raise RegraNegocio(f"Ajuste {a.status.lower()} não pode ser cancelado")
    a.status, a.motivo = "CANCELADO", motivo
    evento(db, "AJUSTE", a.id, "Cancelado", motivo, a.filial_id, usuario_id)
    db.flush()
    return a


# ==== baixa e alienação (ERP-0228) =======================================================

def salvar_baixa(db: Session, filiais: list[int], dados, usuario_id: int,
                 b: BaixaPatrimonial | None = None) -> BaixaPatrimonial:
    if b is not None and b.status != "RASCUNHO":
        raise RegraNegocio(f"Baixa {b.status.lower().replace('_', ' ')} não pode ser alterada")
    bem = bem_valido(db, dados.bem_id, filiais)
    coligada_id = coligada_da_filial(db, bem.filial_id)
    aberta = db.scalar(select(BaixaPatrimonial.numero).where(
        BaixaPatrimonial.bem_id == bem.id, BaixaPatrimonial.status.in_(("RASCUNHO", "EM_APROVACAO")),
        BaixaPatrimonial.id != (b.id if b else 0)))
    if aberta:
        raise RegraNegocio(f"O bem {bem.plaqueta} já tem a baixa {aberta} em aberto")
    if dados.data_baixa < bem.data_aquisicao:
        raise RegraNegocio("Data da baixa anterior à aquisição")
    if dados.data_baixa > date.today():
        raise RegraNegocio("Data da baixa futura")
    tipo = dados.tipo_baixa
    comprador = _parceiro(db, dados.comprador_id, coligada_id, "Comprador/donatário")
    if tipo in ("VENDA", "DOACAO") and not comprador:
        raise RegraNegocio("Venda e doação exigem o comprador/donatário")
    if tipo == "VENDA":
        if dados.preco_venda <= 0:
            raise RegraNegocio("Venda exige o preço de venda")
        if not (dados.documento_fiscal or dados.movimento_id):
            raise RegraNegocio("Alienação por venda exige o documento fiscal (NF de saída)")
        if not (dados.movimento_id or dados.gerar_titulo):
            raise RegraNegocio("Vincule a nota de venda ou gere o título a receber do comprador")
    elif tipo != "SINISTRO" and dados.preco_venda > 0:
        raise RegraNegocio("Só venda e sinistro (indenização) têm valor de recebimento")
    if dados.gerar_titulo and (dados.preco_venda <= 0 or not comprador or not dados.vencimento):
        raise RegraNegocio("O título a receber exige valor, comprador e vencimento")
    if dados.movimento_id:
        from app.modules.movimentos.models import Movimento
        mov = db.get(Movimento, dados.movimento_id)
        if mov is None or mov.filial_id != bem.filial_id or mov.tipo.classe != "VENDA" or mov.status == "CANCELADO":
            raise RegraNegocio("Nota fiscal de venda não encontrada na filial")
        if dados.gerar_titulo:
            raise RegraNegocio("A nota fiscal de venda já gera o título a receber")
    pendente = db.scalar(select(TransferenciaBem.numero).join(ItemTransferenciaBem).where(
        ItemTransferenciaBem.bem_id == bem.id, TransferenciaBem.status.in_(("RASCUNHO", "ENVIADA"))))
    if pendente:
        raise RegraNegocio(f"Bem na transferência {pendente} em aberto; conclua ou cancele antes da baixa")
    em_execucao = db.scalar(select(ManutencaoBem.numero).where(ManutencaoBem.bem_id == bem.id,
                                                                ManutencaoBem.status == "EM_EXECUCAO"))
    if em_execucao:
        raise RegraNegocio(f"Bem na manutenção {em_execucao} em execução; conclua ou cancele antes da baixa")
    from app.modules.patrimonio import integracoes
    os_externa = integracoes.manutencao_em_execucao(db, bem.id)
    if os_externa:
        raise RegraNegocio(f"Bem na {os_externa} em execução; conclua ou cancele antes da baixa")
    novo = b is None
    if novo:
        b = BaixaPatrimonial(filial_id=bem.filial_id, numero=proximo_numero(db, bem.filial_id, "PAT-BXA"),
                             status="RASCUNHO", solicitante_id=usuario_id, bem_id=bem.id, tipo_baixa=tipo,
                             data_baixa=dados.data_baixa, motivo=dados.motivo)
        db.add(b)
    for campo, valor in dados.model_dump().items():
        setattr(b, campo, valor)
    b.comprador_id = comprador
    if dados.movimento_id and not dados.documento_fiscal:
        from app.modules.movimentos.models import Movimento
        b.documento_fiscal = str(db.get(Movimento, dados.movimento_id).numero or "")
    r = dep.preview_baixa(db, bem, b.preco_venda)
    b.valor_contabil_liquido, b.depreciacao_acumulada, b.resultado = (r["valor_contabil"], r["depreciacao_acumulada"],
                                                                      r["resultado"])
    db.flush()
    evento(db, "BAIXA", b.id, "Criada" if novo else "Alterada", f"{tipo} do bem {bem.plaqueta}", b.filial_id,
           usuario_id)
    return b


def tratamento_contabil(b: BaixaPatrimonial) -> str:
    if b.resultado is None:
        return ""
    if b.preco_venda > 0:
        sinal = "ganho" if b.resultado > 0 else "perda" if b.resultado < 0 else "sem resultado"
        return f"Baixa do custo e da depreciação; receita de alienação {b.preco_venda} — {sinal} de capital {abs(b.resultado)}"
    return f"Baixa do custo e da depreciação; valor contábil {b.valor_contabil_liquido} vai a custo de baixa"


def enviar_baixa(db: Session, b: BaixaPatrimonial, usuario_id: int) -> BaixaPatrimonial:
    if b.status != "RASCUNHO":
        raise RegraNegocio(f"Baixa {b.status.lower()} não pode ir para aprovação")
    b.status = "EM_APROVACAO"
    evento(db, "BAIXA", b.id, "Enviada para aprovação", b.tipo_baixa, b.filial_id, usuario_id)
    db.flush()
    return b


def aprovar_baixa(db: Session, b: BaixaPatrimonial, usuario_id: int) -> BaixaPatrimonial:
    if b.status != "EM_APROVACAO":
        raise RegraNegocio("Só a baixa em aprovação pode ser aprovada")
    coligada_id = coligada_da_filial(db, b.filial_id)
    _segregar(db, coligada_id, b.solicitante_id, usuario_id, "Baixa patrimonial")
    bem = db.get(Bem, b.bem_id)
    r = dep.baixar(db, bem, b.data_baixa, b.preco_venda, f"{b.tipo_baixa}: {b.motivo}"[:200])
    b.valor_contabil_liquido, b.depreciacao_acumulada, b.resultado = (r["valor_contabil"], r["depreciacao_acumulada"],
                                                                      r["resultado"])
    if b.gerar_titulo:
        receita = parametros(db, coligada_id).conta_receita_alienacao_id
        clientes = contabil.conta_parametro(db, coligada_id, "CLIENTES")
        if not (receita and clientes):
            raise RegraNegocio("Configure a conta de receita de alienação (parâmetros do patrimônio) e CLIENTES")
        from app.modules.financeiro import service as financeiro
        from app.modules.financeiro.schemas import TituloIn
        t = financeiro.criar_titulo(db, b.filial_id, TituloIn(
            tipo="RECEBER", prefixo="PAT", numero=f"BX{b.numero}", parceiro_id=b.comprador_id,
            emissao=b.data_baixa, vencimento=max(b.vencimento, b.data_baixa), valor=b.preco_venda,
            historico=f"Alienação do bem {bem.plaqueta} - {bem.descricao}"[:200]),
            origem=ORIG_ALIENACAO, contabilizar=False)
        t.origem_id = b.id
        b.titulo_id = t.id
        contabil.lancar(db, filial_id=b.filial_id, data=b.data_baixa, origem=ORIG_ALIENACAO, origem_id=b.id,
                        historico=f"Alienação do bem {bem.plaqueta} - NF {b.documento_fiscal or ''}",
                        partidas=[PartidaDados(clientes, "D", b.preco_venda), PartidaDados(receita, "C", b.preco_venda)])
    info = bem_info(db, bem)
    info.situacao_uso = "EM_USO"
    for m in db.scalars(select(ManutencaoBem).where(ManutencaoBem.bem_id == bem.id,
                                                    ManutencaoBem.status == "PROGRAMADA")):
        m.status, m.motivo = "CANCELADA", f"Bem baixado (baixa {b.numero})"
        evento(db, "MANUTENCAO", m.id, "Cancelada", m.motivo, m.filial_id, usuario_id)
    b.status, b.aprovador_id, b.aprovado_em = "BAIXADA", usuario_id, datetime.now()
    evento(db, "BAIXA", b.id, "Baixada", tratamento_contabil(b), b.filial_id, usuario_id)
    db.flush()
    return b


def rejeitar_baixa(db: Session, b: BaixaPatrimonial, motivo: str, usuario_id: int) -> BaixaPatrimonial:
    if b.status != "EM_APROVACAO":
        raise RegraNegocio("Só a baixa em aprovação pode ser rejeitada")
    b.status = "RASCUNHO"
    evento(db, "BAIXA", b.id, "Rejeitada", motivo, b.filial_id, usuario_id)
    db.flush()
    return b


def cancelar_baixa(db: Session, b: BaixaPatrimonial, motivo: str, usuario_id: int) -> BaixaPatrimonial:
    if b.status not in ("RASCUNHO", "EM_APROVACAO"):
        raise RegraNegocio(f"Baixa {b.status.lower()} não pode ser cancelada; estorne")
    b.status = "CANCELADA"
    evento(db, "BAIXA", b.id, "Cancelada", motivo, b.filial_id, usuario_id)
    db.flush()
    return b


def estornar_baixa(db: Session, b: BaixaPatrimonial, motivo: str, usuario_id: int) -> BaixaPatrimonial:
    if b.status != "BAIXADA":
        raise RegraNegocio("Só a baixa efetivada pode ser estornada")
    if b.titulo_id:
        from app.modules.financeiro import service as financeiro
        financeiro.cancelar_titulos_da_origem(db, ORIG_ALIENACAO, b.id)
    contabil.estornar_origem(db, ORIG_ALIENACAO, b.id)
    dep.estornar_baixa(db, db.get(Bem, b.bem_id))
    b.status = "ESTORNADA"
    evento(db, "BAIXA", b.id, "Estornada", motivo, b.filial_id, usuario_id)
    db.flush()
    return b


def contabilizacoes(db: Session, b: BaixaPatrimonial) -> list[dict]:
    from app.modules.contabil.models import Lancamento, Partida
    linhas = []
    for origem, oid in ((dep.ORIGEM_BAIXA, b.bem_id), (ORIG_ALIENACAO, b.id)):
        for lanc in db.scalars(select(Lancamento).where(Lancamento.origem == origem, Lancamento.origem_id == oid)
                               .order_by(Lancamento.id)):
            for p in db.scalars(select(Partida).where(Partida.lancamento_id == lanc.id)):
                conta = db.get(PlanoConta, p.conta_id)
                linhas.append({"lote": lanc.numero, "data": lanc.data, "conta": f"{conta.codigo} - {conta.descricao}",
                               "debito": p.valor if p.tipo == "D" else ZERO,
                               "credito": p.valor if p.tipo == "C" else ZERO, "estornado": lanc.estornado,
                               "historico": lanc.historico})
    return linhas


# ==== seguros patrimoniais (ERP-0230) ====================================================

def situacao_seguro(s: Seguro, hoje: date | None = None) -> str:
    hoje = hoje or date.today()
    if s.status == "VIGENTE" and s.fim_vigencia < hoje:
        return "VENCIDA"
    return s.status


def salvar_seguro(db: Session, filial: Filial, filiais: list[int], dados, usuario_id: int,
                  s: Seguro | None = None) -> Seguro:
    if s is not None and s.status != "RASCUNHO":
        raise RegraNegocio(f"Apólice {s.status.lower()} não pode ser alterada")
    coligada_id = filial.coligada_id
    repetida = db.scalar(select(Seguro.id).where(Seguro.coligada_id == coligada_id, Seguro.apolice == dados.apolice,
                                                 Seguro.id != (s.id if s else 0)))
    if repetida:
        raise RegraNegocio(f"Apólice {dados.apolice} já cadastrada")
    seguradora_id = _parceiro(db, dados.seguradora_id, coligada_id, "Seguradora")
    vistos = set()
    for c in dados.coberturas:
        bem_valido(db, c.bem_id, filiais)
        chave = (c.bem_id, c.risco.strip().upper())
        if chave in vistos:
            raise RegraNegocio(f"Cobertura repetida para o mesmo bem e risco ({c.risco})")
        vistos.add(chave)
    novo = s is None
    if novo:
        s = Seguro(coligada_id=coligada_id, filial_id=filial.id, status="RASCUNHO", apolice=dados.apolice,
                   seguradora=dados.seguradora, inicio_vigencia=dados.inicio_vigencia,
                   fim_vigencia=dados.fim_vigencia, premio_total=dados.premio_total, cobertura=dados.cobertura)
        db.add(s)
    for campo, valor in dados.model_dump(exclude={"coberturas"}).items():
        setattr(s, campo, valor)
    s.seguradora_id = seguradora_id
    s.coberturas.clear()
    db.flush()
    for c in dados.coberturas:
        s.coberturas.append(CoberturaSeguro(bem_id=c.bem_id, valor_segurado=q(c.valor_segurado),
                                            risco=c.risco.strip().upper(), franquia=q(c.franquia)))
    db.flush()
    evento(db, "SEGURO", s.id, "Criada" if novo else "Alterada", f"Apólice {s.apolice} - {s.seguradora}", s.filial_id,
           usuario_id)
    return s


def ativar_seguro(db: Session, s: Seguro, usuario_id: int) -> Seguro:
    if s.status != "RASCUNHO":
        raise RegraNegocio(f"Apólice {s.status.lower()} não pode ser ativada")
    if s.fim_vigencia < date.today():
        raise RegraNegocio("Apólice com vigência encerrada")
    for c in s.coberturas:
        bem = db.get(Bem, c.bem_id)
        if bem.status != "ATIVO":
            raise RegraNegocio(f"Bem {bem.plaqueta} baixado não pode ser segurado")
        conflito = db.scalar(select(Seguro.apolice).join(CoberturaSeguro).where(
            CoberturaSeguro.bem_id == c.bem_id, CoberturaSeguro.risco == c.risco, Seguro.status == "VIGENTE",
            Seguro.id != s.id, Seguro.inicio_vigencia <= s.fim_vigencia, Seguro.fim_vigencia >= s.inicio_vigencia))
        if conflito:
            raise RegraNegocio(f"Bem {bem.plaqueta} já coberto para {c.risco} na apólice {conflito} no mesmo período")
    from app.modules.modulos_empresa import service as modulos  # claude-2 — financeiro desligado: sem títulos
    if s.gerar_titulos and modulos.ativo(db, s.filial_id, "FINANCEIRO"):  # claude-2
        from app.modules.financeiro import service as financeiro
        from app.modules.financeiro.schemas import TituloIn
        for n, valor in enumerate(dividir(s.premio_total, s.parcelas), start=1):
            venc = s.primeiro_vencimento + timedelta(days=30 * (n - 1))
            t = financeiro.criar_titulo(db, s.filial_id, TituloIn(
                tipo="PAGAR", prefixo="SEG", numero=s.apolice[:20], parcela=n, parceiro_id=s.seguradora_id,
                emissao=min(date.today(), venc), vencimento=venc, valor=valor,
                historico=f"Prêmio do seguro {s.apolice} {n}/{s.parcelas} - {s.seguradora}"[:200]), origem=ORIG_SEGURO)
            t.origem_id = s.id
    s.status = "VIGENTE"
    if s.apolice_anterior_id:
        anterior = db.get(Seguro, s.apolice_anterior_id)
        if anterior is not None and anterior.status == "VIGENTE":
            anterior.status = "RENOVADA"
    evento(db, "SEGURO", s.id, "Ativada", f"Vigência {s.inicio_vigencia:%d/%m/%Y} a {s.fim_vigencia:%d/%m/%Y}",
           s.filial_id, usuario_id)
    db.flush()
    return s


def cancelar_seguro(db: Session, s: Seguro, motivo: str, usuario_id: int) -> Seguro:
    if s.status not in ("RASCUNHO", "VIGENTE"):
        raise RegraNegocio(f"Apólice {s.status.lower()} não pode ser cancelada")
    if s.status == "VIGENTE":
        from app.modules.financeiro import service as financeiro
        if any(t.valor_baixado for t in financeiro.titulos_da_origem(db, ORIG_SEGURO, s.id)):
            raise RegraNegocio("Prêmio com parcela paga: estorne a baixa ou trate o reembolso no financeiro antes")
        financeiro.cancelar_titulos_da_origem(db, ORIG_SEGURO, s.id)
    s.status, s.motivo = "CANCELADA", motivo
    evento(db, "SEGURO", s.id, "Cancelada", motivo, s.filial_id, usuario_id)
    db.flush()
    return s


def renovar_seguro(db: Session, s: Seguro, dados, usuario_id: int) -> Seguro:
    if s.status not in ("VIGENTE",):
        raise RegraNegocio("Só a apólice vigente pode ser renovada")
    if db.scalar(select(Seguro.id).where(Seguro.coligada_id == s.coligada_id, Seguro.apolice == dados.apolice)):
        raise RegraNegocio(f"Apólice {dados.apolice} já cadastrada")
    dias = (s.fim_vigencia - s.inicio_vigencia).days
    inicio = s.fim_vigencia + timedelta(days=1)
    nova = Seguro(coligada_id=s.coligada_id, filial_id=s.filial_id, apolice=dados.apolice, seguradora=s.seguradora,
                  seguradora_id=s.seguradora_id, inicio_vigencia=inicio, fim_vigencia=inicio + timedelta(days=dias),
                  franquia=s.franquia, premio_total=dados.premio_total or s.premio_total, parcelas=s.parcelas,
                  cobertura=s.cobertura, beneficiario=s.beneficiario, gerar_titulos=s.gerar_titulos,
                  primeiro_vencimento=(s.primeiro_vencimento + timedelta(days=dias + 1)) if s.primeiro_vencimento
                  else None, status="RASCUNHO", apolice_anterior_id=s.id)
    for c in s.coberturas:
        if db.get(Bem, c.bem_id).status == "ATIVO":
            nova.coberturas.append(CoberturaSeguro(bem_id=c.bem_id, valor_segurado=c.valor_segurado, risco=c.risco,
                                                   franquia=c.franquia))
    db.add(nova)
    db.flush()
    evento(db, "SEGURO", nova.id, "Renovação", f"Renovação da apólice {s.apolice}", s.filial_id, usuario_id)
    return nova


# ==== manutenção do patrimônio (ERP-0229) ===============================================

MESES_PERIODICIDADE = {"MENSAL": 1, "BIMESTRAL": 2, "TRIMESTRAL": 3, "SEMESTRAL": 6, "ANUAL": 12}


def somar_meses(d: date, meses: int) -> date:
    ano, mes = divmod(d.year * 12 + d.month - 1 + meses, 12)
    return date(ano, mes + 1, min(d.day, ultimo_dia_mes(ano, mes + 1).day))


def salvar_manutencao(db: Session, filiais: list[int], dados, usuario_id: int,
                      m: ManutencaoBem | None = None) -> ManutencaoBem:
    if m is not None and m.status != "PROGRAMADA":
        raise RegraNegocio(f"Manutenção {m.status.lower().replace('_', ' ')} não pode ser alterada")
    bem = bem_valido(db, dados.bem_id, filiais)
    if m is not None and m.bem_id != bem.id:
        raise RegraNegocio("O bem da manutenção não pode ser trocado")
    if dados.tipo == "PREVENTIVA" and dados.periodicidade == "NENHUMA":
        raise RegraNegocio("Manutenção preventiva exige a periodicidade")
    if dados.tipo == "CORRETIVA" and dados.periodicidade != "NENHUMA":
        raise RegraNegocio("Manutenção corretiva não tem periodicidade")
    if dados.data_programada < bem.data_aquisicao:
        raise RegraNegocio("Data programada anterior à aquisição do bem")
    for s in dados.servicos:
        if s.prazo and s.prazo < dados.data_programada:
            raise RegraNegocio(f"Serviço '{s.tarefa}': prazo anterior à data programada")
    repetida = db.scalar(select(ManutencaoBem.numero).where(
        ManutencaoBem.bem_id == bem.id, ManutencaoBem.tipo == dados.tipo,
        ManutencaoBem.data_programada == dados.data_programada,
        ManutencaoBem.status.in_(("PROGRAMADA", "EM_EXECUCAO")), ManutencaoBem.id != (m.id if m else 0)))
    if repetida:
        raise RegraNegocio(f"O bem {bem.plaqueta} já tem a manutenção {repetida} programada nessa data")
    novo = m is None
    if novo:
        m = ManutencaoBem(filial_id=bem.filial_id, numero=proximo_numero(db, bem.filial_id, "PAT-MAN"),
                          status="PROGRAMADA", usuario_id=usuario_id, bem_id=bem.id, tipo=dados.tipo,
                          equipe=dados.equipe, data_programada=dados.data_programada)
        db.add(m)
    for campo, valor in dados.model_dump(exclude={"servicos"}).items():
        setattr(m, campo, valor)
    meses = MESES_PERIODICIDADE.get(m.periodicidade)
    m.proxima_execucao = somar_meses(m.data_programada, meses) if meses else None
    m.servicos.clear()
    db.flush()
    for s in dados.servicos:
        m.servicos.append(ServicoManutencao(tarefa=s.tarefa, responsavel=s.responsavel, prazo=s.prazo,
                                            status="PENDENTE"))
    db.flush()
    evento(db, "MANUTENCAO", m.id, "Programada" if novo else "Alterada",
           f"{m.tipo.title()} do bem {bem.plaqueta} em {m.data_programada:%d/%m/%Y}", m.filial_id, usuario_id)
    return m


def iniciar_manutencao(db: Session, m: ManutencaoBem, usuario_id: int) -> ManutencaoBem:
    if m.status != "PROGRAMADA":
        raise RegraNegocio("Só a manutenção programada pode ser iniciada")
    bem = db.get(Bem, m.bem_id)
    if bem.status != "ATIVO":
        raise RegraNegocio(f"Bem {bem.plaqueta} está baixado")
    outra = db.scalar(select(ManutencaoBem.numero).where(ManutencaoBem.bem_id == bem.id,
                                                         ManutencaoBem.status == "EM_EXECUCAO"))
    if outra:
        raise RegraNegocio(f"O bem {bem.plaqueta} já está na manutenção {outra} em execução")
    from app.modules.patrimonio import integracoes
    os_externa = integracoes.manutencao_em_execucao(db, bem.id)
    if os_externa:
        raise RegraNegocio(f"O bem {bem.plaqueta} já está na {os_externa} em execução")
    info = bem_info(db, bem)
    m.situacao_anterior, info.situacao_uso = info.situacao_uso, "EM_MANUTENCAO"
    m.status, m.iniciada_em = "EM_EXECUCAO", datetime.now()
    evento(db, "MANUTENCAO", m.id, "Iniciada", f"Bem {bem.plaqueta} em manutenção", m.filial_id, usuario_id)
    db.flush()
    return m


def registrar_servicos(db: Session, m: ManutencaoBem, dados, usuario_id: int) -> ManutencaoBem:
    if m.status != "EM_EXECUCAO":
        raise RegraNegocio("Serviços só são registrados na manutenção em execução")
    por_id = {s.id: s for s in m.servicos}
    for r in dados.servicos:
        s = por_id.get(r.id)
        if s is None:
            raise RegraNegocio(f"Serviço {r.id} não pertence à manutenção {m.numero}")
        if r.status == "CANCELADO" and not r.observacao:
            raise RegraNegocio(f"Serviço '{s.tarefa}': o cancelamento exige observação")
        s.status, s.observacao = r.status, r.observacao or s.observacao
    evento(db, "MANUTENCAO", m.id, "Serviços registrados",
           f"{sum(1 for s in m.servicos if s.status != 'PENDENTE')}/{len(m.servicos)} serviço(s) com resultado",
           m.filial_id, usuario_id)
    db.flush()
    return m


def concluir_manutencao(db: Session, m: ManutencaoBem, dados, usuario_id: int) -> ManutencaoBem:
    if m.status != "EM_EXECUCAO":
        raise RegraNegocio("Só a manutenção em execução pode ser concluída")
    pendentes = [s.tarefa for s in m.servicos if s.status == "PENDENTE"]
    if pendentes:
        raise RegraNegocio(f"Serviços pendentes: {', '.join(pendentes[:3])}")
    if not any(s.status == "CONCLUIDO" for s in m.servicos):
        raise RegraNegocio("Nenhum serviço concluído: cancele a manutenção")
    if dados.data_conclusao > date.today():
        raise RegraNegocio("Data de conclusão futura")
    if m.iniciada_em and dados.data_conclusao < m.iniciada_em.date():
        raise RegraNegocio("Conclusão anterior ao início da execução")
    if dados.valor_capitalizar > dados.custo_real:
        raise RegraNegocio("O valor a capitalizar não pode passar do custo real da manutenção")
    bem = db.get(Bem, m.bem_id)
    m.custo_real, m.resultado, m.valor_capitalizar = q(dados.custo_real), dados.resultado, q(dados.valor_capitalizar)
    m.concluida_em, m.status = dados.data_conclusao, "CONCLUIDA"
    ajuste = None
    if m.valor_capitalizar > 0:  # melhoria que aumenta a vida útil ou a capacidade: benfeitoria à controladoria
        from app.modules.patrimonio.schemas_gestao import AjusteIn
        competencia = _ultima_competencia(db, bem.filial_id)
        vigencia = (dados.data_conclusao if not competencia or dados.data_conclusao > competencia
                    else competencia + timedelta(days=1))
        ajuste = salvar_ajuste(db, [bem.filial_id], AjusteIn(
            bem_id=bem.id, tipo_alteracao="BENFEITORIA", data_vigencia=vigencia,
            justificativa=f"Melhoria na manutenção {m.numero}: {dados.resultado}",
            valor_proposto=dep.valor_contabil(db, bem) + m.valor_capitalizar), usuario_id,
            origem="MANUTENCAO", origem_id=m.id)
        m.ajuste_id = ajuste.id
    bem_info(db, bem).situacao_uso = m.situacao_anterior or "EM_USO"
    meses = MESES_PERIODICIDADE.get(m.periodicidade)
    if meses and m.tipo == "PREVENTIVA":
        proxima = somar_meses(m.data_programada, meses)
        while proxima <= dados.data_conclusao:
            proxima = somar_meses(proxima, meses)
        m.proxima_execucao = proxima
        nova = ManutencaoBem(filial_id=m.filial_id, numero=proximo_numero(db, m.filial_id, "PAT-MAN"),
                             bem_id=m.bem_id, tipo=m.tipo, periodicidade=m.periodicidade, equipe=m.equipe,
                             data_programada=proxima, pecas_previstas=m.pecas_previstas,
                             custo_estimado=m.custo_estimado, proxima_execucao=somar_meses(proxima, meses),
                             status="PROGRAMADA", anterior_id=m.id, usuario_id=usuario_id)
        for s in m.servicos:
            if s.status == "CONCLUIDO":
                prazo = proxima + (s.prazo - m.data_programada) if s.prazo else None
                nova.servicos.append(ServicoManutencao(tarefa=s.tarefa, responsavel=s.responsavel, prazo=prazo,
                                                       status="PENDENTE"))
        db.add(nova)
        db.flush()
        evento(db, "MANUTENCAO", nova.id, "Programada", f"Próxima preventiva após a manutenção {m.numero}",
               nova.filial_id, usuario_id)
    evento(db, "MANUTENCAO", m.id, "Concluída", f"Custo {m.custo_real}"
           + (f"; {m.valor_capitalizar} capitalizável (ajuste {ajuste.numero})" if ajuste else ""),
           m.filial_id, usuario_id)
    db.flush()
    return m


def cancelar_manutencao(db: Session, m: ManutencaoBem, motivo: str, usuario_id: int) -> ManutencaoBem:
    if m.status not in ("PROGRAMADA", "EM_EXECUCAO"):
        raise RegraNegocio(f"Manutenção {m.status.lower()} não pode ser cancelada")
    if m.status == "EM_EXECUCAO":
        bem_info(db, db.get(Bem, m.bem_id)).situacao_uso = m.situacao_anterior or "EM_USO"
    m.status, m.motivo = "CANCELADA", motivo
    evento(db, "MANUTENCAO", m.id, "Cancelada", motivo, m.filial_id, usuario_id)
    db.flush()
    return m


def _manutencao_resumo(db: Session, m: ManutencaoBem) -> dict:
    bem = db.get(Bem, m.bem_id)
    return {"origem": "PATRIMONIO", "id": m.id, "numero": m.numero, "bem_id": m.bem_id,
            "bem": f"{bem.plaqueta} - {bem.descricao}", "tipo": m.tipo, "data_programada": m.data_programada,
            "status": m.status, "equipe": m.equipe,
            "custo": m.custo_real if m.custo_real is not None else m.custo_estimado,
            "atrasada": m.status == "PROGRAMADA" and m.data_programada < date.today()}


def proximas_manutencoes(db: Session, filiais: list[int], bem_ids: list[int], dias: int = 30) -> list[dict]:
    """Programadas até `dias` à frente (e as atrasadas), do patrimônio e dos módulos integrados."""
    limite = date.today() + timedelta(days=dias)
    proprias = [_manutencao_resumo(db, m) for m in db.scalars(select(ManutencaoBem).where(
        ManutencaoBem.filial_id.in_(filiais), ManutencaoBem.bem_id.in_(bem_ids or [0]),
        ManutencaoBem.status == "PROGRAMADA", ManutencaoBem.data_programada <= limite)
        .order_by(ManutencaoBem.data_programada))]
    from app.modules.patrimonio import integracoes
    return sorted(proprias + integracoes.proximas_manutencoes(db, filiais, bem_ids),
                  key=lambda x: x["data_programada"])


def manutencoes_do_bem(db: Session, bem_id: int) -> list[dict]:
    proprias = [_manutencao_resumo(db, m) for m in db.scalars(select(ManutencaoBem).where(
        ManutencaoBem.bem_id == bem_id).order_by(ManutencaoBem.data_programada.desc()))]
    from app.modules.patrimonio import integracoes
    return proprias + integracoes.manutencoes_do_bem(db, bem_id)


# ==== painel e relatórios (ERP-0220, ERP-0231) ===========================================

def _bens_na_data(db: Session, filiais: list[int], data_corte: date, grupo_id: int | None = None):
    st = select(Bem).where(Bem.filial_id.in_(filiais), Bem.data_aquisicao <= data_corte,
                           (Bem.status == "ATIVO") | (Bem.data_baixa > data_corte)).order_by(Bem.plaqueta)
    if grupo_id:
        st = st.where(Bem.grupo_id == grupo_id)
    return list(db.scalars(st))


def posicao(db: Session, filiais: list[int], data_corte: date, grupo_id: int | None = None) -> dict:
    linhas, por_conta = [], {}
    for bem in _bens_na_data(db, filiais, data_corte, grupo_id):
        r = resumo_bem(db, bem, data_corte)
        conta_id = bem.grupo.conta_ativo_id
        linhas.append({"bem_id": bem.id, "plaqueta": bem.plaqueta, "descricao": bem.descricao,
                       "grupo": f"{bem.grupo.codigo} - {bem.grupo.descricao}", "localizacao": bem.localizacao,
                       "data_aquisicao": bem.data_aquisicao, "valor_original": r["valor_bruto"],
                       "depreciacao": r["depreciacao_acumulada"], "valor_liquido": r["valor_contabil"],
                       "responsavel": r["responsavel"], "conta_id": conta_id})
        tot = por_conta.setdefault(conta_id, {"valor_original": ZERO, "depreciacao": ZERO, "valor_liquido": ZERO,
                                              "bens": 0})
        tot["valor_original"] += r["valor_bruto"]
        tot["depreciacao"] += r["depreciacao_acumulada"]
        tot["valor_liquido"] += r["valor_contabil"]
        tot["bens"] += 1
    totais = {k: q(sum((t[k] for t in por_conta.values()), ZERO)) for k in ("valor_original", "depreciacao",
                                                                          "valor_liquido")}
    return {"data_corte": data_corte, "bens": linhas, "por_conta": por_conta, "totais": totais,
            "bens_sem_localizacao": [ln for ln in linhas if not ln["localizacao"]]}


def detalhamento_contas(db: Session, coligada_id: int, filiais: list[int], data_corte: date) -> list[dict]:
    """Saldo patrimonial por conta do ativo × saldo contábil da conta (conciliação)."""
    pos = posicao(db, filiais, data_corte)
    saldos = {ln["conta_id"]: ln for ln in contabil.balancete(db, coligada_id, date(1900, 1, 1), data_corte, filiais)}
    linhas = []
    for conta_id, tot in pos["por_conta"].items():
        if conta_id is None:
            linhas.append({"conta": "(grupo sem conta contábil)", "saldo": q(tot["valor_original"]),
                           "saldo_contabil": None, "diferenca": None, "bens": tot["bens"],
                           "historico": "Bens de grupos sem conta não são contabilizados"})
            continue
        conta = db.get(PlanoConta, conta_id)
        contabil_ = saldos.get(conta_id)
        saldo_ctb = contabil_["saldo_atual"] if contabil_ else ZERO
        linhas.append({"conta": f"{conta.codigo} - {conta.descricao}", "saldo": q(tot["valor_original"]),
                       "saldo_contabil": saldo_ctb, "diferenca": q(tot["valor_original"] - saldo_ctb),
                       "bens": tot["bens"], "historico": f"{tot['bens']} bem(ns); líquido {q(tot['valor_liquido'])}"})
    return linhas


def movimentacao(db: Session, filiais: list[int], inicio: date, fim: date) -> dict:
    aq = db.scalars(select(Aquisicao).where(Aquisicao.filial_id.in_(filiais), Aquisicao.status == "INCORPORADA",
                                            Aquisicao.data_incorporacao.between(inicio, fim)))
    bx = db.scalars(select(BaixaPatrimonial).where(BaixaPatrimonial.filial_id.in_(filiais),
                                                   BaixaPatrimonial.status == "BAIXADA",
                                                   BaixaPatrimonial.data_baixa.between(inicio, fim)))
    aj = db.scalars(select(AjustePatrimonial).where(AjustePatrimonial.filial_id.in_(filiais),
                                                    AjustePatrimonial.status == "APROVADO",
                                                    AjustePatrimonial.data_vigencia.between(inicio, fim)))
    tr = db.scalars(select(TransferenciaBem).where(TransferenciaBem.filial_id.in_(filiais),
                                                   TransferenciaBem.status == "EFETIVADA",
                                                   TransferenciaBem.data_efetiva.between(inicio, fim)))
    dp = Decimal(db.scalar(select(func.coalesce(func.sum(Depreciacao.valor), 0)).join(Bem).where(
        Bem.filial_id.in_(filiais), (Depreciacao.ano * 100 + Depreciacao.mes).between(
            inicio.year * 100 + inicio.month, fim.year * 100 + fim.month))))
    return {
        "aquisicoes": [{"numero": a.numero, "data": a.data_incorporacao, "descricao": a.descricao, "tipo": a.tipo,
                        "valor": custo_elegivel(a)} for a in aq],
        "baixas": [{"numero": b.numero, "data": b.data_baixa, "bem_id": b.bem_id, "tipo": b.tipo_baixa,
                    "valor_contabil": b.valor_contabil_liquido, "resultado": b.resultado} for b in bx],
        "ajustes": [{"numero": a.numero, "data": a.data_vigencia, "bem_id": a.bem_id, "tipo": a.tipo_alteracao,
                     "delta": q(a.valor_proposto - a.valor_anterior)} for a in aj],
        "transferencias": [{"numero": t.numero, "data": t.data_efetiva, "bens": len(t.itens),
                            "destino": _descricao_destino(db, t)} for t in tr],
        "depreciacao_periodo": q(dp),
    }


def painel(db: Session, coligada_id: int, filiais: list[int]) -> dict:
    hoje = date.today()
    pos = posicao(db, filiais, hoje)
    ativos = [db.get(Bem, ln["bem_id"]) for ln in pos["bens"]]
    infos = {i.bem_id: i for i in db.scalars(select(BemInfo).where(BemInfo.bem_id.in_([b.id for b in ativos])))}
    ociosos = sum(1 for b in ativos if infos.get(b.id) and infos[b.id].situacao_uso == "OCIOSO")
    inv = db.scalar(select(InventarioPatrimonial).where(InventarioPatrimonial.filial_id.in_(filiais),
                                                        InventarioPatrimonial.status == "CONCLUIDO")
                    .order_by(InventarioPatrimonial.concluido_em.desc()).limit(1))
    p = parametros(db, coligada_id)
    vencendo = list(db.scalars(select(Seguro).where(
        Seguro.filial_id.in_(filiais), Seguro.status == "VIGENTE",
        Seguro.fim_vigencia.between(hoje, hoje + timedelta(days=p.dias_alerta_seguro)))))
    segurados = set(db.scalars(select(CoberturaSeguro.bem_id).join(Seguro).where(
        Seguro.status == "VIGENTE", Seguro.fim_vigencia >= hoje)))
    proximas = proximas_manutencoes(db, filiais, [b.id for b in ativos])
    pend = {
        "Aquisições em aprovação": db.scalar(select(func.count()).select_from(Aquisicao).where(
            Aquisicao.filial_id.in_(filiais), Aquisicao.status == "EM_APROVACAO")),
        "Obras em andamento": db.scalar(select(func.count()).select_from(Aquisicao).where(
            Aquisicao.filial_id.in_(filiais), Aquisicao.status == "EM_ANDAMENTO")),
        "Ajustes na controladoria": db.scalar(select(func.count()).select_from(AjustePatrimonial).where(
            AjustePatrimonial.filial_id.in_(filiais), AjustePatrimonial.status == "EM_APROVACAO")),
        "Baixas em aprovação": db.scalar(select(func.count()).select_from(BaixaPatrimonial).where(
            BaixaPatrimonial.filial_id.in_(filiais), BaixaPatrimonial.status == "EM_APROVACAO")),
        "Transferências aguardando aceite": db.scalar(select(func.count()).select_from(TransferenciaBem).where(
            TransferenciaBem.filial_id.in_(filiais), TransferenciaBem.status == "ENVIADA")),
        "Manutenções em execução": db.scalar(select(func.count()).select_from(ManutencaoBem).where(
            ManutencaoBem.filial_id.in_(filiais), ManutencaoBem.status == "EM_EXECUCAO")),
    }
    # indicadores: valor por conta na data de corte × fim do mês anterior
    anterior = hoje.replace(day=1) - timedelta(days=1)
    pos_ant = posicao(db, filiais, anterior)
    indicadores = []
    for conta_id, tot in pos["por_conta"].items():
        conta = db.get(PlanoConta, conta_id) if conta_id else None
        antes = pos_ant["por_conta"].get(conta_id, {}).get("valor_liquido", ZERO)
        valor = q(tot["valor_liquido"])
        indicadores.append({"data_corte": hoje, "conta": f"{conta.codigo} - {conta.descricao}" if conta else "(sem conta)",
                            "valor": valor, "anterior": q(antes),
                            "variacao": None if not antes else q((valor - antes) / antes * 100)})
    return {
        "valor_bruto_total": pos["totais"]["valor_original"], "depreciacao_acumulada": pos["totais"]["depreciacao"],
        "valor_liquido": pos["totais"]["valor_liquido"],
        "valor_residual": q(sum((dep.residual(db, b) for b in ativos), ZERO)),
        "ativos_em_uso": len(ativos) - ociosos, "bens_ociosos": ociosos, "bens_total": len(ativos),
        "bens_sem_localizacao": len(pos["bens_sem_localizacao"]), "bens_sem_seguro": sum(
            1 for b in ativos if b.id not in segurados),
        "divergencias_inventario": resumo_inventario(inv)["divergencias"] if inv else 0,
        "ultimo_inventario": inv.numero if inv else None,
        "seguros_vencendo": [{"apolice": s.apolice, "seguradora": s.seguradora, "fim_vigencia": s.fim_vigencia}
                             for s in vencendo],
        "proximas_manutencoes": proximas, "pendencias": pend, "indicadores": indicadores,
    }
