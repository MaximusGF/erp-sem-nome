"""Processos de movimentação e desligamento. A transação pertence à rota."""
from datetime import date
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.core.models import Filial, Usuario
from app.modules.folha.models import (Cargo, Departamento, Folha, Funcionario,
    IdentidadeFuncionario, MovimentacaoFuncionario)
from app.modules.seguranca.models import Sessao, UsuarioAcesso, UsuarioFilial
from app.security import agora

CAMPOS_CONTRATUAIS = ("filial_id", "cargo_id", "departamento_id", "salario", "tipo_salario",
                      "horas_mensais", "tipo_contrato", "data_fim_experiencia")


def snapshot(f: Funcionario) -> dict:
    return {k: str(getattr(f, k)) if isinstance(getattr(f, k), (Decimal, date)) else getattr(f, k)
            for k in CAMPOS_CONTRATUAIS}


def funcionario(db: Session, id: int, ctx) -> Funcionario:
    f = db.scalar(select(Funcionario).where(Funcionario.id == id).with_for_update())
    if f is None or f.filial_id != ctx.exigir_filial().id:
        raise HTTPException(404, "Funcionário não encontrado nesta filial")
    return f


def movimento(db: Session, id: int, ctx) -> MovimentacaoFuncionario:
    m = db.scalar(select(MovimentacaoFuncionario).where(MovimentacaoFuncionario.id == id).with_for_update())
    if m is None or ctx.exigir_filial().id not in (m.filial_origem_id, m.novo["filial_id"]):
        raise HTTPException(404, "Movimentação não encontrada nesta filial")
    return m


def validar_destino(db: Session, f: Funcionario, dados, ctx) -> dict:
    if f.situacao != "ATIVO":
        raise RegraNegocio("Funcionário desligado não pode ser movimentado")
    if dados.vigencia < f.data_admissao:
        raise RegraNegocio("Vigência anterior à admissão")
    if dados.vigencia.day != 1:
        raise RegraNegocio("Neste processo a vigência deve iniciar no primeiro dia do mês; rateio intramês ainda não disponível")
    filial = db.get(Filial, dados.filial_destino_id)
    if filial is None or not filial.ativa or filial.coligada_id != ctx.coligada.id:
        raise RegraNegocio("Destino deve ser filial ativa da mesma empresa")
    if filial.id not in [x.id for x in ctx.filiais_permitidas]:
        raise HTTPException(403, "Sem acesso à filial de destino")
    cargo = db.get(Cargo, dados.cargo_id)
    if cargo is None or db.get(Departamento, dados.departamento_id) is None:
        raise RegraNegocio("Cargo ou departamento inválido")
    if dados.salario < f.salario:
        raise RegraNegocio("Redução salarial exige processo específico com fundamento e autorização")
    if dados.salario * (f.horas_mensais if f.tipo_salario == "HORISTA" else 1) < cargo.piso_salarial:
        raise RegraNegocio("Salário abaixo do piso do cargo de destino")
    from app.modules.folha import pessoas
    salario_mensal = dados.salario * (f.horas_mensais if f.tipo_salario == "HORISTA" else 1)
    pessoas.validar_faixa(db, cargo, f.nivel_salarial if cargo.id == f.cargo_id else None, salario_mensal,
                          dados.vigencia)
    pessoas.validar_sindicato(db, f.sindicato_id, salario_mensal, f.horas_mensais)
    novo = {**snapshot(f), "filial_id": filial.id, "cargo_id": cargo.id,
            "departamento_id": dados.departamento_id, "salario": str(dados.salario)}
    if novo == snapshot(f):
        raise RegraNegocio("A movimentação precisa alterar salário, cargo, departamento ou filial")
    if dados.tipo == "TRANSFERENCIA" and (novo["filial_id"], novo["departamento_id"]) == (f.filial_id, f.departamento_id):
        raise RegraNegocio("Transferência exige nova filial ou departamento")
    if dados.tipo == "SALARIO" and any(novo[k] != snapshot(f)[k] for k in ("filial_id", "cargo_id", "departamento_id")):
        raise RegraNegocio("Alteração salarial não deve mudar cargo ou lotação")
    ultima = db.scalar(select(MovimentacaoFuncionario).where(
        MovimentacaoFuncionario.funcionario_id == f.id, MovimentacaoFuncionario.status == "APLICADA")
        .order_by(MovimentacaoFuncionario.vigencia.desc()).limit(1))
    if ultima and dados.vigencia <= ultima.vigencia:
        raise RegraNegocio("Vigência deve ser posterior à última movimentação aplicada")
    return novo


