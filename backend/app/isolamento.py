"""Isolamento por empresa no ponto único de acesso ao banco (decisão do usuário em 27/11/2026).

Cada rota já filtra pela empresa do contexto, mas uma rota esquecida bastava para uma empresa ler ou alterar registro de
outra pelo id. Aqui, quando o contexto do usuário é montado (`seguranca.service.get_ctx`), a sessão do banco passa a
esconder — em TODA consulta do ORM, inclusive `db.get` e carregamento de relacionamentos — os registros das empresas às
quais o usuário NÃO tem acesso:

- tabela com `coligada_id`: só as empresas do usuário (e as linhas vazias = "do grupo", `app/grupo.py`);
- tabela só com `filial_id`: só as filiais dessas empresas (e as vazias);
- o administrador geral, as rotinas automáticas (sem usuário), o portal externo e a API /v1 (credencial própria) não
  passam por aqui; as tabelas de segurança (acessos, sessões, perfis por usuário) ficam de fora, porque decidir
  permissão exige enxergar todas as empresas do usuário-alvo.

É uma rede de proteção: a regra de cada tela (empresa ATUAL, escopo por registro, filial) continua valendo por cima.
Quem precisar de fato ver todas (raro, e só com justificativa) usa `.execution_options(todas_empresas=True)`.
"""
from sqlalchemy import event, or_
from sqlalchemy.orm import Session, with_loader_criteria

CHAVE = "isolamento_empresas"
# tabelas que decidem permissão ou registram segurança: precisam ver todas as empresas do usuário-alvo
ISENTAS = frozenset({
    "usuario_acessos", "usuario_filiais", "seg_acessos_temporarios", "seg_historico_concessoes", "sessoes",
    "seg_sessoes_detalhe", "seg_dispositivos", "auditoria", "auditoria_alteracoes",
})


def ativar(db: Session, coligadas: set[int], filiais: set[int]) -> None:
    """Chamado por get_ctx para usuário não administrador."""
    db.info[CHAVE] = (frozenset(coligadas), frozenset(filiais))


def _criterio(cls, coligadas, filiais):
    tabela = getattr(cls, "__table__", None)
    if tabela is None or tabela.name in ISENTAS:
        return None
    if "coligada_id" in tabela.c:
        col = cls.coligada_id
        cond = col.in_(coligadas)
        return or_(cond, col.is_(None)) if tabela.c.coligada_id.nullable else cond
    if "filial_id" in tabela.c:
        col = cls.filial_id
        cond = col.in_(filiais)
        return or_(cond, col.is_(None)) if tabela.c.filial_id.nullable else cond
    return None


@event.listens_for(Session, "do_orm_execute")
def _isolar(estado) -> None:
    alcance = estado.session.info.get(CHAVE)
    if not alcance or estado.execution_options.get("todas_empresas"):
        return
    if not (estado.is_select or estado.is_update or estado.is_delete):
        return
    coligadas, filiais = alcance
    opcoes = []
    for mapper in estado.all_mappers:
        cls = mapper.class_
        criterio = _criterio(cls, coligadas, filiais)
        if criterio is not None:
            opcoes.append(with_loader_criteria(cls, criterio, include_aliases=True))
    if opcoes:
        estado.statement = estado.statement.options(*opcoes)
