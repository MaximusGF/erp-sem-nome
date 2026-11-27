"""Regras do financeiro (contas a pagar/receber, baixas, extrato, acordos). Sem commit: a rota confirma."""
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, dividir, q, ratear
from app.modules.cadastros.models import NaturezaFinanceira, Parceiro
from app.modules.contabil import service as contabil
from app.modules.contabil.models import CentroCusto
from app.modules.contabil.service import PartidaDados
from app.modules.core.models import Filial
from app.modules.financeiro.models import (
    ABERTO, ACORDO, APROVACAO, BAIXADO, CANCELADO, CREDITO, DEBITO, PAGAR, PARCIAL, PENDENTES, RECEBER,
    Acordo, Baixa, ContaBancaria, LoteBaixa, MovimentoBancario, ParametroFinanceiro, TipoDocumento, Titulo,
    TituloRateio,
)
from app.modules.financeiro.schemas import (
    AcordoIn, BaixaIn, BaixaLoteIn, MovimentoIn, TituloIn, TransferenciaIn,
)


def coligada_de(db: Session, filial_id: int) -> int:
    return db.get(Filial, filial_id).coligada_id


def parametros(db: Session, coligada_id: int) -> ParametroFinanceiro:
    p = db.get(ParametroFinanceiro, coligada_id)
    if p is None:
        p = ParametroFinanceiro(coligada_id=coligada_id)
        db.add(p)
        db.flush()
    return p


def _param_contabil(db: Session, coligada_id: int, chave: str) -> int:
    conta = contabil.conta_parametro(db, coligada_id, chave)
    if conta is None:
        raise RegraNegocio(f"Parâmetro contábil {chave} não configurado")
    return conta


# ---- Crédito ------------------------------------------------------------------

def analisar_credito(db: Session, parceiro: Parceiro, valor: Decimal, hoje: date | None = None,
                     condicao_id: int | None = None, coligada_id: int | None = None) -> None:
    """Bloqueio manual, limites (geral, por condição e do grupo), vencidos além da tolerância e regras
    parametrizadas do crédito (Cadastros → Crédito de clientes). Erra com o primeiro motivo."""
    from app.modules.cadastros.mestres import motivos_credito
    motivos = motivos_credito(db, parceiro, valor, condicao_id, hoje, coligada_id)  # claude-2 — CL03: só a empresa
    if motivos:
        # v5 08-03: exceção aprovada por outra pessoa cobre limite/vencidos/risco (nunca bloqueio manual), uma vez
        manual = any("bloquead" in m for m in motivos)
        if not manual:
            from app.modules.financeiro.credito_v5 import excecao_disponivel
            ex = excecao_disponivel(db, parceiro.id, valor)
            if ex is not None:
                from datetime import datetime as _dt
                ex.estado, ex.usada_em = "USADA", _dt.now()
                db.flush()
                return
        raise RegraNegocio(motivos[0])


# ---- Validações de cadastro -----------------------------------------------------------

def _validar_parceiro(db: Session, parceiro_id: int, tipo: str, coligada_id: int) -> Parceiro:
    parceiro = db.get(Parceiro, parceiro_id)
    if parceiro is None or not parceiro.ativo or parceiro.coligada_id not in (None, coligada_id):
        raise RegraNegocio("Cliente/fornecedor não encontrado, inativo ou de outra coligada")
    if tipo == RECEBER and not parceiro.eh_cliente:
        raise RegraNegocio("Título a receber exige um parceiro marcado como cliente")
    if tipo == PAGAR and not parceiro.eh_fornecedor:
        raise RegraNegocio("Título a pagar exige um parceiro marcado como fornecedor")
    return parceiro


def _validar_natureza(db: Session, natureza_id: int | None, tipo: str, coligada_id: int) -> NaturezaFinanceira | None:
    if natureza_id is None:
        if parametros(db, coligada_id).exige_natureza:
            raise RegraNegocio("Natureza financeira obrigatória (parâmetro do financeiro)")
        return None
    natureza = db.get(NaturezaFinanceira, natureza_id)
    if natureza is None or not natureza.ativo or natureza.coligada_id not in (None, coligada_id):
        raise RegraNegocio("Natureza financeira não encontrada, inativa ou de outra coligada")
    if natureza.tipo != ("RECEITA" if tipo == RECEBER else "DESPESA"):
        raise RegraNegocio(f"Natureza {natureza.codigo} é de {natureza.tipo.lower()} e não serve para título a "
                           f"{tipo.lower()}")
    return natureza


def _validar_tipo_documento(db: Session, tipo_documento_id: int | None, tipo: str) -> None:
    if tipo_documento_id is None:
        return
    td = db.get(TipoDocumento, tipo_documento_id)
    if td is None or not td.ativo:
        raise RegraNegocio("Tipo de documento não encontrado ou inativo")
    if td.aplicacao not in ("AMBOS", tipo):
        raise RegraNegocio(f"Tipo de documento {td.codigo} não se aplica a contas a {tipo.lower()}")


def _validar_cc(db: Session, cc_id: int | None, coligada_id: int) -> None:
    if cc_id is None:
        return
    cc = db.get(CentroCusto, cc_id)
    if cc is None or not cc.ativo or cc.coligada_id != coligada_id:
        raise RegraNegocio("Centro de custo não encontrado, inativo ou de outra coligada")


def _conta(db: Session, conta_id: int | None, coligada_id: int, filial_id: int | None = None) -> ContaBancaria:
    conta = db.get(ContaBancaria, conta_id) if conta_id else None
    if conta is None or not conta.ativa or conta.coligada_id != coligada_id:
        raise RegraNegocio("Conta/caixa não encontrada, inativa ou de outra coligada")
    if filial_id and conta.filial_id and conta.filial_id != filial_id:
        raise RegraNegocio("Conta/caixa pertence a outra filial")
    return conta


def exigir_conta_aberta(conta: ContaBancaria, data: date) -> None:
    """Trava de fechamento de caixa: nada pode ser lançado/estornado até a data de fechamento da conta nem dentro
    de um período financeiro fechado da coligada."""
    if conta.data_fechamento and data <= conta.data_fechamento:
        raise RegraNegocio(f"Conta/caixa {conta.descricao} fechada até {conta.data_fechamento:%d/%m/%Y}")
    from sqlalchemy.orm import object_session
    db = object_session(conta)
    if db is not None:
        exigir_periodo_aberto(db, conta.coligada_id, data)


def periodo_fechado_ate(db: Session, coligada_id: int) -> date | None:
    from app.modules.tesouraria.models import FechamentoFinanceiro
    return db.scalar(select(func.max(FechamentoFinanceiro.data_ate)).where(
        FechamentoFinanceiro.coligada_id == coligada_id, FechamentoFinanceiro.estado == "FECHADO"))


def exigir_periodo_aberto(db: Session, coligada_id: int, data: date, operacao: str = "Lançamento") -> None:
    fechado = periodo_fechado_ate(db, coligada_id)
    if fechado and data <= fechado:
        raise RegraNegocio(f"{operacao} em período financeiro fechado (até {fechado:%d/%m/%Y}): "
                           "reabra o fechamento na Tesouraria")


# ---- Títulos ------------------------------------------------------------------

def _aplicar_rateios(db: Session, titulo: Titulo, rateios, coligada_id: int) -> None:
    titulo.rateios.clear()
    if not rateios:
        return
    for r in rateios:
        _validar_cc(db, r.centro_custo_id, coligada_id)
    valores = ratear(titulo.valor, [r.percentual for r in rateios])
    titulo.rateios.extend(TituloRateio(centro_custo_id=r.centro_custo_id, percentual=r.percentual, valor=v)
                          for r, v in zip(rateios, valores))


