import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, dataBR } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

// claude-2 — V10 pacote E: classificação de documentos (AUT-066), incidentes de integração (F27) e abertura por QR (V10-DOC-04).

const quando = (v?: string | null) => v ? `${dataBR(v)} ${v.slice(11, 16)}` : '—'

// ---- AUT-066: regras de classificação e fila "a classificar" ---------------------------------------------------

export function ClassificacaoDocumentos() {
  const { pode } = useAuth()
  const [regras, setRegras] = useState<any[]>([])
  const [fila, setFila] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [tipos, setTipos] = useState<Record<number, string>>({})
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>('/documentos-v10/regras-classificacao').then(setRegras).catch(e => setErro(e.message))
    api<any[]>('/documentos-v10/a-classificar').then(setFila).catch(e => setErro(e.message))
  }, [])
  useEffect(carregar, [carregar])
  const tentar = async (f: () => Promise<unknown>, depois?: () => void) => { try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) } }
  const salvar = () => tentar(() => api('/documentos-v10/regras-classificacao', { body: {
    padrao_nome: form.padrao_nome || null, mime: form.mime || null, area: form.area || null, tipo_sugerido: form.tipo_sugerido } }), () => { setForm(null); carregar() })
  const ativar = (r: any) => tentar(() => api(`/documentos-v10/regras-classificacao/${r.id}/ativa?valor=${!r.ativa}`, { method: 'PUT' }), carregar)
  const confirmar = (d: any, tipo: string | null) => tentar(() => api(`/documentos-v10/${d.id}/confirmar-tipo`, { body: { tipo } }), carregar)
  return <>
    <div className="topo"><h1>Classificação de documentos</h1>
      {pode('DOC_DOCUMENTOS', 'incluir') && <button className="primario" onClick={() => { setErro(''); setForm({ padrao_nome: '', mime: '', area: '', tipo_sugerido: '' }) }}>Nova regra</button>}</div>
    <p className="muted">Ao enviar um arquivo, o sistema sugere o tipo pela primeira regra que combina (trecho do nome, tipo de arquivo ou área). Sem regra, o documento entra na fila abaixo e uma pessoa confirma o tipo. Nada é classificado por leitura do conteúdo.</p>
    {erro && !form && <div className="erro">{erro}</div>}
    <h2>Documentos a classificar</h2>
    <div className="tabela"><table>
      <thead><tr><th>Documento</th><th>Tipo atual</th><th>Sugestão</th><th>Confirmar tipo</th></tr></thead>
      <tbody>{fila.map(d => <tr key={d.id}>
        <td><Link to={`/documentos/${d.id}`}>{d.titulo}</Link></td><td>{d.tipo ?? '—'}</td><td>{d.tipo_sugerido ?? '—'}</td>
        <td className="acoes">
          {d.tipo_sugerido && <button className="pequeno primario" onClick={() => confirmar(d, null)}>Aceitar sugestão</button>}
          {pode('DOC_DOCUMENTOS', 'alterar') && <><input style={{ width: 140 }} placeholder="outro tipo" value={tipos[d.id] ?? ''} onChange={e => setTipos({ ...tipos, [d.id]: e.target.value })} />
            <button className="pequeno" disabled={!(tipos[d.id] ?? '').trim()} onClick={() => confirmar(d, tipos[d.id].trim())}>Definir</button></>}
        </td></tr>)}</tbody></table>
      {fila.length === 0 && <div className="vazio">Nenhum documento aguardando classificação.</div>}</div>
    <h2 style={{ marginTop: 16 }}>Regras</h2>
    <div className="tabela"><table>
      <thead><tr><th>Trecho do nome</th><th>Tipo de arquivo</th><th>Área</th><th>Tipo sugerido</th><th>Situação</th><th /></tr></thead>
      <tbody>{regras.map(r => <tr key={r.id}><td>{r.padrao_nome ?? '—'}</td><td>{r.mime ?? '—'}</td><td>{r.area ?? '—'}</td><td>{r.tipo_sugerido}</td>
        <td><span className={`status ${r.ativa ? 'FATURADO' : 'CANCELADO'}`}>{r.ativa ? 'Ativa' : 'Inativa'}</span></td>
        <td className="acoes">{pode('DOC_DOCUMENTOS', 'alterar') && <button className="pequeno" onClick={() => ativar(r)}>{r.ativa ? 'Desativar' : 'Ativar'}</button>}</td></tr>)}</tbody></table>
      {regras.length === 0 && <div className="vazio">Nenhuma regra cadastrada.</div>}</div>
    {form && <Modal titulo="Nova regra de classificação" onFechar={() => setForm(null)}>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Informe ao menos um critério.</p>
      <div className="form">
        <label className="span2">Trecho do nome do arquivo<input value={form.padrao_nome} onChange={e => setForm({ ...form, padrao_nome: e.target.value })} placeholder="ex.: NF_" /></label>
        <label className="span2">Tipo de arquivo (MIME)<input value={form.mime} onChange={e => setForm({ ...form, mime: e.target.value })} placeholder="ex.: application/pdf" /></label>
        <label className="span2">Área<input value={form.area} onChange={e => setForm({ ...form, area: e.target.value })} /></label>
        <label className="span2">Tipo sugerido<input required value={form.tipo_sugerido} onChange={e => setForm({ ...form, tipo_sugerido: e.target.value })} /></label>
      </div>
      <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" disabled={form.tipo_sugerido.trim().length < 2} onClick={salvar}>Salvar</button></div>
    </Modal>}
  </>
}

