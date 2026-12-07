from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped


class Perfil(Timestamped, Base):
    """Grupo de permissões de um sistema (módulo). Pode ser atribuído a vários usuários."""
    __tablename__ = "perfis"
    __table_args__ = (UniqueConstraint("sistema", "codigo"),)
    # claude-2 — decisão de 27/11 (PT10): vazio = do grupo (só o administrador altera/distribui); preenchido = da empresa
    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"), index=True)

    sistema: Mapped[str] = mapped_column(String(12))
    codigo: Mapped[str] = mapped_column(String(15))
    nome: Mapped[str] = mapped_column(String(80))
    ativo: Mapped[bool] = mapped_column(default=True)
    privilegiado: Mapped[bool] = mapped_column(default=False)  # claude-2 — V10 D2 (AUT-004): exige aprovação na admissão

    permissoes: Mapped[list["PerfilPermissao"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class PerfilPermissao(Base):
    __tablename__ = "perfil_permissoes"
    __table_args__ = (UniqueConstraint("perfil_id", "recurso"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    perfil_id: Mapped[int] = mapped_column(ForeignKey("perfis.id", ondelete="CASCADE"))
    recurso: Mapped[str] = mapped_column(String(30))
    acoes: Mapped[str] = mapped_column(String(300))  # separadas por vírgula


class UsuarioAcesso(Base):
    """Acesso do usuário a um sistema numa coligada: perfil e/ou condição de supervisor."""
    __tablename__ = "usuario_acessos"
    __table_args__ = (UniqueConstraint("usuario_id", "coligada_id", "sistema"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"))
    sistema: Mapped[str] = mapped_column(String(12))
    perfil_id: Mapped[int | None] = mapped_column(ForeignKey("perfis.id"))
    supervisor: Mapped[bool] = mapped_column(default=False)


class UsuarioFilial(Base):
    """Segurança estendida: se houver registros para a coligada, o usuário só enxerga essas filiais."""
    __tablename__ = "usuario_filiais"
    __table_args__ = (UniqueConstraint("usuario_id", "filial_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"))


class PoliticaSenha(Base):
    __tablename__ = "politica_senha"

    id: Mapped[int] = mapped_column(primary_key=True)
    tamanho_minimo: Mapped[int] = mapped_column(default=8)
    exige_maiuscula: Mapped[bool] = mapped_column(default=True)
    exige_minuscula: Mapped[bool] = mapped_column(default=True)
    exige_numero: Mapped[bool] = mapped_column(default=True)
    exige_especial: Mapped[bool] = mapped_column(default=False)
    validade_dias: Mapped[int] = mapped_column(default=90)  # 0 = não expira
    historico: Mapped[int] = mapped_column(default=5)  # senhas anteriores que não podem ser repetidas
    tentativas: Mapped[int] = mapped_column(default=5)
    bloqueio_minutos: Mapped[int] = mapped_column(default=15)
    sessao_minutos: Mapped[int] = mapped_column(default=480)
    inatividade_minutos: Mapped[int] = mapped_column(default=60)


class SenhaHistorico(Base):
    __tablename__ = "senha_historico"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    senha_hash: Mapped[str] = mapped_column(String(200))
    criada_em: Mapped[datetime] = mapped_column(DateTime)


class Sessao(Base):
    __tablename__ = "sessoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    jti: Mapped[str] = mapped_column(String(40), unique=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    escopo: Mapped[str] = mapped_column(String(12), default="COMPLETO")  # COMPLETO | TROCAR_SENHA
    criada_em: Mapped[datetime] = mapped_column(DateTime)
    expira_em: Mapped[datetime] = mapped_column(DateTime)
    ultimo_uso: Mapped[datetime] = mapped_column(DateTime)
    ip: Mapped[str | None] = mapped_column(String(45))
    revogada: Mapped[bool] = mapped_column(default=False)


class Auditoria(Base):
    """Trilha de acesso: logins e toda requisição que altera dados ou executa consultas."""
    __tablename__ = "auditoria"

    id: Mapped[int] = mapped_column(primary_key=True)
    data_hora: Mapped[datetime] = mapped_column(DateTime, index=True)
    usuario_id: Mapped[int | None] = mapped_column(index=True)
    usuario_email: Mapped[str | None] = mapped_column(String(160))
    ip: Mapped[str | None] = mapped_column(String(45))
    metodo: Mapped[str] = mapped_column(String(8))
    rota: Mapped[str] = mapped_column(String(250))
    status: Mapped[int]
    duracao_ms: Mapped[int] = mapped_column(default=0)
    detalhe: Mapped[str | None] = mapped_column(Text)


class ErroSistema(Base):
    """claude-2 — 07/12/2026: erro inesperado (500) com o rastro técnico, consultável na tela de logs."""
    __tablename__ = "seg_erros"

    id: Mapped[int] = mapped_column(primary_key=True)
    data_hora: Mapped[datetime] = mapped_column(DateTime, index=True)
    codigo: Mapped[str] = mapped_column(String(16), index=True)  # mostrado ao usuário: "Código do erro: E-…"
    assinatura: Mapped[str] = mapped_column(String(64), index=True)  # agrupa o mesmo erro (tipo + rota + local)
    usuario_id: Mapped[int | None] = mapped_column(index=True)
    usuario_email: Mapped[str | None] = mapped_column(String(160))
    ip: Mapped[str | None] = mapped_column(String(45))
    metodo: Mapped[str] = mapped_column(String(8))
    rota: Mapped[str] = mapped_column(String(250))
    tipo: Mapped[str] = mapped_column(String(120))
    mensagem: Mapped[str | None] = mapped_column(Text)
    rastro: Mapped[str | None] = mapped_column(Text)


class BloqueioIP(Base):
    """claude-2 — 07/12/2026: IP bloqueado pela vigilância (enxurrada, varredura) ou manualmente."""
    __tablename__ = "seg_bloqueios_ip"

    id: Mapped[int] = mapped_column(primary_key=True)
    ip: Mapped[str] = mapped_column(String(45), index=True)
    motivo: Mapped[str] = mapped_column(String(12))  # ENXURRADA | VARREDURA | MANUAL
    detalhe: Mapped[str | None] = mapped_column(Text)
    inicio: Mapped[datetime] = mapped_column(DateTime, index=True)
    fim: Mapped[datetime] = mapped_column(DateTime, index=True)
    recusadas: Mapped[int] = mapped_column(default=0)  # requisições recusadas enquanto bloqueado
    criado_por_id: Mapped[int | None] = mapped_column()
    liberado_em: Mapped[datetime | None] = mapped_column(DateTime)
    liberado_por_id: Mapped[int | None] = mapped_column()
    incidente_id: Mapped[str | None] = mapped_column(String(20))


class AuditoriaAlteracao(Base):
    """Log de alterações de dados (valor anterior x novo), por tabela e registro."""
    __tablename__ = "auditoria_alteracoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    data_hora: Mapped[datetime] = mapped_column(DateTime, index=True)
    usuario_id: Mapped[int | None] = mapped_column(index=True)
    tabela: Mapped[str] = mapped_column(String(60), index=True)
    registro_id: Mapped[str | None] = mapped_column(String(40), index=True)
    operacao: Mapped[str] = mapped_column(String(6))  # INSERT | UPDATE | DELETE
    campo: Mapped[str | None] = mapped_column(String(60))
    valor_anterior: Mapped[str | None] = mapped_column(Text)
    valor_novo: Mapped[str | None] = mapped_column(Text)