def _contabilizar_provisao(db: Session, titulo: Titulo) -> None:
    if titulo.adiantamento:
        return  # adiantamento é contabilizado na baixa (contra a conta de adiantamentos)
    from app.modules.modulos_empresa import service as modulos  # claude-2
    if not modulos.contabil_ativo(db, titulo.filial_id):  # claude-2 — contabilidade desligada na filial
        return  # claude-2
    coligada_id = coligada_de(db, titulo.filial_id)
    natureza = db.get(NaturezaFinanceira, titulo.natureza_id) if titulo.natureza_id else None
    if natureza is None or natureza.conta_contabil_id is None:
        return  # sem conta na natureza: contabiliza pelo regime de caixa, na baixa
    conta_natureza = contabil.conta_da_coligada(db, natureza.conta_contabil_id, coligada_id, "natureza")
    conta_parceiro = _param_contabil(db, coligada_id, "CLIENTES" if titulo.tipo == RECEBER else "FORNECEDORES")
    hist = f"Título {titulo.prefixo}{titulo.numero}/{titulo.parcela} - {titulo.parceiro.nome}"
    lado_natureza = "C" if titulo.tipo == RECEBER else "D"
    lado_parceiro = "D" if titulo.tipo == RECEBER else "C"
    partidas = [PartidaDados(conta_parceiro, lado_parceiro, titulo.valor)]
    if titulo.rateios:
        partidas += [PartidaDados(conta_natureza, lado_natureza, r.valor, r.centro_custo_id) for r in titulo.rateios]
    else:
        partidas.append(PartidaDados(conta_natureza, lado_natureza, titulo.valor, titulo.centro_custo_id))
    contabil.lancar(db, filial_id=titulo.filial_id, data=titulo.emissao, historico=hist, origem="TITULO",
                    origem_id=titulo.id, partidas=partidas)


def _validar_titulo(db: Session, filial_id: int, dados: TituloIn) -> int:
    coligada_id = coligada_de(db, filial_id)
    _validar_parceiro(db, dados.parceiro_id, dados.tipo, coligada_id)
    _validar_natureza(db, dados.natureza_id, dados.tipo, coligada_id)
    _validar_tipo_documento(db, dados.tipo_documento_id, dados.tipo)
    _validar_cc(db, dados.centro_custo_id, coligada_id)
    if dados.conta_prevista_id:
        _conta(db, dados.conta_prevista_id, coligada_id, filial_id)
    return coligada_id


def criar_titulo(db: Session, filial_id: int, dados: TituloIn, origem: str = "MANUAL",
                 contabilizar: bool = True) -> Titulo:
    """`contabilizar=False`: título que substitui outro (desmembramento, agrupamento) e herda a provisão dele."""
    from app.modules.financeiro import ficha
    coligada_id = _validar_titulo(db, filial_id, dados)
    if origem in ("MANUAL", "IMPORTACAO"):
        exigir_periodo_aberto(db, coligada_id, dados.emissao, "Título com emissão")
    p = parametros(db, coligada_id)
    valores = dados.model_dump(exclude={"rateios", "confirmar_duplicidade"})
    valores["juros_mes"] = p.juros_mes_padrao if dados.juros_mes is None else dados.juros_mes
    valores["multa_percentual"] = p.multa_padrao if dados.multa_percentual is None else dados.multa_percentual
    valores["dias_carencia"] = p.dias_carencia_padrao if dados.dias_carencia is None else dados.dias_carencia
    titulo = Titulo(**valores, filial_id=filial_id, saldo=dados.valor, status=ABERTO, origem=origem)
    db.add(titulo)
    db.flush()
    _aplicar_rateios(db, titulo, dados.rateios, coligada_id)
    db.flush()
    db.refresh(titulo)
    if origem in ("MANUAL", "IMPORTACAO"):
        ficha.verificar_duplicidade(db, titulo, p.bloquear_duplicidade, dados.confirmar_duplicidade)
    from app.modules.plataforma import service as plataforma  # motor de regras (bloqueia, avisa ou pede aprovação)
    regras = plataforma.aplicar(db, coligada_id, "TITULO_INCLUIR", plataforma.contexto_titulo(db, titulo),
                                db.info.get("usuario_id"))
    if ficha.exige_aprovacao(db, titulo) or regras["exige_aprovacao"]:
        ficha.colocar_em_aprovacao(db, titulo)  # a provisão contábil sai na aprovação
    elif contabilizar:
        _contabilizar_provisao(db, titulo)
    return titulo


def atualizar_titulo(db: Session, titulo: Titulo, dados: TituloIn) -> Titulo:
    if titulo.origem not in ("MANUAL", "IMPORTACAO"):
        raise RegraNegocio(f"Título gerado pelo módulo de origem ({titulo.origem}) não pode ser alterado aqui; "
                           "use a alteração de datas")
    if titulo.status not in (ABERTO, APROVACAO) or titulo.saldo != titulo.valor:
        raise RegraNegocio("Somente títulos em aberto e sem baixas podem ser alterados")
    if dados.tipo != titulo.tipo:
        raise RegraNegocio("Não é possível alterar o tipo do título")
    from app.modules.financeiro import ficha
    ficha.exigir_sem_remessa(db, titulo, "Alteração")
    coligada_id = _validar_titulo(db, titulo.filial_id, dados)
    ficha.registrar_versao(db, titulo, "ALTERACAO", db.info.pop("motivo_alteracao", None))
    contabil.estornar_origem(db, "TITULO", titulo.id)
    for campo, valor in dados.model_dump(exclude={"rateios", "confirmar_duplicidade"}).items():
        if valor is not None or campo not in ("juros_mes", "multa_percentual", "dias_carencia"):
            setattr(titulo, campo, valor)
    titulo.saldo = dados.valor
    _aplicar_rateios(db, titulo, dados.rateios, coligada_id)
    db.flush()
    db.refresh(titulo)
    if titulo.status == ABERTO:
        _contabilizar_provisao(db, titulo)
    return titulo


def reajustar_valor(db: Session, titulo: Titulo, novo_valor: Decimal, motivo: str) -> Titulo:
    """Novo valor de título ainda sem baixas (correção de empréstimo, reajuste): refaz a provisão contábil."""
    from app.modules.financeiro import ficha
    if titulo.status != ABERTO or titulo.valor_baixado > 0:
        raise RegraNegocio(f"Título {titulo.prefixo}{titulo.numero}/{titulo.parcela} já tem baixa: não é reajustado")
    novo_valor = q(novo_valor)
    if novo_valor <= 0:
        raise RegraNegocio("Valor reajustado deve ser positivo")
    if novo_valor == titulo.valor:
        return titulo
    ficha.exigir_sem_remessa(db, titulo, "Reajuste")
    ficha.registrar_versao(db, titulo, "REAJUSTE", motivo)
    contabil.estornar_origem(db, "TITULO", titulo.id)
    titulo.valor = titulo.saldo = novo_valor
    if titulo.rateios:
        for r, v in zip(titulo.rateios, ratear(novo_valor, [r.percentual for r in titulo.rateios])):
            r.valor = v
    db.flush()
    _contabilizar_provisao(db, titulo)
    return titulo


