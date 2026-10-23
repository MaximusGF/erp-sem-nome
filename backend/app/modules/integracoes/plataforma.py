"""Governança da API pública: catálogo com versões, depreciação, cota por credencial, rotação, mapeamento de
campos e teste de contrato (Atlas ERP-0328, 0333, 0339, 0341; cadernos de integração).
"""
import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from threading import Lock

from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.core.models import Usuario
from app.modules.integracoes import service
from app.modules.integracoes.models import ChaveApi, MapeamentoCampo, SistemaExterno, VersaoApi
from app.security import hash_password

# ---- contratos publicados -------------------------------------------------------------------

def contratos() -> dict[tuple[str, str], dict]:
    """(método, rota) → escopo exigido, modelo de entrada e descrição. É a fonte do catálogo e do teste."""
    from app.modules.cobranca.router import PixWebhookIn
    from app.modules.integracoes.schemas import (
        RequisicaoInboundIn, SolicitacaoPagamentoInboundIn, TituloInboundIn,
    )
    return {
        ("POST", "/api/v1/financeiro/titulos-pagar"): {
            "escopo": "financeiro.titulos.pagar", "modelo": TituloInboundIn, "entidade": "TITULO_PAGAR",
            "descricao": "Criar título a pagar a partir de sistema externo (não paga)"},
        ("POST", "/api/v1/financeiro/titulos-receber"): {
            "escopo": "financeiro.titulos.receber", "modelo": TituloInboundIn, "entidade": "TITULO_RECEBER",
            "descricao": "Criar título a receber"},
        ("GET", "/api/v1/financeiro/titulos/{id}"): {
            "escopo": None, "modelo": None, "descricao": "Consultar título pelo identificador interno"},
        ("GET", "/api/v1/financeiro/titulos"): {
            "escopo": None, "modelo": None, "descricao": "Localizar título pelo externalId (correlação)"},
        ("POST", "/api/v1/financeiro/solicitacoes-pagamento"): {
            "escopo": "financeiro.solicitacoes", "modelo": SolicitacaoPagamentoInboundIn,
            "entidade": "SOLICITACAO_PAGAMENTO",
            "descricao": "Registrar solicitação de pagamento para aprovação (vira título só se aprovada)"},
        ("GET", "/api/v1/financeiro/solicitacoes-pagamento/{id}"): {
            "escopo": None, "modelo": None, "descricao": "Situação da solicitação e do título gerado"},
        ("POST", "/api/v1/compras/requisicoes"): {
            "escopo": "compras.requisicoes", "modelo": RequisicaoInboundIn, "entidade": "REQUISICAO",
            "descricao": "Abrir requisição de compra"},
        ("GET", "/api/v1/integracoes/operacoes/{id}"): {
            "escopo": None, "modelo": None, "descricao": "Status da operação de integração"},
        ("POST", "/api/v1/cobranca/pix/webhook"): {
            "escopo": "cobranca.pix", "modelo": PixWebhookIn, "descricao": "Notificação de Pix recebido (PSP)"},
        ("POST", "/api/v1/webhooks/{codigo}"): {
            "escopo": None, "modelo": None, "descricao": "Webhook genérico de provedor, autenticado por HMAC"},
        ("POST", "/api/v1/entrada/{entidade}"): {
            "escopo": "(o da entidade)", "modelo": None,
            "descricao": "Entrada com o leiaute do sistema de origem: aplica o mapeamento e segue para a rota da entidade"},
    }


def _exemplo(modelo: type[BaseModel] | None) -> dict | None:
    if modelo is None:
        return None
    schema = modelo.model_json_schema()
    return {"obrigatorios": schema.get("required", []), "campos": sorted(schema.get("properties", {}))}


def catalogo(db: Session) -> list[dict]:
    versoes = {(v.metodo, v.rota): v for v in db.scalars(select(VersaoApi))}
    saida = []
    for (metodo, rota), c in contratos().items():
        v = versoes.get((metodo, rota))
        saida.append({
            "metodo": metodo, "rota": rota, "versao": v.versao if v else "v1", "estado": v.estado if v else "ATIVA",
            "desligar_em": v.desligar_em if v else None, "substituta": v.substituta if v else None,
            "escopo": c["escopo"], "descricao": c["descricao"], "contrato": _exemplo(c["modelo"]),
            "autenticacao": "HMAC (X-Assinatura)" if "webhooks/{codigo}" in rota else "X-API-Key",
            "idempotencia": "Idempotency-Key ou externalId" if metodo == "POST" and c["modelo"] else None,
        })
    return saida


