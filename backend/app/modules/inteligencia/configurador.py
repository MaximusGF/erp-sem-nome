"""Configurador técnico multimarcas (COM-005) e passaporte digital do produto (INT-008).

Configurador: regra por família e versão (publicada por outra pessoa e imutável; mudança = nova versão); a
configuração valida modelo ativo, medidas dentro dos limites (com tolerância), coleção compatível com o modelo,
acabamento compatível com a coleção, acessórios com dependências obrigatórias e acionamento aplicável; a
quantidade técnica documenta área, desperdício e arredondamento por embalagem; o preço vem só da regra (sem
override); o custo aparece só para quem tem a permissão; ao fechar, guarda o hash do snapshot contratado.

Passaporte: produto + lote/série, variante congelada, documentos, garantia e serviços; o QR leva só um token
(nenhum dado pessoal); a vista pública mostra apenas o que a política marca como PUBLICO.
"""
import hashlib
import json
import math
import secrets
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.inteligencia.models import ConfiguracaoProduto, PassaporteProduto, RegraConfigurador

FAMILIAS = ("MODULO", "REVESTIMENTO", "PERSIANA", "MOBILIARIO")
CAMPOS_PASSAPORTE = ("produto", "gtin", "rastreio", "variante", "documentos", "fornecedor", "referencias_comerciais", "servicos", "garantia")
PADRAO_VISIBILIDADE = {"produto": "PUBLICO", "gtin": "PUBLICO", "variante": "PUBLICO", "documentos": "PUBLICO", "garantia": "CLIENTE",
                       "rastreio": "CLIENTE", "servicos": "CLIENTE", "fornecedor": "INTERNO", "referencias_comerciais": "INTERNO"}


def validar_regra(dados) -> None:
    if dados.familia not in FAMILIAS:
        raise RegraNegocio(f"Família deve ser {', '.join(FAMILIAS)}")
    if not dados.modelos:
        raise RegraNegocio("Informe ao menos um modelo base")
    for eixo, lim in (dados.dimensoes or {}).items():
        if eixo in ("unidade", "tolerancia_mm"):
            continue
        if not isinstance(lim, dict) or lim.get("min") is None or lim.get("max") is None or lim["min"] > lim["max"]:
            raise RegraNegocio(f"Dimensão {eixo}: informe mínimo e máximo coerentes")
    codigos = {a["codigo"] for a in dados.acessorios or []}
    for a in dados.acessorios or []:
        faltam = set(a.get("exige") or []) - codigos
        if faltam:
            raise RegraNegocio(f"Acessório {a['codigo']} depende de itens inexistentes na regra: {', '.join(sorted(faltam))}")
    if Decimal(str(dados.preco_m2)) <= 0:
        raise RegraNegocio("Preço por m² da regra é obrigatório")