def alterar_datas(db: Session, titulo: Titulo, vencimento: date | None, previsao: date | None) -> Titulo:
    """Prorrogação de vencimento / previsão de baixa (permitida em títulos pendentes, inclusive integrados)."""
    if titulo.status not in PENDENTES:
        raise RegraNegocio("Somente títulos pendentes podem ter as datas alteradas")
    from app.modules.financeiro import ficha
    if vencimento and vencimento != titulo.vencimento:
        ficha.exigir_sem_remessa(db, titulo, "Prorrogação")
    ficha.registrar_versao(db, titulo, "DATAS", db.info.pop("motivo_alteracao", None))
    if vencimento:
        if vencimento < titulo.emissao:
            raise RegraNegocio("Vencimento anterior à emissão")
        if not previsao and titulo.data_previsao_baixa == titulo.vencimento:
            previsao = vencimento  # previsão nunca ajustada à mão acompanha a prorrogação
        titulo.vencimento = vencimento
    if previsao:
        if previsao < titulo.emissao:
            raise RegraNegocio("Previsão de baixa anterior à emissão")
        titulo.data_previsao_baixa = previsao
    db.flush()
    return titulo


def _baixas_ativas(titulo: Titulo) -> list[Baixa]:
    return [b for b in titulo.baixas if not b.estornada]


def _cancelar(titulo: Titulo, motivo: str = "", data: date | None = None) -> None:
    if titulo.status == CANCELADO:
        return
    if _baixas_ativas(titulo):
        raise RegraNegocio(f"Título {titulo.prefixo}{titulo.numero}/{titulo.parcela} possui baixas; "
                           "estorne-as antes de cancelar")
    titulo.status = CANCELADO
    titulo.saldo = ZERO
    titulo.data_cancelamento = data or date.today()
    titulo.motivo_cancelamento = motivo[:200] or None


def cancelar_titulo(db: Session, titulo: Titulo, motivo: str, data: date) -> Titulo:
    if titulo.origem not in ("MANUAL", "IMPORTACAO"):
        raise RegraNegocio(f"Cancele o documento de origem ({titulo.origem})")
    if titulo.status == CANCELADO:
        raise RegraNegocio("Título já está cancelado")
    if data < titulo.emissao:
        raise RegraNegocio("Data do cancelamento anterior à emissão")
    from app.modules.financeiro import ficha
    ficha.exigir_sem_remessa(db, titulo, "Cancelamento")
    ficha.registrar_versao(db, titulo, "CANCELAMENTO", motivo)
    _cancelar(titulo, motivo, data)
    contabil.estornar_origem(db, "TITULO", titulo.id, data)
    return titulo


def gerar_titulos(db: Session, *, filial_id: int, tipo: str, prefixo: str, numero: str, parceiro_id: int,
                  natureza_id: int | None, emissao: date, total: Decimal, vencimentos: list[date],
                  origem: str, origem_id: int, historico: str) -> list[Titulo]:
    """Gera as parcelas de um documento de outro módulo (previsão de baixa = vencimento)."""
    from app.modules.modulos_empresa import service as modulos  # claude-2 — módulos em uso por filial
    if not modulos.ativo(db, filial_id, "FINANCEIRO"):  # claude-2 — financeiro desligado: o documento segue sem títulos
        return []  # claude-2
    if not vencimentos:
        raise RegraNegocio("Condição de pagamento sem parcelas")
    p = parametros(db, coligada_de(db, filial_id))
    titulos = []
    for parcela, (venc, valor) in enumerate(zip(vencimentos, dividir(total, len(vencimentos))), start=1):
        titulo = Titulo(filial_id=filial_id, tipo=tipo, prefixo=prefixo, numero=numero, parcela=parcela,
                        parceiro_id=parceiro_id, natureza_id=natureza_id, emissao=emissao, vencimento=venc,
                        data_previsao_baixa=venc, valor=valor, saldo=valor, status=ABERTO, origem=origem,
                        origem_id=origem_id, historico=historico, juros_mes=p.juros_mes_padrao,
                        multa_percentual=p.multa_padrao, dias_carencia=p.dias_carencia_padrao)
        db.add(titulo)
        titulos.append(titulo)
    db.flush()
    return titulos


def titulos_da_origem(db: Session, origem: str, origem_id: int) -> list[Titulo]:
    return list(db.scalars(select(Titulo).where(Titulo.origem == origem, Titulo.origem_id == origem_id)
                           .order_by(Titulo.parcela)))


def cancelar_titulos_da_origem(db: Session, origem: str, origem_id: int) -> None:
    for titulo in titulos_da_origem(db, origem, origem_id):
        _cancelar(titulo, f"Cancelamento do documento de origem {origem} {origem_id}")


def _somar_baixa(titulo: Titulo, b: Baixa, sinal: int) -> None:
    titulo.saldo = q(titulo.saldo - sinal * b.valor)
    titulo.valor_baixado = q((titulo.valor_baixado or ZERO) + sinal * b.valor)
    titulo.juros_baixados = q((titulo.juros_baixados or ZERO) + sinal * (b.juros or ZERO))
    titulo.multa_baixada = q((titulo.multa_baixada or ZERO) + sinal * (b.multa or ZERO))
    titulo.desconto_baixado = q((titulo.desconto_baixado or ZERO) + sinal * (b.desconto or ZERO))
    if titulo.saldo == 0:
        titulo.status = ACORDO if b.tipo == "ACORDO" and sinal > 0 else BAIXADO
        titulo.data_baixa = b.data
    else:
        titulo.status = ABERTO if titulo.saldo == titulo.valor else PARCIAL
        titulo.data_baixa = None


def compensar(db: Session, *, origem: str, origem_id: int, valor: Decimal, data: date, movimento_id: int,
              historico: str) -> Decimal:
    """Abate `valor` dos títulos em aberto de um documento (devolução). Devolve o que sobrou sem compensar."""
    restante = q(valor)
    for titulo in titulos_da_origem(db, origem, origem_id):
        if restante <= 0:
            break
        if titulo.status not in PENDENTES:
            continue
        abate = min(restante, titulo.saldo)
        b = Baixa(titulo=titulo, tipo="COMPENSACAO", forma_pagamento="COMPENSACAO", data=data, valor=abate,
                  valor_movimento=ZERO, movimento_id=movimento_id, historico=historico[:200])
        db.add(b)
        _somar_baixa(titulo, b, 1)
        restante -= abate
    db.flush()
    return restante


def estornar_compensacoes(db: Session, movimento_id: int) -> None:
    for baixa in db.scalars(select(Baixa).where(Baixa.movimento_id == movimento_id, Baixa.estornada.is_(False))):
        baixa.estornada = True
        baixa.data_estorno = date.today()
        _somar_baixa(baixa.titulo, baixa, -1)


# ---- Encargos e baixas --------------------------------------------------------------

def encargos(titulo: Titulo, data: date, valor: Decimal | None = None) -> dict:
    """Sugestão de juros (pro rata dia), multa (após carência) e desconto de antecipação para a baixa."""
    principal = titulo.saldo if valor is None else valor
    dias = (data - titulo.vencimento).days
    juros = multa = desconto = ZERO
    if dias > titulo.dias_carencia and not titulo.em_disputa:  # claude-2 — V10: disputa suspende juros e multa
        multa = q(principal * titulo.multa_percentual / 100)
        juros = q(principal * titulo.juros_mes / 100 / 30 * dias)
    if titulo.desconto_antecipacao and titulo.data_limite_desconto and data <= titulo.data_limite_desconto:
        desconto = q(titulo.desconto_antecipacao * principal / titulo.valor)
    return {"dias_atraso": max(dias, 0), "valor": q(principal), "juros": juros, "multa": multa, "desconto": desconto,
            "total": q(principal + juros + multa - desconto)}


def _validar_data_baixa(db: Session, titulo: Titulo, data: date, coligada_id: int) -> None:
    if data < titulo.emissao:
        raise RegraNegocio("Data da baixa anterior à emissão do título")
    if data > date.today() and not parametros(db, coligada_id).permite_baixa_futura:
        raise RegraNegocio("Baixa com data futura não permitida (parâmetro do financeiro)")
    ultima = max((b.data for b in _baixas_ativas(titulo)), default=None)
    if ultima and data < ultima:
        raise RegraNegocio(f"Já existe baixa em {ultima:%d/%m/%Y}; baixas retroativas exigem estornar a mais "
                           "recente antes")


