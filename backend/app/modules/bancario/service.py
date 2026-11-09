"""Regras da central bancária.

A regra inegociável do briefing manda no módulo: **enviar uma remessa não é pagar**. A baixa do título
só acontece com confirmação de liquidação (retorno, API ou confirmação manual com evidência), nunca no
envio nem no aceite/agendamento. Invariantes garantidos aqui:

- uma mesma ordem não origina duas baixas (`OrdemBancaria.baixa_id`);
- um título não entra em duas ordens abertas ao mesmo tempo;
- lote só é transmitido com autorização, e quem montou não autoriza quando o convênio exige aprovação.
"""
import hashlib
import secrets
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio, ZERO, q
from app.config import settings
from app.modules.bancario import cnab240
from app.modules.bancario.models import (
    ACEITA, AUTORIZADA, CANCELADA, CANCELAMENTO_SOLICITADO, CONCILIADA, DEVOLVIDA, ENVIADA, LIQUIDADA,
    LIQUIDADA_PARCIAL, L_AGUARDANDO, L_AUTORIZADO, L_CANCELADO, L_ENVIADO, L_PREPARADO, L_PROCESSADO,
    L_REMESSA_GERADA, ORDEM_ABERTA, PREPARADA, RECEBIDA_BANCO, REJEITADA, RESULTADO_DESCONHECIDO,
    ConvenioBancario, EventoOrdem, Favorecido, LotePagamento, OrdemBancaria, RemessaBancaria, RetornoBancario,
)
from app.modules.core.models import Filial
from app.modules.financeiro import service as financeiro
from app.modules.financeiro.models import PAGAR, PENDENTES, ContaBancaria, MovimentoBancario, Titulo
from app.modules.financeiro.schemas import BaixaIn
from app.modules.integracoes import service as integracoes
from app.modules.workflow import service as wkf
from app.modules.workflow.models import ProcessoWorkflow

PROCESSO_LOTE = "LOTE_PAGAMENTO"
FORMA_POR_MEIO = {"TED": "TED", "PIX": "PIX", "BOLETO": "BOLETO", "DOC": "TED", "CREDITO_CONTA": "TED"}


def _evento(db: Session, ordem: OrdemBancaria, estado: str, mensagem: str, origem: str = "ERP",
            protocolo: str | None = None, usuario_id: int | None = None) -> None:
    db.add(EventoOrdem(ordem_id=ordem.id, data=datetime.now(), origem=origem, estado=estado,
                       mensagem=mensagem[:255], protocolo=protocolo, usuario_id=usuario_id))


def convenio(db: Session, convenio_id: int, coligada_id: int) -> ConvenioBancario:
    c = db.get(ConvenioBancario, convenio_id)
    if c is None or c.coligada_id != coligada_id:
        raise RegraNegocio("Convênio bancário não encontrado nesta coligada")
    if not c.ativo:
        raise RegraNegocio(f"Convênio {c.codigo} está inativo")
    return c


def validar_favorecido(db: Session, favorecido: Favorecido, meio: str) -> None:
    """Antes de pagar: titularidade, aprovação e dados completos do meio escolhido (ERP-0117/0118)."""
    if not favorecido.ativo:
        raise RegraNegocio(f"Favorecido {favorecido.nome} está inativo")
    if favorecido.status_aprovacao != "APROVADO":
        raise RegraNegocio(f"Favorecido {favorecido.nome} está {favorecido.status_aprovacao.lower()}: "
                           "aprove o cadastro antes de incluir em lote")
    if meio == "PIX":
        if not favorecido.chave_pix:
            raise RegraNegocio(f"Favorecido {favorecido.nome} sem chave Pix cadastrada")
    elif not (favorecido.codigo_banco and favorecido.agencia and favorecido.conta):
        raise RegraNegocio(f"Favorecido {favorecido.nome} sem banco, agência e conta para {meio}")
    if not favorecido.titularidade_conferida:
        raise RegraNegocio(f"Titularidade do favorecido {favorecido.nome} não conferida")


def aprovar_favorecido(db: Session, favorecido: Favorecido, usuario_id: int, conferida: bool = True
                       ) -> Favorecido:
    favorecido.status_aprovacao = "APROVADO"
    favorecido.titularidade_conferida = conferida
    favorecido.aprovado_por = usuario_id
    favorecido.aprovado_em = datetime.now()
    db.flush()
    return favorecido


def _favorecido_do_titulo(db: Session, titulo: Titulo, coligada_id: int) -> Favorecido | None:
    return db.scalars(select(Favorecido).where(
        Favorecido.coligada_id == coligada_id, Favorecido.parceiro_id == titulo.parceiro_id,
        Favorecido.ativo).order_by(Favorecido.status_aprovacao.desc())).first()


