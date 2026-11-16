// claude-2 — V10 B2 (AUT-033). Rodar em frontend/:  node --test tests/
// (o projeto não tem vitest; usa o executor nativo do Node 22, sem biblioteca nova)
import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const store = new Map()
globalThis.localStorage = { getItem: k => store.get(k) ?? null, setItem: (k, v) => store.set(k, String(v)), removeItem: k => store.delete(k),
  get length() { return store.size }, key: i => [...store.keys()][i] }
const sinal = await import('../src/offline_sw.ts')

const mod = { exports: {} }
new Function('module', readFileSync(new URL('../public/sw-visitas.js', import.meta.url), 'utf8'))(mod)
const sw = mod.exports

test('indicador: sem sinal, sincronizando, sincronizado', () => {
  assert.equal(sinal.estadoSinal(false, 0), 'SEM_SINAL')
  assert.equal(sinal.estadoSinal(false, 3), 'SEM_SINAL')
  assert.equal(sinal.estadoSinal(true, 2), 'SINCRONIZANDO')
  assert.equal(sinal.estadoSinal(true, 0), 'SINCRONIZADO')
})

test('sw: nunca mexe na API, em escrita nem em outras origens ou rotas', () => {
  const u = p => new URL(p, 'https://erp.exemplo')
  assert.equal(sw.classificar('GET', 'cors', u('/api/engenharia/solicitacoes/1'), 'https://erp.exemplo'), null)
  assert.equal(sw.classificar('GET', 'navigate', u('/api/x'), 'https://erp.exemplo'), null)
  assert.equal(sw.classificar('POST', 'navigate', u('/engenharia/visitas/1'), 'https://erp.exemplo'), null)
  assert.equal(sw.classificar('GET', 'navigate', u('/engenharia/visitas/1'), 'https://outra.origem'), null)
  assert.equal(sw.classificar('GET', 'navigate', u('/financeiro/contas'), 'https://erp.exemplo'), null)
  assert.equal(sw.classificar('GET', 'navigate', u('/engenharia/visitas/1'), 'https://erp.exemplo'), 'casco')
  assert.equal(sw.classificar('GET', 'no-cors', u('/assets/index-abc.js'), 'https://erp.exemplo'), 'asset')
})

test('sw: acha os arquivos do index.html e apaga só caches antigos da própria família', () => {
  const html = '<script type="module" crossorigin src="/assets/index-A1.js"></script><link rel="stylesheet" href="/assets/index-B2.css"><link rel="icon" href="/marca/x.png">'
  assert.deepEqual(sw.extrairAssets(html), ['/assets/index-A1.js', '/assets/index-B2.css'])
  assert.deepEqual(sw.cachesAntigos([sw.CACHE, sw.PREFIXO + 'v0', 'outro-app-v1']), [sw.PREFIXO + 'v0'])
})

test('instantâneo: só vale para o mesmo login e some ao sair', () => {
  store.set('erp_token', 'aaaa.bbbb.assinatura-do-usuario-1')
  sinal.guardarInstantaneo('visita:7', { numero: 'V-7' })
  assert.deepEqual(sinal.lerInstantaneo('visita:7'), { numero: 'V-7' })
  store.set('erp_token', 'aaaa.bbbb.assinatura-do-usuario-2')
  assert.equal(sinal.lerInstantaneo('visita:7'), null) // outro usuário no mesmo aparelho
  assert.equal(store.has('erp_offline:visita:7'), false)
  store.set('erp_token', 'aaaa.bbbb.assinatura-do-usuario-1')
  sinal.guardarInstantaneo('me', { a: 1 })
  sinal.limparInstantaneos()
  assert.equal(sinal.lerInstantaneo('me'), null)
})

test('sw: sem rede é diferente de erro de negócio', () => {
  assert.equal(sinal.semRede(new TypeError('Failed to fetch')), true)
  assert.equal(sinal.semRede(new Error('Execução alterada')), false)
})
