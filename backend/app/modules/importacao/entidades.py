"""O que o ERP sabe importar: colunas, validação, execução e reversão por entidade.

Cada entidade delega ao serviço de domínio (Financeiro, Contábil, Estoque, Segurança), nunca grava
direto na tabela de outro módulo — assim a carga passa pelas mesmas regras de uma digitação.
As regras críticas do briefing valem aqui: não importar senha em texto puro, não conceder administrador,
não reativar conta desativada e não recriar movimentação histórica como se fosse nova.
"""
import secrets
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, ZERO, q, so_alfanumerico
from app.modules.cadastros.models import GrupoEstoque, NaturezaFinanceira, Parceiro, Produto
from app.modules.cadastros.schemas import ParceiroIn, ProdutoIn
from app.modules.contabil import service as contabil
from app.modules.contabil.models import CentroCusto, PlanoConta
from app.modules.contabil.service import PartidaDados
from app.modules.core.models import Filial, Usuario
from app.modules.estoque import service as estoque
from app.modules.estoque.models import LocalEstoque
from app.modules.financeiro import service as financeiro
from app.modules.financeiro.models import ABERTO, Baixa, ContaBancaria, Titulo
from app.modules.financeiro.schemas import BaixaIn, TituloIn
from app.modules.folha.models import Cargo, Departamento, Funcionario
from app.modules.importacao.models import ABERTURA, HISTORICA, OPERACIONAL
from app.modules.seguranca import service as seg

MODOS_CADASTRO = (OPERACIONAL,)
MODOS_FINANCEIRO = (OPERACIONAL, ABERTURA, HISTORICA)


class LinhaInvalida(RegraNegocio):
    """Erro de uma linha: ela é rejeitada, as outras seguem.

    Herda de RegraNegocio para que, quando aparecer fora do laço de linhas (entidade ou modo inválido),
    a resposta já saia como 422 com a mensagem.
    """


@dataclass
class Coluna:
    nome: str
    obrigatoria: bool = False
    tipo: str = "texto"  # texto | numero | data | bool
    ajuda: str = ""


@dataclass
class Ctx:
    db: Session
    coligada_id: int
    filial_id: int | None
    usuario_id: int
    modo: str
    competencia: date | None = None
    sistema_id: int | None = None
    atualizar: bool = False


@dataclass
class Entidade:
    chave: str
    nome: str
    descricao: str
    colunas: list[Coluna]
    validar: Callable[[Ctx, dict], dict]
    executar: Callable[[Ctx, dict], tuple[int | None, str, str, Decimal | None]]
    chave_externa: Callable[[dict], str | None]
    reverter: Callable[[Ctx, int, dict], str] | None = None
    exige_filial: bool = False
    modos: tuple[str, ...] = field(default_factory=lambda: MODOS_CADASTRO)
    reverte_atualizacao: bool = False  # a reversão também devolve o que a carga atualizou (configurações)


# ---- conversões --------------------------------------------------------------------

def texto(linha: dict, campo: str, obrigatorio: bool = False, maximo: int | None = None) -> str | None:
    valor = linha.get(campo)
    valor = "" if valor is None else str(valor).strip()
    if not valor:
        if obrigatorio:
            raise LinhaInvalida(f"{campo}: obrigatório")
        return None
    return valor[:maximo] if maximo else valor


def numero(linha: dict, campo: str, obrigatorio: bool = False, minimo: Decimal | None = None) -> Decimal | None:
    valor = linha.get(campo)
    if valor is None or str(valor).strip() == "":
        if obrigatorio:
            raise LinhaInvalida(f"{campo}: obrigatório")
        return None
    bruto = str(valor).strip().replace("R$", "").replace(" ", "")
    if "," in bruto:  # 1.234,56 → 1234.56
        bruto = bruto.replace(".", "").replace(",", ".")
    try:
        convertido = Decimal(bruto)
    except InvalidOperation:
        raise LinhaInvalida(f"{campo}: número inválido '{valor}'")
    if minimo is not None and convertido < minimo:
        raise LinhaInvalida(f"{campo}: deve ser maior ou igual a {minimo}")
    return convertido


def data(linha: dict, campo: str, obrigatorio: bool = False) -> date | None:
    valor = linha.get(campo)
    if valor is None or str(valor).strip() == "":
        if obrigatorio:
            raise LinhaInvalida(f"{campo}: obrigatório")
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    bruto = str(valor).strip()[:10]
    for formato in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(bruto, formato).date()
        except ValueError:
            continue
    raise LinhaInvalida(f"{campo}: data inválida '{valor}' (use dd/mm/aaaa ou aaaa-mm-dd)")


