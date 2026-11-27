"""Planejamento de capacidade (IJPX-003), carreira (14-08), onboarding (14-03), ciclo de desempenho (14-07),
Pessoas 360 (14-01) e perfil/base legal das vagas (14-02). Sem commit (a rota confirma)."""
import re
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.common import RegraNegocio
from app.modules.core.models import Usuario
from app.modules.desenvolvimento.models import Competencia, PlanoDesenvolvimento, Proficiencia
from app.modules.desenvolvimento.models_extra import (
    BaseLegalCandidato, CicloDesempenho, CompetenciaVaga, DemandaCapacidade, InteresseCarreira, ItemOnboarding,
    ModeloOnboarding, Onboarding, PapelFuncionario, ParticipacaoDesempenho, PlanoCapacidade, TrilhaCarreira,
    VinculoFuncionario,
)
from app.modules.desenvolvimento.service import (
    conferir_versao, niveis_validos, proficiencia_atual, texto, usuario_do_funcionario,
)
from app.modules.folha.models import Cargo, Funcionario, IdentidadeFuncionario
from app.modules.integracoes.dominio import publicar_evento

AREAS_ONBOARDING = ("RH", "TI", "GESTOR", "SST", "FACILITIES")
CENARIOS = ("BASE", "OTIMISTA", "PESSIMISTA")


def agora() -> datetime:
    return datetime.now()


def _funcionario(db: Session, fid: int, filiais: list[int], ativo: bool = True) -> Funcionario:
    f = db.get(Funcionario, fid)
    if f is None or f.filial_id not in filiais:
        raise HTTPException(404, "Funcionário não encontrado nesta filial")
    if ativo and f.situacao != "ATIVO":
        raise RegraNegocio("Funcionário desligado")
    return f


def _competencia_nivel(db: Session, coligada_id: int, competencia_id: int, nivel: int) -> Competencia:
    c = db.get(Competencia, competencia_id)
    if c is None or c.coligada_id != coligada_id:
        raise RegraNegocio("Competência inválida")
    _, niveis = niveis_validos(db, coligada_id, c.escala_codigo)
    if nivel not in niveis:
        raise RegraNegocio(f"{c.nome}: nível {nivel} fora da escala")
    return c


# ---- planejamento de capacidade ----------------------------------------------------------------

def _validar_demandas(db: Session, coligada_id: int, demandas: list) -> None:
    if not demandas:
        raise RegraNegocio("Informe ao menos uma demanda")
    for d in demandas:
        _competencia_nivel(db, coligada_id, d.competencia_id, d.nivel_minimo)
        if d.quantidade < 1:
            raise RegraNegocio("Quantidade mínima por demanda é 1")
        if d.cargo_id and db.get(Cargo, d.cargo_id) is None:
            raise RegraNegocio("Cargo inválido")
        if d.acao and d.acao not in ("DESENVOLVER", "CONTRATAR", "REALOCAR", "TERCEIRIZAR"):
            raise RegraNegocio("Ação inválida para a lacuna")


def criar_plano(db: Session, ctx, dados) -> PlanoCapacidade:
    if dados.filial_id not in ctx.filiais_ids:
        raise RegraNegocio("Unidade fora do seu escopo")
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2]|T[1-4])", dados.periodo):
        raise RegraNegocio("Período no formato AAAA-MM ou AAAA-T1..T4")
    if dados.cenario not in CENARIOS:
        raise RegraNegocio("Cenário inválido")
    u = db.get(Usuario, dados.responsavel_id)
    if u is None or not u.ativo:
        raise RegraNegocio("Responsável deve ser usuário ativo")
    _validar_demandas(db, ctx.coligada.id, dados.demandas)
    p = PlanoCapacidade(coligada_id=ctx.coligada.id, filial_id=dados.filial_id, periodo=dados.periodo,
                        responsavel_id=dados.responsavel_id, cenario=dados.cenario, observacao=dados.observacao,
                        status="SIMULADO", demandas=[DemandaCapacidade(**d.model_dump()) for d in dados.demandas])
    db.add(p)
    db.flush()
    return p


def alterar_plano(db: Session, ctx, p: PlanoCapacidade, dados) -> PlanoCapacidade:
    conferir_versao(p, dados.versao)
    if p.status != "SIMULADO":
        raise RegraNegocio("Só o plano em simulação é alterado; publicado: replaneje")
    _validar_demandas(db, ctx.coligada.id, dados.demandas)
    p.cenario, p.observacao, p.responsavel_id = dados.cenario, dados.observacao, dados.responsavel_id
    p.demandas.clear()
    db.flush()
    p.demandas.extend(DemandaCapacidade(**d.model_dump()) for d in dados.demandas)
    db.flush()
    return p


