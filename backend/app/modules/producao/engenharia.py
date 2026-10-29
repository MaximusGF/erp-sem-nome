"""Engenharia do produto: centros de trabalho, ficha técnica (BOM) multinível com versões, roteiro de fabricação,
explosão da estrutura, código de nível mais baixo e custo padrão por roll-up (ERP-0245, ERP-0246, ERP-0255)."""
import json
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import Produto
from app.modules.estoque import service as estoque
from app.modules.producao.models import (
    CentroTrabalho, CustoPadrao, FichaItem, FichaTecnica, OrdemProducao, Roteiro, RoteiroOperacao,
)
from app.modules.producao.service import (
    centro_custo_valido, centro_da_coligada, coligada_da_filial, evento, produto_valido,
)

CEM = Decimal(100)


# ---- centros de trabalho ----------------------------------------------------------------

def salvar_centro(db: Session, filial_id: int, dados, c: CentroTrabalho | None = None) -> CentroTrabalho:
    codigo = dados.codigo.strip().upper()
    repetido = db.scalar(select(CentroTrabalho).where(CentroTrabalho.filial_id == filial_id,
                                                      CentroTrabalho.codigo == codigo))
    if repetido is not None and repetido is not c:
        raise RegraNegocio(f"Já existe o centro de trabalho {codigo} na filial")
    valores = dados.model_dump()
    valores["codigo"] = codigo
    valores["dias_semana"] = "".join(sorted(set(dados.dias_semana)))
    valores["centro_custo_id"] = centro_custo_valido(db, dados.centro_custo_id, coligada_da_filial(db, filial_id))
    if c is None:
        c = CentroTrabalho(filial_id=filial_id)
        db.add(c)
    for campo, valor in valores.items():
        setattr(c, campo, valor)
    db.flush()
    return c


def capacidade_diaria(c: CentroTrabalho) -> Decimal:
    """Horas disponíveis num dia útil do centro: horas/dia × recursos × eficiência."""
    return q(Decimal(c.horas_dia) * c.recursos * Decimal(c.eficiencia) / CEM, 4)


def capacidade_periodo(c: CentroTrabalho, inicio: date, dias: int) -> Decimal:
    uteis = sum(1 for i in range(dias) if str((inicio + timedelta(days=i)).isoweekday()) in c.dias_semana)
    return capacidade_diaria(c) * uteis


# ---- ficha técnica (BOM) -------------------------------------------------------------------

def ficha_vigente(db: Session, coligada_id: int, produto_id: int, data: date | None = None) -> FichaTecnica | None:
    data = data or date.today()
    return db.scalar(select(FichaTecnica).where(
        FichaTecnica.coligada_id == coligada_id, FichaTecnica.produto_id == produto_id,
        FichaTecnica.status == "ATIVA", FichaTecnica.validade_inicio <= data,
        (FichaTecnica.validade_fim.is_(None)) | (FichaTecnica.validade_fim >= data)
    ).order_by(FichaTecnica.versao.desc()).limit(1))


def coeficiente(ficha: FichaTecnica, item: FichaItem) -> Decimal:
    """Consumo do componente por unidade do pai, com perda esperada e rendimento."""
    return (Decimal(item.quantidade) / Decimal(ficha.quantidade_base) * (1 + Decimal(item.perda_percentual) / CEM)
            / (Decimal(ficha.rendimento_esperado) / CEM))


def _contem(db: Session, coligada_id: int, produto_id: int, procurado: int, profundidade: int = 0) -> bool:
    """True se `procurado` aparece na estrutura ativa de `produto_id` (detecção de ciclo)."""
    if profundidade > 30:
        return True
    ficha = ficha_vigente(db, coligada_id, produto_id)
    if ficha is None:
        return False
    return any(i.componente_id == procurado or _contem(db, coligada_id, i.componente_id, procurado, profundidade + 1)
               for i in ficha.itens)


