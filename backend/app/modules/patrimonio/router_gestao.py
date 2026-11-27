"""Rotas da gestão patrimonial (Atlas ERP-0220 a ERP-0231): painel, parâmetros, ficha do bem, aquisição e
incorporação (nota, avulsa, obra), plano de depreciação/amortização/exaustão, transferência com aceite,
inventário patrimonial, ajustes e reavaliações (benfeitorias), baixa e alienação, manutenção do bem, seguros,
relatórios e importação de bens."""
from app.download_seguro import linha_segura
import csv
import io
import json
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.cadastros.models import Parceiro
from app.modules.contabil.models import CentroCusto, PlanoConta
from app.modules.core.models import Filial, Usuario
from app.modules.patrimonio import gestao, importacao
from app.modules.patrimonio import service as dep
from app.modules.patrimonio.models import Bem, Depreciacao, GrupoPatrimonial
from app.modules.patrimonio.models_gestao import (
    AjustePatrimonial, ApontamentoUso, Aquisicao, BaixaPatrimonial, EventoPatrimonio, HistoricoValor,
    ImportacaoPatrimonio, InventarioPatrimonial, ManutencaoBem, PlanoDepreciacao, Seguro, TransferenciaBem,
    ItemTransferenciaBem,
)
from app.modules.patrimonio.schemas_gestao import (
    AjusteIn, ApontamentoIn, AquisicaoIn, BaixaIn, BemInfoIn, ColetasIn, ConcluirInventarioIn, ConcluirManutencaoIn,
    CustoIn, ExecucaoIn, ImportacaoIn, InventarioIn, ManutencaoIn, MotivoIn, ParametrosIn, PlanoIn, RenovarSeguroIn,
    SeguroIn, TransferenciaIn,
)
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/patrimonio", tags=["Patrimônio — gestão"])

(PAINEL, PARAM, BENS, AQU, PLA, TRF, INV, AJU, BXA, MAN, SEG, REL, IMP) = (
    "PAT_PAINEL", "PAT_PARAMETROS", "PAT_BENS", "PAT_AQUISICOES", "PAT_PLANOS", "PAT_TRANSFERENCIAS",
    "PAT_INVENTARIO", "PAT_AJUSTES", "PAT_BAIXAS", "PAT_MANUTENCAO", "PAT_SEGUROS", "PAT_RELATORIOS",
    "PAT_IMPORTACAO")


# ==== apoio ============================================================================

def _col(o, *rel: str, **extra) -> dict:
    d = {c.key: getattr(o, c.key) for c in o.__table__.columns}
    for r in rel:
        d[r] = [_col(x) for x in getattr(o, r)]
    d.update(extra)
    return d


class _Nomes:
    def __init__(self, db: Session):
        self.db, self.cache = db, {}

    def _get(self, modelo, id_, rotulo):
        if not id_:
            return None
        chave = (modelo.__name__, id_)
        if chave not in self.cache:
            o = self.db.get(modelo, id_)
            self.cache[chave] = rotulo(o) if o is not None else None
        return self.cache[chave]

    def bem(self, id_):
        return self._get(Bem, id_, lambda b: f"{b.plaqueta} - {b.descricao}")

    def parceiro(self, id_):
        return self._get(Parceiro, id_, lambda p: p.nome)

    def grupo(self, id_):
        return self._get(GrupoPatrimonial, id_, lambda g: f"{g.codigo} - {g.descricao}")

    def conta(self, id_):
        return self._get(PlanoConta, id_, lambda c: f"{c.codigo} - {c.descricao}")

    def cc(self, id_):
        return self._get(CentroCusto, id_, lambda c: f"{c.codigo} - {c.descricao}")

    def filial(self, id_):
        return self._get(Filial, id_, lambda f: f"{f.codigo} - {f.nome}" if hasattr(f, "nome") else f.codigo)

    def usuario(self, id_):
        return self._get(Usuario, id_, lambda u: u.nome)


def _da_filial(db: Session, modelo, id: int, ctx: Contexto, nome: str):
    o = db.get(modelo, id)
    if o is None or o.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, f"{nome} não encontrado(a)")
    return o


def _eventos(db: Session, tipo: str, id_: int) -> list[dict]:
    return [_col(e) for e in db.scalars(select(EventoPatrimonio).where(
        EventoPatrimonio.documento_tipo == tipo, EventoPatrimonio.documento_id == id_).order_by(EventoPatrimonio.id))]


def _uid(ctx: Contexto) -> int:
    return ctx.usuario.id


