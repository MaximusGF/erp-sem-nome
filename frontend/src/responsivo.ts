/**
 * Celular: cada tabela vira uma lista de cartões ("rótulo: valor"), sem arrastar a tela para o lado.
 *
 * As ~960 tabelas das telas são HTML comum. Em vez de mudar tela por tela, este observador copia o texto do
 * cabeçalho de cada coluna para `data-label` das células e marca a tabela com a classe `empilhavel`; o CSS
 * (styles.css, bloco "celular: tabelas em cartões") usa isso só em telas estreitas. No computador nada muda.
 * Tabela que precisa continuar em grade (matriz, calendário) recebe a classe `nao-empilhar`.
 */

function rotulosDoCabecalho(tabela: HTMLTableElement): string[] | null {
  const linha = tabela.tHead?.rows[tabela.tHead.rows.length - 1]
  if (!linha) return null
  const rotulos: string[] = []
  for (const th of Array.from(linha.cells)) {
    const texto = (th.textContent || '').replace(/\s+/g, ' ').trim()
    for (let i = 0; i < (th.colSpan || 1); i++) rotulos.push(texto)
  }
  return rotulos
}

function rotular(tabela: HTMLTableElement): void {
  if (tabela.classList.contains('nao-empilhar')) return
  const rotulos = rotulosDoCabecalho(tabela)
  if (!rotulos) {  // sem linha de títulos: o CSS quebra cada linha em vez de rolar
    if (!tabela.classList.contains('sem-cabecalho')) tabela.classList.add('sem-cabecalho')
    return
  }
  if (rotulos.length < 2) return
  tabela.classList.add('empilhavel')
  for (const corpo of Array.from(tabela.tBodies).concat(tabela.tFoot ? [tabela.tFoot as HTMLTableSectionElement] : [])) {
    for (const tr of Array.from(corpo.rows)) {
      let coluna = 0
      for (const td of Array.from(tr.cells)) {
        const span = td.colSpan || 1
        // célula que ocupa várias colunas (linha de "nenhum registro", subtotal) fica sem rótulo, em largura total
        const rotulo = span > 1 ? '' : rotulos[coluna] || ''
        if (td.getAttribute('data-label') !== rotulo) td.setAttribute('data-label', rotulo)
        coluna += span
      }
    }
  }
}

let agendado = false

function rotularTudo(): void {
  agendado = false
  document.querySelectorAll('table').forEach(t => rotular(t as HTMLTableElement))
}

function agendar(): void {
  if (agendado) return
  agendado = true
  requestAnimationFrame(rotularTudo)
}

export function iniciarResponsivo(): void {
  if (typeof window === 'undefined' || typeof MutationObserver === 'undefined') return
  new MutationObserver(agendar).observe(document.body, { childList: true, subtree: true, characterData: true })
  agendar()
}