def _validar_itens(db: Session, coligada_id: int, produto_id: int, itens) -> None:
    vistos: set[int] = set()
    for n, it in enumerate(itens, start=1):
        comp = produto_valido(db, it.componente_id, coligada_id, f"Componente {n}")
        if comp.id == produto_id:
            raise RegraNegocio(f"Componente {n}: o produto acabado não pode ser componente de si mesmo")
        if comp.id in vistos:
            raise RegraNegocio(f"Componente {comp.codigo} repetido na ficha")
        vistos.add(comp.id)
        if it.substituto_id is not None:
            sub = produto_valido(db, it.substituto_id, coligada_id, f"Substituto do componente {n}")
            if sub.id in (comp.id, produto_id):
                raise RegraNegocio(f"Componente {n}: substituto inválido")
        if _contem(db, coligada_id, comp.id, produto_id):
            raise RegraNegocio(f"Estrutura circular: {comp.codigo} já usa o produto acabado na sua ficha técnica")


def salvar_ficha(db: Session, coligada_id: int, dados, ficha: FichaTecnica | None = None) -> FichaTecnica:
    if ficha is not None and ficha.status != "RASCUNHO":
        raise RegraNegocio("Só ficha em rascunho pode ser alterada: gere uma nova versão")
    produto = produto_valido(db, dados.produto_id, coligada_id, "Produto acabado")
    if ficha is not None and ficha.produto_id != produto.id:
        raise RegraNegocio("O produto acabado da ficha não pode ser trocado")
    if dados.validade_fim and dados.validade_fim < dados.validade_inicio:
        raise RegraNegocio("Validade final anterior à inicial")
    _validar_itens(db, coligada_id, produto.id, dados.itens)
    if ficha is None:
        versao = (db.scalar(select(func.max(FichaTecnica.versao)).where(
            FichaTecnica.coligada_id == coligada_id, FichaTecnica.produto_id == produto.id)) or 0) + 1
        ficha = FichaTecnica(coligada_id=coligada_id, produto_id=produto.id, versao=versao, status="RASCUNHO")
        db.add(ficha)
    for campo in ("validade_inicio", "validade_fim", "quantidade_base", "unidade", "rendimento_esperado",
                  "metodo_producao", "planta", "observacao"):
        setattr(ficha, campo, getattr(dados, campo))
    ficha.itens.clear()
    db.flush()
    for n, it in enumerate(dados.itens, start=1):
        ficha.itens.append(FichaItem(sequencia=n * 10, componente_id=it.componente_id, quantidade=it.quantidade,
                                     unidade=it.unidade, perda_percentual=it.perda_percentual,
                                     substituto_id=it.substituto_id))
    db.flush()
    evento(db, "FICHA", ficha.id, "Salva", f"Ficha {produto.codigo} v{ficha.versao} com {len(dados.itens)} componente(s)")
    return ficha


def ativar_ficha(db: Session, ficha: FichaTecnica) -> FichaTecnica:
    if ficha.status != "RASCUNHO":
        raise RegraNegocio(f"Ficha {ficha.status.lower()} não pode ser ativada")
    if not ficha.itens:
        raise RegraNegocio("Ficha sem componentes")
    for i in ficha.itens:
        if _contem(db, ficha.coligada_id, i.componente_id, ficha.produto_id):
            raise RegraNegocio("Estrutura circular: um componente já usa o produto acabado")
    for outra in db.scalars(select(FichaTecnica).where(
            FichaTecnica.coligada_id == ficha.coligada_id, FichaTecnica.produto_id == ficha.produto_id,
            FichaTecnica.status == "ATIVA", FichaTecnica.id != ficha.id)):
        outra.status = "OBSOLETA"
        fim = ficha.validade_inicio - timedelta(days=1)
        if outra.validade_inicio <= fim and (outra.validade_fim is None or outra.validade_fim > fim):
            outra.validade_fim = fim
        evento(db, "FICHA", outra.id, "Obsoleta", f"Substituída pela versão {ficha.versao}")
    ficha.status = "ATIVA"
    evento(db, "FICHA", ficha.id, "Ativada", f"Versão {ficha.versao} vigente desde {ficha.validade_inicio:%d/%m/%Y}")
    db.flush()
    return ficha


