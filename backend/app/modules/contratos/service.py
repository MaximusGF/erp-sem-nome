"""Regras de contratos e jurídico. Sem commit; a rota confirma.

Integrações pelo serviço do outro domínio: financeiro (`gerar_titulos`), tesouraria (`acumulado`), contábil (`lancar`),
corporativo (`nao_uteis`). O envelope de assinatura do módulo Documentos é apenas lido.
"""
import json
import re
from calendar import monthrange
from datetime import date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, cpf_valido, dividir, q, so_digitos
from app.modules.cadastros.models import Parceiro
from app.modules.contratos.models import (
    Aditivo, AlertaContrato, AndamentoProcesso, AprovacaoContrato, Audiencia, ClausulaContrato, ClausulaModelo,
    CoberturaGarantia, Contrato, EntregaObrigacaoContrato, EventoContrato, GarantiaContratual, ItemMedicaoContrato, MedicaoContrato,
    Obrigacao, ParcelaContrato, ParteContrato, ParteProcesso, PrazoProcessual, Procuracao, ProcessoJudicial,
    ProvisaoProcesso, Reajuste, Renovacao, RescisaoContrato, SignatarioContrato, VersaoContrato,
)
from app.modules.core.models import Usuario
from app.modules.core.service import proximo_numero_coligada

TIPOS = ("PRESTACAO_SERVICO", "FORNECIMENTO", "VENDA", "LOCACAO", "PARCERIA", "CONFIDENCIALIDADE", "OBRA",
         "LICENCIAMENTO", "OUTRO")
AREAS = ("JURIDICO", "FINANCEIRO", "COMERCIAL", "DIRETORIA", "COMPLIANCE")
PERIODOS = {"MENSAL": 1, "BIMESTRAL": 2, "TRIMESTRAL": 3, "SEMESTRAL": 6, "ANUAL": 12}
ANTES_DA_VIGENCIA = ("MINUTA", "EM_REVISAO", "EM_APROVACAO", "APROVADO", "EM_ASSINATURA")
FINAIS = ("ENCERRADO", "RESCINDIDO", "CANCELADO")
LIMITE_ACRESCIMO = Decimal(25)  # % sobre o valor original (referência: Lei 14.133/2021, art. 125)
JANELA_AVISO_DIAS = 30  # a renovação abre 30 dias antes do prazo de aviso


def agora() -> datetime:
    return datetime.now().replace(microsecond=0)


def somar_meses(d: date, meses: int) -> date:
    total = d.year * 12 + d.month - 1 + meses
    ano, mes = divmod(total, 12)
    return date(ano, mes + 1, min(d.day, monthrange(ano, mes + 1)[1]))


def competencia(d: date) -> str:
    return f"{d.year}-{d.month:02d}"


def _json(texto: str | None, padrao):
    try:
        return json.loads(texto) if texto else padrao
    except ValueError:
        return padrao


# ---- cadastros auxiliares ----------------------------------------------------------------------------

def parceiro(db: Session, parceiro_id: int, coligada_id: int, papel: str = "Parceiro") -> Parceiro:
    p = db.get(Parceiro, parceiro_id)
    if p is None or p.coligada_id not in (None, coligada_id):
        raise RegraNegocio(f"{papel} não encontrado")
    if not p.ativo:
        raise RegraNegocio(f"{papel} {p.nome} inativo")
    return p


def usuario(db: Session, usuario_id: int | None, papel: str) -> Usuario:
    u = db.get(Usuario, usuario_id) if usuario_id else None
    if u is None or not u.ativo:
        raise RegraNegocio(f"{papel}: usuário não encontrado ou inativo")
    return u


def evento(db: Session, c: Contrato, acao: str, descricao: str, anterior: str | None = None) -> None:
    db.add(EventoContrato(contrato_id=c.id, data=agora(), usuario_id=db.info.get("usuario_id"), acao=acao,
                          estado_anterior=anterior, estado_posterior=c.estado, descricao=descricao[:500]))


def _mudar(db: Session, c: Contrato, novo: str, acao: str, descricao: str) -> None:
    anterior, c.estado = c.estado, novo
    evento(db, c, acao, descricao, anterior)


def snapshot(db: Session, c: Contrato, origem: str) -> VersaoContrato:
    """Congela a versão atual (cabeçalho, partes e cláusulas) com hash SHA-256 do conteúdo canônico."""
    cab = {k: (str(v) if isinstance(v, (Decimal, date)) else v) for k, v in (
        (col.name, getattr(c, col.name)) for col in Contrato.__table__.columns)
        if k not in ("criado_em", "atualizado_em", "estado")}
    dados = {"contrato": cab,
             "partes": [{"parceiro_id": p.parceiro_id, "papel": p.papel, "representante": p.representante,
                         "documento": p.documento} for p in c.partes],
             "clausulas": [{"ordem": x.ordem, "titulo": x.titulo, "texto": x.texto} for x in c.clausulas]}
    texto = json.dumps(dados, ensure_ascii=False, sort_keys=True)
    v = VersaoContrato(contrato_id=c.id, versao=c.versao, origem=origem, snapshot=texto,
                       sha256=sha256(texto.encode()).hexdigest(), usuario_id=db.info.get("usuario_id"), data=agora())
    db.add(v)
    db.flush()
    return v


def papel_contraparte(c: Contrato) -> str:
    """Na receita a empresa é a contratada (a contraparte contrata); na despesa, o contrário."""
    return "CONTRATANTE" if c.natureza == "RECEITA" else "CONTRATADO"


def tipo_titulo(c: Contrato) -> str:
    return "RECEBER" if c.natureza == "RECEITA" else "PAGAR"


def _gerar_titulo(db: Session, c: Contrato, tipo: str, numero: str, valor: Decimal, vencimento: date, origem: str,
                  origem_id: int, historico: str) -> int:
    from app.modules.financeiro import service as financeiro
    t = financeiro.gerar_titulos(db, filial_id=c.filial_id, tipo=tipo, prefixo="CTR", numero=numero[:20],
                                 parceiro_id=c.contraparte_id, natureza_id=c.natureza_financeira_id,
                                 emissao=date.today(), total=q(valor), vencimentos=[vencimento], origem=origem,
                                 origem_id=origem_id, historico=historico[:200])
    if c.centro_custo_id:
        for x in t:
            x.centro_custo_id = c.centro_custo_id
    db.flush()
    return t[0].id if t else None  # claude-2 — financeiro pode estar desligado


# ---- biblioteca de cláusulas ---------------------------------------------------------------------------

def clausulas_obrigatorias(db: Session, coligada_id: int, tipo: str) -> list[ClausulaModelo]:
    return [m for m in db.scalars(select(ClausulaModelo).where(
        ClausulaModelo.coligada_id == coligada_id, ClausulaModelo.ativo.is_(True),
        ClausulaModelo.obrigatoria.is_(True)).order_by(ClausulaModelo.codigo))
        if not m.tipos_contrato or tipo in m.tipos_contrato.split(",")]


# ---- contrato e minuta (ERP-0303) ------------------------------------------------------------------------

def validar_contrato(db: Session, c: Contrato) -> None:
    if c.tipo_contrato not in TIPOS:
        raise RegraNegocio(f"Tipo de contrato inválido; use {', '.join(TIPOS)}")
    if c.prazo_indeterminado:
        c.vigencia_fim = None
    elif c.vigencia_fim is None:
        raise RegraNegocio("Informe o fim da vigência ou marque prazo indeterminado")
    elif c.vigencia_fim <= c.vigencia_inicio:
        raise RegraNegocio("O fim da vigência deve ser posterior ao início")
    if c.natureza != "SEM_VALOR" and (c.valor_contrato or ZERO) <= 0:
        raise RegraNegocio("Contrato de receita ou despesa exige valor maior que zero")
    if c.moeda != "BRL" and not c.lei_aplicavel:
        raise RegraNegocio("Contrato em moeda estrangeira exige a lei aplicável")
    if c.indice_reajuste:
        if c.periodicidade_reajuste_meses < 12:
            raise RegraNegocio("Reajuste com periodicidade inferior a 12 meses é nulo (Lei 10.192/2001, art. 2º)")
        if c.indice_reajuste == "FIXO" and not c.percentual_fixo_reajuste:
            raise RegraNegocio("Reajuste FIXO exige o percentual")
        c.data_base_reajuste = c.data_base_reajuste or c.vigencia_inicio
    if not (1 <= c.dia_vencimento <= 28):
        raise RegraNegocio("Dia de vencimento entre 1 e 28")
    if c.periodicidade_faturamento not in (*PERIODOS, "UNICA", "MEDICAO"):
        raise RegraNegocio("Periodicidade de faturamento inválida")
    areas = [a for a in c.areas_aprovadoras.split(",") if a]
    if not areas or any(a not in AREAS for a in areas):
        raise RegraNegocio(f"Áreas aprovadoras: use {', '.join(AREAS)}")
    if "JURIDICO" not in areas:
        raise RegraNegocio("A área JURIDICO é obrigatória na aprovação do contrato")
    if not (ZERO <= c.multa_rescisoria_percentual <= 100):
        raise RegraNegocio("Multa rescisória entre 0% e 100%")


