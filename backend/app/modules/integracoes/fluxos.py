"""Os 18 fluxos de integração da v6 (F01–F18): catálogo, ganchos que publicam os eventos nos pontos de origem e o
monitor de homologação (quantos eventos de cada fluxo, pendentes de entrega, último).

Os ganchos só publicam no outbox (mesma transação do fato) com o envelope da v6; a chave inclui a versão/o fato,
então repetir o comando não duplica o evento. Nenhum gancho muda dado de outro setor sozinho.
"""
import json

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.integracoes.dominio import publicar_evento
from app.modules.integracoes.models import EventoSaida
from app.modules.seguranca.service import Contexto, perm

FLUXOS = [
    ("F01", "Desenvolvimento de competências para projetos", "Projetos", "RH", ("project_skill_requirement", "competency_validated", "skill_requirement_fulfilled"),
     "Competência não é concedida pela simples conclusão de treinamento"),
    ("F02", "Engenharia Bontempo por ambiente", "Comercial", "Engenharia", ("project_case_opened", "technical_deliverable_approved"),
     "Versão alterada após liberação exige nova verificação técnica"),
    ("F03", "Liberação técnica para entrega e instalação", "Engenharia", "Serviços/Logística", ("technical_revision_released", "technical_deliverable_accepted"),
     "Não encerrar instalação com não conformidade crítica aberta"),
    ("F04", "Não conformidade e CAPA", "Qualidade", "Setor causador", ("nonconformity_detected", "capa_effective"),
     "Executar ação não equivale a eficácia comprovada"),
    ("F05", "Desenvolvimento de fornecedor", "Compras", "Qualidade/Logística", ("supplier_qualification_requested", "supplier_approved", "scorecard_published", "supplier_blocked", "supplier_exception_granted"),
     "Fornecedor bloqueado não pode ser selecionado sem exceção registrada"),
    ("F06", "Campanha para arquitetos no showroom", "Marketing", "CRM/Showroom", ("campaign_published", "qualified_lead_created"),
     "Participação no evento não autoriza divulgação fora da finalidade"),
    ("F07", "Atendimento consultivo e projeto", "Showroom", "Comercial", ("showroom_visit_registered", "sample_returned", "sample_overdue"),
     "Amostra não pode ficar indefinidamente sem responsável"),
    ("F08", "Mudança de engenharia PLM", "PLM", "Qualidade/Estoque", ("engineering_change_requested", "engineering_change_published"),
     "Não modificar retroativamente especificação já usada em pedidos liberados"),
    ("F09", "PMO entrega melhoria organizacional", "PMO", "Área solicitante", ("initiative_approved", "staffing_requirement_published"),
     "Projeto concluído não significa benefício realizado"),
    ("F10", "Inovação e experimento", "Inovação", "PMO/PLM/Operação", ("innovation_experiment_requested", "pilot_validated"),
     "Experimento não deve afetar clientes reais sem aprovação e riscos avaliados"),
    ("F11", "Chamado até correção estrutural", "Pós-venda", "Serviços/Qualidade", ("service_case_opened", "service_work_completed", "service_accepted"),
     "Setor técnico conclui execução, pós-venda confirma fechamento operacional"),
    ("F12", "Inventário e reconciliação física", "Estoque", "Controladoria", ("stock_count_started", "stock_adjustment_requested"),
     "A mesma contagem não gera dois ajustes"),
    ("F13", "Previsão de entrega alterada", "Compras", "Projetos/Logística/Comercial", ("supplier_eta_changed",),
     "Atraso não altera automaticamente prazo prometido ao cliente"),
    ("F14", "Manutenção de showroom", "Facilities", "Showroom/SST", ("maintenance_required",),
     "Local interditado não fica disponível para atendimento"),
    ("F15", "Mudança de TI com risco", "TI", "Segurança/BPM", ("it_change_requested", "change_deployed"),
     "Deploy não pode executar migração destrutiva não aprovada"),
    ("F16", "Contrato e obrigações", "Jurídico", "Operação/Projetos", ("contract_activated",),
     "Aditivo não sobrescreve histórico de obrigação cumprida"),
    ("F17", "Saneamento cadastral multissistema", "Dados mestres", "Integrações", ("master_data_change_approved",),
     "Nunca mesclar clientes só por nome parecido"),
    ("F18", "Aprendizado de resultados empresariais", "BI/BPM", "Todos", ("kpi_deviation_detected", "process_improved", "improvement_requested"),
     "KPI deriva de eventos de domínio corretos, não da soma indiscriminada de títulos"),
]


