// Desenha os diagramas do modelo de dados em SVG e gera o PDF (claude-2 — 07/12/2026).
// Depois de rodar `python tools/gerar_modelo_dados.py`, rode:  node tools/renderizar_modelo_dados.mjs
// Precisa do pacote playwright-core (npm i playwright-core numa pasta acima, ou NODE_PATH) e do Google Chrome.
// Variáveis: CHROME (caminho do executável), DOCS (pasta docs/modelo-dados).
import { chromium } from 'playwright-core'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const AQUI = path.dirname(fileURLToPath(import.meta.url))
const DOCS = process.env.DOCS || path.resolve(AQUI, '../../docs/modelo-dados')
const CHROME = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe'
const fontes = JSON.parse(fs.readFileSync(path.join(DOCS, 'diagramas', 'fontes.json'), 'utf8'))

const browser = await chromium.launch({ executablePath: CHROME, headless: true })
const page = await (await browser.newContext({ viewport: { width: 1600, height: 1000 } })).newPage()
page.setDefaultTimeout(600000)
await page.setContent('<html><body></body></html>')
await page.evaluate(async () => {
  const mermaid = (await import('https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs')).default
  mermaid.initialize({ startOnLoad: false, maxTextSize: 5000000, maxEdges: 20000, securityLevel: 'strict',
    theme: 'base', themeVariables: { primaryColor: '#f3efe6', primaryBorderColor: '#7d7a5c', primaryTextColor: '#2b2a26',
      lineColor: '#7d7a5c', tertiaryColor: '#fbf9f4', fontFamily: 'Segoe UI, Arial, sans-serif', fontSize: '14px' },
    er: { useMaxWidth: false }, flowchart: { useMaxWidth: false, htmlLabels: false } })
  window.__mermaid = mermaid
})
let n = 0
for (const [nome, codigo] of Object.entries(fontes)) {
  const svg = (await page.evaluate(async ([id, c]) => (await window.__mermaid.render(id, c)).svg, ['g' + (++n), codigo]))
    .replace(/<br>/g, '<br/>')  // SVG solto precisa ser XML válido
  fs.writeFileSync(path.join(DOCS, 'diagramas', `${nome}.svg`), svg)
  console.log(`svg ${nome} (${Math.round(svg.length / 1024)} KB)`)
}
const doc = await browser.newPage()
doc.setDefaultTimeout(900000)
await doc.goto(pathToFileURL(path.join(DOCS, 'documento.html')).href, { waitUntil: 'load' })
await doc.pdf({ path: path.join(DOCS, 'Modelo-de-dados-do-ERP.pdf'), format: 'A3', landscape: true, printBackground: true,
  displayHeaderFooter: true, headerTemplate: '<span></span>',
  footerTemplate: '<div style="font-size:8px;width:100%;text-align:center;color:#6f6a5c">Modelo de dados do ERP · página <span class="pageNumber"></span> de <span class="totalPages"></span></div>',
  margin: { top: '12mm', bottom: '14mm', left: '12mm', right: '12mm' } })
console.log('pdf ok')
await browser.close()
