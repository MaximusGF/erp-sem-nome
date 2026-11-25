"""Cadastros e controles do WMS: parâmetros, endereços, lotes, séries, reservas e rastreabilidade.

Funções sem commit (a rota confirma). Regras levantam `RegraNegocio` (HTTP 422).
"""
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import Parceiro, Produto
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero
from app.modules.estoque import nucleo
from app.modules.estoque import service as estoque
from app.modules.estoque.models import LocalEstoque
from app.modules.estoque.models_wms import (
    Endereco, EventoSerie, Lote, NumeroSerie, PlanoInspecao, Posicao, ProdutoWms, Rastreio, Reserva, ReservaItem,
)

evento = nucleo.evento


# ---- apoio ----------------------------------------------------------------------------

def coligada_da_filial(db: Session, filial_id: int) -> int:
    return db.get(Filial, filial_id).coligada_id


def produto_valido(db: Session, produto_id: int, coligada_id: int, rotulo: str = "") -> Produto:
    p = db.get(Produto, produto_id)
    if p is None or not p.ativo or p.coligada_id not in (None, coligada_id):
        raise RegraNegocio(f"{rotulo}produto não encontrado ou inativo")
    if not p.controla_estoque:
        raise RegraNegocio(f"{rotulo}produto {p.codigo} não controla estoque")
    return p


def local_valido(db: Session, local_id: int, filiais: list[int]) -> LocalEstoque:
    local = db.get(LocalEstoque, local_id)
    if local is None or local.filial_id not in filiais:
        raise RegraNegocio("Local de estoque não encontrado nas filiais permitidas")
    if not local.ativo:
        raise RegraNegocio(f"Local {local.codigo} inativo")
    return local


def parceiro_valido(db: Session, parceiro_id: int | None, coligada_id: int, rotulo: str = "Parceiro") -> int | None:
    if parceiro_id is None:
        return None
    p = db.get(Parceiro, parceiro_id)
    if p is None or p.coligada_id not in (None, coligada_id):
        raise RegraNegocio(f"{rotulo} não encontrado")
    return p.id


def endereco_do_local(db: Session, endereco_id: int | None, local_id: int) -> Endereco | None:
    if endereco_id is None:
        return None
    e = db.get(Endereco, endereco_id)
    if e is None or e.local_id != local_id:
        raise RegraNegocio("Endereço não pertence ao local de estoque")
    return e


def contabilizar(db: Session, *, filial_id: int, data: date, historico: str, debito: int | None,
                 credito: int | None, valor: Decimal, origem: str, origem_id: int,
                 centro_custo_debito: int | None = None) -> bool:
    """Lança D/C quando as contas estão configuradas; sem configuração não contabiliza (como os eventos)."""
    from app.modules.contabil import service as contabil
    valor = q(abs(valor))
    if not debito or not credito or valor <= 0:
        return False
    contabil.lancar(db, data=data, historico=historico, filial_id=filial_id, origem=origem, origem_id=origem_id,
                    partidas=[contabil.PartidaDados(debito, "D", valor, centro_custo_id=centro_custo_debito),
                              contabil.PartidaDados(credito, "C", valor)])
    return True


def validar_conta(db: Session, conta_id: int | None, coligada_id: int, rotulo: str) -> int | None:
    from app.modules.contabil import service as contabil
    return contabil.conta_da_coligada(db, conta_id, coligada_id, rotulo)


# ---- parâmetros e controles do produto -------------------------------------------------

def salvar_parametros(db: Session, coligada_id: int, dados):
    p = nucleo.parametros(db, coligada_id)
    for campo, valor in dados.model_dump().items():
        if campo.startswith("conta_"):
            valor = validar_conta(db, valor, coligada_id, campo.replace("conta_", "").replace("_id", ""))
        setattr(p, campo, valor)
    db.flush()
    return p


