"""Regras da logística e transportes. Sem commit; a rota confirma.

Integrações: lê pedidos/NF de venda e de compra (movimentos), CT-e/MDF-e (fiscal), calendário de dias úteis
(corporativo); cria títulos pelo serviço do Financeiro (frete a pagar, cobrança de avaria da transportadora).
"""
import hashlib
import hmac
import json
import math
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import ROUND_CEILING, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, chave_nfe_valida, cnpj_valido, cpf_valido, q, ratear, so_digitos
from app.config import settings
from app.modules.cadastros.models import Parceiro, Produto
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero
from app.modules.logistica.models import (
    AcaoOcorrencia, CargaContainer, ComprovanteEntrega, Consolidacao, Container, ContratacaoFrete, CotacaoFrete,
    CustoFrete, EventoRastreio, FaixaFrete, ItemConsolidado, ItemEntrega, OcorrenciaTransporte, OrdemTransporte,
    ParadaEntrega, ParadaRoteiro, RateioCusto, Romaneio, Roteiro, TabelaFrete, VolumeCarga,
)
from app.modules.movimentos.models import Movimento, MovimentoItem

MODAIS = ("RODOVIARIO", "AEREO", "MARITIMO", "FERROVIARIO", "CABOTAGEM")
FINAIS = ("ENTREGUE", "ENTREGUE_PARCIAL", "RECUSADA")
TIPOS_CONTAINER = {  # capacidade de carga útil (kg) e cúbica (m³) de referência
    "20DC": (Decimal(28200), Decimal("33.2")), "40DC": (Decimal(26700), Decimal("67.7")),
    "40HC": (Decimal(26500), Decimal("76.3")), "20RF": (Decimal(27400), Decimal("28.3")),
    "40RF": (Decimal(29000), Decimal("59.3")),
}
FLUXO_CONTAINER = ["PLANEJADO", "EMBARCADO", "EM_TRANSITO", "NO_PORTO", "LIBERADO", "RECEBIDO"]


def _usuario(db: Session) -> int | None:
    return db.info.get("usuario_id")


# ---- utilitários ----------------------------------------------------------------------------------

def minutos(hhmm: str | None) -> int | None:
    if not hhmm:
        return None
    m = re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)", hhmm)
    if not m:
        raise RegraNegocio(f"Horário '{hhmm}' fora do formato HH:MM")
    return int(m.group(1)) * 60 + int(m.group(2))


def hhmm(total: int) -> str:
    total = max(0, total)
    return f"{(total // 60) % 24:02d}:{total % 60:02d}"


def distancia_km(lat1, lon1, lat2, lon2) -> Decimal:
    """Distância em linha reta (haversine) × 1,3 de fator de sinuosidade da malha viária."""
    r = 6371.0
    p1, p2 = math.radians(float(lat1)), math.radians(float(lat2))
    dp, dl = p2 - p1, math.radians(float(lon2) - float(lon1))
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return q(Decimal(2 * r * math.asin(math.sqrt(a)) * 1.3))


def iso6346_valido(codigo: str) -> bool:
    """Código de container: 3 letras do dono + categoria (U/J/Z) + 6 dígitos + dígito verificador."""
    c = (codigo or "").upper()
    if not re.fullmatch(r"[A-Z]{3}[UJZ]\d{7}", c):
        return False
    valores, v = {}, 10
    for letra in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        if v % 11 == 0:
            v += 1
        valores[letra] = v
        v += 1
    soma = sum((valores[ch] if ch.isalpha() else int(ch)) * 2 ** i for i, ch in enumerate(c[:10]))
    return soma % 11 % 10 == int(c[10])


def placa_valida(placa: str | None) -> bool:
    return bool(re.fullmatch(r"[A-Z]{3}\d[A-Z0-9]\d{2}", (placa or "").upper()))


def chave_documento_valida(chave: str | None, modelo: str) -> bool:
    d = so_digitos(chave)
    return chave_nfe_valida(d) and d[20:22] == modelo


def somar_dias_uteis(db: Session, filial_id: int, inicio: date, dias: int) -> date:
    from app.modules.corporativo.service import nao_uteis
    cache: dict[int, set[date]] = {}
    d, n = inicio, 0
    while n < dias:
        d += timedelta(days=1)
        if d.year not in cache:
            cache[d.year] = nao_uteis(db, filial_id, d.year)
        if d not in cache[d.year]:
            n += 1
    return d


def _parceiro(db: Session, parceiro_id: int | None, coligada_id: int, papel: str = "Transportadora") -> Parceiro:
    p = db.get(Parceiro, parceiro_id) if parceiro_id else None
    if p is None or not p.ativo or p.coligada_id not in (None, coligada_id):
        raise RegraNegocio(f"{papel} não encontrada, inativa ou de outra coligada")
    if papel == "Transportadora" and not p.eh_fornecedor:
        raise RegraNegocio("A transportadora precisa estar cadastrada como fornecedor")
    return p


def _coligada(db: Session, filial_id: int) -> int:
    return db.get(Filial, filial_id).coligada_id


def _movimento(db: Session, movimento_id: int, filial_ids: list[int], classe: str = "VENDA") -> Movimento:
    m = db.get(Movimento, movimento_id)
    if m is None or m.filial_id not in filial_ids:
        raise RegraNegocio("Pedido/nota não encontrado nas filiais permitidas")
    if m.tipo.classe != classe:
        raise RegraNegocio(f"O documento {m.tipo.codigo} não é de {classe.lower()}")
    if m.status == "CANCELADO":
        raise RegraNegocio("Documento cancelado não entra em transporte")
    return m


def _documento(m: Movimento) -> str:
    return f"{m.tipo.codigo} nº {m.numero or m.id}"


# ---- tabela de frete e cálculo (ERP-0081) -----------------------------------------------------------

def validar_tabela(t: TabelaFrete) -> None:
    if t.modal not in MODAIS:
        raise RegraNegocio("Modal inválido")
    if t.vigencia_fim and t.vigencia_fim < t.vigencia_inicio:
        raise RegraNegocio("Fim da vigência anterior ao início")
    if not t.faixas:
        raise RegraNegocio("Tabela de frete sem faixas de peso")
    limites = [f.peso_ate for f in t.faixas]
    if any(b <= a for a, b in zip(limites, limites[1:])) or limites[0] <= 0:
        raise RegraNegocio("Faixas de peso devem ser positivas e crescentes, sem repetição")
    valores = [f.valor for f in sorted(t.faixas, key=lambda f: f.peso_ate)]
    if any(b < a for a, b in zip(valores, valores[1:])):
        raise RegraNegocio("O valor de uma faixa não pode ser menor que o da faixa anterior")


def calcular_frete(t: TabelaFrete, peso: Decimal, volume_m3: Decimal, valor_mercadoria: Decimal,
                   distancia: Decimal) -> dict:
    """Peso taxado = maior entre o real e o cubado; frete peso pela faixa (excedente por kg acima da última);
    soma ad valorem, GRIS, pedágio por fração de 100 kg e valor por km; respeita o frete mínimo."""
    cubado = q(volume_m3 * t.fator_cubagem, 4)
    taxado = max(peso, cubado)
    faixas = sorted(t.faixas, key=lambda f: f.peso_ate)
    faixa = next((f for f in faixas if taxado <= f.peso_ate), None)
    if faixa is not None:
        frete_peso = faixa.valor
    else:
        ultima = faixas[-1]
        frete_peso = q(ultima.valor + (taxado - ultima.peso_ate) * t.excedente_kg)
    fracoes = (taxado / 100).to_integral_value(rounding=ROUND_CEILING)
    comp = [("FRETE PESO", q(frete_peso)), ("AD VALOREM", q(valor_mercadoria * t.ad_valorem_percentual / 100)),
            ("GRIS", q(valor_mercadoria * t.gris_percentual / 100)), ("PEDAGIO", q(fracoes * t.pedagio_fracao_100kg)),
            ("DISTANCIA", q(distancia * t.valor_km))]
    soma = q(sum((v for _, v in comp), ZERO))
    if soma < t.frete_minimo:
        comp.append(("COMPLEMENTO MINIMO", q(t.frete_minimo - soma)))
        soma = q(t.frete_minimo)
    return {"peso_real": peso, "peso_cubado": cubado, "peso_taxado": taxado, "total": soma,
            "componentes": [{"nome": n, "valor": float(v)} for n, v in comp if v]}


def tabelas_vigentes(db: Session, coligada_id: int, modal: str, uf_origem: str, uf_destino: str,
                     data: date) -> list[TabelaFrete]:
    st = select(TabelaFrete).where(TabelaFrete.coligada_id == coligada_id, TabelaFrete.ativo.is_(True),
                                   TabelaFrete.modal == modal, TabelaFrete.vigencia_inicio <= data)
    return [t for t in db.scalars(st)
            if (t.vigencia_fim is None or t.vigencia_fim >= data)
            and t.uf_origem in (None, "", uf_origem) and t.uf_destino in (None, "", uf_destino)]


# ---- contratação de frete (ERP-0081) -----------------------------------------------------------------