def simular(db: Session, p: PlanoCapacidade) -> list[dict]:
    """Oferta = pessoas ativas da unidade com a competência comprovada no nível (só a contagem)."""
    saida = []
    for d in p.demandas:
        ids = set()
        for prof in db.scalars(select(Proficiencia).where(Proficiencia.competencia_id == d.competencia_id,
                                                          Proficiencia.status == "VALIDA",
                                                          Proficiencia.nivel >= d.nivel_minimo)):
            f = db.get(Funcionario, prof.funcionario_id)
            if f and f.situacao == "ATIVO" and f.filial_id == p.filial_id and (not d.cargo_id or f.cargo_id == d.cargo_id) \
                    and (prof.validade is None or prof.validade >= date.today()):
                ids.add(f.id)
        em_pdi = db.scalar(select(func.count(func.distinct(PlanoDesenvolvimento.funcionario_id))).where(
            PlanoDesenvolvimento.competencia_id == d.competencia_id, PlanoDesenvolvimento.filial_id == p.filial_id,
            PlanoDesenvolvimento.status.in_(("PACTUADO", "EM_ANDAMENTO", "EM_REVISAO")),
            PlanoDesenvolvimento.nivel_alvo >= d.nivel_minimo)) or 0
        lacuna = max(0, d.quantidade - len(ids))
        sugestao = d.acao or ("—" if lacuna == 0 else "DESENVOLVER" if em_pdi >= lacuna else "CONTRATAR")
        c = db.get(Competencia, d.competencia_id)
        saida.append({"demanda_id": d.id, "competencia_id": c.id, "competencia": c.nome, "nivel_minimo": d.nivel_minimo,
                      "cargo": db.get(Cargo, d.cargo_id).descricao if d.cargo_id else None, "demanda": d.quantidade,
                      "oferta": len(ids), "em_desenvolvimento": em_pdi, "lacuna": lacuna, "acao": sugestao})
    return saida


def validar_plano(db: Session, ctx, p: PlanoCapacidade, versao: int | None) -> PlanoCapacidade:
    conferir_versao(p, versao)
    if p.status != "SIMULADO":
        raise RegraNegocio("Só se valida plano em simulação")
    p.status, p.validado_por_id = "VALIDADO", ctx.usuario.id
    db.flush()
    return p


def publicar_plano(db: Session, ctx, p: PlanoCapacidade, versao: int | None) -> PlanoCapacidade:
    conferir_versao(p, versao)
    if p.status != "VALIDADO":
        raise RegraNegocio("Publique depois de validar")
    p.status, p.publicado_em = "PUBLICADO", agora()
    db.flush()
    lacunas = [{k: x[k] for k in ("competencia_id", "nivel_minimo", "lacuna", "acao")} for x in simular(db, p) if x["lacuna"]]
    publicar_evento(db, "staffing_requirement_published", "hr_workforce_plan", p.id, p.versao, coligada_id=p.coligada_id,
                    filial_id=p.filial_id, ator=f"usuario:{ctx.usuario.id}",
                    dados={"periodo": p.periodo, "cenario": p.cenario, "lacunas": lacunas})
    return p


def replanejar_plano(db: Session, ctx, p: PlanoCapacidade, versao: int | None, motivo: str) -> PlanoCapacidade:
    conferir_versao(p, versao)
    if p.status not in ("VALIDADO", "PUBLICADO"):
        raise RegraNegocio("Replaneja-se plano validado ou publicado")
    motivo = texto(motivo, "Motivo do replanejamento", 15)
    novo = PlanoCapacidade(coligada_id=p.coligada_id, filial_id=p.filial_id, periodo=p.periodo,
                           responsavel_id=p.responsavel_id, cenario=p.cenario, observacao=motivo, status="SIMULADO",
                           demandas=[DemandaCapacidade(cargo_id=d.cargo_id, competencia_id=d.competencia_id,
                                                       nivel_minimo=d.nivel_minimo, quantidade=d.quantidade, acao=d.acao)
                                     for d in p.demandas])
    db.add(novo)
    db.flush()
    p.status, p.substituido_por_id = "REPLANEJADO", novo.id
    db.flush()
    return novo


# ---- carreira ----------------------------------------------------------------------------------

