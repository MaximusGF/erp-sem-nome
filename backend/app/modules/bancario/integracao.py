"""Uso dos canais com o banco: credenciais, transmissão de remessas, coleta de retornos, pagamentos e consultas por
API, cobrança Pix dinâmica pelo PSP e extrato pelo agregador de Open Finance. Sem commit; a rota confirma."""
import hashlib
import json
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, q
from app.modules.bancario import canais
from app.modules.bancario.integracao_models import ChamadaApiBancaria, CredencialBancaria, TrocaArquivo

SEGREDOS = ("senha", "chave_privada", "client_secret", "certificado_pem", "chave_pem")
CAMPOS_ABERTOS = ("canal", "ambiente", "host", "porta", "usuario", "impressao_servidor", "diretorio_remessa",
                  "diretorio_retorno", "base_url", "token_url", "client_id", "escopos", "conta_externa", "ativo")
DESTINO = ("host", "porta", "base_url", "token_url")  # claude-2 — pentest CL05: para onde os segredos são enviados
# para os testes: injeta um transporte httpx.MockTransport por credencial
TRANSPORTES_TESTE: dict[int, object] = {}


def salvar_credencial(db: Session, cred: CredencialBancaria, dados: dict) -> CredencialBancaria:
    if dados["canal"] not in ("PASTA", "SFTP", "API", "AGREGADOR"):
        raise RegraNegocio("Canal inválido")
    # claude-2 — pentest CL05: o segredo guardado ("só entra, nunca sai") seguia para o endereço novo quando alguém
    # trocava a URL/host e deixava o segredo em branco. Mudou o destino: só valem os segredos digitados agora.
    destino_mudou = cred.id is not None and any(
        campo in dados and (dados[campo] or None) != (getattr(cred, campo) or None) for campo in DESTINO)
    from app.modules.seguranca.destinos import exigir_host_permitido, exigir_url_permitida
    for campo in ("base_url", "token_url"):
        if dados.get(campo):
            exigir_url_permitida(dados[campo], "URL da API do banco")
    if dados.get("host") and dados["canal"] == "SFTP":
        exigir_host_permitido(dados["host"], "Servidor SFTP do banco")
    for campo in CAMPOS_ABERTOS:
        if campo in dados:
            setattr(cred, campo, dados[campo])
    if dados.get("mapeamentos") is not None:
        cred.mapeamentos = json.dumps(dados["mapeamentos"])
    atuais = {} if destino_mudou else canais.decifrar_json(cred.segredos)
    for s in SEGREDOS:
        if dados.get(s):  # vazio mantém o segredo já guardado (se o destino não mudou)
            atuais[s] = dados[s]
    cred.segredos = canais.cifrar_json(atuais) if atuais else None
    if cred.canal == "SFTP" and not cred.impressao_servidor:
        raise RegraNegocio("SFTP exige a impressão digital (SHA256) do servidor do banco")
    if cred.canal in ("API", "AGREGADOR") and not cred.base_url:
        raise RegraNegocio("Informe a URL base da API")
    if cred.canal == "PASTA" and not (cred.diretorio_remessa and cred.diretorio_retorno):
        raise RegraNegocio("Informe as pastas de remessa e de retorno")
    if cred.canal == "PASTA":  # claude-2 — pentest (item 5): só dentro da área da empresa
        canais.pasta_permitida(cred.diretorio_remessa, cred.coligada_id)
        canais.pasta_permitida(cred.diretorio_retorno, cred.coligada_id)
    db.add(cred)
    db.flush()
    return cred


def credencial_out(cred: CredencialBancaria) -> dict:
    segredos = canais.decifrar_json(cred.segredos)
    return {**{k.key: getattr(cred, k.key) for k in cred.__mapper__.column_attrs if k.key not in ("segredos", "mapeamentos")},
            "mapeamentos": json.loads(cred.mapeamentos or "{}"),
            "segredos_cadastrados": sorted(k for k in SEGREDOS if segredos.get(k))}


