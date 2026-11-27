"""Execução do projeto: despesas (título a pagar e apropriação), consumo de material da obra (baixa no estoque),
requisição de compra a partir do projeto (serviço de compras) e medição de obra/contrato (título a receber).

Cada integração passa pelo serviço do outro módulo; nada é gravado direto em tabela alheia.
"""
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import Produto
from app.modules.contabil import service as contabil
from app.modules.core.models import Filial
from app.modules.financeiro import service as financeiro
from app.modules.projetos import service as prj
from app.modules.projetos.models import (
    ConsumoLinha, ConsumoMaterial, Despesa, DespesaItem, Medicao, MedicaoItem, Projeto, RequisicaoProjeto,
)

ORIGEM_DESPESA = "PROJETO_DESPESA"  # títulos (financeiro) e lançamentos (contábil)
ORIGEM_MEDICAO = "PROJETO_MEDICAO"
ORIGEM_CONSUMO = "PRJ_CONSUMO"
COM_FORNECEDOR = ("MATERIAL", "SERVICO", "EQUIPAMENTO", "TERCEIROS")


def _lancar(db: Session, projeto: Projeto, *, data: date, historico: str, debito: int | None, credito: int | None,
            valor: Decimal, origem: str, origem_id: int, cc_debito: bool = True) -> bool:
    """D/C quando as contas estão parametrizadas; o centro de custo do projeto vai na partida de resultado."""
    valor = q(valor)
    if not debito or not credito or valor <= 0:
        return False
    cc = projeto.centro_custo_id
    contabil.lancar(db, data=data, historico=historico[:200], filial_id=projeto.filial_id, origem=origem,
                    origem_id=origem_id, partidas=[
                        contabil.PartidaDados(debito, "D", valor, centro_custo_id=cc if cc_debito else None),
                        contabil.PartidaDados(credito, "C", valor, centro_custo_id=None if cc_debito else cc)])
    return True


# ---- despesas do projeto (ERP-0238) ----------------------------------------------------------

def salvar_despesa(db: Session, projeto: Projeto, dados, usuario_id: int, d: Despesa | None = None) -> Despesa:
    prj.exigir_editavel(projeto)
    if d is not None and d.status != "RASCUNHO":
        raise RegraNegocio("Só despesa em rascunho pode ser alterada")
    prj.atividade_do_projeto(db, projeto, dados.atividade_id)
    if dados.categoria in COM_FORNECEDOR and dados.fornecedor_id is None:
        raise RegraNegocio(f"Fornecedor é obrigatório para despesa de {dados.categoria.lower()}")
    if dados.fornecedor_id is not None:
        prj.parceiro(db, dados.fornecedor_id, projeto.coligada_id, "Fornecedor")
        if dados.categoria in ("MATERIAL", "SERVICO") and not (dados.documento_fiscal or "").strip():
            raise RegraNegocio("Documento fiscal é obrigatório para material ou serviço de fornecedor")
    if dados.data_competencia < projeto.data_inicio:
        raise RegraNegocio("Competência anterior ao início do projeto")
    if dados.vencimento is not None and dados.vencimento < dados.data_competencia:
        raise RegraNegocio("Vencimento anterior à competência")
    novo = d is None
    if novo:
        d = Despesa(projeto_id=projeto.id, numero=prj.numero(db, projeto, "DSP"), status="RASCUNHO",
                    criado_por=usuario_id)
        db.add(d)
    for campo in ("atividade_id", "origem", "categoria", "fornecedor_id", "documento_fiscal", "data_competencia",
                  "vencimento"):
        setattr(d, campo, getattr(dados, campo))
    d.itens.clear()
    db.flush()
    d.itens.extend(DespesaItem(**i.model_dump(), status="PREVISTO") for i in dados.itens)
    d.valor_total = q(sum((i.valor for i in dados.itens), ZERO))
    db.flush()
    prj.evento(db, projeto.id, "DESPESA", d.id, "Incluída" if novo else "Alterada",
               f"Despesa {d.numero} ({d.categoria.lower()}): {d.valor_total}")
    return d


def _status_itens(d: Despesa, status: str) -> None:
    for i in d.itens:
        i.status = status