def salvar_trilha_carreira(db: Session, coligada_id: int, dados, t: TrilhaCarreira | None = None) -> TrilhaCarreira:
    if dados.cargo_origem_id == dados.cargo_destino_id:
        raise RegraNegocio("Cargo de destino deve ser diferente do de origem")
    for cid in (dados.cargo_origem_id, dados.cargo_destino_id):
        if db.get(Cargo, cid) is None:
            raise RegraNegocio("Cargo inválido")
    if not dados.requisitos:
        raise RegraNegocio("Informe ao menos um requisito de competência")
    vistos = set()
    for r in dados.requisitos:
        _competencia_nivel(db, coligada_id, r.competencia_id, r.nivel)
        if r.competencia_id in vistos:
            raise RegraNegocio("Competência repetida nos requisitos")
        vistos.add(r.competencia_id)
    if t is None:
        t = TrilhaCarreira(coligada_id=coligada_id)
        db.add(t)
    t.nome, t.cargo_origem_id, t.cargo_destino_id = dados.nome.strip(), dados.cargo_origem_id, dados.cargo_destino_id
    t.tempo_minimo_meses, t.requisitos, t.ativa = dados.tempo_minimo_meses, [r.model_dump() for r in dados.requisitos], dados.ativa
    db.flush()
    return t


def simular_carreira(db: Session, f: Funcionario, t: TrilhaCarreira) -> dict:
    itens, atendidos = [], 0
    for r in t.requisitos:
        atual = proficiencia_atual(db, f.id, r["competencia_id"])
        nivel = atual.nivel if atual else 0
        ok = nivel >= r["nivel"]
        atendidos += ok
        itens.append({"competencia_id": r["competencia_id"], "competencia": db.get(Competencia, r["competencia_id"]).nome,
                      "exigido": r["nivel"], "comprovado": nivel, "atende": ok})
    meses = (date.today().year - f.data_admissao.year) * 12 + date.today().month - f.data_admissao.month
    tempo_ok = meses >= t.tempo_minimo_meses
    total = len(t.requisitos) + 1
    prontidao = (Decimal(atendidos + (1 if tempo_ok else 0)) * 100 / total).quantize(Decimal("0.01"), ROUND_HALF_UP)
    return {"trilha_id": t.id, "cargo_atual_ok": f.cargo_id == t.cargo_origem_id, "requisitos": itens,
            "meses_na_empresa": meses, "tempo_minimo_meses": t.tempo_minimo_meses, "tempo_ok": tempo_ok,
            "prontidao": float(prontidao),
            "aviso": "Prontidão e interesse não promovem: a mudança de cargo é uma movimentação aprovada no DP."}


def registrar_interesse(db: Session, ctx, f: Funcionario, t: TrilhaCarreira, motivacao: str) -> InteresseCarreira:
    if not t.ativa:
        raise RegraNegocio("Trilha de carreira inativa")
    if db.scalar(select(InteresseCarreira.id).where(InteresseCarreira.funcionario_id == f.id,
                                                    InteresseCarreira.trilha_id == t.id,
                                                    InteresseCarreira.status.in_(("REGISTRADO", "EM_AVALIACAO")))):
        raise RegraNegocio("Já há interesse aberto nesta trilha")
    sim = simular_carreira(db, f, t)
    i = InteresseCarreira(trilha_id=t.id, funcionario_id=f.id, registrado_por_id=ctx.usuario.id,
                          motivacao=texto(motivacao, "Motivação", 15), prontidao=Decimal(str(sim["prontidao"])),
                          status="REGISTRADO")
    db.add(i)
    db.flush()
    return i


def avaliar_mobilidade(db: Session, ctx, i: InteresseCarreira, dados) -> InteresseCarreira:
    conferir_versao(i, dados.versao)
    if i.status not in ("REGISTRADO", "EM_AVALIACAO"):
        raise RegraNegocio("Interesse já avaliado ou encerrado")
    if dados.resultado not in ("EM_AVALIACAO", "APTO", "NAO_APTO"):
        raise RegraNegocio("Resultado inválido")
    if usuario_do_funcionario(db, i.funcionario_id) == ctx.usuario.id:
        raise HTTPException(403, "O colaborador não avalia a própria mobilidade")
    f = db.get(Funcionario, i.funcionario_id)
    i.prontidao = Decimal(str(simular_carreira(db, f, db.get(TrilhaCarreira, i.trilha_id))["prontidao"]))
    i.status, i.parecer = dados.resultado, texto(dados.parecer, "Parecer", 20)
    i.avaliado_por_id, i.avaliado_em = ctx.usuario.id, agora()
    db.flush()  # nenhuma alteração de cargo ou salário aqui
    return i


