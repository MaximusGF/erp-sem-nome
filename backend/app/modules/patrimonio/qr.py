"""Etiqueta QR da plaqueta, coleta do inventário por leitura e alerta de manutenção vencida (V10-SUP-04, claude-2).

O QR carrega `PAT:<plaqueta>`; a leitura (câmera do celular, no leitor da EST-01) manda o texto lido e o local onde o
bem está. A coleta reaproveita `gestao.registrar_coletas`: bem do inventário no local esperado = LOCALIZADO; em outro
local, de outra filial ou sem cadastro = divergência.
"""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.patrimonio import gestao
from app.modules.patrimonio.models import Bem
from app.modules.patrimonio.models_gestao import BemInfo, InventarioPatrimonial, ManutencaoBem
from app.modules.patrimonio.schemas_gestao import ColetaIn, ColetasIn
from app.modules.seguranca.service import Contexto, perm

PREFIXO = "PAT:"
router = APIRouter(prefix="/patrimonio", tags=["Patrimônio — etiqueta QR"])


def texto_qr(plaqueta: str) -> str:
    return f"{PREFIXO}{plaqueta}"


def ler_qr(texto: str) -> str:
    t = (texto or "").strip()
    plaqueta = t[len(PREFIXO):].strip() if t.upper().startswith(PREFIXO) else t
    if not plaqueta or len(plaqueta) > 20 or any(c in plaqueta for c in " \n\t:/"):
        raise RegraNegocio(f"Leitura inválida: '{t[:30]}' não é uma etiqueta de patrimônio (esperado {PREFIXO}<plaqueta>)")
    return plaqueta.upper()


class LeituraIn(BaseModel):
    qr: str = Field(min_length=1, max_length=60)
    local_fisico: str = Field(min_length=1, max_length=80)
    avariado: bool = False
    evidencia: str | None = Field(default=None, max_length=255)
    observacao: str | None = Field(default=None, max_length=255)


class LeiturasIn(BaseModel):
    leituras: list[LeituraIn] = Field(min_length=1)


@router.get("/bens/{id}/etiqueta")
def etiqueta(id: int, ctx: Contexto = Depends(perm("PAT_BENS", "consultar")), db: Session = Depends(get_db)):
    b = db.get(Bem, id)
    if b is None or b.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Bem não encontrado")
    return {"bem_id": b.id, "plaqueta": b.plaqueta, "descricao": b.descricao, "localizacao": b.localizacao,
            "qr_texto": texto_qr(b.plaqueta)}


@router.post("/inventarios/{id}/leituras")
def coletar_por_leitura(id: int, dados: LeiturasIn, ctx: Contexto = Depends(perm("PAT_INVENTARIO", "contar")),
                        db: Session = Depends(get_db)):
    inv = db.get(InventarioPatrimonial, id)
    if inv is None or inv.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Inventário não encontrado")
    coletas = [ColetaIn(tombo=ler_qr(x.qr), local_fisico=x.local_fisico, avariado=x.avariado, evidencia=x.evidencia,
                        observacao=(x.observacao or "leitura de QR")) for x in dados.leituras]
    gestao.registrar_coletas(db, inv, ColetasIn(coletas=coletas), ctx.usuario.id)
    db.commit()
    mapa = {i.tombo: i for i in inv.itens}
    return {"lidos": [{"tombo": c.tombo, "situacao": mapa[c.tombo].situacao, "observacao": mapa[c.tombo].observacao}
                      for c in coletas], "resumo": gestao.resumo_inventario(inv)}


# ---- alerta de manutenção sem retorno no prazo ---------------------------------------------------------------

def avisar_manutencoes_vencidas(db: Session) -> str:
    """Manutenção programada/em execução com a data vencida: avisa o responsável do bem (ou, sem usuário com o nome
    do responsável, quem tem acesso à manutenção do patrimônio, ou os administradores). Um aviso por manutenção e dia."""
    from app.modules.core.models import Filial, Usuario
    from app.modules.engenharia.regras import usuarios_com
    from app.modules.workflow.notificacoes import notificar
    hoje = date.today()
    n = 0
    for m in db.scalars(select(ManutencaoBem).where(ManutencaoBem.status.in_(("PROGRAMADA", "EM_EXECUCAO")),
                                                    ManutencaoBem.data_programada < hoje)):
        bem = db.get(Bem, m.bem_id)
        info = db.get(BemInfo, m.bem_id)
        dest = []
        if info and info.responsavel:
            dest = list(db.scalars(select(Usuario).where(Usuario.nome == info.responsavel, Usuario.ativo.is_(True))))
        if not dest:
            col = db.get(Filial, m.filial_id).coligada_id
            dest = usuarios_com(db, col, "PAT_MANUTENCAO", "consultar") or list(
                db.scalars(select(Usuario).where(Usuario.admin.is_(True), Usuario.ativo.is_(True))))
        dias = (hoje - m.data_programada).days
        for u in dest:
            if notificar(db, u.id, "PATRIMONIO", "Manutenção do bem sem retorno",
                         f"Bem {bem.plaqueta} — {bem.descricao}: manutenção {m.tipo.lower()} nº {m.numero} vencida há "
                         f"{dias} dia(s) (prevista para {m.data_programada:%d/%m/%Y}) e ainda {m.status.lower().replace('_', ' ')}.",
                         link="/patrimonio/manutencoes", chave=f"pat-manut-vencida:{m.id}:{hoje}"):
                n += 1
    return f"manutenções vencidas: {n} aviso(s)"
