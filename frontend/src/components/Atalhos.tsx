// Atalhos no topo: favoritos e telas recentes do usuário (só as que o perfil dele enxerga).
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import type { Local } from '../navegacao'
import Icone from './Icone'

export default function Atalhos({ telas, favoritos, recentes }: { telas: Local[]; favoritos: string[]; recentes: string[] }) {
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
  const porRota = new Map(telas.map(l => [l.tela[0], l]))
  const fav = favoritos.map(r => porRota.get(r)).filter((l): l is Local => !!l)
  const rec = recentes.map(r => porRota.get(r)).filter((l): l is Local => !!l).slice(0, 6)
  const item = (l: Local, icone: 'estrela' | 'relogio') => (
    <Link key={icone + l.tela[0]} role="menuitem" to={l.tela[0]} onClick={() => setAberto(false)}>
      <Icone nome={icone} tamanho={15} cheio={icone === 'estrela'} />
      <span>{l.tela[1]}<small>{l.area.nome}</small></span>
    </Link>
  )
  return (
    <div className="menu-acoes atalhos" ref={raiz}>
      <button className="icone-botao" aria-haspopup="menu" aria-expanded={aberto} aria-label="Favoritos e recentes" title="Favoritos e recentes"
        onClick={() => setAberto(a => !a)}><Icone nome="estrela" /></button>
      {aberto && (
        <div className="menu-acoes-lista" role="menu">
          <div className="atalhos-titulo">Favoritos</div>
          {fav.length ? fav.map(l => item(l, 'estrela')) : <p className="muted atalhos-vazio">Marque a estrela ao lado do nome de uma tela para ela aparecer aqui.</p>}
          <div className="atalhos-titulo">Recentes</div>
          {rec.length ? rec.map(l => item(l, 'relogio')) : <p className="muted atalhos-vazio">As telas que você abrir aparecem aqui.</p>}
        </div>
      )}
    </div>
  )
}
