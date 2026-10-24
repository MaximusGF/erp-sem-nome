# Padrões de desenvolvimento do ERP

Este documento mostra como um domínio é construído neste ERP: estrutura, convenções, integração entre módulos,
testes e critério de pronto. Vale para qualquer pessoa ou agente que for implementar telas do Atlas.

## 1. Stack e onde fica cada coisa

| Camada | Tecnologia | Pasta |
|---|---|---|
| API | Python 3.12, FastAPI, SQLAlchemy 2 (ORM tipado), Pydantic 2 | `backend/app` |
| Banco | PostgreSQL 16 (produção/Docker); SQLite em memória nos testes | — |
| Interface | React 18, TypeScript, Vite, React Router | `frontend/src` |
| Execução | Docker Compose: `db`, `backend` (uvicorn :8000), `frontend` (nginx :8080 com proxy `/api`) | `docker-compose.yml` |

Um domínio é uma pasta em `backend/app/modules/<dominio>/`:

| Arquivo | Conteúdo |
|---|---|
| `models.py` | Tabelas SQLAlchemy. Herdam `Base` e, se tiverem auditoria de data, `Timestamped` (`id`, `criado_em`, `atualizado_em`). |
| `service.py` | Regras de negócio. Levanta `RegraNegocio` (vira HTTP 422 com a mensagem), dá `db.flush()` e **nunca faz commit**. |
| `router.py` | Rotas FastAPI. Validam a entrada com Pydantic, checam a permissão, chamam o serviço e fazem `db.commit()`. |
| `schemas.py` | Opcional. Modelos Pydantic de entrada e saída quando são reaproveitados. |

## 2. Contexto, permissão e escopo

- **Contexto:** toda rota recebe `ctx: Contexto = Depends(perm("RECURSO", "acao"))`.
  - `ctx.usuario` traz `id`, `nome` e `admin`.
  - `ctx.coligada` é a empresa ativa (cabeçalho `X-Coligada-Id`).
  - `ctx.filial` é a filial ativa ou `None`; `ctx.exigir_filial()` falha com 422 se não houver.
  - `ctx.filiais_ids` são as filiais permitidas ao usuário.
- **Recursos:** ficam em `backend/app/modules/seguranca/recursos.py`, num dicionário
  `"CHAVE": ("GRUPO", "Descrição", ações)`.
  - `CRUD = ("consultar", "incluir", "alterar", "excluir")`; ações extras se acrescentam
    (`CRUD + ("aprovar",)`).
  - Cada domínio acrescenta **um bloco próprio** comentado (`# <domínio>`).
- **Isolamento:** registro de uma coligada não pode ser lido nem alterado em outra.
  - Sempre filtre por `coligada_id == ctx.coligada.id` ou `filial_id in ctx.filiais_ids`.
  - Fora do escopo, responda 404, não 403.
- **Usuário da requisição:** `db.info["usuario_id"]` traz o usuário, para trilhas de auditoria no serviço.

## 3. Regras de escrita

- **Validação no backend:** tipo, tamanho, domínio, obrigatoriedade condicional, somatórios contra o cabeçalho e
  transições de estado. A interface só repete por conforto.
- **Estados:** use estados explícitos (`RASCUNHO → EM_APROVACAO → APROVADO → ...`) e recuse transição inválida com
  mensagem clara.
- **Exclusões:** registro com uso (movimento, lançamento, vínculo) não se exclui: inativa ou cancela com motivo.
- **Números:** valores monetários em `Numeric(15, 2)` e quantidades em `Numeric(15, 4)`; arredonde com `q()` de
  `app.common`.
- **Datas:** `date` para competência e vencimento, `datetime` para eventos.
- **Numeração de documentos:** `core.service.proximo_numero(db, filial_id, "CHAVE")` ou
  `proximo_numero_coligada(db, coligada_id, "CHAVE")`. É única e com lock.
- **Integração com outros domínios:** chame o **serviço** deles, nunca escreva na tabela deles.

| Para | Chame |
|---|---|
| Estoque | `estoque.service.entrada(db, produto=, local_id=, data=, quantidade=, custo_unitario=, historico=)` e `saida(...)`; `quantidade_disponivel(db, produto_id, local_id)` |
| Financeiro | `financeiro.service.criar_titulo(db, filial_id, TituloIn(...), origem="SEU_DOMINIO")` ou `gerar_titulos(...)` para parcelas |
| Contábil | `contabil.service.lancar(db, data=, historico=, partidas=[PartidaDados(conta_id, "D"/"C", valor)], filial_id=, origem=, origem_id=)` |
| Aprovação | `workflow.service.abrir(db, codigo_processo=, coligada_id=, filial_id=, documento_tipo=, documento_id=, descricao=, solicitante_id=, valor=)`, depois `workflow.service.aprovado(db, documento_tipo, documento_id)` |
| Movimentos (NF, pedidos) | `movimentos.service.salvar(db, filial, MovimentoIn(...))`, `concluir(db, filial, mov)`, `cancelar(...)` |
| Linha do tempo | registre os eventos próprios do documento numa tabela de eventos; `plataforma.service.linha_do_tempo` reúne as fontes |

