"""claude-2 — Módulos em uso por empresa (filial).

Como nos ERPs de mercado (TOTVS contrata por módulo; Odoo e Tryton ligam dois módulos por um "módulo ponte" que só
existe quando os dois estão instalados), cada empresa usa só os módulos de que precisa e nenhum módulo trava outro:

- Base sempre ligada: empresas e filiais, cadastros, usuários e acessos, aprovações, documentos, LGPD, integrações.
- Os 12 módulos de negócio (MODULOS) ligam e desligam por filial. Com um módulo desligado:
  * as telas dele somem do menu e a API recusa gravar nele naquela filial (consultar o que já existe continua valendo);
  * os outros módulos seguem funcionando e só deixam de gerar efeitos nele (as "pontes" de PONTES não rodam).
- Exemplos: FINANCEIRO desligado, nota, compra, serviço, contrato e folha não geram contas a pagar/receber; ESTOQUE
  desligado, nada entra nem sai do saldo; CONTABILIDADE desligada, ninguém gera lançamento automático (o que é da
  própria contabilidade e o estorno do que já existe continuam valendo); RH desligado, o financeiro e a contabilidade
  funcionam sozinhos, sem folha nem ponto.

Sem registro, o módulo vale como LIGADO (nada muda para quem já usa). Ligar depois começa naquela data: o que foi feito
com o módulo desligado não é refeito; o saldo inicial de estoque e os títulos em aberto entram pelas telas de sempre
(ajuste de inventário, contas a pagar/receber, central de importações). O cancelamento desfaz só o que foi gravado.
"""
from __future__ import annotations

from datetime import date
from typing import NamedTuple

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, String, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, Timestamped, get_db
from app.modules.seguranca.service import Contexto, get_ctx, perm

class Modulo(NamedTuple):
    nome: str
    efeito: str  # o que acontece quando está desligado
    prefixos: tuple[str, ...]  # prefixos dos recursos de permissão (CRM_..., FIN_...) que pertencem ao módulo
    recursos: tuple[str, ...] = ()  # recursos avulsos de prefixo compartilhado (MOV_VENDA, PTL_CLIENTE...)


