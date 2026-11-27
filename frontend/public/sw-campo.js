// claude-2 — V10-SER-03: service worker apenas da tela de campo (/servicos/campo).
// Guarda a página aberta para o técnico reabrir sem rede; chamadas à API nunca passam por aqui (vão direto à rede,
// e quem cuida da falta de rede é a fila local de ações em IndexedDB).
const CACHE = 'erp-campo-v1'

self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open(CACHE)) })
self.addEventListener('activate', e => { e.waitUntil(clients.claim()) })
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url)
  if (e.request.method !== 'GET' || url.pathname.startsWith('/api')) return
  e.respondWith(fetch(e.request).then(r => {
    const copia = r.clone()
    caches.open(CACHE).then(c => c.put(e.request, copia)).catch(() => undefined)
    return r
  }).catch(() => caches.match(e.request).then(r => r || caches.match('/servicos/campo'))))
})
