"""claude-2 — Tabelas oficiais e regras aprovadas trazidas do emissor de NF-e do Grupo (projeto-nfe).

Decisão de 25/11/2026: a emissão fica no ERP. Para não refazer o que o emissor atual já conferiu com a SEFAZ-AM,
estas tabelas vêm dele, com a fonte oficial de cada uma (arquivos em referencias/):
- CEST: Convênio ICMS 142/2018 (1.051 códigos, com o NCM de cada um). O CEST de cada produto continua sendo decisão do
  setor fiscal; o ERP só confere se o código existe e se combina com o NCM, e sugere os do convênio.
- cClassTrib: Informe Técnico 2025.002 (pares CST × cClassTrib do IBS/CBS válidos).
- Rejeições: texto oficial de cada código (MOC 7.0, Anexo I).
- Modelos de regra: as regras aprovadas pela contabilidade no emissor atual, convertidas para o formato do ERP. O
  setor fiscal cria a regra a partir do modelo e a publica pelo fluxo de escopo, testes e publicação de sempre.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db

PASTA = Path(__file__).parent / "referencias"


def _so_digitos(s) -> str:
    return "".join(c for c in str(s or "") if c.isdigit())


# ---- CEST (Convênio ICMS 142/2018) -------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _cest() -> dict[str, dict]:
    dados = json.loads((PASTA / "cest_convenio_142_2018.json").read_text(encoding="utf-8"))
    return {_so_digitos(i["cest"]): i for i in dados["itens"]}


def _combina(item: dict, ncm: str) -> bool:
    ncm = _so_digitos(ncm)
    if item["ncm"]:
        return any(ncm.startswith(_so_digitos(p)) for p in item["ncm"])
    if item["capitulos"]:
        return any(ncm.startswith(c.zfill(2)) for c in item["capitulos"])
    return True  # sem NCM no convênio: não dá para conferir


def cest_sugeridos(ncm: str | None, limite: int = 5) -> list[dict]:
    """CEST do convênio que combinam com o NCM (mais específicos primeiro)."""
    if not _so_digitos(ncm):
        return []
    achados = [i for i in _cest().values() if (i["ncm"] or i["capitulos"]) and _combina(i, ncm)]
    achados.sort(key=lambda i: -max([len(_so_digitos(p)) for p in i["ncm"]] or [2]))
    return [{"cest": i["cest"], "descricao": (i["descricoes"] or [""])[0][:160], "segmento": i["segmento"]}
            for i in achados[:limite]]


def conferir_cest(cest: str | None, ncm: str | None) -> str | None:
    """Mensagem de erro se o CEST não existe no convênio ou não combina com o NCM; None se está certo."""
    codigo = _so_digitos(cest)
    if not codigo:
        return None
    item = _cest().get(codigo)
    if item is None:
        return f"CEST {cest} não existe no Convênio ICMS 142/2018"
    if ncm and not _combina(item, ncm):
        return (f"CEST {item['cest']} é de NCM {', '.join(item['ncm_texto'])} e o produto tem NCM {ncm} "
                "(rejeição 806/807)")
    return None


# ---- cClassTrib (IBS/CBS, Informe Técnico 2025.002) --------------------------------------------------------------

@lru_cache(maxsize=1)
def _cclass() -> set[tuple[str, str]]:
    dados = json.loads((PASTA / "cclasstrib_it_2025_002.json").read_text(encoding="utf-8"))
    return {(i["CST"], i["cClassTrib"]) for i in dados["itens"]}


def conferir_cclass(cst: str | None, cclass: str | None) -> str | None:
    if not cst or not cclass:
        return None
    if (cst, cclass) not in _cclass():
        return (f"cClassTrib {cclass} não vale com a CST {cst} do IBS/CBS (tabela oficial do Informe Técnico "
                "2025.002)")
    return None


# ---- texto oficial das rejeições ---------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _rejeicoes() -> dict[str, str]:
    return json.loads((PASTA / "rejeicoes_oficiais.json").read_text(encoding="utf-8"))["codigos"]


def texto_oficial(cstat: str | None) -> str | None:
    return _rejeicoes().get(str(cstat or ""))


# ---- modelos de regra aprovados no emissor atual -----------------------------------------------------------------

MODELOS: dict[str, dict] = {
    "TRIB-AM-5405": {
        "versao": "3", "vigencia_inicio": "2026-11-23",
        "titulo": "Revenda com ICMS-ST dentro do AM (CFOP 5405)",
        "fonte": ("Emissor do Grupo, regra TRIB-AM-5405 v3, aprovada por Maximus Saulo em 23/11/2026: orientação da "
                  "contabilidade (CST 08 de PIS/COFINS na revenda com CFOP 5405) e MOC 7.0 grupo N08 (ICMS CST 60). "
                  "ST no AM: Lei 6.108/2022, Anexo XI item 80 (NCM 7009, CEST 10.080.00, MVA 70%)."),
        "regra": {"descricao": "Revenda com ST no AM — espelhos NCM 7009 (TRIB-AM-5405 v3)", "operacao": "SAIDA",
                  "prioridade": 10, "uf_destino": "AM", "ncm_prefixo": "7009", "contribuinte": 1,
                  "cfop_interno": "5405", "cfop_interestadual": "6404", "cst_icms": "60",
                  "cst_pis": "08", "aliq_pis": 0, "cst_cofins": "08", "aliq_cofins": 0},
        "escopo": {"codigo": "TRIB-AM-5405-V3", "uf_origem": "AM", "crt": "3", "vigencia_inicio": "2026-11-23",
                   "casos_teste": [{"uf_destino": "AM", "esperado": {"cfop": "5405"}}]},
    },
}


router = APIRouter()


@router.get("/regras/modelos")
def listar_modelos():
    return [{"codigo": k, "titulo": m["titulo"], "versao": m["versao"], "vigencia_inicio": m["vigencia_inicio"],
             "fonte": m["fonte"], "regra": m["regra"]} for k, m in MODELOS.items()]


@router.post("/regras/modelos/{codigo}", status_code=201)
def criar_do_modelo(codigo: str, db: Session = Depends(get_db)):
    """Cria a regra com o escopo em RASCUNHO: ela só passa a valer depois que o setor fiscal roda os casos de teste e
    publica (fluxo de escopo, testes e publicação). Nada muda nas notas até lá."""
    from datetime import date
    from app.modules.fiscal.models import RegraFiscal
    from app.modules.fiscal.regras_escopo import EscopoRegraFiscal
    m = MODELOS.get(codigo.upper())
    if m is None:
        raise HTTPException(404, "Modelo não encontrado")
    r = RegraFiscal(**m["regra"])
    db.add(r)
    db.flush()
    e = m["escopo"]
    db.add(EscopoRegraFiscal(regra_id=r.id, codigo=e["codigo"], uf_origem=e["uf_origem"], crt=int(e["crt"]),
                             vigencia_inicio=date.fromisoformat(e["vigencia_inicio"]), casos_teste=e["casos_teste"],
                             estado="RASCUNHO"))
    db.commit()
    return {"id": r.id, "descricao": r.descricao, "escopo": e, "estado": "RASCUNHO"}


@router.get("/referencias/cest")
def cest(ncm: str | None = None, codigo: str | None = None):
    if codigo:
        return {"codigo": codigo, "erro": conferir_cest(codigo, ncm), "sugeridos": cest_sugeridos(ncm)}
    return {"sugeridos": cest_sugeridos(ncm, limite=20)}
