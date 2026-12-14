"""Pós-venda a partir do pedido (claude-2 — 11/12/2026).

O cliente reclama de dentro do pedido: escolhe o item e o motivo e manda fotos. O que já existia é reaproveitado:
- o chamado é o de Serviços (`servicos.service.abrir_chamado`: número, SLA, escalonamento, reincidência), agora com a
  venda, o item, o motivo e a nota da venda preenchidos;
- a garantia é conferida por `servicos.service.elegibilidade` (garantia do serviço ou a legal de 90 dias);
- a venda recebe a pendência do setor (`formalizacao.service.abrir_pendencia`), a mesma fila em que já caem as
  ocorrências registradas na entrega e as assistências — por isso a fila do pós-venda mostra as duas coisas juntas.
O motivo decide o setor: avaria no transporte vai para a logística, montagem para a montagem, o resto para o
pós-venda. Quem responde por cada setor é configurado por empresa.
"""
import base64
import binascii
import hashlib
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.rastreio.models import FilaPosVenda, FotoPosVenda, PosVenda, ReclamacaoFabrica

SETORES = {"POS_VENDA": "Pós-venda", "LOGISTICA": "Logística", "MONTAGEM": "Montagem"}
SETOR_DO_MOTIVO = {"AVARIA_TRANSPORTE": "LOGISTICA", "MONTAGEM_INSTALACAO": "MONTAGEM"}
PRIORIDADE_DO_MOTIVO = {"DEFEITO_FABRICA": "ALTA", "AVARIA_TRANSPORTE": "ALTA", "PECA_FALTANTE": "ALTA",
                        "MONTAGEM_INSTALACAO": "ALTA"}
MOTIVOS_CLIENTE = ("DEFEITO_FABRICA", "AVARIA_TRANSPORTE", "MONTAGEM_INSTALACAO", "ACABAMENTO", "PECA_FALTANTE",
                   "DUVIDA_USO", "OUTRO")
DA_FABRICA = ("DEFEITO_FABRICA", "ACABAMENTO", "PECA_FALTANTE")
MAX_FOTOS, MAX_FOTO_MB = 6, 8
TIPOS_IMAGEM = {"image/jpeg": (b"\xff\xd8\xff",), "image/png": (b"\x89PNG\r\n\x1a\n",)}


def motivos() -> list[dict]:
    from app.modules.servicos.v10 import MOTIVOS
    return [{"codigo": m, "nome": MOTIVOS[m]} for m in MOTIVOS_CLIENTE]


def _mime(dados: bytes) -> str | None:
    for mime, assinaturas in TIPOS_IMAGEM.items():
        if any(dados.startswith(a) for a in assinaturas):
            return mime
    if dados[:4] == b"RIFF" and dados[8:12] == b"WEBP":
        return "image/webp"
    if dados[4:8] == b"ftyp" and dados[8:12] in (b"heic", b"heix", b"mif1", b"heim", b"heis"):
        return "image/heic"
    return None


def ler_fotos(fotos: list[dict] | None) -> list[tuple[str, str, bytes]]:
    """[(nome, mime, bytes)] — só imagem de verdade (conferida pelo conteúdo), até 6 fotos de 8 MB."""
    fotos = fotos or []
    if len(fotos) > MAX_FOTOS:
        raise RegraNegocio(f"Envie no máximo {MAX_FOTOS} fotos")
    out = []
    for f in fotos:
        try:
            dados = base64.b64decode(f.get("conteudo") or "", validate=True)
        except (binascii.Error, ValueError):
            raise RegraNegocio("Foto ilegível") from None
        if not dados or len(dados) > MAX_FOTO_MB * 1024 * 1024:
            raise RegraNegocio(f"Cada foto pode ter até {MAX_FOTO_MB} MB")
        mime = _mime(dados)
        if mime is None:
            raise RegraNegocio("Envie fotos em JPG, PNG, WEBP ou HEIC")
        nome = (f.get("nome") or "foto").replace("\\", "/").split("/")[-1][:120]
        out.append((nome, mime, dados))
    return out


