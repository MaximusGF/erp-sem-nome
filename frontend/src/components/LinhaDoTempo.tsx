import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'

const COR: Record<string, string> = { ALTERACAO: '#64748b', WORKFLOW: '#7c3aed', CONTABIL: '#0f766e', INTEGRACAO: '#2563eb', BAIXA: '#15803d',
  VERSAO: '#b45309', PORTAL: '#0891b2', FATURAMENTO: '#2563eb', RECONHECIMENTO: '#15803d', ESTORNO: '#b91c1c' }

/** Linha do tempo de qualquer documento: alterações, aprovações, contabilidade, integrações e eventos próprios. */
export default function LinhaDoTempo({ entidade, id }: { entidade: string; id: number }) {
  const [eventos, setEventos] = useState<any[] | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api<any[]>(`/plataforma/linha-do-tempo/${entidade}/${id}`).then(setEventos).catch(e => setErro(e.message)) }, [entidade, id])
  if (erro) return <div className="erro">{erro}</div>
  if (!eventos) return <div className="carregando">Carregando…</div>
  if (!eventos.length) return <div className="vazio">Nada registrado ainda.</div>
  return (
    <ol style={{ listStyle: 'none', padding: 0, margin: 0, borderLeft: '2px solid var(--border)' }}>
      {eventos.map((e, i) => (
        <li key={i} style={{ position: 'relative', padding: '6px 0 10px 16px' }}>
          <span style={{ position: 'absolute', left: -6, top: 10, width: 10, height: 10, borderRadius: 5, background: COR[e.tipo] ?? '#94a3b8' }} />
          <div><b>{e.titulo}</b> <span className="muted">· {new Date(e.data).toLocaleString('pt-BR')}{e.usuario ? ` · ${e.usuario}` : ''}</span></div>
          {e.detalhe && <div className="muted" style={{ whiteSpace: 'pre-wrap' }}>{e.detalhe}</div>}
          {e.link && <Link to={e.link}>abrir</Link>}
        </li>
      ))}
    </ol>
  )
}
