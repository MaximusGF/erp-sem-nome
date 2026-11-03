"""Paginação no servidor (claude-1 — produção).

As listas continuam devolvendo uma lista JSON simples (os chamadores antigos seguem funcionando), mas com teto:
- `limite` (padrão LIMITE_PADRAO, máximo LIMITE_MAXIMO) e `offset` ou `pagina` (1, 2, ...);
- `limit`, o nome antigo, ainda é aceito e é cortado no máximo;
- o total de registros do filtro vai no cabeçalho `X-Total-Count` (e `X-Limite`/`X-Offset`).

Uso numa rota:

    def listar(..., pag: Pagina = Depends(pagina)):
        return pag.aplicar(db, select(Modelo).where(...).order_by(Modelo.id))   # consulta SQL
        return pag.fatiar(lista_ja_montada)                                      # lista montada em Python
"""
from dataclasses import dataclass

from fastapi import Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

LIMITE_PADRAO = 200
LIMITE_MAXIMO = 1000


@dataclass
class Pagina:
    limite: int
    offset: int
    response: Response | None = None

    def _cabecalhos(self, total: int) -> None:
        if self.response is not None:
            self.response.headers["X-Total-Count"] = str(total)
            self.response.headers["X-Limite"] = str(self.limite)
            self.response.headers["X-Offset"] = str(self.offset)

    def total(self, db: Session, stmt) -> int:
        return db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0

    def aplicar(self, db: Session, stmt, escalar: bool = True) -> list:
        """Conta o total do filtro, põe o cabeçalho e devolve só a página. `escalar=False` para selects de várias
        colunas (devolve as linhas)."""
        self._cabecalhos(self.total(db, stmt))
        pagina = stmt.limit(self.limite).offset(self.offset)
        # unique(): consultas com carga antecipada (joinedload) de coleções repetem a entidade
        return list(db.scalars(pagina).unique() if escalar else db.execute(pagina))

    def fatiar(self, itens) -> list:
        itens = list(itens)
        self._cabecalhos(len(itens))
        return itens[self.offset:self.offset + self.limite]


def pagina(response: Response,
           limite: int | None = Query(None, ge=1, le=LIMITE_MAXIMO, description="Registros por página (máx. 1000)"),
           offset: int = Query(0, ge=0, description="Registros a pular"),
           pagina: int | None = Query(None, ge=1, description="Página (1, 2, ...); alternativa ao offset"),
           limit: int | None = Query(None, ge=1, include_in_schema=False)) -> Pagina:
    tamanho = limite or min(limit or LIMITE_PADRAO, LIMITE_MAXIMO)
    inicio = (pagina - 1) * tamanho if pagina else offset
    return Pagina(limite=tamanho, offset=inicio, response=response)


def sem_resposta(limite: int = LIMITE_PADRAO, offset: int = 0) -> Pagina:
    """Para chamar uma rota paginada como função comum (exportação, testes): sem cabeçalho."""
    return Pagina(limite=limite, offset=offset)