def elegiveis(db: Session, coligada_id: int, filiais: list[int], data_alvo: date,
              convenio_id: int | None = None) -> list[dict]:
    """Fábrica de pagamentos: títulos a pagar que podem virar ordem, com o motivo de quem não pode."""
    titulos = db.scalars(select(Titulo).where(
        Titulo.filial_id.in_(filiais), Titulo.tipo == PAGAR, Titulo.status.in_(PENDENTES),
        Titulo.data_previsao_baixa <= data_alvo).order_by(Titulo.vencimento, Titulo.id)).all()
    em_ordem = {o.titulo_id for o in db.scalars(select(OrdemBancaria).where(
        OrdemBancaria.coligada_id == coligada_id, OrdemBancaria.estado.in_(ORDEM_ABERTA),
        OrdemBancaria.titulo_id.is_not(None)))}
    saida = []
    for titulo in titulos:
        favorecido = _favorecido_do_titulo(db, titulo, coligada_id)
        impedimentos = []
        if titulo.id in em_ordem:
            impedimentos.append("já existe ordem bancária aberta para este título")
        from app.modules.cadastros.complementos_one import bloqueio_ativo
        bloq = bloqueio_ativo(db, titulo.id)
        if bloq is not None:
            impedimentos.append(f"pagamento bloqueado: {bloq.motivo}")
        if favorecido is None:
            impedimentos.append("fornecedor sem favorecido cadastrado")
        else:
            try:
                validar_favorecido(db, favorecido, "PIX" if favorecido.chave_pix else "TED")
            except RegraNegocio as exc:
                impedimentos.append(str(exc))
        duplicidade = db.scalars(select(OrdemBancaria).where(
            OrdemBancaria.coligada_id == coligada_id, OrdemBancaria.estado.in_(ORDEM_ABERTA),
            OrdemBancaria.valor == titulo.saldo, OrdemBancaria.data_agendada == data_alvo,
            OrdemBancaria.favorecido_id == (favorecido.id if favorecido else 0))).first()
        saida.append({
            "titulo_id": titulo.id, "filial_id": titulo.filial_id, "documento": titulo.numero,
            "parcela": titulo.parcela, "parceiro_id": titulo.parceiro_id,
            "parceiro": titulo.parceiro_nome, "vencimento": titulo.vencimento, "saldo": titulo.saldo,
            "favorecido_id": favorecido.id if favorecido else None,
            "favorecido": favorecido.nome if favorecido else None,
            "meio_sugerido": "PIX" if (favorecido and favorecido.chave_pix) else "TED",
            "elegivel": not impedimentos, "impedimentos": impedimentos,
            "alerta_duplicidade": bool(duplicidade),
            "vencido": titulo.vencimento < date.today(),
        })
    return saida


