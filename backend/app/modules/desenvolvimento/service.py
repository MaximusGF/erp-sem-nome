"""Regras do desenvolvimento de pessoas: escalas, competências, proficiência comprovada, PDI e elegibilidade (F01).

Sem commit (a rota confirma). Invariantes da v5/v6:
- curso concluído é evidência, nunca nível: só a avaliação válida (método, avaliador habilitado, evidência) muda a
  proficiência;
- publicar escala nova não reescreve avaliações antigas (cada proficiência guarda a versão da escala usada);
- Projetos recebe só elegibilidade (sim/não), nunca notas, avaliações ou feedback;
- nada é excluído: cancelamento, suspensão, devolução e replanejamento deixam trilha.
"""
import hashlib
from datetime import date, datetime

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.common import RegraNegocio
from app.modules.core.models import Usuario
from app.modules.desenvolvimento.models import (
    AcaoPDI, AvaliacaoCompetencia, CheckinPDI, CicloDesenvolvimento, Competencia, CompetenciaCargo, DocumentoPDI,
    EscalaProficiencia, EventoPDI, IndicadorCompetencia, NivelEscala, PlanoDesenvolvimento, Proficiencia,
    RequisitoCompetencia,
)
from app.modules.folha.models import Funcionario, IdentidadeFuncionario
from app.modules.integracoes.dominio import novo_id, publicar_evento

RASCUNHO, PROPOSTO, PACTUADO, EM_ANDAMENTO, SUSPENSO = "RASCUNHO", "PROPOSTO", "PACTUADO", "EM_ANDAMENTO", "SUSPENSO"
EM_REVISAO, CONCLUIDO, REPLANEJADO, CANCELADO = "EM_REVISAO", "CONCLUIDO", "REPLANEJADO", "CANCELADO"
FINAIS = (CONCLUIDO, REPLANEJADO, CANCELADO)
EDITAVEIS = (RASCUNHO, PROPOSTO)  # "editar enquanto não pactuado"

METODOS = ("OBSERVACAO_PRATICA", "PROVA_PRATICA", "ENTREVISTA_TECNICA", "PORTFOLIO", "CERTIFICACAO_EXTERNA",
           "AVALIACAO_360")
TIPOS_ACAO = ("CURSO", "MENTORIA", "PROJETO", "ON_THE_JOB", "LEITURA", "OUTRO")
EXTENSOES = (".pdf", ".png", ".jpg", ".jpeg", ".docx", ".xlsx", ".pptx", ".txt", ".mp4")
LIMITE_ARQUIVO = 10 * 1024 * 1024


def agora() -> datetime:
    return datetime.now()


def texto(valor: str | None, campo: str, minimo: int = 10) -> str:
    valor = (valor or "").strip()
    if len(valor) < minimo:
        raise RegraNegocio(f"{campo}: informe ao menos {minimo} caracteres")
    return valor


def conferir_versao(obj, versao: int | None) -> None:
    if versao is not None and versao != obj.versao:
        raise HTTPException(409, f"Este registro foi alterado por outra pessoa (versão {obj.versao}; a tela tinha a "
                                 f"{versao}). Recarregue e refaça a alteração.")


def tocar(obj) -> None:
    """Mudança só em grade filha também sobe a versão do agregado."""
    flag_modified(obj, "objetivo" if isinstance(obj, PlanoDesenvolvimento) else "nome")


# ---- escalas -----------------------------------------------------------------------------------

def escala_vigente(db: Session, coligada_id: int, codigo: str) -> EscalaProficiencia | None:
    return db.scalar(select(EscalaProficiencia).where(
        EscalaProficiencia.coligada_id == coligada_id, EscalaProficiencia.codigo == codigo,
        EscalaProficiencia.status == "VIGENTE"))


def criar_escala(db: Session, coligada_id: int, codigo: str, nome: str, niveis: list) -> EscalaProficiencia:
    codigo = codigo.strip().upper()
    numeros = sorted(n.nivel for n in niveis)
    if len(numeros) < 2:
        raise RegraNegocio("A escala precisa de ao menos dois níveis")
    if numeros != list(range(1, len(numeros) + 1)):
        raise RegraNegocio("Os níveis da escala são sequenciais a partir de 1, sem repetição")
    if db.scalar(select(EscalaProficiencia.id).where(EscalaProficiencia.coligada_id == coligada_id,
                                                     EscalaProficiencia.codigo == codigo,
                                                     EscalaProficiencia.status == "RASCUNHO")):
        raise RegraNegocio("Já existe um rascunho desta escala: publique ou altere o rascunho")
    ultima = db.scalar(select(func.max(EscalaProficiencia.versao)).where(
        EscalaProficiencia.coligada_id == coligada_id, EscalaProficiencia.codigo == codigo)) or 0
    e = EscalaProficiencia(coligada_id=coligada_id, codigo=codigo, nome=nome.strip(), versao=ultima + 1,
                           status="RASCUNHO")
    for n in niveis:
        e.niveis.append(NivelEscala(nivel=n.nivel, nome=n.nome.strip(), descricao=texto(n.descricao, f"Nível {n.nivel}", 5)))
    db.add(e)
    db.flush()
    return e


def publicar_escala(db: Session, e: EscalaProficiencia) -> EscalaProficiencia:
    if e.status != "RASCUNHO":
        raise RegraNegocio("Só se publica escala em rascunho")
    anterior = escala_vigente(db, e.coligada_id, e.codigo)
    if anterior is not None:
        maior = max(n.nivel for n in anterior.niveis)
        if max(n.nivel for n in e.niveis) < maior:
            # níveis comprovados acima do novo topo ficariam sem significado
            usados = db.scalar(select(func.count()).select_from(Proficiencia).where(
                Proficiencia.escala_id == anterior.id, Proficiencia.status == "VALIDA",
                Proficiencia.nivel > max(n.nivel for n in e.niveis)))
            if usados:
                raise RegraNegocio(f"{usados} proficiência(s) válida(s) estão acima do novo nível máximo: a nova "
                                   "versão não pode ter menos níveis")
        anterior.status = "SUBSTITUIDA"
    e.status, e.vigencia_inicio = "VIGENTE", date.today()
    db.flush()
    return e


def niveis_validos(db: Session, coligada_id: int, codigo_escala: str) -> tuple[EscalaProficiencia, set[int]]:
    e = escala_vigente(db, coligada_id, codigo_escala)
    if e is None:
        raise RegraNegocio(f"A escala {codigo_escala} não tem versão vigente: publique-a antes")
    return e, {n.nivel for n in e.niveis}


# ---- competências ------------------------------------------------------------------------------

def salvar_competencia(db: Session, coligada_id: int, dados, c: Competencia | None = None) -> Competencia:
    codigo = dados.codigo.strip().upper()
    repetida = db.scalar(select(Competencia.id).where(Competencia.coligada_id == coligada_id,
                                                      Competencia.codigo == codigo))
    if repetida and (c is None or repetida != c.id):
        raise RegraNegocio(f"Já existe a competência {codigo}")
    _, niveis = niveis_validos(db, coligada_id, dados.escala_codigo.strip().upper())
    vistos = set()
    for i in dados.indicadores:
        if i.nivel not in niveis:
            raise RegraNegocio(f"Nível {i.nivel} não existe na escala vigente")
        if i.nivel in vistos:
            raise RegraNegocio(f"Nível {i.nivel} repetido nos comportamentos observáveis")
        vistos.add(i.nivel)
    if c is None:
        c = Competencia(coligada_id=coligada_id, status="ATIVA")
        db.add(c)
    else:
        conferir_versao(c, dados.versao)
    c.codigo, c.nome, c.categoria = codigo, dados.nome.strip(), dados.categoria
    c.descricao = texto(dados.descricao, "Descrição", 10)
    c.escala_codigo, c.publicavel, c.validade_meses = dados.escala_codigo.strip().upper(), dados.publicavel, dados.validade_meses
    atuais = {i.nivel: i for i in c.indicadores}
    for i in dados.indicadores:
        if i.nivel in atuais:
            atuais.pop(i.nivel).comportamento = texto(i.comportamento, f"Comportamento do nível {i.nivel}", 5)
        else:
            c.indicadores.append(IndicadorCompetencia(nivel=i.nivel,
                                                      comportamento=texto(i.comportamento, "Comportamento", 5)))
    for sobra in atuais.values():
        c.indicadores.remove(sobra)
    db.flush()
    return c


