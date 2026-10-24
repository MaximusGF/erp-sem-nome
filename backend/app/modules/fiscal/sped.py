"""Geração dos arquivos do SPED a partir dos documentos e da apuração do ERP (Atlas ERP-0149 e ERP-0150).

EFD ICMS/IPI: blocos 0, B, C (C100/C170/C190), D, E (E100/E110/E116 e E500/E510/E520 para contribuinte de IPI),
G, H, K, 1 e 9. EFD-Contribuições: blocos 0, A, C (C010/C100/C170), D, F, I, M (M100/M105, M200/M210, M500/M505,
M600/M610) e 9.

O arquivo segue o leiaute do Guia Prático (campos separados por "|", datas DDMMAAAA, decimais com vírgula) e
fecha a contagem do bloco 9. Ele **precisa ser validado no PVA da Receita** antes da transmissão: versão do
leiaute (`cod_ver`), cadastro do contabilista, inventário (bloco H em fevereiro), CIAP (G) e produção (K) não são
gerados pelo ERP e entram com indicador "sem dados".
"""
from collections import Counter, OrderedDict, defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q, ultimo_dia_mes
from app.modules.core.models import Filial
from app.modules.fiscal import service


def _d(v: Decimal | None, casas: int = 2) -> str:
    if v is None:
        return ""
    return f"{q(Decimal(v), casas):.{casas}f}".replace(".", ",")


def _dt(v: date | None) -> str:
    return v.strftime("%d%m%Y") if v else ""


def _t(v) -> str:
    return "" if v is None else str(v).replace("|", " ").replace("\n", " ").strip()


class Arquivo:
    def __init__(self) -> None:
        self.linhas: list[str] = []
        self.contagem: Counter = Counter()

    def reg(self, *campos) -> None:
        registro = str(campos[0])
        self.linhas.append("|" + "|".join(_t(c) for c in campos) + "|")
        self.contagem[registro] += 1

    def qtd_bloco(self, letra: str) -> int:
        return sum(n for r, n in self.contagem.items() if r[0] == letra)

    def fechar_bloco(self, letra: str) -> None:
        self.reg(f"{letra}990", self.qtd_bloco(letra) + 1)

    def bloco_vazio(self, letra: str) -> None:
        self.reg(f"{letra}001", 1)
        self.fechar_bloco(letra)

    def bloco_9(self) -> str:
        self.reg("9001", 0)
        registros = list(self.contagem) + ["9900", "9990", "9999"]
        tipos = list(OrderedDict.fromkeys(registros))
        for r in tipos:
            qtd = self.contagem[r] + (1 if r in ("9990", "9999") else 0)
            if r == "9900":
                qtd = len(tipos)
            self.reg("9900", r, qtd)
        self.reg("9990", self.qtd_bloco("9") + 2)
        self.reg("9999", len(self.linhas) + 1)
        return "\r\n".join(self.linhas) + "\r\n"


def _participante(p) -> str:
    return f"P{p.id}"


def _cadastros(arq: Arquivo, documentos, contabilista: dict | None, com_unidades: bool = True) -> None:
    participantes, produtos, unidades = OrderedDict(), OrderedDict(), OrderedDict()
    for mov in documentos:
        if mov.parceiro:
            participantes[mov.parceiro.id] = mov.parceiro
        for it in mov.itens:
            produtos[it.produto.id] = it.produto
            unidades[(it.produto.unidade or "UN").upper()] = True
    if contabilista:
        arq.reg("0100", contabilista.get("nome"), contabilista.get("cpf"), contabilista.get("crc"),
                contabilista.get("cnpj"), contabilista.get("cep"), contabilista.get("endereco"),
                contabilista.get("numero"), "", contabilista.get("bairro"), contabilista.get("telefone"), "",
                contabilista.get("email"), contabilista.get("codigo_municipio"))
    for p in participantes.values():
        pj = len(p.cpf_cnpj or "") == 14
        arq.reg("0150", _participante(p), p.nome[:100], "01058", p.cpf_cnpj if pj else "",
                "" if pj else p.cpf_cnpj, p.inscricao_estadual or "", p.codigo_ibge or "", p.inscricao_suframa or "",
                p.logradouro or "", p.numero or "", p.complemento or "", p.bairro or "")
    if com_unidades:
        for u in unidades:
            arq.reg("0190", u, u)
    for pr in produtos.values():
        arq.reg("0200", pr.codigo, pr.descricao[:200], getattr(pr, "ean", None) or "", "",
                (pr.unidade or "UN").upper(), "00" if pr.controla_estoque else "09", pr.ncm or "", "", "",
                "", "", getattr(pr, "cest", None) or "")


