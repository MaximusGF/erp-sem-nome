// claude-2 — IJP Ponto (app instalável do tablet de ponto): o service worker só existe para o navegador oferecer
// "Instalar app" no computador. Escopo restrito à página do tablet (/tablet…); não guarda nada em cache: o ponto
// precisa do sistema no ar, e cada batida vai direto ao servidor.
self.addEventListener('install', () => self.skipWaiting())
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()))
self.addEventListener('fetch', () => { /* rede normal, sem cache */ })
