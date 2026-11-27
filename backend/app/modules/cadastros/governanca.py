"""Governança de dados mestres (v5 domínio 02, IJPN-02-01 a 02-06; entidade `master_data_cases`; evento
MasterRecordApproved).

- **Caixa de entrada** (02-01): pedido de cadastro de parceiro ou produto passa por recebido → verificado →
  em conciliação → homologado → publicado (ou rejeitado). A estrutura é validada pelo mesmo schema do cadastro;
  a unicidade é verificada ao validar **e de novo ao publicar**; quem pediu não homologa nem publica;
- **Cadastro 360** (02-02): visão única do parceiro (papéis, contatos, endereços, chaves externas, aliases,
  saneamentos, conflitos, títulos e qualidade);
- **Duplicidades** (02-03): candidatos com a evidência de cada par (documento, raiz de CNPJ, e-mail, telefone,
  nome); só nome nunca basta; falso positivo fica registrado; a fusão vira proposta de saneamento (F17) e, aprovada,
  guarda o alias histórico do duplicado;
- **Mapeamento externo** (02-04): o par sistema + chave externa nunca aponta para dois mestres; re-apontar só por
  saneamento aprovado (ver `integracoes.service.vincular`);
- **Conflitos de dados** (02-05): importação/integração não sobrescreve atributo de cadastro homologado — o valor
  recebido vira conflito para decisão (manter ou aceitar) e pode ser reprocessado;
- **Regras de qualidade** (02-06): regras versionadas (testar, simular, publicar, desativar); alterar uma regra
  publicada cria nova versão, e as avaliações antigas continuam presas à versão com que foram feitas.
"""
import re
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.common import RegraNegocio
from app.database import Base, get_db
from app.modules.cadastros.models import Parceiro, Produto
from app.modules.core.models import Usuario
from app.modules.seguranca.service import Contexto, perm

RECURSO = "CAD_GOVERNANCA"
ENTIDADES = ("PARCEIRO", "PRODUTO")


class CasoCadastro(Base):
    __tablename__ = "cad_casos"

    id: Mapped[int] = mapped_column(primary_key=True)
    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    entidade: Mapped[str] = mapped_column(String(8))
    origem: Mapped[str] = mapped_column(String(12), default="MANUAL")  # MANUAL | PORTAL | INTEGRACAO | IMPORTACAO
    dados: Mapped[dict] = mapped_column(JSON, default=dict)
    estado: Mapped[str] = mapped_column(String(14), default="RECEBIDO")
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    verificacao: Mapped[dict | None] = mapped_column(JSON)
    decisao_conciliacao: Mapped[str | None] = mapped_column(Text)
    registro_id: Mapped[int | None] = mapped_column(Integer)
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    homologado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    publicado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    motivo: Mapped[str | None] = mapped_column(Text)
    historico: Mapped[list] = mapped_column(JSON, default=list)
    criado_em: Mapped[datetime] = mapped_column(DateTime)
    versao: Mapped[int] = mapped_column(Integer, default=1)

    __mapper_args__ = {"version_id_col": versao}


