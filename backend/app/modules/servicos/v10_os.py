"""V10 — Ordem de serviço: pré-visita e sugestão de agenda (V10-SER-02 / AUT-012), reserva do kit e requisição da falta
(AUT-013), kit do técnico com conciliação e peça substituta (V10-SER-04), pesquisa de satisfação (V10-SER-05),
relatório da OS montado do que foi registrado (AUT-014 / V10-SER-03) e tarefas da liberação técnica (F03).

Nada aqui chama serviço externo. A transcrição de voz (AUT-014) é uma interface com implementação simulada: o
provedor real continua por contratar.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import Produto
from app.modules.servicos.models import (
    AcaoOffline, ExecucaoOS, MaterialOS, OrdemServico, PesquisaSatisfacao, PreVisita, RelatorioOS, ServicoCatalogo,
    TarefaLiberacao, Tecnico,
)

ORIGEM_RESERVA = "SERVICO_OS"
CRITERIOS_PREVISITA = ["Acesso ao local liberado", "Elevador ou transporte de carga disponível",
                       "Cliente ou responsável presente", "Obra/ambiente apto para a instalação"]


# ---- pré-visita (SER-02) ---------------------------------------------------------------------------------------

def previsitas(db: Session, o: OrdemServico) -> list[PreVisita]:
    return list(db.scalars(select(PreVisita).where(PreVisita.os_id == o.id).order_by(PreVisita.versao)))


def registrar_previsita(db: Session, o: OrdemServico, respostas: list[dict], usuario: str | None) -> PreVisita:
    if o.estado not in ("ABERTA", "AGENDADA"):
        raise RegraNegocio(f"OS {o.estado.lower()}: a pré-visita é feita antes da ida a campo")
    por = {r.get("criterio"): r for r in respostas}
    faltam = [c for c in CRITERIOS_PREVISITA if c not in por]
    if faltam:
        raise RegraNegocio("Responda todos os critérios da pré-visita: " + ", ".join(faltam))
    limpas, nao = [], []
    for c in CRITERIOS_PREVISITA:
        r = por[c]
        resp = (r.get("resposta") or "").upper()
        if resp not in ("SIM", "NAO", "NA"):
            raise RegraNegocio(f"{c}: responda SIM, NAO ou NA")
        evid = (r.get("evidencia") or "").strip()
        if resp == "NAO":
            if len(evid) < 5:
                raise RegraNegocio(f"{c}: ao responder NAO, descreva a pendência (5+ caracteres)")
            nao.append(f"{c}: {evid}")
        limpas.append({"criterio": c, "resposta": resp, "evidencia": evid or None})
    anteriores = previsitas(db, o)
    v = PreVisita(os_id=o.id, versao=len(anteriores) + 1, respostas=limpas, resultado="REPROVADA" if nao else "APROVADA",
                  pendencias="; ".join(nao)[:500] or None, registrado_por=usuario, criado_em=datetime.now())
    db.add(v)
    db.flush()
    return v


def previsita_vigente(db: Session, o: OrdemServico) -> PreVisita | None:
    todas = previsitas(db, o)
    return todas[-1] if todas else None


def exigir_previsita(db: Session, o: OrdemServico) -> None:
    """O serviço do catálogo que pede pré-visita só agenda com a última versão aprovada."""
    s = db.get(ServicoCatalogo, o.servico_id) if o.servico_id else None
    if s is None or not s.exige_previsita:
        return
    v = previsita_vigente(db, o)
    if v is None:
        raise RegraNegocio("Este serviço exige pré-visita aprovada antes de agendar: registre o checklist de pré-visita")
    if v.resultado != "APROVADA":
        raise RegraNegocio(f"Pré-visita reprovada (v{v.versao}): resolva as pendências e registre nova versão — {v.pendencias}")


# ---- sugestão de agenda (AUT-012 / SER-02) --------------------------------------------------------------------

def ambiente_engenharia(db: Session, o: OrdemServico, contrato_id: int | None = None, ambiente: str | None = None) -> dict | None:
    """AUT-012: só leitura do ambiente na Engenharia (aptidão e impedimentos do checklist). O contrato vem do parâmetro ou,
    sem ele, do único contrato do cliente da OS; com vários contratos e sem escolha, nada é inferido."""
    from app.modules.engenharia.models import ContratoEngenharia
    if contrato_id:
        c = db.get(ContratoEngenharia, contrato_id)
        if c is None or c.coligada_id != o.coligada_id or c.cliente_id != o.cliente_id:
            raise RegraNegocio("Contrato da Engenharia não encontrado para o cliente desta OS")
    else:
        cs = list(db.scalars(select(ContratoEngenharia).where(ContratoEngenharia.coligada_id == o.coligada_id,
                                                              ContratoEngenharia.cliente_id == o.cliente_id).limit(2)))
        if len(cs) != 1:
            return None
        c = cs[0]
    from app.modules.engenharia.models import AmbienteEngenharia
    ambs = list(db.scalars(select(AmbienteEngenharia).where(AmbienteEngenharia.contrato_id == c.id).order_by(AmbienteEngenharia.ordem)))
    if ambiente:
        ambs = [a for a in ambs if a.nome.strip().lower() == ambiente.strip().lower()]
        if not ambs:
            raise RegraNegocio(f"Ambiente '{ambiente}' não existe no contrato {c.numero_contrato or c.numero_cadastro}")
    if not ambs:
        return None
    return {"contrato_id": c.id, "contrato": c.numero_contrato or c.numero_cadastro,
            "apto": all(a.apto and not a.precisa_revisao for a in ambs),
            "ambientes": [{"nome": a.nome, "apto": a.apto, "situacao": a.situacao, "precisa_revisao": a.precisa_revisao,
                           "impedimentos": a.impedimentos} for a in ambs]}


def sugestoes_agenda(db: Session, o: OrdemServico, dias: int = 7, limite: int = 10, contrato_id: int | None = None,
                     ambiente: str | None = None) -> dict:
    from app.modules.servicos import service as svc
    if o.estado not in ("ABERTA", "AGENDADA"):
        raise RegraNegocio(f"OS {o.estado.lower()} não é agendada")
    horas = sum((a.horas_previstas or ZERO for a in o.atividades), ZERO) or Decimal(2)
    duracao = timedelta(minutes=int(horas * 60))
    categoria = db.get(ServicoCatalogo, o.servico_id).categoria if o.servico_id else None
    pv = previsita_vigente(db, o)
    eng = ambiente_engenharia(db, o, contrato_id, ambiente)
    propostas = []
    for t in db.scalars(select(Tecnico).where(Tecnico.coligada_id == o.coligada_id, Tecnico.ativo.is_(True)).order_by(Tecnico.nome)):
        hab = [x.strip() for x in t.habilidades.split(",") if x.strip()]
        ufs = [x.strip().upper() for x in t.regiao_ufs.split(",") if x.strip()]
        for d in range(0, dias + 1):
            dia = date.today() + timedelta(days=d)
            disp = svc.disponibilidade(db, t, o.filial_id, dia)
            for janela in disp["livres"]:
                inicio = janela["inicio"] + timedelta(minutes=t.deslocamento_padrao_min)
                fim = inicio + duracao
                if inicio <= datetime.now() or fim > janela["fim"]:
                    continue
                try:
                    svc.validar_visita(db, t, o.filial_id, inicio, fim, o.uf, t.deslocamento_padrao_min, categoria)
                except RegraNegocio:
                    continue
                propostas.append({"tecnico_id": t.id, "tecnico": t.nome, "inicio": inicio, "fim": fim,
                                  "deslocamento_min": t.deslocamento_padrao_min,
                                  "habilidade_exata": bool(categoria and categoria in hab),
                                  "mesma_regiao": bool(o.uf and o.uf.upper() in ufs)})
                break  # a primeira janela viável de cada técnico por dia basta
    propostas.sort(key=lambda p: (not p["habilidade_exata"], not p["mesma_regiao"], p["inicio"], p["deslocamento_min"]))
    return {"os_id": o.id, "duracao_min": int(duracao.total_seconds() // 60), "categoria": categoria,
            # apto só se a pré-visita aprovou E a Engenharia (quando há contrato) não aponta impedimento
            "ambiente_apto": None if (pv is None and eng is None) else all(x for x in (None if pv is None else pv.resultado == "APROVADA",
                                                                                      None if eng is None else eng["apto"]) if x is not None),
            "ambiente_engenharia": eng,
            "previsita_versao": pv.versao if pv else None,
            "aviso": None if pv else "Sem pré-visita registrada: prontidão da obra não confirmada",
            "propostas": propostas[:limite]}


# ---- reserva do kit e requisição da falta (AUT-013) ------------------------------------------------------------

def reservas_da_os(db: Session, o: OrdemServico, so_ativas: bool = True):
    from app.modules.estoque.models_wms import Reserva
    st = select(Reserva).where(Reserva.origem_tipo == ORIGEM_RESERVA, Reserva.documento_id == o.id)
    if so_ativas:
        st = st.where(Reserva.status == "ATIVA")
    return list(db.scalars(st.order_by(Reserva.id)))


def reservado_pela_os(db: Session, o: OrdemServico, produto_id: int) -> Decimal:
    return sum((i.saldo for r in reservas_da_os(db, o) for i in r.itens if i.produto_id == produto_id and i.status == "ATIVA"), ZERO)


def reservar_kit(db: Session, o: OrdemServico, usuario_id: int | None) -> dict:
    """Reserva o que há de cada peça da OS (sem duplicar o já reservado) e abre requisição de compra para a falta."""
    from app.modules.core.models import Filial
    from app.modules.estoque import service as estoque
    from app.modules.estoque import wms
    if o.estado in ("CANCELADA", "ENCERRADA", "FATURADA", "ACEITA"):
        raise RegraNegocio(f"OS {o.estado.lower()} não reserva peças")
    reservar, faltas = [], []
    for m in o.materiais:
        p = db.get(Produto, m.produto_id)
        if not p.controla_estoque:
            continue
        necessario = m.quantidade_prevista - m.quantidade_consumida - (m.quantidade_kit or ZERO) - reservado_pela_os(db, o, p.id)
        if necessario <= 0:
            continue
        disp = max(estoque.quantidade_disponivel(db, p.id, o.local_id), ZERO)
        usar = min(disp, necessario)
        if usar > 0:
            reservar.append(SimpleNamespace(produto_id=p.id, quantidade=usar, lote_id=None, data_expiracao=None))
        if necessario - usar > 0:
            faltas.append((p, necessario - usar))
    reserva = None
    if reservar:
        filial = db.get(Filial, o.filial_id)
        base = o.agendamento_inicio.date() if o.agendamento_inicio else date.today()
        dados = SimpleNamespace(origem_tipo=ORIGEM_RESERVA, local_id=o.local_id, itens=reservar, movimento_id=None,
                                documento_ref=f"OS {o.numero}", parceiro_id=o.cliente_id, prioridade=2,
                                data_expiracao=base + timedelta(days=15), liberacao_automatica=True, parcial=False)
        reserva = wms.criar_reserva(db, filial, dados, usuario_id, origem_tipo=ORIGEM_RESERVA, documento_id=o.id)
    requisicao = None
    from app.modules.modulos_empresa import service as modulos  # claude-2 — falta vira requisição só com compras ligado
    if faltas and usuario_id and o.requisicao_falta_id is None and modulos.ativo(db, o.filial_id, "COMPRAS"):  # claude-2
        from app.modules.compras import service as compras
        filial = db.get(Filial, o.filial_id)
        itens = [SimpleNamespace(produto_id=p.id, descricao=f"{p.codigo} {p.descricao}"[:200], unidade=p.unidade or "UN",
                                 quantidade=falta, valor_estimado=ZERO) for p, falta in faltas]
        dados = SimpleNamespace(titulo=f"Falta de peças da OS {o.numero}", setor="Serviços", categoria=None,
                                justificativa=f"Origem: OS {o.numero} — peças sem saldo para o atendimento", urgente=False,
                                data_necessidade=o.agendamento_inicio.date() if o.agendamento_inicio else None,
                                observacao=f"Gerada automaticamente pela reserva do kit da OS {o.numero}", categoria_id=None,
                                prioridade="ALTA", tipo_necessidade="MATERIAL", modalidade="SPOT", centro_custo_id=None,
                                natureza_id=None, comprador_id=None, itens=itens)
        requisicao = compras.salvar(db, filial, dados, usuario_id)
        o.requisicao_falta_id = requisicao.id
    if o.chamado_id and (reserva or requisicao):
        from app.modules.servicos.models import Chamado
        from app.modules.servicos.service import evento
        evento(db, db.get(Chamado, o.chamado_id), "OS", f"OS {o.numero}: kit reservado"
               + (f", requisição {requisicao.numero} para a falta" if requisicao else ""))
    db.flush()
    return {"reserva_id": reserva.id if reserva else None, "reserva_numero": reserva.numero if reserva else None,
            "reservados": [{"produto_id": i.produto_id, "quantidade": i.quantidade} for i in reservar],
            "faltas": [{"produto_id": p.id, "produto": f"{p.codigo} {p.descricao}", "quantidade": f} for p, f in faltas],
            "requisicao_id": o.requisicao_falta_id, "requisicao_numero": requisicao.numero if requisicao else None}


def liberar_reservas(db: Session, o: OrdemServico, motivo: str) -> None:
    from app.modules.estoque import wms
    for r in reservas_da_os(db, o):
        wms.liberar_reserva(db, r, motivo, db.info.get("usuario_id"))


# ---- kit do técnico e peça substituta (SER-04) ----------------------------------------------------------------

def _tecnico_com_local(db: Session, o: OrdemServico) -> Tecnico:
    t = db.get(Tecnico, o.tecnico_id) if o.tecnico_id else None
    if t is None:
        raise RegraNegocio("A OS não tem técnico: agende antes de montar o kit")
    if not t.local_id:
        raise RegraNegocio(f"{t.nome} não tem local de estoque (veículo/kit): cadastre o local do técnico")
    return t


def retirar_kit(db: Session, o: OrdemServico) -> list[dict]:
    """Leva ao local do técnico o que a OS ainda precisa (consome a reserva da OS)."""
    from app.modules.estoque import service as estoque
    t = _tecnico_com_local(db, o)
    if o.estado not in ("ABERTA", "AGENDADA", "EM_EXECUCAO"):
        raise RegraNegocio(f"OS {o.estado.lower()} não retira kit")
    proprias = {r.id for r in reservas_da_os(db, o)}
    feito = []
    for m in o.materiais:
        p = db.get(Produto, m.produto_id)
        if not p.controla_estoque:
            continue
        qtd = m.quantidade_prevista - m.quantidade_consumida - (m.quantidade_kit or ZERO)
        if qtd <= 0:
            continue
        k = estoque.baixar(db, produto=p, local_id=o.local_id, data=date.today(), quantidade=qtd, reservas=proprias,
                           historico=f"OS {o.numero} — kit retirado para {t.nome}")
        estoque.entrada(db, produto=p, local_id=t.local_id, data=date.today(), quantidade=qtd, custo_unitario=k.custo_unitario,
                        historico=f"OS {o.numero} — kit recebido")
        m.quantidade_kit = q((m.quantidade_kit or ZERO) + qtd, 4)
        m.quantidade_retirada_kit = q((m.quantidade_retirada_kit or ZERO) + qtd, 4)
        feito.append({"produto_id": p.id, "quantidade": qtd})
    if not feito:
        raise RegraNegocio("Não há peça pendente para retirar no kit")
    db.flush()
    return feito


def devolver_kit(db: Session, o: OrdemServico) -> list[dict]:
    """Devolve ao local da OS o saldo do kit que não foi consumido."""
    from app.modules.estoque import service as estoque
    t = _tecnico_com_local(db, o)
    feito = []
    for m in o.materiais:
        saldo = m.quantidade_kit or ZERO
        if saldo <= 0:
            continue
        p = db.get(Produto, m.produto_id)
        k = estoque.baixar(db, produto=p, local_id=t.local_id, data=date.today(), quantidade=saldo,
                           historico=f"OS {o.numero} — devolução do kit")
        estoque.entrada(db, produto=p, local_id=o.local_id, data=date.today(), quantidade=saldo, custo_unitario=k.custo_unitario,
                        historico=f"OS {o.numero} — kit devolvido ao estoque")
        m.quantidade_kit = ZERO
        feito.append({"produto_id": p.id, "quantidade": saldo})
    if not feito:
        raise RegraNegocio("O kit não tem saldo a devolver")
    db.flush()
    return feito


def conciliacao_kit(db: Session, o: OrdemServico) -> dict:
    linhas = []
    for m in o.materiais:
        p = db.get(Produto, m.produto_id)
        linhas.append({"material_id": m.id, "produto_id": p.id, "produto": f"{p.codigo} {p.descricao}",
                       "previsto": m.quantidade_prevista, "reservado": reservado_pela_os(db, o, p.id),
                       "retirado_kit": m.quantidade_retirada_kit or ZERO, "consumido": m.quantidade_consumida,
                       "devolvido": m.quantidade_devolvida, "saldo_no_kit": m.quantidade_kit or ZERO,
                       "substitui_produto_id": m.substitui_produto_id, "motivo_substituicao": m.motivo_substituicao})
    return {"os_id": o.id, "conciliado": all(x["saldo_no_kit"] <= 0 for x in linhas), "linhas": linhas}


def exigir_kit_conciliado(db: Session, o: OrdemServico) -> None:
    pend = [x for x in conciliacao_kit(db, o)["linhas"] if x["saldo_no_kit"] > 0]
    if pend:
        raise RegraNegocio(f"Kit do técnico não conciliado: {pend[0]['produto']} ainda tem "
                           f"{q(pend[0]['saldo_no_kit'], 4).normalize()} no kit — consuma ou devolva antes do aceite")


def substituir_peca(db: Session, o: OrdemServico, produto_id: int, substituto_id: int, quantidade: Decimal, motivo: str) -> MaterialOS:
    from app.modules.servicos import service as svc
    if o.estado in ("CANCELADA", "ENCERRADA", "FATURADA", "ACEITA"):
        raise RegraNegocio(f"OS {o.estado.lower()} não troca peça")
    if len((motivo or "").strip()) < 5:
        raise RegraNegocio("Informe o motivo da substituição (5+ caracteres)")
    if produto_id == substituto_id:
        raise RegraNegocio("A peça substituta deve ser outra")
    orig = next((m for m in o.materiais if m.produto_id == produto_id), None)
    if orig is None:
        raise RegraNegocio("A peça original não está na OS")
    if quantidade <= 0 or quantidade > orig.quantidade_prevista - orig.quantidade_consumida:
        raise RegraNegocio("Quantidade a substituir maior que a prevista ainda não consumida")
    sub = svc.produto(db, substituto_id, o.coligada_id)
    orig.quantidade_prevista = q(orig.quantidade_prevista - quantidade, 4)
    novo = next((m for m in o.materiais if m.produto_id == sub.id), None)
    if novo is None:
        novo = MaterialOS(produto_id=sub.id, quantidade_prevista=ZERO, preco_unitario=orig.preco_unitario, cobrar=orig.cobrar)
        o.materiais.append(novo)
    novo.quantidade_prevista = q((novo.quantidade_prevista or ZERO) + quantidade, 4)
    novo.substitui_produto_id, novo.motivo_substituicao = produto_id, motivo.strip()[:200]
    db.flush()
    return novo


# ---- pesquisa de satisfação (SER-05) --------------------------------------------------------------------------

def abrir_pesquisa(db: Session, o: OrdemServico) -> PesquisaSatisfacao:
    p = db.scalar(select(PesquisaSatisfacao).where(PesquisaSatisfacao.os_id == o.id))
    if p is None:
        p = PesquisaSatisfacao(coligada_id=o.coligada_id, os_id=o.id, chamado_id=o.chamado_id, cliente_id=o.cliente_id,
                               criada_em=datetime.now())
        db.add(p)
        db.flush()
    return p


def responder_pesquisa(db: Session, p: PesquisaSatisfacao, nota: int, comentario: str | None) -> PesquisaSatisfacao:
    if p.estado != "PENDENTE":
        raise RegraNegocio("Esta pesquisa já foi respondida")
    if not 1 <= nota <= 5:
        raise RegraNegocio("A nota vai de 1 a 5")
    if nota <= 2 and len((comentario or "").strip()) < 10:
        raise RegraNegocio("Nota 1 ou 2 exige comentário (10+ caracteres) para a coordenação tratar")
    p.estado, p.nota, p.comentario, p.respondida_em = "RESPONDIDA", nota, (comentario or "").strip() or None, datetime.now()
    if nota <= 2 and p.chamado_id:
        from app.modules.servicos.models import Chamado
        from app.modules.servicos.service import evento
        evento(db, db.get(Chamado, p.chamado_id), "INTERACAO", f"Cliente avaliou o atendimento com nota {nota}: {p.comentario}")
    db.flush()
    return p


# ---- relatório da OS (AUT-014 / SER-03) -------------------------------------------------------------------------

def montar_rascunho(db: Session, o: OrdemServico) -> str:
    """Texto do relatório a partir do que já foi registrado: atividades, checklist, medições, peças e fotos."""
    from app.modules.servicos.campo import VisitaCampo
    linhas = [f"RELATÓRIO DA OS {o.numero} — {o.descricao_escopo}"]
    for v in db.scalars(select(VisitaCampo).where(VisitaCampo.os_id == o.id).order_by(VisitaCampo.id)):
        linhas.append(f"Visita: entrada {v.entrada:%d/%m/%Y %H:%M}" + (f", saída {v.saida:%H:%M}" if v.saida else "")
                      + (f". Ocorrência: {v.ocorrencia}" if v.ocorrencia else ""))
    if o.atividades:
        linhas.append("Atividades:")
        linhas += [f"- {a.tarefa}: {'concluída' if a.concluida else 'pendente'}, {q(a.horas_realizadas, 2)} h" for a in o.atividades]
    for e in db.scalars(select(ExecucaoOS).where(ExecucaoOS.os_id == o.id).order_by(ExecucaoOS.id)):
        if e.procedimentos:
            linhas.append(f"Procedimentos: {e.procedimentos}")
        for i in e.itens:
            medida = f" = {q(i.valor_medido, 2)} {i.unidade or ''}".rstrip() if i.valor_medido is not None else ""
            linhas.append(f"- Checklist {i.criterio}: {i.resultado}{medida}" + (f" (evidência: {i.evidencia})" if i.evidencia else ""))
        if e.fotos_antes:
            linhas.append("Fotos antes: " + e.fotos_antes)
        if e.fotos_depois:
            linhas.append("Fotos depois: " + e.fotos_depois)
    usados = [m for m in o.materiais if m.quantidade_consumida]
    if usados:
        linhas.append("Peças aplicadas:")
        for m in usados:
            p = db.get(Produto, m.produto_id)
            linhas.append(f"- {p.codigo} {p.descricao}: {q(m.quantidade_consumida, 4).normalize()}"
                          + (f" (substitui o produto {m.substitui_produto_id}: {m.motivo_substituicao})" if m.substitui_produto_id else ""))
    return "\n".join(linhas)


def relatorios(db: Session, o: OrdemServico) -> list[RelatorioOS]:
    return list(db.scalars(select(RelatorioOS).where(RelatorioOS.os_id == o.id).order_by(RelatorioOS.versao)))


def salvar_relatorio(db: Session, o: OrdemServico, texto: str, origem: str, por: str | None) -> RelatorioOS:
    if len((texto or "").strip()) < 20:
        raise RegraNegocio("Relatório: informe ao menos 20 caracteres")
    r = RelatorioOS(os_id=o.id, versao=len(relatorios(db, o)) + 1, origem=origem, texto=texto.strip(), revisado_por=por,
                    criado_em=datetime.now())
    db.add(r)
    db.flush()
    return r


class TranscritorVoz:
    """Interface do provedor de fala (DEPENDE_EXTERNO): enquanto não houver contrato, só a implementação simulada."""
    def transcrever(self, audio: bytes) -> str:  # pragma: no cover - interface
        raise RegraNegocio("Provedor de transcrição de voz não contratado")


class TranscritorSimulado(TranscritorVoz):
    def transcrever(self, audio: bytes) -> str:
        if not audio:
            raise RegraNegocio("Áudio vazio")
        return f"[transcrição simulada de {len(audio)} bytes — revise e corrija antes de salvar]"


def relatorio_pdf(db: Session, o: OrdemServico) -> bytes:
    from io import BytesIO
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    vigente = (relatorios(db, o) or [None])[-1]
    texto = vigente.texto if vigente else montar_rascunho(db, o)
    buf = BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for linha in texto.split("\n"):
        for pedaco in [linha[i:i + 95] for i in range(0, max(len(linha), 1), 95)]:
            if y < 50:
                pdf.showPage()
                y = 800
            pdf.drawString(40, y, pedaco)
            y -= 14
    pdf.drawString(40, 30, "Rascunho sem revisão do técnico" if vigente is None else f"Versão {vigente.versao} ({vigente.origem})")
    pdf.save()
    return buf.getvalue()


# ---- fila offline do técnico (SER-03) ------------------------------------------------------------------------

def registrar_acao_offline(db: Session, chave: str, os_id: int, tipo: str, executar) -> dict:
    """Executa a ação uma única vez por chave; o reenvio devolve o resultado anterior sem repetir o efeito."""
    ja = db.scalar(select(AcaoOffline).where(AcaoOffline.chave == chave[:80]))
    if ja is not None:
        return {"chave": chave, "estado": ja.resultado, "detalhe": ja.detalhe, "repetida": True}
    try:
        with db.begin_nested():
            executar()
        resultado, detalhe = "OK", None
    except RegraNegocio as e:
        resultado, detalhe = "ERRO", str(e.args[0])[:300]
    db.add(AcaoOffline(chave=chave[:80], os_id=os_id, tipo=tipo, resultado=resultado, detalhe=detalhe, registrada_em=datetime.now()))
    db.flush()
    return {"chave": chave, "estado": resultado, "detalhe": detalhe, "repetida": False}


# ---- liberação técnica → tarefas (F03) -----------------------------------------------------------------------

def abrir_tarefas_liberacao(db: Session, evento: dict) -> list[TarefaLiberacao]:
    d = evento.get("data") or {}
    eid = str(evento.get("event_id"))
    criadas = []
    for setor, texto in (("SERVICOS", "planejar a instalação (agenda e equipe)"), ("LOGISTICA", "planejar a entrega (rota e janela)")):
        if db.scalar(select(TarefaLiberacao.id).where(TarefaLiberacao.evento_id == eid, TarefaLiberacao.setor == setor)):
            continue
        t = TarefaLiberacao(coligada_id=evento["company_id"], evento_id=eid, setor=setor, contrato=d.get("contrato"),
                            ambiente=d.get("ambiente"), revisao=d.get("revisao"), estado="ABERTA", criada_em=datetime.now(),
                            descricao=f"Revisão R{d.get('revisao')} liberada do ambiente {d.get('ambiente')} "
                                      f"(contrato {d.get('contrato')}): {texto}")
        db.add(t)
        criadas.append(t)
    db.flush()
    return criadas
