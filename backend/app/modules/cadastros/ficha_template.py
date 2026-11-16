"""Modelo de ficha técnica por grupo de produto (V10 AUT-078).

O grupo de estoque define quais características a ficha precisa ter (obrigatórias), a unidade esperada e o domínio
de valores. `salvar_ficha` recusa valor fora do domínio; o produto só fica `liberado_venda` com o modelo completo
(grupo sem modelo não muda nada: tudo liberado como sempre foi). Variante com valor fora do domínio é recusada."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.cadastros.mestres_models import AtributoProduto, TemplateFichaGrupo
from app.modules.cadastros.models import Produto


def _chave(nome: str) -> str:
    return nome.strip().lower()


def template_do_grupo(db: Session, grupo_id: int | None) -> list[TemplateFichaGrupo]:
    if not grupo_id:
        return []
    return list(db.scalars(select(TemplateFichaGrupo).where(TemplateFichaGrupo.grupo_id == grupo_id)
                           .order_by(TemplateFichaGrupo.id)))


def dominio(item: TemplateFichaGrupo) -> list[str]:
    return [v.strip() for v in (item.dominio or "").split(";") if v.strip()]


def saida(item: TemplateFichaGrupo) -> dict:
    return {"id": item.id, "grupo_id": item.grupo_id, "nome": item.nome, "obrigatorio": item.obrigatorio,
            "unidade": item.unidade, "dominio": dominio(item)}


def salvar_template(db: Session, grupo_id: int, itens: list[dict]) -> list[dict]:
    from app.modules.cadastros.models import GrupoEstoque
    if db.get(GrupoEstoque, grupo_id) is None:
        raise RegraNegocio("Grupo de produto não encontrado")
    nomes = [_chave(i["nome"]) for i in itens]
    if len(set(nomes)) != len(nomes):
        raise RegraNegocio("Característica repetida no modelo da ficha")
    for antigo in template_do_grupo(db, grupo_id):
        db.delete(antigo)
    db.flush()
    for i in itens:
        dom = [v.strip() for v in i.get("dominio") or [] if v.strip()]
        db.add(TemplateFichaGrupo(grupo_id=grupo_id, nome=i["nome"].strip(), obrigatorio=i.get("obrigatorio", True),
                                  unidade=(i.get("unidade") or None), dominio=";".join(dom) or None))
    db.flush()
    for p in db.scalars(select(Produto).where(Produto.grupo_id == grupo_id)):
        reavaliar(db, p)
    return [saida(t) for t in template_do_grupo(db, grupo_id)]


def validar_valores(db: Session, grupo_id: int | None, atributos: list[dict]) -> None:
    """Domínio e unidade do modelo valem para toda característica que o modelo conhece."""
    modelo = {_chave(t.nome): t for t in template_do_grupo(db, grupo_id)}
    for a in atributos:
        t = modelo.get(_chave(a["nome"]))
        if t is None:
            continue
        dom = dominio(t)
        if dom and a["valor"].strip() not in dom:
            raise RegraNegocio(f"'{a['nome']}': valor '{a['valor']}' fora do domínio ({', '.join(dom)})")
        if t.unidade and (a.get("unidade") or "").strip() != t.unidade:
            raise RegraNegocio(f"'{a['nome']}': a unidade deve ser {t.unidade}")


def validar_variante(db: Session, pai_id: int, atributos: dict) -> None:
    pai = db.get(Produto, pai_id)
    modelo = {_chave(t.nome): t for t in template_do_grupo(db, pai.grupo_id if pai else None)}
    for k, v in atributos.items():
        t = modelo.get(_chave(k))
        if t is not None and dominio(t) and str(v).strip() not in dominio(t):
            raise RegraNegocio(f"Variante '{k}': valor '{v}' fora do domínio ({', '.join(dominio(t))})")


def faltantes(db: Session, produto: Produto) -> list[str]:
    modelo = template_do_grupo(db, produto.grupo_id)
    tem = {_chave(a.nome) for a in db.scalars(select(AtributoProduto).where(AtributoProduto.produto_id == produto.id))
           if (a.valor or "").strip()}
    return [t.nome for t in modelo if t.obrigatorio and _chave(t.nome) not in tem]


def status(db: Session, produto: Produto) -> dict:
    falta = faltantes(db, produto)
    return {"produto_id": produto.id, "grupo_id": produto.grupo_id, "tem_modelo": bool(template_do_grupo(db, produto.grupo_id)),
            "completo": not falta, "faltantes": falta, "liberado_venda": produto.liberado_venda}


def reavaliar(db: Session, produto: Produto) -> None:
    """Grupo com modelo: liberado só se completo. Grupo sem modelo não é tocado."""
    if template_do_grupo(db, produto.grupo_id):
        produto.liberado_venda = not faltantes(db, produto)


def liberar_venda(db: Session, produto: Produto) -> dict:
    falta = faltantes(db, produto)
    if falta:
        raise RegraNegocio(f"Ficha técnica incompleta para o grupo: falta {', '.join(falta)}")
    produto.liberado_venda = True
    db.flush()
    return status(db, produto)