MODULOS: dict[str, Modulo] = {
    "COMERCIAL": Modulo("Comercial e vendas", "Funil, orçamentos, pedidos e notas de venda, portal do cliente. "
                        "Desligado: as telas de venda somem e nenhum outro módulo cria pedido ou comissão.",
                        ("CML", "COM", "CRM"), ("MOV_VENDA", "PTL_CLIENTE", "PTL_PAGAMENTOS")),
    "SERVICOS": Modulo("Serviços e contratos", "Chamados, ordens de serviço, garantia e contratos. Desligado: a venda "
                       "não abre ordem de serviço de montagem e o portal não abre chamado.", ("SRV", "CTR", "JUR")),
    "COMPRAS": Modulo("Compras", "Requisição, cotação, pedido e recebimento. Desligado: estoque, manutenção, produção e "
                      "projetos não geram requisição de compra.", ("CMP",), ("MOV_COMPRA", "PTL_FORNECEDOR")),
    "ESTOQUE": Modulo("Estoque e logística", "Saldo, entradas e saídas, inventário, armazém e transporte. Desligado: as "
                      "notas e os outros módulos não mexem no saldo e nada trava por falta de estoque.",
                      ("EST", "LOG"), ("MOV_ESTOQUE",)),
    "PRODUCAO": Modulo("Produção e qualidade", "Ordens de produção, qualidade e manutenção. Desligado: nenhum outro "
                       "módulo abre ordem de produção ou inspeção.", ("PRD", "QUA", "MAN")),
    "PROJETOS": Modulo("Projetos e obras", "Projetos, obras e engenharia. Desligado: a venda e os contratos seguem sem "
                       "abrir projeto.", ("PRJ", "ENG")),
    "EXPANSAO": Modulo("Marketing, showroom e inovação", "Eventos, showroom, PLM e melhoria contínua. Desligado: as "
                       "telas somem; os outros módulos não dependem dele.", ("EXP",)),
    "FINANCEIRO": Modulo("Financeiro", "Contas a pagar e a receber, bancos, cobrança e tesouraria. Desligado: notas, "
                         "compras, serviços, contratos e folha não geram títulos; a nota de venda não pede condição de "
                         "pagamento.", ("FIN", "BAN", "COB", "TES")),
    "CONTABIL": Modulo("Contabilidade", "Lançamentos, controladoria e patrimônio. Desligada: os outros módulos não geram "
                       "lançamentos automáticos nem exigem parâmetros contábeis.", ("CTB", "CTL", "PAT")),
    "FISCAL": Modulo("Fiscal", "Nota fiscal eletrônica, apuração e obrigações. Desligado: os pedidos e notas internas "
                     "seguem sem transmissão à SEFAZ e sem apuração de impostos.", ("FIS",)),
    "RH": Modulo("Pessoas (RH e ponto)", "Funcionários, ponto, folha e desenvolvimento. Desligado: financeiro e "
                 "contabilidade funcionam sozinhos; a folha não gera títulos nem lançamentos e o tablet não bate ponto.",
                 ("RH",)),
    "BI": Modulo("Análise e BI", "Painéis, cubos e indicadores. Desligado: as telas de análise somem; nada depende dele.",
                 ("BI", "CUBOS")),
    "TI": Modulo("Engenharia de Sistemas", "Portal de demandas, triagem, backlog, sprints, qualidade, releases, base de "  # claude-2
                 "conhecimento do setor de sistemas. "
                 "Desligado: as telas somem; nenhum outro módulo depende dele.", ("TIP",)),  # claude-2 — 03/12/2026
}
_POR_RECURSO = {r: m for m, d in MODULOS.items() for r in d.recursos}
_POR_PREFIXO = {p: m for m, d in MODULOS.items() for p in d.prefixos}
# notas de venda e de compra: do Comercial/Compras e também do Fiscal, que emite sozinho quando é o único ligado
COMPARTILHADOS: dict[str, tuple[str, ...]] = {"MOV_VENDA": ("COMERCIAL", "FISCAL"), "MOV_COMPRA": ("COMPRAS", "FISCAL")}
# recursos de prefixo de módulo que são cadastro da base (outros módulos precisam deles com o módulo desligado)
BASE_RECURSOS = frozenset({"EST_LOCAIS"})
# pacote Python (app.modules.<pacote>) → módulo de negócio; os que não estão aqui são da base
PACOTES = {
    "comercial": "COMERCIAL", "formalizacao": "COMERCIAL", "portal_cliente": "COMERCIAL",
    "servicos": "SERVICOS", "contratos": "SERVICOS", "compras": "COMPRAS", "portal_fornecedor": "COMPRAS",
    "estoque": "ESTOQUE", "logistica": "ESTOQUE", "producao": "PRODUCAO", "qualidade": "PRODUCAO",
    "manutencao": "PRODUCAO", "projetos": "PROJETOS", "engenharia": "PROJETOS", "expansao": "EXPANSAO",
    "financeiro": "FINANCEIRO", "financeiro_gestao": "FINANCEIRO", "bancario": "FINANCEIRO", "cobranca": "FINANCEIRO",
    "tesouraria": "FINANCEIRO", "fluxo_diario": "FINANCEIRO", "contabil": "CONTABIL", "controladoria": "CONTABIL",
    "patrimonio": "CONTABIL", "fiscal": "FISCAL", "folha": "RH", "ponto_facial": "RH", "desenvolvimento": "RH",
    "bi": "BI", "inteligencia": "BI",
    "ti_projetos": "TI",  # claude-2 — 03/12/2026
    "rastreio": "COMERCIAL",  # claude-2 — 11/12/2026: rastreio do pedido e pós-venda
}

