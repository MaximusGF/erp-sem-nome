"""Orquestra o ciclo de vida da NF-e na SEFAZ: assina, transmite e trata o retorno.

Integra o faturamento (modulo movimentos) com a SEFAZ-AM: autorização, cancelamento, carta de
correção, inutilização de numeração, consulta e status do serviço. Sem commit: a rota confirma.
"""
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, so_digitos
from app.config import settings
from app.modules.core.models import Filial
from app.modules.fiscal import assinatura, certificados, eventos, sefaz
from app.modules.fiscal.models import EventoNFe, InutilizacaoNFe

# status_nfe no movimento
NAO_SE_APLICA, GERADA, AUTORIZADA, REJEITADA, DENEGADA, CANCELADA, INUTILIZADA = (
    "NAO_SE_APLICA", "GERADA", "AUTORIZADA", "REJEITADA", "DENEGADA", "CANCELADA", "INUTILIZADA")

PRAZO_CANCELAMENTO = timedelta(hours=24)


def _ambiente() -> int:
    return settings.fiscal_ambiente


def _credencial(db: Session, filial_id: int):
    return certificados.credencial_tls(db, filial_id) if settings.fiscal_sefaz_modo == "REAL" else None


def _assinar_nfe(db: Session, filial_id: int, xml_nfe: str, chave: str) -> str:
    chave_priv, cert, _ = certificados.carregar_para_assinatura(db, filial_id)
    return assinatura.assinar_nfe(xml_nfe, chave, chave_priv, cert)


def _assinar_evento(db: Session, filial_id: int, xml: str, ref_id: str, tag: str) -> str:
    chave_priv, cert, _ = certificados.carregar_para_assinatura(db, filial_id)
    return assinatura.assinar(xml, ref_id, tag, chave_priv, cert)


# ---- Autorização ------------------------------------------------------------

def transmitir(db: Session, filial: Filial, mov) -> "Retorno":  # noqa: F821 (mov é Movimento)
    if not mov.tipo.emite_nfe:
        raise RegraNegocio("Este tipo de movimento não emite NF-e")
    if mov.status != "CONCLUIDO":
        raise RegraNegocio("Conclua o documento antes de transmitir a NF-e")
    if not (mov.chave_acesso and mov.xml_nfe):
        raise RegraNegocio("NF-e ainda não foi gerada para este documento")
    if mov.status_nfe not in (GERADA, REJEITADA, "CONTINGENCIA"):
        raise RegraNegocio(f"NF-e não pode ser transmitida: situação atual {mov.status_nfe}")
    from app.modules.fiscal.dominio10 import exigir_causa_corrigida, registrar_rejeicao
    exigir_causa_corrigida(db, mov)  # v5 10-07: sem retransmitir em laço a mesma NF-e rejeitada
    assinado = _assinar_nfe(db, filial.id, mov.xml_nfe, mov.chave_acesso)
    if mov.tipo.modelo == "65":  # NFC-e: QR Code e URL de consulta depois da assinatura
        from app.modules.fiscal import nfce
        assinado = nfce.inserir_suplemento(db, filial, mov, assinado, _ambiente())
    ret = sefaz.autorizar(assinado, mov.chave_acesso, filial.uf, _ambiente(), _credencial(db, filial.id))
    mov.cstat_nfe = ret.cstat
    mov.motivo_nfe = (ret.motivo or "")[:255]
    if ret.cstat in sefaz.AUTORIZADA:
        mov.status_nfe = AUTORIZADA
        mov.protocolo_nfe = ret.protocolo
        mov.data_autorizacao = datetime.now()
        mov.xml_autorizado = eventos.montar_nfeproc(assinado, ret.xml_protocolo, _ambiente())
    elif ret.cstat in sefaz.DENEGADA:
        mov.status_nfe = DENEGADA
    else:
        mov.status_nfe = REJEITADA
        registrar_rejeicao(db, mov, ret.cstat, ret.motivo)
    db.flush()
    return ret


# ---- Cancelamento (evento 110111) -------------------------------------------

def cancelar(db: Session, filial: Filial, mov, justificativa: str, usuario_id: int | None) -> EventoNFe:
    if mov.status_nfe != AUTORIZADA:
        raise RegraNegocio("Somente NF-e autorizada pode ser cancelada na SEFAZ")
    justificativa = (justificativa or "").strip()
    if not 15 <= len(justificativa) <= 255:
        raise RegraNegocio("A justificativa do cancelamento deve ter de 15 a 255 caracteres")
    if mov.data_autorizacao and datetime.now() - mov.data_autorizacao > PRAZO_CANCELAMENTO:
        raise RegraNegocio("Prazo de 24 horas para cancelamento expirado; emita uma NF-e de devolução")
    xml, id_ev = eventos.montar_cancelamento(mov.chave_acesso, so_digitos(filial.cnpj), filial.uf, _ambiente(),
                                             mov.protocolo_nfe, justificativa)
    assinado = _assinar_evento(db, filial.id, xml, id_ev, "infEvento")
    ret = sefaz.enviar_evento(assinado, filial.uf, _ambiente(), credencial=_credencial(db, filial.id))
    if ret.cstat not in sefaz.EVENTO_OK:
        raise RegraNegocio(f"SEFAZ não homologou o cancelamento: {ret.cstat} - {ret.motivo}")
    evento = _registrar_evento(db, filial, mov, eventos.CANCELAMENTO, "Cancelamento", 1, justificativa, ret,
                               assinado, usuario_id)
    mov.status_nfe = CANCELADA
    mov.protocolo_cancelamento = ret.protocolo
    mov.cstat_nfe, mov.motivo_nfe = ret.cstat, (ret.motivo or "")[:255]
    db.flush()
    # reverte os efeitos do documento no ERP (estoque/financeiro/contábil)
    from app.modules.movimentos import service as movimentos
    movimentos.cancelar(db, filial, mov, f"Cancelamento NF-e: {justificativa}")
    return evento


