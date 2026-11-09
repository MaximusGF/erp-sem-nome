"""Popula o sistema com dados para o teste manual de todos os fluxos, do início ao fim.

Tudo passa pela API (as mesmas regras das telas), com usuários de teste próprios. Cada fluxo deixa
registros **em várias etapas** — um esperando aprovação, outro aprovado, outro concluído — para que o
teste manual possa seguir de qualquer ponto. Nada é apagado; rodar de novo pula o que já foi criado.

Não transmite nada para fora: não emite NF-e na SEFAZ, não envia e-mail de cobrança nem chama bancos.

Uso (no container):
    docker compose exec -T backend python - < tools/popular_testes.py
    Em outra empresa/filial: CARGA_COLIGADA=<id> CARGA_FILIAL=<id> python tools/popular_testes.py
    (a etapa "Base da empresa" cria o que a empresa nova ainda não tem: plano de contas, contas, locais de estoque;
    os acessos dos usuários de teste são somados aos que eles já têm nas outras empresas)
Usuários criados (senha de todos: Teste@2026):
    carga.testes@erp.local (administrador da carga), consultor@teste.local, vendedor@teste.local,
    comprador@teste.local, aprovador@teste.local, financeiro@teste.local, rh@teste.local,
    rh.desenvolvimento@teste.local, avaliador@teste.local, gestor.obra@teste.local, carina@teste.local (PDI)
    e, em cada módulo, quatro níveis: analista.<modulo>, gestor.<modulo>, gerente.<modulo> e diretor.<modulo>
    @teste.local (módulos: administracao, cadastros, comercial, compras, estoque, fiscal, financeiro, contabil,
    patrimonio, rh, qualidade, projetos, producao, manutencao, engenharia, expansao, inteligencia, juridico)
"""
import json
import os
import re
import secrets
import sys
import traceback
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent) if "__file__" in globals() else "/app")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import func, select  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.core.models import Usuario  # noqa: E402
from app.security import hash_password  # noqa: E402

SENHA = "Teste@2026"  # usuários de teste (não administradores)
SENHA_CARGA = secrets.token_urlsafe(24) + "aA1!"  # administrador da carga: aleatória e desativado ao terminar
CARGA = "carga.testes@erp.local"
APROVADOR_CARGA = "carga.aprovador@erp.local"  # aprova o que a carga pede; também desativado ao terminar
HOJE = date.today()
API = "/api"
RESUMO: list[tuple[str, str, str]] = []


def d(dias: int = 0) -> str:
    return str(HOJE + timedelta(days=dias))


def proximo_util(dias: int) -> str:
    alvo = HOJE + timedelta(days=dias)
    while alvo.weekday() >= 5:
        alvo += timedelta(days=1)
    return str(alvo)


def cnpj(base12: str) -> str:
    def dv(n):
        pesos = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2][-len(n):]
        r = sum(int(a) * b for a, b in zip(n, pesos)) % 11
        return "0" if r < 2 else str(11 - r)
    d1 = dv(base12)
    return base12 + d1 + dv(base12 + d1)


def cpf(base9: str) -> str:
    def dv(n):
        s = sum(int(a) * b for a, b in zip(n, range(len(n) + 1, 1, -1))) % 11
        return "0" if s < 2 else str(11 - s)
    d1 = dv(base9)
    return base9 + d1 + dv(base9 + d1)


class Falha(Exception):
    pass


class Api:
    """Cliente HTTP da carga: cada usuário tem a sua sessão (login de verdade)."""

    def __init__(self):
        self.http = TestClient(app, raise_server_exceptions=False)
        self.tokens: dict[str, str] = {}
        self.como = "carga.testes@erp.local"

    def login(self, email: str) -> None:
        senha = SENHA_CARGA if email in (CARGA, APROVADOR_CARGA) else SENHA
        r = self.http.post(f"{API}/auth/login", data={"username": email, "password": senha})
        if r.status_code != 200:
            raise Falha(f"login {email}: {r.status_code} {r.text[:300]}")
        self.tokens[email] = r.json()["access_token"]

    def _req(self, metodo: str, caminho: str, esperado=(200, 201, 204), usuario: str | None = None, **kw):
        email = usuario or self.como
        if email not in self.tokens:
            self.login(email)
        cab = {"Authorization": f"Bearer {self.tokens[email]}", **ALVO_CABECALHOS, **kw.pop("cabecalhos", {})}
        r = self.http.request(metodo, f"{API}{caminho}", headers=cab, **kw)
        if r.status_code == 401 and email in self.tokens:  # sessão expirada: entra de novo
            self.login(email)
            cab["Authorization"] = f"Bearer {self.tokens[email]}"
            r = self.http.request(metodo, f"{API}{caminho}", headers=cab, **kw)
        if esperado and r.status_code not in esperado:
            raise Falha(f"{metodo} {caminho} [{email}] -> {r.status_code}: {r.text[:400]}")
        if r.status_code == 204 or not r.content:
            return None
        try:
            return r.json()
        except json.JSONDecodeError:
            return r.text

    def get(self, caminho, **kw):
        return self._req("GET", caminho, **kw)

    def post(self, caminho, corpo=None, **kw):
        return self._req("POST", caminho, json=corpo, **kw)

    def put(self, caminho, corpo=None, **kw):
        if re.fullmatch(r"/usuarios/\d+/acessos", caminho) and corpo and "acessos" in corpo:
            corpo = _somar_acessos(caminho, corpo)
        return self._req("PUT", caminho, json=corpo, **kw)

    def patch(self, caminho, corpo=None, **kw):
        return self._req("PATCH", caminho, json=corpo, **kw)


api = Api()
CTX: dict = {}  # ids que as etapas compartilham
ALVO_CABECALHOS: dict[str, str] = {}  # empresa e filial de destino, em toda chamada
CARINA = ["carina@teste.local"]  # colaboradora do PDI: um usuário só se liga a um funcionário, então uma por empresa


def _somar_acessos(caminho: str, corpo: dict) -> dict:
    """Troca só os acessos da empresa de destino; os das outras empresas ficam como estão."""
    atual = api.get(caminho)
    destino = {a["coligada_id"] for a in corpo["acessos"]}
    outros = [a for a in atual.get("acessos", []) if a["coligada_id"] not in destino]
    return {"acessos": outros + corpo["acessos"], "filiais": sorted(set(atual.get("filiais", [])) | set(corpo.get("filiais", [])))}


def _por_empresa(digitos: str) -> str:
    """Documento de teste diferente em cada empresa (CPF e PIS são únicos no sistema); a primeira mantém o original."""
    col = int(CTX.get("coligada") or 1)
    return digitos if col == 1 else (str(col % 10) + digitos[1:]) if digitos[0] != str(col % 10) else ("9" + digitos[1:])


def definir_alvo() -> None:
    """Empresa e filial onde a carga entra (CARGA_COLIGADA / CARGA_FILIAL); sem elas, a primeira de cada."""
    coligadas = api.get("/coligadas")
    col = os.getenv("CARGA_COLIGADA", "").strip()
    c = next((x for x in coligadas if str(x["id"]) == col or x.get("cnpj") == col), None) if col else coligadas[0]
    if c is None:
        raise Falha(f"coligada {col} não encontrada")
    ALVO_CABECALHOS["X-Coligada-Id"] = str(c["id"])
    filiais = [f for f in api.get("/filiais") if f["coligada_id"] == c["id"]]
    fil = os.getenv("CARGA_FILIAL", "").strip()
    f = next((x for x in filiais if str(x["id"]) == fil), None) if fil else (filiais[0] if filiais else None)
    if f is None:
        raise Falha(f"filial {fil or '(nenhuma)'} da coligada {c['id']} não encontrada")
    ALVO_CABECALHOS["X-Filial-Id"] = str(f["id"])
    CTX["coligada"], CTX["filial"], CTX["filial_dados"] = c["id"], f["id"], f
    CARINA[0] = "carina@teste.local" if c["id"] == 1 else f"carina.c{c['id']}@teste.local"
    print(f"[ALVO] coligada {c['id']} — {c['razao_social']} · filial {f['id']} — {f['razao_social']} ({f['cidade']}/{f['uf']})", flush=True)


def etapa(nome: str):
    def deco(fn):
        def rodar():
            try:
                detalhe = fn() or ""
                RESUMO.append(("OK", nome, str(detalhe)))
                print(f"[OK]   {nome} {detalhe}", flush=True)
            except Exception as exc:  # noqa: BLE001 — uma etapa com erro não impede as outras
                RESUMO.append(("ERRO", nome, str(exc)[:600]))
                print(f"[ERRO] {nome}: {str(exc)[:600]}", flush=True)
                if not isinstance(exc, Falha):
                    traceback.print_exc()
        rodar.__name__ = fn.__name__
        ETAPAS.append(rodar)
        return rodar
    return deco


ETAPAS: list = []


def por(lista, campo, valor):
    for x in lista:
        if x.get(campo) == valor:
            return x
    return None


def lista(caminho):
    r = api.get(caminho)
    if isinstance(r, dict):
        for chave in ("itens", "linhas", "dados", "resultados"):
            if chave in r and isinstance(r[chave], list):
                return r[chave]
    return r


# ---- 0. administrador da carga e usuários de teste ------------------------------------------

def garantir_admin_da_carga(ativo: bool = True) -> None:
    with SessionLocal() as db:
        for email, nome in ((CARGA, "Carga de testes"), (APROVADOR_CARGA, "Carga de testes — aprovador")):
            u = db.scalar(select(Usuario).where(Usuario.email == email))
            if u is None:
                u = Usuario(nome=nome, email=email, admin=True, trocar_senha=False, senha_hash="")
                db.add(u)
            u.senha_hash, u.ativo, u.trocar_senha = hash_password(SENHA_CARGA), ativo, False
        db.commit()


USUARIOS = {
    # e-mail: (nome, {sistema: [(recurso, ações)]})
    "consultor@teste.local": ("Carla Consultora", {
        "COMERCIAL": [("CML_DOSSIES", ["consultar", "incluir", "alterar"]),
                      ("CML_FORMALIZACOES", ["consultar", "incluir", "alterar", "enviar"]),
                      ("CML_PENDENCIAS", ["consultar", "incluir", "alterar"])]}),
    "vendedor@teste.local": ("Vitor Vendedor", {
        "COMERCIAL": [("MOV_VENDA", ["consultar", "incluir", "alterar"]), ("CRM_LEADS", ["consultar", "incluir", "alterar"]),
                      ("CRM_OPORTUNIDADES", ["consultar", "incluir", "alterar"])]}),
    "comprador@teste.local": ("Clara Compradora", {
        "COMPRAS": [("MOV_COMPRA", ["consultar", "incluir", "alterar"]),
                    ("CMP_COTACOES", ["consultar", "incluir", "alterar", "emitir"])]}),
    "aprovador@teste.local": ("Augusto Aprovador", {
        "COMPRAS": [("MOV_COMPRA", ["consultar", "aprovar"]), ("CMP_COTACOES", ["consultar", "aprovar"])],
        "COMERCIAL": [("MOV_VENDA", ["consultar", "aprovar"])]}),
    "financeiro@teste.local": ("Fernanda Financeiro", {
        "FINANCEIRO": [("FIN_TITULOS", ["consultar", "incluir", "alterar", "baixar"])]}),
    "rh@teste.local": ("Roberto RH", {
        "RH": [("RH_FOLHA", ["consultar", "calcular", "fechar"])]}),
}


@etapa("Base da empresa: plano de contas, parâmetros, caixa e banco, locais de estoque e alíquota da UF")
def base_empresa():
    """Empresa criada pela tela começa vazia. Cria só o que falta, a partir do modelo do sistema (o mesmo da demonstração)."""
    from decimal import Decimal as D
    from app.modules.contabil import service as contabil
    from app.modules.contabil.models import ParametroContabil, PlanoConta
    from app.modules.estoque.models import LocalEstoque
    from app.modules.financeiro.models import ContaBancaria, ParametroFinanceiro
    from app.modules.fiscal.models import AliquotaUF
    from app.seed import PARAMETROS, PLANO_CONTAS
    col, fil, fd = CTX["coligada"], CTX["filial"], CTX["filial_dados"]
    feitos = []
    with SessionLocal() as db:
        contas = {c.codigo: c for c in db.scalars(select(PlanoConta).where(PlanoConta.coligada_id == col))}
        if not contas:
            for cod, desc, tipo, nat, grupo, dre in PLANO_CONTAS:
                c = PlanoConta(coligada_id=col, codigo=cod, descricao=desc, tipo="SINTETICA" if tipo == "S" else "ANALITICA",
                               natureza="DEVEDORA" if nat == "D" else "CREDORA", grupo=grupo, grupo_dre=dre)
                db.add(c)
                contas[cod] = c
            db.flush()
            feitos.append(f"plano de contas ({len(contas)} contas)")
        if not db.scalar(select(func.count()).select_from(ParametroContabil).where(ParametroContabil.coligada_id == col)):
            for chave, cod in PARAMETROS.items():
                db.add(ParametroContabil(coligada_id=col, chave=chave, conta_id=contas[cod].id))
            feitos.append("parâmetros contábeis")
        if not db.scalar(select(func.count()).select_from(ParametroFinanceiro).where(ParametroFinanceiro.coligada_id == col)):
            db.add(ParametroFinanceiro(coligada_id=col, juros_mes_padrao=D("1"), multa_padrao=D("2"), dias_carencia_padrao=0))
            feitos.append("parâmetros financeiros")
        if not db.scalar(select(func.count()).select_from(LocalEstoque).where(LocalEstoque.filial_id == fil)):
            db.add_all([LocalEstoque(filial_id=fil, codigo="01", descricao="Depósito"),
                        LocalEstoque(filial_id=fil, codigo="02", descricao="Loja")])
            feitos.append("locais de estoque")
        if not db.scalar(select(func.count()).select_from(ContaBancaria).where(ContaBancaria.coligada_id == col)):
            db.add_all([ContaBancaria(coligada_id=col, filial_id=fil, tipo="CAIXA", descricao="Caixa", saldo_inicial=D("1000"),
                                      conta_contabil_id=contas["1.1.01.001"].id),
                        ContaBancaria(coligada_id=col, filial_id=fil, descricao="Banco do Brasil", codigo_banco="001",
                                      agencia="1234", conta="56789-0", saldo_inicial=D("25000"),
                                      conta_contabil_id=contas["1.1.01.002"].id)])
            db.flush()
            contabil.lancar(db, filial_id=fil, data=HOJE.replace(month=1, day=1), historico="Saldo de abertura (carga de testes)",
                            partidas=[contabil.PartidaDados(contas["1.1.01.001"].id, "D", D("1000")),
                                      contabil.PartidaDados(contas["1.1.01.002"].id, "D", D("25000")),
                                      contabil.PartidaDados(contas["3.1.01"].id, "C", D("26000"))])
            feitos.append("caixa e banco com saldo de abertura")
        uf = fd.get("uf")
        if uf and not db.scalar(select(func.count()).select_from(AliquotaUF).where(AliquotaUF.uf == uf)):
            db.add(AliquotaUF(uf=uf, aliquota_interna=D("20") if uf == "AM" else D("18"), fcp=D("0"), difal_base_dupla=True))
            feitos.append(f"alíquota interna de {uf}")
        # padrões de cada empresa (escala de proficiência, catálogos da engenharia), sem esperar o servidor reiniciar
        from app.modules.desenvolvimento.padroes import garantir_padroes as padroes_desenvolvimento
        from app.modules.engenharia.regras import garantir_padroes as padroes_engenharia
        padroes_engenharia(db)
        padroes_desenvolvimento(db)
        db.commit()
    return f"({', '.join(feitos) or 'já existia'})"


@etapa("Usuários e perfis de teste")
def usuarios():
    from app.modules.seguranca.recursos import RECURSOS
    coligada = CTX["coligada"]
    existentes = {u["email"]: u for u in lista("/usuarios")}
    perfis = {(p["sistema"], p["codigo"]): p for p in lista("/perfis")}
    criados = 0
    for i, (email, (nome, sistemas)) in enumerate(USUARIOS.items()):
        acessos = []
        for sistema, permissoes in sistemas.items():
            permissoes = [(r, [a for a in acoes if a in RECURSOS.get(r, ("", "", ()))[2]])
                          for r, acoes in permissoes if r in RECURSOS]
            codigo = f"TST{i:02d}{sistema[:3]}"
            perfil = perfis.get((sistema, codigo)) or api.post("/perfis", {
                "sistema": sistema, "codigo": codigo, "nome": f"Teste — {nome} ({sistema.lower()})",
                "permissoes": [{"recurso": r, "acoes": a} for r, a in permissoes if a]})
            acessos.append({"coligada_id": coligada, "sistema": sistema, "perfil_id": perfil["id"], "supervisor": False})
        u = existentes.get(email)
        if u is None:
            u = api.post("/usuarios", {"nome": nome, "email": email, "senha": SENHA, "admin": False, "trocar_senha": False})
            criados += 1
        api.put(f"/usuarios/{u['id']}/acessos", {"acessos": acessos, "filiais": []})
        CTX.setdefault("usuarios", {})[email] = u["id"]
    return f"({criados} novos, {len(USUARIOS)} no total)"


# ---- usuários por nível em cada módulo -----------------------------------------------------------
# Quatro níveis por sistema, do menor para o maior: analista (registra e executa), gestor (também confere,
# cancela e exclui), gerente (também aprova, autoriza, homologa e publica) e diretor (tudo do sistema, inclusive
# fechar, reabrir, estornar e ver todos). Nenhum é administrador: a segregação vale para todos.

MODULOS_NIVEIS = {
    # sistema: (trecho do e-mail, nome do módulo)
    "GLOBAIS": ("administracao", "Administração e governança"), "CADASTROS": ("cadastros", "Cadastros"),
    "COMERCIAL": ("comercial", "Comercial e serviços"), "COMPRAS": ("compras", "Compras"),
    "ESTOQUE": ("estoque", "Estoque e logística"), "FISCAL": ("fiscal", "Fiscal"),
    "FINANCEIRO": ("financeiro", "Financeiro e tesouraria"), "CONTABIL": ("contabil", "Contabilidade e controladoria"),
    "PATRIMONIO": ("patrimonio", "Patrimônio"), "RH": ("rh", "RH e folha"), "QUALIDADE": ("qualidade", "Qualidade"),
    "PROJETOS": ("projetos", "Projetos e obras"), "PRODUCAO": ("producao", "Produção"),
    "MANUTENCAO": ("manutencao", "Manutenção"), "ENGENHARIA": ("engenharia", "Engenharia de projetos"),
    "EXPANSAO": ("expansao", "Expansão (marketing, showroom, PLM, PMO, TI)"),
    "INTELIGENCIA": ("inteligencia", "IJP Intelligence"), "JURIDICO": ("juridico", "Jurídico e contratos"),
}
NIVEIS = ("analista", "gestor", "gerente", "diretor")
NOME_NIVEL = {"analista": "Analista", "gestor": "Gestor", "gerente": "Gerente", "diretor": "Diretor"}
ACOES_DECIDE = {"aprovar", "autorizar", "homologar", "validar", "publicar", "decidir", "liberar", "reprovar",
                "rejeitar", "recusar", "aceitar", "aceite", "revalidar", "parecer", "adjudicar", "conceder",
                "efetivar", "firmar", "ativar", "escalonar", "assinar", "pactuar"}
