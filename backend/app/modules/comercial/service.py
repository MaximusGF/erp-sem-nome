"""Regras do comercial: estrutura (canais, equipes, carteira), funil (leads, atividades, oportunidades) e preço
(política de descontos com alçada, orçamento interno com versões e simulador de margem).

O funil termina num pedido de venda **real**: oportunidade ganha e orçamento aceito chamam
`movimentos.service.salvar`, que valida cliente, condição, preço, desconto do vendedor e impostos. Funções sem
commit: a rota confirma a transação.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q, so_digitos
from app.modules.cadastros.models import CondicaoPagamento, Parceiro, Produto, Regiao, Vendedor
from app.modules.comercial.models import (
    AlcadaDesconto, Atividade, Canal, Carteira, Equipe, EquipeMembro, Estagio, EventoCrm, Lead, Oportunidade,
    OportunidadeProduto, Orcamento, OrcamentoItem, PoliticaDesconto, Reserva, Simulacao, SimulacaoCenario,
)
from app.modules.core.models import Filial
from app.modules.core.service import proximo_numero_coligada
from app.modules.movimentos import service as movimentos
from app.modules.movimentos.models import Movimento, TabelaPreco, TipoMovimento
from app.modules.movimentos.schemas import ItemIn, MovimentoIn

LEAD_ABERTOS = ("NOVO", "EM_QUALIFICACAO", "QUALIFICADO")
ESTAGIOS_PADRAO = (("Prospecção", 1, 10, "ABERTO"), ("Qualificação", 2, 25, "ABERTO"), ("Proposta", 3, 50, "ABERTO"),
                   ("Negociação", 4, 75, "ABERTO"), ("Ganha", 5, 100, "GANHO"), ("Perdida", 6, 0, "PERDIDO"))
CEM = Decimal(100)


# ---- apoio ------------------------------------------------------------------------------------------------

def clientes_dos_vendedores(vendedor_ids: list[int]):
    """Subconsulta dos clientes na carteira vigente dos vendedores (escopo por registro da segurança)."""
    return select(Carteira.cliente_id).where(Carteira.vendedor_id.in_(vendedor_ids), Carteira.fim.is_(None))


def num(v) -> str:
    """Número para mensagem: sem notação científica nem zeros à direita."""
    return format(Decimal(v).normalize(), "f")


def usuario_id(db: Session) -> int | None:
    return db.info.get("usuario_id")


def evento(db: Session, coligada_id: int, entidade: str, entidade_id: int, acao: str, de: str | None = None,
           para: str | None = None, motivo: str | None = None) -> None:
    db.add(EventoCrm(coligada_id=coligada_id, entidade=entidade, entidade_id=entidade_id, data=datetime.now(),
                  acao=acao, de=de, para=para, usuario_id=usuario_id(db), motivo=motivo))


def eventos(db: Session, entidade: str, entidade_id: int) -> list[dict]:
    return [{"id": e.id, "data": e.data, "acao": e.acao, "de": e.de, "para": e.para, "usuario_id": e.usuario_id,
             "motivo": e.motivo}
            for e in db.scalars(select(EventoCrm).where(EventoCrm.entidade == entidade, EventoCrm.entidade_id == entidade_id)
                                .order_by(EventoCrm.id))]


def cliente(db: Session, cliente_id: int | None, coligada_id: int) -> Parceiro:
    p = db.get(Parceiro, cliente_id) if cliente_id else None
    if p is None or not p.ativo or p.coligada_id not in (None, coligada_id):
        raise RegraNegocio("Cliente não encontrado, inativo ou de outra coligada")
    if not p.eh_cliente:
        raise RegraNegocio(f"{p.nome} não está cadastrado como cliente")
    return p


def produto(db: Session, produto_id: int, coligada_id: int, n: int | None = None) -> Produto:
    p = db.get(Produto, produto_id)
    if p is None or not p.ativo or p.coligada_id not in (None, coligada_id):
        raise RegraNegocio(f"{f'Item {n}: ' if n else ''}produto não encontrado ou inativo")
    if not p.liberado_venda:  # claude-2 — V10 AUT-078: ficha técnica incompleta para o grupo
        raise RegraNegocio(f"{f'Item {n}: ' if n else ''}produto {p.codigo} não liberado para venda: ficha técnica incompleta")
    return p


def vendedor(db: Session, vendedor_id: int | None, coligada_id: int) -> Vendedor | None:
    if not vendedor_id:
        return None
    v = db.get(Vendedor, vendedor_id)
    if v is None or not v.ativo or v.coligada_id not in (None, coligada_id):
        raise RegraNegocio("Vendedor não encontrado, inativo ou de outra coligada")
    return v


def canal(db: Session, canal_id: int | None, coligada_id: int) -> Canal | None:
    if not canal_id:
        return None
    c = db.get(Canal, canal_id)
    if c is None or c.coligada_id != coligada_id or not c.ativo:
        raise RegraNegocio("Canal de venda não encontrado ou inativo")
    return c


def equipe(db: Session, equipe_id: int | None, coligada_id: int) -> Equipe | None:
    if not equipe_id:
        return None
    e = db.get(Equipe, equipe_id)
    if e is None or e.coligada_id != coligada_id or not e.ativo:
        raise RegraNegocio("Equipe de vendas não encontrada ou inativa")
    return e


def tabela(db: Session, tabela_id: int | None) -> TabelaPreco | None:
    if not tabela_id:
        return None
    t = db.get(TabelaPreco, tabela_id)
    if t is None or not t.ativa:
        raise RegraNegocio("Tabela de preço não encontrada ou inativa")
    return t


def condicao(db: Session, condicao_id: int | None) -> CondicaoPagamento | None:
    if not condicao_id:
        return None
    c = db.get(CondicaoPagamento, condicao_id)
    if c is None or not c.ativo:
        raise RegraNegocio("Condição de pagamento não encontrada ou inativa")
    return c


def tipo_pedido_venda(db: Session, tipo_id: int | None = None) -> TipoMovimento:
    """Tipo de movimento do pedido de venda: classe VENDA, sem efeitos e com tipo de destino (a nota)."""
    if tipo_id:
        t = db.get(TipoMovimento, tipo_id)
        if t is None or not t.ativo or t.classe != "VENDA" or not t.tipo_destino_id or t.devolucao:
            raise RegraNegocio("Tipo de movimento informado não é um pedido de venda ativo")
        return t
    t = db.scalars(select(TipoMovimento).where(
        TipoMovimento.classe == "VENDA", TipoMovimento.ativo, TipoMovimento.tipo_destino_id.is_not(None),
        TipoMovimento.devolucao.is_(False)).order_by(TipoMovimento.codigo)).first()
    if t is None:
        raise RegraNegocio("Nenhum tipo de movimento de pedido de venda configurado")
    return t


def preco_tabela(db: Session, p: Produto, tabela_id: int | None, data: date) -> Decimal:
    return movimentos.preco_sugerido(db, tipo_pedido_venda(db), p, tabela_id, data)


# ---- estrutura: canais, equipes e carteira -------------------------------------------------------------------

def salvar_canal(db: Session, coligada_id: int, dados, c: Canal | None = None) -> Canal:
    duplicado = select(Canal.id).where(Canal.coligada_id == coligada_id, Canal.codigo == dados.codigo.upper())
    if c is not None:
        duplicado = duplicado.where(Canal.id != c.id)
    if db.scalar(duplicado):
        raise RegraNegocio(f"Já existe o canal {dados.codigo.upper()}")
    if c is None:
        c = Canal(coligada_id=coligada_id)
        db.add(c)
    c.codigo, c.nome, c.tipo, c.ativo = dados.codigo.upper(), dados.nome, dados.tipo, dados.ativo
    db.flush()
    return c


def salvar_equipe(db: Session, coligada_id: int, dados, e: Equipe | None = None) -> Equipe:
    duplicado = select(Equipe.id).where(Equipe.coligada_id == coligada_id, Equipe.codigo == dados.codigo.upper())
    if e is not None:
        duplicado = duplicado.where(Equipe.id != e.id)
    if db.scalar(duplicado):
        raise RegraNegocio(f"Já existe a equipe {dados.codigo.upper()}")
    canal(db, dados.canal_id, coligada_id)
    if dados.regiao_id and db.get(Regiao, dados.regiao_id) is None:
        raise RegraNegocio("Região não encontrada")
    ids = [m.vendedor_id for m in dados.membros]
    if len(ids) != len(set(ids)):
        raise RegraNegocio("Vendedor repetido na equipe")
    if sum(1 for m in dados.membros if m.papel == "LIDER") > 1:
        raise RegraNegocio("A equipe admite um só líder")
    for m in dados.membros:
        v = vendedor(db, m.vendedor_id, coligada_id)
        outra = db.scalar(select(Equipe).join(EquipeMembro).where(
            EquipeMembro.vendedor_id == v.id, Equipe.ativo, Equipe.coligada_id == coligada_id,
            Equipe.id != (e.id if e else 0)))
        if outra and dados.ativo:
            raise RegraNegocio(f"{v.nome} já está na equipe {outra.codigo}: retire-o de lá antes")
    if e is None:
        e = Equipe(coligada_id=coligada_id)
        db.add(e)
    e.codigo, e.nome, e.canal_id, e.regiao_id = dados.codigo.upper(), dados.nome, dados.canal_id, dados.regiao_id
    e.gerente_id, e.ativo = dados.gerente_id, dados.ativo
    e.membros.clear()
    db.flush()
    e.membros.extend(EquipeMembro(vendedor_id=m.vendedor_id, papel=m.papel) for m in dados.membros)
    db.flush()
    return e


def equipes_do_vendedor(db: Session, vendedor_id: int) -> list[int]:
    return list(db.scalars(select(EquipeMembro.equipe_id).where(EquipeMembro.vendedor_id == vendedor_id)))


def incluir_carteira(db: Session, coligada_id: int, dados) -> Carteira:
    c = cliente(db, dados.cliente_id, coligada_id)
    v = vendedor(db, dados.vendedor_id, coligada_id)
    vigente = db.scalar(select(Carteira).where(Carteira.coligada_id == coligada_id, Carteira.cliente_id == c.id,
                                               Carteira.fim.is_(None)))
    if vigente:
        dono = db.get(Vendedor, vigente.vendedor_id)
        raise RegraNegocio(f"{c.nome} já está na carteira de {dono.nome if dono else vigente.vendedor_id}: "
                           "use a transferência de carteira")
    if dados.inicio > date.today():
        raise RegraNegocio("Início do vínculo não pode ser futuro")
    k = Carteira(coligada_id=coligada_id, vendedor_id=v.id, cliente_id=c.id, inicio=dados.inicio, motivo=dados.motivo)
    db.add(k)
    db.flush()
    evento(db, coligada_id, "CARTEIRA", k.id, "INCLUIR", None, str(v.id), dados.motivo)
    return k


def transferir_carteira(db: Session, k: Carteira, vendedor_id: int, motivo: str) -> Carteira:
    if k.fim is not None:
        raise RegraNegocio("Vínculo já encerrado não pode ser transferido")
    if k.vendedor_id == vendedor_id:
        raise RegraNegocio("O cliente já está na carteira deste vendedor")
    v = vendedor(db, vendedor_id, k.coligada_id)
    k.fim, k.motivo = date.today(), motivo
    nova = Carteira(coligada_id=k.coligada_id, vendedor_id=v.id, cliente_id=k.cliente_id, inicio=date.today(),
                    motivo=f"Transferido do vendedor {k.vendedor_id}: {motivo}"[:255])
    db.add(nova)
    db.flush()
    evento(db, k.coligada_id, "CARTEIRA", nova.id, "TRANSFERIR", str(k.vendedor_id), str(v.id), motivo)
    return nova


def encerrar_carteira(db: Session, k: Carteira, motivo: str) -> Carteira:
    if k.fim is not None:
        raise RegraNegocio("Vínculo já encerrado")
    k.fim, k.motivo = date.today(), motivo
    evento(db, k.coligada_id, "CARTEIRA", k.id, "ENCERRAR", str(k.vendedor_id), None, motivo)
    db.flush()
    return k


# ---- leads e atividades -------------------------------------------------------------------------------------

def _atividades_realizadas(db: Session, entidade: str, entidade_id: int) -> int:
    return db.scalar(select(func.count()).select_from(Atividade).where(
        Atividade.entidade == entidade, Atividade.entidade_id == entidade_id, Atividade.estado == "REALIZADA")) or 0


def pontuar(db: Session, lead: Lead) -> int:
    """Pontuação de 0 a 100: dados de contato, empresa, potencial e contato efetivo."""
    pontos = (15 if lead.email else 0) + (15 if lead.telefone else 0) + (10 if lead.empresa else 0) \
        + (10 if lead.documento else 0) + (10 if lead.interesse else 0) + (20 if lead.valor_estimado > 0 else 0)
    if lead.id and _atividades_realizadas(db, "LEAD", lead.id):
        pontos += 20
    lead.pontuacao = pontos
    return pontos


def salvar_lead(db: Session, coligada_id: int, filial_id: int | None, dados, lead: Lead | None = None) -> Lead:
    if lead is not None and lead.estado not in LEAD_ABERTOS:
        raise RegraNegocio(f"Lead {lead.estado.lower()} não pode ser alterado")
    email = (dados.email or "").strip().lower() or None
    telefone = (dados.telefone or "").strip() or None
    if not (email or telefone):
        raise RegraNegocio("Informe e-mail ou telefone para contato")
    if email and ("@" not in email or "." not in email.split("@")[-1]):
        raise RegraNegocio("E-mail inválido")
    documento = so_digitos(dados.documento) or None
    if documento and len(documento) not in (11, 14):
        raise RegraNegocio("Documento deve ser CPF (11) ou CNPJ (14 dígitos)")
    chaves = [c for c in ((Lead.email, email), (Lead.documento, documento)) if c[1]]
    for coluna, valor in chaves:
        duplicado = select(Lead).where(Lead.coligada_id == coligada_id, Lead.estado.in_(LEAD_ABERTOS), coluna == valor)
        if lead is not None:
            duplicado = duplicado.where(Lead.id != lead.id)
        existente = db.scalars(duplicado).first()
        if existente:
            raise RegraNegocio(f"Já existe o lead {existente.numero} ({existente.nome}) aberto com este "
                               f"{'e-mail' if coluna is Lead.email else 'documento'}")
    canal(db, dados.canal_id, coligada_id)
    vendedor(db, dados.vendedor_id, coligada_id)
    if dados.cliente_id:
        cliente(db, dados.cliente_id, coligada_id)
    if not dados.cliente_id:  # V10-COM-01: sugere o cliente já cadastrado e o vendedor da carteira vigente
        sug = sugerir_cliente(db, coligada_id, email, telefone, documento)
        if sug["cliente"]:
            dados = dados.model_copy(update={"cliente_id": sug["cliente"]["id"]})
            if not dados.vendedor_id and sug["vendedor_carteira"]:
                dados = dados.model_copy(update={"vendedor_id": sug["vendedor_carteira"]["id"]})
    novo = lead is None
    if novo:
        lead = Lead(coligada_id=coligada_id, filial_id=filial_id, estado="NOVO",
                    numero=proximo_numero_coligada(db, coligada_id, "CRM-LEAD"))
        db.add(lead)
    for campo in ("nome", "empresa", "origem", "canal_id", "vendedor_id", "cliente_id", "interesse", "valor_estimado",
                  "moeda", "data_operacao", "observacao"):
        setattr(lead, campo, getattr(dados, campo))
    lead.email, lead.telefone, lead.documento = email, telefone, documento
    db.flush()
    pontuar(db, lead)
    if novo:
        evento(db, coligada_id, "LEAD", lead.id, "CRIAR", None, lead.estado)
    db.flush()
    return lead


def distribuir_lead(db: Session, coligada_id: int) -> int | None:
    """V10 F06: consultor com menos leads abertos (empate: o de menor id) recebe o lead que chegou sem dono."""
    vendedores = list(db.scalars(select(Vendedor).where(Vendedor.ativo.is_(True),
                                                        (Vendedor.coligada_id == coligada_id) | Vendedor.coligada_id.is_(None))
                                 .order_by(Vendedor.id)))
    if not vendedores:
        return None
    carga = dict(db.execute(select(Lead.vendedor_id, func.count()).where(
        Lead.coligada_id == coligada_id, Lead.estado.in_(LEAD_ABERTOS), Lead.vendedor_id.is_not(None))
        .group_by(Lead.vendedor_id)).all())
    return min(vendedores, key=lambda v: (carga.get(v.id, 0), v.id)).id


def sugerir_cliente(db: Session, coligada_id: int, email: str | None = None, telefone: str | None = None,
                    documento: str | None = None) -> dict:
    """V10-COM-01: procura o parceiro já cadastrado por documento, e-mail ou telefone e traz o vendedor da carteira vigente."""
    doc = so_digitos(documento) or None
    mail = (email or "").strip().lower() or None
    tel = so_digitos(telefone) or None
    achado, motivo = None, None
    if doc:
        achado, motivo = db.scalars(select(Parceiro).where(Parceiro.cpf_cnpj == doc)).first(), "documento"
    if achado is None and mail:
        achado, motivo = db.scalars(select(Parceiro).where(func.lower(Parceiro.email) == mail)).first(), "e-mail"
    if achado is None and tel and len(tel) >= 8:
        achado = next((p for p in db.scalars(select(Parceiro).where(Parceiro.telefone.is_not(None)))
                       if so_digitos(p.telefone) == tel), None)
        motivo = "telefone"
    if achado is None:
        return {"cliente": None, "vendedor_carteira": None}
    cart = db.scalars(select(Carteira).where(Carteira.coligada_id == coligada_id, Carteira.cliente_id == achado.id,
                                             Carteira.fim.is_(None))).first()
    vend = db.get(Vendedor, cart.vendedor_id) if cart else None
    return {"cliente": {"id": achado.id, "nome": achado.nome, "encontrado_por": motivo},
            "vendedor_carteira": {"id": vend.id, "nome": vend.nome} if vend else None}


def contato_bloqueado_por_optout(db: Session, coligada_id: int, lead: Lead) -> bool:
    """V10-COM-01: titular que revogou o consentimento (LGPD) não recebe atividade de contato."""
    from app.modules.lgpd.models import Consentimento
    chaves = {c.lower() for c in (lead.email, lead.documento, lead.telefone) if c}
    if not chaves:
        return False
    revogados = db.scalars(select(Consentimento).where(Consentimento.coligada_id == coligada_id,
                                                       Consentimento.estado == "REVOGADO")).all()
    return any(c.titular_identificado.strip().lower() in chaves for c in revogados)


def avisos_do_lead(db: Session, lead: Lead) -> list[str]:
    """Avisos não bloqueantes: vendedor do lead diferente do dono da carteira do cliente."""
    avisos = []
    if lead.cliente_id and lead.vendedor_id:
        cart = db.scalars(select(Carteira).where(Carteira.coligada_id == lead.coligada_id,
                                                 Carteira.cliente_id == lead.cliente_id, Carteira.fim.is_(None))).first()
        if cart and cart.vendedor_id != lead.vendedor_id:
            avisos.append("O vendedor do lead não é o da carteira deste cliente: confirme a atribuição")
    return avisos


def registrar_atividade(db: Session, coligada_id: int, entidade: str, entidade_id: int, dados) -> Atividade:
    if dados.data_realizada and not (dados.resultado or "").strip():
        raise RegraNegocio("Atividade realizada exige o resultado do contato")
    if dados.data_realizada and dados.data_realizada > date.today():
        raise RegraNegocio("Data de realização não pode ser futura")
    ini, fim = getattr(dados, "hora_inicio", None), getattr(dados, "hora_fim", None)
    justif = (getattr(dados, "justificativa_sobreposicao", None) or "").strip()
    if (ini is None) != (fim is None) or (ini and fim <= ini):
        raise RegraNegocio("Informe início e fim do horário (fim depois do início)")
    if entidade == "LEAD" and dados.tipo in ("LIGACAO", "EMAIL", "WHATSAPP") and contato_bloqueado_por_optout(
            db, coligada_id, db.get(Lead, entidade_id)):
        raise RegraNegocio("O titular revogou o consentimento (LGPD): contato por este canal está bloqueado")
    dono = usuario_id(db)
    if ini and not dados.data_realizada and dono:
        choque = db.scalars(select(Atividade).where(
            Atividade.usuario_id == dono, Atividade.data_prevista == dados.data_prevista, Atividade.estado == "PENDENTE",
            Atividade.hora_inicio.is_not(None), Atividade.hora_inicio < fim, Atividade.hora_fim > ini)).first()
        if choque and len(justif) < 10:  # v5 13-01: sobreposição só como exceção registrada
            raise RegraNegocio(f"Horário sobreposto a '{choque.assunto}' ({choque.hora_inicio}–{choque.hora_fim}): "
                               "justifique a exceção (10+ caracteres) ou escolha outro horário")
    a = Atividade(coligada_id=coligada_id, entidade=entidade, entidade_id=entidade_id, tipo=dados.tipo,
                  assunto=dados.assunto, data_prevista=dados.data_prevista, data_realizada=dados.data_realizada,
                  resultado=dados.resultado, estado="REALIZADA" if dados.data_realizada else "PENDENTE",
                  usuario_id=dono, hora_inicio=ini, hora_fim=fim, justificativa_sobreposicao=justif or None)
    db.add(a)
    db.flush()
    if entidade == "LEAD":
        lead = db.get(Lead, entidade_id)
        if lead.estado == "NOVO":
            lead.estado = "EM_QUALIFICACAO"
            evento(db, coligada_id, "LEAD", lead.id, "CONTATO", "NOVO", lead.estado, dados.assunto)
        pontuar(db, lead)
    db.flush()
    return a


def concluir_atividade(db: Session, a: Atividade, dados) -> Atividade:
    if a.estado != "PENDENTE":
        raise RegraNegocio(f"Atividade {a.estado.lower()} não pode ser concluída")
    if dados.data_realizada > date.today():
        raise RegraNegocio("Data de realização não pode ser futura")
    a.estado, a.data_realizada, a.resultado = "REALIZADA", dados.data_realizada, dados.resultado
    db.flush()
    if a.entidade == "LEAD":
        pontuar(db, db.get(Lead, a.entidade_id))
    return a


def atividades(db: Session, entidade: str, entidade_id: int) -> list[Atividade]:
    return list(db.scalars(select(Atividade).where(Atividade.entidade == entidade, Atividade.entidade_id == entidade_id)
                           .order_by(Atividade.data_prevista, Atividade.id)))


def visita_ao_arquiteto(db: Session, coligada_id: int, parceiro_id: int, dados) -> Atividade:
    """V10-COM-05: visita ao arquiteto; a mesma visita no mesmo dia é recusada."""
    cliente(db, parceiro_id, coligada_id)
    dup = db.scalars(select(Atividade).where(
        Atividade.coligada_id == coligada_id, Atividade.entidade == "PARCEIRO", Atividade.entidade_id == parceiro_id,
        Atividade.tipo == "VISITA", Atividade.data_prevista == dados.data_prevista,
        Atividade.estado != "CANCELADA")).first()
    if dup:
        raise RegraNegocio(f"Já existe uma visita a este arquiteto em {dados.data_prevista:%d/%m/%Y} ({dup.assunto})")
    return registrar_atividade(db, coligada_id, "PARCEIRO", parceiro_id, dados)


def ficha_arquiteto(db: Session, coligada_id: int, parceiro_id: int, ver_preferencias: bool) -> dict:
    from app.modules.comercial.models import FichaArquiteto
    from app.modules.formalizacao.models import DossieProjeto
    p = cliente(db, parceiro_id, coligada_id)
    f = db.scalars(select(FichaArquiteto).where(FichaArquiteto.coligada_id == coligada_id,
                                                FichaArquiteto.parceiro_id == parceiro_id)).first()
    obras = [{"id": d.id, "codigo": d.codigo, "nome_projeto": d.nome_projeto}
             for d in db.scalars(select(DossieProjeto).where(DossieProjeto.arquiteto_id == parceiro_id)
                                 .order_by(DossieProjeto.id.desc()))]
    avisos = []
    if f and f.proximo_contato and f.proximo_contato < date.today():
        avisos.append(f"Próximo contato vencido em {f.proximo_contato:%d/%m/%Y}")
    return {"parceiro_id": p.id, "nome": p.nome, "obras": obras,
            "visitas": [{"id": a.id, "assunto": a.assunto, "data_prevista": a.data_prevista, "estado": a.estado,
                         "resultado": a.resultado} for a in atividades(db, "PARCEIRO", parceiro_id)],
            "proximo_contato": f.proximo_contato if f else None, "autoriza_dados": f.autoriza_dados if f else False,
            "preferencias": (f.preferencias if f and ver_preferencias else None),
            "preferencias_ocultas": bool(f and f.preferencias and not ver_preferencias), "avisos": avisos}


def salvar_ficha_arquiteto(db: Session, coligada_id: int, parceiro_id: int, dados) -> None:
    from app.modules.comercial.models import FichaArquiteto
    cliente(db, parceiro_id, coligada_id)
    if dados.preferencias and not dados.autoriza_dados:
        raise RegraNegocio("Guardar preferências do parceiro exige a autorização dele (autoriza_dados)")
    if dados.proximo_contato and dados.proximo_contato < date.today():
        raise RegraNegocio("O próximo contato não pode ser no passado")
    f = db.scalars(select(FichaArquiteto).where(FichaArquiteto.coligada_id == coligada_id,
                                                FichaArquiteto.parceiro_id == parceiro_id)).first()
    if f is None:
        f = FichaArquiteto(coligada_id=coligada_id, parceiro_id=parceiro_id)
        db.add(f)
    f.preferencias, f.proximo_contato, f.autoriza_dados = dados.preferencias, dados.proximo_contato, dados.autoriza_dados
    db.flush()


def qualificar(db: Session, lead: Lead) -> Lead:
    if lead.estado not in ("NOVO", "EM_QUALIFICACAO"):
        raise RegraNegocio(f"Lead {lead.estado.lower()} não pode ser qualificado")
    if not _atividades_realizadas(db, "LEAD", lead.id):
        raise RegraNegocio("Registre ao menos um contato realizado antes de qualificar o lead")
    if not lead.interesse and not lead.valor_estimado:
        raise RegraNegocio("Informe o interesse ou o valor estimado para qualificar o lead")
    anterior, lead.estado = lead.estado, "QUALIFICADO"
    pontuar(db, lead)
    evento(db, lead.coligada_id, "LEAD", lead.id, "QUALIFICAR", anterior, lead.estado)
    db.flush()
    return lead


def desqualificar(db: Session, lead: Lead, motivo: str) -> Lead:
    if lead.estado not in LEAD_ABERTOS:
        raise RegraNegocio(f"Lead {lead.estado.lower()} não pode ser desqualificado")
    anterior, lead.estado, lead.motivo = lead.estado, "DESQUALIFICADO", motivo
    evento(db, lead.coligada_id, "LEAD", lead.id, "DESQUALIFICAR", anterior, lead.estado, motivo)
    db.flush()
    return lead


def converter_lead(db: Session, lead: Lead, filial: Filial, dados) -> Oportunidade:
    if lead.estado != "QUALIFICADO":
        raise RegraNegocio(f"Só lead qualificado vira oportunidade (situação atual: {lead.estado})")
    cliente_id = dados.cliente_id or lead.cliente_id
    if not cliente_id:
        raise RegraNegocio("Informe o cliente (cadastro em Clientes e fornecedores) para converter o lead")
    cliente(db, cliente_id, lead.coligada_id)
    from app.modules.comercial.schemas import OportunidadeIn
    titulo = dados.titulo or f"{lead.empresa or lead.nome} — {lead.interesse or 'oportunidade'}"
    op = salvar_oportunidade(db, lead.coligada_id, filial, OportunidadeIn(
        titulo=titulo[:150], cliente_id=cliente_id, vendedor_id=lead.vendedor_id, canal_id=lead.canal_id,
        valor_estimado=lead.valor_estimado, moeda=lead.moeda, data_fechamento_prevista=dados.data_fechamento_prevista,
        observacao=f"Convertida do lead {lead.numero}"))
    op.lead_id = lead.id
    anterior = lead.estado
    lead.cliente_id, lead.oportunidade_id, lead.estado, lead.convertido_em = cliente_id, op.id, "CONVERTIDO", datetime.now()
    evento(db, lead.coligada_id, "LEAD", lead.id, "CONVERTER", anterior, lead.estado, f"Oportunidade {op.numero}")
    db.flush()
    return op


# ---- estágios e oportunidades ---------------------------------------------------------------------------------

def estagios(db: Session, coligada_id: int, todos: bool = False) -> list[Estagio]:
    """Estágios do kanban. A coligada sem configuração recebe o funil padrão na primeira consulta."""
    if not db.scalar(select(func.count()).select_from(Estagio).where(Estagio.coligada_id == coligada_id)):
        for nome, ordem, prob, tipo in ESTAGIOS_PADRAO:
            db.add(Estagio(coligada_id=coligada_id, nome=nome, ordem=ordem, probabilidade=Decimal(prob), tipo=tipo))
        db.flush()
    stmt = select(Estagio).where(Estagio.coligada_id == coligada_id).order_by(Estagio.ordem, Estagio.id)
    if not todos:
        stmt = stmt.where(Estagio.ativo)
    return list(db.scalars(stmt))


def estagio_do_tipo(db: Session, coligada_id: int, tipo: str) -> Estagio:
    e = next((e for e in estagios(db, coligada_id) if e.tipo == tipo), None)
    if e is None:
        raise RegraNegocio(f"Configure um estágio ativo do tipo {tipo}")
    return e


def salvar_estagio(db: Session, coligada_id: int, dados, e: Estagio | None = None) -> Estagio:
    estagios(db, coligada_id)
    duplicado = select(Estagio.id).where(Estagio.coligada_id == coligada_id, Estagio.nome == dados.nome)
    if e is not None:
        duplicado = duplicado.where(Estagio.id != e.id)
    if db.scalar(duplicado):
        raise RegraNegocio(f"Já existe o estágio {dados.nome}")
    if e is not None and (e.tipo != dados.tipo or not dados.ativo):
        em_uso = db.scalar(select(func.count()).select_from(Oportunidade).where(
            Oportunidade.estagio_id == e.id, Oportunidade.estado == "ABERTA"))
        if em_uso:
            raise RegraNegocio(f"Estágio com {em_uso} oportunidade(s) aberta(s) não muda de tipo nem é inativado")
    if dados.tipo == "GANHO" and dados.probabilidade != CEM or dados.tipo == "PERDIDO" and dados.probabilidade != 0:
        raise RegraNegocio("Estágio de ganho tem probabilidade 100% e o de perda, 0%")
    if e is None:
        e = Estagio(coligada_id=coligada_id)
        db.add(e)
    for campo in ("nome", "ordem", "probabilidade", "tipo", "ativo"):
        setattr(e, campo, getattr(dados, campo))
    db.flush()
    return e


def _montar_produtos(db: Session, op: Oportunidade, coligada_id: int, produtos: list) -> None:
    op.produtos.clear()
    db.flush()
    hoje = date.today()
    for n, d in enumerate(produtos, start=1):
        p = produto(db, d.produto_id, coligada_id, n)
        preco = d.preco_unitario if d.preco_unitario is not None else preco_tabela(db, p, op.tabela_preco_id, hoje)
        if preco <= 0:
            raise RegraNegocio(f"Item {n}: {p.codigo} sem preço")
        total = q(d.quantidade * preco * (CEM - d.desconto_percentual) / CEM)
        op.produtos.append(OportunidadeProduto(produto_id=p.id, quantidade=d.quantidade, preco_unitario=preco,
                                               desconto_percentual=d.desconto_percentual, valor_total=total))
    if op.produtos:
        op.valor_estimado = q(sum((p.valor_total for p in op.produtos), ZERO))


def salvar_oportunidade(db: Session, coligada_id: int, filial: Filial, dados, op: Oportunidade | None = None
                        ) -> Oportunidade:
    if op is not None and op.estado != "ABERTA":
        raise RegraNegocio(f"Oportunidade {op.estado.lower()} não pode ser alterada")
    cliente(db, dados.cliente_id, coligada_id)
    vendedor(db, dados.vendedor_id, coligada_id)
    canal(db, dados.canal_id, coligada_id)
    equipe(db, dados.equipe_id, coligada_id)
    tabela(db, dados.tabela_preco_id)
    lista = estagios(db, coligada_id)
    if dados.estagio_id:
        estagio = next((e for e in lista if e.id == dados.estagio_id), None)
        if estagio is None or estagio.tipo != "ABERTO":
            raise RegraNegocio("Estágio inválido: oportunidade nova ou em edição fica num estágio de trabalho")
    elif op is not None:
        estagio = db.get(Estagio, op.estagio_id)
    else:
        estagio = next((e for e in lista if e.tipo == "ABERTO"), None)
        if estagio is None:
            raise RegraNegocio("Configure ao menos um estágio de trabalho (tipo ABERTO)")
    if dados.data_fechamento_prevista and dados.data_fechamento_prevista < date.today() and op is None:
        raise RegraNegocio("Previsão de fechamento não pode estar no passado")
    novo = op is None
    if novo:
        op = Oportunidade(coligada_id=coligada_id, filial_id=filial.id, estado="ABERTA",
                          numero=proximo_numero_coligada(db, coligada_id, "CRM-OPO"))
        db.add(op)
    for campo in ("titulo", "cliente_id", "vendedor_id", "equipe_id", "canal_id", "valor_estimado",
                  "data_fechamento_prevista", "tabela_preco_id", "moeda", "concorrente", "observacao"):
        setattr(op, campo, getattr(dados, campo))
    if op.estagio_id != estagio.id:
        op.estagio_id, op.probabilidade = estagio.id, estagio.probabilidade
    db.flush()
    _montar_produtos(db, op, coligada_id, dados.produtos)
    if novo:
        evento(db, coligada_id, "OPORTUNIDADE", op.id, "CRIAR", None, estagio.nome)
    db.flush()
    return op


def mover(db: Session, op: Oportunidade, estagio_id: int) -> Oportunidade:
    if op.estado != "ABERTA":
        raise RegraNegocio(f"Oportunidade {op.estado.lower()} não muda de estágio")
    destino = db.get(Estagio, estagio_id)
    if destino is None or destino.coligada_id != op.coligada_id or not destino.ativo:
        raise RegraNegocio("Estágio não encontrado")
    if destino.tipo != "ABERTO":
        raise RegraNegocio("Para encerrar use 'ganhar' (gera o pedido de venda) ou 'perder' (exige motivo)")
    origem = db.get(Estagio, op.estagio_id)
    if destino.id == origem.id:
        raise RegraNegocio("A oportunidade já está neste estágio")
    op.estagio_id, op.probabilidade = destino.id, destino.probabilidade
    evento(db, op.coligada_id, "OPORTUNIDADE", op.id, "MOVER", origem.nome, destino.nome)
    db.flush()
    return op


def ganhar(db: Session, op: Oportunidade, dados) -> Movimento:
    """Ganho = pedido de venda real, criado pelo motor de movimentos com os produtos da oportunidade."""
    if op.estado != "ABERTA":
        raise RegraNegocio(f"Oportunidade {op.estado.lower()} não pode ser ganha")
    if not op.produtos:
        raise RegraNegocio("Inclua os produtos da oportunidade antes de ganhá-la: o pedido de venda nasce deles")
    tipo = tipo_pedido_venda(db, dados.tipo_movimento_id)
    filial = db.get(Filial, op.filial_id)
    pedido = movimentos.salvar(db, filial, MovimentoIn(
        tipo_id=tipo.id, parceiro_id=op.cliente_id, vendedor_id=op.vendedor_id,
        condicao_pagamento_id=dados.condicao_pagamento_id, tabela_preco_id=op.tabela_preco_id, local_id=dados.local_id,
        observacao=f"Oportunidade {op.numero} — {op.titulo}"[:2000],
        itens=[ItemIn(produto_id=p.produto_id, quantidade=p.quantidade, preco_unitario=p.preco_unitario,
                      desconto_percentual=p.desconto_percentual) for p in op.produtos]))
    _fechar_ganha(db, op, pedido)
    return pedido


def _fechar_ganha(db: Session, op: Oportunidade, pedido: Movimento) -> None:
    anterior = db.get(Estagio, op.estagio_id)
    ganho = estagio_do_tipo(db, op.coligada_id, "GANHO")
    op.movimento_id, op.estado, op.estagio_id, op.probabilidade = pedido.id, "GANHA", ganho.id, CEM
    op.fechada_em = datetime.now()
    evento(db, op.coligada_id, "OPORTUNIDADE", op.id, "GANHAR", anterior.nome if anterior else None, ganho.nome,
           f"Pedido de venda {pedido.numero} (id {pedido.id})")
    db.flush()


def perder(db: Session, op: Oportunidade, motivo: str, concorrente: str | None) -> Oportunidade:
    if op.estado != "ABERTA":
        raise RegraNegocio(f"Oportunidade {op.estado.lower()} não pode ser perdida")
    anterior = db.get(Estagio, op.estagio_id)
    perdido = estagio_do_tipo(db, op.coligada_id, "PERDIDO")
    op.estado, op.estagio_id, op.probabilidade, op.motivo_perda = "PERDIDA", perdido.id, ZERO, motivo
    op.concorrente = concorrente or op.concorrente
    op.fechada_em = datetime.now()
    evento(db, op.coligada_id, "OPORTUNIDADE", op.id, "PERDER", anterior.nome, perdido.nome, motivo)
    db.flush()
    return op


def kanban(db: Session, coligada_id: int, filiais: list[int], vendedor_id: int | None = None) -> dict:
    lista = estagios(db, coligada_id)
    stmt = select(Oportunidade).where(Oportunidade.coligada_id == coligada_id, Oportunidade.filial_id.in_(filiais))
    if vendedor_id:
        stmt = stmt.where(Oportunidade.vendedor_id == vendedor_id)
    ops = list(db.scalars(stmt.order_by(Oportunidade.data_fechamento_prevista, Oportunidade.id)))
    clientes = {p.id: p.nome for p in db.scalars(select(Parceiro).where(Parceiro.id.in_({o.cliente_id for o in ops})))}
    colunas = []
    for e in lista:
        cards = [{"id": o.id, "numero": o.numero, "titulo": o.titulo, "cliente": clientes.get(o.cliente_id),
                  "valor_estimado": o.valor_estimado, "probabilidade": o.probabilidade, "estado": o.estado,
                  "data_fechamento_prevista": o.data_fechamento_prevista, "vendedor_id": o.vendedor_id,
                  "atrasada": bool(o.estado == "ABERTA" and o.data_fechamento_prevista
                                   and o.data_fechamento_prevista < date.today())}
                 for o in ops if o.estagio_id == e.id]
        total = sum((c["valor_estimado"] for c in cards), ZERO)
        colunas.append({"id": e.id, "nome": e.nome, "tipo": e.tipo, "probabilidade": e.probabilidade,
                        "quantidade": len(cards), "valor": q(total), "ponderado": q(total * e.probabilidade / CEM),
                        "cards": cards})
    abertas = [o for o in ops if o.estado == "ABERTA"]
    return {"colunas": colunas,
            "pipeline": q(sum((o.valor_estimado for o in abertas), ZERO)),
            "ponderado": q(sum((o.valor_estimado * o.probabilidade / CEM for o in abertas), ZERO))}


# ---- política de descontos e alçadas --------------------------------------------------------------------------

def salvar_politica(db: Session, coligada_id: int, dados, p: PoliticaDesconto | None = None) -> PoliticaDesconto:
    if dados.produto_id:
        produto(db, dados.produto_id, coligada_id)
    canal(db, dados.canal_id, coligada_id)
    if p is None:
        p = PoliticaDesconto(coligada_id=coligada_id)
        db.add(p)
    for campo in ("nome", "escopo", "produto_id", "grupo_estoque_id", "canal_id", "desconto_livre", "desconto_maximo",
                  "margem_minima", "vigencia_inicio", "vigencia_fim", "ativo"):
        setattr(p, campo, getattr(dados, campo))
    alvo = {"GERAL": (None, None, None), "PRODUTO": (p.produto_id, None, None),
            "GRUPO": (None, p.grupo_estoque_id, None), "CANAL": (None, None, p.canal_id)}[p.escopo]
    p.produto_id, p.grupo_estoque_id, p.canal_id = alvo
    db.flush()
    conflito = select(PoliticaDesconto.id).where(
        PoliticaDesconto.coligada_id == coligada_id, PoliticaDesconto.ativo, PoliticaDesconto.id != p.id,
        PoliticaDesconto.escopo == p.escopo, PoliticaDesconto.produto_id.is_(None) if p.produto_id is None
        else PoliticaDesconto.produto_id == p.produto_id,
        PoliticaDesconto.grupo_estoque_id.is_(None) if p.grupo_estoque_id is None
        else PoliticaDesconto.grupo_estoque_id == p.grupo_estoque_id,
        PoliticaDesconto.canal_id.is_(None) if p.canal_id is None else PoliticaDesconto.canal_id == p.canal_id)
    for outra in db.scalars(select(PoliticaDesconto).where(PoliticaDesconto.id.in_(conflito))):
        if _sobrepoe(outra, p) and p.ativo:
            raise RegraNegocio(f"Já existe a política ativa '{outra.nome}' para o mesmo alvo e período")
    return p


def _sobrepoe(a: PoliticaDesconto, b: PoliticaDesconto) -> bool:
    ini_a, fim_a = a.vigencia_inicio or date.min, a.vigencia_fim or date.max
    ini_b, fim_b = b.vigencia_inicio or date.min, b.vigencia_fim or date.max
    return ini_a <= fim_b and ini_b <= fim_a


def alcadas(db: Session, coligada_id: int) -> list[AlcadaDesconto]:
    return list(db.scalars(select(AlcadaDesconto).where(AlcadaDesconto.coligada_id == coligada_id,
                                                        AlcadaDesconto.ativo).order_by(AlcadaDesconto.nivel)))


def salvar_alcada(db: Session, coligada_id: int, dados, a: AlcadaDesconto | None = None) -> AlcadaDesconto:
    duplicado = select(AlcadaDesconto.id).where(AlcadaDesconto.coligada_id == coligada_id,
                                                AlcadaDesconto.nivel == dados.nivel)
    if a is not None:
        duplicado = duplicado.where(AlcadaDesconto.id != a.id)
    if db.scalar(duplicado):
        raise RegraNegocio(f"Já existe a alçada de nível {dados.nivel}")
    for outra in alcadas(db, coligada_id):
        if a is not None and outra.id == a.id:
            continue
        if (outra.nivel < dados.nivel and outra.ate_percentual >= dados.ate_percentual) or \
                (outra.nivel > dados.nivel and outra.ate_percentual <= dados.ate_percentual):
            raise RegraNegocio("O limite de desconto deve crescer com o nível da alçada")
    if a is None:
        a = AlcadaDesconto(coligada_id=coligada_id)
        db.add(a)
    for campo in ("nivel", "descricao", "ate_percentual", "aprovador_id", "ativo"):
        setattr(a, campo, getattr(dados, campo))
    db.flush()
    return a


def politica_aplicavel(db: Session, coligada_id: int, p: Produto, canal_id: int | None, data: date
                       ) -> PoliticaDesconto | None:
    """Prioridade: produto > grupo de estoque > canal > geral, entre as políticas ativas e vigentes."""
    candidatas = [x for x in db.scalars(select(PoliticaDesconto).where(
        PoliticaDesconto.coligada_id == coligada_id, PoliticaDesconto.ativo))
        if (x.vigencia_inicio or date.min) <= data <= (x.vigencia_fim or date.max)]
    for escopo, casa in (("PRODUTO", lambda x: x.produto_id == p.id),
                         ("GRUPO", lambda x: p.grupo_id and x.grupo_estoque_id == p.grupo_id),
                         ("CANAL", lambda x: canal_id and x.canal_id == canal_id),
                         ("GERAL", lambda x: True)):
        achada = next((x for x in candidatas if x.escopo == escopo and casa(x)), None)
        if achada:
            return achada
    return None


def avaliar_desconto(db: Session, coligada_id: int, p: Produto, desconto: Decimal,
                     margem_percentual: Decimal | None = None, canal_id: int | None = None,
                     vend: Vendedor | None = None, data: date | None = None) -> dict:
    """LIVRE: dentro do desconto livre. ALCADA: precisa de aprovação do nível indicado. BLOQUEADO: acima do máximo."""
    data = data or date.today()
    pol = politica_aplicavel(db, coligada_id, p, canal_id, data)
    if pol:
        livre = min(pol.desconto_livre, vend.desconto_maximo) if vend else pol.desconto_livre
        maximo = pol.desconto_maximo
    else:
        livre = vend.desconto_maximo if vend else CEM
        maximo = CEM
    saida = {"politica_id": pol.id if pol else None, "politica": pol.nome if pol else None, "desconto_livre": livre,
             "desconto_maximo": maximo, "margem_minima": pol.margem_minima if pol else None, "nivel": 0,
             "situacao": "LIVRE", "motivo": None}
    if desconto > maximo:
        return {**saida, "situacao": "BLOQUEADO",
                "motivo": f"Desconto de {desconto}% em {p.codigo} acima do máximo da política ({maximo}%)"}
    niveis = alcadas(db, coligada_id)
    motivos = []
    nivel = 0
    if desconto > livre:
        cobre = next((a for a in niveis if a.ate_percentual >= desconto), None)
        if niveis and cobre is None:
            return {**saida, "situacao": "BLOQUEADO",
                    "motivo": f"Nenhuma alçada cobre desconto de {desconto}% em {p.codigo}"}
        nivel = cobre.nivel if cobre else 1
        motivos.append(f"desconto de {desconto}% acima do livre ({livre}%)")
    if pol and pol.margem_minima is not None and margem_percentual is not None and margem_percentual < pol.margem_minima:
        nivel = max(nivel, niveis[-1].nivel if niveis else 1)
        motivos.append(f"margem de {q(margem_percentual)}% abaixo da mínima ({pol.margem_minima}%)")
    if nivel:
        return {**saida, "situacao": "ALCADA", "nivel": nivel, "motivo": f"{p.codigo}: " + "; ".join(motivos)}
    return saida


def pode_aprovar(db: Session, coligada_id: int, usuario, nivel: int) -> bool:
    if usuario.admin:
        return True
    niveis = alcadas(db, coligada_id)
    if not niveis:
        return True  # sem alçadas configuradas, basta a permissão de aprovar
    return any(a.nivel >= nivel and a.aprovador_id == usuario.id for a in niveis)


# ---- orçamento interno com versões ----------------------------------------------------------------------------

def _configuracao_fechada(db: Session, configuracao_id: int, coligada_id: int, n: int):
    from app.modules.inteligencia.models import ConfiguracaoProduto
    c = db.get(ConfiguracaoProduto, configuracao_id)
    if c is None or c.coligada_id != coligada_id:
        raise RegraNegocio(f"Item {n}: configuração não encontrada")
    if c.estado != "FECHADA" or not c.hash_snapshot:
        raise RegraNegocio(f"Item {n}: feche a configuração (snapshot) antes de levá-la ao orçamento")
    if not c.preco or not c.produto_base_id:
        raise RegraNegocio(f"Item {n}: a configuração não tem preço ou modelo base")
    return c


def levar_configuracao(db: Session, o: Orcamento, configuracao_id: int) -> Orcamento:
    """V10-COM-02: a configuração fechada vira item do orçamento (preço e hash congelados), sem redigitação."""
    from app.modules.comercial.schemas import ItemOrcamentoIn
    if o.estado != "RASCUNHO":
        raise RegraNegocio(f"Orçamento {o.estado.lower()} não pode ser alterado: gere uma nova versão")
    if any(i.configuracao_id == configuracao_id for i in o.itens):
        raise RegraNegocio("Esta configuração já está no orçamento")
    _configuracao_fechada(db, configuracao_id, o.coligada_id, len(o.itens) + 1)
    itens = [ItemOrcamentoIn(produto_id=i.produto_id, quantidade=i.quantidade, desconto_percentual=i.desconto_percentual,
                             configuracao_id=i.configuracao_id) for i in o.itens]
    itens.append(ItemOrcamentoIn(produto_id=1, quantidade=Decimal(1), configuracao_id=configuracao_id))
    _calcular_orcamento(db, o, itens)
    evento(db, o.coligada_id, "ORCAMENTO", o.id, "ITEM_CONFIGURADO", o.estado, o.estado, f"Configuração {configuracao_id}")
    db.flush()
    return o


def _calcular_orcamento(db: Session, o: Orcamento, itens: list) -> None:
    vend = vendedor(db, o.vendedor_id, o.coligada_id)
    o.itens.clear()
    db.flush()
    bruto = liquido = custo_total = ZERO
    maior_desconto, nivel, motivos = ZERO, 0, []
    for n, d in enumerate(itens, start=1):
        cfg_item = None
        if d.configuracao_id:
            cfg_item = _configuracao_fechada(db, d.configuracao_id, o.coligada_id, n)
            p = produto(db, cfg_item.produto_base_id, o.coligada_id, n)
            preco_tab = cfg_item.preco  # V10-COM-02: preço congelado da configuração, não o da tabela
            d = d.model_copy(update={"quantidade": Decimal(1)})
        else:
            p = produto(db, d.produto_id, o.coligada_id, n)
            # V10 AUT-007: o preço de tabela vem sempre do backend; o enviado pelo cliente é ignorado
            preco_tab = preco_tabela(db, p, o.tabela_preco_id, o.data_operacao)
        if preco_tab <= 0:
            raise RegraNegocio(f"Item {n}: {p.codigo} sem preço de tabela")
        preco = q(preco_tab * (CEM - d.desconto_percentual) / CEM, 4)
        total = q(d.quantidade * preco)
        custo = (cfg_item.custo if cfg_item is not None and cfg_item.custo is not None else p.custo) or ZERO
        margem = q((preco - custo) / preco * CEM) if preco else ZERO
        av = avaliar_desconto(db, o.coligada_id, p, d.desconto_percentual, margem, o.canal_id, vend, o.data_operacao)
        if av["situacao"] == "BLOQUEADO":
            raise RegraNegocio(f"Item {n}: {av['motivo']}")
        if av["motivo"]:
            motivos.append(av["motivo"])
        nivel = max(nivel, av["nivel"])
        maior_desconto = max(maior_desconto, d.desconto_percentual)
        o.itens.append(OrcamentoItem(item=n, produto_id=p.id, quantidade=d.quantidade, preco_tabela=preco_tab,
                                     desconto_percentual=d.desconto_percentual, preco_unitario=preco, valor_total=total,
                                     custo_unitario=custo, margem_percentual=margem, situacao_desconto=av["situacao"],
                                     configuracao_id=cfg_item.id if cfg_item else None,
                                     hash_configuracao=cfg_item.hash_snapshot if cfg_item else None,
                                     memoria_calculo=cfg_item.memoria_calculo if cfg_item else None))
        bruto += q(d.quantidade * preco_tab)
        liquido += total
        custo_total += q(d.quantidade * custo)
    o.valor_bruto, o.valor_desconto = q(bruto), q(bruto - liquido)
    o.valor_total = q(liquido + o.valor_frete)
    o.custo_total = q(custo_total)
    o.margem_valor = q(liquido - custo_total)
    o.margem_percentual = q(o.margem_valor / liquido * CEM) if liquido else ZERO
    o.maior_desconto, o.nivel_alcada = maior_desconto, nivel
    o.motivo = "; ".join(motivos)[:255] or None


def salvar_orcamento(db: Session, coligada_id: int, filial: Filial, dados, o: Orcamento | None = None) -> Orcamento:
    if o is not None and o.estado != "RASCUNHO":
        raise RegraNegocio(f"Orçamento {o.estado.lower()} não pode ser alterado: gere uma nova versão")
    cliente(db, dados.cliente_id, coligada_id)
    vendedor(db, dados.vendedor_id, coligada_id)
    canal(db, dados.canal_id, coligada_id)
    tabela(db, dados.tabela_preco_id)
    condicao(db, dados.condicao_pagamento_id)
    if dados.validade < dados.data_operacao:
        raise RegraNegocio("Validade anterior à data do orçamento")
    if dados.oportunidade_id:
        op = db.get(Oportunidade, dados.oportunidade_id)
        if op is None or op.coligada_id != coligada_id or op.estado != "ABERTA":
            raise RegraNegocio("Oportunidade não encontrada ou já encerrada")
        if op.cliente_id != dados.cliente_id:
            raise RegraNegocio("O cliente do orçamento deve ser o da oportunidade")
    novo = o is None
    if novo:
        o = Orcamento(coligada_id=coligada_id, filial_id=filial.id, versao=1, estado="RASCUNHO",
                      numero=proximo_numero_coligada(db, coligada_id, "CRM-ORC"))
        db.add(o)
    for campo in ("cliente_id", "oportunidade_id", "vendedor_id", "canal_id", "tabela_preco_id",
                  "condicao_pagamento_id", "data_operacao", "validade", "moeda", "valor_frete", "observacao"):
        setattr(o, campo, getattr(dados, campo))
    db.flush()
    _calcular_orcamento(db, o, dados.itens)
    if o.oportunidade_id:
        db.get(Oportunidade, o.oportunidade_id).orcamento_id = o.id
    if novo:
        evento(db, coligada_id, "ORCAMENTO", o.id, "CRIAR", None, o.estado, f"Versão {o.versao}")
    db.flush()
    return o


def _mudar(db: Session, o: Orcamento, estado: str, acao: str, motivo: str | None = None) -> None:
    anterior, o.estado = o.estado, estado
    evento(db, o.coligada_id, "ORCAMENTO", o.id, acao, anterior, estado, motivo)
    db.flush()


def enviar_orcamento(db: Session, o: Orcamento) -> Orcamento:
    if o.estado != "RASCUNHO":
        raise RegraNegocio(f"Orçamento {o.estado.lower()} não pode ser enviado")
    if o.validade < date.today():
        raise RegraNegocio(f"Orçamento vencido em {o.validade:%d/%m/%Y}: ajuste a validade antes de enviar")
    if o.nivel_alcada:
        _mudar(db, o, "EM_APROVACAO", "PEDIR_APROVACAO", f"Alçada nível {o.nivel_alcada}: {o.motivo or ''}")
    else:
        _mudar(db, o, "ENVIADO", "ENVIAR")
    return o


def aprovar_orcamento(db: Session, o: Orcamento, usuario) -> Orcamento:
    if o.estado != "EM_APROVACAO":
        raise RegraNegocio(f"Orçamento {o.estado.lower()} não está aguardando aprovação")
    if not pode_aprovar(db, o.coligada_id, usuario, o.nivel_alcada):
        raise RegraNegocio(f"O desconto exige alçada de nível {o.nivel_alcada}: você não é aprovador desse nível")
    o.aprovado_por, o.aprovado_em = usuario.id, datetime.now()
    _mudar(db, o, "ENVIADO", "APROVAR", f"Desconto aprovado na alçada nível {o.nivel_alcada}")
    return o


def reprovar_orcamento(db: Session, o: Orcamento, motivo: str) -> Orcamento:
    if o.estado != "EM_APROVACAO":
        raise RegraNegocio(f"Orçamento {o.estado.lower()} não está aguardando aprovação")
    _mudar(db, o, "RASCUNHO", "REPROVAR", motivo)
    return o


def _revalidar_precos(db: Session, o: Orcamento) -> None:
    """V10 AUT-007: o preço de tabela gravado precisa ser o vigente e o desconto continua dentro da alçada."""
    vend = vendedor(db, o.vendedor_id, o.coligada_id)
    for i in o.itens:
        p = db.get(Produto, i.produto_id)
        vigente = i.preco_tabela if i.configuracao_id else preco_tabela(db, p, o.tabela_preco_id, o.data_operacao)
        if q(vigente, 4) != q(i.preco_tabela, 4):
            raise RegraNegocio(f"Item {i.item}: o preço de tabela do orçamento ({i.preco_tabela}) difere do vigente "
                               f"({vigente}); gere uma nova versão")
        av = avaliar_desconto(db, o.coligada_id, p, i.desconto_percentual, i.margem_percentual, o.canal_id, vend,
                              o.data_operacao)
        if av["situacao"] == "BLOQUEADO" or av["nivel"] > (o.nivel_alcada or 0):
            raise RegraNegocio(f"Item {i.item}: desconto fora da alçada aprovada; gere uma nova versão")


def aceitar_orcamento(db: Session, o: Orcamento) -> Orcamento:
    if o.estado != "ENVIADO":
        raise RegraNegocio(f"Só orçamento enviado pode ser aceito (situação atual: {o.estado})")
    if o.validade < date.today():
        raise RegraNegocio(f"Orçamento vencido em {o.validade:%d/%m/%Y}: gere uma nova versão")
    _revalidar_precos(db, o)
    _mudar(db, o, "ACEITO", "ACEITAR")
    return o


def recusar_orcamento(db: Session, o: Orcamento, motivo: str) -> Orcamento:
    if o.estado != "ENVIADO":
        raise RegraNegocio(f"Só orçamento enviado pode ser recusado (situação atual: {o.estado})")
    _mudar(db, o, "RECUSADO", "RECUSAR", motivo)
    return o


def cancelar_orcamento(db: Session, o: Orcamento, motivo: str) -> Orcamento:
    if o.estado in ("CONVERTIDO", "CANCELADO", "SUBSTITUIDO"):
        raise RegraNegocio(f"Orçamento {o.estado.lower()} não pode ser cancelado")
    for r in db.scalars(select(Reserva).where(Reserva.origem == "ORCAMENTO", Reserva.origem_id == o.id,
                                              Reserva.estado == "ATIVA")):
        r.estado, r.motivo = "CANCELADA", f"Orçamento cancelado: {motivo}"[:255]
    _mudar(db, o, "CANCELADO", "CANCELAR", motivo)
    return o


def nova_versao(db: Session, o: Orcamento) -> Orcamento:
    if o.estado not in ("EM_APROVACAO", "ENVIADO", "RECUSADO"):
        raise RegraNegocio(f"Orçamento {o.estado.lower()} não gera nova versão"
                           + (": edite o rascunho" if o.estado == "RASCUNHO" else ""))
    from app.modules.comercial.schemas import ItemOrcamentoIn
    hoje = date.today()
    prazo = (o.validade - o.data_operacao).days
    nova = Orcamento(coligada_id=o.coligada_id, filial_id=o.filial_id, numero=o.numero, versao=o.versao + 1,
                     orcamento_anterior_id=o.id, oportunidade_id=o.oportunidade_id, cliente_id=o.cliente_id,
                     vendedor_id=o.vendedor_id, canal_id=o.canal_id, tabela_preco_id=o.tabela_preco_id,
                     condicao_pagamento_id=o.condicao_pagamento_id, data_operacao=hoje,
                     validade=o.validade if o.validade >= hoje else hoje + timedelta(days=prazo),
                     moeda=o.moeda, valor_frete=o.valor_frete, estado="RASCUNHO", observacao=o.observacao)
    db.add(nova)
    db.flush()
    _calcular_orcamento(db, nova, [ItemOrcamentoIn(produto_id=i.produto_id, quantidade=i.quantidade,
                                                   preco_tabela=i.preco_tabela,
                                                   desconto_percentual=i.desconto_percentual,
                                                   configuracao_id=i.configuracao_id) for i in o.itens])
    _mudar(db, o, "SUBSTITUIDO", "NOVA_VERSAO", f"Substituído pela versão {nova.versao}")
    evento(db, o.coligada_id, "ORCAMENTO", nova.id, "CRIAR", None, "RASCUNHO", f"Versão {nova.versao} da {o.versao}")
    if nova.oportunidade_id:
        db.get(Oportunidade, nova.oportunidade_id).orcamento_id = nova.id
    for r in db.scalars(select(Reserva).where(Reserva.origem == "ORCAMENTO", Reserva.origem_id == o.id,
                                              Reserva.estado == "ATIVA")):
        r.origem_id = nova.id
    db.flush()
    return nova


def converter_orcamento(db: Session, o: Orcamento, dados) -> Movimento:
    """Orçamento aceito vira pedido de venda pelo motor de movimentos (crédito e impostos validados lá)."""
    if o.estado != "ACEITO":
        raise RegraNegocio(f"Só orçamento aceito pelo cliente vira pedido (situação atual: {o.estado})")
    if not o.condicao_pagamento_id:
        raise RegraNegocio("Informe a condição de pagamento no orçamento antes de convertê-lo")
    _revalidar_precos(db, o)
    vend = vendedor(db, o.vendedor_id, o.coligada_id)
    itens = []
    for i in o.itens:
        # desconto aprovado por alçada acima do limite do vendedor vai embutido no preço (o pedido não recusa)
        embutir = vend is not None and i.desconto_percentual > vend.desconto_maximo
        itens.append(ItemIn(produto_id=i.produto_id, quantidade=i.quantidade,
                            preco_unitario=i.preco_unitario if embutir else i.preco_tabela,
                            desconto_percentual=ZERO if embutir else i.desconto_percentual))
    tipo = tipo_pedido_venda(db, dados.tipo_movimento_id)
    filial = db.get(Filial, o.filial_id)
    observacao = f"Orçamento {o.numero} v{o.versao}"
    if o.aprovado_por:
        observacao += f" · desconto aprovado na alçada nível {o.nivel_alcada}"
    pedido = movimentos.salvar(db, filial, MovimentoIn(
        tipo_id=tipo.id, parceiro_id=o.cliente_id, vendedor_id=o.vendedor_id,
        condicao_pagamento_id=o.condicao_pagamento_id, tabela_preco_id=o.tabela_preco_id, local_id=dados.local_id,
        valor_frete=o.valor_frete, observacao=observacao, itens=itens))
    o.movimento_id = pedido.id
    _mudar(db, o, "CONVERTIDO", "CONVERTER", f"Pedido de venda {pedido.numero} (id {pedido.id})")
    for r in db.scalars(select(Reserva).where(Reserva.origem == "ORCAMENTO", Reserva.origem_id == o.id,
                                              Reserva.estado == "ATIVA")):
        r.origem, r.origem_id = "PEDIDO", pedido.id
    if o.oportunidade_id:
        op = db.get(Oportunidade, o.oportunidade_id)
        if op.estado == "ABERTA":
            _fechar_ganha(db, op, pedido)
    db.flush()
    return pedido


def orcamento_da_oportunidade(db: Session, op: Oportunidade, validade: date) -> Orcamento:
    if op.estado != "ABERTA":
        raise RegraNegocio(f"Oportunidade {op.estado.lower()} não gera orçamento")
    if not op.produtos:
        raise RegraNegocio("Inclua os produtos da oportunidade para gerar o orçamento")
    from app.modules.comercial.schemas import ItemOrcamentoIn, OrcamentoIn
    dados = OrcamentoIn(cliente_id=op.cliente_id, oportunidade_id=op.id, vendedor_id=op.vendedor_id,
                        canal_id=op.canal_id, tabela_preco_id=op.tabela_preco_id, validade=validade, moeda=op.moeda,
                        itens=[ItemOrcamentoIn(produto_id=p.produto_id, quantidade=p.quantidade,
                                               preco_tabela=p.preco_unitario,
                                               desconto_percentual=p.desconto_percentual) for p in op.produtos])
    return salvar_orcamento(db, op.coligada_id, db.get(Filial, op.filial_id), dados)


# ---- simulador de margem --------------------------------------------------------------------------------------

def _tributos_fiscais(db: Session, filial: Filial, parceiro: Parceiro | None, uf: str | None, p: Produto,
                      quantidade: Decimal, preco: Decimal) -> tuple[Decimal, str | None]:
    """Tributos sobre a venda pela regra fiscal vigente (ICMS, PIS, COFINS, DIFAL e FCP)."""
    from app.modules.fiscal import gestao
    tipo = tipo_pedido_venda(db)
    try:
        r = gestao.simular(db, filial=filial, operacao="SAIDA", tipo_movimento_id=tipo.tipo_destino_id,
                           parceiro=parceiro, uf=uf or filial.uf, contribuinte=None, consumidor_final=None,
                           itens=[{"produto_id": p.id, "quantidade": quantidade, "valor_unitario": preco}])
    except RegraNegocio as e:
        return ZERO, f"tributos não calculados: {e}"
    t = r["totais"]
    return q(sum((Decimal(str(t.get(k, 0))) for k in ("valor_icms", "valor_pis", "valor_cofins", "valor_difal",
                                                        "valor_fcp_destino")), ZERO)), None


def calcular_simulacao(db: Session, s: Simulacao, dados, filial: Filial) -> Simulacao:
    vend = vendedor(db, dados.vendedor_id, s.coligada_id)
    parceiro = cliente(db, dados.cliente_id, s.coligada_id) if dados.cliente_id else None
    canal(db, dados.canal_id, s.coligada_id)
    tabela(db, dados.tabela_preco_id)
    nomes = [c.nome for c in dados.cenarios]
    if len(nomes) != len(set(nomes)):
        raise RegraNegocio("Nome de cenário repetido")
    s.cenarios.clear()
    s.cenario_escolhido_id = None
    db.flush()
    hoje = date.today()
    for c in dados.cenarios:
        p = produto(db, c.produto_id, s.coligada_id)
        preco_tab = preco_tabela(db, p, dados.tabela_preco_id, hoje)
        if c.preco_unitario is not None:
            preco = c.preco_unitario
            desconto = q(max(ZERO, (preco_tab - preco) / preco_tab * CEM)) if preco_tab else ZERO
        else:
            desconto = c.desconto_percentual
            preco = q(preco_tab * (CEM - desconto) / CEM, 4)
        if preco <= 0:
            raise RegraNegocio(f"Cenário {c.nome}: preço deve ser maior que zero")
        avisos = []
        custo = c.custo_unitario if c.custo_unitario is not None else (p.custo or ZERO)
        if custo <= 0:
            avisos.append("custo zerado: margem superestimada")
        receita = q(c.quantidade * preco)
        if c.aliquota_tributos is not None:
            tributos = q(receita * c.aliquota_tributos / CEM)
        else:
            tributos, aviso = _tributos_fiscais(db, filial, parceiro, dados.uf_destino, p, c.quantidade, preco)
            if aviso:
                avisos.append(aviso)
        comissao_pct = c.comissao_percentual if c.comissao_percentual is not None else (
            vend.comissao_percentual if vend else ZERO)
        comissao = q(receita * comissao_pct / CEM)
        custo_total = q(c.quantidade * custo)
        margem = q(receita - tributos - comissao - custo_total - c.frete)
        margem_pct = q(margem / receita * CEM) if receita else ZERO
        av = avaliar_desconto(db, s.coligada_id, p, desconto, margem_pct, dados.canal_id, vend, hoje)
        if av["motivo"]:
            avisos.append(av["motivo"])
        s.cenarios.append(SimulacaoCenario(
            nome=c.nome, produto_id=p.id, quantidade=c.quantidade, preco_tabela=preco_tab,
            desconto_percentual=desconto, preco_unitario=preco, custo_unitario=custo,
            aliquota_tributos=c.aliquota_tributos, comissao_percentual=comissao_pct, frete=c.frete, receita=receita,
            tributos=tributos, comissao=comissao, custo_total=custo_total, margem_valor=margem,
            margem_percentual=margem_pct, situacao_desconto=av["situacao"], nivel_alcada=av["nivel"],
            avisos="; ".join(avisos)[:255] or None))
    db.flush()
    return s


def salvar_simulacao(db: Session, coligada_id: int, filial: Filial, dados, s: Simulacao | None = None) -> Simulacao:
    if s is None:
        s = Simulacao(coligada_id=coligada_id, filial_id=filial.id, usuario_id=usuario_id(db))
        db.add(s)
    for campo in ("descricao", "cliente_id", "uf_destino", "canal_id", "tabela_preco_id", "observacao"):
        setattr(s, campo, getattr(dados, campo))
    if s.uf_destino:
        s.uf_destino = s.uf_destino.upper()
    db.flush()
    return calcular_simulacao(db, s, dados, filial)


def escolher_cenario(db: Session, s: Simulacao, cenario_id: int) -> Simulacao:
    c = next((c for c in s.cenarios if c.id == cenario_id), None)
    if c is None:
        raise RegraNegocio("Cenário não pertence à simulação")
    if c.situacao_desconto == "BLOQUEADO":
        raise RegraNegocio("Cenário com desconto acima do máximo da política não pode ser escolhido")
    s.cenario_escolhido_id = c.id
    db.flush()
    return s