def booleano(linha: dict, campo: str, padrao: bool = False) -> bool:
    valor = linha.get(campo)
    if valor is None or str(valor).strip() == "":
        return padrao
    return str(valor).strip().lower() in ("1", "s", "sim", "true", "x", "y", "yes", "v")


# ---- buscas por código -------------------------------------------------------------

def _filial(ctx: Ctx, codigo: str | None) -> int:
    if codigo:
        filial = ctx.db.scalar(select(Filial).where(Filial.coligada_id == ctx.coligada_id,
                                                    Filial.codigo == str(codigo)))
        if filial is None:
            raise LinhaInvalida(f"filial '{codigo}' não encontrada na coligada")
        return filial.id
    if ctx.filial_id is None:
        raise LinhaInvalida("informe a coluna filial ou selecione uma filial para a carga")
    return ctx.filial_id


def _por_codigo(ctx: Ctx, modelo, codigo: str | None, rotulo: str, por_coligada: bool = True) -> int | None:
    if not codigo:
        return None
    stmt = select(modelo).where(modelo.codigo == str(codigo))
    if por_coligada and hasattr(modelo, "coligada_id"):
        stmt = stmt.where((modelo.coligada_id.is_(None)) | (modelo.coligada_id == ctx.coligada_id))
    achado = ctx.db.scalars(stmt).first()
    if achado is None:
        raise LinhaInvalida(f"{rotulo} '{codigo}' não cadastrado")
    return achado.id


def _parceiro(ctx: Ctx, documento: str | None) -> int:
    doc = so_alfanumerico(documento or "")
    if not doc:
        raise LinhaInvalida("cpf_cnpj: obrigatório")
    parceiro = ctx.db.scalar(select(Parceiro).where(Parceiro.cpf_cnpj == doc))
    if parceiro is None:
        raise LinhaInvalida(f"cliente/fornecedor {doc} não cadastrado")
    return parceiro.id


# ---- usuários (ERP-0317) -----------------------------------------------------------

def _validar_usuario(ctx: Ctx, linha: dict) -> dict:
    email = texto(linha, "email", True, 160)
    if "@" not in (email or ""):
        raise LinhaInvalida("email: inválido")
    if texto(linha, "senha"):
        raise LinhaInvalida("senha: não é permitido importar senha; o usuário define a dele no primeiro acesso")
    if booleano(linha, "admin"):
        raise LinhaInvalida("admin: a importação não concede acesso de administrador")
    return {
        "nome": texto(linha, "nome", True, 120), "email": email.lower(),
        "identificador_externo": texto(linha, "identificador_externo", False, 80),
        "filial": texto(linha, "filial"), "departamento": texto(linha, "departamento"),
        "acesso_inicio": data(linha, "acesso_inicio"), "acesso_fim": data(linha, "acesso_fim"),
    }


def _executar_usuario(ctx: Ctx, dados: dict) -> tuple[int | None, str, str, Decimal | None]:
    existente = ctx.db.scalar(select(Usuario).where(Usuario.email == dados["email"]))
    if existente:
        if not existente.ativo:
            raise LinhaInvalida(f"usuário {dados['email']} está desativado: reativação exige decisão manual")
        if not ctx.atualizar:
            return existente.id, "USUARIO", "IGNORADA", None
        existente.nome = dados["nome"]
        return existente.id, "USUARIO", "ATUALIZADA", None
    usuario = Usuario(nome=dados["nome"], email=dados["email"], senha_hash="", ativo=True, admin=False,
                      acesso_inicio=dados["acesso_inicio"], acesso_fim=dados["acesso_fim"])
    ctx.db.add(usuario)
    ctx.db.flush()
    # senha aleatória descartada: o usuário troca no primeiro acesso (nunca importamos senha).
    # O formato garante maiúscula, minúscula, número e especial — o sorteio não pode esbarrar na política.
    senha_descartavel = f"Imp@{secrets.token_hex(10)}9A"
    seg.definir_senha(ctx.db, usuario, senha_descartavel, trocar_no_proximo_login=True)
    return usuario.id, "USUARIO", "CRIADA", None


def _reverter_usuario(ctx: Ctx, registro_id: int, dados: dict) -> str:
    usuario = ctx.db.get(Usuario, registro_id)
    if usuario is None:
        return "usuário já removido"
    usuario.ativo = False
    return f"usuário {usuario.email} desativado (histórico preservado)"


# ---- parceiros (ERP-0318) ----------------------------------------------------------