def montar_partes(db: Session, c: Contrato, partes: list[dict]) -> None:
    """A empresa é parte pela coligada; as partes externas (contraparte, intervenientes, fiadores) vêm do cadastro."""
    if not partes:
        raise RegraNegocio("Informe as partes do contrato")
    vistos = set()
    c.partes.clear()
    for p in partes:
        parceiro(db, p["parceiro_id"], c.coligada_id, "Parte")
        chave = (p["parceiro_id"], p["papel"])
        if chave in vistos:
            raise RegraNegocio("Parte repetida com o mesmo papel")
        vistos.add(chave)
        if p.get("documento"):
            p["documento"] = so_digitos(p["documento"])
            if not cpf_valido(p["documento"]):
                raise RegraNegocio(f"CPF inválido do representante {p['representante']}")
        c.partes.append(ParteContrato(**p))
    if c.contraparte_id not in [p["parceiro_id"] for p in partes if p["papel"] == papel_contraparte(c)]:
        raise RegraNegocio(f"A contraparte deve constar nas partes como {papel_contraparte(c)}")


def montar_clausulas(db: Session, c: Contrato, clausulas: list[dict]) -> None:
    c.clausulas.clear()
    db.flush()
    usados = set()
    for n, x in enumerate(clausulas, start=1):
        if x.get("modelo_id"):
            m = db.get(ClausulaModelo, x["modelo_id"])
            if m is None or m.coligada_id != c.coligada_id:
                raise RegraNegocio("Cláusula da biblioteca não encontrada")
            usados.add(m.id)
            x["titulo"] = x.get("titulo") or m.titulo
            x["texto"] = x.get("texto") or m.texto
        if not x.get("titulo") or not x.get("texto"):
            raise RegraNegocio(f"Cláusula {n}: informe título e texto")
        c.clausulas.append(ClausulaContrato(ordem=n, modelo_id=x.get("modelo_id"), titulo=x["titulo"], texto=x["texto"]))
    for m in clausulas_obrigatorias(db, c.coligada_id, c.tipo_contrato):
        if m.id not in usados:  # a biblioteca impõe as obrigatórias do tipo
            c.clausulas.append(ClausulaContrato(ordem=len(c.clausulas) + 1, modelo_id=m.id, titulo=m.titulo,
                                                texto=m.texto))


def salvar(db: Session, c: Contrato, dados: dict, partes: list[dict], clausulas: list[dict]) -> Contrato:
    if c.id and c.estado != "MINUTA":
        raise RegraNegocio("Só a minuta pode ser alterada; contrato vigente muda por aditivo")
    for k, v in dados.items():
        setattr(c, k, v)
    parceiro(db, c.contraparte_id, c.coligada_id, "Contraparte")
    usuario(db, c.gestor_id, "Gestor do contrato")
    usuario(db, c.responsavel_juridico_id, "Responsável jurídico")
    validar_contrato(db, c)
    if c.id is None:
        c.numero = proximo_numero_coligada(db, c.coligada_id, "CONTRATO")
        c.numero_interno = c.numero_interno or f"CT-{c.vigencia_inicio.year}-{c.numero:05d}"
        c.valor_atual = c.valor_contrato
        db.add(c)
    elif c.versao == 1:
        c.valor_atual = c.valor_contrato
    if db.scalar(select(Contrato.id).where(Contrato.coligada_id == c.coligada_id,
                                           Contrato.numero_interno == c.numero_interno, Contrato.id != (c.id or 0))):
        raise RegraNegocio(f"Número interno {c.numero_interno} já usado")
    db.flush()
    montar_partes(db, c, partes)
    montar_clausulas(db, c, clausulas)
    db.flush()
    evento(db, c, "SALVAR", f"Minuta versão {c.versao_minuta} salva")
    return c


def enviar_revisao(db: Session, c: Contrato) -> Contrato:
    if c.estado != "MINUTA":
        raise RegraNegocio("Só a minuta segue para revisão jurídica")
    if not c.anexo_minuta:
        raise RegraNegocio("Anexe o arquivo da minuta antes de enviar ao jurídico")
    if not c.clausulas:
        raise RegraNegocio("Minuta sem cláusulas")
    _mudar(db, c, "EM_REVISAO", "ENVIAR_REVISAO", f"Minuta {c.versao_minuta} enviada ao jurídico")
    return c


def parecer_juridico(db: Session, c: Contrato, favoravel: bool, parecer: str, usuario_id: int) -> Contrato:
    if c.estado != "EM_REVISAO":
        raise RegraNegocio("Contrato não está em revisão jurídica")
    if not favoravel:
        _mudar(db, c, "MINUTA", "DEVOLVER", f"Parecer jurídico desfavorável: {parecer}")
        return c
    for a in db.scalars(select(AprovacaoContrato).where(AprovacaoContrato.contrato_id == c.id,
                                                        AprovacaoContrato.decisao == "PENDENTE")):
        db.delete(a)
    for area in c.areas_aprovadoras.split(","):
        ap = AprovacaoContrato(contrato_id=c.id, versao=c.versao, area=area)
        if area == "JURIDICO":
            ap.decisao, ap.usuario_id, ap.data, ap.parecer = "APROVADO", usuario_id, agora(), parecer
        db.add(ap)
    db.flush()
    _mudar(db, c, "EM_APROVACAO", "PARECER_JURIDICO", f"Parecer favorável: {parecer}")
    _talvez_aprovado(db, c)
    return c


def aprovacoes(db: Session, c: Contrato) -> list[AprovacaoContrato]:
    return list(db.scalars(select(AprovacaoContrato).where(AprovacaoContrato.contrato_id == c.id)
                           .order_by(AprovacaoContrato.id)))


def _talvez_aprovado(db: Session, c: Contrato) -> None:
    atuais = [a for a in aprovacoes(db, c) if a.versao == c.versao]
    if atuais and all(a.decisao == "APROVADO" for a in atuais):
        snapshot(db, c, "APROVACAO")
        _mudar(db, c, "APROVADO", "APROVAR", "Todas as áreas aprovaram")


def decidir_aprovacao(db: Session, c: Contrato, area: str, aprovar: bool, parecer: str | None, usuario_id: int
                      ) -> Contrato:
    if c.estado != "EM_APROVACAO":
        raise RegraNegocio("Contrato não está em aprovação")
    ap = next((a for a in aprovacoes(db, c) if a.versao == c.versao and a.area == area and a.decisao == "PENDENTE"),
              None)
    if ap is None:
        raise RegraNegocio(f"Não há aprovação pendente da área {area}")
    if not aprovar and not parecer:
        raise RegraNegocio("Reprovação exige parecer")
    ap.decisao, ap.usuario_id, ap.data, ap.parecer = ("APROVADO" if aprovar else "REPROVADO"), usuario_id, agora(), parecer
    db.flush()
    if not aprovar:
        _mudar(db, c, "MINUTA", "REPROVAR", f"Reprovado pela área {area}: {parecer}")
    else:
        evento(db, c, "APROVAR_AREA", f"Área {area} aprovou")
        _talvez_aprovado(db, c)
    return c


# ---- assinatura (ERP-0305) ---------------------------------------------------------------------------

def signatarios(db: Session, c: Contrato) -> list[SignatarioContrato]:
    return list(db.scalars(select(SignatarioContrato).where(SignatarioContrato.contrato_id == c.id)
                           .order_by(SignatarioContrato.ordem, SignatarioContrato.id)))


def enviar_assinatura(db: Session, c: Contrato, *, fornecedor: str, ordem: str, signatarios_in: list[dict],
                      hash_documento: str | None, envelope_id: int | None) -> Contrato:
    if c.estado != "APROVADO":
        raise RegraNegocio("Só contrato aprovado segue para assinatura")
    if not signatarios_in:
        raise RegraNegocio("Informe os signatários")
    if fornecedor == "ENVELOPE_ERP":
        from app.modules.documentos.models import Envelope
        env = db.get(Envelope, envelope_id) if envelope_id else None
        if env is None or env.coligada_id != c.coligada_id:
            raise RegraNegocio("Envelope de assinatura não encontrado")
        if env.estado in ("CANCELADO", "RECUSADO", "EXPIRADO"):
            raise RegraNegocio(f"Envelope {env.estado.lower()} não pode ser usado")
        hash_documento = env.sha256
        c.envelope_id = env.id
    elif not hash_documento or not re.fullmatch(r"[0-9a-fA-F]{64}", hash_documento):
        raise RegraNegocio("Informe o SHA-256 (64 hexadecimais) da versão final enviada para assinatura")
    emails = [s["email"].lower() for s in signatarios_in]
    if len(set(emails)) != len(emails):
        raise RegraNegocio("Signatário repetido")
    if ordem == "SEQUENCIAL" and len({s["ordem"] for s in signatarios_in}) != len(signatarios_in):
        raise RegraNegocio("No fluxo sequencial cada signatário precisa de uma ordem diferente")
    for s in signatarios(db, c):
        db.delete(s)
    for s in signatarios_in:
        if s.get("documento"):
            s["documento"] = so_digitos(s["documento"])
            if len(s["documento"]) == 11 and not cpf_valido(s["documento"]):
                raise RegraNegocio(f"CPF inválido do signatário {s['nome']}")
        db.add(SignatarioContrato(contrato_id=c.id, **{**s, "email": s["email"].lower()}))
    c.fornecedor_assinatura, c.ordem_assinatura = fornecedor, ordem
    c.hash_documento, c.versao_final = hash_documento.lower(), c.versao
    db.flush()
    _mudar(db, c, "EM_ASSINATURA", "ENVIAR_ASSINATURA",
           f"Versão {c.versao} enviada para assinatura ({fornecedor}); SHA-256 {c.hash_documento}")
    return c


