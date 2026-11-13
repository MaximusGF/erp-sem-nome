"""Regras da qualidade e conformidade (Atlas ERP-0258 a ERP-0268). Funções sem commit; a rota confirma.

Integrações (sempre pelo serviço do outro módulo):
- estoque: `wms.situacao_lote` bloqueia/libera o lote; `wms.localizacao_lote` dá o saldo do lote; a inspeção de
  recebimento é a do estoque (`est_inspecoes`), só lida aqui;
- cadastros: `mestres.homologacao`/`mudar_situacao_fornecedor` refletem a homologação no cadastro do fornecedor.

Para outros módulos: `abrir_nao_conformidade(...)`, `criar_inspecao(...)` (tipo PROCESSO/FINAL para a produção),
`instrumento_apto(...)` e `fornecedor_homologado(...)`.
"""
import calendar
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros import mestres
from app.modules.cadastros.models import Parceiro, Produto
from app.modules.core.models import Filial, Usuario
from app.modules.core.service import proximo_numero, proximo_numero_coligada
from app.modules.estoque import nucleo, wms
from app.modules.estoque.models_wms import Inspecao as InspecaoRecebimento
from app.modules.estoque.models_wms import Lote, NumeroSerie
from app.modules.qualidade.models import (
    AcaoCapa, AchadoAuditoria, AmostraInspecao, AuditoriaQualidade, Calibracao, Capa, CriterioHomologacao,
    EventoQualidade, EvidenciaNaoConformidade, EvidenciaReclamacao, HomologacaoQualidade, IndicadorQualidade,
    InspecaoQualidade, Instrumento, ItemRetido, NaoConformidade, ParametroPlano, PlanoControle, PontoCalibracao,
    Quarentena, Reclamacao, SerieIndicador,
)

PREFIXO_BLOQUEIO = "Qualidade:"  # motivo de bloqueio de lote feito por este módulo
PRAZO_RESPOSTA_DIAS = {"CRITICA": 1, "ALTA": 3, "MEDIA": 5, "BAIXA": 10}
METRICAS = {
    "NC_REGISTRADAS": "Não conformidades registradas no mês",
    "CUSTO_NAO_QUALIDADE": "Custo da não qualidade (NC + reclamações) no mês",
    "TAXA_REJEICAO_RECEBIMENTO": "% de inspeções de recebimento rejeitadas no mês",
    "RECLAMACOES": "Reclamações de cliente abertas no mês",
    "CAPA_NO_PRAZO": "% de CAPAs encerradas no mês dentro do prazo",
    "CALIBRACOES_VENCIDAS": "Instrumentos ativos com calibração vencida no fim do mês",
    "MANUAL": "Valor informado na apuração",
}


def evento(db: Session, tipo: str, id_: int, acao: str, descricao: str = "", usuario_id: int | None = None) -> None:
    db.add(EventoQualidade(documento_tipo=tipo, documento_id=id_, acao=acao[:40], descricao=(descricao or "")[:500],
                           usuario_id=usuario_id or db.info.get("usuario_id"), data_hora=datetime.now()))


def eventos(db: Session, tipo: str, id_: int) -> list[EventoQualidade]:
    return list(db.scalars(select(EventoQualidade).where(EventoQualidade.documento_tipo == tipo,
                                                         EventoQualidade.documento_id == id_)
                           .order_by(EventoQualidade.id)))


# ---- validações comuns ---------------------------------------------------------------------------------------

def _texto(valor: str | None, minimo: int, rotulo: str) -> str:
    v = (valor or "").strip()
    if len(v) < minimo:
        raise RegraNegocio(f"{rotulo}: informe ao menos {minimo} caracteres")
    return v


def _produto(db: Session, produto_id: int | None, coligada_id: int) -> Produto | None:
    if produto_id is None:
        return None
    p = db.get(Produto, produto_id)
    if p is None or not p.ativo or p.coligada_id not in (None, coligada_id):
        raise RegraNegocio("Produto não encontrado ou inativo")
    return p


def _usuario(db: Session, usuario_id: int | None, rotulo: str = "Responsável") -> int | None:
    if usuario_id is None:
        return None
    u = db.get(Usuario, usuario_id)
    if u is None or not u.ativo:
        raise RegraNegocio(f"{rotulo} não encontrado ou inativo")
    return u.id


def _parceiro(db: Session, parceiro_id: int | None, coligada_id: int, papel: str) -> Parceiro | None:
    if parceiro_id is None:
        return None
    p = db.get(Parceiro, parceiro_id)
    if p is None or p.coligada_id not in (None, coligada_id):
        raise RegraNegocio(f"{papel.capitalize()} não encontrado")
    if papel == "fornecedor" and not p.eh_fornecedor:
        raise RegraNegocio(f"{p.nome} não está cadastrado como fornecedor")
    if papel == "cliente" and not p.eh_cliente:
        raise RegraNegocio(f"{p.nome} não está cadastrado como cliente")
    return p


def _lote(db: Session, lote_id: int | None, coligada_id: int, produto_id: int | None = None) -> Lote | None:
    if lote_id is None:
        return None
    lote = db.get(Lote, lote_id)
    if lote is None or lote.coligada_id != coligada_id:
        raise RegraNegocio("Lote não encontrado")
    if produto_id is not None and lote.produto_id != produto_id:
        raise RegraNegocio(f"Lote {lote.numero} não é do produto informado")
    return lote


def saldo_lote(db: Session, lote: Lote) -> Decimal:
    return sum((x["quantidade"] for x in wms.localizacao_lote(db, lote)), ZERO)


def _nao_futura(d: date, rotulo: str) -> date:
    if d > date.today():
        raise RegraNegocio(f"{rotulo} não pode ser futura")
    return d


def _somar_meses(d: date, meses: int) -> date:
    m = d.month - 1 + meses
    ano, mes = d.year + m // 12, m % 12 + 1
    return date(ano, mes, min(d.day, calendar.monthrange(ano, mes)[1]))


# ---- bloqueio de lote (sempre pelo serviço do estoque) --------------------------------------------------------

def _bloqueio_nosso(lote: Lote) -> bool:
    return lote.status == "BLOQUEADO" and (lote.motivo_bloqueio or "").startswith(PREFIXO_BLOQUEIO)


def segurar_lote(db: Session, lote: Lote, motivo: str, usuario_id: int) -> bool:
    """Bloqueia o lote no estoque (fora do disponível). True quando o bloqueio é da qualidade (feito agora ou já
    feito por outro documento da qualidade); False quando o lote já estava bloqueado por outro motivo."""
    if lote.status in ("QUARENTENA", "REJEITADO"):
        raise RegraNegocio(f"Lote {lote.numero} em {lote.status.lower()} na inspeção de recebimento: "
                           "a decisão é tomada no estoque")
    if lote.status == "BLOQUEADO":
        return _bloqueio_nosso(lote)
    wms.situacao_lote(db, lote, "BLOQUEADO", f"{PREFIXO_BLOQUEIO} {motivo}"[:255], usuario_id)
    return True


def _retencoes_ativas(db: Session, lote_id: int, *, exceto_item: int | None = None,
                      exceto_inspecao: int | None = None) -> int:
    itens = select(func.count()).select_from(ItemRetido).join(Quarentena, Quarentena.id == ItemRetido.quarentena_id) \
        .where(ItemRetido.lote_id == lote_id, Quarentena.status == "RETIDA")
    if exceto_item:
        itens = itens.where(ItemRetido.id != exceto_item)
    insp = select(func.count()).select_from(InspecaoQualidade).where(
        InspecaoQualidade.lote_id == lote_id, InspecaoQualidade.status == "EM_INSPECAO",
        InspecaoQualidade.bloqueou_lote.is_(True))
    if exceto_inspecao:
        insp = insp.where(InspecaoQualidade.id != exceto_inspecao)
    from app.modules.qualidade.tratamento import retencoes_contencao  # contenção do fluxo WF-06 também retém
    return (db.scalar(itens) or 0) + (db.scalar(insp) or 0) + retencoes_contencao(db, lote_id)


def soltar_lote(db: Session, lote: Lote, usuario_id: int, **exceto) -> bool:
    """Libera o lote bloqueado pela qualidade quando nenhum outro documento da qualidade o retém."""
    if not _bloqueio_nosso(lote) or _retencoes_ativas(db, lote.id, **exceto):
        return False
    wms.situacao_lote(db, lote, "LIBERADO", None, usuario_id)
    return True


# ==== ERP-0258 plano de controle =============================================================================

def salvar_plano(db: Session, coligada_id: int, dados, usuario_id: int, plano: PlanoControle | None = None
                 ) -> PlanoControle:
    if plano is not None and plano.status != "RASCUNHO":
        raise RegraNegocio(f"Plano {plano.status.lower()} não pode ser alterado: crie uma revisão")
    codigo = dados.codigo.strip().upper()
    if plano is None and db.scalar(select(PlanoControle.id).where(PlanoControle.coligada_id == coligada_id,
                                                                  PlanoControle.codigo == codigo)):
        raise RegraNegocio(f"Plano {codigo} já cadastrado: use a revisão")
    if dados.tipo == "PROCESSO" and not (dados.processo_origem or "").strip():
        raise RegraNegocio("Plano de processo exige o processo de origem")
    if dados.tipo != "PROCESSO" and dados.produto_id is None:
        raise RegraNegocio("Plano de recebimento, estoque ou final exige o produto/serviço")
    _produto(db, dados.produto_id, coligada_id)
    if dados.metodo_ensaio in ("LABORATORIAL", "DESTRUTIVO") and not (dados.norma_aplicavel or "").strip():
        raise RegraNegocio("Ensaio laboratorial ou destrutivo exige a norma aplicável")
    nomes = [p.variavel.strip().upper() for p in dados.parametros]
    if len(set(nomes)) != len(nomes):
        raise RegraNegocio("Parâmetro repetido no plano")
    for p in dados.parametros:
        if p.limite_inferior is None and p.limite_superior is None:
            raise RegraNegocio(f"Parâmetro {p.variavel}: informe o limite inferior e/ou o superior")
        if p.limite_inferior is not None and p.limite_superior is not None and p.limite_inferior > p.limite_superior:
            raise RegraNegocio(f"Parâmetro {p.variavel}: limite inferior maior que o superior")
        if p.nominal is not None and ((p.limite_inferior is not None and p.nominal < p.limite_inferior)
                                      or (p.limite_superior is not None and p.nominal > p.limite_superior)):
            raise RegraNegocio(f"Parâmetro {p.variavel}: valor nominal fora dos limites")
    if plano is None:
        plano = PlanoControle(coligada_id=coligada_id, codigo=codigo, versao=1, status="RASCUNHO",
                              criado_por=usuario_id)
        db.add(plano)
    for campo in ("descricao", "tipo", "produto_id", "processo_origem", "norma_aplicavel", "etapa_inspecao",
                  "caracteristica", "metodo_ensaio", "tamanho_amostra", "criterio_aceite", "frequencia"):
        setattr(plano, campo, getattr(dados, campo))
    plano.parametros.clear()
    db.flush()
    for p in dados.parametros:
        plano.parametros.append(ParametroPlano(variavel=p.variavel.strip().upper(), unidade=p.unidade,
                                               nominal=p.nominal, limite_inferior=p.limite_inferior,
                                               limite_superior=p.limite_superior))
    db.flush()
    return plano