def _validar_parceiro(ctx: Ctx, linha: dict) -> dict:
    documento = so_alfanumerico(texto(linha, "cpf_cnpj", True) or "")
    tipo_pessoa = (texto(linha, "tipo_pessoa") or ("F" if len(documento) == 11 else "J")).upper()
    entrada = ParceiroIn(
        tipo_pessoa=tipo_pessoa, cpf_cnpj=documento, nome=texto(linha, "nome", True, 150),
        nome_fantasia=texto(linha, "nome_fantasia", False, 150), uf=texto(linha, "uf", True),
        cidade=texto(linha, "cidade", False, 80), email=texto(linha, "email", False, 160),
        telefone=texto(linha, "telefone", False, 30), cep=so_alfanumerico(texto(linha, "cep") or "") or None,
        logradouro=texto(linha, "logradouro", False, 150), numero=texto(linha, "numero", False, 20),
        bairro=texto(linha, "bairro", False, 80),
        inscricao_estadual=texto(linha, "inscricao_estadual", False, 20),
        eh_cliente=booleano(linha, "cliente", True), eh_fornecedor=booleano(linha, "fornecedor", False),
        limite_credito=numero(linha, "limite_credito", minimo=ZERO) or ZERO)
    return {"entrada": entrada, "codigo_externo": texto(linha, "codigo_externo", False, 80)}


def _executar_parceiro(ctx: Ctx, dados: dict) -> tuple[int | None, str, str, Decimal | None]:
    entrada: ParceiroIn = dados["entrada"]
    existente = ctx.db.scalar(select(Parceiro).where(Parceiro.cpf_cnpj == entrada.cpf_cnpj))
    if existente:
        if not ctx.atualizar:
            return existente.id, "PARCEIRO", "IGNORADA", None
        from app.modules.cadastros.governanca import aplicar_recebido
        conflitos = aplicar_recebido(ctx.db, "PARCEIRO", existente, entrada.model_dump(exclude={"coligada_id"}), "IMPORTACAO")
        dados["_conflitos"] = conflitos  # campos de cadastro homologado não sobrescritos: viram conflito para decisão
        return existente.id, "PARCEIRO", "ATUALIZADA", None
    parceiro = Parceiro(**entrada.model_dump())  # coligada_id vem do schema (vazio = compartilhado)
    ctx.db.add(parceiro)
    ctx.db.flush()
    return parceiro.id, "PARCEIRO", "CRIADA", None


def _reverter_parceiro(ctx: Ctx, registro_id: int, dados: dict) -> str:
    parceiro = ctx.db.get(Parceiro, registro_id)
    if parceiro is None:
        return "parceiro já removido"
    if ctx.db.scalar(select(Titulo.id).where(Titulo.parceiro_id == registro_id)):
        parceiro.ativo = False
        return f"parceiro {parceiro.nome} inativado (tem títulos; não pode ser excluído)"
    ctx.db.delete(parceiro)
    return f"parceiro {parceiro.nome} excluído"


# ---- produtos (ERP-0319) -----------------------------------------------------------

def _validar_produto(ctx: Ctx, linha: dict) -> dict:
    grupo_id = _por_codigo(ctx, GrupoEstoque, texto(linha, "grupo"), "grupo de estoque", por_coligada=False)
    entrada = ProdutoIn(
        codigo=texto(linha, "codigo", True, 30), descricao=texto(linha, "descricao", True, 120),
        unidade=(texto(linha, "unidade") or "UN")[:6], ncm=so_alfanumerico(texto(linha, "ncm") or "") or None,
        gtin=so_alfanumerico(texto(linha, "gtin") or "") or None,
        grupo_id=grupo_id, preco_venda=numero(linha, "preco", minimo=ZERO) or ZERO,
        custo=numero(linha, "custo", minimo=ZERO) or ZERO,
        origem=int(numero(linha, "origem") or 0), cest=so_alfanumerico(texto(linha, "cest") or "") or None,
        controla_estoque=booleano(linha, "controla_estoque", True))
    return {"entrada": entrada, "codigo_externo": texto(linha, "sku_externo", False, 80)}


def _executar_produto(ctx: Ctx, dados: dict) -> tuple[int | None, str, str, Decimal | None]:
    entrada: ProdutoIn = dados["entrada"]
    existente = ctx.db.scalar(select(Produto).where(Produto.codigo == entrada.codigo))
    if existente:
        if not ctx.atualizar:
            return existente.id, "PRODUTO", "IGNORADA", None
        from app.modules.cadastros.governanca import aplicar_recebido
        conflitos = aplicar_recebido(ctx.db, "PRODUTO", existente, entrada.model_dump(exclude={"coligada_id"}), "IMPORTACAO")
        dados["_conflitos"] = conflitos  # campos de cadastro homologado não sobrescritos: viram conflito para decisão
        return existente.id, "PRODUTO", "ATUALIZADA", None
    produto = Produto(**entrada.model_dump())
    ctx.db.add(produto)
    ctx.db.flush()
    return produto.id, "PRODUTO", "CRIADA", None


