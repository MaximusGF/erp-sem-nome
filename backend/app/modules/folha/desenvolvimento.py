"""SST (exames ocupacionais e riscos), treinamentos e avaliação de desempenho. Sem commit (a rota confirma)."""
import re
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.folha import esocial
from app.modules.folha.models import Funcionario, IdentidadeFuncionario
from app.modules.folha.rh_comum import idade_em, motivo_valido, somar_meses
from app.modules.folha.rh_models import (
    AvaliacaoDesempenho, CompetenciaAvaliada, ExameOcupacional, PresencaTreinamento, ResultadoTreinamento,
    RiscoExame, Treinamento,
)

TIPOS_EXAME = ("ADMISSIONAL", "PERIODICO", "RETORNO_TRABALHO", "MUDANCA_RISCO", "MONITORACAO", "DEMISSIONAL")


# ---- SST ---------------------------------------------------------------------------------------

def validade_exame(f: Funcionario, tipo: str, data_exame: date, tem_riscos: bool) -> date | None:
    """Periodicidade da NR-7: anual para menores de 18, maiores de 45 ou expostos a riscos; bienal nos demais."""
    if tipo == "DEMISSIONAL":
        return None
    idade = idade_em(f.data_nascimento, data_exame)
    meses = 12 if (idade < 18 or idade > 45 or tem_riscos) else 24
    return somar_meses(data_exame, meses)


def salvar_exame(db: Session, f: Funcionario, dados, e: ExameOcupacional | None = None) -> ExameOcupacional:
    if e is not None and e.status != "VALIDO":
        raise RegraNegocio("Exame cancelado não pode ser alterado")
    if dados.data_exame > date.today():
        raise RegraNegocio("Data do exame no futuro")
    if dados.tipo_exame != "ADMISSIONAL" and dados.data_exame < f.data_admissao:
        raise RegraNegocio("Exame anterior à admissão só pode ser admissional")
    if not re.fullmatch(r"\d{3,7}/[A-Z]{2}", dados.medico_crm.strip().upper()):
        raise RegraNegocio("CRM no formato número/UF (ex.: 123456/SP)")
    if dados.tipo_exame == "MUDANCA_RISCO" and not dados.riscos:
        raise RegraNegocio("Exame de mudança de risco exige os riscos da nova função")
    if any(r.epi for r in dados.riscos) and not (dados.epi_entregue or "").strip():
        raise RegraNegocio("Há risco com EPI indicado: registre a entrega do EPI (NR-6)")
    if dados.tipo_exame == "DEMISSIONAL" and f.situacao == "ATIVO" and dados.resultado == "INAPTO":
        raise RegraNegocio("Trabalhador inapto no demissional não pode ser desligado: encaminhe ao INSS")
    novo = e is None
    if novo:
        e = ExameOcupacional(filial_id=f.filial_id, funcionario_id=f.id, status="VALIDO")
        db.add(e)
    for campo, valor in dados.model_dump(exclude={"riscos"}).items():
        setattr(e, campo, valor)
    e.medico_crm = dados.medico_crm.strip().upper()
    e.riscos.clear()
    db.flush()
    for r in dados.riscos:
        e.riscos.append(RiscoExame(**r.model_dump()))
    e.validade = validade_exame(f, e.tipo_exame, e.data_exame, bool(dados.riscos))
    db.flush()
    if novo:
        esocial.monitoramento(db, f, e)
        if e.riscos:
            esocial.condicoes_ambientais(db, f, e)
    return e


def cancelar_exame(db: Session, e: ExameOcupacional, motivo: str) -> ExameOcupacional:
    if e.status != "VALIDO":
        raise RegraNegocio("Exame já cancelado")
    motivo_valido(motivo, "Motivo")
    esocial.cancelar_pendentes_da_origem(db, "EXAME", e.id)
    e.status = "CANCELADO"
    db.flush()
    return e


def ultimo_exame(db: Session, funcionario_id: int) -> ExameOcupacional | None:
    return db.scalars(select(ExameOcupacional).where(ExameOcupacional.funcionario_id == funcionario_id,
                                                     ExameOcupacional.status == "VALIDO")
                      .order_by(ExameOcupacional.data_exame.desc())).first()


# ---- treinamentos --------------------------------------------------------------------------------

def salvar_treinamento(db: Session, filial_id: int, dados, t: Treinamento | None = None) -> Treinamento:
    if t is not None and t.status not in ("PLANEJADO", "EM_ANDAMENTO"):
        raise RegraNegocio("Treinamento concluído ou cancelado não pode ser alterado")
    if dados.data_fim < dados.data_inicio:
        raise RegraNegocio("Fim anterior ao início do treinamento")
    if dados.fornecedor_id:
        from app.modules.cadastros.models import Parceiro
        p = db.get(Parceiro, dados.fornecedor_id)
        if p is None or not p.eh_fornecedor:
            raise RegraNegocio("Fornecedor do treinamento inválido")
    if t is None:
        t = Treinamento(filial_id=filial_id, status="PLANEJADO")
        db.add(t)
    for campo, valor in dados.model_dump().items():
        setattr(t, campo, valor)
    db.flush()
    return t