ACOES_CONFERE = {"conferir", "verificar", "avaliar", "inspecionar", "revisar", "analisar", "triar"}
ACOES_EXCLUI = {"excluir", "cancelar"}
ACOES_DIRETORIA = {"fechar", "reabrir", "estornar", "encerrar", "reverter", "revogar", "bloquear", "inativar",
                   "suspender", "ver_todos", "regras", "administrar", "gerenciar", "redefinir", "rotacionar",
                   "restaurar", "implantar", "transmitir", "pagar", "selar", "consolidar", "provisionar",
                   "retificar", "inutilizar", "conectar", "integrar", "custo"}
# Dados sensíveis e administração de acessos ficam com o diretor (e, no caso dos acessos, só consulta abaixo dele)
SO_DIRETOR = {"RH_SST_MEDICO"}
SO_CONSULTA_ABAIXO = ("SEG_", "CFG_COLIGADAS", "CFG_FILIAIS")
# Engenharia já tem papéis próprios (agenda, conferência, gerência): os níveis usam os perfis nativos
ENGENHARIA_NATIVO = {"analista": "CONSULTOR", "gestor": "LIDER", "gerente": "GERENTE", "diretor": "MASTER"}
# Base comum (sistema GLOBAIS) para quem é de outro módulo: painel, tarefas, solicitações e relatórios
BASE_GLOBAL = {
    "operacao": {"PAINEL": ("consultar",), "WKF_TAREFAS": ("consultar",), "POR_SOLICITACOES": ("consultar", "incluir", "alterar", "enviar"),
                 "RELATORIOS": ("consultar", "exportar"), "PLT_LINHA_TEMPO": ("consultar",), "CORP_POLITICAS": ("consultar",)},
    "decisao": {"PAINEL": ("consultar",), "WKF_TAREFAS": ("consultar", "aprovar", "escalonar"),
                "WKF_DELEGACOES": ("consultar", "incluir", "alterar"),
                "POR_SOLICITACOES": ("consultar", "incluir", "alterar", "enviar"), "RELATORIOS": ("consultar", "exportar"),
                "PLT_LINHA_TEMPO": ("consultar",), "CORP_POLITICAS": ("consultar",), "CUBOS": ("consultar", "executar")},
}


def acoes_do_nivel(recurso: str, acoes: tuple, nivel: str) -> list[str]:
    if recurso in SO_DIRETOR and nivel != "diretor":
        return []
    if recurso.startswith(SO_CONSULTA_ABAIXO) and nivel != "diretor":
        return ["consultar"] if "consultar" in acoes else []
    if nivel == "diretor":
        return list(acoes)
    especiais = ACOES_DECIDE | ACOES_CONFERE | ACOES_EXCLUI | ACOES_DIRETORIA
    permitidas = {a for a in acoes if a not in especiais}
    if nivel in ("gestor", "gerente"):
        permitidas |= {a for a in acoes if a in ACOES_EXCLUI | ACOES_CONFERE}
    if nivel == "gerente":
        permitidas |= {a for a in acoes if a in ACOES_DECIDE}
    return [a for a in acoes if a in permitidas]


def garantir_perfil(perfis: dict, sistema: str, codigo: str, nome: str, permissoes: list[tuple[str, list[str]]]) -> dict:
    corpo = {"sistema": sistema, "codigo": codigo, "nome": nome[:80],
             "permissoes": [{"recurso": r, "acoes": a} for r, a in permissoes if a]}
    existente = perfis.get((sistema, codigo))
    if existente is None:
        perfis[(sistema, codigo)] = api.post("/perfis", corpo)
    else:  # mantém o perfil em dia com recursos novos a cada carga
        api.put(f"/perfis/{existente['id']}", corpo)
    return perfis[(sistema, codigo)]


@etapa("Usuários por nível em cada módulo (analista, gestor, gerente, diretor)")
def usuarios_por_nivel():
    from app.modules.seguranca.recursos import RECURSOS, SISTEMAS
    coligada = CTX["coligada"]
    existentes = {u["email"]: u for u in lista("/usuarios")}
    perfis = {(p["sistema"], p["codigo"]): p for p in lista("/perfis")}
    base = {chave: garantir_perfil(perfis, "GLOBAIS", f"NIV_BASE_{chave[:4].upper()}",
                                   f"Teste — base comum ({'aprova tarefas' if chave == 'decisao' else 'operação'})",
                                   [(r, [x for x in a if x in RECURSOS[r][2]]) for r, a in acoes.items() if r in RECURSOS])
            for chave, acoes in BASE_GLOBAL.items()}
    criados, falhas = 0, []
    for sistema, (trecho, modulo) in MODULOS_NIVEIS.items():
        if sistema not in SISTEMAS:
            falhas.append(f"{sistema}: sistema não cadastrado")
            continue
        recursos = [(r, v[2]) for r, v in RECURSOS.items() if v[0] == sistema]
        for nivel in NIVEIS:
            if sistema == "ENGENHARIA":
                perfil = perfis.get(("ENGENHARIA", f"ENG_{ENGENHARIA_NATIVO[nivel]}"))
            else:
                perfil = garantir_perfil(perfis, sistema, f"NIV_{nivel.upper()}"[:15],
                                         f"{NOME_NIVEL[nivel]} — {modulo}",
                                         [(r, acoes_do_nivel(r, a, nivel)) for r, a in recursos])
            if perfil is None:
                falhas.append(f"{sistema}/{nivel}: perfil não encontrado")
                continue
            acessos = [{"coligada_id": coligada, "sistema": sistema, "perfil_id": perfil["id"], "supervisor": False}]
            if sistema != "GLOBAIS":
                b = base["decisao" if nivel in ("gerente", "diretor") else "operacao"]
                acessos.append({"coligada_id": coligada, "sistema": "GLOBAIS", "perfil_id": b["id"], "supervisor": False})
            email = f"{nivel}.{trecho}@teste.local"
            try:
                u = existentes.get(email)
                if u is None:
                    u = api.post("/usuarios", {"nome": f"{NOME_NIVEL[nivel]} de {modulo} (teste)"[:80], "email": email,
                                               "senha": SENHA, "admin": False, "trocar_senha": False})
                    criados += 1
                api.put(f"/usuarios/{u['id']}/acessos", {"acessos": acessos, "filiais": []})
                CTX.setdefault("usuarios", {})[email] = u["id"]
            except Exception as exc:  # noqa: BLE001 — um conflito de segregação não impede os demais
                falhas.append(f"{email}: {str(exc)[:160]}")
    total = len(MODULOS_NIVEIS) * len(NIVEIS)
    if falhas:
        raise Falha(f"{criados} novos de {total}; falhas: " + " | ".join(falhas[:8]))
    return f"({criados} novos, {total} no total: <nivel>.<modulo>@teste.local)"


# ---- 1. cadastros -----------------------------------------------------------------------------

CLIENTES = [
    # (nome, documento, pessoa, uf, cidade, ibge, extra)
    ("Construtora Horizonte Ltda", cnpj("451230980001"), "J", "AM", "Manaus", "1302603",
     {"inscricao_estadual": None, "contribuinte_icms": 9, "limite_credito": 150000}),
    ("Residencial Ponta Negra SPE Ltda", cnpj("562340910001"), "J", "AM", "Manaus", "1302603",
     {"contribuinte_icms": 9, "limite_credito": 300000}),
    ("Helena Costa Araújo", cpf("390533447"), "F", "AM", "Manaus", "1302603", {"limite_credito": 60000}),
    ("Ricardo Mendes Farias", cpf("714602269"), "F", "SP", "São Paulo", "3550308", {"limite_credito": 80000}),
    ("Juliana Prado Lima", cpf("852147963"), "F", "MG", "Belo Horizonte", "3106200", {"limite_credito": 40000}),
    ("Clínica Bem Viver Ltda", cnpj("673450120001"), "J", "RJ", "Rio de Janeiro", "3304557",
     {"contribuinte_icms": 9, "limite_credito": 90000}),
    ("Cliente Bloqueado Teste Ltda", cnpj("784560230001"), "J", "AM", "Manaus", "1302603",
     {"contribuinte_icms": 9, "limite_credito": 1000}),
]
FORNECEDORES = [
    ("Bontempo Indústria de Móveis Ltda", cnpj("895670340001"), "RS", "Bento Gonçalves", "4302105"),
    ("Madeireira Amazonas Ltda", cnpj("906780450001"), "AM", "Manaus", "1302603"),
    ("Ferragens Norte Distribuidora Ltda", cnpj("117890560001"), "AM", "Manaus", "1302603"),
    ("Iluminação LED Brasil Ltda", cnpj("228901670001"), "SP", "São Paulo", "3550308"),
]
PRODUTOS = [
    # (código, descrição, unidade, ncm, preço de venda)
    ("T100", "Chapa MDF 18mm branco TX 2,75x1,85", "UN", "44111492", 420.00),
    ("T101", "Chapa MDF 15mm carvalho 2,75x1,85", "UN", "44111492", 465.00),
    ("T102", "Dobradiça 35mm com amortecedor", "UN", "83021000", 18.90),
    ("T103", "Corrediça telescópica 450mm (par)", "PAR", "83024200", 64.50),
    ("T104", "Perfil de LED 2m com fita 3000K", "UN", "94054090", 189.00),
    ("T105", "Puxador cava alumínio 3m", "UN", "83024200", 98.00),
    ("T106", "Cola de contato 2,8kg", "UN", "35069190", 79.00),
]


@etapa("Cadastros: clientes, fornecedores, transportadora e produtos")
def cadastros():
    existentes = {p["cpf_cnpj"]: p for p in lista("/cadastros/parceiros")}
    CTX["clientes"], CTX["fornecedores"] = [], []
    for nome, doc, pessoa, uf, cidade, ibge, extra in CLIENTES:
        p = existentes.get(doc) or api.post("/cadastros/parceiros", {
            "nome": nome, "cpf_cnpj": doc, "tipo_pessoa": pessoa, "uf": uf, "cidade": cidade, "codigo_ibge": ibge,
            "eh_cliente": True, "eh_fornecedor": False, "telefone": "(92) 3333-4444", "contribuinte_icms": 9,
            "logradouro": "Rua de Teste", "numero": "100", "bairro": "Centro", "cep": "69000000",
            **{k: v for k, v in extra.items() if v is not None}})
        if not p.get("logradouro"):  # registros de uma carga anterior sem endereço completo para a NF-e
            p = api.put(f"/cadastros/parceiros/{p['id']}", {**{k: v for k, v in p.items() if k != "id"},
                                                            "logradouro": "Rua de Teste", "numero": "100",
                                                            "bairro": "Centro", "cep": "69000000"})
        CTX["clientes"].append(p["id"])
    for nome, doc, uf, cidade, ibge in FORNECEDORES:
        p = existentes.get(doc) or api.post("/cadastros/parceiros", {
            "nome": nome, "cpf_cnpj": doc, "tipo_pessoa": "J", "uf": uf, "cidade": cidade, "codigo_ibge": ibge,
            "eh_cliente": False, "eh_fornecedor": True, "contribuinte_icms": 9, "logradouro": "Av. Industrial", "numero": "500",
            "bairro": "Distrito Industrial", "cep": "69075000"})
        CTX["fornecedores"].append(p["id"])
    transp = cnpj("339012780001")
    t = existentes.get(transp) or api.post("/cadastros/parceiros", {
        "nome": "Transportes Rio Negro Ltda", "cpf_cnpj": transp, "tipo_pessoa": "J", "uf": "AM", "cidade": "Manaus",
        "codigo_ibge": "1302603", "eh_cliente": False, "eh_fornecedor": True, "contribuinte_icms": 9})
    CTX["transportadora"] = t["id"]

    produtos = {p["codigo"]: p for p in lista("/cadastros/produtos")}
    CTX["produtos"] = {}
    for codigo, descricao, unidade, ncm, preco in PRODUTOS:
        p = produtos.get(codigo) or api.post("/cadastros/produtos", {
            "codigo": codigo, "descricao": descricao, "unidade": unidade, "ncm": ncm, "preco_venda": preco,
            "origem": "0"})
        CTX["produtos"][codigo] = p["id"]
    for codigo in ("1001", "1002", "2001", "3001"):
        if codigo in produtos:
            CTX["produtos"][codigo] = produtos[codigo]["id"]
    return f"({len(CTX['clientes'])} clientes, {len(CTX['fornecedores'])} fornecedores, {len(CTX['produtos'])} produtos)"


def ids_basicos():
    if "tipos" in CTX:
        return
    CTX["tipos"] = {t["codigo"]: t["id"] for t in lista("/movimentos/tipos")}
    CTX["condicoes"] = {c["codigo"]: c["id"] for c in lista("/cadastros/condicoes-pagamento")}
    CTX["contas"] = {c["descricao"]: c["id"] for c in lista("/financeiro/contas")}
    CTX["locais"] = {l["codigo"]: l["id"] for l in lista("/estoque/locais")}
    parceiros = lista("/cadastros/parceiros")
    for nome, chave in (("Distribuidora Beta Ltda", "beta"), ("Construtora Alfa Ltda", "alfa"), ("Maria da Silva", "maria")):
        p = por(parceiros, "nome", nome)
        if p:
            CTX[chave] = p["id"]


# ---- 2. compras por movimento: pedido → aprovação → nota (estoque, título, contábil) --------------

def _ja_existe_movimento(observacao: str) -> dict | None:
    for m in lista("/movimentos?limit=500"):
        if (m.get("observacao") or "") == observacao:
            return m
    return None


def _chave(uf: str, cnpj_emit: str, numero: int) -> str:
    from app.modules.fiscal.nfe import montar_chave
    return montar_chave(uf, datetime.now(), cnpj_emit, "55", "1", numero)


@etapa("Compras: pedidos em cada etapa e notas que dão estoque")
def compras():
    ids_basicos()
    f_madeira, f_ferragem, f_led = CTX["fornecedores"][1], CTX["fornecedores"][2], CTX["fornecedores"][3]
    p = CTX["produtos"]
    feitos = []
    entradas = [  # (marcador, fornecedor, cnpj do fornecedor, número da NF, itens)
        ("TESTE compra MDF", f_madeira, FORNECEDORES[1][1], 5101, [(p["T100"], 120, 260), (p["T101"], 80, 290)]),
        ("TESTE compra ferragens", f_ferragem, FORNECEDORES[2][1], 7702,
         [(p["T102"], 2000, 9.5), (p["T103"], 600, 31), (p["T105"], 150, 52), (p["T106"], 100, 41)]),
        ("TESTE compra LED", f_led, FORNECEDORES[3][1], 3303, [(p["T104"], 300, 96)]),
    ]
    if "1001" in p and CTX.get("beta"):
        entradas.append(("TESTE compra cimento", CTX["beta"], "12345678000195", 8804, [(p["1001"], 500, 30)]))
    for marcador, forn, doc, numero, itens in entradas:
        if _ja_existe_movimento(marcador):
            continue
        ped = api.post("/movimentos", {"tipo_id": CTX["tipos"]["1.1.01"], "parceiro_id": forn,
                                       "condicao_pagamento_id": CTX["condicoes"]["003"], "observacao": marcador,
                                       "itens": [{"produto_id": i, "quantidade": q, "preco_unitario": c} for i, q, c in itens]})
        api.post(f"/movimentos/{ped['id']}/aprovar")
        uf = "SP" if doc.startswith(("12345678", "2289")) else "AM"
        api.post(f"/movimentos/{ped['id']}/faturar", {"numero": numero, "serie": "1", "chave_acesso": _chave(uf, doc, numero)})
        feitos.append(marcador)
    # pedido aberto (para aprovar) e pedido aprovado (para faturar com a NF do fornecedor)
    if not _ja_existe_movimento("TESTE pedido de compra ABERTO — aprovar"):
        api.post("/movimentos", {"tipo_id": CTX["tipos"]["1.1.01"], "parceiro_id": f_ferragem,
                                 "condicao_pagamento_id": CTX["condicoes"]["004"],
                                 "observacao": "TESTE pedido de compra ABERTO — aprovar",
                                 "itens": [{"produto_id": p["T102"], "quantidade": 500, "preco_unitario": 9.2}]})
        feitos.append("pedido aberto")
    if not _ja_existe_movimento("TESTE pedido de compra APROVADO — faturar"):
        ped = api.post("/movimentos", {"tipo_id": CTX["tipos"]["1.1.01"], "parceiro_id": f_madeira,
                                       "condicao_pagamento_id": CTX["condicoes"]["003"],
                                       "observacao": "TESTE pedido de compra APROVADO — faturar",
                                       "itens": [{"produto_id": p["T100"], "quantidade": 40, "preco_unitario": 255}]})
        api.post(f"/movimentos/{ped['id']}/aprovar")
        feitos.append("pedido aprovado")
    return f"({', '.join(feitos) or 'já existiam'})"