def aprovar_plano(db: Session, plano: PlanoControle, usuario_id: int) -> PlanoControle:
    if plano.status != "RASCUNHO":
        raise RegraNegocio(f"Plano {plano.status.lower()} não pode ser aprovado")
    if not plano.parametros:
        raise RegraNegocio("Plano sem parâmetros de controle não pode ser aprovado")
    for antigo in db.scalars(select(PlanoControle).where(PlanoControle.coligada_id == plano.coligada_id,
                                                         PlanoControle.codigo == plano.codigo,
                                                         PlanoControle.status == "VIGENTE")):
        antigo.status = "OBSOLETO"
        evento(db, "PLANO", antigo.id, "Obsoleto", f"Substituído pela versão {plano.versao}", usuario_id)
    plano.status, plano.aprovado_por, plano.aprovado_em = "VIGENTE", usuario_id, datetime.now()
    evento(db, "PLANO", plano.id, "Aprovado", f"Versão {plano.versao} vigente", usuario_id)
    db.flush()
    return plano


def revisar_plano(db: Session, plano: PlanoControle, usuario_id: int) -> PlanoControle:
    if plano.status != "VIGENTE":
        raise RegraNegocio("Só o plano vigente pode ser revisado")
    if db.scalar(select(PlanoControle.id).where(PlanoControle.coligada_id == plano.coligada_id,
                                                PlanoControle.codigo == plano.codigo,
                                                PlanoControle.status == "RASCUNHO")):
        raise RegraNegocio("Já existe revisão em rascunho deste plano")
    versao = db.scalar(select(func.max(PlanoControle.versao)).where(PlanoControle.coligada_id == plano.coligada_id,
                                                                    PlanoControle.codigo == plano.codigo)) or 0
    novo = PlanoControle(coligada_id=plano.coligada_id, codigo=plano.codigo, versao=versao + 1, status="RASCUNHO",
                         criado_por=usuario_id)
    for campo in ("descricao", "tipo", "produto_id", "processo_origem", "norma_aplicavel", "etapa_inspecao",
                  "caracteristica", "metodo_ensaio", "tamanho_amostra", "criterio_aceite", "frequencia"):
        setattr(novo, campo, getattr(plano, campo))
    for p in plano.parametros:
        novo.parametros.append(ParametroPlano(variavel=p.variavel, unidade=p.unidade, nominal=p.nominal,
                                              limite_inferior=p.limite_inferior, limite_superior=p.limite_superior))
    db.add(novo)
    db.flush()
    evento(db, "PLANO", novo.id, "Revisão", f"Revisão da versão {plano.versao}", usuario_id)
    return novo


def _dentro(valor: Decimal, inferior: Decimal | None, superior: Decimal | None) -> bool:
    return (inferior is None or valor >= inferior) and (superior is None or valor <= superior)


# ==== ERP-0266 instrumentos e calibração =====================================================================

def situacao_instrumento(i: Instrumento, hoje: date | None = None) -> str:
    if i.status != "ATIVO":
        return i.status
    if i.proxima_validade is None or i.proxima_validade < (hoje or date.today()):
        return "VENCIDO"
    return "ATIVO"


def instrumento_apto(db: Session, instrumento_id: int | None, coligada_id: int, data: date | None = None
                     ) -> Instrumento | None:
    """Para inspeções e outros módulos: erra quando o instrumento está bloqueado, inativo ou com calibração vencida."""
    if instrumento_id is None:
        return None
    i = db.get(Instrumento, instrumento_id)
    if i is None or i.coligada_id != coligada_id:
        raise RegraNegocio("Instrumento não encontrado")
    s = situacao_instrumento(i, data)
    if s == "VENCIDO":
        raise RegraNegocio(f"Instrumento {i.codigo} com calibração vencida"
                           f"{' em ' + i.proxima_validade.strftime('%d/%m/%Y') if i.proxima_validade else ''}")
    if s != "ATIVO":
        raise RegraNegocio(f"Instrumento {i.codigo} {s.lower()}")
    return i


def salvar_instrumento(db: Session, coligada_id: int, dados, i: Instrumento | None = None) -> Instrumento:
    codigo = dados.codigo.strip().upper()
    dup = select(Instrumento.id).where(Instrumento.coligada_id == coligada_id, Instrumento.codigo == codigo)
    if i is not None:
        dup = dup.where(Instrumento.id != i.id)
    if db.scalar(dup):
        raise RegraNegocio(f"Instrumento {codigo} já cadastrado")
    if i is None:
        i = Instrumento(coligada_id=coligada_id, status="ATIVO")
        db.add(i)
    i.codigo = codigo
    for campo in ("descricao", "tipo", "fabricante", "numero_serie", "faixa", "tolerancia", "periodicidade_meses",
                  "localizacao"):
        setattr(i, campo, getattr(dados, campo))
    if not dados.ativo:
        i.status = "INATIVO"
    elif i.status == "INATIVO":
        i.status = "ATIVO"
    db.flush()
    return i


def bloquear_instrumento(db: Session, i: Instrumento, bloquear: bool, motivo: str | None, usuario_id: int
                         ) -> Instrumento:
    if bloquear:
        if i.status == "BLOQUEADO":
            raise RegraNegocio("Instrumento já bloqueado")
        i.status, i.motivo_bloqueio = "BLOQUEADO", _texto(motivo, 5, "Motivo do bloqueio")
    else:
        if i.status != "BLOQUEADO":
            raise RegraNegocio("Instrumento não está bloqueado")
        if i.proxima_validade is None or i.proxima_validade < date.today():
            raise RegraNegocio("Instrumento sem calibração válida: registre uma calibração aprovada")
        i.status, i.motivo_bloqueio = "ATIVO", None
    evento(db, "INSTRUMENTO", i.id, "Bloqueado" if bloquear else "Desbloqueado", motivo or "", usuario_id)
    db.flush()
    return i


def salvar_calibracao(db: Session, coligada_id: int, dados, usuario_id: int, c: Calibracao | None = None
                      ) -> Calibracao:
    if c is not None and c.status != "RASCUNHO":
        raise RegraNegocio(f"Calibração {c.status.lower()} não pode ser alterada")
    i = db.get(Instrumento, dados.instrumento_id)
    if i is None or i.coligada_id != coligada_id:
        raise RegraNegocio("Instrumento não encontrado")
    if i.status == "INATIVO":
        raise RegraNegocio(f"Instrumento {i.codigo} inativo")
    _nao_futura(dados.data_execucao, "Data de execução")
    proxima = dados.proxima_validade or _somar_meses(dados.data_execucao, i.periodicidade_meses)
    if proxima <= dados.data_execucao:
        raise RegraNegocio("Próxima validade deve ser posterior à execução")
    if dados.tipo_calibracao == "EXTERNA":
        if dados.incerteza is None:
            raise RegraNegocio("Calibração externa exige a incerteza declarada no certificado")
        if not (dados.acreditacao or "").strip():
            raise RegraNegocio("Calibração externa exige a acreditação do laboratório (RBC)")
    grandezas = [p.grandeza.strip().upper() for p in dados.pontos]
    if len(set(grandezas)) != len(grandezas):
        raise RegraNegocio("Ponto de calibração repetido")
    if c is None:
        c = Calibracao(instrumento_id=i.id, numero=proximo_numero_coligada(db, coligada_id, "QUA-CAL"),
                       status="RASCUNHO")
        db.add(c)
    c.instrumento_id = i.id
    for campo in ("tipo_calibracao", "laboratorio", "acreditacao", "data_execucao", "incerteza", "certificado"):
        setattr(c, campo, getattr(dados, campo))
    c.proxima_validade = proxima
    c.pontos.clear()
    db.flush()
    folga = i.tolerancia - (dados.incerteza or ZERO)
    aprovado = True
    for p in dados.pontos:
        desvio = q(p.valor_medido - p.valor_padrao, 6)
        aprovado = aprovado and abs(desvio) <= folga
        c.pontos.append(PontoCalibracao(grandeza=p.grandeza.strip().upper(), valor_padrao=p.valor_padrao,
                                        valor_medido=p.valor_medido, desvio=desvio))
    c.resultado = "APROVADO" if aprovado else "REPROVADO"
    db.flush()
    return c


def efetivar_calibracao(db: Session, c: Calibracao, usuario_id: int) -> Calibracao:
    if c.status != "RASCUNHO":
        raise RegraNegocio(f"Calibração {c.status.lower()} já efetivada")
    if not (c.certificado or "").strip():
        raise RegraNegocio("Informe o certificado de calibração antes de efetivar")
    i = db.get(Instrumento, c.instrumento_id)
    c.status, c.efetivado_por = ("APROVADA" if c.resultado == "APROVADO" else "REPROVADA"), usuario_id
    ultima = db.scalar(select(func.max(Calibracao.data_execucao)).where(
        Calibracao.instrumento_id == i.id, Calibracao.status.in_(("APROVADA", "REPROVADA")), Calibracao.id != c.id))
    if ultima is None or c.data_execucao >= ultima:
        if c.status == "APROVADA":
            i.proxima_validade = c.proxima_validade
            if i.status == "BLOQUEADO":
                i.status, i.motivo_bloqueio = "ATIVO", None
        else:
            i.status, i.motivo_bloqueio = "BLOQUEADO", f"Calibração {c.numero} reprovada"
    evento(db, "CALIBRACAO", c.id, c.status.capitalize(), f"Instrumento {i.codigo}", usuario_id)
    evento(db, "INSTRUMENTO", i.id, f"Calibração {c.numero}", c.status, usuario_id)
    db.flush()
    return c


# ==== ERP-0261 não conformidade ==============================================================================