def montar_lote(db: Session, *, coligada_id: int, convenio_id: int, data_alvo: date,
                itens: list[dict], usuario_id: int, filiais: list[int], observacao: str | None = None
                ) -> LotePagamento:
    """Cria o lote e as ordens. Valida favorecido, duplicidade e teto do convênio (ERP-0118)."""
    c = convenio(db, convenio_id, coligada_id)
    if not itens:
        raise RegraNegocio("Informe ao menos um título ou pagamento avulso")
    if data_alvo < date.today():
        raise RegraNegocio("Data alvo no passado")
    numero = (db.scalar(select(func.max(LotePagamento.numero)).where(
        LotePagamento.coligada_id == coligada_id)) or 0) + 1
    lote = LotePagamento(coligada_id=coligada_id, convenio_id=c.id, numero=numero, data_alvo=data_alvo,
                         estado=L_PREPARADO, criado_por=usuario_id, observacao=observacao)
    db.add(lote)
    db.flush()

    total = ZERO
    for item in itens:
        titulo = db.get(Titulo, item["titulo_id"]) if item.get("titulo_id") else None
        meio = (item.get("meio") or "TED").upper()
        if titulo is not None:
            if titulo.filial_id not in filiais:
                raise RegraNegocio(f"Título {titulo.id} fora das filiais permitidas")
            if titulo.tipo != PAGAR:
                raise RegraNegocio(f"Título {titulo.id} não é a pagar")
            if titulo.status not in PENDENTES:
                raise RegraNegocio(f"Título {titulo.numero}/{titulo.parcela} está {titulo.status}")
            from app.modules.cadastros.complementos_one import bloqueio_ativo
            if bloqueio_ativo(db, titulo.id):
                raise RegraNegocio(f"Título {titulo.numero}/{titulo.parcela} com pagamento bloqueado")
            aberta = db.scalars(select(OrdemBancaria).where(
                OrdemBancaria.titulo_id == titulo.id, OrdemBancaria.estado.in_(ORDEM_ABERTA))).first()
            if aberta:
                raise RegraNegocio(f"Título {titulo.numero}/{titulo.parcela} já está na ordem {aberta.id}")
            valor = q(Decimal(str(item.get("valor") or titulo.saldo)))
            if valor > titulo.saldo:
                raise RegraNegocio(f"Valor {valor} maior que o saldo do título ({titulo.saldo})")
        else:
            valor = q(Decimal(str(item["valor"])))
        if valor <= 0:
            raise RegraNegocio("Valor da ordem deve ser positivo")
        favorecido = db.get(Favorecido, item["favorecido_id"])
        if favorecido is None or favorecido.coligada_id != coligada_id:
            raise RegraNegocio("Favorecido não encontrado nesta coligada")
        validar_favorecido(db, favorecido, meio)
        barras = linha = None
        if meio == "BOLETO":
            from app.modules.bancario import integracao
            lido = None
            if item.get("linha_digitavel") or item.get("codigo_barras"):
                from app.modules.cobranca.service import ler_boleto_para_pagamento
                lido = ler_boleto_para_pagamento(item.get("linha_digitavel") or item["codigo_barras"])
            elif titulo is not None:
                lido = integracao.boleto_do_titulo(db, titulo)  # gravado na ficha do título (aba Integrações)
            if lido is None:
                raise RegraNegocio("Pagamento de boleto exige a linha digitável (na ficha do título ou no item)")
            barras, linha = lido["codigo_barras"], lido["linha_digitavel"]
        ordem = OrdemBancaria(
            coligada_id=coligada_id, convenio_id=c.id, lote_id=lote.id,
            titulo_id=titulo.id if titulo else None, favorecido_id=favorecido.id, meio=meio,
            data_agendada=item.get("data_agendada") or data_alvo, valor=valor, estado=PREPARADA,
            seu_numero=f"ORD{lote.numero:05d}{len(lote.ordens) + 1:03d}", codigo_barras=barras, linha_digitavel=linha,
            historico=item.get("historico") or (f"{titulo.numero}/{titulo.parcela}" if titulo else "Pagamento"))
        db.add(ordem)
        db.flush()
        _evento(db, ordem, PREPARADA, "Ordem criada pela fábrica de pagamentos", usuario_id=usuario_id)
        total += valor

    lote.quantidade = len(itens)
    lote.valor_total = total
    if c.limite_lote and total > c.limite_lote:
        raise RegraNegocio(f"Lote de {total} excede o limite do convênio ({c.limite_lote})")
    db.flush()
    return lote


def enviar_para_aprovacao(db: Session, lote: LotePagamento, usuario_id: int) -> LotePagamento:
    if lote.estado != L_PREPARADO:
        raise RegraNegocio(f"Lote em {lote.estado} não pode ser enviado para aprovação")
    c = db.get(ConvenioBancario, lote.convenio_id)
    lote.estado = L_AGUARDANDO
    for ordem in lote.ordens:
        ordem.estado = "AGUARDANDO_AUTORIZACAO"
        _evento(db, ordem, ordem.estado, "Lote enviado para autorização", usuario_id=usuario_id)
    processo = db.scalars(select(ProcessoWorkflow).where(ProcessoWorkflow.codigo == PROCESSO_LOTE,
                                                         ProcessoWorkflow.ativo)).first()
    if processo:
        wkf.abrir(db, codigo_processo=PROCESSO_LOTE, coligada_id=lote.coligada_id,
                  filial_id=c.filial_id if c else None, documento_tipo="LOTE_PAGAMENTO",
                  documento_id=lote.id, descricao=f"Lote {lote.numero} · {lote.quantidade} ordens",
                  solicitante_id=usuario_id, valor=lote.valor_total,
                  documento_numero=str(lote.numero))
    db.flush()
    return lote


def hash_lote(lote: LotePagamento) -> str:
    """Impressão digital do conteúdo do lote: ordens, favorecidos, valores, datas e meios (ordem estável)."""
    partes = ["|".join(str(getattr(o, c, "")) for c in ("id", "favorecido_id", "valor", "data_agendada", "meio", "titulo_id"))
              for o in sorted(lote.ordens, key=lambda x: x.id) if o.estado != "CANCELADA"]
    return hashlib.sha256("\n".join(partes).encode()).hexdigest()


