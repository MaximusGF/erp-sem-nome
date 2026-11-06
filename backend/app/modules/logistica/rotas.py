"""Transportadoras e rotas: cadastro e as funções que o estoque chama (expedição, transferência e trânsito).

Sem commit; a rota HTTP confirma. Interface para outros módulos:

- `rota_valida(db, coligada_id, rota_id, filial_origem_id, filial_destino_id=None, uf_destino=None)`: rota ativa da
  coligada que sai da filial e chega ao destino informado; 422 caso contrário.
- `transportadora_da_rota(db, rota, transportadora_id)`: a transportadora efetiva (a da rota quando nada é
  informado; outra diferente da rota é recusada) já conferida.
- `validar_transportadora(db, coligada_id, parceiro_id, data)`: com cadastro logístico, exige ativa e seguro em dia.
- `previsao(db, rota, data_saida)`: data prevista de chegada pelos dias úteis da filial de origem.
"""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.core.models import Filial
from app.modules.logistica import service as logistica
from app.modules.logistica.models_rotas import MODAIS, Rota, TransportadoraLogistica, opera_modal


def salvar_transportadora(db: Session, coligada_id: int, dados, t: TransportadoraLogistica | None = None):
    logistica._parceiro(db, dados.parceiro_id, coligada_id)
    modais = [m.strip().upper() for m in (dados.modais or "RODOVIARIO").split(",") if m.strip()]
    if not modais or any(m not in MODAIS for m in modais):
        raise RegraNegocio(f"Modal inválido: use {', '.join(MODAIS)}")
    if "RODOVIARIO" in modais and not (dados.rntrc or "").strip():
        raise RegraNegocio("Transporte rodoviário de carga exige o RNTRC da ANTT")
    if dados.apolice_seguro and not dados.validade_seguro:
        raise RegraNegocio("Informe a validade da apólice de seguro")
    dup = db.scalar(select(TransportadoraLogistica.id).where(
        TransportadoraLogistica.coligada_id == coligada_id, TransportadoraLogistica.parceiro_id == dados.parceiro_id))
    if dup and (t is None or dup != t.id):
        raise RegraNegocio("Transportadora já cadastrada na logística desta coligada")
    if t is None:
        t = TransportadoraLogistica(coligada_id=coligada_id)
        db.add(t)
    t.parceiro_id, t.rntrc, t.modais = dados.parceiro_id, (dados.rntrc or "").strip() or None, ",".join(modais)
    t.apolice_seguro, t.validade_seguro = dados.apolice_seguro, dados.validade_seguro
    t.ativa, t.observacao = dados.ativa, dados.observacao
    db.flush()
    return t


def cadastro_da_transportadora(db: Session, coligada_id: int, parceiro_id: int) -> TransportadoraLogistica | None:
    return db.scalar(select(TransportadoraLogistica).where(TransportadoraLogistica.coligada_id == coligada_id,
                                                           TransportadoraLogistica.parceiro_id == parceiro_id))


def validar_transportadora(db: Session, coligada_id: int, parceiro_id: int | None, data: date | None = None,
                           modal: str | None = None) -> None:
    """Com cadastro logístico: ativa, seguro dentro da validade e operando o modal pedido."""
    if not parceiro_id:
        return
    t = cadastro_da_transportadora(db, coligada_id, parceiro_id)
    if t is None:
        return
    data = data or date.today()
    if not t.ativa:
        raise RegraNegocio("Transportadora inativa no cadastro logístico")
    if t.validade_seguro and t.validade_seguro < data:
        raise RegraNegocio(f"Seguro da transportadora vencido em {t.validade_seguro:%d/%m/%Y}")
    if modal and not opera_modal(t.modais, modal):  # claude-2 — aquaviário atende marítimo/cabotagem
        raise RegraNegocio(f"A transportadora não opera o modal {modal.lower()}")


def salvar_rota(db: Session, coligada_id: int, dados, r: Rota | None = None) -> Rota:
    origem = db.get(Filial, dados.filial_origem_id)
    if origem is None or origem.coligada_id != coligada_id:
        raise RegraNegocio("Filial de origem não encontrada na coligada")
    if dados.filial_destino_id:
        destino = db.get(Filial, dados.filial_destino_id)
        if destino is None or destino.coligada_id != coligada_id:
            raise RegraNegocio("Filial de destino não encontrada na coligada")
        if destino.id == origem.id:
            raise RegraNegocio("Origem e destino são a mesma filial")
    elif not dados.uf_destino:
        raise RegraNegocio("Informe a filial de destino (transferência) ou a UF de destino (entregas)")
    if dados.modal not in MODAIS:
        raise RegraNegocio(f"Modal inválido: use {', '.join(MODAIS)}")
    if dados.prazo_dias < 0 or dados.prazo_dias > 120:
        raise RegraNegocio("Prazo da rota entre 0 e 120 dias úteis")
    if dados.transportadora_id:
        logistica._parceiro(db, dados.transportadora_id, coligada_id)
        validar_transportadora(db, coligada_id, dados.transportadora_id, modal=dados.modal)
    dup = db.scalar(select(Rota.id).where(Rota.coligada_id == coligada_id, Rota.codigo == dados.codigo.upper()))
    if dup and (r is None or dup != r.id):
        raise RegraNegocio(f"Rota {dados.codigo} já existe")
    if r is None:
        r = Rota(coligada_id=coligada_id)
        db.add(r)
    r.codigo, r.descricao = dados.codigo.upper(), dados.descricao
    r.filial_origem_id, r.filial_destino_id = origem.id, dados.filial_destino_id
    r.uf_destino = (dados.uf_destino or "").upper() or None
    r.cidade_destino = dados.cidade_destino
    r.transportadora_id, r.modal, r.prazo_dias = dados.transportadora_id, dados.modal, dados.prazo_dias
    r.distancia_km, r.ativa = dados.distancia_km, dados.ativa
    db.flush()
    return r


