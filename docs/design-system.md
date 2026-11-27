# Design System do ERP — Grupo IJP

> **Atualização de 27/11/2026: o visual deste documento foi substituído.** Valem as cores, o vidro, a tipografia, o
> tema claro e escuro e os gráficos de [`DESIGN.md`](../DESIGN.md) (Liquid Glass: marca IJP com a linguagem da Apple,
> código em `frontend/src/liquid-glass.css`). Deixaram de valer daqui as regras "sem gradiente", "sombra só em
> sobreposições", vidro só na barra e nas sobreposições, a fonte Avenir Next como principal e os valores de tokens da
> seção 2. **Continuam valendo** a navegação (trilho, painel, busca Ctrl+K, favoritos), os princípios 2 a 7 abaixo, a
> acessibilidade e a matriz de rotas.

Fonte de verdade do visual, da navegação e dos padrões de interação do frontend (`frontend/src`). Branch `redesign`.
Nada aqui muda regra de negócio, hierarquia de aprovação, campo obrigatório, permissão, cálculo, contrato de API,
banco de dados, integração ou trilha de auditoria. A cobertura rota a rota está em `docs/matriz-rotas.md`.

## 1. Princípios

1. **Luxo silencioso** (identidade visual do Grupo IJP): pouco ruído, muito respiro, uma cor (IJP Olive) usada em
   detalhe. Sem gradiente; sombra só em sobreposições; cores semânticas só com texto, nunca sozinhas.
2. **Achar antes de ler.** Toda tela tem caminho curto: trilho de áreas, painel da área, busca universal (Ctrl+K),
   favorito ou recente.
3. **Uma ação principal por tela.** Ela é o botão primário (olive). As outras são secundárias; as perigosas aparecem em
   vermelho terroso e pedem confirmação.
4. **Divulgação progressiva.** Trilho mostra áreas; o painel mostra submódulos e telas; o formulário mostra primeiro o
   essencial, com o avançado em seções recolhíveis — nunca escondido atrás de aba (campo obrigatório fica à vista).
5. **Orientado por tarefa.** Documento com fluxo mostra em que etapa está, o que fazer agora e o que impede de avançar.
6. **Acessível por padrão** (WCAG 2.2 AA): contraste conferido, foco visível, teclado em tudo, rótulo em todo campo,
   diálogos com foco preso, redução de movimento e de transparência.
7. **Rápido de verdade.** Cada arquivo de página só baixa quando a tela abre; a casca não recarrega entre telas;
   consultas repetidas viram uma só; cadastros de referência ficam em cache curto.

## 2. Tokens (`frontend/src/styles.css`, `:root`)

| Grupo | Token | Valor | Uso |
|---|---|---|---|
| Marca | `--olive` (`--primary`) | `#7C7562` | botão primário, ícones, números de KPI (4,6:1 em branco) |
| | `--olive-texto` | `#6D6754` | links e títulos de tabela sobre Off-white (5,3:1) |
| | `--olive-escuro` | `#5F5948` | hover do primário, cor de foco (`--foco`) |
| | `--olive-50` / `--olive-100` | `#F4F2ED` / `#ECE8DF` | hover e seleção |
| Neutros | `--grafite` (`--text`) | `#1A1A1A` | texto |
| | `--off-white` (`--bg`) / `--surface` / `--surface-2` | `#FAF8F4` / branco / `#F3F0E9` | fundo da página / cartões e tabelas / colunas de kanban |
| | `--areia` (`--border`) / `--border-forte` | `#E8E3D8` / mais escuro | linhas decorativas / botões |
| | `--muted` | `#6B6556` | texto secundário (5,8:1) |
| | `--borda-campo` | `#948E7D` | contorno de campo (≥ 3:1, critério 1.4.11) |
| Semânticas | `--danger` / `--success` / `--warning` / `--info` | `#9A3B2E` / `#3E5E36` / `#7A5A12` / `#3D5664` | sempre com texto; fundo e borda claros (`-bg`, `-borda`); prioridade e tipo de evento usam estas cores |
| Estados | `.status.<CODIGO>` | cores semânticas | selo de situação; o texto vem de `rotuloCodigo` |
| Forma | `--radius-sm` / `--radius` / `--radius-lg` | 6 / 10 / 14 px | campos e botões / cartões / modais e gaveta |
| Espaço | `--esp-1` … `--esp-8` | 4, 8, 12, 16, 20, 24, 32 px | escala de 4 px |
| Elevação | `--sombra-sobreposicao` | sombra suave | só modal, gaveta, busca, menus e painel flutuante |
| Vidro | `--vidro`, `--vidro-forte`, `--vidro-borda`, `--desfoque` | Off-white/branco translúcido + `blur(14px)` | **só** barra superior, painel flutuante, busca, menus e avisos |
| Movimento | `--duracao` | 160 ms | transições; 0 com movimento reduzido |
| Tipografia | `--fonte` | Avenir Next → Montserrat → Segoe UI | caixa alta espaçada nos rótulos (assinatura da marca) |
| | `--tam-micro` / `--tam-pequeno` / `--tam-base` / `--tam-sub` / `--tam-titulo` | 11 / 12,5 / 14 / 15 / 22 px | no máximo três níveis por tela |
| Responsivo | pontos de quebra | 480 · 600 · 800 · 960 · 1360 px | celular · cartões 2 por linha · formulário 2 colunas · gaveta de menu · painel fixo |