def autorizar(db: Session, lote: LotePagamento, usuario_id: int, usuario_admin: bool = False
              ) -> LotePagamento:
    """Autoriza o lote. Com workflow configurado, exige a instância aprovada; sem ele, exige segregação."""
    if lote.estado not in (L_PREPARADO, L_AGUARDANDO):
        raise RegraNegocio(f"Lote em {lote.estado} não pode ser autorizado")
    c = db.get(ConvenioBancario, lote.convenio_id)
    processo = db.scalars(select(ProcessoWorkflow).where(ProcessoWorkflow.codigo == PROCESSO_LOTE,
                                                         ProcessoWorkflow.ativo)).first()
    if processo:
        if not wkf.aprovado(db, "LOTE_PAGAMENTO", lote.id):
            estado = wkf.estado_do_documento(db, "LOTE_PAGAMENTO", lote.id) or "sem instância"
            raise RegraNegocio(f"Workflow do lote está em '{estado}': conclua a aprovação antes de autorizar")
    elif c and c.exige_aprovacao and lote.criado_por == usuario_id:  # vale também para o administrador
        raise RegraNegocio("Segregação de funções: quem montou o lote não pode autorizá-lo")
    lote.estado = L_AUTORIZADO
    lote.aprovado_por = usuario_id
    lote.aprovado_em = datetime.now()
    lote.hash_aprovado = hash_lote(lote)  # v5 09-03: a aprovação vale para este conteúdo exato
    for ordem in lote.ordens:
        if ordem.estado in (PREPARADA, "AGUARDANDO_AUTORIZACAO"):
            ordem.estado = AUTORIZADA
            _evento(db, ordem, AUTORIZADA, "Lote autorizado", usuario_id=usuario_id)
    db.flush()
    return lote


def cancelar_lote(db: Session, lote: LotePagamento, motivo: str, usuario_id: int) -> LotePagamento:
    if lote.estado in (L_ENVIADO, L_PROCESSADO):
        raise RegraNegocio("Lote já transmitido: cancele as ordens individualmente junto ao banco")
    lote.estado = L_CANCELADO
    lote.motivo_cancelamento = motivo[:255]
    for ordem in lote.ordens:
        if ordem.estado in (PREPARADA, "AGUARDANDO_AUTORIZACAO", AUTORIZADA):
            ordem.estado = CANCELADA
            ordem.motivo_cancelamento = motivo[:255]
            _evento(db, ordem, CANCELADA, f"Lote cancelado: {motivo}", usuario_id=usuario_id)
    wkf.cancelar_do_documento(db, "LOTE_PAGAMENTO", lote.id, usuario_id, motivo)
    db.flush()
    return lote


def _empresa(db: Session, c: ConvenioBancario) -> cnab240.Empresa:
    filial = db.get(Filial, c.filial_id)
    if filial is None:
        raise RegraNegocio("Filial do convênio não encontrada")
    return cnab240.Empresa(
        cnpj=filial.cnpj, nome=filial.razao_social, codigo_banco=c.codigo_banco, nome_banco=c.nome_banco,
        agencia=c.agencia, agencia_dv=c.agencia_dv, conta=c.conta, conta_dv=c.conta_dv,
        convenio=c.convenio_banco or c.codigo, cidade=getattr(filial, "cidade", "") or "",
        uf=getattr(filial, "uf", "") or "", cep=getattr(filial, "cep", "") or "",
        logradouro=getattr(filial, "logradouro", "") or "", numero=getattr(filial, "numero", "") or "")


def gerar_remessa(db: Session, lote: LotePagamento, usuario_id: int) -> RemessaBancaria:
    """Gera o arquivo CNAB 240 do lote autorizado (ERP-0119/0120)."""
    if lote.estado != L_AUTORIZADO:
        raise RegraNegocio(f"Lote em {lote.estado}: só lote autorizado gera remessa")
    if lote.hash_aprovado and hash_lote(lote) != lote.hash_aprovado:
        raise RegraNegocio("O conteúdo do lote mudou depois da aprovação: reenvie para aprovação")
    c = convenio(db, lote.convenio_id, lote.coligada_id)
    if c.layout != "CNAB240":
        raise RegraNegocio(f"Layout {c.layout} ainda não implementado; use CNAB240")
    ordens = [o for o in lote.ordens if o.estado == AUTORIZADA]
    if not ordens:
        raise RegraNegocio("Lote sem ordens autorizadas")
    empresa = _empresa(db, c)
    itens = []
    for ordem in ordens:
        favorecido = db.get(Favorecido, ordem.favorecido_id)
        itens.append(cnab240.ItemPagamento(
            seu_numero=ordem.seu_numero, favorecido_nome=favorecido.nome,
            favorecido_documento=favorecido.cpf_cnpj, meio=ordem.meio, data_pagamento=ordem.data_agendada,
            valor=ordem.valor, codigo_banco=favorecido.codigo_banco, agencia=favorecido.agencia,
            agencia_dv=favorecido.agencia_dv or "", conta=favorecido.conta,
            conta_dv=favorecido.conta_dv or "", chave_pix=favorecido.chave_pix,
            historico=ordem.historico or "", codigo_barras=ordem.codigo_barras,
            vencimento=db.get(Titulo, ordem.titulo_id).vencimento if ordem.titulo_id else None))
    c.sequencial_remessa += 1
    conteudo, meta = cnab240.gerar(empresa, itens, sequencial=c.sequencial_remessa,
                                   tipo_servico=c.tipo_servico, versao_arquivo=c.versao_layout,
                                   versao_lote=c.versao_lote)
    remessa = RemessaBancaria(
        coligada_id=lote.coligada_id, convenio_id=c.id, lote_id=lote.id, sequencial=c.sequencial_remessa,
        nome_arquivo=f"REM{c.codigo_banco}{c.sequencial_remessa:06d}.REM", layout=c.layout,
        conteudo=conteudo, hash_arquivo=hashlib.sha256(conteudo.encode()).hexdigest(),
        quantidade_registros=meta["linhas"], quantidade_lotes=meta["lotes"], valor_total=meta["valor_total"],
        estado="GERADA", canal=c.canal, gerada_por=usuario_id,
        idempotency_key=f"{c.id}-{lote.id}-{c.sequencial_remessa}")
    db.add(remessa)
    db.flush()
    for sequencia, ordem in enumerate(ordens, start=1):
        ordem.sequencial_cnab = sequencia
        _evento(db, ordem, ordem.estado, f"Incluída na remessa {remessa.sequencial}")
    lote.estado = L_REMESSA_GERADA
    db.flush()
    return remessa