def obsoletar_ficha(db: Session, ficha: FichaTecnica, motivo: str) -> FichaTecnica:
    if ficha.status != "ATIVA":
        raise RegraNegocio("Só ficha ativa pode ficar obsoleta")
    ficha.status = "OBSOLETA"
    ficha.validade_fim = ficha.validade_fim or date.today()
    evento(db, "FICHA", ficha.id, "Obsoleta", motivo)
    db.flush()
    return ficha


def nova_versao_ficha(db: Session, ficha: FichaTecnica) -> FichaTecnica:
    versao = (db.scalar(select(func.max(FichaTecnica.versao)).where(
        FichaTecnica.coligada_id == ficha.coligada_id, FichaTecnica.produto_id == ficha.produto_id)) or 0) + 1
    nova = FichaTecnica(coligada_id=ficha.coligada_id, produto_id=ficha.produto_id, versao=versao,
                        validade_inicio=date.today(), quantidade_base=ficha.quantidade_base, unidade=ficha.unidade,
                        rendimento_esperado=ficha.rendimento_esperado, metodo_producao=ficha.metodo_producao,
                        planta=ficha.planta, status="RASCUNHO", observacao=f"Cópia da versão {ficha.versao}")
    for i in ficha.itens:
        nova.itens.append(FichaItem(sequencia=i.sequencia, componente_id=i.componente_id, quantidade=i.quantidade,
                                    unidade=i.unidade, perda_percentual=i.perda_percentual,
                                    substituto_id=i.substituto_id))
    db.add(nova)
    db.flush()
    evento(db, "FICHA", nova.id, "Nova versão", f"Copiada da versão {ficha.versao}")
    return nova


def excluir_ficha(db: Session, ficha: FichaTecnica) -> None:
    if ficha.status != "RASCUNHO":
        raise RegraNegocio("Só ficha em rascunho pode ser excluída; a ativa fica obsoleta")
    if db.scalar(select(func.count()).select_from(OrdemProducao).where(OrdemProducao.ficha_id == ficha.id)):
        raise RegraNegocio("Ficha usada em ordem de produção")
    db.delete(ficha)
    db.flush()


def explodir(db: Session, coligada_id: int, ficha: FichaTecnica, quantidade: Decimal, data: date | None = None,
             nivel: int = 1) -> list[dict]:
    """Explosão multinível: cada linha com o nível, o componente e a quantidade bruta para `quantidade` do pai."""
    if nivel > 30:
        raise RegraNegocio("Estrutura com mais de 30 níveis (verifique ciclo)")
    linhas = []
    for item in ficha.itens:
        qtd = q(Decimal(quantidade) * coeficiente(ficha, item), 4)
        sub = ficha_vigente(db, coligada_id, item.componente_id, data)
        p = db.get(Produto, item.componente_id)
        linhas.append({"nivel": nivel, "componente_id": p.id, "componente": f"{p.codigo} - {p.descricao}",
                       "quantidade": qtd, "unidade": item.unidade, "perda_percentual": item.perda_percentual,
                       "fabricado": sub is not None})
        if sub is not None:
            linhas += explodir(db, coligada_id, sub, qtd, data, nivel + 1)
    return linhas