def validar_contratacao(c: ContratacaoFrete) -> None:
    if c.modal not in MODAIS:
        raise RegraNegocio("Modal inválido")
    if c.peso_estimado <= 0:
        raise RegraNegocio("Peso estimado deve ser positivo")
    if (c.modal == "AEREO" or c.tipo_carga == "FRACIONADA") and c.volume_estimado <= 0:
        raise RegraNegocio("Carga fracionada ou aérea exige o volume (m³) para a cubagem")
    if (c.tipo_carga == "PERIGOSA" or c.valor_mercadoria > 50000) and not (c.seguro and c.apolice_seguro):
        raise RegraNegocio("Carga perigosa ou acima de R$ 50.000,00 exige seguro com número de apólice")


def cotar(db: Session, c: ContratacaoFrete) -> ContratacaoFrete:
    if c.estado not in ("RASCUNHO", "COTADA"):
        raise RegraNegocio(f"Contratação {c.estado.lower()} não recebe nova cotação")
    validar_contratacao(c)
    for cot in [x for x in c.cotacoes if x.origem == "TABELA"]:
        c.cotacoes.remove(cot)
    db.flush()
    tabelas = tabelas_vigentes(db, _coligada(db, c.filial_id), c.modal, c.uf_origem, c.uf_destino, c.data_coleta)
    for t in tabelas:
        calc = calcular_frete(t, c.peso_estimado, c.volume_estimado, c.valor_mercadoria, c.distancia_km)
        c.cotacoes.append(CotacaoFrete(transportadora_id=t.transportadora_id, tabela_id=t.id, origem="TABELA",
                                       modal=t.modal, preco=calc["total"], prazo_dias=t.prazo_dias,
                                       componentes=json.dumps(calc["componentes"])))
    if not c.cotacoes:
        raise RegraNegocio(f"Nenhuma tabela de frete vigente para {c.uf_origem} → {c.uf_destino} "
                           f"({c.modal.lower()}); informe uma cotação manual")
    c.estado = "COTADA"
    db.flush()
    return c


def cotacao_manual(db: Session, c: ContratacaoFrete, dados: dict) -> CotacaoFrete:
    if c.estado not in ("RASCUNHO", "COTADA"):
        raise RegraNegocio(f"Contratação {c.estado.lower()} não recebe nova cotação")
    _parceiro(db, dados["transportadora_id"], _coligada(db, c.filial_id))
    cot = CotacaoFrete(origem="MANUAL", **dados)
    c.cotacoes.append(cot)
    c.estado = "COTADA"
    db.flush()
    return cot


def contratar(db: Session, c: ContratacaoFrete, cotacao_id: int, justificativa: str | None) -> ContratacaoFrete:
    if c.estado != "COTADA":
        raise RegraNegocio("Só contratação cotada pode ser contratada")
    cot = next((x for x in c.cotacoes if x.id == cotacao_id), None)
    if cot is None:
        raise RegraNegocio("Cotação não pertence a esta contratação")
    menor = min(x.preco for x in c.cotacoes)
    if cot.preco > menor and not (justificativa or "").strip():
        raise RegraNegocio(f"A cotação escolhida não é a de menor preço ({menor}); justifique a escolha")
    for x in c.cotacoes:
        x.escolhida = x.id == cot.id
    if justificativa:
        cot.observacao = justificativa[:255]
    c.transportadora_id, c.valor_frete, c.prazo_contratado, c.modal = cot.transportadora_id, cot.preco, cot.prazo_dias, cot.modal
    c.data_prevista = somar_dias_uteis(db, c.filial_id, c.data_coleta, cot.prazo_dias)
    c.responsavel_id = c.responsavel_id or _usuario(db)
    c.estado = "CONTRATADA"
    db.flush()
    return c


def cancelar_contratacao(db: Session, c: ContratacaoFrete, motivo: str) -> ContratacaoFrete:
    if c.estado == "CANCELADA":
        raise RegraNegocio("Contratação já cancelada")
    em_uso = db.scalar(select(func.count()).select_from(OrdemTransporte).where(
        OrdemTransporte.contratacao_id == c.id, OrdemTransporte.estado != "CANCELADA"))
    if em_uso:
        raise RegraNegocio("Há ordem de transporte ativa para esta contratação; cancele a ordem antes")
    c.estado, c.motivo_cancelamento = "CANCELADA", motivo[:255]
    return c


# ---- ordem de transporte, paradas e saldo a entregar (ERP-0082) -----------------------------------------

def saldo_item(db: Session, movimento_item: MovimentoItem, ignorar_parada_id: int | None = None) -> Decimal:
    """Quantidade ainda não comprometida: pendente em ordem ativa conta inteira; entregue conta o aceito
    (o recusado ou avariado volta para o saldo a entregar)."""
    comprometido = ZERO
    for ie, p in db.execute(select(ItemEntrega, ParadaEntrega).join(ParadaEntrega, ParadaEntrega.id == ItemEntrega.parada_id)
                            .join(OrdemTransporte, OrdemTransporte.id == ParadaEntrega.ordem_id)
                            .where(ItemEntrega.movimento_item_id == movimento_item.id,
                                   OrdemTransporte.estado != "CANCELADA", ParadaEntrega.status != "CANCELADA")):
        if p.id == ignorar_parada_id:
            continue
        comprometido += ie.quantidade if p.status == "PENDENTE" else ie.quantidade_aceita
    return q(movimento_item.quantidade - movimento_item.quantidade_devolvida - comprometido, 4)


def _validar_veiculo(o: OrdemTransporte) -> None:
    if o.veiculo_placa and not placa_valida(o.veiculo_placa):
        raise RegraNegocio("Placa inválida (padrão ABC1234 ou Mercosul ABC1D23)")
    if o.motorista_cpf and not cpf_valido(o.motorista_cpf):
        raise RegraNegocio("CPF do motorista inválido")


def criar_ordem(db: Session, filial: Filial, dados: dict) -> OrdemTransporte:
    numero = proximo_numero(db, filial.id, "LOG-OT")
    o = OrdemTransporte(filial_id=filial.id, numero=numero, codigo_rastreio=f"OT{filial.id:03d}{numero:07d}", **dados)
    if o.transportadora_id:
        _parceiro(db, o.transportadora_id, filial.coligada_id)
    if o.contratacao_id:
        c = db.get(ContratacaoFrete, o.contratacao_id)
        if c is None or c.filial_id != filial.id or c.estado != "CONTRATADA":
            raise RegraNegocio("A ordem só nasce de contratação de frete contratada, da mesma filial")
        o.transportadora_id, o.modal = c.transportadora_id, c.modal
        o.valor_frete_previsto, o.entrega_prevista = c.valor_frete, c.data_prevista
        o.origem = o.origem or c.origem
    o.veiculo_placa = (o.veiculo_placa or "").upper() or None
    _validar_veiculo(o)
    db.add(o)
    db.flush()
    return o


def alterar_ordem(db: Session, o: OrdemTransporte, dados: dict) -> OrdemTransporte:
    if o.estado != "ABERTA":
        raise RegraNegocio(f"Ordem {o.estado.lower()} não pode ser alterada")
    for k, v in dados.items():
        setattr(o, k, v)
    if o.transportadora_id:
        _parceiro(db, o.transportadora_id, _coligada(db, o.filial_id))
    o.veiculo_placa = (o.veiculo_placa or "").upper() or None
    _validar_veiculo(o)
    db.flush()
    return o


def incluir_documento(db: Session, o: OrdemTransporte, movimento_id: int, filial_ids: list[int], *,
                      janela_inicio: str | None = None, janela_fim: str | None = None,
                      latitude: Decimal | None = None, longitude: Decimal | None = None, volumes: int | None = None,
                      itens: dict[int, Decimal] | None = None) -> ParadaEntrega:
    """Acrescenta uma entrega com o saldo a entregar de cada item (ou as quantidades informadas: entrega parcial)."""
    if o.estado != "ABERTA":
        raise RegraNegocio("Só ordem aberta recebe documentos")
    m = _movimento(db, movimento_id, filial_ids)
    if m.parceiro is None:
        raise RegraNegocio("Documento sem destinatário")
    ini, fim = minutos(janela_inicio), minutos(janela_fim)
    if ini is not None and fim is not None and fim <= ini:
        raise RegraNegocio("Janela de entrega: o fim deve ser depois do início")
    p = m.parceiro
    parada = ParadaEntrega(sequencia=len(o.paradas) + 1, parceiro_id=p.id, movimento_id=m.id, documento=_documento(m),
                           endereco=", ".join(x for x in (p.logradouro, p.numero, p.bairro) if x) or None,
                           cidade=p.cidade, uf=p.uf, latitude=latitude, longitude=longitude, janela_inicio=janela_inicio,
                           janela_fim=janela_fim, previsao=o.entrega_prevista, volumes=volumes or 1)
    peso, valor = ZERO, ZERO
    for mi in m.itens:
        saldo = saldo_item(db, mi)
        qtd = saldo if itens is None else Decimal(itens.get(mi.id, 0))
        if qtd <= 0:
            continue
        if qtd > saldo:
            raise RegraNegocio(f"Item {mi.item}: quantidade {qtd.normalize()} maior que o saldo a entregar "
                               f"({saldo.normalize()})")
        produto = db.get(Produto, mi.produto_id)
        parada.itens.append(ItemEntrega(movimento_item_id=mi.id, produto_id=mi.produto_id,
                                        descricao=f"{produto.codigo} {produto.descricao}"[:160], quantidade=qtd))
        peso += qtd * (produto.peso_bruto or ZERO)
        valor += mi.valor_bruto * qtd / mi.quantidade if mi.quantidade else ZERO
    if not parada.itens:
        raise RegraNegocio(f"{_documento(m)} não tem saldo a entregar")
    parada.peso, parada.valor = q(peso, 4), q(valor)
    o.paradas.append(parada)
    db.flush()
    return parada


