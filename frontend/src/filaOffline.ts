// claude-2 — V10-SER-03: fila local de ações do técnico (IndexedDB) com reenvio idempotente.
// Cada ação ganha uma chave única na hora de enfileirar; o servidor executa a mesma chave uma única vez
// (POST /servicos/ordens/{id}/acoes-offline), então reenviar depois de uma queda de rede nunca duplica a visita.
import { api } from './api'

export type AcaoOffline = {
  chave: string; osId: number; tipo: 'ENTRADA' | 'SAIDA' | 'PAUSAR' | 'RETOMAR' | 'CONSUMIR'
  dados: Record<string, unknown>; criadaEm: string; erro?: string
}

const BANCO = 'erp-campo', TABELA = 'acoes'

function abrir(): Promise<IDBDatabase> {
  return new Promise((ok, falha) => {
    const r = indexedDB.open(BANCO, 1)
    r.onupgradeneeded = () => { r.result.createObjectStore(TABELA, { keyPath: 'chave' }) }
    r.onsuccess = () => ok(r.result)
    r.onerror = () => falha(r.error)
  })
}

async function tx<T>(modo: IDBTransactionMode, fn: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await abrir()
  return new Promise((ok, falha) => {
    const t = db.transaction(TABELA, modo)
    const r = fn(t.objectStore(TABELA))
    t.oncomplete = () => { db.close(); ok(r.result) }
    t.onerror = () => { db.close(); falha(t.error) }
  })
}

export const novaChave = () => `${Date.now().toString(36)}-${crypto.randomUUID()}`

export const pendentes = () => tx<AcaoOffline[]>('readonly', s => s.getAll())

export async function enfileirar(a: Omit<AcaoOffline, 'chave' | 'criadaEm'>): Promise<AcaoOffline> {
  const acao: AcaoOffline = { ...a, chave: novaChave(), criadaEm: new Date().toISOString() }
  await tx('readwrite', s => s.put(acao))
  return acao
}

/** Reenvia na ordem em que foram feitas; para na primeira falha de rede (o resto espera a próxima tentativa). */
export async function sincronizar(): Promise<{ enviadas: number; recusadas: number; restantes: number }> {
  const fila = (await pendentes()).sort((x, y) => x.criadaEm.localeCompare(y.criadaEm))
  let enviadas = 0, recusadas = 0
  for (const a of fila) {
    try {
      const r = await api<{ estado: string; detalhe?: string }>(`/servicos/ordens/${a.osId}/acoes-offline`, { body: { chave: a.chave, tipo: a.tipo, dados: a.dados } })
      if (r.estado === 'OK') { await tx('readwrite', s => s.delete(a.chave)); enviadas++ }
      else { await tx('readwrite', s => s.put({ ...a, erro: r.detalhe ?? 'Recusada pelo servidor' })); recusadas++ }
    } catch { break }
  }
  return { enviadas, recusadas, restantes: (await pendentes()).length }
}

export type ResultadoAcao = { estado: 'OK' | 'ERRO' | 'FILA'; detalhe?: string }

const semRede = (e: unknown) => !navigator.onLine || e instanceof TypeError

/** Toda ação do técnico passa por aqui: vai ao servidor com chave única; sem rede, fica na fila com a MESMA chave
 *  (se a resposta se perder depois do envio, o reenvio devolve o resultado anterior sem repetir o efeito). */
export async function executarAcao(osId: number, tipo: AcaoOffline['tipo'], dados: Record<string, unknown>): Promise<ResultadoAcao> {
  const chave = novaChave()
  if (navigator.onLine) {
    try {
      const r = await api<{ estado: string; detalhe?: string }>(`/servicos/ordens/${osId}/acoes-offline`, { body: { chave, tipo, dados } })
      return r.estado === 'OK' ? { estado: 'OK' } : { estado: 'ERRO', detalhe: r.detalhe ?? 'Recusada pelo servidor' }
    } catch (e) { if (!semRede(e)) throw e }
  }
  await tx('readwrite', s => s.put({ chave, osId, tipo, dados, criadaEm: new Date().toISOString() } as AcaoOffline))
  return { estado: 'FILA' }
}

export type SituacaoSinal = 'SEM_SINAL' | 'SINCRONIZANDO' | 'SINCRONIZADO'
/** Regra do indicador: sem rede = sem sinal; com rede e fila não vazia (ou envio em curso) = sincronizando; senão sincronizado. */
export const situacaoSinal = (online: boolean, pendentes: number, enviando: boolean): SituacaoSinal =>
  !online ? 'SEM_SINAL' : (enviando || pendentes > 0) ? 'SINCRONIZANDO' : 'SINCRONIZADO'

/** Service worker só para a tela de campo: guarda a casca do app para abrir sem rede. */
export function registrarSwCampo() {
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw-campo.js', { scope: '/servicos/campo' }).catch(() => undefined)
}
