"""Modelos com variáveis e geração automática a partir dos dados do ERP (ERP-0399 e ERP-0400).

O corpo usa marcadores `{{ nome }}`. Cada variável declara a fonte (um campo do cadastro de origem ou MANUAL),
se é obrigatória e o formato. Toda variável usada precisa estar declarada e vice-versa. A geração usa sempre a
última revisão aprovada (fotografia imutável), lê os dados dos outros módulos só para consulta e grava o
resultado como documento da biblioteca, com versão, hash SHA-256 e classe de temporalidade do modelo.
"""
import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select

from app.common import RegraNegocio, so_digitos
from app.modules.core.models import Coligada, Filial
from app.modules.documentos import pdf, service, temporalidade
from app.modules.documentos.models import Geracao, Modelo, RevisaoModelo
from app.modules.documentos.schemas import DocumentoIn

MARCADOR = re.compile(r"\{\{\s*([a-z][a-z0-9_]*)\s*\}\}")
ENTIDADES = ("LIVRE", "PARCEIRO", "FUNCIONARIO", "TITULO", "MOVIMENTO")
FORMATOS = ("TEXTO", "MAIUSCULO", "DATA", "MOEDA", "MOEDA_EXTENSO", "NUMERO", "CPF_CNPJ")

_EMPRESA = ["empresa.razao_social", "empresa.nome_fantasia", "empresa.cnpj", "filial.razao_social", "filial.cnpj",
            "filial.endereco", "filial.cidade", "filial.uf", "sistema.data_atual", "sistema.cidade_data"]
_PARCEIRO = ["parceiro.nome", "parceiro.nome_fantasia", "parceiro.cpf_cnpj", "parceiro.email", "parceiro.telefone",
             "parceiro.endereco", "parceiro.cidade", "parceiro.uf"]
FONTES = {
    "LIVRE": _EMPRESA,
    "PARCEIRO": _EMPRESA + _PARCEIRO,
    "FUNCIONARIO": _EMPRESA + ["funcionario.nome", "funcionario.cpf", "funcionario.matricula", "funcionario.cargo",
                               "funcionario.departamento", "funcionario.data_admissao", "funcionario.salario"],
    "TITULO": _EMPRESA + _PARCEIRO + ["titulo.numero", "titulo.parcela", "titulo.tipo", "titulo.emissao",
                                      "titulo.vencimento", "titulo.valor", "titulo.saldo", "titulo.valor_baixado",
                                      "titulo.data_baixa"],
    "MOVIMENTO": _EMPRESA + _PARCEIRO + ["movimento.numero", "movimento.serie", "movimento.data_emissao",
                                         "movimento.valor_total", "movimento.chave_acesso", "movimento.observacao"],
}


# ---- formatação -----------------------------------------------------------------------------------

_UNIDADES = ["", "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez", "onze", "doze",
             "treze", "quatorze", "quinze", "dezesseis", "dezessete", "dezoito", "dezenove"]
_DEZENAS = ["", "", "vinte", "trinta", "quarenta", "cinquenta", "sessenta", "setenta", "oitenta", "noventa"]
_CENTENAS = ["", "cento", "duzentos", "trezentos", "quatrocentos", "quinhentos", "seiscentos", "setecentos",
             "oitocentos", "novecentos"]


def _ate_mil(n: int) -> str:
    if n == 100:
        return "cem"
    partes = []
    c, resto = divmod(n, 100)
    if c:
        partes.append(_CENTENAS[c])
    if resto < 20:
        if resto:
            partes.append(_UNIDADES[resto])
    else:
        d, u = divmod(resto, 10)
        partes.append(_DEZENAS[d] + (f" e {_UNIDADES[u]}" if u else ""))
    return " e ".join(partes)


def _inteiro_extenso(n: int) -> str:
    if n == 0:
        return "zero"
    escalas = [("", ""), ("mil", "mil"), ("milhão", "milhões"), ("bilhão", "bilhões")]
    grupos, i = [], 0
    while n:
        n, g = divmod(n, 1000)
        grupos.append((g, i))
        i += 1
    partes = []
    for g, i in reversed(grupos):
        if not g:
            continue
        if i == 0:
            partes.append((g, i, _ate_mil(g)))
        elif i == 1:
            partes.append((g, i, "mil" if g == 1 else f"{_ate_mil(g)} mil"))
        else:
            sing, plur = escalas[i]
            partes.append((g, i, f"{_ate_mil(g)} {sing if g == 1 else plur}"))
    texto, anterior = partes[0][2], partes[0][1]
    for g, i, trecho in partes[1:]:
        texto += (" e " if g < 100 or g % 100 == 0 else (" " if anterior == 1 else ", ")) + trecho
        anterior = i
    return texto


