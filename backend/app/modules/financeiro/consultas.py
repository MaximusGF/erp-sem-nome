"""Consulta unificada de títulos, agrupamentos para gráficos e importação de lançamentos."""
import csv
import io
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from openpyxl import load_workbook
from pydantic import ValidationError
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q, so_alfanumerico
from app.modules.cadastros.models import NaturezaFinanceira, Parceiro
from app.modules.contabil.models import CentroCusto
from app.modules.financeiro import service
from app.modules.financeiro.models import PENDENTES, TipoDocumento, Titulo
from app.modules.financeiro.schemas import TituloIn


def filtrar_titulos(db: Session, filiais: list[int], f: dict):
    stmt = select(Titulo).join(Titulo.parceiro).where(Titulo.filial_id.in_(filiais))
    if f.get("tipo"):
        stmt = stmt.where(Titulo.tipo == f["tipo"])
    status = [s for s in (f.get("status") or "").split(",") if s]
    if "PENDENTE" in status:
        status = [s for s in status if s != "PENDENTE"] + list(PENDENTES)
    if status:
        stmt = stmt.where(Titulo.status.in_(status))
    for campo, coluna in (("emissao", Titulo.emissao), ("vencimento", Titulo.vencimento),
                          ("previsao", Titulo.data_previsao_baixa), ("baixa", Titulo.data_baixa)):
        if f.get(f"{campo}_de"):
            stmt = stmt.where(coluna >= f[f"{campo}_de"])
        if f.get(f"{campo}_ate"):
            stmt = stmt.where(coluna <= f[f"{campo}_ate"])
    for campo in ("parceiro_id", "natureza_id", "tipo_documento_id", "centro_custo_id"):
        if f.get(campo):
            stmt = stmt.where(getattr(Titulo, campo) == f[campo])
    if f.get("valor_min") is not None:
        stmt = stmt.where(Titulo.valor >= f["valor_min"])
    if f.get("valor_max") is not None:
        stmt = stmt.where(Titulo.valor <= f["valor_max"])
    if f.get("vencidos"):
        stmt = stmt.where(Titulo.vencimento < date.today(), Titulo.status.in_(PENDENTES))
    if f.get("adiantamento") is not None:
        stmt = stmt.where(Titulo.adiantamento == f["adiantamento"])
    if f.get("q"):
        termo = f"%{f['q']}%"
        stmt = stmt.where(or_(Titulo.numero.ilike(termo), Titulo.historico.ilike(termo), Parceiro.nome.ilike(termo),
                              Parceiro.cpf_cnpj.ilike(termo), Titulo.numero_bancario.ilike(termo)))
    return stmt


AGRUPAMENTOS = ("status", "tipo", "natureza", "parceiro", "filial", "mes_vencimento", "mes_previsao", "mes_baixa",
                "mes_emissao", "tipo_documento")


def resumo(db: Session, filiais: list[int], f: dict, agrupar: str, clausula=None) -> dict:
    """Totais por grupo (para gráficos e relatórios)."""
    if agrupar not in AGRUPAMENTOS:
        raise RegraNegocio(f"Agrupamento inválido; use: {', '.join(AGRUPAMENTOS)}")
    naturezas = {n.id: f"{n.codigo} - {n.descricao}" for n in db.scalars(select(NaturezaFinanceira))}
    tipos_doc = {t.id: t.descricao for t in db.scalars(select(TipoDocumento))}
    grupos: dict[str, dict[str, Decimal]] = defaultdict(lambda: defaultdict(lambda: ZERO))
    stmt = filtrar_titulos(db, filiais, f)
    if clausula is not None:  # claude-2 — pentest PT05: o escopo por registro vale antes de agregar
        stmt = stmt.where(clausula)
    for t in db.scalars(stmt).unique():
        chave = {
            "status": t.status, "tipo": t.tipo, "natureza": naturezas.get(t.natureza_id, "(sem natureza)"),
            "parceiro": t.parceiro.nome, "filial": str(t.filial_id),
            "mes_vencimento": t.vencimento.strftime("%Y-%m"), "mes_previsao": t.data_previsao_baixa.strftime("%Y-%m"),
            "mes_baixa": t.data_baixa.strftime("%Y-%m") if t.data_baixa else "(não baixado)",
            "mes_emissao": t.emissao.strftime("%Y-%m"),
            "tipo_documento": tipos_doc.get(t.tipo_documento_id, "(sem tipo)"),
        }[agrupar]
        g = grupos[chave]
        g["quantidade"] += 1
        g["valor"] += t.valor
        g["saldo"] += t.saldo
        g["baixado"] += t.valor_baixado
        g["juros"] += t.juros_baixados + t.multa_baixada
        g["desconto"] += t.desconto_baixado
    linhas = [{"grupo": k, **{m: (int(v) if m == "quantidade" else q(v)) for m, v in vals.items()}}
              for k, vals in sorted(grupos.items())]
    total = {m: sum((linha[m] for linha in linhas), 0) for m in ("quantidade", "valor", "saldo", "baixado",
                                                                  "juros", "desconto")}
    return {"agrupamento": agrupar, "linhas": linhas, "total": total}


# ---- Importação ------------------------------------------------------------------

COLUNAS = ("tipo", "numero", "parcela", "cpf_cnpj", "emissao", "vencimento", "previsao_baixa", "valor",
           "natureza", "tipo_documento", "centro_custo", "historico")
OBRIGATORIAS = ("tipo", "numero", "cpf_cnpj", "vencimento", "valor")


