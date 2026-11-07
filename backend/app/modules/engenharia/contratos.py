"""Cadastro comercial do contrato, documentação, ambientes com checklist e aptidão, e cadastros de apoio."""
import hashlib

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.common import RegraNegocio
from app.modules.cadastros.models import Parceiro
from app.modules.core.models import Usuario
from app.modules.engenharia import regras
from app.modules.engenharia.models import (
    AMB_APROVADO, AMB_CADASTRADO, AMB_PASSADO, AMB_REVISAO_COMERCIAL, AMB_VISTORIA_APROVADA, BANCADAS,
    CATEGORIAS_DOCUMENTO, AlteracaoProjeto, AmbienteEngenharia, ContratoEngenharia, DocumentoEngenharia,
    EletroAmbiente, ExecucaoAmbiente, ItemChecklist, Projetista, RespostaChecklist, SolicitacaoAmbiente, TipoEletro,
)

LIMITE_ARQUIVO = 15 * 1024 * 1024
LIMITE_VIDEO = 30 * 1024 * 1024
POR_CATEGORIA = 5
EXT_DOCUMENTO = {".pdf", ".jpg", ".jpeg", ".png", ".webp", ".heic", ".dwg", ".dxf"}
EXT_IMAGEM = {".jpg", ".jpeg", ".png", ".webp", ".heic"}
EXT_VIDEO = {".mp4", ".mov", ".m4v", ".webm", ".3gp"}


def extensao(nome: str) -> str:
    return ("." + nome.rsplit(".", 1)[1].lower()) if "." in (nome or "") else ""


# ---- contrato ------------------------------------------------------------------------------------------------------

def _validar_contrato(db: Session, ctx, dados: dict, contrato: ContratoEngenharia | None) -> None:
    cliente = db.get(Parceiro, dados.get("cliente_id") or (contrato.cliente_id if contrato else 0))
    if cliente is None:
        raise RegraNegocio("Informe o cliente (cadastro de clientes e fornecedores)")
    if "em_obra" in dados and dados["em_obra"] is None:
        raise RegraNegocio('Informe se o contrato está "Em obra" (Sim ou Não)')
    qtd = dados.get("quantidade_ambientes")
    if qtd is not None and not 0 <= qtd <= 200:
        raise RegraNegocio("Quantidade de ambientes deve estar entre 0 e 200")
    numero = (dados.get("numero_contrato") or "").strip()
    if numero:
        stmt = select(ContratoEngenharia.id).where(ContratoEngenharia.coligada_id == ctx.coligada.id,
                                                   ContratoEngenharia.numero_contrato == numero)
        if contrato:
            stmt = stmt.where(ContratoEngenharia.id != contrato.id)
        if db.scalar(stmt):
            raise RegraNegocio(f"Já existe contrato com o número {numero}")
    if dados.get("projetista_id"):
        pj = db.get(Projetista, dados["projetista_id"])
        if pj is None or pj.coligada_id != ctx.coligada.id or not pj.ativo:
            raise RegraNegocio("Projetista inválido ou inativo")
    if dados.get("consultor_id"):
        u = db.get(Usuario, dados["consultor_id"])
        if u is None or not u.ativo:
            raise RegraNegocio("Consultor inválido ou inativo")


def criar_contrato(db: Session, ctx, dados: dict) -> ContratoEngenharia:
    _validar_contrato(db, ctx, dados, None)
    if dados.get("em_obra") is None:
        raise RegraNegocio('Informe se o contrato está "Em obra" (Sim ou Não)')
    # o consultor fica preso ao próprio usuário; a gerência pode escolher outro consultor
    consultor = dados.pop("consultor_id", None)
    if not consultor or not ctx.pode("ENG_EXCECOES", "aprovar"):
        consultor = ctx.usuario.id
    dados["numero_contrato"] = (dados.get("numero_contrato") or "").strip() or None
    c = ContratoEngenharia(coligada_id=ctx.coligada.id, consultor_id=consultor, criado_por_id=ctx.usuario.id,
                           numero_cadastro=regras.proximo_numero(db, ContratoEngenharia, "ENG", "numero_cadastro",
                                                                 ctx.coligada.id), **dados)
    db.add(c)
    db.flush()
    regras.evento(db, c.id, ctx, "CONTRATO", c.id, "CRIADO", f"Cadastro {c.numero_cadastro}")
    from app.modules.integracoes import fluxos
    fluxos.f02_caso_engenharia(db, c)
    return c


