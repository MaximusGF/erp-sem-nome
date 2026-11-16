// claude-2 — V10 pacote D: Meu ponto (marcações, espelho e justificativas), fila do DP, caixa única e central de avisos.
import { useCallback, useEffect, useState } from 'react'
import { api, dataBR, getColigada, getFilial, getToken, hoje } from '../api'
import Modal from '../components/Modal'
import { rotuloCodigo } from '../rotulos'

const hora = (s?: string | null) => (s ? s.slice(11, 16) : '')
const TIPOS_JUST = [['ESQUECIMENTO', 'Esqueci de marcar'], ['AUSENCIA', 'Ausência'], ['INCONSISTENCIA', 'Marcação incorreta'], ['OUTROS', 'Outros']]

async function enviarArquivo(path: string, arquivo: File) {
  const fd = new FormData(); fd.append('arquivo', arquivo)
  return api(path, { form: fd })
}

// ---- Meu ponto: só do próprio colaborador, somente leitura; divergência abre a justificativa -----------------------
export function MeuPonto() {
  const [inicio, setInicio] = useState(hoje(-29))
  const [fim, setFim] = useState(hoje())
  const [esp, setEsp] = useState<any | null>(null)
  const [justs, setJusts] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api(`/folha/portal/espelho?inicio=${inicio}&fim=${fim}`).then(d => { setEsp(d); setErro('') }).catch(e => setErro(e.message))
    api<any[]>('/folha/portal/justificativas').then(setJusts).catch(() => undefined)
  }, [inicio, fim])
  useEffect(() => { carregar() }, [carregar])
  const salvar = async (enviar: boolean) => {
    try {
      const j: any = await api('/folha/portal/justificativas', { body: {
        tipo: form.tipo, data: form.data, motivo: form.motivo, ocorrencia_id: form.ocorrencia_id ?? null, enviar: false,
        hora_marcacao: form.tipo === 'ESQUECIMENTO' && form.hora ? `${form.data}T${form.hora}:00` : null } })
      if (form.arquivo) await enviarArquivo(`/folha/portal/justificativas/${j.id}/anexos`, form.arquivo)
      if (enviar) await api(`/folha/portal/justificativas/${j.id}/enviar`, { method: 'POST' })
      setForm(null); carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const acao = async (j: any, a: 'enviar' | 'cancelar') => { try { await api(`/folha/portal/justificativas/${j.id}/${a}`, { method: 'POST' }); carregar() } catch (e: any) { setErro(e.message) } }
  return <>
    <div className="topo"><h1>Meu ponto</h1></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros">
      <label>De <input type="date" value={inicio} onChange={e => setInicio(e.target.value)} /></label>
      <label>Até <input type="date" value={fim} onChange={e => setFim(e.target.value)} /></label>
    </div>
    <p className="muted">Somente leitura: a marcação original do relógio nunca é alterada. Se algo estiver errado, informe a divergência.</p>
    <div className="tabela"><table>
      <thead><tr><th>Dia</th><th>Marcações</th><th>Ocorrências</th><th></th></tr></thead>
      <tbody>{(esp?.dias ?? []).map((d: any) => (
        <tr key={d.data}><td>{dataBR(d.data)}</td>
          <td>{d.marcacoes.filter((m: any) => !m.desconsiderada).map((m: any) => hora(m.data_hora) + (m.nsr ? ` (NSR ${m.nsr})` : '')).join(' · ') || '—'}</td>
          <td>{d.ocorrencias.map((o: any) => rotuloCodigo(o.tipo) + (o.abonada ? ' (abonada)' : '')).join(', ')}</td>
          <td className="acoes"><button className="pequeno" onClick={() => setForm({ tipo: 'INCONSISTENCIA', data: d.data, motivo: '', ocorrencia_id: d.ocorrencias[0]?.id })}>Informar divergência</button></td></tr>
      ))}</tbody>
    </table></div>
    <h2>Minhas justificativas</h2>
    <div className="tabela"><table>
      <thead><tr><th>Dia</th><th>Tipo</th><th>Situação</th><th>Resposta do DP</th><th></th></tr></thead>
      <tbody>{justs.map(j => (
        <tr key={j.id}><td>{dataBR(j.data)}</td><td>{rotuloCodigo(j.tipo)}</td><td><span className="status">{rotuloCodigo(j.estado)}</span></td><td>{j.resposta}</td>
          <td className="acoes">
            {['RASCUNHO', 'COMPLEMENTACAO'].includes(j.estado) && <button className="pequeno" onClick={() => acao(j, 'enviar')}>Enviar</button>}
            {['RASCUNHO', 'ENVIADA', 'COMPLEMENTACAO'].includes(j.estado) && <button className="pequeno" onClick={() => acao(j, 'cancelar')}>Cancelar</button>}
          </td></tr>
      ))}</tbody>
    </table>{justs.length === 0 && <div className="vazio">Nenhuma justificativa.</div>}</div>
    {form && <Modal titulo="Justificar ponto" onFechar={() => setForm(null)}>
      <div className="campos">
        <label>Tipo <select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}>{TIPOS_JUST.map(([v, r]) => <option key={v} value={v}>{r}</option>)}</select></label>
        <label>Dia <input type="date" value={form.data} onChange={e => setForm({ ...form, data: e.target.value })} /></label>
        {form.tipo === 'ESQUECIMENTO' && <label>Horário que faltou <input type="time" value={form.hora ?? ''} onChange={e => setForm({ ...form, hora: e.target.value })} /></label>}
        <label>Motivo <textarea rows={3} value={form.motivo} onChange={e => setForm({ ...form, motivo: e.target.value })} /></label>
        <label>Anexo (atestado, comprovante) <input type="file" onChange={e => setForm({ ...form, arquivo: e.target.files?.[0] ?? null })} /></label>
      </div>
      <div className="botoes"><button onClick={() => salvar(false)}>Salvar rascunho</button><button className="primario" onClick={() => salvar(true)}>Enviar ao DP</button></div>
    </Modal>}
  </>
}

