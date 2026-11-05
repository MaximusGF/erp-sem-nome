// Base comum dos portais externos (cliente e fornecedor): sessão própria, login, ativação do convite e moldura.
// A credencial externa fica em outra chave do navegador e nunca vai para as rotas internas.
import { useEffect, useState } from 'react'
import { NavLink, useNavigate, useSearchParams } from 'react-router-dom'
import { rotuloCodigo } from '../rotulos'

export type Portal = 'cliente' | 'fornecedor'
const chave = (p: Portal) => `ptl_token_${p}`

function ler(p: Portal): string | null {
  try { return localStorage.getItem(chave(p)) } catch { return null }
}
function gravar(p: Portal, valor: string | null) {
  try { if (valor) localStorage.setItem(chave(p), valor); else localStorage.removeItem(chave(p)) } catch { /* indisponível */ }
}
export const tokenPortal = ler
export const sairPortal = (p: Portal) => gravar(p, null)

function mensagem(body: any): string {
  const d = body?.detail
  if (Array.isArray(d)) return d.map((e: any) => `${(e.loc ?? []).slice(1).join('.')}: ${String(e.msg ?? '').replace(/^Value error, /, '')}`).join('\n')
  return typeof d === 'string' ? d : 'Erro inesperado'
}

type Opcoes = { method?: string; body?: unknown; form?: URLSearchParams }

/** Chamada à API do portal: `/api/portal-<portal><caminho>` com o token do portal. */
export function criarApi(p: Portal) {
  const base = `/api/portal-${p}`
  async function api<T = any>(caminho: string, opts: Opcoes = {}): Promise<T> {
    const headers: Record<string, string> = {}
    const t = ler(p)
    if (t) headers.Authorization = `Bearer ${t}`
    let body: BodyInit | undefined
    if (opts.form) body = opts.form
    else if (opts.body !== undefined) { headers['Content-Type'] = 'application/json'; body = JSON.stringify(opts.body) }
    const res = await fetch(`${base}${caminho}`, { method: opts.method ?? (body ? 'POST' : 'GET'), headers, body })
    if (res.status === 401 && t) { gravar(p, null); window.location.href = `/portal-${p}/login` }
    if (!res.ok) { let d: unknown; try { d = await res.json() } catch { /* sem corpo */ } throw new Error(mensagem(d)) }
    if (res.status === 204) return undefined as T
    return ((res.headers.get('content-type') ?? '').includes('json') ? res.json() : res.text()) as Promise<T>
  }
  async function baixar(caminho: string, nome: string) {
    const t = ler(p)
    const res = await fetch(`${base}${caminho}`, { headers: t ? { Authorization: `Bearer ${t}` } : {} })
    if (!res.ok) { let d: unknown; try { d = await res.json() } catch { /* sem corpo */ } throw new Error(mensagem(d)) }
    const url = URL.createObjectURL(await res.blob())
    const a = document.createElement('a')
    a.href = url; a.download = nome; a.click()
    URL.revokeObjectURL(url)
  }
  async function imagem(caminho: string): Promise<string | null> {
    const t = ler(p)
    const res = await fetch(`${base}${caminho}`, { headers: t ? { Authorization: `Bearer ${t}` } : {} })
    return res.ok ? URL.createObjectURL(await res.blob()) : null
  }
  return { api, baixar, imagem }
}

export async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}

export const arquivoBase64 = (arquivo: File) => new Promise<string>((ok, falha) => {
  const r = new FileReader()
  r.onload = () => ok(String(r.result).split(',')[1] ?? '')
  r.onerror = () => falha(new Error('Não foi possível ler o arquivo'))
  r.readAsDataURL(arquivo)
})

const TITULO: Record<Portal, string> = { cliente: 'Portal do cliente', fornecedor: 'Portal de fornecedores' }

