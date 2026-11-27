"""Regras da manutenção e facilities (Atlas ERP-0269 a ERP-0278). Funções sem commit; a rota confirma.

Integrações (sempre pelo serviço do outro módulo, nunca na tabela dele):
- patrimônio: o equipamento aponta para o bem (`bens`, só leitura); a execução da OS põe o bem em manutenção por
  `patrimonio.gestao.situacao_uso_manutencao`; a ficha e o painel do bem leem as OS por `patrimonio.integracoes`;
- estoque: `estoque.wms.criar_reserva`/`liberar_reserva` (peças previstas na OS), `estoque.service.baixar` e
  `entrada` (consumo e estorno), `quantidade_disponivel` e `custo_medio` (almoxarifado da manutenção);
- compras: `compras.service.salvar`/`submeter` (requisição de reposição de peça);
- contábil: `contabil.service.lancar`/`estornar_origem` (consumo de peças: D despesa de manutenção / C estoque);
- financeiro: `financeiro.service.gerar_titulos`/`cancelar_titulos_da_origem` (serviço de terceiro na OS e medição
  do contrato de manutenção).
"""
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import Parceiro, Produto
from app.modules.contabil import service as contabil
from app.modules.contabil.models import CentroCusto
from app.modules.core.models import Filial, Usuario
from app.modules.core.service import proximo_numero
from app.modules.manutencao.models import (
    ApontamentoOrdem, ChamadoContrato, ConsumoOrdem, ContratoManutencao, EquipamentoContrato, Equipamento,
    EventoManutencao, EventoParada, EvidenciaSolicitacao, InspecaoFacilities, ItemInspecao, MedicaoContrato,
    OperacaoOrdem, OrdemManutencao, ParadaEquipamento, ParametroManutencao, PecaCompativel, PecaManutencao, PecaOrdem,
    PlanoPreventivo, SolicitacaoManutencao, TarefaPlano,
)
from app.modules.patrimonio.models import Bem

ORIGEM_CONSUMO = "MAN_CONSUMO"  # lançamento contábil e rastreio do estoque, por apontamento
ORIGEM_OS = "MAN_OS"  # título a pagar do serviço de terceiro
ORIGEM_CONTRATO = "MAN_CONTRATO"  # título a pagar da medição do contrato
ORIGEM_RESERVA = "OS_MANUTENCAO"  # origem da reserva no estoque
OS_ABERTAS = ("ABERTA", "PLANEJADA", "EM_EXECUCAO")
DIAS_PERIODICIDADE = {"SEMANAL": 7, "QUINZENAL": 14}
MESES_PERIODICIDADE = {"MENSAL": 1, "BIMESTRAL": 2, "TRIMESTRAL": 3, "SEMESTRAL": 6, "ANUAL": 12}
REQUISICAO_ENCERRADA = ("REPROVADA", "CONCLUIDA", "CANCELADA", "CONSOLIDADA", "ATENDIDA")


def agora() -> datetime:
    return datetime.now().replace(microsecond=0)


def evento(db: Session, tipo: str, id_: int, acao: str, descricao: str = "", filial_id: int | None = None,
           usuario_id: int | None = None) -> None:
    db.add(EventoManutencao(documento_tipo=tipo, documento_id=id_, acao=acao[:40], descricao=(descricao or "")[:500],
                            filial_id=filial_id, usuario_id=usuario_id or db.info.get("usuario_id"),
                            data_hora=datetime.now()))


def eventos(db: Session, tipo: str, id_: int) -> list[EventoManutencao]:
    return list(db.scalars(select(EventoManutencao).where(EventoManutencao.documento_tipo == tipo,
                                                          EventoManutencao.documento_id == id_)
                           .order_by(EventoManutencao.id)))


def somar_periodo(d: date, periodicidade: str, vezes: int = 1) -> date:
    if periodicidade in DIAS_PERIODICIDADE:
        return d + timedelta(days=DIAS_PERIODICIDADE[periodicidade] * vezes)
    from app.modules.patrimonio.gestao import somar_meses
    return somar_meses(d, MESES_PERIODICIDADE[periodicidade] * vezes)


def _horas(inicio: datetime, fim: datetime) -> Decimal:
    return q(Decimal((fim - inicio).total_seconds()) / Decimal(3600))


# ---- parâmetros -------------------------------------------------------------------------------------------------

def parametros(db: Session, coligada_id: int) -> ParametroManutencao:
    p = db.get(ParametroManutencao, coligada_id)
    if p is None:
        p = ParametroManutencao(coligada_id=coligada_id, custo_hora_padrao=ZERO, dias_antecedencia_preventiva=7,
                                dias_alerta_garantia=30)
        db.add(p)
        db.flush()
    return p


def salvar_parametros(db: Session, coligada_id: int, dados) -> ParametroManutencao:
    p = parametros(db, coligada_id)
    for campo in ("conta_despesa_id", "conta_estoque_id"):
        contabil.conta_da_coligada(db, getattr(dados, campo), coligada_id, campo[6:-3].replace("_", " "))
    if dados.natureza_pagar_id is not None:
        from app.modules.cadastros.models import NaturezaFinanceira
        nat = db.get(NaturezaFinanceira, dados.natureza_pagar_id)
        if nat is None or getattr(nat, "coligada_id", None) not in (None, coligada_id):
            raise RegraNegocio("Natureza financeira não encontrada")
    for campo, valor in dados.model_dump().items():
        setattr(p, campo, valor)
    db.flush()
    return p


# ---- validações comuns ---------------------------------------------------------------------------------------

def _usuario(db: Session, usuario_id: int | None, rotulo: str = "Responsável") -> int | None:
    if usuario_id is None:
        return None
    u = db.get(Usuario, usuario_id)
    if u is None or not u.ativo:
        raise RegraNegocio(f"{rotulo} não encontrado ou inativo")
    return u.id


def _produto_estoque(db: Session, produto_id: int, coligada_id: int, rotulo: str = "") -> Produto:
    from app.modules.estoque import wms
    p = wms.produto_valido(db, produto_id, coligada_id, rotulo)
    if not p.controla_estoque:
        raise RegraNegocio(f"{rotulo}produto {p.codigo} não controla estoque")
    return p


def _local(db: Session, local_id: int, filial_id: int):
    from app.modules.estoque import wms
    return wms.local_valido(db, local_id, [filial_id])


def _fornecedor(db: Session, parceiro_id: int, coligada_id: int, rotulo: str = "Fornecedor") -> Parceiro:
    p = db.get(Parceiro, parceiro_id)
    if p is None or p.coligada_id not in (None, coligada_id) or not p.ativo:
        raise RegraNegocio(f"{rotulo} não encontrado")
    if not p.eh_fornecedor:
        raise RegraNegocio(f"{p.nome} não está cadastrado como fornecedor")
    return p


def equipamento_da_filial(db: Session, equipamento_id: int, filiais: list[int], ativo: bool = True) -> Equipamento:
    e = db.get(Equipamento, equipamento_id)
    if e is None or e.filial_id not in filiais:
        raise RegraNegocio("Equipamento não encontrado na filial")
    if ativo and e.status == "INATIVO":
        raise RegraNegocio(f"Equipamento {e.codigo} está inativo")
    return e


def _coligada(db: Session, filial_id: int) -> int:
    return db.get(Filial, filial_id).coligada_id


# ==== ERP-0269 equipamento =====================================================================================

def salvar_equipamento(db: Session, filial: Filial, dados, usuario_id: int, e: Equipamento | None = None
                       ) -> Equipamento:
    if e is not None and e.status == "INATIVO":
        raise RegraNegocio("Equipamento inativo não pode ser alterado: reative antes")
    codigo = dados.codigo.strip().upper()
    repetido = db.scalar(select(Equipamento.id).where(Equipamento.filial_id == filial.id,
                                                      Equipamento.codigo == codigo,
                                                      Equipamento.id != (e.id if e else 0)))
    if repetido:
        raise RegraNegocio(f"Código de equipamento {codigo} já existe na filial")
    valores = dados.model_dump(exclude={"pecas", "codigo"})
    bem = None
    if dados.bem_id is not None:
        bem = db.get(Bem, dados.bem_id)
        if bem is None or bem.filial_id != filial.id:
            raise RegraNegocio("Bem patrimonial não encontrado na filial")
        if bem.status != "ATIVO":
            raise RegraNegocio(f"Bem {bem.plaqueta} está baixado")
        outro = db.scalar(select(Equipamento.codigo).where(Equipamento.bem_id == bem.id,
                                                           Equipamento.id != (e.id if e else 0)))
        if outro:
            raise RegraNegocio(f"Bem {bem.plaqueta} já é o equipamento {outro}")
        from app.modules.patrimonio.models_gestao import BemInfo
        info = db.get(BemInfo, bem.id)
        # contexto do bem propagado sem duplicar a digitação
        valores["descricao"] = valores["descricao"] or bem.descricao
        valores["localizacao"] = valores["localizacao"] or bem.localizacao
        valores["centro_custo_id"] = valores["centro_custo_id"] or bem.centro_custo_id
        valores["numero_serie"] = valores["numero_serie"] or (info.numero_serie if info else None)
        if dados.garantia_fim is not None and dados.garantia_fim < bem.data_aquisicao:
            raise RegraNegocio("Fim da garantia anterior à aquisição do bem")
    if e is not None and e.bem_id != dados.bem_id and db.scalar(select(func.count()).select_from(OrdemManutencao).where(
            OrdemManutencao.equipamento_id == e.id, OrdemManutencao.status == "EM_EXECUCAO")):
        raise RegraNegocio("O bem patrimonial não pode ser trocado com OS em execução")
    if not (valores["descricao"] or "").strip():
        raise RegraNegocio("Descrição é obrigatória (ou vincule o bem patrimonial)")
    if not (valores["localizacao"] or "").strip():
        raise RegraNegocio("Localização é obrigatória (ou vincule o bem patrimonial)")
    if dados.criticidade == "A":
        faltam = [r for c, r in (("fabricante", "fabricante"), ("modelo", "modelo"), ("manual_tecnico", "manual técnico"))
                  if not (valores[c] or "").strip()]
        if faltam:
            raise RegraNegocio(f"Equipamento crítico (A) exige {', '.join(faltam)}")
    if valores["fabricante"] and not valores["modelo"]:
        raise RegraNegocio("Informe o modelo do fabricante")
    if valores["centro_custo_id"] is not None:
        cc = db.get(CentroCusto, valores["centro_custo_id"])
        if cc is None or cc.coligada_id != filial.coligada_id or not cc.ativo:
            raise RegraNegocio("Centro de custo não encontrado na coligada")
    valores["responsavel_id"] = _usuario(db, dados.responsavel_id)
    vistos = set()
    for n, pc in enumerate(dados.pecas, start=1):
        _produto_estoque(db, pc.produto_id, filial.coligada_id, f"Peça {n}: ")
        if pc.produto_id in vistos:
            raise RegraNegocio(f"Peça {n}: produto repetido na lista de peças compatíveis")
        vistos.add(pc.produto_id)
        if pc.quantidade_ideal > 0 and pc.lead_time_dias is None:
            raise RegraNegocio(f"Peça {n}: informe o lead time de reposição (quantidade ideal definida)")
    novo = e is None
    if novo:
        e = Equipamento(filial_id=filial.id, codigo=codigo, status="ATIVO")
        db.add(e)
    e.codigo = codigo
    for campo, valor in valores.items():
        setattr(e, campo, valor.strip() if isinstance(valor, str) else valor)
    e.pecas.clear()
    db.flush()
    e.pecas.extend(PecaCompativel(**pc.model_dump()) for pc in dados.pecas)
    db.flush()
    evento(db, "EQUIPAMENTO", e.id, "Incluído" if novo else "Alterado",
           f"{e.codigo} - {e.descricao}" + (f" (bem {bem.plaqueta})" if bem else ""), e.filial_id, usuario_id)
    return e