def transmitir(db: Session, remessa: RemessaBancaria, usuario_id: int, enviar=None) -> RemessaBancaria:
    """Transmite a remessa. Envio ≠ pagamento: as ordens ficam ENVIADA, nenhum título é baixado.

    `enviar(remessa, conteudo)` devolve (protocolo, mensagem). Sem transporte configurado
    (FISCAL_SEFAZ_MODO=SIMULADO vale também aqui), registra o protocolo local e segue o fluxo.
    """
    if remessa.estado not in ("GERADA", "REJEITADA"):
        raise RegraNegocio(f"Remessa em {remessa.estado} não pode ser transmitida")
    lote = db.get(LotePagamento, remessa.lote_id)
    if lote is None or lote.estado not in (L_REMESSA_GERADA, L_ENVIADO):
        raise RegraNegocio("Lote da remessa não está pronto para transmissão")
    c = db.get(ConvenioBancario, remessa.convenio_id)
    remessa.tentativas += 1
    if enviar is None:
        from app.modules.bancario import integracao
        enviar = integracao.transmissor(db, remessa.convenio_id)  # canal PASTA/SFTP configurado no convênio
    if enviar is not None:
        protocolo, mensagem = enviar(remessa, remessa.conteudo)
    elif settings.fiscal_sefaz_modo == "REAL":
        raise RegraNegocio("Transmissão REAL exige o canal bancário homologado (SFTP/API) configurado; "
                           "nenhuma credencial de banco está cadastrada")
    else:
        protocolo = f"SIM{datetime.now():%Y%m%d%H%M%S}{secrets.token_hex(2).upper()}"
        mensagem = f"Transmissão simulada pelo canal {c.canal if c else 'ARQUIVO'}"
    remessa.estado = "ENVIADA"
    remessa.transmitida_em = datetime.now()
    remessa.protocolo = protocolo
    remessa.ultima_resposta = mensagem
    lote.estado = L_ENVIADO
    for ordem in lote.ordens:
        if ordem.estado == AUTORIZADA:
            ordem.estado = ENVIADA
            ordem.protocolo_banco = protocolo
            _evento(db, ordem, ENVIADA, mensagem, protocolo=protocolo, usuario_id=usuario_id)
    integracoes.publicar(db, "remessa.transmitida", f"REMESSA:{remessa.id}", {
        "remessaId": remessa.id, "loteId": lote.id, "protocolo": protocolo,
        "valorTotal": remessa.valor_total, "quantidade": lote.quantidade})
    db.flush()
    return remessa


