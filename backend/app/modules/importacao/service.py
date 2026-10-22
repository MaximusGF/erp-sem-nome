"""Assistente de importação: origem → mapeamento → pré-validação → simulação → execução e
reconciliação.

O job é o dono da carga: guarda o arquivo (nome, formato, checksum), o mapeamento, o resultado por linha e
a evidência. Linha ruim é rejeitada sozinha — o resto entra —, e a execução é idempotente: reexecutar um job
só processa o que ainda não entrou.
"""
import csv
import hashlib
import io
import json
from datetime import date, datetime
from decimal import Decimal

from openpyxl import Workbook, load_workbook
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, ZERO, q
from app.modules.importacao import entidades as ent
from app.modules.importacao.models import (
    CARREGADO, CONCLUIDO, L_ATUALIZADA, L_CRIADA, L_IGNORADA, L_INVALIDA, L_REVERTIDA, L_VALIDA, PARCIAL,
    REJEITADO, REVERTIDO, SIMULADO, VALIDADO, ImportacaoJob, ImportacaoLinha, ModeloImportacao,
)
from app.modules.integracoes import service as integracoes

MAX_LINHAS = 20000
MAX_BYTES = 15 * 1024 * 1024


# ---- leitura do arquivo -------------------------------------------------------------

def ler(nome: str, conteudo: bytes, separador: str | None = None, codificacao: str = "utf-8-sig",
        aba: str | None = None, linha_cabecalho: int = 1) -> tuple[str, list[dict]]:
    """(formato, linhas). Aceita CSV (separador detectado ou informado) e XLSX."""
    if len(conteudo) > MAX_BYTES:
        raise RegraNegocio(f"Arquivo maior que {MAX_BYTES // (1024 * 1024)} MB")
    if nome.lower().endswith((".xlsx", ".xlsm")):
        wb = load_workbook(io.BytesIO(conteudo), read_only=True, data_only=True)
        ws = wb[aba] if aba and aba in wb.sheetnames else wb.worksheets[0]
        bruto = [linha for linha in ws.iter_rows(values_only=True)]
        wb.close()
        if len(bruto) < linha_cabecalho:
            return "XLSX", []
        cabecalho = [str(c or "").strip().lower() for c in bruto[linha_cabecalho - 1]]
        linhas = [dict(zip(cabecalho, linha)) for linha in bruto[linha_cabecalho:]
                  if any(v not in (None, "") for v in linha)]
        return "XLSX", linhas
    texto = conteudo.decode(codificacao, errors="replace")
    if not texto.strip():
        return "CSV", []
    if separador:
        dialeto = csv.excel
        dialeto.delimiter = separador
    else:
        try:
            dialeto = csv.Sniffer().sniff(texto.splitlines()[0], delimiters=";,\t|")
        except csv.Error:
            dialeto = csv.excel
    leitor = csv.DictReader(io.StringIO(texto), dialect=dialeto)
    return "CSV", [{(k or "").strip().lower(): v for k, v in linha.items()}
                   for linha in leitor if any((v or "").strip() for v in linha.values() if v is not None)]


def aplicar_mapeamento(linha: dict, mapeamento: dict[str, str] | None,
                       padroes: dict[str, object] | None = None) -> dict:
    """Renomeia coluna de origem → campo do ERP e aplica valores fixos (ERP-0315)."""
    if not mapeamento:
        saida = dict(linha)
    else:
        saida = {}
        for origem, destino in mapeamento.items():
            if destino:
                saida[destino] = linha.get(origem.strip().lower())
        for chave, valor in linha.items():  # colunas não mapeadas seguem pelo próprio nome
            saida.setdefault(chave, valor)
    for campo, valor in (padroes or {}).items():
        if saida.get(campo) in (None, ""):
            saida[campo] = valor
    return saida


# ---- criação e validação do job -----------------------------------------------------