def inativar_equipamento(db: Session, e: Equipamento, motivo: str, usuario_id: int) -> Equipamento:
    if e.status == "INATIVO":
        raise RegraNegocio("Equipamento já inativo")
    os_aberta = db.scalar(select(OrdemManutencao.numero).where(OrdemManutencao.equipamento_id == e.id,
                                                               OrdemManutencao.status.in_(OS_ABERTAS)))
    if os_aberta:
        raise RegraNegocio(f"Equipamento com a OS {os_aberta} em aberto")
    plano = db.scalar(select(PlanoPreventivo.numero).where(PlanoPreventivo.equipamento_id == e.id,
                                                           PlanoPreventivo.status == "ATIVO"))
    if plano:
        raise RegraNegocio(f"Equipamento com o plano preventivo {plano} ativo: suspenda ou encerre antes")
    if db.scalar(select(ParadaEquipamento.numero).where(ParadaEquipamento.equipamento_id == e.id,
                                                        ParadaEquipamento.status == "ABERTA")):
        raise RegraNegocio("Equipamento com parada em aberto")
    e.status, e.motivo_inativacao = "INATIVO", motivo
    evento(db, "EQUIPAMENTO", e.id, "Inativado", motivo, e.filial_id, usuario_id)
    db.flush()
    return e


def reativar_equipamento(db: Session, e: Equipamento, usuario_id: int) -> Equipamento:
    if e.status != "INATIVO":
        raise RegraNegocio("Só equipamento inativo pode ser reativado")
    if e.bem_id is not None and db.get(Bem, e.bem_id).status != "ATIVO":
        raise RegraNegocio("O bem patrimonial do equipamento foi baixado")
    e.status, e.motivo_inativacao = "ATIVO", None
    evento(db, "EQUIPAMENTO", e.id, "Reativado", "", e.filial_id, usuario_id)
    db.flush()
    return e


def status_manutencao(db: Session, e: Equipamento) -> dict:
    """Situação calculada do equipamento para a ficha: OS e parada em aberto, próxima preventiva, garantia."""
    os_abertas = db.scalar(select(func.count()).select_from(OrdemManutencao).where(
        OrdemManutencao.equipamento_id == e.id, OrdemManutencao.status.in_(OS_ABERTAS))) or 0
    proxima = db.scalar(select(func.min(PlanoPreventivo.proxima_execucao)).where(
        PlanoPreventivo.equipamento_id == e.id, PlanoPreventivo.status == "ATIVO"))
    parada = db.scalar(select(ParadaEquipamento.numero).where(ParadaEquipamento.equipamento_id == e.id,
                                                              ParadaEquipamento.status == "ABERTA"))
    p = db.get(ParametroManutencao, _coligada(db, e.filial_id))
    alerta = p.dias_alerta_garantia if p else 30
    garantia = None
    if e.garantia_fim:
        garantia = ("VENCIDA" if e.garantia_fim < date.today() else "A_VENCER"
                    if e.garantia_fim <= date.today() + timedelta(days=alerta) else "VIGENTE")
    return {"os_abertas": os_abertas, "proxima_preventiva": proxima, "preventiva_vencida": bool(
        proxima and proxima < date.today()), "parada_aberta": parada, "garantia": garantia}


# ==== ERP-0270 plano preventivo e calendário =====================================================================

def salvar_plano(db: Session, filiais: list[int], dados, usuario_id: int, p: PlanoPreventivo | None = None
                 ) -> PlanoPreventivo:
    if p is not None and p.status not in ("RASCUNHO", "SUSPENSO"):
        raise RegraNegocio("Só plano em rascunho ou suspenso pode ser alterado")
    e = equipamento_da_filial(db, dados.equipamento_id, filiais)
    if p is not None and p.equipamento_id != e.id:
        raise RegraNegocio("O equipamento do plano não pode ser trocado")
    etapas = [t.etapa for t in dados.tarefas]
    if len(set(etapas)) != len(etapas):
        raise RegraNegocio("Etapas repetidas nas tarefas do plano")
    soma = q(sum((t.tempo_horas for t in dados.tarefas), ZERO))
    if soma != q(dados.tempo_padrao_horas):
        raise RegraNegocio(f"A soma dos tempos das tarefas ({soma} h) difere do tempo padrão do plano "
                           f"({q(dados.tempo_padrao_horas)} h)")
    if dados.proxima_execucao < date.today() and (p is None or dados.proxima_execucao != p.proxima_execucao):
        raise RegraNegocio("Próxima execução no passado")
    if e.pecas and not (dados.materiais_estimados or "").strip():
        raise RegraNegocio("Informe os materiais estimados: o equipamento tem peças compatíveis cadastradas")
    if bool(dados.gatilho_uso_intervalo) != bool(dados.gatilho_uso_unidade):
        raise RegraNegocio("Gatilho por uso: informe o intervalo e a unidade (horas, ciclos ou km)")
    novo = p is None
    if novo:
        p = PlanoPreventivo(filial_id=e.filial_id, numero=proximo_numero(db, e.filial_id, "MAN-PLN"),
                            status="RASCUNHO", criado_por=usuario_id)
        db.add(p)
    for campo, valor in dados.model_dump(exclude={"tarefas"}).items():
        setattr(p, campo, valor)
    p.tarefas.clear()
    db.flush()
    p.tarefas.extend(TarefaPlano(**t.model_dump()) for t in dados.tarefas)
    db.flush()
    evento(db, "PLANO", p.id, "Incluído" if novo else "Alterado",
           f"Plano {p.numero} — {e.codigo} {p.periodicidade.lower()} a partir de {p.proxima_execucao:%d/%m/%Y}",
           p.filial_id, usuario_id)
    return p


def ativar_plano(db: Session, p: PlanoPreventivo, usuario_id: int) -> PlanoPreventivo:
    if p.status not in ("RASCUNHO", "SUSPENSO"):
        raise RegraNegocio("Só plano em rascunho ou suspenso pode ser ativado")
    e = db.get(Equipamento, p.equipamento_id)
    if e.status == "INATIVO":
        raise RegraNegocio(f"Equipamento {e.codigo} está inativo")
    if p.proxima_execucao < date.today():
        raise RegraNegocio("Próxima execução no passado: reprograme o plano antes de ativar")
    p.status, p.motivo = "ATIVO", None
    evento(db, "PLANO", p.id, "Ativado", f"Próxima execução em {p.proxima_execucao:%d/%m/%Y}", p.filial_id,
           usuario_id)
    db.flush()
    return p


def suspender_plano(db: Session, p: PlanoPreventivo, motivo: str, usuario_id: int, encerrar: bool = False
                    ) -> PlanoPreventivo:
    if p.status not in (("ATIVO", "SUSPENSO", "RASCUNHO") if encerrar else ("ATIVO",)):
        raise RegraNegocio("Plano não pode ser " + ("encerrado" if encerrar else "suspenso") + " nesta situação")
    if encerrar:
        aberta = db.scalar(select(OrdemManutencao.numero).where(OrdemManutencao.plano_id == p.id,
                                                                OrdemManutencao.status.in_(OS_ABERTAS)))
        if aberta:
            raise RegraNegocio(f"Plano com a OS {aberta} em aberto: conclua ou cancele antes de encerrar")
    p.status, p.motivo = ("ENCERRADO" if encerrar else "SUSPENSO"), motivo
    evento(db, "PLANO", p.id, "Encerrado" if encerrar else "Suspenso", motivo, p.filial_id, usuario_id)
    db.flush()
    return p


def reprogramar_plano(db: Session, p: PlanoPreventivo, nova_data: date, motivo: str, usuario_id: int
                      ) -> PlanoPreventivo:
    if p.status not in ("ATIVO", "SUSPENSO", "RASCUNHO"):
        raise RegraNegocio("Plano encerrado não se reprograma")
    if nova_data < date.today():
        raise RegraNegocio("Nova data no passado")
    anterior, p.proxima_execucao = p.proxima_execucao, nova_data
    evento(db, "PLANO", p.id, "Reprogramado", f"{anterior:%d/%m/%Y} → {nova_data:%d/%m/%Y}: {motivo}", p.filial_id,
           usuario_id)
    db.flush()
    return p


def os_do_plano(db: Session, p: PlanoPreventivo, e: Equipamento, inicio: datetime, usuario_id: int | None,
                origem: str = "PLANO") -> OrdemManutencao:
    """Cria a OS preventiva do plano (usada pela rotina de calendário e pelo gatilho por uso)."""
    o = OrdemManutencao(filial_id=p.filial_id, numero=proximo_numero(db, p.filial_id, "MAN-OS"),
                        tipo="PREVENTIVA", origem=origem, plano_id=p.id, equipamento_id=e.id,
                        descricao_servico=f"Preventiva {p.descricao}\nChecklist: {p.checklist}",
                        equipe_designada=p.tecnico_equipe, prioridade=p.prioridade, inicio_previsto=inicio,
                        fim_previsto=inicio + timedelta(hours=float(p.tempo_padrao_horas)), status="ABERTA",
                        valor_terceiros=ZERO, criado_por=usuario_id)
    o.operacoes.extend(OperacaoOrdem(atividade=f"{t.etapa}. {t.descricao} — aceite: {t.criterio_aceite}"[:200],
                                     tecnico=p.tecnico_equipe, horas=t.tempo_horas, status="PENDENTE")
                       for t in p.tarefas)
    db.add(o)
    db.flush()
    return o


def gerar_preventivas(db: Session, filiais: list[int], ate: date | None, usuario_id: int | None,
                      plano_id: int | None = None) -> list[OrdemManutencao]:
    """OS preventiva de cada plano ativo com execução até `ate` (sem duplicar: um plano tem uma OS em aberto)."""
    criadas: list[OrdemManutencao] = []
    st = select(PlanoPreventivo).where(PlanoPreventivo.filial_id.in_(filiais), PlanoPreventivo.status == "ATIVO")
    if plano_id is not None:
        st = st.where(PlanoPreventivo.id == plano_id)
    for p in db.scalars(st.order_by(PlanoPreventivo.proxima_execucao)):
        limite = ate or date.today() + timedelta(days=parametros(db, _coligada(db, p.filial_id))
                                                 .dias_antecedencia_preventiva)
        if p.proxima_execucao > limite:
            continue
        if db.scalar(select(OrdemManutencao.id).where(OrdemManutencao.plano_id == p.id,
                                                      OrdemManutencao.status.in_(OS_ABERTAS))):
            continue
        e = db.get(Equipamento, p.equipamento_id)
        if e.status == "INATIVO":
            continue
        o = os_do_plano(db, p, e, datetime.combine(p.proxima_execucao, time(8, 0)), usuario_id)
        programada = p.proxima_execucao
        p.proxima_execucao = somar_periodo(programada, p.periodicidade)
        evento(db, "ORDEM", o.id, "Gerada", f"OS {o.numero} pelo plano {p.numero} para {programada:%d/%m/%Y}",
               o.filial_id, usuario_id)
        evento(db, "PLANO", p.id, "OS gerada", f"OS {o.numero} ({programada:%d/%m/%Y}); próxima em "
               f"{p.proxima_execucao:%d/%m/%Y}", p.filial_id, usuario_id)
        criadas.append(o)
    if plano_id is not None and not criadas:
        raise RegraNegocio("Nada a gerar: o plano não está ativo, já tem OS em aberto ou a próxima execução passa "
                           "da data limite")
    return criadas


