"""Regras de serviços e assistência técnica. Sem commit; a rota confirma.

Integrações (sempre pelo serviço do outro domínio): estoque (`saida`/`entrada` das peças da OS), fiscal
(`criar_nfse`/`emitir_nfse`/`cancelar_nfse`, que geram e cancelam o título a receber), financeiro (`gerar_titulos`
no recibo), corporativo (`nao_uteis` para o calendário do SLA e da agenda).
"""
import json
from types import SimpleNamespace
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q, ratear
from app.modules.cadastros.models import CondicaoPagamento, Parceiro, Produto
from app.modules.core.service import proximo_numero
from app.modules.servicos.models import (
    PRIORIDADES, AtividadeOS, Chamado, ComponenteServico, CriterioTriagem, Escalonamento, EventoChamado, ExecucaoOS,
    FaturamentoServico, Garantia, ItemChecklistExecucao, ItemFaturamento, ItemOrcamento, MaterialOS, ModeloChecklist,
    OcorrenciaGarantia, OrcamentoServico, OrdemServico, PoliticaSla, ServicoCatalogo, Tecnico, Triagem, Visita,
)

CATEGORIAS = ("INSTALACAO", "MONTAGEM", "MANUTENCAO_PREVENTIVA", "MANUTENCAO_CORRETIVA", "VISTORIA", "CONSULTORIA")
SLA_PADRAO = {"CRITICA": (1, 8), "ALTA": (4, 16), "MEDIA": (8, 40), "BAIXA": (16, 80)}  # horas úteis
NIVEIS_PADRAO = [{"nivel": 1, "percentual": 80, "responsavel": "Coordenação de atendimento"},
                 {"nivel": 2, "percentual": 100, "responsavel": "Gerência de serviços"},
                 {"nivel": 3, "percentual": 150, "responsavel": "Diretoria de operações"}]
CRITERIOS_TRIAGEM = ["Produto/serviço identificado", "Dentro do prazo de garantia", "Sem sinais de mau uso",
                     "Peças disponíveis"]
GARANTIA_LEGAL_DIAS = 90  # CDC, art. 26, II: bens duráveis

# kanban do chamado: estado → estados permitidos
TRANSICOES = {
    "ABERTO": ("EM_TRIAGEM", "CANCELADO"),
    "EM_TRIAGEM": ("EM_ATENDIMENTO", "AGUARDANDO_CLIENTE", "RESOLVIDO", "CANCELADO"),
    "EM_ATENDIMENTO": ("AGUARDANDO_CLIENTE", "RESOLVIDO"),
    "AGUARDANDO_CLIENTE": ("EM_TRIAGEM", "EM_ATENDIMENTO", "RESOLVIDO", "CANCELADO"),
    "RESOLVIDO": ("ENCERRADO", "EM_ATENDIMENTO"),
    "ENCERRADO": (),
    "CANCELADO": (),
}
CHAMADO_FECHADO = ("RESOLVIDO", "ENCERRADO", "CANCELADO")
OS_FINAL = ("ACEITA", "FATURADA", "ENCERRADA", "CANCELADA")


def agora() -> datetime:
    return datetime.now().replace(microsecond=0)


def _hora(texto: str) -> time:
    try:
        h, m = (int(x) for x in texto.split(":"))
        return time(h, m)
    except (ValueError, AttributeError):
        raise RegraNegocio(f"Horário inválido: {texto} (use HH:MM)") from None


def _json(texto: str | None, padrao):
    try:
        return json.loads(texto) if texto else padrao
    except ValueError:
        return padrao


# ---- cadastros auxiliares -----------------------------------------------------------------------

def parceiro(db: Session, parceiro_id: int, coligada_id: int, papel: str = "Cliente") -> Parceiro:
    p = db.get(Parceiro, parceiro_id)
    if p is None or (p.coligada_id not in (None, coligada_id)):
        raise RegraNegocio(f"{papel} não encontrado")
    if not p.ativo:
        raise RegraNegocio(f"{papel} {p.nome} inativo")
    return p


def produto(db: Session, produto_id: int, coligada_id: int) -> Produto:
    p = db.get(Produto, produto_id)
    if p is None or (p.coligada_id not in (None, coligada_id)):
        raise RegraNegocio("Produto não encontrado")
    return p


def servico(db: Session, servico_id: int, coligada_id: int, exigir_ativo: bool = True) -> ServicoCatalogo:
    s = db.get(ServicoCatalogo, servico_id)
    if s is None or s.coligada_id != coligada_id:
        raise RegraNegocio("Serviço do catálogo não encontrado")
    if exigir_ativo and not s.ativo:
        raise RegraNegocio(f"Serviço {s.codigo} inativo")
    return s


def local_padrao(db: Session, filial_id: int) -> int:
    from app.modules.estoque.models import LocalEstoque
    local = db.scalar(select(LocalEstoque).where(LocalEstoque.filial_id == filial_id, LocalEstoque.ativo.is_(True))
                      .order_by(LocalEstoque.id))
    if local is None:
        raise RegraNegocio("Filial sem local de estoque ativo")
    return local.id


# ---- catálogo (ERP-0279) ---------------------------------------------------------------------------

def validar_catalogo(s: ServicoCatalogo) -> None:
    if s.categoria not in CATEGORIAS:
        raise RegraNegocio(f"Categoria inválida; use {', '.join(CATEGORIAS)}")
    if not (s.codigo_tributacao_nacional or "").isdigit() or len(s.codigo_tributacao_nacional) != 6:
        raise RegraNegocio("Código de tributação nacional (cTribNac) tem 6 dígitos: item, subitem e desdobro da LC 116")
    if s.codigo_nbs and (not s.codigo_nbs.isdigit() or len(s.codigo_nbs) != 9):
        raise RegraNegocio("Código NBS tem 9 dígitos")
    if not (Decimal(2) <= s.aliquota_iss <= Decimal(5)):
        raise RegraNegocio("Alíquota do ISS entre 2% e 5% (LC 116/2003 e LC 157/2016)")
    if s.garantia_dias < 0 or s.prazo_padrao_horas <= 0:
        raise RegraNegocio("Prazo padrão deve ser positivo e garantia não negativa")
    custo = custo_catalogo(s)
    if s.preco_base < custo:
        raise RegraNegocio(f"Preço base {s.preco_base} abaixo do custo dos componentes ({custo})")


def custo_catalogo(s: ServicoCatalogo) -> Decimal:
    return q(sum((c.quantidade * c.custo_unitario for c in s.componentes), ZERO))


def montar_componentes(db: Session, s: ServicoCatalogo, componentes: list[dict]) -> None:
    s.componentes.clear()
    for c in componentes:
        if c["tipo"] == "MATERIAL":
            if not c.get("produto_id"):
                raise RegraNegocio("Componente de material exige produto")
            p = produto(db, c["produto_id"], s.coligada_id)
            c.setdefault("descricao", None)
            c["descricao"] = c["descricao"] or p.descricao
            if not c.get("custo_unitario"):
                c["custo_unitario"] = p.custo
        elif not c.get("descricao"):
            raise RegraNegocio("Componente de mão de obra exige descrição")
        s.componentes.append(ComponenteServico(**c))


def servico_em_uso(db: Session, s: ServicoCatalogo) -> bool:
    for modelo, coluna in ((Chamado, Chamado.servico_id), (ItemOrcamento, ItemOrcamento.servico_id),
                           (AtividadeOS, AtividadeOS.servico_id), (OrdemServico, OrdemServico.servico_id)):
        if db.scalar(select(modelo.id).where(coluna == s.id).limit(1)):
            return True
    return False


def validar_checklist(itens: list[dict]) -> None:
    if not itens:
        raise RegraNegocio("Checklist sem critérios")
    for i in itens:
        if i.get("tipo") == "MEDICAO":
            if i.get("minimo") is None and i.get("maximo") is None:
                raise RegraNegocio(f"Critério de medição '{i['criterio']}' exige faixa (mínimo e/ou máximo)")
            if i.get("minimo") is not None and i.get("maximo") is not None and Decimal(str(i["minimo"])) > Decimal(str(i["maximo"])):
                raise RegraNegocio(f"Critério '{i['criterio']}': mínimo maior que o máximo")


# ---- calendário útil do SLA e da agenda -----------------------------------------------------------

