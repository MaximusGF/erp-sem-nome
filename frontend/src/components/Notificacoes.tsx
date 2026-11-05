import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import Icone from './Icone'

type Aviso = { id: number; tipo: string; titulo: string; mensagem: string; link: string | null; criada_em: string; lida_em: string | null }

/** Sino de avisos (tarefas pendentes, prazos vencidos, documentos decididos). Atualiza a cada minuto. */
export default function Notificacoes() {
  const navigate = useNavigate()
  const [aberto, setAberto] = useState(false)
  const [dados, setDados] = useState<{ nao_lidas: number; itens: Aviso[] }>({ nao_lidas: 0, itens: [] })
  const carregar = useCallback(() => { api<any>('/workflow/notificacoes').then(setDados).catch(() => undefined) }, [])
  useEffect(() => {
    carregar()
    const t = window.setInterval(carregar, 60000)
    return () => window.clearInterval(t)
  }, [carregar])
  const abrir = async (a: Aviso) => {
    try { await api(`/workflow/notificacoes/${a.id}/lida`, { method: 'POST' }) } catch { /* segue para o link */ }
    setAberto(false); carregar()
    if (a.link) navigate(a.link)
  }
  useEffect(() => {
    if (!aberto) return
    const fora = (e: MouseEvent) => { if (!(e.target as HTMLElement).closest?.('.notificacoes')) setAberto(false) }
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') setAberto(false) }
    document.addEventListener('mousedown', fora)
    document.addEventListener('keydown', esc)
    return () => { document.removeEventListener('mousedown', fora); document.removeEventListener('keydown', esc) }
  }, [aberto])
  return (
    <div className="notificacoes">
      <button className="icone-botao" onClick={() => setAberto(!aberto)} aria-expanded={aberto} title="Avisos"
        aria-label={dados.nao_lidas > 0 ? `Avisos: ${dados.nao_lidas} não lido(s)` : 'Avisos'}>
        <Icone nome="sino" />{dados.nao_lidas > 0 && <span className="contador" aria-hidden="true">{dados.nao_lidas}</span>}
      </button>
      {aberto && (
        <div className="painel-avisos" role="dialog" aria-label="Avisos">
          <div className="botoes" style={{ marginTop: 0, justifyContent: 'space-between' }}>
            <strong>Avisos</strong>
            <button className="pequeno" onClick={async () => { await api('/workflow/notificacoes/lidas', { method: 'POST' }); carregar() }}>Marcar todos como lidos</button>
          </div>
          {dados.itens.length === 0 && <div className="vazio">Nenhum aviso.</div>}
          {dados.itens.map(a => (
            <button key={a.id} className={`aviso-item${a.lida_em ? '' : ' nao-lido'}`} onClick={() => abrir(a)}>
              <strong>{a.titulo}</strong>
              <span>{a.mensagem}</span>
              <small>{new Date(a.criada_em).toLocaleString('pt-BR')}</small>
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