def niveis(db: Session, coligada_id: int, data: date | None = None) -> dict[int, int]:
    """Código de nível mais baixo de cada produto das estruturas ativas (0 = acabado sem pai)."""
    grafo: dict[int, list[int]] = {}
    for f in db.scalars(select(FichaTecnica).where(FichaTecnica.coligada_id == coligada_id,
                                                   FichaTecnica.status == "ATIVA")):
        vig = ficha_vigente(db, coligada_id, f.produto_id, data)
        if vig is not None:
            grafo[f.produto_id] = [i.componente_id for i in vig.itens]
    nivel = {p: 0 for p in grafo}
    for _ in range(40):
        mudou = False
        for pai, comps in grafo.items():
            for c in comps:
                if nivel.get(c, -1) < nivel[pai] + 1:
                    nivel[c] = nivel[pai] + 1
                    mudou = True
        if not mudou:
            break
    return nivel


# ---- roteiro de fabricação ----------------------------------------------------------------

def roteiro_vigente(db: Session, coligada_id: int, produto_id: int, data: date | None = None) -> Roteiro | None:
    return db.scalar(select(Roteiro).where(
        Roteiro.coligada_id == coligada_id, Roteiro.produto_id == produto_id, Roteiro.status == "ATIVO",
        Roteiro.validade_inicio <= (data or date.today())).order_by(Roteiro.versao.desc()).limit(1))


def horas_operacao(op: RoteiroOperacao, quantidade: Decimal, referencia: Decimal) -> Decimal:
    return q(Decimal(op.tempo_setup) + Decimal(op.tempo_ciclo) * Decimal(quantidade) / Decimal(referencia), 4)


def salvar_roteiro(db: Session, coligada_id: int, dados, r: Roteiro | None = None) -> Roteiro:
    if r is not None and r.status != "RASCUNHO":
        raise RegraNegocio("Só roteiro em rascunho pode ser alterado: gere uma nova versão")
    produto = produto_valido(db, dados.produto_id, coligada_id, "Produto")
    if r is not None and r.produto_id != produto.id:
        raise RegraNegocio("O produto do roteiro não pode ser trocado")
    sequencias = [o.sequencia for o in dados.operacoes]
    if len(set(sequencias)) != len(sequencias):
        raise RegraNegocio("Sequência de operação repetida no roteiro")
    for o in dados.operacoes:
        centro_da_coligada(db, o.centro_trabalho_id, coligada_id)
        if o.tempo_setup + o.tempo_ciclo <= 0:
            raise RegraNegocio(f"Operação {o.sequencia}: informe tempo de setup ou de ciclo")
    if r is None:
        versao = (db.scalar(select(func.max(Roteiro.versao)).where(
            Roteiro.coligada_id == coligada_id, Roteiro.produto_id == produto.id)) or 0) + 1
        r = Roteiro(coligada_id=coligada_id, produto_id=produto.id, versao=versao, status="RASCUNHO")
        db.add(r)
    r.validade_inicio, r.quantidade_referencia, r.observacao = (dados.validade_inicio, dados.quantidade_referencia,
                                                                dados.observacao)
    r.operacoes.clear()
    db.flush()
    for o in sorted(dados.operacoes, key=lambda x: x.sequencia):
        r.operacoes.append(RoteiroOperacao(**o.model_dump()))
    db.flush()
    evento(db, "ROTEIRO", r.id, "Salvo", f"Roteiro {produto.codigo} v{r.versao} com {len(dados.operacoes)} operação(ões)")
    return r


def ativar_roteiro(db: Session, r: Roteiro) -> Roteiro:
    if r.status != "RASCUNHO":
        raise RegraNegocio(f"Roteiro {r.status.lower()} não pode ser ativado")
    for outro in db.scalars(select(Roteiro).where(Roteiro.coligada_id == r.coligada_id,
                                                  Roteiro.produto_id == r.produto_id, Roteiro.status == "ATIVO",
                                                  Roteiro.id != r.id)):
        outro.status = "OBSOLETO"
        evento(db, "ROTEIRO", outro.id, "Obsoleto", f"Substituído pela versão {r.versao}")
    r.status = "ATIVO"
    evento(db, "ROTEIRO", r.id, "Ativado", f"Versão {r.versao}")
    db.flush()
    return r