def _reverter_produto(ctx: Ctx, registro_id: int, dados: dict) -> str:
    produto = ctx.db.get(Produto, registro_id)
    if produto is None:
        return "produto já removido"
    produto.ativo = False
    return f"produto {produto.codigo} inativado"


# ---- títulos financeiros (ERP-0321) ------------------------------------------------

def _validar_titulo(ctx: Ctx, linha: dict) -> dict:
    tipo = (texto(linha, "tipo", True) or "").upper()
    # claude-2 — também os códigos de outros sistemas (TOTVS RM: natureza 1 = a receber, 2 = a pagar)
    tipo = {"P": "PAGAR", "PAG": "PAGAR", "R": "RECEBER", "REC": "RECEBER", "1": "RECEBER", "2": "PAGAR",
            "A PAGAR": "PAGAR", "A RECEBER": "RECEBER", "CP": "PAGAR", "CR": "RECEBER", "CONTAS A PAGAR": "PAGAR",
            "CONTAS A RECEBER": "RECEBER", "DESPESA": "PAGAR", "RECEITA": "RECEBER"}.get(tipo, tipo)
    if tipo not in ("PAGAR", "RECEBER"):
        raise LinhaInvalida("tipo: use PAGAR ou RECEBER (ou 1 = a receber, 2 = a pagar)")
    emissao = data(linha, "emissao") or date.today()
    vencimento = data(linha, "vencimento", True)
    valor = numero(linha, "valor_original", True, Decimal("0.01"))
    saldo = numero(linha, "saldo_aberto")
    # claude-2 — exportações de outros sistemas trazem o que já foi baixado em vez do saldo: em aberto, parcial ou
    # baixado sai da conta (o principal baixado; juros e multa não entram no saldo); cancelado na origem não entra
    baixado = numero(linha, "valor_baixado")
    if saldo is None and baixado is not None:
        saldo = max(Decimal("0"), q(valor - baixado))
    cancelado_em = data(linha, "data_cancelamento")
    data_baixa = data(linha, "data_baixa")
    if saldo is not None and (saldo < 0 or saldo > valor):
        raise LinhaInvalida("saldo_aberto: deve estar entre zero e o valor original")
    if ctx.modo == ABERTURA and saldo is None:
        raise LinhaInvalida("saldo_aberto: obrigatório na carga de abertura")
    entrada = TituloIn(
        tipo=tipo, numero=texto(linha, "numero_documento", True, 20), parcela=int(numero(linha, "parcela") or 1),
        parceiro_id=_parceiro(ctx, texto(linha, "cpf_cnpj")), emissao=emissao, vencimento=vencimento, valor=valor,
        natureza_id=_por_codigo(ctx, NaturezaFinanceira, texto(linha, "natureza"), "natureza financeira"),
        centro_custo_id=_por_codigo(ctx, CentroCusto, texto(linha, "centro_custo"), "centro de custo"),
        historico=texto(linha, "historico", False, 200))
    return {"entrada": entrada, "filial_id": _filial(ctx, texto(linha, "filial")),
            "saldo": saldo, "codigo_externo": texto(linha, "id_externo", False, 80),
            "cancelado_em": cancelado_em, "data_baixa": data_baixa}  # claude-2


def _executar_titulo(ctx: Ctx, dados: dict) -> tuple[int | None, str, str, Decimal | None]:
    entrada: TituloIn = dados["entrada"]
    if dados.get("cancelado_em"):  # claude-2 — cancelado no sistema de origem: não entra
        return None, "TITULO", "IGNORADA", None
    existente = ctx.db.scalar(select(Titulo).where(
        Titulo.tipo == entrada.tipo, Titulo.numero == entrada.numero, Titulo.parcela == entrada.parcela,
        Titulo.parceiro_id == entrada.parceiro_id))
    if existente:
        return existente.id, "TITULO", "IGNORADA", existente.valor
    titulo = financeiro.criar_titulo(ctx.db, dados["filial_id"], entrada, origem="IMPORTACAO")
    if dados["saldo"] is not None and dados["saldo"] != titulo.valor:
        # carga de abertura: o que falta receber/pagar na data de corte, sem recriar as baixas antigas
        titulo.valor_baixado = q(titulo.valor - dados["saldo"])
        titulo.saldo = q(dados["saldo"])
        titulo.status = "PARCIAL" if titulo.saldo > 0 else "BAIXADO"
        if titulo.saldo == 0:
            titulo.data_baixa = dados.get("data_baixa") or titulo.vencimento  # claude-2 — a data real, quando vem
    return titulo.id, "TITULO", "CRIADA", titulo.valor