def _csv(nome: str, cabecalho: list[str], linhas: list[list]) -> StreamingResponse:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(cabecalho)
    w.writerows(linha_segura(l) for l in linhas)  # claude-2 — pentest PT17
    return StreamingResponse(iter(["﻿" + buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{nome}.csv"'})


# ==== painel (ERP-0220) e parâmetros ==================================================

@router.get("/painel")
def painel(ctx: Contexto = Depends(perm(PAINEL, "consultar")), db: Session = Depends(get_db)):
    r = gestao.painel(db, ctx.coligada.id, ctx.filiais_ids)
    db.commit()
    return r


@router.get("/parametros")
def obter_parametros(ctx: Contexto = Depends(perm(PARAM, "consultar")), db: Session = Depends(get_db)):
    p = gestao.parametros(db, ctx.coligada.id)
    db.commit()
    return _col(p)


@router.put("/parametros")
def salvar_parametros(dados: ParametrosIn, ctx: Contexto = Depends(perm(PARAM, "alterar")),
                      db: Session = Depends(get_db)):
    p = gestao.salvar_parametros(db, ctx.coligada.id, dados)
    db.commit()
    return _col(p)


# ==== ficha do bem ===================================================================

def _bem(db: Session, id: int, ctx: Contexto) -> Bem:
    return _da_filial(db, Bem, id, ctx, "Bem")


@router.get("/bens-resumo")
def bens_resumo(status: str | None = None, q: str | None = None, ctx: Contexto = Depends(perm(BENS, "consultar")),
                db: Session = Depends(get_db)):
    """Bens com valor bruto, depreciação, líquido, responsável e situação de uso (seleção nas telas)."""
    st = select(Bem).where(Bem.filial_id.in_(ctx.filiais_ids)).order_by(Bem.plaqueta)
    if status:
        st = st.where(Bem.status == status.upper())
    if q:
        st = st.where(Bem.plaqueta.ilike(f"%{q}%") | Bem.descricao.ilike(f"%{q}%"))
    n = _Nomes(db)
    return [{"id": b.id, "plaqueta": b.plaqueta, "descricao": b.descricao, "status": b.status, "filial_id": b.filial_id,
             "grupo": n.grupo(b.grupo_id), "localizacao": b.localizacao, "centro_custo_id": b.centro_custo_id,
             "centro_custo": n.cc(b.centro_custo_id), **gestao.resumo_bem(db, b)} for b in db.scalars(st.limit(1000))]


@router.get("/bens/{id}/ficha")
def ficha_bem(id: int, ctx: Contexto = Depends(perm(BENS, "consultar")), db: Session = Depends(get_db)):
    bem = _bem(db, id, ctx)
    n = _Nomes(db)
    plano = db.scalar(select(PlanoDepreciacao).where(PlanoDepreciacao.bem_id == bem.id))
    historico = [_col(h, conta=n.conta(h.conta_id)) for h in db.scalars(
        select(HistoricoValor).where(HistoricoValor.bem_id == bem.id).order_by(HistoricoValor.data, HistoricoValor.id))]
    transf = [{"numero": t.numero, "data_efetiva": t.data_efetiva, "status": t.status, "destino": gestao._descricao_destino(db, t)}
              for t in db.scalars(select(TransferenciaBem).join(ItemTransferenciaBem).where(ItemTransferenciaBem.bem_id == bem.id))]
    from app.modules.patrimonio.models_gestao import CoberturaSeguro
    seguros = [{"apolice": s.apolice, "seguradora": s.seguradora, "situacao": gestao.situacao_seguro(s),
                "fim_vigencia": s.fim_vigencia, "valor_segurado": c.valor_segurado, "risco": c.risco}
               for c, s in db.execute(select(CoberturaSeguro, Seguro).join(Seguro).where(CoberturaSeguro.bem_id == bem.id))]
    return {**_col(bem), "grupo": n.grupo(bem.grupo_id), "fornecedor": n.parceiro(bem.fornecedor_id),
            "centro_custo": n.cc(bem.centro_custo_id), **gestao.resumo_bem(db, bem),
            "info": _col(gestao.bem_info(db, bem)), "plano": _col(plano) if plano else None,
            "historico_valor": historico, "transferencias": transf, "seguros": seguros,
            "parcelas": dep.projetar(db, bem, 24), "manutencoes": gestao.manutencoes_do_bem(db, bem.id)}


@router.put("/bens/{id}/info")
def salvar_info(id: int, dados: BemInfoIn, ctx: Contexto = Depends(perm(BENS, "alterar")),
                db: Session = Depends(get_db)):
    info = gestao.salvar_info(db, _bem(db, id, ctx), dados)
    db.commit()
    return _col(info)


# ==== aquisição e incorporação (ERP-0222) =============================================

def _aquisicao_out(db: Session, aq: Aquisicao, completo: bool = True) -> dict:
    n = _Nomes(db)
    d = _col(aq, "custos", grupo=n.grupo(aq.grupo_id), fornecedor=n.parceiro(aq.fornecedor_id),
             conta_patrimonial=n.conta(aq.conta_patrimonial_id), centro_custo=n.cc(aq.centro_custo_id),
             solicitante=n.usuario(aq.solicitante_id), aprovador=n.usuario(aq.aprovador_id),
             plaquetas=gestao.plaquetas(aq), **gestao.totais_aquisicao(aq))
    if completo:
        d["bens"] = [{"id": b.id, "plaqueta": b.plaqueta, "valor_aquisicao": b.valor_aquisicao, "status": b.status}
                     for b in gestao.bens_da_aquisicao(db, aq)]
        d["eventos"] = _eventos(db, "AQUISICAO", aq.id)
    return d


@router.get("/notas-disponiveis")
def notas_disponiveis(ctx: Contexto = Depends(perm(AQU, "consultar")), db: Session = Depends(get_db)):
    return gestao.notas_disponiveis(db, ctx.filiais_ids)


@router.get("/aquisicoes")
def listar_aquisicoes(status: str | None = None, tipo: str | None = None,
                      ctx: Contexto = Depends(perm(AQU, "consultar")), db: Session = Depends(get_db)):
    st = select(Aquisicao).where(Aquisicao.filial_id.in_(ctx.filiais_ids)).order_by(Aquisicao.id.desc())
    if status:
        st = st.where(Aquisicao.status == status.upper())
    if tipo:
        st = st.where(Aquisicao.tipo == tipo.upper())
    return [_aquisicao_out(db, a, False) for a in db.scalars(st.limit(500))]


@router.get("/aquisicoes/{id}")
def obter_aquisicao(id: int, ctx: Contexto = Depends(perm(AQU, "consultar")), db: Session = Depends(get_db)):
    return _aquisicao_out(db, _da_filial(db, Aquisicao, id, ctx, "Aquisição"))


@router.post("/aquisicoes", status_code=201)
def incluir_aquisicao(dados: AquisicaoIn, ctx: Contexto = Depends(perm(AQU, "incluir")),
                      db: Session = Depends(get_db)):
    aq = gestao.salvar_aquisicao(db, ctx.exigir_filial(), dados, _uid(ctx))
    db.commit()
    return _aquisicao_out(db, aq)


@router.put("/aquisicoes/{id}")
def alterar_aquisicao(id: int, dados: AquisicaoIn, ctx: Contexto = Depends(perm(AQU, "alterar")),
                      db: Session = Depends(get_db)):
    aq = _da_filial(db, Aquisicao, id, ctx, "Aquisição")
    aq = gestao.salvar_aquisicao(db, db.get(Filial, aq.filial_id), dados, _uid(ctx), aq)
    db.commit()
    return _aquisicao_out(db, aq)


@router.post("/aquisicoes/{id}/custos")
def lancar_custo(id: int, dados: CustoIn, ctx: Contexto = Depends(perm(AQU, "alterar")), db: Session = Depends(get_db)):
    aq = gestao.lancar_custo_obra(db, _da_filial(db, Aquisicao, id, ctx, "Aquisição"), dados, _uid(ctx))
    db.commit()
    return _aquisicao_out(db, aq)


def _acao_aquisicao(acao: str, funcao, com_motivo: bool = False):
    # sem motivo, a rota não declara corpo: um `{}` enviado pela tela é ignorado em vez de validado contra MotivoIn
    if com_motivo:
        def rota(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(AQU, acao)), db: Session = Depends(get_db)):
            aq = funcao(db, _da_filial(db, Aquisicao, id, ctx, "Aquisição"), dados.motivo, _uid(ctx))
            db.commit()
            return _aquisicao_out(db, aq)
    else:
        def rota(id: int, ctx: Contexto = Depends(perm(AQU, acao)), db: Session = Depends(get_db)):
            aq = funcao(db, _da_filial(db, Aquisicao, id, ctx, "Aquisição"), _uid(ctx))
            db.commit()
            return _aquisicao_out(db, aq)
    return rota


for _caminho, _acao, _func, _motivo in (("enviar", "enviar", gestao.enviar_aquisicao, False),
                                        ("aprovar", "aprovar", gestao.aprovar_aquisicao, False),
                                        ("rejeitar", "rejeitar", gestao.rejeitar_aquisicao, True),
                                        ("cancelar", "cancelar", gestao.cancelar_aquisicao, True),
                                        ("estornar", "estornar", gestao.estornar_aquisicao, True)):
    router.add_api_route(f"/aquisicoes/{{id}}/{_caminho}", _acao_aquisicao(_acao, _func, _motivo), methods=["POST"],
                         name=f"aquisicao_{_caminho}")


# ==== plano de depreciação, amortização e exaustão (ERP-0223) ========================

def _plano_out(db: Session, p: PlanoDepreciacao, completo: bool = True) -> dict:
    n = _Nomes(db)
    bem = db.get(Bem, p.bem_id)
    bruto = dep.valor_bruto(db, bem)
    d = _col(p, bem=n.bem(p.bem_id), filial_id=bem.filial_id, base_depreciavel=bruto - p.valor_residual,
             valor_bruto=bruto, depreciacao_acumulada=dep.depreciacao_acumulada(db, bem.id),
             conta_despesa=n.conta(p.conta_despesa_id), conta_acumulada=n.conta(p.conta_acumulada_id))
    if completo:
        d["parcelas"] = dep.projetar(db, bem)
        d["apontamentos"] = [_col(a) for a in db.scalars(select(ApontamentoUso).where(
            ApontamentoUso.bem_id == bem.id).order_by(ApontamentoUso.ano, ApontamentoUso.mes))]
    return d


def _plano(db: Session, id: int, ctx: Contexto) -> PlanoDepreciacao:
    p = db.get(PlanoDepreciacao, id)
    if p is None or db.get(Bem, p.bem_id).filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Plano não encontrado")
    return p


@router.get("/planos")
def listar_planos(natureza: str | None = None, ctx: Contexto = Depends(perm(PLA, "consultar")),
                  db: Session = Depends(get_db)):
    st = select(PlanoDepreciacao).join(Bem, Bem.id == PlanoDepreciacao.bem_id).where(
        Bem.filial_id.in_(ctx.filiais_ids)).order_by(Bem.plaqueta)
    if natureza:
        st = st.where(PlanoDepreciacao.natureza == natureza.upper())
    return [_plano_out(db, p, False) for p in db.scalars(st)]


@router.get("/planos/{id}")
def obter_plano(id: int, ctx: Contexto = Depends(perm(PLA, "consultar")), db: Session = Depends(get_db)):
    return _plano_out(db, _plano(db, id, ctx))


@router.post("/planos", status_code=201)
def incluir_plano(dados: PlanoIn, ctx: Contexto = Depends(perm(PLA, "incluir")), db: Session = Depends(get_db)):
    p = gestao.salvar_plano(db, ctx.filiais_ids, dados)
    db.commit()
    return _plano_out(db, p)


@router.put("/planos/{id}")
def alterar_plano(id: int, dados: PlanoIn, ctx: Contexto = Depends(perm(PLA, "alterar")), db: Session = Depends(get_db)):
    p = gestao.salvar_plano(db, ctx.filiais_ids, dados, _plano(db, id, ctx))
    db.commit()
    return _plano_out(db, p)


@router.post("/planos/{id}/encerrar")
def encerrar_plano(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(PLA, "encerrar")),
                   db: Session = Depends(get_db)):
    p = gestao.encerrar_plano(db, _plano(db, id, ctx), dados.motivo)
    db.commit()
    return _plano_out(db, p)


@router.post("/planos/{id}/apontamentos")
def apontar(id: int, dados: ApontamentoIn, ctx: Contexto = Depends(perm(PLA, "apontar")), db: Session = Depends(get_db)):
    p = _plano(db, id, ctx)
    gestao.apontar_uso(db, p, dados)
    db.commit()
    return _plano_out(db, p)


# ==== transferência (ERP-0225) =======================================================

def _transferencia_out(db: Session, t: TransferenciaBem) -> dict:
    n = _Nomes(db)
    return _col(t, "aceites", filial_destino=n.filial(t.filial_destino_id),
                centro_custo_destino=n.cc(t.centro_custo_destino_id), solicitante=n.usuario(t.solicitante_id),
                destino=gestao._descricao_destino(db, t),
                itens=[_col(i, bem=n.bem(i.bem_id), centro_custo_anterior=n.cc(i.centro_custo_anterior_id))
                       for i in t.itens], eventos=_eventos(db, "TRANSFERENCIA", t.id))


@router.get("/transferencias")
def listar_transferencias(status: str | None = None, ctx: Contexto = Depends(perm(TRF, "consultar")),
                          db: Session = Depends(get_db)):
    st = select(TransferenciaBem).where(
        TransferenciaBem.filial_id.in_(ctx.filiais_ids) | TransferenciaBem.filial_destino_id.in_(ctx.filiais_ids)
    ).order_by(TransferenciaBem.id.desc())
    if status:
        st = st.where(TransferenciaBem.status == status.upper())
    return [_transferencia_out(db, t) for t in db.scalars(st.limit(500))]


def _transf(db: Session, id: int, ctx: Contexto) -> TransferenciaBem:
    t = db.get(TransferenciaBem, id)
    if t is None or (t.filial_id not in ctx.filiais_ids and t.filial_destino_id not in ctx.filiais_ids):
        raise HTTPException(404, "Transferência não encontrada")
    return t


@router.get("/transferencias/{id}")
def obter_transferencia(id: int, ctx: Contexto = Depends(perm(TRF, "consultar")), db: Session = Depends(get_db)):
    return _transferencia_out(db, _transf(db, id, ctx))


@router.post("/transferencias", status_code=201)
def incluir_transferencia(dados: TransferenciaIn, ctx: Contexto = Depends(perm(TRF, "incluir")),
                          db: Session = Depends(get_db)):
    filiais = [f.id for f in ctx.filiais_permitidas]
    t = gestao.salvar_transferencia(db, ctx.exigir_filial(), filiais, dados, _uid(ctx))
    db.commit()
    return _transferencia_out(db, t)


@router.put("/transferencias/{id}")
def alterar_transferencia(id: int, dados: TransferenciaIn, ctx: Contexto = Depends(perm(TRF, "alterar")),
                          db: Session = Depends(get_db)):
    t = _da_filial(db, TransferenciaBem, id, ctx, "Transferência")
    filiais = [f.id for f in ctx.filiais_permitidas]
    t = gestao.salvar_transferencia(db, db.get(Filial, t.filial_id), filiais, dados, _uid(ctx), t)
    db.commit()
    return _transferencia_out(db, t)


@router.post("/transferencias/{id}/enviar")
def enviar_transferencia(id: int, ctx: Contexto = Depends(perm(TRF, "enviar")), db: Session = Depends(get_db)):
    t = gestao.enviar_transferencia(db, _da_filial(db, TransferenciaBem, id, ctx, "Transferência"), _uid(ctx))
    db.commit()
    return _transferencia_out(db, t)


@router.post("/transferencias/{id}/aceitar")
def aceitar_transferencia(id: int, ctx: Contexto = Depends(perm(TRF, "aceitar")), db: Session = Depends(get_db)):
    t = gestao.aceitar_transferencia(db, _transf(db, id, ctx), _uid(ctx))
    db.commit()
    return _transferencia_out(db, t)


@router.post("/transferencias/{id}/recusar")
def recusar_transferencia(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(TRF, "recusar")),
                          db: Session = Depends(get_db)):
    t = gestao.recusar_transferencia(db, _transf(db, id, ctx), dados.motivo, _uid(ctx))
    db.commit()
    return _transferencia_out(db, t)