def salvar_movimento(db: Session, dados, ctx, m=None):
    f = funcionario(db, dados.funcionario_id, ctx)
    if m and (m.status != "RASCUNHO" or m.funcionario_id != f.id):
        raise RegraNegocio("Só é possível alterar rascunho do mesmo funcionário")
    pendente = db.scalar(select(MovimentacaoFuncionario).where(
        MovimentacaoFuncionario.funcionario_id == f.id,
        MovimentacaoFuncionario.status.in_(("RASCUNHO", "APROVADA")),
        MovimentacaoFuncionario.id != (m.id if m else 0)))
    if pendente:
        raise RegraNegocio("Funcionário já possui movimentação pendente")
    novo = validar_destino(db, f, dados, ctx)
    if m is None:
        m = MovimentacaoFuncionario(funcionario_id=f.id, filial_origem_id=f.filial_id,
                                    solicitante_id=ctx.usuario.id, status="RASCUNHO")
        db.add(m)
    m.tipo, m.vigencia, m.motivo = dados.tipo, dados.vigencia, dados.motivo.strip()
    m.anterior, m.novo = snapshot(f), novo
    db.flush()
    return m


def aprovar_movimento(db: Session, m, ctx):
    if m.status != "RASCUNHO":
        raise RegraNegocio("Somente rascunho pode ser aprovado")
    if m.solicitante_id == ctx.usuario.id:
        raise RegraNegocio("O aprovador deve ser diferente do solicitante")
    f = funcionario(db, m.funcionario_id, ctx)
    if f.situacao != "ATIVO" or snapshot(f) != m.anterior:
        raise RegraNegocio("Cadastro mudou desde a solicitação; revise o rascunho")
    m.status, m.aprovador_id, m.aprovado_em = "APROVADA", ctx.usuario.id, agora()
    db.flush()
    return m


def aplicar_movimento(db: Session, m, ctx):
    from app.modules.folha import service
    if m.status != "APROVADA":
        raise RegraNegocio("A movimentação deve estar aprovada")
    if m.vigencia > date.today():
        raise RegraNegocio("A vigência ainda não começou")
    f = funcionario(db, m.funcionario_id, ctx)
    if f.situacao != "ATIVO" or snapshot(f) != m.anterior:
        raise RegraNegocio("Cadastro mudou desde a aprovação; cancele e solicite nova movimentação")
    destino = db.get(Filial, m.novo["filial_id"])
    if not destino or not destino.ativa or destino.id not in [x.id for x in ctx.filiais_permitidas]:
        raise RegraNegocio("Filial de destino indisponível para este executor")
    if db.scalar(select(Funcionario.id).where(Funcionario.filial_id == destino.id,
            Funcionario.matricula == f.matricula, Funcionario.id != f.id)):
        raise RegraNegocio("Matrícula já utilizada na filial de destino")
    afetadas = list(db.scalars(select(Folha).where(
        Folha.filial_id.in_((f.filial_id, destino.id)),
        Folha.ano * 100 + Folha.mes >= m.vigencia.year * 100 + m.vigencia.month)))
    if any(x.status == "FECHADA" for x in afetadas):
        raise RegraNegocio("Existe folha fechada afetada; faça a reabertura controlada antes da movimentação")
    for campo in ("filial_id", "cargo_id", "departamento_id"):
        setattr(f, campo, m.novo[campo])
    f.salario = Decimal(m.novo["salario"])
    f.cargo = db.get(Cargo, f.cargo_id)
    f.departamento = db.get(Departamento, f.departamento_id)
    service.validar_funcionario(db, f)
    m.status, m.aplicado_por_id, m.aplicado_em = "APLICADA", ctx.usuario.id, agora()
    db.flush()
    from app.modules.folha import esocial
    esocial.alteracao_contratual(db, f, m.vigencia, m.id)
    from app.modules.folha import v10_pessoas  # claude-2 — V10 D2 (AUT-079): acesso do novo cargo vira solicitação
    v10_pessoas.ajustar_acesso_por_movimentacao(db, ctx, f, m)
    # Qualquer folha aberta afetada é recalculada dentro da mesma transação.
    for folha in sorted(afetadas, key=lambda x: (x.ano, x.mes, x.tipo)):
        service.calcular_folha(db, db.get(Filial, folha.filial_id), folha.ano, folha.mes,
                              folha.tipo, folha.data_pagamento)
    return m