def salvar_produto_wms(db: Session, coligada_id: int, produto_id: int, dados) -> ProdutoWms:
    produto_valido(db, produto_id, coligada_id)
    if dados.plano_inspecao_id:
        plano = db.get(PlanoInspecao, dados.plano_inspecao_id)
        if plano is None or plano.coligada_id != coligada_id:
            raise RegraNegocio("Plano de inspeção não encontrado")
    if dados.exige_inspecao and not dados.controla_lote:
        raise RegraNegocio("Inspeção de recebimento exige controle por lote (a quarentena bloqueia o lote)")
    if dados.controla_validade and not dados.controla_lote:
        raise RegraNegocio("Controle de validade exige controle por lote")
    c = db.get(ProdutoWms, produto_id)
    if c is None:
        c = ProdutoWms(produto_id=produto_id)
        db.add(c)
    for campo, valor in dados.model_dump().items():
        setattr(c, campo, valor)
    db.flush()
    return c


# ---- endereçamento (ERP-0070) ---------------------------------------------------------

def salvar_endereco(db: Session, filiais: list[int], coligada_id: int, dados, e: Endereco | None = None) -> Endereco:
    local_valido(db, dados.local_id, filiais)
    codigo = "-".join(x.strip().upper() for x in (dados.zona, dados.rua, dados.modulo, dados.nivel, dados.posicao))
    if dados.estrategia_putaway == "FIXO":
        if not dados.produto_fixo_id:
            raise RegraNegocio("Estratégia FIXO exige o produto do endereço")
        produto_valido(db, dados.produto_fixo_id, coligada_id)
    dup = select(Endereco.id).where(Endereco.local_id == dados.local_id, Endereco.codigo == codigo)
    if e is not None:
        dup = dup.where(Endereco.id != e.id)
        if e.local_id != dados.local_id and db.scalar(select(func.count()).select_from(Posicao).where(
                Posicao.endereco_id == e.id, Posicao.quantidade > 0)):
            raise RegraNegocio("Endereço com saldo não pode mudar de local")
    if db.scalar(dup):
        raise RegraNegocio(f"Endereço {codigo} já cadastrado no local")
    if e is None:
        e = Endereco()
        db.add(e)
    for campo, valor in dados.model_dump().items():
        setattr(e, campo, valor.strip().upper() if isinstance(valor, str) and campo in (
            "zona", "rua", "modulo", "nivel", "posicao") else valor)
    e.codigo = codigo
    if dados.estrategia_putaway != "FIXO":
        e.produto_fixo_id = None
    db.flush()
    return e


def bloquear_endereco(db: Session, e: Endereco, bloquear: bool, motivo: str | None) -> Endereco:
    if bloquear and len((motivo or "").strip()) < 3:
        raise RegraNegocio("Informe o motivo do bloqueio do endereço")
    if bloquear == e.bloqueado:
        raise RegraNegocio(f"Endereço já {'bloqueado' if bloquear else 'desbloqueado'}")
    e.bloqueado, e.motivo_bloqueio = bloquear, (motivo if bloquear else None)
    evento(db, "ENDERECO", e.id, "Bloqueado" if bloquear else "Desbloqueado", motivo or "")
    db.flush()
    return e


def excluir_endereco(db: Session, e: Endereco) -> None:
    if db.scalar(select(func.count()).select_from(Posicao).where(Posicao.endereco_id == e.id,
                                                                   Posicao.quantidade > 0)):
        raise RegraNegocio("Endereço com saldo não pode ser excluído: transfira o saldo ou inative")
    if db.scalar(select(func.count()).select_from(Rastreio).where(Rastreio.endereco_id == e.id)):
        raise RegraNegocio("Endereço com histórico de movimentação não pode ser excluído: inative")
    db.delete(e)
    db.flush()


