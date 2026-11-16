"""Regras do portal de fornecedores (ERP-0055 a ERP-0062).

O Compras é de outra frente: o portal **não escreve** nas tabelas dele. Proposta, declínio, confirmação da OC,
follow-up e nota em três vias passam pelas funções existentes (`compras.sourcing.registrar_proposta`,
`sourcing.declinar`, `compras.execucao.confirmar`, `execucao.registrar_followup`, `execucao.registrar_nota`); o resto é
leitura filtrada pelo parceiro da conta externa.
"""
import hashlib
import json
from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, chave_nfe_valida, q
from app.modules.cadastros import mestres
from app.modules.cadastros.mestres_models import DocumentoFornecedor
from app.modules.compras import execucao, sourcing
from app.modules.compras import service as compras
from app.modules.compras.models import (OC_ABERTAS, Cotacao, NotaFornecedor, OrdemCompra, Requisicao, Rfq,
                                        RfqConvidado)
from app.modules.core.models import Filial
from app.modules.financeiro.models import PAGAR, Baixa, Titulo
from app.modules.portal_cliente.contas import ContextoPortal
from app.modules.portal_fornecedor.models import (AvisoEmbarque, DocumentoEnviado, MensagemPortal, NotaEnviada,
                                                  OcorrenciaFornecimento, PerfilFornecedor, VolumeAviso)
from app.security import agora

TIPOS_DOCUMENTO = ("CND_FEDERAL", "FGTS", "TRABALHISTA", "ESTADUAL", "MUNICIPAL", "CONTRATO_SOCIAL", "ALVARA", "OUTRO")
CAMPOS_BANCARIOS = ("banco", "agencia", "conta", "chave_pix")
MAX_ARQUIVO = 5 * 1024 * 1024
RFQ_RESPONDE = ("ENVIADA",)


# ---- cadastro e onboarding (ERP-0055) ---------------------------------------------------------

def perfil(db: Session, parceiro_id: int) -> PerfilFornecedor:
    p = db.scalar(select(PerfilFornecedor).where(PerfilFornecedor.parceiro_id == parceiro_id))
    if p is None:
        p = PerfilFornecedor(parceiro_id=parceiro_id)
        db.add(p)
        db.flush()
    return p


def _mascarar(valor: str | None) -> str | None:
    return None if not valor else ("•" * max(0, len(valor) - 4)) + valor[-4:]


def cadastro(db: Session, ctx: ContextoPortal) -> dict:
    from app.modules.compras.models import CategoriaCompra, HomologacaoCategoria
    from app.modules.portal_cliente.models import AlteracaoCadastro
    p, pf = ctx.parceiro, perfil(db, ctx.parceiro.id)
    h = mestres.homologacao(db, p.id)
    categorias = db.execute(select(HomologacaoCategoria, CategoriaCompra).join(
        CategoriaCompra, CategoriaCompra.id == HomologacaoCategoria.categoria_id).where(
        HomologacaoCategoria.fornecedor_id == p.id, HomologacaoCategoria.coligada_id == ctx.coligada.id))
    docs = db.scalars(select(DocumentoFornecedor).where(DocumentoFornecedor.parceiro_id == p.id)
                      .order_by(DocumentoFornecedor.tipo))
    enviados = db.scalars(select(DocumentoEnviado).where(DocumentoEnviado.parceiro_id == p.id)
                          .order_by(DocumentoEnviado.id.desc()))
    pendente = db.scalar(select(AlteracaoCadastro).where(AlteracaoCadastro.parceiro_id == p.id,
                                                         AlteracaoCadastro.status == "PENDENTE"))
    return {
        "contexto": {"fornecedor_logado": ctx.conta.nome, "empresa_contratante": ctx.coligada.razao_social,
                     "contato_autorizado": pf.contato_autorizado, "ultimo_acesso": ctx.conta.ultimo_acesso,
                     "situacao_homologacao": h.situacao if h else "NAO_HOMOLOGADO",
                     "acordo_de_confidencialidade": pf.nda_aceito_em},
        "cnpj": p.cpf_cnpj, "razao_social": p.nome, "inscricao_estadual": p.inscricao_estadual, "email_principal": p.email,
        "telefone": p.telefone, "segmento_atuacao": pf.segmento_atuacao, "representante": pf.representante,
        "contato_autorizado": pf.contato_autorizado,
        "dados_bancarios": {"banco": pf.banco, "agencia": pf.agencia, "conta": _mascarar(pf.conta),
                            "chave_pix": _mascarar(pf.chave_pix)},
        "sem_conflito_interesse": pf.sem_conflito_interesse, "declaracao_conflito": pf.declaracao_conflito,
        "nda_aceito_em": pf.nda_aceito_em,
        "homologacao": None if h is None else {"situacao": h.situacao, "validade": h.validade,
                                               "bloqueio_compra": h.bloqueio_compra,
                                               "bloqueio_pagamento": h.bloqueio_pagamento},
        "homologacoes_categoria": [{"categoria": c.nome, "status": hc.status, "validade": hc.validade}
                                   for hc, c in categorias],
        "certidoes": [{"id": d.id, "tipo": d.tipo, "numero": d.numero, "emissao": d.emissao, "validade": d.validade,
                       "situacao": mestres.situacao_documento(d)} for d in docs],
        "documentos_enviados": [visao_documento(d) for d in enviados],
        "alteracao_pendente": None if pendente is None else {"id": pendente.id, "dados": list(json.loads(pendente.dados)),
                                                             "criado_em": pendente.criado_em},
    }


