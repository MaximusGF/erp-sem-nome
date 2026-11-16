import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, dataBR } from '../api'
import { useAuth } from '../auth'
import Modal from './Modal'

// claude-2 — V10 pacote E: V10-DOC-04 (procedimento vigente), QR de documento/equipamento e AUT-054 (comprovantes do lançamento).

type Vigente = { vinculo_id: number; codigo: string; documento_id: number; titulo: string; versao: number; etapa: string | null }

/** Faixa "procedimento vigente" de uma tela operacional: só a versão publicada; some se não há vínculo ou o usuário não vê documentos. */
export function ProcedimentoVigente({ entidade, entidadeId, etapa }: { entidade: string; entidadeId?: number | string | null; etapa?: string }) {
  const { pode } = useAuth()
  const [itens, setItens] = useState<Vigente[]>([])
  const [qr, setQr] = useState<Vigente | null>(null)
  const id = entidadeId ? Number(entidadeId) : 0
  useEffect(() => {
    setItens([])
    if (!id || !pode('DOC_DOCUMENTOS')) return
    api<Vigente[]>(`/documentos-v10/vigente?entidade=${entidade}&entidade_id=${id}${etapa ? `&etapa=${encodeURIComponent(etapa)}` : ''}`)
      .then(setItens).catch(() => setItens([]))
  }, [entidade, id, etapa])
  if (itens.length === 0) return null
  return <div className="aviso procedimento-vigente" role="note">
    <strong>Procedimento vigente</strong>
    <ul style={{ margin: '4px 0 0', paddingLeft: 18 }}>{itens.map(i => <li key={i.vinculo_id}>
      <Link to={`/p/${i.codigo}`}>{i.titulo}</Link> · versão {i.versao}{i.etapa ? ` · ${i.etapa}` : ''}{' '}
      <button className="pequeno" onClick={() => setQr(i)}>QR</button></li>)}</ul>
    {qr && <Modal titulo={`QR · ${qr.titulo}`} onFechar={() => setQr(null)}><CodigoQr codigo={qr.codigo} /></Modal>}
  </div>
}

/** O link do QR (a leitura do código usa a câmera do celular, que abre o endereço); aqui mostramos o endereço e uma imagem de QR gerada pelo navegador, quando disponível. */
export function CodigoQr({ codigo }: { codigo: string }) {
  const url = `${window.location.origin}/p/${codigo}`
  return <div>
    <p>Aponte a câmera para o QR impresso na máquina, no equipamento ou no posto de trabalho. O endereço abre sempre a versão publicada em vigor.</p>
    <p><code style={{ overflowWrap: 'anywhere' }}>{url}</code></p>
    <div className="botoes"><button onClick={() => navigator.clipboard?.writeText(url)}>Copiar endereço</button><button onClick={() => window.print()}>Imprimir</button></div>
  </div>
}

