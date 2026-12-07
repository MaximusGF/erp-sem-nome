// claude-2 — 07/12/2026: entregas por módulo. Núcleo comum (pedido → gestor imediato → triagem → gestor do setor →
// quadro → entrega → aceite) com as particularidades de cada setor (tipos, prazos, campos e checklist).
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, dataBR } from '../api'
import Modal from '../components/Modal'
import { confirmar, pedirTexto } from '../components/Dialogo'

const E = '/entregas'
export const SITUACAO: Record<string, string> = {
  AGUARDANDO_GESTOR: 'Aguardando o gestor imediato', AGUARDANDO_TRIAGEM: 'Aguardando triagem', EM_TRIAGEM: 'Em triagem',
  AGUARDANDO_APROVACAO: 'Aguardando o gestor do setor', NA_FILA: 'Na fila', EM_ANDAMENTO: 'Em andamento',
  AGUARDANDO_SOLICITANTE: 'Aguardando quem pediu', EM_VALIDACAO: 'Entregue — aguardando aceite', CONCLUIDO: 'Concluído',
  REJEITADO: 'Não aprovado', CANCELADO: 'Cancelado', DUPLICADO: 'Duplicado', ENCAMINHADO: 'Encaminhado a outro setor',
}
const PRIORIDADE: Record<string, string> = { URGENTE: 'Urgente', ALTA: 'Alta', MEDIA: 'Média', BAIXA: 'Baixa' }
const CRIT: Record<string, string> = { CRITICA: 'Crítica', ALTA: 'Alta', MEDIA: 'Média', BAIXA: 'Baixa' }
const URG: Record<string, string> = { IMEDIATA: 'Imediata', ALTA: 'Alta', PLANEJADA: 'Pode ser planejada', BAIXA: 'Baixa' }
const SLA: Record<string, string> = { NO_PRAZO: 'No prazo', EM_RISCO: 'Em risco', VENCIDO: 'Vencido', CUMPRIDO: 'Cumprido', ESTOURADO: 'Estourado', PAUSADO: 'Pausado' }
const valorCampo = (c: any, v: any) => {
  if (v == null || v === '') return '—'
  if (c.tipo === 'valor' && !Number.isNaN(Number(v))) return Number(v).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
  if (c.tipo === 'data') return dataBR(String(v))
  return String(v)
}
const quando = (v?: string | null) => (v ? `${dataBR(v)} ${String(v).slice(11, 16)}` : '—')

export const Situacao = ({ s }: { s: string }) => <span className={`status ti-${s === 'CONCLUIDO' ? 'CONCLUIDA' : s}`}>{SITUACAO[s] ?? s}</span>
const Sla = ({ s }: { s?: string | null }) => (s ? <span className={`ti-sla ti-sla-${s}`}>{SLA[s] ?? s}</span> : null)
const Prio = ({ p }: { p: string }) => <span className={`ti-prio ti-prio-${p === 'URGENTE' ? 'EXTRA_ALTO' : p === 'ALTA' ? 'ALTO' : p === 'MEDIA' ? 'MEDIO' : 'BAIXO'}`}>{PRIORIDADE[p] ?? p}</span>

function useMensagens(recarregar: () => void) {
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const executar = async (fn: () => Promise<unknown>, msg = '') => {
    setErro(''); setOk('')
    try { await fn(); if (msg) setOk(msg); recarregar(); return true } catch (e: any) { setErro(e.message); return false }
  }
  const Mensagens = () => <>{erro && <div className="erro">{erro}</div>}{ok && <div className="ok">{ok}</div>}</>
  return { executar, setErro, Mensagens }
}

// ---- novo pedido (campos do tipo) ----------------------------------------------------------------------------------