**Vidro com alternativa opaca.** O desfoque só existe para manter o contexto visível atrás de sobreposições, nunca
atrás de formulário, tabela ou texto longo. Fica opaco quando: o navegador não suporta `backdrop-filter`, o sistema
pede menos transparência (`prefers-reduced-transparency`) ou o usuário desliga o efeito nas Preferências
(`data-vidro="nao"`).

**Exceções justificadas de cor fixa:** código de barras do boleto (preto sobre branco, exigência de leitura) e área
de assinatura (fundo branco para a captura).

## 3. Casca e navegação híbrida (`components/Casca.tsx`, `navegacao.ts`)

| Peça | Comportamento |
|---|---|
| **Trilho** (80 px) | Início + as 15 áreas por seção (pessoal, Operação, Gestão, Base), ícone e nome curto; a área da tela atual tem marca olive à esquerda |
| **Painel contextual** (248 px) | nome e resumo da área, "Visão geral da área", filtro dentro da área e os submódulos com suas telas — um clique até qualquer tela, sem submenu em cascata; no Início mostra favoritos e recentes |
| **Barra superior** | trilha "você está em" (cortada com reticências), favoritar a tela, busca universal, atalhos (favoritos e recentes), coligada/filial, avisos e perfil |
| **Perfil** | nome, e-mail, papel; Preferências de aparência; Sair (pede confirmação se houver alteração não salva) |
| **Computador ≥ 1360 px** | trilho + painel fixos (ou painel recolhido, se o usuário preferir) |
| **Notebook e tablet 960–1359 px** | trilho fixo; o painel abre por cima ao escolher uma área e fecha ao navegar, com Esc ou clicando fora |
| **Celular < 960 px** | trilho e painel juntos numa gaveta aberta pelo botão de menu; coligada/filial dentro da gaveta |

Tudo é filtrado pela permissão: trilho, painel, busca, atalhos e visão geral só mostram telas cujo recurso o perfil
pode consultar; área sem tela permitida não aparece. Endereços e links antigos continuam iguais (as 437 rotas).

**Busca universal (Ctrl+K ou "/").** Telas por nome, submódulo e área (sem acento, em qualquer ordem) e, a partir de
3 letras, registros: clientes e fornecedores (nome, fantasia, CNPJ), produtos (código, descrição, GTIN) e pedidos e
notas (número, parceiro, chave) — só das fontes que o perfil pode consultar; o backend aplica de novo a permissão e o
escopo por registro.

## 4. Componentes