def _concluir_assinatura(db: Session, c: Contrato, data: date) -> None:
    c.data_assinatura = data
    snapshot(db, c, "ASSINATURA")
    _mudar(db, c, "VIGENTE", "ASSINAR", f"Assinaturas concluídas em {data:%d/%m/%Y}; contrato vigente")
    from app.modules.integracoes import fluxos
    fluxos.f16_contrato_vigente(db, c)
    from app.modules.contratos import obrigacoes_modelo  # claude-2 — V10 AUT-085
    obrigacoes_modelo.gerar_rascunhos(db, c)


def registrar_assinatura(db: Session, c: Contrato, signatario_id: int, hash_conferido: str, evidencia: str,
                         data: datetime | None) -> Contrato:
    if c.estado != "EM_ASSINATURA":
        raise RegraNegocio("Contrato não está em assinatura")
    if c.fornecedor_assinatura == "ENVELOPE_ERP":
        raise RegraNegocio("Assinatura pelo envelope do ERP: use sincronizar envelope")
    todos = signatarios(db, c)
    s = next((x for x in todos if x.id == signatario_id), None)
    if s is None:
        raise RegraNegocio("Signatário não encontrado")
    if s.assinou:
        raise RegraNegocio(f"{s.nome} já assinou")
    if c.ordem_assinatura == "SEQUENCIAL" and any(not x.assinou for x in todos if x.ordem < s.ordem):
        raise RegraNegocio("Fluxo sequencial: aguarde a assinatura dos signatários anteriores")
    if hash_conferido.lower() != (c.hash_documento or ""):
        raise RegraNegocio("Falha de integridade: o hash informado não é o da versão enviada para assinatura")
    s.assinou, s.assinado_em, s.evidencia = True, data or agora(), evidencia[:300]
    db.flush()
    evento(db, c, "ASSINATURA", f"{s.nome} assinou; {evidencia}")
    if all(x.assinou for x in todos):
        _concluir_assinatura(db, c, (data or agora()).date())
    return c


def sincronizar_envelope(db: Session, c: Contrato) -> Contrato:
    """Lê o envelope do módulo Documentos e reflete as assinaturas no contrato (somente leitura do envelope)."""
    from app.modules.documentos.models import Envelope, Signatario
    if c.estado != "EM_ASSINATURA" or not c.envelope_id:
        raise RegraNegocio("Contrato sem envelope em assinatura")
    env = db.get(Envelope, c.envelope_id)
    assinados = {s.email.lower(): s for s in db.scalars(select(Signatario).where(Signatario.envelope_id == env.id))
                 if s.estado == "ASSINADO"}
    for s in signatarios(db, c):
        x = assinados.get(s.email)
        if x and not s.assinou:
            s.assinou, s.assinado_em = True, x.data
            s.evidencia = f"Envelope #{env.id}; {x.metodo}; IP {x.ip or '—'}; SHA-256 {x.hash_documento}"[:300]
    db.flush()
    if env.estado in ("CANCELADO", "RECUSADO", "EXPIRADO"):
        _mudar(db, c, "APROVADO", "ENVELOPE_ENCERRADO", f"Envelope {env.estado.lower()}: reenviar para assinatura")
    elif env.estado == "CONCLUIDO" and all(s.assinou for s in signatarios(db, c)):
        _concluir_assinatura(db, c, (env.concluido_em or agora()).date())
    return c


def cancelar(db: Session, c: Contrato, motivo: str) -> Contrato:
    if c.estado not in ANTES_DA_VIGENCIA:
        raise RegraNegocio("Contrato vigente não se cancela: use rescisão ou encerramento")
    c.motivo = motivo
    _mudar(db, c, "CANCELADO", "CANCELAR", motivo)
    return c


def encerrar(db: Session, c: Contrato, hoje: date | None = None) -> Contrato:
    hoje = hoje or date.today()
    if c.estado != "VIGENTE":
        raise RegraNegocio("Só contrato vigente pode ser encerrado")
    if c.vigencia_fim is None or c.vigencia_fim >= hoje:
        raise RegraNegocio("Vigência ainda em curso: para terminar antes do fim use a rescisão")
    pend = db.scalar(select(func.count()).select_from(Obrigacao).where(Obrigacao.contrato_id == c.id,
                                                                     Obrigacao.estado == "PENDENTE"))
    if pend:
        raise RegraNegocio(f"{pend} obrigação(ões) pendente(s): cumpra ou dispense antes de encerrar")
    for p in db.scalars(select(ParcelaContrato).where(ParcelaContrato.contrato_id == c.id,
                                                      ParcelaContrato.estado == "PREVISTA")):
        p.estado = "CANCELADA"
    c.encerrado_em = hoje
    _mudar(db, c, "ENCERRADO", "ENCERRAR", "Fim da vigência sem renovação")
    return c


def faturado(db: Session, c: Contrato) -> Decimal:
    parcelas = db.scalar(select(func.coalesce(func.sum(ParcelaContrato.valor), 0)).where(
        ParcelaContrato.contrato_id == c.id, ParcelaContrato.estado == "FATURADA"))
    medicoes = db.scalar(select(func.coalesce(func.sum(MedicaoContrato.valor_medido), 0)).where(
        MedicaoContrato.contrato_id == c.id, MedicaoContrato.estado.in_(("APROVADA", "FATURADA"))))
    return q(Decimal(parcelas or 0) + Decimal(medicoes or 0))


# ---- cronograma de faturamento --------------------------------------------------------------------------

def parcelas(db: Session, c: Contrato) -> list[ParcelaContrato]:
    return list(db.scalars(select(ParcelaContrato).where(ParcelaContrato.contrato_id == c.id)
                           .order_by(ParcelaContrato.numero)))


def gerar_cronograma(db: Session, c: Contrato) -> list[ParcelaContrato]:
    """(Re)gera as parcelas previstas: o saldo não faturado dividido pelas competências restantes da vigência."""
    if c.estado not in ("APROVADO", "EM_ASSINATURA", "VIGENTE"):
        raise RegraNegocio("Cronograma de faturamento só para contrato aprovado ou vigente")
    if c.natureza == "SEM_VALOR":
        raise RegraNegocio("Contrato sem valor não tem faturamento")
    if c.periodicidade_faturamento == "MEDICAO":
        raise RegraNegocio("Contrato faturado por medição: registre as medições")
    todas = parcelas(db, c)
    for p in todas:
        if p.estado == "PREVISTA":
            db.delete(p)
    db.flush()
    feitas = [p for p in todas if p.estado == "FATURADA"]
    saldo = q(c.valor_atual - sum((p.valor for p in feitas), ZERO))
    if saldo <= 0:
        raise RegraNegocio("Contrato sem saldo a faturar")
    fim = c.vigencia_fim or somar_meses(c.vigencia_inicio, 12)
    passo = PERIODOS.get(c.periodicidade_faturamento, 1)
    if feitas:
        inicio = somar_meses(max(date.fromisoformat(p.competencia + "-01") for p in feitas), passo)
    else:
        inicio = c.vigencia_inicio.replace(day=1)
    comps = []
    if c.periodicidade_faturamento == "UNICA":
        comps = [inicio]
    else:
        d = inicio
        while d <= fim:
            comps.append(d)
            d = somar_meses(d, passo)
    if not comps:
        raise RegraNegocio("Nenhuma competência restante na vigência")
    proximo = max((p.numero for p in todas if p.estado != "PREVISTA"), default=0)
    novas = []
    for n, (d, valor) in enumerate(zip(comps, dividir(saldo, len(comps))), start=proximo + 1):
        venc = somar_meses(d, 1).replace(day=c.dia_vencimento)
        p = ParcelaContrato(contrato_id=c.id, numero=n, competencia=competencia(d), vencimento=venc, valor=valor)
        db.add(p)
        novas.append(p)
    db.flush()
    evento(db, c, "CRONOGRAMA", f"{len(novas)} parcela(s) previstas somando {saldo}")
    return novas