/** Liga um documento da biblioteca a uma entidade (equipamento, OS, posto) e gera o código do QR. */
export function VincularQr({ entidade, entidadeId, rotulo = 'QR de procedimento' }: { entidade: string; entidadeId: number; rotulo?: string }) {
  const { pode } = useAuth()
  const [aberto, setAberto] = useState(false)
  const [docs, setDocs] = useState<any[]>([])
  const [q, setQ] = useState('')
  const [doc, setDoc] = useState('')
  const [etapa, setEtapa] = useState('')
  const [erro, setErro] = useState('')
  const [codigo, setCodigo] = useState('')
  useEffect(() => { if (aberto) api<any[]>(`/documentos?q=${encodeURIComponent(q)}&estado=PUBLICADO`).then(setDocs).catch(() => setDocs([])) }, [aberto, q])
  if (!pode('DOC_DOCUMENTOS', 'alterar')) return null
  const criar = async () => {
    setErro('')
    try { const r = await api('/documentos-v10/vinculos', { body: { documento_id: Number(doc), entidade, entidade_id: entidadeId, etapa: etapa || null } }); setCodigo(r.codigo) }
    catch (e: any) { setErro(e.message) }
  }
  return <>
    <button onClick={() => { setAberto(true); setCodigo('') }}>{rotulo}</button>
    {aberto && <Modal titulo={rotulo} onFechar={() => setAberto(false)}>
      {erro && <div className="erro">{erro}</div>}
      {codigo ? <CodigoQr codigo={codigo} /> : <>
        <div className="form">
          <label className="span2">Buscar documento<input value={q} onChange={e => setQ(e.target.value)} placeholder="título, tag ou tipo" /></label>
          <label className="span2">Documento publicado<select value={doc} onChange={e => setDoc(e.target.value)}><option value="" />
            {docs.filter(d => d.versao_publicada).map(d => <option key={d.id} value={d.id}>{d.titulo} (v{d.versao_publicada})</option>)}</select></label>
          <label className="span2">Etapa (opcional)<input value={etapa} onChange={e => setEtapa(e.target.value)} /></label>
        </div>
        <div className="botoes"><button onClick={() => setAberto(false)}>Cancelar</button><button className="primario" disabled={!doc} onClick={criar}>Gerar QR</button></div>
      </>}
    </Modal>}
  </>
}

/** AUT-054: comprovantes de um lançamento contábil (documentos com origem LANCAMENTO) e ligação de um documento existente. */
export function ComprovantesLancamento({ lancamentoId, data }: { lancamentoId: number; data: string }) {
  const { pode } = useAuth()
  const [docs, setDocs] = useState<any[] | null>(null)
  const [aberto, setAberto] = useState(false)
  const [lista, setLista] = useState<any[]>([])
  const [q, setQ] = useState('')
  const [escolhido, setEscolhido] = useState('')
  const [erro, setErro] = useState('')
  const carregar = () => api<any>(`/contabil/fechamento/${data.slice(0, 7)}/dossie`)
    .then(d => setDocs(d.itens.find((i: any) => i.lancamento_id === lancamentoId)?.documentos ?? [])).catch(() => setDocs(null))
  useEffect(() => { carregar() }, [lancamentoId])
  useEffect(() => { if (aberto) api<any[]>(`/documentos?q=${encodeURIComponent(q)}`).then(setLista).catch(() => setLista([])) }, [aberto, q])
  if (docs === null) return null
  const ligar = async () => {
    setErro('')
    try { await api(`/documentos-v10/${escolhido}/origem`, { method: 'PUT', body: { entidade_origem: 'LANCAMENTO', registro_id: lancamentoId } }); setAberto(false); setEscolhido(''); carregar() }
    catch (e: any) { setErro(e.message) }
  }
  return <div onClick={e => e.stopPropagation()}>
    <strong>Comprovantes</strong>{' '}
    {docs.length === 0 ? <span className="muted">nenhum documento ligado</span>
      : docs.map((d, i) => <span key={d.id}>{i > 0 && ' · '}<Link to={`/documentos/${d.id}`}>{d.titulo}</Link></span>)}
    {pode('DOC_DOCUMENTOS', 'alterar') && <> <button className="pequeno" onClick={() => setAberto(true)}>Ligar documento</button></>}
    {aberto && <Modal titulo="Ligar documento ao lançamento" onFechar={() => setAberto(false)}>
      {erro && <div className="erro">{erro}</div>}
      <div className="form">
        <label className="span2">Buscar<input value={q} onChange={e => setQ(e.target.value)} /></label>
        <label className="span2">Documento<select value={escolhido} onChange={e => setEscolhido(e.target.value)}><option value="" />
          {lista.map(d => <option key={d.id} value={d.id}>{d.titulo} · {d.tipo ?? 'sem tipo'} · {dataBR(d.criado_em)}</option>)}</select></label>
      </div>
      <div className="botoes"><button onClick={() => setAberto(false)}>Cancelar</button><button className="primario" disabled={!escolhido} onClick={ligar}>Ligar</button></div>
    </Modal>}
  </div>
}
