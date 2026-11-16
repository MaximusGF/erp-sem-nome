"""Assinaturas eletrônicas com fluxo de signatários e evidências (ERP-0401).

O envelope congela uma versão do documento pelo hash SHA-256. Cada assinatura confere de novo o hash do arquivo
guardado e registra data/hora UTC, IP, navegador, método e, quando ICP-Brasil, o certificado A1 da filial e a
assinatura PKCS#7 destacada (CMS) sobre os bytes do documento. No fluxo sequencial cada signatário só assina depois
dos anteriores. O código de verificação é público: qualquer pessoa confere situação, hash e signatários.

Métodos de verificação:
- LOGIN: signatário interno autenticado no ERP; externo por link secreto com confirmação do nome;
- LINK_CPF: como LOGIN, mas o externo também confirma o CPF cadastrado;
- CERTIFICADO_ICP: todos internos, assinando com o certificado A1 ativo da filial (Fiscal → Certificados).

Assinatura eletrônica avançada/qualificada nos termos da Lei 14.063/2020 e MP 2.200-2/2001 depende do certificado
usado; o sistema guarda as evidências, não emite certificado.
"""
import base64
import secrets
from datetime import date
from hashlib import sha256

from fastapi import HTTPException
from sqlalchemy import select

from app.common import RegraNegocio, cpf_valido, so_digitos
from app.modules.core.models import Usuario
from app.modules.documentos import pdf, pesquisa, service
from app.modules.documentos.models import Documento, Envelope, Signatario

ABERTOS = ("RASCUNHO", "EM_ASSINATURA")


def obter(db, id: int, ctx) -> Envelope:
    env = db.get(Envelope, id)
    if env is None or env.coligada_id != ctx.coligada.id or env.filial_id not in ctx.filiais_ids:
        raise HTTPException(404, "Envelope de assinatura não encontrado")
    return env


def signatarios(db, env) -> list[Signatario]:
    return list(db.scalars(select(Signatario).where(Signatario.envelope_id == env.id)
                           .order_by(Signatario.ordem, Signatario.id)))


def _validar_signatarios(db, ctx, dados) -> list[dict]:
    if not dados.signatarios:
        raise RegraNegocio("Informe ao menos um signatário")
    lista, emails = [], set()
    for i, s in enumerate(dados.signatarios, start=1):
        item = s.model_dump()
        item["ordem"] = item["ordem"] or i
        item["email"] = item["email"].lower()
        if item["email"] in emails:
            raise RegraNegocio(f"Signatário repetido: {item['email']}")
        emails.add(item["email"])
        if item["cpf"]:
            item["cpf"] = so_digitos(item["cpf"])
            if not cpf_valido(item["cpf"]):
                raise RegraNegocio(f"CPF inválido para {item['nome']}")
        if item["canal"] == "INTERNO":
            u = db.get(Usuario, item["usuario_id"]) if item["usuario_id"] else None
            if u is None or not u.ativo:
                raise RegraNegocio(f"Signatário interno {item['nome']} precisa de usuário ativo")
        else:
            item["usuario_id"] = None
            if dados.metodo_verificacao == "CERTIFICADO_ICP":
                raise RegraNegocio("Com certificado ICP-Brasil todos os signatários devem ser internos")
            if dados.metodo_verificacao == "LINK_CPF" and not item["cpf"]:
                raise RegraNegocio(f"O método LINK_CPF exige o CPF do signatário {item['nome']}")
        lista.append(item)
    if dados.fluxo == "SEQUENCIAL" and len({i["ordem"] for i in lista}) != len(lista):
        raise RegraNegocio("No fluxo sequencial cada signatário precisa de uma ordem diferente")
    return lista


