"""Segurança e identidades (Atlas ERP-0358 a ERP-0368): segregação de funções, acessos temporários,
solicitações e revisões de acesso, histórico de concessões, MFA, dispositivos, SSO/OIDC, SCIM, credenciais
técnicas, log imutável, incidentes de segurança e desligamento.
"""
from datetime import date, datetime

from sqlalchemy import DDL, DateTime, ForeignKey, LargeBinary, String, Text, UniqueConstraint, event
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamped

__all__ = [
    "RegraSod", "ConflitoSod", "ExcecaoSod", "AcessoTemporario", "HistoricoConcessao", "SolicitacaoAcesso",
    "EtapaSolicitacao", "CampanhaRevisao", "ItemRevisao", "PoliticaAcesso", "ExcecaoPolitica", "MfaUsuario",
    "Dispositivo", "SessaoDetalhe", "ProvedorIdentidade", "MapeamentoClaim", "EstadoSso", "IdentidadeExterna",
    "CredencialTecnica", "RotacaoCredencial", "LogImutavel", "IncidenteSeguranca", "AcaoIncidente",
    "Desligamento", "DesligamentoSistema", "ArquivoAuditoria",
]


# ---- segregação de funções (ERP-0358) ----------------------------------------------------------

class RegraSod(Timestamped, Base):
    """Regra da matriz de segregação: pares de permissões (RECURSO:acao) que um usuário não pode acumular."""
    __tablename__ = "seg_sod_regras"
    __table_args__ = (UniqueConstraint("coligada_id", "codigo", name="uq_seg_sod_regra"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    par_operacoes: Mapped[str] = mapped_column(String(200))  # descrição do par incompatível
    risco: Mapped[str] = mapped_column(Text)
    gravidade: Mapped[str] = mapped_column(String(8), default="ALTA")  # BAIXA | MEDIA | ALTA | CRITICA
    controle_compensatorio: Mapped[str | None] = mapped_column(Text)
    excecao_permitida: Mapped[bool] = mapped_column(default=True)
    aprovacao_compliance: Mapped[bool] = mapped_column(default=True)  # exceção exige aprovador diferente
    ambiente: Mapped[str] = mapped_column(String(12), default="PRODUCAO")
    escopo_governanca: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)  # RASCUNHO | ATIVA | INATIVA
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    conflitos: Mapped[list["ConflitoSod"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                          order_by="ConflitoSod.id")


class ConflitoSod(Base):
    __tablename__ = "seg_sod_conflitos"

    id: Mapped[int] = mapped_column(primary_key=True)
    regra_id: Mapped[int] = mapped_column(ForeignKey("seg_sod_regras.id", ondelete="CASCADE"), index=True)
    papel_a: Mapped[str] = mapped_column(String(60))  # RECURSO:acao
    papel_b: Mapped[str] = mapped_column(String(60))
    motivo: Mapped[str] = mapped_column(String(255))
    mitigacao: Mapped[str | None] = mapped_column(String(255))


class ExcecaoSod(Timestamped, Base):
    """Exceção aprovada para um usuário acumular as funções de uma regra, com vigência obrigatória."""
    __tablename__ = "seg_sod_excecoes"

    regra_id: Mapped[int] = mapped_column(ForeignKey("seg_sod_regras.id"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    motivo: Mapped[str] = mapped_column(Text)
    vigencia_inicio: Mapped[date]
    vigencia_fim: Mapped[date]
    status: Mapped[str] = mapped_column(String(10), default="SOLICITADA", index=True)
    # SOLICITADA | APROVADA | REPROVADA | REVOGADA | EXPIRADA
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime)
    parecer: Mapped[str | None] = mapped_column(String(500))


# ---- concessões: temporárias, histórico, solicitação e revisão (ERP-0362/0363) ---------------------

class AcessoTemporario(Timestamped, Base):
    """Perfil concedido por prazo determinado; soma às permissões até `fim` e expira pela rotina."""
    __tablename__ = "seg_acessos_temporarios"

    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    sistema: Mapped[str] = mapped_column(String(12))
    perfil_id: Mapped[int] = mapped_column(ForeignKey("perfis.id"))
    inicio: Mapped[datetime] = mapped_column(DateTime)
    fim: Mapped[datetime] = mapped_column(DateTime, index=True)
    motivo: Mapped[str] = mapped_column(Text)
    origem: Mapped[str] = mapped_column(String(20), default="MANUAL")  # MANUAL | SOLICITACAO
    solicitacao_id: Mapped[int | None] = mapped_column(ForeignKey("seg_solicitacoes_acesso.id"))
    concedido_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    status: Mapped[str] = mapped_column(String(10), default="ATIVO", index=True)  # ATIVO | EXPIRADO | REVOGADO
    revogado_em: Mapped[datetime | None] = mapped_column(DateTime)
    motivo_revogacao: Mapped[str | None] = mapped_column(String(255))


class HistoricoConcessao(Base):
    """Trilha de concessões e revogações de acesso, de qualquer origem."""
    __tablename__ = "seg_historico_concessoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    data_hora: Mapped[datetime] = mapped_column(DateTime, index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    coligada_id: Mapped[int | None] = mapped_column(ForeignKey("coligadas.id"))
    sistema: Mapped[str | None] = mapped_column(String(12))
    perfil_id: Mapped[int | None] = mapped_column(ForeignKey("perfis.id"))
    supervisor: Mapped[bool] = mapped_column(default=False)
    operacao: Mapped[str] = mapped_column(String(12))  # CONCEDIDO | REVOGADO | ALTERADO | EXPIRADO
    origem: Mapped[str] = mapped_column(String(14))
    # MANUAL | SOLICITACAO | TEMPORARIO | SCIM | REVISAO | DESLIGAMENTO | SSO
    referencia: Mapped[str | None] = mapped_column(String(60))
    temporario_ate: Mapped[datetime | None] = mapped_column(DateTime)
    autor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo: Mapped[str | None] = mapped_column(String(500))


class SolicitacaoAcesso(Timestamped, Base):
    __tablename__ = "seg_solicitacoes_acesso"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    numero: Mapped[int] = mapped_column(index=True)
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    beneficiario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    sistema: Mapped[str] = mapped_column(String(12))
    perfil_id: Mapped[int] = mapped_column(ForeignKey("perfis.id"))
    justificativa: Mapped[str] = mapped_column(Text)
    prazo_acesso: Mapped[date | None]  # vazio = acesso permanente
    gestor_aprovador_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    seguranca_aprovador_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    ambiente: Mapped[str] = mapped_column(String(12), default="PRODUCAO")
    status: Mapped[str] = mapped_column(String(16), default="RASCUNHO", index=True)
    # RASCUNHO | APROVACAO_GESTOR | APROVACAO_SEG | CONCEDIDA | REPROVADA | CANCELADA
    conflito_sod: Mapped[str | None] = mapped_column(String(500))
    concedida_em: Mapped[datetime | None] = mapped_column(DateTime)

    etapas: Mapped[list["EtapaSolicitacao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                            order_by="EtapaSolicitacao.id")


class EtapaSolicitacao(Base):
    __tablename__ = "seg_solicitacao_etapas"

    id: Mapped[int] = mapped_column(primary_key=True)
    solicitacao_id: Mapped[int] = mapped_column(ForeignKey("seg_solicitacoes_acesso.id", ondelete="CASCADE"),
                                                index=True)
    etapa: Mapped[str] = mapped_column(String(10))  # GESTOR | SEGURANCA
    aprovador_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    decisao: Mapped[str] = mapped_column(String(10))  # APROVADO | REPROVADO
    data: Mapped[datetime] = mapped_column(DateTime)
    justificativa: Mapped[str | None] = mapped_column(String(500))


class CampanhaRevisao(Timestamped, Base):
    """Recertificação periódica: fotografa os acessos e cada um recebe MANTER ou REVOGAR."""
    __tablename__ = "seg_campanhas_revisao"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    numero: Mapped[int]
    campanha: Mapped[str] = mapped_column(String(120))
    escopo: Mapped[str] = mapped_column(String(12), default="TODOS")  # sistema ou TODOS
    gestor_revisor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    prazo: Mapped[date]
    ambiente: Mapped[str] = mapped_column(String(12), default="PRODUCAO")
    escopo_governanca: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12), default="RASCUNHO", index=True)
    # RASCUNHO | EM_ANDAMENTO | CONCLUIDA | CANCELADA
    iniciada_em: Mapped[datetime | None] = mapped_column(DateTime)
    data_conclusao: Mapped[datetime | None] = mapped_column(DateTime)

    itens: Mapped[list["ItemRevisao"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                      order_by="ItemRevisao.id")


class ItemRevisao(Base):
    __tablename__ = "seg_revisao_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    campanha_id: Mapped[int] = mapped_column(ForeignKey("seg_campanhas_revisao.id", ondelete="CASCADE"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    sistema: Mapped[str] = mapped_column(String(12))
    perfil_id: Mapped[int | None] = mapped_column(ForeignKey("perfis.id"))
    supervisor: Mapped[bool] = mapped_column(default=False)
    ultimo_acesso: Mapped[datetime | None] = mapped_column(DateTime)
    alerta: Mapped[str | None] = mapped_column(String(200))  # conflito SoD, sem uso há 90 dias
    decisao: Mapped[str] = mapped_column(String(8), default="PENDENTE")  # PENDENTE | MANTER | REVOGAR
    motivo: Mapped[str | None] = mapped_column(String(500))
    decidido_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime)
    aplicado: Mapped[bool] = mapped_column(default=False)


# ---- política de acesso, MFA e dispositivos (ERP-0360/0364) ----------------------------------------

class PoliticaAcesso(Base):
    """Complemento da política de senha: método de login, MFA e dispositivos confiáveis (linha única id=1)."""
    __tablename__ = "seg_politica_acesso"

    id: Mapped[int] = mapped_column(primary_key=True)
    metodo: Mapped[str] = mapped_column(String(12), default="SENHA")  # SENHA | SSO | SENHA_E_SSO
    mfa_obrigatorio: Mapped[bool] = mapped_column(default=False)
    mfa_admin_obrigatorio: Mapped[bool] = mapped_column(default=False)
    mfa_tipos: Mapped[str] = mapped_column(String(40), default="TOTP")
    recuperacao_conta: Mapped[str] = mapped_column(String(20), default="CODIGOS")  # CODIGOS | ADMINISTRADOR
    dispositivo_confiavel_dias: Mapped[int] = mapped_column(default=0)  # dispositivo confiável dispensa o código
    escopo_governanca: Mapped[str | None] = mapped_column(Text)
    alterado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    alterado_em: Mapped[datetime | None] = mapped_column(DateTime)


class ExcecaoPolitica(Timestamped, Base):
    """Usuário dispensado temporariamente do MFA obrigatório."""
    __tablename__ = "seg_politica_excecoes"

    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    motivo: Mapped[str] = mapped_column(String(500))
    vigencia: Mapped[date]
    autor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class MfaUsuario(Base):
    """Segundo fator TOTP (RFC 6238) do usuário: segredo cifrado, códigos de recuperação e anti-repetição."""
    __tablename__ = "seg_mfa"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), unique=True)
    tipo: Mapped[str] = mapped_column(String(8), default="TOTP")
    segredo: Mapped[bytes] = mapped_column(LargeBinary)
    ativo: Mapped[bool] = mapped_column(default=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime)
    confirmado_em: Mapped[datetime | None] = mapped_column(DateTime)
    ultimo_passo: Mapped[int] = mapped_column(default=0)  # janela TOTP já usada (não aceita repetição)
    codigos_recuperacao: Mapped[str] = mapped_column(Text, default="")  # sha256 separados por vírgula


class Dispositivo(Base):
    __tablename__ = "seg_dispositivos"
    __table_args__ = (UniqueConstraint("usuario_id", "impressao", name="uq_seg_dispositivo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    impressao: Mapped[str] = mapped_column(String(64))  # sha256 do agente de usuário
    descricao: Mapped[str] = mapped_column(String(200))
    primeiro_acesso: Mapped[datetime] = mapped_column(DateTime)
    ultimo_acesso: Mapped[datetime] = mapped_column(DateTime)
    ultimo_ip: Mapped[str | None] = mapped_column(String(45))  # truncado (LGPD)
    confiavel_ate: Mapped[datetime | None] = mapped_column(DateTime)
    bloqueado: Mapped[bool] = mapped_column(default=False)


class SessaoDetalhe(Base):
    """Dados da sessão além do token: dispositivo, local aproximado e revogação com motivo."""
    __tablename__ = "seg_sessao_detalhes"

    id: Mapped[int] = mapped_column(primary_key=True)
    sessao_id: Mapped[int] = mapped_column(ForeignKey("sessoes.id", ondelete="CASCADE"), unique=True)
    dispositivo_id: Mapped[int | None] = mapped_column(ForeignKey("seg_dispositivos.id"))
    token_id_hash: Mapped[str] = mapped_column(String(16))
    local_aproximado: Mapped[str | None] = mapped_column(String(45))
    metodo: Mapped[str] = mapped_column(String(10), default="SENHA")  # SENHA | SENHA_MFA | SSO
    revogada_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    revogada_em: Mapped[datetime | None] = mapped_column(DateTime)
    motivo_revogacao: Mapped[str | None] = mapped_column(String(255))


# ---- SSO / OIDC e provisionamento (ERP-0359) ----------------------------------------------------

class ProvedorIdentidade(Timestamped, Base):
    __tablename__ = "seg_provedores_identidade"

    codigo: Mapped[str] = mapped_column(String(20), unique=True)
    nome: Mapped[str] = mapped_column(String(80))
    protocolo: Mapped[str] = mapped_column(String(6), default="OIDC")  # OIDC | SAML
    emissor: Mapped[str] = mapped_column(String(300))
    client_id: Mapped[str] = mapped_column(String(200))
    client_secret: Mapped[bytes | None] = mapped_column(LargeBinary)  # Fernet
    authorization_endpoint: Mapped[str] = mapped_column(String(300))
    token_endpoint: Mapped[str] = mapped_column(String(300))
    userinfo_endpoint: Mapped[str | None] = mapped_column(String(300))
    jwks_uri: Mapped[str | None] = mapped_column(String(300))
    algoritmo: Mapped[str] = mapped_column(String(8), default="RS256")  # RS256 (JWKS) | HS256 (client_secret)
    escopos: Mapped[str] = mapped_column(String(200), default="openid email profile")
    redirect_uri: Mapped[str] = mapped_column(String(300))
    dominios_permitidos: Mapped[str | None] = mapped_column(String(300))  # separados por vírgula
    tempo_sessao: Mapped[int] = mapped_column(default=480)
    mfa_politica: Mapped[str] = mapped_column(String(10), default="IDP")  # IDP | ERP
    provisionamento: Mapped[str] = mapped_column(String(8), default="NENHUM")  # NENHUM | JIT | SCIM
    ambiente: Mapped[str] = mapped_column(String(12), default="PRODUCAO")
    escopo_governanca: Mapped[str | None] = mapped_column(Text)
    estado_conector: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)
    # RASCUNHO | ATIVO | INATIVO

    mapeamentos: Mapped[list["MapeamentoClaim"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                order_by="MapeamentoClaim.id")


class MapeamentoClaim(Base):
    __tablename__ = "seg_sso_mapeamentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    provedor_id: Mapped[int] = mapped_column(ForeignKey("seg_provedores_identidade.id", ondelete="CASCADE"),
                                             index=True)
    claim: Mapped[str] = mapped_column(String(60))
    campo_usuario: Mapped[str] = mapped_column(String(20))  # email | nome | id_externo
    transformacao: Mapped[str] = mapped_column(String(14), default="NENHUMA")  # NENHUMA | MINUSCULAS | MAIUSCULAS


class EstadoSso(Base):
    """Estado do fluxo authorization code + PKCE: guarda o verificador e o nonce até o retorno do IdP."""
    __tablename__ = "seg_sso_estados"

    id: Mapped[int] = mapped_column(primary_key=True)
    state: Mapped[str] = mapped_column(String(64), unique=True)
    provedor_id: Mapped[int] = mapped_column(ForeignKey("seg_provedores_identidade.id", ondelete="CASCADE"))
    code_verifier: Mapped[str] = mapped_column(String(128))
    nonce: Mapped[str] = mapped_column(String(64))
    criado_em: Mapped[datetime] = mapped_column(DateTime)
    usado_em: Mapped[datetime | None] = mapped_column(DateTime)


class IdentidadeExterna(Base):
    """Vínculo do usuário com a identidade num IdP (sub do OIDC) ou num cliente SCIM (externalId)."""
    __tablename__ = "seg_identidades_externas"
    __table_args__ = (UniqueConstraint("origem", "id_externo", name="uq_seg_identidade_externa"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    origem: Mapped[str] = mapped_column(String(30))  # OIDC:<codigo> | SCIM:<credencial>
    id_externo: Mapped[str] = mapped_column(String(200))
    criado_em: Mapped[datetime] = mapped_column(DateTime)
    ultimo_uso: Mapped[datetime | None] = mapped_column(DateTime)


# ---- credenciais técnicas (ERP-0361) -------------------------------------------------------------

class CredencialTecnica(Timestamped, Base):
    """Credencial de integração técnica gerida pela segurança: token SCIM (hash local) ou segredo em cofre."""
    __tablename__ = "seg_credenciais_tecnicas"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(10))  # SCIM | OIDC | EXTERNA
    aplicativo: Mapped[str] = mapped_column(String(80))
    id_credencial: Mapped[str] = mapped_column(String(40), unique=True)  # prefixo público
    segredo_hash: Mapped[str | None] = mapped_column(String(64))
    cofre_segredo: Mapped[str | None] = mapped_column(String(200))  # referência vault:// ou env:
    provedor_id: Mapped[int | None] = mapped_column(ForeignKey("seg_provedores_identidade.id"))
    escopos: Mapped[str] = mapped_column(String(200), default="")
    vigencia_inicio: Mapped[date]
    vigencia_fim: Mapped[date | None]
    periodicidade_dias: Mapped[int] = mapped_column(default=90)
    proxima_rotacao: Mapped[date]
    ultimo_uso: Mapped[datetime | None] = mapped_column(DateTime)
    responsavel_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    perfil_padrao_id: Mapped[int | None] = mapped_column(ForeignKey("perfis.id"))  # SCIM: perfil dos novos
    ambiente: Mapped[str] = mapped_column(String(12), default="PRODUCAO")
    status: Mapped[str] = mapped_column(String(10), default="ATIVA", index=True)  # ATIVA | REVOGADA | EXPIRADA

    rotacoes: Mapped[list["RotacaoCredencial"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                               order_by="RotacaoCredencial.id")


class RotacaoCredencial(Base):
    __tablename__ = "seg_credencial_rotacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    credencial_id: Mapped[int] = mapped_column(ForeignKey("seg_credenciais_tecnicas.id", ondelete="CASCADE"),
                                               index=True)
    data: Mapped[datetime] = mapped_column(DateTime)
    operador_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    resultado: Mapped[str] = mapped_column(String(200))
    revogada: Mapped[bool] = mapped_column(default=True)  # segredo anterior revogado


# ---- log imutável (ERP-0366) ---------------------------------------------------------------------

class LogImutavel(Base):
    """Livro encadeado por SHA-256: cada evento guarda o hash do anterior. UPDATE/DELETE são barrados no banco."""
    __tablename__ = "seg_log_imutavel"

    id: Mapped[int] = mapped_column(primary_key=True)
    sequencia: Mapped[int] = mapped_column(unique=True)
    entidade: Mapped[str] = mapped_column(String(60), index=True)
    registro_id: Mapped[str | None] = mapped_column(String(40), index=True)
    tipo_evento: Mapped[str] = mapped_column(String(20))
    usuario_id: Mapped[int | None]
    timestamp_utc: Mapped[datetime] = mapped_column(DateTime, index=True)
    justificativa: Mapped[str | None] = mapped_column(Text)
    valor_antes: Mapped[str | None] = mapped_column(Text)  # JSON
    valor_depois: Mapped[str | None] = mapped_column(Text)  # JSON
    campos_alterados: Mapped[str | None] = mapped_column(Text)  # JSON [{campo, anterior, novo, sensivel}]
    documento_id: Mapped[str | None] = mapped_column(String(60))
    origem_ids: Mapped[str | None] = mapped_column(Text)  # ids de auditoria_alteracoes selados
    origem_ate: Mapped[int | None] = mapped_column(index=True)  # maior id de auditoria_alteracoes selado
    origem_hash: Mapped[str | None] = mapped_column(String(64))  # hash do conteúdo de origem
    hash_anterior: Mapped[str] = mapped_column(String(64))
    hash_evento: Mapped[str] = mapped_column(String(64))


_SEM_ALTERACAO = {
    "sqlite": [
        "CREATE TRIGGER IF NOT EXISTS trg_seg_log_imutavel_upd BEFORE UPDATE ON seg_log_imutavel "
        "BEGIN SELECT RAISE(ABORT, 'log imutavel: alteracao proibida'); END",
        "CREATE TRIGGER IF NOT EXISTS trg_seg_log_imutavel_del BEFORE DELETE ON seg_log_imutavel "
        "BEGIN SELECT RAISE(ABORT, 'log imutavel: exclusao proibida'); END",
    ],
    "postgresql": [
        "CREATE OR REPLACE FUNCTION seg_log_imutavel_bloqueio() RETURNS trigger AS $$ BEGIN "
        "RAISE EXCEPTION 'log imutavel: alteracao proibida'; END; $$ LANGUAGE plpgsql",
        "DROP TRIGGER IF EXISTS trg_seg_log_imutavel ON seg_log_imutavel",
        "CREATE TRIGGER trg_seg_log_imutavel BEFORE UPDATE OR DELETE ON seg_log_imutavel "
        "FOR EACH ROW EXECUTE FUNCTION seg_log_imutavel_bloqueio()",
    ],
}
for _dialeto, _comandos in _SEM_ALTERACAO.items():
    for _sql in _comandos:
        event.listen(LogImutavel.__table__, "after_create", DDL(_sql).execute_if(dialect=_dialeto))


class ArquivoAuditoria(Base):
    """claude-1 — produção: lote de linhas antigas de auditoria movido para arquivo comprimido (retenção).
    A faixa de ids e o SHA-256 permitem verificar a cadeia do log imutável contra a origem arquivada."""
    __tablename__ = "seg_auditoria_arquivos"

    id: Mapped[int] = mapped_column(primary_key=True)
    tabela: Mapped[str] = mapped_column(String(30), index=True)  # auditoria | auditoria_alteracoes
    arquivo: Mapped[str] = mapped_column(String(400))
    sha256: Mapped[str] = mapped_column(String(64))
    tamanho: Mapped[int]
    linhas: Mapped[int]
    id_inicial: Mapped[int] = mapped_column(index=True)
    id_final: Mapped[int] = mapped_column(index=True)
    data_inicial: Mapped[datetime] = mapped_column(DateTime)
    data_final: Mapped[datetime] = mapped_column(DateTime)
    corte: Mapped[datetime] = mapped_column(DateTime)  # linhas anteriores a esta data/hora saíram da tabela
    gerado_em: Mapped[datetime] = mapped_column(DateTime, index=True)


# ---- incidentes de segurança (ERP-0367) ------------------------------------------------------------

class IncidenteSeguranca(Timestamped, Base):
    __tablename__ = "seg_incidentes"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    id_incidente: Mapped[str] = mapped_column(String(20), unique=True)  # SEC-AAAA-NNNN
    titulo: Mapped[str] = mapped_column(String(150))
    origem_deteccao: Mapped[str] = mapped_column(String(14))  # MONITORAMENTO | USUARIO | AUDITORIA | TERCEIRO | AUTOMATICO
    severidade: Mapped[str] = mapped_column(String(8))  # BAIXA | MEDIA | ALTA | CRITICA
    data_descoberta: Mapped[datetime] = mapped_column(DateTime)
    ativos_afetados: Mapped[str] = mapped_column(Text)
    responsavel_investigacao_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    medidas_contencao: Mapped[str | None] = mapped_column(Text)
    envolve_dados_pessoais: Mapped[bool] = mapped_column(default=False)
    causa_raiz: Mapped[str | None] = mapped_column(Text)
    licoes_aprendidas: Mapped[str | None] = mapped_column(Text)
    chave_deteccao: Mapped[str | None] = mapped_column(String(80), index=True)  # evita duplicar o automático
    ambiente: Mapped[str] = mapped_column(String(12), default="PRODUCAO")
    status: Mapped[str] = mapped_column(String(16), default="ABERTO", index=True)
    # ABERTO | EM_INVESTIGACAO | CONTIDO | ERRADICADO | ENCERRADO | CANCELADO
    contido_em: Mapped[datetime | None] = mapped_column(DateTime)
    encerrado_em: Mapped[datetime | None] = mapped_column(DateTime)

    acoes: Mapped[list["AcaoIncidente"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                        order_by="AcaoIncidente.id")


class AcaoIncidente(Base):
    __tablename__ = "seg_incidente_acoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    incidente_id: Mapped[int] = mapped_column(ForeignKey("seg_incidentes.id", ondelete="CASCADE"), index=True)
    descricao: Mapped[str] = mapped_column(String(300))
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    prazo: Mapped[date | None]
    evidencia: Mapped[str | None] = mapped_column(String(500))
    concluida: Mapped[bool] = mapped_column(default=False)


# ---- recertificação e desligamento (ERP-0368) -------------------------------------------------------

class Desligamento(Timestamped, Base):
    __tablename__ = "seg_desligamentos"

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    data_efetiva: Mapped[date]
    motivo_alteracao: Mapped[str] = mapped_column(Text)
    revogar_sessoes: Mapped[bool] = mapped_column(default=True)
    revogar_tokens: Mapped[bool] = mapped_column(default=True)
    transferir_tarefas_para_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    conferente_rh_gestor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    ambiente: Mapped[str] = mapped_column(String(12), default="PRODUCAO")
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO", index=True)
    # RASCUNHO | CONFERIDO | EXECUTADO | CANCELADO
    conferido_em: Mapped[datetime | None] = mapped_column(DateTime)
    executado_em: Mapped[datetime | None] = mapped_column(DateTime)

    sistemas: Mapped[list["DesligamentoSistema"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                                 order_by="DesligamentoSistema.id")


class DesligamentoSistema(Base):
    __tablename__ = "seg_desligamento_sistemas"

    id: Mapped[int] = mapped_column(primary_key=True)
    desligamento_id: Mapped[int] = mapped_column(ForeignKey("seg_desligamentos.id", ondelete="CASCADE"), index=True)
    aplicacao: Mapped[str] = mapped_column(String(80))
    acesso_antigo: Mapped[str] = mapped_column(String(200))
    acao: Mapped[str] = mapped_column(String(20))  # REVOGAR | INATIVAR | TRANSFERIR | MANTER
    resultado: Mapped[str | None] = mapped_column(String(300))