def aprovar_despesa(db: Session, projeto: Projeto, d: Despesa, usuario_id: int) -> Despesa:
    prj.exigir_editavel(projeto)
    if d.status != "RASCUNHO":
        raise RegraNegocio("Só despesa em rascunho pode ser aprovada")
    prj.exigir_segregacao(d.criado_por, usuario_id, "a despesa")
    prj.exigir_saldo_orcamento(db, projeto, d.valor_total, "Despesa")
    d.status, d.aprovador_id = "APROVADA", usuario_id
    _status_itens(d, "COMPROMETIDO")
    prj.evento(db, projeto.id, "DESPESA", d.id, "Aprovada", f"Despesa {d.numero} comprometida: {d.valor_total}")
    db.flush()
    return d


def lancar_despesa(db: Session, projeto: Projeto, d: Despesa) -> Despesa:
    prj.exigir_em_andamento(projeto, "Lançar despesa")
    if d.status != "APROVADA":
        raise RegraNegocio("Só despesa aprovada pode ser lançada")
    p = prj.parametros(db, projeto.coligada_id)
    if d.fornecedor_id is not None:
        vencimento = d.vencimento or d.data_competencia + timedelta(days=p.prazo_faturamento_dias)
        titulos = financeiro.gerar_titulos(
            db, filial_id=projeto.filial_id, tipo="PAGAR", prefixo="PRJ", numero=f"{projeto.codigo[:12]}-D{d.numero}"[:20],
            parceiro_id=d.fornecedor_id, natureza_id=p.natureza_pagar_id, emissao=d.data_competencia,
            total=d.valor_total, vencimentos=[vencimento], origem=ORIGEM_DESPESA, origem_id=d.id,
            historico=f"Projeto {projeto.codigo} — despesa {d.numero} {d.documento_fiscal or d.origem}"[:200])
        d.titulo_id = titulos[0].id if titulos else None  # claude-2 — financeiro pode estar desligado
    d.contabilizado = _lancar(db, projeto, data=d.data_competencia,
                              historico=f"Despesa {d.numero} do projeto {projeto.codigo} ({d.categoria.lower()})",
                              debito=p.conta_custo_id, credito=p.conta_fornecedores_id, valor=d.valor_total,
                              origem=ORIGEM_DESPESA, origem_id=d.id)
    d.status = "LANCADA"
    _status_itens(d, "INCORRIDO")
    prj.evento(db, projeto.id, "DESPESA", d.id, "Lançada", f"Despesa {d.numero} incorrida: {d.valor_total}"
               + ("; título a pagar gerado" if d.titulo_id else "") + ("; apropriada" if d.contabilizado else ""))
    db.flush()
    return d


def cancelar_despesa(db: Session, projeto: Projeto, d: Despesa, motivo: str) -> Despesa:
    if d.status == "CANCELADA":
        raise RegraNegocio("Despesa já cancelada")
    if d.status == "LANCADA":
        financeiro.cancelar_titulos_da_origem(db, ORIGEM_DESPESA, d.id)  # recusa se o título tiver baixa
        if d.contabilizado:
            contabil.estornar_origem(db, ORIGEM_DESPESA, d.id, date.today())
    d.status, d.motivo = "CANCELADA", motivo
    _status_itens(d, "CANCELADO")
    prj.evento(db, projeto.id, "DESPESA", d.id, "Cancelada", motivo)
    db.flush()
    return d


# ---- consumo de material da obra (estoque) ----------------------------------------------------

def salvar_consumo(db: Session, projeto: Projeto, dados, usuario_id: int, c: ConsumoMaterial | None = None
                   ) -> ConsumoMaterial:
    prj.exigir_editavel(projeto)
    if c is not None and c.status != "RASCUNHO":
        raise RegraNegocio("Só consumo em rascunho pode ser alterado")
    prj.atividade_do_projeto(db, projeto, dados.atividade_id)
    local_id = dados.local_id or projeto.local_estoque_id
    if local_id is None:
        raise RegraNegocio("Informe o local de estoque (ou o almoxarifado da obra no cadastro do projeto)")
    prj.local_estoque(db, local_id, projeto.coligada_id)
    for l in dados.linhas:
        produto = db.get(Produto, l.produto_id)
        if produto is None or produto.coligada_id not in (None, projeto.coligada_id):
            raise RegraNegocio("Produto não encontrado na coligada")
        if not produto.controla_estoque:
            raise RegraNegocio(f"Produto {produto.codigo} não controla estoque: lance como despesa")
    novo = c is None
    if novo:
        c = ConsumoMaterial(projeto_id=projeto.id, numero=prj.numero(db, projeto, "CNS"), status="RASCUNHO",
                            criado_por=usuario_id)
        db.add(c)
    c.atividade_id, c.local_id, c.data, c.responsavel = dados.atividade_id, local_id, dados.data, dados.responsavel
    c.linhas.clear()
    db.flush()
    c.linhas.extend(ConsumoLinha(**l.model_dump()) for l in dados.linhas)
    db.flush()
    prj.evento(db, projeto.id, "CONSUMO", c.id, "Incluído" if novo else "Alterado",
               f"Consumo {c.numero}: {len(c.linhas)} item(ns)")
    return c


