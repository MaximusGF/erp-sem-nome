"""Ficha completa do título (Atlas ERP-0093): versões, aprovação do título avulso, detector de duplicidade,
duplicar/desmembrar/agrupar, trava por remessa enviada ao banco, parcelas irmãs e as abas de cobrança, contábil,
documentos, auditoria e relacionamentos. Sem commit; a rota confirma."""
import hashlib
import json
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.financeiro.models import (
    ABERTO, APROVACAO, CANCELADO, PENDENTES, AlertaDuplicidade, Baixa, Titulo, TituloAnexo, TituloComplemento,
    TituloRelacao, TituloVersao,
)

CAMPOS_VERSAO = ("tipo_documento_id", "prefixo", "numero", "parcela", "numero_bancario", "parceiro_id", "natureza_id",
                 "centro_custo_id", "conta_prevista_id", "emissao", "vencimento", "data_previsao_baixa", "valor",
                 "saldo", "juros_mes", "multa_percentual", "dias_carencia", "desconto_antecipacao",
                 "data_limite_desconto", "historico", "status")
DOC_TITULO = "FIN_TITULO"  # documento do workflow de aprovação do título avulso
TAMANHO_ANEXO = 10 * 1024 * 1024


def _usuario(db: Session) -> int | None:
    return db.info.get("usuario_id")


# ---- versões ---------------------------------------------------------------------------------------

def registrar_versao(db: Session, titulo: Titulo, operacao: str, motivo: str | None = None) -> TituloVersao:
    n = (db.scalar(select(func.max(TituloVersao.versao)).where(TituloVersao.titulo_id == titulo.id)) or 0) + 1
    dados = {c: (str(getattr(titulo, c)) if getattr(titulo, c) is not None else None) for c in CAMPOS_VERSAO}
    dados["rateios"] = [{"centro_custo_id": r.centro_custo_id, "percentual": str(r.percentual)} for r in titulo.rateios]
    v = TituloVersao(titulo_id=titulo.id, versao=n, operacao=operacao, motivo=(motivo or "")[:250] or None,
                     dados=json.dumps(dados), usuario_id=_usuario(db), criada_em=datetime.now())
    db.add(v)
    db.flush()
    return v


def versoes(db: Session, titulo_id: int) -> list[dict]:
    saida, lista = [], db.scalars(select(TituloVersao).where(TituloVersao.titulo_id == titulo_id)
                                  .order_by(TituloVersao.versao)).all()
    for i, v in enumerate(lista):
        dados = json.loads(v.dados)
        depois = json.loads(lista[i + 1].dados) if i + 1 < len(lista) else None
        mudou = {k: {"de": dados.get(k), "para": depois.get(k)} for k in dados if depois and dados.get(k) != depois.get(k)}
        saida.append({"versao": v.versao, "operacao": v.operacao, "motivo": v.motivo, "usuario_id": v.usuario_id,
                      "criada_em": v.criada_em, "dados": dados, "alteracoes_seguintes": mudou})
    return saida


# ---- remessa enviada ao banco ----------------------------------------------------------------------

def remessa_enviada(db: Session, titulo: Titulo) -> str | None:
    """Descreve o documento bancário em curso que impede mexer no título sem instrução ao banco."""
    from app.modules.bancario.models import (
        ACEITA, AUTORIZADA, ENVIADA, RECEBIDA_BANCO, RESULTADO_DESCONHECIDO, OrdemBancaria,
    )
    from app.modules.cobranca.models import BAIXA_SOLICITADA, EM_REMESSA, REGISTRADO, Boleto
    b = db.scalar(select(Boleto).where(Boleto.titulo_id == titulo.id,
                                       Boleto.estado.in_((EM_REMESSA, REGISTRADO, BAIXA_SOLICITADA))))
    if b:
        return f"boleto {b.nosso_numero} {b.estado.lower()} no banco: envie a instrução de baixa ou alteração antes"
    o = db.scalar(select(OrdemBancaria).where(OrdemBancaria.titulo_id == titulo.id, OrdemBancaria.estado.in_(
        (AUTORIZADA, ENVIADA, RECEBIDA_BANCO, ACEITA, RESULTADO_DESCONHECIDO))))
    if o:
        return f"ordem de pagamento {o.seu_numero} {o.estado.lower()} no banco: cancele a ordem antes"
    return None


