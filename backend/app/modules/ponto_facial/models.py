"""Ponto facial (claude-2) — tabelas do piloto. Biometria é dado sensível (LGPD art. 11): o modelo do rosto e as fotos
das tentativas ficam cifrados com a ENCRYPTION_KEY; nada de imagem do cadastro é guardado, só os vetores do rosto."""
from datetime import datetime

from sqlalchemy import Float, ForeignKey, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped


class BiometriaFacial(Timestamped, Base):
    """Rosto cadastrado do funcionário (um ativo por funcionário). Recadastro só com liberação do RH."""
    __tablename__ = "rh_biometrias_faciais"

    funcionario_id: Mapped[int] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    estado: Mapped[str] = mapped_column(String(10), default="ATIVA")  # ATIVA | REVOGADA
    modelo: Mapped[bytes] = mapped_column(LargeBinary)  # vetores do rosto cifrados (JSON)
    amostras: Mapped[int] = mapped_column(default=0)
    versao_modelo: Mapped[str] = mapped_column(String(40))
    termo_versao: Mapped[str] = mapped_column(String(20))
    consentimento_em: Mapped[datetime]
    revogada_em: Mapped[datetime | None]
    revogada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo_revogacao: Mapped[str | None] = mapped_column(String(300))
    recadastro_liberado: Mapped[bool] = mapped_column(default=False)
    cadastrado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))  # RH, quando cadastrou presencialmente


class Totem(Timestamped, Base):
    """Tablet da empresa autorizado pelo RH a registrar ponto pelo rosto (sem login de pessoa). O código do tablet é
    mostrado uma vez; aqui fica só o hash."""
    __tablename__ = "rh_ponto_totens"

    nome: Mapped[str] = mapped_column(String(60))
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    ativo: Mapped[bool] = mapped_column(default=True)
    criado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    ultimo_uso_em: Mapped[datetime | None]
    excluido_em: Mapped[datetime | None]  # claude-2 — excluído pelo RH: some da lista, o histórico das batidas fica


class DesafioFacial(Timestamped, Base):
    """Desafio de prova de vida emitido pelo servidor: sequência aleatória de movimentos, uso único, vale 2 minutos."""
    __tablename__ = "rh_ponto_facial_desafios"

    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), index=True)  # perfil do colaborador
    totem_id: Mapped[int | None] = mapped_column(ForeignKey("rh_ponto_totens.id"), index=True)  # ou o tablet da empresa
    nonce: Mapped[str] = mapped_column(String(64), unique=True)
    finalidade: Mapped[str] = mapped_column(String(10))  # CADASTRO | MARCACAO
    acoes: Mapped[str] = mapped_column(String(60))  # ex.: ESQUERDA,DIREITA
    expira_em: Mapped[datetime]
    usado_em: Mapped[datetime | None]


class TentativaFacial(Timestamped, Base):
    """Cada tentativa de cadastro ou de marcação, aprovada ou não (trilha para o RH conferir quem tentou)."""
    __tablename__ = "rh_ponto_facial_tentativas"

    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), index=True)  # vazio: rosto não reconhecido
    totem_id: Mapped[int | None] = mapped_column(ForeignKey("rh_ponto_totens.id"), index=True)
    funcionario_id: Mapped[int | None] = mapped_column(ForeignKey("funcionarios.id"), index=True)
    desafio_id: Mapped[int | None] = mapped_column(ForeignKey("rh_ponto_facial_desafios.id"))
    finalidade: Mapped[str] = mapped_column(String(10))
    resultado: Mapped[str] = mapped_column(String(30))
    # APROVADA | ROSTO_DIFERENTE | SEM_PROVA_DE_VIDA | DESAFIO_INVALIDO | REPETIDA | SEM_CADASTRO | BLOQUEADA
    # | CADASTRADA | CAPTURA_INCONSISTENTE
    distancia: Mapped[float | None] = mapped_column(Float)
    limiar: Mapped[float | None] = mapped_column(Float)
    assinatura: Mapped[str | None] = mapped_column(String(64), index=True)  # hash do vetor enviado (contra reenvio)
    tentativa_ponto_id: Mapped[int | None] = mapped_column(ForeignKey("rh_ponto_tentativas.id"))
    foto: Mapped[bytes | None] = mapped_column(LargeBinary)  # JPEG pequeno, cifrado
    mensagem: Mapped[str | None] = mapped_column(Text)
    ip: Mapped[str | None] = mapped_column(String(64))
    aparelho: Mapped[str | None] = mapped_column(String(200))
    tipo_batida: Mapped[str | None] = mapped_column(String(14))  # ENTRADA | SAIDA_ALMOCO | VOLTA_ALMOCO | SAIDA | EXTRA
    vivacidade: Mapped[float | None] = mapped_column(Float)  # prova de vida passiva (MiniFASNet): 0 = foto/tela, 1 = real
    intervalo_real: Mapped[int | None]       # minutos de almoço de fato (na volta do almoço)
    intervalo_previsto: Mapped[int | None]   # minutos da regra vigente


class RegraIntervalo(Timestamped, Base):
    """Tempo de almoço por área (departamento) e/ou cargo. O gestor da área propõe, o RH aprova; vale a mais específica
    aprovada: área+cargo > cargo > área > geral; sem regra, vale o intervalo da escala vigente ou 60 min."""
    __tablename__ = "rh_ponto_regras_intervalo"

    departamento_id: Mapped[int | None] = mapped_column(ForeignKey("departamentos.id"), index=True)
    cargo_id: Mapped[int | None] = mapped_column(ForeignKey("cargos.id"), index=True)
    minutos: Mapped[int]
    estado: Mapped[str] = mapped_column(String(12), default="PENDENTE")  # PENDENTE | APROVADA | REPROVADA | SUBSTITUIDA
    motivo: Mapped[str] = mapped_column(String(500))
    proponente_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    decisor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None]
    parecer: Mapped[str | None] = mapped_column(String(500))


class PedidoTablet(Timestamped, Base):
    """claude-2 — Pedido de autorização feito pelo próprio tablet: ele mostra um número de 6 dígitos, o RH recebe o
    aviso, confere o número e aprova. O código secreto nasce no tablet; aqui fica só o hash (vira o do Totem)."""
    __tablename__ = "rh_ponto_pedidos_tablet"

    numero: Mapped[str] = mapped_column(String(6), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(String(10), default="PENDENTE")   # PENDENTE APROVADO RECUSADO
    ip: Mapped[str | None] = mapped_column(String(64))
    aparelho: Mapped[str | None] = mapped_column(String(200))
    expira_em: Mapped[datetime]
    totem_id: Mapped[int | None] = mapped_column(ForeignKey("rh_ponto_totens.id"))
    decidido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None]
