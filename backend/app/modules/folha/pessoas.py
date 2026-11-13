"""Posições, requisição de vaga, recrutamento, admissão e remuneração. Sem commit (a rota confirma)."""
import secrets
from datetime import date, datetime
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import ZERO, RegraNegocio, cpf_valido, pis_valido, so_digitos
from app.modules.core.models import Filial, Usuario
from app.modules.core.service import proximo_numero, proximo_numero_coligada
from app.modules.folha import esocial
from app.modules.folha.models import Cargo, Departamento, Funcionario, IdentidadeFuncionario
from app.modules.folha.rh_comum import idade_em, motivo_valido
from app.modules.folha.rh_models import (
    Admissao, Candidatura, DocumentoAdmissao, Entrevista, EscalaFuncionario, Escala, EtapaVaga, FaixaSalarial,
    QuadroLotacao, RequisicaoVaga, Sindicato,
)

PROCESSO_VAGA = "RH_VAGA"
ETAPAS_SELECAO = ("TRIAGEM", "ENTREVISTA_RH", "ENTREVISTA_GESTOR", "TESTE_TECNICO", "PROPOSTA")
DOCS_OBRIGATORIOS = ("DOCUMENTO_IDENTIDADE", "CTPS", "ASO", "COMPROVANTE_RESIDENCIA")
NOTA_MINIMA_ENTREVISTA = Decimal(6)


# ---- remuneração: faixas e sindicato ----------------------------------------------------

def faixas_vigentes(db: Session, cargo_id: int, data: date) -> list[FaixaSalarial]:
    vig = db.scalar(select(func.max(FaixaSalarial.vigencia)).where(FaixaSalarial.cargo_id == cargo_id,
                                                                   FaixaSalarial.vigencia <= data))
    if vig is None:
        return []
    return list(db.scalars(select(FaixaSalarial).where(FaixaSalarial.cargo_id == cargo_id,
                                                       FaixaSalarial.vigencia == vig)
                           .order_by(FaixaSalarial.salario_minimo)))


def validar_faixa(db: Session, cargo: Cargo, nivel: str | None, salario_mensal: Decimal, data: date) -> None:
    """Salário dentro da faixa do cargo (do nível informado ou do conjunto das faixas) vigente na data."""
    faixas = faixas_vigentes(db, cargo.id, data)
    if not faixas:
        return
    if nivel:
        faixa = next((x for x in faixas if x.nivel == nivel), None)
        if faixa is None:
            raise RegraNegocio(f"Nível {nivel} não existe na tabela salarial do cargo {cargo.descricao}")
        minimo, maximo = faixa.salario_minimo, faixa.salario_maximo
    else:
        minimo, maximo = min(x.salario_minimo for x in faixas), max(x.salario_maximo for x in faixas)
    if not minimo <= salario_mensal <= maximo:
        raise RegraNegocio(f"Salário {salario_mensal:.2f} fora da faixa do cargo {cargo.descricao}"
                           f"{' nível ' + nivel if nivel else ''} ({minimo:.2f} a {maximo:.2f})")


def validar_sindicato(db: Session, sindicato_id: int | None, salario_mensal: Decimal, horas_mensais: int) -> None:
    if not sindicato_id:
        return
    s = db.get(Sindicato, sindicato_id)
    if s is None or not s.ativo:
        raise RegraNegocio("Sindicato inválido ou inativo")
    piso = s.piso_salarial * horas_mensais / 220
    if salario_mensal < piso:
        raise RegraNegocio(f"Salário abaixo do piso da convenção coletiva ({piso:.2f} — {s.nome})")


def validar_faixas_cargo(faixas: list) -> None:
    vistos = set()
    for x in faixas:
        if x.salario_maximo < x.salario_minimo:
            raise RegraNegocio(f"Nível {x.nivel}: salário máximo menor que o mínimo")
        chave = (x.nivel, x.vigencia)
        if chave in vistos:
            raise RegraNegocio(f"Nível {x.nivel} repetido na vigência {x.vigencia:%d/%m/%Y}")
        vistos.add(chave)