def mudar_status_competencia(db: Session, c: Competencia, ativa: bool, versao: int | None) -> Competencia:
    conferir_versao(c, versao)
    c.status = "ATIVA" if ativa else "INATIVA"  # inativar não apaga proficiências nem PDIs em curso
    db.flush()
    return c


def salvar_perfil_cargo(db: Session, coligada_id: int, cargo_id: int, itens: list) -> list[CompetenciaCargo]:
    vistos = set()
    for it in itens:
        c = db.get(Competencia, it.competencia_id)
        if c is None or c.coligada_id != coligada_id:
            raise RegraNegocio("Competência inválida no perfil do cargo")
        _, niveis = niveis_validos(db, coligada_id, c.escala_codigo)
        if it.nivel_esperado not in niveis:
            raise RegraNegocio(f"{c.nome}: nível {it.nivel_esperado} não existe na escala")
        if it.competencia_id in vistos:
            raise RegraNegocio(f"{c.nome} repetida no perfil do cargo")
        vistos.add(it.competencia_id)
    atuais = {p.competencia_id: p for p in db.scalars(select(CompetenciaCargo).where(CompetenciaCargo.cargo_id == cargo_id))}
    for it in itens:
        if it.competencia_id in atuais:
            atuais.pop(it.competencia_id).nivel_esperado = it.nivel_esperado
        else:
            db.add(CompetenciaCargo(cargo_id=cargo_id, competencia_id=it.competencia_id, nivel_esperado=it.nivel_esperado))
    for sobra in atuais.values():
        db.delete(sobra)
    db.flush()
    return list(db.scalars(select(CompetenciaCargo).where(CompetenciaCargo.cargo_id == cargo_id)))


# ---- proficiência ------------------------------------------------------------------------------

def proficiencia_atual(db: Session, funcionario_id: int, competencia_id: int, em: date | None = None) -> Proficiencia | None:
    em = em or date.today()
    p = db.scalar(select(Proficiencia).where(
        Proficiencia.funcionario_id == funcionario_id, Proficiencia.competencia_id == competencia_id,
        Proficiencia.status == "VALIDA").order_by(Proficiencia.validada_em.desc(), Proficiencia.id.desc()))
    if p is not None and p.validade is not None and p.validade < em:
        return None  # vencida: não comprova mais
    return p


def usuario_do_funcionario(db: Session, funcionario_id: int) -> int | None:
    return db.scalar(select(IdentidadeFuncionario.usuario_id).where(
        IdentidadeFuncionario.funcionario_id == funcionario_id, IdentidadeFuncionario.status == "VINCULADA"))


def _somar_meses(d: date, meses: int) -> date:
    from app.modules.folha.rh_comum import somar_meses
    return somar_meses(d, meses)


def gravar_proficiencia(db: Session, funcionario: Funcionario, c: Competencia, nivel: int, origem: str,
                        origem_id: int | None, metodo: str, avaliador_id: int, evidencias: str,
                        data_validacao: date) -> Proficiencia:
    if metodo not in METODOS:
        raise RegraNegocio("Método de avaliação inválido")
    if usuario_do_funcionario(db, funcionario.id) == avaliador_id:
        raise RegraNegocio("O colaborador não valida a própria competência")
    escala, niveis = niveis_validos(db, c.coligada_id, c.escala_codigo)
    if nivel not in niveis:
        raise RegraNegocio(f"Nível {nivel} não existe na escala vigente")
    if data_validacao > date.today():
        raise RegraNegocio("Data da avaliação no futuro")
    for anterior in db.scalars(select(Proficiencia).where(Proficiencia.funcionario_id == funcionario.id,
                                                          Proficiencia.competencia_id == c.id,
                                                          Proficiencia.status == "VALIDA")):
        anterior.status = "SUBSTITUIDA"
    p = Proficiencia(funcionario_id=funcionario.id, competencia_id=c.id, escala_id=escala.id, nivel=nivel,
                     origem=origem, origem_id=origem_id, metodo=metodo, avaliador_id=avaliador_id,
                     evidencias=texto(evidencias, "Evidências", 20), validada_em=agora(),
                     validade=_somar_meses(data_validacao, c.validade_meses) if c.validade_meses else None,
                     status="VALIDA")
    db.add(p)
    db.flush()
    if c.publicavel:
        publicar_evento(db, "competency_validated", "hr_proficiency", p.id, 1, coligada_id=c.coligada_id,
                        filial_id=funcionario.filial_id, ator=f"usuario:{avaliador_id}",
                        dados={"funcionario_id": funcionario.id, "competencia_id": c.id})
    return p


def revogar_proficiencia(db: Session, p: Proficiencia, motivo: str) -> Proficiencia:
    if p.status != "VALIDA":
        raise RegraNegocio("Só se revoga proficiência válida")
    p.status, p.motivo_revogacao = "REVOGADA", texto(motivo, "Motivo da revogação", 15)
    db.flush()
    return p


# ---- ciclos ------------------------------------------------------------------------------------

def salvar_ciclo(db: Session, coligada_id: int, dados) -> CicloDesenvolvimento:
    if dados.fim <= dados.inicio:
        raise RegraNegocio("Fim do ciclo deve ser posterior ao início")
    codigo = dados.codigo.strip().upper()
    if db.scalar(select(CicloDesenvolvimento.id).where(CicloDesenvolvimento.coligada_id == coligada_id,
                                                       CicloDesenvolvimento.codigo == codigo)):
        raise RegraNegocio(f"Já existe o ciclo {codigo}")
    c = CicloDesenvolvimento(coligada_id=coligada_id, codigo=codigo, nome=dados.nome.strip(), inicio=dados.inicio,
                             fim=dados.fim, status="ABERTO")
    db.add(c)
    db.flush()
    return c


def encerrar_ciclo(db: Session, c: CicloDesenvolvimento) -> CicloDesenvolvimento:
    abertos = db.scalar(select(func.count()).select_from(PlanoDesenvolvimento).where(
        PlanoDesenvolvimento.ciclo_id == c.id, PlanoDesenvolvimento.status.not_in(FINAIS)))
    if abertos:
        raise RegraNegocio(f"{abertos} PDI(s) do ciclo ainda abertos: conclua, replaneje ou cancele antes")
    c.status = "ENCERRADO"
    db.flush()
    return c


# ---- PDI: acesso -------------------------------------------------------------------------------

def papeis_no_pdi(db: Session, ctx, p: PlanoDesenvolvimento) -> set[str]:
    papeis = set()
    if ctx.usuario.admin or ctx.pode("RH_PDI", "ver_todos"):
        papeis.add("RH")
    if p.gestor_id == ctx.usuario.id:
        papeis.add("GESTOR")
    if usuario_do_funcionario(db, p.funcionario_id) == ctx.usuario.id:
        papeis.add("COLABORADOR")
    if any(a.responsavel_id == ctx.usuario.id for a in p.acoes):
        papeis.add("RESPONSAVEL")
    if ctx.pode("RH_PDI", "avaliar") and (p.status == EM_REVISAO
                                          or any(a.avaliador_id == ctx.usuario.id for a in p.avaliacoes)):
        papeis.add("AVALIADOR")
    return papeis


def pdi_visivel(db: Session, ctx, pdi_id: int) -> tuple[PlanoDesenvolvimento, set[str]]:
    """PDI é privado: RH (ver todos), gestor, o próprio colaborador, responsáveis por ações e o avaliador."""
    p = db.get(PlanoDesenvolvimento, pdi_id)
    if p is None or p.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "PDI não encontrado")
    papeis = papeis_no_pdi(db, ctx, p)
    if not papeis:
        raise HTTPException(404, "PDI não encontrado")  # não revela a existência
    return p, papeis


