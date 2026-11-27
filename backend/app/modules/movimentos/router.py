from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.paginacao import Pagina, pagina
from app.modules.cadastros.models import Parceiro, Produto
from app.modules.seguranca.recursos import RECURSO_MOVIMENTO
from app.modules.seguranca import escopo
from app.modules.seguranca.service import Contexto, get_ctx, perm
from app.modules.financeiro.schemas import TituloOut
from app.modules.financeiro.service import titulos_da_origem
from app.modules.movimentos import service
from app.modules.movimentos.models import ItemTabelaPreco, Movimento, TabelaPreco, TipoMovimento
from app.modules.movimentos.schemas import (
    AtenderIn, CancelarIn, MovimentoIn, MovimentoOut, MovimentoResumo, TabelaPrecoIn, TabelaPrecoOut,
    TipoMovimentoIn, TipoMovimentoOut,
)

router = APIRouter(prefix="/movimentos", tags=["Movimentos (compras, vendas e estoque)"])
TIPOS, TABELAS = perm("CFG_TIPOS_MOV"), perm("COM_TABELAS")


def _exigir_tipo(ctx: Contexto, tipo: TipoMovimento | None, acao: str) -> None:
    if tipo is None or tipo.coligada_id not in (None, ctx.coligada.id):  # claude-2 — PT10: tipo de outra empresa
        raise HTTPException(404, "Tipo de movimento não encontrado")
    ctx.exigir(RECURSO_MOVIMENTO[tipo.classe], acao)


def _obter(db: Session, id: int, ctx: Contexto, acao: str) -> Movimento:
    mov = db.get(Movimento, id)
    if mov is None or mov.filial_id not in [f.id for f in ctx.filiais_permitidas]:
        raise HTTPException(404, "Documento não encontrado nas filiais permitidas")
    if mov.tipo and mov.tipo.classe == "VENDA":  # escopo por registro: vendedor só vê as vendas dele
        escopo.exigir(db, ctx, "MOV_VENDA", Movimento, mov.id, {"vendedor_id": Movimento.vendedor_id},
                      "Documento não encontrado nas filiais permitidas")
    _exigir_tipo(ctx, mov.tipo, acao)
    return mov


def _filial_do(db: Session, mov: Movimento):
    from app.modules.core.models import Filial
    return db.get(Filial, mov.filial_id)


# ---- Tipos de movimento -----------------------------------------------------

def _validar_tipo(db: Session, dados: TipoMovimentoIn, id: int | None = None) -> None:
    for campo in ("tipo_destino_id", "tipo_origem_devolucao_id"):
        ref = getattr(dados, campo)
        if ref is not None and (ref == id or db.get(TipoMovimento, ref) is None):
            raise RegraNegocio(f"{campo}: tipo de movimento inválido")
    if dados.devolucao:
        origem = db.get(TipoMovimento, dados.tipo_origem_devolucao_id)
        esperado = {"ENTRADA": "SAIDA", "SAIDA": "ENTRADA"}.get(origem.efeito_estoque)
        if esperado and dados.efeito_estoque != esperado:
            raise RegraNegocio(f"Devolução de {origem.codigo} deve ter efeito de estoque {esperado}")
        if origem.tipo_parceiro != dados.tipo_parceiro:
            raise RegraNegocio("Devolução deve usar o mesmo tipo de parceiro do documento de origem")


