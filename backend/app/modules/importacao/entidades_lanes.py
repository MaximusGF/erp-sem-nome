"""Entidades de migração dos domínios operacionais: perfis e permissões, folha histórica, férias e rescisões,
tabelas de preço, fornecedores, contratos e o histórico de compras, vendas e orçamentos do sistema anterior.

Mesmo contrato de `entidades.py`: validar não falha para o que já existe; executar decide criar, atualizar ou
ignorar; reverter compensa sem apagar histórico do ERP.
"""
import json
from datetime import date
from decimal import Decimal

from sqlalchemy import select

from app.common import ZERO, q, so_alfanumerico
from app.modules.importacao.entidades import (
    ENTIDADES, Coluna, Ctx, Entidade, LinhaInvalida, _executar_parceiro, _filial, _parceiro, _reverter_parceiro,
    _validar_parceiro, booleano, data, numero, texto,
)
from app.modules.importacao.models import HISTORICA, OPERACIONAL


# ---- perfis e permissões ----------------------------------------------------------------------

def _validar_perfil(ctx: Ctx, linha: dict) -> dict:
    from app.modules.seguranca.recursos import RECURSOS
    recurso = (texto(linha, "recurso", True) or "").upper()
    if recurso not in RECURSOS:
        raise LinhaInvalida(f"recurso '{recurso}' não existe no ERP")
    grupo, _, permitidas = RECURSOS[recurso]
    acoes = sorted({a.strip().lower() for a in (texto(linha, "acoes", True) or "").split(",") if a.strip()})
    invalidas = [a for a in acoes if a not in permitidas]
    if invalidas:
        raise LinhaInvalida(f"acoes: {', '.join(invalidas)} não existem em {recurso} ({', '.join(permitidas)})")
    sistema = (texto(linha, "sistema") or grupo).upper()
    if sistema != grupo:
        raise LinhaInvalida(f"sistema: o recurso {recurso} pertence ao sistema {grupo}")
    codigo = (texto(linha, "codigo", True, 15) or "").upper()
    return {"sistema": sistema, "codigo": codigo, "nome": texto(linha, "nome", True, 80), "recurso": recurso, "acoes": acoes,
            "_anterior": linha.get("_anterior"), "codigo_externo": f"{sistema}:{codigo}:{recurso}"}


def _executar_perfil(ctx: Ctx, dados: dict):
    from app.modules.seguranca.models import Perfil, PerfilPermissao
    perfil = ctx.db.scalar(select(Perfil).where(Perfil.sistema == dados["sistema"], Perfil.codigo == dados["codigo"]))
    if perfil is None:
        perfil = Perfil(sistema=dados["sistema"], codigo=dados["codigo"], nome=dados["nome"])
        ctx.db.add(perfil)
        ctx.db.flush()
    p = ctx.db.scalar(select(PerfilPermissao).where(PerfilPermissao.perfil_id == perfil.id,
                                                    PerfilPermissao.recurso == dados["recurso"]))
    novas = ",".join(dados["acoes"])
    if p is None:
        dados["_anterior"] = {"perfil_id": perfil.id, "acoes": None}
        ctx.db.add(PerfilPermissao(perfil_id=perfil.id, recurso=dados["recurso"], acoes=novas))
        ctx.db.flush()
        return perfil.id, "PERFIL", "CRIADA", None
    if set(p.acoes.split(",")) >= set(dados["acoes"]):
        return perfil.id, "PERFIL", "IGNORADA", None
    dados["_anterior"] = {"perfil_id": perfil.id, "acoes": p.acoes}
    p.acoes = ",".join(sorted(set(p.acoes.split(",")) | set(dados["acoes"])))  # soma: a carga nunca tira acesso
    return perfil.id, "PERFIL", "ATUALIZADA", None


def _reverter_perfil(ctx: Ctx, registro_id, dados: dict) -> str:
    from app.modules.seguranca.models import PerfilPermissao
    anterior = dados.get("_anterior") or {}
    p = ctx.db.scalar(select(PerfilPermissao).where(PerfilPermissao.perfil_id == (anterior.get("perfil_id") or registro_id),
                                                    PerfilPermissao.recurso == dados["recurso"]))
    if p is None:
        return "permissão já removida"
    if anterior.get("acoes") is None:
        ctx.db.delete(p)
        return f"permissão {dados['recurso']} retirada do perfil {dados['codigo']}"
    p.acoes = anterior["acoes"]
    return f"permissão {dados['recurso']} do perfil {dados['codigo']} devolvida a {anterior['acoes']}"


# ---- folha histórica, férias e rescisões ------------------------------------------------------

