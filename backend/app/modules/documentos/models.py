from datetime import date, datetime

from sqlalchemy import JSON, ForeignKey, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped


class Documento(Timestamped, Base):
    __tablename__ = "doc_documentos"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    proprietario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    titulo: Mapped[str] = mapped_column(String(180))
    tipo: Mapped[str] = mapped_column(String(60))
    area: Mapped[str] = mapped_column(String(80), default="")
    tags: Mapped[str] = mapped_column(String(255), default="")
    classificacao: Mapped[str] = mapped_column(String(12), default="RESTRITO")
    estado: Mapped[str] = mapped_column(String(16), default="RASCUNHO", index=True)
    versao_atual: Mapped[int] = mapped_column(default=0)
    versao_publicada: Mapped[int | None]
    validade: Mapped[date | None]
    reter_ate: Mapped[date]
    base_retencao: Mapped[str] = mapped_column(String(255))
    legal_hold: Mapped[bool] = mapped_column(default=False)
    descarte_solicitado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    # claude-2 — V10 pacote E: origem do documento (AUT-054/066), ciência por versão (DOC-02), classe sugerida (AUT-066)
    entidade_origem: Mapped[str | None] = mapped_column(String(40), index=True)
    registro_id: Mapped[int | None] = mapped_column(index=True)
    exige_ciencia: Mapped[bool] = mapped_column(default=False, server_default="false")
    tipo_sugerido: Mapped[str | None] = mapped_column(String(60))
    a_classificar: Mapped[bool] = mapped_column(default=False, server_default="false", index=True)


class Versao(Base):
    __tablename__ = "doc_versoes"
    __table_args__ = (UniqueConstraint("documento_id", "numero"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("doc_documentos.id"), index=True)
    numero: Mapped[int]
    nome: Mapped[str] = mapped_column(String(180))
    mime: Mapped[str] = mapped_column(String(100))
    tamanho: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    conteudo: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    motivo: Mapped[str] = mapped_column(String(255))
    editor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime]
    aprovado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None]


class Acesso(Base):
    __tablename__ = "doc_acessos"
    __table_args__ = (UniqueConstraint("documento_id", "usuario_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("doc_documentos.id"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    papel: Mapped[str] = mapped_column(String(10))


class Evento(Base):
    __tablename__ = "doc_eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("doc_documentos.id"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    acao: Mapped[str] = mapped_column(String(35))
    versao: Mapped[int]
    mensagem: Mapped[str] = mapped_column(Text)
    data: Mapped[datetime]


# ---- índice textual e trilha de acesso (ERP-0402 e ERP-0404) ------------------------------------

class TextoVersao(Base):
    """Texto extraído de cada versão (PDF via pypdf, texto/XML/CSV decodificado) e a categoria do motivo."""
    __tablename__ = "doc_textos"

    id: Mapped[int] = mapped_column(primary_key=True)
    versao_id: Mapped[int] = mapped_column(ForeignKey("doc_versoes.id"), unique=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("doc_documentos.id"), index=True)
    categoria_motivo: Mapped[str] = mapped_column(String(20), default="OUTRO")
    texto: Mapped[str] = mapped_column(Text, default="")
    paginas: Mapped[int | None]
    extraido_em: Mapped[datetime]


class Trilha(Base):
    """Quem consultou, baixou ou tentou acessar um documento (inclusive negado), com IP mascarado."""
    __tablename__ = "doc_trilha"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    recurso: Mapped[str] = mapped_column(String(12))  # DOCUMENTO | FISCAL | ASSINATURA | PESQUISA
    documento_id: Mapped[int | None] = mapped_column(index=True)
    referencia: Mapped[str] = mapped_column(String(160), default="")
    operacao: Mapped[str] = mapped_column(String(30))
    versao: Mapped[int | None]
    download: Mapped[bool] = mapped_column(default=False)
    resultado: Mapped[str] = mapped_column(String(10), default="PERMITIDO")  # PERMITIDO | NEGADO
    motivo: Mapped[str] = mapped_column(String(255), default="")
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    ip_mascarado: Mapped[str] = mapped_column(String(60), default="")
    data: Mapped[datetime] = mapped_column(index=True)


# ---- tabela de temporalidade e descarte (ERP-0403) ----------------------------------------------

class ClasseDocumental(Timestamped, Base):
    __tablename__ = "doc_classes"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(120))
    descricao: Mapped[str] = mapped_column(Text, default="")
    prazo_anos: Mapped[int] = mapped_column(default=5)
    evento_inicial: Mapped[str] = mapped_column(String(12), default="CRIACAO")  # CRIACAO | VALIDADE
    destinacao: Mapped[str] = mapped_column(String(18), default="ELIMINAR")  # ELIMINAR | GUARDA_PERMANENTE
    base_legal: Mapped[str] = mapped_column(String(255))
    fiscal: Mapped[bool] = mapped_column(default=False)
    ativo: Mapped[bool] = mapped_column(default=True)


class ClassificacaoDocumento(Base):
    __tablename__ = "doc_documento_classes"

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("doc_documentos.id"), unique=True)
    classe_id: Mapped[int] = mapped_column(ForeignKey("doc_classes.id"), index=True)
    vinculado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    vinculado_em: Mapped[datetime]


