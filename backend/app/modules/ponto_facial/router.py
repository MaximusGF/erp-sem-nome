"""Ponto facial (claude-2) — API em /api/folha/ponto-facial (piloto, ligado por PONTO_FACIAL_ATIVO)."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.database import get_db
from app.common import RegraNegocio
from app.limite_login import ip_cliente
from app.modules.ponto_facial import jornada, service as svc, totem as tot
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/folha/ponto-facial", tags=["Ponto facial (piloto)"])


class DesafioIn(BaseModel):
    finalidade: Literal["CADASTRO", "MARCACAO"]


class CapturaIn(BaseModel):
    nonce: str = Field(max_length=64)
    quadros: list[str] = Field(min_length=3, max_length=12)  # fotos JPEG em base64 (~3 s de câmera)
    tipo_batida: Literal["ENTRADA", "SAIDA_ALMOCO", "VOLTA_ALMOCO", "SAIDA"] | None = None  # vazio: a próxima do dia

    @field_validator("quadros")
    @classmethod
    def _tamanho(cls, v):
        if any(len(q) > 350_000 for q in v):
            raise ValueError("cada foto deve ter até 250 KB")
        return v


class CadastroIn(CapturaIn):
    aceite_termo: bool = False


class RevogarIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=300)
    liberar_recadastro: bool = True


def _extra(request: Request) -> dict:
    return {"ip": ip_cliente(request), "aparelho": request.headers.get("user-agent", "")}


def _captura(dados: CapturaIn):
    return dados


@router.get("/meu")
def meu(ctx: Contexto = Depends(perm("RH_PORTAL", "consultar")), db: Session = Depends(get_db)):
    return svc.meu_estado(db, ctx)


@router.post("/desafios", status_code=201)
def desafio(dados: DesafioIn, ctx: Contexto = Depends(perm("RH_PORTAL", "incluir")), db: Session = Depends(get_db)):
    r = svc.emitir_desafio(db, ctx, dados.finalidade)
    db.commit()
    return r


@router.post("/cadastro")
def cadastrar(dados: CadastroIn, request: Request, ctx: Contexto = Depends(perm("RH_PORTAL", "incluir")),
              db: Session = Depends(get_db)):
    r = svc.cadastrar(db, ctx, _captura(dados), _extra(request))
    db.commit()  # tentativas recusadas também ficam gravadas
    return r


@router.post("/marcar")
def marcar(dados: CapturaIn, request: Request, ctx: Contexto = Depends(perm("RH_PORTAL", "incluir")),
           db: Session = Depends(get_db)):
    r = svc.marcar(db, ctx, _captura(dados), _extra(request))
    db.commit()
    return r


class PedidoExclusaoIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=300)


@router.post("/meu/pedir-exclusao")
def pedir_exclusao(dados: PedidoExclusaoIn, ctx: Contexto = Depends(perm("RH_PORTAL", "incluir")),
                   db: Session = Depends(get_db)):
    """O colaborador não exclui a própria biometria: pede ao RH (LGPD art. 18), que exclui em Cadastros."""
    svc.pedir_exclusao(db, ctx, dados.motivo)
    db.commit()
    return {"ok": True, "mensagem": "Pedido enviado ao RH."}


# ---- jornada: área do gestor, tempo de almoço e indicadores ---------------------------------------------------------

class RegraIn(BaseModel):
    departamento_id: int | None = None
    cargo_id: int | None = None
    minutos: int = Field(ge=10, le=240)
    motivo: str = Field(min_length=5, max_length=500)


class DecisaoRegraIn(BaseModel):
    aprovar: bool
    parecer: str = Field(min_length=5, max_length=500)


@router.get("/opcoes")
def opcoes(ctx: Contexto = Depends(perm("RH_PORTAL", "consultar")), db: Session = Depends(get_db)):
    from sqlalchemy import select
    from app.modules.folha.models import Cargo, Departamento
    return {"departamentos": [{"id": d.id, "descricao": d.descricao} for d in
                              db.scalars(select(Departamento).order_by(Departamento.descricao))],
            "cargos": [{"id": c.id, "descricao": c.descricao} for c in
                       db.scalars(select(Cargo).order_by(Cargo.descricao))]}


@router.get("/minha-area")
def minha_area(ctx: Contexto = Depends(perm("RH_PORTAL", "consultar")), db: Session = Depends(get_db)):
    return jornada.minha_area(db, ctx)


@router.get("/regras")
def regras(ctx: Contexto = Depends(perm("RH_PORTAL", "consultar")), db: Session = Depends(get_db)):
    return jornada.regras(db, ctx)


@router.post("/regras", status_code=201)
def propor_regra(dados: RegraIn, ctx: Contexto = Depends(perm("RH_PORTAL", "consultar")),
                 db: Session = Depends(get_db)):
    r = jornada.propor_regra(db, ctx, dados.departamento_id, dados.cargo_id, dados.minutos, dados.motivo)
    db.commit()
    return jornada._rotulos_regra(db, r)


@router.post("/regras/{id}/decidir")
def decidir_regra(id: int, dados: DecisaoRegraIn, ctx: Contexto = Depends(perm("RH_PONTO", "aprovar")),
                  db: Session = Depends(get_db)):
    r = jornada.decidir_regra(db, ctx, id, dados.aprovar, dados.parecer)
    db.commit()
    return jornada._rotulos_regra(db, r)


@router.get("/indicadores")
def indicadores(de: date | None = None, ate: date | None = None,
                ctx: Contexto = Depends(perm("RH_PONTO", "consultar")), db: Session = Depends(get_db)):
    ate = ate or date.today()
    return jornada.indicadores(db, list(ctx.filiais_ids or []), de or ate.replace(day=1), ate)


@router.get("/jornada")  # claude-2 — jornada por colaborador: atrasos, horas a mais, limite e banco de horas (prévia)
def jornada_colaboradores(de: date | None = None, ate: date | None = None, departamento_id: int | None = None,
                          ctx: Contexto = Depends(perm("RH_PONTO", "consultar")), db: Session = Depends(get_db)):
    from app.modules.folha.models import Departamento
    from app.modules.ponto_facial import apuracao
    ate = ate or date.today()
    de = de or ate.replace(day=1)
    if ate < de or (ate - de).days > 62:
        raise HTTPException(422, "Escolha um período de até 2 meses")
    out = []
    for f in jornada._funcionarios(db, list(ctx.filiais_ids or []), [departamento_id] if departamento_id else None):
        p = apuracao.periodo(db, f, de, ate)
        dep = db.get(Departamento, f.departamento_id) if f.departamento_id else None
        out.append({"funcionario_id": f.id, "nome": f.nome, "matricula": f.matricula, "cargo": jornada.cargo(db, f),
                    "departamento": dep.descricao if dep else None, **{k: v for k, v in p.items() if k != "dias"},
                    "dias": [{**x, "data": x["data"].isoformat()} for x in p["dias"][-31:]]})
    return sorted(out, key=lambda x: (x["sem_jornada"], -x["atraso"], -x["acima_limite"], x["nome"]))


@router.get("/biometrias")
def biometrias(ctx: Contexto = Depends(perm("RH_PONTO", "consultar")), db: Session = Depends(get_db)):
    return svc.biometrias(db, ctx)


@router.post("/biometrias/{id}/revogar")
def revogar(id: int, dados: RevogarIn, ctx: Contexto = Depends(perm("RH_PONTO", "aprovar")),
            db: Session = Depends(get_db)):
    svc.revogar(db, ctx, id, dados.motivo, dados.liberar_recadastro)
    db.commit()
    return {"ok": True}


@router.get("/tentativas")
def tentativas(funcionario_id: int | None = None, ctx: Contexto = Depends(perm("RH_PONTO", "consultar")),
               db: Session = Depends(get_db)):
    return svc.tentativas(db, ctx, funcionario_id)


@router.get("/tentativas/{id}/foto")
def foto(id: int, ctx: Contexto = Depends(perm("RH_PONTO", "consultar")), db: Session = Depends(get_db)):
    return Response(svc.foto_da_tentativa(db, ctx, id), media_type="image/jpeg",
                    headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


# ---- tablet da empresa (sem login de pessoa: só o código do tablet) ---------------------------------------------------

class TotemIn(BaseModel):
    nome: str = Field(min_length=2, max_length=60)
    filial_id: int


def _tablet(x_totem_token: str | None = Header(default=None), db: Session = Depends(get_db)):
    t = tot.do_codigo(db, x_totem_token)
    if t is None:
        raise HTTPException(401, "Tablet não autorizado: peça ao RH o código deste tablet")
    from app.modules.modulos_empresa import service as modulos  # claude-2 — RH desligado na filial: o tablet não bate ponto
    if not modulos.ativo(db, t.filial_id, "RH"):  # claude-2
        raise HTTPException(403, "O ponto não está em uso nesta empresa: o módulo Pessoas está desligado")  # claude-2
    return t


@router.get("/totem/estado")
def totem_estado(t=Depends(_tablet), db: Session = Depends(get_db)):
    return tot.estado(db, t)


@router.post("/totem/desafio", status_code=201)
def totem_desafio(t=Depends(_tablet), db: Session = Depends(get_db)):
    r = tot.desafio(db, t)
    db.commit()
    return r


@router.post("/totem/marcar")
def totem_marcar(dados: CapturaIn, request: Request, t=Depends(_tablet), db: Session = Depends(get_db)):
    r = tot.marcar(db, t, _captura(dados), _extra(request))
    db.commit()  # tentativas recusadas também ficam gravadas (com a miniatura de quem tentou)
    return r


@router.get("/totens")
def totens(ctx: Contexto = Depends(perm("RH_PONTO", "consultar")), db: Session = Depends(get_db)):
    return tot.listar(db, ctx)


@router.post("/totens", status_code=201)
def criar_totem(dados: TotemIn, ctx: Contexto = Depends(perm("RH_PONTO", "aprovar")), db: Session = Depends(get_db)):
    t, codigo = tot.criar(db, ctx, dados.nome, dados.filial_id)
    db.commit()
    return {**tot._out(t), "codigo": codigo,
            "aviso": "Copie o código agora: ele não aparece de novo. Abra /totem no tablet e cole o código."}


# claude-2 — o tablet pede autorização (público, limitado); o RH recebe o aviso, confere o número e aprova
class PedidoTabletIn(BaseModel):
    token_hash: str = Field(min_length=64, max_length=64)


class DecisaoPedidoIn(BaseModel):
    aprovar: bool
    numero: str = Field(min_length=6, max_length=6)
    nome: str | None = Field(default=None, max_length=60)
    filial_id: int | None = None


@router.post("/totem/pedido", status_code=201)
def totem_pedir(dados: PedidoTabletIn, request: Request, db: Session = Depends(get_db)):
    try:
        p = tot.pedir(db, dados.token_hash, ip_cliente(request), request.headers.get("user-agent", ""))
    except RegraNegocio as e:
        raise HTTPException(422, str(e))
    db.commit()
    return {"numero": p.numero, "expira_em": p.expira_em}


@router.get("/totem/pedido/{numero}")
def totem_pedido(numero: str, h: str, db: Session = Depends(get_db)):
    try:
        return tot.situacao_pedido(db, numero, h)
    except RegraNegocio as e:
        raise HTTPException(404, str(e))


@router.get("/totens/pedidos")
def pedidos_tablet(ctx: Contexto = Depends(perm("RH_PONTO", "consultar")), db: Session = Depends(get_db)):
    return tot.pedidos_pendentes(db)


@router.post("/totens/pedidos/{id}/decidir")
def decidir_pedido_tablet(id: int, dados: DecisaoPedidoIn, ctx: Contexto = Depends(perm("RH_PONTO", "aprovar")), db: Session = Depends(get_db)):
    try:
        p = tot.decidir_pedido(db, ctx, id, dados.aprovar, dados.numero, dados.nome, dados.filial_id)
    except RegraNegocio as e:
        raise HTTPException(422, str(e))
    db.commit()
    return {"status": p.status, "totem_id": p.totem_id}


@router.delete("/totens/{id}")  # claude-2 — excluir tablet
def excluir_totem(id: int, ctx: Contexto = Depends(perm("RH_PONTO", "aprovar")), db: Session = Depends(get_db)):
    try:
        r = tot.excluir(db, ctx, id)
    except RegraNegocio as e:
        db.rollback()
        raise HTTPException(422, str(e))
    db.commit()
    return {"ok": True, "resultado": r}


@router.post("/totens/{id}/desativar")
def desativar_totem(id: int, ctx: Contexto = Depends(perm("RH_PONTO", "aprovar")), db: Session = Depends(get_db)):
    tot.desativar(db, ctx, id)
    db.commit()
    return {"ok": True}


# ---- cadastro presencial pelo RH ------------------------------------------------------------------------------------

class CadastroRhIn(CadastroIn):
    funcionario_id: int


class DesafioRhIn(BaseModel):
    funcionario_id: int


@router.get("/termo")
def termo(ctx: Contexto = Depends(perm("RH_PONTO", "consultar"))):
    """O termo de uso da biometria, para o RH mostrar ao colaborador no cadastro presencial."""
    return {"termo": svc.TERMO, "versao": svc.TERMO_VERSAO}


@router.get("/colaboradores")
def colaboradores(busca: str | None = None, ctx: Contexto = Depends(perm("RH_PONTO", "consultar")),
                  db: Session = Depends(get_db)):
    return svc.colaboradores(db, ctx, busca)


@router.post("/biometrias/desafio", status_code=201)
def desafio_rh(dados: DesafioRhIn, ctx: Contexto = Depends(perm("RH_PONTO", "incluir")), db: Session = Depends(get_db)):
    r = svc.desafio_do_rh(db, ctx, dados.funcionario_id)
    db.commit()
    return r


@router.post("/biometrias/cadastrar")
def cadastrar_rh(dados: CadastroRhIn, request: Request, ctx: Contexto = Depends(perm("RH_PONTO", "incluir")),
                 db: Session = Depends(get_db)):
    r = svc.cadastrar_pelo_rh(db, ctx, dados.funcionario_id, _captura(dados), _extra(request))
    db.commit()
    return r
