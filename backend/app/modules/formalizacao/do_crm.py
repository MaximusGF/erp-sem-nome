"""V10 AUT-008: formalizar a partir do orçamento interno (CRM) aceito.

Cria o rascunho da Central de Formalizações com os itens e preços da versão aceita, trava a versão pelo hash e não
duplica: a mesma versão formaliza uma vez só; versão nova do orçamento exige formalização nova. As alçadas e a
conferência da Central continuam valendo a partir do rascunho (nada é pulado)."""
import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, q
from app.modules.cadastros.models import Produto
from app.modules.comercial.models import Orcamento
from app.modules.core.models import Filial
from app.modules.formalizacao import service
from app.modules.formalizacao.models import (ESTOQUE, FABRICA, RASCUNHO, DossieProjeto, Formalizacao, FormalizacaoItem,
                                             Marca)


def hash_do_orcamento(o: Orcamento) -> str:
    base = {"numero": o.numero, "versao": o.versao, "cliente": o.cliente_id, "total": str(o.valor_total),
            "itens": [[i.produto_id, str(i.quantidade), str(i.preco_unitario), i.hash_configuracao] for i in o.itens]}
    return hashlib.sha256(json.dumps(base, sort_keys=True).encode()).hexdigest()


def formalizar_orcamento(db: Session, o: Orcamento, *, coligada_id: int, filial: Filial, usuario_id: int,
                         marca_id: int | None = None, loja_id: int | None = None) -> Formalizacao:
    if o.estado != "ACEITO":
        raise RegraNegocio(f"Só orçamento aceito pelo cliente pode ser formalizado (situação atual: {o.estado})")
    ja = db.scalar(select(Formalizacao).where(Formalizacao.orcamento_crm_id == o.id))
    if ja is not None:
        raise RegraNegocio(f"Esta versão do orçamento já gerou a formalização {ja.numero}/{ja.versao}")
    if marca_id is None:
        marcas = list(db.scalars(select(Marca).where(Marca.ativo.is_(True))))
        if len(marcas) != 1:
            raise RegraNegocio("Informe a marca da formalização")
        marca = marcas[0]
    else:
        marca = db.get(Marca, marca_id)
        if marca is None:
            raise RegraNegocio("Marca não encontrada")

    origem_ext = f"CRM-ORC-{o.numero}"
    dossie = db.scalar(select(DossieProjeto).where(DossieProjeto.cliente_id == o.cliente_id,
                                                   DossieProjeto.origem == "CRM",
                                                   DossieProjeto.origem_externa_id == origem_ext))
    if dossie is None:
        dossie = DossieProjeto(codigo=service.proximo_codigo_dossie(db), cliente_id=o.cliente_id,
                               nome_projeto=f"Orçamento CRM {o.numero}"[:150], tipo_projeto="RESIDENCIAL",
                               responsavel_comercial_id=usuario_id, origem="CRM", origem_externa_id=origem_ext,
                               coligada_id=coligada_id)  # claude-2 — PT09 (27/11)
        db.add(dossie)
        db.flush()
    numero = (db.scalar(select(Formalizacao.numero).where(Formalizacao.coligada_id == coligada_id)
                        .order_by(Formalizacao.numero.desc())) or 0) + 1
    h = hash_do_orcamento(o)
    f = Formalizacao(coligada_id=coligada_id, filial_id=filial.id, numero=numero, versao=1, dossie_id=dossie.id,
                     marca_id=marca.id, loja_id=loja_id, estado=RASCUNHO, cliente_id=o.cliente_id,
                     vendedor_id=usuario_id, origem="CRM", orcamento_crm_id=o.id, hash_orcamento=h,
                     origem_externa_id=f"{origem_ext}-{o.versao}", tabela_preco_id=o.tabela_preco_id,
                     condicao_pagamento_id=o.condicao_pagamento_id, valor_frete=o.valor_frete,
                     observacao=f"Formalizado do orçamento CRM {o.numero} v{o.versao}")
    db.add(f)
    db.flush()
    for i in o.itens:
        p = db.get(Produto, i.produto_id)
        f.itens.append(FormalizacaoItem(
            item=i.item, produto_id=i.produto_id, descricao=(p.descricao if p else f"Item {i.item}")[:200],
            unidade=(p.unidade if p else "UN")[:6], quantidade=i.quantidade, preco_tabela=i.preco_tabela,
            preco_negociado=i.preco_unitario, desconto_percentual=i.desconto_percentual,
            custo_unitario=i.custo_unitario, origem_atendimento=FABRICA if marca.fluxo == "PLANEJADOS" else ESTOQUE,
            external_quote_line_id=f"{o.numero}-{o.versao}-{i.item}"))
    db.flush()
    service.totalizar(db, f)
    service.sincronizar_participantes(db, f)
    service.vincular_documento(db, f, "ORCAMENTO", f"CRM-{o.numero}-{o.versao}", "CRM", registro_id=o.id,
                               valor=o.valor_total, situacao=o.estado)
    service._evento(db, f, "FORMALIZAR_CRM", None, RASCUNHO, usuario_id,
                    motivo=f"Rascunho do orçamento CRM {o.numero} v{o.versao} (hash {h[:12]})")
    db.flush()
    return f
