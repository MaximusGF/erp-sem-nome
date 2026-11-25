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
from app.modules.importacao import entidades_extra, entidades_lanes  # noqa: F401 — registra as entidades de migração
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
    baixo = nome.lower()
    if baixo.endswith(".xml"):
        return "XML", [{"arquivo": nome, "xml": conteudo.decode("utf-8", errors="replace")}]
    if baixo.endswith(".zip"):
        return "ZIP", _ler_zip(conteudo)
    if baixo.endswith((".afd", ".txt")) and _parece_afd(conteudo):
        return "AFD", ler_afd(conteudo)
    from app.modules.importacao import planilhas  # claude-2 — planilha pelo conteúdo: XLSX, XLS antigo e XLS em HTML
    fmt = planilhas.tipo(nome, conteudo)
    if fmt:
        return fmt, planilhas.montar(planilhas.linhas(fmt, conteudo, aba), linha_cabecalho)
    # claude-2: exportações do TOTVS e de planilhas antigas vêm em Windows-1252 e com quebra de linha \r ou \r\n;
    # antes o leitor quebrava (erro 500) e o separador informado alterava o csv.excel global do Python.
    try:
        texto = conteudo.decode(codificacao)
    except UnicodeDecodeError:
        texto = conteudo.decode("cp1252", errors="replace")
    texto = texto.lstrip("\ufeff")
    if not texto.strip():
        return "CSV", []
    if separador:
        class dialeto(csv.excel):  # noqa: N801 — cópia local, nunca o csv.excel compartilhado
            delimiter = separador
    else:
        try:
            dialeto = csv.Sniffer().sniff(texto.splitlines()[0], delimiters=";,\t|")
        except csv.Error:
            dialeto = csv.excel
    try:
        leitor = csv.DictReader(io.StringIO(texto, newline=""), dialect=dialeto)
        return "CSV", [{(k or "").strip().lower(): v for k, v in linha.items()}
                       for linha in leitor if any((v or "").strip() for v in linha.values() if v is not None)]
    except csv.Error as exc:
        raise RegraNegocio(f"Não foi possível ler o CSV ({exc}). Salve de novo como \"CSV (separado por "
                           "ponto e vírgula)\" ou envie em Excel (.xlsx)") from None


def _ler_zip(conteudo: bytes) -> list[dict]:
    import zipfile
    try:
        arq = zipfile.ZipFile(io.BytesIO(conteudo))
    except zipfile.BadZipFile as exc:
        raise RegraNegocio("Arquivo não é um ZIP válido") from exc
    itens = [i for i in arq.infolist() if not i.is_dir() and i.filename.lower().endswith(".xml")]
    if sum(i.file_size for i in itens) > 100 * 1024 * 1024:
        raise RegraNegocio("ZIP descompactado passa de 100 MB")
    if len(itens) > MAX_LINHAS:
        raise RegraNegocio(f"Máximo de {MAX_LINHAS} arquivos por carga")
    return [{"arquivo": i.filename, "xml": arq.read(i).decode("utf-8", errors="replace")} for i in itens]


def _parece_afd(conteudo: bytes) -> bool:
    primeira = conteudo[:200].decode("latin-1", errors="replace").lstrip("\ufeff").splitlines()[:1]
    return bool(primeira) and len(primeira[0]) > 10 and primeira[0][:9].isdigit() and primeira[0][9] == "1"


def ler_afd(conteudo: bytes) -> list[dict]:
    """Marcações (registro tipo 3) do AFD do REP.

    Portaria 671/2021: NSR(9) tipo(1) data-hora ISO(24) CPF(12) CRC(4).
    Portaria 1510/2009: NSR(9) tipo(1) data DDMMAAAA(8) hora HHMM(4) PIS(12).
    O número de fabricação do REP vem do cabeçalho (tipo 1), quando presente."""
    linhas, rep = [], None
    for bruta in conteudo.decode("latin-1", errors="replace").lstrip("\ufeff").splitlines():
        if len(bruta) < 10 or not bruta[:9].isdigit():
            continue
        tipo = bruta[9]
        if tipo == "1" and len(bruta) >= 204:
            rep = bruta[187:204].strip() or None
        if tipo != "3":
            continue
        nsr = bruta[:9]
        if len(bruta) >= 46 and bruta[14] == "-" and "T" in bruta[10:34]:  # 671: 2026-10-24T08:01:00-0300
            data_hora = bruta[10:29]
            cpf = bruta[34:46].strip()
            linhas.append({"nsr": nsr, "data_hora": data_hora, "cpf": cpf, "rep": rep, "_afd": True})
        elif len(bruta) >= 34:
            d, h = bruta[10:18], bruta[18:22]
            linhas.append({"nsr": nsr, "data_hora": f"{d[4:8]}-{d[2:4]}-{d[0:2]} {h[0:2]}:{h[2:4]}",
                           "pis": bruta[22:34].strip(), "rep": rep, "_afd": True})
    return linhas


