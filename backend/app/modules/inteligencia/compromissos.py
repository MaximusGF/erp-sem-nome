"""Compromissos (INT-001), dependências (INT-002), simulador de impactos (INT-003) e radar de riscos (INT-005).

Regras:
- descrição verificável (sem promessa vaga); uma área responsável; prazo original imutável depois de "baselinar" —
  mudar o prazo vigente exige justificativa e evidência;
- concluir exige evidência quando o tipo pede (entrega, instalação, pagamento) e predecessores bloqueantes
  concluídos; compromisso com predecessor bloqueante aberto fica BLOQUEADO;
- dependência bloqueante não pode fechar ciclo; espera não negativa; cada mudança gera versão imutável do grafo;
- simulação propaga atrasos pelo grafo da versão vigente e **nunca grava** no compromisso; só a ação explícita
  "solicitar alteração" registra o pedido;
- risco detectado automaticamente a partir dos compromissos (sem duplicar), probabilidade só com fonte validada,
  encerramento com motivo e evidência.
"""
import re
import uuid as uuidlib
from collections import defaultdict, deque
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.inteligencia.models import Compromisso, DependenciaCompromisso, RiscoNegocio, SimulacaoImpacto, VersaoGrafo

TIPOS = ("ENTREGA", "PAGAMENTO", "REVISAO", "APROVACAO", "INSTALACAO")
EXIGE_EVIDENCIA = ("ENTREGA", "INSTALACAO", "PAGAMENTO")
VAGOS = re.compile(r"\b(o mais r[aá]pido poss[ií]vel|asap|em breve|assim que poss[ií]vel|quando der|logo mais|urgente)\b", re.I)
ABERTOS = ("PLANEJADO", "PENDENTE", "BLOQUEADO", "EM_EXECUCAO")


def _hist(c: Compromisso, usuario: str, acao: str, detalhe: str = ""):
    c.historico = [*c.historico, {"acao": acao, "usuario": usuario, "em": datetime.now().isoformat(timespec="seconds"), "detalhe": detalhe}]


def validar_descricao(texto: str) -> str:
    t = (texto or "").strip()
    if len(t) < 15:
        raise RegraNegocio("Descrição verificável: 15+ caracteres (o que será entregue e como se comprova)")
    if VAGOS.search(t):
        raise RegraNegocio("Descrição com promessa vaga: diga o que, quando e como se verifica")
    return t


def novo_compromisso(db: Session, coligada_id: int, dados, usuario: str) -> Compromisso:
    if dados.tipo not in TIPOS:
        raise RegraNegocio(f"Tipo deve ser {', '.join(TIPOS)}")
    if not (dados.area_responsavel or "").strip():
        raise RegraNegocio("Informe a área responsável (uma só)")
    c = Compromisso(uuid=str(uuidlib.uuid4()), coligada_id=coligada_id, dossie_id=dados.dossie_id, origem=dados.origem or {},
                    tipo=dados.tipo, descricao=validar_descricao(dados.descricao), area_responsavel=dados.area_responsavel.strip()[:40],
                    executor_id=dados.executor_id, prazo_original=dados.prazo, prazo_vigente=dados.prazo,
                    regra_cumprimento=(dados.regra_cumprimento or "EVIDENCIA_VALIDADA")[:40], status="PLANEJADO",
                    criticidade=dados.criticidade if dados.criticidade in ("BAIXA", "MEDIA", "ALTA", "CRITICA") else "MEDIA",
                    historico=[], criado_em=datetime.now())
    _hist(c, usuario, "criar")
    db.add(c)
    db.flush()
    return c


def predecessores_bloqueantes_abertos(db: Session, c: Compromisso) -> list[Compromisso]:
    ids = list(db.scalars(select(DependenciaCompromisso.predecessor_id).where(DependenciaCompromisso.sucessor_id == c.id, DependenciaCompromisso.bloqueante.is_(True))))
    return [p for p in (db.get(Compromisso, i) for i in ids) if p and p.status in ABERTOS]


