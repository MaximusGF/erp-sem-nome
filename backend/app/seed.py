"""Carga inicial.

Sempre: usuário administrador, tabelas legais da folha (INSS/IRRF 2026) e eventos de sistema da folha.
Com SEED_DEMO=true: empresa fictícia completa (plano de contas, tipos de movimento, regras fiscais, cadastros).
Valores fiscais de demonstração (MVA, alíquotas de regras) são EXEMPLOS: confira com a contabilidade.
"""
from datetime import date
from decimal import Decimal as D

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.modules.cadastros.models import (
    CondicaoPagamento, GrupoEstoque, NaturezaFinanceira, Parceiro, Produto, ProdutoFornecedor, Vendedor,
)
from app.modules.compras.models import AlcadaAprovacao
from app.modules.contabil import service as contabil
from app.modules.contabil.models import EventoContabil, ParametroContabil, PlanoConta
from app.modules.core.models import Coligada, Filial, Usuario
from app.modules.financeiro.models import ParametroFinanceiro, TipoDocumento
from app.modules.seguranca.models import Perfil, PerfilPermissao, SenhaHistorico
from app.modules.estoque.models import LocalEstoque
from app.modules.financeiro.models import ContaBancaria
from app.modules.fiscal.models import AliquotaUF, RegraFiscal
from app.modules.formalizacao.models import DossieProjeto, Ambiente, Loja, Marca, PoliticaComissao
from app.modules.folha.models import (
    Cargo, Departamento, EventoFolha, FaixaINSS, FaixaIRRF, Funcionario, ParametroFolha,
)
from app.modules.movimentos.models import TipoMovimento
from app.modules.patrimonio.models import GrupoPatrimonial
from app.security import agora, hash_password

VIGENCIA_2026 = date(2026, 1, 1)

# Portaria Interministerial MPS/MF nº 13/2026 (INSS) e Lei 15.191/2025 + Lei 15.270/2025 (IRRF)
FAIXAS_INSS_2026 = [(D("1621.00"), D("7.5")), (D("2902.84"), D("9")), (D("4354.27"), D("12")),
                    (D("8475.55"), D("14"))]
FAIXAS_IRRF_2026 = [(D("2428.80"), D("0"), D("0")), (D("2826.65"), D("7.5"), D("182.16")),
                    (D("3751.05"), D("15"), D("394.16")), (D("4664.68"), D("22.5"), D("675.49")),
                    (None, D("27.5"), D("908.73"))]

