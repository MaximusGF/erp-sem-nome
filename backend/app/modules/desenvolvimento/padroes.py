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
    "RH_UNIVERSIDADE": ("RH", "Universidade corporativa: cursos, trilhas, matrículas e certificados",
                        ("consultar", "incluir", "alterar", "publicar", "matricular", "avaliar")),
    "RH_CAPACIDADE": ("RH", "Planejamento de capacidade e competências", ("consultar", "incluir", "alterar", "validar", "publicar")),
    "RH_CARREIRA": ("RH", "Carreira: trilhas, interesse e avaliação de mobilidade", ("consultar", "incluir", "alterar", "avaliar")),
    "RH_ONBOARDING": ("RH", "Onboarding: modelos, itens críticos e conclusão", ("consultar", "incluir", "alterar", "concluir", "cancelar")),
    "RH_CICLO_DESEMPENHO": ("RH", "Ciclo de desempenho: critérios, autoavaliação, avaliação e devolutiva",
                            ("consultar", "incluir", "alterar", "ver_todos")),
    "RH_PESSOAS360": ("RH", "Pessoas 360: visão consolidada, vínculos e papéis com vigência", ("consultar", "alterar")),
    "RH_SST_MEDICO": ("RH", "SST: dados médicos (CID, diagnóstico e atendimento da CAT)", ("consultar",)),
}

PERFIS = {
    ("RH", "RH_DESENV"): ("RH — Desenvolvimento de pessoas (competências e PDI)", {
        "RH_COMPETENCIAS": RECURSOS["RH_COMPETENCIAS"][2], "RH_PROFICIENCIAS": RECURSOS["RH_PROFICIENCIAS"][2],
        "RH_PDI": RECURSOS["RH_PDI"][2], "RH_TREINAMENTOS": ("consultar",), "RH_DESEMPENHO": ("consultar",),
        **{r: RECURSOS[r][2] for r in ("RH_UNIVERSIDADE", "RH_CAPACIDADE", "RH_CARREIRA", "RH_ONBOARDING",
                                       "RH_CICLO_DESEMPENHO", "RH_PESSOAS360")}}),
    ("RH", "RH_AVALIADOR"): ("RH — Avaliador de competência", {
        "RH_COMPETENCIAS": ("consultar",), "RH_PDI": ("consultar", "avaliar")}),
    ("PROJETOS", "PRJ_COMPET"): ("Projetos — requisitos de competência (elegibilidade)", {
        "PRJ_REQUISITOS_COMPETENCIA": RECURSOS["PRJ_REQUISITOS_COMPETENCIA"][2], "PRJ_PROJETOS": ("consultar",)}),
}

_EXP = ("EXP_MARKETING", "EXP_SHOWROOM", "EXP_PLM", "EXP_PMO", "EXP_INOVACAO", "EXP_BPM", "EXP_TI")
PERFIS[("EXPANSAO", "EXP_GESTOR")] = ("Expansão — gestor (aprova e executa)",
                                      {r: ("consultar", "incluir", "alterar", "aprovar", "executar") for r in _EXP})
PERFIS[("EXPANSAO", "EXP_OPERADOR")] = ("Expansão — operador (registra e executa, sem aprovar)",
                                        {r: ("consultar", "incluir", "alterar", "executar") for r in _EXP})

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
        perfil = db.scalar(select(Perfil).where(Perfil.sistema == sistema, Perfil.codigo == codigo))
        if perfil is None:
            db.add(Perfil(sistema=sistema, codigo=codigo, nome=nome, permissoes=[
                PerfilPermissao(recurso=r, acoes=",".join(a)) for r, a in perms.items()]))
            continue
        atuais = {pp.recurso: pp for pp in perfil.permissoes}  # completa (nunca remove) o que já existe
        for r, a in perms.items():
            if r not in atuais:
                perfil.permissoes.append(PerfilPermissao(recurso=r, acoes=",".join(a)))
            else:
                tem = [x for x in atuais[r].acoes.split(",") if x]
                faltam = [x for x in a if x not in tem]
                if faltam:
                    atuais[r].acoes = ",".join(tem + faltam)
    codigo, nome, niveis = ESCALA_PADRAO
    for col in db.scalars(select(Coligada)):
        if db.scalar(select(EscalaProficiencia.id).where(EscalaProficiencia.coligada_id == col.id,
                                                         EscalaProficiencia.codigo == codigo)) is None:
            db.add(EscalaProficiencia(coligada_id=col.id, codigo=codigo, nome=nome, versao=1, status="VIGENTE",
                                      vigencia_inicio=date.today(), niveis=[
                                          NivelEscala(nivel=n, nome=t, descricao=d) for n, t, d in niveis]))
    db.flush()
