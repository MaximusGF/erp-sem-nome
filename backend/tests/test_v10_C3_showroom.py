"""V10 pacote C3 — showroom, protótipo, ECO e campanha: AUT-037, 038, 039, 040, 042, 043 e V10-MKT-04."""
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.database import SessionLocal
from tests.test_expansao import X, _acao, _erro, _item, _novo, _ok
from tests.test_qualidade import _segundo

HOJE = date.today()


def _eu(client):
    return client.get("/api/auth/me").json()["usuario"]["id"]


def _filial(client):
    return client.get("/api/filiais").json()[0]["id"]


def _restrito(client, codigo, recurso="EXP_SHOWROOM", acoes=("consultar",)):
    perfil = _ok(client.post("/api/perfis", json={"sistema": "EXPANSAO", "codigo": codigo, "nome": codigo,
                                                  "permissoes": [{"recurso": recurso, "acoes": list(acoes)}]}), 201)
    email = f"{codigo.lower()}@erp.local"
    u = _ok(client.post("/api/usuarios", json={"nome": "Pessoa " + codigo, "email": email, "senha": "Xz7@qwop9", "admin": False,
                                               "trocar_senha": False}), 201)
    coligada = client.get("/api/auth/me").json()["coligada"]["id"]
    _ok(client.put(f"/api/usuarios/{u['id']}/acessos", json={"acessos": [{"coligada_id": coligada, "sistema": "EXPANSAO",
                                                                            "perfil_id": perfil["id"], "supervisor": False}], "filiais": []}))
    token = client.post("/api/auth/login", data={"username": email, "password": "Xz7@qwop9"}).json()["access_token"]
    return u["id"], {"Authorization": f"Bearer {token}"}


# ---- AUT-037 ------------------------------------------------------------------------------------------------

def _visita(client, inicio: datetime, consultor, **extra):
    fim = inicio + timedelta(hours=1)
    v = _novo(client, "agenda_showroom", {"titulo": "Visita Helena", "espaco": "Sala Cozinhas", "consultor_id": consultor, "finalidade": "PROJETO",
                                          "visitante": "Helena Prado", "inicio": inicio.isoformat(timespec="minutes"),
                                          "fim": fim.isoformat(timespec="minutes"), **extra}, filial_id=_filial(client))
    return _ok(_acao(client, "agenda_showroom", v, "confirmar"))


def _avisos(chave_parte):
    from app.modules.workflow.models import Notificacao
    with SessionLocal() as db:
        return [(n.usuario_id, n.lida_em) for n in db.scalars(select(Notificacao).where(Notificacao.chave.like(f"visita-lembrete:{chave_parte}:%")))]


def test_aut037_lembrete_uma_vez_e_reagendamento_cancela_o_anterior(client):
    from app.modules.expansao import c3
    eu = _eu(client)
    visita = datetime.now().replace(second=0, microsecond=0) + timedelta(days=1, hours=3)
    v = _visita(client, visita, eu)
    with SessionLocal() as db:
        assert c3.lembrar_visitas(db, agora=visita - timedelta(hours=3)) == 0  # ainda longe
        assert c3.lembrar_visitas(db, agora=visita - timedelta(hours=2)) == 1  # às 13h para visita das 15h
        assert c3.lembrar_visitas(db, agora=visita - timedelta(hours=1)) == 0  # só uma vez
        db.commit()
    assert len(_avisos(v["id"])) == 1
    # reagendar: horário no passado é recusado; novo horário cancela o aviso antigo e gera outro
    _erro(_acao(client, "agenda_showroom", v, "reagendar", motivo="Cliente pediu outro dia", inicio="2020-01-01T10:00", fim="2020-01-01T11:00"), "futuro")
    novo = visita + timedelta(days=1)
    v = _ok(_acao(client, "agenda_showroom", v, "reagendar", motivo="Cliente pediu outro dia", inicio=novo.isoformat(timespec="minutes"),
                  fim=(novo + timedelta(hours=1)).isoformat(timespec="minutes")))
    assert v["estado"] == "AGENDADA" and v["dados"]["inicio"].startswith(novo.date().isoformat()) and all(lida is not None for _, lida in _avisos(v["id"]))
    with SessionLocal() as db:
        assert c3.lembrar_visitas(db, agora=novo - timedelta(hours=2)) == 1
        db.commit()
    assert len(_avisos(v["id"])) == 2


