"""Retenção e anonimização (ERP-0412): simulação, execução e pseudonimização irreversível.

Escreve em cadastros/folha somente aqui, nos campos pessoais, com UPDATE direto (Core) para que o log genérico
de alterações não copie os valores originais; o histórico antigo desses campos também é mascarado.
O segredo (salt) do HMAC é aleatório por execução e descartado: não há como reverter o pseudônimo.
"""
import hmac
import json
import secrets
from datetime import date, timedelta
from hashlib import sha256

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.cadastros.mestres_models import ContatoParceiro, EnderecoParceiro
from app.modules.cadastros.models import Parceiro
from app.modules.core.models import Filial
from app.modules.financeiro.models import PENDENTES, Titulo
from app.modules.folha.models import Funcionario
from app.modules.movimentos.models import Movimento
from app.modules.seguranca.models import AuditoriaAlteracao
from . import service
from .models import ExecucaoRetencao

PREFIXO = "ANONIMIZADO-"
GUARDA_FISCAL_ANOS = 5
MARCA = "[ANONIMIZADO]"
JANELA_SIMULACAO = timedelta(days=7)


def _menos_meses(d: date, meses: int) -> date:
    ano, mes = divmod(d.year * 12 + d.month - 1 - meses, 12)
    dia = min(d.day, 28)
    return date(ano, mes + 1, dia)


def _ref(entidade: str, id: int, documento: str) -> str:
    return f"{entidade.title()} #{id} · documento ***{(documento or '')[-2:]}"


def candidatos(db: Session, regra) -> list[dict]:
    """Classifica os registros alcançados pela regra: ELEGIVEL ou BLOQUEADO (com o motivo)."""
    hoje = date.today()
    limite = _menos_meses(hoje, regra.prazo_meses)
    itens = []
    if regra.entidade == "PARCEIRO":
        pessoas = db.scalars(select(Parceiro).where(
            Parceiro.tipo_pessoa == "F", Parceiro.ativo.is_(False), ~Parceiro.nome.startswith(PREFIXO),
            or_(Parceiro.coligada_id == regra.coligada_id, Parceiro.coligada_id.is_(None)))
            .order_by(Parceiro.id).limit(1000))
        guarda_fiscal = _menos_meses(hoje, GUARDA_FISCAL_ANOS * 12)
        for p in pessoas:
            motivos = []
            if p.atualizado_em and p.atualizado_em.date() > limite:
                motivos.append(f"Prazo de guarda corre até {_mais_meses(p.atualizado_em.date(), regra.prazo_meses):%d/%m/%Y}")
            if db.scalar(select(Titulo.id).where(Titulo.parceiro_id == p.id, Titulo.status.in_(PENDENTES)).limit(1)):
                motivos.append("Há título financeiro em aberto")
            ultimo = db.scalar(select(func.max(Movimento.data_emissao)).where(Movimento.parceiro_id == p.id))
            if ultimo and ultimo > guarda_fiscal:
                motivos.append(f"Guarda fiscal de {GUARDA_FISCAL_ANOS} anos: movimento de {ultimo:%d/%m/%Y}")
            itens.append({"registro_id": p.id, "referencia": _ref("PARCEIRO", p.id, p.cpf_cnpj),
                          "resultado": "BLOQUEADO" if motivos else "ELEGIVEL", "motivo": "; ".join(motivos)})
    else:
        pessoas = db.scalars(select(Funcionario).join(Filial, Filial.id == Funcionario.filial_id).where(
            Filial.coligada_id == regra.coligada_id, Funcionario.situacao == "DEMITIDO",
            ~Funcionario.nome.startswith(PREFIXO)).order_by(Funcionario.id).limit(1000))
        for f in pessoas:
            motivo = ""
            if not f.data_demissao:
                motivo = "Desligamento sem data registrada"
            elif f.data_demissao > limite:
                motivo = f"Prazo de guarda corre até {_mais_meses(f.data_demissao, regra.prazo_meses):%d/%m/%Y}"
            itens.append({"registro_id": f.id, "referencia": _ref("FUNCIONARIO", f.id, f.cpf),
                          "resultado": "BLOQUEADO" if motivo else "ELEGIVEL", "motivo": motivo})
    return itens


