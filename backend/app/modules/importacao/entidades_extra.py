"""Entidades de migração além das cadastrais e financeiras: estrutura da empresa, plano de contas, centros de custo,
saldos contábeis, regras de tributação, obrigações acessórias, processos de aprovação, configurações, histórico
legado, marcações de ponto e NF-e de entrada (XML).

Mesmo princípio de `entidades.py`: cada linha passa pelas regras do domínio e a reversão compensa sem apagar
histórico. `validar` não falha para o que já existe — quem decide criar, atualizar ou ignorar é `executar`, porque
a reversão revalida a linha depois da carga.
"""
import json
from datetime import datetime
from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy import func, select

from app.common import RegraNegocio, so_alfanumerico
from app.modules.contabil import service as contabil
from app.modules.contabil.models import CentroCusto, Lancamento, ParametroContabil, Partida, PlanoConta
from app.modules.contabil.service import PartidaDados
from app.modules.core.models import Coligada, Filial, Usuario
from app.modules.importacao.entidades import (
    ENTIDADES, Coluna, Ctx, Entidade, LinhaInvalida, _conta_contabil, _filial, _por_codigo, booleano, data, numero,
    texto,
)
from app.modules.importacao.models import ABERTURA, HISTORICA, OPERACIONAL


def _erros_pydantic(exc: ValidationError) -> str:
    return "; ".join(f"{'.'.join(str(x) for x in e['loc'])}: {str(e['msg']).replace('Value error, ', '')}"
                     for e in exc.errors())[:500]


def _usuario_por_email(ctx: Ctx, email: str | None) -> int | None:
    if not email:
        return None
    u = ctx.db.scalar(select(Usuario).where(func.lower(Usuario.email) == email.lower()))
    if u is None:
        raise LinhaInvalida(f"usuário '{email}' não encontrado")
    return u.id


# ---- empresas e filiais --------------------------------------------------------------------------

def _validar_filial(ctx: Ctx, linha: dict) -> dict:
    from app.modules.core.schemas import FilialIn
    try:
        entrada = FilialIn(
            coligada_id=ctx.coligada_id, codigo=texto(linha, "codigo", True, 4), razao_social=texto(linha, "razao_social", True),
            nome_fantasia=texto(linha, "nome_fantasia"), cnpj=so_alfanumerico(texto(linha, "cnpj", True) or ""),
            inscricao_estadual=texto(linha, "inscricao_estadual"), inscricao_municipal=texto(linha, "inscricao_municipal"),
            crt=int(numero(linha, "crt") or 3), regime_pis_cofins=(texto(linha, "regime_pis_cofins") or "CUMULATIVO").upper(),
            cep=texto(linha, "cep"), logradouro=texto(linha, "logradouro"), numero=texto(linha, "numero"),
            bairro=texto(linha, "bairro"), cidade=texto(linha, "cidade", True), uf=texto(linha, "uf", True),
            codigo_ibge=texto(linha, "codigo_ibge", True), telefone=texto(linha, "telefone"), email=texto(linha, "email"))
    except ValidationError as exc:
        raise LinhaInvalida(_erros_pydantic(exc))
    coligada = ctx.db.get(Coligada, ctx.coligada_id)
    if entrada.cnpj[:8] != coligada.cnpj[:8]:
        raise LinhaInvalida("cnpj: a raiz (8 primeiros dígitos) deve ser a da coligada")
    return {"entrada": entrada, "codigo_externo": entrada.cnpj}


def _executar_filial(ctx: Ctx, dados: dict):
    e = dados["entrada"]
    existente = ctx.db.scalar(select(Filial).where(Filial.cnpj == e.cnpj))
    if existente:
        if existente.coligada_id != ctx.coligada_id:
            raise LinhaInvalida("cnpj já cadastrado em outra coligada")
        if not ctx.atualizar:
            return existente.id, "FILIAL", "IGNORADA", None
        for campo in ("razao_social", "nome_fantasia", "inscricao_estadual", "inscricao_municipal", "cep", "logradouro",
                      "numero", "bairro", "cidade", "uf", "codigo_ibge", "telefone", "email"):
            setattr(existente, campo, getattr(e, campo))
        return existente.id, "FILIAL", "ATUALIZADA", None
    if ctx.db.scalar(select(Filial.id).where(Filial.coligada_id == ctx.coligada_id, Filial.codigo == e.codigo)):
        raise LinhaInvalida(f"codigo: a filial {e.codigo} já existe com outro CNPJ")
    filial = Filial(**e.model_dump())
    ctx.db.add(filial)
    ctx.db.flush()
    return filial.id, "FILIAL", "CRIADA", None


def _reverter_filial(ctx: Ctx, registro_id: int, dados: dict) -> str:
    filial = ctx.db.get(Filial, registro_id)
    if filial is None:
        return "filial já removida"
    filial.ativa = False
    return f"filial {filial.codigo} inativada"


# ---- plano de contas e centros de custo ----------------------------------------------------------