@etapa("Compras P2P: requisição, cotação, OC e recebimento em etapas")
def compras_p2p():
    p = CTX["produtos"]
    reqs = lista("/compras/requisicoes")
    titulos = {r.get("titulo") for r in reqs}
    item = lambda prod, desc, un, q, v: {"produto_id": prod, "descricao": desc, "unidade": un, "quantidade": q,
                                         "valor_estimado": v}
    feitos = []
    if "TESTE Requisição em rascunho" not in titulos:
        api.post("/compras/requisicoes", {"titulo": "TESTE Requisição em rascunho", "setor": "Fábrica",
                                          "data_necessidade": d(25), "itens": [item(p["T106"], "Cola de contato 2,8kg", "UN", 40, 41)]})
        feitos.append("rascunho")
    if "TESTE Requisição aguardando aprovação" not in titulos:
        r = api.post("/compras/requisicoes", {"titulo": "TESTE Requisição aguardando aprovação", "setor": "Montagem",
                                              "data_necessidade": d(20), "itens": [item(p["T103"], "Corrediça 450mm", "PAR", 300, 31)]})
        api.post(f"/compras/requisicoes/{r['id']}/submeter")
        feitos.append("em aprovação")
    if "TESTE Requisição aprovada — cotar" not in titulos:
        r = api.post("/compras/requisicoes", {"titulo": "TESTE Requisição aprovada — cotar", "setor": "Fábrica",
                                              "data_necessidade": d(30), "itens": [item(p["T101"], "MDF 15mm carvalho", "UN", 60, 290)]})
        sub = api.post(f"/compras/requisicoes/{r['id']}/submeter")
        while sub["status"] == "EM_APROVACAO":
            sub = api.post(f"/compras/requisicoes/{r['id']}/aprovar", {"observacao": "Aprovada na carga de testes"}, usuario=APROVADOR_CARGA)
        feitos.append("aprovada")
    if "TESTE Requisição com OC — receber" not in titulos:
        r = api.post("/compras/requisicoes", {"titulo": "TESTE Requisição com OC — receber", "setor": "Fábrica",
                                              "data_necessidade": d(15), "itens": [item(p["T100"], "MDF 18mm branco", "UN", 50, 260)]})
        sub = api.post(f"/compras/requisicoes/{r['id']}/submeter")
        while sub["status"] == "EM_APROVACAO":
            sub = api.post(f"/compras/requisicoes/{r['id']}/aprovar", {"observacao": "ok"}, usuario=APROVADOR_CARGA)
        for forn, preco in ((CTX["fornecedores"][1], 258), (CTX["fornecedores"][2], 271)):
            det = api.post(f"/compras/requisicoes/{r['id']}/cotacoes", {
                "fornecedor_id": forn, "condicao_pagamento_id": CTX["condicoes"]["003"], "prazo_entrega_dias": 7,
                "moeda": "BRL", "itens": [{"requisicao_item_id": sub["itens"][0]["id"], "preco_unitario": preco,
                                           "aliquota_ipi": 0}]})
        vencedora = min(det["cotacoes"], key=lambda c: c.get("valor_total", 0) or 0)
        api.post(f"/compras/requisicoes/{r['id']}/cotacoes/{vencedora['id']}/vencedora")
        api.post(f"/compras/requisicoes/{r['id']}/ordem", {"gerar_titulo": False, "local_id": CTX["locais"]["01"]})
        feitos.append("OC emitida")
    return f"({', '.join(feitos) or 'já existiam'})"


# ---- 3. vendas -----------------------------------------------------------------------------------

@etapa("Vendas: pedidos em cada etapa, NF faturada e venda interestadual")
def vendas():
    ids_basicos()
    p = CTX["produtos"]
    cli = CTX["clientes"]
    feitos = []
    # alíquotas internas das UFs dos clientes (DIFAL para consumidor final de outra UF)
    for uf, aliquota, fcp in (("AM", 20, 0), ("MG", 18, 2), ("RJ", 20, 2)):
        api.put("/fiscal/aliquotas-uf", {"uf": uf, "aliquota_interna": aliquota, "fcp": fcp})

    def pedido(marcador, cliente, cond, itens, frete=0):
        return api.post("/movimentos", {"tipo_id": CTX["tipos"]["2.1.01"], "parceiro_id": cliente,
                                        "condicao_pagamento_id": CTX["condicoes"][cond], "valor_frete": frete,
                                        "observacao": marcador,
                                        "itens": [{"produto_id": i, "quantidade": q, **x} for i, q, x in itens]})

    if not _ja_existe_movimento("TESTE venda ABERTA — aprovar"):
        pedido("TESTE venda ABERTA — aprovar", cli[0], "004", [(p["T100"], 10, {}), (p["T102"], 40, {})], frete=120)
        feitos.append("aberta")
    if not _ja_existe_movimento("TESTE venda APROVADA — faturar"):
        ped = pedido("TESTE venda APROVADA — faturar", cli[1], "003", [(p["T101"], 12, {"desconto_percentual": 3}),
                                                                        (p["T103"], 30, {})])
        api.post(f"/movimentos/{ped['id']}/aprovar")
        feitos.append("aprovada")
    ped = _ja_existe_movimento("TESTE venda faturada PARCIAL — faturar o resto")
    if not ped:
        ped = pedido("TESTE venda faturada PARCIAL — faturar o resto", cli[0], "004", [(p["T104"], 50, {})], frete=60)
    if ped["status"] in ("ABERTO", "APROVADO"):
        ped = api.get(f"/movimentos/{ped['id']}")
        if ped["status"] == "ABERTO":
            api.post(f"/movimentos/{ped['id']}/aprovar")
        api.post(f"/movimentos/{ped['id']}/faturar", {"itens": [{"item_id": ped["itens"][0]["id"], "quantidade": 20}]})
        feitos.append("parcial")
    ped = _ja_existe_movimento("TESTE venda faturada — devolver ou cancelar")
    if not ped:
        ped = pedido("TESTE venda faturada — devolver ou cancelar", cli[2], "002", [(p["T105"], 6, {}), (p["T102"], 24, {})])
    if ped["status"] in ("ABERTO", "APROVADO"):
        if ped["status"] == "ABERTO":
            api.post(f"/movimentos/{ped['id']}/aprovar")
        api.post(f"/movimentos/{ped['id']}/faturar")
        feitos.append("faturada")
    if not _ja_existe_movimento("TESTE venda para MG (DIFAL)"):
        api.post("/movimentos", {"tipo_id": CTX["tipos"]["2.2.01"], "parceiro_id": cli[4],
                                 "condicao_pagamento_id": CTX["condicoes"]["002"], "observacao": "TESTE venda para MG (DIFAL)",
                                 "itens": [{"produto_id": p["T104"], "quantidade": 4, "preco_unitario": 189}]})
        feitos.append("nota MG em rascunho")
    if not _ja_existe_movimento("TESTE venda acima do limite — aprovar deve recusar"):
        pedido("TESTE venda acima do limite — aprovar deve recusar", cli[6], "003", [(p["T100"], 20, {})])
        feitos.append("acima do limite")
    return f"({', '.join(feitos) or 'já existiam'})"


@etapa("Fiscal — NF-e para testar: gerada (prévia do DANFE), autorizada, cancelada e com carta de correção")
def nfe_para_testar():
    """Só no modo SIMULADO da SEFAZ (nada sai do servidor). Sem certificado na filial, instala um certificado de
    TESTE autoassinado só para assinar o XML; o certificado real da empresa, quando enviado, passa a valer."""
    from app.config import settings
    if settings.fiscal_sefaz_modo != "SIMULADO":
        return "(pulada: a SEFAZ não está em modo simulado)"
    ids_basicos()
    p, cli = CTX["produtos"], CTX["clientes"]
    feitos = []
    if not api.get("/fiscal/certificados"):
        import base64
        from datetime import timezone
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.hazmat.primitives.serialization import pkcs12
        from cryptography.x509.oid import NameOID
        fd = CTX["filial_dados"]
        chave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        nome = x509.Name([x509.NameAttribute(NameOID.COUNTRY_NAME, "BR"),
                          x509.NameAttribute(NameOID.ORGANIZATION_NAME, "CERTIFICADO DE TESTE - SEM VALOR"),
                          x509.NameAttribute(NameOID.COMMON_NAME, f"{fd['razao_social'].upper()[:40]}:{fd['cnpj']}")])
        agora = datetime.now(timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(nome).issuer_name(nome).public_key(chave.public_key())
                .serial_number(x509.random_serial_number()).not_valid_before(agora - timedelta(days=1))
                .not_valid_after(agora + timedelta(days=365)).sign(chave, hashes.SHA256()))
        senha = secrets.token_urlsafe(12) + "aA1"
        pfx = pkcs12.serialize_key_and_certificates(name=b"teste", key=chave, cert=cert, cas=None,
                                                    encryption_algorithm=serialization.BestAvailableEncryption(senha.encode()))
        api._req("POST", "/fiscal/certificados", data={"senha": senha, "filial_id": str(CTX["filial"])},
                 files={"arquivo": ("certificado-teste.pfx", pfx, "application/x-pkcs12")})
        feitos.append("certificado de teste instalado")
    if _ja_existe_movimento("TESTE NF-e — cancelada"):
        return "(" + ", ".join(feitos + ["notas já existiam"]) + ")"
    # estoque para vender
    ent = api.post("/movimentos", {"tipo_id": CTX["tipos"]["3.1.01"], "observacao": "TESTE entrada para as NF-e de teste",
                                   "itens": [{"produto_id": p[c], "quantidade": 200, "preco_unitario": 50} for c in ("T100", "T105")]})
    api.post(f"/movimentos/{ent['id']}/concluir")

    def nota(marcador, cliente, itens):
        ped = api.post("/movimentos", {"tipo_id": CTX["tipos"]["2.1.01"], "parceiro_id": cliente,
                                       "condicao_pagamento_id": CTX["condicoes"]["003"], "observacao": marcador,
                                       "itens": [{"produto_id": i, "quantidade": q} for i, q in itens]})
        api.post(f"/movimentos/{ped['id']}/aprovar")
        nf = api.post(f"/movimentos/{ped['id']}/faturar")
        return nf if isinstance(nf, dict) and "id" in nf else api.get(f"/movimentos/{ped['id']}")

    def autorizar(nf):
        r = api.post(f"/fiscal/nfe/{nf['id']}/transmitir")
        if r.get("status_nfe") != "AUTORIZADA":
            raise Falha(f"NF-e {nf.get('numero')} não autorizada: {r.get('cstat')} {r.get('motivo')}")
        return r

    gerada = nota("TESTE NF-e — gerada: veja a prévia do DANFE e transmita", cli[0], [(p["T100"], 2)])
    feitos.append(f"NF {gerada.get('numero')} gerada (prévia e transmitir)")
    a = nota("TESTE NF-e — autorizada: cancele você mesmo", cli[1], [(p["T105"], 3)])
    autorizar(a)
    feitos.append(f"NF {a.get('numero')} autorizada (para cancelar)")
    c = nota("TESTE NF-e — cancelada", cli[0], [(p["T100"], 1)])
    autorizar(c)
    api.post(f"/fiscal/nfe/{c['id']}/cancelar", {"justificativa": "Teste de cancelamento: pedido digitado em duplicidade"})
    feitos.append(f"NF {c.get('numero')} cancelada")
    cc = nota("TESTE NF-e — com carta de correção", cli[1], [(p["T105"], 1), (p["T100"], 1)])
    autorizar(cc)
    api.post(f"/fiscal/nfe/{cc['id']}/carta-correcao", {"texto": "Corrigir o complemento do endereço de entrega para Sala 2"})
    feitos.append(f"NF {cc.get('numero')} com carta de correção")
    return "(" + ", ".join(feitos) + ")"


# ---- 4. financeiro -------------------------------------------------------------------------------

@etapa("Financeiro: títulos a pagar e receber em aberto, vencidos, parciais e baixados")
def financeiro():
    ids_basicos()
    existentes = {(t["tipo"], t["numero"]) for t in lista("/financeiro/titulos?limit=2000")}
    naturezas = {n["codigo"]: n["id"] for n in lista("/cadastros/naturezas")}
    banco = next(iter(CTX["contas"].values()))
    feitos = 0
    modelos = [  # (tipo, número, parceiro, emissão, vencimento, valor, natureza, baixa parcial)
        ("PAGAR", "TST-ALUGUEL-11", CTX["fornecedores"][1], -5, 10, 8500, "2.02", 0),
        ("PAGAR", "TST-ENERGIA-10", CTX["fornecedores"][2], -40, -10, 1830.45, "2.02", 0),
        ("PAGAR", "TST-SERVICO-PARC", CTX["fornecedores"][3], -30, -2, 4200, "2.02", 1500),
        ("PAGAR", "TST-PAGO", CTX["fornecedores"][2], -20, -5, 990, "2.02", 990),
        ("RECEBER", "TST-PROJ-001", CTX["clientes"][0], -15, 15, 26000, "1.01", 0),
        ("RECEBER", "TST-PROJ-002", CTX["clientes"][1], -60, -30, 18750, "1.01", 0),
        ("RECEBER", "TST-PROJ-003", CTX["clientes"][2], -10, 5, 12400, "1.01", 4000),
        ("RECEBER", "TST-PROJ-004", CTX["clientes"][3], -45, -15, 7300, "1.01", 7300),
        ("RECEBER", "TST-PROJ-005", CTX["clientes"][5], 0, 45, 33900, "1.01", 0),
    ]
    for tipo, numero, parceiro, emis, venc, valor, nat, baixa in modelos:
        if (tipo, numero) in existentes:
            continue
        t = api.post("/financeiro/titulos", {"tipo": tipo, "numero": numero, "parceiro_id": parceiro,
                                             "emissao": d(emis), "vencimento": d(venc), "valor": valor,
                                             "natureza_id": naturezas.get(nat)})
        if baixa:
            api.post(f"/financeiro/titulos/{t['id']}/baixas", {"data": str(HOJE), "valor": baixa,
                                                              "conta_bancaria_id": banco})
        feitos += 1
    return f"({feitos} títulos novos)"


# ---- 5. formalização de vendas (Comercial IJP) ------------------------------------------------------

FORMALIZACOES = [
    # (projeto do dossiê, marca, etapa-alvo)
    ("TESTE Apartamento Adrianópolis — formalização em rascunho", "ARTEFACTO", "RASCUNHO"),
    ("TESTE Casa Ponta Negra — em conferência", "ARTEFACTO", "EM_CONFERENCIA"),
    ("TESTE Cobertura Vieiralves — aprovação comercial", "ARTEFACTO", "APROVACAO_COMERCIAL"),
    ("TESTE Loft Centro — aprovação financeira", "ARTEFACTO", "APROVACAO_FINANCEIRA"),
    ("TESTE Clínica Bem Viver — aguardando assinatura", "ARTEFACTO", "AGUARDANDO_ASSINATURA"),
    ("TESTE Apartamento Chapada — liberada", "ARTEFACTO", "LIBERADA"),
]


@etapa("Formalização de vendas: dossiês e formalizações em cada etapa")
def formalizacoes():
    cons = "consultor@teste.local"
    marcas = {m["codigo"]: m["id"] for m in lista("/comercial/marcas")}
    existentes = {x["nome_projeto"] for x in lista("/comercial/dossies")}
    feitos = []
    for i, (projeto, marca, alvo) in enumerate(FORMALIZACOES):
        if projeto in existentes or marca not in marcas:
            continue
        dossie = api.post("/comercial/dossies", {
            "cliente_id": CTX["clientes"][i % 6], "nome_projeto": projeto, "tipo_projeto": "RESIDENCIAL",
            "endereco_obra": "Rua do Teste, 250", "cidade": "Manaus", "uf": "AM",
            "ambientes": [{"ordem": 1, "nome": "Sala de estar", "area_m2": 30}, {"ordem": 2, "nome": "Varanda", "area_m2": 12}]},
            usuario=cons)["dossie"]
        f = api.post("/comercial/formalizacoes", {
            "dossie_id": dossie["id"], "marca_id": marcas[marca], "cliente_id": dossie["cliente_id"],
            "condicao_pagamento_id": CTX["condicoes"]["003"], "data_necessidade": d(30),
            "itens": [{"produto_id": CTX["produtos"]["T105"], "quantidade": 4, "preco_tabela": 98, "preco_negociado": 95,
                       "custo_unitario": 52, "origem_atendimento": "ESTOQUE"},
                      {"produto_id": CTX["produtos"]["T104"], "quantidade": 6, "preco_tabela": 189, "preco_negociado": 180,
                       "custo_unitario": 96, "origem_atendimento": "ESTOQUE"}]}, usuario=cons)
        fid = f["formalizacao"]["id"]
        F = f"/comercial/formalizacoes/{fid}"
        passos = [("EM_CONFERENCIA", f"{F}/enviar", None),
                  ("APROVACAO_COMERCIAL", f"{F}/conferir", {"documentacao_ok": True}),
                  ("APROVACAO_FINANCEIRA", f"{F}/aprovar-comercial", {"parecer": "Desconto dentro da política"}),
                  ("AGUARDANDO_ASSINATURA", f"{F}/aprovar-financeira", {"parecer": "Crédito aprovado"})]
        ordem = ["RASCUNHO"] + [p[0] for p in passos] + ["LIBERADA"]
        for estado, rota, corpo in passos:
            if ordem.index(estado) > ordem.index(alvo):
                break
            api.post(rota, corpo)
        if alvo == "LIBERADA":
            api.post(f"{F}/contrato", {"numero": f"CT-TESTE-{fid}", "modelo": "Venda de mobiliário", "sistema_dono": "ERP",
                                       "assinantes": "Cliente e gerente da loja"})
            api.post(f"{F}/assinar", {})
        feitos.append(alvo)
    return f"({', '.join(feitos) or 'já existiam'})"


# ---- 7. CRM ------------------------------------------------------------------------------------------

@etapa("CRM: leads em cada estado, oportunidades no kanban e orçamento")
def crm():
    leads = {l["nome"]: l for l in lista("/crm/leads")}
    feitos = []
    modelos = [("Bianca Torres (lead novo)", "NOVO"), ("Eduardo Pinheiro (lead em qualificação)", "EM_QUALIFICACAO"),
               ("Larissa Moura (lead qualificado — converter)", "QUALIFICADO")]
    for i, (nome, alvo) in enumerate(modelos):
        if nome in leads:
            continue
        lead = api.post("/crm/leads", {"nome": nome, "empresa": "Arquitetura Teste", "email": f"lead{i}@teste.local",
                                       "origem": "ARQUITETO", "interesse": "Cozinha e closet planejados",
                                       "valor_estimado": 45000 + i * 10000}, usuario="vendedor@teste.local")
        if alvo != "NOVO":
            api.post(f"/crm/leads/{lead['id']}/atividades", {"tipo": "LIGACAO", "assunto": "Primeiro contato",
                                                             "data_realizada": str(HOJE), "resultado": "Pediu visita"},
                     usuario="vendedor@teste.local")
        if alvo == "QUALIFICADO":
            api.post(f"/crm/leads/{lead['id']}/qualificar", usuario="vendedor@teste.local")
        feitos.append(alvo)
    estagios = api.get("/crm/estagios")
    vendedores = lista("/cadastros/vendedores")
    vendedor = vendedores[0]["id"] if vendedores else None
    ops = {o["titulo"] for o in lista("/crm/oportunidades")}
    for nome_estagio, titulo in (("Prospecção", "TESTE Oportunidade — cozinha Horizonte"),
                                 ("Proposta", "TESTE Oportunidade — closet Helena (ganhar)"),
                                 ("Qualificação", "TESTE Oportunidade — clínica (perder)")):
        if titulo in ops:
            continue
        op = api.post("/crm/oportunidades", {"titulo": titulo, "cliente_id": CTX["clientes"][0], "vendedor_id": vendedor,
                                             "produtos": [{"produto_id": CTX["produtos"]["T100"], "quantidade": 15}]})
        alvo = por(estagios, "nome", nome_estagio)
        if alvo and nome_estagio != "Prospecção":
            api.post(f"/crm/oportunidades/{op['id']}/mover", {"estagio_id": alvo["id"]})
        feitos.append(nome_estagio)
    if not any((o.get("observacao") or "").startswith("TESTE") for o in lista("/crm/orcamentos")):
        api.post("/crm/orcamentos", {"cliente_id": CTX["clientes"][1], "vendedor_id": vendedor,
                                     "condicao_pagamento_id": CTX["condicoes"]["003"], "validade": d(10),
                                     "observacao": "TESTE orçamento — enviar e aprovar",
                                     "itens": [{"produto_id": CTX["produtos"]["T101"], "quantidade": 20},
                                               {"produto_id": CTX["produtos"]["T105"], "quantidade": 8}]})
        feitos.append("orçamento")
    return f"({', '.join(feitos) or 'já existiam'})"