def salvar_perfil(db: Session, ctx: ContextoPortal, dados) -> PerfilFornecedor:
    pf = perfil(db, ctx.parceiro.id)
    if dados.email_principal:
        ctx.parceiro.email = dados.email_principal
    if dados.telefone is not None:
        ctx.parceiro.telefone = dados.telefone or None
    for k in ("segmento_atuacao", "representante", "contato_autorizado"):
        if getattr(dados, k) is not None:
            setattr(pf, k, getattr(dados, k) or None)
    if dados.sem_conflito_interesse is not None:
        if dados.sem_conflito_interesse is False and len((dados.declaracao_conflito or "").strip()) < 10:
            raise RegraNegocio("Descreva o conflito de interesse declarado")
        pf.sem_conflito_interesse, pf.declaracao_conflito = dados.sem_conflito_interesse, dados.declaracao_conflito
    if dados.aceito_nda and pf.nda_aceito_em is None:
        pf.nda_aceito_em = agora()
    db.flush()
    return pf


def aplicar_alteracao(db: Session, parceiro_id: int, dados: dict) -> None:
    """Chamado pela retaguarda ao aprovar a alteração cadastral do fornecedor (dados bancários)."""
    pf = perfil(db, parceiro_id)
    for k, v in dados.items():
        if k in CAMPOS_BANCARIOS:
            setattr(pf, k, v)


def enviar_documento(db: Session, ctx: ContextoPortal, dados, conteudo: bytes) -> DocumentoEnviado:
    if dados.tipo not in TIPOS_DOCUMENTO:
        raise RegraNegocio("Tipo de documento inválido")
    if not conteudo:
        raise RegraNegocio("Arquivo vazio")
    if len(conteudo) > MAX_ARQUIVO:
        raise RegraNegocio("Arquivo maior que 5 MB")
    if dados.validade and dados.validade < date.today():
        raise RegraNegocio("Documento já vencido: envie a versão vigente")
    if dados.emissao and dados.emissao > date.today():
        raise RegraNegocio("Emissão no futuro")
    if dados.emissao and dados.validade and dados.validade < dados.emissao:
        raise RegraNegocio("Validade anterior à emissão")
    d = DocumentoEnviado(conta_id=ctx.conta.id, parceiro_id=ctx.parceiro.id, tipo=dados.tipo, numero=dados.numero,
                         emissao=dados.emissao, validade=dados.validade, arquivo_nome=dados.arquivo_nome,
                         arquivo_tipo=dados.arquivo_tipo or "application/octet-stream",
                         sha256=hashlib.sha256(conteudo).hexdigest(), arquivo=conteudo, status="PENDENTE")
    db.add(d)
    db.flush()
    return d


