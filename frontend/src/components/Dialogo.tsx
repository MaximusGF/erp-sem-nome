// Diálogos acessíveis no lugar de window.confirm / prompt / alert: mesma pergunta e mesma regra (o texto mínimo
// de um motivo continua sendo validado por quem chama), mas no visual do sistema, com foco preso e leitura por
// leitor de tela. Cada função devolve uma Promise — quem chama usa `await`.
import { useEffect, useState } from 'react'
import Modal from './Modal'

type Pedido =
  | { tipo: 'confirmar'; mensagem: string; resolver: (v: boolean) => void }
  | { tipo: 'texto'; mensagem: string; padrao: string; resolver: (v: string | null) => void }
  | { tipo: 'aviso'; mensagem: string; resolver: () => void }

let fila: Pedido[] = []
const ouvintes = new Set<() => void>()
const avisarOuvintes = () => ouvintes.forEach(f => f())
const empilhar = (p: Pedido) => { fila = [...fila, p]; avisarOuvintes() }
const concluir = (p: Pedido) => { fila = fila.filter(x => x !== p); avisarOuvintes() }

/** Pergunta sim/não. Resolve `true` em "Confirmar". */
export function confirmar(mensagem: string): Promise<boolean> {
  return new Promise(resolver => empilhar({ tipo: 'confirmar', mensagem: String(mensagem), resolver }))
}

/** Pede um texto (ex.: motivo). Resolve `null` se cancelar — igual ao `prompt()`. */
export function pedirTexto(mensagem: string, padrao = ''): Promise<string | null> {
  return new Promise(resolver => empilhar({ tipo: 'texto', mensagem: String(mensagem), padrao: padrao ?? '', resolver }))
}

/** Mostra uma mensagem e espera o "Ok". */
export function avisar(mensagem: unknown): Promise<void> {
  return new Promise(resolver => empilhar({ tipo: 'aviso', mensagem: String(mensagem), resolver }))
}

/** Hospedeiro dos diálogos: montado uma vez na raiz do app. */
export function Dialogos() {
  const [, atualizar] = useState(0)
  useEffect(() => {
    const f = () => atualizar(n => n + 1)
    ouvintes.add(f)
    return () => { ouvintes.delete(f) }
  }, [])
  const atual = fila[0]
  if (!atual) return null
  return <Dialogo key={fila.length + atual.mensagem} pedido={atual} />
}

function Dialogo({ pedido }: { pedido: Pedido }) {
  const [texto, setTexto] = useState(pedido.tipo === 'texto' ? pedido.padrao : '')
  const fechar = (valor: boolean) => {
    concluir(pedido)
    if (pedido.tipo === 'confirmar') pedido.resolver(valor)
    else if (pedido.tipo === 'texto') pedido.resolver(valor ? texto : null)
    else pedido.resolver()
  }
  const titulo = pedido.tipo === 'confirmar' ? 'Confirmar' : pedido.tipo === 'texto' ? 'Informe' : 'Aviso'
  const destrutivo = pedido.tipo === 'confirmar' && /exclu|cancel|estorn|remov|apag|descart|rejeit|reprov|bloque|revog|encerr/i.test(pedido.mensagem)
  return (
    <Modal estreito protegido={false} titulo={titulo} onFechar={() => fechar(false)}>
      <form onSubmit={e => { e.preventDefault(); fechar(true) }}>
        {pedido.tipo === 'texto' ? (
          <label className="campo" style={{ fontSize: 14, color: 'var(--text)' }}>
            <span style={{ whiteSpace: 'pre-line' }}>{pedido.mensagem}</span>
            <textarea rows={3} value={texto} onChange={e => setTexto(e.target.value)} autoFocus />
          </label>
        ) : <p style={{ margin: 0, whiteSpace: 'pre-line' }} role={pedido.tipo === 'aviso' ? 'alert' : undefined}>{pedido.mensagem}</p>}
        <div className="botoes">
          {pedido.tipo !== 'aviso' && <button type="button" onClick={() => fechar(false)}>Cancelar</button>}
          <button type="submit" className={destrutivo ? 'perigo' : 'primario'} autoFocus={pedido.tipo !== 'texto'}>
            {pedido.tipo === 'aviso' ? 'Ok' : 'Confirmar'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