class HomologacaoRegistro(Base):
    """Registro mestre homologado: importação e integração não sobrescrevem seus atributos sem decisão."""
    __tablename__ = "cad_homologacoes_registro"
    __table_args__ = (UniqueConstraint("entidade", "registro_id", name="uq_homologacao_registro"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    entidade: Mapped[str] = mapped_column(String(8))
    registro_id: Mapped[int] = mapped_column(Integer, index=True)
    homologado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    homologado_em: Mapped[datetime] = mapped_column(DateTime)
    origem: Mapped[str] = mapped_column(String(20))  # CAIXA_ENTRADA | SANEAMENTO | CADASTRO_360


class AliasParceiro(Base):
    __tablename__ = "cad_aliases_parceiro"

    id: Mapped[int] = mapped_column(primary_key=True)
    principal_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    alias_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"), index=True)
    nome: Mapped[str] = mapped_column(String(150))
    documento: Mapped[str] = mapped_column(String(14))
    proposta_id: Mapped[int | None] = mapped_column(Integer)
    criado_em: Mapped[datetime] = mapped_column(DateTime)


class FalsoPositivo(Base):
    __tablename__ = "cad_falsos_positivos"
    __table_args__ = (UniqueConstraint("a_id", "b_id", name="uq_falso_positivo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    a_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    b_id: Mapped[int] = mapped_column(ForeignKey("parceiros.id"))
    motivo: Mapped[str] = mapped_column(Text)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime)


class ConflitoDado(Base):
    __tablename__ = "cad_conflitos_dados"

    id: Mapped[int] = mapped_column(primary_key=True)
    entidade: Mapped[str] = mapped_column(String(8))
    registro_id: Mapped[int] = mapped_column(Integer, index=True)
    campo: Mapped[str] = mapped_column(String(40))
    valor_atual: Mapped[str | None] = mapped_column(Text)
    valor_recebido: Mapped[str | None] = mapped_column(Text)
    origem: Mapped[str] = mapped_column(String(60))
    estado: Mapped[str] = mapped_column(String(10), default="PENDENTE")  # PENDENTE | MANTIDO | ACEITO | SUPERADO
    decidido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime)
    justificativa: Mapped[str | None] = mapped_column(Text)
    criado_em: Mapped[datetime] = mapped_column(DateTime)


class RegraQualidadeDado(Base):
    __tablename__ = "cad_regras_qualidade"
    __table_args__ = (UniqueConstraint("codigo", "versao", name="uq_regra_qualidade_versao"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(30), index=True)
    versao: Mapped[int] = mapped_column(Integer, default=1)
    entidade: Mapped[str] = mapped_column(String(8))
    campo: Mapped[str] = mapped_column(String(40))
    tipo: Mapped[str] = mapped_column(String(12))  # OBRIGATORIO | REGEX | TAMANHO_MIN | DOMINIO
    parametro: Mapped[str | None] = mapped_column(String(200))
    descricao: Mapped[str] = mapped_column(String(200))
    severidade: Mapped[str] = mapped_column(String(7), default="MEDIA")  # BAIXA | MEDIA | ALTA
    estado: Mapped[str] = mapped_column(String(11), default="RASCUNHO")  # RASCUNHO | PUBLICADA | SUBSTITUIDA | DESATIVADA
    criada_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    publicada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    publicada_em: Mapped[datetime | None] = mapped_column(DateTime)
    criada_em: Mapped[datetime] = mapped_column(DateTime)


class AvaliacaoQualidade(Base):
    __tablename__ = "cad_avaliacoes_qualidade"

    id: Mapped[int] = mapped_column(primary_key=True)
    regra_id: Mapped[int] = mapped_column(ForeignKey("cad_regras_qualidade.id"), index=True)
    executada_em: Mapped[datetime] = mapped_column(DateTime)
    total: Mapped[int] = mapped_column(Integer)
    falhas: Mapped[int] = mapped_column(Integer)
    amostra: Mapped[list] = mapped_column(JSON, default=list)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


# ---- utilidades ---------------------------------------------------------------------------------------------

def _dig(v) -> str:
    return re.sub(r"\D", "", str(v or ""))


def _norm_nome(v: str | None) -> str:
    t = re.sub(r"[^a-z0-9 ]", " ", (v or "").lower())
    t = re.sub(r"\b(ltda|me|epp|eireli|sa|s a|cia|comercio|de|da|do|e)\b", " ", t)
    return " ".join(t.split())


def _igual(a, b) -> bool:
    if a == b:
        return True
    try:
        from decimal import Decimal
        return Decimal(str(a)) == Decimal(str(b))
    except Exception:  # noqa: BLE001 — não numérico: compara como texto
        return str(a).strip() == str(b).strip()


def homologado(db: Session, entidade: str, registro_id: int) -> bool:
    return db.scalar(select(HomologacaoRegistro.id).where(HomologacaoRegistro.entidade == entidade,
                                                          HomologacaoRegistro.registro_id == registro_id)) is not None


def marcar_homologado(db: Session, entidade: str, registro_id: int, usuario_id: int | None, origem: str) -> None:
    if not homologado(db, entidade, registro_id):
        db.add(HomologacaoRegistro(entidade=entidade, registro_id=registro_id, homologado_por_id=usuario_id,
                                   homologado_em=datetime.now(), origem=origem))
        db.flush()


def aplicar_recebido(db: Session, entidade: str, registro, valores: dict, origem: str) -> int:
    """Atualização vinda de importação/integração. Em registro homologado, valor preenchido e diferente vira
    conflito (não é sobrescrito); campo vazio é preenchido. Em registro não homologado, aplica. Devolve conflitos."""
    if not homologado(db, entidade, registro.id):
        for campo, valor in valores.items():
            setattr(registro, campo, valor)
        return 0
    conflitos = 0
    for campo, valor in valores.items():
        atual = getattr(registro, campo, None)
        if atual in (None, "") and valor not in (None, ""):
            setattr(registro, campo, valor)
        elif valor not in (None, "") and not _igual(atual, valor):
            if not db.scalar(select(ConflitoDado.id).where(ConflitoDado.entidade == entidade, ConflitoDado.registro_id == registro.id,
                                                           ConflitoDado.campo == campo, ConflitoDado.estado == "PENDENTE",
                                                           ConflitoDado.valor_recebido == str(valor))):
                db.add(ConflitoDado(entidade=entidade, registro_id=registro.id, campo=campo, valor_atual=str(atual), valor_recebido=str(valor),
                                    origem=origem[:60], estado="PENDENTE", criado_em=datetime.now()))
            conflitos += 1
    db.flush()
    return conflitos


def _correspondencias(db: Session, entidade: str, dados: dict, ignorar_id: int | None = None) -> dict:
    """exatas (bloqueiam) e suspeitas (pedem decisão justificada; nome sozinho nunca prova identidade)."""
    exatas, suspeitas = [], []
    if entidade == "PARCEIRO":
        doc = _dig(dados.get("cpf_cnpj"))
        for p in db.scalars(select(Parceiro).where(Parceiro.cpf_cnpj == doc)):
            if p.id != ignorar_id:
                exatas.append({"id": p.id, "nome": p.nome, "evidencia": "mesmo CPF/CNPJ"})
        nome = _norm_nome(dados.get("nome"))
        email = (dados.get("email") or "").strip().lower()
        tel = _dig(dados.get("telefone"))
        cand = select(Parceiro).where(Parceiro.cpf_cnpj != doc)
        if len(doc) == 14:
            for p in db.scalars(cand.where(Parceiro.cpf_cnpj.like(doc[:8] + "%"))):
                ev = ["mesma raiz de CNPJ"] + (["mesmo e-mail"] if email and (p.email or "").lower() == email else []) + \
                     (["mesmo telefone"] if tel and _dig(p.telefone) == tel else [])
                suspeitas.append({"id": p.id, "nome": p.nome, "evidencia": ", ".join(ev)})
        if nome:
            primeira = nome.split()[0]
            for p in db.scalars(cand.where(func.lower(Parceiro.nome).like(f"%{primeira}%")).limit(200)):
                if _norm_nome(p.nome) == nome and not any(s["id"] == p.id for s in suspeitas):
                    suspeitas.append({"id": p.id, "nome": p.nome, "evidencia": "só nome igual (não prova identidade)"})
    else:
        codigo = (dados.get("codigo") or "").strip()
        for p in db.scalars(select(Produto).where(Produto.codigo == codigo)):
            if p.id != ignorar_id:
                exatas.append({"id": p.id, "nome": p.descricao, "evidencia": "mesmo código"})
        gtin = _dig(dados.get("gtin"))
        if gtin:
            for p in db.scalars(select(Produto).where(Produto.gtin == gtin)):
                if p.id != ignorar_id and not any(e["id"] == p.id for e in exatas):
                    exatas.append({"id": p.id, "nome": p.descricao, "evidencia": "mesmo GTIN/EAN"})
        desc = _norm_nome(dados.get("descricao"))
        if desc:
            for p in db.scalars(select(Produto).where(func.lower(Produto.descricao).like(f"%{desc.split()[0]}%")).limit(200)):
                if _norm_nome(p.descricao) == desc and not any(e["id"] == p.id for e in exatas):
                    suspeitas.append({"id": p.id, "nome": p.descricao, "evidencia": "só descrição igual"})
    return {"exatas": exatas, "suspeitas": suspeitas}


def _schema(entidade: str):
    from app.modules.cadastros.schemas import ParceiroIn, ProdutoIn
    return ParceiroIn if entidade == "PARCEIRO" else ProdutoIn


def _validar_estrutura(entidade: str, dados: dict, coligada_id: int):
    try:
        return _schema(entidade).model_validate({"coligada_id": coligada_id, **dados})
    except ValidationError as e:
        raise RegraNegocio("Estrutura inválida: " + "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()[:6]))


# ---- caixa de entrada ---------------------------------------------------------------------------------------

def _hist(c, ctx, acao, detalhe=""):
    c.historico = [*c.historico, {"acao": acao, "usuario": ctx.usuario.nome, "usuario_id": ctx.usuario.id,
                                  "em": datetime.now().isoformat(timespec="seconds"), "detalhe": detalhe}]


def agir_caso(db: Session, ctx, c: CasoCadastro, acao: str, d) -> None:
    def exige(*estados):
        if c.estado not in estados:
            raise RegraNegocio(f"Caso {c.estado.lower()}: ação não permitida")

    if acao == "atribuir":
        ctx.exigir(RECURSO, "validar")
        exige("RECEBIDO", "VERIFICADO", "EM_CONCILIACAO")
        u = db.get(Usuario, d.responsavel_id) if d.responsavel_id else None
        if u is None or not u.ativo:
            raise RegraNegocio("Informe um responsável ativo")
        c.responsavel_id = u.id
    elif acao == "encaminhar":
        ctx.exigir(RECURSO, "validar")
        exige("RECEBIDO", "VERIFICADO", "EM_CONCILIACAO")
        if not d.responsavel_id or d.responsavel_id == c.responsavel_id or len((d.texto or "").strip()) < 10:
            raise RegraNegocio("Encaminhar exige outro responsável e o motivo (10+ caracteres)")
        c.responsavel_id = d.responsavel_id
    elif acao == "validar":
        ctx.exigir(RECURSO, "validar")
        exige("RECEBIDO", "VERIFICADO", "EM_CONCILIACAO")
        entrada = _validar_estrutura(c.entidade, c.dados, c.coligada_id)
        c.dados = {k: v for k, v in entrada.model_dump(mode="json").items() if k != "coligada_id"}
        corr = _correspondencias(db, c.entidade, c.dados)
        c.verificacao = {**corr, "em": datetime.now().isoformat(timespec="seconds")}
        c.estado = "EM_CONCILIACAO" if (corr["exatas"] or corr["suspeitas"]) else "VERIFICADO"
    elif acao == "conciliar":
        ctx.exigir(RECURSO, "validar")
        exige("EM_CONCILIACAO")
        if len((d.texto or "").strip()) < 15:
            raise RegraNegocio("Registre a análise da conciliação (15+ caracteres)")
        if d.vincular_id:  # é o mesmo registro: o caso termina apontando para o existente, sem criar outro
            alvo = (c.verificacao or {}).get("exatas", []) + (c.verificacao or {}).get("suspeitas", [])
            if not any(x["id"] == d.vincular_id for x in alvo):
                raise RegraNegocio("Vincule apenas a um registro apontado pela verificação")
            c.registro_id, c.estado, c.decisao_conciliacao = d.vincular_id, "PUBLICADO", d.texto.strip()
        else:
            if (c.verificacao or {}).get("exatas"):
                raise RegraNegocio("Há registro com o mesmo identificador: não se cria outro (vincule ao existente ou rejeite)")
            c.decisao_conciliacao, c.estado = d.texto.strip(), "VERIFICADO"
    elif acao == "homologar":
        ctx.exigir(RECURSO, "homologar")
        exige("VERIFICADO")
        if ctx.usuario.id == c.solicitante_id:
            raise HTTPException(403, "Quem pediu o cadastro não o homologa")
        c.homologado_por_id, c.estado = ctx.usuario.id, "HOMOLOGADO"
    elif acao == "publicar":
        ctx.exigir(RECURSO, "publicar")
        exige("HOMOLOGADO")
        if ctx.usuario.id == c.solicitante_id:
            raise HTTPException(403, "Quem pediu o cadastro não o publica")
        entrada = _validar_estrutura(c.entidade, c.dados, c.coligada_id)
        corr = _correspondencias(db, c.entidade, c.dados)
        if corr["exatas"]:  # unicidade de novo no momento de publicar (alguém pode ter criado no meio do caminho)
            c.verificacao = {**corr, "em": datetime.now().isoformat(timespec="seconds")}
            c.estado = "EM_CONCILIACAO"
            db.flush()
            raise RegraNegocio("Surgiu registro com o mesmo identificador desde a verificação: o caso voltou para conciliação")
        modelo = Parceiro if c.entidade == "PARCEIRO" else Produto
        reg = modelo(**entrada.model_dump())
        db.add(reg)
        db.flush()
        marcar_homologado(db, c.entidade, reg.id, c.homologado_por_id, "CAIXA_ENTRADA")
        c.registro_id, c.publicado_por_id, c.estado = reg.id, ctx.usuario.id, "PUBLICADO"
        from app.modules.integracoes.dominio import publicar_evento
        publicar_evento(db, "master_record_approved", "master_data_case", c.id, c.versao or 1, coligada_id=c.coligada_id,
                        ator=f"usuario:{ctx.usuario.id}", dados={"entidade": c.entidade, "registro_id": reg.id})
    elif acao == "rejeitar":
        ctx.exigir(RECURSO, "validar")
        exige("RECEBIDO", "VERIFICADO", "EM_CONCILIACAO", "HOMOLOGADO")
        if len((d.texto or "").strip()) < 10:
            raise RegraNegocio("Motivo da rejeição: 10+ caracteres")
        c.motivo, c.estado = d.texto.strip(), "REJEITADO"
    else:
        raise HTTPException(404, "Ação desconhecida")
    _hist(c, ctx, acao, d.texto or "")


# ---- duplicidades -------------------------------------------------------------------------------------------

def duplicidades(db: Session, limite: int = 200) -> list[dict]:
    falsos = {(f.a_id, f.b_id) for f in db.scalars(select(FalsoPositivo))}
    ativos = list(db.scalars(select(Parceiro).where(Parceiro.ativo.is_(True))))
    pares: dict[tuple, dict] = {}

    def add(a, b, evid):
        k = (min(a.id, b.id), max(a.id, b.id))
        if k in falsos:
            return
        x = pares.setdefault(k, {"a": {"id": a.id, "nome": a.nome, "documento": a.cpf_cnpj, "email": a.email, "telefone": a.telefone},
                                 "b": {"id": b.id, "nome": b.nome, "documento": b.cpf_cnpj, "email": b.email, "telefone": b.telefone},
                                 "evidencias": set()})
        x["evidencias"].add(evid)

    def agrupar(chave, evid):
        grupos: dict = {}
        for p in ativos:
            v = chave(p)
            if v:
                grupos.setdefault(v, []).append(p)
        for g in grupos.values():
            if 1 < len(g) <= 20:
                for i in range(len(g)):
                    for j in range(i + 1, len(g)):
                        add(g[i], g[j], evid)

    agrupar(lambda p: _dig(p.cpf_cnpj)[:8] if len(_dig(p.cpf_cnpj)) == 14 else None, "mesma raiz de CNPJ")
    agrupar(lambda p: (p.email or "").strip().lower() or None, "mesmo e-mail")
    agrupar(lambda p: _dig(p.telefone) if len(_dig(p.telefone)) >= 8 else None, "mesmo telefone")
    agrupar(lambda p: _norm_nome(p.nome) or None, "nome igual")
    saida = []
    for x in pares.values():
        ev = sorted(x.pop("evidencias"))
        fusao = "mesma raiz de CNPJ" in ev and ("mesmo e-mail" in ev or "mesmo telefone" in ev)
        saida.append({**x, "evidencias": ev, "fusao_permitida": fusao,
                      "observacao": None if fusao else ("só o nome não prova identidade" if ev == ["nome igual"] else
                                                        "fusão exige a mesma raiz de CNPJ e e-mail ou telefone iguais")})
    saida.sort(key=lambda x: (not x["fusao_permitida"], -len(x["evidencias"])))
    return saida[:limite]


# ---- regras de qualidade ------------------------------------------------------------------------------------

CAMPOS_REGRA = {"PARCEIRO": ("nome", "email", "telefone", "cep", "logradouro", "numero", "bairro", "cidade", "uf", "codigo_ibge",
                             "inscricao_estadual", "nome_fantasia"),
                "PRODUTO": ("descricao", "ncm", "cest", "gtin", "unidade", "grupo_id", "peso_liquido", "peso_bruto")}


def avaliar_valor(r: RegraQualidadeDado, valor) -> bool:
    texto = "" if valor is None else str(valor).strip()
    if r.tipo == "OBRIGATORIO":
        return texto not in ("", "0", "0.00", "None")
    if not texto:
        return r.tipo != "TAMANHO_MIN"
    if r.tipo == "REGEX":
        return re.fullmatch(r.parametro or ".*", texto) is not None
    if r.tipo == "TAMANHO_MIN":
        return len(texto) >= int(r.parametro or 0)
    if r.tipo == "DOMINIO":
        return texto in [x.strip() for x in (r.parametro or "").split(",")]
    return True


def executar_regra(db: Session, r: RegraQualidadeDado) -> dict:
    modelo = Parceiro if r.entidade == "PARCEIRO" else Produto
    total, falhas = 0, []
    for reg in db.scalars(select(modelo).where(modelo.ativo.is_(True))):
        total += 1
        if not avaliar_valor(r, getattr(reg, r.campo, None)):
            falhas.append({"id": reg.id, "nome": getattr(reg, "nome", None) or getattr(reg, "descricao", None),
                           "valor": None if getattr(reg, r.campo, None) is None else str(getattr(reg, r.campo))})
    return {"total": total, "falhas": len(falhas), "amostra": falhas[:50]}


def _validar_regra(dados) -> None:
    if dados.entidade not in ENTIDADES or dados.campo not in CAMPOS_REGRA[dados.entidade]:
        raise RegraNegocio(f"Campo deve ser um de: {', '.join(CAMPOS_REGRA.get(dados.entidade, ()))}")
    if dados.tipo not in ("OBRIGATORIO", "REGEX", "TAMANHO_MIN", "DOMINIO"):
        raise RegraNegocio("Tipo inválido")
    if dados.tipo == "REGEX":
        try:
            re.compile(dados.parametro or "")
        except re.error as e:
            raise RegraNegocio(f"Expressão inválida: {e}")
    if dados.tipo == "TAMANHO_MIN" and not (dados.parametro or "").isdigit():
        raise RegraNegocio("Tamanho mínimo: informe um número")
    if dados.tipo == "DOMINIO" and not (dados.parametro or "").strip():
        raise RegraNegocio("Domínio: informe os valores aceitos separados por vírgula")


# ---- API ----------------------------------------------------------------------------------------------------

router = APIRouter(prefix="/cadastros", tags=["Cadastros — governança de dados mestres (v5 domínio 02)"])


class CasoIn(BaseModel):
    entidade: str
    origem: str = "MANUAL"
    dados: dict


class AcaoCasoIn(BaseModel):
    versao: int
    responsavel_id: int | None = None
    vincular_id: int | None = None
    texto: str | None = None


class FalsoPositivoIn(BaseModel):
    a_id: int
    b_id: int
    motivo: str = Field(min_length=15)


class DecisaoConflitoIn(BaseModel):
    aceitar: bool
    justificativa: str = Field(min_length=10)


class RegraIn(BaseModel):
    codigo: str = Field(min_length=3, max_length=30)
    entidade: str
    campo: str
    tipo: str
    parametro: str | None = Field(default=None, max_length=200)
    descricao: str = Field(min_length=5, max_length=200)
    severidade: str = "MEDIA"


def _nome(db, uid):
    u = db.get(Usuario, uid) if uid else None
    return u.nome if u else None


def _caso_out(db, c: CasoCadastro) -> dict:
    return {"id": c.id, "entidade": c.entidade, "origem": c.origem, "dados": c.dados, "estado": c.estado, "responsavel_id": c.responsavel_id,
            "responsavel": _nome(db, c.responsavel_id), "verificacao": c.verificacao, "decisao_conciliacao": c.decisao_conciliacao,
            "registro_id": c.registro_id, "solicitante_id": c.solicitante_id, "solicitante": _nome(db, c.solicitante_id),
            "homologado_por": _nome(db, c.homologado_por_id), "publicado_por": _nome(db, c.publicado_por_id), "motivo": c.motivo,
            "historico": c.historico, "criado_em": c.criado_em, "versao": c.versao}


@router.get("/casos")
def listar_casos(estado: str | None = None, ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    stmt = select(CasoCadastro).where(CasoCadastro.coligada_id == ctx.coligada.id)
    if estado:
        stmt = stmt.where(CasoCadastro.estado == estado)
    return [_caso_out(db, c) for c in db.scalars(stmt.order_by(CasoCadastro.id.desc()).limit(500))]


@router.post("/casos", status_code=201)
def criar_caso(dados: CasoIn, ctx: Contexto = Depends(perm(RECURSO, "incluir")), db: Session = Depends(get_db)):
    if dados.entidade not in ENTIDADES:
        raise RegraNegocio("Entidade deve ser PARCEIRO ou PRODUTO")
    if dados.origem not in ("MANUAL", "PORTAL", "INTEGRACAO", "IMPORTACAO"):
        raise RegraNegocio("Origem inválida")
    c = CasoCadastro(coligada_id=ctx.coligada.id, entidade=dados.entidade, origem=dados.origem, dados=dados.dados, estado="RECEBIDO",
                     solicitante_id=ctx.usuario.id, historico=[], criado_em=datetime.now())
    _hist(c, ctx, "receber")
    db.add(c)
    db.commit()
    return _caso_out(db, c)


@router.post("/casos/{id}/{acao}")
def agir(id: int, acao: str, dados: AcaoCasoIn, ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    c = db.get(CasoCadastro, id)
    if c is None or c.coligada_id != ctx.coligada.id:
        raise HTTPException(404, "Caso não encontrado")
    if dados.versao != c.versao:
        raise HTTPException(409, "O caso foi alterado por outra pessoa: recarregue")
    try:
        agir_caso(db, ctx, c, acao, dados)
    except RegraNegocio:
        if c.estado == "EM_CONCILIACAO" and acao == "publicar":
            db.commit()  # a volta para conciliação fica registrada
        raise
    db.commit()
    return _caso_out(db, c)


@router.get("/parceiros/{id}/360")
def cadastro_360(id: int, ctx: Contexto = Depends(perm("CAD_PARCEIROS", "consultar")), db: Session = Depends(get_db)):
    from app.modules.cadastros.mestres_models import ContatoParceiro, EnderecoParceiro
    from app.modules.cadastros.saneamento import PropostaSaneamento
    from app.modules.financeiro.models import Titulo
    from app.modules.integracoes.models import ReferenciaExterna, SistemaExterno
    p = db.get(Parceiro, id)
    if p is None or p.coligada_id not in (None, ctx.coligada.id):
        raise HTTPException(404, "Parceiro não encontrado")
    from app.modules.cadastros.mestres import da_empresa  # claude-2 — CL03 (27/11): só os títulos da empresa atual
    abertos = db.execute(select(func.count(Titulo.id), func.coalesce(func.sum(Titulo.saldo), 0)).where(
        Titulo.parceiro_id == id, Titulo.saldo > 0, da_empresa(ctx.coligada.id))).one() if hasattr(Titulo, "saldo") else (0, 0)
    falhas = []
    for r in db.scalars(select(RegraQualidadeDado).where(RegraQualidadeDado.entidade == "PARCEIRO", RegraQualidadeDado.estado == "PUBLICADA")):
        if not avaliar_valor(r, getattr(p, r.campo, None)):
            falhas.append({"regra": r.codigo, "versao": r.versao, "descricao": r.descricao, "severidade": r.severidade})
    h = db.scalar(select(HomologacaoRegistro).where(HomologacaoRegistro.entidade == "PARCEIRO", HomologacaoRegistro.registro_id == id))
    return {
        "parceiro": {c.name: getattr(p, c.name) for c in Parceiro.__table__.columns if c.name not in ("criado_em", "atualizado_em")},
        "papeis": [x for x, v in (("cliente", p.eh_cliente), ("fornecedor", p.eh_fornecedor)) if v],
        "homologado": {"em": h.homologado_em, "por": _nome(db, h.homologado_por_id), "origem": h.origem} if h else None,
        "contatos": [{"id": c.id, "nome": c.nome, "email": getattr(c, "email", None), "telefone": getattr(c, "telefone", None)}
                     for c in db.scalars(select(ContatoParceiro).where(ContatoParceiro.parceiro_id == id))],
        "enderecos": [{"id": e.id, "tipo": getattr(e, "tipo", None), "logradouro": getattr(e, "logradouro", None), "cidade": getattr(e, "cidade", None),
                       "uf": getattr(e, "uf", None)} for e in db.scalars(select(EnderecoParceiro).where(EnderecoParceiro.parceiro_id == id))],
        "chaves_externas": [{"sistema": s.nome, "id_externo": r.id_externo} for r, s in db.execute(
            select(ReferenciaExterna, SistemaExterno).join(SistemaExterno, SistemaExterno.id == ReferenciaExterna.sistema_id)
            .where(ReferenciaExterna.entidade == "PARCEIRO", ReferenciaExterna.registro_id == id))],
        "aliases": [{"nome": a.nome, "documento": a.documento, "alias_id": a.alias_id, "em": a.criado_em}
                    for a in db.scalars(select(AliasParceiro).where(AliasParceiro.principal_id == id))],
        "saneamentos": [{"id": x.id, "tipo": x.tipo, "status": x.status, "criada_em": x.criada_em}
                        for x in db.scalars(select(PropostaSaneamento).where(PropostaSaneamento.parceiro_id == id).order_by(PropostaSaneamento.id.desc()))],
        "conflitos_pendentes": [{"id": x.id, "campo": x.campo, "valor_atual": x.valor_atual, "valor_recebido": x.valor_recebido, "origem": x.origem}
                                for x in db.scalars(select(ConflitoDado).where(ConflitoDado.entidade == "PARCEIRO", ConflitoDado.registro_id == id,
                                                                               ConflitoDado.estado == "PENDENTE"))],
        "titulos_abertos": {"quantidade": abertos[0], "saldo": abertos[1]},
        "qualidade": falhas,
    }


@router.post("/parceiros/{id}/homologar")
def homologar_parceiro(id: int, ctx: Contexto = Depends(perm(RECURSO, "homologar")), db: Session = Depends(get_db)):
    p = db.get(Parceiro, id)
    if p is None or p.coligada_id not in (None, ctx.coligada.id):
        raise HTTPException(404, "Parceiro não encontrado")
    marcar_homologado(db, "PARCEIRO", id, ctx.usuario.id, "CADASTRO_360")
    db.commit()
    return {"homologado": True}


@router.get("/duplicidades")
def listar_duplicidades(ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    return duplicidades(db)


@router.post("/duplicidades/falso-positivo", status_code=201)
def falso_positivo(dados: FalsoPositivoIn, ctx: Contexto = Depends(perm(RECURSO, "validar")), db: Session = Depends(get_db)):
    a, b = sorted((dados.a_id, dados.b_id))
    if a == b or db.get(Parceiro, a) is None or db.get(Parceiro, b) is None:
        raise RegraNegocio("Informe dois parceiros diferentes")
    if db.scalar(select(FalsoPositivo.id).where(FalsoPositivo.a_id == a, FalsoPositivo.b_id == b)):
        raise RegraNegocio("Par já marcado como falso positivo")
    db.add(FalsoPositivo(a_id=a, b_id=b, motivo=dados.motivo.strip(), usuario_id=ctx.usuario.id, criado_em=datetime.now()))
    db.commit()
    return {"ok": True}


@router.get("/conflitos-dados")
def listar_conflitos(estado: str = "PENDENTE", ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    saida = []
    for x in db.scalars(select(ConflitoDado).where(ConflitoDado.estado == estado).order_by(ConflitoDado.id.desc()).limit(500)):
        reg = db.get(Parceiro if x.entidade == "PARCEIRO" else Produto, x.registro_id)
        saida.append({"id": x.id, "entidade": x.entidade, "registro_id": x.registro_id,
                      "registro": (getattr(reg, "nome", None) or getattr(reg, "descricao", None)) if reg else None,
                      "campo": x.campo, "valor_atual": x.valor_atual, "valor_recebido": x.valor_recebido, "origem": x.origem,
                      "estado": x.estado, "decidido_por": _nome(db, x.decidido_por_id), "justificativa": x.justificativa, "criado_em": x.criado_em})
    return saida


@router.post("/conflitos-dados/{id}/decidir")
def decidir_conflito(id: int, dados: DecisaoConflitoIn, ctx: Contexto = Depends(perm(RECURSO, "homologar")), db: Session = Depends(get_db)):
    x = db.get(ConflitoDado, id)
    if x is None:
        raise HTTPException(404, "Conflito não encontrado")
    if x.estado != "PENDENTE":
        raise RegraNegocio("Conflito já decidido")
    reg = db.get(Parceiro if x.entidade == "PARCEIRO" else Produto, x.registro_id)
    if reg is None:
        raise RegraNegocio("Registro não existe mais")
    if str(getattr(reg, x.campo, None)) != (x.valor_atual or "None"):
        raise RegraNegocio("O valor atual mudou desde o conflito: reprocesse antes de decidir")
    if dados.aceitar:
        setattr(reg, x.campo, x.valor_recebido)
    x.estado, x.decidido_por_id, x.decidido_em, x.justificativa = ("ACEITO" if dados.aceitar else "MANTIDO"), ctx.usuario.id, datetime.now(), dados.justificativa.strip()
    db.commit()
    return {"id": x.id, "estado": x.estado}


@router.post("/conflitos-dados/reprocessar")
def reprocessar_conflitos(ctx: Contexto = Depends(perm(RECURSO, "validar")), db: Session = Depends(get_db)):
    """Conflito cujo valor atual já é o recebido fica superado; cujo valor atual mudou é atualizado para análise."""
    superados = atualizados = 0
    for x in db.scalars(select(ConflitoDado).where(ConflitoDado.estado == "PENDENTE")):
        reg = db.get(Parceiro if x.entidade == "PARCEIRO" else Produto, x.registro_id)
        atual = None if reg is None else getattr(reg, x.campo, None)
        if reg is None or str(atual) == x.valor_recebido:
            x.estado, x.decidido_em, x.justificativa = "SUPERADO", datetime.now(), "Valor já igual ao recebido (reprocessamento)"
            superados += 1
        elif str(atual) != (x.valor_atual or "None"):
            x.valor_atual = str(atual)
            atualizados += 1
    db.commit()
    return {"superados": superados, "atualizados": atualizados}


def _regra_out(db, r: RegraQualidadeDado) -> dict:
    ult = db.scalar(select(AvaliacaoQualidade).where(AvaliacaoQualidade.regra_id == r.id).order_by(AvaliacaoQualidade.id.desc()))
    return {"id": r.id, "codigo": r.codigo, "versao": r.versao, "entidade": r.entidade, "campo": r.campo, "tipo": r.tipo,
            "parametro": r.parametro, "descricao": r.descricao, "severidade": r.severidade, "estado": r.estado,
            "criada_por": _nome(db, r.criada_por_id), "publicada_por": _nome(db, r.publicada_por_id), "publicada_em": r.publicada_em,
            "ultima_avaliacao": {"em": ult.executada_em, "total": ult.total, "falhas": ult.falhas} if ult else None}


def _regra(db, id) -> RegraQualidadeDado:
    r = db.get(RegraQualidadeDado, id)
    if r is None:
        raise HTTPException(404, "Regra não encontrada")
    return r


@router.get("/regras-qualidade")
def listar_regras(ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    return [_regra_out(db, r) for r in db.scalars(select(RegraQualidadeDado).order_by(RegraQualidadeDado.codigo, RegraQualidadeDado.versao.desc()))]


@router.post("/regras-qualidade", status_code=201)
def criar_regra(dados: RegraIn, ctx: Contexto = Depends(perm(RECURSO, "regras")), db: Session = Depends(get_db)):
    _validar_regra(dados)
    codigo = dados.codigo.strip().upper()
    anteriores = list(db.scalars(select(RegraQualidadeDado).where(RegraQualidadeDado.codigo == codigo)))
    if any(a.estado == "RASCUNHO" for a in anteriores):
        raise RegraNegocio("Já existe uma versão em rascunho desta regra")
    if anteriores and anteriores[0].entidade != dados.entidade:
        raise RegraNegocio("Nova versão mantém a entidade da regra")
    r = RegraQualidadeDado(codigo=codigo, versao=max((a.versao for a in anteriores), default=0) + 1, entidade=dados.entidade,
                           campo=dados.campo, tipo=dados.tipo, parametro=dados.parametro, descricao=dados.descricao.strip(),
                           severidade=dados.severidade if dados.severidade in ("BAIXA", "MEDIA", "ALTA") else "MEDIA",
                           estado="RASCUNHO", criada_por_id=ctx.usuario.id, criada_em=datetime.now())
    db.add(r)
    db.commit()
    return _regra_out(db, r)


class TesteIn(BaseModel):
    valor: str | None = None


@router.post("/regras-qualidade/{id}/testar")
def testar_regra(id: int, dados: TesteIn, ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    return {"valor": dados.valor, "aprovado": avaliar_valor(_regra(db, id), dados.valor)}


@router.post("/regras-qualidade/{id}/simular")
def simular_regra(id: int, ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    """Roda sobre os cadastros sem gravar avaliação (antes de publicar)."""
    return executar_regra(db, _regra(db, id))


@router.post("/regras-qualidade/{id}/publicar")
def publicar_regra(id: int, ctx: Contexto = Depends(perm(RECURSO, "regras")), db: Session = Depends(get_db)):
    r = _regra(db, id)
    if r.estado != "RASCUNHO":
        raise RegraNegocio("Só rascunho é publicado")
    if ctx.usuario.id == r.criada_por_id:
        raise HTTPException(403, "Quem redigiu a regra não a publica")
    for a in db.scalars(select(RegraQualidadeDado).where(RegraQualidadeDado.codigo == r.codigo, RegraQualidadeDado.estado == "PUBLICADA")):
        a.estado = "SUBSTITUIDA"  # avaliações antigas continuam presas à versão anterior
    r.estado, r.publicada_por_id, r.publicada_em = "PUBLICADA", ctx.usuario.id, datetime.now()
    db.commit()
    return _regra_out(db, r)


@router.post("/regras-qualidade/{id}/desativar")
def desativar_regra(id: int, ctx: Contexto = Depends(perm(RECURSO, "regras")), db: Session = Depends(get_db)):
    r = _regra(db, id)
    if r.estado != "PUBLICADA":
        raise RegraNegocio("Só regra publicada é desativada")
    r.estado = "DESATIVADA"
    db.commit()
    return _regra_out(db, r)


@router.post("/regras-qualidade/{id}/avaliar")
def avaliar_regra(id: int, ctx: Contexto = Depends(perm(RECURSO, "validar")), db: Session = Depends(get_db)):
    r = _regra(db, id)
    if r.estado != "PUBLICADA":
        raise RegraNegocio("Só regra publicada gera avaliação oficial (use simular)")
    res = executar_regra(db, r)
    db.add(AvaliacaoQualidade(regra_id=r.id, executada_em=datetime.now(), total=res["total"], falhas=res["falhas"], amostra=res["amostra"],
                              usuario_id=ctx.usuario.id))
    db.commit()
    return res


@router.get("/regras-qualidade/{codigo}/avaliacoes")
def avaliacoes(codigo: str, ctx: Contexto = Depends(perm(RECURSO, "consultar")), db: Session = Depends(get_db)):
    return [{"id": a.id, "versao_regra": r.versao, "executada_em": a.executada_em, "total": a.total, "falhas": a.falhas}
            for a, r in db.execute(select(AvaliacaoQualidade, RegraQualidadeDado).join(RegraQualidadeDado, RegraQualidadeDado.id == AvaliacaoQualidade.regra_id)
                                   .where(RegraQualidadeDado.codigo == codigo.upper()).order_by(AvaliacaoQualidade.id.desc()).limit(100))]