def mover_no_endereco(db: Session, origem: Endereco, dados, usuario_id: int) -> Posicao:
    """Transferência interna: do endereço de origem para outro endereço do mesmo local (ou para fora de endereço)."""
    st = select(Posicao).where(Posicao.endereco_id == origem.id, Posicao.produto_id == dados.produto_id,
                               Posicao.quantidade > 0)
    st = st.where(Posicao.lote_id.is_(None) if dados.lote_id is None else Posicao.lote_id == dados.lote_id)
    p = db.scalar(st.limit(1))
    if p is None or p.quantidade < dados.quantidade:
        raise RegraNegocio("Saldo insuficiente do produto/lote no endereço de origem")
    destino = endereco_do_local(db, dados.endereco_destino_id, origem.local_id)
    # v5 06-04: estoque sob bloqueio só sai pela decisão de quem bloqueou (qualidade/inspeção)
    if origem.bloqueado:
        raise RegraNegocio(f"Endereço {origem.codigo} bloqueado: {origem.motivo_bloqueio or 'sem motivo'} — desbloqueie antes de mover")
    quarentena_destino = destino is not None and destino.tipo == "QUARENTENA"
    motivo_lote = nucleo.lote_bloqueado(db.get(Lote, p.lote_id)) if p.lote_id else None
    if motivo_lote and not quarentena_destino:
        raise RegraNegocio(f"{motivo_lote.capitalize()}: só vai para endereço de quarentena; a liberação é pela inspeção/qualidade")
    if origem.tipo == "QUARENTENA" and not quarentena_destino:
        raise RegraNegocio("Saída da quarentena só pela decisão da inspeção/qualidade (não por transferência interna)")
    if destino is not None:
        if destino.id == origem.id:
            raise RegraNegocio("Endereço de destino igual ao de origem")
        if destino.bloqueado:
            raise RegraNegocio(f"Endereço de destino {destino.codigo} bloqueado")
        nucleo.validar_capacidade(db, destino, dados.produto_id, dados.quantidade)
    novo = nucleo.mover(db, p, dados.quantidade, destino.id if destino else None,
                        ("TRANSF_INTERNA", origem.id, None, f"{origem.codigo} → {destino.codigo if destino else '-'}"))
    evento(db, "ENDERECO", origem.id, "Transferência interna",
           f"{q(dados.quantidade, 4).normalize()} do produto {dados.produto_id} para "
           f"{destino.codigo if destino else 'não endereçado'}", usuario_id=usuario_id)
    return novo


def ocupacao_endereco(db: Session, e: Endereco) -> list[dict]:
    linhas = []
    controles_cache: dict[int, ProdutoWms] = {}
    for p in db.scalars(select(Posicao).where(Posicao.endereco_id == e.id, Posicao.quantidade > 0)):
        produto = db.get(Produto, p.produto_id)
        c = controles_cache.setdefault(p.produto_id, nucleo.controles(db, p.produto_id))
        lote = db.get(Lote, p.lote_id) if p.lote_id else None
        linhas.append({"posicao_id": p.id, "produto_id": p.produto_id, "produto": f"{produto.codigo} - {produto.descricao}",
                       "lote_id": p.lote_id, "lote": lote.numero if lote else None,
                       "validade": lote.data_validade if lote else None, "quantidade": p.quantidade,
                       "volume": q(p.quantidade * (c.volume_unitario or ZERO), 6),
                       "peso": q(p.quantidade * (produto.peso_bruto or ZERO), 4),
                       "bloqueado": bool(nucleo.lote_bloqueado(lote)) or e.bloqueado})
    return linhas


# ---- lotes e rastreabilidade (ERP-0075) -----------------------------------------------

def _validar_datas_lote(db: Session, produto_id: int, fabricacao: date | None, validade: date | None) -> None:
    if fabricacao and validade and validade < fabricacao:
        raise RegraNegocio("Validade anterior à data de fabricação")
    if fabricacao and fabricacao > date.today():
        raise RegraNegocio("Data de fabricação no futuro")
    if nucleo.controles(db, produto_id).controla_validade and not validade:
        raise RegraNegocio("Produto controla validade: informe a data de validade do lote")


def salvar_lote(db: Session, coligada_id: int, dados, lote: Lote | None = None) -> Lote:
    produto_valido(db, dados.produto_id, coligada_id)
    numero = dados.numero.strip().upper()
    _validar_datas_lote(db, dados.produto_id, dados.data_fabricacao, dados.data_validade)
    dup = select(Lote.id).where(Lote.produto_id == dados.produto_id, Lote.numero == numero)
    if lote is not None:
        dup = dup.where(Lote.id != lote.id)
        if lote.produto_id != dados.produto_id and db.scalar(select(func.count()).select_from(Rastreio).where(
                Rastreio.lote_id == lote.id)):
            raise RegraNegocio("Lote com movimentação não pode trocar de produto")
    if db.scalar(dup):
        raise RegraNegocio(f"Lote {numero} já cadastrado para o produto")
    if lote is None:
        lote = Lote(coligada_id=coligada_id, status="LIBERADO")
        db.add(lote)
    lote.produto_id, lote.numero = dados.produto_id, numero
    lote.data_fabricacao, lote.data_validade = dados.data_fabricacao, dados.data_validade
    lote.fornecedor_id = parceiro_valido(db, dados.fornecedor_id, coligada_id, "Fornecedor")
    lote.nf_origem, lote.documento_origem = dados.nf_origem, dados.documento_origem
    lote.controle_qualidade = dados.controle_qualidade
    db.flush()
    return lote


