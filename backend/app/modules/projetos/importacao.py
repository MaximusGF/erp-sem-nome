"""Importação de projetos e da EAP (caderno de importações: "projetos").

CSV (separador `;` ou `,`) com cabeçalho. Cada linha passa pelas mesmas regras da tela (`service.salvar_projeto`
e `service.salvar_atividade`), dentro de um ponto de salvamento: a linha com erro é rejeitada e as outras seguem.
Na simulação, tudo é desfeito no fim e só o resultado por linha fica registrado.

PROJETOS: codigo*, nome*, tipo_projeto*, patrocinador*, gerente_email*, objetivo*, data_inicio*, fim_previsto*,
orcamento*, cliente_cpf_cnpj, area_solicitante, local_execucao, valor_contratado, prioridade, centro_custo,
centro_resultado.
ATIVIDADES: projeto*, codigo*, descricao*, entregavel*, pai, marco, esforco_previsto, custo_previsto,
inicio_previsto, fim_previsto, antecessoras (ex.: "A1:FS:0|A2:SS:2").
"""
import csv
import io
import json
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, so_alfanumerico
from app.modules.cadastros.models import Parceiro
from app.modules.contabil.models import CentroCusto
from app.modules.core.models import Usuario
from app.modules.projetos import service as prj
from app.modules.projetos.models import Atividade, ImportacaoProjeto, Projeto
from app.modules.projetos.schemas import AtividadeIn, DependenciaIn, ProjetoIn

COLUNAS = {
    "PROJETOS": ["codigo", "nome", "tipo_projeto", "patrocinador", "gerente_email", "objetivo", "data_inicio",
                 "fim_previsto", "orcamento", "cliente_cpf_cnpj", "area_solicitante", "local_execucao",
                 "valor_contratado", "prioridade", "centro_custo", "centro_resultado"],
    "ATIVIDADES": ["projeto", "codigo", "descricao", "entregavel", "pai", "marco", "esforco_previsto",
                   "custo_previsto", "inicio_previsto", "fim_previsto", "antecessoras"],
}
OBRIGATORIAS = {
    "PROJETOS": {"codigo", "nome", "tipo_projeto", "patrocinador", "gerente_email", "objetivo", "data_inicio",
                 "fim_previsto", "orcamento"},
    "ATIVIDADES": {"projeto", "codigo", "descricao", "entregavel"},
}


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


def _ler(conteudo: str, entidade: str) -> list[dict]:
    texto = conteudo.lstrip("﻿")
    primeira = texto.splitlines()[0] if texto.splitlines() else ""
    sep = ";" if primeira.count(";") >= primeira.count(",") else ","
    leitor = csv.DictReader(io.StringIO(texto), delimiter=sep)
    cabecalho = [c.strip().lower() for c in (leitor.fieldnames or [])]
    faltando = OBRIGATORIAS[entidade] - set(cabecalho)
    if faltando:
        raise RegraNegocio(f"Colunas obrigatórias ausentes: {', '.join(sorted(faltando))}")
    desconhecidas = set(cabecalho) - set(COLUNAS[entidade])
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


def _projeto(db: Session, ctx, linha: dict, usuario_id: int) -> Projeto:
    for c in OBRIGATORIAS["PROJETOS"]:
        if not linha.get(c):
            raise RegraNegocio(f"{c}: obrigatório")
    gerente = db.scalar(select(Usuario).where(Usuario.email == linha["gerente_email"].lower()))
    if gerente is None:
        raise RegraNegocio(f"gerente_email: usuário {linha['gerente_email']} não encontrado")
    cliente_id = None
    if linha.get("cliente_cpf_cnpj"):
        p = db.scalar(select(Parceiro).where(Parceiro.cpf_cnpj == so_alfanumerico(linha["cliente_cpf_cnpj"])))
        if p is None:
            raise RegraNegocio(f"cliente {linha['cliente_cpf_cnpj']} não cadastrado")
        cliente_id = p.id
    cc_id = None
    if linha.get("centro_custo"):
        cc_id = db.scalar(select(CentroCusto.id).where(CentroCusto.coligada_id == ctx.coligada.id,
                                                      CentroCusto.codigo == linha["centro_custo"]))
        if cc_id is None:
            raise RegraNegocio(f"centro_custo {linha['centro_custo']} não cadastrado")
    dados = ProjetoIn(
        codigo=linha["codigo"], nome=linha["nome"], tipo_projeto=linha["tipo_projeto"].upper(),
        cliente_id=cliente_id, area_solicitante=linha.get("area_solicitante") or None,
        patrocinador=linha["patrocinador"], gerente_id=gerente.id, objetivo=linha["objetivo"],
        data_inicio=_data(linha["data_inicio"], "data_inicio"), fim_previsto=_data(linha["fim_previsto"], "fim_previsto"),
        local_execucao=linha.get("local_execucao") or None, orcamento=_numero(linha["orcamento"], "orcamento"),
        valor_contratado=_numero(linha.get("valor_contratado"), "valor_contratado") or Decimal(0),
        prioridade=(linha.get("prioridade") or "MEDIA").upper(), centro_custo_id=cc_id,
        centro_resultado=linha.get("centro_resultado") or None)
    codigo = dados.codigo.strip().upper()
    if db.scalar(select(Projeto.id).where(Projeto.coligada_id == ctx.coligada.id, Projeto.codigo == codigo)):
        raise RegraNegocio(f"projeto {codigo} já existe (a carga não atualiza projetos)")
    return prj.salvar_projeto(db, coligada_id=ctx.coligada.id, filial_id=ctx.exigir_filial().id, dados=dados,
                              usuario_id=usuario_id)