def baixar_consumo(db: Session, projeto: Projeto, c: ConsumoMaterial) -> ConsumoMaterial:
    from app.modules.estoque import nucleo
    from app.modules.estoque import service as estoque
    prj.exigir_em_andamento(projeto, "Consumo de material")
    if c.status != "RASCUNHO":
        raise RegraNegocio("Só consumo em rascunho pode ser baixado")
    total = ZERO
    for l in c.linhas:
        produto = db.get(Produto, l.produto_id)
        k = estoque.baixar(db, produto=produto, local_id=c.local_id, data=c.data, quantidade=l.quantidade,
                           historico=f"Consumo {c.numero} — projeto {projeto.codigo}", lote_id=l.lote_id,
                           documento=(ORIGEM_CONSUMO, c.id, l.id, f"Projeto {projeto.codigo} consumo {c.numero}"))
        l.custo_unitario, l.valor = k.custo_unitario, k.valor
        total += k.valor
    c.valor_total = q(total)
    p = prj.parametros(db, projeto.coligada_id)
    credito = p.conta_estoque_id or nucleo.parametros(db, projeto.coligada_id).conta_estoque_id
    c.contabilizado = _lancar(db, projeto, data=c.data, historico=f"Consumo de material {c.numero} — projeto "
                              f"{projeto.codigo}", debito=p.conta_custo_id, credito=credito, valor=c.valor_total,
                              origem=ORIGEM_CONSUMO, origem_id=c.id)
    c.status = "BAIXADO"
    prj.evento(db, projeto.id, "CONSUMO", c.id, "Baixado", f"Consumo {c.numero}: {c.valor_total}"
               + ("; apropriado" if c.contabilizado else ""))
    db.flush()
    return c


def estornar_consumo(db: Session, projeto: Projeto, c: ConsumoMaterial, motivo: str) -> ConsumoMaterial:
    from app.modules.estoque import nucleo
    from app.modules.estoque import service as estoque
    if c.status != "BAIXADO":
        raise RegraNegocio("Só consumo baixado pode ser estornado")
    for l in c.linhas:
        estoque.entrada(db, produto=db.get(Produto, l.produto_id), local_id=c.local_id, data=date.today(),
                        quantidade=l.quantidade, custo_unitario=l.custo_unitario,
                        historico=f"Estorno do consumo {c.numero} — projeto {projeto.codigo}", estorno=True)
    nucleo.restaurar(db, ORIGEM_CONSUMO, c.id)
    if c.contabilizado:
        contabil.estornar_origem(db, ORIGEM_CONSUMO, c.id, date.today())
    c.status, c.motivo = "ESTORNADO", motivo
    prj.evento(db, projeto.id, "CONSUMO", c.id, "Estornado", motivo)
    db.flush()
    return c


def cancelar_consumo(db: Session, projeto: Projeto, c: ConsumoMaterial, motivo: str) -> ConsumoMaterial:
    if c.status != "RASCUNHO":
        raise RegraNegocio("Só consumo em rascunho pode ser cancelado; o baixado se estorna")
    c.status, c.motivo = "CANCELADO", motivo
    prj.evento(db, projeto.id, "CONSUMO", c.id, "Cancelado", motivo)
    db.flush()
    return c


# ---- requisição de compra a partir do projeto (compras) ---------------------------------------