def agir(db: Session, c: Compromisso, acao: str, d, usuario: str) -> None:
    def exige(*estados):
        if c.status not in estados:
            raise RegraNegocio(f"Compromisso {c.status.lower()}: ação não permitida")

    if acao == "baselinar":
        exige("PLANEJADO")
        if not c.prazo_vigente:
            raise RegraNegocio("Defina o prazo antes de baselinar")
        c.prazo_original, c.baselinado, c.status = c.prazo_vigente, True, "PENDENTE"
    elif acao == "reprogramar":
        exige(*ABERTOS)
        if d.novo_prazo is None or len((d.justificativa or "").strip()) < 15 or not (d.evidencia or "").strip():
            raise RegraNegocio("Reprogramar exige novo prazo, justificativa (15+ caracteres) e evidência")
        anterior = c.prazo_vigente
        c.prazo_vigente = d.novo_prazo  # o prazo original fica intacto (baseline)
        if not c.baselinado:
            c.prazo_original = d.novo_prazo
        _hist(c, usuario, "reprogramar", f"{anterior} → {d.novo_prazo}: {d.justificativa.strip()} (evidência {d.evidencia.strip()})")
        return
    elif acao == "iniciar":
        exige("PENDENTE", "BLOQUEADO", "PLANEJADO")
        abertos = predecessores_bloqueantes_abertos(db, c)
        if abertos:
            c.status = "BLOQUEADO"
            _hist(c, usuario, "bloqueado", "aguarda " + ", ".join(str(p.id) for p in abertos))
            db.flush()
            raise RegraNegocio("Predecessor bloqueante em aberto: " + "; ".join(p.descricao[:60] for p in abertos))
        c.status = "EM_EXECUCAO"
    elif acao == "concluir":
        exige("EM_EXECUCAO", "PENDENTE")
        if predecessores_bloqueantes_abertos(db, c):
            raise RegraNegocio("Há predecessor bloqueante em aberto")
        if c.tipo in EXIGE_EVIDENCIA and len((d.evidencia or "").strip()) < 5:
            raise RegraNegocio(f"Compromisso de {c.tipo.lower()} só conclui com evidência ({c.regra_cumprimento})")
        c.evidencia, c.status = (d.evidencia or "").strip() or None, "CONCLUIDO"
        for dep in db.scalars(select(DependenciaCompromisso).where(DependenciaCompromisso.predecessor_id == c.id)):
            s = db.get(Compromisso, dep.sucessor_id)
            if s and s.status == "BLOQUEADO" and not [p for p in predecessores_bloqueantes_abertos(db, s) if p.id != c.id]:
                s.status = "PENDENTE"
    elif acao == "cancelar":
        exige(*ABERTOS)
        if len((d.justificativa or "").strip()) < 10:
            raise RegraNegocio("Motivo do cancelamento: 10+ caracteres")
        c.status = "CANCELADO"
    else:
        raise HTTPException(404, "Ação desconhecida")
    _hist(c, usuario, acao, d.justificativa or d.evidencia or "")


# ---- dependências e grafo ------------------------------------------------------------------------------------

def _tem_ciclo(arestas: list[tuple[int, int]]) -> bool:
    adj, grau = defaultdict(list), defaultdict(int)
    nos = set()
    for a, b in arestas:
        adj[a].append(b)
        grau[b] += 1
        nos |= {a, b}
    fila = deque(n for n in nos if grau[n] == 0)
    vistos = 0
    while fila:
        n = fila.popleft()
        vistos += 1
        for m in adj[n]:
            grau[m] -= 1
            if grau[m] == 0:
                fila.append(m)
    return vistos != len(nos)


def snapshot_grafo(db: Session, dossie_id: int, usuario_id: int | None) -> VersaoGrafo:
    comps = list(db.scalars(select(Compromisso).where(Compromisso.dossie_id == dossie_id)))
    ids = {c.id for c in comps}
    deps = [d for d in db.scalars(select(DependenciaCompromisso).where(DependenciaCompromisso.predecessor_id.in_(ids or [0])))]
    numero = (db.scalar(select(VersaoGrafo.numero).where(VersaoGrafo.dossie_id == dossie_id).order_by(VersaoGrafo.numero.desc())) or 0) + 1
    v = VersaoGrafo(dossie_id=dossie_id, numero=numero, criado_por_id=usuario_id, criado_em=datetime.now(),
                    compromissos=[{"id": c.id, "descricao": c.descricao, "tipo": c.tipo, "status": c.status,
                                   "prazo_vigente": c.prazo_vigente.isoformat() if c.prazo_vigente else None} for c in comps],
                    dependencias=[{"predecessor_id": d.predecessor_id, "sucessor_id": d.sucessor_id, "tipo": d.tipo,
                                   "espera_minutos": d.espera_minutos, "bloqueante": d.bloqueante} for d in deps],
                    estado_validacao="VALIDO")
    db.add(v)
    db.flush()
    return v