def abrir_nao_conformidade(db: Session, filial: Filial, *, origem: str, descricao: str, severidade: str,
                           responsavel_id: int, usuario_id: int, data: date | None = None, produto_id: int | None = None,
                           lote_id: int | None = None, quantidade: Decimal = ZERO, fornecedor_id: int | None = None,
                           cliente_id: int | None = None, servico_afetado: str | None = None,
                           origem_tipo: str | None = None, origem_id: int | None = None, bloqueio_estoque: bool = False,
                           causa_provavel: str | None = None, custo: Decimal = ZERO, evidencias=()) -> NaoConformidade:
    """Abre a NC (interface para outros módulos e documentos da qualidade). Com bloqueio, retém o lote em quarentena."""
    nc = NaoConformidade(filial_id=filial.id, numero=proximo_numero(db, filial.id, "QUA-NC"), status="ABERTA",
                         origem=origem, origem_tipo=origem_tipo, origem_id=origem_id)
    db.add(nc)
    _aplicar_nc(db, filial, nc, origem=origem, descricao=descricao, severidade=severidade,
                responsavel_id=responsavel_id, data=data, produto_id=produto_id, lote_id=lote_id,
                quantidade=quantidade, fornecedor_id=fornecedor_id, cliente_id=cliente_id,
                servico_afetado=servico_afetado, bloqueio_estoque=bloqueio_estoque, causa_provavel=causa_provavel,
                custo=custo, evidencias=evidencias, usuario_id=usuario_id)
    evento(db, "NC", nc.id, "Aberta", f"{origem} · {severidade}", usuario_id)
    return nc


def _aplicar_nc(db: Session, filial: Filial, nc: NaoConformidade, *, origem, descricao, severidade, responsavel_id,
                data, produto_id, lote_id, quantidade, fornecedor_id, cliente_id, servico_afetado, bloqueio_estoque,
                causa_provavel, custo, evidencias, usuario_id) -> None:
    coligada = filial.coligada_id
    _texto(descricao, 10, "Descrição da não conformidade")
    data = _nao_futura(data or date.today(), "Data da não conformidade")
    _usuario(db, responsavel_id)
    produto = _produto(db, produto_id, coligada)
    lote = _lote(db, lote_id, coligada, produto.id if produto else None)
    if lote is not None and produto is None:
        raise RegraNegocio("Informe o produto do lote afetado")
    if origem == "FORNECEDOR" and fornecedor_id is None:
        raise RegraNegocio("Não conformidade de fornecedor exige o fornecedor")
    if origem == "CLIENTE" and cliente_id is None:
        raise RegraNegocio("Não conformidade de cliente exige o cliente")
    _parceiro(db, fornecedor_id, coligada, "fornecedor")
    _parceiro(db, cliente_id, coligada, "cliente")
    if bloqueio_estoque and lote is None:
        raise RegraNegocio("Bloqueio de estoque exige o lote afetado")
    saldo = saldo_lote(db, lote) if lote is not None else ZERO
    if severidade == "CRITICA" and lote is not None and saldo > 0 and not bloqueio_estoque and not nc.quarentena_id:
        raise RegraNegocio("Não conformidade crítica com lote em estoque exige o bloqueio do estoque")
    if nc.quarentena_id and not bloqueio_estoque:
        raise RegraNegocio("Lote já retido: a liberação é decidida na quarentena")
    if nc.quarentena_id and lote_id != nc.lote_id:
        raise RegraNegocio("Lote retido em quarentena não pode ser trocado")
    nc.data, nc.descricao, nc.severidade = data, descricao.strip(), severidade
    nc.produto_id, nc.lote_id, nc.quantidade = produto.id if produto else None, lote.id if lote else None, quantidade
    nc.servico_afetado, nc.responsavel_id = servico_afetado, responsavel_id
    nc.fornecedor_id, nc.cliente_id, nc.bloqueio_estoque = fornecedor_id, cliente_id, bloqueio_estoque
    nc.causa_provavel, nc.custo = causa_provavel, q(custo or ZERO)
    nc.evidencias.clear()
    db.flush()
    for e in evidencias:
        nc.evidencias.append(EvidenciaNaoConformidade(arquivo=e.arquivo, tipo=e.tipo,
                                                      coletado_em=_nao_futura(e.coletado_em, "Data da evidência"),
                                                      descricao=e.descricao))
    db.flush()
    if bloqueio_estoque and not nc.quarentena_id:
        if saldo <= 0:
            raise RegraNegocio(f"Lote {lote.numero} sem saldo em estoque para bloquear")
        qtd = quantidade if 0 < quantidade <= saldo else saldo
        quar = _criar_quarentena(db, filial, usuario_id, origem="NAO_CONFORMIDADE", nc=nc,
                                 local_quarentena="Bloqueio lógico no estoque",
                                 motivo=f"NC {nc.numero}: {descricao.strip()}"[:300],
                                 documento_qualidade=f"NC {nc.numero}", itens=[(lote, qtd)])
        nc.quarentena_id = quar.id
        db.flush()


def salvar_nc(db: Session, filial: Filial, dados, usuario_id: int, nc: NaoConformidade | None = None
              ) -> NaoConformidade:
    campos = dict(origem=dados.origem, descricao=dados.descricao, severidade=dados.severidade,
                  responsavel_id=dados.responsavel_id, data=dados.data, produto_id=dados.produto_id,
                  lote_id=dados.lote_id, quantidade=dados.quantidade, fornecedor_id=dados.fornecedor_id,
                  cliente_id=dados.cliente_id, servico_afetado=dados.servico_afetado,
                  bloqueio_estoque=dados.bloqueio_estoque, causa_provavel=dados.causa_provavel, custo=dados.custo,
                  evidencias=dados.evidencias, usuario_id=usuario_id)
    if nc is None:
        return abrir_nao_conformidade(db, filial, **campos)
    if nc.status not in ("ABERTA", "EM_ANALISE", "EM_TRATAMENTO"):
        raise RegraNegocio(f"Não conformidade {nc.status.lower()} não pode ser alterada")
    if dados.origem != nc.origem and nc.origem_tipo:
        raise RegraNegocio("A origem de NC gerada por outro documento não pode ser trocada")
    nc.origem = dados.origem
    _aplicar_nc(db, filial, nc, **campos)
    evento(db, "NC", nc.id, "Alterada", "", usuario_id)
    return nc


def analisar_nc(db: Session, nc: NaoConformidade, causa: str, usuario_id: int) -> NaoConformidade:
    if nc.status != "ABERTA":
        raise RegraNegocio(f"Não conformidade {nc.status.lower()} já foi analisada")
    nc.causa_provavel, nc.status = _texto(causa, 5, "Causa provável"), "EM_ANALISE"
    evento(db, "NC", nc.id, "Em análise", nc.causa_provavel, usuario_id)
    db.flush()
    return nc


def capas_da_nc(db: Session, nc_id: int) -> list[Capa]:
    return list(db.scalars(select(Capa).where(Capa.nao_conformidade_id == nc_id).order_by(Capa.id)))


def encerrar_nc(db: Session, nc: NaoConformidade, disposicao: str, custo: Decimal | None, usuario_id: int
                ) -> NaoConformidade:
    if nc.status not in ("EM_ANALISE", "EM_TRATAMENTO"):
        raise RegraNegocio("Analise a não conformidade (causa provável) antes de encerrar")
    capas = capas_da_nc(db, nc.id)
    abertas = [c for c in capas if c.status not in ("ENCERRADA", "CANCELADA")]
    if abertas:
        raise RegraNegocio(f"CAPA {abertas[0].numero} em andamento: conclua a verificação de eficácia")
    if not nc.evidencias:
        raise RegraNegocio("Encerramento exige ao menos uma evidência")
    if nc.severidade in ("ALTA", "CRITICA") and not any(c.status == "ENCERRADA" and c.eficaz for c in capas):
        raise RegraNegocio("Não conformidade alta ou crítica exige ação corretiva (CAPA) encerrada e eficaz")
    if nc.quarentena_id:
        quar = db.get(Quarentena, nc.quarentena_id)
        if quar.status == "RETIDA":
            raise RegraNegocio(f"Quarentena {quar.numero} ainda retida: decida a liberação antes de encerrar")
    from app.modules.qualidade.tratamento import marcar_encerrada
    marcar_encerrada(db, nc)  # com tratamento WF-06: só depois da eficácia e sem lote contido
    nc.disposicao, nc.status, nc.encerrada_em = disposicao, "ENCERRADA", date.today()
    if custo is not None:
        nc.custo = q(custo)
    evento(db, "NC", nc.id, "Encerrada", disposicao, usuario_id)
    db.flush()
    return nc


def cancelar_nc(db: Session, nc: NaoConformidade, motivo: str, usuario_id: int) -> NaoConformidade:
    if nc.status in ("ENCERRADA", "CANCELADA"):
        raise RegraNegocio(f"Não conformidade {nc.status.lower()} não pode ser cancelada")
    if any(c.status not in ("CANCELADA",) for c in capas_da_nc(db, nc.id)):
        raise RegraNegocio("Não conformidade com CAPA não pode ser cancelada: cancele a CAPA antes")
    if nc.quarentena_id:
        quar = db.get(Quarentena, nc.quarentena_id)
        if quar.status == "RETIDA":
            _cancelar_quarentena(db, quar, f"NC {nc.numero} cancelada", usuario_id)
    nc.status, nc.motivo_cancelamento = "CANCELADA", _texto(motivo, 5, "Motivo")
    evento(db, "NC", nc.id, "Cancelada", motivo, usuario_id)
    db.flush()
    return nc


# ==== ERP-0262 quarentena e liberação ========================================================================

def _criar_quarentena(db: Session, filial: Filial, usuario_id: int, *, origem: str, local_quarentena: str,
                      motivo: str, documento_qualidade: str, itens: list[tuple[Lote, Decimal]],
                      nc: NaoConformidade | None = None, liberacao_permitida: str | None = None,
                      laudo: str | None = None) -> Quarentena:
    if not itens:
        raise RegraNegocio("Informe ao menos um lote retido")
    if len({lote.id for lote, _ in itens}) != len(itens):
        raise RegraNegocio("Lote repetido na quarentena")
    quar = Quarentena(filial_id=filial.id, numero=proximo_numero(db, filial.id, "QUA-QRT"), origem=origem,
                      nao_conformidade_id=nc.id if nc else None, local_quarentena=local_quarentena, motivo=motivo,
                      documento_qualidade=documento_qualidade, liberacao_permitida=liberacao_permitida, laudo=laudo,
                      retido_por=usuario_id, status="RETIDA")
    db.add(quar)
    db.flush()
    total = ZERO
    for lote, qtd in itens:
        saldo = saldo_lote(db, lote)
        if saldo <= 0:
            raise RegraNegocio(f"Lote {lote.numero} sem saldo em estoque")
        if qtd > saldo:
            raise RegraNegocio(f"Lote {lote.numero}: quantidade retida maior que o saldo ({q(saldo, 4)})")
        bloqueou = segurar_lote(db, lote, f"quarentena {quar.numero}", usuario_id)
        quar.itens.append(ItemRetido(lote_id=lote.id, quantidade=qtd, bloqueou=bloqueou))
        total += qtd
    quar.quantidade_bloqueada = total
    evento(db, "QUARENTENA", quar.id, "Retida", f"{len(itens)} lote(s), {q(total, 4)}", usuario_id)
    db.flush()
    return quar