def funcionario_na_competencia(db: Session, f: Funcionario, referencia: date) -> Funcionario:
    movimentos = list(db.scalars(select(MovimentacaoFuncionario).where(
        MovimentacaoFuncionario.funcionario_id == f.id, MovimentacaoFuncionario.status == "APLICADA")
        .order_by(MovimentacaoFuncionario.vigencia)))
    if not movimentos:
        return f
    estado = movimentos[0].anterior
    for m in movimentos:
        if m.vigencia <= referencia:
            estado = m.novo
    # Instância transitória: usa as regras salariais existentes, sem modificar o cadastro atual.
    campos = {c.key: getattr(f, c.key) for c in Funcionario.__table__.columns}
    campos.update(estado)
    campos["salario"] = Decimal(estado["salario"])
    if isinstance(campos["data_fim_experiencia"], str):
        campos["data_fim_experiencia"] = date.fromisoformat(campos["data_fim_experiencia"])
    copia = Funcionario(**campos)
    copia.cargo, copia.departamento = db.get(Cargo, copia.cargo_id), db.get(Departamento, copia.departamento_id)
    return copia


def vincular_identidade(db: Session, dados, ctx):
    ctx.exigir("SEG_USUARIOS", "alterar")
    f = funcionario(db, dados.funcionario_id, ctx)
    user = db.get(Usuario, dados.usuario_id)
    if f.situacao != "ATIVO" or user is None or not user.ativo:
        raise RegraNegocio("Funcionário e usuário precisam estar ativos")
    if user.admin or user.id == ctx.usuario.id:
        raise RegraNegocio("Vínculo automático não aceita administrador nem o próprio executor")
    acessos = list(db.scalars(select(UsuarioAcesso).where(UsuarioAcesso.usuario_id == user.id)))
    if not acessos or any(a.coligada_id != ctx.coligada.id for a in acessos):
        raise RegraNegocio("O usuário deve ter acesso somente à empresa do funcionário")
    if db.scalar(select(IdentidadeFuncionario.id).where(
            (IdentidadeFuncionario.funcionario_id == f.id) | (IdentidadeFuncionario.usuario_id == user.id))):
        raise RegraNegocio("Funcionário ou usuário já possui vínculo, inclusive histórico revogado")
    v = IdentidadeFuncionario(funcionario_id=f.id, usuario_id=user.id, vinculado_por_id=ctx.usuario.id,
                              motivo=dados.motivo.strip(), status="VINCULADA")
    db.add(v)
    db.flush()
    return v


def revogar_identidade(db: Session, funcionario_id: int, usuario_id: int, motivo: str):
    v = db.scalar(select(IdentidadeFuncionario).where(
        IdentidadeFuncionario.funcionario_id == funcionario_id).with_for_update())
    if not v or v.status == "REVOGADA":
        return v
    user = db.get(Usuario, v.usuario_id)
    if user.admin:
        raise RegraNegocio("Conta vinculada tornou-se administradora; regularize o vínculo antes do desligamento")
    acessos = list(db.scalars(select(UsuarioAcesso).where(UsuarioAcesso.usuario_id == user.id)))
    v.acessos_revogados = [{"coligada_id": a.coligada_id, "sistema": a.sistema,
                           "perfil_id": a.perfil_id, "supervisor": a.supervisor} for a in acessos]
    for acesso in acessos:
        db.delete(acesso)
    db.execute(UsuarioFilial.__table__.delete().where(UsuarioFilial.usuario_id == user.id))
    sessoes = list(db.scalars(select(Sessao).where(Sessao.usuario_id == user.id, Sessao.revogada.is_(False))))
    for sessao in sessoes:
        sessao.revogada = True
    user.ativo = False
    v.status, v.revogado_em, v.revogado_por_id = "REVOGADA", agora(), usuario_id
    v.motivo_revogacao, v.sessoes_revogadas = motivo, len(sessoes)
    db.flush()
    return v