def remover_parada(db: Session, o: OrdemTransporte, parada_id: int) -> None:
    if o.estado != "ABERTA":
        raise RegraNegocio("Só ordem aberta tem paradas removidas")
    parada = next((p for p in o.paradas if p.id == parada_id), None)
    if parada is None:
        raise RegraNegocio("Parada não pertence à ordem")
    o.paradas.remove(parada)
    for i, p in enumerate(o.paradas, start=1):
        p.sequencia = i
    db.flush()


def reordenar_paradas(db: Session, o: OrdemTransporte, ids: list[int]) -> None:
    if o.estado != "ABERTA":
        raise RegraNegocio("Só ordem aberta é resequenciada")
    if sorted(ids) != sorted(p.id for p in o.paradas):
        raise RegraNegocio("Informe todas as paradas da ordem, cada uma uma vez")
    pos = {pid: i for i, pid in enumerate(ids, start=1)}
    for p in o.paradas:
        p.sequencia = pos[p.id]
    db.flush()


def vincular_documentos_fiscais(db: Session, o: OrdemTransporte, dados: dict) -> OrdemTransporte:
    from app.modules.fiscal.documentos_models import ConhecimentoTransporte, Manifesto
    if o.estado not in ("ABERTA", "EM_TRANSITO"):
        raise RegraNegocio(f"Ordem {o.estado.lower()} não recebe documentos fiscais")
    if dados.get("cte_id"):
        c = db.get(ConhecimentoTransporte, dados["cte_id"])
        if c is None or c.filial_id != o.filial_id:
            raise RegraNegocio("CT-e não encontrado nesta filial")
        if c.estado != "AUTORIZADO":
            raise RegraNegocio("Só CT-e autorizado é vinculado à ordem")
        o.cte_id, o.chave_cte = c.id, c.chave
    elif dados.get("chave_cte"):
        if not chave_documento_valida(dados["chave_cte"], "57"):
            raise RegraNegocio("Chave de CT-e inválida (44 dígitos, modelo 57, dígito verificador)")
        o.cte_id, o.chave_cte = None, so_digitos(dados["chave_cte"])
    if dados.get("mdfe_id"):
        m = db.get(Manifesto, dados["mdfe_id"])
        if m is None or m.filial_id != o.filial_id:
            raise RegraNegocio("MDF-e não encontrado nesta filial")
        if m.estado not in ("AUTORIZADO", "RASCUNHO"):
            raise RegraNegocio(f"MDF-e {m.estado.lower()} não pode ser vinculado")
        o.mdfe_id, o.chave_mdfe = m.id, m.chave
    elif dados.get("chave_mdfe"):
        if not chave_documento_valida(dados["chave_mdfe"], "58"):
            raise RegraNegocio("Chave de MDF-e inválida (44 dígitos, modelo 58, dígito verificador)")
        o.mdfe_id, o.chave_mdfe = None, so_digitos(dados["chave_mdfe"])
    db.flush()
    return o


def _evento(db: Session, *, ordem: OrdemTransporte | None = None, container: Container | None = None,
            status: str, local: str, descricao: str | None = None, quando: datetime | None = None,
            parada_id: int | None = None, origem: str = "SISTEMA", evidencia: str | None = None) -> EventoRastreio:
    quando = quando or datetime.now()
    e = EventoRastreio(ordem_id=ordem.id if ordem else None, container_id=container.id if container else None,
                       parada_id=parada_id, data_hora=quando, local=local[:120], status=status,
                       descricao=(descricao or "")[:255] or None, evidencia=evidencia, origem=origem,
                       usuario_id=_usuario(db))
    db.add(e)
    if ordem is not None:
        ordem.ultimo_local, ordem.ultimo_evento_em = local[:120], quando
    db.flush()
    return e


def despachar(db: Session, o: OrdemTransporte) -> OrdemTransporte:
    if o.estado != "ABERTA":
        raise RegraNegocio(f"Ordem {o.estado.lower()} não pode ser despachada")
    if not o.paradas:
        raise RegraNegocio("Ordem sem entregas")
    if not (o.veiculo_placa and o.motorista_nome):
        raise RegraNegocio("Informe veículo e motorista antes do despacho")
    peso = sum((p.peso for p in o.paradas), ZERO)
    if o.capacidade_kg and peso > o.capacidade_kg:
        raise RegraNegocio(f"Carga de {q(peso, 2)} kg excede a capacidade do veículo ({q(o.capacidade_kg, 2)} kg)")
    filial = db.get(Filial, o.filial_id)
    interestadual = any(p.uf != filial.uf for p in o.paradas)
    if o.transportadora_id is None and interestadual and not o.chave_mdfe:
        raise RegraNegocio("Transporte interestadual com frota própria exige MDF-e vinculado")
    romaneio = db.scalar(select(Romaneio).where(Romaneio.ordem_id == o.id, Romaneio.estado != "CANCELADO"))
    if romaneio is not None and romaneio.estado == "ABERTO":
        raise RegraNegocio(f"Romaneio {romaneio.numero} ainda não conferido")
    o.estado, o.data_saida = "EM_TRANSITO", datetime.now()
    if o.entrega_prevista:
        o.previsao_chegada = o.previsao_chegada or datetime.combine(o.entrega_prevista, datetime.min.time()).replace(hour=18)
    _evento(db, ordem=o, status="EM_TRANSITO", local=o.origem or f"{filial.cidade}/{filial.uf}",
            descricao=f"Saída do veículo {o.veiculo_placa}")
    return o


def cancelar_ordem(db: Session, o: OrdemTransporte, motivo: str) -> OrdemTransporte:
    if o.estado != "ABERTA":
        raise RegraNegocio("Só ordem aberta é cancelada; em trânsito registre ocorrência e o POD")
    o.estado, o.motivo_cancelamento = "CANCELADA", motivo[:255]
    for p in o.paradas:
        p.status = "CANCELADA"
    for r in db.scalars(select(Romaneio).where(Romaneio.ordem_id == o.id, Romaneio.estado != "CANCELADO")):
        r.estado = "CANCELADO"
    db.flush()
    return o


def _concluir_se_tudo_entregue(db: Session, o: OrdemTransporte) -> None:
    ativas = [p for p in o.paradas if p.status != "CANCELADA"]
    if ativas and all(p.status in FINAIS for p in ativas):
        o.estado = "ENTREGUE" if all(p.status == "ENTREGUE" for p in ativas) else "ENTREGUE_PARCIAL"
        o.concluida_em = datetime.now()


# ---- rastreamento (ERP-0085) ---------------------------------------------------------------------------

STATUS_RASTREIO = ("COLETADO", "EM_TRANSITO", "CHEGADA_UNIDADE", "SAIU_PARA_ENTREGA", "AGUARDANDO_RETIRADA",
                   "OCORRENCIA", "EMBARCADO", "DESEMBARCADO", "ADUANA")


def registrar_evento(db: Session, *, ordem: OrdemTransporte | None = None, container: Container | None = None,
                     dados: dict) -> EventoRastreio:
    if dados["status"] not in STATUS_RASTREIO:
        raise RegraNegocio("Status de rastreio inválido; a entrega é registrada pelo comprovante (POD)")
    quando = dados.get("data_hora") or datetime.now()
    if quando > datetime.now() + timedelta(minutes=5):
        raise RegraNegocio("Evento com data futura")
    alvo = EventoRastreio.ordem_id == ordem.id if ordem else EventoRastreio.container_id == container.id
    ultimo = db.scalar(select(func.max(EventoRastreio.data_hora)).where(alvo))
    if ultimo and quando < ultimo:
        raise RegraNegocio(f"Evento anterior ao último registrado ({ultimo:%d/%m/%Y %H:%M})")
    if ordem is not None:
        if ordem.estado != "EM_TRANSITO":
            raise RegraNegocio("Rastreio só para ordem em trânsito")
        if dados.get("previsao_chegada"):
            ordem.previsao_chegada = dados["previsao_chegada"]
    if container is not None and container.status in ("PLANEJADO", "CANCELADO", "RECEBIDO"):
        raise RegraNegocio(f"Container {container.status.lower()} não recebe eventos de rastreio")
    return _evento(db, ordem=ordem, container=container, status=dados["status"], local=dados["local"],
                   descricao=dados.get("descricao"), quando=quando, evidencia=dados.get("evidencia"),
                   origem=dados.get("origem") or "MANUAL")


# ---- roteirização (ERP-0083) ---------------------------------------------------------------------------