def decidir_documento(db: Session, d: DocumentoEnviado, aprovar: bool, motivo: str | None, usuario_id: int) -> DocumentoEnviado:
    """Aprovado, o documento entra no cadastro de documentos do fornecedor (ERP-0013) com o arquivo."""
    if d.status != "PENDENTE":
        raise RegraNegocio("Documento já analisado")
    if not aprovar and len((motivo or "").strip()) < 5:
        raise RegraNegocio("Informe o motivo da rejeição")
    if aprovar:
        doc = DocumentoFornecedor(parceiro_id=d.parceiro_id, tipo=d.tipo, numero=d.numero, emissao=d.emissao,
                                  validade=d.validade, obrigatorio=d.tipo != "OUTRO", arquivo_nome=d.arquivo_nome,
                                  arquivo_tipo=d.arquivo_tipo, arquivo=d.arquivo)
        db.add(doc)
        db.flush()
        d.documento_cadastro_id = doc.id
    d.status, d.motivo, d.decidido_por = ("APROVADO" if aprovar else "REJEITADO"), motivo, usuario_id
    db.flush()
    return d


def visao_documento(d: DocumentoEnviado) -> dict:
    return {"id": d.id, "tipo": d.tipo, "numero": d.numero, "arquivo": d.arquivo_nome, "data_emissao": d.emissao,
            "validade": d.validade, "status": d.status, "motivo": d.motivo, "sha256": d.sha256, "enviado_em": d.criado_em}


# ---- RFQs e propostas (ERP-0056, ERP-0057) ----------------------------------------------------------

def _rfqs(ctx: ContextoPortal):
    return select(Rfq, RfqConvidado).join(RfqConvidado, RfqConvidado.rfq_id == Rfq.id).where(
        RfqConvidado.fornecedor_id == ctx.parceiro.id, Rfq.filial_id.in_(ctx.filiais_ids), Rfq.status != "RASCUNHO")


def rfqs(db: Session, ctx: ContextoPortal) -> list[dict]:
    return [visao_rfq(db, ctx, r, c, detalhe=False) for r, c in db.execute(_rfqs(ctx).order_by(Rfq.id.desc()))]


def rfq_do_fornecedor(db: Session, ctx: ContextoPortal, rfq_id: int) -> tuple[Rfq, RfqConvidado]:
    linha = db.execute(_rfqs(ctx).where(Rfq.id == rfq_id)).first()
    if linha is None:
        raise LookupError("RFQ não encontrada")
    return linha[0], linha[1]


def _minha_proposta(db: Session, rfq: Rfq, parceiro_id: int) -> Cotacao | None:
    return db.scalar(select(Cotacao).where(Cotacao.rfq_id == rfq.id, Cotacao.fornecedor_id == parceiro_id,
                                           Cotacao.situacao == "VALIDA").order_by(Cotacao.id.desc()))


def visao_rfq(db: Session, ctx: ContextoPortal, rfq: Rfq, conv: RfqConvidado, detalhe: bool = True) -> dict:
    prop = _minha_proposta(db, rfq, ctx.parceiro.id)
    pode = rfq.status in RFQ_RESPONDE and conv.status_resposta == "CONVIDADO" and date.today() <= rfq.prazo_resposta
    d = {"id": rfq.id, "convite_cotacao": rfq.numero, "data_recebimento": conv.data_convite,
         "prazo_resposta": rfq.prazo_resposta, "status_rfq": rfq.status, "status_resposta": conv.status_resposta,
         "rodada": rfq.rodada_atual, "moeda": rfq.moeda, "pode_responder": pode,
         "minha_proposta": None if prop is None else {"id": prop.id, "valor_total": prop.valor_total,
                                                      "valor_ipi": prop.valor_ipi, "validade": prop.validade,
                                                      "prazo_entrega_dias": prop.prazo_entrega_dias,
                                                      "vencedora": prop.vencedora, "rodada": prop.rodada}}
    if detalhe:
        from app.modules.cadastros.models import Produto
        req = db.get(Requisicao, rfq.requisicao_id)
        itens = []
        for i in compras.itens_a_comprar(req).values():
            prod = db.get(Produto, i.produto_id) if i.produto_id else None
            itens.append({"requisicao_item_id": i.id, "sku": prod.codigo if prod else None, "especificacao": i.descricao,
                          "qtd": i.quantidade_comprar, "unidade": i.unidade})
        d.update({"itens_solicitados": itens, "termos_de_fornecimento": rfq.condicoes_comerciais,
                  "especificacao_tecnica": rfq.especificacao_tecnica, "modelo_proposta": rfq.modelo_proposta,
                  "esclarecimentos": mensagens(db, "RFQ", rfq.id, ctx.parceiro.id)})
    return d


