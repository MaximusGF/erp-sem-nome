// claude-2 — V10 pacote B2 (AUT-033): service worker SÓ da tela de visita/medição (/engenharia/visitas/).
// Guarda apenas o "casco" do aplicativo (index.html e arquivos com hash de /assets/), que são iguais para todos os
// usuários. NUNCA guarda chamadas à API nem qualquer resposta de /api/: os dados da visita vêm da rede (ou do
// instantâneo do próprio usuário no aparelho, fora deste cache) e as medidas ficam na fila local (offline_visitas.ts).
// Para publicar uma versão nova do casco, troque VERSAO: o activate apaga os caches das versões antigas.
const VERSAO = 'v1'
const PREFIXO = 'erp-visitas-shell-'
const CACHE = PREFIXO + VERSAO
const ESCOPO = '/engenharia/visitas/'

/** Arquivos de /assets/ citados no HTML do Vite. */
function extrairAssets(html) {
  const achados = new Set()
  const re = /(?:src|href)=["'](\/assets\/[^"']+)["']/g
  let m
  while ((m = re.exec(html)) !== null) achados.add(m[1])
  return [...achados]
}

/** 'casco' (navegação à tela da visita), 'asset' (/assets/) ou null (não mexer: API, outras rotas, outros métodos). */
function classificar(metodo, modo, url, origem) {
  if (metodo !== 'GET') return null
  if (url.origin !== origem) return null
  if (url.pathname.startsWith('/api/')) return null
  if (modo === 'navigate' && url.pathname.startsWith(ESCOPO)) return 'casco'
  if (url.pathname.startsWith('/assets/')) return 'asset'
  return null
}

/** Caches desta família que não são a versão atual. */
function cachesAntigos(nomes) {
  return nomes.filter(n => n.startsWith(PREFIXO) && n !== CACHE)
}

if (typeof module !== 'undefined') module.exports = { extrairAssets, classificar, cachesAntigos, CACHE, PREFIXO, ESCOPO }

if (typeof self !== 'undefined' && typeof self.addEventListener === 'function') {
  self.addEventListener('install', ev => {
    ev.waitUntil((async () => {
      const cache = await caches.open(CACHE)
      const res = await fetch('/index.html', { cache: 'reload' })
      if (!res.ok) throw new Error('index.html indisponível')
      const html = await res.clone().text()
      await cache.put('/index.html', res)
      await cache.addAll(extrairAssets(html))
      await self.skipWaiting()
    })())
  })

  self.addEventListener('activate', ev => {
    ev.waitUntil((async () => {
      for (const n of cachesAntigos(await caches.keys())) await caches.delete(n)
      await self.clients.claim()
    })())
  })

  self.addEventListener('fetch', ev => {
    const req = ev.request
    const tipo = classificar(req.method, req.mode, new URL(req.url), self.location.origin)
    if (!tipo) return
    if (tipo === 'casco') {
      // rede primeiro (traz o index.html novo); sem rede, o casco guardado
      ev.respondWith(fetch(req).then(async res => {
        if (res.ok && (res.headers.get('content-type') || '').includes('text/html')) {
          const cache = await caches.open(CACHE); await cache.put('/index.html', res.clone())
        }
        return res
      }).catch(async () => (await caches.match('/index.html')) || Response.error()))
      return
    }
    // arquivos com hash no nome nunca mudam: cache primeiro
    ev.respondWith((async () => {
      const guardado = await caches.match(req)
      if (guardado) return guardado
      const res = await fetch(req)
      if (res.ok) { const cache = await caches.open(CACHE); await cache.put(req, res.clone()) }
      return res
    })())
  })
}