def salvar(db, ctx, dados, env: Envelope | None = None) -> Envelope:
    if env and env.estado != "RASCUNHO":
        raise RegraNegocio("Somente envelope em rascunho pode ser alterado")
    if dados.prazo < date.today():
        raise RegraNegocio("O prazo de assinatura não pode estar no passado")
    doc = service.obter(db, dados.documento_id, ctx)
    if doc.estado == "DESCARTADO":
        raise RegraNegocio("Documento descartado não pode ser assinado")
    numero = dados.versao or doc.versao_publicada or doc.versao_atual
    if not numero:
        raise RegraNegocio("Envie o arquivo do documento antes de pedir assinaturas")
    v = service.versao(db, doc, numero)
    service.conteudo_integro(v)
    lista = _validar_signatarios(db, ctx, dados)
    campos = dict(documento_id=doc.id, versao=v.numero, nome_arquivo=v.nome, sha256=v.sha256, titulo=dados.titulo,
                  mensagem=dados.mensagem, fluxo=dados.fluxo, metodo_verificacao=dados.metodo_verificacao,
                  prazo=dados.prazo)
    if env is None:
        env = Envelope(coligada_id=ctx.coligada.id, filial_id=doc.filial_id, criado_por=ctx.usuario.id, **campos)
        db.add(env)
        db.flush()
    else:
        for k, val in campos.items():
            setattr(env, k, val)
        for s in signatarios(db, env):
            db.delete(s)
        db.flush()
    for item in lista:
        db.add(Signatario(envelope_id=env.id, **item))
    db.flush()
    return env


def _doc(db, env) -> Documento:
    return db.get(Documento, env.documento_id)


def enviar(db, ctx, env: Envelope) -> list[dict]:
    """Envia para assinatura; devolve os links secretos dos externos (mostrados uma única vez)."""
    if env.estado != "RASCUNHO":
        raise RegraNegocio("Só envelope em rascunho pode ser enviado")
    if env.prazo < date.today():
        raise RegraNegocio("Prazo de assinatura vencido; ajuste o prazo antes de enviar")
    _conferir_integridade(db, env)
    links = []
    for s in signatarios(db, env):
        if s.canal == "LINK":
            token = secrets.token_urlsafe(24)
            s.token_hash = sha256(token.encode()).hexdigest()
            links.append({"signatario_id": s.id, "nome": s.nome, "email": s.email, "token": token})
    # claude-2 — pentest PT15: 72 bits (era 32), a verificação pública não tem login
    env.codigo_verificacao = "-".join(secrets.token_hex(3).upper() for _ in range(3))
    env.estado, env.enviado_em = "EM_ASSINATURA", service.agora()
    service.evento(db, _doc(db, env), ctx.usuario.id, "ENVIADO_ASSINATURA",
                   f"Envelope #{env.id}; código {env.codigo_verificacao}; SHA-256 {env.sha256}")
    from app.modules.documentos import v10  # claude-2 — V10 (AUT-069): o convite sai por e-mail (se houver SMTP)
    v10.enviar_convites(db, env, links)
    return links


def _conferir_integridade(db, env):
    doc = _doc(db, env)
    if doc is None or doc.estado == "DESCARTADO":
        raise RegraNegocio("Documento descartado: a assinatura não pode prosseguir")
    v = service.versao(db, doc, env.versao)
    conteudo = service.conteudo_integro(v)
    if sha256(conteudo).hexdigest() != env.sha256:
        raise RegraNegocio("Falha de integridade: o arquivo não corresponde ao hash do envelope")
    return conteudo


def liberado(db, env, sig) -> bool:
    if env.fluxo == "PARALELO":
        return True
    return all(s.estado == "ASSINADO" for s in signatarios(db, env) if s.ordem < sig.ordem)


def _pode_assinar(db, env, sig):
    if env.estado != "EM_ASSINATURA":
        raise RegraNegocio(f"Envelope {env.estado.lower().replace('_', ' ')}: não aceita assinaturas")
    if env.prazo < date.today():
        raise RegraNegocio("Prazo de assinatura vencido")
    if sig.estado != "PENDENTE":
        raise RegraNegocio("Este signatário já registrou sua decisão")
    if not liberado(db, env, sig):
        raise RegraNegocio("Fluxo sequencial: aguarde a assinatura dos signatários anteriores")