def enviar_proposta(db: Session, ctx: ContextoPortal, rfq: Rfq, dados) -> Cotacao:
    """Registra a proposta pelo Compras (`sourcing.registrar_proposta`): mesma validação da proposta digitada."""
    fator = (Decimal(100) - dados.desconto_percentual) / Decimal(100)
    itens = [SimpleNamespace(requisicao_item_id=i.requisicao_item_id, preco_unitario=q(i.preco_unitario * fator, 4),
                             aliquota_ipi=i.aliquota_ipi, aliquota_icms=i.aliquota_icms) for i in dados.itens]
    ids = [i.requisicao_item_id for i in dados.itens]
    if len(ids) != len(set(ids)):
        raise RegraNegocio("Item repetido na proposta")
    proposta = SimpleNamespace(
        fornecedor_id=ctx.parceiro.id, condicao_pagamento_id=dados.condicao_pagamento_id,
        forma_pagamento=dados.forma_pagamento, prazo_entrega_dias=dados.prazo_entrega_dias,
        valor_frete=dados.valor_frete, validade=dados.validade, moeda=dados.moeda,
        condicoes_garantia=dados.condicoes_garantia, arquivo_nome=dados.arquivo_nome,
        observacao=(f"Portal do fornecedor ({ctx.conta.email})" + (f" · {dados.observacao}" if dados.observacao else "")
                    + (f" · desconto {dados.desconto_percentual}%" if dados.desconto_percentual else ""))[:255],
        itens=itens)
    from app.modules.portal_fornecedor.dominio05 import exigir_documentos
    exigir_documentos(db, ctx.parceiro.id, db.get(Requisicao, rfq.requisicao_id).categoria_id)  # v5 05-02
    cot = sourcing.registrar_proposta(db, rfq, proposta, None)
    db.flush()
    return cot


def declinar(db: Session, ctx: ContextoPortal, rfq: Rfq, motivo: str) -> Rfq:
    r = sourcing.declinar(db, rfq, ctx.parceiro.id, f"Pelo portal: {motivo}", None)
    db.flush()
    return r


# ---- mensagens (esclarecimentos e ocorrências) ---------------------------------------------------

def mensagens(db: Session, contexto: str, referencia_id: int, parceiro_id: int) -> list[dict]:
    return [{"id": m.id, "autor": m.autor, "autor_nome": m.autor_nome, "data": m.data, "conteudo": m.conteudo}
            for m in db.scalars(select(MensagemPortal).where(
                MensagemPortal.contexto == contexto, MensagemPortal.referencia_id == referencia_id,
                MensagemPortal.parceiro_id == parceiro_id).order_by(MensagemPortal.id))]


def nova_mensagem(db: Session, contexto: str, referencia_id: int, parceiro_id: int, autor: str, autor_nome: str,
                  conteudo: str) -> MensagemPortal:
    m = MensagemPortal(contexto=contexto, referencia_id=referencia_id, parceiro_id=parceiro_id, autor=autor,
                       autor_nome=autor_nome[:120], data=agora(), conteudo=conteudo)
    db.add(m)
    db.flush()
    return m


# ---- pedidos recebidos e confirmação de entrega (ERP-0058, ERP-0059) ---------------------------------

def _ocs(ctx: ContextoPortal):
    return select(OrdemCompra).where(OrdemCompra.fornecedor_id == ctx.parceiro.id,
                                     OrdemCompra.filial_id.in_(ctx.filiais_ids))


def ordens(db: Session, ctx: ContextoPortal) -> list[dict]:
    return [visao_oc(db, o, detalhe=False) for o in db.scalars(_ocs(ctx).order_by(OrdemCompra.id.desc()).limit(300))]


def oc_do_fornecedor(db: Session, ctx: ContextoPortal, oc_id: int) -> OrdemCompra:
    o = db.scalar(_ocs(ctx).where(OrdemCompra.id == oc_id))
    if o is None:
        raise LookupError("Pedido de compra não encontrado")
    return o


