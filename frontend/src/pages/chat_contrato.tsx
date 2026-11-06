import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import { CampoMencao, Texto } from './chat'

type Conversa = { id: number; titulo: string; eng_contrato_id: number | null; participantes: number; ultima: string | null; nao_lidas: number }

const hora = (s: string) => new Date(s).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })

/** Conversas do contrato: só quem foi mencionado ou incluído participa; sair exige motivo. */
export default function ChatContrato({ contratoId, titulo }: { contratoId: number; titulo: string }) {
  const [conversas, setConversas] = useState<Conversa[]>([])
  const [atual, setAtual] = useState<number | null>(null)
  const [mensagens, setMensagens] = useState<any[]>([])
  const [participantes, setParticipantes] = useState<any[]>([])
  const [texto, setTexto] = useState('')
  const [nova, setNova] = useState('')
  const [incluir, setIncluir] = useState('')
  const [motivo, setMotivo] = useState('')
  const [erro, setErro] = useState('')

  const carregar = useCallback(() => {
    api<Conversa[]>('/chat/conversas').then(l => setConversas(l.filter(c => c.eng_contrato_id === contratoId))).catch(e => setErro(e.message))
  }, [contratoId])
  const abrir = useCallback((id: number) => {
    setAtual(id); setErro('')
    api<any[]>(`/chat/conversas/${id}/mensagens`).then(setMensagens).catch(e => setErro(e.message))
    api<any[]>(`/chat/conversas/${id}/participantes`).then(setParticipantes).catch(() => setParticipantes([]))
  }, [])
  useEffect(() => { carregar() }, [carregar])

  const exec = async (fn: () => Promise<unknown>) => { try { setErro(''); await fn() } catch (e: any) { setErro(e.message) } }

  return (
    <>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Mencione com @email (até 2.000 caracteres por mensagem). Só quem é mencionado ou incluído vê a conversa e recebe o aviso.</p>
      <div className="chat">
        <aside className="chat-lista">
          {conversas.map(c => <button key={c.id} className={`chat-item${c.id === atual ? ' on' : ''}`} onClick={() => abrir(c.id)}>
            <strong>{c.titulo}</strong>{c.nao_lidas > 0 && <span className="chat-badge">{c.nao_lidas}</span>}<span className="muted">{c.ultima ?? ''}</span></button>)}
          {conversas.length === 0 && <div className="vazio">Nenhuma conversa sua neste contrato.</div>}
          <strong style={{ marginTop: 12 }}>Nova conversa</strong>
          <CampoMencao valor={nova} mudar={setNova} placeholder="@email mensagem…" />
          <button className="primario" disabled={!nova.includes('@')} onClick={() => exec(async () => {
            const c = await api<{ id: number }>('/chat/conversas', { body: { titulo, mensagem: nova, eng_contrato_id: contratoId } })
            setNova(''); carregar(); abrir(c.id)
          })}>Iniciar</button>
        </aside>
        <section className="chat-conversa">
          {!atual ? <div className="vazio">Escolha ou inicie uma conversa.</div> : (
            <>
              <div className="chat-topo"><span className="muted">{participantes.filter(p => p.ativo).map(p => p.nome).join(', ')}</span></div>
              <div className="chat-mensagens">{mensagens.map(m => <div key={m.id} className={`chat-msg ${m.tipo}`}>
                {m.tipo === 'MENSAGEM' ? <><div className="chat-autor">{m.autor} · {hora(m.criada_em)}</div><Texto texto={m.texto} /></>
                  : <em>{m.texto} · {hora(m.criada_em)}</em>}</div>)}</div>
              <CampoMencao valor={texto} mudar={setTexto} placeholder="Mensagem (Enter envia)" enviar={() => exec(async () => {
                await api(`/chat/conversas/${atual}/mensagens`, { body: { texto } }); setTexto(''); abrir(atual) })} />
              <div className="filtros">
                <input placeholder="Incluir participante (e-mail)" value={incluir} onChange={e => setIncluir(e.target.value)} />
                <button disabled={!incluir.includes('@')} onClick={() => exec(async () => {
                  await api(`/chat/conversas/${atual}/participantes`, { body: { email: incluir } }); setIncluir(''); abrir(atual) })}>Incluir</button>
                <input placeholder="Motivo para sair (obrigatório)" value={motivo} onChange={e => setMotivo(e.target.value)} />
                <button className="perigo" disabled={motivo.trim().length < 5} onClick={() => exec(async () => {
                  await api(`/chat/conversas/${atual}/sair`, { body: { motivo } }); setMotivo(''); setAtual(null); carregar() })}>Sair</button>
              </div>
              {participantes.some(p => !p.ativo) && <p className="muted">Saídas: {participantes.filter(p => !p.ativo)
                .map(p => `${p.nome} (${p.motivo_saida})`).join(' · ')}</p>}
            </>
          )}
        </section>
      </div>
    </>
  )
}