# (código, descrição, tipo, forma, fator, inss, irrf, fgts, dsr, sistema)
EVENTOS_FOLHA = [
    ("001", "Salário", "PROVENTO", "DIA", 1, 1, 1, 1, 0, 1),
    ("002", "Hora extra 50%", "PROVENTO", "HORA", D("1.5"), 1, 1, 1, 1, 0),
    ("003", "Hora extra 100%", "PROVENTO", "HORA", D("2"), 1, 1, 1, 1, 0),
    ("004", "Adicional noturno 20%", "PROVENTO", "HORA", D("0.2"), 1, 1, 1, 1, 0),
    ("005", "DSR sobre variáveis", "PROVENTO", "VALOR", 1, 1, 1, 1, 0, 1),
    ("006", "Insalubridade", "PROVENTO", "VALOR", 1, 1, 1, 1, 0, 1),
    ("007", "Periculosidade", "PROVENTO", "VALOR", 1, 1, 1, 1, 0, 1),
    ("008", "Comissões", "PROVENTO", "VALOR", 1, 1, 1, 1, 1, 0),
    ("009", "Gratificação", "PROVENTO", "VALOR", 1, 1, 1, 1, 0, 0),
    ("050", "Faltas", "DESCONTO", "DIA", 1, 1, 1, 1, 0, 0),
    ("051", "DSR sobre faltas", "DESCONTO", "DIA", 1, 1, 1, 1, 0, 0),
    ("052", "Atrasos", "DESCONTO", "HORA", 1, 1, 1, 1, 0, 0),
    ("060", "Adiantamento salarial", "DESCONTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("061", "Vale-transporte", "DESCONTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("062", "INSS", "DESCONTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("063", "IRRF", "DESCONTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("064", "Descontos diversos", "DESCONTO", "VALOR", 1, 0, 0, 0, 0, 0),
    ("070", "Adiantamento", "PROVENTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("080", "13º salário - 1ª parcela", "PROVENTO", "VALOR", 1, 0, 0, 1, 0, 1),
    ("081", "13º salário", "PROVENTO", "VALOR", 1, 1, 1, 1, 0, 1),
    ("082", "Desconto 1ª parcela 13º", "DESCONTO", "VALOR", 1, 0, 0, 1, 0, 1),
    ("083", "INSS sobre 13º", "DESCONTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("084", "IRRF sobre 13º", "DESCONTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("090", "Férias", "PROVENTO", "VALOR", 1, 1, 1, 1, 0, 1),
    ("091", "1/3 de férias", "PROVENTO", "VALOR", 1, 1, 1, 1, 0, 1),
    ("092", "Abono pecuniário", "PROVENTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("093", "1/3 abono pecuniário", "PROVENTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("094", "INSS sobre férias", "DESCONTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("095", "IRRF sobre férias", "DESCONTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("096", "Dobra de férias", "PROVENTO", "VALOR", 1, 0, 1, 0, 0, 1),
    ("100", "Saldo de salário", "PROVENTO", "VALOR", 1, 1, 1, 1, 0, 1),
    ("101", "Aviso prévio indenizado", "PROVENTO", "VALOR", 1, 0, 0, 1, 0, 1),
    ("102", "13º proporcional", "PROVENTO", "VALOR", 1, 1, 1, 1, 0, 1),
    ("103", "Férias vencidas", "PROVENTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("104", "Férias proporcionais", "PROVENTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("105", "1/3 férias indenizadas", "PROVENTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("106", "Desconto aviso prévio", "DESCONTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("107", "INSS rescisão", "DESCONTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("108", "IRRF rescisão", "DESCONTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("109", "INSS 13º rescisão", "DESCONTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("110", "IRRF 13º rescisão", "DESCONTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("111", "Multa art. 477 CLT", "PROVENTO", "VALOR", 1, 0, 0, 0, 0, 1),
    ("112", "Indenização art. 479 CLT", "PROVENTO", "VALOR", 1, 0, 0, 0, 0, 1),
]

# (código, descrição, tipo, natureza, grupo, grupo_dre)
PLANO_CONTAS = [
    ("1", "ATIVO", "S", "D", "ATIVO", None),
    ("1.1", "Ativo circulante", "S", "D", "ATIVO", None),
    ("1.1.01", "Disponível", "S", "D", "ATIVO", None),
    ("1.1.01.001", "Caixa", "A", "D", "ATIVO", None),
    ("1.1.01.002", "Bancos conta movimento", "A", "D", "ATIVO", None),
    ("1.1.02", "Créditos", "S", "D", "ATIVO", None),
    ("1.1.02.001", "Clientes", "A", "D", "ATIVO", None),
    ("1.1.03", "Estoques", "S", "D", "ATIVO", None),
    ("1.1.03.001", "Mercadorias para revenda", "A", "D", "ATIVO", None),
    ("1.1.04", "Tributos a recuperar", "S", "D", "ATIVO", None),
    ("1.1.04.001", "ICMS a recuperar", "A", "D", "ATIVO", None),
    ("1.1.04.002", "PIS a recuperar", "A", "D", "ATIVO", None),
    ("1.1.04.003", "COFINS a recuperar", "A", "D", "ATIVO", None),
    ("1.1.05", "Adiantamentos", "S", "D", "ATIVO", None),
    ("1.1.05.001", "Adiantamentos a fornecedores", "A", "D", "ATIVO", None),
    ("1.2", "Ativo não circulante", "S", "D", "ATIVO", None),
    ("1.2.01", "Imobilizado", "S", "D", "ATIVO", None),
    ("1.2.01.001", "Móveis e utensílios", "A", "D", "ATIVO", None),
    ("1.2.01.002", "Veículos", "A", "D", "ATIVO", None),
    ("1.2.01.901", "(-) Depreciação acumulada", "A", "C", "ATIVO", None),
    ("2", "PASSIVO", "S", "C", "PASSIVO", None),
    ("2.1", "Passivo circulante", "S", "C", "PASSIVO", None),
    ("2.1.01", "Fornecedores", "S", "C", "PASSIVO", None),
    ("2.1.01.001", "Fornecedores nacionais", "A", "C", "PASSIVO", None),
    ("2.1.02", "Obrigações tributárias", "S", "C", "PASSIVO", None),
    ("2.1.02.001", "ICMS a recolher", "A", "C", "PASSIVO", None),
    ("2.1.02.002", "ICMS-ST a recolher", "A", "C", "PASSIVO", None),
    ("2.1.02.003", "PIS a recolher", "A", "C", "PASSIVO", None),
    ("2.1.02.004", "COFINS a recolher", "A", "C", "PASSIVO", None),
    ("2.1.02.005", "IRRF a recolher", "A", "C", "PASSIVO", None),
    ("2.1.02.006", "DIFAL a recolher", "A", "C", "PASSIVO", None),
    ("2.1.03", "Obrigações trabalhistas", "S", "C", "PASSIVO", None),
    ("2.1.03.001", "Salários a pagar", "A", "C", "PASSIVO", None),
    ("2.1.03.002", "INSS a recolher", "A", "C", "PASSIVO", None),
    ("2.1.03.003", "FGTS a recolher", "A", "C", "PASSIVO", None),
    ("2.1.03.004", "Outros descontos da folha", "A", "C", "PASSIVO", None),
    ("2.1.04", "Outras obrigações", "S", "C", "PASSIVO", None),
    ("2.1.04.001", "Adiantamentos de clientes", "A", "C", "PASSIVO", None),
    ("3", "PATRIMÔNIO LÍQUIDO", "S", "C", "PATRIMONIO_LIQUIDO", None),
    ("3.1", "Capital social", "S", "C", "PATRIMONIO_LIQUIDO", None),
    ("3.1.01", "Capital subscrito e integralizado", "A", "C", "PATRIMONIO_LIQUIDO", None),
    ("3.2", "Resultados", "S", "C", "PATRIMONIO_LIQUIDO", None),
    ("3.2.01", "Lucros ou prejuízos acumulados", "A", "C", "PATRIMONIO_LIQUIDO", None),
    ("4", "RECEITAS", "S", "C", "RECEITA", None),
    ("4.1", "Receita bruta", "S", "C", "RECEITA", None),
    ("4.1.01", "Venda de mercadorias", "A", "C", "RECEITA", "RECEITA_BRUTA"),
    ("4.2", "Deduções da receita", "S", "D", "RECEITA", None),
    ("4.2.01", "Devoluções de vendas", "A", "D", "RECEITA", "DEDUCOES"),
    ("4.2.02", "ICMS sobre vendas", "A", "D", "RECEITA", "DEDUCOES"),
    ("4.2.03", "PIS sobre vendas", "A", "D", "RECEITA", "DEDUCOES"),
    ("4.2.04", "COFINS sobre vendas", "A", "D", "RECEITA", "DEDUCOES"),
    ("4.2.05", "DIFAL sobre vendas", "A", "D", "RECEITA", "DEDUCOES"),
    ("4.3", "Receitas financeiras", "S", "C", "RECEITA", None),
    ("4.3.01", "Juros recebidos", "A", "C", "RECEITA", "RESULTADO_FINANCEIRO"),
    ("4.3.02", "Descontos obtidos", "A", "C", "RECEITA", "RESULTADO_FINANCEIRO"),
    ("5", "CUSTOS", "S", "D", "CUSTO", None),
    ("5.1", "Custo das mercadorias vendidas", "S", "D", "CUSTO", None),
    ("5.1.01", "CMV", "A", "D", "CUSTO", "CUSTOS"),
    ("6", "DESPESAS", "S", "D", "DESPESA", None),
    ("6.1", "Despesas operacionais", "S", "D", "DESPESA", None),
    ("6.1.01", "Salários e ordenados", "A", "D", "DESPESA", "DESPESAS_OPERACIONAIS"),
    ("6.1.02", "FGTS", "A", "D", "DESPESA", "DESPESAS_OPERACIONAIS"),
    ("6.1.03", "INSS patronal", "A", "D", "DESPESA", "DESPESAS_OPERACIONAIS"),
    ("6.1.04", "Depreciação", "A", "D", "DESPESA", "DESPESAS_OPERACIONAIS"),
    ("6.1.05", "Despesas administrativas", "A", "D", "DESPESA", "DESPESAS_OPERACIONAIS"),
    ("6.1.06", "Custo de baixa de imobilizado", "A", "D", "DESPESA", "DESPESAS_OPERACIONAIS"),
    ("6.1.07", "Perdas e ajustes de estoque", "A", "D", "DESPESA", "DESPESAS_OPERACIONAIS"),
    ("6.2", "Despesas financeiras", "S", "D", "DESPESA", None),
    ("6.2.01", "Juros pagos", "A", "D", "DESPESA", "RESULTADO_FINANCEIRO"),
    ("6.2.02", "Descontos concedidos", "A", "D", "DESPESA", "RESULTADO_FINANCEIRO"),
]

PARAMETROS = {
    "CLIENTES": "1.1.02.001", "FORNECEDORES": "2.1.01.001", "JUROS_RECEBIDOS": "4.3.01",
    "DESCONTOS_OBTIDOS": "4.3.02", "JUROS_PAGOS": "6.2.01", "DESCONTOS_CONCEDIDOS": "6.2.02",
    "RESULTADO_EXERCICIO": "3.2.01", "CUSTO_BAIXA_ATIVO": "6.1.06", "DESPESA_SALARIOS": "6.1.01",
    "SALARIOS_A_PAGAR": "2.1.03.001", "INSS_A_RECOLHER": "2.1.03.002", "IRRF_A_RECOLHER": "2.1.02.005",
    "OUTROS_DESCONTOS_FOLHA": "2.1.03.004", "DESPESA_FGTS": "6.1.02", "FGTS_A_RECOLHER": "2.1.03.003",
    "DESPESA_INSS_PATRONAL": "6.1.03", "ADIANTAMENTO_FORNECEDORES": "1.1.05.001",
    "ADIANTAMENTO_CLIENTES": "2.1.04.001",
}


def executar(db: Session) -> None:
    if not db.scalar(select(func.count()).select_from(Usuario)):
        # senha padrão de instalação: obriga a troca no primeiro acesso
        admin = Usuario(nome="Administrador", email=settings.admin_email.lower(), admin=True,
                        senha_hash=hash_password(settings.admin_password), senha_alterada_em=agora(),
                        trocar_senha=settings.admin_password == "Admin@2026")
        db.add(admin)
        db.flush()
        db.add(SenhaHistorico(usuario_id=admin.id, senha_hash=admin.senha_hash, criada_em=agora()))
    if not db.scalar(select(func.count()).select_from(TipoDocumento)):
        db.add_all(TipoDocumento(codigo=c, descricao=d, aplicacao=a) for c, d, a in (
            ("DUP", "Duplicata", "AMBOS"), ("BOL", "Boleto", "AMBOS"), ("NF", "Nota fiscal", "AMBOS"),
            ("REC", "Recibo", "AMBOS"), ("CHQ", "Cheque", "AMBOS"), ("ALU", "Aluguel", "PAGAR"),
            ("IMP", "Guia de imposto", "PAGAR"), ("FOL", "Folha de pagamento", "PAGAR"),
            ("CRT", "Cartão de crédito", "RECEBER"), ("ADT", "Adiantamento", "AMBOS")))
    if not db.scalar(select(func.count()).select_from(ParametroFolha)):
        tabelas_legais(db)
    if not db.scalar(select(func.count()).select_from(EventoFolha)):
        for cod, desc, tipo, forma, fator, inss, irrf, fgts, dsr, sistema in EVENTOS_FOLHA:
            db.add(EventoFolha(codigo=cod, descricao=desc, tipo=tipo, forma=forma, fator=D(fator),
                               incide_inss=bool(inss), incide_irrf=bool(irrf), incide_fgts=bool(fgts),
                               incide_dsr=bool(dsr), sistema=bool(sistema)))
    db.commit()
    if settings.seed_demo and not db.scalar(select(func.count()).select_from(Coligada)):
        demo(db)
    from app.modules.engenharia.regras import garantir_padroes  # perfis e catálogos da engenharia (idempotente)
    garantir_padroes(db)
    from app.modules.desenvolvimento.padroes import garantir_padroes as padroes_desenvolvimento
    padroes_desenvolvimento(db)  # perfis de competências/PDI e escala inicial (idempotente)
    from app.modules.ti_projetos.regras import garantir_padroes as padroes_ti  # claude-2 — Engenharia de Sistemas
    padroes_ti(db)  # perfis dos 10 papéis, tipos de demanda, SLA e configuração de cada empresa (idempotente)
    from app.modules.entregas.service import garantir_padroes as padroes_entregas  # claude-2 — entregas por módulo
    padroes_entregas(db)  # perfis de atendente e gestor de cada setor, tipos de pedido e configuração (idempotente)
    db.commit()


def tabelas_legais(db: Session) -> None:
    db.add(ParametroFolha(
        vigencia=VIGENCIA_2026, salario_minimo=D("1621.00"), deducao_dependente=D("189.59"),
        desconto_simplificado=D("607.20"), reducao_limite_isencao=D("5000.00"), reducao_limite_final=D("7350.00"),
        reducao_maxima=D("312.89"), reducao_a=D("978.62"), reducao_b=D("0.133145"), irrf_minimo_retencao=D("10")))
    db.add_all(FaixaINSS(vigencia=VIGENCIA_2026, ate=a, aliquota=al) for a, al in FAIXAS_INSS_2026)
    db.add_all(FaixaIRRF(vigencia=VIGENCIA_2026, ate=a, aliquota=al, deducao=de) for a, al, de in FAIXAS_IRRF_2026)


def demo(db: Session) -> None:
    coligada = Coligada(codigo=1, razao_social="Empresa Demonstração Ltda", nome_fantasia="Demo Materiais",
                        cnpj="11222333000181")
    db.add(coligada)
    db.flush()
    col = coligada.id
    db.add(ParametroFinanceiro(coligada_id=col, juros_mes_padrao=D("1"), multa_padrao=D("2"), dias_carencia_padrao=0))
    filial = Filial(coligada_id=col, codigo="01", razao_social="Empresa Demonstração Ltda", nome_fantasia="Demo Materiais",
                    cnpj="11222333000181", inscricao_estadual="110042490114", crt=3,
                    regime_pis_cofins="NAO_CUMULATIVO", cep="01001000", logradouro="Praça da Sé", numero="100",
                    bairro="Sé", cidade="São Paulo", uf="SP", codigo_ibge="3550308")
    db.add(filial)
    db.add(AliquotaUF(uf="SP", aliquota_interna=D("18"), fcp=D("0"), difal_base_dupla=True))

    contas = {}
    for cod, desc, tipo, nat, grupo, dre in PLANO_CONTAS:
        c = PlanoConta(coligada_id=col, codigo=cod, descricao=desc, tipo="SINTETICA" if tipo == "S" else "ANALITICA",
                       natureza="DEVEDORA" if nat == "D" else "CREDORA", grupo=grupo, grupo_dre=dre)
        db.add(c)
        contas[cod] = c
    db.flush()
    for chave, cod in PARAMETROS.items():
        db.add(ParametroContabil(coligada_id=col, chave=chave, conta_id=contas[cod].id))

    nat = {
        "1.01": NaturezaFinanceira(codigo="1.01", descricao="Venda de mercadorias", tipo="RECEITA"),
        "1.02": NaturezaFinanceira(codigo="1.02", descricao="Outras receitas", tipo="RECEITA",
                                   conta_contabil_id=contas["4.3.01"].id),
        "2.01": NaturezaFinanceira(codigo="2.01", descricao="Compra de mercadorias", tipo="DESPESA"),
        "2.02": NaturezaFinanceira(codigo="2.02", descricao="Despesas administrativas", tipo="DESPESA",
                                   conta_contabil_id=contas["6.1.05"].id),
    }
    db.add_all(nat.values())
    db.add_all([
        CondicaoPagamento(codigo="001", descricao="À vista - dinheiro", dias="0", meio_pagamento="01"),
        CondicaoPagamento(codigo="002", descricao="À vista - PIX", dias="0", meio_pagamento="17"),
        CondicaoPagamento(codigo="003", descricao="30 dias - boleto", dias="30", meio_pagamento="15"),
        CondicaoPagamento(codigo="004", descricao="30/60/90 - boleto", dias="30,60,90", meio_pagamento="15"),
    ])
    grupos = {g: GrupoEstoque(codigo=g, descricao=d) for g, d in
              (("01", "Cimentos e argamassas"), ("02", "Tintas"), ("03", "Cerâmica e blocos"))}
    db.add_all(grupos.values())
    db.flush()
    produtos = [
        Produto(codigo="1001", descricao="Cimento CP II 50kg", grupo_id=grupos["01"].id, unidade="SC",
                ncm="25232910", preco_venda=D("42.90"), custo=D("30.00"), estoque_minimo=D("50")),
        Produto(codigo="1002", descricao="Argamassa AC-I 20kg", grupo_id=grupos["01"].id, unidade="SC",
                ncm="32149000", preco_venda=D("19.90"), custo=D("12.00"), estoque_minimo=D("30")),
        Produto(codigo="2001", descricao="Tinta acrílica 18L branca", grupo_id=grupos["02"].id, unidade="LT",
                ncm="32091010", preco_venda=D("389.00"), custo=D("240.00"), estoque_minimo=D("10")),
        Produto(codigo="3001", descricao="Bloco cerâmico 9x19x29", grupo_id=grupos["03"].id, unidade="UN",
                ncm="69041000", preco_venda=D("1.85"), custo=D("1.10"), estoque_minimo=D("1000")),
    ]
    db.add_all(produtos)
    db.add_all([
        Parceiro(tipo_pessoa="J", cpf_cnpj="11444777000161", nome="Construtora Alfa Ltda", nome_fantasia="Alfa",
                 contribuinte_icms=1, inscricao_estadual="123456785004", consumidor_final=False,
                 cep="13010000", logradouro="Rua Barão de Jaguara", numero="500", bairro="Centro",
                 cidade="Campinas", uf="SP", codigo_ibge="3509502", limite_credito=D("100000"),
                 dias_tolerancia_atraso=30),
        Parceiro(tipo_pessoa="F", cpf_cnpj="52998224725", nome="Maria da Silva", contribuinte_icms=9,
                 cep="11010000", logradouro="Rua XV de Novembro", numero="20", bairro="Centro", cidade="Santos",
                 uf="SP", codigo_ibge="3548500"),
        Parceiro(tipo_pessoa="J", cpf_cnpj="12345678000195", nome="Distribuidora Beta Ltda", contribuinte_icms=1,
                 inscricao_estadual="222222220013", consumidor_final=False, eh_cliente=False, eh_fornecedor=True,
                 cep="01310000", logradouro="Avenida Paulista", numero="1000", bairro="Bela Vista",
                 cidade="São Paulo", uf="SP", codigo_ibge="3550308"),
    ])
    db.add(Vendedor(nome="João Vendedor", comissao_percentual=D("3"), desconto_maximo=D("10")))
    db.flush()
    fornecedor = db.scalar(select(Parceiro).where(Parceiro.cpf_cnpj == "12345678000195"))
    db.add(ProdutoFornecedor(parceiro_id=fornecedor.id, codigo_fornecedor="CIM-50", produto_id=produtos[0].id))

    db.add_all([LocalEstoque(filial_id=filial.id, codigo="01", descricao="Depósito"),
                LocalEstoque(filial_id=filial.id, codigo="02", descricao="Loja")])
    caixa = ContaBancaria(coligada_id=col, filial_id=filial.id, tipo="CAIXA", descricao="Caixa", saldo_inicial=D("1000"),
                          conta_contabil_id=contas["1.1.01.001"].id)
    banco = ContaBancaria(coligada_id=col, filial_id=filial.id, descricao="Banco do Brasil", codigo_banco="001", agencia="1234",
                          conta="56789-0", saldo_inicial=D("25000"), conta_contabil_id=contas["1.1.01.002"].id)
    db.add_all([caixa, banco])
    db.flush()
    contabil.lancar(db, filial_id=filial.id, data=date(date.today().year, 1, 1), historico="Saldo de abertura",
                    partidas=[contabil.PartidaDados(contas["1.1.01.001"].id, "D", D("1000")),
                              contabil.PartidaDados(contas["1.1.01.002"].id, "D", D("25000")),
                              contabil.PartidaDados(contas["3.1.01"].id, "C", D("26000"))])

    t = {}

    def tipo(codigo, **kw):
        t[codigo] = TipoMovimento(codigo=codigo, **kw)
        db.add(t[codigo])
        db.flush()
        return t[codigo]

    tipo("1.2.01", descricao="NF de entrada - compra", classe="COMPRA", tipo_parceiro="FORNECEDOR",
         efeito_estoque="ENTRADA", efeito_financeiro="PAGAR", efeito_fiscal="ENTRADA", documento_terceiro=True,
         calcula_impostos=True, usa_preco="CUSTO", natureza_id=nat["2.01"].id)
    tipo("1.1.01", descricao="Pedido de compra", classe="COMPRA", tipo_parceiro="FORNECEDOR", usa_preco="CUSTO",
         exige_aprovacao=True, calcula_impostos=True, tipo_destino_id=t["1.2.01"].id, natureza_id=nat["2.01"].id)
    tipo("2.2.01", descricao="NF-e de venda", classe="VENDA", tipo_parceiro="CLIENTE", efeito_estoque="SAIDA",
         efeito_financeiro="RECEBER", efeito_fiscal="SAIDA", emite_nfe=True, calcula_impostos=True,
         verifica_credito=True, natureza_operacao="Venda de mercadoria", natureza_id=nat["1.01"].id)
    tipo("2.1.01", descricao="Pedido de venda", classe="VENDA", tipo_parceiro="CLIENTE", exige_aprovacao=True,
         verifica_credito=True, calcula_impostos=True, tipo_destino_id=t["2.2.01"].id, natureza_id=nat["1.01"].id)
    tipo("1.2.02", descricao="Devolução de venda", classe="VENDA", tipo_parceiro="CLIENTE", efeito_estoque="ENTRADA",
         efeito_fiscal="ENTRADA", emite_nfe=True, devolucao=True, tipo_origem_devolucao_id=t["2.2.01"].id,
         cfop_interno="1202", cfop_interestadual="2202", natureza_operacao="Devolução de venda")
    tipo("2.2.02", descricao="Devolução de compra", classe="COMPRA", tipo_parceiro="FORNECEDOR",
         efeito_estoque="SAIDA", efeito_fiscal="SAIDA", emite_nfe=True, devolucao=True,
         tipo_origem_devolucao_id=t["1.2.01"].id, cfop_interno="5202", cfop_interestadual="6202",
         natureza_operacao="Devolução de compra")
    tipo("3.1.01", descricao="Ajuste de estoque - entrada", classe="ESTOQUE", tipo_parceiro="NENHUM",
         efeito_estoque="ENTRADA", usa_preco="CUSTO")
    tipo("3.1.02", descricao="Ajuste de estoque - saída", classe="ESTOQUE", tipo_parceiro="NENHUM",
         efeito_estoque="SAIDA", usa_preco="CUSTO")
    tipo("3.1.03", descricao="Transferência entre locais", classe="ESTOQUE", tipo_parceiro="NENHUM",
         efeito_estoque="TRANSFERENCIA", usa_preco="CUSTO")
    # claude-1 — fechamento: consignação (o estoque é movido pelo módulo de estoque; o tipo dá o documento fiscal)
    tipo("CSG-REM", descricao="Remessa em consignação", classe="VENDA", tipo_parceiro="CLIENTE",
         efeito_fiscal="SAIDA", emite_nfe=True, calcula_impostos=True, natureza_operacao="Remessa em consignação",
         cfop_interno="5917", cfop_interestadual="6917")
    tipo("CSG-RET", descricao="Retorno de consignação", classe="VENDA", tipo_parceiro="CLIENTE",
         efeito_fiscal="ENTRADA", emite_nfe=True, calcula_impostos=True,
         natureza_operacao="Retorno de consignação", cfop_interno="1918", cfop_interestadual="2918")
    tipo("CSG-VEN", descricao="Venda de mercadoria remetida em consignação", classe="VENDA", tipo_parceiro="CLIENTE",
         efeito_estoque="SAIDA", efeito_financeiro="RECEBER", efeito_fiscal="SAIDA", emite_nfe=True,
         natureza_operacao="Venda de mercadoria remetida em consignação", cfop_interno="5114",
         cfop_interestadual="6114", natureza_id=nat["1.01"].id)
    tipo("CSG-ENT", descricao="Entrada de mercadoria recebida em consignação", classe="COMPRA",
         tipo_parceiro="FORNECEDOR", efeito_fiscal="ENTRADA", documento_terceiro=True, usa_preco="CUSTO",
         natureza_operacao="Entrada em consignação", cfop_interno="1917", cfop_interestadual="2917")
    tipo("CSG-DEV", descricao="Devolução de mercadoria recebida em consignação", classe="COMPRA",
         tipo_parceiro="FORNECEDOR", efeito_fiscal="SAIDA", emite_nfe=True, usa_preco="CUSTO",
         natureza_operacao="Devolução de consignação", cfop_interno="5918", cfop_interestadual="6918")
    tipo("CSG-CMP", descricao="Compra de mercadoria recebida em consignação", classe="COMPRA",
         tipo_parceiro="FORNECEDOR", efeito_estoque="ENTRADA", efeito_financeiro="PAGAR", efeito_fiscal="ENTRADA",
         documento_terceiro=True, usa_preco="CUSTO", natureza_operacao="Compra de mercadoria em consignação",
         cfop_interno="1113", cfop_interestadual="2113", natureza_id=nat["2.01"].id)

    def ev(tipo_cod, seq, campo, deb, cred, hist="{tipo} {numero} - {parceiro}"):
        kw = {"coligada_id": col, "tipo_movimento_id": t[tipo_cod].id, "sequencia": seq, "campo": campo, "historico": hist}
        kw["debito_parametro" if deb in PARAMETROS else "conta_debito_id"] = deb if deb in PARAMETROS else contas[deb].id
        kw["credito_parametro" if cred in PARAMETROS else "conta_credito_id"] = (
            cred if cred in PARAMETROS else contas[cred].id)
        db.add(EventoContabil(**kw))

    ev("2.2.01", 1, "TOTAL", "CLIENTES", "4.1.01")
    ev("2.2.01", 2, "ICMS_ST", "4.1.01", "2.1.02.002")
    ev("2.2.01", 3, "ICMS", "4.2.02", "2.1.02.001")
    ev("2.2.01", 4, "PIS", "4.2.03", "2.1.02.003")
    ev("2.2.01", 5, "COFINS", "4.2.04", "2.1.02.004")
    ev("2.2.01", 6, "DIFAL", "4.2.05", "2.1.02.006")
    ev("2.2.01", 7, "CUSTO", "5.1.01", "1.1.03.001")
    ev("1.2.01", 1, "CUSTO", "1.1.03.001", "FORNECEDORES")
    ev("1.2.01", 2, "ICMS_CREDITO", "1.1.04.001", "FORNECEDORES")
    ev("1.2.01", 3, "PIS_CREDITO", "1.1.04.002", "FORNECEDORES")
    ev("1.2.01", 4, "COFINS_CREDITO", "1.1.04.003", "FORNECEDORES")
    ev("1.2.02", 1, "TOTAL", "4.2.01", "CLIENTES")
    ev("1.2.02", 2, "ICMS_ST", "2.1.02.002", "4.2.01")
    ev("1.2.02", 3, "ICMS", "2.1.02.001", "4.2.02")
    ev("1.2.02", 4, "PIS", "2.1.02.003", "4.2.03")
    ev("1.2.02", 5, "COFINS", "2.1.02.004", "4.2.04")
    ev("1.2.02", 6, "CUSTO", "1.1.03.001", "5.1.01")
    ev("2.2.02", 1, "CUSTO", "FORNECEDORES", "1.1.03.001")
    ev("2.2.02", 2, "ICMS", "FORNECEDORES", "1.1.04.001")
    ev("2.2.02", 3, "PIS", "FORNECEDORES", "1.1.04.002")
    ev("2.2.02", 4, "COFINS", "FORNECEDORES", "1.1.04.003")
    ev("3.1.01", 1, "CUSTO", "1.1.03.001", "6.1.07", "Ajuste de estoque (entrada) {numero}")
    ev("3.1.02", 1, "CUSTO", "6.1.07", "1.1.03.001", "Ajuste de estoque (saída) {numero}")

    # Regras fiscais de EXEMPLO (regime normal, SP)
    db.add_all([
        RegraFiscal(descricao="Venda de mercadoria - tributada", operacao="SAIDA", cfop_interno="5102",
                    cfop_interestadual="6102", cst_icms="00"),
        RegraFiscal(descricao="Venda de tintas - ICMS-ST retido anteriormente (exemplo)", operacao="SAIDA",
                    ncm_prefixo="3209", cfop_interno="5405", cfop_interestadual="6404", cst_icms="60"),
        RegraFiscal(descricao="Compra para revenda - tributada", operacao="ENTRADA", cfop_interno="1102",
                    cfop_interestadual="2102", cst_icms="00"),
        RegraFiscal(descricao="Compra de tintas com ST (exemplo)", operacao="ENTRADA", ncm_prefixo="3209",
                    cfop_interno="1403", cfop_interestadual="2403", cst_icms="10", mva_st=D("35"),
                    credita_icms=True),
        # claude-1 — fechamento: consignação mercantil — ICMS destacado na remessa e creditado no retorno
        RegraFiscal(descricao="Remessa em consignação mercantil", operacao="SAIDA", prioridade=10,
                    tipo_movimento_id=t["CSG-REM"].id, cfop_interno="5917", cfop_interestadual="6917",
                    cst_icms="00"),
        RegraFiscal(descricao="Retorno de consignação mercantil", operacao="ENTRADA", prioridade=10,
                    tipo_movimento_id=t["CSG-RET"].id, cfop_interno="1918", cfop_interestadual="2918",
                    cst_icms="00", credita_icms=True),
    ])

    db.add_all([
        GrupoPatrimonial(coligada_id=col, codigo="01", descricao="Móveis e utensílios", taxa_anual=D("10"),
                         conta_ativo_id=contas["1.2.01.001"].id, conta_depreciacao_acumulada_id=contas["1.2.01.901"].id,
                         conta_despesa_id=contas["6.1.04"].id),
        GrupoPatrimonial(coligada_id=col, codigo="02", descricao="Veículos", taxa_anual=D("20"), conta_ativo_id=contas["1.2.01.002"].id,
                         conta_depreciacao_acumulada_id=contas["1.2.01.901"].id, conta_despesa_id=contas["6.1.04"].id),
    ])

    for sistema, codigo, nome, perms in (
        ("COMERCIAL", "VENDEDOR", "Vendedor (sem aprovar/faturar)",
         {"MOV_VENDA": "consultar,incluir,alterar,excluir", "COM_TABELAS": "consultar"}),
        ("COMERCIAL", "GERENTE_VENDAS", "Gerente comercial",
         {"MOV_VENDA": "consultar,incluir,alterar,excluir,aprovar,reabrir,faturar,encerrar,devolver,cancelar",
          "COM_TABELAS": "consultar,incluir,alterar,excluir", "COM_COMISSOES": "consultar,calcular"}),
        ("FINANCEIRO", "TESOURARIA", "Tesouraria",
         {"FIN_TITULOS": "consultar,incluir,alterar,baixar,estornar,importar", "FIN_EXTRATO":
          "consultar,incluir,estornar,conciliar,transferir", "FIN_FLUXO": "consultar", "FIN_CONTAS": "consultar"}),
        ("FINANCEIRO", "CONSULTA_FIN", "Consulta financeira",
         {"FIN_TITULOS": "consultar", "FIN_EXTRATO": "consultar", "FIN_FLUXO": "consultar", "FIN_CONTAS": "consultar"}),
        ("CADASTROS", "CADASTROS", "Manutenção de cadastros",
         {"CAD_PARCEIROS": "consultar,incluir,alterar", "CAD_PRODUTOS": "consultar,incluir,alterar",
          "CAD_AUXILIARES": "consultar"}),
        ("COMPRAS", "COMPRADOR", "Comprador (requisita, cota e emite ordem)",
         {"CMP_COTACOES": "consultar,incluir,alterar,reabrir,cancelar,concluir,emitir", "CAD_PARCEIROS": "consultar"}),
        ("COMPRAS", "APROVADOR_N1", "Aprovador de compras - gerência",
         {"CMP_COTACOES": "consultar,aprovar"}),
        ("COMPRAS", "APROVADOR_N2", "Aprovador de compras - diretoria",
         {"CMP_COTACOES": "consultar,aprovar", "CMP_ALCADAS": "consultar,incluir,alterar,excluir"}),
    ):
        db.add(Perfil(sistema=sistema, codigo=codigo, nome=nome, permissoes=[
            PerfilPermissao(recurso=r, acoes=a) for r, a in perms.items()]))
    db.flush()

    # Alçadas de aprovação de requisições (release strategy): a gerência libera qualquer valor;
    # a diretoria entra como 2º nível a partir de R$ 5.000. Valores de EXEMPLO.
    n1 = db.scalar(select(Perfil).where(Perfil.codigo == "APROVADOR_N1"))
    n2 = db.scalar(select(Perfil).where(Perfil.codigo == "APROVADOR_N2"))
    db.add_all([
        AlcadaAprovacao(coligada_id=col, ordem=1, descricao="Aprovação da gerência", valor_minimo=D("0"),
                        perfil_id=n1.id),
        AlcadaAprovacao(coligada_id=col, ordem=2, descricao="Aprovação da diretoria", valor_minimo=D("5000"),
                        perfil_id=n2.id),
    ])

    dep = Departamento(codigo="01", descricao="Vendas")
    cargo = Cargo(codigo="01", descricao="Vendedor de comércio varejista", cbo="521110", piso_salarial=D("1800"))
    db.add_all([dep, cargo, Cargo(codigo="02", descricao="Almoxarife", cbo="414105")])
    db.flush()
    comercial_ijp(db, col, filial)

    db.add_all([
        Funcionario(filial_id=filial.id, matricula="0001", nome="Carlos Pereira", cpf="12345678909",
                    pis="12052235673", data_nascimento=date(1990, 5, 10), sexo="M", data_admissao=date(2024, 3, 1),
                    cargo_id=cargo.id, departamento_id=dep.id, salario=D("3000"), dependentes_irrf=1,
                    vale_transporte=D("220"), percentual_adiantamento=D("40")),
        Funcionario(filial_id=filial.id, matricula="0002", nome="Ana Souza", cpf="98765432100", pis="17000000005",
                    data_nascimento=date(1995, 8, 20), sexo="F", data_admissao=date(2025, 2, 10),
                    cargo_id=cargo.id, departamento_id=dep.id, salario=D("6500")),
    ])
    db.commit()


def comercial_ijp(db: Session, coligada_id: int, filial: Filial) -> None:
    """Estrutura comercial de demonstração no modelo do Grupo IJP: marcas por fluxo, loja e comissões.

    Os nomes são das linhas de negócio do briefing; os fluxos e percentuais são exemplo e precisam ser
    confirmados com os gestores de cada marca.
    """
    marcas = [
        Marca(codigo="PORTOBELLO", nome="Portobello (revestimentos)", fluxo="REVESTIMENTO",
              coligada_id=coligada_id, sistema_origem="SALESFORCE"),
        Marca(codigo="BONTEMPO", nome="Bontempo (móveis planejados)", fluxo="PLANEJADOS",
              coligada_id=coligada_id, sistema_origem="FOCCO"),
        Marca(codigo="ARTEFACTO", nome="Artefacto (mobiliário)", fluxo="MOBILIARIO",
              coligada_id=coligada_id, sistema_origem="SALESFORCE"),
        Marca(codigo="SMART_DESIGN", nome="Smart Design (decoração e soluções)", fluxo="DECORACAO",
              coligada_id=coligada_id),
        Marca(codigo="VALLVE", nome="Vallvé (metais e louças)", fluxo="METAIS", coligada_id=coligada_id),
        Marca(codigo="HUNTER_DOUGLAS", nome="Hunter Douglas (persianas sob medida)", fluxo="SOB_MEDIDA",
              coligada_id=coligada_id),
    ]
    db.add_all(marcas)
    db.add(Loja(codigo="LJ01", nome="Showroom matriz", filial_id=filial.id,
                endereco="Praça da Sé, 100 — São Paulo"))
    db.flush()
    db.add_all([
        PoliticaComissao(marca_id=None, papel="VENDEDOR", percentual=D("2.5"),
                         base_calculo="VALOR_LIQUIDO", gatilho="FORMALIZACAO"),
        PoliticaComissao(marca_id=None, papel="ARQUITETO", percentual=D("3"),
                         base_calculo="VALOR_LIQUIDO", gatilho="RECEBIMENTO"),
    ])
    cliente = db.scalar(select(Parceiro).where(Parceiro.cpf_cnpj == "11444777000161"))
    if cliente is not None:
        dossie = DossieProjeto(codigo=f"IJP-{date.today().year}-00001", cliente_id=cliente.id,
                               nome_projeto="Apartamento Jardins — reforma completa",
                               tipo_projeto="RESIDENCIAL", endereco_obra="Rua Oscar Freire, 1000",
                               cidade="São Paulo", uf="SP", responsavel_comercial_id=1,
                               observacao="Dossiê de demonstração com ambientes para testar o fluxo",
                               coligada_id=coligada_id)  # claude-2 — PT09 (27/11): da empresa de demonstração
        db.add(dossie)
        db.flush()
        db.add_all([
            Ambiente(dossie_id=dossie.id, ordem=1, nome="Cozinha", area_m2=D("18")),
            Ambiente(dossie_id=dossie.id, ordem=2, nome="Sala de estar", area_m2=D("32")),
            Ambiente(dossie_id=dossie.id, ordem=3, nome="Suíte", area_m2=D("24")),
            Ambiente(dossie_id=dossie.id, ordem=4, nome="Varanda", area_m2=D("12")),
        ])
    db.flush()
