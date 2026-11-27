"""Motor de movimentos (compras, vendas, estoque). Funções sem commit: a rota confirma a transação."""
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, chave_nfe_valida, cfop_valido, q, ratear, so_digitos, CODIGO_UF
from app.config import settings
from app.modules.cadastros.models import CondicaoPagamento, NaturezaFinanceira, Parceiro, Produto, Vendedor
from app.modules.contabil import service as contabil
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero
from app.modules.estoque import service as estoque
from app.modules.estoque.models import LocalEstoque
from app.modules.financeiro import service as financeiro
from app.modules.fiscal import calculo
from app.modules.fiscal import nfe
from app.modules.fiscal import service as fiscal
from app.modules.movimentos.models import (
    ABERTO, APROVADO, ATENDIDO, ATENDIDO_PARCIAL, CAMPOS_ALIQ_ITEM, CAMPOS_VALOR_ITEM, CANCELADO, CONCLUIDO, ENCERRADO,
    ItemTabelaPreco, Movimento, MovimentoItem, TabelaPreco, TipoMovimento,
)
from app.modules.movimentos.schemas import AtenderIn, ItemIn, MovimentoIn

ORIGEM = "MOVIMENTO"
PRAZO_CANCELAMENTO_NFE = timedelta(hours=24)
CAMPOS_TOTAIS = (
    ("valor_desconto", "valor_desconto"), ("valor_frete", "valor_frete"), ("valor_seguro", "valor_seguro"),
    ("valor_outras", "valor_outras"), ("bc_icms", "bc_icms"), ("valor_icms", "valor_icms"),
    ("valor_icms_desonerado", "valor_icms_desonerado"),
    ("bc_icms_st", "bc_icms_st"), ("valor_icms_st", "valor_icms_st"), ("valor_ipi", "valor_ipi"),
    ("valor_pis", "valor_pis"), ("valor_cofins", "valor_cofins"), ("valor_difal", "valor_difal"),
    ("valor_fcp_destino", "valor_fcp_destino"), ("valor_cbs", "valor_cbs"), ("valor_ibs", "valor_ibs"),
    ("valor_total", "valor_total"),
)


# ---- Auxiliares de validação ------------------------------------------------

CST_EXIGE_CEST = {"10", "30", "60", "70", "201", "202", "203", "500"}  # claude-2 — rejeição 806 (NT 2015.003)

def _tipo(db: Session, tipo_id: int) -> TipoMovimento:
    tipo = db.get(TipoMovimento, tipo_id)
    if tipo is None or not tipo.ativo:
        raise RegraNegocio("Tipo de movimento não encontrado ou inativo")
    return tipo


def _tem_efeitos(tipo: TipoMovimento) -> bool:
    return (tipo.efeito_estoque, tipo.efeito_financeiro, tipo.efeito_fiscal) != ("NENHUM", "NENHUM", "NENHUM") \
        or tipo.devolucao


def _parceiro(db: Session, tipo: TipoMovimento, parceiro_id: int | None, coligada_id: int) -> Parceiro | None:
    if tipo.tipo_parceiro == "NENHUM":
        if parceiro_id:
            raise RegraNegocio(f"Tipo {tipo.codigo} não admite cliente/fornecedor")
        return None
    if not parceiro_id:
        raise RegraNegocio(f"Informe o {'cliente' if tipo.tipo_parceiro == 'CLIENTE' else 'fornecedor'}")
    parceiro = db.get(Parceiro, parceiro_id)
    if parceiro is None or not parceiro.ativo or parceiro.coligada_id not in (None, coligada_id):
        raise RegraNegocio("Cliente/fornecedor não encontrado, inativo ou de outra coligada")
    if tipo.tipo_parceiro == "CLIENTE" and not parceiro.eh_cliente:
        raise RegraNegocio(f"{parceiro.nome} não está cadastrado como cliente")
    if tipo.tipo_parceiro == "FORNECEDOR" and not parceiro.eh_fornecedor:
        raise RegraNegocio(f"{parceiro.nome} não está cadastrado como fornecedor")
    return parceiro


def _local_padrao(db: Session, filial_id: int) -> int:
    local = db.scalar(select(LocalEstoque.id).where(LocalEstoque.filial_id == filial_id, LocalEstoque.ativo)
                      .order_by(LocalEstoque.id).limit(1))
    if local is None:
        raise RegraNegocio("Cadastre um local de estoque para a filial")
    return local


def _validar_chave_terceiro(chave: str, parceiro: Parceiro, numero: int, serie: str, modelo: str) -> str:
    chave = so_digitos(chave)
    if not chave_nfe_valida(chave):
        raise RegraNegocio("Chave de acesso inválida (dígito verificador ou tamanho)")
    if chave[:2] != CODIGO_UF[parceiro.uf]:
        raise RegraNegocio(f"Chave de acesso de outra UF (esperado {parceiro.uf})")
    if parceiro.tipo_pessoa == "J" and chave[6:20] != parceiro.cpf_cnpj:
        raise RegraNegocio("CNPJ da chave de acesso não é o do fornecedor")
    if chave[20:22] != modelo:
        raise RegraNegocio(f"Modelo da chave ({chave[20:22]}) diferente do tipo de movimento ({modelo})")
    if int(chave[22:25]) != int(serie) or int(chave[25:34]) != numero:
        raise RegraNegocio("Série/número da chave de acesso não conferem com o documento")
    return chave


def preco_sugerido(db: Session, tipo: TipoMovimento, produto: Produto, tabela_id: int | None, data: date) -> Decimal:
    if tipo.usa_preco == "CUSTO":
        return produto.custo
    if tabela_id:
        tabela = db.get(TabelaPreco, tabela_id)
        if tabela and tabela.ativa and (not tabela.vigencia_inicio or tabela.vigencia_inicio <= data) and (
                not tabela.vigencia_fim or data <= tabela.vigencia_fim):
            preco = db.scalar(select(ItemTabelaPreco.preco).where(
                ItemTabelaPreco.tabela_id == tabela_id, ItemTabelaPreco.produto_id == produto.id))
            if preco is not None:
                return preco
    return produto.preco_venda