def configurar(db: Session, regra: RegraConfigurador, escolhas: dict) -> dict:
    from app.modules.cadastros.models import Produto
    erros = []
    hoje = date.today()
    if (regra.vigencia_inicio and hoje < regra.vigencia_inicio) or (regra.vigencia_fim and hoje > regra.vigencia_fim):
        raise RegraNegocio("Preço da regra fora da vigência: peça a publicação de uma regra atualizada")
    modelo = next((m for m in regra.modelos if m.get("produto_id") == escolhas.get("produto_base_id")), None)
    prod = db.get(Produto, escolhas.get("produto_base_id")) if escolhas.get("produto_base_id") else None
    if modelo is None or prod is None or not prod.ativo:
        erros.append({"opcao": "modelo", "erro": "Modelo base não elegível nesta regra", "sugestao": "Escolha um dos modelos da regra"})
    unidade = (regra.dimensoes or {}).get("unidade", "mm")
    tol = Decimal(str((regra.dimensoes or {}).get("tolerancia_mm", 0)))
    medidas = escolhas.get("medidas") or {}
    for eixo, lim in (regra.dimensoes or {}).items():
        if eixo in ("unidade", "tolerancia_mm"):
            continue
        v = medidas.get(eixo)
        if v is None:
            erros.append({"opcao": eixo, "erro": f"Informe {eixo} em {unidade}", "sugestao": f"Entre {lim['min']} e {lim['max']}"})
        elif not (Decimal(str(lim["min"])) - tol <= Decimal(str(v)) <= Decimal(str(lim["max"])) + tol):
            erros.append({"opcao": eixo, "erro": f"{eixo} {v} {unidade} fora do limite", "sugestao": f"Entre {lim['min']} e {lim['max']} (±{tol} mm)"})
    if not medidas.get("fonte"):
        erros.append({"opcao": "medidas", "erro": "Informe a fonte da medição (medição técnica, projeto ou cliente)", "sugestao": "medicao_tecnica"})
    colecao, acabamento = escolhas.get("colecao"), escolhas.get("acabamento")
    if modelo is not None and colecao and modelo.get("colecoes") and colecao not in modelo["colecoes"]:
        erros.append({"opcao": "colecao", "erro": f"Coleção {colecao} não combina com o modelo", "sugestao": ", ".join(modelo["colecoes"])})
    if colecao and acabamento and regra.acabamentos.get(colecao) and acabamento not in regra.acabamentos[colecao]:
        erros.append({"opcao": "acabamento", "erro": f"Acabamento {acabamento} não existe na coleção {colecao}",
                      "sugestao": ", ".join(regra.acabamentos[colecao])})
    escolhidos = set(escolhas.get("acessorios") or [])
    catalogo = {a["codigo"]: a for a in regra.acessorios}
    for cod in escolhidos:
        if cod not in catalogo:
            erros.append({"opcao": "acessorio", "erro": f"Acessório {cod} não pertence à regra", "sugestao": ", ".join(catalogo)})
            continue
        faltam = set(catalogo[cod].get("exige") or []) - escolhidos
        if faltam:
            erros.append({"opcao": "acessorio", "erro": f"{cod} exige {', '.join(sorted(faltam))}", "sugestao": "Inclua os acessórios obrigatórios"})
    acion = escolhas.get("acionamento")
    if regra.familia == "PERSIANA":
        if acion not in (regra.acionamentos or ["MANUAL"]):
            erros.append({"opcao": "acionamento", "erro": "Acionamento inválido para esta persiana", "sugestao": ", ".join(regra.acionamentos or ["MANUAL"])})
    elif acion and acion != "MANUAL":
        erros.append({"opcao": "acionamento", "erro": "Acionamento motorizado só se aplica a persianas/cortinas", "sugestao": "MANUAL"})
    if erros:
        return {"valido": False, "erros": erros}
    fator = Decimal(1000) if unidade == "mm" else (Decimal(100) if unidade == "cm" else Decimal(1))
    largura = Decimal(str(medidas.get("largura", 0))) / fator
    altura = Decimal(str(medidas.get("altura", medidas.get("profundidade", 1000)))) / fator
    qtd = int(escolhas.get("quantidade") or 1)
    area = largura * altura * qtd
    com_perda = area * (1 + Decimal(regra.desperdicio_percentual) / 100)
    if regra.embalagem_m2:
        caixas = math.ceil(com_perda / Decimal(regra.embalagem_m2))
        tecnica = Decimal(caixas) * Decimal(regra.embalagem_m2)
        arred = f"{caixas} embalagem(ns) de {regra.embalagem_m2} m²"
    else:
        tecnica, arred = com_perda.quantize(Decimal("0.0001"), ROUND_HALF_UP), "sem arredondamento por embalagem"
    preco_ac = sum(Decimal(str(catalogo[c].get("preco", 0))) for c in escolhidos) * qtd
    custo_ac = sum(Decimal(str(catalogo[c].get("custo", 0))) for c in escolhidos) * qtd
    preco = (tecnica * Decimal(regra.preco_m2) + preco_ac).quantize(Decimal("0.01"), ROUND_HALF_UP)
    custo = (tecnica * Decimal(regra.custo_m2) + custo_ac).quantize(Decimal("0.01"), ROUND_HALF_UP)
    memoria = (f"{largura} m × {altura} m × {qtd} = {area.quantize(Decimal('0.0001'))} m²; + {regra.desperdicio_percentual}% de perda = "
               f"{com_perda.quantize(Decimal('0.0001'))} m²; {arred} → {tecnica} m²")
    return {"valido": True, "erros": [], "quantidade_tecnica": tecnica, "memoria": memoria, "preco": preco, "custo": custo}