def faturar_parcela(db: Session, c: Contrato, p: ParcelaContrato) -> ParcelaContrato:
    if c.estado != "VIGENTE":
        raise RegraNegocio("Só contrato vigente fatura parcelas")
    if p.estado != "PREVISTA":
        raise RegraNegocio(f"Parcela {p.numero} já {p.estado.lower()}")
    anteriores = [x for x in parcelas(db, c) if x.numero < p.numero and x.estado == "PREVISTA"]
    if anteriores:
        raise RegraNegocio(f"Fature antes a parcela {anteriores[0].numero}")
    p.titulo_id = _gerar_titulo(db, c, tipo_titulo(c), f"{c.numero}-{p.numero}", p.valor, p.vencimento, "CONTRATO",
                                p.id, f"Contrato {c.numero_interno} parcela {p.numero} ({p.competencia})")
    p.estado = "FATURADA"
    evento(db, c, "FATURAR", f"Parcela {p.numero} faturada: {p.valor}")
    return p


# ---- obrigações (ERP-0304) -------------------------------------------------------------------------------

def validar_obrigacao(db: Session, c: Contrato, o: Obrigacao) -> None:
    if c.estado in FINAIS:
        raise RegraNegocio(f"Contrato {c.estado.lower()} não recebe obrigações")
    usuario(db, o.responsavel_id, "Responsável pelo cumprimento")
    if o.prazo < c.vigencia_inicio or (c.vigencia_fim and o.prazo > c.vigencia_fim):
        raise RegraNegocio("O prazo da obrigação deve estar dentro da vigência do contrato")
    for e in o.entregas:
        if e.prazo > o.prazo:
            raise RegraNegocio(f"Entrega '{e.entregavel}' com prazo depois do prazo da obrigação")
    if o.multa_por_descumprimento < 0:
        raise RegraNegocio("Multa não pode ser negativa")


def cumprir(db: Session, c: Contrato, o: Obrigacao, evidencia: str | None, data: date) -> Obrigacao:
    if o.estado != "PENDENTE":
        raise RegraNegocio(f"Obrigação já {o.estado.lower()}")
    if o.evidencia_prevista and not evidencia:
        raise RegraNegocio(f"Anexe a evidência prevista: {o.evidencia_prevista}")
    if len((evidencia or "").strip()) < 5:  # v5 22-07: cumprida com evidência, não só por status manual
        raise RegraNegocio("Registre a evidência do cumprimento (documento, protocolo ou relato com 5+ caracteres)")
    abertas = [e.entregavel for e in o.entregas if not e.aceita]
    if abertas:
        raise RegraNegocio(f"Entregas sem aceite: {', '.join(abertas)}")
    o.estado, o.evidencia, o.cumprida_em = "CUMPRIDA", evidencia, data
    passo = {"MENSAL": 1, "TRIMESTRAL": 3, "ANUAL": 12}.get(o.recorrencia)
    if passo:
        prox = somar_meses(o.prazo, passo)
        if c.vigencia_fim is None or prox <= c.vigencia_fim:
            db.add(Obrigacao(contrato_id=c.id, clausula=o.clausula, versao=c.versao, obrigacao=o.obrigacao,
                             parte=o.parte, responsavel_id=o.responsavel_id, prazo=prox, recorrencia=o.recorrencia,
                             evidencia_prevista=o.evidencia_prevista,
                             multa_por_descumprimento=o.multa_por_descumprimento))
    db.flush()
    evento(db, c, "OBRIGACAO", f"Obrigação da cláusula {o.clausula} cumprida")
    return o


def descumprir(db: Session, c: Contrato, o: Obrigacao, motivo: str, aplicar_multa: bool) -> Obrigacao:
    if o.estado != "PENDENTE":
        raise RegraNegocio(f"Obrigação já {o.estado.lower()}")
    o.estado, o.observacao = "DESCUMPRIDA", motivo
    if aplicar_multa:
        if o.multa_por_descumprimento <= 0:
            raise RegraNegocio("A obrigação não prevê multa")
        if c.estado != "VIGENTE":
            raise RegraNegocio("Multa só em contrato vigente")
        o.multa_aplicada = o.multa_por_descumprimento
        tipo = "RECEBER" if o.parte == papel_contraparte(c) else "PAGAR"
        _gerar_titulo(db, c, tipo, f"M{c.numero}-{o.id}", o.multa_aplicada, date.today() + timedelta(days=30),
                      "CONTRATO_MULTA", o.id, f"Multa contratual cláusula {o.clausula} — {c.numero_interno}")
    db.flush()
    evento(db, c, "OBRIGACAO", f"Obrigação da cláusula {o.clausula} descumprida: {motivo}")
    return o


# ---- aditivos (ERP-0306) ---------------------------------------------------------------------------------

def validar_aditivo(db: Session, c: Contrato, a: Aditivo) -> None:
    if c.estado != "VIGENTE":
        raise RegraNegocio("Aditivo só em contrato vigente")
    if a.tipo_aditivo in ("PRAZO", "MISTO"):
        if not a.novo_prazo:
            raise RegraNegocio("Aditivo de prazo exige o novo prazo")
        if c.vigencia_fim and a.novo_prazo <= c.vigencia_fim:
            raise RegraNegocio("O novo prazo deve ser posterior ao fim atual da vigência")
    if a.tipo_aditivo in ("VALOR", "MISTO") or a.novo_valor is not None:
        if a.novo_valor is None or a.novo_valor <= 0:
            raise RegraNegocio("Informe o novo valor do contrato")
        if a.novo_valor == c.valor_atual:
            raise RegraNegocio("O novo valor é igual ao atual")
        minimo = faturado(db, c)
        if a.novo_valor < minimo:
            raise RegraNegocio(f"Novo valor abaixo do já faturado/medido ({minimo})")
        acrescimo = (a.novo_valor - c.valor_contrato) * 100 / c.valor_contrato if c.valor_contrato else ZERO
        if acrescimo > LIMITE_ACRESCIMO and not a.autorizacao_excepcional:
            raise RegraNegocio(f"Acréscimo acumulado de {q(acrescimo)}% excede {LIMITE_ACRESCIMO}% do valor original: "
                               "exige autorização excepcional")
    if a.tipo_aditivo in ("CLAUSULA", "ESCOPO") and not a.alteracao_clausula:
        raise RegraNegocio("Descreva a alteração de cláusula ou de escopo")


def aprovar_aditivo(db: Session, c: Contrato, a: Aditivo, parecer: str, usuario_id: int) -> Aditivo:
    if a.estado != "RASCUNHO":
        raise RegraNegocio("Aditivo já decidido")
    validar_aditivo(db, c, a)
    hoje = date.today()
    alteracoes = []
    if a.novo_prazo:
        alteracoes.append({"campo": "vigencia_fim", "anterior": str(c.vigencia_fim), "novo": str(a.novo_prazo),
                           "data_vigencia": str(hoje)})
        c.vigencia_fim, c.prazo_indeterminado = a.novo_prazo, False
    if a.novo_valor is not None:
        alteracoes.append({"campo": "valor_atual", "anterior": str(c.valor_atual), "novo": str(a.novo_valor),
                           "data_vigencia": str(hoje)})
        c.valor_atual = q(a.novo_valor)
    if a.alteracao_clausula:
        alteracoes.append({"campo": "clausulas", "anterior": None, "novo": a.alteracao_clausula[:200],
                           "data_vigencia": str(hoje)})
        c.clausulas.append(ClausulaContrato(ordem=len(c.clausulas) + 1, titulo=f"Aditivo {a.numero}",
                                            texto=a.alteracao_clausula))
    c.versao += 1
    a.estado, a.aprovacao, a.aprovado_por, a.aprovado_em = "APROVADO", parecer, usuario_id, agora()
    a.versao_resultante, a.alteracoes = c.versao, json.dumps(alteracoes, ensure_ascii=False)
    db.flush()
    snapshot(db, c, "ADITIVO")
    evento(db, c, "ADITIVO", f"Aditivo {a.numero} ({a.tipo_aditivo}) aplicado; versão {c.versao}")
    if any(p.estado == "PREVISTA" for p in parcelas(db, c)):
        gerar_cronograma(db, c)  # redistribui o novo saldo pela nova vigência
    return a


# ---- reajuste (ERP-0307) ---------------------------------------------------------------------------------

