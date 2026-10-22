import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, setToken } from '../api'

export default function Login() {
  const navigate = useNavigate()
  const [etapa, setEtapa] = useState<'login' | 'trocar'>('login')
  const [email, setEmail] = useState('')
  const [senha, setSenha] = useState('')
  const [nova, setNova] = useState('')
  const [confirma, setConfirma] = useState('')
  const [erro, setErro] = useState('')
  const [enviando, setEnviando] = useState(false)

  const entrar = async (e: React.FormEvent) => {
    e.preventDefault()
    setEnviando(true)
    setErro('')
    try {
      const r = await api('/auth/login', { form: new URLSearchParams({ username: email, password: senha }) })
      setToken(r.access_token)
      if (r.trocar_senha) {
        setEtapa('trocar')  // o token atual só serve para trocar a senha
      } else {
        navigate('/')
      }
    } catch (e: any) {
      setErro(e.message)
    } finally {
      setEnviando(false)
    }
  }

  const trocar = async (e: React.FormEvent) => {
    e.preventDefault()
    if (nova !== confirma) {
      setErro('A confirmação não confere com a nova senha')
      return
    }
    setEnviando(true)
    setErro('')
    try {
      const r = await api('/auth/trocar-senha', { body: { senha_atual: senha, nova_senha: nova } })
      setToken(r.access_token)
      navigate('/')
    } catch (e: any) {
      setErro(e.message)
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="login">
      {etapa === 'login' ? (
        <form className="card" onSubmit={entrar}>
          <h1>ERP — Entrar</h1>
          {erro && <div className="erro">{erro}</div>}
          <input type="email" placeholder="E-mail" autoFocus required value={email} onChange={e => setEmail(e.target.value)} />
          <input type="password" placeholder="Senha" required value={senha} onChange={e => setSenha(e.target.value)} />
          <button className="primario" disabled={enviando}>{enviando ? 'Entrando…' : 'Entrar'}</button>
        </form>
      ) : (
        <form className="card" onSubmit={trocar}>
          <h1>Troca de senha obrigatória</h1>
          <p className="muted">Defina uma nova senha para continuar.</p>
          {erro && <div className="erro">{erro}</div>}
          <input type="password" placeholder="Nova senha" autoFocus required value={nova} onChange={e => setNova(e.target.value)} />
          <input type="password" placeholder="Confirmar nova senha" required value={confirma} onChange={e => setConfirma(e.target.value)} />
          <button className="primario" disabled={enviando}>{enviando ? 'Salvando…' : 'Salvar e entrar'}</button>
        </form>
      )}
    </div>
  )
}
