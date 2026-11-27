"""V10 pacote C3 — consultas novas do módulo de expansão (/api/expansao/...): medição da melhoria, vitrine da peça,
funil da campanha, QR, agenda do consultor. Incluído no router principal antes das rotas genéricas."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.expansao import c3, motor
from app.modules.expansao.motor import RegistroExpansao
from app.modules.seguranca.service import Contexto, get_ctx

router = APIRouter()


def _reg(db: Session, ctx: Contexto, tipo: str, id: int, acao: str = "consultar") -> RegistroExpansao:
    e = motor.entidade(tipo)
    ctx.exigir(e.dominio, acao)
    r = db.get(RegistroExpansao, id)
    if r is None or r.tipo != tipo or r.coligada_id != ctx.coligada.id or (e.por_filial and r.filial_id not in ctx.filiais_ids):
        raise HTTPException(404, "Registro não encontrado")
    return r


@router.get("/melhoria/{id}/medicao")
def medicao_melhoria(id: int, data_avaliacao: str | None = None, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """V10-BI-04: baseline observado (30 dias antes da implantação) e valor observado depois, lidos do indicador do BI."""
    return c3.medicao_melhoria(db, ctx, _reg(db, ctx, "melhoria", id), data_avaliacao)


@router.get("/agenda_showroom/agenda")
def agenda_showroom(consultor_id: int | None = None, dia: str | None = None, minhas: bool = False,
                    ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """AUT-037: agenda por consultor/dia; o visitante só aparece para o consultor da visita e para quem aprova no showroom."""
    ctx.exigir(motor.entidade("agenda_showroom").dominio, "consultar")
    return c3.agenda_do_consultor(db, ctx, consultor_id, dia, minhas)


@router.get("/peca_showroom/{id}/vitrine")
def vitrine(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """AUT-038: consulta única para o tablet (produto, variantes, preço vigente, disponível a prometer e amostras)."""
    return c3.vitrine_peca(db, ctx, _reg(db, ctx, "peca_showroom", id))


@router.get("/amostra/{id}/custodia")
def custodia(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """AUT-039: o que o QR da amostra abre (empréstimo aberto e ações emprestar/receber)."""
    return c3.custodia_amostra(db, ctx, _reg(db, ctx, "amostra", id))


@router.get("/{tipo}/{id}/qr")
def qr(tipo: str, id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """AUT-038/039/043: QR imprimível da peça, da amostra ou do protótipo; abre a ficha do registro no sistema."""
    if tipo not in c3.QR_TIPOS:
        raise HTTPException(404, "Este tipo não tem QR")
    r = _reg(db, ctx, tipo, id)
    caminho = c3.caminho_qr(tipo, r.id)
    return {"tipo": tipo, "id": r.id, "numero": r.numero, "titulo": r.titulo, "caminho": caminho, "svg": c3.qr_svg(caminho)}


@router.get("/analise_campanha/funil")
def funil(campanha_id: int, inicio: str | None = None, fim: str | None = None, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """AUT-040: funil real da campanha (leads, oportunidades, vendas, faturamento e margem com permissão)."""
    from datetime import date
    ctx.exigir(motor.entidade("analise_campanha").dominio, "consultar")
    return c3.funil_campanha(db, ctx, campanha_id, date.fromisoformat(inicio) if inicio else None, date.fromisoformat(fim) if fim else None)


@router.post("/analise_campanha/{id}/preencher")
def preencher(id: int, ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    r = _reg(db, ctx, "analise_campanha", id, "alterar")
    f = c3.preencher_analise(db, ctx, r)
    db.commit()
    return {"id": r.id, "dados": r.dados, "funil": f}
