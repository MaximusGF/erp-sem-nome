"""Repositório fiscal eletrônico (ERP-0405): índice de leitura sobre os XMLs que o módulo fiscal já guarda.

Nada é copiado nem alterado: as consultas leem movimentos (NF-e 55 e NFC-e 65), documentos recebidos (DF-e),
NFS-e, CT-e, MDF-e e NF-e complementar, sempre nas filiais permitidas ao usuário. A guarda legal é de 5 anos
contados do primeiro dia do exercício seguinte ao da emissão (CTN art. 173, I, e art. 195, parágrafo único).
"""
from datetime import date, datetime, time, timedelta
from hashlib import sha256

from fastapi import HTTPException
from sqlalchemy import or_, select

from app.common import RegraNegocio, so_digitos
from app.modules.cadastros.models import Parceiro
from app.modules.core.models import Filial
from app.modules.fiscal.documentos_models import (
    ConhecimentoTransporte, EventoDocumento, Manifesto, NotaComplementar, NotaServico,
)
from app.modules.fiscal.models import DocumentoRecebido, EventoNFe
from app.modules.movimentos.models import Movimento, TipoMovimento

TIPOS = {"NFE": "NF-e", "NFCE": "NFC-e", "NFE_RECEBIDA": "NF-e recebida", "NFSE": "NFS-e", "CTE": "CT-e",
         "MDFE": "MDF-e", "NFE_COMPLEMENTAR": "NF-e complementar"}
EVENTO_DOCUMENTO = {"NFSE": "NFSE", "CTE": "CTE", "MDFE": "MDFE", "NFE_COMPLEMENTAR": "COMPLEMENTAR"}
MODELOS_DOC = {"NFSE": NotaServico, "CTE": ConhecimentoTransporte, "MDFE": Manifesto,
               "NFE_COMPLEMENTAR": NotaComplementar}


def guarda_ate(emissao: date | None) -> date | None:
    return date(emissao.year + 5, 12, 31) if emissao else None


def _data(valor) -> date | None:
    if isinstance(valor, datetime):
        return valor.date()
    return valor


def _linha(tipo, id, filial, chave, numero, serie, emissao, contraparte, valor, situacao, protocolo, xml,
           vinculo=None):
    emissao = _data(emissao)
    limite = guarda_ate(emissao)
    return {"tipo": tipo, "tipo_nome": TIPOS[tipo], "id": id, "filial_id": filial.id, "emitente_cnpj": filial.cnpj,
            "chave": chave, "numero": numero, "serie": serie, "emissao": emissao,
            "contraparte": contraparte[0] if contraparte else None,
            "contraparte_documento": contraparte[1] if contraparte else None, "valor": valor,
            "situacao": situacao, "protocolo": protocolo, "tem_xml": bool(xml),
            "xml_sha256": sha256(xml.encode()).hexdigest() if xml else None, "guarda_ate": limite,
            "em_guarda_obrigatoria": bool(limite and limite >= date.today()), "vinculo": vinculo or {}}


def _parceiro(db, id):
    p = db.get(Parceiro, id) if id else None
    return (p.nome, p.cpf_cnpj) if p else None


def _periodo(coluna, de, ate, eh_datetime=False):
    filtros = []
    if de:
        filtros.append(coluna >= (datetime.combine(de, time.min) if eh_datetime else de))
    if ate:
        filtros.append(coluna < (datetime.combine(ate + timedelta(days=1), time.min) if eh_datetime else ate + timedelta(days=1)))
    return filtros