def calendario(db: Session, filiais: list[int], inicio: date, fim: date, equipamento_id: int | None = None) -> dict:
    """Agenda da manutenção: preventivas previstas pelo plano, OS, paradas, inspeções, garantias e contratos."""
    if fim < inicio:
        raise RegraNegocio("Fim do período anterior ao início")
    if (fim - inicio).days > 92:
        raise RegraNegocio("Período do calendário limitado a 93 dias")
    hoje = date.today()
    equipamentos = {e.id: e for e in db.scalars(select(Equipamento).where(Equipamento.filial_id.in_(filiais)))}
    rot = lambda eid: f"{equipamentos[eid].codigo} - {equipamentos[eid].descricao}" if eid in equipamentos else ""  # noqa: E731
    filtro = (lambda eid: eid == equipamento_id) if equipamento_id else (lambda eid: True)  # noqa: E731
    itens: list[dict] = []
    for p in db.scalars(select(PlanoPreventivo).where(PlanoPreventivo.filial_id.in_(filiais),
                                                      PlanoPreventivo.status == "ATIVO")):
        if not filtro(p.equipamento_id):
            continue
        d, n = p.proxima_execucao, 0
        while d <= fim and n < 400:
            if d >= inicio:
                itens.append({"data": d, "tipo": "PREVENTIVA", "titulo": f"Plano {p.numero} · {p.descricao}",
                              "equipamento": rot(p.equipamento_id), "status": "VENCIDA" if d < hoje else "PREVISTA",
                              "documento_id": p.id, "rota": "/manutencao/planos"})
            n += 1
            d = somar_periodo(p.proxima_execucao, p.periodicidade, n)
    ini_dt, fim_dt = datetime.combine(inicio, time.min), datetime.combine(fim, time.max)
    for o in db.scalars(select(OrdemManutencao).where(
            OrdemManutencao.filial_id.in_(filiais), OrdemManutencao.status != "CANCELADA",
            OrdemManutencao.inicio_previsto <= fim_dt, OrdemManutencao.inicio_previsto >= ini_dt)):
        if filtro(o.equipamento_id):
            atrasada = o.status in OS_ABERTAS and o.fim_previsto < datetime.now()
            itens.append({"data": o.inicio_previsto.date(), "tipo": "OS", "titulo": f"OS {o.numero} · "
                          f"{o.tipo.lower()} · {o.equipe_designada}", "equipamento": rot(o.equipamento_id),
                          "status": "ATRASADA" if atrasada else o.status, "documento_id": o.id,
                          "rota": "/manutencao/ordens"})
    for p in db.scalars(select(ParadaEquipamento).where(
            ParadaEquipamento.filial_id.in_(filiais), ParadaEquipamento.status != "CANCELADA",
            ParadaEquipamento.inicio <= fim_dt, ParadaEquipamento.inicio >= ini_dt)):
        if filtro(p.equipamento_id):
            itens.append({"data": p.inicio.date(), "tipo": "PARADA", "titulo": f"Parada {p.numero} · "
                          f"{p.tipo.replace('_', ' ').lower()}", "equipamento": rot(p.equipamento_id),
                          "status": p.status, "documento_id": p.id, "rota": "/manutencao/paradas"})
    for i in db.scalars(select(InspecaoFacilities).where(
            InspecaoFacilities.filial_id.in_(filiais), InspecaoFacilities.status != "CANCELADA",
            InspecaoFacilities.data >= inicio, InspecaoFacilities.data <= fim)):
        if equipamento_id is None or i.equipamento_id == equipamento_id:
            itens.append({"data": i.data, "tipo": "INSPECAO", "titulo": f"Inspeção {i.numero} · {i.checklist}",
                          "equipamento": rot(i.equipamento_id) if i.equipamento_id else f"{i.unidade} / {i.local}",
                          "status": "ATRASADA" if i.status == "PROGRAMADA" and i.data < hoje else i.status,
                          "documento_id": i.id, "rota": "/manutencao/inspecoes"})
    for e in equipamentos.values():
        if e.garantia_fim and inicio <= e.garantia_fim <= fim and filtro(e.id):
            itens.append({"data": e.garantia_fim, "tipo": "GARANTIA", "titulo": f"Fim da garantia de {e.codigo}",
                          "equipamento": rot(e.id), "status": "VENCIDA" if e.garantia_fim < hoje else "PREVISTA",
                          "documento_id": e.id, "rota": "/manutencao/equipamentos"})
    if equipamento_id is None:
        for c in db.scalars(select(ContratoManutencao).where(
                ContratoManutencao.filial_id.in_(filiais), ContratoManutencao.status == "VIGENTE",
                ContratoManutencao.vigencia_fim >= inicio, ContratoManutencao.vigencia_fim <= fim)):
            itens.append({"data": c.vigencia_fim, "tipo": "CONTRATO", "titulo": f"Fim do contrato {c.numero}",
                          "equipamento": c.unidades_cobertas, "status": "VIGENTE", "documento_id": c.id,
                          "rota": "/manutencao/contratos"})
    itens.sort(key=lambda x: (x["data"], x["tipo"]))
    resumo: dict[str, int] = {}
    for x in itens:
        resumo[x["tipo"]] = resumo.get(x["tipo"], 0) + 1
    return {"inicio": inicio, "fim": fim, "eventos": itens, "resumo": resumo}


# ==== ERP-0271 solicitação ==================================================================================

def salvar_solicitacao(db: Session, filial: Filial, dados, usuario: Usuario, s: SolicitacaoManutencao | None = None
                       ) -> SolicitacaoManutencao:
    if s is not None and s.status != "ABERTA":
        raise RegraNegocio("Só solicitação aberta pode ser alterada")
    e = equipamento_da_filial(db, dados.equipamento_id, [filial.id])
    abertura = s.data_abertura if s else agora()
    if dados.prazo_desejado < abertura.date():
        raise RegraNegocio("Prazo desejado anterior à abertura da solicitação")
    if dados.prioridade == "EMERGENCIA" and dados.impacto_operacao == "SEM_IMPACTO":
        raise RegraNegocio("Emergência exige impacto na operação (parcial ou parado)")
    if dados.impacto_operacao == "PARADO" and not any(x.categoria == "FOTO" for x in dados.evidencias):
        raise RegraNegocio("Equipamento parado: anexe ao menos uma foto como evidência")
    for n, x in enumerate(dados.evidencias, start=1):
        if x.data > date.today():
            raise RegraNegocio(f"Evidência {n}: data futura")
    duplicada = db.scalar(select(SolicitacaoManutencao.numero).where(
        SolicitacaoManutencao.equipamento_id == e.id, SolicitacaoManutencao.status.in_(("ABERTA", "APROVADA")),
        SolicitacaoManutencao.ordem_id.is_(None), SolicitacaoManutencao.id != (s.id if s else 0)))
    if duplicada:
        raise RegraNegocio(f"Já existe a solicitação {duplicada} em aberto para o equipamento {e.codigo}")
    novo = s is None
    if novo:
        s = SolicitacaoManutencao(filial_id=filial.id, numero=proximo_numero(db, filial.id, "MAN-SOL"),
                                  solicitante_id=usuario.id, data_abertura=abertura, status="ABERTA")
        db.add(s)
    for campo, valor in dados.model_dump(exclude={"evidencias"}).items():
        setattr(s, campo, valor)
    s.solicitante = (dados.solicitante or "").strip() or usuario.nome
    s.evidencias.clear()
    db.flush()
    s.evidencias.extend(EvidenciaSolicitacao(**x.model_dump()) for x in dados.evidencias)
    db.flush()
    evento(db, "SOLICITACAO", s.id, "Aberta" if novo else "Alterada",
           f"{e.codigo}: {s.descricao_defeito[:200]} ({s.prioridade.lower()}, {s.impacto_operacao.lower()})",
           s.filial_id, usuario.id)
    if novo:
        from app.modules.integracoes import fluxos
        fluxos.f14_manutencao(db, s)
    return s


def aprovar_solicitacao(db: Session, s: SolicitacaoManutencao, usuario_id: int) -> SolicitacaoManutencao:
    if s.status != "ABERTA":
        raise RegraNegocio("Só solicitação aberta pode ser aprovada")
    s.status, s.triado_por = "APROVADA", usuario_id
    if s.impacto_operacao == "PARADO":
        aberta = db.scalar(select(ParadaEquipamento).where(ParadaEquipamento.equipamento_id == s.equipamento_id,
                                                           ParadaEquipamento.status == "ABERTA"))
        if aberta is None:
            aberta = _abrir_parada(db, db.get(Equipamento, s.equipamento_id), inicio=s.data_abertura,
                                   causa=s.descricao_defeito, impacto=f"Parada informada na solicitação {s.numero}",
                                   usuario_id=usuario_id)
        s.parada_id = aberta.id
    evento(db, "SOLICITACAO", s.id, "Aprovada", "" if not s.parada_id else "parada do equipamento registrada",
           s.filial_id, usuario_id)
    db.flush()
    return s


def recusar_solicitacao(db: Session, s: SolicitacaoManutencao, motivo: str, usuario_id: int, cancelar: bool = False
                        ) -> SolicitacaoManutencao:
    if cancelar:
        if s.status not in ("ABERTA", "APROVADA") or s.ordem_id:
            raise RegraNegocio("Só solicitação aberta ou aprovada sem OS pode ser cancelada")
    elif s.status != "ABERTA":
        raise RegraNegocio("Só solicitação aberta pode ser rejeitada")
    s.status, s.motivo, s.triado_por = ("CANCELADA" if cancelar else "REJEITADA"), motivo, usuario_id
    evento(db, "SOLICITACAO", s.id, "Cancelada" if cancelar else "Rejeitada", motivo, s.filial_id, usuario_id)
    db.flush()
    return s


def gerar_ordem_da_solicitacao(db: Session, s: SolicitacaoManutencao, dados, usuario_id: int) -> OrdemManutencao:
    from app.modules.manutencao.schemas import OrdemIn
    if s.status != "APROVADA":
        raise RegraNegocio("Só solicitação aprovada gera OS")
    if s.ordem_id:
        raise RegraNegocio("Solicitação já tem OS")
    o = salvar_ordem(db, db.get(Filial, s.filial_id), OrdemIn(
        tipo=dados.tipo, equipamento_id=s.equipamento_id, solicitacao_id=s.id,
        descricao_servico=f"Solicitação {s.numero} ({s.solicitante}, {s.local}): {s.descricao_defeito}",
        equipe_designada=dados.equipe_designada, prioridade=s.prioridade, inicio_previsto=dados.inicio_previsto,
        fim_previsto=dados.fim_previsto, custo_estimado=dados.custo_estimado), usuario_id)
    return o


# ==== ERP-0272 ordem de manutenção ==========================================================================