def test_aut037_agenda_do_consultor_mascara_visitante_para_quem_nao_atende(client):
    eu = _eu(client)
    visita = datetime.now().replace(second=0, microsecond=0) + timedelta(days=2)
    v = _visita(client, visita, eu)
    dia = visita.date().isoformat()
    admin = _ok(client.get(f"{X}/agenda_showroom/agenda?dia={dia}"))
    assert any(x["id"] == v["id"] and x["visitante"] == "Helena Prado" and x["minha"] for x in admin)
    _, h = _restrito(client, "RECEPCAO_C3")
    ver = _ok(client.get(f"{X}/agenda_showroom/agenda?dia={dia}", headers=h))
    linha = next(x for x in ver if x["id"] == v["id"])
    assert linha["visitante"] == "Visitante reservado" and linha["finalidade"] is None and not linha["minha"]
    assert _ok(client.get(f"{X}/agenda_showroom/agenda?minhas=true&dia={dia}", headers=h)) == []


# ---- AUT-038 -----------------------------------------------------------------------------------------------

def test_aut038_vitrine_da_peca_com_preco_vigente_sem_custo_e_qr(client):
    from app.modules.movimentos.models import ItemTabelaPreco, TabelaPreco
    prod = client.get("/api/cadastros/produtos").json()[0]
    with SessionLocal() as db:
        t = TabelaPreco(codigo="C3VIT", descricao="Tabela da vitrine", vigencia_inicio=HOJE - timedelta(days=1),
                        vigencia_fim=HOJE + timedelta(days=30), ativa=True)
        t.itens.append(ItemTabelaPreco(produto_id=prod["id"], preco=Decimal("1234.50")))
        db.add(t)
        db.commit()
    peca = _novo(client, "peca_showroom", {"titulo": "Cozinha modelo", "produto_id": prod["id"], "ambiente": "Sala 2", "condicao": "PERFEITA"},
                 filial_id=_filial(client))
    vit = _ok(client.get(f"{X}/peca_showroom/{peca['id']}/vitrine"))
    assert vit["produto"]["id"] == prod["id"] and vit["mostruario_nao_e_estoque"] and vit["preco"]["valor"] > 0
    assert "revalidado na proposta" in vit["preco"]["aviso"] and "disponibilidade" in vit and "amostras" in vit
    assert "custo" not in str(vit).lower() and "margem" not in str(vit).lower()
    qr = _ok(client.get(f"{X}/peca_showroom/{peca['id']}/qr"))
    assert qr["caminho"] == f"/expansao/peca_showroom/{peca['id']}" and qr["svg"].lstrip().startswith("<?xml") or "<svg" in qr["svg"]
    _erro(client.get(f"{X}/agenda_showroom/1/qr"), "não tem QR", 404)
    sem = _novo(client, "peca_showroom", {"titulo": "Peça sem produto", "ambiente": "Sala 3", "condicao": "PERFEITA"}, filial_id=_filial(client))
    assert _ok(client.get(f"{X}/peca_showroom/{sem['id']}/vitrine"))["produto"] is None


# ---- AUT-039 / V10-MKT-04 ----------------------------------------------------------------------------------

def _emprestimo(client, amostra, dias=5):
    emp = {"titulo": "Empréstimo", "responsavel_id": _eu(client), "data_retirada": str(HOJE),
           "data_prevista_retorno": str(HOJE + timedelta(days=dias)), "condicao_saida": "NOVA"}
    e = _novo(client, "emprestimo_amostra", emp, filial_id=_filial(client))
    return _item(client, "emprestimo_amostra", e, "itens", amostra_id=amostra["id"], qtd=1)