def definir_paradas_roteiro(db: Session, r: Roteiro, paradas: list[dict], filial_ids: list[int]) -> None:
    """Paradas a partir dos pedidos: destinatário e endereço do cliente, peso pelo saldo a entregar."""
    if r.estado not in ("RASCUNHO", "SUGERIDO"):
        raise RegraNegocio(f"Roteiro {r.estado.lower()} não é alterado")
    vistos = set()
    r.paradas.clear()
    for d in paradas:
        if d["movimento_id"] in vistos:
            raise RegraNegocio("Pedido repetido no roteiro")
        vistos.add(d["movimento_id"])
        m = _movimento(db, d["movimento_id"], filial_ids)
        ini, fim = minutos(d.get("janela_inicio")), minutos(d.get("janela_fim"))
        if ini is not None and fim is not None and fim <= ini:
            raise RegraNegocio(f"{_documento(m)}: janela de entrega com fim antes do início")
        peso = ZERO
        for mi in m.itens:
            saldo = saldo_item(db, mi)
            if saldo > 0:
                peso += saldo * (db.get(Produto, mi.produto_id).peso_bruto or ZERO)
        p = m.parceiro
        r.paradas.append(ParadaRoteiro(movimento_id=m.id, parceiro_id=p.id, latitude=d["latitude"],
                                       longitude=d["longitude"], janela_inicio=d.get("janela_inicio"),
                                       janela_fim=d.get("janela_fim"), peso=q(peso, 4),
                                       volume_m3=Decimal(d.get("volume_m3") or 0),
                                       endereco=f"{p.nome} — {p.logradouro or ''} {p.numero or ''}, {p.cidade or ''}/{p.uf}"[:255]))
    r.estado = "RASCUNHO"
    db.flush()


def otimizar(db: Session, r: Roteiro) -> Roteiro:
    """Vizinho mais próximo com janelas: a cada passo escolhe, entre as paradas atendíveis dentro da janela,
    a de início de atendimento mais cedo (desempate pela distância); sem nenhuma viável, a mais próxima, que fica
    marcada fora da janela. Capacidade de peso e volume conferida antes."""
    if r.estado not in ("RASCUNHO", "SUGERIDO"):
        raise RegraNegocio(f"Roteiro {r.estado.lower()} não é reotimizado")
    if not r.paradas:
        raise RegraNegocio("Roteiro sem paradas")
    peso = sum((p.peso for p in r.paradas), ZERO)
    if peso > r.capacidade_kg:
        raise RegraNegocio(f"Carga de {q(peso)} kg excede a capacidade do veículo ({q(r.capacidade_kg)} kg)")
    vol = sum((p.volume_m3 for p in r.paradas), ZERO)
    if r.capacidade_m3 and vol > r.capacidade_m3:
        raise RegraNegocio(f"Volume de {q(vol)} m³ excede a capacidade do veículo ({q(r.capacidade_m3)} m³)")
    vel = float(r.velocidade_media_kmh or 40)
    pos, relogio = (r.cd_latitude, r.cd_longitude), minutos(r.hora_saida)
    restantes, seq, total_km = list(r.paradas), 1, ZERO
    while restantes:
        opcoes = []
        for p in restantes:
            d = distancia_km(pos[0], pos[1], p.latitude, p.longitude)
            chegada = relogio + round(float(d) / vel * 60)
            ini, fim = minutos(p.janela_inicio), minutos(p.janela_fim)
            inicio = max(chegada, ini) if ini is not None else chegada
            viavel = fim is None or inicio <= fim
            opcoes.append((not viavel, inicio if viavel else 0, d, p, inicio))
        _, _, d, p, inicio = min(opcoes, key=lambda x: (x[0], x[1], x[2]))
        fim = minutos(p.janela_fim)
        p.sequencia, p.distancia_anterior_km, p.chegada_prevista = seq, d, hhmm(inicio)
        p.dentro_janela = fim is None or inicio <= fim
        total_km += d
        relogio = inicio + r.tempo_parada_min
        pos, seq = (p.latitude, p.longitude), seq + 1
        restantes.remove(p)
    if r.retorna_cd:
        volta = distancia_km(pos[0], pos[1], r.cd_latitude, r.cd_longitude)
        total_km += volta
        relogio += round(float(volta) / vel * 60)
    r.distancia_prevista_km, r.duracao_prevista_min = q(total_km), relogio - minutos(r.hora_saida)
    r.estado = "SUGERIDO"
    db.flush()
    return r


def aprovar_roteiro(db: Session, r: Roteiro, justificativa: str | None) -> Roteiro:
    if r.estado != "SUGERIDO":
        raise RegraNegocio("Otimize o roteiro antes de aprovar")
    fora = [p for p in r.paradas if p.dentro_janela is False]
    if fora and not (justificativa or "").strip():
        raise RegraNegocio(f"{len(fora)} parada(s) fora da janela de entrega; justifique para aprovar")
    r.justificativa_fora_janela = justificativa
    r.estado, r.aprovado_por, r.aprovado_em = "APROVADO", _usuario(db), datetime.now()
    return r


def gerar_ordem_do_roteiro(db: Session, r: Roteiro, filial: Filial, dados: dict) -> OrdemTransporte:
    if r.estado != "APROVADO":
        raise RegraNegocio("Só roteiro aprovado vira ordem de transporte")
    o = criar_ordem(db, filial, {**dados, "roteiro_id": r.id, "capacidade_kg": r.capacidade_kg,
                                 "origem": r.centro_distribuicao, "entrega_prevista": r.data,
                                 "rota_prevista": " → ".join([r.centro_distribuicao] + [
                                     p.endereco or f"parada {p.sequencia}" for p in sorted(r.paradas, key=lambda x: x.sequencia)])})
    for p in sorted(r.paradas, key=lambda x: x.sequencia):
        if p.movimento_id:
            incluir_documento(db, o, p.movimento_id, [filial.id], janela_inicio=p.janela_inicio, janela_fim=p.janela_fim,
                              latitude=p.latitude, longitude=p.longitude)
    if not o.paradas:
        raise RegraNegocio("Roteiro sem documentos com saldo a entregar")
    r.estado, r.ordem_id = "PROGRAMADO", o.id
    db.flush()
    return o


# ---- romaneio (ERP-0084) -------------------------------------------------------------------------------

def gerar_romaneio(db: Session, o: OrdemTransporte) -> Romaneio:
    if o.estado != "ABERTA" or not o.paradas:
        raise RegraNegocio("Romaneio é gerado de ordem aberta com entregas")
    if db.scalar(select(Romaneio).where(Romaneio.ordem_id == o.id, Romaneio.estado != "CANCELADO")):
        raise RegraNegocio("A ordem já tem romaneio ativo")
    numero = proximo_numero(db, o.filial_id, "LOG-ROM")
    r = Romaneio(filial_id=o.filial_id, numero=numero, ordem_id=o.id, veiculo_placa=o.veiculo_placa,
                 motorista_nome=o.motorista_nome, transportadora_id=o.transportadora_id)
    seq = 0
    for p in o.paradas:
        for i in range(p.volumes):
            seq += 1
            r.volumes.append(VolumeCarga(parada_id=p.id, movimento_id=p.movimento_id, etiqueta=f"R{numero}-{seq:03d}",
                                         peso=q(p.peso / p.volumes, 4)))
    r.total_volumes = seq
    r.peso_bruto = q(sum((p.peso for p in o.paradas), ZERO), 4)
    db.add(r)
    db.flush()
    return r


def conferir_volume(db: Session, r: Romaneio, etiqueta: str) -> VolumeCarga:
    if r.estado != "ABERTO":
        raise RegraNegocio(f"Romaneio {r.estado.lower()}")
    v = next((x for x in r.volumes if x.etiqueta == etiqueta.strip().upper()), None)
    if v is None:
        raise RegraNegocio(f"Volume {etiqueta} não pertence a este romaneio")
    if v.conferido:
        raise RegraNegocio(f"Volume {etiqueta} já conferido")
    v.conferido, v.conferido_em = True, datetime.now()
    db.flush()
    return v


def fechar_conferencia(db: Session, r: Romaneio, *, conferente: str, assinatura: str, lacre: str) -> Romaneio:
    if r.estado != "ABERTO":
        raise RegraNegocio(f"Romaneio {r.estado.lower()}")
    faltam = [v.etiqueta for v in r.volumes if not v.conferido]
    if faltam:
        raise RegraNegocio(f"{len(faltam)} volume(s) sem conferência: {', '.join(faltam[:5])}")
    if not (conferente.strip() and assinatura.strip() and lacre.strip()):
        raise RegraNegocio("Conferência exige conferente, assinatura e lacre")
    r.conferente_nome, r.assinatura_conferente, r.lacre = conferente, assinatura, lacre.upper()
    r.estado, r.conferido_em = "CONFERIDO", datetime.now()
    return r


def expedir(db: Session, r: Romaneio) -> Romaneio:
    if r.estado != "CONFERIDO":
        raise RegraNegocio("Só romaneio conferido é expedido")
    despachar(db, db.get(OrdemTransporte, r.ordem_id))
    r.estado, r.expedido_em = "EXPEDIDO", datetime.now()
    return r


# ---- containers (ERP-0086) -----------------------------------------------------------------------------

def validar_container(c: Container) -> None:
    c.codigo = (c.codigo or "").upper()
    if not iso6346_valido(c.codigo):
        raise RegraNegocio("Código de container inválido (ISO 6346: AAAU1234567 com dígito verificador)")
    if c.tipo not in TIPOS_CONTAINER:
        raise RegraNegocio("Tipo de container inválido")
    if c.eta < c.etd:
        raise RegraNegocio("ETA anterior ao ETD")
    if not c.capacidade_kg or not c.capacidade_m3:
        c.capacidade_kg, c.capacidade_m3 = c.capacidade_kg or TIPOS_CONTAINER[c.tipo][0], \
            c.capacidade_m3 or TIPOS_CONTAINER[c.tipo][1]