def _totalizar(mov: Movimento) -> None:
    # `or ZERO`: em documentos sem cálculo fiscal (ajuste de estoque, p. ex.) os campos de imposto
    # do item seguem vazios na memória até o INSERT aplicar o default do banco.
    mov.valor_produtos = q(sum((i.valor_bruto for i in mov.itens), ZERO))
    for campo_mov, campo_item in CAMPOS_TOTAIS:
        setattr(mov, campo_mov, q(sum(((getattr(i, campo_item) or ZERO) for i in mov.itens), ZERO)))


# ---- Inclusão / alteração ---------------------------------------------------

def salvar(db: Session, filial: Filial, dados: MovimentoIn, mov: Movimento | None = None) -> Movimento:
    if mov is not None:
        if mov.status != ABERTO:
            raise RegraNegocio("Somente documentos em aberto podem ser alterados")
        if mov.tipo_id != dados.tipo_id:
            raise RegraNegocio("O tipo de movimento não pode ser alterado")
    tipo = _tipo(db, dados.tipo_id)
    if tipo.devolucao:
        raise RegraNegocio("Devoluções são geradas a partir do documento de origem")
    parceiro = _parceiro(db, tipo, dados.parceiro_id, filial.coligada_id)
    hoje = date.today()
    entrada_saida = dados.data_entrada_saida or dados.data_emissao
    if entrada_saida < dados.data_emissao:
        raise RegraNegocio("Data de entrada/saída anterior à emissão")
    if tipo.efeito_fiscal != "NENHUM" and dados.data_emissao > hoje:
        raise RegraNegocio("Documento fiscal não pode ter emissão futura")
    if tipo.documento_terceiro and entrada_saida > hoje:
        raise RegraNegocio("Data de entrada não pode ser futura")

    destino = db.get(TipoMovimento, tipo.tipo_destino_id) if tipo.tipo_destino_id else None
    precisa_condicao = tipo.efeito_financeiro != "NENHUM" or (destino and destino.efeito_financeiro != "NENHUM")
    from app.modules.modulos_empresa import service as modulos  # claude-2 — módulos em uso por filial
    precisa_condicao = precisa_condicao and modulos.ativo(db, filial.id, "FINANCEIRO")  # claude-2
    condicao = None
    if dados.condicao_pagamento_id:
        condicao = db.get(CondicaoPagamento, dados.condicao_pagamento_id)
        if condicao is None or not condicao.ativo:
            raise RegraNegocio("Condição de pagamento não encontrada ou inativa")
    elif precisa_condicao:
        raise RegraNegocio("Informe a condição de pagamento")

    natureza_id = dados.natureza_id or tipo.natureza_id
    if natureza_id:
        natureza = db.get(NaturezaFinanceira, natureza_id)
        financeiro_tipo = tipo.efeito_financeiro if tipo.efeito_financeiro != "NENHUM" else (
            destino.efeito_financeiro if destino else "NENHUM")
        esperado = {"RECEBER": "RECEITA", "PAGAR": "DESPESA"}.get(financeiro_tipo)
        if natureza is None or not natureza.ativo or (esperado and natureza.tipo != esperado):
            raise RegraNegocio("Natureza financeira inválida para o documento")

    vendedor = None
    if dados.vendedor_id:
        vendedor = db.get(Vendedor, dados.vendedor_id)
        if vendedor is None or not vendedor.ativo:
            raise RegraNegocio("Vendedor não encontrado ou inativo")

    if dados.tabela_preco_id:
        tabela = db.get(TabelaPreco, dados.tabela_preco_id)
        if tabela is None or not tabela.ativa:
            raise RegraNegocio("Tabela de preço não encontrada ou inativa")

    estoque_tipo = tipo.efeito_estoque if tipo.efeito_estoque != "NENHUM" else (
        destino.efeito_estoque if destino else "NENHUM")
    local_id, local_destino_id = dados.local_id, None
    if estoque_tipo != "NENHUM" and not modulos.ativo(db, filial.id, "ESTOQUE"):  # claude-2 — estoque desligado:
        if local_id:  # claude-2 — o local é opcional (só confere se informado)
            estoque.validar_local(db, local_id, filial.id)  # claude-2
    elif estoque_tipo != "NENHUM":
        local_id = local_id or _local_padrao(db, filial.id)
        estoque.validar_local(db, local_id, filial.id)
    if tipo.efeito_estoque == "TRANSFERENCIA":
        if not dados.local_destino_id or dados.local_destino_id == local_id:
            raise RegraNegocio("Transferência exige local de destino diferente do de origem")
        estoque.validar_local(db, dados.local_destino_id, filial.id)
        local_destino_id = dados.local_destino_id

    numero, serie, chave = (mov.numero, mov.serie, mov.chave_acesso) if mov else (None, None, None)
    if tipo.documento_terceiro:
        if not dados.numero or dados.serie is None:
            raise RegraNegocio("Informe número e série da nota do fornecedor")
        numero, serie = dados.numero, dados.serie
        if tipo.modelo == "55":
            if not dados.chave_acesso:
                raise RegraNegocio("Informe a chave de acesso da NF-e do fornecedor")
            chave = _validar_chave_terceiro(dados.chave_acesso, parceiro, numero, serie, tipo.modelo)
        from app.modules.core.models import Filial as _Filial
        mesma_empresa = select(_Filial.id).where(_Filial.coligada_id == filial.coligada_id)
        duplicado = select(func.count()).select_from(Movimento).join(TipoMovimento).where(
            Movimento.parceiro_id == parceiro.id, TipoMovimento.documento_terceiro, Movimento.serie == serie,
            Movimento.numero == numero, Movimento.status != CANCELADO,
            Movimento.filial_id.in_(mesma_empresa))  # a mesma nota do fornecedor pode ir para outra empresa do grupo
        if mov is not None:
            duplicado = duplicado.where(Movimento.id != mov.id)
        if db.scalar(duplicado):
            raise RegraNegocio(f"Nota {numero} série {serie} deste fornecedor já foi lançada")
    elif mov is None and not tipo.emite_nfe:
        numero, serie = proximo_numero(db, filial.id, f"TMOV-{tipo.id}"), tipo.serie

    if mov is None:
        mov = Movimento(filial_id=filial.id, tipo_id=tipo.id, status=ABERTO)
        db.add(mov)
    mov.tipo = tipo
    mov.numero, mov.serie, mov.chave_acesso = numero, serie, chave
    mov.data_emissao, mov.data_entrada_saida = dados.data_emissao, entrada_saida
    mov.parceiro, mov.parceiro_id = parceiro, parceiro.id if parceiro else None
    mov.vendedor_id, mov.condicao_pagamento_id = dados.vendedor_id, dados.condicao_pagamento_id
    mov.condicao_pagamento = condicao
    mov.tabela_preco_id, mov.natureza_id = dados.tabela_preco_id, natureza_id
    mov.local_id, mov.local_destino_id = local_id, local_destino_id
    mov.modalidade_frete, mov.observacao = dados.modalidade_frete, dados.observacao
    _montar_itens(db, filial, mov, tipo, parceiro, vendedor, dados)
    db.flush()
    return mov


