import { createContext, useContext, useEffect, useState } from 'react'
import { ESCOPO_SW, guardarInstantaneo, lerInstantaneo, semRede } from './offline_sw' // claude-2 — V10 B2 (AUT-033)
import { api, getColigada, sair, setColigada, setFilial } from './api'

export type Me = {
  usuario: { id: number; nome: string; email: string; admin: boolean }
  coligada: { id: number; codigo: number; nome: string }
  filial_id: number | null
  coligadas: { id: number; codigo: number; nome: string }[]
  filiais: { id: number; codigo: string; nome: string }[]
  permissoes: Record<string, string[]>
  supervisor: string[]
}

type Ctx = { me: Me; pode: (recurso: string, acao?: string) => boolean; recarregar: () => void }
const AuthCtx = createContext<Ctx | null>(null)

export function useAuth(): Ctx {
  const c = useContext(AuthCtx)
  if (!c) throw new Error('useAuth fora do provedor')
  return c
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [me, setMe] = useState<Me | null>(null)
  const [erro, setErro] = useState('')

  // claude-2 — V10 B2 (AUT-033): sem rede, na tela da visita, usa o /auth/me do mesmo login guardado no aparelho
  const carregar = () => api<Me>('/auth/me').then(m => { guardarInstantaneo('me', m); setMe(m) }).catch(e => {
    const guardado = semRede(e) && window.location.pathname.startsWith(ESCOPO_SW) ? lerInstantaneo<Me>('me') : null
    if (guardado) setMe(guardado); else setErro(e.message)
  })
  useEffect(() => { carregar() }, [])

  if (erro) return <div className="login"><div className="card"><div className="erro">{erro}</div>
    <button onClick={() => { sair(); window.location.href = '/login' }}>Voltar ao login</button></div></div>
  if (!me) return <div className="carregando">Carregando…</div>

  const pode = (recurso: string, acao = 'consultar') =>
    me.usuario.admin || (me.permissoes[recurso] ?? []).includes(acao)

  const recarregar = () => { setMe(null); carregar() }
  return <AuthCtx.Provider value={{ me, pode, recarregar }}>{children}</AuthCtx.Provider>
}

/** troca a coligada/filial de trabalho e recarrega (os cabeçalhos vão em todas as chamadas). */
export function trocarColigada(id: string) {
  if (id !== getColigada()) { setColigada(id); setFilial(null); window.location.reload() }
}
export function trocarFilial(id: string) { setFilial(id || null); window.location.reload() }