def _registrar(db, env, sig, metodo, ip, user_agent, certificado=None, cms=None):
    _pode_assinar(db, env, sig)
    conteudo = _conferir_integridade(db, env)
    sig.estado, sig.data, sig.ip, sig.user_agent = "ASSINADO", service.agora(), ip, (user_agent or "")[:255]
    sig.hash_documento, sig.metodo, sig.certificado, sig.assinatura_cms = sha256(conteudo).hexdigest(), metodo, \
        certificado, cms
    db.flush()
    if all(s.estado == "ASSINADO" for s in signatarios(db, env)):
        concluir(db, env)


def concluir(db, env):
    env.estado, env.concluido_em = "CONCLUIDO", service.agora()
    linhas = [["Ordem / papel", "Signatário", "Método e evidências", "Data/hora UTC"]]
    for s in signatarios(db, env):
        evid = f"{s.metodo}; IP {s.ip or '—'}; SHA-256 conferido {s.hash_documento}"
        if s.certificado:
            evid += f"; certificado {s.certificado.get('titular')} série {s.certificado.get('numero_serie')}"
        linhas.append([f"{s.ordem} · {s.papel}", f"{s.nome} <{s.email}>", evid, f"{s.data:%d/%m/%Y %H:%M:%S}"])
    manifesto = pdf.montar(f"Manifesto de assinaturas — {env.titulo}", paragrafos=[
        f"Documento: {env.nome_arquivo} (versão {env.versao})", f"SHA-256 do documento: {env.sha256}",
        f"Fluxo {env.fluxo.lower()}; verificação {env.metodo_verificacao}; enviado em "
        f"{env.enviado_em:%d/%m/%Y %H:%M} UTC; concluído em {env.concluido_em:%d/%m/%Y %H:%M} UTC.",
        f"Código de verificação pública: {env.codigo_verificacao}"],
        tabelas=[("Signatários", linhas)], rodape=f"Verificação {env.codigo_verificacao} · envelope #{env.id}")
    env.manifesto, env.manifesto_sha256 = manifesto, sha256(manifesto).hexdigest()
    service.evento(db, _doc(db, env), env.criado_por, "ASSINATURA_CONCLUIDA",
                   f"Envelope #{env.id}; manifesto SHA-256 {env.manifesto_sha256}")


def _certificado_icp(db, env, conteudo: bytes):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.serialization import Encoding, pkcs7

    from app.modules.fiscal import certificados
    chave, cert, _ = certificados.carregar_para_assinatura(db, env.filial_id)
    registro = certificados.ativo_da_filial(db, env.filial_id)
    try:
        cms = pkcs7.PKCS7SignatureBuilder().set_data(conteudo).add_signer(cert, chave, hashes.SHA256()).sign(
            Encoding.DER, [pkcs7.PKCS7Options.DetachedSignature])
    except Exception as exc:  # noqa: BLE001 - chave sem suporte a PKCS#7 vira erro de negócio
        raise RegraNegocio(f"Não foi possível assinar com o certificado: {exc}") from None
    info = certificados.resumo(registro)
    return ({"titular": info["titular"], "cnpj": info["cnpj"], "emissor": info["emissor"],
             "numero_serie": info["numero_serie"], "valido_ate": info["valido_ate"].isoformat()},
            base64.b64encode(cms).decode())


def assinar_interno(db, ctx, env, ip, user_agent):
    sig = next((s for s in signatarios(db, env) if s.usuario_id == ctx.usuario.id and s.estado == "PENDENTE"), None)
    if sig is None:
        raise RegraNegocio("Você não é signatário pendente deste envelope")
    certificado = cms = None
    if env.metodo_verificacao == "CERTIFICADO_ICP":
        _pode_assinar(db, env, sig)
        certificado, cms = _certificado_icp(db, env, _conferir_integridade(db, env))
    _registrar(db, env, sig, "CERTIFICADO_ICP" if cms else "LOGIN", ip, user_agent, certificado, cms)
    return sig


def por_token(db, token: str) -> tuple[Envelope, Signatario]:
    sig = db.scalar(select(Signatario).where(Signatario.token_hash == sha256(token.encode()).hexdigest()))
    env = db.get(Envelope, sig.envelope_id) if sig else None
    if sig is None or env is None:
        raise HTTPException(404, "Link de assinatura inválido")
    return env, sig


