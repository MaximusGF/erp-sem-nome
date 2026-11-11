"""Conciliação lado a lado: extrato do banco (OFX) × movimentos do ERP.

O banco manda as transações; o ERP tem os movimentos (baixas, transferências, lançamentos). Cada linha do banco
casa com um ou vários movimentos de mesmo sentido cuja soma bate o valor. A sugestão procura valor igual e data
próxima, preferindo o mesmo documento. Desconciliar desfaz só o vínculo: os movimentos e as baixas continuam.
"""
import hashlib
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.bancario import ofx
from app.modules.bancario.models import L_CONCILIADA, L_IGNORADA, L_PENDENTE, ExtratoImportado, LinhaExtrato
from app.modules.financeiro import service as financeiro
from app.modules.financeiro.models import ContaBancaria, MovimentoBancario
from app.modules.financeiro.schemas import MovimentoIn

JANELA_DIAS = 3


def importar_ofx(db: Session, conta: ContaBancaria, nome_arquivo: str, conteudo: str,
                 usuario_id: int | None) -> ExtratoImportado:
    resumo = hashlib.sha256(conteudo.encode("utf-8")).hexdigest()
    if db.scalar(select(ExtratoImportado.id).where(ExtratoImportado.hash_arquivo == resumo)):
        raise RegraNegocio("Este extrato já foi importado")
    lido = ofx.ler(conteudo)
    if lido.conta and conta.conta:
        so_digitos = lambda s: "".join(c for c in s if c.isdigit()).lstrip("0")  # noqa: E731
        if so_digitos(lido.conta) and so_digitos(conta.conta) and \
                not so_digitos(lido.conta).startswith(so_digitos(conta.conta)[:5]):
            raise RegraNegocio(f"Extrato da conta {lido.conta} não corresponde à conta {conta.conta} do ERP")
    ext = ExtratoImportado(conta_bancaria_id=conta.id, nome_arquivo=nome_arquivo[:120], hash_arquivo=resumo,
                           inicio=lido.inicio, fim=lido.fim, saldo_banco=lido.saldo, data_saldo=lido.data_saldo,
                           usuario_id=usuario_id)
    db.add(ext)
    db.flush()
    existentes = set(db.scalars(select(LinhaExtrato.fitid).where(LinhaExtrato.conta_bancaria_id == conta.id)))
    for t in lido.transacoes:
        if t.fitid in existentes:
            ext.duplicadas += 1  # a mesma transação em outro arquivo (extratos sobrepostos)
            continue
        db.add(LinhaExtrato(extrato_id=ext.id, conta_bancaria_id=conta.id, fitid=t.fitid[:80], data=t.data,
                            valor=q(t.valor), tipo=t.tipo[:20], documento=(t.documento or None) and t.documento[:40],
                            descricao=t.descricao))
        existentes.add(t.fitid)
        ext.transacoes += 1
    db.flush()
    return ext


def _valor_assinado(m: MovimentoBancario) -> Decimal:
    return m.valor if m.tipo == "CREDITO" else -m.valor


def _ja_conciliados(db: Session, conta_id: int) -> set[int]:
    ids: set[int] = set()
    for texto in db.scalars(select(LinhaExtrato.movimentos).where(
            LinhaExtrato.conta_bancaria_id == conta_id, LinhaExtrato.estado == L_CONCILIADA)):
        ids.update(int(i) for i in (texto or "").split(",") if i)
    return ids