def _funcionario(ctx: Ctx, linha: dict):
    from app.modules.folha.models import Funcionario
    filial_id = _filial(ctx, texto(linha, "filial"))
    matricula, cpf = texto(linha, "matricula"), so_alfanumerico(texto(linha, "cpf") or "")
    stmt = select(Funcionario).where(Funcionario.filial_id == filial_id)
    if matricula:
        stmt = stmt.where(Funcionario.matricula == matricula)
    elif cpf:
        stmt = stmt.where(Funcionario.cpf == cpf)
    else:
        raise LinhaInvalida("informe matricula ou cpf do funcionário")
    f = ctx.db.scalar(stmt)
    if f is None:
        raise LinhaInvalida(f"funcionário {matricula or cpf} não encontrado na filial (importe os funcionários antes)")
    return f


def _validar_folha(ctx: Ctx, linha: dict) -> dict:
    f = _funcionario(ctx, linha)
    comp = texto(linha, "competencia", True) or ""
    try:
        ano, mes = (int(x) for x in comp.replace("/", "-").split("-")) if "-" in comp or "/" in comp else (0, 0)
        if len(str(ano)) != 4:
            mes, ano = ano, mes
        date(ano, mes, 1)
    except ValueError as exc:
        raise LinhaInvalida("competencia: use AAAA-MM ou MM/AAAA") from exc
    if date(ano, mes, 1) >= date.today().replace(day=1):
        raise LinhaInvalida("competencia: folha histórica é de mês já encerrado")
    proventos = numero(linha, "proventos", True, ZERO)
    descontos = numero(linha, "descontos", True, ZERO)
    liquido = numero(linha, "liquido") if numero(linha, "liquido") is not None else proventos - descontos
    if abs(liquido - (proventos - descontos)) > Decimal("0.01"):
        raise LinhaInvalida(f"liquido {liquido} diferente de proventos − descontos ({proventos - descontos})")
    tipo = (texto(linha, "tipo") or "FOLHA").upper()
    if tipo not in ("FOLHA", "ADIANTAMENTO", "DECIMO", "FERIAS", "RESCISAO"):
        raise LinhaInvalida("tipo: FOLHA, ADIANTAMENTO, DECIMO, FERIAS ou RESCISAO")
    return {"funcionario_id": f.id, "ano": ano, "mes": mes, "tipo": f"HIST_{tipo}"[:12], "proventos": proventos,
            "descontos": descontos, "liquido": q(liquido), "base_inss": numero(linha, "base_inss") or ZERO,
            "valor": proventos, "codigo_externo": f"{f.id}-{ano}{mes:02d}-{tipo}"}


def _executar_folha(ctx: Ctx, dados: dict):
    from app.modules.folha.models import Holerite
    existente = ctx.db.scalar(select(Holerite).where(Holerite.funcionario_id == dados["funcionario_id"], Holerite.tipo == dados["tipo"],
                                                     Holerite.ano == dados["ano"], Holerite.mes == dados["mes"]))
    if existente:
        return existente.id, "HOLERITE", "IGNORADA", None
    h = Holerite(**{k: dados[k] for k in ("funcionario_id", "tipo", "ano", "mes", "proventos", "descontos", "liquido", "base_inss")})
    ctx.db.add(h)
    ctx.db.flush()
    return h.id, "HOLERITE", "CRIADA", dados["proventos"]


def _reverter_holerite(ctx: Ctx, registro_id: int, dados: dict) -> str:
    from app.modules.folha.models import Holerite
    h = ctx.db.get(Holerite, registro_id)
    if h is None or not h.tipo.startswith("HIST_"):
        return "holerite histórico já removido"
    ctx.db.delete(h)
    return f"holerite histórico {h.mes:02d}/{h.ano} removido"