def obsoletar_roteiro(db: Session, r: Roteiro, motivo: str) -> Roteiro:
    if r.status != "ATIVO":
        raise RegraNegocio("Só roteiro ativo pode ficar obsoleto")
    r.status = "OBSOLETO"
    evento(db, "ROTEIRO", r.id, "Obsoleto", motivo)
    db.flush()
    return r


def nova_versao_roteiro(db: Session, r: Roteiro) -> Roteiro:
    versao = (db.scalar(select(func.max(Roteiro.versao)).where(
        Roteiro.coligada_id == r.coligada_id, Roteiro.produto_id == r.produto_id)) or 0) + 1
    novo = Roteiro(coligada_id=r.coligada_id, produto_id=r.produto_id, versao=versao,
                   quantidade_referencia=r.quantidade_referencia, validade_inicio=date.today(), status="RASCUNHO",
                   observacao=f"Cópia da versão {r.versao}")
    for o in r.operacoes:
        novo.operacoes.append(RoteiroOperacao(sequencia=o.sequencia, descricao=o.descricao,
                                              centro_trabalho_id=o.centro_trabalho_id, tempo_setup=o.tempo_setup,
                                              tempo_ciclo=o.tempo_ciclo, inspecao=o.inspecao))
    db.add(novo)
    db.flush()
    evento(db, "ROTEIRO", novo.id, "Nova versão", f"Copiado da versão {r.versao}")
    return novo


def excluir_roteiro(db: Session, r: Roteiro) -> None:
    if r.status != "RASCUNHO":
        raise RegraNegocio("Só roteiro em rascunho pode ser excluído; o ativo fica obsoleto")
    if db.scalar(select(func.count()).select_from(OrdemProducao).where(OrdemProducao.roteiro_id == r.id)):
        raise RegraNegocio("Roteiro usado em ordem de produção")
    db.delete(r)
    db.flush()


def custo_hora_operacao(db: Session, op: RoteiroOperacao) -> Decimal:
    c = db.get(CentroTrabalho, op.centro_trabalho_id)
    return Decimal(c.custo_hora) + Decimal(c.custo_indireto_hora)


# ---- custo padrão (roll-up) --------------------------------------------------------------

def custo_padrao_vigente(db: Session, coligada_id: int, produto_id: int) -> CustoPadrao | None:
    return db.scalar(select(CustoPadrao).where(CustoPadrao.coligada_id == coligada_id,
                                               CustoPadrao.produto_id == produto_id,
                                               CustoPadrao.status == "VIGENTE").order_by(CustoPadrao.id.desc()))


def _custo_componente(db: Session, coligada_id: int, produto_id: int, local_id: int | None, profundidade: int
                      ) -> Decimal:
    vig = custo_padrao_vigente(db, coligada_id, produto_id)
    if vig is not None:
        return Decimal(vig.custo_unitario)
    if ficha_vigente(db, coligada_id, produto_id) is not None and profundidade < 30:
        return rollup(db, coligada_id, produto_id, local_id, profundidade + 1)["custo_unitario"]
    medio = estoque.custo_medio(db, produto_id, local_id) if local_id else ZERO
    return Decimal(medio) if medio and medio > 0 else Decimal(db.get(Produto, produto_id).custo or 0)