def atualizar_contrato(db: Session, ctx, c: ContratoEngenharia, dados: dict, versao: int) -> ContratoEngenharia:
    regras.conferir_versao(c, versao)
    if c.situacao_pasta == "REALIZADA":
        raise RegraNegocio("Pasta passada: alterações seguem pelo registro de alterações de projeto")
    if "consultor_id" in dados and dados["consultor_id"] != c.consultor_id and not ctx.pode("ENG_EXCECOES", "aprovar"):
        raise RegraNegocio("Só a gerência troca o consultor do contrato")
    _validar_contrato(db, ctx, {**dados, "cliente_id": dados.get("cliente_id", c.cliente_id)}, c)
    if "em_obra" in dados and dados["em_obra"] != c.em_obra and any(
            a.solicitacao_ativa_id or a.vistoria_aprovada_em or a.medicao_aprovada_em for a in c.ambientes):
        raise RegraNegocio('"Em obra" não muda depois de visitas agendadas ou aprovadas (o checklist depende dele)')
    if "numero_contrato" in dados:
        dados["numero_contrato"] = (dados["numero_contrato"] or "").strip() or None
    mudou = [k for k, v in dados.items() if getattr(c, k) != v]
    for k, v in dados.items():
        setattr(c, k, v)
    c.atualizado_por_id = ctx.usuario.id
    db.flush()
    if mudou:
        regras.evento(db, c.id, ctx, "CONTRATO", c.id, "ALTERADO", ", ".join(mudou))
    return c


# ---- documentação ----------------------------------------------------------------------------------------------------

def completude(db: Session, c: ContratoEngenharia) -> dict:
    """prontoMedicao: os documentos exigidos para pedir visita existem; completo: as sete categorias atendidas.
    Presença do arquivo não é validação de conteúdo (essa fica no próprio documento)."""
    cfg = regras.configuracao(db, c.coligada_id)
    presentes = set(db.scalars(select(DocumentoEngenharia.categoria).where(
        DocumentoEngenharia.contrato_id == c.id, DocumentoEngenharia.validacao != "REJEITADO")))
    if c.espessura_bancada:
        presentes.add(BANCADAS)  # espessura informada substitui o detalhamento anexado
    exigidos = [x for x in cfg.documentos_visita.split(",") if x]
    faltam_visita = [CATEGORIAS_DOCUMENTO[x] for x in exigidos if x not in presentes]
    faltam = [nome for cat, nome in CATEGORIAS_DOCUMENTO.items() if cat not in presentes]
    return {"pronto_medicao": not faltam_visita, "completo": not faltam, "faltam_para_visita": faltam_visita,
            "faltam": faltam, "presentes": sorted(presentes)}


def anexar(db: Session, ctx, c: ContratoEngenharia, categoria: str, nome: str, tipo: str, conteudo: bytes
           ) -> DocumentoEngenharia:
    if categoria not in CATEGORIAS_DOCUMENTO:
        raise RegraNegocio("Categoria de documento inválida")
    if extensao(nome) not in EXT_DOCUMENTO:
        raise RegraNegocio("Formato não aceito: envie PDF, imagem, DWG ou DXF")
    if not conteudo:
        raise RegraNegocio("Arquivo vazio")
    if len(conteudo) > LIMITE_ARQUIVO:
        raise RegraNegocio("Arquivo acima de 15 MB")
    n = db.scalar(select(func.count(DocumentoEngenharia.id)).where(DocumentoEngenharia.contrato_id == c.id,
                                                                  DocumentoEngenharia.categoria == categoria))
    if n >= POR_CATEGORIA:
        raise RegraNegocio(f"Limite de {POR_CATEGORIA} arquivos por categoria")
    d = DocumentoEngenharia(contrato_id=c.id, categoria=categoria, nome=nome[:200], tipo=(tipo or "")[:80],
                            tamanho=len(conteudo), sha256=hashlib.sha256(conteudo).hexdigest(), conteudo=conteudo,
                            enviado_por_id=ctx.usuario.id, enviado_em=regras.agora())
    db.add(d)
    db.flush()
    regras.evento(db, c.id, ctx, "DOCUMENTO", d.id, "ANEXADO", f"{CATEGORIAS_DOCUMENTO[categoria]}: {d.nome}")
    return d


def excluir_documento(db: Session, ctx, d: DocumentoEngenharia) -> None:
    c = db.get(ContratoEngenharia, d.contrato_id)
    if d.validacao == "VALIDADO":
        raise RegraNegocio("Documento validado não é excluído; anexe a nova versão e peça nova validação")
    if c.situacao_pasta == "REALIZADA":
        raise RegraNegocio("Pasta passada: a documentação fica preservada")
    regras.evento(db, c.id, ctx, "DOCUMENTO", d.id, "EXCLUIDO", f"{CATEGORIAS_DOCUMENTO[d.categoria]}: {d.nome}")
    db.delete(d)
    db.flush()