| Componente | Onde | O que resolve |
|---|---|---|
| `Casca` | `components/Casca.tsx` | navegação híbrida, trilha, favoritar, busca, atalhos, perfil, avisos, "pular para o conteúdo", título da aba, linhas clicáveis acessíveis por teclado, rótulo automático para campo sem nome, proteção de links com alteração não salva |
| `BuscaRapida` | `components/BuscaRapida.tsx` | busca universal (telas + registros), teclado ↑ ↓ Enter Esc, favoritos e recentes quando vazia |
| `Atalhos` / `MenuPerfil` / `Notificacoes` | `components/` | menus do topo: Esc e clique fora fecham, `aria-expanded` |
| `Preferencias` | `components/Preferencias.tsx` + `aparencia.ts` | densidade, tamanho do texto, painel fixo ou recolhido, vidro ou opaco, animações — por usuário, neste navegador |
| `Modal` | `components/Modal.tsx` | `role="dialog"` + `aria-modal`, título ligado, foco no primeiro campo, foco preso, Esc fecha só o de cima, foco devolvido; **gaveta** lateral (`gaveta`); **proteção** contra fechar sem querer com algo digitado (`protegido`, padrão sim) |
| `Dialogo` (`confirmar`, `pedirTexto`, `avisar`) | `components/Dialogo.tsx` | confirmação e motivo acessíveis no lugar de `confirm`/`prompt`/`alert`; botão vermelho quando a ação é destrutiva |
| `LinhaEtapas` (stepper) e `ProximaAcao` | `components/Fluxo.tsx` | etapas feitas/atual/futuras (nenhuma ativa se cancelado), o que fazer agora, o que impede de avançar e os botões do passo |
| `LinhaDoTempo` (timeline) | `components/LinhaDoTempo.tsx` | eventos do documento com marcador na cor semântica do evento |
| `Cadastro` | `components/Cadastro.tsx` | CRUD genérico: busca com espera (também por `?q=` no endereço), contagem, esqueleto, vazio orientativo, ajuda do campo, **grupos de campos** (`grupo`), exclusão confirmada; `aoMudar` completa campos quando outro muda (síncrono ou por consulta), `validar` confere antes de enviar com mensagem explicada, `aviso` orienta sobre a lista |
| `buscarCep` / `enderecoDoCep` | `cep.ts` | CEP traz logradouro, bairro, cidade, UF e código IBGE (ViaCEP, serviço público; só o CEP sai do navegador; sem resposta, a pessoa digita) — filiais, clientes e fornecedores, endereços do cliente |
| `useUfDaEmpresa` | `empresa.ts` | UF sugerida = a da filial em uso (antes SP fixo) em clientes e fornecedores, filiais, simulador tributário e frete |
| `MenuAcoes` | `components/MenuAcoes.tsx` | ações secundárias num menu, para o topo da tela mostrar só a principal |
| `Carregando` (loader) | `components/Casca.tsx` | esqueleto de carregamento |
| `rotuloCodigo` | `rotulos.ts` | código de situação em texto legível (`EM_COTACAO` → "Em cotação"); classe do selo e filtros continuam no código |
| `useTelaPai` | `components/Casca.tsx` | tela de detalhe fora do menu (ex.: `/movimentos/12`) diz a qual lista pertence |
| `useProtecao` | `protecao.ts` | tela com alteração não salva pede confirmação ao trocar de tela, sair ou fechar/recarregar a aba |
| Indicador global de carregamento | `api.ts` + CSS | barra fina no topo enquanto há consulta; "nenhum registro" vira "carregando…" — vale para todas as telas |
| Kanban | `styles.css` (`.kanban`, `.kanban-coluna`, `.kanban-cartao`, `.prioridade`) | oportunidades, chamados e ordens de serviço com as cores da paleta |
| Classes base | `styles.css` | `.topo`, `.filtros`, `.form` + `.spanN`, `.grupo-form`, `.secao-form`, `details.secao`, `.barra-salvar`, `.tabela` (coluna `td.acoes` presa à direita), `.botoes`, `.card`, `.cards`, `.kpi`, `.status`, `.abas`, `.chips`, `.resumo-documento`, `.proxima-acao`, `.etapas`, `.erro/.ok/.aviso/.info`, `.esqueleto`, `.vazio`, `.bento` |

Botões: `primario` (ação principal), padrão (secundária), `perigo` (destrutiva), `pequeno` (em linha de tabela),
`link` (ação em texto).

## 5. Padrões de interação