// ---- Fila do DP -------------------------------------------------------------------------------------------------------
export function JustificativasPonto() {
  const [lista, setLista] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/folha/ponto/justificativas').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(() => { carregar() }, [carregar])
  const decidir = async (j: any, acao: string) => {
    let resposta: string | null = null
    if (acao !== 'ANALISAR') { resposta = window.prompt('Resposta ao colaborador'); if (!resposta) return }
    try { await api(`/folha/ponto/justificativas/${j.id}/decidir`, { body: { acao, resposta } }); carregar() } catch (e: any) { setErro(e.message) }
  }
  return <>
    <div className="topo"><h1>Justificativas de ponto</h1></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="tabela"><table>
      <thead><tr><th>Colaborador</th><th>Dia</th><th>Tipo</th><th>Motivo</th><th>Anexos</th><th>Situação</th><th></th></tr></thead>
      <tbody>{lista.map(j => (
        <tr key={j.id}><td>{j.funcionario}</td><td>{dataBR(j.data)}</td><td>{rotuloCodigo(j.tipo)}</td><td>{j.motivo}</td>
          <td>{j.anexos.map((a: any) => <a key={a.id} href={`/api/folha/justificativas-anexos/${a.id}/arquivo`} target="_blank" rel="noreferrer">{a.nome} </a>)}</td>
          <td><span className="status">{rotuloCodigo(j.estado)}</span></td>
          <td className="acoes">{['ENVIADA', 'EM_ANALISE'].includes(j.estado) && <>
            <button className="pequeno" onClick={() => decidir(j, 'ANALISAR')}>Analisar</button>
            <button className="pequeno" onClick={() => decidir(j, 'COMPLEMENTAR')}>Pedir complemento</button>
            <button className="pequeno" onClick={() => decidir(j, 'DEFERIR')}>Deferir</button>
            <button className="pequeno" onClick={() => decidir(j, 'INDEFERIR')}>Indeferir</button></>}</td></tr>
      ))}</tbody>
    </table>{lista.length === 0 && <div className="vazio">Nada para tratar.</div>}</div>
  </>
}

// ---- Caixa única -------------------------------------------------------------------------------------------------------
export function CaixaUnica() {
  const [cx, setCx] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api('/workflow/caixa').then(setCx).catch(e => setErro(e.message)) }, [])
  return <>
    <div className="topo"><h1>Minha caixa</h1></div>
    {erro && <div className="erro">{erro}</div>}
    {cx && <>
      <p className="muted">{cx.total} pendência(s): {Object.entries(cx.por_tipo).map(([t, n]) => `${rotuloCodigo(t)} ${n}`).join(' · ') || 'nada pendente'}.
        {cx.modulos_indisponiveis.length > 0 && ` Indisponível agora: ${cx.modulos_indisponiveis.join(', ')}.`}</p>
      <div className="tabela"><table>
        <thead><tr><th>Origem</th><th>O que fazer</th><th>Prazo</th><th></th></tr></thead>
        <tbody>{cx.itens.map((i: any) => (
          <tr key={`${i.tipo}-${i.ref}`} className={i.vencida ? 'vencido' : undefined}><td>{rotuloCodigo(i.tipo)}</td><td>{i.titulo}</td><td>{dataBR(i.prazo)}</td>
            <td className="acoes"><a className="pequeno" href={i.link}>Abrir</a></td></tr>
        ))}</tbody>
      </table>{cx.itens.length === 0 && <div className="vazio">Caixa vazia.</div>}</div>
    </>}
  </>
}