def encerrar_interesse(db: Session, i: InteresseCarreira, versao: int | None, motivo: str) -> InteresseCarreira:
    conferir_versao(i, versao)
    if i.status == "ENCERRADO":
        raise RegraNegocio("Já encerrado")
    i.status, i.parecer = "ENCERRADO", ((i.parecer or "") + f"\nEncerrado: {texto(motivo, 'Motivo', 10)}").strip()
    db.flush()
    return i


# ---- onboarding --------------------------------------------------------------------------------

def salvar_modelo(db: Session, coligada_id: int, dados, m: ModeloOnboarding | None = None) -> ModeloOnboarding:
    if not dados.itens:
        raise RegraNegocio("O modelo precisa de itens")
    if not any(i.critico for i in dados.itens):
        raise RegraNegocio("Marque ao menos um item crítico (ex.: ASO admissional, acesso aos sistemas)")
    for i in dados.itens:
        if i.area not in AREAS_ONBOARDING:
            raise RegraNegocio("Área do item inválida")
        if i.prazo_dias < 0:
            raise RegraNegocio("Prazo em dias a partir do início (0 ou mais)")
        texto(i.descricao, "Descrição do item", 5)
    if m is None:
        m = ModeloOnboarding(coligada_id=coligada_id)
        db.add(m)
    m.nome, m.cargo_id, m.ativo = dados.nome.strip(), dados.cargo_id, dados.ativo
    m.itens = [i.model_dump() for i in dados.itens]
    db.flush()
    return m


def iniciar_onboarding(db: Session, ctx, dados) -> Onboarding:
    f = _funcionario(db, dados.funcionario_id, ctx.filiais_ids)
    m = db.get(ModeloOnboarding, dados.modelo_id)
    if m is None or m.coligada_id != ctx.coligada.id or not m.ativo:
        raise RegraNegocio("Modelo de onboarding inválido ou inativo")
    if db.scalar(select(Onboarding.id).where(Onboarding.funcionario_id == f.id, Onboarding.status == "EM_ANDAMENTO")):
        raise RegraNegocio("Já há onboarding em andamento para este funcionário")
    if dados.inicio < f.data_admissao:
        raise RegraNegocio("Onboarding não começa antes da admissão")
    o = Onboarding(coligada_id=ctx.coligada.id, funcionario_id=f.id, modelo_id=m.id, padrinho_id=dados.padrinho_id,
                   inicio=dados.inicio, status="EM_ANDAMENTO")
    for i in m.itens:
        o.itens.append(ItemOnboarding(descricao=i["descricao"], area=i["area"], prazo=dados.inicio + timedelta(days=i["prazo_dias"]),
                                      critico=i["critico"], exige_evidencia=i["exige_evidencia"], status="PENDENTE"))
    db.add(o)
    db.flush()
    return o


def _item(o: Onboarding, item_id: int) -> ItemOnboarding:
    i = next((x for x in o.itens if x.id == item_id), None)
    if i is None:
        raise HTTPException(404, "Item não pertence a este onboarding")
    return i


def _aberto(o: Onboarding, versao: int | None) -> None:
    conferir_versao(o, versao)
    if o.status != "EM_ANDAMENTO":
        raise RegraNegocio("Onboarding encerrado")


def designar(db: Session, o: Onboarding, item_id: int, responsavel_id: int, versao: int | None) -> ItemOnboarding:
    _aberto(o, versao)
    u = db.get(Usuario, responsavel_id)
    if u is None or not u.ativo:
        raise RegraNegocio("Responsável deve ser usuário ativo")
    i = _item(o, item_id)
    i.responsavel_id = responsavel_id
    flag_modified(o, "status")
    db.flush()
    return i


def concluir_item(db: Session, ctx, o: Onboarding, item_id: int, evidencia: str | None, versao: int | None) -> ItemOnboarding:
    _aberto(o, versao)
    i = _item(o, item_id)
    if i.status != "PENDENTE":
        raise RegraNegocio("Item já encerrado")
    if i.responsavel_id and i.responsavel_id != ctx.usuario.id and not ctx.pode("RH_ONBOARDING", "concluir"):
        raise HTTPException(403, "Só o responsável pelo item ou o RH")
    if i.exige_evidencia and len((evidencia or "").strip()) < 10:
        raise RegraNegocio("Este item exige evidência (10+ caracteres)")
    i.status, i.evidencia, i.concluido_em, i.concluido_por_id = "CONCLUIDO", (evidencia or None), agora(), ctx.usuario.id
    flag_modified(o, "status")
    db.flush()
    return i