function NovoPedido({ setor, tipoInicial, onFechar }: { setor: any; tipoInicial?: string; onFechar: () => void }) {
  const nav = useNavigate()
  const [tipo, setTipo] = useState<string>(tipoInicial ?? setor.tipos[0]?.codigo ?? '')
  const [f, setF] = useState<any>({ titulo: '', descricao: '', area: '', criticidade: 'MEDIA', urgencia: 'PLANEJADA', prazo_desejado: '' })
  const [valores, setValores] = useState<Record<string, string>>({})
  const [erro, setErro] = useState('')
  const t = setor.tipos.find((x: any) => x.codigo === tipo)
  const enviar = async () => {
    setErro('')
    try {
      const p: any = await api(`${E}/${setor.modulo.toLowerCase()}/pedidos`, { method: 'POST', body: {
        ...f, tipo_codigo: tipo, area: f.area || null, prazo_desejado: f.prazo_desejado || null, campos_valores: valores } })
      nav(`/entregas/${setor.modulo.toLowerCase()}/pedidos/${p.id}`)
    } catch (e: any) { setErro(e.message) }
  }
  return <Modal titulo={`Pedido a ${setor.nome}`} onFechar={onFechar} largo>
    {erro && <div className="erro">{erro}</div>}
    {setor.orientacao && <div className="aviso">{setor.orientacao}</div>}
    <div className="ti-tipos">{setor.tipos.map((x: any) =>
      <button key={x.codigo} type="button" className={`ti-tipo${tipo === x.codigo ? ' on' : ''}`} onClick={() => { setTipo(x.codigo); setValores({}) }}>
        <b>{x.nome}</b><small>{x.ajuda}</small></button>)}</div>
    {t && <p className="muted">Prazo de solução: até {t.sla_solucao_horas} h{t.exige_gestor && ' · passa pelo seu gestor imediato'}
      {t.exige_aprovacao && ' · precisa da aprovação do gestor do setor'}</p>}
    <div className="form">
      <label className="span2">Título<input value={f.titulo} onChange={e => setF({ ...f, titulo: e.target.value })} /></label>
      <label className="span2">Descrição<textarea rows={3} value={f.descricao} onChange={e => setF({ ...f, descricao: e.target.value })} /></label>
      {(t?.campos ?? []).map((c: any) => <label key={c.chave} className={c.tipo === 'texto_longo' ? 'span2' : ''}>{c.rotulo}{c.obrigatorio ? '' : ' (opcional)'}
        {c.tipo === 'texto_longo' ? <textarea rows={2} value={valores[c.chave] ?? ''} onChange={e => setValores({ ...valores, [c.chave]: e.target.value })} />
          : c.tipo === 'opcao' ? <select value={valores[c.chave] ?? ''} onChange={e => setValores({ ...valores, [c.chave]: e.target.value })}>
            <option value="">Escolha…</option>{c.opcoes.map((o: string) => <option key={o}>{o}</option>)}</select>
            : <input type={c.tipo === 'data' ? 'date' : c.tipo === 'numero' || c.tipo === 'valor' ? 'number' : 'text'} step={c.tipo === 'valor' ? '0.01' : undefined}
              value={valores[c.chave] ?? ''} onChange={e => setValores({ ...valores, [c.chave]: e.target.value })} />}</label>)}
      <label>Sua área ou loja (opcional)<input value={f.area} onChange={e => setF({ ...f, area: e.target.value })} /></label>
      <label>Para quando (opcional)<input type="date" value={f.prazo_desejado} onChange={e => setF({ ...f, prazo_desejado: e.target.value })} /></label>
      <label>Impacto<select value={f.criticidade} onChange={e => setF({ ...f, criticidade: e.target.value })}>
        {Object.entries(CRIT).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
      <label>Urgência<select value={f.urgencia} onChange={e => setF({ ...f, urgencia: e.target.value })}>
        {Object.entries(URG).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
    </div>
    <div className="botoes"><button onClick={onFechar}>Cancelar</button>
      <button className="primario" disabled={!tipo || f.titulo.length < 5 || f.descricao.length < 10} onClick={enviar}>Enviar pedido</button></div>
  </Modal>
}

// ---- central: pedir a qualquer setor e acompanhar -----------------------------------------------------------------

export function CentralPedidos() {
  const [catalogo, setCatalogo] = useState<any[]>([])
  const [dados, setDados] = useState<any>({ meus: [], para_aprovar: [] })
  const [novo, setNovo] = useState<any>(null)
  const [params] = useSearchParams()
  const [busca, setBusca] = useState('')
  useEffect(() => {
    api<any[]>(`${E}/catalogo`).then(c => {
      setCatalogo(c)
      const m = params.get('setor')
      if (m) { const s = c.find(x => x.modulo === m.toUpperCase()); if (s) setNovo(s) }
    }).catch(() => setCatalogo([]))
    api(`${E}/meus`).then(setDados).catch(() => undefined)
  }, [params])
  const vis = useMemo(() => {
    const q = busca.trim().toLowerCase()
    return q ? catalogo.filter(s => s.nome.toLowerCase().includes(q) || s.tipos.some((t: any) => `${t.nome} ${t.ajuda ?? ''}`.toLowerCase().includes(q))) : catalogo
  }, [catalogo, busca])
  return <>
    <div className="topo"><h1>Pedir a um setor</h1></div>
    <p className="muted">Escolha o setor e o tipo de pedido. Cada setor tem os seus tipos, prazos e o que precisa saber. Você acompanha
      tudo aqui, responde quando o setor perguntar e confirma a entrega com uma nota.</p>
    <div className="filtros"><label>Procurar<input value={busca} placeholder="ex.: férias, pagamento, peça de marketing" onChange={e => setBusca(e.target.value)} /></label></div>
    <div className="cards">{vis.map(s => <div key={s.modulo} className="card clicavel" onClick={() => setNovo(s)}>
      <div className="rotulo">{s.nome}</div><div className="muted">{s.tipos.map((t: any) => t.nome).join(' · ')}</div></div>)}</div>
    {dados.para_aprovar.length > 0 && <><h3>Esperando a sua aprovação como gestor ({dados.para_aprovar.length})</h3>
      <Tabela lista={dados.para_aprovar} mostrarSetor /></>}
    <h3>Meus pedidos</h3>
    <Tabela lista={dados.meus} mostrarSetor vazio="Você ainda não fez pedidos." />
    {novo && <NovoPedido setor={novo} onFechar={() => setNovo(null)} />}
  </>
}

function Tabela({ lista, mostrarSetor, vazio = 'Nenhum pedido.' }: { lista: any[]; mostrarSetor?: boolean; vazio?: string }) {
  const nav = useNavigate()
  return <div className="tabela"><table><thead><tr><th>Número</th><th>Título</th>{mostrarSetor && <th>Setor</th>}<th>Tipo</th>
    <th>Prioridade</th><th>Situação</th><th>Prazo</th><th>Aberto em</th></tr></thead><tbody>
    {lista.map(p => <tr key={p.id} className="clicavel" onClick={() => nav(`/entregas/${p.modulo.toLowerCase()}/pedidos/${p.id}`)}>
      <td>{p.numero}</td><td style={{ whiteSpace: 'normal' }}>{p.titulo}</td>{mostrarSetor && <td>{p.setor}</td>}<td>{p.tipo_nome}</td>
      <td><Prio p={p.prioridade} /></td><td><Situacao s={p.status} /></td><td><Sla s={p.sla?.solucao} /></td><td>{dataBR(p.criado_em)}</td></tr>)}
  </tbody></table>{!lista.length && <div className="vazio">{vazio}</div>}</div>
}

// ---- pedidos de um setor ------------------------------------------------------------------------------------------

export function PedidosSetor() {
  const { modulo = '' } = useParams()
  const [lista, setLista] = useState<any[]>([])
  const [filtro, setFiltro] = useState('')
  const [setor, setSetor] = useState<any>(null)
  const [novo, setNovo] = useState(false)
  useEffect(() => {
    api<any[]>(`${E}/${modulo}/pedidos${filtro ? `?status=${filtro}` : ''}`).then(setLista).catch(() => setLista([]))
    api<any[]>(`${E}/catalogo`).then(c => setSetor(c.find(x => x.modulo === modulo.toUpperCase()) ?? null)).catch(() => undefined)
  }, [modulo, filtro])
  return <>
    <div className="topo"><h1>Pedidos ao setor{setor && ` — ${setor.nome}`}</h1>
      {setor && <div className="botoes"><button className="primario" onClick={() => setNovo(true)}>Novo pedido</button></div>}</div>
    <div className="filtros"><label>Situação<select value={filtro} onChange={e => setFiltro(e.target.value)}><option value="">Todas</option>
      {Object.entries(SITUACAO).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label></div>
    <Tabela lista={lista} />
    {novo && setor && <NovoPedido setor={setor} onFechar={() => setNovo(false)} />}
  </>
}

// ---- detalhe ------------------------------------------------------------------------------------------------------

export function PedidoDetalhe() {
  const { modulo = '', id } = useParams()
  const [p, setP] = useState<any>(null)
  const [janela, setJanela] = useState<'' | 'decidir' | 'aceite' | 'entregar'>('')
  const carregar = useCallback(() => { api(`${E}/${modulo}/pedidos/${id}`).then(setP).catch(e => setErro(e.message)) }, [modulo, id])
  const { executar, setErro, Mensagens } = useMensagens(carregar)
  useEffect(carregar, [carregar])
  if (!p) return <><Mensagens /><div className="carregando">Carregando…</div></>
  const base = `${E}/${modulo}/pedidos/${p.id}`
  const post = (acao: string, body: any = {}, ok = '') => executar(() => api(`${base}/${acao}`, { method: 'POST', body }), ok)
  const texto = async (acao: string, pergunta: string, ok: string) => { const t = await pedirTexto(pergunta); if (t) post(acao, { texto: t }, ok) }
  const decisaoSimples = async (acao: string, aprovado: boolean) => {
    const parecer = await pedirTexto(aprovado ? 'Comentário (opcional)' : 'Motivo (quem pediu vai ler)')
    if (!aprovado && !parecer) return
    post(acao, { aprovado, parecer: parecer || null }, aprovado ? 'Aprovado.' : 'Registrado.')
  }
  const marcar = (i: number, v: boolean) => {
    const feitos = p.checklist.filter((c: any) => c.feito).map((c: any) => c.indice).filter((x: number) => x !== i)
    setP({ ...p, checklist: p.checklist.map((c: any) => c.indice === i ? { ...c, feito: v } : c) })
    executar(() => api(`${base}/checklist`, { method: 'PUT', body: { feitos: v ? [...feitos, i] : feitos } }))
  }
  const aberto = !['CONCLUIDO', 'REJEITADO', 'CANCELADO', 'DUPLICADO', 'ENCAMINHADO'].includes(p.status)
  return <>
    <div className="topo"><h1>{p.numero} — {p.titulo}</h1>
      <div className="botoes">
        {p.status === 'AGUARDANDO_GESTOR' && p.pode.gestor && !p.minha && <>
          <button className="primario" onClick={() => decisaoSimples('gestor', true)}>Aprovar como gestor</button>
          <button onClick={() => decisaoSimples('gestor', false)}>Recusar</button></>}
        {p.pode.triar && p.status === 'AGUARDANDO_TRIAGEM' && <button className="primario" onClick={() => post('assumir', {}, 'Você assumiu a triagem.')}>Assumir</button>}
        {p.pode.triar && ['AGUARDANDO_TRIAGEM', 'EM_TRIAGEM'].includes(p.status) && <button className="primario" onClick={() => setJanela('decidir')}>Decidir</button>}
        {p.pode.aprovar && p.status === 'AGUARDANDO_APROVACAO' && <>
          <button className="primario" onClick={() => decisaoSimples('aprovacao', true)}>Aprovar (gestor do setor)</button>
          <button onClick={() => decisaoSimples('aprovacao', false)}>Não aprovar</button></>}
        {p.pode.atender && p.status === 'NA_FILA' && <button className="primario" onClick={() => post('iniciar', {}, 'Em andamento.')}>Começar</button>}
        {p.pode.atender && ['NA_FILA', 'EM_ANDAMENTO'].includes(p.status) &&
          <button onClick={() => texto('perguntar', 'O que você precisa saber de quem pediu?', 'Pergunta enviada.')}>Perguntar a quem pediu</button>}
        {p.pode.atender && p.status === 'EM_ANDAMENTO' && <button className="primario" onClick={() => setJanela('entregar')}>Entregar</button>}
        {p.minha && p.status === 'AGUARDANDO_SOLICITANTE' && <button className="primario" onClick={() => texto('responder', 'Sua resposta ao setor', 'Resposta enviada.')}>Responder</button>}
        {p.minha && p.status === 'EM_VALIDACAO' && <button className="primario" onClick={() => setJanela('aceite')}>Confirmar a entrega</button>}
        {p.minha && ['AGUARDANDO_GESTOR', 'AGUARDANDO_TRIAGEM', 'EM_TRIAGEM', 'AGUARDANDO_APROVACAO', 'NA_FILA', 'AGUARDANDO_SOLICITANTE'].includes(p.status) &&
          <button onClick={async () => { if (await confirmar(`Cancelar o pedido ${p.numero}?`)) post('cancelar', { texto: 'Cancelado por quem pediu' }, 'Pedido cancelado.') }}>Cancelar pedido</button>}
      </div></div>
    <p><Link to="/entregas">← Meus pedidos</Link>{p.sou_do_setor && <> · <Link to={`/entregas/${modulo}/quadro`}>Quadro do setor</Link></>}</p>
    <Mensagens />
    {p.status === 'AGUARDANDO_SOLICITANTE' && p.pergunta && <div className="aviso">O setor perguntou: {p.pergunta}</div>}
    {p.status === 'EM_VALIDACAO' && <div className="aviso">Entregue: {p.entrega_descricao}</div>}
    <div className="grade-dados">
      <div><div className="rotulo">Setor</div><div>{p.setor}</div></div>
      <div><div className="rotulo">Tipo</div><div>{p.tipo_nome}</div></div>
      <div><div className="rotulo">Situação</div><div><Situacao s={p.status} /></div></div>
      <div><div className="rotulo">Prioridade</div><div><Prio p={p.prioridade} /> <span className="muted">impacto {CRIT[p.criticidade]?.toLowerCase()} · urgência {URG[p.urgencia]?.toLowerCase()}</span></div></div>
      <div><div className="rotulo">Quem pediu</div><div>{p.solicitante}{p.area && ` · ${p.area}`}</div></div>
      <div><div className="rotulo">Responsável</div><div>{p.responsavel ?? '—'}</div></div>
      <div><div className="rotulo">1ª resposta até</div><div>{quando(p.prazo_resposta)} <Sla s={p.sla?.resposta} /></div></div>
      <div><div className="rotulo">Solução até</div><div>{quando(p.prazo_solucao)} <Sla s={p.sla?.solucao} /></div></div>
      {p.gestor && <div><div className="rotulo">Gestor imediato</div><div>{p.gestor}{p.gestor_decidido_em && ` · ${dataBR(p.gestor_decidido_em)}`}</div></div>}
      {p.aprovador && <div><div className="rotulo">Gestor do setor</div><div>{p.aprovador} · {dataBR(p.aprovado_em)}</div></div>}
      {p.satisfacao && <div><div className="rotulo">Nota de quem pediu</div><div>{p.satisfacao}/5{p.aceite_automatico && ' (automático)'}</div></div>}
      {p.prazo_desejado && <div><div className="rotulo">Para quando</div><div>{dataBR(p.prazo_desejado)}</div></div>}
    </div>
    {Object.entries(p.ligados ?? {}).map(([k, x]: any) => <p key={k}>{{ duplicado_de: 'Igual a', encaminhado_para: 'Encaminhado para', origem: 'Veio de' }[k as string]}{' '}
      <Link to={`/entregas/${x.modulo.toLowerCase()}/pedidos/${x.id}`}>{x.numero} — {x.titulo}</Link></p>)}
    <h3>Descrição</h3><p style={{ whiteSpace: 'pre-wrap' }}>{p.descricao}</p>
    {p.campos?.length > 0 && <div className="grade-dados">{p.campos.map((c: any) =>
      <div key={c.chave}><div className="rotulo">{c.rotulo}</div><div>{valorCampo(c, p.campos_valores?.[c.chave])}</div></div>)}</div>}
    {p.checklist?.length > 0 && <><h3>Checklist do setor antes de entregar</h3>
      <ul className="ti-dod">{p.checklist.map((c: any) => <li key={c.indice}><label className="check">
        <input type="checkbox" checked={c.feito} disabled={!p.pode.atender || !['NA_FILA', 'EM_ANDAMENTO'].includes(p.status)}
          onChange={e => marcar(c.indice, e.target.checked)} /> {c.item}</label></li>)}</ul></>}
    {p.parecer && <p className="muted">Parecer da triagem: {p.parecer}</p>}
    <h3>Conversa</h3>
    {p.comentarios.map((c: any) => <div key={c.id} className={`ti-msg${c.interno ? ' interno' : ''}`}><b>{c.usuario}</b> <span className="muted">{quando(c.em)}{c.interno && ' · interno'}</span><div>{c.texto}</div></div>)}
    {!p.comentarios.length && <p className="muted">Nenhum comentário ainda.</p>}
    {aberto && <Comentar podeInterno={p.sou_do_setor} onEnviar={(texto, interno) => executar(() => api(`${base}/comentarios`, { method: 'POST', body: { texto, interno } }))} />}
    <h3>Histórico</h3>
    <div className="tabela"><table><thead><tr><th>Quando</th><th>De</th><th>Para</th><th>Quem</th><th>Comentário</th></tr></thead><tbody>
      {p.historico.map((h: any, i: number) => <tr key={i}><td>{quando(h.em)}</td><td>{h.de ? SITUACAO[h.de] ?? h.de : '—'}</td><td>{SITUACAO[h.para] ?? h.para}</td>
        <td>{h.usuario}</td><td style={{ whiteSpace: 'normal' }}>{h.comentario}</td></tr>)}</tbody></table></div>
    {janela === 'decidir' && <Decidir p={p} onFechar={() => setJanela('')} onFeito={() => { setJanela(''); carregar() }} />}
    {janela === 'entregar' && <Modal titulo="Entregar" onFechar={() => setJanela('')} estreito>
      <EntregarForm onEnviar={async t => { if (await post('entregar', { texto: t }, 'Entregue: aguardando o aceite de quem pediu.')) setJanela('') }} onFechar={() => setJanela('')} />
    </Modal>}
    {janela === 'aceite' && <Modal titulo="A entrega resolveu?" onFechar={() => setJanela('')} estreito>
      <AceiteForm onEnviar={async corpo => { if (await post('aceite', corpo, corpo.aceito ? 'Obrigado pela nota!' : 'Reaberto: o setor foi avisado.')) setJanela('') }} onFechar={() => setJanela('')} />
    </Modal>}
  </>
}

function Comentar({ podeInterno, onEnviar }: { podeInterno: boolean; onEnviar: (t: string, interno: boolean) => Promise<unknown> }) {
  const [t, setT] = useState('')
  const [interno, setInterno] = useState(false)
  return <div className="form">
    <label className="span2">Comentário<textarea rows={2} value={t} onChange={e => setT(e.target.value)} /></label>
    {podeInterno && <label className="check"><input type="checkbox" checked={interno} onChange={e => setInterno(e.target.checked)} /> Interno (só o setor vê)</label>}
    <div className="botoes"><button disabled={t.trim().length < 2} onClick={async () => { await onEnviar(t, interno); setT('') }}>Comentar</button></div>
  </div>
}

function EntregarForm({ onEnviar, onFechar }: { onEnviar: (t: string) => void; onFechar: () => void }) {
  const [t, setT] = useState('')
  return <><div className="form"><label className="span2">O que foi entregue<textarea rows={3} value={t} onChange={e => setT(e.target.value)} /></label></div>
    <p className="muted">O checklist do setor precisa estar completo. Quem pediu confirma se resolveu.</p>
    <div className="botoes"><button onClick={onFechar}>Cancelar</button><button className="primario" disabled={t.trim().length < 10} onClick={() => onEnviar(t)}>Entregar</button></div></>
}

function AceiteForm({ onEnviar, onFechar }: { onEnviar: (c: any) => void; onFechar: () => void }) {
  const [aceito, setAceito] = useState<boolean | null>(null)
  const [nota, setNota] = useState(0)
  const [comentario, setComentario] = useState('')
  return <>
    <div className="botoes"><button className={aceito === true ? 'primario' : ''} onClick={() => setAceito(true)}>Sim, resolveu</button>
      <button className={aceito === false ? 'primario' : ''} onClick={() => setAceito(false)}>Não resolveu</button></div>
    {aceito && <div className="ti-estrelas">{[1, 2, 3, 4, 5].map(n => <button key={n} type="button" className={`chip${nota >= n ? ' on' : ''}`} onClick={() => setNota(n)} aria-label={`${n} de 5`}>{n}</button>)}</div>}
    <div className="form"><label className="span2">Comentário{aceito === false && ' (o que ainda falta)'}<textarea rows={2} value={comentario} onChange={e => setComentario(e.target.value)} /></label></div>
    <div className="botoes"><button onClick={onFechar}>Depois</button>
      <button className="primario" disabled={aceito === null || (aceito && !nota) || (aceito === false && comentario.trim().length < 10)}
        onClick={() => onEnviar({ aceito, satisfacao: aceito ? nota : null, comentario: comentario || null })}>Enviar</button></div>
  </>
}

function Decidir({ p, onFechar, onFeito }: { p: any; onFechar: () => void; onFeito: () => void }) {
  const [f, setF] = useState<any>({ decisao: 'APROVAR', parecer: '', criticidade: p.criticidade, urgencia: p.urgencia, modulo_destino: '', tipo_destino: '', duplicado_de_id: '' })
  const [catalogo, setCatalogo] = useState<any[]>([])
  const [erro, setErro] = useState('')
  useEffect(() => { api<any[]>(`${E}/catalogo`).then(setCatalogo).catch(() => undefined) }, [])
  const destino = catalogo.find(s => s.modulo === f.modulo_destino)
  const enviar = async () => {
    setErro('')
    const corpo: any = { decisao: f.decisao, parecer: f.parecer || null, criticidade: f.criticidade, urgencia: f.urgencia }
    if (f.decisao === 'ENCAMINHAR') Object.assign(corpo, { modulo_destino: f.modulo_destino, tipo_destino: f.tipo_destino })
    if (f.decisao === 'DUPLICADO') corpo.duplicado_de_id = Number(f.duplicado_de_id) || null
    try { await api(`${E}/${p.modulo.toLowerCase()}/pedidos/${p.id}/decidir`, { method: 'POST', body: corpo }); onFeito() } catch (e: any) { setErro(e.message) }
  }
  return <Modal titulo={`Triagem — ${p.numero}`} onFechar={onFechar} largo>
    {erro && <div className="erro">{erro}</div>}
    <div className="ti-decisoes">{[['APROVAR', 'Aprovar'], ['PEDIR_INFORMACOES', 'Pedir informações'], ['REJEITAR', 'Não aprovar'],
      ['DUPLICADO', 'É igual a outro'], ['ENCAMINHAR', 'É de outro setor']].map(([k, t]) =>
      <button key={k} type="button" className={`chip${f.decisao === k ? ' on' : ''}`} onClick={() => setF({ ...f, decisao: k })}>{t}</button>)}</div>
    <div className="form">
      <label>Impacto<select value={f.criticidade} onChange={e => setF({ ...f, criticidade: e.target.value })}>{Object.entries(CRIT).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
      <label>Urgência<select value={f.urgencia} onChange={e => setF({ ...f, urgencia: e.target.value })}>{Object.entries(URG).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
      {f.decisao === 'ENCAMINHAR' && <>
        <label>Setor<select value={f.modulo_destino} onChange={e => setF({ ...f, modulo_destino: e.target.value, tipo_destino: '' })}><option value="">Escolha…</option>
          {catalogo.filter(s => s.modulo !== p.modulo).map(s => <option key={s.modulo} value={s.modulo}>{s.nome}</option>)}</select></label>
        <label>Tipo de pedido<select value={f.tipo_destino} onChange={e => setF({ ...f, tipo_destino: e.target.value })}><option value="">Escolha…</option>
          {(destino?.tipos ?? []).map((t: any) => <option key={t.codigo} value={t.codigo}>{t.nome}</option>)}</select></label></>}
      {f.decisao === 'DUPLICADO' && <label>Número interno do pedido original (id)<input value={f.duplicado_de_id} onChange={e => setF({ ...f, duplicado_de_id: e.target.value })} /></label>}
      <label className="span2">Parecer para quem pediu{['PEDIR_INFORMACOES', 'REJEITAR'].includes(f.decisao) && ' (obrigatório)'}
        <textarea rows={3} value={f.parecer} onChange={e => setF({ ...f, parecer: e.target.value })} /></label>
    </div>
    <div className="botoes"><button onClick={onFechar}>Cancelar</button><button className="primario" onClick={enviar}>Registrar</button></div>
  </Modal>
}

// ---- quadro do setor ----------------------------------------------------------------------------------------------

const Cartao = ({ p, modulo }: { p: any; modulo: string }) => {
  const nav = useNavigate()
  return <div className="kanban-cartao ti-cartao clicavel" onClick={() => nav(`/entregas/${modulo}/pedidos/${p.id}`)}>
    <div className="muted">{p.numero} · {p.tipo_nome}</div><b>{p.titulo}</b>
    <div><Prio p={p.prioridade} /> <Sla s={p.sla?.solucao} /></div>
    <div className="muted">{p.responsavel ?? p.solicitante}</div></div>
}

export function QuadroSetor() {
  const { modulo = '' } = useParams()
  const nav = useNavigate()
  const [q, setQ] = useState<any>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`${E}/${modulo}/quadro`).then(setQ).catch(e => setErro(e.message)) }, [modulo])
  if (erro) return <div className="erro">{erro}</div>
  if (!q) return <div className="carregando">Carregando…</div>
  return <>
    <div className="topo"><h1>Triagem e quadro de entregas</h1></div>
    <h3>Triagem ({q.triagem.length})</h3>
    <div className="tabela"><table><thead><tr><th>Número</th><th>Título</th><th>Tipo</th><th>Quem pediu</th><th>Prioridade</th><th>Situação</th><th>1ª resposta</th></tr></thead>
      <tbody>{q.triagem.map((p: any) => <tr key={p.id} className="clicavel" onClick={() => nav(`/entregas/${modulo}/pedidos/${p.id}`)}>
        <td>{p.numero}</td><td style={{ whiteSpace: 'normal' }}>{p.titulo}</td><td>{p.tipo_nome}</td><td>{p.solicitante}</td><td><Prio p={p.prioridade} /></td>
        <td><Situacao s={p.status} /></td><td>{quando(p.prazo_resposta)} <Sla s={p.sla?.resposta} /></td></tr>)}</tbody></table>
      {!q.triagem.length && <div className="vazio">Nada esperando triagem.</div>}</div>
    <h3>Quadro</h3>
    <div className="kanban">{q.colunas.map((c: any) => <div key={c.status} className="kanban-coluna">
      <div className="kanban-titulo">{SITUACAO[c.status]} <span className="muted">{c.itens.length}{c.status === 'EM_ANDAMENTO' && q.wip_andamento ? ` / ${q.wip_andamento}` : ''}</span></div>
      {c.itens.map((p: any) => <Cartao key={p.id} p={p} modulo={modulo} />)}
      {!c.itens.length && <div className="vazio">—</div>}</div>)}</div>
  </>
}

export function AprovacoesSetor() {
  const { modulo = '' } = useParams()
  const [d, setD] = useState<any>(null)
  const carregar = useCallback(() => { api(`${E}/${modulo}/aprovacoes`).then(setD).catch(e => setErro(e.message)) }, [modulo])
  const { executar, setErro, Mensagens } = useMensagens(carregar)
  useEffect(carregar, [carregar])
  if (!d) return <><Mensagens /><div className="carregando">Carregando…</div></>
  const decidir = async (p: any, aprovado: boolean) => {
    const parecer = await pedirTexto(aprovado ? 'Comentário (opcional)' : 'Motivo (quem pediu vai ler)')
    if (!aprovado && !parecer) return
    executar(() => api(`${E}/${modulo}/pedidos/${p.id}/aprovacao`, { method: 'POST', body: { aprovado, parecer: parecer || null } }), `${p.numero} ${aprovado ? 'aprovado' : 'não aprovado'}.`)
  }
  return <>
    <div className="topo"><h1>Aprovações do gestor do setor</h1></div>
    <p className="muted">Quem aprova hoje: {d.aprovadores.length ? d.aprovadores.join(', ') : 'ninguém com perfil'} (e os administradores).
      Para promover ou tirar alguém, dê ou remova o perfil de gestor do setor em Segurança → Perfis; vale na hora.</p>
    <Mensagens />
    <div className="tabela"><table><thead><tr><th>Número</th><th>Título</th><th>Tipo</th><th>Quem pediu</th><th>Triagem</th><th>Prioridade</th>{d.pode_aprovar && <th></th>}</tr></thead>
      <tbody>{d.pedidos.map((p: any) => <tr key={p.id}><td><Link to={`/entregas/${modulo}/pedidos/${p.id}`}>{p.numero}</Link></td>
        <td style={{ whiteSpace: 'normal' }}>{p.titulo}</td><td>{p.tipo_nome}</td><td>{p.solicitante}</td>
        <td style={{ whiteSpace: 'normal' }}>{p.triador}{p.parecer && <div className="muted">{p.parecer}</div>}</td><td><Prio p={p.prioridade} /></td>
        {d.pode_aprovar && <td><div className="botoes">{p.minha ? <span className="muted">Pedido seu</span> : <>
          <button className="primario" onClick={() => decidir(p, true)}>Aprovar</button><button onClick={() => decidir(p, false)}>Não aprovar</button></>}</div></td>}</tr>)}</tbody></table>
      {!d.pedidos.length && <div className="vazio">Nada esperando aprovação.</div>}</div>
  </>
}

export function PainelSetor() {
  const { modulo = '' } = useParams()
  const [d, setD] = useState<any>(null)
  const [dias, setDias] = useState(30)
  useEffect(() => { api(`${E}/${modulo}/painel?dias=${dias}`).then(setD).catch(() => undefined) }, [modulo, dias])
  if (!d) return <div className="carregando">Carregando…</div>
  const barras = (o: Record<string, number>, rot: (k: string) => string = k => k) => {
    const max = Math.max(1, ...Object.values(o))
    return Object.entries(o).map(([k, v]) => <div key={k} className="ti-barra"><span>{rot(k)}</span><div><i style={{ width: `${(100 * v) / max}%` }} /></div><b>{v}</b></div>)
  }
  return <>
    <div className="topo"><h1>Painel de entregas</h1>
      <label>Período<select value={dias} onChange={e => setDias(Number(e.target.value))}>{[7, 30, 90, 365].map(n => <option key={n} value={n}>últimos {n} dias</option>)}</select></label></div>
    <div className="cards">{[['Recebidos', d.recebidos], ['Concluídos', d.concluidos], ['Abertos agora', d.abertos], ['Atrasados', d.atrasados],
      ['Entregues no prazo', d.no_prazo_pct == null ? '—' : `${d.no_prazo_pct}%`], ['Tempo médio até a entrega', d.tempo_medio_horas == null ? '—' : `${d.tempo_medio_horas} h`],
      ['Satisfação', d.satisfacao == null ? '—' : `${d.satisfacao} / 5`], ['Reabertos', d.reabertos]].map(([r, v]) =>
      <div key={r as string} className={`card kpi${r === 'Atrasados' && v ? ' alerta' : ''}`}><div className="rotulo">{r}</div><div className="valor">{v}</div></div>)}</div>
    <div className="grade-2"><div><h3>Por tipo</h3>{barras(d.por_tipo)}</div><div><h3>Abertos por situação</h3>{barras(d.por_status, k => SITUACAO[k] ?? k)}</div></div>
  </>
}

// ---- configuração do setor ----------------------------------------------------------------------------------------

export function ConfiguracaoSetor() {
  const { modulo = '' } = useParams()
  const [d, setD] = useState<any>(null)
  const [cfg, setCfg] = useState<any>(null)
  const [tipo, setTipo] = useState<any>(null)
  const carregar = useCallback(() => { api<any>(`${E}/${modulo}/configuracao`).then(x => { setD(x); setCfg(x.configuracao) }).catch(e => setErro(e.message)) }, [modulo])
  const { executar, setErro, Mensagens } = useMensagens(carregar)
  useEffect(carregar, [carregar])
  if (!d) return <><Mensagens /><div className="carregando">Carregando…</div></>
  const salvarTipo = () => executar(async () => {
    const corpo = { ...tipo, sla_resposta_horas: Number(tipo.sla_resposta_horas), sla_solucao_horas: Number(tipo.sla_solucao_horas), ordem: Number(tipo.ordem) || 0,
      checklist: String(tipo.checklist_texto).split('\n').map((x: string) => x.trim()).filter(Boolean),
      campos: tipo.campos.map((c: any) => ({ ...c, opcoes: c.tipo === 'opcao' ? String(c.opcoes_texto ?? (c.opcoes || []).join(', ')).split(',').map((x: string) => x.trim()).filter(Boolean) : [] })) }
    delete corpo.checklist_texto
    await api(`${E}/${modulo}/tipos/${corpo.codigo}`, { method: 'PUT', body: corpo })
    setTipo(null)
  }, 'Tipo salvo.')
  return <>
    <div className="topo"><h1>Configuração das entregas — {d.setor}</h1></div>
    <Mensagens />
    <p className="muted">Perfis para dar às pessoas em Segurança → Perfis: {d.perfis.join(' (atendente) e ')} (gestor do setor: aprova e configura).</p>
    <div className="form">
      <label>Limite de pedidos em andamento<input type="number" min={0} value={cfg.wip_andamento} disabled={!d.pode_alterar} onChange={e => setCfg({ ...cfg, wip_andamento: Number(e.target.value) })} /></label>
      <label>Dias para o aceite automático<input type="number" min={1} value={cfg.dias_aceite_automatico} disabled={!d.pode_alterar} onChange={e => setCfg({ ...cfg, dias_aceite_automatico: Number(e.target.value) })} /></label>
      <label className="span2">Orientação para quem vai pedir<textarea rows={2} value={cfg.orientacao ?? ''} disabled={!d.pode_alterar} onChange={e => setCfg({ ...cfg, orientacao: e.target.value })} /></label>
    </div>
    {d.pode_alterar && <div className="botoes"><button className="primario" onClick={() => executar(() => api(`${E}/${modulo}/configuracao`, { method: 'PUT', body: cfg }), 'Configuração salva.')}>Salvar</button></div>}
    <h3>Tipos de pedido</h3>
    {d.pode_alterar && <div className="botoes"><button onClick={() => setTipo({ codigo: '', nome: '', ajuda: '', exige_gestor: false, exige_aprovacao: false, sla_resposta_horas: 8, sla_solucao_horas: 72, campos: [], checklist_texto: '', ativo: true, ordem: d.tipos.length + 1, novo: true })}>Novo tipo</button></div>}
    <div className="tabela"><table><thead><tr><th>Tipo</th><th>Prazos (h)</th><th>Gestor imediato</th><th>Gestor do setor</th><th>Campos</th><th>Checklist</th><th>Ativo</th></tr></thead>
      <tbody>{d.tipos.map((t: any) => <tr key={t.codigo} className={d.pode_alterar ? 'clicavel' : ''} onClick={() => d.pode_alterar && setTipo({ ...t, checklist_texto: (t.checklist || []).join('\n') })}>
        <td>{t.nome}<div className="muted">{t.codigo}</div></td><td>{t.sla_resposta_horas} / {t.sla_solucao_horas}</td><td>{t.exige_gestor ? 'Sim' : 'Não'}</td>
        <td>{t.exige_aprovacao ? 'Sim' : 'Não'}</td><td>{(t.campos || []).length}</td><td>{(t.checklist || []).length}</td><td>{t.ativo ? 'Sim' : 'Não'}</td></tr>)}</tbody></table></div>
    {tipo && <Modal titulo={tipo.novo ? 'Novo tipo de pedido' : `Tipo ${tipo.nome}`} onFechar={() => setTipo(null)} largo>
      <div className="form">
        <label>Código<input value={tipo.codigo} disabled={!tipo.novo} onChange={e => setTipo({ ...tipo, codigo: e.target.value.toUpperCase().replace(/[^A-Z0-9_]/g, '') })} /></label>
        <label>Nome<input value={tipo.nome} onChange={e => setTipo({ ...tipo, nome: e.target.value })} /></label>
        <label className="span2">Ajuda<input value={tipo.ajuda ?? ''} onChange={e => setTipo({ ...tipo, ajuda: e.target.value })} /></label>
        <label>Prazo de 1ª resposta (h)<input type="number" min={1} value={tipo.sla_resposta_horas} onChange={e => setTipo({ ...tipo, sla_resposta_horas: e.target.value })} /></label>
        <label>Prazo de solução (h)<input type="number" min={1} value={tipo.sla_solucao_horas} onChange={e => setTipo({ ...tipo, sla_solucao_horas: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={tipo.exige_gestor} onChange={e => setTipo({ ...tipo, exige_gestor: e.target.checked })} /> Passa pelo gestor imediato de quem pede</label>
        <label className="check"><input type="checkbox" checked={tipo.exige_aprovacao} onChange={e => setTipo({ ...tipo, exige_aprovacao: e.target.checked })} /> Precisa da aprovação do gestor do setor</label>
        <label className="check"><input type="checkbox" checked={tipo.ativo} onChange={e => setTipo({ ...tipo, ativo: e.target.checked })} /> Ativo</label>
        <label className="span2">Checklist antes de entregar (um item por linha)<textarea rows={4} value={tipo.checklist_texto} onChange={e => setTipo({ ...tipo, checklist_texto: e.target.value })} /></label>
      </div>
      <h4>Campos do pedido</h4>
      {tipo.campos.map((c: any, i: number) => <div key={i} className="form">
        <label>Chave<input value={c.chave} onChange={e => { const cs = [...tipo.campos]; cs[i] = { ...c, chave: e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, '') }; setTipo({ ...tipo, campos: cs }) }} /></label>
        <label>Rótulo<input value={c.rotulo} onChange={e => { const cs = [...tipo.campos]; cs[i] = { ...c, rotulo: e.target.value }; setTipo({ ...tipo, campos: cs }) }} /></label>
        <label>Tipo<select value={c.tipo} onChange={e => { const cs = [...tipo.campos]; cs[i] = { ...c, tipo: e.target.value }; setTipo({ ...tipo, campos: cs }) }}>
          {['texto', 'texto_longo', 'numero', 'valor', 'data', 'opcao'].map(x => <option key={x}>{x}</option>)}</select></label>
        {c.tipo === 'opcao' && <label>Opções (separadas por vírgula)<input value={c.opcoes_texto ?? (c.opcoes || []).join(', ')} onChange={e => { const cs = [...tipo.campos]; cs[i] = { ...c, opcoes_texto: e.target.value }; setTipo({ ...tipo, campos: cs }) }} /></label>}
        <label className="check"><input type="checkbox" checked={c.obrigatorio} onChange={e => { const cs = [...tipo.campos]; cs[i] = { ...c, obrigatorio: e.target.checked }; setTipo({ ...tipo, campos: cs }) }} /> Obrigatório</label>
        <button onClick={() => setTipo({ ...tipo, campos: tipo.campos.filter((_: any, j: number) => j !== i) })}>Tirar</button>
      </div>)}
      <div className="botoes"><button onClick={() => setTipo({ ...tipo, campos: [...tipo.campos, { chave: '', rotulo: '', tipo: 'texto', obrigatorio: true, opcoes: [] }] })}>Mais um campo</button></div>
      <div className="botoes"><button onClick={() => setTipo(null)}>Cancelar</button><button className="primario" onClick={salvarTipo}>Salvar tipo</button></div>
    </Modal>}
  </>
}
