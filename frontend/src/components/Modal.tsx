import { useEffect, useId, useRef, useState } from 'react'
import Icone from './Icone'

type Props = { titulo: string; onFechar: () => void; estreito?: boolean; largo?: boolean; children: React.ReactNode }

// pilha de diálogos abertos: Esc e o foco preso valem só para o de cima (modal dentro de modal)
const pilha: symbol[] = []
const FOCAVEIS = 'a[href], button:not([disabled]), input:not([disabled]):not([type=hidden]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'

export default function Modal({ titulo, onFechar, estreito, largo, children }: Props) {
  const caixa = useRef<HTMLDivElement>(null)
  const fechar = useRef(onFechar)
  fechar.current = onFechar
  const idTitulo = useId()
  // quem tinha o foco antes de abrir (lido no primeiro render, antes de um autoFocus interno)
  const [anterior] = useState(() => document.activeElement as HTMLElement | null)

  useEffect(() => {
    const eu = Symbol('modal')
    pilha.push(eu)
    const el = caixa.current
    // foco inicial: respeita um autoFocus interno; senão o primeiro campo do formulário ou o próprio diálogo
    if (!el?.contains(document.activeElement)) {
      const primeiro = el?.querySelector<HTMLElement>('input:not([disabled]):not([type=hidden]):not([type=checkbox]), select:not([disabled]), textarea:not([disabled])')
      ;(primeiro ?? el)?.focus()
    }
    const tecla = (e: KeyboardEvent) => {
      if (pilha[pilha.length - 1] !== eu || !el) return
      if (e.key === 'Escape') { e.preventDefault(); fechar.current() }
      else if (e.key === 'Tab') {
        const itens = Array.from(el.querySelectorAll<HTMLElement>(FOCAVEIS)).filter(x => x.offsetParent !== null)
        if (!itens.length) return
        const [ini, fim] = [itens[0], itens[itens.length - 1]]
        if (e.shiftKey && (document.activeElement === ini || document.activeElement === el)) { e.preventDefault(); fim.focus() }
        else if (!e.shiftKey && document.activeElement === fim) { e.preventDefault(); ini.focus() }
      }
    }
    document.addEventListener('keydown', tecla)
    return () => {
      document.removeEventListener('keydown', tecla)
      pilha.splice(pilha.indexOf(eu), 1)
      if (anterior && document.contains(anterior)) anterior.focus()
    }
  }, [])

  return (
    <div className="modal-fundo" onMouseDown={e => { if (e.target === e.currentTarget) onFechar() }}>
      <div ref={caixa} className={`modal${estreito ? ' estreito' : ''}${largo ? ' largo' : ''}`} role="dialog" aria-modal="true"
        aria-labelledby={idTitulo} tabIndex={-1}>
        <div className="modal-cabecalho">
          <h2 id={idTitulo}>{titulo}</h2>
          <button type="button" className="modal-fechar" onClick={onFechar} aria-label="Fechar"><Icone nome="fechar" /></button>
        </div>
        {children}
      </div>
    </div>
  )
}