def obter_ou_criar_lote(db: Session, coligada_id: int, produto_id: int, numero: str, *, validade: date | None,
                        fabricacao: date | None = None, fornecedor_id: int | None = None, nf: str | None = None,
                        recebimento_id: int | None = None, documento: str | None = None) -> Lote:
    numero = numero.strip().upper()
    lote = db.scalar(select(Lote).where(Lote.produto_id == produto_id, Lote.numero == numero))
    if lote is not None:
        if validade and lote.data_validade and validade != lote.data_validade:
            raise RegraNegocio(f"Lote {numero} já cadastrado com validade {lote.data_validade:%d/%m/%Y}")
        return lote
    _validar_datas_lote(db, produto_id, fabricacao, validade)
    lote = Lote(coligada_id=coligada_id, produto_id=produto_id, numero=numero, data_fabricacao=fabricacao,
                data_validade=validade, fornecedor_id=fornecedor_id, nf_origem=nf, recebimento_id=recebimento_id,
                documento_origem=(documento or "")[:60] or None, status="LIBERADO")
    db.add(lote)
    db.flush()
    return lote


def situacao_lote(db: Session, lote: Lote, status: str, motivo: str | None, usuario_id: int) -> Lote:
    if lote.status in ("QUARENTENA", "REJEITADO"):
        raise RegraNegocio(f"Lote em {lote.status.lower()}: a liberação é decidida na inspeção de qualidade")
    if status == lote.status:
        raise RegraNegocio(f"Lote já está {status.lower()}")
    if status == "BLOQUEADO" and len((motivo or "").strip()) < 3:
        raise RegraNegocio("Informe o motivo do bloqueio do lote")
    lote.status, lote.motivo_bloqueio = status, (motivo if status == "BLOQUEADO" else None)
    evento(db, "LOTE", lote.id, "Bloqueado" if status == "BLOQUEADO" else "Liberado", motivo or "",
           usuario_id=usuario_id)
    db.flush()
    return lote


def localizacao_lote(db: Session, lote: Lote) -> list[dict]:
    saida = []
    for p in db.scalars(select(Posicao).where(Posicao.lote_id == lote.id, Posicao.quantidade > 0)):
        local = db.get(LocalEstoque, p.local_id)
        e = db.get(Endereco, p.endereco_id) if p.endereco_id else None
        saida.append({"local_id": p.local_id, "local": f"{local.codigo} - {local.descricao}",
                      "endereco": e.codigo if e else None, "quantidade": p.quantidade})
    return saida


def _parceiro_nome(db: Session, parceiro_id: int | None) -> str | None:
    p = db.get(Parceiro, parceiro_id) if parceiro_id else None
    return p.nome if p else None


def rastrear_lote(db: Session, lote: Lote) -> dict:
    """Para trás (origem: fornecedor, NF, recebimento) e para frente (documentos e clientes de destino)."""
    movs = list(db.scalars(select(Rastreio).where(Rastreio.lote_id == lote.id).order_by(Rastreio.id)))
    destinos = {}
    for r in movs:
        if r.sentido == "S" and not r.estornado and r.documento_tipo not in ("TRANSF_INTERNA",):
            chave = (r.documento_tipo, r.documento_id, r.parceiro_id)
            d = destinos.setdefault(chave, {"documento_tipo": r.documento_tipo, "documento_id": r.documento_id,
                                            "documento": r.documento_ref, "parceiro_id": r.parceiro_id,
                                            "parceiro": _parceiro_nome(db, r.parceiro_id), "quantidade": ZERO})
            d["quantidade"] += r.quantidade
    series = [s.numero for s in db.scalars(select(NumeroSerie).where(NumeroSerie.lote_id == lote.id))]
    return {
        "origem": {"fornecedor": _parceiro_nome(db, lote.fornecedor_id), "nf_origem": lote.nf_origem,
                   "recebimento_id": lote.recebimento_id, "documento_origem": lote.documento_origem},
        "movimentos": [{"id": r.id, "data": r.data, "sentido": r.sentido, "quantidade": r.quantidade,
                        "documento_tipo": r.documento_tipo, "documento_id": r.documento_id,
                        "documento": r.documento_ref, "local_id": r.local_id,
                        "endereco": db.get(Endereco, r.endereco_id).codigo if r.endereco_id else None,
                        "parceiro": _parceiro_nome(db, r.parceiro_id), "estornado": r.estornado} for r in movs],
        "destinos": list(destinos.values()), "series": series, "localizacao_atual": localizacao_lote(db, lote),
    }


