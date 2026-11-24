"""claude-2 — Studio de projetos: tabelas.

Decisões (aditivo "objetos interativos", 24/11/2026, e o usuário):
  - o projeto é do dono; o administrador do sistema também vê e edita; o dono convida colegas para ver ou editar;
    ninguém mais enxerga o projeto (nem na lista, nem pelo endereço);
  - sem aprovação gerencial: revisões são versões salvas (imutáveis) e a revisão em edição é sempre uma só;
  - a cena é uma árvore em milímetros, Z para cima (Imóvel > Pavimento > Ambiente > Grupo > Objeto); componentes
    e subcomponentes vêm do modelo do objeto e guardam só as alterações da instância (posição, giro, material,
    visibilidade), pela chave semântica do componente.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamped


class ProjetoStudio(Timestamped, Base):
    __tablename__ = "stu_projetos"
    __table_args__ = (UniqueConstraint("filial_id", "codigo", name="uq_stu_projeto_codigo"),)

    filial_id: Mapped[int] = mapped_column(ForeignKey("filiais.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(150))
    descricao: Mapped[str | None] = mapped_column(Text)
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("parceiros.id"), index=True)
    cliente_provisorio: Mapped[str | None] = mapped_column(String(150))
    local_obra: Mapped[str | None] = mapped_column(Text)            # JSON: cep, logradouro, numero, bairro, cidade, uf
    dono_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    dossie_id: Mapped[int | None] = mapped_column(ForeignKey("cml_dossies.id"), index=True)
    obra_id: Mapped[int | None] = mapped_column(ForeignKey("prj_projetos.id"))
    status: Mapped[str] = mapped_column(String(12), default="ABERTO", index=True)  # ABERTO | EM_ANDAMENTO | ARQUIVADO
    versao: Mapped[int] = mapped_column(default=1)                  # controle otimista do cadastro
    revisao_atual_id: Mapped[int | None] = mapped_column(ForeignKey("stu_revisoes.id", use_alter=True))
    arquivado_em: Mapped[datetime | None]
    motivo_arquivamento: Mapped[str | None] = mapped_column(String(300))
    chave_idempotencia: Mapped[str | None] = mapped_column(String(80), unique=True)
    hash_criacao: Mapped[str | None] = mapped_column(String(64))
    origem_projeto_id: Mapped[int | None] = mapped_column(ForeignKey("stu_projetos.id"))


class ParticipanteStudio(Timestamped, Base):
    """Colega convidado pelo dono: VER (só leitura) ou EDITAR."""
    __tablename__ = "stu_participantes"
    __table_args__ = (UniqueConstraint("projeto_id", "usuario_id", name="uq_stu_participante"),)

    projeto_id: Mapped[int] = mapped_column(ForeignKey("stu_projetos.id"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    papel: Mapped[str] = mapped_column(String(8))
    convidado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))


class RevisaoStudio(Timestamped, Base):
    """EM_EDICAO (uma por projeto) ou SALVA (versão congelada, com hash do conteúdo)."""
    __tablename__ = "stu_revisoes"
    __table_args__ = (UniqueConstraint("projeto_id", "sequencia", name="uq_stu_revisao_seq"),)

    projeto_id: Mapped[int] = mapped_column(ForeignKey("stu_projetos.id"), index=True)
    sequencia: Mapped[int]
    revisao_pai_id: Mapped[int | None] = mapped_column(ForeignKey("stu_revisoes.id"))
    status: Mapped[str] = mapped_column(String(10), default="EM_EDICAO")
    nome: Mapped[str | None] = mapped_column(String(120))
    versao_cena: Mapped[int] = mapped_column(default=1)
    hash_conteudo: Mapped[str | None] = mapped_column(String(64))
    salva_em: Mapped[datetime | None]
    salva_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    criada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class NoCena(Timestamped, Base):
    """Um nó da árvore da cena de uma revisão. Medidas em mm; giro em quatérnio (x, y, z, w); Z para cima."""
    __tablename__ = "stu_nos"
    __table_args__ = (UniqueConstraint("revisao_id", "chave", name="uq_stu_no_chave"),)

    revisao_id: Mapped[int] = mapped_column(ForeignKey("stu_revisoes.id"), index=True)
    chave: Mapped[str] = mapped_column(String(32))                  # identidade lógica, estável entre revisões
    pai_chave: Mapped[str | None] = mapped_column(String(32))
    tipo: Mapped[str] = mapped_column(String(12))                   # IMOVEL PAVIMENTO AMBIENTE GRUPO OBJETO
    nome: Mapped[str] = mapped_column(String(120))
    ordem: Mapped[int] = mapped_column(default=0)
    px: Mapped[float] = mapped_column(default=0.0)
    py: Mapped[float] = mapped_column(default=0.0)
    pz: Mapped[float] = mapped_column(default=0.0)
    qx: Mapped[float] = mapped_column(default=0.0)
    qy: Mapped[float] = mapped_column(default=0.0)
    qz: Mapped[float] = mapped_column(default=0.0)
    qw: Mapped[float] = mapped_column(default=1.0)
    lx: Mapped[float | None]                                        # dimensões (largura, profundidade, altura)
    ly: Mapped[float | None]
    lz: Mapped[float | None]
    modelo: Mapped[str | None] = mapped_column(String(60))         # ex.: movel:SOFA, produto:123
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"))
    propriedades: Mapped[str] = mapped_column(Text, default="{}")  # JSON por tipo (contorno do ambiente, pé-direito…)
    materiais: Mapped[str] = mapped_column(Text, default="{}")     # JSON: slot -> {cor, material}
    componentes: Mapped[str] = mapped_column(Text, default="{}")   # JSON: chave do componente -> alterações
    visivel: Mapped[bool] = mapped_column(default=True)
    bloqueado: Mapped[bool] = mapped_column(default=False)
    removido: Mapped[bool] = mapped_column(default=False)          # lixeira: desfazer traz de volta


class ComandoStudio(Timestamped, Base):
    __tablename__ = "stu_comandos"

    revisao_id: Mapped[int] = mapped_column(ForeignKey("stu_revisoes.id"), index=True)
    comando_id: Mapped[str] = mapped_column(String(64), unique=True)
    tipo: Mapped[str] = mapped_column(String(40))
    dados: Mapped[str] = mapped_column(Text)
    hash_dados: Mapped[str] = mapped_column(String(64))
    inverso: Mapped[str | None] = mapped_column(Text)
    versao_base: Mapped[int]
    versao_resultado: Mapped[int]
    resultado: Mapped[str | None] = mapped_column(Text)
    desfeito: Mapped[bool] = mapped_column(default=False)
    desfaz_comando_id: Mapped[int | None] = mapped_column(ForeignKey("stu_comandos.id"))
    refeito: Mapped[bool] = mapped_column(default=False)
    e_refazer: Mapped[bool] = mapped_column(default=False)  # comando criado por um refazer (faz parte da pilha)
    autor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class ArquivoStudio(Timestamped, Base):
    __tablename__ = "stu_arquivos"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("stu_projetos.id"), index=True)
    nome: Mapped[str] = mapped_column(String(200))
    finalidade: Mapped[str] = mapped_column(String(12))
    mime: Mapped[str] = mapped_column(String(100))
    tamanho: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    chave: Mapped[str] = mapped_column(String(200))
    destino: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(10), default="ATIVO")
    motivo_remocao: Mapped[str | None] = mapped_column(String(300))
    enviado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


# ---- catálogo versionado (etapa 4 do aditivo) ---------------------------------------------------------------------

class LicencaStudio(Timestamped, Base):
    """Direitos de uso de um modelo: sem licença registrada que permita uso comercial, nada se publica."""
    __tablename__ = "stu_licencas"
    __table_args__ = (UniqueConstraint("coligada_id", "nome", name="uq_stu_licenca_nome"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    url: Mapped[str | None] = mapped_column(String(300))
    uso_comercial: Mapped[bool] = mapped_column(default=False)
    redistribuicao: Mapped[bool] = mapped_column(default=False)
    atribuicao_obrigatoria: Mapped[bool] = mapped_column(default=False)
    texto_atribuicao: Mapped[str | None] = mapped_column(String(300))


class ItemCatalogo(Timestamped, Base):
    __tablename__ = "stu_catalogo_itens"
    __table_args__ = (UniqueConstraint("coligada_id", "chave", name="uq_stu_catalogo_chave"),)

    coligada_id: Mapped[int] = mapped_column(ForeignKey("coligadas.id"), index=True)
    chave: Mapped[str] = mapped_column(String(80))
    nome: Mapped[str] = mapped_column(String(150))
    categoria: Mapped[str] = mapped_column(String(120), default="Outros")   # caminho: "Cozinha/Eletro"
    tags: Mapped[str | None] = mapped_column(String(300))
    sku: Mapped[str | None] = mapped_column(String(60))
    fabricante: Mapped[str | None] = mapped_column(String(120))
    criado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class VersaoCatalogo(Timestamped, Base):
    """RASCUNHO (editável) → PUBLICADA (imutável) → RETIRADA (sai da busca; projetos que usam continuam)."""
    __tablename__ = "stu_catalogo_versoes"
    __table_args__ = (UniqueConstraint("item_id", "versao", name="uq_stu_catalogo_versao"),)

    item_id: Mapped[int] = mapped_column(ForeignKey("stu_catalogo_itens.id"), index=True)
    versao: Mapped[int]
    status: Mapped[str] = mapped_column(String(10), default="RASCUNHO")
    modelo_base: Mapped[str] = mapped_column(String(60))                 # generico:X ou arquivo
    arquivo_chave: Mapped[str | None] = mapped_column(String(200))
    arquivo_sha256: Mapped[str | None] = mapped_column(String(64))
    arquivo_tamanho: Mapped[int | None]
    miniatura_chave: Mapped[str | None] = mapped_column(String(200))
    lx: Mapped[float]
    ly: Mapped[float]
    lz: Mapped[float]
    politica: Mapped[str] = mapped_column(String(12), default="PARAMETRICO")
    nivel: Mapped[str] = mapped_column(String(20), default="ESTATICO")   # ESTATICO CONFIGURAVEL ARTICULADO PARAMETRICO FABRICACAO_VALIDADA
    unidade_origem: Mapped[str | None] = mapped_column(String(4))        # m, cm, mm (importação)
    medidas_origem: Mapped[str | None] = mapped_column(Text)              # JSON: medidas lidas do arquivo, sem conversão
    licenca_id: Mapped[int | None] = mapped_column(ForeignKey("stu_licencas.id"))
    fonte_url: Mapped[str | None] = mapped_column(String(300))
    autor: Mapped[str | None] = mapped_column(String(120))
    origem: Mapped[str] = mapped_column(String(12), default="PROPRIA")   # PROPRIA IMPORTADA FABRICANTE
    relatorio: Mapped[str | None] = mapped_column(Text)                   # JSON: verificação do arquivo
    publicada_em: Mapped[datetime | None]
    publicada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class RenderStudio(Timestamped, Base):
    """Render de uma foto congelada da cena (etapa 5 do aditivo, T25): editar depois não muda o que está sendo
    renderizado. O desenho é feito no navegador (o servidor não tem placa de vídeo) e volta como arquivo do projeto."""
    __tablename__ = "stu_renders"

    projeto_id: Mapped[int] = mapped_column(ForeignKey("stu_projetos.id"), index=True)
    revisao_id: Mapped[int] = mapped_column(ForeignKey("stu_revisoes.id"))
    versao_cena: Mapped[int]
    nome: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(12), default="PENDENTE")   # PENDENTE PROCESSANDO CONCLUIDO FALHOU CANCELADO
    cena: Mapped[str] = mapped_column(Text)                                 # JSON: nós da cena no momento do pedido
    camera: Mapped[str] = mapped_column(Text)                               # JSON: posição, alvo, planta
    largura: Mapped[int]
    altura: Mapped[int]
    hash_cena: Mapped[str] = mapped_column(String(64))
    arquivo_id: Mapped[int | None] = mapped_column(ForeignKey("stu_arquivos.id"))
    solicitado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    iniciado_em: Mapped[datetime | None]
    concluido_em: Mapped[datetime | None]
    erro: Mapped[str | None] = mapped_column(String(300))
