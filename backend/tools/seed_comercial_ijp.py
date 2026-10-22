"""Cria a estrutura comercial do Grupo IJP num banco que já existe (idempotente).

A carga de demonstração (`SEED_DEMO`) só roda em banco vazio. Em uma base já em uso, este utilitário
acrescenta o que falta — marcas por linha de negócio, uma loja, políticas de comissão e um dossiê de
exemplo com ambientes — sem tocar em nada que já esteja cadastrado.

Uso (fora do container):
    cd backend && .venv/Scripts/python tools/seed_comercial_ijp.py
Uso (no container):
    docker compose exec backend python tools/seed_comercial_ijp.py

Os percentuais de comissão e as margens mínimas são exemplo: confirme com os gestores de cada marca.
"""
import sys
from datetime import date
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.modules.cadastros.models import Parceiro  # noqa: E402
from app.modules.core.models import Coligada, Filial  # noqa: E402
from app.modules.formalizacao.models import (  # noqa: E402
    Ambiente, DossieProjeto, Loja, Marca, PoliticaComissao,
)

MARCAS = [
    ("PORTOBELLO", "Portobello (revestimentos)", "REVESTIMENTO", "SALESFORCE"),
    ("BONTEMPO", "Bontempo (móveis planejados)", "PLANEJADOS", "FOCCO"),
    ("ARTEFACTO", "Artefacto (mobiliário)", "MOBILIARIO", "SALESFORCE"),
    ("SMART_DESIGN", "Smart Design (decoração e soluções)", "DECORACAO", "MANUAL"),
    ("VALLVE", "Vallvé (metais e louças)", "METAIS", "MANUAL"),
    ("HUNTER_DOUGLAS", "Hunter Douglas (persianas sob medida)", "SOB_MEDIDA", "MANUAL"),
]
POLITICAS = [("VENDEDOR", D("2.5"), "VALOR_LIQUIDO", "FORMALIZACAO"),
             ("ARQUITETO", D("3"), "VALOR_LIQUIDO", "RECEBIMENTO")]
AMBIENTES = [("Cozinha", D("18")), ("Sala de estar", D("32")), ("Suíte", D("24")), ("Varanda", D("12"))]


def main() -> None:
    with SessionLocal() as db:
        coligada = db.scalars(select(Coligada).order_by(Coligada.codigo)).first()
        if coligada is None:
            raise SystemExit("Nenhuma coligada cadastrada: crie a empresa antes de rodar este utilitário")
        filial = db.scalars(select(Filial).where(Filial.coligada_id == coligada.id)
                            .order_by(Filial.codigo)).first()
        if filial is None:
            raise SystemExit("Nenhuma filial cadastrada na coligada")

        criadas = []
        for codigo, nome, fluxo, origem in MARCAS:
            if db.scalar(select(Marca).where(Marca.codigo == codigo)):
                continue
            db.add(Marca(codigo=codigo, nome=nome, fluxo=fluxo, coligada_id=coligada.id,
                         sistema_origem=origem))
            criadas.append(codigo)
        db.flush()

        if not db.scalar(select(Loja).where(Loja.codigo == "LJ01")):
            db.add(Loja(codigo="LJ01", nome="Showroom matriz", filial_id=filial.id,
                        endereco=f"{filial.logradouro or ''} {filial.numero or ''}".strip() or None))
            criadas.append("loja LJ01")

        for papel, percentual, base, gatilho in POLITICAS:
            if db.scalar(select(PoliticaComissao).where(PoliticaComissao.marca_id.is_(None),
                                                        PoliticaComissao.papel == papel)):
                continue
            db.add(PoliticaComissao(marca_id=None, papel=papel, percentual=percentual,
                                    base_calculo=base, gatilho=gatilho))
            criadas.append(f"política {papel}")

        cliente = db.scalars(select(Parceiro).where(Parceiro.eh_cliente, Parceiro.ativo)
                             .order_by(Parceiro.id)).first()
        if cliente is not None and not db.scalar(select(DossieProjeto)):
            dossie = DossieProjeto(
                codigo=f"IJP-{date.today().year}-00001", cliente_id=cliente.id,
                nome_projeto="Projeto de demonstração — reforma completa", tipo_projeto="RESIDENCIAL",
                endereco_obra="Endereço da obra", cidade=filial.cidade, uf=filial.uf,
                responsavel_comercial_id=1,
                observacao="Dossiê de exemplo criado por tools/seed_comercial_ijp.py")
            db.add(dossie)
            db.flush()
            for ordem, (nome, area) in enumerate(AMBIENTES, start=1):
                db.add(Ambiente(dossie_id=dossie.id, ordem=ordem, nome=nome, area_m2=area))
            criadas.append(f"dossiê {dossie.codigo} com {len(AMBIENTES)} ambientes")

        db.commit()
        print("Nada a fazer: estrutura comercial já existe" if not criadas
              else "Criado: " + ", ".join(criadas))


if __name__ == "__main__":
    main()