def test_aut039_qr_termo_versionado_e_avisos_d_menos_2_e_d_mais_1(client):
    from app.modules.documentos.models import Documento, Versao
    from app.modules.expansao import c3
    am = _novo(client, "amostra", {"titulo": "Porta laca", "codigo": "C3-A1", "condicao": "NOVA"}, filial_id=_filial(client))
    cust = _ok(client.get(f"{X}/amostra/{am['id']}/custodia"))
    assert cust["emprestimo"] is None and cust["qr"] == f"/expansao/amostra/{am['id']}"
    e = _emprestimo(client, am, dias=5)
    cust = _ok(client.get(f"{X}/amostra/{am['id']}/custodia"))
    assert cust["emprestimo"]["id"] == e["id"] and [a["acao"] for a in cust["acoes"]] == ["emprestar"]
    e = _ok(_acao(client, "emprestimo_amostra", e, "emprestar"))
    termo = e["dados"]["termo_documento_id"]
    assert e["dados"]["termo_versao"] == 1
    cust = _ok(client.get(f"{X}/amostra/{am['id']}/custodia"))
    assert [a["acao"] for a in cust["acoes"]] == ["receber"]
    e = _ok(_acao(client, "emprestimo_amostra", e, "prorrogar", motivo="Cliente ainda decidindo", data_prevista_retorno=str(HOJE + timedelta(days=9))))
    assert e["dados"]["termo_versao"] == 2 and e["dados"]["termo_documento_id"] == termo
    with SessionLocal() as db:
        assert db.get(Documento, termo).tipo == "TERMO_EMPRESTIMO_AMOSTRA"
        assert len(list(db.scalars(select(Versao).where(Versao.documento_id == termo)))) == 2
        retorno = HOJE + timedelta(days=9)
        assert c3.avisos_prazo_amostras(db, retorno - timedelta(days=3)) == 0
        assert c3.avisos_prazo_amostras(db, retorno - timedelta(days=2)) == 1
        assert c3.avisos_prazo_amostras(db, retorno - timedelta(days=2)) == 0  # uma vez
        assert c3.avisos_prazo_amostras(db, retorno + timedelta(days=1)) == 1
        assert c3.avisos_prazo_amostras(db, retorno + timedelta(days=1)) == 0
        db.commit()
    # devolução: receber muda o estado e a amostra volta a disponível depois da inspeção
    e = _ok(_acao(client, "emprestimo_amostra", e, "receber", evidencia_retorno="Devolvida pelo QR"))
    assert _ok(client.get(f"{X}/amostra/{am['id']}"))["estado"] == "EM_INSPECAO"
    _erro(_acao(client, "emprestimo_amostra", e, "receber", evidencia_retorno="de novo"), "vale para")


def test_v10_mkt04_amostra_avariada_abre_nc_uma_vez(client):
    from app.modules.qualidade.models import NaoConformidade
    am = _novo(client, "amostra", {"titulo": "Porta avariada", "codigo": "C3-A2", "condicao": "NOVA"}, filial_id=_filial(client))
    e = _ok(_acao(client, "emprestimo_amostra", _emprestimo(client, am), "emprestar"))
    e = _ok(_acao(client, "emprestimo_amostra", e, "receber", evidencia_retorno="Recebida"))
    e = _item(client, "emprestimo_amostra", e, "inspecoes", data=str(HOJE), estado="AVARIADA", fotos="f.jpg")
    e = _item(client, "emprestimo_amostra", e, "ocorrencias", tipo="AVARIA", responsavel="Arquiteto", tratamento="Cobrar reparo")
    e = _ok(_acao(client, "emprestimo_amostra", e, "encerrar"))
    assert e["estado"] == "ENCERRADO" and len(e["dados"]["perdas"]) == 1
    with SessionLocal() as db:
        ncs = list(db.scalars(select(NaoConformidade).where(NaoConformidade.origem_tipo == "SHOWROOM_AMOSTRA", NaoConformidade.origem_id == am["id"])))
        assert len(ncs) == 1 and ncs[0].status == "ABERTA"