def exigir_sem_remessa(db: Session, titulo: Titulo, operacao: str) -> None:
    motivo = remessa_enviada(db, titulo)
    if motivo:
        raise RegraNegocio(f"{operacao} bloqueada: {motivo}")


# ---- duplicidade -----------------------------------------------------------------------------------

def semelhantes(db: Session, titulo: Titulo) -> list[tuple[Titulo, str]]:
    base = select(Titulo).where(Titulo.id != titulo.id, Titulo.tipo == titulo.tipo,
                                Titulo.parceiro_id == titulo.parceiro_id, Titulo.status != CANCELADO)
    achados: dict[int, tuple[Titulo, str]] = {}
    for t in db.scalars(base.where(Titulo.valor == titulo.valor,
                                   Titulo.vencimento.between(titulo.vencimento - timedelta(days=5),
                                                             titulo.vencimento + timedelta(days=5)))):
        achados[t.id] = (t, f"Mesmo valor e vencimento próximo ({t.vencimento:%d/%m/%Y})")
    if titulo.numero_bancario:
        for t in db.scalars(base.where(Titulo.numero_bancario == titulo.numero_bancario)):
            achados[t.id] = (t, "Mesmo nosso número / documento bancário")
    comp = db.scalar(select(TituloComplemento).where(TituloComplemento.titulo_id == titulo.id))
    if comp and comp.codigo_barras:
        for c in db.scalars(select(TituloComplemento).where(TituloComplemento.codigo_barras == comp.codigo_barras,
                                                            TituloComplemento.titulo_id != titulo.id)):
            t = db.get(Titulo, c.titulo_id)
            if t.status != CANCELADO:
                achados[t.id] = (t, "Mesmo código de barras")
    return list(achados.values())


def verificar_duplicidade(db: Session, titulo: Titulo, bloquear: bool, confirmado: bool) -> list[AlertaDuplicidade]:
    lista = semelhantes(db, titulo)
    if lista and bloquear and not confirmado:
        t, motivo = lista[0]
        raise RegraNegocio(f"Possível duplicidade com {t.prefixo}{t.numero}/{t.parcela} ({motivo}). "
                           "Confirme a inclusão marcando 'confirmar duplicidade'")
    alertas = [AlertaDuplicidade(titulo_id=titulo.id, semelhante_id=t.id, motivo=m, criado_em=datetime.now())
               for t, m in lista]
    db.add_all(alertas)
    db.flush()
    return alertas


def resolver_alerta(db: Session, alerta: AlertaDuplicidade, resolucao: str) -> AlertaDuplicidade:
    if alerta.resolvido:
        raise RegraNegocio("Alerta já resolvido")
    alerta.resolvido, alerta.resolucao = True, resolucao[:200]
    return alerta


def duplicidades_pendentes(db: Session, filiais: list[int]) -> list[dict]:
    saida = []
    for a, t in db.execute(select(AlertaDuplicidade, Titulo).join(Titulo, Titulo.id == AlertaDuplicidade.titulo_id)
                           .where(AlertaDuplicidade.resolvido.is_(False), Titulo.filial_id.in_(filiais))
                           .order_by(AlertaDuplicidade.id.desc())):
        s = db.get(Titulo, a.semelhante_id)
        saida.append({"id": a.id, "motivo": a.motivo, "criado_em": a.criado_em, "titulo": _resumo(t), "semelhante": _resumo(s)})
    return saida


# ---- aprovação do título avulso ---------------------------------------------------------------------

def exige_aprovacao(db: Session, titulo: Titulo) -> bool:
    from app.modules.financeiro import service
    p = service.parametros(db, service.coligada_de(db, titulo.filial_id))
    return titulo.origem == "MANUAL" and p.aprova_titulo_acima is not None and titulo.valor > p.aprova_titulo_acima


def _processo_titulo(db: Session):
    from app.modules.workflow.models import ProcessoWorkflow
    return db.scalars(select(ProcessoWorkflow).where(ProcessoWorkflow.codigo == DOC_TITULO,
                                                     ProcessoWorkflow.ativo)).first()


