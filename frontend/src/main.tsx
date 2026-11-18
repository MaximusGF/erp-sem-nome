import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import './styles.css'
import { iniciarResponsivo } from './responsivo'

iniciarResponsivo()
import { iniciarOlhoSenha } from './olho_senha' // claude-2 — olhinho de mostrar a senha
iniciarOlhoSenha() // claude-2

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </React.StrictMode>,
)
