"""Calendário de obrigações acessórias: prazo de cada competência, entrega com recibo e o que está vencido.

O prazo cai no `dia_vencimento` do mês `competência + meses_apos` (EFD-Contribuições: dia 10 do 2º mês seguinte →
meses_apos 2); o anual vence no `mes_vencimento` do ano seguinte; o trimestral, depois do último mês do trimestre.
Dia que não existe no mês (31 em abril) vira o último dia.
"""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, ultimo_dia_mes
from app.modules.fiscal.apuracao_models import EntregaObrigacao, ObrigacaoAcessoria

PERIODICIDADES = ("MENSAL", "TRIMESTRAL", "ANUAL")
ESFERAS = ("FEDERAL", "ESTADUAL", "MUNICIPAL")


def validar(dados: dict) -> None:
    if dados["periodicidade"] not in PERIODICIDADES:
        raise RegraNegocio(f"Periodicidade deve ser {', '.join(PERIODICIDADES)}")
    if dados["esfera"] not in ESFERAS:
        raise RegraNegocio(f"Esfera deve ser {', '.join(ESFERAS)}")
    if not 1 <= int(dados["dia_vencimento"]) <= 31:
        raise RegraNegocio("Dia de vencimento entre 1 e 31")
    if dados["periodicidade"] == "ANUAL" and not 1 <= int(dados.get("mes_vencimento") or 0) <= 12:
        raise RegraNegocio("Obrigação anual exige o mês do prazo")
    if not 0 <= int(dados.get("meses_apos") or 0) <= 12:
        raise RegraNegocio("Meses após a competência entre 0 e 12")


def _somar_meses(ano: int, mes: int, n: int) -> tuple[int, int]:
    total = ano * 12 + (mes - 1) + n
    return total // 12, total % 12 + 1


def _dia(ano: int, mes: int, dia: int) -> date:
    return date(ano, mes, min(dia, ultimo_dia_mes(ano, mes).day))


def competencias(o: ObrigacaoAcessoria, de: date, ate: date) -> list[tuple[str, date]]:
    """(competência, prazo) das competências cujo prazo cai entre `de` e `ate`."""
    saida = []
    ano, mes = _somar_meses(de.year, de.month, -14)
    while True:
        if o.periodicidade == "ANUAL":
            if mes != 12:  # a competência anual é dezembro
                mes = 12
                continue
            comp = f"{ano}-12"
            prazo = _dia(ano + 1, o.mes_vencimento, o.dia_vencimento)
            passo = 12
        elif o.periodicidade == "TRIMESTRAL":
            if mes % 3:
                ano, mes = _somar_meses(ano, mes, 3 - mes % 3)
                continue
            comp = f"{ano}-{mes:02d}"
            pa, pm = _somar_meses(ano, mes, o.meses_apos)
            prazo = _dia(pa, pm, o.dia_vencimento)
            passo = 3
        else:
            comp = f"{ano}-{mes:02d}"
            pa, pm = _somar_meses(ano, mes, o.meses_apos)
            prazo = _dia(pa, pm, o.dia_vencimento)
            passo = 1
        if prazo > ate:
            break
        if prazo >= de:
            saida.append((comp, prazo))
        ano, mes = _somar_meses(ano, mes, passo)
    return saida


def calendario(db: Session, filial_id: int, de: date, ate: date, hoje: date | None = None) -> list[dict]:
    if ate < de:
        raise RegraNegocio("Data final anterior à inicial")
    hoje = hoje or date.today()
    linhas = []
    for o in db.scalars(select(ObrigacaoAcessoria).where(ObrigacaoAcessoria.filial_id == filial_id,
                                                         ObrigacaoAcessoria.ativo.is_(True))):
        entregas = {e.competencia: e for e in db.scalars(select(EntregaObrigacao).where(
            EntregaObrigacao.obrigacao_id == o.id))}
        for comp, prazo in competencias(o, de, ate):
            e = entregas.get(comp)
            if e and e.entregue_em:
                situacao = "ENTREGUE" if e.entregue_em <= prazo else "ENTREGUE_ATRASO"
            else:
                situacao = "VENCIDA" if prazo < hoje else ("VENCE_HOJE" if prazo == hoje else "A_ENTREGAR")
            linhas.append({"obrigacao_id": o.id, "codigo": o.codigo, "descricao": o.descricao, "esfera": o.esfera,
                           "competencia": comp, "prazo": prazo, "situacao": situacao,
                           "dias_para_prazo": (prazo - hoje).days, "entregue_em": e.entregue_em if e else None,
                           "recibo": e.recibo if e else None, "responsavel_id": o.responsavel_id})
    return sorted(linhas, key=lambda x: (x["prazo"], x["codigo"]))


def registrar_entrega(db: Session, o: ObrigacaoAcessoria, competencia: str, entregue_em: date, recibo: str | None,
                      observacao: str | None, usuario_id: int | None) -> EntregaObrigacao:
    if entregue_em > date.today():
        raise RegraNegocio("Data de entrega no futuro")
    if len((recibo or "").strip()) < 6:  # v5 10-05: entrega confirmada só com recibo válido
        raise RegraNegocio("Informe o recibo/protocolo da entrega (6+ caracteres): sem recibo a obrigação não é dada como entregue")
    ano, mes = map(int, competencia.split("-"))
    prazos = dict(competencias(o, date(ano, mes, 1), date(ano + 2, 12, 31)))
    if competencia not in prazos:
        raise RegraNegocio(f"Competência {competencia} não existe para a periodicidade {o.periodicidade.lower()}")
    e = db.scalar(select(EntregaObrigacao).where(EntregaObrigacao.obrigacao_id == o.id,
                                                 EntregaObrigacao.competencia == competencia))
    if e is None:
        e = EntregaObrigacao(obrigacao_id=o.id, competencia=competencia, prazo=prazos[competencia])
        db.add(e)
    e.entregue_em, e.recibo, e.observacao, e.usuario_id = entregue_em, recibo, observacao, usuario_id
    db.flush()
    return e


def vencidas(db: Session, filial_id: int, de: date, ate: date, hoje: date | None = None) -> list[dict]:
    return [l for l in calendario(db, filial_id, de, ate, hoje) if l["situacao"] == "VENCIDA"]
