"""Regras de Projetos e obras: cadastro e ciclo do projeto, EAP e cronograma (caminho crítico), marcos,
alocação de recursos com conflito, apontamento de horas com apropriação, custos (orçamento × realizado ×
comprometido) e portfólio.

Sem commit: a rota confirma a transação. Os documentos de execução (despesas, consumo, requisição de compra,
medição) estão em `operacoes.py`; mudança de escopo, riscos, entregas e encerramento em `governanca.py`.
"""
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, q
from app.modules.cadastros.models import NaturezaFinanceira, Parceiro
from app.modules.contabil import service as contabil
from app.modules.contabil.models import CentroCusto
from app.modules.core.models import Filial, Usuario
from app.modules.core.service import proximo_numero_coligada
from app.modules.estoque.models import LocalEstoque
from app.modules.folha.models import Funcionario
from app.modules.projetos.models import (
    Alocacao, AlocacaoSemana, Apontamento, ApontamentoEvento, Atividade, ConsumoMaterial, Dependencia, Despesa,
    Entrega, EventoProjeto, Marco, Medicao, MembroEquipe, ParametroProjeto, Projeto, RequisicaoProjeto, Risco,
)

EDITAVEIS = ("PLANEJAMENTO", "EM_ANDAMENTO", "SUSPENSO")
ORIGEM_APONTAMENTO = "PRJ_APONTAMENTO"


def agora() -> datetime:
    return datetime.now()


def evento(db: Session, projeto_id: int, tipo: str, documento_id: int, acao: str, descricao: str) -> None:
    db.add(EventoProjeto(projeto_id=projeto_id, documento_tipo=tipo, documento_id=documento_id, acao=acao[:40],
                         descricao=descricao[:500], usuario_id=db.info.get("usuario_id"), data_hora=agora()))


def numero(db: Session, projeto: Projeto, chave: str) -> int:
    return proximo_numero_coligada(db, projeto.coligada_id, f"PRJ-{chave}")


# ---- parâmetros e validações de cadastro ---------------------------------------------------

def parametros(db: Session, coligada_id: int) -> ParametroProjeto:
    p = db.get(ParametroProjeto, coligada_id)
    if p is None:
        p = ParametroProjeto(coligada_id=coligada_id, prazo_faturamento_dias=30, capacidade_semanal_horas=Decimal(44),
                             limite_risco_alto=15, taxa_hora_padrao=ZERO, permite_estouro_orcamento=False)
        db.add(p)
        db.flush()
    return p


def salvar_parametros(db: Session, coligada_id: int, dados) -> ParametroProjeto:
    p = parametros(db, coligada_id)
    for campo, valor in dados.model_dump().items():
        if campo.startswith("conta_"):
            valor = contabil.conta_da_coligada(db, valor, coligada_id, campo[6:-3].replace("_", " "))
        if campo.startswith("natureza_") and valor is not None:
            nat = db.get(NaturezaFinanceira, valor)
            tipo = "RECEITA" if campo == "natureza_receber_id" else "DESPESA"
            if nat is None or nat.coligada_id not in (None, coligada_id) or nat.tipo != tipo:
                raise RegraNegocio(f"Natureza financeira inválida: informe uma natureza de {tipo.lower()} da coligada")
        setattr(p, campo, valor)
    db.flush()
    return p


def usuario(db: Session, usuario_id: int | None, papel: str) -> Usuario:
    u = db.get(Usuario, usuario_id) if usuario_id else None
    if u is None or not u.ativo:
        raise RegraNegocio(f"{papel}: usuário não encontrado ou inativo")
    return u


def funcionario(db: Session, funcionario_id: int, coligada_id: int) -> Funcionario:
    f = db.get(Funcionario, funcionario_id)
    if f is None or db.get(Filial, f.filial_id).coligada_id != coligada_id:
        raise RegraNegocio("Colaborador não encontrado na coligada")
    return f


def parceiro(db: Session, parceiro_id: int, coligada_id: int, papel: str) -> Parceiro:
    p = db.get(Parceiro, parceiro_id)
    if p is None or p.coligada_id not in (None, coligada_id) or not p.ativo:
        raise RegraNegocio(f"{papel} não encontrado ou inativo")
    if papel == "Fornecedor" and not p.eh_fornecedor:
        raise RegraNegocio(f"{p.nome} não está cadastrado como fornecedor")
    if papel == "Cliente" and not p.eh_cliente:
        raise RegraNegocio(f"{p.nome} não está cadastrado como cliente")
    return p


def centro_custo(db: Session, cc_id: int | None, coligada_id: int) -> int | None:
    if cc_id is None:
        return None
    cc = db.get(CentroCusto, cc_id)
    if cc is None or cc.coligada_id != coligada_id or not cc.ativo:
        raise RegraNegocio("Centro de custo inválido ou inativo na coligada")
    return cc_id


def local_estoque(db: Session, local_id: int | None, coligada_id: int) -> LocalEstoque | None:
    if local_id is None:
        return None
    local = db.get(LocalEstoque, local_id)
    if local is None or db.get(Filial, local.filial_id).coligada_id != coligada_id:
        raise RegraNegocio("Local de estoque não encontrado na coligada")
    return local


def contrato(db: Session, contrato_id: int | None, coligada_id: int):
    """Referência opcional ao contrato jurídico (módulo contratos): só leitura, nunca altera o contrato."""
    if contrato_id is None:
        return None
    from app.modules.contratos.models import Contrato
    c = db.get(Contrato, contrato_id)
    if c is None or c.coligada_id != coligada_id:
        raise RegraNegocio("Contrato não encontrado na coligada")
    if c.estado in ("CANCELADO", "RESCINDIDO"):
        raise RegraNegocio(f"Contrato {c.numero_interno} está {c.estado.lower()}")
    return c


def atividade_do_projeto(db: Session, projeto: Projeto, atividade_id: int | None, papel: str = "Atividade"
                         ) -> Atividade | None:
    if atividade_id is None:
        return None
    a = db.get(Atividade, atividade_id)
    if a is None or a.projeto_id != projeto.id:
        raise RegraNegocio(f"{papel} não pertence ao projeto")
    return a


def exigir_editavel(projeto: Projeto) -> None:
    if projeto.status not in EDITAVEIS:
        raise RegraNegocio(f"Projeto {projeto.codigo} está {projeto.status.lower()}: não aceita alterações")


def exigir_em_andamento(projeto: Projeto, operacao: str) -> None:
    if projeto.status != "EM_ANDAMENTO":
        raise RegraNegocio(f"{operacao} exige projeto em andamento (projeto {projeto.codigo} está "
                           f"{projeto.status.lower().replace('_', ' ')})")


def exigir_segregacao(criado_por: int | None, usuario_id: int, documento: str) -> None:
    if criado_por is not None and criado_por == usuario_id:
        raise RegraNegocio(f"Aprovação segregada: quem lançou {documento} não pode aprová-lo(a)")


# ---- projeto (ERP-0233) --------------------------------------------------------------------