def _credencial(cred: CredencialBancaria) -> canais.Credencial:
    s = canais.decifrar_json(cred.segredos)
    return canais.Credencial(canal=cred.canal, host=cred.host, porta=cred.porta, usuario=cred.usuario,
                             senha=s.get("senha"), chave_privada=s.get("chave_privada"),
                             impressao_servidor=cred.impressao_servidor, diretorio_remessa=cred.diretorio_remessa,
                             diretorio_retorno=cred.diretorio_retorno, base_url=cred.base_url, token_url=cred.token_url,
                             client_id=cred.client_id, client_secret=s.get("client_secret"), escopos=cred.escopos,
                             certificado_pem=s.get("certificado_pem"), chave_pem=s.get("chave_pem"),
                             mapeamentos=json.loads(cred.mapeamentos or "{}"), coligada_id=cred.coligada_id)


def _api(cred: CredencialBancaria) -> canais.ClienteApi:
    return canais.ClienteApi(_credencial(cred), TRANSPORTES_TESTE.get(cred.id))


def _registrar_chamada(db: Session, cred: CredencialBancaria, operacao: str, referencia: str | None, ok: bool,
                       resposta) -> None:
    db.add(ChamadaApiBancaria(credencial_id=cred.id, operacao=operacao, referencia=(referencia or "")[:60] or None,
                              sucesso=ok, resposta=json.dumps(resposta, default=str)[:4000] if resposta is not None else None,
                              em=datetime.now()))


def chamar(db: Session, cred: CredencialBancaria, operacao: str, dados: dict, padrao: dict | None,
           referencia: str | None = None) -> dict:
    try:
        r = _api(cred).chamar(operacao, dados, padrao)
    except RegraNegocio as e:
        _registrar_chamada(db, cred, operacao, referencia, False, {"erro": str(e)})
        db.flush()
        raise
    _registrar_chamada(db, cred, operacao, referencia, True, r.get("resposta"))
    return r


def testar(db: Session, cred: CredencialBancaria) -> CredencialBancaria:
    try:
        if cred.canal in ("PASTA", "SFTP"):
            t = canais.transporte_arquivo(_credencial(cred))
            msg = f"Conectado: {len(t.listar_retornos())} arquivo(s) na pasta de retorno"
        elif cred.canal == "API":
            tok = _api(cred).token()
            msg = "Token obtido" if tok else "API sem autenticação OAuth configurada"
        else:
            msg = "Agregador configurado"
        cred.teste_ok, cred.ultima_mensagem = True, msg
    except (RegraNegocio, OSError) as e:
        cred.teste_ok, cred.ultima_mensagem = False, str(e)[:500]
    cred.testado_em = datetime.now()
    db.flush()
    return cred


def credencial_do_convenio(db: Session, convenio_id: int) -> CredencialBancaria | None:
    return db.scalar(select(CredencialBancaria).where(CredencialBancaria.convenio_id == convenio_id,
                                                      CredencialBancaria.ativo.is_(True)))


# ---- arquivos: remessa e retorno (H2H / VAN) -------------------------------------------------------------

def enviar_arquivo(db: Session, cred: CredencialBancaria, nome: str, conteudo: str) -> str:
    bruto = conteudo.encode("latin-1", errors="replace")
    try:
        protocolo = canais.transporte_arquivo(_credencial(cred)).enviar(nome, bruto)
        ok, msg = True, "Arquivo entregue"
    except (RegraNegocio, OSError) as e:
        protocolo, ok, msg = None, False, str(e)[:500]
    db.add(TrocaArquivo(credencial_id=cred.id, sentido="ENVIO", nome_arquivo=nome[:160],
                        hash_sha256=hashlib.sha256(bruto).hexdigest(), protocolo=protocolo, sucesso=ok, mensagem=msg,
                        em=datetime.now()))
    db.flush()
    if not ok:
        raise RegraNegocio(f"Falha ao transmitir: {msg}")
    return protocolo


def transmissor(db: Session, convenio_id: int):
    """Função `enviar(remessa, conteudo)` para `bancario.service.transmitir` quando o convênio tem canal de arquivo."""
    cred = credencial_do_convenio(db, convenio_id)
    if cred is None or cred.canal not in ("PASTA", "SFTP"):
        return None

    def enviar(remessa, conteudo):
        protocolo = enviar_arquivo(db, cred, remessa.nome_arquivo, conteudo)
        return protocolo, f"Remessa entregue pelo canal {cred.canal} ({cred.ambiente.lower()})"
    return enviar