def _validar_ferias_rescisao(ctx: Ctx, linha: dict) -> dict:
    f = _funcionario(ctx, linha)
    evento = (texto(linha, "evento", True) or "").upper()
    if evento == "FERIAS":
        ini, fim, gozo = data(linha, "aquisitivo_inicio", True), data(linha, "aquisitivo_fim", True), data(linha, "inicio_gozo", True)
        dias = int(numero(linha, "dias", True, Decimal(1)))
        abono = int(numero(linha, "abono_dias") or 0)
        if fim <= ini or (fim - ini).days > 366:
            raise LinhaInvalida("período aquisitivo inválido (até 12 meses)")
        if gozo < ini:
            raise LinhaInvalida("inicio_gozo anterior ao período aquisitivo")
        if dias + abono > 30 or abono > 10:
            raise LinhaInvalida("dias de gozo + abono acima de 30 (abono até 10)")
        if gozo >= date.today():
            raise LinhaInvalida("férias históricas devem ter começado antes de hoje; programe as futuras na folha")
        return {"evento": evento, "funcionario_id": f.id, "aquisitivo_inicio": ini, "aquisitivo_fim": fim, "inicio_gozo": gozo,
                "dias": dias, "abono_dias": abono, "data_pagamento": data(linha, "data_pagamento") or gozo,
                "valor": numero(linha, "valor_liquido"), "codigo_externo": f"FER-{f.id}-{ini}"}
    if evento == "RESCISAO":
        desligamento = data(linha, "data_desligamento", True)
        if desligamento > date.today():
            raise LinhaInvalida("rescisão histórica com desligamento futuro")
        if desligamento < f.data_admissao:
            raise LinhaInvalida("desligamento anterior à admissão")
        tipo = (texto(linha, "tipo", True) or "").upper()
        tipos = ("SEM_JUSTA_CAUSA", "JUSTA_CAUSA", "PEDIDO_DEMISSAO", "ACORDO", "TERMINO_CONTRATO")
        if tipo not in tipos:
            raise LinhaInvalida(f"tipo: {', '.join(tipos)}")
        return {"evento": evento, "funcionario_id": f.id, "data_desligamento": desligamento, "tipo": tipo,
                "aviso": (texto(linha, "aviso") or "INDENIZADO").upper()[:13], "dias_aviso": int(numero(linha, "dias_aviso") or 0),
                "data_pagamento": data(linha, "data_pagamento") or desligamento, "saldo_fgts": numero(linha, "saldo_fgts") or ZERO,
                "multa_fgts": numero(linha, "multa_fgts") or ZERO, "valor": numero(linha, "valor_liquido"),
                "codigo_externo": f"RES-{f.id}"}
    raise LinhaInvalida("evento: FERIAS ou RESCISAO")


def _executar_ferias_rescisao(ctx: Ctx, dados: dict):
    from datetime import timedelta

    from app.modules.folha.models import Ferias, Funcionario, Rescisao
    if dados["evento"] == "FERIAS":
        existente = ctx.db.scalar(select(Ferias).where(Ferias.funcionario_id == dados["funcionario_id"],
                                                       Ferias.aquisitivo_inicio == dados["aquisitivo_inicio"]))
        if existente:
            return existente.id, "FERIAS", "IGNORADA", None
        f = Ferias(funcionario_id=dados["funcionario_id"], aquisitivo_inicio=dados["aquisitivo_inicio"],
                   aquisitivo_fim=dados["aquisitivo_fim"], inicio_gozo=dados["inicio_gozo"], dias=dados["dias"],
                   abono_dias=dados["abono_dias"], data_pagamento=dados["data_pagamento"], status="HISTORICA")
        ctx.db.add(f)
        ctx.db.flush()
        return f.id, "FERIAS", "CRIADA", dados.get("valor")
    if ctx.db.scalar(select(Rescisao.id).where(Rescisao.funcionario_id == dados["funcionario_id"])):
        return None, "RESCISAO", "IGNORADA", None
    func = ctx.db.get(Funcionario, dados["funcionario_id"])
    projetada = dados["data_desligamento"] + timedelta(days=dados["dias_aviso"])
    r = Rescisao(funcionario_id=func.id, data_desligamento=dados["data_desligamento"], tipo=dados["tipo"], aviso=dados["aviso"],
                 dias_aviso=dados["dias_aviso"], data_projetada=projetada, data_pagamento=dados["data_pagamento"],
                 data_limite_pagamento=dados["data_desligamento"] + timedelta(days=10), saldo_fgts=dados["saldo_fgts"],
                 multa_fgts=dados["multa_fgts"])
    ctx.db.add(r)
    func.situacao, func.data_demissao = "DEMITIDO", dados["data_desligamento"]
    ctx.db.flush()
    return r.id, "RESCISAO", "CRIADA", dados.get("valor")


def _reverter_ferias_rescisao(ctx: Ctx, registro_id: int, dados: dict) -> str:
    from app.modules.folha.models import Ferias, Funcionario, Rescisao
    if dados["evento"] == "FERIAS":
        f = ctx.db.get(Ferias, registro_id)
        if f is not None and f.status == "HISTORICA":
            ctx.db.delete(f)
        return "férias históricas removidas"
    r = ctx.db.get(Rescisao, registro_id)
    if r is not None:
        func = ctx.db.get(Funcionario, r.funcionario_id)
        ctx.db.delete(r)
        func.situacao, func.data_demissao = "ATIVO", None
    return "rescisão histórica removida e funcionário reativado"


# ---- tabelas de preço -------------------------------------------------------------------------

def _validar_preco(ctx: Ctx, linha: dict) -> dict:
    from app.modules.cadastros.models import Produto
    sku = texto(linha, "sku", True, 30)
    produto = ctx.db.scalar(select(Produto).where(Produto.codigo == sku))
    if produto is None:
        raise LinhaInvalida(f"produto '{sku}' não cadastrado")
    inicio, fim = data(linha, "vigencia_inicio"), data(linha, "vigencia_fim")
    if inicio and fim and fim < inicio:
        raise LinhaInvalida("vigência final anterior à inicial")
    codigo = (texto(linha, "tabela", True, 10) or "").upper()
    return {"tabela": codigo, "descricao": texto(linha, "descricao_tabela") or f"Tabela {codigo}", "produto_id": produto.id,
            "preco": numero(linha, "preco", True, Decimal("0.0001")), "vigencia_inicio": inicio, "vigencia_fim": fim,
            "_anterior": linha.get("_anterior"), "codigo_externo": f"{codigo}:{sku}"}