def criar_job(db: Session, *, coligada_id: int, filial_id: int | None, entidade: str, modo: str,
              arquivo_nome: str, conteudo: bytes, idempotency_key: str, usuario_id: int,
              mapeamento: dict | None = None, padroes: dict | None = None, competencia: date | None = None,
              sistema_id: int | None = None, separador: str | None = None, codificacao: str = "utf-8-sig",
              aba: str | None = None, linha_cabecalho: int = 1) -> ImportacaoJob:
    e = ent.entidade(entidade)
    if modo not in e.modos:
        raise RegraNegocio(f"{e.nome} aceita os modos {', '.join(e.modos)}")
    if e.exige_filial and filial_id is None:
        raise RegraNegocio(f"{e.nome} exige uma filial selecionada")
    checksum = hashlib.sha256(conteudo).hexdigest()
    repetido = db.scalar(select(ImportacaoJob).where(
        ImportacaoJob.coligada_id == coligada_id, ImportacaoJob.idempotency_key == idempotency_key))
    if repetido:
        raise RegraNegocio(f"Carga já registrada com esta chave (job {repetido.id}, estado {repetido.estado})")
    mesmo_arquivo = db.scalar(select(ImportacaoJob).where(
        ImportacaoJob.coligada_id == coligada_id, ImportacaoJob.entidade == e.chave,
        ImportacaoJob.checksum == checksum, ImportacaoJob.estado.in_((CONCLUIDO, PARCIAL))))
    formato, linhas = ler(arquivo_nome, conteudo, separador, codificacao, aba, linha_cabecalho)
    if not linhas:
        raise RegraNegocio("Arquivo sem linhas de dados")
    if len(linhas) > MAX_LINHAS:
        raise RegraNegocio(f"Máximo de {MAX_LINHAS} linhas por carga")

    job = ImportacaoJob(
        coligada_id=coligada_id, filial_id=filial_id, entidade=e.chave, modo=modo, sistema_id=sistema_id,
        arquivo_nome=arquivo_nome[:200], formato=formato, checksum=checksum, tamanho_bytes=len(conteudo),
        idempotency_key=idempotency_key[:80], competencia=competencia,
        mapeamento=json.dumps({"colunas": mapeamento or {}, "padroes": padroes or {}}, ensure_ascii=False),
        estado=CARREGADO, total_linhas=len(linhas), usuario_id=usuario_id,
        erro=(f"Atenção: arquivo de conteúdo idêntico já importado no job {mesmo_arquivo.id}"
              if mesmo_arquivo else None))
    db.add(job)
    db.flush()
    for numero, bruta in enumerate(linhas, start=1):
        dados = aplicar_mapeamento(bruta, mapeamento, padroes)
        db.add(ImportacaoLinha(job_id=job.id, numero=numero,
                               dados=json.dumps(dados, ensure_ascii=False, default=str), estado=L_VALIDA))
    db.flush()
    return job


def _ctx(db: Session, job: ImportacaoJob, usuario_id: int, atualizar: bool = False) -> ent.Ctx:
    return ent.Ctx(db=db, coligada_id=job.coligada_id, filial_id=job.filial_id, usuario_id=usuario_id,
                   modo=job.modo, competencia=job.competencia, sistema_id=job.sistema_id, atualizar=atualizar)


def validar(db: Session, job: ImportacaoJob, usuario_id: int) -> ImportacaoJob:
    """Pré-validação linha a linha: sintaxe, domínio, referências e duplicidade dentro do arquivo."""
    if job.estado in (CONCLUIDO, REVERTIDO):
        raise RegraNegocio(f"Job {job.id} em {job.estado} não é mais validável")
    e = ent.entidade(job.entidade)
    ctx = _ctx(db, job, usuario_id)
    vistos: dict[str, int] = {}
    validas = invalidas = 0
    total = ZERO
    for linha in job.linhas:
        if linha.estado in (L_CRIADA, L_ATUALIZADA):
            continue
        dados = json.loads(linha.dados)
        try:
            normalizado = e.validar(ctx, dados)
            chave = e.chave_externa(normalizado)
            if chave:
                if chave in vistos:
                    raise ent.LinhaInvalida(f"duplicada no arquivo (igual à linha {vistos[chave]})")
                vistos[chave] = linha.numero
            linha.chave_externa = str(chave)[:80] if chave else None
            linha.estado = L_VALIDA
            linha.erros = None
            valor = normalizado.get("valor") or normalizado.get("valor_original")
            if isinstance(normalizado.get("entrada"), object) and hasattr(normalizado.get("entrada"), "valor"):
                valor = getattr(normalizado["entrada"], "valor", None)
            if valor:
                linha.valor = q(Decimal(str(valor)))
                total += linha.valor
            validas += 1
        except ent.LinhaInvalida as exc:
            linha.estado = L_INVALIDA
            linha.erros = str(exc)
            invalidas += 1
        except Exception as exc:  # erro inesperado também é da linha, não do job
            linha.estado = L_INVALIDA
            linha.erros = f"{type(exc).__name__}: {exc}"[:500]
            invalidas += 1
    job.validas, job.invalidas, job.valor_total = validas, invalidas, total
    job.estado = VALIDADO if validas else REJEITADO
    db.flush()
    return job