def _montar_itens(db: Session, filial: Filial, mov: Movimento, tipo: TipoMovimento, parceiro: Parceiro | None,
                  vendedor: Vendedor | None, dados: MovimentoIn) -> None:
    mov.itens.clear()
    db.flush()
    fiscal_doc = tipo.efeito_fiscal != "NENHUM"
    from app.modules.modulos_empresa import service as modulos  # claude-2
    usa_estoque = modulos.ativo(db, filial.id, "ESTOQUE")  # claude-2 — desligado: produto sem controle de estoque também vale
    itens, produtos = [], []
    for n, d in enumerate(dados.itens, start=1):
        produto = db.get(Produto, d.produto_id)
        if produto is None or not produto.ativo or produto.coligada_id not in (None, filial.coligada_id):
            raise RegraNegocio(f"Item {n}: produto não encontrado ou inativo")
        if produto.tipo == "SERVICO" and (fiscal_doc or tipo.efeito_estoque != "NENHUM"):
            raise RegraNegocio(f"Item {n}: serviço não pode compor nota de mercadoria/estoque (sujeito ao ISS)")
        if tipo.efeito_estoque != "NENHUM" and not produto.controla_estoque and usa_estoque:  # claude-2 (usa_estoque)
            raise RegraNegocio(f"Item {n}: produto {produto.codigo} não controla estoque")
        preco = d.preco_unitario if d.preco_unitario is not None else preco_sugerido(
            db, tipo, produto, dados.tabela_preco_id, dados.data_emissao)
        if preco <= 0 and (fiscal_doc or tipo.efeito_financeiro != "NENHUM" or tipo.efeito_estoque == "ENTRADA"):
            raise RegraNegocio(f"Item {n}: preço/custo de {produto.codigo} deve ser maior que zero")
        if vendedor and d.desconto_percentual > vendedor.desconto_maximo:
            raise RegraNegocio(f"Item {n}: desconto de {d.desconto_percentual}% acima do máximo do vendedor "
                               f"({vendedor.desconto_maximo}%)")
        bruto = q(d.quantidade * preco)
        desconto = q(bruto * d.desconto_percentual / 100)
        itens.append(MovimentoItem(item=n, produto=produto, produto_id=produto.id, quantidade=d.quantidade,
                                   preco_unitario=preco, valor_bruto=bruto, desconto_percentual=d.desconto_percentual,
                                   valor_desconto=desconto, valor_total=bruto - desconto, origem=produto.origem))
        produtos.append((produto, d))

    pesos = [i.valor_bruto for i in itens]
    for campo, total in (("valor_frete", dados.valor_frete), ("valor_seguro", dados.valor_seguro),
                         ("valor_outras", dados.valor_outras)):
        for item, parte in zip(itens, ratear(total, pesos)):
            setattr(item, campo, parte)

    operacao = tipo.efeito_fiscal if fiscal_doc else ("SAIDA" if tipo.classe == "VENDA" else "ENTRADA")
    from app.modules.modulos_empresa import service as modulos  # claude-2 — fiscal desligado: sem impostos nem CFOP
    usa_fiscal = modulos.ativo(db, filial.id, "FISCAL")  # claude-2
    if tipo.calcula_impostos and parceiro is not None and usa_fiscal:  # claude-2
        ctx = fiscal.contexto(db, operacao, filial, parceiro, getattr(dados, "data_emissao", None))  # claude-2
        if (fiscal_doc and not tipo.documento_terceiro and operacao == "SAIDA" and ctx.uf_origem != ctx.uf_destino
                and ctx.dest_contribuinte == 9 and not ctx.dest_consumidor_final):  # claude-2 — rejeição 696
            raise RegraNegocio(f"Venda para outro estado a quem não é contribuinte do ICMS: marque o cliente "
                               f"{parceiro.nome} como consumidor final (a SEFAZ rejeita com 696)")
        for item, (produto, d) in zip(itens, produtos):
            regra = fiscal.resolver_regra(db, operacao=operacao, tipo_id=tipo.id, uf_destino=ctx.uf_destino,
                                          produto=produto, contribuinte=ctx.dest_contribuinte, filial=filial,
                                          data=getattr(dados, "data_emissao", None))
            regra_calc = fiscal.regra_calculo(regra)
            res = calculo.calcular(ctx, regra_calc, produto.origem, calculo.Valores(
                item.valor_bruto, item.valor_desconto, item.valor_frete, item.valor_seguro, item.valor_outras))
            for campo, valor in vars(res).items():
                if campo != "avisos" and hasattr(item, campo):
                    setattr(item, campo, valor)
            if fiscal_doc and not tipo.documento_terceiro:  # claude-2 — conferências que a SEFAZ faria
                from app.modules.fiscal import referencias
                if (item.cst_icms or "") in CST_EXIGE_CEST and not produto.cest:  # rejeição 806
                    sug = ", ".join(f"{s['cest']} ({s['descricao'][:40]})" for s in referencias.cest_sugeridos(produto.ncm, 3))
                    raise RegraNegocio(f"Item {item.item}: o produto {produto.codigo} (NCM {produto.ncm}) precisa do CEST "
                                       f"para a CST {item.cst_icms} (substituição tributária). Informe no cadastro do "
                                       "produto" + (f". Pelo Convênio 142/2018: {sug}" if sug else ""))
                erro_cest = referencias.conferir_cest(produto.cest, produto.ncm)
                if erro_cest:
                    raise RegraNegocio(f"Item {item.item}, produto {produto.codigo}: {erro_cest}")
            if d.impostos is not None:
                if not tipo.documento_terceiro:
                    raise RegraNegocio("Impostos só podem ser informados em notas de terceiros")
                _aplicar_impostos_informados(item, d, regra_calc, filial, ctx)
    elif fiscal_doc:
        interestadual = parceiro is not None and parceiro.uf != filial.uf
        cfop = tipo.cfop_interestadual if interestadual else tipo.cfop_interno
        for item in itens:
            item.cfop = cfop
            item.cst_icms = "102" if filial.crt in (1, 2) else "41"
            item.cst_pis = item.cst_cofins = "49" if operacao == "SAIDA" else "98"
    if fiscal_doc and usa_fiscal:  # claude-2
        interestadual = parceiro is not None and parceiro.uf != filial.uf
        for item in itens:
            if not item.cfop or not cfop_valido(item.cfop, tipo.efeito_fiscal, interestadual):
                raise RegraNegocio(f"Item {item.item}: CFOP '{item.cfop}' inválido para "
                                   f"{tipo.efeito_fiscal.lower()} {'interestadual' if interestadual else 'interna'}")
    mov.itens.extend(itens)
    _totalizar(mov)
    if mov.valor_total <= 0 and (fiscal_doc or tipo.efeito_financeiro != "NENHUM"):
        raise RegraNegocio("Valor total do documento deve ser maior que zero")