def _titulo_provisionado(db: Session, titulo: Titulo) -> bool:
    if titulo.origem in ("MANUAL", "IMPORTACAO"):
        return contabil.possui_lancamento(db, "TITULO", titulo.id)
    if titulo.origem == "ACORDO":
        originais = db.scalars(select(Titulo).where(Titulo.acordo_id == titulo.origem_id))
        return any(_titulo_provisionado(db, o) for o in originais)
    if titulo.origem == "INTERCOMPANY":
        return True  # dívida/crédito entre coligadas: a contrapartida já está em clientes/fornecedores
    if titulo.origem in ("DESMEMBRAMENTO", "AGRUPAMENTO"):
        from app.modules.financeiro import ficha  # herda a provisão do(s) título(s) substituído(s)
        return any(_titulo_provisionado(db, o) for o in ficha.origens_substituidas(db, titulo))
    if titulo.origem == "CARTAO":
        # recebível da adquirente herda a provisão do título do cliente que ele substituiu
        b = db.scalar(select(Baixa).where(Baixa.tipo == "CARTAO", Baixa.movimento_id == titulo.origem_id))
        return b is not None and _titulo_provisionado(db, b.titulo)
    return bool(titulo.origem_id) and contabil.possui_lancamento(db, titulo.origem, titulo.origem_id)


def _contrapartida_titulo(db: Session, titulo: Titulo, coligada_id: int) -> int | None:
    if titulo.adiantamento:
        return _param_contabil(db, coligada_id, "ADIANTAMENTO_CLIENTES" if titulo.tipo == RECEBER
                               else "ADIANTAMENTO_FORNECEDORES")
    if _titulo_provisionado(db, titulo):
        return contabil.conta_parametro(db, coligada_id, "CLIENTES" if titulo.tipo == RECEBER else "FORNECEDORES")
    natureza = db.get(NaturezaFinanceira, titulo.natureza_id) if titulo.natureza_id else None
    return contabil.conta_da_coligada(db, natureza.conta_contabil_id, coligada_id, "natureza") if natureza else None


def _contabilizar_baixa(db: Session, baixa: Baixa, conta: ContaBancaria) -> None:
    titulo = baixa.titulo
    coligada_id = coligada_de(db, titulo.filial_id)
    if conta.conta_contabil_id is None:
        return
    from app.modules.modulos_empresa import service as modulos  # claude-2
    if not modulos.contabil_ativo(db, titulo.filial_id):  # claude-2 — contabilidade desligada na filial
        return  # claude-2
    banco = contabil.conta_da_coligada(db, conta.conta_contabil_id, coligada_id, "conta/caixa")
    contrapartida = _contrapartida_titulo(db, titulo, coligada_id)
    if contrapartida is None:
        return
    # eventos de baixa (contabil/avancado): conta própria para principal, juros, multa e desconto
    from app.modules.contabil import avancado
    ev = {c: avancado.evento_baixa(db, coligada_id, titulo, baixa.forma_pagamento, c)
          for c in ("PRINCIPAL", "JUROS", "MULTA", "DESCONTO")}
    verbo = "Recebimento" if titulo.tipo == RECEBER else "Pagamento"
    ctx = {"verbo": verbo, "titulo": f"{titulo.prefixo}{titulo.numero}/{titulo.parcela}", "parceiro": titulo.parceiro.nome}

    def _partida(campo: str, conta_padrao, tipo: str, valor):
        e = ev[campo]
        return PartidaDados(e.conta_id if e else conta_padrao, tipo, valor, e.centro_custo_id if e else None,
                            historico=avancado.historico_evento(e, None, campo=campo.lower(), **ctx) if e else None)

    receber = titulo.tipo == RECEBER
    conta_juros = _param_contabil(db, coligada_id, "JUROS_RECEBIDOS" if receber else "JUROS_PAGOS") \
        if (baixa.juros or baixa.multa) and not (ev["JUROS"] and (ev["MULTA"] or not baixa.multa)) else None
    lado_principal, lado_banco, lado_encargo = ("C", "D", "C") if receber else ("D", "C", "D")
    partidas = [PartidaDados(banco, lado_banco, baixa.valor_movimento),
                _partida("PRINCIPAL", contrapartida, lado_principal, baixa.valor)]
    if ev["MULTA"]:  # multa em conta própria; sem evento, vai junto com os juros
        partidas.append(_partida("JUROS", conta_juros, lado_encargo, baixa.juros))
        partidas.append(_partida("MULTA", conta_juros, lado_encargo, baixa.multa))
    else:
        partidas.append(_partida("JUROS", conta_juros, lado_encargo, baixa.juros + baixa.multa))
    if baixa.desconto:
        conta_desc = None if ev["DESCONTO"] else _param_contabil(
            db, coligada_id, "DESCONTOS_CONCEDIDOS" if receber else "DESCONTOS_OBTIDOS")
        partidas.append(_partida("DESCONTO", conta_desc, "D" if receber else "C", baixa.desconto))
    contabil.lancar(db, filial_id=titulo.filial_id, data=baixa.data_contabilizacao or baixa.data, origem="BAIXA",
                    origem_id=baixa.id, partidas=partidas,
                    historico=f"{verbo} {titulo.prefixo}{titulo.numero}/{titulo.parcela} - {titulo.parceiro.nome}")


def baixar(db: Session, titulo: Titulo, dados: BaixaIn, usuario_id: int | None = None,
           lote: LoteBaixa | None = None, gerar_extrato: bool = True) -> Baixa:
    if titulo.status not in PENDENTES:
        raise RegraNegocio(f"Título com status {titulo.status} não pode ser baixado")
    if titulo.tipo == PAGAR:
        from app.modules.cadastros.complementos_one import bloqueio_ativo
        b = bloqueio_ativo(db, titulo.id)
        if b is not None:  # FIN-001: pagamento bloqueado até a liberação
            raise RegraNegocio(f"Pagamento do título bloqueado: {b.motivo}")
    coligada_id = coligada_de(db, titulo.filial_id)
    conta = _conta(db, dados.conta_bancaria_id, coligada_id, titulo.filial_id)
    _validar_data_baixa(db, titulo, dados.data, coligada_id)
    exigir_conta_aberta(conta, dados.data)
    if dados.valor > titulo.saldo:
        raise RegraNegocio(f"Valor da baixa ({dados.valor}) maior que o saldo do título ({titulo.saldo})")
    movimento = q(dados.valor + dados.juros + dados.multa - dados.desconto)
    if movimento < 0:
        raise RegraNegocio("Desconto maior que o valor pago")
    p = parametros(db, coligada_id)
    data_ctb = dados.data_contabilizacao or (dados.data if p.contabiliza_baixa_por == "DATA_BAIXA" else date.today())
    if data_ctb < dados.data:
        raise RegraNegocio("Data de contabilização anterior à data da baixa")
    from app.modules.plataforma import service as plataforma
    plataforma.aplicar(db, coligada_id, "BAIXA_INCLUIR", plataforma.contexto_baixa(db, titulo, dados, conta), usuario_id)

    baixa = Baixa(titulo=titulo, tipo="NORMAL", forma_pagamento=dados.forma_pagamento,
                  numero_documento=dados.numero_documento, conta_bancaria_id=conta.id, lote_id=lote.id if lote else None,
                  data=dados.data, data_contabilizacao=data_ctb, valor=dados.valor, juros=dados.juros,
                  multa=dados.multa, desconto=dados.desconto, valor_movimento=movimento, historico=dados.historico,
                  usuario_id=usuario_id)
    db.add(baixa)
    _somar_baixa(titulo, baixa, 1)
    db.flush()
    if movimento > 0 and gerar_extrato:
        verbo = "Recebimento" if titulo.tipo == RECEBER else "Pagamento"
        db.add(MovimentoBancario(
            conta_bancaria_id=conta.id, data=dados.data, tipo=CREDITO if titulo.tipo == RECEBER else DEBITO,
            valor=movimento, origem="BAIXA", baixa_id=baixa.id, numero_documento=dados.numero_documento,
            natureza_id=titulo.natureza_id, compensado=dados.compensar,
            data_compensacao=dados.data if dados.compensar else None, usuario_id=usuario_id,
            historico=(dados.historico or f"{verbo} {titulo.prefixo}{titulo.numero}/{titulo.parcela} - "
                                          f"{titulo.parceiro.nome}")[:200]))
    db.flush()
    _contabilizar_baixa(db, baixa, conta)
    return baixa