def criar_quarentena(db: Session, filial: Filial, dados, usuario_id: int) -> Quarentena:
    itens = [(_lote(db, i.lote_id, filial.coligada_id), i.quantidade) for i in dados.itens]
    if dados.quantidade_bloqueada is not None and itens and \
            q(dados.quantidade_bloqueada, 4) != q(sum((x[1] for x in itens), ZERO), 4):
        raise RegraNegocio("Quantidade bloqueada difere da soma dos itens retidos")
    return _criar_quarentena(db, filial, usuario_id, origem="MANUAL", local_quarentena=dados.local_quarentena,
                             motivo=dados.motivo, documento_qualidade=dados.documento_qualidade, itens=itens,
                             liberacao_permitida=dados.liberacao_permitida, laudo=dados.laudo)


def alterar_quarentena(db: Session, quar: Quarentena, dados, usuario_id: int) -> Quarentena:
    if quar.status != "RETIDA":
        raise RegraNegocio(f"Quarentena {quar.status.lower()} não pode ser alterada")
    atuais = {i.lote_id: i.quantidade for i in quar.itens}
    if dados.itens and {i.lote_id: i.quantidade for i in dados.itens} != atuais:
        raise RegraNegocio("Os lotes retidos não mudam: decida a quarentena e abra outra")
    for campo in ("local_quarentena", "motivo", "liberacao_permitida", "laudo", "documento_qualidade"):
        setattr(quar, campo, getattr(dados, campo))
    evento(db, "QUARENTENA", quar.id, "Alterada", "", usuario_id)
    db.flush()
    return quar


def decidir_quarentena(db: Session, quar: Quarentena, dados, usuario_id: int) -> Quarentena:
    if quar.status != "RETIDA":
        raise RegraNegocio(f"Quarentena {quar.status.lower()} já decidida")
    if quar.retido_por == usuario_id:
        raise RegraNegocio("A liberação é autorizada por usuário diferente de quem reteve o material")
    destinos = {d.item_id: d.destino for d in dados.itens}
    faltando = [i for i in quar.itens if i.id not in destinos]
    if faltando or set(destinos) - {i.id for i in quar.itens}:
        raise RegraNegocio("Informe o destino de cada item retido (e só deles)")
    laudo = (dados.laudo or quar.laudo or "").strip()
    if "LIBERAR" in destinos.values() and len(laudo) < 3:
        raise RegraNegocio("Liberação exige o laudo de qualidade")
    if any(d != "LIBERAR" for d in destinos.values()):
        _texto(dados.observacao, 10, "Justificativa do destino (retrabalho, devolução ou sucata)")
    for item in quar.itens:
        item.destino = destinos[item.id]
    db.flush()
    for item in quar.itens:
        if item.destino == "LIBERAR" and item.bloqueou:
            soltar_lote(db, db.get(Lote, item.lote_id), usuario_id, exceto_item=item.id)
    liberados = sum(1 for i in quar.itens if i.destino == "LIBERAR")
    quar.status = "LIBERADA" if liberados == len(quar.itens) else ("REJEITADA" if liberados == 0
                                                                   else "LIBERADA_PARCIAL")
    quar.laudo, quar.observacao_decisao = laudo or None, dados.observacao
    quar.autorizado_por, quar.data_decisao = usuario_id, date.today()
    evento(db, "QUARENTENA", quar.id, quar.status.replace("_", " ").capitalize(), dados.observacao or laudo,
           usuario_id)
    if quar.nao_conformidade_id:
        evento(db, "NC", quar.nao_conformidade_id, f"Quarentena {quar.numero}", quar.status, usuario_id)
    db.flush()
    return quar


def _cancelar_quarentena(db: Session, quar: Quarentena, motivo: str, usuario_id: int) -> None:
    quar.status, quar.observacao_decisao = "CANCELADA", motivo
    db.flush()
    for item in quar.itens:
        if item.bloqueou:
            soltar_lote(db, db.get(Lote, item.lote_id), usuario_id, exceto_item=item.id)
    evento(db, "QUARENTENA", quar.id, "Cancelada", motivo, usuario_id)


def cancelar_quarentena(db: Session, quar: Quarentena, motivo: str, usuario_id: int) -> Quarentena:
    if quar.status != "RETIDA":
        raise RegraNegocio(f"Quarentena {quar.status.lower()} não pode ser cancelada")
    if quar.nao_conformidade_id:
        raise RegraNegocio("Quarentena de não conformidade é decidida, não cancelada (ou cancele a NC)")
    _cancelar_quarentena(db, quar, _texto(motivo, 5, "Motivo"), usuario_id)
    db.flush()
    return quar


# ==== ERP-0260 inspeção em estoque / processo / final ========================================================

def _plano_vigente(db: Session, plano_id: int | None, coligada_id: int) -> PlanoControle | None:
    if plano_id is None:
        return None
    p = db.get(PlanoControle, plano_id)
    if p is None or p.coligada_id != coligada_id:
        raise RegraNegocio("Plano de controle não encontrado")
    if p.status != "VIGENTE":
        raise RegraNegocio(f"Plano {p.codigo} v{p.versao} não está vigente")
    return p


def criar_inspecao(db: Session, filial: Filial, dados, usuario_id: int,
                   insp: InspecaoQualidade | None = None) -> InspecaoQualidade:
    """Inspeção de estoque (lote parado) ou, para a produção, em processo/final (ordem + etapa)."""
    if insp is not None and insp.status != "ABERTA":
        raise RegraNegocio(f"Inspeção {insp.status.lower().replace('_', ' ')} não pode ser alterada")
    coligada = filial.coligada_id
    produto = _produto(db, dados.produto_id, coligada)
    lote = _lote(db, dados.lote_id, coligada, produto.id)
    localizacao = (dados.localizacao or "").strip() or None
    if dados.tipo == "ESTOQUE":
        if lote is None or dados.local_id is None:
            raise RegraNegocio("Inspeção em estoque exige o depósito e o lote")
        wms.local_valido(db, dados.local_id, [filial.id])
        posicoes = [x for x in wms.localizacao_lote(db, lote) if x["local_id"] == dados.local_id]
        if not posicoes:
            raise RegraNegocio(f"Lote {lote.numero} sem saldo no depósito informado")
        localizacao = localizacao or posicoes[0]["endereco"] or "NÃO ENDEREÇADO"
    elif not ((dados.ordem_ref or "").strip() and (dados.etapa or "").strip()):
        raise RegraNegocio("Inspeção em processo ou final exige a ordem e a etapa")
    if dados.motivo == "VALIDADE" and (lote is None or lote.data_validade is None):
        raise RegraNegocio("Inspeção por validade exige lote com data de validade")
    plano = _plano_vigente(db, dados.plano_id, coligada)
    if plano is not None and plano.produto_id not in (None, produto.id):
        raise RegraNegocio(f"Plano {plano.codigo} é de outro produto")
    tamanho = dados.tamanho_amostra or (plano.tamanho_amostra if plano else None)
    if tamanho is None:
        raise RegraNegocio("Informe o tamanho da amostra (ou um plano de controle)")
    amostragem = (dados.plano_amostragem or "").strip() or (
        f"{plano.codigo} v{plano.versao}: {tamanho} amostra(s) {plano.frequencia.lower().replace('_', ' ')}"
        if plano else "")
    if not amostragem:
        raise RegraNegocio("Informe o plano de amostragem")
    instrumento_apto(db, dados.instrumento_id, coligada)
    if insp is None:
        insp = InspecaoQualidade(filial_id=filial.id, numero=proximo_numero(db, filial.id, "QUA-INSP"),
                                 status="ABERTA")
        db.add(insp)
    insp.tipo, insp.plano_id, insp.produto_id = dados.tipo, plano.id if plano else None, produto.id
    insp.local_id, insp.localizacao, insp.lote_id = dados.local_id, localizacao, lote.id if lote else None
    insp.ordem_ref, insp.etapa, insp.motivo = dados.ordem_ref, dados.etapa, dados.motivo
    insp.plano_amostragem, insp.tamanho_amostra = amostragem[:120], tamanho
    insp.instrumento_id = dados.instrumento_id
    insp.inspetor_id = _usuario(db, dados.inspetor_id, "Inspetor") or usuario_id
    insp.bloquear_lote = dados.bloquear_lote and dados.tipo == "ESTOQUE"
    db.flush()
    return insp


def iniciar_inspecao(db: Session, insp: InspecaoQualidade, usuario_id: int) -> InspecaoQualidade:
    if insp.status != "ABERTA":
        raise RegraNegocio(f"Inspeção {insp.status.lower().replace('_', ' ')} não pode ser iniciada")
    filial = db.get(Filial, insp.filial_id)
    instrumento_apto(db, insp.instrumento_id, filial.coligada_id)
    if insp.bloquear_lote and insp.lote_id:
        insp.bloqueou_lote = segurar_lote(db, db.get(Lote, insp.lote_id), f"inspeção {insp.numero}", usuario_id)
    insp.status = "EM_INSPECAO"
    evento(db, "INSPECAO", insp.id, "Iniciada", "lote bloqueado" if insp.bloqueou_lote else "", usuario_id)
    db.flush()
    return insp


def registrar_amostras(db: Session, insp: InspecaoQualidade, amostras, usuario_id: int) -> InspecaoQualidade:
    if insp.status != "EM_INSPECAO":
        raise RegraNegocio("Inicie a inspeção antes de registrar as amostras")
    codigos = [a.codigo_amostra.strip().upper() for a in amostras]
    if len(set(codigos)) != len(codigos):
        raise RegraNegocio("Código de amostra repetido")
    plano = db.get(PlanoControle, insp.plano_id) if insp.plano_id else None
    limites = {p.variavel: p for p in plano.parametros} if plano else {}
    insp.amostras.clear()
    db.flush()
    for a, codigo in zip(amostras, codigos):
        parametro = (a.parametro or "").strip().upper() or None
        status = a.status
        if parametro and plano is not None:
            if parametro not in limites:
                raise RegraNegocio(f"Parâmetro {parametro} fora do plano {plano.codigo}")
            if a.medida is not None:
                p = limites[parametro]
                status = "CONFORME" if _dentro(a.medida, p.limite_inferior, p.limite_superior) else "NAO_CONFORME"
        if status is None:
            raise RegraNegocio(f"Amostra {codigo}: informe a medida do parâmetro do plano ou o status")
        insp.amostras.append(AmostraInspecao(codigo_amostra=codigo, parametro=parametro, medida=a.medida,
                                             observacao=a.observacao, status=status))
    insp.data_analise = date.today()
    evento(db, "INSPECAO", insp.id, "Amostras", f"{len(codigos)} amostra(s)", usuario_id)
    db.flush()
    return insp