| Situação | Padrão |
|---|---|
| Consulta (lista) | título + uma ação primária; filtros principais à vista com rótulo; contagem; esqueleto/barra de carregamento; vazio que diz o que fazer; linha clicável abre o detalhe (Tab + Enter) |
| Dado que já se sabe | a tela preenche o que vem de outro cadastro (filial ← coligada: CNPJ/raiz, razão social, regime; subconta ← conta superior: grupo, natureza, DRE; endereço ← CEP) e continua editável; regra que exige igualdade é conferida antes de enviar com mensagem que mostra os dois valores |
| Criação e edição | formulário em seções com título (`.grupo-form`/`.secao-form`), avançado recolhido (`details.secao`), `*` = obrigatório, validação no próprio campo depois que a pessoa mexe ("Preencha este campo corretamente."), Salvar fixo em formulário longo |
| Detalhe com fluxo / aprovação | resumo do documento → etapas → próxima ação (o que fazer, o que impede, botões do passo) → dados → histórico |
| Operação irreversível | `confirmar(...)` com botão vermelho; motivo por `pedirTexto` ou formulário com campo próprio (data com seletor, não texto "AAAA-MM-DD") |
| Perda de dados | janela com algo digitado pede confirmação ao fechar por Esc/×/fora; tela com alteração não salva pede confirmação ao trocar de tela, sair ou fechar a aba |
| Erro | mensagem do backend na tela (`.erro`, `role="alert"`), sem perder o que foi digitado; tela que falha ao abrir mostra o erro e "Recarregar" sem derrubar o menu |
| Importação/exportação | botão "Baixar" pela função `baixar` (mesmo arquivo do backend); importação com pré-visualização onde a tela já tinha |
| Kanban | arrastar só entre colunas permitidas (destino destacado em verde da paleta); mesma informação na lista |

## 6. Acessibilidade (WCAG 2.2 AA)

- Contraste dos tokens conferido (texto ≥ 4,5:1; contorno de campo ≥ 3:1).
- Foco visível em tudo (`:focus-visible`, 2 px olive escuro); "Pular para o conteúdo".
- Teclado: Ctrl+K e "/" para buscar; Esc fecha o que está por cima; linhas e cartões clicáveis focáveis com Enter.
- Diálogos: foco preso, título ligado, foco devolvido; gaveta igual.
- Todo campo com nome acessível: `<label>` na tela; onde a tela deixou um campo solto, a casca dá um rótulo do contexto
  (cabeçalho da coluna, primeira opção do filtro, tipo do campo) — rede de segurança listada na matriz para revisão.
- Movimento reduzido e transparência reduzida respeitados (sistema ou Preferências); texto grande nas Preferências.
- Um único `h1` por tela (conferido nas 430 rotas internas).

## 7. Desempenho

| Medida | Antes | Depois |
|---|---|---|
| JavaScript no primeiro acesso | um arquivo de 2,66 MB (549 KB gzip) com as 428 telas | casca + tela aberta (≈ 250 KB, 81 KB gzip); cada arquivo de página num pedaço próprio |
| Troca de tela | desmontava a casca e chamava `/auth/me` de novo a cada clique | casca montada uma vez; só a tela troca (mediana de 1,4 s até a tela pronta, 90% abaixo de 2 s, medidos nas 430 rotas com o servidor de desenvolvimento) |
| Cadastros de referência | buscados de novo por toda tela | um pedido por vez para o mesmo endereço e cache de 30 s, apagado a qualquer gravação |
| Busca em listas e na busca universal | um pedido por tecla | um pedido 250–300 ms depois de parar de digitar |

Virtualização de tabelas não foi necessária: as listagens do backend já vêm limitadas (padrão 1.000 linhas), e a
varredura não encontrou tela lenta por volume de linhas.

## 8. Como migrar ou criar uma tela

1. Tarefa principal no `.topo`: um título e um botão primário; ações secundárias em `MenuAcoes`.
2. Filtros com `<label>`; o principal à vista, o resto em "mais filtros".
3. Formulário longo em seções com título; avançado em `details.secao`; nunca esconder obrigatório em aba.
4. Documento com fluxo: `LinhaEtapas` + `ProximaAcao` com o texto do passo e os bloqueios explicados.
5. Nenhum campo removido: reorganizar, nunca apagar — conferir com o inventário antes × depois (campos, botões,
   chamadas de API, mensagens).
6. Diálogos só por `Dialogo`/`Modal`; status por `rotuloCodigo`; cor só por token.
7. Rodar a varredura de rotas (erros, API, rótulos, rolagem no celular) e a checagem de tipos.
