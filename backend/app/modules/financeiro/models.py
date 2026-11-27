from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, LargeBinary, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped
from app.modules.cadastros.models import Parceiro

RECEBER, PAGAR = "RECEBER", "PAGAR"
ABERTO, PARCIAL, BAIXADO, CANCELADO, ACORDO = "ABERTO", "PARCIAL", "BAIXADO", "CANCELADO", "ACORDO"
APROVACAO = "APROVACAO"  # título manual aguardando liberação (não baixa, não programa, não entra no fluxo)
PENDENTES = (ABERTO, PARCIAL)
CREDITO, DEBITO = "CREDITO", "DEBITO"
FORMAS_PAGAMENTO = ("DINHEIRO", "CHEQUE", "TED", "PIX", "BOLETO", "CARTAO", "DEBITO_AUTOMATICO", "COMPENSACAO",
                    "OUTROS")


class TipoDocumento(Timestamped, Base):
    """Tipo de documento financeiro (duplicata, boleto, nota promissória, aluguel...)."""
    __tablename__ = "tipos_documento"
    # claude-2 — decisão de 27/11 (PT10): vazio = do grupo (só o administrador altera/distribui); preenchido = da empresa
    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"), index=True)

    codigo: Mapped[str] = mapped_column(String(10), unique=True)
    descricao: Mapped[str] = mapped_column(String(80))
    aplicacao: Mapped[str] = mapped_column(String(7), default="AMBOS")  # PAGAR | RECEBER | AMBOS
    ativo: Mapped[bool] = mapped_column(default=True)


class ParametroFinanceiro(Base):
    """Parâmetros do financeiro por coligada."""
    __tablename__ = "parametros_financeiros"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), primary_key=True)
    juros_mes_padrao: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)  # % ao mês, pro rata dia
    multa_padrao: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)  # % sobre o saldo
    dias_carencia_padrao: Mapped[int] = mapped_column(default=0)
    calcula_encargos: Mapped[bool] = mapped_column(default=True)  # sugere juros/multa/desconto na baixa
    fluxo_por_previsao: Mapped[bool] = mapped_column(default=True)  # fluxo de caixa usa previsão de baixa
    contabiliza_baixa_por: Mapped[str] = mapped_column(String(12), default="DATA_BAIXA")  # DATA_BAIXA | DATA_ATUAL
    permite_baixa_futura: Mapped[bool] = mapped_column(default=False)
    exige_natureza: Mapped[bool] = mapped_column(default=False)
    # operações sensíveis que só passam por solicitação aprovada (workflow ou segregação de funções)
    aprova_estorno: Mapped[bool] = mapped_column(default=False)
    aprova_acordo: Mapped[bool] = mapped_column(default=False)
    aprova_baixa_lote: Mapped[bool] = mapped_column(default=False)
    # título manual acima do valor fica em APROVACAO até outro usuário (ou o workflow) liberar; vazio = não exige
    aprova_titulo_acima: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    bloquear_duplicidade: Mapped[bool] = mapped_column(default=False)  # falso = só alerta


class ContaBancaria(Timestamped, Base):
    """Conta/caixa (caixa da loja, conta corrente, aplicação)."""
    __tablename__ = "contas_bancarias"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))
    descricao: Mapped[str] = mapped_column(String(80))
    tipo: Mapped[str] = mapped_column(String(15), default="CONTA_CORRENTE")  # CAIXA | CONTA_CORRENTE | APLICACAO
    codigo_banco: Mapped[str | None] = mapped_column(String(3))
    agencia: Mapped[str | None] = mapped_column(String(10))
    conta: Mapped[str | None] = mapped_column(String(20))
    saldo_inicial: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    data_saldo_inicial: Mapped[date | None]
    data_fechamento: Mapped[date | None]  # trava: nada pode ser lançado/estornado até esta data
    conta_contabil_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    ativa: Mapped[bool] = mapped_column(default=True)