def salvar_ordem(db: Session, filial: Filial, dados, usuario_id: int, o: OrdemManutencao | None = None
                 ) -> OrdemManutencao:
    if o is not None and o.status != "ABERTA":
        raise RegraNegocio("Só OS aberta pode ser alterada (a liberada já reservou as peças)")
    e = equipamento_da_filial(db, dados.equipamento_id, [filial.id])
    if o is not None and o.equipamento_id != e.id:
        raise RegraNegocio("O equipamento da OS não pode ser trocado")
    if dados.fim_previsto <= dados.inicio_previsto:
        raise RegraNegocio("Fim previsto deve ser posterior ao início previsto")
    if dados.solicitacao_id is not None and (o is None or o.solicitacao_id != dados.solicitacao_id):
        s = db.get(SolicitacaoManutencao, dados.solicitacao_id)
        if s is None or s.filial_id != filial.id:
            raise RegraNegocio("Solicitação de origem não encontrada na filial")
        if s.status != "APROVADA" or s.ordem_id:
            raise RegraNegocio(f"Solicitação {s.numero} não está aprovada ou já tem OS")
        if s.equipamento_id != e.id:
            raise RegraNegocio("A solicitação é de outro equipamento")
    if dados.contrato_id is not None and dados.fornecedor_id is not None:
        raise RegraNegocio("OS coberta por contrato não leva serviço de terceiro avulso: o contrato já remunera o "
                           "prestador")
    if dados.contrato_id is not None:
        c = db.get(ContratoManutencao, dados.contrato_id)
        if c is None or c.filial_id != filial.id:
            raise RegraNegocio("Contrato de manutenção não encontrado na filial")
        if c.status != "VIGENTE":
            raise RegraNegocio(f"Contrato {c.numero} não está vigente")
        cobertos = {x.equipamento_id for x in c.equipamentos}
        if cobertos and e.id not in cobertos:
            raise RegraNegocio(f"Equipamento {e.codigo} não é coberto pelo contrato {c.numero}")
    if (dados.valor_terceiros > 0) != (dados.fornecedor_id is not None):
        raise RegraNegocio("Serviço de terceiro exige fornecedor e valor juntos")
    if dados.fornecedor_id is not None:
        _fornecedor(db, dados.fornecedor_id, filial.coligada_id)
        if dados.vencimento_terceiros is None:
            raise RegraNegocio("Informe o vencimento do serviço de terceiro")
    if (dados.fornecedor_id is not None or dados.contrato_id is not None) and dados.custo_estimado is None:
        raise RegraNegocio("Custo estimado é obrigatório para OS com terceiro ou contrato")
    for n, pc in enumerate(dados.pecas, start=1):
        _produto_estoque(db, pc.produto_id, filial.coligada_id, f"Peça {n}: ")
        _local(db, pc.local_id, filial.id)
    novo = o is None
    if novo:
        origem = "SOLICITACAO" if dados.solicitacao_id else "AVULSA"
        o = OrdemManutencao(filial_id=filial.id, numero=proximo_numero(db, filial.id, "MAN-OS"), origem=origem,
                            status="ABERTA", criado_por=usuario_id)
        db.add(o)
    for campo, valor in dados.model_dump(exclude={"operacoes", "pecas"}).items():
        setattr(o, campo, valor)
    o.operacoes.clear()
    o.pecas.clear()
    db.flush()
    o.operacoes.extend(OperacaoOrdem(**x.model_dump(), status="PENDENTE") for x in dados.operacoes)
    o.pecas.extend(PecaOrdem(**x.model_dump()) for x in dados.pecas)
    db.flush()
    if dados.solicitacao_id is not None:
        s = db.get(SolicitacaoManutencao, dados.solicitacao_id)
        s.ordem_id = o.id
        if s.parada_id:
            parada = db.get(ParadaEquipamento, s.parada_id)
            if parada.status == "ABERTA" and parada.ordem_id is None:
                parada.ordem_id = o.id
        evento(db, "SOLICITACAO", s.id, "OS gerada", f"OS {o.numero}", s.filial_id, usuario_id)
    evento(db, "ORDEM", o.id, "Incluída" if novo else "Alterada",
           f"OS {o.numero} {o.tipo.lower()} de {e.codigo} em {o.inicio_previsto:%d/%m/%Y %H:%M}", o.filial_id,
           usuario_id)
    return o


def horas_previstas(o: OrdemManutencao) -> Decimal:
    return q(sum((x.horas for x in o.operacoes if x.status != "CANCELADA"), ZERO))


def liberar_ordem(db: Session, o: OrdemManutencao, usuario_id: int) -> OrdemManutencao:
    """ABERTA → PLANEJADA: confere a programação e reserva as peças previstas no estoque."""
    from app.modules.estoque import wms
    from app.modules.estoque.schemas_wms import ReservaIn, ReservaItemIn
    if o.status != "ABERTA":
        raise RegraNegocio("Só OS aberta pode ser liberada")
    if not o.operacoes:
        raise RegraNegocio("Informe ao menos uma operação antes de liberar a OS")
    e = db.get(Equipamento, o.equipamento_id)
    if e.status == "INATIVO":
        raise RegraNegocio(f"Equipamento {e.codigo} está inativo")
    filial = db.get(Filial, o.filial_id)
    por_local: dict[int, list[PecaOrdem]] = {}
    for pc in o.pecas:
        por_local.setdefault(pc.local_id, []).append(pc)
    expira = max(o.fim_previsto.date(), date.today()) + timedelta(days=7)
    for local_id, pecas in por_local.items():
        r = wms.criar_reserva(db, filial, ReservaIn(local_id=local_id, documento_ref=f"OS manutenção {o.numero}",
                                                    data_expiracao=expira, liberacao_automatica=False,
                                                    itens=[ReservaItemIn(produto_id=pc.produto_id,
                                                                         quantidade=pc.quantidade) for pc in pecas]),
                              usuario_id, origem_tipo=ORIGEM_RESERVA, documento_id=o.id)
        for pc in pecas:
            pc.reserva_id = r.id
    o.status = "PLANEJADA"
    evento(db, "ORDEM", o.id, "Liberada", f"{len(o.operacoes)} operação(ões), {horas_previstas(o)} h previstas"
           + (f"; {len(o.pecas)} peça(s) reservada(s)" if o.pecas else ""), o.filial_id, usuario_id)
    db.flush()
    return o


def _liberar_reservas(db: Session, o: OrdemManutencao, motivo: str, usuario_id: int) -> None:
    from app.modules.estoque import wms
    from app.modules.estoque.models_wms import Reserva
    for rid in {pc.reserva_id for pc in o.pecas if pc.reserva_id}:
        r = db.get(Reserva, rid)
        if r is not None and r.status == "ATIVA":
            wms.liberar_reserva(db, r, motivo, usuario_id)


def _situacao_bem(db: Session, o: OrdemManutencao, em_manutencao: bool) -> None:
    e = db.get(Equipamento, o.equipamento_id)
    if e.bem_id is None:
        return
    from app.modules.patrimonio import gestao as patrimonio
    anterior = patrimonio.situacao_uso_manutencao(db, e.bem_id, em_manutencao, o.situacao_bem_anterior,
                                                  f"OS de manutenção {o.numero}")
    if em_manutencao:
        o.situacao_bem_anterior = anterior


def iniciar_ordem(db: Session, o: OrdemManutencao, usuario_id: int) -> OrdemManutencao:
    if o.status != "PLANEJADA":
        raise RegraNegocio("Só OS liberada (planejada) pode ser iniciada")
    e = db.get(Equipamento, o.equipamento_id)
    if e.status == "INATIVO":
        raise RegraNegocio(f"Equipamento {e.codigo} está inativo")
    outra = db.scalar(select(OrdemManutencao.numero).where(OrdemManutencao.equipamento_id == e.id,
                                                           OrdemManutencao.status == "EM_EXECUCAO"))
    if outra:
        raise RegraNegocio(f"Equipamento {e.codigo} já está na OS {outra} em execução")
    if e.bem_id is not None:
        bem = db.get(Bem, e.bem_id)
        if bem.status != "ATIVO":
            raise RegraNegocio(f"Bem patrimonial {bem.plaqueta} está baixado")
        from app.modules.patrimonio.models_gestao import ManutencaoBem
        propria = db.scalar(select(ManutencaoBem.numero).where(ManutencaoBem.bem_id == bem.id,
                                                               ManutencaoBem.status == "EM_EXECUCAO"))
        if propria:
            raise RegraNegocio(f"Bem {bem.plaqueta} na manutenção patrimonial {propria} em execução")
    o.situacao_anterior, e.status = e.status, "EM_MANUTENCAO"
    o.status, o.iniciada_em = "EM_EXECUCAO", agora()
    _situacao_bem(db, o, True)
    evento(db, "ORDEM", o.id, "Iniciada", f"Equipamento {e.codigo} em manutenção", o.filial_id, usuario_id)
    db.flush()
    return o


def _contas_consumo(db: Session, coligada_id: int) -> tuple[int | None, int | None]:
    from app.modules.estoque import nucleo
    p = parametros(db, coligada_id)
    return p.conta_despesa_id, p.conta_estoque_id or nucleo.parametros(db, coligada_id).conta_estoque_id


def registrar_apontamento(db: Session, o: OrdemManutencao, dados, usuario_id: int) -> ApontamentoOrdem:
    """Check-in/check-out do técnico com o consumo das peças (baixa no estoque e apropriação na despesa)."""
    from app.modules.estoque import nucleo
    from app.modules.estoque import service as estoque
    from app.modules.estoque.models_wms import Lote
    if o.status != "EM_EXECUCAO":
        raise RegraNegocio("Apontamento só na OS em execução")
    if dados.check_out <= dados.check_in:
        raise RegraNegocio("Check-out deve ser posterior ao check-in")
    if dados.check_out > agora() + timedelta(minutes=5):
        raise RegraNegocio("Check-out no futuro")
    if o.iniciada_em and dados.check_in.date() < o.iniciada_em.date():
        raise RegraNegocio("Check-in anterior ao início da execução da OS")
    intervalo = _horas(dados.check_in, dados.check_out)
    horas = q(dados.horas_trabalhadas) if dados.horas_trabalhadas is not None else intervalo
    if horas > intervalo:
        raise RegraNegocio(f"Horas trabalhadas ({horas}) passam do intervalo entre check-in e check-out ({intervalo})")
    e = db.get(Equipamento, o.equipamento_id)
    if e.criticidade == "A" and not (dados.evidencia_foto or "").strip():
        raise RegraNegocio("Equipamento crítico (A): anexe a foto do serviço executado")
    coligada_id = _coligada(db, o.filial_id)
    produtos = {}
    for n, c in enumerate(dados.consumos, start=1):
        produto = _produto_estoque(db, c.produto_id, coligada_id, f"Consumo {n}: ")
        _local(db, c.local_id, o.filial_id)
        if nucleo.controles(db, produto.id).controla_lote and c.lote_id is None:
            raise RegraNegocio(f"Consumo {n}: produto {produto.codigo} controla lote; informe o lote")
        if c.lote_id is not None:
            lote = db.get(Lote, c.lote_id)
            if lote is None or lote.produto_id != produto.id:
                raise RegraNegocio(f"Consumo {n}: lote não é do produto")
        produtos[n] = produto
    ap = ApontamentoOrdem(ordem_id=o.id, tecnico=dados.tecnico, check_in=dados.check_in, check_out=dados.check_out,
                          horas_trabalhadas=horas, diagnostico=dados.diagnostico,
                          servico_executado=dados.servico_executado, evidencia_foto=dados.evidencia_foto,
                          pecas_utilizadas=dados.pecas_utilizadas or (", ".join(
                              f"{produtos[n].codigo} × {q(c.quantidade, 4).normalize():f}"
                              for n, c in enumerate(dados.consumos, start=1))[:500] or None),
                          valor_pecas=ZERO, status="REGISTRADO", usuario_id=usuario_id, registrado_em=agora())
    db.add(ap)
    db.flush()
    reservas_por_local: dict[int, set[int]] = {}
    for pc in o.pecas:
        if pc.reserva_id:
            reservas_por_local.setdefault(pc.local_id, set()).add(pc.reserva_id)
    total = ZERO
    hoje = date.today()
    for n, c in enumerate(dados.consumos, start=1):
        consumo = ConsumoOrdem(apontamento_id=ap.id, ordem_id=o.id, produto_id=c.produto_id, lote_id=c.lote_id,
                               local_id=c.local_id, quantidade=c.quantidade, usuario_id=usuario_id, data=hoje)
        ap.consumos.append(consumo)
        db.flush()
        k = estoque.baixar(db, produto=produtos[n], local_id=c.local_id, data=hoje, quantidade=c.quantidade,
                           historico=f"OS de manutenção {o.numero} — {e.codigo}", lote_id=c.lote_id,
                           reservas=reservas_por_local.get(c.local_id),
                           documento=(ORIGEM_CONSUMO, ap.id, consumo.id, f"OS manutenção {o.numero}"))
        consumo.custo_unitario, consumo.valor = k.custo_unitario, k.valor
        total += k.valor
    ap.valor_pecas = q(total)
    debito, credito = _contas_consumo(db, coligada_id)
    if ap.valor_pecas > 0 and debito and credito:
        contabil.lancar(db, data=hoje, historico=f"Peças da OS de manutenção {o.numero} — {e.codigo}"[:200],
                        filial_id=o.filial_id, origem=ORIGEM_CONSUMO, origem_id=ap.id, partidas=[
                            contabil.PartidaDados(debito, "D", ap.valor_pecas, centro_custo_id=e.centro_custo_id),
                            contabil.PartidaDados(credito, "C", ap.valor_pecas)])
        ap.contabilizado = True
    evento(db, "ORDEM", o.id, "Apontamento", f"{ap.tecnico}: {horas} h" + (
        f"; peças {ap.valor_pecas}" if dados.consumos else ""), o.filial_id, usuario_id)
    db.flush()
    return ap