def visao_oc(db: Session, o: OrdemCompra, detalhe: bool = True) -> dict:
    from app.modules.estoque.models import LocalEstoque
    filial = db.get(Filial, o.filial_id)
    local = db.get(LocalEstoque, o.local_id) if o.local_id else None
    d = {"id": o.id, "numero_oc": o.numero, "data_emissao": o.data_emissao, "valor_total": o.valor_total,
         "moeda": o.moeda, "status": o.status, "status_confirmacao": o.confirmacao,
         "data_entrega_prevista": o.data_prometida, "eta_fonte": o.eta_fonte, "eta_estimada": o.eta_fonte in (None, "ESTIMADA"), "empresa": filial.razao_social if filial else None,
         "pode_confirmar": o.status == "EMITIDA" and o.confirmacao == "PENDENTE",
         "pode_avisar_embarque": o.status in OC_ABERTAS and o.confirmacao == "CONFIRMADA"}
    if detalhe:
        endereco = ", ".join(x for x in (filial.logradouro, filial.numero, filial.bairro,
                                         f"{filial.cidade}/{filial.uf}", filial.cep) if x) if filial else ""
        d.update({
            "local_entrega": f"{local.descricao} — {endereco}" if local else endereco,
            "itens_contratados": [{"id": i.id, "item": i.item, "sku": None, "descricao": i.descricao, "unidade": i.unidade,
                                   "quantidade": i.quantidade, "preco": i.preco_unitario, "aliquota_ipi": i.aliquota_ipi,
                                   "entrega_prometida": i.data_prevista, "recebida": i.quantidade_recebida,
                                   "pendente": i.saldo_pendente} for i in o.itens],
            "avisos_embarque": [visao_aviso(a) for a in db.scalars(select(AvisoEmbarque).where(
                AvisoEmbarque.ordem_id == o.id).order_by(AvisoEmbarque.id.desc()))],
        })
        from app.modules.cadastros.models import Produto
        for linha, item in zip(d["itens_contratados"], o.itens):
            prod = db.get(Produto, item.produto_id) if item.produto_id else None
            linha["sku"] = prod.codigo if prod else None
    return d


def confirmar_oc(db: Session, ctx: ContextoPortal, o: OrdemCompra, dados) -> OrdemCompra:
    if dados.confirmada and o.requisicao_id:
        from app.modules.portal_fornecedor.dominio05 import exigir_documentos
        exigir_documentos(db, ctx.parceiro.id, db.get(Requisicao, o.requisicao_id).categoria_id)  # v5 05-02
    obs = " · ".join(x for x in (f"Responsável: {dados.responsavel}" if dados.responsavel else None,
                                 dados.observacao, f"Portal ({ctx.conta.email})") if x)
    r = execucao.confirmar(db, o, SimpleNamespace(confirmada=dados.confirmada, data_prometida=dados.data_prometida,
                                                  observacao=dados.observacao if not dados.confirmada else obs[:300]), None)
    db.flush()
    return r