@router.post("/transferencias/{id}/cancelar")
def cancelar_transferencia(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(TRF, "cancelar")),
                           db: Session = Depends(get_db)):
    t = gestao.cancelar_transferencia(db, _da_filial(db, TransferenciaBem, id, ctx, "Transferência"), dados.motivo,
                                      _uid(ctx))
    db.commit()
    return _transferencia_out(db, t)


# ==== inventário patrimonial (ERP-0226) ==============================================

def _inventario_out(db: Session, inv: InventarioPatrimonial, completo: bool = True) -> dict:
    d = _col(inv, **gestao.resumo_inventario(inv), centro_custo=_Nomes(db).cc(inv.centro_custo_id))
    if completo:
        d["itens"] = [_col(i) for i in inv.itens]
        d["eventos"] = _eventos(db, "INVENTARIO", inv.id)
    return d


@router.get("/inventarios")
def listar_inventarios(status: str | None = None, ctx: Contexto = Depends(perm(INV, "consultar")),
                       db: Session = Depends(get_db)):
    st = select(InventarioPatrimonial).where(InventarioPatrimonial.filial_id.in_(ctx.filiais_ids)).order_by(
        InventarioPatrimonial.id.desc())
    if status:
        st = st.where(InventarioPatrimonial.status == status.upper())
    return [_inventario_out(db, i, False) for i in db.scalars(st.limit(200))]


