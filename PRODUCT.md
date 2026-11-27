# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Equipes do Grupo IJP (grupo de móveis e design de alto padrão, sede em Manaus; empresa no ERP: Smart Design Ltda), todas
confirmadas pelo usuário em 27/11/2026:
- **Escritório no computador:** financeiro, fiscal, compras, estoque e RH, em monitor de mesa, muitas horas por dia;
  trabalho denso de cadastro, conferência, aprovação e conciliação.
- **Showroom e vendas:** vendedores e arquitetos atendendo clientes de alto padrão, às vezes mostrando a tela ao cliente.
- **Tablet e celular:** ponto facial no tablet do RH, visitas de obra e aprovações pelo celular.
- **Diretoria:** painéis e gráficos para acompanhar números e decidir.

## Product Purpose

ERP próprio do grupo (inspirado nos fluxos do TOTVS RM), substituindo planilhas e sistemas avulsos: cadastros, vendas e
formalização do projeto do cliente (One Stop Shop: um projeto, várias marcas), compras, estoque e WMS, financeiro e
tesouraria, fiscal (NF-e/NFC-e, apuração), contábil, RH e ponto, engenharia de obra, portais de cliente e fornecedor,
BI. Sucesso: a equipe faz o trabalho do dia sem planilha paralela, com o número certo e a trilha de auditoria.

## Positioning

Sistema sob medida do próprio grupo: os fluxos seguem a operação real de móveis e design de luxo (marcas, showroom,
dossiê do projeto, montagem e assistência), não um ERP genérico adaptado.

## Operating Context

- Uso o dia inteiro em desktop; parte das telas é mostrada a clientes no showroom.
- Tablet fixo para o ponto facial; celular em obra e para aprovações.
- Várias empresas do grupo no mesmo sistema; desde 27/11/2026 cada empresa vê e mexe só nos próprios dados
  (cadastros antigos "do grupo", distribuídos pelo administrador).
- Implantado no Railway (backend FastAPI + PostgreSQL; frontend React servido por nginx).

## Capabilities and Constraints

- Frontend React 18 + Vite + TypeScript, CSS próprio em `frontend/src/styles.css` (sem biblioteca de UI nem de
  gráficos); cerca de 400 telas carregadas sob demanda.
- Preferências por usuário já existentes (`frontend/src/aparencia.ts`): densidade, vidro (transparência e desfoque),
  movimento reduzido, texto grande, painel do menu.
- Nenhuma mudança visual pode remover campo, botão, funcionalidade, chamada de API, regra de negócio, permissão ou
  cálculo (regra do redesign desde 03/11/2026); toda tela mexida passa por inventário antes × depois e `tsc --noEmit`.
- Mudanças visuais ficam na branch `redesign` até o usuário aprovar.

## Brand Commitments

- Identidade do Grupo IJP obrigatória: cor IJP Olive, fundo off-white, tom "luxo silencioso", logotipo oficial
  (`frontend/public/marca`).
- Decisão do usuário (27/11/2026): **misturar** a marca IJP com a linguagem neutra e inovadora da Apple — combinar as
  cores da Apple com os tons do grupo, num visual "liquid glass" (vidro translúcido, profundidade) e gráficos no estilo
  Apple, em todo o sistema.
- Modo claro e escuro, seguindo a preferência do aparelho, com troca pelo usuário.

## Evidence on Hand

- Sistema de design anterior documentado em `docs/design-system.md` (luxo silencioso) e matriz de rotas em
  `docs/matriz-rotas.md`.
- Dados reais só em produção; telas de demonstração usam a carga `SEED_DEMO`. Não inventar números, clientes ou marcas.

## Product Principles

1. O número certo primeiro: legibilidade de valores, situações e prazos vence qualquer efeito.
2. Achar antes de ler: caminho curto até cada tela (menu por área, busca, favoritos).
3. Uma ação principal por tela; ação perigosa pede confirmação.
4. A mesma tela serve ao escritório, ao showroom e ao celular.
5. Nada da operação some numa mudança de visual.

## Accessibility & Inclusion

WCAG 2.2 AA já adotado: contraste conferido (inclusive sobre vidro), foco visível, teclado em tudo, rótulo em todo campo,
redução de movimento e de transparência respeitadas (preferência do usuário e do sistema).