def _executar_preco(ctx: Ctx, dados: dict):
    from app.modules.movimentos.models import ItemTabelaPreco, TabelaPreco
    t = ctx.db.scalar(select(TabelaPreco).where(TabelaPreco.codigo == dados["tabela"]))
    if t is None:
        t = TabelaPreco(codigo=dados["tabela"], descricao=dados["descricao"][:80], vigencia_inicio=dados["vigencia_inicio"],
                        vigencia_fim=dados["vigencia_fim"])
        ctx.db.add(t)
        ctx.db.flush()
    item = ctx.db.scalar(select(ItemTabelaPreco).where(ItemTabelaPreco.tabela_id == t.id, ItemTabelaPreco.produto_id == dados["produto_id"]))
    if item is None:
        dados["_anterior"] = {"tabela_id": t.id, "preco": None}
        ctx.db.add(ItemTabelaPreco(tabela_id=t.id, produto_id=dados["produto_id"], preco=dados["preco"]))
        ctx.db.flush()
        return t.id, "TABELA_PRECO", "CRIADA", dados["preco"]
    if item.preco == dados["preco"] or not ctx.atualizar:
        return t.id, "TABELA_PRECO", "IGNORADA", None
    dados["_anterior"] = {"tabela_id": t.id, "preco": str(item.preco)}
    item.preco = dados["preco"]
    return t.id, "TABELA_PRECO", "ATUALIZADA", dados["preco"]


def _reverter_preco(ctx: Ctx, registro_id, dados: dict) -> str:
    from app.modules.movimentos.models import ItemTabelaPreco
    anterior = dados.get("_anterior") or {}
    item = ctx.db.scalar(select(ItemTabelaPreco).where(ItemTabelaPreco.tabela_id == (anterior.get("tabela_id") or registro_id),
                                                       ItemTabelaPreco.produto_id == dados["produto_id"]))
    if item is None:
        return "preço já removido"
    if anterior.get("preco") is None:
        ctx.db.delete(item)
        return "preço retirado da tabela"
    item.preco = Decimal(anterior["preco"])
    return f"preço devolvido a {anterior['preco']}"


# ---- fornecedores -----------------------------------------------------------------------------

def _validar_fornecedor(ctx: Ctx, linha: dict) -> dict:
    dados = _validar_parceiro(ctx, {**linha, "fornecedor": "sim", "cliente": linha.get("cliente") or "nao"})
    dados["prazo_entrega_dias"] = int(numero(linha, "prazo_entrega_dias") or 0)
    return dados


def _executar_fornecedor(ctx: Ctx, dados: dict):
    from app.modules.cadastros.models import Parceiro
    existente = ctx.db.scalar(select(Parceiro).where(Parceiro.cpf_cnpj == dados["entrada"].cpf_cnpj))
    if existente and not existente.eh_fornecedor:  # cliente que também passa a ser fornecedor
        existente.eh_fornecedor = True
        return existente.id, "PARCEIRO", "ATUALIZADA", None
    return _executar_parceiro(ctx, dados)


# ---- histórico de compras, vendas e orçamentos ------------------------------------------------

def _validar_historico_doc(entidade: str):
    def validar(ctx: Ctx, linha: dict) -> dict:
        documento = so_alfanumerico(texto(linha, "cpf_cnpj", True) or "")
        if len(documento) not in (11, 14):
            raise LinhaInvalida("cpf_cnpj: informe CPF ou CNPJ do parceiro")
        numero_doc = texto(linha, "numero", True, 40)
        quando = data(linha, "data", True)
        valor = numero(linha, "valor_total", True, ZERO)
        fixos = {"sistema", "numero", "data", "cpf_cnpj", "valor_total", "situacao", "parceiro"}
        extras = {k: v for k, v in linha.items() if k not in fixos and not str(k).startswith("_") and v not in (None, "")}
        return {"sistema": (texto(linha, "sistema") or "LEGADO").upper()[:40], "entidade": entidade, "chave_externa": numero_doc,
                "referencia": documento, "data": quando, "valor": valor,
                "descricao": f"{entidade.title()} {numero_doc} · {texto(linha, 'parceiro') or documento} · {texto(linha, 'situacao') or ''}"[:300],
                "dados": json.dumps(extras, ensure_ascii=False, default=str), "codigo_externo": f"{entidade}:{numero_doc}"}
    return validar