def nova_dependencia(db: Session, dados, usuario_id: int) -> DependenciaCompromisso:
    a, b = db.get(Compromisso, dados.predecessor_id), db.get(Compromisso, dados.sucessor_id)
    if a is None or b is None or a.id == b.id:
        raise RegraNegocio("Informe dois compromissos diferentes")
    if a.dossie_id != b.dossie_id:
        raise RegraNegocio("Dependência só entre compromissos do mesmo dossiê")
    if a.status == "CANCELADO":
        raise RegraNegocio("Predecessor cancelado não pode condicionar outro compromisso")
    if dados.tipo not in ("FS", "SS", "FF", "CONDICIONAL"):
        raise RegraNegocio("Tipo de ligação: FS, SS, FF ou CONDICIONAL")
    if dados.espera_minutos < 0:
        raise RegraNegocio("Espera não pode ser negativa")
    if dados.tipo == "CONDICIONAL" and not (dados.condicao or "").strip():
        raise RegraNegocio("Ligação condicional exige a condição")
    if dados.bloqueante:
        arestas = [(d.predecessor_id, d.sucessor_id) for d in db.scalars(select(DependenciaCompromisso).where(DependenciaCompromisso.bloqueante.is_(True)))]
        if _tem_ciclo(arestas + [(a.id, b.id)]):
            raise RegraNegocio("A dependência fecha um ciclo entre compromissos bloqueantes")
    dep = DependenciaCompromisso(predecessor_id=a.id, sucessor_id=b.id, tipo=dados.tipo, espera_minutos=dados.espera_minutos,
                      condicao=(dados.condicao or "").strip() or None, bloqueante=dados.bloqueante, escopo_item=dados.escopo_item,
                      criado_por_id=usuario_id, criado_em=datetime.now())
    db.add(dep)
    db.flush()
    if dados.bloqueante and a.status in ABERTOS and b.status in ("PLANEJADO", "PENDENTE"):
        b.status = "BLOQUEADO"
    snapshot_grafo(db, a.dossie_id, usuario_id)
    return dep


# ---- simulação ----------------------------------------------------------------------------------------------