class Acordo(Timestamped, Base):
    """Renegociação: títulos originais baixados por acordo e substituídos por novas parcelas."""
    __tablename__ = "acordos"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(7))
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    data: Mapped[date]
    valor_original: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    juros: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    desconto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    status: Mapped[str] = mapped_column(String(9), default="ATIVO")  # ATIVO | CANCELADO
    observacao: Mapped[str | None] = mapped_column(String(250))


class Titulo(Timestamped, Base):
    """Lançamento financeiro (uma parcela) a receber ou a pagar."""
    __tablename__ = "titulos"
    # por filial: duas empresas do grupo podem emitir a NF nº 1 série 1 para o mesmo cliente
    __table_args__ = (UniqueConstraint("filial_id", "tipo", "prefixo", "numero", "parcela", "parceiro_id",
                                       name="uq_titulo_filial"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(7), index=True)
    tipo_documento_id: Mapped[int | None] = mapped_column(ForeignKey("tipos_documento.id"))
    prefixo: Mapped[str] = mapped_column(String(5), default="")
    numero: Mapped[str] = mapped_column(String(20))
    parcela: Mapped[int] = mapped_column(default=1)
    numero_bancario: Mapped[str | None] = mapped_column(String(30))  # nosso número
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    centro_custo_id: Mapped[int | None] = mapped_column(ForeignKey("centros_custo.id"))
    conta_prevista_id: Mapped[int | None] = mapped_column(ForeignKey("contas_bancarias.id"))
    emissao: Mapped[date]
    vencimento: Mapped[date] = mapped_column(index=True)
    data_previsao_baixa: Mapped[date] = mapped_column(index=True)
    data_baixa: Mapped[date | None] = mapped_column(index=True)  # última baixa (quando quitado)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    saldo: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    valor_baixado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    juros_baixados: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    multa_baixada: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    desconto_baixado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    juros_mes: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    multa_percentual: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=0)
    dias_carencia: Mapped[int] = mapped_column(default=0)
    desconto_antecipacao: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    data_limite_desconto: Mapped[date | None]
    adiantamento: Mapped[bool] = mapped_column(default=False)
    status: Mapped[str] = mapped_column(String(9), default=ABERTO, index=True)
    origem: Mapped[str] = mapped_column(String(20), default="MANUAL")  # MANUAL | MOVIMENTO | ACORDO | IMPORTACAO
    origem_id: Mapped[int | None]
    acordo_id: Mapped[int | None] = mapped_column(ForeignKey("acordos.id"))
    historico: Mapped[str | None] = mapped_column(String(200))
    data_cancelamento: Mapped[date | None]
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(200))
    # claude-2 — V10 pacote E (V10-FIN-04): título contestado fica fora da régua e sem juros/multa até a decisão
    em_disputa: Mapped[bool] = mapped_column(default=False, server_default="false", index=True)
    motivo_disputa: Mapped[str | None] = mapped_column(String(255))
    responsavel_disputa_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    disputa_desde: Mapped[date | None]

    parceiro: Mapped[Parceiro] = relationship(lazy="joined")
    baixas: Mapped[list["Baixa"]] = relationship(back_populates="titulo", order_by="Baixa.id",
                                                 foreign_keys="Baixa.titulo_id")
    rateios: Mapped[list["TituloRateio"]] = relationship(cascade="all, delete-orphan", lazy="selectin")

    @property
    def parceiro_nome(self) -> str:
        return self.parceiro.nome


class TituloRateio(Base):
    """Rateio do título por centro de custo (soma = 100%)."""
    __tablename__ = "titulo_rateios"

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id", ondelete="CASCADE"), index=True)
    centro_custo_id: Mapped[int] = mapped_column(ForeignKey("centros_custo.id"))
    percentual: Mapped[Decimal] = mapped_column(Numeric(7, 4))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))


class LoteBaixa(Base):
    __tablename__ = "lotes_baixa"

    id: Mapped[int] = mapped_column(primary_key=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime)
    usuario_id: Mapped[int | None]
    quantidade: Mapped[int]
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2))