def estornar_apontamento(db: Session, o: OrdemManutencao, ap: ApontamentoOrdem, motivo: str, usuario_id: int
                         ) -> ApontamentoOrdem:
    from app.modules.estoque import nucleo
    from app.modules.estoque import service as estoque
    if o.status != "EM_EXECUCAO":
        raise RegraNegocio("Só se estorna apontamento de OS em execução")
    if ap.ordem_id != o.id or ap.status != "REGISTRADO":
        raise RegraNegocio("Apontamento não está registrado nesta OS")
    for c in ap.consumos:
        estoque.entrada(db, produto=db.get(Produto, c.produto_id), local_id=c.local_id, data=date.today(),
                        quantidade=c.quantidade, custo_unitario=c.custo_unitario,
                        historico=f"Estorno do consumo da OS de manutenção {o.numero}", estorno=True)
    nucleo.restaurar(db, ORIGEM_CONSUMO, ap.id)
    if ap.contabilizado:
        contabil.estornar_origem(db, ORIGEM_CONSUMO, ap.id, date.today())
    ap.status, ap.motivo = "ESTORNADO", motivo
    evento(db, "ORDEM", o.id, "Apontamento estornado", f"{ap.tecnico}: {motivo}", o.filial_id, usuario_id)
    db.flush()
    return ap


def _encerrar_paradas_da_ordem(db: Session, o: OrdemManutencao, fim: datetime, usuario_id: int) -> None:
    for p in db.scalars(select(ParadaEquipamento).where(ParadaEquipamento.ordem_id == o.id,
                                                        ParadaEquipamento.status == "ABERTA")):
        p.fim, p.status = max(fim, p.inicio + timedelta(minutes=1)), "ENCERRADA"
        evento(db, "PARADA", p.id, "Encerrada", f"Pela conclusão da OS {o.numero}", p.filial_id, usuario_id)
    db.flush()  # a sessão não faz autoflush: a contagem de paradas abertas a seguir precisa ver o encerramento


def _status_apos_manutencao(db: Session, e: Equipamento, anterior: str | None) -> None:
    aberta = db.scalar(select(func.count()).select_from(ParadaEquipamento).where(
        ParadaEquipamento.equipamento_id == e.id, ParadaEquipamento.status == "ABERTA"))
    e.status = "PARADO" if aberta else ("ATIVO" if anterior in (None, "PARADO", "EM_MANUTENCAO") else anterior)


def concluir_ordem(db: Session, o: OrdemManutencao, dados, usuario_id: int) -> OrdemManutencao:
    from app.modules.financeiro import service as financeiro
    if o.status != "EM_EXECUCAO":
        raise RegraNegocio("Só OS em execução pode ser concluída")
    por_id = {x.id: x for x in o.operacoes}
    for r in dados.operacoes:
        op = por_id.get(r.id)
        if op is None:
            raise RegraNegocio(f"Operação {r.id} não pertence à OS {o.numero}")
        if r.status == "CANCELADA" and not r.observacao:
            raise RegraNegocio(f"Operação '{op.atividade[:60]}': o cancelamento exige observação")
        op.status, op.observacao = r.status, r.observacao or op.observacao
    pendentes = [x.atividade[:60] for x in o.operacoes if x.status == "PENDENTE"]
    if pendentes:
        raise RegraNegocio(f"Operações pendentes: {'; '.join(pendentes[:3])}")
    if not any(x.status == "CONCLUIDA" for x in o.operacoes):
        raise RegraNegocio("Nenhuma operação concluída: cancele a OS")
    apontamentos = [a for a in db.scalars(select(ApontamentoOrdem).where(ApontamentoOrdem.ordem_id == o.id))
                    if a.status == "REGISTRADO"]
    if not apontamentos:
        raise RegraNegocio("Registre ao menos um apontamento de execução antes de concluir")
    if not getattr(dados, "teste_funcional_ok", False) or len((getattr(dados, "inspecao_final", None) or "").strip()) < 10:
        raise RegraNegocio("Liberação do equipamento: confirme o teste funcional e registre a inspeção final (10+ caracteres)")
    p = parametros(db, _coligada(db, o.filial_id))
    horas = sum((a.horas_trabalhadas for a in apontamentos), ZERO)
    o.custo_pecas = q(sum((a.valor_pecas for a in apontamentos), ZERO))
    o.custo_mao_obra = q(horas * (p.custo_hora_padrao or ZERO))
    o.custo_total = q(o.custo_pecas + o.custo_mao_obra + (o.valor_terceiros or ZERO))
    o.resultado, o.concluida_em, o.status = (f"{dados.resultado} | Teste funcional aprovado. Inspeção final: {dados.inspecao_final.strip()}",
                                             agora(), "CONCLUIDA")
    e = db.get(Equipamento, o.equipamento_id)
    if o.fornecedor_id and o.valor_terceiros > 0:
        titulos = financeiro.gerar_titulos(
            db, filial_id=o.filial_id, tipo="PAGAR", prefixo="MAN", numero=f"OS{o.numero}"[:20],
            parceiro_id=o.fornecedor_id, natureza_id=p.natureza_pagar_id, emissao=date.today(),
            total=o.valor_terceiros, vencimentos=[o.vencimento_terceiros or date.today()], origem=ORIGEM_OS,
            origem_id=o.id, historico=f"Serviço de terceiro na OS de manutenção {o.numero} — {e.codigo} "
                                      f"{o.documento_terceiros or ''}"[:200])
        o.titulo_id = titulos[0].id if titulos else None  # claude-2 — financeiro pode estar desligado
    _liberar_reservas(db, o, f"Saldo não consumido na OS {o.numero}", usuario_id)
    _encerrar_paradas_da_ordem(db, o, o.concluida_em, usuario_id)
    _status_apos_manutencao(db, e, o.situacao_anterior)
    _situacao_bem(db, o, False)
    if o.solicitacao_id:
        s = db.get(SolicitacaoManutencao, o.solicitacao_id)
        s.status = "ATENDIDA"
        evento(db, "SOLICITACAO", s.id, "Atendida", f"OS {o.numero} concluída", s.filial_id, usuario_id)
    if o.plano_id:
        db.get(PlanoPreventivo, o.plano_id).ultima_execucao = date.today()
    for ch in db.scalars(select(ChamadoContrato).where(ChamadoContrato.ordem_id == o.id,
                                                       ChamadoContrato.solucao_em.is_(None))):
        ch.solucao_em = o.concluida_em
        ch.resposta_em = ch.resposta_em or o.iniciada_em
    evento(db, "ORDEM", o.id, "Concluída", f"Custo {o.custo_total}: peças {o.custo_pecas}, mão de obra "
           f"{o.custo_mao_obra} ({q(horas)} h), terceiros {o.valor_terceiros or ZERO}", o.filial_id, usuario_id)
    db.flush()
    return o


def cancelar_ordem(db: Session, o: OrdemManutencao, motivo: str, usuario_id: int) -> OrdemManutencao:
    if o.status not in OS_ABERTAS:
        raise RegraNegocio("OS concluída ou cancelada não pode ser cancelada")
    if o.status == "EM_EXECUCAO":
        if db.scalar(select(func.count()).select_from(ApontamentoOrdem).where(
                ApontamentoOrdem.ordem_id == o.id, ApontamentoOrdem.status == "REGISTRADO")):
            raise RegraNegocio("OS com apontamento registrado: estorne os apontamentos ou conclua a OS")
        e = db.get(Equipamento, o.equipamento_id)
        _status_apos_manutencao(db, e, o.situacao_anterior)
        _situacao_bem(db, o, False)
    _liberar_reservas(db, o, f"Cancelamento da OS {o.numero}", usuario_id)
    if o.solicitacao_id:
        s = db.get(SolicitacaoManutencao, o.solicitacao_id)
        if s.ordem_id == o.id:
            s.ordem_id = None
            evento(db, "SOLICITACAO", s.id, "OS cancelada", f"OS {o.numero}: {motivo}", s.filial_id, usuario_id)
    for p in db.scalars(select(ParadaEquipamento).where(ParadaEquipamento.ordem_id == o.id,
                                                        ParadaEquipamento.status == "ABERTA")):
        p.ordem_id = None
    o.status, o.motivo = "CANCELADA", motivo
    evento(db, "ORDEM", o.id, "Cancelada", motivo, o.filial_id, usuario_id)
    db.flush()
    return o


# ==== ERP-0274 paradas ==========================================================================================

def _abrir_parada(db: Session, e: Equipamento, *, inicio: datetime, causa: str, impacto: str, usuario_id: int,
                  tipo: str = "NAO_PLANEJADA") -> ParadaEquipamento:
    p = ParadaEquipamento(filial_id=e.filial_id, numero=proximo_numero(db, e.filial_id, "MAN-PAR"),
                          equipamento_id=e.id, tipo=tipo, inicio=inicio, causa_provavel=causa,
                          impacto_servico=impacto[:200], status="ABERTA", situacao_anterior=e.status)
    db.add(p)
    if e.status == "ATIVO":
        e.status = "PARADO"
    db.flush()
    evento(db, "PARADA", p.id, "Aberta", f"{e.codigo} parado desde {inicio:%d/%m/%Y %H:%M}", e.filial_id, usuario_id)
    return p