@router.get("/inventarios/{id}")
def obter_inventario(id: int, ctx: Contexto = Depends(perm(INV, "consultar")), db: Session = Depends(get_db)):
    return _inventario_out(db, _da_filial(db, InventarioPatrimonial, id, ctx, "Inventário"))


@router.post("/inventarios", status_code=201)
def incluir_inventario(dados: InventarioIn, ctx: Contexto = Depends(perm(INV, "incluir")),
                       db: Session = Depends(get_db)):
    inv = gestao.salvar_inventario(db, ctx.exigir_filial(), dados, _uid(ctx))
    db.commit()
    return _inventario_out(db, inv)


@router.put("/inventarios/{id}")
def alterar_inventario(id: int, dados: InventarioIn, ctx: Contexto = Depends(perm(INV, "alterar")),
                       db: Session = Depends(get_db)):
    inv = _da_filial(db, InventarioPatrimonial, id, ctx, "Inventário")
    inv = gestao.salvar_inventario(db, db.get(Filial, inv.filial_id), dados, _uid(ctx), inv)
    db.commit()
    return _inventario_out(db, inv)


@router.post("/inventarios/{id}/iniciar")
def iniciar_inventario(id: int, ctx: Contexto = Depends(perm(INV, "contar")), db: Session = Depends(get_db)):
    inv = gestao.iniciar_inventario(db, _da_filial(db, InventarioPatrimonial, id, ctx, "Inventário"), _uid(ctx))
    db.commit()
    return _inventario_out(db, inv)


