"""Governança de privacidade e compliance (ERP-0409 a 0415): regras, transições e evidências.

Mesmas convenções do inventário: sem commit, versão otimista, histórico em `lgpd_eventos`,
segregação entre quem elabora e quem valida/aprova.
"""
import re
from datetime import date, timedelta
from hashlib import sha256
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, cnpj_valido, cpf_valido, so_digitos
from app.modules.core.models import Usuario
from . import service
from .models import (AuditoriaCompliance, BaseLegal, DueDiligence, Evidencia, EventoPrivacidade,
                     ExecucaoRetencao, Operador, RegraRetencao, Ripd)

MODELOS = {"bases": BaseLegal, "operadores": Operador, "retencao": RegraRetencao, "ripds": Ripd,
           "auditorias": AuditoriaCompliance, "terceiros": DueDiligence}
EDITAVEL = {"bases": ("RASCUNHO",), "operadores": ("RASCUNHO", "SUSPENSO"), "retencao": ("RASCUNHO", "INATIVA"),
            "ripds": ("RASCUNHO",), "auditorias": ("PLANEJADA",), "terceiros": ("RASCUNHO",)}
COM_EVIDENCIAS = ("incidentes", "operadores", "ripds", "auditorias", "terceiros", "bases")

# art. 11: bases que não servem para dado sensível; prevenção à fraude só existe no art. 11
NAO_SENSIVEL = ("LEGITIMO_INTERESSE", "PROTECAO_CREDITO", "EXECUCAO_CONTRATO")
SO_SENSIVEL = ("PREVENCAO_FRAUDE",)

CAMPOS_ANONIMIZAVEIS = {
    "PARCEIRO": ("nome", "nome_fantasia", "cpf_cnpj", "contato", "endereco", "contatos_adicionais"),
    "FUNCIONARIO": ("nome", "cpf", "pis", "data_nascimento", "dados_bancarios"),
}
IDENTIFICACAO = {"PARCEIRO": ("nome", "cpf_cnpj"), "FUNCIONARIO": ("nome", "cpf")}
EVENTO_INICIO = {"PARCEIRO": "INATIVACAO", "FUNCIONARIO": "DESLIGAMENTO"}

PERGUNTAS = {
    "pep": ("Sócio, administrador ou beneficiário final é pessoa exposta politicamente (PEP)?", True, 25),
    "agente_publico": ("Mantém relação com agente ou órgão público relevante para o contrato?", True, 20),
    "sancoes_anteriores": ("Já sofreu sanção ou investigação por corrupção, fraude ou lavagem de dinheiro?", True, 30),
    "programa_integridade": ("Possui programa de integridade (compliance) implementado?", False, 10),
    "subcontratacao": ("Subcontratará terceiros para executar o objeto?", True, 10),
    "pagamento_terceiros": ("Solicita pagamento a terceiros ou em país diverso da sede?", True, 15),
}
LISTAS_OBRIGATORIAS = ("CEIS", "CNEP")
EXTENSOES = {".pdf": "application/pdf", ".txt": "text/plain", ".csv": "text/csv", ".xml": "application/xml",
             ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
             ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
             ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}
LIMITE_ARQUIVO = 10 * 1024 * 1024


def nivel(probabilidade: int, impacto: int) -> str:
    v = probabilidade * impacto
    return "BAIXO" if v <= 4 else "MEDIO" if v <= 9 else "ALTO" if v <= 16 else "CRITICO"


ORDEM_NIVEL = {"BAIXO": 1, "MEDIO": 2, "ALTO": 3, "CRITICO": 4}


def obter(db: Session, entidade: str, id: int, coligada_id: int):
    if entidade in service.MODELOS:
        return service.obter(db, entidade, id, coligada_id)
    obj = db.get(MODELOS[entidade], id)
    if obj is None or obj.coligada_id != coligada_id:
        raise HTTPException(404, "Registro de privacidade não encontrado")
    return obj


def _usuario(db, id, rotulo):
    if id is None:
        return None
    u = db.get(Usuario, id)
    if u is None or not u.ativo:
        raise RegraNegocio(f"{rotulo}: usuário inexistente ou inativo")
    return id