def _cod_sit(mov) -> str:
    return "02" if mov.status_nfe == "CANCELADA" or mov.status == "CANCELADO" else "00"


def _documentos(db: Session, filial: Filial, inicio: date, fim: date):
    saidas = service._documentos(db, filial.id, "SAIDA", inicio, fim, incluir_cancelados=True)
    entradas = service._documentos(db, filial.id, "ENTRADA", inicio, fim, incluir_cancelados=True)
    return [("1", m) for m in saidas] + [("0", m) for m in entradas]


def efd_icms_ipi(db: Session, filial: Filial, ano: int, mes: int, cod_ver: str = "020",
                 contabilista: dict | None = None, finalidade: str = "0") -> str:
    if filial.crt in (1, 2):
        raise RegraNegocio("Filial do Simples Nacional não entrega EFD ICMS/IPI (salvo exigência da UF)")
    inicio, fim = date(ano, mes, 1), ultimo_dia_mes(ano, mes)
    docs = _documentos(db, filial, inicio, fim)
    arq = Arquivo()
    arq.reg("0000", cod_ver, finalidade, _dt(inicio), _dt(fim), filial.razao_social[:100], filial.cnpj, "", filial.uf,
            filial.inscricao_estadual or "", filial.codigo_ibge, filial.inscricao_municipal or "", "", "A",
            "1" if not filial.contribuinte_ipi else "0")
    arq.reg("0001", 0)
    arq.reg("0005", filial.nome_fantasia or filial.razao_social[:60], filial.cep or "", filial.logradouro or "",
            filial.numero or "", filial.complemento or "", filial.bairro or "", filial.telefone or "", "",
            filial.email or "")
    _cadastros(arq, [m for _, m in docs], contabilista)
    arq.fechar_bloco("0")
    arq.bloco_vazio("B")

    arq.reg("C001", 0 if docs else 1)
    for ind_oper, mov in docs:
        sit = _cod_sit(mov)
        emissao_propria = not mov.tipo.documento_terceiro
        if sit == "02":
            arq.reg("C100", ind_oper, "0" if emissao_propria else "1", "", mov.tipo.modelo or "55", sit,
                    mov.serie or "", mov.numero or "", mov.chave_acesso or "", *([""] * 21))
            continue
        arq.reg("C100", ind_oper, "0" if emissao_propria else "1",
                _participante(mov.parceiro) if mov.parceiro else "", mov.tipo.modelo or "55", sit, mov.serie or "",
                mov.numero or "", mov.chave_acesso or "", _dt(mov.data_emissao), _dt(mov.data_entrada_saida),
                _d(mov.valor_total), "1" if mov.condicao_pagamento_id else "0", _d(mov.valor_desconto), _d(ZERO),
                _d(mov.valor_produtos), str(mov.modalidade_frete), _d(mov.valor_frete), _d(mov.valor_seguro),
                _d(mov.valor_outras), _d(mov.bc_icms), _d(mov.valor_icms), _d(mov.bc_icms_st), _d(mov.valor_icms_st),
                _d(mov.valor_ipi), _d(mov.valor_pis), _d(mov.valor_cofins), _d(ZERO), _d(ZERO))
        if not emissao_propria:  # C170 só para documentos de terceiros (entradas)
            for it in mov.itens:
                arq.reg("C170", it.item, it.produto.codigo, "", _d(it.quantidade, 5), (it.produto.unidade or "UN").upper(),
                        _d(it.valor_bruto), _d(it.valor_desconto), "0", it.cst_icms or "", it.cfop or "", "",
                        _d(it.bc_icms), _d(it.aliq_icms), _d(it.valor_icms), _d(it.bc_icms_st), _d(it.aliq_icms_st),
                        _d(it.valor_icms_st), "0", it.cst_ipi or "", "", _d(it.bc_ipi), _d(it.aliq_ipi), _d(it.valor_ipi),
                        it.cst_pis or "", _d(it.bc_pis), _d(it.aliq_pis, 4), "", "", _d(it.valor_pis),
                        it.cst_cofins or "", _d(it.bc_cofins), _d(it.aliq_cofins, 4), "", "", _d(it.valor_cofins), "", "")
        analitico: OrderedDict = OrderedDict()
        for it in mov.itens:
            chave = (it.cst_icms or "", it.cfop or "", q(it.aliq_icms or ZERO))
            a = analitico.setdefault(chave, Counter())
            a["opr"] += it.valor_total
            a["bc"] += it.bc_icms
            a["icms"] += it.valor_icms
            a["bc_st"] += it.bc_icms_st
            a["st"] += it.valor_icms_st
            a["ipi"] += it.valor_ipi
        for (cst, cfop, aliq), a in analitico.items():
            arq.reg("C190", cst, cfop, _d(aliq), _d(a["opr"]), _d(a["bc"]), _d(a["icms"]), _d(a["bc_st"]),
                    _d(a["st"]), _d(ZERO), _d(a["ipi"]), "")
    arq.fechar_bloco("C")
    arq.bloco_vazio("D")

    icms = service.apurar(db, filial, "ICMS", ano, mes)
    arq.reg("E001", 0)
    arq.reg("E100", _dt(inicio), _dt(fim))
    saldo_apurado = q(icms["debitos"] + icms["ajustes_debito"] - icms["creditos"] - icms["ajustes_credito"]
                      - icms["saldo_credor_anterior"])
    arq.reg("E110", _d(icms["debitos"]), _d(ZERO), _d(icms["ajustes_debito"]), _d(ZERO), _d(icms["creditos"]),
            _d(ZERO), _d(icms["ajustes_credito"]), _d(ZERO), _d(icms["saldo_credor_anterior"]),
            _d(max(saldo_apurado, ZERO)), _d(icms["deducoes"]), _d(icms["a_recolher"]),
            _d(icms["saldo_credor_transportar"]), _d(ZERO))
    if icms["a_recolher"] > 0:
        venc = date(ano + (mes // 12), mes % 12 + 1, 9)
        arq.reg("E116", "000", _d(icms["a_recolher"]), _dt(venc), "", "", "", "", "", f"{mes:02d}{ano}")
    if filial.contribuinte_ipi:
        ipi = service.apurar(db, filial, "IPI", ano, mes)
        arq.reg("E500", "0", _dt(inicio), _dt(fim))
        arq.reg("E520", _d(ipi["saldo_credor_anterior"]), _d(ipi["debitos"]), _d(ipi["creditos"]),
                _d(ipi["ajustes_debito"]), _d(ipi["ajustes_credito"]), _d(ipi["saldo_credor_transportar"]),
                _d(ipi["a_recolher"]))
    arq.fechar_bloco("E")
    for bloco in ("G", "H", "K"):
        arq.bloco_vazio(bloco)
    arq.reg("1001", 0)
    arq.reg("1010", *(["N"] * 13))
    arq.fechar_bloco("1")
    return arq.bloco_9()


def efd_contribuicoes(db: Session, filial: Filial, ano: int, mes: int, cod_ver: str = "006",
                      contabilista: dict | None = None) -> str:
    if filial.crt in (1, 2):
        raise RegraNegocio("Filial do Simples Nacional não entrega EFD-Contribuições")
    inicio, fim = date(ano, mes, 1), ultimo_dia_mes(ano, mes)
    docs = _documentos(db, filial, inicio, fim)
    nao_cumulativo = filial.regime_pis_cofins == "NAO_CUMULATIVO"
    arq = Arquivo()
    arq.reg("0000", cod_ver, "0", "", "", _dt(inicio), _dt(fim), filial.razao_social[:100], filial.cnpj, filial.uf,
            filial.codigo_ibge, "", "00", "2")
    arq.reg("0001", 0)
    if contabilista:
        arq.reg("0100", contabilista.get("nome"), contabilista.get("cpf"), contabilista.get("crc"),
                contabilista.get("cnpj"), contabilista.get("cep"), contabilista.get("endereco"),
                contabilista.get("numero"), "", contabilista.get("bairro"), contabilista.get("telefone"), "",
                contabilista.get("email"), contabilista.get("codigo_municipio"))
    arq.reg("0110", "1" if nao_cumulativo else "2", "1" if nao_cumulativo else "", "1", "" if nao_cumulativo else "1")
    arq.reg("0140", "", filial.razao_social[:100], filial.cnpj, filial.uf, filial.inscricao_estadual or "",
            filial.codigo_ibge, filial.inscricao_municipal or "", "")
    _cadastros(arq, [m for _, m in docs], None)
    arq.fechar_bloco("0")
    arq.bloco_vazio("A")
    arq.reg("C001", 0 if docs else 1)
    if docs:
        arq.reg("C010", filial.cnpj, "2")
    for ind_oper, mov in docs:
        sit = _cod_sit(mov)
        emissao_propria = not mov.tipo.documento_terceiro
        if sit == "02":
            arq.reg("C100", ind_oper, "0" if emissao_propria else "1", "", mov.tipo.modelo or "55", sit,
                    mov.serie or "", mov.numero or "", mov.chave_acesso or "", *([""] * 21))
            continue
        arq.reg("C100", ind_oper, "0" if emissao_propria else "1",
                _participante(mov.parceiro) if mov.parceiro else "", mov.tipo.modelo or "55", sit, mov.serie or "",
                mov.numero or "", mov.chave_acesso or "", _dt(mov.data_emissao), _dt(mov.data_entrada_saida),
                _d(mov.valor_total), "1" if mov.condicao_pagamento_id else "0", _d(mov.valor_desconto), _d(ZERO),
                _d(mov.valor_produtos), str(mov.modalidade_frete), _d(mov.valor_frete), _d(mov.valor_seguro),
                _d(mov.valor_outras), _d(mov.bc_icms), _d(mov.valor_icms), _d(mov.bc_icms_st), _d(mov.valor_icms_st),
                _d(mov.valor_ipi), _d(mov.valor_pis), _d(mov.valor_cofins), _d(ZERO), _d(ZERO))
        for it in mov.itens:
            arq.reg("C170", it.item, it.produto.codigo, "", _d(it.quantidade, 5), (it.produto.unidade or "UN").upper(),
                    _d(it.valor_bruto), _d(it.valor_desconto), "0", it.cst_icms or "", it.cfop or "", "",
                    _d(it.bc_icms), _d(it.aliq_icms), _d(it.valor_icms), _d(it.bc_icms_st), _d(it.aliq_icms_st),
                    _d(it.valor_icms_st), "0", it.cst_ipi or "", "", _d(it.bc_ipi), _d(it.aliq_ipi), _d(it.valor_ipi),
                    it.cst_pis or "", _d(it.bc_pis), _d(it.aliq_pis, 4), "", "", _d(it.valor_pis),
                    it.cst_cofins or "", _d(it.bc_cofins), _d(it.aliq_cofins, 4), "", "", _d(it.valor_cofins), "")
    arq.fechar_bloco("C")
    for bloco in ("D", "F", "I"):
        arq.bloco_vazio(bloco)
    pis, cofins = service.apurar(db, filial, "PIS", ano, mes), service.apurar(db, filial, "COFINS", ano, mes)
    _bloco_m(arq, db, filial, ano, mes, docs, pis, cofins, nao_cumulativo)
    arq.fechar_bloco("M")
    arq.reg("1001", 1)
    arq.fechar_bloco("1")
    return arq.bloco_9()


def conferir(conteudo: str) -> dict:
    """Confere a estrutura: cada linha delimitada, contagem do 9900 e total do 9999 batendo com o arquivo."""
    linhas = [l for l in conteudo.split("\r\n") if l]
    erros = []
    if not linhas or not linhas[0].startswith("|0000|"):
        erros.append("Arquivo não começa com o registro 0000")
    contagem = Counter(l.split("|")[1] for l in linhas if l.startswith("|"))
    declarados = {l.split("|")[2]: int(l.split("|")[3]) for l in linhas if l.startswith("|9900|")}
    for reg, qtd in contagem.items():
        if declarados.get(reg) != qtd:
            erros.append(f"Registro {reg}: {qtd} no arquivo, {declarados.get(reg)} no 9900")
    ultimo = linhas[-1].split("|") if linhas else []
    if len(ultimo) < 3 or ultimo[1] != "9999" or int(ultimo[2]) != len(linhas):
        erros.append("Total do 9999 não confere com o número de linhas")
    for l in linhas:
        if not (l.startswith("|") and l.endswith("|")):
            erros.append(f"Linha sem delimitação: {l[:40]}")
            break
    return {"linhas": len(linhas), "registros": dict(contagem), "valido": not erros, "erros": erros}


def _bloco_m(arq: "Arquivo", db: Session, filial: Filial, ano: int, mes: int, docs, pis: dict, cofins: dict,
             nao_cumulativo: bool) -> None:
    """Créditos (M100/M105, M500/M505), contribuição (M200/M210, M600/M610).

    O crédito descontado no mês é limitado à contribuição; o que sobra fica como saldo (SLD_CRED) e vai para o mês
    seguinte pelo saldo credor da apuração."""
    from app.modules.fiscal import creditos
    bases = creditos.base_pis_cofins(db, filial, ano, mes) if nao_cumulativo else []
    receitas = defaultdict(lambda: {"receita": ZERO, "base": ZERO, "pis": ZERO, "cofins": ZERO})
    for ind_oper, mov in docs:
        if ind_oper != "1" or mov.status == "CANCELADO":
            continue
        for it in mov.itens:
            if it.valor_pis or it.valor_cofins:
                r = receitas[(it.aliq_pis, it.aliq_cofins)]
                r["receita"] += it.valor_total
                r["base"] += it.bc_pis
                r["pis"] += it.valor_pis
                r["cofins"] += it.valor_cofins
    arq.reg("M001", 0)
    for imposto, a, reg_cred, reg_det, reg_cont, reg_cont_det in (("PIS", pis, "M100", "M105", "M200", "M210"),
                                                                    ("COFINS", cofins, "M500", "M505", "M600", "M610")):
        chave_cred = "credito_pis" if imposto == "PIS" else "credito_cofins"
        chave_aliq = "aliq_pis" if imposto == "PIS" else "aliq_cofins"
        chave_cst = "cst_pis" if imposto == "PIS" else "cst_cofins"
        contribuicao = q(a["debitos"] + a["ajustes_debito"])
        disponivel_mes = contribuicao
        total_desc = ZERO
        por_aliquota = defaultdict(list)
        for b in bases:
            por_aliquota[b[chave_aliq]].append(b)
        ajuste_cred = a["ajustes_credito"]
        for aliq, grupo in sorted(por_aliquota.items()):
            credito = q(sum((g[chave_cred] for g in grupo), ZERO))
            base = q(sum((g["base"] for g in grupo), ZERO))
            acres, ajuste_cred = ajuste_cred, ZERO  # ajustes de crédito entram no primeiro M100/M500
            disp = credito + acres
            desc = min(disp, disponivel_mes)
            disponivel_mes -= desc
            total_desc += desc
            arq.reg(reg_cred, "101", "0", _d(base), _d(aliq, 4), "", "", _d(credito), _d(acres), _d(ZERO), _d(ZERO),
                    _d(disp), "0" if desc == disp else "1", _d(desc), _d(disp - desc))
            for g in grupo:
                arq.reg(reg_det, g["natureza"], g[chave_cst], _d(g["base_total"]), _d(ZERO), _d(g["base_total"]),
                        _d(g["base"]), "", "", "")
        anterior = a["saldo_credor_anterior"] if nao_cumulativo else ZERO
        desc_ant = min(anterior, disponivel_mes)
        devida = contribuicao - total_desc - desc_ant
        recolher = max(ZERO, devida - a["deducoes"])
        if nao_cumulativo:
            arq.reg(reg_cont, _d(contribuicao), _d(total_desc), _d(desc_ant), _d(devida), _d(ZERO), _d(a["deducoes"]),
                    _d(recolher), _d(ZERO), _d(ZERO), _d(ZERO), _d(ZERO), _d(recolher))
        else:
            arq.reg(reg_cont, _d(ZERO), _d(ZERO), _d(ZERO), _d(ZERO), _d(ZERO), _d(ZERO), _d(ZERO),
                    _d(contribuicao), _d(ZERO), _d(a["deducoes"]), _d(recolher), _d(recolher))
        ajuste_deb = a["ajustes_debito"]
        for (aliq_p, aliq_c), r in sorted(receitas.items()):
            aliq = aliq_p if imposto == "PIS" else aliq_c
            valor = q(r["pis"] if imposto == "PIS" else r["cofins"])
            acres, ajuste_deb = ajuste_deb, ZERO
            arq.reg(reg_cont_det, "01" if nao_cumulativo else "51", _d(r["receita"]), _d(r["base"]), _d(ZERO),
                    _d(ZERO), _d(r["base"]), _d(aliq, 4), "", "", _d(valor), _d(acres), _d(ZERO), _d(ZERO), _d(ZERO),
                    _d(valor + acres))