def _reverter_titulo(ctx: Ctx, registro_id: int, dados: dict) -> str:
    titulo = ctx.db.get(Titulo, registro_id)
    if titulo is None:
        return "título já removido"
    if titulo.status == "CANCELADO":
        return f"título {titulo.numero}/{titulo.parcela} já cancelado"
    if [b for b in titulo.baixas if not b.estornada]:
        raise LinhaInvalida(f"título {titulo.numero}/{titulo.parcela} tem baixa ativa: estorne a baixa antes")
    financeiro.cancelar_titulo(ctx.db, titulo, "Reversão de importação", date.today())
    return f"título {titulo.numero}/{titulo.parcela} cancelado"


# ---- baixas históricas (ERP-0322) --------------------------------------------------

def _validar_baixa(ctx: Ctx, linha: dict) -> dict:
    conta_codigo = texto(linha, "conta", True)
    conta = ctx.db.scalars(select(ContaBancaria).where(
        ContaBancaria.coligada_id == ctx.coligada_id, ContaBancaria.descricao == conta_codigo)).first()
    if conta is None:
        raise LinhaInvalida(f"conta/caixa '{conta_codigo}' não encontrada")
    titulo = ctx.db.scalar(select(Titulo).where(
        Titulo.tipo == (texto(linha, "tipo", True) or "").upper(),
        Titulo.numero == texto(linha, "numero_documento", True),
        Titulo.parcela == int(numero(linha, "parcela") or 1),
        Titulo.parceiro_id == _parceiro(ctx, texto(linha, "cpf_cnpj"))))
    if titulo is None:
        raise LinhaInvalida("título de destino não encontrado: importe os títulos antes das baixas")
    if titulo.status not in (ABERTO, "PARCIAL"):
        raise LinhaInvalida(f"título com status {titulo.status} não aceita baixa")
    valor = numero(linha, "valor_principal", True, Decimal("0.01"))
    if valor > titulo.saldo:
        raise LinhaInvalida(f"valor {valor} maior que o saldo do título ({titulo.saldo})")
    entrada = BaixaIn(
        conta_bancaria_id=conta.id, data=data(linha, "data_baixa", True), valor=valor,
        juros=numero(linha, "juros", minimo=ZERO) or ZERO, multa=numero(linha, "multa", minimo=ZERO) or ZERO,
        desconto=numero(linha, "desconto", minimo=ZERO) or ZERO,
        forma_pagamento=(texto(linha, "forma_pagamento") or "OUTROS").upper(),
        numero_documento=texto(linha, "comprovante", False, 30),
        historico=texto(linha, "historico", False, 200) or "Baixa histórica importada")
    return {"entrada": entrada, "titulo_id": titulo.id,
            "codigo_externo": texto(linha, "baixa_id_externo", False, 80)}


def _executar_baixa(ctx: Ctx, dados: dict) -> tuple[int | None, str, str, Decimal | None]:
    titulo = ctx.db.get(Titulo, dados["titulo_id"])
    # carga histórica não movimenta o extrato: o saldo bancário da época já está no saldo inicial da conta
    baixa = financeiro.baixar(ctx.db, titulo, dados["entrada"], usuario_id=ctx.usuario_id,
                              gerar_extrato=(ctx.modo == OPERACIONAL))
    return baixa.id, "BAIXA", "CRIADA", baixa.valor


def _reverter_baixa(ctx: Ctx, registro_id: int, dados: dict) -> str:
    baixa = ctx.db.get(Baixa, registro_id)
    if baixa is None:
        return "baixa já removida"
    if baixa.estornada:
        return "baixa já estornada"
    financeiro.estornar_baixa(ctx.db, baixa, date.today(), "Reversão de importação")
    return f"baixa {baixa.id} estornada"


# ---- lançamentos contábeis (ERP-0323) ----------------------------------------------

def _conta_contabil(ctx: Ctx, codigo: str | None, rotulo: str) -> int:
    conta = ctx.db.scalars(select(PlanoConta).where(PlanoConta.coligada_id == ctx.coligada_id,
                                                    PlanoConta.codigo == str(codigo or ""))).first()
    if conta is None:
        raise LinhaInvalida(f"{rotulo}: conta contábil '{codigo}' não encontrada")
    if conta.tipo == "SINTETICA":
        raise LinhaInvalida(f"{rotulo}: conta {codigo} é sintética; use uma analítica")
    return conta.id


def _validar_lancamento(ctx: Ctx, linha: dict) -> dict:
    valor = numero(linha, "valor", True, Decimal("0.01"))
    return {
        "data": data(linha, "data", True), "historico": texto(linha, "historico", True, 200),
        "debito_id": _conta_contabil(ctx, texto(linha, "conta_debito", True), "conta_debito"),
        "credito_id": _conta_contabil(ctx, texto(linha, "conta_credito", True), "conta_credito"),
        "centro_custo_id": _por_codigo(ctx, CentroCusto, texto(linha, "centro_custo"), "centro de custo"),
        "valor": valor, "lote_externo": texto(linha, "lote_externo", False, 80),
        "filial_id": _filial(ctx, texto(linha, "filial")) if texto(linha, "filial") else ctx.filial_id,
        "codigo_externo": texto(linha, "lote_externo", False, 80),
    }