def _documento(valor: str, rotulo: str) -> str:
    d = so_digitos(valor)
    if not ((len(d) == 14 and cnpj_valido(d)) or (len(d) == 11 and cpf_valido(d))):
        raise RegraNegocio(f"{rotulo} inválido: informe CPF ou CNPJ com dígitos verificadores corretos")
    return d


def _parceiro(db, id):
    if id is None:
        return None
    from app.modules.cadastros.models import Parceiro
    if db.get(Parceiro, id) is None:
        raise RegraNegocio("Parceiro informado não existe no cadastro")
    return id


def pontuar(declaracoes: dict, listas: list, avaliacoes: list) -> tuple[int, str]:
    score = 0
    for chave, (_, arriscado, peso) in PERGUNTAS.items():
        if declaracoes.get(chave) is arriscado:
            score += peso
    if any(x["resultado"] == "CONSTA" for x in listas):
        score += 40
    score += sum({"ATENCAO": 5, "INADEQUADO": 15}.get(a["resultado"], 0) for a in avaliacoes)
    score = min(score, 100)
    risco = "BAIXO" if score < 20 else "MEDIO" if score < 40 else "ALTO" if score < 60 else "CRITICO"
    return score, risco


def preparar(db: Session, entidade: str, dados, coligada_id: int, obj=None) -> dict:
    """Valida regras de negócio da entrada e devolve os valores a gravar."""
    v = dados.model_dump(exclude={"versao"})
    if v.get("tratamento_id") is not None:
        service.obter(db, "tratamentos", v["tratamento_id"], coligada_id)
    if entidade == "bases":
        if v["dados_sensiveis"] and v["base_legal"] in NAO_SENSIVEL:
            raise RegraNegocio("Dado sensível não admite esta base legal (LGPD art. 11): use uma hipótese do art. 11")
        if not v["dados_sensiveis"] and v["base_legal"] in SO_SENSIVEL:
            raise RegraNegocio("Prevenção à fraude e segurança do titular é hipótese do art. 11, só para dado sensível")
        if v["base_legal"] == "LEGITIMO_INTERESSE" and len(v["avaliacao_legitimo_interesse"].strip()) < 20:
            raise RegraNegocio("Legítimo interesse exige o teste de balanceamento (LIA) registrado")
        if v["transferencia_internacional"] and (not v["mecanismo_transferencia"] or not v["paises"].strip()):
            raise RegraNegocio("Transferência internacional exige países de destino e mecanismo do art. 33")
        if not v["transferencia_internacional"]:
            v["paises"], v["mecanismo_transferencia"] = "", ""
        _usuario(db, v["responsavel_validacao_id"], "Responsável pela validação")
    elif entidade == "operadores":
        v["cnpj"] = _documento(v["cnpj"], "CNPJ/CPF do operador")
        _parceiro(db, v["parceiro_id"])
        if v["documento_id"] is not None:
            from app.modules.documentos.models import Documento
            doc = db.get(Documento, v["documento_id"])
            if doc is None or doc.coligada_id != coligada_id:
                raise RegraNegocio("Documento do contrato (DPA) não encontrado na biblioteca desta empresa")
        for t in v["tratamentos"]:
            service.obter(db, "tratamentos", t["tratamento_id"], coligada_id)
        if v["transferencia_internacional"] and not v["mecanismo_transferencia"]:
            raise RegraNegocio("Transferência internacional exige mecanismo do art. 33")
    elif entidade == "retencao":
        permitidos = CAMPOS_ANONIMIZAVEIS[v["entidade"]]
        invalidos = [c for c in v["campos"] if c not in permitidos]
        if invalidos:
            raise RegraNegocio(f"Campos não anonimizáveis para {v['entidade']}: {', '.join(invalidos)}")
        if v["acao_expirado"] == "ANONIMIZAR" and not set(IDENTIFICACAO[v["entidade"]]) <= set(v["campos"]):
            raise RegraNegocio("Anonimização efetiva exige nome e documento do titular entre os campos")
        if v["evento_inicio"] != EVENTO_INICIO[v["entidade"]]:
            raise RegraNegocio(f"Para {v['entidade']} o prazo conta a partir de {EVENTO_INICIO[v['entidade']]}")
        v["campos"] = list(dict.fromkeys(v["campos"]))
    elif entidade == "ripds":
        _usuario(db, v["responsavel_id"], "Responsável")
        _usuario(db, v["encarregado_id"], "Encarregado")
        for r in v["riscos"]:
            r["prazo"] = r["prazo"].isoformat() if r["prazo"] else None
            r["probabilidade_residual"] = r["probabilidade_residual"] or r["probabilidade"]
            r["impacto_residual"] = r["impacto_residual"] or r["impacto"]
            r["nivel"] = nivel(r["probabilidade"], r["impacto"])
            r["nivel_residual"] = nivel(r["probabilidade_residual"], r["impacto_residual"])
    elif entidade == "auditorias":
        _usuario(db, v["responsavel_id"], "Responsável")
        if v["data_fim"] and v["data_fim"] < v["data_inicio"]:
            raise RegraNegocio("Data final da auditoria não pode anteceder o início")
        repetido = db.scalar(select(AuditoriaCompliance.id).where(
            AuditoriaCompliance.coligada_id == coligada_id, AuditoriaCompliance.codigo == v["codigo"],
            AuditoriaCompliance.id != (obj.id if obj else 0)))
        if repetido:
            raise RegraNegocio("Já existe auditoria com este código na empresa")
        v["testes"] = [{"id": uuid4().hex, **t, "resultado": "PENDENTE", "data_teste": None, "achado": "",
                        "evidencia": "", "plano_remediacao": "", "prazo": None, "remediado": False,
                        "evidencia_remediacao": ""} for t in v["testes"]]
    elif entidade == "terceiros":
        v["cnpj_cpf"] = _documento(v["cnpj_cpf"], "CNPJ/CPF do terceiro")
        _parceiro(db, v["parceiro_id"])
        desconhecidas = set(v["declaracoes"]) - set(PERGUNTAS)
        if desconhecidas:
            raise RegraNegocio(f"Pergunta inexistente no questionário: {', '.join(sorted(desconhecidas))}")
        v["declaracoes"] = {k: v["declaracoes"].get(k) for k in PERGUNTAS}
        for x in v["listas_restricao"]:
            x["consultada_em"] = x["consultada_em"].isoformat()
        for a in v["avaliacoes"]:
            a["data"] = a["data"].isoformat()
        v["score"], v["risco_terceiro"] = pontuar(v["declaracoes"], v["listas_restricao"], v["avaliacoes"])
    return v


