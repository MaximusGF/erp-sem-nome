import { useCallback, useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../api'
import Modal from '../components/Modal'

type Conversa = { id: number; titulo: string; dossie_id: number | null; ultima_mensagem_em: string
  participantes: number; ultima: string | null; nao_lidas: number }
type Mensagem = { id: number; tipo: string; autor_id: number; autor: string | null; texto: string
  mencoes: string[]; criada_em: string }
type Participante = { usuario_id: number; nome: string; email: string; entrou_em: string; ativo: boolean
  saiu_em: string | null; motivo_saida: string | null }
type Usuario = { id: number; nome: string; email: string }

const hora = (s: string) => new Date(s).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })

/** Destaca as menções @email no texto. */
export function Texto({ texto }: { texto: string }) {
  const partes = texto.split(/(@[\w.+-]+@[\w-]+(?:\.[\w-]+)+)/g)
  return <>{partes.map((p, i) => p.startsWith('@') && p.slice(1).includes('@') ? <strong key={i} className="mencao">{p}</strong> : p)}</>
}

/** Campo de texto com sugestão de e-mails ao digitar @. */
export function CampoMencao({ valor, mudar, enviar, placeholder }: { valor: string; mudar: (v: string) => void
  enviar?: () => void; placeholder?: string }) {
  const [sugestoes, setSugestoes] = useState<Usuario[]>([])
  const ref = useRef<HTMLTextAreaElement>(null)
  const termo = /(?:^|\s)@([\w.+-]*)$/.exec(valor.slice(0, ref.current?.selectionStart ?? valor.length))?.[1]

  useEffect(() => {
    if (termo === undefined) { setSugestoes([]); return }
    const t = setTimeout(() => api<Usuario[]>(`/chat/usuarios?q=${encodeURIComponent(termo)}`).then(setSugestoes).catch(() => setSugestoes([])), 150)
    return () => clearTimeout(t)
  }, [termo])

  const escolher = (u: Usuario) => {
    const cursor = ref.current?.selectionStart ?? valor.length
    const antes = valor.slice(0, cursor).replace(/@([\w.+-]*)$/, `@${u.email} `)
    mudar(antes + valor.slice(cursor))
    setSugestoes([])
    ref.current?.focus()
  }

  return (
    <div className="mencao-campo">
      <textarea ref={ref} rows={3} value={valor} placeholder={placeholder} onChange={e => mudar(e.target.value)}
        onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey && enviar && !sugestoes.length) { e.preventDefault(); enviar() } }} />
      {sugestoes.length > 0 && (
        <ul className="mencao-lista">{sugestoes.map(u => (
          <li key={u.id}><button type="button" onMouseDown={e => { e.preventDefault(); escolher(u) }}>
            <strong>{u.nome}</strong> <span className="muted">@{u.email}</span></button></li>))}</ul>
      )}
    </div>
  )
}