@router.post("/inventarios/{id}/coletas")
def coletar(id: int, dados: ColetasIn, ctx: Contexto = Depends(perm(INV, "contar")), db: Session = Depends(get_db)):
    inv = gestao.registrar_coletas(db, _da_filial(db, InventarioPatrimonial, id, ctx, "Inventário"), dados, _uid(ctx))
    db.commit()
    return _inventario_out(db, inv)


@router.post("/inventarios/{id}/concluir")
def concluir_inventario(id: int, dados: ConcluirInventarioIn, ctx: Contexto = Depends(perm(INV, "concluir")),
                        db: Session = Depends(get_db)):
    inv = gestao.concluir_inventario(db, _da_filial(db, InventarioPatrimonial, id, ctx, "Inventário"), dados,
                                     _uid(ctx))
    db.commit()
    return _inventario_out(db, inv)


@router.post("/inventarios/{id}/cancelar")
def cancelar_inventario(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(INV, "cancelar")),
                        db: Session = Depends(get_db)):
    inv = gestao.cancelar_inventario(db, _da_filial(db, InventarioPatrimonial, id, ctx, "Inventário"), dados.motivo,
                                     _uid(ctx))
    db.commit()
    return _inventario_out(db, inv)


# ==== ajustes e reavaliações (ERP-0227) ==============================================

def _ajuste_out(db: Session, a: AjustePatrimonial, completo: bool = True) -> dict:
    n = _Nomes(db)
    d = _col(a, bem=n.bem(a.bem_id), delta=a.valor_proposto - a.valor_anterior, solicitante=n.usuario(a.solicitante_id),
             aprovador=n.usuario(a.aprovador_id), conta_contrapartida=n.conta(a.conta_contrapartida_id))
    if completo:
        d["historicos_valor"] = [_col(h, conta=n.conta(h.conta_id)) for h in db.scalars(
            select(HistoricoValor).where(HistoricoValor.bem_id == a.bem_id).order_by(HistoricoValor.data,
                                                                                    HistoricoValor.id))]
        d["eventos"] = _eventos(db, "AJUSTE", a.id)
    return d


@router.get("/ajustes")
def listar_ajustes(status: str | None = None, tipo: str | None = None, ctx: Contexto = Depends(perm(AJU, "consultar")),
                   db: Session = Depends(get_db)):
    st = select(AjustePatrimonial).where(AjustePatrimonial.filial_id.in_(ctx.filiais_ids)).order_by(
        AjustePatrimonial.id.desc())
    if status:
        st = st.where(AjustePatrimonial.status == status.upper())
    if tipo:
        st = st.where(AjustePatrimonial.tipo_alteracao == tipo.upper())
    return [_ajuste_out(db, a, False) for a in db.scalars(st.limit(500))]


@router.get("/ajustes/{id}")
def obter_ajuste(id: int, ctx: Contexto = Depends(perm(AJU, "consultar")), db: Session = Depends(get_db)):
    return _ajuste_out(db, _da_filial(db, AjustePatrimonial, id, ctx, "Ajuste"))


@router.post("/ajustes", status_code=201)
def incluir_ajuste(dados: AjusteIn, ctx: Contexto = Depends(perm(AJU, "incluir")), db: Session = Depends(get_db)):
    a = gestao.salvar_ajuste(db, ctx.filiais_ids, dados, _uid(ctx))
    db.commit()
    return _ajuste_out(db, a)


@router.put("/ajustes/{id}")
def alterar_ajuste(id: int, dados: AjusteIn, ctx: Contexto = Depends(perm(AJU, "alterar")),
                   db: Session = Depends(get_db)):
    a = gestao.salvar_ajuste(db, ctx.filiais_ids, dados, _uid(ctx), _da_filial(db, AjustePatrimonial, id, ctx, "Ajuste"))
    db.commit()
    return _ajuste_out(db, a)


@router.post("/ajustes/{id}/enviar")
def enviar_ajuste(id: int, ctx: Contexto = Depends(perm(AJU, "enviar")), db: Session = Depends(get_db)):
    a = gestao.enviar_ajuste(db, _da_filial(db, AjustePatrimonial, id, ctx, "Ajuste"), _uid(ctx))
    db.commit()
    return _ajuste_out(db, a)


