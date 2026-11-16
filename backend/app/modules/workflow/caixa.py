"""V10-MEU-01 / MEU-T02 — caixa única do Meu espaço: tarefas do workflow + pendências dos módulos, num contrato só
(tipo, ref, titulo, link, prazo, versao). Cada módulo expõe `pendencias_da_caixa(db, ctx) -> list[dict]` em
`<modulo>/caixa.py`; a falha de um módulo não derruba a caixa. Somente leitura."""
import importlib
import logging

from sqlalchemy.orm import Session

from app.modules.workflow import service

log = logging.getLogger(__name__)
PROVEDORES = ("app.modules.folha.caixa", "app.modules.desenvolvimento.caixa", "app.modules.portal.caixa",
              "app.modules.corporativo.caixa", "app.modules.qualidade.caixa")


def item(tipo: str, ref: str, titulo: str, link: str, prazo=None, versao=None, **extra) -> dict:
    return {"tipo": tipo, "ref": ref, "titulo": titulo, "link": link, "prazo": prazo, "versao": versao, **extra}


def montar(db: Session, ctx) -> dict:
    itens, vistos = [], set()
    for t in service.minhas_tarefas(db, ctx.usuario, ctx.coligada.id):
        itens.append(item("WORKFLOW", f"tarefa:{t['tarefa_id']}", t["descricao"], "/workflow/tarefas", t["prazo"],
                          t.get("versao_documento"), vencida=t["vencida"], etapa=t["etapa"]))
    falhas = []
    for mod in PROVEDORES:
        try:
            itens += importlib.import_module(mod).pendencias_da_caixa(db, ctx)
        except Exception as exc:  # noqa: BLE001 — um módulo com erro não esconde os demais
            log.warning("Caixa: provedor %s falhou: %s", mod, exc)
            falhas.append(mod.split(".")[-2])
    saida = []
    for i in itens:
        chave = (i["tipo"], i["ref"])
        if chave not in vistos:
            vistos.add(chave)
            saida.append(i)
    saida.sort(key=lambda i: (i["prazo"] is None, i["prazo"] or 0, i["tipo"]))
    por_tipo: dict[str, int] = {}
    for i in saida:
        por_tipo[i["tipo"]] = por_tipo.get(i["tipo"], 0) + 1
    return {"total": len(saida), "por_tipo": por_tipo, "itens": saida, "modulos_indisponiveis": falhas}