def coletar_retornos(db: Session, cred: CredencialBancaria, usuario_id: int | None = None) -> dict:
    """Lê os arquivos da pasta de retorno, processa (pagamentos CNAB 240 ou cobrança CNAB 400) e arquiva."""
    from app.modules.bancario import service as bancario
    from app.modules.cobranca import service as cobranca
    from app.modules.cobranca.models import ConvenioCobranca
    t = canais.transporte_arquivo(_credencial(cred))
    feitos, erros = [], []
    for nome in t.listar_retornos():
        bruto = t.baixar(nome)
        h = hashlib.sha256(bruto).hexdigest()
        texto = bruto.decode("latin-1")
        try:
            with db.begin_nested():
                if db.scalar(select(TrocaArquivo.id).where(TrocaArquivo.hash_sha256 == h, TrocaArquivo.sentido == "RETORNO",
                                                           TrocaArquivo.sucesso.is_(True))):
                    raise RegraNegocio("arquivo já processado")
                if cred.convenio_id:
                    from app.modules.bancario.models import ConvenioBancario
                    conv = db.get(ConvenioBancario, cred.convenio_id)
                    bancario.importar_retorno(db, conv.coligada_id, conv.id, nome, texto, usuario_id)
                elif cred.convenio_cobranca_id:
                    cobranca.importar_retorno(db, db.get(ConvenioCobranca, cred.convenio_cobranca_id), nome, texto, usuario_id)
                else:
                    raise RegraNegocio("Credencial sem convênio")
            db.add(TrocaArquivo(credencial_id=cred.id, sentido="RETORNO", nome_arquivo=nome[:160], hash_sha256=h,
                                sucesso=True, mensagem="Processado", em=datetime.now()))
            t.arquivar(nome)
            feitos.append(nome)
        except (RegraNegocio, ValueError) as e:
            db.add(TrocaArquivo(credencial_id=cred.id, sentido="RETORNO", nome_arquivo=nome[:160], hash_sha256=h,
                                sucesso=False, mensagem=str(e)[:500], em=datetime.now()))
            if "já processado" in str(e):
                t.arquivar(nome)
            erros.append({"arquivo": nome, "erro": str(e)})
    db.flush()
    return {"processados": feitos, "erros": erros}


def coletar_todos(db: Session) -> dict:
    total = {"processados": 0, "erros": 0}
    for cred in db.scalars(select(CredencialBancaria).where(CredencialBancaria.ativo.is_(True),
                                                            CredencialBancaria.canal.in_(("PASTA", "SFTP")))):
        try:
            r = coletar_retornos(db, cred)
            total["processados"] += len(r["processados"])
            total["erros"] += len(r["erros"])
        except (RegraNegocio, OSError) as e:
            cred.teste_ok, cred.ultima_mensagem = False, f"Coleta falhou: {e}"[:500]
            total["erros"] += 1
    return total


# ---- pagamentos por API (Pix, boleto, TED) --------------------------------------------------------------

def _dados_ordem(db: Session, ordem) -> dict:
    from app.modules.bancario.models import Favorecido
    f = db.get(Favorecido, ordem.favorecido_id)
    return {"valor": f"{ordem.valor:.2f}", "chave": f.chave_pix, "descricao": f"Pagamento {ordem.seu_numero}",
            "idempotencia": f"ERP-ORDEM-{ordem.id}", "codigo_barras": ordem.codigo_barras or "",
            "data": f"{ordem.data_agendada:%Y-%m-%d}", "banco": f.codigo_banco, "agencia": f.agencia,
            "conta": f"{f.conta}{'-' + f.conta_dv if f.conta_dv else ''}", "documento": f.cpf_cnpj, "nome": f.nome,
            "protocolo": ordem.protocolo_banco or ""}


OPERACAO_MEIO = {"PIX": "pix", "BOLETO": "boleto", "TED": "ted", "TRIBUTO": "boleto"}