def salvar_projeto(db: Session, *, coligada_id: int, filial_id: int, dados, usuario_id: int,
                   projeto: Projeto | None = None) -> Projeto:
    if projeto is not None:
        exigir_editavel(projeto)
    if dados.fim_previsto < dados.data_inicio:
        raise RegraNegocio("Fim previsto anterior à data inicial do projeto")
    if dados.tipo_projeto == "OBRA" and not (dados.local_execucao or "").strip():
        raise RegraNegocio("Local de execução é obrigatório para projeto do tipo obra")
    if dados.cliente_id is None and not (dados.area_solicitante or "").strip():
        raise RegraNegocio("Informe o cliente ou a área solicitante do projeto")
    if dados.cliente_id is not None:
        parceiro(db, dados.cliente_id, coligada_id, "Cliente")
    usuario(db, dados.gerente_id, "Gerente do projeto")
    centro_custo(db, dados.centro_custo_id, coligada_id)
    contrato(db, dados.contrato_id, coligada_id)
    local_estoque(db, dados.local_estoque_id, coligada_id)
    codigo = dados.codigo.strip().upper()
    repetido = db.scalar(select(Projeto.id).where(Projeto.coligada_id == coligada_id, Projeto.codigo == codigo))
    if repetido and (projeto is None or repetido != projeto.id):
        raise RegraNegocio(f"Já existe projeto com o código {codigo}")
    if projeto is not None and projeto.status != "PLANEJAMENTO":
        if q(dados.orcamento) != q(projeto.orcamento) or dados.fim_previsto != projeto.fim_previsto:
            raise RegraNegocio("Orçamento e fim previsto de projeto iniciado só mudam por mudança de escopo aprovada")
    vistos = set()
    for m in dados.equipe:
        funcionario(db, m.funcionario_id, coligada_id)
        if m.funcionario_id in vistos:
            raise RegraNegocio("Colaborador repetido na equipe")
        vistos.add(m.funcionario_id)
        if m.inicio < dados.data_inicio:
            raise RegraNegocio("Início do colaborador na equipe anterior ao início do projeto")
        if m.fim is not None and m.fim < m.inicio:
            raise RegraNegocio("Fim do colaborador na equipe anterior ao início dele")
    novo = projeto is None
    if novo:
        projeto = Projeto(coligada_id=coligada_id, filial_id=filial_id, status="PLANEJAMENTO", criado_por=usuario_id)
        db.add(projeto)
    valores = dados.model_dump(exclude={"equipe"})
    valores["codigo"] = codigo
    for campo, valor in valores.items():
        setattr(projeto, campo, valor)
    projeto.equipe.clear()
    db.flush()
    projeto.equipe.extend(MembroEquipe(**m.model_dump()) for m in dados.equipe)
    if projeto.status == "PLANEJAMENTO":
        _exigir_eap_no_orcamento(db, projeto)
    db.flush()
    evento(db, projeto.id, "PROJETO", projeto.id, "Incluído" if novo else "Alterado",
           f"{projeto.codigo} — {projeto.nome}; orçamento {q(projeto.orcamento)}")
    return projeto


def _exigir_eap_no_orcamento(db: Session, projeto: Projeto) -> None:
    raiz = db.scalar(select(func.coalesce(func.sum(Atividade.custo_previsto), 0)).where(
        Atividade.projeto_id == projeto.id, Atividade.pai_id.is_(None), Atividade.status != "CANCELADA"))
    if q(Decimal(raiz)) > q(projeto.orcamento):
        raise RegraNegocio(f"Custo previsto da EAP ({q(Decimal(raiz))}) ultrapassa o orçamento do projeto "
                           f"({q(projeto.orcamento)})")


def atividades(db: Session, projeto_id: int) -> list[Atividade]:
    return list(db.scalars(select(Atividade).where(Atividade.projeto_id == projeto_id)
                           .order_by(Atividade.codigo, Atividade.id)))


def iniciar_projeto(db: Session, projeto: Projeto, data: date | None = None) -> Projeto:
    if projeto.status != "PLANEJAMENTO":
        raise RegraNegocio("Só projeto em planejamento pode ser iniciado")
    if projeto.centro_custo_id is None:
        raise RegraNegocio("Informe o centro de custo do projeto antes de iniciá-lo (apropriação de custos)")
    if not any(a.status != "CANCELADA" for a in atividades(db, projeto.id)):
        raise RegraNegocio("Monte a EAP (ao menos uma atividade) antes de iniciar o projeto")
    projeto.status = "EM_ANDAMENTO"
    projeto.data_inicio_real = data or date.today()
    projeto.orcamento_original = projeto.orcamento
    projeto.fim_previsto_original = projeto.fim_previsto
    evento(db, projeto.id, "PROJETO", projeto.id, "Iniciado", f"Linha de base: orçamento {q(projeto.orcamento)}, "
           f"fim previsto {projeto.fim_previsto:%d/%m/%Y}")
    db.flush()
    return projeto


def suspender_projeto(db: Session, projeto: Projeto, motivo: str) -> Projeto:
    if projeto.status != "EM_ANDAMENTO":
        raise RegraNegocio("Só projeto em andamento pode ser suspenso")
    projeto.status, projeto.motivo = "SUSPENSO", motivo
    evento(db, projeto.id, "PROJETO", projeto.id, "Suspenso", motivo)
    db.flush()
    return projeto


def retomar_projeto(db: Session, projeto: Projeto) -> Projeto:
    if projeto.status != "SUSPENSO":
        raise RegraNegocio("Só projeto suspenso pode ser retomado")
    projeto.status, projeto.motivo = "EM_ANDAMENTO", None
    evento(db, projeto.id, "PROJETO", projeto.id, "Retomado", "Projeto retomado")
    db.flush()
    return projeto


def cancelar_projeto(db: Session, projeto: Projeto, motivo: str) -> Projeto:
    exigir_editavel(projeto)
    c = custos(db, projeto)
    if c["realizado"] > 0 or c["comprometido"] > 0:
        raise RegraNegocio("Projeto com custo realizado ou comprometido não se cancela: faça o encerramento")
    projeto.status, projeto.motivo = "CANCELADO", motivo
    evento(db, projeto.id, "PROJETO", projeto.id, "Cancelado", motivo)
    db.flush()
    return projeto


def excluir_projeto(db: Session, projeto: Projeto) -> None:
    if projeto.status != "PLANEJAMENTO":
        raise RegraNegocio("Só projeto em planejamento pode ser excluído; os demais se cancelam ou encerram")
    for modelo in (Atividade, Marco, Alocacao, Apontamento, Despesa, ConsumoMaterial, RequisicaoProjeto, Medicao,
                   Risco, Entrega):
        if db.scalar(select(func.count()).select_from(modelo).where(modelo.projeto_id == projeto.id)):
            raise RegraNegocio("Projeto com EAP ou documentos não se exclui: cancele-o")
    for e in db.scalars(select(EventoProjeto).where(EventoProjeto.projeto_id == projeto.id)):
        db.delete(e)
    db.delete(projeto)
    db.flush()


# ---- EAP (ERP-0234) ---------------------------------------------------------------------------

def _descendentes(db: Session, atividade_id: int) -> set[int]:
    vistos, fila = set(), [atividade_id]
    while fila:
        atual = fila.pop()
        for filho in db.scalars(select(Atividade.id).where(Atividade.pai_id == atual)):
            if filho not in vistos:
                vistos.add(filho)
                fila.append(filho)
    return vistos


def filhas(db: Session, atividade_id: int) -> list[Atividade]:
    return list(db.scalars(select(Atividade).where(Atividade.pai_id == atividade_id, Atividade.status != "CANCELADA")))


def _restricao(dep: Dependencia | object, pred: Atividade, inicio: date, fim: date, codigo: str) -> None:
    """Confere as datas previstas contra a dependência (FS, SS, FF, SF com defasagem em dias)."""
    if pred.inicio_previsto is None or pred.fim_previsto is None:
        return
    lag = timedelta(days=dep.defasagem_dias)
    if dep.tipo == "FS":
        minimo, alvo, rotulo = pred.fim_previsto + timedelta(days=1) + lag, inicio, "início"
    elif dep.tipo == "SS":
        minimo, alvo, rotulo = pred.inicio_previsto + lag, inicio, "início"
    elif dep.tipo == "FF":
        minimo, alvo, rotulo = pred.fim_previsto + lag, fim, "fim"
    else:  # SF
        minimo, alvo, rotulo = pred.inicio_previsto + lag, fim, "fim"
    if alvo < minimo:
        raise RegraNegocio(f"Atividade {codigo}: {rotulo} previsto {alvo:%d/%m/%Y} anterior ao permitido pela "
                           f"dependência {dep.tipo} com {pred.codigo} ({minimo:%d/%m/%Y})")


