"""Simulador tributário, auditoria fiscal e painel (Atlas ERP-0144, 0152, 0132).

O simulador usa o mesmo motor e a mesma escolha de regra da nota real — o que ele mostra é o que a nota vai ter.
A auditoria aponta inconsistências nas regras e nos documentos do período, sem alterar nada.
"""
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q, ultimo_dia_mes
from app.modules.cadastros.models import Parceiro, Produto
from app.modules.core.models import Filial
from app.modules.fiscal import calculo, service
from app.modules.fiscal.models import CertificadoDigital, RegraFiscal


# ---- simulador -----------------------------------------------------------------------------

def simular(db: Session, *, filial: Filial, operacao: str, tipo_movimento_id: int, parceiro: Parceiro | None,
            uf: str | None, contribuinte: int | None, consumidor_final: bool | None, itens: list[dict]) -> dict:
    if parceiro is None:
        if not uf:
            raise RegraNegocio("Informe o parceiro ou a UF do destinatário")
        parceiro = SimpleNamespace(uf=uf.upper(), contribuinte_icms=contribuinte or 9,
                                   consumidor_final=True if consumidor_final is None else consumidor_final)
    ctx = service.contexto(db, operacao, filial, parceiro)
    saida, totais = [], Counter()
    for n, it in enumerate(itens, start=1):
        produto = db.get(Produto, it["produto_id"])
        if produto is None:
            raise RegraNegocio(f"Item {n}: produto não encontrado")
        regra = service.resolver_regra(db, operacao=operacao, tipo_id=tipo_movimento_id, uf_destino=ctx.uf_destino,
                                       produto=produto, contribuinte=ctx.dest_contribuinte)
        bruto = q(Decimal(str(it.get("quantidade", 1))) * Decimal(str(it["valor_unitario"])))
        r = calculo.calcular(ctx, service.regra_calculo(regra), produto.origem, calculo.Valores(
            bruto, Decimal(str(it.get("desconto", 0))), Decimal(str(it.get("frete", 0))), ZERO, ZERO))
        valores = {k: v for k, v in vars(r).items() if k != "avisos"}
        for k in ("valor_icms", "valor_icms_st", "valor_ipi", "valor_pis", "valor_cofins", "valor_difal",
                  "valor_fcp_destino", "valor_cbs", "valor_ibs", "valor_total"):
            totais[k] += valores[k]
        saida.append({"item": n, "produto": produto.codigo, "descricao": produto.descricao, "ncm": produto.ncm,
                      "valor_bruto": bruto, "regra_id": regra.id, "regra": regra.descricao, **valores,
                      "avisos": r.avisos})
    carga = sum((totais[k] for k in ("valor_icms", "valor_icms_st", "valor_ipi", "valor_pis", "valor_cofins",
                                     "valor_difal", "valor_fcp_destino")), ZERO)
    base = sum((i["valor_bruto"] for i in saida), ZERO)
    return {"contexto": {"uf_origem": ctx.uf_origem, "uf_destino": ctx.uf_destino, "interestadual": ctx.interestadual,
                         "contribuinte": ctx.dest_contribuinte, "consumidor_final": ctx.dest_consumidor_final,
                         "crt": ctx.crt_filial, "regime_pis_cofins": ctx.regime_pis_cofins},
            "itens": saida, "totais": {k: q(v) for k, v in totais.items()},
            "carga_tributaria_percentual": float(q(carga * 100 / base)) if base else 0.0}


# ---- auditoria -----------------------------------------------------------------------------

def _achado(severidade: str, regra: str, mensagem: str, referencia: str | None = None, link: str | None = None):
    return {"severidade": severidade, "regra": regra, "mensagem": mensagem, "referencia": referencia, "link": link}