def ocupacao(c: Container) -> dict:
    peso = sum((x.peso for x in c.cargas), ZERO)
    vol = sum((x.volume_m3 for x in c.cargas), ZERO)
    return {"peso_carregado": q(peso, 4), "volume_carregado": q(vol, 4),
            "ocupacao_peso": float(q(peso * 100 / c.capacidade_kg)) if c.capacidade_kg else 0,
            "ocupacao_volume": float(q(vol * 100 / c.capacidade_m3)) if c.capacidade_m3 else 0}


def adicionar_carga(db: Session, c: Container, dados: dict, filial_ids: list[int]) -> CargaContainer:
    if c.status != "PLANEJADO":
        raise RegraNegocio("Carga só entra em container planejado (antes do embarque)")
    if dados.get("movimento_id"):
        m = _movimento(db, dados["movimento_id"], filial_ids, classe="COMPRA")
        if m.parceiro_id != c.fornecedor_id:
            raise RegraNegocio("A ordem de compra é de outro fornecedor")
        dados.setdefault("referencia_oc", _documento(m))
    produto = db.get(Produto, dados["produto_id"])
    if produto is None:
        raise RegraNegocio("Produto não encontrado")
    if not dados.get("peso"):
        dados["peso"] = q(Decimal(dados["quantidade"]) * (produto.peso_bruto or ZERO), 4)
    carga = CargaContainer(**dados)
    oc = ocupacao(c)
    if oc["peso_carregado"] + Decimal(carga.peso) > c.capacidade_kg:
        raise RegraNegocio(f"Peso excede a capacidade do container ({q(c.capacidade_kg)} kg)")
    if oc["volume_carregado"] + Decimal(carga.volume_m3 or 0) > c.capacidade_m3:
        raise RegraNegocio(f"Volume excede a capacidade do container ({q(c.capacidade_m3)} m³)")
    c.cargas.append(carga)
    db.flush()
    return carga


def avancar_container(db: Session, c: Container, novo: str, *, numero_di: str | None = None, local: str | None = None,
                      quando: datetime | None = None) -> Container:
    if novo == "CANCELADO":
        if c.status not in ("PLANEJADO",):
            raise RegraNegocio("Só container planejado é cancelado")
        c.status = "CANCELADO"
        return c
    if c.status not in FLUXO_CONTAINER or novo not in FLUXO_CONTAINER or \
            FLUXO_CONTAINER.index(novo) != FLUXO_CONTAINER.index(c.status) + 1:
        raise RegraNegocio(f"Transição inválida: {c.status} → {novo}")
    if novo == "EMBARCADO" and not c.cargas:
        raise RegraNegocio("Container sem carga não embarca")
    if novo == "LIBERADO":
        if not (numero_di or c.numero_di):
            raise RegraNegocio("Liberação aduaneira exige o número da DI/DUIMP")
        c.numero_di, c.liberado_em = numero_di or c.numero_di, datetime.now()
    if novo == "RECEBIDO":
        c.recebido_em = datetime.now()
    c.status = novo
    db.flush()
    _evento(db, container=c, status=novo if novo in STATUS_RASTREIO else "EM_TRANSITO",
            local=local or (c.porto_embarque if novo == "EMBARCADO" else c.porto_destino),
            descricao=f"Status {novo}", quando=quando)
    return c


# ---- V10-LOG-01: aviso de embarque do fornecedor -> carga do container + ETA com fonte --------------------

# fonte da ETA -> confiança. Sem fonte (ou ESTIMADA) a ETA é tratada como estimativa na tela e nos avisos.
CONFIANCA_ETA = {"ARMADOR": "ALTA", "TRANSPORTADORA": "ALTA", "GPS": "ALTA", "AVISO_FORNECEDOR": "MEDIA",
                 "MANUAL": "MEDIA", "ESTIMADA": "BAIXA"}


def eta_info(fonte: str | None) -> dict:
    conf = CONFIANCA_ETA.get(fonte or "", "BAIXA")
    return {"eta_fonte": fonte, "eta_confianca": conf, "eta_estimada": fonte in (None, "ESTIMADA")}


def atualizar_eta_container(db: Session, c: Container, nova: date, fonte: str) -> bool:
    """Grava a ETA com fonte/data; se a data mudou, publica `container_eta_changed` (Compras e Comercial reagem)."""
    anterior = c.eta
    if nova == anterior and fonte == c.eta_fonte:
        return False
    if nova < c.etd:
        raise RegraNegocio("ETA anterior ao ETD")
    c.eta, c.eta_fonte, c.eta_atualizada_em = nova, fonte, datetime.now()
    db.flush()
    if nova != anterior:
        from app.modules.integracoes.dominio import publicar_evento
        from app.modules.integracoes.models import EventoSaida
        n = db.scalar(select(func.count()).select_from(EventoSaida).where(
            EventoSaida.chave_agregado.like(f"logistics_container:{c.id}:v%"))) or 0
        ordens = sorted({x.ordem_compra_id for x in c.cargas if x.ordem_compra_id})
        publicar_evento(db, "container_eta_changed", "logistics_container", c.id, n + 1, coligada_id=c.coligada_id,
                        dados={"container": c.codigo, "anterior": str(anterior), "nova": str(nova), "fonte": fonte,
                               "estimada": fonte in (None, "ESTIMADA"), "ordens_compra": ordens})
    return True


def associar_aviso_container(db: Session, aviso, oc, *, tipo: str | None = None) -> Container | None:
    """Aviso de embarque com container/booking: cria/associa o container e lança a carga (uma vez por aviso)."""
    codigo = (aviso.container_codigo or "").upper() or None
    if not codigo and not aviso.booking:
        return None
    filial = db.get(Filial, oc.filial_id)
    col = filial.coligada_id
    if codigo and not iso6346_valido(codigo):
        raise RegraNegocio("Código de container inválido (ISO 6346: AAAU1234567 com dígito verificador)")
    st = select(Container).where(Container.coligada_id == col, Container.status.notin_(("RECEBIDO", "CANCELADO")))
    st = st.where(Container.codigo == codigo) if codigo else st.where(Container.booking == aviso.booking,
                                                                      Container.fornecedor_id == oc.fornecedor_id)
    c = db.scalars(st.order_by(Container.etd.desc())).first()
    if c is None:
        if not codigo:
            raise RegraNegocio("Booking não localizado: informe também o código do container")
        tipo = tipo if tipo in TIPOS_CONTAINER else "40HC"
        c = Container(coligada_id=col, codigo=codigo, tipo=tipo, fornecedor_id=oc.fornecedor_id, booking=aviso.booking,
                      porto_embarque="A confirmar", porto_destino="A confirmar", etd=aviso.data_expedicao,
                      eta=aviso.previsao_chegada, status="EMBARCADO",
                      capacidade_kg=TIPOS_CONTAINER[tipo][0], capacidade_m3=TIPOS_CONTAINER[tipo][1],
                      eta_fonte="ESTIMADA" if aviso.previsao_estimada else "AVISO_FORNECEDOR",
                      eta_atualizada_em=datetime.now())
        db.add(c)
        db.flush()
    elif c.fornecedor_id != oc.fornecedor_id:
        raise RegraNegocio("O container pertence a outro fornecedor")
    elif c.booking is None and aviso.booking:
        c.booking = aviso.booking
    if not any(x.aviso_id == aviso.id for x in c.cargas):
        itens = [i for i in oc.itens if i.produto_id and i.saldo_pendente > 0]
        if not itens:
            raise RegraNegocio("O pedido não tem item com saldo e produto cadastrado para lançar no container")
        total = sum((i.saldo_pendente for i in itens), ZERO)
        pesos = ratear(aviso.peso_bruto, [i.saldo_pendente for i in itens]) if total else [ZERO] * len(itens)
        novas = [CargaContainer(aviso_id=aviso.id, ordem_compra_id=oc.id, referencia_oc=f"OC-{oc.numero}",
                                produto_id=i.produto_id, quantidade=i.saldo_pendente, peso=p, volume_m3=ZERO)
                 for i, p in zip(itens, pesos)]
        oc_ocup = ocupacao(c)
        if oc_ocup["peso_carregado"] + sum((n.peso for n in novas), ZERO) > c.capacidade_kg:
            raise RegraNegocio(f"Peso excede a capacidade do container ({q(c.capacidade_kg)} kg)")
        c.cargas.extend(novas)
        db.flush()
    atualizar_eta_container(db, c, aviso.previsao_chegada,
                            "ESTIMADA" if aviso.previsao_estimada else "AVISO_FORNECEDOR")
    return c


# ---- consolidação de cargas (ERP-0087) ---------------------------------------------------------------