def _aplicar_impostos_informados(item: MovimentoItem, d: ItemIn, regra: calculo.Regra, filial: Filial,
                                 ctx: calculo.Contexto) -> None:
    imp = d.impostos
    item.bc_icms, item.aliq_icms, item.valor_icms = imp.bc_icms, imp.aliq_icms, imp.valor_icms
    item.bc_icms_st, item.valor_icms_st = imp.bc_icms_st, imp.valor_icms_st
    item.aliq_ipi, item.valor_ipi = imp.aliq_ipi, imp.valor_ipi
    item.bc_ipi = item.valor_bruto - item.valor_desconto + item.valor_frete + item.valor_seguro + item.valor_outras \
        if imp.valor_ipi else ZERO
    item.credito_icms = imp.valor_icms if regra.credita_icms and filial.crt == 3 else ZERO
    base_op = item.valor_bruto - item.valor_desconto + item.valor_frete + item.valor_seguro + item.valor_outras
    if item.credito_pis_cofins:
        item.bc_pis = item.bc_cofins = q(base_op - item.valor_icms)
        item.valor_pis = q(item.bc_pis * item.aliq_pis / 100)
        item.valor_cofins = q(item.bc_cofins * item.aliq_cofins / 100)
    item.valor_total = q(base_op + item.valor_ipi + item.valor_icms_st)


# ---- Aprovação e conclusão --------------------------------------------------

def _verificar_credito(db: Session, mov: Movimento) -> None:
    from app.modules.modulos_empresa import service as modulos  # claude-2 — sem financeiro, sem análise de crédito
    if not modulos.ativo(db, mov.filial_id, "FINANCEIRO"):  # claude-2
        return  # claude-2
    if mov.tipo.verifica_credito and mov.parceiro and mov.condicao_pagamento and not mov.condicao_pagamento.a_vista:
        financeiro.analisar_credito(db, mov.parceiro, mov.valor_total,  # claude-2 — CL03: crédito na empresa
                                    coligada_id=db.get(Filial, mov.filial_id).coligada_id)


def aprovar(db: Session, mov: Movimento) -> Movimento:
    if not mov.tipo.exige_aprovacao:
        raise RegraNegocio(f"Tipo {mov.tipo.codigo} não exige aprovação")
    if mov.status != ABERTO:
        raise RegraNegocio(f"Documento com status {mov.status} não pode ser aprovado")
    _verificar_credito(db, mov)
    mov.status = APROVADO
    db.flush()
    return mov


def reabrir(db: Session, mov: Movimento) -> Movimento:
    if mov.status != APROVADO or any(i.quantidade_atendida for i in mov.itens):
        raise RegraNegocio("Somente documentos aprovados e sem atendimento podem voltar para em aberto")
    mov.status = ABERTO
    db.flush()
    return mov


def _validar_para_nfe(mov: Movimento, filial: Filial) -> None:
    hoje = date.today()
    if not filial.inscricao_estadual:
        raise RegraNegocio("Filial sem inscrição estadual não pode emitir NF-e")
    if mov.data_emissao > hoje or (hoje - mov.data_emissao).days > 30:
        raise RegraNegocio("Data de emissão da NF-e deve estar entre hoje e os últimos 30 dias")
    p = mov.parceiro
    faltando = [nome for nome, valor in (("logradouro", p.logradouro), ("cidade", p.cidade),
                                         ("código IBGE do município", p.codigo_ibge), ("CEP", p.cep)) if not valor]
    if faltando:
        raise RegraNegocio(f"Cadastro de {p.nome} incompleto para NF-e: {', '.join(faltando)}")
    if p.codigo_ibge[:2] != CODIGO_UF[p.uf]:
        raise RegraNegocio(f"Código IBGE do município de {p.nome} não pertence à UF {p.uf}")


