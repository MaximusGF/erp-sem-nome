"""Importação de bens (caderno de importações: "patrimônio").

CSV (separador `;` ou `,`) com cabeçalho. Cada linha passa pela mesma validação do cadastro do bem (`BemIn`) e
pelas regras de abertura abaixo, dentro de um ponto de salvamento: a linha com erro é rejeitada e as outras seguem.
Na simulação, tudo é desfeito no fim e só o resultado por linha fica registrado.

Colunas: plaqueta*, descricao*, grupo* (código do grupo patrimonial), data_aquisicao*, valor_aquisicao*,
data_inicio_depreciacao, valor_residual, taxa_anual, fornecedor_cpf_cnpj, numero_nota, centro_custo, localizacao,
responsavel, numero_serie, depreciacao_acumulada e data_corte (saldo de abertura vindo do sistema anterior).

A carga não contabiliza: o saldo das contas do imobilizado vem do balanço de abertura. O bem passa a depreciar
no cálculo seguinte à data de corte.
"""
import csv
import io
import json
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, so_alfanumerico, ultimo_dia_mes
from app.modules.cadastros.models import Parceiro
from app.modules.contabil.models import CentroCusto
from app.modules.patrimonio import service as dep
from app.modules.patrimonio.models import Bem, GrupoPatrimonial
from app.modules.patrimonio.models_gestao import BemInfo, HistoricoValor, ImportacaoPatrimonio, SaldoInicialBem

ORIGEM = "PAT_IMPORTACAO"
COLUNAS = ["plaqueta", "descricao", "grupo", "data_aquisicao", "valor_aquisicao", "data_inicio_depreciacao",
           "valor_residual", "taxa_anual", "fornecedor_cpf_cnpj", "numero_nota", "centro_custo", "localizacao",
           "responsavel", "numero_serie", "depreciacao_acumulada", "data_corte"]
OBRIGATORIAS = {"plaqueta", "descricao", "grupo", "data_aquisicao", "valor_aquisicao"}


def _data(v: str | None, campo: str) -> date | None:
    if not v:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(v, fmt).date()
        except ValueError:
            continue
    raise RegraNegocio(f"{campo}: data inválida '{v}' (use AAAA-MM-DD ou DD/MM/AAAA)")


def _numero(v: str | None, campo: str) -> Decimal | None:
    if not v:
        return None
    texto = v.replace(" ", "")
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    try:
        return Decimal(texto)
    except InvalidOperation:
        raise RegraNegocio(f"{campo}: número inválido '{v}'")


def _ler(conteudo: str) -> list[dict]:
    texto = conteudo.lstrip("﻿")
    primeira = texto.splitlines()[0] if texto.splitlines() else ""
    sep = ";" if primeira.count(";") >= primeira.count(",") else ","
    leitor = csv.DictReader(io.StringIO(texto), delimiter=sep)
    cabecalho = [c.strip().lower() for c in (leitor.fieldnames or [])]
    faltando = OBRIGATORIAS - set(cabecalho)
    if faltando:
        raise RegraNegocio(f"Colunas obrigatórias ausentes: {', '.join(sorted(faltando))}")
    desconhecidas = set(cabecalho) - set(COLUNAS)
    if desconhecidas:
        raise RegraNegocio(f"Colunas desconhecidas: {', '.join(sorted(desconhecidas))}")
    linhas = []
    for bruta in leitor:
        linha = {(k or "").strip().lower(): (v or "").strip() for k, v in bruta.items()}
        if any(linha.values()):
            linhas.append(linha)
    if not linhas:
        raise RegraNegocio("Arquivo sem linhas de dados")
    return linhas


def _erro_pydantic(e: ValidationError) -> str:
    return "; ".join(f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors())