def calcular_reajuste(db: Session, c: Contrato, hoje: date | None = None) -> Reajuste:
    hoje = hoje or date.today()
    if c.estado != "VIGENTE":
        raise RegraNegocio("Reajuste só em contrato vigente")
    if not c.indice_reajuste:
        raise RegraNegocio("Contrato sem índice de reajuste")
    base = c.data_base_reajuste or c.vigencia_inicio
    aniversario = somar_meses(base, c.periodicidade_reajuste_meses)
    if hoje < aniversario:
        raise RegraNegocio(f"Reajuste só a partir de {aniversario:%d/%m/%Y}: periodicidade mínima de "
                           f"{c.periodicidade_reajuste_meses} meses desde a data-base")
    if db.scalar(select(Reajuste.id).where(Reajuste.contrato_id == c.id, Reajuste.data_base == base,
                                           Reajuste.estado != "CANCELADO")):
        raise RegraNegocio("Já existe reajuste para esta data-base")
    comp_ini = competencia(base)
    comp_fim = competencia(somar_meses(base, c.periodicidade_reajuste_meses - 1))
    if c.indice_reajuste == "FIXO":
        indice = Decimal(c.percentual_fixo_reajuste)
    else:
        from app.modules.tesouraria import service as tesouraria
        indice = tesouraria.acumulado(db, c.indice_reajuste, comp_ini, comp_fim)
    fator = 1 + indice / 100
    itens = []
    for p in parcelas(db, c):
        if p.estado == "PREVISTA" and p.vencimento >= aniversario:
            itens.append({"item": f"Parcela {p.numero} ({p.competencia})", "parcela_id": p.id,
                          "valor_base": float(p.valor), "indice": float(q(indice, 4)),
                          "novo_valor": float(q(p.valor * fator))})
    if not itens:
        saldo = q(c.valor_atual - faturado(db, c))
        if saldo <= 0:
            raise RegraNegocio("Contrato sem saldo a reajustar")
        itens.append({"item": "Saldo contratual", "parcela_id": None, "valor_base": float(saldo),
                      "indice": float(q(indice, 4)), "novo_valor": float(q(saldo * fator))})
    delta = sum((Decimal(str(i["novo_valor"])) - Decimal(str(i["valor_base"])) for i in itens), ZERO)
    r = Reajuste(contrato_id=c.id, indice=c.indice_reajuste, data_base=base, periodicidade=c.periodicidade_reajuste_meses,
                 competencia_inicio=comp_ini, competencia_fim=comp_fim, indice_realizado=q(indice, 6),
                 valor_anterior=c.valor_atual, valor_novo=q(c.valor_atual + delta), itens=json.dumps(itens))
    db.add(r)
    db.flush()
    return r


def aplicar_reajuste(db: Session, c: Contrato, r: Reajuste, autorizacao: str, usuario_id: int) -> Reajuste:
    if r.estado != "CALCULADO":
        raise RegraNegocio("Reajuste já aplicado ou cancelado")
    if c.estado != "VIGENTE":
        raise RegraNegocio("Contrato não está vigente")
    for i in _json(r.itens, []):
        if i.get("parcela_id"):
            p = db.get(ParcelaContrato, i["parcela_id"])
            if p.estado != "PREVISTA":
                raise RegraNegocio(f"Parcela {p.numero} já faturada após o cálculo: recalcule o reajuste")
            p.valor = q(Decimal(str(i["novo_valor"])))
    c.valor_atual = r.valor_novo
    c.data_base_reajuste = somar_meses(r.data_base, r.periodicidade)
    c.versao += 1
    r.estado, r.autorizacao, r.autorizado_por, r.aplicado_em = "APLICADO", autorizacao, usuario_id, agora()
    db.flush()
    snapshot(db, c, "REAJUSTE")
    evento(db, c, "REAJUSTE", f"Reajuste {r.indice} de {q(r.indice_realizado, 4)}% aplicado: {r.valor_anterior} → "
                              f"{r.valor_novo}")
    return r


# ---- medições contratuais (ERP-0308) ---------------------------------------------------------------------

def montar_medicao(db: Session, c: Contrato, m: MedicaoContrato, itens: list[dict]) -> None:
    if c.estado != "VIGENTE":
        raise RegraNegocio("Medição só em contrato vigente")
    if m.estado != "RASCUNHO":
        raise RegraNegocio("Só medição em rascunho pode ser alterada")
    if not itens:
        raise RegraNegocio("Informe os itens medidos")
    m.itens.clear()
    for i in itens:
        m.itens.append(ItemMedicaoContrato(servico=i["servico"], quantidade=i["quantidade"], preco=i["preco"],
                                           valor=q(Decimal(i["quantidade"]) * Decimal(i["preco"]))))
    m.valor_medido = q(sum((i.valor for i in m.itens), ZERO))
    m.valor_liquido = q(m.valor_medido - m.desconto_penalidade - m.retencao)
    if m.valor_liquido <= 0:
        raise RegraNegocio("Descontos e retenções não podem consumir todo o valor medido")
    outras = db.scalar(select(func.coalesce(func.sum(MedicaoContrato.valor_medido), 0)).where(
        MedicaoContrato.contrato_id == c.id, MedicaoContrato.estado != "CANCELADA",
        MedicaoContrato.id != (m.id or 0)))
    parcelas_fat = db.scalar(select(func.coalesce(func.sum(ParcelaContrato.valor), 0)).where(
        ParcelaContrato.contrato_id == c.id, ParcelaContrato.estado == "FATURADA"))
    saldo = q(c.valor_atual - Decimal(outras or 0) - Decimal(parcelas_fat or 0))
    if m.valor_medido > saldo:
        raise RegraNegocio(f"Medição de {m.valor_medido} excede o saldo do contrato ({saldo})")


def aprovar_medicao(db: Session, c: Contrato, m: MedicaoContrato, usuario_id: int, admin: bool) -> MedicaoContrato:
    if m.estado != "RASCUNHO":
        raise RegraNegocio("Medição não está em rascunho")
    if usuario_id != c.gestor_id and not admin:
        raise RegraNegocio("O aceite da medição é do gestor do contrato")
    m.estado, m.aceite_gestor_id, m.aceite_em = "APROVADA", usuario_id, agora()
    evento(db, c, "MEDICAO", f"Medição {m.numero} aceita: {m.valor_medido}")
    return m


def faturar_medicao(db: Session, c: Contrato, m: MedicaoContrato) -> MedicaoContrato:
    if m.estado != "APROVADA":
        raise RegraNegocio("Só medição aprovada pelo gestor é faturada")
    venc = m.vencimento or somar_meses(date.today(), 1).replace(day=c.dia_vencimento)
    m.titulo_id = _gerar_titulo(db, c, tipo_titulo(c), f"MD{c.numero}-{m.numero}", m.valor_liquido, venc,
                                "CONTRATO_MEDICAO", m.id,
                                f"Medição {m.numero} {m.competencia} — {c.numero_interno}"
                                + (f" NF {m.nota_fiscal}" if m.nota_fiscal else ""))
    m.estado = "FATURADA"
    evento(db, c, "MEDICAO", f"Medição {m.numero} faturada: líquido {m.valor_liquido}")
    return m


# ---- renovações e alertas (ERP-0309) --------------------------------------------------------------------

def _alerta(db: Session, c_coligada: int, contrato_id: int | None, tipo: str, referencia: str, prazo: date,
            destinatario_id: int | None, descricao: str) -> bool:
    if db.scalar(select(AlertaContrato.id).where(AlertaContrato.tipo == tipo, AlertaContrato.referencia == referencia,
                                                 AlertaContrato.prazo == prazo)):
        return False
    db.add(AlertaContrato(coligada_id=c_coligada, contrato_id=contrato_id, tipo=tipo, referencia=referencia,
                          prazo=prazo, destinatario_id=destinatario_id, descricao=descricao[:300], criado_em=agora()))
    db.flush()
    return True


def renovacao_aberta(db: Session, c: Contrato) -> Renovacao | None:
    return db.scalar(select(Renovacao).where(Renovacao.contrato_id == c.id, Renovacao.estado == "ABERTA"))


def _aplicar_renovacao(db: Session, c: Contrato, r: Renovacao) -> None:
    meses_extra = max(1, (r.nova_vigencia.year - r.fim_atual.year) * 12 + r.nova_vigencia.month - r.fim_atual.month)
    previstas = [p for p in parcelas(db, c) if p.estado != "CANCELADA"]
    if previstas and c.periodicidade_faturamento in PERIODOS:
        ultima = previstas[-1]
        passo = PERIODOS[c.periodicidade_faturamento]
        d, n, acrescimo = date.fromisoformat(ultima.competencia + "-01"), ultima.numero, ZERO
        while True:
            d = somar_meses(d, passo)
            if d > r.nova_vigencia:
                break
            n += 1
            db.add(ParcelaContrato(contrato_id=c.id, numero=n, competencia=competencia(d),
                                   vencimento=somar_meses(d, 1).replace(day=c.dia_vencimento), valor=ultima.valor))
            acrescimo += ultima.valor
        c.valor_atual = q(c.valor_atual + acrescimo)
    elif c.natureza != "SEM_VALOR" and c.vigencia_fim:
        duracao = max(1, (c.vigencia_fim.year - c.vigencia_inicio.year) * 12 + c.vigencia_fim.month
                      - c.vigencia_inicio.month)
        c.valor_atual = q(c.valor_atual + c.valor_atual * meses_extra / duracao)
    c.vigencia_fim, c.versao = r.nova_vigencia, c.versao + 1
    r.estado = "APLICADA"
    db.flush()
    snapshot(db, c, "RENOVACAO")
    evento(db, c, "RENOVAR", f"Vigência renovada até {r.nova_vigencia:%d/%m/%Y}")


