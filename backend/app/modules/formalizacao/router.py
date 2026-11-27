"""Rotas da Central de Formalizações IJP."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.database import get_db
from app.modules.formalizacao import externo, fluxos, service
from app.modules.formalizacao.models import (
    Ambiente, DossieEspecificador, DossieProjeto, Execucao, Formalizacao, Loja, Marca, Medicao,
    OrcamentoExterno, Pendencia, PoliticaComissao, RevisaoTecnica,
)
from app.modules.formalizacao.schemas import (
    AceiteIn, AgendamentoIn, AmbienteIn, AssinaturaIn, CancelamentoIn, ConferenciaIn, ContratoIn,
    DossieIn, ExecucaoIn, FormalizacaoIn, ImportacaoOrcamentoIn, LiberacaoFinanceiraIn, LojaIn,
    LojaOut, MarcaIn, MarcaOut,
    MargemIn, MedicaoIn, MotivoIn, ParecerIn, PedidoFornecedorIn, PedidoVendaIn, PendenciaIn,
    PoliticaComissaoIn, PoliticaComissaoOut, RascunhoDoOrcamentoIn, ResolucaoPendenciaIn, RevisaoIn,
    TituloExternoIn,
)
from app.modules.integracoes.models import SistemaExterno
from app.modules.seguranca.service import Contexto, perm

router = APIRouter(prefix="/comercial", tags=["Central de Formalizações (IJP)"])
EST, DOS, FOR, PEN = "CML_ESTRUTURA", "CML_DOSSIES", "CML_FORMALIZACOES", "CML_PENDENCIAS"


# ---- estrutura: fluxos, marcas, lojas e políticas ------------------------------------

@router.get("/fluxos")
def listar_fluxos(ctx: Contexto = Depends(perm(EST, "consultar"))):
    """A matriz de fluxo por linha de negócio: caminho, setores e exigências de cada operação."""
    return fluxos.catalogo()


@router.get("/marcas", response_model=list[MarcaOut])
def listar_marcas(ctx: Contexto = Depends(perm(EST, "consultar")), db: Session = Depends(get_db)):
    stmt = select(Marca).order_by(Marca.codigo)
    if not ctx.usuario.admin:  # claude-2 — PT09 (27/11): cada empresa vê as marcas de que é emitente
        stmt = stmt.where(Marca.coligada_id == ctx.coligada.id)
    return db.scalars(stmt).all()


def _exigir_marca_da_empresa(ctx: Contexto, coligada_id: int | None) -> None:
    """claude-2 — PT09 (27/11): só o administrador cadastra ou move marca de outra empresa."""
    if not ctx.usuario.admin and coligada_id != ctx.coligada.id:
        raise HTTPException(403, "A marca precisa ser da empresa atual")


@router.post("/marcas", response_model=MarcaOut, status_code=201)
def criar_marca(dados: MarcaIn, ctx: Contexto = Depends(perm(EST, "incluir")), db: Session = Depends(get_db)):
    if db.scalar(select(Marca).where(Marca.codigo == dados.codigo)):
        raise RegraNegocio("Já existe marca com esse código")
    _exigir_marca_da_empresa(ctx, dados.coligada_id)
    m = Marca(**dados.model_dump())
    db.add(m)
    db.commit()
    db.refresh(m)
    return m


@router.put("/marcas/{id}", response_model=MarcaOut)
def atualizar_marca(id: int, dados: MarcaIn, ctx: Contexto = Depends(perm(EST, "alterar")),
                    db: Session = Depends(get_db)):
    m = db.get(Marca, id)
    if m is None or not (ctx.usuario.admin or m.coligada_id == ctx.coligada.id):
        raise HTTPException(404, "Marca não encontrada")
    _exigir_marca_da_empresa(ctx, dados.coligada_id)
    for campo, valor in dados.model_dump().items():
        setattr(m, campo, valor)
    db.commit()
    db.refresh(m)
    return m


@router.get("/marcas/{id}/fluxo")
def fluxo_da_marca(id: int, ctx: Contexto = Depends(perm(EST, "consultar")), db: Session = Depends(get_db)):
    """O fluxo efetivo da marca: o padrão da linha de negócio com as sobrescritas do cadastro."""
    m = service.marca(db, id)
    if not (ctx.usuario.admin or m.coligada_id == ctx.coligada.id):  # claude-2 — PT09
        raise HTTPException(404, "Marca não encontrada")
    return fluxos.regra(m).resumo()


@router.get("/lojas", response_model=list[LojaOut])
def listar_lojas(ctx: Contexto = Depends(perm(EST, "consultar")), db: Session = Depends(get_db)):
    # claude-2 — PT09 (27/11): só as lojas das filiais da empresa atual
    return db.scalars(select(Loja).where(Loja.filial_id.in_([f.id for f in ctx.filiais_permitidas] or [0]))
                      .order_by(Loja.codigo)).all()


@router.post("/lojas", response_model=LojaOut, status_code=201)
def criar_loja(dados: LojaIn, ctx: Contexto = Depends(perm(EST, "incluir")), db: Session = Depends(get_db)):
    if db.scalar(select(Loja).where(Loja.codigo == dados.codigo)):
        raise RegraNegocio("Já existe loja com esse código")
    if dados.filial_id not in [f.id for f in ctx.filiais_permitidas]:  # claude-2 — PT09
        raise HTTPException(403, "Filial fora do seu acesso")
    loja = Loja(**dados.model_dump())
    db.add(loja)
    db.commit()
    db.refresh(loja)
    return loja


@router.get("/politicas-comissao", response_model=list[PoliticaComissaoOut])
def listar_politicas(ctx: Contexto = Depends(perm(EST, "consultar")), db: Session = Depends(get_db)):
    stmt = select(PoliticaComissao)
    if not ctx.usuario.admin:  # claude-2 — PT09 (27/11): a geral (sem marca) + as das marcas da empresa
        stmt = stmt.where(PoliticaComissao.marca_id.is_(None) | PoliticaComissao.marca_id.in_(
            select(Marca.id).where(Marca.coligada_id == ctx.coligada.id)))
    return db.scalars(stmt.order_by(PoliticaComissao.marca_id, PoliticaComissao.papel)).all()


@router.post("/politicas-comissao", response_model=PoliticaComissaoOut, status_code=201)
def criar_politica(dados: PoliticaComissaoIn, ctx: Contexto = Depends(perm(EST, "incluir")),
                   db: Session = Depends(get_db)):
    if not ctx.usuario.admin:  # claude-2 — PT09: a política geral vale para o grupo; a da marca, só a empresa dela
        marca = db.get(Marca, dados.marca_id) if dados.marca_id else None
        if marca is None or marca.coligada_id != ctx.coligada.id:
            raise HTTPException(403, "Política geral (sem marca) é do grupo: só o administrador altera; "
                                     "as demais, só a empresa da marca")
    existente = db.scalar(select(PoliticaComissao).where(PoliticaComissao.marca_id == dados.marca_id,
                                                         PoliticaComissao.papel == dados.papel))
    if existente:
        for campo, valor in dados.model_dump().items():
            setattr(existente, campo, valor)
        db.commit()
        db.refresh(existente)
        return existente
    politica = PoliticaComissao(**dados.model_dump())
    db.add(politica)
    db.commit()
    db.refresh(politica)
    return politica


# ---- dossiê do projeto ---------------------------------------------------------------

def _dossie(db: Session, id: int, ctx: Contexto) -> DossieProjeto:
    return service.dossie_visivel(db, ctx, id)  # claude-2 — PT09 (27/11)


@router.get("/dossies")
def listar_dossies(q: str | None = None, cliente_id: int | None = None, limit: int = Query(200, le=2000),
                   ctx: Contexto = Depends(perm(DOS, "consultar")), db: Session = Depends(get_db)):
    stmt = select(DossieProjeto).where(service.clausula_dossie_visivel(ctx))  # claude-2 — PT09 (27/11)
    if q:
        stmt = stmt.where(DossieProjeto.nome_projeto.ilike(f"%{q}%") | DossieProjeto.codigo.ilike(f"%{q}%"))
    if cliente_id:
        stmt = stmt.where(DossieProjeto.cliente_id == cliente_id)
    saida = []
    for d in db.scalars(stmt.order_by(DossieProjeto.id.desc()).limit(limit)):
        fstmt = select(Formalizacao).where(Formalizacao.dossie_id == d.id)
        if not ctx.usuario.admin:  # claude-2 — PT09: só as formalizações da própria empresa
            fstmt = fstmt.where(Formalizacao.coligada_id == ctx.coligada.id)
        formalizacoes = db.scalars(fstmt).all()
        saida.append({"id": d.id, "codigo": d.codigo, "cliente_id": d.cliente_id,
                      "nome_projeto": d.nome_projeto, "tipo_projeto": d.tipo_projeto,
                      "arquiteto_id": d.arquiteto_id,
                      "responsavel_comercial_id": d.responsavel_comercial_id,
                      "ambientes": len(d.ambientes), "formalizacoes": len(formalizacoes),
                      "valor_total": sum((f.valor_liquido for f in formalizacoes), start=0),
                      "previsao_conclusao": d.previsao_conclusao, "origem": d.origem})
    return saida


@router.post("/dossies", status_code=201)
def criar_dossie(dados: DossieIn, ctx: Contexto = Depends(perm(DOS, "incluir")),
                 db: Session = Depends(get_db)):
    """O dossiê é o vínculo One Stop Shop: um projeto, várias marcas, várias empresas do grupo."""
    d = DossieProjeto(codigo=service.proximo_codigo_dossie(db),
                      **dados.model_dump(exclude={"especificadores", "ambientes",
                                                  "responsavel_comercial_id"}),
                      responsavel_comercial_id=dados.responsavel_comercial_id or ctx.usuario.id,
                      coligada_id=ctx.coligada.id)  # claude-2 — PT09 (27/11): dono = empresa de quem cria
    db.add(d)
    db.flush()
    for e in dados.especificadores:
        d.especificadores.append(DossieEspecificador(**e.model_dump()))
    for a in dados.ambientes:
        d.ambientes.append(Ambiente(**a.model_dump()))
    db.commit()
    db.refresh(d)
    return service.carteira_do_dossie(db, d, ctx)


@router.get("/dossies/{id}")
def obter_dossie(id: int, ctx: Contexto = Depends(perm(DOS, "consultar")), db: Session = Depends(get_db)):
    """Carteira consolidada do projeto: marcas, empresas, valores, ambientes e formalizações."""
    return service.carteira_do_dossie(db, _dossie(db, id, ctx), ctx)


@router.put("/dossies/{id}/ambientes")
def substituir_ambientes(id: int, ambientes: list[AmbienteIn],
                         ctx: Contexto = Depends(perm(DOS, "alterar")), db: Session = Depends(get_db)):
    d = _dossie(db, id, ctx)
    usados = {i.ambiente_id for f in db.scalars(select(Formalizacao).where(
        Formalizacao.dossie_id == d.id)) for i in f.itens if i.ambiente_id}
    for antigo in list(d.ambientes):
        if antigo.id in usados:
            raise RegraNegocio(f"Ambiente {antigo.nome} já tem item formalizado: não pode ser substituído")
        db.delete(antigo)
    db.flush()
    for a in ambientes:
        d.ambientes.append(Ambiente(**a.model_dump()))
    db.commit()
    db.refresh(d)
    return service.carteira_do_dossie(db, d, ctx)


# ---- orçamentos externos -------------------------------------------------------------

@router.get("/orcamentos-externos")
def listar_orcamentos(origem: str | None = None, sync_status: str | None = None,
                      limit: int = Query(200, le=2000), ctx: Contexto = Depends(perm(FOR, "consultar")),
                      db: Session = Depends(get_db)):
    stmt = select(OrcamentoExterno)
    if origem:
        stmt = stmt.where(OrcamentoExterno.origem == origem.upper())
    if sync_status:
        stmt = stmt.where(OrcamentoExterno.sync_status == sync_status.upper())
    return [{"id": o.id, "origem": o.origem, "external_quote_id": o.external_quote_id, "versao": o.versao,
             "cliente_id": o.cliente_id, "marca_id": o.marca_id, "valor_total": o.valor_total,
             "sync_status": o.sync_status, "last_synced_at": o.last_synced_at,
             "pendencias_cadastro": o.pendencias_cadastro, "formalizacao_id": o.formalizacao_id,
             "external_project_id": o.external_project_id}
            for o in db.scalars(stmt.order_by(OrcamentoExterno.id.desc()).limit(limit))]


@router.post("/orcamentos-externos", status_code=201)
def importar_orcamento(dados: ImportacaoOrcamentoIn, ctx: Contexto = Depends(perm(FOR, "importar")),
                       db: Session = Depends(get_db)):
    """Recebe o orçamento do Salesforce/Focco preservando identificadores, itens e valores da versão."""
    sistema = db.get(SistemaExterno, dados.sistema_id) if dados.sistema_id else None
    orcamento, reaproveitado = externo.importar_orcamento(
        db, origem=dados.origem, payload=dados.payload, usuario_id=ctx.usuario.id, sistema=sistema)
    db.commit()
    db.refresh(orcamento)
    return {"id": orcamento.id, "origem": orcamento.origem, "versao": orcamento.versao,
            "reaproveitado": reaproveitado, "cliente_id": orcamento.cliente_id,
            "marca_id": orcamento.marca_id, "valor_total": orcamento.valor_total,
            "sync_status": orcamento.sync_status, "pendencias_cadastro": orcamento.pendencias_cadastro,
            "formalizacao_id": orcamento.formalizacao_id}


@router.post("/orcamentos-externos/sincronizar")
def sincronizar_orcamento(dados: ImportacaoOrcamentoIn, ctx: Contexto = Depends(perm(FOR, "importar")),
                          db: Session = Depends(get_db)):
    """Nova versão na origem: importa, preserva a anterior e diz se a mudança exige aditivo."""
    sistema = db.get(SistemaExterno, dados.sistema_id) if dados.sistema_id else None
    resultado = externo.sincronizar_nova_versao(db, origem=dados.origem, payload=dados.payload,
                                                usuario_id=ctx.usuario.id, sistema=sistema)
    db.commit()
    return resultado


@router.post("/orcamentos-externos/{id}/rascunho", status_code=201)
def rascunho_do_orcamento(id: int, dados: RascunhoDoOrcamentoIn,
                          ctx: Contexto = Depends(perm(FOR, "incluir")), db: Session = Depends(get_db)):
    """"Criar rascunho a partir do orçamento": sem redigitar itens, preços e referências."""
    orcamento = db.get(OrcamentoExterno, id)
    if orcamento is None:
        raise HTTPException(404, "Orçamento externo não encontrado")
    f = externo.criar_rascunho(db, orcamento, coligada_id=ctx.coligada.id, filial=ctx.exigir_filial(),
                               usuario_id=ctx.usuario.id, dossie_id=dados.dossie_id,
                               loja_id=dados.loja_id, condicao_pagamento_id=dados.condicao_pagamento_id)
    db.commit()
    db.refresh(f)
    return service.acompanhamento(db, f)


# ---- formalizações -------------------------------------------------------------------

def _formalizacao(db: Session, id: int, ctx: Contexto) -> Formalizacao:
    f = db.get(Formalizacao, id)
    if f is None or f.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Formalização não encontrada nesta empresa")
    return f


@router.get("/formalizacoes")
def listar(estado: str | None = None, marca_id: int | None = None, dossie_id: int | None = None,
           minhas: bool = False, limit: int = Query(200, le=2000),
           ctx: Contexto = Depends(perm(FOR, "consultar")), db: Session = Depends(get_db)):
    stmt = select(Formalizacao).where(Formalizacao.coligada_id == ctx.coligada.id)
    if estado:
        stmt = stmt.where(Formalizacao.estado == estado.upper())
    if marca_id:
        stmt = stmt.where(Formalizacao.marca_id == marca_id)
    if dossie_id:
        stmt = stmt.where(Formalizacao.dossie_id == dossie_id)
    if minhas:
        stmt = stmt.where(Formalizacao.vendedor_id == ctx.usuario.id)
    marcas = {m.id: m for m in db.scalars(select(Marca))}
    return [service.resumo(f, marcas.get(f.marca_id))
            for f in db.scalars(stmt.order_by(Formalizacao.id.desc()).limit(limit))]


@router.get("/formalizacoes/{id}")
def obter(id: int, ctx: Contexto = Depends(perm(FOR, "consultar")), db: Session = Depends(get_db)):
    """Acompanhamento completo: fluxo, timeline, documentos, pendências, itens e execuções."""
    return service.acompanhamento(db, _formalizacao(db, id, ctx))


@router.get("/formalizacoes/{id}/validar")
def validar(id: int, ctx: Contexto = Depends(perm(FOR, "consultar")), db: Session = Depends(get_db)):
    """Checklist da matriz de validações, com bloqueios e avisos."""
    return service.validar(db, _formalizacao(db, id, ctx))


@router.get("/formalizacoes/{id}/divergencias")
def divergencias(id: int, ctx: Contexto = Depends(perm(FOR, "consultar")), db: Session = Depends(get_db)):
    """Conferência contra a versão importada do orçamento (Salesforce/Focco)."""
    resultado = externo.conferir_divergencias(db, _formalizacao(db, id, ctx))
    db.commit()
    return resultado


@router.post("/formalizacoes", status_code=201)
def criar(dados: FormalizacaoIn, ctx: Contexto = Depends(perm(FOR, "incluir")),
          db: Session = Depends(get_db)):
    f = service.salvar(db, coligada_id=ctx.coligada.id, filial=ctx.exigir_filial(), dados=dados,
                       usuario_id=ctx.usuario.id)
    db.commit()
    db.refresh(f)
    return service.acompanhamento(db, f)


@router.put("/formalizacoes/{id}")
def atualizar(id: int, dados: FormalizacaoIn, ctx: Contexto = Depends(perm(FOR, "alterar")),
              db: Session = Depends(get_db)):
    f = service.salvar(db, coligada_id=ctx.coligada.id, filial=ctx.exigir_filial(), dados=dados,
                       usuario_id=ctx.usuario.id, f=_formalizacao(db, id, ctx))
    db.commit()
    db.refresh(f)
    return service.acompanhamento(db, f)


@router.post("/formalizacoes/{id}/enviar")
def enviar(id: int, ctx: Contexto = Depends(perm(FOR, "enviar")), db: Session = Depends(get_db)):
    resultado = service.enviar(db, _formalizacao(db, id, ctx), ctx.usuario.id)
    db.commit()
    return resultado


@router.post("/formalizacoes/{id}/conferir")
def conferir(id: int, dados: ConferenciaIn, ctx: Contexto = Depends(perm(FOR, "conferir")),
             db: Session = Depends(get_db)):
    f = service.conferir(db, _formalizacao(db, id, ctx), ctx.usuario.id, dados.documentacao_ok,
                         dados.observacao)
    db.commit()
    return service.acompanhamento(db, f)


@router.post("/formalizacoes/{id}/documentacao")
def documentacao(id: int, dados: ParecerIn, ctx: Contexto = Depends(perm(FOR, "conferir")),
                 db: Session = Depends(get_db)):
    f = service.documentacao_recebida(db, _formalizacao(db, id, ctx), ctx.usuario.id, dados.parecer)
    db.commit()
    return service.acompanhamento(db, f)


@router.post("/formalizacoes/{id}/aprovar-margem")
def aprovar_margem(id: int, dados: MargemIn, ctx: Contexto = Depends(perm(FOR, "aprovar")),
                   db: Session = Depends(get_db)):
    f = service.aprovar_margem(db, _formalizacao(db, id, ctx), ctx.usuario.id, dados.justificativa)
    db.commit()
    return service.acompanhamento(db, f)


@router.post("/formalizacoes/{id}/aprovar-comercial")
def aprovar_comercial(id: int, dados: ParecerIn, ctx: Contexto = Depends(perm(FOR, "aprovar")),
                      db: Session = Depends(get_db)):
    f = service.aprovar_comercial(db, _formalizacao(db, id, ctx), ctx.usuario.id, dados.parecer)
    db.commit()
    return service.acompanhamento(db, f)


@router.post("/formalizacoes/{id}/aprovar-financeira")
def aprovar_financeira(id: int, dados: LiberacaoFinanceiraIn,
                       ctx: Contexto = Depends(perm(FOR, "liberar")), db: Session = Depends(get_db)):
    f = service.aprovar_financeira(db, _formalizacao(db, id, ctx), ctx.usuario.id, dados.parecer,
                                   dados.entrada_confirmada)
    db.commit()
    return service.acompanhamento(db, f)


@router.post("/formalizacoes/{id}/contrato")
def contrato(id: int, dados: ContratoIn, ctx: Contexto = Depends(perm(FOR, "alterar")),
             db: Session = Depends(get_db)):
    f = service.registrar_contrato(db, _formalizacao(db, id, ctx), numero=dados.numero,
                                   modelo=dados.modelo, sistema_dono=dados.sistema_dono,
                                   assinantes=dados.assinantes, assinado_em=dados.assinado_em,
                                   usuario_id=ctx.usuario.id)
    db.commit()
    return service.acompanhamento(db, f)


@router.post("/formalizacoes/{id}/assinar")
def assinar(id: int, dados: AssinaturaIn, ctx: Contexto = Depends(perm(FOR, "alterar")),
            db: Session = Depends(get_db)):
    """Assinatura registrada. Em planejados, ela leva para revisão técnica — não para a fábrica."""
    f = service.assinar(db, _formalizacao(db, id, ctx), ctx.usuario.id, dados.assinado_em)
    db.commit()
    return service.acompanhamento(db, f)


@router.post("/formalizacoes/{id}/devolver")
def devolver(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(FOR, "conferir")),
             db: Session = Depends(get_db)):
    f = service.devolver(db, _formalizacao(db, id, ctx), ctx.usuario.id, dados.motivo)
    db.commit()
    return service.acompanhamento(db, f)


# ---- medição e revisão técnica -------------------------------------------------------

@router.post("/formalizacoes/{id}/medicoes", status_code=201)
def registrar_medicao(id: int, dados: MedicaoIn, ctx: Contexto = Depends(perm(FOR, "alterar")),
                      db: Session = Depends(get_db)):
    medicao = service.registrar_medicao(db, _formalizacao(db, id, ctx), dados, ctx.usuario.id)
    db.commit()
    return {"medicao_id": medicao.id, "situacao": medicao.situacao}


@router.post("/medicoes/{id}/aprovar")
def aprovar_medicao(id: int, ctx: Contexto = Depends(perm(FOR, "aprovar")), db: Session = Depends(get_db)):
    medicao = db.get(Medicao, id)
    if medicao is None:
        raise HTTPException(404, "Medição não encontrada")
    service.aprovar_medicao(db, medicao, ctx.usuario.id)
    db.commit()
    return {"medicao_id": medicao.id, "situacao": medicao.situacao}


@router.get("/formalizacoes/{id}/revisoes")
def listar_revisoes(id: int, ctx: Contexto = Depends(perm(FOR, "consultar")),
                    db: Session = Depends(get_db)):
    f = _formalizacao(db, id, ctx)
    return [{"id": r.id, "ambiente_id": r.ambiente_id, "situacao": r.situacao, "data": r.data,
             "divergencias": r.divergencias, "exige_aditivo": r.exige_aditivo, "aditivo_id": r.aditivo_id,
             "valor_divergencia": r.valor_divergencia}
            for r in db.scalars(select(RevisaoTecnica).where(RevisaoTecnica.formalizacao_id == f.id))]


@router.post("/revisoes/{id}/concluir")
def concluir_revisao(id: int, dados: RevisaoIn, ctx: Contexto = Depends(perm(FOR, "revisar")),
                     db: Session = Depends(get_db)):
    """Revisão de ambiente. Divergência que exige complementar trava a liberação da fábrica."""
    revisao = db.get(RevisaoTecnica, id)
    if revisao is None:
        raise HTTPException(404, "Revisão não encontrada")
    service.concluir_revisao(db, revisao, situacao=dados.situacao, divergencias=dados.divergencias,
                             valor_divergencia=dados.valor_divergencia, exige_aditivo=dados.exige_aditivo,
                             usuario_id=ctx.usuario.id)
    db.commit()
    return {"revisao_id": revisao.id, "situacao": revisao.situacao, "exige_aditivo": revisao.exige_aditivo}


@router.post("/formalizacoes/{id}/liberar-producao")
def liberar_producao(id: int, ctx: Contexto = Depends(perm(FOR, "liberar")),
                     db: Session = Depends(get_db)):
    """Liberação para suprimentos/fábrica: exige liberações, assinatura, revisão, medição e entrada."""
    f = service.liberar_producao(db, _formalizacao(db, id, ctx), ctx.usuario.id)
    from app.modules.integracoes import reacoes  # claude-2 — V10 pacote B (AUT-031): a engenharia nasce na hora
    reacoes.processar_agora(db, "project_case_opened")
    db.commit()
    return service.acompanhamento(db, f)


# ---- suprimentos, estoque e faturamento ----------------------------------------------

@router.post("/formalizacoes/{id}/pedido-fornecedor")
def pedido_fornecedor(id: int, dados: PedidoFornecedorIn, ctx: Contexto = Depends(perm(FOR, "alterar")),
                      db: Session = Depends(get_db)):
    item = service.registrar_pedido_fornecedor(
        db, _formalizacao(db, id, ctx), item_numero=dados.item, identificador=dados.identificador,
        sistema_dono=dados.sistema_dono, fornecedor_id=dados.fornecedor_id, quantidade=dados.quantidade,
        previsao=dados.previsao, usuario_id=ctx.usuario.id, condicao_pagamento_id=dados.condicao_pagamento_id,
        preco_unitario=dados.preco_unitario, local_id=dados.local_id)
    db.commit()
    return {"item": item.item, "quantidade_comprada": item.quantidade_comprada,
            "previsao_entrega": item.previsao_entrega, **service.ultimo_pedido_compra(db, item)}


@router.post("/formalizacoes/{id}/reservar")
def reservar(id: int, ctx: Contexto = Depends(perm(FOR, "alterar")), db: Session = Depends(get_db)):
    resultado = service.reservar(db, _formalizacao(db, id, ctx), ctx.usuario.id)
    db.commit()
    return resultado


@router.post("/formalizacoes/{id}/pedido-venda", status_code=201)
def pedido_venda(id: int, dados: PedidoVendaIn, ctx: Contexto = Depends(perm(FOR, "faturar")),
                 db: Session = Depends(get_db)):
    """Gera o pedido de venda no ERP, que segue para faturamento, estoque, fiscal e financeiro."""
    movimento = service.gerar_pedido_venda(db, _formalizacao(db, id, ctx), ctx.usuario.id,
                                           dados.tipo_movimento_id, dados.local_id)
    db.commit()
    return {"movimento_id": movimento.id, "status": movimento.status,
            "valor_total": movimento.valor_total}


@router.post("/formalizacoes/{id}/titulos")
def gerar_titulos(id: int, ctx: Contexto = Depends(perm(FOR, "faturar")), db: Session = Depends(get_db)):
    """Vincula os títulos do faturamento. Recusa se outro sistema já é o dono do título."""
    resultado = service.gerar_titulos(db, _formalizacao(db, id, ctx), ctx.usuario.id)
    db.commit()
    return {"titulos": resultado}


@router.post("/formalizacoes/{id}/titulo-externo")
def titulo_externo(id: int, dados: TituloExternoIn, ctx: Contexto = Depends(perm(FOR, "alterar")),
                   db: Session = Depends(get_db)):
    """Título que já existe no Focco/outro ERP: vincula sem criar um segundo lançamento."""
    doc = service.vincular_titulo_existente(db, _formalizacao(db, id, ctx),
                                            identificador=dados.identificador,
                                            sistema_dono=dados.sistema_dono, valor=dados.valor,
                                            vencimento=dados.vencimento, usuario_id=ctx.usuario.id)
    db.commit()
    return {"documento_id": doc.id, "tipo": doc.tipo, "sistema_dono": doc.sistema_dono,
            "identificador": doc.identificador}


# ---- entrega, montagem, aceite e pós-venda -------------------------------------------

@router.post("/formalizacoes/{id}/agendamentos", status_code=201)
def agendar(id: int, dados: AgendamentoIn, ctx: Contexto = Depends(perm(FOR, "alterar")),
            db: Session = Depends(get_db)):
    execucao = service.agendar(db, _formalizacao(db, id, ctx), dados, ctx.usuario.id)
    db.commit()
    return {"execucao_id": execucao.id, "tipo": execucao.tipo, "etapa": execucao.etapa,
            "situacao": execucao.situacao, "data_prevista": execucao.data_prevista}


def _execucao(db: Session, id: int, ctx: Contexto) -> Execucao:
    e = db.get(Execucao, id)
    if e is None:
        raise HTTPException(404, "Execução não encontrada")
    _formalizacao(db, e.formalizacao_id, ctx)
    return e


@router.post("/execucoes/{id}/executar")
def executar(id: int, dados: ExecucaoIn, ctx: Contexto = Depends(perm(FOR, "alterar")),
             db: Session = Depends(get_db)):
    """Entrega/montagem executada. Parcial atualiza somente o que foi entregue e aceito."""
    resultado = service.executar(db, _execucao(db, id, ctx), dados, ctx.usuario.id)
    db.commit()
    return resultado


@router.post("/execucoes/{id}/aceite")
def aceite(id: int, dados: AceiteIn, ctx: Contexto = Depends(perm(FOR, "alterar")),
           db: Session = Depends(get_db)):
    f = service.aceitar(db, _execucao(db, id, ctx), aceite_cliente=dados.aceite_cliente,
                        evidencia=dados.evidencia, usuario_id=ctx.usuario.id)
    db.commit()
    return service.acompanhamento(db, f)


@router.post("/formalizacoes/{id}/assistencia", status_code=201)
def assistencia(id: int, dados: AgendamentoIn, ctx: Contexto = Depends(perm(FOR, "alterar")),
                db: Session = Depends(get_db)):
    execucao = service.abrir_assistencia(db, _formalizacao(db, id, ctx), dados, ctx.usuario.id)
    db.commit()
    return {"execucao_id": execucao.id, "tipo": execucao.tipo, "situacao": execucao.situacao}


# ---- comissões, cancelamento e aditivo -----------------------------------------------

@router.post("/formalizacoes/{id}/comissoes/apurar")
def apurar_comissoes(id: int, gatilho: str = Query("FORMALIZACAO"),
                     ctx: Contexto = Depends(perm(FOR, "aprovar")), db: Session = Depends(get_db)):
    apurados = service.apurar_comissoes(db, _formalizacao(db, id, ctx), ctx.usuario.id, gatilho.upper())
    db.commit()
    return {"apurados": apurados}


@router.post("/formalizacoes/{id}/cancelar")
def cancelar(id: int, dados: CancelamentoIn, ctx: Contexto = Depends(perm(FOR, "cancelar")),
             db: Session = Depends(get_db)):
    f = service.cancelar(db, _formalizacao(db, id, ctx), dados.motivo, ctx.usuario.id, dados.autorizacao)
    db.commit()
    return service.acompanhamento(db, f)


@router.post("/formalizacoes/{id}/distratar")
def distratar(id: int, dados: MotivoIn, ctx: Contexto = Depends(perm(FOR, "cancelar")),
              db: Session = Depends(get_db)):
    f = service.distratar(db, _formalizacao(db, id, ctx), dados.motivo, ctx.usuario.id)
    db.commit()
    return service.acompanhamento(db, f)


@router.post("/formalizacoes/{id}/aditivo", status_code=201)
def aditivo(id: int, dados: MotivoIn, revisao_id: int | None = None,
            ctx: Contexto = Depends(perm(FOR, "incluir")), db: Session = Depends(get_db)):
    """Aditivo/complementar: nova versão vinculada; o documento original é preservado."""
    novo = service.criar_aditivo(db, _formalizacao(db, id, ctx), ctx.usuario.id, dados.motivo, revisao_id)
    db.commit()
    db.refresh(novo)
    return service.acompanhamento(db, novo)


# ---- painéis e pendências ------------------------------------------------------------

@router.get("/painel")
def painel(ctx: Contexto = Depends(perm(FOR, "consultar")), db: Session = Depends(get_db)):
    return service.painel(db, ctx.coligada.id, ctx.usuario.id)


@router.get("/pendencias")
def pendencias(setor: str | None = None, marca_id: int | None = None, criticidade: str | None = None,
               abertas: bool = True, ctx: Contexto = Depends(perm(PEN, "consultar")),
               db: Session = Depends(get_db)):
    """O painel de pendências entre setores: quem tem a bola, o que falta e qual a próxima ação."""
    return service.pendencias_gerais(db, ctx.coligada.id, setor, marca_id, criticidade, abertas)


@router.post("/formalizacoes/{id}/pendencias", status_code=201)
def abrir_pendencia(id: int, dados: PendenciaIn, ctx: Contexto = Depends(perm(PEN, "incluir")),
                    db: Session = Depends(get_db)):
    p = service.abrir_pendencia(db, _formalizacao(db, id, ctx), dados.setor, dados.tipo, dados.descricao,
                                dados.proxima_acao, dados.criticidade, dados.responsavel_id, dados.prazo)
    db.commit()
    return {"pendencia_id": p.id, "setor": p.setor, "estado": p.estado}


def _pendencia(db: Session, id: int, ctx: Contexto) -> Pendencia:
    p = db.get(Pendencia, id)
    if p is None:
        raise HTTPException(404, "Pendência não encontrada")
    _formalizacao(db, p.formalizacao_id, ctx)
    return p


@router.post("/pendencias/{id}/assumir")
def assumir(id: int, ctx: Contexto = Depends(perm(PEN, "alterar")), db: Session = Depends(get_db)):
    p = service.assumir_pendencia(db, _pendencia(db, id, ctx), ctx.usuario.id)
    db.commit()
    return {"pendencia_id": p.id, "estado": p.estado, "assumida_em": p.assumida_em}


@router.post("/pendencias/{id}/resolver")
def resolver(id: int, dados: ResolucaoPendenciaIn, ctx: Contexto = Depends(perm(PEN, "alterar")),
             db: Session = Depends(get_db)):
    p = service.resolver_pendencia(db, _pendencia(db, id, ctx), ctx.usuario.id, dados.resolucao,
                                   dados.devolver_para)
    db.commit()
    return {"pendencia_id": p.id, "estado": p.estado, "devolvida_para": p.devolvida_para}
