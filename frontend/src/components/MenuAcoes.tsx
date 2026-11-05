// Botão que abre uma lista curta de ações secundárias (ex.: "Outro documento"), para o topo da tela mostrar só a principal.
import { useEffect, useRef, useState } from 'react'

export type ItemMenu = { rotulo: string; acao: () => void }

export default function MenuAcoes({ rotulo, itens }: { rotulo: string; itens: ItemMenu[] }) {
  const [aberto, setAberto] = useState(false)
  const raiz = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!aberto) return
    const fora = (e: MouseEvent) => { if (!raiz.current?.contains(e.target as Node)) setAberto(false) }
    const tecla = (e: KeyboardEvent) => { if (e.key === 'Escape') setAberto(false) }
    document.addEventListener('mousedown', fora)
    document.addEventListener('keydown', tecla)
    return () => { document.removeEventListener('mousedown', fora); document.removeEventListener('keydown', tecla) }
  }, [aberto])
  return (
    <div className="menu-acoes" ref={raiz}>
      <button aria-haspopup="menu" aria-expanded={aberto} onClick={() => setAberto(a => !a)}>{rotulo} <span aria-hidden="true">▾</span></button>
      {aberto && (
        <div className="menu-acoes-lista" role="menu">
          {itens.map(i => <button key={i.rotulo} role="menuitem" onClick={() => { setAberto(false); i.acao() }}>{i.rotulo}</button>)}
        </div>
      )}
    </div>
  )
}