# ---- quadro de lotação ---------------------------------------------------------------------

def ocupacao(db: Session, filial_id: int, departamento_id: int, cargo_id: int, ignorar_vaga: int | None = None) -> dict:
    quadro = db.scalar(select(QuadroLotacao).where(QuadroLotacao.filial_id == filial_id,
                                                   QuadroLotacao.departamento_id == departamento_id,
                                                   QuadroLotacao.cargo_id == cargo_id))
    ocupados = db.scalar(select(func.count()).select_from(Funcionario).where(
        Funcionario.filial_id == filial_id, Funcionario.departamento_id == departamento_id,
        Funcionario.cargo_id == cargo_id, Funcionario.situacao == "ATIVO")) or 0
    abertas = sum((v.quantidade_vagas - v.preenchidas) for v in db.scalars(select(RequisicaoVaga).where(
        RequisicaoVaga.filial_id == filial_id, RequisicaoVaga.departamento_id == departamento_id,
        RequisicaoVaga.cargo_id == cargo_id, RequisicaoVaga.status.in_(("EM_APROVACAO", "APROVADA")),
        RequisicaoVaga.id != (ignorar_vaga or 0))))
    previsto = quadro.quantidade_prevista if quadro else None
    return {"previsto": previsto, "ocupados": ocupados, "vagas_abertas": abertas,
            "disponivel": None if previsto is None else previsto - ocupados - abertas}


# ---- requisição de vaga ----------------------------------------------------------------------

def salvar_vaga(db: Session, ctx, dados, vaga: RequisicaoVaga | None = None) -> RequisicaoVaga:
    filial = ctx.exigir_filial()
    if vaga is not None and vaga.status != "RASCUNHO":
        raise RegraNegocio("Só é possível alterar requisição em rascunho")
    cargo = db.get(Cargo, dados.cargo_id)
    if cargo is None or db.get(Departamento, dados.departamento_id) is None:
        raise RegraNegocio("Cargo ou departamento inválido")
    if dados.salario_maximo < dados.salario_minimo:
        raise RegraNegocio("Faixa salarial: máximo menor que o mínimo")
    if dados.salario_minimo < cargo.piso_salarial:
        raise RegraNegocio(f"Faixa abaixo do piso do cargo ({cargo.piso_salarial:.2f})")
    faixas = faixas_vigentes(db, cargo.id, date.today())
    if faixas and (dados.salario_minimo < min(x.salario_minimo for x in faixas)
                   or dados.salario_maximo > max(x.salario_maximo for x in faixas)):
        raise RegraNegocio("Faixa da vaga fora da tabela salarial do cargo")
    if dados.motivo != "SUBSTITUICAO":
        oc = ocupacao(db, filial.id, dados.departamento_id, dados.cargo_id, vaga.id if vaga else None)
        if oc["disponivel"] is not None and dados.quantidade_vagas > oc["disponivel"]:
            raise RegraNegocio(f"Quantidade excede as posições livres do quadro de lotação "
                               f"(previsto {oc['previsto']}, ocupados {oc['ocupados']}, "
                               f"em aberto {oc['vagas_abertas']})")
    if vaga is None:
        vaga = RequisicaoVaga(coligada_id=ctx.coligada.id, filial_id=filial.id, solicitante_id=ctx.usuario.id,
                              numero=proximo_numero(db, filial.id, "RH_VAGA"), status="RASCUNHO")
        db.add(vaga)
    for campo, valor in dados.model_dump().items():
        setattr(vaga, campo, valor)
    vaga.justificativa = motivo_valido(vaga.justificativa)
    db.flush()
    return vaga


def _processo_ativo(db: Session, codigo: str) -> bool:
    from app.modules.workflow.models import ProcessoWorkflow
    return bool(db.scalar(select(ProcessoWorkflow.id).where(ProcessoWorkflow.codigo == codigo,
                                                            ProcessoWorkflow.ativo).limit(1)))