def decidir_renovacao(db: Session, c: Contrato, r: Renovacao, decisao: str, nova_vigencia: date | None,
                      negociacao: str | None, usuario_id: int) -> Renovacao:
    if r.estado != "ABERTA":
        raise RegraNegocio("Renovação já concluída")
    if c.estado != "VIGENTE":
        raise RegraNegocio("Contrato não está vigente")
    r.decisao, r.negociacao, r.decidido_por, r.decidido_em = decisao, negociacao, usuario_id, agora()
    if decisao == "RENOVAR":
        if not nova_vigencia or nova_vigencia <= r.fim_atual:
            raise RegraNegocio("A nova vigência deve ser posterior ao fim atual")
        r.nova_vigencia = nova_vigencia
        _aplicar_renovacao(db, c, r)
    elif decisao == "NAO_RENOVAR":
        if r.renovacao_automatica and date.today() > r.prazo_aviso:
            raise RegraNegocio(f"Prazo de aviso encerrado em {r.prazo_aviso:%d/%m/%Y}: a renovação automática já "
                               "ocorreu ou deve ser negociada")
        r.estado = "ENCERRADA"
        evento(db, c, "NAO_RENOVAR", "Decisão de não renovar; o contrato encerra no fim da vigência")
    elif not negociacao:
        raise RegraNegocio("Registre o andamento da negociação")
    db.flush()
    return r


def verificar_vencimentos(db: Session, coligada_id: int, hoje: date | None = None) -> dict:
    """Rotina diária: abre renovações, renova automaticamente e gera os alertas (idempotente)."""
    hoje = hoje or date.today()
    abertas, renovados, alertas = 0, 0, 0
    for c in db.scalars(select(Contrato).where(Contrato.coligada_id == coligada_id, Contrato.estado == "VIGENTE",
                                               Contrato.vigencia_fim.is_not(None))):
        aviso = c.vigencia_fim - timedelta(days=c.prazo_aviso_dias)
        r = renovacao_aberta(db, c)
        if r is None and hoje >= aviso - timedelta(days=JANELA_AVISO_DIAS) and not db.scalar(
                select(Renovacao.id).where(Renovacao.contrato_id == c.id, Renovacao.fim_atual == c.vigencia_fim)):
            r = Renovacao(contrato_id=c.id, fim_atual=c.vigencia_fim, prazo_aviso=aviso,
                          renovacao_automatica=c.renovacao_automatica)
            db.add(r)
            db.flush()
            abertas += 1
        if r is not None and r.estado == "ABERTA":
            alertas += _alerta(db, coligada_id, c.id, "AVISO", f"CTR:{c.id}", aviso, c.gestor_id,
                               f"Contrato {c.numero_interno}: decidir renovação até {aviso:%d/%m/%Y}")
            if r.renovacao_automatica and hoje > aviso and r.decisao == "PENDENTE":
                duracao = max(1, (c.vigencia_fim.year - c.vigencia_inicio.year) * 12 + c.vigencia_fim.month
                              - c.vigencia_inicio.month)
                r.decisao, r.nova_vigencia = "RENOVAR", somar_meses(c.vigencia_fim, min(duracao, 12))
                r.negociacao = "Renovação automática: prazo de aviso transcorrido sem manifestação"
                _aplicar_renovacao(db, c, r)
                renovados += 1
        if c.vigencia_fim < hoje and c.estado == "VIGENTE":
            alertas += _alerta(db, coligada_id, c.id, "VENCIMENTO", f"CTR:{c.id}", c.vigencia_fim, c.gestor_id,
                               f"Contrato {c.numero_interno} com vigência vencida: renovar ou encerrar")
    for o, c in db.execute(select(Obrigacao, Contrato).join(Contrato, Contrato.id == Obrigacao.contrato_id).where(
            Contrato.coligada_id == coligada_id, Obrigacao.estado == "PENDENTE",
            Obrigacao.prazo <= hoje + timedelta(days=7))):
        alertas += _alerta(db, coligada_id, c.id, "OBRIGACAO", f"OBR:{o.id}", o.prazo, o.responsavel_id,
                           f"{c.numero_interno} cláusula {o.clausula}: obrigação "
                           f"{'vencida' if o.prazo < hoje else 'vence'} em {o.prazo:%d/%m/%Y}")
    for g, c in db.execute(select(GarantiaContratual, Contrato).join(Contrato, Contrato.id == GarantiaContratual.contrato_id).where(
            Contrato.coligada_id == coligada_id, GarantiaContratual.estado == "ATIVA",
            GarantiaContratual.vencimento <= hoje + timedelta(days=30))):
        alertas += _alerta(db, coligada_id, c.id, "GARANTIA", f"GAR:{g.id}", g.vencimento, c.gestor_id,
                           f"{c.numero_interno}: garantia {g.tipo_garantia} de {g.emissor} vence em "
                           f"{g.vencimento:%d/%m/%Y}")
    for p in db.scalars(select(Procuracao).where(Procuracao.coligada_id == coligada_id, Procuracao.estado == "VIGENTE",
                                                 Procuracao.validade.is_not(None),
                                                 Procuracao.validade <= hoje + timedelta(days=30))):
        alertas += _alerta(db, coligada_id, p.contrato_id, "PROCURACAO", f"PRC:{p.id}", p.validade, None,
                           f"Procuração de {p.outorgado_nome} vence em {p.validade:%d/%m/%Y}")
    for pr, pc in db.execute(select(PrazoProcessual, ProcessoJudicial).join(
            ProcessoJudicial, ProcessoJudicial.id == PrazoProcessual.processo_id).where(
            ProcessoJudicial.coligada_id == coligada_id, PrazoProcessual.estado == "ABERTO",
            PrazoProcessual.vencimento <= hoje + timedelta(days=5))):
        alertas += _alerta(db, coligada_id, pc.contrato_id, "PRAZO_PROCESSUAL", f"PRZ:{pr.id}", pr.vencimento,
                           pr.responsavel_id, f"Processo {pc.numero_cnj}: {pr.descricao} vence em "
                                              f"{pr.vencimento:%d/%m/%Y}")
    db.flush()
    return {"renovacoes_abertas": abertas, "renovados_automaticamente": renovados, "alertas_gerados": alertas}


# ---- garantias e seguros (ERP-0310) ----------------------------------------------------------------------

def situacao_garantia(g: GarantiaContratual, hoje: date | None = None) -> str:
    hoje = hoje or date.today()
    if g.estado != "ATIVA":
        return g.estado
    if g.vencimento < hoje:
        return "VENCIDA"
    if g.vencimento <= hoje + timedelta(days=30):
        return "A_VENCER"
    return "VIGENTE"


def validar_garantia(db: Session, c: Contrato, g: GarantiaContratual) -> None:
    if c.estado in FINAIS:
        raise RegraNegocio(f"Contrato {c.estado.lower()} não recebe garantias")
    if g.vencimento <= g.data_inicio:
        raise RegraNegocio("O vencimento da garantia deve ser posterior ao início")
    if g.valor_garantia <= 0:
        raise RegraNegocio("Valor da garantia deve ser positivo")
    if g.tipo_garantia in ("CAUCAO", "SEGURO_GARANTIA", "FIANCA_BANCARIA", "TITULO_PUBLICO") and c.vigencia_fim \
            and g.vencimento < c.vigencia_fim:
        raise RegraNegocio(f"GarantiaContratual de execução deve cobrir a vigência do contrato (até {c.vigencia_fim:%d/%m/%Y})")
    for cob in g.coberturas:
        if cob.limite > g.valor_garantia:
            raise RegraNegocio(f"Cobertura '{cob.risco}' com limite acima do valor da garantia")
        if cob.vigencia > g.vencimento:
            raise RegraNegocio(f"Cobertura '{cob.risco}' com vigência além do vencimento da apólice")


def liberar_garantia(db: Session, c: Contrato, g: GarantiaContratual, motivo: str) -> GarantiaContratual:
    if g.estado != "ATIVA":
        raise RegraNegocio("GarantiaContratual não está ativa")
    if c.estado == "VIGENTE" and "SUBSTITU" not in motivo.upper():
        raise RegraNegocio("Contrato vigente: a garantia só é liberada por substituição")
    g.estado, g.motivo = ("SUBSTITUIDA" if c.estado == "VIGENTE" else "LIBERADA"), motivo
    evento(db, c, "GARANTIA", f"GarantiaContratual {g.tipo_garantia} {g.estado.lower()}: {motivo}")
    return g


