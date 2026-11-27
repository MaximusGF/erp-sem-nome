# Design — ERP Grupo IJP · Liquid Glass

Sistema visual em vigor desde 27/11/2026 (branch `redesign`). Decisão do usuário: manter a marca IJP e misturar com a
linguagem neutra e inovadora da Apple — vidro translúcido com profundidade, gráficos no estilo Apple, claro e escuro.
Fonte da verdade do código: `frontend/src/liquid-glass.css` (carregado depois de `frontend/src/styles.css`, que segue
valendo para a estrutura e as classes de todas as telas). Produto e usuários: `PRODUCT.md`.

## Princípios

1. **Vidro só onde há camada.** Menu de áreas, painel, barra superior, cartões, janelas, gavetas, menus suspensos e
   busca rápida são vidro. Tabela, formulário e coluna de ações ficam sobre superfície sólida: o dado denso vem
   primeiro, e nunca há vidro claro sobre vidro claro.
2. **Espessura conforme o tamanho.** O material fino vai nas barras, o regular no menu e nos cartões, e o espesso nas
   janelas e menus suspensos. Toda superfície de vidro tem uma borda de luz no alto (`--luz`) e uma sombra com
   deslocamento e desfoque.
3. **O vidro numa camada atrás.** Ele é desenhado no `::before` da superfície. Assim, janela ou gaveta aberta de dentro
   de um cartão, do menu ou da barra continua ocupando a tela inteira. Nunca ponha `backdrop-filter`, `filter` nem
   `transform` permanente na própria superfície que contém conteúdo.
4. **Marca e Apple, cada uma com seu papel.** O IJP Olive é a marca e a ação principal (botão primário, números do
   início, seleção de opção). O azul da Apple é foco, seleção de linha e informação. As cores semânticas são as da
   Apple escurecidas até passar AA.
4b. **Superfície que rola por dentro** (menu de áreas, painel da área, gaveta) não usa o `::before` com `inset: 0`,
   que rolaria junto com o conteúdo e deixaria a parte de baixo sem vidro. Menu e painel levam o vidro na própria
   superfície, porque não abrem nada por dentro. A gaveta leva uma camada `position: fixed` parada atrás dela, porque
   abre janela de dentro. Conferir sempre com uma captura rolada até o fim.
5. **Seleção é preenchimento.** Item ativo do menu é uma "pílula" de vidro mais clara. Nunca barra num lado só da
   caixa.
6. **Rótulos em frase, nunca em CAIXA ALTA espaçada,** e nenhum rótulo acima do título. A data do início fica abaixo
   da saudação.
7. **O que o usuário pede, vale.** Menos transparência, vidro desligado ou mais contraste deixam as superfícies
   sólidas. Movimento reduzido desliga as animações. O tema é automático (segue o aparelho), claro ou escuro.

## Tokens principais

| Papel | Claro | Escuro |
|---|---|---|
| Fundo (`--bg`) + luz ambiente (`--ambiente`) | `#F4F3EF` com reflexos olive, azul Apple e areia | `#121210` com os mesmos reflexos, mais fracos |
| Superfície sólida (`--surface` / `--surface-2`) | `#FFFFFF` / `#F1EFEA` | `#1C1B19` / `#24231F` |
| Texto / secundário | `#1C1B19` / `#66625A` | `#F2F0EB` / `#ABA697` |
| Marca, ação principal (`--primary`) | IJP Olive `#7C7562`, texto branco | `#B3AA90`, texto `#16150F` |
| Foco e seleção (`--foco`) | azul Apple `#0A84FF` | `#4DA3FF` |
| Perigo / sucesso / atenção / informação | `#C4232B` / `#1F7A36` / `#9A5B00` / `#0063C2` | `#FF6B61` / `#4CD471` / `#FFB340` / `#5AB0FF` |
| Vidro fino / regular / cartão / espesso | branco quente a 62 / 70 / 62 / 84 % | grafite a 58 / 64 / 55 / 80 % |
| Desfoque | 20 / 28 / 40 px, saturação 160–180 % | idem |
| Raios | controles 10, cartões 14, janelas 22, pílulas 999 | idem |
| Gráficos (`--bi-serie-1…5`) | ouro-oliva `#8A7418`, azul `#0071E3`, laranja `#D0501F`, verde `#2E8B57`, roxo `#8E44AD` | versões claras de cada uma |

Tipografia: a fonte do sistema (San Francisco no Apple, Segoe UI Variable no Windows) para texto e números
tabulares. Nos títulos, SF Pro Display ou Avenir Next, peso 650, espaçamento entre letras de −0,022 em.

## Componentes

- **Botões:** o secundário é vidro com borda de luz; o primário é olive com brilho no alto. Ao pressionar, `scale(.97)`
  (resposta no toque, como na Apple). Botões "fantasma" (itens de menu, fechar, avisos, favoritar) não têm fundo nem
  sombra.
- **Campos:** fundo quase opaco e contorno ≥ 3:1. No foco, anel azul Apple de 4 px.
- **Tabelas:** sólidas, com zebra suave e linha em foco tingida de azul. O cabeçalho usa texto em frase, sem caixa alta.
- **Janelas:** "materializam" ao abrir (opacidade, escala .975 e desfoque de 6 px → 0, em 260 ms, saída exponencial).
  A gaveta entra e sai pela direita. O rodapé fixo é do mesmo vidro da janela.
- **Gráficos** (`pages/bi.tsx`):
  - colunas com topo arredondado e degradê vertical da própria cor;
  - linhas em curva suave, com área esmaecendo até a base;
  - grade fina tracejada;
  - ao passar o mouse, as outras barras esmaecem;
  - medidor em anel de 16 px;
  - ranking em cápsulas.

## Proibido

Degradê em texto; barra num lado só de caixa; rótulo acima do título; caixa alta espaçada como rótulo; vidro sobre
vidro claro; cor clara fixa (`#fff`, `#FCFBF8`) em regra nova, porque quebra o tema escuro (use os tokens).