def _mais_meses(d: date, meses: int) -> date:
    return _menos_meses(d, -meses)


def _mascarar_historico(db: Session, tabela: str, ids: list[int], campos: list[str]) -> None:
    if not ids or not campos:
        return
    filtro = (AuditoriaAlteracao.tabela == tabela, AuditoriaAlteracao.registro_id.in_([str(i) for i in ids]),
              AuditoriaAlteracao.campo.in_(campos))
    db.execute(update(AuditoriaAlteracao).where(*filtro, AuditoriaAlteracao.valor_anterior.is_not(None))
               .values(valor_anterior=MARCA).execution_options(synchronize_session=False))
    db.execute(update(AuditoriaAlteracao).where(*filtro, AuditoriaAlteracao.valor_novo.is_not(None))
               .values(valor_novo=MARCA).execution_options(synchronize_session=False))


def anonimizar_parceiro(db: Session, parceiro_id: int, campos: list[str], segredo: bytes) -> None:
    token = hmac.new(segredo, f"PARCEIRO:{parceiro_id}".encode(), sha256).hexdigest()[:16].upper()
    valores: dict = {}
    if "nome" in campos:
        valores["nome"] = PREFIXO + token
    if "nome_fantasia" in campos:
        valores["nome_fantasia"] = None
    if "cpf_cnpj" in campos:
        valores["cpf_cnpj"] = f"ANON{parceiro_id:010d}"  # único, nunca é um documento válido
        valores["inscricao_estadual"] = None
    if "contato" in campos:
        valores.update(email=None, telefone=None)
    if "endereco" in campos:
        valores.update(cep=None, logradouro=None, numero=None, complemento=None, bairro=None)
    if valores:
        db.execute(update(Parceiro).where(Parceiro.id == parceiro_id).values(**valores)
                   .execution_options(synchronize_session=False))
        _mascarar_historico(db, "parceiros", [parceiro_id], list(valores))
    if "contatos_adicionais" in campos:
        contatos = list(db.scalars(select(ContatoParceiro.id).where(ContatoParceiro.parceiro_id == parceiro_id)))
        enderecos = list(db.scalars(select(EnderecoParceiro.id).where(EnderecoParceiro.parceiro_id == parceiro_id)))
        if contatos:
            db.execute(update(ContatoParceiro).where(ContatoParceiro.id.in_(contatos)).values(
                nome="ANONIMIZADO", cargo=None, email=None, telefone=None).execution_options(synchronize_session=False))
            _mascarar_historico(db, "cad_contatos", contatos, ["nome", "cargo", "email", "telefone"])
        if enderecos:
            db.execute(update(EnderecoParceiro).where(EnderecoParceiro.id.in_(enderecos)).values(
                logradouro="ANONIMIZADO", descricao=None, cep=None, numero=None, complemento=None, bairro=None)
                .execution_options(synchronize_session=False))
            _mascarar_historico(db, "cad_enderecos", enderecos,
                                ["logradouro", "descricao", "cep", "numero", "complemento", "bairro"])


def anonimizar_funcionario(db: Session, funcionario_id: int, campos: list[str], segredo: bytes) -> None:
    token = hmac.new(segredo, f"FUNCIONARIO:{funcionario_id}".encode(), sha256).hexdigest()[:16].upper()
    valores: dict = {}
    if "nome" in campos:
        valores["nome"] = PREFIXO + token
    if "cpf" in campos:
        valores["cpf"] = f"AN{funcionario_id:09d}"
    if "pis" in campos:
        valores["pis"] = "00000000000"
    if "data_nascimento" in campos:  # generalização: mantém só o ano
        nascimento = db.scalar(select(Funcionario.data_nascimento).where(Funcionario.id == funcionario_id))
        valores["data_nascimento"] = date(nascimento.year, 1, 1)
    if "dados_bancarios" in campos:
        valores.update(banco=None, agencia=None, conta=None)
    if valores:
        db.execute(update(Funcionario).where(Funcionario.id == funcionario_id).values(**valores)
                   .execution_options(synchronize_session=False))
        _mascarar_historico(db, "funcionarios", [funcionario_id], list(valores))