@router.post("/ajustes/{id}/aprovar")
def aprovar_ajuste(id: int, ctx: Contexto = Depends(perm(AJU, "aprovar")), db: Session = Depends(get_db)):
    a = gestao.aprovar_ajuste(db, _da_filial(db, AjustePatrimonial, id, ctx, "Ajuste"), _uid(ctx))
    db.commit()
    return _ajuste_out(db, a)


@router.post("/ajustes/{id}/rejeitar")
def rejeitar_ajuste(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(AJU, "rejeitar")),
                    db: Session = Depends(get_db)):
    a = gestao.rejeitar_ajuste(db, _da_filial(db, AjustePatrimonial, id, ctx, "Ajuste"), dados.motivo, _uid(ctx))
    db.commit()
    return _ajuste_out(db, a)


@router.post("/ajustes/{id}/cancelar")
def cancelar_ajuste(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(AJU, "cancelar")),
                    db: Session = Depends(get_db)):
    a = gestao.cancelar_ajuste(db, _da_filial(db, AjustePatrimonial, id, ctx, "Ajuste"), dados.motivo, _uid(ctx))
    db.commit()
    return _ajuste_out(db, a)


# ==== baixa e alienação (ERP-0228) ===================================================

def _baixa_out(db: Session, b: BaixaPatrimonial, completo: bool = True) -> dict:
    n = _Nomes(db)
    d = _col(b, bem=n.bem(b.bem_id), comprador=n.parceiro(b.comprador_id), solicitante=n.usuario(b.solicitante_id),
             aprovador=n.usuario(b.aprovador_id), tratamento_contabil=gestao.tratamento_contabil(b))
    if completo:
        d["contabilizacoes"] = gestao.contabilizacoes(db, b)
        d["eventos"] = _eventos(db, "BAIXA", b.id)
    return d


@router.get("/baixas")
def listar_baixas(status: str | None = None, ctx: Contexto = Depends(perm(BXA, "consultar")),
                  db: Session = Depends(get_db)):
    st = select(BaixaPatrimonial).where(BaixaPatrimonial.filial_id.in_(ctx.filiais_ids)).order_by(
        BaixaPatrimonial.id.desc())
    if status:
        st = st.where(BaixaPatrimonial.status == status.upper())
    return [_baixa_out(db, b, False) for b in db.scalars(st.limit(500))]


@router.get("/baixas/{id}")
def obter_baixa(id: int, ctx: Contexto = Depends(perm(BXA, "consultar")), db: Session = Depends(get_db)):
    return _baixa_out(db, _da_filial(db, BaixaPatrimonial, id, ctx, "Baixa"))


@router.post("/baixas", status_code=201)
def incluir_baixa(dados: BaixaIn, ctx: Contexto = Depends(perm(BXA, "incluir")), db: Session = Depends(get_db)):
    b = gestao.salvar_baixa(db, ctx.filiais_ids, dados, _uid(ctx))
    db.commit()
    return _baixa_out(db, b)


@router.put("/baixas/{id}")
def alterar_baixa(id: int, dados: BaixaIn, ctx: Contexto = Depends(perm(BXA, "alterar")), db: Session = Depends(get_db)):
    b = gestao.salvar_baixa(db, ctx.filiais_ids, dados, _uid(ctx), _da_filial(db, BaixaPatrimonial, id, ctx, "Baixa"))
    db.commit()
    return _baixa_out(db, b)


@router.post("/baixas/{id}/enviar")
def enviar_baixa(id: int, ctx: Contexto = Depends(perm(BXA, "enviar")), db: Session = Depends(get_db)):
    b = gestao.enviar_baixa(db, _da_filial(db, BaixaPatrimonial, id, ctx, "Baixa"), _uid(ctx))
    db.commit()
    return _baixa_out(db, b)


@router.post("/baixas/{id}/aprovar")
def aprovar_baixa(id: int, ctx: Contexto = Depends(perm(BXA, "aprovar")), db: Session = Depends(get_db)):
    b = gestao.aprovar_baixa(db, _da_filial(db, BaixaPatrimonial, id, ctx, "Baixa"), _uid(ctx))
    db.commit()
    return _baixa_out(db, b)


@router.post("/baixas/{id}/rejeitar")
def rejeitar_baixa(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(BXA, "rejeitar")),
                   db: Session = Depends(get_db)):
    b = gestao.rejeitar_baixa(db, _da_filial(db, BaixaPatrimonial, id, ctx, "Baixa"), dados.motivo, _uid(ctx))
    db.commit()
    return _baixa_out(db, b)


@router.post("/baixas/{id}/cancelar")
def cancelar_baixa(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(BXA, "cancelar")),
                   db: Session = Depends(get_db)):
    b = gestao.cancelar_baixa(db, _da_filial(db, BaixaPatrimonial, id, ctx, "Baixa"), dados.motivo, _uid(ctx))
    db.commit()
    return _baixa_out(db, b)


@router.post("/baixas/{id}/estornar")
def estornar_baixa(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(BXA, "estornar")),
                   db: Session = Depends(get_db)):
    b = gestao.estornar_baixa(db, _da_filial(db, BaixaPatrimonial, id, ctx, "Baixa"), dados.motivo, _uid(ctx))
    db.commit()
    return _baixa_out(db, b)


# ==== manutenção do patrimônio (ERP-0229) ============================================

def _manutencao_out(db: Session, m: ManutencaoBem, completo: bool = True) -> dict:
    n = _Nomes(db)
    d = _col(m, "servicos", bem=n.bem(m.bem_id), usuario=n.usuario(m.usuario_id),
             atrasada=m.status == "PROGRAMADA" and m.data_programada < date.today())
    if m.ajuste_id:
        a = db.get(AjustePatrimonial, m.ajuste_id)
        d["ajuste"] = {"id": a.id, "numero": a.numero, "status": a.status}
    if completo:
        d["eventos"] = _eventos(db, "MANUTENCAO", m.id)
    return d


