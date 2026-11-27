// claude-2 — campo de senha com o "olhinho" SEMPRE visível (tela de entrada, troca e criação de senha). Nos outros campos
// de senha do sistema o olho aparece quando o campo está com o foco (olho_senha.ts).
import { InputHTMLAttributes, useState } from 'react'

const Aberto = () => <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
  <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z" /><circle cx="12" cy="12" r="3" /></svg>
const Fechado = () => <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
  <path d="M9.9 5.2A10.4 10.4 0 0 1 12 5c6.4 0 10 7 10 7a17.6 17.6 0 0 1-3.2 4.1M6.6 6.6A17.4 17.4 0 0 0 2 12s3.6 7 10 7a9.7 9.7 0 0 0 5.4-1.6" />
  <path d="M9.9 9.9a3 3 0 0 0 4.2 4.2" /><path d="M3 3l18 18" /></svg>

export default function CampoSenha(props: Omit<InputHTMLAttributes<HTMLInputElement>, 'type'>) {
  const [ver, setVer] = useState(false)
  const rotulo = ver ? 'Esconder a senha' : 'Mostrar a senha'
  return <span className="campo-senha">
    <input {...props} type={ver ? 'text' : 'password'} />
    <button type="button" className="campo-senha-olho" title={rotulo} aria-label={rotulo} aria-pressed={ver}
      onMouseDown={e => e.preventDefault()} onClick={() => setVer(v => !v)}>{ver ? <Fechado /> : <Aberto />}</button>
  </span>
}