def _guardar_fotos(db: Session, chamado_id: int, fotos: list[tuple[str, str, bytes]]) -> list[int]:
    ids = []
    for nome, mime, dados in fotos:
        x = FotoPosVenda(chamado_id=chamado_id, nome=nome, mime=mime, tamanho=len(dados),
                         sha256=hashlib.sha256(dados).hexdigest(), dados=dados, criado_em=datetime.now())
        db.add(x)
        db.flush()
        ids.append(x.id)
    return ids


def responsavel(db: Session, coligada_id: int, setor: str) -> int | None:
    return db.scalar(select(FilaPosVenda.responsavel_id).where(FilaPosVenda.coligada_id == coligada_id,
                                                               FilaPosVenda.setor == setor))


def _nota_da_venda(db: Session, f) -> int | None:
    from app.modules.movimentos.models import Movimento
    if not f.movimento_id:
        return None
    return db.scalar(select(Movimento.id).where(Movimento.movimento_origem_id == f.movimento_id,
                                                Movimento.status != "CANCELADO").order_by(Movimento.id).limit(1))


def _abrir(db: Session, f, *, contato: str, assunto: str, descricao: str, motivo: str, item, canal: str = "PORTAL",
           prioridade: str | None = None, fotos: list | None = None) -> tuple:
    from app.modules.formalizacao.service import abrir_pendencia
    from app.modules.servicos import service as servicos
    from app.modules.servicos.models import Chamado
    setor = SETOR_DO_MOTIVO.get(motivo, "POS_VENDA")
    resp = responsavel(db, f.coligada_id, setor)
    nf = _nota_da_venda(db, f)
    c = Chamado(coligada_id=f.coligada_id, filial_id=f.filial_id, cliente_id=f.cliente_id, canal=canal, contato=contato[:120],
                assunto=assunto[:120], descricao=descricao, produto_id=item.produto_id if item else None,
                nf_origem_id=nf, formalizacao_id=f.id, motivo_codigo=motivo,
                prioridade=prioridade or PRIORIDADE_DO_MOTIVO.get(motivo, "MEDIA"), responsavel_id=resp)
    c = servicos.abrir_chamado(db, c)
    ids = _guardar_fotos(db, c.id, fotos or [])
    if ids:
        c.foto = f"{len(ids)} foto(s) enviada(s) pelo cliente — ver no pós-venda"
    garantia = servicos.elegibilidade(db, f.coligada_id, f.cliente_id, produto_id=c.produto_id, nf_origem_id=nf)
    garantia = {k: (v.isoformat() if isinstance(v, date) else v) for k, v in garantia.items()}
    pend = abrir_pendencia(db, f, setor, f"RECLAMACAO_{c.numero}"[:40], f"Chamado {c.numero}: {assunto}"[:255],
                           "Atender o cliente e registrar a solução no chamado",
                           criticidade="ALTA" if c.prioridade in ("ALTA", "CRITICA") else "MEDIA", responsavel_id=resp)
    pv = PosVenda(coligada_id=f.coligada_id, chamado_id=c.id, formalizacao_id=f.id, item=item.item if item else None,
                  setor=setor, garantia=garantia, pendencia_id=pend.id, criado_em=datetime.now())
    db.add(pv)
    if resp:
        from app.modules.workflow.notificacoes import notificar
        notificar(db, resp, "SERVICOS", f"Nova reclamação de cliente — chamado {c.numero}",
                  f"{assunto}. Venda {f.numero}" + (" · garantia elegível" if garantia.get("elegivel") else ""),
                  link="/comercial/pos-venda", severidade="AVISO", origem_tipo="CHAMADO", origem_id=c.id)
    db.flush()
    return c, pv