def enviar_vaga(db: Session, ctx, vaga: RequisicaoVaga) -> RequisicaoVaga:
    if vaga.status != "RASCUNHO":
        raise RegraNegocio("Somente requisição em rascunho pode ser enviada para aprovação")
    vaga.etapas.clear()
    niveis = ["Gestor da área", "Recursos humanos"]
    if vaga.motivo != "SUBSTITUICAO":
        niveis.append("Diretoria (aumento de quadro)")
    for n, descricao in enumerate(niveis, start=1):
        vaga.etapas.append(EtapaVaga(nivel=n, descricao=descricao, status="PENDENTE"))
    vaga.status = "EM_APROVACAO"
    if _processo_ativo(db, PROCESSO_VAGA):
        from app.modules.workflow import service as wkf
        wkf.abrir(db, codigo_processo=PROCESSO_VAGA, coligada_id=vaga.coligada_id, filial_id=vaga.filial_id,
                  documento_tipo=PROCESSO_VAGA, documento_id=vaga.id, solicitante_id=ctx.usuario.id,
                  descricao=f"Requisição de vaga {vaga.numero}", documento_numero=str(vaga.numero),
                  valor=vaga.salario_maximo * vaga.quantidade_vagas, centro_custo_id=vaga.centro_custo_id)
    db.flush()
    return vaga


def decidir_vaga(db: Session, ctx, vaga: RequisicaoVaga, aprovar: bool, parecer: str | None) -> RequisicaoVaga:
    if vaga.status != "EM_APROVACAO":
        raise RegraNegocio("Requisição não está em aprovação")
    if ctx.usuario.id == vaga.solicitante_id:
        raise RegraNegocio("Quem solicitou a vaga não pode aprová-la")
    etapa = next((e for e in vaga.etapas if e.status == "PENDENTE"), None)
    if any(e.responsavel_id == ctx.usuario.id for e in vaga.etapas if e.status == "APROVADA"):
        raise RegraNegocio("O mesmo responsável não aprova dois níveis da requisição")
    if _processo_ativo(db, PROCESSO_VAGA):
        from app.modules.workflow import service as wkf
        if aprovar and not wkf.aprovado(db, PROCESSO_VAGA, vaga.id):
            raise RegraNegocio("Requisição ainda não aprovada nas alçadas do workflow")
    if not aprovar:
        if not parecer or len(parecer.strip()) < 10:
            raise RegraNegocio("Informe o parecer da reprovação (ao menos 10 caracteres)")
        etapa.status, etapa.responsavel_id, etapa.decidido_em, etapa.parecer = (
            "REPROVADA", ctx.usuario.id, datetime.now(), parecer.strip())
        vaga.status = "REPROVADA"
    else:
        etapa.status, etapa.responsavel_id, etapa.decidido_em, etapa.parecer = (
            "APROVADA", ctx.usuario.id, datetime.now(), (parecer or "").strip() or None)
        if all(e.status == "APROVADA" for e in vaga.etapas):
            vaga.status = "APROVADA"
    db.flush()
    return vaga


def cancelar_vaga(db: Session, ctx, vaga: RequisicaoVaga, motivo: str) -> RequisicaoVaga:
    if vaga.status in ("PREENCHIDA", "CANCELADA"):
        raise RegraNegocio(f"Requisição {vaga.status.lower()} não pode ser cancelada")
    if db.scalar(select(Admissao.id).where(Admissao.requisicao_id == vaga.id, Admissao.status == "RASCUNHO").limit(1)):
        raise RegraNegocio("Há admissão em andamento para esta vaga; conclua ou cancele-a antes")
    for c in db.scalars(select(Candidatura).where(Candidatura.requisicao_id == vaga.id,
                                                  Candidatura.resultado == "EM_ANDAMENTO")):
        c.resultado, c.motivo_resultado = "REPROVADO", "Vaga cancelada"
    vaga.status, vaga.motivo_cancelamento = "CANCELADA", motivo_valido(motivo, "Motivo")
    db.flush()
    return vaga


# ---- recrutamento e seleção ------------------------------------------------------------------