def dispensar_item(db: Session, ctx, o: Onboarding, item_id: int, motivo: str, versao: int | None) -> ItemOnboarding:
    _aberto(o, versao)
    i = _item(o, item_id)
    if i.critico:
        raise RegraNegocio("Item crítico não pode ser dispensado")
    if i.status != "PENDENTE":
        raise RegraNegocio("Item já encerrado")
    i.status, i.evidencia, i.concluido_em, i.concluido_por_id = "DISPENSADO", texto(motivo, "Motivo", 10), agora(), ctx.usuario.id
    flag_modified(o, "status")
    db.flush()
    return i


def concluir_onboarding(db: Session, o: Onboarding, versao: int | None) -> Onboarding:
    _aberto(o, versao)
    faltam = [i.descricao for i in o.itens if i.critico and i.status != "CONCLUIDO"]
    if faltam:
        raise RegraNegocio(f"Itens críticos pendentes: {'; '.join(faltam)}")
    pendentes = [i.descricao for i in o.itens if i.status == "PENDENTE"]
    if pendentes:
        raise RegraNegocio(f"Conclua ou dispense os itens pendentes: {'; '.join(pendentes)}")
    o.status, o.concluido_em = "CONCLUIDO", agora()
    db.flush()
    return o


def avaliar_onboarding(db: Session, ctx, o: Onboarding, nota: int, comentario: str | None) -> Onboarding:
    if usuario_do_funcionario(db, o.funcionario_id) != ctx.usuario.id:
        raise HTTPException(403, "Só o próprio colaborador avalia o onboarding")
    if o.status != "CONCLUIDO":
        raise RegraNegocio("Avalie depois de concluído")
    if not 1 <= nota <= 5:
        raise RegraNegocio("Nota de 1 a 5")
    o.avaliacao_nota, o.avaliacao_comentario = nota, comentario
    db.flush()
    return o


def cancelar_onboarding(db: Session, o: Onboarding, versao: int | None, motivo: str) -> Onboarding:
    _aberto(o, versao)
    o.status, o.motivo = "CANCELADO", texto(motivo, "Motivo", 10)
    db.flush()
    return o


# ---- ciclo de desempenho -----------------------------------------------------------------------

def _validar_criterios(db: Session, coligada_id: int, criterios: list) -> None:
    if not criterios:
        raise RegraNegocio("Informe os critérios do ciclo")
    if sum(Decimal(str(c.peso)) for c in criterios) != 100:
        raise RegraNegocio("A soma dos pesos dos critérios deve ser 100")
    codigos = [c.codigo.strip().upper() for c in criterios]
    if len(set(codigos)) != len(codigos):
        raise RegraNegocio("Código de critério repetido")
    for c in criterios:
        if c.competencia_id:
            comp = db.get(Competencia, c.competencia_id)
            if comp is None or comp.coligada_id != coligada_id:
                raise RegraNegocio("Competência do critério inválida")


def criar_ciclo(db: Session, coligada_id: int, dados) -> CicloDesempenho:
    codigo = dados.codigo.strip().upper()
    if db.scalar(select(CicloDesempenho.id).where(CicloDesempenho.coligada_id == coligada_id, CicloDesempenho.codigo == codigo)):
        raise RegraNegocio(f"Já existe o ciclo {codigo}")
    if dados.fim <= dados.inicio:
        raise RegraNegocio("Fim do ciclo deve ser posterior ao início")
    _validar_criterios(db, coligada_id, dados.criterios)
    c = CicloDesempenho(coligada_id=coligada_id, codigo=codigo, nome=dados.nome.strip(), inicio=dados.inicio, fim=dados.fim,
                        criterios=[{**x.model_dump(), "codigo": x.codigo.strip().upper()} for x in dados.criterios],
                        versao_criterios=1, status="PLANEJADO")
    db.add(c)
    db.flush()
    return c


def alterar_criterios(db: Session, c: CicloDesempenho, dados) -> CicloDesempenho:
    conferir_versao(c, dados.versao)
    if c.status != "PLANEJADO":
        raise RegraNegocio("Critérios congelam quando o ciclo abre")
    _validar_criterios(db, c.coligada_id, dados.criterios)
    c.criterios = [{**x.model_dump(), "codigo": x.codigo.strip().upper()} for x in dados.criterios]
    c.versao_criterios += 1
    db.flush()
    return c