def rastreio_reverso(db: Session, coligada_id: int, *, parceiro_id: int | None = None,
                     documento_tipo: str | None = None, documento_id: int | None = None,
                     serie: str | None = None) -> list[dict]:
    """Para trás: a partir de um cliente, documento ou série, os lotes envolvidos e a origem de cada um."""
    lotes: dict[int, Decimal] = {}
    if serie:
        for s in db.scalars(select(NumeroSerie).where(NumeroSerie.numero == serie.strip().upper(),
                                                      NumeroSerie.coligada_id == coligada_id)):
            if s.lote_id:
                lotes[s.lote_id] = lotes.get(s.lote_id, ZERO) + 1
    else:
        if parceiro_id is None and documento_tipo is None:
            raise RegraNegocio("Informe o cliente, o documento ou a série para rastrear")
        st = select(Rastreio).where(Rastreio.sentido == "S", Rastreio.lote_id.is_not(None),
                                    Rastreio.estornado.is_(False))
        if parceiro_id is not None:
            st = st.where(Rastreio.parceiro_id == parceiro_id)
        if documento_tipo is not None:
            st = st.where(Rastreio.documento_tipo == documento_tipo)
        if documento_id is not None:
            st = st.where(Rastreio.documento_id == documento_id)
        for r in db.scalars(st):
            lotes[r.lote_id] = lotes.get(r.lote_id, ZERO) + r.quantidade
    saida = []
    for lote_id, qtd in lotes.items():
        lote = db.get(Lote, lote_id)
        if lote is None or lote.coligada_id != coligada_id:
            continue
        produto = db.get(Produto, lote.produto_id)
        saida.append({"lote_id": lote.id, "lote": lote.numero, "produto": f"{produto.codigo} - {produto.descricao}",
                      "quantidade": qtd, "validade": lote.data_validade,
                      "fornecedor": _parceiro_nome(db, lote.fornecedor_id), "nf_origem": lote.nf_origem,
                      "recebimento_id": lote.recebimento_id, "status": lote.status})
    return saida


# ---- números de série (ERP-0076) ------------------------------------------------------

def _evento_serie(db: Session, s: NumeroSerie, evento_: str, documento: str | None, local_id: int | None = None,
                  usuario_id: int | None = None) -> None:
    db.add(EventoSerie(serie_id=s.id, evento=evento_[:30], documento=(documento or "")[:60] or None,
                       data=datetime.now(), local_id=local_id, usuario_id=usuario_id or db.info.get("usuario_id")))


def normalizar_series(numeros: list[str] | str | None) -> list[str]:
    if numeros is None:
        return []
    if isinstance(numeros, str):
        numeros = numeros.replace(",", "\n").splitlines()
    return [n.strip().upper() for n in numeros if n and n.strip()]


def exigir_series(db: Session, produto: Produto, quantidade: Decimal, series: list[str], rotulo: str) -> None:
    if not nucleo.controles(db, produto.id).controla_serie:
        if series:
            raise RegraNegocio(f"{rotulo}produto {produto.codigo} não controla número de série")
        return
    if quantidade != quantidade.to_integral_value():
        raise RegraNegocio(f"{rotulo}produto com série exige quantidade inteira")
    if len(series) != int(quantidade):
        raise RegraNegocio(f"{rotulo}informe {int(quantidade)} número(s) de série (recebidos {len(series)})")
    if len(set(series)) != len(series):
        raise RegraNegocio(f"{rotulo}número de série repetido na lista")