def colocar_em_aprovacao(db: Session, titulo: Titulo) -> None:
    from app.modules.financeiro import service
    titulo.status = APROVACAO
    registrar_versao(db, titulo, "CRIACAO", "Aguardando aprovação do título avulso")
    if _processo_titulo(db):
        from app.modules.workflow import service as wkf
        wkf.abrir(db, codigo_processo=DOC_TITULO, coligada_id=service.coligada_de(db, titulo.filial_id),
                  filial_id=titulo.filial_id, documento_tipo=DOC_TITULO, documento_id=titulo.id,
                  descricao=f"Título {titulo.tipo.lower()} {titulo.prefixo}{titulo.numero}/{titulo.parcela} — "
                            f"{titulo.parceiro.nome}", solicitante_id=_usuario(db), valor=titulo.valor,
                  documento_numero=f"{titulo.prefixo}{titulo.numero}/{titulo.parcela}")


def _criador(db: Session, titulo: Titulo) -> int | None:
    v = db.scalar(select(TituloVersao).where(TituloVersao.titulo_id == titulo.id, TituloVersao.operacao == "CRIACAO"))
    return v.usuario_id if v else None


def aprovar_titulo(db: Session, titulo: Titulo, usuario_id: int) -> Titulo:
    from app.modules.financeiro import service
    if titulo.status != APROVACAO:
        raise RegraNegocio("Título não está aguardando aprovação")
    if _processo_titulo(db):
        from app.modules.workflow import service as wkf
        if not wkf.aprovado(db, DOC_TITULO, titulo.id):
            raise RegraNegocio("Título ainda não aprovado no workflow")
    elif _criador(db, titulo) == usuario_id:
        raise RegraNegocio("Quem incluiu o título não o aprova")
    registrar_versao(db, titulo, "APROVACAO", "Título liberado")
    titulo.status = ABERTO
    service._contabilizar_provisao(db, titulo)
    db.flush()
    return titulo


def reprovar_titulo(db: Session, titulo: Titulo, usuario_id: int, motivo: str) -> Titulo:
    if titulo.status != APROVACAO:
        raise RegraNegocio("Título não está aguardando aprovação")
    if not motivo.strip():
        raise RegraNegocio("Reprovação exige motivo")
    if _processo_titulo(db):
        from app.modules.workflow import service as wkf
        wkf.cancelar_do_documento(db, DOC_TITULO, titulo.id, usuario_id, f"Reprovado: {motivo}")
    registrar_versao(db, titulo, "REPROVACAO", motivo)
    titulo.status, titulo.saldo = CANCELADO, ZERO
    titulo.data_cancelamento, titulo.motivo_cancelamento = date.today(), f"Reprovado: {motivo}"[:200]
    db.flush()
    return titulo


# ---- duplicar, desmembrar e agrupar ------------------------------------------------------------------

def _relacionar(db: Session, origem: Titulo, destino: Titulo, tipo: str, valor: Decimal) -> None:
    db.add(TituloRelacao(origem_id=origem.id, destino_id=destino.id, tipo=tipo, valor=q(valor),
                         criada_em=datetime.now(), usuario_id=_usuario(db)))


def _dados_base(titulo: Titulo, **troca):
    from app.modules.financeiro.schemas import RateioIn, TituloIn
    base = {c: getattr(titulo, c) for c in ("tipo", "tipo_documento_id", "prefixo", "numero", "parcela", "parceiro_id",
                                            "natureza_id", "centro_custo_id", "conta_prevista_id", "emissao",
                                            "vencimento", "juros_mes", "multa_percentual", "dias_carencia",
                                            "historico")}
    base["rateios"] = [RateioIn(centro_custo_id=r.centro_custo_id, percentual=r.percentual) for r in titulo.rateios]
    base.update(troca)
    base.setdefault("data_previsao_baixa", None)
    return TituloIn(**base)


def _copiar_complemento(db: Session, origem: Titulo, destino: Titulo, sem_bancario: bool = True) -> None:
    c = db.scalar(select(TituloComplemento).where(TituloComplemento.titulo_id == origem.id))
    if c is None:
        return
    campos = {k.key: getattr(c, k.key) for k in c.__mapper__.column_attrs if k.key not in ("id", "titulo_id")}
    if sem_bancario:
        for k in ("codigo_barras", "linha_digitavel", "pix_copia_cola", "pix_e2e_id", "autenticacao_bancaria",
                  "codigo_retorno_bancario", "remessa_externa"):
            campos[k] = None
    db.add(TituloComplemento(titulo_id=destino.id, **campos))