def _validar_conta(ctx: Ctx, linha: dict) -> dict:
    from app.modules.contabil.schemas import PlanoContaIn
    tipo = (texto(linha, "tipo", True) or "").upper()
    tipo = {"S": "SINTETICA", "A": "ANALITICA"}.get(tipo, tipo)
    natureza = (texto(linha, "natureza", True) or "").upper()
    natureza = {"D": "DEVEDORA", "C": "CREDORA"}.get(natureza, natureza)
    try:
        entrada = PlanoContaIn(codigo=texto(linha, "codigo", True, 30), descricao=texto(linha, "descricao", True, 120),
                               tipo=tipo, natureza=natureza, grupo=(texto(linha, "grupo", True) or "").upper(),
                               grupo_dre=(texto(linha, "grupo_dre") or "").upper() or None,
                               codigo_referencial=texto(linha, "codigo_referencial"),
                               exige_centro_custo=booleano(linha, "exige_centro_custo"))
    except ValidationError as exc:
        raise LinhaInvalida(_erros_pydantic(exc))
    return {"entrada": entrada, "codigo_externo": entrada.codigo}


def _executar_conta(ctx: Ctx, dados: dict):
    e = dados["entrada"]
    existente = ctx.db.scalar(select(PlanoConta).where(PlanoConta.coligada_id == ctx.coligada_id,
                                                       PlanoConta.codigo == e.codigo))
    if existente:
        if not ctx.atualizar:
            return existente.id, "CONTA", "IGNORADA", None
        existente.descricao, existente.codigo_referencial = e.descricao, e.codigo_referencial
        existente.exige_centro_custo = e.exige_centro_custo
        return existente.id, "CONTA", "ATUALIZADA", None
    conta = PlanoConta(coligada_id=ctx.coligada_id, **e.model_dump())
    try:
        contabil.validar_conta(ctx.db, conta, nova=True)  # a conta superior vem antes no arquivo
    except RegraNegocio as exc:
        raise LinhaInvalida(str(exc))
    ctx.db.add(conta)
    ctx.db.flush()
    return conta.id, "CONTA", "CRIADA", None


def _reverter_conta(ctx: Ctx, registro_id: int, dados: dict) -> str:
    conta = ctx.db.get(PlanoConta, registro_id)
    if conta is None:
        return "conta já removida"
    usada = ctx.db.scalar(select(func.count()).select_from(Partida).where(Partida.conta_id == conta.id))
    filhas = ctx.db.scalar(select(func.count()).select_from(PlanoConta).where(
        PlanoConta.coligada_id == conta.coligada_id, PlanoConta.codigo.like(conta.codigo + ".%"), PlanoConta.ativo))
    if usada or filhas:
        conta.ativo = False
        return f"conta {conta.codigo} inativada (tem lançamentos ou subcontas)"
    ctx.db.delete(conta)
    return f"conta {conta.codigo} excluída"


def _validar_centro(ctx: Ctx, linha: dict) -> dict:
    return {"codigo": texto(linha, "codigo", True, 20), "descricao": texto(linha, "descricao", True, 80),
            "ativo": booleano(linha, "ativo", True), "codigo_externo": texto(linha, "codigo")}


def _executar_centro(ctx: Ctx, dados: dict):
    existente = ctx.db.scalar(select(CentroCusto).where(CentroCusto.coligada_id == ctx.coligada_id,
                                                        CentroCusto.codigo == dados["codigo"]))
    if existente:
        if not ctx.atualizar:
            return existente.id, "CENTRO_CUSTO", "IGNORADA", None
        existente.descricao, existente.ativo = dados["descricao"], dados["ativo"]
        return existente.id, "CENTRO_CUSTO", "ATUALIZADA", None
    cc = CentroCusto(coligada_id=ctx.coligada_id, codigo=dados["codigo"], descricao=dados["descricao"], ativo=dados["ativo"])
    ctx.db.add(cc)
    ctx.db.flush()
    return cc.id, "CENTRO_CUSTO", "CRIADA", None


def _reverter_centro(ctx: Ctx, registro_id: int, dados: dict) -> str:
    cc = ctx.db.get(CentroCusto, registro_id)
    if cc is None:
        return "centro de custo já removido"
    cc.ativo = False
    return f"centro de custo {cc.codigo} inativado"


# ---- saldos contábeis de abertura ----------------------------------------------------------------

def _validar_saldo_contabil(ctx: Ctx, linha: dict) -> dict:
    natureza = (texto(linha, "natureza", True) or "").upper()[:1]
    if natureza not in ("D", "C"):
        raise LinhaInvalida("natureza: use D (devedor) ou C (credor)")
    conta = texto(linha, "conta", True)
    contrapartida = texto(linha, "contrapartida", True)
    if conta == contrapartida:
        raise LinhaInvalida("contrapartida: deve ser diferente da conta")
    return {
        "conta_id": _conta_contabil(ctx, conta, "conta"), "contrapartida_id": _conta_contabil(ctx, contrapartida, "contrapartida"),
        "natureza": natureza, "valor": numero(linha, "saldo", True, Decimal("0.01")),
        "data": data(linha, "data_corte", True),
        "centro_custo_id": _por_codigo(ctx, CentroCusto, texto(linha, "centro_custo"), "centro de custo"),
        "filial_id": _filial(ctx, texto(linha, "filial")) if texto(linha, "filial") else ctx.filial_id,
        "codigo_externo": f"{conta}@{data(linha, 'data_corte', True)}",
    }


