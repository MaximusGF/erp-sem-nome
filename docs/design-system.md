# Design System do ERP — Grupo IJP

Fonte de verdade do visual e da navegação do frontend (`frontend/src`). Branch `redesign`; nada aqui muda regra de
negócio, campo obrigatório, permissão, cálculo, contrato de API ou persistência.

## 1. Princípios

1. **Luxo silencioso** (identidade visual do Grupo IJP): pouco ruído, muito respiro, uma cor (IJP Olive) usada em
   detalhe. Sem gradiente; sombra só em sobreposições.
2. **Achar antes de ler.** Toda tela tem um caminho curto: busca (Ctrl+K), área, favorito ou recente.
3. **Uma ação principal por tela.** Ela é o botão primário (olive). As outras ações são secundárias, e as perigosas
   aparecem em vermelho terroso.
4. **Divulgação progressiva.** O menu mostra áreas; submódulos e telas aparecem ao abrir a área. O formulário mostra
   primeiro o essencial; o avançado fica em abas ou etapas.
5. **Acessível por padrão** (WCAG 2.2 AA): contraste conferido, foco visível, teclado em tudo, diálogos com foco preso.
6. **Rápido de verdade.** Cada arquivo de página é baixado só quando a tela abre; a casca não recarrega entre telas;
   cadastros de referência ficam em cache curto.

## 2. Tokens (`frontend/src/styles.css`, `:root`)

| Grupo | Token | Valor | Uso |
|---|---|---|---|
| Marca | `--olive` | `#7C7562` | botão primário, ícones, números de KPI (4,6:1 em branco) |
| | `--olive-texto` | `#6D6754` | links e títulos de tabela sobre Off-white (5,3:1) |
| | `--olive-escuro` | `#5F5948` | hover do primário, cor de foco |
| | `--olive-50` / `--olive-100` | `#F4F2ED` / `#ECE8DF` | hover e seleção |
| Neutros | `--grafite` (`--text`) | `#1A1A1A` | texto |
| | `--off-white` (`--bg`) | `#FAF8F4` | fundo da página |
| | `--areia` (`--border`) | `#E8E3D8` | linhas decorativas |
| | `--muted` | `#6B6556` | texto secundário (5,8:1) |
| | `--borda-campo` | `#948E7D` | contorno de campo (≥ 3:1, critério 1.4.11) |
| Semânticas | `--danger` / `--success` / `--warning` / `--info` | `#9A3B2E` / `#3E5E36` / `#7A5A12` / `#3D5664` | sempre com texto; fundo e borda claros (`-bg`, `-borda`) |
| Forma | `--radius-sm` / `--radius` / `--radius-lg` | 6 / 10 / 14 px | campos e botões / cartões / modais |
| Espaço | `--esp-1` … `--esp-8` | 4, 8, 12, 16, 20, 24, 32 px | escala de 4 px |
| Elevação | `--sombra-sobreposicao` | sombra suave | só modal, busca rápida, avisos e gaveta |
| Vidro | `--vidro`, `--vidro-forte`, `--desfoque` | Off-white/branco translúcido + `blur(14px)` | **só** barra superior fixa, busca rápida e avisos |
| Tipografia | `--fonte` | Avenir Next → Montserrat → Segoe UI | caixa alta espaçada nos rótulos (assinatura da marca) |
| | `--tam-micro` / `--tam-pequeno` / `--tam-base` / `--tam-sub` / `--tam-titulo` | 11 / 12,5 / 14 / 15 / 22 px | no máximo três níveis por tela |

**Vidro funcional:** o desfoque existe para manter o contexto visível atrás de sobreposições, nunca em tabela,
formulário ou texto longo. Com `prefers-reduced-transparency` ou sem suporte a `backdrop-filter`, as superfícies
ficam sólidas.

**Movimento:** transições de 160 ms; com `prefers-reduced-motion`, nenhuma.

## 3. Componentes

