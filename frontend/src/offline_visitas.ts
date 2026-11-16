// claude-2 — V10 pacote B2 (AUT-033): fila local (IndexedDB) das medidas feitas em obra sem sinal.
// Um registro por visita+ambiente. O envio é idempotente: a medida leva a própria chave e o envio leva uma chave de
// envio; reenviar não duplica. Se a execução mudou no servidor (409), o registro fica em conflito até a revisão.
import { api } from './api'

export interface MedidaFila { chave: string; titulo: string; valor_mm: number; parede: string | null }
export interface RegistroFila {
  id: string // `${solicitacao}:${ambiente}`
  solicitacao: number
  ambiente: number
  chave_envio: string
  versao_base: number
  medidas: MedidaFila[]
  observacao: string | null
  enviando: boolean
  conflito: boolean
}

const BANCO = 'erp-visitas-offline'
const LOJA = 'fila'

function abrir(): Promise<IDBDatabase> {
  return new Promise((ok, falha) => {
    const r = indexedDB.open(BANCO, 1)
    r.onupgradeneeded = () => { r.result.createObjectStore(LOJA, { keyPath: 'id' }) }
    r.onsuccess = () => ok(r.result)
    r.onerror = () => falha(r.error)
  })
}

async function tx<T>(modo: IDBTransactionMode, fn: (l: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await abrir()
  return new Promise((ok, falha) => {
    const req = fn(db.transaction(LOJA, modo).objectStore(LOJA))
    req.onsuccess = () => { ok(req.result); db.close() }
    req.onerror = () => { falha(req.error); db.close() }
  })
}

export const novaChave = (): string =>
  (crypto as any).randomUUID ? (crypto as any).randomUUID().replace(/-/g, '').slice(0, 32) : `${Date.now()}${Math.random().toString(16).slice(2, 12)}`

export const lerFila = (solicitacao: number, ambiente: number) =>
  tx<RegistroFila | undefined>('readonly', l => l.get(`${solicitacao}:${ambiente}`))
export const todasAsFilas = () => tx<RegistroFila[]>('readonly', l => l.getAll())
const gravar = (r: RegistroFila) => tx('readwrite', l => l.put(r))
const apagar = (id: string) => tx('readwrite', l => l.delete(id))

/** Guarda a medida no aparelho. Não precisa de rede. */
export async function guardarMedida(solicitacao: number, ambiente: number, versaoBase: number,
                                    m: Omit<MedidaFila, 'chave'>): Promise<RegistroFila> {
  const id = `${solicitacao}:${ambiente}`
  const atual = await lerFila(solicitacao, ambiente)
  const reg: RegistroFila = atual ?? { id, solicitacao, ambiente, chave_envio: novaChave(), versao_base: versaoBase,
    medidas: [], observacao: null, enviando: false, conflito: false }
  if (reg.enviando) { reg.chave_envio = novaChave(); reg.enviando = false } // o envio anterior pode ter chegado sem a resposta
  reg.medidas.push({ ...m, chave: novaChave() })
  await gravar(reg)
  return reg
}

export type Resultado = 'ENVIADO' | 'DUPLICADO' | 'CONFLITO' | 'SEM_REDE' | 'ERRO' | 'VAZIO'

/** Envia o que está guardado. Em 409 marca conflito; sem rede deixa na fila. */
export async function sincronizar(solicitacao: number, ambiente: number): Promise<{ resultado: Resultado; mensagem?: string }> {
  const reg = await lerFila(solicitacao, ambiente)
  if (!reg || reg.medidas.length === 0) return { resultado: 'VAZIO' }
  if (reg.conflito) return { resultado: 'CONFLITO', mensagem: 'Revise a execução e reenvie com a versão atual.' }
  reg.enviando = true
  await gravar(reg)
  try {
    const r = await api<any>(`/engenharia/solicitacoes/${solicitacao}/ambientes/${ambiente}/sincronizar`, {
      body: { chave_envio: reg.chave_envio, versao_base: reg.versao_base, medidas: reg.medidas, observacao: reg.observacao } })
    await apagar(reg.id)
    return { resultado: r.duplicado ? 'DUPLICADO' : 'ENVIADO' }
  } catch (e: any) {
    const msg = String(e?.message ?? e)
    if (e instanceof TypeError || /failed to fetch|network/i.test(msg)) return { resultado: 'SEM_REDE' }
    if (/alterad|mudou/i.test(msg)) { reg.enviando = false; reg.conflito = true; await gravar(reg); return { resultado: 'CONFLITO', mensagem: msg } }
    reg.enviando = false
    await gravar(reg)
    return { resultado: 'ERRO', mensagem: msg }
  }
}

/** Depois de revisar no servidor: reenvia com a versão atual e uma chave de envio nova (as medidas mantêm as chaves). */
export async function reenviarComVersao(solicitacao: number, ambiente: number, versaoAtual: number) {
  const reg = await lerFila(solicitacao, ambiente)
  if (!reg) return
  reg.versao_base = versaoAtual; reg.chave_envio = novaChave(); reg.conflito = false; reg.enviando = false
  await gravar(reg)
}
