import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, setToken } from '../api'
import { BotoesSso, MeuMfa } from './seguranca_identidades' // claude-1: SSO e MFA
import CampoSenha from '../campo_senha' // claude-2: olhinho de mostrar a senha

export default function Login() {
  const navigate = useNavigate()
  const [etapa, setEtapa] = useState<'login' | 'trocar' | 'mfa' | 'esqueci'>('login')
  const [aviso, setAviso] = useState('')  // claude-2: resposta do “esqueci minha senha”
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

  const pedirRecuperacao = async (e: React.FormEvent) => {  // claude-2: esqueci minha senha
    e.preventDefault()
    setEnviando(true)
    setErro('')
    try {
      const r = await api('/auth/senha/esqueci', { body: { email } })
      setAviso(r.por_email ? r.mensagem : 'Pedido registrado. O administrador do sistema vai confirmar a sua identidade e definir uma senha provisória.')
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
          <CampoSenha placeholder="Senha" aria-label="Senha" autoComplete="current-password" required value={senha} onChange={e => setSenha(e.target.value)} />{/* claude-2: olhinho */}
          {pedirMfa && <input inputMode="numeric" placeholder="Código MFA ou de recuperação" autoFocus value={codigoMfa} onChange={e => setCodigoMfa(e.target.value)} />}
          <button className="primario" disabled={enviando}>{enviando ? 'Entrando…' : 'Entrar'}</button>
          <button type="button" className="link login-esqueci" onClick={() => { setErro(''); setAviso(''); setEtapa('esqueci') }}>Esqueci minha senha</button>
          <BotoesSso />
        </form>
      ) : etapa === 'esqueci' ? (
        <form className="card" onSubmit={pedirRecuperacao}>
          <h1>Recuperar acesso</h1>
          <p className="muted">Informe o e-mail da sua conta. Se ele estiver cadastrado, você recebe um link para criar uma senha nova (vale por 30 minutos e uma única vez).</p>
          {erro && <div className="erro" role="alert">{erro}</div>}
          {aviso ? <div className="ok" role="status">{aviso}</div> : <>
            <input type="email" placeholder="E-mail" aria-label="E-mail" autoComplete="username" autoFocus required value={email} onChange={e => setEmail(e.target.value)} />
            <button className="primario" disabled={enviando}>{enviando ? 'Enviando…' : 'Enviar instruções'}</button>
          </>}
          <button type="button" className="link" onClick={() => { setErro(''); setEtapa('login') }}>Voltar para o login</button>
        </form>
      ) : etapa === 'mfa' ? (
        <MeuMfa aoConcluir={() => navigate('/')} />
      ) : (
        <form className="card" onSubmit={trocar}>
          <h1>Troca de senha obrigatória</h1>
          <p className="muted">Defina uma nova senha para continuar.</p>
          {erro && <div className="erro">{erro}</div>}
          <CampoSenha placeholder="Nova senha" aria-label="Nova senha" autoComplete="new-password" autoFocus required value={nova} onChange={e => setNova(e.target.value)} />{/* claude-2: olhinho */}
          <CampoSenha placeholder="Confirmar nova senha" aria-label="Confirmar nova senha" autoComplete="new-password" required value={confirma} onChange={e => setConfirma(e.target.value)} />
          <button className="primario" disabled={enviando}>{enviando ? 'Salvando…' : 'Salvar e entrar'}</button>
        </form>
      )}
    </div>
  )
}

/** claude-2: página pública aberta pelo link do e-mail (/redefinir-senha#t=...). O token fica no fragmento: não vai
 * para servidor nenhum em pedido nem em Referer; é lido aqui e enviado só no corpo do POST. */
export function RedefinirSenha() {
  const [token] = useState(() => new URLSearchParams(window.location.hash.slice(1)).get('t') ?? '')
  const [nova, setNova] = useState('')
  const [confirma, setConfirma] = useState('')
  const [erro, setErro] = useState('')
  const [pronto, setPronto] = useState(false)
  const [enviando, setEnviando] = useState(false)
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault()
    if (nova !== confirma) { setErro('A confirmação não confere com a nova senha'); return }
    setEnviando(true)
    setErro('')
    try {
      await api('/auth/senha/redefinir', { body: { token, nova_senha: nova } })
      setPronto(true)
      history.replaceState(null, '', '/redefinir-senha')  // tira o token da barra de endereço e do histórico
    } catch (e: any) {
      setErro(e.message)
    } finally {
      setEnviando(false)
    }
  }
  return (
    <div className="login">
      <img className="logo-login" src="/marca/logo-ijp-olive.png" alt="Grupo IJP" width={190} height={93} />
      <form className="card" onSubmit={salvar}>
        <h1>Criar senha nova</h1>
        {!token ? <div className="erro">Link incompleto. Abra o link do e-mail de novo ou peça outro em “Esqueci minha senha”.</div>
          : pronto ? <div className="ok" role="status">Senha alterada. Por segurança, todas as sessões abertas foram encerradas.</div>
          : <>
            <p className="muted">A senha nova segue a política da empresa e não pode repetir as últimas usadas.</p>
            {erro && <div className="erro" role="alert">{erro}</div>}
            <CampoSenha placeholder="Nova senha" aria-label="Nova senha" autoComplete="new-password" autoFocus required value={nova} onChange={e => setNova(e.target.value)} />
            <CampoSenha placeholder="Confirmar nova senha" aria-label="Confirmar nova senha" autoComplete="new-password" required value={confirma} onChange={e => setConfirma(e.target.value)} />
            <button className="primario" disabled={enviando}>{enviando ? 'Salvando…' : 'Salvar senha'}</button>
          </>}
        <Link to="/login">{pronto ? 'Entrar com a senha nova' : 'Voltar para o login'}</Link>
      </form>
    </div>
  )
}
