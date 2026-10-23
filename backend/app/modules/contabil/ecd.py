"""ECD — Escrituração Contábil Digital (livro Diário geral, leiaute "G") e o diário em tela (ERP-0159).

Blocos 0, I (I010, I030 termo de abertura, I050/I051 plano e referencial, I100 centros de custo,
I150/I155 saldos mensais, I200/I250 lançamentos), J (J005, J100 balanço, J150 DRE, J900 termo de encerramento,
J930 signatários), K e 9. A autenticação é feita pelo envio ao SPED (recibo); o arquivo deve passar pelo PGE da
ECD antes. Versão do leiaute, NIRE e plano referencial vêm dos parâmetros informados na geração.
"""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q, ultimo_dia_mes
from app.modules.contabil import service as contabil
from app.modules.contabil.models import CentroCusto, Lancamento, PlanoConta
from app.modules.core.models import Coligada, Filial
from app.modules.fiscal.sped import Arquivo, _d, _dt

NATUREZA_ECD = {"ATIVO": "01", "PASSIVO": "02", "PATRIMONIO_LIQUIDO": "03", "RECEITA": "04", "CUSTO": "04",
                "DESPESA": "04"}


def diario(db: Session, coligada_id: int, inicio: date, fim: date) -> list[dict]:
    """Lançamentos em ordem cronológica com as partidas — o Diário em tela."""
    saida = []
    for lanc in db.scalars(select(Lancamento).where(Lancamento.coligada_id == coligada_id,
                                                    Lancamento.data.between(inicio, fim))
                           .order_by(Lancamento.data, Lancamento.numero)).unique():
        saida.append({"numero": lanc.numero, "data": lanc.data, "historico": lanc.historico, "origem": lanc.origem,
                      "estornado": lanc.estornado,
                      "partidas": [{"conta": f"{p.conta.codigo} - {p.conta.descricao}", "tipo": p.tipo, "valor": p.valor,
                                    "centro_custo_id": p.centro_custo_id} for p in lanc.partidas]})
    return saida


def _dc(valor) -> tuple[str, str]:
    return _d(abs(valor)), "D" if valor >= 0 else "C"