def adicionar_pedido_consolidacao(db: Session, c: Consolidacao, movimento_id: int, filial_ids: list[int],
                                  volumes_m3: dict[int, Decimal] | None = None) -> list[ItemConsolidado]:
    if c.estado != "ABERTA":
        raise RegraNegocio(f"Consolidação {c.estado.lower()}")
    m = _movimento(db, movimento_id, filial_ids)
    if m.parceiro is None or m.parceiro.uf != c.destino_uf or \
            (c.destino_cidade and (m.parceiro.cidade or "").upper() != c.destino_cidade.upper()):
        raise RegraNegocio(f"{_documento(m)} tem destino diferente da consolidação ({c.destino_cidade or ''}/{c.destino_uf})")
    if any(i.movimento_id == m.id for i in c.itens):
        raise RegraNegocio("Pedido já está nesta consolidação")
    novos, seq = [], len({i.movimento_id for i in c.itens}) + 1
    for mi in m.itens:
        saldo = saldo_item(db, mi)
        if saldo <= 0:
            continue
        produto = db.get(Produto, mi.produto_id)
        novos.append(ItemConsolidado(movimento_id=m.id, movimento_item_id=mi.id, produto_id=mi.produto_id,
                                     quantidade=saldo, peso=q(saldo * (produto.peso_bruto or ZERO), 4),
                                     volume_m3=Decimal((volumes_m3 or {}).get(mi.id, 0)),
                                     valor=q(mi.valor_bruto * saldo / mi.quantidade), sequencia=seq))
    if not novos:
        raise RegraNegocio(f"{_documento(m)} não tem saldo a entregar")
    peso = sum((i.peso for i in c.itens + novos), ZERO)
    if peso > c.capacidade_kg:
        raise RegraNegocio(f"Peso consolidado ({q(peso)} kg) passa da capacidade disponível ({q(c.capacidade_kg)} kg)")
    vol = sum((i.volume_m3 for i in c.itens + novos), ZERO)
    if c.capacidade_m3 and vol > c.capacidade_m3:
        raise RegraNegocio(f"Volume consolidado ({q(vol)} m³) passa da capacidade ({q(c.capacidade_m3)} m³)")
    c.itens.extend(novos)
    db.flush()
    return novos


def ratear_consolidacao(c: Consolidacao) -> None:
    campo = {"PESO": "peso", "VALOR": "valor", "VOLUME": "volume_m3"}[c.criterio_rateio]
    pesos = [Decimal(getattr(i, campo)) for i in c.itens]
    if c.criterio_rateio == "VOLUME" and not sum(pesos, ZERO):
        raise RegraNegocio("Rateio por volume exige o volume dos itens")
    for i, v in zip(c.itens, ratear(c.custo_total, pesos)):
        i.custo_rateado = v


def fechar_consolidacao(db: Session, c: Consolidacao, custo_total: Decimal | None) -> Consolidacao:
    if c.estado != "ABERTA":
        raise RegraNegocio(f"Consolidação {c.estado.lower()}")
    if len({i.movimento_id for i in c.itens}) < 2:
        raise RegraNegocio("Consolidação exige ao menos dois pedidos")
    if custo_total is not None:
        c.custo_total = q(custo_total)
    ratear_consolidacao(c)
    c.estado = "FECHADA"
    db.flush()
    return c


def programar_consolidacao(db: Session, c: Consolidacao, filial: Filial, dados: dict) -> OrdemTransporte:
    if c.estado != "FECHADA":
        raise RegraNegocio("Feche a consolidação antes de programar o transporte")
    o = criar_ordem(db, filial, {**dados, "consolidacao_id": c.id, "origem": c.origem,
                                 "valor_frete_previsto": c.custo_total})
    for mov_id in sorted({i.movimento_id for i in c.itens}, key=lambda x: next(i.sequencia for i in c.itens if i.movimento_id == x)):
        qtds = {i.movimento_item_id: i.quantidade for i in c.itens if i.movimento_id == mov_id}
        incluir_documento(db, o, mov_id, [filial.id], itens=qtds)
    c.estado, c.ordem_id = "PROGRAMADA", o.id
    db.flush()
    return o


# ---- ocorrências (ERP-0088) ----------------------------------------------------------------------------

TIPOS_OCORRENCIA = ("ATRASO", "AVARIA", "EXTRAVIO", "RECUSA", "CLIENTE_AUSENTE", "ENDERECO_NAO_LOCALIZADO", "ROUBO",
                    "OUTRA")


def registrar_ocorrencia(db: Session, o: OrdemTransporte, dados: dict) -> OcorrenciaTransporte:
    if o.estado not in ("EM_TRANSITO", "ENTREGUE", "ENTREGUE_PARCIAL"):
        raise RegraNegocio("Ocorrência só para ordem despachada")
    if dados["tipo"] not in TIPOS_OCORRENCIA:
        raise RegraNegocio("Tipo de ocorrência inválido")
    if dados.get("parada_id") and not any(p.id == dados["parada_id"] for p in o.paradas):
        raise RegraNegocio("Parada não pertence à ordem")
    if dados["tipo"] == "AVARIA" and not dados.get("foto"):
        raise RegraNegocio("Avaria exige foto como evidência")
    if dados.get("cobrar_transportadora") and not o.transportadora_id:
        raise RegraNegocio("Frota própria: não há transportadora a cobrar")
    # claude-2 — o ressarcimento vira título a receber, que exige parceiro cliente: avisa já no registro, e não só
    # ao resolver a ocorrência
    if dados.get("cobrar_transportadora"):
        transportadora = db.get(Parceiro, o.transportadora_id)
        if transportadora is not None and not transportadora.eh_cliente:
            raise RegraNegocio(f"Para cobrar a transportadora, marque {transportadora.nome} também como cliente no "
                               "cadastro de parceiros (o ressarcimento vira um título a receber)")
    oc = OcorrenciaTransporte(filial_id=o.filial_id, numero=proximo_numero(db, o.filial_id, "LOG-OCO"), ordem_id=o.id,
                              transportadora_id=o.transportadora_id, data=dados.pop("data", None) or datetime.now(), **dados)
    db.add(oc)
    if oc.impacto_prazo_horas:
        dias = math.ceil(oc.impacto_prazo_horas / 24)
        if o.previsao_chegada:
            o.previsao_chegada += timedelta(hours=oc.impacto_prazo_horas)
        for p in o.paradas:
            if p.status == "PENDENTE" and p.previsao and (oc.parada_id is None or p.id == oc.parada_id):
                p.previsao += timedelta(days=dias)
    if o.estado == "EM_TRANSITO":
        _evento(db, ordem=o, status="OCORRENCIA", local=oc.local, descricao=f"{oc.tipo}: {oc.descricao}",
                parada_id=oc.parada_id)
    db.flush()
    return oc


def adicionar_acao(db: Session, oc: OcorrenciaTransporte, dados: dict) -> AcaoOcorrencia:
    if oc.estado in ("RESOLVIDA", "CANCELADA"):
        raise RegraNegocio(f"Ocorrência {oc.estado.lower()}")
    a = AcaoOcorrencia(**dados)
    oc.acoes.append(a)
    oc.estado = "EM_TRATATIVA"
    db.flush()
    return a


def concluir_acao(db: Session, oc: OcorrenciaTransporte, acao_id: int) -> AcaoOcorrencia:
    a = next((x for x in oc.acoes if x.id == acao_id), None)
    if a is None:
        raise RegraNegocio("Ação não pertence à ocorrência")
    if a.status == "CONCLUIDA":
        raise RegraNegocio("Ação já concluída")
    a.status, a.concluida_em = "CONCLUIDA", datetime.now()
    return a


def resolver_ocorrencia(db: Session, oc: OcorrenciaTransporte, solucao: str) -> OcorrenciaTransporte:
    if oc.estado in ("RESOLVIDA", "CANCELADA"):
        raise RegraNegocio(f"Ocorrência {oc.estado.lower()}")
    if not solucao.strip():
        raise RegraNegocio("Informe a solução")
    pendentes = [a for a in oc.acoes if a.status != "CONCLUIDA"]
    if pendentes:
        raise RegraNegocio(f"{len(pendentes)} ação(ões) de tratativa pendente(s)")
    from app.modules.modulos_empresa import service as modulos  # claude-2 — financeiro desligado: sem título
    if (oc.cobrar_transportadora and oc.valor_prejuizo > 0 and oc.titulo_id is None
            and modulos.ativo(db, oc.filial_id, "FINANCEIRO")):  # claude-2
        from app.modules.financeiro import service as financeiro
        from app.modules.financeiro.schemas import TituloIn
        t = financeiro.criar_titulo(db, oc.filial_id, TituloIn(
            tipo="RECEBER", prefixo="OCO", numero=str(oc.numero), parceiro_id=oc.transportadora_id,
            emissao=date.today(), vencimento=date.today() + timedelta(days=30), valor=oc.valor_prejuizo,
            historico=f"Ressarcimento de {oc.tipo.lower()} — ocorrência {oc.numero}"), origem="LOGISTICA")
        t.origem_id = oc.id
        oc.titulo_id = t.id
    oc.solucao, oc.estado, oc.resolvida_em = solucao[:500], "RESOLVIDA", datetime.now()
    db.flush()
    return oc


# ---- comprovante de entrega (ERP-0089) ---------------------------------------------------------------

def _sha(texto: str | None) -> str:
    return hashlib.sha256((texto or "").encode()).hexdigest()


def _conteudo_pod(pod: ComprovanteEntrega, parada: ParadaEntrega) -> str:
    return json.dumps({
        "parada": parada.id, "ordem": parada.ordem_id, "documento": parada.documento,
        "data_efetiva": pod.data_efetiva.isoformat(timespec="seconds"), "recebedor": pod.recebedor_nome,
        "documento_recebedor": pod.recebedor_documento, "ressalvas": pod.ressalvas or "",
        "geo": [str(pod.latitude), str(pod.longitude)] if pod.geolocalizacao_consentida else None,
        "assinatura": _sha(pod.assinatura), "imagem": _sha(pod.imagem_comprovante), "doc_img": _sha(pod.documento_recebedor),
        "itens": [[i.id, str(q(i.quantidade_entregue, 4)), str(q(i.quantidade_aceita, 4)), i.ocorrencia or ""]
                  for i in parada.itens]}, sort_keys=True, ensure_ascii=False)