def _liquidar(db: Session, ordem: OrdemBancaria, data_liquidacao: date, valor: Decimal, mensagem: str,
              usuario_id: int | None, origem: str = "BANCO") -> None:
    """Confirmação de liquidação: aqui, e só aqui, o título é baixado."""
    if ordem.baixa_id:  # invariante: uma instrução bancária não origina duas baixas
        _evento(db, ordem, ordem.estado, "Liquidação repetida ignorada (já havia baixa)", origem=origem)
        return
    ordem.data_liquidacao = data_liquidacao
    ordem.valor_efetivado = q(valor)
    ordem.estado = LIQUIDADA if q(valor) >= ordem.valor else LIQUIDADA_PARCIAL
    if ordem.titulo_id:
        titulo = db.get(Titulo, ordem.titulo_id)
        c = db.get(ConvenioBancario, ordem.convenio_id)
        if titulo is None or c is None:
            raise RegraNegocio("Título ou convênio da ordem não encontrado")
        if titulo.status in PENDENTES:
            baixa = financeiro.baixar(db, titulo, BaixaIn(
                conta_bancaria_id=c.conta_bancaria_id, data=data_liquidacao,
                forma_pagamento="PIX" if ordem.meio == "PIX" else "TED",
                numero_documento=(ordem.e2e_id or ordem.protocolo_banco or ordem.seu_numero)[:30],
                valor=min(q(valor), titulo.saldo),
                historico=f"Liquidação da ordem {ordem.seu_numero} · {mensagem}"[:200]),
                usuario_id=usuario_id)
            ordem.baixa_id = baixa.id
    _evento(db, ordem, ordem.estado, mensagem, origem=origem, protocolo=ordem.protocolo_banco,
            usuario_id=usuario_id)
    integracoes.publicar(db, "pagamento.liquidado", f"ORDEM:{ordem.id}", {
        "ordemId": ordem.id, "tituloId": ordem.titulo_id, "valor": ordem.valor_efetivado,
        "dataLiquidacao": data_liquidacao, "estado": ordem.estado})


def importar_retorno(db: Session, coligada_id: int, convenio_id: int, nome_arquivo: str, conteudo: str,
                     usuario_id: int) -> RetornoBancario:
    """Lê o retorno e atualiza cada ordem individualmente (ERP-0123). Só liquidação gera baixa."""
    c = convenio(db, convenio_id, coligada_id)
    digest = hashlib.sha256(conteudo.encode()).hexdigest()
    repetido = db.scalar(select(RetornoBancario).where(RetornoBancario.hash_arquivo == digest,
                                                       RetornoBancario.convenio_id == c.id))
    if repetido:
        raise RegraNegocio(f"Retorno já processado em {repetido.processado_em:%d/%m/%Y %H:%M} "
                           f"(retorno {repetido.id})")
    itens = cnab240.ler_retorno(conteudo)
    if not itens:
        raise RegraNegocio("Nenhum segmento A reconhecido no arquivo de retorno")
    retorno = RetornoBancario(
        coligada_id=coligada_id, convenio_id=c.id, nome_arquivo=nome_arquivo[:60], hash_arquivo=digest,
        conteudo=conteudo, processado_em=datetime.now(), quantidade_itens=len(itens), usuario_id=usuario_id)
    db.add(retorno)
    db.flush()

    for item in itens:
        ordem = db.scalars(select(OrdemBancaria).where(
            OrdemBancaria.coligada_id == coligada_id, OrdemBancaria.seu_numero == item["seu_numero"])).first()
        if ordem is None:
            retorno.nao_identificadas += 1
            continue
        if retorno.remessa_id is None and ordem.lote_id:
            remessa = db.scalars(select(RemessaBancaria).where(
                RemessaBancaria.lote_id == ordem.lote_id)).first()
            retorno.remessa_id = remessa.id if remessa else None
        estado, mensagem = item["estado"], f"{item['codigo']} · {item['mensagem']}"
        # a data da baixa é a da efetivação informada pelo banco; sem ela (ou com data futura, que seria
        # agendamento e não liquidação), vale a data em que a confirmação foi processada
        data_efetiva = _data_cnab(item["data_efetiva"]) or _data_cnab(item["data_pagamento"]) or date.today()
        data_efetiva = min(data_efetiva, date.today())
        if estado == "LIQUIDADA":
            valor = item["valor_efetivo"] or item["valor"] or ordem.valor
            _liquidar(db, ordem, data_efetiva, valor, mensagem, usuario_id)
            retorno.liquidadas += 1
            retorno.valor_liquidado += q(valor)
        elif estado == "ACEITA":
            ordem.estado = ACEITA
            ordem.ocorrencia_codigo, ordem.ocorrencia_mensagem = item["codigo"], mensagem[:255]
            _evento(db, ordem, ACEITA, mensagem, origem="BANCO")
            retorno.aceitas += 1
        elif estado in ("REJEITADA", "DEVOLVIDA"):
            ordem.estado = REJEITADA if estado == "REJEITADA" else DEVOLVIDA
            ordem.ocorrencia_codigo, ordem.ocorrencia_mensagem = item["codigo"], mensagem[:255]
            _evento(db, ordem, ordem.estado, mensagem, origem="BANCO")
            retorno.rejeitadas += 1
            retorno.valor_rejeitado += q(item["valor"] or ordem.valor)
        else:
            ordem.estado = RESULTADO_DESCONHECIDO
            ordem.ocorrencia_codigo, ordem.ocorrencia_mensagem = item["codigo"], mensagem[:255]
            _evento(db, ordem, RESULTADO_DESCONHECIDO, mensagem, origem="BANCO")
    lote = db.get(LotePagamento, db.scalar(select(RemessaBancaria.lote_id).where(
        RemessaBancaria.id == retorno.remessa_id)) if retorno.remessa_id else None)
    if lote is not None:
        lote.estado = L_PROCESSADO
    db.flush()
    return retorno


