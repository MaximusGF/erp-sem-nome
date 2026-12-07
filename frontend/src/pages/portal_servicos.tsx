import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { Kpi, Situacao } from '../components/FichaDominio'
import { rotuloCodigo } from '../rotulos'

/** Portal do solicitante — catálogo de serviços internos (v5 domínio 03): cada serviço tem o próprio formulário;
 *  o solicitante não vê anotações internas nem campos confidenciais; resolver e aceitar são passos distintos. */
const P = '/portal'
const AREAS = ['TI', 'RH', 'FACILITIES', 'COMPRAS', 'FINANCEIRO', 'JURIDICO', 'QUALIDADE', 'OUTRA']

function Campo({ c, valor, mudar }: { c: any; valor: any; mudar: (v: any) => void }) {
  const r = `${c.rotulo}${c.obrigatorio ? ' *' : ''}`
  if (c.tipo === 'opcao') return <label>{r}<select value={valor ?? ''} onChange={e => mudar(e.target.value || undefined)}><option value="">—</option>{c.opcoes.map((o: string) => <option key={o}>{o}</option>)}</select></label>
  if (c.tipo === 'booleano') return <label className="check"><input type="checkbox" checked={!!valor} onChange={e => mudar(e.target.checked)} />{r}</label>
  if (c.tipo === 'texto_longo') return <label className="span4">{r}<textarea rows={3} value={valor ?? ''} onChange={e => mudar(e.target.value)} /></label>
  return <label>{r}<input type={c.tipo === 'numero' ? 'number' : c.tipo === 'data' ? 'date' : 'text'} value={valor ?? ''} onChange={e => mudar(e.target.value)} /></label>
}

export default function PortalServicos() {
  const { pode } = useAuth()
  const [aba, setAba] = useState<'catalogo' | 'minhas' | 'fila' | 'admin'>('catalogo')
  const abas: [string, string][] = [['catalogo', 'Catálogo'], ['minhas', 'Minhas solicitações']]
  if (pode('POR_SERVICOS', 'atender')) abas.push(['fila', 'Fila de atendimento'])
  if (pode('POR_SERVICOS', 'administrar')) abas.push(['admin', 'Administrar catálogo'])
  return <>
    <div className="topo"><h1>Serviços internos</h1></div>
    <p className="muted">Escolha o serviço, preencha o que ele pede e acompanhe. Quem atende resolve; quem pediu confirma (ou reabre).</p>
    <div className="abas">{abas.map(([k, v]) => <button key={k} className={aba === k ? 'ativa' : ''} onClick={() => setAba(k as any)}>{v}</button>)}</div>
    {aba === 'catalogo' && <><SetoresEntregas /><Catalogo irPara={() => setAba('minhas')} /></>}
    {aba === 'minhas' && <Chamados url={`${P}/chamados/meus`} />}
    {aba === 'fila' && <Chamados url={`${P}/chamados/fila`} fila />}
    {aba === 'admin' && <Administrar />}
  </>
}

/** claude-2 — 07/12/2026: o portal é a porta de entrada das entregas de cada setor (tipos, prazos e checklist do setor). */
function SetoresEntregas() {
  const [setores, setSetores] = useState<any[]>([])
  useEffect(() => { api<any[]>('/entregas/catalogo').then(setSetores).catch(() => setSetores([])) }, [])
  if (!setores.length) return null
  return <>
    <h3>Pedir a um setor</h3>
    <p className="muted">Cada setor tem os seus tipos de pedido, prazos e o que precisa saber. <Link to="/entregas">Ver meus pedidos aos setores</Link></p>
    <div className="cards">{setores.map(s => <Link key={s.modulo} to={`/entregas?setor=${s.modulo}`} className="card">
      <div className="rotulo">{s.nome}</div><div className="muted">{s.tipos.slice(0, 4).map((t: any) => t.nome).join(' · ')}</div></Link>)}</div>
    <h3>Outros serviços internos</h3>
  </>
}