def requisitar_compra(db: Session, projeto: Projeto, dados, usuario_id: int):
    from app.modules.compras import service as compras
    from app.modules.compras.schemas import RequisicaoIn, RequisicaoItemIn
    prj.exigir_em_andamento(projeto, "Requisição de compra")
    if projeto.centro_custo_id is None:
        raise RegraNegocio("Projeto sem centro de custo: a requisição não teria apropriação")
    atv = prj.atividade_do_projeto(db, projeto, dados.atividade_id)
    estimado = q(sum((i.quantidade * i.valor_estimado for i in dados.itens), ZERO))
    prj.exigir_saldo_orcamento(db, projeto, estimado, "Requisição")
    titulo = dados.titulo or f"Projeto {projeto.codigo}" + (f" — {atv.codigo} {atv.entregavel}" if atv else "")
    entrada = RequisicaoIn(
        titulo=titulo[:150], setor="Projetos", justificativa=dados.justificativa, urgente=dados.prioridade == "URGENTE",
        data_necessidade=dados.data_necessidade, observacao=f"Projeto {projeto.codigo} — {projeto.nome}"[:500],
        prioridade=dados.prioridade, tipo_necessidade=dados.tipo_necessidade, centro_custo_id=projeto.centro_custo_id,
        natureza_id=dados.natureza_id,
        itens=[RequisicaoItemIn(**i.model_dump()) for i in dados.itens])
    req = compras.salvar(db, db.get(Filial, projeto.filial_id), entrada, usuario_id)
    if dados.enviar_aprovacao:
        compras.submeter(db, req)
    db.add(RequisicaoProjeto(projeto_id=projeto.id, atividade_id=dados.atividade_id, requisicao_id=req.id,
                             criado_em=prj.agora(), criado_por=usuario_id))
    db.flush()
    prj.evento(db, projeto.id, "REQUISICAO", req.id, "Requisição de compra",
               f"Requisição {req.numero} ({req.status.lower()}): estimado {req.valor_estimado}")
    return req


def requisicoes(db: Session, projeto: Projeto) -> list[dict]:
    from app.modules.compras import service as compras
    from app.modules.compras.models import Requisicao
    out = []
    for v in db.scalars(select(RequisicaoProjeto).where(RequisicaoProjeto.projeto_id == projeto.id)
                        .order_by(RequisicaoProjeto.id.desc())):
        req = db.get(Requisicao, v.requisicao_id)
        ocs = compras.ordens_da_requisicao(db, req)
        out.append({"id": v.id, "requisicao_id": req.id, "numero": req.numero, "titulo": req.titulo,
                    "status": req.status, "valor_estimado": req.valor_estimado, "atividade_id": v.atividade_id,
                    "data_necessidade": req.data_necessidade, "criado_em": v.criado_em,
                    "ordens": [{"id": o.id, "numero": o.numero, "status": o.status, "valor_total": o.valor_total}
                               for o in ocs]})
    return out


# ---- medição de obra e contrato (ERP-0239) ----------------------------------------------------

def _anteriores(db: Session, m: Medicao | None, projeto_id: int) -> list[Medicao]:
    st = select(Medicao).where(Medicao.projeto_id == projeto_id,
                               Medicao.status.notin_(("CANCELADA", "REPROVADA", "RASCUNHO")))
    if m is not None and m.id:
        st = st.where(Medicao.id != m.id)
    return list(db.scalars(st))