def _data_cnab(valor: str | None) -> date | None:
    if not valor or not valor.strip("0 "):
        return None
    try:
        return datetime.strptime(valor.strip(), "%d%m%Y").date()
    except ValueError:
        return None


def confirmar_liquidacao(db: Session, ordem: OrdemBancaria, data_liquidacao: date, valor: Decimal,
                         evidencia: str, usuario_id: int) -> OrdemBancaria:
    """Confirmação manual, com evidência — para API sem retorno de arquivo ou comprovante avulso."""
    if ordem.estado in (LIQUIDADA, CONCILIADA):
        raise RegraNegocio("Ordem já liquidada")
    if ordem.estado not in (ENVIADA, RECEBIDA_BANCO, ACEITA, RESULTADO_DESCONHECIDO, LIQUIDADA_PARCIAL):
        raise RegraNegocio(f"Ordem em {ordem.estado} não pode ser liquidada")
    if not evidencia.strip():
        raise RegraNegocio("Informe a evidência da liquidação (protocolo, comprovante ou E2E)")
    _liquidar(db, ordem, data_liquidacao, valor, f"Confirmação manual: {evidencia}", usuario_id, origem="ERP")
    db.flush()
    return ordem


def consultar_ordem(db: Session, ordem: OrdemBancaria, consultar=None) -> OrdemBancaria:
    """Consulta o estado no banco (ERP-0129). Sem canal, apenas registra a tentativa."""
    if not ordem.protocolo_banco:
        raise RegraNegocio("Ordem sem protocolo bancário: nada a consultar")
    if consultar is None:
        _evento(db, ordem, ordem.estado, "Consulta registrada; canal bancário não configurado", origem="ERP")
        db.flush()
        return ordem
    estado, mensagem = consultar(ordem)
    ordem.estado = estado
    _evento(db, ordem, estado, mensagem, origem="BANCO", protocolo=ordem.protocolo_banco)
    db.flush()
    return ordem


def cancelar_ordem(db: Session, ordem: OrdemBancaria, motivo: str, usuario_id: int) -> OrdemBancaria:
    """Antes de transmitir, cancela; depois, só solicita o cancelamento e espera o banco."""
    if ordem.estado in (LIQUIDADA, CONCILIADA):
        raise RegraNegocio("Ordem liquidada não é cancelada: trate por devolução/estorno")
    if ordem.estado in (PREPARADA, "AGUARDANDO_AUTORIZACAO", AUTORIZADA):
        ordem.estado = CANCELADA
        mensagem = f"Cancelada antes da transmissão: {motivo}"
    elif ordem.estado in (ENVIADA, RECEBIDA_BANCO, ACEITA, RESULTADO_DESCONHECIDO):
        ordem.estado = CANCELAMENTO_SOLICITADO
        mensagem = f"Cancelamento solicitado ao banco: {motivo}"
    else:
        raise RegraNegocio(f"Ordem em {ordem.estado} não aceita cancelamento")
    ordem.motivo_cancelamento = motivo[:255]
    _evento(db, ordem, ordem.estado, mensagem, usuario_id=usuario_id)
    db.flush()
    return ordem