def criar(db: Session, entidade: str, dados, coligada_id: int, usuario_id: int):
    valores = preparar(db, entidade, dados, coligada_id)
    obj = MODELOS[entidade](coligada_id=coligada_id, criado_por=usuario_id, **valores)
    db.add(obj)
    service.evento(db, entidade, obj, usuario_id, "CRIAR", None, "Registro criado")
    return obj


def editar(db: Session, entidade: str, obj, dados, usuario_id: int):
    service.conferir_versao(obj, dados.versao)
    if obj.estado not in EDITAVEL[entidade]:
        raise RegraNegocio("Registro nesta etapa não aceita edição; preserve a decisão e seu histórico")
    for campo, valor in preparar(db, entidade, dados, obj.coligada_id, obj).items():
        setattr(obj, campo, valor)
    service.evento(db, entidade, obj, usuario_id, "ALTERAR", obj.estado, "Cadastro alterado antes da decisão")
    return obj


def saida(db: Session, entidade: str, obj, detalhe: bool = True):
    if entidade in service.MODELOS:
        dados = service.saida(db, entidade, obj, detalhe)
    else:
        dados = {c.name: getattr(obj, c.name) for c in obj.__table__.columns}
        if getattr(obj, "tratamento_id", None):
            t = service.obter(db, "tratamentos", obj.tratamento_id, obj.coligada_id)
            dados["processo_tratamento"] = t.processo_tratamento
            dados["area_responsavel"] = t.area_responsavel
        if detalhe:
            evs = db.scalars(select(EventoPrivacidade).where(
                EventoPrivacidade.coligada_id == obj.coligada_id, EventoPrivacidade.entidade == entidade,
                EventoPrivacidade.entidade_id == obj.id).order_by(EventoPrivacidade.id))
            dados["historico"] = [{c.name: getattr(e, c.name) for c in e.__table__.columns} for e in evs]
    hoje = date.today()
    if entidade == "operadores":
        dados["dpa_vencido"] = bool(obj.dpa_vigencia_fim and obj.dpa_vigencia_fim < hoje)
    elif entidade == "terceiros":
        dados["vencido"] = bool(obj.validade and obj.validade < hoje)
        dados["perguntas"] = {k: p[0] for k, p in PERGUNTAS.items()}
    elif entidade == "incidentes":
        dados["prazo_comunicacao_anpd"] = dias_uteis(obj.data_ciencia, 3)
    elif entidade == "retencao" and detalhe:
        dados["execucoes"] = [{c.name: getattr(e, c.name) for c in e.__table__.columns} for e in db.scalars(
            select(ExecucaoRetencao).where(ExecucaoRetencao.regra_id == obj.id).order_by(ExecucaoRetencao.id.desc())
            .limit(50))]
    if detalhe and entidade in COM_EVIDENCIAS:
        dados["evidencias"] = [{"id": e.id, "evento": e.evento, "nome": e.nome, "mime": e.mime, "tamanho": e.tamanho,
                                "sha256": e.sha256, "responsavel_id": e.responsavel_id, "data": e.data}
                               for e in db.scalars(select(Evidencia).where(
                                   Evidencia.coligada_id == obj.coligada_id, Evidencia.entidade == entidade,
                                   Evidencia.entidade_id == obj.id).order_by(Evidencia.id))]
    return dados