def concluir(db: Session, filial: Filial, mov: Movimento) -> Movimento:
    tipo = mov.tipo
    if not _tem_efeitos(tipo):
        raise RegraNegocio("Documento sem efeitos (pedido): utilize o faturamento")
    esperado = APROVADO if tipo.exige_aprovacao else ABERTO
    if mov.status != esperado:
        raise RegraNegocio(f"Documento precisa estar {esperado.lower()} para ser concluído (atual: {mov.status})")
    data_ref = mov.data_entrada_saida if tipo.efeito_fiscal == "ENTRADA" else mov.data_emissao
    from app.modules.modulos_empresa import service as modulos  # claude-2
    usa_fiscal = modulos.ativo(db, filial.id, "FISCAL")  # claude-2 — fiscal desligado: sem apuração e sem NF-e
    if tipo.efeito_fiscal != "NENHUM" and usa_fiscal:  # claude-2
        fiscal.exigir_periodo_aberto(db, filial.id, data_ref)
    if tipo.emite_nfe and usa_fiscal:  # claude-2
        _validar_para_nfe(mov, filial)
    usa_estoque = modulos.ativo(db, filial.id, "ESTOQUE")  # claude-2
    if not tipo.exige_aprovacao and tipo.efeito_financeiro == "RECEBER" and modulos.ativo(db, filial.id, "FINANCEIRO"):  # claude-2
        _verificar_credito(db, mov)
    if tipo.emite_nfe and mov.numero is None:
        mov.numero = proximo_numero(db, filial.id, f"NFE-{tipo.modelo}-{tipo.serie}")
        mov.serie = tipo.serie
    agora = datetime.now()
    mov.data_conclusao = agora
    historico = f"{tipo.codigo} {mov.numero or ''} {mov.parceiro_nome or ''}".strip()
    origem_itens = {i.id: i for i in _origem(db, mov).itens} if mov.movimento_origem_id else {}

    # estoque
    custo_total = ZERO
    for it in mov.itens:
        produto = it.produto
        if not usa_estoque and tipo.efeito_estoque != "NENHUM":  # claude-2 — estoque desligado: custo do cadastro, sem saldo
            it.custo_unitario = q(produto.custo or ZERO, 4)  # claude-2
            custo_total += q(it.quantidade * it.custo_unitario)  # claude-2
            continue  # claude-2
        if tipo.efeito_estoque == "ENTRADA":
            if tipo.devolucao and it.item_origem_id:
                custo = origem_itens[it.item_origem_id].custo_unitario
            elif tipo.classe == "ESTOQUE":
                custo = it.preco_unitario
            else:
                recuperavel = it.credito_icms + ((it.valor_pis + it.valor_cofins) if it.credito_pis_cofins else ZERO)
                custo = q((it.valor_total - recuperavel) / it.quantidade, 4)
            estoque.entrada(db, produto=produto, local_id=mov.local_id, data=mov.data_entrada_saida,
                            quantidade=it.quantidade, custo_unitario=custo, historico=historico,
                            movimento_id=mov.id, item_id=it.id)
            it.custo_unitario = custo
            if tipo.classe == "COMPRA" and not tipo.devolucao:
                produto.custo = custo
        elif tipo.efeito_estoque == "SAIDA":
            custo_origem = origem_itens[it.item_origem_id].custo_unitario if (
                tipo.devolucao and it.item_origem_id) else None
            k = estoque.saida(db, produto=produto, local_id=mov.local_id, data=mov.data_entrada_saida,
                              quantidade=it.quantidade, historico=historico, custo_unitario=custo_origem,
                              permite_negativo=tipo.permite_estoque_negativo, movimento_id=mov.id, item_id=it.id)
            it.custo_unitario = k.custo_unitario
        elif tipo.efeito_estoque == "TRANSFERENCIA":
            k = estoque.saida(db, produto=produto, local_id=mov.local_id, data=mov.data_entrada_saida,
                              quantidade=it.quantidade, historico=historico, permite_negativo=False,
                              movimento_id=mov.id, item_id=it.id)
            estoque.entrada(db, produto=produto, local_id=mov.local_destino_id, data=mov.data_entrada_saida,
                            quantidade=it.quantidade, custo_unitario=k.custo_unitario, historico=historico,
                            movimento_id=mov.id, item_id=it.id)
            it.custo_unitario = k.custo_unitario
        custo_total += q(it.quantidade * it.custo_unitario)
    mov.valor_custo = q(custo_total)

    # financeiro
    if tipo.devolucao:
        origem = _origem(db, mov)
        restante = financeiro.compensar(db, origem=ORIGEM, origem_id=origem.id, valor=mov.valor_total,
                                        data=mov.data_entrada_saida, movimento_id=mov.id,
                                        historico=f"Devolução {tipo.codigo} {mov.numero or ''}")
        if restante > 0:  # já estava pago: gera crédito ao cliente / a receber do fornecedor
            tipo_titulo = "PAGAR" if origem.tipo.efeito_financeiro == "RECEBER" else "RECEBER"
            financeiro.gerar_titulos(
                db, filial_id=filial.id, tipo=tipo_titulo, prefixo="DEV", numero=str(mov.numero or mov.id),
                parceiro_id=mov.parceiro_id, natureza_id=None, emissao=mov.data_entrada_saida, total=restante,
                vencimentos=[mov.data_entrada_saida], origem=ORIGEM, origem_id=mov.id,
                historico=f"Crédito de devolução {tipo.codigo} {mov.numero or ''}")
    elif tipo.efeito_financeiro != "NENHUM" and modulos.ativo(db, filial.id, "FINANCEIRO"):  # claude-2 (financeiro em uso)
        financeiro.gerar_titulos(
            db, filial_id=filial.id, tipo=tipo.efeito_financeiro, prefixo=(mov.serie or "")[:5],
            numero=str(mov.numero), parceiro_id=mov.parceiro_id, natureza_id=mov.natureza_id,
            emissao=mov.data_emissao, total=mov.valor_total,
            vencimentos=mov.condicao_pagamento.vencimentos(mov.data_emissao), origem=ORIGEM, origem_id=mov.id,
            historico=f"{tipo.descricao} {mov.numero}")

    # contábil
    valores = {
        "TOTAL": mov.valor_total, "PRODUTOS": mov.valor_produtos - mov.valor_desconto, "CUSTO": mov.valor_custo,
        "ICMS": mov.valor_icms, "ICMS_ST": mov.valor_icms_st, "IPI": mov.valor_ipi, "PIS": mov.valor_pis,
        "COFINS": mov.valor_cofins, "DIFAL": mov.valor_difal + mov.valor_fcp_destino, "FRETE": mov.valor_frete,
        "DESCONTO": mov.valor_desconto,
        "ICMS_CREDITO": sum((i.credito_icms for i in mov.itens), ZERO),
        "PIS_CREDITO": sum((i.valor_pis for i in mov.itens if i.credito_pis_cofins), ZERO),
        "COFINS_CREDITO": sum((i.valor_cofins for i in mov.itens if i.credito_pis_cofins), ZERO),
    }
    contabil.contabilizar_eventos(
        db, tipo_movimento_id=tipo.id, filial_id=filial.id, data=data_ref, valores=valores, origem=ORIGEM,
        origem_id=mov.id, contexto={"tipo": tipo.descricao, "numero": mov.numero or "",
                                    "parceiro": mov.parceiro_nome or ""})

    # NF-e: gera a chave e o XML (ainda sem assinatura); a transmissão à SEFAZ é um passo à parte
    if tipo.emite_nfe and usa_fiscal:  # claude-2
        mov.chave_acesso = nfe.montar_chave(filial.uf, agora, filial.cnpj, tipo.modelo, mov.serie, mov.numero)
        referenciada = _origem(db, mov).chave_acesso if tipo.devolucao else None
        db.flush()
        mov.xml_nfe = nfe.gerar_xml(mov, filial, mov.chave_acesso, ambiente=settings.fiscal_ambiente,
                                    chave_referenciada=referenciada)
        mov.status_nfe = "GERADA"

    for it in mov.itens:
        if tipo.devolucao and it.item_origem_id:
            origem_itens[it.item_origem_id].quantidade_devolvida += it.quantidade
    mov.status = CONCLUIDO
    db.flush()
    return mov