# ---- 8. serviços e chamados ------------------------------------------------------------------------------

@etapa("Serviços: catálogo, técnico, SLA, chamados em estados e OS")
def servicos():
    S = "/servicos"
    catalogo = {s["codigo"]: s for s in lista(f"{S}/catalogo")}
    serv = catalogo.get("TST-MONT") or api.post(f"{S}/catalogo", {
        "codigo": "TST-MONT", "descricao": "Montagem de móveis planejados", "categoria": "INSTALACAO",
        "prazo_padrao_horas": 8, "garantia_dias": 90, "preco_base": 650, "codigo_tributacao_nacional": "140101",
        "aliquota_iss": 5})
    assist = catalogo.get("TST-ASSIST") or api.post(f"{S}/catalogo", {
        "codigo": "TST-ASSIST", "descricao": "Assistência técnica (regulagem e troca de ferragem)",
        "categoria": "MANUTENCAO_CORRETIVA", "prazo_padrao_horas": 2, "garantia_dias": 30, "preco_base": 180,
        "codigo_tributacao_nacional": "140101", "aliquota_iss": 5})
    tecnicos = {t["nome"]: t for t in lista(f"{S}/tecnicos")}
    tec = tecnicos.get("Teste — Jorge Montador") or api.post(f"{S}/tecnicos", {
        "nome": "Teste — Jorge Montador", "regiao_ufs": "AM", "habilidades": "INSTALACAO,MANUTENCAO_CORRETIVA",
        "jornada_inicio": "08:00", "jornada_fim": "17:00", "deslocamento_padrao_min": 40})
    if not any(p["codigo"] == "TST-SLA" for p in lista(f"{S}/sla/politicas")):
        api.post(f"{S}/sla/politicas", {"codigo": "TST-SLA", "descricao": "SLA padrão pós-venda (teste)",
                                         "contrato": "TESTE", "regras": [
                                             {"prioridade": p, "resposta_horas": r, "resolucao_horas": s}
                                             for p, r, s in (("CRITICA", 1, 4), ("ALTA", 2, 10), ("MEDIA", 4, 24),
                                                             ("BAIXA", 8, 48))],
                                         "niveis": [{"nivel": 1, "percentual": 50, "responsavel": "Coordenação"},
                                                    {"nivel": 2, "percentual": 100, "responsavel": "Gerência"}]})
    chamados = {c["assunto"] for c in lista(f"{S}/chamados")}
    feitos = []
    for assunto, prioridade, mover in (("TESTE Porta do armário desalinhada", "MEDIA", None),
                                       ("TESTE Gaveta travando na cozinha", "ALTA", "EM_TRIAGEM"),
                                       ("TESTE Aguardando peça de reposição", "BAIXA", "AGUARDANDO_CLIENTE")):
        if assunto in chamados:
            continue
        c = api.post(f"{S}/chamados", {"cliente_id": CTX["clientes"][2], "assunto": assunto,
                                       "descricao": "Aberto pela carga de testes", "prioridade": prioridade})
        if mover:
            api.post(f"{S}/chamados/{c['id']}/mover", {"estado": "EM_TRIAGEM"})
            if mover != "EM_TRIAGEM":
                api.post(f"{S}/chamados/{c['id']}/mover", {"estado": mover})
        feitos.append(prioridade)
    if not any((o.get("descricao_escopo") or "").startswith("TESTE") for o in lista(f"{S}/ordens")):
        api.post(f"{S}/ordens", {"cliente_id": CTX["clientes"][0], "servico_id": serv["id"],
                                 "descricao_escopo": "TESTE Montagem da cozinha — agendar técnico",
                                 "atividades": [{"tarefa": "Montagem", "servico_id": serv["id"], "horas_previstas": 8}],
                                 "materiais": []})
        feitos.append("OS")
    return f"({', '.join(feitos) or 'já existiam'}; técnico {tec['id']}, serviço {assist['id']})"


# ---- 9. contratos -------------------------------------------------------------------------------------------

@etapa("Contratos: minuta, em aprovação e vigente com cronograma")
def contratos():
    C = "/contratos/contratos"
    existentes = {c["objeto"] for c in lista(C)}
    eu = CTX["usuarios"].get("financeiro@teste.local") or lista("/usuarios")[0]["id"]
    inicio = HOJE.replace(day=1)

    def corpo(objeto, valor):
        return {"tipo_contrato": "PRESTACAO_SERVICO", "natureza": "RECEITA", "objeto": objeto,
                "contraparte_id": CTX["clientes"][1], "contratante": CLIENTES[1][0], "contratado": "Empresa demonstração",
                "gestor_id": eu, "responsavel_juridico_id": eu, "vigencia_inicio": str(inicio),
                "vigencia_fim": str(inicio.replace(year=inicio.year + 1) - timedelta(days=1)), "valor_contrato": valor,
                "anexo_minuta": "minuta-teste.pdf", "multa_rescisoria_percentual": 10, "lei_aplicavel": "Lei brasileira",
                "partes": [{"parceiro_id": CTX["clientes"][1], "papel": "CONTRATANTE", "representante": "Diretor Teste",
                            "documento": "52998224725"}],
                "clausulas": [{"titulo": "Objeto", "texto": objeto}]}
    feitos = []
    hash_ = "ab" * 32
    for objeto, alvo, valor in (("TESTE Manutenção dos móveis do condomínio — minuta", "MINUTA", 24000),
                                ("TESTE Assistência pós-venda anual — em aprovação", "EM_APROVACAO", 36000),
                                ("TESTE Montagem das unidades decoradas — vigente", "VIGENTE", 120000)):
        if objeto in existentes:
            continue
        c = api.post(C, corpo(objeto, valor))
        if alvo != "MINUTA":
            api.post(f"{C}/{c['id']}/enviar-revisao")
            api.post(f"{C}/{c['id']}/parecer-juridico", {"favoravel": True, "parecer": "Minuta conforme"})
        if alvo == "VIGENTE":
            api.post(f"{C}/{c['id']}/aprovacoes", {"area": "FINANCEIRO", "aprovar": True})
            c = api.post(f"{C}/{c['id']}/enviar-assinatura", {"hash_documento": hash_, "signatarios": [
                {"nome": "Diretor Teste", "email": "diretor@teste.local", "ordem": 1}]})
            api.post(f"{C}/{c['id']}/assinaturas", {"signatario_id": c["signatarios"][0]["id"], "hash_conferido": hash_,
                                                     "evidencia": "Carga de testes"})
            api.post(f"{C}/{c['id']}/cronograma")
        feitos.append(alvo)
    return f"({', '.join(feitos) or 'já existiam'})"


# ---- 10. patrimônio -------------------------------------------------------------------------------------------

@etapa("Patrimônio: bens para depreciar, transferir e baixar")
def patrimonio():
    grupos = {g["codigo"]: g["id"] for g in lista("/patrimonio/grupos")}
    bens = {b["plaqueta"] for b in lista("/patrimonio/bens")}
    aquis = (HOJE.replace(day=1) - timedelta(days=1)).replace(day=1)
    feitos = 0
    for plaqueta, descricao, grupo, valor in (("TST-001", "Seccionadora de painéis", "01", 185000),
                                              ("TST-002", "Coladeira de bordas", "01", 96000),
                                              ("TST-003", "Furgão de montagem", "02", 168000),
                                              ("TST-004", "Mostruário cozinha showroom", "01", 42000)):
        if plaqueta in bens or grupo not in grupos:
            continue
        api.post("/patrimonio/bens", {"plaqueta": plaqueta, "descricao": descricao, "grupo_id": grupos[grupo],
                                      "data_aquisicao": str(aquis), "valor_aquisicao": valor})
        feitos += 1
    return f"({feitos} bens novos; calcule a depreciação de {aquis:%m/%Y} na tela)"


# ---- 11. RH e folha --------------------------------------------------------------------------------------------

