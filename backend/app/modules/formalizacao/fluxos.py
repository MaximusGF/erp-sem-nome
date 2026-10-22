"""Matriz de fluxo por linha de negócio: o que cada operação exige e por quais setores ela passa.

Os caminhos vêm da matriz do briefing (Portobello, Bontempo, Artefacto, Smart Design, Vallvé/metais,
Hunter Douglas). São **modelos por categoria**, não afirmação de que cada marca opera exatamente assim:
cada `Marca` pode sobrescrever qualquer exigência sem mexer em código.
"""
from dataclasses import dataclass, field

from app.modules.formalizacao.models import (
    DECORACAO, METAIS, MOBILIARIO, PLANEJADOS, REVESTIMENTO, SOB_MEDIDA, Marca,
)


@dataclass(frozen=True)
class Fluxo:
    codigo: str
    nome: str
    caminho: tuple[str, ...]            # etapas do caminho principal, para a tela de acompanhamento
    setores: tuple[str, ...]            # setores que atuam na execução
    exige_ambientes: bool = False       # itens precisam estar ligados a um ambiente da obra
    exige_medicao: bool = False         # medição em obra antes de especificar/produzir
    exige_revisao_tecnica: bool = False # revisão de ambiente antes de liberar a fábrica
    exige_montagem: bool = False
    exige_instalacao: bool = False
    exige_conferencia_lote: bool = False  # revestimento: embalagem, lote e tonalidade
    exige_medidas_item: bool = False      # sob medida: largura/altura e acionamento por item
    exige_custo_para_margem: bool = True  # sem custo, a margem não é aprovável
    entrada_antes_da_compra: bool = False  # não compra/produz antes de confirmar a entrada
    permite_mostruario: bool = False
    margem_minima: float | None = None


FLUXOS: dict[str, Fluxo] = {
    REVESTIMENTO: Fluxo(
        codigo=REVESTIMENTO, nome="Revestimentos",
        caminho=("Orçamento", "Formalização", "Conferência de quantidades/m², caixas, lotes e tonalidades",
                 "Disponibilidade ou encomenda", "Faturamento", "Entrega"),
        setores=("COMERCIAL", "FINANCEIRO", "ESTOQUE", "COMPRAS", "FISCAL", "LOGISTICA"),
        exige_conferencia_lote=True, permite_mostruario=False, margem_minima=12.0),
    PLANEJADOS: Fluxo(
        codigo=PLANEJADOS, nome="Móveis planejados",
        caminho=("Projeto", "Ambientes", "Orçamento", "Contrato", "Liberação comercial",
                 "Liberação financeira", "Revisão técnica dos ambientes", "Pedido à fábrica",
                 "Acompanhamento", "Entrega e montagem"),
        setores=("COMERCIAL", "CREDITO", "FINANCEIRO", "REVISAO_TECNICA", "COMPRAS", "LOGISTICA",
                 "MONTAGEM", "POS_VENDA"),
        exige_ambientes=True, exige_medicao=True, exige_revisao_tecnica=True, exige_montagem=True,
        entrada_antes_da_compra=True, margem_minima=15.0),
    MOBILIARIO: Fluxo(
        codigo=MOBILIARIO, nome="Mobiliário e peças soltas",
        caminho=("Peça selecionada", "Orçamento", "Formalização",
                 "Reserva de estoque, exposição ou encomenda", "Entrega", "Aceite"),
        setores=("COMERCIAL", "FINANCEIRO", "ESTOQUE", "COMPRAS", "FISCAL", "LOGISTICA", "POS_VENDA"),
        permite_mostruario=True, margem_minima=18.0),
    DECORACAO: Fluxo(
        codigo=DECORACAO, nome="Decoração e soluções",
        caminho=("Produto ou solução", "Orçamento", "Formalização", "Estoque ou encomenda",
                 "Medição, instalação ou serviço técnico quando aplicável", "Entrega", "Aceite"),
        setores=("COMERCIAL", "FINANCEIRO", "ESTOQUE", "COMPRAS", "LOGISTICA", "MONTAGEM"),
        permite_mostruario=True, margem_minima=20.0),
    METAIS: Fluxo(
        codigo=METAIS, nome="Metais, louças e acabamentos",
        caminho=("Especificação", "Compatibilidade e quantidade", "Formalização", "Compra ou reserva",
                 "Entrega"),
        setores=("COMERCIAL", "FINANCEIRO", "ESTOQUE", "COMPRAS", "LOGISTICA"),
        margem_minima=15.0),
    SOB_MEDIDA: Fluxo(
        codigo=SOB_MEDIDA, nome="Sob medida (persianas, cortinas, vidros)",
        caminho=("Visita e medição", "Especificação de dimensões e acionamento", "Orçamento",
                 "Formalização", "Encomenda", "Instalação", "Aceite"),
        setores=("COMERCIAL", "FINANCEIRO", "COMPRAS", "MONTAGEM", "POS_VENDA"),
        exige_medicao=True, exige_instalacao=True, exige_medidas_item=True,
        entrada_antes_da_compra=True, margem_minima=22.0),
}

CAMPOS = ("exige_ambientes", "exige_medicao", "exige_revisao_tecnica", "exige_montagem", "exige_instalacao",
          "exige_conferencia_lote", "exige_medidas_item", "exige_custo_para_margem",
          "entrada_antes_da_compra", "permite_mostruario")


@dataclass
class Regra:
    """O fluxo da marca com as sobrescritas do cadastro aplicadas."""
    fluxo: Fluxo
    marca: Marca
    _valores: dict = field(default_factory=dict)

    def __post_init__(self):
        for campo in CAMPOS:
            override = getattr(self.marca, campo, None)
            self._valores[campo] = getattr(self.fluxo, campo) if override is None else override
        minima = self.marca.margem_minima
        self._valores["margem_minima"] = (float(minima) if minima is not None
                                          else self.fluxo.margem_minima)

    def __getattr__(self, nome):
        valores = self.__dict__.get("_valores", {})
        if nome in valores:
            return valores[nome]
        raise AttributeError(nome)

    @property
    def caminho(self) -> tuple[str, ...]:
        return self.fluxo.caminho

    @property
    def setores(self) -> tuple[str, ...]:
        return self.fluxo.setores

    def resumo(self) -> dict:
        return {"fluxo": self.fluxo.codigo, "nome": self.fluxo.nome, "marca": self.marca.codigo,
                "caminho": list(self.fluxo.caminho), "setores": list(self.fluxo.setores),
                **{campo: self._valores[campo] for campo in CAMPOS},
                "margem_minima": self._valores["margem_minima"]}


def regra(marca: Marca) -> Regra:
    fluxo = FLUXOS.get(marca.fluxo) or FLUXOS[MOBILIARIO]
    return Regra(fluxo=fluxo, marca=marca)


def catalogo() -> list[dict]:
    """Os fluxos disponíveis, para a tela de cadastro de marcas e para a documentação."""
    return [{"codigo": f.codigo, "nome": f.nome, "caminho": list(f.caminho), "setores": list(f.setores),
             **{campo: getattr(f, campo) for campo in CAMPOS}, "margem_minima": f.margem_minima}
            for f in FLUXOS.values()]
