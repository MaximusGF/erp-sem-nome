"""Departamento pessoal: afastamentos e licenças, benefícios, 13º por funcionário e integração da folha com o
contas a pagar. Sem commit (a rota confirma)."""
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, cpf_valido, q, so_digitos, ultimo_dia_mes
from app.modules.core.models import Filial
from app.modules.folha import calculo as calc
from app.modules.folha import esocial
from app.modules.folha.models import Ferias, Folha, Funcionario, Holerite
from app.modules.folha.rh_comum import (
    dia_util_anterior, ferias_no_periodo, folha_fechada, motivo_valido, somar_meses, sobrepoe,
)
from app.modules.folha.rh_models import (
    Afastamento, Beneficiario, Beneficio, ExameOcupacional, IntegracaoFolha, ProrrogacaoAfastamento,
)

# tipo: (código eSocial — Tabela 18, máximo de dias, exige documento, remuneração pela empresa)
# remuneração: TOTAL (paga como trabalho), QUINZE (empresa paga os 15 primeiros dias, depois INSS),
# MATERNIDADE (salário-maternidade pago pela empresa e compensado na guia), NENHUMA (contrato suspenso)
TIPOS_AFASTAMENTO = {
    "DOENCA": ("03", None, True, "QUINZE"),
    "ACIDENTE_TRABALHO": ("01", None, True, "QUINZE"),
    "MATERNIDADE": ("17", 180, True, "MATERNIDADE"),          # 120 dias; 180 na Empresa Cidadã
    "PATERNIDADE": (None, 20, True, "TOTAL"),                  # 5 dias; 20 na Empresa Cidadã
    "CASAMENTO": (None, 3, True, "TOTAL"),                     # CLT art. 473 II
    "OBITO": (None, 2, True, "TOTAL"),                         # CLT art. 473 I
    "DOACAO_SANGUE": (None, 1, True, "TOTAL"),                 # CLT art. 473 IV (1 dia a cada 12 meses)
    "SERVICO_MILITAR": ("24", None, True, "NENHUMA"),
    "NAO_REMUNERADA": ("21", None, False, "NENHUMA"),
    "SUSPENSAO_DISCIPLINAR": ("30", 30, False, "NENHUMA"),     # CLT art. 474
}
TIPOS_BENEFICIO = ("VALE_TRANSPORTE", "VALE_REFEICAO", "VALE_ALIMENTACAO", "PLANO_SAUDE", "PLANO_ODONTO",
                   "SEGURO_VIDA", "AUXILIO_CRECHE")
COM_DEPENDENTES = ("PLANO_SAUDE", "PLANO_ODONTO", "SEGURO_VIDA")
PARENTESCOS = ("CONJUGE", "COMPANHEIRO", "FILHO", "ENTEADO", "PAI", "MAE", "OUTRO")
CODIGO_DESCONTO = {"VALE_REFEICAO": ("067", "Desconto vale-refeição (PAT)"),
                   "VALE_ALIMENTACAO": ("067", "Desconto vale-alimentação (PAT)"),
                   "PLANO_SAUDE": ("065", "Desconto plano de saúde"), "PLANO_ODONTO": ("066", "Desconto plano odontológico"),
                   "SEGURO_VIDA": ("068", "Desconto seguro de vida")}


# ---- afastamentos ----------------------------------------------------------------------------

def fim_afastamento(a: Afastamento) -> date | None:
    """Último dia afastado (o retorno é o primeiro dia de trabalho)."""
    if a.data_retorno:
        return a.data_retorno - timedelta(days=1)
    return a.previsao_retorno - timedelta(days=1) if a.previsao_retorno else None


def _validar_periodo(db: Session, f: Funcionario, a: Afastamento, inicio: date, fim: date | None) -> None:
    from app.modules.folha.ponto import sobreposicao_afastamento
    if inicio < f.data_admissao:
        raise RegraNegocio("Afastamento anterior à admissão")
    outro = sobreposicao_afastamento(db, f.id, inicio, fim or date.max, a.id)
    if outro:
        raise RegraNegocio(f"Período sobrepõe o afastamento {outro.tipo.lower()} iniciado em {outro.data_inicio:%d/%m/%Y}")
    if ferias_no_periodo(db, f.id, inicio, fim or date.max):
        raise RegraNegocio("Período coincide com férias programadas; cancele ou reprograme as férias")
    maximo = TIPOS_AFASTAMENTO[a.tipo][1]
    if maximo and fim and (fim - inicio).days + 1 > maximo:
        raise RegraNegocio(f"{a.tipo.replace('_', ' ').capitalize()}: no máximo {maximo} dias")