def registrar_presencas(db: Session, t: Treinamento, presencas: list, filiais: list[int]) -> Treinamento:
    if t.status not in ("PLANEJADO", "EM_ANDAMENTO"):
        raise RegraNegocio("Treinamento encerrado")
    vistos = set()
    for p in presencas:
        f = db.get(Funcionario, p.funcionario_id)
        if f is None or f.filial_id not in filiais or f.situacao != "ATIVO":
            raise RegraNegocio("Participante deve ser funcionário ativo da filial")
        if not t.data_inicio <= p.data <= t.data_fim:
            raise RegraNegocio(f"Presença em {p.data:%d/%m/%Y} fora do período do treinamento")
        if p.data > date.today():
            raise RegraNegocio("Presença em data futura")
        if (p.funcionario_id, p.data) in vistos:
            raise RegraNegocio("Presença repetida para o mesmo participante e data")
        vistos.add((p.funcionario_id, p.data))
    t.presencas.clear()
    db.flush()
    for p in presencas:
        t.presencas.append(PresencaTreinamento(**p.model_dump()))
    if t.status == "PLANEJADO" and presencas:
        t.status = "EM_ANDAMENTO"
    db.flush()
    return t


def concluir_treinamento(db: Session, t: Treinamento, resultado_avaliacao: str | None) -> Treinamento:
    if t.status != "EM_ANDAMENTO":
        raise RegraNegocio("Só se conclui treinamento em andamento (com presenças registradas)")
    if not t.presencas:
        raise RegraNegocio("Registre as presenças antes de concluir")
    t.resultados.clear()
    db.flush()
    por_func: dict[int, list[PresencaTreinamento]] = {}
    for p in t.presencas:
        por_func.setdefault(p.funcionario_id, []).append(p)
    for fid, ps in por_func.items():
        presentes = sum(1 for p in ps if p.status in ("PRESENTE", "JUSTIFICADO"))
        freq = q(Decimal(presentes) * 100 / len(ps))
        notas = [p.nota for p in ps if p.nota is not None]
        nota = q(sum(notas, ZERO) / len(notas)) if notas else None
        aprovado = freq >= t.frequencia_minima and (nota is None or nota >= t.nota_minima)
        t.resultados.append(ResultadoTreinamento(
            funcionario_id=fid, frequencia=freq, nota=nota, resultado="APROVADO" if aprovado else "REPROVADO",
            certificado_validade=somar_meses(t.data_fim, t.validade_meses) if aprovado and t.validade_meses else None))
    t.status, t.resultado_avaliacao = "CONCLUIDO", resultado_avaliacao
    db.flush()
    return t


def cancelar_treinamento(db: Session, t: Treinamento, motivo: str) -> Treinamento:
    if t.status in ("CONCLUIDO", "CANCELADO"):
        raise RegraNegocio(f"Treinamento {t.status.lower()} não pode ser cancelado")
    t.status, t.resultado_avaliacao = "CANCELADO", motivo_valido(motivo, "Motivo")
    db.flush()
    return t


# ---- avaliação de desempenho -------------------------------------------------------------------

def classificacao(nota: Decimal) -> str:
    if nota >= 9:
        return "Supera as expectativas"
    if nota >= 7:
        return "Atende as expectativas"
    if nota >= 5:
        return "Atende parcialmente"
    return "Abaixo do esperado"


def salvar_avaliacao(db: Session, ctx, f: Funcionario, dados, a: AvaliacaoDesempenho | None = None) -> AvaliacaoDesempenho:
    if a is not None and a.status != "RASCUNHO":
        raise RegraNegocio("Somente avaliação em rascunho pode ser alterada")
    proprio = db.scalar(select(IdentidadeFuncionario.id).where(
        IdentidadeFuncionario.funcionario_id == f.id, IdentidadeFuncionario.usuario_id == ctx.usuario.id,
        IdentidadeFuncionario.status == "VINCULADA"))
    if proprio:
        raise RegraNegocio("O colaborador não pode ser o avaliador da própria avaliação")
    if not dados.competencias:
        raise RegraNegocio("Informe as competências avaliadas")
    soma = sum((c.peso for c in dados.competencias), ZERO)
    if soma != 100:
        raise RegraNegocio(f"A soma dos pesos das competências deve ser 100 (atual {soma})")
    if db.scalar(select(AvaliacaoDesempenho.id).where(AvaliacaoDesempenho.ciclo == dados.ciclo,
                                                      AvaliacaoDesempenho.funcionario_id == f.id,
                                                      AvaliacaoDesempenho.status != "CANCELADA",
                                                      AvaliacaoDesempenho.id != (a.id if a else 0))):
        raise RegraNegocio("Funcionário já tem avaliação neste ciclo")
    if a is None:
        a = AvaliacaoDesempenho(filial_id=f.filial_id, funcionario_id=f.id, avaliador_id=ctx.usuario.id,
                                status="RASCUNHO")
        db.add(a)
    for campo, valor in dados.model_dump(exclude={"competencias", "funcionario_id"}).items():
        setattr(a, campo, valor)
    a.competencias.clear()
    db.flush()
    for c in dados.competencias:
        a.competencias.append(CompetenciaAvaliada(**c.model_dump()))
    a.nota_final = q(sum((c.peso * c.nota for c in dados.competencias), ZERO) / 100)
    a.classificacao = classificacao(a.nota_final)
    db.flush()
    return a


def concluir_avaliacao(db: Session, a: AvaliacaoDesempenho) -> AvaliacaoDesempenho:
    if a.status != "RASCUNHO":
        raise RegraNegocio("Avaliação não está em rascunho")
    motivo_valido(a.feedback, "Feedback")
    if a.nota_final is not None and a.nota_final < 7 and not (a.plano_desenvolvimento or "").strip():
        raise RegraNegocio("Nota abaixo de 7 exige plano de desenvolvimento (PDI)")
    a.status = "CONCLUIDA"
    db.flush()
    return a


def dar_ciencia(db: Session, a: AvaliacaoDesempenho) -> AvaliacaoDesempenho:
    if a.status != "CONCLUIDA":
        raise RegraNegocio("Ciência só em avaliação concluída")
    a.status, a.ciencia_em = "CIENTE", datetime.now()
    db.flush()
    return a
