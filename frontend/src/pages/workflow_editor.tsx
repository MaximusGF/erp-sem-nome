import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api'
import Modal from '../components/Modal'
import { pedirTexto } from '../components/Dialogo'

type Estado = { codigo: string; nome: string; tipo: string; sla_horas: number | null; responsavel_perfil_id: number | null; x: number; y: number }
type Transicao = { origem: string; destino: string; acao: string; condicao: string | null; perfil_id: number | null; exige_motivo: boolean; formulario_id: number | null }

const L = 150, A = 56  // largura e altura da caixa do estado
const COR: Record<string, string> = { INICIAL: '#e7efff', INTERMEDIARIO: '#ffffff', FINAL: '#e6f4ea' }

async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}

/** Editor visual de fluxos (ERP-0343): estados arrastáveis, transições com condição, validação e publicação. */
export function EditorFluxos() {
  const [processos, setProcessos] = useState<any[]>([])
  const [processoId, setProcessoId] = useState<number | null>(null)
  const [estados, setEstados] = useState<Estado[]>([])
  const [transicoes, setTransicoes] = useState<Transicao[]>([])
  const [formularios, setFormularios] = useState<any[]>([])
  const [problemas, setProblemas] = useState<string[] | null>(null)
  const [selecionado, setSelecionado] = useState<string | null>(null)
  const [novaTransicao, setNovaTransicao] = useState<Transicao | null>(null)
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')
  const arrasto = useRef<{ codigo: string; dx: number; dy: number } | null>(null)
  const svg = useRef<SVGSVGElement>(null)

  useEffect(() => {
    api<any[]>('/workflow/processos').then(ps => { setProcessos(ps); setProcessoId(p => p ?? ps[0]?.id ?? null) }).catch(e => setErro(e.message))
    api<any[]>('/workflow/formularios').then(setFormularios).catch(() => undefined)
  }, [])
  const carregar = useCallback(() => {
    if (!processoId) return
    api<any>(`/workflow/processos/${processoId}/fluxo`).then(d => { setEstados(d.estados); setTransicoes(d.transicoes); setProblemas(null) })
      .catch(e => setErro(e.message))
  }, [processoId])
  useEffect(carregar, [carregar])

  const ponto = (e: React.MouseEvent) => {
    const r = svg.current!.getBoundingClientRect()
    return { x: e.clientX - r.left, y: e.clientY - r.top }
  }
  const iniciarArrasto = (e: React.MouseEvent, s: Estado) => {
    const p = ponto(e)
    arrasto.current = { codigo: s.codigo, dx: p.x - s.x, dy: p.y - s.y }
    setSelecionado(s.codigo)
  }
  const mover = (e: React.MouseEvent) => {
    if (!arrasto.current) return
    const p = ponto(e), { codigo, dx, dy } = arrasto.current
    setEstados(es => es.map(s => s.codigo === codigo ? { ...s, x: Math.max(0, Math.round(p.x - dx)), y: Math.max(0, Math.round(p.y - dy)) } : s))
  }
  const centro = (c: string) => { const s = estados.find(e => e.codigo === c); return s ? { x: s.x + L / 2, y: s.y + A / 2 } : { x: 0, y: 0 } }
  const atual = estados.find(e => e.codigo === selecionado) ?? null
  const corpo = () => ({ estados, transicoes: transicoes.map(t => ({ ...t, condicao: t.condicao || null })) })
  const largura = Math.max(900, ...estados.map(e => e.x + L + 40))
  const altura = Math.max(420, ...estados.map(e => e.y + A + 60))

  return (
    <>
      <div className="topo">
        <h1>Editor de fluxos</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={async () => {
            const codigo = ((await pedirTexto('Código do estado (MAIÚSCULAS, sem espaço)')) || '').trim().toUpperCase()
            if (!codigo) return
            if (estados.some(e => e.codigo === codigo)) { setErro('Já existe um estado com esse código'); return }
            setEstados([...estados, { codigo, nome: codigo, tipo: estados.length ? 'INTERMEDIARIO' : 'INICIAL', sla_horas: null,
              responsavel_perfil_id: null, x: 40 + (estados.length % 4) * 200, y: 40 + Math.floor(estados.length / 4) * 120 }])
            setSelecionado(codigo)
          }}>Novo estado</button>
          <button disabled={estados.length < 2} onClick={() => setNovaTransicao({ origem: estados[0].codigo, destino: estados[1].codigo,
            acao: '', condicao: '', perfil_id: null, exige_motivo: false, formulario_id: null })}>Nova transição</button>
          <button onClick={() => tentar(async () => setProblemas((await api<any>(`/workflow/processos/${processoId}/fluxo/validar`, { body: corpo() })).problemas), setErro)}>Validar</button>
          <button className="primario" onClick={() => tentar(async () => { await api(`/workflow/processos/${processoId}/fluxo`, { method: 'PUT', body: corpo() }); setMsg('Fluxo publicado.') }, setErro, carregar)}>Publicar</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {msg && <div className="aviso">{msg}</div>}
      {problemas && (problemas.length ? <div className="erro">{problemas.map(p => <div key={p}>{p}</div>)}</div> : <div className="ok">Fluxo válido.</div>)}
      <div className="filtros">
        <label className="campo">Processo<select value={processoId ?? ''} onChange={e => setProcessoId(Number(e.target.value))}>
          {processos.map(p => <option key={p.id} value={p.id}>{p.codigo} v{p.versao} · {p.descricao}</option>)}</select></label>
      </div>
      <p className="muted">Arraste os estados. Condição: <code>campo operador valor</code> ligados por <code> e </code>
        (ex.: <code>valor &gt; 50000 e urgente == sim</code>; <code>uf em AM|PA</code>). Um estado inicial, ao menos um final,
        todos alcançáveis.</p>
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) 300px', gap: 12 }}>
        <div className="card" style={{ overflow: 'auto', padding: 0 }}>
          <svg ref={svg} width={largura} height={altura} onMouseMove={mover} onMouseUp={() => { arrasto.current = null }}
            onMouseLeave={() => { arrasto.current = null }} style={{ display: 'block', background: '#fafbfc' }}>
            <defs><marker id="seta" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
              <path d="M 0 0 L 10 5 L 0 10 z" fill="#667085" /></marker></defs>
            {transicoes.map((t, i) => {
              const a = centro(t.origem), b = centro(t.destino)
              const irmas = transicoes.filter(x => (x.origem === t.origem && x.destino === t.destino) || (x.origem === t.destino && x.destino === t.origem))
              const curva = (irmas.indexOf(t) - (irmas.length - 1) / 2) * 40
              const mx = (a.x + b.x) / 2 - (b.y - a.y) * curva / Math.max(1, Math.hypot(b.x - a.x, b.y - a.y))
              const my = (a.y + b.y) / 2 + (b.x - a.x) * curva / Math.max(1, Math.hypot(b.x - a.x, b.y - a.y))
              // termina na borda da caixa de destino
              const ang = Math.atan2(b.y - my, b.x - mx)
              const fx = b.x - Math.cos(ang) * (L / 2 + 2) * Math.min(1, Math.abs(Math.cos(ang)) > 0.4 ? 1 : 0.5)
              const fy = b.y - Math.sin(ang) * (A / 2 + 4)
              return (
                <g key={i}>
                  <path d={`M ${a.x} ${a.y} Q ${mx} ${my} ${fx} ${fy}`} fill="none" stroke="#667085" strokeWidth={1.5} markerEnd="url(#seta)" />
                  <text x={mx} y={my - 4} textAnchor="middle" fontSize={11} fill="#344054">{t.acao}{t.condicao ? ` [${t.condicao}]` : ''}</text>
                </g>
              )
            })}
            {estados.map(s => (
              <g key={s.codigo} onMouseDown={e => iniciarArrasto(e, s)} style={{ cursor: 'move' }}>
                <rect x={s.x} y={s.y} width={L} height={A} rx={s.tipo === 'INTERMEDIARIO' ? 6 : 24} fill={COR[s.tipo]}
                  stroke={selecionado === s.codigo ? '#1d4ed8' : '#98a2b3'} strokeWidth={selecionado === s.codigo ? 2 : 1} />
                <text x={s.x + L / 2} y={s.y + 24} textAnchor="middle" fontSize={13} fontWeight={600}>{s.nome}</text>
                <text x={s.x + L / 2} y={s.y + 42} textAnchor="middle" fontSize={10} fill="#667085">{s.codigo}{s.sla_horas ? ` · SLA ${s.sla_horas}h` : ''}</text>
              </g>
            ))}
          </svg>
        </div>
        <div>
          {atual ? (
            <div className="card">
              <h3 style={{ marginTop: 0 }}>Estado {atual.codigo}</h3>
              <div className="form" style={{ gridTemplateColumns: '1fr' }}>
                <label>Nome<input value={atual.nome} onChange={e => setEstados(es => es.map(s => s.codigo === atual.codigo ? { ...s, nome: e.target.value } : s))} /></label>
                <label>Tipo<select value={atual.tipo} onChange={e => setEstados(es => es.map(s => s.codigo === atual.codigo ? { ...s, tipo: e.target.value } : s))}>
                  <option>INICIAL</option><option>INTERMEDIARIO</option><option>FINAL</option></select></label>
                <label>SLA (horas)<input type="number" value={atual.sla_horas ?? ''} onChange={e => setEstados(es => es.map(s => s.codigo === atual.codigo ? { ...s, sla_horas: e.target.value ? Number(e.target.value) : null } : s))} /></label>
              </div>
              <div className="botoes"><button className="perigo" onClick={() => {
                setEstados(es => es.filter(s => s.codigo !== atual.codigo))
                setTransicoes(ts => ts.filter(t => t.origem !== atual.codigo && t.destino !== atual.codigo)); setSelecionado(null)
              }}>Remover estado</button></div>
              <h4>Saídas</h4>
              {transicoes.filter(t => t.origem === atual.codigo).map((t, i) => (
                <div key={i} className="muted" style={{ display: 'flex', justifyContent: 'space-between', gap: 6 }}>
                  <span><strong>{t.acao}</strong> → {t.destino}{t.condicao ? ` se ${t.condicao}` : ''}{t.exige_motivo ? ' (motivo)' : ''}</span>
                  <button className="pequeno" onClick={() => setTransicoes(ts => ts.filter(x => x !== t))}>×</button>
                </div>
              ))}
            </div>
          ) : <div className="card muted">Clique em um estado para editar.</div>}
        </div>
      </div>
      {novaTransicao && (
        <Modal titulo="Nova transição" onFechar={() => setNovaTransicao(null)}>
          <div className="form">
            <label className="span2">De<select value={novaTransicao.origem} onChange={e => setNovaTransicao({ ...novaTransicao, origem: e.target.value })}>
              {estados.map(s => <option key={s.codigo}>{s.codigo}</option>)}</select></label>
            <label className="span2">Para<select value={novaTransicao.destino} onChange={e => setNovaTransicao({ ...novaTransicao, destino: e.target.value })}>
              {estados.map(s => <option key={s.codigo}>{s.codigo}</option>)}</select></label>
            <label className="span2">Ação<input value={novaTransicao.acao} onChange={e => setNovaTransicao({ ...novaTransicao, acao: e.target.value.toUpperCase() })} /></label>
            <label className="span2">Condição (opcional)<input value={novaTransicao.condicao ?? ''} onChange={e => setNovaTransicao({ ...novaTransicao, condicao: e.target.value })} /></label>
            <label className="span2">Formulário exigido<select value={novaTransicao.formulario_id ?? ''} onChange={e => setNovaTransicao({ ...novaTransicao, formulario_id: Number(e.target.value) || null })}>
              <option value="">Nenhum</option>{formularios.map(f => <option key={f.id} value={f.id}>{f.codigo} v{f.versao}</option>)}</select></label>
            <label className="check"><input type="checkbox" checked={novaTransicao.exige_motivo} onChange={e => setNovaTransicao({ ...novaTransicao, exige_motivo: e.target.checked })} />Exige motivo</label>
          </div>
          <div className="botoes"><button className="primario" disabled={!novaTransicao.acao} onClick={() => { setTransicoes([...transicoes, novaTransicao]); setNovaTransicao(null) }}>Incluir</button></div>
        </Modal>
      )}
      <DocumentosNoFluxo processoId={processoId} />
    </>
  )
}