def salvar_afastamento(db: Session, f: Funcionario, dados, a: Afastamento | None = None) -> Afastamento:
    if a is not None and a.status != "ABERTO":
        raise RegraNegocio("Afastamento encerrado ou cancelado não pode ser alterado")
    if f.situacao != "ATIVO":
        raise RegraNegocio("Funcionário desligado")
    codigo, maximo, exige_doc, _ = TIPOS_AFASTAMENTO[dados.tipo]
    if exige_doc and not (dados.documento_suporte or "").strip():
        raise RegraNegocio("Informe o documento que comprova o afastamento (atestado, CAT, certidão)")
    if dados.previsao_retorno and dados.previsao_retorno <= dados.data_inicio:
        raise RegraNegocio("Previsão de retorno deve ser posterior ao início")
    if maximo and not dados.previsao_retorno:
        raise RegraNegocio("Licença com prazo legal exige a previsão de retorno")
    if dados.tipo == "DOACAO_SANGUE":
        ultima = db.scalar(select(func.max(Afastamento.data_inicio)).where(
            Afastamento.funcionario_id == f.id, Afastamento.tipo == "DOACAO_SANGUE", Afastamento.status != "CANCELADO",
            Afastamento.id != (a.id if a else 0)))
        if ultima and dados.data_inicio < somar_meses(ultima, 12):
            raise RegraNegocio("Licença por doação de sangue: 1 dia a cada 12 meses (CLT art. 473 IV)")
    if dados.tipo == "MATERNIDADE" and f.sexo != "F" and not (dados.motivo or "").lower().count("adoç"):
        raise RegraNegocio("Licença-maternidade de empregado do sexo masculino só por adoção (informe no motivo)")
    novo = a is None
    if novo:
        a = Afastamento(filial_id=f.filial_id, funcionario_id=f.id, status="ABERTO")
    for campo, valor in dados.model_dump().items():
        setattr(a, campo, valor)
    a.codigo_esocial = dados.codigo_esocial or codigo
    a.motivo = motivo_valido(dados.motivo, "Motivo")
    _validar_periodo(db, f, a, a.data_inicio, fim_afastamento(a))
    if novo:
        db.add(a)
        db.flush()
        if a.codigo_esocial:
            esocial.afastamento(db, f, a)
    db.flush()
    return a


def prorrogar(db: Session, f: Funcionario, a: Afastamento, data: date, novo_retorno: date, justificativa: str) -> Afastamento:
    if a.status != "ABERTO":
        raise RegraNegocio("Só se prorroga afastamento em aberto")
    atual = a.previsao_retorno
    if atual and novo_retorno <= atual:
        raise RegraNegocio("Novo retorno deve ser posterior à previsão atual")
    if novo_retorno <= a.data_inicio:
        raise RegraNegocio("Novo retorno deve ser posterior ao início")
    a.prorrogacoes.append(ProrrogacaoAfastamento(data=data, novo_retorno=novo_retorno,
                                                 justificativa=motivo_valido(justificativa)))
    a.previsao_retorno = novo_retorno
    _validar_periodo(db, f, a, a.data_inicio, novo_retorno - timedelta(days=1))
    db.flush()
    return a


