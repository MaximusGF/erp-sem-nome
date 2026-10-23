"""Máquina de estados configurável (ERP-0343) e o editor visual de fluxos.

Cada processo pode ter um desenho: estados (um inicial, ao menos um final) e transições com ação, condição
sobre os dados do documento, perfil que pode executar e motivo obrigatório. Um documento entra no estado
inicial e só anda por transição válida — o caminho percorrido fica registrado passo a passo.

Condição: comparações `campo operador valor` ligadas por ` e ` (todas precisam valer). Operadores: `>`,
`>=`, `<`, `<=`, `==`, `!=` e `em` (lista separada por `|`). Sem `eval`: o texto é interpretado aqui.
"""
import json
import re
from collections import deque
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.core.models import Usuario
from app.modules.workflow.models import (
    FINAL, INICIAL, DocumentoFluxo, EstadoFluxo, PassoFluxo, ProcessoWorkflow, TransicaoFluxo,
)

_COMPARACAO = re.compile(r"^\s*([A-Za-z_][\w.]*)\s*(>=|<=|==|!=|>|<|em)\s*([^<>=!\s].*?)\s*$")


def _valor(texto):
    if isinstance(texto, (int, float, Decimal)):
        return Decimal(str(texto))
    t = str(texto).strip().strip("'\"")
    try:
        return Decimal(t.replace(",", "."))
    except InvalidOperation:
        return t.lower()


def _campo(contexto: dict, caminho: str):
    atual = contexto
    for parte in caminho.split("."):
        if not isinstance(atual, dict) or parte not in atual:
            return None
        atual = atual[parte]
    if isinstance(atual, bool):
        return "sim" if atual else "nao"
    return atual


def validar_condicao(condicao: str | None) -> None:
    if not condicao:
        return
    for parte in re.split(r"\s+e\s+", condicao.strip()):
        if not _COMPARACAO.match(parte):
            raise RegraNegocio(f"Condição inválida: '{parte}'. Use 'campo operador valor' (ex.: valor > 1000)")


def avaliar(condicao: str | None, contexto: dict) -> bool:
    if not condicao:
        return True
    for parte in re.split(r"\s+e\s+", condicao.strip()):
        m = _COMPARACAO.match(parte)
        if not m:
            raise RegraNegocio(f"Condição inválida: '{parte}'")
        campo, op, esperado = m.groups()
        atual = _campo(contexto, campo)
        if atual is None:
            return False
        a = _valor(atual)
        if op == "em":
            if a not in [_valor(x) for x in esperado.split("|")]:
                return False
            continue
        b = _valor(esperado)
        if isinstance(a, Decimal) != isinstance(b, Decimal):
            if op in ("==", "!="):
                if (str(a) == str(b)) != (op == "=="):
                    return False
                continue
            return False
        ok = {">": a > b, ">=": a >= b, "<": a < b, "<=": a <= b, "==": a == b, "!=": a != b}[op]
        if not ok:
            return False
    return True


# ---- desenho -------------------------------------------------------------------------------

def desenho(db: Session, processo: ProcessoWorkflow) -> dict:
    estados = db.scalars(select(EstadoFluxo).where(EstadoFluxo.processo_id == processo.id)
                         .order_by(EstadoFluxo.id)).all()
    transicoes = db.scalars(select(TransicaoFluxo).where(TransicaoFluxo.processo_id == processo.id)
                            .order_by(TransicaoFluxo.id)).all()
    return {"processo_id": processo.id, "codigo": processo.codigo, "versao": processo.versao,
            "estados": [{"codigo": e.codigo, "nome": e.nome, "tipo": e.tipo, "responsavel_perfil_id":
                         e.responsavel_perfil_id, "sla_horas": e.sla_horas, "x": e.x, "y": e.y} for e in estados],
            "transicoes": [{"origem": t.origem, "destino": t.destino, "acao": t.acao, "condicao": t.condicao,
                            "perfil_id": t.perfil_id, "exige_motivo": t.exige_motivo,
                            "formulario_id": t.formulario_id} for t in transicoes]}