def reclamar(db: Session, ctx, f, dados: dict):
    """O cliente reclama de um item do pedido (ou do pedido todo), com motivo e fotos."""
    from app.modules.rastreio import etapas as et
    from app.modules.rastreio import service as sv
    from app.modules.servicos.v10 import MOTIVOS
    if f.estado not in et.VENDA_CONFIRMADA:
        raise RegraNegocio("A reclamação é aberta a partir de um pedido confirmado")
    motivo = dados.get("motivo")
    if motivo not in MOTIVOS_CLIENTE:
        raise RegraNegocio("Escolha o motivo da reclamação")
    descricao = (dados.get("descricao") or "").strip()
    if len(descricao) < 10:
        raise RegraNegocio("Conte o que aconteceu (10+ caracteres)")
    item = None
    if dados.get("item"):
        item = next((i for i in f.itens if i.item == dados["item"]), None)
        if item is None:
            raise RegraNegocio("Item não encontrado no pedido")
    fotos = ler_fotos(dados.get("fotos"))
    if motivo in ("DEFEITO_FABRICA", "AVARIA_TRANSPORTE", "ACABAMENTO") and not fotos:
        raise RegraNegocio("Envie ao menos uma foto: ela agiliza a análise com a fábrica")
    assunto = f"{MOTIVOS[motivo]}" + (f" — {item.descricao}" if item else "")
    c, pv = _abrir(db, f, contato=f"{ctx.conta.nome} <{ctx.conta.email}>", assunto=assunto, descricao=descricao,
                   motivo=motivo, item=item, fotos=fotos)
    prazo = f" O prazo para a solução é {c.prazo_resolucao:%d/%m/%Y}." if c.prazo_resolucao else ""
    sv.avisar(db, f, "RECLAMACAO", f"Recebemos sua solicitação nº {c.numero}",
              f"Recebemos o seu relato e o setor de {SETORES[pv.setor].lower()} já está cuidando dele.{prazo} "
              "Você acompanha tudo pelo portal, em Atendimento.")
    db.flush()
    return c, pv


def abrir_de_pesquisa(db: Session, ctx, f, pesquisa):
    """Nota de 0 a 6 na pesquisa vira chamado do pós-venda (com Serviços desligado, só fica a resposta)."""
    try:
        with db.begin_nested():
            c, _ = _abrir(db, f, contato=f"{ctx.conta.nome} <{ctx.conta.email}>",
                          assunto=f"Pesquisa de satisfação: nota {pesquisa.nota} ({pesquisa.momento.lower()})",
                          descricao=pesquisa.comentario or "Cliente insatisfeito na pesquisa", motivo="OUTRO", item=None,
                          prioridade="ALTA")
        return c
    except RegraNegocio:
        return None


# ---- equipe: fila, encaminhamento, reclamação à fábrica -------------------------------------------------------------

def visao(db: Session, pv: PosVenda, c=None) -> dict:
    from app.modules.formalizacao.models import Formalizacao
    from app.modules.servicos.models import Chamado
    from app.modules.cadastros.models import Parceiro
    c = c or db.get(Chamado, pv.chamado_id)
    f = db.get(Formalizacao, pv.formalizacao_id)
    item = next((i for i in f.itens if i.item == pv.item), None) if f and pv.item else None
    cli = db.get(Parceiro, c.cliente_id) if c else None
    fotos = list(db.scalars(select(FotoPosVenda.id).where(FotoPosVenda.chamado_id == pv.chamado_id)))
    recl = list(db.scalars(select(ReclamacaoFabrica).where(ReclamacaoFabrica.chamado_id == pv.chamado_id)))
    return {"id": pv.id, "origem": "CHAMADO", "chamado_id": c.id, "chamado": c.numero, "assunto": c.assunto,
            "descricao": c.descricao, "motivo": c.motivo_codigo, "estado": c.estado, "prioridade": c.prioridade,
            "aberto_em": c.aberto_em, "prazo_resolucao": c.prazo_resolucao,
            "atrasado": bool(c.prazo_resolucao and c.prazo_resolucao < datetime.now() and c.estado not in ("RESOLVIDO", "ENCERRADO", "CANCELADO")),
            "responsavel_id": c.responsavel_id, "setor": pv.setor, "setor_nome": SETORES.get(pv.setor, pv.setor),
            "cliente": cli.nome if cli else None, "formalizacao_id": pv.formalizacao_id, "venda": f.numero if f else None,
            "item": pv.item, "item_descricao": item.descricao if item else None, "garantia": pv.garantia,
            "fotos": fotos, "reincidente": c.reincidente,
            "reclamacoes_fabrica": [visao_reclamacao(r) for r in recl]}


def visao_reclamacao(r: ReclamacaoFabrica) -> dict:
    return {"id": r.id, "fornecedor_id": r.fornecedor_id, "ordem_id": r.ordem_id, "pedido_fabrica": r.pedido_fabrica,
            "descricao": r.descricao, "protocolo_fabrica": r.protocolo_fabrica, "prazo": r.prazo, "situacao": r.situacao,
            "resposta": r.resposta, "email": r.email_situacao, "criado_em": r.criado_em}