def _selar(conteudo: str) -> tuple[str, str]:
    h = hashlib.sha256(conteudo.encode()).hexdigest()
    return h, hmac.new(settings.secret_key.encode(), h.encode(), hashlib.sha256).hexdigest()


def registrar_pod(db: Session, parada: ParadaEntrega, dados: dict) -> ComprovanteEntrega:
    o = db.get(OrdemTransporte, parada.ordem_id)
    if o.estado != "EM_TRANSITO":
        raise RegraNegocio("Comprovante só para ordem em trânsito")
    if parada.status != "PENDENTE":
        raise RegraNegocio(f"Entrega já {parada.status.lower()}")
    data = dados.get("data_efetiva") or datetime.now()
    if data > datetime.now() + timedelta(minutes=5) or (o.data_saida and data < o.data_saida):
        raise RegraNegocio("Data da entrega fora do período do transporte")
    doc = so_digitos(dados["recebedor_documento"])
    if not (cpf_valido(doc) if len(doc) == 11 else cnpj_valido(doc) if len(doc) == 14 else False):
        raise RegraNegocio("Documento do recebedor inválido (CPF ou CNPJ)")
    if not (dados.get("assinatura") or dados.get("imagem_comprovante")):
        raise RegraNegocio("Comprovante exige a assinatura do recebedor ou a imagem do canhoto")
    if dados.get("latitude") is not None and not dados.get("geolocalizacao_consentida"):
        raise RegraNegocio("Geolocalização só é gravada com o consentimento do recebedor (LGPD)")
    conferencia = {c["item_id"]: c for c in dados.get("itens") or []}
    if set(conferencia) - {i.id for i in parada.itens}:
        raise RegraNegocio("Item de conferência não pertence a esta entrega")
    for i in parada.itens:
        c = conferencia.get(i.id, {"quantidade_entregue": i.quantidade, "quantidade_aceita": i.quantidade})
        ent, ace = Decimal(c["quantidade_entregue"]), Decimal(c["quantidade_aceita"])
        if ent < 0 or ace < 0 or ent > i.quantidade:
            raise RegraNegocio(f"{i.descricao}: entregue deve estar entre 0 e {i.quantidade.normalize()}")
        if ace > ent:
            raise RegraNegocio(f"{i.descricao}: aceito maior que o entregue")
        if ace < i.quantidade and not (c.get("ocorrencia") or dados.get("ressalvas")):
            raise RegraNegocio(f"{i.descricao}: diferença entre programado e aceito exige ocorrência ou ressalva")
        i.quantidade_entregue, i.quantidade_aceita, i.ocorrencia = ent, ace, c.get("ocorrencia")
    aceito = sum((i.quantidade_aceita for i in parada.itens), ZERO)
    if aceito == 0:
        parada.status = "RECUSADA"
    elif all(i.quantidade_aceita == i.quantidade for i in parada.itens):
        parada.status = "ENTREGUE"
    else:
        parada.status = "ENTREGUE_PARCIAL"
    parada.entregue_em = data
    pod = ComprovanteEntrega(parada_id=parada.id, data_efetiva=data.replace(microsecond=0),
                             recebedor_nome=dados["recebedor_nome"], recebedor_documento=doc,
                             assinatura=dados.get("assinatura"), imagem_comprovante=dados.get("imagem_comprovante"),
                             documento_recebedor=dados.get("documento_recebedor"), ressalvas=dados.get("ressalvas"),
                             geolocalizacao_consentida=bool(dados.get("geolocalizacao_consentida")),
                             latitude=dados.get("latitude"), longitude=dados.get("longitude"),
                             hash_conteudo="", assinatura_digital="", registrado_por=_usuario(db),
                             registrado_em=datetime.now())
    db.add(pod)
    db.flush()
    pod.hash_conteudo, pod.assinatura_digital = _selar(_conteudo_pod(pod, parada))
    _evento(db, ordem=o, status="ENTREGUE" if parada.status == "ENTREGUE" else "OCORRENCIA",
            local=f"{parada.cidade or ''}/{parada.uf}", parada_id=parada.id,
            descricao=f"Entrega {parada.status.lower()} — {parada.documento} recebido por {pod.recebedor_nome}", quando=data)
    _concluir_se_tudo_entregue(db, o)
    db.flush()
    return pod


def verificar_pod(db: Session, pod: ComprovanteEntrega) -> dict:
    parada = db.get(ParadaEntrega, pod.parada_id)
    h, assinatura = _selar(_conteudo_pod(pod, parada))
    return {"integro": hmac.compare_digest(h, pod.hash_conteudo) and hmac.compare_digest(assinatura, pod.assinatura_digital),
            "hash_registrado": pod.hash_conteudo, "hash_atual": h}


# ---- custos de frete (ERP-0090) ------------------------------------------------------------------------

def _bases_rateio(db: Session, c: CustoFrete) -> list[tuple[int | None, str | None, Decimal]]:
    campo = "peso" if c.criterio_rateio == "PESO" else "valor"
    bases: dict[int | None, list] = {}
    if c.ordem_id:
        o = db.get(OrdemTransporte, c.ordem_id)
        for p in o.paradas:
            if p.status == "CANCELADA":
                continue
            b = bases.setdefault(p.movimento_id, [p.documento, ZERO])
            b[1] += getattr(p, campo)
    elif c.consolidacao_id:
        cons = db.get(Consolidacao, c.consolidacao_id)
        for i in cons.itens:
            b = bases.setdefault(i.movimento_id, [None, ZERO])
            b[1] += getattr(i, campo)
    return [(k, v[0], v[1]) for k, v in bases.items()]


def lancar_custo(db: Session, filial: Filial, dados: dict, filial_ids: list[int]) -> CustoFrete:
    if not (dados.get("ordem_id") or dados.get("consolidacao_id")):
        raise RegraNegocio("Informe a ordem de transporte ou a consolidação do frete")
    _parceiro(db, dados["transportadora_id"], filial.coligada_id)
    if not chave_documento_valida(dados["chave_cte"], "57"):
        raise RegraNegocio("Chave de CT-e inválida (44 dígitos, modelo 57, dígito verificador)")
    dados["chave_cte"] = so_digitos(dados["chave_cte"])
    if db.scalar(select(CustoFrete).where(CustoFrete.chave_cte == dados["chave_cte"], CustoFrete.estado != "CANCELADO")):
        raise RegraNegocio("CT-e já lançado em outro custo de frete")
    previsto = ZERO
    if dados.get("ordem_id"):
        o = db.get(OrdemTransporte, dados["ordem_id"])
        if o is None or o.filial_id not in filial_ids:
            raise RegraNegocio("Ordem de transporte não encontrada")
        if o.estado == "CANCELADA":
            raise RegraNegocio("Ordem cancelada não recebe custo")
        if o.transportadora_id != dados["transportadora_id"]:
            raise RegraNegocio("O CT-e é de transportadora diferente da ordem")
        previsto = o.valor_frete_previsto
    else:
        cons = db.get(Consolidacao, dados["consolidacao_id"])
        if cons is None or cons.filial_id not in filial_ids:
            raise RegraNegocio("Consolidação não encontrada")
        previsto = cons.custo_total
    if dados["vencimento"] < dados["emissao"]:
        raise RegraNegocio("Vencimento anterior à emissão do CT-e")
    c = CustoFrete(filial_id=filial.id, numero=proximo_numero(db, filial.id, "LOG-CUSTO"), lancado_por=_usuario(db),
                   valor_previsto=previsto, total=ZERO, **dados)
    calcular_custo(db, c)
    db.add(c)
    db.flush()
    return c


def calcular_custo(db: Session, c: CustoFrete) -> None:
    c.total = q(c.valor_frete + c.ad_valorem + c.pedagio + c.seguro + c.despesa_adicional)
    if c.total <= 0:
        raise RegraNegocio("Total do frete deve ser positivo")
    c.divergencia = q(c.total - c.valor_previsto) if c.valor_previsto else ZERO
    c.rateios.clear()
    bases = _bases_rateio(db, c)
    pesos = [b for _, _, b in bases]
    if not bases or not sum(pesos, ZERO):
        return
    soma = sum(pesos, ZERO)
    for (mov, doc, base), valor in zip(bases, ratear(c.total, pesos)):
        c.rateios.append(RateioCusto(movimento_id=mov, documento=doc, base=q(base, 4),
                                     percentual=q(base * 100 / soma, 4), valor=valor))