def _ciclo(db: Session, atividade_id: int | None, antecessoras: list[int]) -> bool:
    """Há ciclo se, a partir das antecessoras, chegamos à própria atividade."""
    if atividade_id is None:
        return False
    fila, vistos = list(antecessoras), set()
    while fila:
        atual = fila.pop()
        if atual == atividade_id:
            return True
        if atual in vistos:
            continue
        vistos.add(atual)
        fila.extend(db.scalars(select(Dependencia.antecessora_id).where(Dependencia.atividade_id == atual)))
    return False


def salvar_atividade(db: Session, projeto: Projeto, dados, atv: Atividade | None = None) -> Atividade:
    exigir_editavel(projeto)
    if atv is not None and atv.status in ("CONCLUIDA", "CANCELADA"):
        raise RegraNegocio(f"Atividade {atv.status.lower()} não pode ser alterada")
    codigo = dados.codigo.strip().upper()
    repetida = db.scalar(select(Atividade.id).where(Atividade.projeto_id == projeto.id, Atividade.codigo == codigo))
    if repetida and (atv is None or repetida != atv.id):
        raise RegraNegocio(f"Já existe atividade {codigo} na EAP do projeto")
    pai = atividade_do_projeto(db, projeto, dados.pai_id, "Atividade pai")
    if pai is not None:
        if atv is not None and (pai.id == atv.id or pai.id in _descendentes(db, atv.id)):
            raise RegraNegocio("Atividade pai não pode ser a própria atividade nem uma de suas subatividades")
        if pai.status in ("CONCLUIDA", "CANCELADA"):
            raise RegraNegocio(f"Atividade pai {pai.codigo} está {pai.status.lower()}")
        if db.scalar(select(func.count()).select_from(Apontamento).where(Apontamento.atividade_id == pai.id)):
            raise RegraNegocio(f"Atividade {pai.codigo} já tem horas apontadas e não pode virar resumo")
    inicio, fim = dados.inicio_previsto, dados.fim_previsto
    if (inicio is None) != (fim is None):
        raise RegraNegocio("Informe início e fim previstos juntos")
    if dados.marco and inicio is not None and fim != inicio:
        raise RegraNegocio("Marco tem duração zero: fim previsto igual ao início")
    if inicio is not None:
        if fim < inicio:
            raise RegraNegocio(f"Atividade {codigo}: fim previsto anterior ao início")
        if inicio < projeto.data_inicio:
            raise RegraNegocio(f"Atividade {codigo}: início previsto antes do início do projeto")
        if fim > projeto.fim_previsto:
            raise RegraNegocio(f"Atividade {codigo}: fim previsto depois do fim do projeto "
                               f"({projeto.fim_previsto:%d/%m/%Y}); registre uma mudança de escopo")
    # somatórios contra o cabeçalho: irmãs não passam do custo da mãe (ou do orçamento, na raiz)
    irmas = select(func.coalesce(func.sum(Atividade.custo_previsto), 0)).where(
        Atividade.projeto_id == projeto.id, Atividade.status != "CANCELADA",
        Atividade.pai_id == pai.id if pai is not None else Atividade.pai_id.is_(None))
    if atv is not None:
        irmas = irmas.where(Atividade.id != atv.id)
    total = q(Decimal(db.scalar(irmas)) + dados.custo_previsto)
    limite, rotulo = ((q(pai.custo_previsto), f"da atividade {pai.codigo}") if pai is not None
                      else (q(projeto.orcamento), "do projeto"))
    if total > limite:
        raise RegraNegocio(f"Custo previsto das atividades ({total}) ultrapassa o custo {rotulo} ({limite})")
    if atv is not None:
        soma_filhas = q(sum((f.custo_previsto for f in filhas(db, atv.id)), ZERO))
        if soma_filhas > q(dados.custo_previsto):
            raise RegraNegocio(f"Custo previsto menor que o das subatividades ({soma_filhas})")
    antecessoras = [d.antecessora_id for d in dados.dependencias]
    if len(set(antecessoras)) != len(antecessoras):
        raise RegraNegocio("Antecessora repetida nas dependências")
    preds = []
    for d in dados.dependencias:
        pred = atividade_do_projeto(db, projeto, d.antecessora_id, "Antecessora")
        if atv is not None and pred.id == atv.id:
            raise RegraNegocio("Atividade não pode depender de si mesma")
        if inicio is not None:
            _restricao(d, pred, inicio, fim, codigo)
        preds.append(pred)
    if _ciclo(db, atv.id if atv else None, antecessoras):
        raise RegraNegocio("Dependências formam um ciclo na EAP")
    novo = atv is None
    if novo:
        atv = Atividade(projeto_id=projeto.id, status="PLANEJADA", percentual_concluido=ZERO)
        db.add(atv)
    for campo in ("pai_id", "descricao", "marco", "entregavel", "esforco_previsto", "custo_previsto",
                  "inicio_previsto", "fim_previsto"):
        setattr(atv, campo, getattr(dados, campo))
    atv.codigo = codigo
    if getattr(dados, "origem_tipo", None):  # claude-2 — V10 B2 (AUT-035): documento de origem da atividade
        if not getattr(dados, "origem_id", None):
            raise RegraNegocio("Informe o número do documento de origem")
        atv.origem_tipo, atv.origem_id = dados.origem_tipo.upper(), dados.origem_id
    atv.dependencias.clear()
    db.flush()
    atv.dependencias.extend(Dependencia(antecessora_id=d.antecessora_id, tipo=d.tipo, defasagem_dias=d.defasagem_dias)
                            for d in dados.dependencias)
    db.flush()
    # sucessoras já cadastradas continuam respeitando as novas datas
    if inicio is not None and not novo:  # claude-2 — V10-PROJ-04: replanejar para depois empurra as sucessoras
        propagar_atraso(db, projeto, atv, "atividade replanejada")
    if inicio is not None:
        for dep in db.scalars(select(Dependencia).where(Dependencia.antecessora_id == atv.id)):
            suc = db.get(Atividade, dep.atividade_id)
            if suc.inicio_previsto is not None and suc.status != "CANCELADA":
                _restricao(dep, atv, suc.inicio_previsto, suc.fim_previsto, suc.codigo)
    evento(db, projeto.id, "ATIVIDADE", atv.id, "Incluída" if novo else "Alterada", f"{atv.codigo} — {atv.entregavel}")
    return atv


def _horas_da_atividade(db: Session, atividade_id: int) -> int:
    return db.scalar(select(func.count()).select_from(Apontamento).where(
        Apontamento.atividade_id == atividade_id, Apontamento.status.notin_(("REPROVADO", "ESTORNADO"))))


def iniciar_atividade(db: Session, projeto: Projeto, atv: Atividade, data: date | None) -> Atividade:
    exigir_em_andamento(projeto, "Iniciar atividade")
    if atv.status != "PLANEJADA":
        raise RegraNegocio("Só atividade planejada pode ser iniciada")
    data = data or date.today()
    for dep in atv.dependencias:
        pred = db.get(Atividade, dep.antecessora_id)
        if dep.tipo == "FS" and pred.status != "CONCLUIDA":
            raise RegraNegocio(f"Antecessora {pred.codigo} (FS) ainda não foi concluída")
        if dep.tipo == "SS" and pred.status == "PLANEJADA":
            raise RegraNegocio(f"Antecessora {pred.codigo} (SS) ainda não começou")
    atv.status, atv.inicio_real = "EM_EXECUCAO", data
    evento(db, projeto.id, "ATIVIDADE", atv.id, "Iniciada", f"{atv.codigo} em {data:%d/%m/%Y}")
    db.flush()
    return atv