def avisar_embarque(db: Session, ctx: ContextoPortal, o: OrdemCompra, dados) -> AvisoEmbarque:
    if o.status not in OC_ABERTAS or o.confirmacao != "CONFIRMADA":
        raise RegraNegocio("Confirme o pedido antes de avisar o embarque")
    if dados.data_expedicao > date.today():
        raise RegraNegocio("Data de expedição no futuro: avise depois de expedir")
    if dados.data_expedicao < o.data_emissao:
        raise RegraNegocio("Expedição anterior à emissão do pedido")
    if dados.previsao_chegada < dados.data_expedicao:
        raise RegraNegocio("Previsão de chegada anterior à expedição")
    for nome, chave in (("CT-e", dados.chave_cte), ("NF-e", dados.chave_nfe)):
        if chave and not chave_nfe_valida(chave):
            raise RegraNegocio(f"Chave do {nome} inválida")
    if dados.chave_nfe and dados.chave_nfe[6:20] != (ctx.parceiro.cpf_cnpj or "").zfill(14):
        raise RegraNegocio("A NF-e informada não é deste fornecedor")
    if dados.itens_volume:
        if len(dados.itens_volume) != dados.volumes:
            raise RegraNegocio(f"Quantidade de volumes ({dados.volumes}) diferente dos volumes detalhados "
                               f"({len(dados.itens_volume)})")
        soma = sum((v.peso for v in dados.itens_volume), ZERO)
        if abs(soma - dados.peso_bruto) > Decimal("0.5"):
            raise RegraNegocio(f"Peso bruto ({dados.peso_bruto}) não fecha com a soma dos volumes ({soma})")
    a = AvisoEmbarque(conta_id=ctx.conta.id, parceiro_id=ctx.parceiro.id, ordem_id=o.id,
                      data_expedicao=dados.data_expedicao, previsao_chegada=dados.previsao_chegada,
                      transportadora=dados.transportadora, chave_cte=dados.chave_cte, volumes=dados.volumes,
                      peso_bruto=dados.peso_bruto, numero_rastreio=dados.numero_rastreio, chave_nfe=dados.chave_nfe,
                      nota_xml=dados.nota_xml, status="ENVIADO", container_codigo=(dados.container_codigo or "").upper() or None,
                      booking=dados.booking, previsao_estimada=dados.previsao_estimada)
    for v in dados.itens_volume:
        a.itens_volume.append(VolumeAviso(identificador=v.identificador, peso=v.peso, dimensoes=v.dimensoes,
                                          conteudo=v.conteudo))
    db.add(a)
    texto = (f"Aviso de embarque pelo portal: expedido em {dados.data_expedicao:%d/%m/%Y} por {dados.transportadora}, "
             f"{dados.volumes} volume(s), {dados.peso_bruto} kg, chegada prevista {dados.previsao_chegada:%d/%m/%Y}"
             + (f", rastreio {dados.numero_rastreio}" if dados.numero_rastreio else ""))
    reprograma = o.data_prometida is None or dados.previsao_chegada != o.data_prometida
    execucao.registrar_followup(db, o, SimpleNamespace(
        tipo="REPROGRAMACAO" if reprograma else "CONTATO", ocorrencia=texto[:500],
        nova_previsao=dados.previsao_chegada if reprograma else None, escalonado_para=None), None)
    db.flush()
    # claude-2 — V10 pacote A (V10-CPR-03): o aviso de embarque vira remessa da OC sozinho (reação ao evento)
    from app.modules.compras.remessas_v10 import publicar_aviso
    publicar_aviso(db, o, a)

    # V10-LOG-01: container/booking -> carga do container (uma vez) e ETA com fonte para Compras e Comercial
    from app.modules.logistica import service as logistica
    fonte = "ESTIMADA" if dados.previsao_estimada else "AVISO_FORNECEDOR"
    o.eta_fonte, o.eta_atualizada_em = fonte, datetime.now()
    logistica.associar_aviso_container(db, a, o, tipo=getattr(dados, "container_tipo", None))
    from app.modules.integracoes import reacoes
    reacoes.processar_agora(db, "container_eta_changed")
    return a


def visao_aviso(a: AvisoEmbarque) -> dict:
    return {"id": a.id, "data_expedicao": a.data_expedicao, "previsao_chegada": a.previsao_chegada,
            "transportadora": a.transportadora, "ct_e": a.chave_cte, "volumes": a.volumes, "peso_bruto": a.peso_bruto,
            "numero_rastreio": a.numero_rastreio, "nota_fiscal": a.chave_nfe, "status": a.status,
            "container": a.container_codigo, "booking": a.booking, "previsao_estimada": a.previsao_estimada,
            "itens_volume": [{"id": v.identificador, "peso": v.peso, "dimensoes": v.dimensoes, "conteudo": v.conteudo}
                             for v in a.itens_volume]}


# ---- NF-e do fornecedor (ERP-0060) ------------------------------------------------------------

def registrar_nota(db: Session, ctx: ContextoPortal, o: OrdemCompra, dados, danfe: bytes | None) -> NotaEnviada:
    """A nota entra na conferência em três vias do Compras (`execucao.registrar_nota`); o portal guarda XML e DANFE."""
    if dados.xml and dados.chave and dados.chave not in dados.xml:
        raise RegraNegocio("O XML enviado não corresponde à chave informada")
    if danfe and len(danfe) > MAX_ARQUIVO:
        raise RegraNegocio("DANFE maior que 5 MB")
    nota = execucao.registrar_nota(db, o, SimpleNamespace(
        entrada_xml_id=None, numero=dados.numero, serie=dados.serie, chave=dados.chave, emissao=dados.emissao,
        condicao_pagamento_id=None, natureza_id=None, valor_frete=dados.valor_frete, valor_total=dados.valor_total,
        itens=dados.itens), None)
    e = NotaEnviada(conta_id=ctx.conta.id, parceiro_id=ctx.parceiro.id, ordem_id=o.id, nota_id=nota.id,
                    chave=dados.chave, xml=dados.xml, danfe_nome=dados.danfe_nome if danfe else None, danfe=danfe)
    db.add(e)
    db.flush()
    return e


