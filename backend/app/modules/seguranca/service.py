"""Contexto de trabalho (coligada/filial), permissões e política de senhas."""
import re
from dataclasses import dataclass, field
from datetime import timedelta

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.core.models import Coligada, Filial, Usuario
from app.modules.seguranca.models import (
    Perfil, PoliticaSenha, SenhaHistorico, UsuarioAcesso, UsuarioFilial,
)
from app.modules.seguranca.recursos import RECURSOS, recursos_do_sistema
from app.security import agora, get_current_user, hash_password, verify_password

# ---- Política de senhas ---------------------------------------------------------

def politica(db: Session) -> PoliticaSenha:
    p = db.get(PoliticaSenha, 1)
    if p is None:
        p = PoliticaSenha(id=1)
        db.add(p)
        db.flush()
    return p


def validar_senha(db: Session, usuario: Usuario | None, senha: str, nome: str = "", email: str = "") -> None:
    p = politica(db)
    erros = []
    if len(senha) < p.tamanho_minimo:
        erros.append(f"mínimo de {p.tamanho_minimo} caracteres")
    if p.exige_maiuscula and not re.search(r"[A-Z]", senha):
        erros.append("uma letra maiúscula")
    if p.exige_minuscula and not re.search(r"[a-z]", senha):
        erros.append("uma letra minúscula")
    if p.exige_numero and not re.search(r"\d", senha):
        erros.append("um número")
    if p.exige_especial and not re.search(r"[^A-Za-z0-9]", senha):
        erros.append("um caractere especial")
    if erros:
        raise RegraNegocio("A senha deve ter " + ", ".join(erros))
    login = (email or (usuario.email if usuario else "")).split("@")[0].lower()
    if login and login in senha.lower():
        raise RegraNegocio("A senha não pode conter o login do usuário")
    primeiro_nome = (nome or (usuario.nome if usuario else "")).split(" ")[0].lower()
    if len(primeiro_nome) >= 3 and primeiro_nome in senha.lower():
        raise RegraNegocio("A senha não pode conter o nome do usuário")
    if usuario is not None and usuario.id:
        anteriores = db.scalars(select(SenhaHistorico.senha_hash).where(SenhaHistorico.usuario_id == usuario.id)
                                .order_by(SenhaHistorico.criada_em.desc()).limit(p.historico))
        if any(verify_password(senha, h) for h in anteriores) or verify_password(senha, usuario.senha_hash or ""):
            raise RegraNegocio(f"A senha não pode repetir nenhuma das {p.historico} últimas")


def definir_senha(db: Session, usuario: Usuario, senha: str, trocar_no_proximo_login: bool = False) -> None:
    validar_senha(db, usuario, senha, usuario.nome, usuario.email)
    usuario.senha_hash = hash_password(senha)
    usuario.senha_alterada_em = agora()
    usuario.trocar_senha = trocar_no_proximo_login
    db.flush()
    db.add(SenhaHistorico(usuario_id=usuario.id, senha_hash=usuario.senha_hash, criada_em=agora()))


def senha_expirada(db: Session, usuario: Usuario) -> bool:
    p = politica(db)
    if usuario.trocar_senha:
        return True
    if not p.validade_dias or usuario.senha_alterada_em is None:
        return False
    return agora() - usuario.senha_alterada_em > timedelta(days=p.validade_dias)


# ---- Contexto e permissões -------------------------------------------------------

def coligadas_permitidas(db: Session, usuario: Usuario) -> list[Coligada]:
    stmt = select(Coligada).where(Coligada.ativa).order_by(Coligada.codigo)
    if not usuario.admin:
        from app.modules.seguranca.identidades_models import AcessoTemporario
        momento = agora()
        stmt = stmt.where(Coligada.id.in_(select(UsuarioAcesso.coligada_id).where(
            UsuarioAcesso.usuario_id == usuario.id)) | Coligada.id.in_(  # acesso temporário vigente
            select(AcessoTemporario.coligada_id).where(
                AcessoTemporario.usuario_id == usuario.id, AcessoTemporario.status == "ATIVO",
                AcessoTemporario.inicio <= momento, AcessoTemporario.fim > momento)))
    return list(db.scalars(stmt))