def validar_desenho(estados: list[dict], transicoes: list[dict]) -> list[str]:
    """Problemas que impedem publicar o fluxo (lista vazia = válido)."""
    problemas = []
    codigos = [e["codigo"] for e in estados]
    if len(set(codigos)) != len(codigos):
        problemas.append("Há estados com o mesmo código")
    iniciais = [e for e in estados if e["tipo"] == INICIAL]
    finais = {e["codigo"] for e in estados if e["tipo"] == FINAL}
    if len(iniciais) != 1:
        problemas.append("O fluxo precisa de exatamente um estado inicial")
    if not finais:
        problemas.append("O fluxo precisa de ao menos um estado final")
    vistos_acao = set()
    for t in transicoes:
        if t["origem"] not in codigos or t["destino"] not in codigos:
            problemas.append(f"Transição '{t['acao']}' liga estado inexistente")
        if t["origem"] in finais:
            problemas.append(f"Estado final '{t['origem']}' não pode ter saída")
        chave = (t["origem"], t["acao"], t.get("condicao") or "")
        if chave in vistos_acao:
            problemas.append(f"Ação '{t['acao']}' repetida em '{t['origem']}' com a mesma condição")
        vistos_acao.add(chave)
        try:
            validar_condicao(t.get("condicao"))
        except RegraNegocio as e:
            problemas.append(str(e))
    if len(iniciais) == 1 and not problemas:
        alcancaveis, fila = {iniciais[0]["codigo"]}, deque([iniciais[0]["codigo"]])
        while fila:
            atual = fila.popleft()
            for t in transicoes:
                if t["origem"] == atual and t["destino"] not in alcancaveis:
                    alcancaveis.add(t["destino"])
                    fila.append(t["destino"])
        inalcancaveis = sorted(set(codigos) - alcancaveis)
        if inalcancaveis:
            problemas.append(f"Estados que nunca são alcançados: {', '.join(inalcancaveis)}")
        if not finais & alcancaveis:
            problemas.append("Nenhum estado final é alcançável a partir do inicial")
        sem_saida = [c for c in alcancaveis - finais if not any(t["origem"] == c for t in transicoes)]
        if sem_saida:
            problemas.append(f"Estados sem saída que não são finais: {', '.join(sorted(sem_saida))}")
    return problemas


def salvar_desenho(db: Session, processo: ProcessoWorkflow, estados: list[dict], transicoes: list[dict]) -> dict:
    problemas = validar_desenho(estados, transicoes)
    if problemas:
        raise RegraNegocio("; ".join(problemas))
    em_uso = db.scalar(select(DocumentoFluxo.id).where(DocumentoFluxo.processo_id == processo.id,
                                                       DocumentoFluxo.encerrado.is_(False)))
    if em_uso:
        atuais = {e.codigo for e in db.scalars(select(EstadoFluxo).where(EstadoFluxo.processo_id == processo.id))}
        removidos = atuais - {e["codigo"] for e in estados}
        if removidos:
            raise RegraNegocio(f"Há documentos em andamento: não remova estados em uso ({', '.join(sorted(removidos))});"
                               " crie uma nova versão do processo")
    for antigo in db.scalars(select(TransicaoFluxo).where(TransicaoFluxo.processo_id == processo.id)):
        db.delete(antigo)
    for antigo in db.scalars(select(EstadoFluxo).where(EstadoFluxo.processo_id == processo.id)):
        db.delete(antigo)
    db.flush()
    for e in estados:
        db.add(EstadoFluxo(processo_id=processo.id, codigo=e["codigo"], nome=e["nome"], tipo=e["tipo"],
                           responsavel_perfil_id=e.get("responsavel_perfil_id"), sla_horas=e.get("sla_horas"),
                           x=int(e.get("x") or 40), y=int(e.get("y") or 40)))
    for t in transicoes:
        db.add(TransicaoFluxo(processo_id=processo.id, origem=t["origem"], destino=t["destino"], acao=t["acao"],
                              condicao=t.get("condicao") or None, perfil_id=t.get("perfil_id"),
                              exige_motivo=bool(t.get("exige_motivo")), formulario_id=t.get("formulario_id")))
    db.flush()
    return desenho(db, processo)


# ---- execução ------------------------------------------------------------------------------

def _estado(db: Session, processo_id: int, codigo: str) -> EstadoFluxo:
    e = db.scalar(select(EstadoFluxo).where(EstadoFluxo.processo_id == processo_id, EstadoFluxo.codigo == codigo))
    if e is None:
        raise RegraNegocio(f"Estado '{codigo}' não existe no fluxo")
    return e


def _prazo(e: EstadoFluxo) -> datetime | None:
    return datetime.now() + timedelta(hours=e.sla_horas) if e.sla_horas else None


