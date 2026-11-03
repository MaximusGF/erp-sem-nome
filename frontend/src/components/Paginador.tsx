// Controles de paginação das listas do servidor (X-Total-Count) — claude-1 — produção
export const TAMANHO_PAGINA = 50

type Props = { total: number; limite: number; offset: number; onMudar: (offset: number) => void }

export default function Paginador({ total, limite, offset, onMudar }: Props) {
  if (total <= limite && offset === 0) return total > 0 ? <div className="paginador muted">{total} registro(s)</div> : null
  const pagina = Math.floor(offset / limite) + 1
  const paginas = Math.max(1, Math.ceil(total / limite))
  const ate = Math.min(offset + limite, total)
  return (
    <div className="paginador">
      <button type="button" className="pequeno" disabled={offset === 0} onClick={() => onMudar(Math.max(0, offset - limite))}>‹ Anterior</button>
      <span className="muted">{total === 0 ? 0 : offset + 1}–{ate} de {total} · página {pagina} de {paginas}</span>
      <button type="button" className="pequeno" disabled={ate >= total} onClick={() => onMudar(offset + limite)}>Próxima ›</button>
    </div>
  )
}