def _executar_lancamento(ctx: Ctx, dados: dict) -> tuple[int | None, str, str, Decimal | None]:
    partidas = [PartidaDados(conta_id=dados["debito_id"], tipo="D", valor=dados["valor"],
                             centro_custo_id=dados["centro_custo_id"]),
                PartidaDados(conta_id=dados["credito_id"], tipo="C", valor=dados["valor"],
                             centro_custo_id=dados["centro_custo_id"])]
    lancamento = contabil.lancar(ctx.db, data=dados["data"], historico=dados["historico"], partidas=partidas,
                                 filial_id=dados["filial_id"], coligada_id=ctx.coligada_id,
                                 origem="IMPORTACAO")
    if lancamento is None:
        raise LinhaInvalida("lançamento sem partidas válidas")
    lancamento.origem_id = lancamento.id  # a reversão estorna pela origem
    return lancamento.id, "LANCAMENTO", "CRIADA", dados["valor"]


def _reverter_lancamento(ctx: Ctx, registro_id: int, dados: dict) -> str:
    from app.modules.contabil.models import Lancamento
    lanc = ctx.db.get(Lancamento, registro_id)
    if lanc is None or lanc.estornado:
        return "lançamento já estornado"
    contabil.estornar(ctx.db, lanc)
    return f"lançamento {registro_id} estornado por partida inversa"


# ---- saldos de estoque (ERP-0320) --------------------------------------------------

def _validar_saldo(ctx: Ctx, linha: dict) -> dict:
    codigo = texto(linha, "sku", True, 30)
    produto = ctx.db.scalar(select(Produto).where(Produto.codigo == codigo))
    if produto is None:
        raise LinhaInvalida(f"produto '{codigo}' não cadastrado")
    if not produto.controla_estoque:
        raise LinhaInvalida(f"produto '{codigo}' não controla estoque")
    filial_id = _filial(ctx, texto(linha, "filial"))
    local_codigo = texto(linha, "local", True, 20)
    local = ctx.db.scalars(select(LocalEstoque).where(LocalEstoque.filial_id == filial_id,
                                                      LocalEstoque.codigo == local_codigo)).first()
    if local is None:
        raise LinhaInvalida(f"local de estoque '{local_codigo}' não encontrado na filial")
    return {
        "produto_id": produto.id, "local_id": local.id, "filial_id": filial_id,
        "quantidade": numero(linha, "quantidade", True, Decimal("0.0001")),
        "custo_unitario": numero(linha, "custo_unitario", True, ZERO),
        "data_corte": data(linha, "data_corte") or date.today(),
        "codigo_externo": f"{codigo}-{local_codigo}",
    }


def _executar_saldo(ctx: Ctx, dados: dict) -> tuple[int | None, str, str, Decimal | None]:
    produto = ctx.db.get(Produto, dados["produto_id"])
    kardex = estoque.entrada(ctx.db, produto=produto, local_id=dados["local_id"], data=dados["data_corte"],
                             quantidade=dados["quantidade"], custo_unitario=dados["custo_unitario"],
                             historico="Saldo inicial importado")
    valor = q(dados["quantidade"] * dados["custo_unitario"])
    return kardex.id, "KARDEX", "CRIADA", valor


def _reverter_saldo(ctx: Ctx, registro_id: int, dados: dict) -> str:
    produto = ctx.db.get(Produto, dados["produto_id"])
    estoque.saida(ctx.db, produto=produto, local_id=dados["local_id"], data=date.today(),
                  quantidade=Decimal(str(dados["quantidade"])), historico="Reversão de importação de saldo")
    return f"saída de compensação de {dados['quantidade']} em estoque"


# ---- funcionários (ERP-0325) -------------------------------------------------------