def filiais_permitidas(db: Session, usuario: Usuario, coligada_id: int) -> list[Filial]:
    filiais = list(db.scalars(select(Filial).where(Filial.coligada_id == coligada_id, Filial.ativa)
                              .order_by(Filial.codigo)))
    if usuario.admin:
        return filiais
    restritas = set(db.scalars(select(UsuarioFilial.filial_id).where(UsuarioFilial.usuario_id == usuario.id)))
    restritas_da_coligada = restritas & {f.id for f in filiais}
    return [f for f in filiais if f.id in restritas_da_coligada] if restritas_da_coligada else filiais


def permissoes(db: Session, usuario: Usuario, coligada_id: int) -> tuple[dict[str, set[str]], set[str]]:
    """(ações por recurso, sistemas em que é supervisor) na coligada."""
    if usuario.admin:
        return {r: set(v[2]) for r, v in RECURSOS.items()}, set(v[0] for v in RECURSOS.values())
    perms: dict[str, set[str]] = {}
    supervisor: set[str] = set()
    for acesso in db.scalars(select(UsuarioAcesso).where(UsuarioAcesso.usuario_id == usuario.id,
                                                         UsuarioAcesso.coligada_id == coligada_id)):
        if acesso.supervisor:
            supervisor.add(acesso.sistema)
            for r, acoes in recursos_do_sistema(acesso.sistema).items():
                perms.setdefault(r, set()).update(acoes)
        if acesso.perfil_id:
            perfil = db.get(Perfil, acesso.perfil_id)
            if (perfil and perfil.ativo and perfil.sistema == acesso.sistema
                    and perfil.coligada_id in (None, coligada_id)):  # claude-2 — PT10: perfil de outra empresa não vale
                for p in perfil.permissoes:
                    validas = set(RECURSOS.get(p.recurso, ("", "", ()))[2])
                    perms.setdefault(p.recurso, set()).update(a for a in p.acoes.split(",") if a in validas)
    from app.modules.seguranca.governanca import temporarios_ativos
    for temporario in temporarios_ativos(db, usuario.id, coligada_id):  # acesso temporário soma até expirar
        perfil = db.get(Perfil, temporario.perfil_id)
        if perfil and perfil.ativo:
            for p in perfil.permissoes:
                validas = set(RECURSOS.get(p.recurso, ("", "", ()))[2])
                perms.setdefault(p.recurso, set()).update(a for a in p.acoes.split(",") if a in validas)
    perms.setdefault("PAINEL", set()).add("consultar")
    for recurso, acoes in ACESSO_DE_TODOS.items():
        perms.setdefault(recurso, set()).update(acoes)
    return perms, supervisor


# claude-2 — 04/12/2026: qualquer colaborador abre e acompanha as próprias demandas ao setor de sistemas, homologa o que
# pediu e lê a base de conhecimento, sem precisar de perfil (como o Self-Service do GLPI e o Portal user do iTop).
# Aprovar as da área ('gerir_area') continua no perfil do gestor da área: o departamento vem do próprio usuário.
ACESSO_DE_TODOS = {"TIP_DEMANDAS": ("consultar", "incluir"), "TIP_HOMOLOGACAO": ("consultar",),
                   "TIP_CONHECIMENTO": ("consultar",)}
# claude-2 — 07/12/2026: e pede a qualquer setor pela área de entregas dele (app/modules/entregas)
from app.modules.entregas.modulos import SETORES as _SETORES_ENTREGAS, recursos as _recursos_entregas  # noqa: E402
ACESSO_DE_TODOS.update({_recursos_entregas(m)["pedidos"]: ("consultar", "incluir") for m in _SETORES_ENTREGAS})