def _vaga_aberta(db: Session, requisicao_id: int, ctx) -> RequisicaoVaga:
    vaga = db.get(RequisicaoVaga, requisicao_id)
    if vaga is None or vaga.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Requisição de vaga não encontrada")
    if vaga.status != "APROVADA":
        raise RegraNegocio("A vaga precisa estar aprovada para receber candidatos")
    return vaga


def salvar_candidatura(db: Session, ctx, dados, c: Candidatura | None = None) -> Candidatura:
    vaga = _vaga_aberta(db, dados.requisicao_id, ctx)
    if c is not None and c.resultado != "EM_ANDAMENTO":
        raise RegraNegocio("Candidatura encerrada não pode ser alterada")
    cpf = so_digitos(dados.cpf)
    if not cpf_valido(cpf):
        raise RegraNegocio("CPF do candidato inválido")
    if dados.fonte != "INTERNO" and not (dados.curriculo or "").strip():
        raise RegraNegocio("Currículo obrigatório para candidato externo")
    duplicada = db.scalar(select(Candidatura.id).where(Candidatura.requisicao_id == vaga.id, Candidatura.cpf == cpf,
                                                       Candidatura.id != (c.id if c else 0)).limit(1))
    if duplicada:
        raise RegraNegocio("Candidato já inscrito nesta vaga")
    if c is None:
        c = Candidatura(filial_id=vaga.filial_id, etapa="TRIAGEM", data_etapa=date.today(), resultado="EM_ANDAMENTO")
        db.add(c)
    for campo, valor in dados.model_dump(exclude={"cpf"}).items():
        setattr(c, campo, valor)
    c.cpf = cpf
    db.flush()
    return c


def registrar_entrevista(db: Session, c: Candidatura, dados) -> Candidatura:
    if c.resultado != "EM_ANDAMENTO":
        raise RegraNegocio("Candidatura encerrada")
    if dados.data > date.today():
        raise RegraNegocio("Entrevista futura: registre após a realização")
    c.entrevistas.append(Entrevista(data=dados.data, entrevistador=dados.entrevistador.strip(), nota=dados.nota,
                                    parecer=motivo_valido(dados.parecer, "Parecer")))
    db.flush()
    return c


def avancar_etapa(db: Session, c: Candidatura, etapa: str, dados) -> Candidatura:
    if c.resultado != "EM_ANDAMENTO":
        raise RegraNegocio("Candidatura encerrada")
    vaga = db.get(RequisicaoVaga, c.requisicao_id)
    if vaga.status != "APROVADA":
        raise RegraNegocio("Vaga não está aberta")
    if ETAPAS_SELECAO.index(etapa) <= ETAPAS_SELECAO.index(c.etapa):
        raise RegraNegocio(f"Etapa {etapa} não é posterior à etapa atual ({c.etapa})")
    if etapa.startswith("ENTREVISTA") and not (dados.entrevistador or c.entrevistador):
        raise RegraNegocio("Informe o entrevistador da etapa")
    if c.etapa == "TESTE_TECNICO" and not (dados.avaliacao_tecnica or c.avaliacao_tecnica):
        raise RegraNegocio("Registre a avaliação técnica antes de avançar")
    if etapa == "PROPOSTA":
        if not c.entrevistas:
            raise RegraNegocio("Candidato sem entrevista registrada")
        media = sum((e.nota for e in c.entrevistas), ZERO) / len(c.entrevistas)
        if media < NOTA_MINIMA_ENTREVISTA:
            raise RegraNegocio(f"Média das entrevistas ({media:.2f}) abaixo da mínima ({NOTA_MINIMA_ENTREVISTA})")
        if dados.salario_proposto is None:
            raise RegraNegocio("Informe o salário proposto")
        if not vaga.salario_minimo <= dados.salario_proposto <= vaga.salario_maximo:
            raise RegraNegocio(f"Salário proposto fora da faixa da vaga ({vaga.salario_minimo:.2f} a "
                               f"{vaga.salario_maximo:.2f})")
        c.salario_proposto = dados.salario_proposto
    c.etapa, c.data_etapa = etapa, dados.data or date.today()
    c.entrevistador = dados.entrevistador or c.entrevistador
    c.avaliacao_tecnica = dados.avaliacao_tecnica or c.avaliacao_tecnica
    db.flush()
    return c