def encerrar_afastamento(db: Session, f: Funcionario, a: Afastamento, data_retorno: date,
                         numero_beneficio: str | None) -> Afastamento:
    if a.status != "ABERTO":
        raise RegraNegocio("Afastamento não está em aberto")
    if data_retorno <= a.data_inicio:
        raise RegraNegocio("Retorno deve ser posterior ao início do afastamento")
    dias = (data_retorno - a.data_inicio).days
    if numero_beneficio:
        a.numero_beneficio = numero_beneficio
    if a.tipo in ("DOENCA", "ACIDENTE_TRABALHO"):
        if dias > 15 and not a.numero_beneficio:
            raise RegraNegocio("Afastamento acima de 15 dias exige o número do benefício do INSS")
        if dias >= 30:  # NR-7 item 7.5.9: exame de retorno antes da volta ao trabalho
            aso = db.scalar(select(ExameOcupacional.id).where(
                ExameOcupacional.funcionario_id == f.id, ExameOcupacional.tipo_exame == "RETORNO_TRABALHO",
                ExameOcupacional.status == "VALIDO", ExameOcupacional.resultado != "INAPTO",
                ExameOcupacional.data_exame >= a.data_inicio, ExameOcupacional.data_exame <= data_retorno))
            if not aso:
                raise RegraNegocio("Afastamento de 30 dias ou mais por doença/acidente exige ASO de retorno ao "
                                   "trabalho apto (NR-7)")
    a.data_retorno, a.status = data_retorno, "ENCERRADO"
    _validar_periodo(db, f, a, a.data_inicio, data_retorno - timedelta(days=1))
    if a.codigo_esocial:
        esocial.afastamento(db, f, a, termino=True)
    db.flush()
    return a


def cancelar_afastamento(db: Session, a: Afastamento, motivo: str) -> Afastamento:
    if a.status == "CANCELADO":
        raise RegraNegocio("Afastamento já cancelado")
    fim = fim_afastamento(a) or date.today()
    d = date(a.data_inicio.year, a.data_inicio.month, 1)
    while d <= fim:
        if folha_fechada(db, a.filial_id, d.year, d.month):
            raise RegraNegocio(f"Folha de {d:%m/%Y} já fechada com este afastamento")
        d = somar_meses(d, 1)
    esocial.cancelar_pendentes_da_origem(db, "AFASTAMENTO", a.id)
    a.status, a.motivo = "CANCELADO", f"{a.motivo}\nCancelado: {motivo_valido(motivo, 'Motivo')}"
    db.flush()
    return a


def dias_afastamento_no_mes(db: Session, f: Funcionario, ano: int, mes: int) -> dict[str, int]:
    """Dias (mês comercial) por forma de remuneração: QUINZE_INSS (16º dia em diante), NENHUMA, MATERNIDADE e
    FGTS_DEVIDO (acidente de trabalho e serviço militar mantêm o depósito do FGTS)."""
    ini, fim = date(ano, mes, 1), date(ano, mes, monthrange(ano, mes)[1])
    r = {"NAO_PAGOS": 0, "MATERNIDADE": 0, "FGTS_DEVIDO": 0}
    for a in db.scalars(select(Afastamento).where(Afastamento.funcionario_id == f.id,
                                                  Afastamento.status != "CANCELADO")):
        ultimo = fim_afastamento(a) or fim
        a_ini, a_fim = max(a.data_inicio, ini), min(ultimo, fim)
        if a_fim < a_ini:
            continue
        forma = TIPOS_AFASTAMENTO[a.tipo][3]
        if forma == "TOTAL":
            continue
        dias, d = 0, a_ini
        while d <= a_fim:
            if forma != "QUINZE" or (d - a.data_inicio).days >= 15:
                dias += 1
            d += timedelta(days=1)
        # mês comercial de 30 dias: mês inteiro afastado conta 30; parcial limitado a 30
        dias = 30 if dias == fim.day else min(dias, 30)
        if forma == "MATERNIDADE":
            r["MATERNIDADE"] += dias
        else:
            r["NAO_PAGOS"] += dias
        if a.tipo in ("ACIDENTE_TRABALHO", "SERVICO_MILITAR"):
            r["FGTS_DEVIDO"] += dias
    r["NAO_PAGOS"] = min(r["NAO_PAGOS"], 30)
    return r