def _executar_saldo_contabil(ctx: Ctx, dados: dict):
    d, c = (dados["conta_id"], dados["contrapartida_id"]) if dados["natureza"] == "D" else \
        (dados["contrapartida_id"], dados["conta_id"])
    lanc = contabil.lancar(ctx.db, data=dados["data"], historico="Saldo de abertura importado",
                           partidas=[PartidaDados(d, "D", dados["valor"], dados["centro_custo_id"]),
                                     PartidaDados(c, "C", dados["valor"], dados["centro_custo_id"])],
                           filial_id=dados["filial_id"], coligada_id=ctx.coligada_id, origem="IMPORTACAO")
    lanc.origem_id = lanc.id  # a reversão estorna pela origem
    return lanc.id, "LANCAMENTO", "CRIADA", dados["valor"]


def _reverter_lancamento_importado(ctx: Ctx, registro_id: int, dados: dict) -> str:
    lanc = ctx.db.get(Lancamento, registro_id)
    if lanc is None or lanc.estornado:
        return "lançamento já estornado"
    contabil.estornar(ctx.db, lanc)
    return f"lançamento {lanc.numero} estornado por partida inversa"


# ---- regras de tributação -------------------------------------------------------------------------

_CAMPOS_REGRA = ("descricao", "operacao", "prioridade", "uf_destino", "ncm_prefixo", "contribuinte", "cfop_interno",
                 "cfop_interestadual", "cst_icms", "aliq_icms", "red_bc_icms", "mva_st", "aliq_icms_st", "red_bc_st",
                 "cst_ipi", "aliq_ipi", "cst_pis", "aliq_pis", "cst_cofins", "aliq_cofins", "credita_icms",
                 "credita_pis_cofins", "p_cred_sn")


def _validar_regra_fiscal(ctx: Ctx, linha: dict) -> dict:
    from app.modules.fiscal.router import RegraIn
    from app.modules.movimentos.models import TipoMovimento
    valores = {}
    for campo in _CAMPOS_REGRA:
        bruto = linha.get(campo)
        if bruto in (None, ""):
            continue
        if campo in ("credita_icms", "credita_pis_cofins"):
            valores[campo] = booleano(linha, campo, True)
        elif campo in ("prioridade", "contribuinte"):
            valores[campo] = int(numero(linha, campo))
        elif campo.startswith(("aliq", "red_", "mva", "p_cred")):
            valores[campo] = numero(linha, campo)
        else:
            valores[campo] = str(bruto).strip().upper() if campo in ("operacao", "uf_destino") else str(bruto).strip()
    tipo = texto(linha, "tipo_movimento")
    if tipo:
        t = ctx.db.scalar(select(TipoMovimento).where(TipoMovimento.codigo == tipo))
        if t is None:
            raise LinhaInvalida(f"tipo_movimento '{tipo}' não cadastrado")
        valores["tipo_movimento_id"] = t.id
    try:
        entrada = RegraIn(**valores)
    except ValidationError as exc:
        raise LinhaInvalida(_erros_pydantic(exc))
    return {"entrada": entrada, "codigo_externo": f"{entrada.operacao}:{entrada.descricao}"[:80]}


def _executar_regra_fiscal(ctx: Ctx, dados: dict):
    from app.modules.fiscal.models import RegraFiscal
    e = dados["entrada"]
    existente = ctx.db.scalar(select(RegraFiscal).where(RegraFiscal.descricao == e.descricao,
                                                        RegraFiscal.operacao == e.operacao))
    if existente:
        if not ctx.atualizar:
            return existente.id, "REGRA_FISCAL", "IGNORADA", None
        for k, v in e.model_dump().items():
            setattr(existente, k, v)
        return existente.id, "REGRA_FISCAL", "ATUALIZADA", None
    r = RegraFiscal(**e.model_dump())
    ctx.db.add(r)
    ctx.db.flush()
    return r.id, "REGRA_FISCAL", "CRIADA", None


def _reverter_regra_fiscal(ctx: Ctx, registro_id: int, dados: dict) -> str:
    from app.modules.fiscal.models import RegraFiscal
    r = ctx.db.get(RegraFiscal, registro_id)
    if r is None:
        return "regra já removida"
    r.ativo = False
    return f"regra fiscal '{r.descricao}' desativada"


# ---- obrigações acessórias ------------------------------------------------------------------------

def _validar_obrigacao(ctx: Ctx, linha: dict) -> dict:
    from app.modules.fiscal import obrigacoes
    valores = {
        "codigo": (texto(linha, "codigo", True, 20) or "").upper(), "descricao": texto(linha, "descricao", True, 120),
        "esfera": (texto(linha, "esfera") or "FEDERAL").upper(), "periodicidade": (texto(linha, "periodicidade") or "MENSAL").upper(),
        "dia_vencimento": int(numero(linha, "dia_vencimento", True)), "meses_apos": int(numero(linha, "meses_apos") or 1),
        "mes_vencimento": int(numero(linha, "mes_vencimento")) if numero(linha, "mes_vencimento") else None,
        "responsavel_id": _usuario_por_email(ctx, texto(linha, "responsavel")),
    }
    try:
        obrigacoes.validar(valores)
    except RegraNegocio as exc:
        raise LinhaInvalida(str(exc))
    return {**valores, "filial_id": _filial(ctx, texto(linha, "filial")), "codigo_externo": valores["codigo"]}