class Calendario:
    """Expediente diário + dias úteis da filial (fins de semana e feriados pelo calendário corporativo)."""

    def __init__(self, db: Session, filial_id: int | None, inicio: str, fim: str, usa_calendario: bool):
        self.db, self.filial_id, self.usa = db, filial_id, usa_calendario
        self.ini, self.fim = _hora(inicio), _hora(fim)
        if self.usa and self.ini >= self.fim:
            raise RegraNegocio("Expediente: início deve ser antes do fim")
        self._cache: dict[int, set[date]] = {}

    def util(self, d: date) -> bool:
        from app.modules.corporativo.service import nao_uteis
        if d.year not in self._cache:
            self._cache[d.year] = nao_uteis(self.db, self.filial_id, d.year)
        return d not in self._cache[d.year]

    def _janela(self, d: date) -> tuple[datetime, datetime] | None:
        if not self.util(d):
            return None
        return datetime.combine(d, self.ini), datetime.combine(d, self.fim)

    def somar(self, inicio: datetime, minutos: int) -> datetime:
        if not self.usa:
            return inicio + timedelta(minutes=minutos)
        restante, cur = minutos, inicio
        for _ in range(3700):
            j = self._janela(cur.date())
            if j:
                abre, fecha = j
                cur = max(cur, abre)
                if cur < fecha:
                    disp = int((fecha - cur).total_seconds() // 60)
                    if restante <= disp:
                        return cur + timedelta(minutes=restante)
                    restante -= disp
            cur = datetime.combine(cur.date() + timedelta(days=1), time(0, 0))
        raise RegraNegocio("Prazo fora do horizonte do calendário")

    def entre(self, a: datetime, b: datetime) -> int:
        """Minutos úteis entre dois instantes."""
        if b <= a:
            return 0
        if not self.usa:
            return int((b - a).total_seconds() // 60)
        total, d = 0, a.date()
        while d <= b.date():
            j = self._janela(d)
            if j:
                ini, fim = max(j[0], a), min(j[1], b)
                if fim > ini:
                    total += int((fim - ini).total_seconds() // 60)
            d += timedelta(days=1)
        return total


# ---- SLA (ERP-0289) ---------------------------------------------------------------------------------

def validar_politica(regras: list[dict], niveis: list[dict]) -> None:
    prioridades = [r["prioridade"] for r in regras]
    if sorted(prioridades) != sorted(PRIORIDADES):
        raise RegraNegocio("A política precisa de um prazo para cada prioridade: " + ", ".join(PRIORIDADES))
    for r in regras:
        if r["resposta_horas"] <= 0 or r["resolucao_horas"] <= 0:
            raise RegraNegocio("Prazos do SLA devem ser positivos")
        if r["resposta_horas"] > r["resolucao_horas"]:
            raise RegraNegocio(f"Prioridade {r['prioridade']}: primeira resposta não pode exceder a resolução")
    ordem = {p: i for i, p in enumerate(PRIORIDADES)}
    por = sorted(regras, key=lambda r: ordem[r["prioridade"]])
    for a, b in zip(por, por[1:]):
        if a["resolucao_horas"] > b["resolucao_horas"]:
            raise RegraNegocio(f"Prioridade {a['prioridade']} não pode ter prazo maior que {b['prioridade']}")
    pcts = [n["percentual"] for n in sorted(niveis, key=lambda n: n["nivel"])]
    if pcts != sorted(pcts):
        raise RegraNegocio("Níveis de escalonamento devem ter percentuais crescentes")


def politica_do_chamado(db: Session, c: Chamado) -> PoliticaSla | None:
    if c.politica_id:
        return db.get(PoliticaSla, c.politica_id)
    base = select(PoliticaSla).where(PoliticaSla.coligada_id == c.coligada_id, PoliticaSla.ativo.is_(True))
    return db.scalar(base.where(PoliticaSla.cliente_id == c.cliente_id).order_by(PoliticaSla.id)) or \
        db.scalar(base.where(PoliticaSla.cliente_id.is_(None)).order_by(PoliticaSla.id))


def _parametros_sla(db: Session, c: Chamado) -> tuple[Calendario, int, int, list[dict]]:
    pol = politica_do_chamado(db, c)
    if pol is None:
        resp, resol = SLA_PADRAO[c.prioridade]
        return Calendario(db, c.filial_id, "08:00", "18:00", True), resp * 60, resol * 60, NIVEIS_PADRAO
    regra = next(r for r in _json(pol.regras, []) if r["prioridade"] == c.prioridade)
    cal = Calendario(db, c.filial_id, pol.expediente_inicio, pol.expediente_fim, pol.usa_calendario)
    return cal, int(Decimal(str(regra["resposta_horas"])) * 60), int(Decimal(str(regra["resolucao_horas"])) * 60), \
        _json(pol.niveis, []) or NIVEIS_PADRAO


def calcular_prazos(db: Session, c: Chamado) -> None:
    pol = politica_do_chamado(db, c)
    c.politica_id = pol.id if pol else None
    cal, resp, resol, _ = _parametros_sla(db, c)
    c.prazo_resposta = cal.somar(c.aberto_em, resp)
    c.prazo_resolucao = cal.somar(c.aberto_em, resol + c.minutos_pausados)


def situacao_sla(db: Session, c: Chamado, momento: datetime | None = None) -> dict:
    momento = momento or agora()
    cal, resp, resol, _ = _parametros_sla(db, c)
    fim = c.resolvido_em or c.encerrado_em or momento
    pausado = c.minutos_pausados + (cal.entre(c.pausado_desde, fim) if c.pausado_desde else 0)
    decorrido = max(0, cal.entre(c.aberto_em, fim) - pausado)
    respondido = c.primeira_resposta_em or (None if c.estado == "ABERTO" else fim)
    return {
        "prazo_resposta": c.prazo_resposta, "prazo_resolucao": c.prazo_resolucao,
        "tempo_decorrido_horas": round(decorrido / 60, 2), "prazo_resolucao_horas": round(resol / 60, 2),
        "percentual_consumido": round(decorrido * 100 / resol, 1) if resol else 0,
        "violacao_resposta": bool(c.prazo_resposta and (respondido or momento) > c.prazo_resposta),
        "violacao_resolucao": bool(c.prazo_resolucao and fim > c.prazo_resolucao and c.estado != "CANCELADO"),
        "pausado": c.pausado_desde is not None, "minutos_pausados": pausado,
        "nivel_escalonamento": c.nivel_escalonamento,
    }


def escalonar(db: Session, c: Chamado, nivel: int, responsavel: str, motivo: str, automatico: bool) -> Escalonamento:
    if c.estado in CHAMADO_FECHADO:
        raise RegraNegocio(f"Chamado {c.estado.lower()} não escala")
    if nivel <= c.nivel_escalonamento:
        raise RegraNegocio(f"Chamado já está no nível {c.nivel_escalonamento}")
    e = Escalonamento(chamado_id=c.id, nivel=nivel, responsavel=responsavel[:120], data=agora(),
                      acao=f"Acionado nível {nivel}: {responsavel}"[:255], motivo=motivo[:255], automatico=automatico)
    db.add(e)
    c.nivel_escalonamento = nivel
    evento(db, c, "ESCALONAMENTO", f"Escalonado ao nível {nivel} ({responsavel}): {motivo}")
    return e


def verificar_sla(db: Session, coligada_id: int, filiais: list[int]) -> list[dict]:
    """Escala os chamados abertos que passaram do percentual de cada nível da política."""
    feitos = []
    for c in db.scalars(select(Chamado).where(Chamado.coligada_id == coligada_id, Chamado.filial_id.in_(filiais),
                                              Chamado.estado.not_in(CHAMADO_FECHADO))):
        s = situacao_sla(db, c)
        _, _, _, niveis = _parametros_sla(db, c)
        alvo = [n for n in sorted(niveis, key=lambda n: n["nivel"])
                if s["percentual_consumido"] >= float(n["percentual"]) and n["nivel"] > c.nivel_escalonamento]
        if alvo:
            n = alvo[-1]
            escalonar(db, c, n["nivel"], n["responsavel"],
                      f"{s['percentual_consumido']}% do prazo de resolução consumido", True)
            feitos.append({"chamado_id": c.id, "numero": c.numero, "nivel": n["nivel"], "responsavel": n["responsavel"]})
    db.flush()
    return feitos


# ---- chamados (ERP-0280) ------------------------------------------------------------------------------

def evento(db: Session, c: Chamado, tipo: str, resumo: str, canal: str | None = None,
           responsavel: str | None = None) -> EventoChamado:
    if responsavel is None:
        from app.modules.core.models import Usuario
        u = db.get(Usuario, db.info.get("usuario_id")) if db.info.get("usuario_id") else None
        responsavel = u.nome if u else "Sistema"
    e = EventoChamado(chamado_id=c.id, data=agora(), tipo=tipo, canal=canal, responsavel=responsavel,
                      resumo=resumo[:500])
    db.add(e)
    return e


def validar_nf_origem(db: Session, c: Chamado) -> None:
    from app.modules.core.models import Filial
    from app.modules.movimentos.models import Movimento, MovimentoItem
    if not c.nf_origem_id:
        return
    mov = db.get(Movimento, c.nf_origem_id)
    filial = db.get(Filial, mov.filial_id) if mov else None
    if mov is None or filial.coligada_id != c.coligada_id:
        raise RegraNegocio("Nota fiscal de origem não encontrada")
    if mov.tipo.classe != "VENDA" or mov.status not in ("CONCLUIDO",):
        raise RegraNegocio("A nota de origem deve ser uma venda concluída (faturada)")
    if mov.parceiro_id != c.cliente_id:
        raise RegraNegocio("A nota fiscal de origem é de outro cliente")
    if c.produto_id and not db.scalar(select(MovimentoItem.id).where(
            MovimentoItem.movimento_id == mov.id, MovimentoItem.produto_id == c.produto_id).limit(1)):
        raise RegraNegocio("O produto informado não consta na nota fiscal de origem")


def validar_chamado(db: Session, c: Chamado) -> None:
    parceiro(db, c.cliente_id, c.coligada_id)
    if c.prioridade not in PRIORIDADES:
        raise RegraNegocio("Prioridade inválida")
    if c.produto_id:
        produto(db, c.produto_id, c.coligada_id)
    if c.servico_id:
        servico(db, c.servico_id, c.coligada_id)
    if c.formalizacao_id:
        from app.modules.formalizacao.models import Formalizacao
        f = db.get(Formalizacao, c.formalizacao_id)
        if f is None or f.coligada_id != c.coligada_id:
            raise RegraNegocio("Formalização não encontrada")
        if f.cliente_id != c.cliente_id:
            raise RegraNegocio("A formalização é de outro cliente")
    validar_nf_origem(db, c)


def abrir_chamado(db: Session, c: Chamado, aberto_em: datetime | None = None) -> Chamado:
    from app.modules.modulos_empresa import service as modulos  # claude-2 — serviços desligado: não abre chamado
    modulos.exigir(db, c.filial_id, "SERVICOS", "abrir chamado")  # claude-2
    momento = agora()
    if aberto_em and (aberto_em > momento or aberto_em < momento - timedelta(days=30)):
        raise RegraNegocio("Abertura retroativa limitada aos últimos 30 dias e não pode ser futura")
    c.aberto_em = aberto_em or momento
    validar_chamado(db, c)
    from app.modules.servicos import v10  # claude-2 — V10 AUT-011 / SER-01: motivo e reincidência
    v10.validar_motivo(c.motivo_codigo)
    c.numero = proximo_numero(db, c.filial_id, "SRV-CHAMADO")
    db.add(c)
    db.flush()
    v10.marcar_reincidencia(db, c)
    calcular_prazos(db, c)
    evento(db, c, "ABERTURA", f"Chamado aberto via {c.canal}: {c.assunto}", canal=c.canal)
    db.flush()
    from app.modules.integracoes import fluxos
    fluxos.f11_chamado(db, c)
    return c


def alterar_chamado(db: Session, c: Chamado, dados: dict) -> Chamado:
    if c.estado in CHAMADO_FECHADO:
        raise RegraNegocio(f"Chamado {c.estado.lower()} não aceita alteração")
    prioridade_antes = c.prioridade
    for k, v in dados.items():
        setattr(c, k, v)
    validar_chamado(db, c)
    if c.prioridade != prioridade_antes:
        calcular_prazos(db, c)
        evento(db, c, "INTERACAO", f"Prioridade alterada de {prioridade_antes} para {c.prioridade}; prazos recalculados")
    db.flush()
    return c


def _pausar(db: Session, c: Chamado) -> None:
    c.pausado_desde = agora()


def _retomar(db: Session, c: Chamado) -> None:
    if c.pausado_desde is None:
        return
    cal, _, _, _ = _parametros_sla(db, c)
    pausa = cal.entre(c.pausado_desde, agora())
    c.minutos_pausados += pausa
    c.pausado_desde = None
    if c.prazo_resolucao:
        c.prazo_resolucao = cal.somar(c.prazo_resolucao, pausa)


def mover_chamado(db: Session, c: Chamado, destino: str, observacao: str | None = None,
                  checar_os: bool = True) -> Chamado:
    if destino not in TRANSICOES.get(c.estado, ()):
        raise RegraNegocio(f"Transição de {c.estado} para {destino} não permitida")
    if destino in ("RESOLVIDO", "CANCELADO") and not (observacao or "").strip():
        raise RegraNegocio("Informe a solução ou o motivo")
    if destino in ("RESOLVIDO", "CANCELADO") and checar_os:
        aberta = db.scalar(select(OrdemServico).where(OrdemServico.chamado_id == c.id,
                                                      OrdemServico.estado.not_in(OS_FINAL)).limit(1))
        if aberta:
            raise RegraNegocio(f"OS {aberta.numero} em aberto: conclua ou cancele antes")
    anterior = c.estado
    momento = agora()
    if anterior == "AGUARDANDO_CLIENTE":
        _retomar(db, c)
    if destino == "AGUARDANDO_CLIENTE":
        _pausar(db, c)
    if anterior == "ABERTO" and c.primeira_resposta_em is None:
        c.primeira_resposta_em = momento
    if destino == "RESOLVIDO":
        c.resolvido_em, c.resolucao = momento, observacao
    if anterior == "RESOLVIDO" and destino == "EM_ATENDIMENTO":
        c.resolvido_em = None
        c.reaberturas = (c.reaberturas or 0) + 1  # claude-2 — V10-SER-05: entra no indicador de reincidência
        evento(db, c, "ESTADO", "Chamado reaberto")
    if destino in ("ENCERRADO", "CANCELADO"):
        c.encerrado_em = momento
    if destino == "CANCELADO":
        c.resolucao = observacao
    c.estado = destino
    evento(db, c, "ESTADO", f"{anterior} → {destino}" + (f": {observacao}" if observacao else ""))
    db.flush()
    return c


def interagir(db: Session, c: Chamado, tipo: str, canal: str | None, resumo: str) -> EventoChamado:
    if c.estado in ("ENCERRADO", "CANCELADO"):
        raise RegraNegocio(f"Chamado {c.estado.lower()}")
    e = evento(db, c, tipo, resumo, canal=canal)
    if tipo == "RESPOSTA" and c.primeira_resposta_em is None:
        c.primeira_resposta_em = agora()
    db.flush()
    return e


# ---- garantias (ERP-0288) --------------------------------------------------------------------------------

def situacao_garantia(g: Garantia, data: date | None = None) -> str:
    if g.estado == "CANCELADA":
        return "CANCELADA"
    data = data or date.today()
    if data < g.data_inicio:
        return "FUTURA"
    return "VIGENTE" if data <= g.data_fim else "EXPIRADA"


def elegibilidade(db: Session, coligada_id: int, cliente_id: int, produto_id: int | None = None,
                  servico_id: int | None = None, numero_serie: str | None = None, nf_origem_id: int | None = None,
                  data: date | None = None) -> dict:
    data = data or date.today()
    candidatas = db.scalars(select(Garantia).where(Garantia.coligada_id == coligada_id,
                                                   Garantia.cliente_id == cliente_id, Garantia.estado == "ATIVA"))
    for g in candidatas:
        casa = (numero_serie and g.numero_serie == numero_serie) or (produto_id and g.produto_id == produto_id) or \
            (servico_id and g.servico_id == servico_id)
        if casa and situacao_garantia(g, data) == "VIGENTE":
            return {"elegivel": True, "garantia_id": g.id, "origem": "GARANTIA_SERVICO", "data_fim": g.data_fim}
    if nf_origem_id:
        from app.modules.movimentos.models import Movimento
        mov = db.get(Movimento, nf_origem_id)
        if mov and (data - mov.data_emissao).days <= GARANTIA_LEGAL_DIAS:
            return {"elegivel": True, "garantia_id": None, "origem": "GARANTIA_LEGAL",
                    "data_fim": mov.data_emissao + timedelta(days=GARANTIA_LEGAL_DIAS)}
    return {"elegivel": False, "garantia_id": None, "origem": None, "data_fim": None}


def criar_garantia(db: Session, g: Garantia) -> Garantia:
    from app.modules.modulos_empresa import service as modulos  # claude-2
    if not modulos.ativo_na_coligada(db, g.coligada_id, "SERVICOS"):  # claude-2 — serviços desligado: sem garantia
        raise RegraNegocio("O módulo Serviços e contratos não está em uso nesta empresa (não dá para registrar garantia)")
    if g.prazo_dias <= 0:
        raise RegraNegocio("Prazo de garantia deve ser positivo")
    if not (g.servico_id or g.produto_id):
        raise RegraNegocio("Garantia exige serviço ou produto")
    if not (g.cobertura or "").strip():
        raise RegraNegocio("Descreva a cobertura da garantia")
    parceiro(db, g.cliente_id, g.coligada_id)
    g.data_fim = g.data_inicio + timedelta(days=g.prazo_dias)
    db.add(g)
    db.flush()
    return g


def registrar_ocorrencia_garantia(db: Session, g: Garantia, problema: str, data: date,
                                  chamado_id: int | None) -> OcorrenciaGarantia:
    if g.estado == "CANCELADA":
        raise RegraNegocio("Garantia cancelada")
    o = OcorrenciaGarantia(garantia_id=g.id, data=data, problema=problema, chamado_id=chamado_id)
    if situacao_garantia(g, data) != "VIGENTE":
        o.decisao, o.justificativa = "NAO_COBERTA", f"Fora da vigência ({g.data_inicio:%d/%m/%Y} a {g.data_fim:%d/%m/%Y})"
    g.ocorrencias.append(o)
    db.flush()
    return o


def decidir_ocorrencia(g: Garantia, o: OcorrenciaGarantia, decisao: str, justificativa: str | None) -> OcorrenciaGarantia:
    if decisao == "COBERTA" and situacao_garantia(g, o.data) != "VIGENTE":
        raise RegraNegocio(f"Garantia expirada em {g.data_fim:%d/%m/%Y}: a ocorrência não pode ser coberta")
    if decisao == "NAO_COBERTA" and not (justificativa or "").strip():
        raise RegraNegocio("Negativa de cobertura exige justificativa")
    o.decisao, o.justificativa = decisao, justificativa
    return o


# ---- triagem (ERP-0281) -------------------------------------------------------------------------------------

def abrir_triagem(db: Session, c: Chamado, t: Triagem, criterios: list[dict]) -> Triagem:
    if c.estado not in ("ABERTO", "EM_TRIAGEM", "AGUARDANDO_CLIENTE"):
        raise RegraNegocio(f"Chamado em {c.estado} não vai para triagem")
    if db.scalar(select(Triagem.id).where(Triagem.chamado_id == c.id)):
        raise RegraNegocio("Chamado já tem triagem")
    _validar_pecas(db, c.coligada_id, _json(t.pecas, []))
    if t.tecnico_id:
        tecnico(db, t.tecnico_id, c.coligada_id)
    eleg = elegibilidade(db, c.coligada_id, c.cliente_id, c.produto_id, c.servico_id, c.numero_serie, c.nf_origem_id)
    t.elegivel_garantia, t.garantia_id = eleg["elegivel"], eleg["garantia_id"]
    _, resp, resol, _ = _parametros_sla(db, c)
    pol = politica_do_chamado(db, c)
    t.sla_contratado = f"{pol.codigo if pol else 'Padrão'}: resposta {resp // 60}h, resolução {resol // 60}h úteis"
    for nome in [x["validacao"] for x in criterios] or CRITERIOS_TRIAGEM:
        dados = next((x for x in criterios if x["validacao"] == nome), {"validacao": nome})
        t.criterios.append(CriterioTriagem(validacao=nome, resultado=dados.get("resultado") or "PENDENTE",
                                           observacao=dados.get("observacao")))
    db.add(t)
    if c.estado != "EM_TRIAGEM":
        mover_chamado(db, c, "EM_TRIAGEM", "Triagem técnica iniciada")
    evento(db, c, "TRIAGEM", "Triagem aberta" + (" — garantia elegível" if t.elegivel_garantia else ""))
    db.flush()
    return t


def _validar_pecas(db: Session, coligada_id: int, pecas: list[dict]) -> None:
    for p in pecas:
        produto(db, p["produto_id"], coligada_id)
        if Decimal(str(p["quantidade"])) <= 0:
            raise RegraNegocio("Quantidade de peça deve ser positiva")


def atualizar_triagem(db: Session, t: Triagem, dados: dict, criterios: list[dict] | None) -> Triagem:
    if t.estado != "ABERTA":
        raise RegraNegocio("Triagem concluída não se altera")
    c = db.get(Chamado, t.chamado_id)
    if "pecas" in dados:
        _validar_pecas(db, c.coligada_id, _json(dados["pecas"], []))
    if dados.get("tecnico_id"):
        tecnico(db, dados["tecnico_id"], c.coligada_id)
    for k, v in dados.items():
        setattr(t, k, v)
    if criterios is not None:
        atuais = {x.validacao: x for x in t.criterios}
        for cr in criterios:
            if cr["validacao"] in atuais:
                atuais[cr["validacao"]].resultado = cr.get("resultado") or "PENDENTE"
                atuais[cr["validacao"]].observacao = cr.get("observacao")
            else:
                t.criterios.append(CriterioTriagem(validacao=cr["validacao"], resultado=cr.get("resultado") or "PENDENTE",
                                                   observacao=cr.get("observacao")))
    db.flush()
    return t


def concluir_triagem(db: Session, t: Triagem, decisao: str, justificativa: str | None, validade_dias: int,
                     usuario_id: int | None) -> Triagem:
    if t.estado != "ABERTA":
        raise RegraNegocio("Triagem já concluída")
    pendentes = [x.validacao for x in t.criterios if x.resultado == "PENDENTE"]
    if pendentes:
        raise RegraNegocio("Critérios sem resultado: " + ", ".join(pendentes))
    c = db.get(Chamado, t.chamado_id)
    pecas = _json(t.pecas, [])
    if decisao == "GARANTIA":
        if not t.elegivel_garantia:
            raise RegraNegocio("Sem garantia vigente para este cliente/produto: encaminhe para orçamento")
        if any(x.resultado == "NOK" for x in t.criterios if "mau uso" in x.validacao.lower()):
            raise RegraNegocio("Mau uso constatado: a garantia não cobre; encaminhe para orçamento")
        os_ = OrdemServico(coligada_id=c.coligada_id, filial_id=c.filial_id, tipo="GARANTIA", cliente_id=c.cliente_id,
                           chamado_id=c.id, servico_id=c.servico_id, em_garantia=True, garantia_id=t.garantia_id,
                           descricao_escopo=f"Atendimento em garantia — {t.diagnostico_inicial or t.sintoma}",
                           tecnico_id=t.tecnico_id)
        for p in pecas:
            os_.materiais.append(MaterialOS(produto_id=p["produto_id"], quantidade_prevista=q(p["quantidade"], 4),
                                            cobrar=False))
        if c.servico_id:
            s = db.get(ServicoCatalogo, c.servico_id)
            os_.atividades.append(AtividadeOS(tarefa=s.descricao, servico_id=s.id,
                                              horas_previstas=s.prazo_padrao_horas))
        criar_os(db, os_)
        t.os_id = os_.id
        if t.garantia_id:
            g = db.get(Garantia, t.garantia_id)
            o = registrar_ocorrencia_garantia(db, g, t.diagnostico_inicial or t.sintoma, date.today(), c.id)
            if o.decisao == "EM_ANALISE":
                o.decisao, o.justificativa = "COBERTA", f"Triagem do chamado {c.numero}"
        mover_chamado(db, c, "EM_ATENDIMENTO", f"OS {os_.numero} em garantia")
    elif decisao == "ORCAMENTO":
        orc = OrcamentoServico(coligada_id=c.coligada_id, filial_id=c.filial_id, cliente_id=c.cliente_id,
                               chamado_id=c.id, validade=date.today() + timedelta(days=validade_dias),
                               observacao=t.diagnostico_inicial)
        itens = []
        if c.servico_id:
            itens.append({"tipo": "SERVICO", "servico_id": c.servico_id, "quantidade": Decimal(1)})
        itens += [{"tipo": "MATERIAL", "produto_id": p["produto_id"], "quantidade": Decimal(str(p["quantidade"]))}
                  for p in pecas]
        salvar_orcamento(db, orc, itens, novo=True)
        t.orcamento_id = orc.id
        mover_chamado(db, c, "AGUARDANDO_CLIENTE", f"Orçamento {orc.numero} aguardando aprovação do cliente")
    elif decisao == "IMPROCEDENTE":
        if not (justificativa or "").strip():
            raise RegraNegocio("Chamado improcedente exige justificativa")
        mover_chamado(db, c, "RESOLVIDO", f"Improcedente: {justificativa}")
    else:
        raise RegraNegocio("Decisão inválida")
    t.estado, t.decisao, t.justificativa, t.concluida_em = "CONCLUIDA", decisao, justificativa, agora()
    db.flush()
    return t


# ---- orçamento (ERP-0282) ------------------------------------------------------------------------------------

def salvar_orcamento(db: Session, o: OrcamentoServico, itens: list[dict], novo: bool = False) -> OrcamentoServico:
    if not novo and o.estado != "RASCUNHO":
        raise RegraNegocio("Só orçamento em rascunho é alterado")
    parceiro(db, o.cliente_id, o.coligada_id)
    if o.chamado_id:
        c = db.get(Chamado, o.chamado_id)
        if c is None or c.coligada_id != o.coligada_id:
            raise RegraNegocio("Chamado não encontrado")
        if c.cliente_id != o.cliente_id:
            raise RegraNegocio("O chamado é de outro cliente")
    o.itens.clear()
    subtotal = iss = horas = ZERO
    for i in itens:
        quantidade = Decimal(str(i["quantidade"]))
        if quantidade <= 0:
            raise RegraNegocio("Quantidade deve ser positiva")
        if i["tipo"] == "SERVICO":
            if not i.get("servico_id"):
                raise RegraNegocio("Item de serviço exige o serviço do catálogo")
            s = servico(db, i["servico_id"], o.coligada_id)
            preco = Decimal(str(i["preco_unitario"])) if i.get("preco_unitario") is not None else s.preco_base
            desc = i.get("descricao") or s.descricao
            horas += quantidade if s.unidade_cobranca == "HORA" else s.prazo_padrao_horas * quantidade
            item = ItemOrcamento(tipo="SERVICO", servico_id=s.id, descricao=desc, quantidade=quantidade,
                                 preco_unitario=preco, total=q(quantidade * preco))
            iss += item.total * s.aliquota_iss / 100
        elif i["tipo"] == "MATERIAL":
            if not i.get("produto_id"):
                raise RegraNegocio("Item de material exige o produto")
            p = produto(db, i["produto_id"], o.coligada_id)
            preco = Decimal(str(i["preco_unitario"])) if i.get("preco_unitario") is not None else p.preco_venda
            item = ItemOrcamento(tipo="MATERIAL", produto_id=p.id, descricao=i.get("descricao") or p.descricao,
                                 quantidade=quantidade, preco_unitario=preco, total=q(quantidade * preco))
        else:
            raise RegraNegocio("Tipo de item inválido")
        if item.preco_unitario < 0:
            raise RegraNegocio("Preço não pode ser negativo")
        subtotal += item.total
        o.itens.append(item)
    o.desconto = q(o.desconto or 0)
    if o.desconto < 0 or o.desconto > subtotal:
        raise RegraNegocio(f"Desconto de {o.desconto} maior que o subtotal ({q(subtotal)})")
    fator = (subtotal - o.desconto) / subtotal if subtotal else Decimal(1)
    o.subtotal, o.total, o.valor_iss, o.horas_previstas = q(subtotal), q(subtotal - o.desconto), q(iss * fator), q(horas, 4)
    if novo:
        o.numero = proximo_numero(db, o.filial_id, "SRV-ORCAMENTO")
        db.add(o)
    db.flush()
    return o


def enviar_orcamento(o: OrcamentoServico) -> OrcamentoServico:
    if o.estado != "RASCUNHO":
        raise RegraNegocio(f"Orçamento {o.estado.lower()}")
    if not o.itens:
        raise RegraNegocio("Orçamento sem itens")
    if o.validade < date.today():
        raise RegraNegocio("Validade da proposta já passou")
    o.estado = "ENVIADO"
    return o


def aprovar_orcamento(db: Session, o: OrcamentoServico) -> OrdemServico:
    if o.estado != "ENVIADO":
        raise RegraNegocio("Só orçamento enviado ao cliente é aprovado")
    if o.validade < date.today():
        raise RegraNegocio(f"Orçamento vencido em {o.validade:%d/%m/%Y}: revise e reenvie")
    c = db.get(Chamado, o.chamado_id) if o.chamado_id else None
    os_ = OrdemServico(coligada_id=o.coligada_id, filial_id=o.filial_id, tipo="ORCAMENTO", cliente_id=o.cliente_id,
                       chamado_id=o.chamado_id, orcamento_id=o.id, valor_previsto=o.total,
                       descricao_escopo=o.observacao or f"Execução do orçamento {o.numero}")
    for i in o.itens:
        if i.tipo == "SERVICO":
            s = db.get(ServicoCatalogo, i.servico_id)
            os_.servico_id = os_.servico_id or s.id
            hora = s.unidade_cobranca == "HORA"
            os_.atividades.append(AtividadeOS(
                tarefa=i.descricao, servico_id=s.id, quantidade=Decimal(1) if hora else i.quantidade,
                horas_previstas=i.quantidade if hora else s.prazo_padrao_horas * i.quantidade,
                preco_unitario=i.preco_unitario))
        else:
            os_.materiais.append(MaterialOS(produto_id=i.produto_id, quantidade_prevista=i.quantidade,
                                            preco_unitario=i.preco_unitario))
    criar_os(db, os_)
    o.estado, o.decidido_em, o.os_id = "APROVADO", agora(), os_.id
    if c and c.estado in ("AGUARDANDO_CLIENTE", "EM_TRIAGEM"):
        mover_chamado(db, c, "EM_ATENDIMENTO", f"Orçamento {o.numero} aprovado; OS {os_.numero}")
    db.flush()
    return os_


def reprovar_orcamento(db: Session, o: OrcamentoServico, motivo: str) -> OrcamentoServico:
    if o.estado != "ENVIADO":
        raise RegraNegocio("Só orçamento enviado é reprovado")
    if not motivo.strip():
        raise RegraNegocio("Informe o motivo da reprovação")
    o.estado, o.motivo, o.decidido_em = "REPROVADO", motivo, agora()
    if o.chamado_id:
        c = db.get(Chamado, o.chamado_id)
        evento(db, c, "INTERACAO", f"Orçamento {o.numero} reprovado pelo cliente: {motivo}")
    db.flush()
    return o


# ---- técnicos e agenda (ERP-0284) ----------------------------------------------------------------------------

def tecnico(db: Session, tecnico_id: int, coligada_id: int) -> Tecnico:
    t = db.get(Tecnico, tecnico_id)
    if t is None or t.coligada_id != coligada_id:
        raise RegraNegocio("Técnico não encontrado")
    if not t.ativo:
        raise RegraNegocio(f"Técnico {t.nome} inativo")
    return t


def validar_tecnico(t: Tecnico) -> None:
    if _hora(t.jornada_inicio) >= _hora(t.jornada_fim):
        raise RegraNegocio("Jornada: início deve ser antes do fim")
    if t.deslocamento_padrao_min < 0:
        raise RegraNegocio("Deslocamento não pode ser negativo")
    for h in [x for x in t.habilidades.split(",") if x.strip()]:
        if h.strip() not in CATEGORIAS:
            raise RegraNegocio(f"Habilidade {h} não é categoria do catálogo")


def validar_visita(db: Session, t: Tecnico, filial_id: int, inicio: datetime, fim: datetime, uf: str | None,
                   deslocamento: int, categoria: str | None, ignorar_id: int | None = None) -> None:
    if fim <= inicio:
        raise RegraNegocio("Fim da visita deve ser depois do início")
    if fim.date() != inicio.date():
        raise RegraNegocio("Visita deve começar e terminar no mesmo dia")
    if inicio.time() < _hora(t.jornada_inicio) or fim.time() > _hora(t.jornada_fim):
        raise RegraNegocio(f"Fora da jornada de {t.nome} ({t.jornada_inicio}–{t.jornada_fim})")
    if (inicio - timedelta(minutes=deslocamento)).time() < _hora(t.jornada_inicio):
        raise RegraNegocio(f"Deslocamento de {deslocamento} min começa antes da jornada ({t.jornada_inicio})")
    cal = Calendario(db, filial_id, "00:00", "23:59", True)
    if not cal.util(inicio.date()):
        fds = inicio.weekday() >= 5
        if not (fds and t.atende_fim_semana):
            raise RegraNegocio(f"{inicio:%d/%m/%Y} não é dia útil no calendário da filial")
    ufs = [x.strip().upper() for x in t.regiao_ufs.split(",") if x.strip()]
    if ufs and uf and uf.upper() not in ufs:
        raise RegraNegocio(f"{t.nome} não atende a UF {uf} (região: {', '.join(ufs)})")
    habilidades = [x.strip() for x in t.habilidades.split(",") if x.strip()]
    if habilidades and categoria and categoria not in habilidades:
        raise RegraNegocio(f"{t.nome} não tem habilidade em {categoria}")
    inicio_ocupado = inicio - timedelta(minutes=deslocamento)
    for v in db.scalars(select(Visita).where(Visita.tecnico_id == t.id, Visita.estado == "AGENDADA",
                                             Visita.inicio >= datetime.combine(inicio.date(), time(0)),
                                             Visita.inicio < datetime.combine(inicio.date() + timedelta(days=1), time(0)))):
        if v.id == ignorar_id:
            continue
        if inicio_ocupado < v.fim and v.inicio - timedelta(minutes=v.deslocamento_min) < fim:
            raise RegraNegocio(f"Conflito com a visita das {v.inicio:%H:%M} às {v.fim:%H:%M} "
                               f"(considerando {deslocamento} min de deslocamento)")


def agendar_visita(db: Session, v: Visita, filial_id: int, coligada_id: int, categoria: str | None) -> Visita:
    t = tecnico(db, v.tecnico_id, coligada_id)
    p = parceiro(db, v.cliente_id, coligada_id)
    v.uf = v.uf or p.uf
    v.endereco = v.endereco or ", ".join(x for x in (p.logradouro, p.numero, p.bairro, p.cidade) if x)
    if v.deslocamento_min is None:
        v.deslocamento_min = t.deslocamento_padrao_min
    validar_visita(db, t, filial_id, v.inicio, v.fim, v.uf, v.deslocamento_min, categoria, v.id)
    from app.modules.folha import v10_sst  # claude-2 — V10 D2 (AUT-065, V10-PES-05): aptidão SST do técnico
    v10_sst.exigir_apto(db, t.funcionario_id, [v10_sst.chave_de("CATEGORIA", categoria)] if categoria else [],
                        v.inicio.date(), t.nome)
    db.add(v)
    db.flush()
    return v


def disponibilidade(db: Session, t: Tecnico, filial_id: int, dia: date) -> dict:
    cal = Calendario(db, filial_id, "00:00", "23:59", True)
    if not cal.util(dia) and not (dia.weekday() >= 5 and t.atende_fim_semana):
        return {"dia": dia, "util": False, "livres": [], "visitas": []}
    ini, fim = datetime.combine(dia, _hora(t.jornada_inicio)), datetime.combine(dia, _hora(t.jornada_fim))
    visitas = list(db.scalars(select(Visita).where(Visita.tecnico_id == t.id, Visita.estado == "AGENDADA",
                                                   Visita.inicio >= ini.replace(hour=0, minute=0),
                                                   Visita.inicio < ini.replace(hour=0, minute=0) + timedelta(days=1))
                              .order_by(Visita.inicio)))
    livres, cur = [], ini
    for v in visitas:
        ocupado = v.inicio - timedelta(minutes=v.deslocamento_min)
        if ocupado > cur:
            livres.append({"inicio": cur, "fim": ocupado})
        cur = max(cur, v.fim)
    if cur < fim:
        livres.append({"inicio": cur, "fim": fim})
    return {"dia": dia, "util": True, "livres": livres,
            "visitas": [{"id": v.id, "inicio": v.inicio, "fim": v.fim, "os_id": v.os_id} for v in visitas]}


# ---- ordem de serviço (ERP-0283) -----------------------------------------------------------------------------

def criar_os(db: Session, o: OrdemServico) -> OrdemServico:
    p = parceiro(db, o.cliente_id, o.coligada_id)
    o.uf = o.uf or p.uf
    o.endereco = o.endereco or ", ".join(x for x in (p.logradouro, p.numero, p.bairro, p.cidade) if x)
    if o.servico_id:
        servico(db, o.servico_id, o.coligada_id)
    if o.tecnico_id:
        tecnico(db, o.tecnico_id, o.coligada_id)
    for a in o.atividades:  # padrões das colunas antes do flush
        a.quantidade = a.quantidade if a.quantidade is not None else Decimal(1)
        a.horas_previstas = a.horas_previstas or ZERO
        a.horas_realizadas = a.horas_realizadas or ZERO
        a.preco_unitario = a.preco_unitario or ZERO
        a.concluida = bool(a.concluida)
    for m in o.materiais:
        m.quantidade_prevista = m.quantidade_prevista or ZERO
        m.quantidade_consumida = m.quantidade_consumida or ZERO
        m.quantidade_devolvida = m.quantidade_devolvida or ZERO
        m.custo_unitario = m.custo_unitario or ZERO
        m.preco_unitario = m.preco_unitario or ZERO
        m.cobrar = True if m.cobrar is None else m.cobrar
        produto(db, m.produto_id, o.coligada_id)
        if m.quantidade_prevista < 0:
            raise RegraNegocio("Quantidade prevista não pode ser negativa")
    o.local_id = o.local_id or local_padrao(db, o.filial_id)
    if not o.valor_previsto:
        o.valor_previsto = q(sum((a.quantidade * a.preco_unitario for a in o.atividades), ZERO) +
                             sum((m.quantidade_prevista * m.preco_unitario for m in o.materiais if m.cobrar), ZERO))
    o.numero = proximo_numero(db, o.filial_id, "SRV-OS")
    db.add(o)
    db.flush()
    if o.chamado_id:
        c = db.get(Chamado, o.chamado_id)
        evento(db, c, "OS", f"OS {o.numero} ({o.tipo}) aberta")
    from app.modules.modulos_empresa import service as modulos  # claude-2 — kit só com o estoque ligado
    if (o.tipo in ("GARANTIA", "ORCAMENTO") and any(m.quantidade_prevista > 0 for m in o.materiais)
            and modulos.ativo(db, o.filial_id, "ESTOQUE")):  # claude-2
        from app.modules.servicos import v10_os  # claude-2 — V10 AUT-013: reserva o kit e pede a falta ao Compras
        v10_os.reservar_kit(db, o, db.info.get("usuario_id"))
    return o


def disponibilidade_materiais(db: Session, o: OrdemServico) -> list[dict]:
    from app.modules.estoque import service as estoque
    faltas = []
    for m in o.materiais:
        from app.modules.servicos import v10_os  # claude-2 — V10 AUT-013/SER-04: a reserva e o kit da própria OS contam
        necessario = m.quantidade_prevista - m.quantidade_consumida - (m.quantidade_kit or ZERO)
        if necessario <= 0:
            continue
        p = db.get(Produto, m.produto_id)
        if not p.controla_estoque:
            continue
        disp = estoque.quantidade_disponivel(db, m.produto_id, o.local_id) + v10_os.reservado_pela_os(db, o, m.produto_id)
        if disp < necessario:
            faltas.append({"produto": f"{p.codigo} {p.descricao}", "necessario": necessario, "disponivel": disp})
    return faltas


def agendar_os(db: Session, o: OrdemServico, tecnico_id: int, inicio: datetime, fim: datetime,
               deslocamento: int | None) -> Visita:
    if o.estado not in ("ABERTA", "AGENDADA"):
        raise RegraNegocio(f"OS {o.estado.lower()} não pode ser agendada")
    from app.modules.servicos import v10_os  # claude-2 — V10-SER-02: pré-visita aprovada, quando o serviço pede
    v10_os.exigir_previsita(db, o)
    faltas = disponibilidade_materiais(db, o)
    if faltas:
        f = faltas[0]
        raise RegraNegocio(f"Material indisponível: {f['produto']} (necessário {q(f['necessario'], 4).normalize()}, "
                           f"disponível {q(f['disponivel'], 4).normalize()})")
    for v in db.scalars(select(Visita).where(Visita.os_id == o.id, Visita.estado == "AGENDADA")):
        v.estado, v.observacao = "CANCELADA", "Reagendada"
    db.flush()
    categoria = db.get(ServicoCatalogo, o.servico_id).categoria if o.servico_id else None
    if o.servico_id:  # claude-2 — V10 D2: requisito SST do serviço específico
        from app.modules.folha import v10_sst
        v10_sst.exigir_apto(db, tecnico(db, tecnico_id, o.coligada_id).funcionario_id,
                            [v10_sst.chave_de("SERVICO", o.servico_id)], inicio.date(),
                            tecnico(db, tecnico_id, o.coligada_id).nome)
    v = Visita(tecnico_id=tecnico_id, os_id=o.id, cliente_id=o.cliente_id, endereco=o.endereco, uf=o.uf,
               inicio=inicio, fim=fim, deslocamento_min=deslocamento)
    agendar_visita(db, v, o.filial_id, o.coligada_id, categoria)
    o.tecnico_id, o.agendamento_inicio, o.agendamento_fim, o.estado = tecnico_id, inicio, fim, "AGENDADA"
    db.flush()
    return v


def iniciar_os(db: Session, o: OrdemServico, checklist_id: int | None) -> ExecucaoOS:
    if o.estado != "AGENDADA":
        raise RegraNegocio("Só OS agendada é iniciada")
    checklist_id = checklist_id or (db.get(ServicoCatalogo, o.servico_id).checklist_id if o.servico_id else None)
    e = ExecucaoOS(os_id=o.id, tecnico_id=o.tecnico_id, checklist_id=checklist_id, chegada=agora())
    if checklist_id:
        modelo = db.get(ModeloChecklist, checklist_id)
        if modelo is None or modelo.coligada_id != o.coligada_id:
            raise RegraNegocio("Checklist não encontrado")
        for i in _json(modelo.itens, []):
            e.itens.append(ItemChecklistExecucao(
                criterio=i["criterio"], tipo=i.get("tipo", "OK_NOK"), obrigatorio=i.get("obrigatorio", True),
                exige_evidencia=i.get("exige_evidencia", False), unidade=i.get("unidade"),
                minimo=Decimal(str(i["minimo"])) if i.get("minimo") is not None else None,
                maximo=Decimal(str(i["maximo"])) if i.get("maximo") is not None else None))
    db.add(e)
    o.estado = "EM_EXECUCAO"
    db.flush()
    return e


def apontar_atividade(o: OrdemServico, a: AtividadeOS, horas: Decimal, concluida: bool, responsavel: str | None):
    if o.estado != "EM_EXECUCAO":
        raise RegraNegocio("Apontamento só com a OS em execução")
    if horas < 0:
        raise RegraNegocio("Horas não podem ser negativas")
    a.horas_realizadas, a.concluida = q(horas, 4), concluida
    a.responsavel = responsavel or a.responsavel
    return a


def consumir(db: Session, o: OrdemServico, itens: list[dict]) -> list[MaterialOS]:
    from app.modules.estoque import service as estoque
    if o.estado != "EM_EXECUCAO":
        raise RegraNegocio("Consumo de peças só com a OS em execução")
    usados = []
    for i in itens:
        p = produto(db, i["produto_id"], o.coligada_id)
        qtd = Decimal(str(i["quantidade"]))
        if qtd <= 0:
            raise RegraNegocio("Quantidade consumida deve ser positiva")
        m = next((x for x in o.materiais if x.produto_id == p.id), None)
        if m is None:
            m = MaterialOS(produto_id=p.id, quantidade_prevista=ZERO, preco_unitario=p.preco_venda,
                           cobrar=not o.em_garantia)
            o.materiais.append(m)
        # claude-2 — V10-SER-04: primeiro baixa o kit do técnico; o resto sai do local da OS consumindo a reserva dela
        from app.modules.servicos import v10_os
        no_kit = min(qtd, m.quantidade_kit or ZERO)
        if no_kit > 0:
            tec = db.get(Tecnico, o.tecnico_id)
            kk = estoque.baixar(db, produto=p, local_id=tec.local_id, data=date.today(), quantidade=no_kit,
                                historico=f"OS {o.numero} — consumo do kit do técnico")
            m.quantidade_kit = q((m.quantidade_kit or ZERO) - no_kit, 4)
        resto = qtd - no_kit
        kr = estoque.baixar(db, produto=p, local_id=o.local_id, data=date.today(), quantidade=resto,
                            reservas={r.id for r in v10_os.reservas_da_os(db, o)},
                            historico=f"OS {o.numero} — consumo em serviço") if resto > 0 else None
        k = SimpleNamespace(custo_unitario=((no_kit * kk.custo_unitario if no_kit > 0 else ZERO)
                                            + (resto * kr.custo_unitario if kr else ZERO)) / qtd)
        total_ant = (m.quantidade_consumida or ZERO) * (m.custo_unitario or ZERO)
        m.quantidade_consumida = q((m.quantidade_consumida or ZERO) + qtd, 4)
        m.custo_unitario = q((total_ant + qtd * k.custo_unitario) / m.quantidade_consumida, 4)
        if not m.preco_unitario:
            m.preco_unitario = p.preco_venda
        usados.append(m)
    db.flush()
    return usados


def devolver_material(db: Session, o: OrdemServico, produto_id: int, quantidade: Decimal) -> MaterialOS:
    from app.modules.estoque import service as estoque
    if o.estado not in ("EM_EXECUCAO", "CONCLUIDA", "CANCELADA"):
        raise RegraNegocio(f"OS {o.estado.lower()} não devolve material")
    m = next((x for x in o.materiais if x.produto_id == produto_id), None)
    saldo = (m.quantidade_consumida - m.quantidade_devolvida) if m else ZERO
    if quantidade <= 0 or quantidade > saldo:
        raise RegraNegocio(f"Devolução de {quantidade} maior que o consumido líquido ({q(saldo, 4).normalize()})")
    estoque.entrada(db, produto=db.get(Produto, produto_id), local_id=o.local_id, data=date.today(),
                    quantidade=quantidade, custo_unitario=m.custo_unitario,
                    historico=f"OS {o.numero} — devolução de peça não aplicada")
    m.quantidade_devolvida = q(m.quantidade_devolvida + quantidade, 4)
    db.flush()
    return m


def atualizar_execucao(e: ExecucaoOS, dados: dict, itens: list[dict] | None) -> ExecucaoOS:
    if e.estado != "EM_ANDAMENTO":
        raise RegraNegocio("Execução concluída não se altera")
    for k, v in dados.items():
        setattr(e, k, v)
    if itens:
        por_id = {x.id: x for x in e.itens}
        for i in itens:
            item = por_id.get(i["id"])
            if item is None:
                raise RegraNegocio(f"Item de checklist {i['id']} não pertence à execução")
            item.evidencia = i.get("evidencia", item.evidencia)
            if item.tipo == "MEDICAO" and i.get("valor_medido") is not None:
                v = Decimal(str(i["valor_medido"]))
                item.valor_medido = v
                fora = (item.minimo is not None and v < item.minimo) or (item.maximo is not None and v > item.maximo)
                item.resultado = "NOK" if fora else "OK"
            elif i.get("resultado"):
                item.resultado = i["resultado"]
    return e


def concluir_execucao(db: Session, o: OrdemServico, e: ExecucaoOS) -> OrdemServico:
    if o.estado != "EM_EXECUCAO" or e.estado != "EM_ANDAMENTO":
        raise RegraNegocio("Execução não está em andamento")
    if not (e.chegada and e.saida) or e.saida <= e.chegada:
        raise RegraNegocio("Informe chegada e saída (saída depois da chegada)")
    if not (e.procedimentos or "").strip():
        raise RegraNegocio("Descreva os procedimentos executados")
    pendentes = [i.criterio for i in e.itens if i.obrigatorio and i.resultado == "PENDENTE"]
    if pendentes:
        raise RegraNegocio("Checklist incompleto: " + ", ".join(pendentes))
    sem_evid = [i.criterio for i in e.itens if i.exige_evidencia and i.resultado != "NA" and not i.evidencia]
    if sem_evid:
        raise RegraNegocio("Evidência obrigatória em: " + ", ".join(sem_evid))
    reprovados = [i.criterio for i in e.itens if i.obrigatorio and i.resultado == "NOK"]
    if reprovados:
        raise RegraNegocio("Item obrigatório reprovado no checklist: " + ", ".join(reprovados) +
                           " — corrija e registre nova medição antes de concluir")
    e.horas = q(Decimal((e.saida - e.chegada).total_seconds()) / 3600, 4)
    abertas = [a for a in o.atividades if not a.horas_realizadas]
    if abertas and e.horas:
        for a, h in zip(abertas, ratear(e.horas, [a.horas_previstas or Decimal(1) for a in abertas])):
            a.horas_realizadas = h
    for a in o.atividades:
        a.concluida = True
    e.estado, o.estado, o.concluida_em = "CONCLUIDA", "CONCLUIDA", agora()
    for v in db.scalars(select(Visita).where(Visita.os_id == o.id, Visita.estado == "AGENDADA")):
        v.estado = "REALIZADA"
    db.flush()
    return o


def aceitar_os(db: Session, o: OrdemServico, responsavel: str, assinatura: str, pendencias: str | None,
               observacao: str | None) -> OrdemServico:
    if o.estado != "CONCLUIDA":
        raise RegraNegocio("Aceite só de OS concluída")
    if not responsavel.strip() or not assinatura.strip():
        raise RegraNegocio("Aceite exige o responsável do cliente e a assinatura")
    from app.modules.servicos import v10_os  # claude-2 — V10-SER-04/SER-05: kit conciliado e pesquisa de satisfação
    v10_os.exigir_kit_conciliado(db, o)
    o.responsavel_cliente, o.assinatura_aceite = responsavel, assinatura
    o.pendencias_aceite, o.observacao_cliente, o.aceite_em = pendencias, observacao, agora()
    o.estado = "ENCERRADA" if o.em_garantia else "ACEITA"
    s = db.get(ServicoCatalogo, o.servico_id) if o.servico_id else None
    if s and s.garantia_dias > 0 and not o.em_garantia:
        c = db.get(Chamado, o.chamado_id) if o.chamado_id else None
        criar_garantia(db, Garantia(
            coligada_id=o.coligada_id, os_id=o.id, cliente_id=o.cliente_id, servico_id=s.id,
            produto_id=c.produto_id if c else None, numero_serie=c.numero_serie if c else None,
            data_inicio=date.today(), prazo_dias=s.garantia_dias,
            cobertura=f"{s.descricao}: mão de obra e peças aplicadas na OS {o.numero}",
            exclusoes="Mau uso, intervenção de terceiros, desgaste natural e danos externos"))
    if o.chamado_id:
        c = db.get(Chamado, o.chamado_id)
        if c.estado not in CHAMADO_FECHADO:
            if c.estado == "AGUARDANDO_CLIENTE":
                mover_chamado(db, c, "EM_ATENDIMENTO", "Retomado para aceite")
            if c.estado in ("EM_TRIAGEM", "EM_ATENDIMENTO"):
                mover_chamado(db, c, "RESOLVIDO", f"OS {o.numero} aceita por {responsavel}", checar_os=False)
    v10_os.liberar_reservas(db, o, f"OS {o.numero} aceita")
    v10_os.abrir_pesquisa(db, o)
    db.flush()
    return o


def cancelar_os(db: Session, o: OrdemServico, motivo: str) -> OrdemServico:
    from app.modules.estoque import service as estoque
    if o.estado in OS_FINAL:
        raise RegraNegocio(f"OS {o.estado.lower()} não pode ser cancelada")
    if not motivo.strip():
        raise RegraNegocio("Informe o motivo do cancelamento")
    for m in o.materiais:
        saldo = m.quantidade_consumida - m.quantidade_devolvida
        if saldo > 0:
            estoque.entrada(db, produto=db.get(Produto, m.produto_id), local_id=o.local_id, data=date.today(),
                            quantidade=saldo, custo_unitario=m.custo_unitario,
                            historico=f"OS {o.numero} cancelada — retorno de peças")
            m.quantidade_devolvida = m.quantidade_consumida
    for v in db.scalars(select(Visita).where(Visita.os_id == o.id, Visita.estado == "AGENDADA")):
        v.estado, v.observacao = "CANCELADA", "OS cancelada"
    from app.modules.servicos import v10_os  # claude-2 — V10 AUT-013/SER-04: libera a reserva e devolve o kit
    if any((m.quantidade_kit or ZERO) > 0 for m in o.materiais):
        v10_os.devolver_kit(db, o)
    v10_os.liberar_reservas(db, o, f"OS {o.numero} cancelada")
    o.estado, o.motivo_cancelamento = "CANCELADA", motivo
    if o.chamado_id:
        evento(db, db.get(Chamado, o.chamado_id), "OS", f"OS {o.numero} cancelada: {motivo}")
    db.flush()
    return o


# ---- faturamento (ERP-0287) ------------------------------------------------------------------------------------

def _itens_faturar(db: Session, o: OrdemServico) -> tuple[list[ItemFaturamento], Decimal]:
    if o.orcamento_id:
        orc = db.get(OrcamentoServico, o.orcamento_id)
        return [ItemFaturamento(descricao=i.descricao, servico_id=i.servico_id, produto_id=i.produto_id,
                                quantidade=i.quantidade, valor_unitario=i.preco_unitario, total=i.total)
                for i in orc.itens], orc.desconto
    itens = []
    for a in o.atividades:
        s = db.get(ServicoCatalogo, a.servico_id) if a.servico_id else None
        preco = a.preco_unitario or (s.preco_base if s else ZERO)
        qtd = (a.horas_realizadas or a.horas_previstas) if s and s.unidade_cobranca == "HORA" else a.quantidade
        if preco and qtd:
            itens.append(ItemFaturamento(descricao=a.tarefa, servico_id=a.servico_id, quantidade=qtd,
                                         valor_unitario=preco, total=q(qtd * preco)))
    for m in o.materiais:
        qtd = m.quantidade_consumida - m.quantidade_devolvida
        if m.cobrar and qtd > 0:
            p = db.get(Produto, m.produto_id)
            itens.append(ItemFaturamento(descricao=f"Material aplicado: {p.descricao}", produto_id=p.id, quantidade=qtd,
                                         valor_unitario=m.preco_unitario, total=q(qtd * m.preco_unitario)))
    return itens, ZERO


def retencoes_sugeridas(tomador: Parceiro, base: Decimal, s: ServicoCatalogo | None) -> dict:
    """PJ: IRRF 1,5% e PIS/COFINS/CSLL 4,65% (dispensados abaixo de R$ 10,00); INSS 11% na cessão de mão de obra;
    ISS retido quando o serviço do catálogo prevê. Sugestão parametrizada — conferir com a legislação municipal."""
    r = {"iss_retido": False, "retencao_irrf": ZERO, "retencao_pis": ZERO, "retencao_cofins": ZERO,
         "retencao_csll": ZERO, "retencao_inss": ZERO}
    if tomador.tipo_pessoa != "J":
        return r
    irrf = q(base * Decimal("0.015"))
    if irrf >= 10:
        r["retencao_irrf"] = irrf
    pis, cofins, csll = q(base * Decimal("0.0065")), q(base * Decimal("0.03")), q(base * Decimal("0.01"))
    if pis + cofins + csll >= 10:
        r.update(retencao_pis=pis, retencao_cofins=cofins, retencao_csll=csll)
    if s and s.retem_inss:
        r["retencao_inss"] = q(base * Decimal("0.11"))
    r["iss_retido"] = bool(s and s.iss_retido)
    return r


def totalizar_faturamento(f: FaturamentoServico) -> None:
    f.valor_servicos = q(sum((i.total for i in f.itens), ZERO))
    if f.desconto < 0 or f.desconto > f.valor_servicos:
        raise RegraNegocio("Desconto maior que o valor dos serviços")
    base = f.valor_servicos - f.desconto
    f.valor_iss = q(base * f.aliquota_iss / 100)
    retencoes = f.retencao_irrf + f.retencao_pis + f.retencao_cofins + f.retencao_csll + f.retencao_inss
    f.valor_liquido = q(base - retencoes - (f.valor_iss if f.iss_retido else 0))
    if f.valor_liquido <= 0:
        raise RegraNegocio("Retenções consomem todo o valor do faturamento")


def preparar_faturamento(db: Session, o: OrdemServico, documento: str, condicao_id: int | None,
                         natureza_id: int | None, aplicar_retencoes: bool) -> FaturamentoServico:
    if o.em_garantia:
        raise RegraNegocio("OS em garantia não é faturada")
    if o.estado != "ACEITA":
        raise RegraNegocio("Só OS aceita pelo cliente é faturada")
    ativo = db.scalar(select(FaturamentoServico).where(FaturamentoServico.os_id == o.id,
                                                       FaturamentoServico.estado != "CANCELADO").limit(1))
    if ativo:
        raise RegraNegocio(f"OS {o.numero} já tem o faturamento {ativo.numero}")
    if condicao_id:
        cond = db.get(CondicaoPagamento, condicao_id)
        if cond is None or cond.coligada_id not in (None, o.coligada_id):
            raise RegraNegocio("Condição de pagamento não encontrada")
    elif documento == "RECIBO":
        raise RegraNegocio("Recibo exige condição de pagamento")
    from app.modules.core.models import Filial
    tomador = parceiro(db, o.cliente_id, o.coligada_id, "Tomador")
    filial = db.get(Filial, o.filial_id)
    s = db.get(ServicoCatalogo, o.servico_id) if o.servico_id else None
    itens, desconto = _itens_faturar(db, o)
    if not itens:
        raise RegraNegocio("OS sem itens faturáveis (serviço com preço ou material cobrável)")
    no_local = s and s.categoria in ("INSTALACAO", "MONTAGEM")  # LC 116, art. 3º: ISS no local da obra/instalação
    f = FaturamentoServico(coligada_id=o.coligada_id, filial_id=o.filial_id, os_id=o.id, tomador_id=tomador.id,
                           documento=documento, condicao_pagamento_id=condicao_id, natureza_id=natureza_id,
                           municipio_servico=(tomador.codigo_ibge if no_local and tomador.codigo_ibge else filial.codigo_ibge),
                           codigo_servico=s.codigo_tributacao_nacional if s else "",
                           discriminacao=f"OS {o.numero} — {o.descricao_escopo}"[:1000],
                           aliquota_iss=s.aliquota_iss if s else Decimal(5), desconto=desconto, iss_retido=False,
                           retencao_irrf=ZERO, retencao_pis=ZERO, retencao_cofins=ZERO, retencao_csll=ZERO,
                           retencao_inss=ZERO)
    f.itens.extend(itens)
    base = sum((i.total for i in itens), ZERO) - desconto
    if aplicar_retencoes:
        for k, v in retencoes_sugeridas(tomador, base, s).items():
            setattr(f, k, v)
    if documento == "NFSE" and len(f.codigo_servico) != 6:
        raise RegraNegocio("NFS-e exige o serviço do catálogo com código de tributação nacional na OS")
    totalizar_faturamento(f)
    f.numero = proximo_numero(db, o.filial_id, "SRV-FATURAMENTO")
    db.add(f)
    db.flush()
    return f


def emitir_faturamento(db: Session, f: FaturamentoServico) -> FaturamentoServico:
    from app.modules.core.models import Filial
    from app.modules.fiscal import documentos_service as fiscal
    from app.modules.fiscal.documentos_models import NotaServico
    if f.estado not in ("RASCUNHO", "REJEITADO"):
        raise RegraNegocio(f"Faturamento {f.estado.lower()}")
    o = db.get(OrdemServico, f.os_id)
    if o.estado != "ACEITA":
        raise RegraNegocio("OS não está aceita")
    filial = db.get(Filial, f.filial_id)
    cond = db.get(CondicaoPagamento, f.condicao_pagamento_id) if f.condicao_pagamento_id else None
    vencimentos = cond.vencimentos(date.today()) if cond else [date.today() + timedelta(days=30)]
    from app.modules.modulos_empresa import service as modulos  # claude-2 — fiscal desligado: sai recibo, sem NFS-e
    if f.documento == "NFSE" and modulos.ativo(db, f.filial_id, "FISCAL"):  # claude-2
        n = db.get(NotaServico, f.nfse_id) if f.nfse_id else None
        if n is None:
            n = fiscal.criar_nfse(db, filial, {
                "competencia": date.today(), "tomador_id": f.tomador_id, "municipio_prestacao": f.municipio_servico,
                "codigo_tributacao_nacional": f.codigo_servico, "discriminacao": f.discriminacao,
                "valor_servico": f.valor_servicos, "desconto_incondicionado": f.desconto, "deducoes": Decimal(0),
                "desconto_condicionado": Decimal(0), "regime_especial": 0,
                "aliquota_iss": f.aliquota_iss, "iss_retido": f.iss_retido, "retencao_irrf": f.retencao_irrf,
                "retencao_pis": f.retencao_pis, "retencao_cofins": f.retencao_cofins,
                "retencao_csll": f.retencao_csll, "retencao_inss": f.retencao_inss,
                "natureza_id": f.natureza_id, "vencimento": vencimentos[0]})
            f.nfse_id = n.id
        fiscal.emitir_nfse(db, n, filial)
        if n.estado != "AUTORIZADO":
            f.estado, f.motivo = "REJEITADO", n.motivo
            db.flush()
            return f
        f.titulos = json.dumps([n.titulo_id] if n.titulo_id else [])
    else:
        from app.modules.financeiro import service as financeiro
        titulos = financeiro.gerar_titulos(
            db, filial_id=f.filial_id, tipo="RECEBER", prefixo="SRV", numero=str(f.numero), parceiro_id=f.tomador_id,
            natureza_id=f.natureza_id, emissao=date.today(), total=f.valor_liquido, vencimentos=vencimentos,
            origem="SERVICOS", origem_id=f.id, historico=f"Serviços OS {o.numero}"[:200])
        f.titulos = json.dumps([t.id for t in titulos])
    f.estado, f.emitido_em, f.motivo = "EMITIDO", agora(), None
    o.estado = "FATURADA"
    db.flush()
    return f


def cancelar_faturamento(db: Session, f: FaturamentoServico, motivo: str) -> FaturamentoServico:
    from app.modules.core.models import Filial
    from app.modules.financeiro.models import Titulo
    if f.estado == "CANCELADO":
        raise RegraNegocio("Faturamento já cancelado")
    if not motivo.strip() or len(motivo.strip()) < 15:
        raise RegraNegocio("Justificativa do cancelamento com ao menos 15 caracteres")
    if f.estado == "EMITIDO":
        if f.documento == "NFSE" and f.nfse_id:  # claude-2 — emitido sem NFS-e (fiscal desligado) cancela como recibo
            from app.modules.fiscal import documentos_service as fiscal
            from app.modules.fiscal.documentos_models import NotaServico
            fiscal.cancelar_nfse(db, db.get(NotaServico, f.nfse_id), db.get(Filial, f.filial_id), motivo, 2)
        else:
            from app.modules.contabil import service as contabil
            from app.modules.financeiro import service as financeiro
            titulos = [db.get(Titulo, i) for i in _json(f.titulos, [])]
            if any(t.valor_baixado > 0 for t in titulos):
                raise RegraNegocio("Título do recibo já tem baixa: estorne antes de cancelar")
            financeiro.cancelar_titulos_da_origem(db, "SERVICOS", f.id)
            for t in titulos:
                contabil.estornar_origem(db, "TITULO", t.id, date.today())
        o = db.get(OrdemServico, f.os_id)
        o.estado = "ACEITA"
    f.estado, f.motivo = "CANCELADO", motivo
    db.flush()
    return f


# ---- portal (ERP-0290) ---------------------------------------------------------------------------------------

def portal(db: Session, coligada_id: int, filiais: list[int], cliente: Parceiro) -> dict:
    from app.modules.core.models import Filial
    from app.modules.financeiro.models import Titulo
    chamados = list(db.scalars(select(Chamado).where(Chamado.coligada_id == coligada_id, Chamado.filial_id.in_(filiais),
                                                     Chamado.cliente_id == cliente.id).order_by(Chamado.id.desc())))
    garantias = [g for g in db.scalars(select(Garantia).where(Garantia.coligada_id == coligada_id,
                                                              Garantia.cliente_id == cliente.id))
                 if situacao_garantia(g) == "VIGENTE"]
    visitas = list(db.scalars(select(Visita).where(Visita.cliente_id == cliente.id, Visita.estado == "AGENDADA",
                                                   Visita.inicio >= datetime.combine(date.today(), time(0)))
                              .order_by(Visita.inicio)))
    faturas = list(db.scalars(select(Titulo).where(Titulo.parceiro_id == cliente.id, Titulo.tipo == "RECEBER",
                                                   Titulo.filial_id.in_(filiais), Titulo.status.in_(("ABERTO", "PARCIAL")))
                              .order_by(Titulo.vencimento)))
    filial = db.get(Filial, filiais[0]) if filiais else None
    return {
        "cliente": {"id": cliente.id, "nome": cliente.nome},
        "chamados": [{"id": c.id, "codigo": c.numero, "assunto": c.assunto, "status": c.estado,
                      "atualizacao": c.atualizado_em, "prazo_resolucao": c.prazo_resolucao} for c in chamados],
        "garantias_ativas": [{"id": g.id, "cobertura": g.cobertura, "numero_serie": g.numero_serie,
                              "data_fim": g.data_fim} for g in garantias],
        "visitas_programadas": [{"id": v.id, "inicio": v.inicio, "fim": v.fim, "os_id": v.os_id,
                                 "endereco": v.endereco} for v in visitas],
        "faturas_pendentes": [{"id": t.id, "numero": f"{t.prefixo}{t.numero}/{t.parcela}", "vencimento": t.vencimento,
                               "saldo": float(t.saldo), "vencida": t.vencimento < date.today()} for t in faturas],
        "contato_suporte": {"telefone": filial.telefone if filial else None, "email": filial.email if filial else None},
    }