def transmitir_lote_api(db: Session, lote, usuario_id: int) -> dict:
    """Envia cada ordem autorizada do lote pela API do banco. Pix pode voltar já liquidado (instantâneo)."""
    from app.modules.bancario import service as bancario
    from app.modules.bancario.models import AUTORIZADA, ENVIADA, L_AUTORIZADO, L_ENVIADO, LIQUIDADA
    cred = credencial_do_convenio(db, lote.convenio_id)
    if cred is None or cred.canal != "API":
        raise RegraNegocio("Convênio sem canal de API configurado")
    if lote.estado not in (L_AUTORIZADO, L_ENVIADO):
        raise RegraNegocio("Lote ainda não autorizado")
    feitas, falhas = 0, []
    for ordem in lote.ordens:
        if ordem.estado != AUTORIZADA:
            continue
        op = OPERACAO_MEIO.get(ordem.meio)
        if op is None:
            falhas.append({"ordem": ordem.seu_numero, "erro": f"meio {ordem.meio} sem operação de API"})
            continue
        try:
            r = chamar(db, cred, f"{op}_pagar", _dados_ordem(db, ordem), canais.API_PAGAMENTO_PADRAO.get(f"{op}_pagar"),
                       ordem.seu_numero)
        except RegraNegocio as e:
            ordem.estado = "REJEITADA"
            bancario._evento(db, ordem, "REJEITADA", str(e)[:250], origem="BANCO")
            falhas.append({"ordem": ordem.seu_numero, "erro": str(e)})
            continue
        ordem.protocolo_banco = str(r.get("protocolo") or "")[:40] or ordem.protocolo_banco
        if r.get("e2e_id"):
            ordem.e2e_id = str(r["e2e_id"])[:40]
        estado = canais.estado_erp(r.get("status")) if r.get("status") else ENVIADA
        if estado == LIQUIDADA:
            bancario._liquidar(db, ordem, date.today(), ordem.valor, f"Liquidada pela API ({r.get('status')})", usuario_id)
        else:
            ordem.estado = estado if estado != "RESULTADO_DESCONHECIDO" else ENVIADA
            bancario._evento(db, ordem, ordem.estado, f"Enviada pela API ({r.get('status') or 'sem status'})",
                             origem="BANCO", protocolo=ordem.protocolo_banco, usuario_id=usuario_id)
        feitas += 1
    lote.estado = L_ENVIADO
    db.flush()
    return {"enviadas": feitas, "falhas": falhas}


def consultor(db: Session, ordem):
    """Função `consultar(ordem)` para `bancario.service.consultar_ordem` com canal de API."""
    cred = credencial_do_convenio(db, ordem.convenio_id)
    if cred is None or cred.canal != "API":
        return None
    op = OPERACAO_MEIO.get(ordem.meio)

    def consultar(o):
        r = chamar(db, cred, f"{op}_consultar", _dados_ordem(db, o), canais.API_PAGAMENTO_PADRAO.get(f"{op}_consultar"),
                   o.seu_numero)
        if r.get("e2e_id"):
            o.e2e_id = str(r["e2e_id"])[:40]
        return canais.estado_erp(r.get("status")), f"Consulta na API: {r.get('status')}"
    return consultar


def consultar_e_liquidar(db: Session, ordem, usuario_id: int):
    """Consulta pela API; se o banco confirma a liquidação, baixa o título (uma vez)."""
    from app.modules.bancario import service as bancario
    from app.modules.bancario.models import LIQUIDADA
    consultar = consultor(db, ordem)
    if consultar is None:
        return bancario.consultar_ordem(db, ordem)
    estado, mensagem = consultar(ordem)
    if estado == LIQUIDADA and not ordem.baixa_id:
        bancario._liquidar(db, ordem, date.today(), ordem.valor, mensagem, usuario_id)
    else:
        ordem.estado = estado
        bancario._evento(db, ordem, estado, mensagem, origem="BANCO", protocolo=ordem.protocolo_banco)
    db.flush()
    return ordem


# ---- boleto a pagar: linha digitável do título ou do PDF -------------------------------------------------

def ler_boleto_arquivo(conteudo: bytes, tipo: str | None) -> list[dict]:
    from app.modules.cobranca import service as cobranca
    texto = canais.texto_do_pdf(conteudo) if (tipo or "").endswith("pdf") or conteudo[:4] == b"%PDF" \
        else conteudo.decode("utf-8", errors="replace")
    saida = []
    for linha in canais.extrair_linhas_digitaveis(texto):
        try:
            saida.append(cobranca.ler_boleto_para_pagamento(linha))
        except RegraNegocio:
            continue
    if not saida:
        raise RegraNegocio("Nenhuma linha digitável válida encontrada no arquivo")
    return saida


