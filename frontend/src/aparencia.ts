// Preferências de aparência de cada usuário (densidade, vidro, animações, tamanho do texto e painel do menu), guardadas
// no navegador e aplicadas como atributos no <html> — o CSS faz o resto. Só conveniência: nada de regra de negócio aqui.
import { useSyncExternalStore } from 'react'

export type Aparencia = {
  densidade: 'confortavel' | 'compacta'
  vidro: boolean          // false = superfícies opacas (sem transparência nem desfoque)
  movimento: 'padrao' | 'reduzido'
  texto: 'normal' | 'grande'
  painel: 'fixo' | 'recolhido' // painel contextual do menu sempre aberto ou só quando chamado
  tema: 'auto' | 'claro' | 'escuro' // automático segue o aparelho (claro/escuro do sistema)
}
export const APARENCIA_PADRAO: Aparencia = { densidade: 'confortavel', vidro: true, movimento: 'padrao', texto: 'normal', painel: 'fixo', tema: 'auto' }

const ouvintes = new Set<() => void>()
let usuarioAtual: number | null = null
let atual: Aparencia = APARENCIA_PADRAO
const chave = (usuario: number) => `erp_aparencia_${usuario}`

function aplicar(a: Aparencia) {
  const h = document.documentElement
  h.dataset.densidade = a.densidade
  h.dataset.vidro = a.vidro ? 'sim' : 'nao'
  h.dataset.movimento = a.movimento
  h.dataset.texto = a.texto
  temaEscolhido = a.tema
  aplicarTema()
}

// tema: o CSS só conhece data-theme="light|dark"; "automático" acompanha o aparelho e muda junto quando ele muda
let temaEscolhido: Aparencia['tema'] = 'auto'
const escuroNoSistema = typeof window !== 'undefined' && window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null
function aplicarTema() {
  const escuro = temaEscolhido === 'escuro' || (temaEscolhido === 'auto' && !!escuroNoSistema?.matches)
  document.documentElement.dataset.theme = escuro ? 'dark' : 'light'
}
/** Antes do login (sem preferência de usuário): segue o aparelho. */
export function aplicarTemaInicial() {
  aplicarTema()
  escuroNoSistema?.addEventListener?.('change', aplicarTema)
}

/** Lê as preferências do usuário que entrou e aplica no documento. */
export function carregarAparencia(usuario: number) {
  if (usuarioAtual === usuario) return
  usuarioAtual = usuario
  let lido: Partial<Aparencia> = {}
  try { lido = JSON.parse(localStorage.getItem(chave(usuario)) ?? '{}') ?? {} } catch { /* armazenamento indisponível */ }
  atual = { ...APARENCIA_PADRAO, ...lido }
  aplicar(atual)
  ouvintes.forEach(f => f())
}

export function mudarAparencia(parcial: Partial<Aparencia>) {
  atual = { ...atual, ...parcial }
  aplicar(atual)
  if (usuarioAtual != null) {
    try { localStorage.setItem(chave(usuarioAtual), JSON.stringify(atual)) } catch { /* segue só nesta sessão */ }
  }
  ouvintes.forEach(f => f())
}

export function useAparencia(): Aparencia {
  return useSyncExternalStore(f => { ouvintes.add(f); return () => { ouvintes.delete(f) } }, () => atual)
}