# o que a própria contabilidade faz vale mesmo com ela desligada na filial (é uma ação explícita de quem a usa)
ORIGENS_DA_CONTABILIDADE = {"MANUAL", "APURACAO", "RATEIO", "LOTE", "COMPETENCIA", "IMPORTACAO", "CONTRATO_RECEITA"}
_CACHE = "modulos_empresa"


class ModuloFilial(Timestamped, Base):
    __tablename__ = "cfg_modulos_filial"
    __table_args__ = (UniqueConstraint("filial_id", "modulo"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    modulo: Mapped[str] = mapped_column(String(12))  # ESTOQUE | FINANCEIRO | CONTABIL
    ativo: Mapped[bool] = mapped_column(default=True)
    desde: Mapped[date | None]  # quando passou ao estado atual
    motivo: Mapped[str | None] = mapped_column(String(300))
    alterado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


# ---- consulta (usada pelos outros módulos) ------------------------------------------------------------------------

def ativo(db: Session, filial_id: int | None, modulo: str) -> bool:
    """O módulo está em uso na filial? Sem filial ou sem registro: sim."""
    if filial_id is None:
        return True
    cache = db.info.setdefault(_CACHE, {})
    k = (filial_id, modulo)
    if k not in cache:
        r = db.scalar(select(ModuloFilial.ativo).where(ModuloFilial.filial_id == filial_id, ModuloFilial.modulo == modulo))
        cache[k] = True if r is None else bool(r)
    return cache[k]


def estoque_ativo_no_local(db: Session, local_id: int | None) -> bool:
    if local_id is None:
        return True
    from app.modules.estoque.models import LocalEstoque
    local = db.get(LocalEstoque, local_id)
    return ativo(db, local.filial_id if local else None, "ESTOQUE")


def ativo_na_coligada(db: Session, coligada_id: int | None, modulo: str) -> bool:
    """Para registros da coligada (sem filial): vale se alguma filial dela usa o módulo."""
    if coligada_id is None:
        return True
    from app.modules.core.models import Filial
    filiais = list(db.scalars(select(Filial.id).where(Filial.coligada_id == coligada_id)))
    return not filiais or any(ativo(db, f, modulo) for f in filiais)


def contabil_ativo(db: Session, filial_id: int | None = None, coligada_id: int | None = None) -> bool:
    """Por filial; um lançamento só da coligada (sem filial) vale se alguma filial dela usa a contabilidade."""
    if filial_id is not None:
        return ativo(db, filial_id, "CONTABIL")
    return ativo_na_coligada(db, coligada_id, "CONTABIL")


def exigir(db: Session, filial_id: int | None, modulo: str, para: str = "") -> None:
    """Ação pedida explicitamente num módulo desligado: recusa com orientação (a automática só pula)."""
    if not ativo(db, filial_id, modulo):
        raise RegraNegocio(f"O módulo {MODULOS[modulo].nome} não está em uso nesta empresa"
                           + (f" (não dá para {para})" if para else "")
                           + ". Quem administra as filiais pode ligá-lo em Sistema › Módulos em uso.")


def modulo_do_pacote(nome: str) -> str | None:
    """'app.modules.servicos.reacoes' → 'SERVICOS' (None = base)."""
    partes = nome.split(".")
    return PACOTES.get(partes[2]) if len(partes) > 2 and partes[:2] == ["app", "modules"] else None


def ativo_no_evento(db: Session, envelope: dict, modulo: str) -> bool:
    """Evento do outbox: pela filial dele (branch_id) ou, sem filial, pela coligada (company_id)."""
    if envelope.get("branch_id"):
        return ativo(db, int(envelope["branch_id"]), modulo)
    return ativo_na_coligada(db, envelope.get("company_id"), modulo)


def lancamento_permitido(db: Session, origem: str, filial_id: int | None, coligada_id: int | None) -> bool:
    return origem in ORIGENS_DA_CONTABILIDADE or contabil_ativo(db, filial_id, coligada_id)


# ---- pontes: o efeito de um módulo em outro só existe com os dois ligados -----------------------------------------
# Como os módulos-ponte do Odoo (sale_stock, hr_expense...): a ligação fica no ponto central do módulo de DESTINO
# (gerar títulos, entrada/saída de estoque, lançamento contábil, abrir requisição...), que confere se ele está em uso
# na filial; quem chama segue igual e só não recebe o efeito. A lista abaixo documenta cada ponte para a tela.

PONTES: list[dict] = [
    {"origem": "COMERCIAL", "destino": "FINANCEIRO", "efeito": "Nota de venda gera contas a receber"},
    {"origem": "COMERCIAL", "destino": "ESTOQUE", "efeito": "Nota de venda baixa o estoque; reserva separa produto"},
    {"origem": "COMPRAS", "destino": "FINANCEIRO", "efeito": "Nota de compra gera contas a pagar"},
    {"origem": "COMPRAS", "destino": "ESTOQUE", "efeito": "Recebimento dá entrada no estoque"},
    {"origem": "SERVICOS", "destino": "FINANCEIRO", "efeito": "Ordem de serviço e contrato geram contas a receber"},
    {"origem": "SERVICOS", "destino": "ESTOQUE", "efeito": "Peças usadas na ordem de serviço saem do estoque"},
    {"origem": "RH", "destino": "FINANCEIRO", "efeito": "Folha fechada gera contas a pagar (salários e encargos)"},
    {"origem": "RH", "destino": "CONTABIL", "efeito": "Folha fechada gera lançamentos contábeis"},
    {"origem": "FINANCEIRO", "destino": "CONTABIL", "efeito": "Títulos e baixas geram lançamentos contábeis"},
    {"origem": "ESTOQUE", "destino": "CONTABIL", "efeito": "Movimentos de estoque geram lançamentos de custo"},
    {"origem": "ESTOQUE", "destino": "COMPRAS", "efeito": "Reposição automática abre requisição de compra"},
    {"origem": "PRODUCAO", "destino": "ESTOQUE", "efeito": "Ordem de produção consome insumos e dá entrada no produto"},
    {"origem": "FISCAL", "destino": "FINANCEIRO", "efeito": "NFS-e e CT-e geram contas a receber; retenções geram guias"},
    {"origem": "SERVICOS", "destino": "FISCAL", "efeito": "Faturamento da ordem de serviço emite a NFS-e (sem fiscal, sai recibo)"},
    {"origem": "SERVICOS", "destino": "COMPRAS", "efeito": "Falta de peças da ordem de serviço abre requisição de compra"},
    {"origem": "COMERCIAL", "destino": "SERVICOS", "efeito": "Garantia da venda e chamados abertos pelo portal do cliente"},
    {"origem": "COMERCIAL", "destino": "PROJETOS", "efeito": "Formalização liberada abre o contrato de engenharia"},
    {"origem": "COMERCIAL", "destino": "COMPRAS", "efeito": "Formalização emite o pedido ao fornecedor"},
    {"origem": "COMERCIAL", "destino": "FISCAL", "efeito": "Nota de venda gera a NF-e e calcula os impostos"},
    {"origem": "COMPRAS", "destino": "PROJETOS", "efeito": "Pedido ao fornecedor reprogramado atualiza o cronograma da obra"},
    {"origem": "PRODUCAO", "destino": "COMPRAS", "efeito": "Planejamento (MRP) e manutenção abrem requisição de compra"},
    {"origem": "PROJETOS", "destino": "COMPRAS", "efeito": "Obra abre requisição de compra"},
    {"origem": "EXPANSAO", "destino": "COMERCIAL", "efeito": "Lead qualificado e visita ao showroom viram lead e oportunidade"},
    {"origem": "EXPANSAO", "destino": "PRODUCAO", "efeito": "Mudança de engenharia (ECO) gera nova ficha técnica; amostra avariada abre não conformidade"},
    {"origem": "ESTOQUE", "destino": "FINANCEIRO", "efeito": "Frete (CT-e) aprovado gera conta a pagar; ressarcimento gera conta a receber"},
    {"origem": "CONTABIL", "destino": "FINANCEIRO", "efeito": "Compra, venda e seguro de bens do patrimônio geram títulos"},
    {"origem": "RH", "destino": "SERVICOS", "efeito": "Exames de SST liberam técnicos para ordens de serviço, produção e obras"},
]


def ponte_ativa(db: Session, filial_id: int | None, origem: str, destino: str) -> bool:
    """A ponte origem→destino roda nesta filial? Só com os dois módulos ligados."""
    return ativo(db, filial_id, origem) and ativo(db, filial_id, destino)


# ---- trava da API: não se grava num módulo desligado ----------------------------------------------------------------

def modulo_do_recurso(recurso: str) -> str | None:
    """Módulo de negócio a que pertence o recurso de permissão (None = base, sempre ligada)."""
    if recurso in BASE_RECURSOS:
        return None
    return _POR_RECURSO.get(recurso) or _POR_PREFIXO.get(recurso.split("_", 1)[0])


def exigir_em_uso(db: Session, filial, recurso: str, acao: str) -> None:
    """Chamado por Contexto.exigir: consultar o que existe vale sempre; incluir, alterar, aprovar... só com o módulo
    ligado na filial de trabalho."""
    if acao == "consultar" or filial is None:
        return
    modulo = modulo_do_recurso(recurso)
    if modulo and recurso in COMPARTILHADOS and any(ativo(db, filial.id, m) for m in COMPARTILHADOS[recurso]):
        return  # nota de venda/compra: basta o módulo de origem OU o Fiscal ligado
    if modulo and not ativo(db, filial.id, modulo):
        nome = filial.nome_fantasia or filial.razao_social
        raise HTTPException(403, f"O módulo {MODULOS[modulo].nome} não está em uso em {nome}. "
                                 "Quem administra as filiais pode ligá-lo em Sistema › Módulos em uso.")


# ---- administração ------------------------------------------------------------------------------------------------

def _filiais(db: Session, ctx):
    from app.modules.core.models import Filial
    return list(db.scalars(select(Filial).where(Filial.id.in_(ctx.filiais_ids or [0])).order_by(Filial.id)))


def lista(db: Session, ctx) -> list[dict]:
    regs = {(r.filial_id, r.modulo): r for r in db.scalars(select(ModuloFilial).where(
        ModuloFilial.filial_id.in_(ctx.filiais_ids or [0])))}
    out = []
    for f in _filiais(db, ctx):
        mods = {}
        for m in MODULOS:
            r = regs.get((f.id, m))
            mods[m] = {"ativo": True if r is None else r.ativo, "desde": r.desde if r else None,
                       "motivo": r.motivo if r else None}
        out.append({"filial_id": f.id, "filial": f.nome_fantasia or f.razao_social, "cnpj": f.cnpj, "modulos": mods})
    return out


def _pendencias(db: Session, filial_id: int, modulo: str) -> str | None:
    """O que já existe no módulo que vai ser desligado (fica como está; só deixa de ser alimentado)."""
    if modulo == "FINANCEIRO":
        from app.modules.financeiro.models import Titulo
        from sqlalchemy import func
        n = db.scalar(select(func.count()).select_from(Titulo).where(Titulo.filial_id == filial_id,
                                                                      Titulo.status.in_(("ABERTO", "PARCIAL"))))
        return f"{n} conta(s) a pagar/receber em aberto continuam no financeiro" if n else None
    if modulo == "ESTOQUE":
        from app.modules.estoque.models import LocalEstoque, SaldoEstoque
        from sqlalchemy import func
        n = db.scalar(select(func.count()).select_from(SaldoEstoque).join(LocalEstoque, LocalEstoque.id == SaldoEstoque.local_id)
                      .where(LocalEstoque.filial_id == filial_id, SaldoEstoque.quantidade != 0))
        return f"{n} saldo(s) de estoque ficam congelados como estão" if n else None
    return None


def definir(db: Session, ctx, filial_id: int, modulo: str, ligar: bool, motivo: str) -> dict:
    if modulo not in MODULOS:
        raise RegraNegocio("Módulo desconhecido")
    if filial_id not in (ctx.filiais_ids or []):
        raise RegraNegocio("Filial fora do seu acesso")
    if len((motivo or "").strip()) < 5:
        raise RegraNegocio("Informe o motivo (ao menos 5 letras)")
    r = db.scalar(select(ModuloFilial).where(ModuloFilial.filial_id == filial_id, ModuloFilial.modulo == modulo))
    atual = True if r is None else r.ativo
    if atual == ligar:
        raise RegraNegocio(f"{MODULOS[modulo].nome} já está {'ligado' if ligar else 'desligado'} nesta filial")
    aviso = None if ligar else _pendencias(db, filial_id, modulo)
    if r is None:
        r = ModuloFilial(filial_id=filial_id, modulo=modulo)
        db.add(r)
    r.ativo, r.desde, r.motivo, r.alterado_por_id = ligar, date.today(), motivo.strip()[:300], ctx.usuario.id
    db.flush()
    db.info.pop(_CACHE, None)
    orientacao = {
        "ESTOQUE": "Informe o saldo inicial por Estoque › Inventário (ou Ajuste de inventário) antes das próximas notas.",
        "FINANCEIRO": "Lance as contas em aberto de hoje em Financeiro › Contas a pagar e Contas a receber.",
        "CONTABIL": "Confira os parâmetros e eventos de integração da contabilidade antes do próximo fechamento.",
        "RH": "Confira funcionários, jornadas e o registrador de ponto da filial antes da próxima batida.",
        "FISCAL": "Confira o certificado digital e as regras de tributação antes da próxima nota.",
    }.get(modulo, "O módulo passa a valer a partir de hoje; o que foi feito antes não é refeito.") if ligar else None
    return {"filial_id": filial_id, "modulo": modulo, "ativo": ligar, "desde": r.desde, "aviso": aviso,
            "orientacao": orientacao}


# ---- API ----------------------------------------------------------------------------------------------------------

router = APIRouter(prefix="/config/modulos", tags=["Módulos em uso"])


class ModuloIn(BaseModel):
    ativo: bool
    motivo: str = Field(min_length=5, max_length=300)


@router.get("")
def listar(ctx: Contexto = Depends(perm("CFG_FILIAIS", "consultar")), db: Session = Depends(get_db)):
    return {"modulos": {k: {"nome": d.nome, "efeito": d.efeito} for k, d in MODULOS.items()}, "pontes": PONTES,
            "filiais": lista(db, ctx)}


@router.get("/atual")
def da_filial_atual(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """Para as telas: o que a filial de trabalho usa (qualquer usuário)."""
    return {m: ativo(db, ctx.filial.id if ctx.filial else None, m) for m in MODULOS}


@router.get("/recursos")
def recursos_da_filial(ctx: Contexto = Depends(get_ctx), db: Session = Depends(get_db)):
    """Para o menu: módulos ligados na filial de trabalho e a que módulo pertence cada prefixo/recurso de permissão."""
    return {"ativos": {m: ativo(db, ctx.filial.id if ctx.filial else None, m) for m in MODULOS},
            "prefixos": _POR_PREFIXO, "recursos": _POR_RECURSO, "base": sorted(BASE_RECURSOS),
            "compartilhados": COMPARTILHADOS}


@router.put("/{filial_id}/{modulo}")
def alterar(filial_id: int, modulo: str, dados: ModuloIn, ctx: Contexto = Depends(perm("CFG_FILIAIS", "alterar")),
            db: Session = Depends(get_db)):
    try:
        r = definir(db, ctx, filial_id, modulo.upper(), dados.ativo, dados.motivo)
    except RegraNegocio as e:
        db.rollback()
        raise HTTPException(422, str(e))
    db.commit()
    return r
