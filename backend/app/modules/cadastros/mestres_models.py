"""Complementos dos cadastros mestres (Atlas ERP-0013, 0014, 0015, 0017, 0018 e 0023).

Tabelas novas ao lado de `parceiros` e `produtos` (sem alterar as existentes): homologação, documentos e avaliação
do fornecedor; perfil, limites e bloqueios de crédito do cliente; contatos e endereços; marcas, famílias e
coleções; unidades de medida e conversões; classificações fiscais com vigência e regras por UF.
Os dados bancários do fornecedor são os favorecidos do Bancário (`ban_favorecidos`), com titularidade conferida.
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, LargeBinary, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped


# ---- fornecedor (ERP-0013) -----------------------------------------------------------------------

class HomologacaoFornecedor(Timestamped, Base):
    __tablename__ = "cad_fornecedor_homologacao"

    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), unique=True)
    categoria: Mapped[str | None] = mapped_column(String(60))  # categoria de fornecimento
    situacao: Mapped[str] = mapped_column(String(16), default="EM_HOMOLOGACAO")
    # EM_HOMOLOGACAO | HOMOLOGADO | SUSPENSO | REPROVADO
    risco_compliance: Mapped[str] = mapped_column(String(6), default="MEDIO")  # BAIXO | MEDIO | ALTO
    bloqueio_compra: Mapped[bool] = mapped_column(default=False)
    bloqueio_pagamento: Mapped[bool] = mapped_column(default=False)
    motivo_bloqueio: Mapped[str | None] = mapped_column(String(300))
    moeda: Mapped[str] = mapped_column(String(3), default="BRL")
    condicao_id: Mapped[int | None] = mapped_column(ForeignKey("condicoes_pagamento.id"))  # prazo de pagamento
    homologado_em: Mapped[date | None]
    homologado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    validade: Mapped[date | None]  # revisão periódica da homologação
    observacao: Mapped[str | None] = mapped_column(Text)


class DocumentoFornecedor(Timestamped, Base):
    __tablename__ = "cad_fornecedor_documentos"

    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(20))
    # CND_FEDERAL | FGTS | TRABALHISTA | ESTADUAL | MUNICIPAL | CONTRATO_SOCIAL | ALVARA | OUTRO
    numero: Mapped[str | None] = mapped_column(String(60))
    emissao: Mapped[date | None]
    validade: Mapped[date | None]
    obrigatorio: Mapped[bool] = mapped_column(default=True)
    arquivo_nome: Mapped[str | None] = mapped_column(String(150))
    arquivo_tipo: Mapped[str | None] = mapped_column(String(80))
    arquivo: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)


class AvaliacaoFornecedor(Base):
    __tablename__ = "cad_fornecedor_avaliacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    data: Mapped[date]
    qualidade: Mapped[int]  # notas de 1 a 5
    prazo: Mapped[int]
    preco: Mapped[int]
    atendimento: Mapped[int]
    nota: Mapped[Decimal] = mapped_column(Numeric(4, 2))
    comentario: Mapped[str | None] = mapped_column(String(500))
    avaliador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


# ---- cliente (ERP-0014) ------------------------------------------------------------------------------

class PerfilCliente(Timestamped, Base):
    __tablename__ = "cad_cliente_perfil"

    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), unique=True)
    vendedor_id: Mapped[int | None] = mapped_column(ForeignKey("vendedores.id"))
    tabela_preco_id: Mapped[int | None]  # tabela de preços de vendas (movimentos)
    condicao_id: Mapped[int | None] = mapped_column(ForeignKey("condicoes_pagamento.id"))
    canal: Mapped[str | None] = mapped_column(String(30))  # LOJA | ARQUITETO | CONSTRUTORA | ONLINE | ...
    segmento: Mapped[str | None] = mapped_column(String(60))
    observacao: Mapped[str | None] = mapped_column(Text)


class LimiteCreditoCondicao(Base):
    """Limite do cliente para vendas numa condição de pagamento (além do limite geral do parceiro)."""
    __tablename__ = "cad_limites_condicao"
    __table_args__ = (UniqueConstraint("parceiro_id", "condicao_id", name="uq_limite_condicao"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    condicao_id: Mapped[int] = mapped_column(ForeignKey("condicoes_pagamento.id"))
    limite: Mapped[Decimal] = mapped_column(Numeric(15, 2))


class LimiteCreditoGrupo(Base):
    """Limite consolidado do grupo de clientes (todas as empresas do mesmo grupo somadas)."""
    __tablename__ = "cad_limites_grupo"

    id: Mapped[int] = mapped_column(primary_key=True)
    grupo_id: Mapped[int] = mapped_column(ForeignKey("grupos_parceiro.id"), unique=True)
    limite: Mapped[Decimal] = mapped_column(Numeric(15, 2))


class BloqueioCredito(Base):
    """Bloqueio manual com motivo e período; o desbloqueio fica registrado."""
    __tablename__ = "cad_bloqueios_credito"

    id: Mapped[int] = mapped_column(primary_key=True)
    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    motivo: Mapped[str] = mapped_column(String(300))
    inicio: Mapped[date]
    fim: Mapped[date | None]
    ativo: Mapped[bool] = mapped_column(default=True)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    desbloqueado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    desbloqueado_em: Mapped[datetime | None] = mapped_column(DateTime)


class ParametroCredito(Base):
    """Regras de bloqueio automático aplicadas a todos os clientes (uma linha)."""
    __tablename__ = "cad_parametros_credito"

    id: Mapped[int] = mapped_column(primary_key=True)
    bloquear_com_vencido_dias: Mapped[int | None]  # vale quando o parceiro não tem tolerância própria
    bloquear_risco_alto: Mapped[bool] = mapped_column(default=False)
    exigir_limite: Mapped[bool] = mapped_column(default=False)  # venda a prazo sem limite cadastrado é recusada


# ---- contatos e endereços (ERP-0015) ------------------------------------------------------------

class ContatoParceiro(Timestamped, Base):
    __tablename__ = "cad_contatos"

    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    papel: Mapped[str] = mapped_column(String(14), default="COMERCIAL")
    # COMERCIAL | FINANCEIRO | FISCAL | COBRANCA | ENTREGA | COMPRAS | DIRETORIA
    cargo: Mapped[str | None] = mapped_column(String(80))
    email: Mapped[str | None] = mapped_column(String(160))
    telefone: Mapped[str | None] = mapped_column(String(30))
    principal: Mapped[bool] = mapped_column(default=False)
    inicio_vigencia: Mapped[date | None]
    fim_vigencia: Mapped[date | None]
    ativo: Mapped[bool] = mapped_column(default=True)


class EnderecoParceiro(Timestamped, Base):
    __tablename__ = "cad_enderecos"

    parceiro_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(12), default="ENTREGA")  # ENTREGA | COBRANCA | FATURAMENTO | RETIRADA | OBRA
    descricao: Mapped[str | None] = mapped_column(String(80))
    cep: Mapped[str | None] = mapped_column(String(8))
    logradouro: Mapped[str] = mapped_column(String(150))
    numero: Mapped[str | None] = mapped_column(String(20))
    complemento: Mapped[str | None] = mapped_column(String(80))
    bairro: Mapped[str | None] = mapped_column(String(80))
    cidade: Mapped[str] = mapped_column(String(80))
    uf: Mapped[str] = mapped_column(String(2))
    codigo_ibge: Mapped[str | None] = mapped_column(String(7))
    principal: Mapped[bool] = mapped_column(default=False)
    ativo: Mapped[bool] = mapped_column(default=True)


# ---- marcas, famílias e coleções (ERP-0017) --------------------------------------------------------

class Marca(Timestamped, Base):
    __tablename__ = "cad_marcas"
    # claude-2 — decisão de 27/11 (PT10): vazio = do grupo (só o administrador altera/distribui); preenchido = da empresa
    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"), index=True)

    codigo: Mapped[str] = mapped_column(String(20), unique=True)
    nome: Mapped[str] = mapped_column(String(80))
    fabricante_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"))
    pais_origem: Mapped[str | None] = mapped_column(String(40))
    situacao: Mapped[str] = mapped_column(String(8), default="ATIVA")  # ATIVA | INATIVA
    imagem_nome: Mapped[str | None] = mapped_column(String(150))
    imagem_tipo: Mapped[str | None] = mapped_column(String(80))
    imagem: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)


class FamiliaProduto(Timestamped, Base):
    """Árvore família → grupo → subgrupo → linha."""
    __tablename__ = "cad_familias"
    # claude-2 — decisão de 27/11 (PT10): vazio = do grupo (só o administrador altera/distribui); preenchido = da empresa
    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"), index=True)

    codigo: Mapped[str] = mapped_column(String(20), unique=True)
    nome: Mapped[str] = mapped_column(String(80))
    nivel: Mapped[str] = mapped_column(String(8), default="FAMILIA")  # FAMILIA | GRUPO | SUBGRUPO | LINHA
    pai_id: Mapped[int | None] = mapped_column(ForeignKey("cad_familias.id"))
    ativo: Mapped[bool] = mapped_column(default=True)


class Colecao(Timestamped, Base):
    __tablename__ = "cad_colecoes"
    # claude-2 — decisão de 27/11 (PT10): vazio = do grupo (só o administrador altera/distribui); preenchido = da empresa
    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"), index=True)

    codigo: Mapped[str] = mapped_column(String(20), unique=True)
    nome: Mapped[str] = mapped_column(String(80))
    marca_id: Mapped[int | None] = mapped_column(ForeignKey("cad_marcas.id"))
    lancamento: Mapped[date | None]
    descontinuacao: Mapped[date | None]


class ProdutoClassificacao(Base):
    __tablename__ = "cad_produto_classificacao"

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), unique=True)
    marca_id: Mapped[int | None] = mapped_column(ForeignKey("cad_marcas.id"), index=True)
    familia_id: Mapped[int | None] = mapped_column(ForeignKey("cad_familias.id"), index=True)
    colecao_id: Mapped[int | None] = mapped_column(ForeignKey("cad_colecoes.id"))
    codigo_legado: Mapped[str | None] = mapped_column(String(40))
    vigencia_inicio: Mapped[date | None]
    vigencia_fim: Mapped[date | None]


class ImagemProduto(Base):
    __tablename__ = "cad_produto_imagens"

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    nome: Mapped[str] = mapped_column(String(150))
    tipo: Mapped[str] = mapped_column(String(80))
    conteudo: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    principal: Mapped[bool] = mapped_column(default=False)
    criada_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


# ---- unidades de medida (ERP-0018) -------------------------------------------------------------

class UnidadeMedida(Timestamped, Base):
    __tablename__ = "cad_unidades"

    sigla: Mapped[str] = mapped_column(String(6), unique=True)
    descricao: Mapped[str] = mapped_column(String(60))
    dimensao: Mapped[str] = mapped_column(String(12), default="QUANTIDADE")
    # QUANTIDADE | MASSA | VOLUME | COMPRIMENTO | AREA | TEMPO
    casas_decimais: Mapped[int] = mapped_column(default=0)
    permite_fracao: Mapped[bool] = mapped_column(default=False)
    unidade_tributavel: Mapped[str | None] = mapped_column(String(6))  # uTrib da NF-e quando difere
    ativa: Mapped[bool] = mapped_column(default=True)


class ConversaoUnidade(Base):
    """origem × fator = destino. Sem produto, vale para todos; com produto, só para ele (ex.: CX de 12 UN)."""
    __tablename__ = "cad_conversoes_unidade"
    __table_args__ = (UniqueConstraint("origem", "destino", "produto_id", name="uq_conversao_unidade"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    origem: Mapped[str] = mapped_column(String(6))
    destino: Mapped[str] = mapped_column(String(6))
    fator: Mapped[Decimal] = mapped_column(Numeric(18, 8))
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"), index=True)


# ---- classificações fiscais (ERP-0023) -------------------------------------------------------------

class ClassificacaoFiscal(Timestamped, Base):
    """NCM com descrição, CEST, CFOP sugeridos, benefício e vigência; uma por NCM em cada período."""
    __tablename__ = "cad_classificacoes_fiscais"

    codigo: Mapped[str] = mapped_column(String(20), unique=True)
    ncm: Mapped[str] = mapped_column(String(8), index=True)
    descricao: Mapped[str] = mapped_column(String(200))
    cest: Mapped[str | None] = mapped_column(String(7))
    regime: Mapped[str] = mapped_column(String(10), default="TODOS")  # TODOS | NORMAL | SIMPLES
    operacao: Mapped[str] = mapped_column(String(8), default="AMBAS")  # AMBAS | ENTRADA | SAIDA
    cfop_interno: Mapped[str | None] = mapped_column(String(4))
    cfop_interestadual: Mapped[str | None] = mapped_column(String(4))
    beneficio_fiscal: Mapped[str | None] = mapped_column(String(10))  # cBenef
    natureza_economica: Mapped[str | None] = mapped_column(String(60))
    tipo_documento: Mapped[str | None] = mapped_column(String(10))  # NFE | NFCE | NFSE
    aliquota_ipi: Mapped[Decimal | None] = mapped_column(Numeric(7, 4))
    vigencia_inicio: Mapped[date]
    vigencia_fim: Mapped[date | None]


class RegraUfClassificacao(Base):
    __tablename__ = "cad_classificacao_uf"
    __table_args__ = (UniqueConstraint("classificacao_id", "uf_origem", "uf_destino", name="uq_classificacao_uf"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    classificacao_id: Mapped[int] = mapped_column(ForeignKey("cad_classificacoes_fiscais.id", ondelete="CASCADE"),
                                                  index=True)
    uf_origem: Mapped[str] = mapped_column(String(2))
    uf_destino: Mapped[str] = mapped_column(String(2))
    aliquota_icms: Mapped[Decimal] = mapped_column(Numeric(7, 4))
    mva: Mapped[Decimal | None] = mapped_column(Numeric(7, 4))
    fcp: Mapped[Decimal | None] = mapped_column(Numeric(7, 4))
    excecao: Mapped[str | None] = mapped_column(String(200))


# ---- ficha técnica e variantes (ERP-0027) -------------------------------------------------------

class AtributoProduto(Base):
    """Linha da ficha técnica: característica, valor e unidade, agrupadas (Dimensões, Elétrica...)."""
    __tablename__ = "cad_produto_atributos"

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id", ondelete="CASCADE"), index=True)
    grupo: Mapped[str | None] = mapped_column(String(60))
    nome: Mapped[str] = mapped_column(String(80))
    valor: Mapped[str] = mapped_column(String(200))
    unidade: Mapped[str | None] = mapped_column(String(20))
    ordem: Mapped[int] = mapped_column(default=0)


class VarianteProduto(Base):
    """SKU que é variação de um produto modelo (cor, tamanho, voltagem): cada variante tem código, estoque e preço."""
    __tablename__ = "cad_produto_variantes"

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_pai_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), unique=True)
    atributos: Mapped[str] = mapped_column(String(500))  # JSON {"cor": "azul", "voltagem": "220V"}


# claude-2 — V10 AUT-078: modelo de ficha técnica por grupo de produto
class TemplateFichaGrupo(Base):
    __tablename__ = "cad_template_ficha_grupo"
    __table_args__ = (UniqueConstraint("grupo_id", "nome", name="uq_template_ficha_grupo_nome"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    grupo_id: Mapped[int] = mapped_column(ForeignKey("grupos_estoque.id", ondelete="CASCADE"), index=True)
    nome: Mapped[str] = mapped_column(String(80))
    obrigatorio: Mapped[bool] = mapped_column(default=True)
    unidade: Mapped[str | None] = mapped_column(String(20))
    dominio: Mapped[str | None] = mapped_column(String(500))  # valores permitidos separados por ";"; vazio = livre
