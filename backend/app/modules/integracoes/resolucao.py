"""Fila de resolução cadastral das integrações.

Quando o documento externo cita um parceiro, natureza, centro de custo ou filial que o ERP não reconhece, a operação
fica PENDENTE e a referência entra aqui (uma vez por sistema + entidade + código, com as operações que esperam por
ela). Resolver é dizer qual registro do ERP corresponde ao código da origem — mapeando para um existente ou
cadastrando — e o mapeamento (`ReferenciaExterna`) vale daí em diante; as operações paradas são reprocessadas.
"""
import json
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.integracoes import service
from app.modules.integracoes.models import ChaveApi, OperacaoIntegracao, SistemaExterno
from app.modules.integracoes.resolucao_models import OperacaoPendencia, PendenciaCadastral

ENTIDADES = ("PARCEIRO", "NATUREZA", "CENTRO_CUSTO", "FILIAL")


def registrar(db: Session, op: OperacaoIntegracao, exc) -> PendenciaCadastral | None:
    """Liga a operação pendente à referência que falta (chamado quando o inbound levanta ReferenciaPendente)."""
    entidade, externo = getattr(exc, "entidade", None), getattr(exc, "id_externo", None)
    if not entidade or not externo:
        return None
    agora = datetime.now()
    p = db.scalar(select(PendenciaCadastral).where(PendenciaCadastral.sistema_id == op.sistema_id,
                                                   PendenciaCadastral.entidade == entidade,
                                                   PendenciaCadastral.id_externo == str(externo)))
    if p is None:
        p = PendenciaCadastral(sistema_id=op.sistema_id, coligada_id=op.coligada_id, entidade=entidade,
                               id_externo=str(externo)[:80], mensagem=str(exc)[:300], criado_em=agora)
        db.add(p)
    p.estado, p.atualizado_em, p.mensagem = "ABERTA", agora, str(exc)[:300]
    p.sugestao = json.dumps(getattr(exc, "sugestao", None) or {}, ensure_ascii=False, default=str)
    db.flush()
    if not db.scalar(select(OperacaoPendencia.id).where(OperacaoPendencia.operacao_id == op.id,
                                                        OperacaoPendencia.pendencia_id == p.id)):
        db.add(OperacaoPendencia(operacao_id=op.id, pendencia_id=p.id))
        db.flush()
    return p


def fila(db: Session, coligada_id: int, estado: str = "ABERTA") -> list[dict]:
    saida = []
    for p in db.scalars(select(PendenciaCadastral).where(PendenciaCadastral.coligada_id == coligada_id,
                                                         PendenciaCadastral.estado == estado)
                        .order_by(PendenciaCadastral.atualizado_em.desc())):
        sistema = db.get(SistemaExterno, p.sistema_id)
        ops = list(db.scalars(select(OperacaoIntegracao).join(OperacaoPendencia, OperacaoPendencia.operacao_id == OperacaoIntegracao.id)
                              .where(OperacaoPendencia.pendencia_id == p.id)))
        saida.append({"id": p.id, "sistema": sistema.codigo if sistema else p.sistema_id, "sistema_id": p.sistema_id,
                      "entidade": p.entidade, "id_externo": p.id_externo, "mensagem": p.mensagem,
                      "sugestao": json.loads(p.sugestao or "{}"), "estado": p.estado, "registro_id": p.registro_id,
                      "criado_em": p.criado_em, "atualizado_em": p.atualizado_em,
                      "operacoes": [{"id": o.id, "tipo": o.tipo, "external_id": o.external_id, "estado": o.estado,
                                     "recebida_em": o.recebida_em} for o in ops],
                      "aguardando": sum(1 for o in ops if o.estado == service.PENDENTE)})
    return saida


def _validar_destino(db: Session, p: PendenciaCadastral, registro_id: int) -> str:
    from app.modules.cadastros.models import NaturezaFinanceira, Parceiro
    from app.modules.contabil.models import CentroCusto
    from app.modules.core.models import Filial
    modelo = {"PARCEIRO": Parceiro, "NATUREZA": NaturezaFinanceira, "CENTRO_CUSTO": CentroCusto, "FILIAL": Filial}[p.entidade]
    reg = db.get(modelo, registro_id)
    if reg is None:
        raise RegraNegocio(f"{p.entidade.lower()} {registro_id} não encontrado")
    coligada = getattr(reg, "coligada_id", None)
    if coligada is not None and coligada != p.coligada_id:
        raise RegraNegocio("O registro pertence a outra coligada")
    if p.entidade == "PARCEIRO":
        papel = json.loads(p.sugestao or "{}").get("papel")
        if papel == "FORNECEDOR" and not reg.eh_fornecedor:
            raise RegraNegocio(f"{reg.nome} não é fornecedor")
        if papel == "CLIENTE" and not reg.eh_cliente:
            raise RegraNegocio(f"{reg.nome} não é cliente")
    return getattr(reg, "nome", None) or getattr(reg, "descricao", None) or getattr(reg, "razao_social", None) or str(registro_id)