def validar_documento(db: Session, ctx, d: DocumentoEngenharia, aprovado: bool, observacao: str | None) -> DocumentoEngenharia:
    if not aprovado and not (observacao or "").strip():
        raise RegraNegocio("Informe o motivo da rejeição")
    d.validacao = "VALIDADO" if aprovado else "REJEITADO"
    d.validado_por_id, d.validado_em, d.observacao_validacao = ctx.usuario.id, regras.agora(), observacao
    regras.evento(db, d.contrato_id, ctx, "DOCUMENTO", d.id, d.validacao, f"{d.nome}: {observacao or ''}")
    db.flush()
    return d


# ---- ambientes, checklist e aptidão -----------------------------------------------------------------------------------

def itens_checklist(db: Session, c: ContratoEngenharia) -> list[ItemChecklist]:
    contexto = "EM_OBRA" if c.em_obra else "SEM_OBRA"
    return list(db.scalars(select(ItemChecklist).where(ItemChecklist.coligada_id == c.coligada_id,
                                                       ItemChecklist.contexto == contexto, ItemChecklist.ativo.is_(True))
                           .order_by(ItemChecklist.ordem, ItemChecklist.id)))


def recalcular_aptidao(db: Session, c: ContratoEngenharia, a: AmbienteEngenharia) -> None:
    """Sim: sem impedimento; Não: impedimento (não apto); em branco: não impede (o checklist comercial é opcional)."""
    itens = {i.id: i for i in itens_checklist(db, c)}
    impedimentos = [itens[r.item_id].descricao for r in a.respostas if r.item_id in itens and r.resposta == "NAO"]
    a.impedimentos = "\n".join(impedimentos) or None
    a.apto = not impedimentos and not a.precisa_revisao


def _protegido(a: AmbienteEngenharia) -> str | None:
    if a.passado_em:
        return "já foi passado"
    if a.solicitacao_ativa_id:
        return "tem visita ativa"
    if a.medicao_aprovada_em:
        return "tem medição aprovada"
    if a.vistoria_aprovada_em:
        return "tem vistoria aprovada"
    return None


def _tem_historico(db: Session, a: AmbienteEngenharia) -> bool:
    return bool(db.scalar(select(SolicitacaoAmbiente.id).where(SolicitacaoAmbiente.ambiente_id == a.id).limit(1))
                or db.scalar(select(ExecucaoAmbiente.id).where(ExecucaoAmbiente.ambiente_id == a.id).limit(1))
                or db.scalar(select(AlteracaoProjeto.id).where(AlteracaoProjeto.ambiente_id == a.id).limit(1)))


def salvar_ambientes(db: Session, ctx, c: ContratoEngenharia, ambientes: list, versao: int) -> ContratoEngenharia:
    """Grava a lista de ambientes do contrato. Ambiente protegido só aceita valor, previsão e observação; ambiente com
    histórico técnico não é apagado ao sair da lista."""
    regras.conferir_versao(c, versao)
    validos_itens = {i.id for i in itens_checklist(db, c)}
    eletros_validos = {t.id for t in db.scalars(select(TipoEletro).where(TipoEletro.coligada_id == c.coligada_id))}
    atuais = {a.id: a for a in c.ambientes}
    vistos: set[int] = set()
    nomes: set[str] = set()
    for ordem, dados in enumerate(ambientes, start=1):
        nome = (dados.nome or "").strip()
        if not nome:
            raise RegraNegocio(f"Ambiente {ordem}: informe o nome")
        if nome.lower() in nomes:
            raise RegraNegocio(f"Ambiente repetido no contrato: {nome}")
        nomes.add(nome.lower())
        a = atuais.get(dados.id) if dados.id else None
        if dados.id and a is None:
            raise RegraNegocio(f"Ambiente {dados.id} não pertence a este contrato")
        if a is None:
            a = AmbienteEngenharia(contrato_id=c.id, situacao=AMB_CADASTRADO)
            c.ambientes.append(a)
        else:
            vistos.add(a.id)
        motivo = _protegido(a) if a.id else None
        respostas = {r.item_id: r for r in dados.respostas}
        if motivo:
            alterou_estrutura = (nome != a.nome or {r.item_id: (r.resposta, r.observacao) for r in a.respostas} !=
                                 {k: (v.resposta, v.observacao) for k, v in respostas.items()})
            if alterou_estrutura:
                raise RegraNegocio(f"{a.nome} {motivo}: só valor, previsão e observações podem mudar")
        for k in ("valor", "previsao", "observacao", "reaproveitamento"):
            setattr(a, k, getattr(dados, k))
        a.nome, a.ordem = nome, ordem
        if not motivo:
            for r in respostas.values():
                if r.item_id not in validos_itens:
                    raise RegraNegocio("Item de checklist inválido para este contrato")
            atuais_resp = {r.item_id: r for r in a.respostas}  # atualiza no lugar (item é único por ambiente)
            for item_id, r in respostas.items():
                if item_id in atuais_resp:
                    atuais_resp[item_id].resposta, atuais_resp[item_id].observacao = r.resposta or None, r.observacao
                else:
                    a.respostas.append(RespostaChecklist(item_id=item_id, resposta=r.resposta or None,
                                                         observacao=r.observacao))
            for item_id, r in atuais_resp.items():
                if item_id not in respostas:
                    a.respostas.remove(r)
            for e in dados.eletros:
                if e.tipo_eletro_id not in eletros_validos:
                    raise RegraNegocio("Tipo de eletrodoméstico inválido")
            a.eletros = [EletroAmbiente(tipo_eletro_id=e.tipo_eletro_id, modelo=e.modelo) for e in dados.eletros]
        a.alterado_por_id, a.alterado_em = ctx.usuario.id, regras.agora()
        recalcular_aptidao(db, c, a)
    for aid, a in atuais.items():
        if aid in vistos:
            continue
        if _protegido(a) or _tem_historico(db, a):
            raise RegraNegocio(f"{a.nome} tem histórico técnico e não pode ser removido")
        c.ambientes.remove(a)
    c.atualizado_por_id = ctx.usuario.id
    flag_modified(c, "atualizado_por_id")  # gravar ambientes conta como alteração do contrato (versão sobe)
    db.flush()
    regras.evento(db, c.id, ctx, "AMBIENTES", None, "SALVOS", f"{len(c.ambientes)} ambiente(s)")
    return c


