const TOKEN_KEY = 'erp_token'
const FILIAL_KEY = 'erp_filial'
const COLIGADA_KEY = 'erp_coligada'

function ler(chave: string): string | null {
  try { return localStorage.getItem(chave) } catch { return null }
}

function gravar(chave: string, valor: string | null) {
  try {
    if (valor) localStorage.setItem(chave, valor)
    else localStorage.removeItem(chave)
  } catch { /* armazenamento indisponível */ }
}

export const getToken = () => ler(TOKEN_KEY)
export const setToken = (token: string | null) => gravar(TOKEN_KEY, token)
export const getFilial = () => ler(FILIAL_KEY)
export const setFilial = (id: string | null) => gravar(FILIAL_KEY, id)
export const getColigada = () => ler(COLIGADA_KEY)
export const setColigada = (id: string | null) => gravar(COLIGADA_KEY, id)

export function sair() {
  setToken(null)
  setColigada(null)
  setFilial(null)
}

function mensagemErro(body: any): string {
  const detail = body?.detail
  if (Array.isArray(detail)) {
    return detail.map((e: any) => {
      const campo = (e.loc ?? []).slice(1).join('.')
      const msg = String(e.msg ?? '').replace(/^Value error, /, '')
      return campo ? `${campo}: ${msg}` : msg
    }).join('\n')
  }
  return typeof detail === 'string' ? detail : 'Erro inesperado'
}

function cabecalhos(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = { ...extra }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  const coligada = getColigada()
  if (coligada) headers['X-Coligada-Id'] = coligada
  const filial = getFilial()
  if (filial) headers['X-Filial-Id'] = filial
  return headers
}

type Opcoes = { method?: string; body?: unknown; form?: URLSearchParams | FormData }

export async function api<T = any>(path: string, opts: Opcoes = {}): Promise<T> {
  const headers = cabecalhos()
  let body: BodyInit | undefined
  if (opts.form) body = opts.form
  else if (opts.body !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(opts.body)
  }
  const res = await fetch(`/api${path}`, { method: opts.method ?? (body ? 'POST' : 'GET'), headers, body })
  if (res.status === 401 && getToken()) {
    sair()
    window.location.href = '/login'
  }
  if (!res.ok) {
    let dados: unknown
    try { dados = await res.json() } catch { /* sem corpo */ }
    throw new Error(mensagemErro(dados))
  }
  if (res.status === 204) return undefined as T
  const tipo = res.headers.get('content-type') ?? ''
  return (tipo.includes('json') ? res.json() : res.text()) as Promise<T>
}

export type PaginaLista<T> = { itens: T[]; total: number; limite: number; offset: number }

/** GET de lista paginada no servidor: lê o total do cabeçalho X-Total-Count (claude-1 — produção). */
export async function apiLista<T = any>(path: string, pagina: { limite: number; offset: number; q?: string }): Promise<PaginaLista<T>> {
  const sep = path.includes('?') ? '&' : '?'
  const qs = `limite=${pagina.limite}&offset=${pagina.offset}` + (pagina.q ? `&q=${encodeURIComponent(pagina.q)}` : '')
  const res = await fetch(`/api${path}${sep}${qs}`, { headers: cabecalhos() })
  if (res.status === 401 && getToken()) {
    sair()
    window.location.href = '/login'
  }
  if (!res.ok) {
    let dados: unknown
    try { dados = await res.json() } catch { /* sem corpo */ }
    throw new Error(mensagemErro(dados))
  }
  const itens = (await res.json()) as T[]
  const total = Number(res.headers.get('X-Total-Count') ?? itens.length)
  return { itens, total: Number.isFinite(total) ? total : itens.length, limite: pagina.limite, offset: pagina.offset }
}

/** Baixa um arquivo (GET ou POST) respeitando o Content-Disposition do servidor. */
export async function baixar(path: string, opts: { method?: string; body?: unknown; nome?: string } = {}) {
  const headers = cabecalhos()
  let body: BodyInit | undefined
  if (opts.body !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(opts.body)
  }
  const res = await fetch(`/api${path}`, { method: opts.method ?? (body ? 'POST' : 'GET'), headers, body })
  if (!res.ok) {
    let dados: unknown
    try { dados = await res.json() } catch { /* sem corpo */ }
    throw new Error(mensagemErro(dados))
  }
  const cd = res.headers.get('content-disposition') ?? ''
  const nome = opts.nome ?? decodeURIComponent((cd.match(/filename="?([^"]+)"?/) ?? [])[1] ?? 'arquivo')
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = nome
  a.click()
  URL.revokeObjectURL(url)
}

export const brl = (v: number | null | undefined) =>
  (v ?? 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })

export const num = (v: number | null | undefined, casas = 2) =>
  (v ?? 0).toLocaleString('pt-BR', { minimumFractionDigits: casas, maximumFractionDigits: casas })

export const dataBR = (s?: string | null) => (s ? s.slice(0, 10).split('-').reverse().join('/') : '')

export function hoje(somarDias = 0): string {
  const d = new Date()
  d.setDate(d.getDate() + somarDias)
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset())
  return d.toISOString().slice(0, 10)
}

export function inicioMes(): string {
  return hoje().slice(0, 8) + '01'
}

export function documento(v: string) {
  if (!v) return ''
  if (v.length === 11) return v.replace(/(\d{3})(\d{3})(\d{3})(\d{2})/, '$1.$2.$3-$4')
  if (v.length === 14) return v.replace(/(\w{2})(\w{3})(\w{3})(\w{4})(\d{2})/, '$1.$2.$3/$4-$5')
  return v
}

export const MESES = ['Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun', 'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez']