def extenso_reais(valor: Decimal) -> str:
    valor = Decimal(valor).quantize(Decimal("0.01"))
    if valor < 0:
        raise RegraNegocio("Valor por extenso não aceita valor negativo")
    reais, centavos = divmod(int(valor * 100), 100)
    partes = []
    if reais:
        moeda = "real" if reais == 1 else ("de reais" if reais % 1_000_000 == 0 else "reais")
        partes.append(f"{_inteiro_extenso(reais)} {moeda}")
    if centavos:
        partes.append(f"{_inteiro_extenso(centavos)} {'centavo' if centavos == 1 else 'centavos'}")
    return " e ".join(partes) or "zero real"


def _moeda(v: Decimal) -> str:
    return "R$ " + f"{Decimal(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _documento(v: str) -> str:
    d = so_digitos(v)
    if len(d) == 11:
        return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"
    if len(d) == 14:
        return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"
    return v


def formatar(valor, formato: str) -> str:
    if valor is None or valor == "":
        return ""
    try:
        if formato == "DATA":
            if isinstance(valor, str):
                valor = date.fromisoformat(valor[:10])
            return valor.strftime("%d/%m/%Y")
        if formato in ("MOEDA", "MOEDA_EXTENSO", "NUMERO"):
            numero = Decimal(str(valor).replace(",", ".")) if isinstance(valor, str) else Decimal(valor)
            if formato == "MOEDA":
                return _moeda(numero)
            if formato == "MOEDA_EXTENSO":
                return f"{_moeda(numero)} ({extenso_reais(numero)})"
            return f"{numero:,}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (ValueError, InvalidOperation):
        raise RegraNegocio(f"Valor '{valor}' incompatível com o formato {formato}") from None
    if formato == "CPF_CNPJ":
        return _documento(str(valor))
    if formato == "MAIUSCULO":
        return str(valor).upper()
    if isinstance(valor, (date, datetime)):
        return valor.strftime("%d/%m/%Y")
    return str(valor)


# ---- modelos --------------------------------------------------------------------------------------

def obter(db, id: int, coligada_id: int) -> Modelo:
    m = db.get(Modelo, id)
    if m is None or m.coligada_id != coligada_id:
        raise HTTPException(404, "Modelo não encontrado")
    return m


def validar_definicao(entidade: str, corpo: str, variaveis: list[dict]):
    nomes = [v["nome"] for v in variaveis]
    repetidos = {n for n in nomes if nomes.count(n) > 1}
    if repetidos:
        raise RegraNegocio(f"Variável declarada mais de uma vez: {', '.join(sorted(repetidos))}")
    usados = set(MARCADOR.findall(corpo))
    if not usados:
        raise RegraNegocio("O corpo do modelo não tem nenhum campo de mesclagem {{ variavel }}")
    faltando = usados - set(nomes)
    if faltando:
        raise RegraNegocio(f"Campos usados no corpo e não declarados: {', '.join(sorted(faltando))}")
    sobrando = set(nomes) - usados
    if sobrando:
        raise RegraNegocio(f"Variáveis declaradas e não usadas no corpo: {', '.join(sorted(sobrando))}")
    if re.search(r"\{\{(?!\s*[a-z][a-z0-9_]*\s*\}\})", corpo):
        raise RegraNegocio("Há marcador malformado no corpo; use {{ nome_da_variavel }} em minúsculas")
    for v in variaveis:
        if v["fonte_dado"] != "MANUAL" and v["fonte_dado"] not in FONTES[entidade]:
            raise RegraNegocio(f"Fonte '{v['fonte_dado']}' não existe para a origem {entidade}")


def salvar(db, ctx, dados, modelo: Modelo | None = None) -> Modelo:
    if modelo and modelo.estado != "RASCUNHO":
        raise RegraNegocio("Somente modelo em rascunho pode ser alterado; abra uma nova revisão")
    variaveis = [v.model_dump() for v in dados.variaveis]
    validar_definicao(dados.entidade_origem, dados.corpo, variaveis)
    if dados.classe_id:
        temporalidade.obter_classe(db, dados.classe_id, ctx.coligada.id)
    repetido = db.scalar(select(Modelo.id).where(Modelo.coligada_id == ctx.coligada.id, Modelo.codigo == dados.codigo))
    if repetido and (modelo is None or repetido != modelo.id):
        raise RegraNegocio("Já existe modelo com este código")
    valores = {**dados.model_dump(exclude={"variaveis"}), "variaveis": variaveis}
    if modelo is None:
        modelo = Modelo(coligada_id=ctx.coligada.id, criado_por=ctx.usuario.id, **valores)
        db.add(modelo)
    else:
        for k, v in valores.items():
            setattr(modelo, k, v)
    db.flush()
    return modelo


