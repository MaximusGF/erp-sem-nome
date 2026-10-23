"""Eventos da EFD-Reinf a partir das retenções registradas (Atlas ERP-0151).

- R-2010 (serviços tomados com retenção de INSS): um evento por prestador, com as notas do mês.
- R-4020 (pagamentos a pessoa jurídica com retenção de IR e CSRF): um evento por beneficiário e natureza.

O XML segue a estrutura do leiaute 2.1.x. Assinatura (SHA-256, atributo `id`) e transmissão pela API da Reinf
dependem do certificado da empresa e ficam fora deste gerador; o arquivo serve para conferência e para o
transmissor. O código Reinf (natRend / tpServico) vem da regra de retenção.
"""
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from xml.sax.saxutils import escape

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.core.models import Filial
from app.modules.financeiro.models import Titulo
from app.modules.fiscal.models import RegraRetencao, RetencaoAplicada

NS_2010 = "http://www.reinf.esocial.gov.br/schemas/evtTomadorServicos/v2_01_02"
NS_4020 = "http://www.reinf.esocial.gov.br/schemas/evt4020PagtoBeneficiarioPJ/v2_01_02"


def _v(valor: Decimal) -> str:
    return f"{q(valor):.2f}".replace(".", ",")


def _id_evento(cnpj: str, quando: datetime, seq: int) -> str:
    return f"ID1{cnpj.zfill(14)}{quando:%Y%m%d%H%M%S}{seq:05d}"


def _ide(competencia: str, ambiente: int) -> str:
    return (f"<ideEvento><indRetif>1</indRetif><perApur>{competencia}</perApur><tpAmb>{ambiente}</tpAmb>"
            f"<procEmi>1</procEmi><verProc>ERP-1.0</verProc></ideEvento>")


def gerar(db: Session, filial: Filial, competencia: str, ambiente: int = 2) -> list[dict]:
    retencoes = db.execute(select(RetencaoAplicada, Titulo, RegraRetencao)
                           .join(Titulo, Titulo.id == RetencaoAplicada.titulo_id)
                           .join(RegraRetencao, RegraRetencao.id == RetencaoAplicada.regra_id)
                           .where(RetencaoAplicada.competencia == competencia, RetencaoAplicada.estornada.is_(False),
                                  RetencaoAplicada.dispensada.is_(False), Titulo.filial_id == filial.id)).all()
    if not retencoes:
        raise RegraNegocio(f"Nenhuma retenção na competência {competencia}")
    agora = datetime.now()
    contri = f"<ideContri><tpInsc>1</tpInsc><nrInsc>{filial.cnpj[:8]}</nrInsc></ideContri>"
    eventos, seq = [], 0

    inss: dict[int, list] = defaultdict(list)
    ir: dict[tuple, list] = defaultdict(list)
    for ret, titulo, regra in retencoes:
        if ret.tributo == "INSS":
            inss[titulo.parceiro_id].append((ret, titulo, regra))
        else:
            ir[(titulo.parceiro_id, regra.codigo_reinf or "")].append((ret, titulo, regra))

    for _, itens in inss.items():
        seq += 1
        prestador = itens[0][1].parceiro
        ident = _id_evento(filial.cnpj, agora, seq)
        notas, bruto, base, retido = [], ZERO, ZERO, ZERO
        for ret, titulo, regra in itens:
            bruto += titulo.valor
            base += ret.base
            retido += ret.valor
            notas.append(f"<nfs><serie>{escape(titulo.prefixo or '0')}</serie><numDocto>{escape(titulo.numero)}</numDocto>"
                         f"<dtEmissaoNF>{titulo.emissao:%Y-%m-%d}</dtEmissaoNF><vlrBruto>{_v(titulo.valor)}</vlrBruto>"
                         f"<infoTpServ><tpServico>{regra.codigo_reinf or ''}</tpServico><vlrBaseRet>{_v(ret.base)}"
                         f"</vlrBaseRet><vlrRetencao>{_v(ret.valor)}</vlrRetencao></infoTpServ></nfs>")
        xml = (f'<Reinf xmlns="{NS_2010}"><evtServTom id="{ident}">{_ide(competencia, ambiente)}{contri}'
               f"<infoServTom><ideEstabObra><tpInscEstab>1</tpInscEstab><nrInscEstab>{filial.cnpj}</nrInscEstab>"
               f"<indObra>0</indObra><idePrestServ><cnpjPrestador>{prestador.cpf_cnpj}</cnpjPrestador>"
               f"<vlrTotalBruto>{_v(bruto)}</vlrTotalBruto><vlrTotalBaseRet>{_v(base)}</vlrTotalBaseRet>"
               f"<vlrTotalRetPrinc>{_v(retido)}</vlrTotalRetPrinc><indCPRB>0</indCPRB>{''.join(notas)}"
               f"</idePrestServ></ideEstabObra></infoServTom></evtServTom></Reinf>")
        eventos.append({"evento": "R-2010", "id": ident, "beneficiario": prestador.nome, "valor_retido": q(retido),
                        "xml": xml})

    for (parceiro_id, nat_rend), itens in ir.items():
        seq += 1
        beneficiario = itens[0][1].parceiro
        ident = _id_evento(filial.cnpj, agora, seq)
        por_titulo: dict[int, dict] = {}
        for ret, titulo, regra in itens:
            d = por_titulo.setdefault(titulo.id, {"titulo": titulo, "ir": ZERO, "base_ir": ZERO, "csrf": ZERO,
                                                  "base_csrf": ZERO})
            if ret.tributo == "IRRF":
                d["ir"] += ret.valor
                d["base_ir"] = ret.base
            else:
                d["csrf"] += ret.valor
                d["base_csrf"] = ret.base
        pagamentos = "".join(
            f"<infoPgto><dtFG>{d['titulo'].emissao:%Y-%m-%d}</dtFG><vlrBruto>{_v(d['titulo'].valor)}</vlrBruto>"
            f"<retencoes><vlrBaseIR>{_v(d['base_ir'])}</vlrBaseIR><vlrIR>{_v(d['ir'])}</vlrIR>"
            f"<vlrBaseAgreg>{_v(d['base_csrf'])}</vlrBaseAgreg><vlrAgreg>{_v(d['csrf'])}</vlrAgreg></retencoes>"
            f"</infoPgto>" for d in por_titulo.values())
        xml = (f'<Reinf xmlns="{NS_4020}"><evtRetPJ id="{ident}">{_ide(competencia, ambiente)}{contri}'
               f"<ideEstab><tpInscEstab>1</tpInscEstab><nrInscEstab>{filial.cnpj}</nrInscEstab>"
               f"<ideBenef><cnpjBenef>{beneficiario.cpf_cnpj}</cnpjBenef><idePgto><natRend>{nat_rend}</natRend>"
               f"{pagamentos}</idePgto></ideBenef></ideEstab></evtRetPJ></Reinf>")
        retido = sum((d["ir"] + d["csrf"] for d in por_titulo.values()), ZERO)
        eventos.append({"evento": "R-4020", "id": ident, "beneficiario": beneficiario.nome, "valor_retido": q(retido),
                        "xml": xml, "aviso": None if nat_rend else "Regra sem natureza de rendimento (natRend)"})
    return eventos