# ---- Carta de correção (evento 110110) --------------------------------------

def carta_correcao(db: Session, filial: Filial, mov, texto: str, usuario_id: int | None) -> EventoNFe:
    if mov.status_nfe != AUTORIZADA:
        raise RegraNegocio("A carta de correção só vale para NF-e autorizada")
    texto = (texto or "").strip()
    if not 15 <= len(texto) <= 1000:
        raise RegraNegocio("O texto da correção deve ter de 15 a 1000 caracteres")
    from sqlalchemy import func
    ultima = db.scalar(select(func.max(EventoNFe.sequencia)).where(
        EventoNFe.chave == mov.chave_acesso, EventoNFe.tipo_evento == eventos.CARTA_CORRECAO))
    seq = (ultima or 0) + 1
    xml, id_ev = eventos.montar_carta_correcao(mov.chave_acesso, so_digitos(filial.cnpj), filial.uf,
                                               _ambiente(), texto, seq)
    assinado = _assinar_evento(db, filial.id, xml, id_ev, "infEvento")
    ret = sefaz.enviar_evento(assinado, filial.uf, _ambiente(), credencial=_credencial(db, filial.id))
    if ret.cstat not in sefaz.EVENTO_OK:
        raise RegraNegocio(f"SEFAZ não registrou a carta de correção: {ret.cstat} - {ret.motivo}")
    return _registrar_evento(db, filial, mov, eventos.CARTA_CORRECAO, "Carta de Correcao", seq, texto, ret,
                             assinado, usuario_id)


def _registrar_evento(db, filial, mov, tipo_evento, descricao, seq, justificativa, ret, xml, usuario_id) -> EventoNFe:
    data = _data(ret.dh)
    evento = EventoNFe(filial_id=filial.id, movimento_id=mov.id, chave=mov.chave_acesso, tipo_evento=tipo_evento,
                       descricao=descricao, sequencia=seq, justificativa=justificativa[:1000], cstat=ret.cstat,
                       motivo=(ret.motivo or "")[:255], protocolo=ret.protocolo, ambiente=_ambiente(),
                       data_registro=data, xml=ret.xml_protocolo or xml, enviado_por=usuario_id)
    db.add(evento)
    db.flush()
    return evento


# ---- Inutilização de numeração ----------------------------------------------

def inutilizar(db: Session, filial: Filial, *, serie: int, num_inicial: int, num_final: int, justificativa: str,
               ano: int | None, modelo: str, usuario_id: int | None) -> InutilizacaoNFe:
    justificativa = (justificativa or "").strip()
    if not 15 <= len(justificativa) <= 255:
        raise RegraNegocio("A justificativa deve ter de 15 a 255 caracteres")
    if num_inicial <= 0 or num_final < num_inicial:
        raise RegraNegocio("Faixa de numeração inválida")
    ano = ano or datetime.now().year
    xml, id_inut = eventos.montar_inutilizacao(so_digitos(filial.cnpj), filial.uf, _ambiente(), ano, modelo,
                                               serie, num_inicial, num_final, justificativa)
    assinado = _assinar_evento(db, filial.id, xml, id_inut, "infInut")
    ret = sefaz.inutilizar(assinado, filial.uf, _ambiente(), credencial=_credencial(db, filial.id))
    if ret.cstat not in sefaz.INUT_OK:
        raise RegraNegocio(f"SEFAZ não homologou a inutilização: {ret.cstat} - {ret.motivo}")
    registro = InutilizacaoNFe(filial_id=filial.id, ano=ano, modelo=modelo, serie=serie, numero_inicial=num_inicial,
                               numero_final=num_final, justificativa=justificativa, cstat=ret.cstat,
                               motivo=(ret.motivo or "")[:255], protocolo=ret.protocolo, ambiente=_ambiente(),
                               xml=ret.xml_protocolo, enviado_por=usuario_id)
    db.add(registro)
    db.flush()
    return registro


# ---- Consulta e status ------------------------------------------------------

def consultar(db: Session, filial: Filial, mov) -> dict:
    if not mov.chave_acesso:
        raise RegraNegocio("Documento sem chave de acesso")
    ret = sefaz.consultar(mov.chave_acesso, filial.uf, _ambiente(), credencial=_credencial(db, filial.id))
    return {"cstat": ret.cstat, "motivo": ret.motivo, "chave": mov.chave_acesso}


def status_servico(db: Session, filial: Filial) -> dict:
    ret = sefaz.status_servico(filial.uf, _ambiente(), credencial=_credencial(db, filial.id))
    return {"cstat": ret.cstat, "motivo": ret.motivo, "em_operacao": ret.cstat in sefaz.SERVICO_OK,
            "ambiente": _ambiente(), "uf": filial.uf, "modo": settings.fiscal_sefaz_modo}


def _data(iso: str | None) -> datetime | None:
    if not iso:
        return None
    try:
        return datetime.fromisoformat(iso)
    except ValueError:
        return None