def _proxima_parcela(db: Session, titulo: Titulo) -> int:
    return (db.scalar(select(func.max(Titulo.parcela)).where(
        Titulo.filial_id == titulo.filial_id, Titulo.tipo == titulo.tipo, Titulo.prefixo == titulo.prefixo,
        Titulo.numero == titulo.numero, Titulo.parceiro_id == titulo.parceiro_id)) or 0) + 1


def duplicar(db: Session, titulo: Titulo, numero: str | None, vencimento: date, emissao: date | None,
             valor: Decimal | None) -> Titulo:
    """Cópia independente (novo documento): passa pelas mesmas validações, aprovação e duplicidade."""
    from app.modules.financeiro import service
    if titulo.adiantamento:
        raise RegraNegocio("Adiantamento não se duplica")
    novo_numero = numero or titulo.numero
    dados = _dados_base(titulo, numero=novo_numero, vencimento=vencimento, emissao=emissao or date.today(),
                        valor=valor or titulo.valor,
                        parcela=_proxima_parcela(db, titulo) if novo_numero == titulo.numero else 1)
    novo = service.criar_titulo(db, titulo.filial_id, dados)
    _copiar_complemento(db, titulo, novo)
    _relacionar(db, titulo, novo, "DUPLICADO", novo.valor)
    db.flush()
    return novo


def desmembrar(db: Session, titulo: Titulo, parcelas: list[dict]) -> list[Titulo]:
    """O saldo vira várias parcelas. O original é baixado por substituição (sem caixa nem contábil) e as novas
    herdam a provisão contábil dele."""
    from app.modules.financeiro import service
    if titulo.status not in PENDENTES or titulo.adiantamento:
        raise RegraNegocio("Só título pendente (não adiantamento) é desmembrado")
    if len(parcelas) < 2:
        raise RegraNegocio("Desmembre em pelo menos duas parcelas")
    exigir_sem_remessa(db, titulo, "Desmembramento")
    total = q(sum((Decimal(str(p["valor"])) for p in parcelas), ZERO))
    if total != q(titulo.saldo):
        raise RegraNegocio(f"As parcelas somam {total}; o saldo do título é {titulo.saldo}")
    if any(p["vencimento"] < titulo.emissao for p in parcelas):
        raise RegraNegocio("Vencimento anterior à emissão")
    registrar_versao(db, titulo, "DESMEMBRAMENTO", f"Desmembrado em {len(parcelas)} parcelas")
    proxima = _proxima_parcela(db, titulo)
    novos = []
    for i, p in enumerate(parcelas):
        dados = _dados_base(titulo, parcela=proxima + i, vencimento=p["vencimento"], valor=Decimal(str(p["valor"])))
        novo = service.criar_titulo(db, titulo.filial_id, dados, origem="DESMEMBRAMENTO", contabilizar=False)
        novo.origem_id = titulo.id
        _copiar_complemento(db, titulo, novo)
        _relacionar(db, titulo, novo, "DESMEMBRADO", novo.valor)
        novos.append(novo)
    db.flush()
    service.baixar_por_substituicao(db, titulo, titulo.saldo, date.today(), "SUBSTITUICAO",
                                    f"Desmembrado em {len(parcelas)} parcelas", novos[0].id, _usuario(db))
    return novos


def agrupar(db: Session, titulos: list[Titulo], numero: str, vencimento: date) -> Titulo:
    """Vários títulos pendentes do mesmo parceiro e tipo viram um só, pela soma dos saldos."""
    from app.modules.financeiro import service
    if len(titulos) < 2:
        raise RegraNegocio("Agrupe pelo menos dois títulos")
    base = titulos[0]
    for t in titulos:
        if t.status not in PENDENTES or t.adiantamento:
            raise RegraNegocio(f"Título {t.prefixo}{t.numero}/{t.parcela} não está pendente")
        if (t.parceiro_id, t.tipo, t.filial_id) != (base.parceiro_id, base.tipo, base.filial_id):
            raise RegraNegocio("Só se agrupam títulos do mesmo parceiro, tipo e filial")
        exigir_sem_remessa(db, t, "Agrupamento")
    total = q(sum((t.saldo for t in titulos), ZERO))
    dados = _dados_base(base, numero=numero, parcela=1, vencimento=vencimento, emissao=date.today(), valor=total,
                        historico=f"Agrupamento de {len(titulos)} títulos", rateios=[])
    novo = service.criar_titulo(db, base.filial_id, dados, origem="AGRUPAMENTO", contabilizar=False)
    novo.origem_id = base.id
    for t in titulos:
        registrar_versao(db, t, "AGRUPAMENTO", f"Agrupado no título {numero}")
        _relacionar(db, t, novo, "AGRUPADO", t.saldo)
        service.baixar_por_substituicao(db, t, t.saldo, date.today(), "SUBSTITUICAO", f"Agrupado no título {numero}",
                                        novo.id, _usuario(db))
    db.flush()
    return novo