def concluir_atividade(db: Session, projeto: Projeto, atv: Atividade, data: date | None) -> Atividade:
    exigir_em_andamento(projeto, "Concluir atividade")
    if atv.status != "EM_EXECUCAO":
        raise RegraNegocio("Só atividade em execução pode ser concluída")
    data = data or date.today()
    if data < atv.inicio_real:
        raise RegraNegocio("Fim real anterior ao início real da atividade")
    abertas = [f.codigo for f in filhas(db, atv.id) if f.status != "CONCLUIDA"]
    if abertas:
        raise RegraNegocio(f"Subatividades em aberto: {', '.join(abertas)}")
    for dep in atv.dependencias:
        pred = db.get(Atividade, dep.antecessora_id)
        if dep.tipo == "FF" and pred.status != "CONCLUIDA":
            raise RegraNegocio(f"Antecessora {pred.codigo} (FF) ainda não foi concluída")
    atv.status, atv.fim_real, atv.percentual_concluido = "CONCLUIDA", data, Decimal(100)
    evento(db, projeto.id, "ATIVIDADE", atv.id, "Concluída", f"{atv.codigo} em {data:%d/%m/%Y}")
    db.flush()
    if atv.fim_previsto is not None and data > atv.fim_previsto:  # claude-2 — V10-PROJ-04: atraso empurra sucessoras
        propagar_atraso(db, projeto, atv, f"concluída em {data:%d/%m/%Y}, previsto {atv.fim_previsto:%d/%m/%Y}")
    return atv


def progresso_atividade(db: Session, projeto: Projeto, atv: Atividade, percentual: Decimal) -> Atividade:
    exigir_em_andamento(projeto, "Registrar avanço")
    if atv.status != "EM_EXECUCAO":
        raise RegraNegocio("Avanço só em atividade em execução")
    if percentual < atv.percentual_concluido:
        raise RegraNegocio(f"Avanço físico não regride (atual {q(atv.percentual_concluido)}%)")
    if percentual >= 100:
        raise RegraNegocio("Para 100%, conclua a atividade")
    atv.percentual_concluido = percentual
    evento(db, projeto.id, "ATIVIDADE", atv.id, "Avanço", f"{atv.codigo}: {q(percentual)}%")
    db.flush()
    return atv


def cancelar_atividade(db: Session, projeto: Projeto, atv: Atividade, motivo: str) -> Atividade:
    exigir_editavel(projeto)
    if atv.status in ("CONCLUIDA", "CANCELADA"):
        raise RegraNegocio(f"Atividade {atv.status.lower()} não pode ser cancelada")
    if _horas_da_atividade(db, atv.id):
        raise RegraNegocio("Atividade com horas apontadas não se cancela")
    if filhas(db, atv.id):
        raise RegraNegocio("Cancele antes as subatividades")
    atv.status = "CANCELADA"
    evento(db, projeto.id, "ATIVIDADE", atv.id, "Cancelada", f"{atv.codigo}: {motivo}")
    db.flush()
    return atv


def excluir_atividade(db: Session, projeto: Projeto, atv: Atividade) -> None:
    exigir_editavel(projeto)
    if atv.status != "PLANEJADA":
        raise RegraNegocio("Só atividade planejada pode ser excluída")
    if db.scalar(select(func.count()).select_from(Atividade).where(Atividade.pai_id == atv.id)):
        raise RegraNegocio("Atividade com subatividades não se exclui")
    for modelo in (Apontamento, Alocacao, Despesa, ConsumoMaterial, Medicao, Entrega, Marco, RequisicaoProjeto):
        if db.scalar(select(func.count()).select_from(modelo).where(modelo.atividade_id == atv.id)):
            raise RegraNegocio("Atividade com documentos vinculados não se exclui: cancele-a")
    for dep in db.scalars(select(Dependencia).where(Dependencia.antecessora_id == atv.id)):
        db.delete(dep)
    db.delete(atv)
    db.flush()


# ---- cronograma e caminho crítico (ERP-0235) -----------------------------------------------------

def cronograma(db: Session, projeto: Projeto) -> dict:
    """CPM pelas datas previstas e dependências (FS/SS/FF/SF com defasagem): datas mais cedo e mais tarde, folga e
    caminho crítico (folga zero). Atividades sem datas ficam fora do cálculo."""
    lista = [a for a in atividades(db, projeto.id) if a.status != "CANCELADA"]
    datadas = {a.id: a for a in lista if a.inicio_previsto and a.fim_previsto}
    tem_filhas = {a.pai_id for a in lista if a.pai_id}
    base = projeto.data_inicio
    dur = {i: (a.fim_previsto - a.inicio_previsto).days + 1 - (1 if a.marco else 0) for i, a in datadas.items()}
    # ordem topológica pelas dependências entre atividades datadas
    preds = {i: [d for d in a.dependencias if d.antecessora_id in datadas] for i, a in datadas.items()}
    ordem, visitados = [], set()

    def visitar(i, pilha=()):
        if i in visitados:
            return
        if i in pilha:
            raise RegraNegocio("Dependências formam um ciclo na EAP")
        for d in preds[i]:
            visitar(d.antecessora_id, pilha + (i,))
        visitados.add(i)
        ordem.append(i)

    for i in datadas:
        visitar(i)
    es, ef = {}, {}
    for i in ordem:
        a = datadas[i]
        cedo = (a.inicio_previsto - base).days
        for d in preds[i]:
            p = d.antecessora_id
            if d.tipo == "FS":
                cedo = max(cedo, ef[p] + d.defasagem_dias)
            elif d.tipo == "SS":
                cedo = max(cedo, es[p] + d.defasagem_dias)
            elif d.tipo == "FF":
                cedo = max(cedo, ef[p] + d.defasagem_dias - dur[i])
            else:
                cedo = max(cedo, es[p] + d.defasagem_dias - dur[i])
        es[i], ef[i] = cedo, cedo + dur[i]
    fim_projeto = max(ef.values(), default=0)
    sucessoras = defaultdict(list)
    for i in datadas:
        for d in preds[i]:
            sucessoras[d.antecessora_id].append((i, d))
    ls, lf = {}, {}
    for i in reversed(ordem):
        tarde = fim_projeto
        for s, d in sucessoras[i]:
            if d.tipo == "FS":
                tarde = min(tarde, ls[s] - d.defasagem_dias)
            elif d.tipo == "SS":
                tarde = min(tarde, ls[s] - d.defasagem_dias + dur[i])
            elif d.tipo == "FF":
                tarde = min(tarde, lf[s] - d.defasagem_dias)
            else:
                tarde = min(tarde, lf[s] - d.defasagem_dias + dur[i])
        lf[i], ls[i] = tarde, tarde - dur[i]
    hoje = date.today()
    linhas = []
    for a in lista:
        d = {"id": a.id, "codigo": a.codigo, "pai_id": a.pai_id, "descricao": a.descricao, "entregavel": a.entregavel,
             "marco": a.marco, "resumo": a.id in tem_filhas, "status": a.status,
             "inicio_previsto": a.inicio_previsto, "fim_previsto": a.fim_previsto, "inicio_real": a.inicio_real,
             "fim_real": a.fim_real, "percentual_concluido": a.percentual_concluido,
             "dependencias": ", ".join(f"{db.get(Atividade, x.antecessora_id).codigo} {x.tipo}"
                                       f"{'+' if x.defasagem_dias >= 0 else ''}{x.defasagem_dias}d" if x.defasagem_dias
                                       else f"{db.get(Atividade, x.antecessora_id).codigo} {x.tipo}"
                                       for x in a.dependencias),
             "duracao": None, "folga": None, "caminho_critico": False, "atrasada": False}
        if a.id in datadas:
            folga = ls[a.id] - es[a.id]
            d.update(duracao=(a.fim_previsto - a.inicio_previsto).days + 1, folga=folga,
                     caminho_critico=folga == 0 and a.id not in tem_filhas,
                     inicio_cedo=base + timedelta(days=es[a.id]), fim_cedo=base + timedelta(days=max(ef[a.id] - 1, es[a.id])),
                     inicio_tarde=base + timedelta(days=ls[a.id]),
                     atrasada=a.status != "CONCLUIDA" and a.fim_previsto < hoje)
        linhas.append(d)
    marcos = [{"id": m.id, "descricao": m.descricao, "data_alvo": m.data_alvo, "criterio_aceite": m.criterio_aceite,
               "atividade_id": m.atividade_id, "status": m.status, "data_atingido": m.data_atingido,
               "evidencia": m.evidencia, "atrasado": m.status == "PENDENTE" and m.data_alvo < hoje}
              for m in db.scalars(select(Marco).where(Marco.projeto_id == projeto.id).order_by(Marco.data_alvo))]
    return {"projeto_id": projeto.id, "inicio": base, "fim_calculado": base + timedelta(days=max(fim_projeto - 1, 0)),
            "fim_previsto": projeto.fim_previsto, "atividades": linhas, "marcos": marcos,
            "caminho_critico": [x["codigo"] for x in linhas if x["caminho_critico"]]}