def definir_versao(db: Session, metodo: str, rota: str, estado: str, desligar_em: date | None,
                   substituta: str | None, observacao: str | None) -> VersaoApi:
    if (metodo, rota) not in contratos():
        raise RegraNegocio("Rota não pertence à API pública")
    if estado == "DEPRECIADA" and not desligar_em:
        raise RegraNegocio("Depreciar exige a data de desligamento (aviso aos integradores)")
    v = db.scalar(select(VersaoApi).where(VersaoApi.metodo == metodo, VersaoApi.rota == rota))
    if v is None:
        v = VersaoApi(metodo=metodo, rota=rota)
        db.add(v)
    v.estado, v.desligar_em, v.substituta, v.observacao = estado, desligar_em, substituta, observacao
    db.flush()
    return v


def situacao_rota(db: Session, metodo: str, rota: str) -> VersaoApi | None:
    v = db.scalar(select(VersaoApi).where(VersaoApi.metodo == metodo, VersaoApi.rota == rota))
    if v and v.estado == "DEPRECIADA" and v.desligar_em and date.today() > v.desligar_em:
        v.estado = "DESATIVADA"
    return v


def testar_contrato(metodo: str, rota: str, payload: dict) -> dict:
    """Valida o corpo contra o contrato publicado, sem executar nada."""
    c = contratos().get((metodo, rota))
    if c is None:
        raise RegraNegocio("Rota não pertence à API pública")
    if c["modelo"] is None:
        return {"valido": True, "erros": [], "observacao": "Rota sem corpo de entrada"}
    try:
        c["modelo"].model_validate(payload)
    except ValidationError as e:
        return {"valido": False, "erros": [{"campo": ".".join(str(p) for p in err["loc"]),
                                            "erro": err["msg"].replace("Value error, ", "")} for err in e.errors()]}
    return {"valido": True, "erros": [], "escopo_exigido": c["escopo"]}


# ---- cota por credencial (janela deslizante de 60 s, por processo) ------------------------------

_JANELAS: dict[int, deque] = defaultdict(deque)
_TRAVA = Lock()


def consumir_cota(chave: ChaveApi, agora: float | None = None) -> int:
    """Devolve quantas chamadas restam no minuto; levanta se estourou. Contagem local ao processo."""
    agora = agora if agora is not None else time.monotonic()
    with _TRAVA:
        janela = _JANELAS[chave.id]
        while janela and agora - janela[0] >= 60:
            janela.popleft()
        if len(janela) >= chave.limite_por_minuto:
            raise CotaExcedida(f"Limite de {chave.limite_por_minuto} chamadas por minuto excedido para a credencial "
                               f"{chave.prefixo}; tente em alguns segundos")
        janela.append(agora)
        return chave.limite_por_minuto - len(janela)


class CotaExcedida(Exception):
    pass


def zerar_cotas() -> None:
    with _TRAVA:
        _JANELAS.clear()


# ---- rotação de credencial --------------------------------------------------------------------

def rotacionar(db: Session, chave: ChaveApi, dias_transicao: int) -> tuple[ChaveApi, str]:
    """Nova credencial com o mesmo escopo; a antiga vale só até o fim da transição."""
    if not chave.ativa or chave.revogada_em:
        raise RegraNegocio("Credencial revogada não se rotaciona: gere uma nova")
    sistema = db.get(SistemaExterno, chave.sistema_id)
    nova, clara = service.gerar_chave(
        db, sistema, f"{chave.nome} (rotação {date.today():%d/%m/%Y})"[:80], chave.coligada_id,
        [e for e in chave.escopos.split(",") if e], chave.filial_id, chave.ip_allowlist, None, chave.vigencia_fim,
        chave.limite_por_minuto)
    fim = date.today() + timedelta(days=dias_transicao)
    chave.vigencia_fim = min(chave.vigencia_fim, fim) if chave.vigencia_fim else fim
    db.flush()
    return nova, clara


# ---- conta técnica do sistema externo -----------------------------------------------------------

