import { useEffect } from 'react'

type Props = { titulo: string; onFechar: () => void; estreito?: boolean; largo?: boolean; children: React.ReactNode }

export default function Modal({ titulo, onFechar, estreito, largo, children }: Props) {
  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') onFechar() }
    window.addEventListener('keydown', esc)
    return () => window.removeEventListener('keydown', esc)
  }, [onFechar])
  return (
    <div className="modal-fundo" onMouseDown={e => { if (e.target === e.currentTarget) onFechar() }}>
      <div className={`modal${estreito ? ' estreito' : ''}${largo ? ' largo' : ''}`} role="dialog" aria-label={titulo}>
        <h2>{titulo}</h2>
        {children}
      </div>
    </div>
  )
}