def _validar_funcionario(ctx: Ctx, linha: dict) -> dict:
    filial_id = _filial(ctx, texto(linha, "filial"))
    cargo_id = _por_codigo(ctx, Cargo, texto(linha, "cargo", True), "cargo", por_coligada=False)
    departamento_id = _por_codigo(ctx, Departamento, texto(linha, "departamento", True), "departamento",
                                  por_coligada=False)
    cpf = so_alfanumerico(texto(linha, "cpf", True) or "")
    if len(cpf) != 11:
        raise LinhaInvalida("cpf: informe 11 dígitos")
    sexo = (texto(linha, "sexo") or "M").upper()[:1]
    if sexo not in ("M", "F"):
        raise LinhaInvalida("sexo: use M ou F")
    return {
        "filial_id": filial_id, "matricula": texto(linha, "matricula", True, 10), "cpf": cpf,
        "nome": texto(linha, "nome", True, 120), "pis": so_alfanumerico(texto(linha, "pis", True) or ""),
        "data_nascimento": data(linha, "data_nascimento", True), "sexo": sexo,
        "data_admissao": data(linha, "data_admissao", True), "cargo_id": cargo_id,
        "departamento_id": departamento_id, "salario": numero(linha, "salario", True, Decimal("0.01")),
        "dependentes_irrf": int(numero(linha, "dependentes_irrf") or 0),
        "codigo_externo": texto(linha, "matricula_externa", False, 80) or texto(linha, "matricula"),
    }


def _executar_funcionario(ctx: Ctx, dados: dict) -> tuple[int | None, str, str, Decimal | None]:
    existente = ctx.db.scalar(select(Funcionario).where(Funcionario.cpf == dados["cpf"]))
    if existente:
        if not ctx.atualizar:
            return existente.id, "FUNCIONARIO", "IGNORADA", None
        existente.salario = dados["salario"]
        existente.cargo_id = dados["cargo_id"]
        existente.departamento_id = dados["departamento_id"]
        return existente.id, "FUNCIONARIO", "ATUALIZADA", None
    campos = {k: v for k, v in dados.items() if k != "codigo_externo"}
    funcionario = Funcionario(**campos)
    ctx.db.add(funcionario)
    ctx.db.flush()
    return funcionario.id, "FUNCIONARIO", "CRIADA", dados["salario"]


def _reverter_funcionario(ctx: Ctx, registro_id: int, dados: dict) -> str:
    funcionario = ctx.db.get(Funcionario, registro_id)
    if funcionario is None:
        return "funcionário já removido"
    funcionario.ativo = False
    return f"funcionário {funcionario.matricula} inativado"


# ---- registro ----------------------------------------------------------------------