ORIGEM_POR_TIPO = {"ESTOQUE": "ESTOQUE", "PROCESSO": "PROCESSO", "FINAL": "PRODUTO_FINAL"}


def concluir_inspecao(db: Session, insp: InspecaoQualidade, resultado: str | None, severidade: str,
                      usuario_id: int) -> InspecaoQualidade:
    if insp.status != "EM_INSPECAO":
        raise RegraNegocio("Inspeção não está em andamento")
    if len(insp.amostras) < insp.tamanho_amostra:
        raise RegraNegocio(f"Amostras registradas ({len(insp.amostras)}) abaixo do plano de amostragem "
                           f"({insp.tamanho_amostra})")
    nok = [a for a in insp.amostras if a.status == "NAO_CONFORME"]
    insp.status = "REPROVADA" if nok else "APROVADA"
    insp.resultado = (resultado or "").strip() or (
        "; ".join(f"{a.codigo_amostra}{' ' + a.parametro if a.parametro else ''}"
                  f"{' = ' + str(a.medida) if a.medida is not None else ''}" for a in nok)
        + " fora da especificação" if nok else "Todas as amostras conformes")[:500]
    db.flush()
    lote = db.get(Lote, insp.lote_id) if insp.lote_id else None
    if nok:
        filial = db.get(Filial, insp.filial_id)
        bloquear = insp.tipo == "ESTOQUE" and lote is not None and saldo_lote(db, lote) > 0
        nc = abrir_nao_conformidade(
            db, filial, origem=ORIGEM_POR_TIPO[insp.tipo], origem_tipo="INSPECAO_QUA", origem_id=insp.id,
            descricao=f"Inspeção {insp.numero} reprovada: {insp.resultado}", severidade=severidade,
            responsavel_id=insp.inspetor_id or usuario_id, usuario_id=usuario_id, produto_id=insp.produto_id,
            lote_id=insp.lote_id, quantidade=ZERO, bloqueio_estoque=bloquear,
            servico_afetado=f"{insp.ordem_ref} · {insp.etapa}" if insp.ordem_ref else None)
        insp.nao_conformidade_id = nc.id
    elif insp.bloqueou_lote and lote is not None:
        soltar_lote(db, lote, usuario_id, exceto_inspecao=insp.id)
    evento(db, "INSPECAO", insp.id, insp.status.capitalize(), insp.resultado, usuario_id)
    db.flush()
    return insp


def cancelar_inspecao(db: Session, insp: InspecaoQualidade, motivo: str, usuario_id: int) -> InspecaoQualidade:
    if insp.status not in ("ABERTA", "EM_INSPECAO"):
        raise RegraNegocio(f"Inspeção {insp.status.lower()} não pode ser cancelada")
    ativa = insp.status == "EM_INSPECAO"
    insp.status, insp.resultado = "CANCELADA", _texto(motivo, 5, "Motivo")
    db.flush()
    if ativa and insp.bloqueou_lote and insp.lote_id:
        soltar_lote(db, db.get(Lote, insp.lote_id), usuario_id, exceto_inspecao=insp.id)
    evento(db, "INSPECAO", insp.id, "Cancelada", motivo, usuario_id)
    db.flush()
    return insp


# ==== ERP-0259 inspeção de recebimento (do estoque) ==========================================================

def nc_da_inspecao_recebimento(db: Session, inspecao_id: int) -> NaoConformidade | None:
    return db.scalar(select(NaoConformidade).where(NaoConformidade.origem_tipo == "INSPECAO_EST",
                                                   NaoConformidade.origem_id == inspecao_id,
                                                   NaoConformidade.status != "CANCELADA"))


def abrir_nc_recebimento(db: Session, filial: Filial, insp: InspecaoRecebimento, dados, usuario_id: int
                         ) -> NaoConformidade:
    """NC de recebimento a partir da inspeção do estoque reprovada. O lote continua sob a decisão do estoque."""
    reprovada = insp.resultado_medicao == "REPROVADO" or insp.status in ("REJEITADA", "LIBERADA_COM_DESVIO")
    if not reprovada:
        raise RegraNegocio("Inspeção sem reprovação: não há não conformidade a abrir")
    if nc_da_inspecao_recebimento(db, insp.id):
        raise RegraNegocio("Inspeção já tem não conformidade aberta")
    lote = db.get(Lote, insp.lote_id)
    defeitos = "; ".join(f"{e.criterio} = {e.valor_medido}" for e in insp.ensaios if e.resultado == "NOK")
    descricao = (dados.descricao or "").strip() or (
        f"Inspeção de recebimento {insp.numero} reprovada (lote {lote.numero}): "
        f"{insp.nao_conformidade or defeitos or 'fora da especificação'}")
    return abrir_nao_conformidade(
        db, filial, origem="RECEBIMENTO", origem_tipo="INSPECAO_EST", origem_id=insp.id, descricao=descricao[:1000],
        severidade=dados.severidade, responsavel_id=dados.responsavel_id or usuario_id, usuario_id=usuario_id,
        produto_id=lote.produto_id, lote_id=lote.id, quantidade=insp.quantidade_lote,
        fornecedor_id=lote.fornecedor_id, custo=dados.custo)


# ==== ERP-0263 CAPA ==========================================================================================

def _validar_acao(db: Session, a, data_limite: date) -> None:
    _usuario(db, a.responsavel_id, "Responsável da ação")
    if a.prazo > data_limite:
        raise RegraNegocio(f"Ação '{a.descricao}': prazo depois da data limite da CAPA")


def salvar_capa(db: Session, filial: Filial, dados, usuario_id: int, capa: Capa | None = None) -> Capa:
    if capa is not None and capa.status != "ABERTA":
        raise RegraNegocio(f"CAPA {capa.status.lower().replace('_', ' ')} não pode ser alterada")
    nc = None
    if dados.tipo == "CORRETIVA" and dados.nao_conformidade_id is None:
        raise RegraNegocio("Ação corretiva exige a não conformidade de origem")
    if dados.nao_conformidade_id is not None:
        nc = db.get(NaoConformidade, dados.nao_conformidade_id)
        if nc is None or nc.filial_id != filial.id:
            raise RegraNegocio("Não conformidade não encontrada")
        if nc.status == "ABERTA":
            raise RegraNegocio("Analise a não conformidade (causa provável) antes da ação corretiva")
        if nc.status in ("ENCERRADA", "CANCELADA"):
            raise RegraNegocio(f"Não conformidade {nc.status.lower()}")
    _texto(dados.causa_raiz, 10, "Causa raiz")
    _usuario(db, dados.dono_id, "Dono da ação")
    if capa is None and dados.data_limite < date.today():
        raise RegraNegocio("Data limite no passado")
    for a in dados.acoes:
        _validar_acao(db, a, dados.data_limite)
    if capa is None:
        capa = Capa(filial_id=filial.id, numero=proximo_numero(db, filial.id, "QUA-CAPA"), status="ABERTA")
        db.add(capa)
    for campo in ("tipo", "nao_conformidade_id", "titulo", "causa_raiz", "metodo_analise", "acao_imediata",
                  "acao_corretiva", "dono_id", "data_limite", "criterio_eficacia"):
        setattr(capa, campo, getattr(dados, campo))
    capa.acoes.clear()
    db.flush()
    for a in dados.acoes:
        capa.acoes.append(AcaoCapa(descricao=a.descricao, responsavel_id=a.responsavel_id, prazo=a.prazo,
                                   evidencia=a.evidencia, status="PENDENTE"))
    db.flush()
    if nc is not None and nc.status == "EM_ANALISE":
        nc.status = "EM_TRATAMENTO"
        evento(db, "NC", nc.id, "Em tratamento", f"CAPA {capa.numero}", usuario_id)
    evento(db, "CAPA", capa.id, "Salva", capa.titulo, usuario_id)
    db.flush()
    return capa


def executar_capa(db: Session, capa: Capa, usuario_id: int) -> Capa:
    if capa.status != "ABERTA":
        raise RegraNegocio(f"CAPA {capa.status.lower().replace('_', ' ')} já em execução")
    if not capa.acoes:
        raise RegraNegocio("Plano de ação sem ações: inclua ao menos uma")
    capa.status = "EM_EXECUCAO"
    evento(db, "CAPA", capa.id, "Em execução", f"{len(capa.acoes)} ação(ões)", usuario_id)
    db.flush()
    return capa


def incluir_acao(db: Session, capa: Capa, dados, usuario_id: int) -> Capa:
    if capa.status not in ("ABERTA", "EM_EXECUCAO"):
        raise RegraNegocio(f"CAPA {capa.status.lower().replace('_', ' ')} não recebe ações")
    _validar_acao(db, dados, capa.data_limite)
    capa.acoes.append(AcaoCapa(descricao=dados.descricao, responsavel_id=dados.responsavel_id, prazo=dados.prazo,
                               evidencia=dados.evidencia, status="PENDENTE"))
    evento(db, "CAPA", capa.id, "Ação incluída", dados.descricao, usuario_id)
    db.flush()
    return capa


def concluir_acao(db: Session, capa: Capa, acao_id: int, evidencia: str, usuario_id: int) -> Capa:
    if capa.status != "EM_EXECUCAO":
        raise RegraNegocio("Ações são concluídas com a CAPA em execução")
    acao = next((a for a in capa.acoes if a.id == acao_id), None)
    if acao is None:
        raise RegraNegocio("Ação não encontrada na CAPA")
    if acao.status == "CONCLUIDA":
        raise RegraNegocio("Ação já concluída")
    acao.evidencia, acao.status, acao.concluida_em = _texto(evidencia, 3, "Evidência da ação"), "CONCLUIDA", \
        date.today()
    if all(a.status == "CONCLUIDA" for a in capa.acoes):
        capa.status = "EM_VERIFICACAO"
        from app.modules.qualidade import eficacia_v10  # claude-2 — V10-AUT-081
        eficacia_v10.agendar_verificacao(db, capa)
    evento(db, "CAPA", capa.id, "Ação concluída", acao.descricao, usuario_id)
    db.flush()
    return capa