def listar(db, ctx, *, tipo: str = "", chave: str = "", cnpj: str = "", de: date | None = None,
           ate: date | None = None, situacao: str = "", limit: int = 200) -> list[dict]:
    if tipo and tipo not in TIPOS:
        raise RegraNegocio("Tipo de documento fiscal inválido")
    chave, cnpj = so_digitos(chave), so_digitos(cnpj)
    filiais = {f.id: f for f in db.scalars(select(Filial).where(Filial.id.in_(ctx.filiais_ids),
                                                                Filial.coligada_id == ctx.coligada.id))}
    if not filiais:
        return []
    ids = list(filiais)
    contrapartes = select(Parceiro.id).where(Parceiro.cpf_cnpj == cnpj) if cnpj else None
    cnpj_proprio = cnpj and any(f.cnpj == cnpj for f in filiais.values())
    linhas: list[dict] = []

    if tipo in ("", "NFE", "NFCE"):
        stmt = (select(Movimento, TipoMovimento.modelo).join(TipoMovimento, TipoMovimento.id == Movimento.tipo_id)
                .where(Movimento.filial_id.in_(ids), Movimento.chave_acesso.is_not(None),
                       or_(Movimento.xml_autorizado.is_not(None), Movimento.xml_nfe.is_not(None)),
                       *_periodo(Movimento.data_emissao, de, ate)))
        if tipo:
            stmt = stmt.where(TipoMovimento.modelo == ("55" if tipo == "NFE" else "65"))
        if chave:
            stmt = stmt.where(Movimento.chave_acesso == chave)
        if cnpj and not cnpj_proprio:
            stmt = stmt.where(Movimento.parceiro_id.in_(contrapartes))
        if situacao:
            stmt = stmt.where(Movimento.status_nfe == situacao)
        for m, modelo in db.execute(stmt.order_by(Movimento.data_emissao.desc()).limit(limit)):
            t = "NFCE" if modelo == "65" else "NFE"
            linhas.append(_linha(t, m.id, filiais[m.filial_id], m.chave_acesso, m.numero, m.serie, m.data_emissao,
                                 _parceiro(db, m.parceiro_id), m.valor_total, m.status_nfe, m.protocolo_nfe,
                                 m.xml_autorizado or m.xml_nfe, {"movimento_id": m.id}))

    if tipo in ("", "NFE_RECEBIDA"):
        stmt = select(DocumentoRecebido).where(DocumentoRecebido.filial_id.in_(ids),
                                               *_periodo(DocumentoRecebido.data_emissao, de, ate))
        if chave:
            stmt = stmt.where(DocumentoRecebido.chave == chave)
        if cnpj and not cnpj_proprio:
            stmt = stmt.where(DocumentoRecebido.cnpj_emitente == cnpj)
        if situacao:
            stmt = stmt.where(DocumentoRecebido.situacao_sefaz == situacao)
        for d in db.scalars(stmt.order_by(DocumentoRecebido.id.desc()).limit(limit)):
            linhas.append(_linha("NFE_RECEBIDA", d.id, filiais[d.filial_id], d.chave, int(d.chave[25:34]) if len(d.chave) == 44 else None,
                                 d.chave[22:25] if len(d.chave) == 44 else None, d.data_emissao,
                                 (d.nome_emitente or "", d.cnpj_emitente), d.valor, d.situacao_sefaz,
                                 d.protocolo_manifestacao, d.xml,
                                 {"movimento_id": d.movimento_id, "manifestacao": d.manifestacao}))

    for t, modelo in MODELOS_DOC.items():
        if tipo not in ("", t):
            continue
        stmt = select(modelo).where(modelo.filial_id.in_(ids), modelo.chave.is_not(None),
                                    *_periodo(modelo.criado_em, de, ate, eh_datetime=True))
        if chave:
            stmt = stmt.where(modelo.chave == chave)
        if situacao:
            stmt = stmt.where(modelo.estado == situacao)
        if cnpj and not cnpj_proprio:
            if t == "NFSE":
                stmt = stmt.where(modelo.tomador_id.in_(contrapartes))
            elif t == "CTE":
                stmt = stmt.where(or_(modelo.remetente_id.in_(contrapartes), modelo.destinatario_id.in_(contrapartes)))
            else:
                continue
        for d in db.scalars(stmt.order_by(modelo.id.desc()).limit(limit)):
            linhas.append(_doc_linha(db, t, d, filiais[d.filial_id]))
    linhas.sort(key=lambda r: (r["emissao"] or date.min, r["id"]), reverse=True)
    return linhas[:limit]


def _doc_linha(db, t, d, filial):
    contraparte, numero, valor, vinculo = None, getattr(d, "numero", None), None, {}
    if t == "NFSE":
        contraparte, numero, valor = _parceiro(db, d.tomador_id), d.numero_nfse or d.numero_dps, d.valor_servico
        vinculo = {"titulo_id": d.titulo_id}
    elif t == "CTE":
        contraparte, valor, vinculo = _parceiro(db, d.destinatario_id), d.valor_prestacao, {"titulo_id": d.titulo_id}
    elif t == "MDFE":
        valor = d.valor_carga
    else:
        valor, vinculo = d.valor_total, {"movimento_id": d.movimento_origem_id, "titulo_id": d.titulo_id}
    return _linha(t, d.id, filial, d.chave, numero, getattr(d, "serie", None), d.autorizado_em or d.criado_em,
                  contraparte, valor, d.estado, d.protocolo, d.xml_autorizado or d.xml, vinculo)


