"""Comprovantes de despesa recebidos pelo celular e sugestão de vínculo (V10 AUT-047).

O usuário fotografa/anexa o comprovante e digita CNPJ, valor e data (leitura automática do comprovante por OCR/IA não
existe: depende de contratação). O sistema só SUGERE onde o comprovante se encaixa (prestação de contas aberta com
saldo e título a pagar do mesmo CNPJ e valor); o vínculo é ação humana e entra como item da prestação aberta — que
continua dependendo da aprovação por outra pessoa. Nada é aprovado aqui."""
import hashlib
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, LargeBinary, Numeric, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio, q, so_digitos
from app.database import Base, Timestamped
from app.modules.financeiro.models import PAGAR, PENDENTES, Titulo
from app.modules.financeiro_gestao import service
from app.modules.financeiro_gestao.models import ABERTA, PrestacaoContas

TAMANHO_MAXIMO = 8 * 1024 * 1024
TIPOS = {"image/jpeg", "image/png", "image/webp", "application/pdf"}


class ComprovanteRecebido(Timestamped, Base):
    __tablename__ = "fg_comprovantes_recebidos"

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    nome_arquivo: Mapped[str] = mapped_column(String(200))
    tipo_arquivo: Mapped[str] = mapped_column(String(60))
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    conteudo: Mapped[bytes] = mapped_column(LargeBinary)
    cnpj: Mapped[str | None] = mapped_column(String(14))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    data: Mapped[date] = mapped_column(Date)
    descricao: Mapped[str | None] = mapped_column(String(200))
    estado: Mapped[str] = mapped_column(String(10), default="RECEBIDO", index=True)  # RECEBIDO | VINCULADO | DESCARTADO
    prestacao_id: Mapped[int | None] = mapped_column(ForeignKey("fg_prestacoes.id"))
    vinculado_em: Mapped[datetime | None] = mapped_column(DateTime)


def saida(c: ComprovanteRecebido) -> dict:
    return {"id": c.id, "nome_arquivo": c.nome_arquivo, "tipo_arquivo": c.tipo_arquivo, "cnpj": c.cnpj, "valor": c.valor,
            "data": c.data, "descricao": c.descricao, "estado": c.estado, "prestacao_id": c.prestacao_id,
            "usuario_id": c.usuario_id}


def receber(db: Session, filial_id: int, usuario_id: int, nome: str, tipo: str, conteudo: bytes, cnpj: str | None,
            valor: Decimal, data: date, descricao: str | None) -> ComprovanteRecebido:
    if tipo not in TIPOS:
        raise RegraNegocio("Envie o comprovante como foto (JPEG, PNG, WebP) ou PDF")
    if not conteudo:
        raise RegraNegocio("Arquivo vazio")
    if len(conteudo) > TAMANHO_MAXIMO:
        raise RegraNegocio("Comprovante maior que 8 MB")
    if valor is None or valor <= 0:
        raise RegraNegocio("Informe o valor do comprovante")
    cnpj = so_digitos(cnpj or "") or None
    if cnpj and len(cnpj) not in (11, 14):
        raise RegraNegocio("CNPJ/CPF do emitente com tamanho inválido")
    sha = hashlib.sha256(conteudo).hexdigest()
    if db.scalar(select(ComprovanteRecebido.id).where(ComprovanteRecebido.sha256 == sha,
                                                      ComprovanteRecebido.estado != "DESCARTADO")):
        raise RegraNegocio("Este comprovante já foi enviado")
    c = ComprovanteRecebido(filial_id=filial_id, usuario_id=usuario_id, nome_arquivo=nome[:200], tipo_arquivo=tipo,
                            sha256=sha, conteudo=conteudo, cnpj=cnpj, valor=q(valor), data=data, descricao=descricao)
    db.add(c)
    db.flush()
    return c


def sugestoes(db: Session, c: ComprovanteRecebido, filiais: list[int]) -> list[dict]:
    saida_ = []
    for p in db.scalars(select(PrestacaoContas).where(PrestacaoContas.filial_id.in_(filiais),
                                                      PrestacaoContas.estado == ABERTA)):
        adiant = db.get(Titulo, p.adiantamento_id)
        livre = q(p.valor_adiantado - p.valor_gasto)
        motivos, pontos = [], 0
        if p.responsavel_id == c.usuario_id:
            motivos.append("prestação aberta em seu nome")
            pontos += 40
        if livre >= c.valor:
            motivos.append(f"saldo do adiantamento comporta o valor ({livre})")
            pontos += 30
        if c.data >= adiant.emissao:
            motivos.append("despesa posterior ao adiantamento")
            pontos += 10
        else:
            continue  # despesa anterior ao adiantamento não pode ser lançada nele
        if pontos >= 40:
            saida_.append({"tipo": "PRESTACAO", "id": p.id, "descricao": f"Prestação {p.id} — adiantamento "
                           f"{adiant.prefixo}{adiant.numero}", "pontos": pontos, "motivos": motivos})
    if c.cnpj:
        for t in db.scalars(select(Titulo).where(Titulo.tipo == PAGAR, Titulo.status.in_(PENDENTES),
                                                 Titulo.adiantamento.is_(False), Titulo.filial_id.in_(filiais))):
            if t.parceiro is None or t.parceiro.cpf_cnpj != c.cnpj:
                continue
            motivos, pontos = ["CNPJ do emitente é o do fornecedor do título"], 50
            if abs(t.saldo - c.valor) <= Decimal("0.01"):
                motivos.append("valor igual ao saldo do título")
                pontos += 40
            elif abs(t.valor - c.valor) <= Decimal("0.01"):
                motivos.append("valor igual ao valor original do título")
                pontos += 30
            if abs((t.vencimento - c.data).days) <= 30:
                motivos.append("data próxima do vencimento")
                pontos += 10
            saida_.append({"tipo": "TITULO", "id": t.id, "descricao": f"Título {t.prefixo}{t.numero}/{t.parcela} — "
                           f"{t.parceiro.nome}", "pontos": pontos, "motivos": motivos})
    return sorted(saida_, key=lambda s: -s["pontos"])


def vincular_prestacao(db: Session, c: ComprovanteRecebido, p: PrestacaoContas, categoria: str,
                       descricao: str | None) -> ComprovanteRecebido:
    if c.estado != "RECEBIDO":
        raise RegraNegocio(f"Comprovante {c.estado.lower()}")
    if p.estado != ABERTA:
        raise RegraNegocio("Só prestação de contas aberta recebe comprovante; a aprovação continua com o aprovador")
    service.incluir_item(db, p, data=c.data, descricao=(descricao or c.descricao or c.nome_arquivo)[:200],
                         categoria=categoria, valor=c.valor, comprovante=f"comprovante-recebido:{c.id}")
    c.estado, c.prestacao_id, c.vinculado_em = "VINCULADO", p.id, datetime.now()
    db.flush()
    return c