def salvar_medicao(db: Session, projeto: Projeto, dados, usuario_id: int, m: Medicao | None = None) -> Medicao:
    prj.exigir_em_andamento(projeto, "Medição")
    if m is not None and m.status not in ("RASCUNHO", "REPROVADA"):
        raise RegraNegocio("Só medição em rascunho ou reprovada pode ser alterada")
    if dados.periodo_fim < dados.periodo_inicio:
        raise RegraNegocio("Fim do período medido anterior ao início")
    if dados.periodo_inicio < projeto.data_inicio:
        raise RegraNegocio("Período medido anterior ao início do projeto")
    contrato_id = dados.contrato_id or projeto.contrato_id
    prj.contrato(db, contrato_id, projeto.coligada_id)
    prj.atividade_do_projeto(db, projeto, dados.atividade_id, "Etapa")
    prj.usuario(db, dados.fiscal_responsavel_id, "Fiscal responsável")
    anteriores = _anteriores(db, m, projeto.id)
    fisico_anterior = max((a.percentual_fisico_medido for a in anteriores), default=ZERO)
    if dados.percentual_fisico_medido < fisico_anterior:
        raise RegraNegocio(f"Percentual físico acumulado não pode regredir (última medição: {q(fisico_anterior)}%)")
    servicos = {}
    for i in dados.itens:
        chave = i.servico.strip().upper()
        if chave in servicos:
            raise RegraNegocio(f"Serviço {i.servico} repetido na medição")
        servicos[chave] = i
        medido_antes = sum((x.qtd_medida for a in anteriores for x in a.itens if x.servico.strip().upper() == chave),
                           ZERO)
        if medido_antes + i.qtd_medida > i.qtd_contratada:
            raise RegraNegocio(f"Serviço {i.servico}: medido acumulado {q(medido_antes + i.qtd_medida, 4).normalize()} "
                               f"ultrapassa o contratado {q(i.qtd_contratada, 4).normalize()}")
    valor = q(sum((q(i.qtd_medida * i.preco_unitario) for i in dados.itens), ZERO))
    acumulado = q(sum((a.valor_medicao for a in anteriores), ZERO) + valor)
    if projeto.valor_contratado > 0 and acumulado > q(projeto.valor_contratado):
        raise RegraNegocio(f"Medições acumuladas ({acumulado}) ultrapassam o valor contratado do projeto "
                           f"({q(projeto.valor_contratado)}); registre uma mudança de escopo")
    novo = m is None
    if novo:
        m = Medicao(projeto_id=projeto.id, numero=prj.numero(db, projeto, "MED"), criado_por=usuario_id)
        db.add(m)
    for campo in ("atividade_id", "periodo_inicio", "periodo_fim", "percentual_fisico_medido", "unidade", "evidencia",
                  "fiscal_responsavel_id"):
        setattr(m, campo, getattr(dados, campo))
    m.contrato_id, m.status, m.motivo = contrato_id, "RASCUNHO", None
    m.itens.clear()
    db.flush()
    m.itens.extend(MedicaoItem(**i.model_dump(), valor=q(i.qtd_medida * i.preco_unitario)) for i in dados.itens)
    m.quantidade_medida = q(sum((i.qtd_medida for i in dados.itens), ZERO), 4)
    m.valor_medicao = valor
    m.preco_unitario = q(valor / m.quantidade_medida, 4) if m.quantidade_medida else ZERO
    db.flush()
    prj.evento(db, projeto.id, "MEDICAO", m.id, "Incluída" if novo else "Alterada",
               f"Medição {m.numero}: {m.valor_medicao} ({q(m.percentual_fisico_medido)}% físico)")
    return m


def enviar_medicao(db: Session, projeto: Projeto, m: Medicao) -> Medicao:
    if m.status != "RASCUNHO":
        raise RegraNegocio("Só medição em rascunho pode ser enviada para aprovação")
    if not (m.evidencia or "").strip():
        raise RegraNegocio("Anexe a evidência da medição (relatório fotográfico, diário de obra) antes de enviar")
    m.status = "EM_APROVACAO"
    prj.evento(db, projeto.id, "MEDICAO", m.id, "Enviada", f"Medição {m.numero} para o fiscal")
    db.flush()
    return m


def aprovar_medicao(db: Session, projeto: Projeto, m: Medicao, usuario_id: int) -> Medicao:
    if m.status != "EM_APROVACAO":
        raise RegraNegocio("Só medição em aprovação pode ser aprovada")
    if usuario_id != m.fiscal_responsavel_id:
        raise RegraNegocio("Só o fiscal responsável aprova a medição")
    prj.exigir_segregacao(m.criado_por, usuario_id, "a medição")
    m.status, m.aprovador_id, m.aprovado_em = "APROVADA", usuario_id, prj.agora()
    prj.evento(db, projeto.id, "MEDICAO", m.id, "Aprovada", f"Medição {m.numero}: {m.valor_medicao} a faturar")
    db.flush()
    return m


def reprovar_medicao(db: Session, projeto: Projeto, m: Medicao, motivo: str) -> Medicao:
    if m.status != "EM_APROVACAO":
        raise RegraNegocio("Só medição em aprovação pode ser reprovada")
    m.status, m.motivo = "REPROVADA", motivo
    prj.evento(db, projeto.id, "MEDICAO", m.id, "Reprovada", motivo)
    db.flush()
    return m


