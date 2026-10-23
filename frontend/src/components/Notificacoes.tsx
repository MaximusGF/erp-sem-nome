import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'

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
  return (
    <div className="notificacoes">
      <button className="grupo" onClick={() => setAberto(!aberto)} aria-label="Notificações">
        Avisos{dados.nao_lidas > 0 && <span className="contador">{dados.nao_lidas}</span>}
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