def notas(db: Session, ctx: ContextoPortal) -> list[dict]:
    linhas = db.scalars(select(NotaFornecedor).where(NotaFornecedor.fornecedor_id == ctx.parceiro.id,
                                                     NotaFornecedor.filial_id.in_(ctx.filiais_ids))
                        .order_by(NotaFornecedor.id.desc()).limit(300))
    return [visao_nota(db, n) for n in linhas]


def nota_do_fornecedor(db: Session, ctx: ContextoPortal, nota_id: int) -> NotaFornecedor:
    n = db.get(NotaFornecedor, nota_id)
    if n is None or n.fornecedor_id != ctx.parceiro.id or n.filial_id not in ctx.filiais_ids:
        raise LookupError("Nota não encontrada")
    return n


def visao_nota(db: Session, n: NotaFornecedor) -> dict:
    oc = db.get(OrdemCompra, n.ordem_id)
    enviada = db.scalar(select(NotaEnviada).where(NotaEnviada.nota_id == n.id))
    itens_oc = {i.id: i for i in oc.itens} if oc else {}
    return {"id": n.id, "chave_nf_e": n.chave, "numero": n.numero, "serie": n.serie, "data_emissao": n.emissao,
            "oc_referenciada": oc.numero if oc else None, "ordem_id": n.ordem_id, "valor_total": n.valor_total,
            "status_integracao": n.status, "enviada_pelo_portal": enviada is not None,
            "tem_xml": bool(enviada and enviada.xml), "tem_danfe": bool(enviada and enviada.danfe_nome),
            "itens_nf": [{"codigo": itens_oc[i.oc_item_id].descricao if i.oc_item_id in itens_oc else None,
                          "qtd": i.quantidade, "valor": i.valor_total} for i in n.itens]}


# ---- ocorrências (ERP-0061) ---------------------------------------------------------------------

def abrir_ocorrencia(db: Session, ctx: ContextoPortal, o: OrdemCompra, dados) -> OcorrenciaFornecimento:
    if dados.data_ocorrencia > date.today():
        raise RegraNegocio("Data da ocorrência no futuro")
    if dados.prazo and dados.prazo < date.today():
        raise RegraNegocio("Prazo de solução já passou")
    if dados.tipo == "ATRASO" and not dados.prazo:
        raise RegraNegocio("Atraso exige a nova data (prazo) para a entrega")
    oc = OcorrenciaFornecimento(conta_id=ctx.conta.id, parceiro_id=ctx.parceiro.id, coligada_id=ctx.coligada.id,
                                ordem_id=o.id, tipo=dados.tipo, descricao=dados.descricao,
                                data_ocorrencia=dados.data_ocorrencia, proposta_solucao=dados.proposta_solucao,
                                responsavel_resolucao=dados.responsavel_resolucao, prazo=dados.prazo,
                                fotos=json.dumps(dados.fotos) if dados.fotos else None, status="ABERTA")
    db.add(oc)
    db.flush()
    if o.status in OC_ABERTAS:  # entra no acompanhamento da OC do Compras
        atraso = dados.tipo == "ATRASO"
        execucao.registrar_followup(db, o, SimpleNamespace(
            tipo="REPROGRAMACAO" if atraso else "CONTATO",
            ocorrencia=f"Ocorrência {oc.id} ({dados.tipo}) pelo portal: {dados.descricao}"[:500],
            nova_previsao=dados.prazo if atraso else None, escalonado_para=None), None)
    db.flush()
    return oc