def _registrar(db, regra, modo, itens, usuario_id, motivo="", simulacao_id=None) -> ExecucaoRetencao:
    log = json.dumps(itens, sort_keys=True, ensure_ascii=False)
    ex = ExecucaoRetencao(
        coligada_id=regra.coligada_id, regra_id=regra.id, modo=modo, simulacao_id=simulacao_id,
        candidatos=len(itens), elegiveis=sum(i["resultado"] in ("ELEGIVEL", "ANONIMIZADO") for i in itens),
        anonimizados=sum(i["resultado"] == "ANONIMIZADO" for i in itens),
        bloqueados=sum(i["resultado"] == "BLOQUEADO" for i in itens), itens=itens,
        hash_log=sha256(log.encode()).hexdigest(), motivo=motivo, executado_por=usuario_id, data=service.agora())
    db.add(ex)
    db.flush()
    return ex


def simular(db: Session, regra, dados, usuario_id: int) -> ExecucaoRetencao:
    service.conferir_versao(regra, dados.versao)
    if regra.estado != "ATIVA":
        raise RegraNegocio("A regra precisa estar ativa para simular")
    ex = _registrar(db, regra, "SIMULACAO", candidatos(db, regra), usuario_id, dados.motivo)
    service.evento(db, "retencao", regra, usuario_id, "SIMULAR", regra.estado,
                   f"Simulação #{ex.id}: {ex.elegiveis} elegível(is), {ex.bloqueados} bloqueado(s)")
    return ex


def executar(db: Session, regra, dados, usuario_id: int) -> ExecucaoRetencao:
    service.conferir_versao(regra, dados.versao)
    if regra.estado != "ATIVA":
        raise RegraNegocio("A regra precisa estar ativa para executar")
    if regra.acao_expirado != "ANONIMIZAR":
        raise RegraNegocio("Regra com ação REVISAR só admite simulação")
    if dados.confirmacao != "ANONIMIZAR":
        raise RegraNegocio("Digite ANONIMIZAR para confirmar a operação irreversível")
    sim = db.get(ExecucaoRetencao, dados.simulacao_id)
    if sim is None or sim.regra_id != regra.id or sim.modo != "SIMULACAO" or sim.coligada_id != regra.coligada_id:
        raise RegraNegocio("Informe uma simulação desta regra antes de executar")
    if sim.data < service.agora() - JANELA_SIMULACAO:
        raise RegraNegocio("A simulação tem mais de 7 dias; simule novamente antes de executar")
    simulados = {i["registro_id"] for i in sim.itens if i["resultado"] == "ELEGIVEL"}
    itens = candidatos(db, regra)
    segredo = secrets.token_bytes(32)
    funcao = anonimizar_parceiro if regra.entidade == "PARCEIRO" else anonimizar_funcionario
    for item in itens:
        if item["resultado"] != "ELEGIVEL":
            continue
        if item["registro_id"] not in simulados:
            item.update(resultado="NAO_SIMULADO", motivo="Tornou-se elegível após a simulação; simule novamente")
            continue
        funcao(db, item["registro_id"], regra.campos, segredo)
        item.update(resultado="ANONIMIZADO", motivo=regra.anonimizacao_tecnica)
    del segredo
    db.expire_all()
    ex = _registrar(db, regra, "EXECUCAO", itens, usuario_id, dados.motivo, sim.id)
    service.evento(db, "retencao", regra, usuario_id, "EXECUTAR", regra.estado,
                   f"Execução #{ex.id}: {ex.anonimizados} anonimizado(s); log SHA-256 {ex.hash_log}")
    return ex