def verificar_capa(db: Session, capa: Capa, dados, usuario_id: int) -> Capa:
    if capa.status != "EM_VERIFICACAO":
        raise RegraNegocio("Conclua todas as ações antes de verificar a eficácia")
    if capa.dono_id == usuario_id:
        raise RegraNegocio("A eficácia é verificada por quem não é o dono da ação")
    texto = _texto(dados.verificacao, 10, "Verificação de eficácia")
    capa.verificacao, capa.verificado_por, capa.verificado_em = texto, usuario_id, date.today()
    if dados.eficaz:
        capa.eficaz, capa.status = True, "ENCERRADA"
        if capa.nao_conformidade_id:
            evento(db, "NC", capa.nao_conformidade_id, f"CAPA {capa.numero} eficaz", texto, usuario_id)
    else:
        if dados.nova_acao is None:
            raise RegraNegocio("Ação ineficaz: informe a nova ação do plano")
        _validar_acao(db, dados.nova_acao, capa.data_limite)
        capa.eficaz, capa.status = False, "EM_EXECUCAO"
        capa.acoes.append(AcaoCapa(descricao=dados.nova_acao.descricao, responsavel_id=dados.nova_acao.responsavel_id,
                                   prazo=dados.nova_acao.prazo, status="PENDENTE"))
    evento(db, "CAPA", capa.id, "Eficaz" if dados.eficaz else "Ineficaz", texto, usuario_id)
    db.flush()
    return capa


def cancelar_capa(db: Session, capa: Capa, motivo: str, usuario_id: int) -> Capa:
    if capa.status in ("ENCERRADA", "CANCELADA"):
        raise RegraNegocio(f"CAPA {capa.status.lower()} não pode ser cancelada")
    capa.status, capa.motivo_cancelamento = "CANCELADA", _texto(motivo, 5, "Motivo")
    evento(db, "CAPA", capa.id, "Cancelada", motivo, usuario_id)
    db.flush()
    return capa


# ==== ERP-0264 auditoria interna =============================================================================

def salvar_auditoria(db: Session, filial: Filial, dados, usuario_id: int, aud: AuditoriaQualidade | None = None
                     ) -> AuditoriaQualidade:
    if aud is not None and aud.status not in ("PLANEJADA", "EM_EXECUCAO"):
        raise RegraNegocio(f"Auditoria {aud.status.lower()} não pode ser alterada")
    if dados.auditor.strip().upper() == dados.auditado.strip().upper():
        raise RegraNegocio("Auditor não pode auditar o próprio processo (independência)")
    if dados.achados and (aud is None or aud.status == "PLANEJADA"):
        raise RegraNegocio("Achados são registrados durante a execução da auditoria")
    if aud is None:
        aud = AuditoriaQualidade(filial_id=filial.id, numero=proximo_numero(db, filial.id, "QUA-AUD"),
                                 status="PLANEJADA")
        db.add(aud)
    for campo in ("programa_auditoria", "norma_criterio", "processo", "auditor", "auditado", "data_prevista",
                  "escopo"):
        setattr(aud, campo, getattr(dados, campo))
    if aud.status == "EM_EXECUCAO":
        aud.achados.clear()
        db.flush()
        for a in dados.achados:
            aud.achados.append(AchadoAuditoria(requisito=a.requisito, descricao=a.descricao, evidencia=a.evidencia,
                                               gravidade=a.gravidade))
    db.flush()
    return aud


def iniciar_auditoria(db: Session, aud: AuditoriaQualidade, usuario_id: int) -> AuditoriaQualidade:
    if aud.status != "PLANEJADA":
        raise RegraNegocio(f"Auditoria {aud.status.lower().replace('_', ' ')} já iniciada")
    aud.status, aud.data_realizada = "EM_EXECUCAO", date.today()
    evento(db, "AUDITORIA", aud.id, "Em execução", "", usuario_id)
    db.flush()
    return aud


SEVERIDADE_ACHADO = {"NC_MAIOR": "ALTA", "NC_MENOR": "MEDIA"}


def concluir_auditoria(db: Session, aud: AuditoriaQualidade, dados, usuario_id: int) -> AuditoriaQualidade:
    if aud.status != "EM_EXECUCAO":
        raise RegraNegocio("Auditoria não está em execução")
    aud.achados_resumo = _texto(dados.achados_resumo, 10, "Resumo dos achados")
    ncs = [a for a in aud.achados if a.gravidade in SEVERIDADE_ACHADO]
    if ncs:
        aud.plano_tratamento = _texto(dados.plano_tratamento, 10, "Plano de tratamento das não conformidades")
    else:
        aud.plano_tratamento = (dados.plano_tratamento or "").strip() or None
    filial = db.get(Filial, aud.filial_id)
    for a in ncs:
        nc = abrir_nao_conformidade(
            db, filial, origem="AUDITORIA", origem_tipo="AUDITORIA", origem_id=aud.id,
            descricao=f"Auditoria {aud.numero} ({aud.norma_criterio}) — {a.requisito}: {a.descricao}"[:1000],
            severidade=SEVERIDADE_ACHADO[a.gravidade], responsavel_id=usuario_id, usuario_id=usuario_id,
            servico_afetado=aud.processo[:120],
            evidencias=[_Evidencia(a.evidencia, "DOCUMENTO", aud.data_realizada or date.today())])
        a.nao_conformidade_id = nc.id
    aud.status = "CONCLUIDA"
    evento(db, "AUDITORIA", aud.id, "Concluída", f"{len(aud.achados)} achado(s), {len(ncs)} NC", usuario_id)
    db.flush()
    return aud


class _Evidencia:
    def __init__(self, arquivo: str, tipo: str, coletado_em: date, descricao: str | None = None):
        self.arquivo, self.tipo, self.coletado_em, self.descricao = arquivo, tipo, coletado_em, descricao


def encerrar_auditoria(db: Session, aud: AuditoriaQualidade, usuario_id: int) -> AuditoriaQualidade:
    if aud.status != "CONCLUIDA":
        raise RegraNegocio("Só a auditoria concluída pode ser encerrada")
    for a in aud.achados:
        if a.nao_conformidade_id:
            nc = db.get(NaoConformidade, a.nao_conformidade_id)
            if nc.status not in ("ENCERRADA", "CANCELADA"):
                raise RegraNegocio(f"Não conformidade {nc.numero} do achado '{a.requisito}' ainda em tratamento")
    aud.status = "ENCERRADA"
    evento(db, "AUDITORIA", aud.id, "Encerrada", "", usuario_id)
    db.flush()
    return aud


def cancelar_auditoria(db: Session, aud: AuditoriaQualidade, motivo: str, usuario_id: int) -> AuditoriaQualidade:
    if aud.status not in ("PLANEJADA", "EM_EXECUCAO"):
        raise RegraNegocio(f"Auditoria {aud.status.lower()} não pode ser cancelada")
    aud.status = "CANCELADA"
    evento(db, "AUDITORIA", aud.id, "Cancelada", _texto(motivo, 5, "Motivo"), usuario_id)
    db.flush()
    return aud


# ==== ERP-0265 homologação de fornecedor =====================================================================

def pontuacao(criterios) -> Decimal:
    return q(sum((c.peso * c.nota for c in criterios), ZERO) / 10, 2)


def salvar_homologacao(db: Session, coligada_id: int, dados, h: HomologacaoQualidade | None = None
                       ) -> HomologacaoQualidade:
    if h is not None and h.status != "EM_AVALIACAO":
        raise RegraNegocio(f"Homologação {h.status.lower().replace('_', ' ')} não pode ser alterada")
    _parceiro(db, dados.fornecedor_id, coligada_id, "fornecedor")
    dup = select(HomologacaoQualidade.id).where(HomologacaoQualidade.coligada_id == coligada_id,
                                                HomologacaoQualidade.fornecedor_id == dados.fornecedor_id,
                                                HomologacaoQualidade.categoria == dados.categoria,
                                                HomologacaoQualidade.status == "EM_AVALIACAO")
    if h is not None:
        dup = dup.where(HomologacaoQualidade.id != h.id)
    if db.scalar(dup):
        raise RegraNegocio("Fornecedor já tem homologação em avaliação nesta categoria")
    if q(sum((c.peso for c in dados.criterios), ZERO)) != 100:
        raise RegraNegocio("A soma dos pesos dos critérios deve ser 100")
    nomes = [c.criterio.strip().upper() for c in dados.criterios]
    if len(set(nomes)) != len(nomes):
        raise RegraNegocio("Critério repetido")
    for c in dados.criterios:
        if c.nota < 5 and not (c.evidencia or "").strip():
            raise RegraNegocio(f"Critério {c.criterio}: nota abaixo de 5 exige evidência")
    if dados.certificacao_validade and dados.certificacao_validade < date.today():
        raise RegraNegocio("Certificação vencida")
    if dados.criticidade == "ALTA":
        if not (dados.certificacao or "").strip() or dados.certificacao_validade is None:
            raise RegraNegocio("Fornecedor de criticidade alta exige certificação com validade")
        if not (dados.documentos_legais or "").strip():
            raise RegraNegocio("Fornecedor de criticidade alta exige os documentos legais")
    if (dados.criticidade == "ALTA" or dados.categoria == "MATERIA_PRIMA") and \
            not (dados.avaliacao_capacidade or "").strip():
        raise RegraNegocio("Matéria-prima ou criticidade alta exige a avaliação de capacidade")
    if h is None:
        h = HomologacaoQualidade(coligada_id=coligada_id, numero=proximo_numero_coligada(db, coligada_id, "QUA-HOM"),
                                 status="EM_AVALIACAO")
        db.add(h)
    for campo in ("fornecedor_id", "categoria", "avaliacao_capacidade", "questionario", "certificacao",
                  "certificacao_validade", "criticidade", "documentos_legais"):
        setattr(h, campo, getattr(dados, campo))
    h.criterios.clear()
    db.flush()
    for c in dados.criterios:
        h.criterios.append(CriterioHomologacao(criterio=c.criterio.strip(), peso=c.peso, nota=c.nota,
                                               evidencia=c.evidencia))
    h.pontuacao = pontuacao(dados.criterios)
    db.flush()
    return h