def _executar_obrigacao(ctx: Ctx, dados: dict):
    from app.modules.fiscal.apuracao_models import ObrigacaoAcessoria
    valores = {k: v for k, v in dados.items() if k != "codigo_externo"}
    existente = ctx.db.scalar(select(ObrigacaoAcessoria).where(ObrigacaoAcessoria.filial_id == dados["filial_id"],
                                                               ObrigacaoAcessoria.codigo == dados["codigo"]))
    if existente:
        if not ctx.atualizar:
            return existente.id, "OBRIGACAO", "IGNORADA", None
        for k, v in valores.items():
            setattr(existente, k, v)
        return existente.id, "OBRIGACAO", "ATUALIZADA", None
    o = ObrigacaoAcessoria(**valores)
    ctx.db.add(o)
    ctx.db.flush()
    return o.id, "OBRIGACAO", "CRIADA", None


def _reverter_obrigacao(ctx: Ctx, registro_id: int, dados: dict) -> str:
    from app.modules.fiscal.apuracao_models import EntregaObrigacao, ObrigacaoAcessoria
    o = ctx.db.get(ObrigacaoAcessoria, registro_id)
    if o is None:
        return "obrigação já removida"
    if ctx.db.scalar(select(func.count()).select_from(EntregaObrigacao).where(EntregaObrigacao.obrigacao_id == o.id)):
        o.ativo = False
        return f"obrigação {o.codigo} desativada (tem entregas)"
    ctx.db.delete(o)
    return f"obrigação {o.codigo} excluída"


# ---- processos de aprovação (alçadas) -------------------------------------------------------------

def _validar_nivel(ctx: Ctx, linha: dict) -> dict:
    from app.modules.cadastros.models import NaturezaFinanceira
    from app.modules.seguranca.models import Perfil
    perfil_codigo, aprovador = texto(linha, "perfil"), texto(linha, "aprovador")
    if bool(perfil_codigo) == bool(aprovador):
        raise LinhaInvalida("informe o perfil ou o aprovador (um dos dois)")
    perfil_id = None
    if perfil_codigo:
        perfil = ctx.db.scalar(select(Perfil).where(Perfil.codigo == perfil_codigo.upper()))
        if perfil is None:
            raise LinhaInvalida(f"perfil '{perfil_codigo}' não cadastrado")
        perfil_id = perfil.id
    minimo = numero(linha, "valor_minimo") or Decimal(0)
    limite = numero(linha, "valor_limite")
    if limite is not None and limite < minimo:
        raise LinhaInvalida("valor_limite menor que valor_minimo")
    sequencia = int(numero(linha, "sequencia", True, Decimal(1)))
    processo = (texto(linha, "processo", True, 30) or "").upper()
    return {
        "processo": processo, "descricao_processo": texto(linha, "descricao_processo") or processo,
        "documento": (texto(linha, "documento") or processo).upper()[:40], "sequencia": sequencia,
        "descricao": texto(linha, "nivel", True, 80), "perfil_id": perfil_id,
        "aprovador_id": _usuario_por_email(ctx, aprovador), "valor_minimo": minimo, "valor_limite": limite,
        "sla_horas": int(numero(linha, "sla_horas")) if numero(linha, "sla_horas") else None,
        "centro_custo_id": _por_codigo(ctx, CentroCusto, texto(linha, "centro_custo"), "centro de custo"),
        "natureza_id": _por_codigo(ctx, NaturezaFinanceira, texto(linha, "natureza"), "natureza"),
        "codigo_externo": f"{processo}#{sequencia}",
    }


def _executar_nivel(ctx: Ctx, dados: dict):
    from app.modules.workflow.models import NivelAlcada, ProcessoWorkflow
    p = ctx.db.scalar(select(ProcessoWorkflow).where(ProcessoWorkflow.codigo == dados["processo"])
                      .order_by(ProcessoWorkflow.versao.desc()))
    if p is None:
        p = ProcessoWorkflow(codigo=dados["processo"], descricao=dados["descricao_processo"][:120],
                             entidade=dados["documento"])
        ctx.db.add(p)
        ctx.db.flush()
    campos = {k: dados[k] for k in ("descricao", "perfil_id", "aprovador_id", "valor_minimo", "valor_limite", "sla_horas",
                                    "centro_custo_id", "natureza_id")}
    nivel = ctx.db.scalar(select(NivelAlcada).where(NivelAlcada.processo_id == p.id, NivelAlcada.coligada_id == ctx.coligada_id,
                                                    NivelAlcada.sequencia == dados["sequencia"]))
    if nivel:
        if not ctx.atualizar:
            return nivel.id, "NIVEL_ALCADA", "IGNORADA", None
        for k, v in campos.items():
            setattr(nivel, k, v)
        nivel.ativo = True
        return nivel.id, "NIVEL_ALCADA", "ATUALIZADA", None
    nivel = NivelAlcada(processo_id=p.id, coligada_id=ctx.coligada_id, sequencia=dados["sequencia"], **campos)
    ctx.db.add(nivel)
    ctx.db.flush()
    return nivel.id, "NIVEL_ALCADA", "CRIADA", None


def _reverter_nivel(ctx: Ctx, registro_id: int, dados: dict) -> str:
    from app.modules.workflow.models import NivelAlcada
    nivel = ctx.db.get(NivelAlcada, registro_id)
    if nivel is None:
        return "nível já removido"
    nivel.ativo = False
    return f"nível {nivel.sequencia} ({nivel.descricao}) desativado"