def baixar_lote(db: Session, coligada_id: int, filiais: list[int], dados: BaixaLoteIn,
                usuario_id: int | None) -> LoteBaixa:
    titulos = []
    for item in dados.itens:
        t = db.get(Titulo, item.titulo_id)
        if t is None or t.filial_id not in filiais:
            raise RegraNegocio(f"Título {item.titulo_id} não encontrado nas filiais permitidas")
        titulos.append((t, item))
    if len({t.tipo for t, _ in titulos}) > 1:
        raise RegraNegocio("Um lote deve conter apenas títulos a pagar ou apenas títulos a receber")
    if len({t.id for t, _ in titulos}) != len(titulos):
        raise RegraNegocio("Título repetido no lote")
    lote = LoteBaixa(criado_em=datetime.now(), usuario_id=usuario_id, quantidade=len(titulos), valor_total=ZERO)
    db.add(lote)
    db.flush()
    total = ZERO
    tipo = titulos[0][0].tipo
    for t, item in titulos:
        sug = encargos(t, dados.data, item.valor)
        b = baixar(db, t, BaixaIn(
            conta_bancaria_id=dados.conta_bancaria_id, data=dados.data, forma_pagamento=dados.forma_pagamento,
            numero_documento=dados.numero_documento, valor=item.valor or t.saldo,
            juros=sug["juros"] if item.juros is None else item.juros,
            multa=sug["multa"] if item.multa is None else item.multa,
            desconto=sug["desconto"] if item.desconto is None else item.desconto,
            compensar=dados.compensar, historico=f"Baixa em lote {lote.id}"),
            usuario_id, lote, gerar_extrato=not dados.agrupar_extrato)
        total += b.valor_movimento
    lote.valor_total = q(total)
    if dados.agrupar_extrato and total > 0:
        db.add(MovimentoBancario(
            conta_bancaria_id=dados.conta_bancaria_id, data=dados.data, tipo=CREDITO if tipo == RECEBER else DEBITO,
            valor=lote.valor_total, origem="BAIXA", lote_id=lote.id, numero_documento=dados.numero_documento,
            compensado=dados.compensar, data_compensacao=dados.data if dados.compensar else None,
            usuario_id=usuario_id, historico=f"Baixa em lote {lote.id} ({len(titulos)} títulos)"))
    db.flush()
    return lote


def estornar_baixa(db: Session, baixa: Baixa, data: date, motivo: str) -> Baixa:
    """Estorna o item de baixa na data escolhida (extrato e contabilidade nessa data)."""
    if baixa.estornada:
        raise RegraNegocio("Baixa já estornada")
    if baixa.tipo != "NORMAL":
        raise RegraNegocio({"COMPENSACAO": "Compensação de devolução é estornada cancelando a devolução",
                            "ACORDO": "Baixa por acordo é estornada cancelando o acordo",
                            "ADIANTAMENTO": "Estorne pela compensação de adiantamento",
                            "ENCONTRO": "Estorne pelo encontro de contas (as duas pontas juntas)",
                            "CARTAO": "Estorne cancelando a venda no cartão",
                            "RETENCAO": "Estorne pelas retenções do título (Fiscal → Retenções)"}
                           .get(baixa.tipo, "Baixa inválida"))
    titulo = baixa.titulo
    if titulo.status == CANCELADO:
        raise RegraNegocio("Título cancelado")
    if data < baixa.data:
        raise RegraNegocio(f"Data do estorno anterior à data da baixa ({baixa.data:%d/%m/%Y})")
    mais_recente = max(_baixas_ativas(titulo), key=lambda b: (b.data, b.id))
    if mais_recente.id != baixa.id:
        raise RegraNegocio("Estorne primeiro a baixa mais recente do título")
    if titulo.adiantamento and adiantamento_disponivel(db, titulo) < baixa.valor:
        raise RegraNegocio("Adiantamento já compensado em outros títulos; estorne as compensações antes")
    conta = db.get(ContaBancaria, baixa.conta_bancaria_id)
    exigir_conta_aberta(conta, data)
    baixa.estornada, baixa.data_estorno, baixa.motivo_estorno = True, data, motivo[:200]
    _somar_baixa(titulo, baixa, -1)
    mov = db.scalar(select(MovimentoBancario).where(MovimentoBancario.baixa_id == baixa.id,
                                                    MovimentoBancario.origem == "BAIXA"))
    hist = f"Estorno da baixa {baixa.id} - {titulo.prefixo}{titulo.numero}/{titulo.parcela}: {motivo}"[:200]
    if mov is not None and not mov.compensado:
        mov.estornado = True  # extrato ainda não compensado: o item é apenas cancelado
    elif baixa.valor_movimento > 0:
        db.add(MovimentoBancario(
            conta_bancaria_id=baixa.conta_bancaria_id, data=data, tipo=DEBITO if titulo.tipo == RECEBER else CREDITO,
            valor=baixa.valor_movimento, origem="ESTORNO", baixa_id=baixa.id, estorno_de_id=mov.id if mov else None,
            compensado=True, data_compensacao=data, historico=hist))
        if mov is not None:
            mov.estornado = True
    contabil.estornar_origem(db, "BAIXA", baixa.id, data)
    db.flush()
    return baixa


def encontro_de_contas(db: Session, receber: Titulo, pagar: Titulo, valor: Decimal, data: date,
                       origem_id: int, usuario_id: int | None = None) -> tuple[Baixa, Baixa]:
    """Compensa um título a receber com um a pagar do mesmo parceiro, sem passar pelo caixa.

    As duas baixas são do tipo ENCONTRO e só se estornam juntas (`estornar_encontro_de_contas`).
    """
    if (receber.tipo, pagar.tipo) != (RECEBER, PAGAR):
        raise RegraNegocio("Informe um título a receber e um a pagar")
    if receber.parceiro_id != pagar.parceiro_id:
        raise RegraNegocio("Encontro de contas exige o mesmo parceiro nos dois títulos")
    if coligada_de(db, receber.filial_id) != coligada_de(db, pagar.filial_id):
        raise RegraNegocio("Títulos de coligadas diferentes não se compensam")
    for t in (receber, pagar):
        if t.status not in PENDENTES or t.adiantamento:
            raise RegraNegocio(f"Título {t.prefixo}{t.numero}/{t.parcela} não está pendente ou é adiantamento")
    valor = q(valor)
    if valor <= 0 or valor > min(receber.saldo, pagar.saldo):
        raise RegraNegocio(f"Valor deve estar entre 0 e o menor saldo ({min(receber.saldo, pagar.saldo)})")
    coligada_id = coligada_de(db, receber.filial_id)
    baixas = []
    for t in (receber, pagar):
        _validar_data_baixa(db, t, data, coligada_id)
        outro = pagar if t is receber else receber
        b = Baixa(titulo=t, tipo="ENCONTRO", forma_pagamento="COMPENSACAO", data=data, data_contabilizacao=data,
                  valor=valor, valor_movimento=ZERO, movimento_id=origem_id, usuario_id=usuario_id,
                  historico=f"Encontro de contas {origem_id} com {outro.prefixo}{outro.numero}/{outro.parcela}"[:200])
        db.add(b)
        _somar_baixa(t, b, 1)
        baixas.append(b)
    db.flush()
    cliente, fornecedor = _contrapartida_titulo(db, receber, coligada_id), _contrapartida_titulo(db, pagar, coligada_id)
    if cliente and fornecedor:
        contabil.lancar(db, filial_id=receber.filial_id, data=data, origem="ENCONTRO", origem_id=origem_id,
                        historico=f"Encontro de contas {origem_id} - {receber.parceiro.nome}",
                        partidas=[PartidaDados(fornecedor, "D", valor), PartidaDados(cliente, "C", valor)])
    return baixas[0], baixas[1]