def executar_garantia(db: Session, c: Contrato, g: GarantiaContratual, valor: Decimal, motivo: str) -> GarantiaContratual:
    if g.estado != "ATIVA" or g.sentido != "RECEBIDA":
        raise RegraNegocio("Só garantia recebida e ativa pode ser executada")
    if valor <= 0 or valor > g.valor_garantia:
        raise RegraNegocio("Valor executado deve ser positivo e até o valor da garantia")
    if situacao_garantia(g) == "VENCIDA":
        raise RegraNegocio("GarantiaContratual vencida não pode ser executada")
    g.titulo_id = _gerar_titulo(db, c, "RECEBER", f"G{c.numero}-{g.id}", valor, date.today() + timedelta(days=30),
                                "CONTRATO_GARANTIA", g.id, f"Execução de garantia {g.emissor} — {c.numero_interno}")
    g.estado, g.motivo = "EXECUTADA", motivo
    evento(db, c, "GARANTIA", f"GarantiaContratual executada em {valor}: {motivo}")
    return g


# ---- rescisão (ERP-0311) ---------------------------------------------------------------------------------

DEVEDOR = {"INADIMPLEMENTO_CONTRAPARTE": "CONTRAPARTE", "INADIMPLEMENTO_PROPRIO": "EMPRESA"}


def apurar_rescisao(db: Session, c: Contrato, r: RescisaoContrato) -> None:
    """Multa = % rescisório × valor não executado, limitada ao valor da obrigação principal (CC, art. 412)."""
    if r.motivo_rescisao == "AMIGAVEL":
        r.devedor_multa, r.percentual_multa = None, ZERO
    elif r.motivo_rescisao == "UNILATERAL":
        r.devedor_multa = "EMPRESA" if r.iniciativa == "EMPRESA" else "CONTRAPARTE"
        r.percentual_multa = c.multa_rescisoria_percentual
    elif r.motivo_rescisao in DEVEDOR:
        r.devedor_multa, r.percentual_multa = DEVEDOR[r.motivo_rescisao], c.multa_rescisoria_percentual
    else:  # caso fortuito/força maior (CC, art. 393): sem multa
        r.devedor_multa, r.percentual_multa = None, ZERO
    r.base_multa = max(q(c.valor_atual - faturado(db, c)), ZERO)
    r.multas = min(q(r.base_multa * r.percentual_multa / 100), c.valor_atual)
    from app.modules.financeiro.models import Titulo
    ids_parcelas = [p.id for p in parcelas(db, c)]
    ids_medicoes = list(db.scalars(select(MedicaoContrato.id).where(MedicaoContrato.contrato_id == c.id)))
    saldo = ZERO
    for origem, ids in (("CONTRATO", ids_parcelas), ("CONTRATO_MEDICAO", ids_medicoes)):
        if ids:
            saldo += Decimal(db.scalar(select(func.coalesce(func.sum(Titulo.saldo), 0)).where(
                Titulo.origem == origem, Titulo.origem_id.in_(ids), Titulo.status.in_(("ABERTO", "PARCIAL")))) or 0)
    r.pendencias_financeiras = q(saldo)
    pend = [{"obrigacao": f"Cláusula {o.clausula}: {o.obrigacao[:80]}", "valor": float(o.multa_por_descumprimento),
             "responsavel": db.get(Usuario, o.responsavel_id).nome, "prazo": str(o.prazo)}
            for o in db.scalars(select(Obrigacao).where(Obrigacao.contrato_id == c.id, Obrigacao.estado == "PENDENTE"))]
    pend += [{"obrigacao": f"Parcela {p.numero} prevista ({p.competencia}) será cancelada", "valor": float(p.valor),
              "responsavel": "Financeiro", "prazo": str(p.vencimento)} for p in parcelas(db, c) if p.estado == "PREVISTA"]
    r.pendencias = json.dumps(pend, ensure_ascii=False)
    gar = [f"{g.tipo_garantia} {g.emissor} ({g.valor_garantia})" for g in db.scalars(
        select(GarantiaContratual).where(GarantiaContratual.contrato_id == c.id, GarantiaContratual.estado == "ATIVA"))]
    r.devolucoes = ("Liberar garantias: " + "; ".join(gar))[:500] if gar else r.devolucoes


def aprovar_rescisao(db: Session, c: Contrato, r: RescisaoContrato, parecer: str, usuario_id: int) -> RescisaoContrato:
    if r.estado != "RASCUNHO":
        raise RegraNegocio("Rescisão não está em rascunho")
    if not r.documento_rescisao:
        raise RegraNegocio("Anexe o termo de rescisão/distrato antes da aprovação jurídica")
    apurar_rescisao(db, c, r)
    r.estado, r.aprovacao_juridica, r.aprovado_por, r.aprovado_em = "APROVADA", parecer, usuario_id, agora()
    evento(db, c, "RESCISAO", f"Rescisão aprovada pelo jurídico: multa {r.multas}")
    return r


def efetivar_rescisao(db: Session, c: Contrato, r: RescisaoContrato) -> RescisaoContrato:
    if r.estado != "APROVADA":
        raise RegraNegocio("Rescisão precisa de aprovação jurídica")
    if c.estado != "VIGENTE":
        raise RegraNegocio("Contrato não está vigente")
    if r.data_efetiva > date.today():
        raise RegraNegocio("A rescisão só é efetivada na data efetiva")
    apurar_rescisao(db, c, r)
    for p in parcelas(db, c):
        if p.estado == "PREVISTA":
            p.estado = "CANCELADA"
    for o in db.scalars(select(Obrigacao).where(Obrigacao.contrato_id == c.id, Obrigacao.estado == "PENDENTE")):
        o.estado, o.observacao = "DISPENSADA", "Contrato rescindido"
    if r.multas > 0 and r.devedor_multa:
        r.titulo_id = _gerar_titulo(db, c, "RECEBER" if r.devedor_multa == "CONTRAPARTE" else "PAGAR",
                                    f"R{c.numero}", r.multas, r.data_efetiva + timedelta(days=30),
                                    "CONTRATO_RESCISAO", r.id, f"Multa rescisória — {c.numero_interno}")
    c.encerrado_em, c.motivo = r.data_efetiva, r.motivo_rescisao
    r.estado = "EFETIVADA"
    c.versao += 1
    db.flush()
    snapshot(db, c, "RESCISAO")
    _mudar(db, c, "RESCINDIDO", "RESCINDIR", f"Rescisão {r.motivo_rescisao.lower()} efetivada; multa {r.multas}")
    return r


# ---- central (ERP-0302) ---------------------------------------------------------------------------------

def painel(db: Session, coligada_id: int, dias: int = 90, hoje: date | None = None) -> dict:
    hoje = hoje or date.today()
    limite = hoje + timedelta(days=dias)
    contratos = list(db.scalars(select(Contrato).where(Contrato.coligada_id == coligada_id)
                                .order_by(Contrato.vigencia_fim)))
    vigentes = [c for c in contratos if c.estado == "VIGENTE"]
    vencendo = [c for c in vigentes if c.vigencia_fim and hoje <= c.vigencia_fim <= limite]
    reajustes = [c for c in vigentes if c.indice_reajuste and c.data_base_reajuste
                 and somar_meses(c.data_base_reajuste, c.periodicidade_reajuste_meses) <= limite]
    comprometido = sum((c.valor_atual - faturado(db, c) for c in vigentes if c.natureza == "DESPESA"), ZERO)
    a_receber = sum((c.valor_atual - faturado(db, c) for c in vigentes if c.natureza == "RECEITA"), ZERO)
    from app.modules.formalizacao.models import Formalizacao  # contratos de venda nascidos na formalização (leitura)
    formalizados = [{"numero": f.contrato_numero, "formalizacao_id": f.id, "valor": float(f.valor_liquido),
                     "assinado_em": f.assinado_em, "dono": f.contrato_origem or "ERP", "estado": f.estado}
                    for f in db.scalars(select(Formalizacao).where(Formalizacao.coligada_id == coligada_id,
                                                                   Formalizacao.contrato_numero.is_not(None))
                                        .order_by(Formalizacao.id.desc()).limit(50))]
    return {"periodo_dias": dias, "ativos": len(vigentes), "proximos_vencimentos": len(vencendo),
            "reajustes_previstos": len(reajustes),
            "pendencias_assinatura": sum(1 for c in contratos if c.estado == "EM_ASSINATURA"),
            "em_elaboracao": sum(1 for c in contratos if c.estado in ("MINUTA", "EM_REVISAO", "EM_APROVACAO")),
            "valor_comprometido": float(q(comprometido)), "valor_a_receber": float(q(a_receber)),
            "vencendo": [{"id": c.id, "numero_interno": c.numero_interno, "fim": c.vigencia_fim,
                          "renovacao_automatica": c.renovacao_automatica} for c in vencendo],
            "reajustes": [{"id": c.id, "numero_interno": c.numero_interno, "indice": c.indice_reajuste,
                           "aniversario": somar_meses(c.data_base_reajuste, c.periodicidade_reajuste_meses)}
                          for c in reajustes],
            "formalizacoes": formalizados}