def adicionar_participantes(db: Session, ctx, c: CicloDesempenho, participantes: list) -> list[ParticipacaoDesempenho]:
    if c.status == "ENCERRADO":
        raise RegraNegocio("Ciclo encerrado")
    novas = []
    for p in participantes:
        f = _funcionario(db, p.funcionario_id, ctx.filiais_ids)
        g = db.get(Usuario, p.gestor_id)
        if g is None or not g.ativo:
            raise RegraNegocio("Gestor deve ser usuário ativo")
        if usuario_do_funcionario(db, f.id) == g.id:
            raise RegraNegocio("O colaborador não é gestor de si mesmo")
        if db.scalar(select(ParticipacaoDesempenho.id).where(ParticipacaoDesempenho.ciclo_id == c.id,
                                                             ParticipacaoDesempenho.funcionario_id == f.id)):
            raise RegraNegocio(f"{f.nome} já participa do ciclo")
        x = ParticipacaoDesempenho(ciclo_id=c.id, funcionario_id=f.id, gestor_id=g.id, status="AUTOAVALIACAO",
                                   autoavaliacao=[], avaliacao_gestor=[])
        db.add(x)
        novas.append(x)
    db.flush()
    return novas


def abrir_ciclo(db: Session, c: CicloDesempenho, versao: int | None) -> CicloDesempenho:
    conferir_versao(c, versao)
    if c.status != "PLANEJADO":
        raise RegraNegocio("Só se abre ciclo planejado")
    if not db.scalar(select(func.count()).select_from(ParticipacaoDesempenho).where(ParticipacaoDesempenho.ciclo_id == c.id)):
        raise RegraNegocio("Inclua os participantes antes de abrir")
    c.status = "ABERTO"
    db.flush()
    return c


def participacao_visivel(db: Session, ctx, pid: int) -> tuple[ParticipacaoDesempenho, set[str]]:
    p = db.get(ParticipacaoDesempenho, pid)
    if p is None or db.get(CicloDesempenho, p.ciclo_id).coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Avaliação não encontrada")
    papeis = set()
    if ctx.usuario.admin or ctx.pode("RH_CICLO_DESEMPENHO", "ver_todos"):
        papeis.add("RH")
    if p.gestor_id == ctx.usuario.id:
        papeis.add("GESTOR")
    if usuario_do_funcionario(db, p.funcionario_id) == ctx.usuario.id:
        papeis.add("COLABORADOR")
    if not papeis:
        raise HTTPException(404, "Avaliação não encontrada")  # privada: áreas externas não veem
    return p, papeis


def _notas(c: CicloDesempenho, notas: list) -> list[dict]:
    codigos = {x["codigo"] for x in c.criterios}
    recebidos = {n.codigo.strip().upper(): n for n in notas}
    if set(recebidos) != codigos:
        raise RegraNegocio("Avalie todos os critérios do ciclo, sem critérios a mais")
    for n in notas:
        if not 1 <= n.nota <= 5:
            raise RegraNegocio("Notas de 1 a 5")
    return [{"codigo": k, "nota": v.nota, "comentario": v.comentario} for k, v in recebidos.items()]


def autoavaliar(db: Session, ctx, p: ParticipacaoDesempenho, papeis: set[str], dados) -> ParticipacaoDesempenho:
    conferir_versao(p, dados.versao)
    c = db.get(CicloDesempenho, p.ciclo_id)
    if c.status != "ABERTO":
        raise RegraNegocio("Ciclo não está aberto")
    if p.status != "AUTOAVALIACAO":
        raise RegraNegocio("Autoavaliação já registrada")
    if "COLABORADOR" not in papeis:
        raise HTTPException(403, "Só o próprio colaborador se autoavalia")
    p.autoavaliacao, p.autoavaliacao_em, p.status = _notas(c, dados.notas), agora(), "AVALIACAO_GESTOR"
    db.flush()
    return p


def dispensar_autoavaliacao(db: Session, ctx, p: ParticipacaoDesempenho, papeis: set[str], versao: int | None,
                            motivo: str) -> ParticipacaoDesempenho:
    conferir_versao(p, versao)
    if "RH" not in papeis:
        raise HTTPException(403, "Só o RH dispensa a autoavaliação")
    if p.status != "AUTOAVALIACAO":
        raise RegraNegocio("Autoavaliação já registrada")
    p.status, p.comentario_colaborador = "AVALIACAO_GESTOR", f"Autoavaliação dispensada: {texto(motivo, 'Motivo', 15)}"
    db.flush()
    return p


