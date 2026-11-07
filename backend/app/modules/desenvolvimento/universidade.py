"""Universidade corporativa (14-06) e trilhas de aprendizagem (IJPX-002).

- Certificado exige frequência E avaliação (nota) conforme o curso.
- TrilhaAprendizagem publicada não muda: alteração é nova versão; matrículas seguem na versão em que entraram (o progresso
  histórico não se perde).
- Concluir trilha publica `learning_completed` como evidência para o RH; nunca muda proficiência.
"""
import hashlib
import secrets
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.desenvolvimento.models import Competencia
from app.modules.desenvolvimento.models_extra import (
    Certificado, Curso, EtapaTrilha, Matricula, ProgressoEtapa, TrilhaAprendizagem,
)
from app.modules.desenvolvimento.service import conferir_versao, texto, tocar
from app.modules.folha.models import Funcionario
from app.modules.integracoes.dominio import publicar_evento

MODALIDADES = ("PRESENCIAL", "EAD", "HIBRIDO")


def agora() -> datetime:
    return datetime.now()


# ---- cursos ------------------------------------------------------------------------------------

def salvar_curso(db: Session, coligada_id: int, dados, c: Curso | None = None) -> Curso:
    codigo = dados.codigo.strip().upper()
    outro = db.scalar(select(Curso.id).where(Curso.coligada_id == coligada_id, Curso.codigo == codigo))
    if outro and (c is None or outro != c.id):
        raise RegraNegocio(f"Já existe o curso {codigo}")
    if c is not None:
        conferir_versao(c, dados.versao)
        if c.status == "DESCONTINUADO":
            raise RegraNegocio("Curso descontinuado não é alterado")
    if dados.modalidade not in MODALIDADES:
        raise RegraNegocio("Modalidade inválida")
    if dados.carga_horaria <= 0:
        raise RegraNegocio("Carga horária deve ser positiva")
    if not (0 <= dados.nota_minima <= 10) or not (0 < dados.frequencia_minima <= 100):
        raise RegraNegocio("Nota mínima de 0 a 10 e frequência mínima de 1% a 100%")
    if dados.competencia_id:
        comp = db.get(Competencia, dados.competencia_id)
        if comp is None or comp.coligada_id != coligada_id:
            raise RegraNegocio("Competência inválida")
    ordens = [a.ordem for a in dados.aulas]
    if len(set(ordens)) != len(ordens):
        raise RegraNegocio("Ordem das aulas repetida")
    if c is None:
        c = Curso(coligada_id=coligada_id, status="RASCUNHO")
        db.add(c)
    c.codigo, c.nome, c.descricao = codigo, dados.nome.strip(), texto(dados.descricao, "Descrição", 10)
    c.modalidade, c.carga_horaria, c.competencia_id = dados.modalidade, dados.carga_horaria, dados.competencia_id
    c.nota_minima, c.frequencia_minima, c.validade_meses = dados.nota_minima, dados.frequencia_minima, dados.validade_meses
    c.aulas = [a.model_dump() for a in sorted(dados.aulas, key=lambda a: a.ordem)]
    db.flush()
    return c


def publicar_curso(db: Session, c: Curso, versao: int | None) -> Curso:
    conferir_versao(c, versao)
    if c.status != "RASCUNHO":
        raise RegraNegocio("Só se publica curso em rascunho")
    if c.modalidade != "PRESENCIAL" and not c.aulas:
        raise RegraNegocio("Curso EAD ou híbrido precisa de ao menos uma aula")
    c.status = "PUBLICADO"
    db.flush()
    return c


def descontinuar_curso(db: Session, c: Curso, versao: int | None, motivo: str) -> Curso:
    conferir_versao(c, versao)
    texto(motivo, "Motivo", 10)
    if c.status != "PUBLICADO":
        raise RegraNegocio("Só se descontinua curso publicado")
    c.status = "DESCONTINUADO"  # matrículas e certificados existentes continuam válidos
    db.flush()
    return c


# ---- trilhas -----------------------------------------------------------------------------------

