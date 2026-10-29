"""Portal do cliente e e-commerce (Atlas ERP-0291 a ERP-0301) e a identidade externa dos dois portais.

A conta externa (`ptl_contas`) é de um parceiro — cliente ou fornecedor —, não um usuário interno. Ela tem login,
sessões (`ptl_sessoes`) e escopo próprios; o portal de fornecedores (`portal_fornecedor`) usa a mesma conta com
`tipo = FORNECEDOR`.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, LargeBinary, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

TIPOS_CONTA = ("CLIENTE", "FORNECEDOR")
# CONVIDADO (aguarda ativar pelo link) | ATIVO | BLOQUEADO
ESTADOS_CONTA = ("CONVIDADO", "ATIVO", "BLOQUEADO")


# ---- identidade externa (comum aos dois portais) ------------------------------------------------

class ContaPortal(Timestamped, Base):
    __tablename__ = "ptl_contas"
    __table_args__ = (UniqueConstraint("tipo", "email", name="uq_ptl_conta_email"),)

    tipo: Mapped[str] = mapped_column(String(10), index=True)  # CLIENTE | FORNECEDOR
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)  # empresa vendedora/contratante
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))  # filial que atende pedidos e chamados
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(160))
    senha_hash: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(10), default="CONVIDADO", index=True)
    convite_hash: Mapped[str | None] = mapped_column(String(64), index=True)  # SHA-256 do link; o link não fica salvo
    convite_expira: Mapped[datetime | None] = mapped_column(DateTime)
    tentativas_falhas: Mapped[int] = mapped_column(default=0)
    bloqueado_ate: Mapped[datetime | None] = mapped_column(DateTime)  # bloqueio temporário por senha errada
    motivo_bloqueio: Mapped[str | None] = mapped_column(String(255))
    ultimo_acesso: Mapped[datetime | None] = mapped_column(DateTime)
    termos_aceitos_em: Mapped[datetime | None] = mapped_column(DateTime)
    consentimento_marketing: Mapped[bool] = mapped_column(default=False)
    convidado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class SessaoPortal(Base):
    __tablename__ = "ptl_sessoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    jti: Mapped[str] = mapped_column(String(40), unique=True)
    conta_id: Mapped[int] = mapped_column(ForeignKey("ptl_contas.id", ondelete="CASCADE"), index=True)
    escopo: Mapped[str] = mapped_column(String(20))  # PORTAL_CLIENTE | PORTAL_FORNECEDOR
    criada_em: Mapped[datetime] = mapped_column(DateTime)
    expira_em: Mapped[datetime] = mapped_column(DateTime)
    ultimo_uso: Mapped[datetime] = mapped_column(DateTime)
    ip: Mapped[str | None] = mapped_column(String(45))
    revogada: Mapped[bool] = mapped_column(default=False)


class AlteracaoCadastro(Timestamped, Base):
    """Mudança de dado sensível pedida pelo parceiro no portal (razão social, IE, endereço fiscal, dados bancários):
    só vale depois da aprovação interna."""
    __tablename__ = "ptl_alteracoes_cadastro"

    conta_id: Mapped[int] = mapped_column(ForeignKey("ptl_contas.id"), index=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    dados: Mapped[str] = mapped_column(Text)  # JSON {campo: novo valor}
    justificativa: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(10), default="PENDENTE", index=True)  # PENDENTE | APROVADA | RECUSADA
    motivo: Mapped[str | None] = mapped_column(String(255))
    decidido_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime)


# ---- configuração e onboarding (ERP-0292) -------------------------------------------------------

class ConfigPortal(Timestamped, Base):
    """Parâmetros do e-commerce por coligada (canal PORTAL)."""
    __tablename__ = "ptl_config"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), unique=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    tipo_pedido_id: Mapped[int | None] = mapped_column(ForeignKey("tipos_movimento.id"))
    tabela_preco_id: Mapped[int | None] = mapped_column(ForeignKey("tabelas_preco.id"))  # sem perfil do cliente
    convenio_id: Mapped[int | None] = mapped_column(ForeignKey("cob_convenios.id"))  # 2ª via de boleto e Pix
    condicoes: Mapped[str | None] = mapped_column(String(200))  # ids das condições aceitas no checkout (vazio = todas)
    valor_minimo_pedido: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    prazo_entrega_dias: Mapped[int] = mapped_column(default=3)  # com estoque
    prazo_sem_estoque_dias: Mapped[int] = mapped_column(default=15)
    dias_devolucao: Mapped[int] = mapped_column(default=30)  # prazo para pedir devolução a partir da NF
    aceita_autocadastro: Mapped[bool] = mapped_column(default=True)


class PreCadastro(Timestamped, Base):
    """Cadastro feito pelo próprio cliente na página pública; vira parceiro e conta após a análise interna."""
    __tablename__ = "ptl_pre_cadastros"

    tipo_pessoa: Mapped[str] = mapped_column(String(1))
    nome: Mapped[str] = mapped_column(String(150))
    cpf_cnpj: Mapped[str] = mapped_column(String(14), index=True)
    email: Mapped[str] = mapped_column(String(160))
    telefone: Mapped[str | None] = mapped_column(String(30))
    inscricao_estadual: Mapped[str | None] = mapped_column(String(20))
    cep: Mapped[str | None] = mapped_column(String(8))
    logradouro: Mapped[str] = mapped_column(String(150))
    numero: Mapped[str | None] = mapped_column(String(20))
    complemento: Mapped[str | None] = mapped_column(String(80))
    bairro: Mapped[str | None] = mapped_column(String(80))
    cidade: Mapped[str] = mapped_column(String(80))
    uf: Mapped[str] = mapped_column(String(2))
    codigo_ibge: Mapped[str | None] = mapped_column(String(7))
    termos_aceitos_em: Mapped[datetime] = mapped_column(DateTime)
    consentimento_marketing: Mapped[bool] = mapped_column(default=False)
    ip: Mapped[str | None] = mapped_column(String(45))
    status: Mapped[str] = mapped_column(String(10), default="PENDENTE", index=True)  # PENDENTE | APROVADO | RECUSADO
    motivo: Mapped[str | None] = mapped_column(String(255))
    parceiro_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    conta_id: Mapped[int | None] = mapped_column(ForeignKey("ptl_contas.id"))
    decidido_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class Cupom(Timestamped, Base):
    __tablename__ = "ptl_cupons"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_ptl_cupom"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str | None] = mapped_column(String(120))
    percentual: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    valor_minimo: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    validade_inicio: Mapped[date | None]
    validade_fim: Mapped[date | None]
    ativo: Mapped[bool] = mapped_column(default=True)


# ---- carrinho e checkout (ERP-0295, ERP-0296) ---------------------------------------------------

class Carrinho(Timestamped, Base):
    __tablename__ = "ptl_carrinhos"

    conta_id: Mapped[int] = mapped_column(ForeignKey("ptl_contas.id"), index=True)
    status: Mapped[str] = mapped_column(String(10), default="ABERTO", index=True)  # ABERTO | CONVERTIDO
    cupom_id: Mapped[int | None] = mapped_column(ForeignKey("ptl_cupons.id"))
    endereco_entrega_id: Mapped[int | None] = mapped_column(ForeignKey("cad_enderecos.id"))

    itens: Mapped[list["ItemCarrinhoPortal"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                       order_by="ItemCarrinhoPortal.id")


class ItemCarrinhoPortal(Base):
    __tablename__ = "ptl_carrinho_itens"
    __table_args__ = (UniqueConstraint("carrinho_id", "produto_id", name="uq_ptl_carrinho_item"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    carrinho_id: Mapped[int] = mapped_column(ForeignKey("ptl_carrinhos.id", ondelete="CASCADE"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))


class PedidoPortal(Timestamped, Base):
    """Checkout concluído: liga o pedido de venda (movimento) ao carrinho, ao pagamento escolhido e ao antifraude."""
    __tablename__ = "ptl_pedidos"

    conta_id: Mapped[int] = mapped_column(ForeignKey("ptl_contas.id"), index=True)
    carrinho_id: Mapped[int] = mapped_column(ForeignKey("ptl_carrinhos.id"))
    movimento_id: Mapped[int] = mapped_column(ForeignKey("movimentos.id"), unique=True)
    cupom_id: Mapped[int | None] = mapped_column(ForeignKey("ptl_cupons.id"))
    endereco_entrega: Mapped[str] = mapped_column(String(300))
    endereco_cobranca: Mapped[str | None] = mapped_column(String(300))
    transportadora_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    prazo_frete_dias: Mapped[int | None]
    valor_frete: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)
    forma_pagamento: Mapped[str] = mapped_column(String(10))  # BOLETO | PIX | CARTAO
    token_pagamento: Mapped[str | None] = mapped_column(String(120))  # token do meio (nunca o número do cartão)
    parcelas: Mapped[int] = mapped_column(default=1)
    status_pagamento: Mapped[str] = mapped_column(String(12), default="PENDENTE")  # PENDENTE | AUTORIZADO
    antifraude: Mapped[str] = mapped_column(String(10), default="APROVADO")  # APROVADO | REVISAO
    antifraude_motivos: Mapped[str | None] = mapped_column(Text)
    termos_aceitos_em: Mapped[datetime] = mapped_column(DateTime)
    valor_final: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)


# ---- devolução (ERP-0298) ---------------------------------------------------------------------

class DevolucaoPortal(Timestamped, Base):
    __tablename__ = "ptl_devolucoes"

    conta_id: Mapped[int] = mapped_column(ForeignKey("ptl_contas.id"), index=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    movimento_id: Mapped[int] = mapped_column(ForeignKey("movimentos.id"), index=True)  # NF de venda de origem
    condicao_produto: Mapped[str] = mapped_column(String(14))  # LACRADO | ABERTO | USADO | AVARIADO
    forma_reembolso: Mapped[str] = mapped_column(String(10))  # CREDITO | ESTORNO | TROCA
    motivo: Mapped[str] = mapped_column(String(500))
    fotos: Mapped[str | None] = mapped_column(Text)  # JSON com até 5 URLs/arquivos
    # SOLICITADA | APROVADA | APROVADA_PARCIAL | RECUSADA | CANCELADA
    status: Mapped[str] = mapped_column(String(16), default="SOLICITADA", index=True)
    parecer: Mapped[str | None] = mapped_column(String(500))
    devolucao_movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))
    decidido_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime)

    itens: Mapped[list["ItemDevolucaoPortal"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                              order_by="ItemDevolucaoPortal.id")


class ItemDevolucaoPortal(Base):
    __tablename__ = "ptl_devolucao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    devolucao_id: Mapped[int] = mapped_column(ForeignKey("ptl_devolucoes.id", ondelete="CASCADE"), index=True)
    movimento_item_id: Mapped[int] = mapped_column(ForeignKey("movimento_itens.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(15, 4))
    motivo: Mapped[str | None] = mapped_column(String(255))
    resultado_inspecao: Mapped[str | None] = mapped_column(String(255))
    aprovado: Mapped[bool | None]


# ---- avaliações e atendimento (ERP-0301) --------------------------------------------------------

class AvaliacaoPortal(Timestamped, Base):
    __tablename__ = "ptl_avaliacoes"

    conta_id: Mapped[int] = mapped_column(ForeignKey("ptl_contas.id"), index=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    movimento_id: Mapped[int | None] = mapped_column(ForeignKey("movimentos.id"))
    chamado_id: Mapped[int | None] = mapped_column(ForeignKey("srv_chamados.id"))
    nota: Mapped[int]  # 1 a 5
    comentario: Mapped[str | None] = mapped_column(String(1000))
    categoria_problema: Mapped[str | None] = mapped_column(String(12))  # PRODUTO | ENTREGA | ATENDIMENTO | ...
    contato_preferido: Mapped[str] = mapped_column(String(10), default="EMAIL")  # EMAIL | TELEFONE | WHATSAPP
    status: Mapped[str] = mapped_column(String(10), default="ABERTA", index=True)  # ABERTA | RESPONDIDA
    chamado_gerado_id: Mapped[int | None] = mapped_column(ForeignKey("srv_chamados.id"))

    respostas: Mapped[list["RespostaAvaliacao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                order_by="RespostaAvaliacao.id")


class RespostaAvaliacao(Base):
    __tablename__ = "ptl_avaliacao_respostas"

    id: Mapped[int] = mapped_column(primary_key=True)
    avaliacao_id: Mapped[int] = mapped_column(ForeignKey("ptl_avaliacoes.id", ondelete="CASCADE"), index=True)
    data: Mapped[datetime] = mapped_column(DateTime)
    autor: Mapped[str] = mapped_column(String(10))  # CLIENTE | EMPRESA
    responsavel: Mapped[str] = mapped_column(String(120))
    mensagem: Mapped[str] = mapped_column(String(1000))



# ---- pagamento do checkout (ERP-0296) ------------------------------------------------------------

class GatewayPagamento(Timestamped, Base):
    """Gateway de cartão da coligada (Mercado Pago ou Asaas). A credencial fica cifrada e nunca volta pela API."""
    __tablename__ = "ptl_gateways"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), unique=True)
    provedor: Mapped[str] = mapped_column(String(14))  # MERCADO_PAGO | ASAAS
    ambiente: Mapped[str] = mapped_column(String(10), default="SANDBOX")  # SANDBOX | PRODUCAO
    base_url: Mapped[str] = mapped_column(String(300))
    chave_publica: Mapped[str | None] = mapped_column(String(200))  # tokenização no navegador (SDK do gateway)
    segredos: Mapped[bytes | None] = mapped_column(LargeBinary)  # Fernet: access_token e segredo do webhook
    conta_bancaria_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"))  # onde o gateway liquida
    parcelas_maximas: Mapped[int] = mapped_column(default=12)
    ativo: Mapped[bool] = mapped_column(default=True)


class PagamentoPortal(Timestamped, Base):
    """Cobrança do pedido feita no checkout: título de adiantamento + Pix, boleto ou cartão no gateway.

    O título (adiantamento do cliente) é cobrado pela cobrança bancária; pago, ele compensa os títulos da NF
    quando o pedido é faturado. A confirmação do cartão é única por (gateway, id externo).
    """
    __tablename__ = "ptl_pagamentos"
    __table_args__ = (UniqueConstraint("gateway_id", "id_externo"),)

    pedido_id: Mapped[int] = mapped_column(ForeignKey("ptl_pedidos.id"), unique=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    forma: Mapped[str] = mapped_column(String(10))  # PIX | BOLETO | CARTAO
    titulo_id: Mapped[int] = mapped_column(ForeignKey("titulos.id"), index=True)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    cobranca_pix_id: Mapped[int | None] = mapped_column(ForeignKey("cob_pix.id"))
    boleto_id: Mapped[int | None] = mapped_column(ForeignKey("cob_boletos.id"))
    gateway_id: Mapped[int | None] = mapped_column(ForeignKey("ptl_gateways.id"))
    id_externo: Mapped[str | None] = mapped_column(String(60))
    parcelas: Mapped[int] = mapped_column(default=1)
    bandeira: Mapped[str | None] = mapped_column(String(20))
    ultimos_digitos: Mapped[str | None] = mapped_column(String(4))
    autorizacao: Mapped[str | None] = mapped_column(String(40))
    # PENDENTE | CONFIRMADO | RECUSADO | CANCELADO | ESTORNADO
    status: Mapped[str] = mapped_column(String(10), default="PENDENTE", index=True)
    status_externo: Mapped[str | None] = mapped_column(String(40))
    mensagem: Mapped[str | None] = mapped_column(String(300))
    confirmado_em: Mapped[datetime | None] = mapped_column(DateTime)
    baixa_id: Mapped[int | None] = mapped_column(ForeignKey("baixas.id"))
    valor_compensado: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0)  # já aplicado nos títulos da NF