function Catalogo({ irPara }: { irPara: () => void }) {
  const [lista, setLista] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api<any[]>(`${P}/servicos/catalogo`).then(setLista).catch(e => setErro(e.message)) }, [])
  return <>
    {erro && <div className="erro">{erro}</div>}
    <div className="cards">{lista.map(s => <div key={s.id} className="card" style={{ cursor: 'pointer' }} onClick={() => setForm({ s, titulo: s.nome, respostas: {} })}>
      <div className="muted">{rotuloCodigo(s.area)} · prazo {s.sla_horas}h</div><strong>{s.nome}</strong><p className="muted">{s.descricao}</p></div>)}</div>
    {lista.length === 0 && <div className="vazio">Nenhum serviço disponível para o seu perfil e local.</div>}
    {form && <Modal titulo={form.s.nome} onFechar={() => setForm(null)} largo>
      {erro && <div className="erro">{erro}</div>}
      <div className="form">
        <label className="span4">Título<input value={form.titulo} onChange={e => setForm({ ...form, titulo: e.target.value })} /></label>
        {form.s.campos.map((c: any) => <Campo key={c.nome} c={c} valor={form.respostas[c.nome]} mudar={v => setForm({ ...form, respostas: { ...form.respostas, [c.nome]: v } })} />)}
      </div>
      <div className="botoes"><button className="primario" onClick={async () => {
        try { setErro(''); await api(`${P}/chamados`, { body: { servico_id: form.s.id, titulo: form.titulo, respostas: form.respostas } }); setForm(null); irPara() } catch (e: any) { setErro(e.message) }
      }}>Enviar</button></div>
    </Modal>}
  </>
}

function Chamados({ url, fila }: { url: string; fila?: boolean }) {
  const [lista, setLista] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [acao, setAcao] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(url).then(l => { setLista(l); setSel((s: any) => s && l.find(x => x.id === s.id)) }).catch(e => setErro(e.message)) }, [url])
  useEffect(carregar, [carregar])
  const agir = async (c: any, a: string, d: any = {}) => {
    try { setErro(''); const r = await api<any>(`${P}/chamados/${c.id}/${a}`, { body: { versao: c.versao, ...d } }); setSel(r); carregar(); return true } catch (e: any) { setErro(e.message); return false }
  }
  return <>
    {erro && <div className="erro">{erro}</div>}
    {fila && <div className="cards"><Kpi rotulo="Na fila" valor={lista.filter(x => ['TRIAGEM', 'ATENDIMENTO', 'AGUARDANDO_SOLICITANTE'].includes(x.estado)).length} />
      <Kpi rotulo="Atrasadas" valor={lista.filter(x => x.atrasado).length} alerta={lista.some(x => x.atrasado)} /><Kpi rotulo="Aguardando aceite" valor={lista.filter(x => x.estado === 'RESOLVIDA').length} /></div>}
    <table><thead><tr><th>Nº</th><th>Serviço</th><th>Título</th>{fila && <th>Solicitante</th>}<th>Executor</th><th>Prazo</th><th>Situação</th></tr></thead>
      <tbody>{lista.map(c => <tr key={c.id} className={sel?.id === c.id ? 'selecionada' : ''} style={{ cursor: 'pointer' }} onClick={() => setSel(c)}>
        <td>{c.numero}</td><td>{c.servico}</td><td>{c.titulo}</td>{fila && <td>{c.solicitante}</td>}<td>{c.executor ?? '—'}</td>
        <td>{c.prazo ? new Date(c.prazo).toLocaleString('pt-BR') : '—'}{c.atrasado && <span className="status ATRASADO"> atrasada</span>}</td><td><Situacao s={c.estado} /></td></tr>)}</tbody></table>
    {lista.length === 0 && <div className="vazio">Nada por aqui.</div>}
    {sel && <div className="card" style={{ marginTop: 16 }}>
      <div className="topo"><h3>{sel.numero} — {sel.titulo} <Situacao s={sel.estado} /></h3><div className="botoes" style={{ marginTop: 0 }}>
        {sel.sou_executor && ['TRIAGEM', 'ATENDIMENTO'].includes(sel.estado) && <>
          <button onClick={() => agir(sel, 'assumir')}>Assumir</button>
          <button onClick={() => setAcao({ tipo: 'perguntar', texto: '' })}>Perguntar ao solicitante</button></>}
        {sel.sou_executor && <button onClick={() => setAcao({ tipo: 'anotar', texto: '' })}>Anotação interna</button>}
        {sel.sou_executor && sel.estado === 'ATENDIMENTO' && <button className="primario" onClick={() => setAcao({ tipo: 'resolver', texto: '' })}>Resolver</button>}
        {!fila && sel.estado === 'AGUARDANDO_SOLICITANTE' && sel.pendencias.filter((p: any) => !p.resposta).map((p: any) =>
          <button key={p.id} className="primario" onClick={() => setAcao({ tipo: 'responder', pendencia_id: p.id, pergunta: p.pergunta, texto: '' })}>Responder</button>)}
        {!fila && sel.estado === 'RESOLVIDA' && <><button className="primario" onClick={() => setAcao({ tipo: 'aceitar', nota: 5, texto: '' })}>Confirmar atendimento</button>
          <button onClick={() => setAcao({ tipo: 'reabrir', texto: '' })}>Reabrir</button></>}
        {['RASCUNHO', 'TRIAGEM', 'ATENDIMENTO', 'AGUARDANDO_SOLICITANTE'].includes(sel.estado) && <button className="perigo" onClick={() => setAcao({ tipo: 'cancelar', texto: '' })}>Cancelar</button>}
      </div></div>
      <table><tbody>{sel.campos.map((c: any) => <tr key={c.nome}><th>{c.rotulo}{c.confidencial && <span className="muted"> (interno)</span>}</th><td>{String(sel.respostas[c.nome] ?? '—')}</td></tr>)}</tbody></table>
      {sel.resolucao && <p><strong>Resolução:</strong> {sel.resolucao}</p>}
      {sel.nota && <p><strong>Avaliação:</strong> {sel.nota}/5 {sel.comentario_aceite}</p>}
      {sel.pendencias.length > 0 && <><h4>Pendências</h4><ul>{sel.pendencias.map((p: any) => <li key={p.id}>{p.pergunta} — {p.resposta ? <em>{p.resposta}</em> : <span className="status ABERTO">aguardando</span>}</li>)}</ul></>}
      {sel.anotacoes_internas?.length > 0 && <><h4>Anotações internas</h4><ul className="muted">{sel.anotacoes_internas.map((a: any, i: number) => <li key={i}>{a.usuario}: {a.texto}</li>)}</ul></>}
      <ul className="muted">{sel.historico.map((h: any, i: number) => <li key={i}>{new Date(h.em).toLocaleString('pt-BR')} — {h.usuario}: {h.acao}{h.detalhe ? ` (${h.detalhe})` : ''}</li>)}</ul>
    </div>}
    {acao && sel && <Modal titulo={rotuloCodigo(acao.tipo)} onFechar={() => setAcao(null)} estreito>
      {acao.pergunta && <p><strong>Pergunta:</strong> {acao.pergunta}</p>}
      {acao.tipo === 'aceitar' && <label>Avaliação (1 a 5)<input type="number" min={1} max={5} value={acao.nota} onChange={e => setAcao({ ...acao, nota: Number(e.target.value) })} /></label>}
      <label>Texto<textarea rows={3} value={acao.texto} onChange={e => setAcao({ ...acao, texto: e.target.value })} /></label>
      <div className="botoes"><button className="primario" onClick={async () => { const { tipo, pergunta, ...d } = acao; if (await agir(sel, tipo, d)) setAcao(null) }}>Confirmar</button></div>
    </Modal>}
  </>
}