@dataclass
class Contexto:
    usuario: Usuario
    coligada: Coligada
    filial: Filial | None
    filiais_permitidas: list[Filial]
    perms: dict[str, set[str]] = field(default_factory=dict)
    supervisor: set[str] = field(default_factory=set)
    db: Session | None = field(default=None, repr=False, compare=False)  # claude-2 — módulos em uso por empresa

    def pode(self, recurso: str, acao: str) -> bool:
        return self.usuario.admin or acao in self.perms.get(recurso, set())

    def exigir(self, recurso: str, acao: str) -> None:
        if not self.pode(recurso, acao):
            nome = RECURSOS.get(recurso, ("", recurso))[1]
            raise HTTPException(403, f"Sem permissão para '{acao}' em {nome}")
        if self.db is not None:  # claude-2 — módulo desligado na filial: consulta sim, gravação não
            from app.modules.modulos_empresa.service import exigir_em_uso  # claude-2
            exigir_em_uso(self.db, self.filial, recurso, acao)  # claude-2

    def exigir_filial(self) -> Filial:
        if self.filial is None:
            raise RegraNegocio("Selecione uma filial para esta operação")
        return self.filial

    @property
    def filiais_ids(self) -> list[int]:
        return [self.filial.id] if self.filial else [f.id for f in self.filiais_permitidas]


def get_ctx(x_coligada_id: int | None = Header(default=None), x_filial_id: str | None = Header(default=None),
            usuario: Usuario = Depends(get_current_user), db: Session = Depends(get_db)) -> Contexto:
    if not usuario.admin:  # modo de manutenção (administração técnica): só o administrador opera
        from app.modules.administracao.service import manutencao_ativa
        manutencao = manutencao_ativa(db)
        if manutencao:
            raise HTTPException(503, manutencao.mensagem)
    coligadas = coligadas_permitidas(db, usuario)
    if not coligadas:
        raise HTTPException(403, "Usuário sem acesso a nenhuma coligada")
    coligada = next((c for c in coligadas if c.id == x_coligada_id), None) if x_coligada_id else coligadas[0]
    if coligada is None:
        raise HTTPException(403, "Sem acesso à coligada informada")
    filiais = filiais_permitidas(db, usuario, coligada.id)
    if not filiais:
        raise HTTPException(403, "Sem acesso a nenhuma filial da coligada")
    if x_filial_id in (None, ""):
        filial = filiais[0]
    elif x_filial_id.lower() in ("todas", "0", "*"):
        filial = None
    else:
        filial = next((f for f in filiais if str(f.id) == x_filial_id), None)
        if filial is None:
            raise HTTPException(403, "Sem acesso à filial informada")
    perms, supervisor = permissoes(db, usuario, coligada.id)
    if not usuario.admin:  # claude-2 — isolamento (27/11): a sessão esconde as empresas fora do acesso do usuário
        from app import isolamento
        ids = {c.id for c in coligadas}
        isolamento.ativar(db, ids, set(db.scalars(select(Filial.id).where(Filial.coligada_id.in_(ids)))))
    return Contexto(usuario, coligada, filial, filiais, perms, supervisor, db=db)  # claude-2 — db: módulos em uso


def get_filial(ctx: Contexto = Depends(get_ctx)) -> Filial:
    return ctx.exigir_filial()


# ---- Inferência da ação pela rota -----------------------------------------------------

VERBOS = {
    "aprovar": "aprovar", "reabrir": "reabrir", "concluir": "concluir", "faturar": "faturar",
    "encerrar": "encerrar", "devolver": "devolver", "cancelar": "cancelar", "estornar": "estornar",
    "estornar-baixa": "estornar", "estornar-ultimo": "estornar", "fechar": "fechar", "conciliar": "conciliar",
    "baixas": "baixar", "baixar": "baixar", "baixas-lote": "baixar", "importar": "importar",
    "importar-xml": "importar", "transmitir": "transmitir", "inutilizar": "inutilizar", "executar": "executar",
    "calculos": "calcular", "folhas": "calcular", "apuracao-resultado": "apurar", "transferencias": "transferir",
    "acordos": "acordo", "exportar": "exportar", "simular-baixa": "consultar",
}


def inferir_acao(request: Request) -> str:
    if request.method == "GET":
        return "consultar"
    if request.method == "DELETE":
        return "excluir"
    if request.method in ("PUT", "PATCH"):
        return "alterar"
    segmentos = [s for s in request.url.path.split("/") if s and not s.isdigit()]
    return VERBOS.get(segmentos[-1], "incluir") if segmentos else "incluir"


def perm(recurso: str, acao: str | None = None):
    """Dependência: exige a ação (explícita ou inferida da rota) no recurso."""
    def dep(request: Request, ctx: Contexto = Depends(get_ctx)) -> Contexto:
        ctx.exigir(recurso, acao or inferir_acao(request))
        return ctx
    return dep