def estabilidade(db: Session, f: Funcionario, data: date) -> str | None:
    """Motivo de estabilidade provisória vigente na data, se houver."""
    for a in db.scalars(select(Afastamento).where(Afastamento.funcionario_id == f.id,
                                                  Afastamento.status != "CANCELADO")):
        if a.status == "ABERTO" and a.data_inicio <= data and TIPOS_AFASTAMENTO[a.tipo][3] != "TOTAL":
            return f"contrato suspenso/interrompido por afastamento ({a.tipo.lower()}) desde {a.data_inicio:%d/%m/%Y}"
        if a.tipo == "ACIDENTE_TRABALHO" and a.data_retorno and (a.data_retorno - a.data_inicio).days > 15:
            if data < somar_meses(a.data_retorno, 12):
                return (f"estabilidade acidentária até {somar_meses(a.data_retorno, 12):%d/%m/%Y} "
                        "(Lei 8.213/91 art. 118)")
        if a.tipo == "MATERNIDADE" and data < somar_meses(a.data_inicio, 5):
            return f"estabilidade da gestante até {somar_meses(a.data_inicio, 5):%d/%m/%Y} (ADCT art. 10 II b)"
    return None


# ---- benefícios --------------------------------------------------------------------------------

def salvar_beneficio(db: Session, f: Funcionario, dados, b: Beneficio | None = None) -> Beneficio:
    if b is not None and b.status != "ATIVO":
        raise RegraNegocio("Benefício encerrado não pode ser alterado")
    if f.situacao != "ATIVO":
        raise RegraNegocio("Funcionário desligado")
    inicio = dados.competencia_inicio.replace(day=1)
    if dados.fim and dados.fim < inicio:
        raise RegraNegocio("Fim anterior ao início do benefício")
    if inicio < f.data_admissao.replace(day=1):
        raise RegraNegocio("Benefício anterior à admissão")
    if dados.tipo == "VALE_TRANSPORTE" and dados.valor_empregado:
        raise RegraNegocio("No vale-transporte o desconto é calculado: até 6% do salário-base (Lei 7.418/85 art. 4º)")
    if dados.tipo in ("VALE_REFEICAO", "VALE_ALIMENTACAO"):
        total = dados.valor_empresa + dados.valor_empregado
        if total and dados.valor_empregado > q(total * Decimal("0.2")):
            raise RegraNegocio("PAT: a participação do trabalhador é limitada a 20% do custo do benefício "
                               "(Decreto 10.854/2021)")
    if dados.beneficiarios and dados.tipo not in COM_DEPENDENTES:
        raise RegraNegocio("Somente planos de saúde/odontológico e seguro de vida aceitam beneficiários")
    for x in dados.beneficiarios:
        if x.parentesco not in PARENTESCOS:
            raise RegraNegocio(f"Parentesco inválido: {x.parentesco}")
        if x.cpf and not cpf_valido(so_digitos(x.cpf)):
            raise RegraNegocio(f"CPF do beneficiário {x.nome} inválido")
        if dados.tipo != "SEGURO_VIDA" and not x.cpf:
            raise RegraNegocio(f"Informe o CPF do dependente {x.nome} (exigido pela ANS)")
    for outro in db.scalars(select(Beneficio).where(Beneficio.funcionario_id == f.id, Beneficio.tipo == dados.tipo,
                                                    Beneficio.status == "ATIVO", Beneficio.id != (b.id if b else 0))):
        if sobrepoe(outro.competencia_inicio, outro.fim, inicio, dados.fim):
            raise RegraNegocio(f"Funcionário já tem {dados.tipo.replace('_', ' ').lower()} ativo no período")
    if b is None:
        b = Beneficio(filial_id=f.filial_id, funcionario_id=f.id, status="ATIVO")
        db.add(b)
    for campo, valor in dados.model_dump(exclude={"beneficiarios"}).items():
        setattr(b, campo, valor)
    b.competencia_inicio = inicio
    b.beneficiarios.clear()
    db.flush()
    for x in dados.beneficiarios:
        b.beneficiarios.append(Beneficiario(nome=x.nome, cpf=so_digitos(x.cpf) or None, parentesco=x.parentesco,
                                            valor=x.valor))
    db.flush()
    return b


def encerrar_beneficio(db: Session, b: Beneficio, fim: date) -> Beneficio:
    if b.status != "ATIVO":
        raise RegraNegocio("Benefício já encerrado")
    if fim < b.competencia_inicio:
        raise RegraNegocio("Fim anterior ao início")
    b.fim, b.status = fim, "ENCERRADO"
    db.flush()
    return b