function DocumentosNoFluxo({ processoId }: { processoId: number | null }) {
  const [docs, setDocs] = useState<any[]>([])
  const [aberto, setAberto] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    if (processoId) api<any[]>(`/workflow/fluxos/documentos?processo_id=${processoId}&abertos=false`).then(setDocs).catch(e => setErro(e.message))
  }, [processoId])
  useEffect(carregar, [carregar])
  const abrir = (id: number) => api(`/workflow/fluxos/documentos/${id}`).then(setAberto).catch(e => setErro(e.message))
  return (
    <>
      <h2 style={{ marginTop: 20 }}>Documentos neste fluxo</h2>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Documento</th><th>Estado</th><th>Prazo</th><th>Situação</th><th></th></tr></thead>
        <tbody>{docs.map(d => (
          <tr key={d.id}><td>{d.documento_tipo} {d.documento_id}</td><td>{d.estado}</td><td>{d.prazo ? new Date(d.prazo).toLocaleString('pt-BR') : '—'}</td>
            <td>{d.encerrado ? 'encerrado' : 'em andamento'}</td>
            <td className="acoes"><button className="pequeno" onClick={() => abrir(d.id)}>Abrir</button></td></tr>
        ))}</tbody>
      </table>{docs.length === 0 && <div className="vazio">Nenhum documento entrou neste fluxo.</div>}</div>
      {aberto && (
        <Modal titulo={`${aberto.documento_tipo} ${aberto.documento_id} — ${aberto.estado}`} onFechar={() => setAberto(null)}>
          <div className="botoes" style={{ justifyContent: 'flex-start' }}>
            {aberto.acoes.map((a: any) => (
              <button key={a.acao + a.destino} onClick={async () => {
                const motivo = a.exige_motivo ? await pedirTexto('Motivo') : null
                if (a.exige_motivo && !motivo) return
                tentar(async () => setAberto(await api(`/workflow/fluxos/documentos/${aberto.id}/transicionar`, { body: { acao: a.acao, motivo } })), setErro, carregar)
              }}>{a.acao} → {a.destino}</button>
            ))}
            {aberto.acoes.length === 0 && <span className="muted">{aberto.encerrado ? 'Fluxo encerrado.' : 'Nenhuma ação disponível para você.'}</span>}
          </div>
          <ol>{aberto.historico.map((h: any, i: number) => (
            <li key={i}>{new Date(h.data).toLocaleString('pt-BR')} · {h.acao}: {h.origem ?? '—'} → {h.destino}{h.motivo ? ` — ${h.motivo}` : ''}</li>
          ))}</ol>
        </Modal>
      )}
    </>
  )
}