def conta_tecnica(db: Session, sistema: SistemaExterno) -> Usuario:
    """Usuário inativo (não faz login) que assina o que o sistema externo cria: a trilha mostra quem foi."""
    email = f"api.{sistema.codigo.lower()}@integracao.local"
    u = db.scalar(select(Usuario).where(Usuario.email == email))
    if u is None:
        u = Usuario(nome=f"Integração {sistema.nome}"[:120], email=email,
                    senha_hash=hash_password(secrets.token_urlsafe(32)), ativo=False, admin=False)
        db.add(u)
        db.flush()
    return u


# ---- mapeamento de campos e transformações ------------------------------------------------------

TRANSFORMACOES = ("NENHUMA", "MAIUSCULA", "MINUSCULA", "DIGITOS", "DATA_BR", "DECIMAL_BR", "FIXO", "DEPARA",
                  "PADRAO")


def _ler(origem: dict, caminho: str | None):
    if not caminho:
        return None
    atual = origem
    for parte in caminho.split("."):
        if isinstance(atual, list) and parte.isdigit():
            atual = atual[int(parte)] if int(parte) < len(atual) else None
        elif isinstance(atual, dict):
            atual = atual.get(parte)
        else:
            return None
    return atual


def _transformar(valor, transformacao: str, parametro: str | None):
    if transformacao == "FIXO":
        return parametro
    if transformacao == "PADRAO":
        return valor if valor not in (None, "") else parametro
    if valor is None:
        return None
    if transformacao == "MAIUSCULA":
        return str(valor).upper()
    if transformacao == "MINUSCULA":
        return str(valor).lower()
    if transformacao == "DIGITOS":
        return "".join(c for c in str(valor) if c.isdigit())
    if transformacao == "DATA_BR":
        try:
            return datetime.strptime(str(valor), parametro or "%d/%m/%Y").date().isoformat()
        except ValueError:
            raise RegraNegocio(f"Data '{valor}' fora do formato {parametro or 'dd/mm/aaaa'}") from None
    if transformacao == "DECIMAL_BR":
        try:
            return str(Decimal(str(valor).replace(".", "").replace(",", ".")))
        except InvalidOperation:
            raise RegraNegocio(f"Valor '{valor}' não é decimal no formato brasileiro") from None
    if transformacao == "DEPARA":
        tabela = dict(p.split("=", 1) for p in (parametro or "").split(";") if "=" in p)
        if str(valor) not in tabela:
            raise RegraNegocio(f"Valor '{valor}' sem correspondência na tabela de-para")
        return tabela[str(valor)]
    return valor


def _gravar(destino: dict, caminho: str, valor) -> None:
    partes = caminho.split(".")
    atual = destino
    for parte in partes[:-1]:
        atual = atual.setdefault(parte, {})
    atual[partes[-1]] = valor


def aplicar_mapeamento(db: Session, sistema_id: int, entidade: str, origem: dict) -> dict:
    """Monta o corpo no contrato do ERP a partir do leiaute de origem. Sem mapeamento, o corpo passa como está."""
    regras = db.scalars(select(MapeamentoCampo).where(MapeamentoCampo.sistema_id == sistema_id,
                                                      MapeamentoCampo.entidade == entidade)
                        .order_by(MapeamentoCampo.ordem, MapeamentoCampo.id)).all()
    if not regras:
        return dict(origem)
    destino: dict = {}
    faltando = []
    for r in regras:
        valor = _transformar(_ler(origem, r.campo_origem), r.transformacao, r.parametro)
        if valor in (None, "") and r.obrigatorio:
            faltando.append(r.campo_origem or r.campo_destino)
            continue
        if valor is not None:
            _gravar(destino, r.campo_destino, valor)
    if faltando:
        raise RegraNegocio(f"Campos obrigatórios ausentes na origem: {', '.join(faltando)}")
    return destino


# ---- webhook genérico por provedor --------------------------------------------------------------

def validar_hmac(sistema: SistemaExterno, corpo: bytes, assinatura: str | None) -> bool:
    if not sistema.segredo_webhook:
        raise RegraNegocio("Sistema sem segredo de webhook configurado")
    esperada = hmac.new(sistema.segredo_webhook.encode(), corpo, hashlib.sha256).hexdigest()
    recebida = (assinatura or "").removeprefix("sha256=")
    return hmac.compare_digest(esperada, recebida)