def encerrar_candidatura(db: Session, c: Candidatura, resultado: str, motivo: str) -> Candidatura:
    if c.resultado != "EM_ANDAMENTO":
        raise RegraNegocio("Candidatura já encerrada")
    c.resultado, c.motivo_resultado = resultado, motivo_valido(motivo, "Motivo")
    db.flush()
    return c


def contratar(db: Session, ctx, c: Candidatura, dados) -> Admissao:
    if c.resultado != "EM_ANDAMENTO" or c.etapa != "PROPOSTA":
        raise RegraNegocio("Só se contrata candidato na etapa de proposta")
    vaga = db.get(RequisicaoVaga, c.requisicao_id)
    em_andamento = db.scalar(select(func.count()).select_from(Admissao).where(
        Admissao.requisicao_id == vaga.id, Admissao.status == "RASCUNHO")) or 0
    if vaga.status != "APROVADA" or vaga.preenchidas + em_andamento >= vaga.quantidade_vagas:
        raise RegraNegocio("Vaga sem posição disponível")
    a = Admissao(filial_id=vaga.filial_id, numero=proximo_numero(db, vaga.filial_id, "RH_ADMISSAO"),
                 requisicao_id=vaga.id, candidatura_id=c.id, cpf=c.cpf, nome=c.nome,
                 data_nascimento=dados.data_nascimento, sexo=dados.sexo, pis=so_digitos(dados.pis),
                 matricula=dados.matricula, cargo_id=vaga.cargo_id, departamento_id=vaga.departamento_id,
                 salario=c.salario_proposto, regime_contrato=vaga.tipo_contratacao,
                 data_admissao=dados.data_admissao, data_fim_experiencia=dados.data_fim_experiencia,
                 email_acesso=c.email, responsavel_rh_id=ctx.usuario.id, status="RASCUNHO")
    db.add(a)
    db.flush()
    c.resultado, c.admissao_id, c.motivo_resultado = "APROVADO", a.id, "Proposta aceita; admissão aberta"
    db.flush()
    return a


# ---- admissão -----------------------------------------------------------------------------------

def salvar_admissao(db: Session, ctx, dados, a: Admissao | None = None) -> Admissao:
    filial = ctx.exigir_filial()
    if a is not None and a.status != "RASCUNHO":
        raise RegraNegocio("Só é possível alterar admissão em rascunho")
    existente = db.scalar(select(Funcionario).where(Funcionario.cpf == dados.cpf))
    if existente is not None:
        if existente.situacao == "ATIVO":
            raise RegraNegocio("CPF já pertence a um funcionário ativo")
        if existente.data_demissao and (dados.data_admissao - existente.data_demissao).days < 90:
            raise RegraNegocio("Readmissão em menos de 90 dias da rescisão presume fraude ao FGTS "
                               "(Portaria MTb 384/1992)")
        raise RegraNegocio("CPF já cadastrado como ex-funcionário; a readmissão reaproveita o cadastro existente")
    if db.scalar(select(Funcionario.id).where(Funcionario.filial_id == filial.id,
                                              Funcionario.matricula == dados.matricula)):
        raise RegraNegocio("Matrícula já utilizada nesta filial")
    outra = db.scalar(select(Admissao.id).where(Admissao.status == "RASCUNHO", Admissao.id != (a.id if a else 0),
                                                (Admissao.cpf == dados.cpf) |
                                                ((Admissao.filial_id == filial.id) &
                                                 (Admissao.matricula == dados.matricula))).limit(1))
    if outra:
        raise RegraNegocio("Já existe admissão em andamento com este CPF ou matrícula")
    if db.get(Cargo, dados.cargo_id) is None or db.get(Departamento, dados.departamento_id) is None:
        raise RegraNegocio("Cargo ou departamento inválido")
    if dados.escala_id and db.get(Escala, dados.escala_id) is None:
        raise RegraNegocio("Escala inválida")
    if a is None:
        a = Admissao(filial_id=filial.id, numero=proximo_numero(db, filial.id, "RH_ADMISSAO"), status="RASCUNHO",
                     responsavel_rh_id=ctx.usuario.id)
        db.add(a)
    for campo, valor in dados.model_dump(exclude={"documentos"}).items():
        setattr(a, campo, valor)
    a.documentos.clear()
    db.flush()
    for d in dados.documentos:
        a.documentos.append(DocumentoAdmissao(**d.model_dump()))
    db.flush()
    return a


