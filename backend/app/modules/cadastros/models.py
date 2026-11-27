from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


class GrupoParceiro(Timestamped, Base):
    __tablename__ = "grupos_parceiro"
    # claude-2 — decisão de 27/11 (PT10): vazio = do grupo (só o administrador altera/distribui); preenchido = da empresa
    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"), index=True)

    codigo: Mapped[str] = mapped_column(String(10), unique=True)
    descricao: Mapped[str] = mapped_column(String(80))


class Regiao(Timestamped, Base):
    __tablename__ = "regioes"
    # claude-2 — decisão de 27/11 (PT10): vazio = do grupo (só o administrador altera/distribui); preenchido = da empresa
    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"), index=True)

    codigo: Mapped[str] = mapped_column(String(10), unique=True)
    descricao: Mapped[str] = mapped_column(String(80))


class Parceiro(Timestamped, Base):
    """Cliente e/ou fornecedor (cadastro único de pessoas — equivalente ao cadastro de Clientes/Fornecedores)."""
    __tablename__ = "parceiros"

    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"), index=True)  # vazio = compartilhado

    tipo_pessoa: Mapped[str] = mapped_column(String(1))  # F | J
    cpf_cnpj: Mapped[str] = mapped_column(String(14), unique=True, index=True)
    nome: Mapped[str] = mapped_column(String(150), index=True)
    nome_fantasia: Mapped[str | None] = mapped_column(String(150))
    # indIEDest da NF-e: 1 = contribuinte ICMS, 2 = contribuinte isento, 9 = não contribuinte
    contribuinte_icms: Mapped[int] = mapped_column(default=9)
    inscricao_estadual: Mapped[str | None] = mapped_column(String(20))
    # inscrição SUFRAMA: habilita a desoneração do ICMS na ZFM / Áreas de Livre Comércio (ISUF da NF-e)
    inscricao_suframa: Mapped[str | None] = mapped_column(String(9))
    consumidor_final: Mapped[bool] = mapped_column(default=True)
    email: Mapped[str | None] = mapped_column(String(160))
    telefone: Mapped[str | None] = mapped_column(String(30))
    cep: Mapped[str | None] = mapped_column(String(8))
    logradouro: Mapped[str | None] = mapped_column(String(150))
    numero: Mapped[str | None] = mapped_column(String(20))
    complemento: Mapped[str | None] = mapped_column(String(80))
    bairro: Mapped[str | None] = mapped_column(String(80))
    cidade: Mapped[str | None] = mapped_column(String(80))
    uf: Mapped[str] = mapped_column(String(2))
    codigo_ibge: Mapped[str | None] = mapped_column(String(7))
    grupo_id: Mapped[int | None] = mapped_column(ForeignKey("grupos_parceiro.id"))
    regiao_id: Mapped[int | None] = mapped_column(ForeignKey("regioes.id"))
    eh_cliente: Mapped[bool] = mapped_column(default=True)
    eh_fornecedor: Mapped[bool] = mapped_column(default=False)
    limite_credito: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    # bloqueia vendas a prazo se houver título vencido há mais de N dias (0 = não bloqueia)
    dias_tolerancia_atraso: Mapped[int] = mapped_column(default=0)
    bloqueado: Mapped[bool] = mapped_column(default=False)
    ativo: Mapped[bool] = mapped_column(default=True)


class GrupoEstoque(Timestamped, Base):
    __tablename__ = "grupos_estoque"
    # claude-2 — decisão de 27/11 (PT10): vazio = do grupo (só o administrador altera/distribui); preenchido = da empresa
    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"), index=True)

    codigo: Mapped[str] = mapped_column(String(10), unique=True)
    descricao: Mapped[str] = mapped_column(String(80))


class Produto(Timestamped, Base):
    __tablename__ = "produtos"

    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"), index=True)  # vazio = compartilhado

    codigo: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    descricao: Mapped[str] = mapped_column(String(120), index=True)
    tipo: Mapped[str] = mapped_column(String(10), default="PRODUTO")  # PRODUTO | SERVICO
    grupo_id: Mapped[int | None] = mapped_column(ForeignKey("grupos_estoque.id"))
    unidade: Mapped[str] = mapped_column(String(6), default="UN")
    ncm: Mapped[str | None] = mapped_column(String(8))
    cest: Mapped[str | None] = mapped_column(String(7))
    # origem da mercadoria (tabela A do CST ICMS): 0 nacional ... 8 nacional com conteúdo de importação > 70%
    origem: Mapped[int] = mapped_column(default=0)
    gtin: Mapped[str | None] = mapped_column(String(14))
    peso_liquido: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    peso_bruto: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    preco_venda: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    custo: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)  # último custo de compra
    controla_estoque: Mapped[bool] = mapped_column(default=True)
    estoque_minimo: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    ativo: Mapped[bool] = mapped_column(default=True)
    # claude-2 — V10 AUT-078: só false quando o grupo tem modelo de ficha e a ficha do produto está incompleta
    liberado_venda: Mapped[bool] = mapped_column(default=True, server_default="1")


class ProdutoFornecedor(Base):
    """Amarração código do fornecedor x produto (usada na importação de XML de NF-e)."""
    __tablename__ = "produtos_fornecedor"
    __table_args__ = (UniqueConstraint("parceiro_id", "codigo_fornecedor"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    codigo_fornecedor: Mapped[str] = mapped_column(String(60))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    fator_conversao: Mapped[Decimal] = mapped_column(Numeric(15, 6), default=1)

    produto: Mapped[Produto] = relationship(lazy="joined")


class CondicaoPagamento(Timestamped, Base):
    __tablename__ = "condicoes_pagamento"

    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"), index=True)  # vazio = compartilhado

    codigo: Mapped[str] = mapped_column(String(10), unique=True)
    descricao: Mapped[str] = mapped_column(String(80))
    dias: Mapped[str] = mapped_column(String(200), default="0")  # ex.: "0" ou "30,60,90"
    # meio de pagamento da NF-e (tPag): 01 dinheiro, 03 cartão crédito, 04 débito, 15 boleto, 17 PIX, 90 sem pagamento...
    meio_pagamento: Mapped[str] = mapped_column(String(2), default="15")
    ativo: Mapped[bool] = mapped_column(default=True)

    def vencimentos(self, base: date) -> list[date]:
        return [base + timedelta(days=int(d)) for d in self.dias.split(",") if d.strip()]

    @property
    def a_vista(self) -> bool:
        return self.dias.strip() == "0"


class NaturezaFinanceira(Timestamped, Base):
    __tablename__ = "naturezas_financeiras"

    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"), index=True)  # vazio = compartilhado

    codigo: Mapped[str] = mapped_column(String(15), unique=True)
    descricao: Mapped[str] = mapped_column(String(80))
    tipo: Mapped[str] = mapped_column(String(7))  # RECEITA | DESPESA
    conta_contabil_id: Mapped[int | None] = mapped_column(ForeignKey("plano_contas.id"))
    ativo: Mapped[bool] = mapped_column(default=True)


class Vendedor(Timestamped, Base):
    __tablename__ = "vendedores"

    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"), index=True)  # vazio = compartilhado

    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str | None] = mapped_column(String(160))
    comissao_percentual: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    desconto_maximo: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=100)
    ativo: Mapped[bool] = mapped_column(default=True)