def origens_substituidas(db: Session, titulo: Titulo) -> list[Titulo]:
    return [db.get(Titulo, r.origem_id) for r in db.scalars(select(TituloRelacao).where(
        TituloRelacao.destino_id == titulo.id, TituloRelacao.tipo.in_(("DESMEMBRADO", "AGRUPADO"))))]


# ---- anexos ------------------------------------------------------------------------------------------

def anexar(db: Session, titulo: Titulo, nome: str, tipo: str, conteudo_tipo: str | None, conteudo: bytes) -> TituloAnexo:
    if not conteudo:
        raise RegraNegocio("Arquivo vazio")
    if len(conteudo) > TAMANHO_ANEXO:
        raise RegraNegocio("Anexo maior que 10 MB")
    h = hashlib.sha256(conteudo).hexdigest()
    if db.scalar(select(TituloAnexo.id).where(TituloAnexo.titulo_id == titulo.id, TituloAnexo.hash_sha256 == h)):
        raise RegraNegocio("Este arquivo já está anexado ao título")
    a = TituloAnexo(titulo_id=titulo.id, tipo=tipo, nome=nome[:150], conteudo_tipo=conteudo_tipo, hash_sha256=h,
                    tamanho=len(conteudo), conteudo=conteudo, usuario_id=_usuario(db), criado_em=datetime.now())
    db.add(a)
    db.flush()
    return a


# ---- ficha (todas as abas) ---------------------------------------------------------------------------

def _resumo(t: Titulo | None) -> dict | None:
    if t is None:
        return None
    return {"id": t.id, "tipo": t.tipo, "documento": f"{t.prefixo}{t.numero}/{t.parcela}", "parceiro": t.parceiro.nome,
            "vencimento": t.vencimento, "valor": t.valor, "saldo": t.saldo, "status": t.status, "origem": t.origem}


def parcelas_irmas(db: Session, titulo: Titulo) -> list[dict]:
    irmas = db.scalars(select(Titulo).where(Titulo.filial_id == titulo.filial_id, Titulo.tipo == titulo.tipo, Titulo.prefixo == titulo.prefixo,
                                            Titulo.numero == titulo.numero, Titulo.parceiro_id == titulo.parceiro_id)
                       .order_by(Titulo.parcela)).all()
    return [{**_resumo(t), "parcela": t.parcela, "juros_baixados": t.juros_baixados, "multa_baixada": t.multa_baixada,
             "desconto_baixado": t.desconto_baixado, "atual": t.id == titulo.id} for t in irmas]