def simular(db: Session, job: ImportacaoJob, usuario_id: int, atualizar: bool = False) -> dict:
    """Mostra o que a execução faria, sem gravar: usa savepoint e desfaz tudo no fim (ERP-0316)."""
    if job.estado == CARREGADO:
        validar(db, job, usuario_id)
    previa = {"criadas": 0, "atualizadas": 0, "ignoradas": 0, "invalidas": job.invalidas, "erros": []}
    e = ent.entidade(job.entidade)
    ctx = _ctx(db, job, usuario_id, atualizar)
    ponto = db.begin_nested()
    try:
        for linha in job.linhas:
            if linha.estado != L_VALIDA:
                continue
            dados = json.loads(linha.dados)
            try:
                normalizado = e.validar(ctx, dados)
                _, _, estado, _ = e.executar(ctx, normalizado)
                chave = {"CRIADA": "criadas", "ATUALIZADA": "atualizadas", "IGNORADA": "ignoradas"}[estado]
                previa[chave] += 1
            except (ent.LinhaInvalida, RegraNegocio) as exc:
                previa["invalidas"] += 1
                previa["erros"].append({"linha": linha.numero, "erro": str(exc)})
    finally:
        ponto.rollback()
    job.estado = SIMULADO
    db.flush()
    return {"job_id": job.id, "entidade": job.entidade, "modo": job.modo, "total_linhas": job.total_linhas,
            "valor_total": job.valor_total, **previa}


def executar(db: Session, job: ImportacaoJob, usuario_id: int, atualizar: bool = False) -> ImportacaoJob:
    """Grava as linhas válidas. Cada linha é um savepoint: a que falhar não derruba as outras."""
    if job.estado in (CONCLUIDO, REVERTIDO):
        raise RegraNegocio(f"Job {job.id} já está {job.estado}")
    if job.estado == CARREGADO:
        validar(db, job, usuario_id)
    if not job.validas:
        raise RegraNegocio("Nenhuma linha válida para executar")
    e = ent.entidade(job.entidade)
    ctx = _ctx(db, job, usuario_id, atualizar)
    criadas = atualizadas = ignoradas = 0
    for linha in job.linhas:
        if linha.estado in (L_CRIADA, L_ATUALIZADA, L_IGNORADA):  # reexecução não repete o que já entrou
            criadas += linha.estado == L_CRIADA
            atualizadas += linha.estado == L_ATUALIZADA
            ignoradas += linha.estado == L_IGNORADA
            continue
        if linha.estado != L_VALIDA:
            continue
        dados = json.loads(linha.dados)
        ponto = db.begin_nested()
        try:
            normalizado = e.validar(ctx, dados)
            registro_id, tipo, estado, valor = e.executar(ctx, normalizado)
            ponto.commit()
            linha.registro_id = registro_id
            linha.registro_tipo = tipo
            linha.estado = {"CRIADA": L_CRIADA, "ATUALIZADA": L_ATUALIZADA, "IGNORADA": L_IGNORADA}[estado]
            if valor is not None:
                linha.valor = q(valor)
            if estado == "CRIADA":
                criadas += 1
            elif estado == "ATUALIZADA":
                atualizadas += 1
            else:
                ignoradas += 1
                linha.observacao = "registro já existia; nada alterado"
            if linha.chave_externa and job.sistema_id and registro_id and tipo:
                integracoes.vincular(db, job.sistema_id, tipo, linha.chave_externa, registro_id)
        except (ent.LinhaInvalida, RegraNegocio) as exc:
            ponto.rollback()
            linha.estado = L_INVALIDA
            linha.erros = str(exc)
        except Exception as exc:
            ponto.rollback()
            linha.estado = L_INVALIDA
            linha.erros = f"{type(exc).__name__}: {exc}"[:500]
    job.criadas, job.atualizadas, job.ignoradas = criadas, atualizadas, ignoradas
    job.invalidas = sum(1 for linha in job.linhas if linha.estado == L_INVALIDA)
    job.estado = CONCLUIDO if not job.invalidas else PARCIAL
    job.executado_em = datetime.now()
    db.flush()
    return job