# ---- configurações (parâmetros) -------------------------------------------------------------------

_BLOQUEADOS_FIN = {"coligada_id"}


def _validar_configuracao(ctx: Ctx, linha: dict) -> dict:
    from app.modules.financeiro.models import ParametroFinanceiro
    modulo = (texto(linha, "modulo", True) or "").upper()
    chave = texto(linha, "chave", True, 60)
    valor = texto(linha, "valor")
    saida = {"modulo": modulo, "chave": chave, "_anterior": linha.get("_anterior"), "codigo_externo": f"{modulo}:{chave}"}
    if modulo == "CONTABIL":
        saida["conta_id"] = _conta_contabil(ctx, valor, f"valor ({chave})")
        saida["chave"] = chave.upper()
    elif modulo == "FINANCEIRO":
        coluna = ParametroFinanceiro.__table__.columns.get(chave)
        if coluna is None or chave in _BLOQUEADOS_FIN:
            raise LinhaInvalida(f"chave: '{chave}' não é parâmetro financeiro")
        tipo = coluna.type.python_type
        if valor in (None, ""):
            if not coluna.nullable:
                raise LinhaInvalida(f"valor: obrigatório para {chave}")
            saida["novo_valor"] = None
        elif tipo is bool:
            saida["novo_valor"] = booleano(linha, "valor")
        elif tipo is int:
            saida["novo_valor"] = int(numero(linha, "valor"))
        elif tipo is Decimal:
            saida["novo_valor"] = numero(linha, "valor")
        else:
            saida["novo_valor"] = valor
    elif modulo == "FISCAL_UF":
        from app.common import UFS
        uf = chave.upper()
        if uf not in UFS:
            raise LinhaInvalida(f"chave: UF '{chave}' inválida")
        aliquota = numero(linha, "valor", True, Decimal("0.01"))
        if aliquota >= 100:
            raise LinhaInvalida("valor: alíquota interna deve ser menor que 100")
        saida.update({"chave": uf, "novo_valor": aliquota, "fcp": numero(linha, "fcp") or Decimal(0)})
    else:
        raise LinhaInvalida("modulo: use CONTABIL (parâmetro → conta), FINANCEIRO (parâmetro) ou FISCAL_UF (alíquota)")
    return saida


def _executar_configuracao(ctx: Ctx, dados: dict):
    """Grava o parâmetro guardando o valor anterior em `_anterior` (a reversão devolve)."""
    if dados["modulo"] == "CONTABIL":
        p = ctx.db.get(ParametroContabil, (ctx.coligada_id, dados["chave"]))
        dados["_anterior"] = p.conta_id if p else None
        if p is None:
            p = ParametroContabil(coligada_id=ctx.coligada_id, chave=dados["chave"], conta_id=dados["conta_id"])
            ctx.db.add(p)
        else:
            p.conta_id = dados["conta_id"]
        ctx.db.flush()
        return dados["conta_id"], "PARAMETRO_CONTABIL", "CRIADA" if dados["_anterior"] is None else "ATUALIZADA", None
    if dados["modulo"] == "FINANCEIRO":
        from app.modules.financeiro import service as financeiro
        p = financeiro.parametros(ctx.db, ctx.coligada_id)
        anterior = getattr(p, dados["chave"])
        dados["_anterior"] = str(anterior) if isinstance(anterior, Decimal) else anterior
        setattr(p, dados["chave"], dados["novo_valor"])
        ctx.db.flush()
        return ctx.coligada_id, "PARAMETRO_FINANCEIRO", "ATUALIZADA", None
    from app.modules.fiscal.models import AliquotaUF
    a = ctx.db.get(AliquotaUF, dados["chave"])
    dados["_anterior"] = {"aliquota": str(a.aliquota_interna), "fcp": str(a.fcp)} if a else None
    if a is None:
        a = AliquotaUF(uf=dados["chave"], aliquota_interna=dados["novo_valor"], fcp=dados["fcp"])
        ctx.db.add(a)
    else:
        a.aliquota_interna, a.fcp = dados["novo_valor"], dados["fcp"]
    ctx.db.flush()
    return None, "ALIQUOTA_UF", "CRIADA" if dados["_anterior"] is None else "ATUALIZADA", None


def _reverter_configuracao(ctx: Ctx, registro_id, dados: dict) -> str:
    anterior = dados.get("_anterior")
    if dados["modulo"] == "CONTABIL":
        p = ctx.db.get(ParametroContabil, (ctx.coligada_id, dados["chave"]))
        if anterior is None:
            if p:
                ctx.db.delete(p)
            return f"parâmetro {dados['chave']} removido"
        p.conta_id = int(anterior)
        return f"parâmetro {dados['chave']} devolvido à conta anterior"
    if dados["modulo"] == "FINANCEIRO":
        from app.modules.financeiro import service as financeiro
        from app.modules.financeiro.models import ParametroFinanceiro
        p = financeiro.parametros(ctx.db, ctx.coligada_id)
        tipo = ParametroFinanceiro.__table__.columns[dados["chave"]].type.python_type
        setattr(p, dados["chave"], None if anterior is None else (Decimal(anterior) if tipo is Decimal else anterior))
        return f"{dados['chave']} devolvido a {anterior}"
    from app.modules.fiscal.models import AliquotaUF
    a = ctx.db.get(AliquotaUF, dados["chave"])
    if anterior is None:
        if a:
            ctx.db.delete(a)
        return f"alíquota de {dados['chave']} removida"
    a.aliquota_interna, a.fcp = Decimal(anterior["aliquota"]), Decimal(anterior["fcp"])
    return f"alíquota de {dados['chave']} devolvida a {anterior['aliquota']}%"