class Baixa(Timestamped, Base):
    """Item de baixa de um título (pagamento/recebimento parcial ou total, compensação ou acordo)."""
    __tablename__ = "baixas"

    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(12), default="NORMAL")  # NORMAL | COMPENSACAO | ACORDO | ADIANTAMENTO
    forma_pagamento: Mapped[str] = mapped_column(String(18), default="OUTROS")
    numero_documento: Mapped[str | None] = mapped_column(String(30))  # cheque, comprovante, autenticação
    conta_bancaria_id: Mapped[int | None] = mapped_column(ForeignKey("contas_bancarias.id"))
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("lotes_baixa.id"))
    movimento_id: Mapped[int | None]  # documento que originou a compensação
    acordo_id: Mapped[int | None] = mapped_column(ForeignKey("acordos.id"))
    adiantamento_id: Mapped[int | None] = mapped_column(ForeignKey("titulos.id"))
    data: Mapped[date]
    data_contabilizacao: Mapped[date | None]
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))  # principal abatido do saldo
    juros: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    multa: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    desconto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_movimento: Mapped[Decimal] = mapped_column(Numeric(15, 2))  # valor + juros + multa - desconto
    historico: Mapped[str | None] = mapped_column(String(200))
    estornada: Mapped[bool] = mapped_column(default=False)
    data_estorno: Mapped[date | None]
    motivo_estorno: Mapped[str | None] = mapped_column(String(200))
    usuario_id: Mapped[int | None]

    titulo: Mapped[Titulo] = relationship(back_populates="baixas", foreign_keys=[titulo_id])


class MovimentoBancario(Timestamped, Base):
    """Item do extrato de caixa. Pode vir de uma baixa ou ser um lançamento manual (não financeiro)."""
    __tablename__ = "movimentos_bancarios"

    conta_bancaria_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"), index=True)
    data: Mapped[date] = mapped_column(index=True)
    tipo: Mapped[str] = mapped_column(String(7))  # CREDITO | DEBITO
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    historico: Mapped[str] = mapped_column(String(200))
    numero_documento: Mapped[str | None] = mapped_column(String(30))
    natureza_id: Mapped[int | None] = mapped_column(ForeignKey("naturezas_financeiras.id"))
    origem: Mapped[str] = mapped_column(String(15), default="MANUAL")  # MANUAL | BAIXA | ESTORNO | TRANSFERENCIA
    baixa_id: Mapped[int | None] = mapped_column(ForeignKey("baixas.id"))
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("lotes_baixa.id"))
    estorno_de_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos_bancarios.id"))
    estornado: Mapped[bool] = mapped_column(default=False)
    compensado: Mapped[bool] = mapped_column(default=True)
    data_compensacao: Mapped[date | None]
    conciliado: Mapped[bool] = mapped_column(default=False)
    usuario_id: Mapped[int | None]

    baixa: Mapped[Baixa | None] = relationship(foreign_keys=[baixa_id])


# ---- ficha completa do título (ERP-0093) --------------------------------------------------------------