## 4. Interface

- **Página:** uma página por domínio em `frontend/src/pages/<dominio>.tsx`, com um componente exportado por tela.
- **API:** `api(caminho, { body })` faz POST, `{ method: 'PUT', body }` faz PUT e `{ method: 'DELETE' }` faz
  DELETE. O caminho é sem `/api`.
- **Modal:** `Modal` com `titulo`, `onFechar`, `largo`/`estreito`.
- **Classes CSS:**
  - `topo`, `card`, `tabela`, `filtros`, `botoes`, `abas`;
  - `form` (grade, com `span2`/`span3`/`span4`), `label.check`;
  - `primario`, `pequeno`, `perigo`, `num`, `muted`, `vazio`, `erro`, `aviso`, `alerta`, `clicavel`;
  - `status <ESTADO>`: `FATURADO` verde, `CANCELADO` vermelho, `ABERTO` neutro.
- **Menu e rotas:** em `frontend/src/App.tsx`, `MENU` (`[rota, nome, RECURSO]` dentro do grupo) e `ROTAS`
  (`[rota, <Componente />]`).
- **O que cada tela tem:**
  - lista com filtros;
  - formulário na ordem das abas do contrato do Atlas;
  - ações de estado com confirmação;
  - mensagem de erro do backend visível.

## 5. Testes

- **Onde:** `backend/tests/test_<dominio>.py`, com a fixture `client`.
  - O banco SQLite em memória é recriado a cada teste, já com a carga de demonstração:
    - coligada 1 e filial 1 (SP, CNPJ 11222333000181);
    - produtos 1001, 1002, 2001 e 3001;
    - fornecedor "Distribuidora Beta Ltda" (12345678000195) e clientes;
    - funcionários 0001 e 0002;
    - plano de contas, naturezas, contas bancárias "Caixa" e "Banco do Brasil".
  - O usuário admin já está autenticado no cliente.
- **Mínimo por tela:**
  - um caminho feliz completo (inclusão → ação de estado → efeito nos outros módulos);
  - um erro de negócio (422) com a mensagem conferida.
- **Testes que sempre rodam junto:**
  - `tests/test_atlas.py`: consistência da cobertura;
  - `tests/test_auditoria_rotas.py`: toda rota exige permissão e nenhuma devolve 500.

## 6. Atlas (medição)

- **Telas:** `backend/app/modules/atlas/cobertura.py`, em `COBERTURA`, com
  `"ERP-XXXX": ("implementado", "/rota", "o que a tela faz / lacuna")`, na ordem do id.
- **Itens de caderno:** `backend/app/modules/atlas/cobertura_cadernos.py`. Troque `(N|P, "X", "", "...")` por
  `(I, "X", "/rota", "o que foi feito")` na mesma posição; não mude a quantidade de linhas.
- **Especificação:** `python tools/especificacao_dominio.py "<Domínio>"` imprime abas e campos de cada tela em aberto;
  `--cadernos <lane>` lista os itens de caderno.

## 7. Critério de pronto (por tela)

Uma tela está pronta quando tem:

1. API com listar, consultar, incluir, alterar e as ações de estado do domínio;
2. permissão registrada;
3. tela com lista, formulário pelas abas do contrato e ações;
4. testes com caminho feliz e erro de negócio;
5. linha `implementado` no Atlas;
6. documentação do domínio em `docs/<dominio>.md`.

## 8. Ambiente

- **Fim de linha:** LF (`.gitattributes` garante). Ao gravar arquivo por script, use `newline="\n"`.
- **Esquema:** tabela nova é criada sozinha na subida (`create_all`). Coluna nova em tabela existente precisa de
  `tools/sincronizar_esquema.py --aplicar` no banco do Docker, que só acrescenta.
- **Testes locais:**

  ```
  cd backend
  PYTHONIOENCODING=utf-8 .venv/Scripts/python -m pytest -q tests/test_<dominio>.py
  ```

- **Tipagem do frontend:** em `frontend/`, `npx tsc --noEmit -p .`.