# ---- histórico legado -----------------------------------------------------------------------------

_HIST_FIXOS = {"sistema", "entidade", "chave", "data", "descricao", "valor", "referencia"}


def _validar_historico(ctx: Ctx, linha: dict) -> dict:
    extras = {k: v for k, v in linha.items() if k not in _HIST_FIXOS and not k.startswith("_") and v not in (None, "")}
    return {"sistema": (texto(linha, "sistema", True, 40) or "").upper(), "entidade": (texto(linha, "entidade", True, 40) or "").upper(),
            "chave_externa": texto(linha, "chave", True, 80), "referencia": texto(linha, "referencia", False, 80),
            "data": data(linha, "data"), "descricao": texto(linha, "descricao", True, 300), "valor": numero(linha, "valor"),
            "dados": json.dumps(extras, ensure_ascii=False, default=str), "codigo_externo": texto(linha, "chave")}


def _executar_historico(ctx: Ctx, dados: dict):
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


def _reverter_historico(ctx: Ctx, registro_id: int, dados: dict) -> str:
    from app.modules.importacao.extra_models import HistoricoLegado
    h = ctx.db.get(HistoricoLegado, registro_id)
    if h:
        ctx.db.delete(h)
    return "registro de histórico removido"


# ---- marcações de ponto ---------------------------------------------------------------------------

def _validar_marcacao(ctx: Ctx, linha: dict) -> dict:
    from app.modules.folha.models import Funcionario
    filial_id = _filial(ctx, texto(linha, "filial"))
    cpf = so_alfanumerico(texto(linha, "cpf") or "")
    pis = so_alfanumerico(texto(linha, "pis") or "")
    matricula = texto(linha, "matricula")
    stmt = select(Funcionario).where(Funcionario.filial_id == filial_id)
    if cpf:
        stmt = stmt.where(Funcionario.cpf == cpf[-11:])
    elif pis:
        stmt = stmt.where(Funcionario.pis == pis[-11:])
    elif matricula:
        stmt = stmt.where(Funcionario.matricula == matricula)
    else:
        raise LinhaInvalida("informe cpf, pis ou matricula do funcionário")
    funcionario = ctx.db.scalar(stmt)
    if funcionario is None:
        raise LinhaInvalida(f"funcionário {cpf or pis or matricula} não encontrado na filial")
    bruto = str(linha.get("data_hora") or "").strip()
    quando = None
    for formato in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M:%S",
                    "%d/%m/%Y %H:%M"):
        try:
            quando = datetime.strptime(bruto[:19] if "T" in bruto else bruto, formato)
            break
        except ValueError:
            continue
    if quando is None:
        raise LinhaInvalida(f"data_hora: '{bruto}' inválida (use dd/mm/aaaa hh:mm)")
    if quando > datetime.now():
        raise LinhaInvalida("data_hora: marcação no futuro")
    nsr, rep = texto(linha, "nsr", False, 9), texto(linha, "rep", False, 17)
    if nsr and rep:  # claude-2 — V10 D2: NSR repetido do mesmo REP com outra marcação é recusado
        from app.modules.importacao.extra_models import MarcacaoPonto
        outra = ctx.db.scalar(select(MarcacaoPonto).where(MarcacaoPonto.rep == rep, MarcacaoPonto.nsr == nsr))
        if outra is not None and (outra.funcionario_id != funcionario.id or outra.data_hora != quando):
            raise LinhaInvalida(f"nsr: {nsr} já importado do REP {rep} para outra marcação")
    return {"filial_id": filial_id, "funcionario_id": funcionario.id, "data_hora": quando,
            "nsr": nsr, "rep": rep,
            "origem": "AFD" if linha.get("_afd") else "CSV",
            "codigo_externo": f"{funcionario.id}@{quando:%Y%m%d%H%M%S}"}


def _executar_marcacao(ctx: Ctx, dados: dict):
    from app.modules.importacao.extra_models import MarcacaoPonto
    existente = ctx.db.scalar(select(MarcacaoPonto).where(MarcacaoPonto.funcionario_id == dados["funcionario_id"],
                                                          MarcacaoPonto.data_hora == dados["data_hora"]))
    if existente:
        return existente.id, "MARCACAO_PONTO", "IGNORADA", None
    m = MarcacaoPonto(**{k: v for k, v in dados.items() if k != "codigo_externo"})
    ctx.db.add(m)
    ctx.db.flush()
    return m.id, "MARCACAO_PONTO", "CRIADA", None


def _reverter_marcacao(ctx: Ctx, registro_id: int, dados: dict) -> str:
    from app.modules.importacao.extra_models import MarcacaoPonto
    m = ctx.db.get(MarcacaoPonto, registro_id)
    if m:
        ctx.db.delete(m)
    return "marcação removida"


# ---- NF-e de entrada (XML) ------------------------------------------------------------------------

