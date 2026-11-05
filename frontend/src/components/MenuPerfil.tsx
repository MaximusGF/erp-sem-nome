// Perfil no topo: quem está conectado, preferências de aparência e sair.
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { sair } from '../api'
import { useAuth } from '../auth'
import Icone from './Icone'
import Preferencias from './Preferencias'

const iniciais = (nome: string) => nome.split(/\s+/).filter(Boolean).slice(0, 2).map(p => p[0]).join('').toUpperCase() || '?'

export default function MenuPerfil({ antesDeSair }: { antesDeSair: () => Promise<boolean> }) {
  const { me } = useAuth()
  const navigate = useNavigate()
  const [aberto, setAberto] = useState(false)
  const [prefs, setPrefs] = useState(false)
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
    <div className="menu-acoes perfil" ref={raiz}>
      <button className="avatar" aria-haspopup="menu" aria-expanded={aberto} aria-label={`Perfil de ${me.usuario.nome}`}
        title={me.usuario.nome} onClick={() => setAberto(a => !a)}>{iniciais(me.usuario.nome)}</button>
      {aberto && (
        <div className="menu-acoes-lista" role="menu">
          <div className="perfil-quem">
            <strong>{me.usuario.nome}</strong>
            <span>{me.usuario.email}</span>
            <span>{me.usuario.admin ? 'Administrador' : me.coligada.nome}</span>
          </div>
          <button role="menuitem" onClick={() => { setAberto(false); setPrefs(true) }}><Icone nome="tela" tamanho={16} /> Preferências de aparência</button>
          <button role="menuitem" onClick={async () => {
            setAberto(false)
            if (await antesDeSair()) { sair(); navigate('/login') }
          }}><Icone nome="sair" tamanho={16} /> Sair</button>
        </div>
      )}
      {prefs && <Preferencias onFechar={() => setPrefs(false)} />}
    </div>
  )
}