def dias_uteis(inicio: date, quantidade: int) -> date:
    """Prazo em dias úteis (sem sábado, domingo e feriado nacional), contado a partir do dia seguinte."""
    from app.common import feriados_nacionais
    d, contados = inicio, 0
    while contados < quantidade:
        d += timedelta(days=1)
        if d.weekday() < 5 and d not in feriados_nacionais(d.year):
            contados += 1
    return d


# ---- evidências ----------------------------------------------------------------------------------------

def adicionar_evidencia(db: Session, entidade: str, obj, usuario_id: int, nome: str, conteudo: bytes, evento: str):
    if not conteudo or len(conteudo) > LIMITE_ARQUIVO:
        raise RegraNegocio("Arquivo deve conter entre 1 byte e 10 MB")
    nome = (nome or "").strip()
    if not nome or len(nome) > 180 or re.search(r'[\\/\x00-\x1f]', nome) or nome in (".", ".."):
        raise RegraNegocio("Nome de arquivo inválido")
    ext = "." + nome.rsplit(".", 1)[-1].lower()
    if ext not in EXTENSOES:
        raise RegraNegocio("Formato não permitido: use PDF, texto, XML, imagem, DOCX ou XLSX")
    evento = (evento or "").strip()
    if len(evento) < 3 or len(evento) > 160:
        raise RegraNegocio("Descreva o evento da evidência com 3 a 160 caracteres")
    digest = sha256(conteudo).hexdigest()
    ev = Evidencia(coligada_id=obj.coligada_id, entidade=entidade, entidade_id=obj.id, evento=evento, nome=nome,
                   mime=EXTENSOES[ext], tamanho=len(conteudo), sha256=digest, conteudo=conteudo,
                   responsavel_id=usuario_id, data=service.agora())
    db.add(ev)
    service.evento(db, entidade, obj, usuario_id, "EVIDENCIA", obj.estado, evento, f"{nome} · SHA-256 {digest}")
    return ev