export default function Chat() {
  const [params, setParams] = useSearchParams()
  const [conversas, setConversas] = useState<Conversa[]>([])
  const [atual, setAtual] = useState<number | null>(Number(params.get('conversa')) || null)
  const [mensagens, setMensagens] = useState<Mensagem[]>([])
  const [participantes, setParticipantes] = useState<Participante[]>([])
  const [texto, setTexto] = useState('')
  const [nova, setNova] = useState<{ titulo: string; mensagem: string } | null>(null)
  const [saindo, setSaindo] = useState(false)
  const [motivo, setMotivo] = useState('')
  const [erro, setErro] = useState('')

  const carregarLista = useCallback(() => {
    api<Conversa[]>('/chat/conversas').then(setConversas).catch(e => setErro(e.message))
  }, [])
  const carregarConversa = useCallback(() => {
    if (!atual) return
    api<Mensagem[]>(`/chat/conversas/${atual}/mensagens`).then(setMensagens).catch(e => { setErro(e.message); setMensagens([]) })
    api<Participante[]>(`/chat/conversas/${atual}/participantes`).then(setParticipantes).catch(() => setParticipantes([]))
  }, [atual])

  useEffect(() => { carregarLista() }, [carregarLista])
  useEffect(() => { setErro(''); carregarConversa() }, [carregarConversa])
  useEffect(() => {  // atualiza a conversa aberta a cada 15 s
    const t = setInterval(() => { carregarLista(); carregarConversa() }, 15000)
    return () => clearInterval(t)
  }, [carregarLista, carregarConversa])

  const abrir = (id: number) => { setAtual(id); setParams({ conversa: String(id) }) }
  const enviar = async () => {
    if (!atual || !texto.trim()) return
    try { setErro(''); await api(`/chat/conversas/${atual}/mensagens`, { body: { texto } }); setTexto(''); carregarConversa(); carregarLista() }
    catch (e: any) { setErro(e.message) }
  }
  const criar = async () => {
    if (!nova) return
    try { setErro(''); const c = await api<{ id: number }>('/chat/conversas', { body: nova }); setNova(null); carregarLista(); abrir(c.id) }
    catch (e: any) { setErro(e.message) }
  }
  const sair = async () => {
    if (!atual) return
    try { setErro(''); await api(`/chat/conversas/${atual}/sair`, { body: { motivo } })
      setSaindo(false); setMotivo(''); setAtual(null); setParams({}); setMensagens([]); carregarLista() }
    catch (e: any) { setErro(e.message) }
  }
  const titulo = conversas.find(c => c.id === atual)?.titulo

  return (
    <>
      <div className="topo">
        <h1>Chat interno</h1>
        <button className="primario" onClick={() => setNova({ titulo: '', mensagem: '' })}>Nova conversa</button>
      </div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Mencione as pessoas com <strong>@email</strong> (ex.: @maria@empresa.com.br). Só quem é mencionado
        entra na conversa e recebe o aviso. Para sair é preciso informar o motivo, que fica no histórico.</p>
      <div className="chat">
        <aside className="chat-lista">
          {conversas.map(c => (
            <button key={c.id} className={`chat-item${c.id === atual ? ' on' : ''}`} onClick={() => abrir(c.id)}>
              <strong>{c.titulo}</strong>{c.nao_lidas > 0 && <span className="chat-badge">{c.nao_lidas}</span>}
              <span className="muted">{c.ultima ?? ''}</span>
            </button>))}
          {conversas.length === 0 && <div className="vazio">Nenhuma conversa. Você entra quando alguém te menciona.</div>}
        </aside>
        <section className="chat-conversa">
          {!atual ? <div className="vazio">Escolha uma conversa.</div> : (
            <>
              <div className="chat-topo">
                <strong>{titulo}</strong>
                <span className="muted">{participantes.filter(p => p.ativo).map(p => p.nome).join(', ')}</span>
                <button className="pequeno perigo" onClick={() => setSaindo(true)}>Sair da conversa</button>
              </div>
              <div className="chat-mensagens">
                {mensagens.map(m => (
                  <div key={m.id} className={`chat-msg ${m.tipo}`}>
                    {m.tipo === 'MENSAGEM' ? <><div className="chat-autor">{m.autor} · {hora(m.criada_em)}</div><Texto texto={m.texto} /></>
                      : <em>{m.texto} · {hora(m.criada_em)}</em>}
                  </div>))}
              </div>
              <CampoMencao valor={texto} mudar={setTexto} enviar={enviar} placeholder="Mensagem (Enter envia, Shift+Enter quebra a linha)" />
              <div className="botoes"><button className="primario" disabled={!texto.trim()} onClick={enviar}>Enviar</button></div>
              {participantes.some(p => !p.ativo) && (
                <>
                  <h2>Saídas registradas</h2>
                  <ul>{participantes.filter(p => !p.ativo).map(p => (
                    <li key={p.usuario_id}>{p.nome} ({p.email}) saiu em {p.saiu_em ? hora(p.saiu_em) : ''}: {p.motivo_saida}</li>))}</ul>
                </>
              )}
            </>
          )}
        </section>
      </div>

      {nova && (
        <Modal titulo="Nova conversa" onFechar={() => setNova(null)}>
          <div className="form">
            <label className="span4">Assunto<input value={nova.titulo} onChange={e => setNova({ ...nova, titulo: e.target.value })} /></label>
          </div>
          <label>Primeira mensagem (mencione ao menos uma pessoa)</label>
          <CampoMencao valor={nova.mensagem} mudar={v => setNova({ ...nova, mensagem: v })} placeholder="@email ..." />
          <div className="botoes"><button className="primario" disabled={nova.titulo.trim().length < 3 || !nova.mensagem.includes('@')}
            onClick={criar}>Criar conversa</button></div>
        </Modal>
      )}
      {saindo && (
        <Modal titulo="Sair da conversa" onFechar={() => setSaindo(false)} estreito>
          <div className="form"><label className="span4">Motivo da saída (obrigatório)
            <textarea rows={2} value={motivo} onChange={e => setMotivo(e.target.value)} /></label></div>
          <div className="botoes"><button className="perigo" disabled={motivo.trim().length < 5} onClick={sair}>Sair</button></div>
        </Modal>
      )}
    </>
  )
}