def reprocessar(db: Session, op: OperacaoIntegracao, usuario_id: int) -> OperacaoIntegracao:
    """Retentativa idempotente da operação (mesma regra do reprocessamento manual do monitor)."""
    from app.modules.integracoes import inbound
    from app.modules.integracoes.schemas import RequisicaoInboundIn, TituloInboundIn
    if op.estado not in (service.PENDENTE, "ERRO", service.REJEITADA):
        raise RegraNegocio(f"Operação em {op.estado} não precisa de reprocessamento")
    sistema = db.get(SistemaExterno, op.sistema_id)
    chave = db.get(ChaveApi, op.chave_id) if op.chave_id else None
    if sistema is None or chave is None:
        raise RegraNegocio("Sistema ou credencial da operação não existe mais")
    op.tentativas += 1
    payload = json.loads(op.payload)
    ponto = db.begin_nested()
    try:
        if op.tipo in ("TITULO_PAGAR", "TITULO_RECEBER"):
            inbound.criar_titulo(db, sistema, chave, TituloInboundIn.model_validate(payload), op, usuario_id=usuario_id)
        elif op.tipo == "REQUISICAO_COMPRA":
            inbound.criar_requisicao(db, sistema, chave, RequisicaoInboundIn.model_validate(payload), op, usuario_id=usuario_id)
        else:
            raise RegraNegocio(f"Reprocessamento não implementado para {op.tipo}")
        ponto.commit()
    except inbound.ReferenciaPendente as exc:
        ponto.rollback()
        service.pendenciar(db, op, str(exc))
        registrar(db, op, exc)
    except RegraNegocio as exc:
        ponto.rollback()
        service.rejeitar(db, op, str(exc))
    return op


def resolver(db: Session, p: PendenciaCadastral, registro_id: int, usuario_id: int) -> dict:
    if p.estado != "ABERTA":
        raise RegraNegocio(f"Pendência {p.estado.lower()}")
    nome = _validar_destino(db, p, registro_id)
    service.vincular(db, p.sistema_id, p.entidade, p.id_externo, registro_id)
    p.estado, p.registro_id, p.resolvido_por, p.resolvido_em = "RESOLVIDA", registro_id, usuario_id, datetime.now()
    db.flush()
    resultados = []
    for op in list(db.scalars(select(OperacaoIntegracao).join(OperacaoPendencia, OperacaoPendencia.operacao_id == OperacaoIntegracao.id)
                              .where(OperacaoPendencia.pendencia_id == p.id, OperacaoIntegracao.estado == service.PENDENTE))):
        reprocessar(db, op, usuario_id)
        resultados.append({"operacao_id": op.id, "estado": op.estado, "erro": op.erro})
    return {"pendencia_id": p.id, "mapeado_para": nome, "reprocessadas": resultados}


def cadastrar_parceiro(db: Session, p: PendenciaCadastral, dados: dict, usuario_id: int) -> dict:
    """Cadastra o parceiro com o documento que veio da origem e resolve a pendência com ele."""
    from app.modules.cadastros.models import Parceiro
    from app.modules.cadastros.schemas import ParceiroIn
    if p.entidade != "PARCEIRO":
        raise RegraNegocio("Cadastro direto só para parceiro; para as demais, mapeie para um registro existente")
    sugestao = json.loads(p.sugestao or "{}")
    documento = sugestao.get("documento") or ""
    if len(documento) not in (11, 14):
        raise RegraNegocio("O código da origem não é um CPF/CNPJ: cadastre o parceiro e mapeie")
    if db.scalar(select(func.count()).select_from(Parceiro).where(Parceiro.cpf_cnpj == documento)):
        raise RegraNegocio("Já existe parceiro com esse documento: mapeie para ele")
    try:
        entrada = ParceiroIn(**{"cpf_cnpj": documento, "tipo_pessoa": "F" if len(documento) == 11 else "J",
                                "eh_fornecedor": sugestao.get("papel") == "FORNECEDOR",
                                "eh_cliente": sugestao.get("papel") == "CLIENTE", **dados})
    except Exception as exc:  # noqa: BLE001 - validação do cadastro
        raise RegraNegocio(f"Cadastro inválido: {exc}") from exc
    parceiro = Parceiro(**entrada.model_dump())
    db.add(parceiro)
    db.flush()
    return resolver(db, p, parceiro.id, usuario_id)


def descartar(db: Session, p: PendenciaCadastral, motivo: str, usuario_id: int) -> dict:
    if p.estado != "ABERTA":
        raise RegraNegocio(f"Pendência {p.estado.lower()}")
    if len((motivo or "").strip()) < 5:
        raise RegraNegocio("Informe o motivo do descarte")
    p.estado, p.resolvido_por, p.resolvido_em = "DESCARTADA", usuario_id, datetime.now()
    rejeitadas = 0
    for op in db.scalars(select(OperacaoIntegracao).join(OperacaoPendencia, OperacaoPendencia.operacao_id == OperacaoIntegracao.id)
                         .where(OperacaoPendencia.pendencia_id == p.id, OperacaoIntegracao.estado == service.PENDENTE)):
        service.rejeitar(db, op, f"Referência {p.entidade} '{p.id_externo}' descartada: {motivo}"[:500])
        rejeitadas += 1
    db.flush()
    return {"pendencia_id": p.id, "operacoes_rejeitadas": rejeitadas}