def conteudo_evidencia(db: Session, entidade: str, obj, evidencia_id: int) -> Evidencia:
    ev = db.get(Evidencia, evidencia_id)
    if ev is None or ev.entidade != entidade or ev.entidade_id != obj.id or ev.coligada_id != obj.coligada_id:
        raise HTTPException(404, "Evidência não encontrada")
    if ev.conteudo is None or sha256(ev.conteudo).hexdigest() != ev.sha256 or len(ev.conteudo) != ev.tamanho:
        raise RegraNegocio("Falha de integridade: o arquivo não corresponde ao hash registrado")
    return ev


# ---- 0409 bases legais ------------------------------------------------------------------------------------

def transicao_base(db, obj, acao, dados, usuario_id):
    service.conferir_versao(obj, dados.versao)
    anterior = obj.estado
    if acao == "enviar":
        if obj.estado != "RASCUNHO":
            raise RegraNegocio("Somente base em rascunho pode ser enviada à validação")
        if not obj.campos:
            raise RegraNegocio("Relacione os campos pessoais cobertos pela base legal antes de enviar")
        obj.estado = "EM_VALIDACAO"
    elif acao in ("validar", "devolver"):
        if obj.estado != "EM_VALIDACAO":
            raise RegraNegocio("A base legal não está em validação")
        if usuario_id == obj.criado_por:
            raise RegraNegocio("A validação deve ser feita por outra pessoa, diferente de quem registrou a base")
        if obj.responsavel_validacao_id and obj.responsavel_validacao_id != usuario_id:
            raise RegraNegocio("Somente o responsável designado pode validar esta base legal")
        if acao == "validar":
            obj.estado, obj.validado_por, obj.validado_em = "VALIDADO", usuario_id, service.agora()
            obj.parecer_validacao = dados.motivo
        else:
            obj.estado = "RASCUNHO"
    elif acao == "revogar":
        if obj.estado != "VALIDADO":
            raise RegraNegocio("Somente base validada pode ser revogada")
        obj.estado = "REVOGADO"
    service.evento(db, "bases", obj, usuario_id, acao.upper(), anterior, dados.motivo, dados.evidencia)
    return obj


# ---- 0410 operadores ----------------------------------------------------------------------------------------

def transicao_operador(db, obj, acao, dados, usuario_id):
    service.conferir_versao(obj, dados.versao)
    anterior = obj.estado
    if acao == "ativar":
        if obj.estado not in ("RASCUNHO", "SUSPENSO"):
            raise RegraNegocio("Somente operador em rascunho ou suspenso pode ser ativado")
        if not obj.contrato_dpa.strip() and not obj.documento_id:
            raise RegraNegocio("Ativação exige o contrato de tratamento de dados (DPA) registrado")
        if not obj.dpa_vigencia_fim or obj.dpa_vigencia_fim < date.today():
            raise RegraNegocio("O DPA precisa estar vigente para ativar o operador")
        if len(obj.medidas_seguranca.strip()) < 5:
            raise RegraNegocio("Registre as medidas de segurança exigidas do operador")
        pendentes = [s["nome"] for s in obj.suboperadores if not s.get("autorizado")]
        if pendentes:
            raise RegraNegocio(f"Suboperadores sem autorização do controlador: {', '.join(pendentes)}")
        if obj.transferencia_internacional and not obj.mecanismo_transferencia:
            raise RegraNegocio("Transferência internacional exige mecanismo do art. 33")
        if not obj.tratamentos:
            raise RegraNegocio("Relacione ao menos um tratamento executado pelo operador")
        obj.estado = "ATIVO"
    elif acao == "suspender":
        if obj.estado != "ATIVO":
            raise RegraNegocio("Somente operador ativo pode ser suspenso")
        obj.estado = "SUSPENSO"
    else:
        if obj.estado not in ("ATIVO", "SUSPENSO"):
            raise RegraNegocio("Somente operador ativo ou suspenso pode ser encerrado")
        obj.estado = "ENCERRADO"
    service.evento(db, "operadores", obj, usuario_id, acao.upper(), anterior, dados.motivo, dados.evidencia)
    return obj


# ---- 0412 regras de retenção ----------------------------------------------------------------------------------