def avaliar_homologacao(db: Session, h: HomologacaoQualidade, justificativa: str | None, usuario_id: int
                        ) -> HomologacaoQualidade:
    if h.status != "EM_AVALIACAO":
        raise RegraNegocio(f"Homologação {h.status.lower().replace('_', ' ')} já avaliada")
    if h.pontuacao >= 70:
        status = "HOMOLOGADO"
    elif h.pontuacao >= 50:
        status = "HOMOLOGADO_CONDICIONAL"
    else:
        status = "REPROVADO"
    if status != "HOMOLOGADO":
        justificativa = _texto(justificativa, 10, f"Justificativa ({status.lower().replace('_', ' ')})")
    cadastro = mestres.homologacao(db, h.fornecedor_id)
    if cadastro is not None:  # reflete no cadastro do fornecedor (ERP-0013)
        if status == "REPROVADO" and cadastro.situacao != "REPROVADO":
            mestres.mudar_situacao_fornecedor(db, cadastro, "REPROVADO", usuario_id,
                                              f"Homologação de qualidade {h.numero}: {justificativa}"[:300])
        elif status != "REPROVADO" and cadastro.situacao == "EM_HOMOLOGACAO":
            mestres.mudar_situacao_fornecedor(db, cadastro, "HOMOLOGADO", usuario_id, None)
    h.status, h.justificativa = status, justificativa
    h.avaliado_por, h.avaliado_em = usuario_id, date.today()
    h.validade = None if status == "REPROVADO" else _somar_meses(date.today(), 12 if h.criticidade == "ALTA" else 24)
    if h.certificacao_validade and h.validade and h.certificacao_validade < h.validade:
        h.validade = h.certificacao_validade
    evento(db, "HOMOLOGACAO", h.id, status.replace("_", " ").capitalize(), f"Pontuação {h.pontuacao}", usuario_id)
    db.flush()
    return h


def suspender_homologacao(db: Session, h: HomologacaoQualidade, motivo: str, usuario_id: int
                          ) -> HomologacaoQualidade:
    if h.status not in ("HOMOLOGADO", "HOMOLOGADO_CONDICIONAL"):
        raise RegraNegocio("Só fornecedor homologado pode ser suspenso")
    motivo = _texto(motivo, 5, "Motivo")
    cadastro = mestres.homologacao(db, h.fornecedor_id)
    if cadastro is not None and cadastro.situacao != "SUSPENSO":
        mestres.mudar_situacao_fornecedor(db, cadastro, "SUSPENSO", usuario_id,
                                          f"Qualidade {h.numero}: {motivo}"[:300])
    h.status, h.justificativa = "SUSPENSO", motivo
    evento(db, "HOMOLOGACAO", h.id, "Suspenso", motivo, usuario_id)
    db.flush()
    return h


def fornecedor_homologado(db: Session, coligada_id: int, fornecedor_id: int, categoria: str | None = None,
                          hoje: date | None = None) -> bool:
    """Para compras: há homologação de qualidade vigente (homologado ou condicional, dentro da validade)?"""
    st = select(HomologacaoQualidade).where(
        HomologacaoQualidade.coligada_id == coligada_id, HomologacaoQualidade.fornecedor_id == fornecedor_id,
        HomologacaoQualidade.status.in_(("HOMOLOGADO", "HOMOLOGADO_CONDICIONAL")))
    if categoria:
        st = st.where(HomologacaoQualidade.categoria == categoria)
    hoje = hoje or date.today()
    return any(h.validade is None or h.validade >= hoje for h in db.scalars(st))


# ==== ERP-0267 reclamações e garantia ========================================================================

def _em_garantia(db: Session, produto_id: int, serie: str | None, data: date) -> bool | None:
    if not serie:
        return None
    s = db.scalar(select(NumeroSerie).where(NumeroSerie.produto_id == produto_id,
                                            NumeroSerie.numero == serie.strip().upper()))
    if s is None or s.garantia_fim is None:
        return None
    return s.garantia_fim >= data


def salvar_reclamacao(db: Session, filial: Filial, dados, usuario_id: int, r: Reclamacao | None = None
                      ) -> Reclamacao:
    if r is not None and r.status not in ("ABERTA", "EM_ANALISE"):
        raise RegraNegocio(f"Reclamação {r.status.lower()} não pode ser alterada")
    coligada = filial.coligada_id
    _parceiro(db, dados.cliente_id, coligada, "cliente")
    produto = _produto(db, dados.produto_id, coligada)
    lote = _lote(db, dados.lote_id, coligada, produto.id)
    if nucleo.controles(db, produto.id).controla_lote and lote is None and not (dados.serie or "").strip():
        raise RegraNegocio(f"Produto {produto.codigo} controla lote: informe o lote ou a série")
    _texto(dados.descricao_falha, 10, "Descrição da falha")
    abertura = _nao_futura(dados.data_abertura or (r.data_abertura if r else date.today()), "Data de abertura")
    if r is None:
        r = Reclamacao(filial_id=filial.id, numero=proximo_numero(db, filial.id, "QUA-REC"), status="ABERTA")
        db.add(r)
    r.cliente_id, r.produto_id, r.nota_venda = dados.cliente_id, produto.id, dados.nota_venda.strip()
    r.lote_id, r.serie = lote.id if lote else None, (dados.serie or "").strip().upper() or None
    r.data_abertura, r.descricao_falha, r.severidade = abertura, dados.descricao_falha.strip(), dados.severidade
    r.prazo_resposta = abertura + timedelta(days=PRAZO_RESPOSTA_DIAS[dados.severidade])
    r.em_garantia = _em_garantia(db, produto.id, r.serie, abertura)
    r.evidencias.clear()
    db.flush()
    for e in dados.evidencias:
        r.evidencias.append(EvidenciaReclamacao(tipo=e.tipo, referencia=e.referencia, descricao=e.descricao))
    db.flush()
    return r


def analisar_reclamacao(db: Session, r: Reclamacao, dados, usuario_id: int) -> Reclamacao:
    if r.status not in ("ABERTA", "EM_ANALISE"):
        raise RegraNegocio(f"Reclamação {r.status.lower()} não pode ser analisada")
    r.analise = _texto(dados.analise, 10, "Análise técnica")
    if dados.procedente and not r.evidencias:
        raise RegraNegocio("Reclamação procedente exige evidência (foto, documento ou teste)")
    r.procedente, r.status = dados.procedente, "EM_ANALISE"
    if dados.custo is not None:
        r.custo = q(dados.custo)
    if dados.procedente and r.severidade in ("ALTA", "CRITICA") and r.nao_conformidade_id is None:
        filial = db.get(Filial, r.filial_id)
        lote = db.get(Lote, r.lote_id) if r.lote_id else None
        nc = abrir_nao_conformidade(
            db, filial, origem="CLIENTE", origem_tipo="RECLAMACAO", origem_id=r.id,
            descricao=f"Reclamação {r.numero} (NF {r.nota_venda}): {r.descricao_falha}"[:1000],
            severidade=r.severidade, responsavel_id=usuario_id, usuario_id=usuario_id, produto_id=r.produto_id,
            lote_id=r.lote_id, cliente_id=r.cliente_id, servico_afetado=f"Série {r.serie}" if r.serie else None,
            bloqueio_estoque=lote is not None and saldo_lote(db, lote) > 0,
            evidencias=[_Evidencia(e.referencia, "FOTO" if e.tipo == "FOTO" else "DOCUMENTO", r.data_abertura,
                                   e.descricao) for e in r.evidencias])
        r.nao_conformidade_id = nc.id
    evento(db, "RECLAMACAO", r.id, "Procedente" if dados.procedente else "Improcedente", r.analise, usuario_id)
    db.flush()
    return r


def responder_reclamacao(db: Session, r: Reclamacao, dados, usuario_id: int) -> Reclamacao:
    if r.status != "EM_ANALISE" or r.procedente is None:
        raise RegraNegocio("Analise a reclamação (procedência) antes de responder")
    if r.procedente and dados.tratativa == "IMPROCEDENTE":
        raise RegraNegocio("Reclamação procedente exige tratativa de reparo, troca, devolução ou crédito")
    if not r.procedente and dados.tratativa != "IMPROCEDENTE":
        raise RegraNegocio("Reclamação improcedente é respondida como improcedente")
    r.tratativa, r.tratativa_descricao = dados.tratativa, _texto(dados.tratativa_descricao, 5, "Descrição da tratativa")
    if dados.custo is not None:
        r.custo = q(dados.custo)
    r.status, r.respondida_em, r.aceite_cliente = "RESPONDIDA", date.today(), None
    evento(db, "RECLAMACAO", r.id, "Respondida", f"{r.tratativa}{' (fora do prazo)' if atrasada(r) else ''}",
           usuario_id)
    db.flush()
    return r


def atrasada(r: Reclamacao, hoje: date | None = None) -> bool:
    fim = r.respondida_em or hoje or date.today()
    return fim > r.prazo_resposta


def encerrar_reclamacao(db: Session, r: Reclamacao, aceite: bool, observacao: str | None, usuario_id: int
                        ) -> Reclamacao:
    if r.status != "RESPONDIDA":
        raise RegraNegocio("Responda a reclamação antes de registrar o aceite do cliente")
    r.aceite_cliente, r.aceite_observacao = aceite, (observacao or "").strip() or None
    if aceite:
        r.status, r.aceite_em = "ENCERRADA", date.today()
    else:
        r.aceite_observacao = _texto(observacao, 5, "Motivo da recusa do cliente")
        r.status, r.tratativa, r.respondida_em = "EM_ANALISE", None, None
    evento(db, "RECLAMACAO", r.id, "Aceita pelo cliente" if aceite else "Recusada pelo cliente",
           r.aceite_observacao or "", usuario_id)
    db.flush()
    return r


def cancelar_reclamacao(db: Session, r: Reclamacao, motivo: str, usuario_id: int) -> Reclamacao:
    if r.status not in ("ABERTA", "EM_ANALISE"):
        raise RegraNegocio(f"Reclamação {r.status.lower()} não pode ser cancelada")
    if r.nao_conformidade_id:
        raise RegraNegocio("Reclamação com não conformidade aberta não pode ser cancelada")
    r.status = "CANCELADA"
    evento(db, "RECLAMACAO", r.id, "Cancelada", _texto(motivo, 5, "Motivo"), usuario_id)
    db.flush()
    return r


# ==== ERP-0268 indicadores e melhorias =======================================================================

def _mes(competencia: date) -> tuple[date, date]:
    inicio = competencia.replace(day=1)
    return inicio, inicio.replace(day=calendar.monthrange(inicio.year, inicio.month)[1])


def custo_nao_qualidade(db: Session, filiais: list[int], inicio: date, fim: date) -> Decimal:
    nc = db.scalar(select(func.coalesce(func.sum(NaoConformidade.custo), 0)).where(
        NaoConformidade.filial_id.in_(filiais), NaoConformidade.status != "CANCELADA",
        NaoConformidade.data.between(inicio, fim)))
    rec = db.scalar(select(func.coalesce(func.sum(Reclamacao.custo), 0)).where(
        Reclamacao.filial_id.in_(filiais), Reclamacao.status != "CANCELADA",
        Reclamacao.data_abertura.between(inicio, fim)))
    return q(Decimal(str(nc or 0)) + Decimal(str(rec or 0)))