def _origem(db: Session, mov: Movimento) -> Movimento:
    origem = db.get(Movimento, mov.movimento_origem_id)
    if origem is None:
        raise RegraNegocio("Documento de origem não encontrado")
    return origem


# ---- Faturamento / atendimento de pedidos -----------------------------------

def _status_atendimento(pedido: Movimento) -> str:
    if all(i.quantidade_atendida >= i.quantidade for i in pedido.itens):
        return ATENDIDO
    if any(i.quantidade_atendida > 0 for i in pedido.itens):
        return ATENDIDO_PARCIAL
    return APROVADO if pedido.tipo.exige_aprovacao else ABERTO


def atender(db: Session, filial: Filial, pedido: Movimento, dados: AtenderIn) -> Movimento:
    tipo = pedido.tipo
    if not tipo.tipo_destino_id:
        raise RegraNegocio(f"Tipo {tipo.codigo} não tem tipo de movimento de destino para faturamento")
    if pedido.status == ABERTO and tipo.exige_aprovacao:
        raise RegraNegocio("Pedido precisa ser aprovado antes do faturamento")
    if pedido.status not in (ABERTO, APROVADO, ATENDIDO_PARCIAL):
        raise RegraNegocio(f"Pedido com status {pedido.status} não pode ser faturado")
    por_id = {i.id: i for i in pedido.itens}
    selecao = [(por_id.get(s.item_id), s.quantidade) for s in dados.itens] if dados.itens else [
        (i, i.quantidade_pendente) for i in pedido.itens if i.quantidade_pendente > 0]
    selecao = [(i, qtd) for i, qtd in selecao if qtd > 0]
    if not selecao:
        raise RegraNegocio("Nenhuma quantidade pendente para faturar")
    for item, qtd in selecao:
        if item is None:
            raise RegraNegocio("Item não pertence ao pedido")
        if qtd > item.quantidade_pendente:
            raise RegraNegocio(f"Item {item.item}: quantidade {qtd} maior que o saldo pendente "
                               f"{item.quantidade_pendente.normalize()}")

    proporcao = sum((q(qtd * i.preco_unitario) for i, qtd in selecao), ZERO) / pedido.valor_produtos \
        if pedido.valor_produtos else ZERO
    destino = _tipo(db, tipo.tipo_destino_id)
    dados_nf = MovimentoIn(
        tipo_id=destino.id, data_emissao=dados.data_emissao or dados.data, data_entrada_saida=dados.data,
        numero=dados.numero, serie=dados.serie, chave_acesso=dados.chave_acesso,
        parceiro_id=pedido.parceiro_id, vendedor_id=pedido.vendedor_id,
        condicao_pagamento_id=pedido.condicao_pagamento_id, tabela_preco_id=pedido.tabela_preco_id,
        natureza_id=pedido.natureza_id or destino.natureza_id, local_id=pedido.local_id,
        valor_frete=q(pedido.valor_frete * proporcao), valor_seguro=q(pedido.valor_seguro * proporcao),
        valor_outras=q(pedido.valor_outras * proporcao), modalidade_frete=pedido.modalidade_frete,
        observacao=f"Ref. {tipo.descricao} {pedido.numero}" + (f" - {pedido.observacao}" if pedido.observacao else ""),
        itens=[ItemIn(produto_id=i.produto_id, quantidade=qtd, preco_unitario=i.preco_unitario,
                      desconto_percentual=i.desconto_percentual) for i, qtd in selecao])
    nota = salvar(db, filial, dados_nf)
    nota.movimento_origem_id = pedido.id
    for nf_item, (item, qtd) in zip(nota.itens, selecao):
        nf_item.item_origem_id = item.id
        item.quantidade_atendida += qtd
    db.flush()
    if destino.exige_aprovacao:
        aprovar(db, nota)
    concluir(db, filial, nota)
    pedido.status = _status_atendimento(pedido)
    db.flush()
    return nota