// ---- Central de avisos -------------------------------------------------------------------------------------------------
export function CentralAvisos() {
  const [d, setD] = useState<any | null>(null)
  const [sev, setSev] = useState('')
  const [prefs, setPrefs] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api(`/workflow/notificacoes?limite=200${sev ? `&severidade=${sev}` : ''}`).then(setD).catch(e => setErro(e.message))
    api<any[]>('/workflow/notificacoes/preferencias').then(setPrefs).catch(() => undefined)
  }, [sev])
  useEffect(() => { carregar() }, [carregar])
  const abrir = async (n: any) => { // V10-MEU-08: o servidor reconfere a permissão antes de abrir
    try { const r = await api<any>(`/workflow/notificacoes/${n.id}/abrir`, { method: 'POST' }); if (r.link) window.location.href = r.link; else carregar() }
    catch (e: any) { setErro(e.message); carregar() }
  }
  const lida = async (n: any) => { await api(`/workflow/notificacoes/${n.id}/lida`, { method: 'POST' }).catch(() => undefined); carregar() }
  const silenciar = async (tipo: string, silenciado: boolean) => { try { await api('/workflow/notificacoes/preferencias', { method: 'PUT', body: { tipo, silenciado, resumo: false } }); carregar() } catch (e: any) { setErro(e.message) } }
  const tipos: string[] = Array.from(new Set<string>((d?.itens ?? []).map((n: any) => n.tipo)))
  return <>
    <div className="topo"><h1>Avisos</h1></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros"><label>Severidade <select value={sev} onChange={e => setSev(e.target.value)}>
      <option value="">Todas</option><option value="INFO">Informativo</option><option value="AVISO">Aviso</option><option value="CRITICA">Crítica</option></select></label></div>
    <div className="tabela"><table>
      <thead><tr><th>Severidade</th><th>Aviso</th><th>Quando</th><th>Situação</th><th></th></tr></thead>
      <tbody>{(d?.itens ?? []).map((n: any) => (
        <tr key={n.id}><td><span className={`status ${n.severidade === 'CRITICA' ? 'ABERTO' : ''}`}>{rotuloCodigo(n.severidade)}</span></td>
          <td><strong>{n.titulo}</strong><div className="muted">{n.mensagem}</div></td><td>{dataBR(n.criada_em)}</td>
          <td>{n.resolvida_em ? 'Encerrado (origem resolvida)' : n.lida_em ? 'Lido' : 'Novo'}</td>
          <td className="acoes">{n.link && !n.resolvida_em && <button className="pequeno" onClick={() => abrir(n)}>Abrir</button>}{!n.lida_em && <button className="pequeno" onClick={() => lida(n)}>Marcar lido</button>}</td></tr>
      ))}</tbody>
    </table>{(d?.itens ?? []).length === 0 && <div className="vazio">Sem avisos.</div>}</div>
    <h2>Preferências</h2>
    <p className="muted">Silencie tipos de aviso que você não quer receber (avisos críticos nunca são silenciados).</p>
    <div className="botoes">{tipos.map(t => { const p = prefs.find(x => x.tipo === t); return <button key={t} className="pequeno" onClick={() => silenciar(t, !p?.silenciado)}>{rotuloCodigo(t)}: {p?.silenciado ? 'silenciado' : 'ativo'}</button> })}</div>
  </>
}

// ---- Dossiê do funcionário (MEU-T10): o colaborador vê os próprios; o DP anexa e vê de qualquer funcionário ------------
const CATEGORIAS_DOSSIE = [['CONTRATO', 'Contrato'], ['ASO', 'ASO'], ['DOCUMENTO_PESSOAL', 'Documento pessoal'], ['ATESTADO', 'Atestado'], ['TERMO', 'Termo'], ['CERTIFICADO', 'Certificado'], ['INFORME_RENDIMENTOS', 'Informe de rendimentos'], ['OUTRO', 'Outro']]