def test_v10_mkt04_extravio_abre_nc_e_ajuste_de_estoque_em_aprovacao(client):
    from app.modules.estoque.models import SaldoEstoque
    from app.modules.estoque.models_wms import AjusteInventario
    prod = client.get("/api/cadastros/produtos").json()[0]
    local = next(l["id"] for l in client.get("/api/estoque/locais").json() if l["codigo"] == "01")
    with SessionLocal() as db:
        s = db.scalar(select(SaldoEstoque).where(SaldoEstoque.produto_id == prod["id"], SaldoEstoque.local_id == local))
        if s is None:
            db.add(SaldoEstoque(produto_id=prod["id"], local_id=local, quantidade=Decimal(5), custo_medio=Decimal(10)))
        else:
            s.quantidade = Decimal(max(s.quantidade, 5))
        db.commit()
    am = _novo(client, "amostra", {"titulo": "Puxador", "codigo": "C3-A3", "condicao": "NOVA", "produto_id": prod["id"], "local_estoque_id": local},
               filial_id=_filial(client))
    e = _ok(_acao(client, "emprestimo_amostra", _emprestimo(client, am), "emprestar"))
    e = _ok(_acao(client, "emprestimo_amostra", e, "receber", evidencia_retorno="Cliente diz que perdeu"))
    e = _item(client, "emprestimo_amostra", e, "inspecoes", data=str(HOJE), estado="PERFEITA", fotos="-")
    e = _item(client, "emprestimo_amostra", e, "ocorrencias", tipo="EXTRAVIO", responsavel="Arquiteto", tratamento="Cobrar o valor")
    e = _ok(_acao(client, "emprestimo_amostra", e, "encerrar"))
    perda = next(iter(e["dados"]["perdas"].values()))
    assert perda["tipo"] == "EXTRAVIO" and perda["nc_id"] and perda["ajuste_id"]
    assert _ok(client.get(f"{X}/amostra/{am['id']}"))["estado"] == "BAIXADA"
    with SessionLocal() as db:
        aj = db.get(AjusteInventario, perda["ajuste_id"])
        assert aj.status == "EM_APROVACAO" and aj.itens[0].diferenca == -1


# ---- AUT-043 -----------------------------------------------------------------------------------------------

def _prototipo(client, extra):
    port = _novo(client, "portfolio_produto", {"titulo": "Linha Nova", "marca": "Bontempo", "categoria": "Cozinha",
                                               "racional": "Demanda por cozinhas compactas", "prioridade": "ALTA"})
    port = _ok(_acao(client, "portfolio_produto", port, "avaliar", nota_mercado=8, nota_viabilidade=7))
    port = _ok(_acao(client, "portfolio_produto", port, "priorizar"))
    u2, h2 = _segundo(client, f"c3proto{datetime.now().microsecond}@erp.local")
    bri = _novo(client, "briefing_produto", {"titulo": "Compacta", "portfolio_id": port["id"], "publico": "Apartamentos",
                                             "requisitos": "Módulos de 40 cm, acabamento laca, entrega em 20 dias"})
    bri = _ok(_acao(client, "briefing_produto", bri, "validar"))
    bri = _ok(_acao(client, "briefing_produto", bri, "aprovar", h=h2))
    prt = _novo(client, "prototipo", {"titulo": "Compacta P1", "briefing_id": bri["id"], "versao_prototipo": 1, **extra(u2)})
    prt = _ok(_acao(client, "prototipo", prt, "ensaiar"))
    prt = _item(client, "prototipo", prt, "testes", metodo="Carga", criterio="50 kg", resultado="APROVADO", evidencia="Laudo 1")
    return u2, h2, prt


def test_aut043_qr_do_prototipo_materiais_e_aprovacao_so_do_responsavel_tecnico(client):
    u2, h2, prt = _prototipo(client, extra=lambda u: {"responsavel_tecnico_id": u})
    prod = client.get("/api/cadastros/produtos").json()[0]["id"]
    qr = _ok(client.get(f"{X}/prototipo/{prt['id']}/qr"))
    assert qr["caminho"] == f"/expansao/prototipo/{prt['id']}" and "<svg" in qr["svg"]
    prt = _item(client, "prototipo", prt, "materiais", produto_id=prod, lote="L-2026-01", quantidade=3)
    assert prt["grades"]["materiais"][0]["produto_id"] == prod
    _erro(_acao(client, "prototipo", prt, "aprovar"), "autor")  # o autor (admin) é recusado
    assert _ok(_acao(client, "prototipo", prt, "aprovar", h=h2))["estado"] == "APROVADO"