def estornar_encontro_de_contas(db: Session, baixas: list[Baixa], origem_id: int, data: date, motivo: str) -> None:
    for b in baixas:
        if b.tipo != "ENCONTRO" or b.estornada:
            raise RegraNegocio("Encontro de contas já estornado")
        if data < b.data:
            raise RegraNegocio("Data do estorno anterior ao encontro de contas")
    for b in baixas:
        b.estornada, b.data_estorno, b.motivo_estorno = True, data, motivo[:200]
        _somar_baixa(b.titulo, b, -1)
    contabil.estornar_origem(db, "ENCONTRO", origem_id, data)
    db.flush()


def baixar_por_substituicao(db: Session, titulo: Titulo, valor: Decimal, data: date, tipo: str, historico: str,
                            origem_id: int, usuario_id: int | None = None) -> Baixa:
    """Baixa sem caixa: o título é substituído por outro recebível (venda no cartão vira crédito na adquirente).

    Não gera extrato nem contábil (cliente → cliente). Estorna-se pela origem, com `estornar_baixa_sem_caixa`.
    """
    if titulo.status not in PENDENTES or titulo.adiantamento:
        raise RegraNegocio("Título não está pendente")
    valor = q(valor)
    if valor <= 0 or valor > titulo.saldo:
        raise RegraNegocio(f"Valor deve estar entre 0 e o saldo do título ({titulo.saldo})")
    _validar_data_baixa(db, titulo, data, coligada_de(db, titulo.filial_id))
    b = Baixa(titulo=titulo, tipo=tipo, forma_pagamento="CARTAO" if tipo == "CARTAO" else "COMPENSACAO", data=data,
              data_contabilizacao=data, valor=valor, valor_movimento=ZERO, movimento_id=origem_id,
              usuario_id=usuario_id, historico=historico[:200])
    db.add(b)
    _somar_baixa(titulo, b, 1)
    db.flush()
    return b


def estornar_baixa_sem_caixa(db: Session, baixa: Baixa, data: date, motivo: str) -> Baixa:
    if baixa.estornada:
        raise RegraNegocio("Baixa já estornada")
    baixa.estornada, baixa.data_estorno, baixa.motivo_estorno = True, data, motivo[:200]
    _somar_baixa(baixa.titulo, baixa, -1)
    db.flush()
    return baixa


# ---- Adiantamentos ---------------------------------------------------------------

def adiantamento_disponivel(db: Session, adiantamento: Titulo) -> Decimal:
    usado = db.scalar(select(func.coalesce(func.sum(Baixa.valor), 0)).where(
        Baixa.adiantamento_id == adiantamento.id, Baixa.tipo == "ADIANTAMENTO", Baixa.estornada.is_(False)))
    return q(adiantamento.valor_baixado - Decimal(usado or 0))


def compensar_adiantamento(db: Session, titulo: Titulo, adiantamento: Titulo, valor: Decimal, data: date) -> Baixa:
    if titulo.adiantamento or not adiantamento.adiantamento:
        raise RegraNegocio("Informe um título normal e um título de adiantamento")
    if (titulo.parceiro_id, titulo.tipo) != (adiantamento.parceiro_id, adiantamento.tipo):
        raise RegraNegocio("Adiantamento deve ser do mesmo parceiro e do mesmo tipo (pagar/receber)")
    if coligada_de(db, titulo.filial_id) != coligada_de(db, adiantamento.filial_id):
        raise RegraNegocio("Adiantamento de outra coligada")
    if titulo.status not in PENDENTES:
        raise RegraNegocio("Título não está pendente")
    disponivel = adiantamento_disponivel(db, adiantamento)
    if valor > disponivel:
        raise RegraNegocio(f"Saldo de adiantamento disponível: {disponivel}")
    if valor > titulo.saldo:
        raise RegraNegocio("Valor maior que o saldo do título")
    coligada_id = coligada_de(db, titulo.filial_id)
    _validar_data_baixa(db, titulo, data, coligada_id)
    b = Baixa(titulo=titulo, tipo="ADIANTAMENTO", forma_pagamento="COMPENSACAO", data=data, data_contabilizacao=data,
              valor=valor, valor_movimento=ZERO, adiantamento_id=adiantamento.id,
              historico=f"Compensação com adiantamento {adiantamento.prefixo}{adiantamento.numero}")
    db.add(b)
    _somar_baixa(titulo, b, 1)
    db.flush()
    contrapartida = _contrapartida_titulo(db, titulo, coligada_id)
    conta_adto = contabil.conta_parametro(db, coligada_id, "ADIANTAMENTO_CLIENTES" if titulo.tipo == RECEBER
                                          else "ADIANTAMENTO_FORNECEDORES")
    if contrapartida and conta_adto:
        lados = ("D", "C") if titulo.tipo == RECEBER else ("C", "D")
        contabil.lancar(db, filial_id=titulo.filial_id, data=data, origem="BAIXA", origem_id=b.id,
                        historico=b.historico, partidas=[PartidaDados(conta_adto, lados[0], valor),
                                                         PartidaDados(contrapartida, lados[1], valor)])
    return b


def estornar_compensacao_adiantamento(db: Session, baixa: Baixa, data: date) -> None:
    if baixa.tipo != "ADIANTAMENTO" or baixa.estornada:
        raise RegraNegocio("Compensação de adiantamento inválida ou já estornada")
    baixa.estornada, baixa.data_estorno = True, data
    _somar_baixa(baixa.titulo, baixa, -1)
    contabil.estornar_origem(db, "BAIXA", baixa.id, data)


# ---- Acordos ---------------------------------------------------------------------