def _executar_historico_doc(ctx: Ctx, dados: dict):
    from app.modules.importacao.extra_models import HistoricoLegado
    existente = ctx.db.scalar(select(HistoricoLegado).where(
        HistoricoLegado.coligada_id == ctx.coligada_id, HistoricoLegado.sistema == dados["sistema"],
        HistoricoLegado.entidade == dados["entidade"], HistoricoLegado.chave_externa == dados["chave_externa"]))
    if existente:
        return existente.id, "HISTORICO_LEGADO", "IGNORADA", None
    h = HistoricoLegado(coligada_id=ctx.coligada_id, **{k: v for k, v in dados.items() if k != "codigo_externo"})
    ctx.db.add(h)
    ctx.db.flush()
    return h.id, "HISTORICO_LEGADO", "CRIADA", dados["valor"]


def _reverter_historico_doc(ctx: Ctx, registro_id: int, dados: dict) -> str:
    from app.modules.importacao.extra_models import HistoricoLegado
    h = ctx.db.get(HistoricoLegado, registro_id)
    if h:
        ctx.db.delete(h)
    return "registro histórico removido"


_COLUNAS_DOC = [Coluna("numero", True), Coluna("data", True, "data"), Coluna("cpf_cnpj", True),
                Coluna("valor_total", True, "numero"), Coluna("parceiro"), Coluna("situacao"), Coluna("sistema")]

ENTIDADES.update({e.chave: e for e in [
    Entidade(chave="PERFIS", nome="Perfis e permissões", modos=(OPERACIONAL,),
             descricao="Uma linha por perfil × recurso; as ações se somam às existentes (a carga nunca tira acesso)",
             colunas=[Coluna("codigo", True), Coluna("nome", True), Coluna("recurso", True), Coluna("acoes", True),
                      Coluna("sistema")],
             validar=_validar_perfil, executar=_executar_perfil, reverter=_reverter_perfil,
             chave_externa=lambda d: d.get("codigo_externo"), reverte_atualizacao=True),
    Entidade(chave="FOLHA_HISTORICA", nome="Folha histórica", modos=(HISTORICA,), exige_filial=True,
             descricao="Holerites de meses encerrados do sistema anterior (consulta e base de médias); não recalcula",
             colunas=[Coluna("matricula"), Coluna("cpf"), Coluna("competencia", True), Coluna("proventos", True, "numero"),
                      Coluna("descontos", True, "numero"), Coluna("liquido", tipo="numero"), Coluna("base_inss", tipo="numero"),
                      Coluna("tipo"), Coluna("filial")],
             validar=_validar_folha, executar=_executar_folha, reverter=_reverter_holerite,
             chave_externa=lambda d: d.get("codigo_externo")),
    Entidade(chave="FERIAS_RESCISOES", nome="Férias e rescisões históricas", modos=(HISTORICA,), exige_filial=True,
             descricao="Férias gozadas (controle do período aquisitivo) e rescisões já pagas (marca o desligamento)",
             colunas=[Coluna("evento", True), Coluna("matricula"), Coluna("cpf"), Coluna("aquisitivo_inicio", tipo="data"),
                      Coluna("aquisitivo_fim", tipo="data"), Coluna("inicio_gozo", tipo="data"), Coluna("dias", tipo="numero"),
                      Coluna("abono_dias", tipo="numero"), Coluna("data_desligamento", tipo="data"), Coluna("tipo"), Coluna("aviso"),
                      Coluna("dias_aviso", tipo="numero"), Coluna("saldo_fgts", tipo="numero"), Coluna("multa_fgts", tipo="numero"),
                      Coluna("data_pagamento", tipo="data"), Coluna("valor_liquido", tipo="numero"), Coluna("filial")],
             validar=_validar_ferias_rescisao, executar=_executar_ferias_rescisao, reverter=_reverter_ferias_rescisao,
             chave_externa=lambda d: d.get("codigo_externo")),
    Entidade(chave="PRECOS", nome="Tabelas de preço", modos=(OPERACIONAL,),
             descricao="Preço por tabela e produto; atualização só com 'atualizar existentes' e a reversão devolve o anterior",
             colunas=[Coluna("tabela", True), Coluna("sku", True), Coluna("preco", True, "numero"), Coluna("descricao_tabela"),
                      Coluna("vigencia_inicio", tipo="data"), Coluna("vigencia_fim", tipo="data")],
             validar=_validar_preco, executar=_executar_preco, reverter=_reverter_preco,
             chave_externa=lambda d: d.get("codigo_externo"), reverte_atualizacao=True),
    Entidade(chave="FORNECEDORES", nome="Fornecedores", modos=(OPERACIONAL,),
             descricao="Parceiro como fornecedor (cliente existente ganha o papel de fornecedor); deduplica pelo CPF/CNPJ",
             colunas=[Coluna("cpf_cnpj", True), Coluna("nome", True), Coluna("uf", True), Coluna("nome_fantasia"), Coluna("cidade"),
                      Coluna("email"), Coluna("telefone"), Coluna("cep"), Coluna("logradouro"), Coluna("numero"), Coluna("bairro"),
                      Coluna("inscricao_estadual"), Coluna("prazo_entrega_dias", tipo="numero"), Coluna("codigo_externo")],
             validar=_validar_fornecedor, executar=_executar_fornecedor, reverter=_reverter_parceiro,
             chave_externa=lambda d: d.get("codigo_externo") or d["entrada"].cpf_cnpj),
    Entidade(chave="COMPRAS_HISTORICO", nome="Histórico de compras", modos=(HISTORICA,),
             descricao="Pedidos de compra do sistema anterior para consulta (histórico do fornecedor); não gera OC nem título",
             colunas=_COLUNAS_DOC, validar=_validar_historico_doc("COMPRA"), executar=_executar_historico_doc,
             reverter=_reverter_historico_doc, chave_externa=lambda d: d.get("codigo_externo")),
    Entidade(chave="VENDAS_HISTORICO", nome="Histórico de vendas", modos=(HISTORICA,),
             descricao="Vendas do sistema anterior para consulta (histórico do cliente); não gera movimento nem título",
             colunas=_COLUNAS_DOC, validar=_validar_historico_doc("VENDA"), executar=_executar_historico_doc,
             reverter=_reverter_historico_doc, chave_externa=lambda d: d.get("codigo_externo")),
    Entidade(chave="ORCAMENTOS_HISTORICO", nome="Histórico de orçamentos", modos=(HISTORICA,),
             descricao="Orçamentos/propostas do sistema anterior para consulta e funil histórico",
             colunas=_COLUNAS_DOC, validar=_validar_historico_doc("ORCAMENTO"), executar=_executar_historico_doc,
             reverter=_reverter_historico_doc, chave_externa=lambda d: d.get("codigo_externo")),
]})