@router.get("/tipos", response_model=list[TipoMovimentoOut])
def listar_tipos(classe: str | None = None, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    from app import grupo  # claude-2 — decisão de 27/11 (PT10): os do grupo + os da empresa
    stmt = select(TipoMovimento).where(grupo.clausula_visivel(TipoMovimento, ctx)).order_by(TipoMovimento.codigo)
    if classe:
        stmt = stmt.where(TipoMovimento.classe == classe)
    return db.scalars(stmt).all()


@router.post("/tipos", response_model=TipoMovimentoOut, status_code=201)
def criar_tipo(dados: TipoMovimentoIn, ctx: Contexto = Depends(TIPOS), db: Session = Depends(get_db)):
    from app import grupo
    _validar_tipo(db, dados)
    tipo = TipoMovimento(**dados.model_dump(), coligada_id=grupo.coligada_do_novo(ctx))  # claude-2 — PT10
    db.add(tipo)
    db.commit()
    return tipo


@router.put("/tipos/{id}", response_model=TipoMovimentoOut)
def atualizar_tipo(id: int, dados: TipoMovimentoIn, ctx: Contexto = Depends(TIPOS),
                   db: Session = Depends(get_db)):
    from app import grupo
    tipo = grupo.exigir_alteravel(db.get(TipoMovimento, id), ctx, "Tipo")  # claude-2 — PT10
    _validar_tipo(db, dados, id)
    usados = db.scalar(select(Movimento.id).where(Movimento.tipo_id == id).limit(1))
    if usados:
        for campo in ("efeito_estoque", "efeito_financeiro", "efeito_fiscal", "devolucao", "documento_terceiro",
                      "emite_nfe", "modelo", "serie"):
            if getattr(dados, campo) != getattr(tipo, campo):
                raise RegraNegocio(f"Tipo já utilizado: o parâmetro '{campo}' não pode mais ser alterado")
    for campo, valor in dados.model_dump().items():
        setattr(tipo, campo, valor)
    db.commit()
    return tipo


@router.delete("/tipos/{id}", status_code=204)
def excluir_tipo(id: int, ctx: Contexto = Depends(TIPOS), db: Session = Depends(get_db)):
    from app import grupo
    tipo = grupo.exigir_alteravel(db.get(TipoMovimento, id), ctx, "Tipo")  # claude-2 — PT10
    db.delete(tipo)
    db.commit()


# ---- Tabelas de preço -------------------------------------------------------

def _salvar_tabela(db: Session, dados: TabelaPrecoIn, tabela: TabelaPreco | None = None) -> TabelaPreco:
    if tabela is None:
        tabela = TabelaPreco()
        db.add(tabela)
    for campo in ("codigo", "descricao", "vigencia_inicio", "vigencia_fim", "ativa"):
        setattr(tabela, campo, getattr(dados, campo))
    tabela.itens.clear()
    db.flush()
    tabela.itens.extend(ItemTabelaPreco(produto_id=i.produto_id, preco=i.preco) for i in dados.itens)
    db.commit()
    db.refresh(tabela)
    return tabela


@router.get("/tabelas-preco", response_model=list[TabelaPrecoOut])
def listar_tabelas(_: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return db.scalars(select(TabelaPreco).order_by(TabelaPreco.codigo)).all()


@router.post("/tabelas-preco", response_model=TabelaPrecoOut, status_code=201)
def criar_tabela(dados: TabelaPrecoIn, _: Contexto = Depends(TABELAS), db: Session = Depends(get_db)):
    return _salvar_tabela(db, dados)


@router.put("/tabelas-preco/{id}", response_model=TabelaPrecoOut)
def atualizar_tabela(id: int, dados: TabelaPrecoIn, _: Contexto = Depends(TABELAS),
                     db: Session = Depends(get_db)):
    tabela = db.get(TabelaPreco, id)
    if tabela is None:
        raise HTTPException(404, "Tabela não encontrada")
    return _salvar_tabela(db, dados, tabela)


@router.delete("/tabelas-preco/{id}", status_code=204)
def excluir_tabela(id: int, _: Contexto = Depends(TABELAS), db: Session = Depends(get_db)):
    tabela = db.get(TabelaPreco, id)
    if tabela is None:
        raise HTTPException(404, "Tabela não encontrada")
    db.delete(tabela)
    db.commit()


@router.get("/preco")
def preco(tipo_id: int, produto_id: int, tabela_id: int | None = None, ctx: Contexto = Depends(get_ctx),
          db: Session = Depends(get_db)):
    produto = db.get(Produto, produto_id)
    tipo = db.get(TipoMovimento, tipo_id)
    _exigir_tipo(ctx, tipo, "consultar")
    if produto is None or tipo is None:
        raise HTTPException(404, "Produto ou tipo não encontrado")
    return {"preco": float(service.preco_sugerido(db, tipo, produto, tabela_id, date.today()))}


# ---- Documentos -------------------------------------------------------------

@router.get("", response_model=list[MovimentoResumo])
def listar(classe: str | None = None, tipo_id: int | None = None, status: str | None = None,
           parceiro_id: int | None = None, de: date | None = None, ate: date | None = None, q: str | None = None,
           pag: Pagina = Depends(pagina), ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    classes = [c for c in ([classe] if classe else RECURSO_MOVIMENTO) if ctx.pode(RECURSO_MOVIMENTO[c], "consultar")]
    if not classes:
        raise HTTPException(403, "Sem permissão para consultar movimentos")
    stmt = (select(Movimento).join(TipoMovimento, Movimento.tipo_id == TipoMovimento.id)
            .outerjoin(Parceiro, Movimento.parceiro_id == Parceiro.id)
            .where(Movimento.filial_id.in_(ctx.filiais_ids), TipoMovimento.classe.in_(classes)))
    if "VENDA" in classes:  # escopo por registro (seguranca.escopo)
        clausula = escopo.condicao(db, ctx, "MOV_VENDA", {"vendedor_id": Movimento.vendedor_id})
        if clausula is not None:
            stmt = stmt.where(or_(TipoMovimento.classe != "VENDA", clausula))
    if tipo_id:
        stmt = stmt.where(Movimento.tipo_id == tipo_id)
    if status:
        stmt = stmt.where(Movimento.status == status)
    if parceiro_id:
        stmt = stmt.where(Movimento.parceiro_id == parceiro_id)
    if de:
        stmt = stmt.where(Movimento.data_emissao >= de)
    if ate:
        stmt = stmt.where(Movimento.data_emissao <= ate)
    if q:
        filtros = [Parceiro.nome.ilike(f"%{q}%"), Parceiro.cpf_cnpj.ilike(f"%{q}%"), Movimento.chave_acesso == q]
        if q.isdigit():
            filtros.append(Movimento.numero == int(q))
        stmt = stmt.where(or_(*filtros))
    return pag.aplicar(db, stmt.order_by(Movimento.data_emissao.desc(), Movimento.id.desc()))


@router.post("", response_model=MovimentoOut, status_code=201)
def criar(dados: MovimentoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    _exigir_tipo(ctx, db.get(TipoMovimento, dados.tipo_id), "incluir")
    mov = service.salvar(db, ctx.exigir_filial(), dados)
    db.commit()
    return mov


@router.get("/{id}", response_model=MovimentoOut)
def obter(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    return _obter(db, id, ctx, "consultar")


@router.put("/{id}", response_model=MovimentoOut)
def atualizar(id: int, dados: MovimentoIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    mov = _obter(db, id, ctx, "alterar")
    mov = service.salvar(db, _filial_do(db, mov), dados, mov)
    db.commit()
    return mov


@router.delete("/{id}", status_code=204)
def excluir(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    service.excluir(db, _obter(db, id, ctx, "excluir"))
    db.commit()


@router.post("/{id}/aprovar", response_model=MovimentoOut)
def aprovar(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    mov = service.aprovar(db, _obter(db, id, ctx, "aprovar"))
    db.commit()
    return mov


@router.post("/{id}/reabrir", response_model=MovimentoOut)
def reabrir(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    mov = service.reabrir(db, _obter(db, id, ctx, "reabrir"))
    db.commit()
    return mov


@router.post("/{id}/concluir", response_model=MovimentoOut)
def concluir(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    mov = _obter(db, id, ctx, "concluir")
    mov = service.concluir(db, _filial_do(db, mov), mov)
    db.commit()
    return mov


@router.post("/{id}/faturar", response_model=MovimentoOut, status_code=201)
def faturar(id: int, dados: AtenderIn | None = None, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    mov = _obter(db, id, ctx, "faturar")
    nota = service.atender(db, _filial_do(db, mov), mov, dados or AtenderIn())
    db.commit()
    return nota


@router.post("/{id}/encerrar", response_model=MovimentoOut)
def encerrar(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    mov = service.encerrar(db, _obter(db, id, ctx, "encerrar"))
    db.commit()
    return mov


@router.post("/{id}/devolver", response_model=MovimentoOut, status_code=201)
def devolver(id: int, dados: AtenderIn | None = None, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    mov = _obter(db, id, ctx, "devolver")
    dev = service.devolver(db, _filial_do(db, mov), mov, dados or AtenderIn())
    db.commit()
    return dev


@router.post("/{id}/cancelar", response_model=MovimentoOut)
def cancelar(id: int, dados: CancelarIn, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    mov = _obter(db, id, ctx, "cancelar")
    mov = service.cancelar(db, _filial_do(db, mov), mov, dados.motivo)
    db.commit()
    return mov


@router.get("/{id}/titulos", response_model=list[TituloOut])
def titulos(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    _obter(db, id, ctx, "consultar")
    return titulos_da_origem(db, service.ORIGEM, id)


@router.get("/{id}/derivados", response_model=list[MovimentoResumo])
def derivados(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    _obter(db, id, ctx, "consultar")
    return db.scalars(select(Movimento).where(Movimento.movimento_origem_id == id).order_by(Movimento.id)).all()


@router.get("/{id}/xml")
def xml(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    mov = _obter(db, id, ctx, "consultar")
    conteudo = mov.xml_autorizado or mov.xml_nfe
    if not conteudo:
        raise HTTPException(404, "Documento sem XML de NF-e")
    return Response(conteudo, media_type="application/xml",
                    headers={"Content-Disposition": f'attachment; filename="{mov.chave_acesso}-nfe.xml"'})