function Administrar() {
  const [lista, setLista] = useState<any[]>([])
  const [usuarios, setUsuarios] = useState<any[]>([])
  const [perfis, setPerfis] = useState<any[]>([])
  const [filiais, setFiliais] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`${P}/servicos`).then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(() => {
    carregar()
    api<any[]>('/usuarios').then(l => setUsuarios(l.filter(u => u.ativo !== false))).catch(() => setUsuarios([]))
    api<any[]>('/perfis').then(setPerfis).catch(() => setPerfis([]))
    api<any[]>('/filiais').then(setFiliais).catch(() => setFiliais([]))
  }, [carregar])
  const multi = (campo: string, opcoes: any[], rot: (x: any) => string, rotulo: string) => <label className="span2">{rotulo} (nenhum = todos)
    <select multiple size={4} value={form[campo].map(String)} onChange={e => setForm({ ...form, [campo]: [...e.target.selectedOptions].map(o => Number(o.value)) })}>
      {opcoes.map(o => <option key={o.id} value={o.id}>{rot(o)}</option>)}</select></label>
  const mudaCampo = (i: number, k: string, v: any) => setForm({ ...form, campos: form.campos.map((c: any, j: number) => j === i ? { ...c, [k]: v } : c) })
  return <>
    {erro && <div className="erro">{erro}</div>}
    <div className="topo"><h2>Serviços</h2><button className="primario" onClick={() => setForm({ codigo: '', nome: '', area: 'TI', descricao: '', sla_horas: 48, campos: [], perfis_permitidos: [], filiais_permitidas: [], executores: [], ativo: true })}>Novo serviço</button></div>
    <table><thead><tr><th>Código</th><th>Serviço</th><th>Área</th><th>Prazo</th><th>Formulário</th><th>Executores</th><th>Ativo</th></tr></thead>
      <tbody>{lista.map(s => <tr key={s.id} style={{ cursor: 'pointer' }} onClick={() => setForm({ ...s })}><td>{s.codigo}</td><td>{s.nome}</td><td>{rotuloCodigo(s.area)}</td><td>{s.sla_horas}h</td>
        <td>v{s.versao_formulario} · {s.campos.length} campo(s)</td><td>{s.executores.map((u: number) => usuarios.find(x => x.id === u)?.nome ?? u).join(', ') || '—'}</td><td>{s.ativo ? 'sim' : 'não'}</td></tr>)}</tbody></table>
    {form && <Modal titulo={form.id ? form.nome : 'Novo serviço'} onFechar={() => setForm(null)} largo>
      {erro && <div className="erro">{erro}</div>}
      <div className="form">
        <label>Código<input value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value.toUpperCase() })} /></label>
        <label className="span2">Nome<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
        <label>Área<select value={form.area} onChange={e => setForm({ ...form, area: e.target.value })}>{AREAS.map(a => <option key={a} value={a}>{rotuloCodigo(a)}</option>)}</select></label>
        <label className="span3">Descrição<input value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
        <label>Prazo (horas)<input type="number" value={form.sla_horas} onChange={e => setForm({ ...form, sla_horas: Number(e.target.value) })} /></label>
        {multi('perfis_permitidos', perfis, p => `${p.sistema} · ${p.nome}`, 'Perfis que veem')}
        {multi('filiais_permitidas', filiais, f => `${f.codigo} ${f.nome_fantasia ?? f.razao_social}`, 'Filiais')}
        {multi('executores', usuarios, u => u.nome, 'Fila de atendimento')}
        <label className="check"><input type="checkbox" checked={form.ativo} onChange={e => setForm({ ...form, ativo: e.target.checked })} />Ativo</label>
      </div>
      <h4>Campos do formulário {form.id && <span className="muted">(mudar cria a versão {form.versao_formulario + 1}; pedidos antigos seguem a versão deles)</span>}</h4>
      <table><thead><tr><th>Nome</th><th>Rótulo</th><th>Tipo</th><th>Opções</th><th>Obrig.</th><th>Confidencial</th><th></th></tr></thead>
        <tbody>{form.campos.map((c: any, i: number) => <tr key={i}>
          <td><input value={c.nome} onChange={e => mudaCampo(i, 'nome', e.target.value)} /></td><td><input value={c.rotulo} onChange={e => mudaCampo(i, 'rotulo', e.target.value)} /></td>
          <td><select value={c.tipo} onChange={e => mudaCampo(i, 'tipo', e.target.value)}>{['texto', 'texto_longo', 'numero', 'data', 'opcao', 'booleano'].map(t => <option key={t}>{t}</option>)}</select></td>
          <td>{c.tipo === 'opcao' && <input value={(c.opcoes ?? []).join(', ')} onChange={e => mudaCampo(i, 'opcoes', e.target.value.split(',').map((x: string) => x.trim()).filter(Boolean))} />}</td>
          <td><input type="checkbox" checked={!!c.obrigatorio} onChange={e => mudaCampo(i, 'obrigatorio', e.target.checked)} /></td>
          <td><input type="checkbox" checked={!!c.confidencial} onChange={e => mudaCampo(i, 'confidencial', e.target.checked)} /></td>
          <td><button className="pequeno perigo" onClick={() => setForm({ ...form, campos: form.campos.filter((_: any, j: number) => j !== i) })}>remover</button></td></tr>)}</tbody></table>
      <div className="botoes"><button onClick={() => setForm({ ...form, campos: [...form.campos, { nome: '', rotulo: '', tipo: 'texto', obrigatorio: false, confidencial: false, opcoes: [] }] })}>Incluir campo</button>
        <button className="primario" onClick={async () => {
          try { setErro(''); await api(form.id ? `${P}/servicos/${form.id}` : `${P}/servicos`, { method: form.id ? 'PUT' : 'POST', body: form }); setForm(null); carregar() } catch (e: any) { setErro(e.message) }
        }}>Salvar</button></div>
    </Modal>}
  </>
}