@router.get("/manutencoes")
def listar_manutencoes(status: str | None = None, bem_id: int | None = None, tipo: str | None = None,
                       ctx: Contexto = Depends(perm(MAN, "consultar")), db: Session = Depends(get_db)):
    st = select(ManutencaoBem).where(ManutencaoBem.filial_id.in_(ctx.filiais_ids)).order_by(
        ManutencaoBem.data_programada.desc(), ManutencaoBem.id.desc())
    if status:
        st = st.where(ManutencaoBem.status == status.upper())
    if bem_id:
        st = st.where(ManutencaoBem.bem_id == bem_id)
    if tipo:
        st = st.where(ManutencaoBem.tipo == tipo.upper())
    return [_manutencao_out(db, m, False) for m in db.scalars(st.limit(500))]


@router.get("/manutencoes/{id}")
def obter_manutencao(id: int, ctx: Contexto = Depends(perm(MAN, "consultar")), db: Session = Depends(get_db)):
    return _manutencao_out(db, _da_filial(db, ManutencaoBem, id, ctx, "Manutenção"))


@router.post("/manutencoes", status_code=201)
def incluir_manutencao(dados: ManutencaoIn, ctx: Contexto = Depends(perm(MAN, "incluir")),
                       db: Session = Depends(get_db)):
    m = gestao.salvar_manutencao(db, ctx.filiais_ids, dados, _uid(ctx))
    db.commit()
    return _manutencao_out(db, m)


@router.put("/manutencoes/{id}")
def alterar_manutencao(id: int, dados: ManutencaoIn, ctx: Contexto = Depends(perm(MAN, "alterar")),
                       db: Session = Depends(get_db)):
    m = gestao.salvar_manutencao(db, ctx.filiais_ids, dados, _uid(ctx),
                                 _da_filial(db, ManutencaoBem, id, ctx, "Manutenção"))
    db.commit()
    return _manutencao_out(db, m)


@router.post("/manutencoes/{id}/iniciar")
def iniciar_manutencao(id: int, ctx: Contexto = Depends(perm(MAN, "executar")), db: Session = Depends(get_db)):
    m = gestao.iniciar_manutencao(db, _da_filial(db, ManutencaoBem, id, ctx, "Manutenção"), _uid(ctx))
    db.commit()
    return _manutencao_out(db, m)


@router.post("/manutencoes/{id}/servicos")
def executar_servicos(id: int, dados: ExecucaoIn, ctx: Contexto = Depends(perm(MAN, "executar")),
                      db: Session = Depends(get_db)):
    m = gestao.registrar_servicos(db, _da_filial(db, ManutencaoBem, id, ctx, "Manutenção"), dados, _uid(ctx))
    db.commit()
    return _manutencao_out(db, m)


@router.post("/manutencoes/{id}/concluir")
def concluir_manutencao(id: int, dados: ConcluirManutencaoIn, ctx: Contexto = Depends(perm(MAN, "executar")),
                        db: Session = Depends(get_db)):
    m = gestao.concluir_manutencao(db, _da_filial(db, ManutencaoBem, id, ctx, "Manutenção"), dados, _uid(ctx))
    db.commit()
    return _manutencao_out(db, m)


@router.post("/manutencoes/{id}/cancelar")
def cancelar_manutencao(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(MAN, "cancelar")),
                        db: Session = Depends(get_db)):
    m = gestao.cancelar_manutencao(db, _da_filial(db, ManutencaoBem, id, ctx, "Manutenção"), dados.motivo,
                                   _uid(ctx))
    db.commit()
    return _manutencao_out(db, m)


# ==== seguros (ERP-0230) =============================================================

def _seguro_out(db: Session, s: Seguro, completo: bool = True) -> dict:
    n = _Nomes(db)
    d = _col(s, situacao=gestao.situacao_seguro(s), valor_segurado_total=sum((c.valor_segurado for c in s.coberturas), 0),
             coberturas=[_col(c, bem=n.bem(c.bem_id)) for c in s.coberturas])
    if completo:
        from app.modules.financeiro import service as financeiro
        d["titulos"] = [{"id": t.id, "parcela": t.parcela, "vencimento": t.vencimento, "valor": t.valor,
                         "status": t.status} for t in financeiro.titulos_da_origem(db, gestao.ORIG_SEGURO, s.id)]
        d["eventos"] = _eventos(db, "SEGURO", s.id)
    return d


def _seguro(db: Session, id: int, ctx: Contexto) -> Seguro:
    s = db.get(Seguro, id)
    if s is None or s.coligada_id != ctx.coligada.id or s.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Apólice não encontrada")
    return s


@router.get("/seguros")
def listar_seguros(situacao: str | None = None, ctx: Contexto = Depends(perm(SEG, "consultar")),
                   db: Session = Depends(get_db)):
    lista = [_seguro_out(db, s, False) for s in db.scalars(select(Seguro).where(
        Seguro.coligada_id == ctx.coligada.id, Seguro.filial_id.in_(ctx.filiais_ids)).order_by(Seguro.fim_vigencia))]
    return [s for s in lista if not situacao or s["situacao"] == situacao.upper()]


@router.get("/seguros/{id}")
def obter_seguro(id: int, ctx: Contexto = Depends(perm(SEG, "consultar")), db: Session = Depends(get_db)):
    return _seguro_out(db, _seguro(db, id, ctx))