def boleto_do_titulo(db: Session, titulo) -> dict | None:
    """Código de barras do boleto do fornecedor gravado na ficha do título (aba Integrações), conferido."""
    from app.modules.cobranca import service as cobranca
    from app.modules.financeiro.models import TituloComplemento
    c = db.scalar(select(TituloComplemento).where(TituloComplemento.titulo_id == titulo.id))
    if c is None or not (c.linha_digitavel or c.codigo_barras):
        return None
    lido = cobranca.ler_boleto_para_pagamento(c.linha_digitavel or c.codigo_barras)
    if lido["valor"] and abs(lido["valor"] - titulo.saldo) > Decimal("0.01"):
        raise RegraNegocio(f"Valor do boleto ({lido['valor']}) difere do saldo do título ({titulo.saldo})")
    return lido


# ---- cobrança Pix dinâmica pelo PSP (API Pix do Bacen) -----------------------------------------------------

def credencial_cobranca(db: Session, convenio_cobranca_id: int) -> CredencialBancaria | None:
    return db.scalar(select(CredencialBancaria).where(CredencialBancaria.convenio_cobranca_id == convenio_cobranca_id,
                                                      CredencialBancaria.ativo.is_(True), CredencialBancaria.canal == "API"))


def registrar_cob_no_psp(db: Session, cob) -> dict | None:
    """Com credencial de API no convênio de cobrança, cria a cobrança imediata no PSP e usa o copia-e-cola dele."""
    from app.modules.cobranca.models import ConvenioCobranca
    from app.modules.financeiro.models import Titulo
    cred = credencial_cobranca(db, cob.convenio_id)
    if cred is None:
        return None
    conv, titulo = db.get(ConvenioCobranca, cob.convenio_id), db.get(Titulo, cob.titulo_id)
    doc = titulo.parceiro.cpf_cnpj
    dados = {"txid": cob.txid, "expiracao": max(int((cob.expira_em - datetime.now()).total_seconds()), 60),
             "devedor_cnpj": doc, "devedor_nome": titulo.parceiro.nome[:200], "valor": f"{cob.valor:.2f}",
             "chave": conv.chave_pix, "mensagem": f"Título {titulo.prefixo}{titulo.numero}/{titulo.parcela}"}
    padrao = dict(canais.API_PIX_BACEN["cob_criar"])
    if len(doc) == 11:
        padrao["corpo"] = {**padrao["corpo"], "devedor": {"cpf": "{devedor_cnpj}", "nome": "{devedor_nome}"}}
    r = chamar(db, cred, "cob_criar", dados, padrao, cob.txid)
    if r.get("copia_cola"):
        cob.copia_cola = r["copia_cola"]
    cob.observacao = f"Registrada no PSP ({r.get('status') or 'ATIVA'}) {r.get('location') or ''}"[:255]
    db.flush()
    return r


def consultar_cob_no_psp(db: Session, cob, usuario_id: int | None) -> dict:
    """Consulta a cobrança no PSP; se já foi paga, confirma pelo mesmo caminho do webhook (sem baixar duas vezes)."""
    from app.modules.cobranca import service as cobranca
    cred = credencial_cobranca(db, cob.convenio_id)
    if cred is None:
        raise RegraNegocio("Convênio de cobrança sem credencial de API do PSP")
    r = chamar(db, cred, "cob_consultar", {"txid": cob.txid}, canais.API_PIX_BACEN["cob_consultar"], cob.txid)
    if (r.get("status") or "").upper() == "CONCLUIDA" and r.get("e2e_id"):
        horario = datetime.fromisoformat(str(r.get("horario") or datetime.now().isoformat()).replace("Z", "+00:00")).replace(tzinfo=None)
        cobranca.receber_pix(db, cob, str(r["e2e_id"]), Decimal(str(r.get("valor_pago") or cob.valor)), horario, usuario_id)
    return {"status": r.get("status"), "e2e_id": r.get("e2e_id"), "estado_erp": cob.estado}


# ---- Open Finance por agregador -----------------------------------------------------------------------