def transicao(db, ctx, modelo: Modelo, acao: str, motivo: str):
    if acao == "enviar":
        if modelo.estado != "RASCUNHO":
            raise RegraNegocio("Só modelo em rascunho vai para aprovação")
        validar_definicao(modelo.entidade_origem, modelo.corpo, modelo.variaveis)
        modelo.estado, modelo.enviado_por = "EM_APROVACAO", ctx.usuario.id
    elif acao in ("aprovar", "devolver"):
        if modelo.estado != "EM_APROVACAO":
            raise RegraNegocio("Modelo não está em aprovação")
        if ctx.usuario.id in (modelo.enviado_por, modelo.criado_por):
            raise RegraNegocio("O modelo deve ser aprovado por outra pessoa, diferente de quem o elaborou")
        if acao == "devolver":
            modelo.estado = "RASCUNHO"
        else:
            momento = service.agora()
            conteudo = f"{modelo.corpo}|{modelo.variaveis}|{modelo.tipo_saida}|{modelo.usar_logo}"
            db.add(RevisaoModelo(modelo_id=modelo.id, revisao=modelo.revisao, nome=modelo.nome, corpo=modelo.corpo,
                                 variaveis=modelo.variaveis, tipo_saida=modelo.tipo_saida, usar_logo=modelo.usar_logo,
                                 sha256=sha256(conteudo.encode()).hexdigest(), aprovado_por=ctx.usuario.id,
                                 aprovado_em=momento))
            modelo.estado, modelo.revisao_aprovada = "APROVADO", modelo.revisao
            modelo.aprovado_por, modelo.aprovado_em = ctx.usuario.id, momento
    elif acao == "nova-revisao":
        if modelo.estado != "APROVADO":
            raise RegraNegocio("Nova revisão parte de um modelo aprovado")
        modelo.revisao += 1
        modelo.estado, modelo.enviado_por = "RASCUNHO", None
    elif acao == "inativar":
        if modelo.estado == "INATIVO":
            raise RegraNegocio("Modelo já está inativo")
        modelo.estado = "INATIVO"
    elif acao == "reativar":
        if modelo.estado != "INATIVO":
            raise RegraNegocio("Somente modelo inativo pode ser reativado")
        modelo.estado = "APROVADO" if modelo.revisao_aprovada == modelo.revisao else "RASCUNHO"
    else:
        raise RegraNegocio("Ação desconhecida")
    modelo.observacao = motivo
    return modelo


def revisao_vigente(db, modelo: Modelo) -> RevisaoModelo:
    if modelo.estado == "INATIVO":
        raise RegraNegocio("Modelo inativo não gera documentos")
    if not modelo.revisao_aprovada:
        raise RegraNegocio("Modelo sem revisão aprovada; aprove o modelo antes de gerar documentos")
    return db.scalar(select(RevisaoModelo).where(RevisaoModelo.modelo_id == modelo.id,
                                                 RevisaoModelo.revisao == modelo.revisao_aprovada))


# ---- dados de origem (somente leitura nos outros módulos) ------------------------------------------

def _endereco(o) -> str:
    partes = [getattr(o, "logradouro", None), getattr(o, "numero", None), getattr(o, "bairro", None)]
    return ", ".join(p for p in partes if p)


def _dados_parceiro(p) -> dict:
    return {"parceiro.nome": p.nome, "parceiro.nome_fantasia": p.nome_fantasia, "parceiro.cpf_cnpj": p.cpf_cnpj,
            "parceiro.email": p.email, "parceiro.telefone": p.telefone, "parceiro.endereco": _endereco(p),
            "parceiro.cidade": p.cidade, "parceiro.uf": p.uf}


def _parceiro_visivel(db, ctx, parceiro_id):
    from app.modules.cadastros.models import Parceiro
    p = db.get(Parceiro, parceiro_id) if parceiro_id else None
    if p is None or (p.coligada_id is not None and p.coligada_id != ctx.coligada.id):
        raise HTTPException(404, "Parceiro de origem não encontrado")
    return p