def salvar_marco(db: Session, projeto: Projeto, dados, marco: Marco | None = None) -> Marco:
    exigir_editavel(projeto)
    if marco is not None and marco.status != "PENDENTE":
        raise RegraNegocio("Só marco pendente pode ser alterado")
    atividade_do_projeto(db, projeto, dados.atividade_id)
    if not projeto.data_inicio <= dados.data_alvo <= projeto.fim_previsto:
        raise RegraNegocio("Data alvo do marco fora do período do projeto")
    novo = marco is None
    if novo:
        marco = Marco(projeto_id=projeto.id, status="PENDENTE")
        db.add(marco)
    for campo, valor in dados.model_dump(exclude={"projeto_id"}).items():
        setattr(marco, campo, valor)
    db.flush()
    evento(db, projeto.id, "MARCO", marco.id, "Incluído" if novo else "Alterado", marco.descricao)
    return marco


def atingir_marco(db: Session, projeto: Projeto, marco: Marco, data: date | None, evidencia: str) -> Marco:
    exigir_em_andamento(projeto, "Atingir marco")
    if marco.status != "PENDENTE":
        raise RegraNegocio("Marco já atingido ou cancelado")
    if marco.atividade_id is not None:
        atv = db.get(Atividade, marco.atividade_id)
        if atv.status != "CONCLUIDA":
            raise RegraNegocio(f"O marco depende da atividade {atv.codigo}, que ainda não foi concluída")
    marco.status, marco.data_atingido, marco.evidencia = "ATINGIDO", data or date.today(), evidencia
    evento(db, projeto.id, "MARCO", marco.id, "Atingido", f"{marco.descricao}: {evidencia}")
    db.flush()
    return marco


def cancelar_marco(db: Session, projeto: Projeto, marco: Marco, motivo: str) -> Marco:
    exigir_editavel(projeto)
    if marco.status != "PENDENTE":
        raise RegraNegocio("Só marco pendente pode ser cancelado")
    marco.status = "CANCELADO"
    evento(db, projeto.id, "MARCO", marco.id, "Cancelado", motivo)
    db.flush()
    return marco


# ---- alocação de recursos (ERP-0236) ------------------------------------------------------------

def segunda(d: date) -> date:
    return d - timedelta(days=d.weekday())


def salvar_alocacao(db: Session, projeto: Projeto, dados, aloc: Alocacao | None = None) -> Alocacao:
    exigir_editavel(projeto)
    if aloc is not None and aloc.status != "RASCUNHO":
        raise RegraNegocio("Só alocação em rascunho pode ser alterada")
    funcionario(db, dados.funcionario_id, projeto.coligada_id)
    atividade_do_projeto(db, projeto, dados.atividade_id)
    from app.modules.folha import v10_sst  # claude-2 — V10 D2 (AUT-065, V10-PES-05): aptidão SST na alocação
    v10_sst.exigir_apto(db, dados.funcionario_id, [v10_sst.chave_de("PROJETO", projeto.id),
                                                    v10_sst.chave_de("PAPEL", dados.papel)])
    semanas = [segunda(s.semana) for s in dados.semanas]
    if len(set(semanas)) != len(semanas):
        raise RegraNegocio("Semana repetida na alocação")
    for s in semanas:
        if s + timedelta(days=6) < projeto.data_inicio or s > projeto.fim_previsto:
            raise RegraNegocio(f"Semana de {s:%d/%m/%Y} fora do período do projeto")
    for s in dados.semanas:
        centro_custo(db, s.centro_custo_id, projeto.coligada_id)
    soma = q(sum((s.horas for s in dados.semanas), ZERO))
    if soma != q(dados.horas_previstas):
        raise RegraNegocio(f"Soma das horas semanais ({soma} h) diferente das horas previstas "
                           f"({q(dados.horas_previstas)} h)")
    novo = aloc is None
    if novo:
        aloc = Alocacao(projeto_id=projeto.id, status="RASCUNHO")
        db.add(aloc)
    for campo in ("atividade_id", "papel", "funcionario_id", "horas_previstas", "observacao"):
        setattr(aloc, campo, getattr(dados, campo))
    aloc.taxa_custo = (dados.taxa_custo if dados.taxa_custo is not None
                       else parametros(db, projeto.coligada_id).taxa_hora_padrao)
    aloc.semanas.clear()
    db.flush()
    aloc.semanas.extend(AlocacaoSemana(semana=segunda(s.semana), horas=s.horas,
                                       centro_custo_id=s.centro_custo_id or projeto.centro_custo_id)
                        for s in dados.semanas)
    db.flush()
    evento(db, projeto.id, "ALOCACAO", aloc.id, "Incluída" if novo else "Alterada",
           f"{aloc.papel}: {q(aloc.horas_previstas)} h")
    return aloc


def conflitos_alocacao(db: Session, aloc: Alocacao, coligada_id: int) -> list[dict]:
    """Por semana: horas da alocação, horas já confirmadas do colaborador (todos os projetos), capacidade,
    disponibilidade e se há conflito."""
    capacidade = q(parametros(db, coligada_id).capacidade_semanal_horas)
    linhas = []
    for s in aloc.semanas:
        outras = db.scalar(select(func.coalesce(func.sum(AlocacaoSemana.horas), 0))
                           .join(Alocacao, Alocacao.id == AlocacaoSemana.alocacao_id)
                           .join(Projeto, Projeto.id == Alocacao.projeto_id)
                           .where(Alocacao.funcionario_id == aloc.funcionario_id, Alocacao.status == "CONFIRMADA",
                                  Alocacao.id != aloc.id, AlocacaoSemana.semana == s.semana,
                                  Projeto.coligada_id == coligada_id))
        outras = q(Decimal(outras))
        disponivel = q(capacidade - outras)
        linhas.append({"semana": s.semana, "horas": s.horas, "outras_alocacoes": outras, "capacidade": capacidade,
                       "disponibilidade": disponivel, "conflito": s.horas > disponivel})
    return linhas