# ---- contratos ----------------------------------------------------------------------------------

def _usuario_por_email(ctx: Ctx, email: str | None, rotulo: str) -> int:
    from app.modules.core.models import Usuario
    if not email:
        return ctx.usuario_id  # sem e-mail, quem carrega responde até a troca pela tela
    u = ctx.db.scalar(select(Usuario).where(Usuario.email == email.strip().lower(), Usuario.ativo))
    if u is None:
        raise LinhaInvalida(f"{rotulo}: usuário {email} não encontrado ou inativo")
    return u.id


def _validar_contrato(ctx: Ctx, linha: dict) -> dict:
    from app.modules.contratos.service import PERIODOS, TIPOS
    hoje = date.today()
    tipo = (texto(linha, "tipo_contrato", True) or "").upper()
    if tipo not in TIPOS:
        raise LinhaInvalida(f"tipo_contrato: use {', '.join(TIPOS)}")
    natureza = (texto(linha, "natureza") or "RECEITA").upper()
    if natureza not in ("RECEITA", "DESPESA", "SEM_VALOR"):
        raise LinhaInvalida("natureza: RECEITA, DESPESA ou SEM_VALOR")
    inicio, fim = data(linha, "vigencia_inicio", True), data(linha, "vigencia_fim")
    indeterminado = booleano(linha, "prazo_indeterminado")
    if not indeterminado and fim is None:
        raise LinhaInvalida("informe vigencia_fim ou prazo_indeterminado=sim")
    encerrado = not indeterminado and fim < hoje
    if encerrado and ctx.modo != HISTORICA:
        raise LinhaInvalida("vigência já terminou: importe no modo HISTORICA")
    if not encerrado and ctx.modo == HISTORICA:
        raise LinhaInvalida("contrato em vigor: importe no modo OPERACIONAL")
    valor = numero(linha, "valor_contrato", natureza != "SEM_VALOR", ZERO) or ZERO
    valor_atual = numero(linha, "valor_atual", minimo=ZERO) or valor
    periodicidade = (texto(linha, "periodicidade_faturamento") or "MENSAL").upper()
    if periodicidade not in (*PERIODOS, "UNICA", "MEDICAO"):
        raise LinhaInvalida("periodicidade_faturamento: MENSAL, BIMESTRAL, TRIMESTRAL, SEMESTRAL, ANUAL, UNICA ou MEDICAO")
    faturado = numero(linha, "valor_faturado", minimo=ZERO) or ZERO
    faturado_ate = texto(linha, "faturado_ate")  # competência AAAA-MM do último faturamento no sistema anterior
    if faturado_ate:
        try:
            date.fromisoformat(faturado_ate + "-01")
        except ValueError as exc:
            raise LinhaInvalida("faturado_ate: competência AAAA-MM") from exc
    if faturado > valor_atual:
        raise LinhaInvalida(f"valor_faturado {faturado} acima do valor atual do contrato {valor_atual}")
    numero_interno = texto(linha, "numero_interno", True, 40)
    documento = texto(linha, "cpf_cnpj", True)
    return {
        "numero_interno": numero_interno, "tipo_contrato": tipo, "natureza": natureza,
        "objeto": texto(linha, "objeto", True), "contraparte_id": _parceiro(ctx, documento),
        "representante": texto(linha, "representante", True, 120), "filial_id": _filial(ctx, texto(linha, "filial")),
        "gestor_id": _usuario_por_email(ctx, texto(linha, "gestor_email"), "gestor_email"),
        "responsavel_juridico_id": _usuario_por_email(ctx, texto(linha, "juridico_email"), "juridico_email"),
        "vigencia_inicio": inicio, "vigencia_fim": None if indeterminado else fim, "prazo_indeterminado": indeterminado,
        "valor_contrato": valor, "valor_atual": valor_atual, "periodicidade_faturamento": periodicidade,
        "dia_vencimento": int(numero(linha, "dia_vencimento") or 10),
        "indice_reajuste": (texto(linha, "indice_reajuste") or "").upper() or None,
        "percentual_fixo_reajuste": numero(linha, "percentual_fixo_reajuste"),
        "data_base_reajuste": data(linha, "data_base_reajuste"),
        "renovacao_automatica": booleano(linha, "renovacao_automatica"),
        "prazo_aviso_dias": int(numero(linha, "prazo_aviso_dias") or 30),
        "multa_rescisoria_percentual": numero(linha, "multa_rescisoria_percentual", minimo=ZERO) or ZERO,
        "data_assinatura": data(linha, "data_assinatura") or inicio,
        "valor_faturado": faturado, "faturado_ate": faturado_ate, "encerrado": encerrado,
        "sistema": (texto(linha, "sistema") or "LEGADO")[:40], "codigo_externo": numero_interno,
    }