def test_aut043_aprovar_sem_responsavel_tecnico_ou_com_o_proprio_autor_e_recusado(client):
    u2, h2, prt = _prototipo(client, extra=lambda u: {})
    _erro(_acao(client, "prototipo", prt, "aprovar", h=h2), "responsável técnico")
    u3, h3, prt2 = _prototipo(client, extra=lambda u: {"responsavel_tecnico_id": _eu(client)})
    _erro(_acao(client, "prototipo", prt2, "aprovar"), "autor")


# ---- AUT-042 -----------------------------------------------------------------------------------------------

def test_aut042_eco_calcula_impacto_e_publicar_cria_nova_versao_da_ficha(client):
    from app.modules.producao.models import FichaItem, FichaTecnica, OrdemProducao
    prods = client.get("/api/cadastros/produtos").json()
    pai, c1, c2 = prods[0]["id"], prods[1]["id"], prods[2]["id"]
    _, h2 = _segundo(client, "c3eco@erp.local")
    with SessionLocal() as db:
        for f in db.scalars(select(FichaTecnica).where(FichaTecnica.produto_id == pai)):
            f.status = "OBSOLETA"
        f = FichaTecnica(coligada_id=1, produto_id=pai, versao=900, validade_inicio=HOJE - timedelta(days=30), status="ATIVA")
        f.coligada_id = _coligada(client)
        f.itens.append(FichaItem(sequencia=1, componente_id=c1, quantidade=Decimal(2), unidade="UN"))
        db.add(f)
        db.flush()
        base_id = f.id
        db.commit()
    eco = _novo(client, "eco", {"titulo": "Trocar componente", "produto_id": pai, "versao_base": "R1", "motivo": "CUSTO",
                                "descricao": "Troca do componente por um mais barato", "impacto": "MEDIO"})
    _erro(_acao(client, "eco", eco, "calcular_impacto"), "componente")
    eco = _item(client, "eco", eco, "alteracoes", componente="Peça", antes="A", depois="B", justificativa="Custo", componente_id=c1,
                novo_componente_id=c2, nova_quantidade=3)
    eco = _ok(_acao(client, "eco", eco, "calcular_impacto"))
    calc = eco["dados"]["impacto_calculado"]
    assert calc["ficha_id"] == base_id and calc["ficha_versao"] == 900 and {c["papel"] for c in calc["componentes"]} == {"atual", "novo"}
    assert len(eco["grades"]["impactos"]) == 1 and "OP(s) aberta(s)" in eco["grades"]["impactos"][0]["pedido"]
    for a in ("analisar", "desenvolver", "testar"):
        eco = _ok(_acao(client, "eco", eco, a))
    eco = _item(client, "eco", eco, "testes", metodo="Ciclos", resultado="APROVADO", evidencia="Laudo 9")
    eco = _ok(_acao(client, "eco", eco, "aprovar", h=h2))
    _erro(_acao(client, "eco", eco, "publicar", nova_versao="R2", vigencia=str(HOJE - timedelta(days=60))), "vigência deve ser depois")
    eco = _ok(_acao(client, "eco", eco, "publicar", nova_versao="R2", vigencia=str(HOJE)))
    d = eco["dados"]
    assert d["ficha_anterior_versao"] == 900 and d["ficha_nova_versao"] == 901
    with SessionLocal() as db:
        nova, ant = db.get(FichaTecnica, d["ficha_nova_id"]), db.get(FichaTecnica, base_id)
        assert nova.status == "ATIVA" and nova.validade_inicio == HOJE and [(i.componente_id, float(i.quantidade)) for i in nova.itens] == [(c2, 3.0)]
        assert ant.validade_fim == HOJE - timedelta(days=1) and [i.componente_id for i in ant.itens] == [c1]  # anterior preservada
        assert db.scalar(select(OrdemProducao.id).where(OrdemProducao.ficha_id == nova.id)) is None


def _coligada(client):
    return client.get("/api/auth/me").json()["coligada"]["id"]


# ---- AUT-040 -----------------------------------------------------------------------------------------------

