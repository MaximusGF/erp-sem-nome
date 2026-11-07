"""Peças comuns da engenharia: perfis e permissões, numeração, histórico, versão, avisos e catálogos padrão."""
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.core.models import Usuario
from app.modules.engenharia.models import (
    ConfiguracaoEngenharia, ContratoEngenharia, EventoEngenharia, ItemChecklist, TipoEletro,
)

SISTEMA = "ENGENHARIA"
MASTER, GERENTE, LIDER, CONSULTOR, CONFERENTE = "MASTER", "GERENTE", "LIDER", "CONSULTOR", "CONFERENTE"
PAPEIS = (MASTER, GERENTE, LIDER, CONSULTOR, CONFERENTE)

# recurso: (descrição, ações)
RECURSOS = {
    "ENG_CONTRATOS": ("Engenharia: contratos (cadastro comercial)", ("consultar", "incluir", "alterar", "ver_todos")),
    "ENG_DOCUMENTOS": ("Engenharia: documentação do contrato", ("consultar", "incluir", "excluir", "validar")),
    "ENG_AMBIENTES": ("Engenharia: ambientes, checklist e aptidão", ("consultar", "alterar", "reabrir")),
    "ENG_SOLICITACOES": ("Engenharia: solicitações de vistoria e medição", ("consultar", "incluir", "cancelar")),
    "ENG_EXCECOES": ("Engenharia: aprovações gerenciais (exceções, liberações e lotes)", ("consultar", "aprovar")),
    "ENG_AGENDA": ("Engenharia: agenda e painel da conferência", ("consultar", "confirmar", "reagendar")),
    "ENG_EXECUCAO": ("Engenharia: execução técnica das visitas", ("consultar", "executar")),
    "ENG_PASSAGEM": ("Engenharia: liberação de etapas e passagem de pasta", ("consultar", "incluir", "realizar")),
    "ENG_ALTERACOES": ("Engenharia: alterações de projeto", ("consultar", "incluir", "alterar")),
    "ENG_DESVIOS": ("Engenharia: desvios de processo", ("consultar", "incluir", "alterar")),
    "ENG_INDICADORES": ("Engenharia: indicadores", ("consultar",)),
    "ENG_CADASTROS": ("Engenharia: projetistas, eletrodomésticos e checklist", ("consultar", "incluir", "alterar")),
    "ENG_CONFIG": ("Engenharia: configurações da agenda", ("consultar", "alterar")),
    "ENG_AUDITORIA": ("Engenharia: auditoria completa", ("consultar",)),
    "ENG_BRIEFING": ("Engenharia: briefing versionado do contrato", ("consultar", "alterar", "aprovar")),
    "ENG_TECNICO": ("Engenharia: desenvolvimento técnico, revisões, liberação e aceite",
                    ("consultar", "desenvolver", "conferir", "liberar", "aceite")),
}

_TUDO = {r: a for r, (_, a) in RECURSOS.items()}
PERMISSOES_PADRAO: dict[str, dict[str, tuple[str, ...]]] = {
    MASTER: _TUDO,
    GERENTE: {**{r: a for r, a in _TUDO.items() if r not in ("ENG_CONFIG", "ENG_AUDITORIA")},
              "ENG_CONFIG": ("consultar",)},
    LIDER: {"ENG_CONTRATOS": ("consultar", "ver_todos"), "ENG_DOCUMENTOS": ("consultar", "validar"),
            "ENG_AMBIENTES": ("consultar",), "ENG_SOLICITACOES": ("consultar",),
            "ENG_AGENDA": ("consultar", "confirmar", "reagendar"), "ENG_EXECUCAO": ("consultar", "executar"),
            "ENG_PASSAGEM": ("consultar",), "ENG_ALTERACOES": ("consultar", "incluir", "alterar"),
            "ENG_DESVIOS": ("consultar",), "ENG_INDICADORES": ("consultar",), "ENG_CADASTROS": ("consultar",),
            "ENG_CONFIG": ("consultar",)},
    CONSULTOR: {"ENG_CONTRATOS": ("consultar", "incluir", "alterar"),
                "ENG_DOCUMENTOS": ("consultar", "incluir", "excluir"),
                "ENG_AMBIENTES": ("consultar", "alterar", "reabrir"),
                "ENG_SOLICITACOES": ("consultar", "incluir", "cancelar"), "ENG_AGENDA": ("consultar",),
                "ENG_PASSAGEM": ("consultar", "incluir", "realizar"), "ENG_ALTERACOES": ("consultar", "incluir"),
                "ENG_CADASTROS": ("consultar", "incluir"), "ENG_CONFIG": ("consultar",)},
    CONFERENTE: {"ENG_CONTRATOS": ("consultar", "ver_todos"), "ENG_DOCUMENTOS": ("consultar",),
                 "ENG_AMBIENTES": ("consultar",), "ENG_AGENDA": ("consultar",),
                 "ENG_EXECUCAO": ("consultar", "executar"), "ENG_ALTERACOES": ("consultar", "incluir"),
                 "ENG_CADASTROS": ("consultar",), "ENG_CONFIG": ("consultar",)},
}
for _perms in PERMISSOES_PADRAO.values():  # todos os papéis conversam nos contratos
    _perms["ENG_CONVERSAS"] = ("consultar", "incluir")