def gerar(db: Session, coligada_id: int, ano: int, *, cod_ver: str = "9.00", nire: str = "", municipio: str = "",
          plano_referencial: str = "1", contador: dict | None = None, responsavel: dict | None = None,
          numero_livro: int = 1) -> str:
    coligada = db.get(Coligada, coligada_id)
    matriz = db.scalars(select(Filial).where(Filial.coligada_id == coligada_id).order_by(Filial.codigo)).first()
    if matriz is None:
        raise RegraNegocio("Coligada sem filial cadastrada")
    if not contador or not responsavel:
        raise RegraNegocio("Informe o contador e o responsável legal (signatários do J930)")
    inicio, fim = date(ano, 1, 1), date(ano, 12, 31)
    contas = db.scalars(select(PlanoConta).where(PlanoConta.coligada_id == coligada_id).order_by(PlanoConta.codigo)).all()
    if not contas:
        raise RegraNegocio("Coligada sem plano de contas")
    arq = Arquivo()
    arq.reg("0000", "LECD", _dt(inicio), _dt(fim), coligada.razao_social[:100], coligada.cnpj, matriz.uf,
            matriz.inscricao_estadual or "", matriz.codigo_ibge, matriz.inscricao_municipal or "", "", "0",
            "0" if nire else "1", "0", "", "0", "0", "", "N", "N", "0", "0", plano_referencial)
    arq.reg("0001", 0)
    arq.reg("0007", "00", "")
    arq.fechar_bloco("0")

    arq.reg("I001", 0)
    arq.reg("I010", "G", cod_ver)
    arq.reg("I030", "TERMO DE ABERTURA", numero_livro, "DIARIO GERAL", "{QTD_LIN}", coligada.razao_social[:100],
            nire, coligada.cnpj, "", "", municipio or matriz.cidade, "")
    for c in contas:
        arq.reg("I050", _dt(inicio), NATUREZA_ECD.get(c.grupo, "09"), "A" if c.tipo == "ANALITICA" else "S",
                c.nivel, c.codigo, c.codigo_pai or "", c.descricao[:200])
        if c.tipo == "ANALITICA" and c.codigo_referencial:
            arq.reg("I051", "", c.codigo_referencial)
    for cc in db.scalars(select(CentroCusto).where(CentroCusto.coligada_id == coligada_id).order_by(CentroCusto.codigo)):
        arq.reg("I100", _dt(inicio), cc.codigo, cc.descricao)
    analiticas = [c for c in contas if c.tipo == "ANALITICA"]
    for mes in range(1, 13):
        ini_mes, fim_mes = date(ano, mes, 1), ultimo_dia_mes(ano, mes)
        antes = contabil._movimento_por_conta(db, coligada_id, None, None, date.fromordinal(ini_mes.toordinal() - 1))
        no_mes = contabil._movimento_por_conta(db, coligada_id, None, ini_mes, fim_mes)
        linhas = []
        for c in analiticas:
            d0, c0 = antes.get(c.id, (ZERO, ZERO))
            d1, c1 = no_mes.get(c.id, (ZERO, ZERO))
            inicial = q(d0 - c0)
            if inicial or d1 or c1:
                linhas.append((c, inicial, q(d1), q(c1), q(inicial + d1 - c1)))
        if not linhas:
            continue
        arq.reg("I150", _dt(ini_mes), _dt(fim_mes))
        for c, inicial, deb, cred, final in linhas:
            vi, di = _dc(inicial)
            vf, df = _dc(final)
            arq.reg("I155", c.codigo, "", vi, di, _d(deb), _d(cred), vf, df)
    for lanc in db.scalars(select(Lancamento).where(Lancamento.coligada_id == coligada_id,
                                                    Lancamento.data.between(inicio, fim))
                           .order_by(Lancamento.data, Lancamento.numero)).unique():
        total = sum((p.valor for p in lanc.partidas if p.tipo == "D"), ZERO)
        arq.reg("I200", lanc.numero, _dt(lanc.data), _d(total), "E" if lanc.origem == "APURACAO" else "N")
        for p in lanc.partidas:
            cc = p.centro_custo_id and db.get(CentroCusto, p.centro_custo_id)
            arq.reg("I250", p.conta.codigo, cc.codigo if cc else "", _d(p.valor), p.tipo, "", "",
                    (p.historico or lanc.historico)[:250], "")
    arq.fechar_bloco("I")

    arq.reg("J001", 0)
    arq.reg("J005", _dt(inicio), _dt(fim), "1", "")
    abertura = contabil._movimento_por_conta(db, coligada_id, None, None, date.fromordinal(inicio.toordinal() - 1))
    fechamento = contabil._movimento_por_conta(db, coligada_id, None, None, fim)
    for c in contas:
        if c.grupo not in ("ATIVO", "PASSIVO", "PATRIMONIO_LIQUIDO"):
            continue
        ids = [c.id] if c.tipo == "ANALITICA" else [a.id for a in analiticas if a.codigo.startswith(c.codigo + ".")]
        ini = sum((abertura.get(i, (ZERO, ZERO))[0] - abertura.get(i, (ZERO, ZERO))[1] for i in ids), ZERO)
        fin = sum((fechamento.get(i, (ZERO, ZERO))[0] - fechamento.get(i, (ZERO, ZERO))[1] for i in ids), ZERO)
        if not (ini or fin):
            continue
        vi, di = _dc(ini)
        vf, df = _dc(fin)
        arq.reg("J100", c.codigo, "T" if c.tipo == "SINTETICA" else "D", c.nivel, c.codigo_pai or "",
                "A" if c.grupo == "ATIVO" else "P", c.descricao[:200], vi, di, vf, df, "")
    dre = contabil.dre(db, coligada_id, inicio, fim)
    for ordem, linha in enumerate(dre["linhas"], start=1):
        valor = linha["valor"]
        arq.reg("J150", ordem, f"DRE{ordem:02d}", "T" if linha["total"] else "D", 1, "", linha["descricao"][:200],
                _d(ZERO), "C", _d(abs(valor)), "C" if valor >= 0 else "D", "R" if valor >= 0 else "D", "")
    arq.reg("J900", "TERMO DE ENCERRAMENTO", numero_livro, "DIARIO GERAL", coligada.razao_social[:100], "{QTD_LIN}",
            _dt(inicio), _dt(fim))
    arq.reg("J930", contador["nome"], contador["cpf"], "Contador", "900", "S", contador.get("email", ""),
            contador.get("telefone", ""), contador.get("uf_crc", ""), contador.get("crc", ""), "", "N")
    arq.reg("J930", responsavel["nome"], responsavel["cpf"], responsavel.get("qualificacao", "Administrador"),
            responsavel.get("codigo", "205"), "N", responsavel.get("email", ""), responsavel.get("telefone", ""),
            "", "", "", "S")
    arq.fechar_bloco("J")
    arq.bloco_vazio("K")
    conteudo = arq.bloco_9()
    total = len([l for l in conteudo.split("\r\n") if l])
    return conteudo.replace("{QTD_LIN}", str(total))