def _exigir_competencia(db: Session, projeto: Projeto, aloc: Alocacao, justificativa: str | None) -> str | None:
    """F28 (V10): havendo requisito de competência aberto no projeto, a pessoa precisa ser elegível a algum deles
    (só sim/não — sem nível ou nota) ou o gestor justifica. Devolve o texto da justificativa usada, se houve."""
    from app.modules.desenvolvimento.models import RequisitoCompetencia
    from app.modules.desenvolvimento.service import elegibilidade
    reqs = list(db.scalars(select(RequisitoCompetencia).where(
        RequisitoCompetencia.projeto_id == projeto.id, RequisitoCompetencia.status == "ABERTO")))
    if not reqs or any(e["funcionario_id"] == aloc.funcionario_id for r in reqs for e in elegibilidade(db, r)["elegiveis"]):
        return None
    if not (justificativa or "").strip() or len(justificativa.strip()) < 5:
        nome = db.get(Funcionario, aloc.funcionario_id).nome
        raise RegraNegocio(f"{nome} não é elegível aos requisitos de competência abertos do projeto: "
                           "informe a justificativa do gestor para confirmar a alocação")
    return justificativa.strip()


def confirmar_alocacao(db: Session, projeto: Projeto, aloc: Alocacao, justificativa_competencia: str | None = None
                       ) -> Alocacao:
    exigir_editavel(projeto)
    if aloc.status != "RASCUNHO":
        raise RegraNegocio("Só alocação em rascunho pode ser confirmada")
    justificada = _exigir_competencia(db, projeto, aloc, justificativa_competencia)
    for c in conflitos_alocacao(db, aloc, projeto.coligada_id):
        if c["conflito"]:
            nome = db.get(Funcionario, aloc.funcionario_id).nome
            raise RegraNegocio(f"Conflito de alocação: {nome} na semana de {c['semana']:%d/%m/%Y} teria "
                               f"{q(c['outras_alocacoes'] + c['horas'])} h (capacidade {c['capacidade']} h)")
    aloc.status = "CONFIRMADA"
    evento(db, projeto.id, "ALOCACAO", aloc.id, "Confirmada", f"{aloc.papel}: {q(aloc.horas_previstas)} h"
           + (f" — sem elegibilidade de competência, justificado: {justificada}" if justificada else ""))
    db.flush()
    return aloc


def encerrar_alocacao(db: Session, projeto: Projeto, aloc: Alocacao, cancelar: bool, motivo: str) -> Alocacao:
    if cancelar:
        if aloc.status not in ("RASCUNHO", "CONFIRMADA"):
            raise RegraNegocio("Alocação já encerrada ou cancelada")
        aloc.status = "CANCELADA"
    else:
        if aloc.status != "CONFIRMADA":
            raise RegraNegocio("Só alocação confirmada pode ser encerrada")
        aloc.status = "ENCERRADA"
    aloc.observacao = motivo[:255]
    evento(db, projeto.id, "ALOCACAO", aloc.id, aloc.status.capitalize(), motivo)
    db.flush()
    return aloc


# ---- apontamento de horas (ERP-0237) -----------------------------------------------------------

def _taxa(db: Session, projeto: Projeto, funcionario_id: int) -> Decimal:
    taxa = db.scalar(select(Alocacao.taxa_custo).where(
        Alocacao.projeto_id == projeto.id, Alocacao.funcionario_id == funcionario_id,
        Alocacao.status.in_(("CONFIRMADA", "ENCERRADA"))).order_by(Alocacao.id.desc()))
    return taxa if taxa is not None else parametros(db, projeto.coligada_id).taxa_hora_padrao


def salvar_apontamento(db: Session, projeto: Projeto, dados, usuario_id: int,
                       apt: Apontamento | None = None) -> Apontamento:
    exigir_em_andamento(projeto, "Apontamento de horas")
    if apt is not None and apt.status not in ("RASCUNHO", "REPROVADO"):
        raise RegraNegocio("Só apontamento em rascunho ou reprovado pode ser alterado")
    atv = atividade_do_projeto(db, projeto, dados.atividade_id, "Tarefa")
    if atv.status in ("CONCLUIDA", "CANCELADA"):
        raise RegraNegocio(f"Tarefa {atv.codigo} está {atv.status.lower()}: não recebe apontamento")
    if filhas(db, atv.id):
        raise RegraNegocio(f"Tarefa {atv.codigo} é resumo da EAP: aponte nas subatividades")
    func_ = funcionario(db, dados.funcionario_id, projeto.coligada_id)
    na_equipe = any(m.funcionario_id == func_.id for m in projeto.equipe) or db.scalar(
        select(func.count()).select_from(Alocacao).where(Alocacao.projeto_id == projeto.id,
                                                          Alocacao.funcionario_id == func_.id,
                                                          Alocacao.status.in_(("CONFIRMADA", "ENCERRADA"))))
    if not na_equipe:
        raise RegraNegocio(f"{func_.nome} não está na equipe nem alocado(a) no projeto")
    if dados.data_trabalho > date.today():
        raise RegraNegocio("Data de trabalho no futuro")
    if dados.data_trabalho < projeto.data_inicio:
        raise RegraNegocio("Data de trabalho anterior ao início do projeto")
    dia = select(func.coalesce(func.sum(Apontamento.horas_efetivas), 0)).where(
        Apontamento.funcionario_id == func_.id, Apontamento.data_trabalho == dados.data_trabalho,
        Apontamento.status.notin_(("REPROVADO", "ESTORNADO")))
    if apt is not None:
        dia = dia.where(Apontamento.id != apt.id)
    total_dia = q(Decimal(db.scalar(dia)) + dados.horas_efetivas)
    if total_dia > 24:
        raise RegraNegocio(f"{func_.nome} teria {total_dia} h apontadas em {dados.data_trabalho:%d/%m/%Y}")
    if dados.eventos:
        soma = q(sum((e.horas for e in dados.eventos), ZERO))
        if soma != q(dados.horas_efetivas):
            raise RegraNegocio(f"Soma das horas dos eventos ({soma} h) diferente das horas efetivas "
                               f"({q(dados.horas_efetivas)} h)")
        for e in dados.eventos:
            contabil.conta_da_coligada(db, e.conta_custo_id, projeto.coligada_id, "custo do evento")
    novo = apt is None
    if novo:
        apt = Apontamento(projeto_id=projeto.id, numero=numero(db, projeto, "APT"), criado_por=usuario_id)
        db.add(apt)
    for campo in ("atividade_id", "funcionario_id", "data_trabalho", "horas_efetivas", "tipo_apontamento",
                  "atividade_executada"):
        setattr(apt, campo, getattr(dados, campo))
    apt.taxa_aprovada = dados.taxa_aprovada if dados.taxa_aprovada is not None else _taxa(db, projeto, func_.id)
    apt.valor = q(apt.horas_efetivas * apt.taxa_aprovada)
    apt.status, apt.motivo = "RASCUNHO", None
    apt.eventos.clear()
    db.flush()
    apt.eventos.extend(ApontamentoEvento(**e.model_dump()) for e in dados.eventos)
    db.flush()
    evento(db, projeto.id, "APONTAMENTO", apt.id, "Incluído" if novo else "Alterado",
           f"{func_.nome}: {q(apt.horas_efetivas)} h em {atv.codigo}")
    return apt


def enviar_apontamento(db: Session, projeto: Projeto, apt: Apontamento) -> Apontamento:
    if apt.status != "RASCUNHO":
        raise RegraNegocio("Só apontamento em rascunho pode ser enviado")
    apt.status = "ENVIADO"
    evento(db, projeto.id, "APONTAMENTO", apt.id, "Enviado", f"Apontamento {apt.numero} para aprovação")
    db.flush()
    return apt