def criar_acordo(db: Session, filial_id: int, dados: AcordoIn) -> Acordo:
    titulos = [db.get(Titulo, i) for i in dados.titulos]
    if any(t is None or t.filial_id != filial_id for t in titulos):
        raise RegraNegocio("Todos os títulos devem existir e ser da filial atual")
    if len({(t.parceiro_id, t.tipo) for t in titulos}) != 1:
        raise RegraNegocio("Acordo exige títulos do mesmo parceiro e do mesmo tipo")
    if any(t.status not in PENDENTES or t.adiantamento for t in titulos):
        raise RegraNegocio("Somente títulos pendentes (não adiantamentos) entram em acordo")
    if sorted(dados.vencimentos) != dados.vencimentos or dados.vencimentos[0] < dados.data:
        raise RegraNegocio("Vencimentos do acordo devem ser crescentes e a partir da data do acordo")
    original = q(sum((t.saldo for t in titulos), ZERO))
    total = q(original + dados.juros - dados.desconto)
    if total <= 0:
        raise RegraNegocio("Valor do acordo deve ser maior que zero")
    for t in titulos:
        _validar_data_baixa(db, t, dados.data, coligada_de(db, filial_id))
    tipo, parceiro_id = titulos[0].tipo, titulos[0].parceiro_id
    acordo = Acordo(filial_id=filial_id, tipo=tipo, parceiro_id=parceiro_id, data=dados.data,
                    valor_original=original, juros=dados.juros, desconto=dados.desconto, valor_total=total,
                    observacao=dados.observacao)
    db.add(acordo)
    db.flush()
    for t in titulos:
        b = Baixa(titulo=t, tipo="ACORDO", forma_pagamento="COMPENSACAO", data=dados.data, valor=t.saldo,
                  valor_movimento=ZERO, acordo_id=acordo.id, historico=f"Baixa por acordo {acordo.id}")
        db.add(b)
        _somar_baixa(t, b, 1)
        t.acordo_id = acordo.id
    p = parametros(db, coligada_de(db, filial_id))
    for n, (venc, valor) in enumerate(zip(dados.vencimentos, dividir(total, len(dados.vencimentos))), start=1):
        db.add(Titulo(filial_id=filial_id, tipo=tipo, prefixo="ACO", numero=str(acordo.id), parcela=n,
                      parceiro_id=parceiro_id, natureza_id=titulos[0].natureza_id,
                      centro_custo_id=titulos[0].centro_custo_id, emissao=dados.data, vencimento=venc,
                      data_previsao_baixa=venc, valor=valor, saldo=valor, status=ABERTO, origem="ACORDO",
                      origem_id=acordo.id, historico=f"Acordo {acordo.id}", juros_mes=p.juros_mes_padrao,
                      multa_percentual=p.multa_padrao, dias_carencia=p.dias_carencia_padrao))
    db.flush()
    coligada_id = coligada_de(db, filial_id)
    if any(_titulo_provisionado(db, t) for t in titulos):
        conta_parceiro = contabil.conta_parametro(db, coligada_id, "CLIENTES" if tipo == RECEBER else "FORNECEDORES")
        partidas = []
        if dados.juros:
            juros = _param_contabil(db, coligada_id, "JUROS_RECEBIDOS" if tipo == RECEBER else "JUROS_PAGOS")
            partidas += ([PartidaDados(conta_parceiro, "D", dados.juros), PartidaDados(juros, "C", dados.juros)]
                         if tipo == RECEBER else
                         [PartidaDados(juros, "D", dados.juros), PartidaDados(conta_parceiro, "C", dados.juros)])
        if dados.desconto:
            desc = _param_contabil(db, coligada_id, "DESCONTOS_CONCEDIDOS" if tipo == RECEBER else "DESCONTOS_OBTIDOS")
            partidas += ([PartidaDados(desc, "D", dados.desconto), PartidaDados(conta_parceiro, "C", dados.desconto)]
                         if tipo == RECEBER else
                         [PartidaDados(conta_parceiro, "D", dados.desconto), PartidaDados(desc, "C", dados.desconto)])
        contabil.lancar(db, filial_id=filial_id, data=dados.data, historico=f"Acordo {acordo.id}",
                        partidas=partidas, origem="ACORDO", origem_id=acordo.id)
    return acordo


def cancelar_acordo(db: Session, acordo: Acordo, data: date) -> Acordo:
    if acordo.status != "ATIVO":
        raise RegraNegocio("Acordo já cancelado")
    novos = titulos_da_origem(db, "ACORDO", acordo.id)
    if any(_baixas_ativas(t) for t in novos):
        raise RegraNegocio("Parcelas do acordo possuem baixas; estorne-as antes")
    for t in novos:
        _cancelar(t, f"Cancelamento do acordo {acordo.id}", data)
    for b in db.scalars(select(Baixa).where(Baixa.acordo_id == acordo.id, Baixa.estornada.is_(False))):
        b.estornada, b.data_estorno = True, data
        _somar_baixa(b.titulo, b, -1)
        b.titulo.acordo_id = None
    contabil.estornar_origem(db, "ACORDO", acordo.id, data)
    acordo.status = "CANCELADO"
    db.flush()
    return acordo


# ---- Extrato (lançamentos não financeiros, transferências, compensação) -------------

def lancar_movimento(db: Session, dados: MovimentoIn, coligada_id: int, filial_id: int | None,
                     usuario_id: int | None) -> MovimentoBancario:
    conta = _conta(db, dados.conta_bancaria_id, coligada_id)
    exigir_conta_aberta(conta, dados.data)
    if dados.natureza_id:
        nat = db.get(NaturezaFinanceira, dados.natureza_id)
        if nat is None or nat.tipo != ("RECEITA" if dados.tipo == CREDITO else "DESPESA"):
            raise RegraNegocio("Natureza incompatível com o tipo do lançamento")
    mov = MovimentoBancario(**dados.model_dump(exclude={"conta_contabil_id"}), origem="MANUAL", usuario_id=usuario_id,
                            data_compensacao=dados.data if dados.compensado else None)
    db.add(mov)
    db.flush()
    if dados.conta_contabil_id:
        if conta.conta_contabil_id is None:
            raise RegraNegocio("Conta/caixa sem conta contábil vinculada")
        outra = contabil.conta_da_coligada(db, dados.conta_contabil_id, coligada_id, "contrapartida")
        banco = conta.conta_contabil_id
        deb, cred = (banco, outra) if dados.tipo == CREDITO else (outra, banco)
        contabil.lancar(db, coligada_id=coligada_id, filial_id=conta.filial_id or filial_id, data=dados.data,
                        historico=dados.historico, origem="MOV_BANCARIO", origem_id=mov.id,
                        partidas=[PartidaDados(deb, "D", dados.valor), PartidaDados(cred, "C", dados.valor)])
    return mov


def estornar_movimento(db: Session, mov: MovimentoBancario, data: date, motivo: str) -> MovimentoBancario:
    """Estorna um lançamento manual do extrato na data escolhida."""
    if mov.origem not in ("MANUAL", "TRANSFERENCIA"):
        raise RegraNegocio("Lançamentos de baixa são estornados pela própria baixa")
    if mov.estornado:
        raise RegraNegocio("Lançamento já estornado")
    if data < mov.data:
        raise RegraNegocio("Data do estorno anterior ao lançamento")
    conta = db.get(ContaBancaria, mov.conta_bancaria_id)
    exigir_conta_aberta(conta, data)
    pares = [mov]
    if mov.origem == "TRANSFERENCIA":
        par = db.scalar(select(MovimentoBancario).where(
            MovimentoBancario.origem == "TRANSFERENCIA", MovimentoBancario.id != mov.id,
            MovimentoBancario.lote_id == mov.lote_id)) if mov.lote_id else None
        if par is not None:
            exigir_conta_aberta(db.get(ContaBancaria, par.conta_bancaria_id), data)
            pares.append(par)
    for m in pares:
        m.estornado = True
        if m.compensado:
            db.add(MovimentoBancario(conta_bancaria_id=m.conta_bancaria_id, data=data,
                                     tipo=DEBITO if m.tipo == CREDITO else CREDITO, valor=m.valor, origem="ESTORNO",
                                     estorno_de_id=m.id, compensado=True, data_compensacao=data,
                                     historico=f"Estorno: {m.historico} ({motivo})"[:200]))
    contabil.estornar_origem(db, "MOV_BANCARIO", mov.id, data)
    db.flush()
    return mov


