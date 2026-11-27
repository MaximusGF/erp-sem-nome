// claude-2 — build só da tela do tablet de ponto, para o app Android (tablet-ponto/, Capacitor).
// npx vite build --config vite.config.tablet.ts  →  ../tablet-ponto/www
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  build: {
    outDir: '../tablet-ponto/www',
    emptyOutDir: true,
    rollupOptions: { input: 'tablet.html' },
  },
})