def _coligada_filial(db: Session, filial_id: int | None) -> tuple[int, int | None]:
    from app.modules.core.models import Filial
    f = db.get(Filial, filial_id) if filial_id else None
    return (f.coligada_id if f else 1), filial_id


def _publicar(db, tipo, agregado, agregado_id, versao, coligada_id, filial_id=None, dados=None, correlation=None):
    try:
        publicar_evento(db, tipo, agregado, agregado_id, versao, coligada_id=coligada_id, filial_id=filial_id,
                        dados=dados or {}, correlation_id=correlation)
    except Exception:  # noqa: BLE001 — o fato de origem não falha por causa do aviso a outro setor
        import logging
        logging.getLogger(__name__).exception("falha ao publicar %s", tipo)


# ---- ganchos (chamados nos pontos de origem) ----------------------------------------------------

def f02_caso_engenharia(db: Session, contrato) -> None:
    _publicar(db, "project_case_opened", "engineering_case", contrato.id, 1, contrato.coligada_id,
              dados={"contrato": contrato.numero_cadastro, "dossie_id": contrato.dossie_id},
              correlation=f"dossie:{contrato.dossie_id}" if contrato.dossie_id else None)


def f02_formalizacao_liberada(db: Session, f) -> None:
    col, fil = _coligada_filial(db, getattr(f, "filial_id", None))
    _publicar(db, "project_case_opened", "sales_formalization", f.id, 1, col, fil,
              dados={"formalizacao_id": f.id, "dossie_id": getattr(f, "dossie_id", None)},
              correlation=f"dossie:{f.dossie_id}" if getattr(f, "dossie_id", None) else None)


def f11_chamado(db: Session, c) -> None:
    _publicar(db, "service_case_opened", "service_case", c.id, 1, c.coligada_id, c.filial_id,
              dados={"numero": c.numero, "prioridade": c.prioridade, "cliente_id": c.cliente_id})


def f12_inventario_iniciado(db: Session, inv) -> None:
    col, fil = _coligada_filial(db, inv.filial_id)
    _publicar(db, "stock_count_started", "stock_count", inv.id, 1, col, fil, dados={"numero": inv.numero, "local_id": inv.local_id})


def f12_ajuste(db: Session, inv, aj) -> None:
    col, fil = _coligada_filial(db, inv.filial_id)
    _publicar(db, "stock_adjustment_requested", "stock_count", inv.id, 2, col, fil,
              dados={"inventario": inv.numero, "ajuste_id": aj.id, "valor": str(aj.valor_total)})


def f13_previsao(db: Session, oc, anterior, nova) -> None:
    col, fil = _coligada_filial(db, oc.filial_id)
    n = db.scalar(select(func.count()).select_from(EventoSaida).where(EventoSaida.chave_agregado.like(f"purchase_order:{oc.id}:v%"))) or 0
    _publicar(db, "supplier_eta_changed", "purchase_order", oc.id, n + 1, col, fil,
              dados={"oc": oc.numero, "anterior": str(anterior) if anterior else None, "nova": str(nova),
                     "aviso": "Prazo prometido ao cliente não muda automaticamente"})