# desenvolvimento técnico: consultor registra briefing e aceite do cliente; projetista (consultor/gerente) desenha;
# líder e conferente conferem; gerente libera
PERMISSOES_PADRAO[LIDER].update({"ENG_BRIEFING": ("consultar",), "ENG_TECNICO": ("consultar", "conferir")})
PERMISSOES_PADRAO[CONFERENTE].update({"ENG_BRIEFING": ("consultar",), "ENG_TECNICO": ("consultar", "conferir")})
PERMISSOES_PADRAO[CONSULTOR].update({"ENG_BRIEFING": ("consultar", "alterar", "aprovar"),
                                     "ENG_TECNICO": ("consultar", "desenvolver", "aceite")})
PERMISSOES_PADRAO[GERENTE].update({"ENG_BRIEFING": ("consultar", "alterar", "aprovar"),
                                   "ENG_TECNICO": ("consultar", "desenvolver", "conferir", "liberar", "aceite")})
NOMES_PERFIS = {MASTER: "Engenharia — Master (administração integral)",
                GERENTE: "Engenharia — Gerente (exceções, desvios e liberações)",
                LIDER: "Engenharia — Líder da conferência (agenda e equipe)",
                CONSULTOR: "Engenharia — Consultor (contratos, documentos, ambientes e pedidos)",
                CONFERENTE: "Engenharia — Conferente (vistorias, medições e evidências)"}

CHECKLIST_EM_OBRA = (
    "Assentamento de taliscas/mestras de pisos e revestimentos", "Perfil para marcação de forro instalado",
    "Definição do pé-direito final", "Paredes a construir", "Paredes a demolir",
    "Possibilidade de movimentar pontos elétricos", "Possibilidade de movimentar pontos hidráulicos",
    "Planta de demolir/construir",
)
CHECKLIST_SEM_OBRA = (
    "Piso instalado", "Forro finalizado", "Necessidade de estrutura para forro ou modulação Bontempo",
    "Ponto de ar-condicionado instalado", "Cortineiros", "Iluminação Bontempo",
)
ELETROS_PADRAO = ("Cooktop", "Forno elétrico", "Forno micro-ondas", "Coifa", "Depurador", "Geladeira", "Freezer",
                  "Adega climatizada", "Lava-louças", "Máquina de lavar", "Secadora", "Cervejeira")


def agora() -> datetime:
    return datetime.now()


def papel(ctx) -> str:
    """Papel do usuário na engenharia, pelo que o perfil permite (administrador do ERP = MASTER)."""
    if ctx.usuario.admin or ctx.pode("ENG_CONFIG", "alterar"):
        return MASTER
    for papel_, recurso, acao in ((GERENTE, "ENG_EXCECOES", "aprovar"), (LIDER, "ENG_AGENDA", "confirmar"),
                                  (CONSULTOR, "ENG_CONTRATOS", "incluir"), (CONFERENTE, "ENG_EXECUCAO", "executar")):
        if ctx.pode(recurso, acao):
            return papel_
    return "—"


def conferir_versao(obj, versao: int | None) -> None:
    """Controle otimista: a tela manda a versão que leu; se outra pessoa gravou antes, recusa com 409."""
    from fastapi import HTTPException
    if versao is not None and versao != obj.versao:
        raise HTTPException(409, f"Este registro foi alterado por outra pessoa (versão {obj.versao}; a tela tinha a "
                                 f"{versao}). Recarregue e refaça a alteração.")


def proximo_numero(db: Session, modelo, prefixo: str, coluna="numero", coligada_id: int | None = None) -> str:
    ano = agora().year
    base = f"{prefixo}-{ano}-"
    stmt = select(func.max(getattr(modelo, coluna))).where(getattr(modelo, coluna).like(f"{base}%"))
    if coligada_id is not None and hasattr(modelo, "coligada_id"):
        stmt = stmt.where(modelo.coligada_id == coligada_id)
    ultimo = db.scalar(stmt)
    seq = int(ultimo.rsplit("-", 1)[1]) + 1 if ultimo else 1
    return f"{base}{seq:05d}"