@router.post("/seguros", status_code=201)
def incluir_seguro(dados: SeguroIn, ctx: Contexto = Depends(perm(SEG, "incluir")), db: Session = Depends(get_db)):
    s = gestao.salvar_seguro(db, ctx.exigir_filial(), ctx.filiais_ids, dados, _uid(ctx))
    db.commit()
    return _seguro_out(db, s)


@router.put("/seguros/{id}")
def alterar_seguro(id: int, dados: SeguroIn, ctx: Contexto = Depends(perm(SEG, "alterar")),
                   db: Session = Depends(get_db)):
    s = _seguro(db, id, ctx)
    s = gestao.salvar_seguro(db, db.get(Filial, s.filial_id), ctx.filiais_ids, dados, _uid(ctx), s)
    db.commit()
    return _seguro_out(db, s)


@router.post("/seguros/{id}/ativar")
def ativar_seguro(id: int, ctx: Contexto = Depends(perm(SEG, "ativar")), db: Session = Depends(get_db)):
    s = gestao.ativar_seguro(db, _seguro(db, id, ctx), _uid(ctx))
    db.commit()
    return _seguro_out(db, s)


@router.post("/seguros/{id}/renovar", status_code=201)
def renovar_seguro(id: int, dados: RenovarSeguroIn, ctx: Contexto = Depends(perm(SEG, "renovar")),
                   db: Session = Depends(get_db)):
    s = gestao.renovar_seguro(db, _seguro(db, id, ctx), dados, _uid(ctx))
    db.commit()
    return _seguro_out(db, s)


@router.post("/seguros/{id}/cancelar")
def cancelar_seguro(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(SEG, "cancelar")),
                    db: Session = Depends(get_db)):
    s = gestao.cancelar_seguro(db, _seguro(db, id, ctx), dados.motivo, _uid(ctx))
    db.commit()
    return _seguro_out(db, s)


# ==== relatórios (ERP-0231) ==========================================================

@router.get("/relatorios/posicao")
def relatorio_posicao(data_corte: date | None = None, grupo_id: int | None = None,
                      formato: str = Query(default="json", pattern="^(json|csv)$"),
                      ctx: Contexto = Depends(perm(REL, "consultar")), db: Session = Depends(get_db)):
    corte = data_corte or date.today()
    r = gestao.posicao(db, ctx.filiais_ids, corte, grupo_id)
    if formato == "csv":
        return _csv(f"posicao_patrimonial_{corte}", ["Plaqueta", "Descrição", "Grupo", "Localização", "Aquisição",
                                                    "Valor original", "Depreciação", "Valor líquido", "Responsável"],
                    [[b["plaqueta"], b["descricao"], b["grupo"], b["localizacao"] or "", b["data_aquisicao"],
                      b["valor_original"], b["depreciacao"], b["valor_liquido"], b["responsavel"] or ""]
                     for b in r["bens"]])
    r["por_conta"] = [{"conta_id": k, "conta": _Nomes(db).conta(k) or "(sem conta)", **v} for k, v in r["por_conta"].items()]
    return r


@router.get("/relatorios/contas")
def relatorio_contas(data_corte: date | None = None, ctx: Contexto = Depends(perm(REL, "consultar")),
                     db: Session = Depends(get_db)):
    return gestao.detalhamento_contas(db, ctx.coligada.id, ctx.filiais_ids, data_corte or date.today())


@router.get("/relatorios/movimentacao")
def relatorio_movimentacao(inicio: date, fim: date, ctx: Contexto = Depends(perm(REL, "consultar")),
                           db: Session = Depends(get_db)):
    if fim < inicio:
        raise HTTPException(422, "Fim do período anterior ao início")
    return gestao.movimentacao(db, ctx.filiais_ids, inicio, fim)


@router.get("/relatorios/depreciacao")
def relatorio_depreciacao(ano: int, ctx: Contexto = Depends(perm(REL, "consultar")), db: Session = Depends(get_db)):
    """Mapa anual: depreciação/amortização/exaustão por bem e mês."""
    linhas: dict[int, dict] = {}
    n = _Nomes(db)
    for d, bem in db.execute(select(Depreciacao, Bem).join(Bem).where(Bem.filial_id.in_(ctx.filiais_ids),
                                                                      Depreciacao.ano == ano)):
        ln = linhas.setdefault(bem.id, {"bem": n.bem(bem.id), "meses": [0.0] * 12, "total": 0.0})
        ln["meses"][d.mes - 1] += float(d.valor)
        ln["total"] += float(d.valor)
    return sorted(linhas.values(), key=lambda x: x["bem"] or "")


# ==== importação de bens (caderno de importações: "patrimônio") ======================

@router.get("/importacoes")
def listar_importacoes(ctx: Contexto = Depends(perm(IMP, "consultar")), db: Session = Depends(get_db)):
    n = _Nomes(db)
    return [_col(i, resultado=json.loads(i.resultado), usuario=n.usuario(i.usuario_id)) for i in db.scalars(
        select(ImportacaoPatrimonio).where(ImportacaoPatrimonio.coligada_id == ctx.coligada.id,
                                           ImportacaoPatrimonio.filial_id.in_(ctx.filiais_ids))
        .order_by(ImportacaoPatrimonio.id.desc()).limit(50))]


@router.get("/importacoes/modelo")
def modelo_importacao(ctx: Contexto = Depends(perm(IMP, "consultar"))):
    return Response(importacao.modelo(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="modelo_bens.csv"'})


@router.post("/importacoes", status_code=201)
def importar(dados: ImportacaoIn, ctx: Contexto = Depends(perm(IMP, "executar")), db: Session = Depends(get_db)):
    log = importacao.importar(db, ctx, dados, _uid(ctx))
    db.commit()
    return _col(log, resultado=json.loads(log.resultado))
