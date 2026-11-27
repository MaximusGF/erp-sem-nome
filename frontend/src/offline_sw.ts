// claude-2 — V10 pacote B2 (AUT-033): registro do service worker da visita, indicador de sinal e instantâneo local.
// O service worker (public/sw-visitas.js) guarda só o casco do aplicativo. Os dados da visita e do usuário não vão
// para o cache dele: ficam num instantâneo no aparelho, preso ao token de quem entrou e apagado ao sair.
export const ESCOPO_SW = '/engenharia/visitas/'
export type EstadoSinal = 'SEM_SINAL' | 'SINCRONIZANDO' | 'SINCRONIZADO'

/** Regra do indicador: sem rede = sem sinal; com rede e algo na fila = sincronizando; senão sincronizado. */
export function estadoSinal(online: boolean, pendentes: number): EstadoSinal {
  if (!online) return 'SEM_SINAL'
  return pendentes > 0 ? 'SINCRONIZANDO' : 'SINCRONIZADO'
}

export const rotuloSinal: Record<EstadoSinal, string> = { SEM_SINAL: 'Sem sinal', SINCRONIZANDO: 'Sincronizando', SINCRONIZADO: 'Sincronizado' }

/** Registra o service worker somente na rota da visita e com escopo restrito (o servidor precisa enviar Service-Worker-Allowed). */
export function registrarSwVisitas(caminho: string = window.location.pathname): Promise<unknown> | undefined {
  if (!('serviceWorker' in navigator) || !caminho.startsWith(ESCOPO_SW)) return undefined
  return navigator.serviceWorker.register('/sw-visitas.js', { scope: ESCOPO_SW }).catch(() => undefined)
}

const PREFIXO = 'erp_offline:'
const marca = () => { try { return (localStorage.getItem('erp_token') ?? '').slice(-16) } catch { return '' } }

/** Guarda um instantâneo (a visita aberta ou o /auth/me) preso ao token atual. */
export function guardarInstantaneo(nome: string, dados: unknown) {
  const m = marca()
  if (!m) return
  try { localStorage.setItem(PREFIXO + nome, JSON.stringify({ m, dados })) } catch { /* sem espaço */ }
}

/** Lê o instantâneo só se foi guardado pelo mesmo login; de outro usuário, apaga e devolve null. */
export function lerInstantaneo<T = any>(nome: string): T | null {
  try {
    const bruto = localStorage.getItem(PREFIXO + nome)
    if (!bruto) return null
    const o = JSON.parse(bruto)
    if (!o || o.m !== marca() || !o.m) { localStorage.removeItem(PREFIXO + nome); return null }
    return o.dados as T
  } catch { return null }
}

/** Ao sair: apaga todos os instantâneos. */
export function limparInstantaneos() {
  try {
    const chaves: string[] = []
    for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); if (k?.startsWith(PREFIXO)) chaves.push(k) }
    chaves.forEach(k => localStorage.removeItem(k))
  } catch { /* nada */ }
}

/** Erro de rede (sem resposta do servidor), diferente de erro de negócio. */
export const semRede = (e: unknown) => e instanceof TypeError || /failed to fetch|network|load failed/i.test(String((e as any)?.message ?? e))