def transicao_regra(db, obj, acao, dados, usuario_id):
    service.conferir_versao(obj, dados.versao)
    anterior = obj.estado
    if acao == "ativar":
        if obj.estado not in ("RASCUNHO", "INATIVA"):
            raise RegraNegocio("Somente regra em rascunho ou inativa pode ser ativada")
        if obj.acao_expirado == "ANONIMIZAR" and not obj.campos:
            raise RegraNegocio("Informe os campos a anonimizar antes de ativar a regra")
        obj.estado = "ATIVA"
    else:
        if obj.estado != "ATIVA":
            raise RegraNegocio("Somente regra ativa pode ser inativada")
        obj.estado = "INATIVA"
    service.evento(db, "retencao", obj, usuario_id, acao.upper(), anterior, dados.motivo, dados.evidencia)
    return obj


# ---- 0413 RIPD ------------------------------------------------------------------------------------------------

def transicao_ripd(db, obj, acao, dados, usuario_id):
    service.conferir_versao(obj, dados.versao)
    anterior = obj.estado
    if acao == "enviar":
        if obj.estado != "RASCUNHO":
            raise RegraNegocio("Somente RIPD em rascunho pode ser enviado ao encarregado")
        if not obj.riscos:
            raise RegraNegocio("Identifique ao menos um risco antes de enviar o RIPD")
        sem_medida = [r["risco"] for r in obj.riscos
                      if r["nivel"] in ("ALTO", "CRITICO") and (not r.get("medida") or not r.get("prazo"))]
        if sem_medida:
            raise RegraNegocio(f"Riscos altos ou críticos exigem medida e prazo: {'; '.join(sem_medida)}")
        obj.estado = "EM_PARECER"
    elif acao == "parecer":
        if obj.estado != "EM_PARECER":
            raise RegraNegocio("O RIPD não está aguardando parecer do encarregado")
        if usuario_id == obj.criado_por:
            raise RegraNegocio("O parecer deve ser do encarregado, diferente de quem elaborou o RIPD")
        if obj.encarregado_id and obj.encarregado_id != usuario_id:
            raise RegraNegocio("Somente o encarregado designado pode emitir o parecer")
        obj.parecer_encarregado, obj.parecer_em, obj.encarregado_id = dados.motivo, service.agora(), usuario_id
        obj.estado = "AGUARDANDO_APROVACAO"
    elif acao in ("aprovar", "reprovar"):
        if obj.estado != "AGUARDANDO_APROVACAO":
            raise RegraNegocio("Aprovação exige parecer do encarregado registrado")
        if usuario_id == obj.criado_por:
            raise RegraNegocio("A aprovação deve ser feita por outra pessoa, diferente de quem elaborou o RIPD")
        obj.decisao = dados.motivo
        if acao == "aprovar":
            residual = max((r["nivel_residual"] for r in obj.riscos), key=lambda n: ORDEM_NIVEL[n])
            obj.estado, obj.aprovado_por, obj.aprovado_em = "APROVADO", usuario_id, service.agora()
            obj.nivel_residual = residual
            t = service.obter(db, "tratamentos", obj.tratamento_id, obj.coligada_id)
            antes = t.classificacao_risco
            t.classificacao_risco, t.data_revisao = residual, date.today()
            service.evento(db, "tratamentos", t, usuario_id, "RIPD_APROVADO", t.estado,
                           f"Risco {antes} → {residual} pelo RIPD #{obj.id}")
        else:
            obj.estado = "RASCUNHO"
    elif acao == "revisar":
        if obj.estado != "APROVADO":
            raise RegraNegocio("Somente RIPD aprovado pode ser reaberto para revisão")
        obj.estado, obj.parecer_encarregado, obj.parecer_em = "RASCUNHO", None, None
    service.evento(db, "ripds", obj, usuario_id, acao.upper(), anterior, dados.motivo, dados.evidencia)
    return obj


# ---- 0414 auditoria de compliance ----------------------------------------------------------------------------

def _teste(obj, teste_id):
    itens = [dict(t) for t in obj.testes]
    t = next((t for t in itens if t["id"] == teste_id), None)
    if t is None:
        raise HTTPException(404, "Teste não encontrado")
    return itens, t


