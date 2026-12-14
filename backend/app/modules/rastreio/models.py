"""Rastreio do pedido do cliente e pós-venda — tabelas (claude-2 — 11/12/2026).

O rastreio não copia dados de outros módulos: as etapas são calculadas a partir da venda (formalização), do pedido
à fábrica (compras), do aviso de embarque e da nota do fornecedor, do contêiner, do recebimento e da agenda de
entrega/montagem. Aqui ficam só o que não existe em lugar nenhum: o histórico de quando cada etapa foi alcançada (e
se o cliente já foi avisado), o prazo de cada marca, os avisos ao cliente, o status recebido de sistemas de fora, o
encaminhamento do pós-venda, as fotos da reclamação, a reclamação à fábrica e a pesquisa de satisfação.
"""
from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Integer, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ConfigRastreio(Base):
    """Configuração por empresa: loja virtual ligada, avisos por e-mail/WhatsApp e o token da integração."""
    __tablename__ = "rst_config"
    __table_args__ = (UniqueConstraint("coligada_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    loja_ativa: Mapped[bool] = mapped_column(default=True)  # catálogo, carrinho e checkout no portal do cliente
    aviso_email: Mapped[bool] = mapped_column(default=True)  # manda e-mail quando há SMTP configurado
    aviso_whatsapp: Mapped[bool] = mapped_column(default=True)  # gera o link do WhatsApp para a equipe enviar
    telefone_whatsapp_loja: Mapped[str | None] = mapped_column(String(20))  # aparece para o cliente falar com a loja
    pesquisa_ativa: Mapped[bool] = mapped_column(default=True)  # pesquisa de satisfação depois da entrega/montagem
    token_hash: Mapped[str | None] = mapped_column(String(64))  # integração de status (Focco, Linx, fábrica)
    token_criado_em: Mapped[datetime | None] = mapped_column(DateTime)
    alterado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    alterado_em: Mapped[datetime | None] = mapped_column(DateTime)


class PrazoMarca(Base):
    """Prazo de entrega prometido por marca (ex.: Artefacto 150 dias corridos, Portobello 75, Bontempo 120)."""
    __tablename__ = "rst_prazos_marca"
    __table_args__ = (UniqueConstraint("coligada_id", "marca_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    marca_id: Mapped[int] = mapped_column(ForeignKey("cml_marcas.id"), index=True)
    dias: Mapped[int] = mapped_column(Integer)
    tipo_dias: Mapped[str] = mapped_column(String(8), default="CORRIDOS")  # CORRIDOS | UTEIS
    base: Mapped[str] = mapped_column(String(12), default="ASSINATURA")  # ASSINATURA | LIBERACAO
    observacao: Mapped[str | None] = mapped_column(String(255))


class MarcoRastreio(Base):
    """Quando cada etapa foi alcançada (por item ou na venda toda) e de onde veio a informação."""
    __tablename__ = "rst_marcos"
    __table_args__ = (UniqueConstraint("formalizacao_id", "etapa", "item"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    formalizacao_id: Mapped[int] = mapped_column(ForeignKey("cml_formalizacoes.id"), index=True)
    etapa: Mapped[str] = mapped_column(String(20))
    item: Mapped[int] = mapped_column(Integer, default=0)  # 0 = a venda toda
    data: Mapped[datetime | None] = mapped_column(DateTime)  # quando aconteceu (vazio = deduzida da etapa seguinte)
    fonte: Mapped[str] = mapped_column(String(255))
    registrado_em: Mapped[datetime] = mapped_column(DateTime)
    avisado: Mapped[bool] = mapped_column(default=False)


class AvisoCliente(Base):
    """Aviso ao cliente: etapa alcançada, prazo alterado, agenda, pesquisa. Aparece no portal; e-mail e WhatsApp."""
    __tablename__ = "rst_avisos"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    formalizacao_id: Mapped[int | None] = mapped_column(ForeignKey("cml_formalizacoes.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(12))  # ETAPA | PRAZO | PESQUISA | RECLAMACAO
    etapa: Mapped[str | None] = mapped_column(String(20))
    titulo: Mapped[str] = mapped_column(String(150))
    mensagem: Mapped[str] = mapped_column(String(1000))
    criado_em: Mapped[datetime] = mapped_column(DateTime, index=True)
    lido_em: Mapped[datetime | None] = mapped_column(DateTime)
    # prazo: a data nova vale para o cliente depois de comunicada; ele registra ciência ou discorda
    data_anterior: Mapped[date | None] = mapped_column(Date)
    data_nova: Mapped[date | None] = mapped_column(Date)
    ciencia: Mapped[str | None] = mapped_column(String(10))  # PENDENTE | CIENTE | CONCORDOU | DISCORDOU
    ciencia_em: Mapped[datetime | None] = mapped_column(DateTime)
    resposta: Mapped[str | None] = mapped_column(String(300))
    criado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    # canais
    email_destino: Mapped[str | None] = mapped_column(String(160))
    email_situacao: Mapped[str] = mapped_column(String(14), default="NAO_SE_APLICA")  # PENDENTE|ENVIADO|FALHOU|SEM_SMTP
    email_em: Mapped[datetime | None] = mapped_column(DateTime)
    whatsapp_numero: Mapped[str | None] = mapped_column(String(20))
    whatsapp_situacao: Mapped[str] = mapped_column(String(14), default="NAO_SE_APLICA")  # A_ENVIAR | ENVIADO
    whatsapp_em: Mapped[datetime | None] = mapped_column(DateTime)
    whatsapp_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class StatusExterno(Base):
    """Situação do pedido recebida de fora (API do integrador, planilha, Promob): vira etapa do rastreio."""
    __tablename__ = "rst_status_externos"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    pedido: Mapped[str] = mapped_column(String(40), index=True)  # número do pedido na fábrica/fornecedor
    etapa: Mapped[str] = mapped_column(String(20))
    data: Mapped[datetime] = mapped_column(DateTime)
    previsao: Mapped[date | None] = mapped_column(Date)  # nova previsão de chegada, quando a fonte informa
    situacao_original: Mapped[str | None] = mapped_column(String(120))  # o texto como veio
    fonte: Mapped[str] = mapped_column(String(20))  # API | PLANILHA | PROMOB | MANUAL
    sistema: Mapped[str | None] = mapped_column(String(40))  # FOCCO | LINX | SUPPLIER_PORTAL | nome livre
    formalizacao_id: Mapped[int | None] = mapped_column(ForeignKey("cml_formalizacoes.id"), index=True)
    recebido_em: Mapped[datetime] = mapped_column(DateTime)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class ListagemPromob(Base):
    """Pedido à fábrica lido do pacote do Promob (.pct): número do pedido, ambiente, totais e itens (uso interno)."""
    __tablename__ = "rst_listagens_promob"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    formalizacao_id: Mapped[int] = mapped_column(ForeignKey("cml_formalizacoes.id"), index=True)
    nome_arquivo: Mapped[str] = mapped_column(String(200))
    sha256: Mapped[str] = mapped_column(String(64))
    numero_pedido: Mapped[str | None] = mapped_column(String(40))
    ambiente: Mapped[str | None] = mapped_column(String(200))
    versao_promob: Mapped[str | None] = mapped_column(String(40))
    total_pedido: Mapped[float | None]
    total_orcamento: Mapped[float | None]
    total_listagem: Mapped[float | None]
    dados: Mapped[dict] = mapped_column(JSON, default=dict)
    importado_em: Mapped[datetime] = mapped_column(DateTime)
    importado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class FilaPosVenda(Base):
    """Quem recebe as reclamações de cada setor (pós-venda, logística, montagem) na empresa."""
    __tablename__ = "rst_filas_posvenda"
    __table_args__ = (UniqueConstraint("coligada_id", "setor"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    setor: Mapped[str] = mapped_column(String(16))  # POS_VENDA | LOGISTICA | MONTAGEM
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class PosVenda(Base):
    """A reclamação do cliente: o chamado, a venda e o item, o setor que cuida, a garantia e a pendência da venda."""
    __tablename__ = "rst_posvenda"
    __table_args__ = (UniqueConstraint("chamado_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    chamado_id: Mapped[int] = mapped_column(ForeignKey("srv_chamados.id"), index=True)
    formalizacao_id: Mapped[int] = mapped_column(ForeignKey("cml_formalizacoes.id"), index=True)
    item: Mapped[int | None] = mapped_column(Integer)
    setor: Mapped[str] = mapped_column(String(16), index=True)
    garantia: Mapped[dict] = mapped_column(JSON, default=dict)
    pendencia_id: Mapped[int | None] = mapped_column(ForeignKey("cml_pendencias.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime)


class FotoPosVenda(Base):
    """Foto enviada pelo cliente na reclamação (guardada no banco; só o dono e a equipe veem)."""
    __tablename__ = "rst_fotos"

    id: Mapped[int] = mapped_column(primary_key=True)
    chamado_id: Mapped[int] = mapped_column(ForeignKey("srv_chamados.id"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    mime: Mapped[str] = mapped_column(String(30))
    tamanho: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    dados: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime)


class ReclamacaoFabrica(Base):
    """Reclamação nossa à fábrica/fornecedor por causa do chamado do cliente (defeito, peça faltante, avaria)."""
    __tablename__ = "rst_reclamacoes_fabrica"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    chamado_id: Mapped[int] = mapped_column(ForeignKey("srv_chamados.id"), index=True)
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    ordem_id: Mapped[int | None] = mapped_column(ForeignKey("ordens_compra.id"))
    pedido_fabrica: Mapped[str | None] = mapped_column(String(40))
    descricao: Mapped[str] = mapped_column(Text)
    protocolo_fabrica: Mapped[str | None] = mapped_column(String(60))
    prazo: Mapped[date | None] = mapped_column(Date)
    situacao: Mapped[str] = mapped_column(String(12), default="ABERTA", index=True)  # ABERTA|ENVIADA|RESPONDIDA|RESOLVIDA
    resposta: Mapped[str | None] = mapped_column(Text)
    email_situacao: Mapped[str] = mapped_column(String(14), default="NAO_SE_APLICA")
    criado_em: Mapped[datetime] = mapped_column(DateTime)
    criado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    atualizado_em: Mapped[datetime | None] = mapped_column(DateTime)


class PesquisaCliente(Base):
    """Pesquisa de satisfação (0 a 10) depois da entrega ou da montagem; nota baixa vira chamado."""
    __tablename__ = "rst_pesquisas"
    __table_args__ = (UniqueConstraint("formalizacao_id", "momento"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    formalizacao_id: Mapped[int] = mapped_column(ForeignKey("cml_formalizacoes.id"), index=True)
    momento: Mapped[str] = mapped_column(String(12))  # ENTREGA | MONTAGEM
    criada_em: Mapped[datetime] = mapped_column(DateTime)
    respondida_em: Mapped[datetime | None] = mapped_column(DateTime)
    nota: Mapped[int | None] = mapped_column(Integer)
    comentario: Mapped[str | None] = mapped_column(String(1000))
    chamado_id: Mapped[int | None] = mapped_column(ForeignKey("srv_chamados.id"))


class AprovacaoProposta(Base):
    """O cliente aprovou a proposta pelo portal (a assinatura do contrato continua sendo a do contrato)."""
    __tablename__ = "rst_aprovacoes_proposta"
    __table_args__ = (UniqueConstraint("formalizacao_id", "versao"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    formalizacao_id: Mapped[int] = mapped_column(ForeignKey("cml_formalizacoes.id"), index=True)
    versao: Mapped[int] = mapped_column(Integer)
    valor: Mapped[str] = mapped_column(String(30))  # o valor aprovado, como foi mostrado
    conta_id: Mapped[int] = mapped_column(ForeignKey("ptl_contas.id"))
    nome: Mapped[str] = mapped_column(String(150))
    ip: Mapped[str | None] = mapped_column(String(60))
    aprovada_em: Mapped[datetime] = mapped_column(DateTime)


class PreferenciaAgenda(Base):
    """Data que o cliente prefere para a entrega ou a montagem, ou a confirmação da data marcada pela loja."""
    __tablename__ = "rst_preferencias_agenda"

    id: Mapped[int] = mapped_column(primary_key=True)
    formalizacao_id: Mapped[int] = mapped_column(ForeignKey("cml_formalizacoes.id"), index=True)
    execucao_id: Mapped[int | None] = mapped_column(ForeignKey("cml_execucoes.id"))
    tipo: Mapped[str] = mapped_column(String(12))  # ENTREGA | MONTAGEM | INSTALACAO
    acao: Mapped[str] = mapped_column(String(10))  # CONFIRMA | PREFERE
    data: Mapped[date | None] = mapped_column(Date)
    periodo: Mapped[str | None] = mapped_column(String(10))  # MANHA | TARDE | QUALQUER
    quem_recebe: Mapped[str | None] = mapped_column(String(120))
    observacao: Mapped[str | None] = mapped_column(String(300))
    conta_id: Mapped[int] = mapped_column(ForeignKey("ptl_contas.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime)
    pendencia_id: Mapped[int | None] = mapped_column(ForeignKey("cml_pendencias.id"))


class ContratoPortal(Base):
    """Envelope de assinatura (módulo Documentos) do contrato da venda, que o cliente assina logado no portal."""
    __tablename__ = "rst_contratos_portal"
    __table_args__ = (UniqueConstraint("formalizacao_id", "envelope_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    formalizacao_id: Mapped[int] = mapped_column(ForeignKey("cml_formalizacoes.id"), index=True)
    envelope_id: Mapped[int] = mapped_column(ForeignKey("doc_envelopes.id"), index=True)
    vinculado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    vinculado_em: Mapped[datetime] = mapped_column(DateTime)
    avisado_conclusao: Mapped[bool] = mapped_column(default=False)