def _atividade(db: Session, ctx, linha: dict) -> Atividade:
    for c in OBRIGATORIAS["ATIVIDADES"]:
        if not linha.get(c):
            raise RegraNegocio(f"{c}: obrigatório")
    projeto = db.scalar(select(Projeto).where(Projeto.coligada_id == ctx.coligada.id,
                                              Projeto.codigo == linha["projeto"].upper(),
                                              Projeto.filial_id.in_(ctx.filiais_ids)))
    if projeto is None:
        raise RegraNegocio(f"projeto {linha['projeto']} não encontrado")

    def por_codigo(codigo: str, rotulo: str) -> int:
        aid = db.scalar(select(Atividade.id).where(Atividade.projeto_id == projeto.id,
                                                   Atividade.codigo == codigo.strip().upper()))
        if aid is None:
            raise RegraNegocio(f"{rotulo} {codigo} não encontrada no projeto (importe-a antes)")
        return aid

    deps = []
    for parte in filter(None, (linha.get("antecessoras") or "").split("|")):
        pedacos = [p.strip() for p in parte.split(":")]
        deps.append(DependenciaIn(antecessora_id=por_codigo(pedacos[0], "antecessora"),
                                  tipo=(pedacos[1] if len(pedacos) > 1 and pedacos[1] else "FS").upper(),
                                  defasagem_dias=int(pedacos[2]) if len(pedacos) > 2 and pedacos[2] else 0))
    codigo = linha["codigo"].strip().upper()
    if db.scalar(select(Atividade.id).where(Atividade.projeto_id == projeto.id, Atividade.codigo == codigo)):
        raise RegraNegocio(f"atividade {codigo} já existe no projeto {projeto.codigo}")
    dados = AtividadeIn(
        projeto_id=projeto.id, codigo=codigo, pai_id=por_codigo(linha["pai"], "atividade pai") if linha.get("pai") else None,
        descricao=linha["descricao"], entregavel=linha["entregavel"],
        marco=(linha.get("marco") or "").lower() in ("sim", "s", "1", "true", "x"),
        esforco_previsto=_numero(linha.get("esforco_previsto"), "esforco_previsto") or Decimal(0),
        custo_previsto=_numero(linha.get("custo_previsto"), "custo_previsto") or Decimal(0),
        inicio_previsto=_data(linha.get("inicio_previsto"), "inicio_previsto"),
        fim_previsto=_data(linha.get("fim_previsto"), "fim_previsto"), dependencias=deps)
    return prj.salvar_atividade(db, projeto, dados)


def importar(db: Session, ctx, dados, usuario_id: int) -> ImportacaoProjeto:
    linhas = _ler(dados.conteudo, dados.entidade)
    if dados.entidade == "PROJETOS":
        ctx.exigir_filial()
    resultado, criadas = [], 0
    externo = db.begin_nested()
    for n, linha in enumerate(linhas, start=2):  # linha 1 é o cabeçalho
        ponto = db.begin_nested()
        try:
            obj = _projeto(db, ctx, linha, usuario_id) if dados.entidade == "PROJETOS" else _atividade(db, ctx, linha)
            ponto.commit()
            criadas += 1
            resultado.append({"linha": n, "chave": linha.get("codigo"), "situacao": "VALIDA" if dados.simular else "CRIADA",
                              "id": None if dados.simular else obj.id, "erro": None})
        except ValidationError as e:
            ponto.rollback()
            resultado.append({"linha": n, "chave": linha.get("codigo"), "situacao": "REJEITADA", "id": None,
                              "erro": _erro_pydantic(e)})
        except (RegraNegocio, ValueError) as e:
            ponto.rollback()
            resultado.append({"linha": n, "chave": linha.get("codigo"), "situacao": "REJEITADA", "id": None,
                              "erro": str(e)})
    if dados.simular:
        externo.rollback()
    else:
        externo.commit()
    log = ImportacaoProjeto(coligada_id=ctx.coligada.id, entidade=dados.entidade, arquivo=dados.arquivo,
                            simulacao=dados.simular, linhas=len(linhas), criadas=criadas,
                            rejeitadas=len(linhas) - criadas, resultado=json.dumps(resultado, ensure_ascii=False),
                            usuario_id=usuario_id, data_hora=prj.agora())
    db.add(log)
    db.flush()
    return log


def modelo(entidade: str) -> str:
    exemplo = {
        "PROJETOS": "OB-100;Obra Loja Centro;OBRA;Diretoria;admin@erp.local;Reforma da loja;2026-11-01;2027-03-31;"
                    "150000,00;;Expansão;Rua A, 100;180000,00;ALTA;;Varejo",
        "ATIVIDADES": "OB-100;1;Fundação;Fundação concluída;;;120;30000,00;2026-11-01;2026-11-30;",
    }[entidade]
    return ";".join(COLUNAS[entidade]) + "\n" + exemplo + "\n"