def faturar_medicao(db: Session, projeto: Projeto, m: Medicao, vencimento: date | None) -> Medicao:
    if m.status != "APROVADA":
        raise RegraNegocio("Só medição aprovada pode ser faturada")
    if projeto.cliente_id is None:
        raise RegraNegocio("Projeto sem cliente: a medição não gera título a receber")
    p = prj.parametros(db, projeto.coligada_id)
    hoje = date.today()
    vencimento = vencimento or hoje + timedelta(days=p.prazo_faturamento_dias)
    if vencimento < hoje:
        raise RegraNegocio("Vencimento anterior à data do faturamento")
    titulos = financeiro.gerar_titulos(
        db, filial_id=projeto.filial_id, tipo="RECEBER", prefixo="MED", numero=f"{projeto.codigo[:12]}-M{m.numero}"[:20],
        parceiro_id=projeto.cliente_id, natureza_id=p.natureza_receber_id, emissao=hoje, total=m.valor_medicao,
        vencimentos=[vencimento], origem=ORIGEM_MEDICAO, origem_id=m.id,
        historico=f"Medição {m.numero} do projeto {projeto.codigo} ({q(m.percentual_fisico_medido)}% físico)")
    m.titulo_id, m.vencimento = (titulos[0].id if titulos else None), vencimento  # claude-2 — financeiro pode estar desligado
    m.contabilizado = _lancar(db, projeto, data=hoje, historico=f"Receita da medição {m.numero} — projeto "
                              f"{projeto.codigo}", debito=p.conta_clientes_id, credito=p.conta_receita_id,
                              valor=m.valor_medicao, origem=ORIGEM_MEDICAO, origem_id=m.id, cc_debito=False)
    m.status = "FATURADA"
    prj.evento(db, projeto.id, "MEDICAO", m.id, "Faturada", f"Medição {m.numero}: título a receber "
               f"{m.valor_medicao} vencendo em {vencimento:%d/%m/%Y}")
    db.flush()
    return m


def cancelar_medicao(db: Session, projeto: Projeto, m: Medicao, motivo: str) -> Medicao:
    if m.status == "CANCELADA":
        raise RegraNegocio("Medição já cancelada")
    if m.status == "FATURADA":
        financeiro.cancelar_titulos_da_origem(db, ORIGEM_MEDICAO, m.id)  # recusa se o título tiver baixa
        if m.contabilizado:
            contabil.estornar_origem(db, ORIGEM_MEDICAO, m.id, date.today())
    m.status, m.motivo = "CANCELADA", motivo
    prj.evento(db, projeto.id, "MEDICAO", m.id, "Cancelada", motivo)
    db.flush()
    return m


def boletim(db: Session, projeto: Projeto, m: Medicao) -> dict:
    """Boletim de medição contratual: por serviço, contratado, acumulado anterior, desta medição e saldo."""
    anteriores = [a for a in _anteriores(db, m, projeto.id) if a.numero < m.numero]
    itens = []
    for i in m.itens:
        chave = i.servico.strip().upper()
        antes = sum((x.qtd_medida for a in anteriores for x in a.itens if x.servico.strip().upper() == chave), ZERO)
        itens.append({"servico": i.servico, "unidade": i.unidade, "qtd_contratada": i.qtd_contratada,
                      "preco_unitario": i.preco_unitario, "valor_contratado": q(i.qtd_contratada * i.preco_unitario),
                      "acumulado_anterior": antes, "medido": i.qtd_medida, "acumulado": antes + i.qtd_medida,
                      "saldo": i.qtd_contratada - antes - i.qtd_medida, "valor": i.valor,
                      "percentual": q((antes + i.qtd_medida) * 100 / i.qtd_contratada)})
    contrato = None
    if m.contrato_id:
        from app.modules.contratos.models import Contrato
        c = db.get(Contrato, m.contrato_id)
        if c is not None:
            contrato = {"id": c.id, "numero_interno": c.numero_interno, "objeto": c.objeto,
                        "valor_atual": c.valor_atual, "estado": c.estado}
    valor_anterior = q(sum((a.valor_medicao for a in anteriores), ZERO))
    return {"medicao_id": m.id, "numero": m.numero, "projeto": f"{projeto.codigo} — {projeto.nome}",
            "contrato": contrato, "periodo_inicio": m.periodo_inicio, "periodo_fim": m.periodo_fim,
            "percentual_fisico": m.percentual_fisico_medido, "itens": itens, "valor_medicao": m.valor_medicao,
            "valor_anterior": valor_anterior, "valor_acumulado": q(valor_anterior + m.valor_medicao),
            "valor_contratado": q(projeto.valor_contratado),
            "saldo_contrato": q(projeto.valor_contratado - valor_anterior - m.valor_medicao)
            if projeto.valor_contratado else None, "status": m.status, "evidencia": m.evidencia}
