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

// claude-2 — módulos em uso por empresa (GET /config/modulos/recursos)
export type ModulosDaFilial = { ativos: Record<string, boolean>; prefixos: Record<string, string>; recursos: Record<string, string>; base?: string[]; compartilhados?: Record<string, string[]> }
/** O recurso de permissão é de um módulo ligado na filial de trabalho? (a base nunca desliga) */
export function moduloEmUso(m: ModulosDaFilial | null, recurso: string): boolean {
  // "MOV_VENDA|FISCAL": entrada do menu de um módulo para uma tela compartilhada (vale com aquele módulo ligado)
  const [rec, doMenu] = recurso.split('|')
  if (doMenu) return !m || m.ativos[doMenu] !== false
  recurso = rec
  if (!m || m.base?.includes(recurso)) return true
  if (m.compartilhados?.[recurso]) return m.compartilhados[recurso].some(x => m.ativos[x] !== false)
  const modulo = m.recursos[recurso] ?? m.prefixos[recurso.split('_')[0]]
  return !modulo || m.ativos[modulo] !== false
}
// claude-2 — fim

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

  // claude-2 — módulos em uso por empresa: as telas de módulo desligado na filial de trabalho saem do menu e dos botões
  // (undefined = carregando; null = não deu para saber, ex.: sem rede, e nada é escondido)
  const [modulos, setModulos] = useState<ModulosDaFilial | null | undefined>(undefined)
  useEffect(() => {
    if (me) api<ModulosDaFilial>('/config/modulos/recursos').then(setModulos).catch(() => setModulos(null))
  }, [me])

  if (erro) return <div className="login"><div className="card"><div className="erro">{erro}</div>
    <button onClick={() => { sair(); window.location.href = '/login' }}>Voltar ao login</button></div></div>
  if (!me || modulos === undefined) return <div className="carregando">Carregando…</div>  // claude-2 — espera os módulos

  const pode = (recurso: string, acao = 'consultar') =>
    (me.usuario.admin || (me.permissoes[recurso.split('|')[0]] ?? []).includes(acao)) && moduloEmUso(modulos, recurso)  // claude-2

  const recarregar = () => { setMe(null); carregar() }
  return <AuthCtx.Provider value={{ me, pode, recarregar }}>{children}</AuthCtx.Provider>
}

/** troca a coligada/filial de trabalho e recarrega (os cabeçalhos vão em todas as chamadas). */
export function trocarColigada(id: string) {
  if (id !== getColigada()) { setColigada(id); setFilial(null); window.location.reload() }
}
export function trocarFilial(id: string) { setFilial(id || null); window.location.reload() }