def aprovar_apontamento(db: Session, projeto: Projeto, apt: Apontamento, usuario_id: int) -> Apontamento:
    exigir_em_andamento(projeto, "Aprovar apontamento")
    if apt.status != "ENVIADO":
        raise RegraNegocio("Só apontamento enviado pode ser aprovado")
    exigir_segregacao(apt.criado_por, usuario_id, "o apontamento")
    apt.status, apt.aprovador_id, apt.aprovado_em = "APROVADO", usuario_id, agora()
    p = parametros(db, projeto.coligada_id)
    if p.conta_custo_id and p.conta_mao_obra_id and apt.valor > 0:
        partidas, total = [], ZERO
        eventos = apt.eventos or [ApontamentoEvento(horas=apt.horas_efetivas, descricao=apt.atividade_executada)]
        for e in eventos:
            valor = q(e.horas * apt.taxa_aprovada)
            total += valor
            partidas.append(contabil.PartidaDados(e.conta_custo_id or p.conta_custo_id, "D", valor,
                                                  centro_custo_id=projeto.centro_custo_id, historico=e.descricao[:200]))
        partidas.append(contabil.PartidaDados(p.conta_mao_obra_id, "C", total))
        contabil.lancar(db, data=apt.data_trabalho, historico=f"Apropriação de horas — projeto {projeto.codigo}, "
                        f"apontamento {apt.numero}", partidas=partidas, filial_id=projeto.filial_id,
                        origem=ORIGEM_APONTAMENTO, origem_id=apt.id)
        apt.contabilizado = True
    evento(db, projeto.id, "APONTAMENTO", apt.id, "Aprovado", f"Apontamento {apt.numero}: {q(apt.valor)}"
           + ("; apropriado na contabilidade" if apt.contabilizado else ""))
    db.flush()
    return apt


def reprovar_apontamento(db: Session, projeto: Projeto, apt: Apontamento, motivo: str) -> Apontamento:
    if apt.status != "ENVIADO":
        raise RegraNegocio("Só apontamento enviado pode ser reprovado")
    apt.status, apt.motivo = "REPROVADO", motivo
    evento(db, projeto.id, "APONTAMENTO", apt.id, "Reprovado", motivo)
    db.flush()
    return apt


def estornar_apontamento(db: Session, projeto: Projeto, apt: Apontamento, motivo: str) -> Apontamento:
    exigir_editavel(projeto)
    if apt.status != "APROVADO":
        raise RegraNegocio("Só apontamento aprovado pode ser estornado")
    if apt.contabilizado:
        contabil.estornar_origem(db, ORIGEM_APONTAMENTO, apt.id, date.today())
    apt.status, apt.motivo = "ESTORNADO", motivo
    evento(db, projeto.id, "APONTAMENTO", apt.id, "Estornado", motivo)
    db.flush()
    return apt


# ---- custos: orçamento × realizado × comprometido -----------------------------------------------

def custos(db: Session, projeto: Projeto) -> dict:
    """Custo realizado e comprometido por origem e por atividade da EAP, receita e rentabilidade.

    Realizado: horas aprovadas, despesas lançadas, consumo de material baixado e ordens de compra recebidas.
    Comprometido: despesas aprovadas, ordens de compra em aberto e requisições aprovadas ainda sem ordem.
    """
    from app.modules.compras import service as compras
    from app.modules.compras.models import Requisicao
    cat = {k: {"realizado": ZERO, "comprometido": ZERO} for k in ("MAO_DE_OBRA", "DESPESAS", "MATERIAIS", "COMPRAS")}
    por_atv = defaultdict(lambda: {"realizado": ZERO, "comprometido": ZERO})

    def soma(categoria, atividade_id, campo, valor):
        cat[categoria][campo] += valor
        por_atv[atividade_id][campo] += valor

    horas = ZERO
    for a in db.scalars(select(Apontamento).where(Apontamento.projeto_id == projeto.id,
                                                  Apontamento.status == "APROVADO")):
        soma("MAO_DE_OBRA", a.atividade_id, "realizado", a.valor)
        horas += a.horas_efetivas
    for d in db.scalars(select(Despesa).where(Despesa.projeto_id == projeto.id,
                                              Despesa.status.in_(("APROVADA", "LANCADA")))):
        soma("DESPESAS", d.atividade_id, "realizado" if d.status == "LANCADA" else "comprometido", d.valor_total)
    for c in db.scalars(select(ConsumoMaterial).where(ConsumoMaterial.projeto_id == projeto.id,
                                                      ConsumoMaterial.status == "BAIXADO")):
        soma("MATERIAIS", c.atividade_id, "realizado", c.valor_total)
    solicitado = ZERO
    for v in db.scalars(select(RequisicaoProjeto).where(RequisicaoProjeto.projeto_id == projeto.id)):
        req = db.get(Requisicao, v.requisicao_id)
        ocs = [o for o in compras.ordens_da_requisicao(db, req) if o.status not in ("CANCELADA", "RECUSADA")]
        if ocs:
            for o in ocs:
                soma("COMPRAS", v.atividade_id, "realizado" if o.status in ("RECEBIDA", "ENCERRADA") else "comprometido",
                     q(o.valor_total * (o.taxa_cambio or 1)))
        elif req.status in ("APROVADA", "EM_COTACAO", "COTACAO_APROVADA"):
            soma("COMPRAS", v.atividade_id, "comprometido", req.valor_estimado)
        elif req.status in ("RASCUNHO", "EM_APROVACAO"):
            solicitado += req.valor_estimado
    faturado = a_faturar = ZERO
    ultimo_fisico = ZERO
    for m in db.scalars(select(Medicao).where(Medicao.projeto_id == projeto.id,
                                              Medicao.status.in_(("APROVADA", "FATURADA", "EM_APROVACAO")))):
        if m.status == "FATURADA":
            faturado += m.valor_medicao
        elif m.status == "APROVADA":
            a_faturar += m.valor_medicao
        if m.status in ("APROVADA", "FATURADA"):
            ultimo_fisico = max(ultimo_fisico, m.percentual_fisico_medido)
    realizado = q(sum((v["realizado"] for v in cat.values()), ZERO))
    comprometido = q(sum((v["comprometido"] for v in cat.values()), ZERO))
    orcamento = q(projeto.orcamento)
    lista = [a for a in atividades(db, projeto.id) if a.status != "CANCELADA"]
    folhas = [a for a in lista if not any(x.pai_id == a.id for x in lista)]
    peso_total = sum((a.custo_previsto for a in folhas), ZERO)
    avanco_eap = (q(sum((a.custo_previsto * a.percentual_concluido for a in folhas), ZERO) / peso_total)
                  if peso_total > 0 else ZERO)
    avanco = max(ultimo_fisico, avanco_eap)
    valor_agregado = q(orcamento * avanco / 100)
    receita = q(projeto.valor_contratado)
    atividades_out = []
    for a in lista:
        r, c = por_atv[a.id]["realizado"], por_atv[a.id]["comprometido"]
        atividades_out.append({"id": a.id, "codigo": a.codigo, "entregavel": a.entregavel, "pai_id": a.pai_id,
                               "previsto": q(a.custo_previsto), "realizado": q(r), "comprometido": q(c),
                               "desvio": q(r + c - a.custo_previsto), "percentual_concluido": a.percentual_concluido})
    sem = por_atv.get(None)
    if sem and (sem["realizado"] or sem["comprometido"]):
        atividades_out.append({"id": None, "codigo": "—", "entregavel": "Sem atividade da EAP", "pai_id": None,
                               "previsto": ZERO, "realizado": q(sem["realizado"]), "comprometido": q(sem["comprometido"]),
                               "desvio": q(sem["realizado"] + sem["comprometido"]), "percentual_concluido": None})
    return {
        "projeto_id": projeto.id, "codigo": projeto.codigo, "orcamento": orcamento,
        "orcamento_original": q(projeto.orcamento_original or projeto.orcamento),
        "custo_previsto_eap": q(sum((a.custo_previsto for a in lista if a.pai_id is None), ZERO)),
        "realizado": realizado, "comprometido": comprometido, "solicitado": q(solicitado),
        "disponivel": q(orcamento - realizado - comprometido), "desvio": q(realizado + comprometido - orcamento),
        "percentual_consumido": q((realizado + comprometido) * 100 / orcamento) if orcamento else ZERO,
        "horas_aprovadas": q(horas),
        "categorias": [{"categoria": k, "realizado": q(v["realizado"]), "comprometido": q(v["comprometido"])}
                       for k, v in cat.items()],
        "atividades": atividades_out,
        "receita_contratada": receita, "faturado": q(faturado), "a_faturar": q(a_faturar),
        "avanco_fisico": q(avanco), "valor_agregado": valor_agregado,
        "indice_custo": q(valor_agregado / realizado, 4) if realizado else None,
        "margem_prevista": q(receita - orcamento), "margem_projetada": q(receita - max(orcamento, realizado + comprometido)),
        "margem_realizada": q(faturado - realizado),
        "margem_percentual": q((receita - max(orcamento, realizado + comprometido)) * 100 / receita) if receita else None,
    }