# ---- processos judiciais ----------------------------------------------------------------------------------

def cnj_valido(numero: str) -> bool:
    """Número único CNJ (Res. 65/2008): NNNNNNN-DD.AAAA.J.TR.OOOO, dígito pelo módulo 97 (ISO 7064)."""
    m = re.fullmatch(r"(\d{7})-(\d{2})\.(\d{4})\.(\d)\.(\d{2})\.(\d{4})", numero or "")
    if not m:
        return False
    n, dd, aaaa, j, tr, oooo = m.groups()
    return int(n + aaaa + j + tr + oooo + dd) % 97 == 1


def digito_cnj(n: str, aaaa: str, j: str, tr: str, oooo: str) -> str:
    return f"{98 - int(n + aaaa + j + tr + oooo + '00') % 97:02d}"


class CalendarioForense:
    """Dias úteis da filial (corporativo) menos o recesso de 20/12 a 20/01 (CPC, art. 220)."""

    def __init__(self, db: Session, filial_id: int | None):
        self.db, self.filial_id, self._cache = db, filial_id, {}

    def util(self, d: date) -> bool:
        from app.modules.corporativo.service import nao_uteis
        if (d.month == 12 and d.day >= 20) or (d.month == 1 and d.day <= 20):
            return False
        if d.year not in self._cache:
            self._cache[d.year] = nao_uteis(self.db, self.filial_id, d.year)
        return d not in self._cache[d.year]

    def proximo_util(self, d: date) -> date:
        for _ in range(400):
            if self.util(d):
                return d
            d += timedelta(days=1)
        raise RegraNegocio("Calendário sem dia útil no horizonte")


def calcular_prazo(db: Session, filial_id: int | None, intimacao: date, dias: int, contagem: str, em_dobro: bool
                   ) -> tuple[date, date]:
    """Exclui o dia do começo e inclui o do vencimento (art. 224); começa no 1º dia útil seguinte (§ 3º); em dias úteis
    conta só os úteis (art. 219); em corridos, o vencimento em dia não útil passa ao seguinte (§ 1º)."""
    if dias <= 0:
        raise RegraNegocio("Prazo em dias deve ser positivo")
    total = dias * 2 if em_dobro else dias
    cal = CalendarioForense(db, filial_id)
    inicio = cal.proximo_util(intimacao + timedelta(days=1))
    if contagem == "UTEIS":
        d, contados = inicio, 1
        while contados < total:
            d += timedelta(days=1)
            if cal.util(d):
                contados += 1
        return inicio, d
    return inicio, cal.proximo_util(inicio + timedelta(days=total - 1))


def validar_processo(db: Session, p: ProcessoJudicial) -> None:
    if not cnj_valido(p.numero_cnj):
        raise RegraNegocio("Número CNJ inválido (formato NNNNNNN-DD.AAAA.J.TR.OOOO e dígito verificador)")
    if p.valor_estimado_perda < 0 or p.valor_causa < 0:
        raise RegraNegocio("Valores não podem ser negativos")
    if p.data_distribuicao > date.today():
        raise RegraNegocio("Data de distribuição no futuro")
    polos = [x.polo for x in p.partes]
    if "AUTOR" not in polos or "REU" not in polos:
        raise RegraNegocio("Informe ao menos um autor e um réu")


def andamento(db: Session, p: ProcessoJudicial, tipo: str, descricao: str, data: date | None = None) -> AndamentoProcesso:
    a = AndamentoProcesso(processo_id=p.id, data=data or date.today(), tipo=tipo, instancia=p.instancia,
                          descricao=descricao[:1000], usuario_id=db.info.get("usuario_id"))
    db.add(a)
    db.flush()
    return a


def mudar_instancia(db: Session, p: ProcessoJudicial, instancia: str, fase: str | None, descricao: str
                    ) -> ProcessoJudicial:
    if p.estado != "ATIVO":
        raise RegraNegocio("Processo não está ativo")
    if instancia == p.instancia:
        raise RegraNegocio("O processo já está nesta instância")
    anterior, p.instancia = p.instancia, instancia
    p.fase = fase or ("RECURSAL" if instancia != "PRIMEIRA" else p.fase)
    andamento(db, p, "INSTANCIA", f"{anterior} → {instancia}: {descricao}")
    return p


def reavaliar(db: Session, p: ProcessoJudicial, probabilidade: str, valor_estimado: Decimal, justificativa: str,
              data: date) -> ProvisaoProcesso:
    """Provisão = estimativa de perda quando PROVÁVEL; zero quando possível (só divulgação) ou remota (CPC 25)."""
    if p.estado == "ENCERRADO":
        raise RegraNegocio("Processo encerrado")
    if valor_estimado < 0:
        raise RegraNegocio("Estimativa de perda não pode ser negativa")
    alvo = q(valor_estimado) if probabilidade == "PROVAVEL" else ZERO
    if probabilidade == "PROVAVEL" and alvo <= 0:
        raise RegraNegocio("Perda provável exige estimativa confiável do valor (CPC 25, item 14)")
    diferenca = q(alvo - p.valor_provisionado)
    lanc_id = None
    from app.modules.modulos_empresa import service as modulos  # claude-2 — contabilidade desligada: sem provisão contábil
    if diferenca != 0 and modulos.contabil_ativo(db, p.filial_id):  # claude-2
        if not p.conta_despesa_id or not p.conta_provisao_id:
            raise RegraNegocio("Informe as contas de despesa e de provisão do processo para contabilizar")
        from app.modules.contabil.service import PartidaDados, lancar
        if diferenca > 0:
            partidas = [PartidaDados(p.conta_despesa_id, "D", diferenca), PartidaDados(p.conta_provisao_id, "C", diferenca)]
            hist = f"Provisão para contingência — processo {p.numero_cnj}"
        else:
            partidas = [PartidaDados(p.conta_provisao_id, "D", -diferenca), PartidaDados(p.conta_despesa_id, "C", -diferenca)]
            hist = f"Reversão de provisão — processo {p.numero_cnj}"
        lanc = lancar(db, data=data, historico=hist, partidas=partidas, filial_id=p.filial_id,
                      origem="PROCESSO_JUDICIAL", origem_id=p.id)
        lanc_id = lanc.id if lanc else None
    prov = ProvisaoProcesso(processo_id=p.id, data=data, probabilidade=probabilidade, valor_estimado=q(valor_estimado),
                            valor_anterior=p.valor_provisionado, valor_novo=alvo, lancamento_id=lanc_id,
                            justificativa=justificativa, usuario_id=db.info.get("usuario_id"))
    db.add(prov)
    p.probabilidade_perda, p.valor_estimado_perda, p.valor_provisionado = probabilidade, q(valor_estimado), alvo
    db.flush()
    andamento(db, p, "REAVALIACAO", f"Risco {probabilidade}; estimativa {q(valor_estimado)}; provisão {alvo}: "
                                   f"{justificativa}", data)
    return prov


def encerrar_processo(db: Session, p: ProcessoJudicial, resultado: str, descricao: str, data: date) -> ProcessoJudicial:
    if p.estado == "ENCERRADO":
        raise RegraNegocio("Processo já encerrado")
    abertos = db.scalar(select(func.count()).select_from(PrazoProcessual).where(
        PrazoProcessual.processo_id == p.id, PrazoProcessual.estado == "ABERTO"))
    if abertos:
        raise RegraNegocio(f"{abertos} prazo(s) processual(is) em aberto")
    if p.valor_provisionado:
        reavaliar(db, p, "REMOTA", ZERO, f"Encerramento ({resultado}): reversão da provisão; o pagamento, se houver, "
                                         "segue pelo Financeiro", data)
    p.estado, p.resultado, p.encerrado_em = "ENCERRADO", resultado, data
    andamento(db, p, "ENCERRAMENTO", f"{resultado}: {descricao}", data)
    return p


def situacao_procuracao(p: Procuracao, hoje: date | None = None) -> str:
    if p.estado == "REVOGADA":
        return "REVOGADA"
    if p.validade and p.validade < (hoje or date.today()):
        return "VENCIDA"
    return "VIGENTE"


def validar_procuracao(p: Procuracao) -> None:
    p.outorgado_documento = so_digitos(p.outorgado_documento)
    if len(p.outorgado_documento) != 11 or not cpf_valido(p.outorgado_documento):
        raise RegraNegocio("CPF do outorgado inválido")
    if p.validade and p.validade <= p.data_emissao:
        raise RegraNegocio("A validade deve ser posterior à emissão")
    if p.tipo == "ESPECIFICA" and not (p.processo_id or p.contrato_id):
        raise RegraNegocio("Procuração específica deve indicar o processo ou o contrato")
    if p.tipo == "AD_JUDICIA" and "OAB" not in p.poderes.upper() and "ADVOG" not in p.poderes.upper():
        raise RegraNegocio("Procuração ad judicia é outorgada a advogado: informe a OAB nos poderes")