_CAMPOS_CONTRATO = ("numero_interno", "tipo_contrato", "natureza", "objeto", "contraparte_id", "filial_id", "gestor_id",
                    "responsavel_juridico_id", "vigencia_inicio", "vigencia_fim", "prazo_indeterminado",
                    "valor_contrato", "periodicidade_faturamento", "dia_vencimento", "indice_reajuste",
                    "percentual_fixo_reajuste", "data_base_reajuste", "renovacao_automatica", "prazo_aviso_dias",
                    "multa_rescisoria_percentual", "data_assinatura")


def _executar_contrato(ctx: Ctx, dados: dict):
    """Contrato assinado no sistema anterior entra VIGENTE (ou ENCERRADO, no modo histórico), sem minuta nem fluxo
    de aprovação. O que já foi faturado lá vira uma parcela FATURADA sem título: o cronograma gera só o saldo."""
    from app.modules.contratos import service as ctr
    from app.modules.contratos.models import ClausulaContrato, Contrato, ParcelaContrato
    from app.modules.core.service import proximo_numero_coligada
    existente = ctx.db.scalar(select(Contrato).where(Contrato.coligada_id == ctx.coligada_id,
                                                     Contrato.numero_interno == dados["numero_interno"]))
    if existente:
        return existente.id, "CONTRATO", "IGNORADA", None
    # os padrões das colunas só valem no INSERT; a validação do domínio roda antes e precisa deles
    c = Contrato(coligada_id=ctx.coligada_id, moeda="BRL", periodicidade_reajuste_meses=12,
                 areas_aprovadoras="JURIDICO,FINANCEIRO", **{k: dados[k] for k in _CAMPOS_CONTRATO})
    try:
        ctr.validar_contrato(ctx.db, c)
    except Exception as exc:  # RegraNegocio do domínio vira rejeição da linha
        raise LinhaInvalida(str(exc)) from exc
    from app.modules.cadastros.models import Parceiro
    from app.modules.core.models import Coligada
    p, empresa = ctx.db.get(Parceiro, c.contraparte_id), ctx.db.get(Coligada, ctx.coligada_id)
    nome_empresa = (getattr(empresa, "razao_social", None) or getattr(empresa, "nome", None) or "Empresa")[:150]
    c.contratante, c.contratado = (p.nome, nome_empresa) if c.natureza == "RECEITA" else (nome_empresa, p.nome)
    c.numero = proximo_numero_coligada(ctx.db, ctx.coligada_id, "CONTRATO")
    c.valor_atual = dados["valor_atual"]
    c.estado = "ENCERRADO" if dados["encerrado"] else "VIGENTE"
    c.encerrado_em = c.vigencia_fim if dados["encerrado"] else None
    c.fornecedor_assinatura = "EXTERNO"
    ctx.db.add(c)
    ctx.db.flush()
    ctr.montar_partes(ctx.db, c, [{"parceiro_id": c.contraparte_id, "papel": ctr.papel_contraparte(c),
                                   "representante": dados["representante"]}])
    c.clausulas.append(ClausulaContrato(ordem=1, titulo="Instrumento migrado", texto=(
        f"Contrato importado do sistema {dados['sistema']} ({dados['numero_interno']}). O instrumento assinado e as "
        f"cláusulas originais estão no sistema anterior. Objeto: {dados['objeto']}")))
    ctx.db.flush()
    if dados["valor_faturado"] > 0:
        ctx.db.add(ParcelaContrato(contrato_id=c.id, numero=1, competencia=dados["faturado_ate"] or ctr.competencia(
            c.vigencia_inicio), vencimento=c.vigencia_inicio, valor=dados["valor_faturado"], estado="FATURADA"))
        ctx.db.flush()
    ctr.evento(ctx.db, c, "IMPORTAR", f"Migrado do sistema {dados['sistema']}: {c.estado.lower()}, faturado "
                                     f"{dados['valor_faturado']} até {dados['faturado_ate'] or '—'}")
    if c.estado == "VIGENTE" and c.natureza != "SEM_VALOR" and c.periodicidade_faturamento != "MEDICAO" \
            and q(c.valor_atual - dados["valor_faturado"]) > 0:
        try:
            ctr.gerar_cronograma(ctx.db, c)
        except Exception:  # noqa: BLE001 — sem competência restante, o cronograma fica para a tela
            pass
    return c.id, "CONTRATO", "CRIADA", c.valor_atual