def _validar_etapas(db: Session, coligada_id: int, etapas: list) -> None:
    if not etapas:
        raise RegraNegocio("A trilha precisa de ao menos uma etapa")
    ordens = sorted(e.ordem for e in etapas)
    if ordens != list(range(1, len(ordens) + 1)):
        raise RegraNegocio("Etapas em ordem sequencial a partir de 1")
    for e in etapas:
        c = db.get(Curso, e.curso_id)
        if c is None or c.coligada_id != coligada_id:
            raise RegraNegocio("Curso inválido na trilha")
        if c.status != "PUBLICADO":
            raise RegraNegocio(f"Curso {c.codigo} não está publicado")
        if e.dependencia_ordem is not None and not (1 <= e.dependencia_ordem < e.ordem):
            raise RegraNegocio(f"Etapa {e.ordem}: a dependência deve ser uma etapa anterior")
        if e.prazo_dias < 1:
            raise RegraNegocio("Prazo da etapa em dias, a partir de 1")


def criar_trilha(db: Session, coligada_id: int, dados) -> TrilhaAprendizagem:
    codigo = dados.codigo.strip().upper()
    if db.scalar(select(TrilhaAprendizagem.id).where(TrilhaAprendizagem.coligada_id == coligada_id, TrilhaAprendizagem.codigo == codigo)):
        raise RegraNegocio(f"Já existe a trilha {codigo}: crie uma nova versão")
    comp = db.get(Competencia, dados.competencia_id)
    if comp is None or comp.coligada_id != coligada_id:
        raise RegraNegocio("Competência-alvo inválida")
    _validar_etapas(db, coligada_id, dados.etapas)
    t = TrilhaAprendizagem(coligada_id=coligada_id, codigo=codigo, nome=dados.nome.strip(), publico_cargo_id=dados.publico_cargo_id,
               competencia_id=dados.competencia_id, versao_trilha=1, vigencia_inicio=dados.vigencia_inicio,
               status="RASCUNHO", etapas=[EtapaTrilha(**e.model_dump()) for e in dados.etapas])
    db.add(t)
    db.flush()
    return t


def alterar_trilha(db: Session, t: TrilhaAprendizagem, dados) -> TrilhaAprendizagem:
    conferir_versao(t, dados.versao)
    if t.status != "RASCUNHO":
        raise RegraNegocio("TrilhaAprendizagem publicada não é alterada: crie uma nova versão")
    _validar_etapas(db, t.coligada_id, dados.etapas)
    t.nome, t.publico_cargo_id, t.competencia_id = dados.nome.strip(), dados.publico_cargo_id, dados.competencia_id
    t.vigencia_inicio = dados.vigencia_inicio
    t.etapas.clear()
    db.flush()
    t.etapas.extend(EtapaTrilha(**e.model_dump()) for e in dados.etapas)
    db.flush()
    return t


def nova_versao(db: Session, t: TrilhaAprendizagem) -> TrilhaAprendizagem:
    if t.status == "RASCUNHO":
        raise RegraNegocio("Esta versão ainda é rascunho: altere-a")
    if db.scalar(select(TrilhaAprendizagem.id).where(TrilhaAprendizagem.coligada_id == t.coligada_id, TrilhaAprendizagem.codigo == t.codigo,
                                         TrilhaAprendizagem.status == "RASCUNHO")):
        raise RegraNegocio("Já existe um rascunho de nova versão desta trilha")
    ultima = db.scalar(select(func.max(TrilhaAprendizagem.versao_trilha)).where(TrilhaAprendizagem.coligada_id == t.coligada_id,
                                                                     TrilhaAprendizagem.codigo == t.codigo))
    n = TrilhaAprendizagem(coligada_id=t.coligada_id, codigo=t.codigo, nome=t.nome, publico_cargo_id=t.publico_cargo_id,
               competencia_id=t.competencia_id, versao_trilha=ultima + 1, vigencia_inicio=date.today(),
               status="RASCUNHO", etapas=[EtapaTrilha(ordem=e.ordem, curso_id=e.curso_id, dependencia_ordem=e.dependencia_ordem,
                                                      obrigatoria=e.obrigatoria, prazo_dias=e.prazo_dias) for e in t.etapas])
    db.add(n)
    db.flush()
    return n