def reverter(db: Session, job: ImportacaoJob, usuario_id: int, motivo: str) -> dict:
    """Compensa a carga: cancela/estorna/inativa o que foi criado, sem apagar o histórico (ERP-0326)."""
    e = ent.entidade(job.entidade)
    if e.reverter is None:
        raise RegraNegocio(f"{e.nome} não tem reversão automática; trate manualmente")
    if job.estado not in (CONCLUIDO, PARCIAL):
        raise RegraNegocio(f"Job em {job.estado} não tem o que reverter")
    ctx = _ctx(db, job, usuario_id)
    revertidas, bloqueadas = [], []
    for linha in job.linhas:
        if linha.estado != L_CRIADA or not linha.registro_id:
            continue
        ponto = db.begin_nested()
        try:
            dados = e.validar(ctx, json.loads(linha.dados))
            resultado = e.reverter(ctx, linha.registro_id, dados)
            ponto.commit()
            linha.estado = L_REVERTIDA
            linha.observacao = resultado[:255]
            revertidas.append({"linha": linha.numero, "resultado": resultado})
        except (ent.LinhaInvalida, RegraNegocio) as exc:
            ponto.rollback()
            linha.observacao = f"reversão bloqueada: {exc}"[:255]
            bloqueadas.append({"linha": linha.numero, "motivo": str(exc)})
    job.estado = REVERTIDO if not bloqueadas else PARCIAL
    job.revertido_em = datetime.now()
    job.motivo_reversao = motivo[:255]
    db.flush()
    return {"job_id": job.id, "revertidas": len(revertidas), "bloqueadas": len(bloqueadas),
            "detalhes": revertidas, "pendencias": bloqueadas}


def reconciliacao(db: Session, job: ImportacaoJob) -> dict:
    """ERP-0327: contagem e totais da origem × destino, com as divergências linha a linha."""
    por_estado: dict[str, int] = {}
    divergencias = []
    valor_destino = ZERO
    for linha in job.linhas:
        por_estado[linha.estado] = por_estado.get(linha.estado, 0) + 1
        if linha.estado in (L_CRIADA, L_ATUALIZADA) and linha.valor:
            valor_destino += linha.valor
        if linha.estado == L_INVALIDA:
            divergencias.append({"linha": linha.numero, "chave_externa": linha.chave_externa,
                                 "causa": linha.erros})
    return {
        "job_id": job.id, "entidade": job.entidade, "modo": job.modo, "arquivo": job.arquivo_nome,
        "checksum": job.checksum, "contagem_origem": job.total_linhas,
        "contagem_destino": por_estado.get(L_CRIADA, 0) + por_estado.get(L_ATUALIZADA, 0),
        "valor_origem": job.valor_total, "valor_destino": valor_destino,
        "diferenca_valor": q(job.valor_total - valor_destino), "por_estado": por_estado,
        "divergencias": divergencias[:500], "executado_em": job.executado_em,
        "revertido_em": job.revertido_em,
    }


def painel(db: Session, coligada_id: int) -> dict:
    """ERP-0312: a central mostra jobs por estado, rejeitados e volume por entidade."""
    jobs = list(db.scalars(select(ImportacaoJob).where(ImportacaoJob.coligada_id == coligada_id)))
    por_estado: dict[str, int] = {}
    por_entidade: dict[str, int] = {}
    for j in jobs:
        por_estado[j.estado] = por_estado.get(j.estado, 0) + 1
        por_entidade[j.entidade] = por_entidade.get(j.entidade, 0) + 1
    rejeitadas = db.scalar(select(func.count()).select_from(ImportacaoLinha).join(ImportacaoJob).where(
        ImportacaoJob.coligada_id == coligada_id, ImportacaoLinha.estado == L_INVALIDA)) or 0
    return {
        "jobs": len(jobs), "por_estado": por_estado, "por_entidade": por_entidade,
        "linhas_rejeitadas": rejeitadas,
        "registros_lidos": sum(j.total_linhas for j in jobs),
        "registros_criados": sum(j.criadas for j in jobs),
        "entidades_suportadas": len(ent.ENTIDADES),
    }


def planilha_modelo(entidade: str) -> bytes:
    """Modelo da entidade: cabeçalho na ordem esperada, com as obrigatórias marcadas."""
    e = ent.entidade(entidade)
    wb = Workbook()
    ws = wb.active
    ws.title = e.chave[:31]
    ws.append([c.nome for c in e.colunas])
    ws.append([f"{'obrigatório' if c.obrigatoria else 'opcional'} · {c.tipo}" for c in e.colunas])
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def salvar_modelo(db: Session, entidade: str, nome: str, mapeamento: dict, padroes: dict | None = None,
                  transformacoes: dict | None = None) -> ModeloImportacao:
    ent.entidade(entidade)
    existente = db.scalar(select(ModeloImportacao).where(ModeloImportacao.entidade == entidade.upper(),
                                                         ModeloImportacao.nome == nome))
    modelo = existente or ModeloImportacao(entidade=entidade.upper(), nome=nome, versao=0)
    modelo.mapeamento = json.dumps(mapeamento, ensure_ascii=False)
    modelo.valores_padrao = json.dumps(padroes or {}, ensure_ascii=False)
    modelo.transformacoes = json.dumps(transformacoes or {}, ensure_ascii=False)
    modelo.versao += 1
    modelo.ativo = True
    if existente is None:
        db.add(modelo)
    db.flush()
    return modelo