def exigir_papel(papeis: set[str], *aceitos: str, mensagem: str) -> None:
    if not papeis.intersection(aceitos):
        raise HTTPException(403, mensagem)


def registrar(db: Session, p: PlanoDesenvolvimento, ctx, acao: str, de: str | None = None,
              detalhe: str | None = None) -> None:
    db.add(EventoPDI(pdi_id=p.id, data=agora(), usuario_id=ctx.usuario.id if ctx else None, acao=acao,
                     de_status=de, para_status=p.status, detalhe=detalhe))


def avisar(db: Session, usuario_ids, titulo: str, mensagem: str, p: PlanoDesenvolvimento) -> None:
    from app.modules.workflow.notificacoes import notificar
    for uid in {u for u in usuario_ids if u}:
        notificar(db, uid, "RH", titulo, mensagem, link=f"/rh/pdi/{p.id}")


def _proximo_numero(db: Session, coligada_id: int) -> str:
    base = f"PDI-{date.today().year}-"
    ultimo = db.scalar(select(func.max(PlanoDesenvolvimento.numero)).where(
        PlanoDesenvolvimento.coligada_id == coligada_id, PlanoDesenvolvimento.numero.like(f"{base}%")))
    return f"{base}{(int(ultimo.rsplit('-', 1)[1]) + 1) if ultimo else 1:04d}"


# ---- PDI: dados --------------------------------------------------------------------------------