def auditar_regras(db: Session) -> list[dict]:
    achados = []
    regras = db.scalars(select(RegraFiscal).where(RegraFiscal.ativo)).all()
    for r in regras:
        ref = f"Regra {r.id} — {r.descricao}"
        esperado_interno = "5" if r.operacao == "SAIDA" else "1"
        esperado_inter = "6" if r.operacao == "SAIDA" else "2"
        if not r.cfop_interno.startswith(esperado_interno):
            achados.append(_achado("ALTA", "CFOP_INTERNO", f"CFOP interno {r.cfop_interno} não começa com "
                                   f"{esperado_interno} para {r.operacao.lower()}", ref, "/fiscal/regras"))
        if not r.cfop_interestadual.startswith(esperado_inter):
            achados.append(_achado("ALTA", "CFOP_INTERESTADUAL", f"CFOP interestadual {r.cfop_interestadual} não "
                                   f"começa com {esperado_inter}", ref, "/fiscal/regras"))
        if r.cst_icms in calculo.CST_COM_ST and r.mva_st == 0 and r.aliq_icms_st is None:
            achados.append(_achado("MEDIA", "ST_SEM_MVA", f"CST {r.cst_icms} com ST sem MVA nem alíquota de ST",
                                   ref, "/fiscal/regras"))
        if r.cst_icms in calculo.CST_COM_REDUCAO and not r.red_bc_icms:
            achados.append(_achado("MEDIA", "REDUCAO_ZERADA", f"CST {r.cst_icms} exige redução de base, mas a "
                                   "regra está com 0%", ref, "/fiscal/regras"))
        if r.ncm_prefixo and not r.ncm_prefixo.isdigit():
            achados.append(_achado("ALTA", "NCM_INVALIDO", f"Prefixo de NCM '{r.ncm_prefixo}' não numérico", ref))
    # duas regras ativas com os mesmos filtros e prioridade: a escolha fica por ordem de cadastro
    chaves = Counter((r.operacao, r.prioridade, r.tipo_movimento_id, r.uf_destino, r.ncm_prefixo, r.grupo_estoque_id,
                      r.contribuinte) for r in regras)
    for chave, vezes in chaves.items():
        if vezes > 1:
            ids = [str(r.id) for r in regras if (r.operacao, r.prioridade, r.tipo_movimento_id, r.uf_destino,
                                                 r.ncm_prefixo, r.grupo_estoque_id, r.contribuinte) == chave]
            achados.append(_achado("MEDIA", "REGRAS_SOBREPOSTAS", f"{vezes} regras com os mesmos filtros e "
                                   f"prioridade ({', '.join(ids)}): a escolha depende da ordem de cadastro",
                                   None, "/fiscal/regras"))
    return achados


def auditar_documentos(db: Session, filial: Filial, inicio: date, fim: date) -> list[dict]:
    achados = []
    chaves_entrada = Counter()
    for operacao in ("SAIDA", "ENTRADA"):
        for mov in service._documentos(db, filial.id, operacao, inicio, fim):
            ref = f"{mov.tipo.codigo} nº {mov.numero or mov.id}"
            link = f"/movimentos/{mov.id}"
            if operacao == "SAIDA" and mov.tipo.emite_nfe and mov.status_nfe not in ("AUTORIZADA", "CANCELADA"):
                achados.append(_achado("ALTA", "NFE_NAO_AUTORIZADA",
                                       f"Documento concluído com NF-e em '{mov.status_nfe}'", ref, link))
            if operacao == "ENTRADA" and mov.tipo.documento_terceiro:
                if not mov.chave_acesso:
                    achados.append(_achado("MEDIA", "ENTRADA_SEM_CHAVE", "Nota de terceiro sem chave de acesso",
                                           ref, link))
                else:
                    chaves_entrada[mov.chave_acesso] += 1
            uf_parceiro = mov.parceiro.uf if mov.parceiro else filial.uf
            interestadual = uf_parceiro != filial.uf
            for it in mov.itens:
                produto = it.produto
                if not produto.ncm or len(produto.ncm) != 8 or not produto.ncm.isdigit():
                    achados.append(_achado("ALTA", "NCM_INVALIDO", f"Item {it.item} ({produto.codigo}) com NCM "
                                           f"'{produto.ncm or ''}'", ref, link))
                if it.cfop:
                    primeiro = it.cfop[0]
                    esperado = ("6" if interestadual else "5") if operacao == "SAIDA" else ("2" if interestadual else "1")
                    if primeiro not in ("3", "7") and primeiro != esperado:
                        achados.append(_achado("ALTA", "CFOP_UF", f"Item {it.item}: CFOP {it.cfop} incompatível com "
                                               f"operação {'interestadual' if interestadual else 'interna'}", ref, link))
                if it.cst_icms in calculo.CST_TRIBUTADOS and it.valor_icms == 0 and filial.crt == 3:
                    achados.append(_achado("MEDIA", "CST_TRIBUTADO_SEM_ICMS", f"Item {it.item}: CST {it.cst_icms} "
                                           "tributado com ICMS zero", ref, link))
            if (operacao == "SAIDA" and interestadual and mov.parceiro and mov.parceiro.consumidor_final
                    and mov.parceiro.contribuinte_icms == 9 and filial.crt == 3 and mov.valor_difal == 0
                    and mov.valor_icms > 0):
                achados.append(_achado("ALTA", "DIFAL_AUSENTE", "Venda interestadual a consumidor final não "
                                       "contribuinte sem DIFAL", ref, link))
            if mov.status_nfe == "CANCELADA" and mov.data_autorizacao and mov.data_cancelamento and \
                    mov.data_cancelamento - mov.data_autorizacao > timedelta(hours=24):
                achados.append(_achado("MEDIA", "CANCELAMENTO_EXTEMPORANEO", "NF-e cancelada após 24 horas da "
                                       "autorização (verificar se houve autorização extemporânea)", ref, link))
    for chave, vezes in chaves_entrada.items():
        if vezes > 1:
            achados.append(_achado("ALTA", "ENTRADA_DUPLICADA", f"Chave {chave} lançada {vezes} vezes", chave))
    return achados