def compensar_movimento(db: Session, mov: MovimentoBancario, compensado: bool, data: date | None) -> MovimentoBancario:
    if mov.estornado:
        raise RegraNegocio("Lançamento estornado")
    conta = db.get(ContaBancaria, mov.conta_bancaria_id)
    data = data or mov.data
    if compensado and data < mov.data:
        raise RegraNegocio("Data de compensação anterior ao lançamento")
    exigir_conta_aberta(conta, data if compensado else (mov.data_compensacao or mov.data))
    mov.compensado = compensado
    mov.data_compensacao = data if compensado else None
    db.flush()
    return mov


def transferir(db: Session, dados: TransferenciaIn, coligada_id: int, filial_id: int | None,
               usuario_id: int | None) -> list[MovimentoBancario]:
    origem, destino = _conta(db, dados.conta_origem_id, coligada_id), _conta(db, dados.conta_destino_id, coligada_id)
    exigir_conta_aberta(origem, dados.data)
    exigir_conta_aberta(destino, dados.data)
    hist = dados.historico or f"Transferência {origem.descricao} -> {destino.descricao}"
    lote = LoteBaixa(criado_em=datetime.now(), usuario_id=usuario_id, quantidade=2, valor_total=dados.valor)
    db.add(lote)
    db.flush()
    movs = [MovimentoBancario(conta_bancaria_id=c.id, data=dados.data, tipo=t, valor=dados.valor,
                              historico=hist[:200], origem="TRANSFERENCIA", lote_id=lote.id, compensado=True,
                              data_compensacao=dados.data, usuario_id=usuario_id)
            for c, t in ((origem, DEBITO), (destino, CREDITO))]
    db.add_all(movs)
    db.flush()
    if origem.conta_contabil_id and destino.conta_contabil_id:
        contabil.lancar(db, coligada_id=coligada_id, filial_id=filial_id, data=dados.data, historico=hist,
                        origem="MOV_BANCARIO", origem_id=movs[0].id,
                        partidas=[PartidaDados(destino.conta_contabil_id, "D", dados.valor),
                                  PartidaDados(origem.conta_contabil_id, "C", dados.valor)])
    return movs


def _sinal():
    return case((MovimentoBancario.tipo == CREDITO, MovimentoBancario.valor), else_=-MovimentoBancario.valor)


def _valido():
    """Movimentos que compõem saldo: exclui os cancelados sem compensação (estornados não compensados)."""
    return ~(MovimentoBancario.estornado & ~MovimentoBancario.compensado)


def saldos_contas(db: Session, ate: date | None = None) -> dict[int, dict[str, Decimal]]:
    stmt = (select(MovimentoBancario.conta_bancaria_id, MovimentoBancario.compensado, func.sum(_sinal()))
            .where(_valido()).group_by(MovimentoBancario.conta_bancaria_id, MovimentoBancario.compensado))
    if ate is not None:
        stmt = stmt.where(MovimentoBancario.data <= ate)
    mov: dict[int, dict[bool, Decimal]] = defaultdict(dict)
    for conta_id, compensado, total in db.execute(stmt):
        mov[conta_id][bool(compensado)] = Decimal(total)
    return {c.id: {"saldo": q(c.saldo_inicial + mov[c.id].get(True, ZERO)),
                   "nao_compensado": q(mov[c.id].get(False, ZERO))} for c in db.scalars(select(ContaBancaria))}


def extrato(db: Session, conta: ContaBancaria, de: date, ate: date, somente: str | None = None) -> dict:
    """Extrato com saldo anterior, saldo acumulado por linha e totais. somente: COMPENSADOS | NAO_COMPENSADOS."""
    filtro = [MovimentoBancario.conta_bancaria_id == conta.id, _valido()]
    anterior = Decimal(db.scalar(select(func.coalesce(func.sum(_sinal()), 0)).where(
        *filtro, MovimentoBancario.data < de, MovimentoBancario.compensado)) or 0)
    saldo = q(conta.saldo_inicial + anterior)
    inicial = saldo
    stmt = select(MovimentoBancario).where(*filtro, MovimentoBancario.data >= de, MovimentoBancario.data <= ate)
    if somente == "COMPENSADOS":
        stmt = stmt.where(MovimentoBancario.compensado)
    elif somente == "NAO_COMPENSADOS":
        stmt = stmt.where(~MovimentoBancario.compensado)
    linhas, creditos, debitos = [], ZERO, ZERO
    for m in db.scalars(stmt.order_by(MovimentoBancario.data, MovimentoBancario.id)):
        valor = m.valor if m.tipo == CREDITO else -m.valor
        if m.compensado:
            saldo += valor
        creditos += m.valor if m.tipo == CREDITO else ZERO
        debitos += m.valor if m.tipo == DEBITO else ZERO
        linhas.append({"id": m.id, "data": m.data, "historico": m.historico, "documento": m.numero_documento,
                       "origem": m.origem, "credito": m.valor if m.tipo == CREDITO else None,
                       "debito": m.valor if m.tipo == DEBITO else None, "compensado": m.compensado,
                       "estornado": m.estornado, "conciliado": m.conciliado, "saldo": q(saldo)})
    return {"conta": conta.descricao, "saldo_anterior": inicial, "creditos": q(creditos), "debitos": q(debitos),
            "saldo_final": q(saldo), "linhas": linhas}


def fluxo_caixa(db: Session, coligada_id: int, filiais: list[int], inicio: date, fim: date) -> dict:
    if fim < inicio:
        raise RegraNegocio("Data final anterior à inicial")
    if (fim - inicio).days > 366:
        raise RegraNegocio("Período máximo de 366 dias")
    contas = {c.id for c in db.scalars(select(ContaBancaria).where(
        ContaBancaria.ativa, ContaBancaria.coligada_id == coligada_id,
        ContaBancaria.filial_id.is_(None) | ContaBancaria.filial_id.in_(filiais)))}
    saldos = saldos_contas(db)
    saldo_atual = sum((saldos[k]["saldo"] for k in contas), ZERO)
    nao_compensado = sum((saldos[k]["nao_compensado"] for k in contas), ZERO)
    data_ref = Titulo.data_previsao_baixa if parametros(db, coligada_id).fluxo_por_previsao else Titulo.vencimento
    stmt = (select(Titulo.tipo, data_ref, func.sum(Titulo.saldo))
            .where(Titulo.filial_id.in_(filiais), Titulo.status.in_(PENDENTES), data_ref <= fim)
            .group_by(Titulo.tipo, data_ref))
    atrasado = {RECEBER: ZERO, PAGAR: ZERO}
    por_dia: dict[date, dict[str, Decimal]] = defaultdict(lambda: {RECEBER: ZERO, PAGAR: ZERO})
    for tipo, dia, total in db.execute(stmt):
        destino = atrasado if dia < inicio else por_dia[dia]
        destino[tipo] += Decimal(total)
    dias, corrente, dia = [], saldo_atual + nao_compensado, inicio
    while dia <= fim:
        receber, pagar = por_dia[dia][RECEBER], por_dia[dia][PAGAR]
        corrente += receber - pagar
        dias.append({"data": dia, "receber": q(receber), "pagar": q(pagar), "saldo": q(corrente)})
        dia += timedelta(days=1)
    resultado = {"saldo_atual": q(saldo_atual), "nao_compensado": q(nao_compensado),
                 "atrasado_receber": q(atrasado[RECEBER]), "atrasado_pagar": q(atrasado[PAGAR]), "dias": dias}
    # v5 08-05: a previsão nunca substitui a posição bancária conciliada — mostrada à parte, com a data do extrato
    from app.modules.bancario.conciliacao import posicao_conciliada
    resultado["posicao_bancaria_conciliada"] = posicao_conciliada(db, coligada_id, contas)
    return resultado