class LoteDescarte(Timestamped, Base):
    """Descarte em lote: pedido, aprovação por outra pessoa e termo de eliminação com os hashes."""
    __tablename__ = "doc_descartes"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    numero: Mapped[str] = mapped_column(String(20), index=True)
    classe_id: Mapped[int | None] = mapped_column(ForeignKey("doc_classes.id"))
    justificativa: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(14), default="RASCUNHO", index=True)
    # RASCUNHO | EM_APROVACAO | EXECUTADO | REPROVADO | CANCELADO
    itens: Mapped[list] = mapped_column(JSON, default=list)
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None]
    parecer: Mapped[str] = mapped_column(Text, default="")
    termo: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    termo_sha256: Mapped[str | None] = mapped_column(String(64))


# ---- modelos e geração automática (ERP-0399 e ERP-0400) -----------------------------------------

class Modelo(Timestamped, Base):
    __tablename__ = "doc_modelos"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(30))
    nome: Mapped[str] = mapped_column(String(120))
    documento_tipo: Mapped[str] = mapped_column(String(30))
    entidade_origem: Mapped[str] = mapped_column(String(12), default="LIVRE")
    tipo_saida: Mapped[str] = mapped_column(String(4), default="PDF")  # PDF | TXT
    idioma: Mapped[str] = mapped_column(String(5), default="pt-BR")
    usar_logo: Mapped[bool] = mapped_column(default=True)  # cabeçalho com razão social e CNPJ da empresa
    classificacao: Mapped[str] = mapped_column(String(12), default="RESTRITO")
    classe_id: Mapped[int | None] = mapped_column(ForeignKey("doc_classes.id"))
    corpo: Mapped[str] = mapped_column(Text)
    variaveis: Mapped[list] = mapped_column(JSON, default=list)
    revisao: Mapped[int] = mapped_column(default=1)
    revisao_aprovada: Mapped[int | None]
    estado: Mapped[str] = mapped_column(String(14), default="RASCUNHO", index=True)
    # RASCUNHO | EM_APROVACAO | APROVADO | INATIVO
    criado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    enviado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime | None]
    observacao: Mapped[str] = mapped_column(Text, default="")