def pis(base10: str) -> str:
    pesos = [3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    r = 11 - sum(int(a) * b for a, b in zip(base10, pesos)) % 11
    return base10 + ("0" if r >= 10 else str(r))


@etapa("RH: funcionários admitidos e lançamentos do mês para calcular a folha")
def rh():
    funcs = {f["matricula"]: f for f in lista("/folha/funcionarios")}
    cargos = lista("/folha/cargos")
    deps = lista("/folha/departamentos")
    feitos = 0
    for i, (mat, nome, cpf9, nasc, sexo, sal) in enumerate((
            ("T101", "Teste — Bruno Marceneiro", "111444777", "1990-03-12", "M", 3200),
            ("T102", "Teste — Carina Projetista", "222555888", "1994-07-25", "F", 4800),
            ("T103", "Teste — Diego Montador", "333666999", "1988-11-02", "M", 2900),
            ("T104", "Teste — Elisa Conferente", "444777000", "1992-01-30", "F", 4100))):
        if mat in funcs:
            continue
        funcs[mat] = api.post("/folha/funcionarios", {
            "matricula": mat, "nome": nome, "cpf": cpf(_por_empresa(cpf9)), "pis": pis(_por_empresa(f"12{i}5223567"[:10])), "data_nascimento": nasc,
            "sexo": sexo, "data_admissao": str(HOJE.replace(day=1) - timedelta(days=200)), "cargo_id": cargos[0]["id"],
            "departamento_id": deps[0]["id"], "salario": sal})
        feitos += 1
    eventos = {e["codigo"]: e["id"] for e in lista("/folha/eventos")}
    lancados = 0
    if "002" in eventos:
        for mat, horas in (("T101", 12), ("T103", 8)):
            r = api._req("POST", "/folha/lancamentos", esperado=None, json={
                "funcionario_id": funcs[mat]["id"], "ano": HOJE.year, "mes": HOJE.month, "evento_id": eventos["002"],
                "referencia": horas})
            lancados += 1 if r and "id" in r else 0
    return f"({feitos} funcionários novos; {lancados} lançamentos de hora extra)"


# ---- 12. manutenção, projetos e qualidade ------------------------------------------------------------------------

@etapa("Manutenção: equipamentos e solicitação aguardando aprovação")
def manutencao():
    equips = {e["codigo"]: e for e in lista("/manutencao/equipamentos")}
    feitos = []
    for codigo, desc, crit in (("TST-SEC", "Seccionadora de painéis", "B"), ("TST-COL", "Coladeira de bordas", "B"),
                               ("TST-CMP", "Compressor de ar", "B")):
        if codigo not in equips:
            equips[codigo] = api.post("/manutencao/equipamentos", {"codigo": codigo, "descricao": desc,
                                                                   "localizacao": "Fábrica", "unidade_fisica": "Fábrica",
                                                                   "criticidade": crit, "fabricante": "Biesse", "modelo": "Linha 2026",
                                                                   "manual_tecnico": "manual-tecnico.pdf"})
            feitos.append(codigo)
    if not any((s.get("descricao_defeito") or "").startswith("TESTE") for s in lista("/manutencao/solicitacoes")):
        api.post("/manutencao/solicitacoes", {"local": "Fábrica", "equipamento_id": equips["TST-COL"]["id"],
                                              "descricao_defeito": "TESTE Coladeira descolando a borda",
                                              "impacto_operacao": "PARCIAL", "prioridade": "ALTA", "prazo_desejado": d(2),
                                              "evidencias": [{"arquivo": "coladeira.jpg", "categoria": "FOTO", "data": str(HOJE)}]})
        feitos.append("solicitação")
    return f"({', '.join(feitos) or 'já existiam'})"


@etapa("Projetos: projeto em planejamento e projeto em andamento")
def projetos():
    projs = {p["codigo"] for p in lista("/projetos/projetos")}
    ccs = {c["codigo"]: c["id"] for c in lista("/contabil/centros-custo")}
    cc = ccs.get("TSTOBRA") or api.post("/contabil/centros-custo", {"codigo": "TSTOBRA", "descricao": "Obras de teste"})["id"]
    funcs = {f["matricula"]: f["id"] for f in lista("/folha/funcionarios")}
    eu = api.get("/auth/me")["usuario"]["id"]
    feitos = []
    for codigo, nome, iniciar in (("TST-OB1", "Teste — Montagem Residencial Ponta Negra", True),
                                  ("TST-OB2", "Teste — Reforma do showroom", False)):
        if codigo in projs:
            continue
        equipe = [{"funcionario_id": funcs["T103"], "funcao": "Montador", "dedicacao_percentual": 50,
                   "inicio": str(HOJE)}] if "T103" in funcs else []
        p = api.post("/projetos/projetos", {
            "codigo": codigo, "nome": nome, "tipo_projeto": "OBRA", "cliente_id": CTX["clientes"][1],
            "patrocinador": "Diretoria", "gerente_id": eu, "objetivo": "Entregar os ambientes montados",
            "data_inicio": str(HOJE), "fim_previsto": d(90), "local_execucao": "Manaus/AM", "orcamento": 80000,
            "valor_contratado": 120000, "prioridade": "ALTA", "centro_custo_id": cc, "equipe": equipe})
        api.post("/projetos/atividades", {"projeto_id": p["id"], "codigo": "A1", "descricao": "Montagem da cozinha",
                                          "entregavel": "Cozinha montada", "custo_previsto": 30000,
                                          "inicio_previsto": str(HOJE), "fim_previsto": d(20)})
        if iniciar:
            api.post(f"/projetos/projetos/{p['id']}/iniciar")
        feitos.append(codigo)
    return f"({', '.join(feitos) or 'já existiam'})"


@etapa("Qualidade: não conformidade aberta")
def qualidade():
    if any((n.get("descricao") or "").startswith("TESTE") for n in lista("/qualidade/nao-conformidades")):
        return "(já existia)"
    eu = api.get("/auth/me")["usuario"]["id"]
    api.post("/qualidade/nao-conformidades", {"origem": "INTERNA", "descricao": "TESTE Lote de MDF com empeno",
                                              "severidade": "ALTA", "responsavel_id": eu, "servico_afetado": "Corte",
                                              "custo": 850})
    return "(1 não conformidade)"


# ---- 13. engenharia Bontempo -------------------------------------------------------------------------------------

EQUIPE_ENG = {  # e-mail: (nome, papel)
    "eng.gerente@teste.local": ("Gisele Gerente Engenharia", "GERENTE"),
    "eng.lider@teste.local": ("Leandro Líder da Conferência", "LIDER"),
    "eng.consultor@teste.local": ("Camila Consultora Bontempo", "CONSULTOR"),
    "eng.conferente@teste.local": ("Caio Conferente", "CONFERENTE"),
    "eng.conferente2@teste.local": ("Bianca Conferente", "CONFERENTE"),
}


def _dia_regular(minimo: int = 7, regular: bool = True) -> str:
    alvo = HOJE + timedelta(days=minimo)
    while (alvo.weekday() in (0, 1, 2)) != regular or alvo.weekday() > 4:
        alvo += timedelta(days=1)
    return str(alvo)


@etapa("Engenharia Bontempo: equipe dos cinco perfis")
def engenharia_equipe():
    coligada = CTX["coligada"]
    perfis = {p["codigo"]: p["id"] for p in lista("/perfis") if p["sistema"] == "ENGENHARIA"}
    existentes = {u["email"]: u for u in lista("/usuarios")}
    novos = 0
    for email, (nome, papel) in EQUIPE_ENG.items():
        u = existentes.get(email)
        if u is None:
            u = api.post("/usuarios", {"nome": nome, "email": email, "senha": SENHA, "admin": False, "trocar_senha": False})
            novos += 1
        api.put(f"/usuarios/{u['id']}/acessos", {"acessos": [{"coligada_id": coligada, "sistema": "ENGENHARIA",
                                                              "perfil_id": perfis[f"ENG_{papel}"], "supervisor": False}],
                                                 "filiais": []})
        CTX.setdefault("eng", {})[papel if papel != "CONFERENTE" or "conferente2" not in email else "CONFERENTE2"] = u["id"]
    return f"({novos} novos)"


@etapa("Engenharia Bontempo: contratos em cada etapa (documentos, visitas, execução, liberação e pasta)")
def engenharia_contratos():
    G, L, C, CF = ("eng.gerente@teste.local", "eng.lider@teste.local", "eng.consultor@teste.local",
                   "eng.conferente@teste.local")
    conferente = CTX["eng"]["CONFERENTE"]
    if any((c.get("numero_contrato") or "").startswith("TST-ENG") for c in api.get("/engenharia/contratos", usuario=G)):
        return "(já existiam)"
    E = "/engenharia"
    pdf = ("doc.pdf", b"%PDF-1.4 teste", "application/pdf")
    png = ("foto.png", b"\x89PNG\r\n\x1a\nteste", "image/png")
    projetista = api.post(f"{E}/projetistas", {"nome": "Teste — Paulo Projetista", "email": "paulo.projetista@teste.local"},
                          usuario=C)

    def contrato(n, em_obra, ambientes, docs=("CONTRATO_ASSINADO", "CADERNO_VENDAS", "FOLHAS_MEDICAO"), cliente=0, **extra):
        c = api.post(f"{E}/contratos", {"cliente_id": CTX["clientes"][cliente % len(CTX["clientes"])],
                                        "numero_contrato": f"TST-ENG-{n:02d}", "em_obra": em_obra,
                                        "quantidade_ambientes": len(ambientes), "projetista_id": projetista["id"],
                                        "endereco_montagem": "Av. do Teste, 1000 — Manaus/AM",
                                        "responsavel_obra": "Mestre de obras Teste", "contato_obra": "(92) 99999-0000",
                                        **extra}, usuario=C)
        c = api.put(f"{E}/contratos/{c['id']}/ambientes", {"versao": c["versao"], "ambientes": [
            {"nome": nome, "valor": valor} for nome, valor in ambientes]}, usuario=C)
        for cat in docs:
            api._req("POST", f"{E}/contratos/{c['id']}/documentos", usuario=C, data={"categoria": cat}, files={"arquivo": pdf})
        return api.get(f"{E}/contratos/{c['id']}", usuario=C)

    def ids(c):
        return [a["id"] for a in c["ambientes_detalhe"]]

    def solicitar(c, etapa="MEDICAO", amb=None, **extra):
        return api.post(f"{E}/contratos/{c['id']}/solicitacoes", {"etapa": etapa, "ambiente_ids": amb or ids(c),
                                                                  "data_desejada": _dia_regular(), "hora_desejada": "09:00",
                                                                  **extra}, usuario=C)

    def confirmar(s, hora="09:00", dia=None, etapa=None, quem=conferente):
        return api.post(f"{E}/solicitacoes/{s['id']}/confirmar", {"data": dia or _dia_regular(), "hora": hora,
                                                                  "conferente_id": quem, "versao": s["versao"],
                                                                  **({"etapa": etapa} if etapa else {})}, usuario=L)

    def executar(s, aid, resultado="CONFORME", arquivos=True, **extra):
        e = api.put(f"{E}/solicitacoes/{s['id']}/ambientes/{aid}", {
            "resultado": resultado, "acesso_tipo": "APARTAMENTO", "acesso_pavimento": "8", "acesso_elevador": True,
            "acesso_porta_largura_mm": 800, "medidas": [{"titulo": "Parede principal", "valor_mm": 3420},
                                                       {"titulo": "Pé-direito", "valor_mm": 2650}], **extra}, usuario=CF)
        if arquivos:
            api._req("POST", f"{E}/solicitacoes/{s['id']}/ambientes/{aid}/arquivos", usuario=CF,
                     data={"tipo": "MEDIDAS"}, files={"arquivo": pdf})
            e = api._req("POST", f"{E}/solicitacoes/{s['id']}/ambientes/{aid}/arquivos", usuario=CF,
                         data={"tipo": "FOTO"}, files={"arquivo": png})
        return api.post(f"{E}/solicitacoes/{s['id']}/ambientes/{aid}/finalizar", {"versao": e["versao"]}, usuario=CF)

    feitos = []
    # 1. só cadastro, sem documentos
    contrato(1, True, [("Cozinha", 42000), ("Suíte master", 31000)], docs=())
    feitos.append("sem documentos")
    # 2. pronto para pedir visita
    contrato(2, False, [("Sala de estar", 28000), ("Home office", 14500), ("Lavanderia", 9800)], cliente=1)
    feitos.append("pronto para visita")
    # 3. exceção aguardando a gerência (visita parcial)
    c3 = contrato(3, True, [("Cozinha gourmet", 52000), ("Área gourmet", 34000), ("Closet", 16000)], cliente=2)
    solicitar(c3, "VISTORIA", ids(c3)[:2], justificativa="Closet depende da demolição da parede, fica para depois")
    feitos.append("exceção na gerência")
    # 4. aguardando a conferência (completa)
    c4 = contrato(4, False, [("Cozinha", 38000), ("Banheiro social", 8700)], cliente=3)
    solicitar(c4, "VISTORIA")
    feitos.append("aguardando conferência")
    # 5. vistoria convertida em medição e confirmada
    c5 = contrato(5, False, [("Suíte 1", 23000), ("Suíte 2", 21000)], cliente=4)
    confirmar(solicitar(c5, "VISTORIA"), "14:00", etapa="MEDICAO")
    feitos.append("confirmada (vistoria → medição)")
    # 6. visita em execução com rascunho
    c6 = contrato(6, False, [("Cozinha integrada", 26000), ("Escritório", 11800)], cliente=5)
    s6 = confirmar(solicitar(c6), "09:00", dia=_dia_regular(14))
    api.post(f"{E}/solicitacoes/{s6['id']}/iniciar", usuario=CF)
    api.put(f"{E}/solicitacoes/{s6['id']}/ambientes/{ids(c6)[0]}", {"resultado": None, "acesso_tipo": "CASA",
                                                                    "acesso_pavimento": "Térreo",
                                                                    "medidas": [{"titulo": "Parede da pia", "valor_mm": 2980}]},
            usuario=CF)
    feitos.append("em execução")
    # 7. visita concluída com resultados mistos
    c7 = contrato(7, False, [("Cozinha", 44000), ("Suíte", 23000), ("Closet", 18900), ("Lavabo", 7400)], cliente=0)
    s7 = confirmar(solicitar(c7), "14:00", dia=_dia_regular(14))
    api.post(f"{E}/solicitacoes/{s7['id']}/iniciar", usuario=CF)
    a7 = ids(c7)
    executar(s7, a7[0])
    executar(s7, a7[1], "NAO_REALIZADO", arquivos=False, motivo_nao_realizado="Cliente não estava no local")
    executar(s7, a7[2], "NAO_CONFORME", pendencias="Parede fora de esquadro: revisar o projeto")
    executar(s7, a7[3], "PENDENTE", pendencias="Revestimento ainda não assentado")
    feitos.append("concluída com pendências")
    # 8. parte aprovada: liberação antecipada aguardando a gerência
    c8 = contrato(8, False, [("Cozinha", 47000), ("Suíte casal", 32000), ("Closet casal", 18900)], cliente=1)
    s8 = confirmar(solicitar(c8), "09:00", dia=_dia_regular(21))
    api.post(f"{E}/solicitacoes/{s8['id']}/iniciar", usuario=CF)
    a8 = ids(c8)
    executar(s8, a8[0])
    executar(s8, a8[1])
    executar(s8, a8[2], "NAO_REALIZADO", arquivos=False, motivo_nao_realizado="Sem acesso ao closet")
    api.post(f"{E}/contratos/{c8['id']}/liberacao", {"justificativa": "Cliente quer adiantar a fábrica da cozinha e da suíte"},
             usuario=C)
    feitos.append("liberação na gerência")
    # 9. liberação aprovada e lote parcial aguardando a gerência
    c9 = contrato(9, False, [("Cozinha", 39000), ("Sala de jantar", 22000)], cliente=2)
    s9 = confirmar(solicitar(c9), "14:00", dia=_dia_regular(21))
    api.post(f"{E}/solicitacoes/{s9['id']}/iniciar", usuario=CF)
    a9 = ids(c9)
    executar(s9, a9[0])
    executar(s9, a9[1], "PENDENTE", pendencias="Aguardando definição do lustre")
    c9 = api.post(f"{E}/contratos/{c9['id']}/liberacao", {"justificativa": "Adiantar a cozinha para a fábrica"}, usuario=C)
    api.post(f"{E}/liberacoes/{c9['liberacoes'][0]['id']}/decidir", {"aprovar": True, "parecer": "Aprovado para adiantar",
                                                                     "gerar_medicao": False}, usuario=G)
    api.post(f"{E}/contratos/{c9['id']}/passagem-parcial", {"ambiente_ids": [a9[0]],
                                                            "justificativa": "Lote 1: cozinha aprovada"}, usuario=C)
    feitos.append("lote parcial na gerência")
    # 10. tudo aprovado e documentação completa: passagem integral agendada
    todos = ("CONTRATO_ASSINADO", "CADERNO_VENDAS", "FOLHAS_MEDICAO", "LISTA_ELETROS", "PROJETO_ELETRICO",
             "PROJETO_HIDRAULICO", "BANCADAS")
    c10 = contrato(10, False, [("Cozinha", 36000), ("Sala", 27000)], docs=todos, cliente=3)
    s10 = confirmar(solicitar(c10), "09:00", dia=_dia_regular(28))
    api.post(f"{E}/solicitacoes/{s10['id']}/iniciar", usuario=CF)
    for aid in ids(c10):
        executar(s10, aid)
    api.post(f"{E}/contratos/{c10['id']}/passagem-integral", {"data": _dia_regular(3), "observacao": "Passagem com o cliente"},
             usuario=C)
    feitos.append("passagem integral agendada")
    # 11. pasta realizada e alteração de projeto em análise
    c11 = contrato(11, True, [("Cozinha", 41000), ("Suíte", 29000)], docs=todos, cliente=4)
    s11 = confirmar(solicitar(c11), "14:00", dia=_dia_regular(28))
    api.post(f"{E}/solicitacoes/{s11['id']}/iniciar", usuario=CF)
    for aid in ids(c11):
        executar(s11, aid)
    c11 = api.post(f"{E}/contratos/{c11['id']}/passagem-integral", {"data": _dia_regular(3)}, usuario=C)
    p11 = c11["passagens"][0]
    api.post(f"{E}/passagens/{p11['id']}/realizar", {"versao": p11["versao"]}, usuario=C)
    alt = api.post(f"{E}/contratos/{c11['id']}/alteracoes", {
        "ambiente_id": ids(c11)[0], "categoria": "SOLICITACAO_CLIENTE",
        "descricao": "Cliente trocou o cooktop por indução de 5 bocas", "impacto": "Ajustar o recorte do tampo"}, usuario=C)
    api.post(f"{E}/alteracoes/{alt['alteracoes'][0]['id']}/estado", {"estado": "EM_ANALISE",
                                                                    "versao": alt["alteracoes"][0]["versao"]}, usuario=L)
    feitos.append("pasta realizada + alteração R1")
    # 12. desvio aberto autorizando medição fora do calendário
    c12 = contrato(12, False, [("Cozinha", 33000)], cliente=5)
    hoje = HOJE
    api.post(f"{E}/contratos/{c12['id']}/desvios", {
        "tipo": "ANTECIPACAO_MEDICAO", "motivo": "Obra adiantada", "justificativa": "Cliente antecipou a mudança",
        "prioridade": "ALTA", "prazo_normal": str(hoje + timedelta(days=25)), "prazo_especial": _dia_regular(9, False),
        "etapa_afetada": "MEDICAO", "impacto_avaliado": True, "responsavel_id": CTX["eng"]["LIDER"]}, usuario=G)
    feitos.append("desvio aberto")
    # conversa no contrato 7
    api.post("/chat/conversas", {"titulo": f"{c7['numero_cadastro']} — closet não conforme", "eng_contrato_id": c7["id"],
                                 "mensagem": "@eng.lider@teste.local o closet voltou não conforme (esquadro). "
                                             "@eng.gerente@teste.local precisamos priorizar a nova medição?"}, usuario=C)
    return f"({', '.join(feitos)})"


# ---- 14. RH: competências e PDI (v5/v6 14-04, 14-05; fluxo F01 com projetos) ------------------------------------

EQUIPE_DSV = {
    # e-mail: (nome, sistema, perfil)
    "rh.desenvolvimento@teste.local": ("Renata RH Desenvolvimento", "RH", "RH_DESENV"),
    "avaliador@teste.local": ("Álvaro Avaliador", "RH", "RH_AVALIADOR"),
    "gestor.obra@teste.local": ("Gustavo Gestor de Obra", "PROJETOS", "PRJ_COMPET"),
    "carina@teste.local": ("Carina Projetista", "RH", "TST_PORTAL_RH"),
}


@etapa("RH — Competências e PDI: equipe, catálogo, proficiências, PDIs em cada estado e pedido de projeto")
def desenvolvimento_pessoas():
    from app.modules.folha.models import IdentidadeFuncionario
    DS = "/desenvolvimento"
    coligada = CTX["coligada"]
    perfis = {(p["sistema"], p["codigo"]): p["id"] for p in lista("/perfis")}
    if ("RH", "TST_PORTAL_RH") not in perfis:
        perfis[("RH", "TST_PORTAL_RH")] = api.post("/perfis", {
            "sistema": "RH", "codigo": "TST_PORTAL_RH", "nome": "Teste — portal do colaborador",
            "permissoes": [{"recurso": "RH_PORTAL", "acoes": ["consultar", "incluir"]}]})["id"]
    existentes = {u["email"]: u for u in lista("/usuarios")}
    ids = {}
    for email, (nome, sistema, perfil) in EQUIPE_DSV.items():
        email = CARINA[0] if email == "carina@teste.local" else email  # cada empresa tem a sua colaboradora
        u = existentes.get(email) or api.post("/usuarios", {"nome": nome, "email": email, "senha": SENHA, "admin": False,
                                                           "trocar_senha": False})
        acessos = [{"coligada_id": coligada, "sistema": sistema, "perfil_id": perfis[(sistema, perfil)], "supervisor": False}]
        if email == "gestor.obra@teste.local":  # o gestor também vê o portal (Meu desenvolvimento)
            acessos.append({"coligada_id": coligada, "sistema": "RH", "perfil_id": perfis[("RH", "TST_PORTAL_RH")],
                            "supervisor": False})
        api.put(f"/usuarios/{u['id']}/acessos", {"acessos": acessos, "filiais": []})
        ids[email] = u["id"]
    funcs = {f["matricula"]: f for f in lista("/folha/funcionarios")}
    if not all(m in funcs for m in ("T101", "T102", "T103", "T104")):
        raise Falha("rode antes a etapa de RH (funcionários T101 a T104)")
    with SessionLocal() as db:  # Carina (T102) acessa o próprio PDI pelo portal
        livre_f = db.scalar(select(IdentidadeFuncionario).where(
            IdentidadeFuncionario.funcionario_id == funcs["T102"]["id"])) is None
        livre_u = db.scalar(select(IdentidadeFuncionario).where(
            IdentidadeFuncionario.usuario_id == ids[CARINA[0]])) is None
        if livre_f and livre_u:
            db.add(IdentidadeFuncionario(funcionario_id=funcs["T102"]["id"], usuario_id=ids[CARINA[0]],
                                         vinculado_por_id=ids["rh.desenvolvimento@teste.local"], status="VINCULADA",
                                         motivo="Carga de testes: acesso ao portal do colaborador", acessos_revogados=[]))
            db.commit()

    comps = {c["codigo"]: c for c in api.get(f"{DS}/competencias")}
    if "TST-ORC" in comps:
        return "(já existia)"
    for codigo, nome, cat, publicavel, validade, desc in (
            ("TST-ORC", "Orçamento de móveis planejados", "TECNICA", True, None, "Orça ambientes planejados com composição de custos"),
            ("TST-MED", "Medição técnica em obra", "TECNICA", True, None, "Mede ambientes em obra com tolerância em milímetros"),
            ("TST-NR35", "Trabalho em altura (NR-35)", "NORMATIVA", True, 24, "Executa montagem em altura conforme a NR-35"),
            ("TST-LID", "Liderança de equipe de montagem", "GESTAO", False, None, "Coordena montadores, prazos e qualidade")):
        comps[codigo] = api.post(f"{DS}/competencias", {
            "codigo": codigo, "nome": nome, "categoria": cat, "descricao": desc, "escala_codigo": "PADRAO",
            "publicavel": publicavel, "validade_meses": validade, "indicadores": [
                {"nivel": 2, "comportamento": "Executa com supervisão pontual"},
                {"nivel": 3, "comportamento": "Executa com autonomia as situações usuais"},
                {"nivel": 4, "comportamento": "Resolve casos complexos e orienta colegas"}]})
    ciclo = next((c for c in api.get(f"{DS}/ciclos") if c["codigo"] == "TST-2026"), None) or api.post(f"{DS}/ciclos", {
        "codigo": "TST-2026", "nome": "Teste — ciclo de desenvolvimento", "inicio": d(-30), "fim": d(240)})
    api.put(f"{DS}/cargos/{funcs['T101']['cargo_id']}/competencias", {"itens": [
        {"competencia_id": comps["TST-MED"]["id"], "nivel_esperado": 3},
        {"competencia_id": comps["TST-NR35"]["id"], "nivel_esperado": 2}]})
    for mat, comp, nivel, evid in (("T104", "TST-MED", 4, "Certificado do curso técnico de medição e 3 anos de conferência"),
                                   ("T101", "TST-NR35", 2, "Certificado NR-35 da escola técnica, carga de 8 horas")):
        api.post(f"{DS}/proficiencias", {"funcionario_id": funcs[mat]["id"], "competencia_id": comps[comp]["id"],
                                         "nivel": nivel, "origem": "CERTIFICACAO", "metodo": "CERTIFICACAO_EXTERNA",
                                         "evidencias": evid, "data": str(HOJE)})
    # treinamento concluído (Carina aprovada): vira evidência do PDI, não nível
    t = api.post("/folha/treinamentos", {"curso": "Teste — Orçamentação de planejados", "data_inicio": d(-2),
                                         "data_fim": str(HOJE), "carga_horaria": 16})
    api.put(f"/folha/treinamentos/{t['id']}/presencas", {"presencas": [
        {"funcionario_id": funcs[m]["id"], "data": d(-dd), "status": "PRESENTE", "nota": 8.5}
        for m in ("T102", "T104") for dd in (2, 1)]})
    api.post(f"/folha/treinamentos/{t['id']}/concluir", {"resultado_avaliacao": "Turma de teste"})
    prj = next((x for x in lista("/projetos/projetos") if x["codigo"] == "TST-OB1"), None)
    requisito = None
    if prj:
        requisito = api.post(f"{DS}/requisitos", {
            "projeto_id": prj["id"], "competencia_id": comps["TST-MED"]["id"], "nivel_minimo": 3, "quantidade": 2,
            "periodo_inicio": str(HOJE), "periodo_fim": d(60),
            "justificativa": "Duas pessoas para medir os ambientes do residencial"}, usuario="gestor.obra@teste.local")

    G, A = "gestor.obra@teste.local", "avaliador@teste.local"
    gestor, rh_dsv = ids[G], ids["rh.desenvolvimento@teste.local"]

    def pdi(mat, comp, alvo, acoes, **extra):
        return api.post(f"{DS}/pdis", {
            "funcionario_id": funcs[mat]["id"], "gestor_id": gestor, "ciclo_id": ciclo["id"], "competencia_id": comps[comp]["id"],
            "nivel_alvo": alvo, "objetivo": f"Chegar ao nível {alvo} em {comps[comp]['nome'].lower()}",
            "indicador": "Três entregas aprovadas sem retrabalho", "inicio": d(-5), "fim": d(120), "acoes": acoes, **extra})

    def mentoria():
        return {"tipo": "MENTORIA", "descricao": "Mentoria quinzenal com o coordenador", "responsavel_id": gestor,
                "prazo": d(60)}

    def passo(p, rota, corpo=None, usuario=None):
        return api.post(f"{DS}/pdis/{p['id']}{rota}", {"versao": p["versao"], **(corpo or {})}, usuario=usuario)

    presencial = {"justificativa": "Ciência colhida em reunião presencial, ata assinada"}

    def pactuado(p):
        p = passo(p, "/propor", usuario=G)
        p = passo(p, "/pactuar", usuario=G)
        if p["status"] != "PACTUADO":
            p = passo(p, "/pactuar", usuario=CARINA[0]) if p["colaborador_tem_acesso"] else passo(p, "/pactuar", presencial)
        return p

    def concluir_todas(p):
        for a in p["acoes_lista"]:
            if a["status"] == "PENDENTE":
                p = passo(p, f"/acoes/{a['id']}/concluir", {"conclusao": str(HOJE),
                                                           "evidencia": "Atas das mentorias e entregas revisadas"}, usuario=G)
        return p

    feitos = []
    pdi("T103", "TST-LID", 3, [mentoria()])
    feitos.append("rascunho")
    p = pdi("T101", "TST-ORC", 3, [mentoria()])
    p = passo(p, "/propor", usuario=G)
    passo(p, "/pactuar", usuario=G)
    feitos.append("proposto (falta a ciência presencial)")
    pactuado(pdi("T103", "TST-MED", 3, [mentoria()]))
    feitos.append("pactuado")
    p = pactuado(pdi("T102", "TST-ORC", 3, [
        {"tipo": "CURSO", "descricao": "Curso de orçamentação de planejados", "responsavel_id": rh_dsv, "prazo": d(30),
         "treinamento_id": t["id"]},
        {"tipo": "PROJETO", "descricao": "Orçar o residencial Ponta Negra com o coordenador",
         "responsavel_id": ids[CARINA[0]], "prazo": d(60)}]))
    p = passo(p, "/iniciar", usuario=G)
    passo(p, f"/acoes/{p['acoes_lista'][0]['id']}/concluir", {"conclusao": str(HOJE)}, usuario=CARINA[0])
    feitos.append("em andamento (curso concluído, nível inalterado)")
    p = pactuado(pdi("T101", "TST-MED", 3, [mentoria()], requisito_id=requisito["id"] if requisito else None))
    p = concluir_todas(passo(p, "/iniciar", usuario=G))
    p = api.post(f"{DS}/pdis/{p['id']}/checkins", {"data": str(HOJE), "participantes": "Bruno e Gustavo",
                                                   "feedback": "Medições consistentes nas últimas obras",
                                                   "proximos_passos": "Pedir a avaliação"}, usuario=G)
    passo(p, "/solicitar-avaliacao", usuario=G)
    feitos.append("em revisão (aguarda o avaliador)")
    p = pactuado(pdi("T104", "TST-ORC", 3, [mentoria()]))
    p = concluir_todas(passo(p, "/iniciar", usuario=G))
    p = passo(p, "/solicitar-avaliacao", usuario=G)
    passo(p, "/avaliar", {"metodo": "PORTFOLIO", "nivel_observado": 3, "data": str(HOJE),
                          "evidencias": "Portfólio com três orçamentos aprovados pela diretoria"}, usuario=A)
    feitos.append("concluído (nível comprovado)")
    p = pactuado(pdi("T104", "TST-LID", 4, [mentoria()]))
    p = concluir_todas(passo(p, "/iniciar", usuario=G))
    p = passo(p, "/solicitar-avaliacao", usuario=G)
    p = passo(p, "/avaliar", {"metodo": "OBSERVACAO_PRATICA", "nivel_observado": 2, "data": str(HOJE),
                              "evidencias": "Ainda centraliza decisões; precisa delegar a conferência"}, usuario=A)
    passo(p, "/replanejar", {"motivo": "Lacuna em delegação: nova mentoria e projeto-piloto", "novo_fim": d(200)}, usuario=G)
    feitos.append("replanejado (com novo rascunho)")
    return f"({'; '.join(feitos)}; pedido do projeto {'TST-OB1' if requisito else 'não criado'})"


@etapa("RH — domínio 14: universidade e trilhas, capacidade, carreira, onboarding, desempenho, Pessoas 360 e SST")
def rh_dominio14():
    DS = "/desenvolvimento"
    if any(c["codigo"] == "TST-C-NR35" for c in api.get(f"{DS}/cursos")):
        return "(já existia)"
    funcs = {f["matricula"]: f for f in lista("/folha/funcionarios")}
    if not all(m in funcs for m in ("T101", "T102", "T103", "T104")):
        raise Falha("rode antes a etapa de RH (funcionários T101 a T104)")
    comps = {c["codigo"]: c for c in api.get(f"{DS}/competencias")}
    if "TST-NR35" not in comps:
        raise Falha("rode antes a etapa de Competências e PDI")
    usuarios = {u["email"]: u["id"] for u in lista("/usuarios")}
    G = "gestor.obra@teste.local"
    gestor = usuarios[G]
    feitos = []

    # universidade: cursos, trilha publicada e matrículas em estados diferentes
    cursos = {}
    for codigo, nome, comp in (("TST-C-NR35", "Teste — NR-35 trabalho em altura", "TST-NR35"),
                               ("TST-C-ORC", "Teste — Orçamento de planejados", "TST-ORC")):
        c = api.post(f"{DS}/cursos", {"codigo": codigo, "nome": nome, "descricao": "Curso da carga de testes com prova final",
                                      "modalidade": "HIBRIDO", "carga_horaria": 8, "competencia_id": comps[comp]["id"],
                                      "nota_minima": 7, "frequencia_minima": 75, "validade_meses": 24,
                                      "aulas": [{"ordem": 1, "titulo": "Teoria", "duracao_min": 240},
                                                {"ordem": 2, "titulo": "Prática supervisionada", "duracao_min": 240}]})
        cursos[codigo] = api.post(f"{DS}/cursos/{c['id']}/publicar", {"versao": c["versao"]})
    t = api.post(f"{DS}/trilhas", {"codigo": "TST-TR-MONT", "nome": "Teste — Formação de montador", "competencia_id": comps["TST-NR35"]["id"],
                                   "vigencia_inicio": str(HOJE), "etapas": [
                                       {"ordem": 1, "curso_id": cursos["TST-C-NR35"]["id"], "prazo_dias": 30},
                                       {"ordem": 2, "curso_id": cursos["TST-C-ORC"]["id"], "dependencia_ordem": 1, "prazo_dias": 60}]})
    t = api.post(f"{DS}/trilhas/{t['id']}/publicar", {"versao": t["versao"]})
    ms = {m["funcionario_id"]: m for m in api.post(f"{DS}/trilhas/{t['id']}/matricular", {
        "funcionarios": [funcs[x]["id"] for x in ("T101", "T103", "T104")]})}
    m = ms[funcs["T101"]["id"]]  # etapa 1 aprovada (certificado), etapa 2 pendente
    api.post(f"{DS}/matriculas/{m['id']}/etapas/{m['etapas'][0]['id']}/resultado", {"frequencia": 100, "nota": 9, "versao": m["versao"]})
    m = ms[funcs["T103"]["id"]]  # reprovado por nota
    api.post(f"{DS}/matriculas/{m['id']}/etapas/{m['etapas'][0]['id']}/resultado", {"frequencia": 90, "nota": 5, "versao": m["versao"]})
    m = ms[funcs["T104"]["id"]]  # trilha concluída
    m = api.post(f"{DS}/matriculas/{m['id']}/etapas/{m['etapas'][0]['id']}/resultado", {"frequencia": 100, "nota": 10, "versao": m["versao"]})
    api.post(f"{DS}/matriculas/{m['id']}/etapas/{m['etapas'][1]['id']}/resultado", {"frequencia": 95, "nota": 8.5, "versao": m["versao"]})
    feitos.append("trilha com matrícula aprovada, reprovada e concluída")

    # capacidade
    filial = funcs["T101"]["filial_id"]
    eu = api.get("/auth/me")["usuario"]["id"]
    dem = [{"competencia_id": comps["TST-MED"]["id"], "nivel_minimo": 3, "quantidade": 3},
           {"competencia_id": comps["TST-NR35"]["id"], "nivel_minimo": 2, "quantidade": 4}]
    api.post(f"{DS}/capacidade", {"filial_id": filial, "periodo": f"{HOJE.year + 1}-T1", "responsavel_id": eu, "cenario": "OTIMISTA", "demandas": dem})
    p = api.post(f"{DS}/capacidade", {"filial_id": filial, "periodo": f"{HOJE.year}-T4", "responsavel_id": eu, "cenario": "BASE", "demandas": dem})
    p = api.post(f"{DS}/capacidade/{p['id']}/validar", {"versao": p["versao"]})
    api.post(f"{DS}/capacidade/{p['id']}/publicar", {"versao": p["versao"]})
    feitos.append("planos simulado e publicado")

    # carreira
    cargos = lista("/folha/cargos")
    if len(cargos) > 1:
        tc = api.post(f"{DS}/carreira/trilhas", {"nome": "Teste — Projetista a coordenador", "cargo_origem_id": funcs["T102"]["cargo_id"],
                                                 "cargo_destino_id": next(c["id"] for c in cargos if c["id"] != funcs["T102"]["cargo_id"]),
                                                 "tempo_minimo_meses": 6, "requisitos": [
                                                     {"competencia_id": comps["TST-ORC"]["id"], "nivel": 3},
                                                     {"competencia_id": comps["TST-LID"]["id"], "nivel": 3}]})
        api.post(f"{DS}/carreira/interesses", {"trilha_id": tc["id"], "motivacao": "Quero coordenar a equipe de projetos"},
                 usuario=CARINA[0])
        i = api.post(f"{DS}/carreira/interesses", {"trilha_id": tc["id"], "funcionario_id": funcs["T104"]["id"],
                                                   "motivacao": "Indicação do gestor para a coordenação"})
        api.post(f"{DS}/carreira/interesses/{i['id']}/avaliar", {"resultado": "NAO_APTO", "versao": i["versao"],
                                                                 "parecer": "Falta comprovar liderança de equipe (PDI replanejado)"})
        feitos.append("trilha de carreira com interesse aberto e avaliado")

    # onboarding
    mod = api.post(f"{DS}/onboarding/modelos", {"nome": "Teste — Integração de montadores", "itens": [
        {"descricao": "ASO admissional arquivado", "area": "SST", "critico": True, "exige_evidencia": True},
        {"descricao": "Entrega de EPI com ficha assinada", "area": "SST", "prazo_dias": 1, "critico": True, "exige_evidencia": True},
        {"descricao": "Acesso ao sistema e e-mail", "area": "TI", "prazo_dias": 1, "critico": True},
        {"descricao": "Apresentação da equipe e da fábrica", "area": "GESTOR", "prazo_dias": 3}]})
    o = api.post(f"{DS}/onboarding", {"funcionario_id": funcs["T103"]["id"], "modelo_id": mod["id"], "padrinho_id": gestor, "inicio": str(HOJE)})
    o = api.post(f"{DS}/onboarding/{o['id']}/itens/{o['itens'][0]['id']}/concluir", {"evidencia": "ASO arquivado na pasta funcional", "versao": o["versao"]})
    api.post(f"{DS}/onboarding/{o['id']}/itens/{o['itens'][2]['id']}/designar", {"responsavel_id": gestor, "versao": o["versao"]})
    o = api.post(f"{DS}/onboarding", {"funcionario_id": funcs["T102"]["id"], "modelo_id": mod["id"], "inicio": str(HOJE)})
    for item in o["itens"]:
        o = api.post(f"{DS}/onboarding/{o['id']}/itens/{item['id']}/concluir", {"evidencia": "Entregue e conferido pelo RH", "versao": o["versao"]})
    api.post(f"{DS}/onboarding/{o['id']}/concluir", {"versao": o["versao"]})
    feitos.append("onboarding em andamento e concluído (Carina pode avaliar)")

    # ciclo de desempenho
    c = api.post(f"{DS}/desempenho/ciclos", {"codigo": "TST-D26", "nome": "Teste — ciclo de desempenho", "inicio": d(-30), "fim": d(60),
                                             "criterios": [{"codigo": "RES", "nome": "Resultados", "peso": 50},
                                                           {"codigo": "QUA", "nome": "Qualidade do trabalho", "peso": 30},
                                                           {"codigo": "COL", "nome": "Colaboração", "peso": 20}]})
    api.post(f"{DS}/desempenho/ciclos/{c['id']}/participantes", {"participantes": [
        {"funcionario_id": funcs[x]["id"], "gestor_id": gestor} for x in ("T102", "T101", "T104")]})
    c = api.get(f"{DS}/desempenho/ciclos")
    c = next(x for x in c if x["codigo"] == "TST-D26")
    api.post(f"{DS}/desempenho/ciclos/{c['id']}/abrir", {"versao": c["versao"]})
    parts = {p["funcionario_id"]: p for p in api.get(f"{DS}/desempenho/participacoes?ciclo_id={c['id']}")}
    p = parts[funcs["T101"]["id"]]  # sem acesso: RH dispensa a autoavaliação → aguarda o gestor
    api.post(f"{DS}/desempenho/participacoes/{p['id']}/dispensar-autoavaliacao", {"motivo": "Colaborador sem acesso ao sistema", "versao": p["versao"]})
    p = parts[funcs["T104"]["id"]]
    p = api.post(f"{DS}/desempenho/participacoes/{p['id']}/dispensar-autoavaliacao", {"motivo": "Autoavaliação feita em papel e arquivada", "versao": p["versao"]})
    notas = [{"codigo": "RES", "nota": 4}, {"codigo": "QUA", "nota": 5}, {"codigo": "COL", "nota": 3}]
    p = api.post(f"{DS}/desempenho/participacoes/{p['id']}/avaliar", {"notas": notas, "versao": p["versao"]}, usuario=G)
    api.post(f"{DS}/desempenho/participacoes/{p['id']}/devolutiva", {"texto": "Entregas com ótima qualidade; desenvolver a delegação na equipe.",
                                                                    "versao": p["versao"]}, usuario=G)
    feitos.append("ciclo aberto (Carina autoavalia; Bruno aguarda o gestor; Elisa com devolutiva)")

    # Pessoas 360
    api.post(f"{DS}/pessoas/{funcs['T101']['id']}/vinculos", {"filial_id": filial, "tipo": "PRINCIPAL", "inicio": str(HOJE.replace(day=1) - timedelta(days=200))})
    api.post(f"{DS}/pessoas/{funcs['T101']['id']}/papeis", {"papel": "Brigadista", "inicio": d(-60)})
    api.post(f"{DS}/pessoas/{funcs['T104']['id']}/papeis", {"papel": "Membro da CIPA", "inicio": d(-90), "fim": d(275)})

    # SST: CAT emitida, CAT em rascunho e exposição vigente
    cat = {"funcionario_id": funcs["T101"]["id"], "tipo_acidente": "TIPICO", "data_acidente": str(HOJE), "hora_acidente": "10:30:00",
           "horas_trabalhadas": "02:30", "houve_afastamento": True, "local_tipo": "ESTABELECIMENTO", "local_descricao": "Fábrica — seccionadora",
           "parte_corpo": "Mão", "lateralidade": "ESQUERDA", "agente_causador": "Lâmina da seccionadora", "situacao_geradora": "Ajuste da guia",
           "descricao": "Ao ajustar a guia com a máquina desligada, cortou a mão na lâmina exposta.", "atendimento_data": str(HOJE),
           "medico_nome": "Dra. Paula Reis", "medico_crm": "12345/AM", "cid": "S61.0", "natureza_lesao": "Corte superficial",
           "diagnostico": "Ferimento corto-contuso sem lesão de tendão", "dias_afastamento": 5}
    ccat = api.post("/folha/cats", cat)
    api.post(f"/folha/cats/{ccat['id']}/emitir", {"versao": ccat["versao"]})
    api.post("/folha/cats", {**cat, "funcionario_id": funcs["T103"]["id"], "houve_afastamento": False, "atendimento_data": None,
                             "medico_nome": None, "medico_crm": None, "cid": None, "diagnostico": None, "natureza_lesao": None,
                             "dias_afastamento": None, "data_acidente": d(-1), "parte_corpo": "Pé", "lateralidade": "DIREITA",
                             "descricao": "Uma chapa escorregou do carrinho e atingiu o pé (CAT ainda em rascunho)."})
    e = api.post("/folha/exposicoes", {"funcionario_id": funcs["T103"]["id"], "inicio": d(-20), "setor": "Marcenaria",
                                       "atividade": "Corte e usinagem de chapas de MDF", "responsavel_nome": "Eng. Marcos Lima",
                                       "responsavel_conselho": "CREA", "responsavel_registro": "AM-12345", "agentes": [
                                           {"codigo": "02.01.001", "descricao": "Ruído contínuo", "avaliacao": "QUANTITATIVA",
                                            "intensidade": 88, "limite": 85, "unidade": "dB(A)", "epi": "Protetor auricular tipo concha",
                                            "ca_epi": "5745", "eficaz": True},
                                           {"codigo": "01.18.001", "descricao": "Poeira de madeira", "avaliacao": "QUALITATIVA",
                                            "epi": "Respirador PFF2", "ca_epi": "38504", "eficaz": True}]})
    api.post(f"/folha/exposicoes/{e['id']}/ativar", {"versao": e["versao"]})
    feitos.append("CAT emitida (S-2210), CAT em rascunho e exposição vigente (S-2240)")
    return f"({'; '.join(feitos)})"


@etapa("PDI pelo organograma: chefe da área, proposta da colaboradora e geração em lote pelo RH")
def pdi_organograma():
    DS = "/desenvolvimento"
    funcs = {f["matricula"]: f for f in lista("/folha/funcionarios")}
    usuarios = {u["email"]: u["id"] for u in lista("/usuarios")}
    if "T102" not in funcs or CARINA[0] not in usuarios:
        raise Falha("rode antes as etapas de RH e de Competências e PDI")
    gestor = usuarios["gestor.obra@teste.local"]
    dep = funcs["T102"]["departamento_id"]
    def achatar(itens):
        for n in itens:
            yield n
            yield from achatar(n.get("filhos", []))
    arvore = api.get("/corporativo/organograma")
    nos = {n["codigo"]: n for n in achatar(arvore)}
    if "TST-OBRAS" not in nos:  # abaixo da área do topo, quando já houver uma
        api.post("/corporativo/organograma", {"codigo": "TST-OBRAS", "nome": "Teste — Engenharia de obras", "tipo": "SETOR",
                                              "chefe_id": gestor, "departamento_id": dep,
                                              "pai_id": arvore[0]["id"] if arvore else None})
    comps = {c["codigo"]: c for c in api.get(f"{DS}/competencias")}
    ciclo = next(c for c in api.get(f"{DS}/ciclos") if c["codigo"] == "TST-2026")
    feitos = []
    meus = api.get(f"{DS}/pdis?escopo=meus", usuario=CARINA[0])
    if not any(x.get("origem") == "COLABORADOR" for x in meus):
        prop = api.post(f"{DS}/meu-pdi", {
            "ciclo_id": ciclo["id"], "competencia_id": comps["TST-LID"]["id"], "nivel_alvo": 2,
            "objetivo": "Coordenar uma equipe pequena de montagem em obra residencial",
            "indicador": "Conduzir duas montagens com a equipe sem retrabalho", "inicio": str(HOJE), "fim": d(150),
            "acoes": [{"tipo": "MENTORIA", "descricao": "Acompanhar o gestor em duas montagens", "responsavel_id": usuarios[CARINA[0]],
                       "prazo": d(60)}]}, usuario=CARINA[0])
        api.post(f"{DS}/pdis/{prop['id']}/propor", {"versao": prop["versao"]}, usuario=CARINA[0])
        feitos.append(f"proposta {prop['numero']} da Carina aguardando o gestor")
    lote = api.post(f"{DS}/pdis/lote", {
        "ciclo_id": ciclo["id"], "competencia_id": comps["TST-NR35"]["id"], "nivel_alvo": 2,
        "objetivo": "Todos da engenharia de obras habilitados para trabalho em altura",
        "indicador": "Certificado NR-35 válido e avaliação prática aprovada", "inicio": str(HOJE), "fim": d(120),
        "departamento_id": dep, "somente_lacuna": True}, usuario="rh.desenvolvimento@teste.local")
    feitos.append(f"lote NR-35: {len(lote['criados'])} criados, {len(lote['ignorados'])} de fora")
    return "(" + "; ".join(feitos) + ")"


@etapa("Engenharia técnica e Projetos: briefing, desenvolvimento com revisões presas ao hash, linha de base e aceite técnico")
def engenharia_tecnica_e_projetos():
    import hashlib
    E = "/engenharia"
    C, L, G = "eng.consultor@teste.local", "eng.lider@teste.local", "eng.gerente@teste.local"
    feitos = []
    contratos = [c for c in api.get(f"{E}/contratos", usuario=G) if (c.get("numero_contrato") or "").startswith("TST-ENG")]
    alvos = []
    for c in contratos:
        det = api.get(f"{E}/contratos/{c['id']}", usuario=G)
        aprovados = [a for a in det["ambientes_detalhe"] if a["situacao"] in ("APROVADO", "PASSADO")]
        if aprovados:
            alvos.append((det, aprovados))
    if not alvos:
        feitos.append("engenharia: nenhum ambiente com medição aprovada")
    elif api.get(f"{E}/contratos/{alvos[0][0]['id']}/desenvolvimentos", usuario=G):
        feitos.append("engenharia: já existia")
    else:
        consultor = next(u["id"] for u in lista("/usuarios") if u["email"] == C)
        item = {"codigo": "M1", "descricao": "Armário superior", "material": "MDF 18mm", "acabamento": "Branco TX",
                "largura_mm": 1200, "altura_mm": 700, "profundidade_mm": 350, "eletrica": "1 ponto LED"}
        for det, _ in alvos[:2]:
            if not any(b["status"] == "APROVADO" for b in api.get(f"{E}/contratos/{det['id']}/briefings", usuario=G)):
                b = api.post(f"{E}/contratos/{det['id']}/briefings", {
                    "estilo": "Contemporâneo", "moradores": "Casal com dois filhos; cozinha usada todos os dias",
                    "necessidades": "Muito armazenamento e ilha para refeições rápidas",
                    "stakeholders": [{"nome": "Cliente titular", "papel": "Cliente", "decisor": True}]}, usuario=G)
                api.post(f"{E}/briefings/{b['id']}/aprovar", {"evidencia": "Aprovado em reunião com o cliente", "versao": b["versao"]},
                         usuario=G)

        def subir_doc(d, conteudo, nome):
            r = api._req("POST", f"{E}/desenvolvimentos/{d['id']}/documento", usuario=G,
                         files={"arquivo": (nome, conteudo, "application/pdf")})
            return r

        det, amb = alvos[0]
        # A: R0 devolvida → R1 aprovada → liberada → aguardando aceite do cliente
        d = api.post(f"{E}/contratos/{det['id']}/desenvolvimentos", {"ambiente_id": amb[0]["id"], "projetista_id": consultor}, usuario=G)
        d = subir_doc(d, b"%PDF-1.4 TESTE R0", "projeto-r0.pdf")
        d = api.put(f"{E}/desenvolvimentos/{d['id']}/revisao", {"versao_descritivo": "Layout inicial", "itens": [item], "versao": d["versao"]}, usuario=G)
        d = api.post(f"{E}/desenvolvimentos/{d['id']}/submeter", {"versao": d["versao"]}, usuario=G)
        d = api.post(f"{E}/desenvolvimentos/{d['id']}/apontamentos", {"item": "M1", "gravidade": "CRITICA", "localizacao": "Parede da coifa",
                                                                     "descricao": "Armário sem distância mínima da coifa"}, usuario=L)
        d = api.post(f"{E}/desenvolvimentos/{d['id']}/devolver", {"parecer": "Corrigir a altura sobre a coifa", "versao": d["versao"]}, usuario=L)
        d = api.post(f"{E}/desenvolvimentos/{d['id']}/nova-revisao", {"motivo": "Correção do apontamento crítico", "versao": d["versao"]}, usuario=G)
        d = subir_doc(d, b"%PDF-1.4 TESTE R1 corrigido", "projeto-r1.pdf")
        d = api.put(f"{E}/desenvolvimentos/{d['id']}/revisao", {"itens": [{**item, "altura_mm": 600}], "versao": d["versao"]}, usuario=G)
        ap = d["revisoes"][0]["apontamentos"][0]
        d = api.post(f"{E}/desenvolvimentos/{d['id']}/apontamentos/{ap['id']}/tratar", {"estado": "CORRIGIDO",
                                                                                      "tratativa": "Altura reduzida para 600 mm"}, usuario=G)
        d = api.post(f"{E}/desenvolvimentos/{d['id']}/submeter", {"versao": d["versao"]}, usuario=G)
        d = api.post(f"{E}/desenvolvimentos/{d['id']}/aprovar", {"hash_documento": hashlib.sha256(b"%PDF-1.4 TESTE R1 corrigido").hexdigest(),
                                                                "parecer": "Aprovado tecnicamente", "versao": d["versao"]}, usuario=L)
        d = api.post(f"{E}/desenvolvimentos/{d['id']}/liberar", {"versao": d["versao"]}, usuario=G)
        api.post(f"{E}/desenvolvimentos/{d['id']}/entregar", {"versao": d["versao"]}, usuario=G)
        feitos.append("desenvolvimento R1 liberado aguardando aceite do cliente")
        # B: R0 em conferência com apontamento crítico aberto
        segundo = amb[1] if len(amb) > 1 else (alvos[1][1][0] if len(alvos) > 1 else None)
        det_b = det if len(amb) > 1 else (alvos[1][0] if len(alvos) > 1 else None)
        if segundo:
            d = api.post(f"{E}/contratos/{det_b['id']}/desenvolvimentos", {"ambiente_id": segundo["id"], "projetista_id": consultor}, usuario=G)
            d = subir_doc(d, b"%PDF-1.4 TESTE B R0", "projeto-b-r0.pdf")
            d = api.put(f"{E}/desenvolvimentos/{d['id']}/revisao", {"itens": [{**item, "codigo": "B1", "descricao": "Painel ripado"}],
                                                                  "versao": d["versao"]}, usuario=G)
            d = api.post(f"{E}/desenvolvimentos/{d['id']}/submeter", {"versao": d["versao"]}, usuario=G)
            api.post(f"{E}/desenvolvimentos/{d['id']}/apontamentos", {"item": "B1", "gravidade": "CRITICA", "localizacao": "Tomada atrás do painel",
                                                                     "descricao": "Painel cobre a tomada da TV"}, usuario=L)
            feitos.append("desenvolvimento R0 em conferência com apontamento crítico")

    # Projetos: linha de base e entrega com arquivo aguardando aceite técnico
    prj = next((x for x in lista("/projetos/projetos") if x["codigo"] == "TST-OB1"), None)
    if prj and not api.get(f"/projetos/projetos/{prj['id']}/linhas-base"):
        api.post(f"/projetos/projetos/{prj['id']}/linhas-base", {"nome": "Cronograma aprovado", "motivo": "Aprovação do cronograma com o cliente"})
        ativ = next((a for a in lista(f"/projetos/atividades?projeto_id={prj['id']}")), None)
        eu = api.get("/auth/me")["usuario"]["id"]
        e = api.post("/projetos/entregas", {"projeto_id": prj["id"], "atividade_id": ativ["id"] if ativ else None, "entregavel": "Cozinha montada",
                                            "versao": "1", "data_entrega": str(HOJE), "responsavel_entrega_id": eu, "aceitador": "Cliente",
                                            "criterio_aceite": "Vistoria sem pendências",
                                            "checkpoints": [{"criterio": "Nivelamento", "evidencia": "fotos.zip"}]})
        api.post(f"/projetos/entregas/{e['id']}/registrar")
        api._req("POST", f"/projetos/entregas/{e['id']}/arquivos", files={"arquivo": ("as-built.pdf", b"%PDF as-built TESTE", "application/pdf")})
        feitos.append("projeto TST-OB1 com linha de base e entrega aguardando aceite técnico")
    return f"({'; '.join(feitos)})"


@etapa("Qualidade WF-06: não conformidades em contenção e em investigação, com CAPA aguardando o plano")
def qualidade_wf06():
    Q = "/qualidade"
    ncs = {n.get("descricao"): n for n in lista(f"{Q}/nao-conformidades")}
    eu = api.get("/auth/me")["usuario"]["id"]
    usuarios = {u["email"]: u["id"] for u in lista("/usuarios")}
    resp = usuarios.get("aprovador@teste.local", eu)
    feitos = []
    for titulo, sev, ate in (("TESTE WF06 Painel empenado na linha de corte", "ALTA", "investigacao"),
                             ("TESTE WF06 Riscos no acabamento de portas", "MEDIA", "contida"),
                             ("TESTE WF06 Etiqueta trocada na expedição", "BAIXA", "registrada")):
        nc = ncs.get(titulo) or api.post(f"{Q}/nao-conformidades", {
            "origem": "INTERNA", "descricao": titulo, "severidade": sev, "responsavel_id": eu, "servico_afetado": "Fábrica",
            "evidencias": [{"arquivo": "foto-teste.jpg", "tipo": "FOTO", "coletado_em": d(-1)}]})
        if api.get(f"{Q}/nao-conformidades/{nc['id']}/tratamento").get("registrado"):
            feitos.append(f"{sev.lower()}: já existia")
            continue
        t = api.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento", {"detectado_em": f"{d(-1)}T08:30:00",  # servidor em UTC
                                                                      "itens": [{"atividade": "Linha de corte — turno A", "quantidade": 12}]})
        if ate != "registrada":
            t = api.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento/conter", {"versao": t["versao"], "contencoes": [
                {"acao": "Segregar e identificar as peças afetadas", "responsavel_id": resp, "prazo": str(HOJE)}]})
        if ate == "investigacao":
            t = api.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento/causas", {
                "metodo": "ISHIKAWA", "hipotese": "Umidade do depósito acima de 70%", "prova": "Higrômetro marcou 75% por três dias"})
            api.post(f"{Q}/nao-conformidades/{nc['id']}/tratamento/investigar", {"versao": t["versao"]})
        feitos.append(f"{sev.lower()}: {ate}")
    return f"({'; '.join(feitos)})"