def fila(db: Session, coligada_id: int, setor: str | None = None, abertos: bool = True) -> dict:
    from app.modules.formalizacao.models import Formalizacao, Pendencia
    from app.modules.servicos.models import Chamado
    q = select(PosVenda, Chamado).join(Chamado, Chamado.id == PosVenda.chamado_id).where(PosVenda.coligada_id == coligada_id)
    if setor:
        q = q.where(PosVenda.setor == setor)
    if abertos:
        q = q.where(Chamado.estado.not_in(("ENCERRADO", "CANCELADO")))
    chamados = [visao(db, pv, c) for pv, c in db.execute(q.order_by(PosVenda.id.desc()).limit(300))]
    pend_ligadas = set(db.scalars(select(PosVenda.pendencia_id).where(PosVenda.coligada_id == coligada_id,
                                                                      PosVenda.pendencia_id.is_not(None))))
    qp = (select(Pendencia, Formalizacao).join(Formalizacao, Formalizacao.id == Pendencia.formalizacao_id)
          .where(Formalizacao.coligada_id == coligada_id, Pendencia.setor.in_(tuple(SETORES)),
                 Pendencia.tipo.in_(("OCORRENCIA_ENTREGA", "ASSISTENCIA")) | Pendencia.tipo.like("PREFERENCIA_%")))
    if setor:
        qp = qp.where(Pendencia.setor == setor)
    if abertos:
        qp = qp.where(Pendencia.estado.in_(("ABERTA", "EM_ANDAMENTO")))
    pendencias = [{"id": p.id, "origem": "PENDENCIA", "tipo": p.tipo, "descricao": p.descricao, "setor": p.setor,
                   "setor_nome": SETORES.get(p.setor, p.setor), "estado": p.estado, "criticidade": p.criticidade,
                   "aberta_em": p.aberta_em, "prazo": p.prazo, "responsavel_id": p.responsavel_id,
                   "formalizacao_id": f.id, "venda": f.numero}
                  for p, f in db.execute(qp.order_by(Pendencia.id.desc()).limit(300)) if p.id not in pend_ligadas]
    return {"chamados": chamados, "pendencias": pendencias,
            "resumo": {"chamados": len(chamados), "atrasados": sum(1 for x in chamados if x["atrasado"]),
                       "pendencias": len(pendencias),
                       "por_setor": {s: sum(1 for x in chamados if x["setor"] == s) + sum(1 for x in pendencias if x["setor"] == s)
                                     for s in SETORES}}}


def posvenda_da_empresa(db: Session, coligada_id: int, pid: int) -> PosVenda:
    pv = db.get(PosVenda, pid)
    if pv is None or pv.coligada_id != coligada_id:
        raise LookupError("Reclamação não encontrada")
    return pv


def encaminhar(db: Session, pv: PosVenda, setor: str, motivo: str | None) -> PosVenda:
    from app.modules.formalizacao.models import Formalizacao
    from app.modules.formalizacao.service import abrir_pendencia
    from app.modules.servicos import service as servicos
    from app.modules.servicos.models import Chamado
    if setor not in SETORES:
        raise RegraNegocio("Setor inválido")
    if setor == pv.setor:
        raise RegraNegocio("A reclamação já está neste setor")
    c = db.get(Chamado, pv.chamado_id)
    if c.estado in ("ENCERRADO", "CANCELADO"):
        raise RegraNegocio("Chamado encerrado")
    f = db.get(Formalizacao, pv.formalizacao_id)
    resp = responsavel(db, pv.coligada_id, setor)
    pv.setor, c.responsavel_id = setor, resp or c.responsavel_id
    pend = abrir_pendencia(db, f, setor, f"RECLAMACAO_{c.numero}"[:40], f"Chamado {c.numero}: {c.assunto}"[:255],
                           "Atender o cliente e registrar a solução no chamado", criticidade="ALTA", responsavel_id=resp)
    pv.pendencia_id = pend.id
    servicos.evento(db, c, "TRIAGEM", f"Encaminhado ao setor de {SETORES[setor].lower()}"
                    + (f": {motivo.strip()}" if motivo and motivo.strip() else ""))
    db.flush()
    return pv


