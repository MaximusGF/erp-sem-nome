import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    headers: { 'Service-Worker-Allowed': '/engenharia/visitas/' }, // claude-2 — V10 B2 (AUT-033)
    proxy: { '/api': 'http://localhost:8000' },
  },
  // claude-2 — ponto facial: além do ERP (index.html), a página do tablet de ponto (tablet.html), instalável no
  // iPhone/iPad e no computador como o app "IJP Ponto"
  build: { rollupOptions: { input: { main: 'index.html', tablet: 'tablet.html' } } },
})