def simular(db: Session, dossie_id: int, tipo_mudanca: str, alteracoes: list, premissas: list, usuario_id: int) -> SimulacaoImpacto:
    if tipo_mudanca not in ("PRODUTO", "PRAZO", "FORNECEDOR", "PRECO", "PAGAMENTO"):
        raise RegraNegocio("Tipo de mudança inválido")
    if not alteracoes:
        raise RegraNegocio("Informe as alterações propostas")
    v = db.scalar(select(VersaoGrafo).where(VersaoGrafo.dossie_id == dossie_id).order_by(VersaoGrafo.numero.desc())) or snapshot_grafo(db, dossie_id, usuario_id)
    comps = {c["id"]: dict(c) for c in v.compromissos}
    prazos = {i: (datetime.fromisoformat(c["prazo_vigente"]) if c["prazo_vigente"] else None) for i, c in comps.items()}
    novos = dict(prazos)
    restricoes, valor_delta, desconhecidos = [], 0.0, 0
    for alt in alteracoes:
        cid = alt.get("compromisso_id")
        if cid is not None and cid not in comps:
            raise RegraNegocio(f"Compromisso {cid} não pertence ao dossiê")
        if "atraso_dias" in alt and cid:
            if novos.get(cid) is None:
                desconhecidos += 1
                continue
            novos[cid] = novos[cid] + timedelta(days=float(alt["atraso_dias"]))
        if "valor_delta" in alt:
            valor_delta += float(alt["valor_delta"])
        if comps.get(cid, {}).get("status") == "CONCLUIDO":
            restricoes.append({"compromisso_id": cid, "regra": "concluido_imutavel", "mensagem": "Compromisso já concluído não muda por simulação"})
    # propagação pelo grafo (FS/SS/FF): sucessor não começa/termina antes do predecessor + espera
    deps = v.dependencias
    for _ in range(len(comps) + 1):
        mudou = False
        for d in deps:
            p, s_ = d["predecessor_id"], d["sucessor_id"]
            if novos.get(p) is None or novos.get(s_) is None or prazos.get(p) is None or prazos.get(s_) is None:
                continue
            espera = timedelta(minutes=d["espera_minutos"])
            duracao = max(prazos[s_] - (prazos[p] + espera), timedelta(0))  # o sucessor mantém sua duração
            minimo = novos[p] + espera + duracao
            if novos[s_] < minimo:
                novos[s_], mudou = minimo, True
        if not mudou:
            break
    afetados = []
    for i, c in comps.items():
        if novos.get(i) != prazos.get(i):
            dias = (novos[i] - prazos[i]).total_seconds() / 86400 if novos.get(i) and prazos.get(i) else None
            afetados.append({"compromisso_id": i, "descricao": c["descricao"], "tipo": c["tipo"], "prazo_atual": prazos[i].isoformat() if prazos[i] else None,
                             "prazo_simulado": novos[i].isoformat() if novos[i] else None, "atraso_dias": round(dias, 2) if dias is not None else None,
                             "setor": c.get("tipo"), "causa": "propagação pelo grafo" if not any(a.get("compromisso_id") == i for a in alteracoes) else "alteração proposta"})
    qualidade = "DESCONHECIDA" if desconhecidos and not afetados else ("MEDIA" if desconhecidos or not premissas else "ALTA")
    s = SimulacaoImpacto(uuid=str(uuidlib.uuid4()), dossie_id=dossie_id, versao_grafo=v.numero, tipo_mudanca=tipo_mudanca, alteracoes=alteracoes,
                  premissas=premissas, resultado={"prazo": {"compromissos_atingidos": len(afetados),
                                                           "maior_atraso_dias": max((a["atraso_dias"] or 0 for a in afetados), default=0)},
                                                 "valor": {"delta": round(valor_delta, 2)}, "sem_dados": desconhecidos},
                  documentos_atingidos=afetados, restricoes=restricoes, qualidade_dados=qualidade, revisao="SIMULADA",
                  criado_por_id=usuario_id, criado_em=datetime.now())
    db.add(s)
    db.flush()
    return s


# ---- riscos -------------------------------------------------------------------------------------------------

def detectar_riscos(db: Session, coligada_id: int, antecedencia_dias: int = 0, notificar: bool = False) -> int:
    """Compromissos atrasados ou reprogramados além do baseline viram risco de PRAZO (uma vez por compromisso).

    V10 AUT-010: com `antecedencia_dias` > 0 também entra o sinal "vence em N dias" (aviso antes do prazo) e, com
    `notificar`, o executor do compromisso e o responsável comercial do dossiê recebem o aviso no sino do ERP.
    """
    agora, novos = datetime.now(), 0
    for c in db.scalars(select(Compromisso).where(Compromisso.coligada_id == coligada_id, Compromisso.status.in_(ABERTOS))):
        sinais, sev = [], None
        if c.prazo_vigente and c.prazo_vigente < agora:
            dias = (agora - c.prazo_vigente).days
            sinais.append({"sinal": "prazo_vencido", "dias": dias})
            sev = "CRITICA" if dias > 15 or c.criticidade == "CRITICA" else "ALTA"
        elif antecedencia_dias > 0 and c.prazo_vigente and c.prazo_vigente <= agora + timedelta(days=antecedencia_dias):
            sinais.append({"sinal": "vence_em_breve", "dias": max(0, (c.prazo_vigente - agora).days)})
            sev = "MEDIA" if c.criticidade in ("ALTA", "CRITICA") else "BAIXA"
        if c.baselinado and c.prazo_original and c.prazo_vigente and c.prazo_vigente > c.prazo_original:
            sinais.append({"sinal": "deslize_sobre_baseline", "dias": (c.prazo_vigente - c.prazo_original).days})
            sev = sev or "MEDIA"
        if c.status == "BLOQUEADO":
            sinais.append({"sinal": "bloqueado_por_predecessor"})
            sev = sev or "MEDIA"
        if not sinais:
            continue
        chave = f"PRAZO:{c.id}"
        if db.scalar(select(RiscoNegocio.id).where(RiscoNegocio.chave_deteccao == chave, RiscoNegocio.status.in_(("ABERTO", "MITIGANDO", "ACEITO")))):
            continue
        db.add(RiscoNegocio(uuid=str(uuidlib.uuid4()), coligada_id=coligada_id, referencia={"dossie_id": c.dossie_id, "compromisso_id": c.id},
                            chave_deteccao=chave, categoria="PRAZO", sinais=sinais, severidade=sev, impacto={"prazo": c.descricao[:120]},
                            confianca="ALTA" if c.prazo_vigente else "DESCONHECIDA", detectado_em=agora, acoes=[], status="ABERTO"))
        novos += 1
        if notificar:
            _avisar_responsaveis(db, c, sinais)
    db.flush()
    return novos