# claude-1 — comercial: faturamento agrupado (vários pedidos do mesmo cliente numa só nota)
def atender_agrupado(db: Session, filial: Filial, pedidos: list[Movimento], data: date) -> Movimento:
    """Fatura o saldo pendente de vários pedidos numa única nota. Cada item da nota aponta o item do seu pedido
    (`item_origem_id`); o cancelamento da nota devolve o saldo a todos eles."""
    if len(pedidos) < 2:
        raise RegraNegocio("Selecione ao menos dois pedidos para o faturamento agrupado")
    if len({p.id for p in pedidos}) != len(pedidos):
        raise RegraNegocio("Pedido repetido na seleção")
    base = pedidos[0]
    for p in pedidos:
        if p.filial_id != filial.id:
            raise RegraNegocio(f"Pedido {p.numero} é de outra filial")
        if not p.tipo.tipo_destino_id or p.tipo.classe != "VENDA":
            raise RegraNegocio(f"Documento {p.numero} não é um pedido de venda faturável")
        if p.status == ABERTO and p.tipo.exige_aprovacao:
            raise RegraNegocio(f"Pedido {p.numero} precisa ser aprovado antes do faturamento")
        if p.status not in (ABERTO, APROVADO, ATENDIDO_PARCIAL):
            raise RegraNegocio(f"Pedido {p.numero} com status {p.status} não pode ser faturado")
        for campo, nome in (("tipo_id", "tipo de movimento"), ("parceiro_id", "cliente"),
                            ("condicao_pagamento_id", "condição de pagamento"), ("local_id", "local de estoque"),
                            ("modalidade_frete", "modalidade de frete")):
            if getattr(p, campo) != getattr(base, campo):
                raise RegraNegocio(f"Pedido {p.numero} tem {nome} diferente do pedido {base.numero}: "
                                   "só pedidos com as mesmas condições formam uma nota")
    selecao = [(i, i.quantidade_pendente) for p in pedidos for i in p.itens if i.quantidade_pendente > 0]
    if not selecao:
        raise RegraNegocio("Nenhuma quantidade pendente para faturar")
    frete = seguro = outras = ZERO
    for p in pedidos:
        pendente = sum((q(i.quantidade_pendente * i.preco_unitario) for i in p.itens), ZERO)
        proporcao = pendente / p.valor_produtos if p.valor_produtos else ZERO
        frete += q(p.valor_frete * proporcao)
        seguro += q(p.valor_seguro * proporcao)
        outras += q(p.valor_outras * proporcao)
    destino = _tipo(db, base.tipo.tipo_destino_id)
    numeros = ", ".join(str(p.numero) for p in pedidos)
    dados_nf = MovimentoIn(
        tipo_id=destino.id, data_emissao=data, data_entrada_saida=data, parceiro_id=base.parceiro_id,
        vendedor_id=base.vendedor_id, condicao_pagamento_id=base.condicao_pagamento_id,
        tabela_preco_id=base.tabela_preco_id, natureza_id=base.natureza_id or destino.natureza_id,
        local_id=base.local_id, valor_frete=frete, valor_seguro=seguro, valor_outras=outras,
        modalidade_frete=base.modalidade_frete, observacao=f"Ref. {base.tipo.descricao} {numeros}"[:2000],
        itens=[ItemIn(produto_id=i.produto_id, quantidade=qtd, preco_unitario=i.preco_unitario,
                      desconto_percentual=i.desconto_percentual) for i, qtd in selecao])
    nota = salvar(db, filial, dados_nf)
    nota.movimento_origem_id = base.id
    for nf_item, (item, qtd) in zip(nota.itens, selecao):
        nf_item.item_origem_id = item.id
        item.quantidade_atendida += qtd
    db.flush()
    if destino.exige_aprovacao:
        aprovar(db, nota)
    concluir(db, filial, nota)
    for p in pedidos:
        p.status = _status_atendimento(p)
    db.flush()
    return nota


def encerrar(db: Session, pedido: Movimento) -> Movimento:
    if not pedido.tipo.tipo_destino_id or pedido.status not in (ABERTO, APROVADO, ATENDIDO_PARCIAL):
        raise RegraNegocio("Somente pedidos pendentes podem ser encerrados")
    pedido.status = ENCERRADO
    db.flush()
    return pedido


# ---- Devolução --------------------------------------------------------------