def avaliar_gestor(db: Session, ctx, p: ParticipacaoDesempenho, papeis: set[str], dados) -> ParticipacaoDesempenho:
    from app.modules.desenvolvimento.v10_calibracao import exigir_sem_impedimento
    exigir_sem_impedimento(p, ctx.usuario.id)
    conferir_versao(p, dados.versao)
    if "GESTOR" not in papeis:
        raise HTTPException(403, "Só o gestor designado avalia")
    if p.status != "AVALIACAO_GESTOR":
        raise RegraNegocio("A avaliação do gestor vem depois da autoavaliação")
    c = db.get(CicloDesempenho, p.ciclo_id)
    # claude-2 — V10 D2 (V10-PES-04): avaliador impedido (o próprio avaliado) não avalia
    if db.scalar(select(IdentidadeFuncionario.id).where(IdentidadeFuncionario.funcionario_id == p.funcionario_id,
                                                        IdentidadeFuncionario.usuario_id == ctx.usuario.id,
                                                        IdentidadeFuncionario.status == "VINCULADA")):
        raise RegraNegocio("Avaliador impedido: ninguém avalia a si mesmo; o RH deve designar outro gestor")
    notas = _notas(c, dados.notas)
    pesos = {x["codigo"]: Decimal(str(x["peso"])) for x in c.criterios}
    final = sum(Decimal(n["nota"]) * pesos[n["codigo"]] for n in notas) / 100
    # claude-2 — V10 D2 (V10-PES-04): ciclo com calibração passa pelo comitê antes da devolutiva
    p.avaliacao_gestor, p.avaliacao_em, p.status = notas, agora(), ("CALIBRACAO" if c.calibracao else "DEVOLUTIVA")
    p.nota_final = final.quantize(Decimal("0.01"), ROUND_HALF_UP)
    db.flush()
    return p


def devolutiva(db: Session, ctx, p: ParticipacaoDesempenho, papeis: set[str], dados) -> ParticipacaoDesempenho:
    conferir_versao(p, dados.versao)
    if "GESTOR" not in papeis:
        raise HTTPException(403, "Só o gestor registra a devolutiva")
    if p.status != "DEVOLUTIVA":
        raise RegraNegocio("Devolutiva depois da avaliação do gestor")
    p.devolutiva, p.devolutiva_em, p.status = texto(dados.texto, "Devolutiva", 30), agora(), "CONCLUIDA"
    db.flush()
    return p


def ciencia(db: Session, ctx, p: ParticipacaoDesempenho, papeis: set[str], comentario: str | None) -> ParticipacaoDesempenho:
    if "COLABORADOR" not in papeis:
        raise HTTPException(403, "Só o colaborador dá ciência")
    if p.status != "CONCLUIDA" or p.ciencia_em:
        raise RegraNegocio("Ciência só depois da devolutiva, uma vez")
    p.ciencia_em, p.comentario_colaborador = agora(), comentario or p.comentario_colaborador
    db.flush()
    return p


def encerrar_ciclo(db: Session, c: CicloDesempenho, versao: int | None) -> CicloDesempenho:
    conferir_versao(c, versao)
    if c.status != "ABERTO":
        raise RegraNegocio("Só se encerra ciclo aberto")
    abertos = db.scalar(select(func.count()).select_from(ParticipacaoDesempenho).where(
        ParticipacaoDesempenho.ciclo_id == c.id, ParticipacaoDesempenho.status.not_in(("CONCLUIDA", "CANCELADA"))))
    if abertos:
        raise RegraNegocio(f"{abertos} avaliação(ões) sem devolutiva: conclua ou cancele antes")
    c.status = "ENCERRADO"
    db.flush()
    return c


def cancelar_participacao(db: Session, p: ParticipacaoDesempenho, papeis: set[str], versao: int | None,
                          motivo: str) -> ParticipacaoDesempenho:
    conferir_versao(p, versao)
    if "RH" not in papeis:
        raise HTTPException(403, "Só o RH cancela a participação")
    if p.status in ("CONCLUIDA", "CANCELADA"):
        raise RegraNegocio("Participação encerrada")
    p.status, p.comentario_colaborador = "CANCELADA", f"Cancelada: {texto(motivo, 'Motivo', 10)}"
    db.flush()
    return p