def registrar_revisao(db: Session, ctx, c: ContratoEngenharia, a: AmbienteEngenharia, descricao: str) -> AmbienteEngenharia:
    """Não conformidade devolve o ambiente ao comercial; a revisão registrada libera nova solicitação."""
    if not a.precisa_revisao:
        raise RegraNegocio(f"{a.nome} não está em revisão comercial")
    if len((descricao or "").strip()) < 10:
        raise RegraNegocio("Descreva a revisão feita (mínimo 10 caracteres)")
    a.precisa_revisao = False
    a.situacao = AMB_VISTORIA_APROVADA if a.vistoria_aprovada_em else AMB_CADASTRADO
    recalcular_aptidao(db, c, a)
    regras.evento(db, c.id, ctx, "AMBIENTE", a.id, "REVISAO_COMERCIAL", f"{a.nome}: {descricao}")
    db.flush()
    return a


def situacao_contrato(db: Session, c: ContratoEngenharia) -> dict:
    total = len(c.ambientes)
    aprovados = [a for a in c.ambientes if a.situacao in (AMB_APROVADO, AMB_PASSADO)]
    return {"ambientes": total, "contratados": c.quantidade_ambientes, "aprovados": len(aprovados),
            "passados": sum(1 for a in c.ambientes if a.situacao == AMB_PASSADO),
            "em_revisao": sum(1 for a in c.ambientes if a.situacao == AMB_REVISAO_COMERCIAL),
            "nao_aptos": sum(1 for a in c.ambientes if not a.apto),
            "todos_aprovados": bool(total) and len(aprovados) == total
            and (c.quantidade_ambientes is None or total >= c.quantidade_ambientes)}


def atualizar_liberacao_integral(db: Session, ctx, c: ContratoEngenharia) -> None:
    """Todos os ambientes aprovados liberam as próximas etapas; reabrir um ambiente desfaz a liberação integral."""
    s = situacao_contrato(db, c)
    if s["todos_aprovados"] and c.liberacao_etapas != "INTEGRAL":
        c.liberacao_etapas, c.liberacao_em = "INTEGRAL", regras.agora()
        regras.evento(db, c.id, ctx, "CONTRATO", c.id, "ETAPAS_LIBERADAS", "Todos os ambientes aprovados")
        regras.avisar(db, [c.consultor_id], f"{c.numero_cadastro}: todos os ambientes aprovados",
                      "As próximas etapas estão liberadas: a passagem de pasta já pode ser agendada.")
    elif not s["todos_aprovados"] and c.liberacao_etapas == "INTEGRAL":
        c.liberacao_etapas, c.liberacao_em = None, None


# ---- cadastros de apoio -------------------------------------------------------------------------------------------------

def salvar_projetista(db: Session, ctx, dados: dict, pj: Projetista | None = None) -> Projetista:
    if pj is not None and not ctx.pode("ENG_CADASTROS", "alterar"):
        raise RegraNegocio("Alterar projetista é da gerência")
    if len((dados.get("nome") or "").strip()) < 3:
        raise RegraNegocio("Informe o nome do projetista")
    if pj is None:
        pj = Projetista(coligada_id=ctx.coligada.id)
        db.add(pj)
    for k, v in dados.items():
        setattr(pj, k, v)
    db.flush()
    return pj