def beneficios_na_competencia(db: Session, f: Funcionario, ano: int, mes: int) -> list[Beneficio]:
    ini, fim = date(ano, mes, 1), ultimo_dia_mes(ano, mes)
    return [b for b in db.scalars(select(Beneficio).where(Beneficio.funcionario_id == f.id,
                                                          Beneficio.status.in_(("ATIVO", "ENCERRADO"))))
            if b.competencia_inicio <= fim and (b.fim is None or b.fim >= ini)]


def valor_desconto(b: Beneficio) -> Decimal:
    return q(b.valor_empregado + sum((x.valor for x in b.beneficiarios), ZERO))


# ---- 13º salário por funcionário -----------------------------------------------------------------

def decimo_terceiro(db: Session, filial_id: int, ano: int) -> list[dict]:
    from app.modules.folha.service import _media_variaveis
    fim_ano = date(ano, 12, 31)
    res = []
    for f in db.scalars(select(Funcionario).where(Funcionario.filial_id == filial_id,
                                                  Funcionario.data_admissao <= fim_ano,
                                                  (Funcionario.data_demissao.is_(None)) |
                                                  (Funcionario.data_demissao >= date(ano, 1, 1)))
                        .order_by(Funcionario.matricula)):
        ate = min(fim_ano, f.data_demissao) if f.data_demissao else fim_ano
        avos = calc.avos_13(f.data_admissao, ano, ate)
        media = _media_variaveis(db, f, ano, 11, 11)
        integral = q((f.salario_mensal + media) * avos / 12)
        parcelas = []
        hs = list(db.scalars(select(Holerite).where(
            Holerite.funcionario_id == f.id,
            ((Holerite.ano == ano) & Holerite.tipo.in_(("DECIMO_1", "DECIMO_2", "FERIAS", "RESCISAO"))) |
            ((Holerite.ano == ano + 1) & (Holerite.mes == 1) & (Holerite.tipo == "DECIMO_COMPL")))
            .order_by(Holerite.id)))
        for h in hs:
            itens = {i.codigo: i for i in h.itens}
            if h.tipo == "FERIAS":
                if "080" not in itens:
                    continue
                bruto, desconto = itens["080"].valor, ZERO
                tipo = "ADIANTAMENTO_FERIAS"
                venc = db.get(Ferias, h.ferias_id).data_pagamento if h.ferias_id else None
            elif h.tipo == "RESCISAO":
                if "102" not in itens:
                    continue
                bruto = itens["102"].valor
                desconto = sum((itens[c].valor for c in ("082", "109", "110") if c in itens), ZERO)
                tipo, venc = "RESCISAO", None
            else:
                bruto, desconto = h.proventos, h.descontos
                tipo = {"DECIMO_1": "PRIMEIRA", "DECIMO_2": "SEGUNDA", "DECIMO_COMPL": "COMPLEMENTAR"}[h.tipo]
                folha = db.get(Folha, h.folha_id) if h.folha_id else None
                venc = folha.data_pagamento if folha else None
            parcelas.append({"tipo": tipo, "holerite_id": h.id, "vencimento": venc, "bruto": float(bruto),
                             "desconto": float(desconto), "liquido": float(q(bruto - desconto))})
        inss = sum((i.valor for h in hs for i in h.itens if i.codigo in ("083", "109", "086")), ZERO)
        irrf = sum((i.valor for h in hs for i in h.itens if i.codigo in ("084", "110", "087")), ZERO)
        res.append({"funcionario_id": f.id, "matricula": f.matricula, "nome": f.nome, "ano": ano, "avos": avos,
                    "base_calculo": float(f.salario_mensal), "variaveis_medias": float(media),
                    "integral_previsto": float(integral),
                    "adiantamento": float(sum((p["bruto"] for p in parcelas
                                               if p["tipo"] in ("PRIMEIRA", "ADIANTAMENTO_FERIAS")), 0)),
                    "inss": float(inss), "irrf": float(irrf),
                    "valor_liquido": float(sum((p["liquido"] for p in parcelas), 0)), "parcelas": parcelas})
    return res


# ---- integração da folha com o financeiro ----------------------------------------------------------