class RevisaoModelo(Base):
    """Fotografia imutável de cada revisão aprovada; a geração sempre usa uma delas."""
    __tablename__ = "doc_modelo_revisoes"
    __table_args__ = (UniqueConstraint("modelo_id", "revisao"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    modelo_id: Mapped[int] = mapped_column(ForeignKey("doc_modelos.id"), index=True)
    revisao: Mapped[int]
    nome: Mapped[str] = mapped_column(String(120))
    corpo: Mapped[str] = mapped_column(Text)
    variaveis: Mapped[list] = mapped_column(JSON, default=list)
    tipo_saida: Mapped[str] = mapped_column(String(4))
    usar_logo: Mapped[bool]
    sha256: Mapped[str] = mapped_column(String(64))
    aprovado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    aprovado_em: Mapped[datetime]


class Geracao(Base):
    __tablename__ = "doc_geracoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    modelo_id: Mapped[int] = mapped_column(ForeignKey("doc_modelos.id"), index=True)
    revisao: Mapped[int]
    entidade_origem: Mapped[str] = mapped_column(String(12))
    origem_id: Mapped[int | None]
    lote: Mapped[str | None] = mapped_column(String(32), index=True)
    dados_entrada: Mapped[dict] = mapped_column(JSON, default=dict)
    documento_id: Mapped[int | None] = mapped_column(ForeignKey("doc_documentos.id"))
    arquivo_nome: Mapped[str | None] = mapped_column(String(180))
    sha256: Mapped[str | None] = mapped_column(String(64))
    resultado: Mapped[str] = mapped_column(String(8))  # GERADO | ERRO
    mensagem: Mapped[str] = mapped_column(Text, default="")
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    data: Mapped[datetime] = mapped_column(index=True)


# ---- assinaturas eletrônicas (ERP-0401) ---------------------------------------------------------

class Envelope(Timestamped, Base):
    __tablename__ = "doc_envelopes"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))
    documento_id: Mapped[int] = mapped_column(ForeignKey("doc_documentos.id"), index=True)
    versao: Mapped[int]
    nome_arquivo: Mapped[str] = mapped_column(String(180))
    sha256: Mapped[str] = mapped_column(String(64))
    titulo: Mapped[str] = mapped_column(String(180))
    mensagem: Mapped[str] = mapped_column(Text, default="")
    fluxo: Mapped[str] = mapped_column(String(10), default="SEQUENCIAL")  # SEQUENCIAL | PARALELO
    metodo_verificacao: Mapped[str] = mapped_column(String(16), default="LOGIN")  # LOGIN | LINK_CPF | CERTIFICADO_ICP
    prazo: Mapped[date]
    estado: Mapped[str] = mapped_column(String(14), default="RASCUNHO", index=True)
    # RASCUNHO | EM_ASSINATURA | CONCLUIDO | RECUSADO | CANCELADO
    codigo_verificacao: Mapped[str | None] = mapped_column(String(24), unique=True)
    criado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    enviado_em: Mapped[datetime | None]
    concluido_em: Mapped[datetime | None]
    motivo_encerramento: Mapped[str] = mapped_column(Text, default="")
    manifesto: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    manifesto_sha256: Mapped[str | None] = mapped_column(String(64))


class Signatario(Base):
    __tablename__ = "doc_signatarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    envelope_id: Mapped[int] = mapped_column(ForeignKey("doc_envelopes.id"), index=True)
    ordem: Mapped[int]
    nome: Mapped[str] = mapped_column(String(150))
    email: Mapped[str] = mapped_column(String(160))
    cpf: Mapped[str | None] = mapped_column(String(11))
    papel: Mapped[str] = mapped_column(String(20), default="PARTE")
    canal: Mapped[str] = mapped_column(String(8), default="INTERNO")  # INTERNO | LINK
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    estado: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | ASSINADO | RECUSADO
    data: Mapped[datetime | None]
    ip: Mapped[str | None] = mapped_column(String(45))
    user_agent: Mapped[str | None] = mapped_column(String(255))
    hash_documento: Mapped[str | None] = mapped_column(String(64))
    metodo: Mapped[str | None] = mapped_column(String(16))
    certificado: Mapped[dict | None] = mapped_column(JSON)
    assinatura_cms: Mapped[str | None] = mapped_column(Text)  # PKCS#7 destacado (base64) quando ICP-Brasil
    motivo_recusa: Mapped[str | None] = mapped_column(Text)


# claude-2 — V10 pacote E: vínculo documento x entidade/etapa/equipamento (QR), ciência e regras de classificação
class VinculoDocumento(Base):
    __tablename__ = "doc_vinculos"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("doc_documentos.id"), index=True)
    entidade: Mapped[str] = mapped_column(String(40), index=True)  # OS | APONTAMENTO | EQUIPAMENTO | AMBIENTE | RECEBIMENTO
    entidade_id: Mapped[int] = mapped_column(index=True)
    etapa: Mapped[str | None] = mapped_column(String(60))
    codigo: Mapped[str] = mapped_column(String(20), unique=True)  # lido pelo QR: /p/{codigo}
    ativo: Mapped[bool] = mapped_column(default=True)
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime]


class CienciaVersao(Base):
    __tablename__ = "doc_ciencias"
    __table_args__ = (UniqueConstraint("documento_id", "versao", "usuario_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("doc_documentos.id"), index=True)
    versao: Mapped[int]
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    origem: Mapped[str] = mapped_column(String(10), default="MANUAL")  # MANUAL | QR
    em: Mapped[datetime]


class RegraClassificacao(Base):
    __tablename__ = "doc_regras_classificacao"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    padrao_nome: Mapped[str | None] = mapped_column(String(120))  # trecho do nome do arquivo (sem diferenciar caixa)
    mime: Mapped[str | None] = mapped_column(String(100))
    area: Mapped[str | None] = mapped_column(String(80))
    tipo_sugerido: Mapped[str] = mapped_column(String(60))
    ativa: Mapped[bool] = mapped_column(default=True)