def dados_origem(db, ctx, entidade: str, origem_id: int | None) -> tuple[dict, str]:
    """(valores por fonte, referência legível) para a origem escolhida."""
    filial = ctx.exigir_filial()
    coligada = db.get(Coligada, ctx.coligada.id)
    hoje = date.today()
    valores = {"empresa.razao_social": coligada.razao_social, "empresa.nome_fantasia": coligada.nome_fantasia,
               "empresa.cnpj": coligada.cnpj, "filial.razao_social": filial.razao_social, "filial.cnpj": filial.cnpj,
               "filial.endereco": _endereco(filial), "filial.cidade": filial.cidade, "filial.uf": filial.uf,
               "sistema.data_atual": hoje,
               "sistema.cidade_data": f"{filial.cidade}/{filial.uf}, {hoje:%d/%m/%Y}"}
    if entidade == "LIVRE":
        return valores, "livre"
    if not origem_id:
        raise RegraNegocio(f"Informe o registro de origem ({entidade.lower()}) para gerar este modelo")
    if entidade == "PARCEIRO":
        p = _parceiro_visivel(db, ctx, origem_id)
        return {**valores, **_dados_parceiro(p)}, p.nome
    if entidade == "FUNCIONARIO":
        from app.modules.folha.models import Funcionario
        f = db.get(Funcionario, origem_id)
        if f is None or f.filial_id not in ctx.filiais_ids:
            raise HTTPException(404, "Funcionário de origem não encontrado")
        valores.update({"funcionario.nome": f.nome, "funcionario.cpf": f.cpf, "funcionario.matricula": f.matricula,
                        "funcionario.cargo": f.cargo.descricao if f.cargo else "",
                        "funcionario.departamento": f.departamento.descricao if f.departamento else "",
                        "funcionario.data_admissao": f.data_admissao, "funcionario.salario": f.salario})
        return valores, f"{f.matricula} {f.nome}"
    if entidade == "TITULO":
        from app.modules.financeiro.models import Titulo
        t = db.get(Titulo, origem_id)
        if t is None or t.filial_id not in ctx.filiais_ids:
            raise HTTPException(404, "Título de origem não encontrado")
        valores.update(_dados_parceiro(_parceiro_visivel(db, ctx, t.parceiro_id)))
        valores.update({"titulo.numero": t.numero, "titulo.parcela": t.parcela, "titulo.tipo": t.tipo,
                        "titulo.emissao": t.emissao, "titulo.vencimento": t.vencimento, "titulo.valor": t.valor,
                        "titulo.saldo": t.saldo, "titulo.valor_baixado": t.valor_baixado,
                        "titulo.data_baixa": t.data_baixa})
        return valores, f"título {t.numero}/{t.parcela}"
    if entidade == "MOVIMENTO":
        from app.modules.movimentos.models import Movimento
        m = db.get(Movimento, origem_id)
        if m is None or m.filial_id not in ctx.filiais_ids:
            raise HTTPException(404, "Movimento de origem não encontrado")
        if m.parceiro_id:
            valores.update(_dados_parceiro(_parceiro_visivel(db, ctx, m.parceiro_id)))
        valores.update({"movimento.numero": m.numero, "movimento.serie": m.serie,
                        "movimento.data_emissao": m.data_emissao, "movimento.valor_total": m.valor_total,
                        "movimento.chave_acesso": m.chave_acesso, "movimento.observacao": m.observacao})
        return valores, f"movimento {m.numero or m.id}"
    raise RegraNegocio("Entidade de origem desconhecida")


def mesclar(rev: RevisaoModelo, entidade: str, fontes: dict, manuais: dict) -> tuple[str, dict]:
    resolvidos, faltando = {}, []
    for v in rev.variaveis:
        bruto = manuais.get(v["nome"]) if v["fonte_dado"] == "MANUAL" else fontes.get(v["fonte_dado"])
        if v["fonte_dado"] != "MANUAL" and manuais.get(v["nome"]) not in (None, ""):
            bruto = manuais[v["nome"]]  # complemento manual sobrepõe o dado vazio da origem
        texto = formatar(bruto, v["formato"])
        if v["obrigatorio"] and not texto.strip():
            faltando.append(v["nome"])
        resolvidos[v["nome"]] = texto
    if faltando:
        raise RegraNegocio(f"Variáveis obrigatórias sem valor: {', '.join(faltando)}")
    corpo = MARCADOR.sub(lambda m: resolvidos.get(m.group(1), ""), rev.corpo)
    return corpo, resolvidos


