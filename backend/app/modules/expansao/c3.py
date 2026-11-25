"""V10 pacote C3 — marketing, showroom, inovação e expansão: regras e efeitos novos que ligam os registros do motor
de expansão a outros módulos (CRM, qualidade, estoque, BI, produção). As definições em `definicoes_*.py` chamam
estas funções (import tardio); as consultas novas ficam em `c3_rotas.py`.

Tudo aqui grava só em tabelas do ERP; nada chama serviço externo.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal

from app.common import RegraNegocio
from app.modules.expansao import motor


def exigir(cond, msg: str) -> None:
    if not cond:
        raise RegraNegocio(msg)


def _criar(db, ctx, tipo: str, dados: dict, filial_id=None) -> motor.RegistroExpansao:
    return motor.criar(db, ctx, motor.ENTIDADES[tipo], dados, None, filial_id)


# ---- AUT-041: ideia selecionada vira experimento planejado ---------------------------------------------------

def guarda_selecionar_ideia(db, ctx, r, e) -> None:
    d = r.dados
    faltam = [rot for k, rot in (("hipotese", "hipótese"), ("esforco", "esforço (P/M/G)"), ("custo_estimado", "custo estimado"),
                                 ("evidencia", "evidência")) if d.get(k) in (None, "")]
    exigir(not faltam, f"Complete a triagem antes de selecionar: faltam {', '.join(faltam)}")


def efeito_selecionar_ideia(db, ctx, r, e) -> None:
    if r.dados.get("experimento_id"):
        return  # idempotente: a ideia já gerou o experimento
    d = r.dados
    exp = _criar(db, ctx, "experimento", {
        "titulo": f"Experimento: {r.titulo}"[:200], "ideia_id": r.id, "problema": d["problema"], "hipotese": d["hipotese"],
        "metrica_sucesso": "A definir na preparação do experimento", "baseline": "A medir antes de iniciar",
        "limite_risco": {"P": "BAIXO", "M": "MEDIO", "G": "ALTO"}[d["esforco"]],
        "inicio": date.today().isoformat(), "fim": (date.today() + timedelta(days=30)).isoformat()})
    r.dados = {**r.dados, "experimento_id": exp.id, "experimento_numero": exp.numero}
    motor.historico(db, r, ctx, "EXPERIMENTO_CRIADO", detalhe=f"{exp.numero} em PLANEJADO (executar continua exigindo aprovação)")


# ---- AUT-045 / V10-MKT-05: piloto validado abre a implantação ---------------------------------------------------

def efeito_validar_piloto(db, ctx, r, e) -> None:
    """Piloto validado gera, uma única vez, a iniciativa (PMO), o benefício a medir e a mudança interna a implantar,
    todos ligados ao piloto. A mudança só fica vigente depois que o dono operacional aceita a transição."""
    if r.dados.get("mudanca_interna_id"):
        return
    d = r.dados
    dono = d["dono_operacional_id"]
    metrica, base, res = d["metrica_impacto"], d["baseline_metrica"], d["resultado_metrica"]
    ini = _criar(db, ctx, "iniciativa", {
        "titulo": f"Implantar: {r.titulo}"[:200], "objetivo": f"Implantar o que o piloto {r.numero} validou ({d.get('escopo')})",
        "patrocinador_id": dono, "dono_negocio_id": dono,
        "beneficio_esperado": f"{metrica}: de {base} (baseline) para {res} (medido no piloto {r.numero})", "prioridade": "MEDIA"})
    motor.incluir_item(db, ctx, motor.ENTIDADES["iniciativa"], ini, "alternativas",
                       {"cenario": f"Implantar conforme o piloto {r.numero}", "beneficio": f"{metrica}: {base} -> {res}"}, None)
    ben = _criar(db, ctx, "beneficio", {"titulo": f"Benefício do piloto {r.numero}: {metrica}"[:200], "iniciativa_id": ini.id,
                                       "indicador": metrica, "baseline": base, "meta": res})
    mud = _criar(db, ctx, "mudanca_interna", {
        "titulo": f"Mudança do piloto {r.numero}: {r.titulo}"[:200], "processo": d.get("area") or "A definir", "publico": d.get("area") or "A definir",
        "data_vigencia": (date.today() + timedelta(days=30)).isoformat(), "piloto_id": r.id, "dono_operacional_id": dono})
    r.dados = {**r.dados, "iniciativa_id": ini.id, "beneficio_id": ben.id, "mudanca_interna_id": mud.id}
    motor.historico(db, r, ctx, "IMPLANTACAO_ABERTA", detalhe=f"{ini.numero}, {ben.numero}, {mud.numero}")


# ---- V10-BI-04: melhoria ligada ao indicador do catálogo do BI --------------------------------------------------

def janelas_melhoria(r, data_avaliacao: str | None = None) -> tuple[tuple[date, date], tuple[date, date]]:
    impl = r.dados.get("_implantar_em")
    exigir(impl, "Melhoria ainda não implantada: não há janela antes/depois")
    di = datetime.fromisoformat(impl).date()
    fim = date.fromisoformat(data_avaliacao[:10]) if data_avaliacao else date.today()
    return (di - timedelta(days=30), di - timedelta(days=1)), (di, max(fim, di))


def medir_indicador(db, ctx, codigo: str, janela: tuple[date, date]):
    from app.modules.bi import service as bi
    ind = bi.indicador_da_coligada(db, ctx, codigo)
    v = bi.avaliar_indicador(db, ctx, ind, janela[0], janela[1])["valor"]
    return v


def medicao_melhoria(db, ctx, r, data_avaliacao: str | None = None) -> dict:
    cod = r.dados.get("indicador_codigo")
    exigir(cod, "A melhoria não está ligada a um indicador do catálogo do BI")
    antes, depois = janelas_melhoria(r, data_avaliacao)
    return {"indicador": cod, "janela_antes": [antes[0].isoformat(), antes[1].isoformat()],
            "janela_depois": [depois[0].isoformat(), depois[1].isoformat()],
            "baseline_observado": medir_indicador(db, ctx, cod, antes), "observado": medir_indicador(db, ctx, cod, depois),
            "baseline_digitado": r.dados.get("baseline"), "meta": r.dados.get("meta")}


def guarda_verificar_melhoria(db, ctx, r, e) -> None:
    """Com indicador do catálogo, o resultado vem da leitura do BI na janela depois da implantação; sem medição
    (nem digitada, no caso de indicador manual) a melhoria não é verificada."""
    if r.dados.get("indicador_codigo"):
        if e.get("resultado") is None:
            e["resultado"] = medir_indicador(db, ctx, r.dados["indicador_codigo"], janelas_melhoria(r, e["data_avaliacao"])[1])
            e["resultado_fonte"] = "BI"
        exigir(e.get("resultado") is not None, "O indicador do BI não devolveu valor na janela: não há medição para verificar")
    exigir(e.get("resultado") is not None, "Informe o resultado medido: a melhoria não encerra sem medição")


def validar_melhoria(db, ctx, d: dict) -> None:
    if d.get("indicador_codigo"):
        from app.modules.bi import service as bi
        bi.indicador_da_coligada(db, ctx, d["indicador_codigo"])  # 404/422 quando o código não existe na coligada


# ==== AUT-037: lembrete das visitas do showroom ===================================================================

HORAS_LEMBRETE = 2


def lembrar_visitas(db, agora: datetime | None = None, horas: int = HORAS_LEMBRETE) -> int:
    """Rotina: avisa o consultor e o responsável da agenda `horas` antes da visita — um aviso por horário. Visita
    reagendada tem novo horário e, portanto, novo aviso (o aviso do horário antigo é dado como lido)."""
    from sqlalchemy import select
    from app.modules.workflow.models import Notificacao
    from app.modules.workflow.notificacoes import notificar
    agora = agora or datetime.now()
    n = 0
    for v in db.scalars(select(motor.RegistroExpansao).where(motor.RegistroExpansao.tipo == "agenda_showroom",
                                                             motor.RegistroExpansao.estado == "AGENDADA")):
        ini = datetime.fromisoformat(v.dados["inicio"])
        chave = f"visita-lembrete:{v.id}:{v.dados['inicio']}"
        if not (ini - timedelta(hours=horas) <= agora < ini) or db.scalar(select(Notificacao.id).where(Notificacao.chave == chave).limit(1)):
            continue  # fora da janela, ou o aviso deste horário já foi dado (lido ou não): nunca repete
        for uid in {v.dados.get("consultor_id"), v.responsavel_id} - {None}:
            notificar(db, uid, "SHOWROOM", f"Visita às {ini:%H:%M}: {v.titulo}"[:150],
                      f"Espaço {v.dados.get('espaco')}, {ini:%d/%m} das {ini:%H:%M} às {datetime.fromisoformat(v.dados['fim']):%H:%M}. "
                      f"Visitante: {v.dados.get('visitante') or 'cliente cadastrado'}.",
                      link=f"/expansao/agenda_showroom/{v.id}", chave=chave)
        n += 1
    db.flush()
    return n


def efeito_reagendar_visita(db, ctx, r, e) -> None:
    """Visita reagendada: o aviso do horário antigo deixa de valer (marcado como lido) e o novo será criado pela rotina."""
    from sqlalchemy import select
    from app.modules.workflow.models import Notificacao
    for nt in db.scalars(select(Notificacao).where(Notificacao.chave.like(f"visita-lembrete:{r.id}:%"), Notificacao.lida_em.is_(None))):
        nt.lida_em = datetime.now()


def guarda_reagendar_visita(db, ctx, r, e) -> None:
    exigir(e["fim"] > e["inicio"], "O fim deve ser depois do início")
    exigir(datetime.fromisoformat(e["inicio"]) > datetime.now(), "O novo horário deve estar no futuro")
    from app.modules.integracoes.fluxos import local_interditado
    espaco = r.dados["espaco"]
    exigir(not local_interditado(db, r.coligada_id, espaco), f"Espaço {espaco} interditado pela manutenção: escolha outro horário")
    ini, fim = datetime.fromisoformat(e["inicio"]), datetime.fromisoformat(e["fim"])
    for o in motor.registros(db, r.coligada_id, "agenda_showroom"):
        if o.id != r.id and o.estado in ("AGENDADA", "EM_ATENDIMENTO") and o.dados.get("espaco", "").lower() == espaco.lower()                 and datetime.fromisoformat(o.dados["inicio"]) < fim and ini < datetime.fromisoformat(o.dados["fim"]):
            exigir(False, f"Espaço {espaco} já reservado ({o.numero}) nesse horário")


def agenda_do_consultor(db, ctx, consultor_id: int | None, dia: str | None, so_minhas: bool) -> list[dict]:
    """Agenda do showroom por consultor/dia. O visitante e o cliente só aparecem para o consultor da visita e para
    quem tem aprovação no showroom; os demais veem o horário, o espaço e 'Visitante reservado'."""
    from sqlalchemy import select
    from app.modules.cadastros.models import Parceiro
    stmt = select(motor.RegistroExpansao).where(motor.RegistroExpansao.tipo == "agenda_showroom",
                                                motor.RegistroExpansao.coligada_id == ctx.coligada.id,
                                                motor.RegistroExpansao.filial_id.in_(ctx.filiais_ids),
                                                motor.RegistroExpansao.estado.in_(("SOLICITADA", "AGENDADA", "EM_ATENDIMENTO")))
    gestor = ctx.usuario.admin or ctx.pode("EXP_SHOWROOM", "aprovar")
    out = []
    for v in db.scalars(stmt.order_by(motor.RegistroExpansao.id)):
        d = v.dados
        alvo = ctx.usuario.id if so_minhas else consultor_id
        if alvo and d.get("consultor_id") != alvo:
            continue
        if dia and not d["inicio"].startswith(dia[:10]):
            continue
        meu = d.get("consultor_id") == ctx.usuario.id
        visivel = meu or gestor
        cli = db.get(Parceiro, d["cliente_id"]) if d.get("cliente_id") and visivel else None
        out.append({"id": v.id, "numero": v.numero, "estado": v.estado, "inicio": d["inicio"], "fim": d["fim"], "espaco": d["espaco"],
                    "consultor_id": d.get("consultor_id"), "finalidade": d["finalidade"] if visivel else None,
                    "visitante": (cli.nome if cli else d.get("visitante")) if visivel else "Visitante reservado",
                    "titulo": v.titulo if visivel else "Visita agendada", "minha": meu})
    return sorted(out, key=lambda x: x["inicio"])


# ==== QR por registro (amostra, peça do showroom, protótipo) ======================================================

QR_TIPOS = ("amostra", "peca_showroom", "prototipo")


def caminho_qr(tipo: str, id: int) -> str:
    return f"/expansao/{tipo}/{id}"


def qr_svg(texto: str, tamanho: int = 220) -> str:
    from reportlab.graphics import renderSVG
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing
    w = QrCodeWidget(texto)
    x0, y0, x1, y1 = w.getBounds()
    d = Drawing(tamanho, tamanho, transform=[tamanho / (x1 - x0), 0, 0, tamanho / (y1 - y0), 0, 0])
    d.add(w)
    return renderSVG.drawToString(d)


# ==== AUT-038: vitrine da peça do showroom (tablet) ===============================================================

def vitrine_peca(db, ctx, r) -> dict:
    """Consulta única para o tablet: produto de referência, variantes, preço vigente da tabela, disponível a prometer
    e amostras do mesmo produto. Nunca devolve custo nem margem; o preço é indicativo ("revalidado na proposta")."""
    import json
    from sqlalchemy import select
    from app.modules.cadastros.mestres_models import VarianteProduto
    from app.modules.cadastros.models import Produto
    from app.modules.comercial import operacao
    from app.modules.estoque.models import LocalEstoque
    from app.modules.movimentos.models import ItemTabelaPreco, TabelaPreco
    d = r.dados
    out = {"peca": {"id": r.id, "numero": r.numero, "titulo": r.titulo, "ambiente": d.get("ambiente"), "numero_serie": d.get("numero_serie"),
                    "condicao": d.get("condicao"), "estado": r.estado},
           "mostruario_nao_e_estoque": True, "qr": caminho_qr("peca_showroom", r.id), "produto": None, "variantes": [], "preco": None,
           "disponibilidade": [], "amostras": []}
    p = db.get(Produto, d["produto_id"]) if d.get("produto_id") else None
    if p is None:
        return out
    out["produto"] = {"id": p.id, "codigo": p.codigo, "descricao": p.descricao, "unidade": p.unidade}
    hoje = date.today()

    def preco(pid: int):
        for t in db.scalars(select(TabelaPreco).where(TabelaPreco.ativa).order_by(TabelaPreco.codigo)):
            if (t.vigencia_inicio and t.vigencia_inicio > hoje) or (t.vigencia_fim and t.vigencia_fim < hoje):
                continue
            it = db.scalar(select(ItemTabelaPreco).where(ItemTabelaPreco.tabela_id == t.id, ItemTabelaPreco.produto_id == pid))
            if it is not None:
                return {"valor": float(it.preco), "tabela": t.codigo, "vigencia_fim": t.vigencia_fim.isoformat() if t.vigencia_fim else None,
                        "aviso": "Preço indicativo: revalidado na proposta"}
        return None
    out["preco"] = preco(p.id)
    for v in db.scalars(select(VarianteProduto).where(VarianteProduto.produto_pai_id == p.id)):
        vp = db.get(Produto, v.produto_id)
        try:
            attrs = json.loads(v.atributos)
        except ValueError:
            attrs = {}
        out["variantes"].append({"produto_id": vp.id, "codigo": vp.codigo, "descricao": vp.descricao, "atributos": attrs, "preco": preco(vp.id)})
    for loc in db.scalars(select(LocalEstoque).where(LocalEstoque.filial_id == r.filial_id)):
        disp = operacao.disponibilidade(db, p.id, loc.id)
        if disp["saldo_fisico"] or disp["disponivel"]:
            out["disponibilidade"].append({"local": loc.descricao, "saldo_fisico": float(disp["saldo_fisico"]), "disponivel": float(disp["disponivel"])})
    for a in motor.registros(db, r.coligada_id, "amostra"):
        if a.dados.get("produto_id") == p.id:
            out["amostras"].append({"id": a.id, "numero": a.numero, "codigo": a.dados.get("codigo"), "estado": a.estado,
                                    "disponivel": a.estado == "DISPONIVEL"})
    return out


# ==== AUT-039 / V10-MKT-04: custódia da amostra por QR, termo e avisos de prazo ====================================

def custodia_amostra(db, ctx, a) -> dict:
    """O que o QR da amostra abre: estado, empréstimo aberto e as ações possíveis agora (emprestar/receber)."""
    abertos = [e for e in motor.registros(db, a.coligada_id, "emprestimo_amostra")
               if e.estado in ("RASCUNHO", "EMPRESTADO", "EM_INSPECAO") and any(i.get("amostra_id") == a.id for i in motor.itens(e, "itens"))]
    emp = abertos[0] if abertos else None
    acoes = []
    if emp is not None:
        acoes = [{"acao": t.acao, "rotulo": t.rotulo} for t in motor.ENTIDADES["emprestimo_amostra"].transicoes
                 if emp.estado in t.de and t.acao in ("emprestar", "receber")]
    return {"amostra": {"id": a.id, "numero": a.numero, "codigo": a.dados.get("codigo"), "titulo": a.titulo, "estado": a.estado},
            "emprestimo": ({"id": emp.id, "numero": emp.numero, "estado": emp.estado, "versao": emp.versao,
                            "responsavel_id": emp.dados.get("responsavel_id"), "retorno_previsto": emp.dados.get("data_prevista_retorno")} if emp else None),
            "acoes": acoes, "qr": caminho_qr("amostra", a.id)}


def _texto_termo(db, r) -> str:
    from app.modules.core.models import Usuario
    resp = db.get(Usuario, r.dados.get("responsavel_id") or r.responsavel_id)
    linhas = [f"TERMO DE EMPRESTIMO DE AMOSTRAS {r.numero}", "",
              f"Responsavel pela custodia: {resp.nome if resp else '-'}", f"Retirada: {r.dados.get('data_retirada')}",
              f"Devolucao prevista: {r.dados.get('data_prevista_retorno')}", f"Condicao na saida: {r.dados.get('condicao_saida')}",
              f"Prorrogacoes: {int(r.dados.get('prorrogacoes') or 0)}", "", "Amostras:"]
    for i in motor.itens(r, "itens"):
        a = db.get(motor.RegistroExpansao, i.get("amostra_id"))
        linhas.append(f"- {a.dados.get('codigo') if a else i.get('amostra_id')} | {a.titulo if a else ''} | qtd {i.get('qtd')}")
    linhas += ["", "O responsavel declara ter recebido as amostras acima nas condicoes indicadas e se compromete a devolve-las",
               "ate a data prevista; avaria ou extravio serao tratados como nao conformidade e baixa de estoque."]
    return "\n".join(linhas)


def termo_emprestimo(db, ctx, r, motivo: str) -> None:
    """Gera (ou versiona) o termo no módulo Documentos: uma versão na saída e uma nova a cada prorrogação."""
    from app.modules.documentos import service as docs
    from app.modules.documentos.models import Documento
    doc_id = r.dados.get("termo_documento_id")
    doc = db.get(Documento, doc_id) if doc_id else None
    if doc is None:
        doc = Documento(coligada_id=r.coligada_id, filial_id=r.filial_id or ctx.exigir_filial().id, proprietario_id=ctx.usuario.id,
                        titulo=f"Termo de empréstimo {r.numero}", tipo="TERMO_EMPRESTIMO_AMOSTRA", area="Showroom", tags="showroom,amostra,termo",
                        classificacao="INTERNO", reter_ate=date.today() + timedelta(days=365 * 5),
                        base_retencao="Prazo de guarda de termos de custódia (5 anos)")
        db.add(doc)
        db.flush()
        docs.evento(db, doc, ctx.usuario.id, "CRIADO")
    elif doc.estado not in ("RASCUNHO", "PUBLICADO"):
        return
    docs.adicionar_versao(db, doc, ctx.usuario.id, f"termo-{r.numero}.txt", _texto_termo(db, r).encode("utf-8"), motivo)
    r.dados = {**r.dados, "termo_documento_id": doc.id, "termo_versao": doc.versao_atual}


def avisos_prazo_amostras(db, hoje: date | None = None) -> int:
    """Rotina diária: D-2 (antes de vencer) e D+1 (um dia depois), uma vez cada por empréstimo e por data de retorno."""
    from sqlalchemy import select
    from app.modules.workflow.models import Notificacao
    from app.modules.workflow.notificacoes import notificar
    hoje = hoje or date.today()
    n = 0
    for emp in db.scalars(select(motor.RegistroExpansao).where(motor.RegistroExpansao.tipo == "emprestimo_amostra",
                                                               motor.RegistroExpansao.estado == "EMPRESTADO")):
        prev = emp.dados.get("data_prevista_retorno")
        if not prev:
            continue
        dias = (date.fromisoformat(prev[:10]) - hoje).days
        marca = "d-2" if dias == 2 else "d+1" if dias == -1 else None
        if marca is None:
            continue
        chave = f"amostra-prazo:{emp.id}:{marca}:{prev}"
        if db.scalar(select(Notificacao.id).where(Notificacao.chave == chave).limit(1)):
            continue  # uma vez por marco e por data de retorno (lida ou não)
        uid = emp.dados.get("responsavel_id") or emp.responsavel_id
        titulo = f"Amostra vence em 2 dias: {emp.numero}" if marca == "d-2" else f"Amostra venceu ontem: {emp.numero}"
        notificar(db, uid, "SHOWROOM", titulo, "Devolva ou prorrogue o empréstimo (QR da amostra).", link=f"/expansao/emprestimo_amostra/{emp.id}",
                  chave=chave)
        n += 1
    db.flush()
    return n


def tratar_perda_amostra(db, ctx, r) -> None:
    """V10-MKT-04: amostra avariada ou extraviada abre uma NC (origem INTERNA, tipo SHOWROOM_AMOSTRA, uma vez por amostra) na
    Qualidade; o extravio de amostra ligada a produto/local de estoque abre um ajuste de inventário EM_APROVACAO."""
    from app.modules.core.models import Filial
    from app.modules.qualidade import service as qua
    ocorr = motor.itens(r, "ocorrencias")
    extravio = any(o.get("tipo") == "EXTRAVIO" for o in ocorr)
    insp = motor.itens(r, "inspecoes")
    avaria = bool(insp) and insp[-1].get("estado") == "AVARIADA"
    if not (extravio or avaria):
        return
    feitos = dict(r.dados.get("perdas") or {})
    from app.modules.modulos_empresa import service as modulos  # claude-2 — qualidade desligada: sem não conformidade
    if not modulos.ativo(db, r.filial_id, "PRODUCAO"):  # claude-2
        return  # claude-2
    filial = db.get(Filial, r.filial_id)
    for i in motor.itens(r, "itens"):
        a = db.get(motor.RegistroExpansao, i.get("amostra_id"))
        if a is None or str(a.id) in feitos:
            continue
        nc = qua.abrir_nao_conformidade(
            db, filial, origem="INTERNA", origem_tipo="SHOWROOM_AMOSTRA", origem_id=a.id, severidade="MEDIA",
            descricao=f"Amostra {a.dados.get('codigo')} ({a.titulo}) {'extraviada' if extravio else 'devolvida avariada'} no empréstimo {r.numero}",
            responsavel_id=r.dados.get("responsavel_id") or ctx.usuario.id, usuario_id=ctx.usuario.id,
            produto_id=a.dados.get("produto_id"), quantidade=Decimal(str(i.get("qtd") or 1)))
        reg = {"nc_id": nc.id, "tipo": "EXTRAVIO" if extravio else "AVARIA"}
        if extravio and a.dados.get("produto_id") and a.dados.get("local_estoque_id"):
            reg["ajuste_id"] = _ajuste_baixa(db, ctx, filial, a, int(i.get("qtd") or 1), r.numero)
        feitos[str(a.id)] = reg
        if extravio:
            a.estado = "BAIXADA"
            a.dados = {**a.dados, "baixa_motivo": f"Extravio no empréstimo {r.numero}"}
    r.dados = {**r.dados, "perdas": feitos}


def _ajuste_baixa(db, ctx, filial, a, qtd: int, numero: str) -> int:
    from types import SimpleNamespace
    from app.modules.estoque import controle
    local = a.dados["local_estoque_id"]
    sistema = controle._qtd_posicao(db, a.dados["produto_id"], local, None, a.dados.get("lote_id"))
    exigir(sistema >= qtd, "Extravio: o saldo do estoque no local informado é menor que a quantidade extraviada")
    dados = SimpleNamespace(local_id=local, competencia_contabil=date.today(), motivo=f"Extravio de amostra {a.dados.get('codigo')} ({numero})"[:255],
                            itens=[SimpleNamespace(produto_id=a.dados["produto_id"], lote_id=a.dados.get("lote_id"), endereco_id=None,
                                                   qtd_aceita=sistema - qtd, conta_contabil_id=None)])
    aj = controle.salvar_ajuste(db, filial, dados, ctx.usuario.id)
    controle.submeter_ajuste(db, aj, ctx.usuario.id)
    return aj.id


# ==== AUT-040: funil da campanha (lead > oportunidade > venda > margem) ============================================

def funil_campanha(db, ctx, campanha_id: int, inicio: date | None = None, fim: date | None = None) -> dict:
    """Cruza a campanha com o CRM: leads com `campanha_id`, oportunidades deles, ganhas e faturamento do pedido gerado. A margem
    só aparece para quem tem permissão na métrica de margem do BI."""
    from sqlalchemy import select
    from app.modules.bi import metricas as mt
    from app.modules.bi import service as bi
    from app.modules.comercial.models import Lead, Oportunidade
    from app.modules.movimentos.models import Movimento
    camp = db.get(motor.RegistroExpansao, campanha_id)
    exigir(camp is not None and camp.tipo == "campanha" and camp.coligada_id == ctx.coligada.id, "Campanha inválida")
    stmt = select(Lead).where(Lead.coligada_id == ctx.coligada.id, Lead.campanha_id == campanha_id)
    if inicio:
        stmt = stmt.where(Lead.data_operacao >= inicio)
    if fim:
        stmt = stmt.where(Lead.data_operacao <= fim)
    leads = list(db.scalars(stmt))
    ids = [x.id for x in leads]
    ops = list(db.scalars(select(Oportunidade).where(Oportunidade.coligada_id == ctx.coligada.id, Oportunidade.lead_id.in_(ids)))) if ids else []
    ganhas = [o for o in ops if o.estado == "GANHA"]
    movs = [m for m in (db.get(Movimento, o.movimento_id) for o in ganhas if o.movimento_id) if m is not None and m.status != "CANCELADO"]
    faturamento = sum((m.valor_total for m in movs), Decimal(0))
    out = {"campanha_id": campanha_id, "campanha": camp.titulo, "inicio": inicio.isoformat() if inicio else None, "fim": fim.isoformat() if fim else None,
           "leads": len(leads), "oportunidades": len(ops), "ganhas": len(ganhas), "vendas": len(movs), "faturamento": float(faturamento),
           "margem": None, "margem_visivel": False}
    if bi.pode_metrica(ctx, mt.METRICAS["MARGEM_BRUTA"]):
        out["margem_visivel"] = True
        out["margem"] = float(sum((m.valor_produtos - m.valor_custo for m in movs), Decimal(0)))
    return out


def preencher_analise(db, ctx, r) -> dict:
    """Pré-preenche a análise com o funil real da campanha na janela informada (conversão lead > venda); o usuário ainda
    conclui e escolhe o modelo de atribuição."""
    exigir(r.estado == "RASCUNHO", "Só a análise em rascunho recebe o funil")
    d = r.dados
    f = funil_campanha(db, ctx, d["campanha_id"], date.fromisoformat(d["janela_inicio"][:10]), date.fromisoformat(d["janela_fim"][:10]))
    exigir(f["leads"] > 0, "A campanha não tem leads na janela informada: nada a medir (ligue o lead à campanha na captação)")
    r.dados = {**d, "numerador": f["ganhas"], "denominador": f["leads"], "indicador": d.get("indicador") or "Conversão lead > venda",
               "funil": f}
    motor.historico(db, r, ctx, "FUNIL_PREENCHIDO", detalhe=f"{f['leads']} leads, {f['oportunidades']} oportunidades, {f['ganhas']} ganhas")
    return f


# ==== AUT-042: impacto calculado e nova versão da ficha técnica pelo ECO ==========================================

def _alteracoes_ficha(r) -> list[dict]:
    return [a for a in motor.itens(r, "alteracoes") if a.get("componente_id")]


def guarda_calcular_impacto(db, ctx, r, e) -> None:
    exigir(_alteracoes_ficha(r), "Informe ao menos uma alteração com o componente (produto) para calcular o impacto na ficha técnica")


def efeito_calcular_impacto(db, ctx, r, e) -> None:
    """Lê a ficha vigente do produto, as OPs abertas feitas com ela, o saldo e as OCs abertas dos componentes alterados."""
    from sqlalchemy import func, select
    from app.modules.cadastros.models import Produto
    from app.modules.compras.models import OrdemCompra, OrdemCompraItem
    from app.modules.estoque.models import LocalEstoque, SaldoEstoque
    from app.modules.producao import engenharia
    from app.modules.producao.models import OP_ABERTAS, OrdemProducao
    ficha = engenharia.ficha_vigente(db, r.coligada_id, r.dados["produto_id"])
    exigir(ficha is not None, "O produto não tem ficha técnica vigente: nada a calcular")
    filiais = ctx.filiais_ids
    ops = list(db.scalars(select(OrdemProducao).where(OrdemProducao.ficha_id == ficha.id, OrdemProducao.status.in_(OP_ABERTAS),
                                                      OrdemProducao.filial_id.in_(filiais))))
    por_item = {i.componente_id: i for i in ficha.itens}
    comps, custo = [], Decimal(0)
    for a in _alteracoes_ficha(r):
        ids = [x for x in (a["componente_id"], a.get("novo_componente_id")) if x]
        for pid in ids:
            p = db.get(Produto, pid)
            saldo = db.scalar(select(func.coalesce(func.sum(SaldoEstoque.quantidade), 0)).join(LocalEstoque, LocalEstoque.id == SaldoEstoque.local_id)
                              .where(SaldoEstoque.produto_id == pid, LocalEstoque.filial_id.in_(filiais))) or 0
            oc = db.scalar(select(func.coalesce(func.sum(OrdemCompraItem.quantidade - OrdemCompraItem.quantidade_recebida), 0))
                           .join(OrdemCompra, OrdemCompra.id == OrdemCompraItem.ordem_id)
                           .where(OrdemCompraItem.produto_id == pid, OrdemCompra.status.in_(("EMITIDA", "CONFIRMADA", "PARCIAL")),
                                  OrdemCompra.filial_id.in_(filiais))) or 0
            comps.append({"produto_id": pid, "codigo": p.codigo, "descricao": p.descricao, "papel": "atual" if pid == a["componente_id"] else "novo",
                          "saldo": float(saldo), "oc_abertas": float(oc)})
        atual = por_item.get(a["componente_id"])
        exigir(atual is not None or a.get("nova_quantidade"), f"Componente {a['componente_id']} não está na ficha vigente (v{ficha.versao}): informe a nova quantidade para incluí-lo")
        q_atual = Decimal(atual.quantidade) if atual else Decimal(0)
        c_atual = Decimal(db.get(Produto, a["componente_id"]).custo or 0)
        novo = db.get(Produto, a.get("novo_componente_id") or a["componente_id"])
        q_nova = Decimal(str(a["nova_quantidade"])) if a.get("nova_quantidade") is not None else q_atual
        custo += q_nova * Decimal(novo.custo or 0) - q_atual * c_atual
    calc = {"ficha_id": ficha.id, "ficha_versao": ficha.versao, "ops_abertas": [{"id": o.id, "numero": o.numero, "status": o.status} for o in ops],
            "componentes": comps, "variacao_custo_unitario": float(custo)}
    r.dados = {**r.dados, "impacto_calculado": calc}
    motor.incluir_item(db, ctx, motor.ENTIDADES["eco"], r, "impactos", {
        "pedido": f"{len(ops)} OP(s) aberta(s) com a ficha v{ficha.versao}: " + (", ".join(str(o.numero) for o in ops) or "nenhuma"),
        "estoque": "; ".join(f"{c['codigo']} saldo {c['saldo']:g}, OCs abertas {c['oc_abertas']:g}" for c in comps),
        "custo": float(custo)}, None)
    motor.historico(db, r, ctx, "IMPACTO_CALCULADO", detalhe=f"{len(ops)} OPs, {len(comps)} componentes, custo {custo:+.2f}")


def efeito_publicar_eco(db, ctx, r, e) -> None:
    """Publicar cria a nova versão da ficha técnica (anterior preservada, OPs antigas mantêm o `ficha_id`)."""
    from app.modules.producao import engenharia
    from app.modules.producao.models import FichaItem, FichaTecnica
    alts = _alteracoes_ficha(r)
    if not alts:
        return  # ECO sem componente estruturado: só a anotação (comportamento anterior)
    base = engenharia.ficha_vigente(db, r.coligada_id, r.dados["produto_id"])
    exigir(base is not None, "O produto não tem ficha técnica vigente para versionar")
    vig = date.fromisoformat(e["vigencia"][:10])
    exigir(vig > base.validade_inicio, f"A vigência deve ser depois do início da ficha atual ({base.validade_inicio:%d/%m/%Y})")
    # A integração com F08 já pode ter criado a versão; aplicar a alteração nela.
    nova = db.get(FichaTecnica, r.dados["ficha_nova_id"]) if r.dados.get("ficha_nova_id") else engenharia.nova_versao_ficha(db, base)
    nova.validade_inicio, nova.observacao = vig, f"ECO {r.numero}: {r.titulo}"[:255]
    for a in alts:
        item = next((i for i in nova.itens if i.componente_id == a["componente_id"]), None)
        qtd = a.get("nova_quantidade")
        if item is None:
            exigir(qtd and float(qtd) > 0, "Componente novo na ficha precisa de quantidade")
            nova.itens.append(FichaItem(sequencia=max([i.sequencia for i in nova.itens] + [0]) + 1, componente_id=a["componente_id"],
                                        quantidade=Decimal(str(qtd)), unidade="UN"))
        elif qtd is not None and float(qtd) == 0:
            nova.itens.remove(item)
        else:
            if a.get("novo_componente_id"):
                item.componente_id = a["novo_componente_id"]
            if qtd is not None:
                item.quantidade = Decimal(str(qtd))
    db.flush()
    exigir(nova.itens, "A nova versão ficaria sem componentes")
    fim = vig - timedelta(days=1)
    base.validade_fim = fim
    if vig <= date.today():
        base.status = "OBSOLETA"
    nova.status = "ATIVA"
    db.flush()
    r.dados = {**r.dados, "ficha_nova_id": nova.id, "ficha_nova_versao": nova.versao, "ficha_anterior_id": base.id,
               "ficha_anterior_versao": base.versao}
    motor.historico(db, r, ctx, "FICHA_VERSIONADA", detalhe=f"v{base.versao} -> v{nova.versao} a partir de {vig:%d/%m/%Y}")


# ==== AUT-043: protótipo com responsável técnico e materiais =====================================================

def guarda_aprovar_prototipo(db, ctx, r, e) -> None:
    rt = r.dados.get("responsavel_tecnico_id")
    exigir(ctx.usuario.id != r.criado_por_id, "O autor não aprova o próprio protótipo")
    exigir(rt, "Nomeie o responsável técnico do protótipo antes de aprovar")
    exigir(rt != r.criado_por_id, "O responsável técnico não pode ser o autor do protótipo")
    exigir(ctx.usuario.id == rt, "Só o responsável técnico nomeado aprova o protótipo")