def rota_valida(db: Session, coligada_id: int, rota_id: int, filial_origem_id: int,
                filial_destino_id: int | None = None, uf_destino: str | None = None) -> Rota:
    r = db.get(Rota, rota_id)
    if r is None or r.coligada_id != coligada_id:
        raise RegraNegocio("Rota não encontrada nesta coligada")
    if not r.ativa:
        raise RegraNegocio(f"Rota {r.codigo} inativa")
    if r.filial_origem_id != filial_origem_id:
        raise RegraNegocio(f"A rota {r.codigo} não sai desta filial")
    if filial_destino_id is not None and r.filial_destino_id != filial_destino_id:
        raise RegraNegocio(f"A rota {r.codigo} não chega à filial de destino")
    if uf_destino and r.uf_destino and r.uf_destino != uf_destino.upper():
        raise RegraNegocio(f"A rota {r.codigo} atende {r.uf_destino}, não {uf_destino.upper()}")
    return r


def transportadora_da_rota(db: Session, r: Rota | None, transportadora_id: int | None) -> int | None:
    if r is None:
        return transportadora_id
    if transportadora_id and r.transportadora_id and transportadora_id != r.transportadora_id:
        raise RegraNegocio(f"A rota {r.codigo} é atendida por outra transportadora")
    efetiva = transportadora_id or r.transportadora_id
    validar_transportadora(db, r.coligada_id, efetiva, modal=r.modal)
    return efetiva


def previsao(db: Session, r: Rota, saida: date) -> date:
    return logistica.somar_dias_uteis(db, r.filial_origem_id, saida, r.prazo_dias)


def visao_rota(db: Session, r: Rota) -> dict:
    from app.modules.cadastros.models import Parceiro
    t = db.get(Parceiro, r.transportadora_id) if r.transportadora_id else None
    return {k: getattr(r, k) for k in ("id", "codigo", "descricao", "filial_origem_id", "filial_destino_id",
                                       "uf_destino", "cidade_destino", "transportadora_id", "modal", "prazo_dias",
                                       "distancia_km", "ativa")} | {"transportadora": t.nome if t else "Frota própria"}


def transito(db: Session, coligada_id: int, filiais: list[int]) -> list[dict]:
    """Painel de trânsito: transferências entre filiais e expedições (estoque) e ordens de transporte em trânsito,
    com rota, transportadora, previsão e atraso."""
    from app.modules.cadastros.models import Parceiro
    from app.modules.estoque import service as estoque
    from app.modules.logistica.models import OrdemTransporte
    hoje = date.today()
    linhas = estoque.em_transito(db, filiais)
    for o in db.scalars(select(OrdemTransporte).where(OrdemTransporte.filial_id.in_(filiais),
                                                      OrdemTransporte.estado == "EM_TRANSITO")):
        linhas.append({"origem": "ORDEM_TRANSPORTE", "id": o.id, "numero": o.numero, "filial_id": o.filial_id,
                       "destino": o.rota_prevista or "", "rota_id": None, "transportadora_id": o.transportadora_id,
                       "saida": o.data_saida.date() if o.data_saida else None,
                       "previsao": o.entrega_prevista, "valor": None})
    rotas = {r.id: r for r in db.scalars(select(Rota).where(Rota.coligada_id == coligada_id))}
    nomes = {p.id: p.nome for p in db.scalars(select(Parceiro).where(
        Parceiro.id.in_({x["transportadora_id"] for x in linhas if x["transportadora_id"]} or {0})))}
    for x in linhas:
        r = rotas.get(x["rota_id"])
        x["rota"] = r.codigo if r else None
        x["transportadora"] = nomes.get(x["transportadora_id"], "Frota própria" if x["origem"] == "ORDEM_TRANSPORTE"
                                        else None)
        x["atrasado"] = bool(x["previsao"] and x["previsao"] < hoje)
        x["dias_atraso"] = (hoje - x["previsao"]).days if x["atrasado"] else 0
    return sorted(linhas, key=lambda x: (not x["atrasado"], x["previsao"] or date.max))