def _validar_nfe(ctx: Ctx, linha: dict) -> dict:
    from app.modules.fiscal import entradas_xml
    xml = linha.get("xml") or ""
    if not xml:
        raise LinhaInvalida("xml: vazio")
    try:
        cab = entradas_xml._cabecalho(xml.encode())
    except RegraNegocio as exc:
        raise LinhaInvalida(str(exc))
    filial = ctx.db.get(Filial, ctx.filial_id)
    if cab["destinatario"] != filial.cnpj:
        raise LinhaInvalida(f"NF-e destinada a {cab['destinatario']}, não à filial {filial.cnpj}")
    return {"xml": xml, "arquivo": linha.get("arquivo"), "chave": cab["chave"], "valor": cab["valor"],
            "codigo_externo": cab["chave"]}


def _executar_nfe(ctx: Ctx, dados: dict):
    from app.modules.fiscal import entradas_xml
    from app.modules.fiscal.apuracao_models import EntradaXml
    existente = ctx.db.scalar(select(EntradaXml).where(EntradaXml.chave == dados["chave"]))
    if existente:
        return existente.id, "ENTRADA_XML", "IGNORADA", None
    filial = ctx.db.get(Filial, ctx.filial_id)
    try:
        e = entradas_xml.receber(ctx.db, filial, dados["xml"].encode(), "IMPORTACAO")
        if e.estado == "CLASSIFICADA":
            entradas_xml.escriturar(ctx.db, filial, e)
    except RegraNegocio as exc:
        raise LinhaInvalida(str(exc))
    return e.id, "ENTRADA_XML", "CRIADA", dados["valor"]


def _reverter_nfe(ctx: Ctx, registro_id: int, dados: dict) -> str:
    from app.modules.fiscal.apuracao_models import EntradaXml
    from app.modules.movimentos import service as movimentos
    from app.modules.movimentos.models import Movimento
    e = ctx.db.get(EntradaXml, registro_id)
    if e is None:
        return "entrada já removida"
    if e.movimento_id:
        mov = ctx.db.get(Movimento, e.movimento_id)
        if mov and mov.status != "CANCELADO":
            movimentos.cancelar(ctx.db, ctx.db.get(Filial, e.filial_id), mov, "Reversão da carga de XML")
    e.estado, e.motivo = "REJEITADA", "Carga de importação revertida"
    return f"NF-e {e.numero} de {e.emitente_nome}: {'movimento cancelado e ' if e.movimento_id else ''}entrada rejeitada"


# ---- registro -------------------------------------------------------------------------------------