def calcular_metrica(db: Session, metrica: str, coligada_id: int, filiais: list[int], competencia: date) -> Decimal:
    inicio, fim = _mes(competencia)
    if metrica == "NC_REGISTRADAS":
        return Decimal(db.scalar(select(func.count()).select_from(NaoConformidade).where(
            NaoConformidade.filial_id.in_(filiais), NaoConformidade.status != "CANCELADA",
            NaoConformidade.data.between(inicio, fim))) or 0)
    if metrica == "CUSTO_NAO_QUALIDADE":
        return custo_nao_qualidade(db, filiais, inicio, fim)
    if metrica == "RECLAMACOES":
        return Decimal(db.scalar(select(func.count()).select_from(Reclamacao).where(
            Reclamacao.filial_id.in_(filiais), Reclamacao.status != "CANCELADA",
            Reclamacao.data_abertura.between(inicio, fim))) or 0)
    if metrica == "TAXA_REJEICAO_RECEBIMENTO":
        decididas = list(db.scalars(select(InspecaoRecebimento.status).where(
            InspecaoRecebimento.filial_id.in_(filiais),
            InspecaoRecebimento.status.in_(("LIBERADA", "LIBERADA_COM_DESVIO", "REJEITADA")),
            InspecaoRecebimento.decidido_em >= datetime.combine(inicio, datetime.min.time()),
            InspecaoRecebimento.decidido_em < datetime.combine(fim + timedelta(days=1), datetime.min.time()))))
        return q(Decimal(decididas.count("REJEITADA") * 100) / len(decididas), 4) if decididas else ZERO
    if metrica == "CAPA_NO_PRAZO":
        capas = list(db.scalars(select(Capa).where(Capa.filial_id.in_(filiais), Capa.status == "ENCERRADA",
                                                   Capa.verificado_em.between(inicio, fim))))
        no_prazo = sum(1 for c in capas if c.verificado_em <= c.data_limite)
        return q(Decimal(no_prazo * 100) / len(capas), 4) if capas else ZERO
    if metrica == "CALIBRACOES_VENCIDAS":
        return Decimal(sum(1 for i in db.scalars(select(Instrumento).where(
            Instrumento.coligada_id == coligada_id, Instrumento.status == "ATIVO"))
            if i.proxima_validade is None or i.proxima_validade < fim))
    raise RegraNegocio(f"Métrica {metrica} sem cálculo automático")


def salvar_indicador(db: Session, coligada_id: int, dados, ind: IndicadorQualidade | None = None
                     ) -> IndicadorQualidade:
    codigo = dados.codigo.strip().upper()
    dup = select(IndicadorQualidade.id).where(IndicadorQualidade.coligada_id == coligada_id,
                                              IndicadorQualidade.codigo == codigo)
    if ind is not None:
        dup = dup.where(IndicadorQualidade.id != ind.id)
        if ind.metrica != dados.metrica and ind.serie:
            raise RegraNegocio("Indicador com apuração não pode trocar de métrica")
    if db.scalar(dup):
        raise RegraNegocio(f"Indicador {codigo} já cadastrado")
    if dados.metrica in ("TAXA_REJEICAO_RECEBIMENTO", "CAPA_NO_PRAZO") and dados.meta > 100:
        raise RegraNegocio("Meta percentual acima de 100")
    if ind is None:
        ind = IndicadorQualidade(coligada_id=coligada_id)
        db.add(ind)
    ind.codigo = codigo
    for campo in ("indicador", "processo", "metrica", "unidade", "sentido", "meta", "ativo"):
        setattr(ind, campo, getattr(dados, campo))
    db.flush()
    return ind


def apurar_indicador(db: Session, ind: IndicadorQualidade, competencia: date, valor: Decimal | None,
                     filiais: list[int], usuario_id: int) -> SerieIndicador:
    if not ind.ativo:
        raise RegraNegocio("Indicador inativo")
    inicio, fim = _mes(competencia)
    if inicio > date.today():
        raise RegraNegocio("Competência futura não pode ser apurada")
    if ind.metrica == "MANUAL":
        if valor is None:
            raise RegraNegocio("Indicador manual: informe o valor apurado")
        origem = "MANUAL"
    else:
        valor, origem = calcular_metrica(db, ind.metrica, ind.coligada_id, filiais, inicio), "AUTOMATICA"
    linha = next((s for s in ind.serie if s.competencia == inicio), None)
    if linha is None:
        linha = SerieIndicador(competencia=inicio)
        ind.serie.append(linha)
    atingido = valor >= ind.meta if ind.sentido == "MAIOR_MELHOR" else valor <= ind.meta
    linha.valor, linha.meta, linha.variacao, linha.origem = q(valor, 4), ind.meta, q(valor - ind.meta, 4), origem
    linha.resultado = "ATINGIDO" if atingido else "NAO_ATINGIDO"
    linha.custo_nao_qualidade = custo_nao_qualidade(db, filiais, inicio, fim)
    db.flush()
    evento(db, "INDICADOR", ind.id, f"Apurado {inicio:%m/%Y}", f"{linha.valor} ({linha.resultado})", usuario_id)
    return linha


def plano_melhoria(db: Session, ind: IndicadorQualidade, serie_id: int, dados, filial: Filial | None,
                   usuario_id: int) -> SerieIndicador:
    linha = next((s for s in ind.serie if s.id == serie_id), None)
    if linha is None:
        raise RegraNegocio("Competência não apurada")
    if linha.resultado == "ATINGIDO":
        raise RegraNegocio("Meta atingida: plano de melhoria não é exigido")
    linha.plano_melhoria = _texto(dados.plano_melhoria, 10, "Plano de melhoria")
    if dados.abrir_capa and linha.capa_id is None:
        if filial is None:
            raise RegraNegocio("Selecione uma filial para abrir a ação preventiva")
        limite = date.today() + timedelta(days=30)
        capa = Capa(filial_id=filial.id, numero=proximo_numero(db, filial.id, "QUA-CAPA"), status="ABERTA",
                    tipo="PREVENTIVA", titulo=f"Melhoria do indicador {ind.codigo} ({linha.competencia:%m/%Y})",
                    causa_raiz=linha.plano_melhoria[:1000], metodo_analise="PDCA",
                    acao_imediata=f"Análise do desvio de {linha.variacao} {ind.unidade}"[:500],
                    acao_corretiva=linha.plano_melhoria[:1000], dono_id=usuario_id, data_limite=limite,
                    criterio_eficacia=f"{ind.indicador} dentro da meta {ind.meta} {ind.unidade}"[:500])
        capa.acoes.append(AcaoCapa(descricao=linha.plano_melhoria[:300], responsavel_id=usuario_id, prazo=limite,
                                   status="PENDENTE"))
        db.add(capa)
        db.flush()
        linha.capa_id = capa.id
        evento(db, "CAPA", capa.id, "Aberta", f"Indicador {ind.codigo}", usuario_id)
    evento(db, "INDICADOR", ind.id, f"Plano {linha.competencia:%m/%Y}", linha.plano_melhoria, usuario_id)
    db.flush()
    return linha


def painel(db: Session, filiais: list[int], coligada_id: int) -> dict:
    hoje = date.today()
    inicio, fim = _mes(hoje)

    def contar(modelo, *cond):
        return db.scalar(select(func.count()).select_from(modelo).where(*cond)) or 0

    nc_abertas = {sev: contar(NaoConformidade, NaoConformidade.filial_id.in_(filiais),
                              NaoConformidade.severidade == sev,
                              NaoConformidade.status.in_(("ABERTA", "EM_ANALISE", "EM_TRATAMENTO")))
                  for sev in ("CRITICA", "ALTA", "MEDIA", "BAIXA")}
    instrumentos = list(db.scalars(select(Instrumento).where(Instrumento.coligada_id == coligada_id,
                                                             Instrumento.status != "INATIVO")))
    return {
        "nc_abertas": nc_abertas,
        "nc_abertas_total": sum(nc_abertas.values()),
        "capas_vencidas": contar(Capa, Capa.filial_id.in_(filiais), Capa.status.in_(("ABERTA", "EM_EXECUCAO",
                                                                                      "EM_VERIFICACAO")),
                                 Capa.data_limite < hoje),
        "capas_em_andamento": contar(Capa, Capa.filial_id.in_(filiais),
                                     Capa.status.in_(("ABERTA", "EM_EXECUCAO", "EM_VERIFICACAO"))),
        "quarentenas_retidas": contar(Quarentena, Quarentena.filial_id.in_(filiais), Quarentena.status == "RETIDA"),
        "inspecoes_em_aberto": contar(InspecaoQualidade, InspecaoQualidade.filial_id.in_(filiais),
                                      InspecaoQualidade.status.in_(("ABERTA", "EM_INSPECAO"))),
        "inspecoes_recebimento_em_aberto": contar(InspecaoRecebimento, InspecaoRecebimento.filial_id.in_(filiais),
                                                  InspecaoRecebimento.status.in_(("PENDENTE", "EM_ANALISE"))),
        "reclamacoes_abertas": contar(Reclamacao, Reclamacao.filial_id.in_(filiais),
                                      Reclamacao.status.in_(("ABERTA", "EM_ANALISE", "RESPONDIDA"))),
        "reclamacoes_atrasadas": contar(Reclamacao, Reclamacao.filial_id.in_(filiais),
                                        Reclamacao.status.in_(("ABERTA", "EM_ANALISE")),
                                        Reclamacao.prazo_resposta < hoje),
        "instrumentos_vencidos": sum(1 for i in instrumentos if situacao_instrumento(i, hoje) == "VENCIDO"),
        "instrumentos_vencendo_30d": sum(1 for i in instrumentos if situacao_instrumento(i, hoje) == "ATIVO"
                                         and i.proxima_validade <= hoje + timedelta(days=30)),
        "fornecedores_homologados": contar(HomologacaoQualidade, HomologacaoQualidade.coligada_id == coligada_id,
                                           HomologacaoQualidade.status.in_(("HOMOLOGADO", "HOMOLOGADO_CONDICIONAL"))),
        "auditorias_planejadas": contar(AuditoriaQualidade, AuditoriaQualidade.filial_id.in_(filiais),
                                        AuditoriaQualidade.status.in_(("PLANEJADA", "EM_EXECUCAO"))),
        "custo_nao_qualidade_mes": custo_nao_qualidade(db, filiais, inicio, fim),
    }