def _ler_linhas(nome: str, conteudo: bytes) -> list[dict]:
    if nome.lower().endswith((".xlsx", ".xlsm")):
        ws = load_workbook(io.BytesIO(conteudo), read_only=True, data_only=True).active
        linhas = list(ws.iter_rows(values_only=True))
        if not linhas:
            return []
        cab = [str(c or "").strip().lower() for c in linhas[0]]
        return [dict(zip(cab, linha)) for linha in linhas[1:] if any(v not in (None, "") for v in linha)]
    texto = conteudo.decode("utf-8-sig", errors="replace")
    dialeto = csv.Sniffer().sniff(texto.splitlines()[0], delimiters=";,\t") if texto.strip() else csv.excel
    leitor = csv.DictReader(io.StringIO(texto), dialect=dialeto)
    return [{(k or "").strip().lower(): v for k, v in linha.items()} for linha in leitor
            if any((v or "").strip() for v in linha.values())]


def _data(v) -> date | None:
    if v in (None, ""):
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    texto = str(v).strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(texto, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"data inválida '{texto}' (use dd/mm/aaaa)")


def _decimal(v) -> Decimal:
    if isinstance(v, (int, float, Decimal)):
        return q(Decimal(str(v)))
    texto = str(v).strip().replace("R$", "").replace(" ", "")
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    try:
        return q(Decimal(texto))
    except InvalidOperation:
        raise ValueError(f"valor inválido '{v}'")


def importar(db: Session, filial_id: int, nome: str, conteudo: bytes, gravar: bool) -> dict:
    """Valida todas as linhas; só grava se nenhuma tiver erro (tudo ou nada)."""
    coligada_id = service.coligada_de(db, filial_id)
    linhas = _ler_linhas(nome, conteudo)
    if not linhas:
        raise RegraNegocio("Arquivo vazio")
    if len(linhas) > 5000:
        raise RegraNegocio("Máximo de 5.000 linhas por importação")
    faltando = [c for c in OBRIGATORIAS if c not in linhas[0]]
    if faltando:
        raise RegraNegocio(f"Colunas obrigatórias ausentes: {', '.join(faltando)}. Colunas aceitas: {', '.join(COLUNAS)}")
    naturezas = {n.codigo: n.id for n in db.scalars(select(NaturezaFinanceira).where(
        NaturezaFinanceira.coligada_id.is_(None) | (NaturezaFinanceira.coligada_id == coligada_id)))}
    tipos_doc = {t.codigo: t.id for t in db.scalars(select(TipoDocumento))}
    ccs = {c.codigo: c.id for c in db.scalars(select(CentroCusto).where(CentroCusto.coligada_id == coligada_id))}
    parceiros = {p.cpf_cnpj: p.id for p in db.scalars(select(Parceiro))}
    erros, validos, chaves = [], [], set()
    for n, linha in enumerate(linhas, start=2):
        try:
            tipo = str(linha.get("tipo") or "").strip().upper()
            tipo = {"R": "RECEBER", "P": "PAGAR", "REC": "RECEBER", "PAG": "PAGAR"}.get(tipo, tipo)
            doc = so_alfanumerico(str(linha.get("cpf_cnpj") or ""))
            if doc not in parceiros:
                raise ValueError(f"cliente/fornecedor {doc} não cadastrado")
            def codigo(campo, mapa, nome_campo):
                v = str(linha.get(campo) or "").strip()
                if not v:
                    return None
                if v not in mapa:
                    raise ValueError(f"{nome_campo} '{v}' não cadastrado")
                return mapa[v]
            dados = TituloIn(
                tipo=tipo, numero=str(linha["numero"]).strip(), parcela=int(linha.get("parcela") or 1),
                parceiro_id=parceiros[doc], emissao=_data(linha.get("emissao")) or date.today(),
                vencimento=_data(linha["vencimento"]), data_previsao_baixa=_data(linha.get("previsao_baixa")),
                valor=_decimal(linha["valor"]), natureza_id=codigo("natureza", naturezas, "natureza"),
                tipo_documento_id=codigo("tipo_documento", tipos_doc, "tipo de documento"),
                centro_custo_id=codigo("centro_custo", ccs, "centro de custo"),
                historico=(str(linha.get("historico") or "").strip() or None))
            chave = (dados.tipo, dados.numero, dados.parcela, dados.parceiro_id)
            if chave in chaves:
                raise ValueError("linha duplicada no arquivo")
            chaves.add(chave)
            existe = db.scalar(select(Titulo.id).where(Titulo.filial_id == filial_id, Titulo.tipo == dados.tipo, Titulo.prefixo == "",
                                                       Titulo.numero == dados.numero, Titulo.parcela == dados.parcela,
                                                       Titulo.parceiro_id == dados.parceiro_id))
            if existe:
                raise ValueError("título já existe no sistema")
            service._validar_titulo(db, filial_id, dados)
            validos.append(dados)
        except ValidationError as exc:
            erros.append({"linha": n, "erro": "; ".join(e["msg"].replace("Value error, ", "") for e in exc.errors())})
        except (ValueError, KeyError, RegraNegocio) as exc:
            erros.append({"linha": n, "erro": str(exc)})
    resultado = {"linhas": len(linhas), "validas": len(validos), "erros": erros, "importados": 0,
                 "total": q(sum((d.valor for d in validos), ZERO))}
    if gravar and not erros:
        for dados in validos:
            service.criar_titulo(db, filial_id, dados, origem="IMPORTACAO")
        resultado["importados"] = len(validos)
    return resultado