def assinar_externo(db, token, dados, ip, user_agent):
    env, sig = por_token(db, token)
    if " ".join(dados.nome.split()).lower() != " ".join(sig.nome.split()).lower():
        raise RegraNegocio("O nome informado não confere com o signatário convidado")
    if sig.cpf and so_digitos(dados.cpf or "") != sig.cpf:
        raise RegraNegocio("O CPF informado não confere com o cadastrado para este signatário")
    if not dados.aceite:
        raise RegraNegocio("Confirme que leu o documento e concorda em assiná-lo eletronicamente")
    _registrar(db, env, sig, "LINK_CPF" if sig.cpf else "LINK", ip, user_agent)
    return env, sig


def recusar(db, env, sig, motivo, ip):
    if env.estado != "EM_ASSINATURA" or sig.estado != "PENDENTE":
        raise RegraNegocio("Não há assinatura pendente para recusar")
    sig.estado, sig.data, sig.ip, sig.motivo_recusa = "RECUSADO", service.agora(), ip, motivo
    env.estado, env.motivo_encerramento = "RECUSADO", f"Recusado por {sig.nome}: {motivo}"
    service.evento(db, _doc(db, env), env.criado_por, "ASSINATURA_RECUSADA", env.motivo_encerramento)


def cancelar(db, ctx, env, motivo):
    if env.estado not in ABERTOS:
        raise RegraNegocio("Envelope encerrado não pode ser cancelado")
    if env.criado_por != ctx.usuario.id and not ctx.usuario.admin:
        raise RegraNegocio("Somente quem criou o envelope pode cancelá-lo")
    env.estado, env.motivo_encerramento = "CANCELADO", motivo
    for s in signatarios(db, env):
        s.token_hash = None  # links deixam de funcionar
    if env.enviado_em:
        service.evento(db, _doc(db, env), ctx.usuario.id, "ASSINATURA_CANCELADA", motivo)


def _mascarar_email(email: str) -> str:
    nome, _, dominio = email.partition("@")
    return f"{nome[:2]}***@{dominio}"


def verificar(db, codigo: str, sha: str | None, ip: str | None) -> dict:
    env = db.scalar(select(Envelope).where(Envelope.codigo_verificacao == codigo.strip().upper()))
    if env is None:
        raise HTTPException(404, "Código de verificação não encontrado")
    pesquisa.registrar(db, coligada_id=env.coligada_id, usuario_id=None, recurso="ASSINATURA",
                       operacao="VERIFICACAO_PUBLICA", documento_id=env.documento_id,
                       referencia=f"Envelope {env.id}", ip=ip)
    return {"codigo": env.codigo_verificacao, "titulo": env.titulo, "estado": env.estado,
            "documento": env.nome_arquivo, "sha256": env.sha256, "enviado_em": env.enviado_em,
            "concluido_em": env.concluido_em, "manifesto_sha256": env.manifesto_sha256,
            "confere": (sha.strip().lower() == env.sha256) if sha else None,
            "signatarios": [{"ordem": s.ordem, "nome": s.nome, "email": _mascarar_email(s.email), "papel": s.papel,
                             "estado": s.estado, "data": s.data, "metodo": s.metodo,
                             "certificado": (s.certificado or {}).get("titular")} for s in signatarios(db, env)]}


def saida(db, env, detalhe=True) -> dict:
    dados = {c.name: getattr(env, c.name) for c in env.__table__.columns if c.name != "manifesto"}
    sigs = signatarios(db, env)
    dados["assinados"] = sum(1 for s in sigs if s.estado == "ASSINADO")
    dados["total_signatarios"] = len(sigs)
    if detalhe:
        dados["signatarios"] = [{c.name: getattr(s, c.name) for c in s.__table__.columns if c.name != "token_hash"}
                                | {"liberado": env.estado == "EM_ASSINATURA" and s.estado == "PENDENTE"
                                   and liberado(db, env, s)} for s in sigs]
    return dados