// ---- F27: incidentes de integração ----------------------------------------------------------------------------

const CLASSES = ['TIMEOUT', 'REJEICAO', 'DUPLICIDADE', 'DADO_INVALIDO', 'INDISPONIBILIDADE', 'OUTRO']

export function IncidentesIntegracao() {
  const { pode } = useAuth()
  const [abertos, setAbertos] = useState(true)
  const [lista, setLista] = useState<any[]>([])
  const [novo, setNovo] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`/integracoes/incidentes?abertos=${abertos}`).then(setLista).catch(e => setErro(e.message)) }, [abertos])
  useEffect(carregar, [carregar])
  const tentar = async (f: () => Promise<unknown>, depois?: () => void) => { try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) } }
  const operar = pode('INT_MONITOR', 'reprocessar')
  const consultar = (i: any) => tentar(() => api(`/integracoes/incidentes/${i.id}/consultar-destino`, { body: {} }), carregar)
  const classificar = (i: any, classificacao: string) => tentar(() => api(`/integracoes/incidentes/${i.id}/classificar`, { body: { classificacao } }), carregar)
  const fechar = async (i: any) => {
    const m = await pedirTexto(i.resultado_consulta === 'RECEBIDO' ? 'O destino já recebeu. Como foi resolvido?' : 'Como foi resolvido?')
    if (m) tentar(() => api(`/integracoes/incidentes/${i.id}/fechar`, { body: { resolucao: m } }), carregar)
  }
  const salvar = () => tentar(() => api('/integracoes/incidentes', { body: { ...novo, origem_id: Number(novo.origem_id) } }), () => { setNovo(null); carregar() })
  return <>
    <div className="topo"><h1>Incidentes de integração</h1>
      {operar && <button className="primario" onClick={() => { setErro(''); setNovo({ integracao: '', origem_tipo: 'OPERACAO', origem_id: '', descricao: '', classificacao: 'OUTRO', timeout: false }) }}>Abrir incidente</button>}</div>
    <p className="muted">Quando a chamada ao destino expira (timeout), o resultado é indeterminado: o destino pode ter recebido. Consulte o status no destino antes de reprocessar. Se ele já recebeu, o reenvio é bloqueado e o incidente é fechado com a resolução. A consulta é simulada enquanto não houver conector real configurado para o destino.</p>
    <div className="filtros"><label className="check"><input type="checkbox" checked={abertos} onChange={e => setAbertos(e.target.checked)} />Só os abertos</label></div>
    {erro && !novo && <div className="erro">{erro}</div>}
    <div className="tabela"><table>
      <thead><tr><th>Nº</th><th>Integração</th><th>Origem</th><th>Classificação</th><th>Situação</th><th>Consulta ao destino</th><th>Descrição</th><th /></tr></thead>
      <tbody>{lista.map(i => <tr key={i.id}>
        <td>{i.id}</td><td>{i.integracao}</td><td>{i.origem_tipo} #{i.origem_id}</td>
        <td>{operar && i.estado !== 'FECHADO' ? <select value={i.classificacao} onChange={e => classificar(i, e.target.value)}>{CLASSES.map(c => <option key={c} value={c}>{rotuloCodigo(c)}</option>)}</select> : rotuloCodigo(i.classificacao)}</td>
        <td><span className={`status ${i.estado === 'FECHADO' ? 'FATURADO' : i.estado === 'INDETERMINADO' ? 'CANCELADO' : 'ABERTO'}`}>{rotuloCodigo(i.estado)}</span></td>
        <td>{i.resultado_consulta ? <>{rotuloCodigo(i.resultado_consulta)}<br /><small className="muted">{quando(i.consultado_em)} · {i.detalhe_consulta}</small></> : '—'}</td>
        <td>{i.descricao}{i.resolucao && <><br /><small className="muted">Resolução: {i.resolucao}</small></>}</td>
        <td className="acoes">{operar && i.estado !== 'FECHADO' && <>
          <button className="pequeno primario" onClick={() => consultar(i)}>Consultar destino</button>
          <button className="pequeno" onClick={() => fechar(i)}>Fechar</button></>}</td></tr>)}</tbody></table>
      {lista.length === 0 && <div className="vazio">Nenhum incidente.</div>}</div>
    {novo && <Modal titulo="Abrir incidente" onFechar={() => setNovo(null)}>
      {erro && <div className="erro">{erro}</div>}
      <div className="form">
        <label className="span2">Integração<input value={novo.integracao} onChange={e => setNovo({ ...novo, integracao: e.target.value })} /></label>
        <label>Origem<input value={novo.origem_tipo} onChange={e => setNovo({ ...novo, origem_tipo: e.target.value })} /></label>
        <label>Nº da origem<input type="number" value={novo.origem_id} onChange={e => setNovo({ ...novo, origem_id: e.target.value })} /></label>
        <label className="span2">Classificação<select value={novo.classificacao} onChange={e => setNovo({ ...novo, classificacao: e.target.value })}>{CLASSES.map(c => <option key={c} value={c}>{rotuloCodigo(c)}</option>)}</select></label>
        <label className="span2">Descrição<input value={novo.descricao} onChange={e => setNovo({ ...novo, descricao: e.target.value })} /></label>
        <label className="check span2"><input type="checkbox" checked={novo.timeout} onChange={e => setNovo({ ...novo, timeout: e.target.checked })} />Foi timeout (resultado indeterminado)</label>
      </div>
      <div className="botoes"><button onClick={() => setNovo(null)}>Cancelar</button><button className="primario" disabled={!novo.integracao || !novo.origem_id} onClick={salvar}>Abrir</button></div>
    </Modal>}
  </>
}