def f14_manutencao(db: Session, s) -> None:
    col, fil = _coligada_filial(db, s.filial_id)
    _publicar(db, "maintenance_required", "maintenance_request", s.id, 1, col, fil,
              dados={"local": s.local, "impacto": s.impacto_operacao, "prioridade": s.prioridade})


def f16_contrato_vigente(db: Session, c) -> None:
    _publicar(db, "contract_activated", "contract", c.id, c.versao, c.coligada_id, getattr(c, "filial_id", None),
              dados={"numero": getattr(c, "numero_interno", None), "vigencia_fim": str(getattr(c, "vigencia_fim", "") or "")})


def f18_kpi(db: Session, alerta, aberta) -> None:
    _publicar(db, "kpi_deviation_detected", "bi_alert", aberta.id, 1, getattr(alerta, "coligada_id", 1),
              dados={"indicador": alerta.indicador, "observado": str(aberta.valor_observado), "limite": str(aberta.valor_limite),
                     "acao": "abrir tarefa na área de negócio (não gera lançamento financeiro)"})


def local_interditado(db: Session, coligada_id: int, local: str) -> str | None:
    """F14: solicitação de manutenção aberta com operação parada no local → interditado."""
    from app.modules.core.models import Filial
    from app.modules.manutencao.models import SolicitacaoManutencao
    filiais = select(Filial.id).where(Filial.coligada_id == coligada_id)
    for s in db.scalars(select(SolicitacaoManutencao).where(SolicitacaoManutencao.filial_id.in_(filiais),
                                                            SolicitacaoManutencao.impacto_operacao == "PARADO")):
        if (s.local or "").strip().lower() != local.strip().lower() or s.status in ("CANCELADA", "REJEITADA"):
            continue
        if s.ordem_id:
            from app.modules.manutencao.models import OrdemManutencao
            o = db.get(OrdemManutencao, s.ordem_id)
            if o is not None and o.status in ("CONCLUIDA", "ENCERRADA", "CANCELADA"):
                continue
        return f"solicitação de manutenção {getattr(s, 'numero', s.id)}"
    return None


def nc_critica_aberta(db: Session, cliente_id: int) -> str | None:
    """F03: instalação não encerra com não conformidade crítica aberta do cliente."""
    from app.modules.qualidade.models import NaoConformidade
    nc = db.scalar(select(NaoConformidade).where(NaoConformidade.cliente_id == cliente_id, NaoConformidade.severidade == "CRITICA",
                                                 NaoConformidade.status.not_in(("ENCERRADA", "CANCELADA"))))
    return f"NC {nc.numero}" if nc else None


# ---- monitor -----------------------------------------------------------------------------------

router = APIRouter(prefix="/integracoes", tags=["Integrações — fluxos F01 a F18"])


@router.get("/fluxos")
def monitor(ctx: Contexto = Depends(perm("INT_MONITOR", "consultar")), db: Session = Depends(get_db)):
    saida = []
    for fid, nome, emissor, receptor, eventos, invariante in FLUXOS:
        linhas = list(db.scalars(select(EventoSaida).where(EventoSaida.tipo.in_(eventos)).order_by(EventoSaida.id.desc()).limit(200)))
        meus = [e for e in linhas if json.loads(e.payload).get("company_id") in (ctx.coligada.id, None)]
        por_tipo = {t: sum(1 for e in meus if e.tipo == t) for t in eventos}
        saida.append({"id": fid, "nome": nome, "emissor": emissor, "receptor": receptor, "invariante": invariante,
                      "eventos": por_tipo, "total": len(meus), "pendentes": sum(1 for e in meus if e.estado != "ENTREGUE"),
                      "ultimo": meus[0].criado_em if meus else None,
                      "amostra": [{"tipo": e.tipo, "chave": e.chave_agregado, "estado": e.estado, "em": e.criado_em,
                                   "correlation_id": json.loads(e.payload).get("correlation_id")} for e in meus[:5]]})
    return saida