def visao_ocorrencia(db: Session, oc: OcorrenciaFornecimento) -> dict:
    o = db.get(OrdemCompra, oc.ordem_id)
    from app.modules.cadastros.models import Parceiro
    p = db.get(Parceiro, oc.parceiro_id)
    return {"id": oc.id, "pedido": o.numero if o else None, "ordem_id": oc.ordem_id, "fornecedor": p.nome if p else None,
            "tipo_ocorrencia": oc.tipo, "descricao": oc.descricao, "data_ocorrencia": oc.data_ocorrencia,
            "proposta_solucao": oc.proposta_solucao, "responsavel_resolucao": oc.responsavel_resolucao,
            "prazo": oc.prazo, "fotos": json.loads(oc.fotos) if oc.fotos else [], "status": oc.status,
            "solucao": oc.solucao, "mensagens": mensagens(db, "OCORRENCIA", oc.id, oc.parceiro_id)}


def resolver_ocorrencia(db: Session, oc: OcorrenciaFornecimento, solucao: str) -> OcorrenciaFornecimento:
    if oc.status == "RESOLVIDA":
        raise RegraNegocio("Ocorrência já resolvida")
    oc.status, oc.solucao, oc.resolvida_em = "RESOLVIDA", solucao, agora()
    db.flush()
    return oc


# ---- pagamentos (ERP-0062) ------------------------------------------------------------------------

def pagamentos(db: Session, ctx: ContextoPortal) -> list[dict]:
    h = mestres.homologacao(db, ctx.parceiro.id)
    bloqueio = h.motivo_bloqueio or "Pagamentos bloqueados pela empresa" if h and h.bloqueio_pagamento else None
    titulos = db.scalars(select(Titulo).where(Titulo.parceiro_id == ctx.parceiro.id, Titulo.tipo == PAGAR,
                                              Titulo.filial_id.in_(ctx.filiais_ids), Titulo.status != "CANCELADO")
                         .order_by(Titulo.vencimento.desc()).limit(300))
    saida = []
    for t in titulos:
        nota = oc = None
        if t.origem == execucao.ORIGEM_NOTA:
            nota = db.get(NotaFornecedor, t.origem_id)
            oc = db.get(OrdemCompra, nota.ordem_id) if nota else None
        elif t.origem == compras.ORIGEM_OC:
            oc = db.get(OrdemCompra, t.origem_id)
        aviso = bloqueio or (f"Nota {nota.numero} em divergência na conferência" if nota and nota.status == "DIVERGENTE"
                             else None)
        baixas = list(db.scalars(select(Baixa).where(Baixa.titulo_id == t.id, Baixa.estornada.is_(False))))
        saida.append({
            "id": t.id, "titulo_a_pagar": f"{t.prefixo}{t.numero}/{t.parcela}",
            "nota_vinculada": f"{nota.numero}/{nota.serie}" if nota else None, "oc": oc.numero if oc else None,
            "vencimento": t.vencimento, "data_prevista": t.data_previsao_baixa, "valor_aprovado": t.valor,
            "valor_pago": q(sum((b.valor_movimento for b in baixas), ZERO)), "saldo": t.saldo,
            "status_financeiro": t.status, "aviso_de_bloqueio": aviso,
            "comprovante_liberado": [{"data": b.data, "valor": b.valor_movimento, "forma": b.forma_pagamento,
                                      "documento": b.numero_documento} for b in baixas]})
    return saida


def contexto_painel(db: Session, ctx: ContextoPortal) -> dict:
    """Resumo da tela inicial do portal: RFQs abertas, OCs a confirmar, ocorrências e próximos pagamentos."""
    rfq = [r for r in rfqs(db, ctx) if r["pode_responder"]]
    ocs = ordens(db, ctx)
    paga = [p for p in pagamentos(db, ctx) if p["status_financeiro"] in ("ABERTO", "PARCIAL")]
    abertas = db.scalar(select(OcorrenciaFornecimento.id).where(OcorrenciaFornecimento.parceiro_id == ctx.parceiro.id,
                                                                OcorrenciaFornecimento.status != "RESOLVIDA").limit(1))
    return {"fornecedor": ctx.parceiro.nome, "empresa": ctx.coligada.razao_social, "rfqs_a_responder": len(rfq),
            "ocs_a_confirmar": sum(1 for o in ocs if o["pode_confirmar"]),
            "ocs_em_aberto": sum(1 for o in ocs if o["status"] in OC_ABERTAS),
            "ocorrencias_abertas": bool(abertas),
            "a_receber": q(sum((Decimal(str(p["saldo"])) for p in paga), ZERO)),
            "proximo_pagamento": min((p["vencimento"] for p in paga), default=None)}