def _conferir_eventos(eventos_in, inicio: datetime, fim: datetime | None) -> None:
    limite = fim or agora() + timedelta(minutes=5)
    for n, x in enumerate(eventos_in, start=1):
        if x.data < inicio or x.data > limite:
            raise RegraNegocio(f"Evento {n}: data fora do período da parada")
    if fim is not None:
        duracao = int((fim - inicio).total_seconds() // 60)
        soma = sum(x.tempo_minutos for x in eventos_in)
        if soma > duracao:
            raise RegraNegocio(f"A soma dos tempos dos eventos ({soma} min) passa da duração da parada ({duracao} min)")


def salvar_parada(db: Session, filial: Filial, dados, usuario_id: int, p: ParadaEquipamento | None = None
                  ) -> ParadaEquipamento:
    if p is not None and p.status != "ABERTA":
        raise RegraNegocio("Só parada aberta pode ser alterada")
    e = equipamento_da_filial(db, dados.equipamento_id, [filial.id])
    if p is not None and p.equipamento_id != e.id:
        raise RegraNegocio("O equipamento da parada não pode ser trocado")
    if dados.inicio > agora() + timedelta(minutes=5):
        raise RegraNegocio("Início da parada no futuro")
    if dados.fim is not None and dados.fim <= dados.inicio:
        raise RegraNegocio("Fim da parada deve ser posterior ao início")
    if dados.fim is not None and dados.fim > agora() + timedelta(minutes=5):
        raise RegraNegocio("Fim da parada no futuro")
    for outra in db.scalars(select(ParadaEquipamento).where(
            ParadaEquipamento.equipamento_id == e.id, ParadaEquipamento.status != "CANCELADA",
            ParadaEquipamento.id != (p.id if p else 0))):
        fim_outra = outra.fim or datetime.max
        if outra.inicio < (dados.fim or datetime.max) and fim_outra > dados.inicio:
            raise RegraNegocio(f"Período sobreposto à parada {outra.numero} do equipamento {e.codigo}")
    if dados.fim is not None:
        _exigir_producao_perdida(e, dados.tipo, dados.producao_perdida)
    _conferir_eventos(dados.eventos, dados.inicio, dados.fim)
    responsavel = _usuario(db, dados.responsavel_id)
    if dados.ordem_id is not None:
        o = db.get(OrdemManutencao, dados.ordem_id)
        if o is None or o.filial_id != filial.id or o.equipamento_id != e.id:
            raise RegraNegocio("OS não encontrada para o equipamento")
    novo = p is None
    if novo:
        p = _abrir_parada(db, e, inicio=dados.inicio, causa=dados.causa_provavel, impacto=dados.impacto_servico,
                          usuario_id=usuario_id, tipo=dados.tipo)
    for campo, valor in dados.model_dump(exclude={"eventos", "fim"}).items():
        setattr(p, campo, valor)
    p.responsavel_id = responsavel
    p.eventos.clear()
    db.flush()
    p.eventos.extend(EventoParada(**x.model_dump()) for x in dados.eventos)
    db.flush()
    if dados.fim is not None:
        _fechar_parada(db, p, e, dados.fim, usuario_id)
    elif not novo:
        evento(db, "PARADA", p.id, "Alterada", p.causa_provavel[:200], p.filial_id, usuario_id)
    return p


def _exigir_producao_perdida(e: Equipamento, tipo: str, producao_perdida) -> None:
    if e.criticidade == "A" and tipo == "NAO_PLANEJADA" and producao_perdida is None:
        raise RegraNegocio("Equipamento crítico (A): informe a produção perdida na parada não planejada")


def _fechar_parada(db: Session, p: ParadaEquipamento, e: Equipamento, fim: datetime, usuario_id: int) -> None:
    p.fim, p.status = fim, "ENCERRADA"
    db.flush()
    if e.status == "PARADO":
        _status_apos_manutencao(db, e, p.situacao_anterior)
    evento(db, "PARADA", p.id, "Encerrada", f"Duração {_horas(p.inicio, fim)} h", p.filial_id, usuario_id)


def encerrar_parada(db: Session, p: ParadaEquipamento, dados, usuario_id: int) -> ParadaEquipamento:
    if p.status != "ABERTA":
        raise RegraNegocio("Só parada aberta pode ser encerrada")
    if dados.fim <= p.inicio:
        raise RegraNegocio("Fim da parada deve ser posterior ao início")
    if dados.fim > agora() + timedelta(minutes=5):
        raise RegraNegocio("Fim da parada no futuro")
    e = db.get(Equipamento, p.equipamento_id)
    if dados.causa_provavel:
        p.causa_provavel = dados.causa_provavel
    if dados.producao_perdida is not None:
        p.producao_perdida = dados.producao_perdida
    _exigir_producao_perdida(e, p.tipo, p.producao_perdida)
    _conferir_eventos(p.eventos, p.inicio, dados.fim)
    _fechar_parada(db, p, e, dados.fim, usuario_id)
    db.flush()
    return p


def cancelar_parada(db: Session, p: ParadaEquipamento, motivo: str, usuario_id: int) -> ParadaEquipamento:
    if p.status != "ABERTA":
        raise RegraNegocio("Só parada aberta pode ser cancelada")
    p.status, p.motivo = "CANCELADA", motivo
    db.flush()
    e = db.get(Equipamento, p.equipamento_id)
    if e.status == "PARADO":
        _status_apos_manutencao(db, e, p.situacao_anterior)
    evento(db, "PARADA", p.id, "Cancelada", motivo, p.filial_id, usuario_id)
    db.flush()
    return p


# ==== ERP-0275 peças e ferramentas ================================================================================

def salvar_peca(db: Session, filial: Filial, dados, usuario_id: int, p: PecaManutencao | None = None
                ) -> PecaManutencao:
    _produto_estoque(db, dados.produto_id, filial.coligada_id)
    _local(db, dados.local_id, filial.id)
    if dados.tipo == "PECA" and dados.equipamento_id is None:
        raise RegraNegocio("Peça de reposição exige o equipamento de aplicação")
    if dados.equipamento_id is not None:
        equipamento_da_filial(db, dados.equipamento_id, [filial.id])
    repetida = db.scalar(select(PecaManutencao.id).where(PecaManutencao.local_id == dados.local_id,
                                                         PecaManutencao.produto_id == dados.produto_id,
                                                         PecaManutencao.id != (p.id if p else 0)))
    if repetida:
        raise RegraNegocio("Produto já cadastrado neste local do almoxarifado da manutenção")
    novo = p is None
    if novo:
        p = PecaManutencao(filial_id=filial.id, ativo=True)
        db.add(p)
    for campo, valor in dados.model_dump().items():
        setattr(p, campo, valor)
    db.flush()
    evento(db, "PECA", p.id, "Incluída" if novo else "Alterada", f"Mínimo {q(p.estoque_minimo, 4).normalize():f}",
           p.filial_id, usuario_id)
    return p


def posicao_peca(db: Session, p: PecaManutencao) -> dict:
    from app.modules.estoque import service as estoque
    disponivel = estoque.quantidade_disponivel(db, p.produto_id, p.local_id)
    fisico = estoque.quantidade_fisica(db, p.produto_id, p.local_id)
    reservado_os = q(sum((pc.quantidade for pc, o in db.execute(
        select(PecaOrdem, OrdemManutencao).join(OrdemManutencao, OrdemManutencao.id == PecaOrdem.ordem_id).where(
            PecaOrdem.produto_id == p.produto_id, PecaOrdem.local_id == p.local_id, PecaOrdem.reserva_id.is_not(None),
            OrdemManutencao.status.in_(("PLANEJADA", "EM_EXECUCAO"))))), ZERO), 4)
    return {"quantidade_fisica": fisico, "quantidade_disponivel": disponivel, "reservado_os": reservado_os,
            "custo_unitario": estoque.custo_medio(db, p.produto_id, p.local_id),
            "abaixo_minimo": disponivel < p.estoque_minimo}


def saidas_peca(db: Session, p: PecaManutencao, limite: int = 50) -> list[dict]:
    out = []
    for c, ap, o in db.execute(select(ConsumoOrdem, ApontamentoOrdem, OrdemManutencao)
                               .join(ApontamentoOrdem, ApontamentoOrdem.id == ConsumoOrdem.apontamento_id)
                               .join(OrdemManutencao, OrdemManutencao.id == ConsumoOrdem.ordem_id)
                               .where(ConsumoOrdem.produto_id == p.produto_id, ConsumoOrdem.local_id == p.local_id)
                               .order_by(ConsumoOrdem.id.desc()).limit(limite)):
        u = db.get(Usuario, c.usuario_id) if c.usuario_id else None
        out.append({"id": c.id, "ordem_id": o.id, "os": o.numero, "item": c.id, "quantidade": c.quantidade,
                    "valor": c.valor, "data": c.data, "usuario": u.nome if u else None, "estornado": ap.status ==
                    "ESTORNADO"})
    return out


def requisitar_reposicao(db: Session, p: PecaManutencao, dados, usuario_id: int):
    from app.modules.compras import service as compras
    from app.modules.compras.models import Requisicao
    from app.modules.compras.schemas import RequisicaoIn, RequisicaoItemIn
    if not p.ativo:
        raise RegraNegocio("Peça inativa")
    if p.requisicao_id:
        anterior = db.get(Requisicao, p.requisicao_id)
        if anterior is not None and anterior.status not in REQUISICAO_ENCERRADA:
            raise RegraNegocio(f"Já existe a requisição de compra {anterior.numero} em andamento para a peça")
    pos = posicao_peca(db, p)
    if not pos["abaixo_minimo"]:
        raise RegraNegocio(f"Disponível ({q(pos['quantidade_disponivel'], 4).normalize():f}) não está abaixo do mínimo "
                           f"({q(p.estoque_minimo, 4).normalize():f})")
    quantidade = dados.quantidade or p.quantidade_reposicao or (p.estoque_minimo - pos["quantidade_disponivel"])
    produto = db.get(Produto, p.produto_id)
    e = db.get(Equipamento, p.equipamento_id) if p.equipamento_id else None
    lead = None
    if e is not None:
        lead = next((x.lead_time_dias for x in e.pecas if x.produto_id == p.produto_id), None)
    necessidade = dados.data_necessidade or date.today() + timedelta(days=lead if lead is not None else 7)
    if necessidade < date.today():
        raise RegraNegocio("Data de necessidade no passado")
    filial = db.get(Filial, p.filial_id)
    req = compras.salvar(db, filial, RequisicaoIn(
        titulo=f"Reposição de manutenção {produto.codigo}"[:150], setor="Manutenção",
        justificativa=dados.justificativa or f"Disponível abaixo do mínimo de {q(p.estoque_minimo, 4).normalize():f}",
        data_necessidade=necessidade, prioridade="ALTA" if e is not None and e.criticidade == "A" else "MEDIA",
        tipo_necessidade="MATERIAL", centro_custo_id=e.centro_custo_id if e else None,
        observacao="Almoxarifado da manutenção" + (f" — equipamento {e.codigo}" if e else ""),
        itens=[RequisicaoItemIn(produto_id=produto.id, descricao=produto.descricao[:200], unidade=produto.unidade,
                                quantidade=quantidade, valor_estimado=pos["custo_unitario"] or produto.custo or 0)]),
        usuario_id)
    if dados.enviar_aprovacao:
        compras.submeter(db, req)
    p.requisicao_id, p.reposicao_prevista = req.id, necessidade
    evento(db, "PECA", p.id, "Reposição requisitada", f"Requisição {req.numero}: {q(quantidade, 4).normalize():f} "
           f"para {necessidade:%d/%m/%Y}", p.filial_id, usuario_id)
    db.flush()
    return req


# ==== ERP-0276 contratos ==========================================================================================

def salvar_contrato(db: Session, filial: Filial, dados, usuario_id: int, c: ContratoManutencao | None = None
                    ) -> ContratoManutencao:
    if c is not None and c.status != "RASCUNHO":
        raise RegraNegocio("Só contrato em rascunho pode ser alterado")
    _fornecedor(db, dados.prestador_id, filial.coligada_id, "Prestador")
    if dados.vigencia_fim <= dados.vigencia_inicio:
        raise RegraNegocio("Fim da vigência deve ser posterior ao início")
    if dados.sla_solucao_horas < dados.sla_resposta_horas:
        raise RegraNegocio("SLA de solução não pode ser menor que o de resposta")
    if dados.modalidade in ("FIXO", "MISTO") and not dados.valor_fixo:
        raise RegraNegocio("Contrato fixo ou misto exige o valor fixo")
    if dados.modalidade in ("POR_CHAMADO", "MISTO") and not dados.valor_chamado:
        raise RegraNegocio("Contrato por chamado ou misto exige o valor por chamado")
    equipamentos = list(dict.fromkeys(dados.equipamentos))
    for eid in equipamentos:
        equipamento_da_filial(db, eid, [filial.id])
    novo = c is None
    if novo:
        c = ContratoManutencao(filial_id=filial.id, numero=proximo_numero(db, filial.id, "MAN-CTR"),
                               status="RASCUNHO")
        db.add(c)
    for campo, valor in dados.model_dump(exclude={"equipamentos"}).items():
        setattr(c, campo, valor)
    if dados.modalidade == "FIXO":
        c.valor_chamado = None
    if dados.modalidade == "POR_CHAMADO":
        c.valor_fixo = None
    c.equipamentos.clear()
    db.flush()
    c.equipamentos.extend(EquipamentoContrato(equipamento_id=eid) for eid in equipamentos)
    db.flush()
    evento(db, "CONTRATO", c.id, "Incluído" if novo else "Alterado",
           f"Contrato {c.numero}: {c.modalidade.lower()} de {c.vigencia_inicio:%d/%m/%Y} a {c.vigencia_fim:%d/%m/%Y}",
           c.filial_id, usuario_id)
    return c


def ativar_contrato(db: Session, c: ContratoManutencao, usuario_id: int) -> ContratoManutencao:
    if c.status != "RASCUNHO":
        raise RegraNegocio("Só contrato em rascunho pode ser ativado")
    if c.vigencia_fim < date.today():
        raise RegraNegocio("Vigência já encerrada")
    for x in c.equipamentos:
        outro = db.scalar(select(ContratoManutencao.numero).join(EquipamentoContrato).where(
            EquipamentoContrato.equipamento_id == x.equipamento_id, ContratoManutencao.status == "VIGENTE",
            ContratoManutencao.id != c.id, ContratoManutencao.vigencia_inicio <= c.vigencia_fim,
            ContratoManutencao.vigencia_fim >= c.vigencia_inicio))
        if outro:
            e = db.get(Equipamento, x.equipamento_id)
            raise RegraNegocio(f"Equipamento {e.codigo} já coberto pelo contrato {outro} no mesmo período")
    c.status = "VIGENTE"
    evento(db, "CONTRATO", c.id, "Ativado", "", c.filial_id, usuario_id)
    db.flush()
    return c


def encerrar_contrato(db: Session, c: ContratoManutencao, motivo: str, usuario_id: int, cancelar: bool = False
                      ) -> ContratoManutencao:
    if cancelar:
        if c.status not in ("RASCUNHO", "VIGENTE"):
            raise RegraNegocio("Contrato não pode ser cancelado nesta situação")
        if db.scalar(select(func.count()).select_from(MedicaoContrato).where(
                MedicaoContrato.contrato_id == c.id, MedicaoContrato.status == "LANCADA")):
            raise RegraNegocio("Contrato com medição lançada: encerre em vez de cancelar")
    else:
        if c.status != "VIGENTE":
            raise RegraNegocio("Só contrato vigente pode ser encerrado")
        abertos = [ch.ticket for ch in c.chamados if ch.solucao_em is None]
        if abertos:
            raise RegraNegocio(f"Chamados sem solução: {', '.join(abertos[:5])}")
    os_aberta = db.scalar(select(OrdemManutencao.numero).where(OrdemManutencao.contrato_id == c.id,
                                                               OrdemManutencao.status.in_(OS_ABERTAS)))
    if os_aberta:
        raise RegraNegocio(f"Contrato com a OS {os_aberta} em aberto")
    c.status, c.motivo = ("CANCELADO" if cancelar else "ENCERRADO"), motivo
    evento(db, "CONTRATO", c.id, "Cancelado" if cancelar else "Encerrado", motivo, c.filial_id, usuario_id)
    db.flush()
    return c


def registrar_chamado(db: Session, c: ContratoManutencao, dados, usuario_id: int) -> ChamadoContrato:
    if c.status != "VIGENTE":
        raise RegraNegocio("Chamado só em contrato vigente")
    if not (c.vigencia_inicio <= dados.abertura.date() <= c.vigencia_fim):
        raise RegraNegocio("Abertura do chamado fora da vigência do contrato")
    ticket = dados.ticket.strip().upper()
    if any(ch.ticket == ticket for ch in c.chamados):
        raise RegraNegocio(f"Ticket {ticket} já registrado no contrato")
    if dados.ordem_id is not None:
        o = db.get(OrdemManutencao, dados.ordem_id)
        if o is None or o.filial_id != c.filial_id:
            raise RegraNegocio("OS não encontrada na filial")
        if o.contrato_id != c.id:
            raise RegraNegocio(f"A OS {o.numero} não está vinculada ao contrato {c.numero}")
    ch = ChamadoContrato(contrato_id=c.id, ticket=ticket, ordem_id=dados.ordem_id, abertura=dados.abertura,
                         prazo_resposta=dados.abertura + timedelta(hours=c.sla_resposta_horas),
                         prazo_solucao=dados.abertura + timedelta(hours=c.sla_solucao_horas))
    c.chamados.append(ch)
    db.flush()
    evento(db, "CONTRATO", c.id, "Chamado", f"Ticket {ticket}; solução até {ch.prazo_solucao:%d/%m/%Y %H:%M}",
           c.filial_id, usuario_id)
    return ch


def atualizar_chamado(db: Session, c: ContratoManutencao, ch: ChamadoContrato, dados, usuario_id: int
                      ) -> ChamadoContrato:
    if ch.contrato_id != c.id:
        raise RegraNegocio("Chamado não pertence ao contrato")
    if ch.medicao_id:
        raise RegraNegocio("Chamado já medido não se altera")
    resposta = dados.resposta_em or ch.resposta_em
    solucao = dados.solucao_em or ch.solucao_em
    if resposta and resposta < ch.abertura:
        raise RegraNegocio("Resposta anterior à abertura do chamado")
    if solucao and solucao < (resposta or ch.abertura):
        raise RegraNegocio("Solução anterior à resposta do chamado")
    if solucao and not resposta:
        resposta = solucao
    ch.resposta_em, ch.solucao_em = resposta, solucao
    evento(db, "CONTRATO", c.id, "Chamado atualizado", f"Ticket {ch.ticket}", c.filial_id, usuario_id)
    db.flush()
    return ch


def dentro_sla(ch: ChamadoContrato) -> bool | None:
    if ch.solucao_em is None:
        return None if datetime.now() <= ch.prazo_solucao else False
    return ch.solucao_em <= ch.prazo_solucao and (ch.resposta_em or ch.solucao_em) <= ch.prazo_resposta


def medir_contrato(db: Session, c: ContratoManutencao, dados, usuario_id: int) -> MedicaoContrato:
    from app.modules.financeiro import service as financeiro
    from app.modules.patrimonio.gestao import somar_meses
    if c.status not in ("VIGENTE", "ENCERRADO"):
        raise RegraNegocio("Só contrato vigente ou encerrado é medido")
    ano, mes = map(int, dados.competencia.split("-"))
    inicio_comp = date(ano, mes, 1)
    fim_comp = somar_meses(inicio_comp, 1) - timedelta(days=1)
    if fim_comp < c.vigencia_inicio or inicio_comp > c.vigencia_fim:
        raise RegraNegocio("Competência fora da vigência do contrato")
    if db.scalar(select(MedicaoContrato.id).where(MedicaoContrato.contrato_id == c.id,
                                                  MedicaoContrato.competencia == dados.competencia,
                                                  MedicaoContrato.status == "LANCADA")):
        raise RegraNegocio(f"Competência {dados.competencia} já medida")
    if dados.vencimento < date.today():
        raise RegraNegocio("Vencimento no passado")
    chamados = [ch for ch in c.chamados if ch.medicao_id is None and ch.solucao_em is not None
                and inicio_comp <= ch.solucao_em.date() <= fim_comp]
    fixo = q(c.valor_fixo or ZERO) if c.modalidade in ("FIXO", "MISTO") else ZERO
    variavel = q((c.valor_chamado or ZERO) * len(chamados)) if c.modalidade in ("POR_CHAMADO", "MISTO") else ZERO
    if q(dados.glosa) > fixo + variavel:
        raise RegraNegocio("Glosa maior que o valor medido")
    total = q(fixo + variavel - dados.glosa)
    if total <= 0:
        raise RegraNegocio("Medição sem valor a pagar (sem valor fixo e sem chamados solucionados na competência)")
    m = MedicaoContrato(contrato_id=c.id, competencia=dados.competencia, valor_fixo=fixo, chamados=len(chamados),
                        chamados_fora_sla=sum(1 for ch in chamados if not dentro_sla(ch)), valor_chamados=variavel,
                        glosa=q(dados.glosa), valor_total=total, vencimento=dados.vencimento, status="LANCADA",
                        usuario_id=usuario_id, criado_em=agora())
    db.add(m)
    db.flush()
    p = parametros(db, _coligada(db, c.filial_id))
    titulos = financeiro.gerar_titulos(
        db, filial_id=c.filial_id, tipo="PAGAR", prefixo="MAN", numero=f"CT{c.numero}-{dados.competencia}"[:20],
        parceiro_id=c.prestador_id, natureza_id=c.natureza_id or p.natureza_pagar_id, emissao=date.today(),
        total=total, vencimentos=[dados.vencimento], origem=ORIGEM_CONTRATO, origem_id=m.id,
        historico=f"Contrato de manutenção {c.numero} — competência {dados.competencia}"[:200])
    m.titulo_id = titulos[0].id if titulos else None  # claude-2 — financeiro pode estar desligado
    for ch in chamados:
        ch.medicao_id = m.id
    evento(db, "CONTRATO", c.id, "Medição", f"{dados.competencia}: {total} ({len(chamados)} chamado(s), "
           f"{m.chamados_fora_sla} fora do SLA)", c.filial_id, usuario_id)
    db.flush()
    return m


def cancelar_medicao(db: Session, c: ContratoManutencao, m: MedicaoContrato, motivo: str, usuario_id: int
                     ) -> MedicaoContrato:
    from app.modules.financeiro import service as financeiro
    if m.contrato_id != c.id or m.status != "LANCADA":
        raise RegraNegocio("Medição não está lançada neste contrato")
    financeiro.cancelar_titulos_da_origem(db, ORIGEM_CONTRATO, m.id)  # recusa se o título tiver baixa
    for ch in c.chamados:
        if ch.medicao_id == m.id:
            ch.medicao_id = None
    m.status = "CANCELADA"
    evento(db, "CONTRATO", c.id, "Medição cancelada", f"{m.competencia}: {motivo}", c.filial_id, usuario_id)
    db.flush()
    return m


# ==== ERP-0277 inspeção de facilities ============================================================================

def salvar_inspecao(db: Session, filial: Filial, dados, usuario_id: int, i: InspecaoFacilities | None = None
                    ) -> InspecaoFacilities:
    if i is not None and i.status != "PROGRAMADA":
        raise RegraNegocio("Só inspeção programada pode ser alterada")
    if dados.equipamento_id is not None:
        equipamento_da_filial(db, dados.equipamento_id, [filial.id])
    criterios = [x.criterio.strip().lower() for x in dados.itens]
    if len(set(criterios)) != len(criterios):
        raise RegraNegocio("Critérios repetidos no checklist")
    novo = i is None
    if novo:
        i = InspecaoFacilities(filial_id=filial.id, numero=proximo_numero(db, filial.id, "MAN-INS"),
                               status="PROGRAMADA")
        db.add(i)
    for campo, valor in dados.model_dump(exclude={"itens"}).items():
        setattr(i, campo, valor)
    i.itens.clear()
    db.flush()
    i.itens.extend(ItemInspecao(criterio=x.criterio.strip(), resultado="PENDENTE") for x in dados.itens)
    db.flush()
    evento(db, "INSPECAO", i.id, "Programada" if novo else "Alterada",
           f"{i.checklist} em {i.unidade}/{i.local} para {i.data:%d/%m/%Y}", i.filial_id, usuario_id)
    return i


RISCO_ORDEM = {"NENHUM": 0, "BAIXO": 1, "MEDIO": 2, "ALTO": 3, "CRITICO": 4}


def concluir_inspecao(db: Session, i: InspecaoFacilities, dados, usuario: Usuario) -> InspecaoFacilities:
    from app.modules.manutencao.schemas import EvidenciaIn, SolicitacaoIn
    if i.status != "PROGRAMADA":
        raise RegraNegocio("Só inspeção programada pode ser concluída")
    if i.data > date.today():
        raise RegraNegocio("Inspeção com data futura não pode ser concluída")
    por_id = {x.id: x for x in i.itens}
    for r in dados.itens:
        item = por_id.get(r.id)
        if item is None:
            raise RegraNegocio(f"Item {r.id} não pertence à inspeção {i.numero}")
        if r.resultado == "NAO_CONFORME" and not (r.foto or "").strip():
            raise RegraNegocio(f"Item '{item.criterio}': não conformidade exige foto")
        item.resultado, item.foto, item.observacao = r.resultado, r.foto, r.observacao
    pendentes = [x.criterio for x in i.itens if x.resultado == "PENDENTE"]
    if pendentes:
        raise RegraNegocio(f"Itens sem resultado: {', '.join(pendentes[:3])}")
    nao_conformes = [x for x in i.itens if x.resultado == "NAO_CONFORME"]
    risco = dados.risco_detectado or ("NENHUM" if not nao_conformes else None)
    if nao_conformes and risco in (None, "NENHUM"):
        raise RegraNegocio("Há itens não conformes: classifique o risco detectado")
    if RISCO_ORDEM[risco] >= RISCO_ORDEM["MEDIO"] and len((dados.plano_de_adequacao or "").strip()) < 10:
        raise RegraNegocio("Risco médio ou maior exige o plano de adequação (mínimo 10 caracteres)")
    i.risco_detectado, i.plano_de_adequacao, i.status = risco, dados.plano_de_adequacao, "REALIZADA"
    db.flush()
    existente = db.scalar(select(SolicitacaoManutencao).where(
        SolicitacaoManutencao.equipamento_id == i.equipamento_id,
        SolicitacaoManutencao.status.in_(("ABERTA", "APROVADA")), SolicitacaoManutencao.ordem_id.is_(None))
    ) if i.equipamento_id is not None else None
    if RISCO_ORDEM[risco] >= RISCO_ORDEM["ALTO"] and existente is not None:
        i.solicitacao_id = existente.id  # o equipamento já tem solicitação em aberto: a inspeção se liga a ela
    elif RISCO_ORDEM[risco] >= RISCO_ORDEM["ALTO"] and i.equipamento_id is not None:
        s = salvar_solicitacao(db, db.get(Filial, i.filial_id), SolicitacaoIn(
            solicitante=f"Inspeção {i.numero}", local=i.local, equipamento_id=i.equipamento_id,
            descricao_defeito=f"Inspeção {i.numero} ({i.checklist}) — risco {risco.lower()}: " + "; ".join(
                x.criterio for x in nao_conformes) + f". Plano: {i.plano_de_adequacao}",
            impacto_operacao="PARCIAL", prioridade="EMERGENCIA" if risco == "CRITICO" else "ALTA",
            prazo_desejado=date.today() + timedelta(days=1 if risco == "CRITICO" else 3),
            evidencias=[EvidenciaIn(arquivo=x.foto, categoria="FOTO", data=i.data) for x in nao_conformes
                        if x.foto]), usuario)
        s.inspecao_id, i.solicitacao_id = i.id, s.id
    evento(db, "INSPECAO", i.id, "Realizada", f"Risco {risco.lower()}; {len(nao_conformes)} não conformidade(s)"
           + (f"; solicitação {db.get(SolicitacaoManutencao, i.solicitacao_id).numero}" if i.solicitacao_id else ""),
           i.filial_id, usuario.id)
    db.flush()
    return i


def cancelar_inspecao(db: Session, i: InspecaoFacilities, motivo: str, usuario_id: int) -> InspecaoFacilities:
    if i.status != "PROGRAMADA":
        raise RegraNegocio("Só inspeção programada pode ser cancelada")
    i.status, i.motivo = "CANCELADA", motivo
    evento(db, "INSPECAO", i.id, "Cancelada", motivo, i.filial_id, usuario_id)
    db.flush()
    return i


# ==== ERP-0278 indicadores ============================================================================================

def _recorte(inicio: datetime, fim: datetime | None, de: datetime, ate: datetime) -> Decimal:
    a, b = max(inicio, de), min(fim or min(datetime.now(), ate), ate)
    return _horas(a, b) if b > a else ZERO


def indicadores(db: Session, filiais: list[int], inicio: date, fim: date, equipamento_id: int | None = None,
                unidade: str | None = None) -> dict:
    """MTBF, MTTR, disponibilidade, backlog, preventivas vencidas e custo por equipamento no período."""
    if fim < inicio:
        raise RegraNegocio("Fim do período anterior ao início")
    if (fim - inicio).days > 366:
        raise RegraNegocio("Período limitado a um ano")
    de, ate = datetime.combine(inicio, time.min), datetime.combine(fim + timedelta(days=1), time.min)
    ate_efetivo = min(ate, max(de, datetime.now()))
    periodo = _horas(de, ate_efetivo) if ate_efetivo > de else ZERO
    st = select(Equipamento).where(Equipamento.filial_id.in_(filiais))
    if equipamento_id:
        st = st.where(Equipamento.id == equipamento_id)
    if unidade:
        st = st.where(Equipamento.unidade_fisica == unidade)
    linhas, tot = [], {"falhas": 0, "parado": ZERO, "falha": ZERO, "periodo": ZERO, "backlog": 0, "horas": ZERO,
                       "vencidas": 0, "custo": ZERO, "pecas": ZERO, "mao_obra": ZERO, "terceiros": ZERO}
    hoje = date.today()
    for e in db.scalars(st.order_by(Equipamento.codigo)):
        paradas = list(db.scalars(select(ParadaEquipamento).where(
            ParadaEquipamento.equipamento_id == e.id, ParadaEquipamento.status != "CANCELADA",
            ParadaEquipamento.inicio < ate)))
        paradas = [p for p in paradas if (p.fim or datetime.max) > de]
        parado = sum((_recorte(p.inicio, p.fim, de, ate) for p in paradas), ZERO)
        falhas_p = [p for p in paradas if p.tipo == "NAO_PLANEJADA" and p.inicio >= de]
        tempo_falha = sum((_recorte(p.inicio, p.fim, de, ate) for p in falhas_p), ZERO)
        abertas = list(db.scalars(select(OrdemManutencao).where(OrdemManutencao.equipamento_id == e.id,
                                                                OrdemManutencao.status.in_(OS_ABERTAS))))
        backlog_h = sum((x.horas for o in abertas for x in o.operacoes if x.status == "PENDENTE"), ZERO)
        vencidas = sum(1 for o in abertas if o.tipo == "PREVENTIVA" and o.fim_previsto < datetime.now())
        for pl in db.scalars(select(PlanoPreventivo).where(PlanoPreventivo.equipamento_id == e.id,
                                                           PlanoPreventivo.status == "ATIVO",
                                                           PlanoPreventivo.proxima_execucao < hoje)):
            if not any(o.plano_id == pl.id for o in abertas):
                vencidas += 1
        concluidas = list(db.scalars(select(OrdemManutencao).where(
            OrdemManutencao.equipamento_id == e.id, OrdemManutencao.status == "CONCLUIDA",
            OrdemManutencao.concluida_em >= de, OrdemManutencao.concluida_em < ate)))
        custo = sum((o.custo_total for o in concluidas), ZERO)
        if e.status == "INATIVO" and not paradas and not abertas and not concluidas:
            continue
        n = len(falhas_p)
        linha = {
            "equipamento_id": e.id, "equipamento": f"{e.codigo} - {e.descricao}", "criticidade": e.criticidade,
            "unidade_fisica": e.unidade_fisica, "status": e.status, "falhas": n,
            "horas_parado": q(parado), "horas_falha": q(tempo_falha),
            "mtbf_horas": q((periodo - tempo_falha) / n) if n else None, "mttr_horas": q(tempo_falha / n) if n else None,
            "disponibilidade": q((periodo - parado) / periodo * 100) if periodo > 0 else None,
            "backlog_os": len(abertas), "backlog_horas": q(backlog_h), "preventivas_vencidas": vencidas,
            "os_concluidas": len(concluidas), "custo_manutencao": q(custo),
            "custo_pecas": q(sum((o.custo_pecas for o in concluidas), ZERO)),
            "custo_mao_obra": q(sum((o.custo_mao_obra for o in concluidas), ZERO)),
            "custo_terceiros": q(sum((o.valor_terceiros or ZERO for o in concluidas), ZERO)),
            "preventivas_concluidas": sum(1 for o in concluidas if o.tipo == "PREVENTIVA"),
            "corretivas_concluidas": sum(1 for o in concluidas if o.tipo != "PREVENTIVA"),
        }
        linhas.append(linha)
        tot["falhas"] += n
        tot["parado"] += parado
        tot["falha"] += tempo_falha
        tot["periodo"] += periodo
        tot["backlog"] += len(abertas)
        tot["horas"] += backlog_h
        tot["vencidas"] += vencidas
        tot["custo"] += custo
        for chave in ("pecas", "mao_obra", "terceiros"):
            tot[chave] += linha[f"custo_{chave}"]
    contratos = sum(m.valor_total for m in db.scalars(select(MedicaoContrato).join(ContratoManutencao).where(
        ContratoManutencao.filial_id.in_(filiais), MedicaoContrato.status == "LANCADA",
        MedicaoContrato.competencia >= f"{inicio:%Y-%m}", MedicaoContrato.competencia <= f"{fim:%Y-%m}")))
    n = tot["falhas"]
    total_prev = sum(x["preventivas_concluidas"] for x in linhas)
    total_os = sum(x["os_concluidas"] for x in linhas)
    return {
        "inicio": inicio, "fim": fim, "horas_periodo": q(periodo), "equipamentos": linhas,
        "mtbf_horas": q((tot["periodo"] - tot["falha"]) / n) if n else None,
        "mttr_horas": q(tot["falha"] / n) if n else None,
        "disponibilidade": q((tot["periodo"] - tot["parado"]) / tot["periodo"] * 100) if tot["periodo"] > 0 else None,
        "falhas": n, "backlog_os": tot["backlog"], "backlog_horas": q(tot["horas"]),
        "preventivas_vencidas": tot["vencidas"], "custo_manutencao": q(tot["custo"]),
        "custo_pecas": q(tot["pecas"]), "custo_mao_obra": q(tot["mao_obra"]), "custo_terceiros": q(tot["terceiros"]),
        "custo_contratos": q(contratos), "percentual_preventiva": q(Decimal(total_prev) / total_os * 100) if total_os
        else None,
    }


# ==== leitura para o patrimônio (bem patrimonial = equipamento) ==================================================

def ordens_do_bem(db: Session, bem_id: int, somente_programadas: bool = False, ate: date | None = None) -> list[dict]:
    e = db.scalar(select(Equipamento).where(Equipamento.bem_id == bem_id))
    if e is None:
        return []
    st = select(OrdemManutencao).where(OrdemManutencao.equipamento_id == e.id)
    if somente_programadas:
        st = st.where(OrdemManutencao.status.in_(("ABERTA", "PLANEJADA")))
        if ate is not None:
            st = st.where(OrdemManutencao.inicio_previsto <= datetime.combine(ate, time.max))
    bem = db.get(Bem, bem_id)
    return [{"origem": "MANUTENCAO", "id": o.id, "numero": o.numero, "bem_id": bem_id,
             "bem": f"{bem.plaqueta} - {bem.descricao}", "tipo": o.tipo, "data_programada": o.inicio_previsto.date(),
             "status": o.status, "equipe": o.equipe_designada,
             "custo": o.custo_total if o.status == "CONCLUIDA" else o.custo_estimado,
             "atrasada": o.status in OS_ABERTAS and o.fim_previsto < datetime.now()}
            for o in db.scalars(st.order_by(OrdemManutencao.inicio_previsto.desc()))]