def obter(db, ctx, tipo: str, id: int):
    """(registro, linha do índice, XML) — 404 fora das filiais permitidas."""
    if tipo not in TIPOS:
        raise HTTPException(404, "Tipo de documento fiscal inválido")
    if tipo in ("NFE", "NFCE"):
        obj = db.get(Movimento, id)
        if obj is None or not obj.chave_acesso:
            obj = None
    elif tipo == "NFE_RECEBIDA":
        obj = db.get(DocumentoRecebido, id)
    else:
        obj = db.get(MODELOS_DOC[tipo], id)
    if obj is None or obj.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Documento fiscal não encontrado")
    filial = db.get(Filial, obj.filial_id)
    if filial.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Documento fiscal não encontrado")
    if tipo in ("NFE", "NFCE"):
        xml = obj.xml_autorizado or obj.xml_nfe
        linha = _linha(tipo, obj.id, filial, obj.chave_acesso, obj.numero, obj.serie, obj.data_emissao,
                       _parceiro(db, obj.parceiro_id), obj.valor_total, obj.status_nfe, obj.protocolo_nfe, xml,
                       {"movimento_id": obj.id})
    elif tipo == "NFE_RECEBIDA":
        xml = obj.xml
        linha = _linha(tipo, obj.id, filial, obj.chave, None, None, obj.data_emissao,
                       (obj.nome_emitente or "", obj.cnpj_emitente), obj.valor, obj.situacao_sefaz,
                       obj.protocolo_manifestacao, xml, {"movimento_id": obj.movimento_id})
    else:
        xml = obj.xml_autorizado or obj.xml
        linha = _doc_linha(db, tipo, obj, filial)
    return obj, linha, xml


def eventos(db, tipo: str, obj) -> list[dict]:
    if tipo in ("NFE", "NFCE", "NFE_RECEBIDA"):
        chave = obj.chave_acesso if tipo != "NFE_RECEBIDA" else obj.chave
        return [{"id": e.id, "tipo": e.tipo_evento, "descricao": e.descricao, "data": e.data_registro or e.criado_em,
                 "protocolo": e.protocolo, "situacao": e.cstat, "tem_xml": bool(e.xml)}
                for e in db.scalars(select(EventoNFe).where(EventoNFe.chave == chave, EventoNFe.filial_id == obj.filial_id)
                                    .order_by(EventoNFe.id))]
    return [{"id": e.id, "tipo": e.tipo_evento, "descricao": e.descricao, "data": e.em, "protocolo": e.protocolo,
             "situacao": e.cstat, "tem_xml": bool(e.xml)}
            for e in db.scalars(select(EventoDocumento).where(EventoDocumento.documento == EVENTO_DOCUMENTO[tipo],
                                                             EventoDocumento.documento_id == obj.id)
                                .order_by(EventoDocumento.id))]


def xml_evento(db, tipo: str, obj, evento_id: int) -> str:
    if tipo in ("NFE", "NFCE", "NFE_RECEBIDA"):
        e = db.get(EventoNFe, evento_id)
        chave = obj.chave_acesso if tipo != "NFE_RECEBIDA" else obj.chave
        if e is None or e.chave != chave or e.filial_id != obj.filial_id:
            e = None
    else:
        e = db.get(EventoDocumento, evento_id)
        if e is None or e.documento != EVENTO_DOCUMENTO[tipo] or e.documento_id != obj.id:
            e = None
    if e is None:
        raise HTTPException(404, "Evento fiscal não encontrado")
    if not e.xml:
        raise RegraNegocio("Evento sem XML guardado")
    return e.xml


def representacao_pdf(db, tipo: str, obj) -> bytes:
    if tipo not in ("NFE", "NFCE"):
        raise RegraNegocio("Representação em PDF disponível para NF-e e NFC-e emitidas; para os demais, baixe o XML")
    from app.modules.fiscal import danfe
    cce = db.scalars(select(EventoNFe).where(EventoNFe.chave == obj.chave_acesso, EventoNFe.tipo_evento == "110110")
                     .order_by(EventoNFe.sequencia)).all()
    try:
        return danfe.gerar(obj, db.get(Filial, obj.filial_id), list(cce))
    except Exception as exc:  # noqa: BLE001 - dado incompleto do movimento não deve virar erro 500
        raise RegraNegocio(f"Não foi possível montar a representação do documento: {exc}") from None