def painel(db: Session, conta: ContaBancaria, de: date, ate: date) -> dict:
    """As duas colunas: linhas do banco e movimentos do ERP no período, com a sugestão de par para cada linha."""
    linhas = db.scalars(select(LinhaExtrato).where(
        LinhaExtrato.conta_bancaria_id == conta.id, LinhaExtrato.data.between(de, ate))
        .order_by(LinhaExtrato.data, LinhaExtrato.id)).all()
    usados = _ja_conciliados(db, conta.id)
    movimentos = db.scalars(select(MovimentoBancario).where(
        MovimentoBancario.conta_bancaria_id == conta.id, MovimentoBancario.estornado.is_(False),
        MovimentoBancario.data.between(de - timedelta(days=JANELA_DIAS), ate + timedelta(days=JANELA_DIAS)))
        .order_by(MovimentoBancario.data, MovimentoBancario.id)).all()
    livres = [m for m in movimentos if m.id not in usados]
    reservados: set[int] = set()
    saida_linhas = []
    for linha in linhas:
        sugestao = None
        if linha.estado == L_PENDENTE:
            candidatos = [m for m in livres if m.id not in reservados and _valor_assinado(m) == linha.valor
                          and abs((m.data - linha.data).days) <= JANELA_DIAS]
            candidatos.sort(key=lambda m: (not (linha.documento and m.numero_documento == linha.documento),
                                           abs((m.data - linha.data).days), m.id))
            if candidatos:
                sugestao = candidatos[0].id
                reservados.add(sugestao)
        saida_linhas.append({"id": linha.id, "data": linha.data, "valor": linha.valor, "descricao": linha.descricao,
                             "documento": linha.documento, "estado": linha.estado, "movimentos": linha.movimentos,
                             "sugestao_movimento_id": sugestao, "observacao": linha.observacao})
    saldo_erp = financeiro.saldos_contas(db, ate).get(conta.id, {}).get("saldo", ZERO)
    ultimo = db.scalars(select(ExtratoImportado).where(ExtratoImportado.conta_bancaria_id == conta.id,
                                                       ExtratoImportado.data_saldo.is_not(None))
                        .order_by(ExtratoImportado.data_saldo.desc())).first()
    return {
        "conta_id": conta.id, "periodo": {"de": de, "ate": ate},
        "banco": saida_linhas,
        "erp": [{"id": m.id, "data": m.data, "valor": _valor_assinado(m), "historico": m.historico,
                 "documento": m.numero_documento, "origem": m.origem, "conciliado": m.id in usados}
                for m in movimentos if de <= m.data <= ate or m.id not in usados],
        "pendentes_banco": sum(1 for l in linhas if l.estado == L_PENDENTE),
        "pendentes_erp": sum(1 for m in livres if de <= m.data <= ate),
        "saldo_erp": saldo_erp,
        "saldo_banco": ultimo.saldo_banco if ultimo else None,
        "data_saldo_banco": ultimo.data_saldo if ultimo else None,
        "diferenca_saldo": q(ultimo.saldo_banco - financeiro.saldos_contas(db, ultimo.data_saldo)
                             .get(conta.id, {}).get("saldo", ZERO)) if ultimo and ultimo.saldo_banco is not None
        else None,
    }


def conciliar(db: Session, linha: LinhaExtrato, movimento_ids: list[int], usuario_id: int) -> LinhaExtrato:
    """Um-para-um ou um-para-muitos: a soma dos movimentos tem que bater o valor da linha do banco."""
    if linha.estado != L_PENDENTE:
        raise RegraNegocio(f"Linha do extrato {linha.estado.lower()}")
    if not movimento_ids or len(set(movimento_ids)) != len(movimento_ids):
        raise RegraNegocio("Informe os movimentos do ERP, sem repetir")
    usados = _ja_conciliados(db, linha.conta_bancaria_id)
    movs = []
    for mid in movimento_ids:
        m = db.get(MovimentoBancario, mid)
        if m is None or m.conta_bancaria_id != linha.conta_bancaria_id or m.estornado:
            raise RegraNegocio(f"Movimento {mid} não é desta conta ou está estornado")
        if mid in usados:
            raise RegraNegocio(f"Movimento {mid} já conciliado com outra linha do extrato")
        movs.append(m)
    total = q(sum((_valor_assinado(m) for m in movs), ZERO))
    if total != linha.valor:
        raise RegraNegocio(f"Soma dos movimentos ({total}) diferente do valor do banco ({linha.valor})")
    for m in movs:
        m.conciliado = True
        if not m.compensado:
            m.compensado, m.data_compensacao = True, linha.data
    linha.estado, linha.movimentos = L_CONCILIADA, ",".join(str(m.id) for m in movs)
    linha.conciliado_por, linha.conciliado_em = usuario_id, datetime.now()
    db.flush()
    return linha


def conciliar_sugeridos(db: Session, conta: ContaBancaria, de: date, ate: date, usuario_id: int) -> int:
    feitos = 0
    for item in painel(db, conta, de, ate)["banco"]:
        if item["sugestao_movimento_id"]:
            conciliar(db, db.get(LinhaExtrato, item["id"]), [item["sugestao_movimento_id"]], usuario_id)
            feitos += 1
    return feitos


