// Ícones de linha fina (1.5) na cor do texto ao redor — a marca só admite ícone de traço em IJP Olive, sem preenchimento.
const TRACOS: Record<string, string> = {
  inicio: 'M3 10.5 12 3l9 7.5M5.5 9v11h13V9M9.5 20v-6h5v6',
  pessoa: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm-7 9a7 7 0 0 1 14 0',
  comercial: 'M3 7h18l-1.5 12.5a1 1 0 0 1-1 .9H5.5a1 1 0 0 1-1-.9L3 7Zm5 0V6a4 4 0 0 1 8 0v1',
  servicos: 'M14.5 6.5a4 4 0 0 0-5.3 5.3L4 17l3 3 5.2-5.2a4 4 0 0 0 5.3-5.3L15 12l-3-3 2.5-2.5Z',
  compras: 'M3 4h2l2.2 10.5a1 1 0 0 0 1 .8h9.3a1 1 0 0 0 1-.8L20 8H6.2M9 20a1 1 0 1 0 0-.01M17 20a1 1 0 1 0 0-.01',
  estoque: 'M12 3 3 7.5v9L12 21l9-4.5v-9L12 3Zm0 0v18M3 7.5l9 4.5 9-4.5',
  producao: 'M3 20V10l5 3V10l5 3V6l8 4v10H3Zm4-3h2m4 0h2',
  projetos: 'M4 20h16M6 20V9l6-5 6 5v11M10 20v-5h4v5',
  studio: 'M4 20l3.5-1L19 7.5 16.5 5 5 16.5 4 20Zm10.5-13 2.5 2.5M3 4h7M3 4v7',  // claude-2 — Studio de projetos (régua e lápis)
  financeiro: 'M3 7h18v10H3V7Zm9 7.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5ZM6 10v4m12-4v4',
  contabil: 'M5 3h11l3 3v15H5V3Zm4 6h6m-6 4h6m-6 4h4',
  fiscal: 'M7 3h10v18l-2.5-1.5L12 21l-2.5-1.5L7 21V3Zm3 5h4m-4 4h4',
  pessoas: 'M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Zm-6 9a6 6 0 0 1 12 0m1-9a3 3 0 1 0-1.5-5.6M17 14a5 5 0 0 1 4 6',
  documentos: 'M6 3h8l4 4v14H6V3Zm8 0v4h4M9 13l2 2 4-4',
  analise: 'M4 20V4m0 16h16M8 16v-4m4 4V8m4 8v-6',
  cadastros: 'M4 5h16v14H4V5Zm4 4h3m-3 4h8m-8 3h5M15 9h2',
  sistema: 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm7.4-3a7.4 7.4 0 0 0-.1-1.3l2-1.5-2-3.4-2.3.9a7.5 7.5 0 0 0-2.2-1.3L14.5 3h-5l-.3 2.4A7.5 7.5 0 0 0 7 6.7l-2.3-.9-2 3.4 2 1.5a7.4 7.4 0 0 0 0 2.6l-2 1.5 2 3.4 2.3-.9a7.5 7.5 0 0 0 2.2 1.3l.3 2.4h5l.3-2.4a7.5 7.5 0 0 0 2.2-1.3l2.3.9 2-3.4-2-1.5c.1-.4.1-.9.1-1.3Z',
  busca: 'M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14Zm5-2 4.5 4.5',
  estrela: 'm12 3.5 2.6 5.3 5.9.9-4.3 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.3-4.1 5.9-.9L12 3.5Z',
  sino: 'M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15L6 16Zm4 4a2 2 0 0 0 4 0',
  menu: 'M4 7h16M4 12h16M4 17h16',
  fechar: 'M6 6l12 12M18 6 6 18',
  seta: 'm9 6 6 6-6 6',
  recolher: 'M4 5h16v14H4V5Zm5 0v14m6-9-2 2 2 2',
  fixar: 'M4 5h16v14H4V5Zm5 0v14m4-9 2 2-2 2',
  sair: 'M15 4h4v16h-4M10 8l-4 4 4 4M6 12h10',
  relogio: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Zm0-13v4.5l3 2',
  tela: 'M4 5h16v11H4V5Zm5 15h6m-3-4v4',
  check: 'M5 12.5 10 17.5 19 7',
  anexo: 'M15.5 7.5 9 14a2 2 0 0 0 2.8 2.8l7-7a4 4 0 0 0-5.7-5.6l-7 7a6 6 0 0 0 8.5 8.4L20 14',
  info: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Zm0-10v5m0-8.5v.01',
  mais: 'M12 5v14M5 12h14',
  editar: 'M4 20h4L19 9l-4-4L4 16v4Zm9-13 4 4',
}

export default function Icone({ nome, tamanho = 18, cheio = false, titulo }: { nome: string; tamanho?: number; cheio?: boolean; titulo?: string }) {
  return (
    <svg width={tamanho} height={tamanho} viewBox="0 0 24 24" fill={cheio ? 'currentColor' : 'none'} stroke="currentColor" strokeWidth={1.5}
      strokeLinecap="round" strokeLinejoin="round" aria-hidden={titulo ? undefined : true} role={titulo ? 'img' : undefined}
      aria-label={titulo} focusable="false">
      <path d={TRACOS[nome] ?? TRACOS.tela} />
    </svg>
  )
}