def exigir_saldo_orcamento(db: Session, projeto: Projeto, valor: Decimal, documento: str) -> None:
    if parametros(db, projeto.coligada_id).permite_estouro_orcamento:
        return
    saldo = custos(db, projeto)["disponivel"]
    if q(valor) > saldo:
        raise RegraNegocio(f"{documento} de {q(valor)} ultrapassa o saldo do orçamento do projeto ({saldo}); "
                           "registre uma mudança de escopo")


# ---- portfólio (ERP-0232) --------------------------------------------------------------------

def portfolio(db: Session, coligada_id: int, filiais: list[int], ano: int | None, status: str | None) -> dict:
    st = select(Projeto).where(Projeto.coligada_id == coligada_id, Projeto.filial_id.in_(filiais))
    if ano:
        st = st.where(func.extract("year", Projeto.data_inicio) == ano)
    if status:
        st = st.where(Projeto.status == status)
    p = parametros(db, coligada_id)
    hoje = date.today()
    linhas = []
    for prj in db.scalars(st.order_by(Projeto.codigo)):
        c = custos(db, prj)
        riscos_altos = db.scalar(select(func.count()).select_from(Risco).where(
            Risco.projeto_id == prj.id, Risco.status.in_(("ABERTO", "EM_TRATAMENTO")),
            Risco.exposicao >= p.limite_risco_alto))
        gerente = db.get(Usuario, prj.gerente_id)
        linhas.append({
            "id": prj.id, "codigo": prj.codigo, "nome": prj.nome, "tipo_projeto": prj.tipo_projeto,
            "gerente": gerente.nome if gerente else None, "status": prj.status, "prioridade": prj.prioridade,
            "data_inicio": prj.data_inicio, "prazo": prj.fim_previsto,
            "atrasado": prj.status in EDITAVEIS and prj.fim_previsto < hoje,
            "orcamento": c["orcamento"], "custo": c["realizado"], "comprometido": c["comprometido"],
            "desvio": c["desvio"], "avanco_fisico": c["avanco_fisico"], "receita": c["receita_contratada"],
            "faturado": c["faturado"], "margem_projetada": c["margem_projetada"], "margem_percentual": c["margem_percentual"],
            "riscos_altos": riscos_altos, "centro_resultado": prj.centro_resultado})
    ativos = [x for x in linhas if x["status"] in EDITAVEIS]
    total = lambda k, lst=linhas: q(sum((x[k] for x in lst), ZERO))  # noqa: E731
    return {"ano": ano, "projetos_ativos": len(ativos), "projetos": linhas,
            "orcamento_total": total("orcamento"), "realizado": total("custo"), "custo_comprometido": total("comprometido"),
            "desvio": total("desvio"), "receita_total": total("receita"), "faturado": total("faturado"),
            "margem_projetada": total("margem_projetada"),
            "risco_alto": sum(x["riscos_altos"] for x in linhas), "atrasados": sum(1 for x in ativos if x["atrasado"])}


# ---- claude-2 — V10 pacote B2 (V10-PROJ-04 / AUT-035): propagação de atraso às sucessoras --------------------------

def _minimo_da_dependencia(dep, pred: Atividade) -> tuple[str, date]:
    """Menor data permitida para a sucessora pela dependência, com as datas efetivas da antecessora (real se houver)."""
    ini = pred.inicio_real or pred.inicio_previsto
    fim = pred.fim_real or pred.fim_previsto
    lag = timedelta(days=dep.defasagem_dias)
    if dep.tipo == "FS":
        return "inicio", fim + timedelta(days=1) + lag
    if dep.tipo == "SS":
        return "inicio", ini + lag
    if dep.tipo == "FF":
        return "fim", fim + lag
    return "fim", ini + lag  # SF


def propagar_atraso(db: Session, projeto: Projeto, atv: Atividade, motivo: str, estimativa: bool = False,
                    avisar: bool = True) -> list[Atividade]:
    """Empurra as sucessoras ainda planejadas para o mínimo que as dependências (FS/SS/FF/SF + defasagem) exigem.

    Nunca antecipa, mantém a duração, não toca em atividade já iniciada nem na linha de base (tabela própria) e avisa
    o gerente uma única vez por replanejamento, listando as atividades e as equipes alocadas nelas.
    """
    if atv.inicio_previsto is None or atv.fim_previsto is None:
        return []
    movidas: dict[int, Atividade] = {}
    fila = [atv]
    while fila:
        atual = fila.pop(0)
        for dep in db.scalars(select(Dependencia).where(Dependencia.antecessora_id == atual.id)):
            suc = db.get(Atividade, dep.atividade_id)
            if suc.status != "PLANEJADA" or suc.inicio_previsto is None or suc.fim_previsto is None:
                continue
            if (atual.inicio_previsto or atual.inicio_real) is None:
                continue
            campo, minimo = _minimo_da_dependencia(dep, atual)
            alvo = suc.inicio_previsto if campo == "inicio" else suc.fim_previsto
            if alvo >= minimo:
                continue
            dias = timedelta(days=(minimo - alvo).days)
            suc.inicio_previsto += dias
            suc.fim_previsto += dias
            if estimativa:
                suc.previsao_estimada = True
            movidas[suc.id] = suc
            evento(db, projeto.id, "ATIVIDADE", suc.id, "Previsão deslocada",
                   f"{suc.codigo} +{dias.days} dia(s) por {atual.codigo}: {motivo}")
            fila.append(suc)
    db.flush()
    if movidas and avisar:
        equipes = sorted({f.nome for f in db.scalars(select(Funcionario).join(
            Alocacao, Alocacao.funcionario_id == Funcionario.id).where(
            Alocacao.atividade_id.in_(list(movidas)), Alocacao.status != "CANCELADA"))})
        texto = (f"{atv.codigo}: {motivo}. Deslocadas: {', '.join(m.codigo for m in movidas.values())}"
                 + (f". Equipe afetada: {', '.join(equipes)}" if equipes else ""))
        from app.modules.workflow.notificacoes import notificar
        notificar(db, projeto.gerente_id, "PROJETOS", f"{projeto.codigo}: cronograma replanejado", texto[:480],
                  link="/projetos/cronograma")
    return list(movidas.values())