def reclamar_fabrica(db: Session, pv: PosVenda, dados: dict, usuario_id: int) -> ReclamacaoFabrica:
    """Abre a reclamação com a fábrica do item (o fornecedor e o pedido saem da venda); e-mail com SMTP."""
    from app.modules.cadastros.models import Parceiro
    from app.modules.formalizacao.models import Formalizacao
    from app.modules.servicos import service as servicos
    from app.modules.servicos.models import Chamado
    from app.modules.tesouraria.service import _email_parceiro
    c = db.get(Chamado, pv.chamado_id)
    f = db.get(Formalizacao, pv.formalizacao_id)
    item = next((i for i in f.itens if i.item == pv.item), None) if pv.item else None
    docs = [d for d in f.documentos if d.tipo == "PEDIDO_COMPRA"
            and (not pv.item or (d.observacao or "").startswith(f"Item {pv.item} ·") or not (d.observacao or "").startswith("Item "))]
    ordem_id = next((d.registro_id for d in docs if d.sistema_dono == "ERP" and d.registro_id), None)
    fornecedor_id = dados.get("fornecedor_id") or (item.fornecedor_id if item else None)
    if not fornecedor_id and ordem_id:
        from app.modules.compras.models import OrdemCompra
        oc = db.get(OrdemCompra, ordem_id)
        fornecedor_id = oc.fornecedor_id if oc else None
    forn = db.get(Parceiro, fornecedor_id) if fornecedor_id else None
    if forn is None or forn.coligada_id not in (None, pv.coligada_id):
        raise RegraNegocio("Informe a fábrica/fornecedor da reclamação")
    descricao = (dados.get("descricao") or "").strip()
    if len(descricao) < 10:
        raise RegraNegocio("Descreva o problema para a fábrica (10+ caracteres)")
    r = ReclamacaoFabrica(coligada_id=pv.coligada_id, chamado_id=c.id, fornecedor_id=forn.id, ordem_id=ordem_id,
                          pedido_fabrica=(dados.get("pedido_fabrica") or (docs[0].identificador if docs else None)),
                          descricao=descricao, prazo=dados.get("prazo"), criado_em=datetime.now(), criado_por_id=usuario_id)
    if dados.get("enviar_email") and forn.email:
        fotos = db.scalar(select(FotoPosVenda.id).where(FotoPosVenda.chamado_id == c.id).limit(1))
        ok = _email_parceiro(forn.email, f"Reclamação de cliente — pedido {r.pedido_fabrica or ''}".strip(),
                             f"Prezados,\n\nRegistramos uma reclamação de cliente sobre o pedido {r.pedido_fabrica or '(sem número)'}"
                             + (f", item {item.descricao}" if item else "") + f".\n\n{descricao}\n\n"
                             + ("Temos fotos do problema e podemos enviá-las.\n\n" if fotos else "")
                             + "Aguardamos o protocolo e a proposta de solução.\n")
        r.email_situacao = "ENVIADO" if ok else "FALHOU"
        r.situacao = "ENVIADA" if ok else "ABERTA"
    db.add(r)
    servicos.evento(db, c, "TRIAGEM", "Acionamos a fábrica para resolver o seu caso")
    db.flush()
    return r


def atualizar_reclamacao(db: Session, r: ReclamacaoFabrica, dados: dict) -> ReclamacaoFabrica:
    situacao = dados.get("situacao") or r.situacao
    if situacao not in ("ABERTA", "ENVIADA", "RESPONDIDA", "RESOLVIDA"):
        raise RegraNegocio("Situação inválida")
    if situacao in ("RESPONDIDA", "RESOLVIDA") and not (dados.get("resposta") or r.resposta):
        raise RegraNegocio("Registre a resposta da fábrica")
    for k in ("protocolo_fabrica", "resposta", "prazo"):
        if dados.get(k) is not None:
            setattr(r, k, dados[k])
    r.situacao, r.atualizado_em = situacao, datetime.now()
    db.flush()
    return r


def foto(db: Session, fid: int) -> FotoPosVenda:
    x = db.get(FotoPosVenda, fid)
    if x is None:
        raise LookupError("Foto não encontrada")
    return x