// ---- Designer de formulários (ERP-0344) ----------------------------------------------------

const TIPOS = ['texto', 'texto_longo', 'numero', 'moeda', 'data', 'lista', 'check', 'email', 'cpf_cnpj']

export function DesignerFormularios() {
  const [lista, setLista] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [previa, setPrevia] = useState<Record<string, any>>({})
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/workflow/formularios').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const setCampo = (i: number, k: string, v: any) => setForm({ ...form, campos: form.campos.map((c: any, j: number) => j === i ? { ...c, [k]: v } : c) })
  return (
    <>
      <div className="topo">
        <h1>Formulários</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button className="primario" onClick={() => setForm({ codigo: '', nome: '', descricao: '', campos: [{ nome: 'campo1', rotulo: 'Campo 1', tipo: 'texto', obrigatorio: false, opcoes: [] }] })}>Novo formulário</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {msg && <div className="aviso">{msg}</div>}
      <p className="muted">Monte os campos, veja a prévia e publique. Cada publicação gera uma versão; as respostas são validadas
        no servidor e ficam ligadas à versão preenchida. Uma transição do fluxo pode exigir o formulário.</p>
      <div className="tabela"><table>
        <thead><tr><th>Código</th><th>Versão</th><th>Nome</th><th className="num">Campos</th><th></th></tr></thead>
        <tbody>{lista.map(f => (
          <tr key={f.id}><td>{f.codigo}</td><td>{f.versao}</td><td>{f.nome}</td><td className="num">{f.campos.length}</td>
            <td className="acoes"><button className="pequeno" onClick={() => setForm({ ...f })}>Nova versão</button></td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhum formulário publicado.</div>}</div>
      {form && (
        <Modal titulo={form.codigo ? `Formulário ${form.codigo}` : 'Novo formulário'} onFechar={() => setForm(null)} largo>
          <div className="form">
            <label className="span1">Código<input value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value.toUpperCase() })} /></label>
            <label className="span3">Nome<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
          </div>
          <div className="tabela" style={{ marginTop: 8 }}><table>
            <thead><tr><th>Nome</th><th>Rótulo</th><th>Tipo</th><th>Obrig.</th><th>Opções (lista) / mín–máx</th><th></th></tr></thead>
            <tbody>{form.campos.map((c: any, i: number) => (
              <tr key={i}>
                <td><input value={c.nome} onChange={e => setCampo(i, 'nome', e.target.value)} /></td>
                <td><input value={c.rotulo} onChange={e => setCampo(i, 'rotulo', e.target.value)} /></td>
                <td><select value={c.tipo} onChange={e => setCampo(i, 'tipo', e.target.value)}>{TIPOS.map(t => <option key={t}>{t}</option>)}</select></td>
                <td><input type="checkbox" checked={c.obrigatorio} onChange={e => setCampo(i, 'obrigatorio', e.target.checked)} /></td>
                <td>{c.tipo === 'lista'
                  ? <input value={(c.opcoes ?? []).join('|')} placeholder="A|B|C" onChange={e => setCampo(i, 'opcoes', e.target.value.split('|'))} />
                  : ['numero', 'moeda'].includes(c.tipo) ? <span style={{ display: 'flex', gap: 4 }}>
                    <input type="number" value={c.minimo ?? ''} onChange={e => setCampo(i, 'minimo', e.target.value === '' ? null : Number(e.target.value))} />
                    <input type="number" value={c.maximo ?? ''} onChange={e => setCampo(i, 'maximo', e.target.value === '' ? null : Number(e.target.value))} /></span> : null}</td>
                <td><button className="pequeno" onClick={() => setForm({ ...form, campos: form.campos.filter((_: any, j: number) => j !== i) })}>×</button></td>
              </tr>
            ))}</tbody>
          </table></div>
          <div className="botoes" style={{ justifyContent: 'flex-start' }}>
            <button onClick={() => setForm({ ...form, campos: [...form.campos, { nome: `campo${form.campos.length + 1}`, rotulo: `Campo ${form.campos.length + 1}`, tipo: 'texto', obrigatorio: false, opcoes: [] }] })}>Adicionar campo</button>
          </div>
          <h3>Prévia</h3>
          <div className="form">
            {form.campos.map((c: any) => (
              <label key={c.nome} className={c.tipo === 'texto_longo' ? 'span4' : 'span2'}>{c.rotulo}{c.obrigatorio ? ' *' : ''}
                {c.tipo === 'lista' ? <select value={previa[c.nome] ?? ''} onChange={e => setPrevia({ ...previa, [c.nome]: e.target.value })}>
                  <option value="">—</option>{(c.opcoes ?? []).filter(Boolean).map((o: string) => <option key={o}>{o}</option>)}</select>
                  : c.tipo === 'check' ? <input type="checkbox" checked={!!previa[c.nome]} onChange={e => setPrevia({ ...previa, [c.nome]: e.target.checked })} />
                  : c.tipo === 'texto_longo' ? <textarea value={previa[c.nome] ?? ''} onChange={e => setPrevia({ ...previa, [c.nome]: e.target.value })} />
                  : <input type={c.tipo === 'data' ? 'date' : ['numero', 'moeda'].includes(c.tipo) ? 'number' : 'text'} value={previa[c.nome] ?? ''}
                    onChange={e => setPrevia({ ...previa, [c.nome]: e.target.value })} />}
              </label>
            ))}
          </div>
          <div className="botoes"><button className="primario" disabled={!form.codigo || !form.nome} onClick={() => tentar(async () => {
            const f = await api<any>('/workflow/formularios', { body: { codigo: form.codigo, nome: form.nome, descricao: form.descricao || null,
              campos: form.campos.map((c: any) => ({ ...c, opcoes: (c.opcoes ?? []).filter(Boolean) })) } })
            setMsg(`${f.codigo} publicado na versão ${f.versao}.`); setForm(null)
          }, setErro, carregar)}>Publicar</button></div>
        </Modal>
      )}
    </>
  )
}

