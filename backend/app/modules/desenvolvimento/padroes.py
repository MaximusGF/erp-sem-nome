"""Permissões, perfis padrão e escala inicial do desenvolvimento de pessoas (idempotente, a cada subida)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

# recurso: (sistema, descrição, ações)
RECURSOS = {
    "RH_COMPETENCIAS": ("RH", "Competências: escalas versionadas, catálogo e perfil do cargo",
                        ("consultar", "incluir", "alterar", "publicar")),
    "RH_PROFICIENCIAS": ("RH", "Proficiência comprovada (nível inicial, certificação e revogação)",
                         ("consultar", "incluir", "revogar")),
    "RH_PDI": ("RH", "PDI: plano de desenvolvimento, pacto, avaliação de competência",
               ("consultar", "incluir", "alterar", "pactuar", "avaliar", "cancelar", "ver_todos")),
    "PRJ_REQUISITOS_COMPETENCIA": ("PROJETOS", "Requisitos de competência do projeto (só elegibilidade)",
                                   ("consultar", "incluir", "cancelar")),
}

PERFIS = {
    ("RH", "RH_DESENVOLVIMENTO"): ("RH — Desenvolvimento de pessoas (competências e PDI)", {
        "RH_COMPETENCIAS": RECURSOS["RH_COMPETENCIAS"][2], "RH_PROFICIENCIAS": RECURSOS["RH_PROFICIENCIAS"][2],
        "RH_PDI": RECURSOS["RH_PDI"][2], "RH_TREINAMENTOS": ("consultar",), "RH_DESEMPENHO": ("consultar",)}),
    ("RH", "RH_AVALIADOR_COMPETENCIA"): ("RH — Avaliador de competência", {
        "RH_COMPETENCIAS": ("consultar",), "RH_PDI": ("consultar", "avaliar")}),
    ("PROJETOS", "PRJ_COMPETENCIAS"): ("Projetos — requisitos de competência (elegibilidade)", {
        "PRJ_REQUISITOS_COMPETENCIA": RECURSOS["PRJ_REQUISITOS_COMPETENCIA"][2], "PRJ_PROJETOS": ("consultar",)}),
}

ESCALA_PADRAO = ("PADRAO", "Escala de proficiência padrão", (
    (1, "Iniciante", "Conhece os conceitos; executa com orientação constante."),
    (2, "Básico", "Executa tarefas simples com supervisão pontual."),
    (3, "Intermediário", "Executa com autonomia as situações usuais."),
    (4, "Avançado", "Resolve casos complexos e orienta colegas."),
    (5, "Referência", "Define padrões, ensina e responde pela qualidade na empresa."),
))


def garantir_padroes(db: Session) -> None:
    from app.modules.core.models import Coligada
    from app.modules.desenvolvimento.models import EscalaProficiencia, NivelEscala
    from app.modules.seguranca.models import Perfil, PerfilPermissao
    from datetime import date
    for (sistema, codigo), (nome, perms) in PERFIS.items():
        if db.scalar(select(Perfil.id).where(Perfil.sistema == sistema, Perfil.codigo == codigo)) is None:
            db.add(Perfil(sistema=sistema, codigo=codigo, nome=nome, permissoes=[
                PerfilPermissao(recurso=r, acoes=",".join(a)) for r, a in perms.items()]))
    codigo, nome, niveis = ESCALA_PADRAO
    for col in db.scalars(select(Coligada)):
        if db.scalar(select(EscalaProficiencia.id).where(EscalaProficiencia.coligada_id == col.id,
                                                         EscalaProficiencia.codigo == codigo)) is None:
            db.add(EscalaProficiencia(coligada_id=col.id, codigo=codigo, nome=nome, versao=1, status="VIGENTE",
                                      vigencia_inicio=date.today(), niveis=[
                                          NivelEscala(nivel=n, nome=t, descricao=d) for n, t, d in niveis]))
    db.flush()