/** Login e ativação do convite (`/portal-<p>/login` e `/portal-<p>/ativar?token=`). */
export function LoginPortal({ portal, ativar = false, extra }: { portal: Portal; ativar?: boolean; extra?: React.ReactNode }) {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const { api } = criarApi(portal)
  const [email, setEmail] = useState('')
  const [senha, setSenha] = useState('')
  const [confirma, setConfirma] = useState('')
  const [termos, setTermos] = useState(false)
  const [erro, setErro] = useState('')
  const [aviso, setAviso] = useState('')

  const entrar = (e: React.FormEvent) => {
    e.preventDefault()
    tentar(async () => {
      const r = await api('/auth/login', { form: new URLSearchParams({ username: email, password: senha }) })
      gravar(portal, r.access_token)
      navigate(`/portal-${portal}`)
    }, setErro)
  }
  const definir = (e: React.FormEvent) => {
    e.preventDefault()
    if (senha !== confirma) { setErro('A confirmação não confere com a senha'); return }
    tentar(async () => {
      const r = await api('/auth/ativar', { body: { token: params.get('token') ?? '', senha, aceito_termos: termos } })
      setAviso(`Acesso liberado para ${r.email}. Entre com a nova senha.`)
      navigate(`/portal-${portal}/login`, { replace: true })
    }, setErro)
  }
  return (
    <div className="login">
      {ativar ? (
        <form className="card" onSubmit={definir}>
          <h1>{TITULO[portal]} — primeiro acesso</h1>
          <p className="muted">Defina sua senha para ativar o convite recebido.</p>
          {erro && <div className="erro">{erro}</div>}
          <input type="password" placeholder="Nova senha" autoFocus required value={senha} onChange={e => setSenha(e.target.value)} />
          <input type="password" placeholder="Confirmar senha" required value={confirma} onChange={e => setConfirma(e.target.value)} />
          <label className="check"><input type="checkbox" checked={termos} onChange={e => setTermos(e.target.checked)} /> Li e aceito os termos de uso e a política de privacidade</label>
          <button className="primario">Ativar acesso</button>
        </form>
      ) : (
        <form className="card" onSubmit={entrar}>
          <h1>{TITULO[portal]}</h1>
          {aviso && <div className="aviso">{aviso}</div>}
          {erro && <div className="erro">{erro}</div>}
          <input type="email" placeholder="E-mail" autoFocus required value={email} onChange={e => setEmail(e.target.value)} />
          <input type="password" placeholder="Senha" required value={senha} onChange={e => setSenha(e.target.value)} />
          <button className="primario">Entrar</button>
          {extra}
        </form>
      )}
    </div>
  )
}

/** Moldura do portal: barra superior com as seções, fora do layout interno do ERP. */
export function MolduraPortal({ portal, itens, children }: { portal: Portal; itens: [string, string][]; children: React.ReactNode }) {
  const navigate = useNavigate()
  const { api } = criarApi(portal)
  const [me, setMe] = useState<any | null>(null)
  useEffect(() => { api('/auth/me').then(setMe).catch(() => undefined) }, []) // eslint-disable-line react-hooks/exhaustive-deps
  const sair = async () => {
    try { await api('/auth/logout', { method: 'POST' }) } catch { /* sessão já encerrada */ }
    gravar(portal, null)
    navigate(`/portal-${portal}/login`)
  }
  return (
    <div style={{ minHeight: '100vh' }}>
      <header className="card" style={{ borderRadius: 0, display: 'flex', alignItems: 'center', gap: 16, flexWrap: 'wrap', padding: '10px 24px' }}>
        <strong>{TITULO[portal]}</strong>
        <span className="muted">{me ? `${me.parceiro.nome} · ${me.empresa}` : ''}</span>
        <nav className="abas" style={{ margin: 0, borderBottom: 'none', flex: 1 }}>
          {itens.map(([rota, nome]) => (
            <NavLink key={rota} to={rota} end={rota === `/portal-${portal}`} style={({ isActive }) => ({ padding: '6px 10px', fontWeight: isActive ? 600 : 400 })}>{nome}</NavLink>
          ))}
        </nav>
        <span className="muted">{me?.conta.nome}</span>
        <button className="pequeno" onClick={sair}>Sair</button>
      </header>
      <main className="conteudo" style={{ maxWidth: 1200, margin: '0 auto' }}>{children}</main>
    </div>
  )
}

const VERDE = ['APROVADO', 'APROVADA', 'ATIVO', 'ENTREGUE', 'PAGO', 'BAIXADO', 'ENCERRADO', 'RESOLVIDO', 'RESOLVIDA', 'CONFIRMADA', 'ATENDIDO', 'CONCLUIDO', 'VIGENTE', 'LIBERADA', 'CONFERIDA', 'RESPONDIDA']
const VERMELHO = ['CANCELADO', 'CANCELADA', 'RECUSADA', 'RECUSADO', 'REJEITADO', 'BLOQUEADO', 'VENCIDO', 'DIVERGENTE', 'DECLINOU', 'REVISAO', 'VENCIDA']
export const Situacao = ({ s }: { s?: string | null }) => s
  ? <span className={`status ${VERDE.includes(s) ? 'FATURADO' : VERMELHO.includes(s) ? 'CANCELADO' : 'ABERTO'}`}>{rotuloCodigo(s)}</span>
  : <span className="muted">—</span>