def hash_configuracao(c: ConfiguracaoProduto, regra: RegraConfigurador) -> str:
    base = {"regra": regra.id, "versao": regra.versao, "produto": c.produto_base_id, "escolhas": c.escolhas,
            "quantidade_tecnica": str(c.quantidade_tecnica), "preco": str(c.preco)}
    return hashlib.sha256(json.dumps(base, sort_keys=True, default=str).encode()).hexdigest()


# ---- passaporte ---------------------------------------------------------------------------------------------

def gtin_valido(g: str) -> bool:
    if not g or not g.isdigit() or len(g) not in (8, 12, 13, 14):
        return False
    digitos = [int(x) for x in g]
    soma = sum(d * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(digitos[:-1])))
    return (10 - soma % 10) % 10 == digitos[-1]


def novo_passaporte(db: Session, coligada_id: int, dados) -> PassaporteProduto:
    from app.modules.cadastros.models import Produto
    prod = db.get(Produto, dados.produto_id)
    if prod is None:
        raise RegraNegocio("Produto não encontrado")
    gtin = (dados.gtin or prod.gtin or "").strip() or None
    if gtin and not gtin_valido(gtin):
        raise RegraNegocio("GTIN inválido (dígito verificador): deixe em branco em vez de codificar um GTIN errado")
    vis = {**PADRAO_VISIBILIDADE, **(dados.visibilidade or {})}
    if any(v not in ("PUBLICO", "CLIENTE", "INTERNO") for v in vis.values()):
        raise RegraNegocio("Visibilidade: PUBLICO, CLIENTE ou INTERNO")
    if vis.get("referencias_comerciais") == "PUBLICO" or vis.get("fornecedor") == "PUBLICO":
        raise RegraNegocio("Pedido, NF e fornecedor não podem ser públicos")
    p = PassaporteProduto(token=secrets.token_urlsafe(24), coligada_id=coligada_id, produto_id=prod.id, gtin=gtin,
                          rastreio=dados.rastreio or {}, variante={**(dados.variante or {}), "congelada_em": datetime.now().isoformat(timespec="seconds")},
                          documentos=dados.documentos or [], fornecedor_id=dados.fornecedor_id, referencias_comerciais=dados.referencias_comerciais or {},
                          servicos=dados.servicos or [], garantia=dados.garantia or {}, visibilidade=vis, cliente_id=dados.cliente_id,
                          criado_em=datetime.now())
    db.add(p)
    db.flush()
    return p


def vista_passaporte(db: Session, p: PassaporteProduto, nivel: str) -> dict:
    from app.modules.cadastros.models import Parceiro, Produto
    ordem = {"PUBLICO": 0, "CLIENTE": 1, "INTERNO": 2}
    prod = db.get(Produto, p.produto_id)
    valores = {"produto": {"codigo": prod.codigo, "descricao": prod.descricao} if prod else None, "gtin": p.gtin, "rastreio": p.rastreio,
               "variante": p.variante, "documentos": p.documentos,
               "fornecedor": (db.get(Parceiro, p.fornecedor_id).nome if p.fornecedor_id else None),
               "referencias_comerciais": p.referencias_comerciais, "servicos": p.servicos, "garantia": p.garantia}
    saida = {k: v for k, v in valores.items() if ordem[p.visibilidade.get(k, "INTERNO")] <= ordem[nivel]}
    saida["link_digital"] = f"/passaporte/{p.token}"
    return saida