def pendencias_admissao(a: Admissao) -> list[str]:
    docs = {d.tipo: d for d in a.documentos}
    exigidos = list(DOCS_OBRIGATORIOS)
    if a.sexo == "M" and 18 <= idade_em(a.data_nascimento, a.data_admissao) <= 45:
        exigidos.append("RESERVISTA")  # Lei 4.375/1964 art. 74
    pend = []
    for tipo in exigidos:
        d = docs.get(tipo)
        if d is None:
            pend.append(f"{tipo}: documento não anexado")
        elif not d.validado:
            pend.append(f"{tipo}: documento não validado")
    for d in a.documentos:
        if d.validade and d.validade < a.data_admissao:
            pend.append(f"{d.tipo}: vencido em {d.validade:%d/%m/%Y}")
    return pend


def _provisionar_acesso(db: Session, ctx, a: Admissao, f: Funcionario) -> tuple[Usuario, str] | None:
    """Admissão → acesso: conta inicial com perfil do sistema, restrita à filial e com troca de senha."""
    if not a.email_acesso or not a.perfil_acesso_id:
        return None
    ctx.exigir("SEG_USUARIOS", "alterar")
    from app.modules.seguranca import service as seg
    from app.modules.seguranca.models import Perfil, UsuarioAcesso, UsuarioFilial
    email = a.email_acesso.strip().lower()
    if db.scalar(select(Usuario.id).where(Usuario.email == email)):
        raise RegraNegocio(f"Já existe usuário com o e-mail {email}")
    perfil = db.get(Perfil, a.perfil_acesso_id)
    if perfil is None or not perfil.ativo:
        raise RegraNegocio("Perfil de acesso inválido ou inativo")
    senha = f"Rh@{secrets.token_urlsafe(9)}7"
    user = Usuario(nome=f.nome, email=email, senha_hash="", ativo=True, admin=False, trocar_senha=True,
                   acesso_inicio=a.data_admissao)
    seg.validar_senha(db, None, senha, f.nome, email)
    db.add(user)
    db.flush()
    seg.definir_senha(db, user, senha, trocar_no_proximo_login=True)
    if not perfil.privilegiado:  # claude-2 — V10 D2 (AUT-004): perfil privilegiado vira solicitação, não concessão direta
        db.add(UsuarioAcesso(usuario_id=user.id, coligada_id=ctx.coligada.id, sistema=perfil.sistema,
                             perfil_id=perfil.id))
    db.add(UsuarioFilial(usuario_id=user.id, filial_id=f.filial_id))
    db.add(IdentidadeFuncionario(funcionario_id=f.id, usuario_id=user.id, vinculado_por_id=ctx.usuario.id,
                                 motivo=f"Provisionamento automático na admissão {a.numero}", status="VINCULADA"))
    db.flush()
    return user, senha