def aprovar_custo(db: Session, c: CustoFrete, usuario_id: int) -> CustoFrete:
    if c.estado != "LANCADO":
        raise RegraNegocio(f"Custo {c.estado.lower()}")
    if c.valor_previsto and abs(c.divergencia) > c.valor_previsto * c.tolerancia_percentual / 100:
        if not (c.justificativa_divergencia or "").strip():
            raise RegraNegocio(f"Divergência de {c.divergencia} acima da tolerância de {c.tolerancia_percentual}% "
                               f"sobre o previsto ({c.valor_previsto}); justifique")
        if c.lancado_por == usuario_id:
            raise RegraNegocio("Divergência acima da tolerância: quem lançou não aprova")
    from app.modules.financeiro import service as financeiro
    from app.modules.financeiro.schemas import TituloIn
    from app.modules.modulos_empresa import service as modulos  # claude-2 — financeiro desligado: aprova sem título
    t = None  # claude-2
    if modulos.ativo(db, c.filial_id, "FINANCEIRO"):  # claude-2
        t = financeiro.criar_titulo(db, c.filial_id, TituloIn(
            tipo="PAGAR", prefixo="CTE", numero=c.numero_cte[:20], parceiro_id=c.transportadora_id,
            natureza_id=c.natureza_id, centro_custo_id=c.centro_custo_id, emissao=c.emissao, vencimento=c.vencimento,
            valor=c.total, historico=f"Frete CT-e {c.numero_cte} — custo logístico {c.numero}"), origem="LOGISTICA")
        t.origem_id = c.id
    c.titulo_id, c.estado, c.aprovado_por, c.aprovado_em = (t.id if t else None), "APROVADO", usuario_id, datetime.now()  # claude-2
    db.flush()
    return c


def cancelar_custo(db: Session, c: CustoFrete, motivo: str) -> CustoFrete:
    if c.estado == "CANCELADO":
        raise RegraNegocio("Custo já cancelado")
    if c.titulo_id:
        from app.modules.contabil import service as contabil
        from app.modules.financeiro import service as financeiro
        from app.modules.financeiro.models import Titulo
        t = db.get(Titulo, c.titulo_id)
        if t is not None and t.valor_baixado > 0:
            raise RegraNegocio("O título do frete já tem pagamento: estorne a baixa antes")
        financeiro.cancelar_titulos_da_origem(db, "LOGISTICA", c.id)
        contabil.estornar_origem(db, "TITULO", c.titulo_id, date.today())
    c.estado, c.motivo_cancelamento = "CANCELADO", motivo[:255]
    db.flush()
    return c


# ---- painel e indicadores (ERP-0080, 0091) -------------------------------------------------------------

def _paradas_periodo(db: Session, filial_ids: list[int], inicio: date, fim: date, transportadora_id: int | None,
                     canal: str | None) -> list[tuple[ParadaEntrega, OrdemTransporte]]:
    st = (select(ParadaEntrega, OrdemTransporte).join(OrdemTransporte, OrdemTransporte.id == ParadaEntrega.ordem_id)
          .where(OrdemTransporte.filial_id.in_(filial_ids), OrdemTransporte.estado != "CANCELADA",
                 ParadaEntrega.status != "CANCELADA", ParadaEntrega.previsao.between(inicio, fim)))
    if transportadora_id:
        st = st.where(OrdemTransporte.transportadora_id == transportadora_id)
    if canal == "PROPRIA":
        st = st.where(OrdemTransporte.transportadora_id.is_(None))
    elif canal == "TERCEIROS":
        st = st.where(OrdemTransporte.transportadora_id.is_not(None))
    return list(db.execute(st).all())


def _metricas(db: Session, linhas, ordens_ids: set[int], filial_ids: list[int], inicio: date, fim: date,
              transportadora_id: int | None) -> dict:
    finais = [p for p, _ in linhas if p.status in FINAIS]
    no_prazo = [p for p in finais if p.status != "RECUSADA" and p.entregue_em and p.entregue_em.date() <= p.previsao]
    otif = [p for p in no_prazo if p.status == "ENTREGUE"]
    avarias = db.scalar(select(func.count()).select_from(OcorrenciaTransporte).where(
        OcorrenciaTransporte.ordem_id.in_(ordens_ids or {0}), OcorrenciaTransporte.tipo == "AVARIA",
        OcorrenciaTransporte.estado != "CANCELADA")) or 0
    devolucoes = sum(1 for p in finais if p.status in ("RECUSADA", "ENTREGUE_PARCIAL"))
    st = select(func.coalesce(func.sum(CustoFrete.total), 0)).where(
        CustoFrete.filial_id.in_(filial_ids), CustoFrete.estado != "CANCELADO", CustoFrete.emissao.between(inicio, fim))
    if transportadora_id:
        st = st.where(CustoFrete.transportadora_id == transportadora_id)
    custo = q(Decimal(db.scalar(st) or 0))
    peso = sum((p.peso for p in finais if p.status != "RECUSADA"), ZERO)
    pct = lambda n, d: float(q(Decimal(n) * 100 / d)) if d else None  # noqa: E731
    return {"entregas_totais": len(linhas), "finalizadas": len(finais), "no_prazo": len(no_prazo),
            "percentual_no_prazo": pct(len(no_prazo), len(finais)), "otif": pct(len(otif), len(finais)),
            "avarias": avarias, "devolucoes": devolucoes, "custo_frete": custo, "peso_entregue": q(peso, 4),
            "custo_por_kg": q(custo / peso, 4) if peso else None}


def indicadores(db: Session, filial_ids: list[int], inicio: date, fim: date, transportadora_id: int | None = None,
                canal: str | None = None) -> dict:
    if fim < inicio:
        raise RegraNegocio("Período inválido: fim antes do início")
    if (fim - inicio).days > 731:
        raise RegraNegocio("Período máximo de 24 meses")
    linhas = _paradas_periodo(db, filial_ids, inicio, fim, transportadora_id, canal)
    total = _metricas(db, linhas, {o.id for _, o in linhas}, filial_ids, inicio, fim, transportadora_id)
    series = []
    mes = date(inicio.year, inicio.month, 1)
    while mes <= fim:
        prox = date(mes.year + mes.month // 12, mes.month % 12 + 1, 1)
        ini_m, fim_m = max(mes, inicio), min(prox - timedelta(days=1), fim)
        doms = [(p, o) for p, o in linhas if ini_m <= p.previsao <= fim_m]
        m = _metricas(db, doms, {o.id for _, o in doms}, filial_ids, ini_m, fim_m, transportadora_id)
        for chave in ("entregas_totais", "otif", "percentual_no_prazo", "custo_por_kg"):
            series.append({"periodo": f"{mes:%Y-%m}", "metrica": chave, "valor": m[chave]})
        mes = prox
    por_transportadora = defaultdict(list)
    for p, o in linhas:
        por_transportadora[o.transportadora_id].append((p, o))
    ranking = []
    for tid, doms in por_transportadora.items():
        m = _metricas(db, doms, {o.id for _, o in doms}, filial_ids, inicio, fim, tid)
        nome = db.get(Parceiro, tid).nome if tid else "Frota própria"
        ranking.append({"transportadora_id": tid, "transportadora": nome, **m})
    return {"inicio": inicio, "fim": fim, **total, "series": series,
            "por_transportadora": sorted(ranking, key=lambda x: -(x["otif"] or 0))}


def painel(db: Session, filial_ids: list[int], coligada_id: int, modal: str | None = None,
           transportadora_id: int | None = None) -> dict:
    hoje = date.today()
    st = (select(ParadaEntrega).join(OrdemTransporte, OrdemTransporte.id == ParadaEntrega.ordem_id)
          .where(OrdemTransporte.filial_id.in_(filial_ids), OrdemTransporte.estado.in_(("ABERTA", "EM_TRANSITO")),
                 ParadaEntrega.status == "PENDENTE"))
    if modal:
        st = st.where(OrdemTransporte.modal == modal)
    if transportadora_id:
        st = st.where(OrdemTransporte.transportadora_id == transportadora_id)
    pendentes = list(db.scalars(st))
    atrasadas = [p for p in pendentes if p.previsao and p.previsao < hoje]
    containers = db.scalar(select(func.count()).select_from(Container).where(
        Container.coligada_id == coligada_id, Container.status.in_(("EMBARCADO", "EM_TRANSITO", "NO_PORTO")))) or 0
    ocorrencias = db.scalar(select(func.count()).select_from(OcorrenciaTransporte).where(
        OcorrenciaTransporte.filial_id.in_(filial_ids), OcorrenciaTransporte.estado.in_(("ABERTA", "EM_TRATATIVA")))) or 0
    inicio = date(hoje.year, hoje.month, 1)
    mes = indicadores(db, filial_ids, inicio, hoje, transportadora_id)
    periodo = f"{hoje:%Y-%m}"
    kpis = [{"metrica": "Entregas programadas", "periodo": "a partir de hoje", "resultado": len(pendentes) - len(atrasadas)},
            {"metrica": "Entregas atrasadas", "periodo": "hoje", "resultado": len(atrasadas)},
            {"metrica": "Containers em trânsito", "periodo": "hoje", "resultado": containers},
            {"metrica": "OTIF (%)", "periodo": periodo, "resultado": mes["otif"]},
            {"metrica": "Ocorrências abertas", "periodo": "hoje", "resultado": ocorrencias},
            {"metrica": "Custo de frete", "periodo": periodo, "resultado": float(mes["custo_frete"])}]
    return {"entregas_programadas": len(pendentes) - len(atrasadas), "entregas_atrasadas": len(atrasadas),
            "containers_em_transito": containers, "otif": mes["otif"], "ocorrencias_abertas": ocorrencias,
            "custo_frete_total": mes["custo_frete"], "kpis": kpis,
            "atrasadas": [{"parada_id": p.id, "ordem_id": p.ordem_id, "documento": p.documento, "cidade": p.cidade,
                           "uf": p.uf, "previsao": p.previsao, "dias_atraso": (hoje - p.previsao).days}
                          for p in sorted(atrasadas, key=lambda x: x.previsao)[:50]]}