@etapa("Compras WF-05: fornecedores convidado, aguardando a Qualidade e habilitado com scorecard calculado")
def compras_desenvolvimento_fornecedor():
    C = "/compras"
    if api.get(f"{C}/fornecedores-ciclo"):
        return "(já existia)"
    forns = {p["nome"]: p["id"] for p in lista("/cadastros/parceiros?eh_fornecedor=true")}
    cats = {c["codigo"]: c for c in lista(f"{C}/categorias")}
    cat = cats.get("TSTMDF") or api.post(f"{C}/categorias", {"codigo": "TSTMDF", "nome": "Teste — Chapas e painéis",
                                                              "exige_homologacao": False, "documentos_exigidos": "CNPJ,CERTIDAO_FGTS"})

    def doc(token, tipo, dias=None):
        corpo = {"tipo": tipo, "emissao": d(-10)}
        if dias:
            corpo["validade"] = d(dias)
        api._req("POST", f"{C}/convites-fornecedor/{token}/documentos", data=corpo,
                 files={"arquivo": (f"{tipo}.pdf", b"%PDF-1.4 documento de teste", "application/pdf")})

    feitos = []
    nomes = [n for n in ("Madeireira Amazonas Ltda", "Ferragens Norte Distribuidora Ltda", "Iluminação LED Brasil Ltda") if n in forns]
    for nome, risco, ate in zip(nomes, ("ALTO", "BAIXO", "MEDIO"), ("qualidade", "habilitado", "convidado")):
        c = api.post(f"{C}/fornecedores-ciclo/convites", {"fornecedor_id": forns[nome], "categorias": [cat["id"]], "risco": risco})
        if ate == "convidado":
            feitos.append(f"{nome}: convidado (código gerado)")
            continue
        token = c["token_convite"]
        doc(token, "CNPJ")
        doc(token, "CERTIDAO_FGTS", 120)
        api.post(f"{C}/convites-fornecedor/{token}/concluir")
        c = api.get(f"{C}/fornecedores-ciclo/{c['id']}")
        for dd in c["documentos"]:
            c = api.post(f"{C}/fornecedores-ciclo/{c['id']}/documentos/{dd['id']}/revisar", {"valido": True})
        q = c["qualificacoes"][0]
        c = api.post(f"{C}/fornecedores-ciclo/{c['id']}/qualificacoes/{q['id']}/avaliar", {
            "criterios": [{"criterio": "Capacidade produtiva", "peso": 60, "nota": 85, "evidencia": "Visita à fábrica"},
                          {"criterio": "Sistema da qualidade", "peso": 40, "nota": 80, "evidencia": "Procedimentos auditados"}],
            "visitas": [{"data": d(-3), "resultado": "Fábrica organizada; estoque coberto"}], "versao": c["versao"]})
        c = api.post(f"{C}/fornecedores-ciclo/{c['id']}/qualificacoes/{q['id']}/aprovar", {
            "papel": "COMPRAS", "parecer": "Atende aos critérios de compra", "versao": c["versao"]})
        if ate == "habilitado":
            api.post(f"{C}/fornecedores-ciclo/{c['id']}/scorecards", {"inicio": d(-90), "fim": str(HOJE)})
            feitos.append(f"{nome}: habilitado com scorecard calculado")
        else:
            feitos.append(f"{nome}: aguardando a aprovação da Qualidade (risco alto)")
    return f"({'; '.join(feitos)})"