// ---- Exceções autorizadas (ERP-0350) ------------------------------------------------------

export function Excecoes() {
  const [lista, setLista] = useState<any[]>([])
  const [nova, setNova] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/workflow/excecoes').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  return (
    <>
      <div className="topo"><h1>Exceções autorizadas</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setNova({ regra: 'SEGREGACAO_SOLICITANTE', documento_tipo: '', documento_id: '', justificativa: '', validade: '', limite_valor: '', evidencia: '' })}>Nova exceção</button></div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Override controlado de uma regra bloqueadora: com justificativa, validade, limite de valor e evidência.
        O uso fica registrado e a exceção pode ser revogada a qualquer momento.</p>
      <div className="tabela"><table>
        <thead><tr><th>Regra</th><th>Documento</th><th>Justificativa</th><th>Validade</th><th className="num">Limite</th><th>Usada em</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lista.map(x => (
          <tr key={x.id}><td>{x.regra}</td><td>{x.documento_tipo ? `${x.documento_tipo} ${x.documento_id ?? ''}` : 'qualquer'}</td>
            <td style={{ whiteSpace: 'normal' }}>{x.justificativa}</td><td>{x.validade}</td><td className="num">{x.limite_valor ?? '—'}</td>
            <td>{x.usada_em ? new Date(x.usada_em).toLocaleString('pt-BR') : '—'}</td><td>{x.revogada ? 'revogada' : 'vigente'}</td>
            <td className="acoes">{!x.revogada && <button className="pequeno perigo" onClick={() => tentar(() => api(`/workflow/excecoes/${x.id}/revogar`, { method: 'POST' }), setErro, carregar)}>Revogar</button>}</td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma exceção.</div>}</div>
      {nova && (
        <Modal titulo="Nova exceção" onFechar={() => setNova(null)}>
          <div className="form">
            <label className="span2">Regra<input value={nova.regra} onChange={e => setNova({ ...nova, regra: e.target.value.toUpperCase() })} /></label>
            <label className="span1">Tipo do documento<input value={nova.documento_tipo} onChange={e => setNova({ ...nova, documento_tipo: e.target.value })} /></label>
            <label className="span1">Nº do documento<input type="number" value={nova.documento_id} onChange={e => setNova({ ...nova, documento_id: e.target.value })} /></label>
            <label className="span4">Justificativa<input value={nova.justificativa} onChange={e => setNova({ ...nova, justificativa: e.target.value })} /></label>
            <label className="span1">Validade<input type="date" value={nova.validade} onChange={e => setNova({ ...nova, validade: e.target.value })} /></label>
            <label className="span1">Limite de valor<input type="number" value={nova.limite_valor} onChange={e => setNova({ ...nova, limite_valor: e.target.value })} /></label>
            <label className="span2">Evidência<input value={nova.evidencia} onChange={e => setNova({ ...nova, evidencia: e.target.value })} /></label>
          </div>
          <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/workflow/excecoes', { body: {
            ...nova, documento_tipo: nova.documento_tipo || null, documento_id: nova.documento_id ? Number(nova.documento_id) : null,
            limite_valor: nova.limite_valor ? Number(nova.limite_valor) : null, evidencia: nova.evidencia || null } }), setErro, () => { setNova(null); carregar() })}>Registrar</button></div>
        </Modal>
      )}
    </>
  )
}