async function baixarDossie(id: number, nome: string) {
  const headers: Record<string, string> = {}
  const token = getToken(); if (token) headers.Authorization = `Bearer ${token}`
  const coligada = getColigada(); if (coligada) headers['X-Coligada-Id'] = coligada
  const filial = getFilial(); if (filial) headers['X-Filial-Id'] = filial
  const r = await fetch(`/api/folha/dossie-documentos/${id}/arquivo`, { headers })
  if (!r.ok) throw new Error('Não foi possível baixar o documento')
  const url = URL.createObjectURL(await r.blob()); const a = document.createElement('a'); a.href = url; a.download = nome; a.click(); URL.revokeObjectURL(url)
}

function TabelaDossie({ docs }: { docs: any[] }) {
  const [erro, setErro] = useState('')
  return <>
    {erro && <div className="erro">{erro}</div>}
    <div className="tabela"><table>
      <thead><tr><th>Categoria</th><th>Documento</th><th>Arquivo</th><th>Enviado em</th><th></th></tr></thead>
      <tbody>{docs.map(d => (
        <tr key={d.id}><td>{rotuloCodigo(d.categoria)}</td><td>{d.titulo}</td><td>{d.arquivo}</td><td>{dataBR(d.enviado_em)}</td>
          <td className="acoes"><button className="pequeno" onClick={() => baixarDossie(d.id, d.arquivo).catch(e => setErro(e.message))}>Baixar</button></td></tr>
      ))}</tbody>
    </table>{docs.length === 0 && <div className="vazio">Nenhum documento no dossiê.</div>}</div>
  </>
}

export function MeuDossie() {
  const [docs, setDocs] = useState<any[]>([])
  const [erro, setErro] = useState('')
  useEffect(() => { api<any>('/folha/portal/dossie').then(d => setDocs(d.documentos)).catch(e => setErro(e.message)) }, [])
  return <>
    <div className="topo"><h1>Meu dossiê</h1></div>
    <p className="muted">Documentos guardados pelo Departamento Pessoal no seu nome. Só você e o DP têm acesso.</p>
    {erro && <div className="erro">{erro}</div>}
    <TabelaDossie docs={docs} />
  </>
}

export function DossieFuncionario() {
  const [funcs, setFuncs] = useState<any[]>([])
  const [fid, setFid] = useState('')
  const [d, setD] = useState<any | null>(null)
  const [categoria, setCategoria] = useState('ASO')
  const [descricao, setDescricao] = useState('')
  const [arquivo, setArquivo] = useState<File | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api<any[]>('/folha/funcionarios').then(setFuncs).catch(e => setErro(e.message)) }, [])
  const carregar = useCallback(() => { if (fid) api<any>(`/folha/dossie/${fid}`).then(setD).catch(e => setErro(e.message)); else setD(null) }, [fid])
  useEffect(() => { carregar() }, [carregar])
  const anexar = async () => {
    if (!arquivo) { setErro('Escolha o arquivo'); return }
    try {
      setErro('')
      const fd = new FormData(); fd.append('arquivo', arquivo); fd.append('categoria', categoria); fd.append('descricao', descricao)
      await api(`/folha/dossie/${fid}/documentos`, { form: fd }); setDescricao(''); setArquivo(null); carregar()
    } catch (e: any) { setErro(e.message) }
  }
  return <>
    <div className="topo"><h1>Dossiê do funcionário</h1></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros"><label>Funcionário <select value={fid} onChange={e => setFid(e.target.value)}>
      <option value="">Escolha...</option>{funcs.map(f => <option key={f.id} value={f.id}>{f.matricula} - {f.nome}</option>)}</select></label></div>
    {d && <>
      <TabelaDossie docs={d.documentos} />
      <h2>Anexar documento</h2>
      <div className="filtros">
        <label>Categoria <select value={categoria} onChange={e => setCategoria(e.target.value)}>{CATEGORIAS_DOSSIE.map(([v, r]) => <option key={v} value={v}>{r}</option>)}</select></label>
        <label>Descrição <input value={descricao} onChange={e => setDescricao(e.target.value)} /></label>
        <label>Arquivo <input type="file" onChange={e => setArquivo(e.target.files?.[0] ?? null)} /></label>
        <button className="primario" onClick={anexar}>Anexar ao dossiê</button>
      </div>
    </>}
  </>
}
