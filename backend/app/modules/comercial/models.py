"""Comercial, CRM e vendas: do lead ao pós-venda.

Fica acima do motor de movimentos: o funil (lead → oportunidade → orçamento) termina num **pedido de venda real**
gerado por `movimentos.service`, e o pós-pedido (separação, faturamento agrupado, carga, troca, garantia) também
age pelos serviços dos donos (movimentos, estoque, financeiro, serviços). As tabelas deste módulo têm prefixo `crm_`.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


# ---- estrutura comercial: canais, equipes e carteira ----------------------------------------------------

class Canal(Timestamped, Base):
    __tablename__ = "crm_canais"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(80))
    tipo: Mapped[str] = mapped_column(String(16), default="LOJA")  # LOJA|B2B|ECOMMERCE|REPRESENTANTE|INSIDE_SALES|MARKETPLACE
    ativo: Mapped[bool] = mapped_column(default=True)


class Equipe(Timestamped, Base):
    __tablename__ = "crm_equipes"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(80))
    canal_id: Mapped[int | None] = mapped_column(ForeignKey("crm_canais.id"))
    regiao_id: Mapped[int | None] = mapped_column(ForeignKey("regioes.id"))
    gerente_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    ativo: Mapped[bool] = mapped_column(default=True)

    membros: Mapped[list["EquipeMembro"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class EquipeMembro(Base):
    __tablename__ = "crm_equipe_membros"
    __table_args__ = (UniqueConstraint("equipe_id", "vendedor_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    equipe_id: Mapped[int] = mapped_column(ForeignKey("crm_equipes.id", ondelete="CASCADE"), index=True)
    vendedor_id: Mapped[int] = mapped_column(ForeignKey("vendedores.id"), index=True)
    papel: Mapped[str] = mapped_column(String(10), default="VENDEDOR")  # VENDEDOR | LIDER


class Carteira(Timestamped, Base):
    """Cliente na carteira de um vendedor. Só um vínculo vigente por cliente; troca de dono é transferência."""
    __tablename__ = "crm_carteiras"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    vendedor_id: Mapped[int] = mapped_column(ForeignKey("vendedores.id"), index=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    inicio: Mapped[date]
    fim: Mapped[date | None]
    motivo: Mapped[str | None] = mapped_column(String(255))


class EventoCrm(Base):
    """Trilha comum do módulo: entidade, ação, estado anterior e posterior, autor e motivo."""
    __tablename__ = "crm_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    entidade: Mapped[str] = mapped_column(String(20), index=True)
    entidade_id: Mapped[int] = mapped_column(index=True)
    data: Mapped[datetime] = mapped_column(DateTime)
    acao: Mapped[str] = mapped_column(String(30))
    de: Mapped[str | None] = mapped_column(String(30))
    para: Mapped[str | None] = mapped_column(String(30))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo: Mapped[str | None] = mapped_column(Text)


# ---- funil: leads, atividades, estágios e oportunidades ----------------------------------------------------

class Lead(Timestamped, Base):
    __tablename__ = "crm_leads"
    __table_args__ = (UniqueConstraint("coligada_id", "numero"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))
    numero: Mapped[int] = mapped_column(index=True)
    nome: Mapped[str] = mapped_column(String(150))
    empresa: Mapped[str | None] = mapped_column(String(150))
    documento: Mapped[str | None] = mapped_column(String(14), index=True)
    email: Mapped[str | None] = mapped_column(String(160), index=True)
    telefone: Mapped[str | None] = mapped_column(String(30))
    origem: Mapped[str] = mapped_column(String(16), default="SITE")  # SITE|INDICACAO|FEIRA|REDES|ARQUITETO|OUTRO
    canal_id: Mapped[int | None] = mapped_column(ForeignKey("crm_canais.id"))
    vendedor_id: Mapped[int | None] = mapped_column(ForeignKey("vendedores.id"))
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    interesse: Mapped[str | None] = mapped_column(String(255))
    valor_estimado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    moeda: Mapped[str] = mapped_column(String(3), default="BRL")
    data_operacao: Mapped[date]
    pontuacao: Mapped[int] = mapped_column(default=0)
    # NOVO | EM_QUALIFICACAO | QUALIFICADO | DESQUALIFICADO | CONVERTIDO
    estado: Mapped[str] = mapped_column(String(16), default="NOVO", index=True)
    motivo: Mapped[str | None] = mapped_column(String(255))
    oportunidade_id: Mapped[int | None]
    campanha_id: Mapped[int | None] = mapped_column(index=True)  # V10-MKT-02: registro de Expansão (campanha) de origem
    evento_id: Mapped[int | None] = mapped_column(index=True)  # V10-MKT-02: registro de Expansão (evento) de origem
    convertido_em: Mapped[datetime | None] = mapped_column(DateTime)
    observacao: Mapped[str | None] = mapped_column(Text)


class Atividade(Timestamped, Base):
    """Ligação, e-mail, reunião, visita ou tarefa de um lead ou de uma oportunidade."""
    __tablename__ = "crm_atividades"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    entidade: Mapped[str] = mapped_column(String(12), index=True)  # LEAD | OPORTUNIDADE
    entidade_id: Mapped[int] = mapped_column(index=True)
    tipo: Mapped[str] = mapped_column(String(10))  # LIGACAO|EMAIL|REUNIAO|VISITA|TAREFA|WHATSAPP
    assunto: Mapped[str] = mapped_column(String(160))
    data_prevista: Mapped[date]
    data_realizada: Mapped[date | None]
    resultado: Mapped[str | None] = mapped_column(String(255))
    estado: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | REALIZADA | CANCELADA
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    # v5 13-01: horário na agenda; sobreposição só com exceção justificada
    hora_inicio: Mapped[str | None] = mapped_column(String(5))
    hora_fim: Mapped[str | None] = mapped_column(String(5))
    justificativa_sobreposicao: Mapped[str | None] = mapped_column(String(255))


class Estagio(Timestamped, Base):
    """Coluna do kanban de oportunidades. Tipo ABERTO são etapas de trabalho; GANHO e PERDIDO encerram."""
    __tablename__ = "crm_estagios"
    __table_args__ = (UniqueConstraint("coligada_id", "nome"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    ordem: Mapped[int] = mapped_column(default=1)
    nome: Mapped[str] = mapped_column(String(40))
    probabilidade: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    tipo: Mapped[str] = mapped_column(String(8), default="ABERTO")  # ABERTO | GANHO | PERDIDO
    ativo: Mapped[bool] = mapped_column(default=True)


class Oportunidade(Timestamped, Base):
    __tablename__ = "crm_oportunidades"
    __table_args__ = (UniqueConstraint("coligada_id", "numero"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    titulo: Mapped[str] = mapped_column(String(150))
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    lead_id: Mapped[int | None] = mapped_column(ForeignKey("crm_leads.id"))
    vendedor_id: Mapped[int | None] = mapped_column(ForeignKey("vendedores.id"), index=True)
    equipe_id: Mapped[int | None] = mapped_column(ForeignKey("crm_equipes.id"))
    canal_id: Mapped[int | None] = mapped_column(ForeignKey("crm_canais.id"))
    estagio_id: Mapped[int] = mapped_column(ForeignKey("crm_estagios.id"), index=True)
    valor_estimado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    probabilidade: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    data_fechamento_prevista: Mapped[date | None]
    tabela_preco_id: Mapped[int | None] = mapped_column(ForeignKey("tabelas_preco.id"))
    moeda: Mapped[str] = mapped_column(String(3), default="BRL")
    estado: Mapped[str] = mapped_column(String(8), default="ABERTA", index=True)  # ABERTA | GANHA | PERDIDA
    motivo_perda: Mapped[str | None] = mapped_column(String(255))
    concorrente: Mapped[str | None] = mapped_column(String(120))
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))  # pedido de venda gerado
    orcamento_id: Mapped[int | None]
    fechada_em: Mapped[datetime | None] = mapped_column(DateTime)
    observacao: Mapped[str | None] = mapped_column(Text)

    produtos: Mapped[list["OportunidadeProduto"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class OportunidadeProduto(Base):
    __tablename__ = "crm_oportunidade_produtos"

    id: Mapped[int] = mapped_column(primary_key=True)
    oportunidade_id: Mapped[int] = mapped_column(ForeignKey("crm_oportunidades.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    desconto_percentual: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)


# ---- preço: política de descontos, alçadas, orçamento interno e simulador -----------------------------------

class PoliticaDesconto(Timestamped, Base):
    """Desconto livre (sem aprovação), máximo (acima dele a venda é recusada) e margem mínima."""
    __tablename__ = "crm_politicas_desconto"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    nome: Mapped[str] = mapped_column(String(80))
    escopo: Mapped[str] = mapped_column(String(8), default="GERAL")  # GERAL | PRODUTO | GRUPO | CANAL
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    grupo_estoque_id: Mapped[int | None] = mapped_column(ForeignKey("grupos_estoque.id"))
    canal_id: Mapped[int | None] = mapped_column(ForeignKey("crm_canais.id"))
    desconto_livre: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    desconto_maximo: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    margem_minima: Mapped[Decimal | None] = mapped_column(Numeric(7, 2))
    vigencia_inicio: Mapped[date | None]
    vigencia_fim: Mapped[date | None]
    ativo: Mapped[bool] = mapped_column(default=True)


class AlcadaDesconto(Timestamped, Base):
    """Nível de aprovação: até quanto de desconto o aprovador daquele nível libera."""
    __tablename__ = "crm_alcadas_desconto"
    __table_args__ = (UniqueConstraint("coligada_id", "nivel"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    nivel: Mapped[int]
    descricao: Mapped[str] = mapped_column(String(80))
    ate_percentual: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    ativo: Mapped[bool] = mapped_column(default=True)


class Orcamento(Timestamped, Base):
    """Orçamento próprio, com versões: a versão nova nasce da anterior, que fica SUBSTITUIDO."""
    __tablename__ = "crm_orcamentos"
    __table_args__ = (UniqueConstraint("coligada_id", "numero", "versao"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    versao: Mapped[int] = mapped_column(default=1)
    orcamento_anterior_id: Mapped[int | None] = mapped_column(ForeignKey("crm_orcamentos.id"))
    oportunidade_id: Mapped[int | None] = mapped_column(ForeignKey("crm_oportunidades.id"))
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    vendedor_id: Mapped[int | None] = mapped_column(ForeignKey("vendedores.id"))
    canal_id: Mapped[int | None] = mapped_column(ForeignKey("crm_canais.id"))
    tabela_preco_id: Mapped[int | None] = mapped_column(ForeignKey("tabelas_preco.id"))
    condicao_pagamento_id: Mapped[int | None] = mapped_column(ForeignKey("condicoes_pagamento.id"))
    data_operacao: Mapped[date]
    validade: Mapped[date]
    moeda: Mapped[str] = mapped_column(String(3), default="BRL")
    # RASCUNHO | EM_APROVACAO | ENVIADO | ACEITO | RECUSADO | SUBSTITUIDO | CONVERTIDO | CANCELADO
    estado: Mapped[str] = mapped_column(String(14), default="RASCUNHO", index=True)
    valor_bruto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_desconto: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_frete: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    custo_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    margem_valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    margem_percentual: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=0)
    maior_desconto: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    nivel_alcada: Mapped[int] = mapped_column(default=0)  # 0 = dentro do desconto livre
    aprovado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime)
    motivo: Mapped[str | None] = mapped_column(String(255))
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))
    observacao: Mapped[str | None] = mapped_column(Text)

    itens: Mapped[list["OrcamentoItem"]] = relationship(
        cascade="all, delete-orphan", order_by="OrcamentoItem.item", lazy="selectin")


class OrcamentoItem(Base):
    __tablename__ = "crm_orcamento_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    orcamento_id: Mapped[int] = mapped_column(ForeignKey("crm_orcamentos.id", ondelete="CASCADE"), index=True)
    item: Mapped[int]
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    preco_tabela: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    desconto_percentual: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    margem_percentual: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=0)
    situacao_desconto: Mapped[str] = mapped_column(String(10), default="LIVRE")  # LIVRE | ALCADA
    # V10-COM-02: item vindo de uma configuração FECHADA do configurador (preço e hash congelados)
    configuracao_id: Mapped[int | None] = mapped_column(ForeignKey("int_configuracoes.id"))
    hash_configuracao: Mapped[str | None] = mapped_column(String(64))
    memoria_calculo: Mapped[str | None] = mapped_column(Text)


class Simulacao(Timestamped, Base):
    """Simulação avulsa de margem: cenários de preço/desconto/custo sem gerar documento."""
    __tablename__ = "crm_simulacoes"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    descricao: Mapped[str] = mapped_column(String(150))
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    uf_destino: Mapped[str | None] = mapped_column(String(2))
    canal_id: Mapped[int | None] = mapped_column(ForeignKey("crm_canais.id"))
    tabela_preco_id: Mapped[int | None] = mapped_column(ForeignKey("tabelas_preco.id"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    cenario_escolhido_id: Mapped[int | None]
    observacao: Mapped[str | None] = mapped_column(Text)

    cenarios: Mapped[list["SimulacaoCenario"]] = relationship(
        cascade="all, delete-orphan", order_by="SimulacaoCenario.id", lazy="selectin")


class SimulacaoCenario(Base):
    __tablename__ = "crm_simulacao_cenarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    simulacao_id: Mapped[int] = mapped_column(ForeignKey("crm_simulacoes.id", ondelete="CASCADE"), index=True)
    nome: Mapped[str] = mapped_column(String(60))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    preco_tabela: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    desconto_percentual: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    aliquota_tributos: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))  # vazio = calcula pela regra fiscal
    comissao_percentual: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    frete: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    receita: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    tributos: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    comissao: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    custo_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    margem_valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    margem_percentual: Mapped[Decimal] = mapped_column(Numeric(7, 2), default=0)
    situacao_desconto: Mapped[str] = mapped_column(String(10), default="LIVRE")  # LIVRE | ALCADA | BLOQUEADO
    nivel_alcada: Mapped[int] = mapped_column(default=0)
    avisos: Mapped[str | None] = mapped_column(String(255))


class Meta(Timestamped, Base):
    __tablename__ = "crm_metas"
    __table_args__ = (UniqueConstraint("coligada_id", "competencia", "vendedor_id", "equipe_id", "indicador"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    competencia: Mapped[str] = mapped_column(String(7), index=True)  # AAAA-MM
    vendedor_id: Mapped[int | None] = mapped_column(ForeignKey("vendedores.id"))
    equipe_id: Mapped[int | None] = mapped_column(ForeignKey("crm_equipes.id"))
    indicador: Mapped[str] = mapped_column(String(16), default="FATURAMENTO")  # FATURAMENTO|MARGEM|PEDIDOS|NOVOS_CLIENTES
    valor_meta: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    observacao: Mapped[str | None] = mapped_column(String(255))


# ---- pós-pedido: reserva, separação, faturamento agrupado, carga, troca, contrato e garantia ----------------

class Reserva(Timestamped, Base):
    """Reserva comercial com prazo: segura o saldo físico para um cliente até a validade."""
    __tablename__ = "crm_reservas"
    __table_args__ = (UniqueConstraint("filial_id", "numero"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    local_id: Mapped[int] = mapped_column(ForeignKey("locais_estoque.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    origem: Mapped[str] = mapped_column(String(12), default="AVULSA")  # AVULSA | ORCAMENTO | PEDIDO
    origem_id: Mapped[int | None]
    validade: Mapped[date] = mapped_column(index=True)
    prorrogacoes: Mapped[int] = mapped_column(default=0)
    estado: Mapped[str] = mapped_column(String(10), default="ATIVA", index=True)  # ATIVA|CONSUMIDA|EXPIRADA|CANCELADA
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))  # nota que consumiu
    motivo: Mapped[str | None] = mapped_column(String(255))


class Separacao(Timestamped, Base):
    """Picking do pedido de venda: separa, confere e só então fatura o que foi conferido."""
    __tablename__ = "crm_separacoes"
    __table_args__ = (UniqueConstraint("filial_id", "numero"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    movimento_id: Mapped[int] = mapped_column(ForeignKey("movimentos.id"), index=True)
    local_id: Mapped[int | None] = mapped_column(ForeignKey("locais_estoque.id"))
    # ABERTA | EM_SEPARACAO | SEPARADA | CONFERIDA | FATURADA | CANCELADA
    estado: Mapped[str] = mapped_column(String(12), default="ABERTA", index=True)
    separador: Mapped[str | None] = mapped_column(String(120))
    conferente: Mapped[str | None] = mapped_column(String(120))
    iniciada_em: Mapped[datetime | None] = mapped_column(DateTime)
    separada_em: Mapped[datetime | None] = mapped_column(DateTime)
    conferida_em: Mapped[datetime | None] = mapped_column(DateTime)
    nota_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))
    observacao: Mapped[str | None] = mapped_column(String(255))

    itens: Mapped[list["SeparacaoItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class SeparacaoItem(Base):
    __tablename__ = "crm_separacao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    separacao_id: Mapped[int] = mapped_column(ForeignKey("crm_separacoes.id", ondelete="CASCADE"), index=True)
    movimento_item_id: Mapped[int] = mapped_column(ForeignKey("movimento_itens.id"))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade_solicitada: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    quantidade_separada: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    quantidade_conferida: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    divergencia: Mapped[str | None] = mapped_column(String(255))


class Faturamento(Timestamped, Base):
    """Registro do faturamento agrupado: quais pedidos viraram qual nota."""
    __tablename__ = "crm_faturamentos"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    nota_id: Mapped[int] = mapped_column(ForeignKey("movimentos.id"))
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    pedidos: Mapped[str] = mapped_column(String(255))  # ids separados por vírgula
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class Carga(Timestamped, Base):
    """Carga da expedição comercial (romaneio): notas, volumes, peso e veículo."""
    __tablename__ = "crm_cargas"
    __table_args__ = (UniqueConstraint("filial_id", "numero"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    data_prevista: Mapped[date]
    transportadora_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    veiculo: Mapped[str | None] = mapped_column(String(20))
    motorista: Mapped[str | None] = mapped_column(String(120))
    capacidade_kg: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    peso_total: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    volumes_total: Mapped[int] = mapped_column(default=0)
    lacre: Mapped[str | None] = mapped_column(String(30))
    # MONTAGEM | EXPEDIDA | ENTREGUE | CANCELADA
    estado: Mapped[str] = mapped_column(String(10), default="MONTAGEM", index=True)
    expedida_em: Mapped[datetime | None] = mapped_column(DateTime)
    observacao: Mapped[str | None] = mapped_column(String(255))

    notas: Mapped[list["CargaNota"]] = relationship(
        cascade="all, delete-orphan", order_by="CargaNota.ordem", lazy="selectin")


class CargaNota(Base):
    __tablename__ = "crm_carga_notas"

    id: Mapped[int] = mapped_column(primary_key=True)
    carga_id: Mapped[int] = mapped_column(ForeignKey("crm_cargas.id", ondelete="CASCADE"), index=True)
    nota_id: Mapped[int] = mapped_column(ForeignKey("movimentos.id"), index=True)
    ordem: Mapped[int] = mapped_column(default=1)
    volumes: Mapped[int] = mapped_column(default=1)
    volumes_conferidos: Mapped[int] = mapped_column(default=0)
    peso: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=0)
    entregue_em: Mapped[datetime | None] = mapped_column(DateTime)
    recebedor: Mapped[str | None] = mapped_column(String(120))
    ocorrencia: Mapped[str | None] = mapped_column(String(255))


class Troca(Timestamped, Base):
    """Troca: devolução da nota de origem + nova entrega (pedido e nota novos), com a diferença de valor."""
    __tablename__ = "crm_trocas"
    __table_args__ = (UniqueConstraint("filial_id", "numero"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    numero: Mapped[int]
    nota_origem_id: Mapped[int] = mapped_column(ForeignKey("movimentos.id"), index=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    motivo: Mapped[str] = mapped_column(String(255))
    estado: Mapped[str] = mapped_column(String(10), default="ABERTA", index=True)  # ABERTA|APROVADA|CONCLUIDA|CANCELADA
    devolucao_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))
    pedido_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))
    nota_nova_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))
    valor_devolvido: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    valor_novo: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    aprovado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    observacao: Mapped[str | None] = mapped_column(String(255))

    itens: Mapped[list["TrocaItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class TrocaItem(Base):
    __tablename__ = "crm_troca_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    troca_id: Mapped[int] = mapped_column(ForeignKey("crm_trocas.id", ondelete="CASCADE"), index=True)
    item_origem_id: Mapped[int] = mapped_column(ForeignKey("movimento_itens.id"))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    produto_novo_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade_nova: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    preco_novo: Mapped[Decimal] = mapped_column(Numeric(15, 4))


class Contrato(Timestamped, Base):
    """Contrato comercial com reajuste por índice e renovação (cada renovação é uma versão nova)."""
    __tablename__ = "crm_contratos"
    __table_args__ = (UniqueConstraint("coligada_id", "numero", "versao"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    numero: Mapped[int] = mapped_column(index=True)
    versao: Mapped[int] = mapped_column(default=1)
    contrato_anterior_id: Mapped[int | None] = mapped_column(ForeignKey("crm_contratos.id"))
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    formalizacao_id: Mapped[int | None] = mapped_column(ForeignKey("cml_formalizacoes.id"))
    objeto: Mapped[str] = mapped_column(String(255))
    valor_mensal: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    inicio: Mapped[date]
    fim: Mapped[date]
    indice: Mapped[str] = mapped_column(String(8), default="IPCA")  # IPCA | IGPM | INPC | FIXO | NENHUM
    percentual_fixo: Mapped[Decimal | None] = mapped_column(Numeric(7, 4))
    periodicidade_meses: Mapped[int] = mapped_column(default=12)
    proximo_reajuste: Mapped[date | None]
    renovacao_automatica: Mapped[bool] = mapped_column(default=False)
    prazo_renovacao_meses: Mapped[int] = mapped_column(default=12)
    aviso_previo_dias: Mapped[int] = mapped_column(default=30)
    estado: Mapped[str] = mapped_column(String(10), default="VIGENTE", index=True)  # VIGENTE|RENOVADO|ENCERRADO|CANCELADO
    motivo: Mapped[str | None] = mapped_column(String(255))

    reajustes: Mapped[list["ReajusteContratoCrm"]] = relationship(
        cascade="all, delete-orphan", order_by="ReajusteContratoCrm.id", lazy="selectin")


class ReajusteContratoCrm(Base):
    __tablename__ = "crm_contrato_reajustes"

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("crm_contratos.id", ondelete="CASCADE"), index=True)
    data: Mapped[date]
    indice: Mapped[str] = mapped_column(String(8))
    periodo: Mapped[str | None] = mapped_column(String(20))  # AAAA-MM a AAAA-MM
    percentual: Mapped[Decimal] = mapped_column(Numeric(9, 4))
    valor_anterior: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    valor_novo: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class PoliticaGarantia(Timestamped, Base):
    """Prazo e cobertura da garantia de produto, por produto ou grupo de estoque."""
    __tablename__ = "crm_politicas_garantia"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    grupo_estoque_id: Mapped[int | None] = mapped_column(ForeignKey("grupos_estoque.id"))
    prazo_dias: Mapped[int]
    base: Mapped[str] = mapped_column(String(8), default="EMISSAO")  # EMISSAO | ENTREGA
    cobertura: Mapped[str] = mapped_column(Text)
    exclusoes: Mapped[str | None] = mapped_column(Text)
    ativo: Mapped[bool] = mapped_column(default=True)


class GarantiaItem(Base):
    """Garantia de um item vendido: aponta o item da nota e a garantia (em Serviços) que a atende."""
    __tablename__ = "crm_garantias_item"
    __table_args__ = (UniqueConstraint("movimento_item_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    nota_id: Mapped[int] = mapped_column(ForeignKey("movimentos.id"), index=True)
    movimento_item_id: Mapped[int] = mapped_column(ForeignKey("movimento_itens.id"))
    garantia_id: Mapped[int] = mapped_column(ForeignKey("srv_garantias.id"))
    politica_id: Mapped[int | None] = mapped_column(ForeignKey("crm_politicas_garantia.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime)


# ---- comissões, catálogo B2B ---------------------------------------------------------------------------------

class ComissaoLancamento(Timestamped, Base):
    """Linha do extrato de comissão (venda, devolução, formalização ou ajuste) de um beneficiário."""
    __tablename__ = "crm_comissoes"
    __table_args__ = (UniqueConstraint("origem", "origem_id", "beneficiario_tipo", "beneficiario_id"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int | None] = mapped_column(ForeignKey("filiais.id"))
    competencia: Mapped[str] = mapped_column(String(7), index=True)
    beneficiario_tipo: Mapped[str] = mapped_column(String(10))  # VENDEDOR | USUARIO | PARCEIRO
    beneficiario_id: Mapped[int] = mapped_column(index=True)
    beneficiario_nome: Mapped[str] = mapped_column(String(120))
    origem: Mapped[str] = mapped_column(String(12))  # NOTA | DEVOLUCAO | FORMALIZACAO | AJUSTE
    origem_id: Mapped[int]
    documento: Mapped[str] = mapped_column(String(60))
    base: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    percentual: Mapped[Decimal] = mapped_column(Numeric(7, 4))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    estado: Mapped[str] = mapped_column(String(10), default="A_PAGAR", index=True)  # A_PAGAR | PAGA | ESTORNADA
    pagamento_id: Mapped[int | None]


class ComissaoPagamento(Timestamped, Base):
    __tablename__ = "crm_comissao_pagamentos"
    __table_args__ = (UniqueConstraint("coligada_id", "numero"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    numero: Mapped[int]
    beneficiario_tipo: Mapped[str] = mapped_column(String(10))
    beneficiario_id: Mapped[int]
    beneficiario_nome: Mapped[str] = mapped_column(String(120))
    favorecido_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    vencimento: Mapped[date]
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    estado: Mapped[str] = mapped_column(String(10), default="GERADO")  # GERADO | CANCELADO
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class Catalogo(Timestamped, Base):
    """Catálogo B2B: vitrine de produtos com preço por catálogo, mínimos e múltiplos, para clientes habilitados."""
    __tablename__ = "crm_catalogos"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(120))
    canal_id: Mapped[int | None] = mapped_column(ForeignKey("crm_canais.id"))
    tabela_preco_id: Mapped[int | None] = mapped_column(ForeignKey("tabelas_preco.id"))
    condicao_pagamento_id: Mapped[int | None] = mapped_column(ForeignKey("condicoes_pagamento.id"))
    vigencia_inicio: Mapped[date | None]
    vigencia_fim: Mapped[date | None]
    pedido_minimo: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    estado: Mapped[str] = mapped_column(String(10), default="RASCUNHO")  # RASCUNHO | PUBLICADO | ENCERRADO
    publicado_em: Mapped[datetime | None] = mapped_column(DateTime)

    itens: Mapped[list["CatalogoItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    clientes: Mapped[list["CatalogoCliente"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class CatalogoItem(Base):
    __tablename__ = "crm_catalogo_itens"
    __table_args__ = (UniqueConstraint("catalogo_id", "produto_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    catalogo_id: Mapped[int] = mapped_column(ForeignKey("crm_catalogos.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    preco: Mapped[Decimal | None] = mapped_column(Numeric(15, 4))  # vazio = preço da tabela do catálogo
    quantidade_minima: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=1)
    multiplo: Mapped[Decimal] = mapped_column(Numeric(15, 4), default=1)
    destaque: Mapped[bool] = mapped_column(default=False)
    ativo: Mapped[bool] = mapped_column(default=True)


class CatalogoCliente(Base):
    __tablename__ = "crm_catalogo_clientes"
    __table_args__ = (UniqueConstraint("catalogo_id", "cliente_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    catalogo_id: Mapped[int] = mapped_column(ForeignKey("crm_catalogos.id", ondelete="CASCADE"), index=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))


class PedidoB2B(Timestamped, Base):
    __tablename__ = "crm_pedidos_b2b"

    catalogo_id: Mapped[int] = mapped_column(ForeignKey("crm_catalogos.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    movimento_id: Mapped[int] = mapped_column(ForeignKey("movimentos.id"))
    valor_total: Mapped[Decimal] = mapped_column(Numeric(15, 2))


class FichaArquiteto(Timestamped, Base):
    """V10-COM-05: relacionamento com o arquiteto/especificador (parceiro): preferências e próximo contato.
    As visitas ficam em crm_atividades (entidade PARCEIRO, tipo VISITA)."""
    __tablename__ = "crm_fichas_arquiteto"
    __table_args__ = (UniqueConstraint("coligada_id", "parceiro_id"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    preferencias: Mapped[str | None] = mapped_column(Text)
    proximo_contato: Mapped[date | None]
    autoriza_dados: Mapped[bool] = mapped_column(default=False)  # o parceiro autorizou guardar preferências
