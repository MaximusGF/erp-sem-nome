"""V10 pacote C3 — marketing, showroom, inovação e expansão: regras e efeitos novos que ligam os registros do motor
de expansão a outros módulos (CRM, qualidade, estoque, BI, produção). As definições em `definicoes_*.py` chamam
estas funções (import tardio); as consultas novas ficam em `c3_rotas.py`.

Tudo aqui grava só em tabelas do ERP; nada chama serviço externo.
"""
from datetime import date, datetime, timedelta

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
    from app.modules.workflow.notificacoes import notificar
    agora = agora or datetime.now()
    n = 0
    for v in db.scalars(select(motor.RegistroExpansao).where(motor.RegistroExpansao.tipo == "agenda_showroom",
                                                             motor.RegistroExpansao.estado == "AGENDADA")):
        ini = datetime.fromisoformat(v.dados["inicio"])
        if not (ini - timedelta(hours=horas) <= agora < ini) or v.dados.get("_lembrete_inicio") == v.dados["inicio"]:
            continue
        for uid in {v.dados.get("consultor_id"), v.responsavel_id} - {None}:
            notificar(db, uid, "SHOWROOM", f"Visita às {ini:%H:%M}: {v.titulo}"[:150],
                      f"Espaço {v.dados.get('espaco')}, {ini:%d/%m} das {ini:%H:%M} às {datetime.fromisoformat(v.dados['fim']):%H:%M}. "
                      f"Visitante: {v.dados.get('visitante') or 'cliente cadastrado'}.",
                      link=f"/expansao/agenda_showroom/{v.id}", chave=f"visita-lembrete:{v.id}:{v.dados['inicio']}")
        v.dados = {**v.dados, "_lembrete_inicio": v.dados["inicio"]}
        n += 1
    db.flush()
    return n


def efeito_reagendar_visita(db, ctx, r, e) -> None:
    """Visita reagendada: o aviso do horário antigo deixa de valer (marcado como lido) e o novo será criado pela rotina."""
    from sqlalchemy import select
    from app.modules.workflow.models import Notificacao
    for nt in db.scalars(select(Notificacao).where(Notificacao.chave.like(f"visita-lembrete:{r.id}:%"), Notificacao.lida_em.is_(None))):
        nt.lida_em = datetime.now()
    r.dados = {k: v for k, v in r.dados.items() if k != "_lembrete_inicio"}


def guarda_reagendar_visita(db, ctx, r, e) -> None:
    exigir(e["fim"] > e["inicio"], "O fim deve ser depois do início")
    exigir(datetime.fromisoformat(e["inicio"]) > datetime.now(), "O novo horário deve estar no futuro")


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