def iniciar(db: Session, processo: ProcessoWorkflow, coligada_id: int, documento_tipo: str, documento_id: int,
            contexto: dict, usuario_id: int | None) -> DocumentoFluxo:
    inicial = db.scalar(select(EstadoFluxo).where(EstadoFluxo.processo_id == processo.id,
                                                  EstadoFluxo.tipo == INICIAL))
    if inicial is None:
        raise RegraNegocio("Processo sem fluxo desenhado (estado inicial)")
    if db.scalar(select(DocumentoFluxo.id).where(DocumentoFluxo.processo_id == processo.id,
                                                 DocumentoFluxo.documento_tipo == documento_tipo,
                                                 DocumentoFluxo.documento_id == documento_id)):
        raise RegraNegocio("Documento já está neste fluxo")
    doc = DocumentoFluxo(processo_id=processo.id, coligada_id=coligada_id, documento_tipo=documento_tipo,
                         documento_id=documento_id, estado=inicial.codigo,
                         contexto=json.dumps(contexto, default=str, ensure_ascii=False), prazo=_prazo(inicial))
    db.add(doc)
    db.flush()
    db.add(PassoFluxo(documento_fluxo_id=doc.id, data=datetime.now(), origem=None, destino=inicial.codigo,
                      acao="INICIAR", usuario_id=usuario_id))
    db.flush()
    return doc


def _pode_perfil(db: Session, usuario: Usuario, perfil_id: int | None, coligada_id: int) -> bool:
    if perfil_id is None or usuario.admin:
        return True
    from app.modules.workflow.service import _tem_perfil
    return _tem_perfil(db, usuario, perfil_id, coligada_id)


def acoes_disponiveis(db: Session, doc: DocumentoFluxo, usuario: Usuario | None = None) -> list[dict]:
    if doc.encerrado:
        return []
    contexto = json.loads(doc.contexto or "{}")
    saida = []
    for t in db.scalars(select(TransicaoFluxo).where(TransicaoFluxo.processo_id == doc.processo_id,
                                                     TransicaoFluxo.origem == doc.estado)
                        .order_by(TransicaoFluxo.id)):
        if not avaliar(t.condicao, contexto):
            continue
        if usuario is not None and not _pode_perfil(db, usuario, t.perfil_id, doc.coligada_id):
            continue
        saida.append({"acao": t.acao, "destino": t.destino, "exige_motivo": t.exige_motivo,
                      "formulario_id": t.formulario_id, "condicao": t.condicao})
    return saida


def transicionar(db: Session, doc: DocumentoFluxo, acao: str, usuario: Usuario, motivo: str | None = None,
                 contexto_extra: dict | None = None, resposta_formulario_id: int | None = None) -> DocumentoFluxo:
    if doc.encerrado:
        raise RegraNegocio("Documento já chegou a um estado final")
    contexto = json.loads(doc.contexto or "{}")
    if contexto_extra:
        contexto.update(contexto_extra)
    candidatas = [t for t in db.scalars(select(TransicaoFluxo).where(
        TransicaoFluxo.processo_id == doc.processo_id, TransicaoFluxo.origem == doc.estado,
        TransicaoFluxo.acao == acao)) if avaliar(t.condicao, contexto)]
    if not candidatas:
        disponiveis = ", ".join(a["acao"] for a in acoes_disponiveis(db, doc)) or "nenhuma"
        raise RegraNegocio(f"Ação '{acao}' não é permitida no estado '{doc.estado}' (disponíveis: {disponiveis})")
    t = candidatas[0]
    if not _pode_perfil(db, usuario, t.perfil_id, doc.coligada_id):
        raise RegraNegocio("Seu perfil não pode executar esta ação")
    if t.exige_motivo and not (motivo or "").strip():
        raise RegraNegocio("Esta ação exige motivo")
    if t.formulario_id and not resposta_formulario_id:
        raise RegraNegocio("Esta ação exige o preenchimento do formulário")
    destino = _estado(db, doc.processo_id, t.destino)
    db.add(PassoFluxo(documento_fluxo_id=doc.id, data=datetime.now(), origem=doc.estado, destino=destino.codigo,
                      acao=acao, usuario_id=usuario.id, motivo=motivo,
                      resposta_formulario_id=resposta_formulario_id))
    doc.estado, doc.prazo = destino.codigo, _prazo(destino)
    doc.contexto = json.dumps(contexto, default=str, ensure_ascii=False)
    doc.encerrado = destino.tipo == FINAL
    db.flush()
    return doc


def historico(db: Session, doc: DocumentoFluxo) -> list[dict]:
    return [{"data": p.data, "origem": p.origem, "destino": p.destino, "acao": p.acao, "usuario_id": p.usuario_id,
             "motivo": p.motivo, "resposta_formulario_id": p.resposta_formulario_id}
            for p in db.scalars(select(PassoFluxo).where(PassoFluxo.documento_fluxo_id == doc.id)
                                .order_by(PassoFluxo.id))]