def registrar_teste(db, obj, teste_id, dados, usuario_id):
    service.conferir_versao(obj, dados.versao)
    if obj.estado != "EM_EXECUCAO":
        raise RegraNegocio("Resultados de teste só são registrados com a auditoria em execução")
    itens, t = _teste(obj, teste_id)
    if dados.resultado == "EFETIVO" and not dados.evidencia.strip():
        raise RegraNegocio("Controle efetivo exige referência da evidência do teste")
    if dados.resultado == "DEFICIENTE" and (len(dados.achado.strip()) < 5 or len(dados.plano_remediacao.strip()) < 5
                                            or not dados.prazo):
        raise RegraNegocio("Controle deficiente exige achado, plano de remediação e prazo")
    t.update(resultado=dados.resultado, data_teste=dados.data_teste.isoformat(), achado=dados.achado,
             evidencia=dados.evidencia, plano_remediacao=dados.plano_remediacao,
             prazo=dados.prazo.isoformat() if dados.prazo else None, remediado=False, evidencia_remediacao="",
             testado_por=usuario_id)
    obj.testes = itens
    service.evento(db, "auditorias", obj, usuario_id, "TESTE", obj.estado,
                   f"{t['controle']}: {dados.resultado}", dados.evidencia)
    return obj


def remediar_teste(db, obj, teste_id, dados, usuario_id):
    service.conferir_versao(obj, dados.versao)
    if obj.estado not in ("EM_EXECUCAO", "EM_REMEDIACAO"):
        raise RegraNegocio("Remediação exige auditoria em execução ou em remediação")
    itens, t = _teste(obj, teste_id)
    if t["resultado"] != "DEFICIENTE" or t["remediado"]:
        raise RegraNegocio("Somente deficiência pendente pode ser remediada")
    if not dados.evidencia:
        raise RegraNegocio("Remediação exige evidência")
    t.update(remediado=True, evidencia_remediacao=dados.evidencia, remediacao=dados.motivo,
             remediado_em=service.agora().isoformat(), remediado_por=usuario_id)
    obj.testes = itens
    service.evento(db, "auditorias", obj, usuario_id, "REMEDIAR", obj.estado, dados.motivo, dados.evidencia)
    return obj


def transicao_auditoria(db, obj, acao, dados, usuario_id):
    service.conferir_versao(obj, dados.versao)
    anterior = obj.estado
    pendentes = [t for t in obj.testes if t["resultado"] == "PENDENTE"]
    deficiencias = [t for t in obj.testes if t["resultado"] == "DEFICIENTE"]
    abertas = [t for t in deficiencias if not t["remediado"]]
    if acao == "iniciar":
        if obj.estado != "PLANEJADA":
            raise RegraNegocio("Somente auditoria planejada pode ser iniciada")
        if not obj.testes:
            raise RegraNegocio("Planeje ao menos um teste de controle antes de iniciar")
        obj.estado = "EM_EXECUCAO"
    elif acao == "remediacao":
        if obj.estado != "EM_EXECUCAO":
            raise RegraNegocio("A auditoria não está em execução")
        if pendentes:
            raise RegraNegocio("Há testes pendentes de resultado")
        if not abertas:
            raise RegraNegocio("Não há deficiências pendentes de remediação; conclua a auditoria")
        obj.estado = "EM_REMEDIACAO"
    elif acao == "concluir":
        if obj.estado not in ("EM_EXECUCAO", "EM_REMEDIACAO"):
            raise RegraNegocio("Somente auditoria em execução ou remediação pode ser concluída")
        if pendentes:
            raise RegraNegocio("Há testes pendentes de resultado")
        if abertas:
            raise RegraNegocio("Há deficiências sem remediação com evidência")
        obj.estado, obj.parecer_final, obj.concluida_em = "CONCLUIDA", dados.motivo, service.agora()
        obj.resultado = "CONFORME_COM_RESSALVAS" if deficiencias else "CONFORME"
    elif acao == "cancelar":
        if obj.estado not in ("PLANEJADA", "EM_EXECUCAO"):
            raise RegraNegocio("Somente auditoria planejada ou em execução pode ser cancelada")
        obj.estado = "CANCELADA"
    service.evento(db, "auditorias", obj, usuario_id, acao.upper(), anterior, dados.motivo, dados.evidencia)
    return obj