def registrar_series(db: Session, coligada_id: int, produto_id: int, numeros: list[str], *, lote_id: int | None,
                     fornecedor_id: int | None, nf: str | None, local_id: int | None, endereco_id: int | None,
                     documento: str) -> list[NumeroSerie]:
    criadas = []
    for numero in numeros:
        existente = db.scalar(select(NumeroSerie).where(NumeroSerie.produto_id == produto_id,
                                                        NumeroSerie.numero == numero))
        if existente is not None:
            if existente.situacao in ("EM_ESTOQUE", "BLOQUEADO"):
                raise RegraNegocio(f"Número de série {numero} já está em estoque para o produto")
            existente.situacao, existente.local_id, existente.endereco_id = "EM_ESTOQUE", local_id, endereco_id
            _evento_serie(db, existente, "RETORNO", documento, local_id)
            criadas.append(existente)
            continue
        s = NumeroSerie(coligada_id=coligada_id, produto_id=produto_id, numero=numero, lote_id=lote_id,
                        fornecedor_id=fornecedor_id, nf_compra=nf, situacao="EM_ESTOQUE", local_id=local_id,
                        endereco_id=endereco_id)
        db.add(s)
        db.flush()
        _evento_serie(db, s, "ENTRADA", documento, local_id)
        criadas.append(s)
    return criadas


def baixar_series(db: Session, produto_id: int, numeros: list[str], *, situacao: str, evento_: str, documento: str,
                  cliente_id: int | None = None, local_id: int | None = None,
                  dias_garantia: int = 0) -> list[NumeroSerie]:
    saida = []
    for numero in numeros:
        s = db.scalar(select(NumeroSerie).where(NumeroSerie.produto_id == produto_id, NumeroSerie.numero == numero))
        if s is None:
            raise RegraNegocio(f"Número de série {numero} não cadastrado para o produto")
        if s.situacao != "EM_ESTOQUE":
            raise RegraNegocio(f"Número de série {numero} não está disponível ({s.situacao.lower()})")
        if local_id is not None and s.local_id not in (None, local_id):
            raise RegraNegocio(f"Número de série {numero} está em outro local de estoque")
        s.situacao, s.cliente_id = situacao, cliente_id or s.cliente_id
        if dias_garantia and situacao == "EXPEDIDO":
            s.garantia_inicio = date.today()
            s.garantia_fim = date.today() + timedelta(days=dias_garantia)
        s.endereco_id = None
        _evento_serie(db, s, evento_, documento, local_id)
        saida.append(s)
    return saida


def salvar_serie(db: Session, coligada_id: int, dados, s: NumeroSerie | None = None) -> NumeroSerie:
    produto = produto_valido(db, dados.produto_id, coligada_id)
    if not nucleo.controles(db, produto.id).controla_serie:
        raise RegraNegocio(f"Produto {produto.codigo} não controla número de série")
    numero = dados.numero.strip().upper()
    dup = select(NumeroSerie.id).where(NumeroSerie.produto_id == produto.id, NumeroSerie.numero == numero)
    if s is not None:
        dup = dup.where(NumeroSerie.id != s.id)
    if db.scalar(dup):
        raise RegraNegocio(f"Número de série {numero} já cadastrado para o produto (a série é única)")
    if dados.garantia_inicio and dados.garantia_fim and dados.garantia_fim < dados.garantia_inicio:
        raise RegraNegocio("Fim da garantia anterior ao início")
    if dados.lote_id:
        lote = db.get(Lote, dados.lote_id)
        if lote is None or lote.produto_id != produto.id:
            raise RegraNegocio("Lote vinculado não é do produto")
    novo = s is None
    if novo:
        s = NumeroSerie(coligada_id=coligada_id, situacao="EM_ESTOQUE")
        db.add(s)
    s.produto_id, s.numero, s.lote_id = produto.id, numero, dados.lote_id
    s.fornecedor_id = parceiro_valido(db, dados.fornecedor_id, coligada_id, "Fornecedor")
    s.nf_compra, s.garantia_inicio, s.garantia_fim = dados.nf_compra, dados.garantia_inicio, dados.garantia_fim
    if dados.local_id is not None:
        s.local_id = dados.local_id
    db.flush()
    _evento_serie(db, s, "CADASTRO" if novo else "ALTERACAO", None, s.local_id)
    return s


