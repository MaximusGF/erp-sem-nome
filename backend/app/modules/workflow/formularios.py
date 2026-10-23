"""Designer de formulários (ERP-0344): definição de campos e validação das respostas no servidor.

Publicar cria uma versão nova; respostas antigas continuam apontando para a versão em que foram preenchidas.
"""
import json
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common import RegraNegocio
from app.modules.workflow.models import FormularioDinamico, RespostaFormulario

TIPOS = ("texto", "texto_longo", "numero", "moeda", "data", "lista", "check", "email", "cpf_cnpj")


def validar_definicao(campos: list[dict]) -> list[dict]:
    if not campos:
        raise RegraNegocio("Formulário sem campos")
    nomes = set()
    limpos = []
    for c in campos:
        nome = str(c.get("nome") or "").strip()
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", nome):
            raise RegraNegocio(f"Nome de campo inválido '{nome}': use minúsculas, números e _")
        if nome in nomes:
            raise RegraNegocio(f"Campo '{nome}' repetido")
        nomes.add(nome)
        tipo = c.get("tipo")
        if tipo not in TIPOS:
            raise RegraNegocio(f"Tipo '{tipo}' inválido no campo {nome}")
        opcoes = [str(o).strip() for o in (c.get("opcoes") or []) if str(o).strip()]
        if tipo == "lista" and len(opcoes) < 2:
            raise RegraNegocio(f"Campo de lista '{nome}' precisa de ao menos duas opções")
        limpos.append({"nome": nome, "rotulo": str(c.get("rotulo") or nome)[:80], "tipo": tipo,
                       "obrigatorio": bool(c.get("obrigatorio")), "opcoes": opcoes,
                       "minimo": c.get("minimo"), "maximo": c.get("maximo"), "ajuda": c.get("ajuda")})
    return limpos


def publicar(db: Session, codigo: str, nome: str, descricao: str | None, campos: list[dict]) -> FormularioDinamico:
    limpos = validar_definicao(campos)
    ultima = db.scalar(select(func.max(FormularioDinamico.versao)).where(FormularioDinamico.codigo == codigo)) or 0
    for antigo in db.scalars(select(FormularioDinamico).where(FormularioDinamico.codigo == codigo,
                                                              FormularioDinamico.ativo)):
        antigo.ativo = False
    f = FormularioDinamico(codigo=codigo, versao=ultima + 1, nome=nome, descricao=descricao,
                           campos=json.dumps(limpos, ensure_ascii=False), ativo=True)
    db.add(f)
    db.flush()
    return f


def _cpf_cnpj_valido(numero: str) -> bool:
    from app.common import cnpj_valido, cpf_valido
    return cpf_valido(numero) if len(numero) == 11 else cnpj_valido(numero) if len(numero) == 14 else False


def validar_resposta(form: FormularioDinamico, dados: dict) -> dict:
    erros, limpo = [], {}
    for c in json.loads(form.campos):
        valor = dados.get(c["nome"])
        vazio = valor in (None, "", []) or (c["tipo"] == "check" and valor is False and c["obrigatorio"])
        if vazio:
            if c["obrigatorio"]:
                erros.append(f"{c['rotulo']}: obrigatório")
            continue
        try:
            if c["tipo"] in ("numero", "moeda"):
                n = Decimal(str(valor).replace(",", "."))
                if c.get("minimo") is not None and n < Decimal(str(c["minimo"])):
                    erros.append(f"{c['rotulo']}: mínimo {c['minimo']}")
                if c.get("maximo") is not None and n > Decimal(str(c["maximo"])):
                    erros.append(f"{c['rotulo']}: máximo {c['maximo']}")
                limpo[c["nome"]] = str(n)
            elif c["tipo"] == "data":
                limpo[c["nome"]] = date.fromisoformat(str(valor)).isoformat()
            elif c["tipo"] == "lista":
                if str(valor) not in c["opcoes"]:
                    erros.append(f"{c['rotulo']}: escolha uma das opções")
                limpo[c["nome"]] = str(valor)
            elif c["tipo"] == "check":
                limpo[c["nome"]] = bool(valor)
            elif c["tipo"] == "email":
                if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", str(valor)):
                    erros.append(f"{c['rotulo']}: e-mail inválido")
                limpo[c["nome"]] = str(valor)
            elif c["tipo"] == "cpf_cnpj":
                numero = "".join(ch for ch in str(valor) if ch.isdigit())
                if not _cpf_cnpj_valido(numero):
                    erros.append(f"{c['rotulo']}: CPF/CNPJ inválido")
                limpo[c["nome"]] = numero
            else:
                texto = str(valor)
                limite = int(c["maximo"]) if c.get("maximo") else (2000 if c["tipo"] == "texto_longo" else 200)
                if len(texto) > limite:
                    erros.append(f"{c['rotulo']}: até {limite} caracteres")
                limpo[c["nome"]] = texto
        except (InvalidOperation, ValueError):
            erros.append(f"{c['rotulo']}: valor inválido")
    if erros:
        raise RegraNegocio("; ".join(erros))
    return limpo


def responder(db: Session, form: FormularioDinamico, dados: dict, documento_tipo: str | None,
              documento_id: int | None, usuario_id: int | None) -> RespostaFormulario:
    if not form.ativo:
        raise RegraNegocio("Formulário substituído por uma versão mais nova")
    r = RespostaFormulario(formulario_id=form.id, documento_tipo=documento_tipo, documento_id=documento_id,
                           dados=json.dumps(validar_resposta(form, dados), ensure_ascii=False), usuario_id=usuario_id)
    db.add(r)
    db.flush()
    return r