| Componente | Onde | O que resolve |
|---|---|---|
| `Casca` | `components/Casca.tsx` | menu lateral por áreas e submódulos, trilha "você está em", favoritar a tela, busca, coligada/filial, avisos, gaveta no celular, link "pular para o conteúdo", título da aba, linhas clicáveis acessíveis por teclado |
| `BuscaRapida` | `components/BuscaRapida.tsx` | Ctrl+K ou "/": acha qualquer tela pelo nome, submódulo ou área, sem acento; mostra favoritos e recentes |
| `Area` (página) | `pages/Area.tsx` | visão geral da área em bento: submódulos com suas telas, recentes da área, favoritar |
| `Dashboard` (Início) | `pages/Dashboard.tsx` | saudação, os mesmos indicadores de antes, favoritos, recentes e atalhos das áreas |
| `Modal` | `components/Modal.tsx` | `role="dialog"` + `aria-modal`, título ligado, foco no primeiro campo, foco preso (Tab), Esc fecha só o de cima, foco devolvido, botão Fechar |
| `Cadastro` | `components/Cadastro.tsx` | CRUD genérico: busca com espera de 300 ms, contagem, esqueleto ao carregar, vazio orientativo, ajuda do campo visível, exclusão confirmada no próprio modal |
| `Icone` | `components/Icone.tsx` | ícones de traço fino (1,5) na cor do contexto — o único tipo de ícone que a marca admite |
| `LinhaEtapas` e `ProximaAcao` | `components/Fluxo.tsx` | documento com fluxo: etapas feitas/atual/futuras (nenhuma ativa se cancelado), o que fazer agora, o que impede de avançar e os botões do passo — usados na Formalização e em pedidos e notas |
| `MenuAcoes` | `components/MenuAcoes.tsx` | ações secundárias num menu (Esc e clique fora fecham), para o topo da tela mostrar só a principal |
| `rotuloCodigo` | `rotulos.ts` | código de situação da API em texto legível (`EM_COTACAO` → "Em cotação", `NFE_AUTORIZADA` → "NF-e autorizada"); a classe do selo e os filtros continuam no código |
| `useTelaPai` | `components/Casca.tsx` | tela de detalhe fora do menu (ex.: `/movimentos/12`) diz a qual lista pertence: trilha e menu lateral apontam para ela |
| Formulário longo | `styles.css` | `.grupo-form` (título de grupo dentro do `.form`), `details.secao` (bloco recolhido, aberto quando já tem valor), `.barra-salvar` (Salvar acompanha a rolagem quando há o que salvar) |
| Classes base | `styles.css` | `.topo`, `.filtros`, `.form` + `.spanN`, `.tabela`, `.botoes`, `.card`, `.cards` (bento automático a partir de 5 KPIs), `.kpi`, `.status`, `.abas`, `.erro/.ok/.aviso/.info`, `.esqueleto`, `.bento` |

Botões: `primario` (ação principal), padrão (secundária), `perigo` (destrutiva), `pequeno` (em linha de tabela).

## 4. Arquitetura de navegação (`frontend/src/navegacao.ts`)

As 426 telas do menu antigo (35 grupos soltos) estão em **15 áreas, organizadas em seções**, cada uma com
submódulos. Um script compara as listas: nenhuma rota, nome ou permissão foi removida.

| Seção | Área | Submódulos |
|---|---|---|
| — | Meu espaço | Tarefas e aprovações · Autoatendimento · Empresa e conta |
| Operação | Comercial e vendas | Comercial IJP · Funil e carteira · Preço e margem · Pedido, faturamento e entrega · Pós-venda e comissões · Portais e e-commerce |
| | Serviços e contratos | Atendimento · Ordens de serviço · Contratos · Jurídico |
| | Compras | Requisição e cotação · Pedido e recebimento · Fornecedores e resultados |
| | Estoque e logística | Consultas · Movimentação · Armazém (WMS) · Inventário e reposição · Logística e transporte |
| | Produção e qualidade | Engenharia e planejamento · Chão de fábrica e custos · Qualidade · Manutenção e facilities |
| | Projetos e obras | Planejamento · Execução e custos · Entrega e encerramento |
| Gestão | Financeiro | Contas a pagar e receber · Caixa e bancos · Cobrança · Tesouraria · Parâmetros financeiros |
| | Contabilidade e controladoria | Lançamentos e fechamento · Relatórios contábeis · Plano de contas e integração · Controladoria · Patrimônio |
| | Fiscal | Documentos emitidos · Documentos recebidos · Apuração e obrigações · Conferência e auditoria · Regras e reforma tributária |
| | Pessoas | Colaboradores · Recrutamento e admissão · Jornada e ponto · Folha de pagamento · Desenvolvimento e saúde · Atendimento e auditoria |
| | Documentos e conformidade | Documentos · Privacidade (LGPD) · Fluxos de aprovação |
| | Análise e BI | Painéis e alertas · Análises · Relatórios e dados · Atlas do ERP |
| Base | Cadastros | Clientes e fornecedores · Produtos · Cadastros financeiros |
| | Administração do sistema | Empresa e estrutura · Parâmetros e regras · Usuários e acessos · Segurança · Integrações e importação · Administração técnica |

A permissão de cada tela continua sendo o recurso da tela: o menu, a busca e a visão geral só mostram o que o perfil
pode abrir. Uma área sem telas permitidas não aparece.

## 5. Desempenho

| Medida | Antes | Depois |
|---|---|---|
| JavaScript no primeiro acesso | um arquivo de 2,66 MB (549 KB gzip) com as 428 telas | casca + tela aberta; cada arquivo de página num pedaço próprio |
| Troca de tela | desmontava a casca e chamava `/auth/me` de novo a cada clique | casca montada uma vez; só a tela troca |
| Cadastros de referência (produtos, parceiros, contas, usuários, locais…) | buscados de novo por toda tela | um pedido por vez para o mesmo endereço e cache de 30 s, apagado a qualquer gravação |
| Busca no `Cadastro` | um pedido por tecla | um pedido 300 ms depois de parar de digitar |

## 6. Como migrar uma tela (fase por módulo)

1. Tarefa principal no `PageHeader` (`.topo`): um título e um botão primário.
2. Filtros principais à vista; o resto em "mais filtros".
3. Formulário longo: abas ou etapas na ordem do processo; o avançado só para quem tem permissão.
4. Nenhum campo removido: reorganizar, nunca apagar. Conferir com o inventário de campos antes e depois.
5. Trocar `confirm()`/`prompt()`/`alert()` por diálogo acessível.
6. Bloqueios e pendências explicados na tela, com o próximo passo.
