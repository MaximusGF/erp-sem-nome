// Favoritos e telas recentes de cada usuário, guardados no navegador (só conveniência: nada de regra de negócio aqui).
import { useSyncExternalStore } from 'react'

const MAX_RECENTES = 8
const ouvintes = new Set<() => void>()
const cache = new Map<string, string[]>()

function ler(chave: string): string[] {
  if (!cache.has(chave)) {
    let lista: string[] = []
    try {
      const bruto = JSON.parse(localStorage.getItem(chave) ?? '[]')
      if (Array.isArray(bruto)) lista = bruto.filter(x => typeof x === 'string')
    } catch { /* armazenamento indisponível ou corrompido */ }
    cache.set(chave, lista)
  }
  return cache.get(chave)!
}

function gravar(chave: string, lista: string[]) {
  cache.set(chave, lista)
  try { localStorage.setItem(chave, JSON.stringify(lista)) } catch { /* segue só em memória */ }
  ouvintes.forEach(f => f())
}

function assinar(f: () => void) {
  ouvintes.add(f)
  return () => { ouvintes.delete(f) }
}

const chaveFav = (usuario: number) => `erp_favoritos_${usuario}`
const chaveRec = (usuario: number) => `erp_recentes_${usuario}`

export function useFavoritos(usuario: number): [string[], (rota: string) => void] {
  const lista = useSyncExternalStore(assinar, () => ler(chaveFav(usuario)))
  const alternar = (rota: string) => {
    const atual = ler(chaveFav(usuario))
    gravar(chaveFav(usuario), atual.includes(rota) ? atual.filter(r => r !== rota) : [...atual, rota])
  }
  return [lista, alternar]
}

export function useRecentes(usuario: number): string[] {
  return useSyncExternalStore(assinar, () => ler(chaveRec(usuario)))
}

export function registrarVisita(usuario: number, rota: string) {
  const atual = ler(chaveRec(usuario))
  if (atual[0] === rota) return
  gravar(chaveRec(usuario), [rota, ...atual.filter(r => r !== rota)].slice(0, MAX_RECENTES))
}