@etapa("Serviços WF-10: OS despachada para campo e OS concluída aguardando a validação do pós-venda")
def servicos_campo():
    S = "/servicos"
    ordens = lista(f"{S}/ordens")
    if any((o.get("descricao_escopo") or "").startswith("TESTE CAMPO") for o in ordens):
        return "(já existia)"
    tecs = lista(f"{S}/tecnicos")
    servs = lista(f"{S}/catalogo")
    if not tecs or not servs:
        raise Falha("rode antes a etapa de Serviços (técnico e catálogo)")
    tec, serv = tecs[0], servs[0]
    dia = None
    for n in range(1, 20):
        dd = HOJE + timedelta(days=n)
        if api.get(f"{S}/tecnicos/{tec['id']}/disponibilidade", params={"data": str(dd)}).get("util"):
            dia = dd
            break
    feitos = []
    for k, (titulo, ate) in enumerate((("TESTE CAMPO Instalação de painel ripado", "despachada"),
                                       ("TESTE CAMPO Regulagem de portas da cozinha", "concluida"))):
        o = api.post(f"{S}/ordens", {"cliente_id": CTX["clientes"][0], "servico_id": serv["id"], "descricao_escopo": titulo,
                                     "atividades": [{"tarefa": titulo.replace("TESTE CAMPO ", ""), "servico_id": serv["id"], "horas_previstas": 2}]})
        campo = api.get(f"{S}/ordens/{o['id']}/campo")
        hab = (tec.get("habilidades") or "").split(",")[0].strip() or None
        api.put(f"{S}/ordens/{o['id']}/campo/tarefas", {"tarefas": [{"atividade_id": campo["tarefas"][0]["atividade_id"],
                                                                      "habilidade": hab, "tempo_previsto_min": 120}]})
        ini = 9 + 3 * k
        api.post(f"{S}/ordens/{o['id']}/agendar", {"tecnico_id": tec["id"], "inicio": f"{dia}T{ini:02d}:00:00", "fim": f"{dia}T{ini + 2:02d}:00:00"})
        api.post(f"{S}/ordens/{o['id']}/campo/despachar")
        if ate == "concluida":
            api.post(f"{S}/ordens/{o['id']}/campo/entrada", {"latitude": -3.0925, "longitude": -60.0187, "ocorrencia": "Cliente presente"})
            from app.modules.servicos.models import ExecucaoOS
            with SessionLocal() as db:
                eid = db.scalar(select(ExecucaoOS.id).where(ExecucaoOS.os_id == o["id"], ExecucaoOS.estado == "EM_ANDAMENTO"))
            agora_ = datetime.now()
            itens = api.get(f"{S}/execucoes/{eid}").get("itens", []) if eid else []
            api.put(f"{S}/execucoes/{eid}", {"chegada": (agora_ - timedelta(hours=1)).isoformat(timespec="seconds"),
                                             "saida": agora_.isoformat(timespec="seconds"), "procedimentos": "Regulagem das dobradiças e alinhamento",
                                             "itens": [{"id": i["id"], "resultado": "OK", "evidencia": "foto.jpg"} if i.get("tipo") == "OK_NOK"
                                                       else {"id": i["id"], "valor_medido": 220} for i in itens]})
            api.post(f"{S}/ordens/{o['id']}/campo/saida", {"ocorrencia": "Serviço finalizado"})
            api.post(f"{S}/ordens/{o['id']}/campo/concluir")
        feitos.append(f"OS {o['numero']}: {ate}")
    return f"({'; '.join(feitos)})"