def _validar_dados(db: Session, ctx, dados, p: PlanoDesenvolvimento | None) -> tuple[Funcionario, Competencia, CicloDesenvolvimento]:
    f = db.get(Funcionario, dados.funcionario_id)
    if f is None or f.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Funcionário não encontrado nesta filial")
    if f.situacao != "ATIVO":
        raise RegraNegocio("Funcionário desligado não recebe PDI")
    gestor = db.get(Usuario, dados.gestor_id)
    if gestor is None or not gestor.ativo:
        raise RegraNegocio("Gestor deve ser usuário ativo")
    if usuario_do_funcionario(db, f.id) == gestor.id:
        raise RegraNegocio("O colaborador não pode ser o gestor do próprio PDI")
    ciclo = db.get(CicloDesenvolvimento, dados.ciclo_id)
    if ciclo is None or ciclo.coligada_id != ctx.coligada.id:
        raise RegraNegocio("Ciclo inválido")
    if ciclo.status != "ABERTO":
        raise RegraNegocio("Ciclo encerrado não recebe PDI")
    c = db.get(Competencia, dados.competencia_id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise RegraNegocio("Competência inválida")
    if c.status != "ATIVA" and (p is None or p.competencia_id != c.id):
        raise RegraNegocio("Competência inativa não recebe PDI novo")
    _, niveis = niveis_validos(db, ctx.coligada.id, c.escala_codigo)
    if dados.nivel_alvo not in niveis:
        raise RegraNegocio(f"Nível-alvo {dados.nivel_alvo} não existe na escala vigente")
    atual = proficiencia_atual(db, f.id, c.id)
    if atual is not None and dados.nivel_alvo <= atual.nivel:
        raise RegraNegocio(f"O nível comprovado já é {atual.nivel}: o alvo deve ser maior")
    if dados.fim < dados.inicio:
        raise RegraNegocio("Fim do PDI anterior ao início")
    if dados.inicio < ciclo.inicio or dados.fim > ciclo.fim:
        raise RegraNegocio(f"O PDI deve caber no ciclo ({ciclo.inicio:%d/%m/%Y} a {ciclo.fim:%d/%m/%Y})")
    duplicado = db.scalar(select(PlanoDesenvolvimento.numero).where(
        PlanoDesenvolvimento.funcionario_id == f.id, PlanoDesenvolvimento.competencia_id == c.id,
        PlanoDesenvolvimento.ciclo_id == ciclo.id, PlanoDesenvolvimento.status.not_in(FINAIS),
        PlanoDesenvolvimento.id != (p.id if p else 0)))
    if duplicado:
        raise RegraNegocio(f"Já há o {duplicado} aberto para esta competência neste ciclo")
    if dados.avaliacao_origem_id:
        from app.modules.folha.rh_models import AvaliacaoDesempenho
        a = db.get(AvaliacaoDesempenho, dados.avaliacao_origem_id)
        if a is None or a.funcionario_id != f.id:
            raise RegraNegocio("A avaliação de desempenho de origem é de outro funcionário")
        if a.status not in ("CONCLUIDA", "CIENTE"):
            raise RegraNegocio("A avaliação de desempenho de origem precisa estar concluída")
    if dados.requisito_id:
        r = db.get(RequisitoCompetencia, dados.requisito_id)
        if r is None or r.coligada_id != ctx.coligada.id or r.status != "ABERTO":
            raise RegraNegocio("Requisito de projeto inválido ou não está aberto")
        if r.competencia_id != c.id:
            raise RegraNegocio("O requisito do projeto é de outra competência")
    return f, c, ciclo


def _validar_acoes(db: Session, f: Funcionario, acoes: list, inicio: date, fim: date) -> None:
    from app.modules.folha.rh_models import Treinamento
    for a in acoes:
        if a.tipo not in TIPOS_ACAO:
            raise RegraNegocio("Tipo de ação inválido")
        texto(a.descricao, "Descrição da ação", 5)
        u = db.get(Usuario, a.responsavel_id)
        if u is None or not u.ativo:
            raise RegraNegocio("Toda ação precisa de responsável ativo")
        if not inicio <= a.prazo <= fim:
            raise RegraNegocio(f"Prazo da ação '{a.descricao[:40]}' fora do período do PDI")
        if a.treinamento_id:
            t = db.get(Treinamento, a.treinamento_id)
            if t is None or t.filial_id != f.filial_id:
                raise RegraNegocio("Treinamento da ação inválido para a filial do funcionário")
            if t.status == "CANCELADO":
                raise RegraNegocio("Treinamento cancelado não pode compor o PDI")
        elif a.tipo == "CURSO" and a.obrigatoria:
            pass  # curso externo: a evidência será o certificado anexado


def gestor_sugerido(db: Session, coligada_id: int, funcionario_id: int) -> dict | None:
    """Chefe da área do funcionário no organograma (substituto na falta; sobe quando o chefe é ele mesmo)."""
    from app.modules.corporativo.service import gestor_da_area
    return gestor_da_area(db, coligada_id, funcionario_id=funcionario_id)


def _gestor_ou_organograma(db: Session, ctx, dados) -> None:
    if dados.gestor_id:
        return
    g = gestor_sugerido(db, ctx.coligada.id, dados.funcionario_id)
    if g is None:
        raise RegraNegocio("O funcionário não tem gestor no organograma: informe o gestor do PDI "
                           "(ou cadastre o chefe da área em Organograma)")
    dados.gestor_id = g["usuario_id"]


def criar_pdi(db: Session, ctx, dados, origem: str | None = None) -> PlanoDesenvolvimento:
    _gestor_ou_organograma(db, ctx, dados)
    f, c, ciclo = _validar_dados(db, ctx, dados, None)
    _validar_acoes(db, f, dados.acoes, dados.inicio, dados.fim)
    atual = proficiencia_atual(db, f.id, c.id)
    p = PlanoDesenvolvimento(
        coligada_id=ctx.coligada.id, filial_id=f.filial_id, numero=_proximo_numero(db, ctx.coligada.id),
        funcionario_id=f.id, gestor_id=dados.gestor_id, ciclo_id=ciclo.id, competencia_id=c.id,
        avaliacao_origem_id=dados.avaliacao_origem_id, requisito_id=dados.requisito_id,
        nivel_atual=atual.nivel if atual else None, nivel_alvo=dados.nivel_alvo,
        objetivo=texto(dados.objetivo, "Objetivo", 10), indicador=texto(dados.indicador, "Indicador de sucesso", 10),
        inicio=dados.inicio, fim=dados.fim, status=RASCUNHO,
        origem=origem or ("RH" if ctx.usuario.admin or ctx.pode("RH_PDI", "ver_todos") else "GESTOR"))
    for a in dados.acoes:
        p.acoes.append(AcaoPDI(**a.model_dump(), status="PENDENTE", historico=[]))
    db.add(p)
    db.flush()
    registrar(db, p, ctx, "CRIAR", detalhe={"COLABORADOR": "Proposta do próprio colaborador",
                                             "LOTE": "Gerado em lote pelo RH"}.get(p.origem))
    return p


def atualizar_pdi(db: Session, ctx, p: PlanoDesenvolvimento, dados) -> PlanoDesenvolvimento:
    conferir_versao(p, dados.versao)
    if p.status not in EDITAVEIS:
        raise RegraNegocio("PDI pactuado não é editado: reabra o pacto (nova revisão) para alterar")
    if dados.funcionario_id != p.funcionario_id:
        raise RegraNegocio("O colaborador do PDI não muda: cancele e crie outro")
    if not dados.gestor_id:
        dados.gestor_id = p.gestor_id
    f, c, ciclo = _validar_dados(db, ctx, dados, p)
    _validar_acoes(db, f, dados.acoes, dados.inicio, dados.fim)
    p.gestor_id, p.ciclo_id, p.competencia_id = dados.gestor_id, ciclo.id, c.id
    p.avaliacao_origem_id, p.requisito_id, p.nivel_alvo = dados.avaliacao_origem_id, dados.requisito_id, dados.nivel_alvo
    p.objetivo, p.indicador = texto(dados.objetivo, "Objetivo", 10), texto(dados.indicador, "Indicador de sucesso", 10)
    p.inicio, p.fim = dados.inicio, dados.fim
    atual = proficiencia_atual(db, f.id, c.id)
    p.nivel_atual = atual.nivel if atual else None
    existentes = {a.id: a for a in p.acoes}
    for a in dados.acoes:
        campos = a.model_dump(exclude={"id"})
        if a.id and a.id in existentes:
            acao = existentes.pop(a.id)
            for k, v in campos.items():
                setattr(acao, k, v)
        else:
            p.acoes.append(AcaoPDI(**campos, status="PENDENTE", historico=[]))
    for sobra in existentes.values():
        p.acoes.remove(sobra)  # antes do pacto a ação ainda é proposta, sem evidência
    if p.status == PROPOSTO:  # mudou o proposto: o colaborador precisa dar ciência de novo
        p.pacto_colaborador_em = None
    tocar(p)
    db.flush()
    registrar(db, p, ctx, "ALTERAR")
    return p


# ---- PDI: transições ---------------------------------------------------------------------------

def _transicao(db: Session, ctx, p: PlanoDesenvolvimento, versao: int | None, de: tuple[str, ...], para: str,
               acao: str, detalhe: str | None = None) -> str:
    conferir_versao(p, versao)
    if p.status not in de:
        nomes = ", ".join(s.lower().replace("_", " ") for s in de)
        raise RegraNegocio(f"Ação '{acao.lower()}' só vale para PDI {nomes} (está {p.status.lower().replace('_', ' ')})")
    anterior = p.status
    p.status = para
    db.flush()
    registrar(db, p, ctx, acao, anterior, detalhe)
    return anterior


def propor(db: Session, ctx, p: PlanoDesenvolvimento, versao: int | None) -> PlanoDesenvolvimento:
    if not p.acoes:
        raise RegraNegocio("Proponha o PDI com ao menos uma ação de desenvolvimento")
    ciclo = db.get(CicloDesenvolvimento, p.ciclo_id)
    if ciclo.status != "ABERTO":
        raise RegraNegocio("Ciclo encerrado")
    _transicao(db, ctx, p, versao, (RASCUNHO,), PROPOSTO, "PROPOR")
    avisar(db, [p.gestor_id, usuario_do_funcionario(db, p.funcionario_id)], f"{p.numero} proposto",
           "Revise e registre o pacto do PDI.", p)
    return p


def pactuar(db: Session, ctx, p: PlanoDesenvolvimento, papeis: set[str], versao: int | None,
            justificativa: str | None = None) -> PlanoDesenvolvimento:
    """Pacto exige as duas partes: gestor (ou RH) e colaborador. Cada um registra a sua parte; colaborador sem
    acesso ao sistema tem a ciência presencial registrada pelo RH, com justificativa."""
    conferir_versao(p, versao)
    if p.status != PROPOSTO:
        raise RegraNegocio("Só se pactua PDI proposto")
    if any(not a.responsavel_id or not a.prazo for a in p.acoes):
        raise RegraNegocio("Todas as ações precisam de responsável e prazo")
    eh_gestor, eh_colab = "GESTOR" in papeis, "COLABORADOR" in papeis
    eh_rh = "RH" in papeis and ctx.pode("RH_PDI", "pactuar")
    if not (eh_gestor or eh_rh or eh_colab):
        raise HTTPException(403, "Só o gestor, o colaborador ou o RH com permissão de pactuar registram o pacto")
    fez = False
    if eh_colab and p.pacto_colaborador_em is None:
        p.pacto_colaborador_em = agora()
        registrar(db, p, ctx, "CIENCIA_COLABORADOR")
        fez = True
    if (eh_gestor or eh_rh) and p.pacto_gestor_id is None:
        p.pacto_gestor_id = ctx.usuario.id
        registrar(db, p, ctx, "PACTO_GESTOR")
        fez = True
    if (eh_rh and p.pacto_colaborador_em is None and (justificativa or "").strip()
            and usuario_do_funcionario(db, p.funcionario_id) is None):
        p.pacto_colaborador_em = agora()
        registrar(db, p, ctx, "CIENCIA_PRESENCIAL", detalhe=texto(justificativa, "Registro da ciência presencial", 15))
        fez = True
    if not fez:
        falta = "a ciência do colaborador" if p.pacto_colaborador_em is None else "o pacto do gestor"
        raise RegraNegocio(f"Sua parte do pacto já está registrada; falta {falta}")
    tocar(p)
    db.flush()
    if p.pacto_gestor_id and p.pacto_colaborador_em:
        p.pactuado_em = agora()
        _transicao(db, ctx, p, None, (PROPOSTO,), PACTUADO, "PACTUAR")
        responsaveis = [a.responsavel_id for a in p.acoes]
        avisar(db, [p.gestor_id, usuario_do_funcionario(db, p.funcionario_id), *responsaveis],
               f"{p.numero} pactuado", "O plano foi acordado: as ações já têm responsável e prazo.", p)
    return p


def reabrir_pacto(db: Session, ctx, p: PlanoDesenvolvimento, versao: int | None, motivo: str) -> PlanoDesenvolvimento:
    """Mudança após o pacto: volta a proposto em nova revisão (o histórico guarda o pacto anterior)."""
    motivo = texto(motivo, "Motivo da reabertura", 15)
    _transicao(db, ctx, p, versao, (PACTUADO, EM_ANDAMENTO, SUSPENSO), PROPOSTO, "REABRIR_PACTO", motivo)
    p.revisao += 1
    p.pactuado_em, p.pacto_gestor_id, p.pacto_colaborador_em, p.motivo = None, None, None, motivo
    db.flush()
    return p


def iniciar(db: Session, ctx, p: PlanoDesenvolvimento, versao: int | None) -> PlanoDesenvolvimento:
    ciclo = db.get(CicloDesenvolvimento, p.ciclo_id)
    hoje = date.today()
    if ciclo.status != "ABERTO" or not ciclo.inicio <= hoje <= ciclo.fim:
        raise RegraNegocio("O ciclo não está vigente hoje")
    if not any(a.status == "PENDENTE" for a in p.acoes):
        raise RegraNegocio("Não há ação pendente para iniciar")
    _transicao(db, ctx, p, versao, (PACTUADO,), EM_ANDAMENTO, "INICIAR")
    return p


def suspender(db: Session, ctx, p: PlanoDesenvolvimento, versao: int | None, motivo: str) -> PlanoDesenvolvimento:
    motivo = texto(motivo, "Motivo da suspensão", 15)
    anterior = _transicao(db, ctx, p, versao, (PACTUADO, EM_ANDAMENTO), SUSPENSO, "SUSPENDER", motivo)
    p.suspenso_status, p.motivo = anterior, motivo
    db.flush()
    return p


def retomar(db: Session, ctx, p: PlanoDesenvolvimento, versao: int | None) -> PlanoDesenvolvimento:
    _transicao(db, ctx, p, versao, (SUSPENSO,), p.suspenso_status or EM_ANDAMENTO, "RETOMAR")
    p.suspenso_status = None
    db.flush()
    return p


def cancelar(db: Session, ctx, p: PlanoDesenvolvimento, versao: int | None, motivo: str) -> PlanoDesenvolvimento:
    motivo = texto(motivo, "Motivo do cancelamento", 15)
    _transicao(db, ctx, p, versao, (RASCUNHO, PROPOSTO, PACTUADO, EM_ANDAMENTO, SUSPENSO, EM_REVISAO), CANCELADO,
               "CANCELAR", motivo)
    p.motivo = motivo
    db.flush()
    return p


# ---- PDI: execução -----------------------------------------------------------------------------

def _acao(p: PlanoDesenvolvimento, acao_id: int) -> AcaoPDI:
    a = next((a for a in p.acoes if a.id == acao_id), None)
    if a is None:
        raise HTTPException(404, "Ação não pertence a este PDI")
    return a


def evidencia_de_treinamento(db: Session, p: PlanoDesenvolvimento, a: AcaoPDI) -> str:
    """Curso concluído vira evidência textual da ação. Não muda nível nenhum."""
    from app.modules.folha.rh_models import ResultadoTreinamento, Treinamento
    t = db.get(Treinamento, a.treinamento_id)
    if t.status != "CONCLUIDO":
        raise RegraNegocio(f"O treinamento '{t.curso}' ainda não foi concluído pelo RH")
    r = db.scalar(select(ResultadoTreinamento).where(ResultadoTreinamento.treinamento_id == t.id,
                                                     ResultadoTreinamento.funcionario_id == p.funcionario_id))
    if r is None:
        raise RegraNegocio(f"O colaborador não participou do treinamento '{t.curso}'")
    if r.resultado != "APROVADO":
        raise RegraNegocio(f"Reprovado no treinamento '{t.curso}' (frequência {r.frequencia}%): a ação não conclui")
    nota = f", nota {r.nota}" if r.nota is not None else ""
    return f"Treinamento '{t.curso}' concluído em {t.data_fim:%d/%m/%Y}: aprovado, frequência {r.frequencia}%{nota}."


def concluir_acao(db: Session, ctx, p: PlanoDesenvolvimento, papeis: set[str], acao_id: int, dados) -> AcaoPDI:
    conferir_versao(p, dados.versao)
    if p.status != EM_ANDAMENTO:
        raise RegraNegocio("Ações só são registradas com o PDI em andamento")
    a = _acao(p, acao_id)
    if not ({"RH", "GESTOR", "COLABORADOR"} & papeis or a.responsavel_id == ctx.usuario.id):
        raise HTTPException(403, "Só o colaborador, o gestor, o RH ou o responsável pela ação")
    if a.status != "PENDENTE":
        raise RegraNegocio("Ação já encerrada: corrija a evidência em vez de concluir de novo")
    if dados.conclusao > date.today():
        raise RegraNegocio("Data de conclusão no futuro")
    if dados.conclusao < p.inicio:
        raise RegraNegocio("Conclusão anterior ao início do PDI")
    partes = []
    if a.treinamento_id:
        partes.append(evidencia_de_treinamento(db, p, a))
    if (dados.evidencia or "").strip():
        partes.append(dados.evidencia.strip())
    evidencia = " ".join(partes)
    tem_anexo = db.scalar(select(func.count()).select_from(DocumentoPDI).where(DocumentoPDI.acao_id == a.id))
    if len(evidencia) < 15 and not tem_anexo:
        raise RegraNegocio("Registre a evidência (texto de ao menos 15 caracteres ou arquivo anexado à ação)")
    a.status, a.conclusao, a.evidencia = "CONCLUIDA", dados.conclusao, evidencia
    a.historico = [*a.historico, {"em": agora().isoformat(timespec="seconds"), "por": ctx.usuario.id,
                                  "acao": "CONCLUIR"}]
    tocar(p)
    db.flush()
    registrar(db, p, ctx, "CONCLUIR_ACAO", detalhe=f"Ação {a.id}: {a.descricao[:80]}")
    return a


def corrigir_evidencia(db: Session, ctx, p: PlanoDesenvolvimento, papeis: set[str], acao_id: int, dados) -> AcaoPDI:
    conferir_versao(p, dados.versao)
    if p.status not in (EM_ANDAMENTO, EM_REVISAO):
        raise RegraNegocio("Evidência só é corrigida com o PDI em andamento ou em revisão")
    exigir_papel(papeis, "RH", "GESTOR", "COLABORADOR", mensagem="Sem acesso à correção desta evidência")
    a = _acao(p, acao_id)
    if a.status != "CONCLUIDA":
        raise RegraNegocio("Só se corrige a evidência de ação concluída")
    motivo = texto(dados.motivo, "Motivo da correção", 10)
    a.historico = [*a.historico, {"em": agora().isoformat(timespec="seconds"), "por": ctx.usuario.id,
                                  "acao": "CORRIGIR", "anterior": a.evidencia, "motivo": motivo}]
    a.evidencia = texto(dados.evidencia, "Evidência", 15)
    tocar(p)
    db.flush()
    registrar(db, p, ctx, "CORRIGIR_EVIDENCIA", detalhe=motivo)
    return a


def cancelar_acao(db: Session, ctx, p: PlanoDesenvolvimento, papeis: set[str], acao_id: int, versao: int | None,
                  motivo: str) -> AcaoPDI:
    conferir_versao(p, versao)
    exigir_papel(papeis, "RH", "GESTOR", mensagem="Só o gestor ou o RH cancelam ação")
    if p.status not in (EM_ANDAMENTO, PACTUADO):
        raise RegraNegocio("Ação só é cancelada com o PDI pactuado ou em andamento")
    a = _acao(p, acao_id)
    if a.status != "PENDENTE":
        raise RegraNegocio("Ação já encerrada")
    motivo = texto(motivo, "Motivo", 15)
    a.status = "CANCELADA"
    a.historico = [*a.historico, {"em": agora().isoformat(timespec="seconds"), "por": ctx.usuario.id,
                                  "acao": "CANCELAR", "motivo": motivo}]
    tocar(p)
    db.flush()
    registrar(db, p, ctx, "CANCELAR_ACAO", detalhe=motivo)
    return a


def checkin(db: Session, ctx, p: PlanoDesenvolvimento, papeis: set[str], dados) -> CheckinPDI:
    exigir_papel(papeis, "RH", "GESTOR", "COLABORADOR", mensagem="Check-in é do gestor, do colaborador ou do RH")
    if p.status not in (EM_ANDAMENTO, EM_REVISAO, PACTUADO):
        raise RegraNegocio("Check-in só com o PDI pactuado, em andamento ou em revisão")
    if dados.data > date.today():
        raise RegraNegocio("Check-in com data futura")
    if dados.data < p.inicio:
        raise RegraNegocio("Check-in anterior ao início do PDI")
    c = CheckinPDI(data=dados.data, participantes=texto(dados.participantes, "Participantes", 3),
                   feedback=texto(dados.feedback, "Feedback", 10),
                   proximos_passos=texto(dados.proximos_passos, "Próximos passos", 5),
                   autor_id=ctx.usuario.id, registrado_em=agora())
    p.checkins.append(c)
    tocar(p)
    db.flush()
    registrar(db, p, ctx, "CHECKIN")
    return c


def anexar(db: Session, ctx, p: PlanoDesenvolvimento, papeis: set[str], nome: str, tipo: str, conteudo: bytes,
           acao_id: int | None) -> DocumentoPDI:
    exigir_papel(papeis, "RH", "GESTOR", "COLABORADOR", "RESPONSAVEL", mensagem="Sem acesso aos documentos do PDI")
    if p.status in FINAIS:
        raise RegraNegocio("PDI encerrado não recebe documentos")
    if not nome.lower().endswith(EXTENSOES):
        raise RegraNegocio(f"Formato não aceito. Use: {', '.join(EXTENSOES)}")
    if not conteudo:
        raise RegraNegocio("Arquivo vazio")
    if len(conteudo) > LIMITE_ARQUIVO:
        raise RegraNegocio("Arquivo acima de 10 MB")
    if acao_id is not None:
        _acao(p, acao_id)
    d = DocumentoPDI(pdi_id=p.id, acao_id=acao_id, nome=nome[:200], tipo_mime=tipo or "application/octet-stream",
                     tamanho=len(conteudo), sha256=hashlib.sha256(conteudo).hexdigest(), conteudo=conteudo,
                     enviado_por_id=ctx.usuario.id, enviado_em=agora())
    db.add(d)
    db.flush()
    registrar(db, p, ctx, "ANEXAR", detalhe=f"{d.nome} (sha256 {d.sha256[:12]}…)")
    return d


# ---- PDI: avaliação e fechamento ----------------------------------------------------------------

def solicitar_avaliacao(db: Session, ctx, p: PlanoDesenvolvimento, papeis: set[str], versao: int | None) -> PlanoDesenvolvimento:
    exigir_papel(papeis, "RH", "GESTOR", "COLABORADOR", mensagem="Só o colaborador, o gestor ou o RH")
    pendentes = [a for a in p.acoes if a.obrigatoria and a.status == "PENDENTE"]
    if pendentes:
        raise RegraNegocio(f"{len(pendentes)} ação(ões) obrigatória(s) pendente(s): conclua ou cancele antes")
    if not any(a.status == "CONCLUIDA" for a in p.acoes):
        raise RegraNegocio("Nenhuma ação concluída: não há evidência para avaliar")
    _transicao(db, ctx, p, versao, (EM_ANDAMENTO,), EM_REVISAO, "SOLICITAR_AVALIACAO")
    from app.modules.engenharia.regras import usuarios_com
    avaliadores = [u.id for u in usuarios_com(db, p.coligada_id, "RH_PDI", "avaliar")]
    avisar(db, [p.gestor_id, *avaliadores], f"{p.numero} aguarda avaliação",
           "Avalie a competência com método e evidência (a conclusão das ações não basta).", p)
    return p


def devolver(db: Session, ctx, p: PlanoDesenvolvimento, versao: int | None, motivo: str) -> PlanoDesenvolvimento:
    motivo = texto(motivo, "Motivo da devolução", 15)
    _transicao(db, ctx, p, versao, (EM_REVISAO,), EM_ANDAMENTO, "DEVOLVER", motivo)
    p.motivo = motivo
    db.flush()
    return p


def avaliar(db: Session, ctx, p: PlanoDesenvolvimento, dados) -> PlanoDesenvolvimento:
    """Avaliação independente. Atingiu o alvo: conclui e grava a proficiência. Não atingiu: fica em revisão
    para o gestor/RH replanejar (o nível observado, se maior que o atual, já é comprovado)."""
    conferir_versao(p, dados.versao)
    if p.status != EM_REVISAO:
        raise RegraNegocio("Só se avalia PDI em revisão")
    if not ctx.pode("RH_PDI", "avaliar"):
        raise HTTPException(403, "Avaliador não habilitado (permissão 'avaliar' do PDI)")
    if usuario_do_funcionario(db, p.funcionario_id) == ctx.usuario.id:
        raise HTTPException(403, "O colaborador não avalia o próprio PDI")
    if dados.metodo not in METODOS:
        raise RegraNegocio("Método de avaliação inválido")
    if dados.data < p.inicio or dados.data > date.today():
        raise RegraNegocio("Data da avaliação fora do período do PDI ou no futuro")
    evidencias = texto(dados.evidencias, "Evidências da avaliação", 20)
    c = db.get(Competencia, p.competencia_id)
    _, niveis = niveis_validos(db, p.coligada_id, c.escala_codigo)
    if dados.nivel_observado not in niveis:
        raise RegraNegocio(f"Nível {dados.nivel_observado} não existe na escala vigente")
    atingiu = dados.nivel_observado >= p.nivel_alvo
    av = AvaliacaoCompetencia(metodo=dados.metodo, avaliador_id=ctx.usuario.id, nivel_observado=dados.nivel_observado,
                              resultado="ATINGIU" if atingiu else "NAO_ATINGIU", evidencias=evidencias,
                              data=dados.data, registrada_em=agora())
    p.avaliacoes.append(av)
    db.flush()
    f = db.get(Funcionario, p.funcionario_id)
    atual = proficiencia_atual(db, f.id, c.id)
    if atual is None or dados.nivel_observado > atual.nivel:
        prof = gravar_proficiencia(db, f, c, dados.nivel_observado, "PDI", p.id, dados.metodo, ctx.usuario.id,
                                   evidencias, dados.data)
        p.proficiencia_id = prof.id
    tocar(p)
    db.flush()
    registrar(db, p, ctx, "AVALIAR", detalhe=f"{dados.metodo}: nível {dados.nivel_observado} "
                                            f"({'atingiu' if atingiu else 'não atingiu'} o alvo {p.nivel_alvo})")
    if atingiu:
        p.concluido_em = agora()
        _transicao(db, ctx, p, None, (EM_REVISAO,), CONCLUIDO, "CONCLUIR")
        avisar(db, [p.gestor_id, usuario_do_funcionario(db, p.funcionario_id)], f"{p.numero} concluído",
               "Competência comprovada por avaliação.", p)
        if p.requisito_id:
            atualizar_requisito(db, db.get(RequisitoCompetencia, p.requisito_id))
    return p


def replanejar(db: Session, ctx, p: PlanoDesenvolvimento, papeis: set[str], dados) -> PlanoDesenvolvimento:
    """Lacuna remanescente: o PDI atual fica REPLANEJADO e nasce outro em rascunho com as ações pendentes."""
    exigir_papel(papeis, "RH", "GESTOR", mensagem="Só o gestor ou o RH replanejam")
    motivo = texto(dados.motivo, "Lacuna remanescente / motivo", 15)
    ciclo = db.get(CicloDesenvolvimento, dados.ciclo_id or p.ciclo_id)
    if ciclo is None or ciclo.coligada_id != p.coligada_id or ciclo.status != "ABERTO":
        raise RegraNegocio("Escolha um ciclo aberto para o novo plano")
    if dados.novo_fim < date.today() or dados.novo_fim > ciclo.fim:
        raise RegraNegocio("Novo prazo deve ser futuro e caber no ciclo")
    _transicao(db, ctx, p, dados.versao, (EM_REVISAO, EM_ANDAMENTO, SUSPENSO), REPLANEJADO, "REPLANEJAR", motivo)
    p.motivo = motivo
    inicio = max(date.today(), ciclo.inicio)
    atual = proficiencia_atual(db, p.funcionario_id, p.competencia_id)
    novo = PlanoDesenvolvimento(
        coligada_id=p.coligada_id, filial_id=p.filial_id, numero=_proximo_numero(db, p.coligada_id),
        funcionario_id=p.funcionario_id, gestor_id=p.gestor_id, ciclo_id=ciclo.id, competencia_id=p.competencia_id,
        avaliacao_origem_id=p.avaliacao_origem_id, requisito_id=p.requisito_id,
        nivel_atual=atual.nivel if atual else None,
        nivel_alvo=p.nivel_alvo, objetivo=p.objetivo, indicador=p.indicador, inicio=inicio, fim=dados.novo_fim,
        status=RASCUNHO, replanejado_de_id=p.id)
    for a in p.acoes:
        if a.status == "PENDENTE" or (a.status == "CONCLUIDA" and a.tipo != "CURSO"):
            novo.acoes.append(AcaoPDI(tipo=a.tipo, descricao=a.descricao, responsavel_id=a.responsavel_id,
                                      prazo=min(max(a.prazo, inicio), dados.novo_fim), treinamento_id=a.treinamento_id,
                                      obrigatoria=a.obrigatoria, status="PENDENTE", historico=[]))
    db.add(novo)
    db.flush()
    registrar(db, novo, ctx, "CRIAR", detalhe=f"Replanejamento do {p.numero}: {motivo}")
    return novo


# ---- F01: requisitos dos projetos e elegibilidade ----------------------------------------------

def criar_requisito(db: Session, ctx, dados) -> RequisitoCompetencia:
    from app.modules.projetos.models import Projeto
    prj = db.get(Projeto, dados.projeto_id)
    if prj is None or prj.coligada_id != ctx.coligada.id:
        raise RegraNegocio("Projeto inválido")
    if prj.status in ("ENCERRADO", "CANCELADO"):
        raise RegraNegocio("Projeto encerrado ou cancelado não pede competência")
    c = db.get(Competencia, dados.competencia_id)
    if c is None or c.coligada_id != ctx.coligada.id or c.status != "ATIVA":
        raise RegraNegocio("Competência inválida ou inativa")
    if not c.publicavel:
        raise RegraNegocio("Esta competência não é publicável a projetos (confidencial do RH)")
    _, niveis = niveis_validos(db, ctx.coligada.id, c.escala_codigo)
    if dados.nivel_minimo not in niveis:
        raise RegraNegocio("Nível mínimo fora da escala")
    if dados.periodo_fim < dados.periodo_inicio:
        raise RegraNegocio("Fim do período anterior ao início")
    if dados.quantidade < 1:
        raise RegraNegocio("Quantidade mínima é 1")
    r = RequisitoCompetencia(coligada_id=ctx.coligada.id, projeto_id=prj.id, competencia_id=c.id,
                             nivel_minimo=dados.nivel_minimo, quantidade=dados.quantidade,
                             periodo_inicio=dados.periodo_inicio, periodo_fim=dados.periodo_fim,
                             solicitante_id=ctx.usuario.id, justificativa=texto(dados.justificativa, "Justificativa", 10),
                             status="ABERTO", correlation_id=novo_id())
    db.add(r)
    db.flush()
    publicar_evento(db, "project_skill_requirement", "hr_skill_requirement", r.id, 1, coligada_id=ctx.coligada.id,
                    filial_id=prj.filial_id, ator=f"usuario:{ctx.usuario.id}", correlation_id=r.correlation_id,
                    dados={"projeto_id": prj.id, "competencia_id": c.id, "nivel_minimo": r.nivel_minimo,
                           "quantidade": r.quantidade})
    from app.modules.engenharia.regras import usuarios_com
    from app.modules.workflow.notificacoes import notificar
    for u in usuarios_com(db, ctx.coligada.id, "RH_PDI", "incluir"):
        notificar(db, u.id, "RH", f"Projeto {prj.codigo} pede {c.nome}"[:150],
                  f"{r.quantidade} pessoa(s) com nível {r.nivel_minimo}+ de {r.periodo_inicio:%d/%m} a {r.periodo_fim:%d/%m}.",
                  link="/rh/requisitos-projetos")
    return r


def elegibilidade(db: Session, r: RequisitoCompetencia) -> dict:
    """Só sim/não por pessoa elegível — sem nível, nota, avaliação ou feedback (dado do RH)."""
    elegiveis = []
    for prof in db.scalars(select(Proficiencia).where(Proficiencia.competencia_id == r.competencia_id,
                                                      Proficiencia.status == "VALIDA",
                                                      Proficiencia.nivel >= r.nivel_minimo)):
        if prof.validade is not None and prof.validade < r.periodo_inicio:
            continue
        f = db.get(Funcionario, prof.funcionario_id)
        if f is None or f.situacao != "ATIVO":
            continue
        elegiveis.append({"funcionario_id": f.id, "nome": f.nome, "cargo": f.cargo.descricao if f.cargo else None,
                          "elegivel": True})
    em_desenvolvimento = db.scalar(select(func.count()).select_from(PlanoDesenvolvimento).where(
        PlanoDesenvolvimento.requisito_id == r.id, PlanoDesenvolvimento.status.not_in(FINAIS))) or 0
    elegiveis.sort(key=lambda e: e["nome"])
    return {"requisito_id": r.id, "quantidade": r.quantidade, "elegiveis": elegiveis,
            "lacuna": max(0, r.quantidade - len(elegiveis)), "em_desenvolvimento": em_desenvolvimento}


def atualizar_requisito(db: Session, r: RequisitoCompetencia) -> RequisitoCompetencia:
    if r.status == "ABERTO" and elegibilidade(db, r)["lacuna"] == 0:
        r.status = "ATENDIDO"
        publicar_evento(db, "skill_requirement_fulfilled", "hr_skill_requirement", r.id, 2,
                        coligada_id=r.coligada_id, correlation_id=r.correlation_id,
                        dados={"projeto_id": r.projeto_id, "competencia_id": r.competencia_id})
        db.flush()
    return r


def cancelar_requisito(db: Session, r: RequisitoCompetencia, motivo: str) -> RequisitoCompetencia:
    if r.status != "ABERTO":
        raise RegraNegocio("Só se cancela requisito aberto")
    texto(motivo, "Motivo", 10)
    r.status = "CANCELADO"
    db.flush()
    return r


# ---- painel e lacunas --------------------------------------------------------------------------

def lacunas(db: Session, coligada_id: int, filiais: list[int]) -> list[dict]:
    """Perfil do cargo × proficiência comprovada, por funcionário ativo (visão do RH)."""
    perfis: dict[int, list[CompetenciaCargo]] = {}
    for pc in db.scalars(select(CompetenciaCargo)):
        perfis.setdefault(pc.cargo_id, []).append(pc)
    saida = []
    for f in db.scalars(select(Funcionario).where(Funcionario.filial_id.in_(filiais), Funcionario.situacao == "ATIVO")
                        .order_by(Funcionario.nome)):
        for pc in perfis.get(f.cargo_id, []):
            c = db.get(Competencia, pc.competencia_id)
            if c is None or c.coligada_id != coligada_id or c.status != "ATIVA":
                continue
            atual = proficiencia_atual(db, f.id, c.id)
            nivel = atual.nivel if atual else 0
            if nivel < pc.nivel_esperado:
                tem_pdi = db.scalar(select(PlanoDesenvolvimento.numero).where(
                    PlanoDesenvolvimento.funcionario_id == f.id, PlanoDesenvolvimento.competencia_id == c.id,
                    PlanoDesenvolvimento.status.not_in(FINAIS)))
                saida.append({"funcionario_id": f.id, "funcionario": f.nome, "cargo": f.cargo.descricao,
                              "competencia_id": c.id, "competencia": c.nome, "nivel_comprovado": nivel,
                              "nivel_esperado": pc.nivel_esperado, "pdi": tem_pdi})
    return saida


def painel(db: Session, coligada_id: int, filiais: list[int]) -> dict:
    hoje = date.today()
    pdis = list(db.scalars(select(PlanoDesenvolvimento).where(PlanoDesenvolvimento.coligada_id == coligada_id,
                                                              PlanoDesenvolvimento.filial_id.in_(filiais))))
    por_status: dict[str, int] = {}
    for p in pdis:
        por_status[p.status] = por_status.get(p.status, 0) + 1
    atrasados = [p for p in pdis if p.status not in FINAIS and p.fim < hoje]
    acoes_vencidas = sum(1 for p in pdis if p.status in (EM_ANDAMENTO, PACTUADO)
                         for a in p.acoes if a.status == "PENDENTE" and a.prazo < hoje)
    concluidos = [p for p in pdis if p.status == CONCLUIDO]
    encerrados = [p for p in pdis if p.status in (CONCLUIDO, REPLANEJADO)]
    return {"por_status": por_status, "total": len(pdis), "atrasados": len(atrasados), "acoes_vencidas": acoes_vencidas,
            "taxa_conclusao": round(100 * len(concluidos) / len(encerrados), 1) if encerrados else None,
            "aguardando_avaliacao": por_status.get(EM_REVISAO, 0),
            "lacunas": len(lacunas(db, coligada_id, filiais)),
            "requisitos_abertos": db.scalar(select(func.count()).select_from(RequisitoCompetencia).where(
                RequisitoCompetencia.coligada_id == coligada_id, RequisitoCompetencia.status == "ABERTO")) or 0}


# ---- PDI: proposta do colaborador, devolução da proposta e geração em lote -----------------------------

def funcionario_do_usuario(db: Session, usuario_id: int) -> Funcionario | None:
    from app.modules.folha.models import IdentidadeFuncionario
    fid = db.scalar(select(IdentidadeFuncionario.funcionario_id).where(
        IdentidadeFuncionario.usuario_id == usuario_id, IdentidadeFuncionario.status == "VINCULADA"))
    return db.get(Funcionario, fid) if fid else None


def opcoes_meu_pdi(db: Session, ctx) -> dict:
    """O que o colaborador precisa para propor o próprio PDI: vínculo, gestor da área, ciclos e competências."""
    f = funcionario_do_usuario(db, ctx.usuario.id)
    if f is None:
        return {"vinculado": False, "gestor": None, "ciclos": [], "competencias": []}
    ciclos = [{"id": c.id, "nome": c.nome, "inicio": c.inicio, "fim": c.fim} for c in db.scalars(
        select(CicloDesenvolvimento).where(CicloDesenvolvimento.coligada_id == ctx.coligada.id,
                                           CicloDesenvolvimento.status == "ABERTO").order_by(CicloDesenvolvimento.inicio))]
    comps = []
    for c in db.scalars(select(Competencia).where(Competencia.coligada_id == ctx.coligada.id,
                                                  Competencia.status == "ATIVA").order_by(Competencia.nome)):
        try:
            _, niveis = niveis_validos(db, ctx.coligada.id, c.escala_codigo)
        except RegraNegocio:
            continue
        atual = proficiencia_atual(db, f.id, c.id)
        comps.append({"id": c.id, "nome": c.nome, "categoria": c.categoria, "niveis": sorted(niveis),
                      "nivel_atual": atual.nivel if atual else None})
    return {"vinculado": True, "funcionario": {"id": f.id, "nome": f.nome},
            "gestor": gestor_sugerido(db, ctx.coligada.id, f.id), "ciclos": ciclos, "competencias": comps}


def criar_meu_pdi(db: Session, ctx, dados) -> PlanoDesenvolvimento:
    """O colaborador propõe o próprio PDI (rascunho). O gestor é o chefe da área no organograma; ele revisa,
    ajusta ou devolve, e o plano só vale depois do pacto das duas partes."""
    from app.modules.desenvolvimento.schemas import PDIIn
    f = funcionario_do_usuario(db, ctx.usuario.id)
    if f is None:
        raise RegraNegocio("Seu usuário não está ligado a um cadastro de funcionário: peça ao RH o vínculo")
    g = gestor_sugerido(db, ctx.coligada.id, f.id)
    if g is None:
        raise RegraNegocio("Sua área não tem gestor no organograma: peça ao RH para cadastrar o chefe da área")
    pdi = PDIIn(funcionario_id=f.id, gestor_id=g["usuario_id"], **dados.model_dump(exclude={"versao"}))
    p = criar_pdi(db, ctx, pdi, origem="COLABORADOR")
    avisar(db, [p.gestor_id], f"{p.numero}: proposta de PDI de {f.nome}",
           "O colaborador montou uma proposta de PDI. Revise, ajuste ou devolva antes do pacto.", p)
    return p


def devolver_proposta(db: Session, ctx, p: PlanoDesenvolvimento, versao: int | None, motivo: str) -> PlanoDesenvolvimento:
    """Gestor ou RH devolvem a proposta ao rascunho, com motivo, para o colaborador ajustar."""
    motivo = texto(motivo, "Motivo da devolução", 10)
    _transicao(db, ctx, p, versao, (PROPOSTO,), RASCUNHO, "DEVOLVER_PROPOSTA", motivo)
    p.pacto_gestor_id, p.pacto_colaborador_em, p.motivo = None, None, motivo
    db.flush()
    avisar(db, [usuario_do_funcionario(db, p.funcionario_id)], f"{p.numero} devolvido para ajuste", motivo, p)
    return p


def gerar_lote(db: Session, ctx, dados) -> dict:
    """RH gera, de uma vez, um PDI em rascunho por pessoa (departamento ou lista), com o gestor do organograma.
    Quem não cabe (sem gestor, já tem PDI aberto, já comprovou o nível, desligado) aparece em 'ignorados' com o motivo."""
    from app.modules.desenvolvimento.schemas import PDIIn
    if dados.funcionario_ids:
        funcionarios = [f for f in (db.get(Funcionario, i) for i in dados.funcionario_ids) if f is not None]
    elif dados.departamento_id:
        funcionarios = list(db.scalars(select(Funcionario).where(
            Funcionario.departamento_id == dados.departamento_id, Funcionario.filial_id.in_(ctx.filiais_ids),
            Funcionario.situacao == "ATIVO").order_by(Funcionario.nome)))
    else:
        raise RegraNegocio("Escolha o departamento ou os funcionários do lote")
    if len(funcionarios) > 300:
        raise RegraNegocio("Lote limitado a 300 pessoas: divida por departamento")
    criados, ignorados = [], []
    for f in funcionarios:
        if dados.somente_lacuna:
            atual = proficiencia_atual(db, f.id, dados.competencia_id)
            if atual is not None and atual.nivel >= dados.nivel_alvo:
                ignorados.append({"funcionario_id": f.id, "nome": f.nome, "motivo": f"já comprovou o nível {atual.nivel}"})
                continue
        g = gestor_sugerido(db, ctx.coligada.id, f.id)
        if g is None:
            ignorados.append({"funcionario_id": f.id, "nome": f.nome, "motivo": "sem gestor no organograma"})
            continue
        pdi = PDIIn(funcionario_id=f.id, gestor_id=g["usuario_id"], ciclo_id=dados.ciclo_id,
                    competencia_id=dados.competencia_id, nivel_alvo=dados.nivel_alvo, objetivo=dados.objetivo,
                    indicador=dados.indicador, inicio=dados.inicio, fim=dados.fim)
        try:
            with db.begin_nested():
                p = criar_pdi(db, ctx, pdi, origem="LOTE")
        except (RegraNegocio, HTTPException) as exc:
            ignorados.append({"funcionario_id": f.id, "nome": f.nome, "motivo": getattr(exc, "detail", None) or str(exc)})
            continue
        avisar(db, [p.gestor_id], f"{p.numero}: PDI de {f.nome} para você completar",
               "O RH gerou o plano. Inclua as ações com responsável e prazo e proponha ao colaborador.", p)
        criados.append({"id": p.id, "numero": p.numero, "funcionario_id": f.id, "nome": f.nome, "gestor": g["nome"]})
    return {"criados": criados, "ignorados": ignorados}


def resumo_pdis(db: Session, ctx) -> dict:
    """Números do PDI para o painel inicial: o RH vê a empresa; o gestor, os planos em que ele é o gestor."""
    stmt = select(PlanoDesenvolvimento).where(PlanoDesenvolvimento.coligada_id == ctx.coligada.id,
                                              PlanoDesenvolvimento.status.not_in(FINAIS))
    if ctx.usuario.admin or ctx.pode("RH_PDI", "ver_todos"):
        stmt = stmt.where(PlanoDesenvolvimento.filial_id.in_(ctx.filiais_ids))
    else:
        stmt = stmt.where(PlanoDesenvolvimento.gestor_id == ctx.usuario.id)
    pdis = list(db.scalars(stmt))
    hoje = date.today()
    return {"rascunho": sum(p.status == RASCUNHO for p in pdis),
            "propostas_para_revisar": sum(p.status == PROPOSTO and p.pacto_gestor_id is None for p in pdis),
            "em_andamento": sum(p.status in (PACTUADO, EM_ANDAMENTO) for p in pdis),
            "aguardando_avaliacao": sum(p.status == EM_REVISAO for p in pdis),
            "atrasados": sum(p.fim < hoje for p in pdis)}