class TituloComplemento(Base):
    """Abas de integração bancária, fiscal e folha, dados adicionais, campos opcionais e LCDPR do título."""
    __tablename__ = "titulo_complementos"

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id", ondelete="CASCADE"), unique=True)
    # integração bancária
    codigo_barras: Mapped[str | None] = mapped_column(String(44))
    linha_digitavel: Mapped[str | None] = mapped_column(String(48))
    pix_copia_cola: Mapped[str | None] = mapped_column(String(500))
    pix_e2e_id: Mapped[str | None] = mapped_column(String(40))
    instrucao_bancaria: Mapped[str | None] = mapped_column(String(30))
    autenticacao_bancaria: Mapped[str | None] = mapped_column(String(60))
    codigo_retorno_bancario: Mapped[str | None] = mapped_column(String(10))
    remessa_externa: Mapped[str | None] = mapped_column(String(40))
    # integração fiscal
    classificacao_fiscal: Mapped[str | None] = mapped_column(String(40))
    natureza_receita: Mapped[str | None] = mapped_column(String(10))  # tabela 4.3.x da EFD-Contribuições
    classificacao_pagamento: Mapped[str | None] = mapped_column(String(40))
    # integração folha
    funcionario_id: Mapped[int | None]
    tomador: Mapped[str | None] = mapped_column(String(120))
    cei_obra: Mapped[str | None] = mapped_column(String(14))
    # dados adicionais
    contrato: Mapped[str | None] = mapped_column(String(40))
    tipo_contabil: Mapped[str | None] = mapped_column(String(30))
    reembolsavel: Mapped[bool] = mapped_column(default=False)
    vendedor_id: Mapped[int | None] = mapped_column(ForeignKey("vendedores.id"))
    departamento: Mapped[str | None] = mapped_column(String(60))
    competencia: Mapped[str | None] = mapped_column(String(7))
    moeda: Mapped[str] = mapped_column(String(3), default="BRL")
    indexador: Mapped[str | None] = mapped_column(String(10))
    data_opcional: Mapped[date | None]
    alfa_opcional: Mapped[str | None] = mapped_column(String(60))
    tabela_opcional: Mapped[str | None] = mapped_column(String(30))
    data_baixa_externa: Mapped[date | None]
    # LCDPR (livro caixa digital do produtor rural)
    lcdpr_classificacao: Mapped[str | None] = mapped_column(String(3))
    lcdpr_participante: Mapped[str | None] = mapped_column(String(14))
    lcdpr_tipo_lancamento: Mapped[str | None] = mapped_column(String(1))  # 1 receita | 2 despesa | 3 receita da atividade...
    lcdpr_modalidade: Mapped[str | None] = mapped_column(String(2))


class TituloVersao(Base):
    """Fotografia do título antes de cada alteração, com o motivo."""
    __tablename__ = "titulo_versoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id", ondelete="CASCADE"), index=True)
    versao: Mapped[int]
    operacao: Mapped[str] = mapped_column(String(20))  # ALTERACAO | DATAS | CANCELAMENTO | APROVACAO
    motivo: Mapped[str | None] = mapped_column(String(250))
    dados: Mapped[str] = mapped_column(Text)  # JSON dos campos antes da operação
    usuario_id: Mapped[int | None]
    criada_em: Mapped[datetime] = mapped_column(DateTime)


class TituloRelacao(Base):
    """Vínculo entre títulos: duplicado, desmembrado, agrupado (de onde veio e para onde foi)."""
    __tablename__ = "titulo_relacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    origem_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)
    destino_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(14))  # DUPLICADO | DESMEMBRADO | AGRUPADO
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    criada_em: Mapped[datetime] = mapped_column(DateTime)
    usuario_id: Mapped[int | None]


class TituloAnexo(Base):
    __tablename__ = "titulo_anexos"

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(20), default="OUTRO")  # NOTA | BOLETO | COMPROVANTE | CONTRATO | OUTRO
    nome: Mapped[str] = mapped_column(String(150))
    conteudo_tipo: Mapped[str | None] = mapped_column(String(80))
    hash_sha256: Mapped[str] = mapped_column(String(64), index=True)
    tamanho: Mapped[int]
    conteudo: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    usuario_id: Mapped[int | None]
    criado_em: Mapped[datetime] = mapped_column(DateTime)


class AlertaDuplicidade(Base):
    """Título parecido com outro já existente (mesmo parceiro, valor e vencimento próximo ou mesmo documento)."""
    __tablename__ = "titulo_alertas_duplicidade"

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id", ondelete="CASCADE"), index=True)
    semelhante_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"))
    motivo: Mapped[str] = mapped_column(String(120))
    resolvido: Mapped[bool] = mapped_column(default=False)
    resolucao: Mapped[str | None] = mapped_column(String(200))
    criado_em: Mapped[datetime] = mapped_column(DateTime)