def perm_rotas(mapa: dict[str, str]):
    """Dependência de router: escolhe o recurso pelo prefixo mais longo do caminho (após /api)."""
    prefixos = sorted(mapa, key=len, reverse=True)

    def dep(request: Request, ctx: Contexto = Depends(get_ctx)) -> Contexto:
        caminho = request.url.path.removeprefix("/api")
        recurso = next((mapa[p] for p in prefixos if caminho.startswith(p)), None)
        if recurso is None:
            raise HTTPException(403, "Recurso sem permissão configurada")
        if recurso != "*":
            ctx.exigir(recurso, inferir_acao(request))
        return ctx
    return dep


def exigir_supervisor(ctx: Contexto, sistema: str) -> None:
    if not (ctx.usuario.admin or sistema in ctx.supervisor):
        raise HTTPException(403, f"Somente o supervisor do sistema {sistema} nesta coligada pode gerenciar acessos")


def registrar_falha_login(db: Session, usuario: Usuario) -> None:
    p = politica(db)
    usuario.tentativas_falhas += 1
    if p.tentativas and usuario.tentativas_falhas >= p.tentativas:
        usuario.bloqueado_ate = agora() + timedelta(minutes=p.bloqueio_minutos)
        usuario.tentativas_falhas = 0


def esta_bloqueado(usuario: Usuario) -> bool:
    return bool(usuario.bloqueado_ate and usuario.bloqueado_ate > agora())



# ---- claude-2 — pentest PT01/PT02/PT07: quem pode administrar outro usuário ------------------------------------

def coligadas_do_usuario(db: Session, usuario_id: int) -> set[int]:
    from app.modules.seguranca.identidades_models import AcessoTemporario
    fixas = set(db.scalars(select(UsuarioAcesso.coligada_id).where(UsuarioAcesso.usuario_id == usuario_id)))
    momento = agora()
    return fixas | set(db.scalars(select(AcessoTemporario.coligada_id).where(
        AcessoTemporario.usuario_id == usuario_id, AcessoTemporario.status == "ATIVO",
        AcessoTemporario.inicio <= momento, AcessoTemporario.fim > momento)))


def pode_administrar(db: Session, executor: Usuario, alvo: Usuario | None, acao: str = "alterar",
                     recurso: str = "SEG_USUARIOS") -> bool:
    """O executor só administra quem está inteiramente dentro do seu alcance: administrador geral só por outro
    administrador; demais usuários só se, em TODAS as coligadas do alvo, o executor tiver `acao` em `recurso`.
    Antes a checagem era só a permissão na coligada atual, e um gestor da empresa A trocava a senha, desbloqueava e
    derrubava sessões de usuários (inclusive do administrador) da empresa B."""
    if alvo is None:
        return False
    if executor.admin or alvo.id == executor.id:
        return True
    if alvo.admin:
        return False
    for coligada_id in coligadas_do_usuario(db, alvo.id):
        perms, _ = permissoes(db, executor, coligada_id)
        if acao not in perms.get(recurso, set()):
            return False
    return True


def exigir_administravel(db: Session, executor: Usuario, alvo_id: int, acao: str = "alterar",
                         recurso: str = "SEG_USUARIOS") -> Usuario:
    alvo = db.get(Usuario, alvo_id)
    if not pode_administrar(db, executor, alvo, acao, recurso):
        raise HTTPException(404, "Usuário não encontrado")  # não revela a existência fora do alcance
    return alvo


def exigir_alcance_global(db: Session, ctx: Contexto) -> None:
    """claude-2 — pentest PT08: telas técnicas globais (auditoria, logs, banco, backups, dispositivos, SSO) mostram
    dados de todas as empresas; só o administrador geral ou quem tem acesso a todas as coligadas ativas as vê."""
    if ctx.usuario.admin:
        return
    ativas = set(db.scalars(select(Coligada.id).where(Coligada.ativa)))
    if not ativas <= {c.id for c in coligadas_permitidas(db, ctx.usuario)}:
        raise HTTPException(403, "Tela técnica global: exige acesso a todas as empresas do grupo")


def alcance_global(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)) -> Contexto:
    exigir_alcance_global(db, ctx)
    return ctx