def situacao_serie(db: Session, s: NumeroSerie, situacao: str, motivo: str, usuario_id: int) -> NumeroSerie:
    transicoes = {"EM_ESTOQUE": {"BLOQUEADO", "BAIXADO"}, "BLOQUEADO": {"EM_ESTOQUE", "BAIXADO"},
                  "EXPEDIDO": {"DEVOLVIDO"}, "CONSUMIDO": {"DEVOLVIDO"}, "DEVOLVIDO": {"EM_ESTOQUE", "BAIXADO"}}
    if situacao not in transicoes.get(s.situacao, set()):
        raise RegraNegocio(f"Série {s.situacao.lower()} não pode passar para {situacao.lower()}")
    s.situacao, s.motivo = situacao, motivo
    _evento_serie(db, s, situacao, motivo, s.local_id, usuario_id)
    db.flush()
    return s


# ---- reservas (ERP-0068) --------------------------------------------------------------

def _disponivel_lote(db: Session, lote_id: int, local_id: int) -> Decimal:
    lote = db.get(Lote, lote_id)
    if nucleo.lote_bloqueado(lote):
        return ZERO
    fisico = sum((p.quantidade for p in db.scalars(select(Posicao).where(
        Posicao.lote_id == lote_id, Posicao.local_id == local_id, Posicao.quantidade > 0))), ZERO)
    reservado = sum((i.saldo for _, i in nucleo.itens_reservados(db, lote.produto_id, local_id)
                     if i.lote_id == lote_id), ZERO)
    return fisico - reservado


def _itens_reserva(db: Session, r: Reserva, itens, coligada_id: int) -> None:
    """Valida o disponível (físico − reservado − bloqueado) e monta os itens; parcial reserva só o que há."""
    usados: dict[tuple, Decimal] = {}
    for n, it in enumerate(itens, start=1):
        produto = produto_valido(db, it.produto_id, coligada_id, f"Item {n}: ")
        lote_id = getattr(it, "lote_id", None)
        estoque.travar_saldo(db, produto.id, r.local_id)  # V10 AUT-025: mesma trava da reserva comercial
        if lote_id is not None:
            lote = db.get(Lote, lote_id)
            if lote is None or lote.produto_id != produto.id:
                raise RegraNegocio(f"Item {n}: lote não é do produto")
            disponivel = _disponivel_lote(db, lote_id, r.local_id)
        else:
            disponivel = estoque.quantidade_disponivel(  # V10 AUT-025: respeita a reserva comercial de terceiros
                db, produto.id, r.local_id, movimentos={r.movimento_id} if r.movimento_id else None,
                clientes={r.parceiro_id} if r.parceiro_id else None)
        chave = (produto.id, lote_id)
        disponivel -= usados.get(chave, ZERO)
        reservar = it.quantidade
        if it.quantidade > disponivel:
            if not r.parcial or disponivel <= 0:
                raise RegraNegocio(f"Item {n}: saldo disponível insuficiente para reservar {produto.codigo} - "
                                   f"{produto.descricao}: disponível {q(max(disponivel, ZERO), 4).normalize()}, "
                                   f"solicitado {q(it.quantidade, 4).normalize()}")
            reservar = disponivel
        usados[chave] = usados.get(chave, ZERO) + reservar
        item_exp = getattr(it, "data_expiracao", None)
        if item_exp and item_exp < date.today():
            raise RegraNegocio(f"Item {n}: data de expiração no passado")
        r.itens.append(ReservaItem(produto_id=produto.id, lote_id=lote_id, quantidade=reservar,
                                   quantidade_solicitada=it.quantidade, quantidade_consumida=ZERO,
                                   data_expiracao=item_exp or r.data_expiracao, status="ATIVA"))