ENTIDADES: dict[str, Entidade] = {
    e.chave: e for e in [
        Entidade(
            chave="USUARIOS", nome="Usuários", modos=MODOS_CADASTRO,
            descricao="Identidade e estrutura; nunca senha, nunca administrador",
            colunas=[Coluna("nome", True), Coluna("email", True), Coluna("identificador_externo"),
                     Coluna("filial"), Coluna("departamento"), Coluna("acesso_inicio", tipo="data"),
                     Coluna("acesso_fim", tipo="data")],
            validar=_validar_usuario, executar=_executar_usuario, reverter=_reverter_usuario,
            chave_externa=lambda d: d.get("identificador_externo") or d.get("email")),
        Entidade(
            chave="PARCEIROS", nome="Clientes e fornecedores", modos=MODOS_CADASTRO,
            descricao="Deduplicação por CPF/CNPJ",
            colunas=[Coluna("cpf_cnpj", True), Coluna("nome", True), Coluna("uf", True), Coluna("tipo_pessoa"),
                     Coluna("nome_fantasia"), Coluna("cidade"), Coluna("email"), Coluna("telefone"),
                     Coluna("cep"), Coluna("logradouro"), Coluna("numero"), Coluna("bairro"),
                     Coluna("inscricao_estadual"), Coluna("cliente", tipo="bool"),
                     Coluna("fornecedor", tipo="bool"), Coluna("limite_credito", tipo="numero"),
                     Coluna("codigo_externo")],
            validar=_validar_parceiro, executar=_executar_parceiro, reverter=_reverter_parceiro,
            chave_externa=lambda d: d.get("codigo_externo") or d["entrada"].cpf_cnpj),
        Entidade(
            chave="PRODUTOS", nome="Produtos e serviços", modos=MODOS_CADASTRO,
            descricao="Chave pelo código interno; NCM e GTIN validados",
            colunas=[Coluna("codigo", True), Coluna("descricao", True), Coluna("unidade"), Coluna("ncm"),
                     Coluna("gtin"), Coluna("grupo"), Coluna("preco", tipo="numero"),
                     Coluna("custo", tipo="numero"), Coluna("origem", tipo="numero"), Coluna("cest"),
                     Coluna("controla_estoque", tipo="bool"), Coluna("sku_externo")],
            validar=_validar_produto, executar=_executar_produto, reverter=_reverter_produto,
            chave_externa=lambda d: d.get("codigo_externo") or d["entrada"].codigo),
        Entidade(
            chave="TITULOS", nome="Títulos financeiros", modos=MODOS_FINANCEIRO, exige_filial=False,
            descricao="Operacional cria o compromisso; abertura usa o saldo em aberto na data de corte",
            colunas=[Coluna("tipo", True), Coluna("cpf_cnpj", True), Coluna("numero_documento", True),
                     Coluna("vencimento", True, "data"), Coluna("valor_original", True, "numero"),
                     Coluna("parcela", tipo="numero"), Coluna("emissao", tipo="data"),
                     Coluna("saldo_aberto", tipo="numero"), Coluna("natureza"), Coluna("centro_custo"),
                     Coluna("filial"), Coluna("historico"), Coluna("id_externo"),
                     # claude-2 — o saldo sai do que já foi baixado; cancelado na origem não entra
                     Coluna("valor_baixado", tipo="numero"), Coluna("data_baixa", tipo="data"),
                     Coluna("data_cancelamento", tipo="data")],
            validar=_validar_titulo, executar=_executar_titulo, reverter=_reverter_titulo,
            chave_externa=lambda d: d.get("codigo_externo") or
            f"{d['entrada'].tipo}-{d['entrada'].numero}-{d['entrada'].parcela}"),
        Entidade(
            chave="BAIXAS", nome="Baixas históricas", modos=(HISTORICA, OPERACIONAL),
            descricao="Histórica não movimenta o extrato; operacional movimenta",
            colunas=[Coluna("tipo", True), Coluna("cpf_cnpj", True), Coluna("numero_documento", True),
                     Coluna("data_baixa", True, "data"), Coluna("valor_principal", True, "numero"),
                     Coluna("conta", True), Coluna("parcela", tipo="numero"), Coluna("juros", tipo="numero"),
                     Coluna("multa", tipo="numero"), Coluna("desconto", tipo="numero"),
                     Coluna("forma_pagamento"), Coluna("comprovante"), Coluna("historico"),
                     Coluna("baixa_id_externo")],
            validar=_validar_baixa, executar=_executar_baixa, reverter=_reverter_baixa,
            chave_externa=lambda d: d.get("codigo_externo")),
        Entidade(
            chave="LANCAMENTOS", nome="Lançamentos contábeis", modos=(OPERACIONAL, HISTORICA, ABERTURA),
            descricao="Partida dobrada simples (um débito e um crédito por linha)",
            colunas=[Coluna("data", True, "data"), Coluna("historico", True), Coluna("conta_debito", True),
                     Coluna("conta_credito", True), Coluna("valor", True, "numero"), Coluna("centro_custo"),
                     Coluna("filial"), Coluna("lote_externo")],
            validar=_validar_lancamento, executar=_executar_lancamento, reverter=_reverter_lancamento,
            chave_externa=lambda d: d.get("codigo_externo")),
        Entidade(
            chave="SALDOS_ESTOQUE", nome="Saldos de estoque", modos=(ABERTURA, OPERACIONAL), exige_filial=True,
            descricao="Entrada pelo custo informado na data de corte",
            colunas=[Coluna("sku", True), Coluna("local", True), Coluna("quantidade", True, "numero"),
                     Coluna("custo_unitario", True, "numero"), Coluna("data_corte", tipo="data"),
                     Coluna("filial")],
            validar=_validar_saldo, executar=_executar_saldo, reverter=_reverter_saldo,
            chave_externa=lambda d: d.get("codigo_externo")),
        Entidade(
            chave="FUNCIONARIOS", nome="Funcionários", modos=MODOS_CADASTRO, exige_filial=True,
            descricao="Deduplicação por CPF; cargo e departamento pelos códigos",
            colunas=[Coluna("matricula", True), Coluna("nome", True), Coluna("cpf", True),
                     Coluna("pis", True), Coluna("data_nascimento", True, "data"),
                     Coluna("data_admissao", True, "data"), Coluna("cargo", True),
                     Coluna("departamento", True), Coluna("salario", True, "numero"), Coluna("sexo"),
                     Coluna("dependentes_irrf", tipo="numero"), Coluna("filial"),
                     Coluna("matricula_externa")],
            validar=_validar_funcionario, executar=_executar_funcionario, reverter=_reverter_funcionario,
            chave_externa=lambda d: d.get("codigo_externo")),
    ]
}


def entidade(chave: str) -> Entidade:
    try:
        return ENTIDADES[chave.upper()]
    except KeyError:
        raise LinhaInvalida(f"entidade '{chave}' não suportada. Disponíveis: {', '.join(ENTIDADES)}")


def catalogo() -> list[dict]:
    """O que o ERP importa hoje, com as colunas aceitas — alimenta a tela e a planilha modelo."""
    return [{
        "entidade": e.chave, "nome": e.nome, "descricao": e.descricao, "modos": list(e.modos),
        "exige_filial": e.exige_filial, "reversivel": e.reverter is not None,
        "colunas": [{"nome": c.nome, "obrigatoria": c.obrigatoria, "tipo": c.tipo} for c in e.colunas],
    } for e in ENTIDADES.values()]