# ---- Pessoas 360: vínculos e papéis ------------------------------------------------------------

def salvar_vinculo(db: Session, ctx, f: Funcionario, dados) -> VinculoFuncionario:
    if dados.filial_id not in [x.id for x in ctx.filiais_permitidas]:
        raise RegraNegocio("Filial fora do seu escopo")
    if dados.fim and dados.fim < dados.inicio:
        raise RegraNegocio("Fim do vínculo anterior ao início")
    if dados.tipo not in ("PRINCIPAL", "SECUNDARIO", "CESSAO", "EXPATRIACAO"):
        raise RegraNegocio("Tipo de vínculo inválido")
    if dados.tipo == "PRINCIPAL":
        from app.modules.folha.rh_comum import sobrepoe
        for v in db.scalars(select(VinculoFuncionario).where(VinculoFuncionario.funcionario_id == f.id,
                                                             VinculoFuncionario.tipo == "PRINCIPAL")):
            if sobrepoe(v.inicio, v.fim, dados.inicio, dados.fim):
                raise RegraNegocio("Já há vínculo principal no período")
    v = VinculoFuncionario(funcionario_id=f.id, filial_id=dados.filial_id, tipo=dados.tipo, inicio=dados.inicio,
                           fim=dados.fim, observacao=dados.observacao)
    db.add(v)
    db.flush()
    return v


def salvar_papel(db: Session, f: Funcionario, dados) -> PapelFuncionario:
    if dados.fim and dados.fim < dados.inicio:
        raise RegraNegocio("Fim do papel anterior ao início")
    p = PapelFuncionario(funcionario_id=f.id, papel=texto(dados.papel, "Papel", 3), inicio=dados.inicio, fim=dados.fim,
                         publicavel=dados.publicavel)
    db.add(p)
    db.flush()
    return p


def encerrar_registro(db: Session, obj, fim: date) -> None:
    if fim < obj.inicio:
        raise RegraNegocio("Fim anterior ao início")
    obj.fim = fim
    db.flush()


# ---- vagas -------------------------------------------------------------------------------------

def salvar_competencias_vaga(db: Session, ctx, requisicao, itens: list) -> list[CompetenciaVaga]:
    if requisicao.status in ("CANCELADA", "REPROVADA", "PREENCHIDA"):
        raise RegraNegocio("Vaga encerrada não muda o perfil")
    vistos = set()
    for it in itens:
        _competencia_nivel(db, ctx.coligada.id, it.competencia_id, it.nivel_minimo)
        if it.competencia_id in vistos:
            raise RegraNegocio("Competência repetida no perfil da vaga")
        vistos.add(it.competencia_id)
    for antigo in db.scalars(select(CompetenciaVaga).where(CompetenciaVaga.requisicao_id == requisicao.id)):
        db.delete(antigo)
    db.flush()
    for it in itens:
        db.add(CompetenciaVaga(requisicao_id=requisicao.id, **it.model_dump()))
    db.flush()
    return list(db.scalars(select(CompetenciaVaga).where(CompetenciaVaga.requisicao_id == requisicao.id)))


def registrar_base_legal(db: Session, ctx, candidatura, dados) -> BaseLegalCandidato:
    if dados.base_legal not in ("CONSENTIMENTO", "PROCEDIMENTO_PRECONTRATUAL", "LEGITIMO_INTERESSE"):
        raise RegraNegocio("Base legal inválida")
    if dados.banco_talentos and dados.base_legal != "CONSENTIMENTO":
        raise RegraNegocio("Banco de talentos exige consentimento do candidato")
    if dados.retencao_ate <= date.today():
        raise RegraNegocio("Retenção deve terminar no futuro")
    if dados.retencao_ate > date.today() + timedelta(days=730):
        raise RegraNegocio("Retenção máxima de 24 meses para dados de candidatos")
    b = db.scalar(select(BaseLegalCandidato).where(BaseLegalCandidato.candidatura_id == candidatura.id))
    if b is None:
        b = BaseLegalCandidato(candidatura_id=candidatura.id)
        db.add(b)
    b.base_legal, b.finalidade, b.banco_talentos = dados.base_legal, texto(dados.finalidade, "Finalidade", 10), dados.banco_talentos
    b.retencao_ate, b.registrado_em, b.registrado_por_id = dados.retencao_ate, agora(), ctx.usuario.id
    db.flush()
    return b