def efetivar_admissao(db: Session, ctx, a: Admissao) -> dict:
    from app.modules.folha import service
    if a.status != "RASCUNHO":
        raise RegraNegocio("Admissão já concluída ou cancelada")
    pend = pendencias_admissao(a)
    if pend:
        raise RegraNegocio("Documentação admissional incompleta: " + "; ".join(pend))
    if not cpf_valido(a.cpf) or not pis_valido(a.pis):
        raise RegraNegocio("CPF ou PIS inválido")
    if a.regime_contrato == "EXPERIENCIA":
        if not a.data_fim_experiencia or a.data_fim_experiencia <= a.data_admissao:
            raise RegraNegocio("Informe o fim do contrato de experiência, posterior à admissão")
        if (a.data_fim_experiencia - a.data_admissao).days + 1 > 90:
            raise RegraNegocio("Contrato de experiência não pode exceder 90 dias (CLT art. 445)")
    if db.scalar(select(Funcionario.id).where(Funcionario.cpf == a.cpf)):
        raise RegraNegocio("CPF já cadastrado como funcionário")
    cargo = db.get(Cargo, a.cargo_id)
    f = Funcionario(filial_id=a.filial_id, matricula=a.matricula, nome=a.nome, cpf=a.cpf, pis=a.pis,
                    data_nascimento=a.data_nascimento, sexo=a.sexo, data_admissao=a.data_admissao,
                    tipo_contrato=a.regime_contrato, data_fim_experiencia=a.data_fim_experiencia,
                    cargo_id=a.cargo_id, departamento_id=a.departamento_id, tipo_salario=a.tipo_salario,
                    salario=a.salario, horas_mensais=a.horas_mensais, dependentes_irrf=a.dependentes_irrf,
                    nivel_salarial=a.nivel_salarial, sindicato_id=a.sindicato_id, email=a.email_acesso,
                    situacao="ATIVO")
    f.cargo, f.departamento = cargo, db.get(Departamento, a.departamento_id)
    service.validar_funcionario(db, f)
    validar_faixa(db, cargo, a.nivel_salarial, f.salario_mensal, max(a.data_admissao, date.today()))
    validar_sindicato(db, a.sindicato_id, f.salario_mensal, f.horas_mensais)
    db.add(f)
    db.flush()
    if a.escala_id:
        db.add(EscalaFuncionario(funcionario_id=f.id, escala_id=a.escala_id, inicio=a.data_admissao))
    if a.requisicao_id:
        vaga = db.get(RequisicaoVaga, a.requisicao_id)
        vaga.preenchidas += 1
        if vaga.preenchidas >= vaga.quantidade_vagas:
            vaga.status = "PREENCHIDA"
    if a.candidatura_id:
        c = db.get(Candidatura, a.candidatura_id)
        c.resultado = "CONTRATADO"
    a.status, a.funcionario_id = "CONCLUIDA", f.id
    esocial.admissao(db, f, "ADMISSAO", a.id)
    acesso = _provisionar_acesso(db, ctx, a, f)
    if acesso:
        a.usuario_id = acesso[0].id
    db.flush()
    # claude-2 — V10 D2 (AUT-004): onboarding do cargo, trilhas obrigatórias e acesso privilegiado pendente
    from app.modules.folha import v10_pessoas
    from app.modules.seguranca.models import Perfil
    perfil_a = db.get(Perfil, a.perfil_acesso_id) if a.perfil_acesso_id else None
    pos = v10_pessoas.pos_efetivacao(db, ctx, a, f, a.usuario_id, bool(perfil_a and perfil_a.privilegiado))
    return {"admissao": a, "funcionario_id": f.id, "usuario_id": a.usuario_id,
            "senha_provisoria": acesso[1] if acesso else None, "pos_efetivacao": pos}


def cancelar_admissao(db: Session, a: Admissao, motivo: str) -> Admissao:
    if a.status != "RASCUNHO":
        raise RegraNegocio("Só se cancela admissão em rascunho")
    a.status, a.motivo_cancelamento = "CANCELADA", motivo_valido(motivo, "Motivo")
    if a.candidatura_id:
        c = db.get(Candidatura, a.candidatura_id)
        if c and c.resultado == "APROVADO":
            c.resultado, c.motivo_resultado = "DESISTENTE", a.motivo_cancelamento
    db.flush()
    return a


# ---- histórico funcional e organograma --------------------------------------------------------