def publicar_trilha(db: Session, t: TrilhaAprendizagem, versao: int | None) -> TrilhaAprendizagem:
    conferir_versao(t, versao)
    if t.status != "RASCUNHO":
        raise RegraNegocio("Só se publica trilha em rascunho")
    for e in t.etapas:
        if db.get(Curso, e.curso_id).status != "PUBLICADO":
            raise RegraNegocio("Há curso não publicado (ou descontinuado) na trilha")
    for anterior in db.scalars(select(TrilhaAprendizagem).where(TrilhaAprendizagem.coligada_id == t.coligada_id, TrilhaAprendizagem.codigo == t.codigo,
                                                    TrilhaAprendizagem.status == "PUBLICADA")):
        anterior.status = "ENCERRADA"  # não aceita matrícula nova; as em curso seguem nela
    t.status = "PUBLICADA"
    db.flush()
    return t


# ---- matrículas e progresso --------------------------------------------------------------------

def matricular(db: Session, t: TrilhaAprendizagem, funcionarios: list[int], filiais: list[int], data: date | None = None) -> list[Matricula]:
    if t.status != "PUBLICADA":
        raise RegraNegocio("Matrícula só em trilha publicada (versão vigente)")
    data = data or date.today()
    criadas = []
    for fid in dict.fromkeys(funcionarios):
        f = db.get(Funcionario, fid)
        if f is None or f.filial_id not in filiais or f.situacao != "ATIVO":
            raise RegraNegocio("Só funcionários ativos da filial são matriculados")
        versoes = select(TrilhaAprendizagem.id).where(TrilhaAprendizagem.coligada_id == t.coligada_id, TrilhaAprendizagem.codigo == t.codigo)
        if db.scalar(select(Matricula.id).where(Matricula.funcionario_id == fid, Matricula.trilha_id.in_(versoes),
                                                Matricula.estado.in_(("MATRICULADO", "EM_ANDAMENTO")))):
            raise RegraNegocio(f"{f.nome} já está matriculado nesta trilha")
        m = Matricula(trilha_id=t.id, funcionario_id=fid, data=data, estado="MATRICULADO")
        for e in t.etapas:
            m.etapas.append(ProgressoEtapa(etapa_id=e.id, ordem=e.ordem, prazo=data + timedelta(days=e.prazo_dias),
                                           status="PENDENTE"))
        db.add(m)
        criadas.append(m)
    db.flush()
    return criadas


def _progresso(m: Matricula, progresso_id: int) -> ProgressoEtapa:
    p = next((x for x in m.etapas if x.id == progresso_id), None)
    if p is None:
        raise RegraNegocio("Etapa não pertence a esta matrícula")
    return p


def _liberada(db: Session, m: Matricula, p: ProgressoEtapa) -> bool:
    etapa = db.get(EtapaTrilha, p.etapa_id)
    if etapa.dependencia_ordem is None:
        return True
    dep = next(x for x in m.etapas if x.ordem == etapa.dependencia_ordem)
    return dep.status in ("APROVADO", "DISPENSADO")


def registrar_resultado(db: Session, ctx, m: Matricula, progresso_id: int, dados) -> ProgressoEtapa:
    conferir_versao(m, dados.versao)
    if m.estado not in ("MATRICULADO", "EM_ANDAMENTO"):
        raise RegraNegocio("Matrícula encerrada")
    p = _progresso(m, progresso_id)
    if p.status in ("APROVADO", "DISPENSADO"):
        raise RegraNegocio("Etapa já encerrada")
    if not _liberada(db, m, p):
        raise RegraNegocio("Etapa bloqueada: conclua antes a etapa de que ela depende")
    if not (0 <= dados.frequencia <= 100):
        raise RegraNegocio("Frequência de 0 a 100%")
    if dados.nota is None:
        raise RegraNegocio("Certificado exige avaliação: informe a nota")
    if not (0 <= dados.nota <= 10):
        raise RegraNegocio("Nota de 0 a 10")
    etapa = db.get(EtapaTrilha, p.etapa_id)
    curso = db.get(Curso, etapa.curso_id)
    aprovado = Decimal(str(dados.frequencia)) >= curso.frequencia_minima and Decimal(str(dados.nota)) >= curso.nota_minima
    p.frequencia, p.nota, p.status = dados.frequencia, dados.nota, "APROVADO" if aprovado else "REPROVADO"
    p.registrado_em, p.registrado_por_id, p.evidencia = agora(), ctx.usuario.id, (dados.evidencia or None)
    m.estado = "EM_ANDAMENTO"
    tocar_matricula(m)
    db.flush()
    if aprovado:
        emitir_certificado(db, m, p, curso)
        _talvez_concluir(db, m)
    return p


