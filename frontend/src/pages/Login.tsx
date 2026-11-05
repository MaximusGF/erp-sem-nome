import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, setToken } from '../api'
import { BotoesSso, MeuMfa } from './seguranca_identidades' // claude-1: SSO e MFA

export default function Login() {
  const navigate = useNavigate()
  const [etapa, setEtapa] = useState<'login' | 'trocar' | 'mfa'>('login')
  const [codigoMfa, setCodigoMfa] = useState('')
  const [pedirMfa, setPedirMfa] = useState(false)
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
      const campos: Record<string, string> = { username: email, password: senha }
      if (codigoMfa) campos.codigo_mfa = codigoMfa
      const r = await api('/auth/login', { form: new URLSearchParams(campos) })
      setToken(r.access_token)
      if (r.trocar_senha) {
        setEtapa('trocar')  // o token atual só serve para trocar a senha
      } else if (r.mfa_pendente) {
        setEtapa('mfa')  // a política exige MFA: o token só serve para cadastrá-lo
      } else {
        navigate('/')
      }
    } catch (e: any) {
      setErro(e.message)
      if (String(e.message).includes('MFA')) setPedirMfa(true)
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
      if (r.mfa_pendente) setEtapa('mfa')
      else navigate('/')
    } catch (e: any) {
      setErro(e.message)
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="login">
      <img className="logo-login" src="/marca/logo-ijp-olive.png" alt="Grupo IJP" width={190} height={93} />
      {etapa === 'login' ? (
        <form className="card" onSubmit={entrar}>
          <h1>Entrar no ERP</h1>
          {erro && <div className="erro" role="alert">{erro}</div>}
          <input type="email" placeholder="E-mail" aria-label="E-mail" autoComplete="username" autoFocus required value={email} onChange={e => setEmail(e.target.value)} />
          <input type="password" placeholder="Senha" aria-label="Senha" autoComplete="current-password" required value={senha} onChange={e => setSenha(e.target.value)} />
          {pedirMfa && <input inputMode="numeric" placeholder="Código MFA ou de recuperação" autoFocus value={codigoMfa} onChange={e => setCodigoMfa(e.target.value)} />}
          <button className="primario" disabled={enviando}>{enviando ? 'Entrando…' : 'Entrar'}</button>
          <BotoesSso />
        </form>
      ) : etapa === 'mfa' ? (
        <MeuMfa aoConcluir={() => navigate('/')} />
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