def devolver(db: Session, filial: Filial, origem: Movimento, dados: AtenderIn) -> Movimento:
    if origem.status != CONCLUIDO:
        raise RegraNegocio("Somente documentos concluídos podem ser devolvidos")
    tipo = db.scalar(select(TipoMovimento).where(TipoMovimento.devolucao, TipoMovimento.ativo,
                                                 TipoMovimento.tipo_origem_devolucao_id == origem.tipo_id)
                     .order_by(TipoMovimento.id).limit(1))
    if tipo is None:
        raise RegraNegocio(f"Não há tipo de devolução configurado para {origem.tipo.codigo}")
    if dados.data < origem.data_entrada_saida:
        raise RegraNegocio("Devolução anterior ao documento de origem")
    por_id = {i.id: i for i in origem.itens}
    selecao = [(por_id.get(s.item_id), s.quantidade) for s in dados.itens] if dados.itens else [
        (i, i.quantidade - i.quantidade_devolvida) for i in origem.itens if i.quantidade > i.quantidade_devolvida]
    if not selecao:
        raise RegraNegocio("Todos os itens já foram devolvidos")
    interestadual = (origem.itens[0].cfop or "5")[0] in "26"
    mov = Movimento(filial_id=filial.id, tipo_id=tipo.id, tipo=tipo, status=ABERTO, data_emissao=dados.data,
                    data_entrada_saida=dados.data, parceiro_id=origem.parceiro_id, parceiro=origem.parceiro,
                    natureza_id=None, local_id=origem.local_id, movimento_origem_id=origem.id,
                    modalidade_frete=9, observacao=f"Devolução ref. {origem.tipo.descricao} {origem.numero} "
                                                   f"chave {origem.chave_acesso or '-'}")
    if not tipo.emite_nfe:
        mov.numero, mov.serie = proximo_numero(db, filial.id, f"TMOV-{tipo.id}"), tipo.serie
    db.add(mov)
    for n, (item, qtd) in enumerate(selecao, start=1):
        if item is None:
            raise RegraNegocio("Item não pertence ao documento de origem")
        disponivel = item.quantidade - item.quantidade_devolvida
        if qtd > disponivel:
            raise RegraNegocio(f"Item {item.item}: quantidade a devolver {qtd} maior que o saldo "
                               f"{disponivel.normalize()}")
        fator = qtd / item.quantidade
        novo = MovimentoItem(item=n, produto_id=item.produto_id, produto=item.produto, item_origem_id=item.id,
                             quantidade=qtd, preco_unitario=item.preco_unitario,
                             desconto_percentual=item.desconto_percentual,
                             cfop=tipo.cfop_interestadual if interestadual else tipo.cfop_interno)
        for campo in CAMPOS_VALOR_ITEM:
            setattr(novo, campo, q(getattr(item, campo) * fator))
        for campo in CAMPOS_ALIQ_ITEM:
            setattr(novo, campo, getattr(item, campo))
        # devolução de venda (entrada) recupera o ICMS/PIS/COFINS debitados; devolução de compra estorna o crédito
        entrada = tipo.efeito_fiscal == "ENTRADA"
        novo.credito_icms = novo.valor_icms if entrada and filial.crt == 3 else ZERO
        novo.credito_pis_cofins = entrada and filial.regime_pis_cofins == "NAO_CUMULATIVO"
        mov.itens.append(novo)
    _totalizar(mov)
    db.flush()
    return concluir(db, filial, mov)


# ---- Cancelamento -----------------------------------------------------------

def cancelar(db: Session, filial: Filial, mov: Movimento, motivo: str) -> Movimento:
    if mov.status == CANCELADO:
        raise RegraNegocio("Documento já cancelado")
    if mov.status_nfe == "AUTORIZADA":
        raise RegraNegocio("NF-e autorizada na SEFAZ: use o cancelamento de NF-e (módulo Fiscal), que transmite "
                           "o evento de cancelamento antes de reverter o documento")
    filhos = db.scalar(select(func.count()).select_from(Movimento).where(
        Movimento.movimento_origem_id == mov.id, Movimento.status != CANCELADO))
    if filhos:
        raise RegraNegocio("Existem documentos gerados a partir deste (faturamento/devolução); cancele-os antes")
    tipo = mov.tipo
    agora = datetime.now()
    if mov.data_conclusao:
        data_ref = mov.data_entrada_saida if tipo.efeito_fiscal == "ENTRADA" else mov.data_emissao
        from app.modules.modulos_empresa import service as modulos  # claude-2
        if tipo.efeito_fiscal != "NENHUM" and modulos.ativo(db, filial.id, "FISCAL"):  # claude-2
            fiscal.exigir_periodo_aberto(db, filial.id, data_ref)
        if tipo.emite_nfe and mov.chave_acesso and agora - mov.data_conclusao > PRAZO_CANCELAMENTO_NFE:  # claude-2
            raise RegraNegocio("Prazo de 24 horas para cancelamento da NF-e expirado; emita uma nota de devolução")
        hist = f"Cancelamento {tipo.codigo} {mov.numero or ''}"
        estoque.estornar_movimento(db, mov.id, date.today(), hist)
        if tipo.devolucao:
            financeiro.estornar_compensacoes(db, mov.id)
        financeiro.cancelar_titulos_da_origem(db, ORIGEM, mov.id)
        contabil.estornar_origem(db, ORIGEM, mov.id)
        if mov.movimento_origem_id:
            _origem(db, mov)
            # claude-1 — comercial: a nota agrupada aponta itens de vários pedidos; devolve o saldo a cada um
            origens: dict[int, Movimento] = {}
            for it in mov.itens:
                item_origem = db.get(MovimentoItem, it.item_origem_id) if it.item_origem_id else None
                if item_origem is None:
                    continue
                if tipo.devolucao:
                    item_origem.quantidade_devolvida -= it.quantidade
                else:
                    item_origem.quantidade_atendida -= it.quantidade
                origens.setdefault(item_origem.movimento_id, db.get(Movimento, item_origem.movimento_id))
            for origem in origens.values():
                if not tipo.devolucao and origem.status in (ATENDIDO, ATENDIDO_PARCIAL, ENCERRADO):
                    origem.status = _status_atendimento(origem)
    elif any(i.quantidade_atendida for i in mov.itens):
        raise RegraNegocio("Pedido já atendido parcialmente; use encerrar")
    mov.status = CANCELADO
    mov.data_cancelamento = agora
    mov.motivo_cancelamento = motivo
    db.flush()
    return mov


def excluir(db: Session, mov: Movimento) -> None:
    if mov.status != ABERTO or mov.data_conclusao or any(i.quantidade_atendida for i in mov.itens):
        raise RegraNegocio("Somente documentos em aberto, sem efeitos, podem ser excluídos")
    db.delete(mov)
    db.flush()
