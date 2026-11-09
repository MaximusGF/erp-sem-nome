"""Compara o modelo com o banco e acrescenta o que falta — só adição, nunca remoção.

Enquanto não houver Alembic, `create_all` cria tabelas novas mas **não** acrescenta colunas novas em
tabelas que já existem. Em um banco já em uso (com dados que não se quer perder), este utilitário:

- cria as tabelas que faltam (o mesmo que o `create_all` da subida faz);
- gera `ALTER TABLE ... ADD COLUMN` para cada coluna do modelo que não existe no banco;
- alarga VARCHAR que ficou menor que o modelo (PostgreSQL; só aumenta, nunca reduz);
- cria os índices do modelo que faltam no banco (`CREATE INDEX IF NOT EXISTS`);
- nunca remove coluna, nunca troca tipo e nunca mexe em dado — o que não cabe nessas regras é só listado;
- cria ou atualiza as visões das Consultas SQL (`vw_usuarios`, `vw_usuario_acessos`, `vw_perfis_permissoes`,
  `vw_dicionario_tabelas`, `vw_dicionario_colunas`) e regenera o dicionário de dados.

Uso:
    docker compose exec backend python tools/sincronizar_esquema.py            # mostra o que falta
    docker compose exec backend python tools/sincronizar_esquema.py --aplicar  # aplica as adições
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import inspect, text  # noqa: E402
from sqlalchemy.schema import CreateIndex, CreateTable  # noqa: E402

from app.database import Base, engine  # noqa: E402
import app.main  # noqa: E402,F401  importa todos os módulos para popular o metadata


def tipo_sql(coluna) -> str:
    return coluna.type.compile(dialect=engine.dialect)


# Restrições únicas ampliadas no modelo: a nova inclui todas as colunas da antiga e mais alguma, então nenhuma
# linha que já existe pode violá-la. Troca-se a antiga pela nova dentro de uma transação.
RESTRICOES_AMPLIADAS = {
    "titulos": ("uq_titulo", "uq_titulo_filial", ("filial_id", "tipo", "prefixo", "numero", "parcela", "parceiro_id")),
}


def restricoes_a_ampliar(inspetor) -> list[tuple[str, str, str, tuple]]:
    planos = []
    for tabela, (antiga, nova, colunas) in RESTRICOES_AMPLIADAS.items():
        try:
            nomes = {u["name"] for u in inspetor.get_unique_constraints(tabela)}
        except Exception:  # noqa: BLE001 — tabela ainda não existe
            continue
        if antiga in nomes and nova not in nomes:
            planos.append((tabela, antiga, nova, colunas))
    return planos


def main() -> None:
    aplicar = "--aplicar" in sys.argv
    inspetor = inspect(engine)
    existentes = set(inspetor.get_table_names())

    tabelas_novas = [t for t in Base.metadata.sorted_tables if t.name not in existentes]
    adicoes: list[tuple[str, str]] = []
    indices = []
    avisos: list[str] = []

    for tabela in Base.metadata.sorted_tables:
        if tabela.name not in existentes:
            continue
        no_banco = {c["name"]: c for c in inspetor.get_columns(tabela.name)}
        indices_banco = {i["name"] for i in inspetor.get_indexes(tabela.name)}
        sem_decisao = {c.name for c in tabela.columns if c.name not in no_banco and not c.nullable
                       and c.server_default is None and c.default is None}
        # índice de coluna nova é criado depois dela; o de coluna que exige decisão manual fica para depois
        indices.extend(i for i in tabela.indexes if i.name and i.name not in indices_banco
                       and not any(c.name in sem_decisao for c in i.columns))
        for coluna in tabela.columns:
            if coluna.name in no_banco:
                atual = getattr(no_banco[coluna.name]["type"], "length", None)
                novo = getattr(coluna.type, "length", None)
                if (engine.dialect.name == "postgresql" and atual and novo and novo > atual
                        and type(coluna.type).__name__ in ("String", "VARCHAR")):
                    # alargar VARCHAR não perde dado e não troca o tipo
                    adicoes.append((tabela.name, f"ALTER TABLE {tabela.name} ALTER COLUMN {coluna.name} TYPE VARCHAR({novo})"))
                continue
            if not coluna.nullable and coluna.server_default is None and coluna.default is None:
                # coluna obrigatória sem padrão: exige decisão (qual valor para as linhas antigas?)
                avisos.append(f"{tabela.name}.{coluna.name} é NOT NULL sem default — defina um valor "
                              f"padrão no modelo ou preencha manualmente antes")
                continue
            sql = f"ALTER TABLE {tabela.name} ADD COLUMN {coluna.name} {tipo_sql(coluna)}"
            if coluna.default is not None and getattr(coluna.default, "is_scalar", False):
                valor = coluna.default.arg
                literal = f"'{valor}'" if isinstance(valor, str) else (
                    str(valor).upper() if isinstance(valor, bool) else str(valor))
                sql += f" DEFAULT {literal}"
            adicoes.append((tabela.name, sql))

    if tabelas_novas:
        print(f"Tabelas a criar ({len(tabelas_novas)}): "
              + ", ".join(t.name for t in tabelas_novas))
    if adicoes:
        print(f"Colunas a acrescentar ou alargar ({len(adicoes)}):")
        for _, sql in adicoes:
            print(f"  {sql}")
    if indices:
        print(f"Índices a criar ({len(indices)}): " + ", ".join(i.name for i in indices))
    if avisos:
        print(f"Precisam de decisão manual ({len(avisos)}):")
        for aviso in avisos:
            print(f"  {aviso}")
    ampliar = restricoes_a_ampliar(inspetor) if engine.dialect.name == "postgresql" else []
    if ampliar:
        print(f"Restrições únicas a ampliar ({len(ampliar)}):")
        for tabela, antiga, nova, colunas in ampliar:
            print(f"  {tabela}: {antiga} → {nova} ({', '.join(colunas)})")
    if not (tabelas_novas or adicoes or indices or avisos or ampliar):
        print("Banco já está igual ao modelo")
        return
    if not aplicar:
        print("\nNada foi alterado. Rode com --aplicar para executar as adições acima.")
        return

    for tabela in tabelas_novas:
        with engine.begin() as conexao:
            conexao.execute(CreateTable(tabela))
        print(f"  criada {tabela.name}")
        for indice in tabela.indexes:
            with engine.begin() as conexao:
                conexao.execute(CreateIndex(indice, if_not_exists=True))
    for nome, sql in adicoes:
        with engine.begin() as conexao:
            conexao.execute(text(sql))
        print(f"  ok {sql}")
    for indice in indices:
        with engine.begin() as conexao:
            conexao.execute(CreateIndex(indice, if_not_exists=True))
        print(f"  índice {indice.name}")
    for tabela, antiga, nova, colunas in ampliar:
        with engine.begin() as conexao:
            conexao.execute(text(f"ALTER TABLE {tabela} DROP CONSTRAINT {antiga}"))
            conexao.execute(text(f"ALTER TABLE {tabela} ADD CONSTRAINT {nova} UNIQUE ({', '.join(colunas)})"))
        print(f"  restrição {tabela}.{antiga} → {nova}")
    print(f"\nAplicado: {len(tabelas_novas)} tabela(s), {len(adicoes)} coluna(s) e {len(indices)} índice(s). "
          "Nenhum dado foi removido.")


def visoes_seguras() -> None:
    """claude-1 — dicionário: cria/atualiza as visões das Consultas SQL e regenera dic_tabelas/dic_colunas."""
    from app.modules.consultas.dicionario import regenerar
    from app.modules.consultas.visoes import VISOES, VISOES_DICIONARIO, criar_visoes
    if "--aplicar" not in sys.argv:
        print(f"Visões a criar/atualizar com --aplicar: {', '.join([*VISOES, *VISOES_DICIONARIO])}; "
              "e o dicionário de dados (dic_tabelas/dic_colunas) é regenerado")
        return
    with engine.begin() as conexao:
        criadas = criar_visoes(conexao)
        tabelas = regenerar(conexao)
    print(f"Visões criadas/atualizadas: {', '.join(criadas) or 'nenhuma'}; dicionário com {tabelas} tabela(s)")


if __name__ == "__main__":
    main()
    visoes_seguras()  # claude-1 — dicionário