def rollup(db: Session, coligada_id: int, produto_id: int, local_id: int | None = None, profundidade: int = 0,
           ficha: FichaTecnica | None = None, roteiro: Roteiro | None = None) -> dict:
    """Custo unitário: Σ componentes × custo (padrão vigente, roll-up do semiacabado ou custo médio) + horas do
    roteiro × custo/hora de mão de obra e de indiretos do centro."""
    ficha = ficha or ficha_vigente(db, coligada_id, produto_id)
    roteiro = roteiro or roteiro_vigente(db, coligada_id, produto_id)
    componentes, material = [], ZERO
    for item in (ficha.itens if ficha else []):
        coef = coeficiente(ficha, item)
        custo = _custo_componente(db, coligada_id, item.componente_id, local_id, profundidade)
        valor = coef * custo
        material += valor
        componentes.append({"produto_id": item.componente_id, "coeficiente": q(coef, 6), "custo_unitario": q(custo, 4),
                            "valor": q(valor, 4)})
    operacoes, mo, cif, horas = [], ZERO, ZERO, ZERO
    for op in (roteiro.operacoes if roteiro else []):
        c = db.get(CentroTrabalho, op.centro_trabalho_id)
        h = (Decimal(op.tempo_setup) + Decimal(op.tempo_ciclo)) / Decimal(roteiro.quantidade_referencia)
        horas += h
        mo += h * Decimal(c.custo_hora)
        cif += h * Decimal(c.custo_indireto_hora)
        operacoes.append({"sequencia": op.sequencia, "centro": c.codigo, "horas_unitarias": q(h, 6),
                          "mao_obra": q(h * Decimal(c.custo_hora), 4),
                          "indireto": q(h * Decimal(c.custo_indireto_hora), 4)})
    return {"produto_id": produto_id, "ficha_id": ficha.id if ficha else None,
            "roteiro_id": roteiro.id if roteiro else None, "custo_material": q(material, 4),
            "custo_mao_obra": q(mo, 4), "custo_indireto": q(cif, 4), "custo_unitario": q(material + mo + cif, 4),
            "horas_unitarias": q(horas, 6), "componentes": componentes, "operacoes": operacoes}


def calcular_custo_padrao(db: Session, coligada_id: int, dados, cp: CustoPadrao | None = None) -> CustoPadrao:
    if cp is not None and cp.status != "RASCUNHO":
        raise RegraNegocio("Só custo padrão em rascunho pode ser recalculado")
    produto = produto_valido(db, dados.produto_id, coligada_id, "Produto")
    if ficha_vigente(db, coligada_id, produto.id) is None:
        raise RegraNegocio(f"Produto {produto.codigo} sem ficha técnica ativa: não há custo padrão a calcular")
    r = rollup(db, coligada_id, produto.id, dados.local_id)
    if cp is None:
        cp = CustoPadrao(coligada_id=coligada_id, produto_id=produto.id, status="RASCUNHO")
        db.add(cp)
    cp.ficha_id, cp.roteiro_id, cp.data_calculo = r["ficha_id"], r["roteiro_id"], date.today()
    for campo in ("custo_material", "custo_mao_obra", "custo_indireto", "custo_unitario", "horas_unitarias"):
        setattr(cp, campo, r[campo])
    cp.detalhes = json.dumps({"componentes": r["componentes"], "operacoes": r["operacoes"]}, default=str)
    cp.observacao = dados.observacao
    db.flush()
    evento(db, "CUSTO_PADRAO", cp.id, "Calculado", f"{produto.codigo}: {r['custo_unitario']} por unidade")
    return cp


def aprovar_custo_padrao(db: Session, cp: CustoPadrao, usuario_id: int) -> CustoPadrao:
    if cp.status != "RASCUNHO":
        raise RegraNegocio(f"Custo padrão {cp.status.lower()} não pode ser aprovado")
    for antigo in db.scalars(select(CustoPadrao).where(CustoPadrao.coligada_id == cp.coligada_id,
                                                       CustoPadrao.produto_id == cp.produto_id,
                                                       CustoPadrao.status == "VIGENTE")):
        antigo.status = "SUBSTITUIDO"
    cp.status, cp.aprovado_por = "VIGENTE", usuario_id
    evento(db, "CUSTO_PADRAO", cp.id, "Aprovado", f"Vigente: {cp.custo_unitario} por unidade", usuario_id=usuario_id)
    db.flush()
    return cp