ENTIDADES.update({e.chave: e for e in [
    Entidade(chave="FILIAIS", nome="Empresas e filiais", modos=(OPERACIONAL,),
             descricao="Filiais da coligada (CNPJ com a raiz da coligada); deduplica pelo CNPJ",
             colunas=[Coluna("codigo", True), Coluna("razao_social", True), Coluna("cnpj", True), Coluna("uf", True),
                      Coluna("cidade", True), Coluna("codigo_ibge", True), Coluna("nome_fantasia"),
                      Coluna("inscricao_estadual"), Coluna("inscricao_municipal"), Coluna("crt", tipo="numero"),
                      Coluna("regime_pis_cofins"), Coluna("cep"), Coluna("logradouro"), Coluna("numero"),
                      Coluna("bairro"), Coluna("telefone"), Coluna("email")],
             validar=_validar_filial, executar=_executar_filial, reverter=_reverter_filial,
             chave_externa=lambda d: d.get("codigo_externo")),
    Entidade(chave="PLANO_CONTAS", nome="Plano de contas", modos=(OPERACIONAL,),
             descricao="Contas na ordem do arquivo (a superior antes da subconta); tipo S/A e natureza D/C",
             colunas=[Coluna("codigo", True), Coluna("descricao", True), Coluna("tipo", True), Coluna("natureza", True),
                      Coluna("grupo", True), Coluna("grupo_dre"), Coluna("codigo_referencial"),
                      Coluna("exige_centro_custo", tipo="bool")],
             validar=_validar_conta, executar=_executar_conta, reverter=_reverter_conta,
             chave_externa=lambda d: d.get("codigo_externo")),
    Entidade(chave="CENTROS_CUSTO", nome="Centros de custo", modos=(OPERACIONAL,), descricao="Deduplica pelo código",
             colunas=[Coluna("codigo", True), Coluna("descricao", True), Coluna("ativo", tipo="bool")],
             validar=_validar_centro, executar=_executar_centro, reverter=_reverter_centro,
             chave_externa=lambda d: d.get("codigo_externo")),
    Entidade(chave="SALDOS_CONTABEIS", nome="Saldos contábeis de abertura", modos=(ABERTURA, HISTORICA),
             descricao="Um lançamento por conta contra a contrapartida de abertura, na data de corte",
             colunas=[Coluna("conta", True), Coluna("saldo", True, "numero"), Coluna("natureza", True),
                      Coluna("data_corte", True, "data"), Coluna("contrapartida", True), Coluna("centro_custo"),
                      Coluna("filial")],
             validar=_validar_saldo_contabil, executar=_executar_saldo_contabil, reverter=_reverter_lancamento_importado,
             chave_externa=lambda d: d.get("codigo_externo")),
    Entidade(chave="REGRAS_FISCAIS", nome="Regras de tributação", modos=(OPERACIONAL,),
             descricao="Mesma validação da tela (CFOP × operação, CST × alíquotas); chave: operação + descrição",
             colunas=[Coluna("descricao", True), Coluna("operacao", True), Coluna("cfop_interno", True),
                      Coluna("cfop_interestadual", True), Coluna("cst_icms", True), Coluna("tipo_movimento"),
                      Coluna("uf_destino"), Coluna("ncm_prefixo"), Coluna("contribuinte", tipo="numero"),
                      Coluna("prioridade", tipo="numero"), Coluna("aliq_icms", tipo="numero"),
                      Coluna("red_bc_icms", tipo="numero"), Coluna("mva_st", tipo="numero"),
                      Coluna("aliq_icms_st", tipo="numero"), Coluna("cst_ipi"), Coluna("aliq_ipi", tipo="numero"),
                      Coluna("cst_pis"), Coluna("aliq_pis", tipo="numero"), Coluna("cst_cofins"),
                      Coluna("aliq_cofins", tipo="numero"), Coluna("credita_icms", tipo="bool"),
                      Coluna("credita_pis_cofins", tipo="bool")],
             validar=_validar_regra_fiscal, executar=_executar_regra_fiscal, reverter=_reverter_regra_fiscal,
             chave_externa=lambda d: d.get("codigo_externo")),
    Entidade(chave="OBRIGACOES", nome="Obrigações acessórias", modos=(OPERACIONAL,),
             descricao="Calendário de declarações por filial (prazo pelo dia e meses após a competência)",
             colunas=[Coluna("codigo", True), Coluna("descricao", True), Coluna("dia_vencimento", True, "numero"),
                      Coluna("esfera"), Coluna("periodicidade"), Coluna("meses_apos", tipo="numero"),
                      Coluna("mes_vencimento", tipo="numero"), Coluna("responsavel"), Coluna("filial")],
             validar=_validar_obrigacao, executar=_executar_obrigacao, reverter=_reverter_obrigacao,
             chave_externa=lambda d: d.get("codigo_externo")),
    Entidade(chave="PROCESSOS", nome="Processos de aprovação (alçadas)", modos=(OPERACIONAL,),
             descricao="Uma linha por nível: processo, sequência, faixa de valor e perfil ou aprovador",
             colunas=[Coluna("processo", True), Coluna("sequencia", True, "numero"), Coluna("nivel", True),
                      Coluna("perfil"), Coluna("aprovador"), Coluna("valor_minimo", tipo="numero"),
                      Coluna("valor_limite", tipo="numero"), Coluna("descricao_processo"), Coluna("documento"),
                      Coluna("sla_horas", tipo="numero"), Coluna("centro_custo"), Coluna("natureza")],
             validar=_validar_nivel, executar=_executar_nivel, reverter=_reverter_nivel,
             chave_externa=lambda d: d.get("codigo_externo")),
    Entidade(chave="CONFIGURACOES", nome="Configurações e parâmetros", modos=(OPERACIONAL,),
             descricao="CONTABIL (parâmetro → conta), FINANCEIRO (parâmetro) e FISCAL_UF (alíquota interna); a "
                       "reversão devolve o valor anterior",
             colunas=[Coluna("modulo", True), Coluna("chave", True), Coluna("valor"), Coluna("fcp", tipo="numero")],
             validar=_validar_configuracao, executar=_executar_configuracao, reverter=_reverter_configuracao,
             chave_externa=lambda d: d.get("codigo_externo"), reverte_atualizacao=True),
    Entidade(chave="HISTORICO_LEGADO", nome="Histórico do sistema legado", modos=(HISTORICA,),
             descricao="Guardado só para consulta (não vira movimento); colunas extras vão para os detalhes",
             colunas=[Coluna("sistema", True), Coluna("entidade", True), Coluna("chave", True),
                      Coluna("descricao", True), Coluna("data", tipo="data"), Coluna("valor", tipo="numero"),
                      Coluna("referencia")],
             validar=_validar_historico, executar=_executar_historico, reverter=_reverter_historico,
             chave_externa=lambda d: d.get("codigo_externo")),
    Entidade(chave="MARCACOES_PONTO", nome="Marcações de ponto", modos=(OPERACIONAL, HISTORICA), exige_filial=True,
             descricao="AFD do relógio (Portaria 671 ou 1510) ou planilha; funcionário pelo CPF, PIS ou matrícula",
             colunas=[Coluna("data_hora", True), Coluna("cpf"), Coluna("pis"), Coluna("matricula"), Coluna("nsr"),
                      Coluna("rep"), Coluna("filial")],
             validar=_validar_marcacao, executar=_executar_marcacao, reverter=_reverter_marcacao,
             chave_externa=lambda d: d.get("codigo_externo")),
    Entidade(chave="NFE_ENTRADA", nome="NF-e de entrada (XML)", modos=(OPERACIONAL,), exige_filial=True,
             descricao="XML avulso ou ZIP: cada nota entra na fila de entrada e é escriturada se não tiver pendência",
             colunas=[Coluna("xml", True), Coluna("arquivo")],
             validar=_validar_nfe, executar=_executar_nfe, reverter=_reverter_nfe,
             chave_externa=lambda d: d.get("codigo_externo")),
]})