def evento(db: Session, contrato_id: int, ctx, entidade: str, entidade_id: int | None, acao: str,
           detalhe: str | None = None) -> None:
    db.add(EventoEngenharia(contrato_id=contrato_id, data=agora(), usuario_id=ctx.usuario.id if ctx else None,
                            perfil=papel(ctx) if ctx else "SISTEMA", entidade=entidade, entidade_id=entidade_id,
                            acao=acao, detalhe=detalhe))


def avisar(db: Session, usuario_ids, titulo: str, mensagem: str, link: str = "/engenharia/contratos") -> None:
    """Sino do ERP (e e-mail quando o SMTP estiver configurado e a engenharia permitir)."""
    from app.modules.workflow.notificacoes import notificar
    for uid in {u for u in usuario_ids if u}:
        notificar(db, uid, "ENGENHARIA", titulo, mensagem, link=link)


def usuarios_com(db: Session, coligada_id: int, recurso: str, acao: str) -> list[Usuario]:
    """Usuários ativos que têm a ação no recurso (por perfil do sistema ENGENHARIA ou supervisão)."""
    from app.modules.seguranca.service import permissoes
    saida = []
    for u in db.scalars(select(Usuario).where(Usuario.ativo.is_(True), Usuario.admin.is_(False))):
        perms, _ = permissoes(db, u, coligada_id)
        if acao in perms.get(recurso, set()):
            saida.append(u)
    return saida


def configuracao(db: Session, coligada_id: int) -> ConfiguracaoEngenharia:
    c = db.scalar(select(ConfiguracaoEngenharia).where(ConfiguracaoEngenharia.coligada_id == coligada_id))
    if c is None:
        c = ConfiguracaoEngenharia(coligada_id=coligada_id)
        db.add(c)
        db.flush()
    return c


def garantir_padroes(db: Session) -> None:
    """Idempotente, a cada subida: perfis do sistema ENGENHARIA e catálogos iniciais de cada empresa."""
    from app.modules.core.models import Coligada
    from app.modules.seguranca.models import Perfil, PerfilPermissao
    for p in PAPEIS:
        codigo = f"ENG_{p}"
        perfil = db.scalar(select(Perfil).where(Perfil.sistema == SISTEMA, Perfil.codigo == codigo))
        if perfil is None:
            db.add(Perfil(sistema=SISTEMA, codigo=codigo, nome=NOMES_PERFIS[p], permissoes=[
                PerfilPermissao(recurso=r, acoes=",".join(a)) for r, a in PERMISSOES_PADRAO[p].items()]))
            continue
        atuais = {pp.recurso: pp for pp in perfil.permissoes}  # recursos novos entram; nada é removido
        for r, a in PERMISSOES_PADRAO[p].items():
            if r not in atuais:
                perfil.permissoes.append(PerfilPermissao(recurso=r, acoes=",".join(a)))
    for col in db.scalars(select(Coligada)):
        if not db.scalar(select(func.count(ItemChecklist.id)).where(ItemChecklist.coligada_id == col.id)):
            for contexto, itens in (("EM_OBRA", CHECKLIST_EM_OBRA), ("SEM_OBRA", CHECKLIST_SEM_OBRA)):
                for ordem, descricao in enumerate(itens, start=1):
                    db.add(ItemChecklist(coligada_id=col.id, contexto=contexto, descricao=descricao, ordem=ordem))
        if not db.scalar(select(func.count(TipoEletro.id)).where(TipoEletro.coligada_id == col.id)):
            db.add_all(TipoEletro(coligada_id=col.id, nome=n) for n in ELETROS_PADRAO)
    db.flush()


def contrato_visivel(db: Session, ctx, contrato_id: int, editar: bool = False) -> ContratoEngenharia:
    """Consultor vê e edita só os próprios contratos; quem tem 'ver todos' consulta todos."""
    from fastapi import HTTPException
    c = db.get(ContratoEngenharia, contrato_id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Contrato não encontrado")
    proprio = c.consultor_id == ctx.usuario.id
    if editar:
        if not (proprio or ctx.usuario.admin or ctx.pode("ENG_EXCECOES", "aprovar")):
            raise HTTPException(403, "Só o consultor do contrato ou a gerência alteram este contrato")
    elif not (proprio or ctx.pode("ENG_CONTRATOS", "ver_todos")):
        raise HTTPException(403, "Contrato de outro consultor")
    return c
