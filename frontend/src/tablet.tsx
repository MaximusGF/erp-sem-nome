// claude-2 — app Android do tablet de ponto (Capacitor): abre direto na tela do tablet, sem o restante do ERP.
// O cadastro do rosto continua no sistema web (perfil do colaborador); o app só bate o ponto.
import React from 'react'
import ReactDOM from 'react-dom/client'
import './styles.css'
import { TotemPonto } from './pages/ponto_facial'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <TotemPonto />
  </React.StrictMode>,
)