def ficha(db: Session, titulo: Titulo) -> dict:
    from app.modules.contabil.models import Lancamento, Partida, PlanoConta
    from app.modules.seguranca.models import AuditoriaAlteracao
    comp = db.scalar(select(TituloComplemento).where(TituloComplemento.titulo_id == titulo.id))
    baixas = [b.id for b in titulo.baixas]
    lancs = db.scalars(select(Lancamento).where(or_(
        (Lancamento.origem == "TITULO") & (Lancamento.origem_id == titulo.id),
        (Lancamento.origem == "BAIXA") & (Lancamento.origem_id.in_(baixas or [0])))).order_by(Lancamento.data, Lancamento.id)).all()
    contabil = []
    for l in lancs:
        partidas = db.execute(select(Partida, PlanoConta).join(PlanoConta, PlanoConta.id == Partida.conta_id)
                              .where(Partida.lancamento_id == l.id)).all()
        contabil.append({"id": l.id, "numero": l.numero, "data": l.data, "origem": l.origem, "historico": l.historico,
                         "estornado": l.estornado, "partidas": [{"conta": f"{c.codigo} {c.descricao}", "tipo": p.tipo,
                                                                 "valor": p.valor} for p, c in partidas]})
    cobranca = _cobranca(db, titulo)
    relacoes = [{"tipo": r.tipo, "sentido": "ORIGEM" if r.destino_id == titulo.id else "DESTINO", "valor": r.valor,
                 "criada_em": r.criada_em,
                 "titulo": _resumo(db.get(Titulo, r.origem_id if r.destino_id == titulo.id else r.destino_id))}
                for r in db.scalars(select(TituloRelacao).where(or_(TituloRelacao.origem_id == titulo.id,
                                                                    TituloRelacao.destino_id == titulo.id)))]
    if titulo.acordo_id:
        relacoes.append({"tipo": "ACORDO", "sentido": "DESTINO", "valor": titulo.valor, "criada_em": None,
                         "titulo": None, "acordo_id": titulo.acordo_id})
    auditoria = [{"data_hora": a.data_hora, "usuario_id": a.usuario_id, "operacao": a.operacao, "campo": a.campo,
                  "de": a.valor_anterior, "para": a.valor_novo}
                 for a in db.scalars(select(AuditoriaAlteracao).where(
                     AuditoriaAlteracao.tabela == "titulos", AuditoriaAlteracao.registro_id == str(titulo.id))
                     .order_by(AuditoriaAlteracao.id.desc()).limit(200))]
    anexos = [{"id": a.id, "tipo": a.tipo, "nome": a.nome, "hash_sha256": a.hash_sha256, "tamanho": a.tamanho,
               "criado_em": a.criado_em} for a in db.scalars(select(TituloAnexo).where(TituloAnexo.titulo_id == titulo.id))]
    alertas = [{"id": a.id, "motivo": a.motivo, "resolvido": a.resolvido, "resolucao": a.resolucao,
                "semelhante": _resumo(db.get(Titulo, a.semelhante_id))}
               for a in db.scalars(select(AlertaDuplicidade).where(AlertaDuplicidade.titulo_id == titulo.id))]
    return {"titulo": _resumo(titulo),
            "complemento": {k.key: getattr(comp, k.key) for k in comp.__mapper__.column_attrs} if comp else None,
            "parcelas": parcelas_irmas(db, titulo), "cobranca": cobranca, "contabil": contabil, "anexos": anexos,
            "auditoria": auditoria, "versoes": versoes(db, titulo.id), "relacionamentos": relacoes,
            "alertas_duplicidade": alertas, "remessa_enviada": remessa_enviada(db, titulo),
            "rateios": [{"centro_custo_id": r.centro_custo_id, "percentual": r.percentual, "valor": r.valor}
                        for r in titulo.rateios],
            "baixas": [{"id": b.id, "data": b.data, "valor": b.valor, "tipo": b.tipo, "forma_pagamento": b.forma_pagamento,
                        "conta_bancaria_id": b.conta_bancaria_id, "comprovante": b.numero_documento,
                        "estornada": b.estornada} for b in titulo.baixas]}


def _cobranca(db: Session, titulo: Titulo) -> dict:
    from app.modules.cobranca.models import Boleto, CobrancaPix
    from app.modules.financeiro_gestao.models import OcorrenciaCobranca
    boletos = [{"id": b.id, "nosso_numero": b.nosso_numero, "estado": b.estado, "linha_digitavel": b.linha_digitavel,
                "vencimento": b.vencimento, "valor": b.valor}
               for b in db.scalars(select(Boleto).where(Boleto.titulo_id == titulo.id).order_by(Boleto.id))]
    pix = [{"id": p.id, "txid": p.txid, "estado": p.estado, "valor": p.valor}
           for p in db.scalars(select(CobrancaPix).where(CobrancaPix.titulo_id == titulo.id).order_by(CobrancaPix.id))]
    ocorrencias = [{"id": o.id, "data": o.data, "tipo": o.tipo, "descricao": o.descricao,
                    "data_promessa": o.data_promessa, "valor_prometido": o.valor_prometido}
                   for o in db.scalars(select(OcorrenciaCobranca).where(OcorrenciaCobranca.titulo_id == titulo.id)
                                       .order_by(OcorrenciaCobranca.data.desc()))]
    return {"boletos": boletos, "pix": pix, "ocorrencias": ocorrencias}
