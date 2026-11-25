"""claude-2 — Reconhecimento automático de colunas na central de importações.

Como o Odoo (que casa a coluna do arquivo com o campo pelo nome), a central reconhece os nomes que cada sistema usa:
TOTVS RM e Protheus, Omie, Conta Azul, bancos e planilhas próprias. O mapeamento informado na carga e os modelos
salvos continuam valendo por cima do automático; o de-para de valores (código do sistema antigo → cadastro do ERP)
continua sendo feito nas pendências.

Regra: o nome do arquivo é normalizado (minúsculo, sem acento nem pontuação) e comparado com a lista de sinônimos de
cada campo, NA ORDEM (o primeiro achado ganha). Só nome exato: "Tipo de Documento" nunca vira "tipo".
"""
from __future__ import annotations

import re
import unicodedata

# campo do ERP → nomes usados nos arquivos (já normalizados), do mais confiável ao menos
SINONIMOS: dict[str, tuple[str, ...]] = {
    "tipo": ("tipo", "imagem natureza", "natureza do lancamento", "pagar receber", "receber pagar", "tipo do titulo",
             "tipo lancamento", "tipo de lancamento", "tipo da conta", "conta a pagar receber"),
    "cpf_cnpj": ("cpf cnpj", "cnpj cpf", "cnpj", "cpf", "cnpj do fornecedor", "cnpj do cliente",
                 "cpf cnpj do cliente fornecedor", "cnpj cpf do cliente fornecedor", "documento do parceiro",
                 "cgc", "cnpj cpf cliente", "cnpj cpf fornecedor"),
    "numero_documento": ("numero_documento", "numero do documento", "numero documento", "n do documento",
                         "num documento", "no documento", "numero do titulo", "numero titulo", "no titulo",
                         "n titulo", "titulo", "documento", "nota fiscal", "numero da nota", "n nf"),
    "parcela": ("parcela", "n parcela", "numero da parcela", "numero parcela"),
    "emissao": ("emissao", "data de emissao", "data emissao", "dt emissao", "dt de emissao"),
    "vencimento": ("vencimento", "data de vencimento", "data vencimento", "dt vencimento", "vencto",
                   "vencimento real", "vencto real", "data de vencimento real"),
    "valor_original": ("valor_original", "valor original", "valor do titulo", "vlr titulo", "vlr do titulo",
                       "valor da conta", "valor bruto", "valor do documento", "valor"),
    "saldo_aberto": ("saldo_aberto", "saldo aberto", "saldo em aberto", "saldo", "valor em aberto", "valor aberto",
                     "saldo do titulo"),
    "valor_baixado": ("valor_baixado", "original baixado", "principal baixado", "valor baixado", "valor pago",
                      "valor recebido", "total pago", "total recebido"),
    "data_baixa": ("data_baixa", "data de baixa", "data baixa", "dt baixa", "data de pagamento", "data pagamento",
                   "data do pagamento", "data de recebimento", "data recebimento", "data de liquidacao"),
    "data_cancelamento": ("data_cancelamento", "data de cancelamento", "data cancelamento", "cancelado em"),
    "historico": ("historico", "descricao", "observacao", "observacoes", "complemento"),
    "centro_custo": ("centro_custo", "centro de custo", "centro custo", "c custo", "ccusto"),
    "natureza": ("natureza", "natureza financeira", "categoria financeira"),
    "id_externo": ("id_externo", "ref lancamento", "id lancamento", "codigo do lancamento", "identificador",
                   "id do titulo", "chave do titulo"),
}


def normalizar(nome: object) -> str:
    """'Data de Vencimento' → 'data de vencimento'; 'Imagem - Natureza' → 'imagem natureza'; 'CNPJ/CPF' → 'cnpj cpf'."""
    s = unicodedata.normalize("NFKD", str(nome or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9_]+", " ", s).strip()
    return re.sub(r"\s+", " ", s)


def mapa_automatico(cabecalhos, campos, explicito: dict[str, str] | None = None) -> dict[str, str]:
    """{coluna do arquivo: campo do ERP} para os campos da entidade que o arquivo não traz com o nome do ERP e que o
    mapeamento informado não cobre. Cada coluna do arquivo vira no máximo um campo."""
    cab = [str(c) for c in cabecalhos if c is not None and str(c).strip()]
    por_nome = {}
    for c in cab:
        por_nome.setdefault(normalizar(c), c)
    ja = {str(v) for v in (explicito or {}).values() if v} | {c.strip().lower() for c in cab}
    usadas = {str(k).strip().lower() for k in (explicito or {})}
    out: dict[str, str] = {}
    for campo in campos:
        if campo in ja:
            continue
        for sinonimo in SINONIMOS.get(campo, ()):
            origem = por_nome.get(sinonimo)
            if origem is not None and origem.strip().lower() not in usadas:
                out[origem] = campo
                usadas.add(origem.strip().lower())
                break
    return out