def tocar_matricula(m: Matricula) -> None:
    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(m, "estado")


def emitir_certificado(db: Session, m: Matricula, p: ProgressoEtapa, curso: Curso) -> Certificado:
    codigo = f"CERT-{secrets.token_hex(6).upper()}"
    conteudo = f"{codigo}|{m.funcionario_id}|{curso.codigo}|{curso.carga_horaria}|{p.frequencia}|{p.nota}|{date.today()}"
    from app.modules.folha.rh_comum import somar_meses
    c = Certificado(codigo=codigo, funcionario_id=m.funcionario_id, curso_id=curso.id, progresso_id=p.id,
                    emitido_em=agora(), validade=somar_meses(date.today(), curso.validade_meses) if curso.validade_meses else None,
                    carga_horaria=curso.carga_horaria, frequencia=p.frequencia, nota=p.nota,
                    sha256=hashlib.sha256(conteudo.encode()).hexdigest())
    db.add(c)
    db.flush()
    return c


def _talvez_concluir(db: Session, m: Matricula) -> None:
    obrigatorias = [(p, db.get(EtapaTrilha, p.etapa_id)) for p in m.etapas]
    if all(p.status in ("APROVADO", "DISPENSADO") for p, e in obrigatorias if e.obrigatoria):
        m.estado, m.conclusao = "CONCLUIDA", date.today()
        db.flush()
        t = db.get(TrilhaAprendizagem, m.trilha_id)
        f = db.get(Funcionario, m.funcionario_id)
        publicar_evento(db, "learning_completed", "hr_learning_enrollment", m.id, 1, coligada_id=t.coligada_id,
                        filial_id=f.filial_id, dados={"funcionario_id": f.id, "trilha": t.codigo,
                                                      "versao_trilha": t.versao_trilha, "competencia_id": t.competencia_id})


def dispensar_etapa(db: Session, ctx, m: Matricula, progresso_id: int, versao: int | None, motivo: str) -> ProgressoEtapa:
    conferir_versao(m, versao)
    if m.estado not in ("MATRICULADO", "EM_ANDAMENTO"):
        raise RegraNegocio("Matrícula encerrada")
    p = _progresso(m, progresso_id)
    if p.status == "APROVADO":
        raise RegraNegocio("Etapa já aprovada")
    p.status, p.evidencia = "DISPENSADO", texto(motivo, "Motivo da dispensa", 15)
    p.registrado_em, p.registrado_por_id = agora(), ctx.usuario.id
    m.estado = "EM_ANDAMENTO"
    tocar_matricula(m)
    db.flush()
    _talvez_concluir(db, m)
    return p


def cancelar_matricula(db: Session, m: Matricula, versao: int | None, motivo: str) -> Matricula:
    conferir_versao(m, versao)
    if m.estado not in ("MATRICULADO", "EM_ANDAMENTO"):
        raise RegraNegocio("Matrícula já encerrada")
    m.estado, m.motivo = "CANCELADA", texto(motivo, "Motivo", 10)  # progresso e certificados ficam
    db.flush()
    return m


__all__ = ["salvar_curso", "publicar_curso", "descontinuar_curso", "criar_trilha", "alterar_trilha", "nova_versao",
           "publicar_trilha", "matricular", "registrar_resultado", "dispensar_etapa", "cancelar_matricula", "tocar"]