// ---- Rotinas agendadas (ERP-0352) -----------------------------------------------------------

export function Rotinas() {
  const [d, setD] = useState<any | null>(null)
  const [execucoes, setExecucoes] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api('/workflow/rotinas').then(setD).catch(e => setErro(e.message))
    api<any[]>('/workflow/rotinas/execucoes').then(setExecucoes).catch(() => undefined)
  }, [])
  useEffect(carregar, [carregar])
  return (
    <>
      <div className="topo"><h1>Rotinas agendadas</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {d && <p className="muted">Agendador {d.agendador_ativo ? `ativo, a cada ${d.intervalo_segundos}s` : 'desligado (AGENDADOR_ATIVO=false)'}.
        Cada rodada fica registrada com o resultado.</p>}
      <div className="tabela"><table>
        <thead><tr><th>Rotina</th><th>Descrição</th><th>Última execução</th><th>Resultado</th><th></th></tr></thead>
        <tbody>{(d?.rotinas ?? []).map((r: any) => (
          <tr key={r.rotina}><td><code>{r.rotina}</code></td><td>{r.descricao}</td>
            <td>{r.ultima_execucao ? new Date(r.ultima_execucao).toLocaleString('pt-BR') : '—'}</td>
            <td>{r.ultimo_sucesso === null ? '—' : <span className={`status ${r.ultimo_sucesso ? 'FATURADO' : 'CANCELADO'}`}>{r.ultimo_sucesso ? 'ok' : 'falhou'}</span>} {r.ultimo_resultado ?? ''}</td>
            <td className="acoes"><button className="pequeno" onClick={() => tentar(() => api(`/workflow/rotinas/${r.rotina}/executar`, { method: 'POST' }), setErro, carregar)}>Executar agora</button></td></tr>
        ))}</tbody>
      </table></div>
      <h2 style={{ marginTop: 16 }}>Histórico</h2>
      <div className="tabela"><table>
        <thead><tr><th>Início</th><th>Rotina</th><th>Origem</th><th>Sucesso</th><th>Resultado</th></tr></thead>
        <tbody>{execucoes.map(e => (
          <tr key={e.id}><td>{new Date(e.inicio).toLocaleString('pt-BR')}</td><td>{e.rotina}</td><td>{e.origem}</td>
            <td>{e.sucesso ? 'sim' : 'não'}</td><td className="muted" style={{ whiteSpace: 'normal' }}>{e.resultado}</td></tr>
        ))}</tbody>
      </table></div>
    </>
  )
}