def sincronizar_agregador(db: Session, cred: CredencialBancaria, ate: date | None = None) -> dict:
    """Busca as transações da conta no agregador e grava como extrato do banco (pendente de conciliação).

    Autenticação no formato do agregador: a operação `auth` troca client_id/secret por uma chave que vai no
    cabeçalho `X-API-KEY` (ajuste o mapeamento `auth.campos.token` e `cabecalho_chave` para outro agregador)."""
    if cred.canal != "AGREGADOR" or not cred.conta_bancaria_id or not cred.conta_externa:
        raise RegraNegocio("Credencial de agregador sem conta vinculada")
    ate = ate or date.today()
    de = (cred.sincronizado_ate + timedelta(days=1)) if cred.sincronizado_ate else ate - timedelta(days=30)
    if de > ate:
        return {"importadas": 0, "de": de, "ate": ate}
    segredos = canais.decifrar_json(cred.segredos)
    mapas = json.loads(cred.mapeamentos or "{}")
    cabecalhos = {}
    auth = chamar(db, cred, "auth", {"client_id": cred.client_id, "client_secret": segredos.get("client_secret")},
                  canais.API_AGREGADOR["auth"], "auth")
    if auth.get("token"):
        cabecalhos[mapas.get("cabecalho_chave", "X-API-KEY")] = str(auth["token"])
    try:
        r = _api(cred).chamar("transacoes", {"conta_externa": cred.conta_externa, "de": f"{de:%Y-%m-%d}",
                                             "ate": f"{ate:%Y-%m-%d}"}, canais.API_AGREGADOR["transacoes"], cabecalhos)
    except RegraNegocio as e:
        _registrar_chamada(db, cred, "transacoes", cred.conta_externa, False, {"erro": str(e)})
        db.flush()
        raise
    _registrar_chamada(db, cred, "transacoes", cred.conta_externa, True, {"quantidade": len(r.get("lista") or [])})
    novos, duplicadas = gravar_extrato(db, cred.conta_bancaria_id, r.get("lista") or [], de, ate,
                                       f"{cred.id}|{json.dumps(r.get('resposta'), default=str, sort_keys=True)}")
    cred.sincronizado_ate = ate
    db.flush()
    return {"importadas": novos, "duplicadas": duplicadas, "de": de, "ate": ate}


def gravar_extrato(db: Session, conta_bancaria_id: int, lista: list[dict], de: date, ate: date,
                   assinatura: str) -> tuple[int, int]:
    """Transações do agregador (formato Pluggy) viram linhas de extrato pendentes de conciliação, sem repetir o id
    da transação na conta. Devolve (novas, duplicadas)."""
    from app.modules.bancario.models import L_PENDENTE, ExtratoImportado, LinhaExtrato
    itens = canais.transacoes_agregador(lista)
    ext = ExtratoImportado(conta_bancaria_id=conta_bancaria_id, nome_arquivo=f"agregador {de} a {ate}",
                           hash_arquivo=hashlib.sha256(f"{conta_bancaria_id}|{de}|{ate}|{assinatura}".encode()).hexdigest(),
                           formato="API", inicio=de, fim=ate)
    db.add(ext)
    db.flush()
    novos = duplicadas = 0
    for t in itens:
        if db.scalar(select(LinhaExtrato.id).where(LinhaExtrato.conta_bancaria_id == conta_bancaria_id,
                                                   LinhaExtrato.fitid == t["fitid"][:80])):
            duplicadas += 1
            continue
        db.add(LinhaExtrato(extrato_id=ext.id, conta_bancaria_id=conta_bancaria_id, fitid=t["fitid"][:80],
                            data=t["data"], valor=q(t["valor"]), tipo="CREDIT" if t["valor"] > 0 else "DEBIT",
                            descricao=t["descricao"] or "Transação", documento=(t["documento"] or None), estado=L_PENDENTE))
        novos += 1
    ext.transacoes, ext.duplicadas = novos, duplicadas
    db.flush()
    return novos, duplicadas


def sincronizar_todos_agregadores(db: Session) -> dict:
    """Rotina `sincronizar_agregadores`: canais AGREGADOR e as conexões Open Finance ativas (`openfinance.py`)."""
    from app.modules.bancario import openfinance
    total = openfinance.sincronizar_todas(db)
    for cred in db.scalars(select(CredencialBancaria).where(CredencialBancaria.ativo.is_(True),
                                                            CredencialBancaria.canal == "AGREGADOR")):
        try:
            total["importadas"] += sincronizar_agregador(db, cred)["importadas"]
        except RegraNegocio as e:
            cred.teste_ok, cred.ultima_mensagem = False, f"Sincronização falhou: {e}"[:500]
            total["erros"] += 1
    return total