def aplicar_depara(db: Session, job: ImportacaoJob, dados: dict) -> dict:
    """Troca os valores da origem que têm de-para cadastrado (resolução de pendências)."""
    from app.modules.importacao.extra_models import DeParaImportacao
    regras = getattr(job, "_depara_cache", None)
    if regras is None:
        regras = {(r.campo, r.valor_origem): r.valor_destino for r in db.scalars(select(DeParaImportacao).where(
            DeParaImportacao.coligada_id == job.coligada_id, DeParaImportacao.entidade.in_((job.entidade, "*"))))}
        job._depara_cache = regras
    if not regras:
        return dados
    return {k: regras.get((k, str(v).strip()), v) if v not in (None, "") else v for k, v in dados.items()}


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
              aba: str | None = None, linha_cabecalho: int = 1, linhas_lidas: list[dict] | None = None,
              formato_lido: str | None = None) -> ImportacaoJob:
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
    if linhas_lidas is not None:  # conector de banco/API: as linhas já vêm prontas
        formato, linhas = formato_lido or "API", linhas_lidas
    else:
        formato, linhas = ler(arquivo_nome, conteudo, separador, codificacao, aba, linha_cabecalho)
    if not linhas:
        raise RegraNegocio("Arquivo sem linhas de dados")
    if len(linhas) > MAX_LINHAS:
        raise RegraNegocio(f"Máximo de {MAX_LINHAS} linhas por carga")
    # claude-2 — colunas com o nome de outros sistemas (TOTVS RM/Protheus, Omie, Conta Azul...) são reconhecidas
    # sozinhas; o mapeamento informado na carga vale por cima
    from app.modules.importacao import reconhecer
    reconhecidas = reconhecer.mapa_automatico(linhas[0].keys(), [c.nome for c in e.colunas], mapeamento)
    mapeamento = {**reconhecidas, **(mapeamento or {})} or None

    job = ImportacaoJob(
        coligada_id=coligada_id, filial_id=filial_id, entidade=e.chave, modo=modo, sistema_id=sistema_id,
        arquivo_nome=arquivo_nome[:200], formato=formato, checksum=checksum, tamanho_bytes=len(conteudo),
        idempotency_key=idempotency_key[:80], competencia=competencia,
        mapeamento=json.dumps({"colunas": mapeamento or {}, "padroes": padroes or {},
                               "reconhecidas": reconhecidas}, ensure_ascii=False),  # claude-2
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
        dados = aplicar_depara(db, job, json.loads(linha.dados))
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
            dados = aplicar_depara(db, job, json.loads(linha.dados))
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
    from app.modules.importacao import extra
    extra.exigir_aprovacao(db, job)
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
        dados = aplicar_depara(db, job, json.loads(linha.dados))
        ponto = db.begin_nested()
        try:
            normalizado = e.validar(ctx, dados)
            registro_id, tipo, estado, valor = e.executar(ctx, normalizado)
            ponto.commit()
            if normalizado.get("_anterior") is not None:  # valor anterior para a reversão devolver
                linha.dados = json.dumps({**json.loads(linha.dados), "_anterior": normalizado["_anterior"]},
                                         ensure_ascii=False, default=str)
            linha.registro_id = registro_id
            linha.registro_tipo = tipo
            linha.estado = {"CRIADA": L_CRIADA, "ATUALIZADA": L_ATUALIZADA, "IGNORADA": L_IGNORADA}[estado]
            if valor is not None:
                linha.valor = q(valor)
            if estado == "CRIADA":
                criadas += 1
            elif estado == "ATUALIZADA":
                atualizadas += 1
                if normalizado.get("_conflitos"):
                    linha.observacao = (f"{normalizado['_conflitos']} campo(s) de cadastro homologado não sobrescrito(s): "
                                        "veja Cadastros → Conflitos de dados")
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
    reverte = (L_CRIADA, L_ATUALIZADA) if e.reverte_atualizacao else (L_CRIADA,)
    for linha in job.linhas:
        if linha.estado not in reverte or (not linha.registro_id and not e.reverte_atualizacao):
            continue
        ponto = db.begin_nested()
        try:
            dados = e.validar(ctx, aplicar_depara(db, job, json.loads(linha.dados)))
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
