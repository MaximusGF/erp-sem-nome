"""V10 AUT-015 / F11 / F29 — reincidência de chamados abre investigação e reabre CAPA já eficaz.

Rotina diária (idempotente): agrupa os chamados do pós-venda por produto na janela (padrão 3 chamados em 30 dias).
  * Atingido o limite, abre **uma** NC de investigação (origem CLIENTE, `origem_tipo=REINCIDENCIA`, `origem_id=produto`)
    por janela; novas ocorrências entram na mesma NC (quantidade e evento), não geram outra.
  * Se o produto tem fornecedor cadastrado (`produtos_fornecedor`), abre também a NC de fornecimento (origem
    FORNECEDOR) — a quem cobrar o fornecedor.
  * Chamado do mesmo produto aberto **depois** da eficácia comprovada de uma CAPA (tratamento EFICAZ/ENCERRADA)
    reabre essa CAPA como recorrência (`tratamento.reabrir`), qualquer que seja a contagem da janela.
Só grava na Qualidade; lê os chamados do Serviços.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.cadastros.models import Produto, ProdutoFornecedor
from app.modules.core.models import Usuario
from app.modules.qualidade import service as svc
from app.modules.qualidade.models import NaoConformidade
from app.modules.qualidade.tratamento import TratamentoNC, reabrir
from app.modules.servicos.models import Chamado

LIMITE, JANELA_DIAS = 3, 30
ABERTAS = ("ABERTA", "EM_ANALISE", "EM_TRATAMENTO")


def _nc_da_janela(db: Session, tipo: str, produto_id: int, filial_id: int, desde: date) -> NaoConformidade | None:
    return db.scalar(select(NaoConformidade).where(
        NaoConformidade.origem_tipo == tipo, NaoConformidade.origem_id == produto_id,
        NaoConformidade.filial_id == filial_id, NaoConformidade.status.in_(ABERTAS), NaoConformidade.data >= desde
    ).order_by(NaoConformidade.id.desc()).limit(1))


def _responsavel(db: Session, chamados: list[Chamado]) -> int:
    for c in sorted(chamados, key=lambda x: x.id, reverse=True):
        if c.responsavel_id:
            return c.responsavel_id
    return db.scalar(select(Usuario.id).where(Usuario.ativo.is_(True)).order_by(Usuario.admin.desc(), Usuario.id).limit(1))


def detectar(db: Session, limite: int = LIMITE, janela_dias: int = JANELA_DIAS, hoje: date | None = None) -> dict:
    from app.modules.core.models import Filial
    hoje = hoje or date.today()
    desde = hoje - timedelta(days=janela_dias)
    inicio = datetime.combine(desde, datetime.min.time())
    ocorrencias = db.scalars(select(Chamado).where(
        Chamado.produto_id.is_not(None), Chamado.estado != "CANCELADO", Chamado.aberto_em >= inicio
    ).order_by(Chamado.aberto_em)).all()
    grupos: dict[tuple[int, int], list[Chamado]] = {}
    for c in ocorrencias:
        grupos.setdefault((c.filial_id, c.produto_id), []).append(c)
    res = {"ncs_abertas": 0, "ncs_atualizadas": 0, "ncs_fornecedor": 0, "capas_reabertas": 0}
    for (filial_id, produto_id), lista in grupos.items():
        if len(lista) < limite:
            continue
        filial = db.get(Filial, filial_id)
        produto = db.get(Produto, produto_id)
        numeros = ", ".join(str(c.numero) for c in lista)
        resp = _responsavel(db, lista)
        nc = _nc_da_janela(db, "REINCIDENCIA", produto_id, filial_id, desde)
        if nc is None:
            nc = svc.abrir_nao_conformidade(
                db, filial, origem="CLIENTE", severidade="MEDIA", responsavel_id=resp, usuario_id=resp,
                produto_id=produto_id, cliente_id=lista[-1].cliente_id, quantidade=len(lista),
                origem_tipo="REINCIDENCIA", origem_id=produto_id, servico_afetado="Pós-venda",
                descricao=f"Reincidência: {len(lista)} chamados do produto {produto.codigo} em {janela_dias} dias "
                          f"(chamados {numeros})"[:1000])
            res["ncs_abertas"] += 1
        elif nc.quantidade != len(lista):
            nc.quantidade = len(lista)
            svc.evento(db, "NC", nc.id, "Ocorrência agregada", f"{len(lista)} chamados na janela (chamados {numeros})", resp)
            res["ncs_atualizadas"] += 1
        forn = db.scalar(select(ProdutoFornecedor.parceiro_id).where(ProdutoFornecedor.produto_id == produto_id)
                         .order_by(ProdutoFornecedor.id).limit(1))
        if forn and _nc_da_janela(db, "REINCIDENCIA_FORN", produto_id, filial_id, desde) is None:
            svc.abrir_nao_conformidade(
                db, filial, origem="FORNECEDOR", severidade="MEDIA", responsavel_id=resp, usuario_id=resp,
                produto_id=produto_id, fornecedor_id=forn, quantidade=len(lista), origem_tipo="REINCIDENCIA_FORN",
                origem_id=produto_id, servico_afetado="Pós-venda",
                descricao=f"Fornecimento sob suspeita: {len(lista)} chamados do produto {produto.codigo} em "
                          f"{janela_dias} dias (NC {nc.numero})"[:1000])
            res["ncs_fornecedor"] += 1
    res["capas_reabertas"] = reabrir_capas_ineficazes(db, ocorrencias)
    db.flush()
    return res


def reabrir_capas_ineficazes(db: Session, ocorrencias: list[Chamado]) -> int:
    """F29: chamado do mesmo produto depois da eficácia comprovada reabre a CAPA (recorrência)."""
    n = 0
    for t in db.scalars(select(TratamentoNC).where(TratamentoNC.fase.in_(("EFICAZ", "ENCERRADA")),
                                                    TratamentoNC.eficacia_em.is_not(None))):
        nc = db.get(NaoConformidade, t.nao_conformidade_id)
        if nc is None or nc.produto_id is None or not t.capa_id:
            continue
        novos = [c for c in ocorrencias if c.produto_id == nc.produto_id and c.aberto_em > t.eficacia_em]
        if not novos:
            continue
        ctx = SimpleNamespace(usuario=SimpleNamespace(id=nc.responsavel_id))
        reabrir(db, ctx, nc, t, f"Recorrência no pós-venda após a eficácia: chamado {novos[0].numero} do mesmo produto",
                None)
        n += 1
    return n