def _avisar_responsaveis(db: Session, c: Compromisso, sinais: list) -> None:
    from app.modules.formalizacao.models import DossieProjeto
    from app.modules.workflow.notificacoes import notificar
    dossie = db.get(DossieProjeto, c.dossie_id)
    destinatarios = {c.executor_id, dossie.responsavel_comercial_id if dossie else None} - {None}
    motivo = ", ".join(s["sinal"].replace("_", " ") for s in sinais)
    for uid in destinatarios:
        notificar(db, uid, "RISCO", "Risco de prazo em compromisso", f"{c.descricao[:200]} — {motivo}.",
                  link="/inteligencia", chave=f"risco-prazo:{c.id}")


def agir_risco(db: Session, r: RiscoNegocio, acao: str, d, usuario: str) -> None:
    if acao == "mitigacao":
        if r.status in ("ENCERRADO",):
            raise RegraNegocio("Risco encerrado")
        if not d.responsavel or not d.prazo or len((d.texto or "").strip()) < 10:
            raise RegraNegocio("Ação de mitigação: responsável, prazo e descrição (10+ caracteres)")
        r.acoes = [*r.acoes, {"descricao": d.texto.strip(), "responsavel": d.responsavel, "prazo": d.prazo.isoformat(), "evidencia": None,
                              "registrada_por": usuario}]
        r.status = "MITIGANDO"
    elif acao == "evidenciar":
        acoes = [dict(a) for a in r.acoes]
        if d.indice is None or not 0 <= d.indice < len(acoes) or len((d.evidencia or "").strip()) < 5:
            raise RegraNegocio("Informe a ação e a evidência")
        acoes[d.indice]["evidencia"] = d.evidencia.strip()
        r.acoes = acoes
    elif acao == "probabilidade":
        if d.probabilidade is None or not 0 <= d.probabilidade <= 1 or len((d.fonte or "").strip()) < 10:
            raise RegraNegocio("Probabilidade só com valor entre 0 e 1 e a fonte da validação estatística")
        r.probabilidade, r.fonte_probabilidade = d.probabilidade, d.fonte.strip()
    elif acao == "aceitar":
        if len((d.texto or "").strip()) < 15:
            raise RegraNegocio("Aceitação do risco exige justificativa (15+ caracteres)")
        r.status, r.motivo_encerramento = "ACEITO", d.texto.strip()
    elif acao == "encerrar":
        if len((d.texto or "").strip()) < 15 or not (d.evidencia or "").strip():
            raise RegraNegocio("Encerramento exige motivo (15+ caracteres) e evidência")
        r.status, r.motivo_encerramento = "ENCERRADO", f"{d.texto.strip()} (evidência {d.evidencia.strip()})"
    else:
        raise HTTPException(404, "Ação desconhecida")


def saude_dossie(db: Session, dossie_id: int) -> dict:
    comps = list(db.scalars(select(Compromisso).where(Compromisso.dossie_id == dossie_id)))
    agora = datetime.now()
    atrasados = [c for c in comps if c.status in ABERTOS and c.prazo_vigente and c.prazo_vigente < agora]
    bloqueados = [c for c in comps if c.status == "BLOQUEADO"]
    estado = "SEM_COMPROMISSOS" if not comps else ("CRITICO" if any(c.criticidade in ("ALTA", "CRITICA") for c in atrasados) else
                                                   "ATENCAO" if atrasados or bloqueados else "EM_DIA")
    return {"dossie_id": dossie_id, "saude": estado, "compromissos": len(comps), "concluidos": sum(1 for c in comps if c.status == "CONCLUIDO"),
            "atrasados": len(atrasados), "bloqueados": len(bloqueados),
            "observacao": "Derivado dos compromissos; não substitui o estado de cada setor"}