def historico_funcional(db: Session, f: Funcionario) -> list[dict]:
    from app.modules.folha.models import Ferias, MovimentacaoFuncionario, Rescisao
    from app.modules.folha.rh_models import Afastamento
    eventos = []
    movs = list(db.scalars(select(MovimentacaoFuncionario).where(
        MovimentacaoFuncionario.funcionario_id == f.id, MovimentacaoFuncionario.status == "APLICADA")
        .order_by(MovimentacaoFuncionario.vigencia)))
    inicial = Decimal(movs[0].anterior["salario"]) if movs else f.salario
    eventos.append({"data": f.data_admissao, "tipo": "ADMISSAO", "descricao": "Admissão",
                    "valor_anterior": None, "novo_valor": float(inicial)})
    for m in movs:
        mudou = [k for k in ("filial_id", "cargo_id", "departamento_id") if m.anterior.get(k) != m.novo.get(k)]
        eventos.append({"data": m.vigencia, "tipo": m.tipo, "descricao": m.motivo
                        + (f" (lotação/cargo alterados: {', '.join(mudou)})" if mudou else ""),
                        "valor_anterior": float(Decimal(m.anterior["salario"])),
                        "novo_valor": float(Decimal(m.novo["salario"])),
                        "anterior": m.anterior, "novo": m.novo})
    for a in db.scalars(select(Afastamento).where(Afastamento.funcionario_id == f.id,
                                                  Afastamento.status != "CANCELADO")):
        eventos.append({"data": a.data_inicio, "tipo": "AFASTAMENTO", "descricao": f"{a.tipo} até "
                        f"{(a.data_retorno or a.previsao_retorno or a.data_inicio):%d/%m/%Y}",
                        "valor_anterior": None, "novo_valor": None})
    for fe in db.scalars(select(Ferias).where(Ferias.funcionario_id == f.id, Ferias.status == "CALCULADA")):
        eventos.append({"data": fe.inicio_gozo, "tipo": "FERIAS", "descricao": f"{fe.dias} dias de férias",
                        "valor_anterior": None, "novo_valor": None})
    r = db.scalar(select(Rescisao).where(Rescisao.funcionario_id == f.id))
    if r:
        eventos.append({"data": r.data_desligamento, "tipo": "DESLIGAMENTO", "descricao": r.tipo,
                        "valor_anterior": None, "novo_valor": None})
    return sorted(eventos, key=lambda e: e["data"])


def validar_departamento(db: Session, ctx, d: Departamento) -> None:
    visto, atual = set(), d.pai_id
    while atual:
        if atual == d.id or atual in visto:
            raise RegraNegocio("Hierarquia de departamentos não pode formar ciclo")
        visto.add(atual)
        pai = db.get(Departamento, atual)
        if pai is None:
            raise RegraNegocio("Departamento superior inválido")
        atual = pai.pai_id
    if d.responsavel_id:
        r = db.get(Funcionario, d.responsavel_id)
        if r is None or r.situacao != "ATIVO":
            raise RegraNegocio("Responsável deve ser funcionário ativo")


def organograma(db: Session, filiais: list[int]) -> list[dict]:
    deps = list(db.scalars(select(Departamento).order_by(Departamento.codigo)))
    contagem = dict(db.execute(select(Funcionario.departamento_id, func.count()).where(
        Funcionario.situacao == "ATIVO", Funcionario.filial_id.in_(filiais)).group_by(Funcionario.departamento_id)).all())
    previsto = dict(db.execute(select(QuadroLotacao.departamento_id, func.sum(QuadroLotacao.quantidade_prevista))
                               .where(QuadroLotacao.filial_id.in_(filiais))
                               .group_by(QuadroLotacao.departamento_id)).all())
    nos = {d.id: {"id": d.id, "codigo": d.codigo, "descricao": d.descricao, "pai_id": d.pai_id,
                  "responsavel": (db.get(Funcionario, d.responsavel_id).nome if d.responsavel_id else None),
                  "headcount": contagem.get(d.id, 0), "quadro_previsto": int(previsto.get(d.id) or 0), "filhos": []}
           for d in deps}
    raizes = []
    for n in nos.values():
        (nos[n["pai_id"]]["filhos"] if n["pai_id"] in nos else raizes).append(n)
    return raizes