def auditar(db: Session, filial: Filial, inicio: date, fim: date) -> dict:
    if fim < inicio:
        raise RegraNegocio("Data final anterior à inicial")
    achados = auditar_regras(db) + auditar_documentos(db, filial, inicio, fim)
    for cert in db.scalars(select(CertificadoDigital).where(CertificadoDigital.ativo,
                                                            CertificadoDigital.filial_id == filial.id)):
        if cert.valido_ate <= date.today() + timedelta(days=30):
            achados.append(_achado("ALTA", "CERTIFICADO_VENCENDO", f"Certificado digital vence em "
                                   f"{cert.valido_ate:%d/%m/%Y}", cert.titular, "/fiscal/certificados"))
    return {"filial_id": filial.id, "periodo": {"de": inicio, "ate": fim}, "total": len(achados),
            "por_severidade": dict(Counter(a["severidade"] for a in achados)), "achados": achados}


# ---- painel --------------------------------------------------------------------------------

def painel(db: Session, filial: Filial, ano: int, mes: int) -> dict:
    from app.modules.movimentos.models import Movimento
    inicio, fim = date(ano, mes, 1), ultimo_dia_mes(ano, mes)
    notas = dict(db.execute(select(Movimento.status_nfe, func.count()).where(
        Movimento.filial_id == filial.id, Movimento.data_emissao.between(inicio, fim),
        Movimento.status_nfe != "NAO_SE_APLICA").group_by(Movimento.status_nfe)).all())
    apuracoes = {imp: service.apurar(db, filial, imp, ano, mes) for imp in ("ICMS", "ICMS_ST", "IPI", "PIS", "COFINS")}
    saidas = service._documentos(db, filial.id, "SAIDA", inicio, fim)
    entradas = service._documentos(db, filial.id, "ENTRADA", inicio, fim)
    auditoria = auditar(db, filial, inicio, fim)
    return {
        "periodo": f"{mes:02d}/{ano}", "notas_por_situacao": notas,
        "faturamento": q(sum((m.valor_total for m in saidas), ZERO)),
        "entradas": q(sum((m.valor_total for m in entradas), ZERO)),
        "difal": q(sum((m.valor_difal + m.valor_fcp_destino for m in saidas), ZERO)),
        "apuracao": {imp: {"debitos": a["debitos"], "creditos": a["creditos"], "a_recolher": a["a_recolher"],
                           "saldo_credor": a["saldo_credor_transportar"], "fechada": a["fechada"]}
                     for imp, a in apuracoes.items()},
        "pendencias_auditoria": auditoria["por_severidade"],
    }