def _cabecalho_reserva(db: Session, r: Reserva, filial: Filial, dados) -> None:
    movimento_id = getattr(dados, "movimento_id", None)
    if movimento_id is not None:
        from app.modules.movimentos.models import Movimento
        mov = db.get(Movimento, movimento_id)
        if mov is None or mov.filial_id != filial.id:
            raise RegraNegocio("Pedido de origem não encontrado na filial")
        if mov.status in ("CANCELADO", "CONCLUIDO", "ENCERRADO", "ATENDIDO"):
            raise RegraNegocio(f"Pedido {mov.status.lower()} não aceita reserva")
    param = nucleo.parametros(db, filial.coligada_id)
    expira = getattr(dados, "data_expiracao", None) or (date.today() + timedelta(days=param.dias_reserva_padrao))
    if expira < date.today():
        raise RegraNegocio("Data de expiração da reserva no passado")
    r.movimento_id, r.documento_ref = movimento_id, getattr(dados, "documento_ref", None)
    r.parceiro_id = parceiro_valido(db, getattr(dados, "parceiro_id", None), filial.coligada_id, "Cliente")
    r.prioridade, r.data_expiracao = getattr(dados, "prioridade", 3), expira
    r.liberacao_automatica = getattr(dados, "liberacao_automatica", True)
    r.parcial = getattr(dados, "parcial", False)


def criar_reserva(db: Session, filial: Filial, dados, usuario_id: int, *, origem_tipo: str | None = None,
                  documento_id: int | None = None) -> Reserva:
    from app.modules.modulos_empresa import service as modulos  # claude-2 — estoque desligado: não há o que reservar
    modulos.exigir(db, filial.id, "ESTOQUE", "reservar produto")  # claude-2
    local = local_valido(db, dados.local_id, [filial.id])
    r = Reserva(filial_id=filial.id, numero=proximo_numero(db, filial.id, "EST-RES"),
                origem_tipo=origem_tipo or dados.origem_tipo, documento_id=documento_id, local_id=local.id,
                status="ATIVA", usuario_id=usuario_id)
    _cabecalho_reserva(db, r, filial, dados)
    _itens_reserva(db, r, dados.itens, filial.coligada_id)
    db.add(r)
    db.flush()
    parcial = any(i.quantidade < i.quantidade_solicitada for i in r.itens)
    evento(db, "RESERVA", r.id, "Criada", f"Reserva {r.numero} ({r.origem_tipo}) até {r.data_expiracao:%d/%m/%Y}"
           + (" — parcial" if parcial else ""), filial_id=filial.id, usuario_id=usuario_id)
    return r


def alterar_reserva(db: Session, r: Reserva, dados, usuario_id: int) -> Reserva:
    if r.status != "ATIVA":
        raise RegraNegocio(f"Reserva {r.status.lower()} não pode ser alterada")
    if any(i.quantidade_consumida > 0 for i in r.itens):
        raise RegraNegocio("Reserva com consumo não pode ser alterada: libere o saldo e crie outra")
    if dados.local_id != r.local_id:
        raise RegraNegocio("O local da reserva não pode ser trocado")
    filial = db.get(Filial, r.filial_id)
    for i in r.itens:  # os itens atuais saem do cálculo do disponível antes de refazer
        i.status = "LIBERADA"
    db.flush()
    _cabecalho_reserva(db, r, filial, dados)
    r.itens.clear()
    db.flush()
    _itens_reserva(db, r, dados.itens, filial.coligada_id)
    db.flush()
    evento(db, "RESERVA", r.id, "Alterada", f"Reserva {r.numero} refeita", filial_id=r.filial_id,
           usuario_id=usuario_id)
    return r


def liberar_reserva(db: Session, r: Reserva, motivo: str, usuario_id: int) -> Reserva:
    if r.status != "ATIVA":
        raise RegraNegocio(f"Reserva {r.status.lower()} não pode ser liberada")
    for i in r.itens:
        if i.status == "ATIVA":
            i.status = "LIBERADA"
    r.status, r.motivo, r.encerrada_em = "LIBERADA", motivo, datetime.now()
    evento(db, "RESERVA", r.id, "Liberada", motivo, filial_id=r.filial_id, usuario_id=usuario_id)
    db.flush()
    return r


def reservas_do_movimento(db: Session, movimento_id: int) -> list[Reserva]:
    return list(db.scalars(select(Reserva).where(Reserva.movimento_id == movimento_id, Reserva.status == "ATIVA")))