def _bem(db: Session, coligada_id: int, filial_id: int, linha: dict, usuario_id: int) -> Bem:
    from app.modules.patrimonio.router import BemIn  # mesma validação da tela de cadastro
    for c in OBRIGATORIAS:
        if not linha.get(c):
            raise RegraNegocio(f"{c}: obrigatório")
    grupo = db.scalar(select(GrupoPatrimonial).where(GrupoPatrimonial.coligada_id == coligada_id,
                                                     GrupoPatrimonial.codigo == linha["grupo"]))
    if grupo is None:
        raise RegraNegocio(f"grupo {linha['grupo']} não cadastrado")
    fornecedor_id = None
    if linha.get("fornecedor_cpf_cnpj"):
        fornecedor_id = db.scalar(select(Parceiro.id).where(
            Parceiro.cpf_cnpj == so_alfanumerico(linha["fornecedor_cpf_cnpj"])))
        if fornecedor_id is None:
            raise RegraNegocio(f"fornecedor {linha['fornecedor_cpf_cnpj']} não cadastrado")
    cc_id = None
    if linha.get("centro_custo"):
        cc_id = db.scalar(select(CentroCusto.id).where(CentroCusto.coligada_id == coligada_id,
                                                      CentroCusto.codigo == linha["centro_custo"]))
        if cc_id is None:
            raise RegraNegocio(f"centro_custo {linha['centro_custo']} não cadastrado")
    dados = BemIn(plaqueta=linha["plaqueta"].upper(), descricao=linha["descricao"], grupo_id=grupo.id,
                  data_aquisicao=_data(linha["data_aquisicao"], "data_aquisicao"),
                  data_inicio_depreciacao=_data(linha.get("data_inicio_depreciacao"), "data_inicio_depreciacao"),
                  valor_aquisicao=_numero(linha["valor_aquisicao"], "valor_aquisicao"),
                  valor_residual=_numero(linha.get("valor_residual"), "valor_residual") or Decimal(0),
                  taxa_anual=_numero(linha.get("taxa_anual"), "taxa_anual"), fornecedor_id=fornecedor_id,
                  numero_nota=linha.get("numero_nota") or None, centro_custo_id=cc_id,
                  localizacao=linha.get("localizacao") or None)
    if db.scalar(select(Bem.id).where(Bem.plaqueta == dados.plaqueta)):
        raise RegraNegocio(f"plaqueta {dados.plaqueta} já cadastrada (a carga não atualiza bens)")
    acumulada = _numero(linha.get("depreciacao_acumulada"), "depreciacao_acumulada")
    corte = _data(linha.get("data_corte"), "data_corte")
    ultimo = dep.ultimo_calculo(db, filial_id)
    if acumulada:
        if corte is None:
            raise RegraNegocio("data_corte: obrigatória com a depreciação acumulada")
        if acumulada < 0 or acumulada > dados.valor_aquisicao - dados.valor_residual:
            raise RegraNegocio("depreciacao_acumulada: passa do valor depreciável (aquisição − residual)")
        if corte < dados.data_aquisicao or corte > date.today():
            raise RegraNegocio("data_corte: deve ficar entre a aquisição e hoje")
        if ultimo and corte < ultimo_dia_mes(ultimo.ano, ultimo.mes):
            raise RegraNegocio(f"data_corte: a depreciação da filial já foi calculada até {ultimo.mes:02d}/{ultimo.ano};"
                               " a data de corte deve ser a partir do fim dessa competência")
    elif ultimo and dados.data_inicio_depreciacao <= ultimo_dia_mes(ultimo.ano, ultimo.mes):
        raise RegraNegocio(f"o bem deprecia em competência já calculada ({ultimo.mes:02d}/{ultimo.ano}): informe a "
                           "depreciação acumulada e a data de corte")
    bem = Bem(filial_id=filial_id, status="ATIVO", **dados.model_dump())
    db.add(bem)
    db.flush()
    db.add(BemInfo(bem_id=bem.id, responsavel=linha.get("responsavel") or None, situacao_uso="EM_USO",
                   numero_serie=linha.get("numero_serie") or None))
    db.add(HistoricoValor(bem_id=bem.id, data=bem.data_aquisicao, tipo="AQUISICAO", delta=bem.valor_aquisicao,
                          conta_id=grupo.conta_ativo_id, documento="Importação de abertura", origem=ORIGEM,
                          origem_id=None, usuario_id=usuario_id))
    if acumulada:
        db.add(SaldoInicialBem(bem_id=bem.id, data_corte=corte, depreciacao_acumulada=acumulada))
    db.flush()
    return bem


def importar(db: Session, ctx, dados, usuario_id: int) -> ImportacaoPatrimonio:
    linhas = _ler(dados.conteudo)
    filial = ctx.exigir_filial()
    resultado, criadas = [], 0
    externo = db.begin_nested()
    for n, linha in enumerate(linhas, start=2):  # linha 1 é o cabeçalho
        ponto = db.begin_nested()
        try:
            bem = _bem(db, ctx.coligada.id, filial.id, linha, usuario_id)
            ponto.commit()
            criadas += 1
            resultado.append({"linha": n, "chave": linha.get("plaqueta"), "situacao": "VALIDA" if dados.simular
                              else "CRIADA", "id": None if dados.simular else bem.id, "erro": None})
        except ValidationError as e:
            ponto.rollback()
            resultado.append({"linha": n, "chave": linha.get("plaqueta"), "situacao": "REJEITADA", "id": None,
                              "erro": _erro_pydantic(e)})
        except (RegraNegocio, ValueError) as e:
            ponto.rollback()
            resultado.append({"linha": n, "chave": linha.get("plaqueta"), "situacao": "REJEITADA", "id": None,
                              "erro": str(e)})
    if dados.simular:
        externo.rollback()
    else:
        externo.commit()
    log = ImportacaoPatrimonio(coligada_id=ctx.coligada.id, filial_id=filial.id, arquivo=dados.arquivo,
                               simulacao=dados.simular, linhas=len(linhas), criadas=criadas,
                               rejeitadas=len(linhas) - criadas, resultado=json.dumps(resultado, ensure_ascii=False,
                                                                                       default=str),
                               usuario_id=usuario_id, data_hora=datetime.now())
    db.add(log)
    db.flush()
    return log


def modelo() -> str:
    exemplo = ("PAT-900;Empilhadeira elétrica;01;2024-03-10;85000,00;;5000,00;;12345678000195;NF 4512;;Galpão 2;"
               "João Lima;SN-77812;12000,00;2025-12-31")
    return ";".join(COLUNAS) + "\n" + exemplo + "\n"