def previa(db, ctx, modelo: Modelo, origem_id: int | None, manuais: dict) -> dict:
    rev = revisao_vigente(db, modelo)
    fontes, referencia = dados_origem(db, ctx, modelo.entidade_origem, origem_id)
    corpo, resolvidos = mesclar(rev, modelo.entidade_origem, fontes, manuais)
    return {"revisao": rev.revisao, "referencia": referencia, "valores": resolvidos, "texto": corpo}


def gerar(db, ctx, modelo: Modelo, origem_id: int | None, manuais: dict, lote: str | None = None) -> Geracao:
    rev = revisao_vigente(db, modelo)
    fontes, referencia = dados_origem(db, ctx, modelo.entidade_origem, origem_id)
    corpo, resolvidos = mesclar(rev, modelo.entidade_origem, fontes, manuais)
    coligada = db.get(Coligada, ctx.coligada.id)
    cabecalho = f"{coligada.razao_social} — CNPJ {_documento(coligada.cnpj)}" if rev.usar_logo else ""
    rodape = f"Gerado em {service.agora():%d/%m/%Y %H:%M} UTC · modelo {modelo.codigo} revisão {rev.revisao}"
    if rev.tipo_saida == "PDF":
        conteudo = pdf.montar(rev.nome, cabecalho=cabecalho, paragrafos=corpo.split("\n\n"), rodape=rodape)
        ext = "pdf"
    else:
        conteudo = "\n\n".join(p for p in (cabecalho, rev.nome.upper(), corpo, rodape) if p).encode("utf-8")
        ext = "txt"
    classe = temporalidade.obter_classe(db, modelo.classe_id, ctx.coligada.id) if modelo.classe_id else None
    reter = date.today() + timedelta(days=5 * 365 + 1)
    doc = service.salvar(db, ctx, DocumentoIn(
        titulo=f"{rev.nome} — {referencia}"[:180], tipo=modelo.documento_tipo[:60], area="Gerado por modelo",
        tags=f"modelo:{modelo.codigo}"[:255], classificacao=modelo.classificacao, reter_ate=reter,
        base_retencao="Prazo padrão de 5 anos para documento gerado"))
    nome = f"{modelo.codigo.lower()}-{origem_id or 'livre'}-{doc.id}.{ext}"
    v = service.adicionar_versao(db, doc, ctx.usuario.id, nome, conteudo,
                                 f"Gerado pelo modelo {modelo.codigo} revisão {rev.revisao}")
    if classe:
        temporalidade.aplicar_classe(db, doc, classe, ctx.usuario.id, "Classe definida no modelo")
    g = Geracao(coligada_id=ctx.coligada.id, filial_id=doc.filial_id, modelo_id=modelo.id, revisao=rev.revisao,
                entidade_origem=modelo.entidade_origem, origem_id=origem_id, lote=lote,
                dados_entrada={"valores": resolvidos, "manuais": {k: str(x) for k, x in manuais.items()}},
                documento_id=doc.id, arquivo_nome=nome, sha256=v.sha256, resultado="GERADO",
                mensagem=f"Documento #{doc.id} criado na biblioteca", responsavel_id=ctx.usuario.id,
                data=service.agora())
    db.add(g)
    db.flush()
    return g


def gerar_lote(db, ctx, modelo: Modelo, origem_ids: list[int], manuais: dict) -> list[Geracao]:
    """Cada origem roda isolada: o erro de uma vira execução com resultado ERRO, sem desfazer as outras."""
    revisao_vigente(db, modelo)
    lote = uuid4().hex
    execucoes = []
    for origem_id in dict.fromkeys(origem_ids):
        ponto = db.begin_nested()
        try:
            execucoes.append(gerar(db, ctx, modelo, origem_id, manuais, lote))
            ponto.commit()
        except (RegraNegocio, HTTPException) as exc:
            ponto.rollback()
            erro = Geracao(coligada_id=ctx.coligada.id, filial_id=ctx.exigir_filial().id, modelo_id=modelo.id,
                           revisao=modelo.revisao_aprovada, entidade_origem=modelo.entidade_origem,
                           origem_id=origem_id, lote=lote, dados_entrada={}, resultado="ERRO",
                           mensagem=str(getattr(exc, "detail", exc)), responsavel_id=ctx.usuario.id,
                           data=service.agora())
            db.add(erro)
            db.flush()
            execucoes.append(erro)
    return execucoes