def salvar_integracao(db: Session, coligada_id: int, dados) -> IntegracaoFolha:
    from app.modules.cadastros.models import NaturezaFinanceira, Parceiro
    for campo in ("parceiro_salarios_id", "parceiro_inss_id", "parceiro_fgts_id", "parceiro_irrf_id"):
        p = db.get(Parceiro, getattr(dados, campo))
        if p is None or not p.ativo or not p.eh_fornecedor or p.coligada_id not in (None, coligada_id):
            raise RegraNegocio(f"{campo.replace('_id', '').replace('_', ' ')}: parceiro deve ser fornecedor ativo")
    if dados.natureza_id:
        n = db.get(NaturezaFinanceira, dados.natureza_id)
        if n is None or n.tipo != "DESPESA":
            raise RegraNegocio("Natureza deve ser de despesa")
    i = db.scalar(select(IntegracaoFolha).where(IntegracaoFolha.coligada_id == coligada_id))
    if i is None:
        i = IntegracaoFolha(coligada_id=coligada_id)
        db.add(i)
    for campo, valor in dados.model_dump().items():
        setattr(i, campo, valor)
    db.flush()
    return i


def gerar_titulos_folha(db: Session, folha: Folha) -> list:
    """Folha fechada → títulos a pagar: líquido (por funcionário com favorecido próprio ou agrupado) e guias de
    INSS (segurados + patronal), FGTS e IRRF com vencimento no dia 20 do mês seguinte, antecipado para dia útil."""
    from app.modules.financeiro import service as financeiro
    from app.modules.folha.service import resumo
    filial = db.get(Filial, folha.filial_id)
    cfg = db.scalar(select(IntegracaoFolha).where(IntegracaoFolha.coligada_id == filial.coligada_id))
    if cfg is None:
        return []
    if financeiro.titulos_da_origem(db, "FOLHA", folha.id):
        raise RegraNegocio("Títulos desta folha já foram gerados")
    r = resumo(db, folha)
    emissao = min(date.today(), folha.data_pagamento)
    numero = f"{folha.ano % 100:02d}{folha.mes:02d}{folha.id}"
    titulos = []

    def gerar(parceiro_id, valor, venc, prefixo, historico):
        if valor <= 0:
            return
        titulos.extend(financeiro.gerar_titulos(
            db, filial_id=folha.filial_id, tipo="PAGAR", prefixo=prefixo, numero=numero, parceiro_id=parceiro_id,
            natureza_id=cfg.natureza_id, emissao=min(emissao, venc), total=q(valor), vencimentos=[venc],
            origem="FOLHA", origem_id=folha.id, historico=historico[:200]))

    agrupado = ZERO
    for h in db.scalars(select(Holerite).where(Holerite.folha_id == folha.id)):
        f = db.get(Funcionario, h.funcionario_id)
        if cfg.titulo_por_funcionario and f.parceiro_id:
            gerar(f.parceiro_id, h.liquido, folha.data_pagamento, "FOL",
                  f"Líquido {folha.tipo.lower()} {folha.mes:02d}/{folha.ano} {f.matricula} {f.nome}")
        else:
            agrupado += h.liquido
    gerar(cfg.parceiro_salarios_id, agrupado, folha.data_pagamento, "FOL",
          f"Líquido da folha {folha.tipo.lower()} {folha.mes:02d}/{folha.ano}")
    prox = somar_meses(date(folha.ano, folha.mes, 1), 1)
    venc_guia = dia_util_anterior(date(prox.year, prox.month, min(cfg.dia_vencimento_guias, 28)))
    if folha.tipo in ("MENSAL", "DECIMO_2", "DECIMO_COMPL"):
        gerar(cfg.parceiro_inss_id, r["inss"] + r["inss_patronal"], venc_guia, "GPS",
              f"INSS segurados e patronal {folha.mes:02d}/{folha.ano}")
        gerar(cfg.parceiro_irrf_id, r["irrf"], venc_guia, "DARF", f"IRRF folha {folha.mes:02d}/{folha.ano}")
    if folha.tipo != "ADIANTAMENTO":
        gerar(cfg.parceiro_fgts_id, r["fgts"], venc_guia, "FGTS", f"FGTS {folha.tipo.lower()} {folha.mes:02d}/{folha.ano}")
    return titulos


def cancelar_titulos_folha(db: Session, folha: Folha) -> None:
    from app.modules.financeiro import service as financeiro
    financeiro.cancelar_titulos_da_origem(db, "FOLHA", folha.id)