def lancar_e_conciliar(db: Session, linha: LinhaExtrato, coligada_id: int, historico: str | None,
                       natureza_id: int | None, conta_contabil_id: int | None, usuario_id: int) -> LinhaExtrato:
    """Transação só do banco (tarifa, rendimento, IOF): lança no extrato do ERP e já concilia."""
    if linha.estado != L_PENDENTE:
        raise RegraNegocio(f"Linha do extrato {linha.estado.lower()}")
    conta = db.get(ContaBancaria, linha.conta_bancaria_id)
    mov = financeiro.lancar_movimento(db, MovimentoIn(
        conta_bancaria_id=conta.id, data=linha.data, tipo="CREDITO" if linha.valor > 0 else "DEBITO",
        valor=abs(linha.valor), historico=(historico or linha.descricao)[:200],
        numero_documento=(linha.documento or linha.fitid)[:30], natureza_id=natureza_id,
        conta_contabil_id=conta_contabil_id), coligada_id, conta.filial_id, usuario_id)
    return conciliar(db, linha, [mov.id], usuario_id)


def desconciliar(db: Session, linha: LinhaExtrato, motivo: str) -> LinhaExtrato:
    """Desfaz o vínculo; os movimentos, baixas e lançamentos originais ficam como estão."""
    if linha.estado != L_CONCILIADA:
        raise RegraNegocio("Linha não está conciliada")
    for mid in (linha.movimentos or "").split(","):
        if mid:
            m = db.get(MovimentoBancario, int(mid))
            if m:
                m.conciliado = False
    linha.estado, linha.movimentos = L_PENDENTE, None
    linha.conciliado_por = linha.conciliado_em = None
    linha.observacao = f"Desconciliada: {motivo}"[:255]
    db.flush()
    return linha


def ignorar(linha: LinhaExtrato, motivo: str) -> LinhaExtrato:
    if linha.estado != L_PENDENTE:
        raise RegraNegocio(f"Linha do extrato {linha.estado.lower()}")
    linha.estado, linha.observacao = L_IGNORADA, motivo[:255]
    return linha


def posicao_conciliada(db: Session, coligada_id: int, contas) -> list[dict]:
    """Último saldo informado pelo banco por conta (extrato importado) e se ainda há linhas pendentes de conciliação."""
    saida = []
    for conta_id in contas:
        ultimo = db.scalars(select(ExtratoImportado).where(ExtratoImportado.conta_bancaria_id == conta_id,
                                                           ExtratoImportado.data_saldo.is_not(None))
                            .order_by(ExtratoImportado.data_saldo.desc())).first()
        pendentes = db.scalar(select(func.count()).select_from(LinhaExtrato).where(LinhaExtrato.conta_bancaria_id == conta_id,
                                                                                 LinhaExtrato.estado == L_PENDENTE)) or 0
        saida.append({"conta_id": conta_id, "saldo_banco": ultimo.saldo_banco if ultimo else None,
                      "data_extrato": ultimo.data_saldo if ultimo else None, "linhas_pendentes": pendentes,
                      "conciliada": bool(ultimo) and pendentes == 0})
    return saida


# claude-2 — V10 pacote E (AUT-046): só candidato único de alta confiança concilia sozinho
def conciliar_automatico(db: Session, conta: ContaBancaria, de: date, ate: date) -> tuple[int, int]:
    """Concilia a linha cujo único candidato (mesmo valor, janela de dias) não serve a outra linha; com 2 ou mais
    candidatos, ou candidato disputado, a linha fica PENDENTE na fila. Devolve (conciliadas, ambíguas)."""
    linhas = list(db.scalars(select(LinhaExtrato).where(
        LinhaExtrato.conta_bancaria_id == conta.id, LinhaExtrato.estado == L_PENDENTE,
        LinhaExtrato.data.between(de, ate)).order_by(LinhaExtrato.data, LinhaExtrato.id)))
    usados = _ja_conciliados(db, conta.id)
    movimentos = [m for m in db.scalars(select(MovimentoBancario).where(
        MovimentoBancario.conta_bancaria_id == conta.id, MovimentoBancario.estornado.is_(False),
        MovimentoBancario.data.between(de - timedelta(days=JANELA_DIAS), ate + timedelta(days=JANELA_DIAS))))
        if m.id not in usados]
    cand = {ln.id: [m.id for m in movimentos if _valor_assinado(m) == ln.valor
                    and abs((m.data - ln.data).days) <= JANELA_DIAS] for ln in linhas}
    disputas: dict[int, int] = {}
    for ids in cand.values():
        for i in ids:
            disputas[i] = disputas.get(i, 0) + 1
    feitos = ambiguas = 0
    for ln in linhas:
        ids = cand[ln.id]
        if len(ids) == 1 and disputas[ids[0]] == 1:
            conciliar(db, ln, ids, None)
            feitos += 1
        elif ids:
            ambiguas += 1
    return feitos, ambiguas