@etapa("Expansão (marketing, showroom, PLM, PMO, inovação, BPM e TI): registros em vários estados")
def expansao_dominios():
    X = "/expansao"
    if api.get(f"{X}/campanha"):
        return "(já existia)"
    coligada = CTX["coligada"]
    perfis = {(p["sistema"], p["codigo"]): p["id"] for p in lista("/perfis")}
    usuarios = {u["email"]: u for u in lista("/usuarios")}
    feitos = []
    for email, nome, perfil in (("marketing@teste.local", "Marina Marketing", "EXP_GESTOR"), ("showroom@teste.local", "Sofia Showroom", "EXP_OPERADOR")):
        u = usuarios.get(email) or api.post("/usuarios", {"nome": nome, "email": email, "senha": SENHA, "admin": False, "trocar_senha": False})
        api.put(f"/usuarios/{u['id']}/acessos", {"acessos": [{"coligada_id": coligada, "sistema": "EXPANSAO", "perfil_id": perfis[("EXPANSAO", perfil)],
                                                              "supervisor": False}], "filiais": []})
        usuarios[email] = u
    M = "marketing@teste.local"
    eu = api.get("/auth/me")["usuario"]["id"]
    filial = CTX["filial"]

    def novo(tipo, dados, **extra):
        return api.post(f"{X}/{tipo}", {"dados": dados, **extra})

    def acao(tipo, r, nome, usuario=None, motivo=None, **dados):
        return api.post(f"{X}/{tipo}/{r['id']}/acoes/{nome}", {"versao": r["versao"], "motivo": motivo, "dados": dados}, usuario=usuario)

    def item(tipo, r, grade, **dados):
        return api.post(f"{X}/{tipo}/{r['id']}/itens/{grade}", {"versao": r["versao"], "dados": dados})

    # marketing
    mat = novo("material_marca", {"titulo": "Teste — Arte cozinhas Bontempo", "marca": "Bontempo", "tipo_peca": "ARTE"})
    mat = api._req("POST", f"{X}/material_marca/{mat['id']}/anexos", files={"arquivo": ("arte.png", b"\x89PNG\r\n\x1a\narte-teste", "image/png")})
    mat = acao("material_marca", mat, "revisar")
    mat = acao("material_marca", mat, "aprovar", usuario=M)
    seg = novo("segmento", {"titulo": "Teste — Arquitetos de Manaus", "criterios": "Arquitetos ativos com projeto nos últimos 12 meses",
                            "base_legal": "CONSENTIMENTO", "canais_permitidos": ["EMAIL", "WHATSAPP"]})
    seg = acao("segmento", seg, "simular", tamanho_estimado=120, com_consentimento=80)
    seg = acao("segmento", seg, "ativar", usuario=M)
    camp = novo("campanha", {"codigo": "TST-CMP1", "titulo": "Teste — Semana das cozinhas", "objetivo": "Levar arquitetos ao showroom",
                             "marca": "Bontempo", "segmento_id": seg["id"], "inicio": str(HOJE), "fim": d(30), "orcamento_referencia": 15000})
    camp = item("campanha", camp, "canais", canal="EMAIL", material_id=mat["id"], versao=1)
    camp = acao("campanha", camp, "revisar")
    camp = acao("campanha", camp, "publicar", usuario=M)
    camp = item("campanha", camp, "leads", nome="Ana Arquiteta", origem="FORMULARIO", consentimento=True, base_legal="CONSENTIMENTO", status="QUALIFICADO")
    camp = item("campanha", camp, "leads", nome="Bruno sem consentimento", origem="EVENTO", consentimento=False, status="NOVO")
    acao("campanha", camp, "executar")
    novo("evento_marketing", {"titulo": "Teste — Café com arquitetos", "marca": "Bontempo", "publico": "ARQUITETOS", "local": "Showroom Manaus",
                              "data": f"{d(15)}T18:00", "capacidade": 40, "orcamento_referencia": 5000,
                              "objetivo": "Apresentar a linha nova para arquitetos parceiros", "material_id": mat["id"]})
    feitos.append("marketing")
    # showroom
    ag = novo("agenda_showroom", {"titulo": "Teste — Visita Helena", "espaco": "Sala Cozinhas", "inicio": f"{d(2)}T10:00", "fim": f"{d(2)}T11:00",
                                  "consultor_id": eu, "visitante": "Helena Costa", "finalidade": "PROJETO"}, filial_id=filial)
    acao("agenda_showroom", ag, "confirmar")
    am = novo("amostra", {"titulo": "Teste — Porta laca branca", "codigo": "TST-AM1", "marca": "Bontempo", "condicao": "NOVA"}, filial_id=filial)
    novo("amostra", {"titulo": "Teste — Tampo quartzo", "codigo": "TST-AM2", "marca": "Bontempo", "condicao": "BOA"}, filial_id=filial)
    emp = novo("emprestimo_amostra", {"titulo": "Teste — Amostra para arquiteta", "responsavel_id": eu, "data_retirada": str(HOJE),
                                      "data_prevista_retorno": d(7), "condicao_saida": "NOVA"}, filial_id=filial)
    emp = item("emprestimo_amostra", emp, "itens", amostra_id=am["id"], qtd=1)
    acao("emprestimo_amostra", emp, "emprestar")
    at = novo("atendimento_consultivo", {"titulo": "Teste — Atendimento casal Souza", "data_hora": f"{HOJE}T09:00", "consultor_id": eu,
                                         "visitante": "Casal Souza", "origem": "ESPONTANEA", "finalidade": "PROJETO",
                                         "briefing": "Cozinha em L com ilha e despensa", "base_legal": "CONSENTIMENTO", "retencao_ate": d(365)},
               filial_id=filial)
    at = item("atendimento_consultivo", at, "interesses", marca="Bontempo", categoria="Cozinha", ambiente="Cozinha")
    at = item("atendimento_consultivo", at, "seguimentos", acao="Enviar proposta", responsavel_id=eu, prazo=d(3))
    acao("atendimento_consultivo", at, "registrar_briefing")
    feitos.append("showroom")
    # PLM, PMO, inovação, BPM e TI
    prod = lista("/cadastros/produtos")[0]["id"]
    eco = novo("eco", {"titulo": "Teste — Dobradiça com amortecedor", "produto_id": prod, "versao_base": "R1", "motivo": "QUALIDADE",
                       "descricao": "Troca da dobradiça comum pela amortecida", "impacto": "MEDIO"})
    eco = item("eco", eco, "alteracoes", componente="Dobradiça", antes="Comum", depois="Amortecida", justificativa="Ruído e desgaste")
    eco = item("eco", eco, "impactos", pedido="Pedidos em aberto mantêm R1", custo=3.5, prazo=0)
    for a in ("analisar", "desenvolver", "testar"):
        eco = acao("eco", eco, a, usuario=M if a == "desenvolver" else None)
    ini = novo("iniciativa", {"titulo": "Teste — Novo showroom Ponta Negra", "objetivo": "Ampliar visitas qualificadas", "patrocinador_id": eu,
                              "dono_negocio_id": eu, "beneficio_esperado": "Mais 30% de visitas por mês", "prioridade": "ALTA", "investimento": 250000})
    ini = item("iniciativa", ini, "alternativas", cenario="Reforma do espaço atual", beneficio="Menor custo", risco="Obra com loja aberta")
    ini = acao("iniciativa", ini, "avaliar")
    ini = acao("iniciativa", ini, "priorizar", usuario=M, pontuacao=82)
    novo("risco_portfolio", {"titulo": "Teste — Fornecedor único de vidro temperado", "descricao": "Atraso do vidro atrasa várias obras",
                             "probabilidade": 4, "impacto": 4, "areas": ["Obras", "Compras"]})
    novo("ideia", {"titulo": "Teste — Agenda online do showroom", "problema": "Clientes desistem de agendar por telefone",
                   "proposta": "Agenda online com confirmação por mensagem"})
    mel = novo("melhoria", {"titulo": "Teste — Segundo caixa no sábado", "problema": "Fila longa no sábado", "acao": "Abrir o segundo caixa aos sábados",
                            "indicador": "Espera (min)", "baseline": 15, "meta": 5})
    acao("melhoria", mel, "implantar")
    mti = novo("mudanca_ti", {"titulo": "Teste — Índice na tabela de títulos", "servico": "ERP", "solicitante_id": eu, "impacto": "MEDIO", "risco": "MEDIO",
                              "plano_rollback": "Remover o índice criado", "envolve_banco": True})
    mti = acao("mudanca_ti", mti, "analisar")
    mti = item("mudanca_ti", mti, "testes", caso="Consulta de títulos vencidos", resultado="OK", evidencia="Plano de execução anexado")
    acao("mudanca_ti", mti, "testar")
    novo("redesenho_processo", {"titulo": "Teste — Aprovação de compras", "dono_processo_id": eu, "problema": "Aprovação leva 5 dias em média",
                                "baseline": "5 dias", "objetivo": "Aprovar em até 1 dia útil"})
    feitos.append("PLM, PMO, inovação, BPM e TI")
    return f"({'; '.join(feitos)}; usuários marketing@ e showroom@teste.local)"


@etapa("Fluxos F01–F18: saneamento cadastral pendente (F17) e conferência do monitor")
def fluxos_saneamento():
    if api.get("/cadastros/saneamento"):
        return "(já existia)"
    sistemas = {x["codigo"]: x for x in api.get("/integracoes/sistemas")}
    rm = sistemas.get("TOTVS-RM") or api.post("/integracoes/sistemas", {"codigo": "TOTVS-RM", "nome": "TOTVS RM (legado)", "tipo": "ERP",
                                                                       "observacao": "Cadastro para conferência de vínculos; nada é enviado"})
    cli = next(p for p in api.get("/cadastros/parceiros?eh_cliente=true") if p.get("cpf_cnpj"))
    api.post("/cadastros/saneamento", {"tipo": "VINCULO_EXTERNO", "parceiro_id": cli["id"], "sistema_id": rm["id"], "id_externo": "C-TESTE-01",
                                       "documento_externo": cli["cpf_cnpj"], "justificativa": "Teste — mesmo cliente no RM, documento confere"})
    api.post("/cadastros/saneamento", {"tipo": "ALTERACAO", "parceiro_id": cli["id"], "alteracoes": {"telefone": "92988887777"},
                                       "justificativa": "Teste — telefone atualizado pelo cliente"})
    fl = api.get("/integracoes/fluxos")
    if len(fl) != 18:
        raise Falha(f"monitor devolveu {len(fl)} fluxos")
    com_evento = sum(1 for f in fl if f["total"])
    return f"(2 propostas aguardando aprovação de outra pessoa; {com_evento} de 18 fluxos já com eventos)"


@etapa("Domínios 01 e 02: mudança organizacional, delegação proposta, caixa de entrada de cadastros e regra de qualidade")
def dominios_01_02():
    if api.get("/corporativo/mudancas-org"):
        return "(já existia)"
    feitos = []
    arvore = api.get("/corporativo/organograma")
    nos = []

    def achatar(lista):
        for n in lista:
            nos.append(n)
            achatar(n.get("filhos") or [])
    achatar(arvore)
    topo = next((n for n in nos if not n.get("pai_id")), None)
    if topo is None:
        topo = api.post("/corporativo/organograma", {"codigo": "PRES", "nome": "Presidência", "tipo": "PRESIDENCIA"})
    p = api.post("/corporativo/mudancas-org", {
        "titulo": "Teste — Gerência de Experiência do Cliente", "justificativa": "Unificar showroom e pós-venda sob uma gerência",
        "vigencia": d(7), "mudancas": [{"acao": "CRIAR", "codigo": "GEXP", "nome": "Gerência de Experiência", "tipo": "GERENCIA", "pai_id": topo["id"]}]})
    api.post(f"/corporativo/mudancas-org/{p['id']}/enviar", {"versao": p["versao"]})
    feitos.append("mudança organizacional em análise")
    usuarios = {u["email"]: u for u in lista("/usuarios")}
    a, b = usuarios.get("marketing@teste.local"), usuarios.get("showroom@teste.local")
    if a and b:
        api.post("/workflow/delegacoes", {"usuario_origem_id": a["id"], "substituto_id": b["id"], "inicio": d(1), "fim": d(15),
                                          "limite_valor": 5000, "justificativa": "Teste — férias da gestora de marketing", "ativa": False})
        feitos.append("delegação proposta")
    c = api.post("/cadastros/casos", {"entidade": "PARCEIRO", "origem": "PORTAL", "dados": {
        "tipo_pessoa": "J", "cpf_cnpj": "45997418000153", "nome": "Teste — Marcenaria Nova Era Ltda", "uf": "AM", "cidade": "Manaus",
        "eh_cliente": False, "eh_fornecedor": True, "email": "contato@novaera.teste"}})
    api.post(f"/cadastros/casos/{c['id']}/validar", {"versao": c["versao"]})
    feitos.append("pedido de cadastro verificado (aguarda homologação de outra pessoa)")
    api._req("POST", "/cadastros/regras-qualidade", esperado=(200, 201, 422), json={"codigo": "PAR-EMAIL", "entidade": "PARCEIRO", "campo": "email", "tipo": "OBRIGATORIO",
                                             "descricao": "Parceiro com e-mail para contato", "severidade": "MEDIA"})
    feitos.append("regra de qualidade em rascunho (compartilhada pelo grupo)")
    return f"({'; '.join(feitos)})"


@etapa("Domínio 03: catálogo de serviços internos (TI, RH, Facilities) e um chamado aguardando o solicitante")
def portal_servicos():
    if api.get("/portal/servicos"):
        return "(já existia)"
    usuarios = {u["email"]: u for u in lista("/usuarios")}
    executor = usuarios.get("showroom@teste.local")
    execs = [executor["id"]] if executor else []
    ti = api.post("/portal/servicos", {"codigo": "TI-ACESSO", "nome": "Acesso a sistema", "area": "TI", "sla_horas": 8, "executores": execs,
                                       "descricao": "Liberação de acesso ao ERP, BI ou e-mail corporativo", "campos": [
                                           {"nome": "sistema", "rotulo": "Sistema", "tipo": "opcao", "opcoes": ["ERP", "BI", "E-mail"], "obrigatorio": True},
                                           {"nome": "justificativa", "rotulo": "Justificativa", "tipo": "texto_longo", "obrigatorio": True},
                                           {"nome": "risco", "rotulo": "Avaliação de risco (TI)", "tipo": "texto", "confidencial": True}]})
    api.post("/portal/servicos", {"codigo": "RH-DECL", "nome": "Declaração de vínculo", "area": "RH", "sla_horas": 72,
                                  "descricao": "Declaração de vínculo ou de renda para banco, escola ou aluguel", "campos": [
                                      {"nome": "tipo", "rotulo": "Tipo", "tipo": "opcao", "opcoes": ["Vínculo", "Renda"], "obrigatorio": True},
                                      {"nome": "destinatario", "rotulo": "Para quem", "tipo": "texto", "obrigatorio": True}]})
    api.post("/portal/servicos", {"codigo": "FAC-REPARO", "nome": "Pequeno reparo", "area": "FACILITIES", "sla_horas": 24,
                                  "descricao": "Lâmpada, tomada, porta ou mobiliário", "campos": [
                                      {"nome": "local", "rotulo": "Local", "tipo": "texto", "obrigatorio": True},
                                      {"nome": "urgente", "rotulo": "Impede o trabalho?", "tipo": "booleano"}]})
    c = api.post("/portal/chamados", {"servico_id": ti["id"], "titulo": "Teste — acesso ao BI de vendas",
                                      "respostas": {"sistema": "BI", "justificativa": "Acompanhar vendas por loja"}})
    return f"(3 serviços; chamado {c['numero']} em triagem — executor: showroom@teste.local)"


@etapa("Domínios 04 e 05: NC de fornecimento aberta numa OC (para o fornecedor contestar no portal)")
def compras_dominio04():
    if api.get("/compras/nc-fornecimento"):
        return "(já existia)"
    ocs = api.get("/compras/ordens?abertas=true")
    if not ocs:
        return "(sem OC em aberto na carga: nada a fazer)"
    oc = ocs[0]
    n = api.post("/compras/nc-fornecimento", {"ordem_id": oc["id"], "tipo": "AVARIA", "quantidade": 1,
                                              "descricao": "Teste — uma unidade chegou com a embalagem rasgada e avaria no canto"})
    return f"(NC {n['id']} na OC {oc.get('numero', oc['id'])}; decida mercadoria e correção e o fornecedor responde no portal)"


@etapa("IJP Intelligence: compromissos com dependência, risco detectado, promessa CTP e passaporte digital")
def ijp_intelligence():
    if api.get("/inteligencia/compromissos"):
        return "(já existia)"
    dossies = api.get("/comercial/dossies")
    lista_d = dossies if isinstance(dossies, list) else dossies.get("itens", [])
    if not lista_d:
        cli = next(p for p in api.get("/cadastros/parceiros?eh_cliente=true"))
        d = api.post("/comercial/dossies", {"cliente_id": cli["id"], "nome_projeto": "Teste — Residência IJP Intelligence"})["dossie"]["id"]
    else:
        d = lista_d[0]["id"]
    from datetime import datetime as _dt, timedelta as _td
    agora = _dt.now().replace(microsecond=0)
    m = api.post("/inteligencia/compromissos", {"dossie_id": d, "tipo": "REVISAO", "area_responsavel": "Engenharia",
                                                "descricao": "Teste — medição técnica dos ambientes com laudo assinado", "prazo": (agora - _td(days=2)).isoformat()})
    e = api.post("/inteligencia/compromissos", {"dossie_id": d, "tipo": "ENTREGA", "area_responsavel": "Logística", "criticidade": "ALTA",
                                                "descricao": "Teste — entrega dos módulos com romaneio assinado", "prazo": (agora + _td(days=15)).isoformat()})
    api.post("/inteligencia/dependencias", {"predecessor_id": m["id"], "sucessor_id": e["id"], "tipo": "FS"})
    riscos = api.post("/inteligencia/riscos/detectar", {})
    produtos = api.get("/cadastros/produtos")
    locais = api.get("/estoque/locais")
    if produtos and locais:
        api.post("/inteligencia/promessas", {"produto_id": produtos[0]["id"], "local_id": locais[0]["id"], "quantidade": 1, "uf_entrega": "AM"})
        api.post("/inteligencia/passaportes", {"produto_id": produtos[0]["id"], "rastreio": {"lote": "TESTE-L1"},
                                               "variante": {"colecao": "Teste", "acabamento": "Natural"},
                                               "documentos": [{"tipo": "MANUAL", "titulo": "Manual de uso"}]})
    return f"(2 compromissos com dependência; {riscos.get('novos', 0)} risco(s) detectado(s); promessa e passaporte)"


def main():
    garantir_admin_da_carga()
    try:
        definir_alvo()
        for rodar in ETAPAS:
            rodar()
    finally:
        garantir_admin_da_carga(ativo=False)  # o administrador da carga não fica disponível para login
    print("\n==== RESUMO ====")
    for situacao, nome, detalhe in RESUMO:
        print(f"{situacao:5} {nome} {detalhe if situacao == 'OK' else ''}")
    erros = [r for r in RESUMO if r[0] == "ERRO"]
    print(f"\n{len(RESUMO) - len(erros)} etapas OK, {len(erros)} com erro")


if __name__ == "__main__":
    main()