def test_aut040_funil_da_campanha_e_margem_so_com_permissao(client):
    from app.modules.expansao.motor import RegistroExpansao
    with SessionLocal() as db:
        c = RegistroExpansao(coligada_id=_coligada(client), tipo="campanha", numero="CMP-C3", titulo="Campanha C3", estado="MEDICAO",
                             dados={}, criado_por_id=_eu(client), versao=1)
        db.add(c)
        db.flush()
        camp_id = c.id
        db.commit()
    _erro(client.get(f"{X}/analise_campanha/funil?campanha_id=999999"), "Campanha inválida")
    vazio = _ok(client.get(f"{X}/analise_campanha/funil?campanha_id={camp_id}"))
    assert vazio["leads"] == 0 and vazio["ganhas"] == 0
    _preparar_funil(client, camp_id, client.get("/api/cadastros/parceiros").json()[0]["id"])
    f = _ok(client.get(f"{X}/analise_campanha/funil?campanha_id={camp_id}"))
    assert f["leads"] == 10 and f["oportunidades"] == 3 and f["ganhas"] == 1 and f["vendas"] == 1 and f["faturamento"] == 1000.0
    assert f["margem_visivel"] and f["margem"] == 400.0
    _, h = _restrito(client, "MKT_C3", "EXP_MARKETING")
    sem = _ok(client.get(f"{X}/analise_campanha/funil?campanha_id={camp_id}", headers=h))
    assert sem["leads"] == 10 and sem["faturamento"] == 1000.0 and sem["margem"] is None and not sem["margem_visivel"]
    # a análise recebe o funil pré-preenchido
    an = _novo(client, "analise_campanha", {"titulo": "Análise", "campanha_id": camp_id, "indicador": "Conversão", "numerador": 0, "denominador": 1,
                                            "janela_inicio": str(HOJE - timedelta(days=30)), "janela_fim": str(HOJE), "modelo_atribuicao": "ULTIMO_TOQUE"})
    pre = _ok(client.post(f"{X}/analise_campanha/{an['id']}/preencher"))
    assert pre["dados"]["numerador"] == 1 and pre["dados"]["denominador"] == 10 and pre["funil"]["oportunidades"] == 3
    sem_lead = _novo(client, "analise_campanha", {"titulo": "Outra", "campanha_id": camp_id, "indicador": "x", "numerador": 0, "denominador": 1,
                                                  "janela_inicio": str(HOJE - timedelta(days=90)), "janela_fim": str(HOJE - timedelta(days=60)),
                                                  "modelo_atribuicao": "LINEAR"})
    _erro(client.post(f"{X}/analise_campanha/{sem_lead['id']}/preencher"), "não tem leads")


def _preparar_funil(client, camp_id, cliente):
    from app.modules.comercial import service as comercial
    from app.modules.comercial.models import Lead, Oportunidade
    from app.modules.movimentos.models import Movimento, TipoMovimento
    with SessionLocal() as db:
        tipo_id = db.scalar(select(TipoMovimento.id).limit(1))
        filial = _filial(client)
        coligada = _coligada(client)
        leads = []
        for n in range(10):
            ld = Lead(coligada_id=coligada, filial_id=filial, numero=9000 + n, nome=f"Lead {n}", data_operacao=HOJE, campanha_id=camp_id)
            db.add(ld)
            leads.append(ld)
        db.flush()
        estagio = comercial.estagios(db, coligada)[0].id
        mov = None
        if tipo_id is not None:
            mov = Movimento(filial_id=filial, tipo_id=tipo_id, data_emissao=HOJE, data_entrada_saida=HOJE, status="CONCLUIDO",
                            valor_produtos=Decimal(1000), valor_total=Decimal(1000), valor_custo=Decimal(600))
            db.add(mov)
            db.flush()
        for n in range(3):
            db.add(Oportunidade(coligada_id=coligada, filial_id=filial, numero=9000 + n, titulo=f"Op {n}", cliente_id=cliente, lead_id=leads[n].id,
                                estagio_id=estagio, estado="GANHA" if n == 0 else "ABERTA", movimento_id=mov.id if n == 0 and mov else None))
        db.commit()
