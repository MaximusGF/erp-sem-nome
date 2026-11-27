// claude-2 — IJP Ponto: abre direto na tela do tablet de ponto, sem o restante do ERP.
// Usado pelo app Android (Capacitor) e pela página /tablet.html, instalável no iPhone/iPad ("Adicionar à Tela de
// Início") e no computador ("Instalar app"). O cadastro do rosto continua no sistema web; aqui só se bate o ponto.
import React from 'react'
import ReactDOM from 'react-dom/client'
import './styles.css'
import './liquid-glass.css' // Liquid Glass (27/11): tokens e materiais por cima do design system
import { aplicarTemaInicial } from './aparencia'
aplicarTemaInicial() // o tablet acompanha o claro/escuro do aparelho
import { TotemPonto } from './pages/ponto_facial'

// o navegador do computador só oferece "Instalar app" com um service worker; no app Android ele não é usado
if (!(window as any).Capacitor?.isNativePlatform?.() && 'serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw-tablet.js', { scope: '/tablet' }).catch(() => undefined)
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <TotemPonto />
  </React.StrictMode>,
)