// ---- V10-DOC-04: abertura pelo QR (/p/:codigo) ----------------------------------------------------------------

export function AbrirPorQr() {
  const { codigo } = useParams()
  const [r, setR] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  const [feedback, setFeedback] = useState('')
  useEffect(() => { api(`/p/${codigo}`).then(setR).catch(e => setErro(e.message)) }, [codigo])
  const enviar = async () => {
    try { setErro(''); await api(`/p/${codigo}/feedback`, { body: { mensagem: feedback } }); setFeedback(''); setMsg('Obrigado: o responsável pelo documento foi avisado.') } catch (e: any) { setErro(e.message) }
  }
  return <>
    <div className="topo"><h1>Procedimento</h1></div>
    {erro && <div className="erro">{erro}</div>}
    {r && (r.vigente ? <div className="card">
      <h2>{r.titulo}</h2>
      {r.mensagem && <div className="aviso">{r.mensagem}</div>}
      <p>Versão vigente {r.versao}{r.arquivo ? ` · ${r.arquivo}` : ''}. Sua ciência desta versão foi registrada.</p>
      <p><Link to={`/documentos/${r.documento_id}`}>Abrir o documento</Link></p>
    </div> : <div className="aviso">{r.mensagem}</div>)}
    {r && <div className="card" style={{ marginTop: 12 }}>
      <h2>Algo errado ou desatualizado?</h2>
      {msg && <div className="aviso">{msg}</div>}
      <div className="form"><label className="span4">Conte em poucas palavras<input value={feedback} onChange={e => setFeedback(e.target.value)} maxLength={255} /></label></div>
      <div className="botoes"><button className="primario" disabled={feedback.trim().length < 3} onClick={enviar}>Enviar</button></div>
    </div>}
  </>
}