# ---- 0415 due diligence ----------------------------------------------------------------------------------------

def registrar_ciencia(db, obj, dados, usuario_id):
    service.conferir_versao(obj, dados.versao)
    if obj.estado not in ("RASCUNHO", "EM_ANALISE"):
        raise RegraNegocio("Ciência só é registrada antes da decisão")
    obj.ciencia_nome, obj.ciencia_evidencia, obj.ciencia_em = dados.nome, dados.evidencia, service.agora()
    service.evento(db, "terceiros", obj, usuario_id, "CIENCIA", obj.estado,
                   f"Ciência da política anticorrupção por {dados.nome}", dados.evidencia)
    return obj


def transicao_terceiro(db, obj, acao, dados, usuario_id):
    service.conferir_versao(obj, dados.versao)
    anterior = obj.estado
    if acao == "enviar":
        if obj.estado != "RASCUNHO":
            raise RegraNegocio("Somente due diligence em rascunho pode ser enviada à análise")
        faltando = [PERGUNTAS[k][0] for k in PERGUNTAS if obj.declaracoes.get(k) is None]
        if faltando:
            raise RegraNegocio(f"Responda todo o questionário ({len(faltando)} pergunta(s) sem resposta)")
        consultadas = {x["lista"] for x in obj.listas_restricao}
        if not set(LISTAS_OBRIGATORIAS) <= consultadas:
            raise RegraNegocio("Consulte as listas CEIS e CNEP antes de enviar à análise")
        obj.estado = "EM_ANALISE"
    elif acao in ("aprovar", "reprovar"):
        if obj.estado != "EM_ANALISE":
            raise RegraNegocio("A due diligence não está em análise")
        if usuario_id == obj.criado_por:
            raise RegraNegocio("A decisão deve ser de outra pessoa, diferente de quem conduziu a due diligence")
        if acao == "aprovar":
            impeditivas = [x["lista"] for x in obj.listas_restricao
                           if x["lista"] in LISTAS_OBRIGATORIAS and x["resultado"] == "CONSTA"]
            if impeditivas:
                raise RegraNegocio(f"Terceiro consta em lista de sanções ({', '.join(impeditivas)}): aprovação vedada")
            if not obj.ciencia_em:
                raise RegraNegocio("Registre a ciência do terceiro à política anticorrupção antes de aprovar")
            ressalvas = (getattr(dados, "ressalvas", "") or "").strip()
            if obj.risco_terceiro in ("ALTO", "CRITICO") and len(ressalvas) < 5:
                raise RegraNegocio("Risco alto ou crítico só pode ser aprovado com ressalvas registradas")
            obj.estado = "APROVADO_COM_RESSALVAS" if ressalvas else "APROVADO"
            obj.ressalvas = ressalvas or None
            meses = 24 if obj.risco_terceiro == "BAIXO" else 12
            hoje = date.today()
            ano, mes = divmod(hoje.month - 1 + meses, 12)
            obj.validade = date(hoje.year + ano, mes + 1, min(hoje.day, 28))
        else:
            obj.estado = "REPROVADO"
        obj.parecer, obj.decidido_por, obj.decidido_em = dados.motivo, usuario_id, service.agora()
    elif acao == "reavaliar":
        if obj.estado not in ("APROVADO", "APROVADO_COM_RESSALVAS", "REPROVADO"):
            raise RegraNegocio("Somente due diligence decidida pode ser reaberta para reavaliação")
        obj.estado, obj.ciencia_em, obj.ciencia_nome, obj.ciencia_evidencia = "RASCUNHO", None, None, None
    service.evento(db, "terceiros", obj, usuario_id, acao.upper(), anterior, dados.motivo, dados.evidencia)
    return obj