def conciliar(db: Session, coligada_id: int, conta_id: int, de: date, ate: date) -> dict:
    """Ordens liquidadas × extrato da conta (ERP-0127): o que casa, o que falta de cada lado."""
    conta = db.get(ContaBancaria, conta_id)
    if conta is None or conta.coligada_id != coligada_id:
        raise RegraNegocio("Conta/caixa não encontrada nesta coligada")
    ordens = list(db.scalars(select(OrdemBancaria).where(
        OrdemBancaria.coligada_id == coligada_id, OrdemBancaria.estado.in_((LIQUIDADA, LIQUIDADA_PARCIAL)),
        OrdemBancaria.data_liquidacao >= de, OrdemBancaria.data_liquidacao <= ate)))
    movimentos = list(db.scalars(select(MovimentoBancario).where(
        MovimentoBancario.conta_bancaria_id == conta_id, MovimentoBancario.data >= de,
        MovimentoBancario.data <= ate, MovimentoBancario.tipo == "DEBITO")))
    usados: set[int] = set()
    correspondencias, sem_extrato = [], []
    for ordem in ordens:
        casado = next((m for m in movimentos if m.id not in usados and m.baixa_id
                       and m.baixa_id == ordem.baixa_id), None)
        if casado is None:
            casado = next((m for m in movimentos if m.id not in usados
                           and q(m.valor) == q(ordem.valor_efetivado or ordem.valor)
                           and m.data == ordem.data_liquidacao), None)
        if casado is None:
            sem_extrato.append({"ordem_id": ordem.id, "seu_numero": ordem.seu_numero,
                                "valor": ordem.valor_efetivado or ordem.valor,
                                "data": ordem.data_liquidacao})
            continue
        usados.add(casado.id)
        if ordem.estado != CONCILIADA:
            ordem.estado = CONCILIADA
            ordem.movimento_id = casado.id
            _evento(db, ordem, CONCILIADA, f"Conciliada com o movimento {casado.id}")
        casado.conciliado = True
        correspondencias.append({"ordem_id": ordem.id, "movimento_id": casado.id,
                                 "valor": ordem.valor_efetivado or ordem.valor, "status": "CONCILIADA"})
    sem_ordem = [{"movimento_id": m.id, "data": m.data, "valor": m.valor, "historico": m.historico}
                 for m in movimentos if m.id not in usados]
    db.flush()
    return {
        "conta_id": conta_id, "periodo": {"de": de, "ate": ate},
        "ordens_liquidadas": len(ordens), "transacoes_extrato": len(movimentos),
        "conciliadas": len(correspondencias), "correspondencias": correspondencias,
        "ordens_sem_extrato": sem_extrato, "extrato_sem_ordem": sem_ordem,
        "divergencia_valor": q(sum((o.valor_efetivado or o.valor for o in ordens), ZERO)
                               - sum((m.valor for m in movimentos), ZERO)),
    }


def monitor(db: Session, coligada_id: int) -> dict:
    """ERP-0129/0130: ordens por estado, valores e o que precisa de tratativa."""
    ordens = list(db.scalars(select(OrdemBancaria).where(OrdemBancaria.coligada_id == coligada_id)))
    por_estado: dict[str, dict] = {}
    for o in ordens:
        bloco = por_estado.setdefault(o.estado, {"quantidade": 0, "valor": ZERO})
        bloco["quantidade"] += 1
        bloco["valor"] += o.valor
    pendentes = [o for o in ordens if o.estado in (ENVIADA, RECEBIDA_BANCO, ACEITA, RESULTADO_DESCONHECIDO)]
    return {
        "ordens": len(ordens), "por_estado": por_estado,
        "em_transito": len(pendentes),
        "valor_em_transito": q(sum((o.valor for o in pendentes), ZERO)),
        "rejeitadas": [{"ordem_id": o.id, "seu_numero": o.seu_numero, "codigo": o.ocorrencia_codigo,
                        "mensagem": o.ocorrencia_mensagem, "valor": o.valor}
                       for o in ordens if o.estado in (REJEITADA, DEVOLVIDA)],
        "liquidadas_nao_conciliadas": sum(1 for o in ordens if o.estado in (LIQUIDADA, LIQUIDADA_PARCIAL)),
        "lotes_abertos": db.scalar(select(func.count()).select_from(LotePagamento).where(
            LotePagamento.coligada_id == coligada_id,
            LotePagamento.estado.in_((L_PREPARADO, L_AGUARDANDO, L_AUTORIZADO, L_REMESSA_GERADA)))) or 0,
    }


def reprocessar_rejeitada(db: Session, ordem: OrdemBancaria, usuario_id: int,
                          novo_favorecido_id: int | None = None) -> OrdemBancaria:
    """ERP-0130: ordem rejeitada volta para PREPARADA, opcionalmente com outro favorecido corrigido."""
    if ordem.estado not in (REJEITADA, DEVOLVIDA):
        raise RegraNegocio(f"Ordem em {ordem.estado} não é reprocessável")
    if novo_favorecido_id:
        favorecido = db.get(Favorecido, novo_favorecido_id)
        if favorecido is None or favorecido.coligada_id != ordem.coligada_id:
            raise RegraNegocio("Favorecido não encontrado nesta coligada")
        validar_favorecido(db, favorecido, ordem.meio)
        ordem.favorecido_id = favorecido.id
    ordem.estado = PREPARADA
    ordem.lote_id = None  # entra num novo lote
    ordem.sequencial_cnab = None
    ordem.protocolo_banco = None
    _evento(db, ordem, PREPARADA, f"Reprocessamento autorizado após {ordem.ocorrencia_codigo or 'rejeição'}",
            usuario_id=usuario_id)
    db.flush()
    return ordem