def _reverter_contrato(ctx: Ctx, registro_id: int, dados: dict) -> str:
    """Exclui o contrato migrado só se nada no ERP o usou (título, aditivo, medição, obrigação, garantia...)."""
    from app.database import Base
    from app.modules.contratos.models import Contrato, ParcelaContrato
    c = ctx.db.get(Contrato, registro_id)
    if c is None:
        return "contrato já removido"
    if ctx.db.scalar(select(ParcelaContrato.id).where(ParcelaContrato.contrato_id == c.id,
                                                      ParcelaContrato.titulo_id.is_not(None))):
        raise LinhaInvalida(f"contrato {c.numero_interno} já faturou no ERP: rescinda ou encerre pela tela")
    from sqlalchemy import func
    for tabela in Base.metadata.tables.values():
        if tabela.name in ("ctr_parcelas", "ctr_contratos"):
            continue
        for fk in tabela.foreign_keys:
            if fk.target_fullname == "ctr_contratos.id" and fk.ondelete != "CASCADE":
                if ctx.db.scalar(select(func.count()).select_from(tabela).where(fk.parent == c.id)):
                    raise LinhaInvalida(f"contrato {c.numero_interno} já tem movimento no ERP ({tabela.name}): "
                                        "rescinda ou encerre pela tela")
    for p in ctx.db.scalars(select(ParcelaContrato).where(ParcelaContrato.contrato_id == c.id)):
        ctx.db.delete(p)
    ctx.db.delete(c)
    return f"contrato {c.numero_interno} excluído"


ENTIDADES["CONTRATOS"] = Entidade(
    chave="CONTRATOS", nome="Contratos", modos=(OPERACIONAL, HISTORICA), exige_filial=True,
    descricao="Contratos assinados no sistema anterior: em vigor (operacional) entram vigentes com o saldo a faturar; "
              "encerrados (histórico) entram para consulta. O faturado lá vira parcela faturada sem título",
    colunas=[Coluna("numero_interno", True), Coluna("tipo_contrato", True), Coluna("objeto", True),
             Coluna("cpf_cnpj", True), Coluna("representante", True), Coluna("vigencia_inicio", True, "data"),
             Coluna("vigencia_fim", tipo="data"), Coluna("prazo_indeterminado", tipo="bool"), Coluna("natureza"),
             Coluna("valor_contrato", tipo="numero"), Coluna("valor_atual", tipo="numero"),
             Coluna("valor_faturado", tipo="numero"), Coluna("faturado_ate"), Coluna("periodicidade_faturamento"),
             Coluna("dia_vencimento", tipo="numero"), Coluna("indice_reajuste"),
             Coluna("percentual_fixo_reajuste", tipo="numero"), Coluna("data_base_reajuste", tipo="data"),
             Coluna("renovacao_automatica", tipo="bool"), Coluna("prazo_aviso_dias", tipo="numero"),
             Coluna("multa_rescisoria_percentual", tipo="numero"), Coluna("data_assinatura", tipo="data"),
             Coluna("gestor_email"), Coluna("juridico_email"), Coluna("filial"), Coluna("sistema")],
    validar=_validar_contrato, executar=_executar_contrato, reverter=_reverter_contrato,
    chave_externa=lambda d: d.get("codigo_externo"))
